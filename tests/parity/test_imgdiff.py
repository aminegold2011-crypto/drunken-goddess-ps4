#!/usr/bin/env python3
"""Unit + fixture tests for tools/parity/imgdiff.py and friends (stdlib only).

Run from the repo root:
  python tests/parity/test_imgdiff.py -v
"""

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PARITY_DIR = os.path.join(REPO, "tools", "parity")
if PARITY_DIR not in sys.path:
    sys.path.insert(0, PARITY_DIR)

import dgimage  # noqa: E402
import imgdiff  # noqa: E402
import make_fixtures  # noqa: E402

PNG_SIG = b"\x89PNG\r\n\x1a\n"


# ---------------------------------------------------------------------------
# Test helpers: minimal PNG/BMP/PPM writers independent of dgimage's encoder
# ---------------------------------------------------------------------------


def png_chunk(ctype, payload):
    return (
        struct.pack(">I", len(payload))
        + ctype
        + payload
        + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF)
    )


def paeth(a, b, c):
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def pack_scanlines(rows, filters=None, bpp=3):
    """Apply PNG filter types (forward direction) to raw scanline rows."""
    out = bytearray()
    prev = bytes(len(rows[0])) if rows else b""
    for y, row in enumerate(rows):
        ft = filters[y % len(filters)] if filters else 0
        out.append(ft)
        for i in range(len(row)):
            a = row[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if ft == 0:
                v = row[i]
            elif ft == 1:
                v = (row[i] - a) & 0xFF
            elif ft == 2:
                v = (row[i] - b) & 0xFF
            elif ft == 3:
                v = (row[i] - ((a + b) >> 1)) & 0xFF
            elif ft == 4:
                v = (row[i] - paeth(a, b, c)) & 0xFF
            else:
                raise ValueError("bad filter")
            out.append(v)
        prev = row
    return bytes(out)


def build_png(w, h, color_type, raw_scanlines, bit_depth=8, palette=None, trns=None, interlace=0):
    ihdr = struct.pack(">IIBBBBB", w, h, bit_depth, color_type, 0, 0, interlace)
    parts = [png_chunk(b"IHDR", ihdr)]
    if palette is not None:
        parts.append(png_chunk(b"PLTE", palette))
    if trns is not None:
        parts.append(png_chunk(b"tRNS", trns))
    parts.append(png_chunk(b"IDAT", zlib.compress(raw_scanlines, 6)))
    parts.append(png_chunk(b"IEND", b""))
    return PNG_SIG + b"".join(parts)


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def solid_rgb(w, h, color):
    return bytes(color) * (w * h)


def fill_block(rgb, w, h, x0, y0, x1, y1, color):
    buf = bytearray(rgb)
    row = bytes(color) * (x1 - x0)
    span = (x1 - x0) * 3
    for y in range(y0, y1):
        p = (y * w + x0) * 3
        buf[p:p + span] = row
    return bytes(buf)


def compare_rgb_images(ref_rgb, cand_rgb, w, h, cfg, **kwargs):
    """Write two in-memory RGB images to temp PNGs and compare them."""
    tmp = tempfile.mkdtemp(prefix="dg_p52_cmp_")
    try:
        a = os.path.join(tmp, "ref.png")
        b = os.path.join(tmp, "cand.png")
        with open(a, "wb") as f:
            f.write(dgimage.encode_png(w, h, ref_rgb))
        with open(b, "wb") as f:
            f.write(dgimage.encode_png(w, h, cand_rgb))
        return imgdiff.compare_files(a, b, cfg, **kwargs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_cli(*args, cwd=None):
    return subprocess.run(
        [sys.executable, os.path.join(PARITY_DIR, "imgdiff.py")] + list(args),
        cwd=cwd or REPO,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


# ---------------------------------------------------------------------------
# 1. Codec + resampling unit tests
# ---------------------------------------------------------------------------


class TestCodec(unittest.TestCase):
    def test_png_encode_decode_roundtrip(self):
        w, h = 17, 11
        rgb = bytes((i * 37 + (i // 5) * 11) & 0xFF for i in range(w * h * 3))
        png = dgimage.encode_png(w, h, rgb)
        self.assertTrue(png.startswith(PNG_SIG))
        dw, dh, out, meta = dgimage.decode_png(png)
        self.assertEqual((dw, dh), (w, h))
        self.assertEqual(out, rgb)
        self.assertEqual(meta["format"], "png")
        self.assertEqual(meta["source_color_type"], 2)
        self.assertEqual(meta["source_channels"], 3)
        self.assertFalse(meta["alpha_composited"])
        # Deterministic encoder.
        self.assertEqual(png, dgimage.encode_png(w, h, rgb))

    def test_png_all_filter_types(self):
        w, h = 13, 10  # h >= 5 so every filter type (0..4) is exercised
        rows = []
        for y in range(h):
            row = bytearray()
            for x in range(w):
                row += bytes([(x * 23 + y * 47) & 255, (x * 11 + y * 91) & 255, (x * 5 + y * 17) & 255])
            rows.append(bytes(row))
        filters = [0, 1, 2, 3, 4]
        raw = pack_scanlines(rows, filters, bpp=3)
        png = build_png(w, h, 2, raw)
        dw, dh, out, meta = dgimage.decode_png(png)
        self.assertEqual((dw, dh), (w, h))
        self.assertEqual(out, b"".join(rows))
        self.assertEqual(meta["source_color_type"], 2)

    def test_png_gray_and_gray_alpha(self):
        # 2x1 gray+alpha: opaque 100, then gray 200 at alpha 128 over matte (10,20,30).
        rows = [bytes([100, 255, 200, 128])]
        png = build_png(2, 1, 4, pack_scanlines(rows, bpp=2))
        w, h, out, meta = dgimage.decode_png(png, matte=(10, 20, 30))
        self.assertEqual((w, h), (2, 1))
        self.assertEqual(out[0:3], bytes([100, 100, 100]))
        exp = ((200 * 128 + 10 * 127 + 127) // 255, (200 * 128 + 20 * 127 + 127) // 255,
               (200 * 128 + 30 * 127 + 127) // 255)
        self.assertEqual(tuple(out[3:6]), exp)
        self.assertTrue(meta["alpha_composited"])
        # All-opaque gray+alpha should decode as plain gray without compositing flag.
        rows2 = [bytes([7, 255, 250, 255])]
        png2 = build_png(2, 1, 4, pack_scanlines(rows2, bpp=2))
        _, _, out2, meta2 = dgimage.decode_png(png2)
        self.assertEqual(out2, bytes([7, 7, 7, 250, 250, 250]))
        self.assertFalse(meta2["alpha_composited"])
        # Gray type 0.
        png3 = build_png(3, 1, 0, pack_scanlines([bytes([0, 128, 255])], bpp=1))
        _, _, out3, meta3 = dgimage.decode_png(png3)
        self.assertEqual(out3, bytes([0, 0, 0, 128, 128, 128, 255, 255, 255]))
        self.assertEqual(meta3["source_color_type"], 0)

    def test_png_rgba_and_palette(self):
        # RGBA: opaque red, fully transparent (-> matte), half alpha blue.
        rows = [bytes([255, 0, 0, 255, 9, 9, 9, 0, 0, 0, 255, 128])]
        png = build_png(3, 1, 6, pack_scanlines(rows, bpp=4))
        w, h, out, meta = dgimage.decode_png(png, matte=(5, 6, 7))
        self.assertEqual((w, h), (3, 1))
        self.assertEqual(tuple(out[0:3]), (255, 0, 0))
        self.assertEqual(tuple(out[3:6]), (5, 6, 7))
        self.assertEqual(tuple(out[6:9]), ((5 * 127 + 127) // 255, (6 * 127 + 127) // 255, (255 * 128 + 7 * 127 + 127) // 255))
        self.assertTrue(meta["alpha_composited"])
        self.assertEqual(meta["source_channels"], 4)
        # Opacity fast path.
        rows_op = [bytes([1, 2, 3, 255, 4, 5, 6, 255])]
        _, _, out_op, meta_op = dgimage.decode_png(build_png(2, 1, 6, pack_scanlines(rows_op, bpp=4)))
        self.assertEqual(out_op, bytes([1, 2, 3, 4, 5, 6]))
        self.assertFalse(meta_op["alpha_composited"])
        # Palette without tRNS.
        pal = bytes([10, 20, 30, 40, 50, 60, 70, 80, 90])
        png_p = build_png(3, 1, 3, pack_scanlines([bytes([0, 2, 1])], bpp=1), palette=pal)
        _, _, out_p, meta_p = dgimage.decode_png(png_p)
        self.assertEqual(out_p, bytes([10, 20, 30, 70, 80, 90, 40, 50, 60]))
        self.assertFalse(meta_p["alpha_composited"])
        # Palette with tRNS alpha (index 1 half transparent over matte 0,0,0).
        png_pt = build_png(2, 1, 3, pack_scanlines([bytes([0, 1])], bpp=1), palette=pal, trns=bytes([255, 128]))
        _, _, out_pt, meta_pt = dgimage.decode_png(png_pt, matte=(0, 0, 0))
        self.assertEqual(tuple(out_pt[0:3]), (10, 20, 30))
        self.assertEqual(tuple(out_pt[3:6]), ((40 * 128 + 127) // 255, (50 * 128 + 127) // 255, (60 * 128 + 127) // 255))
        self.assertTrue(meta_pt["alpha_composited"])

    def test_png_errors(self):
        w, h = 4, 2
        rgb = bytes(range(w * h * 3))
        png = dgimage.encode_png(w, h, rgb)
        # Bad signature.
        with self.assertRaises(dgimage.ImageError):
            dgimage.decode_png(b"not a png")
        # Tampered CRC.
        bad = bytearray(png)
        bad[20] ^= 0xFF
        with self.assertRaises(dgimage.ImageError):
            dgimage.decode_png(bytes(bad))
        # Truncated.
        with self.assertRaises(dgimage.ImageError):
            dgimage.decode_png(png[:-10])
        # Unsupported bit depth / interlace.
        raw = pack_scanlines([bytes([0, 0, 0, 0, 0, 0])] * 1)
        png16 = build_png(2, 1, 2, raw, bit_depth=16)
        with self.assertRaises(dgimage.ImageError):
            dgimage.decode_png(png16)
        png_i = build_png(2, 1, 2, raw, interlace=1)
        with self.assertRaises(dgimage.ImageError):
            dgimage.decode_png(png_i)
        # Unknown image format.
        with self.assertRaises(dgimage.ImageError):
            dgimage.decode_image_bytes(b"GIF89a....")

    def test_bmp_and_ppm_decode(self):
        # 24-bit BMP, bottom-up, width 3 so stride is padded to 12 bytes.
        w, h = 3, 2
        pixels = [
            [(1, 2, 3), (4, 5, 6), (7, 8, 9)],  # top row
            [(10, 11, 12), (13, 14, 15), (16, 17, 18)],  # bottom row
        ]
        stride = 12
        body = bytearray()
        for row in (pixels[1], pixels[0]):  # bottom-up storage
            line = bytearray()
            for r, g, b in row:
                line += bytes([b, g, r])
            line += b"\x00" * (stride - len(line))
            body += line
        offset = 54
        file_size = offset + len(body)
        hdr = b"BM" + struct.pack("<IHHI", file_size, 0, 0, offset)
        dib = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, len(body), 2835, 2835, 0, 0)
        bmp = hdr + dib + bytes(body)
        bw, bh, out, meta = dgimage.decode_bmp(bmp)
        self.assertEqual((bw, bh), (w, h))
        flat = bytes(v for row in pixels for px in row for v in px)
        self.assertEqual(out, flat)
        self.assertEqual(meta["format"], "bmp")
        # 32-bit BMP with alpha (top-down negative height).
        body32 = bytearray()
        for r, g, b, a in [(100, 0, 0, 255), (0, 200, 0, 0)]:
            body32 += bytes([b, g, r, a])
        hdr32 = b"BM" + struct.pack("<IHHI", 54 + len(body32), 0, 0, 54)
        dib32 = struct.pack("<IiiHHIIiiII", 40, 2, -1, 1, 32, 0, len(body32), 0, 0, 0, 0)
        _, _, out32, meta32 = dgimage.decode_bmp(hdr32 + dib32 + bytes(body32), matte=(9, 8, 7))
        self.assertEqual(tuple(out32[0:3]), (100, 0, 0))
        self.assertEqual(tuple(out32[3:6]), (9, 8, 7))
        self.assertTrue(meta32["alpha_composited"])
        # PPM P6 with comment.
        ppm = b"P6\n# comment line\n2 1\n255\n" + bytes([1, 2, 3, 4, 5, 6])
        pw, ph, pout, pmeta = dgimage.decode_ppm(ppm)
        self.assertEqual((pw, ph), (2, 1))
        self.assertEqual(pout, bytes([1, 2, 3, 4, 5, 6]))
        self.assertEqual(pmeta["format"], "ppm")

    def test_resize_and_fit_contain(self):
        # axis_taps weights sum to 1 for both downscale and upscale.
        for src, dst in ((8, 3), (8, 8), (5, 13)):
            taps = dgimage.axis_taps(src, dst)
            self.assertEqual(len(taps), dst)
            for row in taps:
                self.assertAlmostEqual(sum(w for _, w in row), 1.0, places=9)
        # Identity.
        rgb = bytes(range(4 * 3 * 3))
        self.assertEqual(dgimage.resize_rgb(rgb, 4, 3, 4, 3), rgb)
        # Constant colour is preserved under both downscale and upscale.
        const = solid_rgb(16, 12, (17, 99, 203))
        self.assertEqual(dgimage.resize_rgb(const, 16, 12, 8, 6), solid_rgb(8, 6, (17, 99, 203)))
        self.assertEqual(dgimage.resize_rgb(solid_rgb(8, 6, (17, 99, 203)), 8, 6, 16, 12), solid_rgb(16, 12, (17, 99, 203)))
        # Exact 2x2 box downscale equals integer average of the block.
        block = bytes([10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120])
        small = dgimage.resize_rgb(block, 2, 2, 1, 1)
        self.assertEqual(small, bytes([(10 + 40 + 70 + 100 + 2) // 4, (20 + 50 + 80 + 110 + 2) // 4,
                                       (30 + 60 + 90 + 120 + 2) // 4]))
        # 3:2 fast path agrees with an independent formula (6x6 -> 4x4).
        rnd = bytes((i * 53 + 7) & 255 for i in range(6 * 6 * 3))
        out32 = dgimage.resize_rgb(rnd, 6, 6, 4, 4)
        self.assertEqual(len(out32), 4 * 4 * 3)
        # Independent reference for the box area average at one output pixel.
        def ref_pixel(ox, oy, ch):
            total = 0.0
            for j in range(6):
                for i in range(6):
                    ox0, ox1 = ox * 1.5, (ox + 1) * 1.5
                    oy0, oy1 = oy * 1.5, (oy + 1) * 1.5
                    wx = max(0.0, min(ox1, i + 1.0) - max(ox0, float(i)))
                    wy = max(0.0, min(oy1, j + 1.0) - max(oy0, float(j)))
                    total += rnd[(j * 6 + i) * 3 + ch] * wx * wy
            return int(total / 2.25 + 0.5)
        for ox in range(4):
            for oy in range(4):
                p = (oy * 4 + ox) * 3
                for ch in range(3):
                    self.assertEqual(out32[p + ch], ref_pixel(ox, oy, ch), "3:2 mismatch at %d,%d ch%d" % (ox, oy, ch))
        # Upscale 2x: single bright pixel spreads to a 2x2 neighbourhood.
        dark = bytearray(2 * 2 * 3)
        dark[(0 * 2 + 0) * 3:(0 * 2 + 0) * 3 + 3] = bytes([255, 255, 255])
        up = dgimage.resize_rgb(bytes(dark), 2, 2, 4, 4)
        self.assertEqual(tuple(up[(0 * 4 + 0) * 3:(0 * 4 + 0) * 3 + 3]), (255, 255, 255))
        self.assertEqual(tuple(up[(3 * 4 + 3) * 3:(3 * 4 + 3) * 3 + 3]), (0, 0, 0))
        # fit_contain: 4x3 image into 16x9 -> 12x9 centred, 2px matte bars each side.
        img = solid_rgb(4, 3, (200, 100, 50))
        fitted = dgimage.fit_contain(img, 4, 3, 16, 9, (1, 2, 3))
        self.assertEqual(len(fitted), 16 * 9 * 3)
        for y in (0, 4, 8):
            self.assertEqual(tuple(fitted[(y * 16 + 0) * 3:(y * 16 + 0) * 3 + 3]), (1, 2, 3))
            self.assertEqual(tuple(fitted[(y * 16 + 1) * 3:(y * 16 + 1) * 3 + 3]), (1, 2, 3))
            self.assertEqual(tuple(fitted[(y * 16 + 2) * 3:(y * 16 + 2) * 3 + 3]), (200, 100, 50))
            self.assertEqual(tuple(fitted[(y * 16 + 13) * 3:(y * 16 + 13) * 3 + 3]), (200, 100, 50))
            self.assertEqual(tuple(fitted[(y * 16 + 14) * 3:(y * 16 + 14) * 3 + 3]), (1, 2, 3))
            self.assertEqual(tuple(fitted[(y * 16 + 15) * 3:(y * 16 + 15) * 3 + 3]), (1, 2, 3))

    def test_blur_binomial3(self):
        w, h = 5, 5
        const = solid_rgb(w, h, (9, 80, 200))
        self.assertEqual(dgimage.blur_binomial3_rgb(const, w, h), const)
        buf = bytearray(w * h * 3)
        buf[(2 * w + 2) * 3:(2 * w + 2) * 3 + 3] = bytes([64, 64, 64])
        blurred = dgimage.blur_binomial3_rgb(bytes(buf), w, h)
        # Horizontal then vertical [1,2,1]/4 gives weights 1,2,1 x 1,2,1 / 16.
        center = blurred[(2 * w + 2) * 3]
        diag = blurred[(1 * w + 1) * 3]
        adj = blurred[(1 * w + 2) * 3]
        corner = blurred[(0 * w + 0) * 3]
        self.assertEqual(center, 64 * 4 // 16)
        self.assertEqual(adj, 64 * 2 // 16)
        self.assertEqual(diag, 64 * 1 // 16)
        self.assertEqual(corner, 0)
        self.assertEqual(sum(blurred[0::3]), 64)


# ---------------------------------------------------------------------------
# 2. Config / profiles / validation
# ---------------------------------------------------------------------------


class TestConfig(unittest.TestCase):
    def test_defaults_and_strict_profile(self):
        cfg = imgdiff.load_config("default")
        self.assertEqual(cfg["canvas"]["width"], 1280)
        self.assertEqual(cfg["canvas"]["height"], 720)
        self.assertEqual(cfg["analysis"]["width"], 640)
        self.assertEqual(cfg["analysis"]["height"], 360)
        self.assertEqual(cfg["analysis"]["tile_size"], 4)
        self.assertEqual(cfg["analysis"]["prefilter"], "binomial3")
        self.assertEqual(cfg["profile"], "default")
        strict = imgdiff.load_config("strict")
        self.assertEqual(strict["analysis"]["prefilter"], "none")
        self.assertEqual(strict["verdict"]["min_global_ssim"], 0.9995)
        self.assertEqual(strict["verdict"]["max_mae_rgb"], 0.2)
        self.assertEqual(strict["tiles"]["soft_ssim_min"], 0.99)
        # Deep merge must not mutate DEFAULT_CONFIG.
        self.assertEqual(imgdiff.DEFAULT_CONFIG["verdict"]["max_mae_rgb"], 8.0)
        self.assertEqual(imgdiff.DEFAULT_CONFIG["analysis"]["prefilter"], "binomial3")

    def test_sets_and_normalize(self):
        cfg = imgdiff.load_config(
            "default",
            sets=["verdict.max_mae_rgb=3.5", "analysis.width=320", "analysis.height=180", "tiles.edge_floor=2"],
        )
        self.assertEqual(cfg["verdict"]["max_mae_rgb"], 3.5)
        self.assertEqual(cfg["analysis"]["width"], 320)
        self.assertEqual(cfg["analysis"]["height"], 180)
        self.assertEqual(cfg["tiles"]["edge_floor"], 2)
        cfg_ref = imgdiff.load_config("default", normalize="reference")
        self.assertEqual(cfg_ref["canvas"]["normalize"], "reference")
        cfg_1080 = imgdiff.load_config("default", normalize="1920x1080")
        self.assertEqual((cfg_1080["canvas"]["width"], cfg_1080["canvas"]["height"]), (1920, 1080))
        with self.assertRaises(imgdiff.ConfigError):
            imgdiff.load_config("default", normalize="bogus")
        with self.assertRaises(imgdiff.ConfigError):
            imgdiff.load_config("default", sets=["noequals"])
        with self.assertRaises(imgdiff.ConfigError):
            imgdiff.load_config("nonexistent")

    def test_invalid_thresholds_rejected(self):
        bad_sets = [
            ["analysis.tile_size=3"],
            ["analysis.tile_size=4", "analysis.width=642"],
            ["tiles.edge_ratio_max=1.0"],
            ["tiles.edge_ratio_min=1.5"],
            ["tiles.soft_ssim_min=0.4", "tiles.hard_ssim_min=0.6"],
            ["canvas.matte=[0,0]"],
            ["canvas.normalize=bogus2"],
            ["pixel_diff_threshold=300"],
            ["heatmap.gain=0"],
            ["analysis.prefilter=box"],
            ["tiles=5"],
            ["verdict=null"],
            ["regions.grid=[0,3]"],
            ["regions.grid=[3,13]"],
            ["regions.grid=3"],
        ]
        for sets in bad_sets:
            with self.assertRaises(imgdiff.ConfigError, msg=str(sets)):
                imgdiff.load_config("default", sets=sets)

    def test_regions_loading_and_validation(self):
        tmp = tempfile.mkdtemp(prefix="dg_p52_reg_")
        try:
            defs = [
                {"name": "left", "rect": [0.0, 0.0, 0.5, 1.0]},
                {"name": "right", "rect": [0.5, 0.0, 1.0, 1.0], "min_ssim": 0.9},
            ]
            p_list = os.path.join(tmp, "list.json")
            with open(p_list, "w", encoding="utf-8") as f:
                json.dump(defs, f)
            cfg = imgdiff.load_config("default", regions_path=p_list)
            self.assertEqual(cfg["regions"]["definitions"], defs)
            p_dict = os.path.join(tmp, "dict.json")
            with open(p_dict, "w", encoding="utf-8") as f:
                json.dump({"regions": defs}, f)
            cfg2 = imgdiff.load_config("default", regions_path=p_dict)
            self.assertEqual(cfg2["regions"]["definitions"], defs)
            self.assertEqual([r["name"] for r in imgdiff._effective_regions(cfg2)], ["left", "right"])
            # Default 3x3 grid when no definitions supplied.
            cfg3 = imgdiff.load_config("default")
            names = [r["name"] for r in imgdiff._effective_regions(cfg3)]
            self.assertEqual(len(names), 9)
            self.assertEqual(names[0], "r0c0")
            self.assertEqual(names[-1], "r2c2")
            # Malformed regions.
            bad_cases = [
                [{"name": "x", "rect": [0.5, 0, 0.4, 1]}],
                [{"name": "x", "rect": [0, 0, 1.2, 1]}],
                [{"name": "", "rect": [0, 0, 1, 1]}],
                [{"rect": [0, 0, 1, 1]}],
                [],
            ]
            for i, bad in enumerate(bad_cases):
                p = os.path.join(tmp, "bad%d.json" % i)
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(bad, f)
                with self.assertRaises(imgdiff.ConfigError, msg=str(bad)):
                    imgdiff.load_config("default", regions_path=p)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------
# 3. Metric formula unit tests
# ---------------------------------------------------------------------------


class TestMetrics(unittest.TestCase):
    def _flat_cfg(self, w, h, **extra):
        sets = [
            "canvas.width=%d" % w,
            "canvas.height=%d" % h,
            "analysis.width=%d" % w,
            "analysis.height=%d" % h,
            "analysis.tile_size=4",
            "analysis.prefilter=none",
        ] + ["%s=%s" % (k, v) for k, v in extra.items()]
        return imgdiff.load_config("default", sets=sets)

    def test_luma_and_edge_helpers(self):
        luma = imgdiff._compute_luma(bytes([255, 0, 0, 0, 255, 0, 0, 0, 255]), 3)
        self.assertAlmostEqual(luma[0], 0.299 * 255, places=6)
        self.assertAlmostEqual(luma[1], 0.587 * 255, places=6)
        self.assertAlmostEqual(luma[2], 0.114 * 255, places=6)
        # 3x1 luma ramp 0, 10, 30: |x+1 - x-1| + |y+1 - y-1| with clamped y.
        edge = imgdiff._compute_edge([0.0, 10.0, 30.0], 3, 1)
        self.assertEqual(edge[0], 10.0)   # right 10 - left 0
        self.assertEqual(edge[1], 30.0)   # |30 - 0|
        self.assertEqual(edge[2], 20.0)   # |30 - 10|

    def test_known_constant_offset_metrics(self):
        w, h = 64, 64
        cfg = self._flat_cfg(w, h)
        ref = solid_rgb(w, h, (0, 0, 0))
        cand = solid_rgb(w, h, (40, 40, 40))
        metrics, internal = imgdiff._analyze_normalized(ref, cand, w, h, cfg)
        self.assertAlmostEqual(metrics["mae_rgb"], 40.0, places=4)
        self.assertAlmostEqual(metrics["psnr_db"], 10.0 * __import__("math").log10((255.0 * 255.0) / 1600.0), places=3)
        self.assertEqual(metrics["max_abs_diff"], 40)
        self.assertEqual(metrics["changed_pixel_fraction"], 1.0)
        # SSIM luminance term with zero variance: (C1)/(40^2 + C1).
        exp_ssim = imgdiff.SSIM_C1 / (1600.0 + imgdiff.SSIM_C1)
        self.assertAlmostEqual(metrics["ssim_luma"], exp_ssim, places=3)
        self.assertEqual(metrics["tile_grid"]["total_tiles"], 256)
        self.assertEqual(metrics["tile_reason_counts"]["color_mismatch"], 256)
        self.assertEqual(metrics["tile_reason_counts"]["wrong_structure"], 256)
        self.assertEqual(metrics["hard_fail_tiles"], 256)

    def test_identical_and_offset_verdicts(self):
        w, h = 128, 72
        cfg = self._flat_cfg(w, h, **{"pixel_diff_threshold": 16})
        # Textured reference so SSIM is well conditioned.
        rgb = bytes(((i * 37 + (i // 7) * 19) % 256) for i in range(w * h * 3))
        same = compare_rgb_images(rgb, rgb, w, h, cfg)
        self.assertEqual(same["verdict"], "PASS")
        self.assertEqual(same["failure_reasons"], [])
        self.assertEqual(same["metrics"]["ssim_luma"], 1.0)
        self.assertEqual(same["metrics"]["mae_rgb"], 0.0)
        self.assertIsNone(same["metrics"]["psnr_db"])
        self.assertEqual(same["metrics"]["changed_pixel_fraction"], 0.0)
        self.assertEqual(same["metrics"]["failing_tiles"], 0)
        # Small +3 offset passes default tolerances (documented GPU/filter noise).
        plus3 = bytes(min(255, v + 3) for v in rgb)
        rep3 = compare_rgb_images(rgb, plus3, w, h, cfg)
        self.assertEqual(rep3["verdict"], "PASS", rep3["failure_reasons"])
        self.assertLess(abs(rep3["metrics"]["mae_rgb"] - 3.0), 0.05)
        self.assertEqual(rep3["metrics"]["changed_pixel_fraction"], 0.0)
        # Uniform +30 fails on colour/MAE tolerance.
        plus30 = bytes(min(255, v + 30) for v in rgb)
        rep30 = compare_rgb_images(rgb, plus30, w, h, cfg)
        self.assertEqual(rep30["verdict"], "FAIL")
        self.assertIn("global_mae_above_tolerance", rep30["failure_reasons"])
        self.assertGreater(rep30["metrics"]["tile_reason_counts"]["color_mismatch"], 0)


# ---------------------------------------------------------------------------
# 4. Custom regions + region thresholds + batch manifest options
# ---------------------------------------------------------------------------


class TestRegionsAndBatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="dg_p52_region_")
        cls.w, cls.h = 128, 72
        base = solid_rgb(cls.w, cls.h, (20, 20, 20))
        # White block in right-top quadrant only.
        cls.ref_rgb = base
        # Block sits inside right_top with a >=4px gap from the region borders so
        # the +/-1px edge kernel and tile grid do not leak into neighbouring regions.
        cls.cand_rgb = fill_block(base, cls.w, cls.h, 68, 4, 128, 32, (255, 255, 255))
        cls.ref = os.path.join(cls.tmp, "ref.png")
        cls.cand = os.path.join(cls.tmp, "cand.png")
        cls.ident = os.path.join(cls.tmp, "ident.png")
        with open(cls.ref, "wb") as f:
            f.write(dgimage.encode_png(cls.w, cls.h, cls.ref_rgb))
        with open(cls.cand, "wb") as f:
            f.write(dgimage.encode_png(cls.w, cls.h, cls.cand_rgb))
        with open(cls.ident, "wb") as f:
            f.write(dgimage.encode_png(cls.w, cls.h, cls.ref_rgb))
        cls.region_defs = [
            {"name": "left", "rect": [0.0, 0.0, 0.5, 1.0]},
            {"name": "right_top", "rect": [0.5, 0.0, 1.0, 0.5]},
            {"name": "right_bottom", "rect": [0.5, 0.5, 1.0, 1.0]},
        ]
        cls.regions_path = os.path.join(cls.tmp, "regions.json")
        with open(cls.regions_path, "w", encoding="utf-8") as f:
            json.dump({"regions": cls.region_defs}, f)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _cfg(self, sets=None, regions_path=None, profile="default"):
        base_sets = [
            "canvas.width=%d" % self.w,
            "canvas.height=%d" % self.h,
            "analysis.width=%d" % self.w,
            "analysis.height=%d" % self.h,
            "analysis.tile_size=4",
            "analysis.prefilter=none",
        ]
        return imgdiff.load_config(profile, sets=base_sets + (sets or []), regions_path=regions_path)

    def test_region_localization(self):
        cfg = self._cfg(regions_path=self.regions_path)
        rep = imgdiff.compare_files(self.ref, self.cand, cfg)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("hard_tile_mismatches", rep["failure_reasons"])
        regions = {r["name"]: r for r in rep["regions"]}
        self.assertEqual(regions["left"]["verdict"], "PASS")
        self.assertEqual(regions["right_bottom"]["verdict"], "PASS")
        self.assertEqual(regions["right_top"]["verdict"], "FAIL")
        self.assertEqual(regions["right_top"]["failure_reasons"], ["hard_fail_tiles"])
        self.assertEqual(regions["right_top"]["tiles"], 16 * 9)
        # 15x7 fully covered tiles + 2 halo tile rows + 1 halo tile column from
        # the +/-1px edge kernel (tiles (16,0) and (16,8) stay clean).
        self.assertEqual(regions["right_top"]["hard_fail_tiles"], 142)
        self.assertEqual(regions["right_top"]["failing_tiles"], 142)
        self.assertEqual(regions["right_top"]["canvas_pixel_bounds"], [64, 0, 128, 36])
        # Identical pair passes every region.
        rep_id = imgdiff.compare_files(self.ref, self.ident, cfg)
        self.assertEqual(rep_id["verdict"], "PASS")
        self.assertTrue(all(r["verdict"] == "PASS" for r in rep_id["regions"]))

    def test_region_threshold_overrides(self):
        # Allow all hard tiles in right_top -> region passes while global still fails.
        defs = json.loads(json.dumps(self.region_defs))
        defs[1]["max_hard_fail_tiles"] = 1000
        cfg = self._cfg()
        cfg["regions"]["definitions"] = defs
        rep = imgdiff.compare_files(self.ref, self.cand, cfg)
        regions = {r["name"]: r for r in rep["regions"]}
        self.assertEqual(regions["right_top"]["verdict"], "PASS")
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertFalse(any(r.startswith("region_") for r in rep["failure_reasons"]))

        # Each optional per-region threshold produces a named top-level reason.
        checks = [
            ({"min_ssim": 0.5}, "region_right_top_min_ssim"),
            ({"max_mae": 10.0}, "region_right_top_max_mae"),
            ({"max_failing_tiles": 10}, "region_right_top_max_failing_tiles"),
            ({"max_failing_tile_fraction": 0.5}, "region_right_top_max_failing_tile_fraction"),
        ]
        for extra, reason in checks:
            d = json.loads(json.dumps(self.region_defs))
            d[1]["max_hard_fail_tiles"] = 1000
            d[1].update(extra)
            c = self._cfg()
            c["regions"]["definitions"] = d
            r = imgdiff.compare_files(self.ref, self.cand, c)
            reg = {g["name"]: g for g in r["regions"]}["right_top"]
            self.assertEqual(reg["verdict"], "FAIL", extra)
            self.assertIn(reason, r["failure_reasons"], extra)
        # A region threshold that is met does not fail the region.
        d = json.loads(json.dumps(self.region_defs))
        d[1]["max_hard_fail_tiles"] = 1000
        d[1]["min_ssim"] = 0.0
        d[1]["max_mae"] = 255.0
        d[0]["min_ssim"] = 1.0
        c = self._cfg()
        c["regions"]["definitions"] = d
        r = imgdiff.compare_files(self.ref, self.cand, c)
        reg = {g["name"]: g for g in r["regions"]}
        self.assertEqual(reg["right_top"]["verdict"], "PASS")
        self.assertEqual(reg["left"]["verdict"], "PASS")

    def test_batch_manifest_regions_thresholds(self):
        out = os.path.join(self.tmp, "batch_out")
        manifest = {
            "schema": "dgps4.screenshot_pairs/1",
            "pairs": [
                {"id": "ident", "reference": "ref.png", "candidate": "ident.png", "expect": "PASS",
                 "normalize": "128x72", "regions": "regions.json"},
                {"id": "block", "reference": "ref.png", "candidate": "cand.png", "expect": "FAIL",
                 "normalize": "128x72", "regions": "regions.json",
                 "thresholds": {"regions": {"definitions": [
                     {"name": "left", "rect": [0.0, 0.0, 0.5, 1.0]},
                     {"name": "right_top", "rect": [0.5, 0.0, 1.0, 0.5], "max_hard_fail_tiles": 1000},
                 ]}}},
                {"id": "expected_mismatch_probe", "reference": "ref.png", "candidate": "cand.png",
                 "expect": "PASS", "normalize": "128x72"},
            ],
        }
        mpath = os.path.join(self.tmp, "pairs.json")
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(manifest, f)
        summary, rc = imgdiff.run_batch(
            mpath, out, sets=["analysis.width=128", "analysis.height=72", "analysis.tile_size=4"]
        )
        self.assertEqual(rc, 1)
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["expectation_mismatches"], 1)
        by_id = {p["id"]: p for p in summary["pairs"]}
        self.assertTrue(by_id["ident"]["expectation_met"])
        self.assertTrue(by_id["block"]["expectation_met"])
        self.assertFalse(by_id["expected_mismatch_probe"]["expectation_met"])
        block_report = read_json(os.path.join(out, "block", "report.json"))
        regs = {r["name"]: r for r in block_report["regions"]}
        self.assertEqual(regs["right_top"]["verdict"], "PASS")
        # Manifest errors are ConfigError.
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump({"pairs": [{"id": "x", "reference": "ref.png"}]}, f)
        with self.assertRaises(imgdiff.ConfigError):
            imgdiff.run_batch(mpath, os.path.join(self.tmp, "bad_out"))


# ---------------------------------------------------------------------------
# 5. Full-resolution synthetic fixture matrix (1280x720, incl. 1080p pair)
# ---------------------------------------------------------------------------


class TestFixtureMatrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="dg_p52_matrix_")
        cls.manifest = make_fixtures.build_pair_set(cls.tmp, 1280, 720, include_resolution=True)
        cls.out = os.path.join(cls.tmp, "out")
        cls.summary, cls.rc = imgdiff.run_batch(cls.manifest, cls.out)
        cls.reports = {}
        for row in cls.summary["pairs"]:
            cls.reports[row["id"]] = read_json(os.path.join(cls.out, row["report"]))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_all_expectations_met(self):
        s = self.summary
        self.assertEqual(self.rc, 0)
        self.assertEqual(s["schema"], "dgps4.screenshot_batch/1")
        self.assertEqual(s["verdict"], "PASS")
        self.assertEqual(s["expectation_mismatches"], 0)
        self.assertEqual(s["total"], 19)
        self.assertEqual(s["passed"], 7)
        self.assertEqual(s["failed"], 12)

    def test_02_tolerance_fixtures_pass(self):
        for pid in [
            "identical", "noise_small", "blur_soft", "brightness_plus6",
            "strict_identical", "resolution_1080p", "resolution_720p_to_1080p_canvas",
        ]:
            rep = self.reports[pid]
            self.assertEqual(rep["verdict"], "PASS", pid)
            self.assertEqual(rep["failure_reasons"], [], pid)
            self.assertEqual(rep["metrics"]["hard_fail_tiles"], 0, pid)
            self.assertEqual(rep["metrics"]["failing_tiles"], 0, pid)
        ident = self.reports["identical"]["metrics"]
        self.assertEqual(ident["ssim_luma"], 1.0)
        self.assertEqual(ident["mae_rgb"], 0.0)
        self.assertIsNone(ident["psnr_db"])
        self.assertEqual(ident["changed_pixel_fraction"], 0.0)

    def test_03_failure_fixtures_detected_with_reasons(self):
        expectations = {
            "blur_strong": (["hard_tile_mismatches"], ["color_mismatch"]),
            "brightness_plus24": (["global_mae_above_tolerance", "hard_tile_mismatches"], ["color_mismatch"]),
            "missing_text": (["hard_tile_mismatches"], ["content_missing"]),
            "small_label_missing": (["hard_tile_mismatches"], ["content_missing"]),
            "wrong_text": (["hard_tile_mismatches"], ["wrong_structure"]),
            "wrong_digit_single": (["hard_tile_mismatches"], ["wrong_structure"]),
            "layout_shift_1px": (["hard_tile_mismatches"], ["wrong_structure", "structure_mismatch"]),
            "layout_shift": (["hard_tile_mismatches"], ["wrong_structure", "content_missing"]),
            "missing_element": (["hard_tile_mismatches"], ["content_missing", "wrong_structure"]),
            "background_changed": (["global_mae_above_tolerance", "hard_tile_mismatches"], ["color_mismatch"]),
            "different_screen": (["global_ssim_below_tolerance", "hard_tile_mismatches"],
                                 ["wrong_structure", "content_missing", "unexpected_content"]),
            "strict_blur_soft": (["global_ssim_below_tolerance", "hard_tile_mismatches"], ["color_mismatch"]),
        }
        for pid, (reasons, tile_reasons) in expectations.items():
            rep = self.reports[pid]
            self.assertEqual(rep["verdict"], "FAIL", pid)
            for rsn in reasons:
                self.assertIn(rsn, rep["failure_reasons"], "%s missing %s" % (pid, rsn))
            counts = rep["metrics"]["tile_reason_counts"]
            for tr in tile_reasons:
                self.assertGreater(counts[tr], 0, "%s expected tile reason %s" % (pid, tr))
            self.assertGreater(rep["metrics"]["hard_fail_tiles"], 0, pid)

    def test_04_region_localization(self):
        # layout_shift / layout_shift_1px use the 5 screen-specific regions.
        for pid in ("layout_shift", "layout_shift_1px"):
            regs = {r["name"]: r for r in self.reports[pid]["regions"]}
            self.assertEqual(regs["buttons"]["verdict"], "FAIL", pid)
            self.assertEqual(regs["buttons"]["failure_reasons"], ["hard_fail_tiles"], pid)
            self.assertEqual(regs["main_panel"]["verdict"], "FAIL", pid)
            for name in ("top_bar", "sidebar", "footer"):
                self.assertEqual(regs[name]["verdict"], "PASS", "%s %s" % (pid, name))
                self.assertEqual(regs[name]["failing_tiles"], 0, "%s %s" % (pid, name))
            self.assertEqual(regs["top_bar"]["canvas_pixel_bounds"], [0, 0, 1280, 64])
        regs = {r["name"]: r for r in self.reports["missing_element"]["regions"]}
        self.assertEqual(regs["buttons"]["verdict"], "FAIL")
        self.assertEqual(regs["sidebar"]["verdict"], "PASS")
        self.assertEqual(regs["top_bar"]["verdict"], "PASS")
        # missing_text uses the default 3x3 grid: only top-left cell fails.
        regs = {r["name"]: r for r in self.reports["missing_text"]["regions"]}
        self.assertEqual(len(regs), 9)
        failed = sorted(n for n, r in regs.items() if r["verdict"] == "FAIL")
        self.assertEqual(failed, ["r0c0"])
        # small_label_missing fails the right column cells it intersects.
        regs = {r["name"]: r for r in self.reports["small_label_missing"]["regions"]}
        failed = sorted(n for n, r in regs.items() if r["verdict"] == "FAIL")
        self.assertEqual(failed, ["r1c2", "r2c2"])
        # Global reason list carries only named region-threshold failures.
        self.assertFalse(any(r.startswith("region_") for r in self.reports["layout_shift"]["failure_reasons"]))

    def test_05_normalization_and_artifacts(self):
        rep = self.reports["resolution_1080p"]
        self.assertEqual(rep["normalization"]["canvas_width"], 1280)
        self.assertEqual(rep["normalization"]["canvas_height"], 720)
        self.assertEqual(rep["normalization"]["candidate"]["source_width"], 1920)
        self.assertEqual(rep["normalization"]["candidate"]["method"], "area-box")
        self.assertEqual(rep["normalization"]["candidate"]["target_width"], 1280)
        self.assertEqual(rep["inputs"]["reference"]["width"], 1280)
        self.assertEqual(rep["inputs"]["candidate"]["width"], 1920)
        rep2 = self.reports["resolution_720p_to_1080p_canvas"]
        self.assertEqual(rep2["normalization"]["canvas_width"], 1920)
        self.assertEqual(rep2["normalization"]["canvas_height"], 1080)
        self.assertEqual(rep2["normalization"]["candidate"]["method"], "bilinear")
        # Heatmap artifact: 1280x720 PNG; identical heatmap is pure black.
        hm_path = os.path.join(self.out, "identical", "heatmap.png")
        hw, hh, hrgb, hmeta = dgimage.decode_image(hm_path)
        self.assertEqual((hw, hh), (1280, 720))
        self.assertEqual(hmeta["format"], "png")
        self.assertEqual(set(hrgb), {0})
        # missing_text heatmap contains magenta hard-tile outlines.
        hm2 = os.path.join(self.out, "missing_text", "heatmap.png")
        _, _, hrgb2, _ = dgimage.decode_image(hm2)
        magenta = sum(1 for i in range(0, len(hrgb2), 3) if hrgb2[i] == 255 and hrgb2[i + 1] == 0 and hrgb2[i + 2] == 255)
        self.assertGreater(magenta, 0)

    def test_06_reports_portable_and_deterministic(self):
        rep = self.reports["identical"]
        self.assertEqual(rep["schema"], "dgps4.screenshot_diff/1")
        self.assertEqual(rep["inputs"]["reference"]["path"], "fixtures/identical_ref.png")
        self.assertEqual(rep["inputs"]["candidate"]["path"], "fixtures/identical_cand.png")
        self.assertEqual(rep["artifacts"]["report"]["path"], "identical/report.json")
        self.assertEqual(rep["artifacts"]["heatmap"]["path"], "identical/heatmap.png")
        self.assertEqual(rep["pair_id"], "identical")
        raw = read_text(os.path.join(self.out, "identical", "report.json"))
        self.assertNotIn(self.tmp.replace("\\", "/"), raw)
        self.assertNotIn(self.tmp, raw)
        # Re-run two pairs into a second directory: report JSON bytes must match.
        out2 = os.path.join(self.tmp, "out2")
        for pid in ("identical", "missing_text"):
            cfg = imgdiff.load_config("default")
            imgdiff.compare_files(
                os.path.join(self.tmp, "fixtures", pid + "_ref.png"),
                os.path.join(self.tmp, "fixtures", pid + "_cand.png"),
                cfg,
                out_dir=os.path.join(out2, pid),
                extra={"pair_id": pid, "notes": rep["notes"] if pid == "identical" else self.reports["missing_text"]["notes"]},
                input_base=self.tmp,
                artifact_base=out2,
            )
            a = read_bytes(os.path.join(self.out, pid, "report.json"))
            b = read_bytes(os.path.join(out2, pid, "report.json"))
            self.assertEqual(a, b, pid)
            ha = read_bytes(os.path.join(self.out, pid, "heatmap.png"))
            hb = read_bytes(os.path.join(out2, pid, "heatmap.png"))
            self.assertEqual(ha, hb, pid)
        # Batch summary itself is deterministic and path-free.
        s_bytes = read_bytes(os.path.join(self.out, "summary.json"))
        self.assertEqual(self.summary, json.loads(s_bytes.decode("utf-8")))
        self.assertNotIn(self.tmp.encode("utf-8"), s_bytes)


# ---------------------------------------------------------------------------
# 6. Aspect mismatch, normalize reference, CLI, batch errors
# ---------------------------------------------------------------------------


class TestCliAndAspect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dg_p52_cli_")
        self.w, self.h = 128, 72
        self.rgb_a = fill_block(solid_rgb(self.w, self.h, (20, 30, 40)), self.w, self.h, 10, 10, 50, 30, (200, 180, 60))
        self.rgb_b = fill_block(self.rgb_a, self.w, self.h, 70, 40, 100, 60, (250, 250, 250))
        self.a = os.path.join(self.tmp, "a.png")
        self.b = os.path.join(self.tmp, "b.png")
        self.c = os.path.join(self.tmp, "c.png")
        for p, rgb in ((self.a, self.rgb_a), (self.b, self.rgb_b), (self.c, self.rgb_a)):
            with open(p, "wb") as f:
                f.write(dgimage.encode_png(self.w, self.h, rgb))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_aspect_mismatch_contain_fit_and_fail(self):
        # 128x72 (16:9) reference vs 96x72 (4:3) candidate -> contain-fit + aspect_mismatch.
        cand = os.path.join(self.tmp, "cand43.png")
        with open(cand, "wb") as f:
            f.write(dgimage.encode_png(96, 72, solid_rgb(96, 72, (20, 30, 40))))
        cfg = imgdiff.load_config(
            "default",
            sets=["canvas.width=128", "canvas.height=72", "analysis.width=128",
                  "analysis.height=72", "analysis.tile_size=4"],
        )
        rep = imgdiff.compare_files(self.a, cand, cfg)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("aspect_mismatch", rep["failure_reasons"])
        self.assertTrue(rep["normalization"]["aspect_mismatch"])
        self.assertEqual(rep["normalization"]["candidate"]["method"], "contain-fit")
        self.assertEqual(rep["normalization"]["candidate"]["source_width"], 96)
        self.assertEqual(rep["normalization"]["reference"]["method"], "none")

    def test_normalize_reference_canvas(self):
        # Candidate 256x144 is downscaled to the 128x72 reference canvas.
        big = os.path.join(self.tmp, "big.png")
        # Exact 2x nearest replication of reference so area-downscale recovers it.
        rows = []
        for y in range(self.h):
            row = bytearray()
            for x in range(self.w):
                p = (y * self.w + x) * 3
                px = self.rgb_a[p:p + 3] * 2
                row += px
            rows.append(bytes(row))
            rows.append(bytes(row))
        with open(big, "wb") as f:
            f.write(dgimage.encode_png(256, 144, b"".join(rows)))
        cfg = imgdiff.load_config(
            "default",
            normalize="reference",
            sets=["analysis.width=128", "analysis.height=72", "analysis.tile_size=4"],
        )
        rep = imgdiff.compare_files(self.a, big, cfg)
        self.assertEqual(rep["normalization"]["canvas_width"], 128)
        self.assertEqual(rep["normalization"]["canvas_height"], 72)
        self.assertEqual(rep["normalization"]["mode"], "reference")
        self.assertEqual(rep["normalization"]["candidate"]["method"], "area-box")
        self.assertEqual(rep["verdict"], "PASS", rep["failure_reasons"])
        self.assertEqual(rep["metrics"]["mae_rgb"], 0.0)

    def test_cli_dump_config_and_info(self):
        p = run_cli("dump-config", "--profile", "strict", "--set", "verdict.max_mae_rgb=3.5", "--normalize", "reference")
        self.assertEqual(p.returncode, 0, p.stderr)
        cfg = json.loads(p.stdout)
        self.assertEqual(cfg["profile"], "strict")
        self.assertEqual(cfg["verdict"]["max_mae_rgb"], 3.5)
        self.assertEqual(cfg["canvas"]["normalize"], "reference")
        self.assertEqual(cfg["analysis"]["prefilter"], "none")
        p_bad = run_cli("dump-config", "--profile", "nope")
        self.assertEqual(p_bad.returncode, 2)
        p_info = run_cli("info", self.a)
        self.assertEqual(p_info.returncode, 0, p_info.stderr)
        info = json.loads(p_info.stdout)
        self.assertEqual((info["width"], info["height"]), (self.w, self.h))
        self.assertEqual(info["meta"]["format"], "png")
        self.assertEqual(len(info["sha256"]), 64)

    def test_cli_compare_exit_codes_and_artifacts(self):
        small = ["--set", "canvas.width=128", "--set", "canvas.height=72",
                 "--set", "analysis.width=128", "--set", "analysis.height=72", "--set", "analysis.tile_size=4"]
        # PASS -> exit 0; writes report + heatmap + deterministic JSON.
        out_ok = os.path.join(self.tmp, "ok")
        p = run_cli("compare", self.a, self.c, "--out", out_ok, "--json", *small)
        self.assertEqual(p.returncode, 0, p.stderr)
        rep = json.loads(p.stdout)
        self.assertEqual(rep["verdict"], "PASS")
        self.assertTrue(os.path.isfile(os.path.join(out_ok, "report.json")))
        self.assertTrue(os.path.isfile(os.path.join(out_ok, "heatmap.png")))
        self.assertEqual(rep, read_json(os.path.join(out_ok, "report.json")))
        # FAIL -> exit 1; failure reasons populated.
        out_bad = os.path.join(self.tmp, "bad")
        p2 = run_cli("compare", self.a, self.b, "--out", out_bad, *small)
        self.assertEqual(p2.returncode, 1, p2.stderr)
        self.assertIn("FAIL", p2.stdout)
        rep2 = read_json(os.path.join(out_bad, "report.json"))
        self.assertEqual(rep2["verdict"], "FAIL")
        self.assertTrue(rep2["failure_reasons"])
        # --no-heatmap + explicit --report/--heatmap paths.
        rp = os.path.join(self.tmp, "explicit", "r.json")
        p3 = run_cli("compare", self.a, self.c, "--report", rp, "--no-heatmap", *small)
        self.assertEqual(p3.returncode, 0, p3.stderr)
        self.assertTrue(os.path.isfile(rp))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "explicit", "heatmap.png")))
        # Error exit code 2: missing file, unsupported file, bad normalize.
        self.assertEqual(run_cli("compare", os.path.join(self.tmp, "nope.png"), self.a).returncode, 2)
        junk = os.path.join(self.tmp, "junk.png")
        with open(junk, "wb") as f:
            f.write(b"not an image at all")
        self.assertEqual(run_cli("compare", junk, self.a).returncode, 2)
        self.assertEqual(run_cli("compare", self.a, self.c, "--normalize", "bogus", *small).returncode, 2)

    def test_cli_batch_summary_and_exit_codes(self):
        small_sets = ["--set", "analysis.width=128", "--set", "analysis.height=72", "--set", "analysis.tile_size=4"]
        manifest = {
            "pairs": [
                {"id": "same", "reference": "a.png", "candidate": "c.png", "expect": "PASS", "normalize": "128x72"},
                {"id": "diff", "reference": "a.png", "candidate": "b.png", "expect": "FAIL", "normalize": "128x72"},
            ]
        }
        mpath = os.path.join(self.tmp, "pairs.json")
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(manifest, f)
        out = os.path.join(self.tmp, "bout")
        p = run_cli("batch", mpath, "--out", out, "--json", *small_sets)
        self.assertEqual(p.returncode, 0, p.stderr)
        summary = json.loads(p.stdout)
        self.assertEqual(summary["verdict"], "PASS")
        self.assertEqual((summary["total"], summary["passed"], summary["failed"], summary["expectation_mismatches"]), (2, 1, 1, 0))
        self.assertEqual(summary, read_json(os.path.join(out, "summary.json")))
        # Flip an expectation -> exit 1 + expectation mismatch recorded.
        manifest["pairs"][0]["expect"] = "FAIL"
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(manifest, f)
        out2 = os.path.join(self.tmp, "bout2")
        p2 = run_cli("batch", mpath, "--out", out2, *small_sets)
        self.assertEqual(p2.returncode, 1, p2.stderr)
        s2 = read_json(os.path.join(out2, "summary.json"))
        self.assertEqual(s2["verdict"], "FAIL")
        self.assertEqual(s2["expectation_mismatches"], 1)
        by_id = {r["id"]: r for r in s2["pairs"]}
        self.assertFalse(by_id["same"]["expectation_met"])
        self.assertEqual(by_id["same"]["verdict"], "PASS")
        # Bad manifest -> exit 2.
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump({"nope": []}, f)
        self.assertEqual(run_cli("batch", mpath, "--out", out2, *small_sets).returncode, 2)


# ---------------------------------------------------------------------------
# 7. Fixture generator determinism + optional external cross-checks
# ---------------------------------------------------------------------------


class TestFixtureGenerator(unittest.TestCase):
    def test_small_fixture_set_deterministic(self):
        tmp = tempfile.mkdtemp(prefix="dg_p52_gen_")
        try:
            m1 = make_fixtures.build_pair_set(os.path.join(tmp, "one"), 320, 180, include_resolution=False)
            m2 = make_fixtures.build_pair_set(os.path.join(tmp, "two"), 320, 180, include_resolution=False)
            b1 = read_bytes(m1)
            b2 = read_bytes(m2)
            self.assertEqual(b1, b2)
            manifest = json.loads(b1.decode("utf-8"))
            self.assertEqual(manifest["schema"], "dgps4.screenshot_pairs/1")
            self.assertEqual(manifest["canvas"], "320x180")
            ids = [p["id"] for p in manifest["pairs"]]
            self.assertIn("identical", ids)
            self.assertIn("layout_shift", ids)
            self.assertIn("strict_blur_soft", ids)
            self.assertEqual(len(ids), 17)
            for p in manifest["pairs"]:
                self.assertIn(p["expect"], ("PASS", "FAIL"))
                self.assertTrue(os.path.isfile(os.path.join(tmp, "one", p["reference"])))
                self.assertTrue(os.path.isfile(os.path.join(tmp, "one", p["candidate"])))
                self.assertTrue(p["reference"].startswith("fixtures/"))
            for pid in ("layout_shift", "missing_element"):
                self.assertTrue(os.path.isfile(os.path.join(tmp, "one", "regions", pid + ".json")))
            # Same pixels produce identical PNG bytes in both output dirs.
            for p in manifest["pairs"]:
                a = read_bytes(os.path.join(tmp, "one", p["reference"]))
                b = read_bytes(os.path.join(tmp, "two", p["reference"]))
                self.assertEqual(a, b)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @unittest.skipUnless(shutil.which("magick"), "ImageMagick not installed")
    def test_magick_crosscheck_png_variants(self):
        tmp = tempfile.mkdtemp(prefix="dg_p52_magick_")
        try:
            w, h = 24, 16
            colors = [(10, 20, 30), (240, 120, 30), (20, 200, 90), (90, 90, 240), (250, 250, 250), (5, 5, 5)]
            rgb = bytearray(w * h * 3)
            for y in range(h):
                for x in range(w):
                    c = colors[(x // 4 + y // 4) % len(colors)]
                    p = (y * w + x) * 3
                    rgb[p:p + 3] = bytes(c)
            rgb = bytes(rgb)
            src = os.path.join(tmp, "src.png")
            with open(src, "wb") as f:
                f.write(dgimage.encode_png(w, h, rgb))

            def magick(*args):
                return subprocess.run(["magick"] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

            ident = magick("identify", "-format", "%w %h", src)
            self.assertEqual(ident.returncode, 0, ident.stderr)
            self.assertEqual(ident.stdout.strip(), "%d %d" % (w, h))
            # Opaque RGBA PNG written by ImageMagick.
            rgba = os.path.join(tmp, "rgba.png")
            r = magick(src, "-alpha", "set", "PNG32:" + rgba)
            self.assertEqual(r.returncode, 0, r.stderr)
            dw, dh, out, meta = dgimage.decode_image(rgba)
            self.assertEqual((dw, dh), (w, h))
            self.assertEqual(out, rgb)
            self.assertIn(meta["source_color_type"], (2, 6))
            # Palette PNG written by ImageMagick.
            pal = os.path.join(tmp, "pal.png")
            r = magick(src, "-colors", "8", "-define", "png:color-type=3", "PNG8:" + pal)
            if r.returncode != 0:
                self.skipTest("magick palette conversion failed: " + r.stderr)
            dw, dh, out_p, meta_p = dgimage.decode_image(pal)
            self.assertEqual((dw, dh), (w, h))
            self.assertEqual(out_p, rgb)
            self.assertEqual(meta_p["source_color_type"], 3)
            # BMP and PPM written by ImageMagick.
            bmp = os.path.join(tmp, "x.bmp")
            r = magick(src, "BMP3:" + bmp)
            self.assertEqual(r.returncode, 0, r.stderr)
            _, _, out_b, meta_b = dgimage.decode_image(bmp)
            self.assertEqual(out_b, rgb)
            self.assertEqual(meta_b["format"], "bmp")
            ppm = os.path.join(tmp, "x.ppm")
            r = magick(src, ppm)
            self.assertEqual(r.returncode, 0, r.stderr)
            _, _, out_ppm, meta_ppm = dgimage.decode_image(ppm)
            self.assertEqual(out_ppm, rgb)
            self.assertEqual(meta_ppm["format"], "ppm")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_jpeg_requires_pillow_or_decodes(self):
        try:
            import PIL  # noqa: F401
            has_pil = True
        except ImportError:
            has_pil = False
        # Minimal JPEG magic only: enough to trigger the JPEG branch.
        fake = b"\xff\xd8\xff\xe0" + b"\x00" * 16
        if not has_pil:
            with self.assertRaises(dgimage.ImageError) as ctx:
                dgimage.decode_image_bytes(fake)
            self.assertIn("Pillow", str(ctx.exception))
        else:
            with self.assertRaises(Exception):
                dgimage.decode_image_bytes(fake)


if __name__ == "__main__":
    unittest.main(verbosity=2)
