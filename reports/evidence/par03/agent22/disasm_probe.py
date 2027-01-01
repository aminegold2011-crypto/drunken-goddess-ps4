#!/usr/bin/env python3
"""Independent PE VA->file mapping + Capstone disassembly of original exe
AddBattleXP (0x144e05570) and ApplyLevelRow (0x144e05e50)."""
import hashlib
import struct
import sys

import capstone

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"


class PE:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        d = self.data
        assert d[:2] == b"MZ"
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        assert d[pe:pe + 4] == b"PE\0\0"
        coff = pe + 4
        nsec = struct.unpack_from("<H", d, coff + 2)[0]
        opt_size = struct.unpack_from("<H", d, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", d, opt)[0]
        assert magic == 0x20B, hex(magic)
        self.image_base = struct.unpack_from("<Q", d, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", d, opt + 56)[0]
        sec = opt + opt_size
        self.sections = []
        for i in range(nsec):
            s = sec + i * 40
            name = d[s:s + 8].rstrip(b"\0").decode("latin1")
            vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", d, s + 8)
            self.sections.append((name, va, vsize, rawptr, rawsize))

    def va_to_off(self, va):
        rva = va - self.image_base
        for name, sva, vsize, rawptr, rawsize in self.sections:
            if sva <= rva < sva + max(vsize, rawsize):
                off = rawptr + (rva - sva)
                if off < len(self.data):
                    return off
        raise ValueError(hex(va))

    def read(self, va, n):
        off = self.va_to_off(va)
        return self.data[off:off + n]


def dis(pe, start, count, label):
    print(f"\n==== {label} VA={hex(start)} ====")
    code = pe.read(start, count)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    n = 0
    for ins in md.disasm(code, start):
        print(f"{ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}")
        n += 1
        if ins.mnemonic == "ret" or (ins.mnemonic == "int3" and n > 2):
            break
    print(f"-- {n} instructions shown --")


def main():
    exe = sys.argv[1] if len(sys.argv) > 1 else EXE
    h = hashlib.sha256()
    with open(exe, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    pe = PE(exe)
    import os
    print(f"exe={exe}\nsize={os.path.getsize(exe)} sha256={h.hexdigest()}")
    print(f"image_base={hex(pe.image_base)} sections={[(s[0], hex(s[1]), hex(s[2]), hex(s[3]), hex(s[4])) for s in pe.sections]}")
    for spec in sys.argv[2:]:
        label, va, count = spec.split(":")
        dis(pe, int(va, 16), int(count, 16), label)


if __name__ == "__main__":
    main()
