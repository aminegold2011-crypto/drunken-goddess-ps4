#!/usr/bin/env python3
"""Extract and decode all BINKA/UEBA audio assets from the original UE5 build.

Task e03 (agent-38) - Audio extraction pipeline and converted manifest.

What it does
------------
1. Reads the shipped UE5 IoStore container (``PUKEY_GODDESS_SHOT_TRICK-Windows.utoc``
   + ``.ucas``) through the clean-room TOC v8 parser in
   ``tools/ue5/decompress_probe.py`` and extracts every audio asset's
   ``.uasset`` + ``.ubulk`` chunks.  Oodle blocks are decompressed through a
   user-supplied runtime DLL (either a full Oodle runtime exporting
   ``OodleLZ_Decompress`` or the open-source powzix/ooz build exporting
   ``ooz_decompress``).  No proprietary DLL is committed.
2. Parses each ``.uasset`` for the SoundWave ``ABEU`` (UE Bink Audio) header and
   chunk table, and each ``.ubulk`` for its ``SEEK`` chunk/packet framing
   (``0x9999`` sync, optional ``0xFFFF`` extended last-packet header).
3. Decodes every BINKA packet with the vendored clean-room vgmstream BINKA
   decoder (UEBA / Bink Audio 2 mode) built as a small local DLL by
   ``tools/audio/build_binka.ps1`` or ``build_binka.sh``; converts the
   PCM16-like float output to signed 16-bit PCM (clamp(lrintf(x))).
4. Writes deterministic WAV files (RIFF/WAVE PCM s16le) to
   ``C:\\dgps4-cache\\analysis\\audio\\decoded\\<category>\\<asset>.wav`` and
   writes ``analysis/audio/extracted_manifest.json`` with per-asset path,
   source asset, output name, duration, sha256 and decoder/format metadata.

Formats found in the original build
-----------------------------------
* Source codec: ``BINKA`` (Unreal's Bink Audio 2 variant, ``ABEU`` header,
  ``SEEK`` packet chunks).  No WEM/CRI, OGG, ADPCM, OPUS, RADA or PCM assets
  exist in the game audio tree.
* Output: RIFF/WAVE, PCM signed 16-bit little-endian, native sample rate
  (48 kHz for 889/890 game SoundWaves, 44.1 kHz for ``Voice/YourMemoOpen``)
  and native channel count (mono/stereo).

Usage
-----
    python tools/audio/extract_audio.py ^
        --oodle-dll C:\\path\\to\\ooz.dll ^
        --binka-dll tools/audio/_build/binka.dll

    python tools/audio/extract_audio.py --help

Default paths: ``--utoc/--ucas`` point at
``C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Content\\Paks``,
``--out-dir`` at ``C:\\dgps4-cache\\analysis\\audio\\decoded``, ``--manifest``
at ``analysis/audio/extracted_manifest.json`` inside the repository.
"""

from __future__ import annotations

import argparse
import ctypes
import datetime as _dt
import hashlib
import json
import os
import platform
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOOL_REL_PATH = "tools/audio/extract_audio.py"
REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_CACHE = Path(os.environ.get("DGPS4_CACHE", r"C:\dgps4-cache"))
DEFAULT_PAKS_DIR = (
    DEFAULT_CACHE / "original" / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks"
)
DEFAULT_UTOC = DEFAULT_PAKS_DIR / "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"
DEFAULT_UCAS = DEFAULT_PAKS_DIR / "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"
DEFAULT_OUT_DIR = DEFAULT_CACHE / "analysis" / "audio" / "decoded"
DEFAULT_MANIFEST = REPO_ROOT / "analysis" / "audio" / "extracted_manifest.json"
DEFAULT_BINKA_DLL = (
    REPO_ROOT / "tools" / "audio" / "_build" / ("binka.dll" if os.name == "nt" else "libbinka.so")
)

GAME_AUDIO_PREFIX = "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Audio/"
GAME_PACKAGE_PREFIX = "/Game/Bacchus/Audio/"
EDITOR_AUDIO_PREFIX = "Engine/Content/VREditor/Sounds/"
EDITOR_PACKAGE_PREFIX = "/Engine/VREditor/Sounds/"

ABEU_MAGIC = b"ABEU"
SEEK_MAGIC = b"SEEK"
PACKET_SYNC = 0x9999
EXTENDED_PACKET_MARKER = 0xFFFF
ABEU_TAIL_CHECKSUM = 0x9E2A83C1  # observed u32 trailer after the chunk table
WAV_HEADER_SIZE = 44

# ABEU header layout (28 bytes): magic, version, channels, pad, sample_rate,
# num_frames, max_packet_bytes, w12, u14, w18, w1a.
ABEU_STRUCT = struct.Struct("<4sBBHIIHHIHH")


class AudioExtractionError(RuntimeError):
    """Raised for malformed audio containers or a failed decode."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def wav_header(sample_rate: int, channels: int, frames: int) -> bytes:
    data_bytes = frames * channels * 2
    return struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_bytes,
        b"WAVE",
        b"fmt ",
        16,
        1,  # WAVE_FORMAT_PCM
        channels,
        sample_rate,
        sample_rate * channels * 2,
        channels * 2,
        16,
        b"data",
        data_bytes,
    )


# ---------------------------------------------------------------------------
# Oodle runtime adapter (full Oodle runtime or open-source ooz)
# ---------------------------------------------------------------------------


class OodleAdapter:
    """ctypes wrapper accepting either OodleLZ_Decompress or ooz_decompress."""

    def __init__(self, dll_path: str) -> None:
        path = Path(dll_path)
        if not path.is_file():
            raise AudioExtractionError(f"Oodle runtime DLL not found: {path}")
        self.path = str(path)
        try:
            self._lib = ctypes.CDLL(str(path))
        except OSError as exc:
            raise AudioExtractionError(f"could not load Oodle runtime {path}: {exc}") from exc

        if hasattr(self._lib, "OodleLZ_Decompress"):
            fn = self._lib.OodleLZ_Decompress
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
            self._mode = "oodle"
            self.symbol = "OodleLZ_Decompress"
        elif hasattr(self._lib, "ooz_decompress"):
            fn = self._lib.ooz_decompress
            fn.restype = ctypes.c_int
            fn.argtypes = [
                ctypes.c_char_p,  # src
                ctypes.c_int,  # src_len
                ctypes.c_void_p,  # dst
                ctypes.c_int,  # dst_len
            ]
            self._fn = fn
            self._mode = "ooz"
            self.symbol = "ooz_decompress"
        else:
            raise AudioExtractionError(
                f"{path} exports neither OodleLZ_Decompress nor ooz_decompress; "
                "pass a full Oodle runtime DLL or a powzix/ooz build"
            )

    def decompress(self, src: bytes, raw_len: int) -> bytes:
        if raw_len == 0:
            return b""
        if self._mode == "oodle":
            out = ctypes.create_string_buffer(raw_len)
            ret = self._fn(src, len(src), out, raw_len, 1, 0, 0, None, 0, None, None, None, 0, 3)
            if ret != raw_len:
                raise AudioExtractionError(
                    f"OodleLZ_Decompress failed: returned {ret}, expected {raw_len} "
                    f"bytes from {len(src)} compressed bytes"
                )
            return out.raw[:raw_len]
        # ooz writes slightly past the end on some Kraken streams; pad the buffer.
        out = ctypes.create_string_buffer(raw_len + 0x1000)
        ret = self._fn(src, len(src), out, raw_len)
        if ret != raw_len:
            raise AudioExtractionError(
                f"ooz_decompress failed: returned {ret}, expected {raw_len} "
                f"bytes from {len(src)} compressed bytes"
            )
        return out.raw[:raw_len]


# ---------------------------------------------------------------------------
# BINKA (UE Bink Audio 2) ctypes wrapper around vendored vgmstream decoder
# ---------------------------------------------------------------------------


class BinkaDecoder:
    def __init__(self, dll_path: str) -> None:
        path = Path(dll_path)
        if not path.is_file():
            raise AudioExtractionError(
                f"BINKA decoder DLL not found: {path}. "
                "Build it first with tools/audio/build_binka.ps1 (or build_binka.sh)."
            )
        self.path = str(path)
        try:
            self._lib = ctypes.CDLL(str(path))
        except OSError as exc:
            raise AudioExtractionError(f"could not load BINKA decoder {path}: {exc}") from exc
        try:
            self._open = self._lib.binka_open
            self._frames = self._lib.binka_frames
            self._decode = self._lib.binka_decode_pcm16
            self._close = self._lib.binka_close
        except AttributeError as exc:
            raise AudioExtractionError(f"{path} is not a compatible BINKA decoder DLL: {exc}") from exc
        self._open.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
        self._open.restype = ctypes.c_void_p
        self._frames.argtypes = [ctypes.c_void_p]
        self._frames.restype = ctypes.c_int
        self._decode.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_void_p,
        ]
        self._decode.restype = ctypes.c_int
        self._close.argtypes = [ctypes.c_void_p]
        self._close.restype = None

    def open(self, sample_rate: int, channels: int) -> int:
        handle = self._open(sample_rate, channels, 1)  # 1 = BINKA_UEBA
        if not handle:
            raise AudioExtractionError(
                f"binka_open({sample_rate}, {channels}, UEBA) failed"
            )
        return handle

    def frames(self, handle: int) -> int:
        return self._frames(handle)

    def decode_pcm16(self, handle: int, payload: bytes, channels: int, out_buf: Any) -> int:
        return self._decode(handle, payload, len(payload), channels, out_buf)

    def close(self, handle: int) -> None:
        self._close(handle)


# ---------------------------------------------------------------------------
# ABEU / SEEK format parsing
# ---------------------------------------------------------------------------


def parse_abeu_headers(uasset: bytes, label: str) -> List[Dict[str, Any]]:
    """Return every ABEU header found in a SoundWave uasset (usually one)."""
    headers: List[Dict[str, Any]] = []
    pos = 0
    while True:
        pos = uasset.find(ABEU_MAGIC, pos)
        if pos < 0:
            break
        if pos + ABEU_STRUCT.size <= len(uasset):
            (
                _magic,
                ver,
                channels,
                pad,
                sample_rate,
                frames,
                max_packet,
                w12,
                u14,
                w18,
                w1a,
            ) = ABEU_STRUCT.unpack_from(uasset, pos)
            headers.append(
                {
                    "offset": pos,
                    "version": ver,
                    "channels": channels,
                    "pad": pad,
                    "sample_rate": sample_rate,
                    "frames": frames,
                    "max_packet": max_packet,
                    "w12": w12,
                    "u14": u14,
                    "w18": w18,
                    "w1a": w1a,
                }
            )
        pos += 4
    if not headers:
        raise AudioExtractionError(f"{label}: no ABEU header in uasset ({len(uasset)} bytes)")
    first = headers[0]
    if first["version"] != 1:
        raise AudioExtractionError(f"{label}: unsupported ABEU version {first['version']}")
    if first["channels"] < 1 or first["channels"] > 8:
        raise AudioExtractionError(f"{label}: unsupported channel count {first['channels']}")
    if first["sample_rate"] < 300 or first["sample_rate"] > 192000:
        raise AudioExtractionError(f"{label}: unsupported sample rate {first['sample_rate']}")
    if first["frames"] <= 0:
        raise AudioExtractionError(f"{label}: zero frame count")
    return headers


def parse_abeu_tail(uasset: bytes, abeu_offset: int) -> Optional[List[Dict[str, int]]]:
    """Parse the chunk table that follows a single-ABEU header, if present.

    Layout after the 28-byte ABEU header:
        u32 28, u32 28,
        N x {u32 type=3, u32 index (1..N), u32 bytes, u32 bytes, u32 start_frame},
        u32 0x9E2A83C1 trailer.
    Returns None when the tail does not match (e.g. Footstep_Outside, whose
    uasset contains two ABEU blobs/exports; SEEK chunks + ABEU frames are then
    used directly).
    """
    tail = uasset[abeu_offset + ABEU_STRUCT.size :]
    if len(tail) < 12 or (len(tail) - 12) % 20 != 0:
        return None
    h1, h2 = struct.unpack_from("<II", tail, 0)
    n = (len(tail) - 12) // 20
    if h1 != 28 or h2 != 28 or n == 0:
        return None
    entries: List[Dict[str, int]] = []
    for i in range(n):
        t, idx, a1, a2, start = struct.unpack_from("<IIIII", tail, 8 + i * 20)
        if t != 3 or idx != i + 1 or a1 != a2:
            return None
        entries.append({"index": idx, "bytes": a1, "start_frame": start})
    checksum = struct.unpack_from("<I", tail, 8 + n * 20)[0]
    if checksum != ABEU_TAIL_CHECKSUM:
        return None
    return entries


def parse_seek_chunks(ubulk: bytes, label: str) -> List[Dict[str, Any]]:
    """Parse all SEEK chunks and BINKA packets from a SoundWave .ubulk."""
    chunks: List[Dict[str, Any]] = []
    q = 0
    total = len(ubulk)
    while q < total:
        if ubulk[q : q + 4] != SEEK_MAGIC:
            raise AudioExtractionError(
                f"{label}: expected SEEK magic at ubulk offset {q}, got {ubulk[q:q+8].hex()}"
            )
        if q + 15 > total:
            raise AudioExtractionError(f"{label}: truncated SEEK header at {q}")
        version = ubulk[q + 4]
        block_samples = struct.unpack_from("<H", ubulk, q + 5)[0]
        start_frame = struct.unpack_from("<I", ubulk, q + 7)[0]
        entries = struct.unpack_from("<I", ubulk, q + 11)[0]
        if entries == 0:
            raise AudioExtractionError(f"{label}: SEEK chunk at {q} has zero entries")
        table_off = q + 15
        table_end = table_off + entries * 2
        if table_end > total:
            raise AudioExtractionError(f"{label}: truncated SEEK table at {q}")
        table = struct.unpack_from(f"<{entries}H", ubulk, table_off)
        if table[0] != 0:
            raise AudioExtractionError(
                f"{label}: SEEK chunk at {q} table[0]={table[0]} (expected 0)"
            )

        p = table_end
        packets: List[Tuple[int, int, int, bool]] = []
        chunk_max_packet = 0
        ext_packets = 0
        for i in range(entries):
            pkt_start = p
            if p + 4 > total:
                raise AudioExtractionError(f"{label}: truncated packet header at {p}")
            sync, payload_size = struct.unpack_from("<HH", ubulk, p)
            if sync != PACKET_SYNC:
                raise AudioExtractionError(
                    f"{label}: bad packet sync 0x{sync:04x} at ubulk offset {p} "
                    f"(chunk {q}, packet {i})"
                )
            p += 4
            valid_samples = block_samples
            extended = False
            if payload_size == EXTENDED_PACKET_MARKER:
                if p + 4 > total:
                    raise AudioExtractionError(f"{label}: truncated extended packet header at {p}")
                payload_size, valid_samples = struct.unpack_from("<HH", ubulk, p)
                p += 4
                extended = True
                ext_packets += 1
            if payload_size == 0 or valid_samples == 0:
                raise AudioExtractionError(
                    f"{label}: empty packet in chunk {q} packet {i} "
                    f"(size={payload_size}, samples={valid_samples})"
                )
            if p + payload_size > total:
                raise AudioExtractionError(
                    f"{label}: truncated packet payload at {p} (size {payload_size})"
                )
            if i < entries - 1:
                expected = p + payload_size - pkt_start
                if table[i + 1] != expected:
                    raise AudioExtractionError(
                        f"{label}: SEEK table mismatch chunk@{q} packet {i}: "
                        f"table[{i + 1}]={table[i + 1]} expected {expected}"
                    )
            packets.append((p, payload_size, valid_samples, extended))
            if payload_size > chunk_max_packet:
                chunk_max_packet = payload_size
            p += payload_size

        chunks.append(
            {
                "offset": q,
                "version": version,
                "block_samples": block_samples,
                "start_frame": start_frame,
                "entries": entries,
                "packets": packets,
                "bytes": p - q,
                "max_packet": chunk_max_packet,
                "extended_packets": ext_packets,
                "samples_total": sum(pkt[2] for pkt in packets),
            }
        )
        q = p
    if not chunks:
        raise AudioExtractionError(f"{label}: empty ubulk")
    return chunks


# ---------------------------------------------------------------------------
# Target discovery
# ---------------------------------------------------------------------------


def discover_targets(container: Any) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Group IoStore directory entries into audio targets and metadata-only assets."""
    by_base: Dict[Tuple[str, str], Dict[str, Dict[str, Any]]] = defaultdict(dict)
    for entry in container.file_entries:
        np = entry["normalized_path"]
        if np.startswith(GAME_AUDIO_PREFIX):
            scope = "game"
            rel = np[len(GAME_AUDIO_PREFIX) :]
        elif np.startswith(EDITOR_AUDIO_PREFIX):
            scope = "engine_vreditor"
            rel = np[len(EDITOR_AUDIO_PREFIX) :]
        else:
            continue
        base, ext = os.path.splitext(rel)
        ext = ext.lower()
        if ext not in (".uasset", ".ubulk"):
            continue
        by_base[(scope, base)][ext.lstrip(".")] = entry

    targets: List[Dict[str, Any]] = []
    metadata_only: List[Dict[str, Any]] = []
    for (scope, base), files in sorted(by_base.items()):
        rel_base = base.replace("\\", "/")
        category = rel_base.split("/", 1)[0] if "/" in rel_base else "(root)"
        if scope == "game":
            source_asset = GAME_PACKAGE_PREFIX + rel_base
            rel_wav = rel_base + ".wav"
            scope_label = "game"
        else:
            source_asset = EDITOR_PACKAGE_PREFIX + rel_base
            rel_wav = "EditorUI/" + rel_base.replace("/", "_") + ".wav"
            category = "EditorUI"
            scope_label = "engine_vreditor"
        if "ubulk" not in files:
            metadata_only.append(
                {
                    "scope": scope_label,
                    "category": category,
                    "source_asset": source_asset,
                    "source_uasset": files["uasset"]["normalized_path"],
                    "bytes": container.chunks[files["uasset"]["chunk_index"]].length,
                }
            )
            continue
        if "uasset" not in files:
            metadata_only.append(
                {
                    "scope": scope_label,
                    "category": category,
                    "source_asset": source_asset,
                    "source_ubulk": files["ubulk"]["normalized_path"],
                    "bytes": container.chunks[files["ubulk"]["chunk_index"]].length,
                }
            )
            continue
        targets.append(
            {
                "scope": scope_label,
                "category": category,
                "rel_base": rel_base,
                "rel_wav": rel_wav,
                "source_asset": source_asset,
                "uasset_path": files["uasset"]["normalized_path"],
                "ubulk_path": files["ubulk"]["normalized_path"],
                "uasset_index": files["uasset"]["chunk_index"],
                "ubulk_index": files["ubulk"]["chunk_index"],
            }
        )
    targets.sort(key=lambda t: (0 if t["scope"] == "game" else 1, t["rel_wav"]))
    metadata_only.sort(key=lambda t: (t["scope"], t["source_asset"]))
    return targets, metadata_only


# ---------------------------------------------------------------------------
# Per-asset extraction / decode
# ---------------------------------------------------------------------------


def extract_and_decode(
    target: Dict[str, Any],
    container: Any,
    binka: BinkaDecoder,
    out_dir: Path,
    verify_source_hashes: bool,
) -> Dict[str, Any]:
    label = target["source_asset"]
    asset_res = container.extract_chunk(target["uasset_index"], verify_hash=verify_source_hashes)
    bulk_res = container.extract_chunk(target["ubulk_index"], verify_hash=verify_source_hashes)
    uasset = asset_res["data"]
    ubulk = bulk_res["data"]

    abeu_headers = parse_abeu_headers(uasset, label)
    abeu = abeu_headers[0]
    sr = abeu["sample_rate"]
    ch = abeu["channels"]
    frames = abeu["frames"]
    tail_entries = parse_abeu_tail(uasset, abeu["offset"])
    chunks = parse_seek_chunks(ubulk, label)

    if tail_entries is not None:
        if len(tail_entries) != len(chunks):
            raise AudioExtractionError(
                f"{label}: ABEU chunk table has {len(tail_entries)} entries, "
                f"ubulk has {len(chunks)} SEEK chunks"
            )
        for i, (te, ck) in enumerate(zip(tail_entries, chunks)):
            if te["bytes"] != ck["bytes"] or te["start_frame"] != ck["start_frame"]:
                raise AudioExtractionError(
                    f"{label}: ABEU chunk table entry {i} mismatch "
                    f"(table bytes={te['bytes']} start={te['start_frame']}; "
                    f"SEEK bytes={ck['bytes']} start={ck['start_frame']})"
                )

    block_samples = chunks[0]["block_samples"]
    max_packet_all_chunks = max(c["max_packet"] for c in chunks)
    total_packets_all_chunks = sum(c["entries"] for c in chunks)
    total_ext_all_chunks = sum(c["extended_packets"] for c in chunks)

    rel_wav = target["rel_wav"]
    wav_path = out_dir / Path(rel_wav)
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = wav_path.with_name(wav_path.name + ".tmp")

    handle = binka.open(sr, ch)
    try:
        frame_out = binka.frames(handle)
        if frame_out != block_samples:
            raise AudioExtractionError(
                f"{label}: decoder frame size {frame_out} != SEEK block_samples {block_samples}"
            )
        out_buf = (ctypes.c_int16 * (frame_out * ch))()
        out_view = memoryview(out_buf).cast("B")

        decoded_frames = 0
        packets_decoded = 0
        ext_packets_decoded = 0
        duplicate_chunks_skipped = 0
        try:
            with open(tmp_path, "wb") as fh:
                fh.write(wav_header(sr, ch, frames))
                for ci, ck in enumerate(chunks):
                    if ck["block_samples"] != frame_out:
                        raise AudioExtractionError(
                            f"{label}: chunk {ci} block_samples {ck['block_samples']} != {frame_out}"
                        )
                    if ck["start_frame"] < decoded_frames:
                        # Footstep_Outside ships two identical SEEK chunks (duplicate
                        # export); skip a chunk that lies entirely in decoded audio.
                        if ck["start_frame"] + ck["samples_total"] <= decoded_frames:
                            duplicate_chunks_skipped += 1
                            continue
                        raise AudioExtractionError(
                            f"{label}: chunk {ci} start_frame {ck['start_frame']} overlaps "
                            f"decoded frames {decoded_frames} non-trivially"
                        )
                    if ck["start_frame"] != decoded_frames:
                        raise AudioExtractionError(
                            f"{label}: chunk {ci} start_frame {ck['start_frame']} != "
                            f"decoded frames {decoded_frames}"
                        )
                    for poff, psize, valid_samples, extended in ck["packets"]:
                        payload = ubulk[poff : poff + psize]
                        n = binka.decode_pcm16(handle, payload, ch, out_buf)
                        if n != frame_out:
                            raise AudioExtractionError(
                                f"{label}: BINKA decode returned {n} frames, expected {frame_out} "
                                f"(chunk {ci}, packet {packets_decoded})"
                            )
                        if decoded_frames + valid_samples > frames:
                            raise AudioExtractionError(
                                f"{label}: decoded samples exceed ABEU frames "
                                f"({decoded_frames} + {valid_samples} > {frames})"
                            )
                        fh.write(out_view[: valid_samples * ch * 2])
                        decoded_frames += valid_samples
                        packets_decoded += 1
                        if extended:
                            ext_packets_decoded += 1
                if decoded_frames != frames:
                    raise AudioExtractionError(
                        f"{label}: decoded {decoded_frames} frames, ABEU declares {frames}"
                    )
            if tmp_path.stat().st_size != WAV_HEADER_SIZE + frames * ch * 2:
                raise AudioExtractionError(
                    f"{label}: WAV size {tmp_path.stat().st_size} != expected "
                    f"{WAV_HEADER_SIZE + frames * ch * 2}"
                )
            os.replace(tmp_path, wav_path)
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink()
            raise
    finally:
        binka.close(handle)

    wav_bytes = wav_path.stat().st_size
    wav_sha = sha256_file(wav_path)

    record: Dict[str, Any] = {
        "path": rel_wav,
        "output_name": Path(rel_wav).name,
        "decoded_path": str(wav_path),
        "scope": target["scope"],
        "in_game_audio": target["scope"] == "game",
        "category": target["category"],
        "source_asset": target["source_asset"],
        "source_uasset": target["uasset_path"],
        "source_ubulk": target["ubulk_path"],
        "source_uasset_bytes": len(uasset),
        "source_ubulk_bytes": len(ubulk),
        "duration": frames / sr,
        "duration_samples": frames,
        "frames": frames,
        "sample_rate": sr,
        "channels": ch,
        "bits_per_sample": 16,
        "format": "wav_pcm_s16le",
        "bytes": wav_bytes,
        "sha256": wav_sha,
        "binka": {
            "codec": "BINKA (UE Bink Audio 2 variant, ABEU header + SEEK chunks)",
            "abeu_version": abeu["version"],
            "abeu_occurrences": len(abeu_headers),
            "chunks": len(chunks),
            "packets": packets_decoded,
            "extended_packets": ext_packets_decoded,
            "duplicate_chunks_skipped": duplicate_chunks_skipped,
            "max_packet_bytes": max_packet_all_chunks,
            "abeu_max_packet_bytes": abeu["max_packet"],
            "max_packet_matches_abeu": max_packet_all_chunks == abeu["max_packet"],
            "tail_chunk_table_verified": tail_entries is not None,
            "total_packets_in_ubulk": total_packets_all_chunks,
            "total_extended_packets_in_ubulk": total_ext_all_chunks,
        },
    }
    return record


# ---------------------------------------------------------------------------
# Manifest summary
# ---------------------------------------------------------------------------


def category_stats(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for cat in sorted({r["category"] for r in records}):
        rows = [r for r in records if r["category"] == cat]
        out[cat] = {
            "files": len(rows),
            "duration_seconds": sum(r["duration"] for r in rows),
            "frames": sum(r["frames"] for r in rows),
            "bytes": sum(r["bytes"] for r in rows),
            "channels": dict(sorted(Counter(r["channels"] for r in rows).items())),
            "sample_rates": dict(sorted(Counter(r["sample_rate"] for r in rows).items())),
        }
    return out


def build_manifest(
    records: List[Dict[str, Any]],
    failures: List[Dict[str, Any]],
    metadata_only: List[Dict[str, Any]],
    container: Any,
    utoc: Path,
    ucas: Path,
    out_dir: Path,
    oodle: OodleAdapter,
    binka: BinkaDecoder,
    stale_files: List[str],
    elapsed_seconds: float,
) -> Dict[str, Any]:
    records = sorted(
        records,
        key=lambda r: (0 if r["scope"] == "game" else 1, r["path"]),
    )
    for i, r in enumerate(records):
        r["index"] = i

    game = [r for r in records if r["scope"] == "game"]
    editor = [r for r in records if r["scope"] == "engine_vreditor"]
    all_chunks = sum(r["binka"]["chunks"] for r in records)
    all_packets = sum(r["binka"]["packets"] for r in records)
    all_ext = sum(r["binka"]["extended_packets"] for r in records)
    dup_assets = [
        r["path"] for r in records if r["binka"]["duplicate_chunks_skipped"] > 0
    ]
    tail_unverified = [
        r["path"] for r in records if not r["binka"]["tail_chunk_table_verified"]
    ]
    max_packet_mismatch = [
        r["path"] for r in records if not r["binka"]["max_packet_matches_abeu"]
    ]

    return {
        "schema": "dgps4.audio-extraction.v1",
        "task": "e03",
        "generated_utc": utc_now_iso(),
        "generator": TOOL_REL_PATH,
        "tool_versions": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "binka_decoder": "vendored vgmstream binka_dec (UEBA/Bink Audio 2 mode), tools/audio/binka/",
            "binka_dll_sha256": sha256_file(Path(binka.path)),
            "oodle_symbol": oodle.symbol,
            "oodle_dll_sha256": sha256_file(Path(oodle.path)),
        },
        "source": {
            "utoc": {
                "file": utoc.name,
                "path": str(utoc),
                "bytes": utoc.stat().st_size,
                "sha256": sha256_file(utoc),
            },
            "ucas": {
                "file": ucas.name,
                "path": str(ucas),
                "bytes": ucas.stat().st_size,
                "sha256": sha256_file(ucas),
            },
            "toc_version": container.header.get("toc_version", container.header.get("version")),
            "container_flags": container.header.get("container_flags"),
            "encrypted": container.header.get("encrypted_flag"),
            "compression_methods": [
                m.get("label") or m.get("name") for m in container.compression_methods
            ],
            "directory_file_entries": len(container.file_entries),
            "audio_roots": [
                "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Audio/ (/Game/Bacchus/Audio/)",
                "Engine/Content/VREditor/Sounds/ (/Engine/VREditor/Sounds/, editor-only)",
            ],
        },
        "extraction": {
            "out_dir": str(out_dir),
            "file_count": len(records),
            "total_bytes": sum(r["bytes"] for r in records),
            "elapsed_seconds": round(elapsed_seconds, 3),
            "stale_wav_files_in_out_dir": stale_files,
        },
        "summary": {
            "file_count": len(records),
            "total_duration_seconds": sum(r["duration"] for r in records),
            "total_bytes": sum(r["bytes"] for r in records),
            "total_frames": sum(r["frames"] for r in records),
            "by_category": category_stats(records),
            "game_scope": {
                "files": len(game),
                "duration_seconds": sum(r["duration"] for r in game),
                "bytes": sum(r["bytes"] for r in game),
                "by_category": category_stats(game),
            },
            "editor_scope": {
                "files": len(editor),
                "duration_seconds": sum(r["duration"] for r in editor),
                "bytes": sum(r["bytes"] for r in editor),
                "by_category": category_stats(editor),
            },
            "source_format": {
                "codec": "BINKA (Unreal Bink Audio 2 / ABEU v1)",
                "sample_rates": dict(sorted(Counter(r["sample_rate"] for r in records).items())),
                "channels": dict(sorted(Counter(r["channels"] for r in records).items())),
                "chunks": all_chunks,
                "packets": all_packets,
                "extended_packets": all_ext,
                "assets_with_duplicate_chunks": dup_assets,
                "assets_without_abeu_tail_chunk_table": tail_unverified,
                "assets_with_max_packet_mismatch": max_packet_mismatch,
            },
            "output_format": {
                "container": "RIFF/WAVE",
                "encoding": "PCM signed 16-bit little-endian",
                "bits_per_sample": 16,
                "header_bytes": WAV_HEADER_SIZE,
            },
            "metadata_only_asset_count": len(metadata_only),
            "failure_count": len(failures),
            "failures": failures,
        },
        "metadata_only_assets": metadata_only,
        "assets": records,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=(
            "Extract and decode all UE BINKA (ABEU) SoundWave assets from the original "
            "game's IoStore containers into WAV + a JSON manifest."
        )
    )
    p.add_argument("--utoc", default=str(DEFAULT_UTOC), help="IoStore .utoc path")
    p.add_argument("--ucas", default=str(DEFAULT_UCAS), help="IoStore .ucas path")
    p.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="Decoded WAV output directory")
    p.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="Manifest JSON output path")
    p.add_argument(
        "--oodle-dll",
        default=os.environ.get("DG_OODLE_DLL") or os.environ.get("DG_OOZ_DLL"),
        help="Oodle runtime DLL (OodleLZ_Decompress) or powzix/ooz build (ooz_decompress); "
        "default: DG_OODLE_DLL / DG_OOZ_DLL",
    )
    p.add_argument(
        "--binka-dll",
        default=os.environ.get("DG_BINKA_DLL") or str(DEFAULT_BINKA_DLL),
        help=f"BINKA decoder DLL built by tools/audio/build_binka.ps1 (default: {DEFAULT_BINKA_DLL})",
    )
    p.add_argument(
        "--verify-source-hashes",
        action="store_true",
        help="Verify IoStore BLAKE3 meta hashes of extracted chunks (slow pure-Python hashing)",
    )
    p.add_argument(
        "--clean",
        action="store_true",
        help="Remove existing *.wav files under --out-dir before extracting",
    )
    p.add_argument("--limit", type=int, default=0, help="Only process the first N assets (debug)")
    p.add_argument("--quiet", action="store_true", help="Suppress per-asset progress lines")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    utoc = Path(args.utoc)
    ucas = Path(args.ucas)
    out_dir = Path(args.out_dir)
    manifest_path = Path(args.manifest)
    if not utoc.is_file():
        print(f"error: utoc not found: {utoc}", file=sys.stderr)
        return 2
    if not ucas.is_file():
        print(f"error: ucas not found: {ucas}", file=sys.stderr)
        return 2
    if not args.oodle_dll:
        print(
            "error: no Oodle runtime DLL supplied. Pass --oodle-dll PATH or set DG_OODLE_DLL "
            "(full Oodle runtime exporting OodleLZ_Decompress) or DG_OOZ_DLL (powzix/ooz build "
            "exporting ooz_decompress). This tool does not redistribute Oodle binaries.",
            file=sys.stderr,
        )
        return 2

    try:
        oodle = OodleAdapter(args.oodle_dll)
        binka = BinkaDecoder(args.binka_dll)
    except AudioExtractionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    sys.path.insert(0, str(REPO_ROOT))
    try:
        from tools.ue5.decompress_probe import IoStoreContainer  # noqa: E402
    except Exception as exc:  # pragma: no cover
        print(f"error: could not import tools/ue5/decompress_probe.py: {exc}", file=sys.stderr)
        return 2

    t0 = time.time()
    try:
        container = IoStoreContainer(str(utoc), str(ucas), args.oodle_dll)
        container._oodle = oodle  # reuse our adapter (supports OodleLZ_Decompress or ooz_decompress)
    except Exception as exc:
        print(f"error: failed to parse IoStore container: {exc}", file=sys.stderr)
        return 2

    targets, metadata_only = discover_targets(container)
    if args.limit and args.limit > 0:
        targets = targets[: args.limit]

    out_dir.mkdir(parents=True, exist_ok=True)
    stale_files: List[str] = []
    if args.clean:
        for old in sorted(out_dir.rglob("*.wav")):
            old.unlink()
    else:
        expected = {str((out_dir / Path(t["rel_wav"])).resolve()).lower() for t in targets}
        for old in sorted(out_dir.rglob("*.wav")):
            if str(old.resolve()).lower() not in expected:
                stale_files.append(str(old.relative_to(out_dir)).replace("\\", "/"))

    if not args.quiet:
        print(
            f"audio targets: {len(targets)} "
            f"(game={sum(1 for t in targets if t['scope'] == 'game')}, "
            f"editor={sum(1 for t in targets if t['scope'] == 'engine_vreditor')}); "
            f"metadata-only assets: {len(metadata_only)}"
        )

    records: List[Dict[str, Any]] = []
    failures: List[Dict[str, Any]] = []
    for i, target in enumerate(targets, 1):
        try:
            rec = extract_and_decode(target, container, binka, out_dir, args.verify_source_hashes)
            records.append(rec)
            if not args.quiet:
                print(
                    f"[{i:3d}/{len(targets)}] {target['rel_wav']}: "
                    f"{rec['duration']:.3f}s {rec['sample_rate']}Hz {rec['channels']}ch "
                    f"{rec['bytes']}B sha256={rec['sha256'][:12]}"
                )
        except Exception as exc:
            failures.append({"source_asset": target["source_asset"], "path": target["rel_wav"], "error": str(exc)})
            print(f"[{i:3d}/{len(targets)}] FAILED {target['rel_wav']}: {exc}", file=sys.stderr)

    elapsed = time.time() - t0
    manifest = build_manifest(
        records,
        failures,
        metadata_only,
        container,
        utoc,
        ucas,
        out_dir,
        oodle,
        binka,
        stale_files,
        elapsed,
    )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    s = manifest["summary"]
    print(
        f"decoded {len(records)}/{len(targets)} assets in {elapsed:.1f}s: "
        f"{s['total_duration_seconds']:.3f}s audio, {s['total_bytes']} WAV bytes, "
        f"{s['failure_count']} failures; manifest -> {manifest_path} "
        f"({manifest_path.stat().st_size} bytes, sha256={sha256_file(manifest_path)})"
    )
    for cat, st in s["by_category"].items():
        print(
            f"  {cat}: {st['files']} files, {st['duration_seconds']:.3f}s, "
            f"{st['bytes']} B, channels={st['channels']}, rates={st['sample_rates']}"
        )
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
