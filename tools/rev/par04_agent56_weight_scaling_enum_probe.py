#!/usr/bin/env python3
"""par04 agent-56: decode EBCS_FamSkillWeightScaling UEnum values from the original exe.

Reads the original shipping executable (never committed), validates its
size/SHA-256, then decodes the static UEnum entry array at VA 0x1478ea2c8
(3 records of {char* full_name; int64 value}) and the enum type name string at
VA 0x1478ea460. Exits 0 iff the table is exactly:
  None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2.
Stdlib only; writes deterministic JSON with --json-out.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000
ENUM_TYPE_NAME_VA = 0x1478EA460
ENUM_ARRAY_VA = 0x1478EA2C8
ENUM_COUNT = 3
EXPECTED = [
    ("EBCS_FamSkillWeightScaling::None", 0),
    ("EBCS_FamSkillWeightScaling::FamAlcoholRatio", 1),
    ("EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble", 2),
]


class PEImage:
    def __init__(self, data: bytes):
        if data[:2] != b"MZ":
            raise ValueError("not a PE file")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\x00\x00":
            raise ValueError("missing PE signature")
        nsec = struct.unpack_from("<H", data, pe + 6)[0]
        opt_size = struct.unpack_from("<H", data, pe + 20)[0]
        opt = pe + 24
        if struct.unpack_from("<H", data, opt)[0] != 0x20B:
            raise ValueError("expected PE32+")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.data = data
        self.sections = []
        sec_off = opt + opt_size
        for i in range(nsec):
            off = sec_off + i * 40
            vsize, va, raw_size, raw_ptr = struct.unpack_from("<IIII", data, off + 8)
            self.sections.append({
                "va": va, "vsize": vsize, "raw_ptr": raw_ptr, "raw_size": raw_size,
            })

    def va_to_offset(self, va: int, size: int = 1) -> int:
        rva = va - self.image_base
        for sec in self.sections:
            span = max(sec["vsize"], sec["raw_size"])
            if sec["va"] <= rva < sec["va"] + span:
                delta = rva - sec["va"]
                if delta + size > sec["raw_size"]:
                    break
                return sec["raw_ptr"] + delta
        raise ValueError(f"VA 0x{va:x} not backed by raw data")

    def read_va(self, va: int, size: int) -> bytes:
        off = self.va_to_offset(va, size)
        return self.data[off:off + size]

    def read_cstr(self, va: int, max_len: int = 256) -> str:
        off = self.va_to_offset(va, 1)
        end = self.data.find(b"\x00", off, off + max_len)
        if end < 0:
            raise ValueError(f"unterminated C string at 0x{va:x}")
        return self.data[off:end].decode("ascii")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        data = args.exe.read_bytes()
    except OSError as exc:
        print(f"par04_agent56_weight_scaling_enum_probe: cannot read exe: {exc}", file=sys.stderr)
        return 2
    sha = hashlib.sha256(data).hexdigest()
    errors = []
    if len(data) != EXE_SIZE:
        errors.append(f"exe size {len(data)} != {EXE_SIZE}")
    if sha != EXE_SHA256:
        errors.append(f"exe sha256 {sha} != {EXE_SHA256}")
    if errors:
        for err in errors:
            print(f"FAIL {err}", file=sys.stderr)
        return 1

    pe = PEImage(data)
    if pe.image_base != IMAGE_BASE:
        print(f"FAIL image_base 0x{pe.image_base:x} != 0x{IMAGE_BASE:x}", file=sys.stderr)
        return 1

    type_name = pe.read_cstr(ENUM_TYPE_NAME_VA)
    raw = pe.read_va(ENUM_ARRAY_VA, ENUM_COUNT * 16)
    entries = []
    for i in range(ENUM_COUNT):
        name_ptr, value = struct.unpack_from("<Qq", raw, i * 16)
        full_name = pe.read_cstr(name_ptr)
        entries.append({
            "index": i,
            "value": value,
            "name": full_name.rsplit("::", 1)[-1],
            "full_name": full_name,
            "name_ptr_va": f"0x{name_ptr:x}",
            "record_va": f"0x{ENUM_ARRAY_VA + i * 16:x}",
            "record_hex": raw[i * 16:(i + 1) * 16].hex(),
        })
    actual = [(e["full_name"], e["value"]) for e in entries]
    ok = type_name == "EBCS_FamSkillWeightScaling" and actual == EXPECTED
    report = {
        "schema": "dgps4.par04.agent56_weight_scaling_enum.v1",
        "exe": {
            "path": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "bytes": len(data),
            "sha256": sha,
            "image_base": f"0x{pe.image_base:x}",
        },
        "enum_type_name": type_name,
        "enum_type_name_va": f"0x{ENUM_TYPE_NAME_VA:x}",
        "array_va": f"0x{ENUM_ARRAY_VA:x}",
        "record_size": 16,
        "count": ENUM_COUNT,
        "entries": entries,
        "expected": [{"full_name": n, "value": v} for n, v in EXPECTED],
        "ok": ok,
    }
    if args.json_out is not None:
        out = args.json_out if args.json_out.is_absolute() else Path.cwd() / args.json_out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {out} sha256={hashlib.sha256(out.read_bytes()).hexdigest()}")
    print("par04_agent56_weight_scaling_enum_probe: "
          + " ".join(f"{e['name']}={e['value']}" for e in entries)
          + f" ok={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
