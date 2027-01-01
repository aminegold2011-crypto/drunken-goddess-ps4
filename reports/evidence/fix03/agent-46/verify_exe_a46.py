"""Agent-46 independent exe byte/import/disasm verification for fix03 reopening.
Reads the original shipping exe from C:\\dgps4-cache\\original (never committed).
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
data = EXE.read_bytes()
sha = hashlib.sha256(data).hexdigest()
pe = struct.unpack_from("<I", data, 0x3C)[0]
nsec = struct.unpack_from("<H", data, pe + 6)[0]
optsz = struct.unpack_from("<H", data, pe + 20)[0]
opt = pe + 24
magic = struct.unpack_from("<H", data, opt)[0]
image_base = struct.unpack_from("<Q", data, opt + 24)[0]
size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
so = opt + optsz
secs = []
for i in range(nsec):
    o = so + i * 40
    name = data[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
    vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
    secs.append((name, va, vsize, rawsize, rawptr))

def rva2off(rva):
    for name, va, vsize, rawsize, rawptr in secs:
        if va <= rva < va + max(vsize, rawsize):
            d = rva - va
            if d < rawsize:
                return rawptr + d
    raise KeyError(hex(rva))

def read_va(va, n):
    off = rva2off(va - image_base)
    return data[off:off + n]

md = Cs(CS_ARCH_X86, CS_MODE_64)

def disasm(va, n):
    out = []
    for ins in md.disasm(read_va(va, n), va):
        out.append(f"{ins.address:#x}: {ins.bytes.hex()}  {ins.mnemonic} {ins.op_str}")
    return out

# import directory
imp_rva, imp_sz = struct.unpack_from("<II", data, opt + 112 + 8)  # data dir index 1
imports = {}
o = rva2off(imp_rva) if imp_rva else 0
while o:
    ilt, ts, fwd, name_rva, iat_rva = struct.unpack_from("<IIIII", data, o)
    if not name_rva and not iat_rva:
        break
    dll = data[rva2off(name_rva):].split(b"\0", 1)[0].decode("ascii", "replace")
    t = rva2off(ilt if ilt else iat_rva)
    k = 0
    while True:
        ent = struct.unpack_from("<Q", data, t + 8 * k)[0]
        if ent == 0:
            break
        slot_va = image_base + iat_rva + 8 * k
        if ent & (1 << 63):
            imports[slot_va] = (dll, f"ordinal_{ent & 0xFFFF}")
        else:
            name_va = image_base + (ent & 0x7FFFFFFF) + 2
            fn = data[rva2off(name_va - image_base):].split(b"\0", 1)[0].decode("ascii", "replace")
            imports[slot_va] = (dll, fn)
        k += 1
    o += 20

print("exe_sha256", sha)
print("size", len(data), "image_base", hex(image_base), "size_of_image", hex(size_of_image))
print("sections", [(s[0], hex(s[1]), hex(s[2]), hex(s[3]), hex(s[4])) for s in secs])

# 1) effective_total_xp finite gate
print("\n=== 0x144e07f00 effective_total_xp region ===")
for l in disasm(0x144E07F00, 0xA0):
    print(l)
print("\nbytes@0x144e07f57", read_va(0x144E07F57, 6).hex())
print("IAT slot 0x1468f2910 ->", imports.get(0x1468F2910))
print("fallback f32@0x146926338", struct.unpack("<f", read_va(0x146926338, 4))[0], read_va(0x146926338, 4).hex())

# find all indirect calls through same IAT slot: ff 15 disp32 where next+disp == 0x1468f2910
hits = []
i = 0
n = len(data)
while True:
    i = data.find(b"\xff\x15", i)
    if i < 0:
        break
    # map file offset to va
    for name, va, vsize, rawsize, rawptr in secs:
        if rawptr <= i < rawptr + rawsize:
            inst_off = i - rawptr
            va_hit = image_base + va + inst_off
            disp = struct.unpack_from("<i", data, i + 2)[0]
            tgt = va_hit + 6 + disp
            if tgt == 0x1468F2910:
                hits.append(hex(va_hit))
            break
    i += 1
print("all call [_finite] sites:", hits)

# 2) AddCoinHelper and SetCoin wrapper
print("\n=== 0x144e12810 SetCoin wrapper ===")
for l in disasm(0x144E12810, 0x10):
    print(l)
print("\n=== 0x144e12820 AddCoinHelper ===")
for l in disasm(0x144E12820, 0x100):
    print(l)

# 3) calc_drink_deck_bonus isSpecial gate
print("\n=== 0x144decde0 calc_drink_deck_bonus ===")
for l in disasm(0x144DECDE0, 0x220):
    print(l)

# 4) strings COIN_ZERO / COIN_EARNED
for s in ("COIN_ZERO", "COIN_EARNED"):
    b = s.encode("utf-16-le")
    idx = data.find(b)
    print(f"string {s} utf16 first off", hex(idx) if idx >= 0 else None)
    if idx >= 0:
        for name, va, vsize, rawsize, rawptr in secs:
            if rawptr <= idx < rawptr + rawsize:
                print("   VA", hex(image_base + va + idx - rawptr))
