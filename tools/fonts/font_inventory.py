#!/usr/bin/env python3
"""Extract and analyze all fonts from the original Drunken Goddess Reflux build.

Task e02 (font extraction and glyph coverage analysis).

What this script does (deterministic, re-runnable):

1. Parses the legacy Unreal pak (version 12) at
   <original-root>/PUKEY_GODDESS_SHOT_TRICK/Content/Paks/
       PUKEY_GODDESS_SHOT_TRICK-Windows.pak
   decompresses every font-related entry (.ufont, .ttf, .otf, .tps) with
   Oodle (via a user supplied oodle-data-shared.dll through ctypes), extracts
   font payloads and converts .ufont wrappers back to plain TTF/OTF files.
2. Scans <original-root> for loose TTF/OTF/TTC/WOFF/WOFF2 files and for
   embedded sfnt font candidates (validated table directory) inside
   non-container files such as executables.
3. Parses the IoStore containers (.utoc/.ucas) and scans every chunk for
   embedded sfnt candidates and for font package references (used to derive
   evidence-backed font roles from asset references).
4. Validates every font with fontTools and FreeType, computes glyph coverage
   for relevant Unicode ranges and sample strings, and writes a JSON inventory.

Observed .ufont format (covered by CUE4Parse UFontFace / FFontFaceData and
verified on all 32 .ufont files in the pak):

    int32 little-endian payload_length N
    N bytes of TTF/OTF sfnt data (the font file)
    PreprocessedFontGeometries array (int32 count; 0 = 4 zero bytes for 22
    files, 1 preprocessed geometry for 10 files)

Only the N sfnt bytes are written as the converted .ttf/.otf font.

Extracted font binaries are written ONLY to --out-dir
(default C:\\dgps4-cache\\analysis\\fonts, outside the git repository).
The committed JSON inventory contains metadata, hashes and analysis only.

Oodle decompression: this script does not bundle Oodle. Pass --oodle-dll or
set OODLE_DLL to a local copy of oodle-data-shared.dll (for example from the
public WorkingRobot/OodleUE release), or place it at
%TEMP%\\oodleue\\bin\\oodle-data-shared.dll.

Usage:
    python tools/fonts/font_inventory.py --oodle-dll C:\\path\\oodle-data-shared.dll
    python tools/fonts/font_inventory.py --help
"""

from __future__ import annotations

import argparse
import collections
import ctypes
import hashlib
import io
import json
import os
import posixpath
import re
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import fontTools
    from fontTools.ttLib import TTFont
except Exception as exc:  # pragma: no cover - dependency check
    print("ERROR: fontTools is required (pip install fonttools): %s" % exc, file=sys.stderr)
    raise SystemExit(2)

try:
    import freetype
except Exception as exc:  # pragma: no cover - dependency check
    print("ERROR: freetype-py is required (pip install freetype-py): %s" % exc, file=sys.stderr)
    raise SystemExit(2)


TASK_ID = "e02"
SCHEMA_VERSION = 1
UFONT_MAGIC = (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1")
SFNT_MAGIC_DESCRIPTIONS = {
    b"\x00\x01\x00\x00": "TrueType (glyf) sfnt 0x00010000",
    b"OTTO": "OpenType CFF (OTTO)",
    b"true": "Apple TrueType (true)",
    b"typ1": "PostScript Type 1 sfnt (typ1)",
}

# Unicode coverage ranges evaluated for every font (inclusive bounds).
COVERAGE_RANGES = [
    ("latin_basic_0020_007E", 0x0020, 0x007E),
    ("latin_1_supplement_00A0_00FF", 0x00A0, 0x00FF),
    ("hiragana_3040_309F", 0x3040, 0x309F),
    ("katakana_30A0_30FF", 0x30A0, 0x30FF),
    ("cjk_unified_ideographs_4E00_9FFF", 0x4E00, 0x9FFF),
    ("hangul_syllables_AC00_D7A3", 0xAC00, 0xD7A3),
    ("thai_0E00_0E7F", 0x0E00, 0x0E7F),
    ("arabic_0600_06FF", 0x0600, 0x06FF),
    ("tibetan_0F00_0FFF", 0x0F00, 0x0FFF),
    ("misc_symbols_2600_26FF", 0x2600, 0x26FF),
    ("dingbats_2700_27BF", 0x2700, 0x27BF),
    ("emoji_1F300_1FAFF", 0x1F300, 0x1FAFF),
    ("cjk_compat_ideographs_F900_FAFF", 0xF900, 0xFAFF),
    ("halfwidth_fullwidth_FF00_FFEF", 0xFF00, 0xFFEF),
]

# Non-ASCII sample strings are written with escapes so the script stays ASCII.
COVERAGE_SAMPLES = [
    ("latin_ascii", "Hello, World! 0123456789"),
    ("latin_extended", "Caf\u00e9 \u00dcber \u00bfQu\u00e9?"),
    ("japanese", "\u3053\u3093\u306b\u3061\u306f\u4e16\u754c"),
    ("chinese_simplified", "\u4f60\u597d\u4e16\u754c\u6e38\u620f"),
    ("chinese_traditional", "\u7e41\u9ad4\u4e2d\u6587\u904a\u6232"),
    ("korean", "\uc548\ub155\ud558\uc138\uc694"),
    ("thai", "\u0e2a\u0e27\u0e31\u0e2a\u0e14\u0e35"),
    ("arabic", "\u0645\u0631\u062d\u0628\u0627"),
    ("tibetan", "\u0f56\u0f40\u0fb2\u0f0b\u0f64\u0f72\u0f66\u0f0b\u0f56\u0f51\u0f7a\u0f0b\u0f63\u0f7a\u0f42\u0f66"),
    ("symbols", "\u2605\u2192\u2713\u25cf\u2665"),
    ("emoji", "\U0001F600\U0001F525\U0001F3AE\U0001F44D"),
]

PAK_FONT_EXTENSIONS = (".ufont", ".ttf", ".otf", ".ttc", ".woff", ".woff2", ".tps")
FONT_EXTENSIONS = (".ufont", ".ttf", ".otf", ".ttc", ".woff", ".woff2")
CONTAINER_EXTENSIONS = (".pak", ".ucas", ".utoc")
TOC_MAGIC = bytes.fromhex("2d3d3d2d2d3d3d2d2d3d3d2d2d3d3d2d")  # "-==--==--==--==-"


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk_size)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def rel_posix(path: Path, base: Path) -> str:
    return path.resolve().relative_to(base.resolve()).as_posix()


def write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def cp_name(cp: int) -> str:
    return "U+%04X" % cp


def sfnt_magic_description(data: bytes) -> str:
    if len(data) >= 4 and data[:4] in SFNT_MAGIC_DESCRIPTIONS:
        return SFNT_MAGIC_DESCRIPTIONS[data[:4]]
    return "unknown magic %s" % (data[:4].hex() if len(data) >= 4 else "")


# ---------------------------------------------------------------------------
# Oodle decompression via ctypes
# ---------------------------------------------------------------------------


class OodleDecompressor:
    """Minimal ctypes wrapper around OodleLZ_Decompress from oodle-data-shared.dll."""

    def __init__(self, dll_path: Path):
        self.path = Path(dll_path)
        if not self.path.exists():
            raise FileNotFoundError("Oodle DLL not found: %s" % self.path)
        self.dll_sha256 = sha256_file(self.path)
        self.dll = ctypes.CDLL(str(self.path))
        try:
            self.fn = self.dll.OodleLZ_Decompress
        except AttributeError as exc:
            raise RuntimeError("OodleLZ_Decompress export missing in %s" % self.path) from exc
        self.fn.restype = ctypes.c_ssize_t
        self.fn.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_int,
        ]

    def decompress(self, comp: bytes, raw_len: int) -> bytes:
        if raw_len <= 0:
            return b""
        src = ctypes.create_string_buffer(comp, len(comp))
        dst = ctypes.create_string_buffer(raw_len)
        res = self.fn(
            ctypes.cast(src, ctypes.c_void_p),
            len(comp),
            ctypes.cast(dst, ctypes.c_void_p),
            raw_len,
            1,      # fuzzSafe
            0,      # checkCRC
            0,      # verbosity
            None,   # decBufBase
            0,      # decBufSize
            None,   # fpCallback
            None,   # callbackUserData
            None,   # decoderMemory
            0,      # decoderMemorySize
            0,      # threadPhase
        )
        if res != raw_len:
            raise RuntimeError(
                "OodleLZ_Decompress failed: input=%d expected=%d result=%d"
                % (len(comp), raw_len, res)
            )
        return dst.raw[:res]


def resolve_oodle_dll(cli_value: str | None) -> Path:
    candidates = []
    if cli_value:
        candidates.append(Path(cli_value))
    env_value = os.environ.get("OODLE_DLL")
    if env_value:
        candidates.append(Path(env_value))
    temp = os.environ.get("TEMP") or os.environ.get("TMP")
    if temp:
        candidates.append(Path(temp) / "oodleue" / "bin" / "oodle-data-shared.dll")
    candidates.append(Path("oodle-data-shared.dll"))
    for cand in candidates:
        if cand.exists():
            return cand
    searched = "; ".join(str(c) for c in candidates)
    raise SystemExit(
        "ERROR: oodle-data-shared.dll not found. The pak fonts are Oodle-compressed.\n"
        "Download the public OodleUE release (e.g. "
        "https://github.com/WorkingRobot/OodleUE/releases/download/2026-06-04-1357/msvc-x64-release.zip ),\n"
        "extract it locally and pass --oodle-dll <path> or set OODLE_DLL.\n"
        "Searched: %s" % searched
    )


# ---------------------------------------------------------------------------
# Unreal legacy pak (version 12, FNameBasedCompressionMethod, Oodle)
# ---------------------------------------------------------------------------


def _read_fstring_at(buf: bytes, pos: int) -> tuple[str, int]:
    n = struct.unpack_from("<i", buf, pos)[0]
    pos += 4
    if n == 0:
        return "", pos
    if n > 0:
        raw = buf[pos:pos + n]
        pos += n
        return raw.rstrip(b"\x00").decode("utf-8", "replace"), pos
    size = -2 * n
    raw = buf[pos:pos + size]
    pos += size
    return raw.decode("utf-16-le", "replace").rstrip("\x00"), pos


class PakFile:
    """Reader for the legacy pak in this build (footer magic 0x5A6F12E1, version 12)."""

    FOOTER_SIZE = 221
    FOOTER_MAGIC = 0x5A6F12E1

    def __init__(self, path: Path):
        self.path = Path(path)
        self.file_size = self.path.stat().st_size
        with open(self.path, "rb") as fh:
            fh.seek(-self.FOOTER_SIZE, 2)
            footer = fh.read(self.FOOTER_SIZE)
        self.footer = footer
        self.encryption_key_guid = footer[0:16]
        self.encrypted_index = footer[16]
        magic, version, index_offset, index_size = struct.unpack_from("<IIqq", footer, 17)
        if magic != self.FOOTER_MAGIC:
            raise ValueError("Unexpected pak footer magic 0x%08x in %s" % (magic, self.path))
        if version != 12:
            raise ValueError("Unexpected pak version %d (expected 12)" % version)
        self.version = version
        self.index_offset = index_offset
        self.index_size = index_size
        self.index_hash = footer[41:61].hex()
        self.compression_method_names = []
        for i in range(5):
            raw = footer[61 + i * 32:61 + (i + 1) * 32]
            name = raw.split(b"\x00", 1)[0].decode("ascii", "replace")
            self.compression_method_names.append(name)
        self.methods = ["None"] + [n for n in self.compression_method_names if n]
        with open(self.path, "rb") as fh:
            fh.seek(index_offset)
            self.index_bytes = fh.read(index_size)
        self.index_sha1 = hashlib.sha1(self.index_bytes).hexdigest()
        self.index_hash_matches = self.index_sha1 == self.index_hash
        self.secondary_index_hash_matches = self._parse_index()

    def _parse_index(self) -> bool:
        idx = self.index_bytes
        pos = 0
        self.mount_point, pos = _read_fstring_at(idx, pos)
        self.file_count = struct.unpack_from("<i", idx, pos)[0]
        pos += 4
        self.path_hash_seed = struct.unpack_from("<q", idx, pos)[0]
        pos += 8

        has_path_hash_index = struct.unpack_from("<I", idx, pos)[0]
        pos += 4
        self.path_hash_index_offset, self.path_hash_index_size = struct.unpack_from("<qq", idx, pos)
        pos += 16
        self.path_hash_index_hash = idx[pos:pos + 20].hex()
        pos += 20
        has_dir_index = struct.unpack_from("<I", idx, pos)[0]
        pos += 4
        self.dir_index_offset, self.dir_index_size = struct.unpack_from("<qq", idx, pos)
        pos += 16
        self.dir_index_hash = idx[pos:pos + 20].hex()
        pos += 20
        encoded_size = struct.unpack_from("<i", idx, pos)[0]
        pos += 4
        self.encoded_entries = idx[pos:pos + encoded_size]
        pos += encoded_size
        self.files_num = struct.unpack_from("<i", idx, pos)[0] if pos + 4 <= len(idx) else 0
        self.has_path_hash_index = bool(has_path_hash_index)
        self.has_dir_index = bool(has_dir_index)
        with open(self.path, "rb") as fh:
            fh.seek(self.dir_index_offset)
            di_bytes = fh.read(self.dir_index_size)
        self.dir_index_sha1 = hashlib.sha1(di_bytes).hexdigest()
        self.dir_index_hash_matches = self.dir_index_sha1 == self.dir_index_hash
        return True

    def read_directory_index(self) -> list[dict]:
        """Return list of {dir, name, path, encoded_offset} for every indexed file."""
        with open(self.path, "rb") as fh:
            fh.seek(self.dir_index_offset)
            di = fh.read(self.dir_index_size)
        pos = 0
        num_dirs = struct.unpack_from("<i", di, pos)[0]
        pos += 4
        entries = []
        for _ in range(num_dirs):
            dir_name, pos = _read_fstring_at(di, pos)
            num_files = struct.unpack_from("<i", di, pos)[0]
            pos += 4
            dir_clean = dir_name.rstrip("/")
            for _ in range(num_files):
                file_name, pos = _read_fstring_at(di, pos)
                loc = struct.unpack_from("<i", di, pos)[0]
                pos += 4
                rel_path = (dir_clean + "/" + file_name) if dir_clean else file_name
                entries.append({
                    "dir": dir_clean,
                    "name": file_name,
                    "path": rel_path,
                    "encoded_offset": loc,
                })
        return entries

    def decode_entry(self, encoded_offset: int) -> dict:
        """Decode an FPakEntry from the encoded primary index."""
        buf = self.encoded_entries
        bf = struct.unpack_from("<I", buf, encoded_offset)[0]
        pos = encoded_offset + 4
        if (bf & 0x3F) == 0x3F:
            compressed_size = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
        else:
            compressed_size = (bf & 0x3F) << 11
        method_index = (bf >> 23) & 0x3F
        offset_32 = bool(bf & (1 << 31))
        usize_32 = bool(bf & (1 << 30))
        csize_32 = bool(bf & (1 << 29))
        encrypted = bool(bf & (1 << 22))
        if offset_32:
            offset = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
        else:
            offset = struct.unpack_from("<Q", buf, pos)[0]
            pos += 8
        if usize_32:
            uncompressed_size = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
        else:
            uncompressed_size = struct.unpack_from("<Q", buf, pos)[0]
            pos += 8
        if method_index != 0:
            if csize_32:
                compressed_size = struct.unpack_from("<I", buf, pos)[0]
                pos += 4
            else:
                compressed_size = struct.unpack_from("<Q", buf, pos)[0]
                pos += 8
        else:
            compressed_size = uncompressed_size
        block_count = (bf >> 6) & 0xFFFF
        block_lengths = []
        if method_index != 0:
            if block_count == 1:
                block_lengths = [compressed_size]
            elif block_count > 1:
                for _ in range(block_count):
                    block_lengths.append(struct.unpack_from("<I", buf, pos)[0])
                    pos += 4
        return {
            "bitfield": bf,
            "offset": offset,
            "compressed_size": compressed_size,
            "uncompressed_size": uncompressed_size,
            "compression_method_index": method_index,
            "compression": self.methods[method_index] if method_index < len(self.methods) else "Unknown(%d)" % method_index,
            "encrypted": encrypted,
            "block_count": block_count,
            "block_lengths": block_lengths,
            "encoded_entry_size": pos - encoded_offset,
        }

    def read_entry(self, entry: dict, oodle: OodleDecompressor) -> tuple[bytes, dict]:
        """Read a stored file header + payload from the pak and return (payload, info)."""
        offset = entry["offset"]
        usize = entry["uncompressed_size"]
        csize = entry["compressed_size"]
        midx = entry["compression_method_index"]
        blocks = entry["block_count"]
        blens = entry["block_lengths"]
        if midx != 0:
            struct_size = 57 + 16 * blocks
            if len(blens) != blocks or sum(blens) != csize:
                raise ValueError("block length mismatch at offset %d" % offset)
        else:
            struct_size = 53
        with open(self.path, "rb") as fh:
            fh.seek(offset)
            header = fh.read(struct_size)
            if len(header) != struct_size:
                raise ValueError("short pak header at offset %d" % offset)
            hdr_offset, hdr_csize, hdr_usize = struct.unpack_from("<qqq", header, 0)
            hdr_midx = struct.unpack_from("<i", header, 24)[0]
            hdr_hash = header[28:48].hex()
            hdr_info = {
                "header_offset_field": hdr_offset,
                "compressed_size": hdr_csize,
                "uncompressed_size": hdr_usize,
                "compression_method_index": hdr_midx,
                "sha1": hdr_hash,
            }
            if (hdr_csize, hdr_usize, hdr_midx) != (csize, usize, midx):
                raise ValueError(
                    "on-disk pak header mismatch at offset %d: header=%s index=(%d,%d,%d)"
                    % (offset, (hdr_csize, hdr_usize, hdr_midx), csize, usize, midx)
                )
            if midx != 0:
                n_blocks = struct.unpack_from("<i", header, 48)[0]
                if n_blocks != blocks:
                    raise ValueError("on-disk block count %d != index block count %d" % (n_blocks, blocks))
                pairs = []
                for k in range(n_blocks):
                    start, end = struct.unpack_from("<qq", header, 52 + 16 * k)
                    pairs.append((start, end))
                flags = header[52 + 16 * n_blocks]
                block_size = struct.unpack_from("<I", header, 53 + 16 * n_blocks)[0]
                expected_start = struct_size
                for k, (start, end) in enumerate(pairs):
                    if start != expected_start or (end - start) != blens[k]:
                        raise ValueError("compressed block table mismatch at block %d offset %d" % (k, offset))
                    expected_start = end
                if expected_start != struct_size + csize:
                    raise ValueError("compressed block table end mismatch at offset %d" % offset)
                if flags != 0:
                    raise ValueError("unexpected pak entry flags %d at offset %d (encrypted/deleted)" % (flags, offset))
                hdr_info.update({
                    "compression_blocks": [[s, e] for s, e in pairs],
                    "flags": flags,
                    "compression_block_size": block_size,
                    "struct_size": struct_size,
                })
                data_offset = offset + struct_size
                fh.seek(data_offset)
                comp_data = fh.read(csize)
                if len(comp_data) != csize:
                    raise ValueError("short compressed payload at offset %d" % offset)
                stored_data_sha1 = hashlib.sha1(comp_data).hexdigest()
                method = self.methods[midx] if midx < len(self.methods) else "Unknown"
                out = bytearray()
                in_pos = 0
                for k, blen in enumerate(blens):
                    out_len = min(block_size, usize - len(out))
                    chunk = comp_data[in_pos:in_pos + blen]
                    in_pos += blen
                    if method == "Oodle":
                        raw = oodle.decompress(chunk, out_len)
                    elif method == "None":
                        raw = chunk
                    else:
                        raise ValueError("unsupported pak compression method %r" % method)
                    if len(raw) != out_len:
                        raise ValueError("block %d decompressed to %d bytes, expected %d" % (k, len(raw), out_len))
                    out.extend(raw)
                if len(out) != usize:
                    raise ValueError("payload size %d != uncompressed size %d" % (len(out), usize))
                payload = bytes(out)
            else:
                flags = header[48]
                block_size = struct.unpack_from("<I", header, 49)[0]
                if flags != 0:
                    raise ValueError("unexpected pak entry flags %d at offset %d" % (flags, offset))
                hdr_info.update({"flags": flags, "compression_block_size": block_size, "struct_size": struct_size})
                data_offset = offset + struct_size
                fh.seek(data_offset)
                payload = fh.read(usize)
                if len(payload) != usize:
                    raise ValueError("short raw payload at offset %d" % offset)
                stored_data_sha1 = hashlib.sha1(payload).hexdigest()
        hdr_info["data_offset"] = data_offset
        hdr_info["payload_sha1"] = hashlib.sha1(payload).hexdigest()
        hdr_info["stored_data_sha1"] = stored_data_sha1
        hdr_info["header_sha1_matches_stored_data"] = hdr_info["sha1"] == stored_data_sha1
        hdr_info["header_sha1_matches_uncompressed_payload"] = hdr_info["sha1"] == hdr_info["payload_sha1"]
        return payload, hdr_info


# ---------------------------------------------------------------------------
# Unreal IoStore (.utoc/.ucas)
# ---------------------------------------------------------------------------


class IoStore:
    """Minimal IoStore TOC v8 reader (unencrypted, Oodle compressed blocks)."""

    def __init__(self, utoc_path: Path):
        self.utoc_path = Path(utoc_path)
        self.ucas_path = self.utoc_path.with_suffix(".ucas")
        self.toc = self.utoc_path.read_bytes()
        self.ucas_size = self.ucas_path.stat().st_size if self.ucas_path.exists() else 0
        b = self.toc
        if len(b) < 144 or b[:16] != TOC_MAGIC:
            raise ValueError("Not an IoStore TOC: %s" % self.utoc_path)
        self.version = b[16]
        fields = struct.unpack_from("<9I", b, 20)
        (self.toc_header_size, self.entry_count, self.block_count, self.block_entry_size,
         self.method_count, self.method_name_len, self.block_size, self.dir_index_size,
         self.partition_count) = fields
        self.flags = b[80]
        self.encryption_method = b[81]
        self.seeds_count = struct.unpack_from("<I", b, 84)[0]
        self.without_hash_count = struct.unpack_from("<I", b, 96)[0]
        pos = self.toc_header_size
        self.chunk_ids = []
        for _ in range(self.entry_count):
            cid, pad, pad2, ctype = struct.unpack_from("<QHBB", b, pos)
            self.chunk_ids.append({"id": cid, "pad0": pad, "pad1": pad2, "chunk_type": ctype, "raw_hex": b[pos:pos + 12].hex()})
            pos += 12
        self.offset_lengths = []
        for _ in range(self.entry_count):
            raw = b[pos:pos + 10]
            pos += 10
            off = int.from_bytes(raw[:5], "big")
            length = int.from_bytes(raw[5:], "big")
            self.offset_lengths.append((off, length))
        pos += self.seeds_count * 4
        pos += self.without_hash_count * 4
        self.blocks = []
        for _ in range(self.block_count):
            oc, ucm = struct.unpack_from("<QI", b, pos)
            pos += 12
            self.blocks.append({
                "offset": oc & ((1 << 40) - 1),
                "compressed_size": (oc >> 40) & 0xFFFFFF,
                "uncompressed_size": ucm & 0xFFFFFF,
                "method_index": (ucm >> 24) & 0xFF,
            })
        self.methods = ["None"]
        for _ in range(self.method_count):
            raw = b[pos:pos + self.method_name_len]
            pos += self.method_name_len
            self.methods.append(raw.split(b"\x00", 1)[0].decode("ascii", "replace"))
        self.dir_index_offset = pos
        self.dir_bytes = b[pos:pos + self.dir_index_size]
        pos += self.dir_index_size
        self.meta_offset = pos
        self.files: list[dict] = []
        self._parse_directory_index()

    def _parse_directory_index(self) -> None:
        if not self.dir_bytes:
            return
        d = self.dir_bytes
        mount, pos = _read_fstring_at(d, 0)
        num_dirs = struct.unpack_from("<i", d, pos)[0]
        pos += 4
        dirs = [struct.unpack_from("<4I", d, pos + i * 16) for i in range(num_dirs)]
        pos += num_dirs * 16
        num_files = struct.unpack_from("<i", d, pos)[0]
        pos += 4
        file_entries = [struct.unpack_from("<3I", d, pos + i * 12) for i in range(num_files)]
        pos += num_files * 12
        num_strings = struct.unpack_from("<i", d, pos)[0]
        pos += 4
        strings = []
        for _ in range(num_strings):
            s, pos = _read_fstring_at(d, pos)
            strings.append(s)
        inv = 0xFFFFFFFF
        mount_clean = mount
        while mount_clean.startswith("../"):
            mount_clean = mount_clean[3:]
        mount_clean = mount_clean.strip("/")
        files = []

        def walk(di: int, parts: list[str]) -> None:
            name_idx, first_child, next_sibling, first_file = dirs[di]
            local_parts = parts
            if name_idx != inv:
                nm = strings[name_idx]
                if nm:
                    local_parts = parts + [nm]
            f = first_file
            while f != inv:
                fn_idx, next_f, ud = file_entries[f]
                file_name = strings[fn_idx]
                full = "/".join(([mount_clean] if mount_clean else []) + local_parts + [file_name])
                files.append({
                    "path": posixpath.normpath(full),
                    "chunk_index": ud,
                    "dir_parts": list(local_parts),
                    "file_name": file_name,
                })
                f = next_f
            c = first_child
            while c != inv:
                walk(c, local_parts)
                c = dirs[c][2]

        walk(0, [])
        self.mount_point = mount
        self.files = files

    def total_uncompressed_bytes(self) -> int:
        return sum(b["uncompressed_size"] for b in self.blocks)

    def read_chunk(self, chunk_index: int, oodle: OodleDecompressor | None) -> bytes:
        offset, length = self.offset_lengths[chunk_index]
        if length == 0:
            return b""
        if not (self.flags & 1):
            with open(self.ucas_path, "rb") as fh:
                fh.seek(offset)
                data = fh.read(length)
            if len(data) != length:
                raise ValueError("short ucas read for chunk %d" % chunk_index)
            return data
        bs = self.block_size
        first = offset // bs
        last = (offset + length - 1) // bs
        out = bytearray()
        with open(self.ucas_path, "rb") as fh:
            for bi in range(first, last + 1):
                blk = self.blocks[bi]
                fh.seek(blk["offset"])
                comp = fh.read(blk["compressed_size"])
                if len(comp) != blk["compressed_size"]:
                    raise ValueError("short ucas block %d" % bi)
                midx = blk["method_index"]
                if midx == 0:
                    raw = comp[:blk["uncompressed_size"]]
                else:
                    method = self.methods[midx] if midx < len(self.methods) else "Unknown"
                    if method != "Oodle" or oodle is None:
                        raise ValueError("unsupported IoStore compression method %r" % method)
                    raw = oodle.decompress(comp, blk["uncompressed_size"])
                if len(raw) != blk["uncompressed_size"]:
                    raise ValueError("ucas block %d size %d != %d" % (bi, len(raw), blk["uncompressed_size"]))
                out.extend(raw)
        start = offset - first * bs
        return bytes(out[start:start + length])


# ---------------------------------------------------------------------------
# SFNT candidate scanner (strict table directory validation)
# ---------------------------------------------------------------------------


def find_sfnt_candidates(data: bytes, max_candidates: int = 64) -> list[dict]:
    """Find embedded sfnt (TTF/OTF) candidates validated by table directory bounds."""
    candidates = []
    if len(data) < 12:
        return candidates
    for magic in (b"\x00\x01\x00\x00", b"OTTO"):
        start = 0
        checked = 0
        while checked < max_candidates:
            idx = data.find(magic, start)
            if idx < 0:
                break
            start = idx + 1
            checked += 1
            if idx + 12 > len(data):
                continue
            num_tables = struct.unpack_from(">H", data, idx + 4)[0]
            if not (2 <= num_tables <= 128):
                continue
            dir_end = idx + 12 + 16 * num_tables
            if dir_end > len(data):
                continue
            ok = True
            max_rel = dir_end - idx
            for k in range(num_tables):
                off = idx + 12 + 16 * k
                tag = data[off:off + 4]
                if not all(32 <= c < 127 for c in tag):
                    ok = False
                    break
                t_off, t_len = struct.unpack_from(">II", data, off + 8)
                if t_off > len(data) - idx or t_len > 200_000_000 or t_off + t_len > len(data) - idx:
                    ok = False
                    break
                max_rel = max(max_rel, t_off + t_len)
            if not ok:
                continue
            candidate = data[idx:idx + max_rel]
            try:
                TTFont(io.BytesIO(candidate)).close()
            except Exception:
                continue
            candidates.append({
                "offset": idx,
                "size": len(candidate),
                "num_tables": num_tables,
                "magic": magic.hex(),
                "magic_hex": "0x00010000" if magic == b"\x00\x01\x00\x00" else "OTTO",
            })
    candidates.sort(key=lambda c: (c["offset"], c["magic"]))
    return candidates


# ---------------------------------------------------------------------------
# Font metadata / conversion / coverage / FreeType analysis
# ---------------------------------------------------------------------------


def parse_ufont_wrapper(payload: bytes) -> tuple[bytes | None, dict]:
    """Unwrap a cooked UFontFace FFontFaceData payload.

    Layout (matches CUE4Parse UFontFace / FFontFaceData / FPreprocessedFontGeometry):
        int32 DataLength
        byte[DataLength] FontFaceData.Data   (a complete TTF/OTF sfnt file)
        int32 PreprocessedFontGeometriesCount
        repeat count times:
            uint32 (bool, 4 bytes) GlobalWindingReversal
            int32 GlyphCount
            repeat GlyphCount times:
                int32 GlyphIndex
                FGlyphHeader (pack=1): uint8 Flags, int32 ContourCount,
                    int32 ContourDataStart, int32 ContourDataLength,
                    int32 CoordinateDataStart, int32 CoordinateDataLength
            int32 ContourDataLength
            byte[ContourDataLength] ContourData
            int32 CoordinateDataLength
            int16[CoordinateDataLength] CoordinateData
    """
    info = {
        "format": "UE5 FFontFaceData serialization: int32 Data length + sfnt Data bytes + PreprocessedFontGeometries array",
        "extracted_size": len(payload),
        "wrapper_valid": False,
        "declared_length": None,
        "available_after_prefix": len(payload) - 4 if len(payload) >= 4 else 0,
        "font_data_magic_hex": None,
        "sfnt_type_hint": None,
        "preprocessed_geometries": {
            "count": None,
            "total_bytes": None,
            "total_glyphs": None,
            "total_contour_data_bytes": None,
            "total_coordinate_data_shorts": None,
            "global_winding_reversal_values": [],
            "parse_ok": False,
            "error": None,
        },
        "consumed_bytes": 0,
        "notes": "",
    }
    if len(payload) < 8:
        info["notes"] = "payload too short for FFontFaceData"
        return None, info
    declared = struct.unpack_from("<I", payload, 0)[0]
    info["declared_length"] = declared
    if declared < 4 or 4 + declared > len(payload):
        info["notes"] = "declared Data length %d exceeds payload bytes %d" % (declared, len(payload) - 4)
        return None, info
    font_bytes = payload[4:4 + declared]
    info["font_data_magic_hex"] = font_bytes[:4].hex()
    is_sfnt = font_bytes[:4] in UFONT_MAGIC
    if is_sfnt:
        info["sfnt_type_hint"] = SFNT_MAGIC_DESCRIPTIONS[font_bytes[:4]]
    pos = 4 + declared
    geoms = []
    try:
        if pos + 4 > len(payload):
            raise ValueError("missing PreprocessedFontGeometries count")
        geom_count = struct.unpack_from("<i", payload, pos)[0]
        pos += 4
        if geom_count < 0:
            raise ValueError("negative PreprocessedFontGeometries count %d" % geom_count)
        for gi in range(geom_count):
            if pos + 8 > len(payload):
                raise ValueError("geometry %d: truncated header" % gi)
            gwr = struct.unpack_from("<I", payload, pos)[0]
            pos += 4
            glyph_count = struct.unpack_from("<i", payload, pos)[0]
            pos += 4
            if glyph_count < 0 or pos + glyph_count * 25 > len(payload):
                raise ValueError("geometry %d: invalid glyph count %d at offset %d" % (gi, glyph_count, pos))
            pos += glyph_count * 25
            if pos + 4 > len(payload):
                raise ValueError("geometry %d: missing ContourData length" % gi)
            contour_len = struct.unpack_from("<i", payload, pos)[0]
            pos += 4
            if contour_len < 0 or pos + contour_len > len(payload):
                raise ValueError("geometry %d: invalid ContourData length %d" % (gi, contour_len))
            pos += contour_len
            if pos + 4 > len(payload):
                raise ValueError("geometry %d: missing CoordinateData length" % gi)
            coord_len = struct.unpack_from("<i", payload, pos)[0]
            pos += 4
            if coord_len < 0 or pos + coord_len * 2 > len(payload):
                raise ValueError("geometry %d: invalid CoordinateData length %d" % (gi, coord_len))
            pos += coord_len * 2
            geoms.append({
                "global_winding_reversal": bool(gwr),
                "glyph_count": glyph_count,
                "contour_data_bytes": contour_len,
                "coordinate_data_shorts": coord_len,
            })
        pg = info["preprocessed_geometries"]
        pg["count"] = geom_count
        pg["total_glyphs"] = sum(g["glyph_count"] for g in geoms)
        pg["total_contour_data_bytes"] = sum(g["contour_data_bytes"] for g in geoms)
        pg["total_coordinate_data_shorts"] = sum(g["coordinate_data_shorts"] for g in geoms)
        pg["global_winding_reversal_values"] = [g["global_winding_reversal"] for g in geoms]
        pg["parse_ok"] = True
    except Exception as exc:
        info["preprocessed_geometries"]["error"] = "%s: %s" % (type(exc).__name__, exc)
    info["consumed_bytes"] = pos
    info["preprocessed_geometries"]["total_bytes"] = len(payload) - (4 + declared)
    notes = []
    if not is_sfnt:
        notes.append("Data does not start with a known sfnt magic")
    if not info["preprocessed_geometries"]["parse_ok"]:
        notes.append("PreprocessedFontGeometries parse error: " + info["preprocessed_geometries"]["error"])
    elif pos != len(payload):
        notes.append("%d trailing bytes after PreprocessedFontGeometries" % (len(payload) - pos))
    info["wrapper_valid"] = bool(is_sfnt and info["preprocessed_geometries"]["parse_ok"] and pos == len(payload))
    if info["wrapper_valid"]:
        notes.append("FFontFaceData valid: %d-byte sfnt payload followed by %d-byte PreprocessedFontGeometries array (geometry_count=%d, glyphs=%d); all %d payload bytes consumed"
                     % (declared, info["preprocessed_geometries"]["total_bytes"],
                        info["preprocessed_geometries"]["count"], info["preprocessed_geometries"]["total_glyphs"],
                        len(payload)))
    info["notes"] = "; ".join(notes)
    return (font_bytes if is_sfnt else None), info


def _unicode_coverage(cmap: dict) -> dict:
    keys = set(cmap.keys())
    ranges = {}
    for name, lo, hi in COVERAGE_RANGES:
        total = hi - lo + 1
        covered = 0
        for cp in range(lo, hi + 1):
            if cp in keys:
                covered += 1
        ranges[name] = {
            "start": cp_name(lo),
            "end": cp_name(hi),
            "total": total,
            "covered": covered,
            "percent": round(100.0 * covered / total, 2) if total else 0.0,
        }
    samples = {}
    for name, text in COVERAGE_SAMPLES:
        cps = []
        seen = set()
        for ch in text:
            cp = ord(ch)
            if cp not in seen:
                seen.add(cp)
                cps.append(cp)
        covered = sum(1 for cp in cps if cp in keys)
        missing = [cp_name(cp) for cp in cps if cp not in keys]
        samples[name] = {
            "text": text,
            "unique_chars": len(cps),
            "covered": covered,
            "missing": missing,
        }
    non_bmp = sum(1 for cp in keys if cp > 0xFFFF)
    return {
        "total_cmap_codepoints": len(keys),
        "min_codepoint": cp_name(min(keys)) if keys else None,
        "max_codepoint": cp_name(max(keys)) if keys else None,
        "non_bmp_codepoints": non_bmp,
        "ranges": ranges,
        "samples": samples,
    }


def analyze_font(font_bytes: bytes, font_file: Path, rewrite_max_bytes: int) -> dict:
    """Analyze one usable TTF/OTF payload with fontTools and FreeType."""
    result = {
        "fonttools": {
            "parse_ok": False,
            "error": None,
            "sfnt_version": None,
            "sfnt_type": None,
            "outline_format": None,
            "tables": [],
            "table_count": None,
            "num_glyphs": None,
            "units_per_em": None,
            "family": None,
            "subfamily": None,
            "full_name": None,
            "postscript_name": None,
            "typographic_family": None,
            "typographic_subfamily": None,
            "version": None,
            "weight_class": None,
            "width_class": None,
            "ascender": None,
            "descender": None,
            "line_gap": None,
            "cmap_entries": None,
            "cmap_subtables": [],
            "rewrite_test": "not-run",
            "rewrite_bytes": None,
            "rewrite_error": None,
        },
        "freetype": {
            "load_ok": False,
            "error": None,
            "family_name": None,
            "style_name": None,
            "num_glyphs": None,
            "num_charmaps": None,
            "num_fixed_sizes": None,
            "is_scalable": None,
            "units_per_EM": None,
            "ascender": None,
            "descender": None,
            "has_kerning": None,
            "is_fixed_width": None,
            "render_test": None,
            "rendered_chars": [],
            "render_errors": [],
        },
        "glyph_coverage": None,
    }
    ft = result["fonttools"]
    cmap = {}
    try:
        font = TTFont(io.BytesIO(font_bytes))
        ft["parse_ok"] = True
        sfnt = font.sfntVersion
        if isinstance(sfnt, bytes):
            sfnt_str = sfnt.decode("latin-1", "replace")
        else:
            sfnt_str = str(sfnt)
        sfnt_hex = sfnt_str.encode("latin-1", "replace").hex() if sfnt_str else ""
        ft["sfnt_version"] = "0x" + sfnt_hex if sfnt_hex else None
        if sfnt_str == "\x00\x01\x00\x00":
            ft["sfnt_type"] = "TrueType"
        elif sfnt_str == "OTTO":
            ft["sfnt_type"] = "OpenType-CFF"
        elif sfnt_str == "true":
            ft["sfnt_type"] = "Apple-TrueType"
        else:
            ft["sfnt_type"] = "unknown(%s)" % sfnt_hex
        tables = sorted(k for k in font.keys() if k != "GlyphOrder")
        ft["tables"] = tables
        ft["table_count"] = len(tables)
        if "glyf" in tables:
            ft["outline_format"] = "TrueType glyf"
        elif "CFF " in tables:
            ft["outline_format"] = "OpenType CFF (CFF1)"
        elif "CFF2" in tables:
            ft["outline_format"] = "OpenType CFF2"
        else:
            ft["outline_format"] = "unknown (no glyf/CFF/CFF2 table)"
        ft["num_glyphs"] = len(font.getGlyphOrder())
        name = font["name"] if "name" in font else None
        if name is not None:
            ft["family"] = name.getDebugName(1)
            ft["subfamily"] = name.getDebugName(2)
            ft["full_name"] = name.getDebugName(4)
            ft["postscript_name"] = name.getDebugName(6)
            ft["typographic_family"] = name.getDebugName(16)
            ft["typographic_subfamily"] = name.getDebugName(17)
            ft["version"] = name.getDebugName(5)
        head = font["head"] if "head" in font else None
        if head is not None:
            ft["units_per_em"] = getattr(head, "unitsPerEm", None)
        os2 = font["OS/2"] if "OS/2" in font else None
        if os2 is not None:
            ft["weight_class"] = getattr(os2, "usWeightClass", None)
            ft["width_class"] = getattr(os2, "usWidthClass", None)
        hhea = font["hhea"] if "hhea" in font else None
        if hhea is not None:
            ft["ascender"] = getattr(hhea, "ascent", None)
            ft["descender"] = getattr(hhea, "descent", None)
            ft["line_gap"] = getattr(hhea, "lineGap", None)
        if "cmap" in font:
            cm = font["cmap"]
            ft["cmap_subtables"] = [
                {"platformID": t.platformID, "platEncID": t.platEncID, "format": t.format, "language": t.language}
                for t in cm.tables
            ]
            best = cm.getBestCmap() or {}
            cmap = dict(best)
            ft["cmap_entries"] = len(cmap)
        result["glyph_coverage"] = _unicode_coverage(cmap)
        if rewrite_max_bytes and len(font_bytes) <= rewrite_max_bytes:
            try:
                out = io.BytesIO()
                font.save(out)
                ft["rewrite_test"] = "ok"
                ft["rewrite_bytes"] = len(out.getvalue())
            except Exception as exc:
                ft["rewrite_test"] = "failed"
                ft["rewrite_error"] = "%s: %s" % (type(exc).__name__, exc)
        elif rewrite_max_bytes and len(font_bytes) > rewrite_max_bytes:
            ft["rewrite_test"] = "skipped (font size %d exceeds rewrite_max_bytes %d)" % (len(font_bytes), rewrite_max_bytes)
        else:
            ft["rewrite_test"] = "disabled"
        font.close()
    except Exception as exc:
        ft["parse_ok"] = False
        ft["error"] = "%s: %s" % (type(exc).__name__, exc)

    # FreeType load + render test from the extracted font file on disk.
    fr = result["freetype"]
    try:
        face = freetype.Face(str(font_file))
        fr["load_ok"] = True
        fr["family_name"] = face.family_name.decode("utf-8", "replace") if isinstance(face.family_name, bytes) else str(face.family_name)
        fr["style_name"] = face.style_name.decode("utf-8", "replace") if isinstance(face.style_name, bytes) else str(face.style_name)
        fr["num_glyphs"] = face.num_glyphs
        fr["num_charmaps"] = face.num_charmaps
        fr["num_fixed_sizes"] = face.num_fixed_sizes
        fr["is_scalable"] = bool(face.is_scalable)
        fr["units_per_EM"] = face.units_per_EM
        fr["ascender"] = face.ascender
        fr["descender"] = face.descender
        fr["has_kerning"] = bool(face.has_kerning)
        fr["is_fixed_width"] = bool(face.is_fixed_width)
        render_cps = []
        # Render 'A' plus the first covered character from each script sample.
        candidate_cps = [0x41]
        for _, sample in COVERAGE_SAMPLES:
            for ch in sample:
                cp = ord(ch)
                if cp in cmap:
                    candidate_cps.append(cp)
                    break
        seen = set()
        for cp in candidate_cps:
            if cp in seen:
                continue
            seen.add(cp)
            if not cmap or cp not in cmap:
                continue
            try:
                face.set_pixel_sizes(0, 32)
                face.load_char(chr(cp), freetype.FT_LOAD_RENDER)
                bm = face.glyph.bitmap
                fr["rendered_chars"].append({
                    "char": cp_name(cp),
                    "bitmap_width": int(bm.width),
                    "bitmap_rows": int(bm.rows),
                    "buffer_bytes": len(bm.buffer) if bm.buffer else 0,
                })
            except Exception as exc:
                fr["render_errors"].append("%s: %s" % (cp_name(cp), exc))
        fr["render_test"] = "ok" if fr["rendered_chars"] and not fr["render_errors"] else (
            "partial" if fr["rendered_chars"] else "failed"
        )
    except Exception as exc:
        fr["load_ok"] = False
        fr["error"] = "%s: %s" % (type(exc).__name__, exc)
        fr["render_test"] = "failed"
    return result


# ---------------------------------------------------------------------------
# Loose file scan (direct font files + embedded sfnt candidates)
# ---------------------------------------------------------------------------


def scan_loose_files(original_root: Path, max_scan_bytes: int) -> dict:
    stats = {
        "files_scanned": 0,
        "bytes_scanned": 0,
        "container_files_skipped": 0,
        "container_bytes_skipped": 0,
        "large_files_skipped": [],
        "direct_font_files": [],
        "embedded_sfnt_candidates": [],
        "executable_checks": [],
    }
    for dirpath, dirnames, filenames in os.walk(original_root):
        dirnames.sort()
        filenames.sort()
        for fn in filenames:
            path = Path(dirpath) / fn
            rel = rel_posix(path, original_root)
            ext = path.suffix.lower()
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if ext in CONTAINER_EXTENSIONS:
                stats["container_files_skipped"] += 1
                stats["container_bytes_skipped"] += size
                continue
            if size > max_scan_bytes:
                stats["large_files_skipped"].append({"path": rel, "bytes": size})
                continue
            data = path.read_bytes()
            stats["files_scanned"] += 1
            stats["bytes_scanned"] += len(data)
            is_exe = ext in (".exe", ".dll")
            if is_exe:
                stats["executable_checks"].append({
                    "path": rel,
                    "bytes": len(data),
                    "sha256": sha256_bytes(data),
                    "sfnt_candidates": 0,
                    "font_name_hits": 0,
                })
            if ext in FONT_EXTENSIONS:
                try:
                    f = TTFont(io.BytesIO(data))
                    family = f["name"].getDebugName(1) if "name" in f else None
                    glyphs = len(f.getGlyphOrder())
                    f.close()
                    stats["direct_font_files"].append({
                        "path": rel,
                        "extension": ext,
                        "bytes": len(data),
                        "sha256": sha256_bytes(data),
                        "fonttools_parse_ok": True,
                        "family": family,
                        "num_glyphs": glyphs,
                    })
                except Exception as exc:
                    stats["direct_font_files"].append({
                        "path": rel,
                        "extension": ext,
                        "bytes": len(data),
                        "sha256": sha256_bytes(data),
                        "fonttools_parse_ok": False,
                        "error": "%s: %s" % (type(exc).__name__, exc),
                    })
                # Direct files are validated above; still look for additional embedded fonts
                extra = find_sfnt_candidates(data)
                embedded = [c for c in extra if not (c["offset"] == 0 and c["size"] == len(data))]
                for c in embedded:
                    stats["embedded_sfnt_candidates"].append({"path": rel, **c})
                continue
            cands = find_sfnt_candidates(data)
            if cands:
                if is_exe:
                    for chk in reversed(stats["executable_checks"]):
                        if chk["path"] == rel:
                            chk["sfnt_candidates"] = len(cands)
                            break
                for c in cands:
                    stats["embedded_sfnt_candidates"].append({"path": rel, **c})
            if is_exe:
                hits = 0
                for magic_name in (b"DroidSans", b"Roboto", b"NotoSans", b"MiSans", b"Jupiteroid", b"OTTO"):
                    hits += data.count(magic_name)
                for chk in reversed(stats["executable_checks"]):
                    if chk["path"] == rel:
                        chk["font_name_hits"] = hits
                        break
    return stats


# ---------------------------------------------------------------------------
# IoStore scan: embedded sfnt, font references, face source hints
# ---------------------------------------------------------------------------


def extract_source_hints(data: bytes) -> list[str]:
    hints = []
    for m in re.finditer(rb"[ -~]{4,}", data):
        s = m.group().decode("ascii", "replace")
        for pat in (r"[A-Za-z]:[/\\][^|\"\x00-\x1f]*?\.(?:ttf|otf)",
                    r"(?:\.\./|\./)[A-Za-z0-9_\-./]+\.(?:ttf|otf)"):
            for mt in re.finditer(pat, s, re.I):
                val = mt.group()
                if val not in hints:
                    hints.append(val)
    return hints


def scan_iostore(istore: IoStore, oodle: OodleDecompressor | None, label: str,
                 token_self_paths: dict[str, set[str]], token_list: list[str]) -> dict:
    """Scan all IoStore chunks for embedded sfnt fonts and font-name references."""
    path_by_chunk = {f["chunk_index"]: f["path"] for f in istore.files}
    info = {
        "label": label,
        "utoc": istore.utoc_path.name,
        "ucas": istore.ucas_path.name,
        "version": istore.version,
        "flags": istore.flags,
        "encryption_method": istore.encryption_method,
        "entry_count": istore.entry_count,
        "indexed_file_count": len(istore.files),
        "compressed_block_count": istore.block_count,
        "block_size": istore.block_size,
        "compression_methods": istore.methods,
        "ucas_size": istore.ucas_size,
        "total_uncompressed_indexed_chunk_bytes": istore.total_uncompressed_bytes(),
        "dir_index_size": istore.dir_index_size,
        "meta_bytes": len(istore.toc) - istore.meta_offset,
        "chunks_scanned": 0,
        "bytes_scanned": 0,
        "uasset_chunks_scanned": 0,
        "sfnt_candidates": [],
        "font_reference_edges": 0,
        "face_source_hints": {},
        "composite_reference_assets": {},
        "chunk_type_counts": dict(collections.Counter(c["chunk_type"] for c in istore.chunk_ids)),
    }
    refs_by_token: dict[str, set[str]] = collections.defaultdict(set)
    hints_by_token: dict[str, list[str]] = collections.defaultdict(list)
    composite_refs: dict[str, dict] = {}
    # Precompile token regexes with boundary checks for ASCII package names.
    token_patterns = [(tok, re.compile(rb"(?<![A-Za-z0-9_\-])" + re.escape(tok.encode("ascii")) + rb"(?![A-Za-z0-9_\-])"))
                      for tok in token_list]
    game_ref_re = re.compile(rb"/Game/Bacchus/Gameplay/Font/([A-Za-z0-9_\-]+)/([A-Za-z0-9_\-]+)")
    uinav_ref_re = re.compile(rb"/UINavigation/Fonts/Jupiteroid/([A-Za-z0-9_\-]+)")
    engine_ref_re = re.compile(rb"/Engine/EngineFonts/Faces/([A-Za-z0-9_\-]+)")

    for idx in range(istore.entry_count):
        data = istore.read_chunk(idx, oodle)
        path = path_by_chunk.get(idx, "<unindexed-chunk:%d>" % idx)
        info["chunks_scanned"] += 1
        info["bytes_scanned"] += len(data)
        is_uasset = path.endswith(".uasset")
        if is_uasset:
            info["uasset_chunks_scanned"] += 1
        if data[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"ttcf", b"wOFF", b"wOF2") or \
                (len(data) > 4 and any(m in data for m in (b"\x00\x01\x00\x00", b"OTTO"))):
            for c in find_sfnt_candidates(data):
                info["sfnt_candidates"].append({"chunk_index": idx, "path": path, "chunk_bytes": len(data), **c})
        if not is_uasset:
            continue
        # Font name references (boundary checked ASCII tokens) in other assets.
        for tok, pat in token_patterns:
            if pat.search(data):
                # Ignore references inside the face asset itself.
                if path in token_self_paths.get(tok, set()):
                    continue
                refs_by_token[tok].add(path)
        # Face assets: collect source hints (original .ttf/.otf paths stored in UFontFace).
        for tok in token_list:
            if path in token_self_paths.get(tok, set()):
                hints = extract_source_hints(data)
                if hints:
                    bucket = hints_by_token[tok]
                    for h in hints:
                        if h not in bucket:
                            bucket.append(h)
        # Composite font package references (game, UINavigation plugin, engine).
        package_refs = []
        for m in game_ref_re.finditer(data):
            ref = "/" + m.group().decode("ascii", "replace")
            if ref not in package_refs:
                package_refs.append(ref)
        for m in uinav_ref_re.finditer(data):
            ref = "/UINavigation/Fonts/Jupiteroid/" + m.group(1).decode("ascii", "replace")
            if ref not in package_refs:
                package_refs.append(ref)
        for m in engine_ref_re.finditer(data):
            ref = "/Engine/EngineFonts/Faces/" + m.group(1).decode("ascii", "replace")
            if ref not in package_refs:
                package_refs.append(ref)
        # Drop a package's reference to itself (e.g. Font_Main.uasset contains its own
        # /Game/.../Font/Composite/Font_Main path string).
        self_pkg_suffix = path[:-len(".uasset")]
        self_game_ref = None
        if "/Content/Bacchus/" in self_pkg_suffix:
            self_game_ref = "/Game/" + self_pkg_suffix.split("/Content/Bacchus/", 1)[1]
        elif "/Plugins/UINavigation/Content/" in self_pkg_suffix:
            self_game_ref = "/UINavigation/" + self_pkg_suffix.split("/Plugins/UINavigation/Content/", 1)[1]
        elif self_pkg_suffix.startswith("Engine/Content/"):
            self_game_ref = "/Engine/" + self_pkg_suffix.split("Engine/Content/", 1)[1]
        if self_game_ref:
            package_refs = [r for r in package_refs if r != self_game_ref]
        # Wrapper assets also reference face packages in short form (/Game/... or /UINavigation/...).
        base = posixpath.basename(path)
        is_game_composite = "/Font/Composite/" in path
        looks_like_font_asset = (is_game_composite or base.endswith("_Font.uasset") or
                                 "/EngineFonts/" in path and "/Faces/" not in path)
        if package_refs and looks_like_font_asset:
            composite_refs[path] = {
                "kind": ("game-composite-font" if is_game_composite else
                         "font-face-wrapper" if base.endswith("_Font.uasset") else
                         "engine-composite-font"),
                "composite_name": (posixpath.splitext(base)[0] if is_game_composite or
                                   "/EngineFonts/" in path and "/Faces/" not in path else None),
                "referenced_packages": package_refs,
            }
    info["font_reference_edges"] = sum(len(v) for v in refs_by_token.values())
    info["face_source_hints"] = {k: sorted(v) for k, v in sorted(hints_by_token.items()) if v}
    info["composite_reference_assets"] = {k: composite_refs[k] for k in sorted(composite_refs)}
    return {
        "info": info,
        "refs_by_token": {k: set(v) for k, v in refs_by_token.items()},
        "hints_by_token": {k: list(v) for k, v in hints_by_token.items()},
        "composite_refs": composite_refs,
    }


# ---------------------------------------------------------------------------
# Main inventory build
# ---------------------------------------------------------------------------


def is_pak_font_file(rel_path: str) -> bool:
    low = rel_path.lower()
    return low.endswith(PAK_FONT_EXTENSIONS)


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Extract and analyze all fonts from the original build (task e02).")
    parser.add_argument("--original-root", default=os.environ.get("DG_ORIGINAL_ROOT", r"C:\dgps4-cache\original"),
                        help="Path to extracted original game files (default C:\\dgps4-cache\\original).")
    parser.add_argument("--out-dir", default=os.environ.get("DG_FONT_OUT", r"C:\dgps4-cache\analysis\fonts"),
                        help="Directory for extracted font binaries (default C:\\dgps4-cache\\analysis\\fonts).")
    parser.add_argument("--inventory", default=str(repo_root / "analysis" / "fonts" / "font_inventory.json"),
                        help="Output path for the JSON inventory (default analysis/fonts/font_inventory.json).")
    parser.add_argument("--oodle-dll", default=None,
                        help="Path to oodle-data-shared.dll (or set OODLE_DLL).")
    parser.add_argument("--max-scan-bytes", type=int, default=256 * 1024 * 1024,
                        help="Skip loose files larger than this when scanning for embedded fonts.")
    parser.add_argument("--rewrite-max-bytes", type=int, default=20 * 1024 * 1024,
                        help="Run fontTools save/roundtrip test only for fonts up to this size (default 20 MB).")
    parser.add_argument("--skip-iostore-scan", action="store_true", help="Skip IoStore reference scan.")
    parser.add_argument("--clean", action="store_true", help="Remove generated raw/converted/loose/metadata subdirs first.")
    args = parser.parse_args()

    original_root = Path(args.original_root)
    out_dir = Path(args.out_dir)
    inventory_path = Path(args.inventory)
    if not original_root.exists():
        raise SystemExit("ERROR: original root not found: %s" % original_root)
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.clean:
        for sub in ("raw", "converted", "loose", "metadata"):
            target = out_dir / sub
            if target.exists():
                import shutil
                shutil.rmtree(target)

    oodle_path = resolve_oodle_dll(args.oodle_dll)
    oodle = OodleDecompressor(oodle_path)
    print("Oodle DLL: %s (sha256 %s)" % (oodle.path.name, oodle.dll_sha256[:16] + "..."))

    pak_path = original_root / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    if not pak_path.exists():
        raise SystemExit("ERROR: pak not found: %s" % pak_path)
    pak = PakFile(pak_path)
    pak_entries = pak.read_directory_index()
    fontish_entries = [e for e in pak_entries if is_pak_font_file(e["path"])]
    print("Pak: %d files indexed, %d font-related entries ($.ufont/.ttf/.otf/.tps)" % (len(pak_entries), len(fontish_entries)))

    # ------------------------------------------------------------------
    # 1. Extract pak font files and analyze them
    # ------------------------------------------------------------------
    font_records: list[dict] = []
    tps_records: list[dict] = []
    pak_extracted_summary = {
        "pak": rel_posix(pak_path, original_root),
        "pak_bytes": pak.file_size,
        "footer_version": pak.version,
        "footer_index_offset": pak.index_offset,
        "footer_index_size": pak.index_size,
        "footer_index_hash": pak.index_hash,
        "computed_index_sha1": pak.index_sha1,
        "index_hash_matches": pak.index_hash_matches,
        "dir_index_offset": pak.dir_index_offset,
        "dir_index_size": pak.dir_index_size,
        "dir_index_hash": pak.dir_index_hash,
        "computed_dir_index_sha1": pak.dir_index_sha1,
        "dir_index_hash_matches": pak.dir_index_hash_matches,
        "mount_point": pak.mount_point,
        "file_count": pak.file_count,
        "compression_methods_footer": pak.compression_method_names,
        "compression_methods_effective": pak.methods,
        "font_related_entry_count": len(fontish_entries),
        "entries": [],
    }
    for e in sorted(fontish_entries, key=lambda x: x["path"].lower()):
        entry = pak.decode_entry(e["encoded_offset"])
        payload, hdr_info = pak.read_entry(entry, oodle)
        internal_path = e["path"]
        if internal_path.lower().endswith(".tps"):
            rel_out = "metadata/pak/" + internal_path
            out_path = out_dir / rel_out
            write_bytes(out_path, payload)
            tps_info = {
                "file_name": posixpath.basename(internal_path),
                "source": "pak",
                "container": pak_extracted_summary["pak"],
                "container_path": internal_path,
                "type": "tps-xml-metadata",
                "bytes": len(payload),
                "sha256": sha256_bytes(payload),
                "extracted_path": rel_out,
                "pak_entry": {"encoded_index_offset": e["encoded_offset"], **entry, **hdr_info},
                "convertibility": "not-applicable: TsTPS font provenance/license metadata XML, not a font",
            }
            try:
                root = ET.fromstring(payload.decode("utf-8-sig"))
                fields = {}
                for child in root:
                    text = "".join(child.itertext()).strip()
                    fields[child.tag] = re.sub(r"\s+", " ", text)
                tps_info["xml_root"] = root.tag
                tps_info["xml_fields"] = fields
                tps_info["xml_parse_ok"] = True
            except Exception as exc:
                tps_info["xml_parse_ok"] = False
                tps_info["xml_error"] = "%s: %s" % (type(exc).__name__, exc)
            tps_records.append(tps_info)
            pak_extracted_summary["entries"].append({
                "path": internal_path,
                "kind": "tps-metadata",
                "compressed_size": entry["compressed_size"],
                "uncompressed_size": entry["uncompressed_size"],
                "compression": entry["compression"],
                "offset": entry["offset"],
                "data_offset": hdr_info["data_offset"],
                "sha256": sha256_bytes(payload),
            })
            continue

        ext = Path(internal_path).suffix.lower()
        raw_rel = "raw/pak/" + internal_path
        raw_path = out_dir / raw_rel
        write_bytes(raw_path, payload)
        wrapper = None
        if ext == ".ufont":
            font_bytes, wrapper = parse_ufont_wrapper(payload)
            if font_bytes is None:
                font_bytes = b""
            conv_ext = ".otf" if font_bytes[:4] == b"OTTO" else ".ttf"
            font_rel = "converted/pak/" + str(Path(internal_path).with_suffix(conv_ext)).replace("\\", "/")
            conversion = {
                "required": True,
                "method": "strip .ufont wrapper: 4-byte little-endian uint32 payload length + sfnt payload (bytes 4..4+N); trailing PreprocessedFontGeometries array is ignored",
                "status": "converted" if wrapper["wrapper_valid"] else "conversion-failed",
                "wrapper": wrapper,
                "notes": wrapper["notes"],
            }
        else:
            font_bytes = payload
            font_rel = raw_rel
            conversion = {
                "required": False,
                "method": "none (pak payload is already a raw sfnt font)",
                "status": "raw-sfnt",
                "wrapper": None,
                "notes": "raw TTF/OTF payload extracted verbatim from pak entry",
            }
        font_path = out_dir / font_rel
        if font_bytes:
            write_bytes(font_path, font_bytes)
        analysis = analyze_font(font_bytes, font_path, args.rewrite_max_bytes) if font_bytes else None
        record = {
            "id": "pak:" + internal_path,
            "file_name": posixpath.basename(internal_path),
            "stem": Path(internal_path).stem,
            "source": "pak",
            "container": pak_extracted_summary["pak"],
            "container_path": internal_path,
            "type": ext.lstrip("."),
            "payload_bytes": len(payload),
            "font_bytes": len(font_bytes),
            "sha256": {
                "extracted_payload": sha256_bytes(payload),
                "font_data": sha256_bytes(font_bytes) if font_bytes else None,
            },
            "extracted_payload_path": raw_rel,
            "font_file_path": font_rel,
            "conversion": conversion,
            "pak_entry": {"encoded_index_offset": e["encoded_offset"], **entry, **hdr_info},
            "fonttools": analysis["fonttools"] if analysis else None,
            "freetype": analysis["freetype"] if analysis else None,
            "glyph_coverage": analysis["glyph_coverage"] if analysis else None,
            "role": None,
        }
        font_records.append(record)
        pak_extracted_summary["entries"].append({
            "path": internal_path,
            "kind": "font",
            "type": ext.lstrip("."),
            "compressed_size": entry["compressed_size"],
            "uncompressed_size": entry["uncompressed_size"],
            "compression": entry["compression"],
            "offset": entry["offset"],
            "data_offset": hdr_info["data_offset"],
            "sha256_payload": record["sha256"]["extracted_payload"],
            "sha256_font_data": record["sha256"]["font_data"],
        })

    # ------------------------------------------------------------------
    # 2. Loose file scan (loose fonts + embedded sfnt candidates)
    # ------------------------------------------------------------------
    loose_scan = scan_loose_files(original_root, args.max_scan_bytes)
    for linfo in loose_scan["direct_font_files"]:
        if not linfo["fonttools_parse_ok"]:
            continue
        rel_path = linfo["path"]
        src = original_root / rel_path
        payload = src.read_bytes()
        rel_out = "loose/" + rel_path
        out_path = out_dir / rel_out
        write_bytes(out_path, payload)
        analysis = analyze_font(payload, out_path, args.rewrite_max_bytes)
        record = {
            "id": "loose:" + rel_path,
            "file_name": posixpath.basename(rel_path),
            "stem": Path(rel_path).stem,
            "source": "loose",
            "container": "loose-file",
            "container_path": rel_path,
            "type": Path(rel_path).suffix.lower().lstrip("."),
            "payload_bytes": len(payload),
            "font_bytes": len(payload),
            "sha256": {"extracted_payload": linfo["sha256"], "font_data": linfo["sha256"]},
            "extracted_payload_path": rel_out,
            "font_file_path": rel_out,
            "conversion": {
                "required": False,
                "method": "none (loose raw sfnt file)",
                "status": "raw-sfnt",
                "wrapper": None,
                "notes": "loose file copied verbatim to analysis/fonts/loose/",
            },
            "pak_entry": None,
            "fonttools": analysis["fonttools"],
            "freetype": analysis["freetype"],
            "glyph_coverage": analysis["glyph_coverage"],
            "role": None,
        }
        font_records.append(record)

    print("Font files extracted: %d pak ufont/ttf + %d loose; non-font tps metadata: %d"
          % (len([r for r in font_records if r["source"] == "pak"]),
             len([r for r in font_records if r["source"] == "loose"]), len(tps_records)))

    # ------------------------------------------------------------------
    # 3. IoStore scan (embedded sfnt search + font reference evidence)
    # ------------------------------------------------------------------
    # Build token map: each font entry is matched by its exact stem. Do not add
    # dash-stripped aliases: "Roboto-Bold" (Slate TTF) and "RobotoBold" (Engine
    # face .ufont) are distinct package names.
    token_to_ids: dict[str, list[str]] = collections.defaultdict(list)
    for rec in font_records:
        tok = rec["stem"]
        rec["_tokens"] = [tok]
        if rec["id"] not in token_to_ids[tok]:
            token_to_ids[tok].append(rec["id"])
    token_list = sorted(token_to_ids.keys())

    # Self asset paths (UFontFace assets) per token: references inside them are self-references.
    token_self_paths: dict[str, set[str]] = collections.defaultdict(set)
    for tok in token_list:
        token_self_paths[tok].update({
            "Engine/Content/EngineFonts/Faces/%s.uasset" % tok,
            "PUKEY_GODDESS_SHOT_TRICK/Plugins/UINavigation/Content/Fonts/Jupiteroid/%s.uasset" % tok,
        })
    # Game face packages live at .../Font/<folder>/<name>.uasset; resolve from known folder names.
    for rec in font_records:
        cp = rec["container_path"]
        stem = rec["stem"]
        for tok in rec["_tokens"]:
            if cp.startswith("Engine/Content/EngineFonts/Faces/"):
                token_self_paths[tok].add("Engine/Content/EngineFonts/Faces/%s.uasset" % tok)
            elif "/Plugins/UINavigation/Content/Fonts/Jupiteroid/" in cp:
                token_self_paths[tok].add("PUKEY_GODDESS_SHOT_TRICK/Plugins/UINavigation/Content/Fonts/Jupiteroid/%s.uasset" % tok)
            elif "/Content/Bacchus/Gameplay/Font/" in cp:
                folder = cp.split("/Content/Bacchus/Gameplay/Font/", 1)[1].split("/", 1)[0]
                # folder is the font folder when a subdirectory exists, otherwise "Font" itself
                if folder.lower().endswith((".ufont", ".ttf")):
                    folder = rec["stem"]
                token_self_paths[tok].add("PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Font/%s/%s.uasset" % (folder, rec["stem"]))

    paks_dir = original_root / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks"
    iostore_info = {}
    refs_by_token: dict[str, set[str]] = collections.defaultdict(set)
    hints_by_token: dict[str, list[str]] = collections.defaultdict(list)
    composite_refs: dict[str, dict] = {}
    if not args.skip_iostore_scan:
        main_utoc = paks_dir / "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"
        if main_utoc.exists():
            istore = IoStore(main_utoc)
            print("IoStore: %s entries=%d indexed=%d blocks=%d uncompressed=%d bytes"
                  % (main_utoc.name, istore.entry_count, len(istore.files), istore.block_count,
                     istore.total_uncompressed_bytes()))
            scan = scan_iostore(istore, oodle, "main", token_self_paths, token_list)
            iostore_info["main"] = scan["info"]
            for k, v in scan["refs_by_token"].items():
                refs_by_token[k].update(v)
            for k, v in scan["hints_by_token"].items():
                bucket = hints_by_token[k]
                for h in v:
                    if h not in bucket:
                        bucket.append(h)
            composite_refs.update(scan["composite_refs"])
        else:
            iostore_info["main"] = {"error": "utoc not found", "path": str(main_utoc)}
        global_utoc = paks_dir / "global.utoc"
        if global_utoc.exists():
            gstore = IoStore(global_utoc)
            gscan = scan_iostore(gstore, oodle, "global", token_self_paths, token_list)
            iostore_info["global"] = gscan["info"]
            for k, v in gscan["refs_by_token"].items():
                refs_by_token[k].update(v)
            for k, v in gscan["hints_by_token"].items():
                bucket = hints_by_token[k]
                for h in v:
                    if h not in bucket:
                        bucket.append(h)
            composite_refs.update(gscan["composite_refs"])
        else:
            iostore_info["global"] = {"error": "utoc not found", "path": str(global_utoc)}

    # Resolve composite reference asset -> referenced font tokens.
    composite_fonts = {}
    token_set = set(token_list)
    for path in sorted(composite_refs):
        info = composite_refs[path]
        resolved = []
        for pkg in info["referenced_packages"]:
            name = pkg.rstrip("/").split("/")[-1]
            if name in token_set and name not in resolved:
                resolved.append(name)
        composite_fonts[path] = {
            "kind": info["kind"],
            "composite_name": info.get("composite_name"),
            "referenced_packages": info["referenced_packages"],
            "referenced_font_tokens": resolved,
        }

    # ------------------------------------------------------------------
    # 4. Duplicates by canonical font-data sha256
    # ------------------------------------------------------------------
    by_sha: dict[str, list[str]] = collections.defaultdict(list)
    for rec in font_records:
        sha = rec["sha256"]["font_data"]
        if sha:
            by_sha[sha].append(rec["id"])
    duplicates = []
    for sha, ids in sorted(by_sha.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        if len(ids) > 1:
            duplicates.append({"sha256": sha, "count": len(ids), "files": sorted(ids)})
    ids_by_sha = {sha: sorted(ids) for sha, ids in by_sha.items()}

    # ------------------------------------------------------------------
    # 5. Resolve role evidence per font
    # ------------------------------------------------------------------
    composite_by_path = {
        p: info for p, info in composite_refs.items()
        if info["kind"] in ("game-composite-font", "engine-composite-font")
    }
    for rec in font_records:
        referenced_by: set[str] = set()
        hints: list[str] = []
        for tok in rec["_tokens"]:
            referenced_by.update(refs_by_token.get(tok, set()))
            for h in hints_by_token.get(tok, []):
                if h not in hints:
                    hints.append(h)
        referenced_by_sorted = sorted(referenced_by)
        # Composite font assets and _Font wrappers reference UFontFace packages.
        # Only .ufont payloads (or font files stored inside a game Font/ package
        # tree) are face payloads; Engine Slate raw TTF copies are source fonts
        # referenced only by source-path hints inside face assets.
        cp = rec["container_path"]
        is_face_payload = (rec["type"] == "ufont" or
                           ("/Content/Bacchus/Gameplay/Font/" in cp and rec["type"] in ("ttf", "otf")))
        composite_memberships = []
        face_wrappers = []
        other_referenced = []
        for p in referenced_by_sorted:
            base = posixpath.basename(p)
            if is_face_payload and p in composite_by_path:
                composite_memberships.append({
                    "asset": p,
                    "composite": composite_by_path[p].get("composite_name") or posixpath.splitext(base)[0],
                    "kind": composite_by_path[p]["kind"],
                })
            elif is_face_payload and base.endswith("_Font.uasset"):
                face_wrappers.append(p)
            elif p in composite_by_path or base.endswith("_Font.uasset"):
                # Composite/wrapper references target a UFontFace package, not a
                # loose/Slate raw font sharing the same stem.
                continue
            else:
                other_referenced.append(p)
        sha = rec["sha256"]["font_data"]
        duplicate_ids = [i for i in ids_by_sha.get(sha, []) if i != rec["id"]] if sha else []
        evidence_parts = []
        if composite_memberships:
            evidence_parts.append("composite font reference(s): " + ", ".join(
                "%s (%s)" % (m["composite"], m["asset"]) for m in composite_memberships))
        if face_wrappers:
            evidence_parts.append("face wrapper asset reference(s): " + ", ".join(face_wrappers))
        if other_referenced:
            evidence_parts.append("other asset token match(es): " + ", ".join(other_referenced))
        if hints:
            evidence_parts.append("face asset source path hint(s): " + ", ".join(sorted(hints)))
        if duplicate_ids:
            evidence_parts.append("byte-identical font data to: " + ", ".join(duplicate_ids))

        game_composites = [m["composite"] for m in composite_memberships if m["kind"] == "game-composite-font"]
        engine_composites = [m["composite"] for m in composite_memberships if m["kind"] == "engine-composite-font"]

        if rec["source"] == "loose":
            role_confidence = "unreferenced"
            hypothesis = ("Loose file shipped under Engine/Binaries/ThirdParty/Steamworks/.../steam_settings/fonts; "
                          "no composite-font, face-wrapper or other package reference found in the IoStore scan. Role not evidenced.")
        elif composite_memberships:
            role_confidence = "evidenced-by-composite-reference"
            if "Font_Main" in game_composites and "Font_Heading" in game_composites:
                hypothesis = ("Game composite-font face referenced by both Font_Main.uasset and Font_Heading.uasset "
                              "(Content/Bacchus/Gameplay/Font/Composite/). Participates in both game composite fonts; "
                              "fallback ordering/weights are internal to those assets.")
            elif "Font_Main" in game_composites:
                hypothesis = ("Game main composite-font face referenced by Font_Main.uasset "
                              "(Content/Bacchus/Gameplay/Font/Composite/Font_Main). Fallback face for the main composite; "
                              "specific script slot ordering is internal to Font_Main.uasset.")
            elif "Font_Heading" in game_composites:
                hypothesis = ("Game heading composite-font face referenced by Font_Heading.uasset "
                              "(Content/Bacchus/Gameplay/Font/Composite/Font_Heading). Fallback face for the heading composite; "
                              "specific script slot ordering is internal to Font_Heading.uasset.")
            elif engine_composites:
                hypothesis = ("Engine composite/default font face referenced by %s under Engine/Content/EngineFonts/. "
                              "Engine Slate composite usage." % ", ".join("%s.uasset" % n for n in engine_composites))
            else:
                hypothesis = "Composite-font face referenced by a composite font asset."
        elif face_wrappers:
            role_confidence = "evidenced-by-face-wrapper-reference"
            hypothesis = ("Game font face referenced only by its own _Font wrapper asset (%s). Not referenced by "
                          "Font_Main, Font_Heading or another composite in the scanned packages; specific UI/script "
                          "role not evidenced." % ", ".join(face_wrappers))
        elif duplicate_ids:
            role_confidence = "evidenced-by-byte-identical-duplicate"
            hypothesis = ("Byte-identical font data (sha256) to %s. This file is an additional copy of the same sfnt "
                          "payload (for example an Engine Slate TTF copy of an Engine face .ufont). It shares the same "
                          "glyph coverage; no independent gameplay/composite reference was found." % ", ".join(duplicate_ids))
        else:
            role_confidence = "unreferenced"
            if rec["source"] == "pak" and "/Engine/Content/EngineFonts/Faces/" in rec["container_path"]:
                hypothesis = ("Engine font face payload with no composite reference found in the IoStore scan; "
                              "role not evidenced beyond Engine font assets.")
            elif rec["source"] == "pak" and "/Engine/Content/Slate/" in rec["container_path"]:
                hypothesis = ("Engine Slate font file with no composite-font or wrapper reference found in the IoStore scan; "
                              "role not evidenced (bundled Slate/legacy font asset).")
            else:
                hypothesis = "Font file with no package reference found in the IoStore scan; role not evidenced."
        rec["role"] = {
            "confidence": role_confidence,
            "composite_font_memberships": composite_memberships,
            "face_wrappers": face_wrappers,
            "other_referenced_assets": other_referenced,
            "referenced_by_assets": referenced_by_sorted,
            "byte_identical_duplicates": duplicate_ids,
            "source_hints": sorted(hints),
            "evidence": "; ".join(evidence_parts) if evidence_parts else "no asset reference or source path hint found",
            "hypothesis": hypothesis,
        }
        rec.pop("_tokens", None)

    # ------------------------------------------------------------------
    # 6. Summaries and JSON inventory
    # ------------------------------------------------------------------
    ufonts = [r for r in font_records if r["type"] == "ufont"]
    raw_ttfs = [r for r in font_records if r["source"] == "pak" and r["type"] in ("ttf", "otf")]
    loose_fonts = [r for r in font_records if r["source"] == "loose"]
    parse_ok = sum(1 for r in font_records if r["fonttools"] and r["fonttools"]["parse_ok"])
    ft_ok = sum(1 for r in font_records if r["freetype"] and r["freetype"]["load_ok"])
    render_ok = sum(1 for r in font_records if r["freetype"] and r["freetype"]["render_test"] == "ok")
    conversion_status_counts = dict(collections.Counter(r["conversion"]["status"] for r in font_records))
    ufont_conv_matches = []
    # Compare converted .ufont font_data sha256 against raw pak .ttf sha256 (byte-identical evidence).
    raw_ttf_by_sha = collections.defaultdict(list)
    for r in raw_ttfs:
        raw_ttf_by_sha[r["sha256"]["font_data"]].append(r["container_path"])
    for r in ufonts:
        sha = r["sha256"]["font_data"]
        if sha in raw_ttf_by_sha:
            ufont_conv_matches.append({
                "ufont_path": r["container_path"],
                "converted_sha256": sha,
                "matching_raw_ttf_paths": sorted(raw_ttf_by_sha[sha]),
            })
    sfnt_type_counts = dict(collections.Counter(
        (r["fonttools"] or {}).get("sfnt_type") or "unknown" for r in font_records))
    outline_format_counts = dict(collections.Counter(
        (r["fonttools"] or {}).get("outline_format") or "unknown" for r in font_records))

    ufont_wrapper_summary = {
        "format": "UE5 UFontFace FFontFaceData serialization: int32 Data length N + N bytes TTF/OTF sfnt Data + PreprocessedFontGeometries array (array count 0 = 4 zero bytes for 22 files; 10 files carry 1 preprocessed geometry used by Unreal for faster glyph rendering)",
        "description": "All 32 pak .ufont payloads parse as a complete FFontFaceData structure that consumes every payload byte. Extracting only the N-byte sfnt Data field (bytes 4..4+N) yields a complete TTF/OTF font for every .ufont; the trailing PreprocessedFontGeometries array is derived rendering geometry, not part of the font file.",
        "files_checked": len(ufonts),
        "wrapper_valid_count": sum(1 for r in ufonts if r["conversion"]["wrapper"]["wrapper_valid"]),
        "preprocessed_geometries_empty_count": sum(1 for r in ufonts if r["conversion"]["wrapper"]["preprocessed_geometries"]["count"] == 0),
        "preprocessed_geometries_present_count": sum(1 for r in ufonts if (r["conversion"]["wrapper"]["preprocessed_geometries"]["count"] or 0) > 0),
        "total_preprocessed_glyphs": sum(r["conversion"]["wrapper"]["preprocessed_geometries"]["total_glyphs"] or 0 for r in ufonts),
        "total_preprocessed_contour_data_bytes": sum(r["conversion"]["wrapper"]["preprocessed_geometries"]["total_contour_data_bytes"] or 0 for r in ufonts),
        "total_preprocessed_coordinate_data_shorts": sum(r["conversion"]["wrapper"]["preprocessed_geometries"]["total_coordinate_data_shorts"] or 0 for r in ufonts),
        "converted_font_data_magic_counts": dict(collections.Counter(
            r["conversion"]["wrapper"]["font_data_magic_hex"] for r in ufonts)),
        "converted_matches_raw_pak_ttf_sha256": ufont_conv_matches,
    }

    inventory = {
        "schema_version": SCHEMA_VERSION,
        "task": TASK_ID,
        "generator": "tools/fonts/font_inventory.py",
        "analyzer": {
            "python": sys.version.split()[0],
            "fontTools": fontTools.version,
            "freetype_py": ".".join(str(x) for x in freetype.version()),
            "oodle_dll_name": oodle.path.name,
            "oodle_dll_sha256": oodle.dll_sha256,
        },
        "paths": {
            "original_root": str(original_root),
            "extraction_dir": str(out_dir),
            "inventory": rel_posix(inventory_path, repo_root) if inventory_path.resolve().is_relative_to(repo_root.resolve()) else str(inventory_path),
        },
        "summary": {
            "font_files_total": len(font_records),
            "font_files_by_source": {
                "pak_ufont": len(ufonts),
                "pak_ttf_or_otf": len(raw_ttfs),
                "loose": len(loose_fonts),
            },
            "font_related_non_font_files": len(tps_records),
            "unique_font_payloads_by_font_data_sha256": len(by_sha),
            "duplicate_groups": len(duplicates),
            "fonttools_parse_ok": parse_ok,
            "freetype_load_ok": ft_ok,
            "freetype_render_ok": render_ok,
            "conversion_status_counts": conversion_status_counts,
            "sfnt_type_counts": sfnt_type_counts,
            "outline_format_counts": outline_format_counts,
            "ufont_wrapper_valid": ufont_wrapper_summary["wrapper_valid_count"],
            "iostore_sfnt_candidates": {
                k: len(v.get("sfnt_candidates", [])) for k, v in iostore_info.items() if isinstance(v, dict)
            },
            "loose_embedded_sfnt_candidates": len(loose_scan["embedded_sfnt_candidates"]),
        },
        "embedded_font_search": {
            "method": "Scan all container chunks / loose files for sfnt magics (0x00010000, OTTO) with table-directory bounds validation and fontTools parse; direct font extensions (.ttf/.otf/.ttc/.woff/.woff2) parsed separately.",
            "max_scan_bytes_per_loose_file": args.max_scan_bytes,
            "loose_scan": loose_scan,
            "iostore": {k: {
                "utoc": v.get("utoc"),
                "entry_count": v.get("entry_count"),
                "chunks_scanned": v.get("chunks_scanned"),
                "bytes_scanned": v.get("bytes_scanned"),
                "sfnt_candidates": v.get("sfnt_candidates", []),
                "chunk_type_counts": v.get("chunk_type_counts"),
            } for k, v in iostore_info.items() if isinstance(v, dict)},
            "conclusion": "All fonts reside in the legacy pak (32 .ufont, 15 .ttf) plus one loose Roboto-Medium.ttf under Steamworks steam_settings/fonts. No embedded sfnt fonts were found in the shipping executable, other loose files, the 1.31 GB decompressed main IoStore, or the global.utoc InstallManifest chunk.",
        },
        "ufont_format": ufont_wrapper_summary,
        "containers": {
            "pak": {k: v for k, v in pak_extracted_summary.items() if k != "entries"},
            "pak_font_related_entries": pak_extracted_summary["entries"],
            "iostore": iostore_info,
        },
        "composite_fonts": composite_fonts,
        "fonts": font_records,
        "font_related_non_font": tps_records,
        "duplicates": duplicates,
        "notes": [
            "Extracted font binaries live only under the extraction_dir (outside git); this inventory contains metadata, hashes and analysis only.",
            "The .ufont files are cooked UFontFace FFontFaceData payloads: int32 N + N-byte sfnt font + PreprocessedFontGeometries array. All 32 parse completely; the font payload is the first N bytes after the length prefix.",
            "Role labels are limited to what asset references evidence. Font_Main.uasset / Font_Heading.uasset (Content/Bacchus/Gameplay/Font/Composite/), Engine composite fonts (Engine/Content/EngineFonts/), and UINavigation Jupiteroid _Font wrappers are evidence-backed. No asset-name or reference evidence was found for title/numeric roles; fonts without a composite or wrapper reference are marked unreferenced, or byte-identical duplicate of an evidenced font.",
            "The file named MinSans-SemiBold.ufont is reported under its actual asset name; its face asset source hint points at MinSans-SemiBold.otf and its sfnt payload is OpenType CFF (OTTO).",
            "fontTools save/roundtrip is skipped for fonts larger than rewrite_max_bytes to bound memory/time; parse, FreeType load and glyph rendering are still performed for every font.",
        ],
    }

    inventory_path.parent.mkdir(parents=True, exist_ok=True)
    with open(inventory_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(inventory, fh, indent=2, ensure_ascii=True)
        fh.write("\n")

    # Console summary for verification logs.
    print("Summary:")
    print("  font files: %d (pak .ufont=%d, pak .ttf/.otf=%d, loose=%d), tps metadata=%d"
          % (len(font_records), len(ufonts), len(raw_ttfs), len(loose_fonts), len(tps_records)))
    print("  unique font payloads: %d, duplicate groups: %d" % (len(by_sha), len(duplicates)))
    print("  fontTools parse ok: %d/%d; FreeType load ok: %d/%d; render ok: %d/%d"
          % (parse_ok, len(font_records), ft_ok, len(font_records), render_ok, len(font_records)))
    print("  .ufont wrapper valid: %d/%d; converted matches raw pak ttf: %d"
          % (ufont_wrapper_summary["wrapper_valid_count"], len(ufonts), len(ufont_conv_matches)))
    print("  sfnt types: %s; outlines: %s" % (sfnt_type_counts, outline_format_counts))
    print("  IoStore sfnt candidates: %s; loose embedded candidates: %d"
          % ({k: len(v.get("sfnt_candidates", [])) for k, v in iostore_info.items() if isinstance(v, dict)},
             len(loose_scan["embedded_sfnt_candidates"])))
    print("  extraction dir: %s" % out_dir)
    print("  inventory: %s (%d bytes, sha256 %s)"
          % (inventory_path, inventory_path.stat().st_size, sha256_file(inventory_path)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
