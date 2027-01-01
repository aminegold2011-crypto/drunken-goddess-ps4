import pefile, capstone, struct, sys, json
exe = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
pe = pefile.PE(exe, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
def off(va):
    return pe.get_offset_from_rva(va - base)
def read_str(va, maxlen=200):
    try:
        o = off(va)
        b = pe.__data__[o:o+maxlen]
        if len(b) >= 2 and b[1:2] == b'\x00':
            s = b.decode('utf-16le', errors='replace').split('\x00')[0]
            if len(s) >= 2: return repr(s) + ' (utf16)'
        s = b.decode('ascii', errors='replace').split('\x00')[0]
        return repr(s)
    except Exception as e:
        return None
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True
for target, label in [(0x144e488c0, 'GetLocalizedLogoMovie?')]:
    print('===', label, hex(target))
    o = off(target)
    code = pe.__data__[o:o+0x260]
    for ins in md.disasm(code, target):
        s = f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}"
        # annotate rip-relative
        for op in ins.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                tgt = ins.address + ins.size + op.mem.disp
                ann = read_str(tgt)
                if ann: s += f"   ; -> {tgt:#x} {ann}"
            elif op.type == capstone.x86.X86_OP_IMM and ins.mnemonic == 'call':
                s += f"   ; call {op.imm:#x}"
        print(s)
        if ins.address >= target + 0x200: break
