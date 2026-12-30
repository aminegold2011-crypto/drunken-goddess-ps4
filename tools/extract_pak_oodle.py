#!/usr/bin/env python3
"""Extract the six bundled game config .ini files from the original main pak.

The Shipping executable statically links Oodle (OodleLZ_Decompress at RVA
0x61cbda0, imagebase 0x140000000). This Windows-only helper maps the exe at its
preferred base with ctypes, resolves its imports, decompresses the pak entries
and writes the ini files to a TEMP directory by default (never commit them).

Requires: Windows x64 Python, pefile, original game cache at C:\\dgps4-cache\\original.

Usage:
  python tools/extract_pak_oodle.py
  python tools/extract_pak_oodle.py --out C:/temp/dgr_configs
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import os
import struct
import sys
import tempfile
from pathlib import Path

ENTRY_TABLE_BASE = 592148378 + 110  # primary index offset + 110

CONFIGS = [
    ("DefaultEngine.ini", 0x106A4),
    ("DefaultGame.ini", 0x106B4),
    ("DefaultGameplayTags.ini", 0x106C4),
    ("DefaultInput.ini", 0x106D4),
    ("DefaultScalability.ini", 0x106E4),
    ("DefaultUINavSettings.ini", 0x106F4),
]


def load_oodle(exe_path: Path):
    import pefile  # noqa: PLC0415

    raw = exe_path.read_bytes()
    pe = pefile.PE(data=raw, fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    imagebase = pe.OPTIONAL_HEADER.ImageBase
    size = pe.OPTIONAL_HEADER.SizeOfImage
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.VirtualAlloc.restype = ctypes.c_void_p
    k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
    k.LoadLibraryW.restype = ctypes.c_void_p
    k.LoadLibraryW.argtypes = [ctypes.c_wchar_p]
    gp_addr = ctypes.cast(k.GetProcAddress, ctypes.c_void_p).value
    gp_name = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p)(gp_addr)
    gp_ord = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(gp_addr)
    base = k.VirtualAlloc(imagebase, size, 0x3000, 0x40)
    if not base:
        raise OSError("VirtualAlloc failed")
    ctypes.memmove(base, raw[: pe.OPTIONAL_HEADER.SizeOfHeaders], pe.OPTIONAL_HEADER.SizeOfHeaders)
    for sec in pe.sections:
        rd = raw[sec.PointerToRawData : sec.PointerToRawData + sec.SizeOfRawData]
        if rd:
            ctypes.memmove(base + sec.VirtualAddress, rd, len(rd))
    mods = {}
    for imp in pe.DIRECTORY_ENTRY_IMPORT:
        dll = imp.dll.decode()
        if dll not in mods:
            mods[dll] = k.LoadLibraryW(dll)
        h = mods[dll]
        for i in imp.imports:
            addr = gp_name(h, i.name) if i.name else gp_ord(h, ctypes.c_void_p(i.ordinal))
            ctypes.c_uint64.from_address(base + i.address - imagebase).value = addr

    # OodleLZ_Decompress dec64 prototype: 14 arguments; arg13 (threadPhase) = 3.
    proto = ctypes.CFUNCTYPE(
        ctypes.c_int64,
        ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int64,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int64,
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64, ctypes.c_int,
    )
    oodle = proto(base + 0x61CBDA0)

    def decompress(comp: bytes, usize: int) -> bytes:
        out = ctypes.create_string_buffer(usize)
        compbuf = ctypes.create_string_buffer(comp, len(comp))
        r = oodle(
            ctypes.cast(compbuf, ctypes.c_void_p), len(comp),
            ctypes.cast(out, ctypes.c_void_p), usize,
            0, 0, 0, None, 0, None, None, None, 0, 3,
        )
        if r != usize:
            raise RuntimeError(f"OodleLZ_Decompress failed: r={r} want={usize}")
        return out.raw[:usize]

    return decompress


def extract_entry(pak: bytes, decompress, loc: int) -> bytes:
    flags, off, entry_uncomp, _extra = struct.unpack_from("<4I", pak, ENTRY_TABLE_BASE + loc)
    csize, usize, method = struct.unpack_from("<QQI", pak, off + 8)
    if usize != entry_uncomp:
        raise RuntimeError(f"entry uncompressed size mismatch at 0x{off:x}: {entry_uncomp} vs {usize}")
    if method == 0:
        # Stored payload: 53-byte header then raw bytes (verified on DefaultUINavSettings.ini).
        data = pak[off + 53 : off + 53 + usize]
        if len(data) != usize:
            raise RuntimeError(f"short stored payload at 0x{off:x}")
        return data
    if method != 1:
        raise RuntimeError(f"unexpected compression method {method} at 0x{off:x}")
    nblocks = struct.unpack_from("<i", pak, off + 48)[0]
    blocks = [struct.unpack_from("<QQ", pak, off + 52 + 16 * i) for i in range(nblocks)]
    # The block table gives byte ranges relative to the entry start. Each block decompresses
    # independently; for these small ini files there is a single block and target==usize.
    out = b""
    for start, end in blocks:
        want = usize - len(out)
        out += decompress(pak[off + start : off + end], want)
    if len(out) != usize:
        raise RuntimeError(f"decompressed length {len(out)} != {usize}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--original", default=r"C:\dgps4-cache\original")
    ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "dgr_b15_configs"))
    args = ap.parse_args()
    original = Path(args.original)
    exe = original / r"PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    pak_path = original / r"PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    if os.name != "nt":
        print("This helper maps a Windows x64 executable and must run on Windows.", file=sys.stderr)
        return 2
    if not exe.is_file() or not pak_path.is_file():
        print(f"Missing original files: {exe} / {pak_path}", file=sys.stderr)
        return 2
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    decompress = load_oodle(exe)
    pak = pak_path.read_bytes()
    for name, loc in CONFIGS:
        try:
            data = extract_entry(pak, decompress, loc)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL {name}: {exc}")
            continue
        (out_dir / name).write_bytes(data)
        print(f"{name}: {len(data)} bytes sha256={hashlib.sha256(data).hexdigest()} entry=0x{loc:x} out={out_dir / name}")
    print("Extracted configs are original game data: do not commit them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
