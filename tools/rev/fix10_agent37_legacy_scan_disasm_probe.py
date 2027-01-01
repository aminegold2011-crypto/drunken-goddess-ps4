#!/usr/bin/env python3
"""Independent agent-37 disassembly probe of the original legacy-save scan.

Targets the shipping exe's save scan 0x1461b0cf0 (called from path builder
0x1461b1090 at 0x1461b1246). Verifies:
  * early return when active root exists / legacy root missing
  * legacy directory string and "*.sav" wildcard
  * per-entry copy call (IPlatformFile vtable slot +0x208) resolves to a
    stream copy (no rename/delete), source files untouched
  * failure counter polarity (failed copy increments, success keeps count)
  * failure rollback calls vtable +0x1f8 on the ACTIVE root
No game files are written; read-only static analysis of the original exe.
"""
import hashlib
import json
import struct
import sys

import capstone
import pefile

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"


def main():
    data = open(EXE, "rb").read()
    pe = pefile.PE(data=data, fast_load=True)
    sha = hashlib.sha256(data).hexdigest()
    base = pe.OPTIONAL_HEADER.ImageBase
    secs = [(s.Name.rstrip(b"\0").decode(), s.VirtualAddress, s.Misc_VirtualSize, s.PointerToRawData, s.SizeOfRawData)
            for s in pe.sections]

    def va_to_off(va):
        rva = va - base
        for name, vaddr, vsize, raw, rsize in secs:
            size = max(vsize, rsize)
            if vaddr <= rva < vaddr + size:
                return raw + (rva - vaddr)
        raise ValueError(hex(va))

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False

    def dis(va, nbytes):
        off = va_to_off(va)
        return list(md.disasm(data[off:off + nbytes], va))

    def show(va, nbytes, title):
        print(f"\n=== {title} @ {va:#x} ===")
        for i in dis(va, nbytes):
            print(f"{i.address:#x}: {i.bytes.hex():<24} {i.mnemonic} {i.op_str}")

    # 1. Entry scan function
    show(0x1461b0cf0, 0x380, "legacy scan 0x1461b0cf0")

    # 2. Caller guard region in path builder
    show(0x1461b1230, 0x40, "path builder call site")

    # 3. String literals
    print("\n=== UTF-16LE literal pool ===")
    for va in (0x14705fad0,):
        off = va_to_off(va)
        raw = data[off:off + 128]
        # read UTF-16LE until double NUL
        s = raw.decode("utf-16-le", errors="replace")
        print(f"{va:#x}: {s.split(chr(0))[0]!r}")

    # 4. vtable 0x1469670c8 slots
    print("\n=== vtable 0x1469670c8 slots ===")
    vt_off = va_to_off(0x1469670c8)
    slots = {}
    for slot in (0x118, 0x128, 0x140, 0x1f8, 0x200, 0x208, 0xe8, 0x110, 0x50, 0x20, 0x30):
        fn = struct.unpack_from("<Q", data, vt_off + slot)[0]
        slots[slot] = fn
        print(f"+{slot:#05x} -> {fn:#x}")

    # 5. Slot +0x208 copy function: look for OpenRead/OpenWrite calls and loop
    copy_fn = slots[0x208]
    show(copy_fn, 0x260, f"slot +0x208 copy impl {copy_fn:#x}")

    # 6. Slot +0x1f8 delete-directory impl
    del_fn = slots[0x1f8]
    show(del_fn, 0x120, f"slot +0x1f8 delete-dir impl {del_fn:#x}")

    # 7. Calls made by copy impl (resolve which vtable slots are invoked)
    print("\n=== call targets in copy impl ===")
    for i in dis(copy_fn, 0x260):
        if i.mnemonic == "call":
            print(f"{i.address:#x}: call {i.op_str}")

    print("\n=== call targets in scan fn ===")
    for i in dis(0x1461b0cf0, 0x380):
        if i.mnemonic == "call":
            print(f"{i.address:#x}: call {i.op_str}")

    print("\nexe sha256", sha)

    # 8. Cross-checks: DGRS strings absent, vtable slot functions identity
    print("\nDGRS ascii utf16 occurrences:",
          data.count(b"DGRS"), data.count("DGRS".encode("utf-16-le")))
    print("slot+0x208 impl bytes:", data[va_to_off(copy_fn):va_to_off(copy_fn) + 16].hex())
    print("slot+0x1f8 impl bytes:", data[va_to_off(del_fn):va_to_off(del_fn) + 16].hex())


if __name__ == "__main__":
    main()
