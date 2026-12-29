#!/usr/bin/env python3
"""dgpack.py - packer, lister and verifier for the .dgpack converted asset format.

Format specification:
  docs/formats/converted_assets.md   (normative, includes PS4 rationale and registry)
  docs/formats/dgpack.md             (reader-focused wire-format reference)

Design goals: deterministic output, little-endian tables, per-chunk bounds and
checksums, 4 KiB (or larger) aligned independently decompressible chunks, and
zero dependency beyond the Python 3 standard library.

Subcommands:
  pack    --manifest M.json --out OUT.dgpack [--chunk-size N] [--align N] [--codec store|zlib]
  list    PACK [--json] [--chunks]
  verify  PACK [--json]
  extract PACK --out DIR [--path LOGICAL_PATH ...]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
import tempfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Format constants (must match docs/formats/converted_assets.md exactly)
# ---------------------------------------------------------------------------

MAGIC = b"DGPK"
MAGIC_U32 = 0x4B504744  # little-endian u32 of b"DGPK"
VERSION_MAJOR = 1
VERSION_MINOR = 0

HEADER_SIZE = 64
ASSET_RECORD_SIZE = 80
CHUNK_RECORD_SIZE = 32

DEFAULT_CHUNK_SIZE = 256 * 1024  # 262144 bytes
MIN_CHUNK_SIZE = 4096
MAX_CHUNK_SIZE = 16 * 1024 * 1024

DEFAULT_ALIGNMENT = 4096
MIN_ALIGNMENT = 4096
MAX_ALIGNMENT = 1024 * 1024

MAX_PATH_BYTES = 1024
MAX_LOAD_ALIGN = 2 * 1024 * 1024
MAX_LOAD_ALIGN_LOG2 = 21
MAX_ASSETS = 1_000_000
MAX_CHUNKS = 64_000_000

DEFAULT_LOAD_ALIGN = 4096

# Header flags (bit0 = SHA-256 asset digests present; required in v1.0)
HEADER_FLAG_SHA256 = 0x0001

# Asset flags
ASSET_FLAG_HAS_SHA256 = 0x0001
ASSET_FLAG_PREFETCH = 0x0002
ASSET_FLAG_STREAM = 0x0004
ASSET_FLAG_MASK = ASSET_FLAG_HAS_SHA256 | ASSET_FLAG_PREFETCH | ASSET_FLAG_STREAM

MANIFEST_FLAG_NAMES = {
    "prefetch": ASSET_FLAG_PREFETCH,
    "stream": ASSET_FLAG_STREAM,
}

# Codec IDs
CODEC_STORE = 0
CODEC_ZLIB = 1
CODEC_NAMES = {CODEC_STORE: "store", CODEC_ZLIB: "zlib"}
CODEC_BY_NAME = {"store": CODEC_STORE, "zlib": CODEC_ZLIB}

# Asset type registry (v1.0). 0x0002..0x7FFF reserved for future registered
# types; 0x8000..0xFFFF is the project/extension range.
TYPE_BINARY = 0x0000
TYPE_TEXT = 0x0001
TYPE_TEXTURE = 0x0010
TYPE_TEXTURE_ATLAS = 0x0011
TYPE_AUDIO = 0x0020
TYPE_VIDEO_REF = 0x0030
TYPE_DATA_TABLE = 0x0040
TYPE_LOCALIZATION = 0x0050
TYPE_FONT = 0x0060
TYPE_FONT_ATLAS = 0x0061
TYPE_UI_LAYOUT = 0x0070
TYPE_SHADER = 0x0080

TYPE_NAMES: Dict[str, int] = {
    "binary": TYPE_BINARY,
    "text": TYPE_TEXT,
    "texture": TYPE_TEXTURE,
    "texture_atlas": TYPE_TEXTURE_ATLAS,
    "audio": TYPE_AUDIO,
    "video_ref": TYPE_VIDEO_REF,
    "data_table": TYPE_DATA_TABLE,
    "localization": TYPE_LOCALIZATION,
    "font": TYPE_FONT,
    "font_atlas": TYPE_FONT_ATLAS,
    "ui_layout": TYPE_UI_LAYOUT,
    "shader": TYPE_SHADER,
}
TYPE_NAME_BY_ID: Dict[int, str] = {v: k for k, v in TYPE_NAMES.items()}
EXTENSION_TYPE_MIN = 0x8000

# struct formats
HEADER_STRUCT = struct.Struct("<4sHHIIIIIIQQQII")
ASSET_STRUCT = struct.Struct("<IIHHHHIIQQII32s")
CHUNK_STRUCT = struct.Struct("<QIIIHHII")

assert HEADER_STRUCT.size == HEADER_SIZE
assert ASSET_STRUCT.size == ASSET_RECORD_SIZE
assert CHUNK_STRUCT.size == CHUNK_RECORD_SIZE

MANIFEST_FORMAT_ID = "dgpack-manifest/1"
HEADER_INDEX_CRC_OFFSET = 60  # 0x3C


class DgpackError(Exception):
    """Raised for malformed manifests, packs, or verification failures."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def is_power_of_two(value: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0 and (value & (value - 1)) == 0


def align_up(value: int, alignment: int) -> int:
    return (value + alignment - 1) & ~(alignment - 1)


def crc32(data: bytes, value: int = 0) -> int:
    return zlib.crc32(data, value) & 0xFFFFFFFF


def validate_chunk_size(value: int, what: str = "chunk_size") -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise DgpackError(f"{what} must be an integer, got {type(value).__name__}")
    if not is_power_of_two(value) or value < MIN_CHUNK_SIZE or value > MAX_CHUNK_SIZE:
        raise DgpackError(
            f"{what} must be a power of two in [{MIN_CHUNK_SIZE}, {MAX_CHUNK_SIZE}], got {value}"
        )
    return value


def validate_alignment(value: int, what: str = "alignment") -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise DgpackError(f"{what} must be an integer, got {type(value).__name__}")
    if not is_power_of_two(value) or value < MIN_ALIGNMENT or value > MAX_ALIGNMENT:
        raise DgpackError(
            f"{what} must be a power of two in [{MIN_ALIGNMENT}, {MAX_ALIGNMENT}], got {value}"
        )
    return value


def validate_load_align(value: int, what: str = "load_align") -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise DgpackError(f"{what} must be an integer, got {type(value).__name__}")
    if not is_power_of_two(value) or value < 1 or value > MAX_LOAD_ALIGN:
        raise DgpackError(
            f"{what} must be a power of two in [1, {MAX_LOAD_ALIGN}], got {value}"
        )
    return value


def validate_codec(value) -> int:
    if isinstance(value, str):
        key = value.strip().lower()
        if key in CODEC_BY_NAME:
            return CODEC_BY_NAME[key]
        raise DgpackError(f"unknown codec {value!r}; expected one of {sorted(CODEC_BY_NAME)}")
    if isinstance(value, int) and not isinstance(value, bool) and value in CODEC_NAMES:
        return value
    raise DgpackError(f"invalid codec {value!r}; expected 'store' or 'zlib'")


def parse_type_id(value) -> int:
    if isinstance(value, bool):
        raise DgpackError("asset type must be a name or integer ID, not bool")
    if isinstance(value, int):
        if value in TYPE_NAME_BY_ID or EXTENSION_TYPE_MIN <= value <= 0xFFFF:
            return value
        raise DgpackError(
            f"type ID 0x{value:04X} is not registered; use a named type or 0x8000..0xFFFF extension range"
        )
    if isinstance(value, str):
        key = value.strip().lower()
        if key in TYPE_NAMES:
            return TYPE_NAMES[key]
        raise DgpackError(f"unknown asset type {value!r}; expected numeric ID or one of {sorted(TYPE_NAMES)}")
    raise DgpackError(f"invalid asset type {value!r}")


def type_name(type_id: int) -> str:
    return TYPE_NAME_BY_ID.get(type_id, f"ext_0x{type_id:04X}")


def is_valid_type_id(type_id: int) -> bool:
    return type_id in TYPE_NAME_BY_ID or EXTENSION_TYPE_MIN <= type_id <= 0xFFFF


_WINDOWS_RESERVED_NAMES = (
    {"con", "prn", "aux", "nul"}
    | {f"com{i}" for i in range(1, 10)}
    | {f"lpt{i}" for i in range(1, 10)}
)


def validate_logical_path(path: str) -> bytes:
    """Validate a logical asset path and return its UTF-8 bytes.

    Paths are case-sensitive, slash-separated, relative, and portable to
    Windows/Linux extraction: no leading/trailing '/', no empty/'.'/'..'
    segments, no backslashes, no control characters, none of <>:"|?*, and no
    Windows reserved device names. Maximum 1024 UTF-8 bytes.
    """
    if not isinstance(path, str) or not path:
        raise DgpackError("asset path must be a non-empty string")
    try:
        raw = path.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise DgpackError(f"asset path is not valid Unicode: {exc}") from exc
    if len(raw) > MAX_PATH_BYTES:
        raise DgpackError(f"asset path exceeds {MAX_PATH_BYTES} UTF-8 bytes: {path[:40]!r}...")
    if path.startswith("/") or path.endswith("/"):
        raise DgpackError(f"asset path must not start or end with '/': {path!r}")
    if "\\" in path:
        raise DgpackError(f"asset path must use '/' separators, not backslash: {path!r}")
    bad_chars = set('<>:"|?*')
    for ch in path:
        if ord(ch) < 0x20 or ord(ch) == 0x7F:
            raise DgpackError(f"asset path contains control character: {path!r}")
        if ch in bad_chars:
            raise DgpackError(f"asset path contains non-portable character {ch!r}: {path!r}")
    segments = path.split("/")
    for seg in segments:
        if seg in ("", ".", ".."):
            raise DgpackError(f"asset path contains empty, '.' or '..' segment: {path!r}")
        if seg.endswith(".") or seg.endswith(" "):
            raise DgpackError(f"asset path segment must not end with '.' or space: {path!r}")
        stem = seg.split(".", 1)[0].lower()
        if stem in _WINDOWS_RESERVED_NAMES:
            raise DgpackError(f"asset path uses reserved device name {seg!r}: {path!r}")
    return raw


def flag_names(flags: int) -> List[str]:
    names = []
    if flags & ASSET_FLAG_HAS_SHA256:
        names.append("has_sha256")
    if flags & ASSET_FLAG_PREFETCH:
        names.append("prefetch")
    if flags & ASSET_FLAG_STREAM:
        names.append("stream")
    return names


def parse_manifest_flags(value) -> int:
    if value is None:
        return 0
    if not isinstance(value, list):
        raise DgpackError("asset flags must be a list of strings")
    bits = 0
    seen = set()
    for item in value:
        if not isinstance(item, str):
            raise DgpackError(f"asset flag must be a string, got {item!r}")
        key = item.strip().lower()
        if key not in MANIFEST_FLAG_NAMES:
            raise DgpackError(
                f"unknown asset flag {item!r}; expected subset of {sorted(MANIFEST_FLAG_NAMES)}"
            )
        if key in seen:
            raise DgpackError(f"duplicate asset flag {key!r}")
        seen.add(key)
        bits |= MANIFEST_FLAG_NAMES[key]
    return bits


def decode_zlib_chunk(data: bytes, expected_size: int) -> bytes:
    """Decompress one zlib chunk with an explicit output-size bound."""
    obj = zlib.decompressobj()
    try:
        out = obj.decompress(data, expected_size + 1)
    except zlib.error as exc:
        raise DgpackError(f"zlib decompression failed: {exc}") from exc
    if len(out) > expected_size:
        raise DgpackError(
            f"zlib chunk expands beyond declared uncompressed_size {expected_size}"
        )
    if obj.unconsumed_tail:
        raise DgpackError("zlib chunk has unconsumed compressed data (size mismatch)")
    try:
        out += obj.flush()
    except zlib.error as exc:
        raise DgpackError(f"zlib flush failed: {exc}") from exc
    if not obj.eof:
        raise DgpackError("zlib stream is truncated (missing end-of-stream marker)")
    if obj.unused_data:
        raise DgpackError(f"zlib chunk has {len(obj.unused_data)} trailing bytes")
    if len(out) != expected_size:
        raise DgpackError(
            f"zlib chunk decompressed to {len(out)} bytes, expected {expected_size}"
        )
    return out


# ---------------------------------------------------------------------------
# Manifest model
# ---------------------------------------------------------------------------


@dataclass
class ManifestAsset:
    path: str
    path_bytes: bytes
    type_id: int
    codec: int
    user_flags: int
    load_align_log2: int
    size: int
    source_file: Optional[Path] = None
    inline_bytes: Optional[bytes] = None


@dataclass
class Manifest:
    chunk_size: int
    alignment: int
    default_codec: int
    assets: List[ManifestAsset]
    manifest_path: Path
    source_dir: Path


def _expect_keys(obj: dict, allowed: Iterable[str], where: str) -> None:
    allowed_set = set(allowed)
    unknown = sorted(set(obj) - allowed_set)
    if unknown:
        raise DgpackError(f"unknown key(s) in {where}: {', '.join(unknown)}")


def load_manifest(
    manifest_path: Path,
    *,
    chunk_size_override: Optional[int] = None,
    alignment_override: Optional[int] = None,
    codec_override: Optional[int] = None,
) -> Manifest:
    manifest_path = Path(manifest_path)
    try:
        text = manifest_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DgpackError(f"cannot read manifest {manifest_path}: {exc}") from exc
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DgpackError(f"manifest {manifest_path} is not valid JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise DgpackError("manifest root must be a JSON object")
    _expect_keys(
        doc,
        ("format", "description", "chunk_size", "alignment", "codec", "assets"),
        "manifest root",
    )
    if "format" in doc and doc["format"] != MANIFEST_FORMAT_ID:
        raise DgpackError(
            f"unsupported manifest format {doc['format']!r}; expected {MANIFEST_FORMAT_ID!r}"
        )
    if "description" in doc and not isinstance(doc["description"], str):
        raise DgpackError("manifest description must be a string")

    chunk_size = (
        validate_chunk_size(doc["chunk_size"], "manifest chunk_size")
        if "chunk_size" in doc
        else DEFAULT_CHUNK_SIZE
    )
    alignment = (
        validate_alignment(doc["alignment"], "manifest alignment")
        if "alignment" in doc
        else DEFAULT_ALIGNMENT
    )
    default_codec = (
        validate_codec(doc["codec"]) if "codec" in doc else CODEC_ZLIB
    )
    if chunk_size_override is not None:
        chunk_size = validate_chunk_size(chunk_size_override, "--chunk-size")
    if alignment_override is not None:
        alignment = validate_alignment(alignment_override, "--align")
    if codec_override is not None:
        default_codec = validate_codec(codec_override)

    if "assets" not in doc:
        raise DgpackError("manifest is missing required 'assets' array")
    raw_assets = doc["assets"]
    if not isinstance(raw_assets, list):
        raise DgpackError("manifest 'assets' must be an array")
    if len(raw_assets) > MAX_ASSETS:
        raise DgpackError(f"manifest has {len(raw_assets)} assets, limit is {MAX_ASSETS}")

    source_dir = manifest_path.resolve().parent
    assets: List[ManifestAsset] = []
    seen_paths = set()
    total_chunks = 0

    for index, entry in enumerate(raw_assets):
        where = f"assets[{index}]"
        if not isinstance(entry, dict):
            raise DgpackError(f"{where} must be an object")
        _expect_keys(
            entry,
            ("path", "type", "file", "text", "codec", "flags", "load_align", "comment"),
            where,
        )
        if "comment" in entry and not isinstance(entry["comment"], str):
            raise DgpackError(f"{where}.comment must be a string")
        if "path" not in entry:
            raise DgpackError(f"{where} is missing 'path'")
        path = entry["path"]
        path_bytes = validate_logical_path(path)
        if path in seen_paths:
            raise DgpackError(f"duplicate asset path in manifest: {path!r}")
        seen_paths.add(path)
        if "type" not in entry:
            raise DgpackError(f"{where} ({path}) is missing 'type'")
        type_id = parse_type_id(entry["type"])

        has_file = "file" in entry
        has_text = "text" in entry
        if has_file == has_text:
            raise DgpackError(f"{where} ({path}) must specify exactly one of 'file' or 'text'")
        source_file: Optional[Path] = None
        inline_bytes: Optional[bytes] = None
        if has_file:
            raw_file = entry["file"]
            if not isinstance(raw_file, str) or not raw_file:
                raise DgpackError(f"{where}.file must be a non-empty string")
            candidate = Path(raw_file)
            if not candidate.is_absolute():
                candidate = source_dir / candidate
            candidate = candidate.resolve()
            if not candidate.exists():
                raise DgpackError(f"{where}.file does not exist: {candidate}")
            if not candidate.is_file():
                raise DgpackError(f"{where}.file is not a regular file: {candidate}")
            try:
                size = candidate.stat().st_size
            except OSError as exc:
                raise DgpackError(f"cannot stat {candidate}: {exc}") from exc
            source_file = candidate
        else:
            text_value = entry["text"]
            if not isinstance(text_value, str):
                raise DgpackError(f"{where}.text must be a string")
            inline_bytes = text_value.encode("utf-8")
            size = len(inline_bytes)

        if "codec" in entry:
            codec = validate_codec(entry["codec"])
        else:
            codec = default_codec
        if codec_override is not None:
            codec = validate_codec(codec_override)
        user_flags = parse_manifest_flags(entry.get("flags"))
        load_align = (
            validate_load_align(entry["load_align"], f"{where}.load_align")
            if "load_align" in entry
            else DEFAULT_LOAD_ALIGN
        )
        expected_chunks = (size + chunk_size - 1) // chunk_size if size > 0 else 0
        total_chunks += expected_chunks
        if total_chunks > MAX_CHUNKS:
            raise DgpackError(f"manifest requires {total_chunks} chunks, limit is {MAX_CHUNKS}")
        assets.append(
            ManifestAsset(
                path=path,
                path_bytes=path_bytes,
                type_id=type_id,
                codec=codec,
                user_flags=user_flags,
                load_align_log2=load_align.bit_length() - 1,
                size=size,
                source_file=source_file,
                inline_bytes=inline_bytes,
            )
        )

    # Canonical ordering: ascending UTF-8 byte order, so output is deterministic
    # regardless of manifest order or filesystem enumeration order.
    assets.sort(key=lambda a: a.path_bytes)
    for previous, current in zip(assets, assets[1:]):
        if current.path_bytes.startswith(previous.path_bytes + b"/"):
            raise DgpackError(
                f"asset path {current.path!r} conflicts with file path {previous.path!r} "
                "(a path cannot be both a file and a directory)"
            )
    return Manifest(
        chunk_size=chunk_size,
        alignment=alignment,
        default_codec=default_codec,
        assets=assets,
        manifest_path=manifest_path,
        source_dir=source_dir,
    )


# ---------------------------------------------------------------------------
# Packing
# ---------------------------------------------------------------------------


@dataclass
class PackedAssetInfo:
    path: str
    type_id: int
    codec: int
    flags: int
    load_align_log2: int
    first_chunk: int
    chunk_count: int
    logical_size: int
    stored_size: int
    content_crc32: int
    content_sha256: bytes


def _read_exact(fh, count: int, source: Path) -> bytes:
    chunks = []
    remaining = count
    while remaining > 0:
        piece = fh.read(remaining)
        if not piece:
            raise DgpackError(
                f"source file shrank during packing: {source} (needed {count} bytes, got {count - remaining})"
            )
        chunks.append(piece)
        remaining -= len(piece)
    return b"".join(chunks)


def _write_padding(fh, offset: int, alignment: int) -> int:
    remainder = offset % alignment
    if remainder:
        pad = alignment - remainder
        fh.write(b"\x00" * pad)
        offset += pad
    return offset


def _pack_asset_chunks(
    fh,
    source_file: Optional[Path],
    inline_bytes: Optional[bytes],
    size: int,
    chunk_size: int,
    codec: int,
    alignment: int,
    start_offset: int,
    first_chunk: int,
) -> Tuple[List[Tuple[int, int, int, int, int, int, int, int]], PackedAssetInfo, int]:
    """Write one asset's chunks; return (chunk records tuple list, asset info, end offset).

    Chunk tuple: (file_offset, stored_size, uncompressed_size, stored_crc32,
                  codec, flags, uncompressed_crc32, reserved0)
    Caller must have positioned the file at start_offset (aligned).
    """
    expected_chunks = (size + chunk_size - 1) // chunk_size if size > 0 else 0
    current_offset = start_offset
    offset = 0
    chunk_records: List[Tuple[int, int, int, int, int, int, int, int]] = []
    asset_crc = 0
    hasher = hashlib.sha256()
    stored_total = 0

    if inline_bytes is not None:
        payload = inline_bytes
        for _ in range(expected_chunks):
            data = payload[offset : offset + chunk_size]
            offset += len(data)
            current_offset, rec = _emit_chunk(
                fh, data, current_offset, alignment, codec
            )
            chunk_records.append(rec)
            asset_crc = zlib.crc32(data, asset_crc) & 0xFFFFFFFF
            hasher.update(data)
            stored_total += rec[1]
    else:
        assert source_file is not None
        try:
            with open(source_file, "rb") as src:
                for _ in range(expected_chunks):
                    want = min(chunk_size, size - offset)
                    data = _read_exact(src, want, source_file)
                    offset += len(data)
                    current_offset, rec = _emit_chunk(
                        fh, data, current_offset, alignment, codec
                    )
                    chunk_records.append(rec)
                    asset_crc = zlib.crc32(data, asset_crc) & 0xFFFFFFFF
                    hasher.update(data)
                    stored_total += rec[1]
                if src.read(1):
                    raise DgpackError(
                        f"source file grew during packing: {source_file} (expected {size} bytes)"
                    )
        except OSError as exc:
            raise DgpackError(f"cannot read source file {source_file}: {exc}") from exc

    if offset != size:
        raise DgpackError(f"internal size mismatch while packing: offset={offset} size={size}")

    info = PackedAssetInfo(
        path="",  # filled in by caller
        type_id=0,
        codec=codec,
        flags=0,
        load_align_log2=0,
        first_chunk=first_chunk,
        chunk_count=len(chunk_records),
        logical_size=size,
        stored_size=stored_total,
        content_crc32=asset_crc,
        content_sha256=hasher.digest(),
    )
    return chunk_records, info, current_offset


def _emit_chunk(fh, data: bytes, offset: int, alignment: int, codec: int):
    offset = _write_padding(fh, offset, alignment)
    chunk_offset = offset
    uncomp_crc = crc32(data)
    if codec == CODEC_ZLIB:
        compressed = zlib.compress(data, 6)
        if len(compressed) < len(data):
            stored = compressed
            chunk_codec = CODEC_ZLIB
        else:
            stored = data
            chunk_codec = CODEC_STORE
    else:
        stored = data
        chunk_codec = CODEC_STORE
    stored_crc = crc32(stored)
    fh.write(stored)
    offset += len(stored)
    rec = (
        chunk_offset,
        len(stored),
        len(data),
        stored_crc,
        chunk_codec,
        0,
        uncomp_crc,
        0,
    )
    return offset, rec


def pack(
    manifest_path: Path,
    out_path: Path,
    *,
    chunk_size_override: Optional[int] = None,
    alignment_override: Optional[int] = None,
    codec_override: Optional[int] = None,
) -> dict:
    manifest = load_manifest(
        manifest_path,
        chunk_size_override=chunk_size_override,
        alignment_override=alignment_override,
        codec_override=codec_override,
    )
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    chunk_size = manifest.chunk_size
    alignment = manifest.alignment
    assets = manifest.assets

    # Pre-compute metadata layout.
    asset_count = len(assets)
    chunk_counts = [
        (a.size + chunk_size - 1) // chunk_size if a.size > 0 else 0 for a in assets
    ]
    chunk_count = sum(chunk_counts)
    string_table = b"".join(a.path_bytes for a in assets)
    asset_table_offset = HEADER_SIZE
    chunk_table_offset = asset_table_offset + ASSET_RECORD_SIZE * asset_count
    string_table_offset = chunk_table_offset + CHUNK_RECORD_SIZE * chunk_count
    metadata_end = string_table_offset + len(string_table)
    first_payload_offset = align_up(metadata_end, alignment) if chunk_count > 0 else metadata_end
    if asset_table_offset != 64:  # fixed by spec
        raise DgpackError("internal error: header size changed")

    fd, tmp_name = tempfile.mkstemp(
        prefix=out_path.name + ".", suffix=".tmp", dir=str(out_path.parent)
    )
    tmp_path = Path(tmp_name)
    try:
        asset_infos: List[PackedAssetInfo] = []
        all_chunk_records: List[Tuple[int, int, int, int, int, int, int, int]] = []
        index_crc_value = 0
        with os.fdopen(fd, "wb") as fh:
            # Reserve metadata + initial alignment padding so payload starts aligned.
            if chunk_count > 0 and first_payload_offset:
                fh.write(b"\x00" * first_payload_offset)
            current_offset = first_payload_offset
            next_chunk_index = 0
            for asset, expected_chunks in zip(assets, chunk_counts):
                records, info, current_offset = _pack_asset_chunks(
                    fh,
                    asset.source_file,
                    asset.inline_bytes,
                    asset.size,
                    chunk_size,
                    asset.codec,
                    alignment,
                    current_offset,
                    next_chunk_index,
                )
                if len(records) != expected_chunks:
                    raise DgpackError(
                        f"internal chunk-count mismatch for {asset.path}: {len(records)} != {expected_chunks}"
                    )
                info.path = asset.path
                info.type_id = asset.type_id
                info.flags = asset.user_flags | ASSET_FLAG_HAS_SHA256
                info.load_align_log2 = asset.load_align_log2
                asset_infos.append(info)
                all_chunk_records.extend(records)
                next_chunk_index += len(records)

            file_size = current_offset

            # Build tables.
            path_cursor = 0
            asset_table = bytearray()
            for asset, info in zip(assets, asset_infos):
                asset_table += ASSET_STRUCT.pack(
                    path_cursor,
                    len(asset.path_bytes),
                    info.type_id,
                    info.flags,
                    info.codec,
                    info.load_align_log2,
                    info.first_chunk,
                    info.chunk_count,
                    info.logical_size,
                    info.stored_size,
                    info.content_crc32,
                    0,
                    info.content_sha256,
                )
                path_cursor += len(asset.path_bytes)
            assert path_cursor == len(string_table)

            chunk_table = bytearray()
            for rec in all_chunk_records:
                chunk_table += CHUNK_STRUCT.pack(*rec)

            header_fields = [
                MAGIC,
                VERSION_MAJOR,
                VERSION_MINOR,
                HEADER_SIZE,
                HEADER_FLAG_SHA256,
                asset_count,
                chunk_count,
                chunk_size,
                alignment,
                asset_table_offset,
                chunk_table_offset,
                string_table_offset,
                len(string_table),
                0,  # index_crc placeholder
            ]
            header = bytearray(HEADER_STRUCT.pack(*header_fields))
            prefix = bytes(header) + bytes(asset_table) + bytes(chunk_table) + string_table
            if len(prefix) != metadata_end:
                raise DgpackError("internal error: metadata size mismatch")
            index_crc_value = zlib.crc32(prefix) & 0xFFFFFFFF
            header = bytearray(
                HEADER_STRUCT.pack(*(header_fields[:-1] + [index_crc_value]))
            )
            metadata = bytes(header) + bytes(asset_table) + bytes(chunk_table) + string_table
            assert len(metadata) == metadata_end

            if chunk_count > 0:
                fh.seek(0)
                fh.write(metadata)
                fh.seek(file_size)
            else:
                # No payload: metadata is the whole file (no trailing padding).
                fh.seek(0)
                fh.write(metadata)
                fh.truncate(metadata_end)
                file_size = metadata_end
            fh.flush()
            os.fsync(fh.fileno())

        os.replace(tmp_path, out_path)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    logical_total = sum(a.logical_size for a in asset_infos)
    stored_total = sum(a.stored_size for a in asset_infos)
    compressed_chunks = sum(1 for r in all_chunk_records if r[4] == CODEC_ZLIB)
    stored_chunks = chunk_count - compressed_chunks
    return {
        "ok": True,
        "out": str(out_path),
        "file_size": file_size,
        "metadata_end": metadata_end,
        "payload_offset": first_payload_offset if chunk_count > 0 else None,
        "asset_count": asset_count,
        "chunk_count": chunk_count,
        "chunk_size": chunk_size,
        "alignment": alignment,
        "logical_bytes": logical_total,
        "stored_bytes": stored_total,
        "compressed_chunks": compressed_chunks,
        "stored_chunks": stored_chunks,
        "index_crc32": f"0x{index_crc_value:08X}",
    }


# ---------------------------------------------------------------------------
# Reading / parsing / verification
# ---------------------------------------------------------------------------


@dataclass
class PackAsset:
    path: str
    path_bytes: bytes
    path_offset: int
    path_length: int
    type_id: int
    flags: int
    codec: int
    load_align_log2: int
    first_chunk: int
    chunk_count: int
    logical_size: int
    stored_size: int
    content_crc32: int
    content_sha256: bytes

    @property
    def load_align(self) -> int:
        return 1 << self.load_align_log2

    @property
    def type_name(self) -> str:
        return type_name(self.type_id)


@dataclass
class PackChunk:
    index: int
    file_offset: int
    stored_size: int
    uncompressed_size: int
    stored_crc32: int
    codec: int
    flags: int
    uncompressed_crc32: int


@dataclass
class PackHeader:
    version_major: int
    version_minor: int
    header_size: int
    flags: int
    asset_count: int
    chunk_count: int
    chunk_size: int
    alignment: int
    asset_table_offset: int
    chunk_table_offset: int
    string_table_offset: int
    string_table_size: int
    index_crc32: int


@dataclass
class PackFile:
    path: Path
    file_size: int
    header: PackHeader
    assets: List[PackAsset]
    chunks: List[PackChunk]
    metadata_end: int
    payload_offset: Optional[int]

    def asset_by_path(self, logical_path: str) -> PackAsset:
        for asset in self.assets:
            if asset.path == logical_path:
                return asset
        raise DgpackError(f"asset not found: {logical_path!r}")


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise DgpackError(message)


def read_pack(path: Path) -> PackFile:
    """Parse and structurally validate a .dgpack (no payload reads)."""
    path = Path(path)
    try:
        file_size = path.stat().st_size
    except OSError as exc:
        raise DgpackError(f"cannot stat pack {path}: {exc}") from exc
    _check(file_size >= HEADER_SIZE, f"file is smaller than the {HEADER_SIZE}-byte header ({file_size} bytes)")
    try:
        with open(path, "rb") as fh:
            raw_header = fh.read(HEADER_SIZE)
            _check(len(raw_header) == HEADER_SIZE, "cannot read full header")
            (
                magic,
                version_major,
                version_minor,
                header_size,
                flags,
                asset_count,
                chunk_count,
                chunk_size,
                alignment,
                asset_table_offset,
                chunk_table_offset,
                string_table_offset,
                string_table_size,
                index_crc32,
            ) = HEADER_STRUCT.unpack(raw_header)
            _check(magic == MAGIC, f"bad magic {magic!r}; expected {MAGIC!r}")
            _check(
                version_major == VERSION_MAJOR and version_minor == VERSION_MINOR,
                f"unsupported format version {version_major}.{version_minor}; this tool reads {VERSION_MAJOR}.{VERSION_MINOR}",
            )
            _check(header_size == HEADER_SIZE, f"header_size is {header_size}, expected {HEADER_SIZE}")
            _check(
                flags == HEADER_FLAG_SHA256,
                f"header flags is 0x{flags:08X}, expected 0x{HEADER_FLAG_SHA256:08X} in v1.0",
            )
            _check(asset_count <= MAX_ASSETS, f"asset_count {asset_count} exceeds limit {MAX_ASSETS}")
            _check(chunk_count <= MAX_CHUNKS, f"chunk_count {chunk_count} exceeds limit {MAX_CHUNKS}")
            validate_chunk_size(chunk_size, "header chunk_size")
            validate_alignment(alignment, "header alignment")
            expected_asset_table = HEADER_SIZE
            expected_chunk_table = expected_asset_table + asset_count * ASSET_RECORD_SIZE
            expected_string_table = expected_chunk_table + chunk_count * CHUNK_RECORD_SIZE
            _check(
                asset_table_offset == expected_asset_table,
                f"asset_table_offset is {asset_table_offset}, expected {expected_asset_table}",
            )
            _check(
                chunk_table_offset == expected_chunk_table,
                f"chunk_table_offset is {chunk_table_offset}, expected {expected_chunk_table}",
            )
            _check(
                string_table_offset == expected_string_table,
                f"string_table_offset is {string_table_offset}, expected {expected_string_table}",
            )
            metadata_end = string_table_offset + string_table_size
            _check(metadata_end <= file_size, f"metadata ends at {metadata_end}, beyond file size {file_size}")
            remainder_len = metadata_end - HEADER_SIZE
            remainder = fh.read(remainder_len) if remainder_len else b""
            _check(len(remainder) == remainder_len, "cannot read full metadata index")
    except OSError as exc:
        raise DgpackError(f"cannot read pack {path}: {exc}") from exc

    # Verify index CRC over header (with index_crc zeroed) + tables + string table.
    crc = zlib.crc32(raw_header[:HEADER_INDEX_CRC_OFFSET])
    crc = zlib.crc32(b"\x00\x00\x00\x00", crc)
    crc = zlib.crc32(remainder, crc)
    calc_index_crc = crc & 0xFFFFFFFF
    _check(
        calc_index_crc == index_crc32,
        f"index CRC32 mismatch: header says 0x{index_crc32:08X}, computed 0x{calc_index_crc:08X}",
    )

    asset_table_raw = remainder[: asset_count * ASSET_RECORD_SIZE]
    chunk_table_raw = remainder[
        asset_count * ASSET_RECORD_SIZE : asset_count * ASSET_RECORD_SIZE + chunk_count * CHUNK_RECORD_SIZE
    ]
    string_table = remainder[
        asset_count * ASSET_RECORD_SIZE + chunk_count * CHUNK_RECORD_SIZE :
    ]
    _check(len(string_table) == string_table_size, "string table size mismatch")

    # Parse assets + strings.
    assets: List[PackAsset] = []
    string_cursor = 0
    previous_path: Optional[bytes] = None
    previous_path_str: Optional[str] = None
    chunk_cursor = 0
    for i in range(asset_count):
        (
            path_offset,
            path_length,
            type_id,
            a_flags,
            codec,
            load_align_log2,
            first_chunk,
            a_chunk_count,
            logical_size,
            stored_size,
            content_crc32,
            reserved0,
            content_sha256,
        ) = ASSET_STRUCT.unpack_from(asset_table_raw, i * ASSET_RECORD_SIZE)
        _check(reserved0 == 0, f"asset[{i}] reserved0 is 0x{reserved0:08X}, expected 0")
        _check(
            a_flags & ~ASSET_FLAG_MASK == 0,
            f"asset[{i}] has unknown flag bits 0x{a_flags:04X}",
        )
        _check(
            a_flags & ASSET_FLAG_HAS_SHA256 != 0,
            f"asset[{i}] is missing the mandatory has_sha256 flag",
        )
        _check(codec in CODEC_NAMES, f"asset[{i}] has invalid codec {codec}")
        _check(
            load_align_log2 <= MAX_LOAD_ALIGN_LOG2,
            f"asset[{i}] load_align_log2 {load_align_log2} exceeds {MAX_LOAD_ALIGN_LOG2}",
        )
        _check(is_valid_type_id(type_id), f"asset[{i}] has unregistered type ID 0x{type_id:04X}")
        _check(
            path_offset == string_cursor,
            f"asset[{i}] path_offset is {path_offset}, expected contiguous offset {string_cursor}",
        )
        _check(
            0 < path_length <= MAX_PATH_BYTES,
            f"asset[{i}] path_length {path_length} out of range [1, {MAX_PATH_BYTES}]",
        )
        _check(
            path_offset + path_length <= string_table_size,
            f"asset[{i}] path slice exceeds string table size",
        )
        raw_path = string_table[path_offset : path_offset + path_length]
        if previous_path is not None:
            _check(
                raw_path > previous_path,
                f"asset paths are not in strictly ascending UTF-8 byte order at asset[{i}]",
            )
        try:
            logical_path = raw_path.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DgpackError(f"asset[{i}] path is not valid UTF-8: {exc}") from exc
        validate_logical_path(logical_path)
        if previous_path is not None:
            _check(
                not raw_path.startswith(previous_path + b"/"),
                f"asset[{i}] path {logical_path!r} conflicts with file path {previous_path_str!r}",
            )
        previous_path = raw_path
        previous_path_str = logical_path
        string_cursor += path_length
        _check(
            first_chunk == chunk_cursor,
            f"asset[{i}] ({logical_path}) first_chunk is {first_chunk}, expected {chunk_cursor}",
        )
        if logical_size == 0:
            _check(
                a_chunk_count == 0,
                f"asset[{i}] ({logical_path}) is zero-length but declares {a_chunk_count} chunks",
            )
            _check(
                stored_size == 0,
                f"asset[{i}] ({logical_path}) is zero-length but stored_size is {stored_size}",
            )
        else:
            expected_chunks = (logical_size + chunk_size - 1) // chunk_size
            _check(
                a_chunk_count == expected_chunks,
                f"asset[{i}] ({logical_path}) chunk_count is {a_chunk_count}, expected {expected_chunks} "
                f"for logical_size {logical_size} and chunk_size {chunk_size}",
            )
        chunk_cursor += a_chunk_count
        assets.append(
            PackAsset(
                path=logical_path,
                path_bytes=raw_path,
                path_offset=path_offset,
                path_length=path_length,
                type_id=type_id,
                flags=a_flags,
                codec=codec,
                load_align_log2=load_align_log2,
                first_chunk=first_chunk,
                chunk_count=a_chunk_count,
                logical_size=logical_size,
                stored_size=stored_size,
                content_crc32=content_crc32,
                content_sha256=content_sha256,
            )
        )
    _check(
        string_cursor == string_table_size,
        f"string table has {string_table_size - string_cursor} trailing unreferenced bytes",
    )
    _check(
        chunk_cursor == chunk_count,
        f"asset chunk ranges cover {chunk_cursor} chunks, header declares {chunk_count}",
    )

    # Parse chunks + enforce deterministic packed layout.
    chunks: List[PackChunk] = []
    expected_offset = align_up(metadata_end, alignment) if chunk_count > 0 else metadata_end
    for i in range(chunk_count):
        (
            file_offset,
            stored_size,
            uncompressed_size,
            stored_crc32,
            c_codec,
            c_flags,
            uncompressed_crc32,
            reserved0,
        ) = CHUNK_STRUCT.unpack_from(chunk_table_raw, i * CHUNK_RECORD_SIZE)
        _check(reserved0 == 0, f"chunk[{i}] reserved0 is 0x{reserved0:08X}, expected 0")
        _check(c_flags == 0, f"chunk[{i}] flags is 0x{c_flags:04X}, expected 0")
        _check(c_codec in CODEC_NAMES, f"chunk[{i}] has invalid codec {c_codec}")
        _check(
            file_offset == expected_offset,
            f"chunk[{i}] file_offset is {file_offset}, expected {expected_offset} "
            f"(aligned tight layout; alignment={alignment})",
        )
        _check(
            file_offset % alignment == 0,
            f"chunk[{i}] file_offset {file_offset} is not aligned to {alignment}",
        )
        _check(stored_size > 0, f"chunk[{i}] stored_size must be > 0")
        _check(uncompressed_size > 0, f"chunk[{i}] uncompressed_size must be > 0")
        _check(
            uncompressed_size <= chunk_size,
            f"chunk[{i}] uncompressed_size {uncompressed_size} exceeds chunk_size {chunk_size}",
        )
        _check(
            file_offset + stored_size <= file_size,
            f"chunk[{i}] extends beyond EOF ({file_offset + stored_size} > {file_size})",
        )
        if c_codec == CODEC_STORE:
            _check(
                stored_size == uncompressed_size,
                f"chunk[{i}] store codec requires stored_size == uncompressed_size "
                f"({stored_size} != {uncompressed_size})",
            )
        else:
            _check(
                stored_size < uncompressed_size,
                f"chunk[{i}] zlib chunk must be smaller than uncompressed_size "
                f"({stored_size} >= {uncompressed_size}); packer must fall back to store",
            )
        chunks.append(
            PackChunk(
                index=i,
                file_offset=file_offset,
                stored_size=stored_size,
                uncompressed_size=uncompressed_size,
                stored_crc32=stored_crc32,
                codec=c_codec,
                flags=c_flags,
                uncompressed_crc32=uncompressed_crc32,
            )
        )
        expected_offset = align_up(file_offset + stored_size, alignment)

    if chunk_count > 0:
        last = chunks[-1]
        expected_file_end = last.file_offset + last.stored_size
        _check(
            file_size == expected_file_end,
            f"file size is {file_size}, expected {expected_file_end} (trailing bytes or truncation)",
        )
    else:
        _check(
            file_size == metadata_end,
            f"file size is {file_size}, expected {metadata_end} for a pack without chunks",
        )

    # Validate per-asset chunk ranges and cross-record invariants.
    for asset in assets:
        offset_in_asset = 0
        stored_sum = 0
        for local_idx in range(asset.chunk_count):
            chunk = chunks[asset.first_chunk + local_idx]
            if asset.codec == CODEC_STORE:
                _check(
                    chunk.codec == CODEC_STORE,
                    f"asset {asset.path!r} uses store codec but chunk[{chunk.index}] is compressed",
                )
            else:
                _check(
                    chunk.codec in (CODEC_STORE, CODEC_ZLIB),
                    f"chunk[{chunk.index}] has invalid codec {chunk.codec}",
                )
            if local_idx < asset.chunk_count - 1:
                _check(
                    chunk.uncompressed_size == chunk_size,
                    f"asset {asset.path!r} non-final chunk[{chunk.index}] uncompressed_size "
                    f"{chunk.uncompressed_size} != chunk_size {chunk_size}",
                )
            else:
                remaining = asset.logical_size - offset_in_asset
                _check(
                    chunk.uncompressed_size == remaining,
                    f"asset {asset.path!r} final chunk[{chunk.index}] uncompressed_size "
                    f"{chunk.uncompressed_size} != remaining {remaining}",
                )
            offset_in_asset += chunk.uncompressed_size
            stored_sum += chunk.stored_size
        _check(
            offset_in_asset == asset.logical_size,
            f"asset {asset.path!r} chunk uncompressed sizes sum to {offset_in_asset}, expected {asset.logical_size}",
        )
        _check(
            stored_sum == asset.stored_size,
            f"asset {asset.path!r} chunk stored sizes sum to {stored_sum}, expected {asset.stored_size}",
        )

    header = PackHeader(
        version_major=version_major,
        version_minor=version_minor,
        header_size=header_size,
        flags=flags,
        asset_count=asset_count,
        chunk_count=chunk_count,
        chunk_size=chunk_size,
        alignment=alignment,
        asset_table_offset=asset_table_offset,
        chunk_table_offset=chunk_table_offset,
        string_table_offset=string_table_offset,
        string_table_size=string_table_size,
        index_crc32=index_crc32,
    )
    return PackFile(
        path=path,
        file_size=file_size,
        header=header,
        assets=assets,
        chunks=chunks,
        metadata_end=metadata_end,
        payload_offset=align_up(metadata_end, alignment) if chunk_count > 0 else None,
    )


def verify_pack(path: Path) -> Tuple[bool, List[str], Optional[dict]]:
    """Structurally and cryptographically verify a pack. Never raises for pack errors."""
    path = Path(path)
    errors: List[str] = []
    try:
        pack = read_pack(path)
    except DgpackError as exc:
        return False, [str(exc)], None

    logical_total = 0
    stored_total = 0
    compressed_chunks = 0
    stored_chunks = 0
    try:
        with open(path, "rb") as fh:
            for asset in pack.assets:
                logical_total += asset.logical_size
                stored_total += asset.stored_size
                hasher = hashlib.sha256()
                asset_crc = 0
                asset_ok = True
                for local_idx in range(asset.chunk_count):
                    chunk = pack.chunks[asset.first_chunk + local_idx]
                    label = f"asset {asset.path!r} chunk[{chunk.index}]"
                    if chunk.codec == CODEC_ZLIB:
                        compressed_chunks += 1
                    else:
                        stored_chunks += 1
                    fh.seek(chunk.file_offset)
                    stored = fh.read(chunk.stored_size)
                    if len(stored) != chunk.stored_size:
                        errors.append(f"{label}: short read ({len(stored)} of {chunk.stored_size} bytes)")
                        asset_ok = False
                        continue
                    stored_crc = crc32(stored)
                    if stored_crc != chunk.stored_crc32:
                        errors.append(
                            f"{label}: stored CRC32 mismatch (header 0x{chunk.stored_crc32:08X}, "
                            f"computed 0x{stored_crc:08X})"
                        )
                        asset_ok = False
                        continue
                    if chunk.codec == CODEC_ZLIB:
                        try:
                            logical = decode_zlib_chunk(stored, chunk.uncompressed_size)
                        except DgpackError as exc:
                            errors.append(f"{label}: {exc}")
                            asset_ok = False
                            continue
                    else:
                        logical = stored
                    logical_crc = crc32(logical)
                    if logical_crc != chunk.uncompressed_crc32:
                        errors.append(
                            f"{label}: uncompressed CRC32 mismatch (header 0x{chunk.uncompressed_crc32:08X}, "
                            f"computed 0x{logical_crc:08X})"
                        )
                        asset_ok = False
                        continue
                    asset_crc = zlib.crc32(logical, asset_crc) & 0xFFFFFFFF
                    hasher.update(logical)
                if not asset_ok:
                    continue
                if asset_crc != asset.content_crc32:
                    errors.append(
                        f"asset {asset.path!r}: content CRC32 mismatch "
                        f"(header 0x{asset.content_crc32:08X}, computed 0x{asset_crc:08X})"
                    )
                digest = hasher.digest()
                if digest != asset.content_sha256:
                    errors.append(
                        f"asset {asset.path!r}: content SHA-256 mismatch "
                        f"(header {asset.content_sha256.hex()}, computed {digest.hex()})"
                    )
    except OSError as exc:
        errors.append(f"I/O error while verifying: {exc}")

    summary = {
        "path": str(path),
        "file_size": pack.file_size,
        "asset_count": len(pack.assets),
        "chunk_count": len(pack.chunks),
        "logical_bytes": logical_total,
        "stored_bytes": stored_total,
        "compressed_chunks": compressed_chunks,
        "stored_chunks": stored_chunks,
        "chunk_size": pack.header.chunk_size,
        "alignment": pack.header.alignment,
        "index_crc32": f"0x{pack.header.index_crc32:08X}",
    }
    return len(errors) == 0, errors, summary


# ---------------------------------------------------------------------------
# Listing / extracting
# ---------------------------------------------------------------------------


def pack_to_dict(pack: PackFile, *, include_chunks: bool = False) -> dict:
    doc = {
        "format": "dgpack",
        "version": f"{pack.header.version_major}.{pack.header.version_minor}",
        "path": str(pack.path),
        "file_size": pack.file_size,
        "asset_count": len(pack.assets),
        "chunk_count": len(pack.chunks),
        "chunk_size": pack.header.chunk_size,
        "alignment": pack.header.alignment,
        "metadata_end": pack.metadata_end,
        "payload_offset": pack.payload_offset,
        "index_crc32": f"0x{pack.header.index_crc32:08X}",
        "logical_bytes": sum(a.logical_size for a in pack.assets),
        "stored_bytes": sum(a.stored_size for a in pack.assets),
        "assets": [
            {
                "path": a.path,
                "type_id": a.type_id,
                "type": a.type_name,
                "flags": flag_names(a.flags),
                "flag_bits": a.flags,
                "codec": CODEC_NAMES.get(a.codec, str(a.codec)),
                "load_align": a.load_align,
                "first_chunk": a.first_chunk,
                "chunk_count": a.chunk_count,
                "logical_size": a.logical_size,
                "stored_size": a.stored_size,
                "content_crc32": f"0x{a.content_crc32:08X}",
                "content_crc32_value": a.content_crc32,
                "content_sha256": a.content_sha256.hex(),
            }
            for a in pack.assets
        ],
    }
    if include_chunks:
        doc["chunks"] = [
            {
                "index": c.index,
                "file_offset": c.file_offset,
                "stored_size": c.stored_size,
                "uncompressed_size": c.uncompressed_size,
                "stored_crc32": f"0x{c.stored_crc32:08X}",
                "uncompressed_crc32": f"0x{c.uncompressed_crc32:08X}",
                "codec": CODEC_NAMES.get(c.codec, str(c.codec)),
            }
            for c in pack.chunks
        ]
    return doc


def extract_pack(
    path: Path,
    out_dir: Path,
    wanted: Optional[Sequence[str]] = None,
) -> List[str]:
    pack = read_pack(path)
    out_dir = Path(out_dir)
    if wanted:
        selected = []
        known = {a.path for a in pack.assets}
        missing = [w for w in wanted if w not in known]
        if missing:
            raise DgpackError(f"asset(s) not found in pack: {', '.join(missing)}")
        wanted_set = set(wanted)
        selected = [a for a in pack.assets if a.path in wanted_set]
    else:
        selected = list(pack.assets)

    extracted: List[str] = []
    with open(pack.path, "rb") as fh:
        for asset in selected:
            dest = out_dir.joinpath(*asset.path.split("/"))
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_name(dest.name + ".dgpack-tmp")
            hasher = hashlib.sha256()
            asset_crc = 0
            try:
                with open(tmp, "wb") as out:
                    for local_idx in range(asset.chunk_count):
                        chunk = pack.chunks[asset.first_chunk + local_idx]
                        fh.seek(chunk.file_offset)
                        stored = fh.read(chunk.stored_size)
                        if len(stored) != chunk.stored_size:
                            raise DgpackError(f"asset {asset.path!r} chunk[{chunk.index}]: short read")
                        if crc32(stored) != chunk.stored_crc32:
                            raise DgpackError(f"asset {asset.path!r} chunk[{chunk.index}]: stored CRC32 mismatch")
                        if chunk.codec == CODEC_ZLIB:
                            logical = decode_zlib_chunk(stored, chunk.uncompressed_size)
                        else:
                            logical = stored
                        if crc32(logical) != chunk.uncompressed_crc32:
                            raise DgpackError(f"asset {asset.path!r} chunk[{chunk.index}]: uncompressed CRC32 mismatch")
                        asset_crc = zlib.crc32(logical, asset_crc) & 0xFFFFFFFF
                        hasher.update(logical)
                        out.write(logical)
                if asset_crc != asset.content_crc32 or hasher.digest() != asset.content_sha256:
                    raise DgpackError(f"asset {asset.path!r}: content digest mismatch")
                os.replace(tmp, dest)
            except BaseException:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
                raise
            extracted.append(asset.path)
    return extracted


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_size(text: str) -> int:
    s = text.strip().lower()
    multiplier = 1
    for suffix, mult in (("kib", 1024), ("mib", 1024 * 1024), ("kb", 1000), ("mb", 1000 * 1000), ("k", 1024), ("m", 1024 * 1024)):
        if s.endswith(suffix):
            s = s[: -len(suffix)]
            multiplier = mult
            break
    try:
        value = int(s, 10)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid size {text!r}") from exc
    if value < 0:
        raise argparse.ArgumentTypeError(f"size must be non-negative: {text!r}")
    return value * multiplier


def cmd_pack(args) -> int:
    codec_override = None
    if args.codec is not None:
        codec_override = validate_codec(args.codec)
    result = pack(
        Path(args.manifest),
        Path(args.out),
        chunk_size_override=args.chunk_size,
        alignment_override=args.align,
        codec_override=codec_override,
    )
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(
            f"packed {result['out']}: {result['asset_count']} assets, {result['chunk_count']} chunks "
            f"(zlib={result['compressed_chunks']}, store={result['stored_chunks']}), "
            f"logical={result['logical_bytes']} stored={result['stored_bytes']} file_size={result['file_size']} "
            f"chunk_size={result['chunk_size']} alignment={result['alignment']}"
        )
    return 0


def cmd_list(args) -> int:
    pack = read_pack(Path(args.pack))
    if args.json:
        print(json.dumps(pack_to_dict(pack, include_chunks=args.chunks), indent=2, ensure_ascii=False))
        return 0
    doc = pack_to_dict(pack, include_chunks=args.chunks)
    print(
        f"dgpack v{doc['version']} {doc['path']} size={doc['file_size']} assets={doc['asset_count']} "
        f"chunks={doc['chunk_count']} chunk_size={doc['chunk_size']} alignment={doc['alignment']} "
        f"logical={doc['logical_bytes']} stored={doc['stored_bytes']} index_crc32={doc['index_crc32']}"
    )
    header = f"{'PATH':<44} {'TYPE':<14} {'CODEC':<5} {'FLAGS':<18} {'LOGICAL':>9} {'STORED':>9} {'CHUNKS':>6} {'ALIGN':>7} {'CRC32':<10} SHA256"
    print(header)
    for a in doc["assets"]:
        flags = ",".join(f for f in a["flags"] if f != "has_sha256") or "-"
        print(
            f"{a['path']:<44} {a['type']:<14} {a['codec']:<5} {flags:<18} "
            f"{a['logical_size']:>9} {a['stored_size']:>9} {a['chunk_count']:>6} {a['load_align']:>7} "
            f"{a['content_crc32']:<10} {a['content_sha256'][:16]}"
        )
    if args.chunks:
        print("CHUNKS")
        print(f"{'IDX':>5} {'OFFSET':>12} {'STORED':>9} {'UNCOMP':>9} {'CODEC':<5} {'STORED_CRC32':<10} {'UNCOMP_CRC32':<10}")
        for c in doc["chunks"]:
            print(
                f"{c['index']:>5} {c['file_offset']:>12} {c['stored_size']:>9} {c['uncompressed_size']:>9} "
                f"{c['codec']:<5} {c['stored_crc32']:<10} {c['uncompressed_crc32']:<10}"
            )
    return 0


def cmd_verify(args) -> int:
    ok, errors, summary = verify_pack(Path(args.pack))
    if args.json:
        doc = {"ok": ok, "errors": errors}
        if summary is not None:
            doc.update(summary)
        print(json.dumps(doc, indent=2, ensure_ascii=False))
    elif ok:
        if not args.quiet:
            s = summary or {}
            print(
                f"OK {args.pack}: {s.get('asset_count')} assets, {s.get('chunk_count')} chunks, "
                f"logical={s.get('logical_bytes')} stored={s.get('stored_bytes')} file_size={s.get('file_size')} "
                f"(zlib={s.get('compressed_chunks')}, store={s.get('stored_chunks')})"
            )
    else:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
    return 0 if ok else 1


def cmd_extract(args) -> int:
    paths = extract_pack(Path(args.pack), Path(args.out), wanted=args.path)
    if not args.quiet:
        print(f"extracted {len(paths)} asset(s) from {args.pack} to {args.out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dgpack.py",
        description="Pack, list, verify and extract .dgpack converted runtime asset packs (format v1.0).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_pack = sub.add_parser("pack", help="build a .dgpack from a JSON manifest")
    p_pack.add_argument("--manifest", required=True, help="path to dgpack-manifest/1 JSON file")
    p_pack.add_argument("--out", required=True, help="output .dgpack path")
    p_pack.add_argument("--chunk-size", type=parse_size, default=None, help="override chunk size (power of two >= 4096)")
    p_pack.add_argument("--align", type=parse_size, default=None, help="override chunk payload alignment (power of two >= 4096)")
    p_pack.add_argument("--codec", choices=["store", "zlib"], default=None, help="override codec for all assets")
    p_pack.add_argument("--json", action="store_true", help="print JSON summary")
    p_pack.add_argument("--quiet", action="store_true")
    p_pack.set_defaults(fn=cmd_pack)

    p_list = sub.add_parser("list", help="list header and assets of a .dgpack")
    p_list.add_argument("pack")
    p_list.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    p_list.add_argument("--chunks", action="store_true", help="include/print chunk table")
    p_list.set_defaults(fn=cmd_list)

    p_verify = sub.add_parser("verify", help="verify structure, layout and all checksums")
    p_verify.add_argument("pack")
    p_verify.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    p_verify.add_argument("--quiet", action="store_true")
    p_verify.set_defaults(fn=cmd_verify)

    p_extract = sub.add_parser("extract", help="verify and extract logical assets to a directory")
    p_extract.add_argument("pack")
    p_extract.add_argument("--out", required=True)
    p_extract.add_argument("--path", action="append", default=None, help="only extract this logical path (repeatable)")
    p_extract.add_argument("--quiet", action="store_true")
    p_extract.set_defaults(fn=cmd_extract)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.fn(args)
    except DgpackError as exc:
        print(f"dgpack: error: {exc}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 1


if __name__ == "__main__":
    sys.exit(main())
