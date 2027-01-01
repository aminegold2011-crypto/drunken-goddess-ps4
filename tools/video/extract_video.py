#!/usr/bin/env python3
"""Extract the in-game .mp4 movie assets from the original UE5 v12 .pak.

The game ships 85 Unreal ``FileMediaSource``-style movie assets as raw,
uncompressed ``.mp4`` entries in the legacy IoStore-support pak
(``PUKEY_GODDESS_SHOT_TRICK-Windows.pak``).  This script parses the pak footer,
primary index, encoded entry table, and full directory index directly with the
Python standard library (no repak/Oodle dependency required for uncompressed
entries), verifies every local ``FPakEntry`` header, extracts each ``.mp4`` to
the analysis cache directory and records exact source offsets and SHA-256
hashes.

Optionally, when ``ffprobe`` is available (``--ffprobe PATH`` or ``auto``), the
same script probes each extracted file and records codec/resolution/fps/duration
metadata in the emitted JSON.

Outputs go to ``C:\\dgps4-cache\\analysis\\video`` by default (never into git);
only derived manifests belong in the repository.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

PAK_MAGIC = 0x5A6F12E1
FOOTER_STRUCT = struct.Struct("<IIqq20s")
COMPRESSION_SLOT_SIZE = 32
COMPRESSION_SLOT_COUNT = 5
FOOTER_SIZE = FOOTER_STRUCT.size + COMPRESSION_SLOT_COUNT * COMPRESSION_SLOT_SIZE  # 204

# Local FPakEntry header for uncompressed entries in pak v12 (version major >= 8):
# offset u64, compressed u64, uncompressed u64, compression u32, hash[20],
# flags/encrypted u8, compression_block_size u32.  No blocks for uncompressed.
LOCAL_HEADER_UNCOMPRESSED = struct.Struct("<QQQI20sBI")
LOCAL_HEADER_UNCOMPRESSED_SIZE = LOCAL_HEADER_UNCOMPRESSED.size  # 53

VIDEO_EXTENSIONS = (
    ".mp4",
    ".m4v",
    ".mov",
    ".avi",
    ".webm",
    ".mkv",
    ".wmv",
    ".usm",
    ".bk2",
    ".bik",
    ".ogv",
    ".mpg",
    ".mpeg",
)

DEFAULT_PAK = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks"
    r"\PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
)
DEFAULT_OUT = Path(r"C:\dgps4-cache\analysis\video")


class PakError(RuntimeError):
    pass


def _sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_fstring(buf: bytes, pos: int) -> tuple[str, int]:
    """Read an Unreal FString (int32 length, bytes, optional NUL)."""
    if pos + 4 > len(buf):
        raise PakError(f"FString length out of range at {pos}")
    (length,) = struct.unpack_from("<i", buf, pos)
    pos += 4
    if length < 0:
        # UTF-16 string: negative length in code units including NUL.
        n = -length
        raw = buf[pos : pos + n * 2]
        pos += n * 2
        return raw.decode("utf-16-le").rstrip("\x00"), pos
    if pos + length > len(buf):
        raise PakError(f"FString data out of range at {pos} (length={length})")
    raw = buf[pos : pos + length]
    pos += length
    return raw.rstrip(b"\x00").decode("utf-8", "replace"), pos


def parse_pak_footer(f, file_size: int) -> dict[str, Any]:
    if file_size < FOOTER_SIZE:
        raise PakError("pak too small for footer")
    f.seek(file_size - FOOTER_SIZE)
    footer_bytes = f.read(FOOTER_SIZE)
    magic, version, index_offset, index_size, index_sha1 = FOOTER_STRUCT.unpack_from(
        footer_bytes, 0
    )
    if magic != PAK_MAGIC:
        raise PakError(f"bad pak footer magic 0x{magic:08x}")
    slots = []
    base = FOOTER_STRUCT.size
    for i in range(COMPRESSION_SLOT_COUNT):
        raw = footer_bytes[base + i * COMPRESSION_SLOT_SIZE : base + (i + 1) * COMPRESSION_SLOT_SIZE]
        slots.append(raw.split(b"\x00", 1)[0].decode("ascii", "replace"))
    return {
        "magic": f"0x{magic:08X}",
        "version": version,
        "footer_offset": file_size - FOOTER_SIZE,
        "footer_size": FOOTER_SIZE,
        "index_offset": index_offset,
        "index_size": index_size,
        "index_sha1": index_sha1.hex(),
        "compression_method_slots": slots,
        "compression_methods": [s for s in slots if s],
    }


def parse_primary_index(buf: bytes) -> dict[str, Any]:
    """Parse the primary index at the start of ``buf`` (index_offset .. +index_size).

    The encoded pak entry table is stored inline after the primary index header;
    ``encoded_entries_offset`` is its position within ``buf``.
    """
    pos = 0
    mount_point, pos = _read_fstring(buf, pos)
    (num_entries,) = struct.unpack_from("<I", buf, pos)
    pos += 4
    (path_hash_seed,) = struct.unpack_from("<Q", buf, pos)
    pos += 8

    (has_path_hash_index,) = struct.unpack_from("<I", buf, pos)
    pos += 4
    path_hash = None
    if has_path_hash_index:
        off, size = struct.unpack_from("<qq", buf, pos)
        pos += 16
        h = buf[pos : pos + 20]
        pos += 20
        path_hash = {"offset": off, "size": size, "sha1": h.hex()}

    (has_full_dir_index,) = struct.unpack_from("<I", buf, pos)
    pos += 4
    full_dir = None
    if has_full_dir_index:
        off, size = struct.unpack_from("<qq", buf, pos)
        pos += 16
        h = buf[pos : pos + 20]
        pos += 20
        full_dir = {"offset": off, "size": size, "sha1": h.hex()}

    (encoded_entries_size,) = struct.unpack_from("<I", buf, pos)
    pos += 4
    encoded_entries_offset = pos
    if pos + encoded_entries_size > len(buf):
        raise PakError(
            f"encoded entry table ({encoded_entries_size} bytes at {pos}) exceeds index buffer {len(buf)}"
        )
    return {
        "mount_point": mount_point,
        "num_entries": num_entries,
        "path_hash_seed": f"0x{path_hash_seed:016x}",
        "path_hash_index": path_hash,
        "full_directory_index": full_dir,
        "encoded_entries_offset": encoded_entries_offset,
        "encoded_entries_size": encoded_entries_size,
    }


def parse_full_directory_index(data: bytes) -> list[tuple[str, str, int]]:
    """Return ``(dir_with_slash, filename, encoded_entry_offset)`` triples."""
    pos = 0
    (num_dirs,) = struct.unpack_from("<I", data, pos)
    pos += 4
    entries: list[tuple[str, str, int]] = []
    for _ in range(num_dirs):
        dir_name, pos = _read_fstring(data, pos)
        (num_files,) = struct.unpack_from("<I", data, pos)
        pos += 4
        for _ in range(num_files):
            file_name, pos = _read_fstring(data, pos)
            (encoded_offset,) = struct.unpack_from("<i", data, pos)
            pos += 4
            if encoded_offset < 0:
                raise PakError(f"negative encoded entry offset for {dir_name}{file_name}")
            entries.append((dir_name, file_name, encoded_offset))
    if pos != len(data):
        raise PakError(f"full directory index parse ended at {pos}, expected {len(data)}")
    return entries


def decode_encoded_pak_entry(buf: bytes, pos: int) -> dict[str, Any]:
    """Decode an ``FPakEntry`` stored in the encoded entry table (pak v8+)."""
    if pos < 0 or pos + 4 > len(buf):
        raise PakError(f"encoded entry offset out of range: {pos}")
    (bits,) = struct.unpack_from("<I", buf, pos)
    pos += 4
    compression_raw = (bits >> 23) & 0x3F
    compression_slot = None if compression_raw == 0 else compression_raw - 1
    encrypted = (bits >> 22) & 1
    block_count = (bits >> 6) & 0xFFFF
    block_size_field = bits & 0x3F
    if block_size_field == 0x3F:
        (compression_block_size,) = struct.unpack_from("<I", buf, pos)
        pos += 4
    else:
        compression_block_size = block_size_field << 11

    def varint(bit: int) -> int:
        nonlocal pos
        if bits & (1 << bit):
            (value,) = struct.unpack_from("<I", buf, pos)
            pos += 4
            return value
        (value,) = struct.unpack_from("<Q", buf, pos)
        pos += 8
        return value

    offset = varint(31)
    uncompressed = varint(30)
    compressed = uncompressed if compression_slot is None else varint(29)
    return {
        "bits": bits,
        "bits_hex": f"0x{bits:08X}",
        "compression_slot": compression_slot,
        "compression": None if compression_slot is None else f"slot_{compression_slot}",
        "encrypted": bool(encrypted),
        "block_count": block_count,
        "compression_block_size": compression_block_size,
        "offset": offset,
        "uncompressed": uncompressed,
        "compressed": compressed,
    }


def parse_local_uncompressed_header(f, entry: dict[str, Any]) -> dict[str, Any]:
    """Read and validate the serialized local FPakEntry at ``entry.offset``."""
    if entry["compression_slot"] is not None:
        raise PakError(
            "compressed pak entry cannot be extracted by the stdlib-only path "
            f"(compression={entry['compression']}); use repak"
        )
    if entry["encrypted"]:
        raise PakError("encrypted pak entry cannot be extracted without the AES key")
    f.seek(entry["offset"])
    raw = f.read(LOCAL_HEADER_UNCOMPRESSED_SIZE)
    if len(raw) != LOCAL_HEADER_UNCOMPRESSED_SIZE:
        raise PakError(f"short local entry header at {entry['offset']}")
    h_off, h_comp, h_uncomp, h_method, h_hash, h_flags, h_block_size = (
        LOCAL_HEADER_UNCOMPRESSED.unpack(raw)
    )
    if h_comp != entry["compressed"] or h_uncomp != entry["uncompressed"] or h_method != 0:
        raise PakError(
            "local FPakEntry header disagrees with encoded entry: "
            f"offset={entry['offset']} header=({h_off},{h_comp},{h_uncomp},{h_method}) "
            f"encoded=({entry['offset']},{entry['compressed']},{entry['uncompressed']},0)"
        )
    if h_flags & 1:
        raise PakError(f"entry at {entry['offset']} flagged encrypted in local header")
    if h_block_size != 0:
        raise PakError(f"unexpected compression_block_size={h_block_size} for uncompressed entry")
    return {
        "header_offset_field": h_off,
        "header_compressed": h_comp,
        "header_uncompressed": h_uncomp,
        "header_compression_raw": h_method,
        "header_hash": h_hash.hex(),
        "header_flags": h_flags,
        "header_block_size": h_block_size,
        "header_size": LOCAL_HEADER_UNCOMPRESSED_SIZE,
    }


def find_ffprobe(arg: str | None) -> str | None:
    if not arg:
        return None
    if arg != "auto":
        return arg if Path(arg).exists() else None
    found = shutil.which("ffprobe")
    if found:
        return found
    # static-ffmpeg pip package ships ffprobe.exe inside site-packages.
    try:
        import static_ffmpeg  # type: ignore

        base = Path(static_ffmpeg.__file__).resolve().parent / "bin"
        for candidate in base.rglob("ffprobe.exe"):
            return str(candidate)
    except Exception:
        pass
    return None


def run_ffprobe(ffprobe: str, media: Path) -> dict[str, Any] | None:
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(media),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        return {"error": proc.stderr.strip() or f"ffprobe exit {proc.returncode}"}
    return json.loads(proc.stdout)


def extract_videos(
    pak_path: Path,
    out_dir: Path,
    ffprobe: str | None = None,
    write_mode: str = "always",
) -> dict[str, Any]:
    pak_path = pak_path.resolve()
    out_dir = out_dir.resolve()
    file_size = pak_path.stat().st_size
    with pak_path.open("rb") as f:
        footer = parse_pak_footer(f, file_size)
        f.seek(footer["index_offset"])
        index_buf = f.read(footer["index_size"])
        if len(index_buf) != footer["index_size"]:
            raise PakError("short primary index read")
        actual_index_sha1 = _sha1(index_buf)
        if actual_index_sha1 != footer["index_sha1"]:
            raise PakError(
                f"primary index SHA-1 mismatch: {actual_index_sha1} != {footer['index_sha1']}"
            )
        primary = parse_primary_index(index_buf)

        full_dir = primary["full_directory_index"]
        if not full_dir:
            raise PakError("pak has no full directory index")
        f.seek(full_dir["offset"])
        dir_buf = f.read(full_dir["size"])
        if _sha1(dir_buf) != full_dir["sha1"]:
            raise PakError("full directory index SHA-1 mismatch")
        dir_entries = parse_full_directory_index(dir_buf)

        paths = [d + n for d, n, _ in dir_entries]
        video_by_ext: dict[str, list[str]] = {}
        for p in paths:
            ext = os.path.splitext(p)[1].lower()
            if ext in VIDEO_EXTENSIONS:
                video_by_ext.setdefault(ext, []).append(p)

        mp4_entries = [(d, n, eoff) for (d, n, eoff) in dir_entries if n.lower().endswith(".mp4")]

        encoded_table_start = primary["encoded_entries_offset"]
        marker = "/Content/Bacchus/Movie/"
        movies: list[dict[str, Any]] = []
        total_bytes = 0
        for dir_name, file_name, eoff in sorted(mp4_entries, key=lambda x: (x[0] + x[1])):
            pak_rel_path = dir_name + file_name
            if marker not in "/" + pak_rel_path:
                raise PakError(f"mp4 outside expected Movie directory: {pak_rel_path}")
            rel_under_movie = ("/" + pak_rel_path).split(marker, 1)[1]
            entry = decode_encoded_pak_entry(index_buf, encoded_table_start + eoff)
            header = parse_local_uncompressed_header(f, entry)
            data_offset = entry["offset"] + header["header_size"]
            data_size = entry["uncompressed"]
            if data_size != entry["compressed"]:
                raise PakError(f"uncompressed entry has mismatched sizes: {pak_rel_path}")
            f.seek(data_offset)
            data = f.read(data_size)
            if len(data) != data_size:
                raise PakError(f"short data read for {pak_rel_path}")
            if len(data) < 12 or data[4:8] != b"ftyp":
                raise PakError(
                    f"extracted bytes do not start with an ISO BMFF ftyp box: {pak_rel_path} "
                    f"head={data[:12].hex()}"
                )
            out_path = out_dir / rel_under_movie
            out_path.parent.mkdir(parents=True, exist_ok=True)
            if write_mode == "always" or not out_path.exists():
                out_path.write_bytes(data)
            disk_sha256 = _sha256_file(out_path)
            if disk_sha256 != hashlib.sha256(data).hexdigest():
                raise PakError(f"written file hash mismatch: {out_path}")
            total_bytes += data_size
            movie: dict[str, Any] = {
                "name": os.path.splitext(file_name)[0],
                "category": rel_under_movie.split("/", 1)[0],
                "relative_path": rel_under_movie,
                "extracted_path": str(out_path),
                "pak_path_relative_to_mount": pak_rel_path,
                "encoded_entry_offset_in_index": eoff,
                "encoded_entry_offset_in_file": footer["index_offset"] + encoded_table_start + eoff,
                "encoded_entry_bits": entry["bits_hex"],
                "entry_header_offset": entry["offset"],
                "data_offset": data_offset,
                "data_size": data_size,
                "compression": "none",
                "encrypted": False,
                "sha256": disk_sha256,
                "ftyp_box": {
                    "size": struct.unpack_from(">I", data, 0)[0],
                    "major_brand": data[8:12].decode("latin1"),
                    "minor_version": struct.unpack_from(">I", data, 12)[0] if len(data) >= 16 else None,
                    "compatible_brands": [
                        data[i : i + 4].decode("latin1")
                        for i in range(16, min(len(data), struct.unpack_from(">I", data, 0)[0]), 4)
                    ],
                },
                "local_header_verified": {
                    "size": header["header_size"],
                    "compression_raw": header["header_compression_raw"],
                    "flags": header["header_flags"],
                },
            }
            if ffprobe:
                movie["ffprobe"] = run_ffprobe(ffprobe, out_path)
            movies.append(movie)

    return {
        "pak": {
            "path": str(pak_path),
            "size_bytes": file_size,
            "sha256": _sha256_file(pak_path),
        },
        "footer": footer,
        "primary_index": primary,
        "directory_entry_count": len(dir_entries),
        "video_entries_by_extension": {
            ext: len(v) for ext, v in sorted(video_by_ext.items())
        },
        "mp4_count": len(movies),
        "mp4_total_bytes": total_bytes,
        "movies": movies,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pak", type=Path, default=DEFAULT_PAK, help="source UE5 v12 .pak")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="extraction output directory")
    parser.add_argument(
        "--ffprobe",
        nargs="?",
        const="auto",
        default=None,
        help="ffprobe executable path, or omit value / 'auto' to auto-detect",
    )
    parser.add_argument("--json-out", type=Path, default=None, help="write extraction manifest JSON")
    parser.add_argument(
        "--if-missing",
        action="store_true",
        help="only rewrite files that are absent (default: always rewrite)",
    )
    args = parser.parse_args(argv)

    if not args.pak.exists():
        print(f"error: pak not found: {args.pak}", file=sys.stderr)
        return 2
    ffprobe = find_ffprobe(args.ffprobe)
    if args.ffprobe and not ffprobe:
        print(f"error: ffprobe not found: {args.ffprobe}", file=sys.stderr)
        return 2

    result = extract_videos(
        args.pak,
        args.out,
        ffprobe=ffprobe,
        write_mode="if_missing" if args.if_missing else "always",
    )
    print(
        f"extracted {result['mp4_count']} mp4 files "
        f"({result['mp4_total_bytes']} bytes) to {args.out}"
    )
    print(f"video entries by extension: {result['video_entries_by_extension']}")
    print(
        f"pak: {result['pak']['size_bytes']} bytes sha256={result['pak']['sha256']} "
        f"entries={result['directory_entry_count']} footer_version={result['footer']['version']}"
    )
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
