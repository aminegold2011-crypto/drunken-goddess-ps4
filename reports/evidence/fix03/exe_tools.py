#!/usr/bin/env python3
"""Minimal PE VA->file mapping + capstone disassembler for the original exe.

Used by agent-17 par02 P02-C recovered-logic review. No original bytes are
printed wholesale; only short instruction excerpts are emitted for evidence.
"""
from __future__ import annotations
import hashlib
import struct
import sys
from pathlib import Path

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
IMAGE_BASE = 0x140000000

class PE:
    def __init__(self, path=EXE):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        assert self.data[:2] == b"MZ"
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        assert self.data[pe:pe+4] == b"PE\0\0"
        coff = pe + 4
        (machine, nsec, ts, ptrsym, nsym, optsz, chars) = struct.unpack_from("<HHIIIHH", self.data, coff)
        opt = coff + 20
        magic = struct.unpack_from("<H", self.data, opt)[0]
        assert magic == 0x20b, hex(magic)
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.entry_rva = struct.unpack_from("<I", self.data, opt + 16)[0]
        self.size_of_image = struct.unpack_from("<I", self.data, opt + 56)[0]
        nsec_off = opt + optsz
        self.sections = []
        for i in range(nsec):
            off = nsec_off + i * 40
            name = self.data[off:off+8].rstrip(b"\0").decode("latin1")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", self.data, off+8)
            self.sections.append(dict(name=name, vsize=vsize, vaddr=vaddr, rawsize=rawsize, rawptr=rawptr))
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.size = len(self.data)

    def va2off(self, va: int):
        rva = va - self.image_base
        for s in self.sections:
            span = max(s["vsize"], s["rawsize"])
            if s["vaddr"] <= rva < s["vaddr"] + span:
                d = rva - s["vaddr"]
                if d < s["rawsize"]:
                    return s["rawptr"] + d
                return None
        return None

    def read(self, va: int, n: int) -> bytes:
        off = self.va2off(va)
        if off is None:
            raise ValueError(f"VA {va:#x} not file-backed")
        return self.data[off:off+n]

    def read_cstr(self, va: int, maxn=4096) -> bytes:
        out = bytearray()
        off = self.va2off(va)
        while off is not None and off < len(self.data) and len(out) < maxn:
            b = self.data[off]
            if b == 0:
                break
            out.append(b)
            off += 1
        return bytes(out)


def disasm(pe: PE, va: int, length: int, stop_at_cc: bool = False):
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    code = pe.read(va, length)
    out = []
    for ins in md.disasm(code, va):
        out.append(ins)
        if stop_at_cc and ins.mnemonic == "int3":
            break
    return out


def find_func_end(pe: PE, va: int, maxlen=0x3000):
    """Disassemble linearly until a ret/jmp-heavy tail followed by int3 padding."""
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    # capstone can stop on next instruction after ret when next bytes are int3
    off = pe.va2off(va)
    raw = pe.data[off:off+maxlen]
    insns = list(md.disasm(raw, va))
    for i, ins in enumerate(insns):
        if ins.mnemonic in ("ret", "retn"):
            # look ahead: if next bytes start with int3/cc padding or another func prologue
            nxt = ins.address + ins.size
            nb = raw[nxt-va:nxt-va+16]
            if nb and nb[0] == 0xCC:
                return ins.address + ins.size
            if nb[:1] in (b"\xc3",) or nb[:4] == b"\x48\x89\x5c\x24":
                return ins.address + ins.size
    return None


if __name__ == "__main__":
    pe = PE()
    print(f"sha256={pe.sha256} size={pe.size} image_base={pe.image_base:#x} sections={len(pe.sections)}")
    for s in pe.sections:
        print(f"  {s['name']:8s} vaddr={s['vaddr']:#x} vsize={s['vsize']:#x} rawptr={s['rawptr']:#x} rawsize={s['rawsize']:#x}")
    va = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x144E0A7B0
    n = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x400
    for ins in disasm(pe, va, n, stop_at_cc=True):
        print(f"{ins.address:#x}: {ins.bytes.hex():24s} {ins.mnemonic:8s} {ins.op_str}")
