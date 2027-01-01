#!/usr/bin/env python3
"""fix07 agent-55: independent PE probe of EBCS_FamSkillWeightScaling UEnum.

Reads the original shipping Windows executable (never committed), validates
its exact size/SHA-256, maps virtual addresses through the PE32+ section table
and decodes:
  * the static UEnum entry array at VA 0x1478ea2c8: 3 records of
    {char* full_name; int64 value} (16 bytes each),
  * the enum type-name C string at VA 0x1478ea460,
  * the native weight-scaling function bytes at VA 0x144ded240 (len 107,
    SHA-256 pinned from the p08 recovery evidence) for provenance.

Exit code 0 iff the decoded table is exactly:
  EBCS_FamSkillWeightScaling::None=0,
  EBCS_FamSkillWeightScaling::FamAlcoholRatio=1,
  EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble=2.

Stdlib only; deterministic JSON output:
  python tools/rev/fix07_weight_scaling_enum_probe.py            # verify
  python tools/rev/fix07_weight_scaling_enum_probe.py --write    # write JSON
  python tools/rev/fix07_weight_scaling_enum_probe.py --check    # byte-compare
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
OUT_REL = "analysis/parity/fix07_weight_scaling_enum.json"

EXE_BYTES = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000
ENUM_TYPE_NAME_VA = 0x1478EA460
ENUM_ARRAY_VA = 0x1478EA2C8
ENUM_COUNT = 3
RECORD_SIZE = 16
EXPECTED_TYPE_NAME = "EBCS_FamSkillWeightScaling"
EXPECTED_ENTRIES = [
    ("EBCS_FamSkillWeightScaling::None", 0),
    ("EBCS_FamSkillWeightScaling::FamAlcoholRatio", 1),
    ("EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble", 2),
]
NATIVE_FN_VA = 0x144DED240
NATIVE_FN_LEN = 107
NATIVE_FN_SHA256 = (
    "57f5a89c5d0ff80e7afb2c6148cdb0599bda44b5f762c06f903360a7337503d5"
)
SCHEMA = "dgps4.fix07.weight_scaling_enum_probe.v1"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class PEImage:
    """Minimal read-only PE32+ virtual-address mapper."""

    def __init__(self, raw: bytes) -> None:
        if len(raw) < 0x100 or raw[:2] != b"MZ":
            raise ValueError("not a PE image (missing MZ header)")
        pe = struct.unpack_from("<I", raw, 0x3C)[0]
        if raw[pe:pe + 4] != b"PE\0\0":
            raise ValueError("not a PE image (missing PE signature)")
        coff = pe + 4
        num_sections = struct.unpack_from("<H", raw, coff + 2)[0]
        opt_size = struct.unpack_from("<H", raw, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", raw, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"expected PE32+ optional header 0x20b, got {magic:#x}")
        image_base = struct.unpack_from("<Q", raw, opt + 24)[0]
        self.raw = raw
        self.image_base = image_base
        sections = []
        section_table = opt + opt_size
        for index in range(num_sections):
            off = section_table + index * 40
            name = raw[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", raw, off + 8)
            sections.append(
                {
                    "index": index,
                    "name": name,
                    "virtual_size": vsize,
                    "virtual_address": vaddr,
                    "raw_size": rsize,
                    "raw_pointer": rptr,
                }
            )
        if not sections:
            raise ValueError("PE image has no sections")
        self.sections = sections

    def map_va(self, va: int) -> tuple[int, dict]:
        if va < self.image_base or va >= self.image_base + (1 << 32):
            raise ValueError(f"VA {va:#x} outside image base range")
        rva = va - self.image_base
        for section in self.sections:
            span = max(section["virtual_size"], section["raw_size"])
            if section["virtual_address"] <= rva < section["virtual_address"] + span:
                delta = rva - section["virtual_address"]
                if delta >= section["raw_size"]:
                    raise ValueError(
                        f"VA {va:#x} falls in uninitialized tail of section "
                        f"{section['name']}"
                    )
                offset = section["raw_pointer"] + delta
                if offset >= len(self.raw):
                    raise ValueError(f"VA {va:#x} maps beyond EOF")
                return offset, section
        raise ValueError(f"VA {va:#x} (RVA {rva:#x}) is not mapped by any section")

    def read(self, va: int, size: int) -> bytes:
        offset, section = self.map_va(va)
        if offset + size > section["raw_pointer"] + section["raw_size"]:
            raise ValueError(f"read of {size} bytes at VA {va:#x} crosses section")
        if offset + size > len(self.raw):
            raise ValueError(f"read of {size} bytes at VA {va:#x} crosses EOF")
        return self.raw[offset:offset + size]

    def c_string(self, va: int, limit: int = 256) -> str:
        out = bytearray()
        for i in range(limit):
            byte = self.read(va + i, 1)
            if byte == b"\0":
                return out.decode("ascii")
            out.extend(byte)
        raise ValueError(f"unterminated C string at VA {va:#x}")


def decode_enum(raw: bytes) -> dict:
    pe = PEImage(raw)
    if pe.image_base != IMAGE_BASE:
        raise ValueError(
            f"unexpected image base {pe.image_base:#x}, expected {IMAGE_BASE:#x}"
        )
    type_name = pe.c_string(ENUM_TYPE_NAME_VA)
    entries = []
    record_blob = bytearray()
    for index in range(ENUM_COUNT):
        record_va = ENUM_ARRAY_VA + index * RECORD_SIZE
        record = pe.read(record_va, RECORD_SIZE)
        record_blob.extend(record)
        name_ptr_va, value = struct.unpack("<Qq", record)
        name_file_offset, name_section = pe.map_va(name_ptr_va)
        full_name = pe.c_string(name_ptr_va)
        short_name = full_name.split("::", 1)[1] if "::" in full_name else full_name
        entries.append(
            {
                "index": index,
                "record_va": f"0x{record_va:x}",
                "record_file_offset": pe.map_va(record_va)[0],
                "name_ptr_va": f"0x{name_ptr_va:x}",
                "name_file_offset": name_file_offset,
                "name_section": name_section["name"],
                "value": value,
                "full_name": full_name,
                "name": short_name,
                "record_hex": record.hex(),
            }
        )
    fn_file_offset, fn_section = pe.map_va(NATIVE_FN_VA)
    fn_bytes = pe.read(NATIVE_FN_VA, NATIVE_FN_LEN)
    return {
        "type_name": type_name,
        "entries": entries,
        "record_bytes_sha256": sha256_hex(bytes(record_blob)),
        "native_fn": {
            "va": f"0x{NATIVE_FN_VA:x}",
            "length": NATIVE_FN_LEN,
            "file_offset": fn_file_offset,
            "section": fn_section["name"],
            "bytes_sha256": sha256_hex(fn_bytes),
        },
    }


def build_document(raw: bytes, exe_path: Path) -> dict:
    actual_sha = sha256_hex(raw)
    if len(raw) != EXE_BYTES or actual_sha != EXE_SHA256:
        raise ValueError(
            "original exe changed: "
            f"bytes={len(raw)} sha256={actual_sha} "
            f"(expected bytes={EXE_BYTES} sha256={EXE_SHA256})"
        )
    decoded = decode_enum(raw)
    entries = decoded["entries"]
    expected_pairs = [(full, value) for full, value in EXPECTED_ENTRIES]
    actual_pairs = [(entry["full_name"], entry["value"]) for entry in entries]
    checks = {
        "type_name": decoded["type_name"] == EXPECTED_TYPE_NAME,
        "entries": actual_pairs == expected_pairs,
        "short_names": [e["name"] for e in entries]
        == ["None", "FamAlcoholRatio", "FamAlcoholHalfDouble"],
        "native_fn_len_sha": decoded["native_fn"]["bytes_sha256"]
        == NATIVE_FN_SHA256,
    }
    doc = {
        "schema": SCHEMA,
        "task": "fix07",
        "agent": 55,
        "exe": {
            "path": exe_path.name,
            "bytes": len(raw),
            "sha256": actual_sha,
            "image_base": f"0x{IMAGE_BASE:x}",
        },
        "enum": {
            "type_name": decoded["type_name"],
            "type_name_va": f"0x{ENUM_TYPE_NAME_VA:x}",
            "array_va": f"0x{ENUM_ARRAY_VA:x}",
            "record_size": RECORD_SIZE,
            "count": ENUM_COUNT,
            "record_bytes_sha256": decoded["record_bytes_sha256"],
            "entries": entries,
        },
        "native_weight_scaling_function": decoded["native_fn"],
        "expected": {
            "type_name": EXPECTED_TYPE_NAME,
            "entries": [
                {"full_name": full, "value": value}
                for full, value in EXPECTED_ENTRIES
            ],
            "native_sha256": NATIVE_FN_SHA256,
        },
        "checks": checks,
        "ok": all(checks.values()),
    }
    return doc


def render(doc: dict) -> bytes:
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument(
        "--out", type=Path, default=REPO_ROOT / OUT_REL,
        help=f"evidence JSON path (default: {OUT_REL})",
    )
    parser.add_argument("--write", action="store_true", help="write evidence JSON")
    parser.add_argument(
        "--check", action="store_true",
        help="require existing evidence JSON to match byte-for-byte",
    )
    args = parser.parse_args(argv)
    try:
        raw = args.exe.read_bytes()
        doc = build_document(raw, args.exe)
    except (OSError, ValueError) as exc:
        print(f"fix07_weight_scaling_enum_probe: FAIL: {exc}", file=sys.stderr)
        return 1

    enum_summary = " ".join(
        f"{entry['name']}={entry['value']}" for entry in doc["enum"]["entries"]
    )
    print(
        "fix07_weight_scaling_enum_probe: "
        f"ok={doc['ok']} type={doc['enum']['type_name']} {enum_summary} "
        f"record_bytes_sha256={doc['enum']['record_bytes_sha256']} "
        f"native_fn_sha256={doc['native_weight_scaling_function']['bytes_sha256']}"
    )
    if not doc["ok"]:
        print(
            "fix07_weight_scaling_enum_probe: FAIL: decoded table does not "
            f"match expected {EXPECTED_ENTRIES}",
            file=sys.stderr,
        )
        return 1

    payload = render(doc)
    out = args.out if args.out.is_absolute() else REPO_ROOT / args.out
    if args.write:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(payload)
        print(
            f"fix07_weight_scaling_enum_probe: wrote {out} "
            f"bytes={len(payload)} sha256={sha256_hex(payload)}"
        )
    if args.check:
        if not out.is_file():
            print(
                f"fix07_weight_scaling_enum_probe: missing evidence JSON {out}",
                file=sys.stderr,
            )
            return 1
        existing = out.read_bytes()
        if existing != payload:
            print(
                "fix07_weight_scaling_enum_probe: FAIL: committed evidence JSON "
                f"differs from probe output (existing sha256={sha256_hex(existing)} "
                f"fresh sha256={sha256_hex(payload)})",
                file=sys.stderr,
            )
            return 1
        print(
            f"fix07_weight_scaling_enum_probe: check ok {out} "
            f"sha256={sha256_hex(existing)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
