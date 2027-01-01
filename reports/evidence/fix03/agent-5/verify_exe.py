import ctypes, hashlib, json, struct, sys
from pathlib import Path
import pefile, capstone

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
data = EXE.read_bytes()
pe = pefile.PE(data=data, fast_load=False)
ib = pe.OPTIONAL_HEADER.ImageBase
print("exe", EXE)
print("size", len(data), "sha256", hashlib.sha256(data).hexdigest())
print("image_base", hex(ib))

def read_va(va, n):
    rva = va - ib
    off = pe.get_offset_from_rva(rva)
    return data[off:off+n]

# PE sections sanity
for s in pe.sections:
    if read_va(0x144e07f57, 1) and s.VirtualAddress <= 0x144e07f57 - ib < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
        print("code_section", s.Name.rstrip(b"\x00").decode(), "va_range", hex(ib + s.VirtualAddress), hex(ib + s.VirtualAddress + s.SizeOfRawData))

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
def disasm(va, n, label):
    b = read_va(va, n)
    print(f"--- {label} @ {hex(va)} bytes={b.hex()}")
    for ins in md.disasm(b, va):
        print(f"  {hex(ins.address)}: {ins.mnemonic} {ins.op_str}")

disasm(0x144E07F4C, 0x2c, "GetEffectiveTotalXP _finite gate")

# Resolve IAT slot
slot = 0x1468F2910
b_call = read_va(0x144E07F57, 6)
rel = struct.unpack("<i", b_call[2:6])[0]
target = 0x144E07F57 + 6 + rel
print("call_target_slot", hex(target), "expected", hex(slot), "match", target == slot)
slot_ptr = struct.unpack("<Q", read_va(slot, 8))[0]
print("slot_value", hex(slot_ptr))
found = None
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    dll = entry.dll.decode(errors="replace")
    for imp in entry.imports:
        if imp.address == slot or imp.address == target:
            found = (hex(imp.address), dll, imp.name.decode() if imp.name else None)
print("import_resolution", found)
# Also search all imports named _finite
fins = []
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    for imp in entry.imports:
        if imp.name and imp.name.lower() == b"_finite":
            fins.append((hex(imp.address), entry.dll.decode(), imp.name.decode()))
print("all_finite_imports", fins)

fb = read_va(0x146926338, 4)
print("fallback_float_bytes", fb.hex(), "value", struct.unpack("<f", fb)[0])

disasm(0x144E12810, 0x10, "SetCoin wrapper")
disasm(0x144E128A0, 0x36, "AddCoinHelper COIN_ZERO stat region")

# locate COIN_ZERO UTF-16
needle = "COIN_ZERO".encode("utf-16le")
pos = 0; hits = []
while True:
    i = data.find(needle, pos)
    if i < 0: break
    hits.append(hex(ib + pe.get_rva_from_offset(i)))
    pos = i + 1
print("COIN_ZERO_utf16_hits", hits[:10])

disasm(0x144DECEA0, 0x22, "CalcDrinkDeckBonus is_special byte test")

# Real CRT _finite behavior on this host (ucrtbase)
u = ctypes.CDLL("ucrtbase")
fn = u._finite
fn.argtypes = [ctypes.c_double]; fn.restype = ctypes.c_int
vals = [("+inf", float("inf")), ("-inf", float("-inf")), ("nan", float("nan")), ("-0.0", -0.0), ("0.0", 0.0), ("-1.0", -1.0), ("1.5", 1.5), ("1e30", 1e30)]
print("ucrtbase _finite:", [(n, fn(v)) for n, v in vals])
