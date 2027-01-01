#!/usr/bin/env python3
"""DGPS4 parity screenshot comparator (perceptual + layout diff).

Compares an original/reference screenshot (p02/p49 captures) against a port
frame (host p18/p69 or PS4 capture), normalises both to a common canvas
(default 1280x720) and produces deterministic perceptual/layout metrics, a
diff heatmap PNG and a JSON report with an explicit PASS/FAIL verdict.

Stdlib only (PNG/BMP/PPM).  JPEG inputs work when Pillow is installed.

Usage:
  python tools/parity/imgdiff.py compare REF CAND --out OUT_DIR
  python tools/parity/imgdiff.py batch pairs.json --out OUT_DIR
  python tools/parity/imgdiff.py info IMAGE
  python tools/parity/imgdiff.py dump-config --profile default

Exit codes: 0 = PASS, 1 = FAIL (parity mismatch), 2 = error/usage.
See docs/parity/screenshot_diff.md for the capture protocol, metric
definitions, tolerance calibration and fixture matrix.
"""

import argparse
import copy
import hashlib
import json
import math
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import dgimage  # noqa: E402

TOOL_NAME = "tools/parity/imgdiff.py"
TOOL_VERSION = "1.0.0"
REPORT_SCHEMA = "dgps4.screenshot_diff/1"
BATCH_SCHEMA = "dgps4.screenshot_batch/1"
PAIRS_SCHEMA = "dgps4.screenshot_pairs/1"

# SSIM constants for 8-bit luma (0..255): C1=(0.01*255)^2, C2=(0.03*255)^2.
SSIM_C1 = (0.01 * 255.0) ** 2
SSIM_C2 = (0.03 * 255.0) ** 2

DEFAULT_CONFIG: Dict[str, object] = {
    "profile": "default",
    "canvas": {
        "width": 1280,
        "height": 720,
        "aspect_tolerance": 0.01,
        "matte": [0, 0, 0],
    },
    "analysis": {
        "width": 640,
        "height": 360,
        "tile_size": 4,
        "prefilter": "binomial3",
    },
    "pixel_diff_threshold": 16,
    "tiles": {
        "soft_ssim_min": 0.75,
        "hard_ssim_min": 0.55,
        "edge_floor": 4.0,
        "edge_ratio_min": 0.35,
        "edge_ratio_max": 3.0,
        "unexpected_edge_floor": 6.0,
        "color_mae_max": 24.0,
        "changed_fraction_max": 0.5,
    },
    "verdict": {
        "min_global_ssim": 0.92,
        "max_mae_rgb": 8.0,
        "min_psnr_db": 26.0,
        "max_changed_pixel_fraction": 0.01,
        "max_hard_fail_tiles": 0,
        "max_failing_tile_fraction": 0.001,
    },
    "regions": {
        "grid": [3, 3],
        "max_hard_fail_tiles": 0,
        "definitions": None,
    },
    "heatmap": {"gain": 4},
}

# Profiles are deep-merged over DEFAULT_CONFIG.  "default" measures GPU /
# filtering tolerance calibrated in docs/parity/screenshot_diff.md; "strict"
# is for deterministic host self-consistency (byte-identical frames).
PROFILES: Dict[str, Dict[str, object]] = {
    "default": {},
    "strict": {
        "analysis": {"prefilter": "none"},
        "tiles": {
            "soft_ssim_min": 0.99,
            "hard_ssim_min": 0.90,
            "edge_ratio_min": 0.90,
            "edge_ratio_max": 1.15,
            "unexpected_edge_floor": 2.0,
            "color_mae_max": 1.0,
            "changed_fraction_max": 0.05,
        },
        "verdict": {
            "min_global_ssim": 0.9995,
            "max_mae_rgb": 0.2,
            "min_psnr_db": 50.0,
            "max_changed_pixel_fraction": 0.0005,
            "max_failing_tile_fraction": 0.0005,
        },
    },
}


class ConfigError(ValueError):
    """Raised for invalid tolerance/region configuration."""


def _deep_merge(base: Dict[str, object], override: Dict[str, object]) -> Dict[str, object]:
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)  # type: ignore[arg-type]
        else:
            out[key] = copy.deepcopy(value)
    return out


def _parse_set_value(raw: str) -> object:
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def _apply_set(cfg: Dict[str, object], item: str) -> None:
    if "=" not in item:
        raise ConfigError("--set expects key.path=value, got %r" % item)
    key, raw = item.split("=", 1)
    parts = [p for p in key.strip().split(".") if p]
    if not parts:
        raise ConfigError("empty --set key")
    node: Dict[str, object] = cfg
    for part in parts[:-1]:
        nxt = node.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            node[part] = nxt
        node = nxt  # type: ignore[assignment]
    node[parts[-1]] = _parse_set_value(raw.strip())


def parse_canvas(spec: Sequence[str], cfg: Dict[str, object]) -> None:
    text = spec[0].strip().lower()
    if text == "reference":
        cfg["canvas"]["normalize"] = "reference"  # type: ignore[index]
        return
    if "x" not in text:
        raise ConfigError("canvas must be WxH, 1280x720, 1920x1080 or reference; got %r" % spec[0])
    w_s, h_s = text.split("x", 1)
    try:
        w = int(w_s)
        h = int(h_s)
    except ValueError as exc:
        raise ConfigError("invalid canvas size %r" % spec[0]) from exc
    cfg["canvas"]["width"] = w  # type: ignore[index]
    cfg["canvas"]["height"] = h  # type: ignore[index]
    cfg["canvas"]["normalize"] = "fixed"  # type: ignore[index]


def load_config(
    profile: str = "default",
    config_path: Optional[str] = None,
    sets: Optional[Sequence[str]] = None,
    normalize: Optional[str] = None,
    regions_path: Optional[str] = None,
) -> Dict[str, object]:
    if profile not in PROFILES:
        raise ConfigError("unknown profile %r (available: %s)" % (profile, ", ".join(sorted(PROFILES))))
    cfg = _deep_merge(DEFAULT_CONFIG, PROFILES[profile])
    cfg["profile"] = profile
    cfg["canvas"]["normalize"] = "fixed"  # type: ignore[index]
    if config_path:
        with open(config_path, "r", encoding="utf-8") as f:
            override = json.load(f)
        if not isinstance(override, dict):
            raise ConfigError("config file must contain a JSON object")
        if "profile" in override and override["profile"] != profile:
            # Allow a config file to select a profile only when CLI did not.
            base_profile = str(override["profile"])
            if base_profile not in PROFILES:
                raise ConfigError("config file references unknown profile %r" % base_profile)
            cfg = _deep_merge(DEFAULT_CONFIG, PROFILES[base_profile])
            cfg["profile"] = base_profile
        merged = _deep_merge(cfg, override)
        cfg = merged
    if normalize:
        parse_canvas([normalize], cfg)
    for item in sets or []:
        _apply_set(cfg, item)
    if regions_path:
        with open(regions_path, "r", encoding="utf-8") as f:
            rdata = json.load(f)
        if isinstance(rdata, list):
            defs = rdata
        elif isinstance(rdata, dict) and "regions" in rdata:
            defs = rdata["regions"]
        elif isinstance(rdata, dict) and "definitions" in rdata:
            defs = rdata["definitions"]
        else:
            raise ConfigError("regions file must be a list or contain a 'regions' list")
        cfg["regions"]["definitions"] = defs  # type: ignore[index]
    validate_config(cfg)
    return cfg


def validate_config(cfg: Dict[str, object]) -> None:
    for section in ("canvas", "analysis", "tiles", "verdict", "regions", "heatmap"):
        if not isinstance(cfg.get(section), dict):
            raise ConfigError("config section %r must be an object" % section)
    canvas = cfg["canvas"]  # type: ignore[index]
    an = cfg["analysis"]  # type: ignore[index]
    tile = an.get("tile_size")
    if not isinstance(tile, int) or tile < 4 or tile > 64:
        raise ConfigError("analysis.tile_size must be an integer in [4, 64]")
    aw = an.get("width")
    ah = an.get("height")
    if not isinstance(aw, int) or not isinstance(ah, int) or aw < 16 or ah < 16:
        raise ConfigError("analysis width/height must be integers >= 16")
    if aw % tile or ah % tile:
        raise ConfigError(
            "analysis %dx%d must be divisible by tile_size %d" % (aw, ah, tile)
        )
    prefilter = an.get("prefilter")
    if prefilter not in (None, "none", "binomial3"):
        raise ConfigError("analysis.prefilter must be 'binomial3' or 'none'")
    if canvas.get("normalize") not in ("fixed", "reference"):
        raise ConfigError("canvas.normalize must be 'fixed' or 'reference'")
    pdt = cfg.get("pixel_diff_threshold")
    if not isinstance(pdt, int) or not 0 <= pdt <= 255:
        raise ConfigError("pixel_diff_threshold must be an integer in [0, 255]")
    gain = cfg["heatmap"].get("gain") if isinstance(cfg.get("heatmap"), dict) else None
    if not isinstance(gain, int) or gain < 1:
        raise ConfigError("heatmap.gain must be an integer >= 1")
    if canvas.get("normalize") == "fixed":  # type: ignore[union-attr]
        w = canvas["width"]  # type: ignore[index]
        h = canvas["height"]  # type: ignore[index]
        if not isinstance(w, int) or not isinstance(h, int) or w < 16 or h < 16:
            raise ConfigError("canvas width/height must be integers >= 16")
    matte = canvas.get("matte", [0, 0, 0])  # type: ignore[union-attr]
    if not (isinstance(matte, list) and len(matte) == 3 and all(isinstance(v, int) and 0 <= v <= 255 for v in matte)):
        raise ConfigError("canvas.matte must be [r,g,b] in 0..255")
    at = canvas.get("aspect_tolerance", 0.01)  # type: ignore[union-attr]
    if not isinstance(at, (int, float)) or at < 0:
        raise ConfigError("canvas.aspect_tolerance must be >= 0")
    t = cfg["tiles"]  # type: ignore[index]
    if not (0.0 <= t["edge_ratio_min"] <= 1.0):
        raise ConfigError("tiles.edge_ratio_min must be in [0, 1]")
    if t["edge_ratio_max"] <= 1.0:
        raise ConfigError("tiles.edge_ratio_max must be > 1")
    if not (0.0 <= t["hard_ssim_min"] <= t["soft_ssim_min"] <= 1.0):
        raise ConfigError("require 0 <= hard_ssim_min <= soft_ssim_min <= 1")
    reg = cfg["regions"]  # type: ignore[index]
    defs = reg.get("definitions")
    grid = reg.get("grid", [3, 3])
    if not (
        isinstance(grid, list)
        and len(grid) == 2
        and all(isinstance(v, int) and 1 <= v <= 12 for v in grid)
    ):
        raise ConfigError("regions.grid must be [rows, cols] with integers in 1..12")
    if defs is not None:
        if not isinstance(defs, list) or not defs:
            raise ConfigError("regions.definitions must be a non-empty list")
        for i, rd in enumerate(defs):
            if not isinstance(rd, dict):
                raise ConfigError("region %d must be an object" % i)
            name = rd.get("name")
            rect = rd.get("rect")
            if not isinstance(name, str) or not name:
                raise ConfigError("region %d missing name" % i)
            if not (isinstance(rect, list) and len(rect) == 4 and all(isinstance(v, (int, float)) for v in rect)):
                raise ConfigError("region %r rect must be [x0,y0,x1,y1]" % name)
            x0, y0, x1, y1 = rect
            if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
                raise ConfigError("region %r rect must satisfy 0<=x0<x1<=1, 0<=y0<y1<=1" % name)


def _effective_regions(cfg: Dict[str, object]) -> List[Dict[str, object]]:
    reg = cfg["regions"]  # type: ignore[index]
    defs = reg.get("definitions")
    if defs is not None:
        return [dict(d) for d in defs]  # type: ignore[union-attr]
    grid = reg.get("grid", [3, 3])
    rows, cols = int(grid[0]), int(grid[1])  # type: ignore[index]
    if rows < 1 or cols < 1 or rows > 12 or cols > 12:
        raise ConfigError("regions.grid must be within 1..12 per axis")
    out: List[Dict[str, object]] = []
    for r in range(rows):
        for c in range(cols):
            out.append({
                "name": "r%dc%d" % (r, c),
                "rect": [c / float(cols), r / float(rows), (c + 1) / float(cols), (r + 1) / float(rows)],
            })
    return out


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _display_path(path: str, base: Optional[str]) -> str:
    """Return a portable forward-slash path for reports (relative to base if given)."""
    if base:
        try:
            rel = os.path.relpath(os.path.abspath(path), os.path.abspath(base))
            return rel.replace("\\", "/")
        except ValueError:
            pass
    return path.replace("\\", "/")


def _r(x: float, nd: int = 6) -> float:
    v = round(float(x), nd)
    if v == 0.0:
        return 0.0
    return v


def _normalize_image(
    rgb: bytes, sw: int, sh: int, cw: int, ch: int, aspect_tol: float, matte: Tuple[int, int, int]
) -> Tuple[bytes, Dict[str, object]]:
    src_aspect = sw / float(sh)
    dst_aspect = cw / float(ch)
    rel = abs(src_aspect - dst_aspect) / dst_aspect
    aspect_mismatch = rel > aspect_tol + 1e-12
    info: Dict[str, object] = {
        "source_width": sw,
        "source_height": sh,
        "target_width": cw,
        "target_height": ch,
        "aspect_mismatch": aspect_mismatch,
        "aspect_relative_error": _r(rel, 8),
    }
    if sw == cw and sh == ch:
        info["resized"] = False
        info["method"] = "none"
        return rgb, info
    if aspect_mismatch:
        out = dgimage.fit_contain(rgb, sw, sh, cw, ch, matte)
        info["resized"] = True
        info["method"] = "contain-fit"
        return out, info
    out = dgimage.resize_rgb(rgb, sw, sh, cw, ch)
    info["resized"] = True
    info["method"] = "area-box" if (sw > cw or sh > ch) else "bilinear"
    return out, info


def _compute_luma(rgb: bytes, n: int) -> List[float]:
    r = rgb[0::3]
    g = rgb[1::3]
    b = rgb[2::3]
    return [0.299 * rv + 0.587 * gv + 0.114 * bv for rv, gv, bv in zip(r, g, b)]


def _compute_edge(luma: List[float], w: int, h: int) -> List[float]:
    """Edge energy per pixel: |Y(x+1)-Y(x-1)| + |Y(y+1)-Y(y-1)| (clamped borders)."""
    n = w * h
    edge = [0.0] * n
    if w < 1 or h < 1:
        return edge
    # Border rows/columns clamp the missing neighbour to the edge pixel, so a
    # 1-pixel-high strip still reports horizontal edge energy.
    for y in range(h):
        row = y * w
        up = (y - 1) * w if y > 0 else row
        down = (y + 1) * w if y < h - 1 else row
        for x in range(w):
            left = x - 1 if x > 0 else x
            right = x + 1 if x < w - 1 else x
            gx = luma[row + right] - luma[row + left]
            if gx < 0:
                gx = -gx
            gy = luma[down + x] - luma[up + x]
            if gy < 0:
                gy = -gy
            edge[row + x] = gx + gy
    return edge


def _tile_rects(cw: int, ch: int, tile: int) -> Tuple[int, int]:
    return cw // tile, ch // tile


def _analyze_normalized(
    ref_rgb: bytes,
    cand_rgb: bytes,
    cw: int,
    ch: int,
    cfg: Dict[str, object],
) -> Tuple[Dict[str, object], Dict[str, object]]:
    """Compute global + tile metrics on the normalised analysis RGB8 grid.

    Returns (metrics, internal) where internal holds tile arrays used for
    regions, failure listing and heatmap rendering.
    """
    n = cw * ch
    acfg = cfg["analysis"]  # type: ignore[index]
    tile = int(acfg["tile_size"])
    cols, rows = _tile_rects(cw, ch, tile)
    ntiles = cols * rows
    tcfg = cfg["tiles"]  # type: ignore[index]
    pixel_thr = int(cfg["pixel_diff_threshold"])  # type: ignore[arg-type]

    ref_luma = _compute_luma(ref_rgb, n)
    cand_luma = _compute_luma(cand_rgb, n)
    ref_edge = _compute_edge(ref_luma, cw, ch)
    cand_edge = _compute_edge(cand_luma, cw, ch)

    # Per-pixel diff arrays + global stats in one pass over RGB slices.
    dsum = [0] * n
    dmax = bytearray(n)
    rr = ref_rgb[0::3]
    rg = ref_rgb[1::3]
    rb = ref_rgb[2::3]
    cr = cand_rgb[0::3]
    cg = cand_rgb[1::3]
    cb = cand_rgb[2::3]
    total_abs = 0
    total_sq = 0
    changed_pixels = 0
    max_abs = 0
    for i, (rv, gv, bv, cv_r, cv_g, cv_b) in enumerate(zip(rr, rg, rb, cr, cg, cb)):
        dr = cv_r - rv
        if dr < 0:
            dr = -dr
        dg = cv_g - gv
        if dg < 0:
            dg = -dg
        db = cv_b - bv
        if db < 0:
            db = -db
        ds = dr + dg + db
        total_abs += ds
        total_sq += dr * dr + dg * dg + db * db
        dm = dr if dr >= dg else dg
        if db > dm:
            dm = db
        dsum[i] = ds
        if dm > 255:
            dm = 255
        dmax[i] = dm
        if dm > max_abs:
            max_abs = dm
        if dm > pixel_thr:
            changed_pixels += 1

    mae_rgb = total_abs / float(3 * n)
    mse_rgb = total_sq / float(3 * n)
    if mse_rgb <= 0.0:
        psnr_db = float("inf")
    else:
        psnr_db = 10.0 * math.log10((255.0 * 255.0) / mse_rgb)
    changed_frac = changed_pixels / float(n)

    # Per-tile accumulators.
    ssim_vals = [0.0] * ntiles
    mae_vals = [0.0] * ntiles
    eref_vals = [0.0] * ntiles
    ecand_vals = [0.0] * ntiles
    dmax_vals = [0] * ntiles
    chg_vals = [0.0] * ntiles
    C1 = SSIM_C1
    C2 = SSIM_C2
    inv_n = 1.0 / float(tile * tile)
    for ty in range(rows):
        y0 = ty * tile
        for tx in range(cols):
            x0 = tx * tile
            sx = 0.0
            sy = 0.0
            sxx = 0.0
            syy = 0.0
            sxy = 0.0
            er = 0.0
            ec = 0.0
            ds_t = 0
            dm_t = 0
            ch_t = 0
            for dy in range(tile):
                base = (y0 + dy) * cw + x0
                for dx in range(tile):
                    idx = base + dx
                    a = ref_luma[idx]
                    b = cand_luma[idx]
                    sx += a
                    sy += b
                    sxx += a * a
                    syy += b * b
                    sxy += a * b
                    er += ref_edge[idx]
                    ec += cand_edge[idx]
                    ds_t += dsum[idx]
                    dmv = dmax[idx]
                    if dmv > dm_t:
                        dm_t = dmv
                    if dmv > pixel_thr:
                        ch_t += 1
            mx = sx * inv_n
            my = sy * inv_n
            vx = sxx * inv_n - mx * mx
            if vx < 0.0:
                vx = 0.0
            vy = syy * inv_n - my * my
            if vy < 0.0:
                vy = 0.0
            cov = sxy * inv_n - mx * my
            num = (2.0 * mx * my + C1) * (2.0 * cov + C2)
            den = (mx * mx + my * my + C1) * (vx + vy + C2)
            ssim = num / den if den != 0.0 else 1.0
            ti = ty * cols + tx
            ssim_vals[ti] = ssim
            mae_vals[ti] = ds_t * inv_n / 3.0
            eref_vals[ti] = er * inv_n
            ecand_vals[ti] = ec * inv_n
            dmax_vals[ti] = dm_t
            chg_vals[ti] = ch_t * inv_n

    # Tile classification.
    edge_floor = float(tcfg["edge_floor"])
    ratio_min = float(tcfg["edge_ratio_min"])
    ratio_max = float(tcfg["edge_ratio_max"])
    unexp_floor = float(tcfg["unexpected_edge_floor"])
    hard_ssim = float(tcfg["hard_ssim_min"])
    soft_ssim = float(tcfg["soft_ssim_min"])
    color_mae = float(tcfg["color_mae_max"])
    color_chg = float(tcfg["changed_fraction_max"])

    tile_reasons: List[List[str]] = [[] for _ in range(ntiles)]
    tile_hard: List[bool] = [False] * ntiles
    tile_ratio: List[float] = [0.0] * ntiles
    reason_counts = {
        "content_missing": 0,
        "unexpected_content": 0,
        "wrong_structure": 0,
        "color_mismatch": 0,
        "structure_mismatch": 0,
    }
    failing_tiles = 0
    hard_fail_tiles = 0
    for ti in range(ntiles):
        s = ssim_vals[ti]
        er = eref_vals[ti]
        ec = ecand_vals[ti]
        ratio = (ec + 0.5) / (er + 0.5)
        tile_ratio[ti] = ratio
        reasons = tile_reasons[ti]
        hard = False
        if er >= edge_floor:
            if ratio < ratio_min:
                reasons.append("content_missing")
                hard = True
            elif ratio > ratio_max:
                reasons.append("unexpected_content")
                hard = True
        elif ec >= unexp_floor and ratio > ratio_max:
            reasons.append("unexpected_content")
            hard = True
        if s < hard_ssim:
            reasons.append("wrong_structure")
            hard = True
        if mae_vals[ti] > color_mae or chg_vals[ti] > color_chg:
            reasons.append("color_mismatch")
            hard = True
        if not reasons and s < soft_ssim:
            reasons.append("structure_mismatch")
        for rsn in reasons:
            reason_counts[rsn] += 1
        tile_hard[ti] = hard
        if reasons:
            failing_tiles += 1
        if hard:
            hard_fail_tiles += 1

    ssim_sorted = sorted(ssim_vals)
    mean_ssim = sum(ssim_vals) / float(ntiles) if ntiles else 1.0
    p01_idx = min(ntiles - 1, max(0, int(round(0.01 * (ntiles - 1)))))
    p05_idx = min(ntiles - 1, max(0, int(round(0.05 * (ntiles - 1)))))
    worst_tile = min(ssim_vals) if ssim_vals else 1.0
    edge_ref_mean = sum(eref_vals) / float(ntiles) if ntiles else 0.0
    edge_cand_mean = sum(ecand_vals) / float(ntiles) if ntiles else 0.0

    metrics: Dict[str, object] = {
        "ssim_luma": _r(mean_ssim),
        "ssim_luma_p05": _r(ssim_sorted[p05_idx]),
        "ssim_luma_p01": _r(ssim_sorted[p01_idx]),
        "ssim_luma_min": _r(worst_tile),
        "mae_rgb": _r(mae_rgb),
        "psnr_db": None if psnr_db == float("inf") else _r(psnr_db),
        "max_abs_diff": int(max_abs),
        "changed_pixel_fraction": _r(changed_frac),
        "edge_ref_mean": _r(edge_ref_mean),
        "edge_cand_mean": _r(edge_cand_mean),
        "edge_ratio": _r((edge_cand_mean + 0.5) / (edge_ref_mean + 0.5)),
        "tile_grid": {"cols": cols, "rows": rows, "tile_size": tile, "total_tiles": ntiles},
        "failing_tiles": failing_tiles,
        "hard_fail_tiles": hard_fail_tiles,
        "failing_tile_fraction": _r(failing_tiles / float(ntiles) if ntiles else 0.0),
        "tile_reason_counts": reason_counts,
    }
    internal: Dict[str, object] = {
        "cols": cols,
        "rows": rows,
        "tile": tile,
        "ssim": ssim_vals,
        "mae": mae_vals,
        "edge_ref": eref_vals,
        "edge_cand": ecand_vals,
        "edge_ratio": tile_ratio,
        "dmax": dmax_vals,
        "changed_frac": chg_vals,
        "reasons": tile_reasons,
        "hard": tile_hard,
    }
    return metrics, internal


def _region_metrics(
    cfg: Dict[str, object],
    metrics: Dict[str, object],
    internal: Dict[str, object],
    cw: int,
    ch: int,
) -> List[Dict[str, object]]:
    """Per-region metrics; tile grid is the analysis grid, bounds reported in
    both analysis pixels and output-canvas pixels."""
    cols = int(internal["cols"])  # type: ignore[arg-type]
    rows = int(internal["rows"])  # type: ignore[arg-type]
    tile = int(internal["tile"])
    ssim = internal["ssim"]  # type: ignore[assignment]
    mae = internal["mae"]  # type: ignore[assignment]
    eref = internal["edge_ref"]  # type: ignore[assignment]
    ecand = internal["edge_cand"]  # type: ignore[assignment]
    reasons_all = internal["reasons"]  # type: ignore[assignment]
    hard_all = internal["hard"]  # type: ignore[assignment]
    reg_cfg = cfg["regions"]  # type: ignore[index]
    default_hard_allow = int(reg_cfg.get("max_hard_fail_tiles", 0))
    out: List[Dict[str, object]] = []
    for rd in _effective_regions(cfg):
        name = str(rd["name"])
        q = rd["rect"]  # type: ignore[index]
        c0 = min(cols - 1, max(0, int(round(float(q[0]) * cols))))
        c1 = min(cols, max(c0 + 1, int(round(float(q[2]) * cols))))
        r0 = min(rows - 1, max(0, int(round(float(q[1]) * rows))))
        r1 = min(rows, max(r0 + 1, int(round(float(q[3]) * rows))))
        sel = [ty * cols + tx for ty in range(r0, r1) for tx in range(c0, c1)]
        k = len(sel)
        ssim_sum = 0.0
        mae_sum = 0.0
        er_sum = 0.0
        ec_sum = 0.0
        failing = 0
        hard = 0
        rc = {"content_missing": 0, "unexpected_content": 0, "wrong_structure": 0, "color_mismatch": 0, "structure_mismatch": 0}
        for ti in sel:
            ssim_sum += ssim[ti]  # type: ignore[index]
            mae_sum += mae[ti]  # type: ignore[index]
            er_sum += eref[ti]  # type: ignore[index]
            ec_sum += ecand[ti]  # type: ignore[index]
            if reasons_all[ti]:  # type: ignore[index]
                failing += 1
            if hard_all[ti]:  # type: ignore[index]
                hard += 1
            for rsn in reasons_all[ti]:  # type: ignore[index]
                rc[rsn] += 1
        r_ssim = ssim_sum / k if k else 0.0
        r_mae = mae_sum / k if k else 0.0
        r_er = er_sum / k if k else 0.0
        r_ec = ec_sum / k if k else 0.0
        allow_hard = int(rd.get("max_hard_fail_tiles", default_hard_allow))
        fail_reasons: List[str] = []
        if hard > allow_hard:
            fail_reasons.append("hard_fail_tiles")
        if "min_ssim" in rd and r_ssim < float(rd["min_ssim"]):  # type: ignore[arg-type]
            fail_reasons.append("min_ssim")
        if "max_mae" in rd and r_mae > float(rd["max_mae"]):  # type: ignore[arg-type]
            fail_reasons.append("max_mae")
        if "max_failing_tiles" in rd and failing > int(rd["max_failing_tiles"]):  # type: ignore[arg-type]
            fail_reasons.append("max_failing_tiles")
        if "max_failing_tile_fraction" in rd and k and failing / float(k) > float(rd["max_failing_tile_fraction"]):  # type: ignore[arg-type]
            fail_reasons.append("max_failing_tile_fraction")
        canvas_bounds = [
            int(round(c0 * cw / float(cols))),
            int(round(r0 * ch / float(rows))),
            int(round(c1 * cw / float(cols))),
            int(round(r1 * ch / float(rows))),
        ]
        out.append({
            "name": name,
            "rect": [float(v) for v in q],  # type: ignore[union-attr]
            "tile_bounds": [c0, r0, c1, r1],
            "analysis_pixel_bounds": [c0 * tile, r0 * tile, c1 * tile, r1 * tile],
            "canvas_pixel_bounds": canvas_bounds,
            "tiles": k,
            "ssim_luma": _r(r_ssim),
            "mae_rgb": _r(r_mae),
            "edge_ref_mean": _r(r_er),
            "edge_cand_mean": _r(r_ec),
            "edge_ratio": _r((r_ec + 0.5) / (r_er + 0.5)),
            "failing_tiles": failing,
            "hard_fail_tiles": hard,
            "tile_reason_counts": rc,
            "verdict": "FAIL" if fail_reasons else "PASS",
            "failure_reasons": fail_reasons,
        })
    return out


def _verdict(
    cfg: Dict[str, object],
    metrics: Dict[str, object],
    regions: List[Dict[str, object]],
    aspect_mismatch: bool,
) -> Tuple[str, List[str]]:
    v = cfg["verdict"]  # type: ignore[index]
    reasons: List[str] = []
    if aspect_mismatch:
        reasons.append("aspect_mismatch")
    if float(metrics["ssim_luma"]) < float(v["min_global_ssim"]):  # type: ignore[arg-type]
        reasons.append("global_ssim_below_tolerance")
    if float(metrics["mae_rgb"]) > float(v["max_mae_rgb"]):  # type: ignore[arg-type]
        reasons.append("global_mae_above_tolerance")
    psnr = metrics["psnr_db"]
    if psnr is not None and float(psnr) < float(v["min_psnr_db"]):  # type: ignore[arg-type]
        reasons.append("psnr_below_tolerance")
    if float(metrics["changed_pixel_fraction"]) > float(v["max_changed_pixel_fraction"]):  # type: ignore[arg-type]
        reasons.append("changed_pixel_fraction_above_tolerance")
    if int(metrics["hard_fail_tiles"]) > int(v["max_hard_fail_tiles"]):  # type: ignore[arg-type]
        reasons.append("hard_tile_mismatches")
    if float(metrics["failing_tile_fraction"]) > float(v["max_failing_tile_fraction"]):  # type: ignore[arg-type]
        reasons.append("failing_tile_fraction_above_tolerance")
    for reg in regions:
        if reg["verdict"] == "FAIL":
            # A region hard-fail is already reported via hard_tile_mismatches; add
            # the localized name only for region-specific thresholds to keep the
            # top-level reason list stable and non-duplicative.
            extra = [r for r in reg["failure_reasons"] if r != "hard_fail_tiles"]  # type: ignore[index]
            if extra:
                reasons.append("region_%s_%s" % (reg["name"], "+".join(extra)))
    return ("FAIL" if reasons else "PASS"), reasons


def _make_heatmap(
    cw: int,
    ch: int,
    pixel_dmax: bytes,
    cfg: Dict[str, object],
    internal: Dict[str, object],
) -> bytes:
    """Render diff heatmap on the output canvas: black->red->yellow->white ramp.

    ``pixel_dmax`` is the per-pixel max-channel delta between the two
    canvas-normalised frames.  Cyan outline = failing (soft) tile; magenta
    outline = hard-fail tile (analysis tile bounds projected to canvas).
    """
    gain = int(cfg["heatmap"]["gain"])  # type: ignore[index]
    dmax = pixel_dmax
    n = cw * ch
    out = bytearray(n * 3)
    # Per-channel byte translation tables applied to the raw per-pixel max
    # delta: v = min(255, d*gain) -> black->red->yellow->white ramp.
    r_tab = [0] * 256
    g_tab = [0] * 256
    b_tab = [0] * 256
    for v in range(256):
        r = v * 3
        if r > 255:
            r = 255
        g = (v - 85) * 3
        if g < 0:
            g = 0
        elif g > 255:
            g = 255
        b = (v - 170) * 3
        if b < 0:
            b = 0
        elif b > 255:
            b = 255
        r_tab[v] = r
        g_tab[v] = g
        b_tab[v] = b
    r_map = bytes(r_tab[min(255, d * gain)] for d in range(256))
    g_map = bytes(g_tab[min(255, d * gain)] for d in range(256))
    b_map = bytes(b_tab[min(255, d * gain)] for d in range(256))
    out[0::3] = dmax.translate(r_map)
    out[1::3] = dmax.translate(g_map)
    out[2::3] = dmax.translate(b_map)
    cols = int(internal["cols"])
    rows = int(internal["rows"])
    reasons = internal["reasons"]  # type: ignore[assignment]
    hard = internal["hard"]  # type: ignore[assignment]

    def outline(tx: int, ty: int, col: Tuple[int, int, int]) -> None:
        x0 = int(round(tx * cw / float(cols)))
        x1 = max(x0, int(round((tx + 1) * cw / float(cols))) - 1)
        y0 = int(round(ty * ch / float(rows)))
        y1 = max(y0, int(round((ty + 1) * ch / float(rows))) - 1)
        if x1 >= cw:
            x1 = cw - 1
        if y1 >= ch:
            y1 = ch - 1
        cr, cg, cb = col
        for x in range(x0, x1 + 1):
            for yy in (y0, y1):
                q = (yy * cw + x) * 3
                out[q] = cr
                out[q + 1] = cg
                out[q + 2] = cb
        for y in range(y0, y1 + 1):
            for xx in (x0, x1):
                q = (y * cw + xx) * 3
                out[q] = cr
                out[q + 1] = cg
                out[q + 2] = cb

    for ty in range(rows):
        for tx in range(cols):
            ti = ty * cols + tx
            if reasons[ti]:  # type: ignore[index]
                outline(tx, ty, (255, 0, 255) if hard[ti] else (0, 255, 255))  # type: ignore[index]
    return bytes(out)


def _tile_failure_list(
    cfg: Dict[str, object], internal: Dict[str, object], limit: int = 64
) -> Tuple[List[Dict[str, object]], int]:
    cols = int(internal["cols"])
    rows = int(internal["rows"])
    tile = int(internal["tile"])
    ssim = internal["ssim"]  # type: ignore[assignment]
    mae = internal["mae"]  # type: ignore[assignment]
    eref = internal["edge_ref"]  # type: ignore[assignment]
    ecand = internal["edge_cand"]  # type: ignore[assignment]
    ratio = internal["edge_ratio"]  # type: ignore[assignment]
    dmax = internal["dmax"]  # type: ignore[assignment]
    chg = internal["changed_frac"]  # type: ignore[assignment]
    reasons = internal["reasons"]  # type: ignore[assignment]
    hard = internal["hard"]  # type: ignore[assignment]
    items: List[Dict[str, object]] = []
    total = 0
    # Rank by hard first then lowest SSIM, deterministic tiebreak (row, col).
    fail_idx = [i for i in range(len(ssim)) if reasons[i]]  # type: ignore[arg-type]
    total = len(fail_idx)
    fail_idx.sort(key=lambda i: (0 if hard[i] else 1, ssim[i], i))  # type: ignore[index]
    for i in fail_idx[:limit]:
        ty = i // cols
        tx = i % cols
        items.append({
            "col": tx,
            "row": ty,
            "x": tx * tile,
            "y": ty * tile,
            "w": tile,
            "h": tile,
            "ssim_luma": _r(ssim[i]),  # type: ignore[index]
            "mae_rgb": _r(mae[i]),  # type: ignore[index]
            "edge_ref": _r(eref[i]),  # type: ignore[index]
            "edge_cand": _r(ecand[i]),  # type: ignore[index]
            "edge_ratio": _r(ratio[i]),  # type: ignore[index]
            "max_abs_diff": int(dmax[i]),  # type: ignore[index]
            "changed_fraction": _r(chg[i]),  # type: ignore[index]
            "hard": bool(hard[i]),  # type: ignore[index]
            "reasons": list(reasons[i]),  # type: ignore[index]
        })
    return items, total


def compare_files(
    reference_path: str,
    candidate_path: str,
    cfg: Dict[str, object],
    out_dir: Optional[str] = None,
    report_path: Optional[str] = None,
    heatmap_path: Optional[str] = None,
    write_heatmap: bool = True,
    extra: Optional[Dict[str, object]] = None,
    input_base: Optional[str] = None,
    artifact_base: Optional[str] = None,
) -> Dict[str, object]:
    """Compare two screenshot files and return the JSON report dict.

    When ``out_dir`` is given (or ``report_path`` / ``heatmap_path``), the
    report JSON and heatmap PNG are written to disk.  The report itself is
    deterministic: it contains no wall-clock timestamps, uses rounded metrics
    and (with ``input_base``/``artifact_base``) only portable relative paths,
    and the heatmap PNG uses a fixed encoder.
    """
    validate_config(cfg)
    matte_list = cfg["canvas"]["matte"]  # type: ignore[index]
    matte = (int(matte_list[0]), int(matte_list[1]), int(matte_list[2]))  # type: ignore[index]

    ref_sha = _sha256_file(reference_path)
    cand_sha = _sha256_file(candidate_path)
    rw, rh, ref_rgb, ref_meta = dgimage.decode_image(reference_path, matte)
    cw0, ch0, cand_rgb, cand_meta = dgimage.decode_image(candidate_path, matte)

    canvas = cfg["canvas"]  # type: ignore[index]
    acfg = cfg["analysis"]  # type: ignore[index]
    if canvas.get("normalize") == "reference":  # type: ignore[union-attr]
        cw, ch = rw, rh
    else:
        cw, ch = int(canvas["width"]), int(canvas["height"])  # type: ignore[index]
    aspect_tol = float(canvas.get("aspect_tolerance", 0.01))  # type: ignore[union-attr]
    aw, ah = int(acfg["width"]), int(acfg["height"])

    ref_norm, ref_norm_info = _normalize_image(ref_rgb, rw, rh, cw, ch, aspect_tol, matte)
    cand_norm, cand_norm_info = _normalize_image(cand_rgb, cw0, ch0, cw, ch, aspect_tol, matte)
    aspect_mismatch = bool(ref_norm_info["aspect_mismatch"] or cand_norm_info["aspect_mismatch"])

    # Analysis grid (default 640x360): both frames are resampled identically
    # before tile metrics so capture-resolution and mild filtering differences
    # are averaged out.  Default tiles are 4x4 analysis px (8x8 canvas px at
    # 1280x720, i.e. 160x90 = 14400 tiles).
    # A separable binomial [1,2,1]/4 prefilter runs on both frames first; the
    # "strict" profile disables it.
    ref_an = dgimage.resize_rgb(ref_norm, cw, ch, aw, ah)
    cand_an = dgimage.resize_rgb(cand_norm, cw, ch, aw, ah)
    if acfg.get("prefilter", "binomial3") == "binomial3":
        ref_an = dgimage.blur_binomial3_rgb(ref_an, aw, ah)
        cand_an = dgimage.blur_binomial3_rgb(cand_an, aw, ah)
    metrics, internal = _analyze_normalized(ref_an, cand_an, aw, ah, cfg)
    regions = _region_metrics(cfg, metrics, internal, cw, ch)
    verdict, failure_reasons = _verdict(cfg, metrics, regions, aspect_mismatch)
    tile_failures, tile_failures_total = _tile_failure_list(cfg, internal)

    # Canvas-resolution per-pixel max delta for the heatmap artifact.
    rr_c = ref_norm[0::3]
    rg_c = ref_norm[1::3]
    rb_c = ref_norm[2::3]
    cr_c = cand_norm[0::3]
    cg_c = cand_norm[1::3]
    cb_c = cand_norm[2::3]
    canvas_dmax = bytearray(cw * ch)
    for i, (rv, gv, bv, cv_r, cv_g, cv_b) in enumerate(zip(rr_c, rg_c, rb_c, cr_c, cg_c, cb_c)):
        dr = cv_r - rv
        if dr < 0:
            dr = -dr
        dg = cv_g - gv
        if dg < 0:
            dg = -dg
        db = cv_b - bv
        if db < 0:
            db = -db
        dm = dr if dr >= dg else dg
        if db > dm:
            dm = db
        canvas_dmax[i] = 255 if dm > 255 else dm

    report: Dict[str, object] = {
        "schema": REPORT_SCHEMA,
        "tool": {"name": TOOL_NAME, "version": TOOL_VERSION},
        "verdict": verdict,
        "failure_reasons": failure_reasons,
        "profile": cfg["profile"],
        "inputs": {
            "reference": {
                "path": _display_path(reference_path, input_base),
                "sha256": ref_sha,
                "format": ref_meta["format"],
                "width": rw,
                "height": rh,
                "source_channels": ref_meta["source_channels"],
                "alpha_composited": ref_meta["alpha_composited"],
            },
            "candidate": {
                "path": _display_path(candidate_path, input_base),
                "sha256": cand_sha,
                "format": cand_meta["format"],
                "width": cw0,
                "height": ch0,
                "source_channels": cand_meta["source_channels"],
                "alpha_composited": cand_meta["alpha_composited"],
            },
        },
        "normalization": {
            "canvas_width": cw,
            "canvas_height": ch,
            "analysis_width": aw,
            "analysis_height": ah,
            "analysis_tile_size": int(acfg["tile_size"]),
            "analysis_prefilter": acfg.get("prefilter", "binomial3"),
            "mode": canvas.get("normalize", "fixed"),  # type: ignore[union-attr]
            "matte": [matte[0], matte[1], matte[2]],
            "reference": ref_norm_info,
            "candidate": cand_norm_info,
            "aspect_mismatch": aspect_mismatch,
        },
        "metrics": metrics,
        "regions": regions,
        "failures": {
            "tile_count": tile_failures_total,
            "truncated": tile_failures_total > len(tile_failures),
            "tiles": tile_failures,
        },
        "tolerances": cfg,
        "artifacts": {},
    }
    if extra:
        for k, v in extra.items():
            report[k] = v

    # Artifacts: heatmap PNG and report JSON.
    final_report_path = report_path
    final_heatmap_path = heatmap_path
    if out_dir:
        if final_report_path is None:
            final_report_path = os.path.join(out_dir, "report.json")
        if final_heatmap_path is None and write_heatmap:
            final_heatmap_path = os.path.join(out_dir, "heatmap.png")
    if final_report_path or final_heatmap_path:
        # Ensure directories exist.
        for pth in (final_report_path, final_heatmap_path):
            if pth:
                parent = os.path.dirname(os.path.abspath(pth))
                os.makedirs(parent, exist_ok=True)
    if final_heatmap_path and write_heatmap:
        heat_rgb = _make_heatmap(cw, ch, canvas_dmax, cfg, internal)
        heat_bytes = dgimage.encode_png(cw, ch, heat_rgb)
        with open(final_heatmap_path, "wb") as f:
            f.write(heat_bytes)
        report["artifacts"]["heatmap"] = {  # type: ignore[index]
            "path": _display_path(final_heatmap_path, artifact_base),
            "sha256": hashlib.sha256(heat_bytes).hexdigest(),
            "width": cw,
            "height": ch,
        }
    if final_report_path:
        report["artifacts"]["report"] = {  # type: ignore[index]
            "path": _display_path(final_report_path, artifact_base),
        }
        with open(final_report_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")
    return report


def run_batch(
    manifest_path: str,
    out_dir: str,
    profile: Optional[str] = None,
    config_path: Optional[str] = None,
    sets: Optional[Sequence[str]] = None,
) -> Tuple[Dict[str, object], int]:
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("pairs"), list):
        raise ConfigError("pair manifest must be a JSON object with a 'pairs' list")
    pairs = manifest["pairs"]
    base_dir = os.path.dirname(os.path.abspath(manifest_path))
    os.makedirs(out_dir, exist_ok=True)
    results: List[Dict[str, object]] = []
    all_ok = True
    mismatches = 0
    passed = 0
    failed = 0
    for idx, pair in enumerate(pairs):
        if not isinstance(pair, dict):
            raise ConfigError("pair %d must be an object" % idx)
        pid = str(pair.get("id") or ("pair_%02d" % idx))
        if not pair.get("reference") or not pair.get("candidate"):
            raise ConfigError("pair %r missing reference/candidate" % pid)
        ref_path = str(pair["reference"])
        cand_path = str(pair["candidate"])
        if not os.path.isabs(ref_path):
            ref_path = os.path.join(base_dir, ref_path)
        if not os.path.isabs(cand_path):
            cand_path = os.path.join(base_dir, cand_path)
        pair_profile = pair.get("profile") or profile or "default"
        pair_cfg = load_config(
            profile=pair_profile,
            config_path=config_path,
            sets=sets,
            normalize=pair.get("normalize"),
        )
        if pair.get("regions"):
            rpath = str(pair["regions"])
            if not os.path.isabs(rpath):
                rpath = os.path.join(base_dir, rpath)
            with open(rpath, "r", encoding="utf-8") as rf:
                rdata = json.load(rf)
            if isinstance(rdata, list):
                pair_cfg["regions"]["definitions"] = rdata  # type: ignore[index]
            elif isinstance(rdata, dict) and "regions" in rdata:
                pair_cfg["regions"]["definitions"] = rdata["regions"]  # type: ignore[index]
            else:
                raise ConfigError("regions file for pair %r is malformed" % pid)
            validate_config(pair_cfg)
        if pair.get("thresholds"):
            pair_cfg = _deep_merge(pair_cfg, pair["thresholds"])  # type: ignore[arg-type]
            validate_config(pair_cfg)
        pair_out = os.path.join(out_dir, pid)
        report = compare_files(
            ref_path,
            cand_path,
            pair_cfg,
            out_dir=pair_out,
            extra={
                "pair_id": pid,
                "notes": pair.get("notes", ""),
            },
            input_base=base_dir,
            artifact_base=out_dir,
        )
        expect = str(pair.get("expect", "PASS")).upper()
        if expect not in ("PASS", "FAIL"):
            raise ConfigError("pair %r expect must be PASS or FAIL" % pid)
        got = str(report["verdict"])
        expectation_met = got == expect
        if got == "PASS":
            passed += 1
        else:
            failed += 1
        if not expectation_met:
            mismatches += 1
            all_ok = False
        # Report paths relative to out_dir for deterministic batch reports.
        rel_report = os.path.relpath(os.path.join(pair_out, "report.json"), out_dir).replace("\\", "/")
        rel_heat = os.path.relpath(os.path.join(pair_out, "heatmap.png"), out_dir).replace("\\", "/")
        results.append({
            "id": pid,
            "verdict": got,
            "expected": expect,
            "expectation_met": expectation_met,
            "failure_reasons": report["failure_reasons"],
            "metrics": {
                k: report["metrics"][k]  # type: ignore[index]
                for k in (
                    "ssim_luma",
                    "mae_rgb",
                    "psnr_db",
                    "changed_pixel_fraction",
                    "failing_tiles",
                    "hard_fail_tiles",
                    "failing_tile_fraction",
                    "tile_reason_counts",
                )
            },
            "regions_failed": [r["name"] for r in report["regions"] if r["verdict"] == "FAIL"],  # type: ignore[index]
            "report": rel_report,
            "heatmap": rel_heat,
            "notes": pair.get("notes", ""),
        })
    summary: Dict[str, object] = {
        "schema": BATCH_SCHEMA,
        "tool": {"name": TOOL_NAME, "version": TOOL_VERSION},
        "verdict": "PASS" if all_ok else "FAIL",
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "expectation_mismatches": mismatches,
        "pairs": results,
    }
    summary_path = os.path.join(out_dir, "summary.json")
    with open(summary_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, sort_keys=True)
        f.write("\n")
    return summary, (0 if all_ok else 1)


def _summary_text(report: Dict[str, object]) -> str:
    m = report["metrics"]  # type: ignore[index]
    lines = [
        "%s: %s%s" % (
            report.get("pair_id", "pair"),
            report["verdict"],
            (" [" + ", ".join(report["failure_reasons"]) + "]") if report["failure_reasons"] else "",  # type: ignore[index]
        ),
        "  ssim_luma=%s mae_rgb=%s psnr_db=%s changed_pixel_fraction=%s" % (
            m["ssim_luma"], m["mae_rgb"], m["psnr_db"], m["changed_pixel_fraction"],  # type: ignore[index]
        ),
        "  tiles: %d failing (%d hard) of %d; reasons=%s" % (
            m["failing_tiles"], m["hard_fail_tiles"], m["tile_grid"]["total_tiles"], m["tile_reason_counts"],  # type: ignore[index]
        ),
    ]
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="imgdiff.py",
        description="DGPS4 parity screenshot comparator (perceptual + layout diff, stdlib only).",
    )
    sub = parser.add_subparsers(dest="command")

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--profile", default="default", help="tolerance profile: default or strict")
        p.add_argument("--config", default=None, help="JSON file with tolerance overrides")
        p.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="override one tolerance key")
        p.add_argument("--regions", default=None, help="JSON file with region definitions")

    p_cmp = sub.add_parser("compare", help="compare two screenshots")
    p_cmp.add_argument("reference")
    p_cmp.add_argument("candidate")
    p_cmp.add_argument("--out", default=None, help="output directory for report.json + heatmap.png")
    p_cmp.add_argument("--report", default=None, help="explicit report JSON path")
    p_cmp.add_argument("--heatmap", default=None, help="explicit heatmap PNG path")
    p_cmp.add_argument("--no-heatmap", action="store_true", help="skip heatmap generation")
    p_cmp.add_argument("--normalize", default=None, help="canvas WxH (1280x720 default), 1920x1080 or reference")
    p_cmp.add_argument("--json", action="store_true", help="print full JSON report to stdout")
    add_common(p_cmp)

    p_batch = sub.add_parser("batch", help="compare a manifest of screenshot pairs")
    p_batch.add_argument("manifest")
    p_batch.add_argument("--out", required=True, help="output directory for per-pair reports + summary.json")
    p_batch.add_argument("--summary", default=None, help="explicit summary JSON path (default OUT/summary.json)")
    p_batch.add_argument("--json", action="store_true", help="print summary JSON to stdout")
    add_common(p_batch)

    p_info = sub.add_parser("info", help="print image dimensions/hash")
    p_info.add_argument("image")

    p_dump = sub.add_parser("dump-config", help="print effective tolerance config")
    p_dump.add_argument("--normalize", default=None, help="canvas WxH or reference")
    add_common(p_dump)

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2

    try:
        if args.command == "info":
            with open(args.image, "rb") as f:
                data = f.read()
            w, h, rgb, meta = dgimage.decode_image_bytes(data)
            out = {
                "path": args.image.replace("\\", "/"),
                "sha256": hashlib.sha256(data).hexdigest(),
                "width": w,
                "height": h,
                "rgb_sha256": hashlib.sha256(rgb).hexdigest(),
                "meta": meta,
            }
            print(json.dumps(out, indent=2, sort_keys=True))
            return 0
        if args.command == "dump-config":
            cfg = load_config(args.profile, args.config, args.set, args.normalize, args.regions)
            print(json.dumps(cfg, indent=2, sort_keys=True))
            return 0
        if args.command == "compare":
            cfg = load_config(args.profile, args.config, args.set, args.normalize, args.regions)
            report = compare_files(
                args.reference,
                args.candidate,
                cfg,
                out_dir=args.out,
                report_path=args.report,
                heatmap_path=args.heatmap,
                write_heatmap=not args.no_heatmap,
            )
            if args.json:
                print(json.dumps(report, indent=2, sort_keys=True))
            else:
                print(_summary_text(report))
            return 0 if report["verdict"] == "PASS" else 1
        if args.command == "batch":
            summary, rc = run_batch(
                args.manifest, args.out, args.profile, args.config, args.set
            )
            summary_path = args.summary or os.path.join(args.out, "summary.json")
            parent = os.path.dirname(os.path.abspath(summary_path))
            os.makedirs(parent, exist_ok=True)
            with open(summary_path, "w", encoding="utf-8", newline="\n") as f:
                json.dump(summary, f, indent=2, sort_keys=True)
                f.write("\n")
            if args.json:
                print(json.dumps(summary, indent=2, sort_keys=True))
            else:
                for row in summary["pairs"]:  # type: ignore[index]
                    print("%-28s %-4s expected=%-4s %s" % (
                        row["id"], row["verdict"], row["expected"],
                        "OK" if row["expectation_met"] else "MISMATCH",
                    ))
                print("batch: %s (%d pairs, %d passed, %d failed, %d expectation mismatches)" % (
                    summary["verdict"], summary["total"], summary["passed"],
                    summary["failed"], summary["expectation_mismatches"],
                ))
            return rc
    except (ConfigError, dgimage.ImageError, OSError, ValueError, json.JSONDecodeError) as exc:
        print("imgdiff: error: %s" % exc, file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
