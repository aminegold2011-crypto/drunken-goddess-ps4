import pefile, capstone, sys

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
pe = pefile.PE(EXE, fast_load=True)
IB = pe.OPTIONAL_HEADER.ImageBase
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = False

def off(va):
    rva = va - IB
    return pe.get_offset_from_rva(rva)

def disasm(va, length):
    data = pe.__data__[off(va):off(va)+length]
    out = []
    for ins in md.disasm(data, va):
        out.append((ins.address, ins.mnemonic, ins.op_str))
    return out

def show(title, va, length, filt=None):
    print(f"=== {title} @ 0x{va:x} (+{length} bytes) ===")
    for a, m, o in disasm(va, length):
        line = f"0x{a:x}: {m:8s} {o}"
        if filt is None or filt(a, m, o):
            print(line)
    print()

# IsFamOverkill 0x144df26b0: show full body until ret / next padding
ins = disasm(0x144df26b0, 0x120)
print("=== IsFamOverkill 0x144df26b0 body (until first ret + tail) ===")
for a, m, o in ins:
    print(f"0x{a:x}: {m:8s} {o}")
    if m == "ret" and a > 0x144df2730:
        break
print()

# Explicit check of the status byte +0x120 compare region from a31 report
print("=== IsFamOverkill region 0x144df2700..0x144df2770 ===")
for a, m, o in disasm(0x144df2700, 0x70):
    print(f"0x{a:x}: {m:8s} {o}")
print()

# CalcVictoryCoinReward 0x144ded2b0: list calls and +0x120 references
print("=== CalcVictoryCoinReward 0x144ded2b0 calls / key instructions ===")
for a, m, o in disasm(0x144ded2b0, 0x180):
    if m == "call" or "0x120" in o or "0xec" in o or "0xf0" in o or "0x124" in o:
        print(f"0x{a:x}: {m:8s} {o}")
print()

# Also show GetExcessAlcohol 0x144daa4d0 entry
print("=== GetExcessAlcohol 0x144daa4d0 (first 60 bytes) ===")
for a, m, o in disasm(0x144daa4d0, 0x40):
    print(f"0x{a:x}: {m:8s} {o}")
    if m == "ret":
        break
