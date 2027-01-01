#!/usr/bin/env python3
"""Convert e05 Paper2D flipbooks (animated WebP) into runtime animation atlases.

Inputs (never modified, never committed):
  * analysis/models/model_inventory.json (committed e05 inventory: 74 PaperFlipbook
    entries with fps / keyFrames / sprite names / defaultMaterial and the 10
    BCS_FamAnimationDataAsset flipbookPair records)
  * <models-cache>/flipbooks/<IoStore package path>.webp (74 e05 WebP exports)

Outputs:
  * cache payloads under <out> (default C:\\dgps4-cache\\analysis\\flipbooks):
      payload/textures/anim/<slug>/p<page>.raw        RGBA8 frame-atlas page
      payload/textures/ui/anim/<slug>/p<page>.raw     RGBA8 frame-atlas page (UI group)
      payload/data/anim/<slug>.json                   dg.anim-flipbook/1 descriptor
      payload/data/anim/index.json                    dg.anim-flipbook-index/1 catalog
  * committed compact manifest: analysis/flipbooks/flipbook_manifest.json
  * committed fragment:         analysis/flipbooks/flipbook_fragment.json
    (dg.asset-fragment/1; relative `source` paths under payload/, validate with
     tools/assets/build_manifest.py --source-root <out>)

Usage:
  python tools/assets/convert_flipbooks.py
  python tools/assets/convert_flipbooks.py --verify
  python tools/assets/convert_flipbooks.py --filter FP_FAM_RESULT --out TMP --manifest-out TMP/m.json --fragment-out TMP/f.json

Requires Pillow (with WebP support) for decoding/encoding pixels. Everything else
is Python standard library. No original game files or raw atlas payloads are
written into the repository.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import struct
import sys
import zlib
from fractions import Fraction
from pathlib import Path

try:  # Pillow is needed for WebP pixel decode; imported lazily so --help works without it.
    from PIL import Image
    from PIL import features as pil_features
except Exception:  # pragma: no cover - exercised only when Pillow is absent
    Image = None
    pil_features = None

TOOL_PATH = "tools/assets/convert_flipbooks.py"
GENERATOR = TOOL_PATH + "/1.0"
PRODUCER = "x09-flipbooks/1.0"

SCHEMA_DESCRIPTOR = "dg.anim-flipbook/1"
SCHEMA_INDEX = "dg.anim-flipbook-index/1"
SCHEMA_MANIFEST = "dgps4.flipbook_manifest.v1"
SCHEMA_FRAGMENT = "dg.asset-fragment/1"

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INVENTORY = REPO_ROOT / "analysis" / "models" / "model_inventory.json"
DEFAULT_MANIFEST_OUT = REPO_ROOT / "analysis" / "flipbooks" / "flipbook_manifest.json"
DEFAULT_FRAGMENT_OUT = REPO_ROOT / "analysis" / "flipbooks" / "flipbook_fragment.json"

# Atlas page limits. A page is a uniform grid of unique-frame cells; pages are
# split deterministically once a grid would exceed either limit.
MAX_PAGE_DIM = 8192
MAX_PAGE_PIXELS = 4096 * 4096

PATH_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

GROUP_UI = "ui"
GROUP_FAM = "fam"


class FlipbookError(RuntimeError):
    """Deterministic conversion/verification failure."""


# ---------------------------------------------------------------------------
# Small deterministic helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def default_models_cache() -> Path:
    if os.name == "nt":
        return Path(r"C:\dgps4-cache\analysis\models")
    env = os.environ.get("DG_CACHE_DIR")
    if env:
        return Path(env) / "analysis" / "models"
    return Path.home() / ".cache" / "dgps4" / "analysis" / "models"


def default_out_dir(models_cache: Path) -> Path:
    return models_cache.parent / "flipbooks"


def json_bytes(obj) -> bytes:
    """Canonical compact JSON (UTF-8, no spaces, trailing newline)."""
    return (json.dumps(obj, ensure_ascii=True, separators=(",", ":")) + "\n").encode("utf-8")


def pretty_json_bytes(obj) -> bytes:
    return (json.dumps(obj, ensure_ascii=True, indent=1) + "\n").encode("utf-8")


def write_bytes_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def slug_for(asset_name: str) -> str:
    """Canonical lowercase slug for an Unreal asset name (valid manifest segment)."""
    slug = asset_name.strip().lower()
    if not slug or len(slug) > 64 or SLUG_RE.match(slug) is None:
        raise FlipbookError(f"cannot derive a canonical slug from asset name {asset_name!r}")
    if slug in {"con", "prn", "aux", "nul"} or re.match(r"^(com|lpt)[1-9]$", slug):
        raise FlipbookError(f"asset slug {slug!r} is a reserved DOS device name")
    return slug


def rational_from_fps(fps) -> tuple[int, int]:
    """Exact small-integer rational for an inventory fps float (e.g. 24.0 -> 24/1)."""
    if isinstance(fps, bool) or not isinstance(fps, (int, float)) or fps <= 0:
        raise FlipbookError(f"invalid fps {fps!r}")
    frac = Fraction(str(fps)).limit_denominator(1000)
    if frac <= 0:
        raise FlipbookError(f"invalid fps {fps!r}")
    return frac.numerator, frac.denominator


def cumulative_frame_ms(frame_index: int, fps_num: int, fps_den: int) -> int:
    """round_half_up(frame_index * 1000 / fps) using integer arithmetic."""
    return (2 * frame_index * 1000 * fps_den + fps_num) // (2 * fps_num)


def expected_frame_durations(frame_count: int, fps_num: int, fps_den: int) -> list[int]:
    """Per-frame integer-ms durations matching CUE4Parse's animated WebP writer.

    Durations are distributed by cumulative half-up rounding of i*1000/fps, so the
    total equals round(frame_count*1000/fps) and each frame is floor or ceil of the
    exact frame duration.
    """
    return [
        cumulative_frame_ms(i + 1, fps_num, fps_den) - cumulative_frame_ms(i, fps_num, fps_den)
        for i in range(frame_count)
    ]


def duration_ms_for(frame_count: int, fps_num: int, fps_den: int) -> int:
    return cumulative_frame_ms(frame_count, fps_num, fps_den)


def derive_group_category(asset_path: str, asset_name: str) -> tuple[str, str]:
    """Return (group, category) for canonical paths and runtime hints."""
    if "/Art/Character/Ghost/Animation_Menu/" in asset_path or asset_name.endswith("_Menu"):
        return GROUP_UI, "ghost_menu"
    if "/EventScript/Event/EVENT_010/" in asset_path:
        return GROUP_FAM, "fam_event_010"
    if "/Art/Character/Fam/Animation/T_FAM_TRICK/" in asset_path or asset_name.startswith("PF_FAM_TRICK_TYPE-"):
        return GROUP_FAM, "fam_trick"
    if "/Art/Character/Fam/Animation/" in asset_path:
        return GROUP_FAM, "fam_character"
    if "/Art/Character/Ghost/Animation/" in asset_path:
        return GROUP_FAM, "ghost"
    if "/Art/Effect/Fire/Animation/" in asset_path:
        return GROUP_FAM, "effect_fire"
    if "/Art/Effect/TrickEffect/Animation/" in asset_path:
        return GROUP_FAM, "effect_trick"
    if "/Art/Prop/CoinFlip/Animation/" in asset_path:
        return GROUP_FAM, "prop_coinflip"
    if "/Art/Prop/Glass/Animation/" in asset_path:
        return GROUP_FAM, "prop_glass"
    if "/Gameplay/Search/Rabbit/" in asset_path:
        return GROUP_FAM, "rabbit"
    return GROUP_FAM, "other"


def logical_texture_path(slug: str, group: str, page_index: int) -> str:
    prefix = "textures/ui/anim" if group == GROUP_UI else "textures/anim"
    return f"{prefix}/{slug}/p{page_index}"


def logical_data_path(slug: str) -> str:
    return f"data/anim/{slug}"


def payload_rel_path(logical_path: str) -> str:
    return f"payload/{logical_path}.raw"


def payload_rel_data_path(logical_path: str) -> str:
    return f"payload/{logical_path}.json"


def priority_for(group: str, category: str) -> int:
    if group == GROUP_UI:
        return 64
    if category in ("fam_character", "fam_trick", "fam_event_010"):
        return 128
    return 160


def render_hints(default_material) -> dict:
    if default_material == "BaseM_SpriteMaterial_DisableDepthTest":
        return {"overlay": True, "depth_test": False, "alpha_test": False}
    if default_material == "MI_SpriteMaterialMask":
        return {"overlay": False, "depth_test": True, "alpha_test": True}
    return {"overlay": False, "depth_test": True, "alpha_test": False}


def loop_policy(asset_name: str, group: str, category: str, bindings: list[dict]) -> tuple[bool, str]:
    if bindings:
        return bool(bindings[0]["looping"]), "fam_animation_data_asset"
    upper = asset_name.upper()
    if "LOOP" in upper:
        return True, "default_policy"
    if group == GROUP_UI or category == "ghost":
        return True, "default_policy"
    return False, "default_policy"


# ---------------------------------------------------------------------------
# WebP RIFF container parser (stdlib, independent of Pillow)
# ---------------------------------------------------------------------------


def parse_webp_container(path: Path) -> dict:
    """Parse enough RIFF/WebP structure to verify container kind, canvas, frames, durations."""
    data = path.read_bytes()
    if len(data) < 12 or data[0:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise FlipbookError(f"{path}: not a RIFF/WEBP file")
    riff_size = struct.unpack_from("<I", data, 4)[0]
    if riff_size + 8 != len(data):
        raise FlipbookError(f"{path}: RIFF length {riff_size + 8} != file size {len(data)}")
    off = 12
    chunks: list[str] = []
    vp8x = None
    anmf: list[dict] = []
    while off < len(data):
        if off + 8 > len(data):
            raise FlipbookError(f"{path}: truncated chunk header at {off}")
        fourcc = data[off:off + 4].decode("latin1")
        size = struct.unpack_from("<I", data, off + 4)[0]
        start = off + 8
        end = start + size
        if end > len(data):
            raise FlipbookError(f"{path}: chunk {fourcc!r} size {size} overruns file")
        payload = data[start:end]
        chunks.append(fourcc)
        if fourcc == "VP8X":
            if size < 10:
                raise FlipbookError(f"{path}: short VP8X chunk")
            flags = payload[0]
            canvas_w = 1 + int.from_bytes(payload[4:7], "little")
            canvas_h = 1 + int.from_bytes(payload[7:10], "little")
            vp8x = {
                "flags": flags,
                "animated": bool(flags & 0x02),
                "width": canvas_w,
                "height": canvas_h,
            }
        elif fourcc == "ANMF":
            if size < 16:
                raise FlipbookError(f"{path}: short ANMF chunk")
            anmf.append(
                {
                    "x": int.from_bytes(payload[0:3], "little") * 2,
                    "y": int.from_bytes(payload[3:6], "little") * 2,
                    "width": 1 + int.from_bytes(payload[6:9], "little"),
                    "height": 1 + int.from_bytes(payload[9:12], "little"),
                    "duration_ms": int.from_bytes(payload[12:15], "little"),
                    "flags": payload[15],
                }
            )
        off = end + (size & 1)
    if vp8x is not None:
        if vp8x["animated"]:
            if "ANIM" not in chunks or not anmf:
                raise FlipbookError(f"{path}: animated VP8X without ANIM/ANMF")
            container = "webp-vp8x-anim"
        else:
            if anmf:
                raise FlipbookError(f"{path}: non-animated VP8X with ANMF frames")
            container = "webp-vp8x-still"
        width, height = vp8x["width"], vp8x["height"]
    elif "VP8L" in chunks:
        container = "webp-vp8l-still"
        width = height = None
        if anmf:
            raise FlipbookError(f"{path}: still VP8L with ANMF frames")
    elif "VP8 " in chunks:
        container = "webp-vp8-still"
        width = height = None
        if anmf:
            raise FlipbookError(f"{path}: still VP8 with ANMF frames")
    else:
        raise FlipbookError(f"{path}: unsupported WebP chunk layout {chunks}")
    return {
        "container": container,
        "width": width,
        "height": height,
        "chunks": chunks,
        "frames": anmf,
    }


# ---------------------------------------------------------------------------
# Pixel decode (Pillow / libwebp)
# ---------------------------------------------------------------------------


def require_pillow() -> None:
    if Image is None:
        raise FlipbookError(
            "Pillow with WebP support is required (python -m pip install pillow); "
            "no other third-party dependency is used"
        )


def pillow_versions() -> dict:
    require_pillow()
    try:
        webp_ver = pil_features.version("webp")
    except Exception:
        webp_ver = "unknown"
    import PIL

    return {"pillow": PIL.__version__, "libwebp": webp_ver}


def canonicalize_rgba(frame, zero_image):
    """Return RGBA image with RGB zeroed wherever alpha == 0.

    Animated WebP is lossy in RGB under transparent pixels; canonicalisation makes
    frame content deterministic and lets transparent padding be cropped losslessly.
    """
    alpha = frame.getchannel("A")
    bbox = alpha.getbbox()  # None when every pixel has alpha == 0
    mask = alpha.point(lambda v: 255 if v else 0)
    return Image.composite(frame, zero_image, mask), bbox


def iter_decoded_frames(path: Path):
    """Yield (index, canonical RGBA image, alpha bbox, pillow duration) per decoded frame."""
    require_pillow()
    im = Image.open(path)
    size = im.size
    n_frames = getattr(im, "n_frames", 1)
    zero = Image.new("RGBA", size, (0, 0, 0, 0))
    for i in range(n_frames):
        im.seek(i)
        im.load()
        dur = im.info.get("duration")
        frame = im.convert("RGBA")
        if frame.size != size:
            raise FlipbookError(f"{path}: frame {i} size {frame.size} != canvas {size}")
        canon, bbox = canonicalize_rgba(frame, zero)
        yield i, canon, bbox, dur


# ---------------------------------------------------------------------------
# Atlas layout
# ---------------------------------------------------------------------------


def plan_pages(unique_count: int, cell_w: int, cell_h: int,
               max_dim: int = MAX_PAGE_DIM, max_pixels: int = MAX_PAGE_PIXELS) -> list[dict]:
    """Deterministically place `unique_count` equal cells into grid pages.

    Returns a list of {"columns", "rows", "count"} dicts in page order. Every page
    satisfies columns*cell_w <= max_dim, rows*cell_h <= max_dim and
    columns*rows*cell_w*cell_h <= max_pixels.
    """
    if unique_count < 1 or cell_w < 1 or cell_h < 1:
        raise FlipbookError("invalid atlas layout input")
    if cell_w > max_dim or cell_h > max_dim or cell_w * cell_h > max_pixels:
        raise FlipbookError(f"cell {cell_w}x{cell_h} exceeds atlas page limits")
    max_cols = max(1, min(unique_count, max_dim // cell_w))
    max_rows = max(1, min(unique_count, max_dim // cell_h))
    cap_pixels = max(1, max_pixels // (cell_w * cell_h))
    # Try a single page first: pick the legal grid with the smallest padded area.
    if unique_count <= max_cols * max_rows and unique_count <= cap_pixels:
        best = None
        for cols in range(1, min(unique_count, max_cols) + 1):
            rows = (unique_count + cols - 1) // cols
            cells = cols * rows
            if rows <= max_rows and cells <= cap_pixels:
                area = cells * cell_w * cell_h
                key = (area, abs(cols - rows))
                if best is None or key < (best[0], best[1]):
                    best = (area, abs(cols - rows), cols, rows)
        if best is not None:
            return [{"columns": best[2], "rows": best[3], "count": unique_count}]
    # Multi-page: choose an approximately square grid width that still fits.
    cols = min(max_cols, max(1, math.ceil(math.sqrt(unique_count * cell_h / cell_w))))
    rows_fit = max_rows
    while cols > 1 and (rows_fit < 1 or cols * rows_fit > cap_pixels):
        cols -= 1
        rows_fit = min(max_rows, cap_pixels // cols)
    rows_fit = min(max_rows, cap_pixels // cols)
    if rows_fit < 1:
        raise FlipbookError("cannot fit one cell per page under atlas page limits")
    capacity = cols * rows_fit
    pages: list[dict] = []
    remaining = unique_count
    while remaining > 0:
        count = min(remaining, capacity)
        rows = (count + cols - 1) // cols
        pages.append({"columns": cols, "rows": rows, "count": count})
        remaining -= count
    return pages


# ---------------------------------------------------------------------------
# Flipbook conversion
# ---------------------------------------------------------------------------


def _fam_bindings_for(entry: dict, inventory: dict) -> list[dict]:
    bindings: list[dict] = []
    target = entry["assetPath"]
    for asset in inventory.get("assets", {}).get("famAnimationDataAssets", []):
        if asset.get("kind") != "flipbookPair":
            continue
        data = asset.get("data") or {}
        for side_key, side in (("flipbookFront", "front"), ("flipbookBack", "back")):
            ref = data.get(side_key)
            if not isinstance(ref, str):
                continue
            ref_path = ref.split(".", 1)[0]
            if ref_path == target:
                bindings.append(
                    {
                        "asset_name": asset["name"],
                        "asset_path": asset["assetPath"],
                        "side": side,
                        "looping": bool(data.get("looping", False)),
                        "keep_loaded": bool(data.get("keepLoaded", False)),
                    }
                )
    bindings.sort(key=lambda b: (b["asset_path"], b["side"]))
    return bindings


def convert_flipbook(entry: dict, inventory: dict, models_cache: Path, out_dir: Path) -> tuple[dict, list[dict]]:
    """Convert one inventory PaperFlipbook entry.

    Returns (descriptor, page_records). Page payloads are written under out_dir/payload/.
    """
    name = entry["name"]
    slug = slug_for(name)
    asset_path = entry["assetPath"]
    webp_rel = entry["conversion"]["output"]
    webp_path = models_cache / webp_rel
    if not webp_path.is_file():
        raise FlipbookError(f"{name}: WebP source not found: {webp_path}")
    webp_bytes = webp_path.read_bytes()
    webp_sha = sha256_bytes(webp_bytes)

    fps_num, fps_den = rational_from_fps(entry["fps"])
    frame_count = int(entry["frames"])
    keyframes_in = entry.get("keyFrames") or []
    if frame_count < 1 or entry.get("keyFrameCount") != frame_count or len(keyframes_in) != frame_count:
        raise FlipbookError(
            f"{name}: inconsistent keyframe counts frames={frame_count} "
            f"keyFrameCount={entry.get('keyFrameCount')} len(keyFrames)={len(keyframes_in)}"
        )
    for i, kf in enumerate(keyframes_in):
        if kf.get("frameRun") != 1 or not isinstance(kf.get("sprite"), str):
            raise FlipbookError(f"{name}: keyframe {i} must have frameRun=1 and a sprite name")
    distinct_sprites = sorted({kf["sprite"] for kf in keyframes_in})
    if len(distinct_sprites) != int(entry.get("spriteCount", -1)):
        raise FlipbookError(
            f"{name}: spriteCount={entry.get('spriteCount')} != distinct sprites {len(distinct_sprites)}"
        )

    container = parse_webp_container(webp_path)
    expected_durations = expected_frame_durations(frame_count, fps_num, fps_den)
    if container["container"] == "webp-vp8x-anim":
        src_frames = container["frames"]
        if len(src_frames) != frame_count:
            raise FlipbookError(
                f"{name}: WebP ANMF frame count {len(src_frames)} != inventory frames {frame_count}"
            )
        src_durations = [f["duration_ms"] for f in src_frames]
        if src_durations != expected_durations:
            raise FlipbookError(
                f"{name}: WebP frame durations {src_durations[:8]}... (sum {sum(src_durations)}) "
                f"do not match fps {fps_num}/{fps_den} cumulative schedule "
                f"(sum {sum(expected_durations)})"
            )
        if not any(f["width"] and f["height"] for f in src_frames):
            raise FlipbookError(f"{name}: empty ANMF frame table")
        duration_source = "webp-anmf"
        webp_duration_ms = sum(src_durations)
    else:
        if frame_count != 1:
            raise FlipbookError(
                f"{name}: still WebP container {container['container']} for {frame_count} frames"
            )
        src_durations = []
        duration_source = "fps-derived"
        webp_duration_ms = expected_durations[0]

    # Decode every playback frame, canonicalise, hash, and map to unique frame slots.
    slots_by_hash: dict[str, int] = {}
    slots: list[dict] = []
    sprite_hash: dict[str, str] = {}
    sprite_slot: dict[str, int] = {}
    keyframes_meta: list[dict] = []
    pillow_durations: list = []
    canvas_size = None
    decoded = 0
    for i, canon, bbox, dur in iter_decoded_frames(webp_path):
        decoded += 1
        if canvas_size is None:
            canvas_size = canon.size
        elif canon.size != canvas_size:
            raise FlipbookError(f"{name}: frame {i} canvas size changed")
        if i >= frame_count:
            raise FlipbookError(f"{name}: WebP has more decoded frames than inventory ({frame_count})")
        raw = canon.tobytes()
        h = sha256_bytes(raw)
        sprite = keyframes_in[i]["sprite"]
        prev = sprite_hash.get(sprite)
        if prev is not None and prev != h:
            raise FlipbookError(
                f"{name}: sprite {sprite} decodes to different pixels at frame {i} "
                f"({prev[:12]} vs {h[:12]})"
            )
        sprite_hash[sprite] = h
        slot = slots_by_hash.get(h)
        if slot is None:
            slot = len(slots)
            slots_by_hash[h] = slot
            slots.append({"sprite": sprite, "canvas_sha256": h, "image": canon, "bbox": bbox})
        else:
            if slots[slot]["sprite"] != sprite:
                raise FlipbookError(
                    f"{name}: different sprites {slots[slot]['sprite']} and {sprite} decode to identical pixels"
                )
        sprite_slot[sprite] = slot
        keyframes_meta.append({"slot": slot, "pixel_sha256": h})
        pillow_durations.append(dur)
    if decoded != frame_count:
        raise FlipbookError(f"{name}: decoded {decoded} WebP frames, inventory says {frame_count}")
    if len(slots) != len(distinct_sprites):
        raise FlipbookError(
            f"{name}: {len(slots)} unique pixel frames != {len(distinct_sprites)} distinct source sprites"
        )
    if len(sprite_slot) != len(distinct_sprites):
        raise FlipbookError(f"{name}: sprite slot mapping is incomplete")
    if container["container"] == "webp-vp8x-anim":
        if pillow_durations != expected_durations:
            raise FlipbookError(
                f"{name}: Pillow frame durations {pillow_durations[:8]}... disagree with fps schedule"
            )
        if container["width"] != canvas_size[0] or container["height"] != canvas_size[1]:
            raise FlipbookError(
                f"{name}: VP8X canvas {container['width']}x{container['height']} != decoded {canvas_size}"
            )

    canvas_w, canvas_h = canvas_size
    # Union content rect over every unique frame's non-transparent pixels.
    union = None
    for s in slots:
        bb = s["bbox"]
        if bb is None:
            continue
        union = bb if union is None else (
            min(union[0], bb[0]), min(union[1], bb[1]), max(union[2], bb[2]), max(union[3], bb[3])
        )
    if union is None:
        union = (0, 0, canvas_w, canvas_h)
    content_x, content_y, content_x1, content_y1 = union
    cell_w = content_x1 - content_x
    cell_h = content_y1 - content_y
    if cell_w < 1 or cell_h < 1 or content_x1 > canvas_w or content_y1 > canvas_h:
        raise FlipbookError(f"{name}: invalid content rect {union} for canvas {canvas_size}")

    # Crop each unique slot, hash the crop, and prove re-padding reproduces the
    # canonical full-canvas frame hash.
    zero = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    slot_crops: list[bytes] = []
    slot_meta_base: list[dict] = []
    for idx, s in enumerate(slots):
        crop = s["image"].crop(union)
        crop_bytes = crop.tobytes()
        crop_sha = sha256_bytes(crop_bytes)
        recon = zero.copy()
        recon.paste(crop, (content_x, content_y))
        if sha256_bytes(recon.tobytes()) != s["canvas_sha256"]:
            raise FlipbookError(f"{name}: atlas crop for slot {idx} does not reconstruct source frame")
        slot_crops.append(crop_bytes)
        slot_meta_base.append(
            {
                "slot": idx,
                "sprite": s["sprite"],
                "page": 0,
                "rect": {"x": 0, "y": 0, "width": cell_w, "height": cell_h},
                "pixel_sha256": crop_sha,
                "canvas_sha256": s["canvas_sha256"],
            }
        )
        s["image"] = None  # free decoded frame memory
    if len(slot_crops) != len(sprite_slot) and len(set(sprite_slot.values())) != len(slot_crops):
        raise FlipbookError(f"{name}: slot/crop count mismatch")

    group, category = derive_group_category(asset_path, name)
    priority = priority_for(group, category)
    layout = plan_pages(len(slots), cell_w, cell_h)

    page_records: list[dict] = []
    slot_cursor = 0
    for page_index, plan in enumerate(layout):
        cols, rows, count = plan["columns"], plan["rows"], plan["count"]
        page_w = cols * cell_w
        page_h = rows * cell_h
        page = bytearray(page_w * page_h * 4)
        row_bytes = cell_w * 4
        for k in range(count):
            slot_idx = slot_cursor + k
            col = k % cols
            row = k // cols
            crop_bytes = slot_crops[slot_idx]
            for y in range(cell_h):
                dst = ((row * cell_h + y) * page_w + col * cell_w) * 4
                src = y * row_bytes
                page[dst:dst + row_bytes] = crop_bytes[src:src + row_bytes]
            meta = slot_meta_base[slot_idx]
            meta["page"] = page_index
            meta["rect"] = {"x": col * cell_w, "y": row * cell_h, "width": cell_w, "height": cell_h}
        slot_cursor += count
        page_bytes = bytes(page)
        page_sha = sha256_bytes(page_bytes)
        logical = logical_texture_path(slug, group, page_index)
        src_rel = payload_rel_path(logical)
        write_bytes_atomic(out_dir / src_rel, page_bytes)
        compressed = len(zlib.compress(page_bytes, 6))
        codec = "zlib" if compressed * 10 <= len(page_bytes) * 9 else "none"
        page_meta = {
            "page": page_index,
            "path": logical,
            "width": page_w,
            "height": page_h,
            "columns": cols,
            "rows": rows,
            "slots": count,
            "bytes": len(page_bytes),
            "sha256": page_sha,
            "codec": codec,
        }
        page_records.append(
            {
                "page": page_index,
                "path": logical,
                "source_rel": src_rel,
                "width": page_w,
                "height": page_h,
                "bytes": len(page_bytes),
                "sha256": page_sha,
                "codec": codec,
                "slug": slug,
                "group": group,
                "priority": priority,
                "page_index": page_index,
                "page_count": len(layout),
                "slots": count,
                "columns": cols,
                "rows": rows,
                "frame_count": frame_count,
            }
        )
    if slot_cursor != len(slots):
        raise FlipbookError(f"{name}: not all slots placed in atlas pages")

    bindings = _fam_bindings_for(entry, inventory)
    loop, loop_source = loop_policy(name, group, category, bindings)
    material = entry.get("defaultMaterial")
    duration_num, duration_den = Fraction(frame_count * fps_den, fps_num).numerator, Fraction(frame_count * fps_den, fps_num).denominator
    descriptor = {
        "schema": SCHEMA_DESCRIPTOR,
        "id": slug,
        "asset_path": asset_path,
        "asset_name": name,
        "group": group,
        "category": category,
        "canvas": {"width": canvas_w, "height": canvas_h},
        "content_rect": {"x": content_x, "y": content_y, "width": cell_w, "height": cell_h},
        "pixel_format": "rgba8",
        "srgb": True,
        "fps": {"num": fps_num, "den": fps_den},
        "frame_count": frame_count,
        "duration_ms": duration_ms_for(frame_count, fps_num, fps_den),
        "duration_seconds": {"num": duration_num, "den": duration_den},
        "loop": loop,
        "loop_source": loop_source,
        "default_material": material,
        "render_hints": render_hints(material),
        "fam_bindings": bindings,
        "source": {
            "webp_file": webp_rel,
            "webp_sha256": webp_sha,
            "webp_bytes": len(webp_bytes),
            "container": container["container"],
            "frame_durations_ms": src_durations,
            "duration_source": duration_source,
            "duration_ms": webp_duration_ms,
        },
        "atlas": {
            "pixel_format": "rgba8",
            "cell_width": cell_w,
            "cell_height": cell_h,
            "page_count": len(layout),
            "pages": [
                {k: p[k] for k in ("page", "path", "width", "height", "columns", "rows", "slots", "bytes", "sha256", "codec")}
                for p in page_records
            ],
        },
        "frames": slot_meta_base,
        "keyframes": keyframes_meta,
    }
    if len(descriptor["frames"]) != len(slots) or len(descriptor["keyframes"]) != frame_count:
        raise FlipbookError(f"{name}: descriptor frame table length mismatch")
    data_rel = payload_rel_data_path(logical_data_path(slug))
    write_bytes_atomic(out_dir / data_rel, json_bytes(descriptor))
    return descriptor, page_records


# ---------------------------------------------------------------------------
# Fragment / manifest assembly
# ---------------------------------------------------------------------------


def build_fragment(descriptors: list[dict], page_records: list[dict], index_bytes: bytes) -> dict:
    entries: list[dict] = []
    # Cubic deterministic order: index data, then texture pages, then descriptors.
    index_sha = sha256_bytes(index_bytes)
    entries.append(
        {
            "path": "data/anim/index",
            "type": "data",
            "format": "json",
            "source": payload_rel_data_path("data/anim/index"),
            "residency": "preload",
            "priority": 32,
            "codec": "auto",
            "sha256": index_sha,
            "raw_size": len(index_bytes),
            "meta": {
                "dataset": "anim_flipbook_index",
                "encoding": "utf-8",
                "schema": SCHEMA_INDEX,
            },
            "note": "Flipbook animation catalog: id, asset path, group/category, logical data/atlas paths, fps, frame count, loop policy",
        }
    )
    for rec in sorted(page_records, key=lambda r: r["path"]):
        entries.append(
            {
                "path": rec["path"],
                "type": "texture",
                "format": "rgba8",
                "source": rec["source_rel"],
                "residency": "ondemand",
                "priority": rec["priority"],
                "align": 256,
                "gpu_direct": True,
                "codec": rec["codec"],
                "sha256": rec["sha256"],
                "raw_size": rec["bytes"],
                "meta": {
                    "width": rec["width"],
                    "height": rec["height"],
                    "pixel_format": "rgba8",
                    "srgb": True,
                    "mip_count": 1,
                    "pitch_bytes": rec["width"] * 4,
                },
                "note": (
                    f"{rec['slug']} RGBA8 frame-atlas page {rec['page_index']}/{rec['page_count']} "
                    f"({rec['slots']} unique frames, {rec['frame_count']} keyframes, {rec['group']} group)"
                ),
            }
        )
    for desc in sorted(descriptors, key=lambda d: d["id"]):
        data_path = logical_data_path(desc["id"])
        data_bytes = json_bytes(desc)
        priority = priority_for(desc["group"], desc["category"])
        entries.append(
            {
                "path": data_path,
                "type": "data",
                "format": "json",
                "source": payload_rel_data_path(data_path),
                "residency": "ondemand",
                "priority": priority,
                "codec": "auto",
                "deps": [p["path"] for p in desc["atlas"]["pages"]],
                "sha256": sha256_bytes(data_bytes),
                "raw_size": len(data_bytes),
                "meta": {
                    "dataset": "anim_flipbooks",
                    "encoding": "utf-8",
                    "schema": SCHEMA_DESCRIPTOR,
                },
                "note": (
                    f"dg.anim-flipbook/1 descriptor for {desc['asset_name']} "
                    f"({desc['frame_count']} frames @ {desc['fps']['num']}/{desc['fps']['den']} fps, "
                    f"{len(desc['frames'])} unique frames)"
                ),
            }
        )
    return {
        "schema": SCHEMA_FRAGMENT,
        "producer": PRODUCER,
        "notes": (
            "x09 Paper2D flipbook runtime atlases. Payloads stay in the cache "
            "(C:\\dgps4-cache\\analysis\\flipbooks) and are referenced relative to it; "
            "validate with --source-root <cache>\\analysis\\flipbooks. Compact metadata only in git."
        ),
        "entries": entries,
    }


def build_index_descriptor(descriptors: list[dict]) -> dict:
    animations = []
    for desc in sorted(descriptors, key=lambda d: d["id"]):
        animations.append(
            {
                "id": desc["id"],
                "asset_name": desc["asset_name"],
                "asset_path": desc["asset_path"],
                "group": desc["group"],
                "category": desc["category"],
                "data_path": logical_data_path(desc["id"]),
                "atlas_paths": [p["path"] for p in desc["atlas"]["pages"]],
                "canvas": desc["canvas"],
                "content_rect": desc["content_rect"],
                "fps": desc["fps"],
                "frame_count": desc["frame_count"],
                "unique_frames": len(desc["frames"]),
                "duration_ms": desc["duration_ms"],
                "loop": desc["loop"],
                "loop_source": desc["loop_source"],
                "default_material": desc["default_material"],
                "fam_bindings": [
                    {"asset_name": b["asset_name"], "side": b["side"], "looping": b["looping"]}
                    for b in desc["fam_bindings"]
                ],
            }
        )
    return {"schema": SCHEMA_INDEX, "animations": animations}


def _histogram(values) -> dict:
    counts: dict[str, int] = {}
    for v in values:
        key = str(v)
        counts[key] = counts.get(key, 0) + 1
    return {k: counts[k] for k in sorted(counts, key=lambda s: (float(s) if re.match(r"^-?\d+(\.\d+)?$", s) else 1e18, s))}


def build_manifest(descriptors: list[dict], page_records: list[dict], inventory_path: Path) -> dict:
    groups: dict[str, int] = {}
    categories: dict[str, int] = {}
    for d in descriptors:
        groups[d["group"]] = groups.get(d["group"], 0) + 1
        categories[d["category"]] = categories.get(d["category"], 0) + 1
    summary = {
        "flipbooks": len(descriptors),
        "playback_frames": sum(d["frame_count"] for d in descriptors),
        "unique_frames": sum(len(d["frames"]) for d in descriptors),
        "atlas_pages": len(page_records),
        "groups": {k: groups[k] for k in sorted(groups)},
        "categories": {k: categories[k] for k in sorted(categories)},
        "fps_values": sorted({(d["fps"]["num"] / d["fps"]["den"]) for d in descriptors}),
        "fps_histogram": _histogram((d["fps"]["num"] / d["fps"]["den"]) for d in descriptors),
        "default_material_histogram": _histogram(
            ("null" if d["default_material"] is None else d["default_material"]) for d in descriptors
        ),
        "loop_true": sum(1 for d in descriptors if d["loop"]),
        "loop_false": sum(1 for d in descriptors if not d["loop"]),
        "loop_source_histogram": _histogram(d["loop_source"] for d in descriptors),
        "fam_bound_flipbooks": sum(1 for d in descriptors if d["fam_bindings"]),
        "source_webp_bytes": sum(d["source"]["webp_bytes"] for d in descriptors),
        "atlas_raw_bytes": sum(p["bytes"] for p in page_records),
        "zlib_pages": sum(1 for p in page_records if p["codec"] == "zlib"),
        "stored_pages": sum(1 for p in page_records if p["codec"] == "none"),
    }
    return {
        "schema": SCHEMA_MANIFEST,
        "generator": GENERATOR,
        "pillow": pillow_versions(),
        "source_inventory": {
            "path": "analysis/models/model_inventory.json",
            "sha256": sha256_file(inventory_path),
        },
        "cache_layout": {
            "webp_root": "e05 models cache (default C:/dgps4-cache/analysis/models); source.webp_file is relative to it",
            "payload_root": "flipbooks cache (default C:/dgps4-cache/analysis/flipbooks); fragment sources are relative to it",
            "texture_payloads": "payload/<logical atlas path>.raw (raw RGBA8, width*height*4 bytes)",
            "data_payloads": "payload/data/anim/<slug>.json (dg.anim-flipbook/1) and payload/data/anim/index.json",
        },
        "fragment": "analysis/flipbooks/flipbook_fragment.json",
        "summary": summary,
        "flipbooks": descriptors,
    }


def select_entries(inventory: dict, name_filter: str | None, limit: int | None) -> list[dict]:
    entries = list(inventory.get("assets", {}).get("paperFlipbooks", []))
    if name_filter:
        needle = name_filter.lower()
        entries = [e for e in entries if needle in e["name"].lower() or needle in e["assetPath"].lower()]
    if limit is not None and limit > 0:
        entries = entries[:limit]
    return entries


def run_convert(inventory_path: Path, models_cache: Path, out_dir: Path,
                manifest_out: Path, fragment_out: Path,
                name_filter: str | None = None, limit: int | None = None) -> dict:
    """Full conversion. Returns the manifest dict."""
    require_pillow()
    inventory_path = inventory_path.resolve()
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    if inventory.get("schema") != "dgps4.model_inventory.v1":
        raise FlipbookError(f"unexpected inventory schema {inventory.get('schema')!r}")
    all_entries = inventory["assets"]["paperFlipbooks"]
    entries = select_entries(inventory, name_filter, limit)
    if not entries:
        raise FlipbookError("no PaperFlipbook entries selected")
    # Guard against stale payload files from a previous run with a different set.
    payload_root = out_dir / "payload"
    if payload_root.exists() and not name_filter and limit is None:
        import shutil

        shutil.rmtree(payload_root)

    descriptors: list[dict] = []
    page_records: list[dict] = []
    slugs: set[str] = set()
    for entry in entries:
        slug = slug_for(entry["name"])
        if slug in slugs:
            raise FlipbookError(f"duplicate flipbook slug {slug!r}")
        slugs.add(slug)
        desc, pages = convert_flipbook(entry, inventory, models_cache, out_dir)
        descriptors.append(desc)
        page_records.extend(pages)
    descriptors.sort(key=lambda d: d["asset_path"])
    index_desc = build_index_descriptor(descriptors)
    index_bytes = json_bytes(index_desc)
    write_bytes_atomic(out_dir / payload_rel_data_path("data/anim/index"), index_bytes)
    fragment = build_fragment(descriptors, page_records, index_bytes)
    manifest = build_manifest(descriptors, page_records, inventory_path)
    write_bytes_atomic(fragment_out, pretty_json_bytes(fragment))
    write_bytes_atomic(manifest_out, json_bytes(manifest))
    summary = manifest["summary"]
    print(
        f"CONVERTED flipbooks={summary['flipbooks']}/{len(all_entries)} "
        f"playback_frames={summary['playback_frames']} unique_frames={summary['unique_frames']} "
        f"atlas_pages={summary['atlas_pages']} atlas_raw_bytes={summary['atlas_raw_bytes']} "
        f"source_webp_bytes={summary['source_webp_bytes']} fragment_entries={len(fragment['entries'])}"
    )
    return manifest


# ---------------------------------------------------------------------------
# Verification (re-decode WebP sources + re-check cache payloads + metadata)
# ---------------------------------------------------------------------------


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise FlipbookError(message)


def _verify_descriptor_against_webp(desc: dict, inv_entry: dict, models_cache: Path, out_dir: Path) -> tuple[int, int]:
    """Verify one descriptor end-to-end. Returns (playback_frames, unique_frames)."""
    name = desc["asset_name"]
    _check(desc["schema"] == SCHEMA_DESCRIPTOR, f"{name}: bad descriptor schema")
    slug = slug_for(inv_entry["name"])
    _check(desc["id"] == slug, f"{name}: id {desc['id']} != slug {slug}")
    _check(desc["asset_path"] == inv_entry["assetPath"], f"{name}: asset_path mismatch")
    fps_num, fps_den = rational_from_fps(inv_entry["fps"])
    _check(desc["fps"] == {"num": fps_num, "den": fps_den}, f"{name}: fps mismatch vs inventory")
    frame_count = int(inv_entry["frames"])
    _check(desc["frame_count"] == frame_count, f"{name}: frame_count mismatch")
    _check(len(desc["keyframes"]) == frame_count, f"{name}: keyframes length mismatch")
    _check(len(inv_entry["keyFrames"]) == frame_count, f"{name}: inventory keyFrames length mismatch")
    expected_ms = duration_ms_for(frame_count, fps_num, fps_den)
    _check(desc["duration_ms"] == expected_ms, f"{name}: duration_ms {desc['duration_ms']} != {expected_ms}")

    webp_path = models_cache / desc["source"]["webp_file"]
    _check(webp_path.is_file(), f"{name}: WebP missing at {webp_path}")
    webp_data = webp_path.read_bytes()
    _check(sha256_bytes(webp_data) == desc["source"]["webp_sha256"], f"{name}: WebP sha256 mismatch")
    _check(len(webp_data) == desc["source"]["webp_bytes"], f"{name}: WebP bytes mismatch")
    container = parse_webp_container(webp_path)
    _check(container["container"] == desc["source"]["container"], f"{name}: container kind mismatch")
    expected_durations = expected_frame_durations(frame_count, fps_num, fps_den)
    if container["container"] == "webp-vp8x-anim":
        anmf = container["frames"]
        _check(len(anmf) == frame_count, f"{name}: ANMF frame count {len(anmf)} != {frame_count}")
        src_durs = [f["duration_ms"] for f in anmf]
        _check(src_durs == expected_durations,
               f"{name}: WebP ANMF durations mismatch fps schedule ({sum(src_durs)} vs {sum(expected_durations)} ms)")
        _check(desc["source"]["frame_durations_ms"] == src_durs, f"{name}: stored frame durations mismatch")
        _check(desc["source"]["duration_source"] == "webp-anmf", f"{name}: duration source mismatch")
        _check(desc["source"]["duration_ms"] == sum(src_durs), f"{name}: source duration_ms mismatch")
    else:
        _check(frame_count == 1, f"{name}: still container with {frame_count} frames")
        _check(desc["source"]["frame_durations_ms"] == [], f"{name}: still WebP must have empty frame durations")
        _check(desc["source"]["duration_source"] == "fps-derived", f"{name}: still duration source mismatch")
        _check(desc["source"]["duration_ms"] == expected_durations[0], f"{name}: still duration_ms mismatch")

    # Alpha union / content rect and per-frame checks.
    frames = desc["frames"]
    _check(len(frames) >= 1, f"{name}: no unique frames")
    slot_sprite: dict[int, str] = {}
    slot_hash: dict[int, str] = {}
    for s in frames:
        slot = s["slot"]
        _check(slot not in slot_sprite, f"{name}: duplicate slot {slot}")
        slot_sprite[slot] = s["sprite"]
        slot_hash[slot] = s["canvas_sha256"]
        _check(SHA256_RE.match(s["pixel_sha256"]) and SHA256_RE.match(s["canvas_sha256"]),
               f"{name}: bad slot hash format")
    _check(len(slot_sprite) == len(inv_entry["sprites"]), f"{name}: unique slot count != inventory sprites")

    sprite_hash: dict[str, str] = {}
    keyframes = desc["keyframes"]
    # Stream decode; verify duration + canonical hash + sprite mapping per playback frame.
    decoded = 0
    seen_hashes: dict[str, int] = {}
    pillow_durs = []
    for i, canon, _bbox, dur in iter_decoded_frames(webp_path):
        decoded += 1
        _check(i < frame_count, f"{name}: WebP has extra frame {i}")
        h = sha256_bytes(canon.tobytes())
        kf = keyframes[i]
        _check(kf["pixel_sha256"] == h, f"{name}: frame {i} pixel hash {h[:12]} != manifest {kf['pixel_sha256'][:12]}")
        slot = kf["slot"]
        _check(slot in slot_sprite, f"{name}: frame {i} references missing slot {slot}")
        _check(slot_hash[slot] == h, f"{name}: frame {i} hash != slot {slot} canvas hash")
        sprite = inv_entry["keyFrames"][i]["sprite"]
        _check(slot_sprite[slot] == sprite, f"{name}: frame {i} slot sprite {slot_sprite[slot]} != inventory {sprite}")
        prev = sprite_hash.get(sprite)
        _check(prev is None or prev == h, f"{name}: sprite {sprite} has inconsistent pixels")
        sprite_hash[sprite] = h
        if h in seen_hashes:
            _check(seen_hashes[h] == slot, f"{name}: frame {i} same pixels but different slot")
        seen_hashes[h] = slot
        pillow_durs.append(dur)
    _check(decoded == frame_count, f"{name}: decoded {decoded} frames != {frame_count}")
    if container["container"] == "webp-vp8x-anim":
        _check(pillow_durs == expected_durations, f"{name}: Pillow durations mismatch fps schedule")
    _check(len(seen_hashes) == len(frames), f"{name}: decoded unique hashes != manifest slots")

    # Verify content rect == union of alpha bboxes.
    union = None
    for i, canon, bbox, _dur in iter_decoded_frames(webp_path):
        if bbox is None:
            continue
        union = bbox if union is None else (
            min(union[0], bbox[0]), min(union[1], bbox[1]), max(union[2], bbox[2]), max(union[3], bbox[3])
        )
    if union is None:
        union = (0, 0, desc["canvas"]["width"], desc["canvas"]["height"])
    cr = desc["content_rect"]
    _check((cr["x"], cr["y"], cr["x"] + cr["width"], cr["y"] + cr["height"]) == union,
           f"{name}: content_rect {cr} != alpha union {union}")

    # Atlas pages: hash, dimensions, and pixel slice equality with WebP crops.
    pages = desc["atlas"]["pages"]
    _check(len(pages) == desc["atlas"]["page_count"] and len(pages) >= 1, f"{name}: page table mismatch")
    page_data: dict[int, bytes] = {}
    total_raw = 0
    for p in pages:
        _check(p["width"] * p["height"] * 4 == p["bytes"], f"{name}: page {p['page']} byte size != width*height*4")
        src = out_dir / payload_rel_path(p["path"])
        _check(src.is_file(), f"{name}: atlas payload missing: {src}")
        data = src.read_bytes()
        _check(len(data) == p["bytes"], f"{name}: page {p['page']} file size mismatch")
        _check(sha256_bytes(data) == p["sha256"], f"{name}: page {p['page']} sha256 mismatch")
        page_data[p["page"]] = data
        total_raw += len(data)

    # Reconstruct each slot cell from the atlas and compare to a fresh WebP decode.
    # Map canvas hash -> crop bytes from first playback occurrence.
    crops: dict[str, bytes] = {}
    cw, ch = cr["width"], cr["height"]
    for s in frames:
        slot = s["slot"]
        page_idx = s["page"]
        _check(page_idx in page_data, f"{name}: slot {slot} bad page {page_idx}")
        p = next(x for x in pages if x["page"] == page_idx)
        r = s["rect"]
        _check(r["width"] == cw and r["height"] == ch, f"{name}: slot {slot} rect size != cell size")
        _check(r["x"] >= 0 and r["y"] >= 0 and r["x"] + cw <= p["width"] and r["y"] + ch <= p["height"],
               f"{name}: slot {slot} rect outside page")
        pdata = page_data[page_idx]
        stride = p["width"] * 4
        row_bytes = cw * 4
        chunks = []
        for y in range(ch):
            off = (r["y"] + y) * stride + r["x"] * 4
            chunks.append(pdata[off:off + row_bytes])
        cell = b"".join(chunks)
        _check(sha256_bytes(cell) == s["pixel_sha256"], f"{name}: slot {slot} crop hash mismatch")
        crops[s["canvas_sha256"]] = cell

    zero = Image.new("RGBA", (desc["canvas"]["width"], desc["canvas"]["height"]), (0, 0, 0, 0))
    checked_slots: set[int] = set()
    for i, canon, _bbox, _dur in iter_decoded_frames(webp_path):
        h = sha256_bytes(canon.tobytes())
        kf = keyframes[i]
        slot = kf["slot"]
        if slot in checked_slots:
            continue
        checked_slots.add(slot)
        cell = crops.get(h)
        _check(cell is not None, f"{name}: no atlas crop for slot {slot}")
        cell_img = Image.frombytes("RGBA", (cw, ch), cell)
        # Re-pad crop into a full canvas and compare with the decoded WebP frame.
        recon = zero.copy()
        recon.paste(cell_img, (cr["x"], cr["y"]))
        _check(sha256_bytes(recon.tobytes()) == h, f"{name}: re-padded slot {slot} != WebP frame {i}")
        # Also compare directly to the canonical crop.
        direct = canon.crop((cr["x"], cr["y"], cr["x"] + cw, cr["y"] + ch)).tobytes()
        _check(direct == cell, f"{name}: slot {slot} crop bytes != WebP crop")
    _check(len(checked_slots) == len(frames), f"{name}: not every slot matched a decoded frame")
    return frame_count, len(frames)


def verify_fragment(fragment: dict, manifest: dict, out_dir: Path) -> None:
    _check(fragment.get("schema") == SCHEMA_FRAGMENT, "fragment schema mismatch")
    _check(fragment.get("producer") == PRODUCER, "fragment producer mismatch")
    entries = fragment.get("entries")
    _check(isinstance(entries, list) and entries, "fragment entries missing")
    by_path = {}
    for e in entries:
        path = e["path"]
        _check(path not in by_path, f"fragment duplicate path {path}")
        _check(PATH_RE.match(path) is not None, f"fragment path not canonical: {path}")
        by_path[path] = e
    descriptors = manifest["flipbooks"]
    expected_paths = {"data/anim/index"}
    pages_by_path = {}
    for desc in descriptors:
        expected_paths.add(logical_data_path(desc["id"]))
        for p in desc["atlas"]["pages"]:
            expected_paths.add(p["path"])
            pages_by_path[p["path"]] = (desc, p)
    _check(set(by_path) == expected_paths,
           f"fragment paths do not match manifest (extra={sorted(set(by_path) - expected_paths)[:3]}, "
           f"missing={sorted(expected_paths - set(by_path))[:3]})")
    for path in sorted(expected_paths):
        e = by_path[path]
        src = out_dir / e["source"]
        _check(src.is_file(), f"fragment source missing: {src}")
        data = src.read_bytes()
        _check(len(data) == e["raw_size"], f"{path}: fragment raw_size mismatch")
        _check(sha256_bytes(data) == e["sha256"], f"{path}: fragment sha256 mismatch")
        if path == "data/anim/index":
            _check(e["type"] == "data" and e["format"] == "json", "index entry type/format mismatch")
            _check(e["meta"] == {"dataset": "anim_flipbook_index", "encoding": "utf-8", "schema": SCHEMA_INDEX},
                   "index meta mismatch")
        elif path in pages_by_path:
            desc, p = pages_by_path[path]
            _check(e["type"] == "texture" and e["format"] == "rgba8", f"{path}: texture type/format mismatch")
            _check(e.get("gpu_direct") is True and e.get("align") == 256, f"{path}: texture gpu_direct/align mismatch")
            _check(e.get("codec") == p["codec"], f"{path}: codec mismatch")
            expected_meta = {
                "width": p["width"], "height": p["height"], "pixel_format": "rgba8",
                "srgb": True, "mip_count": 1, "pitch_bytes": p["width"] * 4,
            }
            _check(e["meta"] == expected_meta, f"{path}: texture meta mismatch")
            _check(e["sha256"] == p["sha256"] and e["raw_size"] == p["bytes"], f"{path}: page hash/size mismatch")
            _check(e["residency"] == "ondemand", f"{path}: residency mismatch")
            _check(e["priority"] == priority_for(desc["group"], desc["category"]), f"{path}: priority mismatch")
        else:
            slug = path.split("/")[-1]
            desc = next(d for d in descriptors if d["id"] == slug)
            _check(e["type"] == "data" and e["format"] == "json", f"{path}: data type/format mismatch")
            _check(e["meta"] == {"dataset": "anim_flipbooks", "encoding": "utf-8", "schema": SCHEMA_DESCRIPTOR},
                   f"{path}: data meta mismatch")
            _check(e.get("deps") == [p["path"] for p in desc["atlas"]["pages"]], f"{path}: deps mismatch")
            _check(e["residency"] == "ondemand", f"{path}: residency mismatch")
            _check(e["priority"] == priority_for(desc["group"], desc["category"]), f"{path}: priority mismatch")
    # Index payload must match descriptors.
    index_doc = json.loads((out_dir / payload_rel_data_path("data/anim/index")).read_text(encoding="utf-8"))
    _check(index_doc == build_index_descriptor(descriptors), "index payload mismatch")
    # Descriptor payload files equal embedded manifest entries.
    for desc in descriptors:
        doc = json.loads((out_dir / payload_rel_data_path(logical_data_path(desc["id"]))).read_text(encoding="utf-8"))
        _check(doc == desc, f"{desc['id']}: descriptor payload differs from manifest")


def verify_all(inventory_path: Path, models_cache: Path, out_dir: Path,
               manifest_path: Path, fragment_path: Path) -> dict:
    require_pillow()
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    fragment = json.loads(fragment_path.read_text(encoding="utf-8"))
    _check(manifest.get("schema") == SCHEMA_MANIFEST, "manifest schema mismatch")
    _check(manifest.get("generator") == GENERATOR, "manifest generator mismatch")
    _check(manifest["source_inventory"]["sha256"] == sha256_file(inventory_path),
           "manifest source_inventory sha256 mismatch")
    inv_entries = {e["assetPath"]: e for e in inventory["assets"]["paperFlipbooks"]}
    descriptors = manifest.get("flipbooks") or []
    _check(len(descriptors) == len(inv_entries),
           f"manifest has {len(descriptors)} flipbooks, inventory has {len(inv_entries)}")
    seen_assets = set()
    total_frames = total_unique = 0
    for desc in descriptors:
        ap = desc["asset_path"]
        _check(ap in inv_entries, f"manifest asset not in inventory: {ap}")
        _check(ap not in seen_assets, f"duplicate manifest asset {ap}")
        seen_assets.add(ap)
        f, u = _verify_descriptor_against_webp(desc, inv_entries[ap], models_cache, out_dir)
        total_frames += f
        total_unique += u
    _check(seen_assets == set(inv_entries), "manifest does not cover every inventory flipbook")
    # Recompute summary and compare.
    page_records = []
    for desc in descriptors:
        for p in desc["atlas"]["pages"]:
            page_records.append(
                {
                    "path": p["path"], "bytes": p["bytes"], "codec": p["codec"],
                    "width": p["width"], "height": p["height"],
                }
            )
    summary = manifest["summary"]
    _check(summary["flipbooks"] == len(descriptors), "summary flipbook count mismatch")
    _check(summary["playback_frames"] == total_frames, "summary playback_frames mismatch")
    _check(summary["unique_frames"] == total_unique, "summary unique_frames mismatch")
    _check(summary["atlas_pages"] == len(page_records), "summary atlas_pages mismatch")
    _check(summary["atlas_raw_bytes"] == sum(p["bytes"] for p in page_records), "summary atlas_raw_bytes mismatch")
    _check(summary["source_webp_bytes"] == sum(d["source"]["webp_bytes"] for d in descriptors),
           "summary source_webp_bytes mismatch")
    verify_fragment(fragment, manifest, out_dir)
    return {
        "flipbooks": len(descriptors),
        "playback_frames": total_frames,
        "unique_frames": total_unique,
        "atlas_pages": len(page_records),
        "atlas_raw_bytes": summary["atlas_raw_bytes"],
        "source_webp_bytes": summary["source_webp_bytes"],
        "fragment_entries": len(fragment["entries"]),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Convert e05 Paper2D flipbook WebPs into runtime animation atlases + fragment")
    ap.add_argument("--inventory", default=str(DEFAULT_INVENTORY), help="e05 model_inventory.json")
    ap.add_argument("--models-cache", default=str(default_models_cache()), help="e05 models cache root (contains flipbooks/*.webp)")
    ap.add_argument("--out", default=None, help="cache output dir for payloads (default <models-cache>/../flipbooks)")
    ap.add_argument("--manifest-out", default=str(DEFAULT_MANIFEST_OUT), help="committed compact manifest path")
    ap.add_argument("--fragment-out", default=str(DEFAULT_FRAGMENT_OUT), help="committed fragment path")
    ap.add_argument("--filter", default=None, help="only convert flipbooks whose name/path contains this substring")
    ap.add_argument("--limit", type=int, default=0, help="only convert the first N selected flipbooks (partial runs)")
    ap.add_argument("--verify", action="store_true", help="verify manifest/fragment/payloads against WebP sources (no writes)")
    args = ap.parse_args(argv)

    models_cache = Path(args.models_cache).resolve()
    out_dir = Path(args.out).resolve() if args.out else default_out_dir(models_cache).resolve()
    manifest_path = Path(args.manifest_out).resolve()
    fragment_path = Path(args.fragment_out).resolve()
    inventory_path = Path(args.inventory).resolve()
    try:
        if args.verify:
            result = verify_all(inventory_path, models_cache, out_dir, manifest_path, fragment_path)
            print(
                "VERIFY OK: flipbooks={flipbooks} playback_frames={playback_frames} "
                "unique_frames={unique_frames} atlas_pages={atlas_pages} "
                "atlas_raw_bytes={atlas_raw_bytes} source_webp_bytes={source_webp_bytes} "
                "fragment_entries={fragment_entries}".format(**result)
            )
            return 0
        run_convert(
            inventory_path, models_cache, out_dir, manifest_path, fragment_path,
            name_filter=args.filter, limit=args.limit if args.limit > 0 else None,
        )
        return 0
    except FlipbookError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
