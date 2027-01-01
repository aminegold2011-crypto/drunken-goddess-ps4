import pefile, capstone, struct
EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
pe = pefile.PE(EXE, fast_load=False)
print("ImageBase", hex(pe.OPTIONAL_HEADER.ImageBase), "SizeOfImage", hex(pe.OPTIONAL_HEADER.SizeOfImage))
# find import entries for _finite
for entry in pe.DIRECTORY_ENTRY_IMPORT:
    dll = entry.dll.decode()
    for imp in entry.imports:
        if imp.name and b"finite" in imp.name:
            print("IMPORT", dll, imp.name.decode(), "iat_va", hex(imp.address))
# find which section contains 0x1468f2910
va = 0x1468f2910
rva = va - pe.OPTIONAL_HEADER.ImageBase
for s in pe.sections:
    if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
        print("IAT slot section", s.Name.rstrip(b"\x00"), "rva", hex(rva), "raw", hex(s.PointerToRawData + rva - s.VirtualAddress))
raw = pe.get_data(rva, 8)
print("IAT raw qword at slot:", raw.hex(), hex(struct.unpack("<Q", raw)[0]))
# disassemble around call site
data = pe.get_data(0x144E07F00 - pe.OPTIONAL_HEADER.ImageBase, 0xC0)
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
for insn in md.disasm(data, 0x144E07F00):
    print(f"{insn.address:#x}: {insn.bytes.hex():<20} {insn.mnemonic} {insn.op_str}")
