#!/usr/bin/env python3
"""Build, harden and verify the PS4 prepared movie pack and emit its video fragment (task x10).

Workflow
--------
1. Optionally invoke the e10 host pipeline (``tools/ps4/prepare_movies.py``)
   with the selected policy (``uniform720`` by default, matching the canonical
   PS4 package manifest 370f53cf...; ``action`` is the legacy alternative)
   to produce all 85 MP4s under ``<out-dir>/movies/movie_XX.mp4`` and rewrite
   ``analysis/video/prepared_movies_manifest.json`` (2-space pretty JSON with
   CRLF line endings pinned in .gitattributes).
2. Independently validate the prepared manifest (schema, policy, source
   manifest hash, tool hashes, action counts, summary totals and pack digest).
3. Independently re-verify every output payload: input file integrity against
   the e04 extraction manifest, output size/SHA-256, fresh ffprobe metadata,
   independent ISO-BMFF box scan (faststart, ``ctts`` per action), recipe
   envelope rules and a full strict FFmpeg decode
   (``ffmpeg -v error -xerror -nostdin -i out -f null -``).
4. Emit a ``dg.asset-fragment/1`` video fragment at
   ``analysis/video/video_fragment.json`` with 85 loose ``video/movie_XX.mp4``
   entries (real ``meta`` fields, sha256/raw_size self-checks, sources relative
   to ``source_root`` so ``build_manifest.py --source-root DIR`` can override
   the payload location on another machine). The single canonical PS4 layout
   maps bundle asset path ``video/movie_XX.mp4`` to ``/app0/movies/movie_XX.mp4``
   (no duplicate ``/app0/assets/video`` copy).

Movie payloads live only in the cache directory and are never committed.
Only the Python standard library plus host ``ffmpeg``/``ffprobe`` are needed.

Usage
-----
    python tools/ps4/build_movie_pack.py
    python tools/ps4/build_movie_pack.py --verify-only
    python tools/ps4/build_movie_pack.py --skip-prepare
    python tools/ps4/build_movie_pack.py --policy action \\
        --out-dir C:/dgps4-cache/analysis/video_prepared \\
        --manifest C:/Users/.../prepared_movies_action_manifest.json \\
        --fragment C:/Users/.../video_fragment_action.json
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as _dt
import hashlib
import json
import os
import re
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
# Constants / defaults
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE = Path(os.environ.get("DGPS4_CACHE", r"C:\dgps4-cache"))
DEFAULT_SOURCE_MANIFEST = REPO_ROOT / "analysis" / "video" / "extracted_manifest.json"
DEFAULT_PREPARED_MANIFEST = REPO_ROOT / "analysis" / "video" / "prepared_movies_manifest.json"
DEFAULT_FRAGMENT = REPO_ROOT / "analysis" / "video" / "video_fragment.json"
DEFAULT_SOURCE_DIR = DEFAULT_CACHE / "analysis" / "video"
DEFAULT_OUT_DIR = DEFAULT_CACHE / "analysis" / "video_prepared_720"
PREPARE_SCRIPT = Path(__file__).resolve().parent / "prepare_movies.py"

SOURCE_SCHEMA = "dgps4.video-extraction.v1"
PREPARED_SCHEMA = "dgps4.prepared-movies.v1"
FRAGMENT_SCHEMA = "dg.asset-fragment/1"
FRAGMENT_PRODUCER = "x10-video/1.0"
EXPECTED_VIDEOS = 85
VIDEO_SUBDIR = "movies"
FRAGMENT_PATH_PREFIX = "video"
FRAGMENT_PRIORITY = 128
FRAGMENT_ALIGN = 4096
POLICIES = ("action", "uniform720")
EXPECTED_ACTION_COUNTS = {
    "action": {"copy": 18, "remux_faststart": 1, "transcode": 66},
    "uniform720": {"transcode": 85},
}

# PS4 H.264/AAC envelope (docs/ps4/video_playback.md, e04/e10).
MAX_WIDTH = 1920
MAX_HEIGHT = 1080
MAX_LEVEL = 42
ALLOWED_PROFILES = ("Main", "High")
TARGET_W = 1280
TARGET_H = 720
TARGET_PROFILE = "High"
TARGET_LEVEL = 40
ALLOWED_ACTIONS = ("copy", "remux_faststart", "transcode")

PACK_DIGEST_RECIPE = (
    "sha256 over ASCII lines 'index\\taction\\tinput_sha256\\toutput_sha256\\toutput_bytes\\n' "
    "for index 0..84 in ascending order"
)

PATH_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
RESERVED_DOS_NAMES = {
    "con", "prn", "aux", "nul",
    *{f"com{i}" for i in range(1, 10)},
    *{f"lpt{i}" for i in range(1, 10)},
}
FRAGMENT_TOP_KEYS = {"schema", "producer", "source_root", "generated_utc", "notes", "entries"}
FRAGMENT_ENTRY_KEYS = {
    "path", "type", "format", "source", "residency", "priority", "meta",
    "align", "codec", "storage", "gpu_direct", "chunk_size", "deps",
    "sha256", "raw_size", "note",
}
VIDEO_META_REQUIRED = ("container", "video_codec", "width", "height", "duration_ms")
VIDEO_META_OPTIONAL = ("fps", "has_audio", "audio_codec")

# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------


def sha256_file(path: Path, chunk: int = 4 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def round6(value: Any) -> float | None:
    if value is None:
        return None
    return round(float(value), 6)


def parse_fraction(text: str | None) -> Fraction | None:
    if not text:
        return None
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None


def format_mib(n: int) -> str:
    return f"{n / (1024.0 * 1024.0):.2f} MiB"


def path_problem(path: str) -> str | None:
    """Return a reason when ``path`` violates canonical idpath rules, else None."""
    if not isinstance(path, str) or not path:
        return "path must be a non-empty string"
    if len(path) < 3:
        return "path shorter than 3 chars"
    if len(path) > 120:
        return "path longer than 120 chars"
    if not PATH_RE.match(path):
        return "path must be lowercase ASCII [a-z0-9._-] segments separated by '/'"
    for seg in path.split("/"):
        if len(seg) > 64:
            return f"path segment {seg!r} longer than 64 chars"
        if seg.endswith("."):
            return f"path segment {seg!r} ends with '.'"
        stem = seg.split(".", 1)[0]
        if stem in RESERVED_DOS_NAMES:
            return f"path segment {seg!r} uses reserved DOS device name {stem!r}"
    return None


def discover_tool(
    explicit: str | None,
    env_names: tuple[str, ...],
    exe_names: tuple[str, ...],
    cache_root: Path,
) -> str | None:
    """Find ffmpeg/ffprobe: flag, env, PATH, then <cache>/tools/ffmpeg/**. Returns None if absent."""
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
            stem = Path(name).stem
            for candidate in sorted(tools_dir.rglob(stem)):
                if candidate.is_file() and os.access(candidate, os.X_OK):
                    return str(candidate.resolve())
    return None


# ---------------------------------------------------------------------------
# Independent ISO-BMFF box scanner
# ---------------------------------------------------------------------------


def _iter_child_boxes(data: bytes, start: int, end: int):
    off = start
    while off < end:
        if off + 8 > end:
            raise ValueError(f"truncated box header at {off} (limit {end})")
        size, typ = struct.unpack_from(">I4s", data, off)
        hlen = 8
        if size == 1:
            if off + 16 > end:
                raise ValueError(f"truncated extended box header at {off}")
            size = struct.unpack_from(">Q", data, off + 8)[0]
            hlen = 16
        elif size == 0:
            size = end - off
        if size < hlen or off + size > end:
            raise ValueError(f"invalid box {typ!r} size {size} at {off} (limit {end})")
        yield typ, off + hlen, off + size
        off += size
    if off != end:
        raise ValueError(f"trailing {end - off} bytes after child boxes")


def _find_child(data: bytes, start: int, end: int, typ: bytes):
    for btyp, pstart, pend in _iter_child_boxes(data, start, end):
        if btyp == typ:
            return pstart, pend
    return None


def _inspect_moov(moov: bytes) -> dict[str, Any]:
    result: dict[str, Any] = {
        "has_ctts": False,
        "video_has_ctts": False,
        "video_tracks": 0,
        "audio_tracks": 0,
        "video_sync_samples": None,
    }
    for typ, pstart, pend in _iter_child_boxes(moov, 0, len(moov)):
        if typ != b"trak":
            continue
        mdia = _find_child(moov, pstart, pend, b"mdia")
        if not mdia:
            continue
        hdlr = _find_child(moov, mdia[0], mdia[1], b"hdlr")
        handler = ""
        if hdlr and hdlr[1] - hdlr[0] >= 12:
            handler = moov[hdlr[0] + 8 : hdlr[0] + 12].decode("latin-1")
        minf = _find_child(moov, mdia[0], mdia[1], b"minf")
        stbl = _find_child(moov, minf[0], minf[1], b"stbl") if minf else None
        if not stbl:
            continue
        has_ctts = _find_child(moov, stbl[0], stbl[1], b"ctts") is not None
        if has_ctts:
            result["has_ctts"] = True
        if handler == "vide":
            result["video_tracks"] += 1
            if has_ctts:
                result["video_has_ctts"] = True
            if result["video_sync_samples"] is None:
                stss = _find_child(moov, stbl[0], stbl[1], b"stss")
                if stss and stss[1] - stss[0] >= 8:
                    result["video_sync_samples"] = struct.unpack_from(
                        ">I", moov, stss[0] + 4
                    )[0]
        elif handler == "soun":
            result["audio_tracks"] += 1
    return result


def scan_mp4_layout(path: Path) -> dict[str, Any]:
    """Stream top-level boxes; parse only ``moov`` to detect faststart and ``ctts``."""
    size = path.stat().st_size
    top: list[dict[str, Any]] = []
    moov_facts: dict[str, Any] | None = None
    error: str | None = None
    with path.open("rb") as fh:
        off = 0
        while off < size:
            if off + 8 > size:
                error = f"trailing {size - off} bytes after last top-level box"
                break
            fh.seek(off)
            hdr = fh.read(16)
            bsize, typ = struct.unpack_from(">I4s", hdr, 0)
            hlen = 8
            if bsize == 1:
                if len(hdr) < 16:
                    error = f"short extended box header at {off}"
                    break
                bsize = struct.unpack_from(">Q", hdr, 8)[0]
                hlen = 16
            elif bsize == 0:
                bsize = size - off
            if bsize < hlen or off + bsize > size:
                error = f"invalid top-level box {typ!r} size {bsize} at {off} (file {size})"
                break
            top.append({"type": typ.decode("latin-1"), "offset": off, "size": bsize})
            if typ == b"moov" and moov_facts is None:
                fh.seek(off + hlen)
                moov_bytes = fh.read(bsize - hlen)
                if len(moov_bytes) != bsize - hlen:
                    error = f"short moov read at {off}"
                    break
                try:
                    moov_facts = _inspect_moov(moov_bytes)
                except ValueError as exc:
                    error = f"moov parse error: {exc}"
                    break
            off += bsize

    types = [b["type"] for b in top]
    has_moov = "moov" in types
    has_mdat = "mdat" in types
    faststart = bool(
        has_moov and has_mdat and types.index("moov") < types.index("mdat")
    )
    facts = moov_facts or {}
    return {
        "top_level_boxes": types,
        "has_moov": has_moov,
        "has_mdat": has_mdat,
        "faststart": faststart,
        "has_ctts": bool(facts.get("has_ctts")),
        "video_has_ctts": bool(facts.get("video_has_ctts")),
        "video_tracks": facts.get("video_tracks"),
        "audio_tracks": facts.get("audio_tracks"),
        "video_sync_samples": facts.get("video_sync_samples"),
        "error": error,
    }


# ---------------------------------------------------------------------------
# ffprobe / ffmpeg helpers
# ---------------------------------------------------------------------------


def ffprobe_raw(ffprobe: str, path: Path, timeout: int = 120) -> dict[str, Any]:
    cmd = [
        ffprobe, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]
    proc = subprocess.run(
        cmd, capture_output=True, text=True, timeout=timeout,
        encoding="utf-8", errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"ffprobe failed rc={proc.returncode}: {(proc.stderr or '').strip()[:400]}"
        )
    return json.loads(proc.stdout)


def summarize_probe(probe: dict[str, Any]) -> dict[str, Any]:
    streams = probe.get("streams") or []
    fmt = probe.get("format") or {}
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    summary: dict[str, Any] = {
        "format_name": fmt.get("format_name"),
        "size": to_int(fmt.get("size")),
        "bit_rate": to_int(fmt.get("bit_rate")),
        "video_stream_count": len(video_streams),
        "audio_stream_count": len(audio_streams),
        "other_stream_count": len(streams) - len(video_streams) - len(audio_streams),
    }
    if video_streams:
        v = video_streams[0]
        summary["video"] = {
            "codec": v.get("codec_name"),
            "profile": v.get("profile"),
            "level": to_int(v.get("level")),
            "width": to_int(v.get("width")),
            "height": to_int(v.get("height")),
            "pix_fmt": v.get("pix_fmt"),
            "field_order": v.get("field_order"),
            "fps": v.get("avg_frame_rate"),
            "nb_frames": to_int(v.get("nb_frames")),
            "duration": round6(to_float(v.get("duration"))),
            "bit_rate": to_int(v.get("bit_rate")),
        }
    if audio_streams:
        a = audio_streams[0]
        summary["audio"] = {
            "codec": a.get("codec_name"),
            "profile": a.get("profile"),
            "sample_rate": to_int(a.get("sample_rate")),
            "channels": to_int(a.get("channels")),
            "duration": round6(to_float(a.get("duration"))),
            "bit_rate": to_int(a.get("bit_rate")),
        }
    return summary


def decode_strict(ffmpeg: str, path: Path, timeout: int = 600) -> tuple[bool, int, str]:
    """Full strict decode of every stream to the null muxer."""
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
# Pack digest
# ---------------------------------------------------------------------------


def compute_pack_digest(videos: list[dict[str, Any]]) -> str:
    lines = []
    for rec in sorted(videos, key=lambda r: r["index"]):
        out = rec.get("output") or {}
        lines.append(
            "{}\t{}\t{}\t{}\t{}\n".format(
                rec["index"],
                rec["action"],
                (rec.get("input") or {}).get("sha256", ""),
                out.get("sha256", ""),
                out.get("bytes", 0),
            )
        )
    return sha256_text("".join(lines))


# ---------------------------------------------------------------------------
# Prepared manifest validation
# ---------------------------------------------------------------------------


def validate_prepared_manifest(
    manifest: dict[str, Any],
    source_manifest_path: Path,
    policy: str,
    ffmpeg: str,
    ffprobe: str,
    out_dir: Path,
    *,
    manifest_path: Path | None = None,
) -> list[str]:
    errs: list[str] = []
    if manifest.get("schema") != PREPARED_SCHEMA:
        errs.append(f"prepared schema {manifest.get('schema')!r} != {PREPARED_SCHEMA}")
    if manifest.get("policy") != policy:
        errs.append(f"prepared policy {manifest.get('policy')!r} != requested {policy!r}")
    output_meta = manifest.get("output")
    if not isinstance(output_meta, dict):
        errs.append("prepared output metadata missing")
    else:
        out_dir_label = output_meta.get("out_dir")
        if not isinstance(out_dir_label, str) or not out_dir_label or "\\" in out_dir_label:
            errs.append(
                f"output.out_dir {out_dir_label!r} must be a non-empty POSIX-style path label"
            )

    src = manifest.get("source_manifest") or {}
    actual_src_sha = sha256_file(source_manifest_path) if source_manifest_path.is_file() else ""
    if src.get("sha256") != actual_src_sha:
        errs.append(
            f"source_manifest.sha256 {src.get('sha256')!r} != current extraction manifest "
            f"{actual_src_sha!r}"
        )
    if src.get("schema") != SOURCE_SCHEMA:
        errs.append(f"source_manifest.schema {src.get('schema')!r} != {SOURCE_SCHEMA}")
    if src.get("videos") != EXPECTED_VIDEOS:
        errs.append(f"source_manifest.videos {src.get('videos')!r} != {EXPECTED_VIDEOS}")

    tools = manifest.get("tools") or {}
    for name, path, key in (
        ("ffmpeg", ffmpeg, "ffmpeg_sha256"),
        ("ffprobe", ffprobe, "ffprobe_sha256"),
    ):
        actual = sha256_file(Path(path))
        if tools.get(key) != actual:
            errs.append(f"tools.{key} {tools.get(key)!r} != current {name} binary {actual}")
    if tools.get("x264_threads") != 1:
        errs.append(f"tools.x264_threads {tools.get('x264_threads')!r} != 1 (reproducibility pin)")

    videos = manifest.get("videos")
    if not isinstance(videos, list) or len(videos) != EXPECTED_VIDEOS:
        errs.append(f"expected {EXPECTED_VIDEOS} video entries, got {len(videos) if isinstance(videos, list) else type(videos).__name__}")
        return errs
    indices = [v.get("index") for v in videos]
    if indices != list(range(EXPECTED_VIDEOS)):
        errs.append("video indices are not contiguous 0..84 in order")
    for i, rec in enumerate(videos):
        if rec.get("index") != i:
            errs.append(f"videos[{i}].index {rec.get('index')!r} != {i}")
        if rec.get("action") not in ALLOWED_ACTIONS:
            errs.append(f"videos[{i}].action {rec.get('action')!r} invalid")
            continue
        if rec.get("output_relpath") != f"{VIDEO_SUBDIR}/movie_{i:02d}.mp4":
            errs.append(f"videos[{i}].output_relpath {rec.get('output_relpath')!r} not canonical")
        if rec.get("app0_path") != f"/app0/movies/movie_{i:02d}.mp4":
            errs.append(f"videos[{i}].app0_path {rec.get('app0_path')!r} not canonical")
        out = rec.get("output")
        if not isinstance(out, dict):
            errs.append(f"videos[{i}] missing output record")
            continue
        for key in ("bytes", "sha256", "width", "height", "video_codec", "profile",
                    "level", "pix_fmt", "fps", "nb_frames", "duration", "faststart",
                    "has_ctts", "has_audio"):
            if key not in out:
                errs.append(f"videos[{i}].output missing {key!r}")
        if not SHA256_RE.match(str(out.get("sha256", ""))):
            errs.append(f"videos[{i}].output.sha256 invalid")
        if not isinstance(out.get("bytes"), int) or out.get("bytes", 0) <= 0:
            errs.append(f"videos[{i}].output.bytes invalid")
        if policy == "uniform720":
            if rec.get("action") != "transcode":
                errs.append(f"videos[{i}].action {rec.get('action')!r} != 'transcode' for uniform720")
            if (out.get("width"), out.get("height")) != (1280, 720):
                errs.append(
                    f"videos[{i}].output resolution {out.get('width')}x{out.get('height')} != 1280x720 for uniform720"
                )
            if (out.get("profile"), out.get("level")) != ("High", 40):
                errs.append(
                    f"videos[{i}].output profile {out.get('profile')}@L{out.get('level')} != High@L40 for uniform720"
                )

    summary = manifest.get("summary") or {}
    actions = Counter(v.get("action") for v in videos)
    expected_actions = EXPECTED_ACTION_COUNTS[policy]
    if dict(actions) != expected_actions:
        errs.append(f"summary actions {dict(actions)} != expected {expected_actions}")
    if summary.get("actions") != expected_actions:
        errs.append(f"summary.actions {summary.get('actions')!r} != {expected_actions}")
    for key, expected in (("inputs", 85), ("outputs", 85), ("passed", 85), ("failed", 0)):
        if summary.get(key) != expected:
            errs.append(f"summary.{key} {summary.get(key)!r} != {expected}")
    # Runtime validatePreparedMovieManifest (src/runtime/video_manifest.cpp)
    # rejects any prepared manifest with summary.escalated != 0.
    if summary.get("escalated") != 0:
        errs.append(f"summary.escalated {summary.get('escalated')!r} != 0")
    recipe = manifest.get("recipe")
    if not isinstance(recipe, dict):
        errs.append("prepared recipe missing")
    elif policy == "uniform720":
        for key in ("uniform720_escalated_contract", "regenerated_from"):
            val = recipe.get(key)
            if not isinstance(val, str) or not val.strip():
                errs.append(f"recipe.{key} missing/empty for uniform720 policy")
    in_bytes = sum(int(v.get("input", {}).get("bytes", 0)) for v in videos)
    out_bytes = sum(int((v.get("output") or {}).get("bytes", 0)) for v in videos)
    if summary.get("input_bytes") != in_bytes:
        errs.append(f"summary.input_bytes {summary.get('input_bytes')!r} != {in_bytes}")
    if summary.get("output_bytes") != out_bytes:
        errs.append(f"summary.output_bytes {summary.get('output_bytes')!r} != {out_bytes}")
    digest = compute_pack_digest(videos)
    if summary.get("pack_digest_sha256") != digest:
        errs.append(
            f"summary.pack_digest_sha256 {summary.get('pack_digest_sha256')!r} != recomputed {digest}"
        )
    resolutions = Counter(
        f"{(v.get('output') or {}).get('width')}x{(v.get('output') or {}).get('height')}"
        for v in videos if v.get("output")
    )
    if summary.get("output_resolutions") != dict(sorted(resolutions.items())):
        errs.append(
            f"summary.output_resolutions {summary.get('output_resolutions')!r} != {dict(sorted(resolutions.items()))}"
        )
    profiles = Counter(
        f"{(v.get('output') or {}).get('profile')}@L{int((v.get('output') or {}).get('level', 0)) / 10:.1f}"
        for v in videos if v.get("output")
    )
    if summary.get("output_video_profiles") != dict(sorted(profiles.items())):
        errs.append(
            f"summary.output_video_profiles {summary.get('output_video_profiles')!r} != {dict(sorted(profiles.items()))}"
        )
    if policy == "uniform720":
        if dict(sorted(resolutions.items())) != {"1280x720": 85}:
            errs.append(
                f"uniform720 resolutions {dict(sorted(resolutions.items()))} != {{'1280x720': 85}}"
            )
        if dict(sorted(profiles.items())) != {"High@L4.0": 85}:
            errs.append(
                f"uniform720 profiles {dict(sorted(profiles.items()))} != {{'High@L4.0': 85}}"
            )
    checks = summary.get("checks") or {}
    for key in ("probe_ok", "faststart_ok", "decode_ok", "frames_ok", "fps_ok",
                "duration_ok", "audio_ok"):
        if checks.get(key) != 85:
            errs.append(f"summary.checks.{key} {checks.get(key)!r} != 85")
    expected_no_ctts = 66 if policy == "action" else 85
    if checks.get("no_ctts_ok") != expected_no_ctts:
        errs.append(f"summary.checks.no_ctts_ok {checks.get('no_ctts_ok')!r} != {expected_no_ctts}")

    movies_dir = out_dir / VIDEO_SUBDIR
    if movies_dir.is_dir():
        expected_names = {f"movie_{i:02d}.mp4" for i in range(EXPECTED_VIDEOS)}
        actual_names = {p.name for p in movies_dir.iterdir() if p.is_file()}
        extra_names = set(actual_names - expected_names)
        # The canonical staged single /app0/movies layout places one copy of
        # the prepared manifest at movies/prepared_movies_manifest.json. Allow
        # it only when it is byte-identical to the manifest being validated.
        companion_name = "prepared_movies_manifest.json"
        if companion_name in extra_names:
            companion = movies_dir / companion_name
            identical = False
            if manifest_path is not None:
                try:
                    identical = (
                        sha256_file(companion) == sha256_file(Path(manifest_path))
                        if Path(manifest_path).is_file()
                        else False
                    )
                except OSError:
                    identical = False
            if identical:
                extra_names.discard(companion_name)
            else:
                errs.append(
                    f"{companion_name} in {movies_dir} does not match prepared manifest "
                    f"{manifest_path} (must be byte-identical or absent)"
                )
        extra = sorted(extra_names)
        if extra:
            errs.append(f"unexpected files in {movies_dir}: {extra[:10]}")
        stray_dirs = sorted(p.name for p in movies_dir.iterdir() if p.is_dir())
        if stray_dirs:
            errs.append(f"unexpected directories in {movies_dir}: {stray_dirs[:10]}")
    else:
        errs.append(f"movies directory missing: {movies_dir}")
    return errs


# ---------------------------------------------------------------------------
# Independent per-output verification
# ---------------------------------------------------------------------------


def verify_one(
    record: dict[str, Any],
    source_dir: Path,
    out_dir: Path,
    ffmpeg: str,
    ffprobe: str,
    *,
    check_decode: bool = True,
    check_input: bool = True,
) -> tuple[list[str], dict[str, Any]]:
    errs: list[str] = []
    checks: dict[str, bool] = {}

    def tag(ok: bool, key: str, msg: str) -> bool:
        if not ok:
            errs.append(msg)
        checks[key] = checks.get(key, True) and bool(ok)
        return bool(ok)

    idx = record.get("index")
    facts: dict[str, Any] = {"index": idx}
    try:
        inp = record["input"]
        out = record["output"]
        action = record["action"]
        out_rel = record["output_relpath"]
        src_rel = record["source_relpath"]
    except KeyError as exc:
        return [f"record missing field {exc}"], {"index": idx, "checks": checks}

    src_path = source_dir / src_rel
    out_path = out_dir / out_rel

    # --- input integrity ---
    input_ok = True
    if check_input:
        if not src_path.is_file():
            input_ok = False
            errs.append(f"input missing: {src_path}")
        else:
            sz = src_path.stat().st_size
            if sz != inp.get("bytes"):
                input_ok = False
                errs.append(f"input size {sz} != recorded {inp.get('bytes')}")
            elif sha256_file(src_path) != inp.get("sha256"):
                input_ok = False
                errs.append("input sha256 != recorded")
    checks["input"] = input_ok

    # --- output exists / size / sha256 ---
    if not out_path.is_file():
        errs.append(f"output missing: {out_path}")
        checks.update(size=False, sha256=False)
        return errs, {"index": idx, "checks": checks}
    size = out_path.stat().st_size
    sha = sha256_file(out_path)
    facts["bytes"] = size
    facts["sha256"] = sha
    size_ok = tag(size == out.get("bytes") and size > 0, "size",
                  f"output size {size} != recorded {out.get('bytes')}")
    sha_ok = tag(sha == out.get("sha256"), "sha256",
                 f"output sha256 {sha} != recorded {out.get('sha256')}")
    if action == "copy":
        sha_ok = tag(sha == inp.get("sha256"), "sha256",
                     "copy output sha256 != input sha256") and sha_ok

    # --- ISO-BMFF box layout ---
    try:
        boxes = scan_mp4_layout(out_path)
        box_err = boxes.get("error")
    except Exception as exc:  # pragma: no cover - defensive
        boxes = None
        box_err = f"box scan exception: {exc}"
    if box_err:
        errs.append(f"box scan: {box_err}")
    faststart_ok = bool(boxes and boxes.get("faststart") and not box_err and boxes.get("has_moov") and boxes.get("has_mdat"))
    tag(faststart_ok, "faststart", f"not faststart / missing moov|mdat: {boxes.get('top_level_boxes') if boxes else None}")

    # --- fresh ffprobe ---
    summary: dict[str, Any] | None = None
    probe_ok = True
    try:
        summary = summarize_probe(ffprobe_raw(ffprobe, out_path))
    except Exception as exc:
        probe_ok = False
        errs.append(f"ffprobe failed: {exc}")
    tag(probe_ok, "probe", "ffprobe did not return metadata")

    ctts_ok = False
    frames_ok = fps_ok = duration_ok = audio_ok = meta_ok = False
    if summary is not None and boxes is not None:
        meta_ok = True

        def meta_check(cond: bool, msg: str) -> None:
            nonlocal meta_ok
            if not cond:
                meta_ok = False
                errs.append(msg)

        fmt_name = summary.get("format_name") or ""
        meta_check("mp4" in fmt_name, f"container format {fmt_name!r} != mp4")
        if summary.get("size") is not None:
            meta_check(summary["size"] == size, f"ffprobe size {summary['size']} != file size {size}")
        meta_check(summary.get("video_stream_count") == 1,
                   f"expected 1 video stream, got {summary.get('video_stream_count')}")
        meta_check(summary.get("other_stream_count") == 0,
                   f"unexpected non-audio/video streams: {summary.get('other_stream_count')}")

        v = summary.get("video")
        a = summary.get("audio")
        if v is None:
            meta_check(False, "no video stream in ffprobe output")
        else:
            fresh: dict[str, Any] = {
                "width": v["width"],
                "height": v["height"],
                "video_codec": v["codec"],
                "profile": v["profile"],
                "level": v["level"],
                "pix_fmt": v["pix_fmt"],
                "fps": v["fps"],
                "nb_frames": v["nb_frames"],
                "duration": v["duration"],
                "video_bit_rate": v["bit_rate"],
                "faststart": bool(boxes.get("faststart")),
                "has_ctts": bool(boxes.get("has_ctts")),
                "top_level_boxes": boxes.get("top_level_boxes"),
                "sync_samples": boxes.get("video_sync_samples"),
                "has_audio": a is not None,
            }
            if a is not None:
                fresh.update({
                    "audio_codec": a["codec"],
                    "audio_profile": a["profile"],
                    "audio_sample_rate": a["sample_rate"],
                    "audio_channels": a["channels"],
                    "audio_duration": a["duration"],
                    "audio_bit_rate": a["bit_rate"],
                })
            for key, val in fresh.items():
                if key not in out:
                    continue
                if key in ("duration", "audio_duration"):
                    same = (val is None and out[key] is None) or (
                        val is not None and out[key] is not None
                        and abs(float(val) - float(out[key])) <= 1e-6
                    )
                else:
                    same = out[key] == val
                if not same:
                    meta_check(False, f"recorded output.{key}={out[key]!r} != fresh {val!r}")
            for key in ("audio_codec", "audio_profile", "audio_sample_rate",
                        "audio_channels", "audio_duration", "audio_bit_rate"):
                if key in out and key not in fresh:
                    meta_check(False, f"recorded output.{key} present but no audio stream")
            if a is not None and out.get("has_audio") is False:
                meta_check(False, "recorded has_audio=false but audio stream present")

            # PS4 envelope / recipe rules
            meta_check(v["codec"] == "h264", f"video codec {v['codec']!r} != h264")
            meta_check(v["profile"] in ALLOWED_PROFILES,
                       f"video profile {v['profile']!r} not in {ALLOWED_PROFILES}")
            meta_check(v["pix_fmt"] == "yuv420p", f"pix_fmt {v['pix_fmt']!r} != yuv420p")
            meta_check(v["field_order"] in (None, "progressive"),
                       f"field_order {v['field_order']!r} != progressive")
            meta_check(v["level"] is not None and v["level"] <= MAX_LEVEL,
                       f"H.264 level {v['level']} exceeds {MAX_LEVEL}")
            if action == "transcode":
                meta_check((v["width"], v["height"]) == (TARGET_W, TARGET_H),
                           f"transcode output {v['width']}x{v['height']} != {TARGET_W}x{TARGET_H}")
                meta_check(v["profile"] == TARGET_PROFILE,
                           f"transcode profile {v['profile']!r} != {TARGET_PROFILE}")
                meta_check(v["level"] is not None and v["level"] <= TARGET_LEVEL,
                           f"transcode level {v['level']} exceeds {TARGET_LEVEL}")
                ctts_ok = bool(boxes.get("has_ctts") is False and boxes.get("video_has_ctts") is False)
                if not ctts_ok:
                    errs.append("transcode output has ctts (B-frames), expected no ctts")
            else:
                meta_check((v["width"], v["height"]) == (inp.get("width"), inp.get("height")),
                           f"{action} output {v['width']}x{v['height']} != source "
                           f"{inp.get('width')}x{inp.get('height')}")
                meta_check(v["profile"] == inp.get("profile") and v["level"] == inp.get("level"),
                           f"{action} output profile@level {v['profile']}@{v['level']} != "
                           f"source {inp.get('profile')}@{inp.get('level')}")
                meta_check(v["width"] <= MAX_WIDTH and v["height"] <= MAX_HEIGHT,
                           f"{action} output resolution {v['width']}x{v['height']} exceeds 1080p")
                ctts_ok = bool(boxes.get("has_ctts")) == bool(out.get("has_ctts"))
                if not ctts_ok:
                    errs.append(f"ctts presence {bool(boxes.get('has_ctts'))} != recorded {bool(out.get('has_ctts'))}")

            # frames / fps / duration vs source
            frames_ok = v["nb_frames"] == inp.get("nb_frames") and v["nb_frames"] == out.get("nb_frames")
            if not frames_ok:
                errs.append(
                    f"frame count {v['nb_frames']} != source {inp.get('nb_frames')} / recorded {out.get('nb_frames')}"
                )
            src_fps = parse_fraction(inp.get("fps"))
            out_fps = parse_fraction(v.get("fps"))
            fps_ok = bool(src_fps and out_fps and src_fps == out_fps and v.get("fps") == out.get("fps"))
            if not fps_ok:
                errs.append(f"fps {v.get('fps')!r} != source {inp.get('fps')!r} / recorded {out.get('fps')!r}")
            frame_period = 1.0 / float(src_fps) if src_fps else 0.04
            vdur = v.get("duration")
            if vdur is None or inp.get("duration") is None:
                duration_ok = False
                errs.append("missing video duration")
            else:
                delta = abs(float(vdur) - float(inp["duration"]))
                duration_ok = delta <= frame_period + 0.005
                if not duration_ok:
                    errs.append(
                        f"video duration delta {delta * 1000.0:.3f} ms exceeds one frame "
                        f"({frame_period * 1000.0:.3f} ms)"
                    )

            # audio
            audio_ok = True
            if inp.get("has_audio"):
                if a is None:
                    audio_ok = False
                    errs.append("source has audio but output has no audio stream")
                else:
                    if a["codec"] != "aac":
                        audio_ok = False
                        errs.append(f"audio codec {a['codec']!r} != aac")
                    if a["profile"] != "LC":
                        audio_ok = False
                        errs.append(f"audio profile {a['profile']!r} != LC")
                    if a["sample_rate"] != 48000:
                        audio_ok = False
                        errs.append(f"audio sample_rate {a['sample_rate']} != 48000")
                    if a["channels"] != 2:
                        audio_ok = False
                        errs.append(f"audio channels {a['channels']} != 2")
                    if summary.get("audio_stream_count") != 1:
                        audio_ok = False
                        errs.append(f"expected 1 audio stream, got {summary.get('audio_stream_count')}")
                    if action == "transcode":
                        adur = a.get("duration")
                        src_adur = inp.get("audio_duration") or inp.get("duration")
                        if adur is None or src_adur is None:
                            audio_ok = False
                            errs.append("missing audio duration on transcode output")
                        elif abs(float(adur) - float(src_adur)) > max(0.15, 2.0 * frame_period):
                            audio_ok = False
                            errs.append(
                                f"audio duration delta {abs(float(adur) - float(src_adur)) * 1000.0:.1f} ms too large"
                            )
                    else:
                        if (a["codec"] != inp.get("audio_codec")
                                or a["profile"] != inp.get("audio_profile")):
                            audio_ok = False
                            errs.append("stream-copy audio codec/profile changed")
                        if (a["sample_rate"] != inp.get("audio_sample_rate")
                                or a["channels"] != inp.get("audio_channels")):
                            audio_ok = False
                            errs.append("stream-copy audio rate/channels changed")
                        adur = a.get("duration")
                        src_adur = inp.get("audio_duration")
                        if adur is not None and src_adur is not None and abs(float(adur) - float(src_adur)) > 0.05:
                            audio_ok = False
                            errs.append("stream-copy audio duration changed")
            else:
                if a is not None or summary.get("audio_stream_count", 0) != 0:
                    audio_ok = False
                    errs.append("source has no audio but output contains an audio stream")

    tag(meta_ok, "meta", "metadata/recipe check failed")
    tag(ctts_ok, "ctts", "ctts check failed")
    tag(frames_ok, "frames", "frame count check failed")
    tag(fps_ok, "fps", "fps check failed")
    tag(duration_ok, "duration", "duration check failed")
    tag(audio_ok, "audio", "audio check failed")

    # --- full strict decode ---
    if check_decode:
        ok, rc, stderr = decode_strict(ffmpeg, out_path)
        if not ok:
            errs.append(f"strict decode failed rc={rc}: {stderr[:300] or 'stderr empty/nonzero rc'}")
        tag(ok, "decode", "strict decode failed")
    else:
        checks["decode"] = False

    facts["checks"] = checks
    return errs, facts


# ---------------------------------------------------------------------------
# Fragment construction / validation
# ---------------------------------------------------------------------------


def fps_number(fps_text: Any) -> float:
    frac = parse_fraction(str(fps_text) if fps_text is not None else None)
    if frac is None or frac <= 0:
        raise ValueError(f"invalid fps value {fps_text!r}")
    return round(float(frac), 6)


def build_fragment_entry(record: dict[str, Any]) -> dict[str, Any]:
    idx = int(record["index"])
    out = record["output"]
    codec = str(out["video_codec"])
    if codec not in ("h264", "hevc"):
        raise ValueError(f"index {idx}: video_codec {codec!r} not allowed by videoMeta schema")
    duration_ms = max(1, int(round(float(out["duration"]) * 1000.0)))
    meta: dict[str, Any] = {
        "container": "mp4",
        "video_codec": codec,
        "width": int(out["width"]),
        "height": int(out["height"]),
        "duration_ms": duration_ms,
        "fps": fps_number(out["fps"]),
        "has_audio": bool(out["has_audio"]),
    }
    if out["has_audio"]:
        meta["audio_codec"] = str(out["audio_codec"])
    return {
        "path": f"{FRAGMENT_PATH_PREFIX}/movie_{idx:02d}.mp4",
        "type": "video",
        "format": "mp4",
        "source": f"{VIDEO_SUBDIR}/movie_{idx:02d}.mp4",
        "storage": "loose",
        "residency": "ondemand",
        "priority": FRAGMENT_PRIORITY,
        "align": FRAGMENT_ALIGN,
        "codec": "none",
        "meta": meta,
        "sha256": str(out["sha256"]),
        "raw_size": int(out["bytes"]),
        "note": (
            f"index {idx:02d} {record.get('category', '?')}/{record.get('filename', '?')} "
            f"action={record.get('action', '?')}"
        ),
    }


def build_fragment_doc(
    manifest: dict[str, Any],
    source_root: Path | str,
    generated_utc: str,
) -> dict[str, Any]:
    videos = sorted(manifest.get("videos") or [], key=lambda r: r.get("index", -1))
    entries = [build_fragment_entry(rec) for rec in videos]
    root_text = str(source_root).replace("\\", "/")
    if manifest.get("policy") == "uniform720":
        notes = (
            "x10 prepared PS4 movie pack (uniform720 policy): all 85 loose MP4 payloads are "
            "1280x720 H.264 High@L4.0 with AAC-LC audio matching "
            "analysis/video/prepared_movies_manifest.json and the canonical package payloads. "
            "Payloads live in the cache and are never committed. Asset path "
            "video/movie_XX.mp4 maps to /app0/movies/movie_XX.mp4 (single canonical movie "
            "layout; no /app0/assets/video duplicate); source is relative to source_root and "
            "can be overridden with build_manifest.py --source-root DIR."
        )
    else:
        notes = (
            "x10 prepared PS4 movie pack (action policy): 85 loose MP4 payloads from the e10 "
            "pipeline. Payloads live in the cache and are never committed. Asset path "
            "video/movie_XX.mp4 maps to /app0/movies/movie_XX.mp4 (single canonical movie "
            "layout; no /app0/assets/video duplicate); source is relative to source_root and "
            "can be overridden with build_manifest.py --source-root DIR."
        )
    return {
        "schema": FRAGMENT_SCHEMA,
        "producer": FRAGMENT_PRODUCER,
        "source_root": root_text,
        "generated_utc": generated_utc,
        "notes": notes,
        "entries": entries,
    }


def validate_fragment_doc(
    doc: dict[str, Any],
    manifest: dict[str, Any],
    out_dir: Path | None = None,
    *,
    check_payloads: bool = False,
) -> list[str]:
    errs: list[str] = []
    if not isinstance(doc, dict):
        return ["fragment root must be a JSON object"]
    extra_top = sorted(set(doc) - FRAGMENT_TOP_KEYS)
    if extra_top:
        errs.append(f"unknown top-level field(s): {', '.join(extra_top)}")
    if doc.get("schema") != FRAGMENT_SCHEMA:
        errs.append(f"schema {doc.get('schema')!r} != {FRAGMENT_SCHEMA}")
    producer = doc.get("producer")
    if not isinstance(producer, str) or not producer.strip() or len(producer) > 128:
        errs.append("producer must be a non-empty string <=128 chars")
    if not isinstance(doc.get("source_root"), str) or not doc.get("source_root"):
        errs.append("source_root must be a non-empty string")
    entries = doc.get("entries")
    if not isinstance(entries, list):
        return errs + ["entries must be a list"]

    videos = sorted(manifest.get("videos") or [], key=lambda r: r.get("index", -1))
    if len(videos) != EXPECTED_VIDEOS:
        errs.append(f"prepared manifest has {len(videos)} videos, expected {EXPECTED_VIDEOS}")
    if len(entries) != len(videos):
        errs.append(f"fragment has {len(entries)} entries, expected {len(videos)}")
    seen_paths: set[str] = set()
    for i, item in enumerate(entries):
        if not isinstance(item, dict):
            errs.append(f"entries[{i}] must be an object")
            continue
        if i >= len(videos):
            break
        expected = build_fragment_entry(videos[i])
        extra = sorted(set(item) - FRAGMENT_ENTRY_KEYS)
        if extra:
            errs.append(f"entries[{i}] ({item.get('path')!r}) unknown field(s): {', '.join(extra)}")
        for key in sorted(set(expected) | set(item)):
            if key in ("meta", "note"):
                continue
            if item.get(key) != expected.get(key):
                errs.append(
                    f"entries[{i}] ({expected['path']}) {key}={item.get(key)!r} != expected {expected.get(key)!r}"
                )
        if item.get("note") != expected["note"]:
            errs.append(f"entries[{i}] ({expected['path']}) note differs from prepared manifest mapping")
        path = item.get("path")
        if isinstance(path, str):
            prob = path_problem(path)
            if prob:
                errs.append(f"entries[{i}] path {path!r} is not canonical: {prob}")
            if path in seen_paths:
                errs.append(f"entries[{i}] duplicate path {path!r}")
            seen_paths.add(path)
        if item.get("type") != "video":
            errs.append(f"entries[{i}] type {item.get('type')!r} != 'video'")
        if item.get("storage") != "loose":
            errs.append(f"entries[{i}] storage {item.get('storage')!r} != 'loose'")
        if item.get("residency") != "ondemand":
            errs.append(f"entries[{i}] residency {item.get('residency')!r} != 'ondemand'")
        if item.get("format") != "mp4":
            errs.append(f"entries[{i}] format {item.get('format')!r} != 'mp4'")
        if not isinstance(item.get("priority"), int) or not 0 <= item["priority"] <= 255:
            errs.append(f"entries[{i}] priority {item.get('priority')!r} invalid")
        if item.get("sha256") != expected["sha256"]:
            errs.append(f"entries[{i}] sha256 does not match prepared manifest output")
        if not SHA256_RE.match(str(item.get("sha256", ""))):
            errs.append(f"entries[{i}] sha256 not 64 lowercase hex chars")
        if item.get("raw_size") != expected["raw_size"] or not isinstance(item.get("raw_size"), int):
            errs.append(f"entries[{i}] raw_size does not match prepared manifest output")

        meta = item.get("meta")
        if not isinstance(meta, dict):
            errs.append(f"entries[{i}] meta must be an object")
            meta = {}
        else:
            unknown_meta = sorted(set(meta) - set(VIDEO_META_REQUIRED) - set(VIDEO_META_OPTIONAL))
            if unknown_meta:
                errs.append(f"entries[{i}] meta unknown field(s): {', '.join(unknown_meta)}")
            for req in VIDEO_META_REQUIRED:
                if req not in meta:
                    errs.append(f"entries[{i}] meta missing required field {req!r}")
            if meta.get("container") != "mp4":
                errs.append(f"entries[{i}] meta.container {meta.get('container')!r} != 'mp4'")
            if meta.get("video_codec") not in ("h264", "hevc"):
                errs.append(f"entries[{i}] meta.video_codec {meta.get('video_codec')!r} invalid")
            w, h = meta.get("width"), meta.get("height")
            if not isinstance(w, int) or isinstance(w, bool) or not 16 <= w <= 7680:
                errs.append(f"entries[{i}] meta.width {w!r} out of schema range 16..7680")
            if not isinstance(h, int) or isinstance(h, bool) or not 16 <= h <= 4320:
                errs.append(f"entries[{i}] meta.height {h!r} out of schema range 16..4320")
            dms = meta.get("duration_ms")
            if not isinstance(dms, int) or isinstance(dms, bool) or dms < 1:
                errs.append(f"entries[{i}] meta.duration_ms {dms!r} must be integer >= 1")
            if "fps" in meta:
                fps = meta["fps"]
                if isinstance(fps, bool) or not isinstance(fps, (int, float)) or not 1 <= float(fps) <= 240:
                    errs.append(f"entries[{i}] meta.fps {fps!r} out of schema range 1..240")
            if "has_audio" in meta and not isinstance(meta["has_audio"], bool):
                errs.append(f"entries[{i}] meta.has_audio {meta['has_audio']!r} must be boolean")
            if "audio_codec" in meta:
                ac = meta["audio_codec"]
                if not isinstance(ac, str) or len(ac) > 32 or not ac:
                    errs.append(f"entries[{i}] meta.audio_codec {ac!r} must be non-empty string <=32 chars")
        if meta != expected["meta"]:
            errs.append(f"entries[{i}] meta {meta!r} != expected {expected['meta']!r}")

        if check_payloads and out_dir is not None:
            src_rel = item.get("source")
            if not isinstance(src_rel, str) or Path(src_rel).is_absolute() or ".." in Path(src_rel).parts:
                errs.append(f"entries[{i}] source {src_rel!r} must be a relative path under source_root")
            else:
                payload = out_dir / src_rel
                if not payload.is_file():
                    errs.append(f"entries[{i}] payload missing: {payload}")
                elif payload.stat().st_size != item.get("raw_size"):
                    errs.append(
                        f"entries[{i}] payload size {payload.stat().st_size} != raw_size {item.get('raw_size')}"
                    )
                elif sha256_file(payload) != item.get("sha256"):
                    errs.append(f"entries[{i}] payload sha256 != fragment sha256")
    return errs


def compare_fragments(existing: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    """Compare two fragment docs ignoring the informational generated_utc field."""
    errs: list[str] = []
    for key in ("schema", "producer", "source_root", "notes", "entries"):
        if existing.get(key) != expected.get(key):
            errs.append(f"existing fragment {key} differs from freshly derived value")
    return errs


def fragment_verify_source_root(manifest: dict[str, Any], out_dir: Path) -> str:
    """Canonical fragment ``source_root`` label expected in ``--verify-only``.

    The committed fragment records the prepared manifest's ``output.out_dir``
    label (e.g. ``C:/dgps4-cache/analysis/video_prepared_720``). Verify-only
    may validate a staged/copied package tree at an arbitrary ``--out-dir``
    (for example ``<staging>`` with ``movies/{85 mp4, prepared_movies_manifest.json}``),
    so the expected fragment must use the manifest's recorded label instead of
    the CLI path; otherwise a clean staged tree always reports a stale
    ``source_root``. Falls back to ``out_dir`` when the manifest has no label.
    """
    output_meta = manifest.get("output")
    label = output_meta.get("out_dir") if isinstance(output_meta, dict) else None
    if isinstance(label, str) and label.strip():
        return label
    return str(out_dir)


def write_json_atomic(path: Path, doc: dict[str, Any], *, indent: int = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(doc, indent=indent, ensure_ascii=True) + "\n"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# Build orchestration
# ---------------------------------------------------------------------------


def run_prepare(
    args: argparse.Namespace,
    ffmpeg: str,
    ffprobe: str,
    source_dir: Path,
) -> tuple[float, int, str]:
    cmd = [
        sys.executable,
        str(PREPARE_SCRIPT),
        "--source-manifest", str(Path(args.source_manifest).resolve()),
        "--source-dir", str(source_dir),
        "--out-dir", str(Path(args.out_dir).resolve()),
        "--output-manifest", str(Path(args.manifest).resolve()),
        "--policy", args.policy,
        "--ffmpeg", ffmpeg,
        "--ffprobe", ffprobe,
        "--x264-threads", str(args.x264_threads),
        "--jobs", str(args.jobs),
    ]
    t0 = time.time()
    proc = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    wall = time.time() - t0
    combined = (proc.stdout or "") + (proc.stderr or "")
    return wall, proc.returncode, combined


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="x10: build/verify the 85-movie PS4 prepared pack and emit dg.asset-fragment/1 video fragment.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--source-manifest", default=str(DEFAULT_SOURCE_MANIFEST),
                    help="e04 extracted manifest JSON")
    ap.add_argument("--source-dir", default=None,
                    help="extracted movie root (default: source manifest extraction.out_dir)")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR),
                    help="prepared output root containing movies/movie_XX.mp4")
    ap.add_argument("--manifest", default=str(DEFAULT_PREPARED_MANIFEST),
                    help="prepared movies manifest path (written by prepare_movies.py, read here)")
    ap.add_argument("--fragment", default=str(DEFAULT_FRAGMENT),
                    help="dg.asset-fragment/1 video fragment path to emit/verify")
    ap.add_argument("--policy", choices=POLICIES, default="uniform720",
                    help="prepared pack policy (uniform720: canonical transcode-all 720p pack; action: legacy per-clip copy/remux/transcode)")
    ap.add_argument("--ffmpeg", default=None, help="ffmpeg executable path")
    ap.add_argument("--ffprobe", default=None, help="ffprobe executable path")
    ap.add_argument("--x264-threads", type=int, default=1,
                    help="x264 thread pin passed to prepare_movies.py")
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1),
                    help="parallel verifier/prepare workers")
    ap.add_argument("--generated-utc", default=None,
                    help="explicit generated_utc for the fragment (default: now UTC)")
    ap.add_argument("--skip-prepare", action="store_true",
                    help="reuse existing prepared payloads/manifest; still run full independent verification and rewrite fragment")
    ap.add_argument("--verify-only", action="store_true",
                    help="verify existing payloads/manifest and require the existing fragment to match; write nothing")
    ap.add_argument("--quiet", action="store_true", help="suppress prepare_movies.py output")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.verify_only:
        args.skip_prepare = True
    t_total = time.time()
    source_manifest_path = Path(args.source_manifest).resolve()
    if not source_manifest_path.is_file():
        print(f"ERROR: source manifest not found: {source_manifest_path}", file=sys.stderr)
        return 2
    try:
        source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read source manifest: {exc}", file=sys.stderr)
        return 2
    if source_manifest.get("schema") != SOURCE_SCHEMA:
        print(f"ERROR: unexpected source manifest schema {source_manifest.get('schema')!r}", file=sys.stderr)
        return 2
    if len(source_manifest.get("videos") or []) != EXPECTED_VIDEOS:
        print(f"ERROR: expected {EXPECTED_VIDEOS} videos in source manifest, got {len(source_manifest.get('videos') or [])}", file=sys.stderr)
        return 2

    source_dir = (
        Path(args.source_dir).resolve()
        if args.source_dir
        else Path(source_manifest.get("extraction", {}).get("out_dir") or DEFAULT_SOURCE_DIR)
    )
    out_dir = Path(args.out_dir).resolve()
    manifest_path = Path(args.manifest).resolve()
    fragment_path = Path(args.fragment).resolve()

    ffmpeg = discover_tool(
        args.ffmpeg, ("DGPS4_FFMPEG", "FFMPEG_PATH"), ("ffmpeg.exe", "ffmpeg"), DEFAULT_CACHE
    )
    ffprobe = discover_tool(
        args.ffprobe, ("DGPS4_FFPROBE", "FFPROBE_PATH"), ("ffprobe.exe", "ffprobe"), DEFAULT_CACHE
    )
    if not ffmpeg or not ffprobe:
        print("ERROR: ffmpeg/ffprobe not found; pass --ffmpeg/--ffprobe or install under cache tools/ffmpeg", file=sys.stderr)
        return 2

    prepare_wall = 0.0
    if not args.skip_prepare:
        if not PREPARE_SCRIPT.is_file():
            print(f"ERROR: prepare_movies.py not found: {PREPARE_SCRIPT}", file=sys.stderr)
            return 2
        prepare_wall, rc, output = run_prepare(args, ffmpeg, ffprobe, source_dir)
        if not args.quiet and output:
            print(output.rstrip())
        if rc != 0:
            print(f"ERROR: prepare_movies.py failed rc={rc} after {prepare_wall:.3f}s", file=sys.stderr)
            return 1

    if not manifest_path.is_file():
        print(f"ERROR: prepared manifest not found: {manifest_path}", file=sys.stderr)
        return 1
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read prepared manifest: {exc}", file=sys.stderr)
        return 1

    prep_errors = validate_prepared_manifest(
        manifest, source_manifest_path, args.policy, ffmpeg, ffprobe, out_dir,
        manifest_path=manifest_path,
    )
    if prep_errors:
        print(f"FAILED: prepared manifest validation found {len(prep_errors)} error(s)", file=sys.stderr)
        for err in prep_errors[:40]:
            print(f"  ERROR: {err}", file=sys.stderr)
        return 1

    t_verify = time.time()
    videos = manifest["videos"]
    results: dict[int, tuple[list[str], dict[str, Any]]] = {}
    jobs = max(1, int(args.jobs))
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {
            pool.submit(verify_one, rec, source_dir, out_dir, ffmpeg, ffprobe, check_decode=True): rec["index"]
            for rec in videos
        }
        for fut in concurrent.futures.as_completed(futures):
            idx = futures[fut]
            try:
                results[idx] = fut.result()
            except Exception as exc:  # pragma: no cover - defensive
                results[idx] = ([f"verify exception: {exc}"], {"index": idx, "checks": {}})
    verify_wall = time.time() - t_verify

    all_errors: list[str] = []
    check_counts: Counter[str] = Counter()
    by_index = {rec["index"]: rec for rec in videos}
    for idx in range(EXPECTED_VIDEOS):
        errs, facts = results.get(idx, (["missing verification result"], {"checks": {}}))
        checks = facts.get("checks") or {}
        for key, val in checks.items():
            if val:
                check_counts[key] += 1
        if errs:
            all_errors.extend(f"[{idx:02d}] {e}" for e in errs)

    if all_errors:
        print(f"FAILED: {len(all_errors)} verification error(s) across 85 outputs", file=sys.stderr)
        for err in all_errors[:60]:
            print(f"  ERROR: {err}", file=sys.stderr)
        return 1

    generated_utc = args.generated_utc or utc_now()
    fragment_root: Path | str = out_dir
    if args.verify_only:
        fragment_root = fragment_verify_source_root(manifest, out_dir)
    doc = build_fragment_doc(manifest, fragment_root, generated_utc)
    frag_errors = validate_fragment_doc(doc, manifest, out_dir, check_payloads=True)
    if frag_errors:
        print(f"FAILED: generated fragment validation found {len(frag_errors)} error(s)", file=sys.stderr)
        for err in frag_errors[:40]:
            print(f"  ERROR: {err}", file=sys.stderr)
        return 1

    wrote = False
    if args.verify_only:
        if not fragment_path.is_file():
            print(f"FAILED: fragment missing for --verify-only: {fragment_path}", file=sys.stderr)
            return 1
        try:
            existing = json.loads(fragment_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"FAILED: cannot read existing fragment: {exc}", file=sys.stderr)
            return 1
        diff = compare_fragments(existing, doc)
        if diff:
            print(f"FAILED: existing fragment {fragment_path} is stale ({len(diff)} difference(s))", file=sys.stderr)
            for err in diff[:10]:
                print(f"  ERROR: {err}", file=sys.stderr)
            return 1
    else:
        write_json_atomic(fragment_path, doc)
        wrote = True

    total_in = sum(int(r["input"]["bytes"]) for r in videos)
    total_out = sum(int(r["output"]["bytes"]) for r in videos)
    total_wall = time.time() - t_total
    print(
        f"build_movie_pack: policy={args.policy} videos={len(videos)} "
        f"prepare_wall={prepare_wall:.3f}s verify_wall={verify_wall:.3f}s total_wall={total_wall:.3f}s"
    )
    print(
        "verify: outputs={} input={} size={} sha256={} probe={} faststart={} ctts={} frames={} "
        "fps={} duration={} audio={} meta={} decode={} errors={}".format(
            len(videos), check_counts["input"], check_counts["size"], check_counts["sha256"],
            check_counts["probe"], check_counts["faststart"], check_counts["ctts"],
            check_counts["frames"], check_counts["fps"], check_counts["duration"],
            check_counts["audio"], check_counts["meta"], check_counts["decode"], len(all_errors),
        )
    )
    print(
        f"bytes: input={total_in} ({format_mib(total_in)}) output={total_out} ({format_mib(total_out)}) "
        f"ratio={total_out / total_in:.4f}"
    )
    print(f"pack_digest_sha256={manifest['summary']['pack_digest_sha256']} actions={manifest['summary']['actions']}")
    print(
        f"manifest={manifest_path} bytes={manifest_path.stat().st_size} "
        f"sha256={sha256_file(manifest_path)}"
    )
    print(
        f"fragment={fragment_path} bytes={fragment_path.stat().st_size} "
        f"sha256={sha256_file(fragment_path)} entries={len(doc['entries'])} wrote={wrote} "
        f"mode={'verify-only' if args.verify_only else ('skip-prepare' if args.skip_prepare else 'full-build')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
