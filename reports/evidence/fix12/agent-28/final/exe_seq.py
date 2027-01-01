import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from exe_check import PE, EXE
import capstone
pe = PE(EXE)
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)

def seq(va, n):
    out=[]
    for i,ins in enumerate(md.disasm(pe.read(va, n*16+64), va)):
        out.append(f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}".rstrip())
        if i+1>=n: break
    return out

print("=== IsFamOverkill 0x144df26b0 (48 insns)")
for l in seq(0x144df26b0, 48): print("  "+l)
print("\n=== ResetProgressForNewGame 0x144e106f0 key lines (first 260 insns)")
lines = seq(0x144e106f0, 260)
for l in lines:
    if any(k in l for k in ("+ 0x418]", "+ 0x419]", "+ 0x1b0]", "+ 0x3f0]", "ret", "0x144e1152d", "0x144e10ca9", "0x144e0e970", "0x144e11540", "+ 0x1b4]", "+ 0x1b5]", "+ 0x1b8]")):
        print("  "+l)
print("\n=== Challenge tail 0x144e0e970 key lines (first 160 insns)")
for l in seq(0x144e0e970, 160):
    if any(k in l for k in ("+ 0x1b8]", "+ 0x419]", "ret", "0x144e106f0")):
        print("  "+l)
