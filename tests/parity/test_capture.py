#!/usr/bin/env python3
"""Tests for tools/parity/capture.py (stdlib unittest, no third-party deps).

Run from the repo root:
  python tests/parity/test_capture.py -v

The GDI capture tests run on Windows only.  They exercise the bitmap readback
path with a synthetic FillRect draw function so they are independent of any
visible/desktop window (works in a non-interactive service window station and
in interactive CI agents).  A live window/desktop capture smoke test is
attempted opportunistically and skipped when the agent runs in a service
window station (no interactive desktop).
"""

import argparse
import ctypes
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PARITY_DIR = os.path.join(REPO, "tools", "parity")
if PARITY_DIR not in sys.path:
    sys.path.insert(0, PARITY_DIR)

import capture  # noqa: E402
import dgimage  # noqa: E402


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_png(path, w, h, rgb):
    with open(path, "wb") as f:
        f.write(dgimage.encode_png(w, h, rgb))


def solid_rgb(w, h, color):
    return bytes(color) * (w * h)


def run_capture(*args):
    return subprocess.run(
        [sys.executable, os.path.join(PARITY_DIR, "capture.py")] + list(args),
        cwd=REPO,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


class TestNormalizeCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dg_p52_cap_")
        self.w, self.h = 320, 180
        # Two-tone image: left half dark blue, right half orange.
        rgb = bytearray(solid_rgb(self.w, self.h, (16, 32, 64)))
        for y in range(self.h):
            p = (y * self.w + 160) * 3
            rgb[p:p + 160 * 3] = bytes((224, 128, 48)) * 160
        self.rgb = bytes(rgb)
        self.png = os.path.join(self.tmp, "src.png")
        write_png(self.png, self.w, self.h, self.rgb)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_normalize_png_to_720p(self):
        out = os.path.join(self.tmp, "sub", "norm.png")
        p = run_capture("normalize", "--in", self.png, "--out", out, "--size", "1280x720")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("normalized 320x180 (png) -> 1280x720 (resize)", p.stdout)
        w, h, rgb, meta = dgimage.decode_image(out)
        self.assertEqual((w, h), (1280, 720))
        # Downsample/upsample of flat regions preserves colour exactly.
        for x, exp in ((100, (16, 32, 64)), (1200, (224, 128, 48))):
            px = tuple(rgb[(360 * w + x) * 3:(360 * w + x) * 3 + 3])
            self.assertEqual(px, exp, "x=%d" % x)
        self.assertEqual(meta["format"], "png")

    def test_normalize_bmp_and_ppm_inputs(self):
        # BMP 24-bit 160x90 upscaled to the 320x180 test canvas.
        bw, bh = 160, 90
        rgb = solid_rgb(bw, bh, (10, 20, 30))
        stride = ((bw * 3 + 3) // 4) * 4
        body = bytearray()
        for _ in range(bh):
            row = bytearray()
            for _x in range(bw):
                row += bytes([30, 20, 10])  # BGR
            row += b"\x00" * (stride - len(row))
            body += row
        bmp = (
            b"BM" + (54 + len(body)).to_bytes(4, "little") + b"\x00\x00\x00\x00" + (54).to_bytes(4, "little")
            + (40).to_bytes(4, "little") + bw.to_bytes(4, "little", signed=True) + bh.to_bytes(4, "little", signed=True)
            + (1).to_bytes(2, "little") + (24).to_bytes(2, "little") + (0).to_bytes(4, "little")
            + len(body).to_bytes(4, "little") + (0).to_bytes(4, "little") * 4
            + bytes(body)
        )
        bmp_path = os.path.join(self.tmp, "src.bmp")
        with open(bmp_path, "wb") as f:
            f.write(bmp)
        out_bmp = os.path.join(self.tmp, "from_bmp.png")
        p = run_capture("normalize", "--in", bmp_path, "--out", out_bmp, "--size", "320x180")
        self.assertEqual(p.returncode, 0, p.stderr)
        w, h, out_rgb, _ = dgimage.decode_image(out_bmp)
        self.assertEqual((w, h), (320, 180))
        self.assertEqual(tuple(out_rgb[0:3]), (10, 20, 30))
        # PPM P6 320x180 -> 1280x720.
        ppm = b"P6\n320 180\n255\n" + self.rgb
        ppm_path = os.path.join(self.tmp, "src.ppm")
        with open(ppm_path, "wb") as f:
            f.write(ppm)
        out_ppm = os.path.join(self.tmp, "from_ppm.png")
        p2 = run_capture("normalize", "--in", ppm_path, "--out", out_ppm, "--size", "1280x720")
        self.assertEqual(p2.returncode, 0, p2.stderr)
        w2, h2, _, _ = dgimage.decode_image(out_ppm)
        self.assertEqual((w2, h2), (1280, 720))

    def test_normalize_same_size_is_passthrough(self):
        out = os.path.join(self.tmp, "same.png")
        p = run_capture("normalize", "--in", self.png, "--out", out, "--size", "320x180")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("(none)", p.stdout)
        w, h, rgb, _ = dgimage.decode_image(out)
        self.assertEqual((w, h), (320, 180))
        self.assertEqual(rgb, self.rgb)

    def test_normalize_aspect_mismatch_and_fit_contain(self):
        sq = os.path.join(self.tmp, "square.png")
        write_png(sq, 90, 90, solid_rgb(90, 90, (200, 50, 25)))
        out = os.path.join(self.tmp, "sq_out.png")
        p = run_capture("normalize", "--in", sq, "--out", out, "--size", "1280x720")
        self.assertEqual(p.returncode, 2)
        self.assertIn("aspect mismatch", p.stderr)
        self.assertFalse(os.path.exists(out))
        # --fit-contain: 90x90 into 1280x720 -> 720x720 centred, 280px black bars.
        p2 = run_capture("normalize", "--in", sq, "--out", out, "--size", "1280x720", "--fit-contain")
        self.assertEqual(p2.returncode, 0, p2.stderr)
        self.assertIn("(contain-fit)", p2.stdout)
        w, h, rgb, _ = dgimage.decode_image(out)
        self.assertEqual((w, h), (1280, 720))
        self.assertEqual(tuple(rgb[(360 * w + 10) * 3:(360 * w + 10) * 3 + 3]), (0, 0, 0))
        self.assertEqual(tuple(rgb[(360 * w + 640) * 3:(360 * w + 640) * 3 + 3]), (200, 50, 25))
        self.assertEqual(tuple(rgb[(360 * w + 1269) * 3:(360 * w + 1269) * 3 + 3]), (0, 0, 0))

    def test_normalize_errors(self):
        out = os.path.join(self.tmp, "bad.png")
        self.assertEqual(run_capture("normalize", "--in", os.path.join(self.tmp, "missing.png"), "--out", out).returncode, 2)
        self.assertEqual(run_capture("normalize", "--in", self.png, "--out", out, "--size", "720p").returncode, 2)
        self.assertEqual(run_capture("normalize", "--in", self.png, "--out", out, "--size", "axb").returncode, 2)
        self.assertEqual(run_capture("normalize", "--in", self.png, "--out", out, "--size", "0x720").returncode, 2)
        junk = os.path.join(self.tmp, "junk.png")
        with open(junk, "wb") as f:
            f.write(b"not an image")
        self.assertEqual(run_capture("normalize", "--in", junk, "--out", out).returncode, 2)
        # No subcommand prints help and fails.
        self.assertEqual(run_capture().returncode, 2)


class TestHwndHelpers(unittest.TestCase):
    def test_hwnd_int(self):
        self.assertEqual(capture._hwnd_int(0x1234), 0x1234)
        self.assertEqual(capture._hwnd_int("0x1234"), 0x1234)
        self.assertEqual(capture._hwnd_int("4660"), 4660)


@unittest.skipUnless(capture.IS_WINDOWS, "GDI capture tests require Windows")
class TestWindowsGdi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dg_p52_gdi_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_hdc_bitmap_fillrect_bgr_conversion(self):
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        user32.FillRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        user32.FillRect.restype = ctypes.c_int
        gdi32.CreateSolidBrush.argtypes = [ctypes.c_uint32]
        gdi32.CreateSolidBrush.restype = ctypes.c_void_p
        gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
        gdi32.DeleteObject.restype = ctypes.c_int

        w, h = 7, 5  # odd width exercises DIB stride padding ((7*3+3)//4*4 = 24)
        # COLORREF is 0x00BBGGRR; FillRect with (R=16,G=32,B=48).
        brush = gdi32.CreateSolidBrush((48 << 16) | (32 << 8) | 16)
        self.assertTrue(brush)
        try:
            def draw(hdc, dw, dh):
                rect = (ctypes.c_long * 4)(0, 0, dw, dh)
                return bool(user32.FillRect(hdc, ctypes.byref(rect), brush))

            rgb = capture._capture_hdc_bitmap(draw, w, h)
        finally:
            gdi32.DeleteObject(brush)
        self.assertEqual(len(rgb), w * h * 3)
        for i in range(w * h):
            self.assertEqual(tuple(rgb[i * 3:i * 3 + 3]), (16, 32, 48), "pixel %d" % i)

    def test_hdc_bitmap_two_colors_and_failure_propagation(self):
        gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.FillRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        user32.FillRect.restype = ctypes.c_int
        gdi32.CreateSolidBrush.argtypes = [ctypes.c_uint32]
        gdi32.CreateSolidBrush.restype = ctypes.c_void_p
        gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
        gdi32.DeleteObject.restype = ctypes.c_int
        b_red = gdi32.CreateSolidBrush((224 << 16) | (176 << 8) | 64)  # RGB(64,176,224) -> ref 224, G 176, R 64
        b_grn = gdi32.CreateSolidBrush((40 << 16) | (200 << 8) | 90)   # RGB(90,200,40)
        try:
            def draw(hdc, dw, dh):
                left = (ctypes.c_long * 4)(0, 0, dw // 2, dh)
                right = (ctypes.c_long * 4)(dw // 2, 0, dw, dh)
                return bool(user32.FillRect(hdc, ctypes.byref(left), b_grn)
                            and user32.FillRect(hdc, ctypes.byref(right), b_red))

            w, h = 8, 4
            rgb = capture._capture_hdc_bitmap(draw, w, h)
            self.assertEqual(tuple(rgb[0:3]), (90, 200, 40))
            self.assertEqual(tuple(rgb[7 * 3:7 * 3 + 3]), (64, 176, 224))
            # draw_fn returning False must raise RuntimeError (and still free GDI objects).
            with self.assertRaises(RuntimeError):
                capture._capture_hdc_bitmap(lambda hdc, dw, dh: False, 4, 4)
        finally:
            gdi32.DeleteObject(b_red)
            gdi32.DeleteObject(b_grn)

    def test_write_capture_sidecar(self):
        out = os.path.join(self.tmp, "cap", "frame.png")
        w, h = 12, 6
        rgb = bytes((i * 7) & 255 for i in range(w * h * 3))
        meta = {"kind": "unit-test", "method": "synthetic", "notes": ["a"]}
        png = capture._write_capture(out, w, h, rgb, meta, True)
        self.assertEqual(read_bytes(out), png)
        side = read_json(out + ".json")
        self.assertEqual(side["schema"], "dgps4.capture/1")
        self.assertEqual(side["kind"], "unit-test")
        self.assertEqual(side["image"]["width"], w)
        self.assertEqual(side["image"]["height"], h)
        self.assertEqual(side["image"]["bytes"], len(png))
        self.assertEqual(len(side["image"]["sha256"]), 64)
        self.assertEqual(len(side["image"]["rgb_sha256"]), 64)
        self.assertTrue(side["image"]["path"].endswith("cap/frame.png"))
        dw, dh, dec, _ = dgimage.decode_image(out)
        self.assertEqual((dw, dh), (w, h))
        self.assertEqual(dec, rgb)
        # Deterministic PNG bytes for identical pixels.
        png2 = capture._write_capture(out, w, h, rgb, meta, True)
        self.assertEqual(png, png2)
        # --no-meta variant writes no sidecar.
        out2 = os.path.join(self.tmp, "cap2", "frame.png")
        capture._write_capture(out2, w, h, rgb, meta, False)
        self.assertTrue(os.path.isfile(out2))
        self.assertFalse(os.path.exists(out2 + ".json"))

    def test_list_cli_returns_json(self):
        p = run_capture("list", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        wins = json.loads(p.stdout)
        self.assertIsInstance(wins, list)
        for w in wins:
            self.assertIn("hwnd", w)
            self.assertTrue(str(w["hwnd"]).startswith("0x"))
            self.assertEqual(len(w["client_size"]), 2)
            self.assertEqual(len(w["window_rect"]), 4)
        p2 = run_capture("list", "--filter", "zzz-no-such-window-title-zzz", "--json")
        self.assertEqual(p2.returncode, 0, p2.stderr)
        self.assertEqual(json.loads(p2.stdout), [])

    def test_window_selector_errors(self):
        out = os.path.join(self.tmp, "win.png")
        p = run_capture("window", "--out", out)
        self.assertEqual(p.returncode, 2)
        self.assertIn("give --hwnd, --pid or --title-substr", p.stderr)
        p2 = run_capture("window", "--title-substr", "zzz-no-such-window-title-zzz", "--out", out)
        self.assertEqual(p2.returncode, 2)
        self.assertIn("no visible window matched", p2.stderr)
        self.assertFalse(os.path.exists(out))
        p3 = run_capture("window", "--hwnd", "0x7FFFFFFF", "--out", out)
        self.assertEqual(p3.returncode, 2)
        p4 = run_capture("window", "--hwnd", "not-a-handle", "--out", out)
        self.assertEqual(p4.returncode, 2)
        p5 = run_capture("window", "--title-substr", "x", "--resize-client", "bad", "--out", out)
        self.assertEqual(p5.returncode, 2)

    def test_desktop_cli_region_validation(self):
        out = os.path.join(self.tmp, "desk.png")
        self.assertEqual(run_capture("desktop", "--out", out, "--region", "nope").returncode, 2)
        self.assertEqual(run_capture("desktop", "--out", out, "--region", "0,0,0,10").returncode, 2)
        # In an interactive session this captures 16x16; in a service window
        # station BitBlt is denied and capture.py exits 2 cleanly.
        p = run_capture("desktop", "--out", out, "--region", "0,0,16,16")
        if p.returncode == 0:
            w, h, rgb, _ = dgimage.decode_image(out)
            self.assertEqual((w, h), (16, 16))
            self.assertEqual(len(rgb), 16 * 16 * 3)
            meta = read_json(out + ".json")
            self.assertEqual(meta["method"], "desktop-BitBlt")
            self.assertEqual(meta["schema"], "dgps4.capture/1")
        else:
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
            self.assertIn("error", p.stderr)

    def test_interactive_window_probe_if_available(self):
        """If an interactive desktop is present, verify a real window capture.

        Creates a tiny Tk window in a helper subprocess?  PrintWindow blocks
        until the target pumps messages, so we instead rely on the live
        capture in the p52 verification log for interactive sessions and only
        assert here that a non-interactive station reports cleanly.
        """
        wins = capture.list_windows()
        if not wins:
            # Service window station: no visible windows, nothing to capture.
            self.assertEqual(wins, [])
            out = os.path.join(self.tmp, "none.png")
            p = run_capture("window", "--title-substr", "zzz-none-zzz", "--out", out)
            self.assertEqual(p.returncode, 2)
        else:
            # Interactive desktop: every listed window must be capturable via
            # its own handle or report a structured error, never a crash.
            first = wins[0]
            out = os.path.join(self.tmp, "first.png")
            p = run_capture("window", "--hwnd", first["hwnd"], "--out", out)
            if p.returncode == 0:
                w, h, rgb, _ = dgimage.decode_image(out)
                self.assertGreater(w, 0)
                self.assertGreater(h, 0)
                meta = read_json(out + ".json")
                self.assertEqual(meta["window"]["hwnd"], first["hwnd"])
                self.assertIn("method", meta)
            else:
                self.assertEqual(p.returncode, 2, p.stdout + p.stderr)


class TestNonWindowsBehaviour(unittest.TestCase):
    def test_non_windows_paths_clean_exit(self):
        old = capture.IS_WINDOWS
        capture.IS_WINDOWS = False
        try:
            rc = capture.cmd_list(argparse.Namespace(filter=None, json=False))
            self.assertEqual(rc, 2)
            rc2 = capture.cmd_window(argparse.Namespace(
                title_substr="x", pid=None, hwnd=None, out="x.png", full_window=False,
                resize_client=None, expect_size=None, no_meta=False, json=False,
            ))
            self.assertEqual(rc2, 2)
            rc3 = capture.cmd_desktop(argparse.Namespace(out="x.png", region=None, no_meta=False, json=False))
            self.assertEqual(rc3, 2)
        finally:
            capture.IS_WINDOWS = old


if __name__ == "__main__":
    unittest.main(verbosity=2)
