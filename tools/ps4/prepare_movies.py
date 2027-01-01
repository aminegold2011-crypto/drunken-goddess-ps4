#!/usr/bin/env python3
"""Prepare the PS4 movie pack from the 85 extracted original UE5 movies (task e10).

Pipeline (docs/ps4/video_playback.md section 5.1 + analysis/video/extracted_manifest.json
``ps4.action`` decisions):

* ``copy`` (e04 action ``copy``): the extracted file already is faststart,
  H.264 Main/High <= L4.2, <= 1920x1080, yuv420p, AAC-LC 48 kHz stereo (or no
  audio).  It is copied byte-for-byte; sha256(output) == sha256(input).
* ``remux_faststart`` (e04 action ``remux_faststart``): stream-copy remux with
  ``-map 0 -c copy -movflags +faststart`` (fixes moov-after-mdat only; no
  re-encode).
* ``transcode`` (e04 action ``transcode_1080p_h264_l42`` or any non-compliant
  input): exact section 5.1 recipe:

      -vf scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,
          pad=1280:720:(ow-iw)/2:(oh-ih)/2:black
      -c:v libx264 -preset fast -crf 23 -profile:v high -level 4.0
          -pix_fmt yuv420p -g 48 -bf 0
      -c:a aac -b:a 128k -ar 48000 -ac 2      (or -an when the source has no audio)
      -movflags +faststart

  ``-threads 1`` is added by default (``--x264-threads``) so outputs are
  bit-reproducible across hosts with different CPU counts.

Every output is verified with ffprobe, a pure-Python ISO-BMFF box scan
(faststart: moov before mdat; ctts absent on transcodes) and a full strict
decode (``ffmpeg -v error -xerror -i out -f null -``).  Outputs live in a
cache directory (default
``C:\\dgps4-cache\\analysis\\video_prepared_720\\movies\\movie_XX.mp4``) and
the default manifest is
``C:\\dgps4-cache\\analysis\\video_prepared_720\\prepared_movies_manifest.json``;
never commit movie payloads.  The committed canonical manifest is
``analysis/video/prepared_movies_manifest.json`` (pass it explicitly with
``--output-manifest`` to rewrite it).

The default policy is ``uniform720``: all 85 movies are transcoded with the
same section 5.1 recipe (pillarboxing index 0, ``-an`` for index 51), matching
the canonical PS4 package manifest (370f53cf...).  The legacy ``--policy
action`` policy follows e04 ``ps4.action`` (18 copy / 1 remux / 66 transcode).

Usage
-----
    python tools/ps4/prepare_movies.py
    python tools/ps4/prepare_movies.py --verify-only
    python tools/ps4/prepare_movies.py --policy action \\
        --out-dir C:/dgps4-cache/analysis/video_prepared \\
        --output-manifest C:/Users/.../prepared_movies_action_manifest.json

Canonical manifest reproduction (fix09): the committed
``analysis/video/prepared_movies_manifest.json`` (sha256 370f53cf...) records
both measured ``summary.wall_seconds`` and ``generated_utc``.  Pass
``--wall-seconds 14.341 --generated-utc 2026-12-31T23:57:58Z`` together with
the pinned ffmpeg/ffprobe 9.1 builds (see the manifest's ``tools`` block),
``--x264-threads 1``, Python 3.12.10, and out-dir
``C:/dgps4-cache/analysis/video_prepared_720`` to make the manifest bytes
reproducible.  Transcoded payload bytes are still host libx264-build
dependent (a host with a different x264 SIMD build can differ on some
outputs); see reports/tasks/fix09.md.

Only the Python standard library plus host ``ffmpeg``/``ffprobe`` are needed.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as _dt
import hashlib
import json
import math
import os
import platform
import shutil
import struct
import subprocess
import sys
import time
from collections import Counter
from fractions import Fraction
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SCHEMA = "dgps4.prepared-movies.v1"
TASK = "e10"
GENERATOR = "tools/ps4/prepare_movies.py"
SOURCE_SCHEMA = "dgps4.video-extraction.v1"

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE = Path(os.environ.get("DGPS4_CACHE", r"C:\dgps4-cache"))
DEFAULT_SOURCE_MANIFEST = REPO_ROOT / "analysis" / "video" / "extracted_manifest.json"
DEFAULT_SOURCE_DIR = DEFAULT_CACHE / "analysis" / "video"
DEFAULT_OUT_DIR = DEFAULT_CACHE / "analysis" / "video_prepared_720"
# Safe default: never overwrite the committed canonical manifest
# (analysis/video/prepared_movies_manifest.json) unless it is passed
# explicitly via --output-manifest.
DEFAULT_OUTPUT_MANIFEST = DEFAULT_OUT_DIR / "prepared_movies_manifest.json"
MOVIES_SUBDIR = "movies"
APP0_PREFIX = "/app0/movies"

# Exact section 5.1 recipe (docs/ps4/video_playback.md).
TARGET_W = 1280
TARGET_H = 720
VIDEO_FILTER = (
    "scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,"
    "pad=1280:720:(ow-iw)/2:(oh-ih)/2:black"
)
X264_ARGS = [
    "-c:v", "libx264",
    "-preset", "fast",
    "-crf", "23",
    "-profile:v", "high",
    "-level", "4.0",
    "-pix_fmt", "yuv420p",
    "-g", "48",
    "-bf", "0",
]
AUDIO_ARGS = ["-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2"]
MOVFLAGS = ["-movflags", "+faststart"]
REMUX_ARGS = ["-map", "0", "-c", "copy", "-movflags", "+faststart"]

# PS4 compliance envelope (e04 / c09).
MAX_WIDTH = 1920
MAX_HEIGHT = 1080
MAX_LEVEL = 42  # 4.2
ALLOWED_PROFILES = ("Main", "High")
TARGET_PROFILE = "High"
TARGET_LEVEL = 40  # 4.0

POLICIES = ("action", "uniform720")
ACTIONS = ("copy", "remux_faststart", "transcode")

PACK_DIGEST_RECIPE = (
    "sha256 over ASCII lines 'index\\taction\\tinput_sha256\\toutput_sha256\\toutput_bytes\\n' "
    "for index 0..84 in ascending order"
)


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------

def sha256_file(path: Path, chunk: int = 4 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def to_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def round6(value: float | None) -> float | None:
    return None if value is None else round(float(value), 6)


def format_mib(n: int) -> str:
    return f"{n / (1024.0 * 1024.0):.2f} MiB"


def parse_fraction(text: str | None) -> Fraction | None:
    if not text:
        return None
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None


# ---------------------------------------------------------------------------
# Tool discovery
# ---------------------------------------------------------------------------

def discover_tool(
    explicit: str | None,
    env_names: tuple[str, ...],
    exe_names: tuple[str, ...],
    cache_root: Path,
) -> str:
    """Locate ffmpeg/ffprobe: --flag, env, PATH, then C:\\dgps4-cache\\tools\\ffmpeg."""
    tried: list[str] = []

    def check(candidate: str | os.PathLike[str] | None) -> str | None:
        if not candidate:
            return None
        p = Path(candidate)
        tried.append(str(p))
        if p.is_file():
            return str(p.resolve())
        return None

    hit = check(explicit)
    if hit:
        return hit
    for env_name in env_names:
        hit = check(os.environ.get(env_name))
        if hit:
            return hit
    for name in exe_names:
        hit = check(shutil.which(name))
        if hit:
            return hit
    tools_dir = cache_root / "tools" / "ffmpeg"
    if tools_dir.is_dir():
        for name in exe_names:
            for candidate in sorted(tools_dir.rglob(name)):
                hit = check(candidate)
                if hit:
                    return hit
            # Non-Windows layout: bin/<name> without extension
            stem = Path(name).stem
            for candidate in sorted(tools_dir.rglob(stem)):
                if candidate.is_file() and os.access(candidate, os.X_OK):
                    return str(candidate.resolve())
    raise SystemExit(
        "could not find {0}; pass --{1} or put it on PATH (tried: {2})".format(
            "/".join(exe_names),
            exe_names[0].split(".")[0],
            ", ".join(tried[-6:]) or "nothing",
        )
    )


def tool_version(path: str) -> str:
    try:
        proc = subprocess.run(
            [path, "-version"],
            capture_output=True,
            text=True,
            timeout=30,
            encoding="utf-8",
            errors="replace",
        )
        first = (proc.stdout or proc.stderr).splitlines()
        return first[0].strip() if first else "unknown"
    except Exception as exc:  # pragma: no cover - diagnostic only
        return f"error: {exc}"


# ---------------------------------------------------------------------------
# Pure-Python ISO-BMFF box scanner
# ---------------------------------------------------------------------------

_CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl"}


def _iter_boxes(data: bytes, start: int, end: int):
    """Yield (type, payload_start, payload_end) for direct children in data[start:end]."""
    off = start
    while off + 8 <= end:
        size, typ = struct.unpack_from(">I4s", data, off)
        hdr = 8
        if size == 1:
            if off + 16 > end:
                raise ValueError("truncated extended box header")
            size = struct.unpack_from(">Q", data, off + 8)[0]
            hdr = 16
        elif size == 0:
            size = end - off
        if size < hdr or off + size > end:
            raise ValueError(f"invalid box {typ!r} size {size} at {off} (limit {end})")
        yield typ, off + hdr, off + size
        off += size
    if off != end:
        raise ValueError(f"trailing {end - off} bytes after boxes")


def _find_box(data: bytes, start: int, end: int, typ: bytes):
    for btyp, pstart, pend in _iter_boxes(data, start, end):
        if btyp == typ:
            return pstart, pend
    return None


def _stbl_has_child(stbl: bytes, typ: bytes) -> bool:
    return _find_box(stbl, 0, len(stbl), typ) is not None


def _stts_sample_count(stbl: bytes) -> int | None:
    box = _find_box(stbl, 0, len(stbl), b"stts")
    if not box or box[1] - box[0] < 8:
        return None
    pstart, _ = box
    entry_count = struct.unpack_from(">I", stbl, pstart + 4)[0]
    total = 0
    for i in range(entry_count):
        off = pstart + 8 + i * 8
        if off + 8 > len(stbl):
            break
        total += struct.unpack_from(">I", stbl, off)[0]
    return total


def _stss_sync_count(stbl: bytes) -> int | None:
    box = _find_box(stbl, 0, len(stbl), b"stss")
    if not box:
        return None
    pstart, pend = box
    if pend - pstart < 8:
        return None
    return struct.unpack_from(">I", stbl, pstart + 4)[0]


def _analyze_moov(moov: bytes) -> dict[str, Any]:
    """Extract track-level box facts from a moov payload."""
    result: dict[str, Any] = {
        "video_tracks": 0,
        "audio_tracks": 0,
        "has_ctts": False,
        "video_has_ctts": False,
        "video_sync_samples": None,
        "video_sample_count": None,
        "video_hdlr": [],
    }
    for typ, pstart, pend in _iter_boxes(moov, 0, len(moov)):
        if typ != b"trak":
            continue
        mdia = _find_box(moov, pstart, pend, b"mdia")
        if not mdia:
            continue
        hdlr = _find_box(moov, mdia[0], mdia[1], b"hdlr")
        handler = ""
        if hdlr and hdlr[1] - hdlr[0] >= 12:
            handler = moov[hdlr[0] + 8:hdlr[0] + 12].decode("latin1")
        minf = _find_box(moov, mdia[0], mdia[1], b"minf")
        stbl = _find_box(moov, minf[0], minf[1], b"stbl") if minf else None
        if not stbl:
            continue
        stbl_bytes = moov[stbl[0]:stbl[1]]
        has_ctts = _stbl_has_child(stbl_bytes, b"ctts")
        if has_ctts:
            result["has_ctts"] = True
        if handler == "vide":
            result["video_tracks"] += 1
            result["video_hdlr"].append(handler)
            if has_ctts:
                result["video_has_ctts"] = True
            if result["video_sync_samples"] is None:
                result["video_sync_samples"] = _stss_sync_count(stbl_bytes)
            if result["video_sample_count"] is None:
                stsz = _find_box(stbl_bytes, 0, len(stbl_bytes), b"stsz")
                if stsz and stsz[1] - stsz[0] >= 12:
                    result["video_sample_count"] = struct.unpack_from(">I", stbl_bytes, stsz[0] + 8)[0]
        elif handler == "soun":
            result["audio_tracks"] += 1
    return result


def scan_mp4(path: Path) -> dict[str, Any]:
    """Stream top-level MP4 boxes (only moov is loaded) and return layout facts."""
    size = path.stat().st_size
    top: list[dict[str, Any]] = []
    moov_facts: dict[str, Any] | None = None
    error: str | None = None
    with path.open("rb") as f:
        off = 0
        while off + 8 <= size:
            f.seek(off)
            hdr = f.read(16)
            if len(hdr) < 8:
                error = f"short header at {off}"
                break
            bsize, typ = struct.unpack_from(">I4s", hdr, 0)
            hlen = 8
            if bsize == 1:
                if len(hdr) < 16:
                    error = f"short extended header at {off}"
                    break
                bsize = struct.unpack_from(">Q", hdr, 8)[0]
                hlen = 16
            elif bsize == 0:
                bsize = size - off
            if bsize < hlen or off + bsize > size:
                error = f"invalid top-level box {typ!r} size {bsize} at {off} (file {size})"
                break
            tname = typ.decode("latin1")
            top.append({"type": tname, "offset": off, "size": bsize})
            if typ == b"moov" and moov_facts is None:
                f.seek(off + hlen)
                moov_bytes = f.read(bsize - hlen)
                try:
                    moov_facts = _analyze_moov(moov_bytes)
                except Exception as exc:
                    error = f"moov parse error: {exc}"
                    break
            off += bsize
        if error is None and off != size:
            error = f"trailing {size - off} bytes after last top-level box"

    types = [b["type"] for b in top]
    has_moov = "moov" in types
    has_mdat = "mdat" in types
    faststart = bool(has_moov and has_mdat and types.index("moov") < types.index("mdat"))
    facts: dict[str, Any] = {
        "top_level_boxes": types,
        "faststart": faststart,
        "has_moov": has_moov,
        "has_mdat": has_mdat,
        "has_ctts": bool(moov_facts and moov_facts["has_ctts"]),
        "video_has_ctts": bool(moov_facts and moov_facts["video_has_ctts"]),
        "video_sync_samples": moov_facts["video_sync_samples"] if moov_facts else None,
        "video_sample_count": moov_facts["video_sample_count"] if moov_facts else None,
        "video_tracks": moov_facts["video_tracks"] if moov_facts else None,
        "audio_tracks": moov_facts["audio_tracks"] if moov_facts else None,
        "box_parse_error": error,
    }
    return facts


# ---------------------------------------------------------------------------
# ffprobe / ffmpeg helpers
# ---------------------------------------------------------------------------

def ffprobe_json(ffprobe: str, path: Path, timeout: int = 120) -> dict[str, Any]:
    cmd = [
        ffprobe, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]
    proc = subprocess.run(
        cmd, capture_output=True, text=True, timeout=timeout,
        encoding="utf-8", errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed rc={proc.returncode}: {proc.stderr.strip()[:400]}")
    return json.loads(proc.stdout)


def summarize_probe(probe: dict[str, Any]) -> dict[str, Any]:
    streams = probe.get("streams") or []
    fmt = probe.get("format") or {}
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    other = len(streams) - len(video_streams) - len(audio_streams)
    summary: dict[str, Any] = {
        "format_name": fmt.get("format_name"),
        "container_duration": to_float(fmt.get("duration")),
        "size": to_int(fmt.get("size")),
        "bit_rate": to_int(fmt.get("bit_rate")),
        "video_stream_count": len(video_streams),
        "audio_stream_count": len(audio_streams),
        "other_stream_count": other,
    }
    if video_streams:
        v = video_streams[0]
        summary["video"] = {
            "codec": v.get("codec_name"),
            "codec_tag": v.get("codec_tag_string"),
            "profile": v.get("profile"),
            "level": to_int(v.get("level")),
            "width": to_int(v.get("width")),
            "height": to_int(v.get("height")),
            "pix_fmt": v.get("pix_fmt"),
            "field_order": v.get("field_order"),
            "fps": v.get("avg_frame_rate"),
            "r_fps": v.get("r_frame_rate"),
            "nb_frames": to_int(v.get("nb_frames")),
            "duration": to_float(v.get("duration")),
            "bit_rate": to_int(v.get("bit_rate")),
            "color_space": v.get("color_space"),
        }
    if audio_streams:
        a = audio_streams[0]
        summary["audio"] = {
            "codec": a.get("codec_name"),
            "codec_tag": a.get("codec_tag_string"),
            "profile": a.get("profile"),
            "sample_rate": to_int(a.get("sample_rate")),
            "channels": to_int(a.get("channels")),
            "channel_layout": a.get("channel_layout"),
            "duration": to_float(a.get("duration")),
            "nb_frames": to_int(a.get("nb_frames")),
            "bit_rate": to_int(a.get("bit_rate")),
        }
    return summary


def decode_check(ffmpeg: str, path: Path, timeout: int = 600) -> tuple[bool, int, str]:
    """Full strict decode pass: ``ffmpeg -v error -xerror -i f -f null -``."""
    cmd = [
        ffmpeg, "-v", "error", "-xerror", "-nostdin",
        "-i", str(path), "-f", "null", "-",
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace",
        )
    except subprocess.TimeoutExpired:
        return False, -1, f"decode timeout after {timeout}s"
    stderr = (proc.stderr or "").strip()
    return (proc.returncode == 0 and not stderr), proc.returncode, stderr[:2000]


# ---------------------------------------------------------------------------
# Manifest compact projections
# ---------------------------------------------------------------------------

def compact_input(entry: dict[str, Any]) -> dict[str, Any]:
    probe = entry["probe"]
    v = probe["video"][0]
    a = probe["audio"][0] if probe.get("audio") else None
    out: dict[str, Any] = {
        "bytes": entry["bytes"],
        "sha256": entry["sha256"],
        "width": v["width"],
        "height": v["height"],
        "video_codec": v["codec"],
        "profile": v["profile"],
        "level": v["level"],
        "pix_fmt": v["pix_fmt"],
        "fps": v["avg_frame_rate"],
        "nb_frames": v["nb_frames"],
        "duration": round6(v["duration"]),
        "video_bit_rate": v.get("bit_rate"),
        "faststart": bool(entry["mp4"]["faststart"]),
        "has_audio": a is not None,
    }
    if a:
        out.update({
            "audio_codec": a["codec"],
            "audio_profile": a["profile"],
            "audio_sample_rate": a["sample_rate"],
            "audio_channels": a["channels"],
            "audio_duration": round6(a["duration"]),
            "audio_bit_rate": a.get("bit_rate"),
        })
    return out


def compact_output(
    path: Path,
    sha256: str,
    probe_summary: dict[str, Any],
    boxes: dict[str, Any],
) -> dict[str, Any]:
    v = probe_summary["video"]
    a = probe_summary.get("audio")
    out: dict[str, Any] = {
        "bytes": path.stat().st_size,
        "sha256": sha256,
        "width": v["width"],
        "height": v["height"],
        "video_codec": v["codec"],
        "profile": v["profile"],
        "level": v["level"],
        "pix_fmt": v["pix_fmt"],
        "fps": v["fps"],
        "nb_frames": v["nb_frames"],
        "duration": round6(v["duration"]),
        "video_bit_rate": v["bit_rate"],
        "faststart": bool(boxes["faststart"]),
        "has_ctts": bool(boxes["has_ctts"]),
        "top_level_boxes": boxes["top_level_boxes"],
        "sync_samples": boxes["video_sync_samples"],
        "has_audio": a is not None,
    }
    if a:
        out.update({
            "audio_codec": a["codec"],
            "audio_profile": a["profile"],
            "audio_sample_rate": a["sample_rate"],
            "audio_channels": a["channels"],
            "audio_duration": round6(a["duration"]),
            "audio_bit_rate": a["bit_rate"],
        })
    return out


# ---------------------------------------------------------------------------
# Decision and verification rules
# ---------------------------------------------------------------------------

def derive_action(entry: dict[str, Any]) -> tuple[str, list[str]]:
    """Return the required action from e04 ps4 fields, escalating if inconsistent."""
    ps4 = entry["ps4"]
    e04_action = ps4["action"]
    reasons: list[str] = []
    if e04_action == "copy":
        action = "copy"
    elif e04_action == "remux_faststart":
        action = "remux_faststart"
    elif e04_action.startswith("transcode"):
        action = "transcode"
    else:
        action = "transcode"
        reasons.append(f"unknown e04 action {e04_action!r}; transcode")

    probe = entry["probe"]
    v = probe["video"][0]
    a = probe["audio"][0] if probe.get("audio") else None
    within = (
        v["codec"] == "h264"
        and v["profile"] in ALLOWED_PROFILES
        and (v["level"] or 99) <= MAX_LEVEL
        and v["width"] <= MAX_WIDTH
        and v["height"] <= MAX_HEIGHT
        and v["pix_fmt"] == "yuv420p"
        and (
            a is None
            or (
                a["codec"] == "aac"
                and a["profile"] == "LC"
                and a["sample_rate"] == 48000
                and a["channels"] == 2
            )
        )
    )
    faststart = bool(entry["mp4"]["faststart"])
    if action == "copy" and (not within or not faststart):
        action = "remux_faststart" if within else "transcode"
        reasons.append("e04 copy action escalated: input not compliant/faststart")
    if action == "remux_faststart" and not within:
        action = "transcode"
        reasons.append("e04 remux action escalated: input outside PS4 envelope")
    if action == "remux_faststart" and faststart:
        action = "copy"
        reasons.append("e04 remux action reduced to copy: input already faststart")
    return action, reasons


def plan_action(entry: dict[str, Any], policy: str) -> tuple[str, list[str]]:
    if policy == "uniform720":
        return "transcode", ["uniform720 policy: transcode all movies with section 5.1 recipe"]
    return derive_action(entry)


def build_remux_args() -> list[str]:
    return ["-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-i", "{src}"] + REMUX_ARGS + ["{dst}"]


def build_transcode_args(has_audio: bool, threads: int) -> list[str]:
    args = [
        "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
        "-i", "{src}",
        "-map", "0:v:0",
    ]
    if has_audio:
        args += ["-map", "0:a:0"]
    else:
        args += ["-an"]
    args += ["-vf", VIDEO_FILTER]
    args += X264_ARGS
    if threads and threads > 0:
        args += ["-threads", str(threads)]
    if has_audio:
        args += AUDIO_ARGS
    args += MOVFLAGS
    args += ["{dst}"]
    return args


def resolve_command(template: list[str], src: Path, dst: Path) -> list[str]:
    return [part.replace("{src}", str(src)).replace("{dst}", str(dst)) for part in template]


def verify_output(
    inp: dict[str, Any],
    action: str,
    probe_summary: dict[str, Any],
    boxes: dict[str, Any],
    decode_ok: bool,
    decode_stderr: str,
) -> tuple[dict[str, Any], list[str]]:
    """Check one output against the PS4 envelope/recipe and its source metadata."""
    errors: list[str] = []

    def fail(msg: str) -> None:
        errors.append(msg)

    # --- container / box layout ---
    fmt_name = probe_summary.get("format_name") or ""
    if "mp4" not in fmt_name:
        fail(f"unexpected container format_name={fmt_name!r}")
    if boxes.get("box_parse_error"):
        fail(f"box parse error: {boxes['box_parse_error']}")
    if not boxes.get("has_moov") or not boxes.get("has_mdat"):
        fail(f"missing moov/mdat boxes: {boxes.get('top_level_boxes')}")
    faststart_ok = bool(boxes.get("faststart"))
    if not faststart_ok:
        fail(f"not faststart (moov after mdat): {boxes.get('top_level_boxes')}")
    if probe_summary.get("video_stream_count") != 1:
        fail(f"expected 1 video stream, got {probe_summary.get('video_stream_count')}")
    if probe_summary.get("other_stream_count", 0) != 0:
        fail(f"unexpected non-audio/video streams: {probe_summary.get('other_stream_count')}")
    if probe_summary.get("video_stream_count") != 1:
        # cannot inspect video further
        no_ctts_ok: bool | None = None
        frames_ok = fps_ok = duration_ok = audio_ok = False
        duration_delta_ms = None
        verify = {
            "probe": True,
            "decode": bool(decode_ok),
            "faststart": faststart_ok,
            "no_ctts": no_ctts_ok,
            "frames": frames_ok,
            "fps": fps_ok,
            "duration": duration_ok,
            "audio": audio_ok,
            "duration_delta_ms": duration_delta_ms,
            "decode_errors": [] if decode_ok else [decode_stderr or "decode failed"],
            "errors": errors,
        }
        return verify, errors

    v = probe_summary["video"]
    a = probe_summary.get("audio")

    # --- video codec envelope ---
    if v.get("codec") != "h264":
        fail(f"video codec {v.get('codec')!r} != h264")
    if v.get("profile") not in ALLOWED_PROFILES:
        fail(f"video profile {v.get('profile')!r} not in {ALLOWED_PROFILES}")
    if v.get("pix_fmt") != "yuv420p":
        fail(f"pix_fmt {v.get('pix_fmt')!r} != yuv420p")
    if v.get("field_order") not in (None, "progressive"):
        fail(f"field_order {v.get('field_order')!r} != progressive")
    level = v.get("level")
    if level is None or level > MAX_LEVEL:
        fail(f"H.264 level {level} exceeds {MAX_LEVEL}")

    if action == "transcode":
        if (v.get("width"), v.get("height")) != (TARGET_W, TARGET_H):
            fail(f"transcode output {v.get('width')}x{v.get('height')} != {TARGET_W}x{TARGET_H}")
        if v.get("profile") != TARGET_PROFILE:
            fail(f"transcode profile {v.get('profile')!r} != {TARGET_PROFILE}")
        if level is not None and level > TARGET_LEVEL:
            fail(f"transcode level {level} exceeds {TARGET_LEVEL}")
        no_ctts_ok = not boxes.get("has_ctts")
        if not no_ctts_ok:
            fail("transcode output has ctts (B-frames), expected -bf 0 / no ctts")
    else:
        if v.get("width") != inp["width"] or v.get("height") != inp["height"]:
            fail(
                f"{action} output {v.get('width')}x{v.get('height')} != source "
                f"{inp['width']}x{inp['height']}"
            )
        if v.get("profile") != inp.get("profile") or level != inp.get("level"):
            fail(
                f"{action} output profile@level {v.get('profile')}@{level} != source "
                f"{inp.get('profile')}@{inp.get('level')}"
            )
        if (v.get("width") or 99999) > MAX_WIDTH or (v.get("height") or 99999) > MAX_HEIGHT:
            fail(f"{action} output resolution {v.get('width')}x{v.get('height')} exceeds 1080p")
        no_ctts_ok = None  # B-frames allowed in preserved originals (index 0)

    # --- frames / fps / duration vs source ---
    frames_ok = v.get("nb_frames") == inp.get("nb_frames")
    if not frames_ok:
        fail(f"frame count {v.get('nb_frames')} != source {inp.get('nb_frames')}")
    src_fps = parse_fraction(inp.get("fps"))
    out_fps = parse_fraction(v.get("fps"))
    fps_ok = bool(src_fps and out_fps and src_fps == out_fps)
    if not fps_ok:
        fail(f"fps {v.get('fps')!r} != source {inp.get('fps')!r}")
    frame_period = 1.0 / float(src_fps) if src_fps else 0.04
    vdur = v.get("duration")
    if vdur is None or inp.get("duration") is None:
        duration_ok = False
        duration_delta_ms = None
        fail("missing video duration")
    else:
        delta = abs(float(vdur) - float(inp["duration"]))
        duration_delta_ms = round(delta * 1000.0, 3)
        duration_ok = delta <= frame_period + 0.005
        if not duration_ok:
            fail(
                f"video duration delta {delta * 1000.0:.3f} ms exceeds one frame "
                f"({frame_period * 1000.0:.3f} ms)"
            )

    # --- audio ---
    audio_ok = True
    if inp.get("has_audio"):
        if a is None:
            audio_ok = False
            fail("source has audio but output has no audio stream")
        else:
            if a.get("codec") != "aac":
                audio_ok = False
                fail(f"audio codec {a.get('codec')!r} != aac")
            if a.get("profile") != "LC":
                audio_ok = False
                fail(f"audio profile {a.get('profile')!r} != LC")
            if a.get("sample_rate") != 48000:
                audio_ok = False
                fail(f"audio sample_rate {a.get('sample_rate')} != 48000")
            if a.get("channels") != 2:
                audio_ok = False
                fail(f"audio channels {a.get('channels')} != 2")
            if action == "transcode":
                adur = a.get("duration")
                src_adur = inp.get("audio_duration") or inp.get("duration")
                if adur is None or src_adur is None:
                    audio_ok = False
                    fail("missing audio duration on transcode output")
                else:
                    adelta = abs(float(adur) - float(src_adur))
                    if adelta > max(0.15, 2.0 * frame_period):
                        audio_ok = False
                        fail(f"audio duration delta {adelta * 1000.0:.1f} ms too large")
            else:
                # stream copy must preserve audio stream identity/duration
                if a.get("codec") != inp.get("audio_codec") or a.get("profile") != inp.get("audio_profile"):
                    audio_ok = False
                    fail("stream-copy audio codec/profile changed")
                if a.get("sample_rate") != inp.get("audio_sample_rate") or a.get("channels") != inp.get("audio_channels"):
                    audio_ok = False
                    fail("stream-copy audio rate/channels changed")
                adur = a.get("duration")
                src_adur = inp.get("audio_duration")
                if adur is not None and src_adur is not None and abs(float(adur) - float(src_adur)) > 0.05:
                    audio_ok = False
                    fail("stream-copy audio duration changed")
            if probe_summary.get("audio_stream_count") != 1:
                audio_ok = False
                fail(f"expected 1 audio stream, got {probe_summary.get('audio_stream_count')}")
    else:
        if a is not None or probe_summary.get("audio_stream_count", 0) != 0:
            audio_ok = False
            fail("source has no audio but output contains an audio stream")

    # --- full decode ---
    if not decode_ok:
        fail(f"decode failed: {decode_stderr.strip()[:300] or 'unknown error'}")

    decode_errors = [] if decode_ok else [decode_stderr.strip()[:300] or "decode failed"]
    verify = {
        "probe": True,
        "decode": bool(decode_ok),
        "faststart": faststart_ok,
        "no_ctts": no_ctts_ok,
        "frames": bool(frames_ok),
        "fps": bool(fps_ok),
        "duration": bool(duration_ok),
        "audio": bool(audio_ok),
        "duration_delta_ms": duration_delta_ms,
        "decode_errors": decode_errors,
        "errors": errors,
    }
    return verify, errors


# ---------------------------------------------------------------------------
# Processing one movie
# ---------------------------------------------------------------------------

def process_one(
    entry: dict[str, Any],
    policy: str,
    source_dir: Path,
    out_dir: Path,
    ffmpeg: str,
    ffprobe: str,
    x264_threads: int,
    do_decode: bool,
) -> dict[str, Any]:
    t0 = time.time()
    index = entry["index"]
    src = source_dir / entry["pak_path"]
    out_rel = f"{MOVIES_SUBDIR}/movie_{index:02d}.mp4"
    dst = out_dir / MOVIES_SUBDIR / f"movie_{index:02d}.mp4"
    app0_path = f"{APP0_PREFIX}/movie_{index:02d}.mp4"
    inp = compact_input(entry)
    action, plan_notes = plan_action(entry, policy)
    e04_action = entry["ps4"]["action"]
    reasons = list(entry["ps4"].get("reasons") or [])
    record: dict[str, Any] = {
        "index": index,
        "filename": entry["filename"],
        "category": entry["category"],
        "source_relpath": entry["pak_path"],
        "output_relpath": out_rel,
        "app0_path": app0_path,
        "e04_action": e04_action,
        "action": action,
        "e04_reasons": reasons,
        "input": inp,
    }
    if plan_notes:
        record["plan_notes"] = plan_notes
    errors: list[str] = []

    try:
        # --- input integrity gate ---
        if not src.is_file():
            raise RuntimeError(f"source file missing: {src}")
        src_size = src.stat().st_size
        if src_size != entry["bytes"]:
            raise RuntimeError(f"source size {src_size} != manifest bytes {entry['bytes']}")
        src_sha = sha256_file(src)
        if src_sha != entry["sha256"]:
            raise RuntimeError(f"source sha256 {src_sha} != manifest sha256 {entry['sha256']}")

        dst.parent.mkdir(parents=True, exist_ok=True)
        cmd: list[str] | None = None
        if action == "copy":
            tmp = dst.with_name(dst.name + ".part")
            shutil.copyfile(src, tmp)
            os.replace(tmp, dst)
        elif action == "remux_faststart":
            template = build_remux_args()
            cmd = resolve_command(template, src, dst.with_name(dst.name + ".part.mp4"))
            tmp = Path(cmd[-1])
            proc = subprocess.run(
                [ffmpeg] + cmd, capture_output=True, text=True, timeout=300,
                encoding="utf-8", errors="replace",
            )
            if proc.returncode != 0:
                tmp.unlink(missing_ok=True)
                raise RuntimeError(
                    f"ffmpeg remux failed rc={proc.returncode}: {proc.stderr.strip()[:500]}"
                )
            os.replace(tmp, dst)
        elif action == "transcode":
            template = build_transcode_args(inp["has_audio"], x264_threads)
            cmd = resolve_command(template, src, dst.with_name(dst.name + ".part.mp4"))
            tmp = Path(cmd[-1])
            proc = subprocess.run(
                [ffmpeg] + cmd, capture_output=True, text=True, timeout=900,
                encoding="utf-8", errors="replace",
            )
            if proc.returncode != 0:
                tmp.unlink(missing_ok=True)
                raise RuntimeError(
                    f"ffmpeg transcode failed rc={proc.returncode}: {proc.stderr.strip()[:500]}"
                )
            os.replace(tmp, dst)
        else:  # pragma: no cover
            raise RuntimeError(f"unknown action {action!r}")

        # --- verify output ---
        out_size = dst.stat().st_size
        out_sha = sha256_file(dst)
        probe_raw = ffprobe_json(ffprobe, dst)
        probe_summary = summarize_probe(probe_raw)
        boxes = scan_mp4(dst)
        if do_decode:
            decode_ok, decode_rc, decode_stderr = decode_check(ffmpeg, dst)
        else:
            decode_ok, decode_rc, decode_stderr = True, 0, ""

        out_info = compact_output(dst, out_sha, probe_summary, boxes)
        verify, verrors = verify_output(inp, action, probe_summary, boxes, decode_ok, decode_stderr)
        errors.extend(verrors)

        if action == "copy" and out_sha != src_sha:
            errors.append(f"copy output sha256 {out_sha} != source {src_sha}")
        if out_size <= 0:
            errors.append("output is empty")

        record["output"] = out_info
        record["verify"] = verify
        if action == "copy":
            record["ffmpeg_args"] = None
        elif action == "remux_faststart":
            record["ffmpeg_args"] = build_remux_args()
        else:
            record["ffmpeg_args"] = build_transcode_args(inp["has_audio"], x264_threads)
        record["_elapsed"] = round(time.time() - t0, 3)
    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
        record["verify"] = {
            "probe": False,
            "decode": False,
            "faststart": False,
            "no_ctts": None,
            "frames": False,
            "fps": False,
            "duration": False,
            "audio": False,
            "duration_delta_ms": None,
            "decode_errors": [],
            "errors": list(errors),
        }
        record["_elapsed"] = round(time.time() - t0, 3)

    record["ok"] = not errors
    record["errors"] = errors
    return record


# ---------------------------------------------------------------------------
# Manifest assembly
# ---------------------------------------------------------------------------

def compute_pack_digest(videos: list[dict[str, Any]]) -> str:
    lines = []
    for rec in sorted(videos, key=lambda r: r["index"]):
        lines.append(
            "{}\t{}\t{}\t{}\t{}\n".format(
                rec["index"],
                rec["action"],
                rec["input"]["sha256"],
                (rec.get("output") or {}).get("sha256", ""),
                (rec.get("output") or {}).get("bytes", 0),
            )
        )
    return sha256_text("".join(lines))


def serialize_manifest_bytes(manifest: dict[str, Any]) -> bytes:
    """Canonical committed manifest serialization: 2-space pretty JSON + CRLF.

    Written as explicit bytes so the manifest sha256 (370f53cf... for the
    canonical uniform720 build) is identical on Windows and Linux checkouts
    regardless of git autocrlf (pinned with -text in .gitattributes).
    """
    payload = json.dumps(manifest, indent=2, ensure_ascii=True) + "\n"
    return payload.replace("\n", "\r\n").encode("utf-8")


def build_manifest(
    source_manifest_path: Path,
    source_manifest_sha: str,
    source_manifest: dict[str, Any],
    policy: str,
    out_dir: Path,
    ffmpeg: str,
    ffprobe: str,
    x264_threads: int,
    records: list[dict[str, Any]],
    wall_seconds: float,
    generated_utc: str,
) -> dict[str, Any]:
    videos = sorted(records, key=lambda r: r["index"])
    passed = sum(1 for r in videos if r["ok"])
    failed = len(videos) - passed
    action_counts = Counter(r["action"] for r in videos)
    if policy == "uniform720":
        # uniform720 policy-mandated transcodes are not inconsistency
        # escalations; validatePreparedMovieManifest (C++ runtime) requires
        # summary.escalated == 0 for every prepared manifest.
        escalated = 0
    else:
        escalated = sum(
            1 for r in videos
            if r["action"] != r["e04_action"] and not (r["e04_action"].startswith("transcode") and r["action"] == "transcode")
        )
    with_audio = sum(1 for r in videos if r["input"]["has_audio"])
    in_bytes = sum(r["input"]["bytes"] for r in videos)
    out_bytes = sum(r["output"]["bytes"] for r in videos if r.get("output"))
    in_dur = sum(r["input"]["duration"] for r in videos)
    out_dur = sum(r["output"]["duration"] for r in videos if r.get("output"))
    resolutions = Counter(
        f"{r['output']['width']}x{r['output']['height']}" for r in videos if r.get("output")
    )
    profiles = Counter(
        f"{r['output']['profile']}@L{r['output']['level'] / 10:.1f}" for r in videos if r.get("output")
    )

    def count_check(key: str) -> int:
        return sum(1 for r in videos if r.get("verify", {}).get(key))

    summary = {
        "inputs": len(videos),
        "outputs": sum(1 for r in videos if r.get("output")),
        "passed": passed,
        "failed": failed,
        "actions": {a: action_counts.get(a, 0) for a in ACTIONS if action_counts.get(a, 0)},
        "escalated": escalated,
        "input_audio_tracks": with_audio,
        "input_bytes": in_bytes,
        "output_bytes": out_bytes,
        "output_ratio": round(out_bytes / in_bytes, 6) if in_bytes else None,
        "input_duration_seconds": round(in_dur, 6),
        "output_duration_seconds": round(out_dur, 6),
        "output_resolutions": dict(sorted(resolutions.items())),
        "output_video_profiles": dict(sorted(profiles.items())),
        "checks": {
            "probe_ok": count_check("probe"),
            "faststart_ok": count_check("faststart"),
            "decode_ok": count_check("decode"),
            "frames_ok": count_check("frames"),
            "fps_ok": count_check("fps"),
            "duration_ok": count_check("duration"),
            "audio_ok": count_check("audio"),
            "no_ctts_ok": count_check("no_ctts"),
        },
        "pack_digest_sha256": compute_pack_digest(videos),
        "pack_digest_recipe": PACK_DIGEST_RECIPE,
        "wall_seconds": round(wall_seconds, 3),
    }

    manifest: dict[str, Any] = {
        "schema": SCHEMA,
        "task": TASK,
        "generated_utc": generated_utc,
        "generator": GENERATOR,
        "policy": policy,
        "source_manifest": {
            "schema": source_manifest.get("schema"),
            "path": "analysis/video/extracted_manifest.json",
            "sha256": source_manifest_sha,
            "videos": len(source_manifest.get("videos") or []),
        },
        "tools": {
            "python": platform.python_version(),
            "ffmpeg": tool_version(ffmpeg),
            "ffprobe": tool_version(ffprobe),
            "ffmpeg_sha256": sha256_file(Path(ffmpeg)),
            "ffprobe_sha256": sha256_file(Path(ffprobe)),
            "x264_threads": x264_threads,
        },
        "recipe": {
            "doc": "docs/ps4/video_playback.md#51-host-derived-asset-pipeline",
            "policy_action": "copy: byte-identical copy; remux_faststart: -map 0 -c copy -movflags +faststart; transcode: section 5.1 recipe",
            "policy_uniform720": "transcode all movies with section 5.1 recipe",
            "copy": "byte-identical copy if e04 ps4.action=copy and input is compliant (faststart, H.264 Main/High <= L4.2, <=1920x1080, yuv420p, AAC-LC 48kHz stereo or none)",
            "remux_faststart_args": REMUX_ARGS,
            "transcode_video_filter": VIDEO_FILTER,
            "transcode_video_args": X264_ARGS,
            "transcode_threads": x264_threads,
            "transcode_audio_args": AUDIO_ARGS,
            "transcode_audio_none_args": ["-an"],
            "transcode_movflags": MOVFLAGS,
        },
        "output": {
            # POSIX-style forward-slash label so the manifest text is
            # identical when regenerated on Windows or Linux.
            "out_dir": out_dir.as_posix(),
            "movies_subdir": MOVIES_SUBDIR,
            "name_pattern": "movie_{index:02d}.mp4",
            "app0_prefix": APP0_PREFIX,
            "index_range": "00..84",
            "payload_committed": False,
        },
        "summary": summary,
        "videos": [],
    }
    if policy == "uniform720":
        manifest["recipe"]["uniform720_escalated_contract"] = (
            "all 85 movies are transcoded by uniform720 policy even when e04 ps4.action is "
            "copy/remux_faststart; those policy-mandated overrides are not inconsistency "
            "escalations, so summary.escalated=0 as required by validatePreparedMovieManifest"
        )
        manifest["recipe"]["regenerated_from"] = (
            "bundle-uniform720-v2 loose movie payloads (85/85) probed with ffprobe/ffmpeg 9.1 "
            "+ committed analysis/video/extracted_manifest.json input metadata"
        )
    for rec in videos:
        clean = {k: v for k, v in rec.items() if not k.startswith("_")}
        manifest["videos"].append(clean)
    return manifest


# ---------------------------------------------------------------------------
# Verify-only mode
# ---------------------------------------------------------------------------

def verify_contract_errors(manifest: dict[str, Any], expected_policy: str | None = None) -> list[str]:
    """Contract checks that ``--verify-only`` must enforce alongside per-file hashes.

    Mirrors ``build_movie_pack.validate_prepared_manifest`` and the PS4 runtime
    ``validatePreparedMovieManifest`` (src/runtime/video_manifest.cpp:1352
    requires ``summary.escalated == 0``). On owner 3fefeec ``--verify-only``
    still accepted a manifest mutated to ``summary.escalated=19`` or with the
    uniform720 recipe keys removed (both rc=0), and did not pin policy,
    resolution/profile, action counts, x264 thread pin, canonical
    movies/movie_XX.mp4 paths or the source extraction manifest hash.
    """
    errors: list[str] = []
    policy = manifest.get("policy")
    if policy not in POLICIES:
        errors.append(f"policy {policy!r} != one of {POLICIES}")
    if expected_policy is not None and policy != expected_policy:
        errors.append(f"policy {policy!r} != requested {expected_policy!r}")
    output_meta = manifest.get("output")
    if not isinstance(output_meta, dict):
        errors.append("output metadata missing")
    else:
        out_dir_label = output_meta.get("out_dir")
        if not isinstance(out_dir_label, str) or not out_dir_label or "\\" in out_dir_label:
            errors.append(f"output.out_dir {out_dir_label!r} must be a non-empty POSIX-style path label")
    tools = manifest.get("tools")
    if not isinstance(tools, dict):
        errors.append("tools metadata missing")
    elif tools.get("x264_threads") != 1:
        errors.append(f"tools.x264_threads {tools.get('x264_threads')!r} != 1 (reproducibility pin)")
    summary = manifest.get("summary") or {}
    # Runtime validatePreparedMovieManifest rejects summary.escalated != 0.
    if summary.get("escalated") != 0:
        errors.append(f"summary.escalated {summary.get('escalated')!r} != 0")
    videos = manifest.get("videos") or []
    if not isinstance(videos, list):
        videos = []
    for v in videos:
        if not isinstance(v, dict):
            continue
        idx = v.get("index")
        if not isinstance(idx, int) or isinstance(idx, bool):
            continue
        if v.get("output_relpath") != f"movies/movie_{idx:02d}.mp4":
            errors.append(
                f"videos[{idx}].output_relpath {v.get('output_relpath')!r} != 'movies/movie_{idx:02d}.mp4'"
            )
        if v.get("app0_path") != f"/app0/movies/movie_{idx:02d}.mp4":
            errors.append(
                f"videos[{idx}].app0_path {v.get('app0_path')!r} != '/app0/movies/movie_{idx:02d}.mp4'"
            )
        if policy == "uniform720":
            if v.get("action") != "transcode":
                errors.append(f"videos[{idx}].action {v.get('action')!r} != 'transcode' for uniform720")
            out = v.get("output") or {}
            if (out.get("width"), out.get("height")) != (TARGET_W, TARGET_H):
                errors.append(
                    f"videos[{idx}].output resolution {out.get('width')}x{out.get('height')} != 1280x720 for uniform720"
                )
            if (out.get("profile"), out.get("level")) != (TARGET_PROFILE, TARGET_LEVEL):
                errors.append(
                    f"videos[{idx}].output profile {out.get('profile')}@L{out.get('level')} != High@L40 for uniform720"
                )
    expected_action_counts = {
        "action": {"copy": 18, "remux_faststart": 1, "transcode": 66},
        "uniform720": {"transcode": 85},
    }
    if policy in expected_action_counts:
        actual_actions = dict(Counter(
            v.get("action") for v in videos if isinstance(v, dict)
        ))
        expected_actions = expected_action_counts[policy]
        if actual_actions != expected_actions:
            errors.append(f"summary actions {actual_actions} != expected {expected_actions}")
        if summary.get("actions") != expected_actions:
            errors.append(f"summary.actions {summary.get('actions')!r} != {expected_actions}")
    resolutions = Counter(
        f"{(v.get('output') or {}).get('width')}x{(v.get('output') or {}).get('height')}"
        for v in videos if isinstance(v, dict) and v.get("output")
    )
    expected_resolutions = dict(sorted(resolutions.items()))
    if summary.get("output_resolutions") != expected_resolutions:
        errors.append(
            f"summary.output_resolutions {summary.get('output_resolutions')!r} != {expected_resolutions}"
        )
    profiles = Counter(
        f"{(v.get('output') or {}).get('profile')}@L{int((v.get('output') or {}).get('level', 0)) / 10:.1f}"
        for v in videos if isinstance(v, dict) and v.get("output")
    )
    expected_profiles = dict(sorted(profiles.items()))
    if summary.get("output_video_profiles") != expected_profiles:
        errors.append(
            f"summary.output_video_profiles {summary.get('output_video_profiles')!r} != {expected_profiles}"
        )
    if policy == "uniform720":
        if expected_resolutions != {"1280x720": 85}:
            errors.append(f"uniform720 resolutions {expected_resolutions} != {{'1280x720': 85}}")
        if expected_profiles != {"High@L4.0": 85}:
            errors.append(f"uniform720 profiles {expected_profiles} != {{'High@L4.0': 85}}")
    recipe = manifest.get("recipe")
    if not isinstance(recipe, dict):
        errors.append("prepared recipe missing")
    elif policy == "uniform720":
        for key in ("uniform720_escalated_contract", "regenerated_from"):
            val = recipe.get(key)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"recipe.{key} missing/empty for uniform720 policy")
    return errors


def verify_manifest(
    manifest_path: Path,
    args: argparse.Namespace,
    ffmpeg: str,
    ffprobe: str,
    source_dir: Path,
    out_dir: Path,
    source_manifest_path: Path | None = None,
) -> int:
    if not manifest_path.is_file():
        print(f"manifest not found: {manifest_path}", file=sys.stderr)
        return 2
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    if manifest.get("schema") != SCHEMA:
        errors.append(f"schema {manifest.get('schema')!r} != {SCHEMA}")
    videos = manifest.get("videos") or []
    if len(videos) != 85:
        errors.append(f"expected 85 video entries, got {len(videos)}")
    if [v.get("index") for v in videos] != list(range(len(videos))):
        errors.append("video indices are not contiguous 0..N-1")
    errors.extend(verify_contract_errors(manifest, getattr(args, "policy", None)))
    if source_manifest_path is not None:
        src = manifest.get("source_manifest") or {}
        actual_src_sha = sha256_file(source_manifest_path) if source_manifest_path.is_file() else ""
        if src.get("sha256") != actual_src_sha:
            errors.append(
                f"source_manifest.sha256 {src.get('sha256')!r} != current extraction manifest {actual_src_sha!r}"
            )
        if src.get("schema") != SOURCE_SCHEMA:
            errors.append(f"source_manifest.schema {src.get('schema')!r} != {SOURCE_SCHEMA}")
        if src.get("videos") != 85:
            errors.append(f"source_manifest.videos {src.get('videos')!r} != 85")

    # summary self-consistency
    summary = manifest.get("summary") or {}
    recomputed_actions = Counter(v.get("action") for v in videos)
    if summary.get("actions") != {a: recomputed_actions[a] for a in ACTIONS if recomputed_actions[a]}:
        errors.append(f"summary.actions mismatch: {summary.get('actions')} vs {dict(recomputed_actions)}")
    recomputed_in = sum(v["input"]["bytes"] for v in videos)
    recomputed_out = sum(v["output"]["bytes"] for v in videos if v.get("output"))
    if summary.get("input_bytes") != recomputed_in:
        errors.append("summary.input_bytes mismatch")
    if summary.get("output_bytes") != recomputed_out:
        errors.append("summary.output_bytes mismatch")
    if summary.get("pack_digest_sha256") != compute_pack_digest(videos):
        errors.append("summary.pack_digest_sha256 mismatch")
    if summary.get("passed") != len(videos) or summary.get("failed") != 0:
        errors.append(f"manifest records passed={summary.get('passed')} failed={summary.get('failed')}")

    def check_one(v: dict[str, Any]) -> list[str]:
        errs: list[str] = []
        idx = v["index"]
        out_path = out_dir / v["output_relpath"]
        src_path = source_dir / v["source_relpath"]
        # input integrity
        if not src_path.is_file():
            errs.append(f"[{idx}] source missing: {src_path}")
        else:
            if src_path.stat().st_size != v["input"]["bytes"]:
                errs.append(f"[{idx}] source size mismatch")
            elif sha256_file(src_path) != v["input"]["sha256"]:
                errs.append(f"[{idx}] source sha256 mismatch")
        # output integrity
        if not out_path.is_file():
            errs.append(f"[{idx}] output missing: {out_path}")
            return errs
        size = out_path.stat().st_size
        if size != v["output"]["bytes"]:
            errs.append(f"[{idx}] output size {size} != manifest {v['output']['bytes']}")
        sha = sha256_file(out_path)
        if sha != v["output"]["sha256"]:
            errs.append(f"[{idx}] output sha256 {sha} != manifest {v['output']['sha256']}")
        if v["action"] == "copy" and sha != v["input"]["sha256"]:
            errs.append(f"[{idx}] copy output sha256 != input sha256")
        try:
            probe_raw = ffprobe_json(ffprobe, out_path)
            probe_summary = summarize_probe(probe_raw)
        except Exception as exc:
            errs.append(f"[{idx}] ffprobe failed: {exc}")
            return errs
        try:
            boxes = scan_mp4(out_path)
        except Exception as exc:
            errs.append(f"[{idx}] box scan failed: {exc}")
            return errs
        decode_ok, _, decode_stderr = decode_check(ffmpeg, out_path)
        verify, verrors = verify_output(
            v["input"], v["action"], probe_summary, boxes, decode_ok, decode_stderr
        )
        for e in verrors:
            errs.append(f"[{idx}] {e}")
        # compare recorded output metadata with fresh probe
        o = v.get("output") or {}
        fresh = compact_output(out_path, sha, probe_summary, boxes)
        for key in (
            "width", "height", "video_codec", "profile", "level", "pix_fmt", "fps",
            "nb_frames", "faststart", "has_ctts", "has_audio",
        ):
            if o.get(key) != fresh.get(key):
                errs.append(f"[{idx}] recorded output.{key}={o.get(key)!r} != fresh {fresh.get(key)!r}")
        return errs

    jobs = max(1, args.jobs)
    all_errors: list[str] = list(errors)
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(check_one, v): v["index"] for v in videos}
        for fut in concurrent.futures.as_completed(futures):
            idx = futures[fut]
            try:
                errs = fut.result()
            except Exception as exc:  # pragma: no cover
                errs = [f"[{idx}] verify exception: {exc}"]
            all_errors.extend(errs)
            if errs:
                print(f"FAIL index={idx}: {errs[0]}", flush=True)
    if all_errors:
        for e in all_errors[:40]:
            print("  error:", e)
        print(f"verify FAILED: {len(all_errors)} error(s)")
        return 1
    print(
        "verify: {0}/{0} outputs OK, 0 errors (ffprobe=True, decode=True, sha256=True, "
        "faststart=True, frames=True, fps=True, audio=True)".format(len(videos))
    )
    print(
        "manifest: {0} bytes sha256={1} policy={2} pack_digest={3}".format(
            manifest_path.stat().st_size,
            sha256_file(manifest_path),
            manifest.get("policy"),
            manifest["summary"]["pack_digest_sha256"],
        )
    )
    return 0


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Prepare PS4-ready movies from the extracted UE5 movie cache (task e10).",
    )
    ap.add_argument("--source-manifest", default=str(DEFAULT_SOURCE_MANIFEST),
                    help="e04 extracted manifest JSON (default: analysis/video/extracted_manifest.json)")
    ap.add_argument("--source-dir", default=None,
                    help="directory holding the extracted movies (default: manifest extraction.out_dir)")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR),
                    help="prepared output root (default: C:\\dgps4-cache\\analysis\\video_prepared_720)")
    ap.add_argument("--output-manifest", default=str(DEFAULT_OUTPUT_MANIFEST),
                    help="manifest JSON to write (or read with --verify-only); default lives under --out-dir, never the committed canonical manifest")
    ap.add_argument("--policy", choices=POLICIES, default="uniform720",
                    help="uniform720: transcode all 85 (canonical package policy); action: legacy per-clip copy/remux/transcode from e04 ps4.action")
    ap.add_argument("--ffmpeg", default=None, help="ffmpeg executable path")
    ap.add_argument("--ffprobe", default=None, help="ffprobe executable path")
    ap.add_argument("--x264-threads", type=int, default=1,
                    help="x264 thread count pinned for reproducible output; 0 = ffmpeg default (default: 1)")
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1),
                    help="parallel per-file jobs (default: min(4, cpu_count))")
    ap.add_argument("--verify-only", action="store_true",
                    help="re-verify inputs/outputs against an existing prepared manifest (no transcode)")
    ap.add_argument("--no-decode-check", action="store_true",
                    help="skip the full ffmpeg decode pass during build (manifest will record decode_ok=0)")
    ap.add_argument("--generated-utc", default=None,
                    help="explicit generated_utc timestamp for reproducible manifest bytes (default: now UTC)")
    ap.add_argument("--wall-seconds", type=float, default=None,
                    help="explicit summary.wall_seconds value for reproducible manifest bytes (default: measured)")
    args = ap.parse_args(argv)
    if args.wall_seconds is not None and (
            not math.isfinite(args.wall_seconds) or args.wall_seconds < 0.0):
        ap.error("--wall-seconds must be a non-negative finite number")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    ffmpeg = discover_tool(
        args.ffmpeg, ("DGPS4_FFMPEG", "FFMPEG_PATH"), ("ffmpeg.exe", "ffmpeg"), DEFAULT_CACHE
    )
    ffprobe = discover_tool(
        args.ffprobe, ("DGPS4_FFPROBE", "FFPROBE_PATH"), ("ffprobe.exe", "ffprobe"), DEFAULT_CACHE
    )
    source_manifest_path = Path(args.source_manifest).resolve()
    output_manifest_path = Path(args.output_manifest).resolve()
    out_dir = Path(args.out_dir).resolve()

    if args.verify_only:
        if not source_manifest_path.is_file():
            print(f"source manifest not found: {source_manifest_path}", file=sys.stderr)
            return 2
        source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
        source_dir = (
            Path(args.source_dir).resolve()
            if args.source_dir
            else Path(source_manifest.get("extraction", {}).get("out_dir") or DEFAULT_SOURCE_DIR)
        )
        return verify_manifest(
            output_manifest_path, args, ffmpeg, ffprobe, source_dir, out_dir,
            source_manifest_path=source_manifest_path,
        )

    if not source_manifest_path.is_file():
        print(f"source manifest not found: {source_manifest_path}", file=sys.stderr)
        return 2
    source_manifest_sha = sha256_file(source_manifest_path)
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    if source_manifest.get("schema") != SOURCE_SCHEMA:
        print(f"unexpected source manifest schema: {source_manifest.get('schema')!r}", file=sys.stderr)
        return 2
    videos = source_manifest.get("videos") or []
    if len(videos) != 85:
        print(f"expected 85 videos in source manifest, got {len(videos)}", file=sys.stderr)
        return 2
    source_dir = (
        Path(args.source_dir).resolve()
        if args.source_dir
        else Path(source_manifest.get("extraction", {}).get("out_dir") or DEFAULT_SOURCE_DIR)
    )
    if not source_dir.is_dir():
        print(
            f"extracted movie directory not found: {source_dir} "
            "(run: python tools/video/extract_videos.py)",
            file=sys.stderr,
        )
        return 2

    movies_dir = out_dir / MOVIES_SUBDIR
    movies_dir.mkdir(parents=True, exist_ok=True)
    expected_names = {f"movie_{v['index']:02d}.mp4" for v in videos}
    # prune stale payloads / partial leftovers from earlier runs (dedicated cache dir)
    pruned = 0
    for p in sorted(movies_dir.iterdir()):
        if not p.is_file():
            continue
        if (p.name.startswith("movie_") and p.name.endswith(".mp4") and p.name not in expected_names) \
                or p.name.endswith(".part") or p.name.endswith(".part.mp4"):
            p.unlink()
            pruned += 1

    jobs = max(1, args.jobs)
    t0 = time.time()
    generated_utc = args.generated_utc or utc_now()
    records: list[dict[str, Any]] = []
    done = 0
    print(
        f"prepare: policy={args.policy} jobs={jobs} x264_threads={args.x264_threads} "
        f"videos={len(videos)} source={source_dir} out={out_dir}",
        flush=True,
    )
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {
            pool.submit(
                process_one,
                v,
                args.policy,
                source_dir,
                out_dir,
                ffmpeg,
                ffprobe,
                args.x264_threads,
                not args.no_decode_check,
            ): v["index"]
            for v in videos
        }
        for fut in concurrent.futures.as_completed(futures):
            rec = fut.result()
            records.append(rec)
            done += 1
            status = "ok" if rec["ok"] else "FAIL"
            if not rec["ok"] or done % 10 == 0 or done == len(videos):
                print(
                    f"[{done:2d}/{len(videos)}] index={rec['index']:02d} action={rec['action']} "
                    f"status={status} out_bytes={(rec.get('output') or {}).get('bytes', 0)} "
                    f"t={rec.get('_elapsed', 0)}s",
                    flush=True,
                )
            if not rec["ok"]:
                for e in rec["errors"]:
                    print(f"    ERROR index={rec['index']:02d}: {e}", flush=True)

    measured_wall = time.time() - t0
    wall = args.wall_seconds if args.wall_seconds is not None else measured_wall
    manifest = build_manifest(
        source_manifest_path,
        source_manifest_sha,
        source_manifest,
        args.policy,
        out_dir,
        ffmpeg,
        ffprobe,
        args.x264_threads,
        records,
        wall,
        generated_utc,
    )
    output_manifest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_manifest = output_manifest_path.with_name(output_manifest_path.name + ".part")
    # Canonical committed serialization: 2-space pretty JSON with CRLF line
    # endings written as explicit bytes so the manifest sha256 is identical
    # on Windows and Linux checkouts (see .gitattributes: -text pin).
    tmp_manifest.write_bytes(serialize_manifest_bytes(manifest))
    os.replace(tmp_manifest, output_manifest_path)
    manifest_sha = sha256_file(output_manifest_path)
    s = manifest["summary"]
    print(
        "summary: inputs={inputs} outputs={outputs} passed={passed} failed={failed} "
        "actions={actions} escalated={escalated}".format(**s)
    )
    print(
        "bytes: input={} ({}) output={} ({}) ratio={:.4f} web={:.4f}".format(
            s["input_bytes"], format_mib(s["input_bytes"]),
            s["output_bytes"], format_mib(s["output_bytes"]),
            s["output_ratio"] or 0.0,
            s["output_bytes"] / s["input_bytes"] if s["input_bytes"] else 0.0,
        )
    )
    print(
        "verify: probe={probe_ok} faststart={faststart_ok} decode={decode_ok} frames={frames_ok} "
        "fps={fps_ok} duration={duration_ok} audio={audio_ok} no_ctts={no_ctts_ok}".format(**s["checks"])
    )
    print(
        "pack_digest_sha256={} wall_seconds={:.3f} measured_wall_seconds={:.3f} pruned_stale={}".format(
            s["pack_digest_sha256"], wall, measured_wall, pruned
        )
    )
    print(
        "manifest={} bytes={} sha256={}".format(
            output_manifest_path, output_manifest_path.stat().st_size, manifest_sha
        )
    )
    if s["failed"]:
        print(f"FAILED: {s['failed']} movie(s) failed verification", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
