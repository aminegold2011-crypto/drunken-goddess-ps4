import pefile, capstone, sys
exe = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
pe = pefile.PE(exe, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
data = pe.get_memory_mapped_image()
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
def dis(va, n):
    off = va - base
    code = data[off:off+n]
    for ins in md.disasm(code, va):
        print(f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}")
print("=== IsFamOverkill 0x144df26b0 ===")
dis(0x144df26b0, 0xd8)
print("=== CalcVictoryCoinReward around call 0x144ded350 ===")
dis(0x144ded2f0, 0xd0)
