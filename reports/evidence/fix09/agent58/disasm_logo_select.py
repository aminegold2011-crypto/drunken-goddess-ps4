#!/usr/bin/env python3
"""Independent a58 check of original exe BCS_BootNoticeWidget::GetLocalizedLogoMovie.

Disassembles the function at RVA/VA 0x144e488c0 in the original shipping exe
with capstone and prints RIP-relative string references (UTF-16LE and ASCII)
so the language->logo selection rule can be read directly from the binary.
"""
import struct
import sys
from pathlib import Path

import capstone

EXE = Path(sys.argv[1] if len(sys.argv) > 1 else
           r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
FUNC_VA = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x144E488C0
LENGTH = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x400
IMAGE_BASE = 0x140000000

data = EXE.read_bytes()
pe = struct.unpack_from("<I", data, 0x3C)[0]
nsec = struct.unpack_from("<H", data, pe + 6)[0]
opt_size = struct.unpack_from("<H", data, pe + 20)[0]
opt = pe + 24
sec_off = opt + opt_size
sections = []
for i in range(nsec):
    off = sec_off + i * 40
    name = data[off:off + 8].rstrip(b"\0").decode("latin1")
    vsize, va, rsize, rptr = struct.unpack_from("<IIII", data, off + 8)
    sections.append((name, va, vsize, rptr, rsize))

def va_to_off(va):
    rva = va - IMAGE_BASE
    for name, sec_va, vsize, rptr, rsize in sections:
        if sec_va <= rva < sec_va + max(vsize, rsize):
            return rptr + (rva - sec_va)
    return None

def read_cstr(va, maxlen=120):
    off = va_to_off(va)
    if off is None:
        return None
    raw = data[off:off + maxlen]
    if not raw or raw[0] == 0:
        return None
    end = raw.find(b"\0")
    if end < 0:
        return None
    try:
        s = raw[:end].decode("utf-8")
    except UnicodeDecodeError:
        return None
    if all(32 <= ord(c) < 127 for c in s):
        return s
    return None

def read_wstr(va, maxchars=120):
    off = va_to_off(va)
    if off is None:
        return None
    raw = data[off:off + maxchars * 2]
    chars = []
    for i in range(0, len(raw) - 1, 2):
        v = raw[i] | (raw[i + 1] << 8)
        if v == 0:
            break
        if v < 32 or v > 0x2FFF:
            return None
        chars.append(chr(v))
    if len(chars) < 1:
        return None
    return "".join(chars)

foff = va_to_off(FUNC_VA)
if foff is None:
    raise SystemExit("function VA not mapped")
code = data[foff:foff + LENGTH]
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True
print(f"exe={EXE} bytes={len(data)} func_va=0x{FUNC_VA:X} file_off=0x{foff:X}")
print(f"image_base=0x{IMAGE_BASE:X}")
refs = []
for insn in md.disasm(code, FUNC_VA):
    note = ""
    for op in insn.operands:
        if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
            target = insn.address + insn.size + op.mem.disp
            ws = read_wstr(target)
            cs = read_cstr(target)
            if ws:
                note += f"  ; wstr@0x{target:X}={ws!r}"
                refs.append((insn.address, target, "wstr", ws))
            elif cs:
                note += f"  ; str@0x{target:X}={cs!r}"
                refs.append((insn.address, target, "str", cs))
            else:
                note += f"  ; rip+0x{target:X}"
        elif op.type == capstone.x86.X86_OP_IMM and insn.mnemonic == "call":
            target = op.imm
            fo = va_to_off(target)
            if fo is not None:
                note += f"  ; call 0x{target:X}"
        elif op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
            pass
    print(f"0x{insn.address:X}: {insn.mnemonic:8s} {insn.op_str}{note}")
print("\n=== string refs ===")
for a, t, kind, s in refs:
    print(f"0x{a:X} -> 0x{t:X} {kind} {s!r}")
