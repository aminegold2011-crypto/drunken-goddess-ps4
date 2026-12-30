#!/usr/bin/env python3
"""UI-only p02 parity residual analysis for task p18 (agent-29 helper slice).

The host real-asset UI renderer (``dg_ui_real_demo``) draws only the UMG widget
tree of a screen over a solid clear colour; the original p02 screenshots show
that UI composited over the live game (3D scene, movie/cut-in, animated
backdrops).  A raw full-frame comparison therefore fails mostly because the
background is absent, not because the UI is wrong.  This tool separates the
two and quantifies the residual that belongs to the UI layer itself.

Method
------
1. Render each candidate frame three times with the software/d04 quad path at
   960x540: the default clear (``0x101018FF``, identical to the p22 golden
   capture), pure black clear (``0x000000FF``) and pure white clear
   (``0xFFFFFFFF``).  Source-over compositing is affine in the clear colour, so
   for every pixel ``white - black = (1 - alpha) * 255`` where ``alpha`` is the
   effective UI coverage and ``black`` is the premultiplied UI colour
   (UI over black).  This yields an exact per-pixel matte of the real UI layer
   drawn by the renderer without touching renderer internals.
2. Classify pixels: ``none`` (no UI coverage), ``opaque`` (fully covered UI,
   background-independent) and ``translucent`` (partially transparent UI, whose
   composite over the original background cannot be reproduced by a UI-only
   frame and is excluded from the UI verdict but still measured for context).
3. Full-frame parity: run the p52 comparator (``tools/parity/imgdiff.py``,
   default tolerance profile) on ``reference`` vs the default-clear candidate,
   reproducing the p22 full-frame verdict.
4. UI-only parity: compare reference RGB against the premultiplied UI layer on
   the ``opaque`` mask only (MAE, RMSE, PSNR, changed-pixel fraction at channel
   delta > 16, exact-match fraction at delta <= 2, luma correlation, a
   content-changed metric over bright UI pixels, 3x3 region breakdown,
   bounding box).  ``none`` / ``translucent`` pixels are reported as excluded
   background/context with the reference mean colour in ``none``.
5. Residual causes: the demo JSON per frame (widget/asset, draw calls, glyph
   quads, video/material/sprite brush counts, unresolved/placeholder counters)
   plus a curated reference-mapping note per pair so mismatched p02 pairings
   are not misread as renderer regressions.

Images and per-frame JSON captures stay in a workspace directory outside the
repository; only the compact deterministic evidence JSON is committed.

Examples (run from the repository root on Windows)::

    python tools/ui/p18_agent29_parity.py run ^
        --demo build/host/bin/dg_ui_real_demo.exe ^
        --bundle C:/dgps4-cache/bundle ^
        --pages-dir C:/dgps4-cache/analysis/fonts/atlas ^
        --p02-shots C:/dgps4-cache/p02/analysis/rev/captures/shots ^
        --out-dir C:/Users/RDP/AppData/Local/Temp/opencode/p18a29/frames ^
        --evidence analysis/ui/runtime/p18_agent29_parity.json

    python tools/ui/p18_agent29_parity.py check ^
        --p02-shots C:/dgps4-cache/p02/analysis/rev/captures/shots ^
        --out-dir C:/Users/RDP/AppData/Local/Temp/opencode/p18a29/frames ^
        --evidence analysis/ui/runtime/p18_agent29_parity.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(SCRIPT_DIR.parent / "parity"))
import dgimage  # noqa: E402

SCHEMA = "dgps4.p18_agent29_parity/1"
FRAME_W = 960
FRAME_H = 540
CLEAR_DEFAULT = "0x101018FF"
CLEAR_BLACK = "0x000000FF"
CLEAR_WHITE = "0xFFFFFFFF"
CHANGED_CHANNEL_THRESHOLD = 16
EXACT_CHANNEL_THRESHOLD = 2
CONTENT_LUMA_THRESHOLD = 24.0
REGION_GRID = 3
# UI-only near-match thresholds, calibrated on the p18 baseline pairs (see
# docs/ui/p18_agent29_parity.md section 4).  They intentionally apply to the
# opaque UI mask only; the official p52 full-frame tolerance profile is
# unchanged and still fails all pairs while the 3D/movie background is absent.
UI_NEAR_MATCH_MAX_OPAQUE_MAE = 8.0
UI_NEAR_MATCH_MAX_OPAQUE_CHANGED_FRACTION = 0.06
UI_NEAR_MATCH_MAX_OPAQUE_CONTENT_CHANGED_FRACTION = 0.10

# Pair table.  ``tier`` = owner_baseline (same 10 pairs as
# tools/ui/p22_capture_evidence.py so the numbers are directly comparable) or
# supplementary (added alignment checks for the p18 slice).
# ``mapping``:
#   aligned         - the p02 reference is the same screen/state family
#   aligned_partial - the candidate widget/root is one component visible in the
#                     reference, which also contains other layers/composites
#   mismatch        - the p02 reference is a different UI screen/state; residual
#                     cannot be attributed to the candidate renderer alone
PAIRS: List[Dict[str, str]] = [
    {
        "id": "title",
        "tier": "owner_baseline",
        "screen": "title",
        "candidate": "title_quad_960",
        "reference": "139_title_after_save_b.png",
        "mapping": "aligned",
        "mapping_note": (
            "Title screen; reference has autosave state (Continue magenta/enabled, "
            "Delete Save Data enabled and 'Ver.1.0.2' label) over a candle-lit "
            "background (absent in the standalone render); candidate renders the "
            "title widget tree in its default state (Continue disabled, 'DEMO' text)."
        ),
    },
    {
        "id": "settings",
        "tier": "owner_baseline",
        "screen": "settings",
        "candidate": "settings_quad_960",
        "reference": "010_settings_from_title.png",
        "mapping": "aligned",
        "mapping_note": (
            "Settings General tab. Reference shows the opened Settings modal with "
            "title banner, three tabs, option values and controls over a dimmed "
            "backdrop; candidate renders the standalone WB_Setting tree."
        ),
    },
    {
        "id": "settings_language",
        "tier": "owner_baseline",
        "screen": "WB_LanguageSelect",
        "candidate": "WB_LanguageSelect_960",
        "reference": "012_settings_language.png",
        "mapping": "mismatch",
        "mapping_note": (
            "p22 pairing mismatch: 012_settings_language.png is the Settings -> "
            "Language Settings tab (WB_Setting state), not the first-run language "
            "select modal (WB_LanguageSelect). Correct WB_LanguageSelect reference "
            "is the supplementary language_select pair (002_probe_02.png)."
        ),
    },
    {
        "id": "pause_menu",
        "tier": "owner_baseline",
        "screen": "WB_GameMenu",
        "candidate": "WB_GameMenu_960",
        "reference": "127_ingame_pause4.png",
        "mapping": "aligned",
        "mapping_note": (
            "In-game pause menu. Reference has live round state (stats 84, "
            "LEVEL 1 Round 2, blurred bar background); candidate renders the "
            "standalone WB_GameMenu tree with layout defaults."
        ),
    },
    {
        "id": "result_gauge",
        "tier": "owner_baseline",
        "screen": "WB_GameOver",
        "candidate": "WB_GameOver_960",
        "reference": "121_after_level_ok2.png",
        "mapping": "mismatch",
        "mapping_note": (
            "p22 pairing mismatch: 121_after_level_ok2.png is the level-up result "
            "screen; WB_GameOver is the separate game-over/level gauge screen and "
            "is not the content of 121."
        ),
    },
    {
        "id": "result_level",
        "tier": "owner_baseline",
        "screen": "WB_SoulResult",
        "candidate": "WB_SoulResult_960",
        "reference": "121_after_level_ok2.png",
        "mapping": "aligned",
        "mapping_note": (
            "Level-up result stat panel. Reference is the full result composite "
            "(LEVEL numeral, progress cup/bar, help icon and stat rows); "
            "candidate renders the WB_SoulResult stat list and OK button."
        ),
    },
    {
        "id": "bar_idle",
        "tier": "owner_baseline",
        "screen": "WB_MainGame",
        "candidate": "WB_MainGame_960",
        "reference": "057_bar_idle_1.png",
        "mapping": "aligned_partial",
        "mapping_note": (
            "Bar round HUD. Reference is the full in-round screen (3D bar scene, "
            "mascot, hand cards, scoreboard, dialogue, Change/Lock In/Challenge "
            "Bonus panels); WB_MainGame is the main HUD root and standing alone "
            "only covers part of the HUD."
        ),
    },
    {
        "id": "search_bar",
        "tier": "owner_baseline",
        "screen": "WB_MainGame_Board",
        "candidate": "WB_MainGame_Board_960",
        "reference": "162_search_bar_choose5.png",
        "mapping": "aligned_partial",
        "mapping_note": (
            "Search-mode bar result. Reference includes 3D scene, huge 2D character "
            "art, dialogue toast and result icon; WB_MainGame_Board is the "
            "scoreboard widget visible at the right of the reference."
        ),
    },
    {
        "id": "search_talk",
        "tier": "owner_baseline",
        "screen": "WB_SearchLevelRoundBanner",
        "candidate": "WB_SearchLevelRoundBanner_960",
        "reference": "152_search_talk_d1.png",
        "mapping": "mismatch",
        "mapping_note": (
            "p22 pairing mismatch: 152_search_talk_d1.png is a search-mode Fam "
            "dialogue scene with character CG and dialogue text; the round banner "
            "widget is not its subject (it appears in-round e.g. 057/086)."
        ),
    },
    {
        "id": "drink_choose",
        "tier": "owner_baseline",
        "screen": "bar_drink",
        "candidate": "bar_drink_quad_960",
        "reference": "086_drink_choose_mid.png",
        "mapping": "aligned_partial",
        "mapping_note": (
            "Drink choice screen; catalog screen bar_drink maps to "
            "WB_MainGame_Board (identical render to WB_MainGame_Board_960). "
            "Reference is dominated by the 3D scene, mascot, three glasses and "
            "Choose/View Status overlays; only the right-side scoreboard overlaps "
            "the candidate widget."
        ),
    },
    {
        "id": "language_select",
        "tier": "supplementary",
        "screen": "WB_LanguageSelect",
        "candidate": "WB_LanguageSelect_960",
        "reference": "002_probe_02.png",
        "mapping": "aligned",
        "mapping_note": (
            "Correct first-run language select pairing: 002_probe_02.png shows the "
            "15 language buttons, Confirm button and mascot on black; the "
            "WB_LanguageSelect static layout contains the Confirm button while the "
            "15 language rows are runtime-generated list items."
        ),
    },
    {
        "id": "title_default",
        "tier": "supplementary",
        "screen": "title",
        "candidate": "title_quad_960",
        "reference": "006_video_05.png",
        "mapping": "aligned",
        "mapping_note": (
            "Title screen default state (no save: Continue/Delete Save Data "
            "disabled, 'Ver.1.0.2') over the candle background; closest p02 state "
            "to the standalone title render."
        ),
    },
    {
        "id": "settings_ingame",
        "tier": "supplementary",
        "screen": "settings",
        "candidate": "settings_quad_960",
        "reference": "129_ingame_settings2.png",
        "mapping": "aligned",
        "mapping_note": (
            "Second aligned capture of the same WB_Setting General tab opened "
            "in-game (focus on Invert Camera, bar scene behind the backdrop); "
            "independent cross-check that the settings residual is not caused by "
            "the title background or the 010 capture."
        ),
    },
]

FULL_FRAME_METRIC_KEYS = (
    "ssim_luma",
    "mae_rgb",
    "psnr_db",
    "changed_pixel_fraction",
    "max_abs_diff",
    "failing_tiles",
    "hard_fail_tiles",
    "failing_tile_fraction",
    "edge_ratio",
    "tile_reason_counts",
)
CAPTURE_STATS_KEYS = (
    "visited",
    "texture_quads",
    "solid_quads",
    "glyph_quads",
    "shadow_glyph_quads",
    "text_blocks",
    "focus_outlines",
    "placeholders",
    "unresolved",
    "video_brushes",
    "material_brushes",
    "sprite_brushes",
    "upload_failures",
    "glyph_page_failures",
    "glyph_quads_skipped",
    "text_missing_glyphs",
    "text_replacement_glyphs",
    "text_missing_boxes",
    "transformed_nodes",
    "transformed_quads",
    "rotated_quads",
    "fit_text_shrinks",
    "default_texts_skipped",
    "texture_paths",
    "font_stacks",
)


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested without game assets)
# ---------------------------------------------------------------------------

def _round(value: Optional[float], nd: int = 6) -> Optional[float]:
    if value is None:
        return None
    v = round(float(value), nd)
    if v == 0.0:
        return 0.0
    return v


def _ratio(num: int, den: int, nd: int = 6) -> float:
    if den <= 0:
        return 0.0
    return round(float(num) / float(den), nd)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def matte_from_clears(
    black_rgb: bytes, white_rgb: bytes, width: int, height: int
) -> Tuple[bytearray, int]:
    """Classify each pixel from its black/white clear renders.

    Returns (classes, spread_gt2) where classes is a bytearray with
    0 = none (alpha < 1/255), 1 = opaque (alpha > 253/255), 2 = translucent,
    and spread_gt2 counts pixels whose per-channel (white - black) deltas differ
    by more than 2 levels (should be 0 for the linear source-over framebuffer).
    """
    n = width * height
    classes = bytearray(n)
    spread_gt2 = 0
    b = black_rgb
    w = white_rgb
    for i in range(n):
        i3 = 3 * i
        dr = w[i3] - b[i3]
        dg = w[i3 + 1] - b[i3 + 1]
        db = w[i3 + 2] - b[i3 + 2]
        if max(dr, dg, db) - min(dr, dg, db) > 2:
            spread_gt2 += 1
        total = dr + dg + db
        if total >= 3 * 254:
            classes[i] = 0
        elif total <= 3 * 2:
            classes[i] = 1
        else:
            classes[i] = 2
    return classes, spread_gt2


class _ClassAcc:
    __slots__ = (
        "pixels",
        "sum_abs",
        "sum_sq",
        "changed",
        "exact",
        "max_diff",
        "sum_x",
        "sum_y",
        "sum_x2",
        "sum_y2",
        "sum_xy",
        "content",
        "content_changed",
        "content_both",
        "content_only_ref",
        "content_only_cand",
    )

    def __init__(self) -> None:
        self.pixels = 0
        self.sum_abs = 0
        self.sum_sq = 0
        self.changed = 0
        self.exact = 0
        self.max_diff = 0
        self.sum_x = 0.0
        self.sum_y = 0.0
        self.sum_x2 = 0.0
        self.sum_y2 = 0.0
        self.sum_xy = 0.0
        self.content = 0
        self.content_changed = 0
        self.content_both = 0
        self.content_only_ref = 0
        self.content_only_cand = 0

    def add(self, ref_r: int, ref_g: int, ref_b: int,
            cand_r: int, cand_g: int, cand_b: int) -> None:
        d0 = ref_r - cand_r
        d1 = ref_g - cand_g
        d2 = ref_b - cand_b
        a0 = -d0 if d0 < 0 else d0
        a1 = -d1 if d1 < 0 else d1
        a2 = -d2 if d2 < 0 else d2
        self.pixels += 1
        self.sum_abs += a0 + a1 + a2
        self.sum_sq += d0 * d0 + d1 * d1 + d2 * d2
        m = a0 if a0 >= a1 else a1
        if a2 > m:
            m = a2
        is_changed = m > CHANGED_CHANNEL_THRESHOLD
        if is_changed:
            self.changed += 1
        if m <= EXACT_CHANNEL_THRESHOLD:
            self.exact += 1
        if m > self.max_diff:
            self.max_diff = m
        x = 0.299 * ref_r + 0.587 * ref_g + 0.114 * ref_b
        y = 0.299 * cand_r + 0.587 * cand_g + 0.114 * cand_b
        self.sum_x += x
        self.sum_y += y
        self.sum_x2 += x * x
        self.sum_y2 += y * y
        self.sum_xy += x * y
        ref_content = x > CONTENT_LUMA_THRESHOLD
        cand_content = y > CONTENT_LUMA_THRESHOLD
        if ref_content or cand_content:
            self.content += 1
            if is_changed:
                self.content_changed += 1
            if ref_content and cand_content:
                self.content_both += 1
            elif ref_content:
                self.content_only_ref += 1
            else:
                self.content_only_cand += 1

    def summary(self) -> Dict[str, Any]:
        n = self.pixels
        if n <= 0:
            return {
                "pixels": 0,
                "mae_rgb": None,
                "rmse_rgb": None,
                "psnr_db": None,
                "changed_pixels": 0,
                "changed_pixel_fraction": 0.0,
                "exact_match_pixels": 0,
                "exact_match_fraction": 0.0,
                "max_abs_diff": 0,
                "luma_correlation": None,
                "content_pixels": 0,
                "content_pixel_fraction_of_mask": 0.0,
                "content_changed_pixels": 0,
                "content_changed_fraction": 0.0,
                "content_both_pixels": 0,
                "content_only_reference_pixels": 0,
                "content_only_candidate_pixels": 0,
            }
        mae = self.sum_abs / (3.0 * n)
        mse = self.sum_sq / (3.0 * n)
        rmse = math.sqrt(mse)
        psnr = None if rmse <= 0.0 else 20.0 * math.log10(255.0 / rmse)
        # Pearson correlation of luma over the mask (reported, not part of the
        # UI verdict: a 3..16 level AA/shift delta can decorrelate sharp frame
        # ornament pixels without being a content mismatch).
        var_x = self.sum_x2 - self.sum_x * self.sum_x / n
        var_y = self.sum_y2 - self.sum_y * self.sum_y / n
        cov = self.sum_xy - self.sum_x * self.sum_y / n
        corr = None
        if var_x > 1e-9 and var_y > 1e-9:
            corr = _round(cov / math.sqrt(var_x * var_y), 6)
        return {
            "pixels": n,
            "mae_rgb": _round(mae, 6),
            "rmse_rgb": _round(rmse, 6),
            "psnr_db": _round(psnr, 6),
            "changed_pixels": self.changed,
            "changed_pixel_fraction": _ratio(self.changed, n),
            "exact_match_pixels": self.exact,
            "exact_match_fraction": _ratio(self.exact, n),
            "max_abs_diff": self.max_diff,
            "luma_correlation": corr,
            "content_pixels": self.content,
            "content_pixel_fraction_of_mask": _ratio(self.content, n),
            "content_changed_pixels": self.content_changed,
            "content_changed_fraction": _ratio(self.content_changed, self.content),
            "content_both_pixels": self.content_both,
            "content_only_reference_pixels": self.content_only_ref,
            "content_only_candidate_pixels": self.content_only_cand,
        }


def analyze_frames(
    classes: bytearray,
    black_rgb: bytes,
    ref_rgb: bytes,
    default_rgb: bytes,
    width: int,
    height: int,
) -> Dict[str, Any]:
    """Compute matte, UI-layer metrics, region grid and changed decomposition."""
    n = width * height
    acc = {0: _ClassAcc(), 1: _ClassAcc(), 2: _ClassAcc()}
    none_ref_sum = [0, 0, 0]
    changed_default = [0, 0, 0]
    total_changed_default = 0
    grid = REGION_GRID
    cell_pixels = [0] * (grid * grid)
    cell_sum_abs = [0] * (grid * grid)
    cell_changed = [0] * (grid * grid)
    min_x, min_y, max_x, max_y = width, height, -1, -1
    counts = [0, 0, 0]

    for y in range(height):
        row_base = y * width
        gy = (y * grid) // height
        if gy >= grid:
            gy = grid - 1
        for x in range(width):
            i = row_base + x
            i3 = 3 * i
            k = classes[i]
            counts[k] += 1
            rr = ref_rgb[i3]
            rg = ref_rgb[i3 + 1]
            rb = ref_rgb[i3 + 2]
            br = black_rgb[i3]
            bg = black_rgb[i3 + 1]
            bb = black_rgb[i3 + 2]
            if k == 0:
                none_ref_sum[0] += rr
                none_ref_sum[1] += rg
                none_ref_sum[2] += rb
            else:
                a = acc[k]
                a.add(rr, rg, rb, br, bg, bb)
            if k == 1:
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
                d0 = rr - br
                d1 = rg - bg
                d2 = rb - bb
                a0 = -d0 if d0 < 0 else d0
                a1 = -d1 if d1 < 0 else d1
                a2 = -d2 if d2 < 0 else d2
                cell_pixels[ci] += 1
                cell_sum_abs[ci] += a0 + a1 + a2
                if max(a0, a1, a2) > CHANGED_CHANNEL_THRESHOLD:
                    cell_changed[ci] += 1
            # Changed-pixel decomposition uses the default-clear capture.
            d0 = rr - default_rgb[i3]
            d1 = rg - default_rgb[i3 + 1]
            d2 = rb - default_rgb[i3 + 2]
            if max(abs(d0), abs(d1), abs(d2)) > CHANGED_CHANNEL_THRESHOLD:
                changed_default[k] += 1
                total_changed_default += 1

    matte = {
        "none_pixels": counts[0],
        "none_fraction": _ratio(counts[0], n),
        "opaque_pixels": counts[1],
        "opaque_fraction": _ratio(counts[1], n),
        "translucent_pixels": counts[2],
        "translucent_fraction": _ratio(counts[2], n),
    }
    none = acc[0]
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
                "mae_rgb": None if p == 0 else _round(cell_sum_abs[ci] / (3.0 * p), 6),
                "changed_pixel_fraction": None if p == 0 else _ratio(cell_changed[ci], p),
            })
    bbox = None
    if max_x >= 0:
        bbox = [min_x, min_y, max_x + 1, max_y + 1]
    return {
        "matte": matte,
        "ui_layer": {
            "opaque": acc[1].summary(),
            "translucent": dict(
                acc[2].summary(), excluded_from_verdict=True,
                reason=(
                    "Partial UI coverage: the composite over the original background "
                    "(3D scene/movie/backdrop) cannot be reproduced by a UI-only frame."
                ),
            ),
            "none_excluded": {
                "pixels": counts[0],
                "reference_mean_rgb": none_mean,
                "reason": (
                    "No UI coverage: original background (3D scene/movie/backdrop) "
                    "excluded from UI-only comparison."
                ),
            },
        },
        "opaque_bbox_xyxy": bbox,
        "changed_decomposition": {
            "total_changed_pixels": total_changed_default,
            "changed_pixel_fraction_of_frame": _ratio(total_changed_default, n),
            "changed_pixels_by_mask": {
                "none": changed_default[0],
                "opaque": changed_default[1],
                "translucent": changed_default[2],
            },
            "frame_fraction_changed_by_mask": {
                "none": _ratio(changed_default[0], n),
                "opaque": _ratio(changed_default[1], n),
                "translucent": _ratio(changed_default[2], n),
            },
        },
        "regions_opaque": regions,
    }


def ui_verdict(opaque_summary: Dict[str, Any]) -> Dict[str, Any]:
    """Calibrated UI-only verdict from the opaque-mask metrics."""
    reasons: List[str] = []
    pixels = int(opaque_summary.get("pixels") or 0)
    if pixels <= 0:
        reasons.append("no_opaque_ui_pixels")
    else:
        mae = opaque_summary.get("mae_rgb")
        changed = opaque_summary.get("changed_pixel_fraction")
        content_changed = opaque_summary.get("content_changed_fraction")
        if mae is None or float(mae) > UI_NEAR_MATCH_MAX_OPAQUE_MAE:
            reasons.append("opaque_mae_above_threshold")
        if changed is None or float(changed) > UI_NEAR_MATCH_MAX_OPAQUE_CHANGED_FRACTION:
            reasons.append("opaque_changed_fraction_above_threshold")
        if (content_changed is None
                or float(content_changed) > UI_NEAR_MATCH_MAX_OPAQUE_CONTENT_CHANGED_FRACTION):
            reasons.append("opaque_content_changed_fraction_above_threshold")
    return {
        "verdict": "UI_NEAR_MATCH" if not reasons else "UI_RESIDUAL",
        "reasons": reasons,
        "metrics": {
            "opaque_mae_rgb": opaque_summary.get("mae_rgb"),
            "opaque_changed_pixel_fraction": opaque_summary.get("changed_pixel_fraction"),
            "opaque_content_changed_fraction": opaque_summary.get("content_changed_fraction"),
        },
    }


def summarize_full_frame(report: Dict[str, Any]) -> Dict[str, Any]:
    metrics = report.get("metrics", {})
    selected = {key: metrics[key] for key in FULL_FRAME_METRIC_KEYS if key in metrics}
    return {
        "verdict": report.get("verdict"),
        "profile": report.get("profile"),
        "failure_reasons": report.get("failure_reasons", []),
        "metrics": selected,
    }


def summarize_capture_json(data: Dict[str, Any], png_sha256: str, json_sha256: str,
                           png_bytes: int) -> Dict[str, Any]:
    stats_in = data.get("stats", {})
    stats = {key: stats_in[key] for key in CAPTURE_STATS_KEYS if key in stats_in}
    lib = data.get("library", {})
    fonts = data.get("fonts", {})
    return {
        "screen": data.get("screen"),
        "asset": data.get("asset"),
        "backend": data.get("backend"),
        "viewport": data.get("viewport"),
        "nodes": data.get("nodes"),
        "drawn": data.get("drawn"),
        "focus": data.get("focus"),
        "focus_path": data.get("focus_path"),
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


def load_golden_manifest(repo_root: Path) -> Dict[str, Dict[str, Any]]:
    path = repo_root / "analysis" / "rev" / "captures" / "golden_manifest.json"
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    out: Dict[str, Dict[str, Any]] = {}
    for shot in data.get("curated_screenshots", []):
        name = str(shot.get("file", "")).split("/")[-1]
        if name:
            out[name] = {
                "segment": shot.get("segment"),
                "description": shot.get("description"),
                "sha256": shot.get("sha256"),
                "width": shot.get("width"),
                "height": shot.get("height"),
                "order": shot.get("order"),
            }
    return out


# ---------------------------------------------------------------------------
# Capture + full-frame comparison (needs demo binary + p02 shots + frames dir)
# ---------------------------------------------------------------------------

def capture_frames(args: argparse.Namespace) -> None:
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    seen = set()
    for pair in PAIRS:
        candidate = pair["candidate"]
        if candidate in seen:
            continue
        seen.add(candidate)
        for suffix, clear in (("", CLEAR_DEFAULT), ("_black", CLEAR_BLACK),
                              ("_white", CLEAR_WHITE)):
            png = out_dir / (candidate + suffix + ".png")
            js = out_dir / (candidate + suffix + ".json")
            cmd = [
                str(args.demo), "--screen", pair["screen"],
                "--repo", str(args.repo),
                "--pack-dir", str(args.bundle),
                "--pages-dir", str(args.pages_dir),
                "--width", str(FRAME_W), "--height", str(FRAME_H),
                "--backend", "quad", "--clear", clear,
                "--out", str(png), "--json", str(js),
            ]
            print("[capture]", candidate + suffix, pair["screen"], clear, flush=True)
            result = subprocess.run(cmd, cwd=str(args.repo), capture_output=True,
                                    text=True, encoding="utf-8", errors="replace")
            if result.returncode != 0:
                raise SystemExit(
                    "demo capture failed (%d): %s\n%s\n%s" % (
                        result.returncode, " ".join(cmd),
                        result.stdout[-1500:], result.stderr[-1500:]))


def run_full_frame(args: argparse.Namespace, pair: Dict[str, str],
                   ref_path: Path, cand_path: Path) -> Dict[str, Any]:
    diff_dir = args.out_dir / ("full_diff_" + pair["id"])
    diff_dir.mkdir(parents=True, exist_ok=True)
    report_path = diff_dir / "report.json"
    cmd = [
        sys.executable, str(args.imgdiff), "compare",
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
    return summarize_full_frame(report)


def analyze(args: argparse.Namespace) -> Dict[str, Any]:
    out_dir = args.out_dir
    shots = args.p02_shots
    manifest = load_golden_manifest(args.repo)
    p22_path = args.repo / "analysis" / "ui" / "runtime" / "p22_capture_evidence.json"
    p22 = json.loads(p22_path.read_text(encoding="utf-8")) if p22_path.is_file() else None
    p22_captures = {c["name"]: c for c in (p22 or {}).get("captures", [])}
    p22_parity = {p["name"]: p for p in (p22 or {}).get("p02_parity", [])}

    entries: List[Dict[str, Any]] = []
    capture_cache: Dict[str, Dict[str, Any]] = {}
    for pair in PAIRS:
        candidate = pair["candidate"]
        ref_path = shots / pair["reference"]
        if not ref_path.is_file():
            raise SystemExit("missing p02 reference: %s" % ref_path)
        default_png = out_dir / (candidate + ".png")
        black_png = out_dir / (candidate + "_black.png")
        white_png = out_dir / (candidate + "_white.png")
        default_json = out_dir / (candidate + ".json")
        for p in (default_png, black_png, white_png, default_json):
            if not p.is_file():
                raise SystemExit("missing capture %s (run the 'run' subcommand first)" % p)
        if candidate not in capture_cache:
            data = json.loads(default_json.read_text(encoding="utf-8"))
            capture_cache[candidate] = {
                "data": data,
                "summary": summarize_capture_json(
                    data, sha256_file(default_png), sha256_file(default_json),
                    default_png.stat().st_size),
                "default_path": default_png,
            }
        cap = capture_cache[candidate]
        w, h, ref_rgb, _ = dgimage.decode_image(str(ref_path))
        bw, bh, black_rgb, _ = dgimage.decode_image(str(black_png))
        ww, wh, white_rgb, _ = dgimage.decode_image(str(white_png))
        dw, dh, default_rgb, _ = dgimage.decode_image(str(default_png))
        if (w, h) != (FRAME_W, FRAME_H) or (bw, bh) != (w, h) or \
                (ww, wh) != (w, h) or (dw, dh) != (w, h):
            raise SystemExit(
                "frame size mismatch for %s: ref=%dx%d black=%dx%d white=%dx%d "
                "default=%dx%d expected=%dx%d" % (
                    pair["id"], w, h, bw, bh, ww, wh, dw, dh, FRAME_W, FRAME_H))
        classes, spread_gt2 = matte_from_clears(black_rgb, white_rgb, w, h)
        analyzed = analyze_frames(classes, black_rgb, ref_rgb, default_rgb, w, h)
        analyzed["matte"]["alpha_channel_spread_gt2_pixels"] = spread_gt2
        analyzed["matte"]["alpha_channel_spread_gt2_fraction"] = _ratio(spread_gt2, w * h)
        analyzed["ui_only"] = ui_verdict(analyzed["ui_layer"]["opaque"])
        if args.skip_full_frame:
            full = None
        else:
            full = run_full_frame(args, pair, ref_path, default_png)
        ref_meta = manifest.get(pair["reference"], {})
        ref_sha = sha256_file(ref_path)
        entry: Dict[str, Any] = {
            "id": pair["id"],
            "tier": pair["tier"],
            "mapping": pair["mapping"],
            "mapping_note": pair["mapping_note"],
            "screen": pair["screen"],
            "candidate": candidate,
            "reference": pair["reference"],
            "reference_info": {
                "segment": ref_meta.get("segment"),
                "description": ref_meta.get("description"),
                "sha256": ref_sha,
                "golden_manifest_sha256_match": (
                    None if "sha256" not in ref_meta
                    else bool(ref_meta.get("sha256") == ref_sha)
                ),
            },
            "capture": cap["summary"],
            "full_frame": full,
        }
        entry.update(analyzed)
        entries.append(entry)

    # Cross-check our regenerated frames + full-frame metrics against the
    # committed p22 evidence (independent deterministic reproduction).
    capture_matched = 0
    capture_total = 0
    capture_mismatches: List[str] = []
    for name, cap in capture_cache.items():
        if name not in p22_captures:
            continue
        capture_total += 1
        if p22_captures[name].get("png_sha256") == cap["summary"]["png_sha256"]:
            capture_matched += 1
        else:
            capture_mismatches.append(name)
    parity_total = 0
    parity_matched = 0
    parity_fields = ("verdict", "mae_rgb", "ssim_luma", "psnr_db",
                     "changed_pixel_fraction", "hard_fail_tiles", "failing_tiles")
    for entry in entries:
        if entry["id"] not in p22_parity or entry["full_frame"] is None:
            continue
        parity_total += 1
        old = p22_parity[entry["id"]]
        new = entry["full_frame"]
        ok = old.get("verdict") == new.get("verdict")
        for key in parity_fields[1:]:
            if key in ("verdict",):
                continue
            if old.get("metrics", {}).get(key) != new.get("metrics", {}).get(key):
                ok = False
        if ok:
            parity_matched += 1

    aligned = [e for e in entries if e["mapping"] != "mismatch"]
    ui_near = [e["id"] for e in entries if e["ui_only"]["verdict"] == "UI_NEAR_MATCH"]
    ui_res = [e["id"] for e in entries if e["ui_only"]["verdict"] == "UI_RESIDUAL"]
    aligned_near = [e["id"] for e in aligned if e["ui_only"]["verdict"] == "UI_NEAR_MATCH"]
    aligned_res = [e["id"] for e in aligned if e["ui_only"]["verdict"] == "UI_RESIDUAL"]
    mapping_counts = {"aligned": 0, "aligned_partial": 0, "mismatch": 0}
    for e in entries:
        mapping_counts[e["mapping"]] = mapping_counts.get(e["mapping"], 0) + 1
    full_pass = sum(1 for e in entries if e["full_frame"] and e["full_frame"]["verdict"] == "PASS")
    full_fail = sum(1 for e in entries if e["full_frame"] and e["full_frame"]["verdict"] != "PASS")
    evidence: Dict[str, Any] = {
        "schema": SCHEMA,
        "generator": "tools/ui/p18_agent29_parity.py",
        "method": {
            "framebuffer": [FRAME_W, FRAME_H],
            "backend": "quad",
            "clear_colors": {
                "default": CLEAR_DEFAULT,
                "black": CLEAR_BLACK,
                "white": CLEAR_WHITE,
            },
            "matte_extraction": (
                "Source-over compositing is affine in the clear colour: "
                "white - black = (1 - alpha) * 255 and black = premultiplied UI "
                "layer. none: channel-mean delta >= 254; opaque: <= 2; "
                "translucent: otherwise (1/255 < alpha < 253/255)."
            ),
            "full_frame_comparator": "tools/parity/imgdiff.py compare --out ... --no-heatmap (default profile)",
            "changed_pixel_channel_threshold": CHANGED_CHANNEL_THRESHOLD,
            "exact_match_channel_threshold": EXACT_CHANNEL_THRESHOLD,
            "content_luma_threshold": CONTENT_LUMA_THRESHOLD,
            "content_changed_definition": (
                "Content pixels = pixels inside the mask whose reference luma or "
                "candidate (UI over black) luma exceeds 24.0/255. "
                "content_changed_fraction = changed pixels (>16 channel delta) "
                "divided by content pixels. Content-only-reference/candidate pixel "
                "counts are reported alongside; they expose screens that share a "
                "decorative frame while showing different content."
            ),
            "region_grid": [REGION_GRID, REGION_GRID],
            "ui_verdict_thresholds": {
                "opaque_mae_rgb_max": UI_NEAR_MATCH_MAX_OPAQUE_MAE,
                "opaque_changed_pixel_fraction_max": UI_NEAR_MATCH_MAX_OPAQUE_CHANGED_FRACTION,
                "opaque_content_changed_fraction_max": UI_NEAR_MATCH_MAX_OPAQUE_CONTENT_CHANGED_FRACTION,
            },
            "ui_verdict_scope": (
                "Only pixels fully covered by the candidate UI layer (opaque matte). "
                "Translucent and none pixels are reported separately and excluded "
                "from the UI-only verdict because they depend on the absent original "
                "background/composite."
            ),
        },
        "summary": {
            "pairs_total": len(entries),
            "owner_baseline_pairs": sum(1 for e in entries if e["tier"] == "owner_baseline"),
            "supplementary_pairs": sum(1 for e in entries if e["tier"] == "supplementary"),
            "screen_mapping": mapping_counts,
            "full_frame_pass": full_pass,
            "full_frame_fail": full_fail,
            "ui_near_match_pairs": ui_near,
            "ui_residual_pairs": ui_res,
            "ui_near_match_aligned": aligned_near,
            "ui_residual_aligned": aligned_res,
            "p22_cross_check": {
                "capture_sha256_matched": capture_matched,
                "capture_sha256_total": capture_total,
                "capture_sha256_mismatches": capture_mismatches,
                "full_frame_metrics_matched": parity_matched,
                "full_frame_metrics_total": parity_total,
            },
        },
        "pairs": entries,
    }
    return evidence


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def print_table(evidence: Dict[str, Any]) -> None:
    print("id                  tier          mapping          full   opaque%  mae    chg%   cchg%  bbox                 verdict")
    for e in evidence["pairs"]:
        full = e["full_frame"]["verdict"] if e["full_frame"] else "n/a"
        op = e["ui_layer"]["opaque"]
        bbox = e["opaque_bbox_xyxy"]
        bbox_s = "-" if bbox is None else "%d,%d-%d,%d" % tuple(bbox)
        mae = "n/a" if op["mae_rgb"] is None else "%.2f" % op["mae_rgb"]
        print("%-19s %-13s %-16s %-6s %6.2f%% %-6s %5.1f%% %5.1f%% %-20s %s" % (
            e["id"], e["tier"], e["mapping"], full,
            100.0 * e["matte"]["opaque_fraction"], mae,
            100.0 * op["changed_pixel_fraction"],
            100.0 * op["content_changed_fraction"], bbox_s,
            e["ui_only"]["verdict"]))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--repo", type=Path, default=REPO_ROOT)
        p.add_argument("--out-dir", type=Path, required=True)
        p.add_argument("--p02-shots", type=Path, required=True,
                       help="directory with the curated p02 PNG screenshots")
        p.add_argument("--evidence", type=Path,
                       default=Path("analysis/ui/runtime/p18_agent29_parity.json"))
        p.add_argument("--imgdiff", type=Path, default=None,
                       help="path to imgdiff.py (default: <repo>/tools/parity/imgdiff.py)")
        p.add_argument("--skip-full-frame", action="store_true")

    run_p = sub.add_parser("run", help="capture frames (default/black/white) then analyze")
    common(run_p)
    run_p.add_argument("--demo", type=Path,
                       default=Path("build/host/bin/dg_ui_real_demo.exe"))
    run_p.add_argument("--bundle", type=Path, default=Path("C:/dgps4-cache/bundle"))
    run_p.add_argument("--pages-dir", type=Path,
                       default=Path("C:/dgps4-cache/analysis/fonts/atlas"))

    an_p = sub.add_parser("analyze", help="analyze existing captures in --out-dir")
    common(an_p)

    chk_p = sub.add_parser("check", help="re-analyze existing captures and compare to committed evidence")
    common(chk_p)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.repo = args.repo.resolve()
    args.out_dir = args.out_dir.resolve()
    args.p02_shots = args.p02_shots.resolve()
    if not args.evidence.is_absolute():
        args.evidence = args.repo / args.evidence
    args.evidence = args.evidence.resolve()
    if args.imgdiff is None:
        args.imgdiff = args.repo / "tools" / "parity" / "imgdiff.py"
    args.imgdiff = args.imgdiff.resolve()

    if args.command == "run":
        if not args.demo.is_absolute():
            args.demo = args.repo / args.demo
        args.demo = args.demo.resolve()
        args.bundle = args.bundle.resolve()
        args.pages_dir = args.pages_dir.resolve()
        if not args.demo.is_file():
            raise SystemExit("demo executable not found: %s" % args.demo)
        capture_frames(args)
        evidence = analyze(args)
        write_json(args.evidence, evidence)
        print_table(evidence)
        print("wrote", args.evidence, args.evidence.stat().st_size, "bytes")
        print("summary:", json.dumps(evidence["summary"], sort_keys=True))
        return 0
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
        expected = args.evidence.read_bytes()
        evidence = analyze(args)
        committed = json.loads(expected.decode("utf-8"))
        if committed != evidence:
            # Report the first differing top-level section for debuggability.
            diff_keys = [k for k in sorted(set(committed) | set(evidence))
                         if committed.get(k) != evidence.get(k)]
            print("check: MISMATCH in sections: %s" % ", ".join(diff_keys))
            return 1
        print("check: OK - %s matches fresh analysis (%d bytes, %d pairs)" % (
            args.evidence.name, len(expected), len(evidence["pairs"])))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
