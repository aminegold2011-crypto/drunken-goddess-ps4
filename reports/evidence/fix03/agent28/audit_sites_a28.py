from pathlib import Path
import hashlib, struct, pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
data = EXE.read_bytes(); pe = pefile.PE(data=data, fast_load=True); BASE = 0x140000000
def off(va): return pe.get_offset_from_rva(va - BASE)
def dis(va, n):
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    out = []
    for ins in md.disasm(data[off(va):off(va)+n], va):
        out.append(f"0x{ins.address:x}  {ins.bytes.hex()}  {ins.mnemonic} {ins.op_str}")
    return out
print("exe sha256", hashlib.sha256(data).hexdigest(), "size", len(data))
print("== M5 AddCoinHelper 0x144e128b8..0x144e128f0 ==")
for l in dis(0x144e128b0, 0x40): print("  ", l)
print("== M5 SetCoin wrapper 0x144e12810 ==")
for l in dis(0x144e12810, 0x10): print("  ", l)
print("== M6 CalcDrinkDeckBonus 0x144decea0..0x144deced8 ==")
for l in dis(0x144decea0, 0x38): print("  ", l)
print("== raw bytes ==")
for va,n,name in [(0x144e07f57,6,"call _finite"),(0x144e128c6,6,"mov r8d,1"),(0x144deceb6,4,"cmp byte [rsi+0x48],0"),(0x146926338,4,"fallback 1.0f"),(0x14793cbd8,16,"COIN_ZERO FName str?")]:
    b = data[off(va):off(va)+n]
    print(f"  0x{va:x} {name}: {b.hex()}")
print("  fallback f32 =", struct.unpack_from("<f", data, off(0x146926338))[0])
