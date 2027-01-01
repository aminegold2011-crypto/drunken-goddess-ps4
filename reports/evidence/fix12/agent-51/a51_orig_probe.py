#!/usr/bin/env python3
"""agent-51 independent probe of the original shipping exe (run on a peer with cache).
Prints sha256 + disassembly windows cited by fix12 helper findings:
  IsFamOverkill 0x144df26b0, CalcVictoryCoinReward 0x144ded2b0,
  GetExcessAlcohol 0x144daa4d0, ResetProgressForNewGame 0x144e106f0 (head + key windows),
  AchieveEnding 0x144e051a0 (head).
"""
import hashlib
import sys

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"


def main():
    import pefile
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64

    h = hashlib.sha256()
    n = 0
    with open(EXE, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
            n += len(b)
    print(f"EXE {EXE} bytes={n} sha256={h.hexdigest()}")

    pe = pefile.PE(EXE, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    print(f"ImageBase=0x{base:x}")
    sections = [(s.Name.rstrip(b"\x00").decode(), s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData) for s in pe.sections]

    def rva_to_off(rva):
        for name, va, vs, raw, rs in sections:
            if va <= rva < va + max(vs, rs):
                return raw + (rva - va)
        raise ValueError(f"rva 0x{rva:x} unmapped")

    md = Cs(CS_ARCH_X86, CS_MODE_64)

    def dis(va, length, label):
        print(f"\n==== {label} @ 0x{va:x} len=0x{length:x} ====")
        rva = va - base
        off = rva_to_off(rva)
        code = pe.__data__[off:off + length]
        for ins in md.disasm(code, va):
            print(f"0x{ins.address:x}: {ins.bytes.hex():24s} {ins.mnemonic} {ins.op_str}")

    dis(0x144daa4d0, 0x60, "GetExcessAlcohol")
    dis(0x144df26b0, 0xD8, "IsFamOverkill")
    dis(0x144ded2b0, 0x110, "CalcVictoryCoinReward")
    dis(0x144e051a0, 0x90, "AchieveEnding head")
    dis(0x144e106f0, 0x120, "ResetProgressForNewGame head")
    for va, ln, lab in [
        (0x144e10740, 0x40, "Reset 0x144e10740 (PendingToken1b0 / +0x1b8 write)"),
        (0x144e10810, 0x40, "Reset 0x144e10810 (ConsumedContinue)"),
        (0x144e0ea60, 0x40, "Challenge tail 0x144e0ea60"),
        (0x144e0eb20, 0x30, "Challenge reject 0x144e0eb20"),
        (0x144e10c80, 0x50, "Reset 0x144e10c80 (RestoredLastBattle -> rebuild)"),
        (0x144e11120, 0x30, "Reset 0x144e11120 (DeleteOldSave call)"),
        (0x144e11530, 0x40, "DeleteOldSave 0x144e11530"),
        (0x144e115c0, 0x30, "DeleteOldSave 0x144e115c0 (drop save ptr)"),
    ]:
        dis(va, ln, lab)


if __name__ == "__main__":
    main()
