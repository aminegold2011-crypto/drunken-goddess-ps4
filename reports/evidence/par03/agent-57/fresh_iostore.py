#!/usr/bin/env python3
"""Independent IoStore v8 reader + exe-resident Oodle loader for P03-E (agent-57).

No repo tools are imported.  The .utoc tables are parsed from the on-disk
format (header 0x90; chunk ids 16B; offset/length 10B BE 5+5; perfect-hash
seeds; overflow list; 12B block entries; method names; opaque dir index;
24B entry metadata) and the exe is mapped with ctypes at its preferred base to
call OodleLZ_Decompress at RVA 0x61cbdA0.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import struct
import sys
from pathlib import Path

ORIG = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK")
PAKS = ORIG / "Content" / "Paks"
EXE = ORIG / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
UTOC = PAKS / "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"
UCAS = PAKS / "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"


class Oodle:
    """Map the shipping exe at its preferred base and expose OodleLZ_Decompress."""

    def __init__(self, exe_path: Path = EXE):
        raw = exe_path.read_bytes()
        self.raw = raw
        pe_off = struct.unpack_from("<I", raw, 0x3C)[0]
        assert raw[pe_off:pe_off + 4] == b"PE\0\0"
        nsec = struct.unpack_from("<H", raw, pe_off + 6)[0]
        optsz = struct.unpack_from("<H", raw, pe_off + 20)[0]
        opt = pe_off + 24
        assert struct.unpack_from("<H", raw, opt)[0] == 0x20B  # PE32+
        self.image_base = struct.unpack_from("<Q", raw, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", raw, opt + 56)[0]
        size_of_headers = struct.unpack_from("<I", raw, opt + 60)[0]
        sections = []
        so = opt + optsz
        for i in range(nsec):
            o = so + i * 40
            vsz, va, rsz, rptr = struct.unpack_from("<IIII", raw, o + 8)
            sections.append((va, vsz, rptr, rsz))
        # imports
        dd = opt + 112
        imp_rva, _imp_size = struct.unpack_from("<II", raw, dd + 8)
        sec_ranges = [(va, va + max(vsz, rsz), rptr, rsz) for va, vsz, rptr, rsz in sections]

        def rva_to_off(rva: int) -> int:
            for lo, hi, rptr, rsz in sec_ranges:
                if lo <= rva < hi:
                    return rptr + (rva - lo)
            raise ValueError(f"RVA {rva:#x} unbacked")

        def cstr(rva: int) -> str:
            off = rva_to_off(rva)
            end = raw.find(b"\0", off)
            return raw[off:end].decode("latin1")

        imports = []  # (iat_rva, dll, name_or_ordinal)
        off = rva_to_off(imp_rva)
        while True:
            oft, _ts, _fwd, name_rva, ft = struct.unpack_from("<IIIII", raw, off)
            if not name_rva:
                break
            dll = cstr(name_rva)
            thunk_off = rva_to_off(oft or ft)
            iat_rva = ft
            while True:
                val = struct.unpack_from("<Q", raw, thunk_off)[0]
                if val == 0:
                    break
                if val & (1 << 63):
                    imports.append((iat_rva, dll, ("#", val & 0xFFFF)))
                else:
                    imports.append((iat_rva, dll, ("name", cstr(val + 2))))
                thunk_off += 8
                iat_rva += 8
            off += 20

        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.VirtualAlloc.restype = ctypes.c_void_p
        k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
        k.LoadLibraryW.restype = ctypes.c_void_p
        k.LoadLibraryW.argtypes = [ctypes.c_wchar_p]
        k.GetProcAddress.restype = ctypes.c_void_p
        k.GetProcAddress.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        gp_addr = ctypes.cast(k.GetProcAddress, ctypes.c_void_p).value
        gp_name = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p)(gp_addr)
        gp_ord = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(gp_addr)
        base = k.VirtualAlloc(self.image_base, self.size_of_image, 0x3000, 0x40)
        if not base:
            raise OSError("VirtualAlloc failed")
        ctypes.memmove(base, raw[:size_of_headers], size_of_headers)
        for va, vsz, rptr, rsz in sections:
            if rsz:
                ctypes.memmove(base + va, raw[rptr:rptr + rsz], rsz)
        mods = {}
        for iat_rva, dll, (kind, name) in imports:
            if dll not in mods:
                mods[dll] = k.LoadLibraryW(dll)
            h = mods[dll]
            if kind == "name":
                addr = gp_name(h, name.encode("ascii"))
            else:
                addr = gp_ord(h, ctypes.c_void_p(int(name)))
            ctypes.c_uint64.from_address(base + iat_rva).value = addr
        self.base = base
        self.oodle_va = base + 0x61CBDA0
        proto = ctypes.CFUNCTYPE(
            ctypes.c_int64,
            ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int64,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int64,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int64, ctypes.c_int,
        )
        self.oodle = proto(self.oodle_va)

    def decompress(self, comp: bytes, usize: int) -> bytes:
        out = ctypes.create_string_buffer(usize)
        cbuf = ctypes.create_string_buffer(comp, len(comp))
        r = self.oodle(
            ctypes.cast(cbuf, ctypes.c_void_p), len(comp),
            ctypes.cast(out, ctypes.c_void_p), usize,
            0, 0, 0, None, 0, None, None, None, 0, 3,
        )
        if r != usize:
            raise RuntimeError(f"OodleLZ_Decompress failed r={r} want={usize}")
        return out.raw[:usize]


class Utoc:
    def __init__(self, utoc_path: Path = UTOC, ucas_path: Path = UCAS):
        d = self.data = utoc_path.read_bytes()
        self.ucas_path = ucas_path
        assert d[0:16] == bytes.fromhex("2d3d3d2d2d3d3d2d2d3d3d2d2d3d3d2d"), "bad toc magic"
        self.version = d[0x10]
        self.header_size = struct.unpack_from("<I", d, 0x14)[0]
        self.n = struct.unpack_from("<I", d, 0x18)[0]
        self.block_count = struct.unpack_from("<I", d, 0x1C)[0]
        self.block_entry_size = struct.unpack_from("<I", d, 0x20)[0]
        self.method_count = struct.unpack_from("<I", d, 0x24)[0]
        self.method_name_len = struct.unpack_from("<I", d, 0x28)[0]
        self.block_size = struct.unpack_from("<I", d, 0x2C)[0]
        self.dir_index_size = struct.unpack_from("<I", d, 0x30)[0]
        self.partition_count = struct.unpack_from("<I", d, 0x34)[0]
        self.container_id = struct.unpack_from("<Q", d, 0x38)[0]
        self.enc_method = d[0x51]
        self.seeds_count = struct.unpack_from("<I", d, 0x54)[0]
        self.partition_size = struct.unpack_from("<Q", d, 0x58)[0]
        self.without_count = struct.unpack_from("<I", d, 0x60)[0]
        assert self.version == 8 and self.header_size == 0x90 and self.block_entry_size == 12
        assert self.enc_method == 0 and self.partition_count == 1
        pos = self.header_size
        self.chunk_ids_off = pos
        pos += self.n * 12
        self.offlen_off = pos
        pos += self.n * 10
        self.seeds_off = pos
        pos += self.seeds_count * 4
        self.without_off = pos
        pos += self.without_count * 4
        self.blocks_off = pos
        pos += self.block_count * 12
        self.methods_off = pos
        pos += self.method_count * self.method_name_len
        self.dir_index_off = pos
        pos += self.dir_index_size
        self.meta_off = pos
        pos += self.n * 24
        assert pos == len(d), (pos, len(d))
        # pre-decode blocks (40-bit offset, 24-bit csize, 24-bit usize, 8-bit method)
        self.blocks = []
        bo = self.blocks_off
        for i in range(self.block_count):
            a, b = struct.unpack_from("<QI", d, bo + 12 * i)
            self.blocks.append((a & ((1 << 40) - 1), (a >> 40) & 0xFFFFFF,
                                b & 0xFFFFFF, (b >> 24) & 0xFF))
        self.method_names = ["None"]
        for i in range(self.method_count):
            raw = d[self.methods_off + i * self.method_name_len:
                    self.methods_off + (i + 1) * self.method_name_len]
            self.method_names.append(raw.rstrip(b"\0").decode("ascii", "replace"))
        self.chunk_index = {}
        for i in range(self.n):
            cid = d[self.chunk_ids_off + 12 * i:self.chunk_ids_off + 12 * i + 12].hex()
            self.chunk_index[cid] = i

    def entry(self, i: int):
        cid = self.data[self.chunk_ids_off + 12 * i:self.chunk_ids_off + 12 * i + 12].hex()
        raw = self.data[self.offlen_off + 10 * i:self.offlen_off + 10 * i + 10]
        off = int.from_bytes(raw[0:5], "big")
        ln = int.from_bytes(raw[5:10], "big")
        return cid, off, ln

    def chunk_blocks(self, off: int, ln: int):
        bs = self.block_size
        first = off // bs
        last = (off + ln - 1) // bs
        # only valid when chunk is block-aligned or first block covers offset; IoStore chunks are block aligned
        return first, last


if __name__ == "__main__":
    t = Utoc()
    print(json.dumps({
        "version": t.version, "n": t.n, "blocks": t.block_count,
        "block_size": t.block_size, "methods": t.method_names,
        "dir_index_off": t.dir_index_off, "dir_index_size": t.dir_index_size,
        "meta_off": t.meta_off, "file_size": len(t.data),
    }))
    oo = Oodle()
    print("oodle_va", hex(oo.oodle_va), "base", hex(oo.base))
    # test on chunk 0 (guide example: 3023 bytes, 1 block Oodle)
    cid, off, ln = t.entry(0)
    print("chunk0", cid, off, ln, t.chunk_blocks(off, ln))
    first, last = t.chunk_blocks(off, ln)
    ucas = UCAS.read_bytes()
    out = b""
    for bi in range(first, last + 1):
        boff, csize, usize, method = t.blocks[bi]
        raw = ucas[boff:boff + csize]
        if method == 0:
            dec = raw
        else:
            dec = oo.decompress(raw, usize)
        out += dec
    start = off - first * t.block_size
    data = out[start:start + ln]
    print("sha256", hashlib.sha256(data).hexdigest(), len(data), data[:16].hex())
