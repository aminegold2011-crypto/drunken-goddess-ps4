#!/usr/bin/env python3
"""Build the Drunken Goddess audio asset inventory from the original UE5 build.

The script reads the shipped IoStore containers (``*.utoc``/``*.ucas``) and the
legacy ``*.pak`` directly; it never writes original media into the repository.
Only derived metadata is emitted to the JSON inventory.

Inputs that require external handling:
  * Main IoStore blocks are Oodle-compressed.  Either pass decoded per-block
    files with ``--blocks-dir`` (``<block_index>.bin``) or an extracted chunk
    tree with ``--chunks-root`` (``<root>/main/<rel_path>``, the layout written
    by ``tools/ue5/extract_original.py extract-chunks``).  The small global
    container is stored raw and is read directly.
  * Optional ``--decode-verify`` runs an external ``vgmstream-cli`` to decode
    Bink Audio UEBA streams to PCM16 WAV in a temporary directory.  The
    temporary audio is deleted after hashing/stats are collected.

Examples (run from the repository root):
  python tools/audio/audio_inventory.py \
      --blocks-dir C:/dgps4-cache/extracted/ue5/blocks \
      --out analysis/audio/audio_inventory.json

  python tools/audio/audio_inventory.py \
      --blocks-dir C:/dgps4-cache/extracted/ue5/blocks \
      --vgmstream-cli C:/tools/vgmstream/vgmstream-cli.exe \
      --decode-verify --decode-all --jobs 4 \
      --out analysis/audio/audio_inventory.json
"""

from __future__ import annotations

import argparse
import array
import collections
import concurrent.futures
import hashlib
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave as wavemod
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.iostore import package_index as pi  # noqa: E402
from tools.ue5 import pak_legacy_parser as pak_parser  # noqa: E402

GAME = "PUKEY_GODDESS_SHOT_TRICK"
DEFAULT_PAKS_DIR = Path(r"C:\dgps4-cache\original") / GAME / "Content" / "Paks"
DEFAULT_OUT = Path("analysis/audio/audio_inventory.json")
GAME_AUDIO_PREFIX = f"{GAME}/Content/Bacchus/Audio/"
GAME_MOVIE_PREFIX = f"{GAME}/Content/Bacchus/Movie/"
VRE_UI_PREFIX = "Engine/Content/VREditor/Sounds/UI/"
ENGINE_SOUNDS_PREFIX = "Engine/Content/EngineSounds/"

AUDIO_ROOTS = (GAME_AUDIO_PREFIX, VRE_UI_PREFIX, ENGINE_SOUNDS_PREFIX)
SOUND_CLASS_NAMES = {"SC_BGM", "SC_SE", "SC_Voice", "SC_Master"}
MEDIA_ASSET_CLASSES = ("FileMediaSource", "MediaPlayer", "MediaTexture")
AUDIO_COMMAND_CLASSES = {
    "BCS_ChobiCommand_PlayBGM",
    "BCS_ChobiCommand_PlaySE",
    "BCS_ChobiCommand_StopBGM",
    "BCS_ChobiCommand_VoiceSyncDialogue",
}
LOOSE_AUDIO_EXTENSIONS = (
    ".wem",
    ".ogg",
    ".binka",
    ".bnk",
    ".wav",
    ".mp3",
    ".fsb",
    ".at9",
    ".acb",
    ".awb",
    ".opus",
    ".flac",
    ".bk2",
    ".usm",
)

SCHEMA = "dg.audio_inventory.v1"


class FormatError(RuntimeError):
    """Raised when an analyzed archive structure does not match expectations."""


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def round_s(value: float, digits: int = 6) -> float:
    return round(float(value), digits)


def sorted_counter(counter: collections.Counter, key=str) -> dict:
    return {str(k): int(v) for k, v in sorted(counter.items(), key=lambda kv: key(kv[0]))}


def audio_root_kind(rel_path: str) -> str | None:
    if rel_path.startswith(GAME_AUDIO_PREFIX):
        return "game_audio"
    if rel_path.startswith(VRE_UI_PREFIX):
        return "vre_ui_audio"
    if rel_path.startswith(ENGINE_SOUNDS_PREFIX):
        return "engine_sounds"
    return None


def wave_category(package_path: str) -> str:
    if package_path.startswith(VRE_UI_PREFIX):
        return "Engine/UI"
    if package_path.startswith(GAME_AUDIO_PREFIX):
        rel = package_path[len(GAME_AUDIO_PREFIX) : -len(".uasset")]
        parts = rel.split("/")
        if parts[0] == "SE" and len(parts) >= 3 and parts[1] == "Footstep":
            return "SE/Footstep"
        return parts[0]
    return "Other"


# --------------------------------------------------------------------------- #
# Chunk reader: decoded block directory, extracted chunks, or raw UCAS blocks
# --------------------------------------------------------------------------- #


class ChunkStore:
    def __init__(
        self,
        toc: pi.Toc,
        ucas_path: Path,
        blocks_dir: Path | None,
        chunks_root: Path | None,
        rel_by_chunk: dict[int, str],
    ) -> None:
        self.toc = toc
        self.ucas_path = ucas_path
        self.blocks_dir = blocks_dir
        self.chunks_root = chunks_root
        self.rel_by_chunk = rel_by_chunk
        self.block_size = toc.header.compression_block_size
        # File handles are per-thread so the store can be used by decode workers.
        self._local = threading.local()

    def close(self) -> None:
        for attr in ("ucas_handle", "block_handle"):
            handle = getattr(self._local, attr, None)
            if handle:
                handle.close()
                setattr(self._local, attr, None)

    def _get_ucas(self):
        handle = getattr(self._local, "ucas_handle", None)
        if handle is None:
            handle = open(self.ucas_path, "rb")
            self._local.ucas_handle = handle
        return handle

    def _read_block_slice(self, block_idx: int, inner: int, length: int) -> bytes:
        block = self.toc.blocks[block_idx]
        if inner < 0 or length < 0 or inner + length > block.uncompressed_size:
            raise FormatError(
                f"block {block_idx}: slice [{inner}:{inner + length}] outside "
                f"uncompressed size {block.uncompressed_size}"
            )
        if self.blocks_dir is not None:
            block_file = self.blocks_dir / f"{block_idx}.bin"
            if block_file.is_file():
                if getattr(self._local, "block_index", None) != block_idx:
                    old_handle = getattr(self._local, "block_handle", None)
                    if old_handle:
                        old_handle.close()
                    self._local.block_handle = open(block_file, "rb")
                    self._local.block_index = block_idx
                self._local.block_handle.seek(inner)
                data = self._local.block_handle.read(length)
                if len(data) != length:
                    raise FormatError(f"short read from decoded block {block_file}")
                return data
            if block.method_index != 0:
                raise FormatError(
                    f"decoded block {block_file} missing for Oodle block {block_idx}; "
                    "provide a complete --blocks-dir or --chunks-root"
                )
        if block.method_index != 0:
            method = (
                self.toc.compression_methods[block.method_index - 1]
                if 0 < block.method_index <= len(self.toc.compression_methods)
                else f"#{block.method_index}"
            )
            raise FormatError(
                f"block {block_idx} uses compression {method}; an Oodle decoder or "
                "--blocks-dir/--chunks-root is required"
            )
        handle = self._get_ucas()
        handle.seek(block.offset + inner)
        data = handle.read(length)
        if len(data) != length:
            raise FormatError(f"short read from UCAS at block {block_idx}")
        return data

    def _read_via_blocks(self, chunk_index: int) -> bytes:
        if not 0 <= chunk_index < len(self.toc.chunk_ids):
            raise FormatError(f"chunk index {chunk_index} out of range")
        logical_offset = self.toc.offsets[chunk_index]
        remaining = self.toc.lengths[chunk_index]
        if remaining == 0:
            return b""
        block_idx = logical_offset // self.block_size
        inner = logical_offset % self.block_size
        out = bytearray()
        while remaining > 0:
            if block_idx >= len(self.toc.blocks):
                raise FormatError(f"chunk {chunk_index} extends past block table")
            block = self.toc.blocks[block_idx]
            take = min(remaining, self.block_size - inner, block.uncompressed_size - inner)
            if take <= 0:
                raise FormatError(f"chunk {chunk_index}: invalid block span at block {block_idx}")
            out += self._read_block_slice(block_idx, inner, take)
            remaining -= take
            block_idx += 1
            inner = 0
        return bytes(out)

    def read(self, chunk_index: int) -> bytes:
        if self.chunks_root is not None:
            rel_path = self.rel_by_chunk.get(chunk_index)
            if rel_path:
                candidate = self.chunks_root / "main" / Path(*rel_path.split("/"))
                if candidate.is_file():
                    return candidate.read_bytes()
        return self._read_via_blocks(chunk_index)


# --------------------------------------------------------------------------- #
# Zen package parsing (FZenPackage header, name batch, imports, exports)
# --------------------------------------------------------------------------- #


def parse_name_batch(data: bytes, pos: int) -> tuple[list[str], int]:
    """Parse FZenPackage's name batch (also used by global ScriptObjects)."""
    if pos + 4 > len(data):
        raise FormatError("name batch header out of range")
    count = struct.unpack_from("<i", data, pos)[0]
    pos += 4
    if count == 0:
        return [], pos
    if count < 0 or pos + 4 > len(data):
        raise FormatError(f"invalid name batch count {count}")
    char_bytes = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    # Remaining entry headers/hash tables: 8 bytes + count * 8 bytes.
    if pos + 8 + count * 8 > len(data):
        raise FormatError("name batch hash table out of range")
    pos += 8 + count * 8
    if pos + count * 2 > len(data):
        raise FormatError("name batch header array out of range")
    headers: list[tuple[bool, int]] = []
    for _ in range(count):
        b0 = data[pos]
        b1 = data[pos + 1]
        pos += 2
        headers.append((bool(b0 & 0x80), ((b0 & 0x7F) << 8) | b1))
    out: list[str] = []
    if (
        char_bytes <= 128 * 1024
        and not any(utf16 for utf16, _ in headers)
        and sum(length for _, length in headers) == char_bytes
    ):
        blob = data[pos : pos + char_bytes]
        cursor = 0
        for _, length in headers:
            out.append(blob[cursor : cursor + length].decode("utf-8", "replace"))
            cursor += length
        pos += char_bytes
    else:
        for utf16, length in headers:
            if utf16:
                if pos % 2:
                    pos += 1
                out.append(data[pos : pos + 2 * length].decode("utf-16le", "replace"))
                pos += 2 * length
            else:
                out.append(data[pos : pos + length].decode("utf-8", "replace"))
                pos += length
    return out, pos


def parse_imported_package_names(
    data: bytes, offset: int, header_size: int
) -> tuple[list[str], str]:
    """Parse the FZenPackage imported-package-names region.

    Reverse-engineered layout (validated across every main-package .uasset):
      u32 count, u32 total_string_bytes, u64 fixed (0x00000000c1640000),
      count * u64 hashes, count * u16 BE length words (bit 0x8000 = UTF-16),
      concatenated string bytes, count * 4 trailing bytes.
    """
    if offset <= 0 or offset + 8 > header_size:
        return [], "empty"
    if offset + 8 > len(data):
        raise FormatError("imported package names offset past end of chunk")
    count, total = struct.unpack_from("<II", data, offset)
    if count == 0:
        return [], "empty"
    cursor = offset + 8
    expected_end = header_size
    fixed = struct.unpack_from("<Q", data, cursor)[0]
    cursor += 8
    cursor += 8 * count  # imported package ID hashes
    if cursor + 2 * count > header_size:
        raise FormatError("imported package names length table out of range")
    lengths = list(struct.unpack_from(f">{count}H", data, cursor))
    cursor += 2 * count
    if cursor + total + 4 * count > header_size:
        raise FormatError("imported package names string area out of range")
    chars = data[cursor : cursor + total]
    cursor += total
    trailing = data[cursor : cursor + 4 * count]
    cursor += 4 * count
    names: list[str] = []
    q = 0
    for value in lengths:
        if value & 0x8000:
            nbytes = (value & 0x7FFF) * 2
            if q + nbytes > total:
                raise FormatError("UTF-16 imported package name overruns string area")
            names.append(chars[q : q + nbytes].decode("utf-16le", "replace"))
        else:
            nbytes = value
            if q + nbytes > total:
                raise FormatError("UTF-8 imported package name overruns string area")
            names.append(chars[q : q + nbytes].decode("utf-8", "replace"))
        q += nbytes
    if q != total or cursor != expected_end:
        raise FormatError(
            f"imported package names region mismatch: consumed {cursor}, "
            f"strings {q}/{total}, header_size {expected_end}, fixed {fixed:#x}, "
            f"trail={trailing.hex()}"
        )
    return names, "ok"


def parse_zen_package(
    data: bytes, so_map: dict[int, str], package_path: str
) -> dict:
    if len(data) < 0x3C:
        raise FormatError(f"{package_path}: too small for Zen package header")
    header_size = struct.unpack_from("<I", data, 4)[0]
    if header_size < 0x3C or header_size > len(data):
        raise FormatError(f"{package_path}: invalid Zen HeaderSize {header_size}")
    fields = struct.unpack_from("<9i", data, 0x18)
    names, names_end = parse_name_batch(data, 0x3C)
    export_map_offset = fields[2]
    cell_import_map_offset = fields[7]
    if export_map_offset < 0 or cell_import_map_offset < export_map_offset:
        raise FormatError(f"{package_path}: invalid export map offsets {fields}")
    span = cell_import_map_offset - export_map_offset
    if span % 72:
        raise FormatError(f"{package_path}: export map span {span} not a multiple of 72")
    exports: list[dict] = []
    for index in range(span // 72):
        offset = export_map_offset + index * 72
        serial_offset, serial_size, object_name, outer, class_idx, super_idx = (
            struct.unpack_from("<QQQQQQ", data, offset)
        )
        name_index = object_name & 0x3FFFFFFF
        export_name = names[name_index] if name_index < len(names) else None
        class_name = so_map.get(class_idx)
        exports.append(
            {
                "index": index,
                "name": export_name,
                "class": class_name,
                "class_index": class_idx,
                "outer": outer,
                "super_index": super_idx,
                "serial_offset": serial_offset,
                "serial_size": serial_size,
            }
        )
    imports, import_kind = parse_imported_package_names(data, fields[6], header_size)
    return {
        "header_size": header_size,
        "fields": fields,
        "names": names,
        "names_end": names_end,
        "exports": exports,
        "imports": imports,
        "import_kind": import_kind,
    }


def parse_global_script_objects(data: bytes) -> tuple[list[str], dict[int, str]]:
    names, pos = parse_name_batch(data, 0)
    if pos + 4 > len(data):
        raise FormatError("global ScriptObjects count out of range")
    count = struct.unpack_from("<i", data, pos)[0]
    pos += 4
    expected = pos + count * 32
    if count < 0 or expected != len(data):
        raise FormatError(
            f"global ScriptObjects layout mismatch: {count} entries, "
            f"expected end {expected}, actual {len(data)}"
        )
    objects: dict[int, str] = {}
    for _ in range(count):
        object_name, global_index, _outer, _cdo = struct.unpack_from("<QQQQ", data, pos)
        pos += 32
        name_index = object_name & 0x3FFFFFFF
        objects[global_index] = names[name_index] if name_index < len(names) else "?"
    return names, objects


# --------------------------------------------------------------------------- #
# SoundWave (ABEU + bulk map) parsing
# --------------------------------------------------------------------------- #


def parse_wave_package(
    data: bytes,
    z: dict,
    package_path: str,
    category: str,
    ubulk_chunk: int | None,
    ubulk_size: int | None,
    package_index: int,
) -> list[dict]:
    """Parse all SoundWave exports in a single package via the bulk-data map."""
    header_size = z["header_size"]
    names = z["names"]
    imports = z["imports"]
    sound_exports = [e for e in z["exports"] if e["class"] == "SoundWave"]
    if not sound_exports:
        return []
    if len(names) < 2 or not names[-1].startswith("/"):
        raise FormatError(f"{package_path}: unexpected SoundWave name batch {names!r}")

    pos = z["names_end"]
    if pos + 8 > len(data):
        raise FormatError(f"{package_path}: missing bulk-map padding field")
    pad_count = struct.unpack_from("<Q", data, pos)[0]
    pos += 8
    if pad_count > len(data) - pos:
        raise FormatError(f"{package_path}: bulk-map padding {pad_count} out of range")
    pos += pad_count
    if pos + 8 > len(data):
        raise FormatError(f"{package_path}: missing bulk-map size field")
    map_size = struct.unpack_from("<Q", data, pos)[0]
    pos += 8
    if map_size % 32:
        raise FormatError(f"{package_path}: bulk-map size {map_size} not a multiple of 32")
    if pos + map_size > len(data):
        raise FormatError(f"{package_path}: bulk-map entries exceed package chunk")
    entry_count = map_size // 32
    entries: list[tuple[int, int, int, int]] = []
    for index in range(entry_count):
        serial_offset, duplicate_offset, serial_size, flags = struct.unpack_from(
            "<QQQQ", data, pos + index * 32
        )
        entries.append((serial_offset, duplicate_offset, serial_size, flags))

    # Bulk-map entries are grouped per export: one inline entry (flag 0x40)
    # followed by that export's streaming entries (frames in .ubulk).
    groups: list[list[tuple[int, int, int, int]]] = []
    current: list[tuple[int, int, int, int]] | None = None
    for entry in entries:
        if entry[3] & 0x40:
            current = [entry]
            groups.append(current)
        else:
            if current is None:
                raise FormatError(f"{package_path}: streaming bulk entry without inline header")
            current.append(entry)
    if len(groups) != len(sound_exports):
        raise FormatError(
            f"{package_path}: bulk-map inline groups {len(groups)} != "
            f"SoundWave exports {len(sound_exports)}"
        )

    internal_path = names[-1]
    sound_class_imports = sorted(
        {name for name in imports if name.rsplit("/", 1)[-1] in SOUND_CLASS_NAMES}
    )
    if len(sound_class_imports) > 1:
        raise FormatError(f"{package_path}: multiple SoundClass imports {sound_class_imports}")
    sound_class = (
        sound_class_imports[0].rsplit("/", 1)[-1] if sound_class_imports else None
    )
    extra_imports = [name for name in imports if name not in sound_class_imports]

    records: list[dict] = []
    for export_index, (export, group) in enumerate(zip(sound_exports, groups)):
        inline = group[0]
        streaming = group[1:]
        if inline[2] != 28:
            raise FormatError(
                f"{package_path}#{export_index}: inline ABEU entry size {inline[2]} != 28"
            )
        if not streaming:
            raise FormatError(f"{package_path}#{export_index}: no streaming entries")
        inline_offset = header_size + export["serial_offset"] + inline[0]
        if inline_offset < 0 or inline_offset + 28 > len(data):
            raise FormatError(f"{package_path}#{export_index}: inline ABEU offset out of range")
        header = data[inline_offset : inline_offset + 28]
        (
            magic,
            version,
            channels,
            reserved,
            sample_rate,
            num_samples,
            max_frame_size,
            flags,
            data_size,
            seek_entries,
            frames_per_seek,
        ) = struct.unpack("<4sBBHiiHHIHH", header)
        if magic != b"ABEU":
            raise FormatError(
                f"{package_path}#{export_index}: bad ABEU magic {magic!r} at {inline_offset}"
            )
        if reserved != 0:
            raise FormatError(f"{package_path}#{export_index}: ABEU reserved={reserved}")
        if version != 1:
            raise FormatError(f"{package_path}#{export_index}: unsupported ABEU version {version}")
        if channels not in (1, 2):
            raise FormatError(f"{package_path}#{export_index}: unsupported channels {channels}")
        if sample_rate not in (44100, 48000):
            raise FormatError(
                f"{package_path}#{export_index}: unsupported sample rate {sample_rate}"
            )
        if num_samples <= 0 or max_frame_size <= 0:
            raise FormatError(f"{package_path}#{export_index}: invalid ABEU frame fields")

        ranges = [(entry[0], entry[2]) for entry in streaming]
        streaming_bytes = sum(size for _, size in ranges)
        expected_data_size = streaming_bytes - 15 * len(streaming) + 28
        if data_size != expected_data_size:
            raise FormatError(
                f"{package_path}#{export_index}: ABEU data_size {data_size} != "
                f"stream bytes formula {expected_data_size}"
            )
        if ubulk_size is not None:
            for offset, size in ranges:
                if offset < 0 or size < 0 or offset + size > ubulk_size:
                    raise FormatError(
                        f"{package_path}#{export_index}: streaming range "
                        f"[{offset}:{offset + size}] outside .ubulk size {ubulk_size}"
                    )
            if len(sound_exports) == 1:
                cursor = 0
                for offset, size in ranges:
                    if offset != cursor:
                        raise FormatError(
                            f"{package_path}#{export_index}: non-contiguous .ubulk ranges"
                        )
                    cursor += size
                if cursor != ubulk_size:
                    raise FormatError(
                        f"{package_path}#{export_index}: ranges cover {cursor} of "
                        f".ubulk size {ubulk_size}"
                    )

        record = {
            "package_path": package_path,
            "export_index": export_index,
            "export_name": export["name"],
            "internal_path": internal_path,
            "category": category,
            "sound_class": sound_class,
            "abeu": {
                "version": version,
                "channels": channels,
                "sample_rate": sample_rate,
                "frames": num_samples,
                "max_frame_size": max_frame_size,
                "flags": flags,
                "data_size": data_size,
                "seek_entries": seek_entries,
                "frames_per_seek": frames_per_seek,
            },
            "duration_s": round_s(num_samples / sample_rate, 6),
            "streaming_chunks": len(streaming),
            "streaming_bytes": streaming_bytes,
            "ubulk_bytes": ubulk_size,
            # Internal-only fields stripped before JSON serialization:
            "_package_index": package_index,
            "_header_bytes": header,
            "_ranges": ranges,
            "_ubulk_chunk": ubulk_chunk,
        }
        if extra_imports:
            record["extra_imports"] = extra_imports
        records.append(record)
    return records


# --------------------------------------------------------------------------- #
# MP4 (ISO BMFF) metadata parser
# --------------------------------------------------------------------------- #


def _iter_mp4_boxes(data: bytes, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        size, typ = struct.unpack_from(">I4s", data, pos)
        header = 8
        if size == 1:
            if pos + 16 > end:
                raise FormatError("MP4: truncated largesize box")
            size = struct.unpack_from(">Q", data, pos + 8)[0]
            header = 16
        elif size == 0:
            size = end - pos
        if size < header or pos + size > end:
            raise FormatError(f"MP4: invalid box {typ!r} size {size} at {pos} (end {end})")
        yield pos, size, typ, header
        pos += size
    if pos != end:
        raise FormatError(f"MP4: {end - pos} trailing bytes at {pos}")


def _parse_mp4_stsd(data: bytes, box_start: int, size: int, header: int) -> list[dict]:
    body = box_start + header
    _version_flags, count = struct.unpack_from(">II", data, body)
    cursor = body + 8
    entries: list[dict] = []
    for _ in range(count):
        if cursor + 8 > box_start + size:
            raise FormatError("MP4: truncated stsd entry header")
        entry_size, fourcc = struct.unpack_from(">I4s", data, cursor)
        if entry_size < 8 or cursor + entry_size > box_start + size:
            raise FormatError(f"MP4: invalid stsd entry {fourcc!r} size {entry_size}")
        entry: dict = {"fourcc": fourcc.decode("latin-1"), "size": entry_size}
        entry_body = cursor + 8
        if fourcc in (
            b"mp4a",
            b"alac",
            b"ac-3",
            b"ec-3",
            b"Opus",
            b"fLaC",
            b"samr",
            b"sawb",
        ):
            if entry_size >= 36:
                (
                    version,
                    _revision,
                    _vendor,
                    channels,
                    bits,
                    _compression_id,
                    _packet_size,
                    sample_rate_fixed,
                ) = struct.unpack_from(">HHIHHHHI", data, entry_body + 8)
                entry.update(
                    {
                        "kind": "audio",
                        "sample_entry_version": version,
                        "channels": channels,
                        "bits_per_sample": bits,
                        "sample_rate": sample_rate_fixed >> 16,
                    }
                )
                extra = 16 if version == 1 else 36 if version == 2 else 0
                child_start = entry_body + 28 + extra
                if child_start < cursor + entry_size:
                    entry["child_boxes"] = [
                        typ.decode("latin-1")
                        for _, _, typ, _ in _iter_mp4_boxes(data, child_start, cursor + entry_size)
                    ]
            else:
                entry["kind"] = "audio_short"
        elif fourcc in (b"avc1", b"avc3", b"hev1", b"hvc1", b"mp4v", b"vp09", b"av01"):
            if entry_size >= 86:
                width, height = struct.unpack_from(">HH", data, entry_body + 24)
                entry.update({"kind": "video", "width": width, "height": height})
            else:
                entry["kind"] = "video_short"
        else:
            entry["kind"] = "other"
        entries.append(entry)
        cursor += entry_size
    return entries


def _parse_mp4_trak(data: bytes, trak_start: int, trak_size: int, trak_header: int) -> dict:
    track: dict = {
        "tkhd": None,
        "mdhd": None,
        "handler": None,
        "stsd": [],
        "elst": None,
    }
    for off, size, typ, header in _iter_mp4_boxes(data, trak_start + trak_header, trak_start + trak_size):
        body = off + header
        if typ == b"tkhd":
            version = data[body]
            track_id = struct.unpack_from(">I", data, body + (12 if version == 0 else 20))[0]
            width_fixed, height_fixed = struct.unpack_from(">II", data, off + size - 8)
            track["tkhd"] = {
                "track_id": track_id,
                "width": width_fixed >> 16,
                "height": height_fixed >> 16,
            }
        elif typ == b"edts":
            entries: list[dict] = []
            for eoff, esize, etyp, eheader in _iter_mp4_boxes(data, body, off + size):
                if etyp != b"elst":
                    continue
                ebody = eoff + eheader
                version = data[ebody]
                count = struct.unpack_from(">I", data, ebody + 4)[0]
                ep = ebody + 8
                for _ in range(count):
                    if version == 0:
                        seg_dur, media_time, rate_i, rate_f = struct.unpack_from(
                            ">IiHH", data, ep
                        )
                        ep += 12
                    else:
                        seg_dur, media_time, rate_i, rate_f = struct.unpack_from(
                            ">QqHH", data, ep
                        )
                        ep += 20
                    entries.append(
                        {
                            "segment_duration": seg_dur,
                            "media_time": media_time,
                            "rate": rate_i + rate_f / 65536.0,
                        }
                    )
            track["elst"] = entries
        elif typ == b"mdia":
            for doff, dsize, dtyp, dheader in _iter_mp4_boxes(data, body, off + size):
                dbody = doff + dheader
                if dtyp == b"mdhd":
                    version = data[dbody]
                    if version == 0:
                        _ct, _mt, timescale, duration = struct.unpack_from(">IIII", data, dbody + 4)
                    else:
                        _ct, _mt, timescale, duration = struct.unpack_from(">QQIQ", data, dbody + 4)
                    track["mdhd"] = {
                        "timescale": timescale,
                        "duration": duration,
                        "duration_s": duration / timescale if timescale else None,
                    }
                elif dtyp == b"hdlr":
                    track["handler"] = data[dbody + 8 : dbody + 12].decode("latin-1")
                elif dtyp == b"minf":
                    for foff, fsize, ftyp, fheader in _iter_mp4_boxes(data, dbody, doff + dsize):
                        if ftyp != b"stbl":
                            continue
                        for soff, ssize, styp, sheader in _iter_mp4_boxes(
                            data, foff + fheader, foff + fsize
                        ):
                            if styp == b"stsd":
                                track["stsd"].extend(
                                    _parse_mp4_stsd(data, soff, ssize, sheader)
                                )
    return track


def parse_mp4_metadata(data: bytes) -> dict:
    mvhd = None
    major_brand = None
    tracks: list[dict] = []
    for off, size, typ, header in _iter_mp4_boxes(data, 0, len(data)):
        body = off + header
        if typ == b"ftyp":
            if size >= header + 4:
                major_brand = data[body : body + 4].decode("latin-1")
        elif typ == b"moov":
            for moff, msize, mtyp, mheader in _iter_mp4_boxes(data, body, off + size):
                mbody = moff + mheader
                if mtyp == b"mvhd":
                    version = data[mbody]
                    if version == 0:
                        timescale, duration = struct.unpack_from(">II", data, mbody + 12)
                    else:
                        timescale, duration = struct.unpack_from(">IQ", data, mbody + 20)
                    mvhd = {
                        "timescale": timescale,
                        "duration": duration,
                        "duration_s": duration / timescale if timescale else None,
                    }
                elif mtyp == b"trak":
                    tracks.append(_parse_mp4_trak(data, moff, msize, mheader))
    if mvhd is None:
        raise FormatError("MP4: missing moov/mvhd")
    for track in tracks:
        mdhd = track.get("mdhd")
        if not mdhd or not mdhd["timescale"]:
            raise FormatError("MP4: track missing mdhd")
        if track.get("elst") is not None and mvhd["timescale"]:
            duration_s = sum(e["segment_duration"] for e in track["elst"]) / mvhd["timescale"]
        else:
            duration_s = mdhd["duration_s"]
        track["duration_s"] = duration_s

    codec_map = {
        "avc1": "h264",
        "avc3": "h264",
        "hev1": "hevc",
        "hvc1": "hevc",
        "mp4v": "mpeg4",
        "vp09": "vp9",
        "av01": "av1",
        "mp4a": "aac",
        "alac": "alac",
        "Opus": "opus",
        "fLaC": "flac",
    }
    video_tracks: list[dict] = []
    audio_tracks: list[dict] = []
    for track in tracks:
        handler = track.get("handler")
        stsd = track.get("stsd") or []
        if not stsd:
            continue
        entry = stsd[0]
        fourcc = entry["fourcc"]
        codec = codec_map.get(fourcc, fourcc)
        info = {
            "fourcc": fourcc,
            "codec": codec,
            "duration_s": round_s(track["duration_s"], 6),
        }
        if handler == "vide":
            info.update(
                {
                    "width": entry.get("width") or (track.get("tkhd") or {}).get("width"),
                    "height": entry.get("height") or (track.get("tkhd") or {}).get("height"),
                }
            )
            video_tracks.append(info)
        elif handler == "soun":
            info.update(
                {
                    "sample_rate_hz": entry.get("sample_rate"),
                    "channels": entry.get("channels"),
                    "bits_per_sample": entry.get("bits_per_sample"),
                    "sample_entry_version": entry.get("sample_entry_version"),
                }
            )
            audio_tracks.append(info)
    duration_candidates = [t["duration_s"] for t in tracks if t.get("duration_s") is not None]
    format_duration = max(duration_candidates) if duration_candidates else None
    return {
        "major_brand": major_brand,
        "mvhd_timescale": mvhd["timescale"],
        "mvhd_duration_s": round_s(mvhd["duration_s"], 6) if mvhd["duration_s"] is not None else None,
        "format_duration_s": round_s(format_duration, 6) if format_duration is not None else None,
        "video_tracks": video_tracks,
        "audio_tracks": audio_tracks,
    }


# --------------------------------------------------------------------------- #
# FileMediaSource URL extraction
# --------------------------------------------------------------------------- #


def extract_media_source_url(data: bytes, export: dict, header_size: int) -> tuple[str | None, str | None]:
    start = header_size + export["serial_offset"]
    end = start + export["serial_size"]
    if start < 0 or end > len(data):
        return None, "export data outside package"
    payload = data[start:end]
    marker = b"./Bacchus/Movie/"
    index = payload.find(marker)
    if index < 0:
        return None, "url marker not found in export data"
    if index >= 4:
        declared = struct.unpack_from("<i", payload, index - 4)[0]
        if 1 <= declared <= len(payload) - index and payload[index + declared - 1] == 0:
            return payload[index : index + declared - 1].decode("utf-8", "replace"), None
    end_index = payload.find(b"\x00", index)
    if end_index < 0:
        return None, "url not NUL-terminated"
    return payload[index:end_index].decode("utf-8", "replace"), None


# --------------------------------------------------------------------------- #
# Decode verification via external vgmstream-cli
# --------------------------------------------------------------------------- #


def get_tool_version(cli: Path) -> str:
    try:
        proc = subprocess.run(
            [str(cli)],
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as exc:
        raise RuntimeError(f"cannot execute vgmstream CLI: {exc}") from exc
    text = (proc.stdout or "") + "\n" + (proc.stderr or "")
    match = re.search(r"vgmstream CLI decoder [^\r\n]+", text)
    if match:
        return match.group(0).strip()
    match = re.search(r'"version"\s*:\s*"([^"]+)"', text)
    return f"r{match.group(1)}" if match else "unknown"


def wav_stats_and_hash(path: Path, expected_channels: int, expected_rate: int, expected_frames: int) -> dict:
    with wavemod.open(str(path), "rb") as wav_file:
        channels = wav_file.getnchannels()
        sample_rate = wav_file.getframerate()
        sample_width = wav_file.getsampwidth()
        comptype = wav_file.getcomptype()
        frames = wav_file.getnframes()
        if comptype != "NONE" or sample_width != 2:
            raise FormatError(
                f"WAV format is not PCM16: comptype={comptype} width={sample_width}"
            )
        if channels != expected_channels or sample_rate != expected_rate:
            raise FormatError(
                f"WAV channel/rate {channels}/{sample_rate} != header "
                f"{expected_channels}/{expected_rate}"
            )
        if frames != expected_frames:
            raise FormatError(f"WAV frames {frames} != ABEU frames {expected_frames}")
        raw = wav_file.readframes(frames)
    expected_bytes = frames * channels * 2
    if len(raw) != expected_bytes:
        raise FormatError(f"WAV PCM bytes {len(raw)} != expected {expected_bytes}")
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    peak = max(max(samples), -min(samples)) / 32768.0 if samples else 0.0
    square_sum = 0
    # Pure-Python sum over 16-bit samples; reps are small enough (few million).
    for value in samples:
        square_sum += value * value
    rms = math.sqrt(square_sum / len(samples)) / 32768.0 if samples else 0.0
    file_bytes = path.stat().st_size
    return {
        "format": "PCM s16le",
        "channels": channels,
        "sample_rate_hz": sample_rate,
        "frames": frames,
        "duration_s": round_s(frames / sample_rate, 6),
        "pcm_data_bytes": len(raw),
        "file_bytes": file_bytes,
        "sha256": sha256_file(path),
        "peak_s16_norm": round_s(peak, 6),
        "rms_s16_norm": round_s(rms, 6),
    }


def decode_wave_exports(
    store: ChunkStore,
    waves: list[dict],
    sample_keys: list[tuple[str, int]],
    cli: Path,
    jobs: int,
    decode_all: bool,
) -> tuple[dict, list[dict]]:
    """Decode wave exports with vgmstream-cli in a tempdir and collect results."""
    sample_key_set = set(sample_keys)
    by_package: dict[str, list[dict]] = collections.defaultdict(list)
    for wave in waves:
        key = (wave["package_path"], wave["export_index"])
        if decode_all or key in sample_key_set:
            by_package[wave["package_path"]].append(wave)

    def work(item: tuple[str, list[dict]]) -> list[dict]:
        package_path, package_waves = item
        local: list[dict] = []
        try:
            chunk_idx = package_waves[0]["_ubulk_chunk"]
            if chunk_idx is None:
                raise FormatError("missing .ubulk chunk index")
            ubulk = store.read(chunk_idx)
            for wave_item in package_waves:
                key = (wave_item["package_path"], wave_item["export_index"])
                wav_path = None
                try:
                    parts = [
                        ubulk[offset : offset + size]
                        for offset, size in wave_item["_ranges"]
                    ]
                    binka = wave_item["_header_bytes"] + b"".join(parts)
                    with tempfile.TemporaryDirectory(prefix="dg_audio_verify_") as tmp:
                        binka_path = Path(tmp) / "input.binka"
                        wav_path = Path(tmp) / "output.wav"
                        binka_path.write_bytes(binka)
                        proc = subprocess.run(
                            [str(cli), "-o", str(wav_path), str(binka_path)],
                            capture_output=True,
                            text=True,
                            timeout=180,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                        )
                        output_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
                        warnings = bool(
                            re.search(r"\b(warn|warning|error|failed)\b", output_text, re.I)
                        )
                        quality_ok = proc.returncode == 0 and wav_path.is_file()
                        wav_frames = None
                        wav_bytes = None
                        detail = None
                        if quality_ok:
                            with wavemod.open(str(wav_path), "rb") as wav_file:
                                wav_frames = wav_file.getnframes()
                                wav_channels = wav_file.getnchannels()
                                wav_rate = wav_file.getframerate()
                                wav_width = wav_file.getsampwidth()
                                wav_comp = wav_file.getcomptype()
                            wav_bytes = wav_path.stat().st_size
                            if (
                                wav_frames != wave_item["abeu"]["frames"]
                                or wav_channels != wave_item["abeu"]["channels"]
                                or wav_rate != wave_item["abeu"]["sample_rate"]
                                or wav_width != 2
                                or wav_comp != "NONE"
                            ):
                                quality_ok = False
                                detail = (
                                    f"WAV header mismatch: {wav_frames} frames, "
                                    f"{wav_channels} ch, {wav_rate} Hz, {wav_width * 8} bit, "
                                    f"{wav_comp}"
                                )
                        else:
                            detail = f"rc={proc.returncode}"
                        result = {
                            "package_path": wave_item["package_path"],
                            "export_index": wave_item["export_index"],
                            "category": wave_item["category"],
                            "ok": bool(quality_ok),
                            "warnings": warnings,
                            "wav_frames": wav_frames,
                            "wav_bytes": wav_bytes,
                            "detail": detail,
                        }
                        if key in sample_key_set:
                            if quality_ok:
                                stats = wav_stats_and_hash(
                                    wav_path,
                                    wave_item["abeu"]["channels"],
                                    wave_item["abeu"]["sample_rate"],
                                    wave_item["abeu"]["frames"],
                                )
                                result["sample"] = {
                                    "package_path": wave_item["package_path"],
                                    "export_index": wave_item["export_index"],
                                    "export_name": wave_item["export_name"],
                                    "internal_path": wave_item["internal_path"],
                                    "category": wave_item["category"],
                                    "sound_class": wave_item["sound_class"],
                                    "bink_input_bytes": len(binka),
                                    "decoder": "vgmstream-cli",
                                    "wav": stats,
                                    "abeu": wave_item["abeu"],
                                    "matches_abeu_header": True,
                                }
                            else:
                                result["sample"] = {
                                    "package_path": wave_item["package_path"],
                                    "export_index": wave_item["export_index"],
                                    "category": wave_item["category"],
                                    "ok": False,
                                    "detail": detail,
                                }
                        local.append(result)
                except Exception as exc:  # keep aggregate report instead of aborting all
                    local.append(
                        {
                            "package_path": wave_item["package_path"],
                            "export_index": wave_item["export_index"],
                            "category": wave_item["category"],
                            "ok": False,
                            "warnings": False,
                            "wav_frames": None,
                            "wav_bytes": None,
                            "detail": f"{type(exc).__name__}: {exc}",
                        }
                    )
        except Exception as exc:
            for wave_item in package_waves:
                local.append(
                    {
                        "package_path": wave_item["package_path"],
                        "export_index": wave_item["export_index"],
                        "category": wave_item["category"],
                        "ok": False,
                        "warnings": False,
                        "wav_frames": None,
                        "wav_bytes": None,
                        "detail": f"{type(exc).__name__}: {exc}",
                    }
                )
        return local

    results: dict[tuple[str, int], dict] = {}
    items = sorted(by_package.items(), key=lambda kv: kv[0])
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for chunk_results in pool.map(work, items):
            for result in chunk_results:
                results[(result["package_path"], result["export_index"])] = result

    summary = {
        "requested_exports": len(results),
        "decoded_ok": sum(1 for r in results.values() if r["ok"]),
        "failed": sum(1 for r in results.values() if not r["ok"]),
        "warnings": sum(1 for r in results.values() if r.get("warnings")),
        "total_frames": sum(
            r["wav_frames"] for r in results.values() if r["ok"] and r["wav_frames"] is not None
        ),
        "total_wav_bytes": sum(
            r["wav_bytes"] for r in results.values() if r["ok"] and r["wav_bytes"] is not None
        ),
        "failures": [
            {
                "package_path": r["package_path"],
                "export_index": r["export_index"],
                "detail": r["detail"],
            }
            for r in sorted(
                (r for r in results.values() if not r["ok"]),
                key=lambda r: (r["package_path"], r["export_index"]),
            )
        ][:20],
    }
    sample_records: list[dict] = []
    for key in sample_keys:
        result = results.get(key)
        if result is None:
            sample_records.append(
                {"package_path": key[0], "export_index": key[1], "ok": False, "detail": "not decoded"}
            )
        elif "sample" in result:
            sample_records.append(result["sample"])
        else:
            sample_records.append(
                {
                    "package_path": key[0],
                    "export_index": key[1],
                    "ok": False,
                    "detail": result.get("detail"),
                }
            )
    return summary, sample_records


# --------------------------------------------------------------------------- #
# Main inventory build
# --------------------------------------------------------------------------- #


def build_inventory(args: argparse.Namespace) -> dict:
    paks_dir = Path(args.paks_dir)
    utoc_path = paks_dir / f"{GAME}-Windows.utoc"
    ucas_path = paks_dir / f"{GAME}-Windows.ucas"
    global_utoc_path = paks_dir / "global.utoc"
    global_ucas_path = paks_dir / "global.ucas"
    pak_path = paks_dir / f"{GAME}-Windows.pak"
    for path in (utoc_path, ucas_path, global_utoc_path, global_ucas_path, pak_path):
        if not path.is_file():
            raise FileNotFoundError(f"missing input container: {path}")

    blocks_dir = Path(args.blocks_dir) if args.blocks_dir else None
    chunks_root = Path(args.chunks_root) if args.chunks_root else None
    if blocks_dir is not None and not blocks_dir.is_dir():
        raise FileNotFoundError(f"--blocks-dir is not a directory: {blocks_dir}")
    if chunks_root is not None and not chunks_root.is_dir():
        raise FileNotFoundError(f"--chunks-root is not a directory: {chunks_root}")
    if blocks_dir is None and chunks_root is None:
        print("note: no --blocks-dir/--chunks-root supplied; only raw blocks can be read", file=sys.stderr)

    t0 = time.time()
    toc = pi.parse_toc(utoc_path)
    dir_index = pi.parse_directory_index(toc.directory_index)
    files_by_path = {entry.rel_path: entry for entry in dir_index.files}
    rel_by_chunk: dict[int, str] = {}
    for entry in dir_index.files:
        rel_by_chunk.setdefault(entry.user_data, entry.rel_path)
    store = ChunkStore(toc, ucas_path, blocks_dir, chunks_root, rel_by_chunk)

    global_toc = pi.parse_toc(global_utoc_path)
    global_data = pi.read_chunk_bytes(global_toc, global_ucas_path, 0)
    global_names, global_objects = parse_global_script_objects(global_data)

    all_files = sorted(dir_index.files, key=lambda entry: entry.rel_path)
    uasset_files = [entry for entry in all_files if entry.rel_path.endswith(".uasset")]
    print(
        f"loaded TOC: {len(toc.chunk_ids)} chunks, {len(dir_index.files)} directory files, "
        f"{len(uasset_files)} .uasset; global ScriptObjects {len(global_objects)} "
        f"(names {len(global_names)})",
        flush=True,
    )

    waves: list[dict] = []
    other_audio_assets: list[dict] = []
    media_sources: list[dict] = []
    media_players: list[dict] = []
    media_textures: list[dict] = []
    referencing_packages: list[dict] = []
    command_users: list[dict] = []
    internal_path_to_packages: dict[str, list[str]] = collections.defaultdict(list)
    wave_package_paths: set[str] = set()
    parsed_packages = 0
    import_region_ok = 0
    import_region_empty = 0
    unresolved_classes = 0
    metasound_packages = 0
    soundbank_packages = 0
    media_source_errors: list[dict] = []

    for entry_index, entry in enumerate(uasset_files):
        package_path = entry.rel_path
        chunk_index = entry.user_data
        data = store.read(chunk_index)
        z = parse_zen_package(data, global_objects, package_path)
        parsed_packages += 1
        if z["import_kind"] == "ok":
            import_region_ok += 1
        else:
            import_region_empty += 1
        for export in z["exports"]:
            if export["class"] is None:
                unresolved_classes += 1
        classes = sorted({e["class"] or "?" for e in z["exports"]})
        if any(c and "metasound" in c.lower() for c in classes):
            metasound_packages += 1
        if any(c in ("SoundBank", "SoundWaveBank") for c in classes if c):
            soundbank_packages += 1
        root_kind = audio_root_kind(package_path)
        is_wave_package = any(e["class"] == "SoundWave" for e in z["exports"])

        if is_wave_package:
            if root_kind is None:
                print(f"warning: SoundWave outside audio roots: {package_path}", file=sys.stderr)
            ubulk_rel = package_path[: -len(".uasset")] + ".ubulk"
            ubulk_entry = files_by_path.get(ubulk_rel)
            ubulk_chunk = ubulk_entry.user_data if ubulk_entry else None
            ubulk_size = toc.lengths[ubulk_chunk] if ubulk_chunk is not None else None
            records = parse_wave_package(
                data=data,
                z=z,
                package_path=package_path,
                category=wave_category(package_path),
                ubulk_chunk=ubulk_chunk,
                ubulk_size=ubulk_size,
                package_index=entry_index,
            )
            waves.extend(records)
            wave_package_paths.add(package_path)
            internal_path = records[0]["internal_path"] if records else (z["names"][-1] if z["names"] else "?")
            internal_path_to_packages[internal_path].append(package_path)
            continue

        if root_kind is not None:
            exports = [
                {"name": e["name"], "class": e["class"]} for e in z["exports"]
            ]
            other_audio_assets.append(
                {
                    "package_path": package_path,
                    "internal_path": z["names"][-1] if z["names"] and z["names"][-1].startswith("/") else None,
                    "asset_name": z["names"][1] if len(z["names"]) >= 2 else None,
                    "asset_class": z["exports"][0]["class"] if z["exports"] else None,
                    "export_classes": classes,
                    "exports": exports,
                    "imports": z["imports"],
                    "uasset_bytes": len(data),
                }
            )
            continue

        media_class = next((c for c in MEDIA_ASSET_CLASSES if c in classes), None)
        if media_class is not None:
            asset = {
                "package_path": package_path,
                "internal_path": z["names"][-1] if z["names"] and z["names"][-1].startswith("/") else None,
                "asset_class": media_class,
                "exports": [{"name": e["name"], "class": e["class"]} for e in z["exports"]],
                "imports": z["imports"],
                "uasset_bytes": len(data),
            }
            if media_class == "FileMediaSource":
                source_export = next(e for e in z["exports"] if e["class"] == "FileMediaSource")
                url, error = extract_media_source_url(data, source_export, z["header_size"])
                if error:
                    media_source_errors.append(
                        {"package_path": package_path, "error": error, "bytes": len(data)}
                    )
                    asset["url"] = None
                    asset["movie_rel"] = None
                    asset["parse_error"] = error
                else:
                    asset["url"] = url
                    prefix = "./Bacchus/Movie/"
                    asset["movie_rel"] = url[len(prefix) :] if url and url.startswith(prefix) else None
                    if asset["movie_rel"] is None:
                        asset["parse_error"] = f"unexpected media URL prefix: {url!r}"
                media_sources.append(asset)
            elif media_class == "MediaPlayer":
                media_players.append(asset)
            else:
                media_textures.append(asset)

        audio_imports = sorted(
            {
                name
                for name in z["imports"]
                if name.startswith(
                    ("/Game/Bacchus/Audio/", "/Engine/EngineSounds/", "/Engine/VREditor/Sounds/")
                )
            }
        )
        if audio_imports:
            referencing_packages.append(
                {
                    "package_path": package_path,
                    "imported_audio_packages": audio_imports,
                    "export_classes": classes,
                }
            )
        matched_commands = sorted(
            {e["class"] for e in z["exports"] if e["class"] in AUDIO_COMMAND_CLASSES}
        )
        if matched_commands:
            command_users.append(
                {"package_path": package_path, "command_classes": matched_commands}
            )

        if (entry_index + 1) % 1000 == 0:
            print(f"  parsed {entry_index + 1}/{len(uasset_files)} packages...", flush=True)

    waves.sort(key=lambda w: (w["package_path"], w["export_index"]))
    other_audio_assets.sort(key=lambda a: a["package_path"])
    media_sources.sort(key=lambda a: a["package_path"])
    media_players.sort(key=lambda a: a["package_path"])
    media_textures.sort(key=lambda a: a["package_path"])
    referencing_packages.sort(key=lambda a: a["package_path"])
    command_users.sort(key=lambda a: a["package_path"])
    print(
        f"scanned packages: waves={len(waves)} exports, wave packages={len(wave_package_paths)}, "
        f"other audio assets={len(other_audio_assets)}, media sources={len(media_sources)}, "
        f"media players={len(media_players)}, media textures={len(media_textures)}, "
        f"audio importers={len(referencing_packages)}",
        flush=True,
    )

    # ---- SoundCue targets -------------------------------------------------
    sound_cues: list[dict] = []
    for asset in other_audio_assets:
        if asset["asset_class"] != "SoundCue":
            continue
        imported = asset["imports"]
        targets = []
        for name in sorted(set(imported)):
            if not name.startswith("/Game/Bacchus/Audio/"):
                continue
            if name.rsplit("/", 1)[-1] in SOUND_CLASS_NAMES:
                continue
            matches = sorted(internal_path_to_packages.get(name, []))
            targets.append({"internal_path": name, "matching_wave_packages": matches})
        sound_class_names = sorted(
            {n.rsplit("/", 1)[-1] for n in imported if n.rsplit("/", 1)[-1] in SOUND_CLASS_NAMES}
        )
        sound_cues.append(
            {
                "package_path": asset["package_path"],
                "internal_path": asset["internal_path"],
                "sound_class": sound_class_names[0] if len(sound_class_names) == 1 else None,
                "imports": imported,
                "exports": asset["exports"],
                "targets": targets,
            }
        )

    internal_path_duplicates = [
        {"internal_path": path, "packages": sorted(packages)}
        for path, packages in sorted(internal_path_to_packages.items())
        if len(packages) > 1
    ]

    # ---- Audio content file counts ---------------------------------------
    audio_content_files: dict[str, dict] = {}
    for label, prefix in (
        ("game_audio", GAME_AUDIO_PREFIX),
        ("vre_ui_audio", VRE_UI_PREFIX),
        ("engine_sounds", ENGINE_SOUNDS_PREFIX),
    ):
        selected = [entry for entry in all_files if entry.rel_path.startswith(prefix)]
        by_ext: collections.Counter = collections.Counter()
        bytes_by_ext: collections.Counter = collections.Counter()
        for entry in selected:
            ext = Path(entry.rel_path).suffix or "(none)"
            by_ext[ext] += 1
            bytes_by_ext[ext] += toc.lengths[entry.user_data]
        audio_content_files[label] = {
            "prefix": prefix,
            "file_count": len(selected),
            "by_extension": sorted_counter(by_ext),
            "bytes_by_extension": sorted_counter(bytes_by_ext),
            "total_bytes": sum(toc.lengths[entry.user_data] for entry in selected),
        }

    # ---- Wave aggregations -------------------------------------------------
    waves_public: list[dict] = []
    for wave in waves:
        waves_public.append({k: v for k, v in wave.items() if not k.startswith("_")})

    all_frames = sum(w["abeu"]["frames"] for w in waves)
    all_duration = sum(w["abeu"]["frames"] / w["abeu"]["sample_rate"] for w in waves)
    total_pcm_bytes = sum(
        w["abeu"]["frames"] * w["abeu"]["channels"] * 2 for w in waves
    )
    unique_wave_packages = sorted(wave_package_paths)
    unique_ubulk_bytes = sum(
        waves_by_pkg[0]["ubulk_bytes"] if waves_by_pkg[0]["ubulk_bytes"] is not None else 0
        for waves_by_pkg in (
            [w for w in waves if w["package_path"] == pkg] for pkg in unique_wave_packages
        )
    )
    wave_uasset_bytes = sum(
        toc.lengths[files_by_path[pkg].user_data] for pkg in unique_wave_packages
    )
    category_stats: dict[str, dict] = {}
    categories = sorted({w["category"] for w in waves})
    for cat in categories:
        cat_waves = [w for w in waves if w["category"] == cat]
        cat_packages = sorted({w["package_path"] for w in cat_waves})
        cat_frame_total = sum(w["abeu"]["frames"] for w in cat_waves)
        category_stats[cat] = {
            "packages": len(cat_packages),
            "exports": len(cat_waves),
            "frames": cat_frame_total,
            "duration_s": round_s(
                sum(w["abeu"]["frames"] / w["abeu"]["sample_rate"] for w in cat_waves), 6
            ),
            "pcm_bytes_s16le": sum(
                w["abeu"]["frames"] * w["abeu"]["channels"] * 2 for w in cat_waves
            ),
            "data_size_bytes": sum(w["abeu"]["data_size"] for w in cat_waves),
            "streaming_chunks": sum(w["streaming_chunks"] for w in cat_waves),
            "streaming_bytes": sum(w["streaming_bytes"] for w in cat_waves),
            "uasset_bytes": sum(toc.lengths[files_by_path[p].user_data] for p in cat_packages),
            "ubulk_bytes": sum(
                next(
                    (w["ubulk_bytes"] for w in cat_waves if w["package_path"] == p and w["ubulk_bytes"] is not None),
                    0,
                )
                for p in cat_packages
            ),
            "channels": sorted_counter(collections.Counter(w["abeu"]["channels"] for w in cat_waves)),
            "sample_rates_hz": sorted_counter(
                collections.Counter(w["abeu"]["sample_rate"] for w in cat_waves)
            ),
            "sound_classes": sorted_counter(
                collections.Counter(w["sound_class"] or "(none)" for w in cat_waves)
            ),
        }

    wave_class_counts = sorted_counter(
        collections.Counter(w["sound_class"] or "(none)" for w in waves)
    )
    multi_export_packages = []
    for pkg in unique_wave_packages:
        pkg_waves = [w for w in waves if w["package_path"] == pkg]
        if len(pkg_waves) > 1:
            multi_export_packages.append(
                {
                    "package_path": pkg,
                    "exports": [
                        {
                            "export_index": w["export_index"],
                            "export_name": w["export_name"],
                            "frames": w["abeu"]["frames"],
                            "channels": w["abeu"]["channels"],
                            "sample_rate_hz": w["abeu"]["sample_rate"],
                            "streaming_chunks": w["streaming_chunks"],
                            "ubulk_bytes": w["ubulk_bytes"],
                        }
                        for w in pkg_waves
                    ],
                }
            )

    # ---- Legacy pak + MP4 tracks ------------------------------------------
    print("parsing legacy pak and MP4 metadata...", flush=True)
    pak_result = pak_parser.parse_pak(pak_path, verify_uncompressed_hashes=False)
    pak_entries = pak_result["entries"]
    pak_ext_counts: collections.Counter = collections.Counter()
    for entry in pak_entries:
        pak_ext_counts[Path(entry.path).suffix or "(none)"] += 1
    mp4_entries = sorted(
        (entry for entry in pak_entries if entry.path.lower().endswith(".mp4")),
        key=lambda entry: entry.path,
    )
    media_source_by_rel = {
        asset["movie_rel"]: asset["package_path"]
        for asset in media_sources
        if asset.get("movie_rel")
    }
    movies: list[dict] = []
    mp4_parse_errors: list[dict] = []
    with open(pak_path, "rb") as pak_handle:
        for entry in mp4_entries:
            if entry.local.method_index != 0:
                mp4_parse_errors.append(
                    {"pak_path": entry.path, "error": "compressed MP4 entry is unsupported"}
                )
                continue
            pak_handle.seek(entry.data_offset)
            mp4_data = pak_handle.read(entry.local.uncompressed_size)
            if len(mp4_data) != entry.local.uncompressed_size:
                mp4_parse_errors.append({"pak_path": entry.path, "error": "short pak read"})
                continue
            sha1 = hashlib.sha1(mp4_data).hexdigest()
            if sha1 != entry.file_sha1:
                mp4_parse_errors.append(
                    {"pak_path": entry.path, "error": f"SHA-1 mismatch {sha1} != {entry.file_sha1}"}
                )
            rel = entry.path[len(GAME_MOVIE_PREFIX) :] if entry.path.startswith(GAME_MOVIE_PREFIX) else entry.path
            try:
                metadata = parse_mp4_metadata(mp4_data)
            except Exception as exc:
                mp4_parse_errors.append({"pak_path": entry.path, "error": f"{type(exc).__name__}: {exc}"})
                metadata = None
            movie = {
                "rel_path": rel,
                "virtual_path": "/Game/Bacchus/Movie/" + rel,
                "pak_path": entry.path,
                "size_bytes": len(mp4_data),
                "sha256": sha256_bytes(mp4_data),
                "sha1_verified": sha1 == entry.file_sha1,
                "media_source_package": media_source_by_rel.get(rel),
            }
            if metadata is not None:
                movie.update(
                    {
                        "major_brand": metadata["major_brand"],
                        "format_duration_s": metadata["format_duration_s"],
                        "video_tracks": metadata["video_tracks"],
                        "audio_tracks": metadata["audio_tracks"],
                    }
                )
            else:
                movie["parse_error"] = "MP4 metadata parse failed"
            movies.append(movie)

    movies_with_audio = [m for m in movies if m.get("audio_tracks")]
    audio_durations = [m["audio_tracks"][0]["duration_s"] for m in movies_with_audio]
    video_durations = [
        m["format_duration_s"] for m in movies if m.get("format_duration_s") is not None
    ]
    video_codecs = collections.Counter(
        t["codec"] for m in movies for t in m.get("video_tracks", [])
    )
    audio_codecs = collections.Counter(
        t["codec"] for m in movies for t in m.get("audio_tracks", [])
    )
    audio_rates = collections.Counter(
        t["sample_rate_hz"] for m in movies for t in m.get("audio_tracks", [])
    )
    audio_channels = collections.Counter(
        t["channels"] for m in movies for t in m.get("audio_tracks", [])
    )
    major_brands = collections.Counter(m.get("major_brand") for m in movies if m.get("major_brand"))
    media_summary = {
        "file_media_sources": len(media_sources),
        "media_players": len(media_players),
        "media_textures": len(media_textures),
        "file_media_source_url_errors": len(media_source_errors),
        "file_media_sources_mapped_to_mp4": sum(
            1 for a in media_sources if a.get("movie_rel") in {m["rel_path"] for m in movies}
        ),
        "pak_mp4_entries": len(mp4_entries),
        "pak_mp4_parsed": sum(1 for m in movies if "parse_error" not in m),
        "pak_mp4_with_audio": len(movies_with_audio),
        "pak_mp4_without_audio": [
            m["rel_path"] for m in movies if not m.get("audio_tracks")
        ],
        "pak_mp4_errors": len(mp4_parse_errors),
        "video_codecs": sorted_counter(video_codecs),
        "audio_codecs": sorted_counter(audio_codecs),
        "audio_sample_rates_hz": sorted_counter(audio_rates),
        "audio_channels": sorted_counter(audio_channels),
        "major_brands": sorted_counter(major_brands),
        "total_size_bytes": sum(m["size_bytes"] for m in movies),
        "total_format_duration_s": round_s(sum(video_durations), 6),
        "total_audio_duration_s": round_s(sum(audio_durations), 6),
        "min_format_duration_s": min(video_durations) if video_durations else None,
        "max_format_duration_s": max(video_durations) if video_durations else None,
        "audio_track_count": sum(len(m.get("audio_tracks", [])) for m in movies),
        "video_track_count": sum(len(m.get("video_tracks", [])) for m in movies),
    }

    # ---- Decode verification ----------------------------------------------
    decode_section: dict = {
        "performed": False,
        "reason": "run with --decode-verify and --vgmstream-cli to decode Bink Audio samples",
    }
    if args.decode_verify:
        cli = Path(args.vgmstream_cli) if args.vgmstream_cli else shutil.which("vgmstream-cli")
        if not cli:
            raise FileNotFoundError(
                "--decode-verify needs --vgmstream-cli or vgmstream-cli on PATH"
            )
        cli = Path(cli)
        if not cli.is_file():
            raise FileNotFoundError(f"vgmstream CLI not found: {cli}")
        version_text = get_tool_version(cli)
        # Deterministic representative selection.
        representative: list[dict] = []
        seen: set[tuple[str, int]] = set()

        def add_sample(wave: dict) -> None:
            key = (wave["package_path"], wave["export_index"])
            if key not in seen:
                seen.add(key)
                representative.append(wave)

        for cat in sorted({w["category"] for w in waves}):
            first = next(w for w in waves if w["category"] == cat)
            add_sample(first)
        for wave in waves:
            if wave["export_index"] > 0:
                add_sample(wave)
        for wave in waves:
            if wave["abeu"]["sample_rate"] != 48000:
                add_sample(wave)
        for chan in (2, 1):
            candidate = next(
                (w for w in waves if w["category"] == "Voice" and w["abeu"]["channels"] == chan),
                None,
            )
            if candidate is not None:
                add_sample(candidate)
        candidate = next((w for w in waves if w.get("extra_imports")), None)
        if candidate is not None:
            add_sample(candidate)
        sample_keys = [(w["package_path"], w["export_index"]) for w in representative]

        print(
            f"decoding with {version_text}: "
            + ("all wave exports" if args.decode_all else f"{len(sample_keys)} representative exports")
            + f" (jobs={args.jobs})...",
            flush=True,
        )
        decode_start = time.time()
        all_summary, sample_records = decode_wave_exports(
            store=store,
            waves=waves,
            sample_keys=sample_keys,
            cli=cli,
            jobs=args.jobs,
            decode_all=args.decode_all,
        )
        decode_section = {
            "performed": True,
            "decoder": {
                "tool": "vgmstream-cli",
                "version": version_text,
                "external": True,
                "note": "open-source external decoder used only for verification; not vendored",
            },
            "input_construction": (
                "28-byte inline ABEU header from the .uasset export prefixed to the "
                "export's .ubulk streaming byte ranges (concatenated SEEK/Bink chunks)"
            ),
            "invocation": "vgmstream-cli -o <sample.wav> <sample.binka>",
            "selection": (
                "first export per category (sorted by package path), later exports of "
                "multi-export packages, non-48kHz exports, first stereo and first mono "
                "Voice exports, and the first export with extra (non-SoundClass) imports"
            ),
            "all_wave_exports": all_summary if args.decode_all else {"skipped": True},
            "representative_samples": sample_records,
        }
        print(
            f"decode finished in {time.time() - decode_start:.2f}s: "
            f"ok={all_summary['decoded_ok']}/{all_summary['requested_exports']} "
            f"failed={all_summary['failed']} warnings={all_summary['warnings']}",
            flush=True,
        )

    # ---- Source container metadata ---------------------------------------
    source = {
        "game": GAME,
        "platform_build": "Windows shipping UE5 build (cooked IoStore + legacy pak)",
        "containers": {
            "main_utoc": {
                "name": utoc_path.name,
                "size_bytes": utoc_path.stat().st_size,
                "sha256": toc.sha256,
                "version": 8,
                "chunk_count": len(toc.chunk_ids),
                "directory_file_count": len(dir_index.files),
                "uasset_package_count": len(uasset_files),
                "compression_block_count": len(toc.blocks),
                "raw_blocks": sum(1 for b in toc.blocks if b.method_index == 0),
                "compressed_blocks": sum(1 for b in toc.blocks if b.method_index != 0),
                "compression_block_size": toc.header.compression_block_size,
                "compression_methods": list(toc.compression_methods),
            },
            "main_ucas": {
                "name": ucas_path.name,
                "size_bytes": ucas_path.stat().st_size,
                "sha256": sha256_file(ucas_path),
            },
            "global_utoc": {
                "name": global_utoc_path.name,
                "size_bytes": global_utoc_path.stat().st_size,
                "sha256": global_toc.sha256,
                "chunk_count": len(global_toc.chunk_ids),
            },
            "global_ucas": {
                "name": global_ucas_path.name,
                "size_bytes": global_ucas_path.stat().st_size,
                "sha256": sha256_file(global_ucas_path),
            },
            "main_pak": {
                "name": pak_path.name,
                "size_bytes": pak_result["file_size"],
                "sha256": pak_result["pak_sha256"],
                "entry_count": len(pak_entries),
                "extension_counts": sorted_counter(pak_ext_counts),
            },
        },
        "analyzed_with": {
            "tool": "tools/audio/audio_inventory.py",
            "package_parser": "tools/iostore/package_index.py",
            "pak_parser": "tools/ue5/pak_legacy_parser.py",
            "chunk_inputs": {
                "blocks_dir_provided": blocks_dir is not None,
                "chunks_root_provided": chunks_root is not None,
            },
        },
    }

    # ---- Summary -----------------------------------------------------------
    main_ext_counts = collections.Counter(
        Path(entry.rel_path).suffix.lower() or "(none)" for entry in all_files
    )
    container_search = {
        "main_directory_extension_counts": sorted_counter(main_ext_counts),
        "main_loose_audio_file_counts": {
            ext.lstrip("."): main_ext_counts.get(ext, 0) for ext in LOOSE_AUDIO_EXTENSIONS
        },
        "pak_loose_audio_file_counts": {
            ext.lstrip("."): pak_ext_counts.get(ext, 0) for ext in LOOSE_AUDIO_EXTENSIONS
        },
        "pak_mp4_file_count": len(mp4_entries),
        "metasound_packages": metasound_packages,
        "soundbank_packages": soundbank_packages,
        "note": (
            "Main IoStore contains only .uasset/.ubulk/.umap/.ushaderbytecode entries; "
            "no loose wem/ogg/binka/bnk/wav files or MetaSound/SoundBank packages were found. "
            "Movie audio lives inside the 85 legacy-pak MP4 files."
        ),
    }
    summary = {
        "packages_scanned": parsed_packages,
        "container_search": container_search,
        "sound_wave_packages": len(unique_wave_packages),
        "sound_wave_exports": len(waves),
        "sound_wave_frames": all_frames,
        "sound_wave_duration_s": round_s(all_duration, 6),
        "sound_wave_pcm_bytes_s16le": total_pcm_bytes,
        "sound_wave_data_size_bytes": sum(w["abeu"]["data_size"] for w in waves),
        "sound_wave_streaming_chunks": sum(w["streaming_chunks"] for w in waves),
        "sound_wave_streaming_bytes": sum(w["streaming_bytes"] for w in waves),
        "sound_wave_uasset_bytes": wave_uasset_bytes,
        "sound_wave_ubulk_bytes": unique_ubulk_bytes,
        "sound_wave_channels": sorted_counter(
            collections.Counter(w["abeu"]["channels"] for w in waves)
        ),
        "sound_wave_sample_rates_hz": sorted_counter(
            collections.Counter(w["abeu"]["sample_rate"] for w in waves)
        ),
        "sound_wave_abeu_versions": sorted_counter(
            collections.Counter(w["abeu"]["version"] for w in waves)
        ),
        "sound_wave_abeu_flags": sorted_counter(
            collections.Counter(w["abeu"]["flags"] for w in waves)
        ),
        "sound_wave_sound_classes": wave_class_counts,
        "sound_wave_multi_export_packages": multi_export_packages,
        "non_wave_audio_assets": len(other_audio_assets),
        "non_wave_audio_by_class": sorted_counter(
            collections.Counter(a["asset_class"] for a in other_audio_assets)
        ),
        "sound_cues": len(sound_cues),
        "audio_content_files": audio_content_files,
        "media": media_summary,
        "referencing_packages": len(referencing_packages),
        "audio_command_users": len(command_users),
        "internal_path_duplicate_groups": len(internal_path_duplicates),
        "internal_path_duplicate_packages": sum(
            len(group["packages"]) for group in internal_path_duplicates
        ),
        "parse_validation": {
            "uasset_packages_scanned": parsed_packages,
            "imported_package_names_region_ok": import_region_ok,
            "imported_package_names_region_empty": import_region_empty,
            "unresolved_export_classes": unresolved_classes,
            "unresolved_classes_note": (
                "Non-SoundWave package-local/Blueprint export class indexes absent from "
                "global ScriptObjects; SoundWave detection uses resolved global class name."
            ),
            "global_names": len(global_names),
            "global_script_objects": len(global_objects),
            "soundwave_global_class_index": "0x44f26264628e498d",
            "soundwave_global_class_resolved": global_objects.get(0x44F26264628E498D),
            "media_source_parse_errors": len(media_source_errors),
            "mp4_parse_errors": len(mp4_parse_errors),
        },
    }

    formats = {
        "sound_wave": {
            "package_container": "UE5 IoStore v8 cooked Zen package (.uasset) + .ubulk sidecar",
            "codec": "Bink Audio (BinkA) with Epic Games UEBA header",
            "header_magic": "ABEU",
            "header_location": "28-byte inline block in the SoundWave export data inside .uasset",
            "header_layout": [
                {"offset": "0x00", "size": 4, "type": "char[4]", "field": "magic", "observed": "ABEU"},
                {"offset": "0x04", "size": 1, "type": "u8", "field": "version", "observed": 1},
                {"offset": "0x05", "size": 1, "type": "u8", "field": "channels", "observed": "1 or 2"},
                {"offset": "0x06", "size": 2, "type": "u16", "field": "reserved", "observed": 0},
                {"offset": "0x08", "size": 4, "type": "i32", "field": "sample_rate", "observed": "48000 or 44100"},
                {"offset": "0x0C", "size": 4, "type": "i32", "field": "num_samples", "observed": "frame count"},
                {"offset": "0x10", "size": 2, "type": "u16", "field": "max_frame_size", "observed": "varies"},
                {"offset": "0x12", "size": 2, "type": "u16", "field": "flags", "observed": 1},
                {"offset": "0x14", "size": 4, "type": "u32", "field": "data_size", "observed": "Bink payload bytes"},
                {"offset": "0x18", "size": 2, "type": "u16", "field": "seek_entries", "observed": 0},
                {"offset": "0x1A", "size": 2, "type": "u16", "field": "frames_per_seek", "observed": 1},
            ],
            "streaming_data": "concatenated SEEK-indexed Bink chunks stored in the package's .ubulk file",
            "stream_chunk_layout": (
                "starts with ASCII SEEK; version u8 at 0x04, block_samples u16 at 0x05, "
                "u32 unknown at 0x07, entry_count i32 at 0x0B, 15-byte header plus "
                "entry_count * 2-byte seek table"
            ),
            "bulk_map_entry_bytes": 32,
            "bulk_map_fields": ["serial_offset u64", "duplicate_serial_offset u64", "serial_size u64", "flags u64"],
            "bulk_map_inline_flag": "0x40",
            "bulk_map_streaming_flag": "0x10501",
            "data_size_formula": "sum(streaming entry serial_size) - 15 * streaming_chunks + 28",
            "decoder_for_verification": "vgmstream-cli (recognizes metadata source 'Epic Games UEBA header')",
            "ps4_note": (
                "Bink Audio is a proprietary RAD Games codec not provided by PS4 AudioOut; "
                "the port must transcode to PCM/AT9/Opus or ship a Bink decoder."
            ),
        },
        "movie_mp4": {
            "container": "ISO BMFF (MP4) in legacy .pak, stored uncompressed",
            "video_codec": "H.264/AVC (avc1 sample entry)",
            "audio_codec": "AAC (mp4a sample entry); 84/85 files have one stereo 48 kHz AAC track; one file has no audio track",
            "parser": "built-in minimal MP4 box parser in this script",
            "duration_method": "sum(edit-list segment_duration)/mvhd.timescale when elst exists, else mdhd duration/timescale",
            "ps4_note": "H.264/AAC are not native PS4 video/audio decoders; transcode or use VideoOut/AT9 path as decided by the port.",
        },
    }

    limitations = [
        "The repository script does not embed an Oodle decompressor; compressed main-container blocks require --blocks-dir (decoded <block_index>.bin files) or --chunks-root (extracted main chunk tree). The global container is stored raw and is read directly.",
        "Oodle decoded-block cache and vgmstream CLI are external workspace tools and are not committed to the repository (original media/binary tools are out of scope per repository rules).",
        "SoundWave audio is Bink Audio (UEBA/ABEU), a proprietary codec. Decode verification uses external vgmstream-cli only as a probe; the PS4 runtime still needs a clean-room transcoding or decoding strategy.",
        "SoundCue playback graphs (switch nodes, random nodes, attenuation and volume curves) are not fully deserialized; only imported package references, exported node classes and resolved target wave packages are recorded.",
        "Duplicate internal package paths exist because some cooked files carry numeric filename suffixes (_1.._9) while sharing one internal path; file package paths are used as unique keys and ambiguity is recorded in internal_path_duplicates.",
        "MP4 metadata was read directly from the legacy pak with a minimal box parser (metadata only; no video/audio frames decoded by this script).",
        "All counts describe the Windows UE5 shipping build containers analyzed here; the PS4 port must not assume identical container layout or compression settings.",
    ]

    inventory = {
        "schema": SCHEMA,
        "source": source,
        "summary": summary,
        "formats": formats,
        "categories": category_stats,
        "sound_waves": waves_public,
        "other_audio_assets": other_audio_assets,
        "sound_cues": sound_cues,
        "internal_path_duplicates": internal_path_duplicates,
        "media": {
            "summary": media_summary,
            "file_media_sources": media_sources,
            "media_players": media_players,
            "media_textures": media_textures,
            "movies": movies,
        },
        "audio_references": {
            "packages": referencing_packages,
            "command_users": command_users,
        },
        "decode_verification": decode_section,
        "limitations": limitations,
    }
    if media_source_errors:
        inventory["media"]["file_media_source_errors"] = media_source_errors
    if mp4_parse_errors:
        inventory["media"]["mp4_parse_errors"] = mp4_parse_errors
    print(f"inventory built in {time.time() - t0:.2f}s", flush=True)
    store.close()
    return inventory


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--paks-dir",
        default=str(DEFAULT_PAKS_DIR),
        help=f"directory containing {GAME}-Windows.{{utoc,ucas,pak}} and global.{{utoc,ucas}} "
        f"(default: {DEFAULT_PAKS_DIR})",
    )
    parser.add_argument(
        "--blocks-dir",
        help="directory of Oodle-decoded main-container blocks named <block_index>.bin",
    )
    parser.add_argument(
        "--chunks-root",
        help="root of extracted chunks (expects <root>/main/<rel_path>)",
    )
    parser.add_argument(
        "--out",
        default=str(REPO_ROOT / DEFAULT_OUT),
        help=f"output JSON path (default: {REPO_ROOT / DEFAULT_OUT})",
    )
    parser.add_argument(
        "--vgmstream-cli",
        help="path to vgmstream-cli executable (required when --decode-verify is used)",
    )
    parser.add_argument(
        "--decode-verify",
        action="store_true",
        help="decode representative SoundWave exports with vgmstream-cli and record hashes/stats",
    )
    parser.add_argument(
        "--decode-all",
        action="store_true",
        help="with --decode-verify, decode every SoundWave export (aggregate summary only)",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=4,
        help="parallel decode jobs for --decode-verify (default: 4)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = parse_args(argv)
    if args.decode_all and not args.decode_verify:
        args.decode_verify = True
    inventory = build_inventory(args)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(inventory, indent=2, ensure_ascii=False) + "\n"
    out_path.write_text(text, encoding="utf-8", newline="\n")
    size = out_path.stat().st_size
    digest = sha256_bytes(text.encode("utf-8"))
    print(f"wrote {out_path} ({size} bytes, sha256 {digest})", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
