#!/usr/bin/env python3
"""Independent deterministic capture agent for the original shipping build (p49 owner agent-37 (core adapted from p49 agent-19 / p02 capture harness)).

This is a self-contained stdlib+Win32 (ctypes) driver written for task p49 helper
work.  It launches the ORIGINAL Drunken Goddess Reflux Windows UE 5.8 build under
the D3D11 WARP software rasteriser inside the interactive console session, drives
scripted keyboard/mouse input with real Win32 SendInput events, captures the game
client area (PrintWindow PW_RENDERFULLCONTENT and/or desktop BitBlt), encodes PNG
frames (<= 1 MiB each), and writes a JSONL trace conforming to the p02 schema
``dgps4.capture_trace/1``.

Modes
-----
plan         run a JSON plan {"steps":[...]} end-to-end and exit
interactive  poll <ctl>/command.json for batches of steps and answer with
             result_<id>.json (used for calibrating scenarios on a fresh launch)

Nothing here fabricates a frame or an input: every screenshot is the live game
client area captured through Win32, and every input is a real SendInput event
logged with its parameters.

First-run flow: pass --fresh-userdata to delete the per-user LocalLow save dir
(SystemData.sav / GameData.sav) and Saved\\Config before launch.  With an existing
SystemData.sav the build skips Language Select and opens on the legal notice.

Trace/schema: the JSONL trace uses the p02 schema id ``dgps4.capture_trace/1``
(agent-6/p02) and its common envelope fields (schema, seq, ts_utc, t_ms, type);
event types are this driver's own (step_begin/step_end/poll/input/screenshot/
wait_done/session_start/session_end/...).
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
import shutil
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

DEFAULT_EXE = (r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
               r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DEFAULT_ARGS = "-windowed -ResX=1280 -ResY=720 -d3d11 -AllowSoftwareRendering -nosplash"

# ---------------------------------------------------------------------------
# Win32 bindings
# ---------------------------------------------------------------------------
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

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
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, ctypes.c_uint]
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
user32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
user32.PrintWindow.restype = wt.BOOL
user32.SetProcessDPIAware.restype = wt.BOOL

gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.BitBlt.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                         wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
gdi32.BitBlt.restype = wt.BOOL
gdi32.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p,
                            ctypes.c_void_p, wt.UINT]
gdi32.GetDIBits.restype = ctypes.c_int
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteObject.restype = wt.BOOL
gdi32.DeleteDC.argtypes = [wt.HDC]
gdi32.DeleteDC.restype = wt.BOOL

kernel32.GetCurrentThreadId.restype = wt.DWORD

SW_SHOW = 5
SW_MINIMIZE = 6
SW_RESTORE = 9
HWND_TOPMOST = wt.HWND(-1)
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040
SRCCOPY = 0x00CC0020
BI_RGB = 0
DIB_RGB_COLORS = 0
PW_RENDERFULLCONTENT = 2
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_SCANCODE = 0x0008
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
MAPVK_VK_TO_VSC = 0
ENUM_CURRENT_SETTINGS = -1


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


KEYS = {
    "ENTER": (0x0D, False), "RETURN": (0x0D, False), "ESC": (0x1B, False), "ESCAPE": (0x1B, False),
    "SPACE": (0x20, False), "TAB": (0x09, False), "BACKSPACE": (0x08, False),
    "UP": (0x26, True), "DOWN": (0x28, True), "LEFT": (0x25, True), "RIGHT": (0x27, True),
    "DELETE": (0x2E, True), "HOME": (0x24, True), "END": (0x23, True),
    "PAGEUP": (0x21, True), "PAGEDOWN": (0x22, True),
    "SHIFT": (0x10, False), "CTRL": (0x11, False), "ALT": (0x12, False),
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
# PNG encoding (lossless, <= limit by deterministic downscale if needed)
# ---------------------------------------------------------------------------
def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def encode_png_rgb(rgb: bytes, w: int, h: int, level: int = 6) -> bytes:
    stride = w * 3
    raw = bytearray()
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


def encode_png_with_limit(rgb: bytes, w: int, h: int, max_bytes: int = 1048576):
    """Encode PNG; try zlib level 6 then 9 then deterministic box-downscale until <= limit."""
    for level in (6, 9):
        png = encode_png_rgb(rgb, w, h, level)
        if len(png) <= max_bytes:
            return png, w, h, 1.0
    for scale in (0.9, 0.8, 0.7, 0.6, 0.5, 0.4):
        r, cw, ch = downscale_rgb(rgb, w, h, scale)
        png = encode_png_rgb(r, cw, ch, 6)
        if len(png) <= max_bytes:
            return png, cw, ch, scale
    raise RuntimeError(f"unable to encode PNG under {max_bytes} bytes")


# ---------------------------------------------------------------------------
# Frame metrics / 16x9 luma signature
# ---------------------------------------------------------------------------
def frame_stats(bgra: bytes, w: int, h: int) -> dict:
    n = total = lit = 0
    sumsq = 0.0
    for y in range(0, h, 2):
        base = y * w * 4
        for x in range(0, w, 2):
            o = base + x * 4
            luma = (77 * bgra[o + 2] + 150 * bgra[o + 1] + 29 * bgra[o]) >> 8
            total += luma
            sumsq += luma * luma
            if luma > 24:
                lit += 1
            n += 1
    mean = total / n
    var = max(0.0, sumsq / n - mean * mean)
    return {"mean_luma": round(mean, 3), "std_luma": round(var ** 0.5, 3),
            "lit_ratio": round(lit / n, 5), "sample_step": 2}


def frame_sig(bgra: bytes, w: int, h: int, gx: int = 16, gy: int = 9) -> list[float]:
    """Mean luma per cell of a gx*gy grid (144-cell signature)."""
    sig = []
    for gy_i in range(gy):
        y0 = gy_i * h // gy
        y1 = max(y0 + 1, (gy_i + 1) * h // gy)
        for gx_i in range(gx):
            x0 = gx_i * w // gx
            x1 = max(x0 + 1, (gx_i + 1) * w // gx)
            s = cnt = 0
            for y in range(y0, y1, max(1, (y1 - y0) // 24)):
                base = y * w * 4
                for x in range(x0, x1, max(1, (x1 - x0) // 24)):
                    o = base + x * 4
                    s += (77 * bgra[o + 2] + 150 * bgra[o + 1] + 29 * bgra[o]) >> 8
                    cnt += 1
            sig.append(s / max(1, cnt))
    return sig


def sig_mad(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 255.0
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def sig_diff_coarse(a: list[float], b: list[float]) -> float:
    return sig_mad(a, b) / 255.0


def avg_rgb(bgra: bytes, w: int, h: int, x: int, y: int, radius: int = 3) -> tuple[int, int, int]:
    r = g = b = n = 0
    for yy in range(max(0, y - radius), min(h, y + radius + 1)):
        base = yy * w * 4
        for xx in range(max(0, x - radius), min(w, x + radius + 1)):
            o = base + xx * 4
            b += bgra[o]
            g += bgra[o + 1]
            r += bgra[o + 2]
            n += 1
    return (r // n, g // n, b // n)


# ---------------------------------------------------------------------------
# Capture agent
# ---------------------------------------------------------------------------
def default_userdata_dirs() -> list[Path]:
    """Per-user save/config locations the shipping build writes in the console user's profile.

    LocalLow saves (SystemData.sav / GameData.sav): once SystemData.sav exists the build
    remembers the chosen language and skips the first-run Language Select screen; deleting
    this directory restores the first-run experience.  Local\\...\\Saved\\Config holds UE
    GameUserSettings.ini / UINavigation.ini.
    """
    home = Path(os.environ.get("USERPROFILE", r"C:\Users\runneradmin"))
    local = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
    return [home / "AppData" / "LocalLow" / "AllianceArts" / "PUKEY_GODDESS_SHOT_TRICK",
            local / "PUKEY_GODDESS_SHOT_TRICK" / "Saved" / "Config"]


class P49Capture:
    def __init__(self, out_dir: str, exe: str, game_args: str, max_shot_bytes: int = 1048576,
                 capture_method: str = "auto", input_mode: str = "auto", mode: str = "plan",
                 fresh_userdata: bool = False, sigs_file: str = "", seed_dir: str = ""):
        self.out = Path(out_dir)
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "shots").mkdir(exist_ok=True)
        self.exe = exe
        self.game_args = game_args
        self.max_shot_bytes = max_shot_bytes
        self.capture_method = capture_method
        self.input_mode = input_mode
        self.mode = mode
        self.fresh_userdata = fresh_userdata
        self.seed_dir = seed_dir
        self.seed_meta: list[dict] | None = None
        self.trace_path = self.out / "trace.jsonl"
        # LF-only JSONL so committed evidence is byte-stable across platforms (no CRLF translation).
        self.trace_fp = open(self.trace_path, "w", encoding="utf-8", newline="\n")
        self.seq = 0
        self.shot_seq = 0
        self.proc: subprocess.Popen | None = None
        self.hwnd: int | None = None
        self.last_sig: list[float] | None = None
        self.last_frame: tuple[bytes, int, int, list[float]] | None = None
        self.saved_sigs: dict[str, list[float]] = {}
        if sigs_file:
            loaded = json.loads(Path(sigs_file).read_text(encoding="utf-8"))
            self.saved_sigs = {str(k): [float(x) for x in v] for k, v in loaded.items() if not str(k).startswith("_")}
        self.t0 = time.time()
        self.last_method = ""

    # -- trace/log --------------------------------------------------------
    def rec(self, rtype: str, **fields) -> dict:
        self.seq += 1
        r = {"schema": "dgps4.capture_trace/1", "seq": self.seq, "ts_utc": utc_now(),
             "t_ms": int(round((time.time() - self.t0) * 1000)), "type": rtype}
        r.update(fields)
        self.trace_fp.write(json.dumps(r, ensure_ascii=False) + "\n")
        self.trace_fp.flush()
        try:
            os.fsync(self.trace_fp.fileno())
        except OSError:
            pass
        return r

    def log(self, msg: str) -> None:
        line = f"[{utc_now()}] {msg}"
        print(line, flush=True)
        with open(self.out / "agent.log", "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")

    # -- window -----------------------------------------------------------
    def _windows(self):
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
            res.append((int(hwnd or 0), pid.value, title.value, cls.value,
                        bool(user32.IsWindowVisible(hwnd))))
            return True

        user32.EnumWindows(WNDENUMPROC(cb), 0)
        return res

    def find_window(self) -> int | None:
        pid = self.proc.pid if self.proc else None
        if pid is None:
            return None
        for hwnd, wpid, title, cls, visible in self._windows():
            if wpid == pid and visible and (cls == "UnrealWindow" or "Drunken Goddess" in title):
                return hwnd
        return None

    def window_info(self, hwnd: int | None = None) -> dict:
        hwnd = hwnd or self.hwnd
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
        return {"hwnd": int(hwnd), "title": title.value, "class": cls.value,
                "window_rect": [wr.left, wr.top, wr.right, wr.bottom],
                "client_size": [cr.right - cr.left, cr.bottom - cr.top],
                "client_origin": [pt.x, pt.y], "iconic": bool(user32.IsIconic(hwnd))}

    def ensure_window(self, timeout: float = 120.0) -> dict:
        if self.hwnd and user32.IsWindow(self.hwnd):
            return self.window_info()
        deadline = time.time() + timeout
        last = 0.0
        while time.time() < deadline:
            if self.proc is not None and self.proc.poll() is not None:
                raise RuntimeError(f"game exited rc={self.proc.returncode} before window appeared")
            hwnd = self.find_window()
            if hwnd:
                self.hwnd = hwnd
                info = self.window_info()
                self.rec("window_found", **info)
                self.log(f"window hwnd=0x{hwnd:X} client={info['client_size']} origin={info['client_origin']} rect={info['window_rect']}")
                return info
            if time.time() > last:
                self.log("waiting for UnrealWindow...")
                last = time.time() + 5.0
            time.sleep(0.25)
        raise TimeoutError("game window not found")

    def position_window(self, x: int = 0, y: int = 0) -> dict:
        self.ensure_window()
        if user32.IsIconic(self.hwnd):
            user32.ShowWindow(self.hwnd, SW_RESTORE)
        user32.ShowWindow(self.hwnd, SW_SHOW)
        ok = user32.SetWindowPos(self.hwnd, HWND_TOPMOST, x, y, 0, 0, SWP_NOSIZE | SWP_SHOWWINDOW)
        time.sleep(0.3)
        info = self.window_info()
        self.rec("window_positioned", ok=bool(ok), **info)
        return info

    def focus_window(self) -> bool:
        self.ensure_window()
        hwnd = self.hwnd
        fg = user32.GetForegroundWindow()
        if fg == hwnd:
            self.rec("focus", hwnd=int(hwnd), ok=True, foreground_before=int(fg or 0), foreground_after=int(fg or 0))
            return True
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        attached = False
        if fg_tid and fg_tid != cur_tid:
            attached = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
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
        self.rec("focus", hwnd=int(hwnd), foreground_before=int(fg or 0), foreground_after=int(fg2 or 0), ok=ok)
        return ok

    # -- capture ----------------------------------------------------------
    def _grab_printwindow(self, hwnd: int, w: int, h: int) -> bytes | None:
        hdc = user32.GetDC(hwnd)
        if not hdc:
            return None
        mem = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        old = gdi32.SelectObject(mem, bmp)
        try:
            ok = user32.PrintWindow(hwnd, mem, PW_RENDERFULLCONTENT)
            if not ok:
                return None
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
                return None
            return buf.raw
        finally:
            gdi32.SelectObject(mem, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem)
            user32.ReleaseDC(hwnd, hdc)

    def _grab_screen(self, x0: int, y0: int, w: int, h: int) -> bytes | None:
        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        if x0 < 0 or y0 < 0 or x0 + w > sw or y0 + h > sh:
            return None
        hdc = user32.GetDC(0)
        mem = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        old = gdi32.SelectObject(mem, bmp)
        try:
            if not gdi32.BitBlt(mem, 0, 0, w, h, hdc, x0, y0, SRCCOPY):
                return None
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
                return None
            return buf.raw
        finally:
            gdi32.SelectObject(mem, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem)
            user32.ReleaseDC(0, hdc)

    def grab(self) -> tuple[bytes, int, int, list[float]]:
        self.ensure_window()
        info = self.window_info()
        w, h = info["client_size"]
        x0, y0 = info["client_origin"]
        if w <= 0 or h <= 0:
            raise RuntimeError(f"invalid client size {w}x{h}")
        methods = ([self.capture_method] if self.capture_method != "auto"
                   else ["printwindow", "screen"])
        bgra = None
        used = ""
        for m in methods:
            if m == "printwindow":
                bgra = self._grab_printwindow(self.hwnd, w, h)
            elif m == "screen":
                bgra = self._grab_screen(x0, y0, w, h)
            else:
                raise ValueError(f"unknown capture method {m}")
            if bgra is not None:
                used = m
                break
        if bgra is None:
            raise RuntimeError(f"all capture methods failed (tried {methods}, client={w}x{h} at {x0},{y0}, screen={user32.GetSystemMetrics(0)}x{user32.GetSystemMetrics(1)})")
        self.last_method = used
        sig = frame_sig(bgra, w, h)
        self.last_sig = sig
        self.last_frame = (bgra, w, h, sig)
        return bgra, w, h, sig

    def save_shot(self, tag: str, state: str | None = None, note: str | None = None) -> dict:
        if self.last_frame is None:
            self.grab()
        bgra, w, h, sig = self.last_frame
        rgb = bgra_to_rgb(bgra, w, h)
        png, cw, ch, scale = encode_png_with_limit(rgb, w, h, self.max_shot_bytes)
        self.shot_seq += 1
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", tag)[:64]
        fname = f"{self.shot_seq:03d}_{safe}.png"
        (self.out / "shots" / fname).write_bytes(png)
        stats = frame_stats(bgra, w, h)
        rec = {"tag": tag, "file": f"shots/{fname}",
               "png_sha256": sha256_bytes(png), "png_bytes": len(png),
               "width": cw, "height": ch, "scale": scale, "source_width": w, "source_height": h,
               "frame_sha256": sha256_bytes(bgra), "stats": stats,
               "capture_method": self.last_method, "sig": [round(v, 2) for v in sig]}
        if state:
            rec["state"] = state
        if note:
            rec["note"] = note
        self.rec("screenshot", **rec)
        self.log(f"shot {fname} {cw}x{ch} {len(png)}B sha={rec['png_sha256'][:16]} method={self.last_method} stats={stats}")
        return rec

    # -- input ------------------------------------------------------------
    def _send_input(self, inp: INPUT) -> None:
        n = user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        if n != 1:
            raise OSError(f"SendInput failed err={ctypes.get_last_error()}")

    def _send_key_raw(self, vk: int, extended: bool, hold_ms: int = 80) -> None:
        scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
        flags = (KEYEVENTF_EXTENDEDKEY if extended else 0)
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
        self._send_input(inp)
        time.sleep(max(0.01, hold_ms / 1000.0))
        up = INPUT(type=INPUT_KEYBOARD)
        up.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)
        self._send_input(up)

    def _post_key_raw(self, vk: int, extended: bool, hold_ms: int = 80) -> None:
        scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
        ext = (1 << 24) if extended else 0
        user32.PostMessageW(self.hwnd, WM_KEYDOWN, vk, 1 | (scan << 16) | ext)
        time.sleep(max(0.01, hold_ms / 1000.0))
        user32.PostMessageW(self.hwnd, WM_KEYUP, vk, 1 | (scan << 16) | ext | (1 << 30) | (1 << 31))

    def do_key(self, key: str, hold_ms: int = 90, wait_ms: int = 0, mode: str | None = None) -> None:
        name = key.upper()
        if name not in KEYS:
            raise ValueError(f"unknown key {key!r}")
        vk, extended = KEYS[name]
        mode = mode or self.input_mode
        if mode == "auto":
            mode = "sendinput" if self.focus_window() else "postmessage"
        scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
        if mode in ("sendinput", "both"):
            self._send_key_raw(vk, extended, hold_ms)
        if mode in ("postmessage", "both"):
            self._post_key_raw(vk, extended, hold_ms)
        self.rec("input", action="key", key=name, vk=vk, scan=scan, extended=extended,
                 hold_ms=hold_ms, mode=mode, wait_ms=wait_ms, hwnd=int(self.hwnd or 0))
        if wait_ms:
            time.sleep(wait_ms / 1000.0)

    def do_mouse(self, x: int, y: int, button: str = "left", wait_ms: int = 0,
                 mode: str | None = None, settle_ms: int = 60) -> None:
        info = self.window_info()
        ox, oy = info["client_origin"]
        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        mode = mode or self.input_mode
        if mode == "auto":
            mode = "sendinput" if self.focus_window() else "postmessage"
        sx, sy = ox + x, oy + y
        if mode in ("sendinput", "both"):
            if 0 <= sx < sw and 0 <= sy < sh:
                user32.SetCursorPos(sx, sy)
                ax = int(round(sx * 65535 / max(1, sw - 1)))
                ay = int(round(sy * 65535 / max(1, sh - 1)))
                mv = INPUT(type=INPUT_MOUSE)
                mv.u.mi = MOUSEINPUT(dx=ax, dy=ay, mouseData=0,
                                     dwFlags=MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, time=0, dwExtraInfo=0)
                self._send_input(mv)
                time.sleep(settle_ms / 1000.0)
                if button == "left":
                    flags = (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP)
                elif button == "right":
                    flags = (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP)
                else:
                    flags = ()
                for fl in flags:
                    mi = INPUT(type=INPUT_MOUSE)
                    mi.u.mi = MOUSEINPUT(dx=ax, dy=ay, mouseData=0, dwFlags=fl, time=0, dwExtraInfo=0)
                    self._send_input(mi)
                    time.sleep(0.05)
        if mode in ("postmessage", "both"):
            lp = ((y & 0xFFFF) << 16) | (x & 0xFFFF)
            user32.PostMessageW(self.hwnd, WM_MOUSEMOVE, 0, lp)
            time.sleep(0.08)
            if button == "left":
                user32.PostMessageW(self.hwnd, WM_LBUTTONDOWN, 1, lp)
                time.sleep(0.06)
                user32.PostMessageW(self.hwnd, WM_LBUTTONUP, 0, lp)
            elif button == "right":
                user32.PostMessageW(self.hwnd, WM_RBUTTONDOWN, 2, lp)
                time.sleep(0.06)
                user32.PostMessageW(self.hwnd, WM_RBUTTONUP, 0, lp)
        self.rec("input", action="mouse", x=x, y=y, screen_x=sx, screen_y=sy, button=button,
                 mode=mode, wait_ms=wait_ms, hwnd=int(self.hwnd or 0))
        if wait_ms:
            time.sleep(wait_ms / 1000.0)

    # -- waits ------------------------------------------------------------
    def wait_nonblack(self, min_lit: float = 0.02, timeout: float = 180.0, interval: float = 2.0) -> dict:
        start = time.time()
        stats = {}
        while time.time() - start < timeout:
            _, w, h, _ = self.grab()
            stats = frame_stats(*self.last_frame[:3])
            self.rec("poll", op="wait_nonblack", elapsed_ms=int((time.time() - start) * 1000), **stats)
            if stats["lit_ratio"] >= min_lit:
                self.rec("wait_done", op="wait_nonblack", elapsed_ms=int((time.time() - start) * 1000), **stats)
                return stats
            time.sleep(interval)
        raise TimeoutError(f"wait_nonblack timeout after {timeout}s (last={stats})")

    def wait_stable(self, quiet_ms: int = 1500, timeout: float = 60.0, interval: float = 0.5,
                    threshold: float = 0.004, min_lit: float = 0.004) -> dict:
        start = time.time()
        last = None
        stable_since = None
        polls = 0
        stats = {}
        while time.time() - start < timeout:
            _, w, h, sig = self.grab()
            stats = frame_stats(*self.last_frame[:3])
            d = 1.0 if last is None else sig_mad(last, sig)
            polls += 1
            self.rec("poll", op="wait_stable", poll=polls, mad=round(d, 4), **stats)
            if last is not None and d <= threshold and stats["lit_ratio"] >= min_lit:
                if stable_since is None:
                    stable_since = time.time()
                if (time.time() - stable_since) * 1000 >= quiet_ms:
                    self.rec("wait_done", op="wait_stable", polls=polls,
                             elapsed_ms=int((time.time() - start) * 1000), mad=round(d, 4), **stats)
                    return {"stats": stats, "mad": d, "polls": polls}
            else:
                stable_since = None
            last = sig
            time.sleep(interval)
        raise TimeoutError(f"wait_stable timeout after {timeout}s (last mad={d if last else None}, stats={stats})")

    def wait_change(self, threshold: float = 0.6, timeout: float = 30.0, interval: float = 0.5,
                    settle_ms: int = 800, min_lit: float = 0.004) -> dict:
        base = self.last_sig
        if base is None:
            self.grab()
            base = self.last_sig
        start = time.time()
        changed = None
        polls = 0
        stats = {}
        while time.time() - start < timeout:
            _, w, h, sig = self.grab()
            stats = frame_stats(*self.last_frame[:3])
            d = sig_mad(base, sig)
            polls += 1
            self.rec("poll", op="wait_change", poll=polls, mad=round(d, 4), **stats)
            if d >= threshold and stats["lit_ratio"] >= min_lit:
                changed = sig
                break
            time.sleep(interval)
        if changed is None:
            raise TimeoutError(f"wait_change timeout after {timeout}s (threshold={threshold}, last mad={d:.3f})")
        end = time.time() + settle_ms / 1000.0
        while time.time() < end:
            time.sleep(max(0.05, min(0.2, end - time.time())))
        _, w, h, sig2 = self.grab()
        self.rec("wait_done", op="wait_change", polls=polls,
                 elapsed_ms=int((time.time() - start) * 1000), mad=round(d, 4), **stats)
        return {"stats": stats, "mad": d, "polls": polls}

    def wait_sig(self, sig: list[float], max_mad: float = 6.0, timeout: float = 120.0,
                 interval: float = 0.6, optional: bool = False) -> bool:
        """Wait until the 16x9 luma signature of the live client frame is within max_mad."""
        start = time.time()
        best = 999.0
        polls = 0
        while time.time() - start < timeout:
            _, w, h, sig_now = self.grab()
            d = sig_mad(sig, sig_now)
            polls += 1
            best = min(best, d)
            if polls == 1 or polls % 8 == 0:
                self.rec("poll", op="wait_sig", poll=polls, mad=round(d, 3), best=round(best, 3))
            if d <= max_mad:
                self.rec("wait_done", op="wait_sig", polls=polls,
                         elapsed_ms=int((time.time() - start) * 1000), mad=round(d, 3))
                return True
            time.sleep(interval)
        if optional:
            self.rec("wait_done", op="wait_sig", polls=polls,
                     elapsed_ms=int((time.time() - start) * 1000), mad=round(best, 3), timed_out=True)
            return False
        raise TimeoutError(f"wait_sig timeout after {timeout}s (best mad={best:.3f} > {max_mad})")

    def _sig_by_name(self, name):
        sig = self.saved_sigs.get(name) if isinstance(name, str) else name
        if sig is None:
            raise ValueError(f"unknown signature {name!r}")
        return sig

    def wait_any_sig(self, names: list, max_mad: float = 6.0, timeout: float = 120.0,
                     interval: float = 0.6, optional: bool = False) -> dict:
        """Wait until the live frame matches ANY of the named 16x9 luma signatures."""
        start = time.time()
        best = (999.0, None)
        polls = 0
        while time.time() - start < timeout:
            _, w, h, sig_now = self.grab()
            polls += 1
            matched = None
            for n in names:
                d = sig_mad(self._sig_by_name(n), sig_now)
                if d < best[0]:
                    best = (d, n)
                if d <= max_mad and matched is None:
                    matched = (n, d)
            if polls == 1 or polls % 8 == 0:
                self.rec("poll", op="wait_any_sig", poll=polls, mad=round(best[0], 3), best=best[1])
            if matched:
                self.rec("wait_done", op="wait_any_sig", polls=polls,
                         elapsed_ms=int((time.time() - start) * 1000), name=matched[0],
                         mad=round(matched[1], 3))
                return {"ok": True, "name": matched[0], "mad": round(matched[1], 3)}
            time.sleep(interval)
        if optional:
            self.rec("wait_done", op="wait_any_sig", polls=polls,
                     elapsed_ms=int((time.time() - start) * 1000), mad=round(best[0], 3),
                     best=best[1], timed_out=True)
            return {"ok": False, "name": None, "mad": round(best[0], 3), "best": best[1]}
        raise TimeoutError(f"wait_any_sig timeout after {timeout}s (best mad={best[0]:.3f} for {best[1]} > {max_mad})")

    def wait_nearest_sig(self, target: str, candidates: list, max_mad: float = 8.0,
                         min_margin: float = 0.5, timeout: float = 30.0,
                         interval: float = 0.5, optional: bool = False) -> dict:
        """Wait until `target` is the NEAREST reference signature among `candidates`
        (by 16x9 luma MAD) and its MAD is <= max_mad.  This disambiguates visually
        similar screens (e.g. Settings General/Sound/Language tabs) by requiring a
        margin over the runner-up instead of a single fixed threshold."""
        start = time.time()
        best = None
        polls = 0
        while time.time() - start < timeout:
            self.grab()
            ds = {n: sig_mad(self._sig_by_name(n), self.last_sig) for n in candidates}
            d = ds[target]
            others = sorted((v, k) for k, v in ds.items() if k != target)
            runner = others[0] if others else (999.0, None)
            polls += 1
            if best is None or d < best[0]:
                best = (d, runner[0], runner[1])
            if polls == 1 or polls % 6 == 0:
                self.rec("poll", op="wait_nearest_sig", poll=polls, target=target,
                         mad=round(d, 3), runner_up=runner[1], runner_mad=round(runner[0], 3))
            if d <= max_mad and d + min_margin <= runner[0]:
                self.rec("wait_done", op="wait_nearest_sig", target=target, mad=round(d, 3),
                         runner_up=runner[1], runner_mad=round(runner[0], 3), polls=polls,
                         elapsed_ms=int((time.time() - start) * 1000))
                return {"ok": True, "target": target, "mad": round(d, 3),
                        "runner_up": runner[1], "runner_mad": round(runner[0], 3)}
            time.sleep(interval)
        if optional:
            self.rec("wait_done", op="wait_nearest_sig", target=target, timed_out=True,
                     polls=polls, elapsed_ms=int((time.time() - start) * 1000))
            return {"ok": False, "target": target, "best": best}
        raise TimeoutError(f"wait_nearest_sig timeout after {timeout}s (target={target}, best mad={best[0]:.3f}, runner_up={best[2]} {best[1]:.3f})")

    def _match_targets(self, names, max_mad):
        self.grab()
        best = (999.0, None)
        for n in names:
            d = sig_mad(self._sig_by_name(n), self.last_sig)
            if d < best[0]:
                best = (d, n)
            if d <= max_mad:
                return {"ok": True, "name": n, "mad": round(d, 3)}
        return {"ok": False, "mad": round(best[0], 3), "best": best[1]}

    def advance_until_sig(self, names: list, max_mad: float = 6.0, attempts: int = 24,
                          kind: str = "key", key: str = "ENTER", x: int = 480, y: int = 480,
                          hold_ms: int = 90, poll_s: float = 1.6, interval: float = 0.5,
                          min_press_gap_s: float = 0.0, optional: bool = False) -> dict:
        """Closed-loop 'advance' driver: press a key / click repeatedly until the
        live frame matches one of the target reference signatures.

        After each input the driver polls for up to poll_s seconds for a match; if the
        target is not reached it sends the next input.  Every input is a real SendInput
        event logged in the trace.  Nothing is fabricated.
        """
        start = time.time()
        last_best = (999.0, None)
        for attempt in range(1, attempts + 1):
            m = self._match_targets(names, max_mad)
            if m["ok"]:
                self.rec("wait_done", op="advance_until_sig", name=m["name"], mad=m["mad"],
                         attempts=attempt - 1, elapsed_ms=int((time.time() - start) * 1000))
                return {"ok": True, "name": m["name"], "mad": m["mad"], "attempts": attempt - 1}
            last_best = (m["mad"], m.get("best"))
            if kind == "key":
                self.do_key(key, hold_ms=hold_ms)
            elif kind == "click":
                self.do_mouse(x, y, button="left", wait_ms=0, settle_ms=60)
            else:
                raise ValueError(f"advance_until_sig kind must be key|click, got {kind!r}")
            if min_press_gap_s > 0:
                time.sleep(min_press_gap_s)
            t_end = time.time() + poll_s
            while time.time() < t_end:
                m = self._match_targets(names, max_mad)
                if m["ok"]:
                    self.rec("wait_done", op="advance_until_sig", name=m["name"], mad=m["mad"],
                             attempts=attempt, elapsed_ms=int((time.time() - start) * 1000))
                    return {"ok": True, "name": m["name"], "mad": m["mad"], "attempts": attempt}
                last_best = (m["mad"], m.get("best"))
                time.sleep(interval)
        if optional:
            self.rec("wait_done", op="advance_until_sig", timed_out=True, mad=last_best[0],
                     best=last_best[1], attempts=attempts,
                     elapsed_ms=int((time.time() - start) * 1000))
            return {"ok": False, "name": None, "mad": last_best[0], "best": last_best[1],
                    "attempts": attempts}
        raise TimeoutError(f"advance_until_sig timeout after {attempts} attempts (best mad={last_best[0]:.3f} for {last_best[1]} > {max_mad})")

    def wait_color(self, x: int, y: int, rgb: tuple[int, int, int], tol: int = 45,
                   radius: int = 4, timeout: float = 15.0, interval: float = 0.4,
                   optional: bool = False) -> bool:
        start = time.time()
        last_rgb = None
        while time.time() - start < timeout:
            bgra, w, h, _ = self.grab()
            last_rgb = avg_rgb(bgra, w, h, x, y, radius)
            d = max(abs(last_rgb[i] - rgb[i]) for i in range(3))
            if d <= tol:
                self.rec("wait_done", op="wait_color", elapsed_ms=int((time.time() - start) * 1000),
                         rgb=list(last_rgb), target=list(rgb), delta=d)
                return True
            time.sleep(interval)
        if optional:
            self.rec("wait_done", op="wait_color", elapsed_ms=int((time.time() - start) * 1000),
                     rgb=list(last_rgb or ()), target=list(rgb), timed_out=True)
            return False
        raise TimeoutError(f"wait_color timeout at ({x},{y}) last={last_rgb} target={rgb} tol={tol}")

    # -- lifecycle --------------------------------------------------------
    def write_env(self) -> dict:
        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        env = {
            "schema": "dgps4.capture_env/1", "captured_utc": utc_now(), "host": platform.node(),
            "windows": platform.platform(), "python": sys.version, "python_executable": sys.executable,
            "pid": os.getpid(), "user": os.environ.get("USERNAME"),
            "screen": [sw, sh], "exe": self.exe,
            "exe_sha256": sha256_file(self.exe) if os.path.isfile(self.exe) else None,
            "exe_bytes": os.path.getsize(self.exe) if os.path.isfile(self.exe) else None,
            "game_args": self.game_args, "input_mode": self.input_mode,
            "capture_method": self.capture_method, "fresh_userdata": self.fresh_userdata,
            "userdata_seed": self.seed_meta,
            "trace_schema": "dgps4.capture_trace/1",
            "max_shot_bytes": self.max_shot_bytes, "agent_argv": sys.argv, "producer": "p49_capture.py",
        }
        # LF-only bytes (no Windows newline translation) so committed env.json hashes are stable.
        (self.out / "env.json").write_bytes((json.dumps(env, indent=2) + "\n").encode("utf-8"))
        return env

    def reset_userdata(self) -> list[dict]:
        removed = []
        for d in default_userdata_dirs():
            if not d.exists():
                removed.append({"path": str(d), "existed": False, "removed": False, "files": []})
                continue
            files = [{"path": str(p), "bytes": p.stat().st_size}
                     for p in sorted(d.rglob("*")) if p.is_file()]
            shutil.rmtree(d)
            removed.append({"path": str(d), "existed": True, "removed": not d.exists(), "files": files})
            self.log(f"fresh userdata: removed {d} ({len(files)} files)")
        self.rec("userdata_reset", dirs=removed)
        return removed

    def install_seeds(self) -> list[dict]:
        """Install real in-game save files (GameData.sav / SystemData.sav) from --seed-dir
        into the per-user LocalLow save directory before launch, recording sha256/bytes.
        Used for the seeded-save Continue route (late-flow screens); --fresh-userdata must
        not be combined with it."""
        if self.seed_meta is not None:
            return self.seed_meta
        if self.fresh_userdata:
            raise RuntimeError("--seed-dir cannot be combined with --fresh-userdata")
        src_dir = Path(self.seed_dir)
        if not src_dir.is_dir():
            raise FileNotFoundError(f"seed dir not found: {src_dir}")
        dest_dir = default_userdata_dirs()[0]
        dest_dir.mkdir(parents=True, exist_ok=True)
        meta = []
        for src in sorted(src_dir.glob("*.sav")):
            raw = src.read_bytes()
            dest = dest_dir / src.name
            dest.write_bytes(raw)
            meta.append({"name": src.name, "source": str(src), "dest": str(dest),
                         "bytes": len(raw), "sha256": sha256_bytes(raw)})
            self.log(f"seed install {src.name} {len(raw)}B sha256={sha256_bytes(raw)} -> {dest}")
        if not meta:
            raise RuntimeError(f"no *.sav files found in seed dir {src_dir}")
        self.seed_meta = meta
        self.rec("userdata_seed", dirs=[{"path": str(dest_dir), "files": meta}])
        return meta

    def launch(self) -> None:
        if not os.path.isfile(self.exe):
            raise FileNotFoundError(self.exe)
        digest = sha256_file(self.exe)
        if digest != EXPECTED_SHA256:
            raise RuntimeError(f"exe sha256 mismatch: {digest} != {EXPECTED_SHA256}")
        if self.fresh_userdata:
            self.reset_userdata()
        if self.seed_dir:
            self.install_seeds()
        cwd = os.path.dirname(self.exe)
        argv = [self.exe] + self.game_args.split()
        self.rec("session_start", exe=self.exe, exe_sha256=digest, game_args=self.game_args,
                 cwd=cwd, argv=argv, host=platform.node(), user=os.environ.get("USERNAME"), mode=self.mode,
                 fresh_userdata=self.fresh_userdata)
        self.log(f"launching pid expected exe={self.exe} args={self.game_args}")
        self.proc = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.rec("process_launch", pid=self.proc.pid)
        self.log(f"pid={self.proc.pid}")

    def terminate_proc(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
            except Exception as e:
                self.log(f"terminate failed: {e}")
            self.rec("process_terminated", pid=self.proc.pid, rc=self.proc.poll())

    def cleanup(self, kill: bool = True) -> None:
        if kill:
            self.terminate_proc()
        if self.trace_fp and not self.trace_fp.closed:
            self.trace_fp.close()

    # -- steps ------------------------------------------------------------
    def run_step(self, step: dict) -> dict:
        """Execute one plan/control step and return a result dict."""
        op = step.get("op")
        t = time.time()
        self.rec("step_begin", op=op, step=step)
        info: dict = {}
        if op == "launch":
            self.launch()
        elif op == "wait_window":
            info = self.ensure_window(timeout=float(step.get("timeout", 120)))
            if step.get("position", True):
                self.position_window(int(step.get("x", 0)), int(step.get("y", 0)))
        elif op == "focus":
            info = {"ok": self.focus_window()}
            self.rec("step_result", op=op, **info)
        elif op == "position":
            info = self.position_window(int(step.get("x", 0)), int(step.get("y", 0)))
        elif op == "sleep":
            if "ms" in step:
                time.sleep(float(step["ms"]) / 1000.0)
            else:
                time.sleep(float(step.get("sec", 1.0)))
        elif op == "wait_nonblack":
            info = self.wait_nonblack(min_lit=float(step.get("min_lit", 0.02)),
                                      timeout=float(step.get("timeout", 180)),
                                      interval=float(step.get("interval", 2.0)))
        elif op == "wait_stable":
            info = self.wait_stable(quiet_ms=int(step.get("quiet_ms", 1500)),
                                    timeout=float(step.get("timeout", 60)),
                                    interval=float(step.get("interval", 0.5)),
                                    threshold=float(step.get("threshold", 0.6)),
                                    min_lit=float(step.get("min_lit", 0.004)))
        elif op == "wait_change":
            info = self.wait_change(threshold=float(step.get("threshold", 0.6)),
                                    timeout=float(step.get("timeout", 30)),
                                    interval=float(step.get("interval", 0.5)),
                                    settle_ms=int(step.get("settle_ms", 800)),
                                    min_lit=float(step.get("min_lit", 0.004)))
        elif op == "wait_sig":
            name = step.get("sig")
            sig = self.saved_sigs.get(name) if isinstance(name, str) else name
            if sig is None:
                raise ValueError(f"unknown saved signature {name!r}")
            ok = self.wait_sig(sig, max_mad=float(step.get("max_mad", 6.0)),
                               timeout=float(step.get("timeout", 120)),
                               interval=float(step.get("interval", 0.6)),
                               optional=bool(step.get("optional", False)))
            info = {"ok": ok}
        elif op == "wait_color":
            ok = self.wait_color(int(step["x"]), int(step["y"]),
                                 (int(step["r"]), int(step["g"]), int(step["b"])),
                                 tol=int(step.get("tol", 45)), radius=int(step.get("radius", 4)),
                                 timeout=float(step.get("timeout", 15)),
                                 interval=float(step.get("interval", 0.4)),
                                 optional=bool(step.get("optional", False)))
            info = {"ok": ok}
        elif op == "save_sig":
            if step.get("sig") is not None:
                self.saved_sigs[step["name"]] = list(map(float, step["sig"]))
            else:
                self.grab()
                self.saved_sigs[step["name"]] = list(self.last_sig)
            self.rec("step_result", op=op, name=step["name"], sig=[round(v, 2) for v in self.saved_sigs[step["name"]]])
            info = {"name": step["name"]}
        elif op == "hover":
            self.do_mouse(int(step["x"]), int(step["y"]), button="none",
                          wait_ms=int(step.get("wait_ms", 0)), mode=step.get("mode"))
        elif op == "click":
            self.do_mouse(int(step["x"]), int(step["y"]), button=step.get("button", "left"),
                          wait_ms=int(step.get("wait_ms", 0)), mode=step.get("mode"),
                          settle_ms=int(step.get("settle_ms", 60)))
        elif op == "key":
            self.do_key(step["key"], hold_ms=int(step.get("hold_ms", 90)),
                        wait_ms=int(step.get("wait_ms", 0)), mode=step.get("mode"))
        elif op == "hold":
            self.do_key(step["key"], hold_ms=int(step.get("ms", 1500)),
                        wait_ms=int(step.get("wait_ms", 0)), mode=step.get("mode"))
        elif op == "click_until_change":
            x, y = int(step["x"]), int(step["y"])
            attempts = int(step.get("attempts", 3))
            ok = False
            for i in range(attempts):
                self.do_mouse(x, y, wait_ms=0, mode=step.get("mode"))
                try:
                    self.wait_change(threshold=float(step.get("threshold", 0.6)),
                                     timeout=float(step.get("timeout", 4.0)), interval=0.4, settle_ms=500)
                    ok = True
                    break
                except TimeoutError:
                    self.log(f"click_until_change attempt {i + 1} at ({x},{y}) produced no change")
            if not ok and step.get("optional", True):
                self.rec("step_result", op=op, ok=False, attempts=attempts)
                info = {"ok": False}
            elif not ok:
                raise TimeoutError(f"click_until_change failed after {attempts} clicks at ({x},{y})")
            else:
                info = {"ok": True}
        elif op == "advance_until_change":
            key = step.get("key", "ENTER")
            attempts = int(step.get("attempts", 3))
            ok = False
            for i in range(attempts):
                self.do_key(key, hold_ms=int(step.get("hold_ms", 90)))
                try:
                    self.wait_change(threshold=float(step.get("threshold", 0.6)),
                                     timeout=float(step.get("timeout", 3.0)), interval=0.4, settle_ms=500)
                    ok = True
                    break
                except TimeoutError:
                    pass
            if not ok and step.get("optional", True):
                info = {"ok": False}
                self.rec("step_result", op=op, ok=False, attempts=attempts)
            elif not ok:
                raise TimeoutError(f"advance_until_change failed after {attempts} presses")
            else:
                info = {"ok": True}
        elif op == "wait_any_sig":
            names = step.get("sigs") or step.get("names")
            if isinstance(names, str):
                names = [names]
            if not names:
                raise ValueError("wait_any_sig requires 'sigs' list")
            info = self.wait_any_sig(names, max_mad=float(step.get("max_mad", 6.0)),
                                     timeout=float(step.get("timeout", 120)),
                                     interval=float(step.get("interval", 0.6)),
                                     optional=bool(step.get("optional", False)))
        elif op == "wait_nearest_sig":
            target = step["target"]
            cands = step.get("candidates") or [target]
            if target not in cands:
                cands = list(cands) + [target]
            info = self.wait_nearest_sig(target, cands, max_mad=float(step.get("max_mad", 8.0)),
                                         min_margin=float(step.get("min_margin", 0.5)),
                                         timeout=float(step.get("timeout", 30)),
                                         interval=float(step.get("interval", 0.5)),
                                         optional=bool(step.get("optional", False)))
        elif op in ("advance_until_sig", "click_until_sig"):
            names = step.get("sigs") or step.get("names") or [step.get("sig")]
            if isinstance(names, str):
                names = [names]
            info = self.advance_until_sig(
                names, max_mad=float(step.get("max_mad", 6.0)),
                attempts=int(step.get("attempts", 24)),
                kind=("click" if op == "click_until_sig" else step.get("kind", "key")),
                key=step.get("key", "ENTER"), x=int(step.get("x", 480)), y=int(step.get("y", 480)),
                hold_ms=int(step.get("hold_ms", 90)),
                poll_s=float(step.get("poll_s", 1.6)),
                interval=float(step.get("interval", 0.5)),
                optional=bool(step.get("optional", False)))
        elif op == "shot":
            self.focus_window()
            self.grab()
            rec = self.save_shot(step["tag"], state=step.get("state"), note=step.get("note"))
            if step.get("save_sig"):
                self.saved_sigs[step["save_sig"]] = list(self.last_sig)
            info = {"file": rec["file"], "png_sha256": rec["png_sha256"], "png_bytes": rec["png_bytes"]}
            self.rec("step_result", op=op, name=step.get("tag"))
        elif op == "marker":
            self.rec("marker", state=step.get("state"), name=step.get("name"), note=step.get("note"))
        elif op == "window_info":
            info = self.window_info()
        elif op == "kill":
            self.terminate_proc()
            self.proc = None
        elif op == "exit":
            info = {"exit": True}
        else:
            raise ValueError(f"unknown op {op!r}")
        elapsed = int((time.time() - t) * 1000)
        self.rec("step_end", op=op, elapsed_ms=elapsed)
        return {"op": op, "elapsed_ms": elapsed, "info": info}

    # -- modes ------------------------------------------------------------
    def run_plan(self, steps: list[dict]) -> int:
        if self.seed_dir:
            self.install_seeds()
        env = self.write_env()
        self.log(f"p49 plan start session={env.get('session_id')} screen={env['screen']} user={env['user']} pid={env['pid']}")
        status, err = "ok", None
        t0 = time.time()
        try:
            for step in steps:
                res = self.run_step(step)
                if step.get("op") == "exit":
                    break
        except Exception as e:
            status, err = "error", f"{type(e).__name__}: {e}"
            self.log(f"PLAN ERROR: {err}")
            self.rec("plan_error", error=err)
        finally:
            self.rec("session_end", status=status, error=err, shots=self.shot_seq, records=self.seq,
                     elapsed_ms=int((time.time() - t0) * 1000))
            self.cleanup(kill=True)
            done = {"status": status, "error": err, "shots": self.shot_seq,
                    "records": self.seq + 1, "trace": str(self.trace_path), "out": str(self.out),
                    "finished_utc": utc_now(), "elapsed_ms": int((time.time() - t0) * 1000)}
            (self.out / "agent_done.json").write_bytes((json.dumps(done, indent=2) + "\n").encode("utf-8"))
            self.log(f"p49 plan done status={status} shots={self.shot_seq} records={self.seq} err={err}")
        return 0 if status == "ok" else 1

    def run_interactive(self, ctl_dir: str) -> int:
        ctl = Path(ctl_dir)
        ctl.mkdir(parents=True, exist_ok=True)
        env = self.write_env()
        self.log(f"p49 ctl start session={env.get('session_id')} screen={env['screen']} user={env['user']} pid={env['pid']}")
        status, err = "ok", None
        try:
            # ready is written once the game window exists and has been positioned
            info = self.ensure_window(timeout=120.0)
            self.position_window()
            ready = {"pid": self.proc.pid if self.proc else None, "hwnd": self.hwnd,
                     "window": self.window_info(), "started_utc": utc_now()}
            (ctl / "ready.json").write_text(json.dumps(ready, indent=2), encoding="utf-8")
            processed = 0
            while True:
                cmd_path = ctl / "command.json"
                if not cmd_path.exists():
                    time.sleep(0.15)
                    continue
                try:
                    cmd = json.loads(cmd_path.read_text(encoding="utf-8"))
                except Exception:
                    time.sleep(0.2)
                    continue
                cid = int(cmd.get("id", 0))
                if cid <= processed:
                    time.sleep(0.15)
                    continue
                processed = cid
                shots_before = self.shot_seq
                rec_before = self.seq
                steps = cmd.get("steps", [])
                rstatus, rerr, infos = "ok", None, []
                t_bl = time.time()
                stop = False
                try:
                    for st in steps:
                        self.rec("ctl_step", id=cid, step=st)
                        res = self.run_step(st)
                        infos.append(res)
                        if st.get("op") == "exit":
                            stop = True
                            break
                except Exception as e:
                    rstatus, rerr = "error", f"{type(e).__name__}: {e}"
                    self.rec("ctl_error", id=cid, op=steps[-1].get("op") if steps else None, error=rerr)
                    self.log(f"CTL ERROR id={cid}: {rerr}")
                result = {"id": cid, "status": rstatus, "error": rerr,
                          "elapsed_ms": int((time.time() - t_bl) * 1000),
                          "shots": self.shot_seq - shots_before,
                          "records": self.seq - rec_before,
                          "proc_alive": bool(self.proc and self.proc.poll() is None),
                          "info": infos}
                tmp = ctl / f"result_{cid}.json.tmp"
                tmp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
                os.replace(tmp, ctl / f"result_{cid}.json")
                if stop or rstatus == "exit":
                    break
            (ctl / "ready.json").unlink(missing_ok=True)
        except Exception as e:
            status, err = "error", f"{type(e).__name__}: {e}"
            self.log(f"CTL FATAL: {err}")
            self.rec("plan_error", error=err)
        finally:
            self.rec("session_end", status=status, error=err, shots=self.shot_seq, records=self.seq)
            self.cleanup(kill=True)
            done = {"status": status, "error": err, "shots": self.shot_seq, "records": self.seq + 1,
                    "finished_utc": utc_now()}
            (self.out / "agent_done.json").write_bytes((json.dumps(done, indent=2) + "\n").encode("utf-8"))
            self.log(f"p49 ctl done status={status} shots={self.shot_seq} err={err}")
        return 0 if status == "ok" else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="p49 owner WARP capture agent")
    ap.add_argument("--mode", choices=["plan", "interactive"], default="plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--args", dest="game_args", default=DEFAULT_ARGS)
    ap.add_argument("--plan", help="JSON file with {steps:[...]} or bare array")
    ap.add_argument("--ctl", help="control directory for interactive mode")
    ap.add_argument("--max-shot-bytes", type=int, default=1048576)
    ap.add_argument("--capture-method", choices=["auto", "printwindow", "screen"], default="auto")
    ap.add_argument("--input-mode", choices=["auto", "sendinput", "postmessage", "both"], default="auto")
    ap.add_argument("--fresh-userdata", action="store_true",
                    help="before launching, delete the game's per-user save/config dirs (first-run state)")
    ap.add_argument("--seed-dir", default="",
                    help="directory of real in-game *.sav files to install before launch (seeded-save Continue route)")
    ap.add_argument("--sigs", default="", help="JSON file with named 16x9 luma reference signatures")
    a = ap.parse_args(argv)
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass
    agent = P49Capture(a.out, a.exe, a.game_args, max_shot_bytes=a.max_shot_bytes,
                    capture_method=a.capture_method, input_mode=a.input_mode, mode=a.mode,
                    fresh_userdata=a.fresh_userdata, sigs_file=a.sigs, seed_dir=a.seed_dir)
    if a.mode == "interactive":
        if not a.ctl:
            ap.error("--ctl required in interactive mode")
        agent.launch()
        return agent.run_interactive(a.ctl)
    if a.plan:
        plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    else:
        ap.error("--plan required in plan mode")
    steps = plan["steps"] if isinstance(plan, dict) else plan
    return agent.run_plan(steps)


if __name__ == "__main__":
    sys.exit(main())
