#!/usr/bin/env python3
"""Original-vs-port screenshot parity harness for task p88 (agent-22 helper slice).

The host real-asset UI runtime renders the recovered UMG widget tree of a p18
flow scenario over a solid clear colour; the real original-game screenshots
(p49 fresh-launch / seeded-save WARP captures and the curated p02 golden
capture) show that UI composited over the live game (3D scene, boot movie,
character CG, runtime dialogue).  This tool pairs every curated original shot
with the p18 scenario that renders the same screen via the committed mapping
table (``analysis/ui/runtime/p88_shot_mapping.json``) and measures:

1. Full-frame parity with the official comparator
   (``tools/parity/imgdiff.py compare --no-heatmap``, default profile) between
   the original screenshot and the port default-clear frame.  This is expected
   to fail while the 3D/movie background is absent, and shows how far the whole
   frame is from the original.
2. UI-layer parity on the port's UI coverage only, mirroring the p18 agent-29
   method:
   * three-clear matte (preferred): when ``<scenario>_black.png`` and
     ``<scenario>_white.png`` are present next to ``<scenario>.png``, source-over
     compositing is affine in the clear colour, so ``white - black`` gives the
     exact effective coverage alpha and ``black`` is the premultiplied UI layer
     (0 = none, 1 = opaque, 2 = translucent).  The verdict uses the opaque
     pixels only, which are background-independent.
   * clear-difference region fallback (alpha-less): when only the default frame
     exists, the UI mask is every pixel whose max RGB channel differs from the
     frame background (most-common pixel colour, or ``--clear-color``) by more
     than 2 levels.  Coverage cannot be split into opaque/translucent in this
     mode, so the result is labelled lower-confidence and still comparable.
3. Provenance and reproducibility: sha256 of every PNG, decoded-RGB sha256 and
   FNV-1a 64 of both sides, port sidecar JSON sha256, verification that each
   sidecar ``fnv1a64`` equals FNV-1a 64 over the decoded RGBA frame with
   alpha=255, manifest sha256 checks, and constant-size JSON evidence with no
   host-specific paths.

All PNGs (original copies, port pair copies, imgdiff work reports) stay in
cache/work directories outside the repository; only the deterministic evidence
JSON and the mapping table are committed.

Examples (run from the repository root on Windows)::

    # 1. Decode the real p49 originals once (kept in C:/dgps4-cache):
    python tools/rev/capture/p49_evidence.py decode ^
        --bundle analysis/rev/captures/p49/boot_title --out C:/dgps4-cache/p88/originals/p49_boot_title
    python tools/rev/capture/p49_evidence.py decode ^
        --bundle analysis/rev/captures/p49/late_flow --out C:/dgps4-cache/p88/originals/p49_late_flow

    # 2. Render the p18 scenarios (default + black + white clears):
    #    dg_ui_real_flow_demo --scenario <id> --repo <repo> --pack-dir <bundle> ^
    #        --pages-dir <atlas> --width 960 --height 540 --backend quad ^
    #        --clear 0x101018FF|0x000000FF|0xFFFFFFFF --out <dir>/<id>[...].png --json <dir>/<id>[...].json

    # 3. Validate the mapping and run the parity audit:
    python tools/ui/p88_parity.py validate ^
        --originals-dir C:/dgps4-cache/p88/originals
    python tools/ui/p88_parity.py analyze ^
        --port-frames C:/dgps4-cache/p88/port_frames ^
        --originals-dir C:/dgps4-cache/p88/originals ^
        --pairs-dir C:/dgps4-cache/p88/parity_pairs ^
        --port-exe C:/dgps4-a22/repo/build/ui_base/bin/dg_ui_real_flow_demo.exe ^
        --port-label clean-base-486a7c4 ^
        --evidence analysis/ui/runtime/p88_parity.json

    # 4. Fresh re-analysis must reproduce the committed evidence byte-for-byte:
    python tools/ui/p88_parity.py check ^
        --port-frames C:/dgps4-cache/p88/port_frames ^
        --originals-dir C:/dgps4-cache/p88/originals ^
        --port-exe C:/dgps4-a22/repo/build/ui_base/bin/dg_ui_real_flow_demo.exe ^
        --port-label clean-base-486a7c4
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(SCRIPT_DIR.parent / "parity"))
import p18_agent29_parity as P18  # noqa: E402
import dgimage  # noqa: E402

SCHEMA = "dgps4.p88_parity/1"
GENERATOR = "tools/ui/p88_parity.py"
MAPPING_SCHEMA = "dgps4.p88_shot_mapping/1"
DEFAULT_MAPPING = "analysis/ui/runtime/p88_shot_mapping.json"
DEFAULT_EVIDENCE = "analysis/ui/runtime/p88_parity.json"
DEFAULT_ORIGINALS_DIR = "C:/dgps4-cache/p88/originals"
DEFAULT_P02_SHOTS = "analysis/rev/captures/shots"
SCENARIO_BINDINGS = "analysis/ui/runtime/p18_flow_bindings.json"
FRAME_W = 960
FRAME_H = 540
MATTE_THREE_CLEAR = "three_clear_matte"
MATTE_FALLBACK = "clear_diff_region_fallback"
FALLBACK_BG_DIFF_THRESHOLD = 2
FNV1A64_OFFSET = 14695981039346656037
FNV1A64_PRIME = 1099511628211
U64_MASK = 0xFFFFFFFFFFFFFFFF
UI_VERDICT_THRESHOLDS = {
    "opaque_mae_rgb_max": P18.UI_NEAR_MATCH_MAX_OPAQUE_MAE,
    "opaque_changed_pixel_fraction_max": P18.UI_NEAR_MATCH_MAX_OPAQUE_CHANGED_FRACTION,
    "opaque_content_changed_fraction_max": P18.UI_NEAR_MATCH_MAX_OPAQUE_CONTENT_CHANGED_FRACTION,
}
PAIR_COPY_SUFFIX_ORIGINAL = "__original.png"
PAIR_COPY_SUFFIX_PORT = "__port_"


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested without game assets)
# ---------------------------------------------------------------------------

def fnv1a64_bytes(data: bytes) -> int:
    """FNV-1a 64-bit hash of a byte string."""
    h = FNV1A64_OFFSET
    prime = FNV1A64_PRIME
    mask = U64_MASK
    for b in data:
        h ^= b
        h = (h * prime) & mask
    return h


def fnv1a64_hex(value: int) -> str:
    return "0x%016X" % (value & U64_MASK)


def fnv1a64_rgba_opaque(rgb: bytes, width: int, height: int) -> int:
    """FNV-1a 64 over RGBA8888 with alpha=255 (the port sidecar fingerprint)."""
    n = width * height
    if len(rgb) != n * 3:
        raise ValueError("RGB buffer length %d does not match %dx%d" % (len(rgb), width, height))
    rgba = bytearray(n * 4)
    rgba[0::4] = rgb[0::3]
    rgba[1::4] = rgb[1::3]
    rgba[2::4] = rgb[2::3]
    rgba[3::4] = b"\xff" * n
    return fnv1a64_bytes(bytes(rgba))


def parse_u64(text: Any) -> Optional[int]:
    """Parse a hex string (``0x...`` or bare) or int into an unsigned 64-bit value."""
    if text is None:
        return None
    if isinstance(text, int):
        return text & U64_MASK
    s = str(text).strip().lower()
    if s.startswith("0x"):
        s = s[2:]
    if not s:
        return None
    try:
        return int(s, 16) & U64_MASK
    except ValueError:
        return None


def rgb_hashes(rgb: bytes) -> Dict[str, str]:
    return {
        "rgb_sha256": hashlib.sha256(rgb).hexdigest(),
        "rgb_fnv1a64": fnv1a64_hex(fnv1a64_bytes(rgb)),
    }


def hash_png_and_decode(path: Path) -> Dict[str, Any]:
    """Read a PNG file, decode it with the repo dgimage decoder and hash it."""
    raw = path.read_bytes()
    width, height, rgb, meta = dgimage.decode_image(str(path))
    info: Dict[str, Any] = {
        "path": path,
        "png_bytes": len(raw),
        "png_sha256": hashlib.sha256(raw).hexdigest(),
        "width": width,
        "height": height,
        "rgb": rgb,
        "format": meta.get("format"),
        "source_color_type": meta.get("source_color_type"),
    }
    info.update(rgb_hashes(rgb))
    return info


def parse_clear_color(text: str) -> Tuple[int, int, int]:
    """Parse ``0xRRGGBBAA`` / ``#RRGGBB`` / ``RRGGBB`` into an RGB triple."""
    s = str(text).strip()
    if s.lower().startswith("0x"):
        s = s[2:]
    if s.startswith("#"):
        s = s[1:]
    if len(s) == 8:
        s = s[:6]
    if len(s) != 6:
        raise ValueError("clear colour must be 6 or 8 hex digits (e.g. 0x101018FF): %r" % text)
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def most_common_rgb(rgb: bytes, width: int, height: int) -> Tuple[int, int, int, int, float]:
    """Most frequent RGB triple in a decoded frame.

    Deterministic tie-break: the lowest packed 0xRRGGBB value wins on equal
    counts.  Returns ``(r, g, b, pixels, fraction)``.
    """
    n = width * height
    if n <= 0 or len(rgb) != n * 3:
        raise ValueError("RGB buffer length %d does not match %dx%d" % (len(rgb), width, height))
    counts: Dict[int, int] = {}
    r_ch = rgb[0::3]
    g_ch = rgb[1::3]
    b_ch = rgb[2::3]
    for i in range(n):
        key = (r_ch[i] << 16) | (g_ch[i] << 8) | b_ch[i]
        counts[key] = counts.get(key, 0) + 1
    best_key = -1
    best_count = -1
    for key, count in counts.items():
        if count > best_count or (count == best_count and key < best_key):
            best_key = key
            best_count = count
    return ((best_key >> 16) & 0xFF, (best_key >> 8) & 0xFF, best_key & 0xFF,
            best_count, round(best_count / float(n), 6))


def _zero_summary() -> Dict[str, Any]:
    return P18._ClassAcc().summary()


def analyze_fallback_region(
    ref_rgb: bytes,
    cand_rgb: bytes,
    width: int,
    height: int,
    background_rgb: Tuple[int, int, int],
    threshold: int = FALLBACK_BG_DIFF_THRESHOLD,
    background_source: str = "most_common_pixel",
    background_pixel_fraction: Optional[float] = None,
) -> Dict[str, Any]:
    """Alpha-less UI-region analysis for default-clear-only port frames.

    The region mask is every pixel whose max RGB channel differs from
    ``background_rgb`` by more than ``threshold`` levels.  The returned
    structure mirrors ``p18_agent29_parity.analyze_frames`` so the same
    ``ui_verdict`` thresholds apply; ``matte.opaque_pixels`` here means region
    pixels, not alpha-classified opaque coverage.
    """
    n = width * height
    if len(ref_rgb) != n * 3 or len(cand_rgb) != n * 3:
        raise ValueError("RGB buffer length does not match %dx%d" % (width, height))
    acc = P18._ClassAcc()
    grid = P18.REGION_GRID
    cell_pixels = [0] * (grid * grid)
    cell_sum_abs = [0] * (grid * grid)
    cell_changed = [0] * (grid * grid)
    counts = [0, 0]
    none_ref_sum = [0, 0, 0]
    changed_default = [0, 0]
    total_changed = 0
    min_x, min_y, max_x, max_y = width, height, -1, -1
    bg_r, bg_g, bg_b = background_rgb
    diff_thr = int(threshold)
    changed_thr = P18.CHANGED_CHANNEL_THRESHOLD

    for y in range(height):
        row_base = y * width
        gy = (y * grid) // height
        if gy >= grid:
            gy = grid - 1
        for x in range(width):
            i = row_base + x
            i3 = 3 * i
            rr = ref_rgb[i3]
            rg = ref_rgb[i3 + 1]
            rb = ref_rgb[i3 + 2]
            cr = cand_rgb[i3]
            cg = cand_rgb[i3 + 1]
            cb = cand_rgb[i3 + 2]
            d0 = cr - bg_r
            d1 = cg - bg_g
            d2 = cb - bg_b
            if d0 < 0:
                d0 = -d0
            if d1 < 0:
                d1 = -d1
            if d2 < 0:
                d2 = -d2
            region = d0 > diff_thr or d1 > diff_thr or d2 > diff_thr

            e0 = rr - cr
            e1 = rg - cg
            e2 = rb - cb
            a0 = -e0 if e0 < 0 else e0
            a1 = -e1 if e1 < 0 else e1
            a2 = -e2 if e2 < 0 else e2
            is_changed = a0 > changed_thr or a1 > changed_thr or a2 > changed_thr
            if is_changed:
                total_changed += 1
                changed_default[1 if region else 0] += 1
            if not region:
                counts[0] += 1
                none_ref_sum[0] += rr
                none_ref_sum[1] += rg
                none_ref_sum[2] += rb
                continue
            counts[1] += 1
            acc.add(rr, rg, rb, cr, cg, cb)
            if x < min_x:
                min_x = x
            if x > max_x:
                max_x = x
            if y < min_y:
                min_y = y
            if y > max_y:
                max_y = y
            gx = (x * grid) // width
            if gx >= grid:
                gx = grid - 1
            ci = gy * grid + gx
            cell_pixels[ci] += 1
            cell_sum_abs[ci] += a0 + a1 + a2
            if is_changed:
                cell_changed[ci] += 1

    matte: Dict[str, Any] = {
        "mode": MATTE_FALLBACK,
        "background_rgb": [int(bg_r), int(bg_g), int(bg_b)],
        "background_source": background_source,
        "background_pixel_fraction": (
            None if background_pixel_fraction is None else round(float(background_pixel_fraction), 6)
        ),
        "region_diff_threshold": diff_thr,
        "none_pixels": counts[0],
        "none_fraction": P18._ratio(counts[0], n),
        "opaque_pixels": counts[1],
        "opaque_fraction": P18._ratio(counts[1], n),
        "translucent_pixels": 0,
        "translucent_fraction": 0.0,
        "note": (
            "Alpha-less fallback: only the default-clear frame was available (no "
            "black+white clear pair), so 'opaque' counts pixels whose max channel "
            "differs from the background by more than the region threshold; opaque "
            "and translucent UI coverage are not separated and this mask is "
            "lower-confidence than the three-clear matte."
        ),
    }
    none_mean = None
    if counts[0] > 0:
        none_mean = [round(none_ref_sum[c] / float(counts[0]), 2) for c in range(3)]
    regions = []
    for r in range(grid):
        for c in range(grid):
            ci = r * grid + c
            p = cell_pixels[ci]
            regions.append({
                "name": "r%dc%d" % (r, c),
                "opaque_pixels": p,
                "mae_rgb": None if p == 0 else P18._round(cell_sum_abs[ci] / (3.0 * p), 6),
                "changed_pixel_fraction": None if p == 0 else P18._ratio(cell_changed[ci], p),
            })
    bbox = None
    if max_x >= 0:
        bbox = [min_x, min_y, max_x + 1, max_y + 1]
    translucent = _zero_summary()
    translucent["excluded_from_verdict"] = True
    translucent["reason"] = (
        "Alpha-less fallback: translucent UI coverage is not distinguishable from "
        "opaque UI coverage and is included in the region mask."
    )
    return {
        "matte": matte,
        "ui_layer": {
            "opaque": acc.summary(),
            "translucent": translucent,
            "none_excluded": {
                "pixels": counts[0],
                "reference_mean_rgb": none_mean,
                "reason": (
                    "No UI coverage detected (pixels equal to the frame background "
                    "within the region threshold): original background (3D scene / "
                    "movie / backdrop) excluded from the UI-only comparison."
                ),
            },
        },
        "opaque_bbox_xyxy": bbox,
        "changed_decomposition": {
            "total_changed_pixels": total_changed,
            "changed_pixel_fraction_of_frame": P18._ratio(total_changed, n),
            "changed_pixels_by_mask": {
                "none": changed_default[0],
                "opaque": changed_default[1],
                "translucent": 0,
            },
            "frame_fraction_changed_by_mask": {
                "none": P18._ratio(changed_default[0], n),
                "opaque": P18._ratio(changed_default[1], n),
                "translucent": 0.0,
            },
        },
        "regions_opaque": regions,
    }


def analyze_scenario_pair(
    runtime: Dict[str, Any], ref_rgb: bytes, width: int, height: int
) -> Dict[str, Any]:
    """Analyze one reference against a loaded port scenario frame."""
    if runtime["width"] != width or runtime["height"] != height:
        raise ValueError(
            "frame size mismatch: reference %dx%d vs port %dx%d"
            % (width, height, runtime["width"], runtime["height"])
        )
    if runtime["matte_mode"] == MATTE_THREE_CLEAR:
        out = P18.analyze_frames(
            runtime["classes"], runtime["black_rgb"], ref_rgb,
            runtime["default_rgb"], width, height,
        )
        out["matte"]["mode"] = MATTE_THREE_CLEAR
        out["matte"]["alpha_channel_spread_gt2_pixels"] = int(runtime["spread"])
        out["matte"]["alpha_channel_spread_gt2_fraction"] = P18._ratio(runtime["spread"], width * height)
    elif runtime["matte_mode"] == MATTE_FALLBACK:
        out = analyze_fallback_region(
            ref_rgb, runtime["default_rgb"], width, height,
            runtime["background_rgb"],
            threshold=runtime.get("background_diff_threshold", FALLBACK_BG_DIFF_THRESHOLD),
            background_source=runtime.get("background_source", "most_common_pixel"),
            background_pixel_fraction=runtime.get("background_pixel_fraction"),
        )
    else:
        raise ValueError("unknown matte mode: %r" % (runtime.get("matte_mode"),))
    out["ui_only"] = P18.ui_verdict(out["ui_layer"]["opaque"])
    return out


def summarize_port_capture(
    data: Dict[str, Any], png_sha256: str, json_sha256: str, png_bytes: int
) -> Dict[str, Any]:
    """Compact deterministic summary of a dg_ui_real_flow_demo sidecar JSON."""
    stats_in = data.get("stats", {}) or {}
    stats = {key: stats_in[key] for key in P18.CAPTURE_STATS_KEYS if key in stats_in}
    lib = data.get("library", {}) or {}
    fonts = data.get("fonts", {}) or {}
    return {
        "schema": data.get("schema"),
        "scenario": data.get("scenario"),
        "description": data.get("description"),
        "language": data.get("language"),
        "backend": data.get("backend"),
        "viewport": data.get("viewport"),
        "stack_screens": data.get("stack_screens", []),
        "stack_assets": data.get("stack_assets", []),
        "focus_path": data.get("focus_path"),
        "states": data.get("states", {}),
        "draw_calls": data.get("draw_calls"),
        "live_textures": data.get("live_textures"),
        "fnv1a64": data.get("fnv1a64"),
        "png_sha256": png_sha256,
        "json_sha256": json_sha256,
        "png_bytes": png_bytes,
        "stats": stats,
        "library": {
            "index_entries": lib.get("index_entries"),
            "lookups": lib.get("lookups"),
            "lookup_misses": lib.get("lookup_misses"),
            "uploads": lib.get("uploads"),
            "uploaded_bytes": lib.get("uploaded_bytes"),
            "read_failures": lib.get("read_failures"),
            "decode_failures": lib.get("decode_failures"),
            "upload_failures": lib.get("upload_failures"),
        },
        "fonts": {
            "pages_requested": fonts.get("pages_requested"),
            "pages_loaded": fonts.get("pages_loaded"),
            "page_failures": fonts.get("page_failures"),
            "page_bytes_loaded": fonts.get("page_bytes_loaded"),
        },
        "texture_paths_used": data.get("texture_paths_used", []),
        "font_stacks_used": data.get("font_stacks_used", []),
        "unresolved_resources": data.get("unresolved_resources", []),
        "video_brush_resources": data.get("video_brush_resources", []),
        "material_brush_resources": data.get("material_brush_resources", []),
        "sprite_brush_resources": data.get("sprite_brush_resources", []),
    }


def pair_copy_names(entry_id: str, port_scenario: str) -> Dict[str, str]:
    return {
        "original": entry_id + PAIR_COPY_SUFFIX_ORIGINAL,
        "port": entry_id + PAIR_COPY_SUFFIX_PORT + port_scenario + ".png",
    }


def _inside(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_mapping(path: Path) -> Dict[str, Any]:
    return load_json(path)


def load_scenario_ids(repo_root: Path) -> List[str]:
    doc = load_json(repo_root / SCENARIO_BINDINGS)
    return [str(s["id"]) for s in doc.get("scenarios", [])]


# ---------------------------------------------------------------------------
# Mapping validation
# ---------------------------------------------------------------------------

def _reference_path(
    entry: Dict[str, Any], reference_sets: Dict[str, Any],
    originals_dir: Path, p02_shots: Path,
) -> Optional[Path]:
    refset = reference_sets.get(entry.get("reference_set"))
    if not isinstance(refset, dict):
        return None
    if entry.get("reference_set") == "p02_golden":
        return p02_shots / str(entry.get("reference_file", ""))
    subdir = refset.get("originals_subdir")
    if not subdir:
        return None
    return originals_dir / str(subdir) / str(entry.get("reference_file", ""))


def _logical_reference_path(entry: Dict[str, Any], reference_sets: Dict[str, Any]) -> str:
    if entry.get("reference_set") == "p02_golden":
        return "analysis/rev/captures/shots/" + str(entry.get("reference_file", ""))
    refset = reference_sets.get(entry["reference_set"], {})
    return "%s/%s" % (refset.get("originals_subdir", entry["reference_set"]),
                      entry.get("reference_file", ""))


def load_reference_metadata(repo_root: Path, mapping: Dict[str, Any]) -> Dict[Tuple[str, str], Dict[str, Any]]:
    """Load manifest metadata keyed by (reference_set, lookup_name).

    Lookup name is ``shot_tag`` for p49 bundles and ``reference_file`` for the
    p02 golden manifest.
    """
    meta: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for set_name, refset in mapping.get("reference_sets", {}).items():
        manifest_rel = refset.get("manifest")
        if not manifest_rel:
            continue
        manifest_path = repo_root / manifest_rel
        if not manifest_path.is_file():
            continue
        doc = load_json(manifest_path)
        if set_name == "p02_golden":
            for shot in doc.get("curated_screenshots", []):
                fname = str(shot.get("file", "")).split("/")[-1]
                if not fname:
                    continue
                meta[(set_name, fname)] = {
                    "manifest_sha256": shot.get("sha256"),
                    "manifest_state": None,
                    "manifest_raw_name": fname,
                    "manifest_segment": shot.get("segment"),
                    "manifest_tag": shot.get("tag"),
                    "manifest_order": shot.get("order"),
                    "manifest_description": shot.get("description"),
                    "manifest_width": shot.get("width"),
                    "manifest_height": shot.get("height"),
                }
        else:
            for shot in doc.get("shots", []):
                tag = str(shot.get("tag", ""))
                if not tag:
                    continue
                meta[(set_name, tag)] = {
                    "manifest_sha256": shot.get("png_sha256"),
                    "manifest_state": shot.get("state"),
                    "manifest_raw_name": shot.get("raw_name"),
                    "manifest_segment": None,
                    "manifest_tag": tag,
                    "manifest_order": None,
                    "manifest_description": shot.get("note"),
                    "manifest_width": shot.get("width"),
                    "manifest_height": shot.get("height"),
                    "manifest_source_width": shot.get("source_width"),
                    "manifest_source_height": shot.get("source_height"),
                    "manifest_capture_method": shot.get("capture_method"),
                }
    return meta


def reference_meta_key(entry: Dict[str, Any]) -> Tuple[str, str]:
    if entry.get("reference_set") == "p02_golden":
        return (str(entry.get("reference_set")), str(entry.get("reference_file")))
    return (str(entry.get("reference_set")), str(entry.get("shot_tag")))


def validate_mapping(
    mapping: Dict[str, Any],
    repo_root: Path,
    originals_dir: Path,
    p02_shots: Path,
    scenario_ids: Optional[Sequence[str]] = None,
) -> Tuple[List[str], List[str], Dict[str, Any]]:
    """Validate the mapping table structure, references, manifests and hashes.

    Returns ``(errors, warnings, stats)``; ``errors`` is empty for a valid
    mapping.  Pure filesystem reads; does not touch the network.
    """
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(mapping, dict):
        return (["mapping root is not a JSON object"], warnings, {})
    if mapping.get("schema") != MAPPING_SCHEMA:
        errors.append("mapping schema mismatch: %r != %r" % (mapping.get("schema"), MAPPING_SCHEMA))
    classes = mapping.get("mapping_classes")
    if not isinstance(classes, dict) or not classes:
        errors.append("mapping_classes missing or empty")
        classes = {}
    reference_sets = mapping.get("reference_sets")
    if not isinstance(reference_sets, dict) or not reference_sets:
        errors.append("reference_sets missing or empty")
        reference_sets = {}
    entries = mapping.get("entries")
    if not isinstance(entries, list) or not entries:
        errors.append("entries missing or empty")
        entries = []

    if scenario_ids is None:
        try:
            scenario_ids = load_scenario_ids(repo_root)
        except (OSError, ValueError, KeyError) as exc:
            errors.append("cannot load scenario bindings %s: %s" % (SCENARIO_BINDINGS, exc))
            scenario_ids = []
    sid_set = set(scenario_ids)

    # Reference sets and manifests.
    manifest_docs: Dict[str, Dict[str, Any]] = {}
    for set_name, refset in reference_sets.items():
        if not isinstance(refset, dict):
            errors.append("reference set %s is not an object" % set_name)
            continue
        manifest_rel = refset.get("manifest")
        if not manifest_rel:
            errors.append("reference set %s missing manifest" % set_name)
            continue
        manifest_path = repo_root / str(manifest_rel)
        if not manifest_path.is_file():
            errors.append("reference set %s manifest missing: %s" % (set_name, manifest_rel))
            continue
        try:
            manifest_docs[set_name] = load_json(manifest_path)
        except (OSError, ValueError) as exc:
            errors.append("reference set %s manifest unreadable: %s" % (set_name, exc))
            continue
        if set_name != "p02_golden":
            subdir = refset.get("originals_subdir")
            if not subdir:
                errors.append("reference set %s missing originals_subdir" % set_name)
            elif not (originals_dir / str(subdir)).is_dir():
                errors.append("originals directory missing for %s: %s" % (set_name, subdir))
    if reference_sets.get("p02_golden") and not p02_shots.is_dir():
        errors.append("p02 shots directory missing: %s" % p02_shots.name)

    ref_meta = load_reference_metadata(repo_root, mapping)
    seen_ids: set = set()
    seen_refs: set = set()
    covered_by_set: Dict[str, set] = {}
    counts = {
        "entries": len(entries),
        "with_port_scenario": 0,
        "no_port_scenario": 0,
        "mapping_classes": {k: 0 for k in classes},
        "reference_sets": {k: 0 for k in reference_sets},
    }
    required = ("id", "reference_set", "reference_file", "shot_tag",
                "reference_state", "port_scenario", "mapping", "note")

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append("entry #%d is not an object" % idx)
            continue
        eid = str(entry.get("id", "#%d" % idx))
        missing = [k for k in required if k not in entry]
        if missing:
            errors.append("%s: missing fields %s" % (eid, ", ".join(missing)))
            continue
        if not isinstance(entry["id"], str) or not entry["id"].strip():
            errors.append("entry #%d: empty id" % idx)
        if entry["id"] in seen_ids:
            errors.append("duplicate entry id: %s" % entry["id"])
        seen_ids.add(entry["id"])
        if entry["reference_set"] not in reference_sets:
            errors.append("%s: unknown reference_set %r" % (eid, entry["reference_set"]))
        else:
            counts["reference_sets"][entry["reference_set"]] += 1
        ref_key = (entry["reference_set"], entry["reference_file"])
        if ref_key in seen_refs:
            errors.append("duplicate reference file: %s/%s" % ref_key)
        seen_refs.add(ref_key)
        covered_by_set.setdefault(entry["reference_set"], set()).add(entry["reference_file"])

        if not str(entry["reference_file"]).lower().endswith(".png"):
            errors.append("%s: reference_file is not a PNG" % eid)
        for text_key in ("shot_tag", "reference_state"):
            if not isinstance(entry[text_key], str) or not entry[text_key].strip():
                errors.append("%s: %s must be a non-empty string" % (eid, text_key))
        if not isinstance(entry["note"], str) or len(entry["note"].strip()) < 20:
            errors.append("%s: note must be a descriptive string (>= 20 chars)" % eid)

        mapping_class = entry["mapping"]
        if mapping_class not in classes:
            errors.append("%s: unknown mapping class %r" % (eid, mapping_class))
        else:
            counts["mapping_classes"][mapping_class] += 1
        scenario = entry["port_scenario"]
        if scenario is None:
            counts["no_port_scenario"] += 1
            if mapping_class != "no_port_scenario":
                errors.append("%s: port_scenario null requires mapping 'no_port_scenario'" % eid)
        else:
            counts["with_port_scenario"] += 1
            if mapping_class == "no_port_scenario":
                errors.append("%s: no_port_scenario must have port_scenario null" % eid)
            if not isinstance(scenario, str) or scenario not in sid_set:
                errors.append("%s: unknown p18 scenario %r" % (eid, scenario))

        # Reference file existence + manifest hash check.
        ref_path = _reference_path(entry, reference_sets, originals_dir, p02_shots)
        if ref_path is None:
            continue
        parent_exists = ref_path.parent.is_dir()
        if not parent_exists:
            # Directory-level error already reported for p49 sets; for p02 we
            # report per-file if the shots dir itself is missing.
            if entry["reference_set"] == "p02_golden":
                errors.append("%s: reference file missing (no shots dir): %s" % (eid, entry["reference_file"]))
            continue
        if not ref_path.is_file():
            errors.append("%s: reference file missing: %s" % (eid, entry["reference_file"]))
            continue

        meta = ref_meta.get(reference_meta_key(entry), {})
        expected_sha = meta.get("manifest_sha256")
        if expected_sha:
            actual_sha = P18.sha256_file(ref_path)
            if actual_sha != expected_sha:
                errors.append(
                    "%s: reference sha256 mismatch against manifest (file=%s manifest=%s)"
                    % (eid, actual_sha[:16], str(expected_sha)[:16]))
        else:
            warnings.append("%s: no manifest sha256 entry for reference" % eid)

    # Coverage: every curated manifest shot must be mapped exactly once.
    for set_name, doc in manifest_docs.items():
        covered = covered_by_set.get(set_name, set())
        if set_name == "p02_golden":
            manifest_items = [
                (str(shot.get("file", "")).split("/")[-1], shot.get("sha256"))
                for shot in doc.get("curated_screenshots", [])
            ]
            for fname, _sha in manifest_items:
                if fname and fname not in covered:
                    errors.append("reference set %s shot not mapped: %s" % (set_name, fname))
        else:
            shots = doc.get("shots", [])
            entry_by_tag = {
                str(e.get("shot_tag")): e for e in entries
                if isinstance(e, dict) and e.get("reference_set") == set_name
            }
            for shot in shots:
                tag = str(shot.get("tag", ""))
                raw_name = str(shot.get("raw_name", ""))
                if tag not in entry_by_tag:
                    errors.append("reference set %s shot tag not mapped: %s" % (set_name, tag))
                    continue
                mapped_file = str(entry_by_tag[tag].get("reference_file", ""))
                if raw_name and mapped_file != raw_name:
                    errors.append(
                        "reference set %s tag %s maps to %s but manifest raw_name is %s"
                        % (set_name, tag, mapped_file, raw_name))

    return errors, warnings, counts


# ---------------------------------------------------------------------------
# Port frame loading
# ---------------------------------------------------------------------------

def load_port_scenario(
    port_frames_dir: Path,
    scenario: str,
    clear_color_rgb: Optional[Tuple[int, int, int]] = None,
) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], List[str]]:
    """Load one scenario's frames/sidecar from a port frames directory.

    Returns ``(public_info, runtime, errors)``.  ``runtime`` carries the decoded
    RGB buffers and matte classes for comparisons; ``public_info`` is the
    deterministic evidence block.  Missing default frame yields
    ``public_info["present"] = False`` and ``runtime = None``.
    """
    errors: List[str] = []
    png_path = port_frames_dir / (scenario + ".png")
    json_path = port_frames_dir / (scenario + ".json")
    black_path = port_frames_dir / (scenario + "_black.png")
    white_path = port_frames_dir / (scenario + "_white.png")
    if not png_path.is_file():
        return ({"scenario": scenario, "present": False, "frame_png": scenario + ".png"}, None, errors)

    default = hash_png_and_decode(png_path)
    width, height = default["width"], default["height"]
    rgba_fnv = fnv1a64_rgba_opaque(default["rgb"], width, height)
    data: Optional[Dict[str, Any]] = None
    json_sha = None
    if json_path.is_file():
        raw_json = json_path.read_bytes()
        json_sha = hashlib.sha256(raw_json).hexdigest()
        try:
            data = json.loads(raw_json.decode("utf-8"))
        except ValueError as exc:
            errors.append("%s: sidecar JSON unreadable: %s" % (scenario, exc))
            data = None

    if data is not None:
        public = summarize_port_capture(data, default["png_sha256"], json_sha, default["png_bytes"])
        public["sidecar_json"] = scenario + ".json"
    else:
        public = {
            "schema": None, "scenario": scenario, "description": None, "language": None,
            "backend": None, "viewport": None, "stack_screens": [], "stack_assets": [],
            "focus_path": None, "states": {}, "draw_calls": None, "live_textures": None,
            "fnv1a64": None, "png_sha256": default["png_sha256"], "json_sha256": None,
            "png_bytes": default["png_bytes"], "stats": {},
            "library": {}, "fonts": {},
            "texture_paths_used": [], "font_stacks_used": [],
            "unresolved_resources": [], "video_brush_resources": [],
            "material_brush_resources": [], "sprite_brush_resources": [],
            "sidecar_json": None,
        }
    sidecar_fnv_text = data.get("fnv1a64") if isinstance(data, dict) else None
    sidecar_fnv_value = parse_u64(sidecar_fnv_text)
    public.update({
        "present": True,
        "frame_png": scenario + ".png",
        "width": width,
        "height": height,
        "source_png_bytes": default["png_bytes"],
        "rgb_sha256": default["rgb_sha256"],
        "rgb_fnv1a64": default["rgb_fnv1a64"],
        "rgba_opaque_fnv1a64": fnv1a64_hex(rgba_fnv),
        "sidecar_present": data is not None,
        "sidecar_json_sha256": json_sha,
        "sidecar_fnv1a64": sidecar_fnv_text,
        "sidecar_fnv1a64_matches_rgba_opaque": (
            None if data is None or sidecar_fnv_value is None
            else bool(sidecar_fnv_value == rgba_fnv)
        ),
        "sidecar_scenario_matches": (
            None if data is None else bool(str(data.get("scenario", "")) == scenario)
        ),
    })

    runtime: Dict[str, Any] = {
        "scenario": scenario,
        "width": width,
        "height": height,
        "default_rgb": default["rgb"],
        "matte_mode": MATTE_FALLBACK,
    }
    has_black = black_path.is_file()
    has_white = white_path.is_file()
    if has_black and has_white:
        black = hash_png_and_decode(black_path)
        white = hash_png_and_decode(white_path)
        if (black["width"], black["height"]) != (width, height) or \
                (white["width"], white["height"]) != (width, height):
            errors.append(
                "%s: clear frame size mismatch default=%dx%d black=%dx%d white=%dx%d"
                % (scenario, width, height, black["width"], black["height"],
                   white["width"], white["height"]))
            return (public, None, errors)
        classes, spread = P18.matte_from_clears(black["rgb"], white["rgb"], width, height)
        runtime.update({
            "matte_mode": MATTE_THREE_CLEAR,
            "black_rgb": black["rgb"],
            "white_rgb": white["rgb"],
            "classes": classes,
            "spread": spread,
        })
        public["matte_mode"] = MATTE_THREE_CLEAR
        public["matte_inputs"] = {
            "black_png_sha256": black["png_sha256"],
            "black_rgb_sha256": black["rgb_sha256"],
            "white_png_sha256": white["png_sha256"],
            "white_rgb_sha256": white["rgb_sha256"],
        }
    else:
        if has_black or has_white:
            public["incomplete_clear_set"] = True
        if clear_color_rgb is not None:
            bg = (int(clear_color_rgb[0]), int(clear_color_rgb[1]), int(clear_color_rgb[2]))
            bg_source = "cli_clear_color"
            bg_fraction = None
        else:
            r, g, b, _count, fraction = most_common_rgb(default["rgb"], width, height)
            bg = (r, g, b)
            bg_source = "most_common_pixel"
            bg_fraction = fraction
        runtime.update({
            "matte_mode": MATTE_FALLBACK,
            "background_rgb": bg,
            "background_source": bg_source,
            "background_pixel_fraction": bg_fraction,
            "background_diff_threshold": FALLBACK_BG_DIFF_THRESHOLD,
        })
        public["matte_mode"] = MATTE_FALLBACK
        public["matte_inputs"] = {
            "background_rgb": [bg[0], bg[1], bg[2]],
            "background_source": bg_source,
            "background_pixel_fraction": bg_fraction,
            "region_diff_threshold": FALLBACK_BG_DIFF_THRESHOLD,
        }
    return (public, runtime, errors)


# ---------------------------------------------------------------------------
# Full-frame comparison via tools/parity/imgdiff.py
# ---------------------------------------------------------------------------

def run_full_frame(
    imgdiff: Path, work_dir: Path, entry_id: str, ref_path: Path, cand_path: Path
) -> Dict[str, Any]:
    diff_dir = work_dir / ("full_diff_" + entry_id)
    if diff_dir.exists():
        shutil.rmtree(diff_dir)
    diff_dir.mkdir(parents=True, exist_ok=True)
    report_path = diff_dir / "report.json"
    cmd = [
        sys.executable, str(imgdiff), "compare",
        str(ref_path), str(cand_path), "--out", str(diff_dir), "--no-heatmap",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    if result.returncode not in (0, 1) or not report_path.is_file():
        raise SystemExit(
            "imgdiff failed (%d): %s\n%s\n%s" % (
                result.returncode, " ".join(cmd),
                result.stdout[-1500:], result.stderr[-1500:]))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    return P18.summarize_full_frame(report)


# ---------------------------------------------------------------------------
# Evidence assembly
# ---------------------------------------------------------------------------

def analyze(args: argparse.Namespace) -> Dict[str, Any]:
    repo: Path = args.repo
    mapping = load_mapping(args.mapping)
    scenario_ids = load_scenario_ids(repo)

    errors, warnings, validation_counts = validate_mapping(
        mapping, repo, args.originals_dir, args.p02_shots, scenario_ids)
    if errors:
        raise SystemExit("mapping validation failed:\n  - " + "\n  - ".join(errors))
    for warning in warnings:
        print("[validate warning]", warning, file=sys.stderr)

    clear_color_rgb = getattr(args, "clear_color_rgb", None)
    refsets = mapping["reference_sets"]
    entries_in = mapping["entries"]

    referenced_scenarios: List[str] = []
    for entry in entries_in:
        scenario = entry.get("port_scenario")
        if scenario and scenario not in referenced_scenarios:
            referenced_scenarios.append(scenario)

    port_frames: Dict[str, Dict[str, Any]] = {}
    runtimes: Dict[str, Optional[Dict[str, Any]]] = {}
    port_errors: List[str] = []
    for scenario in referenced_scenarios:
        info, runtime, errs = load_port_scenario(args.port_frames_dir, scenario, clear_color_rgb)
        port_frames[scenario] = info
        runtimes[scenario] = runtime
        port_errors.extend(errs)
    if port_errors:
        raise SystemExit("port frame loading failed:\n  - " + "\n  - ".join(port_errors))

    rendered_in_dir = [
        sid for sid in scenario_ids
        if (args.port_frames_dir / (sid + ".png")).is_file()
    ]

    if getattr(args, "pairs_dir", None) is not None:
        args.pairs_dir.mkdir(parents=True, exist_ok=True)
    work_dir: Path = args.work_dir
    work_dir.mkdir(parents=True, exist_ok=True)

    ref_meta = load_reference_metadata(repo, mapping)
    ref_cache: Dict[str, Dict[str, Any]] = {}
    entries: List[Dict[str, Any]] = []

    for entry in entries_in:
        eid = entry["id"]
        ref_set = entry["reference_set"]
        ref_path = _reference_path(entry, refsets, args.originals_dir, args.p02_shots)
        if ref_path is None or not ref_path.is_file():
            raise SystemExit("reference file missing for %s: %s" % (eid, entry["reference_file"]))
        cache_key = str(ref_path)
        if cache_key not in ref_cache:
            ref_cache[cache_key] = hash_png_and_decode(ref_path)
        ref = ref_cache[cache_key]
        meta = ref_meta.get(reference_meta_key(entry), {})
        manifest_sha = meta.get("manifest_sha256")
        reference_info: Dict[str, Any] = {
            "reference_set": ref_set,
            "reference_file": entry["reference_file"],
            "logical_path": _logical_reference_path(entry, refsets),
            "width": ref["width"],
            "height": ref["height"],
            "png_sha256": ref["png_sha256"],
            "png_bytes": ref["png_bytes"],
            "rgb_sha256": ref["rgb_sha256"],
            "rgb_fnv1a64": ref["rgb_fnv1a64"],
            "manifest_sha256": manifest_sha,
            "manifest_sha256_match": (
                None if not manifest_sha else bool(manifest_sha == ref["png_sha256"])
            ),
            "manifest_state": meta.get("manifest_state"),
            "manifest_raw_name": meta.get("manifest_raw_name"),
            "manifest_segment": meta.get("manifest_segment"),
            "manifest_tag": meta.get("manifest_tag"),
            "manifest_order": meta.get("manifest_order"),
            "manifest_description": meta.get("manifest_description"),
            "manifest_width": meta.get("manifest_width"),
            "manifest_height": meta.get("manifest_height"),
            "manifest_source_width": meta.get("manifest_source_width"),
            "manifest_source_height": meta.get("manifest_source_height"),
            "manifest_capture_method": meta.get("manifest_capture_method"),
        }
        base: Dict[str, Any] = {
            "id": eid,
            "reference_set": ref_set,
            "reference_file": entry["reference_file"],
            "shot_tag": entry["shot_tag"],
            "reference_state": entry["reference_state"],
            "mapping": entry["mapping"],
            "mapping_note": entry["note"],
            "reference_info": reference_info,
        }
        scenario = entry.get("port_scenario")
        if scenario is None:
            base.update({
                "status": "no_port_scenario",
                "port_scenario": None,
                "port": None,
                "pair_files": None,
            })
            entries.append(base)
            continue

        port_info = port_frames.get(scenario)
        runtime = runtimes.get(scenario)
        if not port_info or not port_info.get("present") or runtime is None:
            base.update({
                "status": "missing_port_frame",
                "port_scenario": scenario,
                "port": None,
                "pair_files": None,
            })
            entries.append(base)
            continue

        if (ref["width"], ref["height"]) != (port_info["width"], port_info["height"]):
            raise SystemExit(
                "frame size mismatch for %s: reference %dx%d vs port %s %dx%d"
                % (eid, ref["width"], ref["height"], scenario,
                   port_info["width"], port_info["height"]))

        names = pair_copy_names(eid, scenario)
        if getattr(args, "pairs_dir", None) is not None:
            shutil.copyfile(ref_path, args.pairs_dir / names["original"])
            shutil.copyfile(args.port_frames_dir / (scenario + ".png"),
                            args.pairs_dir / names["port"])

        analyzed = analyze_scenario_pair(runtime, ref["rgb"], ref["width"], ref["height"])
        if getattr(args, "skip_full_frame", False):
            full = None
        else:
            full = run_full_frame(
                args.imgdiff, work_dir, eid, ref_path,
                args.port_frames_dir / (scenario + ".png"))

        base.update({
            "status": "compared",
            "port_scenario": scenario,
            "port": {
                "scenario": scenario,
                "frame_png": port_info["frame_png"],
                "width": port_info["width"],
                "height": port_info["height"],
                "png_sha256": port_info["png_sha256"],
                "rgb_sha256": port_info["rgb_sha256"],
                "rgb_fnv1a64": port_info["rgb_fnv1a64"],
                "sidecar_json": port_info["sidecar_json"],
                "sidecar_json_sha256": port_info["sidecar_json_sha256"],
                "sidecar_fnv1a64": port_info["sidecar_fnv1a64"],
                "sidecar_fnv1a64_matches_rgba_opaque": port_info["sidecar_fnv1a64_matches_rgba_opaque"],
                "matte_mode": port_info["matte_mode"],
            },
            "pair_files": names,
            "full_frame": full,
        })
        base.update(analyzed)
        entries.append(base)

    # Summary.
    mapping_class_names = list(mapping["mapping_classes"].keys())
    compared = [e for e in entries if e["status"] == "compared"]
    by_mapping: Dict[str, Dict[str, Any]] = {}
    for mclass in mapping_class_names:
        subset = [e for e in entries if e["mapping"] == mclass]
        sub_compared = [e for e in subset if e["status"] == "compared"]
        by_mapping[mclass] = {
            "entries": len(subset),
            "with_port_scenario": sum(1 for e in subset if e.get("port_scenario")),
            "compared": len(sub_compared),
            "missing_port_frame": sum(1 for e in subset if e["status"] == "missing_port_frame"),
            "no_port_scenario": sum(1 for e in subset if e["status"] == "no_port_scenario"),
            "full_frame_pass": sum(1 for e in sub_compared
                                   if e.get("full_frame") and e["full_frame"]["verdict"] == "PASS"),
            "full_frame_fail": sum(1 for e in sub_compared
                                   if e.get("full_frame") and e["full_frame"]["verdict"] != "PASS"),
            "ui_near_match": sum(1 for e in sub_compared
                                 if e["ui_only"]["verdict"] == "UI_NEAR_MATCH"),
            "ui_residual": sum(1 for e in sub_compared
                               if e["ui_only"]["verdict"] == "UI_RESIDUAL"),
        }

    matte_mode_counts = {MATTE_THREE_CLEAR: 0, MATTE_FALLBACK: 0}
    for e in compared:
        mode = e["matte"]["mode"]
        matte_mode_counts[mode] = matte_mode_counts.get(mode, 0) + 1

    sidecar_present = [s for s in referenced_scenarios
                       if port_frames.get(s, {}).get("sidecar_present")]
    sidecar_fnv_matched = [s for s in sidecar_present
                           if port_frames[s].get("sidecar_fnv1a64_matches_rgba_opaque")]
    sidecar_fnv_mismatched = [s for s in sidecar_present
                              if port_frames[s].get("sidecar_fnv1a64_matches_rgba_opaque") is False]
    sidecar_scenario_mismatched = [s for s in sidecar_present
                                   if port_frames[s].get("sidecar_scenario_matches") is False]
    manifest_sha_mismatches = [e["id"] for e in entries
                               if e["reference_info"]["manifest_sha256_match"] is False]
    missing_manifest_sha = [e["id"] for e in entries
                            if e["reference_info"]["manifest_sha256_match"] is None]
    manifest_sha_by_set: Dict[str, Dict[str, Any]] = {}
    for e in entries:
        rset = e["reference_set"]
        block = manifest_sha_by_set.setdefault(rset, {"entries": 0, "matched": 0, "mismatched": 0, "missing": 0})
        block["entries"] += 1
        state = e["reference_info"]["manifest_sha256_match"]
        if state is True:
            block["matched"] += 1
        elif state is False:
            block["mismatched"] += 1
        else:
            block["missing"] += 1

    rendered_scenarios_set = set(rendered_in_dir)
    mapped_scenarios_set = set(referenced_scenarios)
    summary: Dict[str, Any] = {
        "entries_total": len(entries),
        "entries_with_port_scenario": sum(1 for e in entries if e.get("port_scenario")),
        "entries_no_port_scenario": sum(1 for e in entries if e["port_scenario"] is None),
        "entries_compared": len(compared),
        "entries_missing_port_frame": sum(1 for e in entries if e["status"] == "missing_port_frame"),
        "mapping_classes": {k: validation_counts["mapping_classes"].get(k, 0) for k in mapping_class_names},
        "reference_sets": {k: validation_counts["reference_sets"].get(k, 0) for k in refsets.keys()},
        "by_mapping": by_mapping,
        "port_scenarios_referenced": list(referenced_scenarios),
        "port_scenarios_rendered_in_dir": rendered_in_dir,
        "port_scenarios_missing": [s for s in referenced_scenarios
                                   if not port_frames.get(s, {}).get("present")],
        "port_scenarios_rendered_not_referenced": [s for s in rendered_in_dir
                                                   if s not in mapped_scenarios_set],
        "missing_port_frame_entries": [e["id"] for e in entries if e["status"] == "missing_port_frame"],
        "no_port_scenario_entries": [e["id"] for e in entries if e["status"] == "no_port_scenario"],
        "full_frame_pass_entries": [e["id"] for e in compared
                                    if e.get("full_frame") and e["full_frame"]["verdict"] == "PASS"],
        "full_frame_fail_entries": [e["id"] for e in compared
                                    if e.get("full_frame") and e["full_frame"]["verdict"] != "PASS"],
        "full_frame_skipped_entries": [e["id"] for e in compared if e.get("full_frame") is None],
        "ui_near_match_entries": [e["id"] for e in compared
                                  if e["ui_only"]["verdict"] == "UI_NEAR_MATCH"],
        "ui_residual_entries": [e["id"] for e in compared
                                if e["ui_only"]["verdict"] == "UI_RESIDUAL"],
        "matte_mode_counts": matte_mode_counts,
        "sidecar_checks": {
            "port_scenarios_referenced": len(referenced_scenarios),
            "port_scenarios_with_sidecar": len(sidecar_present),
            "sidecar_fnv1a64_matched": len(sidecar_fnv_matched),
            "sidecar_fnv1a64_mismatches": sidecar_fnv_mismatched,
            "sidecar_scenario_mismatches": sidecar_scenario_mismatched,
        },
        "manifest_sha_checks": {
            "by_reference_set": manifest_sha_by_set,
            "mismatched_entries": manifest_sha_mismatches,
            "missing_manifest_sha_entries": missing_manifest_sha,
        },
    }

    port_run: Dict[str, Any] = {
        "label": getattr(args, "port_label", None),
        "exe": None,
        "clear_color_override": getattr(args, "clear_color", None),
    }
    port_exe = getattr(args, "port_exe", None)
    if port_exe is not None:
        port_run["exe"] = {
            "filename": port_exe.name,
            "sha256": P18.sha256_file(port_exe),
        }

    method: Dict[str, Any] = {
        "mapping_source": DEFAULT_MAPPING,
        "mapping_classes": mapping["mapping_classes"],
        "reference_sets": {
            name: {
                "manifest": refset.get("manifest"),
                "bundle": refset.get("bundle"),
                "originals_subdir": refset.get("originals_subdir"),
                "description": refset.get("description"),
            }
            for name, refset in refsets.items()
        },
        "reference_frame_size": [FRAME_W, FRAME_H],
        "matte_extraction": {
            "three_clear": (
                "When <scenario>_black.png and <scenario>_white.png are present, "
                "source-over compositing is affine in the clear colour: "
                "white - black = (1 - alpha) * 255 and black = premultiplied UI "
                "layer. none: channel-sum delta >= 254; opaque: <= 2; "
                "translucent: otherwise (1/255 < alpha < 253/255). Identical to "
                "the p18 agent-29 matte."
            ),
            "fallback": (
                "When only <scenario>.png exists, the UI mask is the alpha-less "
                "clear-difference region: pixels whose max RGB channel differs from "
                "the frame background (most-common pixel colour, or --clear-color) "
                "by more than 2 levels. Opaque and translucent coverage are not "
                "separated in this mode."
            ),
        },
        "full_frame_comparator": "tools/parity/imgdiff.py compare --out <work>/full_diff_<id> --no-heatmap (default profile)",
        "changed_pixel_channel_threshold": P18.CHANGED_CHANNEL_THRESHOLD,
        "exact_match_channel_threshold": P18.EXACT_CHANNEL_THRESHOLD,
        "content_luma_threshold": P18.CONTENT_LUMA_THRESHOLD,
        "fallback_background_diff_threshold": FALLBACK_BG_DIFF_THRESHOLD,
        "region_grid": [P18.REGION_GRID, P18.REGION_GRID],
        "ui_verdict_thresholds": UI_VERDICT_THRESHOLDS,
        "ui_verdict_scope": (
            "Only pixels in the port UI mask (opaque matte in three-clear mode; "
            "clear-difference region in fallback mode). Pixels with no UI coverage "
            "are excluded because they belong to the absent original background "
            "(3D scene, boot movie, character CG, runtime dialogue/composite)."
        ),
        "hashes": (
            "png_sha256 over file bytes; rgb_sha256 over decoded 8-bit RGB rows; "
            "rgb_fnv1a64 = FNV-1a 64 over decoded RGB; port sidecar fnv1a64 is "
            "verified as FNV-1a 64 over RGBA8888 with alpha=255."
        ),
        "pair_copy_naming": "<entry-id>__original.png and <entry-id>__port_<scenario>.png; copied only with --pairs-dir outside the repository",
    }

    evidence: Dict[str, Any] = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "port_run": port_run,
        "mapping_source": DEFAULT_MAPPING,
        "method": method,
        "summary": summary,
        "port_frames": port_frames,
        "entries": entries,
    }
    return evidence


def print_table(evidence: Dict[str, Any]) -> None:
    print("id                                              class                 scenario                  full  mode         opaque%  mae    chg%   cchg%  verdict")
    entries = evidence.get("entries", [])
    for e in entries:
        status = e["status"]
        if status != "compared":
            print("%-47s %-21s %-25s %-5s %s" % (
                e["id"], e["mapping"], e["port_scenario"] or "-", "-", status))
            continue
        full = "skip" if e.get("full_frame") is None else str(e["full_frame"]["verdict"])
        op = e["ui_layer"]["opaque"]
        mae = "n/a" if op["mae_rgb"] is None else "%.2f" % op["mae_rgb"]
        print("%-47s %-21s %-25s %-5s %-12s %6.2f%% %-6s %5.1f%% %5.1f%% %s" % (
            e["id"], e["mapping"], e["port_scenario"], full, e["matte"]["mode"],
            100.0 * e["matte"]["opaque_fraction"], mae,
            100.0 * op["changed_pixel_fraction"],
            100.0 * op["content_changed_fraction"],
            e["ui_only"]["verdict"]))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def resolve_paths(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    args.repo = Path(args.repo).resolve()
    for name, default in (("mapping", DEFAULT_MAPPING), ("evidence", DEFAULT_EVIDENCE),
                          ("p02_shots", DEFAULT_P02_SHOTS)):
        if not hasattr(args, name):
            continue
        value = getattr(args, name)
        if value is None:
            value = default
        value = Path(value)
        if not value.is_absolute():
            value = args.repo / value
        setattr(args, name, value.resolve())
    args.originals_dir = Path(args.originals_dir).resolve()
    if hasattr(args, "imgdiff"):
        imgdiff = args.imgdiff if args.imgdiff is not None else args.repo / "tools" / "parity" / "imgdiff.py"
        if not Path(imgdiff).is_absolute() and args.imgdiff is not None:
            imgdiff = args.repo / imgdiff
        args.imgdiff = Path(imgdiff).resolve()
        if not getattr(args, "skip_full_frame", False) and not args.imgdiff.is_file():
            parser.error("imgdiff tool not found: %s" % args.imgdiff)
    if hasattr(args, "port_frames"):
        args.port_frames_dir = Path(args.port_frames).resolve()
        if not args.port_frames_dir.is_dir():
            parser.error("port frames directory not found: %s" % args.port_frames_dir)
    if hasattr(args, "pairs_dir") and args.pairs_dir is not None:
        args.pairs_dir = Path(args.pairs_dir).resolve()
        if _inside(args.pairs_dir, args.repo):
            parser.error("--pairs-dir must be outside the repository (PNG copies are never committed): %s" % args.pairs_dir)
    if hasattr(args, "work_dir"):
        if args.work_dir is None:
            args.work_dir = Path(tempfile.gettempdir()) / "p88_parity_work"
        args.work_dir = Path(args.work_dir).resolve()
        if _inside(args.work_dir, args.repo):
            parser.error("--work-dir must be outside the repository: %s" % args.work_dir)
    if hasattr(args, "port_exe") and args.port_exe is not None:
        exe = Path(args.port_exe)
        if not exe.is_absolute():
            exe = Path.cwd() / exe
        exe = exe.resolve()
        if not exe.is_file():
            parser.error("port exe not found: %s" % exe)
        args.port_exe = exe
    if hasattr(args, "clear_color") and args.clear_color is not None:
        try:
            args.clear_color_rgb = parse_clear_color(args.clear_color)
        except ValueError as exc:
            parser.error(str(exc))
    else:
        args.clear_color_rgb = None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser, analysis: bool) -> None:
        p.add_argument("--repo", default=str(REPO_ROOT))
        p.add_argument("--mapping", default=None,
                       help="mapping table JSON (default: %s)" % DEFAULT_MAPPING)
        p.add_argument("--originals-dir", default=DEFAULT_ORIGINALS_DIR,
                       help="root of decoded p49 originals with p49_boot_title/ and p49_late_flow/ subdirs")
        p.add_argument("--p02-shots", default=None,
                       help="directory with the curated p02 PNG shots (default: %s)" % DEFAULT_P02_SHOTS)
        if analysis:
            p.add_argument("--port-frames", type=Path, required=True,
                           help="directory with <scenario>.png/.json (+ optional _black/_white clears)")
            p.add_argument("--evidence", default=None,
                           help="evidence JSON output/check path (default: %s)" % DEFAULT_EVIDENCE)
            p.add_argument("--pairs-dir", type=Path, default=None,
                           help="optional cache dir outside the repo for original+port PNG pair copies")
            p.add_argument("--work-dir", type=Path, default=None,
                           help="optional imgdiff work dir outside the repo (default: <temp>/p88_parity_work)")
            p.add_argument("--imgdiff", type=Path, default=None,
                           help="path to tools/parity/imgdiff.py")
            p.add_argument("--clear-color", default=None,
                           help="background RGB override for fallback mask (e.g. 0x101018FF)")
            p.add_argument("--skip-full-frame", action="store_true",
                           help="skip full-frame imgdiff comparisons (unit tests / partial runs)")
            p.add_argument("--port-label", default=None,
                           help="free-form provenance label recorded in port_run.label")
            p.add_argument("--port-exe", type=Path, default=None,
                           help="port demo exe whose filename+sha256 are recorded in port_run.exe")

    val_p = sub.add_parser("validate", help="validate the mapping table, references, manifests and hashes")
    common(val_p, analysis=False)
    an_p = sub.add_parser("analyze", help="analyze port frames against originals and write evidence JSON")
    common(an_p, analysis=True)
    chk_p = sub.add_parser("check", help="re-analyze and compare against the committed evidence JSON")
    common(chk_p, analysis=True)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    resolve_paths(parser, args)

    if args.command == "validate":
        mapping = load_mapping(args.mapping)
        errors, warnings, counts = validate_mapping(
            mapping, args.repo, args.originals_dir, args.p02_shots)
        for warning in warnings:
            print("[warning]", warning)
        for error in errors:
            print("[error]", error)
        print("validate: %d entries, %d with port scenario, %d no_port_scenario, %d errors, %d warnings" % (
            counts.get("entries", 0), counts.get("with_port_scenario", 0),
            counts.get("no_port_scenario", 0), len(errors), len(warnings)))
        return 1 if errors else 0

    if args.command == "analyze":
        evidence = analyze(args)
        write_json(args.evidence, evidence)
        print_table(evidence)
        print("wrote", args.evidence, args.evidence.stat().st_size, "bytes")
        print("summary:", json.dumps(evidence["summary"], sort_keys=True))
        return 0

    if args.command == "check":
        if not args.evidence.is_file():
            raise SystemExit("evidence file missing: %s" % args.evidence)
        committed = load_json(args.evidence)
        evidence = analyze(args)
        if committed != evidence:
            diff_keys = [k for k in sorted(set(committed) | set(evidence))
                         if committed.get(k) != evidence.get(k)]
            print("check: MISMATCH in sections: %s" % ", ".join(diff_keys))
            return 1
        print("check: OK - %s matches fresh analysis (%d entries)" % (
            args.evidence.name, len(evidence["entries"])))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
