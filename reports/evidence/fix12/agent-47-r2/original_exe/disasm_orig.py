import struct, sys, capstone, pefile
EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
data = open(EXE,"rb").read()
pe = pefile.PE(data=data, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
def off(va):
    rva = va - base
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s.PointerToRawData + (rva - s.VirtualAddress)
    raise SystemExit("unmapped "+hex(va))
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
def dis(va, n):
    print("=== disasm", hex(va), "len", n)
    code = data[off(va):off(va)+n]
    for i in md.disasm(code, va):
        print(f"{i.address:#x}: {i.bytes.hex():<24} {i.mnemonic} {i.op_str}")
dis(0x144df5ed0, 0xb0)
dis(0x144dab010, 0x90)
dis(0x144df26b0, 0xd0)
