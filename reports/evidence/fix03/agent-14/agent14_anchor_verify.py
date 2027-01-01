#!/usr/bin/env python3
"""Agent-14 independent original-exe anchor verification for fix03.

Reads the local original cache (never committed) and prints derived facts only:
exe size/sha256, import name for IAT 0x1468f2910, raw bytes and a minimal
disassembly window for the three reopened par03 anchors (M1 _finite gate,
M5 COIN_ZERO value, M6 is_special low byte).  Re-run:
  python reports/evidence/fix03/agent-14/agent14_anchor_verify.py
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
PINNED_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

import capstone
import pefile


def main() -> int:
    data = EXE.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    pe = pefile.PE(data=data, fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    ib = pe.OPTIONAL_HEADER.ImageBase

    def off(va: int) -> int:
        return pe.get_offset_from_rva(va - ib)

    def dis(va: int, n: int):
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        return [f"{i.address:016x} {i.bytes.hex()} {i.mnemonic} {i.op_str}"
                for i in md.disasm(data[off(va):off(va) + n], va)]

    iat = 0x1468F2910
    iat_name = None
    for entry in pe.DIRECTORY_ENTRY_IMPORT:
        for imp in entry.imports:
            if imp.address == iat:
                iat_name = f"{entry.dll.decode()}!{imp.name.decode()}"
    call_bytes = data[off(0x144E07F57):off(0x144E07F57) + 6]
    call_target = 0x144E07F57 + 6 + struct.unpack_from("<i", call_bytes, 2)[0]
    out = {
        "exe_sha256": sha,
        "exe_sha256_matches_pin": sha == PINNED_SHA,
        "exe_bytes": len(data),
        "image_base": hex(ib),
        "iat_0x1468f2910_import": iat_name,
        "m1_call_site_0x144e07f57_bytes": call_bytes.hex(),
        "m1_call_target": hex(call_target),
        "m1_fallback_rodata_0x146926338_f32": hex(struct.unpack_from("<I", data, off(0x146926338))[0]),
        "m1_disasm_window": dis(0x144E07F44, 0x34),
        "m5_0x144e128c6_bytes": data[off(0x144E128C6):off(0x144E128C6) + 6].hex(),
        "m5_disasm_helper_head": dis(0x144E128B5, 0x24),
        "m5_disasm_setcoin_wrapper": dis(0x144E12810, 0x8),
        "m6_0x144deceb6_bytes": data[off(0x144DECEB6):off(0x144DECEB6) + 6].hex(),
        "m6_disasm_window": dis(0x144DECEB6, 0x12),
    }
    print(json.dumps(out, indent=1))
    ok = (sha == PINNED_SHA and iat_name == "api-ms-win-crt-math-l1-1-0.dll!_finite"
          and call_bytes.hex() == "ff15b3a9ae01" and call_target == iat
          and out["m1_fallback_rodata_0x146926338_f32"] == "0x3f800000"
          and out["m5_0x144e128c6_bytes"] == "41b801000000"
          and out["m6_0x144deceb6_bytes"] == "807e48007403")
    print("ANCHOR_VERIFY", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
