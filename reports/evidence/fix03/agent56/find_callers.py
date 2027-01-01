import struct
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
data = open(EXE, "rb").read()
pe = pefile.PE(data=data, fast_load=True)
IB = pe.OPTIONAL_HEADER.ImageBase
md = Cs(CS_ARCH_X86, CS_MODE_64)
targets = {0x144D1B310: "AddCoin", 0x144D28010: "SetCoin", 0x144E12810: "helper_wrapper"}
found = {t: [] for t in targets}
for s in pe.sections:
    if not (s.Characteristics & 0x20000000):
        continue
    base = IB + s.VirtualAddress
    blob = data[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData]
    for i in range(len(blob) - 5):
        if blob[i] == 0xE8:
            rel = struct.unpack_from("<i", blob, i + 1)[0]
            tgt = base + i + 5 + rel
            if tgt in targets:
                found[tgt].append(base + i)
for t, sites in found.items():
    print(f"=== xrefs to {targets[t]} {t:#x}: {len(sites)}")
    for va in sites[:20]:
        off = pe.get_offset_from_rva(va - IB)
        print(f"  call site {va:#x}")
        for ins in md.disasm(data[off:off + 40], va):
            print(f"    {ins.address:#x}: {ins.mnemonic} {ins.op_str}")
            if ins.address >= va + 32:
                break
