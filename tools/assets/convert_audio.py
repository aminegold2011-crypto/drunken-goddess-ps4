#!/usr/bin/env python3
"""Convert e03 decoded audio WAVs into runtime PCM payloads and an asset fragment.

Task x02 (agent-42).

Inputs
------
* ``analysis/audio/extracted_manifest.json`` (e03, ``dgps4.audio-extraction.v1``):
  898 decoded WAV records (890 in-game + 8 editor-only ``EditorUI``).
* ``data/audio/audio_cue_manifest.json`` (g05 compact projection of b12's
  ``analysis/audio/audio_cues.json``) *or* b12's raw ``audio_cues.json``:
  playable asset IDs, extraction priorities (P0..P3) and loop flags.
* Decoded WAVs under ``C:\\dgps4-cache\\analysis\\audio\\decoded`` (never committed).

Outputs
-------
* Raw PCM s16le payloads under ``--out-dir`` (default
  ``C:\\dgps4-cache\\analysis\\audio\\runtime``), one ``.pcm`` per runtime asset,
  preserving native sample rate and channels and stripping only the 44-byte
  canonical WAV header (no resampling / sample conversion / trimming).
* ``analysis/audio/audio_fragment.json`` (``dg.asset-fragment/1``, metadata only):
  canonical lowercase paths ``audio/<category>/<lowercase asset name>``, g05
  asset ID recorded in ``note``, ``meta`` with sample rate/channels/duration/
  loop, residency, priority, chunk_size (stream) and expected payload hash/size.

Policy (see docs/audio/audio_conversion.md)
-------------------------------------------
* BGM: ``residency="stream"``, ``chunk_size=65536`` bytes (64 KiB).
* Long Voice (duration > 10 s OR raw PCM > 1.5 MiB): ``residency="stream"``,
  ``chunk_size=65536``.
* SE, ME and short Voice: ``residency="ondemand"`` (loaded whole on demand).
* Editor-only ``in_game_audio=false`` WAVs are excluded from payloads/fragment.
* ``priority`` maps g05 extraction tiers to the manifest 0..255 scale:
  P0 -> 16, P1 -> 64, P2 -> 160, P3 -> 224.

The converter verifies every decoded WAV's SHA-256/size against the e03
manifest and its RIFF/WAVE PCM16 header before writing payloads.  It never
requires the original game files, Oodle or BINKA at runtime.

Usage (PowerShell)::

  python tools\\assets\\convert_audio.py

  python tools\\assets\\convert_audio.py ^
      --decoded-dir C:\\dgps4-cache\\analysis\\audio\\decoded ^
      --out-dir C:\\dgps4-cache\\analysis\\audio\\runtime ^
      --fragment analysis\\audio\\audio_fragment.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_DECODED_DIR = Path(r"C:\dgps4-cache\analysis\audio\decoded")
DEFAULT_OUT_DIR = Path(r"C:\dgps4-cache\analysis\audio\runtime")
DEFAULT_EXTRACTED_MANIFEST = REPO_ROOT / "analysis" / "audio" / "extracted_manifest.json"
DEFAULT_CUE_MANIFEST = REPO_ROOT / "data" / "audio" / "audio_cue_manifest.json"
DEFAULT_FRAGMENT = REPO_ROOT / "analysis" / "audio" / "audio_fragment.json"

FRAGMENT_SCHEMA = "dg.asset-fragment/1"
EXTRACTED_SCHEMA = "dgps4.audio-extraction.v1"
CUE_MANIFEST_SCHEMA = "dgps4.audio_cue_manifest/v1"
CUE_TABLE_SCHEMA = "dgps4.audio_cues/v1"
PRODUCER = "x02-convert-audio/1.0"

AUDIO_FORMAT = "pcm_s16le"
SAMPLE_FORMAT = "s16le"
STREAM_CHUNK_SIZE = 65536  # 64 KiB: 341 ms at 48 kHz stereo s16, 8 x 8 KiB mixer reads
VOICE_STREAM_MIN_SECONDS = 10
VOICE_STREAM_MIN_BYTES = 1536 * 1024  # 1.5 MiB
MAX_ENTRY_RAW_BYTES = 1 << 30  # dgpack 1 GiB per-entry raw cap
TOTAL_BUDGET_BYTES = 2684354560  # asset_pipeline.md 2.5 GiB converted-payload ceiling
SPLIT_THRESHOLD_BYTES = 1610612736  # build_manifest.py default 1.5 GiB split threshold

PRIORITY_MAP = {"P0": 16, "P1": 64, "P2": 160, "P3": 224}
ALLOWED_CATEGORIES = ("bgm", "se", "voice", "me")
CATEGORY_LABEL = {"bgm": "BGM", "se": "SE", "voice": "Voice", "me": "ME"}

MAX_PATH_LEN = 120
MAX_SEGMENT_LEN = 64
PATH_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
RESERVED_DOS_NAMES = {
    "con",
    "prn",
    "aux",
    "nul",
    *{f"com{i}" for i in range(1, 10)},
    *{f"lpt{i}" for i in range(1, 10)},
}

WAV_HEADER_SIZE = 44
SAMPLE_RATE_MIN = 8000
SAMPLE_RATE_MAX = 192000
CHANNELS_MIN = 1
CHANNELS_MAX = 8


class ConversionError(Exception):
    """Raised for any manifest, WAV, policy or budget error."""


@dataclass(frozen=True)
class WavPcm:
    """Parsed PCM16 WAV: raw little-endian PCM bytes plus format fields."""

    pcm: bytes
    sample_rate: int
    channels: int
    frames: int


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_json(path: Path, label: str) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConversionError(f"cannot read {label} {path}: {exc}") from exc
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConversionError(f"{label} {path}: invalid JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise ConversionError(f"{label} {path}: root must be a JSON object")
    return doc


def path_problem(path: str) -> str | None:
    """Return a reason when a logical path violates dg.asset-manifest rules."""
    if not isinstance(path, str) or not path:
        return "path must be a non-empty string"
    if len(path) < 3:
        return "path shorter than 3 chars"
    if len(path) > MAX_PATH_LEN:
        return f"path longer than {MAX_PATH_LEN} chars"
    if PATH_RE.match(path) is None:
        return "path must be lowercase ASCII [a-z0-9._-] segments separated by '/'"
    for seg in path.split("/"):
        if len(seg) > MAX_SEGMENT_LEN:
            return f"path segment {seg!r} longer than {MAX_SEGMENT_LEN} chars"
        if seg.endswith("."):
            return f"path segment {seg!r} ends with '.'"
        stem = seg.split(".", 1)[0]
        if stem in RESERVED_DOS_NAMES:
            return f"path segment {seg!r} uses reserved DOS device name {stem!r}"
    return None


def logical_path_for_asset_id(asset_id: str) -> str:
    """Map a g05/b12 asset ID ``<category>/<Name>`` to runtime logical path.

    The mapping is deterministic and one-to-one after category prefixing:
    ``bgm/bgm010`` -> ``audio/bgm/bgm010``; ``se/ExpGauge_Loop`` ->
    ``audio/se/expgauge_loop``.  Case-insensitive collisions are rejected.
    """
    if not isinstance(asset_id, str) or asset_id.count("/") != 1:
        raise ConversionError(f"asset ID {asset_id!r} must have the form <category>/<name>")
    category, name = asset_id.split("/", 1)
    cat_lower = category.lower()
    if cat_lower not in ALLOWED_CATEGORIES:
        raise ConversionError(
            f"asset ID {asset_id!r} has unsupported category {category!r} "
            f"(expected one of {', '.join(ALLOWED_CATEGORIES)})"
        )
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        raise ConversionError(f"asset ID {asset_id!r} has an invalid asset name")
    logical = f"audio/{cat_lower}/{name.lower()}"
    prob = path_problem(logical)
    if prob is not None:
        raise ConversionError(f"asset ID {asset_id!r} maps to non-canonical path {logical!r}: {prob}")
    return logical


def priority_for(extraction_priority: str) -> int:
    """Map g05 extraction priority (P0..P3) to manifest priority (lower = urgent)."""
    if not isinstance(extraction_priority, str) or extraction_priority not in PRIORITY_MAP:
        raise ConversionError(
            f"unknown extraction priority {extraction_priority!r} "
            f"(expected one of {', '.join(PRIORITY_MAP)})"
        )
    return PRIORITY_MAP[extraction_priority]


def residency_for(
    category: str,
    frames: int,
    sample_rate: int,
    raw_size: int,
    *,
    voice_stream_min_seconds: int = VOICE_STREAM_MIN_SECONDS,
    voice_stream_min_bytes: int = VOICE_STREAM_MIN_BYTES,
) -> str:
    """Return the runtime residency policy for an audio asset.

    * BGM streams (31 long tracks; 566.9 MB, never loaded whole into RAM).
    * Long Voice lines (>10 s or >1.5 MiB raw) stream on the same mechanism as
      BGM so a single line never needs a whole-clip allocation.
    * SE, ME and short Voice clips are on-demand whole-entry loads.
    """
    cat = category.lower()
    if cat == "bgm":
        return "stream"
    if cat == "voice":
        if frames > sample_rate * voice_stream_min_seconds or raw_size > voice_stream_min_bytes:
            return "stream"
        return "ondemand"
    if cat in ("se", "me"):
        return "ondemand"
    raise ConversionError(f"unsupported audio category {category!r}")


def duration_ms_for(frames: int, sample_rate: int) -> int:
    """Duration in ms rounded to nearest integer (half up), min 1."""
    if frames <= 0 or sample_rate <= 0:
        raise ConversionError(f"invalid audio timing frames={frames} sample_rate={sample_rate}")
    return max(1, (frames * 1000 + sample_rate // 2) // sample_rate)


def parse_wav_pcm16(blob: bytes) -> WavPcm:
    """Parse a RIFF/WAVE PCM signed 16-bit little-endian file.

    Accepts canonical 44-byte headers as emitted by e03 and any valid RIFF
    chunk order (unknown chunks are skipped).  Rejects non-PCM, non-16-bit,
    truncated, duplicate fmt/data or malformed files.  Returns the data chunk
    bytes verbatim, which are interleaved s16le samples.
    """
    if len(blob) < 12:
        raise ConversionError(f"WAV shorter than 12 bytes ({len(blob)} bytes)")
    riff, riff_size, wave = struct.unpack_from("<4sI4s", blob, 0)
    if riff != b"RIFF" or wave != b"WAVE":
        raise ConversionError("not a RIFF/WAVE file")
    if riff_size + 8 != len(blob):
        raise ConversionError(f"RIFF size {riff_size} + 8 != file size {len(blob)}")

    fmt: bytes | None = None
    pcm: bytes | None = None
    off = 12
    while off < len(blob):
        if off + 8 > len(blob):
            raise ConversionError("truncated WAV chunk header")
        chunk_id, chunk_size = struct.unpack_from("<4sI", blob, off)
        off += 8
        if off + chunk_size > len(blob):
            raise ConversionError(
                f"truncated WAV chunk {chunk_id!r}: declares {chunk_size} bytes, "
                f"{len(blob) - off} available"
            )
        payload = blob[off : off + chunk_size]
        if chunk_id == b"fmt ":
            if fmt is not None:
                raise ConversionError("duplicate WAV fmt chunk")
            fmt = payload
        elif chunk_id == b"data":
            if pcm is not None:
                raise ConversionError("duplicate WAV data chunk")
            pcm = payload
        off += chunk_size
        if chunk_size & 1:
            if off >= len(blob):
                raise ConversionError("missing pad byte after odd-sized WAV chunk")
            off += 1

    if fmt is None:
        raise ConversionError("WAV missing fmt chunk")
    if pcm is None:
        raise ConversionError("WAV missing data chunk")
    if len(fmt) < 16:
        raise ConversionError(f"WAV fmt chunk too short ({len(fmt)} bytes)")
    format_tag, channels, sample_rate, byte_rate, block_align, bits_per_sample = struct.unpack_from(
        "<HHIIHH", fmt, 0
    )
    if format_tag != 1:
        raise ConversionError(
            f"unsupported WAV format tag {format_tag} (only PCM format tag 1 is supported)"
        )
    if bits_per_sample != 16:
        raise ConversionError(f"unsupported WAV bits_per_sample {bits_per_sample} (only 16-bit)")
    if not CHANNELS_MIN <= channels <= CHANNELS_MAX:
        raise ConversionError(f"WAV channels {channels} outside [{CHANNELS_MIN}, {CHANNELS_MAX}]")
    if not SAMPLE_RATE_MIN <= sample_rate <= SAMPLE_RATE_MAX:
        raise ConversionError(
            f"WAV sample_rate {sample_rate} outside [{SAMPLE_RATE_MIN}, {SAMPLE_RATE_MAX}]"
        )
    expected_align = channels * 2
    if block_align != expected_align:
        raise ConversionError(
            f"WAV block_align {block_align} != channels * 2 ({expected_align})"
        )
    if byte_rate != sample_rate * expected_align:
        raise ConversionError(
            f"WAV byte_rate {byte_rate} != sample_rate * block_align "
            f"({sample_rate * expected_align})"
        )
    if len(pcm) == 0:
        raise ConversionError("WAV data chunk is empty")
    if len(pcm) % block_align != 0:
        raise ConversionError(
            f"WAV data size {len(pcm)} is not a multiple of block_align {block_align}"
        )
    return WavPcm(
        pcm=pcm,
        sample_rate=int(sample_rate),
        channels=int(channels),
        frames=len(pcm) // block_align,
    )


def _load_cue_assets(doc: dict[str, Any], path: Path) -> dict[str, dict[str, Any]]:
    """Normalize g05's compact cue manifest or b12's raw audio_cues.json.

    Returns ``asset_id -> {"category", "priority", "loop"}`` for playable waves.
    """
    schema = doc.get("schema")
    assets: dict[str, dict[str, Any]] = {}

    if schema == CUE_MANIFEST_SCHEMA:
        raw_assets = doc.get("assets")
        if not isinstance(raw_assets, dict) or not raw_assets:
            raise ConversionError(f"cue manifest {path}: 'assets' must be a non-empty object")
        for asset_id, ent in raw_assets.items():
            if not isinstance(asset_id, str) or not isinstance(ent, dict):
                raise ConversionError(f"cue manifest {path}: invalid asset entry {asset_id!r}")
            cat = ent.get("cat")
            prio = ent.get("prio")
            flags = ent.get("flags", [])
            if not isinstance(cat, str) or not isinstance(prio, str):
                raise ConversionError(
                    f"cue manifest {path}: asset {asset_id!r} needs string 'cat' and 'prio'"
                )
            if not isinstance(flags, list) or not all(isinstance(f, str) for f in flags):
                raise ConversionError(
                    f"cue manifest {path}: asset {asset_id!r} 'flags' must be a list of strings"
                )
            assets[asset_id] = {
                "category": cat.lower(),
                "priority": prio,
                "loop": "loop" in flags,
            }
        return assets

    if schema == CUE_TABLE_SCHEMA:
        raw_assets = doc.get("assets")
        if not isinstance(raw_assets, list) or not raw_assets:
            raise ConversionError(f"cue table {path}: 'assets' must be a non-empty list")
        for ent in raw_assets:
            if not isinstance(ent, dict):
                raise ConversionError(f"cue table {path}: asset entries must be objects")
            if ent.get("kind") != "sound_wave":
                continue
            cat = ent.get("category")
            name = ent.get("name")
            prio = ent.get("extraction_priority")
            if not all(isinstance(v, str) and v for v in (cat, name, prio)):
                raise ConversionError(
                    f"cue table {path}: sound_wave entry missing category/name/extraction_priority"
                )
            cat_lower = cat.lower()
            asset_id = f"{cat_lower}/{name}"
            if asset_id in assets:
                raise ConversionError(f"cue table {path}: duplicate sound_wave asset ID {asset_id!r}")
            # Mirrors g05 build_cue_manifest.py: BGM and *_Loop wave names loop.
            loop = cat_lower == "bgm" or name.endswith("_Loop")
            assets[asset_id] = {"category": cat_lower, "priority": prio, "loop": loop}
        if not assets:
            raise ConversionError(f"cue table {path}: no sound_wave entries found")
        return assets

    raise ConversionError(
        f"cue input {path}: unsupported schema {schema!r} "
        f"(expected {CUE_MANIFEST_SCHEMA!r} or {CUE_TABLE_SCHEMA!r})"
    )


def _validate_relative_asset_path(asset_path: Any) -> PurePosixPath:
    if not isinstance(asset_path, str) or not asset_path:
        raise ConversionError(f"invalid extracted asset path {asset_path!r}")
    if "\\" in asset_path:
        raise ConversionError(f"extracted asset path {asset_path!r} must use forward slashes")
    rel = PurePosixPath(asset_path)
    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
        raise ConversionError(f"extracted asset path {asset_path!r} is not a safe relative path")
    return rel


def _collect_plan(
    extracted_doc: dict[str, Any],
    cue_doc: dict[str, Any],
    *,
    extracted_path: Path,
    cue_path: Path,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], int]:
    """Validate manifests and map in-game assets to cue entries and logical paths."""
    if extracted_doc.get("schema") != EXTRACTED_SCHEMA:
        raise ConversionError(
            f"extracted manifest {extracted_path}: unsupported schema "
            f"{extracted_doc.get('schema')!r} (expected {EXTRACTED_SCHEMA!r})"
        )
    raw_assets = extracted_doc.get("assets")
    if not isinstance(raw_assets, list) or not raw_assets:
        raise ConversionError(f"extracted manifest {extracted_path}: 'assets' must be a non-empty list")

    cue_assets = _load_cue_assets(cue_doc, cue_path)

    required = (
        "path",
        "output_name",
        "category",
        "in_game_audio",
        "frames",
        "sample_rate",
        "channels",
        "bytes",
        "sha256",
    )
    plan: list[dict[str, Any]] = []
    excluded: dict[str, dict[str, Any]] = {}
    seen_paths: set[str] = set()
    seen_asset_ids: set[str] = set()
    seen_logical: dict[str, str] = {}

    for idx, rec in enumerate(raw_assets):
        if not isinstance(rec, dict):
            raise ConversionError(f"extracted manifest {extracted_path}: assets[{idx}] is not an object")
        missing = [k for k in required if k not in rec]
        if missing:
            raise ConversionError(
                f"extracted manifest {extracted_path}: assets[{idx}] missing field(s): "
                f"{', '.join(missing)}"
            )
        if not isinstance(rec["in_game_audio"], bool):
            raise ConversionError(
                f"extracted manifest {extracted_path}: assets[{idx}] in_game_audio must be boolean"
            )
        if not isinstance(rec["category"], str) or not rec["category"]:
            raise ConversionError(
                f"extracted manifest {extracted_path}: assets[{idx}] category must be a string"
            )
        if not _is_int(rec["frames"]) or rec["frames"] <= 0:
            raise ConversionError(
                f"extracted manifest {extracted_path}: assets[{idx}] frames must be a positive int"
            )
        if not _is_int(rec["sample_rate"]) or rec["sample_rate"] <= 0:
            raise ConversionError(
                f"extracted manifest {extracted_path}: assets[{idx}] sample_rate must be a positive int"
            )
        if not _is_int(rec["channels"]) or rec["channels"] <= 0:
            raise ConversionError(
                f"extracted manifest {extracted_path}: assets[{idx}] channels must be a positive int"
            )
        if not _is_int(rec["bytes"]) or rec["bytes"] <= 0:
            raise ConversionError(
                f"extracted manifest {extracted_path}: assets[{idx}] bytes must be a positive int"
            )
        if not isinstance(rec["sha256"], str) or SHA256_RE.match(rec["sha256"]) is None:
            raise ConversionError(
                f"extracted manifest {extracted_path}: assets[{idx}] sha256 must be 64 lowercase hex"
            )
        rel_wav = _validate_relative_asset_path(rec["path"])
        rel_str = rel_wav.as_posix()
        if rel_str in seen_paths:
            raise ConversionError(f"extracted manifest {extracted_path}: duplicate path {rel_str!r}")
        seen_paths.add(rel_str)
        if not isinstance(rec["output_name"], str) or Path(rec["output_name"]).name != rec["output_name"]:
            raise ConversionError(
                f"extracted manifest {extracted_path}: assets[{idx}] output_name must be a basename"
            )
        if rel_wav.name != rec["output_name"]:
            raise ConversionError(
                f"extracted manifest {extracted_path}: assets[{idx}] output_name "
                f"{rec['output_name']!r} != path basename {rel_wav.name!r}"
            )

        category = rec["category"].lower()
        if not rec["in_game_audio"]:
            bucket = excluded.setdefault(
                category, {"entries": 0, "wav_bytes": 0, "frames": 0}
            )
            bucket["entries"] += 1
            bucket["wav_bytes"] += rec["bytes"]
            bucket["frames"] += rec["frames"]
            continue

        if category not in ALLOWED_CATEGORIES:
            raise ConversionError(
                f"in-game asset {rel_str!r} has unsupported category {rec['category']!r}"
            )
        stem = PurePosixPath(rec["output_name"]).stem
        if not stem:
            raise ConversionError(f"in-game asset {rel_str!r} has empty asset name")
        asset_id = f"{category}/{stem}"
        if asset_id in seen_asset_ids:
            raise ConversionError(f"duplicate game asset ID {asset_id!r} ({rel_str!r})")
        seen_asset_ids.add(asset_id)
        logical_path = logical_path_for_asset_id(asset_id)
        if logical_path in seen_logical:
            raise ConversionError(
                f"canonical logical path collision {logical_path!r}: asset IDs "
                f"{seen_logical[logical_path]!r} and {asset_id!r}"
            )
        seen_logical[logical_path] = asset_id

        cue = cue_assets.get(asset_id)
        if cue is None:
            raise ConversionError(
                f"cue manifest {cue_path} has no playable asset for extracted game asset "
                f"{asset_id!r} ({rel_str!r})"
            )
        if cue["category"] != category:
            raise ConversionError(
                f"cue category {cue['category']!r} != extracted category {category!r} for {asset_id!r}"
            )
        try:
            priority = priority_for(cue["priority"])
        except ConversionError as exc:
            raise ConversionError(f"asset {asset_id!r}: {exc}") from exc

        plan.append(
            {
                "asset_id": asset_id,
                "category": category,
                "wav_rel": rel_wav,
                "logical_path": logical_path,
                "payload_rel": logical_path + ".pcm",
                "priority": priority,
                "extraction_priority": cue["priority"],
                "loop": bool(cue["loop"]),
                "rec": rec,
            }
        )

    extra_cue = sorted(set(cue_assets) - seen_asset_ids)
    if extra_cue:
        sample = ", ".join(extra_cue[:8])
        more = "" if len(extra_cue) <= 8 else f" (+{len(extra_cue) - 8} more)"
        raise ConversionError(
            f"cue manifest {cue_path} has {len(extra_cue)} playable asset(s) with no in-game "
            f"WAV in extracted manifest: {sample}{more}"
        )

    metadata_only = extracted_doc.get("metadata_only_assets", [])
    metadata_count = len(metadata_only) if isinstance(metadata_only, list) else 0
    return plan, excluded, metadata_count


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _stale_pcm_files(out_dir: Path, expected_rel: set[str]) -> list[str]:
    if not out_dir.is_dir():
        return []
    stale: list[str] = []
    for path in sorted(out_dir.rglob("*.pcm")):
        if path.is_file():
            rel = path.relative_to(out_dir).as_posix()
            if rel not in expected_rel:
                stale.append(rel)
    return stale


def _remove_stale_pcm(out_dir: Path, stale_rel: list[str]) -> None:
    for rel in stale_rel:
        target = out_dir.joinpath(*PurePosixPath(rel).parts)
        try:
            target.unlink()
        except FileNotFoundError:
            pass
    # Prune empty directories bottom-up, but keep out_dir itself.
    if out_dir.is_dir():
        for directory in sorted((p for p in out_dir.rglob("*") if p.is_dir()), reverse=True):
            try:
                directory.rmdir()
            except OSError:
                pass


def _pack_group(logical_path: str) -> str:
    """Mirror build_manifest.py audio pack grouping for budget estimates."""
    if logical_path.startswith("audio/bgm/"):
        return "audio_bgm"
    if logical_path.startswith("audio/voice/"):
        return "audio_voice"
    if logical_path.startswith("audio/se/"):
        return "audio_se"
    return "audio"


def _estimate_pack_groups(entries: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in entries:
        groups[_pack_group(entry["path"])].append(entry)
    out: dict[str, dict[str, Any]] = {}
    for group in sorted(groups):
        members = groups[group]
        estimated = 0
        stored = 0
        for entry in members:
            raw_size = entry["raw_size"]
            align = 4096 if entry["residency"] == "stream" else 256
            # Same per-entry overhead estimate used by build_manifest.plan_packs().
            estimated += raw_size + align + 48 + len(entry["path"]) + 16
            stored += raw_size
        out[group] = {
            "entries": len(members),
            "raw_bytes": stored,
            "estimated_pack_bytes": estimated,
            "needs_split": estimated > SPLIT_THRESHOLD_BYTES,
            "stream_entries": sum(1 for e in members if e["residency"] == "stream"),
            "ondemand_entries": sum(1 for e in members if e["residency"] == "ondemand"),
        }
    return out


def _build_fragment_notes(
    entry_count: int,
    total_raw_bytes: int,
    stream_entries: int,
    stream_bytes: int,
    ondemand_entries: int,
    ondemand_bytes: int,
    excluded_count: int,
) -> str:
    return (
        f"Task x02 runtime audio fragment: {entry_count} game entries, raw PCM s16le, "
        f"{total_raw_bytes} raw bytes; stream={stream_entries} ({stream_bytes} B, "
        f"chunk_size={STREAM_CHUNK_SIZE}), ondemand={ondemand_entries} ({ondemand_bytes} B); "
        f"excluded editor-only/non-game assets={excluded_count}. "
        "Paths audio/<category>/<lowercased g05 asset name>; note carries the exact g05 asset ID. "
        "Payloads stay in cache under source_root; override with build_manifest.py --source-root."
    )


def convert_audio(
    *,
    decoded_dir: Path = DEFAULT_DECODED_DIR,
    out_dir: Path = DEFAULT_OUT_DIR,
    extracted_manifest_path: Path = DEFAULT_EXTRACTED_MANIFEST,
    cue_manifest_path: Path = DEFAULT_CUE_MANIFEST,
    fragment_path: Path = DEFAULT_FRAGMENT,
    source_root: str | None = None,
    generated_utc: str | None = None,
    clean: bool = False,
    total_budget_bytes: int = TOTAL_BUDGET_BYTES,
    progress: Callable[[int, int, str], None] | None = None,
) -> dict[str, Any]:
    """Run the full audio conversion, writing payloads and the fragment."""
    decoded_dir = Path(decoded_dir)
    out_dir = Path(out_dir)
    extracted_manifest_path = Path(extracted_manifest_path)
    cue_manifest_path = Path(cue_manifest_path)
    fragment_path = Path(fragment_path)

    if not decoded_dir.is_dir():
        raise ConversionError(
            f"decoded WAV directory not found: {decoded_dir} "
            "(run e03 tools/audio/extract_audio.py first)"
        )
    if not _is_int(total_budget_bytes) or total_budget_bytes <= 0:
        raise ConversionError(f"total_budget_bytes must be a positive integer, got {total_budget_bytes!r}")

    extracted_doc = _load_json(extracted_manifest_path, "extracted manifest")
    cue_doc = _load_json(cue_manifest_path, "cue manifest")
    plan, excluded, metadata_count = _collect_plan(
        extracted_doc,
        cue_doc,
        extracted_path=extracted_manifest_path,
        cue_path=cue_manifest_path,
    )
    if not plan:
        raise ConversionError("no in-game audio assets found to convert")

    expected_rel = {item["payload_rel"] for item in plan}
    stale_before = _stale_pcm_files(out_dir, expected_rel)
    if clean and stale_before:
        _remove_stale_pcm(out_dir, stale_before)

    entries: list[dict[str, Any]] = []
    by_category: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "entries": 0,
            "raw_bytes": 0,
            "wav_bytes": 0,
            "duration_ms": 0,
            "loop_entries": 0,
            "stream_entries": 0,
            "ondemand_entries": 0,
            "channels": Counter(),
            "sample_rates": Counter(),
        }
    )
    total_raw_bytes = 0
    total_wav_bytes = 0
    total_duration_ms = 0
    stream_entries = 0
    stream_bytes = 0
    ondemand_entries = 0
    ondemand_bytes = 0
    loop_entries = 0
    max_entry_raw_bytes = 0
    max_entry_path = ""

    total_items = len(plan)
    for index, item in enumerate(plan, 1):
        rec = item["rec"]
        asset_id = item["asset_id"]
        wav_path = decoded_dir.joinpath(*item["wav_rel"].parts)
        try:
            blob = wav_path.read_bytes()
        except OSError as exc:
            raise ConversionError(f"{asset_id}: cannot read decoded WAV {wav_path}: {exc}") from exc

        if len(blob) != rec["bytes"]:
            raise ConversionError(
                f"{asset_id}: WAV size {len(blob)} != extracted manifest bytes {rec['bytes']} "
                f"({wav_path})"
            )
        actual_sha = _sha256_bytes(blob)
        if actual_sha != rec["sha256"]:
            raise ConversionError(
                f"{asset_id}: WAV sha256 {actual_sha} != extracted manifest {rec['sha256']} "
                f"({wav_path})"
            )
        try:
            wav = parse_wav_pcm16(blob)
        except ConversionError as exc:
            raise ConversionError(f"{asset_id}: invalid WAV {wav_path}: {exc}") from exc

        if (
            wav.sample_rate != rec["sample_rate"]
            or wav.channels != rec["channels"]
            or wav.frames != rec["frames"]
        ):
            raise ConversionError(
                f"{asset_id}: WAV header sr/ch/frames "
                f"{wav.sample_rate}/{wav.channels}/{wav.frames} != manifest "
                f"{rec['sample_rate']}/{rec['channels']}/{rec['frames']}"
            )
        if "duration" in rec:
            expected_duration = wav.frames / wav.sample_rate
            if not isinstance(rec["duration"], (int, float)) or isinstance(rec["duration"], bool):
                raise ConversionError(f"{asset_id}: extracted manifest duration must be numeric")
            if abs(rec["duration"] - expected_duration) > 1e-9:
                raise ConversionError(
                    f"{asset_id}: extracted manifest duration {rec['duration']} != "
                    f"frames/sample_rate {expected_duration}"
                )

        pcm = wav.pcm
        raw_size = len(pcm)
        expected_raw_size = wav.frames * wav.channels * 2
        if raw_size != expected_raw_size:
            raise ConversionError(
                f"{asset_id}: raw PCM size {raw_size} != frames*channels*2 {expected_raw_size}"
            )
        if raw_size > MAX_ENTRY_RAW_BYTES:
            raise ConversionError(
                f"{asset_id}: raw payload {raw_size} bytes exceeds dgpack 1 GiB per-entry cap "
                f"({MAX_ENTRY_RAW_BYTES})"
            )

        category = item["category"]
        residency = residency_for(category, wav.frames, wav.sample_rate, raw_size)
        duration_ms = duration_ms_for(wav.frames, wav.sample_rate)
        raw_sha = _sha256_bytes(pcm)
        payload_rel = item["payload_rel"]
        payload_path = out_dir.joinpath(*PurePosixPath(payload_rel).parts)
        _atomic_write_bytes(payload_path, pcm)

        meta: dict[str, Any] = {
            "sample_rate": wav.sample_rate,
            "channels": wav.channels,
            "sample_format": SAMPLE_FORMAT,
            "duration_ms": duration_ms,
            "loop": item["loop"],
        }
        entry: dict[str, Any] = {
            "path": item["logical_path"],
            "type": "audio",
            "format": AUDIO_FORMAT,
            "source": payload_rel,
            "residency": residency,
            "priority": item["priority"],
        }
        if residency == "stream":
            entry["chunk_size"] = STREAM_CHUNK_SIZE
        entry["codec"] = "none"
        entry["sha256"] = raw_sha
        entry["raw_size"] = raw_size
        entry["meta"] = meta
        entry["note"] = f"asset_id={asset_id}"
        entries.append(entry)

        cat_stats = by_category[category]
        cat_stats["entries"] += 1
        cat_stats["raw_bytes"] += raw_size
        cat_stats["wav_bytes"] += len(blob)
        cat_stats["duration_ms"] += duration_ms
        cat_stats["loop_entries"] += 1 if item["loop"] else 0
        cat_stats["channels"][wav.channels] += 1
        cat_stats["sample_rates"][wav.sample_rate] += 1
        if residency == "stream":
            cat_stats["stream_entries"] += 1
            stream_entries += 1
            stream_bytes += raw_size
        else:
            cat_stats["ondemand_entries"] += 1
            ondemand_entries += 1
            ondemand_bytes += raw_size
        total_raw_bytes += raw_size
        total_wav_bytes += len(blob)
        total_duration_ms += duration_ms
        loop_entries += 1 if item["loop"] else 0
        if raw_size > max_entry_raw_bytes:
            max_entry_raw_bytes = raw_size
            max_entry_path = item["logical_path"]

        if progress is not None:
            progress(index, total_items, asset_id)

    if total_raw_bytes > total_budget_bytes:
        raise ConversionError(
            f"total raw PCM {total_raw_bytes} bytes exceeds budget {total_budget_bytes} bytes"
        )

    stale_after = _stale_pcm_files(out_dir, expected_rel)
    entries.sort(key=lambda e: e["path"])
    pack_groups = _estimate_pack_groups(entries)

    excluded_count = sum(int(v["entries"]) for v in excluded.values())
    if source_root is None:
        declared_source_root = out_dir.resolve().as_posix()
    else:
        if not isinstance(source_root, str) or not source_root.strip():
            raise ConversionError("source_root must be a non-empty string when provided")
        declared_source_root = source_root.replace("\\", "/")

    notes = _build_fragment_notes(
        len(entries),
        total_raw_bytes,
        stream_entries,
        stream_bytes,
        ondemand_entries,
        ondemand_bytes,
        excluded_count,
    )
    fragment_doc: dict[str, Any] = {
        "schema": FRAGMENT_SCHEMA,
        "producer": PRODUCER,
        "source_root": declared_source_root,
    }
    if generated_utc is not None:
        if not isinstance(generated_utc, str) or not generated_utc.strip():
            raise ConversionError("generated_utc must be a non-empty string when provided")
        fragment_doc["generated_utc"] = generated_utc
    fragment_doc["notes"] = notes
    fragment_doc["entries"] = entries
    fragment_text = json.dumps(fragment_doc, indent=2, ensure_ascii=True) + "\n"
    fragment_bytes = fragment_text.encode("utf-8")
    _atomic_write_bytes(fragment_path, fragment_bytes)

    # Final summary, including excluded categories and estimated pack budgets.
    by_category_summary: dict[str, dict[str, Any]] = {}
    for cat in ALLOWED_CATEGORIES:
        stats = by_category.get(cat)
        if stats is None:
            continue
        by_category_summary[cat] = {
            "entries": stats["entries"],
            "raw_bytes": stats["raw_bytes"],
            "wav_bytes": stats["wav_bytes"],
            "duration_ms": stats["duration_ms"],
            "loop_entries": stats["loop_entries"],
            "stream_entries": stats["stream_entries"],
            "ondemand_entries": stats["ondemand_entries"],
            "channels": {str(k): v for k, v in sorted(stats["channels"].items())},
            "sample_rates": {str(k): v for k, v in sorted(stats["sample_rates"].items())},
        }
    excluded_summary = {
        cat: dict(sorted(value.items()))
        for cat, value in sorted(excluded.items())
    }
    summary: dict[str, Any] = {
        "entries": len(entries),
        "raw_bytes": total_raw_bytes,
        "wav_bytes": total_wav_bytes,
        "duration_ms": total_duration_ms,
        "format": AUDIO_FORMAT,
        "sample_format": SAMPLE_FORMAT,
        "by_category": by_category_summary,
        "by_residency": {
            "stream": {"entries": stream_entries, "raw_bytes": stream_bytes},
            "ondemand": {"entries": ondemand_entries, "raw_bytes": ondemand_bytes},
        },
        "loop_entries": loop_entries,
        "priority_map": dict(PRIORITY_MAP),
        "stream_chunk_size": STREAM_CHUNK_SIZE,
        "voice_stream_min_seconds": VOICE_STREAM_MIN_SECONDS,
        "voice_stream_min_bytes": VOICE_STREAM_MIN_BYTES,
        "max_entry_raw_bytes": max_entry_raw_bytes,
        "max_entry_path": max_entry_path,
        "total_budget_bytes": total_budget_bytes,
        "budget_headroom_bytes": total_budget_bytes - total_raw_bytes,
        "pack_groups_estimate": pack_groups,
        "excluded": excluded_summary,
        "excluded_entries": excluded_count,
        "metadata_only_assets": metadata_count,
        "stale_pcm_files": stale_after,
        "stale_pcm_removed": stale_before if clean else [],
        "source_root": declared_source_root,
        "out_dir": str(out_dir),
        "fragment_path": str(fragment_path),
        "fragment_bytes": len(fragment_bytes),
        "fragment_sha256": _sha256_bytes(fragment_bytes),
        "extracted_manifest_bytes": extracted_manifest_path.stat().st_size,
        "extracted_manifest_sha256": _sha256_bytes(extracted_manifest_path.read_bytes()),
        "cue_manifest_bytes": cue_manifest_path.stat().st_size,
        "cue_manifest_sha256": _sha256_bytes(cue_manifest_path.read_bytes()),
    }
    return summary


def _format_human_summary(summary: dict[str, Any]) -> str:
    lines = [
        f"converted {summary['entries']} game assets -> {summary['out_dir']} "
        f"({summary['raw_bytes']:,} raw PCM bytes, {summary['wav_bytes']:,} source WAV bytes)",
        f"fragment: {summary['fragment_path']} ({summary['fragment_bytes']:,} bytes, "
        f"sha256={summary['fragment_sha256']})",
    ]
    for cat in ALLOWED_CATEGORIES:
        stats = summary["by_category"].get(cat)
        if not stats:
            continue
        lines.append(
            f"  {CATEGORY_LABEL[cat]}: {stats['entries']} entries, {stats['raw_bytes']:,} B, "
            f"stream={stats['stream_entries']}, ondemand={stats['ondemand_entries']}, "
            f"loop={stats['loop_entries']}, rates={stats['sample_rates']}, "
            f"channels={stats['channels']}"
        )
    stream = summary["by_residency"]["stream"]
    ondemand = summary["by_residency"]["ondemand"]
    lines.append(
        f"residency: stream={stream['entries']} ({stream['raw_bytes']:,} B, "
        f"chunk_size={summary['stream_chunk_size']}), ondemand={ondemand['entries']} "
        f"({ondemand['raw_bytes']:,} B)"
    )
    lines.append("pack groups (estimated, builder owns real layout):")
    for group, stats in summary["pack_groups_estimate"].items():
        split = " [needs split]" if stats["needs_split"] else ""
        lines.append(
            f"  {group}: {stats['entries']} entries, raw={stats['raw_bytes']:,} B, "
            f"estimated={stats['estimated_pack_bytes']:,} B{split}"
        )
    lines.append(
        f"budget: {summary['raw_bytes']:,} / {summary['total_budget_bytes']:,} B used, "
        f"headroom={summary['budget_headroom_bytes']:,} B; max entry "
        f"{summary['max_entry_raw_bytes']:,} B ({summary['max_entry_path']})"
    )
    lines.append(
        f"excluded: {summary['excluded_entries']} non-game/editor-only assets "
        f"({summary['excluded']}); metadata-only uassets ignored={summary['metadata_only_assets']}"
    )
    if summary["stale_pcm_removed"]:
        lines.append(f"removed stale PCM files: {len(summary['stale_pcm_removed'])}")
    if summary["stale_pcm_files"]:
        lines.append(
            f"warning: {len(summary['stale_pcm_files'])} stale PCM file(s) left in out-dir; "
            "rerun with --clean"
        )
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=(
            "Convert e03 decoded audio WAVs into raw PCM s16le payloads and a "
            "dg.asset-fragment/1 fragment (task x02)."
        )
    )
    ap.add_argument(
        "--decoded-dir",
        default=str(DEFAULT_DECODED_DIR),
        help="e03 decoded WAV tree (default: %(default)s)",
    )
    ap.add_argument(
        "--out-dir",
        default=str(DEFAULT_OUT_DIR),
        help="runtime PCM payload output directory (default: %(default)s)",
    )
    ap.add_argument(
        "--manifest",
        default=str(DEFAULT_EXTRACTED_MANIFEST),
        help="e03 extracted_manifest.json (default: %(default)s)",
    )
    ap.add_argument(
        "--cue-manifest",
        "--cues",
        dest="cue_manifest",
        default=str(DEFAULT_CUE_MANIFEST),
        help=(
            "g05 audio_cue_manifest.json or b12 audio_cues.json (default: %(default)s)"
        ),
    )
    ap.add_argument(
        "--fragment",
        default=str(DEFAULT_FRAGMENT),
        help="output dg.asset-fragment/1 JSON (default: %(default)s)",
    )
    ap.add_argument(
        "--source-root",
        default=None,
        help=(
            "source_root written to the fragment (default: absolute --out-dir). "
            "Relative payload paths are resolved against this root or builder --source-root."
        ),
    )
    ap.add_argument(
        "--generated-utc",
        default=None,
        help="optional informational generated_utc value (omitted by default for determinism)",
    )
    ap.add_argument(
        "--clean",
        action="store_true",
        help="remove stale *.pcm files under --out-dir that are not in the current plan",
    )
    ap.add_argument(
        "--total-budget-bytes",
        type=int,
        default=TOTAL_BUDGET_BYTES,
        help="hard total raw PCM budget in bytes (default: %(default)s = 2.5 GiB)",
    )
    ap.add_argument("--json", action="store_true", help="print machine-readable JSON summary")
    ap.add_argument("--quiet", action="store_true", help="suppress non-error output")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    try:
        summary = convert_audio(
            decoded_dir=Path(args.decoded_dir),
            out_dir=Path(args.out_dir),
            extracted_manifest_path=Path(args.manifest),
            cue_manifest_path=Path(args.cue_manifest),
            fragment_path=Path(args.fragment),
            source_root=args.source_root,
            generated_utc=args.generated_utc,
            clean=args.clean,
            total_budget_bytes=args.total_budget_bytes,
        )
    except ConversionError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if not args.quiet:
        if args.json:
            print(json.dumps(summary, indent=2, sort_keys=True))
        else:
            print(_format_human_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
