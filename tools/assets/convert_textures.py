#!/usr/bin/env python3
"""Convert e01 extracted PNGs into runtime texture payloads and an asset fragment.

Task x01 (agent-39).

Inputs
------
* ``analysis/textures/texture_inventory.json`` (e01, ``dgps4.textures.inventory.v1``):
  extracted PNG records under ``C:\\dgps4-cache\\analysis\\textures`` (never
  committed).
* ``analysis/textures/texture_semantics.json`` (committed sidecar derived by
  ``tools/assets/derive_texture_semantics.py`` from the e09 render probe dump:
  exact ``SRGB`` flags plus compression/LOD/NeverStream provenance).
* ``tools/assets/native/texture_codec.cpp`` and ``native/third_party/``: the
  encoding helper compiled on demand into a temp cache (only source is
  committed).  It decodes PNG once with stb_image, builds the mip chain with
  an exact box filter, and encodes BC1/BC3/BC4/BC5/BC7 or RGBA8/BGRA8/R8.

Outputs
-------
* Runtime payloads under ``--out-dir`` (default
  ``C:\\dgps4-cache\\analysis\\textures\\runtime``), one ``<path>.bin`` per
  entry: mip 0 first, then mip 1..mip_count-1, tightly packed.  Binary
  payloads stay in the cache and are never committed.
* ``analysis/textures/texture_fragment.json`` (``dg.asset-fragment/1``,
  metadata only): canonical lowercase paths, format/sRGB/mips/pitch metadata,
  residency/priority, 256-byte GPU-direct alignment, payload SHA-256/size,
  and a fragment-only ``note`` carrying the original UE asset path and layer.

Conversion policy (see docs/rendering/texture_pipeline.md)
---------------------------------------------------------
* Scope: every extracted ``/Game/`` ``Texture2D`` / ``Texture2DArray`` asset
  (including ``/Game/_Fab/``, which is referenced by game materials), 1,035
  assets.  ``Texture2DArray`` assets are flattened into one entry per slice
  under ``<asset_path>/layer_NNN``.
* Formats: PF_BC7 -> bc7, PF_DXT5 -> bc3, PF_DXT1 -> bc1, PF_BC5 -> bc5
  (R,G only; shader reconstructs Z), PF_B8G8R8A8 -> bgra8, PF_G8 -> r8.
* Mips: non-UI entries keep the cooked mip count, clamped to the full chain;
  UI entries (``textures/ui/...``) are single-mip.  BCn uses
  ceil(w/4)*ceil(h/4)*block_bytes per level; uncompressed formats are tightly
  packed and carry ``pitch_bytes`` (width*4 for bgra8, width for r8).  BCn
  omits ``pitch_bytes``.
* sRGB: exact cooked ``SRGB`` boolean from the semantics sidecar; assets
  missing from the probe dump fall back to true (Hiragana UI asset).
* Residency/priority: UI -> preload, priority 32, builder ``ui`` pack;
  everything else -> ondemand, priority 128, builder ``textures`` pack.
  All entries are ``gpu_direct=true``, ``align=256``, ``codec=none``.
* Paths: ``/Game/Bacchus/Art/UI/<rest>`` -> ``textures/ui/<rest>``;
  ``/Game/Bacchus/<rest>`` -> ``textures/<rest>``;
  ``/Game/_Fab/<rest>`` -> ``textures/fab/<rest>``; other ``/Game/`` ->
  ``textures/game/<rest>``; lowercase with deterministic sanitisation and
  hash-shortening to <=64 chars/segment and <=120 chars/path.

Usage (PowerShell)::

  python tools\\assets\\convert_textures.py --dry-run --json
  python tools\\assets\\convert_textures.py --jobs 4
  python tools\\assets\\convert_textures.py --out-dir C:\\dgps4-cache\\analysis\\textures\\runtime

Validation (payloads stay outside git)::

  python tools\\assets\\build_manifest.py ^
    --fragment analysis\\textures\\texture_fragment.json ^
    --source-root C:\\dgps4-cache\\analysis\\textures\\runtime ^
    --out <scratch>\\manifest.json --build-id x01-check --verify --json
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[2]
NATIVE_DIR = Path(__file__).resolve().parent / "native"

DEFAULT_INVENTORY = REPO_ROOT / "analysis" / "textures" / "texture_inventory.json"
DEFAULT_SEMANTICS = REPO_ROOT / "analysis" / "textures" / "texture_semantics.json"
DEFAULT_SOURCE_ROOT = Path(r"C:\dgps4-cache\analysis\textures")
DEFAULT_OUT_DIR = Path(r"C:\dgps4-cache\analysis\textures\runtime")
DEFAULT_FRAGMENT = REPO_ROOT / "analysis" / "textures" / "texture_fragment.json"

INVENTORY_SCHEMA = "dgps4.textures.inventory.v1"
SEMANTICS_SCHEMA = "dgps4.texture_semantics.v1"
FRAGMENT_SCHEMA = "dg.asset-fragment/1"
PRODUCER = "x01-convert-textures/1.0"

# Source cooked format -> runtime pixel_format (also the helper encoder token).
FORMAT_MAP: dict[str, str] = {
    "PF_BC7": "bc7",
    "PF_DXT5": "bc3",
    "PF_DXT1": "bc1",
    "PF_BC5": "bc5",
    "PF_B8G8R8A8": "bgra8",
    "PF_G8": "r8",
}
BLOCK_FORMATS = frozenset({"bc1", "bc3", "bc4", "bc5", "bc7"})
BLOCK_BYTES = {"bc1": 8, "bc3": 16, "bc4": 8, "bc5": 16, "bc7": 16}
UNCOMPRESSED_BPP = {"rgba8": 4, "bgra8": 4, "r8": 1}

# Manifest / pipeline policy constants (docs/ps4/asset_pipeline.md, runtime_constraints.md).
ALIGN_GPU_DIRECT = 256
PRIORITY_UI = 32
PRIORITY_GAMEPLAY = 128
MAX_ENTRY_RAW_BYTES = 1 << 30  # dgpack 1 GiB raw entry cap
SPLIT_THRESHOLD_BYTES = 1610612736  # 1.5 GiB pack split threshold (build_manifest.py)
TEXTURE_POOL_TARGET_BYTES = 768 * 1024 * 1024
TEXTURE_POOL_CAP_BYTES = 1024 * 1024 * 1024
UI_BUDGET_TARGET_BYTES = 128 * 1024 * 1024
UI_BUDGET_CAP_BYTES = 192 * 1024 * 1024
ASSET_TOTAL_BUDGET_BYTES = 2684354560  # 2.5 GiB installed converted-payload ceiling

MAX_PATH_LEN = 120
MAX_SEGMENT_LEN = 64
MIN_SHORT_SEGMENT_LEN = 10  # 1-char prefix + "_" + 8-hex hash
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

NATIVE_SOURCES = (
    "texture_codec.cpp",
    "third_party/bc7enc.c",
    "third_party/bc7enc.h",
    "third_party/bcdec.h",
    "third_party/stb_dxt.h",
    "third_party/stb_image.h",
)

SELECTED_CLASSES = ("Texture2D", "Texture2DArray")


class ConversionError(Exception):
    """Raised for inventory, semantics, path, budget, build or codec errors."""


@dataclass(frozen=True)
class PlanItem:
    """One runtime texture entry (a Texture2D asset or one Texture2DArray slice)."""

    path: str
    source: str
    asset_path: str
    asset_class: str
    container_format: str
    pixel_format: str
    width: int
    height: int
    mip_count: int
    source_mips: int
    srgb: bool
    srgb_source: str
    pitch_bytes: int | None
    is_ui: bool
    layer: str | None
    png_rel: str
    png_sha256: str
    png_bytes: int
    expected_bytes: int
    note: str
    expected_blocks: int

    def meta(self) -> dict[str, Any]:
        meta: dict[str, Any] = {
            "width": self.width,
            "height": self.height,
            "pixel_format": self.pixel_format,
            "srgb": self.srgb,
            "mip_count": self.mip_count,
        }
        if self.pitch_bytes is not None:
            meta["pitch_bytes"] = self.pitch_bytes
        return meta


# ---------------------------------------------------------------------------
# Small JSON / hashing / path helpers
# ---------------------------------------------------------------------------


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _load_json(path: Path, label: str) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConversionError(f"cannot read {label} {path}: {exc}") from exc
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConversionError(f"{label} {path} is not valid JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise ConversionError(f"{label} {path} must be a JSON object")
    return doc


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def sanitize_segment(raw: str) -> str:
    """Return a canonical lower-case logical path segment.

    Rules (deterministic, ASCII-only output):
    * A-Z -> lower-case; ASCII alnum, ``.``, ``_``, ``-`` kept.
    * Non-ASCII code points -> ``u%04x`` (per code point, no Unicode
      normalisation); other ASCII punctuation/control -> ``_``.
    * Runs of ``_`` collapse to one; leading/trailing dots are stripped.
    * Empty result -> ``t``; a leading non-alnum gets ``t_``; DOS device names
      (including dotted forms such as ``con.txt``) get ``t_``.
    * Segments longer than 64 chars become ``<prefix>_<sha256[:8]>`` where the
      digest is over the sanitized segment before shortening.
    """
    if not isinstance(raw, str):
        raise ConversionError(f"path segment must be a string, got {type(raw).__name__}")
    out: list[str] = []
    for ch in raw:
        cp = ord(ch)
        if "A" <= ch <= "Z":
            out.append(ch.lower())
        elif ch.isascii() and (ch.isalnum() or ch in "._-"):
            out.append(ch)
        elif cp > 127:
            out.append(f"u{cp:04x}")
        else:
            out.append("_")
    text = "".join(out)
    text = re.sub(r"_+", "_", text)
    text = text.strip(".")
    if not text:
        text = "t"
    first = text[0]
    if not ("a" <= first <= "z" or "0" <= first <= "9"):
        text = "t_" + text
    if text in RESERVED_DOS_NAMES or text.split(".", 1)[0] in RESERVED_DOS_NAMES:
        text = "t_" + text
    if len(text) > MAX_SEGMENT_LEN:
        text = _shorten_segment(text, MAX_SEGMENT_LEN)
    return text


def _shorten_segment(segment: str, limit: int) -> str:
    """Shorten a valid canonical segment to <= limit using an 8-hex hash suffix."""
    limit = max(MIN_SHORT_SEGMENT_LEN, limit)
    if len(segment) <= limit:
        return segment
    digest = hashlib.sha256(segment.encode("ascii")).hexdigest()[:8]
    prefix = segment[: limit - 9].rstrip("._-")
    if not prefix:
        prefix = "t"
    result = f"{prefix}_{digest}"
    return result


def _shorten_path(segments: list[str], max_len: int = MAX_PATH_LEN) -> list[str]:
    segs = list(segments)
    while True:
        total = sum(len(s) for s in segs) + len(segs) - 1
        if total <= max_len:
            return segs
        excess = total - max_len
        # Longest segment first, leftmost on ties; shrink by at least 8 chars
        # (or by the exact excess when larger) while keeping a valid prefix.
        idx = max(range(len(segs)), key=lambda k: (len(segs[k]), -k))
        seg = segs[idx]
        if len(seg) <= MIN_SHORT_SEGMENT_LEN:
            raise ConversionError(
                f"cannot shorten path to {max_len} chars without dropping segments: "
                + "/".join(segs)
            )
        target_len = max(MIN_SHORT_SEGMENT_LEN, len(seg) - max(excess, 8))
        shortened = _shorten_segment(seg, target_len)
        if len(shortened) >= len(seg):
            # Defensive: should be impossible because target_len <= len(seg)-8.
            shortened = _shorten_segment(seg, len(seg) - 1)
        segs[idx] = shortened


def validate_logical_path(path: str) -> None:
    if not isinstance(path, str) or not 3 <= len(path) <= MAX_PATH_LEN:
        raise ConversionError(f"logical path length out of range: {path!r}")
    if not path.startswith("textures/") or PATH_RE.match(path) is None:
        raise ConversionError(f"logical path fails canonical regex: {path!r}")
    for segment in path.split("/"):
        if not 1 <= len(segment) <= MAX_SEGMENT_LEN:
            raise ConversionError(f"logical segment length out of range in {path!r}")
        if segment in RESERVED_DOS_NAMES or segment.split(".", 1)[0] in RESERVED_DOS_NAMES:
            raise ConversionError(f"reserved DOS name in logical path: {path!r}")


def canonical_texture_path(asset_path: str, layer: str | None = None) -> str:
    """Map a ``/Game/...`` asset path (plus optional array slice) to a logical path.

    Prefix mapping:
      /Game/Bacchus/Art/UI/<rest> -> textures/ui/<rest>
      /Game/Bacchus/<rest>        -> textures/<rest>
      /Game/_Fab/<rest>           -> textures/fab/<rest>
      /Game/<rest>                -> textures/game/<rest>
    """
    if not isinstance(asset_path, str) or not asset_path.startswith("/Game/"):
        raise ConversionError(f"texture asset path must start with /Game/: {asset_path!r}")
    if asset_path.startswith("/Game/Bacchus/Art/UI/"):
        prefix = ["textures", "ui"]
        rest = asset_path[len("/Game/Bacchus/Art/UI/"):]
    elif asset_path.startswith("/Game/Bacchus/"):
        prefix = ["textures"]
        rest = asset_path[len("/Game/Bacchus/"):]
    elif asset_path.startswith("/Game/_Fab/"):
        prefix = ["textures", "fab"]
        rest = asset_path[len("/Game/_Fab/"):]
    else:
        prefix = ["textures", "game"]
        rest = asset_path[len("/Game/"):]
    raw_segments = rest.split("/")
    if not rest or any(seg == "" for seg in raw_segments):
        raise ConversionError(f"invalid empty path segment in asset path: {asset_path!r}")
    segments = prefix + [sanitize_segment(seg) for seg in raw_segments]
    if layer is not None:
        segments.append(sanitize_segment(layer))
    segments = _shorten_path(segments)
    path = "/".join(segments)
    validate_logical_path(path)
    return path


def full_mip_chain(width: int, height: int) -> int:
    return max(1, max(width, height)).bit_length()


def pitch_bytes_for(pixel_format: str, width: int) -> int | None:
    if pixel_format in ("rgba8", "bgra8"):
        return width * 4
    if pixel_format == "r8":
        return width
    if pixel_format in BLOCK_FORMATS:
        return None
    raise ConversionError(f"unsupported pixel format for pitch: {pixel_format!r}")


def _level_size(pixel_format: str, width: int, height: int) -> int:
    if pixel_format in BLOCK_FORMATS:
        return ((width + 3) // 4) * ((height + 3) // 4) * BLOCK_BYTES[pixel_format]
    return width * height * UNCOMPRESSED_BPP[pixel_format]


def _level_blocks(pixel_format: str, width: int, height: int) -> int:
    if pixel_format in BLOCK_FORMATS:
        return ((width + 3) // 4) * ((height + 3) // 4)
    return 0


def payload_size(pixel_format: str, width: int, height: int, mip_count: int) -> int:
    total = 0
    cw, ch = width, height
    for level in range(mip_count):
        if level > 0:
            cw = max(1, cw >> 1)
            ch = max(1, ch >> 1)
        total += _level_size(pixel_format, cw, ch)
    return total


def payload_blocks(pixel_format: str, width: int, height: int, mip_count: int) -> int:
    total = 0
    cw, ch = width, height
    for level in range(mip_count):
        if level > 0:
            cw = max(1, cw >> 1)
            ch = max(1, ch >> 1)
        total += _level_blocks(pixel_format, cw, ch)
    return total


# ---------------------------------------------------------------------------
# Inventory / semantics -> plan
# ---------------------------------------------------------------------------


def _skip_reason(rec: dict[str, Any]) -> str:
    asset_class = rec.get("asset_class")
    asset_path = rec.get("asset_path")
    if asset_class == "MediaTexture":
        return "skipped_media_texture"
    if asset_class == "Texture2DArray" and str(asset_path).endswith("T2DArray_Empty"):
        return "skipped_empty_texture_array"
    if asset_class == "TextureRenderTarget2DArray":
        return "skipped_render_target"
    if asset_class == "CurveLinearColorAtlas":
        return "excluded_curve_linear_color_atlas"
    if asset_class not in SELECTED_CLASSES:
        return "excluded_other_class"
    return "skipped_other"


def _validate_inventory_record(rec: dict[str, Any]) -> tuple[int, int, int, int]:
    asset_path = rec.get("asset_path")
    if not isinstance(asset_path, str):
        raise ConversionError(f"inventory record missing asset_path: {rec!r}")
    width = rec.get("width")
    height = rec.get("height")
    slices = rec.get("slices")
    mips = rec.get("mip_count")
    if not _is_int(width) or not 1 <= width <= 16384:
        raise ConversionError(f"{asset_path}: invalid width {width!r}")
    if not _is_int(height) or not 1 <= height <= 16384:
        raise ConversionError(f"{asset_path}: invalid height {height!r}")
    if not _is_int(slices) or slices < 1:
        raise ConversionError(f"{asset_path}: invalid slices {slices!r}")
    if not _is_int(mips) or mips < 1:
        raise ConversionError(f"{asset_path}: invalid mip_count {mips!r}")
    return width, height, slices, mips


def build_plan(
    inventory: dict[str, Any],
    semantics: dict[str, Any],
    source_root: Path,
) -> tuple[list[PlanItem], dict[str, int], int]:
    """Select supported game textures, flatten arrays, and build all entries.

    Returns ``(items, exclusion_counts, selected_asset_count)``.  Raises
    ``ConversionError`` on malformed inputs, duplicate logical paths, missing
    source PNGs or budget violations.  No files are written.
    """
    if inventory.get("schema") != INVENTORY_SCHEMA:
        raise ConversionError(
            f"inventory schema {inventory.get('schema')!r} != {INVENTORY_SCHEMA!r}"
        )
    records = inventory.get("textures")
    if not isinstance(records, list):
        raise ConversionError("inventory 'textures' must be a list")

    if semantics.get("schema") != SEMANTICS_SCHEMA:
        raise ConversionError(
            f"semantics schema {semantics.get('schema')!r} != {SEMANTICS_SCHEMA!r}"
        )
    sem_entries = semantics.get("entries")
    if not isinstance(sem_entries, dict):
        raise ConversionError("semantics 'entries' must be an object")

    exclusions: Counter[str] = Counter()
    selected_assets = 0
    items: list[PlanItem] = []
    seen_paths: dict[str, str] = {}

    for rec in records:
        if not isinstance(rec, dict):
            raise ConversionError("inventory texture record must be an object")
        asset_path = rec.get("asset_path")
        status = rec.get("status")
        if status != "extracted":
            exclusions[_skip_reason(rec)] += 1
            continue
        if not isinstance(asset_path, str) or not asset_path.startswith("/Game/"):
            root = asset_path.split("/")[1] if isinstance(asset_path, str) and asset_path.startswith("/") else ""
            if root == "Engine":
                exclusions["excluded_engine"] += 1
            else:
                exclusions["excluded_non_game_plugin"] += 1
            continue
        asset_class = rec.get("asset_class")
        if asset_class not in SELECTED_CLASSES:
            exclusions[_skip_reason(rec)] += 1
            continue
        container_format = rec.get("container_format")
        if container_format not in FORMAT_MAP:
            exclusions["excluded_unsupported_format"] += 1
            continue

        width, height, slices, source_mips = _validate_inventory_record(rec)
        pixel_format = FORMAT_MAP[container_format]
        selected_assets += 1

        # Resolve sRGB from the derived sidecar; missing -> documented default true.
        sem = sem_entries.get(asset_path)
        if sem is None:
            srgb = True
            srgb_source = "fallback_default_true"
        else:
            if not isinstance(sem, dict) or not isinstance(sem.get("srgb"), bool):
                raise ConversionError(f"semantics entry for {asset_path} lacks boolean srgb")
            if sem.get("class") is not None and sem.get("class") != asset_class:
                raise ConversionError(
                    f"semantics class {sem.get('class')!r} != inventory class "
                    f"{asset_class!r} for {asset_path}"
                )
            if sem.get("pixel_format") is not None and sem.get("pixel_format") != container_format:
                raise ConversionError(
                    f"semantics pixel_format {sem.get('pixel_format')!r} != inventory "
                    f"{container_format!r} for {asset_path}"
                )
            if sem.get("mip_count") is not None and sem.get("mip_count") != source_mips:
                raise ConversionError(
                    f"semantics mip_count {sem.get('mip_count')!r} != inventory "
                    f"{source_mips!r} for {asset_path}"
                )
            srgb = sem["srgb"]
            srgb_source = "semantics"

        files = rec.get("converted_files")
        if not isinstance(files, list) or not files:
            raise ConversionError(f"{asset_path}: missing converted_files")
        if asset_class == "Texture2D":
            if len(files) != 1 or slices != 1:
                raise ConversionError(
                    f"{asset_path}: Texture2D must have 1 slice/file, got slices={slices} "
                    f"files={len(files)}"
                )
            layers: list[tuple[str | None, dict[str, Any]]] = [(None, files[0])]
        else:
            if len(files) != slices:
                raise ConversionError(
                    f"{asset_path}: Texture2DArray slices={slices} != converted_files={len(files)}"
                )
            layers = []
            used_layers: set[str] = set()
            for f in files:
                fname = f.get("filename") if isinstance(f, dict) else None
                if not isinstance(fname, str) or not fname:
                    raise ConversionError(f"{asset_path}: converted file missing filename")
                layer = PurePosixPath(fname).stem
                if not layer:
                    raise ConversionError(f"{asset_path}: cannot derive layer name from {fname!r}")
                if layer in used_layers:
                    raise ConversionError(f"{asset_path}: duplicate layer name {layer!r}")
                used_layers.add(layer)
                layers.append((layer, f))

        full_chain = full_mip_chain(width, height)
        for layer, f in layers:
            if not isinstance(f, dict):
                raise ConversionError(f"{asset_path}: converted file record must be object")
            fname = f.get("filename")
            fsha = f.get("sha256")
            fbytes = f.get("bytes")
            if not isinstance(fname, str) or not fname:
                raise ConversionError(f"{asset_path}: converted file missing filename")
            if not isinstance(fsha, str) or SHA256_RE.match(fsha) is None:
                raise ConversionError(f"{asset_path}: invalid source PNG sha256 {fsha!r}")
            if not _is_int(fbytes) or fbytes < 1:
                raise ConversionError(f"{asset_path}: invalid source PNG bytes {fbytes!r}")
            if f.get("width") != width or f.get("height") != height:
                raise ConversionError(
                    f"{asset_path}: converted file dimensions {f.get('width')}x{f.get('height')} "
                    f"!= asset {width}x{height}"
                )
            png_path = source_root / fname
            if not png_path.is_file():
                raise ConversionError(f"source PNG missing: {png_path}")
            if png_path.stat().st_size != fbytes:
                raise ConversionError(
                    f"{asset_path}: source PNG size {png_path.stat().st_size} != inventory {fbytes}"
                )

            path = canonical_texture_path(asset_path, layer)
            if path in seen_paths:
                raise ConversionError(
                    f"logical path collision {path!r}: {seen_paths[path]!r} and "
                    f"{asset_path!r} (slice={layer})"
                )
            seen_paths[path] = asset_path if layer is None else f"{asset_path}#{layer}"

            is_ui = path.startswith("textures/ui/")
            if is_ui:
                mip_count = 1
            else:
                mip_count = min(source_mips, full_chain)
            pitch = pitch_bytes_for(pixel_format, width)
            expected = payload_size(pixel_format, width, height, mip_count)
            if expected <= 0 or expected > MAX_ENTRY_RAW_BYTES:
                raise ConversionError(
                    f"{path}: payload {expected} bytes outside (0, {MAX_ENTRY_RAW_BYTES}]"
                )
            note_parts = [f"asset={asset_path}"]
            if layer is not None:
                note_parts.append(f"slice={layer}")
            note_parts.append(f"srgb_source={srgb_source}")
            items.append(
                PlanItem(
                    path=path,
                    source=f"{path}.bin",
                    asset_path=asset_path,
                    asset_class=asset_class,
                    container_format=container_format,
                    pixel_format=pixel_format,
                    width=width,
                    height=height,
                    mip_count=mip_count,
                    source_mips=source_mips,
                    srgb=srgb,
                    srgb_source=srgb_source,
                    pitch_bytes=pitch,
                    is_ui=is_ui,
                    layer=layer,
                    png_rel=fname,
                    png_sha256=fsha,
                    png_bytes=fbytes,
                    expected_bytes=expected,
                    note="; ".join(note_parts),
                    expected_blocks=payload_blocks(pixel_format, width, height, mip_count),
                )
            )

    items.sort(key=lambda item: item.path)
    if not items:
        raise ConversionError("no supported /Game/ Texture2D/Texture2DArray assets selected")
    _check_budgets(items)
    return items, dict(sorted(exclusions.items())), selected_assets


def _check_budgets(items: list[PlanItem]) -> None:
    total = sum(item.expected_bytes for item in items)
    ui = sum(item.expected_bytes for item in items if item.is_ui)
    gameplay = total - ui
    errors: list[str] = []
    for item in items:
        if item.expected_bytes > MAX_ENTRY_RAW_BYTES:
            errors.append(f"{item.path}: {item.expected_bytes} > 1 GiB entry cap")
    if ui > SPLIT_THRESHOLD_BYTES:
        errors.append(f"UI texture bytes {ui} exceed 1.5 GiB single-pack split threshold")
    if gameplay > SPLIT_THRESHOLD_BYTES:
        errors.append(
            f"gameplay texture bytes {gameplay} exceed 1.5 GiB single-pack split threshold"
        )
    if ui > UI_BUDGET_CAP_BYTES:
        errors.append(f"UI texture bytes {ui} exceed runtime UI cap {UI_BUDGET_CAP_BYTES}")
    if total > TEXTURE_POOL_CAP_BYTES:
        errors.append(
            f"texture bytes {total} exceed runtime texture pool cap {TEXTURE_POOL_CAP_BYTES}"
        )
    if total > ASSET_TOTAL_BUDGET_BYTES:
        errors.append(f"texture bytes {total} exceed asset budget {ASSET_TOTAL_BUDGET_BYTES}")
    if errors:
        raise ConversionError("budget check failed: " + "; ".join(errors))


# ---------------------------------------------------------------------------
# Fragment / summary
# ---------------------------------------------------------------------------


def _mip_stats(items: list[PlanItem]) -> dict[str, Any]:
    clamped = 0
    ui_forced = 0
    for item in items:
        full = full_mip_chain(item.width, item.height)
        if item.source_mips > full:
            clamped += 1
        if item.is_ui and item.source_mips > 1:
            ui_forced += 1
    return {
        "source_mips_clamped": clamped,
        "ui_mips_forced_single": ui_forced,
        "max_mip_count": max(item.mip_count for item in items),
        "mip_levels": sum(item.mip_count for item in items),
        "mip0_only_bytes": sum(
            _level_size(item.pixel_format, item.width, item.height) for item in items
        ),
    }


def summarize_plan(
    items: list[PlanItem],
    exclusions: dict[str, int],
    selected_assets: int,
) -> dict[str, Any]:
    total = sum(item.expected_bytes for item in items)
    ui_items = [item for item in items if item.is_ui]
    gp_items = [item for item in items if not item.is_ui]
    ui_bytes = sum(item.expected_bytes for item in ui_items)
    gp_bytes = sum(item.expected_bytes for item in gp_items)
    formats: dict[str, dict[str, int]] = {}
    for fmt in sorted(set(item.pixel_format for item in items)):
        subset = [item for item in items if item.pixel_format == fmt]
        formats[fmt] = {
            "entries": len(subset),
            "bytes": sum(item.expected_bytes for item in subset),
        }
    srgb_false = sum(1 for item in items if not item.srgb)
    fallback = sum(1 for item in items if item.srgb_source != "semantics")
    array_items = [item for item in items if item.layer is not None]
    max_item = max(items, key=lambda item: (item.expected_bytes, item.path))
    summary: dict[str, Any] = {
        "assets": selected_assets,
        "entries": len(items),
        "array_assets": len({item.asset_path for item in array_items}),
        "array_layers": len(array_items),
        "total_bytes": total,
        "ui_entries": len(ui_items),
        "ui_bytes": ui_bytes,
        "gameplay_entries": len(gp_items),
        "gameplay_bytes": gp_bytes,
        "formats": formats,
        "srgb_false": srgb_false,
        "srgb_true": len(items) - srgb_false,
        "srgb_fallback_entries": fallback,
        "exclusions": exclusions,
        "excluded_total": sum(exclusions.values()),
        "mips": _mip_stats(items),
        "max_entry": {
            "path": max_item.path,
            "bytes": max_item.expected_bytes,
            "width": max_item.width,
            "height": max_item.height,
            "pixel_format": max_item.pixel_format,
        },
        "oversize_assets": [
            {"asset": item.asset_path, "width": item.width, "height": item.height}
            for item in items
            if max(item.width, item.height) > 2048
        ],
        "budgets": {
            "pool_target_bytes": TEXTURE_POOL_TARGET_BYTES,
            "pool_cap_bytes": TEXTURE_POOL_CAP_BYTES,
            "within_pool_cap": total <= TEXTURE_POOL_CAP_BYTES,
            "exceeds_pool_target": total > TEXTURE_POOL_TARGET_BYTES,
            "ui_target_bytes": UI_BUDGET_TARGET_BYTES,
            "ui_cap_bytes": UI_BUDGET_CAP_BYTES,
            "ui_within_target": ui_bytes <= UI_BUDGET_TARGET_BYTES,
            "pack_split_threshold_bytes": SPLIT_THRESHOLD_BYTES,
            "ui_single_pack": ui_bytes <= SPLIT_THRESHOLD_BYTES,
            "gameplay_single_pack": gp_bytes <= SPLIT_THRESHOLD_BYTES,
            "asset_total_budget_bytes": ASSET_TOTAL_BUDGET_BYTES,
        },
    }
    return summary


def _fragment_notes(summary: dict[str, Any]) -> str:
    fmt_bits = ", ".join(
        f"{fmt}={stats['entries']}/{stats['bytes']}B"
        for fmt, stats in summary["formats"].items()
    )
    return (
        f"Task x01 runtime texture fragment: {summary['entries']} entries from "
        f"{summary['assets']} /Game Texture2D/Texture2DArray assets "
        f"({summary['array_assets']} arrays -> {summary['array_layers']} layers); "
        f"{summary['total_bytes']} raw bytes ({summary['total_bytes'] / (1024 * 1024):.2f} MiB); "
        f"ui preload 32={summary['ui_entries']}/{summary['ui_bytes']}B, "
        f"textures ondemand 128={summary['gameplay_entries']}/{summary['gameplay_bytes']}B; "
        f"sRGB false={summary['srgb_false']}, true={summary['srgb_true']} "
        f"(sidecar fallback={summary['srgb_fallback_entries']}); formats {fmt_bits}. "
        f"Payloads stay in cache under source_root; validate with "
        f"build_manifest.py --source-root. Excluded records: {summary['exclusions']}."
    )


def build_fragment_document(
    items: list[PlanItem],
    plan_hashes: dict[str, tuple[str, int]],
    summary: dict[str, Any],
    source_root: Path,
    generated_utc: str | None = None,
) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for item in items:
        sha, size = plan_hashes[item.path]
        entries.append(
            {
                "path": item.path,
                "type": "texture",
                "format": item.pixel_format,
                "source": item.source,
                "residency": "preload" if item.is_ui else "ondemand",
                "priority": PRIORITY_UI if item.is_ui else PRIORITY_GAMEPLAY,
                "align": ALIGN_GPU_DIRECT,
                "gpu_direct": True,
                "codec": "none",
                "sha256": sha,
                "raw_size": size,
                "meta": item.meta(),
                "note": item.note,
            }
        )
    doc: dict[str, Any] = {
        "schema": FRAGMENT_SCHEMA,
        "producer": PRODUCER,
        "source_root": Path(source_root).resolve().as_posix(),
    }
    if generated_utc is not None:
        doc["generated_utc"] = generated_utc
    doc["notes"] = _fragment_notes(summary)
    doc["entries"] = entries
    return doc


# ---------------------------------------------------------------------------
# Native codec helper build / selftest
# ---------------------------------------------------------------------------


def _native_source_hash(native_dir: Path) -> str:
    digest = hashlib.sha256()
    for rel in NATIVE_SOURCES:
        path = native_dir / rel
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise ConversionError(f"missing native codec source {path}: {exc}") from exc
        digest.update(rel.encode("utf-8") + b"\0")
        digest.update(data)
    return digest.hexdigest()


def _resolve_compiler(env_name: str, candidates: tuple[str, ...], win_fallbacks: tuple[str, ...]) -> str:
    configured = os.environ.get(env_name)
    if configured:
        resolved = shutil.which(configured) or configured
        if resolved and (Path(resolved).is_file() or shutil.which(resolved)):
            return resolved
        raise ConversionError(f"{env_name} compiler not found: {configured!r}")
    for candidate in candidates:
        found = shutil.which(candidate)
        if found:
            return found
    if os.name == "nt":
        for fallback in win_fallbacks:
            if Path(fallback).is_file():
                return fallback
    raise ConversionError(
        f"no {env_name} compiler found (looked for {', '.join(candidates)}); "
        "install MinGW-w64/clang or set CXX/CC"
    )


def ensure_codec_binary(
    native_dir: Path = NATIVE_DIR,
    build_dir: Path | None = None,
) -> tuple[Path, str, dict[str, Any]]:
    """Compile (if needed) and selftest the native encoder helper in the cache.

    Returns ``(executable_path, native_source_sha256, selftest_json)``.  The
    cache key is the SHA-256 of all helper/third-party sources so edited or
    updated sources always rebuild.  Nothing is written to the repository.
    """
    native_hash = _native_source_hash(native_dir)
    if build_dir is None:
        build_dir = Path(tempfile.gettempdir()) / "dg_texture_codec_build"
    build_dir.mkdir(parents=True, exist_ok=True)
    exe_name = f"texture_codec_{native_hash[:16]}{'.exe' if os.name == 'nt' else ''}"
    exe_path = build_dir / exe_name
    cxx = _resolve_compiler(
        "CXX",
        ("g++", "clang++", "c++"),
        (
            r"C:\mingw64\bin\g++.exe",
            r"C:\msys64\mingw64\bin\g++.exe",
            r"C:\Strawberry\c\bin\g++.exe",
        ),
    )
    cxx_path = Path(shutil.which(cxx) or cxx)
    sibling_gcc = cxx_path.with_name("gcc.exe" if os.name == "nt" else "gcc")
    default_cc = str(sibling_gcc) if sibling_gcc.is_file() else "gcc"
    cc = _resolve_compiler(
        "CC",
        (default_cc, "gcc", "clang", "cc"),
        (
            r"C:\mingw64\bin\gcc.exe",
            r"C:\msys64\mingw64\bin\gcc.exe",
            r"C:\Strawberry\c\bin\gcc.exe",
        ),
    )

    if not exe_path.is_file():
        tmp_dir = Path(tempfile.mkdtemp(prefix=f"build_{native_hash[:8]}_", dir=str(build_dir)))
        obj_path = tmp_dir / "bc7enc.o"
        tmp_exe = tmp_dir / exe_name
        try:
            c_cmd = [
                cc,
                "-O2",
                "-DNDEBUG",
                "-ffp-contract=off",
                "-c",
                str(native_dir / "third_party" / "bc7enc.c"),
                "-o",
                str(obj_path),
            ]
            c_proc = subprocess.run(c_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if c_proc.returncode != 0:
                raise ConversionError(
                    "native codec C compile failed:\n"
                    + " ".join(c_cmd)
                    + "\n"
                    + (c_proc.stdout + c_proc.stderr)[-4000:]
                )
            cpp_cmd = [
                cxx,
                "-O2",
                "-std=c++17",
                "-DNDEBUG",
                "-ffp-contract=off",
                "-I",
                str(native_dir),
            ]
            if os.name == "nt":
                cpp_cmd.append("-static")
            cpp_cmd += [
                str(native_dir / "texture_codec.cpp"),
                str(obj_path),
                "-o",
                str(tmp_exe),
            ]
            cpp_proc = subprocess.run(
                cpp_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            if cpp_proc.returncode != 0:
                raise ConversionError(
                    "native codec C++ compile failed:\n"
                    + " ".join(cpp_cmd)
                    + "\n"
                    + (cpp_proc.stdout + cpp_proc.stderr)[-4000:]
                )
            os.replace(tmp_exe, exe_path)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    proc = subprocess.run(
        [str(exe_path), "selftest"], capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if proc.returncode != 0:
        raise ConversionError(
            f"native codec selftest failed (exit {proc.returncode}): {(proc.stdout + proc.stderr)[-2000:]}"
        )
    try:
        selftest = json.loads(proc.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError) as exc:
        raise ConversionError(f"native codec selftest returned invalid JSON: {proc.stdout!r}") from exc
    if not isinstance(selftest, dict) or selftest.get("ok") is not True:
        raise ConversionError(f"native codec selftest did not report ok=true: {selftest!r}")
    return exe_path, native_hash, selftest


# ---------------------------------------------------------------------------
# Encoding driver
# ---------------------------------------------------------------------------


def _encode_one(
    item: PlanItem,
    index: int,
    total: int,
    source_root: Path,
    out_dir: Path,
    codec_exe: Path,
) -> dict[str, Any]:
    png_path = source_root / item.png_rel
    try:
        png_data = png_path.read_bytes()
    except OSError as exc:
        raise ConversionError(f"{item.path}: cannot read source PNG {png_path}: {exc}") from exc
    actual_bytes = len(png_data)
    actual_sha = _sha256_bytes(png_data)
    if actual_bytes != item.png_bytes or actual_sha != item.png_sha256:
        raise ConversionError(
            f"{item.path}: source PNG changed vs inventory: size {actual_bytes} != "
            f"{item.png_bytes} or sha256 {actual_sha} != {item.png_sha256}"
        )
    target = out_dir / item.source
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_target = target.with_name(target.name + ".tmp")
    # The helper's output path is ASCII for every canonical logical path.  If
    # the caller chose a non-ASCII out_dir, encode into a temp file there and
    # let Python move the bytes; never pass the UTF-16 path through argv.
    ascii_target = tmp_target
    ascii_side_tmp: Path | None = None
    if not str(tmp_target).isascii():
        fd, side_name = tempfile.mkstemp(prefix="dg_tex_", suffix=".bin")
        os.close(fd)
        ascii_side_tmp = Path(side_name)
        ascii_target = ascii_side_tmp
    cmd = [
        str(codec_exe),
        "convert",
        "--input",
        "-",
        "--output",
        str(ascii_target),
        "--format",
        item.pixel_format,
        "--mips",
        str(item.mip_count),
        "--srgb",
        "1" if item.srgb else "0",
    ]
    proc = subprocess.run(cmd, input=png_data, capture_output=True)
    stdout = proc.stdout.decode("utf-8", errors="replace")
    stderr = proc.stderr.decode("utf-8", errors="replace")
    if proc.returncode != 0:
        for p in (tmp_target, ascii_side_tmp):
            if p is not None:
                try:
                    p.unlink()
                except OSError:
                    pass
        raise ConversionError(
            f"{item.path}: native codec failed (exit {proc.returncode}): "
            f"{(stdout + stderr).strip()[-1500:]}"
        )
    try:
        result = json.loads(stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError) as exc:
        for p in (tmp_target, ascii_side_tmp):
            if p is not None:
                try:
                    p.unlink()
                except OSError:
                    pass
        raise ConversionError(
            f"{item.path}: native codec emitted non-JSON output: {stdout!r}"
        ) from exc
    if (
        not isinstance(result, dict)
        or result.get("ok") is not True
        or result.get("format") != item.pixel_format
        or result.get("width") != item.width
        or result.get("height") != item.height
        or result.get("mip_count") != item.mip_count
        or result.get("bytes") != item.expected_bytes
        or result.get("blocks") != item.expected_blocks
    ):
        for p in (tmp_target, ascii_side_tmp):
            if p is not None:
                try:
                    p.unlink()
                except OSError:
                    pass
        raise ConversionError(
            f"{item.path}: native codec result mismatch (expected {item.pixel_format} "
            f"{item.width}x{item.height} mips={item.mip_count} bytes={item.expected_bytes} "
            f"blocks={item.expected_blocks}): {result!r}"
        )
    try:
        out_sha, out_bytes = _sha256_file(ascii_target)
        if out_bytes != item.expected_bytes:
            raise ConversionError(
                f"{item.path}: encoded payload size {out_bytes} != expected {item.expected_bytes}"
            )
        if ascii_side_tmp is not None:
            shutil.copyfile(ascii_target, tmp_target)
            ascii_side_tmp.unlink()
            ascii_side_tmp = None
        os.replace(tmp_target, target)
    except OSError as exc:
        for p in (tmp_target, ascii_side_tmp):
            if p is not None:
                try:
                    p.unlink()
                except OSError:
                    pass
        raise ConversionError(f"{item.path}: cannot finalize payload {target}: {exc}") from exc
    return {
        "path": item.path,
        "sha256": out_sha,
        "raw_size": out_bytes,
        "blocks": result.get("blocks", 0),
        "bc1_punchthrough_blocks": result.get("bc1_punchthrough_blocks", 0),
        "index": index,
        "total": total,
    }


def convert_textures(
    *,
    inventory_path: Path = DEFAULT_INVENTORY,
    semantics_path: Path = DEFAULT_SEMANTICS,
    source_root: Path = DEFAULT_SOURCE_ROOT,
    out_dir: Path = DEFAULT_OUT_DIR,
    fragment_path: Path = DEFAULT_FRAGMENT,
    jobs: int = 0,
    dry_run: bool = False,
    generated_utc: str | None = None,
    build_dir: Path | None = None,
    native_dir: Path = NATIVE_DIR,
    progress: Callable[[int, int, str], None] | None = None,
) -> dict[str, Any]:
    """Run the full conversion and write payloads + fragment (unless dry_run)."""
    if not _is_int(jobs) or jobs < 0:
        raise ConversionError(f"jobs must be >= 0 (0 = auto), got {jobs!r}")
    if generated_utc is not None and (not isinstance(generated_utc, str) or not generated_utc.strip()):
        raise ConversionError("generated_utc must be a non-empty string when provided")
    source_root = Path(source_root)
    out_dir = Path(out_dir)
    fragment_path = Path(fragment_path)

    inventory = _load_json(Path(inventory_path), "inventory")
    semantics = _load_json(Path(semantics_path), "semantics")
    items, exclusions, selected_assets = build_plan(inventory, semantics, source_root)
    summary = summarize_plan(items, exclusions, selected_assets)
    if dry_run:
        summary["dry_run"] = True
        summary["fragment_written"] = False
        return summary

    workers = jobs if jobs > 0 else max(1, min(os.cpu_count() or 1, 8))
    codec_exe, native_hash, selftest = ensure_codec_binary(native_dir=native_dir, build_dir=build_dir)

    plan_hashes: dict[str, tuple[str, int]] = {}
    blocks = 0
    punchthrough = 0
    completed = 0
    total = len(items)
    if workers == 1:
        for idx, item in enumerate(items):
            res = _encode_one(item, idx, total, source_root, out_dir, codec_exe)
            plan_hashes[res["path"]] = (res["sha256"], res["raw_size"])
            blocks += res["blocks"]
            punchthrough += res["bc1_punchthrough_blocks"]
            completed += 1
            if progress:
                progress(completed, total, res["path"])
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(_encode_one, item, idx, total, source_root, out_dir, codec_exe): item
                for idx, item in enumerate(items)
            }
            try:
                for fut in concurrent.futures.as_completed(futures):
                    res = fut.result()
                    plan_hashes[res["path"]] = (res["sha256"], res["raw_size"])
                    blocks += res["blocks"]
                    punchthrough += res["bc1_punchthrough_blocks"]
                    completed += 1
                    if progress:
                        progress(completed, total, res["path"])
            except Exception:
                for fut in futures:
                    fut.cancel()
                raise
    if len(plan_hashes) != total:
        raise ConversionError(f"encoded {len(plan_hashes)} of {total} entries")
    for item in items:
        sha, size = plan_hashes[item.path]
        if size != item.expected_bytes:
            raise ConversionError(f"{item.path}: final payload size {size} != {item.expected_bytes}")

    doc = build_fragment_document(
        items, plan_hashes, summary, out_dir, generated_utc=generated_utc
    )
    payload_text = json.dumps(doc, indent=2, ensure_ascii=True) + "\n"
    payload_bytes = payload_text.encode("utf-8")
    fragment_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_fragment = fragment_path.with_name(fragment_path.name + ".tmp")
    tmp_fragment.write_bytes(payload_bytes)
    os.replace(tmp_fragment, fragment_path)

    summary["dry_run"] = False
    summary["fragment_written"] = True
    summary["fragment_sha256"] = _sha256_bytes(payload_bytes)
    summary["fragment_bytes"] = len(payload_bytes)
    summary["jobs"] = workers
    summary["codec"] = {
        "native_source_sha256": native_hash,
        "selftest": selftest,
    }
    summary["encoded"] = {
        "entries": total,
        "blocks": blocks,
        "bc1_punchthrough_blocks": punchthrough,
    }
    return summary


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=(
            "Convert e01 extracted PNG textures into runtime payloads and "
            "analysis/textures/texture_fragment.json (task x01)."
        )
    )
    ap.add_argument("--inventory", default=str(DEFAULT_INVENTORY), help="e01 texture_inventory.json")
    ap.add_argument(
        "--semantics",
        default=str(DEFAULT_SEMANTICS),
        help="derived texture_semantics.json (sRGB sidecar)",
    )
    ap.add_argument(
        "--source-root",
        default=str(DEFAULT_SOURCE_ROOT),
        help="directory containing e01 extracted PNGs (default: %(default)s)",
    )
    ap.add_argument(
        "--out-dir",
        default=str(DEFAULT_OUT_DIR),
        help="runtime payload output directory (cache only; default: %(default)s)",
    )
    ap.add_argument(
        "--fragment",
        default=str(DEFAULT_FRAGMENT),
        help="output dg.asset-fragment/1 JSON (default: %(default)s)",
    )
    ap.add_argument(
        "--jobs",
        type=int,
        default=0,
        help="parallel encoder subprocesses (0 = auto up to min(CPU, 8))",
    )
    ap.add_argument(
        "--build-dir",
        default=None,
        help="cache directory for the compiled codec helper (default: temp/dg_texture_codec_build)",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="select/validate/plan and print totals without compiling, encoding or writing",
    )
    ap.add_argument(
        "--generated-utc",
        default=None,
        help="optional informational generated_utc value (omitted by default for determinism)",
    )
    ap.add_argument("--progress", action="store_true", help="emit progress lines to stderr")
    ap.add_argument("--json", action="store_true", help="print machine-readable summary JSON")
    ap.add_argument("--quiet", action="store_true", help="suppress summary output")
    return ap


def _print_human_summary(summary: dict[str, Any]) -> None:
    print(
        f"textures: {summary['entries']} entries from {summary['assets']} assets "
        f"({summary['array_assets']} arrays -> {summary['array_layers']} layers)"
    )
    print(
        f"bytes: {summary['total_bytes']} ({summary['total_bytes'] / (1024 * 1024):.2f} MiB); "
        f"ui {summary['ui_entries']} / {summary['ui_bytes']} B; "
        f"gameplay {summary['gameplay_entries']} / {summary['gameplay_bytes']} B"
    )
    for fmt, stats in summary["formats"].items():
        print(f"  {fmt:5s}: {stats['entries']:4d} entries, {stats['bytes']:>11d} B")
    print(
        f"sRGB: false={summary['srgb_false']} true={summary['srgb_true']} "
        f"fallback={summary['srgb_fallback_entries']}; "
        f"mip levels={summary['mips']['mip_levels']} "
        f"clamped={summary['mips']['source_mips_clamped']} "
        f"ui_forced={summary['mips']['ui_mips_forced_single']}"
    )
    print(f"exclusions: {summary['excluded_total']} {summary['exclusions']}")
    b = summary["budgets"]
    print(
        f"budgets: pool {summary['total_bytes']} / target {b['pool_target_bytes']} / "
        f"cap {b['pool_cap_bytes']} (within_cap={b['within_pool_cap']}, "
        f"exceeds_target={b['exceeds_pool_target']}); "
        f"ui_within_target={b['ui_within_target']}"
    )
    if summary.get("fragment_written"):
        print(
            f"fragment: {summary['fragment_bytes']} bytes sha256={summary['fragment_sha256']} "
            f"(jobs={summary['jobs']})"
        )
        enc = summary.get("encoded", {})
        print(
            f"encoded: {enc.get('entries')} entries, {enc.get('blocks')} BCn blocks, "
            f"bc1_punchthrough={enc.get('bc1_punchthrough_blocks')}"
        )
    elif summary.get("dry_run"):
        print("dry run: no payloads or fragment written")


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    progress_cb = None
    if args.progress and not args.quiet:
        last = [0]

        def progress_cb(done: int, total: int, path: str) -> None:
            step = max(1, total // 20)
            if done == total or done - last[0] >= step:
                last[0] = done
                print(f"[{done}/{total}] {path}", file=sys.stderr)

    started = time.time()
    try:
        summary = convert_textures(
            inventory_path=Path(args.inventory),
            semantics_path=Path(args.semantics),
            source_root=Path(args.source_root),
            out_dir=Path(args.out_dir),
            fragment_path=Path(args.fragment),
            jobs=args.jobs,
            dry_run=args.dry_run,
            generated_utc=args.generated_utc,
            build_dir=Path(args.build_dir) if args.build_dir else None,
            progress=progress_cb,
        )
    except ConversionError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if not args.quiet:
        if args.json:
            print(json.dumps(summary, indent=2, sort_keys=True))
        else:
            _print_human_summary(summary)
            if not args.dry_run:
                print(f"elapsed: {time.time() - started:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
