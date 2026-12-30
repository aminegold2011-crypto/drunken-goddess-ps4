#!/usr/bin/env python3
"""dgpack.py - Pack/list/verify/extract .dgpack v1.0 converted asset bundles.

The binary layout is documented in docs/formats/dgpack.md and is mirrored by
the clean-room C++ reader in src/assets/ (dgpack.h / dgpack.cpp).

Commands:
  pack MANIFEST -o OUT [--root DIR] [--align N] [--compression MODE]
  list PACK [--json]
  verify PACK [--json] [--quiet]
  extract PACK OUTDIR [--path PATH ...]

The input manifest is a small JSON document listing synthetic or converted
asset payload files (textures/audio/video/data/fonts/text/other).  No original
game files are required or embedded by this tool.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MAGIC = b"DGPACK\r\n"
VERSION_MAJOR = 1
VERSION_MINOR = 0
HEADER_SIZE = 64
INDEX_HEADER_SIZE = 16
ENTRY_SIZE = 48
DEFAULT_ALIGNMENT = 16
MAX_ALIGNMENT = 65536
MAX_PATH_LEN = 1024
MAX_RAW_SIZE = 1 << 30
MAX_PACK_SIZE = 8 << 30
FLAG_SORTED = 0x1
KNOWN_FLAGS = FLAG_SORTED
MANIFEST_FORMAT = "dgpack-manifest-v1"

ASSET_TYPES = {
    "unknown": 0,
    "texture": 1,
    "audio": 2,
    "video": 3,
    "data": 4,
    "font": 5,
    "text": 6,
    "other": 7,
}
TYPE_NAMES = {value: name for name, value in ASSET_TYPES.items()}
MAX_ASSET_TYPE = 7

COMPRESSION_STORED = 0
COMPRESSION_ZLIB = 1
COMPRESSION_NAMES = {COMPRESSION_STORED: "stored", COMPRESSION_ZLIB: "zlib"}

# Header layout (64 bytes): magic[8], major u16, minor u16, header_size u32,
# flags u32, entry_count u32, index_offset u64, index_size u64, total_size u64,
# index_crc32 u32, alignment u32, reserved u32, header_crc32 u32.
HEADER_STRUCT = struct.Struct("<8sHHIIIQQQIIII")
HEADER_PREFIX_STRUCT = struct.Struct("<8sHHIIIQQQIII")
# Index header (16 bytes): entry_count, path_blob_size, entry_size, reserved.
INDEX_HEADER_STRUCT = struct.Struct("<IIII")
# Entry record (48 bytes): path_offset u32, path_length u32, type u16,
# compression u16, flags u32, offset u64, stored_size u64, raw_size u64,
# crc32 u32, reserved u32.
ENTRY_STRUCT = struct.Struct("<IIHHIQQQII")

assert HEADER_STRUCT.size == HEADER_SIZE
assert HEADER_PREFIX_STRUCT.size == 60
assert INDEX_HEADER_STRUCT.size == INDEX_HEADER_SIZE
assert ENTRY_STRUCT.size == ENTRY_SIZE

_FORBIDDEN_CHARS = set('*?<>|":')
_STRATEGIES = {
    "default": zlib.Z_DEFAULT_STRATEGY,
    "fixed": zlib.Z_FIXED,
    "huffman": zlib.Z_HUFFMAN_ONLY,
    "rle": zlib.Z_RLE,
    "filtered": zlib.Z_FILTERED,
}


class DgpackError(ValueError):
    """Raised when a pack or manifest violates the dgpack specification."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


# ---------------------------------------------------------------------------
# Paths, alignment, small helpers
# ---------------------------------------------------------------------------


def normalize_path(path: str) -> str:
    """Normalize a virtual path for lookup (mirrors C++ normalize_path)."""
    if not isinstance(path, str):
        raise DgpackError("bad_path", "path must be a string")
    out: list[str] = []
    for ch in path:
        code = ord(ch)
        if 0x41 <= code <= 0x5A:
            ch = chr(code + 32)
            code += 32
        if ch == "\\":
            ch = "/"
        if code < 0x21 or code > 0x7E:
            raise DgpackError("bad_path", f"invalid character 0x{code:02x} in path")
        if ch in _FORBIDDEN_CHARS:
            raise DgpackError("bad_path", f"forbidden character {ch!r} in path")
        if ch == "/":
            if not out or out[-1] == "/":
                continue
            out.append("/")
            if len(out) > MAX_PATH_LEN:
                raise DgpackError("bad_path", "path exceeds 1024 bytes")
            continue
        out.append(ch)
        if len(out) > MAX_PATH_LEN:
            raise DgpackError("bad_path", "path exceeds 1024 bytes")
    while out and out[-1] == "/":
        out.pop()
    if not out:
        raise DgpackError("bad_path", "empty path")
    result = "".join(out)
    for segment in result.split("/"):
        if segment in ("", ".", ".."):
            raise DgpackError("bad_path", f"invalid segment in path {result!r}")
    return result


def is_canonical_path(path: str) -> bool:
    """True when path is already in strict stored form (lowercase, canonical)."""
    if not isinstance(path, str) or not path or len(path) > MAX_PATH_LEN:
        return False
    try:
        return normalize_path(path) == path and path.isascii()
    except DgpackError:
        return False


def align_up(value: int, alignment: int) -> int:
    return (value + alignment - 1) // alignment * alignment


def crc32_ieee(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def _validate_alignment(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise DgpackError("bad_header", f"alignment must be an integer, got {value!r}")
    if value < 1 or value > MAX_ALIGNMENT or (value & (value - 1)) != 0:
        raise DgpackError(
            "bad_header", "alignment must be a power of two in [1, 65536]"
        )
    return value


def _parse_type(value: Any) -> int:
    if isinstance(value, bool):
        raise DgpackError("bad_manifest", f"invalid asset type {value!r}")
    if isinstance(value, int):
        if 0 <= value <= MAX_ASSET_TYPE:
            return value
        raise DgpackError("bad_manifest", f"invalid asset type id {value!r}")
    if isinstance(value, str):
        key = value.lower()
        if key in ASSET_TYPES:
            return ASSET_TYPES[key]
    raise DgpackError("bad_manifest", f"invalid asset type {value!r}")


def _parse_compression_mode(value: Any) -> str:
    if value not in ("auto", "stored", "zlib"):
        raise DgpackError(
            "bad_manifest", f"compression mode must be auto/stored/zlib, got {value!r}"
        )
    return str(value)


def _zlib_compress(raw: bytes, level: int, strategy: str) -> bytes:
    if strategy not in _STRATEGIES:
        raise DgpackError("bad_manifest", f"unknown zlib strategy {strategy!r}")
    if isinstance(level, bool) or not isinstance(level, int) or not 0 <= level <= 9:
        raise DgpackError("bad_manifest", f"zlib level must be 0..9, got {level!r}")
    compressor = zlib.compressobj(
        level, zlib.DEFLATED, 15, 8, _STRATEGIES[strategy]
    )
    payload = compressor.compress(raw) + compressor.flush()
    if zlib.decompress(payload) != raw:  # defensive self check
        raise DgpackError("internal_error", "zlib round-trip self-check failed")
    return payload


# ---------------------------------------------------------------------------
# Manifest loading and packing
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ManifestEntry:
    path: str
    type_id: int
    source: str
    compression: str
    level: int | None
    strategy: str
    note: str | None = None


@dataclass
class Manifest:
    doc: dict[str, Any]
    base_dir: Path
    entries: list[ManifestEntry]
    alignment: int
    default_level: int


def load_manifest(manifest_path: Path | str, root: Path | str | None = None) -> Manifest:
    path = Path(manifest_path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DgpackError("io_error", f"cannot read manifest {path}: {exc}") from exc
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DgpackError("bad_manifest", f"invalid manifest JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise DgpackError("bad_manifest", "manifest root must be a JSON object")
    fmt = doc.get("format", MANIFEST_FORMAT)
    if fmt != MANIFEST_FORMAT:
        raise DgpackError("bad_manifest", f"unsupported manifest format {fmt!r}")
    raw_entries = doc.get("entries")
    if not isinstance(raw_entries, list):
        raise DgpackError("bad_manifest", "manifest must contain an 'entries' list")
    alignment = _validate_alignment(doc.get("alignment", DEFAULT_ALIGNMENT))
    default_level = doc.get("zlib_level", 9)
    if (
        isinstance(default_level, bool)
        or not isinstance(default_level, int)
        or not 0 <= default_level <= 9
    ):
        raise DgpackError("bad_manifest", "zlib_level must be an integer 0..9")

    base_dir = Path(root) if root is not None else path.parent
    entries: list[ManifestEntry] = []
    seen: set[str] = set()
    for index, item in enumerate(raw_entries):
        if not isinstance(item, dict):
            raise DgpackError("bad_manifest", f"entry {index} must be a JSON object")
        entry_path = item.get("path")
        if not isinstance(entry_path, str) or not is_canonical_path(entry_path):
            raise DgpackError(
                "bad_path",
                f"entry {index} path {entry_path!r} is not canonical "
                "(lowercase, '/', no '..')",
            )
        if entry_path in seen:
            raise DgpackError("duplicate_path", f"duplicate entry path {entry_path!r}")
        seen.add(entry_path)
        source = item.get("source")
        if not isinstance(source, str) or not source:
            raise DgpackError("bad_manifest", f"entry {entry_path!r} needs a source path")
        type_id = _parse_type(item.get("type", "other"))
        compression = _parse_compression_mode(item.get("compression", "auto"))
        level = item.get("level")
        if level is not None and (
            isinstance(level, bool) or not isinstance(level, int) or not 0 <= level <= 9
        ):
            raise DgpackError(
                "bad_manifest", f"entry {entry_path!r} level must be 0..9"
            )
        strategy = item.get("strategy", "default")
        if strategy not in _STRATEGIES:
            raise DgpackError(
                "bad_manifest", f"entry {entry_path!r} has unknown strategy {strategy!r}"
            )
        note = item.get("note")
        if note is not None and not isinstance(note, str):
            raise DgpackError("bad_manifest", f"entry {entry_path!r} note must be a string")
        entries.append(
            ManifestEntry(
                path=entry_path,
                type_id=type_id,
                source=source,
                compression=compression,
                level=level,
                strategy=strategy,
                note=note,
            )
        )
    return Manifest(
        doc=doc, base_dir=base_dir, entries=entries, alignment=alignment,
        default_level=default_level,
    )


def build_pack_bytes(
    manifest_path: Path | str,
    *,
    root: Path | str | None = None,
    align: int | None = None,
    compression_override: str | None = None,
    level_override: int | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Build a deterministic pack in memory from a manifest; returns (bytes, summary)."""
    manifest = load_manifest(manifest_path, root=root)
    alignment = _validate_alignment(
        align if align is not None else manifest.alignment
    )
    if compression_override is not None:
        _parse_compression_mode(compression_override)
    if level_override is not None:
        if (
            isinstance(level_override, bool)
            or not isinstance(level_override, int)
            or not 0 <= level_override <= 9
        ):
            raise DgpackError("bad_manifest", "level must be 0..9")

    packed_items: list[dict[str, Any]] = []
    for entry in manifest.entries:
        source_path = manifest.base_dir / entry.source
        try:
            raw = source_path.read_bytes()
        except OSError as exc:
            raise DgpackError(
                "io_error",
                f"cannot read source for {entry.path!r} ({source_path}): {exc}",
            ) from exc
        if len(raw) > MAX_RAW_SIZE:
            raise DgpackError(
                "entry_too_large",
                f"source for {entry.path!r} exceeds 1 GiB ({len(raw)} bytes)",
            )
        mode = compression_override or entry.compression
        level = level_override if level_override is not None else (
            entry.level if entry.level is not None else manifest.default_level
        )
        if mode == "stored":
            method = COMPRESSION_STORED
            payload = raw
        elif mode == "zlib":
            method = COMPRESSION_ZLIB
            payload = _zlib_compress(raw, level, entry.strategy)
        else:  # auto: use zlib only when it strictly shrinks the payload
            if len(raw) == 0:
                method = COMPRESSION_STORED
                payload = raw
            else:
                compressed = _zlib_compress(raw, level, entry.strategy)
                if len(compressed) < len(raw):
                    method = COMPRESSION_ZLIB
                    payload = compressed
                else:
                    method = COMPRESSION_STORED
                    payload = raw
        packed_items.append(
            {
                "path": entry.path,
                "type_id": entry.type_id,
                "method": method,
                "raw": raw,
                "payload": payload,
                "crc32": crc32_ieee(raw),
            }
        )

    # Canonical ordering by path (all entries were validated unique).
    packed_items.sort(key=lambda item: item["path"].encode("ascii"))
    count = len(packed_items)
    path_blob_size = sum(len(item["path"].encode("ascii")) for item in packed_items)
    index_offset = HEADER_SIZE
    index_size = INDEX_HEADER_SIZE + count * ENTRY_SIZE + path_blob_size
    index_end = index_offset + index_size

    cursor = index_end
    path_blob_offset = INDEX_HEADER_SIZE + count * ENTRY_SIZE
    path_cursor = path_blob_offset
    records: list[bytes] = []
    path_chunks: list[bytes] = []
    placed: list[tuple[int, dict[str, Any]]] = []
    for item in packed_items:
        offset = align_up(cursor, alignment)
        stored = item["payload"]
        path_bytes = item["path"].encode("ascii")
        records.append(
            ENTRY_STRUCT.pack(
                path_cursor,
                len(path_bytes),
                item["type_id"],
                item["method"],
                0,
                offset,
                len(stored),
                len(item["raw"]),
                item["crc32"],
                0,
            )
        )
        path_chunks.append(path_bytes)
        path_cursor += len(path_bytes)
        placed.append((offset, item))
        cursor = offset + len(stored)
    total_size = cursor if count else index_end
    if total_size > MAX_PACK_SIZE:
        raise DgpackError("entry_too_large", "pack exceeds 8 GiB reader limit")

    index = bytearray(index_size)
    INDEX_HEADER_STRUCT.pack_into(
        index, 0, count, path_blob_size, ENTRY_SIZE, 0
    )
    for i, record in enumerate(records):
        index[INDEX_HEADER_SIZE + i * ENTRY_SIZE:
              INDEX_HEADER_SIZE + (i + 1) * ENTRY_SIZE] = record
    path_blob = b"".join(path_chunks)
    index[path_blob_offset:] = path_blob
    index_crc = crc32_ieee(bytes(index))

    header_prefix = HEADER_PREFIX_STRUCT.pack(
        MAGIC,
        VERSION_MAJOR,
        VERSION_MINOR,
        HEADER_SIZE,
        FLAG_SORTED,
        count,
        index_offset,
        index_size,
        total_size,
        index_crc,
        alignment,
        0,
    )
    header_crc = crc32_ieee(header_prefix)
    header = header_prefix + struct.pack("<I", header_crc)
    assert len(header) == HEADER_SIZE

    buffer = bytearray(total_size)
    buffer[0:HEADER_SIZE] = header
    buffer[index_offset:index_offset + index_size] = index
    for offset, item in placed:
        payload = item["payload"]
        buffer[offset:offset + len(payload)] = payload
    data = bytes(buffer)

    summary = {
        "total_size": total_size,
        "alignment": alignment,
        "entry_count": count,
        "index_offset": index_offset,
        "index_size": index_size,
        "stored_entries": sum(
            1 for item in packed_items if item["method"] == COMPRESSION_STORED
        ),
        "zlib_entries": sum(
            1 for item in packed_items if item["method"] == COMPRESSION_ZLIB
        ),
        "raw_bytes": sum(len(item["raw"]) for item in packed_items),
        "stored_payload_bytes": sum(len(item["payload"]) for item in packed_items),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    return data, summary


def pack_manifest(
    manifest_path: Path | str,
    output_path: Path | str | None = None,
    *,
    root: Path | str | None = None,
    align: int | None = None,
    compression_override: str | None = None,
    level_override: int | None = None,
    verify: bool = True,
) -> dict[str, Any]:
    """Pack a manifest to a .dgpack file and return a summary dict."""
    data, summary = build_pack_bytes(
        manifest_path,
        root=root,
        align=align,
        compression_override=compression_override,
        level_override=level_override,
    )
    if verify:
        verify_pack(data)
    summary["manifest"] = str(manifest_path)
    if output_path is not None:
        out = Path(output_path)
        if out.parent and not out.parent.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(out)
        summary["output"] = str(out)
    return summary


# ---------------------------------------------------------------------------
# Parsing / verification
# ---------------------------------------------------------------------------


def _decode_payload(stored: bytes, entry: dict[str, Any]) -> bytes:
    compression = entry["compression_id"]
    raw_size = entry["raw_size"]
    if compression == COMPRESSION_STORED:
        if len(stored) != raw_size:
            raise DgpackError("size_mismatch", "stored size differs from raw_size")
        payload = stored
    elif compression == COMPRESSION_ZLIB:
        decompressor = zlib.decompressobj()
        try:
            payload = decompressor.decompress(stored, raw_size + 1)
            if len(payload) > raw_size:
                raise DgpackError(
                    "size_mismatch", "decompressed size exceeds declared raw_size"
                )
            if not decompressor.eof:
                raise DgpackError(
                    "decompress_failed", "truncated or oversized zlib stream"
                )
            tail = decompressor.flush()
        except zlib.error as exc:
            raise DgpackError("decompress_failed", f"zlib error: {exc}") from exc
        if tail:
            payload += tail
        if len(payload) != raw_size:
            raise DgpackError(
                "size_mismatch", "decompressed size differs from declared raw_size"
            )
        if decompressor.unused_data:
            raise DgpackError("decompress_failed", "trailing bytes after zlib stream")
        if decompressor.unconsumed_tail:
            raise DgpackError("decompress_failed", "unconsumed zlib input")
    else:
        raise DgpackError("unsupported_compression", "unknown entry compression")
    if crc32_ieee(payload) != entry["crc32"]:
        raise DgpackError("checksum_mismatch", f"payload CRC-32 mismatch for {entry['path']}")
    return payload


def parse_pack(data: bytes, *, check_payloads: bool = False) -> dict[str, Any]:
    """Validate and parse pack bytes; mirrors src/assets/dgpack.cpp checks."""
    size = len(data)
    if size < HEADER_SIZE:
        raise DgpackError(
            "truncated",
            f"buffer smaller than 64-byte dgpack header ({size} bytes)",
        )
    (
        magic,
        major,
        minor,
        header_size,
        flags,
        entry_count,
        index_offset,
        index_size,
        total_size,
        index_crc,
        alignment,
        reserved,
        header_crc,
    ) = HEADER_STRUCT.unpack_from(data, 0)
    if magic != MAGIC:
        raise DgpackError("bad_magic", "bad dgpack magic")
    if (major, minor) != (VERSION_MAJOR, VERSION_MINOR):
        raise DgpackError(
            "unsupported_version",
            f"unsupported dgpack version {major}.{minor} (expected 1.0)",
        )
    if header_size != HEADER_SIZE:
        raise DgpackError("bad_header", f"header_size is {header_size}, expected 64")
    if crc32_ieee(data[:60]) != header_crc:
        raise DgpackError("bad_header_checksum", "header CRC-32 mismatch")
    if reserved != 0:
        raise DgpackError("bad_header", "reserved header field must be 0")
    if flags & ~KNOWN_FLAGS:
        raise DgpackError("bad_header", f"unknown header flags 0x{flags:x}")
    _validate_alignment(alignment)
    if total_size > MAX_PACK_SIZE:
        raise DgpackError("entry_too_large", "pack total_size exceeds 8 GiB reader limit")
    if size < total_size:
        raise DgpackError(
            "truncated",
            f"pack truncated: total_size={total_size} but buffer has {size} bytes",
        )
    if size > total_size:
        raise DgpackError(
            "bad_header", f"trailing bytes after declared total_size ({size - total_size} extra)"
        )
    if index_offset < HEADER_SIZE or index_offset % 8 != 0:
        raise DgpackError("bad_header", "index_offset must be >= 64 and 8-byte aligned")
    if index_size < INDEX_HEADER_SIZE:
        raise DgpackError("bad_header", "index_size smaller than 16-byte index header")
    if index_offset > total_size or index_size > total_size - index_offset:
        raise DgpackError("bad_header", "index section extends beyond total_size")
    if crc32_ieee(data[index_offset:index_offset + index_size]) != index_crc:
        raise DgpackError("bad_index_checksum", "index CRC-32 mismatch")

    index = memoryview(data)[index_offset:index_offset + index_size]
    idx_count, path_blob_size, entry_record_size, index_reserved = (
        INDEX_HEADER_STRUCT.unpack_from(index, 0)
    )
    if index_reserved != 0:
        raise DgpackError("bad_index", "index reserved field must be 0")
    if entry_record_size != ENTRY_SIZE:
        raise DgpackError(
            "bad_index", f"entry_size is {entry_record_size}, expected 48"
        )
    if idx_count != entry_count:
        raise DgpackError(
            "bad_index",
            f"index entry count {idx_count} differs from header entry_count {entry_count}",
        )
    records_bytes = entry_count * ENTRY_SIZE
    if records_bytes > index_size - INDEX_HEADER_SIZE:
        raise DgpackError("bad_index", "entry table exceeds index_size")
    path_blob_offset = INDEX_HEADER_SIZE + records_bytes
    if path_blob_size != index_size - path_blob_offset:
        raise DgpackError("bad_index", "path_blob_size does not match index_size")

    index_end = index_offset + index_size
    data_start = align_up(index_end, alignment)
    sorted_flag = bool(flags & FLAG_SORTED)
    entries: list[dict[str, Any]] = []
    ranges: list[tuple[int, int]] = []
    seen: set[str] = set()
    previous_path: str | None = None
    for i in range(entry_count):
        base = INDEX_HEADER_SIZE + i * ENTRY_SIZE
        (
            path_offset,
            path_length,
            type_id,
            compression_id,
            entry_flags,
            offset,
            stored_size,
            raw_size,
            entry_crc,
            entry_reserved,
        ) = ENTRY_STRUCT.unpack_from(index, base)
        if entry_flags != 0 or entry_reserved != 0:
            raise DgpackError(
                "bad_index", f"entry {i} has non-zero flags/reserved"
            )
        if (
            path_offset < path_blob_offset
            or path_offset > index_size
            or path_length > index_size - path_offset
        ):
            raise DgpackError(
                "bad_index", f"entry {i} path range is outside path blob"
            )
        if path_length == 0 or path_length > MAX_PATH_LEN:
            raise DgpackError("bad_path", f"entry {i} path length is invalid")
        try:
            path_text = bytes(index[path_offset:path_offset + path_length]).decode("ascii")
        except UnicodeDecodeError as exc:
            raise DgpackError("bad_path", f"entry {i} path is not ASCII") from exc
        if not is_canonical_path(path_text):
            raise DgpackError(
                "bad_path", f"entry {i} path is not canonical: {path_text!r}"
            )
        if sorted_flag and previous_path is not None:
            if path_text == previous_path:
                raise DgpackError("duplicate_path", f"duplicate path: {path_text}")
            if path_text < previous_path:
                raise DgpackError(
                    "bad_index",
                    f"entries are not sorted but sorted flag is set (entry {i})",
                )
        previous_path = path_text
        if path_text in seen:
            raise DgpackError("duplicate_path", f"duplicate path: {path_text}")
        seen.add(path_text)
        if type_id > MAX_ASSET_TYPE:
            raise DgpackError("bad_index", f"entry {i} has invalid asset type {type_id}")
        if compression_id not in COMPRESSION_NAMES:
            raise DgpackError(
                "unsupported_compression",
                f"entry {i} uses unsupported compression {compression_id}",
            )
        if raw_size > MAX_RAW_SIZE:
            raise DgpackError("entry_too_large", f"entry {i} raw_size exceeds 1 GiB limit")
        if compression_id == COMPRESSION_STORED and stored_size != raw_size:
            raise DgpackError(
                "bad_index", f"entry {i} is stored but stored_size != raw_size"
            )
        if offset % alignment != 0:
            raise DgpackError(
                "bad_index", f"entry {i} payload offset is not aligned to data_alignment"
            )
        if offset < data_start:
            raise DgpackError(
                "bad_index", f"entry {i} payload overlaps header/index"
            )
        if offset > total_size or stored_size > total_size - offset:
            raise DgpackError("out_of_bounds", f"entry {i} payload extends beyond pack")
        if stored_size:
            ranges.append((offset, offset + stored_size))
        entries.append(
            {
                "path": path_text,
                "type": TYPE_NAMES[type_id],
                "type_id": type_id,
                "compression": COMPRESSION_NAMES[compression_id],
                "compression_id": compression_id,
                "flags": entry_flags,
                "offset": offset,
                "stored_size": stored_size,
                "raw_size": raw_size,
                "crc32": entry_crc,
            }
        )

    ranges.sort()
    for i in range(1, len(ranges)):
        if ranges[i][0] < ranges[i - 1][1]:
            raise DgpackError("bad_index", "entry payload ranges overlap")

    if check_payloads:
        for entry in entries:
            stored = data[entry["offset"]:entry["offset"] + entry["stored_size"]]
            _decode_payload(stored, entry)

    return {
        "header": {
            "magic": "DGPACK\\r\\n",
            "version": f"{major}.{minor}",
            "version_major": major,
            "version_minor": minor,
            "header_size": header_size,
            "flags": flags,
            "sorted": sorted_flag,
            "entry_count": entry_count,
            "index_offset": index_offset,
            "index_size": index_size,
            "total_size": total_size,
            "index_crc32": index_crc,
            "alignment": alignment,
            "header_crc32": header_crc,
        },
        "entries": entries,
    }


def verify_pack(data: bytes) -> dict[str, Any]:
    """Fully verify a pack (structure + payload CRC/decompression) and summarize."""
    parsed = parse_pack(data, check_payloads=True)
    header = parsed["header"]
    entries = parsed["entries"]
    stored_payload = sum(e["stored_size"] for e in entries)
    padding = header["total_size"] - HEADER_SIZE - header["index_size"] - stored_payload
    parsed["summary"] = {
        "total_size": header["total_size"],
        "entry_count": header["entry_count"],
        "stored_entries": sum(1 for e in entries if e["compression"] == "stored"),
        "zlib_entries": sum(1 for e in entries if e["compression"] == "zlib"),
        "raw_bytes": sum(e["raw_size"] for e in entries),
        "stored_payload_bytes": stored_payload,
        "padding_bytes": padding,
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    return parsed


def verify_pack_file(path: Path | str) -> dict[str, Any]:
    p = Path(path)
    try:
        data = p.read_bytes()
    except OSError as exc:
        raise DgpackError("io_error", f"cannot read pack {p}: {exc}") from exc
    return verify_pack(data)


def list_pack_file(path: Path | str) -> dict[str, Any]:
    p = Path(path)
    try:
        data = p.read_bytes()
    except OSError as exc:
        raise DgpackError("io_error", f"cannot read pack {p}: {exc}") from exc
    return parse_pack(data, check_payloads=False)


def extract_pack(
    data: bytes,
    out_dir: Path | str,
    *,
    paths: list[str] | None = None,
) -> list[str]:
    """Verify and extract entries (all, or only the requested normalized paths)."""
    parsed = verify_pack(data)
    entries = {e["path"]: e for e in parsed["entries"]}
    wanted: list[str]
    if paths:
        wanted = []
        for raw in paths:
            try:
                norm = normalize_path(raw)
            except DgpackError as exc:
                raise DgpackError("not_found", f"asset not found: {raw}") from exc
            if norm not in entries:
                raise DgpackError("not_found", f"asset not found: {raw}")
            wanted.append(norm)
    else:
        wanted = [e["path"] for e in parsed["entries"]]

    root = Path(out_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for path_text in wanted:
        entry = entries[path_text]
        stored = data[entry["offset"]:entry["offset"] + entry["stored_size"]]
        payload = _decode_payload(stored, entry)
        destination = (root / entry["path"]).resolve()
        try:
            destination.relative_to(root)
        except ValueError as exc:  # defensive: canonical paths cannot escape
            raise DgpackError("bad_path", f"refusing to extract {entry['path']!r}") from exc
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
        written.append(entry["path"])
    return written


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _print_entries(parsed: dict[str, Any]) -> None:
    print(
        f"{'TYPE':<8} {'COMP':<6} {'RAW':>9} {'STORED':>9} {'OFFSET':>9} "
        f"{'CRC32':>10}  PATH"
    )
    for entry in parsed["entries"]:
        print(
            f"{entry['type']:<8} {entry['compression']:<6} {entry['raw_size']:>9} "
            f"{entry['stored_size']:>9} {entry['offset']:>9} "
            f"{entry['crc32']:08x}  {entry['path']}"
        )


def _cmd_pack(args: argparse.Namespace) -> int:
    summary = pack_manifest(
        args.manifest,
        args.output,
        root=args.root,
        align=args.align,
        compression_override=args.compression,
        level_override=args.level,
        verify=not args.no_verify,
    )
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    elif not args.quiet:
        print(
            f"PACKED {summary.get('output', '<memory>')} entries={summary['entry_count']} "
            f"stored={summary['stored_entries']} zlib={summary['zlib_entries']} "
            f"raw_bytes={summary['raw_bytes']} stored_bytes={summary['stored_payload_bytes']} "
            f"total_size={summary['total_size']} alignment={summary['alignment']} "
            f"sha256={summary['sha256']}"
        )
    return 0


def _cmd_list(args: argparse.Namespace) -> int:
    parsed = list_pack_file(args.pack)
    if args.json:
        print(json.dumps(parsed, indent=2, sort_keys=True))
    else:
        header = parsed["header"]
        print(
            f"PACK {args.pack} version={header['version']} entries={header['entry_count']} "
            f"alignment={header['alignment']} index={header['index_size']} bytes "
            f"total={header['total_size']} bytes"
        )
        _print_entries(parsed)
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    result = verify_pack_file(args.pack)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    elif not args.quiet:
        summary = result["summary"]
        print(
            f"OK {args.pack} entries={summary['entry_count']} "
            f"stored={summary['stored_entries']} zlib={summary['zlib_entries']} "
            f"raw_bytes={summary['raw_bytes']} stored_bytes={summary['stored_payload_bytes']} "
            f"padding_bytes={summary['padding_bytes']} total_size={summary['total_size']} "
            f"sha256={summary['sha256']}"
        )
    return 0


def _cmd_extract(args: argparse.Namespace) -> int:
    p = Path(args.pack)
    try:
        data = p.read_bytes()
    except OSError as exc:
        raise DgpackError("io_error", f"cannot read pack {p}: {exc}") from exc
    written = extract_pack(data, args.out_dir, paths=args.path or None)
    if args.json:
        print(json.dumps({"extracted": written, "count": len(written)}, indent=2))
    else:
        print(f"EXTRACTED {len(written)} entries to {args.out_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dgpack.py",
        description="Pack/list/verify/extract .dgpack v1.0 converted asset bundles",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_pack = sub.add_parser("pack", help="pack a JSON manifest into a .dgpack file")
    p_pack.add_argument("manifest")
    p_pack.add_argument("-o", "--output", required=True)
    p_pack.add_argument("--root", default=None, help="base dir for manifest sources")
    p_pack.add_argument("--align", type=int, default=None, help="override alignment")
    p_pack.add_argument(
        "--compression",
        choices=("auto", "stored", "zlib"),
        default=None,
        help="override compression mode for all entries",
    )
    p_pack.add_argument("--level", type=int, default=None, help="override zlib level 0..9")
    p_pack.add_argument("--no-verify", action="store_true")
    p_pack.add_argument("--json", action="store_true")
    p_pack.add_argument("--quiet", action="store_true")
    p_pack.set_defaults(func=_cmd_pack)

    p_list = sub.add_parser("list", help="list entries in a pack (index only)")
    p_list.add_argument("pack")
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=_cmd_list)

    p_verify = sub.add_parser("verify", help="verify structure and all payloads")
    p_verify.add_argument("pack")
    p_verify.add_argument("--json", action="store_true")
    p_verify.add_argument("--quiet", action="store_true")
    p_verify.set_defaults(func=_cmd_verify)

    p_extract = sub.add_parser("extract", help="verify and extract entries to a dir")
    p_extract.add_argument("pack")
    p_extract.add_argument("out_dir")
    p_extract.add_argument("--path", action="append", default=None)
    p_extract.add_argument("--json", action="store_true")
    p_extract.set_defaults(func=_cmd_extract)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except DgpackError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
