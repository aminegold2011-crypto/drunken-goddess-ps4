#!/usr/bin/env python3
"""Clean-room decompression probe for UE5 IoStore (.utoc/.ucas) and Pak (.pak).

What it does
------------
* Parses an IoStore TOC (verified against TOC version 8) and its companion
  .ucas file: header flags, container/encryption GUIDs, compression method
  names, compression block table (per-block offset/sizes/method), chunk table,
  chunk meta hashes, and the FDirectoryIndex (mount point, directories, files,
  string table).
* Parses a version 12 Pak footer, primary index, path-hash index hashes, old
  style directory index, encoded pak entries, and validates every entry's
  duplicated on-disk FPakEntry header.
* Extracts IoStore chunks by index, 12-byte chunk id, or directory-index path,
  and Pak entries by directory-index position or path.
* Optionally decompresses Oodle blocks through a user-supplied Oodle runtime
  DLL (symbol OodleLZ_Decompress) loaded with ctypes.  No proprietary binary
  is shipped with this repository.  Point the tool at an existing DLL with
  --oodle-dll PATH or the DG_OODLE_DLL environment variable.
* Verifies IoStore chunk payloads against the TOC's 20-byte BLAKE3 meta hash
  and Pak stored bytes against the entry's SHA-1 hash in the on-disk header.

Only the Python standard library is required.  If the optional blake3 Python
package is importable it is used for speed; otherwise a small pure-Python
BLAKE3 implementation is used (correct, but slow for whole-archive hashing).

Examples
--------
Probe both containers without any Oodle DLL:

    python tools/ue5/decompress_probe.py probe-iostore <file.utoc>
    python tools/ue5/decompress_probe.py probe-pak <file.pak>

Print every IoStore block row or write full JSON reports:

    python tools/ue5/decompress_probe.py probe-iostore <file.utoc> --blocks --json out.json
    python tools/ue5/decompress_probe.py probe-pak <file.pak> --entries --json out.json

Extract a chunk or file with an existing Oodle runtime DLL:

    python tools/ue5/decompress_probe.py extract-iostore <file.utoc> \
        --path PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0010.uasset \
        --oodle-dll /path/to/oodle-data-shared.dll -o out.uasset
    python tools/ue5/decompress_probe.py extract-pak <file.pak> \
        --path Engine/Config/BaseCompat.ini \
        --oodle-dll /path/to/oodle-data-shared.dll -o BaseCompat.ini

Full hash verification (all chunks/entries may take a while with the
pure-Python BLAKE3 fallback; the pak check also decompresses Oodle entries):

    python tools/ue5/decompress_probe.py probe-iostore <file.utoc> \
        --oodle-dll <dll> --verify-hashes
    python tools/ue5/decompress_probe.py probe-pak <file.pak> \
        --oodle-dll <dll> --verify-hashes

Self-test (pure BLAKE3 against known vectors):

    python tools/ue5/decompress_probe.py self-test
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOL_REL_PATH = "tools/ue5/decompress_probe.py"

IO_TOC_MAGIC = b"-==--==--==--==-"
IO_TOC_HEADER_SIZE = 144
IO_TOC_VERSION_SUPPORTED = 8
IO_TOC_BLOCK_ENTRY_SIZE = 12
IO_CHUNK_ID_SIZE = 12

IO_CONTAINER_FLAG_NAMES = (
    (0x01, "Compressed"),
    (0x02, "Encrypted"),
    (0x04, "Signed"),
    (0x08, "Indexed"),
    (0x10, "OnDemand"),
    (0x20, "Patch"),
)

IO_CHUNK_TYPE_NAMES = {
    1: "ExportBundleData",
    2: "BulkData",
    3: "OptionalBulkData",
    4: "MemoryMappedBulkData",
    5: "ScriptObjects",
    6: "ContainerHeader",
    7: "ExternalFile",
    8: "ShaderCodeLibrary",
    9: "ShaderCode",
    10: "PackageStoreEntry",
    11: "DerivedData",
    12: "EditorDerivedData",
    13: "PackageResource",
}

PAK_MAGIC = 0x5A6F12E1
PAK_FOOTER_SIZE = 221
PAK_VERSION_SUPPORTED = 12
PAK_COMPRESSION_SLOT_COUNT = 5
PAK_COMPRESSION_SLOT_SIZE = 32


class ProbeError(RuntimeError):
    """Raised for malformed input, unsupported features, or failed extraction."""


# ---------------------------------------------------------------------------
# BLAKE3 (20-byte digest default, as used by IoStore chunk meta hashes)
# ---------------------------------------------------------------------------

_B3_IV = (
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
)
_B3_PERM = (2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8)
_B3_CHUNK_START = 1
_B3_CHUNK_END = 2
_B3_PARENT = 4
_B3_ROOT = 8
_M32 = 0xFFFFFFFF

try:  # optional acceleration
    import blake3 as _native_blake3  # type: ignore
except Exception:  # pragma: no cover - depends on environment
    _native_blake3 = None


def blake3_backend() -> str:
    return "python-blake3-native" if _native_blake3 is not None else "pure-python"


def _b3_rotr(x: int, n: int) -> int:
    return ((x >> n) | (x << (32 - n))) & _M32


def _b3_g(s: List[int], a: int, b: int, c: int, d: int, x: int, y: int) -> None:
    s[a] = (s[a] + s[b] + x) & _M32
    s[d] = _b3_rotr(s[d] ^ s[a], 16)
    s[c] = (s[c] + s[d]) & _M32
    s[b] = _b3_rotr(s[b] ^ s[c], 12)
    s[a] = (s[a] + s[b] + y) & _M32
    s[d] = _b3_rotr(s[d] ^ s[a], 8)
    s[c] = (s[c] + s[d]) & _M32
    s[b] = _b3_rotr(s[b] ^ s[c], 7)


def _b3_compress(cv: Sequence[int], block_words: Sequence[int], counter: int,
                 block_len: int, flags: int) -> List[int]:
    s = [
        cv[0], cv[1], cv[2], cv[3], cv[4], cv[5], cv[6], cv[7],
        _B3_IV[0], _B3_IV[1], _B3_IV[2], _B3_IV[3],
        counter & _M32, (counter >> 32) & _M32, block_len, flags,
    ]
    m = list(block_words)
    for r in range(7):
        _b3_g(s, 0, 4, 8, 12, m[0], m[1])
        _b3_g(s, 1, 5, 9, 13, m[2], m[3])
        _b3_g(s, 2, 6, 10, 14, m[4], m[5])
        _b3_g(s, 3, 7, 11, 15, m[6], m[7])
        _b3_g(s, 0, 5, 10, 15, m[8], m[9])
        _b3_g(s, 1, 6, 11, 12, m[10], m[11])
        _b3_g(s, 2, 7, 8, 13, m[12], m[13])
        _b3_g(s, 3, 4, 9, 14, m[14], m[15])
        if r < 6:
            m = [m[i] for i in _B3_PERM]
    out = [(s[i] ^ s[i + 8]) & _M32 for i in range(8)]
    out += [(s[i + 8] ^ cv[i]) & _M32 for i in range(8)]
    return out


def _b3_words(block: bytes) -> List[int]:
    if len(block) < 64:
        block = block + b"\x00" * (64 - len(block))
    return list(struct.unpack("<16I", block))


def _b3_chunk_blocks(data: bytes) -> List[Tuple[bytes, int]]:
    n = len(data)
    if n == 0:
        return [(b"", _B3_CHUNK_START | _B3_CHUNK_END)]
    blocks: List[Tuple[bytes, int]] = []
    pos = 0
    first = True
    while pos < n:
        blk = data[pos:pos + 64]
        flags = 0
        if first:
            flags |= _B3_CHUNK_START
            first = False
        if pos + 64 >= n:
            flags |= _B3_CHUNK_END
        blocks.append((blk, flags))
        pos += 64
    return blocks


def _b3_chunk_cv(data: bytes, counter: int) -> List[int]:
    cv = list(_B3_IV)
    for blk, flags in _b3_chunk_blocks(data):
        cv = _b3_compress(cv, _b3_words(blk), counter, len(blk), flags)[:8]
    return cv


def _b3_chunk_root(data: bytes, outlen: int) -> bytes:
    cv = list(_B3_IV)
    blocks = _b3_chunk_blocks(data)
    for i, (blk, flags) in enumerate(blocks):
        last = (i == len(blocks) - 1)
        out = _b3_compress(cv, _b3_words(blk), 0, len(blk),
                           flags | (_B3_ROOT if last else 0))
        if last:
            return struct.pack("<16I", *out)[:outlen]
        cv = out[:8]
    raise AssertionError("unreachable")


def _b3_parent_cv(left: Sequence[int], right: Sequence[int]) -> List[int]:
    return _b3_compress(_B3_IV, list(left) + list(right), 0, 64, _B3_PARENT)[:8]


def _b3_parent_root(left: Sequence[int], right: Sequence[int], outlen: int) -> bytes:
    out = _b3_compress(_B3_IV, list(left) + list(right), 0, 64, _B3_PARENT | _B3_ROOT)
    return struct.pack("<16I", *out)[:outlen]


def _b3_subtree_cv(chunks: Sequence[bytes], base: int = 0) -> List[int]:
    n = len(chunks)
    if n == 1:
        return _b3_chunk_cv(chunks[0], base)
    left = 1 << ((n - 1).bit_length() - 1)
    return _b3_parent_cv(_b3_subtree_cv(chunks[:left], base),
                         _b3_subtree_cv(chunks[left:], base + left))


def blake3_pure(data: bytes, outlen: int = 20) -> bytes:
    if len(data) <= 1024:
        return _b3_chunk_root(data, outlen)
    chunks = [data[i:i + 1024] for i in range(0, len(data), 1024)]
    n = len(chunks)
    left = 1 << ((n - 1).bit_length() - 1)
    return _b3_parent_root(_b3_subtree_cv(chunks[:left], 0),
                           _b3_subtree_cv(chunks[left:], left), outlen)


def blake3_20(data: bytes) -> bytes:
    if _native_blake3 is not None:
        return _native_blake3.blake3(data).digest(20)
    return blake3_pure(data, 20)


# ---------------------------------------------------------------------------
# Oodle runtime (user supplied) and generic helpers
# ---------------------------------------------------------------------------

class OodleRuntime:
    """ctypes wrapper around a user-supplied Oodle runtime DLL."""

    def __init__(self, dll_path: Optional[str] = None) -> None:
        path_str = dll_path or os.environ.get("DG_OODLE_DLL")
        if not path_str:
            raise ProbeError(
                "compressed data needs an Oodle runtime, but no DLL was supplied. "
                "Pass --oodle-dll PATH or set DG_OODLE_DLL. This tool does not "
                "redistribute Oodle binaries."
            )
        path = Path(path_str)
        if not path.is_file():
            raise ProbeError(f"Oodle runtime DLL not found: {path}")
        try:
            lib = ctypes.CDLL(str(path))
        except OSError as exc:
            raise ProbeError(f"could not load Oodle runtime {path}: {exc}") from exc
        try:
            fn = lib.OodleLZ_Decompress
        except AttributeError as exc:
            raise ProbeError(
                f"{path} does not export OodleLZ_Decompress; a full Oodle runtime "
                "(not just an OodleCore stub) is required"
            ) from exc
        fn.restype = ctypes.c_ssize_t
        fn.argtypes = [
            ctypes.c_void_p,  # src
            ctypes.c_ssize_t,  # srcSize
            ctypes.c_void_p,  # dst
            ctypes.c_ssize_t,  # dstSize
            ctypes.c_int,  # fuzzSafe
            ctypes.c_int,  # checkCRC
            ctypes.c_int,  # verbosity
            ctypes.c_void_p,  # decBufBase
            ctypes.c_ssize_t,  # decBufSize
            ctypes.c_void_p,  # fpCallback
            ctypes.c_void_p,  # userData
            ctypes.c_void_p,  # decoderMem
            ctypes.c_ssize_t,  # decoderMemSize
            ctypes.c_int,  # threadPhase
        ]
        self._fn = fn
        self.path = str(path)

    def decompress(self, src: bytes, raw_len: int) -> bytes:
        if raw_len == 0:
            return b""
        out = ctypes.create_string_buffer(raw_len)
        ret = self._fn(
            src, len(src), out, raw_len,
            1, 0, 0, None, 0, None, None, None, 0, 3,
        )
        if ret != raw_len:
            raise ProbeError(
                f"OodleLZ_Decompress failed: returned {ret}, expected {raw_len} "
                f"uncompressed bytes from {len(src)} compressed bytes"
            )
        return out.raw[:ret]


def _u16(buf: bytes, off: int) -> int:
    return struct.unpack_from("<H", buf, off)[0]


def _u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def _i32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<i", buf, off)[0]


def _u64(buf: bytes, off: int) -> int:
    return struct.unpack_from("<Q", buf, off)[0]


def _require(buf: bytes, off: int, size: int, what: str) -> None:
    if off < 0 or size < 0 or off + size > len(buf):
        raise ProbeError(
            f"{what}: need bytes [{off}:{off + size}] but buffer is {len(buf)} bytes"
        )


def read_fstring(buf: bytes, pos: int, what: str = "FString") -> Tuple[str, int]:
    """Read an Unreal FString (positive length ANSI/UTF-8 incl NUL, negative UTF-16)."""
    _require(buf, pos, 4, what + " length")
    n = _i32(buf, pos)
    pos += 4
    if n == 0:
        return "", pos
    if n > 0:
        _require(buf, pos, n, what + " ansi body")
        raw = buf[pos:pos + n]
        pos += n
        if raw.endswith(b"\x00"):
            raw = raw[:-1]
        return raw.decode("utf-8", "replace"), pos
    units = -n
    nbytes = units * 2
    _require(buf, pos, nbytes, what + " utf16 body")
    raw = buf[pos:pos + nbytes]
    pos += nbytes
    if raw.endswith(b"\x00\x00"):
        raw = raw[:-2]
    return raw.decode("utf-16-le", "replace"), pos


def normalize_rel_path(path: str) -> str:
    p = path.replace("\\", "/")
    while p.startswith("../"):
        p = p[3:]
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def _io_flag_names(flags: int) -> List[str]:
    return [name for bit, name in IO_CONTAINER_FLAG_NAMES if flags & bit]


def _chunk_type_name(t: int) -> str:
    return IO_CHUNK_TYPE_NAMES.get(t, f"Unknown({t})")


def _be40(buf: bytes, off: int) -> int:
    return int.from_bytes(buf[off:off + 5], "big")


# ---------------------------------------------------------------------------
# IoStore container
# ---------------------------------------------------------------------------

@dataclass
class IoBlock:
    index: int
    offset: int
    compressed_size: int
    uncompressed_size: int
    method_index: int
    method: str  # "stored" for index 0, otherwise the method label


@dataclass
class IoChunk:
    index: int
    chunk_id: bytes
    chunk_hash: bytes
    chunk_index_field: int
    reserved: int
    chunk_type: int
    chunk_type_name: str
    offset: int
    length: int
    meta_hash: bytes
    meta_flags: int


class IoStoreContainer:
    """Parser/extractor for an IoStore .utoc + .ucas pair (TOC version 8)."""

    def __init__(self, utoc_path: str, ucas_path: Optional[str] = None,
                 oodle_dll: Optional[str] = None) -> None:
        self.utoc_path = Path(utoc_path)
        if not self.utoc_path.is_file():
            raise ProbeError(f"utoc not found: {self.utoc_path}")
        self.toc_raw = self.utoc_path.read_bytes()
        toc = self.toc_raw
        _require(toc, 0, IO_TOC_HEADER_SIZE, "IoStore TOC header")
        if toc[:16] != IO_TOC_MAGIC:
            raise ProbeError(
                f"bad IoStore TOC magic {toc[:16]!r}; expected {IO_TOC_MAGIC!r}"
            )
        version = toc[16]
        if version != IO_TOC_VERSION_SUPPORTED:
            raise ProbeError(
                f"unsupported IoStore TOC version {version}; this probe is "
                f"verified for TOC version {IO_TOC_VERSION_SUPPORTED} only"
            )
        header_size = _u32(toc, 0x14)
        if header_size < IO_TOC_HEADER_SIZE or header_size > len(toc):
            raise ProbeError(f"invalid TocHeaderSize {header_size} (file size {len(toc)})")
        entry_count = _u32(toc, 0x18)
        block_count = _u32(toc, 0x1C)
        block_entry_size = _u32(toc, 0x20)
        method_count = _u32(toc, 0x24)
        method_name_len = _u32(toc, 0x28)
        block_size = _u32(toc, 0x2C)
        directory_index_size = _u32(toc, 0x30)
        partition_count = _u32(toc, 0x34)
        container_id = toc[0x38:0x40]
        encryption_key_guid = toc[0x40:0x50]
        container_flags = toc[0x50]
        encryption_method = toc[0x51]
        reserved4 = _u16(toc, 0x52)
        seeds_count = _u32(toc, 0x54)
        partition_size = _u64(toc, 0x58)
        chunks_without_count = _u32(toc, 0x60)
        if block_entry_size != IO_TOC_BLOCK_ENTRY_SIZE:
            raise ProbeError(
                f"unexpected TocCompressedBlockEntrySize {block_entry_size}; "
                f"expected {IO_TOC_BLOCK_ENTRY_SIZE}"
            )
        if block_size == 0:
            raise ProbeError("TocCompressionBlockSize is zero")

        sections: Dict[str, Any] = {
            "header": {"start": 0, "end": header_size},
        }

        # Chunk IDs (12 bytes each).
        pos = header_size
        _require(toc, pos, entry_count * IO_CHUNK_ID_SIZE, "chunk id table")
        sections["chunk_ids"] = {"start": pos, "end": pos + entry_count * 12}
        raw_cids = toc[pos:pos + entry_count * 12]
        pos += entry_count * 12

        # Chunk offset/length table (5-byte big-endian offset + 5-byte length).
        _require(toc, pos, entry_count * 10, "chunk offset/length table")
        sections["chunk_offsets"] = {"start": pos, "end": pos + entry_count * 10}
        chunk_offsets: List[int] = []
        chunk_lengths: List[int] = []
        for i in range(entry_count):
            offlen = toc[pos + i * 10:pos + (i + 1) * 10]
            chunk_offsets.append(_be40(offlen, 0))
            chunk_lengths.append(_be40(offlen, 5))
        pos += entry_count * 10

        # Perfect hash seeds and overflow indices.
        seeds: List[int] = []
        overflow_indices: List[int] = []
        if seeds_count:
            _require(toc, pos, seeds_count * 4, "perfect hash seeds")
            sections["perfect_hash_seeds"] = {"start": pos, "end": pos + seeds_count * 4}
            seeds = list(struct.unpack_from(f"<{seeds_count}i", toc, pos))
            pos += seeds_count * 4
        if chunks_without_count:
            _require(toc, pos, chunks_without_count * 4, "chunks without perfect hash")
            sections["chunks_without_perfect_hash"] = {
                "start": pos, "end": pos + chunks_without_count * 4,
            }
            overflow_indices = list(
                struct.unpack_from(f"<{chunks_without_count}i", toc, pos)
            )
            pos += chunks_without_count * 4

        # Compression block table (12 bytes per block).
        _require(toc, pos, block_count * 12, "compression block table")
        blocks_start = pos
        sections["compression_blocks"] = {"start": blocks_start, "end": pos + block_count * 12}
        raw_blocks = toc[pos:pos + block_count * 12]
        pos += block_count * 12
        parsed_blocks: List[Tuple[int, int, int, int]] = []
        for i in range(block_count):
            v64, v32 = struct.unpack_from("<QI", raw_blocks, i * 12)
            b_off = v64 & 0xFFFFFFFFFF
            b_csize = (v64 >> 40) & 0xFFFFFF
            b_usize = v32 & 0xFFFFFF
            b_midx = (v32 >> 24) & 0xFF
            parsed_blocks.append((b_off, b_csize, b_usize, b_midx))

        # Compression method names (fixed-size NUL-padded ASCII slots).
        method_names_size = method_count * method_name_len
        _require(toc, pos, method_names_size, "compression method names")
        methods_start = pos
        sections["compression_methods"] = {
            "start": methods_start, "end": methods_start + method_names_size,
        }
        raw_method_names = toc[pos:pos + method_names_size]
        pos += method_names_size
        method_names: List[str] = []
        for i in range(method_count):
            slot = raw_method_names[i * method_name_len:(i + 1) * method_name_len]
            method_names.append(slot.split(b"\x00", 1)[0].decode("ascii", "replace"))

        def method_label(midx: int) -> str:
            if midx == 0:
                return "stored"
            if 1 <= midx <= len(method_names) and method_names[midx - 1]:
                return method_names[midx - 1]
            return f"Unknown({midx})"

        # Optional signatures / patch flags (not present in this game's TOCs).
        if container_flags & 0x04:  # Signed
            _require(toc, pos, 4, "signed section hash size")
            hash_size = _i32(toc, pos)
            pos += 4
            skip = hash_size * 2 + 20 * block_count
            if version >= 12 and (container_flags & 0x02):
                skip += hash_size
            _require(toc, pos, skip, "signed section bodies")
            pos += skip
        if version >= 11 and (container_flags & 0x20):  # Patch
            _require(toc, pos, entry_count, "patch flags")
            pos += entry_count

        # Directory index buffer.
        has_directory_index = bool(container_flags & 0x08) and directory_index_size > 0
        directory_raw = b""
        if has_directory_index:
            _require(toc, pos, directory_index_size, "directory index")
            sections["directory_index"] = {
                "start": pos, "end": pos + directory_index_size,
            }
            directory_raw = toc[pos:pos + directory_index_size]
            pos += directory_index_size

        # Chunk meta entries (TOC v8: 20-byte BLAKE3 hash + 1 flags + 3 pad = 24).
        meta_entry_size = 24 if version >= 8 else 21
        _require(toc, pos, entry_count * meta_entry_size, "chunk meta table")
        meta_start = pos
        sections["chunk_meta"] = {"start": meta_start, "end": pos + entry_count * meta_entry_size}
        meta_hashes: List[bytes] = []
        meta_flags: List[int] = []
        for i in range(entry_count):
            rec = toc[pos + i * meta_entry_size:pos + (i + 1) * meta_entry_size]
            meta_hashes.append(rec[:20])
            meta_flags.append(rec[20])
        pos += entry_count * meta_entry_size
        if pos != len(toc):
            raise ProbeError(
                f"IoStore TOC parse ended at byte {pos}, file is {len(toc)} bytes "
                f"({len(toc) - pos} trailing bytes)"
            )

        # Companion .ucas.
        if ucas_path is None:
            self.ucas_path = self.utoc_path.with_suffix(".ucas")
        else:
            self.ucas_path = Path(ucas_path)
        if not self.ucas_path.is_file():
            raise ProbeError(f"ucas not found: {self.ucas_path}")
        self.ucas_size = self.ucas_path.stat().st_size

        # Build chunk/block objects and validate bounds.
        self.header = {
            "version": version,
            "reserved0": toc[17],
            "reserved1": _u16(toc, 18),
            "header_size": header_size,
            "entry_count": entry_count,
            "compression_block_entry_count": block_count,
            "compression_block_entry_size": block_entry_size,
            "compression_method_name_count": method_count,
            "compression_method_name_length": method_name_len,
            "compression_block_size": block_size,
            "directory_index_size": directory_index_size,
            "partition_count": partition_count,
            "container_id": container_id.hex(),
            "encryption_key_guid": encryption_key_guid.hex(),
            "container_flags": container_flags,
            "container_flags_hex": f"0x{container_flags:02x}",
            "container_flag_names": _io_flag_names(container_flags),
            "encrypted_flag": bool(container_flags & 0x02),
            "encryption_method": encryption_method,
            "reserved4": reserved4,
            "perfect_hash_seeds_count": seeds_count,
            "partition_size": partition_size,
            "chunks_without_perfect_hash_count": chunks_without_count,
            "header_hex": toc[:header_size].hex(),
        }
        self.sections = sections
        self.block_table_offset = blocks_start
        self.raw_blocks = raw_blocks
        self.method_names = method_names
        self.raw_method_names = raw_method_names
        self.compression_methods = [
            {"index": 0, "name": None, "label": "stored"},
        ] + [
            {
                "index": i + 1,
                "name": name or None,
                "label": name if name else f"Unknown({i + 1})",
            }
            for i, name in enumerate(method_names)
        ]
        self.blocks: List[IoBlock] = []
        for i, (b_off, b_csize, b_usize, b_midx) in enumerate(parsed_blocks):
            if b_off + b_csize > self.ucas_size:
                raise ProbeError(
                    f"block {i} out of bounds: offset {b_off} + compressed size "
                    f"{b_csize} > ucas size {self.ucas_size}"
                )
            if b_usize == 0 or b_usize > block_size:
                raise ProbeError(f"block {i} invalid uncompressed size {b_usize}")
            self.blocks.append(IoBlock(
                index=i, offset=b_off, compressed_size=b_csize,
                uncompressed_size=b_usize, method_index=b_midx,
                method=method_label(b_midx),
            ))

        # Chunks.
        self.chunks: List[IoChunk] = []
        for i in range(entry_count):
            cid = raw_cids[i * 12:(i + 1) * 12]
            ctype = cid[11]
            self.chunks.append(IoChunk(
                index=i,
                chunk_id=cid,
                chunk_hash=cid[:8],
                chunk_index_field=int.from_bytes(cid[8:10], "big"),
                reserved=cid[10],
                chunk_type=ctype,
                chunk_type_name=_chunk_type_name(ctype),
                offset=chunk_offsets[i],
                length=chunk_lengths[i],
                meta_hash=meta_hashes[i],
                meta_flags=meta_flags[i],
            ))

        # Directory index.
        self.directory_index: Optional[Dict[str, Any]] = None
        self.file_entries: List[Dict[str, Any]] = []
        self._path_lookup: Dict[str, Dict[str, Any]] = {}
        self._path_lookup_lower: Dict[str, Dict[str, Any]] = {}
        if directory_raw:
            self.directory_index = self._parse_directory_index(directory_raw)
            for entry in self.directory_index["entries"]:
                if not (0 <= entry["chunk_index"] < entry_count):
                    raise ProbeError(
                        "directory index references chunk index "
                        f"{entry['chunk_index']} outside 0..{entry_count - 1}"
                    )
                self.file_entries.append(entry)
                self._path_lookup.setdefault(entry["normalized_path"], entry)
                self._path_lookup_lower.setdefault(entry["normalized_path"].lower(), entry)

        self.oodle_dll = oodle_dll
        self._oodle: Optional[OodleRuntime] = None

    def _get_oodle(self) -> OodleRuntime:
        if self._oodle is None:
            self._oodle = OodleRuntime(self.oodle_dll)
        return self._oodle

    @staticmethod
    def _parse_directory_index(raw: bytes) -> Dict[str, Any]:
        pos = 0
        mount_point, pos = read_fstring(raw, pos, "directory-index mount point")
        _require(raw, pos, 4, "directory count")
        dir_count = _u32(raw, pos)
        pos += 4
        _require(raw, pos, dir_count * 16, "directory entries")
        dirs = [struct.unpack_from("<4I", raw, pos + i * 16) for i in range(dir_count)]
        pos += dir_count * 16
        _require(raw, pos, 4, "file count")
        file_count = _u32(raw, pos)
        pos += 4
        _require(raw, pos, file_count * 12, "file entries")
        files = [struct.unpack_from("<3I", raw, pos + i * 12) for i in range(file_count)]
        pos += file_count * 12
        _require(raw, pos, 4, "string count")
        string_count = _u32(raw, pos)
        pos += 4
        strings: List[str] = []
        for i in range(string_count):
            s, pos = read_fstring(raw, pos, f"directory-index string[{i}]")
            strings.append(s)
        if pos != len(raw):
            raise ProbeError(
                f"directory index parsed {pos} bytes but buffer is {len(raw)} bytes"
            )

        entries: List[Dict[str, Any]] = []
        visited_dirs: set = set()

        def entry_string(index: int, what: str) -> str:
            if index == 0xFFFFFFFF:
                return ""
            if index >= len(strings):
                raise ProbeError(
                    f"directory index {what} references string {index} >= {len(strings)}"
                )
            return strings[index]

        def walk(di: int, prefix: str) -> None:
            if di >= len(dirs):
                raise ProbeError(f"directory index entry {di} >= {len(dirs)}")
            if di in visited_dirs:
                raise ProbeError(f"directory index cycle at entry {di}")
            visited_dirs.add(di)
            name_idx, first_child, _next_sibling, first_file = dirs[di]
            name = entry_string(name_idx, "directory name")
            cur_prefix = prefix + (name + "/" if name else "")
            fi = first_file
            seen_files: set = set()
            while fi != 0xFFFFFFFF:
                if fi >= len(files):
                    raise ProbeError(f"file index entry {fi} >= {len(files)}")
                if fi in seen_files:
                    raise ProbeError(f"file chain cycle at entry {fi}")
                seen_files.add(fi)
                fname_idx, next_f, user_data = files[fi]
                fname = entry_string(fname_idx, "file name")
                rel_path = cur_prefix + fname
                entries.append({
                    "path": rel_path,
                    "normalized_path": normalize_rel_path(rel_path),
                    "chunk_index": user_data,
                    "file_entry_index": fi,
                })
                fi = next_f
            ci = first_child
            seen_dirs: set = set()
            while ci != 0xFFFFFFFF:
                if ci in seen_dirs:
                    raise ProbeError(f"directory child chain cycle at entry {ci}")
                seen_dirs.add(ci)
                walk(ci, cur_prefix)
                if ci >= len(dirs):
                    raise ProbeError(f"directory index sibling {ci} >= {len(dirs)}")
                ci = dirs[ci][2]

        if dirs:
            walk(0, mount_point)
        return {
            "mount_point": mount_point,
            "directory_entry_count": dir_count,
            "file_entry_count": file_count,
            "string_count": string_count,
            "parsed_size": pos,
            "entries": entries,
        }

    def find_chunk_by_path(self, query: str) -> Dict[str, Any]:
        q = normalize_rel_path(query)
        hit = self._path_lookup.get(q)
        if hit is None:
            hit = self._path_lookup_lower.get(q.lower())
        if hit is None:
            raise ProbeError(
                f"path not found in IoStore directory index: {query!r} "
                f"(normalized {q!r}; {len(self.file_entries)} mapped files)"
            )
        return hit


    def find_chunk_by_chunk_id(self, value: str) -> IoChunk:
        h = re.sub(r"[^0-9a-fA-F]", "", value).lower()
        if len(h) == 24:
            matches = [c for c in self.chunks if c.chunk_id.hex() == h]
        elif len(h) == 16:
            matches = [c for c in self.chunks if c.chunk_hash.hex() == h]
        else:
            raise ProbeError(
                "--chunk-id expects 12 bytes (24 hex chars) or the 8-byte chunk "
                f"hash prefix (16 hex chars); got {value!r}"
            )
        if not matches:
            raise ProbeError(f"no IoStore chunk matches chunk id {value!r}")
        if len(matches) > 1:
            raise ProbeError(
                f"chunk id {value!r} is ambiguous: indices "
                + ", ".join(str(c.index) for c in matches[:10])
            )
        return matches[0]

    # -- stats -------------------------------------------------------------

    def _block_stats(self) -> Dict[str, Any]:
        bs = self.header["compression_block_size"]
        groups: Dict[Tuple[int, str], Dict[str, Any]] = {}
        stored_mismatch = 0
        for b in self.blocks:
            key = (b.method_index, b.method)
            g = groups.get(key)
            if g is None:
                g = {
                    "method_index": b.method_index,
                    "method": b.method,
                    "block_count": 0,
                    "compressed_bytes": 0,
                    "uncompressed_bytes": 0,
                    "offset_min": b.offset,
                    "offset_max": b.offset,
                }
                groups[key] = g
            g["block_count"] += 1
            g["compressed_bytes"] += b.compressed_size
            g["uncompressed_bytes"] += b.uncompressed_size
            g["offset_min"] = min(g["offset_min"], b.offset)
            g["offset_max"] = max(g["offset_max"], b.offset)
            if b.method_index == 0 and b.compressed_size != b.uncompressed_size:
                stored_mismatch += 1
        rows = [groups[k] for k in sorted(groups, key=lambda x: (x[0], x[1]))]

        compressed_total = sum(b.compressed_size for b in self.blocks)
        uncompressed_total = sum(b.uncompressed_size for b in self.blocks)
        prev_end = 0
        gap_count = 0
        gap_bytes = 0
        order_violations = 0
        for b in self.blocks:
            if b.offset < prev_end:
                order_violations += 1
            elif b.offset > prev_end:
                gap_count += 1
                gap_bytes += b.offset - prev_end
            prev_end = max(prev_end, b.offset + b.compressed_size)
        tail_gap = max(0, self.ucas_size - prev_end)
        gap_total = gap_bytes + tail_gap
        return {
            "block_count": len(self.blocks),
            "block_size": bs,
            "ucas_size": self.ucas_size,
            "compressed_bytes_total": compressed_total,
            "uncompressed_bytes_total": uncompressed_total,
            "gap_count": gap_count,
            "inter_block_gap_bytes": gap_bytes,
            "trailing_gap_bytes": tail_gap,
            "gap_bytes_total": gap_total,
            "offset_order_violations": order_violations,
            "stored_size_mismatch_count": stored_mismatch,
            "offset_mod16_zero": sum(1 for b in self.blocks if b.offset % 16 == 0),
            "offset_mod2048_zero": sum(1 for b in self.blocks if b.offset % 2048 == 0),
            "method_rows": rows,
        }

    def _chunk_stats(self) -> Dict[str, Any]:
        bs = self.header["compression_block_size"]
        nblocks = len(self.blocks)
        type_stats: Dict[str, Dict[str, Any]] = {}
        pattern_counts: Dict[str, int] = {}
        meta_flag_counts: Dict[str, int] = {}
        meta_flag_mismatches: List[int] = []
        unaligned_offsets = 0
        empty_chunks = 0
        nonzero_index_field = 0
        nonzero_reserved_byte = 0
        referenced = {e["chunk_index"] for e in self.file_entries}

        for c in self.chunks:
            ts = type_stats.get(c.chunk_type_name)
            if ts is None:
                ts = {
                    "chunk_type": c.chunk_type,
                    "chunk_type_name": c.chunk_type_name,
                    "count": 0,
                    "payload_bytes": 0,
                    "referenced_by_directory_index": 0,
                }
                type_stats[c.chunk_type_name] = ts
            ts["count"] += 1
            ts["payload_bytes"] += c.length
            if c.index in referenced:
                ts["referenced_by_directory_index"] += 1

            mkey = str(c.meta_flags)
            meta_flag_counts[mkey] = meta_flag_counts.get(mkey, 0) + 1
            if c.chunk_index_field:
                nonzero_index_field += 1
            if c.reserved:
                nonzero_reserved_byte += 1

            if c.length == 0:
                empty_chunks += 1
                pattern = "empty"
                any_compressed = False
            else:
                if c.offset % bs != 0:
                    unaligned_offsets += 1
                first = c.offset // bs
                last = (c.offset + c.length - 1) // bs
                if last >= nblocks:
                    raise ProbeError(
                        f"chunk {c.index} block range {first}..{last} exceeds "
                        f"block table size {nblocks}"
                    )
                mids = {self.blocks[j].method_index for j in range(first, last + 1)}
                any_compressed = any(m != 0 for m in mids)
                if all(m == 0 for m in mids):
                    pattern = "stored"
                elif 0 not in mids:
                    pattern = "compressed"
                else:
                    pattern = "mixed"
            pattern_counts[pattern] = pattern_counts.get(pattern, 0) + 1
            meta_compressed = bool(c.meta_flags & 0x01)
            if meta_compressed != any_compressed:
                meta_flag_mismatches.append(c.index)

        # Directory index summary.
        extensions: Dict[str, int] = {}
        suffix_counts: Dict[str, int] = {}
        for e in self.file_entries:
            name = e["normalized_path"].rsplit("/", 1)[-1]
            ext = ("." + name.rsplit(".", 1)[1]).lower() if "." in name else ""
            if ext not in extensions:
                extensions[ext] = 0
            extensions[ext] += 1
            suffix_counts[ext] = suffix_counts.get(ext, 0) + 1
        referenced = {e["chunk_index"] for e in self.file_entries}
        unreferenced_types: Dict[str, int] = {}
        for c in self.chunks:
            if c.index not in referenced:
                unreferenced_types[c.chunk_type_name] = (
                    unreferenced_types.get(c.chunk_type_name, 0) + 1
                )
        dir_summary: Dict[str, Any] = {
            "present": self.directory_index is not None,
            "size": self.header["directory_index_size"],
        }
        if self.directory_index is not None:
            di = self.directory_index
            dir_summary.update({
                "mount_point": di["mount_point"],
                "directory_entry_count": di["directory_entry_count"],
                "file_entry_count": di["file_entry_count"],
                "string_count": di["string_count"],
                "traversed_file_count": len(self.file_entries),
                "mapped_chunk_count": len(referenced),
                "duplicate_chunk_references": len(self.file_entries) - len(referenced),
                "unreferenced_chunk_count": len(self.chunks) - len(referenced),
                "unreferenced_chunk_types": dict(sorted(unreferenced_types.items())),
                "extensions": dict(sorted(extensions.items(), key=lambda kv: (-kv[1], kv[0]))),
                "sample_paths": [e["path"] for e in self.file_entries[:8]],
            })
        else:
            dir_summary.update({
                "traversed_file_count": 0,
                "mapped_chunk_count": 0,
                "unreferenced_chunk_count": len(self.chunks),
                "unreferenced_chunk_types": dict(sorted(unreferenced_types.items())),
                "extensions": {},
                "sample_paths": [],
            })

        return {
            "chunk_count": len(self.chunks),
            "chunk_type_stats": [type_stats[k] for k in sorted(type_stats, key=lambda x: type_stats[x]["chunk_type"])],
            "chunk_block_patterns": dict(sorted(pattern_counts.items())),
            "meta_flag_counts": dict(sorted(meta_flag_counts.items())),
            "meta_flag_mismatch_count": len(meta_flag_mismatches),
            "meta_flag_mismatch_examples": meta_flag_mismatches[:10],
            "unaligned_chunk_offset_count": unaligned_offsets,
            "empty_chunk_count": empty_chunks,
            "nonzero_chunk_index_field_count": nonzero_index_field,
            "nonzero_reserved_byte_count": nonzero_reserved_byte,
            "directory_index": dir_summary,
        }

    @staticmethod
    def _decode_block_raw(raw12: bytes, index: int) -> Dict[str, Any]:
        v64, v32 = struct.unpack_from("<QI", raw12, 0)
        return {
            "index": index,
            "raw_hex": raw12.hex(),
            "offset": v64 & 0xFFFFFFFFFF,
            "compressed_size": (v64 >> 40) & 0xFFFFFF,
            "uncompressed_size": v32 & 0xFFFFFF,
            "method_index": (v32 >> 24) & 0xFF,
        }

    def build_report(self) -> Dict[str, Any]:
        bs = self.header["compression_block_size"]
        block_stats = self._block_stats()
        chunk_stats = self._chunk_stats()

        sample_indices: List[int] = []
        if self.blocks:
            sample_indices.append(0)
            for b in self.blocks:
                if b.method_index != 0:
                    sample_indices.append(b.index)
                    break
            sample_indices.append(self.blocks[-1].index)
        sample_indices = sorted(set(sample_indices))
        block_samples = [
            self._decode_block_raw(self.raw_blocks[i * 12:(i + 1) * 12], i)
            for i in sample_indices
        ]
        for sample in block_samples:
            sample["method"] = (
                "stored" if sample["method_index"] == 0
                else (self.method_names[sample["method_index"] - 1]
                      if 1 <= sample["method_index"] <= len(self.method_names)
                      and self.method_names[sample["method_index"] - 1]
                      else f"Unknown({sample['method_index']})")
            )

        blocks_json = [{
            "index": b.index,
            "offset": b.offset,
            "compressed_size": b.compressed_size,
            "uncompressed_size": b.uncompressed_size,
            "method_index": b.method_index,
            "method": b.method,
        } for b in self.blocks]

        report: Dict[str, Any] = {
            "tool": TOOL_REL_PATH,
            "kind": "iostore",
            "utoc": str(self.utoc_path),
            "ucas": str(self.ucas_path),
            "utoc_size": len(self.toc_raw),
            "ucas_size": self.ucas_size,
            "header": self.header,
            "sections": self.sections,
            "compression_methods": self.compression_methods,
            "compression_method_names_raw_hex": self.raw_method_names.hex(),
            "block_entry_samples": block_samples,
            "block_stats": block_stats,
            "chunk_stats": chunk_stats,
            "encryption": {
                "encrypted_flag_set": bool(self.header["container_flags"] & 0x02),
                "encryption_key_guid": self.header["encryption_key_guid"],
                "encryption_key_guid_all_zero": self.header["encryption_key_guid"] == "00" * 16,
                "encryption_method": self.header["encryption_method"],
            },
            "blocks": blocks_json,
        }
        return report

    # -- extraction --------------------------------------------------------

    def _extract_chunk_fh(self, fh: Any, chunk: IoChunk, verify_hash: bool) -> Dict[str, Any]:
        bs = self.header["compression_block_size"]
        offset = chunk.offset
        length = chunk.length
        data = bytearray()
        if length:
            bi = offset // bs
            in_block = offset % bs
            remaining = length
            while remaining > 0:
                if bi >= len(self.blocks):
                    raise ProbeError(
                        f"chunk {chunk.index}: block index {bi} exceeds block table "
                        f"({len(self.blocks)} blocks)"
                    )
                blk = self.blocks[bi]
                fh.seek(blk.offset)
                raw = fh.read(blk.compressed_size)
                if len(raw) != blk.compressed_size:
                    raise ProbeError(
                        f"block {bi}: short read ({len(raw)} of {blk.compressed_size} bytes)"
                    )
                if blk.method_index == 0:
                    if blk.compressed_size != blk.uncompressed_size:
                        raise ProbeError(
                            f"block {bi}: stored block has compressed size "
                            f"{blk.compressed_size} != uncompressed size "
                            f"{blk.uncompressed_size}"
                        )
                    plain = raw
                elif blk.method.lower() == "oodle":
                    plain = self._get_oodle().decompress(raw, blk.uncompressed_size)
                else:
                    raise ProbeError(
                        f"block {bi}: unsupported compression method {blk.method!r} "
                        f"(index {blk.method_index})"
                    )
                if len(plain) != blk.uncompressed_size:
                    raise ProbeError(
                        f"block {bi}: decompressed {len(plain)} bytes, expected "
                        f"{blk.uncompressed_size}"
                    )
                if in_block >= len(plain):
                    raise ProbeError(
                        f"chunk {chunk.index}: block {bi} has no data at in-block "
                        f"offset {in_block} (size {len(plain)})"
                    )
                take = min(remaining, len(plain) - in_block)
                data.extend(plain[in_block:in_block + take])
                remaining -= take
                bi += 1
                in_block = 0
        payload = bytes(data)
        if len(payload) != length:
            raise ProbeError(
                f"chunk {chunk.index}: extracted {len(payload)} bytes, expected {length}"
            )
        if length:
            first_block = offset // bs
            last_block = (offset + length - 1) // bs
            block_methods = sorted({
                self.blocks[j].method for j in range(first_block, last_block + 1)
            })
            blocks_used = [first_block, last_block]
        else:
            first_block = last_block = None
            block_methods = []
            blocks_used = []
        computed = blake3_20(payload) if verify_hash else None
        meta_hex = chunk.meta_hash.hex()
        computed_hex = computed.hex() if computed is not None else None
        hash_ok = (computed == chunk.meta_hash) if verify_hash else None
        return {
            "index": chunk.index,
            "chunk_id": chunk.chunk_id.hex(),
            "chunk_type": chunk.chunk_type,
            "chunk_type_name": chunk.chunk_type_name,
            "length": length,
            "blocks": blocks_used,
            "block_methods": block_methods,
            "data": payload,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "blake3_20": computed_hex,
            "meta_hash": meta_hex,
            "hash_ok": hash_ok,
            "hash_backend": blake3_backend() if verify_hash else None,
        }

    def extract_chunk(self, index: int, verify_hash: bool = True) -> Dict[str, Any]:
        if not (0 <= index < len(self.chunks)):
            raise ProbeError(
                f"chunk index {index} out of range 0..{len(self.chunks) - 1}"
            )
        chunk = self.chunks[index]
        with open(self.ucas_path, "rb") as fh:
            return self._extract_chunk_fh(fh, chunk, verify_hash)

    def verify_hashes(self, max_chunks: int = 0) -> Dict[str, Any]:
        total = len(self.chunks)
        count = total if max_chunks <= 0 else min(total, max_chunks)
        mode = "all" if count == total else f"first {count}"
        verified = 0
        failures: List[Dict[str, Any]] = []
        with open(self.ucas_path, "rb") as fh:
            for chunk in self.chunks[:count]:
                res = self._extract_chunk_fh(fh, chunk, True)
                if res["hash_ok"]:
                    verified += 1
                else:
                    failures.append({
                        "index": chunk.index,
                        "chunk_id": chunk.chunk_id.hex(),
                        "expected": res["meta_hash"],
                        "computed": res["blake3_20"],
                    })
        return {
            "mode": mode,
            "requested": count,
            "verified": verified,
            "mismatch": len(failures),
            "backend": blake3_backend(),
            "failures": failures[:20],
        }


# ---------------------------------------------------------------------------
# IoStore human-readable report
# ---------------------------------------------------------------------------

def _fmt_section_map(sections: Dict[str, Dict[str, int]]) -> str:
    parts = []
    for name, span in sections.items():
        parts.append(f"{name}[0x{span['start']:x}:0x{span['end']:x}]")
    return " ".join(parts)


def print_iostore_report(rep: Dict[str, Any],
                         verification: Optional[Dict[str, Any]] = None) -> None:
    h = rep["header"]
    print("== IoStore probe ==")
    print(f"utoc: {rep['utoc']} ({rep['utoc_size']} bytes)")
    print(f"ucas: {rep['ucas']} ({rep['ucas_size']} bytes)")
    print(
        "header: version={version} header_size={header_size} entries={entry_count} "
        "blocks={compression_block_entry_count} block_entry_size={compression_block_entry_size} "
        "block_size={compression_block_size} method_names={compression_method_name_count}x"
        "{compression_method_name_length} dir_index_size={directory_index_size} "
        "partition_count={partition_count} partition_size=0x{psize:x} seeds={perfect_hash_seeds_count} "
        "chunks_without_perfect_hash={chunks_without_perfect_hash_count}".format(
            psize=h["partition_size"], **h
        )
    )
    print(
        f"container_id={h['container_id']} encryption_key_guid={h['encryption_key_guid']} "
        f"container_flags={h['container_flags_hex']} [{', '.join(h['container_flag_names'])}] "
        f"encrypted_flag={h['encrypted_flag']} encryption_method={h['encryption_method']}"
    )
    print(f"header_hex={h['header_hex']}")
    methods = "; ".join(
        f"{m['index']}={m['label']}" for m in rep["compression_methods"]
    )
    print(f"compression_methods: {methods}")
    print(f"compression_method_names_raw_hex={rep['compression_method_names_raw_hex']}")
    print(f"sections: {_fmt_section_map(rep['sections'])}")
    for sample in rep["block_entry_samples"]:
        print(
            "block_entry_sample[{index}]: raw={raw_hex} -> offset={offset} "
            "compressed_size={compressed_size} uncompressed_size={uncompressed_size} "
            "method_index={method_index} ({method})".format(**sample)
        )

    bs = rep["block_stats"]
    print(
        f"blocks: count={bs['block_count']} compressed_bytes={bs['compressed_bytes_total']} "
        f"uncompressed_bytes={bs['uncompressed_bytes_total']} gaps={bs['gap_bytes_total']} B "
        f"(inter_block={bs['inter_block_gap_bytes']} trailing={bs['trailing_gap_bytes']}) "
        f"order_violations={bs['offset_order_violations']} "
        f"stored_size_mismatch={bs['stored_size_mismatch_count']} "
        f"offset_mod16_zero={bs['offset_mod16_zero']}/{bs['block_count']} "
        f"offset_mod2048_zero={bs['offset_mod2048_zero']}/{bs['block_count']}"
    )
    for row in bs["method_rows"]:
        print(
            f"  method[{row['method_index']}]={row['method']}: blocks={row['block_count']} "
            f"stored_bytes={row['compressed_bytes']} raw_bytes={row['uncompressed_bytes']}"
        )

    cs = rep["chunk_stats"]
    print(
        f"chunks: count={cs['chunk_count']} block_patterns={cs['chunk_block_patterns']} "
        f"meta_flags={cs['meta_flag_counts']} "
        f"meta_flag_mismatches={cs['meta_flag_mismatch_count']} "
        f"unaligned_chunk_offsets={cs['unaligned_chunk_offset_count']} "
        f"empty={cs['empty_chunk_count']} "
        f"nonzero_cid_index_field={cs['nonzero_chunk_index_field_count']} "
        f"nonzero_cid_reserved_byte={cs['nonzero_reserved_byte_count']}"
    )
    for ts in cs["chunk_type_stats"]:
        print(
            f"  chunk_type[{ts['chunk_type']}]={ts['chunk_type_name']}: count={ts['count']} "
            f"payload_bytes={ts['payload_bytes']} "
            f"indexed={ts['referenced_by_directory_index']}"
        )
    di = cs["directory_index"]
    if di["present"]:
        ext_text = ", ".join(f"{k or '<none>'}={v}" for k, v in di["extensions"].items())
        print(
            f"directory_index: mount_point={di['mount_point']!r} dirs={di['directory_entry_count']} "
            f"file_records={di['file_entry_count']} strings={di['string_count']} "
            f"traversed_files={di['traversed_file_count']} mapped_chunks={di['mapped_chunk_count']} "
            f"unreferenced_chunks={di['unreferenced_chunk_count']} "
            f"unreferenced_types={di['unreferenced_chunk_types']}"
        )
        print(f"  extensions: {ext_text}")
        for sample in di["sample_paths"][:3]:
            print(f"  sample_path: {sample}")
    else:
        print(
            f"directory_index: not present (unreferenced_chunks={di['unreferenced_chunk_count']} "
            f"types={di['unreferenced_chunk_types']})"
        )
    enc = rep["encryption"]
    verdict = "NOT ENCRYPTED (no encrypted flag, zero key GUID)" if (
        not enc["encrypted_flag_set"] and enc["encryption_key_guid_all_zero"]
        and enc["encryption_method"] == 0
    ) else "encryption flags/key present - inspect header"
    print(
        f"encryption: flag_set={enc['encrypted_flag_set']} "
        f"key_guid_zero={enc['encryption_key_guid_all_zero']} "
        f"method={enc['encryption_method']} -> {verdict}"
    )
    if verification is not None:
        print(
            f"hash_verification: mode={verification['mode']} backend={verification['backend']} "
            f"requested={verification['requested']} verified={verification['verified']} "
            f"mismatch={verification['mismatch']}"
        )
        for fail in verification["failures"][:5]:
            print(f"  mismatch chunk {fail['index']}: expected={fail['expected']} computed={fail['computed']}")


def print_iostore_blocks(rep: Dict[str, Any]) -> None:
    print("# block_index\tfile_offset\tcompressed_size\tuncompressed_size\tmethod_index\tmethod")
    for b in rep["blocks"]:
        print(
            f"{b['index']}\t{b['offset']}\t{b['compressed_size']}\t"
            f"{b['uncompressed_size']}\t{b['method_index']}\t{b['method']}"
        )


# ---------------------------------------------------------------------------
# Pak container (version 12)
# ---------------------------------------------------------------------------

@dataclass
class PakEntry:
    path: str
    normalized_path: str
    directory_index: int
    location: int
    offset: int
    compressed_size: int
    uncompressed_size: int
    method_index: int
    method: str
    encrypted: bool
    compression_blocks: int
    block_size: int
    block_lengths: List[int] = field(default_factory=list)
    encoded_bitfield: int = 0


class PakContainer:
    """Parser/extractor for a version 12 .pak with a non-frozen primary index."""

    def __init__(self, pak_path: str, oodle_dll: Optional[str] = None) -> None:
        self.pak_path = Path(pak_path)
        if not self.pak_path.is_file():
            raise ProbeError(f"pak not found: {self.pak_path}")
        self.pak_size = self.pak_path.stat().st_size
        if self.pak_size < PAK_FOOTER_SIZE:
            raise ProbeError(f"pak too small ({self.pak_size} bytes) for a {PAK_FOOTER_SIZE}-byte footer")

        with open(self.pak_path, "rb") as fh:
            fh.seek(self.pak_size - PAK_FOOTER_SIZE)
            footer = fh.read(PAK_FOOTER_SIZE)
            if len(footer) != PAK_FOOTER_SIZE:
                raise ProbeError("short read of pak footer")
            self.footer_raw = footer
            self.footer_hex = footer.hex()
            self.encryption_key_guid = footer[:16].hex()
            self.encrypted_index = footer[16] != 0
            magic, version = struct.unpack_from("<Ii", footer, 17)
            if magic != PAK_MAGIC:
                raise ProbeError(
                    f"bad pak footer magic 0x{magic & 0xFFFFFFFF:08x}; expected "
                    f"0x{PAK_MAGIC:08x}"
                )
            if version != PAK_VERSION_SUPPORTED:
                raise ProbeError(
                    f"unsupported pak version {version}; this probe is verified "
                    f"for version {PAK_VERSION_SUPPORTED} only"
                )
            if self.encrypted_index:
                raise ProbeError(
                    "pak has bEncryptedIndex=1 (encrypted primary index); this probe "
                    "has no AES key and cannot read it"
                )
            index_offset, index_size = struct.unpack_from("<qq", footer, 25)
            index_hash = footer[41:61]
            raw_method_slots = [
                footer[61 + i * PAK_COMPRESSION_SLOT_SIZE:
                       61 + (i + 1) * PAK_COMPRESSION_SLOT_SIZE]
                for i in range(PAK_COMPRESSION_SLOT_COUNT)
            ]
            self.method_slots = [
                raw.split(b"\x00", 1)[0].decode("ascii", "replace")
                for raw in raw_method_slots
            ]
            if index_offset < 0 or index_size < 0 or index_offset + index_size > self.pak_size - PAK_FOOTER_SIZE:
                raise ProbeError(
                    f"pak primary index [{index_offset}:{index_offset + index_size}] "
                    f"out of bounds for file size {self.pak_size}"
                )
            fh.seek(index_offset)
            index = fh.read(index_size)
            if len(index) != index_size:
                raise ProbeError(f"short read of primary index ({len(index)}/{index_size})")

        self.footer = {
            "footer_size": PAK_FOOTER_SIZE,
            "encryption_key_guid": self.encryption_key_guid,
            "encryption_key_guid_all_zero": self.encryption_key_guid == "00" * 16,
            "encrypted_index": self.encrypted_index,
            "magic": f"0x{magic:08x}",
            "version": version,
            "index_offset": index_offset,
            "index_size": index_size,
            "index_hash": index_hash.hex(),
            "index_sha1": hashlib.sha1(index).hexdigest(),
            "index_sha1_ok": hashlib.sha1(index).digest() == index_hash,
            "compression_method_slots": list(self.method_slots),
            "footer_hex": self.footer_hex,
        }
        if not self.footer["index_sha1_ok"]:
            raise ProbeError("pak primary index SHA-1 does not match footer IndexHash")

        self.compression_methods = [
            {"index": 0, "name": None, "label": "stored"},
        ] + [
            {
                "index": i + 1,
                "name": slot or None,
                "label": slot if slot else f"Unknown({i + 1})",
            }
            for i, slot in enumerate(self.method_slots)
        ]
        self._oodle_dll = oodle_dll
        self._oodle: Optional[OodleRuntime] = None
        self.oodle_dll = oodle_dll

        # Primary index.
        pos = 0
        mount_point, pos = read_fstring(index, pos, "primary index mount point")
        _require(index, pos, 4, "primary file count")
        file_count = _i32(index, pos)
        pos += 4
        _require(index, pos, 8, "path hash seed")
        path_hash_seed = _u64(index, pos)
        pos += 8
        _require(index, pos, 4, "has path hash index")
        has_phi = _u32(index, pos) != 0
        pos += 4
        phi_info: Optional[Dict[str, Any]] = None
        if has_phi:
            _require(index, pos, 16, "path hash index offset/size")
            phi_off, phi_size = struct.unpack_from("<QQ", index, pos)
            pos += 16
            _require(index, pos, 20, "path hash index hash")
            phi_hash = index[pos:pos + 20]
            pos += 20
            if phi_off + phi_size > self.pak_size:
                raise ProbeError("path hash index out of bounds")
            with open(self.pak_path, "rb") as fh:
                fh.seek(phi_off)
                phi_bytes = fh.read(phi_size)
            phi_sha1_ok = hashlib.sha1(phi_bytes).digest() == phi_hash
            if not phi_sha1_ok:
                raise ProbeError("pak path hash index SHA-1 mismatch")
            phi_info = {
                "offset": phi_off,
                "size": phi_size,
                "hash": phi_hash.hex(),
                "sha1": hashlib.sha1(phi_bytes).hexdigest(),
                "sha1_ok": phi_sha1_ok,
            }
        _require(index, pos, 4, "has directory index")
        has_di = _u32(index, pos) != 0
        pos += 4
        di_info: Optional[Dict[str, Any]] = None
        di_bytes = b""
        if has_di:
            _require(index, pos, 16, "directory index offset/size")
            di_off, di_size = struct.unpack_from("<QQ", index, pos)
            pos += 16
            _require(index, pos, 20, "directory index hash")
            di_hash = index[pos:pos + 20]
            pos += 20
            if di_off + di_size > self.pak_size - PAK_FOOTER_SIZE:
                raise ProbeError("directory index out of bounds")
            with open(self.pak_path, "rb") as fh:
                fh.seek(di_off)
                di_bytes = fh.read(di_size)
            di_sha1_ok = hashlib.sha1(di_bytes).digest() == di_hash
            if not di_sha1_ok:
                raise ProbeError("pak directory index SHA-1 mismatch")
            di_info = {
                "offset": di_off,
                "size": di_size,
                "hash": di_hash.hex(),
                "sha1": hashlib.sha1(di_bytes).hexdigest(),
                "sha1_ok": di_sha1_ok,
                "end_offset": di_off + di_size,
                "ends_at_footer": di_off + di_size == self.pak_size - PAK_FOOTER_SIZE,
            }
        _require(index, pos, 4, "encoded pak entries size")
        encoded_size = _i32(index, pos)
        pos += 4
        if encoded_size < 0:
            raise ProbeError(f"negative encoded pak entries size {encoded_size}")
        _require(index, pos, encoded_size, "encoded pak entries")
        self.encoded_entries = index[pos:pos + encoded_size]
        pos += encoded_size
        _require(index, pos, 4, "trailing primary index int32")
        trailing_i32 = _i32(index, pos)
        pos += 4
        if pos != len(index):
            raise ProbeError(
                f"primary index parsed {pos} bytes but index is {len(index)} bytes"
            )
        self.primary_index = {
            "mount_point": mount_point,
            "file_count": file_count,
            "path_hash_seed": path_hash_seed,
            "path_hash_seed_hex": f"0x{path_hash_seed:x}",
            "has_path_hash_index": has_phi,
            "path_hash_index": phi_info,
            "has_directory_index": has_di,
            "directory_index": di_info,
            "encoded_entries_offset": None,  # filled below relative to index start
            "encoded_entries_size": encoded_size,
            "trailing_int32": trailing_i32,
            "parsed_size": pos,
            "index_size": len(index),
            "parsed_exactly": pos == len(index),
        }
        # Absolute file offset of encoded entries (useful for manual inspection).
        self.primary_index["encoded_entries_offset"] = (
            index_offset + pos - encoded_size - 4
        )

        if not has_di:
            raise ProbeError("pak has no directory index; this probe requires one")
        self.directory = self._parse_directory_index(di_bytes)
        self.directory["raw_size"] = len(di_bytes)
        self.directory["file_count_matches_primary"] = (
            self.directory["total_file_records"] == file_count
        )

        # Decode all encoded entries (directory-index order).
        self.entries: List[PakEntry] = []
        for idx, rec in enumerate(self.directory["raw_records"]):
            entry = self._decode_encoded_entry(rec["location"])
            entry.path = rec["path"]
            entry.normalized_path = normalize_rel_path(rec["path"])
            entry.directory_index = idx
            self.entries.append(entry)
        self._by_path: Dict[str, PakEntry] = {}
        self._by_path_lower: Dict[str, PakEntry] = {}
        for entry in self.entries:
            self._by_path.setdefault(entry.normalized_path, entry)
            self._by_path_lower.setdefault(entry.normalized_path.lower(), entry)

    def _method_label(self, method_index: int) -> str:
        if method_index == 0:
            return "stored"
        slot = method_index - 1
        if 0 <= slot < len(self.method_slots) and self.method_slots[slot]:
            return self.method_slots[slot]
        return f"Unknown({method_index})"

    def _get_oodle(self) -> OodleRuntime:
        if self._oodle is None:
            self._oodle = OodleRuntime(self._oodle_dll)
        return self._oodle

    def _parse_directory_index(self, raw: bytes) -> Dict[str, Any]:
        pos = 0
        _require(raw, pos, 4, "directory index directory count")
        dir_count = _i32(raw, pos)
        pos += 4
        records: List[Dict[str, Any]] = []
        for di in range(dir_count):
            folder, pos = read_fstring(raw, pos, f"pak directory[{di}] folder")
            _require(raw, pos, 4, f"pak directory[{di}] file count")
            file_count = _i32(raw, pos)
            pos += 4
            for _ in range(file_count):
                fname, pos = read_fstring(raw, pos, f"pak directory[{di}] file name")
                _require(raw, pos, 4, "pak file location")
                location = _i32(raw, pos)
                pos += 4
                records.append({
                    "path": folder + fname,
                    "location": location,
                })
        if pos != len(raw):
            raise ProbeError(
                f"pak directory index parsed {pos} bytes but buffer is {len(raw)} bytes"
            )
        negative_locations = sum(1 for r in records if r["location"] < 0)
        return {
            "directory_count": dir_count,
            "total_file_records": len(records),
            "negative_locations": negative_locations,
            "parsed_size": pos,
            "raw_records": records,
        }

    def _decode_encoded_entry(self, location: int) -> PakEntry:
        enc = self.encoded_entries
        if location < 0 or location + 4 > len(enc):
            raise ProbeError(
                f"encoded entry location {location} out of range ({len(enc)} bytes)"
            )
        q = location
        bf = _u32(enc, q)
        q += 4
        raw_cbs = bf & 0x3F
        if raw_cbs == 0x3F:
            _require(enc, q, 4, "encoded entry explicit compression block size")
            cbs = _u32(enc, q)
            q += 4
        else:
            cbs = raw_cbs << 11
        method_index = (bf >> 23) & 0x3F
        method = self._method_label(method_index)

        if bf & (1 << 31):
            _require(enc, q, 4, "encoded entry offset")
            offset = _u32(enc, q)
            q += 4
        else:
            _require(enc, q, 8, "encoded entry offset")
            offset = _u64(enc, q)
            q += 8
        if bf & (1 << 30):
            _require(enc, q, 4, "encoded entry uncompressed size")
            usize = _u32(enc, q)
            q += 4
        else:
            _require(enc, q, 8, "encoded entry uncompressed size")
            usize = _u64(enc, q)
            q += 8
        encrypted = bool(bf & (1 << 22))
        blocks_count = (bf >> 6) & 0xFFFF
        if method_index != 0:
            if bf & (1 << 29):
                _require(enc, q, 4, "encoded entry compressed size")
                csize = _u32(enc, q)
                q += 4
            else:
                _require(enc, q, 8, "encoded entry compressed size")
                csize = _u64(enc, q)
                q += 8
        else:
            csize = usize
        block_lengths: List[int] = []
        if blocks_count > 1:
            _require(enc, q, blocks_count * 4, "encoded entry compression block sizes")
            block_lengths = list(struct.unpack_from(f"<{blocks_count}I", enc, q))
            q += blocks_count * 4
        if blocks_count == 1:
            block_size = usize
        elif blocks_count > 1:
            block_size = cbs
        else:
            block_size = 0
        return PakEntry(
            path="",
            normalized_path="",
            directory_index=-1,
            location=location,
            offset=offset,
            compressed_size=csize,
            uncompressed_size=usize,
            method_index=method_index,
            method=method,
            encrypted=encrypted,
            compression_blocks=blocks_count,
            block_size=block_size,
            block_lengths=block_lengths,
            encoded_bitfield=bf,
        )


    def find_entry_by_path(self, query: str) -> PakEntry:
        q = normalize_rel_path(query)
        hit = self._by_path.get(q)
        if hit is None:
            hit = self._by_path_lower.get(q.lower())
        if hit is None:
            raise ProbeError(
                f"path not found in pak directory index: {query!r} "
                f"(normalized {q!r}; {len(self.entries)} entries)"
            )
        return hit

    def _read_entry_header_fh(self, fh: Any, entry: PakEntry) -> Dict[str, Any]:
        if entry.offset < 0 or entry.offset + 53 > self.pak_size:
            raise ProbeError(
                f"entry {entry.path!r} offset {entry.offset} is outside pak"
            )
        fh.seek(entry.offset)
        base = fh.read(53)
        if len(base) != 53:
            raise ProbeError(f"short read of on-disk header for {entry.path!r}")
        h_off, h_csize, h_usize, h_method = struct.unpack_from("<qqqI", base, 0)
        h_hash = base[28:48]
        blocks: List[Tuple[int, int]] = []
        if h_method == 0:
            struct_size = 53
            count = 0
            flags = base[48]
            block_size = _u32(base, 49)
        else:
            count = _i32(base, 48)
            if count <= 0 or count > 1_000_000:
                raise ProbeError(
                    f"entry {entry.path!r} has invalid on-disk compression block count {count}"
                )
            struct_size = 53 + 4 + 16 * count
            rest = fh.read(struct_size - 53)
            if len(rest) != struct_size - 53:
                raise ProbeError(f"short read of block table for {entry.path!r}")
            hdr = base + rest
            blocks = [
                struct.unpack_from("<qq", hdr, 52 + i * 16)
                for i in range(count)
            ]
            flags = hdr[struct_size - 5]
            block_size = _u32(hdr, struct_size - 4)
        return {
            "offset_field": h_off,
            "compressed_size": h_csize,
            "uncompressed_size": h_usize,
            "method_index": h_method,
            "hash": h_hash,
            "hash_hex": h_hash.hex(),
            "flags": flags,
            "block_size": block_size,
            "compression_blocks": count,
            "blocks": blocks,
            "struct_size": struct_size,
        }

    @staticmethod
    def _header_issues(entry: PakEntry, hdr: Dict[str, Any]) -> List[str]:
        issues: List[str] = []
        if hdr["compressed_size"] != entry.compressed_size:
            issues.append(
                f"compressed size on-disk {hdr['compressed_size']} != index {entry.compressed_size}"
            )
        if hdr["uncompressed_size"] != entry.uncompressed_size:
            issues.append(
                f"uncompressed size on-disk {hdr['uncompressed_size']} != index {entry.uncompressed_size}"
            )
        if hdr["method_index"] != entry.method_index:
            issues.append(
                f"method index on-disk {hdr['method_index']} != index {entry.method_index}"
            )
        expected_flags = 1 if entry.encrypted else 0
        if hdr["flags"] != expected_flags:
            issues.append(
                f"entry flags on-disk {hdr['flags']} != expected {expected_flags}"
            )
        if entry.method_index == 0:
            if hdr["compression_blocks"] != 0 or hdr["block_size"] != 0:
                issues.append(
                    "stored entry has non-zero compression block count/block size on disk"
                )
            if entry.compression_blocks != 0:
                issues.append("stored entry has non-zero compressed block count in index")
        else:
            if hdr["compression_blocks"] != entry.compression_blocks:
                issues.append(
                    f"on-disk compression block count {hdr['compression_blocks']} "
                    f"!= index {entry.compression_blocks}"
                )
            if hdr["block_size"] != entry.block_size:
                issues.append(
                    f"on-disk compression block size {hdr['block_size']} "
                    f"!= index {entry.block_size}"
                )
            blocks = hdr["blocks"]
            if blocks:
                if blocks[0][0] != hdr["struct_size"]:
                    issues.append(
                        f"first block starts at {blocks[0][0]}, expected struct size "
                        f"{hdr['struct_size']}"
                    )
                lengths: List[int] = []
                for i, (start, end) in enumerate(blocks):
                    if end < start:
                        issues.append(f"block {i} end {end} < start {start}")
                    lengths.append(end - start)
                    if i > 0 and start != blocks[i - 1][1]:
                        issues.append(f"block {i} is not contiguous with block {i - 1}")
                if blocks[-1][1] - blocks[0][0] != entry.compressed_size:
                    issues.append(
                        f"sum of on-disk block lengths {blocks[-1][1] - blocks[0][0]} "
                        f"!= compressed size {entry.compressed_size}"
                    )
                if entry.compression_blocks > 1 and entry.block_lengths:
                    if lengths != entry.block_lengths:
                        issues.append("on-disk block lengths != encoded entry block lengths")
            elif entry.compressed_size != 0:
                issues.append("compressed entry has zero blocks but non-zero compressed size")
        if entry.offset + hdr["struct_size"] + entry.compressed_size > 1 << 62:
            issues.append("entry extent overflows")
        return issues

    def verify_disk_headers(self) -> Dict[str, Any]:
        checked = 0
        ok = 0
        failures: List[Dict[str, Any]] = []
        with open(self.pak_path, "rb") as fh:
            for entry in self.entries:
                checked += 1
                try:
                    hdr = self._read_entry_header_fh(fh, entry)
                    issues = self._header_issues(entry, hdr)
                except ProbeError as exc:
                    issues = [str(exc)]
                if issues:
                    failures.append({
                        "directory_index": entry.directory_index,
                        "path": entry.path,
                        "issues": issues,
                    })
                else:
                    ok += 1
        return {
            "checked": checked,
            "ok": ok,
            "failed": len(failures),
            "failures": failures[:20],
        }

    def _extract_entry_fh(self, fh: Any, entry: PakEntry,
                          verify_hash: bool) -> Dict[str, Any]:
        if entry.encrypted:
            raise ProbeError(
                f"pak entry {entry.path!r} is encrypted (bit 22 / header flag 1); "
                "AES decryption is not implemented in this probe"
            )
        hdr = self._read_entry_header_fh(fh, entry)
        issues = self._header_issues(entry, hdr)
        if issues:
            raise ProbeError(
                f"pak entry {entry.path!r} on-disk header mismatch: " + "; ".join(issues)
            )
        stored = bytearray()
        payload = bytearray()
        if entry.method_index == 0:
            fh.seek(entry.offset + hdr["struct_size"])
            raw = fh.read(entry.compressed_size)
            if len(raw) != entry.compressed_size:
                raise ProbeError(
                    f"pak entry {entry.path!r}: short read ({len(raw)} of "
                    f"{entry.compressed_size} stored bytes)"
                )
            stored.extend(raw)
            payload.extend(raw)
        else:
            if entry.method.lower() != "oodle":
                raise ProbeError(
                    f"pak entry {entry.path!r}: unsupported compression method "
                    f"{entry.method!r} (index {entry.method_index})"
                )
            if hdr["block_size"] <= 0:
                raise ProbeError(f"pak entry {entry.path!r}: invalid compression block size")
            remaining = entry.uncompressed_size
            for i, (start, end) in enumerate(hdr["blocks"]):
                size = end - start
                fh.seek(entry.offset + start)
                raw = fh.read(size)
                if len(raw) != size:
                    raise ProbeError(
                        f"pak entry {entry.path!r}: short read of block {i} "
                        f"({len(raw)} of {size} bytes)"
                    )
                stored.extend(raw)
                want = min(hdr["block_size"], remaining)
                if want <= 0:
                    raise ProbeError(
                        f"pak entry {entry.path!r}: block {i} has no output space"
                    )
                plain = self._get_oodle().decompress(raw, want)
                if len(plain) != want:
                    raise ProbeError(
                        f"pak entry {entry.path!r}: block {i} decompressed to "
                        f"{len(plain)} bytes, expected {want}"
                    )
                payload.extend(plain)
                remaining -= want
            if remaining != 0:
                raise ProbeError(
                    f"pak entry {entry.path!r}: blocks ended with {remaining} bytes left"
                )
        if len(payload) != entry.uncompressed_size:
            raise ProbeError(
                f"pak entry {entry.path!r}: extracted {len(payload)} bytes, expected "
                f"{entry.uncompressed_size}"
            )
        payload_bytes = bytes(payload)
        stored_sha1 = hashlib.sha1(stored).hexdigest()
        hash_ok = (stored_sha1 == hdr["hash_hex"]) if verify_hash else None
        return {
            "path": entry.path,
            "directory_index": entry.directory_index,
            "location": entry.location,
            "offset": entry.offset,
            "method": entry.method,
            "method_index": entry.method_index,
            "compressed_size": entry.compressed_size,
            "uncompressed_size": entry.uncompressed_size,
            "compression_blocks": hdr["compression_blocks"],
            "block_size": hdr["block_size"],
            "struct_size": hdr["struct_size"],
            "stored_sha1": stored_sha1,
            "header_hash": hdr["hash_hex"],
            "hash_ok": hash_ok,
            "sha256": hashlib.sha256(payload_bytes).hexdigest(),
            "data": payload_bytes,
        }

    def extract_entry(self, entry: PakEntry, verify_hash: bool = True) -> Dict[str, Any]:
        with open(self.pak_path, "rb") as fh:
            return self._extract_entry_fh(fh, entry, verify_hash)

    def verify_hashes(self, max_entries: int = 0) -> Dict[str, Any]:
        total = len(self.entries)
        count = total if max_entries <= 0 else min(total, max_entries)
        mode = "all" if count == total else f"first {count}"
        verified = 0
        decompressed = 0
        failures: List[Dict[str, Any]] = []
        with open(self.pak_path, "rb") as fh:
            for entry in self.entries[:count]:
                try:
                    res = self._extract_entry_fh(fh, entry, True)
                except ProbeError as exc:
                    failures.append({
                        "directory_index": entry.directory_index,
                        "path": entry.path,
                        "error": str(exc),
                    })
                    continue
                if entry.method_index != 0:
                    decompressed += 1
                if res["hash_ok"]:
                    verified += 1
                else:
                    failures.append({
                        "directory_index": entry.directory_index,
                        "path": entry.path,
                        "error": "SHA-1 mismatch",
                        "expected": res["header_hash"],
                        "computed": res["stored_sha1"],
                    })
        return {
            "mode": mode,
            "requested": count,
            "verified": verified,
            "mismatch": len(failures),
            "compressed_entries_decompressed": decompressed,
            "failures": failures[:20],
        }

    def build_report(self, verify_headers: bool = True,
                     verification: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        method_counts: Dict[str, int] = {}
        method_index_counts: Dict[str, int] = {}
        stored_by_method: Dict[str, int] = {}
        raw_by_method: Dict[str, int] = {}
        extensions: Dict[str, int] = {}
        encrypted_entries = 0
        entries_with_blocks = 0
        total_blocks = 0
        max_blocks = 0
        single_block_compressed = 0
        multi_block_compressed = 0
        for e in self.entries:
            method_counts[e.method] = method_counts.get(e.method, 0) + 1
            key = str(e.method_index)
            method_index_counts[key] = method_index_counts.get(key, 0) + 1
            stored_by_method[e.method] = stored_by_method.get(e.method, 0) + e.compressed_size
            raw_by_method[e.method] = raw_by_method.get(e.method, 0) + e.uncompressed_size
            if e.encrypted:
                encrypted_entries += 1
            if e.compression_blocks:
                entries_with_blocks += 1
                total_blocks += e.compression_blocks
                max_blocks = max(max_blocks, e.compression_blocks)
                if e.compression_blocks == 1:
                    single_block_compressed += 1
                else:
                    multi_block_compressed += 1
            name = e.normalized_path.rsplit("/", 1)[-1]
            ext = ("." + name.rsplit(".", 1)[1]).lower() if "." in name else ""
            extensions[ext] = extensions.get(ext, 0) + 1

        header_validation = self.verify_disk_headers() if verify_headers else None
        entries_json = [{
            "path": e.path,
            "directory_index": e.directory_index,
            "location": e.location,
            "offset": e.offset,
            "compressed_size": e.compressed_size,
            "uncompressed_size": e.uncompressed_size,
            "method": e.method,
            "method_index": e.method_index,
            "encrypted": e.encrypted,
            "compression_blocks": e.compression_blocks,
            "block_size": e.block_size,
            "block_lengths": e.block_lengths,
            "encoded_bitfield": f"0x{e.encoded_bitfield:08x}",
        } for e in self.entries]
        return {
            "tool": TOOL_REL_PATH,
            "kind": "pak",
            "pak": str(self.pak_path),
            "pak_size": self.pak_size,
            "footer": self.footer,
            "compression_methods": self.compression_methods,
            "primary_index": self.primary_index,
            "directory_index": {
                "directory_count": self.directory["directory_count"],
                "total_file_records": self.directory["total_file_records"],
                "negative_locations": self.directory["negative_locations"],
                "raw_size": self.directory["raw_size"],
                "file_count_matches_primary": self.directory["file_count_matches_primary"],
            },
            "stats": {
                "entry_count": len(self.entries),
                "method_counts": dict(sorted(method_counts.items())),
                "method_index_counts": dict(sorted(method_index_counts.items())),
                "stored_bytes_by_method": dict(sorted(stored_by_method.items())),
                "uncompressed_bytes_by_method": dict(sorted(raw_by_method.items())),
                "stored_bytes_total": sum(stored_by_method.values()),
                "uncompressed_bytes_total": sum(raw_by_method.values()),
                "encrypted_entries": encrypted_entries,
                "entries_with_compression_blocks": entries_with_blocks,
                "single_block_compressed_entries": single_block_compressed,
                "multi_block_compressed_entries": multi_block_compressed,
                "compression_block_count_total": total_blocks,
                "max_compression_blocks": max_blocks,
                "extensions": dict(sorted(extensions.items(), key=lambda kv: (-kv[1], kv[0]))),
            },
            "disk_header_validation": header_validation,
            "verification": verification,
            "encryption": {
                "encrypted_index": self.footer["encrypted_index"],
                "encryption_key_guid": self.footer["encryption_key_guid"],
                "encryption_key_guid_all_zero": self.footer["encryption_key_guid_all_zero"],
                "encrypted_entry_count": encrypted_entries,
            },
            "entries": entries_json,
        }


# ---------------------------------------------------------------------------
# Pak human-readable report
# ---------------------------------------------------------------------------

def print_pak_report(rep: Dict[str, Any]) -> None:
    f = rep["footer"]
    p = rep["primary_index"]
    print("== Pak probe ==")
    print(f"pak: {rep['pak']} ({rep['pak_size']} bytes)")
    print(
        f"footer: size={f['footer_size']} magic={f['magic']} version={f['version']} "
        f"encrypted_index={f['encrypted_index']} encryption_key_guid={f['encryption_key_guid']} "
        f"index_offset={f['index_offset']} index_size={f['index_size']} "
        f"index_sha1={f['index_sha1']} index_sha1_ok={f['index_sha1_ok']}"
    )
    print(f"footer_hex={f['footer_hex']}")
    print(f"compression_slots: {f['compression_method_slots']}")
    methods = "; ".join(f"{m['index']}={m['label']}" for m in rep["compression_methods"])
    print(f"compression_methods: {methods}")
    print(
        f"primary_index: mount_point={p['mount_point']!r} file_count={p['file_count']} "
        f"path_hash_seed={p['path_hash_seed_hex']} has_path_hash_index={p['has_path_hash_index']} "
        f"has_directory_index={p['has_directory_index']} "
        f"encoded_entries_offset={p['encoded_entries_offset']} "
        f"encoded_entries_size={p['encoded_entries_size']} trailing_int32={p['trailing_int32']} "
        f"parsed_size={p['parsed_size']}/{p['index_size']} parsed_exactly={p['parsed_exactly']}"
    )
    phi = p["path_hash_index"]
    if phi:
        print(
            f"  path_hash_index: offset={phi['offset']} size={phi['size']} "
            f"sha1={phi['sha1']} sha1_ok={phi['sha1_ok']} hash={phi['hash']}"
        )
    di = p["directory_index"]
    if di:
        print(
            f"  directory_index: offset={di['offset']} size={di['size']} "
            f"sha1={di['sha1']} sha1_ok={di['sha1_ok']} end_offset={di['end_offset']} "
            f"ends_at_footer={di['ends_at_footer']}"
        )
    d = rep["directory_index"]
    print(
        f"directory: directories={d['directory_count']} files={d['total_file_records']} "
        f"raw_size={d['raw_size']} negative_locations={d['negative_locations']} "
        f"files_match_primary={d['file_count_matches_primary']}"
    )
    s = rep["stats"]
    print(
        f"entries: count={s['entry_count']} method_counts={s['method_counts']} "
        f"method_index_counts={s['method_index_counts']}"
    )
    for method in sorted(s["stored_bytes_by_method"]):
        print(
            f"  method={method}: stored_bytes={s['stored_bytes_by_method'][method]} "
            f"uncompressed_bytes={s['uncompressed_bytes_by_method'][method]}"
        )
    print(
        f"  totals: stored_bytes={s['stored_bytes_total']} "
        f"uncompressed_bytes={s['uncompressed_bytes_total']} "
        f"encrypted_entries={s['encrypted_entries']} "
        f"entries_with_blocks={s['entries_with_compression_blocks']} "
        f"single_block_compressed={s['single_block_compressed_entries']} "
        f"multi_block_compressed={s['multi_block_compressed_entries']} "
        f"compression_block_count_total={s['compression_block_count_total']} "
        f"max_blocks={s['max_compression_blocks']}"
    )
    ext_text = ", ".join(f"{k or '<none>'}={v}" for k, v in s["extensions"].items())
    print(f"  extensions: {ext_text}")
    dh = rep["disk_header_validation"]
    if dh is not None:
        print(
            f"on_disk_headers: checked={dh['checked']} ok={dh['ok']} failed={dh['failed']}"
        )
        for fail in dh["failures"][:5]:
            print(f"  header mismatch {fail['path']!r}: {'; '.join(fail['issues'])}")
    enc = rep["encryption"]
    verdict = "NOT ENCRYPTED (index flag 0, zero key GUID, zero encrypted entries)" if (
        not enc["encrypted_index"] and enc["encryption_key_guid_all_zero"]
        and enc["encrypted_entry_count"] == 0
    ) else "encryption indicators present - inspect report"
    print(
        f"encryption: encrypted_index={enc['encrypted_index']} "
        f"key_guid_zero={enc['encryption_key_guid_all_zero']} "
        f"encrypted_entries={enc['encrypted_entry_count']} -> {verdict}"
    )
    ver = rep.get("verification")
    if ver is not None:
        print(
            f"hash_verification: mode={ver['mode']} requested={ver['requested']} "
            f"verified={ver['verified']} mismatch={ver['mismatch']} "
            f"compressed_entries_decompressed={ver['compressed_entries_decompressed']}"
        )
        for fail in ver["failures"][:5]:
            print(
                f"  mismatch {fail.get('path')!r}: {fail.get('error')} "
                f"expected={fail.get('expected')} computed={fail.get('computed')}"
            )


def print_pak_entries(rep: Dict[str, Any]) -> None:
    print(
        "# directory_index\tlocation\toffset\tcompressed_size\tuncompressed_size\t"
        "method_index\tmethod\tencrypted\tblocks\tpath"
    )
    for e in rep["entries"]:
        print(
            f"{e['directory_index']}\t{e['location']}\t{e['offset']}\t"
            f"{e['compressed_size']}\t{e['uncompressed_size']}\t{e['method_index']}\t"
            f"{e['method']}\t{int(e['encrypted'])}\t{e['compression_blocks']}\t{e['path']}"
        )


def write_json(path: str, obj: Dict[str, Any]) -> None:
    out = Path(path)
    if str(out.parent) not in ("", "."):
        out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# CLI commands
# ---------------------------------------------------------------------------

def _verify_requested(args: argparse.Namespace) -> Tuple[bool, int]:
    requested = bool(getattr(args, "verify_hashes", False)) or (
        getattr(args, "hash_limit", None) is not None
    )
    limit = getattr(args, "hash_limit", None) or 0
    return requested, int(limit)


def cmd_probe_iostore(args: argparse.Namespace) -> int:
    container = IoStoreContainer(args.utoc, args.ucas, args.oodle_dll)
    verification: Optional[Dict[str, Any]] = None
    want_verify, limit = _verify_requested(args)
    if want_verify:
        if limit <= 0 and blake3_backend() == "pure-python" and len(container.chunks) > 64:
            print(
                "note: full --verify-hashes with pure-Python BLAKE3 is slow for the "
                "whole archive; install the 'blake3' Python package for native speed "
                "or pass --hash-limit N for a sample.",
                file=sys.stderr,
            )
        verification = container.verify_hashes(limit)
    report = container.build_report()
    if verification is not None:
        report["verification"] = verification
    print_iostore_report(report, verification)
    if args.blocks:
        print_iostore_blocks(report)
    if args.json:
        write_json(args.json, report)
        print(f"json written: {args.json}")
    if verification is not None and verification["mismatch"]:
        return 1
    return 0


def cmd_probe_pak(args: argparse.Namespace) -> int:
    container = PakContainer(args.pak, args.oodle_dll)
    verification: Optional[Dict[str, Any]] = None
    want_verify, limit = _verify_requested(args)
    if want_verify:
        count = len(container.entries) if limit <= 0 else min(limit, len(container.entries))
        # Load the Oodle runtime early if any verified entry is compressed, so a
        # missing DLL is reported once as an error rather than as N failures.
        if any(e.method_index != 0 for e in container.entries[:count]):
            container._get_oodle()
        verification = container.verify_hashes(limit)
    report = container.build_report(verify_headers=True, verification=verification)
    print_pak_report(report)
    if args.entries:
        print_pak_entries(report)
    if args.json:
        write_json(args.json, report)
        print(f"json written: {args.json}")
    if verification is not None and verification["mismatch"]:
        return 1
    if report["disk_header_validation"] and report["disk_header_validation"]["failed"]:
        return 1
    return 0


def cmd_extract_iostore(args: argparse.Namespace) -> int:
    container = IoStoreContainer(args.utoc, args.ucas, args.oodle_dll)
    selected_path: Optional[str] = None
    if args.path is not None:
        rec = container.find_chunk_by_path(args.path)
        chunk = container.chunks[rec["chunk_index"]]
        selected_path = rec["path"]
        if chunk.index != rec["chunk_index"]:
            raise ProbeError("internal chunk lookup error")
    elif args.chunk_id is not None:
        chunk = container.find_chunk_by_chunk_id(args.chunk_id)
    else:
        idx = args.chunk_index
        if idx is None or not (0 <= idx < len(container.chunks)):
            raise ProbeError(
                f"chunk index {idx} out of range 0..{len(container.chunks) - 1}"
            )
        chunk = container.chunks[idx]
    if selected_path is None:
        for e in container.file_entries:
            if e["chunk_index"] == chunk.index:
                selected_path = e["path"]
                break
    res = container.extract_chunk(chunk.index, verify_hash=not args.no_verify)
    if res["hash_ok"] is False:
        raise ProbeError(
            f"BLAKE3 verification failed for chunk {chunk.index}: expected "
            f"{res['meta_hash']}, computed {res['blake3_20']}"
        )
    out = Path(args.output)
    if str(out.parent) not in ("", "."):
        out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(res["data"])
    path_text = selected_path if selected_path is not None else "<non-indexed>"
    print(
        f"extracted chunk index={res['index']} chunk_id={res['chunk_id']} "
        f"type={res['chunk_type']} ({res['chunk_type_name']}) bytes={res['length']} "
        f"blocks={res['blocks']} methods={','.join(res['block_methods']) or 'none'} "
        f"sha256={res['sha256']} blake3_20={res['blake3_20']} "
        f"meta_hash={res['meta_hash']} hash_ok={res['hash_ok']} "
        f"hash_backend={res['hash_backend']} path={path_text}"
    )
    print(f"wrote: {out} ({len(res['data'])} bytes)")
    return 0


def cmd_extract_pak(args: argparse.Namespace) -> int:
    container = PakContainer(args.pak, args.oodle_dll)
    if args.index is not None:
        if not (0 <= args.index < len(container.entries)):
            raise ProbeError(
                f"pak directory index {args.index} out of range 0..{len(container.entries) - 1}"
            )
        entry = container.entries[args.index]
    else:
        entry = container.find_entry_by_path(args.path)
    res = container.extract_entry(entry, verify_hash=not args.no_verify)
    if res["hash_ok"] is False:
        raise ProbeError(
            f"SHA-1 verification failed for pak entry {entry.path!r}: expected "
            f"{res['header_hash']}, computed {res['stored_sha1']}"
        )
    out = Path(args.output)
    if str(out.parent) not in ("", "."):
        out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(res["data"])
    print(
        f"extracted pak entry path={res['path']} dir_index={res['directory_index']} "
        f"location={res['location']} offset={res['offset']} method={res['method']} "
        f"blocks={res['compression_blocks']} block_size={res['block_size']} "
        f"compressed_size={res['compressed_size']} uncompressed_size={res['uncompressed_size']} "
        f"stored_sha1={res['stored_sha1']} header_hash={res['header_hash']} "
        f"hash_ok={res['hash_ok']} sha256={res['sha256']}"
    )
    print(f"wrote: {out} ({len(res['data'])} bytes)")
    return 0


def cmd_self_test(args: argparse.Namespace) -> int:
    vectors = [
        (b"", "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9"),
        (b"abc", "6437b3ac38465133ffb63b75273a8db548c55846"),
        (b"a" * 63, "1a2a060cf56e4a859d80723cac9e2391d3c09a33"),
        (b"a" * 64, "472c51290d607f100d2036fdcedd7590bba245e9"),
        (b"a" * 1023, "d1a12877ca3fa679de7e9a2af16d67498aaa4ad3"),
        (b"a" * 1024, "5a1c9e5d85d9898297037e8e24f69bb0e604a84c"),
        (b"a" * 1025, "c59d2e12583df14d951e757a42f1734d355c8c5b"),
        (bytes(range(256)) * 4, "882179b8dbccd285cda241d968cfcccb3156c5ed"),
        (bytes(range(256)) * 4 + b"x", "9ac472df294bef505a27d1e0cc876d6a7ed6d90c"),
        (bytes((i * 131 + 17) & 0xFF for i in range(65536)),
         "84a967ae25a0a99e6496813e94b0ea68dee6134b"),
    ]
    passed = 0
    failed = 0
    for idx, (data, expected_hex) in enumerate(vectors):
        got = blake3_pure(data, 20).hex()
        if got != expected_hex:
            failed += 1
            print(f"FAIL pure BLAKE3 vector {idx} len={len(data)}: {got} != {expected_hex}")
        else:
            passed += 1
        got_any = blake3_20(data).hex()
        if got_any != expected_hex:
            failed += 1
            print(f"FAIL active BLAKE3 vector {idx} len={len(data)}: {got_any} != {expected_hex}")
        else:
            passed += 1
    f1 = struct.pack("<i", 4) + b"abc\x00"
    s1, p1 = read_fstring(f1, 0)
    if s1 != "abc" or p1 != len(f1):
        failed += 1
        print(f"FAIL FString ansi: {s1!r} {p1}")
    else:
        passed += 1
    f2 = struct.pack("<i", -4) + "abc".encode("utf-16-le") + b"\x00\x00"
    s2, p2 = read_fstring(f2, 0)
    if s2 != "abc" or p2 != len(f2):
        failed += 1
        print(f"FAIL FString utf16: {s2!r} {p2}")
    else:
        passed += 1
    print(
        f"self-test: passed={passed} failed={failed} blake3_backend={blake3_backend()}"
    )
    return 0 if failed == 0 else 1


# ---------------------------------------------------------------------------
# Argument parser / entry point
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=TOOL_REL_PATH,
        description="Probe UE5 IoStore/Pak compression and encryption, and extract "
                    "chunks/entries through a user-supplied Oodle runtime DLL.",
    )
    sub = parser.add_subparsers(dest="command")

    p_iostore = sub.add_parser(
        "probe-iostore",
        help="parse a .utoc/.ucas pair and print compression/encryption evidence",
    )
    p_iostore.add_argument("utoc", help="path to .utoc")
    p_iostore.add_argument("--ucas", default=None, help="path to .ucas (default: sibling .ucas)")
    p_iostore.add_argument("--oodle-dll", default=None,
                           help="Oodle runtime DLL exporting OodleLZ_Decompress "
                                "(default: DG_OODLE_DLL environment variable)")
    p_iostore.add_argument("--verify-hashes", action="store_true",
                           help="verify chunk payloads against the TOC 20-byte BLAKE3 meta hash")
    p_iostore.add_argument("--hash-limit", type=int, default=None, metavar="N",
                           help="with --verify-hashes, verify only the first N chunks (0 = all)")
    p_iostore.add_argument("--blocks", action="store_true",
                           help="print every compression block as a TSV row")
    p_iostore.add_argument("--json", default=None, metavar="PATH",
                           help="write the full machine-readable report (including all blocks)")
    p_iostore.set_defaults(func=cmd_probe_iostore)

    p_pak = sub.add_parser(
        "probe-pak",
        help="parse a .pak footer/index and print compression/encryption evidence",
    )
    p_pak.add_argument("pak", help="path to .pak")
    p_pak.add_argument("--oodle-dll", default=None,
                       help="Oodle runtime DLL used when --verify-hashes decompresses Oodle entries")
    p_pak.add_argument("--verify-hashes", action="store_true",
                       help="decompress every entry (Oodle) and verify stored-byte SHA-1 against "
                            "the on-disk entry header")
    p_pak.add_argument("--hash-limit", type=int, default=None, metavar="N",
                       help="with --verify-hashes, verify only the first N entries (0 = all)")
    p_pak.add_argument("--entries", action="store_true",
                       help="print every pak entry as a TSV row")
    p_pak.add_argument("--json", default=None, metavar="PATH",
                       help="write the full machine-readable report (including all entries)")
    p_pak.set_defaults(func=cmd_probe_pak)

    p_ei = sub.add_parser(
        "extract-iostore",
        help="extract one IoStore chunk by index, chunk id, or directory-index path",
    )
    p_ei.add_argument("utoc", help="path to .utoc")
    g_ei = p_ei.add_mutually_exclusive_group(required=True)
    g_ei.add_argument("--chunk-index", type=int, help="TOC chunk index (0-based)")
    g_ei.add_argument("--chunk-id", help="12-byte chunk id hex, or 8-byte chunk hash prefix")
    g_ei.add_argument("--path", help="directory-index path (mount prefix optional)")
    p_ei.add_argument("--ucas", default=None, help="path to .ucas (default: sibling .ucas)")
    p_ei.add_argument("--oodle-dll", default=None,
                      help="Oodle runtime DLL (or set DG_OODLE_DLL)")
    p_ei.add_argument("--no-verify", action="store_true",
                      help="skip BLAKE3 verification against the TOC meta hash")
    p_ei.add_argument("-o", "--output", required=True, help="output file path")
    p_ei.set_defaults(func=cmd_extract_iostore)

    p_ep = sub.add_parser(
        "extract-pak",
        help="extract one pak entry by directory-index position or path",
    )
    p_ep.add_argument("pak", help="path to .pak")
    g_ep = p_ep.add_mutually_exclusive_group(required=True)
    g_ep.add_argument("--path", help="directory-index path")
    g_ep.add_argument("--index", type=int, help="directory-index order position (0-based)")
    p_ep.add_argument("--oodle-dll", default=None,
                      help="Oodle runtime DLL (or set DG_OODLE_DLL)")
    p_ep.add_argument("--no-verify", action="store_true",
                      help="skip SHA-1 verification against the on-disk entry header")
    p_ep.add_argument("-o", "--output", required=True, help="output file path")
    p_ep.set_defaults(func=cmd_extract_pak)

    p_test = sub.add_parser("self-test", help="run pure BLAKE3 vectors and helper tests")
    p_test.set_defaults(func=cmd_self_test)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 2
    try:
        return int(args.func(args))
    except ProbeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())

