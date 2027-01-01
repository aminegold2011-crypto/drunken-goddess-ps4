import struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
d = open(EXE, "rb").read()
# .text: vaddr 0x1000, rptr 0x600, rsize 0x68efc00
TEXT_VA=0x1000; TEXT_OFF=0x600
def voff(rva): return rva - TEXT_VA + TEXT_OFF
md = Cs(CS_ARCH_X86, CS_MODE_64)
def dis(rva, n=14, before=0):
    off = voff(rva) - before
    code = d[off:off+ n*15 + before]
    out=[]
    for ins in md.disasm(code, rva-before):
        out.append(f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}")
        if len(out)>=n: break
    return out
for label, rva in [("NOSPLASH",0x15cdd3d),("NoEOS-1",0x446c698),("space-NoEOS",0x446c6a8),("NoEOS-2",0x59574ca),("SaveGames/",0x2c7ce66),("%sSaveGames/%s.sav",0x2c7cfca),("DrunkenGoddessReflux",0x61b10cc),("%s.sav",0x61b1156),("GameDefaultMap",0x1fda82e),("ServerDefaultMap",0x1fda89c),("MySaveModule",0x113ae34)]:
    print("====", label, hex(rva))
    # find aligned start: try before offsets 0..15 to get an instruction ending exactly at rva with valid length chain
    best=None
    for b in range(1,16):
        start=rva-b
        insns=list(md.disasm(d[voff(start):voff(rva)+40], start))
        if insns and any(i.address==rva for i in insns):
            # check contiguous coverage of start..rva
            cov=start; ok=True
            for i in insns:
                if i.address==rva: break
                if i.address!=cov: ok=False; break
                cov+=i.size
            if ok and cov==rva:
                best=insns; break
    if best:
        for i in best[:12]:
            print(f"  {i.address:#x}: {i.mnemonic} {i.op_str}")
    else:
        for i in md.disasm(d[voff(rva):voff(rva)+40], rva):
            print(f"  {i.address:#x}: {i.mnemonic} {i.op_str}")
            if i.address>rva+20: break
