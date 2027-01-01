#!/usr/bin/env python3
"""Agent-56 independent original-exe anchor verification for fix03.

Maps the original Shipping.exe (PE) and prints bytes + disassembly at the
cited VAs plus the IAT import descriptor for 0x1468F2910.
Derived evidence only; no exe bytes are written to the repo.
"""
from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
IMAGE_BASE = 0x140000000

data = EXE.read_bytes()
pe = pefile.PE(data=data, fast_load=False)
print("exe_sha256", hashlib.sha256(data).hexdigest())
print("exe_size", len(data))
print("image_base", hex(pe.OPTIONAL_HEADER.ImageBase))


def va_to_off(va: int) -> int:
    rva = va - IMAGE_BASE
    return pe.get_offset_from_rva(rva)


def read_va(va: int, n: int) -> bytes:
    off = va_to_off(va)
    return data[off:off + n]


def disasm(va: int, n: int = 48) -> None:
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    code = read_va(va, n)
    print(f"--- disasm {hex(va)} bytes={code.hex()}")
    for ins in md.disasm(code, va):
        print(f"  {ins.address:#x}: {ins.mnemonic} {ins.op_str}")


def iat_name(iat_va: int) -> str:
    for entry in pe.DIRECTORY_ENTRY_IMPORT:
        for imp in entry.imports:
            if imp.address == iat_va:
                return f"{entry.dll.decode()}!{imp.name.decode() if imp.name else imp.ordinal}"
    return "<not found>"


sites = [
    ("M1 GetEffectiveTotalXP", 0x144E07F00, 0x70),
    ("M5 SetCoin/AddSaveStat", 0x144E12810, 0x30),
    ("M5 COIN_ZERO", 0x144E128B0, 0x30),
    ("M6 is_special", 0x144DECE90, 0x50),
    ("ShippingDemoFlag", 0x144480680, 0x10),
]
for label, va, n in sites:
    print(f"=== {label} @ {hex(va)}")
    print("bytes@", hex(va), read_va(va, min(n, 16)).hex())
    disasm(va, n)

print("=== IAT 0x1468F2910:", iat_name(0x1468F2910))
print("IAT slot bytes:", read_va(0x1468F2910, 8).hex())
print("fallback 1.0f @0x146926338:", read_va(0x146926338, 4).hex())

# Targeted byte assertions from the report
checks = [
    (0x144E07F57, bytes.fromhex("ff15b3a9ae01"), "call [rip+0x1aea9b3] -> 0x1468f2910"),
    (0x144E128C6, bytes.fromhex("41b801000000"), "mov r8d,1"),
    (0x144E12810, None, "wrapper"),
    (0x144DECEB6, bytes.fromhex("807e48007403"), "cmp byte ptr [rsi+0x48],0; je +3"),
    (0x144480680, bytes.fromhex("32c0c3"), "xor al,al; ret"),
]
for va, want, desc in checks:
    got = read_va(va, len(want)) if want else None
    print(f"CHECK {hex(va)} want={want.hex() if want else None} got={got.hex() if got else None} {'OK' if want is None or got == want else 'FAIL'}  {desc}")

# Resolve the rip-relative call target manually
call = read_va(0x144E07F57, 6)
rel = struct.unpack("<i", call[2:6])[0]
target = 0x144E07F57 + 6 + rel
print("computed_call_target", hex(target), iat_name(target))
