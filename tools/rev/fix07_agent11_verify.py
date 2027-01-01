#!/usr/bin/env python3
"""fix07 helper agent-11: independent verification of the WeightScaling fix.

This tool deliberately does not reuse the owner's probe/generator code.  It
re-derives every fact from the shipped original artifacts and the fresh C++
build:

  1. Parses the original Win64 shipping executable PE section table itself
     (pefile) and decodes UEnum EBCS_FamSkillWeightScaling at VA
     0x1478ea2c8: 3 x {char* full_name; int64 value}.  Cross-checks the
     committed analysis/parity/fix07_weight_scaling_enum.json.
  2. Extracts the native weight-scaling function at VA 0x144ded240
     (107 bytes), verifies its SHA-256 and float constants
     (1.0f / 2.0f), disassembles it with Capstone, and emulates the real
     x86-64 body with Unicorn over an input grid and over every committed
     native/vector expectation.
  3. Compiles a tiny fresh C++ harness that calls the real
     dg::gameplay::rules::fam_weight_scaling_multiplier and
     dg::gameplay::data enum/name code from the candidate build libraries
     and compares its float32 outputs bit-for-bit against the emulated
     native function.
  4. Reads the raw cooked BCS_GameLevelDataAsset export
     (analysis/gameplay/extracted/data/game_levels.json) and the compiled
     data/gameplay/levels.json, independently counts WeightScaling across
     all 5 levels / 51 items / 30 combos, compares every item/combo field
     (0 mismatches), and cross-checks tests/vectors/fix07_weight_scaling_vectors.json.
  5. Optionally hashes a fresh re-extraction of game_levels.json produced
     by GameplayExtractor from the original game cache (--fresh-extracted).

Usage (from repo root, build libs present in ../work/fix07-build/lib):
  python tools/rev/fix07_agent11_verify.py \
      --build-lib ../work/fix07-build/lib \
      --fresh-extracted <path/to/fresh/data/game_levels.json> \
      --out reports/evidence/fix07/agent11/fix07_agent11_independent_verification.json

Exit code 0 iff every independent check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import capstone
import pefile
import unicorn
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
from unicorn.x86_const import (
    UC_X86_REG_RCX,
    UC_X86_REG_RDX,
    UC_X86_REG_R8,
    UC_X86_REG_RIP,
    UC_X86_REG_RSP,
    UC_X86_REG_XMM0,
)

REPO = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_BYTES = 151393064
ENUM_TABLE_VA = 0x1478EA2C8
ENUM_TYPE_NAME_VA = 0x1478EA460
NATIVE_FN_VA = 0x144DED240
NATIVE_FN_LEN = 107
NATIVE_FN_SHA256 = "57f5a89c5d0ff80e7afb2c6148cdb0599bda44b5f762c06f903360a7337503d5"
ENUM_RECORD_SHA256 = "6cff4058f1d36100edf04587c6e064e42d30133b62ef1415184cbc4df58e6b0b"
RAW_REL = "analysis/gameplay/extracted/data/game_levels.json"
RAW_SHA256 = "d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705"
COMPILED_REL = "data/gameplay/levels.json"
COMPILED_SHA256 = "51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e"
ENUM_JSON_REL = "analysis/parity/fix07_weight_scaling_enum.json"
VECTORS_JSON_REL = "tests/vectors/fix07_weight_scaling_vectors.json"
P16_VECTORS_REL = "analysis/gameplay/p16_agent32_fam_exe_vectors.json"
P16_VECTORS_SHA256 = (
    "10c987b2d1961a9d58d17574fe7423117aa5e08c7a45fd93b19cdf4f7231220a"
)
EXPECTED_AFFECTED = [
    "DA_GameLevel_03 item 8",
    "DA_GameLevel_03 combo 2",
    "DA_GameLevel_03 combo 3",
    "DA_GameLevel_03 combo 4",
    "DA_GameLevel_04 item 7",
    "DA_GameLevel_04 combo 8",
    "DA_GameLevel_04 combo 9",
    "DA_GameLevel_04 combo 10",
    "DA_GameLevel_05 item 7",
]
EXPECTED_ENUM = [
    ("EBCS_FamSkillWeightScaling::None", 0),
    ("EBCS_FamSkillWeightScaling::FamAlcoholRatio", 1),
    ("EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble", 2),
]

FAILURES: list[str] = []


def check(cond: bool, message: str) -> None:
    if not cond:
        FAILURES.append(message)
        print(f"FAIL: {message}", file=sys.stderr)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bits_of_f32(value: float) -> str:
    return f"{struct.unpack('<I', struct.pack('<f', value))[0]:08x}"


def f32_from_bits(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


class PeImage:
    def __init__(self, raw: bytes):
        self.raw = raw
        self.pe = pefile.PE(data=raw, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = []
        for section in self.pe.sections:
            name = section.Name.rstrip(b"\x00").decode("ascii", "replace")
            self.sections.append(
                (
                    name,
                    self.base + section.VirtualAddress,
                    max(section.Misc_VirtualSize, section.SizeOfRawData),
                    section.PointerToRawData,
                    section.SizeOfRawData,
                )
            )

    def va_to_offset(self, va: int, length: int = 1) -> tuple[int, str]:
        for name, start, vsize, raw_ptr, raw_size in self.sections:
            if start <= va < start + max(vsize, raw_size):
                off = raw_ptr + (va - start)
                if off + length <= len(self.raw) and off + length <= raw_ptr + raw_size:
                    return off, name
        raise ValueError(f"VA {va:#x} not mapped in raw PE data")

    def read(self, va: int, length: int) -> bytes:
        off, _ = self.va_to_offset(va, length)
        return self.raw[off : off + length]

    def read_cstr(self, va: int, max_len: int = 256) -> tuple[str, int]:
        off, _ = self.va_to_offset(va, 1)
        end = self.raw.find(b"\x00", off, off + max_len)
        if end < 0:
            raise ValueError(f"unterminated C string at {va:#x}")
        return self.raw[off:end].decode("ascii"), off


def verify_enum(img: PeImage) -> dict:
    type_name, type_off = img.read_cstr(ENUM_TYPE_NAME_VA)
    check(type_name == "EBCS_FamSkillWeightScaling",
          f"UEnum type name mismatch: {type_name!r}")
    record_bytes = img.read(ENUM_TABLE_VA, 16 * 3)
    record_sha = sha256_bytes(record_bytes)
    check(record_sha == ENUM_RECORD_SHA256,
          f"UEnum record bytes sha256 mismatch: {record_sha}")
    entries = []
    for index in range(3):
        rec_va = ENUM_TABLE_VA + index * 16
        rec = record_bytes[index * 16 : (index + 1) * 16]
        name_ptr, value = struct.unpack("<Qq", rec)
        full_name, name_off = img.read_cstr(name_ptr)
        entries.append(
            {
                "index": index,
                "record_va": f"{rec_va:#x}",
                "record_hex": rec.hex(),
                "name_ptr_va": f"{name_ptr:#x}",
                "name_file_offset": name_off,
                "full_name": full_name,
                "value": value,
            }
        )
    check(
        [(e["full_name"], e["value"]) for e in entries] == EXPECTED_ENUM,
        f"UEnum entries mismatch: {entries}",
    )
    result = {
        "array_va": f"{ENUM_TABLE_VA:#x}",
        "count": 3,
        "type_name": type_name,
        "type_name_va": f"{ENUM_TYPE_NAME_VA:#x}",
        "type_name_file_offset": type_off,
        "record_size": 16,
        "record_bytes_sha256": record_sha,
        "entries": entries,
    }

    # Cross-check the owner's committed enum evidence JSON.
    enum_json_path = REPO / ENUM_JSON_REL
    enum_evidence = json.loads(enum_json_path.read_text(encoding="utf-8"))
    check(enum_evidence.get("ok") is True, "owner enum JSON ok != true")
    check(all(enum_evidence.get("checks", {}).values()),
          "owner enum JSON has failed checks")
    owner_enum = enum_evidence["enum"]
    check(owner_enum.get("array_va") == f"{ENUM_TABLE_VA:#x}",
          "owner enum JSON array_va mismatch")
    check(owner_enum.get("type_name") == type_name,
          "owner enum JSON type_name mismatch")
    check(owner_enum.get("record_bytes_sha256") == record_sha,
          "owner enum JSON record bytes sha256 mismatch")
    check(
        [(e["full_name"], e["value"]) for e in owner_enum["entries"]]
        == [(e["full_name"], e["value"]) for e in entries],
        "owner enum JSON entries mismatch",
    )
    for mine, theirs in zip(entries, owner_enum["entries"]):
        check(mine["record_hex"] == theirs["record_hex"],
              f"owner record hex mismatch at {mine['index']}")
        check(mine["name_ptr_va"] == theirs["name_ptr_va"],
              f"owner name_ptr_va mismatch at {mine['index']}")
        check(mine["record_va"] == theirs["record_va"],
              f"owner record_va mismatch at {mine['index']}")
        check(mine["name_file_offset"] == theirs["name_file_offset"],
              f"owner name_file_offset mismatch at {mine['index']}")
    owner_fn = enum_evidence["native_weight_scaling_function"]
    check(owner_fn.get("va") == f"{NATIVE_FN_VA:#x}", "owner native VA mismatch")
    check(owner_fn.get("length") == NATIVE_FN_LEN, "owner native len mismatch")
    check(owner_fn.get("bytes_sha256") == NATIVE_FN_SHA256,
          "owner native sha mismatch")
    result["owner_evidence_sha256"] = sha256_bytes(enum_json_path.read_bytes())
    result["owner_evidence_matches"] = True
    return result


class NativeEmulator:
    PAGE = 0x1000
    STACK_BASE = 0x70000000
    STACK_SIZE = 0x10000
    SENTINEL = 0x60000000

    def __init__(self, img: PeImage, fn_va: int, fn_len: int):
        self.img = img
        self.fn_va = fn_va
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.mapped: set[int] = set()
        self.map_page(fn_va)
        self.map_page(fn_va + fn_len - 1)
        self.uc.mem_map(self.STACK_BASE, self.STACK_SIZE)
        self.uc.mem_map(self.SENTINEL, self.PAGE)
        self.calls = 0

    def map_page(self, va: int) -> None:
        page = va & ~(self.PAGE - 1)
        if page in self.mapped:
            return
        data = bytearray(self.PAGE)
        for name, start, vsize, raw_ptr, raw_size in self.img.sections:
            if start <= page < start + max(vsize, raw_size):
                off = raw_ptr + (page - start)
                avail = min(self.PAGE, raw_size - (page - start), len(self.img.raw) - off)
                if avail > 0:
                    data[:avail] = self.img.raw[off : off + avail]
                break
        self.uc.mem_map(page, self.PAGE)
        self.uc.mem_write(page, bytes(data))
        self.mapped.add(page)

    def call(self, mode: int, alcohol: int, max_alcohol: int) -> float:
        # Lazily map any page the function touches (constants in .rdata).
        self.map_page(0x146952000)
        self.map_page(0x146926000)
        rsp = self.STACK_BASE + self.STACK_SIZE - 8
        self.uc.mem_write(rsp, struct.pack("<Q", self.SENTINEL))
        self.uc.reg_write(UC_X86_REG_RSP, rsp)
        self.uc.reg_write(UC_X86_REG_RCX, mode & 0xFFFFFFFF)
        self.uc.reg_write(UC_X86_REG_RDX, alcohol & 0xFFFFFFFF)
        self.uc.reg_write(UC_X86_REG_R8, max_alcohol & 0xFFFFFFFF)
        self.uc.reg_write(UC_X86_REG_RIP, self.fn_va)
        self.uc.emu_start(self.fn_va, self.SENTINEL)
        self.calls += 1
        return f32_from_bits(self.uc.reg_read(UC_X86_REG_XMM0) & 0xFFFFFFFF)


def verify_native(img: PeImage) -> tuple[dict, NativeEmulator]:
    fn_bytes = img.read(NATIVE_FN_VA, NATIVE_FN_LEN)
    fn_sha = sha256_bytes(fn_bytes)
    check(fn_sha == NATIVE_FN_SHA256, f"native function sha mismatch: {fn_sha}")
    fn_off, fn_section = img.va_to_offset(NATIVE_FN_VA, NATIVE_FN_LEN)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    disasm = []
    for insn in md.disasm(fn_bytes, NATIVE_FN_VA):
        disasm.append(
            {
                "address": f"{insn.address:#x}",
                "bytes": insn.bytes.hex(),
                "mnemonic": insn.mnemonic,
                "op_str": insn.op_str,
            }
        )
    check(len(disasm) > 0 and disasm[-1]["mnemonic"] == "ret",
          "native function disassembly does not end in ret")
    constants = {}
    for label, insn_va, insn_len, disp in [
        ("2.0f", 0x144DED267, 8, 0x1B65B89),
        ("1.0f_a", 0x144DED2A2, 8, 0x1B3908E),
        ("1.0f_b", 0x144DED28B, 8, 0x1B390A5),
    ]:
        target = insn_va + insn_len + disp
        bits = struct.unpack("<I", img.read(target, 4))[0]
        constants[label] = {
            "va": f"{target:#x}",
            "bits": bits,
            "float": f32_from_bits(bits),
        }
    check(constants["2.0f"]["bits"] == 0x40000000, "2.0f constant mismatch")
    check(constants["1.0f_a"]["bits"] == 0x3F800000, "1.0f constant A mismatch")
    check(constants["1.0f_b"]["bits"] == 0x3F800000, "1.0f constant B mismatch")

    emu = NativeEmulator(img, NATIVE_FN_VA, NATIVE_FN_LEN)
    # Sanity checks before any bulk comparison.
    for mode, a, mx, want in [
        (0, 6, 12, 0x3F800000),
        (1, 6, 12, 0x3F000000),
        (2, 6, 12, 0x40000000),
        (1, 12, 12, 0x3F800000),
        (2, 12, 12, 0x40000000),
        (3, 6, 12, 0x3F800000),
        (256, 6, 12, 0x3F800000),
        (258, 6, 12, 0x40000000),
    ]:
        got = bits_of_f32(emu.call(mode, a, mx))
        check(got == f"{want:08x}",
              f"native sanity mode={mode} {a}/{mx}: got {got} want {want:08x}")
    result = {
        "fn_va": f"{NATIVE_FN_VA:#x}",
        "file_offset": fn_off,
        "section": fn_section,
        "length": NATIVE_FN_LEN,
        "sha256": fn_sha,
        "constants": constants,
        "instruction_count": len(disasm),
        "disassembly": disasm,
        "emulator": {
            "unicorn": unicorn.__version__,
            "capstone": capstone.__version__,
        },
    }
    return result, emu


HARNESS_CPP = r"""
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <iostream>
#include <string>

#include "gameplay/data/model.h"
#include "gameplay/rules/rules.h"

static int bits_of(double d) {
    float f = static_cast<float>(d);
    std::uint32_t bits = 0;
    std::memcpy(&bits, &f, sizeof(bits));
    return static_cast<int>(bits);
}

int main(int argc, char** argv) {
    if (argc > 1 && std::string(argv[1]) == "--enum") {
        if (static_cast<int>(dg::gameplay::data::WeightScaling::None) != 0) return 2;
        if (static_cast<int>(dg::gameplay::data::WeightScaling::FamAlcoholRatio) != 1) return 2;
        if (static_cast<int>(dg::gameplay::data::WeightScaling::FamAlcoholHalfDouble) != 2) return 2;
        std::printf("ENUM 0 %s\n", dg::gameplay::data::weight_scaling_name(
            dg::gameplay::data::WeightScaling::None));
        std::printf("ENUM 1 %s\n", dg::gameplay::data::weight_scaling_name(
            dg::gameplay::data::WeightScaling::FamAlcoholRatio));
        std::printf("ENUM 2 %s\n", dg::gameplay::data::weight_scaling_name(
            dg::gameplay::data::WeightScaling::FamAlcoholHalfDouble));
        return 0;
    }
    unsigned long long mode = 0;
    long long alcohol = 0, mx = 0;
    while (std::cin >> mode >> alcohol >> mx) {
        using dg::gameplay::data::WeightScaling;
        WeightScaling scaling = static_cast<WeightScaling>(
            static_cast<unsigned int>(mode & 0xFFFFFFFFULL));
        double d = dg::gameplay::rules::fam_weight_scaling_multiplier(
            scaling, static_cast<int>(alcohol), static_cast<int>(mx));
        std::printf("%llu %lld %lld %08x\n", mode, alcohol, mx,
                    static_cast<unsigned>(bits_of(d)));
    }
    return 0;
}
"""


def build_and_run_cpp_harness(
    build_lib: Path, cases: list[tuple[int, int, int]], cxx: str
) -> tuple[dict, dict[tuple[int, int, int], str]]:
    tmp = Path(tempfile.mkdtemp(prefix="fix07_agent11_"))
    try:
        src = tmp / "fix07_agent11_harness.cpp"
        exe = tmp / ("harness.exe" if os.name == "nt" else "harness")
        src.write_text(HARNESS_CPP, encoding="utf-8")
        libs = [
            build_lib / "libdg_gameplay_rules.a",
            build_lib / "libdg_gameplay_data.a",
            build_lib / "libdg_text.a",
        ]
        for lib in libs:
            check(lib.is_file(), f"missing build library {lib}")
        cmd = [
            cxx,
            "-std=c++17",
            "-O2",
            "-ffp-contract=off",
            f"-I{REPO / 'src'}",
            str(src),
            *[str(lib) for lib in libs],
            "-o",
            str(exe),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        check(proc.returncode == 0,
              f"C++ harness compile failed rc={proc.returncode}: {proc.stderr[-2000:]}")
        ver = subprocess.run([cxx, "--version"], capture_output=True, text=True)
        compiler_version = ver.stdout.splitlines()[0] if ver.stdout else cxx
        enum_proc = subprocess.run([str(exe), "--enum"], capture_output=True, text=True)
        check(enum_proc.returncode == 0,
              f"C++ enum harness failed rc={enum_proc.returncode}: {enum_proc.stderr}")
        enum_lines = enum_proc.stdout.strip().splitlines()
        check(enum_lines == [
            "ENUM 0 None",
            "ENUM 1 FamAlcoholRatio",
            "ENUM 2 FamAlcoholHalfDouble",
        ], f"C++ enum/name lines unexpected: {enum_lines}")
        stdin_text = "".join(f"{m} {a} {x}\n" for m, a, x in cases)
        proc = subprocess.run([str(exe)], input=stdin_text,
                              capture_output=True, text=True)
        check(proc.returncode == 0,
              f"C++ weight harness failed rc={proc.returncode}: {proc.stderr}")
        outputs: dict[tuple[int, int, int], str] = {}
        for line in proc.stdout.splitlines():
            parts = line.split()
            if len(parts) != 4:
                check(False, f"malformed C++ harness line: {line!r}")
                continue
            key = (int(parts[0]), int(parts[1]), int(parts[2]))
            outputs[key] = parts[3]
        check(len(outputs) == len(cases),
              f"C++ harness returned {len(outputs)} rows for {len(cases)} cases")
        meta = {
            "compiler": cxx,
            "compiler_version": compiler_version,
            "flags": ["-std=c++17", "-O2", "-ffp-contract=off"],
            "enum_lines": enum_lines,
            "rows": len(outputs),
        }
        return meta, outputs
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def verify_native_vs_cpp(
    emu: NativeEmulator, build_lib: Path, cxx: str, p16_vectors: dict, vectors: dict
) -> dict:
    modes = [0, 1, 2, 3, 4, 254, 255, 256, 257, 258, 65537]
    alcohols = [
        0, 1, 2, 3, 5, 6, 7, 11, 12, 13, 17, 18, 23, 24, 25, 100, -1, -4, -7,
        -100, 2147483647, -2147483648, 1073741823, 1073741824,
    ]
    maxes = [
        0, 1, 2, 3, 6, 12, 13, 14, 18, 24, 26, 100, -1, -12, 2147483647,
        -2147483648,
    ]
    cases = [(m, a, x) for m in modes for a in alcohols for x in maxes]
    meta, cpp = build_and_run_cpp_harness(build_lib, cases, cxx)

    mismatches = []
    for key in cases:
        native_bits = bits_of_f32(emu.call(*key))
        cpp_bits = cpp.get(key)
        if native_bits != cpp_bits:
            mismatches.append(
                {"mode": key[0], "alcohol": key[1], "max": key[2],
                 "native_bits": native_bits, "cpp_bits": cpp_bits}
            )
    check(not mismatches,
          f"{len(mismatches)} native-vs-C++ grid mismatches (first: {mismatches[:3]})")

    # Re-emulate every owner p16_agent32 native vector (150 weight_scaling rows).
    ws = p16_vectors["vectors"]["weight_scaling"]
    ws_mismatches = []
    for v in ws:
        got = bits_of_f32(emu.call(v["mode"], v["fam_alcohol"], v["fam_alcohol_max"]))
        if got != v["expected_bits"]:
            ws_mismatches.append({"vector": v, "emulated_bits": got})
    check(len(ws) == 150, f"expected 150 p16 weight_scaling vectors, got {len(ws)}")
    check(not ws_mismatches,
          f"{len(ws_mismatches)} p16 native vector mismatches")

    # Re-emulate every enum formula vector from the owner's vectors JSON and
    # compare with the C++ rules output.
    formula = vectors["enum_formula_vectors"]
    formula_mismatches = []
    for v in formula:
        mode = v["value"]
        native_bits = bits_of_f32(emu.call(mode, v["fam_alcohol"], v["fam_alcohol_max"]))
        cpp_bits = cpp.get((mode, v["fam_alcohol"], v["fam_alcohol_max"]))
        if not (native_bits == cpp_bits == v["expected_bits"]):
            formula_mismatches.append(
                {"vector": v, "native_bits": native_bits, "cpp_bits": cpp_bits}
            )
    check(not formula_mismatches,
          f"{len(formula_mismatches)} enum formula vector mismatches")

    # Re-emulate every per-entry scale vector (81 entries x 6 = 486).
    scale_mismatches = []
    scale_rows = 0
    for entry in vectors["entries"]:
        mode = entry["enum_value"]
        for sv in entry["scale_vectors"]:
            scale_rows += 1
            native_bits = bits_of_f32(
                emu.call(mode, sv["fam_alcohol"], sv["fam_alcohol_max"])
            )
            cpp_bits = cpp.get((mode, sv["fam_alcohol"], sv["fam_alcohol_max"]))
            if not (native_bits == cpp_bits == sv["scale_bits"]):
                scale_mismatches.append(
                    {"entry": entry["level"], "table": entry["table"],
                     "index": entry["index"], "vector": sv,
                     "native_bits": native_bits, "cpp_bits": cpp_bits}
                )
    check(not scale_mismatches,
          f"{len(scale_mismatches)} entry scale vector mismatches")

    return {
        "cpp_harness": meta,
        "grid_cases": len(cases),
        "grid_mismatches": len(mismatches),
        "grid_first_mismatches": mismatches[:5],
        "p16_weight_scaling_vectors": len(ws),
        "p16_mismatches": len(ws_mismatches),
        "formula_vectors": len(formula),
        "formula_mismatches": len(formula_mismatches),
        "entry_scale_vectors": scale_rows,
        "entry_scale_mismatches": len(scale_mismatches),
        "emulator_calls_total": emu.calls,
    }


def parse_raw_and_compiled(raw_doc: dict, comp_doc: dict) -> tuple[dict, dict]:
    raw_records: dict[tuple[str, str, int], dict] = {}
    raw_assets = raw_doc["assets"]
    check(len(raw_assets) == 5, f"raw asset count {len(raw_assets)} != 5")
    for asset in raw_assets:
        check(asset.get("className") == "BCS_GameLevelDataAsset",
              f"unexpected raw className {asset.get('className')}")
        level = asset["name"]
        props = asset["properties"]
        items = props.get("FamSkillItems") or []
        combos = props.get("FamSkillCombos") or []
        for i, it in enumerate(items):
            raw_records[(level, "item", i)] = {
                "skill_item": it["SkillItem"]["asset"],
                "weight": float(it["Weight"]),
                "weight_scaling": it["WeightScaling"],
                "change_cost": int(it["ChangeCost"]),
            }
        for i, cb in enumerate(combos):
            raw_records[(level, "combo", i)] = {
                "skill_item": (cb["SkillItem"] or {}).get("asset"),
                "partner_skill_item": (cb["PartnerSkillItem"] or {}).get("asset"),
                "random_pair": bool(cb["bRandomPair"]),
                "weight": float(cb["Weight"]),
                "weight_scaling": cb["WeightScaling"],
                "change_cost": int(cb["ChangeCost"]),
            }

    comp_records: dict[tuple[str, str, int], dict] = {}
    levels = comp_doc["data"]["levels"]
    check(len(levels) == 5, f"compiled level count {len(levels)} != 5")
    for lvl in levels:
        level = lvl["asset"].rsplit("/", 1)[-1]
        items = lvl.get("famSkillItems") or []
        combos = lvl.get("famSkillCombos") or []
        for i, it in enumerate(items):
            comp_records[(level, "item", i)] = {
                "skill_item": it["skillItem"],
                "weight": float(it["weight"]),
                "weight_scaling": it["weightScaling"],
                "change_cost": int(it["changeCost"]),
            }
        for i, cb in enumerate(combos):
            comp_records[(level, "combo", i)] = {
                "skill_item": cb["skillItem"],
                "partner_skill_item": cb["partnerSkillItem"],
                "random_pair": bool(cb["randomPair"]),
                "weight": float(cb["weight"]),
                "weight_scaling": cb["weightScaling"],
                "change_cost": int(cb["changeCost"]),
            }
    return raw_records, comp_records


def verify_cooked_data(
    vectors: dict, fresh_extracted: Path | None
) -> tuple[dict, dict, dict]:
    raw_path = REPO / RAW_REL
    comp_path = REPO / COMPILED_REL
    raw_bytes = raw_path.read_bytes()
    comp_bytes = comp_path.read_bytes()
    raw_sha = sha256_bytes(raw_bytes)
    comp_sha = sha256_bytes(comp_bytes)
    check(raw_sha == RAW_SHA256, f"raw cooked game_levels.json sha mismatch: {raw_sha}")
    check(comp_sha == COMPILED_SHA256,
          f"compiled levels.json sha mismatch: {comp_sha}")
    raw_doc = json.loads(raw_bytes.decode("utf-8"))
    comp_doc = json.loads(comp_bytes.decode("utf-8"))

    fresh_info = None
    if fresh_extracted is not None:
        fresh_bytes = Path(fresh_extracted).read_bytes()
        fresh_sha = sha256_bytes(fresh_bytes)
        check(fresh_bytes == raw_bytes,
              f"fresh extraction {fresh_sha} != committed raw {raw_sha}")
        fresh_info = {
            "path": str(fresh_extracted),
            "bytes": len(fresh_bytes),
            "sha256": fresh_sha,
            "byte_identical_to_committed_raw": fresh_bytes == raw_bytes,
        }

    raw_records, comp_records = parse_raw_and_compiled(raw_doc, comp_doc)
    check(set(raw_records) == set(comp_records),
          "raw/compiled level item+combo key sets differ")
    mismatches = []
    shared_keys = sorted(set(raw_records) & set(comp_records))
    field_checks = 0
    for key in shared_keys:
        r = raw_records[key]
        c = comp_records[key]
        for field, rval in r.items():
            field_checks += 1
            if c.get(field) != rval:
                mismatches.append(
                    {"key": key, "field": field, "raw": rval, "compiled": c.get(field)}
                )
        # Exact integer bit equality for weights.
        if struct.pack("<f", r["weight"]) != struct.pack("<f", c["weight"]):
            mismatches.append(
                {"key": key, "field": "weight_f32_bits",
                 "raw": bits_of_f32(r["weight"]),
                 "compiled": bits_of_f32(c["weight"])}
            )
    check(not mismatches,
          f"{len(mismatches)} raw-vs-compiled field mismatches: {mismatches[:3]}")

    counts = {"None": 0, "FamAlcoholRatio": 0, "FamAlcoholHalfDouble": 0}
    items = 0
    combos = 0
    affected = []
    ordered_keys = []
    for lvl in comp_doc["data"]["levels"]:
        level = lvl["asset"].rsplit("/", 1)[-1]
        for i in range(len(lvl.get("famSkillItems") or [])):
            ordered_keys.append((level, "item", i))
        for i in range(len(lvl.get("famSkillCombos") or [])):
            ordered_keys.append((level, "combo", i))
    check(set(ordered_keys) == set(raw_records),
          "ordered compiled keys do not cover raw records")
    for key in ordered_keys:
        level, table, index = key
        rec = raw_records[key]
        if table == "item":
            items += 1
        else:
            combos += 1
        token = rec["weight_scaling"]
        short = token.split("::")[-1]
        if short not in counts:
            check(False, f"unknown WeightScaling token {token!r} at {key}")
            counts[short] = 0
        counts[short] += 1
        if short == "FamAlcoholHalfDouble":
            affected.append(f"{level} {table} {index}")

    check(items == 51, f"item count {items} != 51")
    check(combos == 30, f"combo count {combos} != 30")
    check(counts == {"None": 72, "FamAlcoholRatio": 0, "FamAlcoholHalfDouble": 9},
          f"WeightScaling counts mismatch: {counts}")
    check(affected == EXPECTED_AFFECTED,
          f"affected entry list mismatch: {affected}")
    comp_counts = comp_doc["counts"]
    check(comp_counts.get("levels") == 5, "compiled counts.levels != 5")
    check(comp_counts.get("famSkillItems") == 51,
          "compiled counts.famSkillItems != 51")
    check(comp_counts.get("famSkillCombos") == 30,
          "compiled counts.famSkillCombos != 30")

    # Cross-check owner vectors metadata / entries against independent records.
    check(vectors["sources"]["raw_cooked_game_levels"]["sha256"] == raw_sha,
          "vectors raw source sha mismatch")
    check(vectors["sources"]["compiled_levels_json"]["sha256"] == comp_sha,
          "vectors compiled source sha mismatch")
    check(vectors["counts"]["items"] == 51, "vectors counts.items != 51")
    check(vectors["counts"]["combos"] == 30, "vectors counts.combos != 30")
    check(vectors["counts"]["levels"] == 5, "vectors counts.levels != 5")
    check(vectors["counts"]["enum_counts"] == counts,
          "vectors counts.enum_counts mismatch")
    check(vectors["counts"]["total_weight_scaling_occurrences"] == 81,
          "vectors total_weight_scaling_occurrences != 81")
    check(vectors["affected_entries"] == EXPECTED_AFFECTED,
          "vectors affected_entries mismatch")
    owner_entries = vectors["entries"]
    check(len(owner_entries) == 81, f"vectors entries len {len(owner_entries)} != 81")
    enum_lookup = {name.split("::")[-1]: value for name, value in EXPECTED_ENUM}
    entry_mismatches = []
    seen_owner_keys = set()
    scale_vector_effective_bad = []
    for entry in owner_entries:
        key = (entry["level"], entry["table"], entry["index"])
        seen_owner_keys.add(key)
        rec = raw_records.get(key)
        if rec is None:
            entry_mismatches.append({"key": key, "reason": "missing raw record"})
            continue
        comp = comp_records[key]
        short = rec["weight_scaling"].split("::")[-1]
        want_item_id = (
            int(rec["skill_item"].rsplit("_", 1)[-1])
            if rec["skill_item"] else 0
        )
        if entry["table"] == "item":
            want_partner = 0
            want_random = False
        else:
            want_partner = (
                int(rec["partner_skill_item"].rsplit("_", 1)[-1])
                if rec["partner_skill_item"] else 0
            )
            want_random = rec["random_pair"]
        expectations = {
            "item_id": want_item_id,
            "partner_id": want_partner,
            "random_pair": want_random,
            "weight": rec["weight"],
            "weight_bits": bits_of_f32(rec["weight"]),
            "compiled_weight_bits": bits_of_f32(comp["weight"]),
            "raw_weight_scaling": rec["weight_scaling"],
            "compiled_weight_scaling": comp["weight_scaling"],
            "enum_name": short,
            "enum_value": enum_lookup[short],
        }
        for field, want in expectations.items():
            if entry.get(field) != want:
                entry_mismatches.append(
                    {"key": key, "field": field, "owner": entry.get(field),
                     "independent": want}
                )
        for sv in entry["scale_vectors"]:
            scale_f = f32_from_bits(int(sv["scale_bits"], 16))
            eff = float(scale_f) * rec["weight"]
            want_eff_bits = bits_of_f32(eff)
            if sv["effective_bits"] != want_eff_bits:
                scale_vector_effective_bad.append(
                    {"key": key, "vector": sv, "want_effective_bits": want_eff_bits}
                )
    check(seen_owner_keys == set(raw_records),
          "vectors entry keys do not match raw records")
    check(not entry_mismatches,
          f"{len(entry_mismatches)} owner vector entry mismatches: {entry_mismatches[:3]}")
    check(not scale_vector_effective_bad,
          f"{len(scale_vector_effective_bad)} effective weight bits mismatches")

    result = {
        "raw": {"path": RAW_REL, "bytes": len(raw_bytes), "sha256": raw_sha},
        "compiled": {"path": COMPILED_REL, "bytes": len(comp_bytes),
                     "sha256": comp_sha},
        "fresh_extraction": fresh_info,
        "levels": 5,
        "items": items,
        "combos": combos,
        "total_weight_scaling_occurrences": items + combos,
        "enum_counts": counts,
        "affected_entries": affected,
        "raw_vs_compiled_keys": len(shared_keys),
        "raw_vs_compiled_field_checks": field_checks,
        "raw_vs_compiled_mismatches": len(mismatches),
        "owner_vectors": {
            "path": VECTORS_JSON_REL,
            "sha256": sha256_bytes((REPO / VECTORS_JSON_REL).read_bytes()),
            "entries": len(owner_entries),
            "entry_field_mismatches": len(entry_mismatches),
            "effective_bits_mismatches": len(scale_vector_effective_bad),
        },
    }
    return result, raw_records, comp_records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument(
        "--build-lib",
        type=Path,
        default=REPO.parent / "work" / "fix07-build" / "lib",
        help="directory containing libdg_gameplay_rules.a etc.",
    )
    parser.add_argument("--cxx", default=os.environ.get("CXX", "g++"))
    parser.add_argument("--fresh-extracted", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    exe_path: Path = args.exe
    raw = exe_path.read_bytes()
    exe_sha = sha256_bytes(raw)
    check(len(raw) == EXE_BYTES, f"exe size {len(raw)} != {EXE_BYTES}")
    check(exe_sha == EXE_SHA256, f"exe sha256 mismatch: {exe_sha}")
    img = PeImage(raw)

    enum_result = verify_enum(img)
    native_result, emu = verify_native(img)

    vectors_path = REPO / VECTORS_JSON_REL
    vectors = json.loads(vectors_path.read_text(encoding="utf-8"))
    p16_path = REPO / P16_VECTORS_REL
    p16_sha = sha256_bytes(p16_path.read_bytes())
    check(p16_sha == P16_VECTORS_SHA256,
          f"p16_agent32_fam_exe_vectors.json sha mismatch: {p16_sha}")
    p16_vectors = json.loads(p16_path.read_text(encoding="utf-8"))

    native_cpp_result = verify_native_vs_cpp(
        emu, args.build_lib, args.cxx, p16_vectors, vectors
    )
    cooked_result, raw_records, comp_records = verify_cooked_data(
        vectors, args.fresh_extracted
    )

    # Verify the owner's enum vector block matches our decoded UEnum.
    owner_enum_block = vectors["enum"]
    check(
        [(e["full_name"], e["value"]) for e in owner_enum_block]
        == EXPECTED_ENUM,
        "vectors enum block mismatch",
    )
    check(
        [(e["value"], e["name"]) for e in vectors["enum_formula_vectors"][:3]]
        == [(0, "None"), (0, "None"), (0, "None")],
        "formula vector ordering sanity failed",
    )

    # Evaluate the specific pair probes (6/12, 12/12) for every mode and check
    # the board CLAIM wording.
    mode_probe = {}
    for name, value in [("None", 0), ("FamAlcoholRatio", 1),
                        ("FamAlcoholHalfDouble", 2)]:
        rows = {}
        for a, mx in [(6, 12), (12, 12)]:
            bits = bits_of_f32(emu.call(value, a, mx))
            rows[f"{a}/{mx}"] = {
                "bits": bits,
                "value": f32_from_bits(int(bits, 16)),
            }
        mode_probe[name] = rows
    check(mode_probe["FamAlcoholRatio"]["6/12"]["bits"] == "3f000000"
          and mode_probe["FamAlcoholRatio"]["12/12"]["bits"] == "3f800000",
          "FamAlcoholRatio 6/12 or 12/12 native result unexpected")
    check(mode_probe["FamAlcoholHalfDouble"]["6/12"]["bits"] == "40000000"
          and mode_probe["FamAlcoholHalfDouble"]["12/12"]["bits"] == "40000000",
          "FamAlcoholHalfDouble 6/12 or 12/12 native result unexpected")
    board_claim = {
        "claim_text": "FamAlcoholRatio mode vectors (6/12 -> 1.0, 12/12 -> 2.0)",
        "verdict": "INCORRECT",
        "native_mode_probe": mode_probe,
        "explanation": (
            "At 6/12 and 12/12, mode 1 (FamAlcoholRatio) returns 0.5 and 1.0 "
            "(clamped float32 ratio); the 1.0/2.0 pair belongs to mode 2 "
            "(FamAlcoholHalfDouble), which returns 2.0 whenever max > 0 and "
            "int64(alcohol)*2 >= max. Owner code, tests and vectors use the "
            "correct mode-2 values for FamAlcoholHalfDouble."
        ),
    }

    evidence = {
        "schema": "dgps4.fix07.agent11_independent_verification.v1",
        "task": "fix07",
        "agent": 11,
        "exe": {"path": str(exe_path), "bytes": len(raw), "sha256": exe_sha},
        "tool_versions": {
            "python": sys.version.split()[0],
            "capstone": capstone.__version__,
            "pefile": pefile.__version__,
            "unicorn": unicorn.__version__,
        },
        "enum": enum_result,
        "native_function": native_result,
        "native_vs_cpp": native_cpp_result,
        "cooked_data": cooked_result,
        "board_claim_check": board_claim,
        "failures": FAILURES,
        "ok": not FAILURES,
    }

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(evidence, indent=1, sort_keys=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    print(
        "fix07_agent11_verify: "
        f"ok={evidence['ok']} failures={len(FAILURES)} "
        f"enum_records_sha256={enum_result['record_bytes_sha256']} "
        f"native_sha256={native_result['sha256']} "
        f"grid={native_cpp_result['grid_cases']}"
        f"/{native_cpp_result['grid_mismatches']}bad "
        f"p16={native_cpp_result['p16_weight_scaling_vectors']}"
        f"/{native_cpp_result['p16_mismatches']}bad "
        f"formula={native_cpp_result['formula_vectors']}"
        f"/{native_cpp_result['formula_mismatches']}bad "
        f"scale={native_cpp_result['entry_scale_vectors']}"
        f"/{native_cpp_result['entry_scale_mismatches']}bad "
        f"levels=5 items={cooked_result['items']} combos={cooked_result['combos']} "
        f"enum_counts={cooked_result['enum_counts']} "
        f"raw_vs_compiled_mismatches={cooked_result['raw_vs_compiled_mismatches']} "
        f"affected={len(cooked_result['affected_entries'])} "
        f"emulator_calls={native_cpp_result['emulator_calls_total']}"
    )
    if args.out is not None:
        print(f"fix07_agent11_verify: wrote {args.out} sha256="
              f"{sha256_bytes(args.out.read_bytes())}")
    return 0 if not FAILURES else 1


if __name__ == "__main__":
    raise SystemExit(main())
