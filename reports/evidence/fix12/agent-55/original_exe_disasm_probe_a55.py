#!/usr/bin/env python
# Agent-55 independent original-exe disassembly probe for fix12 helper verification.
# Dumps exact instruction windows used to compare original behavior vs port tree.
import hashlib
import struct
import sys

import capstone

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
if len(sys.argv) > 1:
    EXE = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else "orig_disasm_a55.txt"

with open(EXE, "rb") as fh:
    data = fh.read()

sha = hashlib.sha256(data).hexdigest()
pe_off = struct.unpack_from("<I", data, 0x3C)[0]
assert data[pe_off:pe_off + 4] == b"PE\0\0"
machine, nsec = struct.unpack_from("<HH", data, pe_off + 4)
opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
opt_off = pe_off + 24
magic = struct.unpack_from("<H", data, opt_off)[0]
assert magic == 0x20B, hex(magic)
image_base = struct.unpack_from("<Q", data, opt_off + 24)[0]
sec_off = opt_off + opt_size
sections = []
for i in range(nsec):
    off = sec_off + i * 40
    name = data[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
    vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", data, off + 8)
    sections.append((name, vaddr, vsize, roff, rsize))


def va_to_off(va):
    rva = va - image_base
    for name, vaddr, vsize, roff, rsize in sections:
        if vaddr <= rva < vaddr + max(vsize, rsize):
            return roff + (rva - vaddr)
    raise ValueError("unmapped %x" % va)


md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = False

WINDOWS = [
    ("RestartMainGame 0x144df5ed0 (T27 CS_Battle_Draw @45)", 0x144df5ed0, 0x144df5f90),
    ("DrinkerStatus reset helper 0x144dab010", 0x144dab000, 0x144dab090),
    ("IsFamOverkill 0x144df26b0", 0x144df26b0, 0x144df27b0),
    ("CalcVictoryCoinReward 0x144ded2b0 overkill call", 0x144ded2b0, 0x144ded3c0),
    ("ResetProgressForNewGame 0x144e106f0 entry/branches", 0x144e106f0, 0x144e10790),
    ("ResetProgressForNewGame 0x144e10820..10870", 0x144e10820, 0x144e10870),
    ("ResetProgressForNewGame 0x144e10c80..10cc0 (rebuild)", 0x144e10c80, 0x144e10cc0),
    ("Challenge tail 0x144e0e970 (save+0x1b8=1)", 0x144e0e970, 0x144e0eab0),
    ("AchieveEnding dedup 0x144e051a0", 0x144e051a0, 0x144e05260),
]

lines = []
lines.append("EXE=%s" % EXE)
lines.append("size=%d sha256=%s image_base=0x%x" % (len(data), sha, image_base))
lines.append("sections=%s" % [(n, hex(v), hex(rs)) for n, v, vs, ro, rs in sections])
for title, start, end in WINDOWS:
    lines.append("")
    lines.append("=== %s ===" % title)
    lines.append("-- range 0x%x..0x%x --" % (start, end))
    off = va_to_off(start)
    blob = data[off:off + (end - start)]
    # hex bytes of boundary anchors first
    lines.append("bytes@start=%s" % blob[:16].hex())
    for ins in md.disasm(blob, start):
        lines.append("0x%x: %-24s %s %s" % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
    fh.write("\n".join(lines) + "\n")
print("wrote", OUT, "lines", len(lines), "sha256(exe)=", sha)
