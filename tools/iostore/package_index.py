#!/usr/bin/env python3
"""Parse Unreal Engine IoStore (.utoc) directories into a package/chunk map.

Targets the Drunken Goddess Reflux release containers (TOC format version 8,
FIoContainerHeader version 5) in ``<Project>/Content/Paks``:

* ``global.utoc`` / ``global.ucas``: global container (ScriptObjects chunk).
* ``<Project>-Windows.utoc`` / ``.ucas``: main container with the directory
  index, chunk table, compression blocks and the ContainerHeader chunk.

The extractor uses only the Python standard library.  It writes three
deterministic artifacts into ``analysis/iostore`` (or ``--out``):

* ``packages.jsonl`` - one record per cooked package sorted by package path:
  package path, 64-bit package id, source pak path, and every chunk belonging
  to the package (ExportBundleData + BulkData) with chunk id, type, TOC index,
  logical offset, byte length and compression flag.
* ``unindexed_chunks.jsonl`` - every TOC entry that is not referenced by a
  directory-index file entry (ShaderCode, ContainerHeader, global ScriptObjects).
* ``summary.json`` - container headers, directory-index counts, chunk/type
  accounting, top-level folder counts, ContainerHeader verification and
  SHA-256 hashes of the other two artifacts.

Format references: UE5 IoStore TOC v8 (``ReplaceIoChunkHashWithIoHash``) and
``FIoContainerHeader`` v5 (``SoftPackageReferencesOffset``); cross-checked
against the public retoc format notes.  Package ids are CityHash64 of the
lower-cased UTF-16LE package path.

Usage:
    python tools/iostore/package_index.py --paks-dir <Content/Paks> --out analysis/iostore
"""

from __future__ import annotations

import argparse
import collections
import dataclasses
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

try:  # script mode (python tools/iostore/package_index.py)
    from cityhash64 import package_id_from_path
except ImportError:  # package mode (tools.iostore.package_index)
    from .cityhash64 import package_id_from_path

TOC_MAGIC = b"-==--==--==--==-"
TOC_VERSION = 8  # EIoStoreTocVersion::ReplaceIoChunkHashWithIoHash
TOC_HEADER_SIZE = 0x90
NONE_U32 = 0xFFFFFFFF

FLAG_COMPRESSED = 0x1
FLAG_ENCRYPTED = 0x2
FLAG_SIGNED = 0x4
FLAG_INDEXED = 0x8
CONTAINER_FLAG_NAMES = (
    (FLAG_COMPRESSED, "Compressed"),
    (FLAG_ENCRYPTED, "Encrypted"),
    (FLAG_SIGNED, "Signed"),
    (FLAG_INDEXED, "Indexed"),
)

META_FLAG_COMPRESSED = 0x1
META_FLAG_MEMORY_MAPPED = 0x2

# EIoChunkType for TOC version > PerfectHash (UE5 chunk id mapping).
CHUNK_TYPES = {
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
CHUNK_TYPE_EXPORT_BUNDLE = 1
CHUNK_TYPE_BULK_DATA = 2
CHUNK_TYPE_SCRIPT_OBJECTS = 5
CHUNK_TYPE_CONTAINER_HEADER = 6
CHUNK_TYPE_SHADER_CODE_LIBRARY = 8

CONTAINER_HEADER_MAGIC = 0x496F436E
CONTAINER_HEADER_VERSION = 5

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT_DIR = DEFAULT_REPO_ROOT / "analysis" / "iostore"
DEFAULT_CACHE_PAKS_DIR = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks")

PACKAGE_EXTENSIONS = {".uasset": "uasset", ".umap": "umap"}


class FormatError(Exception):
    """Raised when a container or directory index violates the parsed format."""


class UnsupportedCompressionError(FormatError):
    """Raised when raw chunk bytes would need an actual decompressor."""


# ---------------------------------------------------------------------------
# Small binary reader
# ---------------------------------------------------------------------------


class ByteReader:
    def __init__(self, data: bytes, name: str = "buffer") -> None:
        self.data = data
        self.pos = 0
        self.name = name

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def read(self, count: int) -> bytes:
        if count < 0 or self.pos + count > len(self.data):
            raise FormatError(
                f"{self.name}: read of {count} bytes at {self.pos} exceeds size {len(self.data)}"
            )
        out = self.data[self.pos : self.pos + count]
        self.pos += count
        return out

    def u8(self) -> int:
        return self.read(1)[0]

    def u16(self) -> int:
        return struct.unpack("<H", self.read(2))[0]

    def i16(self) -> int:
        return struct.unpack("<h", self.read(2))[0]

    def u32(self) -> int:
        return struct.unpack("<I", self.read(4))[0]

    def i32(self) -> int:
        return struct.unpack("<i", self.read(4))[0]

    def u64(self) -> int:
        return struct.unpack("<Q", self.read(8))[0]

    def i64(self) -> int:
        return struct.unpack("<q", self.read(8))[0]

    def fstring(self) -> str:
        """Read an Unreal FString (positive = 8-bit incl. NUL, negative = UTF-16)."""
        length = self.i32()
        if length >= 0:
            raw = self.read(length)
            raw = raw.split(b"\x00", 1)[0]
            return raw.decode("utf-8")
        units = -length
        raw = self.read(units * 2)
        if units == 0:
            return ""
        words = struct.unpack(f"<{units}H", raw)
        if 0 in words:
            words = words[: words.index(0)]
        return "".join(chr(w) for w in words)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def container_flag_names(flags: int) -> list[str]:
    return [name for bit, name in CONTAINER_FLAG_NAMES if flags & bit]


# ---------------------------------------------------------------------------
# FIoStoreTocHeader / .utoc parsing
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class CompressionBlock:
    offset: int
    compressed_size: int
    uncompressed_size: int
    method_index: int


@dataclasses.dataclass(frozen=True)
class TocHeader:
    magic: bytes
    version: int
    reserved0: int
    reserved1: int
    header_size: int
    entry_count: int
    compressed_block_entry_count: int
    compressed_block_entry_size: int
    compression_method_name_count: int
    compression_method_name_length: int
    compression_block_size: int
    directory_index_size: int
    partition_count: int
    container_id: int
    encryption_key_guid: bytes
    container_flags: int
    reserved3: int
    reserved4: int
    perfect_hash_seeds_count: int
    partition_size: int
    chunks_without_perfect_hash_count: int
    reserved7: int
    reserved8: tuple[int, ...]


@dataclasses.dataclass
class Toc:
    path: Path
    file_size: int
    sha256: str
    header: TocHeader
    chunk_ids: list[bytes]
    offsets: list[int]
    lengths: list[int]
    perfect_hash_seeds: list[int]
    overflow_chunk_indices: list[int]
    blocks: list[CompressionBlock]
    compression_methods: list[str]
    directory_index: bytes
    chunk_hashes: list[bytes]
    meta_flags: list[int]
    layout_bytes_consumed: int
    meta_padding_nonzero: int
    block_coverage_gaps: int
    block_coverage_overlaps: int
    chunks_with_unaligned_offset: int
    chunk_logical_in_bounds: bool

    def chunk_type_id(self, index: int) -> int:
        return self.chunk_ids[index][11] & 0x3F

    def chunk_type_name(self, index: int) -> str:
        type_id = self.chunk_type_id(index)
        return CHUNK_TYPES.get(type_id, f"Unknown({type_id})")

    def chunk_index_field(self, index: int) -> int:
        return int.from_bytes(self.chunk_ids[index][8:10], "little")


def parse_toc(path: Path) -> Toc:
    """Parse a version-8 ``.utoc`` file and validate its layout."""
    data = path.read_bytes()
    if len(data) < TOC_HEADER_SIZE:
        raise FormatError(f"{path.name}: too small for an IoStore TOC header ({len(data)} bytes)")
    if data[0:16] != TOC_MAGIC:
        raise FormatError(f"{path.name}: bad TOC magic {data[0:16]!r}")

    version = data[0x10]
    if version != TOC_VERSION:
        raise FormatError(
            f"{path.name}: unsupported IoStore TOC version {version}; this parser targets version 8"
        )
    reserved0 = data[0x11]
    reserved1 = struct.unpack_from("<H", data, 0x12)[0]
    (
        header_size,
        entry_count,
        block_count,
        block_entry_size,
        method_count,
        method_name_length,
        block_size,
        dir_index_size,
        partition_count,
    ) = struct.unpack_from("<9I", data, 0x14)
    if header_size != TOC_HEADER_SIZE:
        raise FormatError(f"{path.name}: unexpected TOC header size {header_size:#x}")
    if block_entry_size != 12:
        raise FormatError(f"{path.name}: unexpected compression block entry size {block_entry_size}")
    if method_name_length != 32:
        raise FormatError(f"{path.name}: unexpected compression method name length {method_name_length}")
    if partition_count != 1:
        raise FormatError(f"{path.name}: partition_count={partition_count} is not supported")

    container_id = struct.unpack_from("<Q", data, 0x38)[0]
    encryption_key_guid = data[0x40:0x50]
    container_flags = data[0x50]
    reserved3 = data[0x51]
    reserved4 = struct.unpack_from("<H", data, 0x52)[0]
    seeds_count = struct.unpack_from("<I", data, 0x54)[0]
    partition_size = struct.unpack_from("<Q", data, 0x58)[0]
    overflow_count = struct.unpack_from("<I", data, 0x60)[0]
    reserved7 = struct.unpack_from("<I", data, 0x64)[0]
    reserved8 = struct.unpack_from("<5Q", data, 0x68)
    if container_flags & FLAG_ENCRYPTED:
        raise FormatError(f"{path.name}: encrypted IoStore containers are not supported")

    header = TocHeader(
        magic=data[0:16],
        version=version,
        reserved0=reserved0,
        reserved1=reserved1,
        header_size=header_size,
        entry_count=entry_count,
        compressed_block_entry_count=block_count,
        compressed_block_entry_size=block_entry_size,
        compression_method_name_count=method_count,
        compression_method_name_length=method_name_length,
        compression_block_size=block_size,
        directory_index_size=dir_index_size,
        partition_count=partition_count,
        container_id=container_id,
        encryption_key_guid=encryption_key_guid,
        container_flags=container_flags,
        reserved3=reserved3,
        reserved4=reserved4,
        perfect_hash_seeds_count=seeds_count,
        partition_size=partition_size,
        chunks_without_perfect_hash_count=overflow_count,
        reserved7=reserved7,
        reserved8=tuple(reserved8),
    )

    pos = header_size

    def take(count: int) -> bytes:
        nonlocal pos
        if count < 0 or pos + count > len(data):
            raise FormatError(f"{path.name}: table read of {count} bytes at {pos} exceeds file")
        chunk = data[pos : pos + count]
        pos += count
        return chunk

    # FIoChunkId toc_entry_count * 12 bytes.
    chunk_ids: list[bytes] = []
    for _ in range(entry_count):
        cid = take(12)
        type_id = cid[11] & 0x3F
        if type_id not in CHUNK_TYPES:
            raise FormatError(f"{path.name}: invalid chunk type id {type_id} in id {cid.hex()}")
        chunk_ids.append(cid)

    # FIoOffsetAndLength: 5-byte big-endian offset + 5-byte big-endian length.
    offsets: list[int] = []
    lengths: list[int] = []
    for _ in range(entry_count):
        raw = take(10)
        offsets.append(int.from_bytes(raw[0:5], "big"))
        lengths.append(int.from_bytes(raw[5:10], "big"))

    # Perfect hash seeds (i32) and overflow indices (i32) for TOC version >= 5.
    seeds_raw = take(4 * seeds_count)
    perfect_hash_seeds = list(struct.unpack(f"<{seeds_count}i", seeds_raw)) if seeds_count else []
    overflow_raw = take(4 * overflow_count)
    overflow_indices = list(struct.unpack(f"<{overflow_count}i", overflow_raw)) if overflow_count else []
    for idx in overflow_indices:
        if not 0 <= idx < entry_count:
            raise FormatError(f"{path.name}: overflow chunk index {idx} out of range")

    # FIoStoreTocCompressedBlockEntry: 5-byte LE offset, 3-byte LE compressed size,
    # 3-byte LE uncompressed size, 1-byte compression method index.
    blocks: list[CompressionBlock] = []
    for _ in range(block_count):
        raw = take(block_entry_size)
        blocks.append(
            CompressionBlock(
                offset=int.from_bytes(raw[0:5], "little"),
                compressed_size=int.from_bytes(raw[5:8], "little"),
                uncompressed_size=int.from_bytes(raw[8:11], "little"),
                method_index=raw[11],
            )
        )

    # Compression method names (fixed 32-byte NUL-padded ASCII fields).
    compression_methods: list[str] = []
    for _ in range(method_count):
        raw = take(method_name_length)
        name = raw.split(b"\x00", 1)[0].decode("ascii")
        compression_methods.append(name)

    # Optional TOC signatures when EIoContainerFlags::Signed is set.
    if container_flags & FLAG_SIGNED:
        sig_size = struct.unpack("<I", take(4))[0]
        take(sig_size)  # toc_signature
        take(sig_size)  # block_signature
        take(block_count * 20)  # chunk_block_signatures (FSHAHash[20])

    directory_index = take(dir_index_size)

    # FIoStoreTocEntryMeta for TOC version >= 8: 20-byte hash, flags, 3 pad bytes.
    chunk_hashes: list[bytes] = []
    meta_flags: list[int] = []
    meta_padding_nonzero = 0
    for _ in range(entry_count):
        raw = take(24)
        chunk_hashes.append(raw[0:20])
        meta_flags.append(raw[20])
        if any(raw[21:24]):
            meta_padding_nonzero += 1

    if pos != len(data):
        raise FormatError(f"{path.name}: layout consumed {pos} bytes but file is {len(data)} bytes")

    # Validate block table and chunk spans.
    if blocks and block_size == 0:
        raise FormatError(f"{path.name}: compression block size is zero")
    for b in blocks:
        if b.method_index > len(compression_methods):
            raise FormatError(
                f"{path.name}: block method index {b.method_index} > method count {len(compression_methods)}"
            )
        if b.uncompressed_size > block_size:
            raise FormatError(
                f"{path.name}: block uncompressed size {b.uncompressed_size} > block size {block_size}"
            )
    block_region_end = 0
    prev_end = 0
    for b in blocks:
        if b.offset < prev_end:
            raise FormatError(f"{path.name}: overlapping/unsorted compression blocks")
        prev_end = b.offset + b.compressed_size
        block_region_end = max(block_region_end, prev_end)
    # Logical chunk offsets address a fixed block_size grid; only the very last
    # block may be partial (uncompressed_size < block_size).
    logical_end_limit = (block_count - 1) * block_size + blocks[-1].uncompressed_size if blocks else 0
    chunk_logical_in_bounds = True
    for i in range(entry_count):
        if offsets[i] + lengths[i] > logical_end_limit:
            chunk_logical_in_bounds = False

    spans: list[tuple[int, int]] = []
    chunks_with_unaligned_offset = 0
    for i in range(entry_count):
        off, length = offsets[i], lengths[i]
        if length == 0:
            continue
        if block_size == 0:
            raise FormatError(f"{path.name}: compression block size is zero")
        if off % block_size != 0:
            chunks_with_unaligned_offset += 1
        first = off // block_size
        last = (off + length - 1) // block_size
        if last >= block_count:
            raise FormatError(f"{path.name}: chunk {i} spans block {last} >= block count {block_count}")
        span = blocks[first : last + 1]
        inner = off - first * block_size
        if sum(b.uncompressed_size for b in span) < inner + length:
            raise FormatError(f"{path.name}: chunk {i} exceeds uncompressed size of its blocks")
        if any(b.uncompressed_size != block_size for b in span[:-1]):
            raise FormatError(f"{path.name}: chunk {i} has a non-final block that is not full")
        spans.append((first, last))

    spans.sort()
    gaps = 0
    overlaps = 0
    cursor = 0
    for first, last in spans:
        if first > cursor:
            gaps += first - cursor
        if first < cursor:
            overlaps += 1
        cursor = max(cursor, last + 1)
    if block_count and spans and cursor < block_count:
        gaps += block_count - cursor

    return Toc(
        path=path,
        file_size=len(data),
        sha256=sha256_bytes(data),
        header=header,
        chunk_ids=chunk_ids,
        offsets=offsets,
        lengths=lengths,
        perfect_hash_seeds=perfect_hash_seeds,
        overflow_chunk_indices=overflow_indices,
        blocks=blocks,
        compression_methods=compression_methods,
        directory_index=directory_index,
        chunk_hashes=chunk_hashes,
        meta_flags=meta_flags,
        layout_bytes_consumed=pos,
        meta_padding_nonzero=meta_padding_nonzero,
        block_coverage_gaps=gaps,
        block_coverage_overlaps=overlaps,
        chunks_with_unaligned_offset=chunks_with_unaligned_offset,
        chunk_logical_in_bounds=chunk_logical_in_bounds,
    )


# ---------------------------------------------------------------------------
# FIoDirectoryIndexResource
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class FileIndexEntry:
    rel_path: str
    user_data: int


@dataclasses.dataclass
class DirectoryIndex:
    mount_point: str
    files: list[FileIndexEntry]
    directory_entry_count: int
    file_entry_count: int
    string_count: int
    consumed_bytes: int
    total_bytes: int


def parse_directory_index(data: bytes, name: str = "directory_index") -> DirectoryIndex:
    """Parse and fully traverse an FIoDirectoryIndexResource blob."""
    if not data:
        return DirectoryIndex("", [], 0, 0, 0, 0, 0)
    reader = ByteReader(data, name)
    mount_point = reader.fstring()

    directory_count = reader.u32()
    dirs: list[tuple[int, int, int, int]] = []
    for _ in range(directory_count):
        dirs.append((reader.u32(), reader.u32(), reader.u32(), reader.u32()))

    file_count = reader.u32()
    files: list[tuple[int, int, int]] = []
    for _ in range(file_count):
        files.append((reader.u32(), reader.u32(), reader.u32()))

    string_count = reader.u32()
    strings = [reader.fstring() for _ in range(string_count)]

    if reader.pos != len(data):
        raise FormatError(
            f"{name}: directory index consumed {reader.pos} bytes but blob is {len(data)} bytes"
        )
    if directory_count == 0:
        return DirectoryIndex(mount_point, [], 0, file_count, string_count, reader.pos, len(data))

    visited_dirs: set[int] = set()
    visited_files: set[int] = set()
    entries: list[FileIndexEntry] = []

    def string_at(index: int) -> str:
        if index >= len(strings):
            raise FormatError(f"{name}: string index {index} >= {len(strings)}")
        return strings[index]

    stack: list[str] = []

    def walk(dir_index: int) -> None:
        if dir_index >= len(dirs):
            raise FormatError(f"{name}: directory index {dir_index} out of range")
        if dir_index in visited_dirs:
            raise FormatError(f"{name}: directory {dir_index} visited twice (cycle or shared node)")
        visited_dirs.add(dir_index)
        dir_name, first_child, next_sibling, first_file = dirs[dir_index]
        pushed = False
        if dir_name != NONE_U32:
            stack.append(string_at(dir_name))
            pushed = True

        file_index = first_file
        while file_index != NONE_U32:
            if file_index >= len(files):
                raise FormatError(f"{name}: file index {file_index} out of range")
            if file_index in visited_files:
                raise FormatError(f"{name}: file entry {file_index} visited twice")
            visited_files.add(file_index)
            file_name_idx, next_file, user_data = files[file_index]
            filename = string_at(file_name_idx)
            rel_path = "/".join(stack + [filename]) if stack else filename
            entries.append(FileIndexEntry(rel_path=rel_path, user_data=user_data))
            file_index = next_file

        child = first_child
        while child != NONE_U32:
            if child >= len(dirs):
                raise FormatError(f"{name}: child directory {child} out of range")
            walk(child)
            child = dirs[child][2]  # next sibling

        if pushed:
            stack.pop()

    walk(0)
    if len(visited_dirs) != directory_count:
        raise FormatError(
            f"{name}: {directory_count - len(visited_dirs)} directory entries are unreachable from root"
        )
    if len(visited_files) != file_count:
        raise FormatError(
            f"{name}: {file_count - len(visited_files)} file entries are unreachable from root"
        )
    return DirectoryIndex(
        mount_point=mount_point,
        files=entries,
        directory_entry_count=directory_count,
        file_entry_count=file_count,
        string_count=string_count,
        consumed_bytes=reader.pos,
        total_bytes=len(data),
    )


def pak_path_to_mounted_path(rel_path: str) -> str | None:
    """Map a directory-index pak path to its UE mounted content path.

    Mirrors UE/retoc mount handling, validated here by CityHash64 package ids:

    * ``Engine/Content/<rest>`` -> ``/Engine/<rest>``
    * ``<Any>/Plugins/<...>/<Plugin>/Content/<rest>`` -> ``/<Plugin>/<rest>``
    * ``<Project>/Content/<rest>`` -> ``/Game/<rest>``
    """
    parts = rel_path.split("/")
    if len(parts) < 3 or any(not p for p in parts):
        return None
    if parts[1].lower() == "plugins":
        last = None
        for i in range(2, len(parts)):
            if parts[i].lower() == "content":
                if last is None or i + 1 >= len(parts):
                    return None
                return "/" + last + "/" + "/".join(parts[i + 1 :])
            last = parts[i]
        return None
    if parts[0].lower() == "engine" and parts[1].lower() == "content":
        return "/Engine/" + "/".join(parts[2:])
    if parts[1].lower() == "content":
        return "/Game/" + "/".join(parts[2:])
    return None


# ---------------------------------------------------------------------------
# Raw chunk extraction and FIoContainerHeader v5 parsing
# ---------------------------------------------------------------------------


def read_chunk_bytes(toc: Toc, ucas_path: Path, chunk_index: int) -> bytes:
    """Read a chunk's uncompressed bytes when all of its blocks are stored raw.

    Raises UnsupportedCompressionError if any covering block is compressed
    (method index != 0).  The main ContainerHeader chunk of this release is
    stored in three uncompressed blocks, so no Oodle decoder is needed.
    """
    if not 0 <= chunk_index < len(toc.chunk_ids):
        raise FormatError(f"chunk index {chunk_index} out of range")
    logical_offset = toc.offsets[chunk_index]
    length = toc.lengths[chunk_index]
    if length == 0:
        return b""
    block_size = toc.header.compression_block_size
    block_idx = logical_offset // block_size
    inner = logical_offset % block_size
    remaining = length
    out = bytearray()
    with open(ucas_path, "rb") as handle:
        ucas_size = os.fstat(handle.fileno()).st_size
        while remaining > 0:
            if block_idx >= len(toc.blocks):
                raise FormatError(f"chunk {chunk_index} runs past the compression block table")
            block = toc.blocks[block_idx]
            if block.method_index != 0:
                method = (
                    toc.compression_methods[block.method_index - 1]
                    if 0 < block.method_index <= len(toc.compression_methods)
                    else f"#{block.method_index}"
                )
                raise UnsupportedCompressionError(
                    f"chunk {chunk_index} block {block_idx} uses compression method {method!r}; "
                    "raw byte extraction needs a decompressor"
                )
            if block.compressed_size != block.uncompressed_size:
                raise FormatError(
                    f"chunk {chunk_index} block {block_idx}: stored block has differing sizes"
                )
            if inner >= block.uncompressed_size:
                raise FormatError(f"chunk {chunk_index}: logical offset past block data")
            take = min(remaining, block.uncompressed_size - inner)
            physical = block.offset + inner
            if physical + take > ucas_size:
                raise FormatError(f"chunk {chunk_index}: read past end of {ucas_path.name}")
            handle.seek(physical)
            piece = handle.read(take)
            if len(piece) != take:
                raise FormatError(f"chunk {chunk_index}: short read from {ucas_path.name}")
            out += piece
            remaining -= take
            block_idx += 1
            inner = 0
    if len(out) != length:
        raise FormatError(f"chunk {chunk_index}: extracted {len(out)} bytes, expected {length}")
    return bytes(out)


@dataclasses.dataclass
class StoreEntriesStats:
    buffer_bytes: int
    entry_count: int
    entry_size: int
    array_data_bytes: int
    imported_refs_total: int
    imported_refs_unique: int
    imported_entries: int
    shader_hash_refs_total: int
    shader_hash_entries: int
    array_coverage_exact: bool


@dataclasses.dataclass
class ContainerHeader:
    version: int
    container_id: int
    package_ids: list[int]
    store: StoreEntriesStats
    optional_segment_package_ids: list[int]
    optional_segment_store_entries_bytes: int
    redirect_name_map_count: int
    localized_packages_count: int
    package_redirects_count: int
    soft_package_references_offset: int
    soft_package_references_size: int
    has_soft_package_references: bool
    trailing_padding_bytes: int


def _read_name_map(reader: ByteReader) -> int:
    """Read an FNameMap batch; returns the number of names."""
    count = reader.u32()
    if count == 0:
        return 0
    _num_string_bytes = reader.u32()
    _hash_version = reader.u64()
    reader.read(count * 8)  # hashes
    lengths = [reader.i16() for _ in range(count)]
    for length in lengths:
        if length < 0:
            reader.read((-length) * 2)  # UTF-16 name data
        else:
            reader.read(length)  # 8-bit name data
    return count


def parse_container_header(data: bytes, expected_container_id: int) -> ContainerHeader:
    """Parse FIoContainerHeader version 5 and validate its internal offsets."""
    reader = ByteReader(data, "FIoContainerHeader")
    magic = reader.u32()
    if magic != CONTAINER_HEADER_MAGIC:
        raise FormatError(f"FIoContainerHeader: bad magic {magic:#x}")
    version = reader.u32()
    if version != CONTAINER_HEADER_VERSION:
        raise FormatError(
            f"FIoContainerHeader: unsupported version {version}; this parser targets version 5"
        )
    container_id = reader.u64()
    if container_id != expected_container_id:
        raise FormatError(
            f"FIoContainerHeader: container id {container_id:#x} != TOC container id {expected_container_id:#x}"
        )

    package_count = reader.u32()
    package_ids = list(struct.unpack(f"<{package_count}Q", reader.read(8 * package_count))) if package_count else []
    for prev, nxt in zip(package_ids, package_ids[1:]):
        if not prev < nxt:
            raise FormatError("FIoContainerHeader: package ids are not strictly ascending")
    package_id_set = set(package_ids)

    store_len = reader.u32()
    store = reader.read(store_len)
    entry_size = 16  # FFilePackageStoreEntry for version >= NoExportInfo (3)
    if store_len < package_count * entry_size:
        raise FormatError("FIoContainerHeader: store entries buffer shorter than header table")
    array_start = package_count * entry_size
    intervals: list[tuple[int, int]] = []
    imported_ids: set[int] = set()
    imported_refs = 0
    imported_entries = 0
    shader_refs = 0
    shader_entries = 0
    for i in range(package_count):
        inum, ioff, snum, soff = struct.unpack_from("<4I", store, i * entry_size)
        base = i * entry_size
        if inum:
            start = base + 0 + ioff  # imported_packages member offset is 0 in v5
            end = start + inum * 8
            if start < array_start or end > store_len:
                raise FormatError(f"FIoContainerHeader: store entry {i} imported range out of bounds")
            vals = struct.unpack_from(f"<{inum}Q", store, start)
            for val in vals:
                if val not in package_id_set:
                    raise FormatError(
                        f"FIoContainerHeader: store entry {i} imports unknown package id {val:#x}"
                    )
            imported_ids.update(vals)
            imported_refs += inum
            imported_entries += 1
            intervals.append((start, end))
        if snum:
            start = base + 8 + soff  # shader_map_hashes member starts at +8
            end = start + snum * 8  # 8-byte hashes (verified against the data layout)
            if start < array_start or end > store_len:
                raise FormatError(f"FIoContainerHeader: store entry {i} shader hash range out of bounds")
            shader_refs += snum
            shader_entries += 1
            intervals.append((start, end))

    intervals.sort()
    cursor = array_start
    exact = True
    for start, end in intervals:
        if start != cursor:
            exact = False
            break
        cursor = end
    if cursor != store_len:
        exact = False
    if not exact:
        raise FormatError(
            "FIoContainerHeader: store entry array data does not exactly cover the buffer "
            f"(arrays end at {cursor}, buffer {store_len}, {len(intervals)} ranges)"
        )
    if cursor != store_len:
        raise FormatError("FIoContainerHeader: store entries buffer not fully consumed")

    store_stats = StoreEntriesStats(
        buffer_bytes=store_len,
        entry_count=package_count,
        entry_size=entry_size,
        array_data_bytes=store_len - array_start,
        imported_refs_total=imported_refs,
        imported_refs_unique=len(imported_ids),
        imported_entries=imported_entries,
        shader_hash_refs_total=shader_refs,
        shader_hash_entries=shader_entries,
        array_coverage_exact=exact,
    )

    optional_ids_count = reader.u32()
    optional_segment_package_ids = (
        list(struct.unpack(f"<{optional_ids_count}Q", reader.read(8 * optional_ids_count)))
        if optional_ids_count
        else []
    )
    optional_store_len = reader.u32()
    reader.read(optional_store_len)

    redirect_name_map_count = _read_name_map(reader)

    localized_count = reader.u32()
    reader.read(localized_count * 16)  # source_package_id u64 + FMappedName (8 bytes)
    redirects_count = reader.u32()
    reader.read(redirects_count * 24)  # source id, target id, mapped name

    # Version 5 soft package references: serial info points at the bool + payload.
    serial_offset = reader.i64()
    serial_size = reader.i64()
    if serial_offset != reader.pos:
        raise FormatError(
            f"FIoContainerHeader: soft package references offset {serial_offset} != current pos {reader.pos}"
        )
    has_soft_refs = False
    if serial_size > 0:
        # UE serializes bools in this header as 4-byte little-endian u32 (0 or 1).
        has_soft_refs = reader.u32() != 0
        if has_soft_refs:
            soft_ids = reader.u32()
            reader.read(soft_ids * 8)
            soft_indices = reader.u32()
            reader.read(soft_indices)
        if reader.pos != serial_offset + serial_size:
            raise FormatError(
                "FIoContainerHeader: soft package references payload size mismatch "
                f"(ended at {reader.pos}, expected {serial_offset + serial_size})"
            )
    elif serial_size < 0:
        raise FormatError("FIoContainerHeader: negative soft package references size")

    trailing = reader.read(reader.remaining())
    if any(trailing):
        raise FormatError("FIoContainerHeader: trailing padding bytes are not zero")

    return ContainerHeader(
        version=version,
        container_id=container_id,
        package_ids=package_ids,
        store=store_stats,
        optional_segment_package_ids=optional_segment_package_ids,
        optional_segment_store_entries_bytes=optional_store_len,
        redirect_name_map_count=redirect_name_map_count,
        localized_packages_count=localized_count,
        package_redirects_count=redirects_count,
        soft_package_references_offset=serial_offset,
        soft_package_references_size=serial_size,
        has_soft_package_references=has_soft_refs,
        trailing_padding_bytes=len(trailing),
    )


# ---------------------------------------------------------------------------
# Artifact generation
# ---------------------------------------------------------------------------


def _chunk_record(toc: Toc, index: int) -> dict:
    type_id = toc.chunk_type_id(index)
    cid = toc.chunk_ids[index]
    return {
        "id": cid.hex(),
        "type": CHUNK_TYPES.get(type_id, f"Unknown({type_id})"),
        "type_id": type_id,
        "chunk_index": int.from_bytes(cid[8:10], "little"),
        "toc_index": index,
        "offset": toc.offsets[index],
        "length": toc.lengths[index],
        "compressed": bool(toc.meta_flags[index] & META_FLAG_COMPRESSED),
    }


def _unindexed_record(
    toc: Toc, index: int, container: str, container_file: str
) -> dict:
    type_id = toc.chunk_type_id(index)
    return {
        "container": container,
        "container_file": container_file,
        "container_id": f"{toc.header.container_id:016x}",
        "toc_index": index,
        "id": toc.chunk_ids[index].hex(),
        "type": CHUNK_TYPES.get(type_id, f"Unknown({type_id})"),
        "type_id": type_id,
        "offset": toc.offsets[index],
        "length": toc.lengths[index],
        "compressed": bool(toc.meta_flags[index] & META_FLAG_COMPRESSED),
    }


def _ucas_info(label: str, toc: Toc, ucas_path: Path, file_name: str) -> dict:
    if not ucas_path.is_file():
        raise FormatError(f"missing {ucas_path}")
    size = ucas_path.stat().st_size
    block_end = max((b.offset + b.compressed_size for b in toc.blocks), default=0)
    if block_end > size:
        raise FormatError(
            f"{ucas_path.name}: compression blocks end at {block_end}, past file size {size}"
        )
    return {
        "file": file_name,
        "size_bytes": size,
        "sha256": sha256_file(ucas_path),
        "block_region_end": block_end,
        "trailing_bytes": size - block_end,
    }


def _toc_summary(toc: Toc, label: str, container_file: str, ucas_summary: dict) -> dict:
    header = toc.header
    type_counts = collections.Counter()
    for i in range(len(toc.chunk_ids)):
        type_counts[CHUNK_TYPES[toc.chunk_type_id(i)]] += 1
    meta_compressed = sum(1 for f in toc.meta_flags if f & META_FLAG_COMPRESSED)
    meta_memory_mapped = sum(1 for f in toc.meta_flags if f & META_FLAG_MEMORY_MAPPED)
    block_methods = collections.Counter()
    for b in toc.blocks:
        if b.method_index == 0:
            block_methods["stored"] += 1
        elif b.method_index <= len(toc.compression_methods):
            block_methods[toc.compression_methods[b.method_index - 1]] += 1
        else:
            block_methods[f"invalid-{b.method_index}"] += 1
    return {
        "name": label,
        "file": container_file,
        "size_bytes": toc.file_size,
        "sha256": toc.sha256,
        "version": header.version,
        "magic_hex": header.magic.hex(),
        "header_size_bytes": header.header_size,
        "container_id": f"{header.container_id:016x}",
        "container_flags_raw": header.container_flags,
        "container_flags": container_flag_names(header.container_flags),
        "partition_count": header.partition_count,
        "partition_size": f"0x{header.partition_size:016x}",
        "encryption_key_guid": header.encryption_key_guid.hex(),
        "toc_entry_count": header.entry_count,
        "compressed_block_entry_count": header.compressed_block_entry_count,
        "compressed_block_entry_size": header.compressed_block_entry_size,
        "compression_method_name_count": header.compression_method_name_count,
        "compression_method_name_length": header.compression_method_name_length,
        "compression_methods": list(toc.compression_methods),
        "compression_block_size": header.compression_block_size,
        "directory_index_size": header.directory_index_size,
        "perfect_hash_seeds_count": header.perfect_hash_seeds_count,
        "perfect_hash_seeds_observed": len(toc.perfect_hash_seeds),
        "perfect_hash_seeds_formula_matches": len(toc.perfect_hash_seeds)
        == (header.entry_count + 1) // 2,
        "chunks_without_perfect_hash_count": header.chunks_without_perfect_hash_count,
        "overflow_indices_observed": len(toc.overflow_chunk_indices),
        "signed": bool(header.container_flags & FLAG_SIGNED),
        "layout_bytes_consumed": toc.layout_bytes_consumed,
        "layout_consumes_whole_file": toc.layout_bytes_consumed == toc.file_size,
        "chunk_type_counts": dict(sorted(type_counts.items())),
        "meta_flags": {
            "compressed": meta_compressed,
            "uncompressed": len(toc.meta_flags) - meta_compressed,
            "memory_mapped": meta_memory_mapped,
            "padding_nonzero": toc.meta_padding_nonzero,
        },
        "block_method_counts": dict(sorted(block_methods.items())),
        "total_block_compressed_bytes": sum(b.compressed_size for b in toc.blocks),
        "total_block_uncompressed_bytes": sum(b.uncompressed_size for b in toc.blocks),
        "max_block_uncompressed_size": max((b.uncompressed_size for b in toc.blocks), default=0),
        "chunk_span_coverage": {
            "gaps": toc.block_coverage_gaps,
            "overlaps": toc.block_coverage_overlaps,
            "chunks_with_unaligned_offset": toc.chunks_with_unaligned_offset,
            "logical_in_bounds": toc.chunk_logical_in_bounds,
        },
        "ucas": ucas_summary,
    }


def resolve_paks_dir(arg: str | None) -> Path:
    if arg:
        return Path(arg)
    env = os.environ.get("DG_PAKS_DIR")
    if env:
        return Path(env)
    return DEFAULT_CACHE_PAKS_DIR


def build_artifacts(paks_dir: Path) -> dict[str, bytes]:
    """Parse the containers and return artifact file contents keyed by file name."""
    paks_dir = Path(paks_dir)
    if not paks_dir.is_dir():
        raise FormatError(f"paks dir does not exist: {paks_dir}")

    global_path = paks_dir / "global.utoc"
    if not global_path.is_file():
        raise FormatError(f"missing global.utoc in {paks_dir}")
    main_paths = sorted(p for p in paks_dir.glob("*.utoc") if p.name != "global.utoc")
    if len(main_paths) != 1:
        raise FormatError(f"expected exactly one main .utoc besides global.utoc, found {len(main_paths)}")
    main_path = main_paths[0]
    global_ucas = global_path.with_suffix(".ucas")
    main_ucas = main_path.with_suffix(".ucas")

    global_toc = parse_toc(global_path)
    main_toc = parse_toc(main_path)

    global_ucas_info = _ucas_info("global", global_toc, global_ucas, global_ucas.name)
    main_ucas_info = _ucas_info("main", main_toc, main_ucas, main_ucas.name)

    main_di = parse_directory_index(main_toc.directory_index, f"{main_path.name}:directory_index")
    global_di = parse_directory_index(global_toc.directory_index, f"{global_path.name}:directory_index")
    if global_di.files:
        raise FormatError("global.utoc has a non-empty directory index; multi-container merge not implemented")

    packages: dict[str, dict] = {}
    pending_bulk: list[tuple[str, int]] = []
    non_package: list[dict] = []
    referenced_main: set[int] = set()
    extension_counts: collections.Counter = collections.Counter()

    for entry in main_di.files:
        rel_path = entry.rel_path
        ud = entry.user_data
        if ud >= len(main_toc.chunk_ids):
            raise FormatError(f"directory index user_data {ud} out of TOC range for {rel_path}")
        if ud in referenced_main:
            raise FormatError(f"duplicate directory index user_data {ud}")
        referenced_main.add(ud)

        mounted = pak_path_to_mounted_path(rel_path)
        if mounted is None:
            raise FormatError(f"cannot map pak path to a mounted path: {rel_path}")
        filename = mounted.rsplit("/", 1)[-1]
        dot = filename.rfind(".")
        ext = filename[dot:].lower() if dot > 0 else ""
        extension_counts[ext] += 1
        type_id = main_toc.chunk_type_id(ud)
        cid = main_toc.chunk_ids[ud]

        if ext in PACKAGE_EXTENSIONS:
            if type_id != CHUNK_TYPE_EXPORT_BUNDLE:
                raise FormatError(
                    f"{rel_path}: package file points to chunk type {type_id}, expected ExportBundleData"
                )
            package_path = mounted[: -len(ext)]
            package_id = int.from_bytes(cid[:8], "little")
            computed = package_id_from_path(package_path)
            if computed != package_id:
                raise FormatError(
                    f"{rel_path}: package id mismatch for {package_path}: "
                    f"chunk {package_id:#018x} != cityhash {computed:#018x}"
                )
            if package_path in packages:
                raise FormatError(f"duplicate package path {package_path}")
            packages[package_path] = {
                "package_path": package_path,
                "package_id": f"{package_id:016x}",
                "package_type": PACKAGE_EXTENSIONS[ext],
                "pak_path": rel_path,
                "container_file": main_path.name,
                "container_id": f"{main_toc.header.container_id:016x}",
                "chunks": [_chunk_record(main_toc, ud)],
            }
        elif ext == ".ubulk":
            if type_id != CHUNK_TYPE_BULK_DATA:
                raise FormatError(
                    f"{rel_path}: .ubulk file points to chunk type {type_id}, expected BulkData"
                )
            package_path = mounted[: -len(".ubulk")]
            bulk_package_id = int.from_bytes(cid[:8], "little")
            if package_id_from_path(package_path) != bulk_package_id:
                raise FormatError(f"{rel_path}: BulkData chunk package-id field mismatch")
            pending_bulk.append((package_path, ud))
        elif ext == ".ushaderbytecode":
            if type_id != CHUNK_TYPE_SHADER_CODE_LIBRARY:
                raise FormatError(
                    f"{rel_path}: .ushaderbytecode file points to chunk type {type_id}, "
                    "expected ShaderCodeLibrary"
                )
            chunk = _chunk_record(main_toc, ud)
            non_package.append(
                {
                    "pak_path": rel_path,
                    "mounted_path": mounted,
                    "id": chunk["id"],
                    "type": chunk["type"],
                    "type_id": chunk["type_id"],
                    "chunk_index": chunk["chunk_index"],
                    "toc_index": chunk["toc_index"],
                    "offset": chunk["offset"],
                    "length": chunk["length"],
                    "compressed": chunk["compressed"],
                }
            )
        else:
            raise FormatError(f"{rel_path}: unexpected file extension {ext!r}")

    for package_path, ud in pending_bulk:
        record = packages.get(package_path)
        if record is None:
            raise FormatError(f"BulkData file without matching package: {package_path}")
        record["chunks"].append(_chunk_record(main_toc, ud))
    for record in packages.values():
        record["chunks"][1:] = sorted(record["chunks"][1:], key=lambda c: c["toc_index"])

    non_package_records = sorted(non_package, key=lambda r: r["toc_index"])

    # ContainerHeader chunk (uncompressed here) -> FIoContainerHeader v5.
    container_header_indices = [
        i for i in range(len(main_toc.chunk_ids)) if main_toc.chunk_type_id(i) == CHUNK_TYPE_CONTAINER_HEADER
    ]
    if len(container_header_indices) != 1:
        raise FormatError(
            f"expected exactly one ContainerHeader chunk in {main_path.name}, "
            f"found {len(container_header_indices)}"
        )
    ch_index = container_header_indices[0]
    ch_cid = main_toc.chunk_ids[ch_index]
    if int.from_bytes(ch_cid[:8], "little") != main_toc.header.container_id:
        raise FormatError("ContainerHeader chunk id container field != TOC container id")
    ch_bytes = read_chunk_bytes(main_toc, main_ucas, ch_index)
    container_header = parse_container_header(ch_bytes, main_toc.header.container_id)

    sorted_package_paths = sorted(packages)
    directory_package_ids = {int(packages[p]["package_id"], 16) for p in sorted_package_paths}
    header_package_ids = set(container_header.package_ids)
    if directory_package_ids != header_package_ids:
        missing = len(directory_package_ids - header_package_ids)
        extra = len(header_package_ids - directory_package_ids)
        raise FormatError(
            f"ContainerHeader package ids differ from directory index ({missing} missing, {extra} extra)"
        )

    # Build packages.jsonl.
    package_records = [packages[p] for p in sorted_package_paths]
    packages_text = "".join(
        json.dumps(rec, ensure_ascii=True, separators=(",", ":")) + "\n" for rec in package_records
    )
    packages_bytes = packages_text.encode("utf-8")

    # Build unindexed_chunks.jsonl: main entries not referenced by directory index, then global.
    unindexed_records: list[dict] = []
    main_unindexed_indices = [i for i in range(len(main_toc.chunk_ids)) if i not in referenced_main]
    for index in main_unindexed_indices:
        unindexed_records.append(_unindexed_record(main_toc, index, "main", main_path.name))
    global_unindexed_indices = list(range(len(global_toc.chunk_ids)))
    for index in global_unindexed_indices:
        unindexed_records.append(_unindexed_record(global_toc, index, "global", global_path.name))
    unindexed_text = "".join(
        json.dumps(rec, ensure_ascii=True, separators=(",", ":")) + "\n" for rec in unindexed_records
    )
    unindexed_bytes = unindexed_text.encode("utf-8")

    # Accounting: every TOC index must appear exactly once across artifacts + non-package entries.
    used_main: list[int] = []
    for rec in package_records:
        used_main.extend(c["toc_index"] for c in rec["chunks"])
    used_main.extend(e["toc_index"] for e in non_package_records)
    used_main.extend(main_unindexed_indices)
    if sorted(used_main) != list(range(len(main_toc.chunk_ids))):
        raise FormatError("main TOC accounting mismatch: chunks are missing or duplicated in artifacts")
    used_global = list(global_unindexed_indices)
    if sorted(used_global) != list(range(len(global_toc.chunk_ids))):
        raise FormatError("global TOC accounting mismatch")

    # Package directory/folder statistics.
    by_mount: collections.Counter = collections.Counter()
    game_top: collections.Counter = collections.Counter()
    engine_top: collections.Counter = collections.Counter()
    plugin_top: dict[str, collections.Counter] = {}
    by_directory: collections.Counter = collections.Counter()
    chunk_count_histogram: collections.Counter = collections.Counter()
    package_type_counts: collections.Counter = collections.Counter()
    for rec in package_records:
        path = rec["package_path"]
        parts = path[1:].split("/")
        mount = parts[0]
        by_mount[mount] += 1
        by_directory["/" + "/".join(parts[:-1])] += 1
        package_type_counts[rec["package_type"]] += 1
        chunk_count_histogram[str(len(rec["chunks"]))] += 1
        if mount == "Game":
            game_top[parts[1] if len(parts) > 2 else "(root)"] += 1
        elif mount == "Engine":
            engine_top[parts[1] if len(parts) > 2 else "(root)"] += 1
        else:
            sub = parts[1] if len(parts) > 2 else "(root)"
            plugin_top.setdefault(mount, collections.Counter())[sub] += 1

    plugins = sorted(m for m in by_mount if m not in ("Game", "Engine"))
    unindexed_main_types = collections.Counter(
        CHUNK_TYPES[main_toc.chunk_type_id(i)] for i in main_unindexed_indices
    )
    unindexed_global_types = collections.Counter(
        CHUNK_TYPES[global_toc.chunk_type_id(i)] for i in global_unindexed_indices
    )

    summary = {
        "generator": "tools/iostore/package_index.py",
        "format": "unreal-iostore-toc-v8+container-header-v5",
        "source_files": {
            global_path.name: {"size_bytes": global_toc.file_size, "sha256": global_toc.sha256},
            global_ucas.name: {
                "size_bytes": global_ucas_info["size_bytes"],
                "sha256": global_ucas_info["sha256"],
            },
            main_path.name: {"size_bytes": main_toc.file_size, "sha256": main_toc.sha256},
            main_ucas.name: {
                "size_bytes": main_ucas_info["size_bytes"],
                "sha256": main_ucas_info["sha256"],
            },
        },
        "containers": {
            "global": _toc_summary(global_toc, "global", global_path.name, global_ucas_info),
            "main": _toc_summary(main_toc, "main", main_path.name, main_ucas_info),
        },
        "directory_index": {
            "container": "main",
            "file": main_path.name,
            "mount_point": main_di.mount_point,
            "directory_entries": main_di.directory_entry_count,
            "file_entries": main_di.file_entry_count,
            "string_table_entries": main_di.string_count,
            "blob_bytes": main_di.total_bytes,
            "bytes_consumed": main_di.consumed_bytes,
            "all_entries_reachable": len(main_di.files) == main_di.file_entry_count,
            "extension_counts": dict(sorted(extension_counts.items())),
            "global_directory_index_bytes": global_toc.header.directory_index_size,
        },
        "packages": {
            "total": len(package_records),
            "by_package_type": dict(sorted(package_type_counts.items())),
            "by_mount": dict(sorted(by_mount.items())),
            "game_top_level_folders": dict(sorted(game_top.items())),
            "engine_top_level_folders": dict(sorted(engine_top.items())),
            "plugin_counts": {p: by_mount[p] for p in plugins},
            "plugin_top_level_folders": {
                p: dict(sorted(plugin_top.get(p, {}).items())) for p in plugins
            },
            "by_directory": dict(sorted(by_directory.items())),
            "chunk_count_histogram": dict(sorted(chunk_count_histogram.items(), key=lambda kv: int(kv[0]))),
        },
        "chunk_accounting": {
            "main": {
                "toc_entry_count": len(main_toc.chunk_ids),
                "directory_indexed": {
                    "package_export_chunks": sum(1 for r in package_records for c in r["chunks"] if c["type_id"] == 1),
                    "bulk_data_chunks": sum(1 for r in package_records for c in r["chunks"] if c["type_id"] == 2),
                    "non_package_shader_library_chunks": len(non_package_records),
                    "total": sum(len(r["chunks"]) for r in package_records) + len(non_package_records),
                },
                "unindexed": {
                    "total": len(main_unindexed_indices),
                    "by_type": dict(sorted(unindexed_main_types.items())),
                },
                "all_toc_indices_accounted_once": True,
            },
            "global": {
                "toc_entry_count": len(global_toc.chunk_ids),
                "directory_indexed": {
                    "package_export_chunks": 0,
                    "bulk_data_chunks": 0,
                    "non_package_shader_library_chunks": 0,
                    "total": 0,
                },
                "unindexed": {
                    "total": len(global_unindexed_indices),
                    "by_type": dict(sorted(unindexed_global_types.items())),
                },
                "all_toc_indices_accounted_once": True,
            },
        },
        "container_header": {
            "container": "main",
            "chunk_toc_index": ch_index,
            "chunk_id": ch_cid.hex(),
            "chunk_offset": main_toc.offsets[ch_index],
            "chunk_length": main_toc.lengths[ch_index],
            "chunk_meta_flags": main_toc.meta_flags[ch_index],
            "chunk_sha256": sha256_bytes(ch_bytes),
            "chunk_raw_bytes": len(ch_bytes),
            "magic": f"0x{CONTAINER_HEADER_MAGIC:08x}",
            "version": container_header.version,
            "container_id": f"{container_header.container_id:016x}",
            "package_count": len(container_header.package_ids),
            "package_ids_strictly_ascending": True,
            "package_ids_match_directory_index": True,
            "store_entries": {
                "buffer_bytes": container_header.store.buffer_bytes,
                "entry_count": container_header.store.entry_count,
                "entry_size": container_header.store.entry_size,
                "array_data_bytes": container_header.store.array_data_bytes,
                "imported_package_refs": container_header.store.imported_refs_total,
                "imported_package_refs_unique": container_header.store.imported_refs_unique,
                "entries_with_imported_packages": container_header.store.imported_entries,
                "shader_map_hash_refs": container_header.store.shader_hash_refs_total,
                "entries_with_shader_map_hashes": container_header.store.shader_hash_entries,
                "array_coverage_exact": container_header.store.array_coverage_exact,
            },
            "optional_segment_package_ids": len(container_header.optional_segment_package_ids),
            "optional_segment_store_entries_bytes": container_header.optional_segment_store_entries_bytes,
            "redirect_name_map_names": container_header.redirect_name_map_count,
            "localized_packages": container_header.localized_packages_count,
            "package_redirects": container_header.package_redirects_count,
            "soft_package_references": {
                "serial_info_offset": container_header.soft_package_references_offset,
                "serial_info_size": container_header.soft_package_references_size,
                "present": container_header.has_soft_package_references,
            },
            "trailing_padding_bytes": container_header.trailing_padding_bytes,
        },
        "non_package_directory_entries": non_package_records,
        "artifacts": {
            "packages.jsonl": {
                "records": len(package_records),
                "bytes": len(packages_bytes),
                "sha256": sha256_bytes(packages_bytes),
            },
            "unindexed_chunks.jsonl": {
                "records": len(unindexed_records),
                "bytes": len(unindexed_bytes),
                "sha256": sha256_bytes(unindexed_bytes),
            },
        },
    }
    summary_bytes = (json.dumps(summary, indent=2, ensure_ascii=True) + "\n").encode("utf-8")
    return {
        "packages.jsonl": packages_bytes,
        "unindexed_chunks.jsonl": unindexed_bytes,
        "summary.json": summary_bytes,
    }


ARTIFACT_NAMES = ("packages.jsonl", "unindexed_chunks.jsonl", "summary.json")


def write_artifacts(artifacts: dict[str, bytes], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ARTIFACT_NAMES:
        (out_dir / name).write_bytes(artifacts[name])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--paks-dir",
        default=None,
        help="directory containing global.utoc and the main .utoc "
        "(default: $DG_PAKS_DIR or C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Content\\Paks)",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT_DIR),
        help=f"output artifact directory (default: {DEFAULT_OUT_DIR})",
    )
    args = parser.parse_args(argv)
    paks_dir = resolve_paks_dir(args.paks_dir)
    out_dir = Path(args.out)
    try:
        artifacts = build_artifacts(paks_dir)
    except (FormatError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    write_artifacts(artifacts, out_dir)
    summary = json.loads(artifacts["summary.json"])
    print(f"paks_dir: {paks_dir}")
    print(f"out_dir:  {out_dir}")
    print(f"packages: {summary['packages']['total']} ({summary['packages']['by_package_type']})")
    print(f"package mounts: {summary['packages']['by_mount']}")
    print(
        "chunks: main "
        f"{summary['chunk_accounting']['main']['toc_entry_count']} "
        f"(unindexed {summary['chunk_accounting']['main']['unindexed']['total']}), "
        f"global {summary['chunk_accounting']['global']['toc_entry_count']}"
    )
    print(f"container_header packages: {summary['container_header']['package_count']} "
          f"sha256={summary['container_header']['chunk_sha256']}")
    for name in ARTIFACT_NAMES:
        data = artifacts[name]
        print(f"artifact {name}: {len(data)} bytes sha256={sha256_bytes(data)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
