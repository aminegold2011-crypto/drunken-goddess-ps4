#!/usr/bin/env python3
r"""agent-55 fix03/par03 static anchor audit on the original shipping exe.

Verifies the three reopened-fix03 exe anchors directly from the original PE
(never committed to the repo): the 0x144e07f57 indirect `_finite` call and its
IAT slot 0x1468f2910, the 0x146926338 1.0f fallback constant, the M5
COIN_ZERO AddSaveStat value 1 setup, and the M6 is_special byte compare.

Usage:
  python reports/evidence/fix03/agent-55/exe_anchor_check.py \
      [--exe C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe] \
      [--out reports/evidence/fix03/agent-55/exe_anchor_checks.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXPECTED_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)


def va_to_off(pe: pefile.PE, va: int) -> int:
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    for sec in pe.sections:
        start = sec.VirtualAddress
        end = start + max(sec.Misc_VirtualSize, sec.SizeOfRawData)
        if start <= rva < end:
            return sec.PointerToRawData + (rva - start)
    raise KeyError(f"VA 0x{va:x} not in any section")


def bytes_at(pe: pefile.PE, image: bytes, va: int, n: int) -> bytes:
    off = va_to_off(pe, va)
    return image[off:off + n]


def disasm(pe: pefile.PE, image: bytes, va: int, n: int):
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    code = bytes_at(pe, image, va, n)
    return [
        {
            "va": f"0x{ins.address:x}",
            "bytes": ins.bytes.hex(),
            "text": f"{ins.mnemonic} {ins.op_str}".strip(),
        }
        for ins in md.disasm(code, va)
    ]


def find_import(pe: pefile.PE, iat_va: int):
    for entry in pe.DIRECTORY_ENTRY_IMPORT:
        dll = entry.dll.decode("ascii", "replace")
        for imp in entry.imports:
            if imp.address == iat_va:
                name = imp.name.decode("ascii", "replace") if imp.name else f"ordinal {imp.ordinal}"
                return dll, name
    return None, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "exe_anchor_checks.json"))
    args = ap.parse_args()
    exe = Path(args.exe)
    data = exe.read_bytes()
    pe = pefile.PE(data=data, fast_load=False)
    ibase = pe.OPTIONAL_HEADER.ImageBase
    sha = hashlib.sha256(data).hexdigest()
    checks = []
    ok = True

    def add(name, passed, **info):
        nonlocal ok
        ok = ok and passed
        checks.append({"name": name, "pass": bool(passed), **info})

    add("exe_sha256_size_image_base",
        sha == EXPECTED_SHA and len(data) == EXPECTED_SIZE and ibase == 0x140000000,
        sha256=sha, size=len(data), image_base=f"0x{ibase:x}")

    call_va = 0x144E07F57
    call_bytes = bytes_at(pe, data, call_va, 6)
    call_target = call_va + 6 + struct.unpack("<i", call_bytes[2:6])[0]
    ins = disasm(pe, data, call_va, 6)
    add("call_0x144e07f57_indirect_iat",
        call_bytes[:2] == b"\xff\x15" and call_target == 0x1468F2910
        and ins and "qword ptr [rip + 0x1aea9b3]" in ins[0]["text"],
        va=f"0x{call_va:x}", raw=call_bytes.hex(), disasm=ins[0] if ins else None,
        target=f"0x{call_target:x}")

    dll, sym = find_import(pe, 0x1468F2910)
    add("iat_0x1468f2910_finite_import",
        dll is not None and sym == "_finite" and "api-ms-win-crt-math" in dll,
        iat_va="0x1468f2910", dll=dll, symbol=sym)

    around = disasm(pe, data, 0x144E07F3E, 0x38)
    txt = {i["va"]: i["text"] for i in around}
    add("finite_gate_test_je_fallback",
        "0x144e07f5d" in txt and txt["0x144e07f5d"].startswith("test eax, eax")
        and "0x144e07f5f" in txt and txt["0x144e07f5f"].startswith("je 0x144e07f69"),
        disasm=around)

    one_bytes = bytes_at(pe, data, 0x146926338, 4)
    one_f = struct.unpack("<f", one_bytes)[0]
    add("fallback_const_0x146926338_is_1_0f",
        one_bytes == bytes.fromhex("0000803f") and one_f == 1.0,
        va="0x146926338", raw=one_bytes.hex(), float32=one_f)

    m5_bytes = bytes_at(pe, data, 0x144E128C6, 6)
    m5_ins = disasm(pe, data, 0x144E128C6, 0x11)
    m5_call = next((x for x in m5_ins if x["va"] == "0x144e128d2"), None)
    m5_call_target = None
    if m5_call and m5_call["text"].startswith("call "):
        m5_call_target = int(m5_call["text"].split()[1], 16)
    add("m5_0x144e128c6_mov_r8d_1_before_call",
        m5_bytes == bytes.fromhex("41b801000000") and m5_call_target == 0x144DD9DE0,
        va="0x144e128c6", raw=m5_bytes.hex(), disasm=m5_ins,
        call_va="0x144e128d2",
        call_target=f"0x{m5_call_target:x}" if m5_call_target else None)

    m6_bytes = bytes_at(pe, data, 0x144DECEB6, 5)
    m6_ins = disasm(pe, data, 0x144DECEB6, 5)
    add("m6_0x144deceb6_cmp_byte_rsi_0x48_zero",
        m6_bytes[:4] == bytes.fromhex("807e4800") and m6_ins
        and "byte ptr [rsi + 0x48], 0" in m6_ins[0]["text"],
        va="0x144deceb6", raw=m6_bytes.hex(), disasm=m6_ins[0] if m6_ins else None)

    result = {
        "agent": "agent-55 (help-fix03)",
        "exe_sha256": sha,
        "exe_size": len(data),
        "image_base": f"0x{ibase:x}",
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if c["pass"]),
        "all_pass": ok,
        "checks": checks,
    }
    outp = Path(args.out)
    with open(outp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({"checks_passed": result["checks_passed"], "checks_total": result["checks_total"], "all_pass": ok}))
    for c in checks:
        print(f"  {'PASS' if c['pass'] else 'FAIL'} {c['name']}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
