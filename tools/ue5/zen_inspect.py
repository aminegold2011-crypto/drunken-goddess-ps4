#!/usr/bin/env python3
"""Inspect UE 5.8 IoStore containers and Zen cooked-package headers.

Target release: Drunken Goddess Reflux (UE 5.8, unversioned cooked packages)
in ``<original>/PUKEY_GODDESS_SHOT_TRICK/Content/Paks``:
``PUKEY_GODDESS_SHOT_TRICK-Windows.utoc/.ucas`` and ``global.utoc/.ucas``.

Modes (default is --summary):
  --summary            container + directory index + ContainerHeader overview
  --list               one line per TOC chunk (filter with --type/--limit)
  --package SELECTOR   dump one uncompressed ExportBundleData Zen package
                       (SELECTOR = TOC index, or a unique path/name substring)
  --container-header   dump the ContainerHeader v5 store entries/tail
  --verify-all         validate all strict invariants over every readable
                       package/chunk and print aggregate checks

Everything is pure Python standard library.  Oodle-compressed chunks cannot be
decompressed without an Oodle runtime and raise CompressedChunkError.  Of the
4,201 main ExportBundleData chunks, 875 are stored uncompressed and fully
parsed by this tool; 3,326 are Oodle-compressed.  The tool does not decode
serialized export payload properties (needs .usmap mappings, see a07).

Format notes and verified sample dumps: docs/formats/zen_assets.md.
This file contains no game data.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TOC_MAGIC = bytes.fromhex("2d3d3d2d2d3d3d2d2d3d3d2d2d3d3d2d")  # -==--==--==--==-
TOC_VERSION = 8  # EIoStoreTocVersion::ReplaceIoChunkHashWithIoHash
TOC_HEADER_SIZE = 0x90
TOC_CHUNK_ID_SIZE = 12
TOC_OFFSET_LENGTH_SIZE = 10
TOC_BLOCK_ENTRY_SIZE = 12
TOC_META_ENTRY_SIZE = 24
TOC_METHOD_TEXT_SIZE = 32

TOC_CONTAINER_FLAG_COMPRESSED = 0x01
TOC_CONTAINER_FLAG_ENCRYPTED = 0x02
TOC_CONTAINER_FLAG_SIGNED = 0x04
TOC_CONTAINER_FLAG_INDEXED = 0x08
TOC_CONTAINER_FLAG_ONDEMAND = 0x10
TOC_CONTAINER_FLAG_PATCH = 0x20

CONTAINER_FLAG_NAMES = (
    (TOC_CONTAINER_FLAG_COMPRESSED, "Compressed"),
    (TOC_CONTAINER_FLAG_ENCRYPTED, "Encrypted"),
    (TOC_CONTAINER_FLAG_SIGNED, "Signed"),
    (TOC_CONTAINER_FLAG_INDEXED, "Indexed"),
    (TOC_CONTAINER_FLAG_ONDEMAND, "OnDemand"),
    (TOC_CONTAINER_FLAG_PATCH, "Patch"),
)

# EIoChunkType5 (byte 11 of FIoChunkId, masked with 0x3f on disk)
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
CHUNK_TYPE_CONTAINER_HEADER = 6

CONTAINER_HEADER_MAGIC = 0x496F436E  # bytes "nCoI"
CONTAINER_HEADER_VERSION = 5  # EIoContainerHeaderVersion::SoftPackageReferencesOffset
CONTAINER_HEADER_ENTRY_SIZE = 16  # FFilePackageStoreEntry v5: imported + shader CArrayView
IMPORTED_PACKAGE_ID_SIZE = 8
SHADER_HASH_ELEMENT_SIZE = 8  # observed tiling; retoc declares FSHAHash (20 B)

ZEN_SUMMARY_SIZE = 52  # 13 * u32
PACKAGE_FILE_TAG = bytes.fromhex("c1832a9e")  # 0x9e2a83c1 (UE PACKAGE_FILE_TAG LE)
PACKAGE_FILE_TAG_U32 = 0x9E2A83C1
NAME_HASH_VERSION = 0xC1640000
MAP_NAME_KINDS = {0: "Package", 1: "Container", 2: "Global"}

PACKAGE_FLAG_BITS = (
    (0x00000001, "PKG_NewlyCreated"),
    (0x00000002, "PKG_ClientOptional"),
    (0x00000004, "PKG_ServerSideOnly"),
    (0x00000010, "PKG_CompiledIn"),
    (0x00000020, "PKG_ForDiffing"),
    (0x00000040, "PKG_EditorOnly"),
    (0x00000080, "PKG_Developer"),
    (0x00000100, "PKG_UncookedOnly"),
    (0x00000200, "PKG_Cooked"),
    (0x00000400, "PKG_ContainsNoAsset"),
    (0x00000800, "PKG_NotExternallyReferenceable"),
    (0x00001000, "PKG_AccessSpecifierEpicInternal"),
    (0x00002000, "PKG_UnversionedProperties"),
    (0x00004000, "PKG_ContainsMapData"),
    (0x00008000, "PKG_IsSaving"),
    (0x00010000, "PKG_Compiling"),
    (0x00020000, "PKG_ContainsMap"),
    (0x00040000, "PKG_RequiresLocalizationGather"),
    (0x00080000, "PKG_LoadUncooked"),
    (0x00100000, "PKG_PlayInEditor"),
    (0x00200000, "PKG_ContainsScript"),
    (0x00400000, "PKG_DisallowExport"),
    (0x08000000, "PKG_CookGenerated"),
    (0x10000000, "PKG_DynamicImports"),
    (0x20000000, "PKG_RuntimeGenerated"),
    (0x40000000, "PKG_ReloadingForCooker"),
    (0x80000000, "PKG_FilterEditorOnly"),
)

OBJECT_FLAG_BITS = (
    (0x00000001, "Public"),
    (0x00000002, "Standalone"),
    (0x00000008, "Transactional"),
    (0x00000010, "ClassDefaultObject"),
    (0x00000020, "ArchetypeObject"),
)

FILTER_FLAG_NAMES = {0: "None", 1: "NotForClient", 2: "NotForServer"}
COMMAND_TYPE_NAMES = {0: "Create", 1: "Serialize"}
OBJECT_INDEX_TYPE_NAMES = {0: "Export", 1: "ScriptImport", 2: "PackageImport", 3: "Null"}
OBJECT_INDEX_MASK = (1 << 62) - 1

DEFAULT_PAKS_DIR = (
    Path(os.environ.get("DG_ORIGINAL_DIR", r"C:\dgps4-cache\original"))
    / "PUKEY_GODDESS_SHOT_TRICK"
    / "Content"
    / "Paks"
)
DEFAULT_UTOC_NAME = "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"


# ---------------------------------------------------------------------------
# Errors and small helpers
# ---------------------------------------------------------------------------

class ZenFormatError(Exception):
    """Raised when a container or Zen structure violates the parsed format."""


class UnsupportedFeatureError(ZenFormatError):
    """A valid feature/variant outside what this release-targeted tool parses."""


class CompressedChunkError(ZenFormatError):
    """Chunk needs an Oodle decoder, which this pure-Python tool lacks."""

    def __init__(
        self,
        chunk_index: int,
        chunk_type: str,
        block_ids: Sequence[int],
        method_ids: Sequence[int],
        method_names: Sequence[str],
    ) -> None:
        self.chunk_index = int(chunk_index)
        self.chunk_type = chunk_type
        self.block_ids = list(block_ids)
        self.method_ids = list(method_ids)
        self.method_names = list(method_names)
        ids = ", ".join(
            f"block {b} method {m} ({n})"
            for b, m, n in zip(self.block_ids, self.method_ids, self.method_names)
        )
        super().__init__(
            f"chunk {chunk_index} ({chunk_type}) is Oodle-compressed and cannot be "
            f"read without an Oodle runtime: {ids}"
        )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def hx(value: int, width: int = 16) -> str:
    return f"0x{value:0{width}x}"


def decode_flags(value: int, table: Sequence[Tuple[int, str]]) -> List[str]:
    names = [name for bit, name in table if value & bit]
    known = sum(bit for bit, _ in table if value & bit)
    if value & ~known:
        names.append(f"UNKNOWN_0x{value & ~known:08x}")
    return names


def decode_package_flags(value: int) -> List[str]:
    return decode_flags(value, PACKAGE_FLAG_BITS)


def decode_object_flags(value: int) -> List[str]:
    return decode_flags(value, OBJECT_FLAG_BITS)


def decode_object_index(value: int) -> Dict[str, Any]:
    """Decode an FPackageObjectIndex / import-map entry (64-bit bitfield)."""
    index_type = (value >> 62) & 0x3
    body = value & OBJECT_INDEX_MASK
    out: Dict[str, Any] = {
        "raw": hx(value),
        "type": OBJECT_INDEX_TYPE_NAMES[index_type],
        "type_id": index_type,
    }
    if index_type == 0:  # Export (low 32 bits per CUE4Parse AsExport)
        out["export_index"] = body & 0xFFFFFFFF
    elif index_type == 1:  # ScriptImport
        out["global_hash_index"] = body
    elif index_type == 2:  # PackageImport
        out["package_index"] = (body >> 32) & ((1 << 30) - 1)
        out["hash_index"] = body & 0xFFFFFFFF
    else:  # Null
        out["is_all_ones"] = value == 0xFFFFFFFFFFFFFFFF
        out["value"] = body
    return out


def format_object_index_short(value: int) -> str:
    decoded = decode_object_index(value)
    kind = decoded["type"]
    if kind == "Null":
        if decoded["is_all_ones"]:
            return "Null"
        return f"Null?(value=0x{decoded['value']:x},raw={decoded['raw']})"
    if kind == "Export":
        return f"Export[{decoded['export_index']}]"
    if kind == "ScriptImport":
        return f"ScriptImport[0x{decoded['global_hash_index']:x}]"
    return f"PackageImport[pkg={decoded['package_index']},hash={decoded['hash_index']}]"


def format_object_index_long(value: int) -> str:
    decoded = decode_object_index(value)
    kind = decoded["type"]
    raw = decoded["raw"]
    if kind == "Null":
        return f"{raw} {kind}" + ("" if decoded["is_all_ones"] else f"(value=0x{decoded['value']:x})")
    if kind == "Export":
        return f"{raw} Export[{decoded['export_index']}]"
    if kind == "ScriptImport":
        return f"{raw} ScriptImport[hash_index=0x{decoded['global_hash_index']:x}]"
    return (
        f"{raw} PackageImport[package_index={decoded['package_index']},"
        f"hash_index={decoded['hash_index']}]"
    )


class BufReader:
    """Bounds-checked little-endian cursor over an immutable bytes buffer."""

    __slots__ = ("data", "pos", "label")

    def __init__(self, data: bytes, pos: int = 0, label: str = "buffer") -> None:
        self.data = data
        self.pos = pos
        self.label = label

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def need(self, count: int) -> None:
        if count < 0 or self.pos < 0 or self.pos + count > len(self.data):
            raise ZenFormatError(
                f"{self.label}: need {count} byte(s) at offset {self.pos}, "
                f"only {len(self.data) - self.pos} available (size {len(self.data)})"
            )

    def bytes(self, count: int) -> bytes:
        self.need(count)
        out = self.data[self.pos:self.pos + count]
        self.pos += count
        return out

    def unpack(self, fmt: str) -> Tuple[Any, ...]:
        size = struct.calcsize(fmt)
        self.need(size)
        out = struct.unpack_from(fmt, self.data, self.pos)
        self.pos += size
        return out

    def u8(self) -> int:
        return self.bytes(1)[0]

    def u16(self) -> int:
        return self.unpack("<H")[0]

    def i16be(self) -> int:
        return self.unpack(">h")[0]

    def u32(self) -> int:
        return self.unpack("<I")[0]

    def i32(self) -> int:
        return self.unpack("<i")[0]

    def u64(self) -> int:
        return self.unpack("<Q")[0]

    def i64(self) -> int:
        return self.unpack("<q")[0]

    def fstring(self) -> str:
        """Read an Unreal FString (positive: NUL-terminated UTF-8/ASCII)."""
        length = self.i32()
        if length == 0:
            return ""
        if length > 0:
            raw = self.bytes(length)
            if raw.endswith(b"\x00"):
                raw = raw[:-1]
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError:
                return raw.decode("latin-1")
        units = -length
        raw = self.bytes(units * 2)
        try:
            text = raw.decode("utf-16-le")
        except UnicodeDecodeError as exc:
            raise ZenFormatError(f"{self.label}: invalid UTF-16 FString at {self.pos}") from exc
        return text.rstrip("\x00")


def read_name_batch(
    data: bytes, pos: int, *, label: str = "name batch", keep_hashes: bool = False
) -> Tuple[List[str], Dict[str, Any], int]:
    """Parse a Zen/FNameMap name batch (num, num_bytes, hash version, hashes, lengths, chars)."""
    reader = BufReader(data, pos, label)
    count = reader.u32()
    meta: Dict[str, Any] = {
        "offset": pos,
        "count": count,
        "num_bytes": 0,
        "hash_version": None,
        "lengths": [],
    }
    if count == 0:
        meta["end"] = reader.pos
        return [], meta, reader.pos
    if count > 10_000_000:
        raise ZenFormatError(f"{label}: implausible name count {count} at offset {pos}")
    num_bytes = reader.u32()
    hash_version = reader.u64()
    hash_raw = reader.bytes(count * 8)
    length_words = list(struct.unpack(f">{count}h", reader.bytes(count * 2)))
    names: List[str] = []
    for word in length_words:
        unsigned = word & 0xFFFF
        if unsigned & 0x8000:
            units = unsigned & 0x7FFF
            raw = reader.bytes(units * 2)
            try:
                name = raw.decode("utf-16-le")
            except UnicodeDecodeError as exc:
                raise ZenFormatError(
                    f"{label}: invalid UTF-16 name at offset {reader.pos - units * 2}"
                ) from exc
        else:
            units = unsigned
            raw = reader.bytes(units)
            try:
                name = raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ZenFormatError(
                    f"{label}: invalid UTF-8 name at offset {reader.pos - units}"
                ) from exc
        names.append(name)
    actual_bytes = reader.pos - (pos + 4 + 4 + 8 + count * 8 + count * 2)
    if actual_bytes != num_bytes:
        raise ZenFormatError(
            f"{label}: num_bytes={num_bytes} but decoded name bytes={actual_bytes} "
            f"(names start offset {pos + 16 + count * 10})"
        )
    meta.update(
        {
            "num_bytes": num_bytes,
            "hash_version": hx(hash_version),
            "hash_version_int": hash_version,
            "length_words": length_words,
            "actual_bytes": actual_bytes,
            "end": reader.pos,
        }
    )
    if keep_hashes:
        meta["name_hashes"] = [
            hx(v) for v in struct.unpack_from(f"<{count}Q", hash_raw, 0)
        ]
    return names, meta, reader.pos


def decode_mapped_name(index_type: int, number: int, names: Sequence[str], label: str) -> Tuple[str, int]:
    """Resolve an FMappedName (u32 index+kind, u32 number) against a name batch."""
    index = index_type & 0x3FFFFFFF
    kind = (index_type >> 30) & 0x3
    if index >= len(names):
        raise ZenFormatError(
            f"{label}: mapped name index {index} out of range for {len(names)} names"
        )
    base = names[index]
    text = f"{base}_{number - 1}" if number else base
    return text, kind


# ---------------------------------------------------------------------------
# .utoc TOC v8
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CompressionBlock:
    offset: int
    compressed_size: int
    uncompressed_size: int
    method: int


@dataclass
class Toc:
    path: Path
    size: int
    sha256: str
    version: int
    reserved0: int
    reserved1: int
    header_size: int
    entry_count: int
    block_count: int
    block_entry_size: int
    method_count: int
    method_len: int
    comp_block_size: int
    dir_index_size: int
    partition_count: int
    container_id: int
    encryption_key_guid: str
    container_flags: int
    encryption_method: int
    reserved4: int
    seeds_count: int
    partition_size: int
    nohash_count: int
    res7: int
    reserved8: Tuple[int, ...]
    chunk_ids: List[int]
    chunk_indices: List[int]
    chunk_reserved_bytes: List[int]
    chunk_types: List[int]
    chunk_type_names: List[str]
    chunk_id_raw: List[bytes]
    offsets: List[Tuple[int, int]]  # (virtual offset, logical length)
    seeds: List[int]
    nohash: List[int]
    blocks: List[CompressionBlock]
    methods: List[str]  # index 0 is implicit "None"
    dirindex: bytes
    metas: List[Tuple[str, int, str]]  # (hash hex, flags byte, pad hex)
    sections: Dict[str, Tuple[int, int]] = field(default_factory=dict)


def _section(toc_sections: Dict[str, Tuple[int, int]], data: bytes, name: str, pos: int, size: int) -> int:
    if size < 0 or pos < 0 or pos + size > len(data):
        raise ZenFormatError(
            f"TOC section {name}: offset {pos} size {size} outside file ({len(data)} bytes)"
        )
    toc_sections[name] = (pos, size)
    return pos + size


def parse_toc(path: Path) -> Toc:
    path = Path(path)
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ZenFormatError(f"cannot read TOC {path}: {exc}") from exc
    if len(data) < TOC_HEADER_SIZE:
        raise ZenFormatError(f"{path.name}: too small for a {TOC_HEADER_SIZE}-byte TOC header")
    if data[:16] != TOC_MAGIC:
        raise ZenFormatError(f"{path.name}: bad TOC magic {data[:16].hex()}")

    version = data[0x10]
    if version != TOC_VERSION:
        raise UnsupportedFeatureError(
            f"{path.name}: TOC version {version}; this tool supports version {TOC_VERSION} only"
        )
    reserved0 = data[0x11]
    reserved1 = struct.unpack_from("<H", data, 0x12)[0]
    header_size = struct.unpack_from("<I", data, 0x14)[0]
    (
        entry_count,
        block_count,
        block_entry_size,
        method_count,
        method_len,
        comp_block_size,
        dir_index_size,
        partition_count,
    ) = struct.unpack_from("<8I", data, 0x18)
    container_id = struct.unpack_from("<Q", data, 0x38)[0]
    encryption_key_guid = data[0x40:0x50].hex()
    container_flags = data[0x50]
    encryption_method = data[0x51]
    reserved4 = struct.unpack_from("<H", data, 0x52)[0]
    seeds_count = struct.unpack_from("<I", data, 0x54)[0]
    partition_size = struct.unpack_from("<Q", data, 0x58)[0]
    nohash_count, res7 = struct.unpack_from("<II", data, 0x60)
    reserved8 = struct.unpack_from("<5Q", data, 0x68)

    if header_size < TOC_HEADER_SIZE:
        raise ZenFormatError(f"{path.name}: TOC header_size {header_size} < 0x90")
    if header_size > len(data):
        raise ZenFormatError(f"{path.name}: TOC header_size {header_size} > file size {len(data)}")
    if block_entry_size != TOC_BLOCK_ENTRY_SIZE:
        raise UnsupportedFeatureError(
            f"{path.name}: compressed block entry size {block_entry_size}; expected {TOC_BLOCK_ENTRY_SIZE}"
        )
    if partition_count != 1:
        raise UnsupportedFeatureError(f"{path.name}: partition_count={partition_count}; expected 1")
    if container_flags & TOC_CONTAINER_FLAG_ENCRYPTED or encryption_method != 0:
        raise UnsupportedFeatureError(
            f"{path.name}: encrypted TOC/container (flags=0x{container_flags:02x}, "
            f"encryption_method={encryption_method}) is unsupported"
        )
    if container_flags & TOC_CONTAINER_FLAG_SIGNED:
        raise UnsupportedFeatureError(f"{path.name}: signed TOC is unsupported")
    if container_flags & (TOC_CONTAINER_FLAG_ONDEMAND | TOC_CONTAINER_FLAG_PATCH):
        raise UnsupportedFeatureError(
            f"{path.name}: OnDemand/Patch container flags 0x{container_flags:02x} are unsupported"
        )
    if comp_block_size <= 0:
        raise ZenFormatError(f"{path.name}: compression block size is 0")
    if method_count and method_len == 0:
        raise ZenFormatError(f"{path.name}: compression method string length is 0")

    sections: Dict[str, Tuple[int, int]] = {}
    sections["header"] = (0, header_size)
    pos = header_size

    chunk_ids: List[int] = []
    chunk_indices: List[int] = []
    chunk_reserved_bytes: List[int] = []
    chunk_types: List[int] = []
    chunk_type_names: List[str] = []
    chunk_id_raw: List[bytes] = []
    end = _section(sections, data, "chunk_ids", pos, entry_count * TOC_CHUNK_ID_SIZE)
    for i in range(entry_count):
        raw = data[pos + i * 12:pos + (i + 1) * 12]
        chunk_ids.append(struct.unpack_from("<Q", raw, 0)[0])
        # Public FIoChunkId layout: 8-byte id, big-endian u16 chunk index, pad u8, type u8.
        # All observed chunk indices and padding bytes are zero.
        chunk_indices.append(int.from_bytes(raw[8:10], "big"))
        chunk_reserved_bytes.append(raw[10])
        chunk_types.append(raw[11] & 0x3F)
        chunk_type_names.append(CHUNK_TYPES.get(raw[11] & 0x3F, f"Unknown_{raw[11] & 0x3F}"))
        chunk_id_raw.append(raw)
    pos = end

    offsets: List[Tuple[int, int]] = []
    end = _section(sections, data, "chunk_offset_lengths", pos, entry_count * TOC_OFFSET_LENGTH_SIZE)
    for i in range(entry_count):
        raw = data[pos + i * 10:pos + (i + 1) * 10]
        offsets.append((int.from_bytes(raw[0:5], "big"), int.from_bytes(raw[5:10], "big")))
    pos = end

    end = _section(sections, data, "perfect_hash_seeds", pos, seeds_count * 4)
    seeds = list(struct.unpack_from(f"<{seeds_count}i", data, pos)) if seeds_count else []
    pos = end

    end = _section(sections, data, "chunks_without_perfect_hash", pos, nohash_count * 4)
    nohash = list(struct.unpack_from(f"<{nohash_count}I", data, pos)) if nohash_count else []
    pos = end

    blocks: List[CompressionBlock] = []
    end = _section(sections, data, "compression_blocks", pos, block_count * TOC_BLOCK_ENTRY_SIZE)
    for i in range(block_count):
        raw = data[pos + i * 12:pos + (i + 1) * 12]
        blocks.append(
            CompressionBlock(
                offset=int.from_bytes(raw[0:5], "little"),
                compressed_size=int.from_bytes(raw[5:8], "little"),
                uncompressed_size=int.from_bytes(raw[8:11], "little"),
                method=raw[11],
            )
        )
    pos = end

    methods = ["None"]
    end = _section(sections, data, "compression_methods", pos, method_count * method_len)
    for i in range(method_count):
        raw = data[pos + i * method_len:pos + (i + 1) * method_len]
        text = raw.split(b"\x00", 1)[0].decode("ascii", "replace")
        methods.append(text)
    pos = end

    end = _section(sections, data, "directory_index", pos, dir_index_size)
    dirindex = data[pos:pos + dir_index_size]
    pos = end

    metas: List[Tuple[str, int, str]] = []
    end = _section(sections, data, "chunk_metadata", pos, entry_count * TOC_META_ENTRY_SIZE)
    for i in range(entry_count):
        off = pos + i * 24
        metas.append((data[off:off + 20].hex(), data[off + 20], data[off + 21:off + 24].hex()))
    pos = end

    if pos != len(data):
        raise ZenFormatError(
            f"{path.name}: TOC sections end at offset {pos} but file size is {len(data)} "
            f"({len(data) - pos} unparsed trailing bytes)"
        )

    for i, block in enumerate(blocks):
        if block.method >= len(methods):
            raise ZenFormatError(
                f"{path.name}: block {i} uses method id {block.method}, "
                f"only {len(methods)} method(s) declared"
            )

    return Toc(
        path=path,
        size=len(data),
        sha256=sha256_bytes(data),
        version=version,
        reserved0=reserved0,
        reserved1=reserved1,
        header_size=header_size,
        entry_count=entry_count,
        block_count=block_count,
        block_entry_size=block_entry_size,
        method_count=method_count,
        method_len=method_len,
        comp_block_size=comp_block_size,
        dir_index_size=dir_index_size,
        partition_count=partition_count,
        container_id=container_id,
        encryption_key_guid=encryption_key_guid,
        container_flags=container_flags,
        encryption_method=encryption_method,
        reserved4=reserved4,
        seeds_count=seeds_count,
        partition_size=partition_size,
        nohash_count=nohash_count,
        res7=res7,
        reserved8=tuple(reserved8),
        chunk_ids=chunk_ids,
        chunk_indices=chunk_indices,
        chunk_reserved_bytes=chunk_reserved_bytes,
        chunk_types=chunk_types,
        chunk_type_names=chunk_type_names,
        chunk_id_raw=chunk_id_raw,
        offsets=offsets,
        seeds=seeds,
        nohash=nohash,
        blocks=blocks,
        methods=methods,
        dirindex=dirindex,
        metas=metas,
        sections=sections,
    )


def toc_container_flags(toc: Toc) -> List[str]:
    return decode_flags(toc.container_flags, CONTAINER_FLAG_NAMES)


def validate_toc_blocks(toc: Toc) -> Dict[str, Any]:
    """Validate the block<->chunk virtual address mapping; return layout stats."""
    bsz = toc.comp_block_size
    block_count = len(toc.blocks)
    used = bytearray(block_count)
    methods = collections.Counter()
    misaligned_chunks = 0
    bad_uncompressed_layout = 0
    bad_raw_sizes = 0
    compressed_not_smaller = 0
    for ci, (voff, length) in enumerate(toc.offsets):
        if length == 0:
            continue
        if voff % bsz != 0:
            misaligned_chunks += 1
            raise ZenFormatError(
                f"TOC chunk {ci}: virtual offset {voff} is not aligned to {bsz}-byte blocks"
            )
        first = voff // bsz
        count = (length + bsz - 1) // bsz
        if first + count > block_count:
            raise ZenFormatError(
                f"TOC chunk {ci}: blocks [{first}, {first + count}) run past "
                f"block table ({block_count})"
            )
        for j in range(count):
            bi = first + j
            if used[bi]:
                raise ZenFormatError(f"TOC chunk {ci}: block {bi} already claimed by another chunk")
            used[bi] = 1
            block = toc.blocks[bi]
            methods[block.method] += 1
            want_usize = bsz if j < count - 1 else length - (count - 1) * bsz
            if block.uncompressed_size != want_usize:
                bad_uncompressed_layout += 1
                raise ZenFormatError(
                    f"TOC chunk {ci}: block {bi} uncompressed_size={block.uncompressed_size}, "
                    f"expected {want_usize} from chunk layout"
                )
            if block.method == 0:
                if block.compressed_size != block.uncompressed_size:
                    bad_raw_sizes += 1
                    raise ZenFormatError(
                        f"TOC chunk {ci}: raw block {bi} has csize={block.compressed_size} "
                        f"!= usize={block.uncompressed_size}"
                    )
            else:
                if block.compressed_size > block.uncompressed_size:
                    compressed_not_smaller += 1
                    raise ZenFormatError(
                        f"TOC chunk {ci}: compressed block {bi} has csize="
                        f"{block.compressed_size} > usize={block.uncompressed_size}"
                    )
    unused = used.count(0)
    if unused:
        raise ZenFormatError(f"TOC block table: {unused} block(s) are not claimed by any chunk")
    return {
        "chunks": toc.entry_count,
        "blocks": block_count,
        "chunk_virtual_offsets_block_aligned": misaligned_chunks == 0,
        "all_blocks_claimed_once": unused == 0,
        "blocks_by_method": {str(k): v for k, v in sorted(methods.items())},
        "blocks_by_method_name": {
            toc.methods[k]: v for k, v in sorted(methods.items())
        },
        "raw_block_csize_equals_usize": bad_raw_sizes == 0,
        "compressed_block_csize_lte_usize": compressed_not_smaller == 0,
        "bad_uncompressed_layout": bad_uncompressed_layout,
    }


# ---------------------------------------------------------------------------
# .ucas reader
# ---------------------------------------------------------------------------

class Container:
    """An .utoc plus its sibling .ucas; reads raw block-aligned chunks."""

    def __init__(self, utoc_path: Path, ucas_path: Optional[Path] = None) -> None:
        self.utoc_path = Path(utoc_path)
        self.toc = parse_toc(self.utoc_path)
        self.ucas_path = Path(ucas_path) if ucas_path is not None else self.utoc_path.with_suffix(".ucas")
        if not self.ucas_path.is_file():
            raise ZenFormatError(f"missing .ucas sidecar {self.ucas_path} for {self.utoc_path}")
        self.ucas_size = self.ucas_path.stat().st_size
        self.layout = validate_toc_blocks(self.toc)
        self._fh = None
        for i, block in enumerate(self.toc.blocks):
            end = block.offset + block.compressed_size
            if block.offset < 0 or block.compressed_size < 0 or end > self.ucas_size:
                raise ZenFormatError(
                    f"TOC block {i} physical range [{block.offset}, {end}) outside "
                    f".ucas ({self.ucas_size} bytes)"
                )

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None

    def __enter__(self) -> "Container":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _file(self):
        if self._fh is None:
            self._fh = open(self.ucas_path, "rb")
        return self._fh

    def chunk_block_ids(self, index: int) -> List[int]:
        if not 0 <= index < self.toc.entry_count:
            raise ZenFormatError(f"chunk index {index} out of range 0..{self.toc.entry_count - 1}")
        voff, length = self.toc.offsets[index]
        if length == 0:
            return []
        bsz = self.toc.comp_block_size
        first = voff // bsz
        count = (length + bsz - 1) // bsz
        return list(range(first, first + count))

    def chunk_method_ids(self, index: int) -> List[int]:
        return [self.toc.blocks[b].method for b in self.chunk_block_ids(index)]

    def is_stored_raw(self, index: int) -> bool:
        return all(m == 0 for m in self.chunk_method_ids(index))

    def read_chunk(self, index: int) -> bytes:
        """Return uncompressed chunk bytes; only stored/uncompressed chunks are supported."""
        if not 0 <= index < self.toc.entry_count:
            raise ZenFormatError(f"chunk index {index} out of range 0..{self.toc.entry_count - 1}")
        voff, length = self.toc.offsets[index]
        if length == 0:
            return b""
        block_ids = self.chunk_block_ids(index)
        method_ids = [self.toc.blocks[b].method for b in block_ids]
        if any(m != 0 for m in method_ids):
            bad_blocks = [b for b, m in zip(block_ids, method_ids) if m != 0]
            bad_methods = [self.toc.blocks[b].method for b in bad_blocks]
            raise CompressedChunkError(
                index,
                self.toc.chunk_type_names[index],
                bad_blocks,
                bad_methods,
                [self.toc.methods[m] for m in bad_methods],
            )
        bsz = self.toc.comp_block_size
        first = block_ids[0]
        chunks: List[bytes] = []
        handle = self._file()
        for bi in block_ids:
            block = self.toc.blocks[bi]
            if block.compressed_size != block.uncompressed_size:
                raise ZenFormatError(
                    f"chunk {index} block {bi}: stored block csize={block.compressed_size} "
                    f"!= usize={block.uncompressed_size}"
                )
            handle.seek(block.offset)
            raw = handle.read(block.compressed_size)
            if len(raw) != block.compressed_size:
                raise ZenFormatError(
                    f"chunk {index} block {bi}: short read at .ucas offset {block.offset}"
                )
            chunks.append(raw)
        joined = b"".join(chunks)
        start = voff - first * bsz
        if start < 0 or start + length > len(joined):
            raise ZenFormatError(
                f"chunk {index}: virtual range [{start}, {start + length}) outside "
                f"{len(joined)} raw block bytes"
            )
        return joined[start:start + length]

    def ucas_stats(self) -> Dict[str, Any]:
        """Descriptive physical layout statistics for the .ucas block table."""
        blocks = self.toc.blocks
        in_table_order = all(
            blocks[i].offset < blocks[i + 1].offset for i in range(len(blocks) - 1)
        )
        aligned16 = sum(1 for b in blocks if b.offset % 16 == 0)
        sorted_blocks = sorted(blocks, key=lambda b: b.offset)
        gaps = []
        overlaps = 0
        cursor = 0
        leading_gap = sorted_blocks[0].offset if sorted_blocks else 0
        for block in sorted_blocks:
            if block.offset < cursor:
                overlaps += 1
            elif block.offset > cursor:
                gaps.append((cursor, block.offset, block.offset - cursor))
            cursor = max(cursor, block.offset + block.compressed_size)
        trailing_gap = self.ucas_size - cursor
        gaps_sum = sum(g[2] for g in gaps)
        gaps_gt_15 = [g for g in gaps if g[2] > 15]
        return {
            "path": str(self.ucas_path),
            "size": self.ucas_size,
            "sha256": sha256_file(self.ucas_path),
            "block_table_physical_order_monotonic": in_table_order,
            "block_offsets_16_aligned": aligned16,
            "block_offsets_16_aligned_all": aligned16 == len(blocks),
            "block_overlaps": overlaps,
            "sum_block_compressed_bytes": sum(b.compressed_size for b in blocks),
            "leading_gap_bytes": leading_gap,
            "trailing_gap_bytes": trailing_gap,
            "gap_count": len(gaps),
            "gap_bytes_sum": gaps_sum,
            "gap_count_gt_15": len(gaps_gt_15),
            "gaps_gt_15_sum": sum(g[2] for g in gaps_gt_15),
            "gaps_gt_15_start_2048_aligned": sum(1 for g in gaps_gt_15 if g[0] % 2048 == 0),
            "gaps_gt_15_end_2048_aligned": sum(1 for g in gaps_gt_15 if g[1] % 2048 == 0),
            "ucas_size_equals_block_sum_plus_gaps": self.ucas_size
            == sum(b.compressed_size for b in blocks) + gaps_sum + leading_gap + trailing_gap,
        }


# ---------------------------------------------------------------------------
# Directory index and pak path -> mounted package path mapping
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class IndexedFile:
    raw_path: str
    mapped_path: str
    package_path: Optional[str]
    extension: str
    user_data: int


@dataclass
class DirectoryIndex:
    mount_point: str
    dir_count: int
    file_count: int
    string_count: int
    files: List[IndexedFile]
    files_by_chunk: Dict[int, List[IndexedFile]]
    stats: Dict[str, Any]


# Rules confirmed against CityHash64 package ids in task a03 / analysis/iostore.
_PLUGIN_PATH_RE = re.compile(r"^[^/]+/Plugins/(?:.*/)?([^/]+)/Content/(.*)$")
_PROJECT_PATH_RE = re.compile(r"^[^/]+/Content/(.*)$")


def map_raw_path(raw_path: str) -> str:
    """Map a raw directory-index path to its mounted UE path (extension preserved)."""
    if raw_path.startswith("Engine/Content/"):
        mapped = "/Engine/" + raw_path[len("Engine/Content/"):]
    else:
        plugin_match = _PLUGIN_PATH_RE.match(raw_path)
        if plugin_match:
            mapped = "/" + plugin_match.group(1) + "/" + plugin_match.group(2)
        else:
            project_match = _PROJECT_PATH_RE.match(raw_path)
            if project_match:
                mapped = "/Game/" + project_match.group(1)
            else:
                mapped = "/" + raw_path
    return mapped


def package_path_from_mapped(mapped_path: str) -> Optional[str]:
    for suffix in (".uasset", ".umap"):
        if mapped_path.endswith(suffix):
            return mapped_path[: -len(suffix)]
    return None


def parse_directory_index(data: bytes) -> DirectoryIndex:
    """Parse FIoDirectoryIndexResource and traverse it from root directory 0."""
    if len(data) == 0:
        return DirectoryIndex(
            mount_point="",
            dir_count=0,
            file_count=0,
            string_count=0,
            files=[],
            files_by_chunk={},
            stats={"empty": True},
        )
    reader = BufReader(data, 0, "directory index")
    mount_point = reader.fstring()
    dir_count = reader.u32()
    dirs = [reader.unpack("<4I") for _ in range(dir_count)]
    file_count = reader.u32()
    files_raw = [reader.unpack("<3I") for _ in range(file_count)]
    string_count = reader.u32()
    strings: List[str] = []
    for _ in range(string_count):
        strings.append(reader.fstring())
    if reader.pos != len(data):
        raise ZenFormatError(
            f"directory index: parsed {reader.pos} of {len(data)} bytes "
            f"({len(data) - reader.pos} trailing)"
        )
    if dir_count == 0:
        raise ZenFormatError("directory index: zero directories (root dir 0 missing)")

    visited_dirs = bytearray(dir_count)
    visited_files = bytearray(file_count)
    indexed_files: List[IndexedFile] = []
    unmapped_user_data_count = 0

    def string_at(index: int, what: str) -> str:
        if index >= len(strings):
            raise ZenFormatError(f"directory index: {what} string index {index} out of range")
        return strings[index]

    def visit_dir(dir_index: int, stack: List[str]) -> None:
        nonlocal unmapped_user_data_count
        if dir_index >= dir_count:
            raise ZenFormatError(f"directory index: dir index {dir_index} out of range")
        if visited_dirs[dir_index]:
            raise ZenFormatError(f"directory index: directory {dir_index} visited twice (cycle?)")
        visited_dirs[dir_index] = 1
        name_index, first_child, next_sibling, first_file = dirs[dir_index]
        pushed = False
        if name_index != 0xFFFFFFFF:
            stack.append(string_at(name_index, f"dir {dir_index}"))
            pushed = True
        seen_chain = set()
        fi = first_file
        while fi != 0xFFFFFFFF:
            if fi >= file_count:
                raise ZenFormatError(f"directory index: file index {fi} out of range")
            if fi in seen_chain:
                raise ZenFormatError(f"directory index: file chain cycle at {fi}")
            seen_chain.add(fi)
            if visited_files[fi]:
                raise ZenFormatError(f"directory index: file {fi} referenced twice")
            visited_files[fi] = 1
            file_name_index, next_file, user_data = files_raw[fi]
            file_name = string_at(file_name_index, f"file {fi}")
            raw_path = "/".join(stack + [file_name])
            mapped = map_raw_path(raw_path)
            package_path = package_path_from_mapped(mapped)
            indexed_files.append(
                IndexedFile(
                    raw_path=raw_path,
                    mapped_path=mapped,
                    package_path=package_path,
                    extension=Path(file_name).suffix.lower(),
                    user_data=user_data,
                )
            )
            fi = next_file
        child = first_child
        seen_children = set()
        while child != 0xFFFFFFFF:
            if child in seen_children:
                raise ZenFormatError(f"directory index: child chain cycle at {child}")
            seen_children.add(child)
            visit_dir(child, stack)
            if child >= dir_count:
                raise ZenFormatError(f"directory index: child dir index {child} out of range")
            child = dirs[child][2]
        if pushed:
            stack.pop()

    visit_dir(0, [])
    if not all(visited_dirs):
        raise ZenFormatError(
            f"directory index: {dir_count - sum(visited_dirs)} of {dir_count} directories unreachable"
        )
    if not all(visited_files):
        raise ZenFormatError(
            f"directory index: {file_count - sum(visited_files)} of {file_count} files unreachable"
        )

    by_chunk: Dict[int, List[IndexedFile]] = {}
    for item in indexed_files:
        by_chunk.setdefault(item.user_data, []).append(item)

    raw_paths = [f.raw_path for f in indexed_files]
    mapped_paths = [f.mapped_path for f in indexed_files]
    ext_counts = collections.Counter(f.extension or "<none>" for f in indexed_files)
    stats = {
        "empty": False,
        "mount_point": mount_point,
        "dir_count": dir_count,
        "file_count": file_count,
        "string_count": string_count,
        "parsed_bytes": reader.pos,
        "all_dirs_reachable_once": all(visited_dirs),
        "all_files_reachable_once": all(visited_files),
        "chunks_with_files": len(by_chunk),
        "multi_file_user_data": sum(1 for v in by_chunk.values() if len(v) > 1),
        "unique_raw_paths": len(set(raw_paths)) == len(raw_paths),
        "unique_mapped_paths": len(set(mapped_paths)) == len(mapped_paths),
        "extension_counts": dict(sorted(ext_counts.items())),
        "raw_root_prefix_counts": dict(
            collections.Counter(p.split("/", 1)[0] for p in raw_paths)
        ),
        "mapped_mount_counts": dict(
            sorted(
                collections.Counter(
                    "/" + p.split("/", 2)[1] if p.startswith("/") and p.count("/") >= 2 else p
                    for p in mapped_paths
                ).items()
            )
        ),
    }
    return DirectoryIndex(
        mount_point=mount_point,
        dir_count=dir_count,
        file_count=file_count,
        string_count=string_count,
        files=indexed_files,
        files_by_chunk=by_chunk,
        stats=stats,
    )


# ---------------------------------------------------------------------------
# FIoContainerHeader v5 (chunk type 6; chunk 527 in the main container)
# ---------------------------------------------------------------------------

def _array_view_spans(
    entries: Sequence[Tuple[int, int, int, int]],
    stride: int,
    buffer_size: int,
) -> Tuple[List[Tuple[int, int, str, int]], Optional[str]]:
    """Compute array byte spans and check perfect tiling after the fixed entries."""
    spans: List[Tuple[int, int, str, int]] = []
    entries_end = len(entries) * CONTAINER_HEADER_ENTRY_SIZE
    for i, (imp_n, imp_off, sh_n, sh_off) in enumerate(entries):
        base = i * CONTAINER_HEADER_ENTRY_SIZE
        if imp_n:
            start = base + imp_off
            end = start + imp_n * IMPORTED_PACKAGE_ID_SIZE
            if start < entries_end or end > buffer_size:
                return [], f"entry {i} imported array [{start}, {end}) outside [{entries_end}, {buffer_size})"
            spans.append((start, end, "imp", i))
        if sh_n:
            start = base + 8 + sh_off
            end = start + sh_n * stride
            if start < entries_end or end > buffer_size:
                return [], f"entry {i} shader array [{start}, {end}) outside [{entries_end}, {buffer_size})"
            spans.append((start, end, "shader", i))
    spans.sort()
    cursor = entries_end
    for start, end, kind, i in spans:
        if start > cursor:
            return spans, f"gap [{cursor}, {start}) before {kind} array of entry {i}"
        if start < cursor:
            return spans, f"overlap at {start} ({kind} array of entry {i} starts before {cursor})"
        cursor = end
    if cursor != buffer_size:
        return spans, f"arrays end at {cursor}, store buffer size is {buffer_size} ({buffer_size - cursor} B unclaimed)"
    return spans, None


def parse_container_header(data: bytes) -> Dict[str, Any]:
    """Parse FIoContainerHeader v5, including store entries and the empty-tail fields."""
    reader = BufReader(data, 0, "ContainerHeader")
    magic = reader.u32()
    if magic != CONTAINER_HEADER_MAGIC:
        raise UnsupportedFeatureError(
            f"ContainerHeader magic 0x{magic:08x}; only v5 magic 0x{CONTAINER_HEADER_MAGIC:08x} is supported"
        )
    version = reader.u32()
    if version != CONTAINER_HEADER_VERSION:
        raise UnsupportedFeatureError(
            f"ContainerHeader version {version}; this tool supports version {CONTAINER_HEADER_VERSION}"
        )
    container_id = reader.u64()
    package_count = reader.u32()
    package_ids_offset = reader.pos
    if package_count > 10_000_000:
        raise ZenFormatError(f"ContainerHeader: implausible package count {package_count}")
    package_ids = list(struct.unpack_from(f"<{package_count}Q", data, reader.pos))
    reader.pos += package_count * 8
    buffer_size_field_offset = reader.pos
    store_buffer_size = reader.u32()
    store_buffer_offset = reader.pos
    store_buffer = reader.bytes(store_buffer_size)
    store_buffer_end = reader.pos
    if store_buffer_size < package_count * CONTAINER_HEADER_ENTRY_SIZE:
        raise ZenFormatError(
            f"ContainerHeader: store buffer {store_buffer_size} B smaller than "
            f"{package_count} entries * 16 B"
        )
    entries: List[Tuple[int, int, int, int]] = []
    for i in range(package_count):
        imp_n, imp_off, sh_n, sh_off = struct.unpack_from(
            "<4I", store_buffer, i * CONTAINER_HEADER_ENTRY_SIZE
        )
        entries.append((imp_n, imp_off, sh_n, sh_off))

    # Auto-detect the shader array element stride; 8 B is expected on this release,
    # 20 B is retoc's declared FSHAHash size and fails tiling (overlaps).
    stride_errors: Dict[int, str] = {}
    chosen_stride: Optional[int] = None
    chosen_spans: List[Tuple[int, int, str, int]] = []
    for stride in (SHADER_HASH_ELEMENT_SIZE, 20):
        spans, err = _array_view_spans(entries, stride, store_buffer_size)
        if err is None:
            if chosen_stride is None:
                chosen_stride = stride
                chosen_spans = spans
        else:
            stride_errors[stride] = err
    if chosen_stride is None:
        raise ZenFormatError(
            "ContainerHeader store-entry arrays do not tile the store buffer with "
            f"stride 8 or 20: {stride_errors}"
        )

    imported_by_entry: List[List[int]] = []
    shaders_by_entry: List[List[str]] = []
    shader_bytes_hex: List[str] = []
    for i, (imp_n, imp_off, sh_n, sh_off) in enumerate(entries):
        base = i * CONTAINER_HEADER_ENTRY_SIZE
        if imp_n:
            addr = base + imp_off
            ids = list(struct.unpack_from(f"<{imp_n}Q", store_buffer, addr))
        else:
            ids = []
        imported_by_entry.append(ids)
        if sh_n:
            addr = base + 8 + sh_off
            raw = store_buffer[addr:addr + sh_n * chosen_stride]
            if chosen_stride == 8:
                shaders_by_entry.append(
                    [hx(v) for v in struct.unpack_from(f"<{sh_n}Q", store_buffer, addr)]
                )
            else:
                shaders_by_entry.append(
                    [raw[j * 20:(j + 1) * 20].hex() for j in range(sh_n)]
                )
        else:
            shaders_by_entry.append([])

    # Validate arrays by decoding across entries (decoding consumes the span bytes).
    all_imported_ids = [pid for ids in imported_by_entry for pid in ids]
    imported_refs_known = sum(1 for pid in all_imported_ids if pid in set(package_ids))
    head_entries = []
    for i, (imp_n, imp_off, sh_n, sh_off) in enumerate(entries):
        head_entries.append(
            {
                "index": i,
                "package_id": package_ids[i],
                "imported_count": imp_n,
                "imported_offset": imp_off,
                "shader_count": sh_n,
                "shader_offset": sh_off,
                "imported_array_address": (i * 16 + imp_off) if imp_n else None,
                "shader_array_address": (i * 16 + 8 + sh_off) if sh_n else None,
                "imported_package_ids": imported_by_entry[i],
                "shader_hashes": shaders_by_entry[i],
            }
        )

    # ---- tail after the store buffer ----
    tail_start = reader.pos
    optional_segment_ids_count = reader.u32()
    optional_segment_ids = list(
        struct.unpack_from(f"<{optional_segment_ids_count}Q", data, reader.pos)
    )
    reader.pos += optional_segment_ids_count * 8
    optional_segment_store_size = reader.u32()
    optional_segment_store = reader.bytes(optional_segment_store_size)
    redirect_name_map_offset = reader.pos
    redirect_names, redirect_meta, redirect_end = read_name_batch(
        data, reader.pos, label="ContainerHeader redirect_name_map"
    )
    reader.pos = redirect_end
    localized_count = reader.u32()
    localized_packages = []
    for _ in range(localized_count):
        source_id = reader.u64()
        name_idx_type = reader.u32()
        name_number = reader.u32()
        decoded_name, name_kind = decode_mapped_name(
            name_idx_type, name_number, redirect_names, "ContainerHeader localized_packages"
        )
        localized_packages.append(
            {
                "source_package_id": source_id,
                "source_package_name": decoded_name,
                "name_kind": name_kind,
            }
        )
    redirect_count = reader.u32()
    package_redirects = []
    for _ in range(redirect_count):
        source_id = reader.u64()
        target_id = reader.u64()
        name_idx_type = reader.u32()
        name_number = reader.u32()
        decoded_name, name_kind = decode_mapped_name(
            name_idx_type, name_number, redirect_names, "ContainerHeader package_redirects"
        )
        package_redirects.append(
            {
                "source_package_id": source_id,
                "target_package_id": target_id,
                "source_package_name": decoded_name,
                "name_kind": name_kind,
            }
        )
    serial_info_field_offset = reader.pos
    serial_info_offset = reader.i64()
    serial_info_size = reader.i64()
    soft_refs_bytes = b""
    soft_refs_present = False
    if serial_info_size > 0:
        if serial_info_offset != reader.pos:
            raise UnsupportedFeatureError(
                f"ContainerHeader: serial_info offset {serial_info_offset} != current position "
                f"{reader.pos}; non-contiguous soft-reference blocks are not implemented"
            )
        if serial_info_offset < 0 or serial_info_offset + serial_info_size > len(data):
            raise ZenFormatError(
                f"ContainerHeader: serial_info [{serial_info_offset}, "
                f"{serial_info_offset + serial_info_size}) outside {len(data)}-byte chunk"
            )
        soft_refs_bytes = data[serial_info_offset:serial_info_offset + serial_info_size]
        reader.pos = serial_info_offset + serial_info_size
        soft_refs_present = any(soft_refs_bytes)
        if soft_refs_present:
            raise UnsupportedFeatureError(
                "ContainerHeader: non-empty soft package references are not implemented "
                f"(serial_info size={serial_info_size}, first bytes={soft_refs_bytes[:16].hex()})"
            )
    if reader.pos != len(data):
        raise ZenFormatError(
            f"ContainerHeader: parsed {reader.pos} of {len(data)} bytes "
            f"({len(data) - reader.pos} trailing)"
        )

    duplicate_package_ids = len(package_ids) - len(set(package_ids))
    package_ids_ascending = all(
        package_ids[i] < package_ids[i + 1] for i in range(len(package_ids) - 1)
    )
    imported_entries = sum(1 for ids in imported_by_entry if ids)
    shader_entries = sum(1 for hashes in shaders_by_entry if hashes)
    return {
        "chunk_size": len(data),
        "sha256": sha256_bytes(data),
        "magic": hx(magic, 8),
        "version": version,
        "container_id": container_id,
        "package_count": package_count,
        "package_ids_offset": package_ids_offset,
        "package_ids": package_ids,
        "duplicate_package_ids": duplicate_package_ids,
        "package_ids_strictly_ascending": package_ids_ascending,
        "store_buffer_size_field_offset": buffer_size_field_offset,
        "store_buffer_offset": store_buffer_offset,
        "store_buffer_size": store_buffer_size,
        "store_buffer_end": store_buffer_end,
        "store_entry_size": CONTAINER_HEADER_ENTRY_SIZE,
        "shader_array_stride": chosen_stride,
        "shader_array_stride_fallback": chosen_stride != SHADER_HASH_ELEMENT_SIZE,
        "shader_stride_errors": stride_errors,
        "store_array_spans_tile_buffer": True,
        "store_array_spans_count": len(chosen_spans),
        "entries_region_bytes": package_count * CONTAINER_HEADER_ENTRY_SIZE,
        "arrays_region_bytes": store_buffer_size - package_count * CONTAINER_HEADER_ENTRY_SIZE,
        "imported_refs_total": len(all_imported_ids),
        "imported_entries": imported_entries,
        "imported_unique_package_ids": len(set(all_imported_ids)),
        "imported_refs_known_packages": imported_refs_known,
        "imported_refs_unknown_packages": len(all_imported_ids) - imported_refs_known,
        "shader_refs_total": sum(len(h) for h in shaders_by_entry),
        "shader_entries": shader_entries,
        "entries": head_entries,
        "tail_offset": tail_start,
        "optional_segment_package_ids": optional_segment_ids,
        "optional_segment_store_entries_bytes": optional_segment_store_size,
        "redirect_name_map_offset": redirect_name_map_offset,
        "redirect_name_map": redirect_names,
        "redirect_name_map_meta": redirect_meta,
        "localized_packages": localized_packages,
        "package_redirects": package_redirects,
        "serial_info_field_offset": serial_info_field_offset,
        "serial_info_offset": serial_info_offset,
        "serial_info_size": serial_info_size,
        "serial_info_offset_matches_position": (
            serial_info_size == 0 or serial_info_offset == serial_info_field_offset + 16
        ),
        "soft_references_bytes_hex": soft_refs_bytes.hex(),
        "soft_references_present": soft_refs_present,
        "tail_exact_end": reader.pos == len(data),
    }


# ---------------------------------------------------------------------------
# Zen package header (ExportBundleData chunk type 1)
# ---------------------------------------------------------------------------

ZEN_SUMMARY_FIELDS = (
    "has_versioning_info",
    "header_size",
    "name_idx_type",
    "name_number",
    "package_flags",
    "cooked_header_size",
    "imported_public_export_hashes_offset",
    "import_map_offset",
    "export_map_offset",
    "export_bundle_entries_offset",
    "dependency_bundle_headers_offset",
    "dependency_bundle_entries_offset",
    "imported_package_names_offset",
)

EXPORT_MAP_ENTRY_FORMAT = "<QQIIQQQQQIB3s"  # 72 bytes
EXPORT_MAP_ENTRY_SIZE = struct.calcsize(EXPORT_MAP_ENTRY_FORMAT)
BULK_DATA_ENTRY_FORMAT = "<qqqIB3s"  # 32 bytes
BULK_DATA_ENTRY_SIZE = struct.calcsize(BULK_DATA_ENTRY_FORMAT)
DEPENDENCY_HEADER_FORMAT = "<iIIII"  # 20 bytes
DEPENDENCY_HEADER_SIZE = struct.calcsize(DEPENDENCY_HEADER_FORMAT)
CELL_EXPORT_MAP_ENTRY_FORMAT = "<QQQIIQ"  # 40 bytes
CELL_EXPORT_MAP_ENTRY_SIZE = struct.calcsize(CELL_EXPORT_MAP_ENTRY_FORMAT)


def _validate_zen_object_index(
    value: int,
    context: str,
    *,
    export_count: int,
    imported_package_count: int,
    imported_hash_count: int,
) -> Dict[str, Any]:
    decoded = decode_object_index(value)
    kind = decoded["type_id"]
    if kind == 0:  # Export
        if decoded["export_index"] >= export_count:
            raise ZenFormatError(
                f"{context}: Export index {decoded['export_index']} out of range "
                f"for {export_count} export(s) (raw {decoded['raw']})"
            )
    elif kind == 2:  # PackageImport
        if decoded["package_index"] >= imported_package_count:
            raise ZenFormatError(
                f"{context}: PackageImport package_index={decoded['package_index']} "
                f"out of range for {imported_package_count} imported package name(s) "
                f"(raw {decoded['raw']})"
            )
        if decoded["hash_index"] >= imported_hash_count:
            raise ZenFormatError(
                f"{context}: PackageImport hash_index={decoded['hash_index']} "
                f"out of range for {imported_hash_count} imported public hash(es) "
                f"(raw {decoded['raw']})"
            )
    elif kind == 3:  # Null
        if value != 0xFFFFFFFFFFFFFFFF:
            raise ZenFormatError(
                f"{context}: Null object index must be 0xffffffffffffffff, got {decoded['raw']}"
            )
    return decoded


def parse_zen_package(
    data: bytes,
    *,
    chunk_index: Optional[int] = None,
    container_header_version: int = CONTAINER_HEADER_VERSION,
) -> Dict[str, Any]:
    """Parse an uncompressed UE 5.8 unversioned Zen package header.

    Strict checks cover every invariant observed across the 875 stored
    ExportBundleData chunks of the release.  Export payloads are left opaque.
    """
    label = (
        f"Zen package chunk {chunk_index}" if chunk_index is not None else "Zen package"
    )
    if len(data) < ZEN_SUMMARY_SIZE + 4:
        raise ZenFormatError(f"{label}: too small ({len(data)} bytes)")
    summary_values = struct.unpack_from("<13I", data, 0)
    summary = dict(zip(ZEN_SUMMARY_FIELDS, summary_values))
    pos = ZEN_SUMMARY_SIZE

    if summary["has_versioning_info"] != 0:
        raise UnsupportedFeatureError(
            f"{label}: has_versioning_info={summary['has_versioning_info']}; versioned Zen "
            "packages are not implemented by this release-targeted tool (all 875 stored "
            "packages are unversioned, has_versioning_info=0)"
        )
    if container_header_version >= 5:
        cell_import_map_offset, cell_export_map_offset = struct.unpack_from("<ii", data, pos)
        pos += 8
    else:
        cell_import_map_offset = cell_export_map_offset = summary["export_bundle_entries_offset"]

    names_start = pos
    names, name_meta, names_end = read_name_batch(
        data, pos, label=f"{label} name batch"
    )
    if not names:
        raise ZenFormatError(f"{label}: empty package name batch")
    package_name, package_name_kind = decode_mapped_name(
        summary["name_idx_type"], summary["name_number"], names, f"{label} package name"
    )

    # Unversioned heuristic used by retoc for header_version >= 2: bulk-data
    # padding + bulk map size/entries sit immediately after the name batch.
    bulk_pad_offset = names_end
    bulk_reader = BufReader(data, names_end, f"{label} bulk map")
    bulk_pad_count = bulk_reader.u64()
    if bulk_pad_count > 1_000_000:
        raise ZenFormatError(f"{label}: implausible bulk pad count {bulk_pad_count}")
    bulk_pad_bytes = bulk_reader.bytes(bulk_pad_count)
    bulk_map_offset = bulk_reader.pos
    bulk_size = bulk_reader.i64()
    if bulk_size < 0 or bulk_size % BULK_DATA_ENTRY_SIZE != 0:
        raise ZenFormatError(
            f"{label}: bulk map size {bulk_size} is not a non-negative multiple of "
            f"{BULK_DATA_ENTRY_SIZE}"
        )
    bulk_count = bulk_size // BULK_DATA_ENTRY_SIZE
    bulk_entries: List[Dict[str, Any]] = []
    for _ in range(bulk_count):
        so, dso, ss, flags, cooked_index, pad3 = bulk_reader.unpack(BULK_DATA_ENTRY_FORMAT)
        bulk_entries.append(
            {
                "serial_offset": so,
                "duplicate_serial_offset": dso,
                "serial_size": ss,
                "flags": flags,
                "cooked_index": cooked_index,
                "pad": pad3.hex(),
            }
        )
    bulk_map_end = bulk_reader.pos

    hashes_off = summary["imported_public_export_hashes_offset"]
    import_off = summary["import_map_offset"]
    export_off = summary["export_map_offset"]
    bundle_off = summary["export_bundle_entries_offset"]
    dep_headers_off = summary["dependency_bundle_headers_offset"]
    dep_entries_off = summary["dependency_bundle_entries_offset"]
    imp_names_off = summary["imported_package_names_offset"]
    header_size = summary["header_size"]

    if bulk_map_end != hashes_off:
        raise ZenFormatError(
            f"{label}: bulk map ends at {bulk_map_end} but "
            f"imported_public_export_hashes_offset={hashes_off}"
        )
    if not (
        bulk_map_end <= hashes_off <= import_off <= export_off
        <= cell_import_map_offset <= cell_export_map_offset <= bundle_off
    ):
        raise ZenFormatError(
            f"{label}: header offsets out of order: bulk_end={bulk_map_end}, "
            f"hashes={hashes_off}, imports={import_off}, exports={export_off}, "
            f"cell_import={cell_import_map_offset}, cell_export={cell_export_map_offset}, "
            f"bundles={bundle_off}"
        )
    if (import_off - hashes_off) % 8 != 0:
        raise ZenFormatError(f"{label}: imported-public-hashes region is not 8-byte aligned")
    if (export_off - import_off) % 8 != 0:
        raise ZenFormatError(f"{label}: import map region is not 8-byte aligned")
    if (cell_import_map_offset - export_off) % EXPORT_MAP_ENTRY_SIZE != 0:
        raise ZenFormatError(
            f"{label}: export map region ({cell_import_map_offset - export_off} B) is not a "
            f"multiple of {EXPORT_MAP_ENTRY_SIZE}"
        )
    if (cell_export_map_offset - cell_import_map_offset) % 8 != 0:
        raise ZenFormatError(f"{label}: cell import map region is not 8-byte aligned")
    if (bundle_off - cell_export_map_offset) % CELL_EXPORT_MAP_ENTRY_SIZE != 0:
        raise ZenFormatError(
            f"{label}: cell export map region ({bundle_off - cell_export_map_offset} B) is not "
            f"a multiple of {CELL_EXPORT_MAP_ENTRY_SIZE}"
        )
    if dep_headers_off <= 0 or dep_entries_off <= dep_headers_off:
        raise UnsupportedFeatureError(
            f"{label}: dependency_bundle_headers_offset={dep_headers_off}, "
            f"dependency_bundle_entries_offset={dep_entries_off}; expected post-5.2 "
            "dependency bundle offsets (present in all 875 stored packages)"
        )
    if dep_headers_off < bundle_off or (dep_headers_off - bundle_off) % 8 != 0:
        raise ZenFormatError(
            f"{label}: export bundle entries region [{bundle_off}, {dep_headers_off}) "
            "is not an 8-byte multiple"
        )
    if (dep_entries_off - dep_headers_off) % DEPENDENCY_HEADER_SIZE != 0:
        raise ZenFormatError(
            f"{label}: dependency header region not a multiple of 20 bytes"
        )
    if imp_names_off < dep_entries_off or (imp_names_off - dep_entries_off) % 4 != 0:
        raise ZenFormatError(
            f"{label}: imported_package_names_offset={imp_names_off} invalid after "
            f"dependency entries offset {dep_entries_off}"
        )
    if header_size < imp_names_off or header_size + 4 > len(data):
        raise ZenFormatError(
            f"{label}: header_size={header_size} invalid for chunk size {len(data)} "
            f"and imported_package_names_offset={imp_names_off}"
        )

    hash_count = (import_off - hashes_off) // 8
    imported_public_hashes = (
        list(struct.unpack_from(f"<{hash_count}Q", data, hashes_off)) if hash_count else []
    )
    import_count = (export_off - import_off) // 8
    import_map = list(struct.unpack_from(f"<{import_count}Q", data, import_off)) if import_count else []
    export_count = (cell_import_map_offset - export_off) // EXPORT_MAP_ENTRY_SIZE

    export_map: List[Dict[str, Any]] = []
    for index in range(export_count):
        off = export_off + index * EXPORT_MAP_ENTRY_SIZE
        (
            serial_offset,
            serial_size,
            name_idx_type,
            name_number,
            outer_index,
            class_index,
            super_index,
            template_index,
            public_export_hash,
            object_flags,
            filter_flags,
            padding,
        ) = struct.unpack_from(EXPORT_MAP_ENTRY_FORMAT, data, off)
        object_name, object_name_kind = decode_mapped_name(
            name_idx_type, name_number, names, f"{label} export[{index}] name"
        )
        if filter_flags not in FILTER_FLAG_NAMES:
            raise ZenFormatError(
                f"{label}: export[{index}] has invalid filter_flags={filter_flags}"
            )
        export_map.append(
            {
                "index": index,
                "cooked_serial_offset": serial_offset,
                "cooked_serial_size": serial_size,
                "object_name": object_name,
                "object_name_kind": object_name_kind,
                "object_name_mapped": {
                    "index_type": hx(name_idx_type, 8),
                    "number": name_number,
                },
                "outer_index": outer_index,
                "class_index": class_index,
                "super_index": super_index,
                "template_index": template_index,
                "public_export_hash": public_export_hash,
                "object_flags": object_flags,
                "object_flag_names": decode_object_flags(object_flags),
                "filter_flags": filter_flags,
                "filter_flag_name": FILTER_FLAG_NAMES[filter_flags],
                "padding_hex": padding.hex(),
                "entry_offset": off,
            }
        )

    cell_import_count = (cell_export_map_offset - cell_import_map_offset) // 8
    cell_import_map = (
        list(struct.unpack_from(f"<{cell_import_count}Q", data, cell_import_map_offset))
        if cell_import_count
        else []
    )
    cell_export_map: List[Dict[str, Any]] = []
    for off in range(cell_export_map_offset, bundle_off, CELL_EXPORT_MAP_ENTRY_SIZE):
        serial_offset, layout_size, serial_size, cpp_idx_type, cpp_number, pub_hash = (
            struct.unpack_from(CELL_EXPORT_MAP_ENTRY_FORMAT, data, off)
        )
        cpp_name, cpp_kind = decode_mapped_name(
            cpp_idx_type, cpp_number, names, f"{label} cell export map entry at {off}"
        )
        cell_export_map.append(
            {
                "cooked_serial_offset": serial_offset,
                "cooked_serial_layout_size": layout_size,
                "cooked_serial_size": serial_size,
                "cpp_class_info": cpp_name,
                "cpp_class_info_kind": cpp_kind,
                "public_export_hash": pub_hash,
                "entry_offset": off,
            }
        )

    export_bundle_entries: List[Dict[str, Any]] = []
    bundle_region_size = dep_headers_off - bundle_off
    for off in range(bundle_off, dep_headers_off, 8):
        local_export_index, command_type = struct.unpack_from("<II", data, off)
        if local_export_index >= export_count:
            raise ZenFormatError(
                f"{label}: export bundle entry at {off} references export "
                f"{local_export_index} but package has {export_count} export(s)"
            )
        if command_type not in COMMAND_TYPE_NAMES:
            raise ZenFormatError(
                f"{label}: export bundle entry at {off} has unknown command_type "
                f"{command_type}"
            )
        export_bundle_entries.append(
            {
                "local_export_index": local_export_index,
                "command_type": command_type,
                "command": COMMAND_TYPE_NAMES[command_type],
                "entry_offset": off,
            }
        )
    actual_bundle_pairs = sorted(
        (e["local_export_index"], e["command_type"]) for e in export_bundle_entries
    )
    expected_bundle_pairs = sorted(
        (i, c) for i in range(export_count) for c in (0, 1)
    )
    if actual_bundle_pairs != expected_bundle_pairs:
        raise ZenFormatError(
            f"{label}: export bundle entries must contain one Create and one Serialize "
            f"per export; got {len(export_bundle_entries)} entries for {export_count} export(s)"
        )

    dependency_headers: List[Dict[str, Any]] = []
    dep_header_count = (dep_entries_off - dep_headers_off) // DEPENDENCY_HEADER_SIZE
    if dep_header_count != export_count:
        raise ZenFormatError(
            f"{label}: {dep_header_count} dependency bundle header(s) for "
            f"{export_count} export(s)"
        )
    for index in range(dep_header_count):
        off = dep_headers_off + index * DEPENDENCY_HEADER_SIZE
        first, cbc, sbc, cbs, sbs = struct.unpack_from(DEPENDENCY_HEADER_FORMAT, data, off)
        dependency_headers.append(
            {
                "index": index,
                "first_entry_index": first,
                "create_before_create": cbc,
                "serialize_before_create": sbc,
                "create_before_serialize": cbs,
                "serialize_before_serialize": sbs,
                "entry_count": cbc + sbc + cbs + sbs,
                "empty_marker": first == -1,
                "entry_offset": off,
            }
        )
    dep_entry_count = (imp_names_off - dep_entries_off) // 4
    dependency_entries = (
        list(struct.unpack_from(f"<{dep_entry_count}i", data, dep_entries_off))
        if dep_entry_count
        else []
    )
    cursor = 0
    empty_dependency_headers = 0
    for header in dependency_headers:
        count = header["entry_count"]
        if header["first_entry_index"] == -1:
            if count != 0:
                raise ZenFormatError(
                    f"{label}: dependency header {header['index']} has first_entry_index=-1 "
                    f"but {count} entries"
                )
            empty_dependency_headers += 1
            continue
        if header["first_entry_index"] != cursor:
            raise ZenFormatError(
                f"{label}: dependency header {header['index']} starts at "
                f"{header['first_entry_index']}, expected {cursor}"
            )
        cursor += count
        if cursor > len(dependency_entries):
            raise ZenFormatError(
                f"{label}: dependency header chain consumes {cursor} entries, "
                f"only {len(dependency_entries)} present"
            )
    if cursor != len(dependency_entries):
        raise ZenFormatError(
            f"{label}: dependency header chain consumes {cursor} of "
            f"{len(dependency_entries)} dependency entries"
        )

    dep_entries_end = dep_entries_off + dep_entry_count * 4
    if imp_names_off == 0:
        imported_package_names: List[str] = []
        imported_package_name_numbers: List[int] = []
        imported_names_meta: Dict[str, Any] = {
            "offset": 0,
            "count": 0,
            "num_bytes": 0,
            "hash_version": None,
            "lengths": [],
        }
        imported_names_end = dep_entries_end
    else:
        imported_names_raw, imported_names_meta, imported_names_end = read_name_batch(
            data, imp_names_off, label=f"{label} imported package names"
        )
        if imported_names_end + 4 * len(imported_names_raw) > len(data):
            raise ZenFormatError(f"{label}: imported package name numbers run past chunk end")
        imported_package_name_numbers = (
            list(
                struct.unpack_from(
                    f"<{len(imported_names_raw)}i", data, imported_names_end
                )
            )
            if imported_names_raw
            else []
        )
        imported_names_end += 4 * len(imported_names_raw)
        imported_package_names = [
            f"{name}_{number - 1}" if number else name
            for name, number in zip(imported_names_raw, imported_package_name_numbers)
        ]
    if imported_names_end != header_size:
        raise ZenFormatError(
            f"{label}: imported names/dependency entries end at {imported_names_end}, "
            f"header_size={header_size}"
        )

    # Object index validation (after imported names are known).
    import_type_counts: collections.Counter = collections.Counter()
    for index, value in enumerate(import_map):
        decoded = _validate_zen_object_index(
            value,
            f"{label} import_map[{index}]",
            export_count=export_count,
            imported_package_count=len(imported_package_names),
            imported_hash_count=len(imported_public_hashes),
        )
        import_type_counts[decoded["type"]] += 1

    for export in export_map:
        for field_name in ("outer_index", "class_index", "super_index", "template_index"):
            _validate_zen_object_index(
                export[field_name],
                f"{label} export[{export['index']}].{field_name}",
                export_count=export_count,
                imported_package_count=len(imported_package_names),
                imported_hash_count=len(imported_public_hashes),
            )

    dependency_import_refs = 0
    dependency_export_refs = 0
    dependency_null_refs = 0
    for index, value in enumerate(dependency_entries):
        if value < 0:
            import_index = -value - 1
            if import_index >= len(import_map):
                raise ZenFormatError(
                    f"{label}: dependency entry[{index}]={value} resolves to import "
                    f"{import_index}, only {len(import_map)} import(s)"
                )
            dependency_import_refs += 1
        elif value > 0:
            export_index = value - 1
            if export_index >= export_count:
                raise ZenFormatError(
                    f"{label}: dependency entry[{index}]={value} resolves to export "
                    f"{export_index}, only {export_count} export(s)"
                )
            dependency_export_refs += 1
        else:
            dependency_null_refs += 1

    if data[-4:] != PACKAGE_FILE_TAG:
        raise ZenFormatError(
            f"{label}: trailing 4 bytes {data[-4:].hex()} != PACKAGE_FILE_TAG "
            f"{PACKAGE_FILE_TAG.hex()}"
        )
    payload_offset = header_size
    payload_size = len(data) - header_size - 4
    ranges = [
        (e["cooked_serial_offset"], e["cooked_serial_size"]) for e in export_map
    ]
    serial_ascending = ranges == sorted(ranges)
    sorted_ranges = sorted(ranges)
    cursor = 0
    for start, size in sorted_ranges:
        if start != cursor:
            kind = "gap" if start > cursor else "overlap"
            raise ZenFormatError(
                f"{label}: export payload ranges have {kind}: expected start {cursor}, "
                f"got {start} (size {size})"
            )
        cursor = start + size
    if cursor != payload_size:
        raise ZenFormatError(
            f"{label}: export payload ranges cover {cursor} bytes, payload is "
            f"{payload_size} bytes (header_size={header_size}, chunk={len(data)})"
        )

    bundle_command_counts = collections.Counter(e["command"] for e in export_bundle_entries)
    bulk_flag_counts = collections.Counter(str(e["flags"]) for e in bulk_entries)
    name_hash_ok = name_meta.get("hash_version_int") == NAME_HASH_VERSION
    return {
        "chunk_index": chunk_index,
        "chunk_size": len(data),
        "chunk_sha256": sha256_bytes(data),
        "summary": summary,
        "header_size": header_size,
        "package_flags": summary["package_flags"],
        "package_flag_names": decode_package_flags(summary["package_flags"]),
        "cooked_header_size": summary["cooked_header_size"],
        "package_name": package_name,
        "package_name_kind": package_name_kind,
        "package_name_kind_name": MAP_NAME_KINDS.get(package_name_kind, f"Unknown_{package_name_kind}"),
        "name_map_offset": names_start,
        "names_end": names_end,
        "name_count": len(names),
        "names": names,
        "name_batch": name_meta,
        "name_hash_version_matches": name_hash_ok,
        "bulk_pad_offset": bulk_pad_offset,
        "bulk_pad_count": bulk_pad_count,
        "bulk_pad_bytes_hex": bulk_pad_bytes.hex(),
        "bulk_map_offset": bulk_map_offset,
        "bulk_map_size": bulk_size,
        "bulk_entries": bulk_entries,
        "bulk_map_end": bulk_map_end,
        "bulk_flag_counts": dict(sorted(bulk_flag_counts.items())),
        "imported_public_export_hashes_offset": hashes_off,
        "imported_public_export_hashes": imported_public_hashes,
        "import_map_offset": import_off,
        "import_map": import_map,
        "import_map_type_counts": dict(sorted(import_type_counts.items())),
        "export_map_offset": export_off,
        "export_map": export_map,
        "export_ref_type_counts": {
            field: dict(
                sorted(
                    collections.Counter(
                        decode_object_index(e[field])["type"] for e in export_map
                    ).items()
                )
            )
            for field in ("outer_index", "class_index", "super_index", "template_index")
        },
        "cell_import_map_offset": cell_import_map_offset,
        "cell_export_map_offset": cell_export_map_offset,
        "cell_import_map": cell_import_map,
        "cell_export_map": cell_export_map,
        "export_bundle_entries_offset": bundle_off,
        "export_bundle_entries": export_bundle_entries,
        "export_bundle_region_size": bundle_region_size,
        "export_bundle_command_counts": dict(sorted(bundle_command_counts.items())),
        "dependency_bundle_headers_offset": dep_headers_off,
        "dependency_bundle_headers": dependency_headers,
        "dependency_empty_headers": empty_dependency_headers,
        "dependency_bundle_entries_offset": dep_entries_off,
        "dependency_bundle_entries": dependency_entries,
        "dependency_entry_counts": {
            "import": dependency_import_refs,
            "export": dependency_export_refs,
            "null": dependency_null_refs,
        },
        "imported_package_names_offset": imp_names_off,
        "imported_package_names_batch": imported_names_meta,
        "imported_package_names": imported_package_names,
        "imported_package_name_numbers": imported_package_name_numbers,
        "imported_package_names_end": imported_names_end,
        "payload_offset": payload_offset,
        "payload_size": payload_size,
        "export_payload_ranges_tile_payload": True,
        "export_serial_order_ascending": serial_ascending,
        "trailing_tag_hex": data[-4:].hex(),
        "trailing_tag_ok": True,
    }


# ---------------------------------------------------------------------------
# Overview / cross-check helpers and human formatting
# ---------------------------------------------------------------------------

def bytes_hex_list(values: Iterable[int], width: int = 16) -> List[str]:
    return [hx(v, width) for v in values]


def numeric_stats(values: Sequence[int]) -> Optional[Dict[str, Any]]:
    if not values:
        return None
    ordered = sorted(values)
    count = len(ordered)
    if count % 2:
        median: Any = ordered[count // 2]
    else:
        median = (ordered[count // 2 - 1] + ordered[count // 2]) / 2
    return {
        "min": ordered[0],
        "max": ordered[-1],
        "median": median,
        "mean": round(sum(ordered) / count, 3),
        "count": count,
    }


def find_chunk_indices_by_type(toc: Toc, type_id: int) -> List[int]:
    return [i for i, t in enumerate(toc.chunk_types) if t == type_id]


def container_header_cross_check(parsed: Dict[str, Any], toc: Toc) -> Dict[str, Any]:
    toc_export_ids = [
        toc.chunk_ids[i] for i, t in enumerate(toc.chunk_types) if t == CHUNK_TYPE_EXPORT_BUNDLE
    ]
    header_ids = parsed["package_ids"]
    header_set = set(header_ids)
    toc_set = set(toc_export_ids)
    header_only = sorted(header_set - toc_set)
    toc_only = sorted(toc_set - header_set)
    return {
        "toc_export_bundle_chunks": len(toc_export_ids),
        "header_package_count": len(header_ids),
        "header_only_ids": len(header_only),
        "toc_only_ids": len(toc_only),
        "header_only_sample": bytes_hex_list(header_only[:10]),
        "toc_only_sample": bytes_hex_list(toc_only[:10]),
        "package_id_sets_match": not header_only and not toc_only,
        "header_ids_equal_sorted_toc_export_ids": header_ids == sorted(toc_export_ids),
        "container_id_matches_toc": parsed["container_id"] == toc.container_id,
    }


def container_header_overview(parsed: Dict[str, Any], limit: int = 5) -> Dict[str, Any]:
    keep = [
        "chunk_size",
        "sha256",
        "magic",
        "version",
        "container_id",
        "package_count",
        "duplicate_package_ids",
        "package_ids_strictly_ascending",
        "store_buffer_size",
        "store_buffer_offset",
        "store_entry_size",
        "shader_array_stride",
        "shader_array_stride_fallback",
        "store_array_spans_tile_buffer",
        "store_array_spans_count",
        "entries_region_bytes",
        "arrays_region_bytes",
        "imported_refs_total",
        "imported_entries",
        "imported_unique_package_ids",
        "imported_refs_known_packages",
        "imported_refs_unknown_packages",
        "shader_refs_total",
        "shader_entries",
        "tail_offset",
        "optional_segment_package_ids",
        "optional_segment_store_entries_bytes",
        "redirect_name_map_offset",
        "redirect_name_map",
        "localized_packages",
        "package_redirects",
        "serial_info_field_offset",
        "serial_info_offset",
        "serial_info_size",
        "soft_references_bytes_hex",
        "soft_references_present",
        "tail_exact_end",
    ]
    out = {k: parsed[k] for k in keep if k in parsed}
    out["entries_sample"] = parsed["entries"][: max(0, limit)]
    return out


def directory_index_cross_check(di: DirectoryIndex, toc: Toc) -> Dict[str, Any]:
    if not di.files:
        return {
            "empty": True,
            "files": 0,
            "invalid_user_data_chunk_indices": 0,
            "unindexed_toc_chunks": toc.entry_count,
        }
    invalid = sorted(k for k in di.files_by_chunk if not 0 <= k < toc.entry_count)
    unindexed = [i for i in range(toc.entry_count) if i not in di.files_by_chunk]
    unindexed_by_type = collections.Counter(toc.chunk_type_names[i] for i in unindexed)
    indexed_types = collections.Counter(
        toc.chunk_type_names[k] for k in di.files_by_chunk if 0 <= k < toc.entry_count
    )
    return {
        "empty": False,
        "files": len(di.files),
        "unique_user_data_keys": len(di.files_by_chunk),
        "invalid_user_data_chunk_indices": len(invalid),
        "max_user_data": max(di.files_by_chunk),
        "unindexed_toc_chunks": len(unindexed),
        "unindexed_by_type": dict(sorted(unindexed_by_type.items())),
        "indexed_chunks_by_type": dict(sorted(indexed_types.items())),
    }


def container_overview_json(container: Container) -> Dict[str, Any]:
    toc = container.toc
    type_rows = []
    type_ids = sorted(set(toc.chunk_types))
    for type_id in type_ids:
        indices = [i for i, t in enumerate(toc.chunk_types) if t == type_id]
        stored = sum(1 for i in indices if container.is_stored_raw(i))
        compressed = len(indices) - stored
        type_rows.append(
            {
                "type_id": type_id,
                "type_name": CHUNK_TYPES.get(type_id, f"Unknown_{type_id}"),
                "count": len(indices),
                "stored_raw": stored,
                "compressed": compressed,
                "logical_bytes": sum(toc.offsets[i][1] for i in indices),
            }
        )
    meta_flags = collections.Counter(flags for _, flags, _ in toc.metas)
    meta_compressed_mismatch = 0
    for i in range(toc.entry_count):
        has_compressed = any(m != 0 for m in container.chunk_method_ids(i))
        meta_compressed = bool(toc.metas[i][1] & 1)
        if has_compressed != meta_compressed:
            meta_compressed_mismatch += 1
    sections = {
        name: {"offset": off, "size": size}
        for name, (off, size) in toc.sections.items()
    }
    overview: Dict[str, Any] = {
        "container": {
            "utoc_file": toc.path.name,
            "utoc_size": toc.size,
            "utoc_sha256": toc.sha256,
            "ucas_file": container.ucas_path.name,
            "ucas_size": container.ucas_size,
            "ucas_sha256": container.ucas_stats()["sha256"],
        },
        "toc": {
            "version": toc.version,
            "header_size": toc.header_size,
            "container_id": hx(toc.container_id),
            "encryption_key_guid": toc.encryption_key_guid,
            "container_flags": toc.container_flags,
            "container_flag_names": toc_container_flags(toc),
            "encryption_method": toc.encryption_method,
            "entry_count": toc.entry_count,
            "block_count": toc.block_count,
            "block_entry_size": toc.block_entry_size,
            "method_count": toc.method_count,
            "method_len": toc.method_len,
            "compression_methods": toc.methods[1:],
            "compression_block_size": toc.comp_block_size,
            "dir_index_size": toc.dir_index_size,
            "partition_count": toc.partition_count,
            "seeds_count": toc.seeds_count,
            "partition_size": hx(toc.partition_size),
            "nohash_count": toc.nohash_count,
            "res7": toc.res7,
            "reserved8": [hx(v) for v in toc.reserved8],
            "sections": sections,
            "sections_end": toc.size,
            "sections_consume_exact_file": True,
            "chunk_indices_nonzero": sum(1 for v in toc.chunk_indices if v != 0),
            "chunk_reserved_nonzero": sum(1 for v in toc.chunk_reserved_bytes if v != 0),
            "chunk_type_counts": {row["type_name"]: row["count"] for row in type_rows},
            "chunk_types": type_rows,
            "meta_flag_counts": {str(k): v for k, v in sorted(meta_flags.items())},
            "meta_padding_nonzero": sum(1 for _, _, pad in toc.metas if pad != "000000"),
            "meta_compressed_flag_mismatches": meta_compressed_mismatch,
        },
        "block_layout": container.layout,
        "ucas_layout": container.ucas_stats(),
    }
    return overview


def parse_dirindex_for_container(container: Container) -> DirectoryIndex:
    return parse_directory_index(container.toc.dirindex)


def read_container_header_for_container(container: Container) -> Tuple[int, Dict[str, Any]]:
    indices = find_chunk_indices_by_type(container.toc, CHUNK_TYPE_CONTAINER_HEADER)
    if not indices:
        raise ZenFormatError(f"{container.toc.path.name}: no ContainerHeader chunk (type 6) in TOC")
    chunk_index = indices[0]
    raw = container.read_chunk(chunk_index)
    parsed = parse_container_header(raw)
    parsed["chunk_index"] = chunk_index
    parsed["chunk_logical_offset"] = container.toc.offsets[chunk_index][0]
    parsed["chunk_logical_length"] = container.toc.offsets[chunk_index][1]
    parsed["chunk_block_ids"] = container.chunk_block_ids(chunk_index)
    return chunk_index, parsed


def resolve_package_selector(
    container: Container, di: DirectoryIndex, selector: str
) -> int:
    selector = selector.strip()
    if not selector:
        raise ZenFormatError("empty --package selector")
    if selector.isdigit():
        index = int(selector)
        if not 0 <= index < container.toc.entry_count:
            raise ZenFormatError(
                f"chunk index {index} out of range 0..{container.toc.entry_count - 1}"
            )
        return index
    needle = selector.lower()
    matches = []
    for index in range(container.toc.entry_count):
        candidates = [
            f"{container.toc.chunk_ids[index]:016x}",
            container.toc.chunk_id_raw[index].hex(),
        ]
        for entry in di.files_by_chunk.get(index, []):
            candidates.extend([entry.raw_path, entry.mapped_path])
            if entry.package_path:
                candidates.append(entry.package_path)
        if any(needle in candidate.lower() for candidate in candidates):
            matches.append(index)
    if not matches:
        raise ZenFormatError(
            f"no TOC chunk/path matches selector {selector!r}; use a TOC index or a path substring"
        )
    if len(matches) > 1:
        lines = []
        for index in matches[:12]:
            entry_files = di.files_by_chunk.get(index, [])
            path = entry_files[0].mapped_path if entry_files else "-"
            lines.append(
                f"  chunk {index} ({container.toc.chunk_type_names[index]}): {path}"
            )
        more = "" if len(matches) <= 12 else f"\n  ... and {len(matches) - 12} more"
        raise ZenFormatError(
            f"selector {selector!r} matched {len(matches)} chunks; narrow it:\n"
            + "\n".join(lines)
            + more
        )
    return matches[0]


def _hexdump(data: bytes, base: int, count: int, ascii_width: int = 16) -> List[str]:
    lines = []
    end = min(len(data), base + count)
    offset = base
    while offset < end:
        chunk = data[offset:min(end, offset + ascii_width)]
        hexpart = " ".join(f"{b:02x}" for b in chunk)
        text = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"  {offset:08x}  {hexpart:<{ascii_width * 3 - 1}}  {text}")
        offset += ascii_width
    return lines


def format_package_dump(
    info: Dict[str, Any],
    *,
    raw: Optional[bytes] = None,
    dir_file: Optional[IndexedFile] = None,
    show_hex: bool = False,
) -> str:
    lines: List[str] = []
    add = lines.append
    add(f"=== Zen package chunk {info['chunk_index']} ===")
    if dir_file is not None:
        add(f"mapped_path: {dir_file.mapped_path}")
        if dir_file.package_path:
            add(f"package_path: {dir_file.package_path}")
        add(f"raw_dirindex_path: {dir_file.raw_path}")
    add(
        f"chunk_size={info['chunk_size']} sha256={info['chunk_sha256']} "
        f"header_size={info['header_size']} payload_size={info['payload_size']} "
        f"cooked_header_size={info['cooked_header_size']}"
    )
    add(
        f"package_name: {info['package_name']} (mapped kind {info['package_name_kind']} "
        f"{info['package_name_kind_name']})"
    )
    add(
        f"package_flags: 0x{info['package_flags']:08x} "
        f"[{', '.join(info['package_flag_names'])}]"
    )
    add("summary (13 x u32 little-endian, +0x0000):")
    for index, field_name in enumerate(ZEN_SUMMARY_FIELDS):
        value = info["summary"][field_name]
        add(f"  +0x{index * 4:02x} {field_name:39s} = 0x{value:08x} ({value})")
    add(
        f"  +0x34 cell_import_map_offset (header v5)        = 0x{info['cell_import_map_offset']:08x}"
    )
    add(
        f"  +0x38 cell_export_map_offset (header v5)        = 0x{info['cell_export_map_offset']:08x}"
    )
    add(
        f"name map: offset=0x{info['name_map_offset']:x} end=0x{info['names_end']:x} "
        f"names={info['name_count']} num_bytes={info['name_batch'].get('num_bytes')} "
        f"hash_version={info['name_batch'].get('hash_version')} "
        f"(expected {hx(NAME_HASH_VERSION)}: {info['name_hash_version_matches']})"
    )
    for index, name in enumerate(info["names"]):
        add(f"  name[{index:2d}] = {name!r}")
    add(
        f"bulk map: pad_offset=0x{info['bulk_pad_offset']:x} pad_count={info['bulk_pad_count']} "
        f"pad_bytes={info['bulk_pad_bytes_hex'] or '-'} map_offset=0x{info['bulk_map_offset']:x} "
        f"map_size={info['bulk_map_size']} entries={len(info['bulk_entries'])}"
    )
    for index, entry in enumerate(info["bulk_entries"]):
        add(
            f"  bulk[{index}] serial_offset={entry['serial_offset']} "
            f"duplicate_serial_offset={entry['duplicate_serial_offset']} "
            f"serial_size={entry['serial_size']} flags=0x{entry['flags']:x} "
            f"cooked_index={entry['cooked_index']} pad={entry['pad']}"
        )
    hashes = info["imported_public_export_hashes"]
    add(
        f"imported public export hashes: offset=0x{info['imported_public_export_hashes_offset']:x} "
        f"count={len(hashes)}"
    )
    for index, value in enumerate(hashes):
        add(f"  imported_public_hash[{index}] = 0x{value:016x}")
    imports = info["import_map"]
    add(
        f"import map: offset=0x{info['import_map_offset']:x} count={len(imports)} "
        f"types={info['import_map_type_counts']}"
    )
    for index, value in enumerate(imports):
        add(f"  import[{index}] = {format_object_index_long(value)}")
    add(f"export map: offset=0x{info['export_map_offset']:x} count={len(info['export_map'])}")
    for export in info["export_map"]:
        add(
            f"  export[{export['index']}] @0x{export['entry_offset']:x}: "
            f"name={export['object_name']!r} "
            f"payload=[0x{export['cooked_serial_offset']:x}, +{export['cooked_serial_size']}) "
            f"class={format_object_index_short(export['class_index'])} "
            f"outer={format_object_index_short(export['outer_index'])} "
            f"super={format_object_index_short(export['super_index'])} "
            f"template={format_object_index_short(export['template_index'])}"
        )
        add(
            f"      public_export_hash=0x{export['public_export_hash']:016x} "
            f"object_flags=0x{export['object_flags']:x} "
            f"[{', '.join(export['object_flag_names'])}] "
            f"filter_flags={export['filter_flags']} ({export['filter_flag_name']}) "
            f"pad={export['padding_hex']}"
        )
    add(
        f"cell import map: offset=0x{info['cell_import_map_offset']:x} "
        f"count={len(info['cell_import_map'])}; cell export map: "
        f"offset=0x{info['cell_export_map_offset']:x} count={len(info['cell_export_map'])}"
    )
    for entry in info["cell_export_map"]:
        add(
            f"  cell_export @0x{entry['entry_offset']:x}: serial_offset="
            f"{entry['cooked_serial_offset']} layout_size={entry['cooked_serial_layout_size']} "
            f"serial_size={entry['cooked_serial_size']} cpp_class_info="
            f"{entry['cpp_class_info']!r} public_export_hash=0x{entry['public_export_hash']:016x}"
        )
    add(
        f"export bundle entries: offset=0x{info['export_bundle_entries_offset']:x} "
        f"count={len(info['export_bundle_entries'])} "
        f"commands={info['export_bundle_command_counts']}"
    )
    pairs = [
        f"({e['local_export_index']},{e['command']})" for e in info["export_bundle_entries"]
    ]
    add("  " + " ".join(pairs))
    add(
        f"dependency bundle headers: offset=0x{info['dependency_bundle_headers_offset']:x} "
        f"count={len(info['dependency_bundle_headers'])} "
        f"empty_markers={info['dependency_empty_headers']}"
    )
    for header in info["dependency_bundle_headers"]:
        add(
            f"  dep_header[{header['index']}] @0x{header['entry_offset']:x}: "
            f"first_entry_index={header['first_entry_index']} "
            f"counts(CbC={header['create_before_create']}, SbC={header['serialize_before_create']}, "
            f"CbS={header['create_before_serialize']}, SbS={header['serialize_before_serialize']}) "
            f"total={header['entry_count']}"
            + (" [empty marker -1]" if header["empty_marker"] else "")
        )
    dep_entries = info["dependency_bundle_entries"]
    decoded_deps = []
    for value in dep_entries:
        if value < 0:
            decoded_deps.append(f"Import[{-value - 1}]")
        elif value > 0:
            decoded_deps.append(f"Export[{value - 1}]")
        else:
            decoded_deps.append("Null")
    add(
        f"dependency bundle entries: offset=0x{info['dependency_bundle_entries_offset']:x} "
        f"count={len(dep_entries)} raw={dep_entries} decoded={decoded_deps}"
    )
    add(
        f"imported package names: offset=0x{info['imported_package_names_offset']:x} "
        f"end=0x{info['imported_package_names_end']:x} count={len(info['imported_package_names'])}"
    )
    for index, (name, number) in enumerate(
        zip(info["imported_package_names"], info["imported_package_name_numbers"])
    ):
        add(f"  imported_name[{index}] = {name!r} (number={number})")
    add(
        f"payload: offset=0x{info['payload_offset']:x} size={info['payload_size']} "
        f"trailing_tag={info['trailing_tag_hex']} ranges_tile_payload="
        f"{info['export_payload_ranges_tile_payload']} serial_order_ascending="
        f"{info['export_serial_order_ascending']}"
    )
    if show_hex and raw is not None:
        add("hex (first 96 bytes):")
        lines.extend(_hexdump(raw, 0, 96))
        add("hex (last 8 bytes):")
        lines.extend(_hexdump(raw, max(0, len(raw) - 8), 8))
    return "\n".join(lines)


def format_container_header_dump(
    parsed: Dict[str, Any], cross_check: Dict[str, Any], limit: int = 5
) -> str:
    lines: List[str] = []
    add = lines.append
    add(f"=== ContainerHeader v5 (TOC chunk {parsed['chunk_index']}) ===")
    add(
        f"chunk logical offset={parsed['chunk_logical_offset']} length={parsed['chunk_logical_length']} "
        f"size={parsed['chunk_size']} sha256={parsed['sha256']} blocks={parsed['chunk_block_ids']}"
    )
    add(
        f"magic={parsed['magic']} version={parsed['version']} "
        f"container_id={hx(parsed['container_id'])} package_count={parsed['package_count']}"
    )
    add(
        f"package_ids: offset=0x{parsed['package_ids_offset']:x} count={parsed['package_count']} "
        f"strictly_ascending={parsed['package_ids_strictly_ascending']} "
        f"duplicates={parsed['duplicate_package_ids']}"
    )
    add(
        f"store buffer: size_field_offset=0x{parsed['store_buffer_size_field_offset']:x} "
        f"offset=0x{parsed['store_buffer_offset']:x} size={parsed['store_buffer_size']} "
        f"end=0x{parsed['store_buffer_end']:x}"
    )
    add(
        f"  entries={parsed['entries_region_bytes']} B ({parsed['package_count']} x 16) + "
        f"arrays={parsed['arrays_region_bytes']} B = {parsed['store_buffer_size']} B; "
        f"array spans={parsed['store_array_spans_count']} tile exactly="
        f"{parsed['store_array_spans_tile_buffer']}"
    )
    add(
        f"  shader array stride={parsed['shader_array_stride']} B "
        f"(fallback={parsed['shader_array_stride_fallback']}; 20-byte stride rejection: "
        f"{parsed['shader_stride_errors'].get(20, 'n/a')})"
    )
    add(
        f"imported refs total={parsed['imported_refs_total']} entries={parsed['imported_entries']} "
        f"unique ids={parsed['imported_unique_package_ids']} "
        f"known package ids={parsed['imported_refs_known_packages']} "
        f"unknown={parsed['imported_refs_unknown_packages']}; "
        f"shader refs total={parsed['shader_refs_total']} entries={parsed['shader_entries']}"
    )
    by_index = {e["index"]: e for e in parsed["entries"]}
    show_indices: List[int] = []
    for index in list(range(min(limit, parsed["package_count"]))):
        show_indices.append(index)
    for index, entry in by_index.items():
        if entry["shader_count"] and index not in show_indices and len(show_indices) < limit + 2:
            show_indices.append(index)
    for index in show_indices:
        entry = by_index[index]
        add(
            f"  entry[{index}] package_id={hx(entry['package_id'])} "
            f"imported={entry['imported_count']}@0x{entry['imported_offset']:x} "
            f"(addr=0x{entry['imported_array_address'] or 0:x}) "
            f"shader={entry['shader_count']}@0x{entry['shader_offset']:x} "
            f"(addr=0x{entry['shader_array_address'] or 0:x})"
        )
        if entry["imported_package_ids"]:
            add("      imported_package_ids=" + ", ".join(hx(v) for v in entry["imported_package_ids"][:8]))
        if entry["shader_hashes"]:
            add("      shader_hashes=" + ", ".join(entry["shader_hashes"][:8]))
    add(
        f"tail @0x{parsed['tail_offset']:x}: "
        f"optional_segment_package_ids={len(parsed['optional_segment_package_ids'])} "
        f"optional_segment_store_entries={parsed['optional_segment_store_entries_bytes']} B"
    )
    add(
        f"  redirect_name_map_off=0x{parsed['redirect_name_map_offset']:x} "
        f"names={len(parsed['redirect_name_map'])} "
        f"hash_version={parsed['redirect_name_map_meta'].get('hash_version')} "
        f"localized_packages={len(parsed['localized_packages'])} "
        f"package_redirects={len(parsed['package_redirects'])}"
    )
    add(
        f"  serial_info @0x{parsed['serial_info_field_offset']:x}: "
        f"offset={parsed['serial_info_offset']} size={parsed['serial_info_size']} "
        f"soft_reference_bytes={parsed['soft_references_bytes_hex'] or '-'} "
        f"present={parsed['soft_references_present']} tail_exact_end={parsed['tail_exact_end']}"
    )
    add(
        "cross-check TOC: "
        f"export chunks={cross_check['toc_export_bundle_chunks']} "
        f"header_only={cross_check['header_only_ids']} toc_only={cross_check['toc_only_ids']} "
        f"sets_match={cross_check['package_id_sets_match']} "
        f"equal_sorted={cross_check['header_ids_equal_sorted_toc_export_ids']} "
        f"toc_container_id_match={cross_check['container_id_matches_toc']}"
    )
    return "\n".join(lines)


def verify_container(container: Container) -> Dict[str, Any]:
    """Parse every stored ExportBundleData package and aggregate strict checks."""
    toc = container.toc
    overview = container_overview_json(container)
    di = parse_dirindex_for_container(container)
    di_cross = directory_index_cross_check(di, toc)

    parsed_header: Optional[Dict[str, Any]] = None
    header_cross: Optional[Dict[str, Any]] = None
    header_error: Optional[str] = None
    header_chunk_indices = find_chunk_indices_by_type(toc, CHUNK_TYPE_CONTAINER_HEADER)
    if header_chunk_indices:
        try:
            _, parsed_header = read_container_header_for_container(container)
            header_cross = container_header_cross_check(parsed_header, toc)
        except Exception as exc:  # recorded as a failed check
            header_error = f"{type(exc).__name__}: {exc}"

    total_type_counts = collections.Counter(toc.chunk_type_names)
    stored_type_counts: collections.Counter = collections.Counter()
    compressed_type_counts: collections.Counter = collections.Counter()
    export_total = total_type_counts.get("ExportBundleData", 0)

    zen_ok = 0
    zen_errors: List[Dict[str, Any]] = []
    zen_skipped_compressed = 0
    name_mismatches: List[Dict[str, Any]] = []
    name_unindexed: List[int] = []
    name_matches = 0

    names_counts: List[int] = []
    exports_counts: List[int] = []
    chunk_sizes: List[int] = []
    payload_sizes: List[int] = []
    cooked_header_sizes: List[int] = []
    package_flags: collections.Counter = collections.Counter()
    name_kinds: collections.Counter = collections.Counter()
    name_hash_mismatches: List[Dict[str, Any]] = []
    bulk_pad_counts: collections.Counter = collections.Counter()
    bulk_pad_nonzero_packages = 0
    bulk_cooked_index_nonzero = 0
    bulk_entry_pad_nonzero = 0
    packages_with_bulk = 0
    bulk_flag_counts: collections.Counter = collections.Counter()
    import_types: collections.Counter = collections.Counter()
    export_ref_types: Dict[str, collections.Counter] = {
        field: collections.Counter()
        for field in ("outer_index", "class_index", "super_index", "template_index")
    }
    object_flag_counts: collections.Counter = collections.Counter()
    filter_flag_counts: collections.Counter = collections.Counter()
    export_padding_nonzero = 0
    bundle_command_counts: collections.Counter = collections.Counter()
    bundle_patterns: collections.Counter = collections.Counter()
    dependency_empty_chunks: List[Dict[str, Any]] = []
    dependency_empty_total = 0
    dependency_entry_kinds: collections.Counter = collections.Counter()
    imported_name_nonzero_numbers = 0
    cell_nonzero_packages = 0
    export_serial_ascending = 0
    totals: collections.Counter = collections.Counter()

    for chunk_index, type_name in enumerate(toc.chunk_type_names):
        block_ids = container.chunk_block_ids(chunk_index)
        if any(toc.blocks[b].method != 0 for b in block_ids):
            compressed_type_counts[type_name] += 1
            if type_name == "ExportBundleData":
                zen_skipped_compressed += 1
            continue
        stored_type_counts[type_name] += 1
        if type_name != "ExportBundleData":
            continue
        try:
            raw = container.read_chunk(chunk_index)
            info = parse_zen_package(raw, chunk_index=chunk_index)
        except Exception as exc:
            zen_errors.append(
                {"chunk_index": chunk_index, "error": f"{type(exc).__name__}: {exc}"}
            )
            continue
        zen_ok += 1

        indexed = di.files_by_chunk.get(chunk_index, [])
        if not indexed:
            name_unindexed.append(chunk_index)
        elif any(f.package_path == info["package_name"] for f in indexed):
            name_matches += 1
        else:
            name_mismatches.append(
                {
                    "chunk_index": chunk_index,
                    "zen_package_name": info["package_name"],
                    "dirindex_package_paths": [f.package_path for f in indexed],
                    "dirindex_mapped_paths": [f.mapped_path for f in indexed],
                }
            )

        names_counts.append(info["name_count"])
        exports_counts.append(len(info["export_map"]))
        chunk_sizes.append(info["chunk_size"])
        payload_sizes.append(info["payload_size"])
        cooked_header_sizes.append(info["cooked_header_size"])
        package_flags[hx(info["package_flags"], 8)] += 1
        name_kinds[info["package_name_kind_name"]] += 1
        if not info["name_hash_version_matches"]:
            name_hash_mismatches.append(
                {
                    "chunk_index": chunk_index,
                    "hash_version": info["name_batch"].get("hash_version"),
                }
            )
        bulk_pad_counts[str(info["bulk_pad_count"])] += 1
        if info["bulk_pad_bytes_hex"] and any(bytes.fromhex(info["bulk_pad_bytes_hex"])):
            bulk_pad_nonzero_packages += 1
        for entry in info["bulk_entries"]:
            if entry["cooked_index"] != 0:
                bulk_cooked_index_nonzero += 1
            if entry["pad"] != "000000":
                bulk_entry_pad_nonzero += 1
            bulk_flag_counts[hx(entry["flags"], 0)] += 1
        if info["bulk_entries"]:
            packages_with_bulk += 1
        import_types.update(info["import_map_type_counts"])
        for field_name in export_ref_types:
            export_ref_types[field_name].update(info["export_ref_type_counts"][field_name])
        for export in info["export_map"]:
            object_flag_counts[hx(export["object_flags"], 8)] += 1
            filter_flag_counts[export["filter_flag_name"]] += 1
            if export["padding_hex"] != "000000":
                export_padding_nonzero += 1
        bundle_command_counts.update(info["export_bundle_command_counts"])
        pairs = [
            (e["local_export_index"], e["command_type"])
            for e in info["export_bundle_entries"]
        ]
        export_count = len(info["export_map"])
        per_export = pairs == [
            (j, command) for j in range(export_count) for command in (0, 1)
        ]
        grouped = pairs == [
            (j, 0) for j in range(export_count)
        ] + [(j, 1) for j in range(export_count)]
        if per_export:
            bundle_patterns["per_export_create_then_serialize"] += 1
        elif grouped:
            bundle_patterns["grouped_creates_then_serializes"] += 1
        else:
            bundle_patterns["other_valid_order"] += 1
        dependency_empty_total += info["dependency_empty_headers"]
        if info["dependency_empty_headers"]:
            dependency_empty_chunks.append(
                {
                    "chunk_index": chunk_index,
                    "package_name": info["package_name"],
                    "empty_headers": info["dependency_empty_headers"],
                    "export_count": export_count,
                    "dependency_entry_count": len(info["dependency_bundle_entries"]),
                }
            )
        dependency_entry_kinds.update(info["dependency_entry_counts"])
        imported_name_nonzero_numbers += sum(
            1 for number in info["imported_package_name_numbers"] if number != 0
        )
        if info["cell_import_map"] or info["cell_export_map"]:
            cell_nonzero_packages += 1
        if info["export_serial_order_ascending"]:
            export_serial_ascending += 1
        totals["names"] += len(info["names"])
        totals["exports"] += export_count
        totals["imports"] += len(info["import_map"])
        totals["imported_public_hashes"] += len(info["imported_public_export_hashes"])
        totals["export_bundle_entries"] += len(info["export_bundle_entries"])
        totals["dependency_headers"] += len(info["dependency_bundle_headers"])
        totals["dependency_entries"] += len(info["dependency_bundle_entries"])
        totals["imported_package_names"] += len(info["imported_package_names"])
        totals["bulk_entries"] += len(info["bulk_entries"])
        totals["cell_import_entries"] += len(info["cell_import_map"])
        totals["cell_export_entries"] += len(info["cell_export_map"])

    stored_export_chunks = stored_type_counts.get("ExportBundleData", 0)
    indexed_export_chunks = sum(
        1
        for key in di.files_by_chunk
        if 0 <= key < toc.entry_count and toc.chunk_types[key] == CHUNK_TYPE_EXPORT_BUNDLE
    )
    checks: Dict[str, bool] = {
        "dirindex_user_data_in_range": di_cross["invalid_user_data_chunk_indices"] == 0,
        "dirindex_unique_user_data": (
            di.stats.get("multi_file_user_data", 0) == 0 if di.files else True
        ),
        "dirindex_all_export_chunks_indexed": indexed_export_chunks == export_total,
        "meta_compressed_flag_matches_blocks": overview["toc"]["meta_compressed_flag_mismatches"] == 0,
        "all_export_chunks_accounted": stored_export_chunks == zen_ok + len(zen_errors)
        and export_total == stored_export_chunks + zen_skipped_compressed,
        "zen_parse_errors_zero": len(zen_errors) == 0,
        "zen_package_name_matches_dirindex": not name_mismatches and not name_unindexed,
        "zen_package_name_kind_zero": set(name_kinds) <= {"Package"},
        "zen_name_hash_version_expected": not name_hash_mismatches,
    }
    if header_chunk_indices:
        checks["container_header_parsed"] = parsed_header is not None
        if parsed_header is not None and header_cross is not None:
            checks["container_header_ids_match_toc"] = (
                header_cross["package_id_sets_match"]
                and header_cross["header_ids_equal_sorted_toc_export_ids"]
            )
            checks["container_header_id_matches_toc"] = header_cross["container_id_matches_toc"]
            checks["container_header_imports_known"] = (
                parsed_header["imported_refs_unknown_packages"] == 0
            )
            checks["container_header_store_arrays_tile"] = parsed_header[
                "store_array_spans_tile_buffer"
            ]
            checks["container_header_shader_stride_8"] = (
                parsed_header["shader_array_stride"] == SHADER_HASH_ELEMENT_SIZE
            )
    failures = [name for name, passed in checks.items() if not passed]

    result: Dict[str, Any] = {
        "ok": not failures,
        "failures": failures,
        "checks": checks,
        "container": overview["container"],
        "toc": {
            "version": toc.version,
            "entry_count": toc.entry_count,
            "block_count": toc.block_count,
            "type_counts": {
                "total": dict(sorted(total_type_counts.items())),
                "stored_raw": dict(sorted(stored_type_counts.items())),
                "compressed": dict(sorted(compressed_type_counts.items())),
            },
            "meta_flag_counts": overview["toc"]["meta_flag_counts"],
            "meta_compressed_flag_mismatches": overview["toc"]["meta_compressed_flag_mismatches"],
            "blocks_by_method_name": container.layout["blocks_by_method_name"],
            "block_layout": container.layout,
            "ucas_layout": container.ucas_stats(),
        },
        "directory_index": {
            "stats": di.stats,
            "cross_check": di_cross,
        },
        "container_header": (
            {
                "present": True,
                "overview": container_header_overview(parsed_header, 0) if parsed_header else None,
                "cross_check": header_cross,
                "error": header_error,
            }
            if header_chunk_indices
            else {"present": False}
        ),
        "zen": {
            "export_bundle_chunks_total": export_total,
            "stored_uncompressed": stored_export_chunks,
            "skipped_compressed": zen_skipped_compressed,
            "parsed_ok": zen_ok,
            "errors": zen_errors,
            "package_name_matches_dirindex": name_matches,
            "package_name_mismatches": name_mismatches,
            "package_name_unindexed_chunks": name_unindexed,
            "aggregates": {
                "name_count": numeric_stats(names_counts),
                "export_count": numeric_stats(exports_counts),
                "chunk_size": numeric_stats(chunk_sizes),
                "payload_size": numeric_stats(payload_sizes),
                "cooked_header_size": numeric_stats(cooked_header_sizes),
                "package_flags": dict(sorted(package_flags.items())),
                "package_name_kinds": dict(sorted(name_kinds.items())),
                "name_hash_version_mismatches": name_hash_mismatches,
                "bulk_pad_count_distribution": dict(sorted(bulk_pad_counts.items(), key=lambda kv: int(kv[0]))),
                "bulk_pad_nonzero_packages": bulk_pad_nonzero_packages,
                "bulk_cooked_index_nonzero": bulk_cooked_index_nonzero,
                "bulk_entry_pad_nonzero": bulk_entry_pad_nonzero,
                "packages_with_bulk_entries": packages_with_bulk,
                "bulk_flag_counts": dict(sorted(bulk_flag_counts.items())),
                "import_types": dict(sorted(import_types.items())),
                "export_ref_types": {
                    field: dict(sorted(counter.items()))
                    for field, counter in export_ref_types.items()
                },
                "object_flag_counts": dict(sorted(object_flag_counts.items())),
                "filter_flag_counts": dict(sorted(filter_flag_counts.items())),
                "export_padding_nonzero": export_padding_nonzero,
                "export_bundle_command_counts": dict(sorted(bundle_command_counts.items())),
                "export_bundle_patterns": dict(sorted(bundle_patterns.items())),
                "dependency_headers_total": totals["dependency_headers"],
                "dependency_empty_headers_total": dependency_empty_total,
                "dependency_empty_header_chunks": dependency_empty_chunks,
                "dependency_entry_kinds": dict(sorted(dependency_entry_kinds.items())),
                "imported_package_name_nonzero_numbers": imported_name_nonzero_numbers,
                "cell_map_nonzero_packages": cell_nonzero_packages,
                "export_serial_order_ascending": export_serial_ascending,
                "totals": dict(sorted(totals.items())),
            },
        },
    }
    return result


# ---------------------------------------------------------------------------
# Summary text and CLI
# ---------------------------------------------------------------------------

def format_summary(container: Container, limit: int = 5) -> str:
    overview = container_overview_json(container)
    di = parse_dirindex_for_container(container)
    di_cross = directory_index_cross_check(di, container.toc)
    lines: List[str] = []
    add = lines.append
    c = overview["container"]
    t = overview["toc"]
    add("=== IoStore container summary ===")
    add(f"utoc: {c['utoc_file']} size={c['utoc_size']} sha256={c['utoc_sha256']}")
    add(f"ucas: {c['ucas_file']} size={c['ucas_size']} sha256={c['ucas_sha256']}")
    add(
        f"TOC v{t['version']}: header_size={t['header_size']} container_id={t['container_id']} "
        f"flags=0x{t['container_flags']:02x} [{', '.join(t['container_flag_names'])}] "
        f"encryption_method={t['encryption_method']}"
    )
    add(
        f"  entries={t['entry_count']} blocks={t['block_count']} "
        f"block_entry_size={t['block_entry_size']} comp_block_size={t['compression_block_size']} "
        f"methods={t['compression_methods']} seeds={t['seeds_count']} "
        f"nohash={t['nohash_count']} partition_count={t['partition_count']} "
        f"partition_size={t['partition_size']} dir_index_size={t['dir_index_size']}"
    )
    add("  sections:")
    for name, sec in t["sections"].items():
        add(f"    {name:24s} offset=0x{sec['offset']:x} size={sec['size']}")
    add(
        f"  chunk_id indices nonzero={t['chunk_indices_nonzero']} "
        f"reserved byte nonzero={t['chunk_reserved_nonzero']}"
    )
    add("  chunk types (total / stored-raw / compressed / logical bytes):")
    for row in t["chunk_types"]:
        add(
            f"    {row['type_name']:20s} {row['count']:5d} / {row['stored_raw']:5d} / "
            f"{row['compressed']:5d} / {row['logical_bytes']}"
        )
    add(
        f"  metadata flags: {t['meta_flag_counts']} padding_nonzero={t['meta_padding_nonzero']} "
        f"compressed_flag_mismatches={t['meta_compressed_flag_mismatches']}"
    )
    bl = overview["block_layout"]
    add(
        f"block layout: all_blocks_claimed_once={bl['all_blocks_claimed_once']} "
        f"blocks_by_method={bl['blocks_by_method_name']} "
        f"raw_csize_eq_usize={bl['raw_block_csize_equals_usize']}"
    )
    ul = overview["ucas_layout"]
    add(
        f"ucas layout: size={ul['size']} block_sum={ul['sum_block_compressed_bytes']} "
        f"gaps={ul['gap_count']} gap_bytes={ul['gap_bytes_sum']} "
        f"gaps>15B={ul['gap_count_gt_15']} (end-2048-aligned="
        f"{ul['gaps_gt_15_end_2048_aligned']}/{ul['gap_count_gt_15']}) "
        f"overlaps={ul['block_overlaps']} all_offsets_16_aligned={ul['block_offsets_16_aligned_all']} "
        f"monotonic_table_order={ul['block_table_physical_order_monotonic']}"
    )
    add("=== Directory index ===")
    if di.files:
        st = di.stats
        add(
            f"mount={st['mount_point']!r} dirs={st['dir_count']} files={st['file_count']} "
            f"strings={st['string_count']} parsed_bytes={st['parsed_bytes']}"
        )
        add(
            f"unique_raw_paths={st['unique_raw_paths']} unique_mapped_paths={st['unique_mapped_paths']} "
            f"multi_file_user_data={st['multi_file_user_data']} "
            f"extensions={st['extension_counts']}"
        )
        add(
            f"raw_root_prefixes={st['raw_root_prefix_counts']} "
            f"cross_check={di_cross} "
            f"unindexed_by_type={di_cross.get('unindexed_by_type', {})}"
        )
        for index in sorted(di.files_by_chunk)[:limit]:
            f = di.files_by_chunk[index][0]
            add(f"  chunk {index:5d} -> {f.mapped_path}")
    else:
        add("empty directory index")
    add("=== ContainerHeader ===")
    header_chunk_indices = find_chunk_indices_by_type(container.toc, CHUNK_TYPE_CONTAINER_HEADER)
    if header_chunk_indices:
        try:
            header_index, parsed = read_container_header_for_container(container)
            cross = container_header_cross_check(parsed, container.toc)
            add(
                f"chunk {header_index} magic={parsed['magic']} version={parsed['version']} "
                f"package_count={parsed['package_count']} store_buffer={parsed['store_buffer_size']} B "
                f"shader_stride={parsed['shader_array_stride']} B "
                f"imported_refs={parsed['imported_refs_total']} "
                f"shader_refs={parsed['shader_refs_total']} "
                f"soft_refs_present={parsed['soft_references_present']}"
            )
            add(
                f"  ids_match_toc={cross['package_id_sets_match']} "
                f"equal_sorted={cross['header_ids_equal_sorted_toc_export_ids']} "
                f"container_id_match={cross['container_id_matches_toc']} "
                f"tail_offset=0x{parsed['tail_offset']:x}"
            )
        except Exception as exc:
            add(f"  ContainerHeader chunk {header_chunk_indices} failed: {type(exc).__name__}: {exc}")
    else:
        add("  no ContainerHeader chunk in this container")
    add("=== ExportBundleData Zen packages ===")
    stored = 0
    compressed = 0
    parsed_ok = 0
    sample_errors: List[str] = []
    for i, type_id in enumerate(container.toc.chunk_types):
        if type_id != CHUNK_TYPE_EXPORT_BUNDLE:
            continue
        if not container.is_stored_raw(i):
            compressed += 1
            continue
        stored += 1
        try:
            raw = container.read_chunk(i)
            parse_zen_package(raw, chunk_index=i)
            parsed_ok += 1
        except Exception as exc:
            if len(sample_errors) < 3:
                sample_errors.append(f"chunk {i}: {type(exc).__name__}: {exc}")
    add(f"total={stored + compressed} stored_raw={stored} compressed={compressed} parsed_ok={parsed_ok}")
    for err in sample_errors:
        add(f"  error: {err}")
    return "\n".join(lines)


def list_chunks(
    container: Container,
    di: DirectoryIndex,
    *,
    type_filter: Optional[str],
    limit: int,
    as_json: bool = False,
) -> None:
    toc = container.toc
    wanted: Optional[int] = None
    if type_filter:
        token = type_filter.strip()
        if token.isdigit():
            wanted = int(token)
        else:
            matches = [
                tid
                for tid, name in CHUNK_TYPES.items()
                if name.lower() == token.lower()
            ]
            if not matches:
                matches = [
                    tid
                    for tid, name in CHUNK_TYPES.items()
                    if token.lower() in name.lower()
                ]
            if not matches:
                raise ZenFormatError(f"unknown chunk type filter {type_filter!r}")
            if len(matches) > 1:
                names = ", ".join(CHUNK_TYPES[m] for m in matches)
                raise ZenFormatError(f"ambiguous chunk type filter {type_filter!r}: {names}")
            wanted = matches[0]
    printed = 0
    rows: List[Dict[str, Any]] = []
    for index in range(toc.entry_count):
        if wanted is not None and toc.chunk_types[index] != wanted:
            continue
        if limit and printed >= limit:
            break
        voff, length = toc.offsets[index]
        block_ids = container.chunk_block_ids(index)
        methods = sorted({toc.blocks[b].method for b in block_ids})
        method_names = ",".join(toc.methods[m] for m in methods)
        files = di.files_by_chunk.get(index, [])
        path = files[0].mapped_path if files else "-"
        extra = f" (+{len(files) - 1} more)" if len(files) > 1 else ""
        if as_json:
            rows.append(
                {
                    "index": index,
                    "type_id": toc.chunk_types[index],
                    "type": toc.chunk_type_names[index],
                    "chunk_id": f"0x{toc.chunk_ids[index]:016x}",
                    "virtual_offset": voff,
                    "length": length,
                    "block_count": len(block_ids),
                    "methods": [toc.methods[m] for m in methods],
                    "paths": [f.mapped_path for f in files],
                }
            )
        else:
            print(
                f"{index:5d} {toc.chunk_type_names[index]:18s} id=0x{toc.chunk_ids[index]:016x} "
                f"voff={voff:11d} len={length:9d} blocks={len(block_ids):3d} "
                f"method={method_names or 'None':5s} path={path}{extra}"
            )
        printed += 1
    if as_json:
        print(
            json.dumps(
                {
                    "type_filter": type_filter,
                    "limit": limit,
                    "returned": len(rows),
                    "chunks": rows,
                },
                indent=2,
            )
        )
    elif printed == 0:
        print("(no chunks matched)")


def dump_package(
    container: Container,
    di: DirectoryIndex,
    selector: str,
    *,
    as_json: bool,
    show_hex: bool,
) -> int:
    index = resolve_package_selector(container, di, selector)
    toc = container.toc
    files = di.files_by_chunk.get(index, [])
    file0 = files[0] if files else None
    try:
        raw = container.read_chunk(index)
    except CompressedChunkError as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(
            "hint: this pure-Python tool has no Oodle decoder. Use an Oodle-capable "
            "reader (e.g. the CUE4Parse path documented in reports/tasks/a07.md) for "
            "compressed packages, or pick a stored/uncompressed chunk.",
            file=sys.stderr,
        )
        return 2
    if toc.chunk_types[index] != CHUNK_TYPE_EXPORT_BUNDLE:
        print(
            f"error: chunk {index} is {toc.chunk_type_names[index]}, not ExportBundleData; "
            "--package only decodes Zen package chunks (type 1)",
            file=sys.stderr,
        )
        return 2
    info = parse_zen_package(raw, chunk_index=index)
    if as_json:
        out = dict(info)
        if file0 is not None:
            out["dirindex"] = {
                "raw_path": file0.raw_path,
                "mapped_path": file0.mapped_path,
                "package_path": file0.package_path,
                "extension": file0.extension,
                "user_data": file0.user_data,
            }
        if show_hex:
            out["hex_head_96"] = raw[:96].hex()
            out["hex_tail_8"] = raw[-8:].hex()
        print(json.dumps(out, indent=2))
    else:
        print(format_package_dump(info, raw=raw, dir_file=file0, show_hex=show_hex))
    return 0


def dump_container_header(
    container: Container, *, as_json: bool, limit: int
) -> int:
    chunk_index, parsed = read_container_header_for_container(container)
    cross = container_header_cross_check(parsed, container.toc)
    if as_json:
        overview = container_header_overview(parsed, limit)
        overview["chunk_index"] = chunk_index
        overview["cross_check"] = cross
        print(json.dumps(overview, indent=2))
    else:
        print(format_container_header_dump(parsed, cross, limit))
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zen_inspect.py",
        description=(
            "Inspect UE 5.8 IoStore .utoc/.ucas containers and uncompressed Zen "
            "ExportBundleData package headers (pure Python, no Oodle)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python tools/ue5/zen_inspect.py\n"
            "  python tools/ue5/zen_inspect.py --list --type ExportBundleData --limit 15\n"
            "  python tools/ue5/zen_inspect.py --package 11 --hex\n"
            "  python tools/ue5/zen_inspect.py --package T_GHOST_A_02_PassiveNormal_Menu_0001_Sprite\n"
            "  python tools/ue5/zen_inspect.py --container-header --limit 3\n"
            "  python tools/ue5/zen_inspect.py --verify-all --json\n"
            "  python tools/ue5/zen_inspect.py --utoc <dir-or-utoc> [--ucas <file>]\n"
        ),
    )
    parser.add_argument(
        "--utoc",
        help=(
            "path to a .utoc file, or a directory containing "
            f"{DEFAULT_UTOC_NAME} (default: $DG_ORIGINAL_DIR or "
            r"C:\dgps4-cache\original, then PUKEY_GODDESS_SHOT_TRICK\Content\Paks)"
        ),
    )
    parser.add_argument("--ucas", help="explicit .ucas path (default: sibling of --utoc)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--summary", action="store_true", help="container overview (default mode)")
    mode.add_argument("--list", action="store_true", help="list TOC chunks one per line")
    mode.add_argument(
        "--package",
        metavar="SELECTOR",
        help="dump a stored ExportBundleData Zen package (TOC index or unique path substring)",
    )
    mode.add_argument(
        "--container-header",
        action="store_true",
        help="dump the ContainerHeader chunk (store entries + tail)",
    )
    mode.add_argument(
        "--verify-all",
        action="store_true",
        help="validate every stored package/chunk and print aggregate checks",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="max rows/entries to print (mode-dependent default)",
    )
    parser.add_argument(
        "--type",
        dest="type_filter",
        help="chunk-type filter for --list (name or numeric id)",
    )
    parser.add_argument(
        "--hex", action="store_true", help="include a short hex head/tail with --package"
    )
    return parser


def resolve_utoc_path(value: Optional[str]) -> Path:
    if value is None:
        candidate = DEFAULT_PAKS_DIR / DEFAULT_UTOC_NAME
        if candidate.is_file():
            return candidate
        if DEFAULT_PAKS_DIR.is_dir():
            for entry in sorted(DEFAULT_PAKS_DIR.glob("*.utoc")):
                return entry
        raise ZenFormatError(
            f"default TOC not found at {candidate}; pass --utoc <file.utoc|dir>"
        )
    path = Path(value)
    if path.is_dir():
        preferred = path / DEFAULT_UTOC_NAME
        if preferred.is_file():
            return preferred
        found = sorted(path.glob("*.utoc"))
        if len(found) == 1:
            return found[0]
        if not found:
            raise ZenFormatError(f"no .utoc file found in directory {path}")
        raise ZenFormatError(
            f"multiple .utoc files in {path}; pass one explicitly: "
            + ", ".join(p.name for p in found)
        )
    if not path.is_file():
        raise ZenFormatError(f".utoc file not found: {path}")
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be >= 0")
    if args.hex and not args.package:
        parser.error("--hex is only valid with --package")
    if args.type_filter and not args.list:
        parser.error("--type is only valid with --list")
    try:
        utoc_path = resolve_utoc_path(args.utoc)
        ucas_path = Path(args.ucas) if args.ucas else None
        with Container(utoc_path, ucas_path) as container:
            if args.list:
                di = parse_dirindex_for_container(container)
                limit = args.limit if args.limit is not None else 0
                list_chunks(
                    container,
                    di,
                    type_filter=args.type_filter,
                    limit=limit,
                    as_json=args.json,
                )
                return 0
            if args.package:
                di = parse_dirindex_for_container(container)
                return dump_package(
                    container,
                    di,
                    args.package,
                    as_json=args.json,
                    show_hex=args.hex,
                )
            if args.container_header:
                limit = args.limit if args.limit is not None else 5
                return dump_container_header(container, as_json=args.json, limit=limit)
            if args.verify_all:
                result = verify_container(container)
                if args.json:
                    print(json.dumps(result, indent=2))
                else:
                    print_verify_report(result)
                return 0 if result["ok"] else 1
            # default: --summary
            limit = args.limit if args.limit is not None else 5
            if args.json:
                overview = container_overview_json(container)
                di = parse_dirindex_for_container(container)
                overview["directory_index"] = {
                    "stats": di.stats,
                    "cross_check": directory_index_cross_check(di, container.toc),
                }
                header_indices = find_chunk_indices_by_type(
                    container.toc, CHUNK_TYPE_CONTAINER_HEADER
                )
                if header_indices:
                    try:
                        _, parsed = read_container_header_for_container(container)
                        overview["container_header"] = {
                            "overview": container_header_overview(parsed, limit),
                            "cross_check": container_header_cross_check(
                                parsed, container.toc
                            ),
                        }
                    except Exception as exc:
                        overview["container_header"] = {
                            "error": f"{type(exc).__name__}: {exc}"
                        }
                else:
                    overview["container_header"] = None
                print(json.dumps(overview, indent=2))
            else:
                print(format_summary(container, limit=limit))
            return 0
    except CompressedChunkError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ZenFormatError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        return 0


def print_verify_report(result: Dict[str, Any]) -> None:
    add = print
    c = result["container"]
    add("=== verify-all ===")
    add(f"utoc: {c['utoc_file']} size={c['utoc_size']} sha256={c['utoc_sha256']}")
    add(f"ucas: {c['ucas_file']} size={c['ucas_size']} sha256={c['ucas_sha256']}")
    add(
        f"OVERALL: {'PASS' if result['ok'] else 'FAIL'} "
        f"({len(result['checks'])} checks, failures={result['failures'] or 'none'})"
    )
    for name, passed in result["checks"].items():
        add(f"  [{'OK' if passed else 'FAIL'}] {name}")
    toc = result["toc"]
    add(
        f"TOC v{toc['version']}: entries={toc['entry_count']} blocks={toc['block_count']} "
        f"blocks_by_method={toc['blocks_by_method_name']}"
    )
    add(f"  types total={toc['type_counts']['total']}")
    add(f"  types stored_raw={toc['type_counts']['stored_raw']}")
    add(f"  types compressed={toc['type_counts']['compressed']}")
    add(f"  meta_flags={toc['meta_flag_counts']} mismatches={toc['meta_compressed_flag_mismatches']}")
    ul = toc["ucas_layout"]
    add(
        f"  ucas gaps={ul['gap_count']} gap_bytes={ul['gap_bytes_sum']} "
        f"gaps>15B={ul['gap_count_gt_15']} (end2048={ul['gaps_gt_15_end_2048_aligned']}) "
        f"aligned16={ul['block_offsets_16_aligned']}/{toc['block_count']}"
    )
    di = result["directory_index"]
    if di["stats"].get("empty"):
        add("directory index: empty")
    else:
        st = di["stats"]
        add(
            f"directory index: mount={st['mount_point']!r} dirs={st['dir_count']} "
            f"files={st['file_count']} strings={st['string_count']} "
            f"extensions={st['extension_counts']}"
        )
        add(f"  cross_check={di['cross_check']}")
    hdr = result["container_header"]
    if hdr.get("present"):
        ov = hdr["overview"]
        if ov is not None:
            add(
                f"ContainerHeader: packages={ov['package_count']} store_buffer={ov['store_buffer_size']} "
                f"shader_stride={ov['shader_array_stride']} imported_refs={ov['imported_refs_total']} "
                f"shader_refs={ov['shader_refs_total']} "
                f"soft_refs_present={ov['soft_references_present']}"
            )
            add(f"  cross_check={hdr['cross_check']}")
        if hdr.get("error"):
            add(f"  error: {hdr['error']}")
    else:
        add("ContainerHeader: not present")
    zen = result["zen"]
    add(
        f"Zen ExportBundleData: total={zen['export_bundle_chunks_total']} "
        f"stored={zen['stored_uncompressed']} parsed_ok={zen['parsed_ok']} "
        f"errors={len(zen['errors'])} skipped_compressed={zen['skipped_compressed']} "
        f"name_matches_dirindex={zen['package_name_matches_dirindex']}"
    )
    for err in zen["errors"][:10]:
        add(f"  error chunk {err['chunk_index']}: {err['error']}")
    agg = zen["aggregates"]
    for key in ("name_count", "export_count", "chunk_size", "payload_size", "cooked_header_size"):
        add(f"  {key}: {agg[key]}")
    for key in (
        "package_flags",
        "package_name_kinds",
        "name_hash_version_mismatches",
        "bulk_pad_count_distribution",
        "bulk_pad_nonzero_packages",
        "bulk_cooked_index_nonzero",
        "bulk_entry_pad_nonzero",
        "packages_with_bulk_entries",
        "bulk_flag_counts",
        "import_types",
        "export_ref_types",
        "object_flag_counts",
        "filter_flag_counts",
        "export_padding_nonzero",
        "export_bundle_command_counts",
        "export_bundle_patterns",
        "dependency_headers_total",
        "dependency_empty_headers_total",
        "dependency_empty_header_chunks",
        "dependency_entry_kinds",
        "imported_package_name_nonzero_numbers",
        "cell_map_nonzero_packages",
        "export_serial_order_ascending",
        "totals",
    ):
        add(f"  {key}: {agg[key]}")


if __name__ == "__main__":
    sys.exit(main())
