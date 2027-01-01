#!/usr/bin/env python3
"""Deterministic reference-capture agent for the original Windows build (p02).

Runs inside an interactive Windows desktop session (on the fleet runner that is
session 2 / console, owned by runneradmin). It launches the ORIGINAL shipping
executable with the D3D11 WARP software adapter, drives a JSON plan with real
keyboard/mouse input (SendInput, PostMessage fallback), captures the game's
client area from the desktop DC, encodes PNGs (<= 1 MiB), and writes a JSONL
trace usable by the p14 golden parity harness.

Only Python stdlib + Win32 ctypes are used (no third-party packages).

Trace schema: schema/trace.schema.json. See docs/rev/capture.md for the full
command/evidence record. Nothing in this script fabricates a game state: every
screenshot is a real BitBlt of the live game client area, every input is logged
with its Win32 event parameters, and state labels are scenario annotations.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import datetime
import hashlib
import json
import os
import platform
import re
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

# ---------------------------------------------------------------------------
# Win32 bindings
# ---------------------------------------------------------------------------
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
user32.EnumWindows.restype = wt.BOOL
user32.IsWindow.argtypes = [wt.HWND]
user32.IsWindow.restype = wt.BOOL
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsWindowVisible.restype = wt.BOOL
user32.IsIconic.argtypes = [wt.HWND]
user32.IsIconic.restype = wt.BOOL
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetWindowRect.restype = wt.BOOL
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetClientRect.restype = wt.BOOL
user32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
user32.ClientToScreen.restype = wt.BOOL
user32.GetForegroundWindow.restype = wt.HWND
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.SetForegroundWindow.restype = wt.BOOL
user32.BringWindowToTop.argtypes = [wt.HWND]
user32.BringWindowToTop.restype = wt.BOOL
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.ShowWindow.restype = wt.BOOL
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
user32.SetWindowPos.restype = wt.BOOL
user32.AttachThreadInput.argtypes = [wt.DWORD, wt.DWORD, wt.BOOL]
user32.AttachThreadInput.restype = wt.BOOL
user32.SwitchToThisWindow.argtypes = [wt.HWND, wt.BOOL]
user32.SwitchToThisWindow.restype = None
user32.GetDC.argtypes = [wt.HWND]
user32.GetDC.restype = wt.HDC
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.SendInput.argtypes = [wt.UINT, ctypes.c_void_p, ctypes.c_int]
user32.SendInput.restype = wt.UINT
user32.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
user32.MapVirtualKeyW.restype = wt.UINT
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.PostMessageW.restype = wt.BOOL
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = wt.BOOL
user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
user32.GetCursorPos.restype = wt.BOOL
user32.SetProcessDPIAware.restype = wt.BOOL

gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.BitBlt.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
gdi32.BitBlt.restype = wt.BOOL
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteObject.restype = wt.BOOL
gdi32.DeleteDC.argtypes = [wt.HDC]
gdi32.DeleteDC.restype = wt.BOOL

kernel32.GetCurrentThreadId.restype = wt.DWORD

SW_SHOW = 5
SW_MINIMIZE = 6
SW_RESTORE = 9
HWND_TOPMOST = wt.HWND(-1)
HWND_NOTOPMOST = wt.HWND(-2)
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040
SRCCOPY = 0x00CC0020
BI_RGB = 0
DIB_RGB_COLORS = 0
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDEDKEY = 0x0001
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
MAPVK_VK_TO_VSC = 0


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
    ]


gdi32.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p,
                            ctypes.POINTER(BITMAPINFOHEADER), wt.UINT]
gdi32.GetDIBits.restype = ctypes.c_int

# key name -> (virtual-key, extended)
KEYS = {
    "ENTER": (0x0D, False), "RETURN": (0x0D, False), "ESC": (0x1B, False), "ESCAPE": (0x1B, False),
    "SPACE": (0x20, False), "TAB": (0x09, False), "BACKSPACE": (0x08, False),
    "UP": (0x26, True), "DOWN": (0x28, True), "LEFT": (0x25, True), "RIGHT": (0x27, True),
    "DELETE": (0x2E, True), "HOME": (0x24, True), "END": (0x23, True),
    "PAGEUP": (0x21, True), "PAGEDOWN": (0x22, True),
    "SHIFT": (0x10, False), "CTRL": (0x11, False), "ALT": (0x12, False),
    "W": (0x57, False), "A": (0x41, False), "S": (0x53, False), "D": (0x44, False),
    "Q": (0x51, False), "E": (0x45, False), "O": (0x4F, False), "I": (0x49, False),
    "M": (0x4D, False), "F": (0x46, False), "R": (0x52, False), "X": (0x58, False),
    "Z": (0x5A, False), "C": (0x43, False), "V": (0x56, False), "B": (0x42, False),
    "1": (0x31, False), "2": (0x32, False), "3": (0x33, False), "4": (0x34, False),
    "5": (0x35, False), "6": (0x36, False), "7": (0x37, False), "8": (0x38, False),
    "9": (0x39, False), "0": (0x30, False),
    "F1": (0x70, False), "F2": (0x71, False), "F3": (0x72, False), "F4": (0x73, False),
    "F5": (0x74, False), "F10": (0x79, False), "F11": (0x7A, False), "F12": (0x7B, False),
}
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    KEYS[_c] = (ord(_c), False)
for _d in "0123456789":
    KEYS[_d] = (ord(_d), False)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# PNG encoding / resampling
# ---------------------------------------------------------------------------
def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def encode_png_rgb(rgb: bytes, w: int, h: int, level: int = 6) -> bytes:
    stride = w * 3
    raw = bytearray()
    # filter 0 rows (fast, deterministic; UI screens compress well)
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) +
            _png_chunk(b"IDAT", zlib.compress(bytes(raw), level)) + _png_chunk(b"IEND", b""))


def bgra_to_rgb(bgra: bytes, w: int, h: int) -> bytes:
    rgb = bytearray(w * h * 3)
    for y in range(h):
        s = y * w * 4
        d = y * w * 3
        row = bgra[s:s + w * 4]
        rgb[d:d + w * 3:3] = row[2::4]
        rgb[d + 1:d + w * 3:3] = row[1::4]
        rgb[d + 2:d + w * 3:3] = row[0::4]
    return bytes(rgb)


def downscale_rgb(rgb: bytes, w: int, h: int, scale: float) -> tuple[bytes, int, int]:
    nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    out = bytearray(nw * nh * 3)
    for y in range(nh):
        sy0 = min(h - 1, int(y / scale))
        sy1 = max(sy0 + 1, min(h, int((y + 1) / scale)))
        for x in range(nw):
            sx0 = min(w - 1, int(x / scale))
            sx1 = max(sx0 + 1, min(w, int((x + 1) / scale)))
            r = g = b = n = 0
            for sy in range(sy0, sy1):
                base = (sy * w + sx0) * 3
                for sx in range(sx0, sx1):
                    r += rgb[base]
                    g += rgb[base + 1]
                    b += rgb[base + 2]
                    base += 3
                    n += 1
            o = (y * nw + x) * 3
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
    return bytes(out), nw, nh


def encode_png_with_limit(rgb: bytes, w: int, h: int, max_bytes: int = 1048576) -> tuple[bytes, int, int, float]:
    """Encode PNG; if larger than max_bytes, box-downscale until it fits."""
    for scale in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4):
        if scale == 1.0:
            r, cw, ch = rgb, w, h
        else:
            r, cw, ch = downscale_rgb(rgb, w, h, scale)
        png = encode_png_rgb(r, cw, ch)
        if len(png) <= max_bytes:
            return png, cw, ch, scale
    raise RuntimeError(f"unable to encode PNG under {max_bytes} bytes")


# ---------------------------------------------------------------------------
# Frame statistics / diffing
# ---------------------------------------------------------------------------
def frame_stats(bgra: bytes, w: int, h: int) -> dict:
    # sample every 2nd pixel in x and y for speed
    n = 0
    total = 0
    lit = 0
    sumsq = 0.0
    step = 2
    for y in range(0, h, step):
        base = y * w * 4
        for x in range(0, w, step):
            o = base + x * 4
            b, g, r = bgra[o], bgra[o + 1], bgra[o + 2]
            luma = (77 * r + 150 * g + 29 * b) >> 8
            total += luma
            sumsq += luma * luma
            if luma > 24:
                lit += 1
            n += 1
    mean = total / n
    var = max(0.0, sumsq / n - mean * mean)
    return {
        "mean_luma": round(mean, 3),
        "std_luma": round(var ** 0.5, 3),
        "lit_ratio": round(lit / n, 5),
        "sample_step": step,
    }


def frame_signature(bgra: bytes, w: int, h: int, step: int = 4) -> list[int]:
    sig = []
    for y in range(0, h, step):
        base = y * w * 4
        for x in range(0, w, step):
            o = base + x * 4
            sig.append((77 * bgra[o + 2] + 150 * bgra[o + 1] + 29 * bgra[o]) >> 8)
    return sig


def sig_diff(a: list[int], b: list[int]) -> float:
    if not a or not b or len(a) != len(b):
        return 1.0
    s = 0
    for x, y in zip(a, b):
        d = x - y
        s += d if d >= 0 else -d
    return s / (len(a) * 255.0)


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
class CaptureAgent:
    def __init__(self, out_dir: str, exe: str, game_args: str, plan: list[dict],
                 max_shot_bytes: int = 1048576, input_mode: str = "auto",
                 poll_interval: float = 1.0):
        self.out = Path(out_dir)
        self.shots = self.out / "shots"
        self.shots.mkdir(parents=True, exist_ok=True)
        self.exe = exe
        self.game_args = game_args
        self.plan = plan
        self.max_shot_bytes = max_shot_bytes
        self.input_mode = input_mode
        self.poll_interval = poll_interval
        self.trace_path = self.out / "trace.jsonl"
        self.trace_fp = open(self.trace_path, "a", encoding="utf-8")
        self.seq = 0
        self.shot_seq = 0
        self.proc: subprocess.Popen | None = None
        self.hwnd: int | None = None
        self.last_sig: list[int] | None = None
        self.signatures: dict[str, list[int]] = {}
        self.t0 = time.time()
        self.started_utc = utc_now()
        self.screens = {"width": 0, "height": 0}

    # -- trace ------------------------------------------------------------
    def rec(self, rtype: str, **fields) -> dict:
        self.seq += 1
        r = {"schema": "dgps4.capture_trace/1", "seq": self.seq, "ts_utc": utc_now(),
             "t_ms": int(round((time.time() - self.t0) * 1000)), "type": rtype}
        r.update(fields)
        self.trace_fp.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + "\n")
        self.trace_fp.flush()
        os.fsync(self.trace_fp.fileno())
        return r

    def log(self, msg: str) -> None:
        line = f"[{utc_now()}] {msg}"
        print(line, flush=True)
        with open(self.out / "agent.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")

    # -- window helpers ---------------------------------------------------
    def _enum_windows(self):
        res = []

        def cb(hwnd, lparam):
            pid = wt.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            tl = user32.GetWindowTextLengthW(hwnd)
            title = ctypes.create_unicode_buffer(tl + 2)
            if tl:
                user32.GetWindowTextW(hwnd, title, tl + 1)
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            rect = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            res.append({"hwnd": int(hwnd or 0), "pid": pid.value, "title": title.value,
                        "class": cls.value, "visible": bool(user32.IsWindowVisible(hwnd)),
                        "rect": [rect.left, rect.top, rect.right, rect.bottom]})
            return True

        user32.EnumWindows(WNDENUMPROC(cb), 0)
        return res

    def find_window(self, pid: int | None = None) -> dict | None:
        pid = pid or (self.proc.pid if self.proc else None)
        cands = []
        for w in self._enum_windows():
            if w["pid"] != pid or not w["visible"]:
                continue
            if w["class"] == "UnrealWindow" or w["title"] in ("PUKEY GODDESS SHOT TRICK", "Drunken Goddess Reflux"):
                cands.append(w)
        if not cands:
            return None
        # prefer largest client area / non-empty title
        cands.sort(key=lambda w: (w["title"] != "", w["rect"][2] - w["rect"][0]), reverse=True)
        return cands[0]

    def window_info(self, hwnd: int) -> dict:
        title = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, title, 512)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        wr = wt.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(wr))
        cr = wt.RECT()
        user32.GetClientRect(hwnd, ctypes.byref(cr))
        pt = wt.POINT(0, 0)
        user32.ClientToScreen(hwnd, ctypes.byref(pt))
        return {
            "hwnd": int(hwnd), "title": title.value, "class": cls.value,
            "window_rect": [wr.left, wr.top, wr.right, wr.bottom],
            "client_size": [cr.right - cr.left, cr.bottom - cr.top],
            "client_origin": [pt.x, pt.y],
            "iconic": bool(user32.IsIconic(hwnd)),
        }

    def ensure_window(self, timeout: float = 120.0) -> dict:
        if self.hwnd:
            if user32.IsWindow(self.hwnd):
                return self.window_info(self.hwnd)
            self.hwnd = None
        deadline = time.time() + timeout
        last_log = 0.0
        while time.time() < deadline:
            w = self.find_window()
            if w:
                self.hwnd = w["hwnd"]
                info = self.window_info(self.hwnd)
                self.rec("window_found", **info)
                self.log(f"window found hwnd=0x{self.hwnd:X} title={info['title']!r} client={info['client_size']} origin={info['client_origin']}")
                return info
            if time.time() > last_log:
                alive = self.proc is not None and self.proc.poll() is None
                self.log(f"waiting for game window... alive={alive} rc={None if self.proc is None else self.proc.poll()}")
                last_log = time.time() + 5.0
            time.sleep(0.25)
        raise TimeoutError("game window not found within timeout")

    def position_window(self) -> dict:
        self.ensure_window()
        hwnd = self.hwnd
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
        user32.ShowWindow(hwnd, SW_SHOW)
        # Topmost at outer (0,0); keep the current size, client 960x540 fits 1024x768.
        ok = user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOSIZE | SWP_SHOWWINDOW)
        time.sleep(0.25)
        info = self.window_info(hwnd)
        self.rec("window_positioned", ok=bool(ok), **info)
        return info

    def focus_window(self) -> bool:
        self.ensure_window()
        hwnd = self.hwnd
        fg = user32.GetForegroundWindow()
        if fg == hwnd:
            return True
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        attached = False
        if fg_tid and fg_tid != cur_tid:
            attached = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
        # Minimize+restore is the reliable foreground unlock for a background
        # process in an interactive session without user input.
        user32.ShowWindow(hwnd, SW_MINIMIZE)
        time.sleep(0.1)
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        try:
            user32.SwitchToThisWindow(hwnd, True)
        except Exception:
            pass
        if attached:
            user32.AttachThreadInput(cur_tid, fg_tid, False)
        time.sleep(0.2)
        fg2 = user32.GetForegroundWindow()
        ok = (fg2 == hwnd)
        if not ok:
            # alt-key unlock trick
            self._send_key_raw(*KEYS["ALT"], hold_ms=40)
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.2)
            fg2 = user32.GetForegroundWindow()
            ok = (fg2 == hwnd)
        self.rec("focus", hwnd=int(hwnd), foreground_before=int(fg or 0), foreground_after=int(fg2 or 0), ok=ok)
        return ok

    # -- capture ----------------------------------------------------------
    def grab_client(self) -> tuple[bytes, int, int, list[int]]:
        info = self.window_info(self.hwnd)
        w, h = info["client_size"]
        x0, y0 = info["client_origin"]
        if w <= 0 or h <= 0:
            raise RuntimeError(f"invalid client size {w}x{h}")
        sw = user32.GetSystemMetrics(0)
        sh = user32.GetSystemMetrics(1)
        if x0 < 0 or y0 < 0 or x0 + w > sw or y0 + h > sh:
            # clamp capture to screen for safety (records clamped size)
            raise RuntimeError(f"client rect {x0},{y0} {w}x{h} outside screen {sw}x{sh}")
        hdc = user32.GetDC(0)
        if not hdc:
            raise OSError("GetDC(0) failed")
        mem = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        old = gdi32.SelectObject(mem, bmp)
        try:
            if not gdi32.BitBlt(mem, 0, 0, w, h, hdc, x0, y0, SRCCOPY):
                raise OSError(f"BitBlt failed err={ctypes.get_last_error()}")
            bi = BITMAPINFOHEADER()
            bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bi.biWidth = w
            bi.biHeight = -h
            bi.biPlanes = 1
            bi.biBitCount = 32
            bi.biCompression = BI_RGB
            buf = ctypes.create_string_buffer(w * h * 4)
            got = gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), DIB_RGB_COLORS)
            if got != h:
                raise OSError(f"GetDIBits returned {got} rows (expected {h})")
            bgra = buf.raw
        finally:
            gdi32.SelectObject(mem, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem)
            user32.ReleaseDC(0, hdc)
        sig = frame_signature(bgra, w, h)
        self.last_sig = sig
        return bgra, w, h, sig

    def grab_fullscreen(self) -> tuple[bytes, int, int, list[int]]:
        w = user32.GetSystemMetrics(0)
        h = user32.GetSystemMetrics(1)
        hdc = user32.GetDC(0)
        mem = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        old = gdi32.SelectObject(mem, bmp)
        try:
            gdi32.BitBlt(mem, 0, 0, w, h, hdc, 0, 0, SRCCOPY)
            bi = BITMAPINFOHEADER()
            bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bi.biWidth = w
            bi.biHeight = -h
            bi.biPlanes = 1
            bi.biBitCount = 32
            bi.biCompression = BI_RGB
            buf = ctypes.create_string_buffer(w * h * 4)
            gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), DIB_RGB_COLORS)
            bgra = buf.raw
        finally:
            gdi32.SelectObject(mem, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem)
            user32.ReleaseDC(0, hdc)
        return bgra, w, h, frame_signature(bgra, w, h)

    def _save_shot(self, tag: str, bgra: bytes, w: int, h: int, state: str | None = None,
                   note: str | None = None, extra: dict | None = None) -> dict:
        rgb = bgra_to_rgb(bgra, w, h)
        png, cw, ch, scale = encode_png_with_limit(rgb, w, h, self.max_shot_bytes)
        self.shot_seq += 1
        safe_tag = re.sub(r"[^A-Za-z0-9_.-]+", "_", tag)[:64]
        fname = f"{self.shot_seq:03d}_{safe_tag}.png"
        fpath = self.shots / fname
        fpath.write_bytes(png)
        stats = frame_stats(bgra, w, h)
        rec = {
            "tag": tag, "file": f"shots/{fname}", "png_sha256": sha256_bytes(png), "png_bytes": len(png),
            "width": cw, "height": ch, "scale": scale, "source_width": w, "source_height": h,
            "frame_sha256": sha256_bytes(bgra), "stats": stats,
        }
        if state is not None:
            rec["state"] = state
        if note:
            rec["note"] = note
        if extra:
            rec.update(extra)
        self.rec("screenshot", **rec)
        self.log(f"shot {fname} {cw}x{ch} {len(png)}B sha256={rec['png_sha256'][:16]} stats={stats}" + (f" state={state}" if state else ""))
        return rec

    # -- input ------------------------------------------------------------
    def _send_input(self, inp: INPUT) -> None:
        n = user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        if n != 1:
            raise OSError(f"SendInput failed err={ctypes.get_last_error()}")

    def _send_key_raw(self, vk: int, extended: bool, hold_ms: int = 80) -> None:
        scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
        flags = KEYEVENTF_EXTENDEDKEY if extended else 0
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
        self._send_input(inp)
        time.sleep(max(0.01, hold_ms / 1000.0))
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)
        self._send_input(inp)

    def _post_key_raw(self, vk: int, extended: bool, hold_ms: int = 80) -> None:
        scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
        ext = (1 << 24) if extended else 0
        lp_down = 1 | (scan << 16) | ext
        lp_up = 1 | (scan << 16) | ext | (1 << 30) | (1 << 31)
        user32.PostMessageW(self.hwnd, WM_KEYDOWN, vk, lp_down)
        time.sleep(max(0.01, hold_ms / 1000.0))
        user32.PostMessageW(self.hwnd, WM_KEYUP, vk, lp_up)

    def do_key(self, key: str, hold_ms: int = 100, wait_ms: int = 0, mode: str | None = None) -> None:
        name = key.upper()
        if name not in KEYS:
            raise ValueError(f"unknown key {key!r}")
        vk, extended = KEYS[name]
        mode = mode or self.input_mode
        if mode == "auto":
            focused = self.focus_window()
            mode = "sendinput" if focused else "postmessage"
        scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
        if mode in ("sendinput", "both"):
            self._send_key_raw(vk, extended, hold_ms)
        if mode in ("postmessage", "both"):
            self._post_key_raw(vk, extended, hold_ms)
        self.rec("input", action="key", key=name, vk=vk, scan=scan, extended=extended,
                 hold_ms=hold_ms, mode=mode, wait_ms=wait_ms, hwnd=int(self.hwnd or 0))
        self.log(f"key {name} vk=0x{vk:02X} mode={mode} hold={hold_ms}ms")
        if wait_ms:
            time.sleep(wait_ms / 1000.0)

    def do_mouse(self, x: int, y: int, button: str = "none", wait_ms: int = 0, mode: str | None = None) -> None:
        info = self.window_info(self.hwnd)
        ox, oy = info["client_origin"]
        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        ax = int(round((ox + x) * 65535 / max(1, sw - 1)))
        ay = int(round((oy + y) * 65535 / max(1, sh - 1)))
        mode = mode or self.input_mode
        if mode == "auto":
            mode = "sendinput" if self.focus_window() else "postmessage"
        if mode == "sendinput":
            user32.SetCursorPos(ox + x, oy + y)
            mv = INPUT(type=INPUT_MOUSE)
            mv.u.mi = MOUSEINPUT(dx=ax, dy=ay, mouseData=0, dwFlags=MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, time=0, dwExtraInfo=0)
            self._send_input(mv)
            time.sleep(0.05)
            if button == "left":
                for flag in (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP):
                    mi = INPUT(type=INPUT_MOUSE)
                    mi.u.mi = MOUSEINPUT(dx=ax, dy=ay, mouseData=0, dwFlags=flag, time=0, dwExtraInfo=0)
                    self._send_input(mi)
                    time.sleep(0.04)
            elif button == "right":
                for flag in (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP):
                    mi = INPUT(type=INPUT_MOUSE)
                    mi.u.mi = MOUSEINPUT(dx=ax, dy=ay, mouseData=0, dwFlags=flag, time=0, dwExtraInfo=0)
                    self._send_input(mi)
                    time.sleep(0.04)
        self.rec("input", action="mouse", x=x, y=y, screen_x=ox + x, screen_y=oy + y, button=button,
                 mode=mode, wait_ms=wait_ms, hwnd=int(self.hwnd or 0))
        self.log(f"mouse client=({x},{y}) screen=({ox + x},{oy + y}) button={button} mode={mode}")
        if wait_ms:
            time.sleep(wait_ms / 1000.0)

    # -- waits ------------------------------------------------------------
    def wait_stable(self, timeout: float = 120.0, interval: float = 1.5, lit_min: float = 0.0,
                    stable_for: float = 3.0, diff_eps: float = 0.0015, save_progress: bool = False) -> dict:
        start = time.time()
        last = None
        stable_since = None
        polls = 0
        while time.time() - start < timeout:
            if self.proc is not None and self.proc.poll() is not None:
                raise RuntimeError(f"game exited rc={self.proc.returncode} while waiting for stable render")
            w = self.find_window()
            if not w:
                time.sleep(0.5)
                continue
            self.hwnd = w["hwnd"]
            bgra, cw, ch, sig = self.grab_client()
            stats = frame_stats(bgra, cw, ch)
            diff = 1.0 if last is None else sig_diff(last, sig)
            polls += 1
            self.rec("poll", op="wait_stable", poll=polls, diff=round(diff, 5), **stats)
            lit_ok = stats["lit_ratio"] >= lit_min
            stable = lit_ok and diff <= diff_eps
            if stable:
                if stable_since is None:
                    stable_since = time.time()
                if time.time() - stable_since >= stable_for:
                    self.rec("wait_done", op="wait_stable", polls=polls, elapsed_ms=int((time.time() - start) * 1000), **stats)
                    return stats
            else:
                stable_since = None
            if save_progress:
                self._save_shot(f"progress_{polls:02d}", bgra, cw, ch)
            last = sig
            time.sleep(interval)
        raise TimeoutError(f"wait_stable timeout after {timeout}s (last stats={stats if 'stats' in dir() else None})")

    def wait_change(self, timeout: float = 60.0, interval: float = 1.0, threshold: float = 0.003,
                    stable_for: float = 1.5, lit_min: float = 0.0, baseline: str = "last") -> dict:
        if baseline == "last":
            base = self.last_sig
        else:
            base = self.signatures.get(baseline)
        if base is None:
            base = self.last_sig
        if base is None:
            bgra, cw, ch, base = self.grab_client()
            self.last_sig = base
        start = time.time()
        changed = False
        new_sig = None
        stable_since = None
        polls = 0
        stats = {}
        while time.time() - start < timeout:
            if self.proc is not None and self.proc.poll() is not None:
                raise RuntimeError(f"game exited rc={self.proc.returncode} while waiting for change")
            w = self.find_window()
            if not w:
                time.sleep(0.5)
                continue
            self.hwnd = w["hwnd"]
            bgra, cw, ch, sig = self.grab_client()
            stats = frame_stats(bgra, cw, ch)
            d_base = sig_diff(base, sig)
            d_prev = 1.0 if new_sig is None else sig_diff(new_sig, sig)
            polls += 1
            self.rec("poll", op="wait_change", poll=polls, diff_base=round(d_base, 5), diff_prev=round(d_prev, 5), **stats)
            if not changed and d_base > threshold and stats["lit_ratio"] >= lit_min:
                changed = True
                new_sig = sig
                stable_since = time.time()
            if changed:
                if d_prev <= 0.0015 and stats["lit_ratio"] >= lit_min:
                    if stable_since is None:
                        stable_since = time.time()
                    if time.time() - stable_since >= stable_for:
                        self.last_sig = sig
                        self.rec("wait_done", op="wait_change", polls=polls, elapsed_ms=int((time.time() - start) * 1000),
                                 diff_base=round(d_base, 5), **stats)
                        return stats
                else:
                    stable_since = time.time()
                new_sig = sig
            time.sleep(interval)
        raise TimeoutError(f"wait_change timeout after {timeout}s (changed={changed}, last stats={stats})")

    # -- lifecycle --------------------------------------------------------
    def write_env(self) -> dict:
        screen_w, screen_h = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        pid = os.getpid()
        sess = None
        try:
            import subprocess as sp
            out = sp.run(["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {pid}).SessionId"], capture_output=True, text=True, timeout=10)
            sess = out.stdout.strip()
        except Exception:
            pass
        env = {
            "schema": "dgps4.capture_env/1", "captured_utc": utc_now(), "host": platform.node(),
            "windows": platform.platform(), "python": sys.version, "python_executable": sys.executable,
            "pid": pid, "session_id": sess, "user": os.environ.get("USERNAME"),
            "screen": [screen_w, screen_h], "exe": self.exe, "exe_sha256": sha256_file(self.exe) if os.path.isfile(self.exe) else None,
            "exe_bytes": os.path.getsize(self.exe) if os.path.isfile(self.exe) else None,
            "game_args": self.game_args, "input_mode": self.input_mode,
            "trace_schema": "dgps4.capture_trace/1", "max_shot_bytes": self.max_shot_bytes,
            "agent_argv": sys.argv,
        }
        (self.out / "env.json").write_text(json.dumps(env, indent=2), encoding="utf-8")
        return env

    def launch(self) -> None:
        if not os.path.isfile(self.exe):
            raise FileNotFoundError(self.exe)
        cwd = os.path.dirname(self.exe)
        args = [self.exe] + self.game_args.split()
        self.rec("session_start", exe=self.exe, exe_sha256=sha256_file(self.exe), game_args=self.game_args,
                 cwd=cwd, argv=args, host=platform.node(), user=os.environ.get("USERNAME"))
        self.log(f"launching {subprocess.list2cmdline(args)} cwd={cwd}")
        self.proc = subprocess.Popen(args, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.rec("process_launch", pid=self.proc.pid)
        self.log(f"pid={self.proc.pid}")

    def cleanup(self, kill: bool = True) -> None:
        if kill and self.proc is not None and self.proc.poll() is None:
            self.log(f"terminating game pid={self.proc.pid}")
            try:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
            except Exception as e:
                self.log(f"terminate failed: {e}")
            self.rec("process_terminated", pid=self.proc.pid, rc=self.proc.poll())
        if self.trace_fp and not self.trace_fp.closed:
            self.trace_fp.close()

    # -- plan execution ---------------------------------------------------
    def run_step(self, step: dict) -> None:
        op = step.get("op")
        self.rec("step_begin", op=op, step=step)
        t = time.time()
        if op == "wait_window":
            info = self.ensure_window(timeout=float(step.get("timeout", 120)))
            if step.get("position", True):
                self.position_window()
        elif op == "wait_title":
            want = step.get("title", "")
            timeout = float(step.get("timeout", 180))
            deadline = time.time() + timeout
            got = None
            while time.time() < deadline:
                if self.proc.poll() is not None:
                    raise RuntimeError(f"game exited rc={self.proc.returncode} waiting for title {want!r}")
                w = self.find_window()
                if w:
                    self.hwnd = w["hwnd"]
                    got = w["title"]
                    if want in got:
                        self.rec("wait_title", title=got, matched=True)
                        break
                time.sleep(0.5)
            else:
                raise TimeoutError(f"title {want!r} not reached (last={got!r})")
        elif op == "sleep":
            sec = float(step["sec"])
            time.sleep(sec)
        elif op == "wait_render":
            self.wait_stable(timeout=float(step.get("timeout", 180)), interval=float(step.get("interval", 1.5)),
                             lit_min=float(step.get("lit_min", 0.01)), stable_for=float(step.get("stable_for", 3.0)),
                             save_progress=bool(step.get("save_progress", False)))
        elif op == "wait_change":
            self.wait_change(timeout=float(step.get("timeout", 60)), interval=float(step.get("interval", 1.0)),
                             threshold=float(step.get("threshold", 0.003)), stable_for=float(step.get("stable_for", 1.5)),
                             lit_min=float(step.get("lit_min", 0.0)), baseline=step.get("baseline", "last"))
        elif op == "key":
            self.do_key(step["key"], hold_ms=int(step.get("hold_ms", 100)), wait_ms=int(step.get("wait_ms", 0)),
                        mode=step.get("mode"))
        elif op == "keys":
            for i, k in enumerate(step["keys"]):
                self.do_key(k, hold_ms=int(step.get("hold_ms", 100)), wait_ms=0, mode=step.get("mode"))
                time.sleep(float(step.get("gap_ms", 250)) / 1000.0)
        elif op == "click":
            self.do_mouse(int(step["x"]), int(step["y"]), button=step.get("button", "left"),
                          wait_ms=int(step.get("wait_ms", 0)), mode=step.get("mode"))
        elif op == "move":
            self.do_mouse(int(step["x"]), int(step["y"]), button="none", wait_ms=int(step.get("wait_ms", 0)),
                          mode=step.get("mode"))
        elif op == "focus":
            ok = self.focus_window()
            self.rec("step_result", op=op, ok=ok)
        elif op == "position":
            info = self.position_window()
            self.rec("step_result", op=op, info=info)
        elif op == "shot":
            if not self.hwnd or not user32.IsWindow(self.hwnd):
                self.ensure_window(timeout=30)
            self.focus_window()
            bgra, cw, ch, sig = self.grab_client()
            if step.get("save_sig"):
                self.signatures[step["save_sig"]] = sig
            self._save_shot(step["tag"], bgra, cw, ch, state=step.get("state"), note=step.get("note"),
                            extra=step.get("extra"))
        elif op == "shot_full":
            bgra, cw, ch, sig = self.grab_fullscreen()
            self._save_shot(step["tag"], bgra, cw, ch, state=step.get("state"), note=step.get("note"))
        elif op == "marker":
            self.rec("marker", state=step.get("state"), event=step.get("event"), note=step.get("note"))
        elif op == "save_sig":
            bgra, cw, ch, sig = self.grab_client()
            self.signatures[step["name"]] = sig
            self.rec("step_result", op=op, name=step["name"])
        elif op == "wait_exit":
            timeout = float(step.get("timeout", 30))
            try:
                rc = self.proc.wait(timeout=timeout)
                self.rec("process_exit", pid=self.proc.pid, rc=rc)
            except subprocess.TimeoutExpired:
                raise TimeoutError(f"process did not exit within {timeout}s")
        elif op == "kill":
            self.cleanup(kill=True)
            self.proc = None
        elif op == "window_info":
            self.ensure_window(timeout=30)
            self.rec("step_result", op=op, info=self.window_info(self.hwnd))
        elif op == "debug_foreground":
            fg = user32.GetForegroundWindow()
            info = self.window_info(fg) if fg else None
            self.rec("step_result", op=op, foreground=info)
        else:
            raise ValueError(f"unknown plan op {op!r}")
        self.rec("step_end", op=op, elapsed_ms=int((time.time() - t) * 1000))

    def run(self) -> int:
        env = self.write_env()
        self.log(f"agent start session={env.get('session_id')} screen={env['screen']} user={env['user']}")
        status = "ok"
        err = None
        try:
            for step in self.plan:
                self.run_step(step)
        except Exception as e:
            status = "error"
            err = f"{type(e).__name__}: {e}"
            self.log(f"PLAN ERROR: {err}")
            self.rec("plan_error", error=err)
        finally:
            exit_info = None
            if self.proc is not None:
                rc = self.proc.poll()
                exit_info = {"pid": self.proc.pid, "rc": rc}
            self.rec("session_end", status=status, error=err, process=exit_info,
                     shots=self.shot_seq, records=self.seq)
            self.cleanup(kill=True)
            done = {"status": status, "error": err, "shots": self.shot_seq, "records": self.seq,
                    "trace": str(self.trace_path), "out": str(self.out), "finished_utc": utc_now()}
            (self.out / "agent_done.json").write_text(json.dumps(done, indent=2), encoding="utf-8")
            self.log(f"agent done status={status} shots={self.shot_seq} records={self.seq} err={err}")
        return 0 if status == "ok" else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Interactive reference capture agent")
    ap.add_argument("--out", required=True)
    ap.add_argument("--exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    ap.add_argument("--args", dest="game_args", default="-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash -NoEOS")
    ap.add_argument("--plan", help="JSON file with {steps:[...]}")
    ap.add_argument("--plan-json", help="inline JSON plan")
    ap.add_argument("--max-shot-bytes", type=int, default=1048576)
    ap.add_argument("--input-mode", default="auto", choices=["auto", "sendinput", "postmessage", "both"])
    ap.add_argument("--poll-interval", type=float, default=1.0)
    a = ap.parse_args(argv)
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass
    if a.plan:
        plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    elif a.plan_json:
        plan = json.loads(a.plan_json)
    else:
        ap.error("--plan or --plan-json required")
    steps = plan["steps"] if isinstance(plan, dict) else plan
    agent = CaptureAgent(a.out, a.exe, a.game_args, steps, max_shot_bytes=a.max_shot_bytes,
                         input_mode=a.input_mode, poll_interval=a.poll_interval)
    agent.launch()
    return agent.run()


if __name__ == "__main__":
    sys.exit(main())
