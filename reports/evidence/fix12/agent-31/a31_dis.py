#!/usr/bin/env python3
"""agent-31 disassembler helper: PE RVA->file offset + capstone linear disasm."""
import struct, sys, json
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
IMAGE_BASE = 0x140000000

def load():
    data = open(EXE, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[pe:pe+4] == b"PE\0\0"
    nsec = struct.unpack_from("<H", data, pe+6)[0]
    optsz = struct.unpack_from("<H", data, pe+20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    assert magic == 0x20B, hex(magic)
    image_base = struct.unpack_from("<Q", data, opt+24)[0]
    sec_off = opt + optsz
    secs = []
    for i in range(nsec):
        o = sec_off + i*40
        name = data[o:o+8].rstrip(b"\0").decode(errors="replace")
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, o+8)
        secs.append((name, vaddr, vsize, rptr, rsize))
    return data, secs, image_base

DATA, SECS, IBASE = load()

def rva_to_off(rva):
    for name, vaddr, vsize, rptr, rsize in SECS:
        if vaddr <= rva < vaddr + max(vsize, rsize):
            return rptr + (rva - vaddr)
    raise ValueError(hex(rva))

def read_rva(rva, n):
    o = rva_to_off(rva)
    return DATA[o:o+n]

def disasm_va(va, count=64, stop_ret=True):
    rva = va - IBASE
    code = read_rva(rva, count*8)
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = False
    out = []
    for ins in md.disasm(code, va):
        out.append(f"0x{ins.address:x}: {ins.mnemonic} {ins.op_str}".rstrip())
        if len(out) >= count:
            break
    return out

if __name__ == "__main__":
    for a in sys.argv[1:]:
        va = int(a, 16)
        if va < IBASE:
            va += IBASE
        print("=== disasm", hex(va))
        for line in disasm_va(va, 70):
            print(line)
