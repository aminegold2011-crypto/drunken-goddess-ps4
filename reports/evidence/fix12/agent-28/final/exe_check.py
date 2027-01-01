#!/usr/bin/env python3
"""Independent original-exe disassembly anchors for fix12 helper agent-28.

Parses the PE headers directly (no pefile dependency) and disassembles with
capstone around the addresses cited by the fix12 evidence table, to confirm
independently that the instructions really exist in the shipping original exe.
"""
from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path

import capstone

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")


class PE:
    def __init__(self, path: Path):
        self.data = path.read_bytes()
        d = self.data
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        assert d[pe:pe + 4] == b"PE\0\0"
        nsec = struct.unpack_from("<H", d, pe + 6)[0]
        opt = struct.unpack_from("<H", d, pe + 20)[0]
        magic = struct.unpack_from("<H", d, pe + 24)[0]
        self.image_base = struct.unpack_from("<Q", d, pe + 24 + 24)[0] if magic == 0x20B else struct.unpack_from("<I", d, pe + 24 + 28)[0]
        self.size_image = struct.unpack_from("<I", d, pe + 24 + 56)[0]
        sec_off = pe + 24 + opt
        self.sections = []
        for i in range(nsec):
            o = sec_off + i * 40
            name = d[o:o + 8].rstrip(b"\0").decode("latin1")
            vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", d, o + 8)
            self.sections.append((name, vaddr, vsize, roff, rsize))

    def va_to_off(self, va: int):
        rva = va - self.image_base
        for name, vaddr, vsize, roff, rsize in self.sections:
            if vaddr <= rva < vaddr + max(vsize, rsize):
                return roff + (rva - vaddr)
        return None

    def off_to_va(self, off: int):
        for name, vaddr, vsize, roff, rsize in self.sections:
            if roff <= off < roff + (rsize or vsize):
                return self.image_base + vaddr + (off - roff)
        return None

    def read(self, va: int, n: int) -> bytes:
        off = self.va_to_off(va)
        if off is None:
            raise ValueError(f"VA {va:#x} not mapped")
        return self.data[off:off + n]


def fmt_insn(md, insn) -> str:
    return f"{insn.address:#x}: {insn.mnemonic} {insn.op_str}".rstrip()


def disasm(pe: PE, md, start_va: int, count: int = 14, stop_at_ret: bool = False):
    code = pe.read(start_va, 16 * count + 32)
    out = []
    for i, insn in enumerate(md.disasm(code, start_va)):
        out.append(fmt_insn(md, insn))
        if i + 1 >= count:
            break
        if stop_at_ret and insn.mnemonic in ("ret", "jmp"):
            break
    return out


def search_range(pe: PE, md, start_va: int, end_va: int, pred, max_hits: int = 12):
    hits = []
    for insn in md.disasm(pe.read(start_va, end_va - start_va), start_va):
        if pred(insn):
            hits.append(fmt_insn(md, insn))
            if len(hits) >= max_hits:
                break
    return hits


def main() -> int:
    if not EXE.exists():
        print(f"MISSING exe: {EXE}")
        return 2
    h = hashlib.sha256(EXE.read_bytes()).hexdigest()
    pe = PE(EXE)
    print(f"exe={EXE}")
    print(f"bytes={EXE.stat().st_size} sha256={h} image_base={pe.image_base:#x}")
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False

    checks = []

    def show(title, va, count=16, stop_at_ret=False):
        print(f"\n=== {title} @ {va:#x}")
        try:
            for line in disasm(pe, md, va, count=count, stop_at_ret=stop_at_ret):
                print("  " + line)
        except Exception as e:  # noqa: BLE001
            print(f"  ERROR: {e}")

    # F2: IsFamOverkill reads player status byte +0x120; CalcVictoryCoinReward calls it
    show("IsFamOverkill entry 0x144df26b0", 0x144DF26B0, 14)
    win = search_range(pe, md, 0x144DF26B0, 0x144DF2900,
                       lambda i: "+ 0x120]" in i.op_str and i.mnemonic in ("cmp", "movzx", "mov", "test"))
    print("\n=== IsFamOverkill +0x120 reads (0x144df26b0..0x144df2900)")
    for l in win:
        print("  " + l)
    checks.append(("IsFamOverkill_+0x120_read", any("+ 0x120]" in l and "cmp" in l for l in win)))
    show("CalcVictoryCoinReward entry 0x144ded2b0", 0x144DED2B0, 8)
    calls = search_range(pe, md, 0x144DED2B0, 0x144DED420,
                         lambda i: i.mnemonic == "call" and any(x in i.op_str for x in ("26b0", "26b8", "273c")))
    print("\n=== CalcVictoryCoinReward calls into IsFamOverkill (0x144ded2b0..0x144ded420)")
    for l in calls:
        print("  " + l)
    checks.append(("CalcVictoryCoinReward_calls_IsFamOverkill", bool(calls)))

    # F6/F7: ResetProgressForNewGame early returns, rebuild, DeleteOldSave, Challenge save write
    show("ResetProgressForNewGame entry 0x144e106f0", 0x144E106F0, 12)
    show("ResetProgressForNewGame 0x144e10760 (PendingToken/Blocked early return)", 0x144E10760, 12)
    show("ResetProgressForNewGame 0x144e10820 (ConsumedContinue early return)", 0x144E10820, 12)
    show("ResetProgressForNewGame 0x144e10c90 (restored-last-battle / rebuild boundary)", 0x144E10C90, 14)
    show("DeleteOldSave 0x144e11540", 0x144E11540, 10)
    show("Challenge tail 0x144e0e970", 0x144E0E970, 8)
    show("Challenge save write 0x144e0ea70", 0x144E0EA70, 14)
    ea = search_range(pe, md, 0x144E0EA00, 0x144E0EB00,
                      lambda i: "+ 0x1b8]" in i.op_str and i.mnemonic in ("mov", "movzx", "cmp"))
    print("\n=== Challenge tail +0x1b8 accesses (0x144e0ea00..0x144e0eb00)")
    for l in ea:
        print("  " + l)
    checks.append(("Challenge_tail_writes_save_+0x1b8", bool(ea)))

    # F2 polarity: MarkFamWon 0x144e0d530
    show("MarkFamWon entry 0x144e0d530", 0x144E0D530, 22)
    # F7: AchieveEnding dedupe 0x144e051a0
    show("AchieveEnding entry 0x144e051a0", 0x144E051A0, 26)
    # F6: GetRetryOpenLevelOptions 0x144e65a70
    show("GetRetryOpenLevelOptions entry 0x144e65a70", 0x144E65A70, 10)
    # a37: SetLevelUpOnly writes +0x328
    show("SetLevelUpOnly entry 0x144e65f50", 0x144E65F50, 12)

    # p86 scoring constants/functions cited by par03 (XPMultiplier etc.) - check Exports? keep to anchors above.
    print("\n=== SUMMARY")
    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    bad = [n for n, ok in checks if not ok]
    print(f"anchors: {len(checks) - len(bad)}/{len(checks)} passed")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
