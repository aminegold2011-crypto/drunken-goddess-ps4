import struct, re, sys, json
from pathlib import Path
from capstone import *
EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
DATA = EXE.read_bytes()
pe_off = struct.unpack_from("<I", DATA, 0x3c)[0]
nsec = struct.unpack_from("<H", DATA, pe_off+6)[0]
optsz = struct.unpack_from("<H", DATA, pe_off+20)[0]
opt = pe_off+24
IB = struct.unpack_from("<Q", DATA, opt+24)[0]
secs=[]
for i in range(nsec):
    o=opt+optsz+i*40
    name=DATA[o:o+8].rstrip(b"\0").decode('latin1')
    vsz,va,rsz,rptr=struct.unpack_from("<IIII", DATA, o+8)
    secs.append((name,va,vsz,rptr,rsz))
def v2o(va):
    r=va-IB
    for name,va0,vsz,rptr,rsz in secs:
        if va0<=r<va0+max(vsz,rsz):
            d=r-va0
            if d>=rsz: raise ValueError(hex(va))
            return rptr+d
    raise ValueError(hex(va))
def rd(va,n):
    o=v2o(va); return DATA[o:o+n]
def dis(va,n=1400, stop_pad=True):
    off=v2o(va)
    md=Cs(CS_ARCH_X86, CS_MODE_64); md.detail=True
    out=[]; last=None; padding=0
    for ins in md.disasm(DATA[off:off+n], va):
        if stop_pad and ins.mnemonic=='int3':
            padding+=1
            if padding>=2: break
            continue
        elif ins.mnemonic=='cc': padding+=1; continue
        padding=0
        out.append(ins)
    return out
if __name__=='__main__':
    vas=[int(x,16) for x in sys.argv[1:]]
    for va in vas:
        ins=dis(va)
        calls=[]
        print(f"=== {va:#x} ({len(ins)} insns, end {ins[-1].address if ins else 0:#x})")
        for i in ins:
            if i.mnemonic=='call' or (i.mnemonic=='jmp' and i.op_str.startswith('0x')):
                calls.append(f"{i.address:#x}: {i.mnemonic} {i.op_str}")
        print("  calls/jmps:", "; ".join(calls[:30]))
        if '-v' in sys.argv or True:
            pass
