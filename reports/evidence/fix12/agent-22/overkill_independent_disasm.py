import hashlib, pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
p = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
raw = open(p, "rb").read()
print("size", len(raw), "sha256", hashlib.sha256(raw).hexdigest())
pe = pefile.PE(data=raw, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
print("image_base", hex(base))
md = Cs(CS_ARCH_X86, CS_MODE_64)
def dis(va, n, label):
    code = pe.get_data(va - base, n)
    print(f"\n=== {label} {hex(va)} (rva {hex(va-base)}, file_off {hex(pe.get_offset_from_rva(va-base))}) ===")
    for ins in md.disasm(code, va):
        print(f"{ins.address:016x}: {ins.bytes.hex():<24} {ins.mnemonic} {ins.op_str}")
dis(0x144df26b0, 0xe0, "IsFamOverkill")
dis(0x144ded2b0, 0x120, "CalcVictoryCoinReward")
dis(0x144daa4d0, 0x70, "GetExcessAlcohol")
dis(0x144daa370, 0x50, "DrinkApplication")
