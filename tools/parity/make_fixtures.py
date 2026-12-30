#!/usr/bin/env python3
"""Deterministic synthetic screenshot fixture generator for imgdiff tests.

All fixtures are procedurally drawn UI-like test patterns (no game assets, no
original captures).  They exercise the comparator with labeled PASS/FAIL
pairs: identical, small noise, soft/strong blur, brightness shifts, native
1080p vs 720p rendering, missing text (large + small label), wrong text,
layout shift, missing button, recoloured panel and a different screen.

Usage:
  python tools/parity/make_fixtures.py --out build/parity_fixtures [--canvas 1280x720]
  python tools/parity/make_fixtures.py --out build/parity_fixtures_small --canvas 256x144 --no-resolution
"""

import argparse
import json
import math
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import dgimage  # noqa: E402

FONT: Dict[str, List[str]] = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10011", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    " ": ["00000"] * 7,
}


def fill_rect(buf: bytearray, w: int, h: int, x0: int, y0: int, x1: int, y1: int, color: Tuple[int, int, int]) -> None:
    if x0 < 0:
        x0 = 0
    if y0 < 0:
        y0 = 0
    if x1 > w:
        x1 = w
    if y1 > h:
        y1 = h
    if x0 >= x1 or y0 >= y1:
        return
    row = bytes(color) * (x1 - x0)
    span = (x1 - x0) * 3
    start = x0 * 3
    for y in range(y0, y1):
        p = y * w * 3 + start
        buf[p:p + span] = row


def stroke_rect(buf: bytearray, w: int, h: int, x0: int, y0: int, x1: int, y1: int, color: Tuple[int, int, int], t: int = 2) -> None:
    fill_rect(buf, w, h, x0, y0, x1, y0 + t, color)
    fill_rect(buf, w, h, x0, y1 - t, x1, y1, color)
    fill_rect(buf, w, h, x0, y0, x0 + t, y1, color)
    fill_rect(buf, w, h, x1 - t, y0, x1, y1, color)


def draw_text(
    buf: bytearray,
    w: int,
    h: int,
    x: int,
    y: int,
    text: str,
    base_cell: int,
    color: Tuple[int, int, int],
    ref_h: int = 720,
) -> None:
    """Draw 5x7 glyph text; cell size scales with canvas height (ref 720p)."""
    cell = int(base_cell * h / float(ref_h) + 0.5)
    if cell < 1:
        cell = 1
    cx = x
    for ch in text.upper():
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    px = cx + gx * cell
                    py = y + gy * cell
                    fill_rect(buf, w, h, px, py, px + cell, py + cell, color)
        cx += 6 * cell


def draw_circle(buf: bytearray, w: int, h: int, cx: int, cy: int, r: int, color: Tuple[int, int, int]) -> None:
    if r <= 0:
        return
    r2 = r * r
    for dy in range(-r, r + 1):
        dx = int(math.sqrt(max(0, r2 - dy * dy)))
        fill_rect(buf, w, h, cx - dx, cy + dy, cx + dx + 1, cy + dy + 1, color)


def render_scene(
    w: int,
    h: int,
    *,
    screen: str = "bar",
    show_score: bool = True,
    score_text: str = "SCORE 012345",
    show_small_label: bool = True,
    show_button3: bool = True,
    button_shift: Tuple[int, int] = (0, 0),
    panel_color: Tuple[int, int, int] = (27, 33, 49),
    sidebar_color: Tuple[int, int, int] = (23, 28, 43),
) -> bytes:
    """Render a synthetic UI-like test screen at (w, h); design space is 1280x720."""
    sx = w / 1280.0
    sy = h / 720.0

    def X(v: float) -> int:
        return int(round(v * sx))

    def Y(v: float) -> int:
        return int(round(v * sy))

    buf = bytearray(w * h * 3)
    if screen == "result":
        fill_rect(buf, w, h, 0, 0, w, h, (38, 20, 30))
        fill_rect(buf, w, h, 0, 0, w, Y(64), (66, 34, 52))
        fill_rect(buf, w, h, 0, Y(62), w, Y(64), (240, 120, 170))
        draw_text(buf, w, h, X(40), Y(16), "RESULT", 4, (250, 240, 248))
        fill_rect(buf, w, h, X(160), Y(120), X(1120), Y(600), (52, 30, 44))
        stroke_rect(buf, w, h, X(160), Y(120), X(1120), Y(600), (190, 110, 150), 2)
        draw_text(buf, w, h, X(220), Y(170), "TOTAL 012345", 2, (255, 230, 240))
        draw_text(buf, w, h, X(220), Y(240), "RANK A", 2, (240, 210, 120))
        for i in range(4):
            y0 = Y(320 + i * 56)
            fill_rect(buf, w, h, X(220), y0, X(1060), Y(320 + i * 56 + 36), (74, 44, 62))
            draw_text(buf, w, h, X(240), y0 + Y(10), "SCORE 012345", 2, (235, 220, 230))
        draw_text(buf, w, h, X(440), Y(646), "CONTINUE", 2, (255, 255, 255))
        return bytes(buf)

    # Base "bar"-style screen.
    fill_rect(buf, w, h, 0, 0, w, h, (18, 22, 32))
    fill_rect(buf, w, h, 0, 0, w, Y(64), (34, 40, 58))
    fill_rect(buf, w, h, 0, Y(62), w, Y(64), (80, 160, 240))
    draw_text(buf, w, h, X(40), Y(16), "DRUNKEN GODDESS REFLUX", 4, (245, 245, 252))

    # Main panel + sidebar.
    fill_rect(buf, w, h, X(36), Y(92), X(780), Y(584), panel_color)
    stroke_rect(buf, w, h, X(36), Y(92), X(780), Y(584), (64, 84, 124), 2)
    fill_rect(buf, w, h, X(820), Y(92), X(1244), Y(584), sidebar_color)
    stroke_rect(buf, w, h, X(820), Y(92), X(1244), Y(584), (64, 84, 124), 2)

    draw_text(buf, w, h, X(64), Y(116), "PARITY TEST SCREEN", 2, (180, 205, 255))
    if show_score:
        draw_text(buf, w, h, X(64), Y(170), score_text, 2, (235, 235, 245))
    draw_text(buf, w, h, X(64), Y(216), "CHOOSE YOUR DRINK", 2, (150, 200, 255))
    fill_rect(buf, w, h, X(64), Y(258), X(752), Y(262), (60, 80, 120))

    # Buttons (optionally shifted for layout-shift fixture).
    dx_px = button_shift[0]
    dy_px = button_shift[1]
    buttons = [
        (320, "START", (52, 88, 160), (130, 185, 255)),
        (408, "SETTINGS", (42, 70, 130), (100, 150, 220)),
        (496, "SEARCH", (60, 50, 90), (160, 130, 220)),
    ]
    for idx, (by, label, fill, border) in enumerate(buttons):
        if idx == 2 and not show_button3:
            continue
        x0 = X(72) + dx_px
        x1 = X(420) + dx_px
        y0 = Y(by) + dy_px
        y1 = Y(by + 64) + dy_px
        fill_rect(buf, w, h, x0, y0, x1, y1, fill)
        stroke_rect(buf, w, h, x0, y0, x1, y1, border, 2)
        draw_text(buf, w, h, x0 + X(38), y0 + Y(18), label, 2, (250, 250, 255))

    draw_text(buf, w, h, X(64), Y(656), "PRESS ANY BUTTON", 2, (150, 160, 180))

    # Sidebar: coin icon, labels, progress bar, checker strip.
    draw_circle(buf, w, h, X(1032), Y(216), X(64), (230, 190, 60))
    draw_circle(buf, w, h, X(1032), Y(216), X(44), (190, 150, 40))
    draw_text(buf, w, h, X(860), Y(320), "RESULT", 2, (235, 235, 245))
    fill_rect(buf, w, h, X(860), Y(376), X(1204), Y(400), (40, 48, 70))
    fill_rect(buf, w, h, X(862), Y(378), X(1040), Y(398), (90, 200, 140))
    draw_text(buf, w, h, X(860), Y(430), "ITEMS 03", 2, (190, 200, 220))
    if show_small_label:
        draw_text(buf, w, h, X(860), Y(482), "RANK A", 2, (240, 210, 120))
    for i in range(8):
        cx0 = X(860 + i * 44)
        cy0 = Y(524)
        col = (90, 110, 150) if i % 2 == 0 else (50, 70, 100)
        fill_rect(buf, w, h, cx0, cy0, cx0 + X(40), cy0 + Y(40), col)
    return bytes(buf)


def add_noise(rgb: bytes, amplitude: int = 2, seed: int = 0x1234567) -> bytes:
    """Deterministic per-channel additive noise in [-amplitude, +amplitude]."""
    state = seed & 0x7FFFFFFF
    out = bytearray(len(rgb))
    span = 2 * amplitude + 1
    for i, v in enumerate(rgb):
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        d = ((state >> 16) % span) - amplitude
        nv = v + d
        if nv < 0:
            nv = 0
        elif nv > 255:
            nv = 255
        out[i] = nv
    return bytes(out)


def binomial_blur(rgb: bytes, w: int, h: int, radius: int = 1) -> bytes:
    """Separable binomial (approximate Gaussian) blur, edge-clamped."""
    if radius <= 0:
        return rgb
    kernel = [math.comb(2 * radius, k) for k in range(2 * radius + 1)]
    div = 4 ** radius
    half = div // 2
    n = w * h
    # Horizontal pass.
    tmp = [0] * (n * 3)
    for y in range(h):
        row = y * w * 3
        for x in range(w):
            sr = sg = sb = 0
            for k in range(-radius, radius + 1):
                xx = x + k
                if xx < 0:
                    xx = 0
                elif xx >= w:
                    xx = w - 1
                p = row + xx * 3
                c = kernel[k + radius]
                sr += rgb[p] * c
                sg += rgb[p + 1] * c
                sb += rgb[p + 2] * c
            q = row + x * 3
            tmp[q] = (sr + half) // div
            tmp[q + 1] = (sg + half) // div
            tmp[q + 2] = (sb + half) // div
    # Vertical pass.
    out = bytearray(n * 3)
    for y in range(h):
        for x in range(w):
            sr = sg = sb = 0
            for k in range(-radius, radius + 1):
                yy = y + k
                if yy < 0:
                    yy = 0
                elif yy >= h:
                    yy = h - 1
                p = (yy * w + x) * 3
                c = kernel[k + radius]
                sr += tmp[p] * c
                sg += tmp[p + 1] * c
                sb += tmp[p + 2] * c
            q = (y * w + x) * 3
            out[q] = (sr + half) // div
            out[q + 1] = (sg + half) // div
            out[q + 2] = (sb + half) // div
    return bytes(out)


def brightness_shift(rgb: bytes, delta: int) -> bytes:
    table = bytes(max(0, min(255, i + delta)) for i in range(256))
    return rgb.translate(table)


def default_region_defs() -> List[Dict[str, object]]:
    """Screen-specific regions for the synthetic fixture layout (normalized)."""
    return [
        {"name": "top_bar", "rect": [0.0, 0.0, 1.0, 0.09]},
        {"name": "main_panel", "rect": [0.03, 0.13, 0.61, 0.81]},
        {"name": "buttons", "rect": [0.05, 0.44, 0.34, 0.79]},
        {"name": "sidebar", "rect": [0.64, 0.13, 0.97, 0.81]},
        {"name": "footer", "rect": [0.0, 0.88, 1.0, 1.0]},
    ]


def _write_png(path: str, w: int, h: int, rgb: bytes) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(dgimage.encode_png(w, h, rgb))


def build_pair_specs(w: int, h: int, include_resolution: bool = True) -> List[Dict[str, object]]:
    """Return pair specs: id, ref image bytes, cand image bytes, expect, options."""
    base = render_scene(w, h)
    specs: List[Dict[str, object]] = []

    def add(pid: str, ref: bytes, cand: bytes, expect: str, notes: str, **opts: object) -> None:
        entry: Dict[str, object] = {
            "id": pid,
            "ref": ref,
            "cand": cand,
            "expect": expect,
            "notes": notes,
        }
        entry.update(opts)
        specs.append(entry)

    add("identical", base, base, "PASS", "byte-identical reference/candidate")
    add("noise_small", base, add_noise(base, 2), "PASS", "per-channel +-2 uniform noise (GPU dither/AA tolerance)")
    add("blur_soft", base, binomial_blur(base, w, h, 1), "PASS", "binomial radius-1 blur (sigma~0.71, filter/text AA tolerance)")
    add("blur_strong", base, binomial_blur(base, w, h, 2), "FAIL", "binomial radius-2 blur (sigma~1.0, exceeds filtering tolerance)")
    add("brightness_plus6", base, brightness_shift(base, 6), "PASS", "uniform +6/255 brightness/tone shift")
    add("brightness_plus24", base, brightness_shift(base, 24), "FAIL", "uniform +24/255 brightness shift (visible colour mismatch)")
    add(
        "missing_text",
        base,
        render_scene(w, h, show_score=False),
        "FAIL",
        "score line text removed from main panel",
    )
    add(
        "small_label_missing",
        base,
        render_scene(w, h, show_small_label=False),
        "FAIL",
        "small 'RANK A' label removed from sidebar",
    )
    add(
        "wrong_text",
        base,
        render_scene(w, h, score_text="SCORE 987654"),
        "FAIL",
        "score digits changed (wrong glyphs, same position)",
    )
    add(
        "wrong_digit_single",
        base,
        render_scene(w, h, score_text="SCORE 012346"),
        "FAIL",
        "single digit changed (last 5 -> 6), same position",
    )
    add(
        "layout_shift_1px",
        base,
        render_scene(w, h, button_shift=(1, 1)),
        "FAIL",
        "button column shifted by (+1,+1) px (sub-tile layout shift boundary)",
        regions=default_region_defs(),
    )
    dx = max(2, int(round(6 * w / 1280.0)))
    dy = max(2, int(round(4 * h / 720.0)))
    add(
        "layout_shift",
        base,
        render_scene(w, h, button_shift=(dx, dy)),
        "FAIL",
        "button column shifted by (+%d,+%d) px" % (dx, dy),
        regions=default_region_defs(),
    )
    add(
        "missing_element",
        base,
        render_scene(w, h, show_button3=False),
        "FAIL",
        "SEARCH button removed from button column",
        regions=default_region_defs(),
    )
    add(
        "background_changed",
        base,
        render_scene(w, h, panel_color=(62, 58, 95), sidebar_color=(55, 30, 42)),
        "FAIL",
        "main panel + sidebar fill colours changed",
    )
    add(
        "different_screen",
        base,
        render_scene(w, h, screen="result"),
        "FAIL",
        "result screen layout instead of bar screen",
    )
    add(
        "strict_identical",
        base,
        base,
        "PASS",
        "byte-identical under strict profile",
        profile="strict",
    )
    add(
        "strict_blur_soft",
        base,
        binomial_blur(base, w, h, 1),
        "FAIL",
        "binomial radius-1 blur under strict profile",
        profile="strict",
    )
    if include_resolution and w == 1280 and h == 720:
        cand_1080 = render_scene(1920, 1080)
        add(
            "resolution_1080p",
            base,
            cand_1080,
            "PASS",
            "native 1920x1080 candidate rendered at 1.5x vs 1280x720 reference, normalised to 1280x720",
            ref_size=(1280, 720),
            cand_size=(1920, 1080),
        )
        ref_1080 = render_scene(1920, 1080)
        add(
            "resolution_720p_to_1080p_canvas",
            ref_1080,
            base,
            "PASS",
            "1280x720 candidate normalised up to 1920x1080 reference canvas",
            normalize="1920x1080",
            ref_size=(1920, 1080),
            cand_size=(1280, 720),
        )
    return specs


def build_pair_set(
    out_dir: str,
    w: int = 1280,
    h: int = 720,
    include_resolution: bool = True,
) -> str:
    """Write fixtures + pairs manifest under out_dir; return manifest path."""
    fixtures_dir = os.path.join(out_dir, "fixtures")
    os.makedirs(fixtures_dir, exist_ok=True)
    specs = build_pair_specs(w, h, include_resolution)
    pairs: List[Dict[str, object]] = []
    region_written = False
    for spec in specs:
        pid = str(spec["id"])
        ref_rel = "fixtures/%s_ref.png" % pid
        cand_rel = "fixtures/%s_cand.png" % pid
        ref_w, ref_h = spec.get("ref_size", (w, h))  # type: ignore[union-attr]
        cand_w, cand_h = spec.get("cand_size", (w, h))  # type: ignore[union-attr]
        _write_png(os.path.join(out_dir, ref_rel), ref_w, ref_h, spec["ref"])  # type: ignore[arg-type]
        _write_png(os.path.join(out_dir, cand_rel), cand_w, cand_h, spec["cand"])  # type: ignore[arg-type]
        entry: Dict[str, object] = {
            "id": pid,
            "reference": ref_rel,
            "candidate": cand_rel,
            "expect": spec["expect"],
            "notes": spec["notes"],
        }
        if w != 1280 or h != 720:
            entry["normalize"] = "%dx%d" % (w, h)
        if "profile" in spec:
            entry["profile"] = spec["profile"]
        if "normalize" in spec:
            entry["normalize"] = spec["normalize"]
        if "regions" in spec:
            region_rel = "regions/%s.json" % pid
            region_path = os.path.join(out_dir, region_rel)
            os.makedirs(os.path.dirname(os.path.abspath(region_path)), exist_ok=True)
            with open(region_path, "w", encoding="utf-8", newline="\n") as rf:
                json.dump({"regions": spec["regions"]}, rf, indent=2, sort_keys=True)
                rf.write("\n")
            entry["regions"] = region_rel
        pairs.append(entry)
    manifest = {
        "schema": "dgps4.screenshot_pairs/1",
        "description": "Deterministic synthetic UI-like fixture pairs (no game assets).",
        "canvas": "%dx%d" % (w, h),
        "pairs": pairs,
    }
    manifest_path = os.path.join(out_dir, "pairs.json")
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
        f.write("\n")
    return manifest_path


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Generate synthetic parity screenshot fixtures.")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--canvas", default="1280x720", help="fixture canvas WxH (default 1280x720)")
    ap.add_argument("--no-resolution", action="store_true", help="skip 1080p resolution fixtures")
    args = ap.parse_args(argv)
    if "x" not in args.canvas:
        ap.error("--canvas must be WxH")
    ws, hs = args.canvas.lower().split("x", 1)
    w, h = int(ws), int(hs)
    manifest = build_pair_set(args.out, w, h, include_resolution=not args.no_resolution)
    print("wrote %s" % manifest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
