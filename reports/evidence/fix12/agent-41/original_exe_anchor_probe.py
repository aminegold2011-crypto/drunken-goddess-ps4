#!/usr/bin/env python3
"""fix12 helper agent-41: independent original-exe anchor disassembly.

Read-only probe over the original shipping executable (never committed) using
pefile + capstone. Prints the exact instruction streams at the recovered
anchors cited in the fix12 final-tree review.

Usage: python original_exe_anchor_probe.py [--exe PATH]
Requires: pip install pefile capstone
"""
import argparse
import hashlib

import pefile
from capstone import CS_ARCH_X86, CS_MODE_64, Cs

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

ANCHORS = [
    ("IsFamOverkill 0x144df26b0 (player-busted +0x120 gate)", 0x144DF26B0, 55),
    ("CalcVictoryCoinReward 0x144ded2b0: call IsFamOverkill @0x144ded350", 0x144DED330, 14),
    ("ResetProgressForNewGame 0x144e106f0: Challenge/guard/1b0 branches", 0x144E10700, 34),
    ("ResetProgressForNewGame: 0x144e10ca4 RestoredLastBattle before rebuild", 0x144E10C90, 8),
    ("Challenge tail 0x144e0e970: fam_won write 0x144e0ea8a (ecx=1 @0x144e0ea58)", 0x144E0EA58, 16),
    ("AchieveEnding 0x144e051a0 entry (edx==0 early out)", 0x144E051A0, 16),
    ("AchieveEnding dedupe loop / append 0x144e0525d", 0x144E0525D, 30),
    ("ResolveRetryButtonText 0x144e65ec0 (hide > override > default)", 0x144E65EC0, 34),
    ("SetLevelUpOnly leaf 0x144e65f50", 0x144E65F50, 3),
    ("ShowGrowthScreen Execute: SetLevelUpOnly(0)/SetRetryText/slot+0x2e8", 0x144D870EB, 15),
    ("ShowGrowthScreenLeftOnly slot 0x144d872c0 (empty text + hide +0x340=1)", 0x144D872C0, 12),
    ("ShowLevelUp Execute: SetLevelUpOnly(1) + OnGrowthFinished bind", 0x144D89288, 12),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    args = ap.parse_args()
    raw = open(args.exe, "rb").read()
    print(f"exe={args.exe}")
    print(f"size={len(raw)} sha256={hashlib.sha256(raw).hexdigest()}")
    pe = pefile.PE(data=raw, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    print(f"image_base={base:#x}")
    md = Cs(CS_ARCH_X86, CS_MODE_64)

    def rva_to_off(rva: int) -> int:
        for s in pe.sections:
            if s.VirtualAddress <= rva < s.VirtualAddress + max(
                s.Misc_VirtualSize, s.SizeOfRawData
            ):
                return s.PointerToRawData + rva - s.VirtualAddress
        raise ValueError(hex(rva))

    for label, va, count in ANCHORS:
        print(f"==== {label}")
        off = rva_to_off(va - base)
        for i, ins in enumerate(md.disasm(raw[off : off + count * 15], va)):
            if i >= count:
                break
            print(f"{ins.address:#x}: {ins.bytes.hex():<20} {ins.mnemonic} {ins.op_str}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
