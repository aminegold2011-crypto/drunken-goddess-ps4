#!/usr/bin/env python3
"""Raw-byte verifier for p06 agent-23 evidence (U10/U15 native slice).

Reads the shipping exe directly and checks:
  * PE size + SHA-256 against analysis/rev/p06_agent23_u10_u15.json
  * every decoded function's .pdata chunk boundaries and SHA-256
  * every byte_check (raw bytes at VA)
  * every reflection field descriptor's metadata qword/offset and name pointer
  * a small set of critical hardcoded facts (DemoBuild stub, skip-option ctor
    immediates, property metadata, class names)

Python 3 stdlib only (minimal PE + .pdata parser); no capstone/pefile needed.
Exit codes: 0 pass, 1 verification failure, 2 exe/evidence missing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any

EVIDENCE_REL = Path("analysis/rev/p06_agent23_u10_u15.json")
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064


class PEImage:
    def __init__(self, raw: bytes):
        self.raw = raw
        if raw[:2] != b"MZ":
            raise ValueError("not a PE image (missing MZ)")
        pe_off = self.u32(0x3C)
        if raw[pe_off:pe_off + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        coff = pe_off + 4
        num_sections = self.u16(coff + 2)
        opt_size = self.u16(coff + 16)
        opt = coff + 20
        self.magic = self.u16(opt)
        if self.magic != 0x20B:
            raise ValueError(f"expected PE32+ (0x20b), got {self.magic:#x}")
        self.image_base = self.u64(opt + 0x18)
        self.sections: list[dict[str, Any]] = []
        table = opt + opt_size
        for i in range(num_sections):
            o = table + 40 * i
            name = raw[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", raw, o + 8)
            self.sections.append(
                {
                    "name": name,
                    "vsize": vsize,
                    "vaddr": vaddr,
                    "rawsize": rawsize,
                    "rawptr": rawptr,
                }
            )
        self.pdata: dict[int, tuple[int, int]] = {}
        pdata_sec = self.section(".pdata")
        if pdata_sec is None:
            raise ValueError("no .pdata section")
        if pdata_sec["rawsize"] == 0:
            raise ValueError(".pdata has no raw bytes")
        start = pdata_sec["rawptr"]
        end = start + pdata_sec["rawsize"]
        for off in range(start, end - 11, 12):
            begin, finish, unwind = struct.unpack_from("<III", raw, off)
            if begin == 0 and finish == 0:
                continue
            self.pdata[self.image_base + begin] = (
                self.image_base + finish,
                self.image_base + unwind,
            )

    def u16(self, off: int) -> int:
        return struct.unpack_from("<H", self.raw, off)[0]

    def u32(self, off: int) -> int:
        return struct.unpack_from("<I", self.raw, off)[0]

    def u64(self, off: int) -> int:
        return struct.unpack_from("<Q", self.raw, off)[0]

    def section(self, name: str) -> dict[str, Any] | None:
        for sec in self.sections:
            if sec["name"] == name:
                return sec
        return None

    def va_to_off(self, va: int) -> int:
        rva = va - self.image_base
        for sec in self.sections:
            extent = max(sec["vsize"], sec["rawsize"])
            if sec["vaddr"] <= rva < sec["vaddr"] + extent:
                delta = rva - sec["vaddr"]
                if delta >= sec["rawsize"]:
                    raise ValueError(f"VA {va:#x} is not backed by file bytes ({sec['name']})")
                return sec["rawptr"] + delta
        raise ValueError(f"VA {va:#x} is not mapped by any section")

    def read_va(self, va: int, length: int) -> bytes:
        off = self.va_to_off(va)
        data = self.raw[off:off + length]
        if len(data) != length:
            raise ValueError(f"short read at VA {va:#x}: wanted {length}, got {len(data)}")
        return data

    def read_cstr_va(self, va: int) -> str:
        off = self.va_to_off(va)
        end = self.raw.find(b"\0", off)
        if end < 0:
            raise ValueError("unterminated string")
        return self.raw[off:end].decode("ascii")


class Checker:
    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.failures: list[str] = []
        self.passed = 0

    def check(self, condition: bool, label: str, detail: str = "") -> bool:
        if condition:
            self.passed += 1
            if self.verbose:
                print(f"PASS {label}" + (f" :: {detail}" if detail else ""))
                return True
        else:
            self.failures.append(label + (f" :: {detail}" if detail else ""))
            print(f"FAIL {label}" + (f" :: {detail}" if detail else ""))
        return condition


def verify(pe: PEImage, evidence: dict[str, Any], verbose: bool = False) -> Checker:
    c = Checker(verbose)
    raw = pe.raw

    # Source exe identity
    sha = hashlib.sha256(raw).hexdigest()
    c.check(len(raw) == EXPECTED_EXE_SIZE, "exe_size", f"{len(raw)} == {EXPECTED_EXE_SIZE}")
    c.check(sha == EXPECTED_EXE_SHA256, "exe_sha256", sha)
    src = evidence.get("source_of_truth", {})
    c.check(src.get("size_bytes") == len(raw), "evidence.exe_size", str(src.get("size_bytes")))
    c.check(src.get("sha256") == sha, "evidence.exe_sha256", str(src.get("sha256")))
    c.check(pe.image_base == 0x140000000, "image_base_0x140000000", hex(pe.image_base))

    # Hardcoded critical facts (independent of evidence JSON)
    c.check(
        pe.read_va(0x144480680, 4).hex() == "32c0c3cc",
        "critical.demo_build_stub_32c0c3cc",
        pe.read_va(0x144480680, 8).hex(),
    )
    c.check(
        pe.read_va(0x144d90f80, 5).hex() == "e9fbf66eff",
        "critical.demo_build_tail_jmp",
        pe.read_va(0x144d90f80, 8).hex(),
    )
    c.check(
        pe.read_va(0x144de69d7, 16).hex() == "c744246005000000c744246490010000",
        "critical.skip_ctor_imm_5_400",
        pe.read_va(0x144de69d7, 16).hex(),
    )
    c.check(
        pe.read_va(0x144de6a10, 16).hex() == "c74424600a000000c744246420030000",
        "critical.skip_ctor_imm_10_800",
        pe.read_va(0x144de6a10, 16).hex(),
    )
    c.check(
        pe.read_va(0x1478efd80, 8) == struct.pack("<Q", 0x400001),
        "critical.skip_prop_meta_0x400001",
        pe.read_va(0x1478efd80, 8).hex(),
    )
    next_name_ptr = struct.unpack("<Q", pe.read_va(0x1478efd88, 8))[0]
    c.check(
        pe.read_cstr_va(next_name_ptr) == "RerollCostBase",
        "critical.next_property_is_reroll_cost_base",
        hex(next_name_ptr),
    )
    soul_name = "BCS_SoulSubsystem".encode("utf-16le") + b"\0\0"
    c.check(
        pe.read_va(0x1479214f0, len(soul_name)) == soul_name,
        "critical.class_name_BCS_SoulSubsystem",
    )
    pps_name = "BCS_PlayerProgressSubsystem".encode("utf-16le") + b"\0\0"
    c.check(
        pe.read_va(0x147919bd0, len(pps_name)) == pps_name,
        "critical.class_name_BCS_PlayerProgressSubsystem",
    )

    # Function chunk + hash verification
    functions = evidence.get("functions", [])
    c.check(len(functions) > 0, "evidence.has_functions", str(len(functions)))
    for fn in functions:
        name = fn["name"]
        va = int(fn["va"], 16)
        chunks = fn.get("chunks", [])
        c.check(len(chunks) > 0, f"fn.{name}.has_chunks")
        if not chunks:
            continue
        c.check(int(chunks[0]["va"], 16) == va, f"fn.{name}.entry_chunk_matches_va")
        has_pdata = bool(fn.get("has_pdata", True))
        h = hashlib.sha256()
        total = 0
        chunk_ok = True
        for idx, ch in enumerate(chunks):
            cva = int(ch["va"], 16)
            csize = int(ch["size"])
            expected_end = cva + csize
            if has_pdata:
                if cva not in pe.pdata:
                    c.check(False, f"fn.{name}.chunk{idx}.pdata_present", hex(cva))
                    chunk_ok = False
                    continue
                pend, _ = pe.pdata[cva]
                if not c.check(pend == expected_end, f"fn.{name}.chunk{idx}.pdata_extent", f"{hex(cva)}..{hex(pend)} vs size {hex(csize)}"):
                    chunk_ok = False
            else:
                if not c.check(cva not in pe.pdata, f"fn.{name}.chunk{idx}.no_pdata", hex(cva)):
                    chunk_ok = False
            data = pe.read_va(cva, csize)
            h.update(data)
            total += csize
        if chunk_ok:
            c.check(total == int(fn["size_bytes"]), f"fn.{name}.size", hex(total))
            c.check(h.hexdigest() == fn["sha256"], f"fn.{name}.sha256", h.hexdigest()[:16])

    # Raw byte checks
    byte_checks = evidence.get("byte_checks", [])
    c.check(len(byte_checks) > 0, "evidence.has_byte_checks", str(len(byte_checks)))
    for bc in byte_checks:
        va = int(bc["va"], 16)
        want = bytes.fromhex(bc["bytes_hex"])
        got = pe.read_va(va, len(want))
        c.check(got == want, f"bytes.{bc['id']}", f"{hex(va)} len={len(want)}")

    # Reflection descriptor checks
    fields = evidence.get("reflection_fields", [])
    c.check(len(fields) == 10, "evidence.reflection_field_count_10", str(len(fields)))
    for rf in fields:
        label = f"reflection.{rf['owner']}.{rf['name']}"
        desc_va = int(rf["descriptor_va"], 16)
        meta_va = int(rf["metadata_va"], 16)
        c.check(desc_va + 0x30 == meta_va, f"{label}.metadata_offset")
        q = struct.unpack("<Q", pe.read_va(meta_va, 8))[0]
        c.check(q == int(rf["metadata_qword"], 16), f"{label}.metadata_qword", hex(q))
        c.check((q & 0xFFFF) == 1, f"{label}.metadata_low_flag_1", hex(q & 0xFFFF))
        c.check(((q >> 16) & 0xFFFF) == int(rf["offset"], 16), f"{label}.offset", hex((q >> 16) & 0xFFFF))
        name_ptr = struct.unpack("<Q", pe.read_va(desc_va, 8))[0]
        c.check(name_ptr == int(rf["name_string_va"], 16), f"{label}.name_ptr", hex(name_ptr))
        c.check(pe.read_cstr_va(name_ptr) == rf["name"], f"{label}.name_matches")

    return c


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=None, help="path to shipping exe")
    parser.add_argument("--evidence", type=Path, default=repo_root / EVIDENCE_REL, help="evidence JSON path")
    parser.add_argument("--check", action="store_true", help="compact pass/fail output")
    parser.add_argument("--verbose", action="store_true", help="print every PASS line")
    ns = parser.parse_args(argv)

    exe_path = ns.exe
    if exe_path is None:
        env = os.environ.get("DG_P06_EXE")
        exe_path = Path(env) if env else DEFAULT_EXE
    if not exe_path.is_file():
        print(f"ERROR: shipping exe not found: {exe_path}", file=sys.stderr)
        return 2
    if not ns.evidence.is_file():
        print(f"ERROR: evidence JSON not found: {ns.evidence}", file=sys.stderr)
        return 2
    raw = exe_path.read_bytes()
    pe = PEImage(raw)
    evidence = json.loads(ns.evidence.read_text(encoding="utf-8"))
    verbose = ns.verbose and not ns.check
    checker = verify(pe, evidence, verbose=verbose)

    if checker.failures:
        print(f"FAIL: {len(checker.failures)} check(s) failed, {checker.passed} passed")
        for failure in checker.failures:
            print(f"  - {failure}")
        return 1
    print(
        "PASS p06_agent23_probe: "
        f"exe_sha256={hashlib.sha256(raw).hexdigest()[:16]}.. "
        f"functions={len(evidence['functions'])} "
        f"byte_checks={len(evidence['byte_checks'])} "
        f"reflection_fields={len(evidence['reflection_fields'])} "
        f"checks={checker.passed}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
