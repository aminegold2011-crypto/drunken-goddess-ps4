#!/usr/bin/env python3
"""agent-51 probe 2: full disasm of ResetProgressForNewGame 0x144e106f0..0x144e11600
plus call targets for early returns, written to stdout."""
import hashlib
import sys

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"


def main():
    import pefile
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64

    pe = pefile.PE(EXE, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    sections = [(s.VirtualAddress, max(s.Misc_VirtualSize, s.SizeOfRawData), s.PointerToRawData) for s in pe.sections]

    def rva_to_off(rva):
        for va, size, raw in sections:
            if va <= rva < va + size:
                return raw + (rva - va)
        raise ValueError(hex(rva))

    md = Cs(CS_ARCH_X86, CS_MODE_64)
    start, end = 0x144e106f0, 0x144e11620
    code = pe.__data__[rva_to_off(start - base): rva_to_off(start - base) + (end - start)]
    insns = list(md.disasm(code, start))
    # Print compact instruction listing
    for ins in insns:
        print(f"0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")
    # Also disassemble helper 0x144e0e090 and 0x144e0e970 (challenge tail entry)
    for va, ln, lab in [(0x144e0e090, 0x90, "helper 0x144e0e090"), (0x144e0e970, 0x80, "challenge entry 0x144e0e970")]:
        print(f"\n==== {lab} ====")
        c = pe.__data__[rva_to_off(va - base): rva_to_off(va - base) + ln]
        for ins in md.disasm(c, va):
            print(f"0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")


if __name__ == "__main__":
    main()
