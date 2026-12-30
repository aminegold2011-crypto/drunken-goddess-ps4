#!/usr/bin/env python3
"""p34_synthetic_bundle.py - generate a sparse, shape-faithful synthetic bundle.

The converted 2.4 GB original asset bundle is not distributed with the repo
(original game assets are never committed).  To benchmark AssetRegistry mount
and pack-read paths at real bundle scale, this tool reads
``analysis/bundle/manifest.json`` and emits 10 sparse ``.dgpack`` files plus a
``manifest.json`` with the same pack ids, entry paths, alignments, codecs,
residency classes and raw sizes (~3.89 GB raw / ~2.30 GB packed, 2548 packed
entries + 85 loose entries).

Payloads are synthetic:
  * ``codec=none`` payloads are holes (read back as zero bytes);
  * ``codec=zlib`` payloads are real zlib streams of zero bytes (valid
    deflate + adler32, compressed with level 1, so slightly smaller than the
    original 122 MB of compressed data - total packed size ~2.30 GB vs the
    real 2.425 GB);
  * index CRC-32 values are the CRC-32 of the zero payloads;
  * pack ``bytes`` / ``sha256`` in the generated manifest match the synthetic
    files.  Per-entry ``sha256`` metadata is inherited from the real manifest
    and is NOT the digest of the synthetic zero payload (mount only verifies
    entry SHA-256 when MountOptions::verify_entry_sha256 is enabled; the
    benchmark does not enable it).

Windows NTFS sparse files keep physical disk usage near the ~2 MB of real
bytes (headers, indexes, zlib streams); logical file sizes match the manifest.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import msvcrt
import os
import struct
import sys
import time
import zlib
from pathlib import Path

MAGIC = b"DGPACK\r\n"
VERSION_MAJOR = 1
VERSION_MINOR = 0
HEADER_SIZE = 64
INDEX_HEADER_SIZE = 16
ENTRY_SIZE = 48
FLAG_SORTED = 0x1
HEADER_ALIGNMENT = 16
TYPE_IDS = {
    "unknown": 0,
    "texture": 1,
    "audio": 2,
    "video": 3,
    "data": 4,
    "font": 5,
    "text": 6,
    "other": 7,
    "raw": 7,  # mirrors asset_manifest.cpp: AssetCategory::Raw -> AssetType::Other
}
HEADER_PREFIX = struct.Struct("<8sHHIIIQQQIII")
INDEX_HEADER = struct.Struct("<IIII")
ENTRY = struct.Struct("<IIHHIQQQII")

ZERO_CHUNK = bytes(1 << 20)


def crc32_zeros(size: int, cache: dict[int, int]) -> int:
    if size in cache:
        return cache[size]
    crc = 0
    remaining = size
    while remaining > 0:
        n = min(remaining, len(ZERO_CHUNK))
        crc = zlib.crc32(ZERO_CHUNK[:n], crc)
        remaining -= n
    crc &= 0xFFFFFFFF
    cache[size] = crc
    return crc


def zlib_zeros(size: int, cache: dict[int, bytes]) -> bytes:
    if size in cache:
        return cache[size]
    comp = zlib.compressobj(1, zlib.DEFLATED, 15)
    parts: list[bytes] = []
    remaining = size
    while remaining > 0:
        n = min(remaining, len(ZERO_CHUNK))
        parts.append(comp.compress(ZERO_CHUNK[:n]))
        remaining -= n
    parts.append(comp.flush())
    out = b"".join(parts)
    # Validate the generated stream cheaply by decompressing in chunks.
    dec = zlib.decompressobj()
    total = 0
    for off in range(0, len(out), 1 << 16):
        chunk = dec.decompress(out[off:off + (1 << 16)])
        total += len(chunk)
    tail = dec.flush()
    total += len(tail)
    if total != size or not dec.eof or dec.unused_data:
        raise RuntimeError(f"zlib zero stream self-check failed for {size}")
    cache[size] = out
    return out


def align_up(value: int, alignment: int) -> int:
    return (value + alignment - 1) // alignment * alignment


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(4 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def set_sparse(f) -> None:
    if os.name != "nt":
        return
    handle = msvcrt.get_osfhandle(f.fileno())
    returned = ctypes.c_uint32(0)
    ok = ctypes.windll.kernel32.DeviceIoControl(
        ctypes.c_void_p(handle),
        0x000900C4,  # FSCTL_SET_SPARSE
        None,
        0,
        None,
        0,
        ctypes.byref(returned),
        None,
    )
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


def allocated_size(path: Path) -> int:
    if os.name != "nt":
        return path.stat().st_size
    return ctypes.windll.kernel32.GetCompressedFileSizeW(str(path), None)


def build(manifest_path: Path, out_dir: Path) -> dict:
    doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    packs = doc["packs"]
    entries = doc["entries"]
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "packs").mkdir(parents=True, exist_ok=True)

    by_pack: dict[str, list[dict]] = {p["id"]: [] for p in packs}
    for e in entries:
        if e.get("storage") == "pack":
            by_pack[e["pack"]].append(e)

    crc_cache: dict[int, int] = {}
    zlib_cache: dict[int, bytes] = {}
    pack_info = {}
    total_logical = 0
    total_allocated = 0
    total_real_declared = sum(int(p["bytes"]) for p in packs)
    t0 = time.perf_counter()

    for pack in packs:
        pid = pack["id"]
        pack_entries = sorted(by_pack[pid], key=lambda e: e["path"])
        count = len(pack_entries)
        path_blob_size = sum(len(e["path"].encode("ascii")) for e in pack_entries)
        index_size = INDEX_HEADER_SIZE + count * ENTRY_SIZE + path_blob_size
        index_offset = HEADER_SIZE
        index_end = index_offset + index_size

        # First pass: compute synthetic stored sizes and payloads.
        items = []
        for e in pack_entries:
            raw_size = int(e["raw_size"])
            codec = e["codec"]
            if codec == "zlib":
                payload = zlib_zeros(raw_size, zlib_cache)
                stored_size = len(payload)
                compression = 1
            elif codec == "none":
                payload = None
                stored_size = raw_size
                compression = 0
            else:
                raise ValueError(f"unsupported codec {codec!r}")
            items.append({
                "entry": e,
                "path": e["path"],
                "type": TYPE_IDS[e["type"]],
                "compression": compression,
                "payload": payload,
                "stored_size": stored_size,
                "raw_size": raw_size,
                "crc32": crc32_zeros(raw_size, crc_cache),
                "align": int(e["align"]),
            })

        # Second pass: offsets (first payload aligned after index to min 16,
        # then each entry aligned to its declared alignment).
        cursor = align_up(index_end, HEADER_ALIGNMENT)
        path_cursor = INDEX_HEADER_SIZE + count * ENTRY_SIZE
        records: list[bytes] = []
        path_chunks: list[bytes] = []
        zlib_writes: list[tuple[int, bytes]] = []
        for item in items:
            offset = align_up(cursor, item["align"])
            path_bytes = item["path"].encode("ascii")
            records.append(ENTRY.pack(
                path_cursor,
                len(path_bytes),
                item["type"],
                item["compression"],
                0,
                offset,
                item["stored_size"],
                item["raw_size"],
                item["crc32"],
                0,
            ))
            path_chunks.append(path_bytes)
            path_cursor += len(path_bytes)
            if item["payload"] is not None:
                zlib_writes.append((offset, item["payload"]))
            item["entry"]["offset"] = offset
            item["entry"]["size"] = item["stored_size"]
            cursor = offset + item["stored_size"]

        total_size = cursor if count else index_end
        index = bytearray(index_size)
        INDEX_HEADER.pack_into(index, 0, count, path_blob_size, ENTRY_SIZE, 0)
        for i, rec in enumerate(records):
            index[INDEX_HEADER_SIZE + i * ENTRY_SIZE:
                  INDEX_HEADER_SIZE + (i + 1) * ENTRY_SIZE] = rec
        path_blob = b"".join(path_chunks)
        index[INDEX_HEADER_SIZE + count * ENTRY_SIZE:] = path_blob
        index_crc = zlib.crc32(bytes(index)) & 0xFFFFFFFF

        header_prefix = HEADER_PREFIX.pack(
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
            HEADER_ALIGNMENT,
            0,
        )
        header_crc = zlib.crc32(header_prefix) & 0xFFFFFFFF
        header = header_prefix + struct.pack("<I", header_crc)

        out_path = out_dir / pack["path"]
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "wb") as f:
            set_sparse(f)
            f.write(header)
            f.write(index)
            for offset, payload in zlib_writes:
                f.seek(offset)
                f.write(payload)
            f.truncate(total_size)
        actual_size = out_path.stat().st_size
        if actual_size != total_size:
            raise RuntimeError(
                f"pack {pid}: wrote {actual_size} bytes, expected {total_size}")
        alloc = allocated_size(out_path)
        digest = sha256_file(out_path)
        pack["bytes"] = total_size
        pack["sha256"] = digest
        total_logical += total_size
        total_allocated += alloc
        pack_info[pid] = {
            "path": pack["path"],
            "bytes": total_size,
            "real_manifest_bytes": None,
            "allocated_on_disk": alloc,
            "entry_count": count,
            "index_size": index_size,
            "zlib_entries": sum(1 for i in items if i["compression"] == 1),
            "zlib_stored_bytes": sum(i["stored_size"] for i in items
                                     if i["compression"] == 1),
            "sha256": digest,
        }

    # Preserve original declared bytes in the report for comparison.
    real_packs = {p["id"]: p for p in json.loads(
        manifest_path.read_text(encoding="utf-8"))["packs"]}
    for pid, info in pack_info.items():
        info["real_manifest_bytes"] = int(real_packs[pid]["bytes"])

    manifest_out = out_dir / "manifest.json"
    manifest_out.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")

    info = {
        "schema": "p34.synthetic-bundle/1",
        "source_manifest": str(manifest_path).replace("\\", "/"),
        "generated_manifest": str(manifest_out).replace("\\", "/"),
        "elapsed_sec": round(time.perf_counter() - t0, 3),
        "packs": len(packs),
        "packed_entries": sum(1 for e in entries if e["storage"] == "pack"),
        "loose_entries": sum(1 for e in entries if e["storage"] == "loose"),
        "total_logical_bytes": total_logical,
        "real_manifest_total_bytes": total_real_declared,
        "logical_ratio_vs_real": round(total_logical / total_real_declared, 6),
        "total_allocated_bytes": total_allocated,
        "pack_info": pack_info,
        "note": ("zero-filled sparse payloads; zlib streams of zeros; "
                 "per-entry sha256 inherited and not matching synthetic data"),
    }
    return info


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="analysis/bundle/manifest.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--info", default="")
    args = ap.parse_args()
    info = build(Path(args.manifest), Path(args.out))
    text = json.dumps(info, indent=2) + "\n"
    if args.info:
        Path(args.info).parent.mkdir(parents=True, exist_ok=True)
        Path(args.info).write_text(text, encoding="utf-8")
    print(json.dumps({
        "packs": info["packs"],
        "packed_entries": info["packed_entries"],
        "loose_entries": info["loose_entries"],
        "total_logical_bytes": info["total_logical_bytes"],
        "real_manifest_total_bytes": info["real_manifest_total_bytes"],
        "total_allocated_bytes": info["total_allocated_bytes"],
        "elapsed_sec": info["elapsed_sec"],
        "manifest": info["generated_manifest"],
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
