#!/usr/bin/env python3
"""build_manifest.py - merge converter fragments into a dg.asset-manifest/1 manifest
and build .dgpack bundles through tools/assets/dgpack.py.

Pipeline (see docs/formats/asset_fragment.md):

  1. Load one or more `dg.asset-fragment/1` JSON fragments emitted by converters
     (textures e01, fonts e02, audio e03, video e04, localization e07, gameplay
     e08, ...). Every entry references a converted payload file (`source`).
  2. Merge entries, collapse exact duplicates, reject conflicting duplicates and
     invalid entries (paths, alignment, codec policy, compression threshold,
     streaming/loose rules, dependencies/cycles, budgets).
  3. Assign deterministic pack ids, pack alignment (max entry align), payload
     order (ascending canonical path, matching dgpack v1.0) and offsets.
  4. Optionally write the intermediate `dgpack-manifest-v1` pack manifests
     (`--emit-pack-manifests DIR`) and invoke tools/assets/dgpack.py pack to build
     .dgpack files (default), then read the actual pack indexes back so the
     manifest offsets/sizes/sha256 match the generated packs byte-for-byte.
  5. Stage loose video payloads under the asset root, assemble the manifest,
     validate it with tools/ps4/validate_asset_manifest.py (schema + semantics,
     including pack size/sha256) before writing it atomically as compact JSON.
  6. With --verify, re-run the validator with --root --verify-payloads, run
     dgpack.verify_pack_file on every pack and cross-check pack indexes against
     the manifest entries.

Examples (PowerShell):

  python tools/assets/build_manifest.py `
      --fragment analysis/textures/texture_fragment.json `
      --fragment analysis/fonts/font_fragment.json `
      --fragment analysis/audio/audio_fragment.json `
      --fragment analysis/text/localization_fragment.json `
      --fragment analysis/gameplay/gameplay_fragment.json `
      --out build/assets/manifest.json --build-id local-dev --verify

  python tools/assets/build_manifest.py --manifest build/assets/manifest.json `
      --assets-root build/assets --verify

Exit codes: 0 = success/valid, 1 = validation/build/verification failure.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any

TOOL_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOL_DIR.parents[1]
# Import the canonical dgpack tooling and the manifest validator without requiring
# installation or PYTHONPATH tweaks.
for _p in (str(TOOL_DIR), str(REPO_ROOT / "tools" / "ps4")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dgpack as dgpack_mod  # noqa: E402  (tools/assets/dgpack.py)
import validate_asset_manifest as validator_mod  # noqa: E402

DEFAULT_SCHEMA = REPO_ROOT / "docs" / "ps4" / "asset_manifest.schema.json"
DEFAULT_DGPACK_SCRIPT = TOOL_DIR / "dgpack.py"

FRAGMENT_SCHEMA = "dg.asset-fragment/1"
MANIFEST_SCHEMA = "dg.asset-manifest/1"
GAME_ID = "drunken-goddess-reflux"
ASSET_ROOT = "/app0/assets"
GENERATOR = "tools/assets/build_manifest.py/1.0"

MAX_PACK_BYTES = 2 * 1024 * 1024 * 1024          # schema pack maximum (2 GiB)
MAX_TOTAL_BYTES = 2684354560                     # pipeline converted-payload ceiling (2.5 GiB)
MAX_PACKS = 64                                   # schema packs maxItems
MAX_RAW_SIZE = 1 << 30                           # dgpack per-entry raw size cap (1 GiB)
MAX_PATH_LEN = 120
MAX_SEGMENT_LEN = 64
DEFAULT_SPLIT_THRESHOLD = 1610612736             # 1.5 GiB target pack size
DEFAULT_BUILD_ID = "dev"
DEFAULT_ZLIB_LEVEL = 6
ZLIB_SAVINGS_NUM = 9                             # accept zlib when size <= 0.9 * raw_size
ZLIB_SAVINGS_DEN = 10

PATH_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
FORMAT_RE = re.compile(r"^[a-z0-9][a-z0-9_+-]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
BUILD_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
PACK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")

RESERVED_DOS_NAMES = {
    "con", "prn", "aux", "nul",
    *{f"com{i}" for i in range(1, 10)},
    *{f"lpt{i}" for i in range(1, 10)},
}

VALID_TYPES = ("texture", "audio", "video", "data", "font", "shader", "raw")
TYPE_RANK = {t: i for i, t in enumerate(VALID_TYPES)}
VALID_RESIDENCIES = ("resident", "preload", "ondemand", "stream")
RESIDENCY_RANK = {r: i for i, r in enumerate(VALID_RESIDENCIES)}
ALIGNMENTS = (16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536)

STREAM_TYPES = {"texture", "audio", "video", "raw"}
ZLIB_RESIDENCIES = {"preload", "ondemand"}
ZLIB_TYPES = {"data", "font", "shader", "raw", "texture"}
# `auto` attempts zlib only for data-like payloads; GPU textures default to
# codec=none (pipeline section 6.1) unless the converter explicitly asks for
# codec=zlib on an eligible preload/ondemand texture.
AUTO_ZLIB_TYPES = {"data", "font", "shader", "raw"}

FRAGMENT_TOP_KEYS = {"schema", "producer", "source_root", "generated_utc", "notes", "entries"}
FRAGMENT_ENTRY_KEYS = {
    "path", "type", "format", "source", "residency", "priority", "meta",
    "align", "codec", "storage", "gpu_direct", "chunk_size", "deps",
    "sha256", "raw_size", "note",
}

# Manifest asset type -> dgpack entry type name (dgpack types: texture, audio,
# video, data, font, text, other).
DGPACK_TYPE = {
    "texture": "texture",
    "audio": "audio",
    "video": "video",
    "data": "data",
    "font": "font",
    "shader": "other",
    "raw": "other",
}

# Pack groups assigned by the builder: base pack id -> (kind, priority).
PACK_META: dict[str, tuple[str, int]] = {
    "core": ("core", 0),
    "ui": ("ui", 32),
    "fonts": ("font", 32),
    "data": ("data", 32),
    "shaders": ("misc", 32),
    "audio_bgm": ("audio", 96),
    "audio_voice": ("audio", 96),
    "audio_se": ("audio", 96),
    "audio": ("audio", 96),
    "textures": ("texture", 128),
    "misc": ("misc", 160),
}

DEFAULT_IO_HINTS = {"default_chunk_bytes": 262144, "worker_threads": 2, "max_open_fds": 32}


class BuildError(Exception):
    """Raised for any fragment, build, validation or verification error."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _path_problem(path: str) -> str | None:
    """Return a human reason when path violates the manifest idpath rules."""
    if not isinstance(path, str) or not path:
        return "path must be a non-empty string"
    if len(path) < 3:
        return "path shorter than 3 chars (idpath minLength)"
    if len(path) > MAX_PATH_LEN:
        return f"path longer than {MAX_PATH_LEN} chars"
    if not PATH_RE.match(path):
        return "path must be lowercase ASCII [a-z0-9._-] segments separated by '/'"
    for seg in path.split("/"):
        if len(seg) > MAX_SEGMENT_LEN:
            return f"path segment {seg!r} longer than {MAX_SEGMENT_LEN} chars"
        if seg.endswith("."):
            return f"path segment {seg!r} ends with '.' (unsafe on FAT32/Windows)"
        stem = seg.split(".", 1)[0]
        if stem in RESERVED_DOS_NAMES:
            return f"path segment {seg!r} uses reserved DOS device name {stem!r}"
    return None


def _zlib_compress_bytes(raw: bytes, level: int) -> bytes:
    """Same zlib parameters as dgpack.py's default-strategy compression."""
    compressor = zlib.compressobj(level, zlib.DEFLATED, 15, 8, zlib.Z_DEFAULT_STRATEGY)
    return compressor.compress(raw) + compressor.flush()


def _zlib_saves_enough(compressed_len: int, raw_len: int) -> bool:
    """Pipeline rule: compressed must shrink at least 10% (and strictly)."""
    return (
        compressed_len >= 1
        and compressed_len < raw_len
        and compressed_len * ZLIB_SAVINGS_DEN <= raw_len * ZLIB_SAVINGS_NUM
    )


def _classify_pack(etype: str, residency: str, path: str) -> str:
    if residency == "resident":
        return "core"
    if etype == "texture":
        if path.startswith("textures/ui/") or path.startswith("ui/"):
            return "ui"
        return "textures"
    if etype == "audio":
        if path.startswith("audio/bgm/"):
            return "audio_bgm"
        if path.startswith("audio/voice/"):
            return "audio_voice"
        if path.startswith("audio/se/"):
            return "audio_se"
        return "audio"
    if etype == "data":
        return "data"
    if etype == "font":
        return "fonts"
    if etype == "shader":
        return "shaders"
    if etype == "raw":
        return "misc"
    raise BuildError(f"no pack rule for type {etype!r}")


def _resolve_align(
    etype: str,
    residency: str,
    gpu_direct: bool,
    requested: Any,
    min_align: int,
) -> int:
    if etype == "texture":
        base = 256 if gpu_direct else 16
    elif etype == "audio":
        base = 4096 if residency == "stream" else 256
    elif etype == "video":
        base = 4096
    else:
        base = 16
    if residency == "stream":
        base = max(base, 4096)
    if gpu_direct:
        base = max(base, 256)
    base = max(base, min_align)
    if requested is None:
        return base
    if isinstance(requested, bool) or not isinstance(requested, int) or requested not in ALIGNMENTS:
        raise BuildError(f"align {requested!r} must be a power of two in [16, 65536]")
    if requested < min_align:
        raise BuildError(
            f"align {requested} is below alignment_policy.min_entry_alignment {min_align}"
        )
    if gpu_direct and requested < 256:
        raise BuildError(f"align {requested} is below required minimum 256 for gpu_direct textures")
    if residency == "stream" and requested < 4096:
        raise BuildError(
            f"align {requested} is below required minimum 4096 for residency=stream"
        )
    return requested


# ---------------------------------------------------------------------------
# Fragment parsing / normalisation
# ---------------------------------------------------------------------------


def _normalize_entry(
    producer: str,
    source_base: Path,
    item: Any,
    min_align: int,
    zlib_level: int,
) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise BuildError("entry must be a JSON object")
    extra = sorted(set(item) - FRAGMENT_ENTRY_KEYS)
    if extra:
        raise BuildError(f"unknown entry field(s): {', '.join(extra)}")
    note = item.get("note")
    if note is not None and not isinstance(note, str):
        raise BuildError("note must be a string")

    path = item.get("path")
    if not isinstance(path, str) or not path:
        raise BuildError("missing/invalid 'path'")
    prob = _path_problem(path)
    if prob:
        raise BuildError(f"path {path!r} is not canonical: {prob}")

    etype = item.get("type")
    if etype not in VALID_TYPES:
        raise BuildError(f"invalid type {etype!r} (expected one of {', '.join(VALID_TYPES)})")

    fmt = item.get("format")
    if not isinstance(fmt, str) or len(fmt) > 32 or FORMAT_RE.match(fmt) is None:
        raise BuildError(
            f"invalid format {fmt!r} (expected [a-z0-9][a-z0-9_+-]*, max 32 chars)"
        )

    residency = item.get("residency")
    if residency not in RESIDENCY_RANK:
        raise BuildError(
            f"invalid residency {residency!r} (expected one of {', '.join(VALID_RESIDENCIES)})"
        )

    priority = item.get("priority")
    if isinstance(priority, bool) or not isinstance(priority, int) or not 0 <= priority <= 255:
        raise BuildError(f"priority must be an integer in [0, 255], got {priority!r}")

    meta = item.get("meta")
    if not isinstance(meta, dict):
        raise BuildError("meta must be a JSON object")

    source = item.get("source")
    if not isinstance(source, str) or not source.strip():
        raise BuildError("missing/invalid 'source'")
    src = Path(source)
    if not src.is_absolute():
        src = source_base / src
    src = src.resolve()
    if not src.is_file():
        raise BuildError(f"source file not found: {src}")
    try:
        raw = src.read_bytes()
    except OSError as exc:
        raise BuildError(f"cannot read source {src}: {exc}") from exc
    raw_size = len(raw)
    if raw_size == 0:
        raise BuildError(
            f"source payload is empty (0 bytes): {src} (manifest schema requires size >= 1)"
        )
    if raw_size > MAX_RAW_SIZE:
        raise BuildError(
            f"source payload {raw_size} bytes exceeds dgpack 1 GiB raw entry cap ({MAX_RAW_SIZE})"
        )
    sha = _sha256_bytes(raw)

    expect_sha = item.get("sha256")
    if expect_sha is not None:
        if not isinstance(expect_sha, str) or SHA256_RE.match(expect_sha) is None:
            raise BuildError(f"invalid expected sha256 {expect_sha!r}")
        if expect_sha != sha:
            raise BuildError(f"source sha256 {sha} != expected {expect_sha}")

    expect_raw = item.get("raw_size")
    if expect_raw is not None:
        if isinstance(expect_raw, bool) or not isinstance(expect_raw, int) or expect_raw < 1:
            raise BuildError(f"invalid expected raw_size {expect_raw!r}")
        if expect_raw != raw_size:
            raise BuildError(f"source size {raw_size} != expected raw_size {expect_raw}")

    storage = item.get("storage", "pack")
    if storage not in ("pack", "loose"):
        raise BuildError(f"invalid storage {storage!r} (expected 'pack' or 'loose')")

    gpu_direct = item.get("gpu_direct", False)
    if not isinstance(gpu_direct, bool):
        raise BuildError(f"gpu_direct must be a boolean, got {gpu_direct!r}")

    chunk_size = item.get("chunk_size")
    if chunk_size is not None:
        if (
            isinstance(chunk_size, bool)
            or not isinstance(chunk_size, int)
            or not 4096 <= chunk_size <= 16777216
        ):
            raise BuildError(
                f"chunk_size must be an integer in [4096, 16777216], got {chunk_size!r}"
            )

    raw_deps = item.get("deps")
    deps: list[str] = []
    if raw_deps is not None:
        if not isinstance(raw_deps, list) or len(raw_deps) > 64:
            raise BuildError("deps must be an array of at most 64 paths")
        for dep in raw_deps:
            if not isinstance(dep, str):
                raise BuildError("deps entries must be strings")
            dprob = _path_problem(dep)
            if dprob:
                raise BuildError(f"dependency {dep!r} is not canonical: {dprob}")
            if dep == path:
                raise BuildError(f"dependency {dep!r} is on itself")
            if dep in deps:
                raise BuildError(f"duplicate dependency {dep!r}")
            deps.append(dep)

    codec_req = item.get("codec", "auto")
    if codec_req not in ("auto", "none", "zlib"):
        raise BuildError(f"invalid codec {codec_req!r} (expected 'auto', 'none' or 'zlib')")

    if gpu_direct and etype != "texture":
        raise BuildError("gpu_direct is only allowed for type 'texture'")

    if storage == "loose":
        if etype != "video":
            raise BuildError(
                "storage=loose is only allowed for type 'video' (loose files are reserved for movies)"
            )
        if residency != "ondemand":
            raise BuildError("storage=loose requires residency='ondemand'")
        if codec_req == "zlib":
            raise BuildError("storage=loose requires codec='none'")
        codec = "none"
        stored_est = raw_size
    else:
        if residency == "stream":
            if etype not in STREAM_TYPES:
                raise BuildError(f"residency=stream is not allowed for type {etype!r}")
            if codec_req == "zlib":
                raise BuildError("residency=stream requires codec=none")
            if chunk_size is None:
                raise BuildError("residency=stream requires chunk_size (integer 4096..16777216)")
        if codec_req == "none" or residency == "stream":
            codec = "none"
            stored_est = raw_size
        else:
            eligible = residency in ZLIB_RESIDENCIES and etype in ZLIB_TYPES
            if codec_req == "zlib":
                if not eligible:
                    raise BuildError(
                        f"codec=zlib is not allowed for residency={residency!r} / type={etype!r} "
                        "(schema allows preload/ondemand + data/font/shader/raw/texture)"
                    )
                comp_len = len(_zlib_compress_bytes(raw, zlib_level))
                if not _zlib_saves_enough(comp_len, raw_size):
                    raise BuildError(
                        f"codec=zlib requested but zlib output {comp_len} bytes does not "
                        f"save >= 10% vs raw {raw_size} bytes"
                    )
                codec = "zlib"
                stored_est = comp_len
            else:  # auto
                if eligible and etype in AUTO_ZLIB_TYPES:
                    comp_len = len(_zlib_compress_bytes(raw, zlib_level))
                    if _zlib_saves_enough(comp_len, raw_size):
                        codec = "zlib"
                        stored_est = comp_len
                    else:
                        codec = "none"
                        stored_est = raw_size
                else:
                    codec = "none"
                    stored_est = raw_size

    align = _resolve_align(etype, residency, gpu_direct, item.get("align"), min_align)

    return {
        "path": path,
        "type": etype,
        "format": fmt,
        "storage": storage,
        "residency": residency,
        "priority": priority,
        "align": align,
        "gpu_direct": gpu_direct,
        "chunk_size": chunk_size,
        "deps": sorted(deps),
        "meta": meta,
        "codec": codec,
        "raw_size": raw_size,
        "size": 0,           # filled from pack index (or raw_size for loose)
        "offset": None,
        "sha256": sha,
        "stored_est": stored_est,
        "source": str(src),
        "producer": producer,
    }


def parse_fragment_file(
    fragment_path: Path,
    *,
    source_root_override: Path | None,
    min_align: int,
    zlib_level: int,
) -> tuple[str, list[dict[str, Any]]]:
    """Parse one dg.asset-fragment/1 file; returns (producer, normalized entries)."""
    try:
        text = fragment_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise BuildError(f"{fragment_path}: cannot read fragment: {exc}") from exc
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BuildError(f"{fragment_path}: invalid JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise BuildError(f"{fragment_path}: fragment root must be a JSON object")
    unknown = sorted(set(doc) - FRAGMENT_TOP_KEYS)
    if unknown:
        raise BuildError(f"{fragment_path}: unknown top-level field(s): {', '.join(unknown)}")
    if doc.get("schema") != FRAGMENT_SCHEMA:
        raise BuildError(
            f"{fragment_path}: unsupported fragment schema {doc.get('schema')!r} "
            f"(expected {FRAGMENT_SCHEMA!r})"
        )
    producer = doc.get("producer")
    if not isinstance(producer, str) or not producer.strip() or len(producer) > 128:
        raise BuildError(f"{fragment_path}: 'producer' must be a non-empty string (<=128 chars)")
    raw_entries = doc.get("entries")
    if not isinstance(raw_entries, list):
        raise BuildError(f"{fragment_path}: 'entries' must be a list")

    if source_root_override is not None:
        source_base = source_root_override.resolve()
    else:
        declared_root = doc.get("source_root")
        if declared_root is not None:
            if not isinstance(declared_root, str) or not declared_root.strip():
                raise BuildError(f"{fragment_path}: 'source_root' must be a non-empty string")
            base = Path(declared_root)
            if not base.is_absolute():
                base = fragment_path.resolve().parent / base
            source_base = base.resolve()
        else:
            source_base = fragment_path.resolve().parent

    records: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_entries):
        display = item.get("path") if isinstance(item, dict) else None
        try:
            records.append(
                _normalize_entry(producer, source_base, item, min_align, zlib_level)
            )
        except BuildError as exc:
            raise BuildError(f"{fragment_path}: entries[{idx}] ({display!r}): {exc}") from exc
    return producer, records


# ---------------------------------------------------------------------------
# Merge / dedup / dependency checks
# ---------------------------------------------------------------------------


def _fingerprint(rec: dict[str, Any]) -> dict[str, Any]:
    """Semantic fields used for duplicate detection (excludes source path/producer)."""
    return {
        "path": rec["path"],
        "type": rec["type"],
        "format": rec["format"],
        "storage": rec["storage"],
        "residency": rec["residency"],
        "priority": rec["priority"],
        "align": rec["align"],
        "gpu_direct": rec["gpu_direct"],
        "chunk_size": rec["chunk_size"],
        "deps": list(rec["deps"]),
        "meta": json.dumps(rec["meta"], sort_keys=True, separators=(",", ":")),
        "codec": rec["codec"],
        "raw_size": rec["raw_size"],
        "sha256": rec["sha256"],
    }


def merge_records(records: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], int]:
    """Sort + deduplicate entries by path; exact duplicates collapse, conflicts fail."""
    by_path: dict[str, dict[str, Any]] = {}
    duplicates_removed = 0
    for rec in sorted(records, key=lambda r: (r["path"], r["producer"], r["source"])):
        path = rec["path"]
        prev = by_path.get(path)
        if prev is None:
            by_path[path] = rec
            continue
        fp_prev = _fingerprint(prev)
        fp_new = _fingerprint(rec)
        if fp_prev == fp_new:
            duplicates_removed += 1
            continue
        diffs = [k for k in sorted(fp_prev) if fp_prev[k] != fp_new[k]]
        raise BuildError(
            f"conflicting duplicate entry '{path}': fields differ between "
            f"'{prev['producer']}' and '{rec['producer']}': {', '.join(diffs)}"
        )
    return by_path, duplicates_removed


def check_dependencies(by_path: dict[str, dict[str, Any]]) -> None:
    paths = set(by_path)
    for path in sorted(by_path):
        for dep in by_path[path]["deps"]:
            if dep not in paths:
                raise BuildError(f"entry '{path}': dependency '{dep}' is not in merged entries")
    state: dict[str, int] = {}

    def visit(node: str, stack: list[str]) -> None:
        state[node] = 1
        stack.append(node)
        for dep in by_path[node]["deps"]:
            if state.get(dep) == 1:
                cycle = stack[stack.index(dep):] + [dep]
                raise BuildError("dependency cycle: " + " -> ".join(cycle))
            if state.get(dep, 0) == 0:
                visit(dep, stack)
        stack.pop()
        state[node] = 2

    for node in sorted(by_path):
        if state.get(node, 0) == 0:
            visit(node, [])


# ---------------------------------------------------------------------------
# Pack planning
# ---------------------------------------------------------------------------


def plan_packs(
    by_path: dict[str, dict[str, Any]],
    *,
    split_threshold: int,
) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for rec in by_path.values():
        if rec["storage"] != "pack":
            continue
        base = _classify_pack(rec["type"], rec["residency"], rec["path"])
        groups.setdefault(base, []).append(rec)

    packs: list[dict[str, Any]] = []
    for base in sorted(groups, key=lambda b: (PACK_META[b][1], b)):
        entries = sorted(groups[base], key=lambda r: r["path"].encode("ascii"))
        chunks: list[list[dict[str, Any]]] = []
        current: list[dict[str, Any]] = []
        current_est = 0
        for rec in entries:
            est = rec["stored_est"] + rec["align"] + 48 + len(rec["path"]) + 16
            if current and current_est + est > split_threshold:
                chunks.append(current)
                current = []
                current_est = 0
            current.append(rec)
            current_est += est
        if current:
            chunks.append(current)
        kind, priority = PACK_META[base]
        for ci, chunk in enumerate(chunks):
            pid = base if len(chunks) == 1 else f"{base}_{ci}"
            if len(pid) > 32 or PACK_ID_RE.match(pid) is None:
                raise BuildError(f"generated pack id {pid!r} is invalid (pattern [a-z0-9_], <=32)")
            alignment = max(r["align"] for r in chunk)
            for rec in chunk:
                rec["pack_id"] = pid
            packs.append(
                {
                    "id": pid,
                    "kind": kind,
                    "priority": priority,
                    "alignment": alignment,
                    "entries": chunk,
                }
            )
    if len(packs) > MAX_PACKS:
        raise BuildError(f"pack count {len(packs)} exceeds schema maxItems {MAX_PACKS}")
    packs.sort(key=lambda p: (p["priority"], p["id"]))
    return packs


# ---------------------------------------------------------------------------
# dgpack pack manifests, invocation, index reading
# ---------------------------------------------------------------------------


def _build_pack_manifest_doc(
    pack: dict[str, Any], manifest_dir: Path, zlib_level: int
) -> dict[str, Any]:
    entries = []
    for rec in sorted(pack["entries"], key=lambda r: r["path"].encode("ascii")):
        src = Path(rec["source"])
        try:
            rel = os.path.relpath(src, manifest_dir)
        except ValueError:  # different drive on Windows; keep absolute path
            rel = str(src)
        rel = rel.replace("\\", "/")
        entries.append(
            {
                "path": rec["path"],
                "type": DGPACK_TYPE[rec["type"]],
                "source": rel,
                "compression": "zlib" if rec["codec"] == "zlib" else "stored",
            }
        )
    return {
        "format": dgpack_mod.MANIFEST_FORMAT,
        "alignment": pack["alignment"],
        "zlib_level": zlib_level,
        "entries": entries,
    }


def _invoke_dgpack_pack(pack: dict[str, Any], dgpack_script: Path) -> dict[str, Any]:
    cmd = [
        sys.executable,
        str(dgpack_script),
        "pack",
        str(pack["manifest_path"]),
        "-o",
        str(pack["output_path"]),
        "--json",
    ]
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise BuildError(f"dgpack.py pack failed for pack '{pack['id']}': {detail}")
    try:
        summary = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise BuildError(
            f"dgpack.py pack returned unparsable JSON for pack '{pack['id']}': {exc}"
        ) from exc
    if not isinstance(summary, dict) or "sha256" not in summary or "total_size" not in summary:
        raise BuildError(f"dgpack.py pack summary for pack '{pack['id']}' is incomplete")
    return summary


def read_pack_index(pack_path: Path) -> tuple[dict[str, dict[str, Any]], int, str]:
    """Read a .dgpack header/index (not payloads) and hash the file.

    Returns (entries_by_path, file_size, file_sha256). Mirrors the canonical
    v1.0 index layout from docs/formats/dgpack.md; payload CRCs/decompression are
    verified separately by dgpack.verify_pack_file during --verify.
    """
    try:
        size = pack_path.stat().st_size
        with pack_path.open("rb") as fh:
            header = fh.read(dgpack_mod.HEADER_SIZE)
            if len(header) != dgpack_mod.HEADER_SIZE:
                raise BuildError(f"pack {pack_path} is shorter than the 64-byte header")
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
            ) = dgpack_mod.HEADER_STRUCT.unpack(header)
            if magic != dgpack_mod.MAGIC:
                raise BuildError(f"pack {pack_path}: bad magic")
            if (major, minor) != (dgpack_mod.VERSION_MAJOR, dgpack_mod.VERSION_MINOR):
                raise BuildError(f"pack {pack_path}: unsupported version {major}.{minor}")
            if header_size != dgpack_mod.HEADER_SIZE:
                raise BuildError(f"pack {pack_path}: bad header_size {header_size}")
            if dgpack_mod.crc32_ieee(header[:60]) != header_crc:
                raise BuildError(f"pack {pack_path}: header CRC-32 mismatch")
            if reserved != 0 or flags & ~dgpack_mod.KNOWN_FLAGS:
                raise BuildError(f"pack {pack_path}: reserved/flags field invalid")
            if total_size != size:
                raise BuildError(
                    f"pack {pack_path}: total_size {total_size} != file size {size}"
                )
            if index_offset < dgpack_mod.HEADER_SIZE or index_offset % 8 != 0:
                raise BuildError(f"pack {pack_path}: invalid index_offset {index_offset}")
            if index_size < dgpack_mod.INDEX_HEADER_SIZE or index_offset + index_size > size:
                raise BuildError(f"pack {pack_path}: index does not fit in file")
            fh.seek(index_offset)
            index = fh.read(index_size)
    except OSError as exc:
        raise BuildError(f"cannot read pack {pack_path}: {exc}") from exc

    if len(index) != index_size:
        raise BuildError(f"pack {pack_path}: short index read")
    if dgpack_mod.crc32_ieee(index) != index_crc:
        raise BuildError(f"pack {pack_path}: index CRC-32 mismatch")
    idx_count, path_blob_size, entry_size, idx_reserved = dgpack_mod.INDEX_HEADER_STRUCT.unpack_from(
        index, 0
    )
    if idx_reserved != 0 or entry_size != dgpack_mod.ENTRY_SIZE:
        raise BuildError(f"pack {pack_path}: bad index header")
    if idx_count != entry_count:
        raise BuildError(f"pack {pack_path}: index entry count differs from header")
    path_blob_offset = dgpack_mod.INDEX_HEADER_SIZE + entry_count * dgpack_mod.ENTRY_SIZE
    if path_blob_offset + path_blob_size != index_size:
        raise BuildError(f"pack {pack_path}: path_blob_size does not match index_size")

    entries: dict[str, dict[str, Any]] = {}
    for i in range(entry_count):
        base = dgpack_mod.INDEX_HEADER_SIZE + i * dgpack_mod.ENTRY_SIZE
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
        ) = dgpack_mod.ENTRY_STRUCT.unpack_from(index, base)
        if entry_flags != 0 or entry_reserved != 0:
            raise BuildError(f"pack {pack_path}: entry {i} has non-zero flags/reserved")
        if (
            path_offset < path_blob_offset
            or path_offset + path_length > index_size
            or path_length < 1
            or path_length > dgpack_mod.MAX_PATH_LEN
        ):
            raise BuildError(f"pack {pack_path}: entry {i} path out of range")
        path_text = bytes(index[path_offset:path_offset + path_length]).decode("ascii")
        if compression_id not in dgpack_mod.COMPRESSION_NAMES:
            raise BuildError(f"pack {pack_path}: entry {path_text!r} compression invalid")
        entries[path_text] = {
            "offset": offset,
            "stored_size": stored_size,
            "raw_size": raw_size,
            "compression": dgpack_mod.COMPRESSION_NAMES[compression_id],
            "type_id": type_id,
            "crc32": entry_crc,
        }
    return entries, size, _sha256_file(pack_path)


# ---------------------------------------------------------------------------
# Manifest assembly / verification
# ---------------------------------------------------------------------------


def _manifest_entry(rec: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "path": rec["path"],
        "type": rec["type"],
        "format": rec["format"],
        "storage": rec["storage"],
    }
    if rec["storage"] == "pack":
        out["pack"] = rec["pack_id"]
        out["offset"] = rec["offset"]
    out["size"] = rec["size"]
    out["raw_size"] = rec["raw_size"]
    out["codec"] = rec["codec"]
    out["align"] = rec["align"]
    out["residency"] = rec["residency"]
    out["priority"] = rec["priority"]
    if rec["gpu_direct"]:
        out["gpu_direct"] = True
    if rec["chunk_size"] is not None:
        out["chunk_size"] = rec["chunk_size"]
    out["sha256"] = rec["sha256"]
    if rec["deps"]:
        out["deps"] = list(rec["deps"])
    out["meta"] = rec["meta"]
    return out


def _estimate_layout(packs: list[dict[str, Any]]) -> None:
    """Fill placeholder offsets/sizes/bytes/sha so a dry manifest can be validated
    against the schema and semantic rules before any pack is actually built."""
    for pack in packs:
        alignment = pack["alignment"]
        cursor = dgpack_mod.HEADER_SIZE
        for rec in sorted(pack["entries"], key=lambda r: r["path"].encode("ascii")):
            offset = (cursor + alignment - 1) // alignment * alignment
            if offset % rec["align"] != 0:  # pragma: no cover - align divides pack align
                raise BuildError(
                    f"internal: planned offset {offset} not aligned to {rec['align']}"
                )
            rec["offset"] = offset
            rec["size"] = rec["stored_est"]
            cursor = offset + rec["stored_est"]
        pack["bytes"] = max(cursor, 1)
        pack["sha256"] = "0" * 64


def _assemble_manifest_doc(
    args: argparse.Namespace,
    generated_utc: str,
    by_path: dict[str, dict[str, Any]],
    packs: list[dict[str, Any]],
) -> dict[str, Any]:
    packs_out = [
        {
            "id": p["id"],
            "path": f"packs/{p['id']}.dgpack",
            "kind": p["kind"],
            "bytes": p["bytes"],
            "sha256": p["sha256"],
            "priority": p["priority"],
        }
        for p in sorted(packs, key=lambda p: (p["priority"], p["id"]))
    ]
    entries_sorted = sorted(
        by_path.values(),
        key=lambda r: (
            r["priority"],
            RESIDENCY_RANK[r["residency"]],
            TYPE_RANK[r["type"]],
            r["path"].encode("ascii"),
        ),
    )
    return {
        "schema": MANIFEST_SCHEMA,
        "manifest_version": args.manifest_version,
        "game_id": GAME_ID,
        "build_id": args.build_id,
        "generated_utc": generated_utc,
        "generator": args.generator,
        "asset_root": ASSET_ROOT,
        "byte_order": "little",
        "alignment_policy": {
            "min_entry_alignment": args.min_align,
            "page_alignment": 4096,
            "direct_memory_alignment": args.direct_memory_align,
        },
        "io_hints": {
            "default_chunk_bytes": args.default_chunk_bytes,
            "worker_threads": args.worker_threads,
            "max_open_fds": args.max_open_fds,
        },
        "packs": packs_out,
        "entries": [_manifest_entry(r) for r in entries_sorted],
    }


def _validate_manifest_doc(
    manifest: dict[str, Any],
    schema_path: Path,
    assets_root: Path | None,
    *,
    verify_payloads: bool,
    use_jsonschema: bool,
) -> list[str]:
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BuildError(f"cannot read manifest schema {schema_path}: {exc}") from exc
    schema_errors = validator_mod.validate_with_builtin(manifest, schema)
    if use_jsonschema:
        js_errors = validator_mod.validate_with_jsonschema(manifest, schema)
        if js_errors:
            for err in js_errors:
                if err not in schema_errors:
                    schema_errors.append(err)
    semantic_errors = validator_mod.validate_semantics(
        manifest, root=assets_root, verify_payloads=verify_payloads
    )
    return schema_errors + semantic_errors


def verify_manifest_output(
    manifest_path: Path,
    assets_root: Path,
    schema_path: Path,
    *,
    use_jsonschema: bool = True,
) -> tuple[list[str], dict[str, Any]]:
    """Full verification: validator with root+payloads, dgpack verify, cross-checks."""
    try:
        manifest, schema_errors, semantic_errors = validator_mod.load_and_validate(
            manifest_path,
            schema_path=schema_path,
            root=assets_root,
            verify_payloads=True,
            use_jsonschema=use_jsonschema,
        )
    except (OSError, json.JSONDecodeError, validator_mod.SchemaError) as exc:
        return [f"cannot load manifest {manifest_path}: {exc}"], {}

    errors: list[str] = list(schema_errors) + list(semantic_errors)
    packs_summary: list[dict[str, Any]] = []
    entries_by_path: dict[str, dict[str, Any]] = {}
    for entry in manifest.get("entries", []):
        if isinstance(entry, dict) and isinstance(entry.get("path"), str):
            entries_by_path[entry["path"]] = entry

    for pack in manifest.get("packs", []):
        if not isinstance(pack, dict):
            continue
        pid = pack.get("id")
        rel = pack.get("path", "")
        pack_path = assets_root / rel
        try:
            result = dgpack_mod.verify_pack_file(pack_path)
        except Exception as exc:  # DgpackError / OSError / Exception subclasses
            errors.append(f"pack {pid!r}: dgpack.py verify failed for {pack_path}: {exc}")
            continue
        summary = result["summary"]
        header = result["header"]
        if summary["sha256"] != pack.get("sha256"):
            errors.append(
                f"pack {pid!r}: file sha256 {summary['sha256']} != manifest {pack.get('sha256')}"
            )
        if header["total_size"] != pack.get("bytes"):
            errors.append(
                f"pack {pid!r}: file bytes {header['total_size']} != manifest {pack.get('bytes')}"
            )
        actual = {e["path"]: e for e in result["entries"]}
        expected = {
            p: e
            for p, e in entries_by_path.items()
            if e.get("storage") == "pack" and e.get("pack") == pid
        }
        if set(actual) != set(expected):
            missing = sorted(set(expected) - set(actual))
            extra = sorted(set(actual) - set(expected))
            errors.append(
                f"pack {pid!r}: entry path set differs from manifest "
                f"(missing={missing[:5]}, extra={extra[:5]})"
            )
        for p in sorted(set(actual) & set(expected)):
            a = actual[p]
            e = expected[p]
            expected_codec = "zlib" if e.get("codec") == "zlib" else "stored"
            if a["compression"] != expected_codec:
                errors.append(
                    f"pack {pid!r} entry '{p}': pack compression {a['compression']!r} "
                    f"!= manifest codec {e.get('codec')!r}"
                )
            if a["offset"] != e.get("offset"):
                errors.append(
                    f"pack {pid!r} entry '{p}': pack offset {a['offset']} != manifest {e.get('offset')}"
                )
            if a["stored_size"] != e.get("size"):
                errors.append(
                    f"pack {pid!r} entry '{p}': pack stored_size {a['stored_size']} "
                    f"!= manifest size {e.get('size')}"
                )
            if a["raw_size"] != e.get("raw_size"):
                errors.append(
                    f"pack {pid!r} entry '{p}': pack raw_size {a['raw_size']} "
                    f"!= manifest raw_size {e.get('raw_size')}"
                )
        packs_summary.append(
            {
                "id": pid,
                "path": rel,
                "bytes": header["total_size"],
                "sha256": summary["sha256"],
                "entries": summary["entry_count"],
                "stored_entries": summary["stored_entries"],
                "zlib_entries": summary["zlib_entries"],
                "padding_bytes": summary["padding_bytes"],
            }
        )
    return errors, {
        "manifest": str(manifest_path),
        "packs": packs_summary,
        "entries": len(manifest.get("entries", [])),
    }


def _default_generated_utc(explicit: str | None) -> str:
    if explicit is not None:
        if not explicit:
            raise BuildError("--generated-utc must not be empty")
        return explicit
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch:
        try:
            dt = _dt.datetime.fromtimestamp(int(epoch), tz=_dt.timezone.utc)
        except (ValueError, OverflowError, OSError) as exc:
            raise BuildError(f"invalid SOURCE_DATE_EPOCH={epoch!r}: {exc}") from exc
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="build_manifest.py",
        description="Merge dg.asset-fragment/1 converter fragments into a validated "
        "dg.asset-manifest/1 JSON and build .dgpack bundles.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--fragment", action="append", default=[], metavar="FILE",
                    help="converter fragment JSON (repeatable, at least one for build mode)")
    ap.add_argument("--source-root", default=None, metavar="DIR",
                    help="override source base directory for all fragments (build mode)")
    ap.add_argument("--out", default=None, metavar="MANIFEST.json",
                    help="output asset manifest path (build mode)")
    ap.add_argument("--manifest", default=None, metavar="MANIFEST.json",
                    help="existing manifest to verify (verify mode, no --fragment)")
    ap.add_argument("--assets-root", default=None, metavar="DIR",
                    help="asset root holding packs/ and loose files "
                         "(default: parent directory of --out/--manifest)")
    ap.add_argument("--emit-pack-manifests", default=None, metavar="DIR",
                    help="persist per-pack dgpack-manifest-v1 JSON files in DIR")
    ap.add_argument("--build-id", default=DEFAULT_BUILD_ID,
                    help="build_id written to the manifest")
    ap.add_argument("--manifest-version", type=int, default=1,
                    help="manifest_version (>= 1)")
    ap.add_argument("--generated-utc", default=None,
                    help="explicit RFC 3339 UTC timestamp (default: SOURCE_DATE_EPOCH or now)")
    ap.add_argument("--generator", default=GENERATOR, help="generator string (<=128 chars)")
    ap.add_argument("--min-align", type=int, choices=[16, 64, 256, 4096], default=16,
                    help="alignment_policy.min_entry_alignment")
    ap.add_argument("--direct-memory-align", type=int, default=2097152,
                    help="alignment_policy.direct_memory_alignment (multiple of 4096)")
    ap.add_argument("--default-chunk-bytes", type=int, default=DEFAULT_IO_HINTS["default_chunk_bytes"],
                    help="io_hints.default_chunk_bytes")
    ap.add_argument("--worker-threads", type=int, default=DEFAULT_IO_HINTS["worker_threads"],
                    help="io_hints.worker_threads")
    ap.add_argument("--max-open-fds", type=int, default=DEFAULT_IO_HINTS["max_open_fds"],
                    help="io_hints.max_open_fds")
    ap.add_argument("--zlib-level", type=int, default=DEFAULT_ZLIB_LEVEL,
                    help="zlib level 1..9 used for eligibility tests and the packer")
    ap.add_argument("--split-threshold", type=int, default=DEFAULT_SPLIT_THRESHOLD,
                    help="split a pack group into numbered packs above this estimated size")
    ap.add_argument("--total-budget-bytes", type=int, default=MAX_TOTAL_BYTES,
                    help="maximum total bytes of packs + loose payloads (pipeline ceiling 2.5 GiB)")
    ap.add_argument("--dgpack-script", default=str(DEFAULT_DGPACK_SCRIPT),
                    help="path to tools/assets/dgpack.py")
    ap.add_argument("--schema", default=str(DEFAULT_SCHEMA),
                    help="path to docs/ps4/asset_manifest.schema.json")
    ap.add_argument("--verify", action="store_true",
                    help="after build: validate with --root --verify-payloads + dgpack.py verify/"
                         "cross-checks (verify mode: always on)")
    ap.add_argument("--no-jsonschema", action="store_true",
                    help="skip the optional jsonschema package cross-check")
    ap.add_argument("--json", action="store_true", help="print a machine-readable summary")
    ap.add_argument("--quiet", action="store_true", help="suppress non-error text output")
    return ap


def _check_cli(args: argparse.Namespace) -> None:
    if args.fragment and args.manifest:
        raise BuildError("--fragment and --manifest are mutually exclusive")
    if args.fragment:
        if not args.out:
            raise BuildError("build mode requires --out MANIFEST.json")
    elif not args.manifest:
        raise BuildError("provide --fragment FILE (build) or --manifest FILE (verify)")
    if not BUILD_ID_RE.match(args.build_id or "") or len(args.build_id) > 64:
        raise BuildError(
            f"invalid --build-id {args.build_id!r} (pattern [A-Za-z0-9][A-Za-z0-9._-]*, <=64 chars)"
        )
    if args.manifest_version < 1:
        raise BuildError("--manifest-version must be >= 1")
    if not isinstance(args.generator, str) or not args.generator or len(args.generator) > 128:
        raise BuildError("--generator must be a non-empty string <=128 chars")
    if not (4096 <= args.direct_memory_align <= 2097152) or args.direct_memory_align % 4096 != 0:
        raise BuildError("--direct-memory-align must be a multiple of 4096 in [4096, 2097152]")
    if not 4096 <= args.default_chunk_bytes <= 16777216:
        raise BuildError("--default-chunk-bytes must be in [4096, 16777216]")
    if not 0 <= args.worker_threads <= 16:
        raise BuildError("--worker-threads must be in [0, 16]")
    if not 1 <= args.max_open_fds <= 1024:
        raise BuildError("--max-open-fds must be in [1, 1024]")
    if not 1 <= args.zlib_level <= 9:
        raise BuildError("--zlib-level must be in [1, 9]")
    if not 1 <= args.split_threshold <= MAX_PACK_BYTES:
        raise BuildError(f"--split-threshold must be in [1, {MAX_PACK_BYTES}]")
    if args.total_budget_bytes < 1:
        raise BuildError("--total-budget-bytes must be >= 1")
    if not Path(args.schema).is_file():
        raise BuildError(f"manifest schema not found: {args.schema}")
    if args.fragment and not Path(args.dgpack_script).is_file():
        raise BuildError(f"dgpack script not found: {args.dgpack_script}")


def cmd_build(args: argparse.Namespace) -> int:
    schema_path = Path(args.schema).resolve()
    dgpack_script = Path(args.dgpack_script).resolve()
    generated_utc = _default_generated_utc(args.generated_utc)

    all_records: list[dict[str, Any]] = []
    for frag in args.fragment:
        frag_path = Path(frag)
        _, records = parse_fragment_file(
            frag_path,
            source_root_override=Path(args.source_root) if args.source_root else None,
            min_align=args.min_align,
            zlib_level=args.zlib_level,
        )
        all_records.extend(records)
    fragment_entries = len(all_records)
    if fragment_entries == 0:
        raise BuildError("fragments contain no entries")

    by_path, duplicates_removed = merge_records(all_records)
    check_dependencies(by_path)
    packs = plan_packs(by_path, split_threshold=args.split_threshold)
    if not packs and not any(r["storage"] == "loose" for r in by_path.values()):
        raise BuildError("no pack or loose entries to build")

    loose_records = sorted(
        (r for r in by_path.values() if r["storage"] == "loose"), key=lambda r: r["path"]
    )
    estimated_total = sum(r["stored_est"] for p in packs for r in p["entries"])
    estimated_total += sum(r["raw_size"] for r in loose_records)
    if estimated_total > args.total_budget_bytes:
        raise BuildError(
            f"estimated payload size {estimated_total} bytes exceeds "
            f"--total-budget-bytes {args.total_budget_bytes}"
        )

    if len(by_path) > 200000:
        raise BuildError(f"entry count {len(by_path)} exceeds schema maxItems 200000")

    # Fail fast on manifest schema/semantic problems (for example bad
    # type-specific `meta`) before building packs or staging loose payloads.
    for rec in loose_records:
        rec["size"] = rec["raw_size"]
    _estimate_layout(packs)
    dry_manifest = _assemble_manifest_doc(args, generated_utc, by_path, packs)
    dry_errors = _validate_manifest_doc(
        dry_manifest,
        schema_path,
        None,
        verify_payloads=False,
        use_jsonschema=not args.no_jsonschema,
    )
    if dry_errors:
        shown = dry_errors[:50]
        more = f"\n  ... ({len(dry_errors) - 50} more)" if len(dry_errors) > 50 else ""
        raise BuildError(
            "fragment manifest validation failed:\n  " + "\n  ".join(shown) + more
        )

    out_path = Path(args.out).resolve()
    assets_root = (
        Path(args.assets_root).resolve() if args.assets_root else out_path.parent
    )
    packs_dir = assets_root / "packs"
    packs_dir.mkdir(parents=True, exist_ok=True)

    emit_dir: Path | None = None
    temp_ctx: tempfile.TemporaryDirectory[str] | None = None
    if args.emit_pack_manifests:
        emit_dir = Path(args.emit_pack_manifests).resolve()
        emit_dir.mkdir(parents=True, exist_ok=True)
        pack_manifest_dir = emit_dir
    else:
        temp_ctx = tempfile.TemporaryDirectory(prefix="dg_build_manifest_")
        pack_manifest_dir = Path(temp_ctx.name)

    try:
        # 1. Emit dgpack pack manifests.
        for pack in packs:
            pm_doc = _build_pack_manifest_doc(pack, pack_manifest_dir, args.zlib_level)
            pm_path = pack_manifest_dir / f"{pack['id']}.manifest.json"
            pm_path.write_text(json.dumps(pm_doc, indent=2) + "\n", encoding="utf-8")
            pack["manifest_path"] = pm_path
            pack["output_path"] = packs_dir / f"{pack['id']}.dgpack"

        # 2. Build packs via tools/assets/dgpack.py pack and read back indexes.
        for pack in packs:
            summary = _invoke_dgpack_pack(pack, dgpack_script)
            actual_entries, actual_bytes, actual_sha = read_pack_index(pack["output_path"])
            if actual_bytes != summary["total_size"] or actual_sha != summary["sha256"]:
                raise BuildError(
                    f"pack '{pack['id']}': dgpack summary ({summary['total_size']} B "
                    f"{summary['sha256']}) disagrees with file ({actual_bytes} B {actual_sha})"
                )
            if len(actual_entries) != len(pack["entries"]):
                raise BuildError(
                    f"pack '{pack['id']}': pack contains {len(actual_entries)} entries, "
                    f"expected {len(pack['entries'])}"
                )
            for rec in pack["entries"]:
                info = actual_entries.get(rec["path"])
                if info is None:
                    raise BuildError(f"pack '{pack['id']}': missing entry {rec['path']!r} in pack index")
                expected_comp = "zlib" if rec["codec"] == "zlib" else "stored"
                if info["compression"] != expected_comp:
                    raise BuildError(
                        f"pack '{pack['id']}' entry '{rec['path']}': packer chose "
                        f"{info['compression']!r}, plan expected {expected_comp!r}"
                    )
                if info["raw_size"] != rec["raw_size"]:
                    raise BuildError(
                        f"pack '{pack['id']}' entry '{rec['path']}': raw_size {info['raw_size']} "
                        f"!= source size {rec['raw_size']}"
                    )
                if rec["codec"] == "none" and info["stored_size"] != rec["raw_size"]:
                    raise BuildError(
                        f"pack '{pack['id']}' entry '{rec['path']}': stored_size "
                        f"{info['stored_size']} != raw_size {rec['raw_size']} with codec=none"
                    )
                if rec["codec"] == "zlib" and info["stored_size"] >= rec["raw_size"]:
                    raise BuildError(
                        f"pack '{pack['id']}' entry '{rec['path']}': zlib payload does not shrink "
                        f"({info['stored_size']} >= {rec['raw_size']})"
                    )
                if info["offset"] % rec["align"] != 0:
                    raise BuildError(
                        f"pack '{pack['id']}' entry '{rec['path']}': offset {info['offset']} "
                        f"is not aligned to {rec['align']}"
                    )
                rec["offset"] = info["offset"]
                rec["size"] = info["stored_size"]
            pack["bytes"] = actual_bytes
            pack["sha256"] = actual_sha

        # 3. Stage loose payloads under the asset root.
        for rec in loose_records:
            dest = assets_root / rec["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            src = Path(rec["source"])
            same = False
            if dest.exists():
                try:
                    same = dest.resolve() == src.resolve()
                except OSError:
                    same = False
            if not same:
                tmp = dest.with_name(dest.name + ".staging")
                try:
                    shutil.copyfile(src, tmp)
                    tmp.replace(dest)
                except OSError as exc:
                    raise BuildError(f"cannot stage loose entry '{rec['path']}' to {dest}: {exc}") from exc
            if dest.stat().st_size != rec["raw_size"] or _sha256_file(dest) != rec["sha256"]:
                raise BuildError(f"loose staging verification failed for '{rec['path']}' ({dest})")
            rec["size"] = rec["raw_size"]
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()

    # 4. Budget / hard cap checks on actual built artifacts.
    pack_total = sum(p["bytes"] for p in packs)
    loose_total = sum(r["raw_size"] for r in loose_records)
    total_bytes = pack_total + loose_total
    for pack in packs:
        if pack["bytes"] > MAX_PACK_BYTES:
            raise BuildError(
                f"pack '{pack['id']}' is {pack['bytes']} bytes, exceeds 2 GiB schema cap "
                f"({MAX_PACK_BYTES}); lower --split-threshold"
            )
    if total_bytes > args.total_budget_bytes:
        raise BuildError(
            f"total built payload size {total_bytes} bytes (packs {pack_total} + loose "
            f"{loose_total}) exceeds --total-budget-bytes {args.total_budget_bytes}"
        )

    # 5. Assemble manifest document.
    manifest = _assemble_manifest_doc(args, generated_utc, by_path, packs)
    packs_out = manifest["packs"]
    entries_out = manifest["entries"]

    # 6. Validate the assembled manifest (schema + semantics + pack sha/size)
    #    before writing it. Payload-level decode is reserved for --verify.
    pre_errors = _validate_manifest_doc(
        manifest,
        schema_path,
        assets_root,
        verify_payloads=False,
        use_jsonschema=not args.no_jsonschema,
    )
    if pre_errors:
        shown = pre_errors[:50]
        more = f"\n  ... ({len(pre_errors) - 50} more)" if len(pre_errors) > 50 else ""
        raise BuildError("manifest validation failed:\n  " + "\n  ".join(shown) + more)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_text = json.dumps(manifest, separators=(",", ":"), ensure_ascii=False) + "\n"
    manifest_bytes = manifest_text.encode("utf-8")
    tmp_out = out_path.with_name(out_path.name + ".tmp")
    tmp_out.write_bytes(manifest_bytes)
    tmp_out.replace(out_path)

    verified = False
    verify_summary: dict[str, Any] = {}
    if args.verify:
        errors, verify_summary = verify_manifest_output(
            out_path,
            assets_root,
            schema_path,
            use_jsonschema=not args.no_jsonschema,
        )
        if errors:
            shown = errors[:50]
            more = f"\n  ... ({len(errors) - 50} more)" if len(errors) > 50 else ""
            raise BuildError("verification failed:\n  " + "\n  ".join(shown) + more)
        verified = True

    summary = {
        "manifest": str(out_path),
        "manifest_sha256": _sha256_bytes(manifest_bytes),
        "manifest_bytes": len(manifest_bytes),
        "schema": MANIFEST_SCHEMA,
        "build_id": args.build_id,
        "manifest_version": args.manifest_version,
        "generated_utc": generated_utc,
        "fragments": len(args.fragment),
        "fragment_entries": fragment_entries,
        "duplicates_removed": duplicates_removed,
        "entries": len(entries_out),
        "loose_entries": len(loose_records),
        "total_bytes": total_bytes,
        "pack_bytes": pack_total,
        "loose_bytes": loose_total,
        "pack_manifests_dir": str(emit_dir) if emit_dir is not None else None,
        "packs": [
            {
                "id": p["id"],
                "path": f"packs/{p['id']}.dgpack",
                "kind": p["kind"],
                "priority": p["priority"],
                "alignment": p["alignment"],
                "bytes": p["bytes"],
                "sha256": p["sha256"],
                "entries": len(p["entries"]),
                "stored_entries": sum(1 for r in p["entries"] if r["codec"] == "none"),
                "zlib_entries": sum(1 for r in p["entries"] if r["codec"] == "zlib"),
            }
            for p in sorted(packs, key=lambda p: (p["priority"], p["id"]))
        ],
        "verified": verified,
        "verify": verify_summary,
    }
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    elif not args.quiet:
        print(
            f"BUILT {out_path} packs={len(packs_out)} entries={len(entries_out)} "
            f"loose={len(loose_records)} duplicates_removed={duplicates_removed} "
            f"total_bytes={total_bytes} manifest_sha256={summary['manifest_sha256']}"
            + (" verified=true" if verified else "")
        )
        for p in summary["packs"]:
            print(
                f"  pack {p['id']} kind={p['kind']} priority={p['priority']} "
                f"align={p['alignment']} entries={p['entries']} "
                f"stored={p['stored_entries']} zlib={p['zlib_entries']} "
                f"bytes={p['bytes']} sha256={p['sha256']}"
            )
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest).resolve()
    assets_root = (
        Path(args.assets_root).resolve() if args.assets_root else manifest_path.parent
    )
    schema_path = Path(args.schema).resolve()
    errors, summary = verify_manifest_output(
        manifest_path,
        assets_root,
        schema_path,
        use_jsonschema=not args.no_jsonschema,
    )
    if errors:
        print(
            f"INVALID {manifest_path}: {len(errors)} verification error(s)",
            file=sys.stderr,
        )
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        if args.json:
            print(json.dumps({"manifest": str(manifest_path), "ok": False, "errors": errors}, indent=2))
        return 1
    if args.json:
        out = dict(summary)
        out["ok"] = True
        print(json.dumps(out, indent=2, sort_keys=True))
    elif not args.quiet:
        packs = summary.get("packs", [])
        print(
            f"OK {manifest_path} entries={summary.get('entries', 0)} packs={len(packs)} "
            f"validator=passed dgpack_verify=passed"
        )
        for p in packs:
            print(f"  pack {p['id']} entries={p['entries']} bytes={p['bytes']} sha256={p['sha256']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    try:
        _check_cli(args)
        if args.fragment:
            return cmd_build(args)
        return cmd_verify(args)
    except BuildError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
