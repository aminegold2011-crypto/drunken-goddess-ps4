#!/usr/bin/env python3
"""Parser/exporter for the UE5 legacy .pak of Drunken Goddess Reflux.

Target: PUKEY_GODDESS_SHOT_TRICK-Windows.pak (592,471,391 bytes), UE pak
version 12, footer magic 0x5A6F12E1, Oodle-compressed entries.

The format notes below were verified against every one of the 4,633 entries in
the shipped file (see ValidationResult in the exported summary).  Only Python's
standard library is required.

Usage examples (from the repo root):

    python tools/ue5/pak_legacy_parser.py
    python tools/ue5/pak_legacy_parser.py --pak C:\\dgps4-cache\\original\\...\\pak --out-dir analysis/pak
    python tools/ue5/pak_legacy_parser.py --no-write   # parse + validate only
    python tools/ue5/pak_legacy_parser.py --list       # print every entry path/sizes
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

FOOTER_MAGIC = 0x5A6F12E1
FOOTER_SIZE = 204  # 4 magic + 4 version + 8 index offset + 8 index size + 20 sha1 + 5*32 compression methods
COMPRESSION_METHOD_SLOTS = 5
COMPRESSION_METHOD_NAME_SIZE = 32
SUPPORTED_PAK_VERSION = 12

# EncodedPakEntry header observed for pak v12 (see decode_encoded_entry).
ENCODED_UNCOMPRESSED_HEADER = 0xE0000000
ENCODED_HEADER_TOP_BITS = 0x7  # header >> 29, observed constant 7
ENCODED_FLAG_MULTI_BLOCK_TABLE = 0x20
ENCODED_BLOCK_COUNT_SHIFT = 6
ENCODED_COMPRESSION_METHOD_SHIFT = 23
ENCODED_LOW_FLAGS_MASK = 0x1F

DEFAULT_PAK = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks"
    r"\PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
)
DEFAULT_OUT_DIR = Path("analysis/pak")

PROJECT_TOP = "PUKEY_GODDESS_SHOT_TRICK/"


class PakFormatError(Exception):
    """Raised when the file does not match the observed UE5 pak v12 layout."""


# ---------------------------------------------------------------------------
# Low-level readers
# ---------------------------------------------------------------------------


def read_exact(f, offset: int, size: int) -> bytes:
    if offset < 0 or size < 0:
        raise PakFormatError(f"negative read offset/size: {offset}/{size}")
    f.seek(offset)
    data = f.read(size)
    if len(data) != size:
        raise PakFormatError(
            f"short read at {offset:#x}: wanted {size} bytes, got {len(data)}"
        )
    return data


def read_fstring(buf: bytes, offset: int) -> Tuple[str, int]:
    """Read a UE FString (positive length = narrow/ANSI, negative = UTF-16LE)."""
    if offset + 4 > len(buf):
        raise PakFormatError(f"FString length out of range at {offset}")
    (length,) = struct.unpack_from("<i", buf, offset)
    offset += 4
    if length == 0:
        return "", offset
    if length > 0:
        if offset + length > len(buf):
            raise PakFormatError(f"FString data out of range at {offset} (len {length})")
        raw = buf[offset : offset + length]
        offset += length
        return raw.rstrip(b"\x00").decode("utf-8", errors="replace"), offset
    count = -length
    nbytes = count * 2
    if offset + nbytes > len(buf):
        raise PakFormatError(f"UTF-16 FString data out of range at {offset} (len {count})")
    raw = buf[offset : offset + nbytes]
    offset += nbytes
    return raw.decode("utf-16-le", errors="replace").rstrip("\x00"), offset


def sha1_hex(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


# ---------------------------------------------------------------------------
# Format structures
# ---------------------------------------------------------------------------


@dataclass
class Footer:
    footer_offset: int
    footer_size: int
    magic: int
    version: int
    index_offset: int
    index_size: int
    index_hash: bytes
    compression_method_names: List[str]  # all 5 slots, stripped
    compression_methods: List[str]  # non-empty slots in order
    trailing_bytes: int

    def method_name(self, method_index: int) -> str:
        if method_index == 0:
            return "None"
        slot = method_index - 1
        if 0 <= slot < len(self.compression_method_names):
            name = self.compression_method_names[slot]
            if name:
                return name
        return f"Unknown({method_index})"


@dataclass
class PrimaryIndex:
    offset: int
    size: int
    sha1: bytes
    mount_point: str
    num_entries: int
    path_hash_seed: int
    has_path_hash_index: bool
    path_hash_index_offset: int
    path_hash_index_size: int
    path_hash_index_hash: bytes
    has_full_directory_index: bool
    full_directory_index_offset: int
    full_directory_index_size: int
    full_directory_index_hash: bytes
    encoded_entries_offset: int  # relative to the primary index start
    encoded_entries_size: int
    encoded_entries: bytes
    files_array_count: int
    files_array_offset: int
    parsed_bytes: int


@dataclass
class PathHashIndex:
    offset: int
    size: int
    sha1: bytes
    num_entries: int
    hashes: List[Tuple[int, int]]  # (uint64 path hash, encoded entry offset)
    collision_dirs_count: int
    collision_files_count: int
    collision_map: Dict[str, int]  # path -> encoded entry offset
    parsed_bytes: int


@dataclass
class FullDirectoryIndex:
    offset: int
    size: int
    sha1: bytes
    num_dirs: int
    num_files: int
    dirs: List[Tuple[str, List[Tuple[str, int]]]]  # (dir path, [(filename, encoded offset)])
    file_offsets: Dict[str, int]  # combined path -> encoded offset
    parsed_bytes: int


@dataclass
class EncodedEntry:
    encoded_offset: int
    header: int
    offset: int
    compressed_size: int
    uncompressed_size: int
    method_index: int
    block_count: int
    has_block_size_table: bool
    block_sizes: List[int]
    length: int


@dataclass
class LocalHeader:
    offset: int
    local_offset_field: int
    compressed_size: int
    uncompressed_size: int
    method_index: int
    sha1: bytes
    block_count: int
    blocks: List[Tuple[int, int]]  # (start, end), relative to entry offset; end exclusive
    flags: int
    compression_block_size: int
    header_size: int


@dataclass
class PakEntry:
    path: str
    area: str
    kind: str
    encoded: EncodedEntry
    local: LocalHeader
    compression_method: str
    data_offset: int
    data_end: int
    sha1_verified: bool  # True only for uncompressed entries (hash of plaintext checked)
    file_sha1: str  # sha1 from local header (SHA-1 of uncompressed bytes)
    file_flags: int

    def manifest_dict(self) -> dict:
        return {
            "path": self.path,
            "offset": self.local.offset,
            "header_size": self.local.header_size,
            "data_offset": self.data_offset,
            "compressed_size": self.local.compressed_size,
            "uncompressed_size": self.local.uncompressed_size,
            "compression_method": self.compression_method,
            "compression_method_index": self.local.method_index,
            "sha1": self.file_sha1,
            "flags": self.file_flags,
            "block_count": self.local.block_count,
            "compression_block_size": self.local.compression_block_size,
            "sha1_verified": self.sha1_verified,
        }


@dataclass
class ValidationResult:
    footer_magic_ok: bool = False
    index_sha1_ok: bool = False
    primary_index_parsed_exact: bool = False
    path_hash_index_sha1_ok: bool = False
    path_hash_index_parsed_exact: bool = False
    full_directory_index_sha1_ok: bool = False
    full_directory_index_parsed_exact: bool = False
    encoded_entries_contiguous: bool = False
    path_hash_offsets_match_directory: bool = False
    collision_map_matches_directory: bool = False
    entries_total: int = 0
    local_headers_matched: int = 0
    local_header_mismatches: List[str] = field(default_factory=list)
    offset_bounds_ok: int = 0
    offset_bounds_failures: List[str] = field(default_factory=list)
    data_in_data_region_ok: int = 0
    uncompressed_entries: int = 0
    uncompressed_sha1_verified: int = 0
    uncompressed_sha1_failures: List[str] = field(default_factory=list)
    compressed_entries: int = 0
    compressed_block_tables_ok: int = 0
    compressed_block_failures: List[str] = field(default_factory=list)
    block_size_field_ok: int = 0

    @property
    def ok(self) -> bool:
        return (
            self.footer_magic_ok
            and self.index_sha1_ok
            and self.primary_index_parsed_exact
            and self.path_hash_index_sha1_ok
            and self.path_hash_index_parsed_exact
            and self.full_directory_index_sha1_ok
            and self.full_directory_index_parsed_exact
            and self.encoded_entries_contiguous
            and self.path_hash_offsets_match_directory
            and self.collision_map_matches_directory
            and self.local_headers_matched == self.entries_total
            and self.offset_bounds_ok == self.entries_total
            and self.data_in_data_region_ok == self.entries_total
            and self.uncompressed_sha1_verified == self.uncompressed_entries
            and self.compressed_block_tables_ok == self.compressed_entries
        )

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "footer_magic_ok": self.footer_magic_ok,
            "index_sha1_ok": self.index_sha1_ok,
            "primary_index_parsed_exact": self.primary_index_parsed_exact,
            "path_hash_index_sha1_ok": self.path_hash_index_sha1_ok,
            "path_hash_index_parsed_exact": self.path_hash_index_parsed_exact,
            "full_directory_index_sha1_ok": self.full_directory_index_sha1_ok,
            "full_directory_index_parsed_exact": self.full_directory_index_parsed_exact,
            "encoded_entries_contiguous": self.encoded_entries_contiguous,
            "path_hash_offsets_match_directory": self.path_hash_offsets_match_directory,
            "collision_map_matches_directory": self.collision_map_matches_directory,
            "entries_total": self.entries_total,
            "local_headers_matched": self.local_headers_matched,
            "offset_bounds_ok": self.offset_bounds_ok,
            "data_in_data_region_ok": self.data_in_data_region_ok,
            "uncompressed_entries": self.uncompressed_entries,
            "uncompressed_sha1_verified": self.uncompressed_sha1_verified,
            "compressed_entries": self.compressed_entries,
            "compressed_block_tables_ok": self.compressed_block_tables_ok,
            "block_size_field_ok": self.block_size_field_ok,
            "local_header_mismatches": self.local_header_mismatches[:20],
            "offset_bounds_failures": self.offset_bounds_failures[:20],
            "uncompressed_sha1_failures": self.uncompressed_sha1_failures[:20],
            "compressed_block_failures": self.compressed_block_failures[:20],
        }


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def parse_footer(f, file_size: int) -> Footer:
    scan = min(file_size, 4096)
    tail = read_exact(f, file_size - scan, scan)
    needle = struct.pack("<I", FOOTER_MAGIC)
    idx = tail.rfind(needle)
    if idx < 0:
        raise PakFormatError("footer magic 0x5A6F12E1 not found in last 4096 bytes")
    footer_offset = file_size - scan + idx
    if file_size - footer_offset < FOOTER_SIZE:
        raise PakFormatError(
            f"footer at {footer_offset:#x} leaves only {file_size - footer_offset} bytes"
        )
    raw = read_exact(f, footer_offset, FOOTER_SIZE)
    magic, version = struct.unpack_from("<II", raw, 0)
    index_offset, index_size = struct.unpack_from("<qq", raw, 8)
    index_hash = raw[24:44]
    slots = []
    for i in range(COMPRESSION_METHOD_SLOTS):
        slot = raw[44 + i * COMPRESSION_METHOD_NAME_SIZE : 44 + (i + 1) * COMPRESSION_METHOD_NAME_SIZE]
        slots.append(slot.split(b"\x00", 1)[0].decode("ascii", errors="replace"))
    methods = [s for s in slots if s]
    trailing = len(raw) - (44 + COMPRESSION_METHOD_SLOTS * COMPRESSION_METHOD_NAME_SIZE)
    if version != SUPPORTED_PAK_VERSION:
        raise PakFormatError(
            f"unsupported pak version {version} (parser implements v{SUPPORTED_PAK_VERSION})"
        )
    return Footer(
        footer_offset=footer_offset,
        footer_size=FOOTER_SIZE,
        magic=magic,
        version=version,
        index_offset=index_offset,
        index_size=index_size,
        index_hash=index_hash,
        compression_method_names=slots,
        compression_methods=methods,
        trailing_bytes=trailing,
    )


def parse_primary_index(data: bytes, offset: int, sha1: bytes) -> PrimaryIndex:
    o = 0
    mount_point, o = read_fstring(data, o)
    if o + 4 > len(data):
        raise PakFormatError("truncated primary index (num entries)")
    (num_entries,) = struct.unpack_from("<i", data, o)
    o += 4
    if o + 8 + 4 > len(data):
        raise PakFormatError("truncated primary index (path hash seed)")
    (seed,) = struct.unpack_from("<Q", data, o)
    o += 8
    (has_path,) = struct.unpack_from("<i", data, o)
    o += 4
    if has_path not in (0, 1):
        raise PakFormatError(f"unexpected has_path_hash_index value {has_path}")
    path_off = path_size = 0
    path_hash = b""
    if has_path:
        path_off, path_size = struct.unpack_from("<qq", data, o)
        o += 16
        path_hash = data[o : o + 20]
        o += 20
    if o + 4 > len(data):
        raise PakFormatError("truncated primary index (full directory flag)")
    (has_full,) = struct.unpack_from("<i", data, o)
    o += 4
    if has_full not in (0, 1):
        raise PakFormatError(f"unexpected has_full_directory_index value {has_full}")
    full_off = full_size = 0
    full_hash = b""
    if has_full:
        full_off, full_size = struct.unpack_from("<qq", data, o)
        o += 16
        full_hash = data[o : o + 20]
        o += 20
    if o + 4 > len(data):
        raise PakFormatError("truncated primary index (encoded entries size)")
    (enc_size,) = struct.unpack_from("<i", data, o)
    o += 4
    enc_offset = o
    if enc_size < 0 or o + enc_size > len(data):
        raise PakFormatError(f"encoded entries out of range: size={enc_size}")
    encoded = data[o : o + enc_size]
    o += enc_size
    if o + 4 > len(data):
        raise PakFormatError("truncated primary index (files array count)")
    files_array_offset = o
    (files_count,) = struct.unpack_from("<i", data, o)
    o += 4
    return PrimaryIndex(
        offset=offset,
        size=len(data),
        sha1=sha1,
        mount_point=mount_point,
        num_entries=num_entries,
        path_hash_seed=seed,
        has_path_hash_index=bool(has_path),
        path_hash_index_offset=path_off,
        path_hash_index_size=path_size,
        path_hash_index_hash=path_hash,
        has_full_directory_index=bool(has_full),
        full_directory_index_offset=full_off,
        full_directory_index_size=full_size,
        full_directory_index_hash=full_hash,
        encoded_entries_offset=enc_offset,
        encoded_entries_size=enc_size,
        encoded_entries=encoded,
        files_array_count=files_count,
        files_array_offset=files_array_offset,
        parsed_bytes=o,
    )


def parse_path_hash_index(data: bytes, offset: int, sha1: bytes) -> PathHashIndex:
    o = 0
    (count,) = struct.unpack_from("<i", data, o)
    o += 4
    hashes: List[Tuple[int, int]] = []
    for _ in range(count):
        if o + 12 > len(data):
            raise PakFormatError("truncated path hash index entries")
        h, encoded_off = struct.unpack_from("<Qi", data, o)
        o += 12
        hashes.append((h, encoded_off))
    # Observed UE5.5 addition: a directory/filename map follows the hash table.
    collision_map: Dict[str, int] = {}
    collision_dirs = 0
    collision_files = 0
    if o < len(data):
        (ndirs,) = struct.unpack_from("<i", data, o)
        o += 4
        collision_dirs = ndirs
        for _ in range(ndirs):
            dir_name, o = read_fstring(data, o)
            (nfiles,) = struct.unpack_from("<i", data, o)
            o += 4
            for _ in range(nfiles):
                file_name, o = read_fstring(data, o)
                (encoded_off,) = struct.unpack_from("<i", data, o)
                o += 4
                collision_map[dir_name + file_name] = encoded_off
                collision_files += 1
    return PathHashIndex(
        offset=offset,
        size=len(data),
        sha1=sha1,
        num_entries=count,
        hashes=hashes,
        collision_dirs_count=collision_dirs,
        collision_files_count=collision_files,
        collision_map=collision_map,
        parsed_bytes=o,
    )


def parse_full_directory_index(data: bytes, offset: int, sha1: bytes) -> FullDirectoryIndex:
    o = 0
    (ndirs,) = struct.unpack_from("<i", data, o)
    o += 4
    dirs: List[Tuple[str, List[Tuple[str, int]]]] = []
    file_offsets: Dict[str, int] = {}
    total_files = 0
    for _ in range(ndirs):
        dir_name, o = read_fstring(data, o)
        (nfiles,) = struct.unpack_from("<i", data, o)
        o += 4
        entries: List[Tuple[str, int]] = []
        for _ in range(nfiles):
            file_name, o = read_fstring(data, o)
            (encoded_off,) = struct.unpack_from("<i", data, o)
            o += 4
            entries.append((file_name, encoded_off))
            file_offsets[dir_name + file_name] = encoded_off
            total_files += 1
        dirs.append((dir_name, entries))
    return FullDirectoryIndex(
        offset=offset,
        size=len(data),
        sha1=sha1,
        num_dirs=ndirs,
        num_files=total_files,
        dirs=dirs,
        file_offsets=file_offsets,
        parsed_bytes=o,
    )


def decode_encoded_entry(encoded: bytes, encoded_offset: int) -> EncodedEntry:
    if encoded_offset < 0 or encoded_offset + 12 > len(encoded):
        raise PakFormatError(f"encoded entry offset out of range: {encoded_offset}")
    (header,) = struct.unpack_from("<I", encoded, encoded_offset)
    if header == ENCODED_UNCOMPRESSED_HEADER:
        offset, size = struct.unpack_from("<II", encoded, encoded_offset + 4)
        return EncodedEntry(
            encoded_offset=encoded_offset,
            header=header,
            offset=offset,
            compressed_size=size,
            uncompressed_size=size,
            method_index=0,
            block_count=0,
            has_block_size_table=False,
            block_sizes=[],
            length=12,
        )
    top = header >> 29
    reserved = (header >> 22) & 1
    low_flags = header & ENCODED_LOW_FLAGS_MASK
    if top != ENCODED_HEADER_TOP_BITS or reserved or low_flags:
        raise PakFormatError(
            f"unexpected encoded entry header {header:#010x} at {encoded_offset}"
        )
    has_table = bool(header & ENCODED_FLAG_MULTI_BLOCK_TABLE)
    block_count = (header >> ENCODED_BLOCK_COUNT_SHIFT) & 0xFFFF
    method_index = (header >> ENCODED_COMPRESSION_METHOD_SHIFT) & 0x3F
    if block_count == 0 or method_index == 0:
        raise PakFormatError(
            f"invalid compressed encoded header {header:#010x} at {encoded_offset}"
        )
    if encoded_offset + 16 > len(encoded):
        raise PakFormatError("truncated compressed encoded entry header")
    offset, uncompressed, compressed = struct.unpack_from("<III", encoded, encoded_offset + 4)
    pos = encoded_offset + 16
    block_sizes: List[int] = []
    if has_table:
        if pos + 4 * block_count > len(encoded):
            raise PakFormatError("truncated encoded block size table")
        block_sizes = list(struct.unpack_from("<" + "I" * block_count, encoded, pos))
        pos += 4 * block_count
        if sum(block_sizes) != compressed:
            raise PakFormatError(
                f"encoded block sizes sum {sum(block_sizes)} != compressed size {compressed}"
            )
    else:
        if block_count != 1:
            raise PakFormatError(
                f"block_count={block_count} without block size table at {encoded_offset}"
            )
    if has_table != (block_count > 1):
        raise PakFormatError(
            f"unexpected block size table flag {has_table} for {block_count} blocks"
        )
    return EncodedEntry(
        encoded_offset=encoded_offset,
        header=header,
        offset=offset,
        compressed_size=compressed,
        uncompressed_size=uncompressed,
        method_index=method_index,
        block_count=block_count,
        has_block_size_table=has_table,
        block_sizes=block_sizes,
        length=pos - encoded_offset,
    )


def parse_local_header(
    f, entry_offset: int, expected: EncodedEntry, pak_size: int
) -> LocalHeader:
    if entry_offset < 0 or entry_offset + 48 > pak_size:
        raise PakFormatError(f"entry offset out of range: {entry_offset}")
    fixed = read_exact(f, entry_offset, 48)
    local_offset_field, compressed, uncompressed = struct.unpack_from("<qqq", fixed, 0)
    method_index = struct.unpack_from("<I", fixed, 24)[0]
    file_hash = fixed[28:48]
    pos = entry_offset + 48
    blocks: List[Tuple[int, int]] = []
    if method_index != 0:
        (block_count,) = struct.unpack_from("<i", read_exact(f, pos, 4))
        pos += 4
        if block_count < 0 or pos + 16 * block_count + 5 > pak_size:
            raise PakFormatError(f"invalid local block count {block_count} at {entry_offset}")
        raw_blocks = read_exact(f, pos, 16 * block_count)
        for i in range(block_count):
            start, end = struct.unpack_from("<qq", raw_blocks, i * 16)
            blocks.append((start, end))
        pos += 16 * block_count
    else:
        block_count = 0
    trailer = read_exact(f, pos, 5)
    flags = trailer[0]
    compression_block_size = struct.unpack_from("<I", trailer, 1)[0]
    pos += 5
    return LocalHeader(
        offset=entry_offset,
        local_offset_field=local_offset_field,
        compressed_size=compressed,
        uncompressed_size=uncompressed,
        method_index=method_index,
        sha1=file_hash,
        block_count=block_count,
        blocks=blocks,
        flags=flags,
        compression_block_size=compression_block_size,
        header_size=pos - entry_offset,
    )


# ---------------------------------------------------------------------------
# Classification helpers
# ---------------------------------------------------------------------------


def classify_area(path: str) -> str:
    if path.startswith("Engine/Config/"):
        return "engine_config"
    if path.startswith("Engine/Content/"):
        return "engine_content"
    if path.startswith("Engine/Plugins/"):
        return "engine_plugins"
    if path.startswith("Engine/"):
        return "engine_root"
    if path.startswith(PROJECT_TOP + "Config/"):
        return "game_config"
    if path.startswith(PROJECT_TOP + "Content/"):
        return "game_content"
    if path.startswith(PROJECT_TOP + "Plugins/"):
        return "game_plugins"
    if path.startswith(PROJECT_TOP):
        return "game_root"
    return "other"


def classify_kind(path: str) -> str:
    lower = path.lower()
    ext = os.path.splitext(lower)[1]
    if ext in (".ufont", ".ttf", ".otf"):
        return "font"
    if ext == ".tps":
        return "font_support"
    if ext == ".ini":
        return "config_ini"
    if ext in (".uproject", ".uplugin", ".upluginmanifest"):
        return "project_descriptor"
    if ext in (".mp4", ".bk2", ".usm", ".webm", ".mov", ".mpg", ".mpeg"):
        return "movie"
    if ext in (".locres", ".locmeta"):
        return "localization"
    if ext in (".res", ".brk", ".dict", ".icu", ".nrm", ".cfu"):
        return "icu_data"
    if ext in (".png", ".svg", ".jpg", ".jpeg", ".tga", ".dds", ".webp"):
        return "image"
    if lower.endswith(".stinfo") or os.path.basename(lower).startswith("globalshadercache"):
        return "shader_cache"
    if lower.endswith("assetregistry.bin"):
        return "asset_registry"
    if path.startswith("Engine/Content/"):
        return "engine_content_other"
    if path.startswith("Engine/Plugins/"):
        return "plugin_descriptor_other"
    if path.startswith("Engine/"):
        return "engine_other"
    if path.startswith(PROJECT_TOP):
        return "game_other"
    return "other"


def top_dir(path: str, depth: int) -> str:
    parts = path.split("/")
    return "/".join(parts[:depth])


# ---------------------------------------------------------------------------
# Main parse entry point
# ---------------------------------------------------------------------------


def parse_pak(pak_path: Path, verify_uncompressed_hashes: bool = True) -> dict:
    if not pak_path.is_file():
        raise FileNotFoundError(f"pak not found: {pak_path}")
    file_size = pak_path.stat().st_size
    validation = ValidationResult()
    pak_sha256 = hashlib.sha256()
    with open(pak_path, "rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            pak_sha256.update(chunk)

    with open(pak_path, "rb") as f:
        footer = parse_footer(f, file_size)
        validation.footer_magic_ok = footer.magic == FOOTER_MAGIC and footer.version == SUPPORTED_PAK_VERSION

        index_data = read_exact(f, footer.index_offset, footer.index_size)
        validation.index_sha1_ok = hashlib.sha1(index_data).digest() == footer.index_hash
        primary = parse_primary_index(index_data, footer.index_offset, footer.index_hash)
        validation.primary_index_parsed_exact = primary.parsed_bytes == len(index_data)

        path_hash = None
        if primary.has_path_hash_index:
            ph_data = read_exact(
                f, primary.path_hash_index_offset, primary.path_hash_index_size
            )
            validation.path_hash_index_sha1_ok = (
                hashlib.sha1(ph_data).digest() == primary.path_hash_index_hash
            )
            path_hash = parse_path_hash_index(
                ph_data, primary.path_hash_index_offset, primary.path_hash_index_hash
            )
            validation.path_hash_index_parsed_exact = path_hash.parsed_bytes == len(ph_data)

        full_dir = None
        if primary.has_full_directory_index:
            fd_data = read_exact(
                f, primary.full_directory_index_offset, primary.full_directory_index_size
            )
            validation.full_directory_index_sha1_ok = (
                hashlib.sha1(fd_data).digest() == primary.full_directory_index_hash
            )
            full_dir = parse_full_directory_index(
                fd_data, primary.full_directory_index_offset, primary.full_directory_index_hash
            )
            validation.full_directory_index_parsed_exact = full_dir.parsed_bytes == len(fd_data)

        if full_dir is None:
            raise PakFormatError("full directory index missing; cannot enumerate entries")

        # Decode every encoded entry and check that offsets tile the blob exactly.
        ordered_offsets = sorted(full_dir.file_offsets.items(), key=lambda kv: kv[1])
        encoded = primary.encoded_entries
        decoded: List[Tuple[str, EncodedEntry]] = []
        cursor = 0
        contiguous = True
        for path, enc_off in ordered_offsets:
            if enc_off != cursor:
                contiguous = False
            entry = decode_encoded_entry(encoded, enc_off)
            if entry.length <= 0:
                raise PakFormatError(f"zero-length encoded entry for {path}")
            decoded.append((path, entry))
            cursor = enc_off + entry.length
        if cursor != len(encoded):
            contiguous = False
        validation.encoded_entries_contiguous = contiguous

        # Path hash index consistency checks.
        if path_hash is not None:
            ph_offsets = {enc_off for _, enc_off in path_hash.hashes}
            dir_offsets = set(full_dir.file_offsets.values())
            validation.path_hash_offsets_match_directory = (
                ph_offsets == dir_offsets and len(path_hash.hashes) == len(dir_offsets)
            )
            validation.collision_map_matches_directory = all(
                full_dir.file_offsets.get(p) == off
                for p, off in path_hash.collision_map.items()
            )

        validation.entries_total = len(decoded)

        entries: List[PakEntry] = []
        for path, enc in decoded:
            data_offset = enc.offset  # provisional; overwritten after local header
            try:
                local = parse_local_header(f, enc.offset, enc, file_size)
            except PakFormatError as exc:
                validation.local_header_mismatches.append(f"{path}: {exc}")
                continue

            header_matches = (
                local.compressed_size == enc.compressed_size
                and local.uncompressed_size == enc.uncompressed_size
                and local.method_index == enc.method_index
                and local.offset == enc.offset
            )
            if header_matches and local.method_index != 0:
                if local.block_count != enc.block_count:
                    header_matches = False
                elif len(local.blocks) != local.block_count:
                    header_matches = False
                elif enc.block_sizes and [e - s for s, e in local.blocks] != enc.block_sizes:
                    header_matches = False
            if header_matches:
                validation.local_headers_matched += 1
            else:
                validation.local_header_mismatches.append(
                    f"{path}: encoded(c={enc.compressed_size},u={enc.uncompressed_size},m={enc.method_index},"
                    f"b={enc.block_count}) != local(c={local.compressed_size},u={local.uncompressed_size},"
                    f"m={local.method_index},b={local.block_count})"
                )

            data_offset = local.offset + local.header_size
            data_end = local.offset + local.header_size + local.compressed_size
            in_bounds = (
                local.offset >= 0
                and local.header_size > 0
                and data_end <= file_size
                and data_end <= footer.index_offset
            )
            if in_bounds:
                validation.offset_bounds_ok += 1
            else:
                validation.offset_bounds_failures.append(
                    f"{path}: offset={local.offset}, header={local.header_size}, "
                    f"compressed={local.compressed_size}, end={data_end}, index={footer.index_offset}"
                )
            if data_end <= footer.index_offset or in_bounds:
                validation.data_in_data_region_ok += 1

            sha1_verified = False
            if local.method_index == 0:
                validation.uncompressed_entries += 1
                if verify_uncompressed_hashes and in_bounds:
                    data = read_exact(f, data_offset, local.compressed_size)
                    actual = hashlib.sha1(data).digest()
                    if actual == local.sha1:
                        validation.uncompressed_sha1_verified += 1
                        sha1_verified = True
                    else:
                        validation.uncompressed_sha1_failures.append(
                            f"{path}: expected {local.sha1.hex()} got {actual.hex()}"
                        )
                if local.block_count == 0 and local.compression_block_size == 0:
                    validation.block_size_field_ok += 1
            else:
                validation.compressed_entries += 1
                compressed_ok = True
                if local.block_count == 0:
                    compressed_ok = False
                else:
                    expected_start = local.header_size
                    expected_end = local.header_size + local.compressed_size
                    for start, end in local.blocks:
                        if start != expected_start or end < start:
                            compressed_ok = False
                            break
                        expected_start = end
                    if expected_start != expected_end:
                        compressed_ok = False
                    if enc.block_sizes and [
                        e - s for s, e in local.blocks
                    ] != enc.block_sizes:
                        compressed_ok = False
                if compressed_ok:
                    validation.compressed_block_tables_ok += 1
                else:
                    validation.compressed_block_failures.append(path)
                expected_block_size = (
                    local.uncompressed_size
                    if local.block_count == 1
                    else 65536 if local.block_count > 1 else None
                )
                if local.compression_block_size == expected_block_size:
                    validation.block_size_field_ok += 1

            entries.append(
                PakEntry(
                    path=path,
                    area=classify_area(path),
                    kind=classify_kind(path),
                    encoded=enc,
                    local=local,
                    compression_method=footer.method_name(local.method_index),
                    data_offset=data_offset,
                    data_end=data_end,
                    sha1_verified=sha1_verified,
                    file_sha1=local.sha1.hex(),
                    file_flags=local.flags,
                )
            )

    # Sort manifest entries by path (stable, human friendly).
    entries.sort(key=lambda e: e.path)

    return {
        "pak_path": str(pak_path),
        "file_size": file_size,
        "pak_sha256": pak_sha256.hexdigest(),
        "footer": footer,
        "primary": primary,
        "path_hash": path_hash,
        "full_dir": full_dir,
        "entries": entries,
        "validation": validation,
    }


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------


def build_sample_checks(pak_path: Path, entries: Sequence[PakEntry], index_offset: int) -> List[dict]:
    """Deterministic sample of offsets re-read from the file for the summary."""
    by_path = {e.path: e for e in entries}
    wanted = [
        "Engine/Config/Base.ini",  # uncompressed at offset 0
        "Engine/Config/BaseCompat.ini",  # Oodle, 1 block
        "Engine/Config/BaseEngine.ini",  # Oodle, 4 blocks
        "Engine/Config/BaseMaterialExpressions.ini",  # Oodle, 2 blocks
        "Engine/Content/EngineFonts/Faces/RobotoBold.ufont",  # Oodle font
        PROJECT_TOP + "Config/DefaultEngine.ini",
        PROJECT_TOP + "PUKEY_GODDESS_SHOT_TRICK.uproject",
    ]
    sample_entries: List[PakEntry] = []
    seen = set()
    for p in wanted:
        if p in by_path and p not in seen:
            sample_entries.append(by_path[p])
            seen.add(p)
    # Add notable extremes and the last directory-index entry.
    if entries:
        sample_entries.append(max(entries, key=lambda e: e.local.uncompressed_size))
        sample_entries.append(max([e for e in entries if e.compression_method != "None"], key=lambda e: e.local.offset, default=entries[0]))
        sample_entries.append(entries[-1])
    result = []
    with open(pak_path, "rb") as f:
        for e in sample_entries:
            if e.path in {r["path"] for r in result}:
                continue
            header = read_exact(f, e.local.offset, e.local.header_size)
            l_off, l_comp, l_uncomp = struct.unpack_from("<qqq", header, 0)
            l_method = struct.unpack_from("<I", header, 24)[0]
            l_sha1 = header[28:48].hex()
            prefix = read_exact(f, e.data_offset, min(16, e.local.compressed_size)).hex()
            rec = {
                "path": e.path,
                "offset": e.local.offset,
                "header_size": e.local.header_size,
                "data_offset": e.data_offset,
                "compressed_size": e.local.compressed_size,
                "uncompressed_size": e.local.uncompressed_size,
                "compression_method": e.compression_method,
                "block_count": e.local.block_count,
                "local_header_matches_index": (
                    l_comp == e.local.compressed_size
                    and l_uncomp == e.local.uncompressed_size
                    and l_method == e.local.method_index
                    and l_sha1 == e.file_sha1
                ),
                "range_within_file": e.data_end <= index_offset,
                "data_end": e.data_end,
                "sha1_verified_uncompressed": e.sha1_verified,
                "data_prefix_16_hex": prefix,
                "first_block_range": list(e.local.blocks[0]) if e.local.blocks else None,
            }
            result.append(rec)
    return result


def build_summary(parsed: dict, sample_checks: List[dict], repo_root: Path) -> dict:
    footer: Footer = parsed["footer"]
    primary: PrimaryIndex = parsed["primary"]
    path_hash: Optional[PathHashIndex] = parsed["path_hash"]
    full_dir: FullDirectoryIndex = parsed["full_dir"]
    entries: List[PakEntry] = parsed["entries"]
    validation: ValidationResult = parsed["validation"]

    total_compressed = sum(e.local.compressed_size for e in entries)
    total_uncompressed = sum(e.local.uncompressed_size for e in entries)
    total_header_bytes = sum(e.local.header_size for e in entries)

    compression = defaultdict(lambda: {"entries": 0, "compressed_bytes": 0, "uncompressed_bytes": 0})
    for e in entries:
        rec = compression[e.compression_method]
        rec["entries"] += 1
        rec["compressed_bytes"] += e.local.compressed_size
        rec["uncompressed_bytes"] += e.local.uncompressed_size

    ext_stats = defaultdict(lambda: {"entries": 0, "compressed_bytes": 0, "uncompressed_bytes": 0})
    for e in entries:
        ext = os.path.splitext(e.path)[1].lower() or "(none)"
        rec = ext_stats[ext]
        rec["entries"] += 1
        rec["compressed_bytes"] += e.local.compressed_size
        rec["uncompressed_bytes"] += e.local.uncompressed_size

    area_stats = defaultdict(lambda: {"entries": 0, "compressed_bytes": 0, "uncompressed_bytes": 0})
    for e in entries:
        rec = area_stats[e.area]
        rec["entries"] += 1
        rec["compressed_bytes"] += e.local.compressed_size
        rec["uncompressed_bytes"] += e.local.uncompressed_size

    kind_stats = defaultdict(lambda: {"entries": 0, "compressed_bytes": 0, "uncompressed_bytes": 0})
    for e in entries:
        rec = kind_stats[e.kind]
        rec["entries"] += 1
        rec["compressed_bytes"] += e.local.compressed_size
        rec["uncompressed_bytes"] += e.local.uncompressed_size

    top1 = defaultdict(lambda: {"entries": 0, "uncompressed_bytes": 0})
    top2 = defaultdict(lambda: {"entries": 0, "uncompressed_bytes": 0})
    top3 = defaultdict(lambda: {"entries": 0, "uncompressed_bytes": 0})
    for e in entries:
        for bucket, depth in ((top1, 1), (top2, 2), (top3, 3)):
            key = top_dir(e.path, depth)
            bucket[key]["entries"] += 1
            bucket[key]["uncompressed_bytes"] += e.local.uncompressed_size

    def sorted_stats(d: dict) -> dict:
        return dict(sorted(d.items(), key=lambda kv: (-kv[1]["uncompressed_bytes"], kv[0])))

    pak_path_obj = Path(parsed["pak_path"]).resolve()
    rel_pak = pak_path_obj.name
    cache_root = Path(os.environ.get("DGPS4_CACHE_ROOT", r"C:\dgps4-cache\original"))
    for base in (cache_root, repo_root):
        try:
            rel_pak = pak_path_obj.relative_to(base.resolve()).as_posix()
            break
        except ValueError:
            continue

    summary = {
        "schema": "drunken-goddess-pak-summary-v1",
        "source": {
            "file": rel_pak,
            "size_bytes": parsed["file_size"],
            "sha256": parsed["pak_sha256"],
        },
        "footer": {
            "magic": f"0x{footer.magic:08X}",
            "version": footer.version,
            "footer_offset": footer.footer_offset,
            "footer_offset_hex": hex(footer.footer_offset),
            "footer_size": footer.footer_size,
            "footer_layout": "magic u32, version i32, index_offset i64, index_size i64, index_sha1[20], compression_method_names[5][32]; no encrypted-index byte/key-guid in this v12 footer",
            "index_offset": footer.index_offset,
            "index_offset_hex": hex(footer.index_offset),
            "index_size": footer.index_size,
            "index_sha1": footer.index_hash.hex(),
            "compression_method_slots": footer.compression_method_names,
            "compression_methods_nonempty": footer.compression_methods,
        },
        "primary_index": {
            "offset": primary.offset,
            "size": primary.size,
            "sha1": primary.sha1.hex(),
            "sha1_verified": validation.index_sha1_ok,
            "mount_point": primary.mount_point,
            "num_entries": primary.num_entries,
            "path_hash_seed": f"0x{primary.path_hash_seed:016x}",
            "has_path_hash_index": primary.has_path_hash_index,
            "path_hash_index": {
                "offset": primary.path_hash_index_offset,
                "size": primary.path_hash_index_size,
                "sha1": primary.path_hash_index_hash.hex(),
                "hash_entries": path_hash.num_entries if path_hash else 0,
                "collision_map_dirs": path_hash.collision_dirs_count if path_hash else 0,
                "collision_map_files": path_hash.collision_files_count if path_hash else 0,
            },
            "has_full_directory_index": primary.has_full_directory_index,
            "full_directory_index": {
                "offset": primary.full_directory_index_offset,
                "size": primary.full_directory_index_size,
                "sha1": primary.full_directory_index_hash.hex(),
                "directories": full_dir.num_dirs,
                "files": full_dir.num_files,
            },
            "encoded_entries_offset_in_index": primary.encoded_entries_offset,
            "encoded_entries_size": primary.encoded_entries_size,
            "files_array_count": primary.files_array_count,
            "primary_index_bytes_parsed": primary.parsed_bytes,
        },
        "entries": {
            "total": len(entries),
            "total_compressed_bytes": total_compressed,
            "total_uncompressed_bytes": total_uncompressed,
            "total_local_header_bytes": total_header_bytes,
            "compression_ratio_percent": round(
                100.0 * total_compressed / total_uncompressed, 3
            ) if total_uncompressed else None,
            "uncompressed_entries": sum(1 for e in entries if e.local.method_index == 0),
            "compressed_entries": sum(1 for e in entries if e.local.method_index != 0),
        },
        "compression": dict(sorted(compression.items())),
        "areas": sorted_stats(area_stats),
        "kinds": sorted_stats(kind_stats),
        "extensions": sorted_stats(ext_stats),
        "top_level_directories": dict(sorted(top1.items(), key=lambda kv: -kv[1]["uncompressed_bytes"])),
        "second_level_directories": dict(sorted(top2.items(), key=lambda kv: -kv[1]["uncompressed_bytes"])),
        "third_level_directories": dict(sorted(top3.items(), key=lambda kv: -kv[1]["uncompressed_bytes"])[:40]),
        "validation": validation.to_dict(),
        "sample_validated_offsets": sample_checks,
    }
    return summary


def build_categories(entries: Sequence[PakEntry]) -> dict:
    def item(e: PakEntry) -> dict:
        return {
            "path": e.path,
            "offset": e.local.offset,
            "data_offset": e.data_offset,
            "compressed_size": e.local.compressed_size,
            "uncompressed_size": e.local.uncompressed_size,
            "compression_method": e.compression_method,
            "sha1": e.file_sha1,
        }

    def collect(pred) -> List[dict]:
        return [item(e) for e in entries if pred(e)]

    categories = {
        "schema": "drunken-goddess-pak-categories-v1",
        "note": "Derived from pak directory index paths; full bytes remain only in the original pak / cache.",
        "fonts_ufont": collect(lambda e: e.path.lower().endswith(".ufont")),
        "fonts_ttf": collect(lambda e: e.path.lower().endswith(".ttf")),
        "fonts_otf": collect(lambda e: e.path.lower().endswith(".otf")),
        "font_support_tps": collect(lambda e: e.kind == "font_support"),
        "configs_ini": collect(lambda e: e.kind == "config_ini"),
        "configs_ini_engine": collect(lambda e: e.kind == "config_ini" and e.area.startswith("engine")),
        "configs_ini_game": collect(lambda e: e.kind == "config_ini" and (e.area.startswith("game") or e.area == "game_plugins")),
        "configs_ini_plugins": collect(lambda e: e.kind == "config_ini" and e.area.endswith("plugins")),
        "movies": collect(lambda e: e.kind == "movie"),
        "localization": collect(lambda e: e.kind == "localization"),
        "icu_data": collect(lambda e: e.kind == "icu_data"),
        "project_descriptors": collect(lambda e: e.kind == "project_descriptor"),
        "shader_cache": collect(lambda e: e.kind == "shader_cache"),
        "asset_registry": collect(lambda e: e.kind == "asset_registry"),
        "images": collect(lambda e: e.kind == "image"),
        "game_content_non_movie_non_font": collect(
            lambda e: e.area == "game_content" and e.kind not in ("movie", "font")
        ),
        "game_root": collect(lambda e: e.area == "game_root"),
        "game_config": collect(lambda e: e.area == "game_config"),
        "game_plugins": collect(lambda e: e.area == "game_plugins"),
        "engine_config": collect(lambda e: e.area == "engine_config"),
        "engine_content_other": collect(
            lambda e: e.area == "engine_content" and e.kind not in ("font", "localization", "icu_data", "image", "font_support")
        ),
        "engine_plugins": collect(lambda e: e.area == "engine_plugins"),
    }
    # Add counts summary for convenience.
    counts = {k: len(v) for k, v in categories.items() if isinstance(v, list)}
    categories["counts"] = counts
    return categories


def write_outputs(parsed: dict, summary: dict, categories: dict, out_dir: Path, repo_root: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    footer: Footer = parsed["footer"]
    primary: PrimaryIndex = parsed["primary"]
    entries: List[PakEntry] = parsed["entries"]

    manifest = {
        "schema": "drunken-goddess-pak-manifest-v1",
        "pak": {
            "name": Path(parsed["pak_path"]).name,
            "size_bytes": parsed["file_size"],
            "sha256": parsed["pak_sha256"],
        },
        "footer": {
            "magic": f"0x{footer.magic:08X}",
            "version": footer.version,
            "footer_offset": footer.footer_offset,
            "footer_size": footer.footer_size,
            "index_offset": footer.index_offset,
            "index_size": footer.index_size,
            "index_sha1": footer.index_hash.hex(),
            "compression_methods": footer.compression_methods,
            "compression_method_slots": footer.compression_method_names,
        },
        "index": {
            "mount_point": primary.mount_point,
            "entry_count": len(entries),
            "path_hash_seed": f"0x{primary.path_hash_seed:016x}",
            "path_hash_index_offset": primary.path_hash_index_offset,
            "path_hash_index_size": primary.path_hash_index_size,
            "full_directory_index_offset": primary.full_directory_index_offset,
            "full_directory_index_size": primary.full_directory_index_size,
            "encoded_entries_size": primary.encoded_entries_size,
        },
        "entry_fields": {
            "path": "path relative to mount_point as stored in full directory index",
            "offset": "absolute byte offset of the local FPakEntry header in the pak",
            "header_size": "local header length; file data starts at offset + header_size",
            "data_offset": "absolute byte offset of stored (compressed or plain) data",
            "compressed_size": "stored data bytes",
            "uncompressed_size": "logical file size",
            "compression_method": "None or compression slot name (Oodle)",
            "compression_method_index": "0=None, 1=first footer compression method (Oodle)",
            "sha1": "SHA-1 of the uncompressed file, stored in local FPakEntry header",
            "flags": "local FPakEntry trailer flags byte (0 = unencrypted/normal in this pak)",
            "block_count": "number of compressed blocks (0 for uncompressed)",
            "compression_block_size": "local trailer block size (0 uncompressed; uncompressed size for single-block; 65536 for multi-block)",
            "sha1_verified": "true when data was uncompressed and its SHA-1 was recomputed and matched; false for Oodle entries (not independently verified here, not a mismatch)",
        },
        "entries": [e.manifest_dict() for e in entries],
    }

    manifest_path = out_dir / "pak_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    (out_dir / "pak_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "pak_categories.json").write_text(
        json.dumps(categories, indent=2) + "\n", encoding="utf-8"
    )

    tsv_path = out_dir / "pak_entries.tsv"
    columns = [
        "path",
        "area",
        "kind",
        "compressed_size",
        "uncompressed_size",
        "compression_method",
        "compression_method_index",
        "offset",
        "header_size",
        "data_offset",
        "block_count",
        "compression_block_size",
        "flags",
        "sha1",
        "sha1_verified",
    ]
    with open(tsv_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(columns) + "\n")
        for e in entries:
            row = [
                e.path,
                e.area,
                e.kind,
                str(e.local.compressed_size),
                str(e.local.uncompressed_size),
                e.compression_method,
                str(e.local.method_index),
                str(e.local.offset),
                str(e.local.header_size),
                str(e.data_offset),
                str(e.local.block_count),
                str(e.local.compression_block_size),
                str(e.file_flags),
                e.file_sha1,
                "true" if e.sha1_verified else "false",
            ]
            f.write("\t".join(row) + "\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def print_list(entries: Sequence[PakEntry]) -> None:
    print(f"{'uncompressed':>12} {'compressed':>12} {'method':<6} {'offset':>10}  path")
    for e in sorted(entries, key=lambda x: x.path):
        print(
            f"{e.local.uncompressed_size:12d} {e.local.compressed_size:12d} "
            f"{e.compression_method:<6} {e.local.offset:10d}  {e.path}"
        )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pak", type=Path, default=DEFAULT_PAK, help="path to the UE5 .pak file")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="output directory for manifests")
    parser.add_argument("--no-write", action="store_true", help="parse and validate without writing analysis files")
    parser.add_argument("--no-hash", action="store_true", help="skip SHA-1 verification of uncompressed file data")
    parser.add_argument("--list", action="store_true", help="print all entries with sizes")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parents[2]
    pak_path = args.pak if args.pak.is_absolute() else (Path.cwd() / args.pak)
    out_dir = args.out_dir if args.out_dir.is_absolute() else (repo_root / args.out_dir)

    parsed = parse_pak(pak_path, verify_uncompressed_hashes=not args.no_hash)
    sample_checks = build_sample_checks(
        pak_path, parsed["entries"], parsed["footer"].index_offset
    )
    summary = build_summary(parsed, sample_checks, repo_root)
    categories = build_categories(parsed["entries"])

    if args.list:
        print_list(parsed["entries"])
    if not args.no_write:
        write_outputs(parsed, summary, categories, out_dir, repo_root)

    v: ValidationResult = parsed["validation"]
    if not args.quiet:
        f: Footer = parsed["footer"]
        p: PrimaryIndex = parsed["primary"]
        print(f"pak: {pak_path}")
        print(f"size: {parsed['file_size']} bytes  sha256: {parsed['pak_sha256']}")
        print(
            f"footer: magic=0x{f.magic:08X} version={f.version} offset={f.footer_offset} ({hex(f.footer_offset)}) size={f.footer_size}"
        )
        print(
            f"index: offset={f.index_offset} ({hex(f.index_offset)}) size={f.index_size} sha1={f.index_hash.hex()} sha1_ok={v.index_sha1_ok}"
        )
        print(
            f"mount_point={p.mount_point!r} entries={p.num_entries} "
            f"path_hash_index={p.path_hash_index_offset}+{p.path_hash_index_size} "
            f"full_directory_index={p.full_directory_index_offset}+{p.full_directory_index_size} "
            f"encoded_entries_size={p.encoded_entries_size}"
        )
        print(
            f"compression_methods={f.compression_methods} "
            f"compressed_entries={v.compressed_entries} uncompressed_entries={v.uncompressed_entries}"
        )
        print(
            f"totals: compressed={summary['entries']['total_compressed_bytes']} "
            f"uncompressed={summary['entries']['total_uncompressed_bytes']} "
            f"ratio={summary['entries']['compression_ratio_percent']}%"
        )
        print(
            f"validation: ok={v.ok} local_headers={v.local_headers_matched}/{v.entries_total} "
            f"bounds={v.offset_bounds_ok}/{v.entries_total} "
            f"uncompressed_sha1={v.uncompressed_sha1_verified}/{v.uncompressed_entries} "
            f"compressed_blocks={v.compressed_block_tables_ok}/{v.compressed_entries} "
            f"block_size_field_ok={v.block_size_field_ok}/{v.entries_total}"
        )
        if not args.no_write:
            print(f"wrote: {out_dir / 'pak_manifest.json'}")
            print(f"wrote: {out_dir / 'pak_summary.json'}")
            print(f"wrote: {out_dir / 'pak_categories.json'}")
            print(f"wrote: {out_dir / 'pak_entries.tsv'}")
    return 0 if v.ok else 2


if __name__ == "__main__":
    sys.exit(main())
