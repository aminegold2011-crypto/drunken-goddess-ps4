#!/usr/bin/env python3
"""Screenshot capture helper for the DGPS4 parity harness.

Subcommands:
  list       enumerate visible top-level windows (title, class, pid, rects)
  window     capture a window's client area (or full window) to PNG using GDI
             PrintWindow (works for off-screen / D3D11 WARP windows) with a
             desktop-BitBlt fallback
  desktop    capture the whole desktop or a rectangular region to PNG
  normalize  decode PNG/BMP/PPM (JPEG with optional Pillow), resample to
             1280x720 / 1920x1080 / WxH and write a deterministic PNG

Windows capture uses only ctypes + user32/gdi32; no third-party packages.
On non-Windows hosts the GDI subcommands exit with code 2; ``normalize`` works
everywhere.

Capture protocol (see docs/parity/screenshot_diff.md):
  - original game frames (p02/p49): window client area 1280x720 or 1920x1080
    under D3D11 WARP (``-d3d11 -AllowSoftwareRendering``)
  - host port frames (p18/p69): renderer framebuffer PNG dump at 1280x720 or
    1920x1080 (preferred), or a desktop/window capture of the host window
  - PS4 frames (p22/p23/p24): PS4 Share PNG/JPEG pulled from
    ``/user/av_contents/photo/...`` (see scripts/ps4/device/ps4_ftp.py) or an
    HDMI capture, normalised with ``capture.py normalize`` / ``imgdiff.py``
"""

import argparse
import ctypes
import datetime
import hashlib
import json
import os
import sys
from ctypes import wintypes
from typing import Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import dgimage  # noqa: E402

CAPTURE_SCHEMA = "dgps4.capture/1"

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

    ULONG_PTR = ctypes.c_size_t

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD),
            ("biWidth", wintypes.LONG),
            ("biHeight", wintypes.LONG),
            ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD),
            ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD),
            ("biXPelsPerMeter", wintypes.LONG),
            ("biYPelsPerMeter", wintypes.LONG),
            ("biClrUsed", wintypes.DWORD),
            ("biClrImportant", wintypes.DWORD),
        ]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]

    class RECT(ctypes.Structure):
        _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG), ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

    class POINT(ctypes.Structure):
        _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
    user32.GetClientRect.restype = wintypes.BOOL
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(POINT)]
    user32.ClientToScreen.restype = wintypes.BOOL
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.ReleaseDC.restype = ctypes.c_int
    user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
    user32.PrintWindow.restype = wintypes.BOOL
    user32.SetProcessDPIAware.restype = wintypes.BOOL
    user32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT
    ]
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.IsWindow.argtypes = [wintypes.HWND]
    user32.IsWindow.restype = wintypes.BOOL

    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteObject.restype = wintypes.BOOL
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.DeleteDC.restype = wintypes.BOOL
    gdi32.BitBlt.argtypes = [
        wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
    ]
    gdi32.BitBlt.restype = wintypes.BOOL
    gdi32.GetDIBits.argtypes = [
        wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
        ctypes.c_void_p, ctypes.POINTER(BITMAPINFO), wintypes.UINT,
    ]
    gdi32.GetDIBits.restype = ctypes.c_int

    PW_CLIENTONLY = 0x00000001
    PW_RENDERFULLCONTENT = 0x00000002
    SRCCOPY = 0x00CC0020
    CAPTUREBLT = 0x40000000
    SWP_NOSIZE = 0x0001
    SWP_NOMOVE = 0x0002
    SWP_NOZORDER = 0x0004
    SWP_NOACTIVATE = 0x0010


def _enable_dpi_awareness() -> str:
    if not IS_WINDOWS:
        return "non-windows"
    try:
        # PROCESS_PER_MONITOR_DPI_AWARE = 2 (Windows 8.1+)
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return "per-monitor"
    except Exception:
        try:
            user32.SetProcessDPIAware()
            return "system"
        except Exception:
            return "unaware"


if IS_WINDOWS:
    def _window_text(hwnd: int) -> str:
        n = user32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(n + 2)
        user32.GetWindowTextW(hwnd, buf, n + 2)
        return buf.value

    def _class_name(hwnd: int) -> str:
        buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, buf, 256)
        return buf.value

    def _window_pid(hwnd: int) -> int:
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)

    def _window_rect(hwnd: int) -> Tuple[int, int, int, int]:
        r = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        return int(r.left), int(r.top), int(r.right), int(r.bottom)

    def _client_rect(hwnd: int) -> Tuple[int, int, int, int]:
        r = RECT()
        user32.GetClientRect(hwnd, ctypes.byref(r))
        return int(r.left), int(r.top), int(r.right), int(r.bottom)

    def _client_origin(hwnd: int) -> Tuple[int, int]:
        p = POINT(0, 0)
        user32.ClientToScreen(hwnd, ctypes.byref(p))
        return int(p.x), int(p.y)

    def list_windows() -> List[Dict[str, object]]:
        out: List[Dict[str, object]] = []

        def cb(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True
            title = _window_text(hwnd)
            if not title:
                return True
            wr = _window_rect(hwnd)
            cr = _client_rect(hwnd)
            co = _client_origin(hwnd)
            out.append({
                "hwnd": "0x%X" % int(hwnd),
                "title": title,
                "class": _class_name(hwnd),
                "pid": _window_pid(hwnd),
                "window_rect": list(wr),
                "client_size": [cr[2] - cr[0], cr[3] - cr[1]],
                "client_origin": list(co),
            })
            return True

        user32.EnumWindows(WNDENUMPROC(cb), 0)
        return out

    def find_window(title_substr: Optional[str], pid: Optional[int], hwnd_spec: Optional[str]) -> Dict[str, object]:
        if hwnd_spec:
            hwnd = int(hwnd_spec, 0)
            if not user32.IsWindow(hwnd):
                raise RuntimeError("HWND %s is not a window" % hwnd_spec)
            title = _window_text(hwnd)
            wr = _window_rect(hwnd)
            cr = _client_rect(hwnd)
            co = _client_origin(hwnd)
            return {
                "hwnd": hwnd,
                "title": title,
                "class": _class_name(hwnd),
                "pid": _window_pid(hwnd),
                "window_rect": list(wr),
                "client_size": [cr[2] - cr[0], cr[3] - cr[1]],
                "client_origin": list(co),
            }
        if not title_substr and pid is None:
            raise RuntimeError("give --hwnd, --pid or --title-substr")
        matches: List[Dict[str, object]] = []
        for w in list_windows():
            if pid is not None and w["pid"] != pid:
                continue
            if title_substr and title_substr.lower() not in str(w["title"]).lower():
                continue
            matches.append(w)
        if not matches:
            raise RuntimeError("no visible window matched the selector")
        # Prefer largest client area when multiple windows match.
        matches.sort(key=lambda w: int(w["client_size"][0]) * int(w["client_size"][1]), reverse=True)
        return matches[0]

    def _dib_to_rgb(hdc: int, hbmp: int, width: int, height: int) -> bytes:
        bi = BITMAPINFO()
        bi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bi.bmiHeader.biWidth = width
        bi.bmiHeader.biHeight = -height  # top-down DIB
        bi.bmiHeader.biPlanes = 1
        bi.bmiHeader.biBitCount = 24
        bi.bmiHeader.biCompression = 0  # BI_RGB
        stride = ((width * 3 + 3) // 4) * 4
        buf = ctypes.create_string_buffer(stride * height)
        got = gdi32.GetDIBits(hdc, hbmp, 0, height, ctypes.cast(buf, ctypes.c_void_p), ctypes.byref(bi), 0)
        if got != height:
            raise RuntimeError("GetDIBits returned %d rows, expected %d" % (got, height))
        raw = buf.raw
        out = bytearray(width * height * 3)
        for y in range(height):
            row = raw[y * stride:y * stride + width * 3]
            base = y * width * 3
            # BGR -> RGB
            out[base:base + width * 3:3] = row[2::3]
            out[base + 1:base + width * 3:3] = row[1::3]
            out[base + 2:base + width * 3:3] = row[0::3]
        return bytes(out)

    def _capture_hdc_bitmap(draw_fn, width: int, height: int) -> bytes:
        screen_dc = user32.GetDC(0)
        if not screen_dc:
            raise RuntimeError("GetDC(0) failed")
        mem_dc = gdi32.CreateCompatibleDC(screen_dc)
        bmp = gdi32.CreateCompatibleBitmap(screen_dc, width, height)
        old = gdi32.SelectObject(mem_dc, bmp)
        try:
            ok = draw_fn(mem_dc, width, height)
            if not ok:
                raise RuntimeError("GDI draw call failed (err=%d)" % ctypes.get_last_error())
            return _dib_to_rgb(mem_dc, bmp, width, height)
        finally:
            gdi32.SelectObject(mem_dc, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(0, screen_dc)

    def _capture_window_rgb(
        info: Dict[str, object], client_only: bool, resize_client: Optional[Tuple[int, int]]
    ) -> Tuple[int, int, bytes, str, List[str]]:
        notes: List[str] = []
        hwnd = _hwnd_int(info["hwnd"])
        if resize_client:
            wr0 = _window_rect(hwnd)
            cr0 = _client_rect(hwnd)
            nonclient_w = (wr0[2] - wr0[0]) - (cr0[2] - cr0[0])
            nonclient_h = (wr0[3] - wr0[1]) - (cr0[3] - cr0[1])
            tw = resize_client[0] + nonclient_w
            th = resize_client[1] + nonclient_h
            if not user32.SetWindowPos(hwnd, 0, 0, 0, tw, th, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE):
                notes.append("SetWindowPos failed (err=%d)" % ctypes.get_last_error())
            else:
                notes.append("resized window to client %dx%d" % resize_client)
        wr = _window_rect(hwnd)
        ww = wr[2] - wr[0]
        wh = wr[3] - wr[1]
        if ww <= 0 or wh <= 0:
            raise RuntimeError("window has empty rect %r" % (wr,))
        cr = _client_rect(hwnd)
        cw = cr[2] - cr[0]
        ch = cr[3] - cr[1]
        co = _client_origin(hwnd)
        crop_x = co[0] - wr[0]
        crop_y = co[1] - wr[1]
        method = ""
        full_rgb: Optional[bytes] = None
        # 1) PrintWindow with PW_RENDERFULLCONTENT (captures D3D content even if occluded).
        for flags in (PW_RENDERFULLCONTENT, 0):
            try:
                rgb = _capture_hdc_bitmap(
                    lambda hdc, _w, _h, hwnd=hwnd, flags=flags: user32.PrintWindow(hwnd, hdc, flags),
                    ww,
                    wh,
                )
            except RuntimeError as exc:
                notes.append("PrintWindow(flags=%d) failed: %s" % (flags, exc))
                continue
            if rgb.count(0) == len(rgb):
                notes.append("PrintWindow(flags=%d) returned all-black bitmap" % flags)
                continue
            full_rgb = rgb
            method = "PrintWindow(flags=%d)" % flags
            break
        # 2) Desktop BitBlt fallback.
        if full_rgb is None:
            screen_w = user32.GetSystemMetrics(0)
            screen_h = user32.GetSystemMetrics(1)
            if wr[0] >= 0 and wr[1] >= 0 and wr[2] <= screen_w and wr[3] <= screen_h:
                def _bitblt(hdc: int, _w: int, _h: int) -> bool:
                    src_dc = user32.GetDC(0)
                    try:
                        return bool(gdi32.BitBlt(hdc, 0, 0, ww, wh, src_dc, wr[0], wr[1], SRCCOPY | CAPTUREBLT))
                    finally:
                        user32.ReleaseDC(0, src_dc)

                try:
                    rgb = _capture_hdc_bitmap(_bitblt, ww, wh)
                    full_rgb = rgb
                    method = "desktop-BitBlt"
                    notes.append("used desktop BitBlt fallback")
                except RuntimeError as exc:
                    notes.append("desktop BitBlt failed: %s" % exc)
            else:
                notes.append("window extends beyond %dx%d desktop; BitBlt fallback skipped" % (screen_w, screen_h))
        if full_rgb is None:
            raise RuntimeError("unable to capture window: " + "; ".join(notes))
        if client_only:
            if crop_x < 0 or crop_y < 0 or crop_x + cw > ww or crop_y + ch > wh:
                notes.append("client crop %d,%d %dx%d outside window %dx%d; returning full window" % (crop_x, crop_y, cw, ch, ww, wh))
                return ww, wh, full_rgb, method, notes
            out = bytearray(cw * ch * 3)
            for y in range(ch):
                src = ((crop_y + y) * ww + crop_x) * 3
                out[y * cw * 3:(y + 1) * cw * 3] = full_rgb[src:src + cw * 3]
            return cw, ch, bytes(out), method, notes
        return ww, wh, full_rgb, method, notes

    def _capture_desktop_rgb(region: Optional[Tuple[int, int, int, int]]) -> Tuple[int, int, bytes, str, List[str]]:
        if region is None:
            sw = user32.GetSystemMetrics(0)
            sh = user32.GetSystemMetrics(1)
            x, y, w, h = 0, 0, sw, sh
        else:
            x, y, w, h = region
        notes = ["desktop region %d,%d %dx%d" % (x, y, w, h)]

        def draw(hdc: int, _w: int, _h: int) -> bool:
            src = user32.GetDC(0)
            try:
                return bool(gdi32.BitBlt(hdc, 0, 0, w, h, src, x, y, SRCCOPY | CAPTUREBLT))
            finally:
                user32.ReleaseDC(0, src)

        rgb = _capture_hdc_bitmap(draw, w, h)
        return w, h, rgb, "desktop-BitBlt", notes


def _hwnd_int(value: object) -> int:
    if isinstance(value, int):
        return value
    return int(str(value), 0)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cmd_list(args: argparse.Namespace) -> int:
    if not IS_WINDOWS:
        print("capture.py: window listing requires Windows", file=sys.stderr)
        return 2
    wins = list_windows()
    if args.filter:
        f = args.filter.lower()
        wins = [w for w in wins if f in str(w["title"]).lower() or f in str(w["class"]).lower()]
    if args.json:
        print(json.dumps(wins, indent=2, sort_keys=True))
    else:
        for w in wins:
            print("%-10s pid=%-6d client=%-10s %-28s %s" % (
                w["hwnd"], w["pid"], "%dx%d" % tuple(w["client_size"]), w["class"], w["title"],
            ))
    return 0


def _write_capture(out_path: str, width: int, height: int, rgb: bytes, meta: Dict[str, object], write_meta: bool) -> bytes:
    png = dgimage.encode_png(width, height, rgb)
    parent = os.path.dirname(os.path.abspath(out_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(png)
    meta = dict(meta)
    meta["schema"] = CAPTURE_SCHEMA
    meta["image"] = {
        "path": out_path.replace("\\", "/"),
        "width": width,
        "height": height,
        "bytes": len(png),
        "sha256": _sha256_bytes(png),
        "rgb_sha256": _sha256_bytes(rgb),
    }
    if write_meta:
        meta_path = out_path + ".json"
        with open(meta_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(meta, f, indent=2, sort_keys=True)
            f.write("\n")
    return png


def cmd_window(args: argparse.Namespace) -> int:
    if not IS_WINDOWS:
        print("capture.py: window capture requires Windows", file=sys.stderr)
        return 2
    dpi_mode = _enable_dpi_awareness()
    try:
        info = find_window(args.title_substr, args.pid, args.hwnd)
        resize = None
        if args.resize_client:
            wa, ha = args.resize_client.lower().split("x", 1)
            resize = (int(wa), int(ha))
        w, h, rgb, method, notes = _capture_window_rgb(info, not args.full_window, resize)
        if args.expect_size:
            ew, eh = args.expect_size.lower().split("x", 1)
            if (w, h) != (int(ew), int(eh)):
                print(
                    "capture.py: captured %dx%d but --expect-size %s" % (w, h, args.expect_size),
                    file=sys.stderr,
                )
                return 1
        info_after = dict(info)
        hwnd_int = _hwnd_int(info["hwnd"])
        info_after["hwnd"] = "0x%X" % hwnd_int
        info_after["window_rect_after"] = list(_window_rect(hwnd_int))
        info_after["client_size_after"] = list(_client_size(hwnd_int))
        meta = {
            "kind": "window",
            "platform": sys.platform,
            "dpi_awareness": dpi_mode,
            "method": method,
            "notes": notes,
            "window": info_after,
            "full_window": bool(args.full_window),
            "captured_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        png = _write_capture(args.out, w, h, rgb, meta, not args.no_meta)
        if args.json:
            print(json.dumps(meta, indent=2, sort_keys=True))
        else:
            print("captured %dx%d from hwnd=%s title=%r method=%s -> %s (%d bytes sha256=%s)" % (
                w, h, info_after["hwnd"], info["title"], method, args.out, len(png), _sha256_bytes(png),
            ))
        return 0
    except (RuntimeError, ValueError) as exc:
        print("capture.py: error: %s" % exc, file=sys.stderr)
        return 2


def _client_size(hwnd: int) -> Tuple[int, int]:
    cr = _client_rect(hwnd)
    return cr[2] - cr[0], cr[3] - cr[1]


def cmd_desktop(args: argparse.Namespace) -> int:
    if not IS_WINDOWS:
        print("capture.py: desktop capture requires Windows", file=sys.stderr)
        return 2
    dpi_mode = _enable_dpi_awareness()
    region = None
    if args.region:
        try:
            parts = [int(p) for p in args.region.replace("x", ",").split(",")]
        except ValueError:
            parts = []
        if len(parts) != 4 or parts[2] <= 0 or parts[3] <= 0:
            print("capture.py: --region expects x,y,w,h with positive w,h", file=sys.stderr)
            return 2
        region = (parts[0], parts[1], parts[2], parts[3])
    try:
        w, h, rgb, method, notes = _capture_desktop_rgb(region)
        meta = {
            "kind": "desktop",
            "platform": sys.platform,
            "dpi_awareness": dpi_mode,
            "method": method,
            "notes": notes,
            "screen_size": [user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)],
            "captured_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        png = _write_capture(args.out, w, h, rgb, meta, not args.no_meta)
        if args.json:
            print(json.dumps(meta, indent=2, sort_keys=True))
        else:
            print("captured desktop %dx%d -> %s (%d bytes sha256=%s)" % (
                w, h, args.out, len(png), _sha256_bytes(png),
            ))
        return 0
    except (RuntimeError, ValueError) as exc:
        print("capture.py: error: %s" % exc, file=sys.stderr)
        return 2


def cmd_normalize(args: argparse.Namespace) -> int:
    spec = args.size.lower()
    if "x" not in spec:
        print("capture.py: --size expects WxH (e.g. 1280x720)", file=sys.stderr)
        return 2
    ws, hs = spec.split("x", 1)
    try:
        dw, dh = int(ws), int(hs)
    except ValueError:
        print("capture.py: --size expects WxH (e.g. 1280x720)", file=sys.stderr)
        return 2
    if dw <= 0 or dh <= 0 or dw > 16384 or dh > 16384:
        print("capture.py: --size dimensions must be in 1..16384", file=sys.stderr)
        return 2
    try:
        w, h, rgb, meta = dgimage.decode_image(args.input, (0, 0, 0))
    except (dgimage.ImageError, OSError) as exc:
        print("capture.py: error: %s" % exc, file=sys.stderr)
        return 2
    rel = abs((w / float(h)) - (dw / float(dh))) / (dw / float(dh))
    if rel > 0.01 and not args.fit_contain:
        print(
            "capture.py: error: aspect mismatch %.4f%% (source %dx%d -> %dx%d); pass --fit-contain to letterbox"
            % (rel * 100.0, w, h, dw, dh),
            file=sys.stderr,
        )
        return 2
    if rel > 0.01:
        out = dgimage.fit_contain(rgb, w, h, dw, dh, (0, 0, 0))
        method = "contain-fit"
    else:
        out = dgimage.resize_rgb(rgb, w, h, dw, dh)
        method = "resize" if (w != dw or h != dh) else "none"
    png = dgimage.encode_png(dw, dh, out)
    parent = os.path.dirname(os.path.abspath(args.output))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(args.output, "wb") as f:
        f.write(png)
    print("normalized %dx%d (%s) -> %dx%d (%s) -> %s (%d bytes sha256=%s)" % (
        w, h, meta["format"], dw, dh, method, args.output, len(png), _sha256_bytes(png),
    ))
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="DGPS4 parity screenshot capture helper.")
    sub = ap.add_subparsers(dest="command")

    p_list = sub.add_parser("list", help="list visible top-level windows")
    p_list.add_argument("--filter", default=None, help="case-insensitive title/class substring filter")
    p_list.add_argument("--json", action="store_true")

    p_win = sub.add_parser("window", help="capture a window to PNG")
    p_win.add_argument("--title-substr", default=None)
    p_win.add_argument("--pid", type=int, default=None)
    p_win.add_argument("--hwnd", default=None, help="window handle (hex or decimal)")
    p_win.add_argument("--out", required=True, help="output PNG path")
    p_win.add_argument("--full-window", action="store_true", help="include title bar/borders")
    p_win.add_argument("--resize-client", default=None, metavar="WxH", help="resize client area before capture")
    p_win.add_argument("--expect-size", default=None, metavar="WxH", help="fail if captured size differs")
    p_win.add_argument("--no-meta", action="store_true", help="do not write OUT.json sidecar")
    p_win.add_argument("--json", action="store_true")

    p_desk = sub.add_parser("desktop", help="capture the desktop or a region to PNG")
    p_desk.add_argument("--out", required=True)
    p_desk.add_argument("--region", default=None, metavar="x,y,w,h")
    p_desk.add_argument("--no-meta", action="store_true")
    p_desk.add_argument("--json", action="store_true")

    p_norm = sub.add_parser("normalize", help="resample an image to a parity canvas size")
    p_norm.add_argument("--in", dest="input", required=True)
    p_norm.add_argument("--out", dest="output", required=True)
    p_norm.add_argument("--size", default="1280x720", help="target WxH (1280x720 or 1920x1080)")
    p_norm.add_argument("--fit-contain", action="store_true", help="letterbox aspect-mismatched input")

    args = ap.parse_args(argv)
    if not args.command:
        ap.print_help()
        return 2
    if args.command == "list":
        return cmd_list(args)
    if args.command == "window":
        return cmd_window(args)
    if args.command == "desktop":
        return cmd_desktop(args)
    if args.command == "normalize":
        return cmd_normalize(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
