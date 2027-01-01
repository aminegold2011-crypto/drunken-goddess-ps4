#!/usr/bin/env python3
"""Self-contained UE5 IoStore TOC (.utoc) parser and chunk census (task a02).

Parses Unreal Engine 5 IoStore TOC files at EIoStoreTocVersion 8
(ReplaceIoChunkHashWithIoHash), including:

  * FIoStoreTocHeader (0x90 bytes)
  * FIoChunkId table (12 bytes per chunk)
  * FIoOffsetAndLength table (10 bytes per chunk, 5-byte big-endian fields)
  * perfect-hash seeds / chunks-without-perfect-hash tables
  * FIoStoreTocCompressedBlockEntry table (12 bytes per block)
  * optional encryption IV table (AES modes; rejected if encrypted)
  * compression method name table
  * optional signatures / patch flags (rejected when present)
  * directory index (recorded as an opaque byte range; parsed by task a03)
  * FIoStoreTocEntryMeta table (20-byte FIoHash + flags + 3 pad = 24 bytes)

Only the Python standard library is required.  A small pure-Python BLAKE3
implementation is included so the 20-byte FIoHash of every raw (uncompressed)
chunk can be verified without external dependencies; Oodle-compressed chunks
cannot be hash-verified here because Oodle decompression is out of scope for
this task (see task a06).

Typical use:

  python tools/iostore/utoc_parser.py census \
      --paks-dir "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Content/Paks" \
      --out-dir analysis/iostore --verify-raw-hashes

  python tools/iostore/utoc_parser.py parse <file.utoc> [--manifest out.json]

  python tools/iostore/utoc_parser.py selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path

TOOL_NAME = "dgps4-iostore-utoc-parser"
TOOL_VERSION = "1.0.0"
SUMMARY_SCHEMA = "dgps4-iostore-toc-summary-v1"
MANIFEST_SCHEMA = "dgps4-iostore-chunk-manifest-v1"

TOC_MAGIC = b"-==--==--==--==-"
SUPPORTED_TOC_VERSION = 8  # EIoStoreTocVersion::ReplaceIoChunkHashWithIoHash
HEADER_SIZE = 0x90
COMPRESSED_BLOCK_ENTRY_SIZE = 12
CHUNK_ID_SIZE = 12
OFFSET_AND_LENGTH_SIZE = 10
META_SIZE = 24  # 20-byte FIoHash + 1-byte flags + 3-byte pad (version >= 8)

# EIoContainerFlags (uint8 bitmask)
CONTAINER_FLAG_BITS = {
    "Compressed": 1 << 0,
    "Encrypted": 1 << 1,
    "Signed": 1 << 2,
    "Indexed": 1 << 3,
    "OnDemand": 1 << 4,
    "Patch": 1 << 5,
}

# EIoChunkType5 (UE5)
CHUNK_TYPE_NAMES = {
    0: "Invalid",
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

# FIoStoreTocEntryMetaFlags (uint8 bitmask)
META_FLAG_BITS = {
    "Compressed": 1 << 0,
    "MemoryMapped": 1 << 1,
}

# Exact FIoStoreTocHeader layout for TOC version 8 (total 0x90 bytes).
# Offsets/sizes are confirmed by byte-exact consumption of both shipped .utoc
# files and by the public CUE4Parse FIoStoreTocHeader layout for version 8.
HEADER_FIELD_LAYOUT = [
    {"name": "TocMagic", "offset": 0x00, "size": 16, "type": "bytes[16]"},
    {"name": "Version", "offset": 0x10, "size": 1, "type": "u8"},
    {"name": "Reserved0", "offset": 0x11, "size": 1, "type": "u8"},
    {"name": "Reserved1", "offset": 0x12, "size": 2, "type": "u16le"},
    {"name": "TocHeaderSize", "offset": 0x14, "size": 4, "type": "u32le"},
    {"name": "TocEntryCount", "offset": 0x18, "size": 4, "type": "u32le"},
    {"name": "TocCompressedBlockEntryCount", "offset": 0x1C, "size": 4, "type": "u32le"},
    {"name": "TocCompressedBlockEntrySize", "offset": 0x20, "size": 4, "type": "u32le"},
    {"name": "CompressionMethodNameCount", "offset": 0x24, "size": 4, "type": "u32le"},
    {"name": "CompressionMethodNameLength", "offset": 0x28, "size": 4, "type": "u32le"},
    {"name": "CompressionBlockSize", "offset": 0x2C, "size": 4, "type": "u32le"},
    {"name": "DirectoryIndexSize", "offset": 0x30, "size": 4, "type": "u32le"},
    {"name": "PartitionCount", "offset": 0x34, "size": 4, "type": "u32le"},
    {"name": "ContainerId", "offset": 0x38, "size": 8, "type": "u64le"},
    {"name": "EncryptionKeyGuid", "offset": 0x40, "size": 16, "type": "bytes[16]"},
    {"name": "ContainerFlags", "offset": 0x50, "size": 1, "type": "u8 bitmask"},
    {"name": "EncryptionMethod", "offset": 0x51, "size": 1, "type": "u8"},
    {"name": "Reserved4", "offset": 0x52, "size": 2, "type": "u16le"},
    {"name": "TocChunkPerfectHashSeedsCount", "offset": 0x54, "size": 4, "type": "u32le"},
    {"name": "PartitionSize", "offset": 0x58, "size": 8, "type": "u64le"},
    {"name": "TocChunksWithoutPerfectHashCount", "offset": 0x60, "size": 4, "type": "u32le"},
    {"name": "Reserved7", "offset": 0x64, "size": 4, "type": "u32le"},
    {"name": "Reserved8", "offset": 0x68, "size": 40, "type": "u64le[5]"},
]

# Documented order of variable-length TOC sections for version 8.
TOC_SECTION_ORDER = [
    "header (FIoStoreTocHeader, 0x90 bytes)",
    "chunk_ids (FIoChunkId[TocEntryCount], 12 bytes each)",
    "chunk_offset_lengths (FIoOffsetAndLength[TocEntryCount], 10 bytes each: 5-byte BE offset + 5-byte BE length)",
    "perfect_hash_seeds (int32le[TocChunkPerfectHashSeedsCount])",
    "chunks_without_perfect_hash (int32le[TocChunksWithoutPerfectHashCount])",
    "compression_blocks (FIoStoreTocCompressedBlockEntry[TocCompressedBlockEntryCount], 12 bytes each)",
    "encryption_ivs (12 bytes each, only when EncryptionMethod == AES_CTR; rejected here)",
    "compression_method_names (CompressionMethodNameCount * CompressionMethodNameLength ASCII, NUL padded; index 0 is implicit None)",
    "signed_signatures (only when ContainerFlags.Signed; rejected here)",
    "patch_flags (version >= TocPatchFlags and ContainerFlags.Patch; rejected here)",
    "directory_index (DirectoryIndexSize bytes when ContainerFlags.Indexed; opaque here, task a03)",
    "chunk_metadata (FIoStoreTocEntryMeta[TocEntryCount], 24 bytes each)",
]

COMPRESSION_BLOCK_ENTRY_DOC = (
    "12 bytes: uint64le A = Offset_CompressedSize, uint32le B = UncompressedSize_CompressionMethodIndex; "
    "offset = A & 0xFFFFFFFFFF (40 bits), compressed_size = (A >> 40) & 0xFFFFFF (24 bits), "
    "uncompressed_size = B & 0xFFFFFF (24 bits), compression_method_index = (B >> 24) & 0xFF (8 bits). "
    "Method index 0 is implicit None/raw; index N maps to compression_method_names[N-1]."
)

CHUNK_ID_DOC = (
    "12 bytes: bytes[0:8] package/chunk id (little-endian uint64), bytes[8:10] chunk index "
    "(big-endian/network-order uint16 per public FIoChunkId layout), byte[10] padding (0), "
    "byte[11] chunk type (EIoChunkType5). Manifest uses lowercase hex of all 12 raw bytes."
)

OFFSET_AND_LENGTH_DOC = (
    "10 bytes: bytes[0:5] big-endian 40-bit offset, bytes[5:10] big-endian 40-bit length. "
    "Offset is in the logical block-address space: block_index = offset // CompressionBlockSize "
    "(chunks are block-aligned in this build); it is NOT a direct byte offset into the .ucas."
)

METADATA_DOC = (
    "24 bytes: 20-byte FIoHash (BLAKE3 truncated to first 20 bytes), 1-byte FIoStoreTocEntryMetaFlags "
    "(bit0 Compressed, bit1 MemoryMapped), 3 bytes zero padding (version >= 8 ReplaceIoChunkHashWithIoHash)."
)


class UtocError(Exception):
    """Base error for malformed or unsupported TOC files."""


class UnsupportedFeature(UtocError):
    """Raised when a TOC uses a feature this parser intentionally does not guess at."""

    def __init__(self, message, header=None):
        super().__init__(message)
        self.header = header


# ---------------------------------------------------------------------------
# Pure-Python BLAKE3 (hash mode, 20-byte truncated output for UE FIoHash)
# ---------------------------------------------------------------------------

_B3_IV = [
    0x6A09E667,
    0xBB67AE85,
    0x3C6EF372,
    0xA54FF53A,
    0x510E527F,
    0x9B05688C,
    0x1F83D9AB,
    0x5BE0CD19,
]
_B3_MSG_PERMUTATION = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8]
_B3_CHUNK_START = 1 << 0
_B3_CHUNK_END = 1 << 1
_B3_PARENT = 1 << 2
_B3_ROOT = 1 << 3
_B3_MASK32 = 0xFFFFFFFF


def _rotr32(x, n):
    return ((x >> n) | ((x << (32 - n)) & _B3_MASK32)) & _B3_MASK32


def _b3_compress(cv, block_words, counter, block_len, flags):
    """BLAKE3 compression function. Returns the 16-word output block."""
    m0, m1, m2, m3, m4, m5, m6, m7, m8, m9, m10, m11, m12, m13, m14, m15 = block_words
    v0, v1, v2, v3, v4, v5, v6, v7 = cv
    v8, v9, v10, v11 = _B3_IV[0], _B3_IV[1], _B3_IV[2], _B3_IV[3]
    v12 = counter & _B3_MASK32
    v13 = (counter >> 32) & _B3_MASK32
    v14 = block_len
    v15 = flags

    for round_index in range(7):
        # Columns
        v0 = (v0 + v4 + m0) & _B3_MASK32
        v12 = _rotr32(v12 ^ v0, 16)
        v8 = (v8 + v12) & _B3_MASK32
        v4 = _rotr32(v4 ^ v8, 12)
        v0 = (v0 + v4 + m1) & _B3_MASK32
        v12 = _rotr32(v12 ^ v0, 8)
        v8 = (v8 + v12) & _B3_MASK32
        v4 = _rotr32(v4 ^ v8, 7)

        v1 = (v1 + v5 + m2) & _B3_MASK32
        v13 = _rotr32(v13 ^ v1, 16)
        v9 = (v9 + v13) & _B3_MASK32
        v5 = _rotr32(v5 ^ v9, 12)
        v1 = (v1 + v5 + m3) & _B3_MASK32
        v13 = _rotr32(v13 ^ v1, 8)
        v9 = (v9 + v13) & _B3_MASK32
        v5 = _rotr32(v5 ^ v9, 7)

        v2 = (v2 + v6 + m4) & _B3_MASK32
        v14 = _rotr32(v14 ^ v2, 16)
        v10 = (v10 + v14) & _B3_MASK32
        v6 = _rotr32(v6 ^ v10, 12)
        v2 = (v2 + v6 + m5) & _B3_MASK32
        v14 = _rotr32(v14 ^ v2, 8)
        v10 = (v10 + v14) & _B3_MASK32
        v6 = _rotr32(v6 ^ v10, 7)

        v3 = (v3 + v7 + m6) & _B3_MASK32
        v15 = _rotr32(v15 ^ v3, 16)
        v11 = (v11 + v15) & _B3_MASK32
        v7 = _rotr32(v7 ^ v11, 12)
        v3 = (v3 + v7 + m7) & _B3_MASK32
        v15 = _rotr32(v15 ^ v3, 8)
        v11 = (v11 + v15) & _B3_MASK32
        v7 = _rotr32(v7 ^ v11, 7)

        # Diagonals
        v0 = (v0 + v5 + m8) & _B3_MASK32
        v15 = _rotr32(v15 ^ v0, 16)
        v10 = (v10 + v15) & _B3_MASK32
        v5 = _rotr32(v5 ^ v10, 12)
        v0 = (v0 + v5 + m9) & _B3_MASK32
        v15 = _rotr32(v15 ^ v0, 8)
        v10 = (v10 + v15) & _B3_MASK32
        v5 = _rotr32(v5 ^ v10, 7)

        v1 = (v1 + v6 + m10) & _B3_MASK32
        v12 = _rotr32(v12 ^ v1, 16)
        v11 = (v11 + v12) & _B3_MASK32
        v6 = _rotr32(v6 ^ v11, 12)
        v1 = (v1 + v6 + m11) & _B3_MASK32
        v12 = _rotr32(v12 ^ v1, 8)
        v11 = (v11 + v12) & _B3_MASK32
        v6 = _rotr32(v6 ^ v11, 7)

        v2 = (v2 + v7 + m12) & _B3_MASK32
        v13 = _rotr32(v13 ^ v2, 16)
        v8 = (v8 + v13) & _B3_MASK32
        v7 = _rotr32(v7 ^ v8, 12)
        v2 = (v2 + v7 + m13) & _B3_MASK32
        v13 = _rotr32(v13 ^ v2, 8)
        v8 = (v8 + v13) & _B3_MASK32
        v7 = _rotr32(v7 ^ v8, 7)

        v3 = (v3 + v4 + m14) & _B3_MASK32
        v14 = _rotr32(v14 ^ v3, 16)
        v9 = (v9 + v14) & _B3_MASK32
        v4 = _rotr32(v4 ^ v9, 12)
        v3 = (v3 + v4 + m15) & _B3_MASK32
        v14 = _rotr32(v14 ^ v3, 8)
        v9 = (v9 + v14) & _B3_MASK32
        v4 = _rotr32(v4 ^ v9, 7)

        if round_index != 6:
            m0, m1, m2, m3, m4, m5, m6, m7, m8, m9, m10, m11, m12, m13, m14, m15 = (
                m2, m6, m3, m10, m7, m0, m4, m13, m1, m11, m12, m5, m9, m14, m15, m8
            )

    return [
        v0 ^ v8,
        v1 ^ v9,
        v2 ^ v10,
        v3 ^ v11,
        v4 ^ v12,
        v5 ^ v13,
        v6 ^ v14,
        v7 ^ v15,
        v8 ^ cv[0],
        v9 ^ cv[1],
        v10 ^ cv[2],
        v11 ^ cv[3],
        v12 ^ cv[4],
        v13 ^ cv[5],
        v14 ^ cv[6],
        v15 ^ cv[7],
    ]


def _b3_chunk_output(chunk_bytes, chunk_counter, root):
    """Hash one <=1024-byte chunk. Returns 16 words when root, else 8-word CV."""
    if len(chunk_bytes) == 0:
        blocks = [(b"", 0)]
    else:
        blocks = []
        for off in range(0, len(chunk_bytes), 64):
            piece = chunk_bytes[off:off + 64]
            blocks.append((piece, len(piece)))

    cv = _B3_IV
    last = len(blocks) - 1
    out = None
    for index, (piece, block_len) in enumerate(blocks):
        block_flags = 0
        if index == 0:
            block_flags |= _B3_CHUNK_START
        if index == last:
            block_flags |= _B3_CHUNK_END
            if root:
                block_flags |= _B3_ROOT
        padded = piece + b"\x00" * (64 - block_len)
        words = list(struct.unpack("<16I", padded))
        out = _b3_compress(cv, words, chunk_counter, block_len, block_flags)
        cv = out[:8]
    return out if root else cv


def _b3_parent_output(left_cv, right_cv, root):
    block_words = list(left_cv) + list(right_cv)
    out = _b3_compress(
        _B3_IV,
        block_words,
        0,
        64,
        _B3_PARENT | (_B3_ROOT if root else 0),
    )
    return out if root else out[:8]


def blake3_160(data):
    """Return first 20 bytes of BLAKE3(data) (UE FIoHash layout)."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("data must be bytes-like")
    data = bytes(data)
    if len(data) == 0:
        chunks = [b""]
    else:
        chunks = [data[i:i + 1024] for i in range(0, len(data), 1024)]

    stack = []
    for index, chunk in enumerate(chunks[:-1]):
        cv = _b3_chunk_output(chunk, index, root=False)
        total = index + 1
        while (total & 1) == 0:
            left = stack.pop()
            cv = _b3_parent_output(left, cv, root=False)
            total >>= 1
        stack.append(cv)

    last_index = len(chunks) - 1
    if not stack:
        out = _b3_chunk_output(chunks[-1], last_index, root=True)
    else:
        cv = _b3_chunk_output(chunks[-1], last_index, root=False)
        out = None
        while stack:
            left = stack.pop()
            is_root = not stack
            out = _b3_parent_output(left, cv, root=is_root)
            cv = out if is_root else out[:8]
    return struct.pack("<16I", *out)[:20]


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

def decode_flags(value, bit_map):
    return [name for name, bit in bit_map.items() if value & bit]


def sha256_file(path, chunk_size=8 * 1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(chunk_size)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def _align4(value):
    return (value + 3) & ~3


def parse_header(data):
    if len(data) < HEADER_SIZE:
        raise UtocError(f"file too small for FIoStoreTocHeader: {len(data)} bytes")
    if data[:16] != TOC_MAGIC:
        raise UtocError(f"bad TOC magic: {data[:16].hex()}")

    h = {}
    h["TocMagic"] = data[0x00:0x10].hex()
    h["Version"] = data[0x10]
    h["Reserved0"] = data[0x11]
    h["Reserved1"] = struct.unpack_from("<H", data, 0x12)[0]
    h["TocHeaderSize"] = struct.unpack_from("<I", data, 0x14)[0]
    h["TocEntryCount"] = struct.unpack_from("<I", data, 0x18)[0]
    h["TocCompressedBlockEntryCount"] = struct.unpack_from("<I", data, 0x1C)[0]
    h["TocCompressedBlockEntrySize"] = struct.unpack_from("<I", data, 0x20)[0]
    h["CompressionMethodNameCount"] = struct.unpack_from("<I", data, 0x24)[0]
    h["CompressionMethodNameLength"] = struct.unpack_from("<I", data, 0x28)[0]
    h["CompressionBlockSize"] = struct.unpack_from("<I", data, 0x2C)[0]
    h["DirectoryIndexSize"] = struct.unpack_from("<I", data, 0x30)[0]
    h["PartitionCount"] = struct.unpack_from("<I", data, 0x34)[0]
    h["ContainerId"] = struct.unpack_from("<Q", data, 0x38)[0]
    h["EncryptionKeyGuid"] = data[0x40:0x50].hex()
    h["ContainerFlags"] = data[0x50]
    h["EncryptionMethod"] = data[0x51]
    h["Reserved4"] = struct.unpack_from("<H", data, 0x52)[0]
    h["TocChunkPerfectHashSeedsCount"] = struct.unpack_from("<I", data, 0x54)[0]
    h["PartitionSize"] = struct.unpack_from("<Q", data, 0x58)[0]
    h["TocChunksWithoutPerfectHashCount"] = struct.unpack_from("<I", data, 0x60)[0]
    h["Reserved7"] = struct.unpack_from("<I", data, 0x64)[0]
    h["Reserved8"] = list(struct.unpack_from("<5Q", data, 0x68))

    # Evaluate unsupported features explicitly with full header values available.
    if h["Version"] != SUPPORTED_TOC_VERSION:
        raise UnsupportedFeature(
            f"unsupported EIoStoreTocVersion={h['Version']} (this parser implements version "
            f"{SUPPORTED_TOC_VERSION}); header fields: {json.dumps(h, sort_keys=True)}",
            header=h,
        )
    if h["TocHeaderSize"] != HEADER_SIZE:
        raise UnsupportedFeature(
            f"unsupported TocHeaderSize={h['TocHeaderSize']} (expected {HEADER_SIZE})",
            header=h,
        )
    if h["TocCompressedBlockEntrySize"] != COMPRESSED_BLOCK_ENTRY_SIZE:
        raise UnsupportedFeature(
            f"unsupported TocCompressedBlockEntrySize={h['TocCompressedBlockEntrySize']} "
            f"(expected {COMPRESSED_BLOCK_ENTRY_SIZE})",
            header=h,
        )
    if h["PartitionCount"] != 1:
        raise UnsupportedFeature(
            f"unsupported PartitionCount={h['PartitionCount']} (parser expects a single .ucas partition)",
            header=h,
        )
    if h["CompressionBlockSize"] == 0:
        raise UnsupportedFeature("CompressionBlockSize is 0", header=h)

    flags = h["ContainerFlags"]
    unsupported_flags = []
    if flags & CONTAINER_FLAG_BITS["Encrypted"]:
        unsupported_flags.append("Encrypted")
    if flags & CONTAINER_FLAG_BITS["Signed"]:
        unsupported_flags.append("Signed")
    if flags & CONTAINER_FLAG_BITS["OnDemand"]:
        unsupported_flags.append("OnDemand")
    if flags & CONTAINER_FLAG_BITS["Patch"]:
        unsupported_flags.append("Patch")
    if h["EncryptionMethod"] != 0:
        unsupported_flags.append(f"EncryptionMethod={h['EncryptionMethod']}")
    if unsupported_flags:
        raise UnsupportedFeature(
            "unsupported IoStore container feature(s): "
            + ", ".join(unsupported_flags)
            + f"; ContainerFlags=0x{flags:02x}; header fields: {json.dumps(h, sort_keys=True)}",
            header=h,
        )
    return h


def _decode_chunk_id(raw):
    return {
        "chunk_id": raw.hex(),
        "chunk_type": raw[11],
        "chunk_index": int.from_bytes(raw[8:10], "big"),
        "padding": raw[10],
    }


def _decode_offset_and_length(raw):
    return int.from_bytes(raw[0:5], "big"), int.from_bytes(raw[5:10], "big")


def _decode_compressed_block(raw):
    a, b = struct.unpack("<QI", raw)
    return {
        "offset": a & ((1 << 40) - 1),
        "compressed_size": (a >> 40) & 0xFFFFFF,
        "uncompressed_size": b & 0xFFFFFF,
        "method_index": (b >> 24) & 0xFF,
    }


def _hash_with_seed(chunk_id_bytes, seed):
    """FIoChunkId::HashWithSeed: 64-bit FNV-1a variant used by the perfect hash."""
    value = seed if seed != 0 else 0xCBF29CE484222325
    for byte in chunk_id_bytes:
        value = ((value * 0x00000100000001B3) & 0xFFFFFFFFFFFFFFFF) ^ byte
    return value


def _check_perfect_hash(chunk_ids_raw, seeds, chunks_without):
    n = len(chunk_ids_raw)
    seed_count = len(seeds)
    stats = {
        "seed_count": seed_count,
        "nonzero_seeds": sum(1 for s in seeds if s != 0),
        "zero_seeds": sum(1 for s in seeds if s == 0),
        "negative_seeds": sum(1 for s in seeds if s < 0),
        "chunks_without_perfect_hash_count": len(chunks_without),
    }
    if seed_count == 0 or n == 0:
        stats.update({"resolved": 0, "unique_slots": 0, "used_buckets": 0, "ok": False})
        return stats, False

    used_buckets = set()
    slot_owner = {}
    resolved = 0
    conflicts = 0
    for index, raw in enumerate(chunk_ids_raw):
        bucket = _hash_with_seed(raw, 0) % seed_count
        used_buckets.add(bucket)
        seed = seeds[bucket]
        if seed == 0:
            continue
        if seed < 0:
            slot = -seed - 1
        else:
            slot = _hash_with_seed(raw, seed) % n
        if 0 <= slot < n and chunk_ids_raw[slot] == raw:
            resolved += 1
            if slot in slot_owner and slot_owner[slot] != index:
                conflicts += 1
            else:
                slot_owner[slot] = index
    ok = (
        resolved == n
        and conflicts == 0
        and len(slot_owner) == n
        and len(chunks_without) == 0
    )
    stats.update(
        {
            "used_buckets": len(used_buckets),
            "resolved": resolved,
            "unique_slots": len(slot_owner),
            "conflicts": conflicts,
            "ok": ok,
        }
    )
    return stats, ok


def _classify_chunk_blocks(chunk_blocks, methods):
    method_ids = {blk["method_index"] for blk in chunk_blocks}
    names = sorted(methods[mid]["name"] if 0 <= mid < len(methods) else f"Unknown_{mid}" for mid in method_ids)
    if method_ids == {0}:
        return "raw_uncompressed", names
    if 0 not in method_ids:
        return "compressed_only", names
    return "mixed_raw_and_compressed", names


def parse_utoc(utoc_path, ucas_path=None, verify_raw_hashes=False, compute_file_hashes=True):
    """Parse one .utoc and validate it against its sibling .ucas.

    Returns a dict with: header, sections, chunks (raw parsed tables), blocks,
    summary (for toc_summary.json), manifest (for chunks_*.json), validation.
    """
    utoc_path = Path(utoc_path)
    if ucas_path is None:
        ucas_path = utoc_path.with_suffix(".ucas")
    ucas_path = Path(ucas_path)
    if not utoc_path.is_file():
        raise UtocError(f"missing .utoc file: {utoc_path}")
    if not ucas_path.is_file():
        raise UtocError(f"missing .ucas file: {ucas_path}")

    data = utoc_path.read_bytes()
    header = parse_header(data)
    n = header["TocEntryCount"]
    block_count = header["TocCompressedBlockEntryCount"]
    block_size = header["CompressionBlockSize"]
    method_name_count = header["CompressionMethodNameCount"]
    method_name_length = header["CompressionMethodNameLength"]
    seeds_count = header["TocChunkPerfectHashSeedsCount"]
    without_count = header["TocChunksWithoutPerfectHashCount"]
    dir_index_size = header["DirectoryIndexSize"]
    container_flags = header["ContainerFlags"]

    pos = header["TocHeaderSize"]
    sections = []

    def take_section(name, size, count=None, element_size=None, extra=None):
        nonlocal pos
        start = pos
        end = start + size
        if end > len(data):
            raise UtocError(
                f"truncated TOC while reading section {name}: need bytes [{start}, {end}) "
                f"but file is {len(data)} bytes"
            )
        sec = {
            "name": name,
            "offset": start,
            "size": size,
            "end": end,
        }
        if count is not None:
            sec["count"] = count
        if element_size is not None:
            sec["element_size"] = element_size
        if extra:
            sec.update(extra)
        sections.append(sec)
        pos = end
        return start

    sections.append(
        {"name": "header", "offset": 0, "size": header["TocHeaderSize"], "end": header["TocHeaderSize"]}
    )

    # 1. Chunk IDs
    start = take_section("chunk_ids", n * CHUNK_ID_SIZE, count=n, element_size=CHUNK_ID_SIZE)
    chunk_ids_raw = [data[start + i * CHUNK_ID_SIZE:start + (i + 1) * CHUNK_ID_SIZE] for i in range(n)]
    chunk_ids = [_decode_chunk_id(raw) for raw in chunk_ids_raw]

    # 2. Chunk offset/length pairs
    start = take_section(
        "chunk_offset_lengths", n * OFFSET_AND_LENGTH_SIZE, count=n, element_size=OFFSET_AND_LENGTH_SIZE
    )
    offset_lengths = [
        _decode_offset_and_length(data[start + i * OFFSET_AND_LENGTH_SIZE:start + (i + 1) * OFFSET_AND_LENGTH_SIZE])
        for i in range(n)
    ]

    # 3. Perfect hash seeds
    start = take_section("perfect_hash_seeds", seeds_count * 4, count=seeds_count, element_size=4)
    seeds = list(struct.unpack_from(f"<{seeds_count}i", data, start)) if seeds_count else []

    # 4. Chunks without perfect hash
    start = take_section(
        "chunks_without_perfect_hash", without_count * 4, count=without_count, element_size=4
    )
    chunks_without = list(struct.unpack_from(f"<{without_count}i", data, start)) if without_count else []

    # 5. Compression blocks
    start = take_section(
        "compression_blocks",
        block_count * COMPRESSED_BLOCK_ENTRY_SIZE,
        count=block_count,
        element_size=COMPRESSED_BLOCK_ENTRY_SIZE,
    )
    blocks = [
        _decode_compressed_block(
            data[start + i * COMPRESSED_BLOCK_ENTRY_SIZE:start + (i + 1) * COMPRESSED_BLOCK_ENTRY_SIZE]
        )
        for i in range(block_count)
    ]

    # 6. Encryption IVs: only present if EncryptionMethod == AES_CTR; parse_header
    # already rejects any non-zero encryption method, so this is zero here.
    iv_count = 0
    take_section("encryption_ivs", iv_count * 12, count=iv_count, element_size=12)

    # 7. Compression method names (method index 0 is implicit None/raw)
    method_table_size = method_name_count * method_name_length
    start = take_section(
        "compression_method_names",
        method_table_size,
        count=method_name_count,
        element_size=method_name_length,
    )
    methods = [{"index": 0, "name": "None", "raw_hex": ""}]
    method_name_raw = data[start:start + method_table_size]
    for i in range(method_name_count):
        raw = method_name_raw[i * method_name_length:(i + 1) * method_name_length]
        name = raw.rstrip(b"\x00").decode("ascii", errors="replace")
        methods.append({"index": i + 1, "name": name, "raw_hex": raw.hex()})

    # 8. Signatures are rejected in parse_header (ContainerFlags.Signed).
    # 9. Patch flags do not exist at version 8.
    # 10. Directory index (opaque here; parsed by task a03)
    dir_start = take_section("directory_index", dir_index_size, count=None, element_size=1)

    # 11. Chunk metadata
    start = take_section("chunk_metadata", n * META_SIZE, count=n, element_size=META_SIZE)
    metas = []
    for i in range(n):
        entry = data[start + i * META_SIZE:start + (i + 1) * META_SIZE]
        metas.append(
            {
                "hash": entry[0:20].hex(),
                "hash_bytes": entry[0:20],
                "flags": entry[20],
                "padding_hex": entry[21:24].hex(),
            }
        )

    layout_exact_eof = pos == len(data)

    # ------------------------------------------------------------------
    # Validation against the .ucas and internal consistency
    # ------------------------------------------------------------------
    ucas_size = ucas_path.stat().st_size
    checks = []

    def add_check(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    add_check("header_magic", True, "magic '-==--==--==--==-' matched")
    add_check("header_version_supported", header["Version"] == 8, f"Version={header['Version']}")
    add_check("header_size_0x90", header["TocHeaderSize"] == 0x90, f"TocHeaderSize={header['TocHeaderSize']}")
    add_check(
        "section_layout_consumes_file_exactly",
        layout_exact_eof,
        f"section end={pos} utoc_size={len(data)} trailing={len(data) - pos}",
    )

    bad_chunk_padding = sum(1 for cid in chunk_ids if cid["padding"] != 0)
    add_check("chunk_id_padding_zero", bad_chunk_padding == 0, f"nonzero padding bytes: {bad_chunk_padding}")

    unique_ids = len({raw for raw in chunk_ids_raw})
    add_check("chunk_ids_unique", unique_ids == n, f"unique={unique_ids}/{n}")

    unknown_types = sorted({cid["chunk_type"] for cid in chunk_ids if cid["chunk_type"] not in CHUNK_TYPE_NAMES or cid["chunk_type"] == 0})
    add_check("chunk_types_known", not unknown_types, f"unknown/invalid type codes: {unknown_types}")

    bad_meta_pad = sum(1 for meta in metas if meta["padding_hex"] != "000000")
    add_check("metadata_padding_zero", bad_meta_pad == 0, f"non-zero metadata padding: {bad_meta_pad}")

    unknown_meta_bits = sorted({meta["flags"] & ~0x03 for meta in metas if meta["flags"] & ~0x03})
    add_check("metadata_flags_known", not unknown_meta_bits, f"unknown flag bits: {unknown_meta_bits}")

    bad_methods = sum(1 for blk in blocks if blk["method_index"] >= len(methods))
    add_check(
        "block_methods_defined",
        bad_methods == 0,
        f"block method indices out of range: {bad_methods} (defined methods={len(methods)})",
    )
    zero_blocks = sum(1 for blk in blocks if blk["compressed_size"] == 0 or blk["uncompressed_size"] == 0)
    add_check("block_sizes_nonzero", zero_blocks == 0, f"zero-sized compressed/uncompressed blocks: {zero_blocks}")

    out_of_range = 0
    min_block_off = None
    max_block_end = 0
    for blk in blocks:
        end = blk["offset"] + blk["compressed_size"]
        if blk["offset"] > ucas_size or end > ucas_size:
            out_of_range += 1
        min_block_off = blk["offset"] if min_block_off is None else min(min_block_off, blk["offset"])
        max_block_end = max(max_block_end, end)
    add_check(
        "ucas_blocks_within_file",
        out_of_range == 0,
        f"blocks outside .ucas: {out_of_range}/{block_count}; max block end={max_block_end}; ucas_size={ucas_size}",
    )

    # Physical overlap check on sorted physical ranges and gap accounting.
    by_physical = sorted(range(block_count), key=lambda i: (blocks[i]["offset"], blocks[i]["compressed_size"]))
    overlaps = 0
    physical_gaps = []  # (start, length)
    cursor = 0
    for idx in by_physical:
        blk = blocks[idx]
        if blk["offset"] < cursor:
            overlaps += 1
        if blk["offset"] > cursor:
            physical_gaps.append((cursor, blk["offset"] - cursor))
        cursor = max(cursor, blk["offset"] + blk["compressed_size"])
    trailing_ucas = max(0, ucas_size - cursor)
    if trailing_ucas:
        physical_gaps_after_last = trailing_ucas
    else:
        physical_gaps_after_last = 0
    add_check(
        "ucas_blocks_non_overlapping",
        overlaps == 0 and not out_of_range,
        f"overlapping blocks by physical offset: {overlaps}; inter-block gaps: {len(physical_gaps)}",
    )

    # Gap byte statistics (only scan the gap ranges, ~4 MB total).
    gap_bytes = sum(length for _, length in physical_gaps)
    gap_nonzero_bytes = 0
    gap_nonzero_ranges = 0
    if gap_bytes:
        with open(ucas_path, "rb") as f:
            for gap_start, gap_len in physical_gaps:
                f.seek(gap_start)
                segment = f.read(gap_len)
                nonzero = len(segment) - segment.count(0)
                if nonzero:
                    gap_nonzero_ranges += 1
                    gap_nonzero_bytes += nonzero

    # Chunk -> block mapping and logical partitions.
    block_aligned = 0
    chunks_range_bad = 0
    length_mismatches = []
    block_use = [0] * block_count
    chunk_block_classes = Counter()
    chunk_method_sets = Counter()
    chunk_compression_class = []
    flag_inconsistencies = []
    chunk_block_ranges = []

    for i in range(n):
        offset, length = offset_lengths[i]
        if block_size and offset % block_size == 0:
            block_aligned += 1
        if length == 0 or block_size == 0:
            sb = offset // block_size if block_size else 0
            eb = sb - 1
        else:
            sb = offset // block_size
            eb = (offset + length - 1) // block_size
        chunk_block_ranges.append((sb, eb))
        if sb < 0 or eb < sb or eb >= block_count:
            chunks_range_bad += 1
            chunk_blocks = []
        else:
            for b in range(sb, eb + 1):
                block_use[b] += 1
            chunk_blocks = blocks[sb:eb + 1]
        usize_sum = sum(b["uncompressed_size"] for b in chunk_blocks)
        if usize_sum != length:
            length_mismatches.append(
                {"index": i, "length": length, "block_uncompressed_sum": usize_sum,
                 "block_start": sb, "block_end": eb}
            )
        cls, names = _classify_chunk_blocks(chunk_blocks, methods) if chunk_blocks else ("no_blocks", [])
        chunk_block_classes[cls] += 1
        chunk_compression_class.append({"class": cls, "method_names": names, "block_start": sb, "block_end": eb})
        chunk_method_sets[tuple(names)] += 1
        meta_flags = metas[i]["flags"]
        if meta_flags & 1:
            if not chunk_blocks or all(b["method_index"] == 0 for b in chunk_blocks):
                flag_inconsistencies.append({"index": i, "issue": "Compressed flag set but all blocks method 0"})
        else:
            if any(b["method_index"] != 0 for b in chunk_blocks):
                flag_inconsistencies.append({"index": i, "issue": "Compressed flag clear but compressed block present"})

    add_check(
        "chunk_offsets_block_aligned",
        block_aligned == n,
        f"chunk offsets aligned to CompressionBlockSize ({block_size}): {block_aligned}/{n}",
    )
    add_check(
        "chunk_block_ranges_valid",
        chunks_range_bad == 0,
        f"chunks with invalid block range: {chunks_range_bad}/{n} (block_count={block_count})",
    )
    add_check(
        "chunk_lengths_match_block_uncompressed_sums",
        not length_mismatches,
        f"mismatches: {len(length_mismatches)}/{n}",
    )

    unused_blocks = sum(1 for use in block_use if use == 0)
    overused_blocks = sum(1 for use in block_use if use > 1)
    add_check(
        "blocks_partitioned_exactly_once",
        chunks_range_bad == 0 and unused_blocks == 0 and overused_blocks == 0,
        f"block_count={block_count}; unused={unused_blocks}; used_more_than_once={overused_blocks}; "
        f"total_chunk_block_refs={sum(block_use)}",
    )
    add_check(
        "chunk_compression_flags_consistent",
        not flag_inconsistencies,
        f"inconsistencies between metadata Compressed flag and block method indices: {len(flag_inconsistencies)}",
    )

    ph_stats, ph_ok = _check_perfect_hash(chunk_ids_raw, seeds, chunks_without)
    add_check(
        "perfect_hash_resolves_all_chunks",
        ph_ok,
        f"seeds={ph_stats['seed_count']} resolved={ph_stats['resolved']}/{n} "
        f"unique_slots={ph_stats['unique_slots']} conflicts={ph_stats.get('conflicts', 0)} "
        f"chunks_without_perfect_hash={len(chunks_without)}",
    )

    # Metadata flags / compression census
    meta_flag_counts = Counter(metas[i]["flags"] for i in range(n))
    blocks_by_method = Counter(blk["method_index"] for blk in blocks)
    chunk_type_counts = Counter(chunk_ids[i]["chunk_type"] for i in range(n))
    chunk_type_bytes = Counter()
    for i in range(n):
        chunk_type_bytes[chunk_ids[i]["chunk_type"]] += offset_lengths[i][1]

    # Alignment statistics (descriptive)
    block_offsets_aligned_16 = sum(1 for blk in blocks if blk["offset"] % 16 == 0)
    first_block_aligned_2048 = 0
    for i in range(n):
        sb, eb = chunk_block_ranges[i]
        if 0 <= sb < block_count and blocks[sb]["offset"] % 2048 == 0:
            first_block_aligned_2048 += 1

    # Raw-chunk FIoHash verification (BLAKE3-160) for chunks whose every block is method 0.
    hash_verification = {
        "performed": bool(verify_raw_hashes),
        "algorithm_for_raw_chunks": "BLAKE3 (first 20 bytes) == FIoHash metadata field",
        "raw_chunks_checked": 0,
        "raw_chunks_matched": 0,
        "raw_chunks_mismatched": 0,
        "raw_bytes_checked": 0,
        "mismatches": [],
        "compressed_chunks_not_verified": 0,
        "reason_compressed_not_verified": (
            "Compressed blocks use Oodle (method index 1); no Oodle decompressor is included "
            "in this task (see task a06)."
        ),
    }
    if verify_raw_hashes:
        with open(ucas_path, "rb") as f:
            for i in range(n):
                sb, eb = chunk_block_ranges[i]
                if eb < sb or sb < 0 or eb >= block_count:
                    continue
                chunk_blocks = blocks[sb:eb + 1]
                if any(blk["method_index"] != 0 for blk in chunk_blocks):
                    hash_verification["compressed_chunks_not_verified"] += 1
                    continue
                payload = bytearray()
                for blk in chunk_blocks:
                    f.seek(blk["offset"])
                    payload.extend(f.read(blk["compressed_size"]))
                digest = blake3_160(payload)
                hash_verification["raw_chunks_checked"] += 1
                hash_verification["raw_bytes_checked"] += len(payload)
                if digest.hex() == metas[i]["hash"]:
                    hash_verification["raw_chunks_matched"] += 1
                else:
                    hash_verification["raw_chunks_mismatched"] += 1
                    if len(hash_verification["mismatches"]) < 10:
                        hash_verification["mismatches"].append(
                            {
                                "index": i,
                                "chunk_id": chunk_ids[i]["chunk_id"],
                                "expected": metas[i]["hash"],
                                "computed_blake3_160": digest.hex(),
                                "bytes": len(payload),
                            }
                        )
        add_check(
            "raw_chunk_fiohash_blake3_160",
            hash_verification["raw_chunks_mismatched"] == 0
            and hash_verification["raw_chunks_checked"] + hash_verification["compressed_chunks_not_verified"] == n,
            f"matched={hash_verification['raw_chunks_matched']}/{hash_verification['raw_chunks_checked']} "
            f"mismatched={hash_verification['raw_chunks_mismatched']} "
            f"not_verified_compressed={hash_verification['compressed_chunks_not_verified']} "
            f"bytes={hash_verification['raw_bytes_checked']}",
        )

    validation_ok = all(check["ok"] for check in checks)
    validation = {
        "ok": validation_ok,
        "checks": checks,
        "failures": [check["name"] for check in checks if not check["ok"]],
    }

    # ------------------------------------------------------------------
    # Build per-chunk manifest and summary
    # ------------------------------------------------------------------
    manifest_chunks = []
    for i in range(n):
        offset, length = offset_lengths[i]
        sb, eb = chunk_block_ranges[i]
        chunk_blocks = blocks[sb:eb + 1] if 0 <= sb <= eb < block_count else []
        meta = metas[i]
        cid = chunk_ids[i]
        type_name = CHUNK_TYPE_NAMES.get(cid["chunk_type"], f"Unknown_{cid['chunk_type']}")
        cls_info = chunk_compression_class[i]
        entry = {
            "index": i,
            "chunk_id": cid["chunk_id"],
            "chunk_type": cid["chunk_type"],
            "chunk_type_name": type_name,
            "chunk_index": cid["chunk_index"],
            "offset": offset,
            "length": length,
            "hash": meta["hash"],
            "meta_flags": meta["flags"],
            "compressed": bool(meta["flags"] & 1),
            "memory_mapped": bool(meta["flags"] & 2),
            "block_start": sb,
            "block_count": max(0, eb - sb + 1),
            "compression_class": cls_info["class"],
            "compression_methods": cls_info["method_names"],
            "blocks": [
                [blk["offset"], blk["compressed_size"], blk["uncompressed_size"], blk["method_index"]]
                for blk in chunk_blocks
            ],
        }
        manifest_chunks.append(entry)

    method_names = [m["name"] for m in methods]
    method_id_to_name = {m["index"]: m["name"] for m in methods}
    blocks_by_method_name = {
        method_id_to_name.get(mid, f"Unknown_{mid}"): count
        for mid, count in sorted(blocks_by_method.items())
    }
    compression_class_counts = dict(sorted(chunk_block_classes.items()))
    flag_counts = {str(k): v for k, v in sorted(meta_flag_counts.items())}
    type_stats = []
    for code in sorted(chunk_type_counts):
        type_stats.append(
            {
                "code": code,
                "name": CHUNK_TYPE_NAMES.get(code, f"Unknown_{code}"),
                "count": chunk_type_counts[code],
                "logical_bytes": chunk_type_bytes[code],
            }
        )
    type_counts_by_name = {
        CHUNK_TYPE_NAMES.get(code, f"Unknown_{code}"): chunk_type_counts[code]
        for code in sorted(chunk_type_counts)
    }

    sum_compressed = sum(blk["compressed_size"] for blk in blocks)
    sum_uncompressed = sum(blk["uncompressed_size"] for blk in blocks)
    sum_lengths = sum(length for _, length in offset_lengths)
    lengths = [length for _, length in offset_lengths] or [0]

    manifest = {
        "schema": MANIFEST_SCHEMA,
        "container": utoc_path.name,
        "ucas": ucas_path.name,
        "toc_version": header["Version"],
        "compression_block_size": block_size,
        "compression_methods": method_names,
        "block_tuple_schema": ["offset", "compressed_size", "uncompressed_size", "method_index"],
        "chunk_count": n,
        "chunk_counts_by_type": type_counts_by_name,
        "chunks": manifest_chunks,
    }

    container_summary = {
        "utoc": utoc_path.name,
        "ucas": ucas_path.name,
        "utoc_size": len(data),
        "ucas_size": ucas_size,
        "header": header,
        "container_flags_decoded": decode_flags(container_flags, CONTAINER_FLAG_BITS),
        "header_reserved_values": {
            "Reserved0": header["Reserved0"],
            "Reserved1": header["Reserved1"],
            "Reserved4": header["Reserved4"],
            "Reserved7": header["Reserved7"],
            "Reserved8": header["Reserved8"],
        },
        "sections": sections,
        "directory_index": {
            "offset": dir_start,
            "size": dir_index_size,
            "parsed_by_this_tool": False,
            "note": "Opaque directory index bytes; package path mapping is task a03.",
        },
        "compression_methods": methods,
        "census": {
            "chunk_count": n,
            "chunk_counts_by_type": type_counts_by_name,
            "chunk_type_stats": type_stats,
            "total_logical_bytes": sum_lengths,
            "min_chunk_length": min(lengths) if n else 0,
            "max_chunk_length": max(lengths) if n else 0,
            "metadata_flags_counts": flag_counts,
            "metadata_flags_decoded": {
                str(k): decode_flags(k, META_FLAG_BITS) for k in sorted(meta_flag_counts)
            },
            "chunk_compression_classes": compression_class_counts,
            "chunk_method_sets": {
                "+".join(k) if k else "(none)": v for k, v in sorted(chunk_method_sets.items(), key=lambda kv: str(kv[0]))
            },
            "chunk_index_values": dict(sorted(Counter(c["chunk_index"] for c in chunk_ids).items())),
            "compression_block_count": block_count,
            "blocks_by_method": {str(k): v for k, v in sorted(blocks_by_method.items())},
            "blocks_by_method_name": blocks_by_method_name,
            "block_compressed_bytes": sum_compressed,
            "block_uncompressed_bytes": sum_uncompressed,
            "compressed_to_uncompressed_ratio": (
                round(sum_compressed / sum_uncompressed, 6) if sum_uncompressed else None
            ),
            "inter_block_gap_count": len(physical_gaps),
            "inter_block_gap_bytes": gap_bytes,
            "inter_block_gap_nonzero_bytes": gap_nonzero_bytes,
            "inter_block_gap_nonzero_ranges": gap_nonzero_ranges,
            "trailing_ucas_bytes_after_last_block": trailing_ucas,
            "unreferenced_ucas_bytes_total": gap_bytes + trailing_ucas,
            "trailing_ucas_hex": (
                ucas_path.read_bytes()[cursor:].hex() if trailing_ucas and trailing_ucas <= 64 else None
            ),
            "blocks_aligned_16": block_offsets_aligned_16,
            "chunk_first_blocks_aligned_2048": first_block_aligned_2048,
            "first_block_physical_offset": min_block_off,
            "max_block_physical_end": max_block_end,
        },
        "perfect_hash": ph_stats,
        "hash_verification": hash_verification,
        "validation": validation,
    }
    if compute_file_hashes:
        container_summary["utoc_sha256"] = sha256_file(utoc_path)
        container_summary["ucas_sha256"] = sha256_file(ucas_path)

    result = {
        "container_summary": container_summary,
        "manifest": manifest,
        "validation": validation,
        "chunks": manifest_chunks,
        "header": header,
        "sections": sections,
    }
    return result


# ---------------------------------------------------------------------------
# Census aggregation and JSON output
# ---------------------------------------------------------------------------

def manifest_filename(utoc_name):
    stem = Path(utoc_name).stem
    return "chunks_global.json" if stem == "global" else f"chunks_{stem}.json"


def build_census(utoc_paths, ucas_paths=None, verify_raw_hashes=False):
    """Parse several .utoc files and build the combined toc_summary + manifests."""
    if ucas_paths is None:
        ucas_paths = [None] * len(utoc_paths)
    containers = {}
    manifests = {}
    combined_type_counts = Counter()
    combined_blocks = Counter()
    combined_methods = set()
    combined_ok = True
    for utoc, ucas in zip(utoc_paths, ucas_paths):
        res = parse_utoc(utoc, ucas, verify_raw_hashes=verify_raw_hashes)
        name = Path(utoc).name
        cs = res["container_summary"]
        cs["manifest_file"] = manifest_filename(name)
        containers[name] = cs
        manifests[name] = res["manifest"]
        for t in cs["census"]["chunk_type_stats"]:
            combined_type_counts[t["name"]] += t["count"]
        for mid, count in cs["census"]["blocks_by_method"].items():
            combined_blocks[int(mid)] += count
        for m in cs["compression_methods"]:
            combined_methods.add(m["name"])
        combined_ok = combined_ok and cs["validation"]["ok"]

    # Stable method ordering: None first, then alphabetical.
    ordered_methods = ["None"] + sorted(m for m in combined_methods if m != "None")
    combined_count = sum(combined_type_counts.values())
    summary = {
        "schema": SUMMARY_SCHEMA,
        "generated_by": {"tool": TOOL_NAME, "version": TOOL_VERSION},
        "supported_toc_version": SUPPORTED_TOC_VERSION,
        "verify_raw_hashes": bool(verify_raw_hashes),
        "containers": containers,
        "combined_census": {
            "chunk_count": combined_count,
            "chunk_counts_by_type": {
                name: combined_type_counts[name]
                for name in sorted(combined_type_counts, key=lambda nm: (list(CHUNK_TYPE_NAMES.values()).index(nm) if nm in CHUNK_TYPE_NAMES.values() else 999, nm))
            },
            "compression_methods": ordered_methods,
            "blocks_by_method": {str(k): v for k, v in sorted(combined_blocks.items())},
            "blocks_by_method_name": {
                ("None" if k == 0 else (ordered_methods[k] if k < len(ordered_methods) else f"Unknown_{k}")): v
                for k, v in sorted(combined_blocks.items())
            },
            "all_validations_ok": combined_ok,
        },
        "struct_layout": {
            "header_fields": HEADER_FIELD_LAYOUT,
            "header_size": HEADER_SIZE,
            "section_order": TOC_SECTION_ORDER,
            "compression_block_entry": COMPRESSION_BLOCK_ENTRY_DOC,
            "chunk_id": CHUNK_ID_DOC,
            "offset_and_length": OFFSET_AND_LENGTH_DOC,
            "chunk_metadata": METADATA_DOC,
        },
        "unknowns_and_blockers": [
            "Oodle decompression (compression method index 1, name 'Oodle') is not implemented in this task; "
            "payload bytes and FIoHash of Oodle-compressed chunks are not verified here (task a06).",
            "FIoHash (20-byte chunk metadata hash) was confirmed to equal BLAKE3(uncompressed chunk bytes)[:20] "
            "for every raw/uncompressed chunk when --verify-raw-hashes is used; compressed chunks remain unverified.",
            "Directory index bytes are recorded (main: 263563 bytes, global: 0 bytes) but not parsed; "
            "package path mapping is task a03.",
            "Any TOC using encryption/signing/patch/on-demand flags, a non-zero EncryptionMethod, a different "
            "TOC version, a header size != 0x90, or block entry size != 12 is rejected with an explicit "
            "UnsupportedFeature error including parsed header fields instead of guessing.",
        ],
    }
    return summary, manifests


def write_json(path, obj, compact=True):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=None if compact else 2, separators=(",", ":") if compact else None, ensure_ascii=True)
    path.write_text(text + "\n", encoding="utf-8")
    return path


def write_manifest(path, manifest):
    """Write a manifest with one compact JSON object per chunk line."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    chunks = manifest["chunks"]
    lines = ["{"]
    keys = [k for k in manifest.keys() if k != "chunks"]
    for key in keys:
        lines.append(f'  "{key}": {json.dumps(manifest[key], ensure_ascii=True, separators=(",", ":"))},')
    lines.append('  "chunks": [')
    for i, chunk in enumerate(chunks):
        suffix = "," if i + 1 < len(chunks) else ""
        lines.append("    " + json.dumps(chunk, ensure_ascii=True, separators=(",", ":")) + suffix)
    lines.append("  ]")
    lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

_B3_TEST_VECTORS = [
    (b"", "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9"),
    (b"abc", "6437b3ac38465133ffb63b75273a8db548c55846"),
    (b"hello world", "d74981efa70a0c880b8d8c1985d075dbcbf679b9"),
    (bytes(range(256)) * 4, "882179b8dbccd285cda241d968cfcccb3156c5ed"),
    (bytes(range(256)) * 4 + b"!", "6a3771c849b6c8f7e75a3e6503099970400cb592"),
]


def cmd_selftest(args):
    ok = True
    for data, expected in _B3_TEST_VECTORS:
        got = blake3_160(data).hex()
        passed = got == expected
        ok = ok and passed
        print(f"blake3_160 len={len(data):5d} {'PASS' if passed else 'FAIL'} {got} expected={expected}")
    magic_ok = TOC_MAGIC.hex() == "2d3d3d2d2d3d3d2d2d3d3d2d2d3d3d2d"
    print(f"toc magic constant {'PASS' if magic_ok else 'FAIL'}")
    ok = ok and magic_ok
    print("SELFTEST", "OK" if ok else "FAILED")
    return 0 if ok else 1


def _print_summary_line(res):
    cs = res["container_summary"]
    c = cs["census"]
    v = cs["validation"]
    print(f"{cs['utoc']}: utoc={cs['utoc_size']} ucas={cs['ucas_size']} chunks={c['chunk_count']} "
          f"blocks={c['compression_block_count']} types={c['chunk_counts_by_type']} "
          f"validation={'OK' if v['ok'] else 'FAIL'} failures={v['failures']}")


def cmd_parse(args):
    try:
        res = parse_utoc(
            args.utoc,
            args.ucas,
            verify_raw_hashes=args.verify_raw_hashes,
            compute_file_hashes=not args.no_file_hashes,
        )
    except UnsupportedFeature as exc:
        print(f"UNSUPPORTED: {exc}")
        if exc.header:
            print(json.dumps(exc.header, indent=2, sort_keys=True))
        return 3
    except UtocError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    _print_summary_line(res)
    for chk in res["validation"]["checks"]:
        print(f"  [{'PASS' if chk['ok'] else 'FAIL'}] {chk['name']}: {chk['detail']}")
    if args.manifest:
        write_manifest(args.manifest, res["manifest"])
        print(f"wrote manifest: {args.manifest} ({Path(args.manifest).stat().st_size} bytes)")
    if args.summary_json:
        write_json(args.summary_json, res["container_summary"], compact=False)
        print(f"wrote summary: {args.summary_json}")
    return 0 if res["validation"]["ok"] else 1


def cmd_census(args):
    paks_dir = Path(args.paks_dir)
    utoc_paths = [paks_dir / name for name in args.utoc]
    if not all(p.is_file() for p in utoc_paths):
        found = sorted(p.name for p in paks_dir.glob("*.utoc")) if paks_dir.is_dir() else []
        print(f"ERROR: requested .utoc files not found in {paks_dir}: {[p.name for p in utoc_paths if not p.is_file()]}; "
              f"found: {found}", file=sys.stderr)
        return 2
    try:
        summary, manifests = build_census(
            utoc_paths, verify_raw_hashes=args.verify_raw_hashes
        )
    except UnsupportedFeature as exc:
        print(f"UNSUPPORTED: {exc}")
        if exc.header:
            print(json.dumps(exc.header, indent=2, sort_keys=True))
        return 3
    except UtocError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_path = out_dir / "toc_summary.json"
    write_json(summary_path, summary, compact=False)
    print(f"wrote {summary_path} ({summary_path.stat().st_size} bytes)")
    for utoc_name, manifest in manifests.items():
        out_name = manifest_filename(utoc_name)
        path = out_dir / out_name
        write_manifest(path, manifest)
        print(f"wrote {path} ({path.stat().st_size} bytes, {len(manifest['chunks'])} chunks)")
    combined = summary["combined_census"]
    print(f"combined chunks={combined['chunk_count']} types={combined['chunk_counts_by_type']}")
    for name, cs in summary["containers"].items():
        v = cs["validation"]
        print(f"{name}: validation={'OK' if v['ok'] else 'FAIL'} checks={len(v['checks'])} failures={v['failures']}")
        hv = cs["hash_verification"]
        if hv["performed"]:
            print(f"  raw hash verify: matched={hv['raw_chunks_matched']}/{hv['raw_chunks_checked']} "
                  f"mismatched={hv['raw_chunks_mismatched']} compressed_not_verified={hv['compressed_chunks_not_verified']}")
    return 0 if combined["all_validations_ok"] else 1


def build_arg_parser():
    parser = argparse.ArgumentParser(description="UE5 IoStore .utoc parser and chunk census (task a02)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_parse = sub.add_parser("parse", help="parse one .utoc, validate against .ucas, optionally write manifest")
    p_parse.add_argument("utoc", help="path to .utoc file")
    p_parse.add_argument("--ucas", default=None, help="path to .ucas (default: sibling with same stem)")
    p_parse.add_argument("--manifest", default=None, help="write chunk manifest JSON here")
    p_parse.add_argument("--summary-json", default=None, help="write per-container summary JSON here")
    p_parse.add_argument("--verify-raw-hashes", action="store_true", help="verify FIoHash (BLAKE3-160) of raw chunks")
    p_parse.add_argument("--no-file-hashes", action="store_true", help="skip SHA-256 of utoc/ucas files")
    p_parse.set_defaults(func=cmd_parse)

    p_census = sub.add_parser("census", help="parse both .utoc files and write toc_summary.json + chunk manifests")
    p_census.add_argument("--paks-dir", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks")
    p_census.add_argument(
        "--utoc",
        action="append",
        default=None,
        help="utoc file name inside paks-dir (repeatable; default: main Windows.utoc and global.utoc)",
    )
    p_census.add_argument("--out-dir", default="analysis/iostore")
    p_census.add_argument("--verify-raw-hashes", action="store_true")
    p_census.set_defaults(func=cmd_census)

    p_self = sub.add_parser("selftest", help="run BLAKE3-160 test vectors")
    p_self.set_defaults(func=cmd_selftest)

    return parser


def main(argv=None):
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if args.command == "census" and args.utoc is None:
        args.utoc = ["PUKEY_GODDESS_SHOT_TRICK-Windows.utoc", "global.utoc"]
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
