#!/usr/bin/env python3
"""Extract in-game movies from the original UE5 build and build a verified manifest.

Task e04 (agent-51) - Video extraction pipeline and metadata manifest.

What it does
------------
1. Parses the legacy Unreal Engine 5 pak (``PUKEY_GODDESS_SHOT_TRICK-Windows.pak``,
   pak version 12) with a dependency-free reader (footer -> primary index ->
   full directory index -> encoded pak entries -> per-entry data header + SHA-1).
2. Extracts every video file (.mp4/.usm/.bk2/.webm/.mov/.m4v) to
   ``C:\\dgps4-cache\\analysis\\video`` preserving the pak-relative source path
   (e.g. ``PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Event/T_EVENT_010_090.mp4``).
3. Verifies each file twice:
   * an independent pure-Python MP4 box parser (moov/mdat order, tracks, avcC,
     stsd, stts, stsz, mdhd, tkhd) and
   * ffprobe (when available) for codec, width, height, fps, duration, audio tracks;
   plus an optional full ffmpeg decode pass (``-f null -``) that must produce no errors.
4. Cross-checks the IoStore container (``*.ucas``) for FileMediaSource ``.mp4``
   references (``./Bacchus/Movie/...mp4``) and reports referenced-missing and
   extracted-unreferenced videos.
5. Writes ``analysis/video/extracted_manifest.json`` (small derived metadata, safe
   to commit; no game bytes).

Usage
-----
    python tools/video/extract_videos.py
    python tools/video/extract_videos.py --verify-only
    python tools/video/extract_videos.py --no-decode-check --no-ffprobe

Tested with CPython 3.12 on Windows against the original 1,195,412,703-byte
``original-ue5-core.zip`` cache (see docs/PROJECT_CONTEXT.md).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from collections import Counter
from fractions import Fraction
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants / defaults
# ---------------------------------------------------------------------------

DEFAULT_CACHE = Path(os.environ.get("DGPS4_CACHE", r"C:\dgps4-cache"))
DEFAULT_PAK = (
    DEFAULT_CACHE
    / "original"
    / "PUKEY_GODDESS_SHOT_TRICK"
    / "Content"
    / "Paks"
    / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
)
DEFAULT_UCAS = DEFAULT_PAK.with_suffix(".ucas")
DEFAULT_UTOC = DEFAULT_PAK.with_suffix(".utoc")
DEFAULT_OUT_DIR = DEFAULT_CACHE / "analysis" / "video"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "analysis" / "video" / "extracted_manifest.json"

PAK_MAGIC = 0x5A6F12E1
PAK_FOOTER_SIZE = 204  # v12 footer: magic+ver+off+size+sha1(20)+5*32 compression names
VIDEO_EXTS = (".mp4", ".usm", ".bk2", ".webm", ".mov", ".m4v")

# Observed for all 85 movie entries in this pak: uncompressed, unencrypted
# "encoded pak entry" (12 bytes: u32 meta, u32 data_header_offset, u32 size).
MOVIE_ENTRY_META_UNCOMPRESSED = 0xE0000000
MOVIE_DATA_HEADER_SIZE = 53  # 8 zero + u64 size + u64 usize + u32 method + sha1[20] + 5 zero

# PS4 hardware H.264 decoder envelope used for the compatibility flags.
PS4_MAX_WIDTH = 1920
PS4_MAX_HEIGHT = 1080
PS4_MAX_H264_LEVEL = 42  # H.264 High@L4.2 (level_idc = 42)

H264_PROFILES = {
    66: "Baseline",
    77: "Main",
    88: "Extended",
    100: "High",
    110: "High 10",
    122: "High 4:2:2",
    244: "High 4:4:4",
}


class PakError(RuntimeError):
    pass


class Mp4Error(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha1_bytes(data: bytes) -> bytes:
    return hashlib.sha1(data).digest()


def run(cmd, timeout=300, cwd=None):
    return subprocess.run(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )


# ---------------------------------------------------------------------------
# UE5 pak v12 reader (stdlib only)
# ---------------------------------------------------------------------------


class PakEntry:
    __slots__ = ("meta", "data_offset", "size", "header_offset", "payload_offset")

    def __init__(self, meta: int, data_offset: int, size: int):
        self.meta = meta
        self.data_offset = data_offset
        self.size = size
        self.header_offset = data_offset
        self.payload_offset = data_offset + MOVIE_DATA_HEADER_SIZE


class PakV12Reader:
    """Minimal reader for pak version 12 as produced by this UE5.5+ build.

    Layout confirmed against the actual file (4,633 entries, 364 directories):

    * Footer (last 204 bytes): ``<IIqq`` magic/version/index_offset/index_size,
      20-byte SHA-1 and five 32-byte compression method names ("Oodle").
    * Primary index at ``index_offset``:
        FString mount_point ("../../../")
        u32  num_entries
        u64  path_hash_seed
        u32  has_path_hash_index (1)
        i64  path_hash_index_offset, i64 path_hash_index_size, u8[20] sha1
        u32  has_full_directory_index (1)
        i64  full_directory_index_offset, i64 full_directory_index_size, u8[20] sha1
        u32  encoded_entries_size
        u8[] encoded_entries           (12-byte entries: meta, data_offset, size)
        u32  padding (0)
    * Full directory index at ``full_directory_index_offset``:
        u32 dir_count
        repeated dir_count times:
          u32 path_len (incl. NUL), path bytes (NUL terminated)
          u32 file_count
          repeated file_count times:
            u32 name_len, name bytes, u32 encoded_entries_offset
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self._fh = open(self.path, "rb")
        self._fh.seek(0, os.SEEK_END)
        self.file_size = self._fh.tell()
        self._read_footer()
        self._read_primary_index()
        self._read_directory_index()

    def close(self):
        self._fh.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # -- footer ------------------------------------------------------------
    def _read_footer(self):
        if self.file_size < PAK_FOOTER_SIZE:
            raise PakError("file too small to contain a pak footer")
        self._fh.seek(self.file_size - PAK_FOOTER_SIZE)
        buf = self._fh.read(PAK_FOOTER_SIZE)
        self.magic, self.version, self.index_offset, self.index_size = struct.unpack_from(
            "<IIqq", buf, 0
        )
        if self.magic != PAK_MAGIC:
            raise PakError(
                "bad pak magic 0x%08X (expected 0x%08X)" % (self.magic, PAK_MAGIC)
            )
        if self.version != 12:
            raise PakError("unsupported pak version %d (expected 12)" % self.version)
        self.index_hash = buf[24:44].hex()
        self.compression_methods = [
            buf[44 + i * 32 : 44 + (i + 1) * 32].split(b"\0", 1)[0].decode("ascii")
            for i in range(5)
        ]

    # -- primary index -----------------------------------------------------
    def _read_primary_index(self):
        if self.index_offset + self.index_size > self.file_size:
            raise PakError("index extends past end of file")
        self._fh.seek(self.index_offset)
        blob = self._fh.read(self.index_size)
        pos = 0
        slen = struct.unpack_from("<i", blob, pos)[0]
        pos += 4
        if slen < 1 or pos + slen > len(blob):
            raise PakError("invalid mount point length")
        self.mount_point = blob[pos : pos + slen - 1].decode("utf-8")
        pos += slen
        self.num_entries = struct.unpack_from("<I", blob, pos)[0]
        pos += 4
        self.path_hash_seed = struct.unpack_from("<Q", blob, pos)[0]
        pos += 8
        self.has_path_hash_index = struct.unpack_from("<I", blob, pos)[0]
        pos += 4
        self.path_hash_offset, self.path_hash_size = struct.unpack_from("<qq", blob, pos)
        pos += 16
        self.path_hash_hash = blob[pos : pos + 20].hex()
        pos += 20
        self.has_full_directory_index = struct.unpack_from("<I", blob, pos)[0]
        pos += 4
        self.dir_index_offset, self.dir_index_size = struct.unpack_from("<qq", blob, pos)
        pos += 16
        self.dir_index_hash = blob[pos : pos + 20].hex()
        pos += 20
        self.encoded_entries_size = struct.unpack_from("<I", blob, pos)[0]
        pos += 4
        self.encoded_entries_offset_rel = pos
        if pos + self.encoded_entries_size + 4 != len(blob):
            raise PakError(
                "encoded entries do not align with primary index size "
                "(%d + %d + 4 != %d)"
                % (pos, self.encoded_entries_size, len(blob))
            )
        self._encoded_entries_abs = self.index_offset + pos
        tail = struct.unpack_from("<I", blob, pos + self.encoded_entries_size)[0]
        if tail != 0:
            raise PakError("unexpected non-zero primary index tail")

    # -- full directory index ---------------------------------------------
    def _read_directory_index(self):
        if self.dir_index_offset + self.dir_index_size > self.file_size:
            raise PakError("directory index extends past end of file")
        self._fh.seek(self.dir_index_offset)
        blob = self._fh.read(self.dir_index_size)
        pos = 0
        n_dirs = struct.unpack_from("<I", blob, pos)[0]
        pos += 4
        dirs = {}
        for _ in range(n_dirs):
            ln = struct.unpack_from("<I", blob, pos)[0]
            pos += 4
            if ln < 1 or pos + ln > len(blob):
                raise PakError("corrupt directory name length")
            raw_name = blob[pos : pos + ln]
            pos += ln
            name = raw_name[:-1].decode("utf-8")
            if raw_name[-1] != 0:
                raise PakError("directory name is not NUL terminated")
            count = struct.unpack_from("<I", blob, pos)[0]
            pos += 4
            files = []
            for _ in range(count):
                fl = struct.unpack_from("<I", blob, pos)[0]
                pos += 4
                if fl < 1 or pos + fl + 4 > len(blob):
                    raise PakError("corrupt file name length")
                fname = blob[pos : pos + fl].decode("utf-8")
                pos += fl
                loc = struct.unpack_from("<I", blob, pos)[0]
                pos += 4
                files.append((fname, loc))
            dirs[name] = files
        if pos != len(blob):
            raise PakError(
                "directory index parse consumed %d of %d bytes" % (pos, len(blob))
            )
        self.dirs = dirs

    # -- entries -----------------------------------------------------------
    def iter_files(self):
        for dname in sorted(self.dirs):
            for fname, loc in self.dirs[dname]:
                yield dname, fname, loc

    def video_files(self):
        out = []
        for dname, fname, loc in self.iter_files():
            if fname.lower().endswith(VIDEO_EXTS):
                out.append((dname, fname, loc))
        return out

    def read_encoded_entry(self, loc: int) -> PakEntry:
        if loc < 0 or loc + 12 > self.encoded_entries_size:
            raise PakError("encoded entry location %d out of range" % loc)
        self._fh.seek(self._encoded_entries_abs + loc)
        meta, data_offset, size = struct.unpack("<III", self._fh.read(12))
        return PakEntry(meta, data_offset, size)

    def read_payload(self, entry: PakEntry) -> bytes:
        """Read and validate an uncompressed entry's payload."""
        if entry.meta != MOVIE_ENTRY_META_UNCOMPRESSED:
            raise PakError(
                "entry at 0x%X uses meta 0x%08X (compressed/encrypted entries are "
                "not supported by this extractor)" % (entry.header_offset, entry.meta)
            )
        self._fh.seek(entry.header_offset)
        header = self._fh.read(MOVIE_DATA_HEADER_SIZE)
        if len(header) != MOVIE_DATA_HEADER_SIZE:
            raise PakError("short data header at 0x%X" % entry.header_offset)
        if header[0:8] != b"\0" * 8 or header[48:53] != b"\0" * 5:
            raise PakError("unexpected data header markers at 0x%X" % entry.header_offset)
        stored_size, stored_usize = struct.unpack_from("<QQ", header, 8)
        method = struct.unpack_from("<I", header, 24)[0]
        stored_sha1 = header[28:48]
        if stored_size != entry.size or stored_usize != entry.size:
            raise PakError(
                "size mismatch for entry at 0x%X (%d/%d vs %d)"
                % (entry.header_offset, stored_size, stored_usize, entry.size)
            )
        if method != 0:
            raise PakError("unsupported compression method %d" % method)
        payload = self._fh.read(entry.size)
        if len(payload) != entry.size:
            raise PakError("short payload at 0x%X" % entry.payload_offset)
        if sha1_bytes(payload) != stored_sha1:
            raise PakError("SHA-1 mismatch for payload at 0x%X" % entry.payload_offset)
        return payload


# ---------------------------------------------------------------------------
# Pure-Python MP4 box parser (independent verification)
# ---------------------------------------------------------------------------


def _iter_boxes(data: bytes, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        size, typ = struct.unpack_from(">I4s", data, pos)
        hdr = 8
        if size == 1:
            if pos + 16 > end:
                raise Mp4Error("truncated largesize box at 0x%X" % pos)
            size = struct.unpack_from(">Q", data, pos + 8)[0]
            hdr = 16
        elif size == 0:
            size = end - pos
        if size < hdr or pos + size > end:
            raise Mp4Error("invalid box size at 0x%X" % pos)
        yield pos, typ.decode("latin-1"), pos + hdr, pos + size
        pos += size


def _find_box(data, start, end, typ):
    for off, t, body, box_end in _iter_boxes(data, start, end):
        if t == typ:
            return off, body, box_end
    return None


def _fullbox_times(data, body):
    """Return (timescale, duration) for an mvhd/mdhd box body."""
    version = data[body]
    if version == 1:
        timescale = struct.unpack_from(">I", data, body + 20)[0]
        duration = struct.unpack_from(">Q", data, body + 24)[0]
    else:
        timescale = struct.unpack_from(">I", data, body + 12)[0]
        duration = struct.unpack_from(">I", data, body + 16)[0]
    return timescale, duration


def _parse_avcc(data, body, end):
    if body + 4 > end:
        return {}
    profile_idc = data[body + 1]
    level_idc = data[body + 3]
    return {
        "profile_idc": profile_idc,
        "profile": H264_PROFILES.get(profile_idc, "unknown(%d)" % profile_idc),
        "level_idc": level_idc,
        "level": round(level_idc / 10.0, 1),
    }


def _parse_trak(data, trak_off, trak_body, trak_end):
    info = {"handler": None}
    tkhd = _find_box(data, trak_body, trak_end, "tkhd")
    if tkhd:
        _, body, _ = tkhd
        version = data[body]
        if version == 1:
            track_id = struct.unpack_from(">I", data, body + 20)[0]
            width = struct.unpack_from(">I", data, body + 88)[0] / 65536.0
            height = struct.unpack_from(">I", data, body + 92)[0] / 65536.0
        else:
            track_id = struct.unpack_from(">I", data, body + 12)[0]
            width = struct.unpack_from(">I", data, body + 76)[0] / 65536.0
            height = struct.unpack_from(">I", data, body + 80)[0] / 65536.0
        info["track_id"] = track_id
        info["tkhd_width"] = int(round(width))
        info["tkhd_height"] = int(round(height))
    mdia = _find_box(data, trak_body, trak_end, "mdia")
    if not mdia:
        return info
    _, mdia_body, mdia_end = mdia
    hdlr = _find_box(data, mdia_body, mdia_end, "hdlr")
    if hdlr:
        info["handler"] = data[hdlr[1] + 8 : hdlr[1] + 12].decode("latin-1")
    mdhd = _find_box(data, mdia_body, mdia_end, "mdhd")
    if mdhd:
        info["timescale"], info["duration_ticks"] = _fullbox_times(data, mdhd[1])
        if info["timescale"]:
            info["duration_seconds"] = info["duration_ticks"] / info["timescale"]
    minf = _find_box(data, mdia_body, mdia_end, "minf")
    if not minf:
        return info
    stbl = _find_box(data, minf[1], minf[2], "stbl")
    if not stbl:
        return info
    stbl_body, stbl_end = stbl[1], stbl[2]

    stsd = _find_box(data, stbl_body, stbl_end, "stsd")
    if stsd:
        body = stsd[1] + 4  # version/flags
        entry_count = struct.unpack_from(">I", data, stsd[1] + 4)[0]
        info["stsd_entry_count"] = entry_count
        if body + 4 <= stsd[2]:
            pos = stsd[1] + 8
            esize, fourcc = struct.unpack_from(">I4s", data, pos)
            info["codec_fourcc"] = fourcc.decode("latin-1")
            payload = pos + 8
            if info["handler"] == "vide":
                info["codec_name"] = "h264" if fourcc in (b"avc1", b"avc3") else fourcc.decode("latin-1").strip("\0")
                info["width"] = struct.unpack_from(">H", data, payload + 24)[0]
                info["height"] = struct.unpack_from(">H", data, payload + 26)[0]
                # child boxes of the visual sample entry
                child = payload + 78
                while child + 8 <= pos + esize:
                    csize, ctyp = struct.unpack_from(">I4s", data, child)
                    if csize < 8:
                        break
                    if ctyp == b"avcC":
                        info.update(_parse_avcc(data, child + 8, child + csize))
                    child += csize
            elif info["handler"] == "soun":
                info["codec_name"] = "aac" if fourcc == b"mp4a" else fourcc.decode("latin-1").strip("\0")
                info["channels"] = struct.unpack_from(">H", data, payload + 16)[0]
                info["sample_rate"] = struct.unpack_from(">I", data, payload + 24)[0] >> 16

    stts = _find_box(data, stbl_body, stbl_end, "stts")
    if stts:
        _, body, bend = stts
        n = struct.unpack_from(">I", data, body + 4)[0]
        total_samples = 0
        total_delta = 0
        for i in range(n):
            cnt, delta = struct.unpack_from(">II", data, body + 8 + i * 8)
            total_samples += cnt
            total_delta += cnt * delta
        info["stts_samples"] = total_samples
        info["stts_total_delta"] = total_delta
        ts = info.get("timescale")
        if ts and total_delta:
            fps = Fraction(total_samples * ts, total_delta)
            info["avg_frame_rate"] = "%d/%d" % (fps.numerator, fps.denominator)
    stsz = _find_box(data, stbl_body, stbl_end, "stsz")
    if stsz:
        info["sample_count"] = struct.unpack_from(">I", data, stsz[1] + 8)[0]
    stss = _find_box(data, stbl_body, stbl_end, "stss")
    if stss:
        info["sync_sample_count"] = struct.unpack_from(">I", data, stss[1] + 4)[0]
    return info


def parse_mp4_boxes(data: bytes) -> dict:
    """Parse the MP4 structure needed for independent verification."""
    if len(data) < 16:
        raise Mp4Error("file too small")
    top = []
    for off, typ, body, end in _iter_boxes(data, 0, len(data)):
        top.append({"type": typ, "offset": off, "size": end - off})
    types = [b["type"] for b in top]
    if not top or types[0] != "ftyp":
        raise Mp4Error("first top-level box is not ftyp")
    ftyp = next(b for b in top if b["type"] == "ftyp")
    ftyp_body = ftyp["offset"] + 8
    major = data[ftyp_body : ftyp_body + 4].decode("latin-1")
    minor = struct.unpack_from(">I", data, ftyp_body + 4)[0]
    compat = []
    for i in range(ftyp_body + 8, ftyp["offset"] + ftyp["size"], 4):
        brand = data[i : i + 4].decode("latin-1")
        if brand.strip("\0"):
            compat.append(brand)
    out = {
        "size": len(data),
        "top_level_boxes": top,
        "faststart": ("moov" in types and "mdat" in types and types.index("moov") < types.index("mdat")),
        "brand": {"major": major, "minor_version": minor, "compatible": compat},
        "tracks": [],
    }
    moov = _find_box(data, 0, len(data), "moov")
    if not moov:
        raise Mp4Error("missing moov box")
    _, moov_body, moov_end = moov
    mvhd = _find_box(data, moov_body, moov_end, "mvhd")
    if mvhd:
        ts, dur = _fullbox_times(data, mvhd[1])
        out["movie_timescale"] = ts
        out["movie_duration_ticks"] = dur
        out["movie_duration_seconds"] = round(dur / ts, 6) if ts else None
    for off, typ, body, end in _iter_boxes(data, moov_body, moov_end):
        if typ == "trak":
            out["tracks"].append(_parse_trak(data, off, body, end))
    for tr in out["tracks"]:
        if tr.get("duration_seconds") is not None:
            tr["duration_seconds"] = round(tr["duration_seconds"], 6)
    return out


# ---------------------------------------------------------------------------
# ffprobe / ffmpeg helpers
# ---------------------------------------------------------------------------


def compact_ffprobe(probe_json: dict) -> dict:
    fmt = probe_json.get("format", {})
    out = {
        "format_name": fmt.get("format_name"),
        "major_brand": fmt.get("tags", {}).get("major_brand"),
        "duration": round(float(fmt.get("duration", 0.0)), 6),
        "size": int(fmt.get("size", 0)),
        "bit_rate": int(fmt.get("bit_rate", 0) or 0),
        "video": [],
        "audio": [],
    }
    for st in probe_json.get("streams", []):
        ctype = st.get("codec_type")
        if ctype == "video":
            out["video"].append(
                {
                    "codec": st.get("codec_name"),
                    "profile": st.get("profile"),
                    "level": st.get("level"),
                    "codec_tag": st.get("codec_tag_string"),
                    "width": st.get("width"),
                    "height": st.get("height"),
                    "pix_fmt": st.get("pix_fmt"),
                    "field_order": st.get("field_order"),
                    "avg_frame_rate": st.get("avg_frame_rate"),
                    "r_frame_rate": st.get("r_frame_rate"),
                    "duration": round(float(st.get("duration", 0.0)), 6),
                    "nb_frames": int(st.get("nb_frames", 0) or 0),
                    "bit_rate": int(st.get("bit_rate", 0) or 0),
                    "color_space": st.get("color_space"),
                    "color_transfer": st.get("color_transfer"),
                    "color_primaries": st.get("color_primaries"),
                }
            )
        elif ctype == "audio":
            out["audio"].append(
                {
                    "codec": st.get("codec_name"),
                    "profile": st.get("profile"),
                    "codec_tag": st.get("codec_tag_string"),
                    "sample_rate": int(st.get("sample_rate", 0) or 0),
                    "channels": st.get("channels"),
                    "channel_layout": st.get("channel_layout"),
                    "duration": round(float(st.get("duration", 0.0)), 6),
                    "bit_rate": int(st.get("bit_rate", 0) or 0),
                }
            )
    return out


def run_ffprobe(ffprobe: str, path: Path) -> dict:
    proc = run(
        [
            ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "ffprobe failed (%d): %s" % (proc.returncode, proc.stderr.decode("utf-8", "replace"))
        )
    return json.loads(proc.stdout.decode("utf-8"))


def run_decode_check(ffmpeg: str, path: Path) -> dict:
    """Decode every frame and packet to the null muxer; errors must be empty."""
    proc = run(
        [ffmpeg, "-v", "error", "-nostdin", "-i", str(path), "-f", "null", "-"],
        timeout=300,
    )
    stderr = proc.stderr.decode("utf-8", "replace").strip()
    return {
        "ok": proc.returncode == 0 and stderr == "",
        "returncode": proc.returncode,
        "errors": stderr.splitlines()[:10],
    }


# ---------------------------------------------------------------------------
# IoStore (.ucas) reference scan
# ---------------------------------------------------------------------------


def _expand_token(data: bytes, hit: int, allowed: bytes, max_len: int = 320):
    a = hit
    while a > 0 and data[a - 1] in allowed and hit - a < max_len:
        a -= 1
    b = hit
    while b < len(data) and data[b] in allowed and b - hit < max_len:
        b += 1
    return a, b


def scan_ucas_video_references(ucas_path: Path) -> dict:
    """Find FileMediaSource ``./Bacchus/Movie/...mp4`` references in the .ucas."""
    data = ucas_path.read_bytes()
    allowed = set(b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./-")
    counts = Counter()
    offsets = {}
    start = 0
    while True:
        hit = data.find(b".mp4", start)
        if hit < 0:
            break
        start = hit + 4
        a, b = _expand_token(data, hit, allowed)
        token = data[a:b].decode("ascii", "replace")
        if token.startswith("./") and token.lower().endswith(".mp4"):
            ref = token[2:]  # strip leading "./"
            counts[ref] += 1
            offsets.setdefault(ref, a)
    # Map ucas ref "Bacchus/Movie/X.mp4" -> pak path
    # "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/X.mp4"
    refs = {}
    for ref, count in sorted(counts.items()):
        pak_path = "PUKEY_GODDESS_SHOT_TRICK/Content/" + ref
        asset_stem = os.path.basename(ref)[:-4]
        refs[pak_path] = {
            "media_source_ref": "./" + ref,
            "package_guess": "/Game/" + ref[:-4],
            "asset_name": asset_stem,
            "ucas_reference_count": count,
            "ucas_offset": offsets[ref],
        }
    # container-wide extension scan for any other video container format
    other_ext_counts = {}
    for ext in (b".usm", b".bk2", b".webm", b".mov", b".m4v", b".avi", b".mpg"):
        other_ext_counts[ext.decode()] = data.count(ext)
    return {
        "ucas_file": ucas_path.name,
        "ucas_size": len(data),
        "file_media_source_refs": refs,
        "other_video_extension_counts": other_ext_counts,
    }


# ---------------------------------------------------------------------------
# Manifest building
# ---------------------------------------------------------------------------


def classify_ps4(video: dict, audio: list, faststart: bool) -> dict:
    """Recommend the PS4 handling for one movie (evidence-based, conservative)."""
    reasons = []
    needs_transcode = video["width"] > PS4_MAX_WIDTH or video["height"] > PS4_MAX_HEIGHT
    level = video.get("level") or 0
    if level and level > PS4_MAX_H264_LEVEL:
        needs_transcode = True
    if video.get("codec") != "h264" or video.get("pix_fmt") != "yuv420p":
        needs_transcode = True
    if needs_transcode:
        if video["width"] > PS4_MAX_WIDTH or video["height"] > PS4_MAX_HEIGHT:
            reasons.append(
                "%dx%d exceeds PS4 hardware H.264 decoder limit %dx%d"
                % (video["width"], video["height"], PS4_MAX_WIDTH, PS4_MAX_HEIGHT)
            )
        if level and level > PS4_MAX_H264_LEVEL:
            reasons.append("H.264 level %d (%s) exceeds level 4.2" % (level, video.get("profile")))
        action = "transcode_1080p_h264_l42"
        audio_action = "copy" if audio and all(a.get("codec") == "aac" for a in audio) else "transcode_aac"
    elif not faststart:
        reasons.append("moov atom after mdat (not progressive / not faststart)")
        action = "remux_faststart"
        audio_action = "copy" if audio else "none"
    else:
        action = "copy"
        audio_action = "copy" if audio else "none"
    return {
        "action": action,
        "audio_action": audio_action,
        "within_ps4_1080p_l42": not needs_transcode,
        "faststart": bool(faststart),
        "reasons": reasons,
    }


def build_summary(videos: list) -> dict:
    profiles = Counter()
    resolutions = Counter()
    fps_c = Counter()
    codecs = Counter()
    audio_sig = Counter()
    total_dur = 0.0
    total_size = 0
    unprobed = 0
    for v in videos:
        p = v["probe"]
        total_size += int(v.get("bytes") or (p["size"] if p else 0))
        if not p:
            # --no-ffprobe (documented usage: pure-python MP4 parser only)
            # leaves probe=None and ps4.action=needs_probe; the summary must
            # count those files instead of crashing on p["video"][0].
            unprobed += 1
            continue
        vid = p["video"][0]
        codecs[vid["codec"]] += 1
        profiles["%s@L%s" % (vid["profile"], str(vid["level"])[:1] + "." + str(vid["level"])[1:])] += 1
        resolutions["%dx%d" % (vid["width"], vid["height"])] += 1
        fps_c[vid["avg_frame_rate"]] += 1
        auds = p["audio"]
        if auds:
            audio_sig[
                " + ".join(
                    "%s %s %dHz %sch" % (a["codec"], a.get("profile"), a["sample_rate"], a["channels"])
                    for a in auds
                )
            ] += 1
        else:
            audio_sig["none"] += 1
        total_dur += float(p["duration"])
    actions = Counter(v["ps4"]["action"] for v in videos)
    return {
        "file_count": len(videos),
        "total_bytes": total_size,
        "total_duration_seconds": round(total_dur, 6),
        "video_codecs": dict(sorted(codecs.items())),
        "h264_profile_level": dict(sorted(profiles.items())),
        "resolutions": dict(sorted(resolutions.items())),
        "frame_rates": dict(sorted(fps_c.items())),
        "audio_tracks": dict(sorted(audio_sig.items())),
        "faststart": "moov before mdat",
        "ps4_actions": dict(sorted(actions.items())),
        "unprobed_files": unprobed,
    }


def ffprobe_path_from_args(args) -> str:
    if args.ffprobe:
        return args.ffprobe
    env = os.environ.get("FFPROBE")
    if env:
        return env
    found = shutil.which("ffprobe")
    if found:
        return found
    cand = DEFAULT_CACHE / "tools" / "ffmpeg" / "ffprobe.exe"
    if cand.exists():
        return str(cand)
    return ""


def ffmpeg_path_from_args(args) -> str:
    if args.ffmpeg:
        return args.ffmpeg
    env = os.environ.get("FFMPEG")
    if env:
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    cand = DEFAULT_CACHE / "tools" / "ffmpeg" / "ffmpeg.exe"
    if cand.exists():
        return str(cand)
    return ""


def cross_check_mp4_vs_ffprobe(mp4: dict, probe: dict) -> dict:
    """Compare the pure-Python MP4 parse against ffprobe output."""
    issues = []
    vtrack = next((t for t in mp4["tracks"] if t.get("handler") == "vide"), None)
    atracks = [t for t in mp4["tracks"] if t.get("handler") == "soun"]
    if vtrack is None:
        issues.append("no video track in MP4 box parse")
    else:
        fv = probe["video"][0]
        if vtrack.get("codec_name") != fv["codec"]:
            issues.append("video codec %r vs %r" % (vtrack.get("codec_name"), fv["codec"]))
        if (vtrack.get("width"), vtrack.get("height")) != (fv["width"], fv["height"]):
            issues.append(
                "video size %sx%s vs %sx%s"
                % (vtrack.get("width"), vtrack.get("height"), fv["width"], fv["height"])
            )
        if vtrack.get("avg_frame_rate") != fv["avg_frame_rate"]:
            issues.append("fps %r vs %r" % (vtrack.get("avg_frame_rate"), fv["avg_frame_rate"]))
        if fv.get("level") is not None and vtrack.get("level_idc") != fv.get("level"):
            issues.append("level %r vs %r" % (vtrack.get("level_idc"), fv.get("level")))
        # ffprobe's format duration follows the video track (after edit lists),
        # while mvhd stores the longest track (here: audio, slightly longer).
        max_track_dur = max(
            (float(t.get("duration_seconds") or 0.0) for t in mp4["tracks"]), default=0.0
        )
        if abs(float(mp4.get("movie_duration_seconds") or 0.0) - max_track_dur) > 0.002:
            issues.append(
                "mvhd duration %.6f != max track duration %.6f"
                % (float(mp4.get("movie_duration_seconds") or 0.0), max_track_dur)
            )
        if abs(float(vtrack.get("duration_seconds") or 0.0) - float(fv.get("duration") or 0.0)) > 0.002:
            issues.append(
                "video track duration %.6f vs ffprobe %.6f"
                % (float(vtrack.get("duration_seconds") or 0.0), float(fv.get("duration") or 0.0))
            )
        if abs(float(mp4.get("movie_duration_seconds") or 0.0) - float(probe["duration"])) > 0.05:
            issues.append(
                "movie duration %.6f vs format duration %.6f"
                % (float(mp4.get("movie_duration_seconds") or 0.0), float(probe["duration"]))
            )
    if len(atracks) != len(probe["audio"]):
        issues.append("audio track count %d vs %d" % (len(atracks), len(probe["audio"])))
    else:
        for at, fa in zip(atracks, probe["audio"]):
            if at.get("codec_name") != fa["codec"]:
                issues.append("audio codec %r vs %r" % (at.get("codec_name"), fa["codec"]))
            if at.get("channels") != fa["channels"]:
                issues.append("audio channels %r vs %r" % (at.get("channels"), fa["channels"]))
            if at.get("sample_rate") != fa["sample_rate"]:
                issues.append("audio rate %r vs %r" % (at.get("sample_rate"), fa["sample_rate"]))
            # mdhd includes encoder padding that edit lists trim; allow 100 ms.
            if abs(float(at.get("duration_seconds") or 0.0) - float(fa.get("duration") or 0.0)) > 0.1:
                issues.append(
                    "audio track duration %.6f vs ffprobe %.6f"
                    % (float(at.get("duration_seconds") or 0.0), float(fa.get("duration") or 0.0))
                )
    return {"ok": not issues, "issues": issues}


def build_manifest(args) -> dict:
    pak_path = Path(args.pak)
    ucas_path = Path(args.ucas) if args.ucas else None
    out_dir = Path(args.out_dir)
    ffprobe = ffprobe_path_from_args(args)
    ffmpeg = ffmpeg_path_from_args(args)
    use_ffprobe = bool(ffprobe) and not args.no_ffprobe

    with PakV12Reader(pak_path) as pak:
        video_entries = pak.video_files()
        if not video_entries:
            raise PakError("no video entries found in pak")
        refs = {}
        if ucas_path and ucas_path.exists():
            ref_scan = scan_ucas_video_references(ucas_path)
            refs = ref_scan["file_media_source_refs"]
        else:
            ref_scan = None

        videos = []
        seen_dest = set()
        for dname, fname, loc in video_entries:
            rel_path = dname + fname
            if ".." in rel_path or rel_path.startswith("/"):
                raise PakError("unsafe pak path %r" % rel_path)
            entry = pak.read_encoded_entry(loc)
            payload = pak.read_payload(entry)
            dest = out_dir / rel_path
            seen_dest.add(str(dest))
            if not args.no_extract:
                dest.parent.mkdir(parents=True, exist_ok=True)
                tmp_fd, tmp_name = tempfile.mkstemp(dir=str(dest.parent), prefix=".tmp-", suffix=".part")
                try:
                    with os.fdopen(tmp_fd, "wb") as fh:
                        fh.write(payload)
                    os.replace(tmp_name, dest)
                except BaseException:
                    try:
                        os.unlink(tmp_name)
                    except OSError:
                        pass
                    raise
            if not dest.exists():
                raise PakError("extracted file missing after write: %s" % dest)
            file_size = dest.stat().st_size
            if file_size != entry.size:
                raise PakError("size mismatch on disk for %s" % rel_path)
            sha256 = sha256_file(dest)
            mp4 = parse_mp4_boxes(dest.read_bytes())
            probe = None
            xcheck = None
            decode = None
            if use_ffprobe:
                probe = compact_ffprobe(run_ffprobe(ffprobe, dest))
                xcheck = cross_check_mp4_vs_ffprobe(mp4, probe)
                if not xcheck["ok"]:
                    raise PakError(
                        "MP4 parser vs ffprobe mismatch for %s: %s"
                        % (rel_path, "; ".join(xcheck["issues"]))
                    )
            if not args.no_decode_check and ffmpeg:
                decode = run_decode_check(ffmpeg, dest)
                if not decode["ok"]:
                    raise PakError(
                        "ffmpeg decode errors for %s: %s" % (rel_path, decode["errors"])
                    )
            category = "Unknown"
            marker = "Content/Bacchus/Movie/"
            if marker in rel_path:
                rest = rel_path.split(marker, 1)[1]
                category = rest.split("/", 1)[0]
            meta = refs.get(rel_path)
            record = {
                "index": None,
                "filename": fname,
                "category": category,
                "pak_path": rel_path,
                "mount_path": pak.mount_point + rel_path,
                "ue_package_guess": "/Game/" + rel_path.split("Content/", 1)[1][:-4],
                "extracted_path": str(dest),
                "bytes": file_size,
                "sha256": sha256,
                "pak_entry": {
                    "encoded_meta": "0x%08X" % entry.meta,
                    "directory_entry_location": loc,
                    "data_header_offset": entry.header_offset,
                    "payload_offset": entry.payload_offset,
                    "payload_size": entry.size,
                    "compression": "none",
                    "stored_sha1": hashlib.sha1(payload).hexdigest(),
                    "sha1_verified": True,
                    "data_header_layout": "8x'\\0' + u64 size + u64 uncompressed_size + u32 method(0) + sha1[20] + 5x'\\0' (53 bytes)",
                },
                "mp4": {
                    "faststart": mp4["faststart"],
                    "top_level_boxes": [b["type"] for b in mp4["top_level_boxes"]],
                    "brand": mp4["brand"],
                    "movie_duration_seconds": mp4.get("movie_duration_seconds"),
                    "tracks": mp4["tracks"],
                },
                "probe": probe,
                "cross_check": xcheck,
                "decode_check": decode,
                "ucas_reference": meta,
            }
            if probe:
                vid = probe["video"][0]
                record["ps4"] = classify_ps4(vid, probe["audio"], mp4["faststart"])
            else:
                record["ps4"] = {
                    "action": "needs_probe",
                    "within_ps4_1080p_l42": None,
                    "faststart": mp4["faststart"],
                    "reasons": ["ffprobe unavailable"],
                }
            videos.append(record)

    videos.sort(key=lambda v: v["pak_path"])
    for i, v in enumerate(videos):
        v["index"] = i

    # Files already present in the output dir that are not part of this pak.
    stale = []
    if out_dir.exists():
        for p in sorted(out_dir.rglob("*")):
            if p.is_file() and str(p) not in seen_dest:
                stale.append(str(p))

    referenced = set(refs)
    extracted = set(v["pak_path"] for v in videos)
    ref_missing = sorted(referenced - extracted)
    ref_unreferenced = sorted(extracted - referenced)

    action_counts = Counter(v["ps4"]["action"] for v in videos)
    copy_n = action_counts.get("copy", 0)
    remux_names = [v["filename"] for v in videos if v["ps4"]["action"] == "remux_faststart"]
    transcode_n = action_counts.get("transcode_1080p_h264_l42", 0)
    within = copy_n + len(remux_names)
    over_res = sorted(
        {
            "%dx%d" % (v["probe"]["video"][0]["width"], v["probe"]["video"][0]["height"])
            for v in videos
            if v["ps4"]["action"] == "transcode_1080p_h264_l42"
        }
    )
    over_levels = sorted(
        {
            "%s@L%s"
            % (
                v["probe"]["video"][0]["profile"],
                str(v["probe"]["video"][0]["level"])[0] + "." + str(v["probe"]["video"][0]["level"])[1:],
            )
            for v in videos
            if v["ps4"]["action"] == "transcode_1080p_h264_l42"
        }
    )
    ps4_note = (
        "%d of %d files fit the PS4 hardware H.264 envelope (<=%dx%d, <=L4.2, yuv420p): "
        "%d can be stream-copied as-is (moov before mdat)%s. "
        "%d file(s) exceed the envelope (%s, %s) and must be transcoded to "
        "1920x1080 H.264 <=L4.2; audio is AAC-LC and can be copied."
        % (
            within,
            len(videos),
            PS4_MAX_WIDTH,
            PS4_MAX_HEIGHT,
            copy_n,
            ("; %d file(s) need a faststart remux: %s" % (len(remux_names), ", ".join(remux_names)))
            if remux_names
            else "",
            transcode_n,
            ", ".join(over_res) or "none",
            ", ".join(over_levels) or "none",
        )
    )

    manifest = {
        "schema": "dgps4.video-extraction.v1",
        "task": "e04",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generator": "tools/video/extract_videos.py",
        "tool_versions": {
            "python": sys.version.split()[0],
            "ffprobe": (run([ffprobe, "-version"]).stdout.decode("utf-8", "replace").splitlines()[0] if use_ffprobe else None),
            "ffmpeg": (run([ffmpeg, "-version"]).stdout.decode("utf-8", "replace").splitlines()[0] if (ffmpeg and not args.no_decode_check) else None),
        },
        "source": {
            "pak": {
                "file": pak_path.name,
                "path": str(pak_path),
                "bytes": pak.file_size,
                "sha256": sha256_file(pak_path),
                "pak_version": pak.version,
                "mount_point": pak.mount_point,
                "footer_offset": pak.file_size - PAK_FOOTER_SIZE,
                "index_offset": pak.index_offset,
                "index_size": pak.index_size,
                "encoded_entries_offset": pak.index_offset + pak.encoded_entries_offset_rel,
                "encoded_entries_size": pak.encoded_entries_size,
                "directory_index_offset": pak.dir_index_offset,
                "directory_index_size": pak.dir_index_size,
                "path_hash_index_offset": pak.path_hash_offset,
                "path_hash_index_size": pak.path_hash_size,
                "path_hash_seed": pak.path_hash_seed,
                "compression_methods": [m for m in pak.compression_methods if m],
                "total_entries": pak.num_entries,
                "total_directories": len(pak.dirs),
                "video_entries": len(video_entries),
            },
            "ucas": (
                {
                    "file": ucas_path.name,
                    "path": str(ucas_path),
                    "bytes": ucas_path.stat().st_size,
                    "sha256": sha256_file(ucas_path),
                }
                if ucas_path and ucas_path.exists()
                else None
            ),
        },
        "extraction": {
            "out_dir": str(out_dir),
            "file_count": len(videos),
            "total_bytes": sum(v["bytes"] for v in videos),
            "stale_files_in_out_dir": stale,
        },
        "references": {
            "file_media_source_refs_in_ucas": len(refs),
            "refs_matched_to_extracted": len(referenced & extracted),
            "missing_referenced_videos": ref_missing,
            "extracted_without_ucas_reference": ref_unreferenced,
            "other_video_extension_counts_in_ucas": (
                ref_scan["other_video_extension_counts"] if ref_scan else None
            ),
            "all_ucas_refs_are_mp4": all(k.lower().endswith(".mp4") for k in referenced),
        },
        "summary": build_summary(videos),
        "ps4_compatibility": {
            "baseline": {
                "max_resolution": [PS4_MAX_WIDTH, PS4_MAX_HEIGHT],
                "max_h264_level": 4.2,
                "expected_video": "H.264/AVC (avc1) High or Main profile <= L4.2, yuv420p, progressive",
                "expected_audio": "AAC-LC stereo 48 kHz (or video-only)",
                "container": "MP4 (mp42) with moov before mdat (faststart) for AVPlayer streaming",
            },
            "counts": dict(sorted(action_counts.items())),
            "note": ps4_note,
        },
        "videos": videos,
    }
    return manifest


# ---------------------------------------------------------------------------
# Verify-only mode (uses committed manifest + extracted cache, no pak needed)
# ---------------------------------------------------------------------------


def verify_manifest(manifest_path: Path, out_dir: Path, ffprobe: str, ffmpeg: str, decode: bool) -> int:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors = []
    ok_files = 0
    for v in manifest["videos"]:
        rel = v["pak_path"]
        path = out_dir / rel
        if not path.exists():
            errors.append("%s: missing extracted file %s" % (rel, path))
            continue
        if path.stat().st_size != v["bytes"]:
            errors.append("%s: size %d != manifest %d" % (rel, path.stat().st_size, v["bytes"]))
            continue
        if sha256_file(path) != v["sha256"]:
            errors.append("%s: sha256 mismatch" % rel)
            continue
        mp4 = parse_mp4_boxes(path.read_bytes())
        if mp4["faststart"] != v["mp4"]["faststart"]:
            errors.append("%s: faststart mismatch" % rel)
        if ffprobe:
            probe = compact_ffprobe(run_ffprobe(ffprobe, path))
            if probe != v["probe"]:
                errors.append("%s: ffprobe metadata drifted" % rel)
            x = cross_check_mp4_vs_ffprobe(mp4, probe)
            if not x["ok"]:
                errors.append("%s: mp4/ffprobe cross-check failed: %s" % (rel, x["issues"]))
        if decode and ffmpeg:
            d = run_decode_check(ffmpeg, path)
            if not d["ok"]:
                errors.append("%s: decode errors: %s" % (rel, d["errors"]))
        ok_files += 1
    print(
        "verify: %d/%d files OK, %d errors (ffprobe=%s, decode=%s)"
        % (ok_files, len(manifest["videos"]), len(errors), bool(ffprobe), bool(decode and ffmpeg))
    )
    for e in errors[:40]:
        print("  ERROR:", e)
    return 1 if errors else 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pak", default=str(DEFAULT_PAK), help="legacy pak path")
    ap.add_argument("--ucas", default=str(DEFAULT_UCAS), help="IoStore .ucas path for reference scan")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="extraction output directory")
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="manifest JSON output path")
    ap.add_argument("--ffprobe", default=None, help="ffprobe executable path")
    ap.add_argument("--ffmpeg", default=None, help="ffmpeg executable path")
    ap.add_argument("--no-extract", action="store_true", help="do not write files (probe/verify only)")
    ap.add_argument("--no-ffprobe", action="store_true", help="skip ffprobe (use pure-python MP4 parser only)")
    ap.add_argument("--no-decode-check", action="store_true", help="skip full ffmpeg decode pass")
    ap.add_argument("--verify-only", action="store_true", help="verify committed manifest against extracted cache")
    args = ap.parse_args(argv)

    manifest_path = Path(args.manifest)
    out_dir = Path(args.out_dir)
    ffprobe = ffprobe_path_from_args(args)
    ffmpeg = ffmpeg_path_from_args(args)

    if args.verify_only:
        if not manifest_path.exists():
            print("manifest not found: %s" % manifest_path, file=sys.stderr)
            return 2
        return verify_manifest(
            manifest_path,
            out_dir,
            ffprobe if not args.no_ffprobe else "",
            ffmpeg,
            not args.no_decode_check,
        )

    manifest = build_manifest(args)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(manifest, indent=2, ensure_ascii=True, sort_keys=False) + "\n"
    manifest_path.write_text(text, encoding="utf-8", newline="\n")
    s = manifest["summary"]
    print("extracted=%d bytes=%d duration=%.3fs" % (s["file_count"], s["total_bytes"], s["total_duration_seconds"]))
    print("resolutions=%s" % s["resolutions"])
    print("profile_level=%s" % s["h264_profile_level"])
    print("fps=%s audio=%s" % (s["frame_rates"], s["audio_tracks"]))
    print("ps4_actions=%s" % s["ps4_actions"])
    print("missing_referenced=%d extracted_unreferenced=%d" % (
        len(manifest["references"]["missing_referenced_videos"]),
        len(manifest["references"]["extracted_without_ucas_reference"]),
    ))
    print("manifest=%s (%d bytes)" % (manifest_path, len(text.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
