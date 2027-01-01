#!/usr/bin/env python3
"""fix07 helper agent-3: independent verification of the owner's F3/F4 fix.

This script deliberately shares no code with the owner's probe/vector tools or
with helper agent-11's verifier. It rebuilds the evidence from primary sources:

  * the original shipping Windows executable (never committed): a from-scratch
    PE32+ parser decodes the static UEnum table for
    EBCS_FamSkillWeightScaling (VA 0x1478ea2c8) and the native weight-scaling
    function bytes (VA 0x144ded240), disassembles the function with Capstone
    and emulates the real machine code with Unicorn;
  * a tiny C++ harness (tools/rev/fix07_agent3_harness.cpp) compiled separately
    and linked against the candidate tree's built dg_gameplay_rules library, so
    the candidate enum/name table/functions are compared bit-for-bit against
    the emulated original native code over a grid plus all owner and p16
    vectors;
  * the committed original cooked export (and optionally a fresh
    GameplayExtractor output directory) compared field-for-field against the
    compiled data/gameplay/levels.json;
  * cross-checks of the owner's vectors and enum evidence JSON.

Usage:
  python tools/rev/fix07_agent3_verify.py \
      --exe <original exe> \
      --cpp-harness <built fix07_agent3_harness.exe> \
      --fresh-extract <fresh GameplayExtractor out dir> \
      --write

Exit code 0 iff every check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

try:
    import capstone
    from capstone.x86 import X86_OP_MEM, X86_REG_RIP
    from unicorn import UC_ARCH_X86, UC_MODE_64, Uc
    from unicorn.x86_const import (
        UC_X86_REG_R8,
        UC_X86_REG_RCX,
        UC_X86_REG_RDX,
        UC_X86_REG_RSP,
        UC_X86_REG_XMM0,
    )
except ImportError as exc:  # pragma: no cover - environment guard
    print(f"missing dependency (capstone/unicorn): {exc}", file=sys.stderr)
    sys.exit(2)

REPO_ROOT = Path(__file__).resolve().parents[2]

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_BYTES = 151393064
ENUM_TYPE_VA = 0x1478EA460
ENUM_ARRAY_VA = 0x1478EA2C8
ENUM_RECORD_SIZE = 16
ENUM_TYPE_NAME = "EBCS_FamSkillWeightScaling"
ENUM_EXPECTED = (
    (0, "None"),
    (1, "FamAlcoholRatio"),
    (2, "FamAlcoholHalfDouble"),
)
NATIVE_VA = 0x144DED240
NATIVE_LEN = 107
NATIVE_SHA256 = "57f5a89c5d0ff80e7afb2c6148cdb0599bda44b5f762c06f903360a7337503d5"
NATIVE_FILE_OFFSET = 81709120
NATIVE_SECTION = ".text"

NATIVE_MNEMONICS = [
    "movzx",
    "test",
    "je",
    "sub",
    "je",
    "cmp",
    "jne",
    "test",
    "jle",
    "movsxd",
    "add",
    "movsxd",
    "cmp",
    "jl",
    "movss",
    "ret",
    "test",
    "jle",
    "movd",
    "cvtdq2ps",
    "movd",
    "cvtdq2ps",
    "divss",
    "xorps",
    "minss",
    "maxss",
    "movaps",
    "ret",
    "xorps",
    "movaps",
    "ret",
    "movss",
    "ret",
]

RAW_LEVELS_REL = "analysis/gameplay/extracted/data/game_levels.json"
COMPILED_LEVELS_REL = "data/gameplay/levels.json"
ENUM_EVIDENCE_REL = "analysis/parity/fix07_weight_scaling_enum.json"
OWNER_VECTORS_REL = "tests/vectors/fix07_weight_scaling_vectors.json"
P16_VECTORS_REL = "analysis/gameplay/p16_agent32_fam_exe_vectors.json"
EXTRACTED_DIR_REL = "analysis/gameplay/extracted"

EXPECTED_RAW_SHA = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
EXPECTED_COMPILED_SHA = (
    "51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e"
)

GRID_MODES = [0, 1, 2, 3, 4, 127, 254, 255, 256, 257, 258, 65537]
GRID_ALCOHOLS = [
    -2147483648,
    -1000000,
    -100,
    -4,
    -1,
    0,
    1,
    2,
    3,
    4,
    5,
    6,
    7,
    8,
    11,
    12,
    13,
    18,
    24,
    25,
    100,
    1000,
    1000000,
    16777215,
    16777216,
    16777217,
    16777219,
    2147483647,
]
GRID_MAXES = [
    -2147483648,
    -12,
    -1,
    0,
    1,
    2,
    3,
    4,
    6,
    8,
    10,
    12,
    13,
    16,
    24,
    25,
    100,
    1000,
    16777217,
    33554432,
    2147483647,
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[int, str]:
    data = path.read_bytes()
    return len(data), sha256_bytes(data)


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", value))[0]


def bits_to_f32(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def f32_round(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", value))[0]


def formula_scale_bits(mode: int, alcohol: int, alcohol_max: int) -> int:
    """Reference re-statement of the native semantics in Python Float32."""
    masked = mode & 0xFF
    if masked == 0:
        return f32_bits(1.0)
    if masked == 1:
        if alcohol_max <= 0:
            return f32_bits(0.0)
        ratio = f32_round(float(f32_round(float(alcohol))) / f32_round(float(alcohol_max)))
        ratio = f32_round(min(max(ratio, 0.0), 1.0))
        return f32_bits(ratio)
    if masked == 2:
        if alcohol_max <= 0:
            return f32_bits(1.0)
        return f32_bits(2.0 if alcohol * 2 >= alcohol_max else 1.0)
    return f32_bits(1.0)


class PeImage:
    def __init__(self, raw: bytes):
        self.raw = raw
        if len(raw) < 0x100 or raw[:2] != b"MZ":
            raise ValueError("not an MZ image")
        pe = struct.unpack_from("<I", raw, 0x3C)[0]
        if raw[pe : pe + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        coff = pe + 4
        self.machine = struct.unpack_from("<H", raw, coff)[0]
        n_sections = struct.unpack_from("<H", raw, coff + 2)[0]
        opt_size = struct.unpack_from("<H", raw, coff + 16)[0]
        opt = coff + 20
        self.opt_magic = struct.unpack_from("<H", raw, opt)[0]
        self.image_base = struct.unpack_from("<Q", raw, opt + 24)[0]
        self.sections = []
        for i in range(n_sections):
            off = opt + opt_size + i * 40
            name = raw[off : off + 8].rstrip(b"\0").decode("ascii")
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from(
                "<IIII", raw, off + 8
            )
            self.sections.append(
                {
                    "name": name,
                    "va": self.image_base + vaddr,
                    "vsize": vsize,
                    "raw_ptr": raw_ptr,
                    "raw_size": raw_size,
                }
            )

    def locate(self, va: int) -> tuple[int, str]:
        rva = va - self.image_base
        for sec in self.sections:
            vaddr = sec["va"] - self.image_base
            span = max(sec["vsize"], sec["raw_size"])
            if vaddr <= rva < vaddr + span:
                delta = rva - vaddr
                if delta < sec["raw_size"]:
                    return sec["raw_ptr"] + delta, sec["name"]
                raise ValueError(f"VA 0x{va:x} beyond raw data of {sec['name']}")
        raise ValueError(f"VA 0x{va:x} not mapped in any section")

    def read(self, va: int, size: int) -> bytes:
        off, _ = self.locate(va)
        data = self.raw[off : off + size]
        if len(data) != size:
            raise ValueError(f"short read at VA 0x{va:x}")
        return data

    def cstr(self, va: int) -> str:
        off, _ = self.locate(va)
        end = self.raw.find(b"\0", off)
        if end < 0:
            raise ValueError(f"unterminated string at VA 0x{va:x}")
        return self.raw[off:end].decode("ascii")


def decode_enum(pe: PeImage) -> tuple[dict, list[dict]]:
    type_off, _ = pe.locate(ENUM_TYPE_VA)
    type_name = pe.cstr(ENUM_TYPE_VA)
    records: list[dict] = []
    for i, (expected_value, expected_short) in enumerate(ENUM_EXPECTED):
        rec_va = ENUM_ARRAY_VA + i * ENUM_RECORD_SIZE
        rec_off, _ = pe.locate(rec_va)
        rec_bytes = pe.read(rec_va, ENUM_RECORD_SIZE)
        name_ptr, value = struct.unpack("<Qq", rec_bytes)
        name_off, name_section = pe.locate(name_ptr)
        full_name = pe.cstr(name_ptr)
        short_name = full_name.rsplit("::", 1)[-1]
        if value != expected_value or short_name != expected_short:
            raise ValueError(
                f"unexpected enum record {i}: {full_name}={value}"
            )
        records.append(
            {
                "full_name": full_name,
                "index": i,
                "name": short_name,
                "name_file_offset": name_off,
                "name_ptr_va": f"0x{name_ptr:x}",
                "name_section": name_section,
                "record_file_offset": rec_off,
                "record_hex": rec_bytes.hex(),
                "record_va": f"0x{rec_va:x}",
                "value": value,
            }
        )
    array_bytes = pe.read(ENUM_ARRAY_VA, ENUM_RECORD_SIZE * len(ENUM_EXPECTED))
    after_off, _ = pe.locate(
        ENUM_ARRAY_VA + ENUM_RECORD_SIZE * len(ENUM_EXPECTED)
    )
    after_bytes = pe.raw[after_off : after_off + 8]
    raw = pe.raw
    occurrence_checks = {
        "type_name_ascii_occurrences": raw.count(ENUM_TYPE_NAME.encode("ascii")),
        "type_name_utf16le_occurrences": raw.count(
            ENUM_TYPE_NAME.encode("utf-16le")
        ),
        "type_name_ptr_occurrences": [],
        "record_ptr_occurrences": [],
        "full_name_ascii_occurrences": {},
    }
    type_ptr = struct.pack("<Q", ENUM_TYPE_VA)
    pos = 0
    while True:
        hit = raw.find(type_ptr, pos)
        if hit < 0:
            break
        occurrence_checks["type_name_ptr_occurrences"].append(hit)
        pos = hit + 1
    array_ptr = struct.pack("<Q", ENUM_ARRAY_VA)
    pos = 0
    while True:
        hit = raw.find(array_ptr, pos)
        if hit < 0:
            break
        occurrence_checks["record_ptr_occurrences"].append(hit)
        pos = hit + 1
    for rec in records:
        full = rec["full_name"]
        occurrence_checks["full_name_ascii_occurrences"][full] = raw.count(
            full.encode("ascii")
        )
        ptr = int(rec["name_ptr_va"], 16)
        pat = struct.pack("<Q", ptr)
        hits = []
        pos = 0
        while True:
            hit = raw.find(pat, pos)
            if hit < 0:
                break
            hits.append(hit)
            pos = hit + 1
        rec["_name_ptr_occurrences"] = hits

    name_ptr_checks = []
    for rec in records:
        hits = rec.pop("_name_ptr_occurrences")
        name_ptr_checks.append(
            {
                "full_name": rec["full_name"],
                "occurrences": len(hits),
                "at_record_file_offset": hits == [rec["record_file_offset"]],
            }
        )
    occurrence_checks["name_pointer_at_record"] = name_ptr_checks

    evidence = {
        "array_va": f"0x{ENUM_ARRAY_VA:x}",
        "count": len(records),
        "entries": records,
        "record_bytes_sha256": sha256_bytes(array_bytes),
        "record_size": ENUM_RECORD_SIZE,
        "type_name": type_name,
        "type_name_file_offset": type_off,
        "type_name_va": f"0x{ENUM_TYPE_VA:x}",
    }
    corroboration = {
        "occurrences": occurrence_checks,
        "bytes_after_table": after_bytes.hex(),
        "records": records,
        "type_name": type_name,
    }
    return evidence, [corroboration]


def decode_native(pe: PeImage) -> tuple[dict, dict]:
    off, section = pe.locate(NATIVE_VA)
    code = pe.read(NATIVE_VA, NATIVE_LEN)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    instructions = []
    constants: dict[str, dict] = {}
    consumed = 0
    for ins in md.disasm(code, NATIVE_VA):
        consumed += ins.size
        rip_target = None
        for op in ins.operands:
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                rip_target = ins.address + ins.size + op.mem.disp
        entry = {
            "address": f"0x{ins.address:x}",
            "bytes": ins.bytes.hex(),
            "mnemonic": ins.mnemonic,
            "op_str": ins.op_str,
        }
        if rip_target is not None:
            entry["rip_target"] = f"0x{rip_target:x}"
            raw_const = pe.read(rip_target, 4)
            bits = struct.unpack("<I", raw_const)[0]
            key = f"0x{rip_target:x}"
            record = constants.setdefault(
                key,
                {
                    "bits": f"{bits:08x}",
                    "float": struct.unpack("<f", raw_const)[0],
                    "reference_sites": [],
                },
            )
            record["reference_sites"].append(
                f"0x{ins.address:x} {ins.mnemonic}"
            )
        instructions.append(entry)
    if consumed != NATIVE_LEN:
        raise ValueError(
            f"capstone consumed {consumed} bytes, expected {NATIVE_LEN}"
        )
    mnemonics = [ins["mnemonic"] for ins in instructions]
    if mnemonics != NATIVE_MNEMONICS:
        raise ValueError("native instruction mnemonics changed")
    if any(ins["mnemonic"] == "call" for ins in instructions):
        raise ValueError("native weight-scaling function unexpectedly calls")
    native = {
        "file_offset": off,
        "instructions": instructions,
        "instruction_count": len(instructions),
        "length": NATIVE_LEN,
        "section": section,
        "sha256": sha256_bytes(code),
        "va": f"0x{NATIVE_VA:x}",
        "rip_constants": constants,
    }
    if off != NATIVE_FILE_OFFSET or sha256_bytes(code) != NATIVE_SHA256:
        raise ValueError("native weight-scaling bytes do not match pinned hash")
    return native, {"semantics_constants": constants}


class NativeEmulator:
    def __init__(self, pe: PeImage):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        for base in (0x144DED000, 0x146926000, 0x146952000):
            self.uc.mem_map(base, 0x1000)
            off, _ = pe.locate(base)
            self.uc.mem_write(base, pe.raw[off : off + 0x1000])
        self.uc.mem_map(0x70000000, 0x4000)
        self.uc.mem_map(0x50000000, 0x1000)
        self.uc.mem_write(0x50000000, b"\xcc")

    def call(self, mode: int, alcohol: int, alcohol_max: int) -> int:
        stack = 0x70003000 - 8
        self.uc.mem_write(stack, struct.pack("<Q", 0x50000000))
        self.uc.reg_write(UC_X86_REG_RSP, stack)
        self.uc.reg_write(UC_X86_REG_RCX, mode & 0xFFFFFFFFFFFFFFFF)
        self.uc.reg_write(UC_X86_REG_RDX, alcohol & 0xFFFFFFFFFFFFFFFF)
        self.uc.reg_write(UC_X86_REG_R8, alcohol_max & 0xFFFFFFFFFFFFFFFF)
        self.uc.emu_start(NATIVE_VA, 0x50000000, count=512)
        return self.uc.reg_read(UC_X86_REG_XMM0) & 0xFFFFFFFF


def run_harness(exe: Path, cases: list[tuple]) -> list[tuple[str, int, str]]:
    lines = []
    for case in cases:
        if case[0] == "S":
            _, mode, alcohol, maxv = case
            lines.append(f"S {mode} {alcohol} {maxv}")
        else:
            _, mode, wbits, alcohol, maxv = case
            lines.append(f"{case[0]} {mode} {wbits:08x} {alcohol} {maxv}")
    proc = subprocess.run(
        [str(exe)],
        input="\n".join(lines) + "\n",
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"harness failed rc={proc.returncode}: {proc.stderr.strip()}"
        )
    out = []
    result_lines = proc.stdout.strip().splitlines()
    if len(result_lines) != len(cases):
        raise RuntimeError(
            f"harness returned {len(result_lines)} lines for {len(cases)} cases"
        )
    for line in result_lines:
        parts = line.split()
        if len(parts) != 3:
            raise RuntimeError(f"bad harness output line: {line!r}")
        out.append((parts[0], int(parts[1], 16), parts[2]))
    return out


def describe_harness(exe: Path) -> list[tuple[int, str]]:
    proc = subprocess.run(
        [str(exe), "--describe"], text=True, capture_output=True, check=False
    )
    if proc.returncode != 0:
        raise RuntimeError(f"harness --describe failed: {proc.stderr}")
    result = []
    for line in proc.stdout.strip().splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == "enum":
            result.append((int(parts[1]), parts[2]))
    return result


def parse_bool_ok(ok: bool, message: str, failures: list[str]) -> None:
    if not ok:
        failures.append(message)


def skill_id(path: str | None) -> int:
    if not path:
        return 0
    match = re.search(r"DA_FamSkillItem_(\d+)$", path)
    if not match:
        raise ValueError(f"unexpected skill asset path {path!r}")
    return int(match.group(1))


def audit_levels(repo: Path) -> tuple[dict, dict[str, dict], list[dict]]:
    raw_path = repo / RAW_LEVELS_REL
    compiled_path = repo / COMPILED_LEVELS_REL
    raw_bytes = raw_path.read_bytes()
    compiled_bytes = compiled_path.read_bytes()
    raw = json.loads(raw_bytes.decode("utf-8"))
    compiled = json.loads(compiled_bytes.decode("utf-8"))

    enum_full_to_value = {
        f"{ENUM_TYPE_NAME}::{short}": value for value, short in ENUM_EXPECTED
    }
    enum_full_to_short = {
        f"{ENUM_TYPE_NAME}::{short}": short for value, short in ENUM_EXPECTED
    }

    mismatches: list[str] = []
    levels = raw.get("assets", [])
    compiled_levels = compiled["data"]["levels"]
    compiled_by_name = {lv["asset"].rsplit("/", 1)[-1]: lv for lv in compiled_levels}
    raw_by_name = {a["name"]: a for a in levels}
    level_order_ok = compiled["data"]["levelOrder"] == [
        a["asset"] for a in levels
    ]
    if not level_order_ok:
        mismatches.append("compiled levelOrder differs from raw asset order")
    if set(raw_by_name) != set(compiled_by_name):
        mismatches.append("raw/compiled level name sets differ")

    counts = {
        "levels": len(levels),
        "items": 0,
        "combos": 0,
        "total_weight_scaling_occurrences": 0,
        "affected_entries": 0,
        "enum_counts": {"None": 0, "FamAlcoholRatio": 0, "FamAlcoholHalfDouble": 0},
    }
    entries: list[dict] = []
    affected: list[str] = []

    for level_name in sorted(raw_by_name):
        raw_props = raw_by_name[level_name]["properties"]
        comp_level = compiled_by_name[level_name]
        raw_items = raw_props.get("FamSkillItems") or []
        raw_combos = raw_props.get("FamSkillCombos") or []
        comp_items = comp_level.get("famSkillItems") or []
        comp_combos = comp_level.get("famSkillCombos") or []
        if len(raw_items) != len(comp_items):
            mismatches.append(
                f"{level_name}: item count raw={len(raw_items)} compiled={len(comp_items)}"
            )
        if len(raw_combos) != len(comp_combos):
            mismatches.append(
                f"{level_name}: combo count raw={len(raw_combos)} compiled={len(comp_combos)}"
            )

        for i, (r, c) in enumerate(zip(raw_items, comp_items)):
            r_asset = (r.get("SkillItem") or {}).get("asset")
            c_asset = c.get("skillItem")
            if r_asset != c_asset:
                mismatches.append(
                    f"{level_name} item {i}: asset raw={r_asset!r} compiled={c_asset!r}"
                )
            raw_weight = float(r.get("Weight"))
            comp_weight = float(c.get("weight"))
            raw_bits = f32_bits(raw_weight)
            comp_bits = f32_bits(comp_weight)
            if raw_bits != comp_bits:
                mismatches.append(
                    f"{level_name} item {i}: weight bits raw={raw_bits:08x} compiled={comp_bits:08x}"
                )
            if r.get("WeightScaling") != c.get("weightScaling"):
                mismatches.append(
                    f"{level_name} item {i}: WeightScaling raw={r.get('WeightScaling')!r} compiled={c.get('weightScaling')!r}"
                )
            if r.get("ChangeCost") != c.get("changeCost"):
                mismatches.append(
                    f"{level_name} item {i}: ChangeCost raw={r.get('ChangeCost')!r} compiled={c.get('changeCost')!r}"
                )
            token = r.get("WeightScaling")
            if token not in enum_full_to_value:
                mismatches.append(f"{level_name} item {i}: unknown token {token!r}")
                continue
            short = enum_full_to_short[token]
            entry = {
                "level": level_name,
                "table": "item",
                "index": i,
                "item_id": skill_id(r_asset),
                "partner_id": 0,
                "random_pair": False,
                "weight": raw_weight,
                "weight_bits": f"{raw_bits:08x}",
                "raw_weight_scaling": token,
                "compiled_weight_scaling": c.get("weightScaling"),
                "compiled_weight_bits": f"{comp_bits:08x}",
                "enum_name": short,
                "enum_value": enum_full_to_value[token],
            }
            entries.append(entry)
            counts["items"] += 1
            counts["total_weight_scaling_occurrences"] += 1
            counts["enum_counts"][short] = counts["enum_counts"].get(short, 0) + 1
            if short != "None":
                counts["affected_entries"] += 1
                affected.append(f"{level_name} item {i}")

        for i, (r, c) in enumerate(zip(raw_combos, comp_combos)):
            r_pair = bool(r.get("bRandomPair"))
            c_pair = bool(c.get("randomPair"))
            if r_pair != c_pair:
                mismatches.append(
                    f"{level_name} combo {i}: randomPair raw={r_pair} compiled={c_pair}"
                )
            r_asset = (r.get("SkillItem") or {}).get("asset")
            r_partner = (r.get("PartnerSkillItem") or {}).get("asset")
            c_asset = c.get("skillItem")
            c_partner = c.get("partnerSkillItem")
            if r_asset != c_asset:
                mismatches.append(
                    f"{level_name} combo {i}: skillItem raw={r_asset!r} compiled={c_asset!r}"
                )
            if r_partner != c_partner:
                mismatches.append(
                    f"{level_name} combo {i}: partner raw={r_partner!r} compiled={c_partner!r}"
                )
            raw_weight = float(r.get("Weight"))
            comp_weight = float(c.get("weight"))
            raw_bits = f32_bits(raw_weight)
            comp_bits = f32_bits(comp_weight)
            if raw_bits != comp_bits:
                mismatches.append(
                    f"{level_name} combo {i}: weight bits raw={raw_bits:08x} compiled={comp_bits:08x}"
                )
            if r.get("WeightScaling") != c.get("weightScaling"):
                mismatches.append(
                    f"{level_name} combo {i}: WeightScaling raw={r.get('WeightScaling')!r} compiled={c.get('weightScaling')!r}"
                )
            if r.get("ChangeCost") != c.get("changeCost"):
                mismatches.append(
                    f"{level_name} combo {i}: ChangeCost raw={r.get('ChangeCost')!r} compiled={c.get('changeCost')!r}"
                )
            token = r.get("WeightScaling")
            if token not in enum_full_to_value:
                mismatches.append(f"{level_name} combo {i}: unknown token {token!r}")
                continue
            short = enum_full_to_short[token]
            entry = {
                "level": level_name,
                "table": "combo",
                "index": i,
                "item_id": skill_id(r_asset),
                "partner_id": skill_id(r_partner),
                "random_pair": r_pair,
                "weight": raw_weight,
                "weight_bits": f"{raw_bits:08x}",
                "raw_weight_scaling": token,
                "compiled_weight_scaling": c.get("weightScaling"),
                "compiled_weight_bits": f"{comp_bits:08x}",
                "enum_name": short,
                "enum_value": enum_full_to_value[token],
            }
            entries.append(entry)
            counts["combos"] += 1
            counts["total_weight_scaling_occurrences"] += 1
            counts["enum_counts"][short] = counts["enum_counts"].get(short, 0) + 1
            if short != "None":
                counts["affected_entries"] += 1
                affected.append(f"{level_name} combo {i}")

    summary = {
        "raw": {
            "path": RAW_LEVELS_REL,
            "bytes": len(raw_bytes),
            "sha256": sha256_bytes(raw_bytes),
        },
        "compiled": {
            "path": COMPILED_LEVELS_REL,
            "bytes": len(compiled_bytes),
            "sha256": sha256_bytes(compiled_bytes),
        },
        "counts": counts,
        "affected_entries": affected,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches[:20],
        "level_order_ok": level_order_ok,
        "compiled_counts_block": compiled.get("counts"),
        "compiled_source": compiled.get("source"),
        "levels": len(levels),
    }
    entry_map = {
        (e["level"], e["table"], e["index"]): e for e in entries
    }
    return summary, entry_map, entries


def audit_fresh_extract(repo: Path, fresh: Path) -> dict:
    ref = repo / EXTRACTED_DIR_REL
    fresh_files: dict[str, bytes] = {}
    for base, _dirs, files in os.walk(fresh):
        for name in files:
            path = Path(base) / name
            rel = path.relative_to(fresh).as_posix()
            fresh_files[rel] = path.read_bytes()
    ref_files: dict[str, bytes] = {}
    for base, _dirs, files in os.walk(ref):
        for name in files:
            path = Path(base) / name
            rel = path.relative_to(ref).as_posix()
            ref_files[rel] = path.read_bytes()
    common = sorted(set(fresh_files) & set(ref_files))
    diff = [rel for rel in common if fresh_files[rel] != ref_files[rel]]
    fresh_raw = fresh_files.get("data/game_levels.json")
    ref_raw = ref_files.get("data/game_levels.json")
    fresh_index = fresh_files.get("index.json")
    ref_index = ref_files.get("index.json")
    index_json_equal = (
        json.loads(fresh_index.decode("utf-8"))
        == json.loads(ref_index.decode("utf-8"))
        if fresh_index is not None and ref_index is not None
        else False
    )
    return {
        "fresh_path": fresh.as_posix(),
        "fresh_files": len(fresh_files),
        "reference_files": len(ref_files),
        "same_file_names": set(fresh_files) == set(ref_files),
        "data_files": len([k for k in fresh_files if k != "index.json"]),
        "byte_identical_files": len(common) - len(diff),
        "byte_different_files": diff,
        "fresh_game_levels": {
            "bytes": len(fresh_raw or b""),
            "sha256": sha256_bytes(fresh_raw or b""),
            "byte_identical_to_committed": fresh_raw == ref_raw,
        },
        "fresh_index": {
            "bytes": len(fresh_index or b""),
            "sha256": sha256_bytes(fresh_index or b""),
            "committed_bytes": len(ref_index or b""),
            "committed_sha256": sha256_bytes(ref_index or b""),
            "json_equal": index_json_equal,
            "fresh_crlf_lines": (fresh_index or b"").count(b"\r\n"),
            "fresh_lf_lines": (fresh_index or b"").count(b"\n"),
            "committed_crlf_lines": (ref_index or b"").count(b"\r\n"),
            "committed_lf_lines": (ref_index or b"").count(b"\n"),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=str(REPO_ROOT))
    parser.add_argument(
        "--exe",
        default=(
            "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
            "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
        ),
    )
    parser.add_argument("--cpp-harness", required=True)
    parser.add_argument("--fresh-extract", default="")
    parser.add_argument(
        "--write",
        action="store_true",
        help="write JSON evidence to --out",
    )
    parser.add_argument(
        "--out",
        default="reports/evidence/fix07/agent3/fix07_agent3_independent_verification.json",
    )
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    exe_path = Path(args.exe)
    harness = Path(args.cpp_harness).resolve()
    failures: list[str] = []

    raw = exe_path.read_bytes()
    if len(raw) != EXE_BYTES or sha256_bytes(raw) != EXE_SHA256:
        raise ValueError("original exe size/sha256 mismatch")
    pe = PeImage(raw)
    if pe.machine != 0x8664 or pe.opt_magic != 0x20B:
        raise ValueError("not a PE32+ x64 image")

    enum_evidence, corroboration = decode_enum(pe)
    native_evidence, native_extra = decode_native(pe)
    emulator = NativeEmulator(pe)

    # --- C++ harness enum names ---
    harness_enums = describe_harness(harness)
    expected_enums = [(value, short) for value, short in ENUM_EXPECTED]
    if harness_enums != expected_enums:
        failures.append(
            f"harness enum names {harness_enums} != {expected_enums}"
        )

    # --- 1. grid: native Unicorn vs candidate C++ vs Python formula ---
    grid_cases = []
    for mode in GRID_MODES:
        for alcohol in GRID_ALCOHOLS:
            for maxv in GRID_MAXES:
                grid_cases.append(("S", mode, alcohol, maxv))
    harness_grid = run_harness(harness, grid_cases)
    grid_mismatches = []
    grid_formula_mismatches = []
    unicon_grid_bits: list[int] = []
    for case, (kind, cpp_bits, _cpp_double) in zip(grid_cases, harness_grid):
        _, mode, alcohol, maxv = case
        emu_bits = emulator.call(mode, alcohol, maxv)
        unicon_grid_bits.append(emu_bits)
        if kind != "S" or cpp_bits != emu_bits:
            if len(grid_mismatches) < 20:
                grid_mismatches.append(
                    {
                        "mode": mode,
                        "alcohol": alcohol,
                        "max": maxv,
                        "unicorn_bits": f"{emu_bits:08x}",
                        "cpp_bits": f"{cpp_bits:08x}",
                    }
                )
        formula_bits = formula_scale_bits(mode, alcohol, maxv)
        if formula_bits != emu_bits and len(grid_formula_mismatches) < 20:
            grid_formula_mismatches.append(
                {
                    "mode": mode,
                    "alcohol": alcohol,
                    "max": maxv,
                    "unicorn_bits": f"{emu_bits:08x}",
                    "formula_bits": f"{formula_bits:08x}",
                }
            )
    if grid_mismatches:
        failures.append(
            f"grid unicorn-vs-cpp mismatches: {len(grid_mismatches)}"
        )
    if grid_formula_mismatches:
        failures.append(
            f"grid unicorn-vs-formula mismatches: {len(grid_formula_mismatches)}"
        )

    # --- 2. owner enum_formula_vectors ---
    owner_vectors_path = repo / OWNER_VECTORS_REL
    owner_vectors_bytes = owner_vectors_path.read_bytes()
    owner_vectors = json.loads(owner_vectors_bytes.decode("utf-8"))
    formula_vectors = owner_vectors.get("enum_formula_vectors", [])
    formula_cases = [
        ("S", int(v["value"]), int(v["fam_alcohol"]), int(v["fam_alcohol_max"]))
        for v in formula_vectors
    ]
    harness_formula = run_harness(harness, formula_cases)
    formula_mismatches = []
    for v, case, harness_result in zip(
        formula_vectors, formula_cases, harness_formula
    ):
        _, mode, alcohol, maxv = case
        emu_bits = emulator.call(mode, alcohol, maxv)
        expected = int(v["expected_bits"], 16)
        cpp_bits = harness_result[1]
        if not (emu_bits == expected == cpp_bits):
            if len(formula_mismatches) < 20:
                formula_mismatches.append(
                    {
                        "name": v.get("name"),
                        "alcohol": alcohol,
                        "max": maxv,
                        "expected": f"{expected:08x}",
                        "unicorn": f"{emu_bits:08x}",
                        "cpp": f"{cpp_bits:08x}",
                    }
                )
    if formula_mismatches:
        failures.append(
            f"owner enum_formula_vectors mismatches: {len(formula_mismatches)}"
        )
    two_of_three_cases = {}
    for mode, name in expected_enums:
        for alcohol, maxv in ((6, 12), (12, 12)):
            two_of_three_cases[f"mode{mode}_{name}_{alcohol}/{maxv}"] = (
                f"{emulator.call(mode, alcohol, maxv):08x}"
            )

    # --- 3. p16 native executable vectors (150 weight_scaling) ---
    p16_path = repo / P16_VECTORS_REL
    p16_bytes = p16_path.read_bytes()
    p16 = json.loads(p16_bytes.decode("utf-8"))
    p16_ws = p16["vectors"]["weight_scaling"]
    p16_cases = [
        (
            "S",
            int(v["mode"]),
            int(v["fam_alcohol"]),
            int(v["fam_alcohol_max"]),
        )
        for v in p16_ws
    ]
    harness_p16 = run_harness(harness, p16_cases)
    p16_mismatches = []
    for v, case, harness_result in zip(p16_ws, p16_cases, harness_p16):
        _, mode, alcohol, maxv = case
        emu_bits = emulator.call(mode, alcohol, maxv)
        expected = int(v["expected_bits"], 16)
        cpp_bits = harness_result[1]
        if not (emu_bits == expected == cpp_bits):
            if len(p16_mismatches) < 20:
                p16_mismatches.append(
                    {
                        "mode": mode,
                        "alcohol": alcohol,
                        "max": maxv,
                        "expected": f"{expected:08x}",
                        "unicorn": f"{emu_bits:08x}",
                        "cpp": f"{cpp_bits:08x}",
                    }
                )
    if p16_mismatches:
        failures.append(f"p16 weight_scaling vector mismatches: {len(p16_mismatches)}")

    # --- 4. cooked data audit + owner vectors entries ---
    data_summary, entry_map, entries = audit_levels(repo)
    if data_summary["mismatch_count"] != 0:
        failures.append("raw-vs-compiled level mismatches present")

    owner_entries = owner_vectors.get("entries", [])
    owner_entry_map = {
        (e["level"], e["table"], int(e["index"])): e for e in owner_entries
    }
    entry_mismatches = []
    scale_mismatches = []
    effective_mismatches = []
    scale_checks = 0
    effective_checks = 0
    entry_cases = []
    entry_meta = []
    if set(owner_entry_map) != set(entry_map):
        entry_mismatches.append(
            {
                "location_set_equal": False,
                "owner_count": len(owner_entry_map),
                "mine_count": len(entry_map),
            }
        )
    compare_fields = [
        "item_id",
        "partner_id",
        "random_pair",
        "weight_bits",
        "raw_weight_scaling",
        "compiled_weight_scaling",
        "compiled_weight_bits",
        "enum_name",
        "enum_value",
    ]
    for key in sorted(entry_map):
        mine = entry_map[key]
        owner = owner_entry_map.get(key)
        if owner is None:
            continue
        diffs = []
        for field in compare_fields:
            if mine[field] != owner.get(field):
                diffs.append((field, mine[field], owner.get(field)))
        if abs(float(mine["weight"]) - float(owner.get("weight", -999))) > 1e-12:
            diffs.append(("weight", mine["weight"], owner.get("weight")))
        if diffs:
            entry_mismatches.append({"location": list(key), "diffs": diffs[:10]})
        for sv in owner.get("scale_vectors", []):
            alcohol = int(sv["fam_alcohol"])
            maxv = int(sv["fam_alcohol_max"])
            mode = int(mine["enum_value"])
            weight_bits = int(mine["weight_bits"], 16)
            entry_cases.append(("S", mode, alcohol, maxv))
            entry_cases.append(("E", mode, weight_bits, alcohol, maxv))
            entry_cases.append(("C", mode, weight_bits, alcohol, maxv))
            entry_meta.append((key, mode, weight_bits, alcohol, maxv, sv))
    harness_entries = run_harness(harness, entry_cases)
    harness_iter = iter(harness_entries)
    for key, mode, weight_bits, alcohol, maxv, sv in entry_meta:
        s_result = next(harness_iter)
        e_result = next(harness_iter)
        c_result = next(harness_iter)
        emu_bits = emulator.call(mode, alcohol, maxv)
        expected_scale = int(sv["scale_bits"], 16)
        scale_checks += 1
        if not (
            emu_bits == expected_scale == s_result[1]
        ):
            if len(scale_mismatches) < 20:
                scale_mismatches.append(
                    {
                        "location": list(key),
                        "alcohol": alcohol,
                        "max": maxv,
                        "expected": f"{expected_scale:08x}",
                        "unicorn": f"{emu_bits:08x}",
                        "cpp": f"{s_result[1]:08x}",
                    }
                )
        weight = bits_to_f32(weight_bits)
        scale = bits_to_f32(emu_bits)
        expected_effective = int(sv["effective_bits"], 16)
        prev_expected_bits = f32_bits(f32_round(weight * scale))
        effective_checks += 1
        if not (
            expected_effective == prev_expected_bits == e_result[1] == c_result[1]
        ):
            if len(effective_mismatches) < 20:
                effective_mismatches.append(
                    {
                        "location": list(key),
                        "alcohol": alcohol,
                        "max": maxv,
                        "expected": f"{expected_effective:08x}",
                        "formula": f"{prev_expected_bits:08x}",
                        "cpp_entry": f"{e_result[1]:08x}",
                        "cpp_combo": f"{c_result[1]:08x}",
                    }
                )
    if entry_mismatches:
        failures.append(
            f"owner entry metadata mismatches: {len(entry_mismatches)}"
        )
    if scale_mismatches:
        failures.append(f"owner scale vector mismatches: {len(scale_mismatches)}")
    if effective_mismatches:
        failures.append(
            f"owner effective weight mismatches: {len(effective_mismatches)}"
        )
    if sorted(owner_vectors.get("affected_entries", [])) != sorted(
        data_summary["affected_entries"]
    ):
        failures.append("owner affected_entries differs from independent parse")
    if owner_vectors.get("counts") != data_summary["counts"]:
        failures.append("owner counts block differs from independent parse")

    # --- 5. owner source hashes and enum block ---
    sources = owner_vectors.get("sources", {})
    expected_sources = {
        "raw_cooked_game_levels": {
            "path": RAW_LEVELS_REL,
            "bytes": data_summary["raw"]["bytes"],
            "sha256": data_summary["raw"]["sha256"],
        },
        "compiled_levels_json": {
            "path": COMPILED_LEVELS_REL,
            "bytes": data_summary["compiled"]["bytes"],
            "sha256": data_summary["compiled"]["sha256"],
        },
        "enum_evidence": {
            "path": ENUM_EVIDENCE_REL,
            "bytes": sha256_file(repo / ENUM_EVIDENCE_REL)[0],
            "sha256": sha256_file(repo / ENUM_EVIDENCE_REL)[1],
        },
        "exe": {"bytes": len(raw), "sha256": sha256_bytes(raw)},
        "native_exe_vectors": {
            "path": P16_VECTORS_REL,
            "bytes": len(p16_bytes),
            "sha256": sha256_bytes(p16_bytes),
            "total_vectors": p16.get("total"),
            "weight_scaling_matched": len(p16_ws),
            "weight_scaling_vectors": len(p16_ws),
        },
    }
    source_mismatches = []
    for key, expected in expected_sources.items():
        owner_val = sources.get(key)
        if owner_val != expected:
            source_mismatches.append(
                {"field": key, "expected": expected, "owner": owner_val}
            )
    for key, owner_val in sources.items():
        if key not in expected_sources:
            source_mismatches.append({"field": key, "unexpected": owner_val})
    if source_mismatches:
        failures.append("owner sources block mismatch")

    owner_enum = owner_vectors.get("enum", [])
    expected_owner_enum = [
        {
            "full_name": rec["full_name"],
            "name": rec["name"],
            "name_ptr_va": rec["name_ptr_va"],
            "record_va": rec["record_va"],
            "value": rec["value"],
        }
        for rec in enum_evidence["entries"]
    ]
    if owner_enum != expected_owner_enum:
        failures.append("owner vectors enum block differs from decoded UEnum")

    # --- 6. owner enum evidence JSON cross-check ---
    parity_path = repo / ENUM_EVIDENCE_REL
    parity = json.loads(parity_path.read_text(encoding="utf-8"))
    my_enum_for_parity = dict(enum_evidence)
    my_enum_for_parity.pop("type_name_file_offset")
    parity_mismatches = []
    if parity.get("enum") != my_enum_for_parity:
        parity_mismatches.append(
            {"field": "enum", "expected": my_enum_for_parity, "owner": parity.get("enum")}
        )
    expected_native_block = {
        "bytes_sha256": native_evidence["sha256"],
        "file_offset": native_evidence["file_offset"],
        "length": native_evidence["length"],
        "section": native_evidence["section"],
        "va": native_evidence["va"],
    }
    if parity.get("native_weight_scaling_function") != expected_native_block:
        parity_mismatches.append(
            {
                "field": "native_weight_scaling_function",
                "expected": expected_native_block,
                "owner": parity.get("native_weight_scaling_function"),
            }
        )
    expected_exe_block = {
        "bytes": len(raw),
        "image_base": f"0x{pe.image_base:x}",
        "path": exe_path.name,
        "sha256": sha256_bytes(raw),
    }
    if parity.get("exe") != expected_exe_block:
        parity_mismatches.append(
            {"field": "exe", "expected": expected_exe_block, "owner": parity.get("exe")}
        )
    expected_expected_block = {
        "entries": [
            {"full_name": rec["full_name"], "value": rec["value"]}
            for rec in enum_evidence["entries"]
        ],
        "native_sha256": native_evidence["sha256"],
        "type_name": enum_evidence["type_name"],
    }
    if parity.get("expected") != expected_expected_block:
        parity_mismatches.append(
            {
                "field": "expected",
                "expected": expected_expected_block,
                "owner": parity.get("expected"),
            }
        )
    if parity_mismatches:
        failures.append("owner enum evidence JSON differs from independent decode")
    if not (
        parity.get("ok") is True
        and all(bool(v) for v in parity.get("checks", {}).values())
    ):
        failures.append("owner enum evidence ok/checks not all true")

    # --- 7. fresh extractor comparison (optional) ---
    fresh_summary = None
    if args.fresh_extract:
        fresh_summary = audit_fresh_extract(repo, Path(args.fresh_extract).resolve())
        if not fresh_summary["same_file_names"]:
            failures.append("fresh extractor file set differs from committed")
        if fresh_summary["fresh_game_levels"]["byte_identical_to_committed"] is not True:
            failures.append("fresh game_levels.json not byte-identical")
        if fresh_summary["byte_different_files"] != ["index.json"]:
            failures.append(
                f"unexpected byte-different fresh files: {fresh_summary['byte_different_files']}"
            )
        if fresh_summary["fresh_index"]["json_equal"] is not True:
            failures.append("fresh index.json JSON content differs")
        if set(fresh_summary["byte_different_files"]) - {"index.json"}:
            failures.append("fresh extractor data file content differs")

    # --- 8. misc sanity checks on commits/functions ---
    check_static = {
        "exe_size_sha256": len(raw) == EXE_BYTES and sha256_bytes(raw) == EXE_SHA256,
        "enum_record_bytes_sha256": enum_evidence["record_bytes_sha256"]
        == "6cff4058f1d36100edf04587c6e064e42d30133b62ef1415184cbc4df58e6b0b",
        "enum_corroboration": (
            corroboration[0]["occurrences"]["type_name_ascii_occurrences"] == 4
            and corroboration[0]["occurrences"]["type_name_utf16le_occurrences"] == 1
            and corroboration[0]["occurrences"]["type_name_ptr_occurrences"]
            == [0x8743F78, 0x8743F80]
            and all(
                v == 1
                for v in corroboration[0]["occurrences"]["full_name_ascii_occurrences"].values()
            )
            and all(
                c["occurrences"] == 1 and c["at_record_file_offset"]
                for c in corroboration[0]["occurrences"]["name_pointer_at_record"]
            )
            and corroboration[0]["bytes_after_table"] == "0000000000000000"
        ),
        "native_bytes": (
            native_evidence["sha256"] == NATIVE_SHA256
            and native_evidence["file_offset"] == NATIVE_FILE_OFFSET
            and native_evidence["section"] == NATIVE_SECTION
            and native_evidence["length"] == NATIVE_LEN
        ),
        "native_constants": sorted(
            (k, v["bits"], v["float"])
            for k, v in native_evidence["rip_constants"].items()
        )
        == [
            ("0x146926338", "3f800000", 1.0),
            ("0x146952df8", "40000000", 2.0),
        ],
        "data_counts": data_summary["counts"]
        == {
            "levels": 5,
            "items": 51,
            "combos": 30,
            "total_weight_scaling_occurrences": 81,
            "affected_entries": 9,
            "enum_counts": {
                "None": 72,
                "FamAlcoholRatio": 0,
                "FamAlcoholHalfDouble": 9,
            },
        },
        "data_hashes": (
            data_summary["raw"]["sha256"] == EXPECTED_RAW_SHA
            and data_summary["compiled"]["sha256"] == EXPECTED_COMPILED_SHA
        ),
        "owner_vector_counts": (
            len(owner_entries) == 81
            and len(formula_vectors) == 30
            and scale_checks == 486
            and effective_checks == 486
        ),
    }
    if not check_static["native_constants"]:
        failures.append("native RIP constants not decoded as 1.0f/2.0f")
    for key in (
        "exe_size_sha256",
        "enum_record_bytes_sha256",
        "enum_corroboration",
        "native_bytes",
        "data_counts",
        "data_hashes",
        "owner_vector_counts",
    ):
        if not check_static[key]:
            failures.append(f"static check failed: {key}")

    # uid checks used to verify `used_by` field shape robustly
    evidence = {
        "schema": "dg.fix07.agent3.independent_verification/1",
        "task": "fix07",
        "agent": 3,
        "role": "helper",
        "exe": {
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "machine": f"0x{pe.machine:x}",
            "image_base": f"0x{pe.image_base:x}",
            "sections": [
                {
                    "name": s["name"],
                    "va": f"0x{s['va']:x}",
                    "vsize": s["vsize"],
                    "raw_ptr": s["raw_ptr"],
                    "raw_size": s["raw_size"],
                }
                for s in pe.sections
            ],
        },
        "enum": {
            **enum_evidence,
            "corroboration": corroboration[0],
        },
        "native_weight_scaling_function": {
            **native_evidence,
            "semantics": {
                "mode0": "1.0f",
                "mode1_FamAlcoholRatio": "max<=0 ? 0.0f : float32 clamp(float32(alcohol)/float32(max), 0, 1)",
                "mode2_FamAlcoholHalfDouble": "max<=0 ? 1.0f : (int64(alcohol)*2 >= int64(max) ? 2.0f : 1.0f)",
                "other": "1.0f",
            },
            **native_extra,
        },
        "cpp_harness": {
            "describe_enums": harness_enums,
            "compiled_with": "g++ 14.2.0 -std=c++17 -O2 -ffp-contract=off against built libdg_gameplay_rules/data/text",
            "grid": {
                "modes": GRID_MODES,
                "alcohols": GRID_ALCOHOLS,
                "alcohol_max_values": GRID_MAXES,
                "cases": len(grid_cases),
                "unicorn_cpp_mismatches": len(grid_mismatches),
                "unicorn_formula_mismatches": len(grid_formula_mismatches),
                "sample_mismatches": grid_mismatches,
                "sample_formula_mismatches": grid_formula_mismatches,
            },
            "owner_formula_vectors": {
                "cases": len(formula_vectors),
                "mismatches": len(formula_mismatches),
                "sample_mismatches": formula_mismatches,
            },
            "p16_weight_scaling_vectors": {
                "cases": len(p16_ws),
                "mismatches": len(p16_mismatches),
                "sample_mismatches": p16_mismatches,
            },
            "owner_entry_scale_vectors": {
                "cases": scale_checks,
                "mismatches": len(scale_mismatches),
                "sample_mismatches": scale_mismatches,
            },
            "owner_entry_effective_vectors": {
                "cases": effective_checks,
                "mismatches": len(effective_mismatches),
                "sample_mismatches": effective_mismatches,
            },
            "emoji_modes_6_12_and_12_12": two_of_three_cases,
            "total_emulated_calls": (
                len(grid_cases)
                + len(formula_vectors)
                + len(p16_ws)
                + scale_checks
            ),
        },
        "data": {
            **data_summary,
            "owner_entries_compared": len(owner_entries),
            "entry_metadata_mismatches": len(entry_mismatches),
            "entry_metadata_sample": entry_mismatches[:10],
            "owner_affected_entries": owner_vectors.get("affected_entries"),
            "owner_counts": owner_vectors.get("counts"),
            "owner_sources": sources,
            "owner_source_mismatches": source_mismatches,
            "owner_enum_block": owner_enum,
            "owner_enum_expected": expected_owner_enum,
        },
        "owner_enum_evidence": {
            "path": ENUM_EVIDENCE_REL,
            "bytes": sha256_file(parity_path)[0],
            "sha256": sha256_file(parity_path)[1],
            "mismatches": parity_mismatches,
        },
        "fresh_extraction": fresh_summary,
        "checks": check_static,
        "failures": failures,
        "ok": not failures,
    }

    text = json.dumps(evidence, indent=1, sort_keys=True) + "\n"
    if args.write:
        out = repo / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {args.out} bytes={len(text.encode('utf-8'))} sha256={sha256_bytes(text.encode('utf-8'))}")
    print(
        "summary: enum="
        + ",".join(f"{rec['name']}={rec['value']}" for rec in enum_evidence["entries"])
        + f" native_sha={native_evidence['sha256'][:12]}"
        + f" grid={len(grid_cases)}/{len(grid_mismatches)}"
        + f" formula={len(formula_vectors)}/{len(formula_mismatches)}"
        + f" p16_ws={len(p16_ws)}/{len(p16_mismatches)}"
        + f" scale={scale_checks}/{len(scale_mismatches)}"
        + f" effective={effective_checks}/{len(effective_mismatches)}"
        + f" entries={len(owner_entries)}/{len(entry_mismatches)}"
        + f" raw_compiled_mismatches={data_summary['mismatch_count']}"
        + f" enum_evidence_mismatches={len(parity_mismatches)}"
        + f" fresh={'yes' if fresh_summary else 'no'}"
        + f" failures={len(failures)}"
    )
    for failure in failures:
        print(f"FAIL: {failure}", file=sys.stderr)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
