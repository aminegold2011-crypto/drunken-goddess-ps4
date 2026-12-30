#!/usr/bin/env python3
"""Agent-13 (HELPER p49) — derived copy of agent-33's frozen driver.

Source: tools/rev/capture/p49_agent33_continue.py on branch agent-33/help-p49
at commit a3caaf1 (sha256
46f1d9936e52c4136ffd088740c44900b2231ef113303be1d014c4906d0f0e14).
Reused with attribution for an independent cross-VM replicate on a13; the
original file is untouched.  Minimal robustness changes (agent-13):

  1. resolve_choose_glass(): the frozen driver's "still on Choose" gate was
     ui_kind()'s 0.18 score to 086_drink_choose_mid.png.  Measured on a13
     (D3D11 WARP, 960x540): clean/unselected Choose frame 0.024-0.066,
     highlighted middle-glass frame 0.106, first pick-up frame (hand lifting
     the middle glass) 0.158, drink cutscene 0.581.  The 0.18 gate therefore
     called the 0.158 pick-up frame "choose" and run1 falsely failed although
     the glass had been chosen.  This copy uses a 0.14 gate plus a region
     check of the hot-pink middle "?" (462..502 x 222..272: r>160, r-g>100;
     cream "?" measures r~125, r-g~6) so it only confirms while the glass is
     actually selected, clicking the bottom "Choose" button (480,472) first
     with the agent-33 pink-"?" click (480,285) as fallback; every click is
     followed by fresh-frame polling.
  2. final_explore: after the search_bar_choose clicks, if the 25 s wait
     misses, up to 3 bounded advance clicks at (480,430) are tried with a
     12 s anchor poll each (covers a lingering dialogue / merchant bar).
  3. Post-stats / late-flow timing (evidence from agent-51 continue driver
     and agent-33 run1 trace): the post-round exploration frame is the same
     scene as p02 142/149 but the post-round camera/lighting differs, measured
     at 0.18-0.19 MAD (next candidate > 0.50), so post_round_explore and
     final_explore accept <= 0.25 in this copy (also in p49_agent13_bundle.py;
     published refs are still recorded with their raw score).  WARP pauses
     between LEVEL stats OK and exploration for 30-75 s, and pause/deception/
     title transitions take ~30 s, so post-stats waits are 60 s (+ one retry
     click + 45 s), pause/deception/to-title waits 45 s, title-after-autosave
     60 s and Continue 120 s.  Clicks, coordinates and screen order are
     unchanged from the agent-33 driver.

Everything else (transport, SendInput, PNG/BitBlt capture, anchors, scenario)
is byte-identical to the agent-33 driver.  The trace/env schemas are kept as
`dgps4.p49_agent33_*` on purpose so one independent verifier
(p49_agent13_bundle.py) can read both runs.

---------------------------------------------------------------------------
Agent-33 (HELPER p49): seeded-save "Continue" deep-capture driver for the
ORIGINAL shipping Windows exe (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe)
running under D3D11 WARP, 960x540 windowed.

Why a seeded save?
------------------
The fleet-wide fresh-launch full-flow scenario (owner full_flow.dsl on
a9/a37/a57, helper replays on a21/a51) reliably reaches the title / settings /
cutscene / round 1 board, but its long blind input bursts desync inside the bar
round and never reach the LEVEL result, the post-round exploration state and the
search (E -> Talk) branch.  This helper slice starts from a *real* in-game
autosave written by the original game at Level 1 Round 1 Turn 1
(GameData.sav, 2190 B) plus SystemData.sav (1866 B, language/legal/EULA state),
fresh-launches the original exe under WARP, clicks Continue, and then follows a
sig-gated path that reaches every p49 screen class in one run:

    health notice -> Alliance Arts splash -> title (Continue lit) ->
    Continue -> bar Level 1 Round 1 Turn 1 -> in-round pause -> settings
    General / Sound / Language -> resume -> Change / Lock In -> drink selection
    -> first-drink cutscene ("Hee hee, the first drink of the round.") ->
    Turn 2 board -> View Hand (Drunken Deception inspect "Double-Fist Lv. 1")
    -> Back -> Lock In x2 (Pick a Shot) -> card/glass pick -> second-drink
    cutscene ("Choose, Darling.") -> puke dialogue ("Hurk... Hurk...
    Bleeeurgh!") -> LEVEL tutorial popup with "Autosave Complete" -> LEVEL
    stats screen (OK) -> post-round exploration (autosave GameData.sav 3985 B)
    -> pause (Level 1 Round 2) -> Drunken Deception card grid -> Title Screen
    confirm dialog ("Return to the title screen? The current round will not be
    saved.") -> YES -> title -> Continue (post-round autosave) -> exploration
    -> pause/deception/back -> W-walk -> E Talk -> black fade -> talk dialogue
    ("Bottoms up.") -> bar toast/choose scene -> toast close-up dialogue ->
    back to exploration.

Every screenshot is a real desktop-DC BitBlt of the live game window; every
input is real SendInput (mouse + keyboard).  Golden anchors use the 4x4
block-luma signature (int(0.299R+0.587G+0.114B) per block; diff = fraction of
blocks with |delta| > 12) against the 32 p02 golden frames' signatures stored
compactly in analysis/rev/captures/p49_agent33/refs_p02_4x4.json.

Usage (host, e.g. session 0 / ssh):
    python tools/rev/capture/p49_agent33_continue.py ^
        --out C:\\dgps4-a33\\work\\p49_agent33_verify ^
        --seed-game C:\\path\\GameData.sav ^
        --seed-system C:\\path\\SystemData.sav

The host writes a PowerShell launcher in --out and registers a one-shot
scheduled task (runs as the console user with /IT so a visible D3D11 window can
exist in session 2), waits for <out>/agent_done.json, and prints the result.
Then verify independently:

    python tools/rev/capture/p49_agent33_continue.py --verify <out>

Seed acquisition (no game files are committed): reach the bar at Level 1
Round 1 Turn 1 in the original game (fresh launch -> New Game -> skip story ->
round start triggers "Autosave Complete") and copy
%USERPROFILE%\\AppData\\LocalLow\\AllianceArts\\PUKEY_GODDESS_SHOT_TRICK\\
GameData.sav (2190 B, sha256 03258026aa95d6279052c046d9e54fd169d243c592f564df1a4900935fae9193)
and SystemData.sav (1866 B, sha256 7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0).

Transport/PNG/Win32 helpers are a compact stdlib-only adaptation of the proven
p02 capture transport (agent-6/p02, docs/rev/capture.md).
"""
from __future__ import annotations

import argparse
import base64
import ctypes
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
if os.name == "nt":
    from ctypes import wintypes as wt
else:  # keep pure-Python helpers importable on Linux CI
    wt = None
from pathlib import Path

SCHEMA_TRACE = "dgps4.p49_agent33_trace/1"
SCHEMA_REFS = "dgps4.p49_agent33_refs/1"
SCHEMA_ENV = "dgps4.p49_agent33_env/1"
SCHEMA_DONE = "dgps4.p49_agent33_done/1"
SCHEMA_VERIFY = "dgps4.p49_agent33_verify/1"
DEFAULT_EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SEED_GAME_SHA256 = "03258026aa95d6279052c046d9e54fd169d243c592f564df1a4900935fae9193"
EXPECTED_SEED_SYSTEM_SHA256 = "7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0"
DEFAULT_ARGS = "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash"
REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_REFS = str(REPO_ROOT / "analysis" / "rev" / "captures" / "p49_agent33" / "refs_p02_4x4.json")
SAVE_REL = Path("AppData") / "LocalLow" / "AllianceArts" / "PUKEY_GODDESS_SHOT_TRICK"
MAX_SHOT_BYTES = 1048576
BLOCK = 4
DIFF_LUMA = 12

# Anchor expectations used both by the scenario (recording) and the verifier
# (independent re-check from PNGs on disk).  Every reference name is a p02
# golden frame captured at 960x540 (agent-6/p02 @ cd65c4ac).
ANCHOR_SPECS = {
    "title_continue": (["139_title_after_save_b.png"], 0.15),
    "bar_round1_turn1": (["057_bar_idle_1.png", "058_bar_viewhand.png"], 0.22),
    "pause_menu": (["127_ingame_pause4.png"], 0.12),
    "settings_general": (["129_ingame_settings2.png"], 0.12),
    "settings_language": (["012_settings_language.png"], 0.12),
    "drink_select": (["086_drink_choose_mid.png"], 0.18),
    "level_popup": (["118_after_fade.png"], 0.06),
    "level_stats_screen": (["121_after_level_ok2.png"], 0.06),
    "post_round_explore": (["142_continue_load3.png", "149_explore_w3.png"], 0.25),
    "deception_cards": (["144_deception_click_b.png"], 0.06),
    "to_title_confirm": (["137_to_title_dlg_b.png"], 0.06),
    "title_after_autosave": (["139_title_after_save_b.png"], 0.15),
    "continue_explore": (["142_continue_load3.png"], 0.12),
    "explore_walk": (["149_explore_w3.png"], 0.15),
    "search_talk": (["152_search_talk_d1.png"], 0.15),
    "search_talk_c4": (["157_search_talk_c4.png"], 0.10),
    "final_explore": (["142_continue_load3.png", "149_explore_w3.png"], 0.25),
}
REQUIRED_ANCHORS = list(ANCHOR_SPECS.keys())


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
# Image math: 4x4 block-luma signature + PNG decode/encode (stdlib only)
# ---------------------------------------------------------------------------
def rgb_sig_stats(rgb: bytes, w: int, h: int, block: int = BLOCK):
    """Return (sig, mean_block_luma, nonblack_pct).

    sig = per-block mean of int(0.299R+0.587G+0.114B), row-major over
    (h/block) x (w/block) blocks (same formula as the p02 references).
    nonblack_pct counts pixels with R+G+B > 24.
    """
    if w % block or h % block:
        raise ValueError(f"{w}x{h} not a multiple of {block}")
    stride = w * 3
    inv = 1.0 / (block * block)
    sig = []
    for by in range(0, h, block):
        rows = [rgb[(by + dy) * stride:(by + dy + 1) * stride] for dy in range(block)]
        for bx in range(0, w, block):
            r = g = b = 0
            base = bx * 3
            for row in rows:
                for dx in range(block):
                    o = base + dx * 3
                    r += row[o]
                    g += row[o + 1]
                    b += row[o + 2]
            sig.append(int((0.299 * r + 0.587 * g + 0.114 * b) * inv))
    nonblack = 0
    for y in range(h):
        row = rgb[y * stride:(y + 1) * stride]
        for o in range(0, len(row), 3):
            if row[o] + row[o + 1] + row[o + 2] > 24:
                nonblack += 1
    luma = sum(sig) / len(sig)
    return sig, luma, nonblack * 100.0 / (w * h)


def sig_diff(a: list[int], b: list[int]) -> float:
    """Fraction of 4x4 blocks whose mean luma differs by more than DIFF_LUMA."""
    if not a or not b or len(a) != len(b):
        return 1.0
    n = 0
    for x, y in zip(a, b):
        d = x - y
        if d > DIFF_LUMA or d < -DIFF_LUMA:
            n += 1
    return n / len(a)


def decode_png_pixels(path: Path):
    """Decode 8-bit RGB non-interlaced PNG -> (w, h, rows). Supports filters 0-4."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path}")
    pos = 8
    idat = bytearray()
    w = h = None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bd, ct, _cm, _fm, im = struct.unpack(">IIBBBBB", chunk)
            if bd != 8 or ct != 2 or im != 0:
                raise ValueError(f"unsupported PNG bd={bd} ct={ct} im={im}: {path}")
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
    if w is None:
        raise ValueError(f"missing IHDR: {path}")
    raw = zlib.decompress(bytes(idat))
    stride = w * 3
    rows = []
    prev = bytearray(stride)
    p = 0
    for _y in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(3, stride):
                line[i] = (line[i] + line[i - 3]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - 3] if i >= 3 else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - 3] if i >= 3 else 0
                b = prev[i]
                c = prev[i - 3] if i >= 3 else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        elif f != 0:
            raise ValueError(f"bad PNG filter {f}")
        rows.append(bytes(line))
        prev = line
    return w, h, rows


def rows_to_rgb(rows: list[bytes]) -> bytes:
    return b"".join(rows)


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


def downscale_rgb(rgb: bytes, w: int, h: int, scale: float):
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
                for _sx in range(sx0, sx1):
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


def encode_png_with_limit(rgb: bytes, w: int, h: int, max_bytes: int = MAX_SHOT_BYTES):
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
# Reference dataset
# ---------------------------------------------------------------------------
def load_refs(path) -> dict:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if doc.get("schema") != SCHEMA_REFS:
        raise ValueError(f"unexpected refs schema: {doc.get('schema')}")
    refs = {}
    for name, r in doc["refs"].items():
        raw = zlib.decompress(base64.b64decode(r["sig_zlib_b64"]))
        if sha256_bytes(raw) != r["sig_sha256"]:
            raise ValueError(f"ref sig hash mismatch: {name}")
        sig = list(raw)
        if len(sig) != r["sig_blocks"][0] * r["sig_blocks"][1]:
            raise ValueError(f"ref sig length mismatch: {name}")
        refs[name] = {"sig": sig, "sha256": r["sha256"], "bytes": r["bytes"],
                      "width": r["width"], "height": r["height"]}
    return {"doc": doc, "refs": refs}


def nearest_refs(sig, refs: dict, top: int = 5):
    scored = sorted((sig_diff(sig, r["sig"]), name) for name, r in refs.items())
    return ([{"ref": name, "score": round(s, 6)} for s, name in scored[:top]],
            (float(scored[0][0]), scored[0][1]))


def anchor_eval(sig, refs: dict, anchor: str):
    allowed, thresh = ANCHOR_SPECS[anchor]
    best = None
    for name in allowed:
        if name not in refs:
            raise KeyError(f"anchor ref missing from dataset: {name}")
        s = sig_diff(sig, refs[name]["sig"])
        if best is None or s < best[0]:
            best = (s, name)
    return {"anchor": anchor, "allowed": allowed, "threshold": thresh,
            "best_ref": best[1], "best_score": round(float(best[0]), 6),
            "ok": bool(best[0] <= thresh)}


# ---------------------------------------------------------------------------
# Win32 input + desktop capture (adapted from p02 capture agent, stdlib only)
# ---------------------------------------------------------------------------
if os.name == "nt":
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
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    user32.SetCursorPos.restype = wt.BOOL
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
    gdi32.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT]
    gdi32.GetDIBits.restype = ctypes.c_int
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
    INPUT_MOUSE = 0
    INPUT_KEYBOARD = 1
    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_EXTENDEDKEY = 0x0001
    MOUSEEVENTF_MOVE = 0x0001
    MOUSEEVENTF_ABSOLUTE = 0x8000
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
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


else:  # Win32 transport exists only on Windows
    user32 = gdi32 = kernel32 = None

KEYS = {
    "ENTER": (0x0D, False), "RETURN": (0x0D, False), "ESC": (0x1B, False), "ESCAPE": (0x1B, False),
    "SPACE": (0x20, False), "TAB": (0x09, False), "BACKSPACE": (0x08, False),
    "UP": (0x26, True), "DOWN": (0x28, True), "LEFT": (0x25, True), "RIGHT": (0x27, True),
    "SHIFT": (0x10, False), "CTRL": (0x11, False), "ALT": (0x12, False),
    "W": (0x57, False), "A": (0x41, False), "S": (0x53, False), "D": (0x44, False),
    "Q": (0x51, False), "E": (0x45, False), "O": (0x4F, False), "I": (0x49, False),
    "M": (0x4D, False), "F": (0x46, False), "R": (0x52, False),
    "C": (0x43, False), "V": (0x56, False), "B": (0x42, False),
    "1": (0x31, False), "2": (0x32, False), "3": (0x33, False), "4": (0x34, False),
    "5": (0x35, False), "6": (0x36, False), "7": (0x37, False), "8": (0x38, False),
    "9": (0x39, False), "0": (0x30, False), "F1": (0x70, False), "F10": (0x79, False),
}


class GameAgent:
    def __init__(self, out: Path, exe: str, game_args: str):
        self.out = out
        self.shots_dir = out / "shots"
        self.shots_dir.mkdir(parents=True, exist_ok=True)
        self.exe = exe
        self.game_args = game_args
        self.trace_path = out / "trace.jsonl"
        self.log_path = out / "agent.log"
        self.trace_fp = open(self.trace_path, "a", encoding="utf-8")
        self.seq = 0
        self.shot_seq = 0
        self.proc = None
        self.hwnd = None
        self.t0 = time.time()

    # -- logging / trace -------------------------------------------------
    def rec(self, rtype: str, **fields) -> dict:
        self.seq += 1
        r = {"schema": SCHEMA_TRACE, "seq": self.seq, "ts_utc": utc_now(),
             "t_ms": int(round((time.time() - self.t0) * 1000)), "type": rtype}
        r.update(fields)
        self.trace_fp.write(json.dumps(r, ensure_ascii=False) + "\n")
        self.trace_fp.flush()
        os.fsync(self.trace_fp.fileno())
        return r

    def log(self, msg: str) -> None:
        line = f"[{utc_now()}] {msg}"
        print(line, flush=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    # -- window ------------------------------------------------------------
    def _enum_windows(self):
        res = []

        def cb(hwnd, _lparam):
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

    def find_window(self):
        pid = self.proc.pid if self.proc else None
        cands = [w for w in self._enum_windows()
                 if w["pid"] == pid and w["visible"] and
                 (w["class"] == "UnrealWindow" or w["title"] in ("PUKEY GODDESS SHOT TRICK", "Drunken Goddess Reflux"))]
        if not cands:
            return None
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
        return {"hwnd": int(hwnd), "title": title.value, "class": cls.value,
                "window_rect": [wr.left, wr.top, wr.right, wr.bottom],
                "client_size": [cr.right - cr.left, cr.bottom - cr.top],
                "client_origin": [pt.x, pt.y], "iconic": bool(user32.IsIconic(hwnd))}

    def ensure_window(self, timeout: float = 120.0) -> dict:
        deadline = time.time() + timeout
        last_log = 0.0
        while time.time() < deadline:
            w = self.find_window()
            if w:
                self.hwnd = w["hwnd"]
                info = self.window_info(self.hwnd)
                self.rec("window_found", **info)
                self.log(f"window found hwnd=0x{self.hwnd:X} title={info['title']!r} client={info['client_size']}")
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
        ok = user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOSIZE | SWP_SHOWWINDOW)
        time.sleep(0.25)
        info = self.window_info(hwnd)
        self.rec("window_positioned", ok=bool(ok), **info)
        self.log(f"window positioned client={info['client_size']} origin={info['client_origin']}")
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
            self._send_key_raw(*KEYS["ALT"], hold_ms=40)
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.2)
            fg2 = user32.GetForegroundWindow()
            ok = (fg2 == hwnd)
        self.rec("focus", hwnd=int(hwnd), foreground_before=int(fg or 0),
                 foreground_after=int(fg2 or 0), ok=bool(ok))
        return ok

    def _ensure_focus(self) -> None:
        if self.hwnd and user32.GetForegroundWindow() == self.hwnd:
            return
        if not self.focus_window():
            raise RuntimeError("could not bring game window to foreground for SendInput")

    # -- capture -----------------------------------------------------------
    def grab_rgb(self):
        info = self.window_info(self.hwnd)
        w, h = info["client_size"]
        x0, y0 = info["client_origin"]
        if w <= 0 or h <= 0:
            raise RuntimeError(f"invalid client size {w}x{h}")
        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        if x0 < 0 or y0 < 0 or x0 + w > sw or y0 + h > sh:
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
        rgb = bgra_to_rgb(bgra, w, h)
        return {"rgb": rgb, "w": w, "h": h, "bgra_sha256": sha256_bytes(bgra)}

    # -- input -------------------------------------------------------------
    def _send_input(self, inp: INPUT) -> None:
        if user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) != 1:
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

    def key(self, name: str, hold_ms: int = 100, wait_ms: int = 0) -> None:
        self._ensure_focus()
        name = name.upper()
        if name not in KEYS:
            raise ValueError(f"unknown key {name!r}")
        vk, extended = KEYS[name]
        self._send_key_raw(vk, extended, hold_ms)
        self.rec("input", action="key", key=name, vk=vk, hold_ms=hold_ms, wait_ms=wait_ms, mode="sendinput")
        self.log(f"key {name} hold={hold_ms}ms wait={wait_ms}ms")
        if wait_ms:
            time.sleep(wait_ms / 1000.0)

    def hold(self, name: str, ms: int, sleep_ms: int = 0) -> None:
        self._ensure_focus()
        name = name.upper()
        vk, extended = KEYS[name]
        scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) & 0xFF
        flags = KEYEVENTF_EXTENDEDKEY if extended else 0
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
        self._send_input(inp)
        time.sleep(max(0.01, ms / 1000.0))
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)
        self._send_input(inp)
        self.rec("input", action="hold", key=name, vk=vk, ms=ms, sleep_ms=sleep_ms, mode="sendinput")
        self.log(f"hold {name} {ms}ms")
        if sleep_ms:
            time.sleep(sleep_ms / 1000.0)

    def click(self, x: int, y: int, wait_ms: int = 0) -> None:
        self._ensure_focus()
        info = self.window_info(self.hwnd)
        ox, oy = info["client_origin"]
        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        sx, sy = ox + x, oy + y
        ax = int(round(sx * 65535 / max(1, sw - 1)))
        ay = int(round(sy * 65535 / max(1, sh - 1)))
        user32.SetCursorPos(sx, sy)
        mv = INPUT(type=INPUT_MOUSE)
        mv.u.mi = MOUSEINPUT(dx=ax, dy=ay, mouseData=0, dwFlags=MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, time=0, dwExtraInfo=0)
        self._send_input(mv)
        time.sleep(0.05)
        for flag in (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP):
            mi = INPUT(type=INPUT_MOUSE)
            mi.u.mi = MOUSEINPUT(dx=ax, dy=ay, mouseData=0, dwFlags=flag, time=0, dwExtraInfo=0)
            self._send_input(mi)
            time.sleep(0.04)
        self.rec("input", action="click", x=x, y=y, screen_x=sx, screen_y=sy, button="left",
                 wait_ms=wait_ms, mode="sendinput")
        self.log(f"click client=({x},{y}) wait={wait_ms}ms")
        if wait_ms:
            time.sleep(wait_ms / 1000.0)

    def sleep(self, sec: float) -> None:
        time.sleep(sec)


class Run:
    def __init__(self, agent: GameAgent, refs_doc: dict):
        self.a = agent
        self.refs = refs_doc["refs"]
        self.anchors: dict[str, dict] = {}
        self.frame = None

    def grab(self) -> dict:
        raw = self.a.grab_rgb()
        sig, luma, nb = rgb_sig_stats(raw["rgb"], raw["w"], raw["h"])
        raw["sig"] = sig
        raw["luma"] = round(luma, 3)
        raw["nonblack_pct"] = round(nb, 3)
        self.frame = raw
        return raw

    def top(self, frame: dict | None = None, n: int = 5):
        f = frame or self.grab()
        top, best = nearest_refs(f["sig"], self.refs, top=n)
        return top, best

    def shot(self, tag: str, anchor: str | None = None, frame: dict | None = None) -> dict:
        f = frame or self.grab()
        png, cw, ch, scale = encode_png_with_limit(f["rgb"], f["w"], f["h"])
        self.a.shot_seq += 1
        safe_tag = re.sub(r"[^A-Za-z0-9_.-]+", "_", tag)[:64]
        fname = f"{self.a.shot_seq:03d}_{safe_tag}.png"
        fpath = self.a.shots_dir / fname
        fpath.write_bytes(png)
        top, best = self.top(f)
        rec = {
            "tag": tag, "file": f"shots/{fname}", "png_sha256": sha256_bytes(png),
            "png_bytes": len(png), "width": cw, "height": ch, "scale": scale,
            "source_width": f["w"], "source_height": f["h"],
            "bgra_sha256": f["bgra_sha256"],
            "luma": f["luma"], "nonblack_pct": f["nonblack_pct"],
            "nearest": best[1], "nearest_score": round(best[0], 6), "top5": top,
        }
        if anchor:
            ev = anchor_eval(f["sig"], self.refs, anchor)
            rec["anchor"] = ev
            prev = self.anchors.get(anchor)
            if prev is None or (ev["ok"] and not prev.get("ok")) or \
                    (ev["ok"] == prev.get("ok") and ev["best_score"] < prev.get("best_score", 1.0)):
                self.anchors[anchor] = {"tag": tag, "file": f"shots/{fname}", **ev}
        self.a.rec("screenshot", **rec)
        msg = (f"shot {fname} {cw}x{ch} {len(png)}B luma={f['luma']} nb={f['nonblack_pct']}% "
               f"nearest={best[1]}:{best[0]:.4f}")
        if anchor:
            ev = rec["anchor"]
            msg += f" anchor[{anchor}]={ev['best_ref']}:{ev['best_score']:.4f} ok={ev['ok']}"
        self.a.log(msg)
        return rec

    def click(self, x, y, wait_ms=0):
        self.a.click(x, y, wait_ms)

    def key(self, name, hold_ms=100, wait_ms=0):
        self.a.key(name, hold_ms, wait_ms)

    def hold(self, name, ms, sleep_ms=0):
        self.a.hold(name, ms, sleep_ms)

    def sleep(self, sec):
        self.a.sleep(sec)

    def wait_for(self, anchor: str, timeout_s: float, interval: float = 1.5,
                 label: str = ""):
        deadline = time.time() + timeout_s
        polls = 0
        t_start = time.time()
        last_ev = None
        last_frame = None
        while time.time() < deadline:
            if self.a.proc is not None and self.a.proc.poll() is not None:
                raise RuntimeError(f"game exited rc={self.a.proc.returncode} while waiting {label or anchor}")
            f = self.grab()
            last_frame = f
            ev = anchor_eval(f["sig"], self.refs, anchor)
            last_ev = ev
            polls += 1
            if ev["ok"]:
                self.a.rec("wait_anchor", anchor=anchor, polls=polls,
                           elapsed_ms=int((time.time() - t_start) * 1000),
                           best_ref=ev["best_ref"], best_score=ev["best_score"])
                self.a.log(f"wait_anchor[{anchor}] ok ref={ev['best_ref']} score={ev['best_score']:.4f} polls={polls}")
                return f, True, ev
            time.sleep(interval)
        return last_frame, False, last_ev


def _fail_wait(r: Run, anchor: str, timeout_s: float, ev: dict | None):
    tag = f"FAILED_wait_{anchor}"
    if r.frame is not None:
        r.shot(tag, None, r.frame)
    raise TimeoutError(f"wait_anchor {anchor} timed out after {timeout_s}s; last={ev}")


def boot_to_title(r: Run, timeout_s: float = 900.0) -> dict:
    """Wait through the startup health notice / splash screens to the title.

    With SystemData.sav present the first drawn screen is the black "A Request
    from Hell's Bar" health notice (measured luma ~7.4, nonblack ~5%); pressing
    ENTER dismisses it, then the Alliance Arts / logo splashes auto-advance to
    the title.  The notice is detected by its stats (full PNG sig is not in the
    p02 reference set) and dismissed at most 4 times (>=20 s apart).
    """
    t_start = time.time()
    deadline = t_start + timeout_s
    dismissed = 0
    last_dismiss = 0.0
    polls = 0
    while time.time() < deadline:
        if r.a.proc is not None and r.a.proc.poll() is not None:
            raise RuntimeError(f"game exited rc={r.a.proc.returncode} during boot")
        f = r.grab()
        polls += 1
        ev = anchor_eval(f["sig"], r.refs, "title_continue")
        if ev["ok"]:
            r.a.rec("boot_title", polls=polls, elapsed_ms=int((time.time() - t_start) * 1000),
                    best_ref=ev["best_ref"], best_score=ev["best_score"],
                    health_notice_dismissals=dismissed)
            return f
        now = time.time()
        if (now - t_start > 45.0 and 2.0 <= f["luma"] <= 15.0 and 1.5 <= f["nonblack_pct"] <= 15.0
                and (dismissed == 0 or now - last_dismiss > 20.0) and dismissed < 4):
            r.shot(f"boot_health_notice_{dismissed + 1}", None, f)
            r.key("ENTER", 100, 3000)
            dismissed += 1
            last_dismiss = time.time()
            continue
        time.sleep(2.0)
    if r.frame is not None:
        r.shot("FAILED_boot_title", None, r.frame)
    raise TimeoutError(f"title not reached within {timeout_s}s (polls={polls})")


def frame_region_mean(f: dict, x0: int, y0: int, x1: int, y1: int):
    rgb = f["rgb"]
    w = f["w"]
    sr = sg = sb = n = 0
    for y in range(y0, y1):
        row = y * w
        for x in range(x0, x1):
            o = (row + x) * 3
            sr += rgb[o]
            sg += rgb[o + 1]
            sb += rgb[o + 2]
            n += 1
    if not n:
        return 0.0, 0.0, 0.0
    return sr / n, sg / n, sb / n


def ui_kind(f: dict, refs: dict) -> str:
    """Classify the screen state relevant to the drink / glass phases.

    'choose'      = 3-glass Choose screen (golden 086_drink_choose_mid.png)
    'turn2_board' = Turn-2 preparation board (white "Level 1 Round 1 TURN 2"
                    brush banner at top right; the region mean is ~135-145
                    whether or not the Change / Lock In buttons are lit,
                    versus 25-65 on every other screen observed)
    'pick_shot'   = Turn-2 Pick-a-Shot card screen with hot-pink button
    'other'       = cutscene / dialogue / transition / card showcase
    """
    if anchor_eval(f["sig"], refs, "drink_select")["ok"]:
        return "choose"
    r, g, b = frame_region_mean(f, 700, 108, 935, 135)
    if 100.0 < r < 200.0 and 90.0 < g < 190.0 and 90.0 < b < 190.0 \
            and abs(r - g) < 40.0 and abs(r - b) < 40.0:
        return "turn2_board"
    r, g, b = frame_region_mean(f, 850, 405, 915, 430)
    if r > 170.0 and (r - g) > 90.0 and (b - g) > 25.0:
        return "pick_shot"
    return "other"


def wait_kind(r: Run, wanted, timeout_s: float, interval: float = 1.2):
    """Poll ui_kind until it is one of wanted (or level_popup appears)."""
    deadline = time.time() + timeout_s
    k = None
    while time.time() < deadline:
        f = r.grab()
        k = ui_kind(f, r.refs)
        if k in wanted:
            return f, k
        if anchor_eval(f["sig"], r.refs, "level_popup")["ok"]:
            return f, "level_popup"
        time.sleep(interval)
    return r.frame, k


def resolve_choose_glass(r: Run, prefix: str) -> None:
    """Drive a 3-glass Choose screen until the middle glass is taken.

    agent-13: 0.14 gate + selected-glass region check + "Choose" button.

    Scores measured on a13 for 086_drink_choose_mid.png: unselected Choose
    screen 0.024-0.066, highlighted middle glass 0.106, first pick-up frame
    (hand holding the glass) 0.158, drink cutscene 0.581.  Interpretation:
      * best_score <= 0.14  -> still on the Choose UI (selected or not);
      * best_score >  0.14  -> pick-up/dialogue/cutscene started, done.
    The highlighted middle "?" is hot pink (region 462..502 x 222..272 mean
    ~182-190/38-42/76-82) while the unselected "?" is cream (~124-126/
    118-120/107-109); the region check guards against clicking Confirm when
    the selection was toggled off by a swallowed click.
    """
    def on_choose_ui() -> bool:
        return anchor_eval(r.frame["sig"], r.refs, "drink_select")["best_score"] <= 0.14

    def poll_left(polls: int, interval: float) -> bool:
        for _ in range(polls):
            if not on_choose_ui():
                return True
            r.sleep(interval)
            r.grab()
        return not on_choose_ui()

    def selected() -> bool:
        rr, gg, _bb = frame_region_mean(r.frame, 462, 222, 502, 272)
        return rr > 160.0 and (rr - gg) > 100.0

    for attempt in range(1, 6):
        if not selected():
            r.click(480, 360, 2200)
            tag = f"{prefix}_glass_click" if attempt == 1 else f"{prefix}_glass_click_{attempt}"
            r.shot(tag)
            if poll_left(1, 1.0):
                return
        if not selected():
            r.sleep(0.8)
            r.grab()
            if not selected():
                continue  # click was swallowed / toggled off; reselect
        if attempt % 2 == 1:
            # Natural confirm: bottom-centre "Choose" button (x 316..644, y 451..494)
            r.click(480, 472, 2400)
            r.shot(f"{prefix}_choose_button")
        else:
            # agent-33 fallback: pink middle "?" click
            r.click(480, 285, 2400)
            r.shot(f"{prefix}_confirm_click_{attempt}")
        if poll_left(2, 1.5):
            return
        r.shot(f"{prefix}_still_choose_{attempt}")
    r.shot(f"{prefix}_FAILED_choose_stuck")
    raise TimeoutError(f"{prefix}: Choose UI did not accept the middle-glass selection")


def resolve_pick_shot(r: Run, prefix: str, timeout_s: float = 30.0) -> str:
    """Drive the Turn-2 Pick-a-Shot card presentation.

    Returns 'choose' when the flow hands over to a 3-glass Choose screen,
    otherwise 'pick_shot' once the screen leaves the Pick-a-Shot UI.
    """
    r.click(480, 245, 1800)
    r.shot(f"{prefix}_pick_1")
    k = ui_kind(r.frame, r.refs)
    if k == "choose":
        return "choose"
    if k == "other":
        return "pick_shot"
    r.click(865, 415, 2500)
    r.shot(f"{prefix}_pick_2")
    k = ui_kind(r.frame, r.refs)
    if k == "choose":
        return "choose"
    if k == "other":
        return "pick_shot"
    r.click(480, 355, 1500)
    r.shot(f"{prefix}_pick_3")
    k = ui_kind(r.frame, r.refs)
    if k == "choose":
        return "choose"
    if k == "other":
        # run1 timing: the card frame drops away to the shelf glasses phase;
        # the bottom-center click completes the pick-up.
        r.click(480, 479, 2800)
        r.shot(f"{prefix}_pick_4")
        return "choose" if ui_kind(r.frame, r.refs) == "choose" else "pick_shot"
    for j in range(3):
        r.click(480, 479, 2500)
        r.shot(f"{prefix}_pick_retry_{j + 1}")
        k = ui_kind(r.frame, r.refs)
        if k == "choose":
            return "choose"
        if k == "other":
            return "pick_shot"
    r.shot(f"{prefix}_FAILED_pick_stuck")
    raise TimeoutError(f"{prefix}: Pick-a-Shot UI did not complete (kind={k})")


def resolve_glass_selection(r: Run, prefix: str, timeout_s: float = 60.0) -> str:
    """Wait for and drive the glass-selection UI after the Turn-2 Lock In.

    Handles both presentations observed in the original exe:
      * 'pick_shot' (run1): pink Pick-a-Shot card screen -> resolve_pick_shot;
        if that hands over to a Choose screen, resolve_choose_glass.
      * 'other' card cinematic (run2): the card showcase with hand / frame
        ("Feel free to blame") precedes the Turn-2 Choose screen; a neutral
        (480,300) click advances it after 4 s; the loop then drives 'choose'.
      * 'turn2_board': the Lock In click was swallowed; click it again.
    """
    deadline = time.time() + timeout_s
    other_since = None
    board_since = None
    while time.time() < deadline:
        f = r.grab()
        k = ui_kind(f, r.refs)
        if k == "choose":
            resolve_choose_glass(r, prefix)
            return "choose"
        if k == "pick_shot":
            res = resolve_pick_shot(r, prefix)
            if res != "choose":
                return "pick_shot"
            resolve_choose_glass(r, prefix + "_choose")
            return "pick_shot+choose"
        if k == "turn2_board":
            other_since = None
            if board_since is None:
                board_since = time.time()
            elif time.time() - board_since > 2.5:
                r.click(860, 430, 2500)
                r.shot(f"{prefix}_board_lockin")
                board_since = time.time()
            else:
                time.sleep(0.8)
            continue
        board_since = None
        if other_since is None:
            other_since = time.time()
        elif time.time() - other_since > 4.0:
            r.click(480, 300, 1800)
            r.shot(f"{prefix}_card_advance")
            other_since = time.time()
        else:
            time.sleep(1.0)
    if r.frame is not None:
        r.shot(f"{prefix}_FAILED_no_ui")
    raise TimeoutError(f"{prefix}: no glass-selection UI appeared within {timeout_s}s")


def advance_until_kind(r: Run, target_kinds, max_clicks: int = 16,
                       click_xy=(480, 430), prefix: str | None = None):
    """Advance drink / dialogue cutscenes until ui_kind is in target_kinds.

    Checks the live frame BEFORE every click so a target screen is never
    clicked through, and returns (frame, kind).
    """
    tagged = {1: "a", 2: "b", 3: "c", 5: "d", 8: "e", 11: "f", 14: "g"}
    for i in range(1, max_clicks + 1):
        f = r.grab()
        k = ui_kind(f, r.refs)
        if k in target_kinds:
            return f, k
        if anchor_eval(f["sig"], r.refs, "level_popup")["ok"]:
            return f, "level_popup"
        r.click(click_xy[0], click_xy[1], 2200 if i <= 3 else 1800)
        if prefix and i in tagged:
            r.shot(f"{prefix}_{tagged[i]}")
            k2 = ui_kind(r.frame, r.refs)
            if k2 in target_kinds:
                return r.frame, k2
            if anchor_eval(r.frame["sig"], r.refs, "level_popup")["ok"]:
                return r.frame, "level_popup"
        if i >= 6 and i % 3 == 0:
            r.sleep(1.5)
    f = r.grab()
    return f, ui_kind(f, r.refs)


def _board_lockin(r: Run, prefix: str):
    """Click Lock In on a turn board until ui_kind leaves 'turn2_board'."""
    k = "turn2_board"
    for j in range(3):
        r.click(860, 430, 2500)
        r.shot(f"{prefix}_lockin_{j + 1}")
        k = ui_kind(r.frame, r.refs)
        if k != "turn2_board":
            return k
        r.sleep(1.2)
    return k


def advance_to_level_popup(r: Run, max_turns: int = 4, max_clicks: int = 30,
                           prefix: str = "finish"):
    """Advance the drink / dialogue cutscenes until the LEVEL tutorial popup
    ("Autosave Complete", golden 118_after_fade.png) appears.

    WARP timing and the chosen glass change how many turns the round takes:
    run1 reached the popup right after Turn 2, while a fast standalone run
    reached a Turn 3 board (with the Challenge Bonus combo display).  Every
    pre-click frame is classified, so a live turn board (Lock In) or glass
    selection UI is driven instead of blindly clicking (480,430) through it.
    """
    tagged = {1: "adv1", 3: "adv2", 5: "adv3", 8: "puke_a", 10: "puke_b",
              12: "puke_c", 14: "dlg_a2", 16: "dlg_b2", 18: "dlg_c2"}
    for turn in range(1, max_turns + 1):
        entered_ui = None
        for i in range(1, max_clicks + 1):
            f = r.grab()
            ev = anchor_eval(f["sig"], r.refs, "level_popup")
            if ev["ok"]:
                return f, True, ev
            k = ui_kind(f, r.refs)
            if k in ("choose", "pick_shot", "turn2_board"):
                entered_ui = k
                break
            r.click(480, 430, 1900 if i <= 12 else 1500)
            if turn == 1 and i in tagged:
                r.shot(tagged[i])
                ev = anchor_eval(r.frame["sig"], r.refs, "level_popup")
                if ev["ok"]:
                    return r.frame, True, ev
            if i >= 13 and i % 3 == 0:
                r.sleep(2.0)
        if entered_ui == "choose":
            resolve_glass_selection(r, f"{prefix}_choose_{turn}", timeout_s=60.0)
            r.sleep(2.0)
            r.shot(f"{prefix}_after_choose_{turn}")
            continue
        if entered_ui == "pick_shot":
            resolve_glass_selection(r, f"{prefix}_pick_{turn}", timeout_s=60.0)
            r.sleep(2.0)
            r.shot(f"{prefix}_after_pick_{turn}")
            continue
        if entered_ui == "turn2_board":
            f = r.grab()
            r.shot(f"{prefix}_turn{turn}_board", None, f)
            k2 = _board_lockin(r, f"{prefix}_turn{turn}")
            if k2 == "turn2_board":
                # Combo / Challenge Bonus display: acknowledge once, retry.
                r.click(698, 375, 1600)
                r.shot(f"{prefix}_turn{turn}_ack")
                k2 = ui_kind(r.frame, r.refs)
                if k2 == "turn2_board":
                    r.click(860, 430, 2500)
                    r.shot(f"{prefix}_turn{turn}_lockin_retry")
                    k2 = ui_kind(r.frame, r.refs)
            if k2 == "turn2_board":
                r.shot(f"{prefix}_FAILED_board_stuck")
                raise TimeoutError(f"{prefix}: turn {turn} board did not leave after Lock In")
            if k2 in ("choose", "pick_shot"):
                res = resolve_glass_selection(r, f"{prefix}_turn{turn}", timeout_s=60.0)
                r.shot(f"{prefix}_turn{turn}_after_{res.replace('+', '_')}")
            r.sleep(2.0)
            r.shot(f"{prefix}_turn{turn}_after_lockin")
            continue
        # Exhausted max_clicks without any recognised UI; fall back to waiting.
        return r.wait_for("level_popup", timeout_s=60.0, interval=1.5, label="level_popup")
    f = r.grab()
    ev = anchor_eval(f["sig"], r.refs, "level_popup")
    if ev["ok"]:
        return f, True, ev
    r.shot(f"{prefix}_FAILED_no_popup")
    raise TimeoutError(f"{prefix}: level popup not reached after {max_turns} turns")


def wait_anchor_strict(r: Run, anchor: str, max_score: float, timeout_s: float,
                       interval: float = 2.5, label: str | None = None):
    """Poll until an anchor's best score is <= max_score (tighter than the
    recorded ANCHOR_SPECS threshold).  Fresh WARP loads can briefly show a
    mid-fade frame whose nearest reference is still the target at ~0.21, so
    the loose 0.22 bar threshold alone is not a safe gate to send inputs."""
    deadline = time.time() + timeout_s
    last = None
    while time.time() < deadline:
        f = r.grab()
        ev = anchor_eval(f["sig"], r.refs, anchor)
        last = ev
        if ev["best_score"] <= max_score:
            r.a.rec("wait_anchor_strict", anchor=anchor, label=label or anchor,
                    max_score=max_score, best_ref=ev["best_ref"],
                    best_score=ev["best_score"], ok=True)
            return f, True, ev
        time.sleep(interval)
    r.a.rec("wait_anchor_strict", anchor=anchor, label=label or anchor,
            max_score=max_score, last=last, ok=False)
    return (r.frame if r.frame is not None else r.grab()), False, last


def scenario(r: Run):
    a = r.a
    launch_info = {
        "host": platform.node(), "user": os.environ.get("USERNAME"),
        "python": sys.version, "screen": [user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)],
    }
    a.log(f"session start host={launch_info['host']} user={launch_info['user']} screen={launch_info['screen']}")

    # 1. boot to title (dismiss health notice) -> title with Continue lit
    f = boot_to_title(r, timeout_s=900.0)
    r.shot("title_continue", "title_continue", f)
    r.sleep(1.0)

    # 2. Continue -> load -> bar Level 1 Round 1 Turn 1
    r.click(479, 356, 1200)
    f, ok, ev = wait_anchor_strict(r, "bar_round1_turn1", 0.12, timeout_s=180.0,
                                   interval=2.5, label="bar")
    if not ok:
        # harmless confirm/advance click then keep waiting
        r.click(480, 356, 1500)
        f, ok, ev = wait_anchor_strict(r, "bar_round1_turn1", 0.12, timeout_s=90.0,
                                       interval=2.5, label="bar2")
    if not ok:
        _fail_wait(r, "bar_round1_turn1", 180.0, ev)
    r.shot("bar_round1_turn1", "bar_round1_turn1", f)
    r.sleep(2.0)
    r.shot("bar_round1_turn1_b", "bar_round1_turn1")

    # 3. In-round pause + settings tabs (mirrors interactive run 014-022)
    r.key("ESC", 90, 1800)
    r.shot("pause_open")
    r.sleep(2.0)
    f, ok, ev = r.wait_for("pause_menu", timeout_s=45.0, interval=1.2, label="pause")
    if not ok:
        _fail_wait(r, "pause_menu", 15.0, ev)
    r.shot("pause_menu", "pause_menu", f)

    r.click(640, 263, 2200)
    f, ok, ev = r.wait_for("settings_general", timeout_s=30.0, interval=1.2, label="settings_general")
    if not ok:
        _fail_wait(r, "settings_general", 15.0, ev)
    r.shot("settings_general", "settings_general", f)
    r.sleep(1.0)
    r.shot("settings_general_b", "settings_general")

    r.click(482, 156, 1800)
    r.shot("settings_sound")
    r.sleep(1.0)

    r.click(749, 156, 1800)
    f, ok, ev = r.wait_for("settings_language", timeout_s=30.0, interval=1.2, label="settings_language")
    if not ok:
        _fail_wait(r, "settings_language", 15.0, ev)
    r.shot("settings_language", "settings_language", f)
    r.sleep(1.0)
    r.shot("settings_language_b", "settings_language")

    r.click(810, 450, 1600)
    r.shot("back_to_pause")
    r.sleep(1.0)
    r.click(810, 450, 2500)
    r.shot("pause_closed")
    r.sleep(1.5)
    f, ok, ev = wait_anchor_strict(r, "bar_round1_turn1", 0.12, timeout_s=20.0,
                                   interval=1.2, label="bar_resumed")
    if ok:
        r.shot("bar_resumed", "bar_round1_turn1", f)

    # 4. Round 1: hand/deck/change -> Lock In x2 -> drink selection
    r.click(855, 265, 1500)
    r.shot("bar_view_hand")
    r.click(680, 323, 1800)
    r.shot("bar_deck_click")
    r.click(110, 432, 1800)
    r.shot("bar_change_click")
    r.key("ENTER", 100, 1800)
    r.shot("bar_enter1")
    r.click(480, 430, 1800)
    r.shot("bar_click_panel")
    r.key("ENTER", 90, 1200)
    r.shot("tut_e1")
    r.click(870, 441, 2500)
    r.shot("after_lockin1")
    r.sleep(2.0)
    r.shot("after_lockin1_b")
    r.click(860, 430, 2500)
    r.shot("lockin2")
    r.sleep(2.0)
    f, ok, ev = wait_anchor_strict(r, "drink_select", 0.14, timeout_s=45.0,
                                   interval=1.5, label="drink_select")
    if not ok:
        _fail_wait(r, "drink_select", 30.0, ev)
    r.shot("drink_select", "drink_select", f)
    r.sleep(1.5)

    # 5. Drink selection: Choose screen -> middle glass -> confirm, checked
    #    against the live frame after every click (WARP timing varies).
    resolve_choose_glass(r, "drink")
    a.rec("glass_ui", phase="first_drink", kind="choose")
    r.sleep(1.5)
    r.shot("after_drink1_a")
    r.sleep(2.0)
    r.shot("after_drink1_b")
    r.sleep(2.0)
    r.shot("after_drink1_c")
    # Advance the first-drink dialogue/animation until the Turn-2 board.
    f, k = advance_until_kind(r, ("turn2_board", "pick_shot"), max_clicks=16,
                              click_xy=(480, 430), prefix="after_drink")
    if k not in ("turn2_board", "pick_shot"):
        r.shot("FAILED_after_drink_no_board")
        raise TimeoutError(f"after_drink: Turn 2 board not reached within 16 clicks (kind={k})")
    r.shot("turn2_board_ready", None, f)
    a.rec("ui_kind", phase="after_first_drink", kind=k)

    # 6. Turn 2: View Hand (Drunken Deception inspect) -> Back -> Lock In x2
    if k == "turn2_board":
        r.click(860, 265, 2000)
        r.shot("turn2_viewhand")
        r.sleep(1.0)
        r.shot("turn2_viewhand_b")
        r.click(812, 449, 2000)
        r.shot("after_viewhand_back")
        r.sleep(2.0)
        r.shot("turn2_ready")
        r.click(860, 430, 2500)
        r.shot("turn2_after_lockin")
        r.sleep(2.0)
        r.shot("turn2_lockin_wait")
        r.click(860, 430, 2500)
        r.shot("turn2_lockin_click2")
    else:
        r.click(860, 430, 2500)
        r.shot("turn2_lockin_click2")
    second_ui = resolve_glass_selection(r, "turn2", timeout_s=60.0)
    a.rec("glass_ui", phase="turn2", kind=second_ui)
    r.sleep(2.0)
    r.shot("turn2_cutscene_a")
    r.sleep(2.0)
    r.shot("turn2_cutscene_b")
    r.sleep(2.0)
    r.shot("turn2_cutscene_c")

    # 7. Puke / dialogue advance -> LEVEL tutorial popup (Autosave Complete)
    f, ok, ev = advance_to_level_popup(r, max_turns=4, max_clicks=30)
    if not ok:
        _fail_wait(r, "level_popup", 40.0, ev)
    r.shot("level_popup", "level_popup", f)
    r.sleep(1.5)
    r.shot("level_popup_b", "level_popup")

    # 8. LEVEL stats screen -> post-round exploration (autosave written)
    r.click(479, 361, 2000)
    f, ok, ev = r.wait_for("level_stats_screen", timeout_s=45.0, interval=1.2, label="level_stats")
    if not ok:
        _fail_wait(r, "level_stats_screen", 45.0, ev)
    r.shot("level_stats_screen", "level_stats_screen", f)
    r.sleep(1.5)
    r.shot("level_stats_screen_b", "level_stats_screen")
    r.click(479, 367, 2500)
    f, ok, ev = r.wait_for("post_round_explore", timeout_s=60.0, interval=1.5, label="post_round_explore")
    if not ok:
        r.click(479, 367, 1500)
        f, ok, ev = r.wait_for("post_round_explore", timeout_s=45.0, interval=1.5, label="post_round_explore2")
    if not ok:
        _fail_wait(r, "post_round_explore", 60.0, ev)
    r.shot("post_round_explore", "post_round_explore", f)
    a.rec("save_state", phase="post_round", saves=save_state(Path.home() / SAVE_REL))

    # 9. Post-round pause -> Drunken Deception grid -> Title Screen confirm
    r.key("ESC", 90, 1800)
    r.shot("post_pause_open")
    r.sleep(2.0)
    f, ok, ev = r.wait_for("pause_menu", timeout_s=45.0, interval=1.2, label="post_pause")
    if not ok:
        _fail_wait(r, "pause_menu", 45.0, ev)
    r.shot("post_round_pause", "pause_menu", f)

    r.click(640, 205, 2500)
    r.shot("deception_click")
    f, ok, ev = r.wait_for("deception_cards", timeout_s=45.0, interval=1.2, label="deception_cards")
    if not ok:
        _fail_wait(r, "deception_cards", 45.0, ev)
    r.shot("deception_cards", "deception_cards", f)
    r.click(810, 450, 2500)
    r.shot("after_deception_back")

    r.click(640, 322, 3000)
    f, ok, ev = r.wait_for("to_title_confirm", timeout_s=45.0, interval=1.2, label="to_title_confirm")
    if not ok:
        _fail_wait(r, "to_title_confirm", 45.0, ev)
    r.shot("to_title_confirm", "to_title_confirm", f)
    r.sleep(1.5)
    r.shot("to_title_confirm_b", "to_title_confirm")

    r.click(479, 300, 4000)
    r.shot("title_after_save")
    r.sleep(3.0)
    f, ok, ev = r.wait_for("title_after_autosave", timeout_s=60.0, interval=1.5, label="title_after_autosave")
    if not ok:
        _fail_wait(r, "title_after_autosave", 60.0, ev)
    r.shot("title_after_autosave", "title_after_autosave", f)

    # 10. Continue from post-round autosave -> exploration
    r.click(479, 356, 1500)
    f, ok, ev = r.wait_for("continue_explore", timeout_s=120.0, interval=2.0, label="continue_explore")
    if not ok:
        _fail_wait(r, "continue_explore", 120.0, ev)
    r.shot("continue_explore", "continue_explore", f)
    r.sleep(2.0)
    r.shot("continue_explore_b", "continue_explore")

    # 11. Exploration pause -> Drunken Deception -> Back -> ESC -> W walk -> E Talk
    r.key("ESC", 90, 3200)
    r.shot("explore_pause")
    r.click(640, 205, 2500)
    r.shot("explore_deception_click")
    f, ok, ev = r.wait_for("deception_cards", timeout_s=45.0, interval=1.2, label="explore_deception")
    if not ok:
        _fail_wait(r, "deception_cards", 45.0, ev)
    r.shot("explore_deception", "deception_cards", f)
    r.click(810, 450, 2500)
    r.shot("explore_after_deception_back")
    r.key("ESC", 90, 2500)
    r.shot("resumed_after_esc")

    r.hold("W", 1500, 1000)
    r.shot("explore_w1", "explore_walk")
    r.hold("W", 2200, 1000)
    r.shot("explore_w2", "explore_walk")
    r.hold("W", 2200, 1000)
    r.shot("explore_w3", "explore_walk")
    r.key("E", 90, 2000)
    r.shot("search_talk_fade")
    r.sleep(1.0)
    r.shot("search_talk_fade_b")
    r.sleep(3.0)
    r.shot("search_talk_fade_c")
    # E -> black loading fade -> talk scene took up to ~140 s under a33 WARP in
    # run1; poll with generous headroom.
    f, ok, ev = r.wait_for("search_talk", timeout_s=300.0, interval=2.0, label="search_talk")
    if not ok:
        _fail_wait(r, "search_talk", 300.0, ev)
    r.shot("search_talk", "search_talk", f)

    # 12. Talk dialogue advance -> bar Choose screen -> toast sequence -> explore
    r.click(480, 300, 1600)
    r.shot("search_talk_c1")
    r.click(480, 300, 1600)
    r.shot("search_talk_c2")
    r.click(480, 300, 1600)
    r.shot("search_talk_c3")
    r.click(480, 300, 1600)
    r.shot("search_talk_c4", "search_talk_c4")
    if not r.anchors.get("search_talk_c4", {}).get("ok"):
        for i in range(4):
            r.click(480, 300, 1600)
            r.shot(f"search_talk_c4_retry{i+1}", "search_talk_c4")
            if r.anchors.get("search_talk_c4", {}).get("ok"):
                break
    if not r.anchors.get("search_talk_c4", {}).get("ok"):
        raise TimeoutError(f"search_talk_c4 anchor failed: {r.anchors.get('search_talk_c4')}")

    r.click(479, 476, 2200)
    r.shot("search_bar_choose1")
    r.click(479, 380, 2000)
    r.shot("search_bar_choose2")
    r.click(479, 476, 2500)
    r.shot("search_bar_choose3")
    r.click(479, 476, 2500)
    r.shot("search_bar_choose4")
    r.click(479, 476, 2500)
    r.shot("search_bar_choose5")
    r.sleep(2.0)
    f, ok, ev = r.wait_for("final_explore", timeout_s=60.0, interval=1.5, label="final_explore")
    if not ok:
        # agent-13: a lingering dialogue / merchant bar can delay the return to
        # exploration; bounded advance clicks, re-checking the anchor each time.
        for j in range(1, 4):
            r.click(480, 430, 2500)
            r.shot(f"final_explore_retry{j}")
            f, ok, ev = r.wait_for("final_explore", timeout_s=20.0, interval=1.5, label="final_explore")
            if ok:
                break
    if not ok:
        _fail_wait(r, "final_explore", 60.0, ev)
    r.shot("final_explore", "final_explore", f)

    return {"anchors": r.anchors}


# ---------------------------------------------------------------------------
# Save state helpers
# ---------------------------------------------------------------------------
def save_state(save_dir: Path) -> dict:
    out = {}
    for name in ("GameData.sav", "SystemData.sav"):
        p = save_dir / name
        if p.exists():
            out[name] = {"size": p.stat().st_size, "sha256": sha256_file(str(p)),
                         "mtime_ns": p.stat().st_mtime_ns}
        else:
            out[name] = None
    return out


# ---------------------------------------------------------------------------
# Inner worker (runs in the interactive console session via scheduled task)
# ---------------------------------------------------------------------------
def inner_main(args) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "shots").mkdir(parents=True, exist_ok=True)
    refs_doc = load_refs(args.refs)
    save_dir = Path.home() / SAVE_REL
    save_dir.mkdir(parents=True, exist_ok=True)
    backup = out / "backup"
    backup.mkdir(exist_ok=True)
    for name in ("GameData.sav", "SystemData.sav"):
        src = save_dir / name
        if src.exists():
            shutil.copy2(src, backup / name)

    seed_game_sha = sha256_file(args.seed_game)
    seed_system_sha = sha256_file(args.seed_system)
    if not args.allow_any_seed:
        if seed_game_sha != EXPECTED_SEED_GAME_SHA256:
            raise SystemExit(f"seed GameData.sav sha256 mismatch: {seed_game_sha} != {EXPECTED_SEED_GAME_SHA256} "
                             f"(use --allow-any-seed to override)")
        if seed_system_sha != EXPECTED_SEED_SYSTEM_SHA256:
            raise SystemExit(f"seed SystemData.sav sha256 mismatch: {seed_system_sha} != {EXPECTED_SEED_SYSTEM_SHA256} "
                             f"(use --allow-any-seed to override)")

    agent = GameAgent(out, args.exe, args.game_args)
    env = {
        "schema": SCHEMA_ENV, "captured_utc": utc_now(),
        "host": platform.node(), "windows": platform.platform(),
        "python": sys.version, "python_executable": sys.executable,
        "user": os.environ.get("USERNAME"), "userprofile": str(Path.home()),
        "screen": [user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)],
        "exe": args.exe, "exe_sha256": sha256_file(args.exe) if os.path.isfile(args.exe) else None,
        "exe_bytes": os.path.getsize(args.exe) if os.path.isfile(args.exe) else None,
        "game_args": args.game_args, "refs": str(Path(args.refs).resolve()),
        "refs_sha256": sha256_file(args.refs),
        "seed_game_src": str(Path(args.seed_game).resolve()),
        "seed_system_src": str(Path(args.seed_system).resolve()),
        "seed_game_sha256": seed_game_sha, "seed_game_bytes": os.path.getsize(args.seed_game),
        "seed_system_sha256": seed_system_sha, "seed_system_bytes": os.path.getsize(args.seed_system),
        "max_shot_bytes": MAX_SHOT_BYTES, "argv": sys.argv,
    }
    (out / "env.json").write_text(json.dumps(env, indent=2), encoding="utf-8")
    status = "ok"
    error = None
    result = {}
    pre_saves = None
    try:
        shutil.copy2(args.seed_game, save_dir / "GameData.sav")
        shutil.copy2(args.seed_system, save_dir / "SystemData.sav")
        pre_saves = save_state(save_dir)
        agent.rec("seed_installed", save_dir=str(save_dir), pre_saves=pre_saves)
        agent.log(f"seed installed pre_saves={json.dumps(pre_saves)}")

        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass
        if not os.path.isfile(args.exe):
            raise FileNotFoundError(args.exe)
        if sha256_file(args.exe) != EXPECTED_EXE_SHA256:
            raise RuntimeError(f"exe sha256 mismatch: {sha256_file(args.exe)} != {EXPECTED_EXE_SHA256}")
        cwd = os.path.dirname(args.exe)
        launch_argv = [args.exe] + args.game_args.split()
        agent.rec("process_launch", argv=launch_argv, cwd=cwd)
        agent.log(f"launching {subprocess.list2cmdline(launch_argv)}")
        agent.proc = subprocess.Popen(launch_argv, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        agent.rec("process_started", pid=agent.proc.pid)
        agent.ensure_window(120.0)
        agent.position_window()
        if not agent.focus_window():
            agent.log("initial focus_window returned False; will retry before inputs")
        r = Run(agent, refs_doc)
        result = scenario(r)
        result["anchors_all_ok"] = bool(r.anchors) and all(v.get("ok") for v in r.anchors.values()) and \
            all(k in r.anchors and r.anchors[k].get("ok") for k in REQUIRED_ANCHORS)
        result["missing_anchors"] = [k for k in REQUIRED_ANCHORS if k not in r.anchors]
        if not result["anchors_all_ok"]:
            status = "error"
            error = f"anchor failures: {[k for k in REQUIRED_ANCHORS if not r.anchors.get(k, {}).get('ok')]}"
    except Exception as e:
        status = "error"
        error = f"{type(e).__name__}: {e}"
        agent.log(f"SCENARIO FAILED: {error}")
        agent.rec("scenario_error", error=error)
    finally:
        try:
            post_saves = save_state(save_dir)
            copy_dir = out / "post_saves"
            copy_dir.mkdir(exist_ok=True)
            for name in ("GameData.sav", "SystemData.sav"):
                p = save_dir / name
                if p.exists():
                    shutil.copy2(p, copy_dir / name)
            agent.rec("save_state", phase="final", pre_saves=pre_saves, post_saves=post_saves)
            result["post_saves"] = post_saves
        except Exception as e:
            agent.log(f"post save copy failed: {e}")
        try:
            if agent.proc is not None and agent.proc.poll() is None:
                agent.log(f"terminating game pid={agent.proc.pid}")
                agent.proc.terminate()
                try:
                    agent.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    agent.proc.kill()
                agent.rec("process_terminated", pid=agent.proc.pid, rc=agent.proc.poll())
        except Exception as e:
            agent.log(f"terminate failed: {e}")
        agent.rec("session_end", status=status, error=error, shots=agent.shot_seq, records=agent.seq)
        done = {"schema": SCHEMA_DONE, "status": status, "error": error, "shot_count": agent.shot_seq,
                "record_count": agent.seq, "out": str(out), "finished_utc": utc_now(), **result}
        (out / "agent_done.json").write_text(json.dumps(done, indent=2), encoding="utf-8")
        if agent.trace_fp and not agent.trace_fp.closed:
            agent.trace_fp.close()
    return 0 if status == "ok" else 2


# ---------------------------------------------------------------------------
# Host launcher (session 0 -> scheduled task in console session)
# ---------------------------------------------------------------------------
def _ps_quote(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def host_launch(args) -> int:
    out = Path(args.out).resolve()
    if out.exists() and (out / "agent_done.json").exists():
        if not args.force:
            print(f"refusing to overwrite existing run (agent_done.json present): {out} (use --force)", file=sys.stderr)
            return 2
        for name in ("trace.jsonl", "agent.log", "agent_done.json", "env.json", "agent_stdout.log", "run_launcher.ps1"):
            p = out / name
            if p.exists():
                p.unlink()
        sh = out / "shots"
        if sh.exists():
            shutil.rmtree(sh)
    out.mkdir(parents=True, exist_ok=True)
    (out / "shots").mkdir(exist_ok=True)
    script = str(Path(__file__).resolve())
    log_file = out / "agent_stdout.log"
    inner_args = [
        "--inner", "--out", str(out),
        "--seed-game", str(Path(args.seed_game).resolve()),
        "--seed-system", str(Path(args.seed_system).resolve()),
        "--refs", str(Path(args.refs).resolve()),
        "--exe", str(Path(args.exe).resolve()),
        "--game-args", args.game_args,
    ]
    if args.allow_any_seed:
        inner_args.append("--allow-any-seed")
    arg_line = " ".join("'" + a.replace("'", "''") + "'" for a in inner_args)
    ps1 = out / "run_launcher.ps1"
    ps1.write_text(
        "$ErrorActionPreference = 'Stop'\r\n"
        f"& {_ps_quote(sys.executable)} {_ps_quote(script)} {arg_line} *> {_ps_quote(str(log_file))}\r\n"
        "exit $LASTEXITCODE\r\n",
        encoding="utf-8",
    )
    task = args.task_name
    tr = f'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{ps1}"'
    r = subprocess.run(["schtasks.exe", "/create", "/tn", task, "/tr", tr, "/sc", "ONCE", "/st", "23:59",
                        "/ru", args.session_user, "/it", "/rl", "HIGHEST", "/f"], capture_output=True, text=True)
    if r.returncode != 0:
        print("schtasks /create failed:", r.stdout, r.stderr, file=sys.stderr)
        return 2
    r = subprocess.run(["schtasks.exe", "/run", "/tn", task], capture_output=True, text=True)
    if r.returncode != 0:
        print("schtasks /run failed:", r.stdout, r.stderr, file=sys.stderr)
        return 2
    print(f"launched task {task}; out={out}; waiting for agent_done.json (timeout {args.timeout}s)...", flush=True)
    done_path = out / "agent_done.json"
    deadline = time.time() + args.timeout
    last = 0.0
    while time.time() < deadline:
        if done_path.exists():
            try:
                done = json.loads(done_path.read_text(encoding="utf-8"))
            except Exception:
                time.sleep(0.5)
                continue
            print(json.dumps(done, indent=2))
            return 0 if done.get("status") == "ok" else 1
        if time.time() - last > 30:
            last = time.time()
            trace = out / "trace.jsonl"
            recs = sum(1 for _ in open(trace, encoding="utf-8", errors="ignore")) if trace.exists() else 0
            print(f"[{utc_now()}] waiting... trace_records={recs}", flush=True)
        time.sleep(1.0)
    print("TIMEOUT waiting for inner worker; see", out / "agent_stdout.log", file=sys.stderr)
    return 2


# ---------------------------------------------------------------------------
# Verifier (independent re-check of a run directory from its PNGs + trace)
# ---------------------------------------------------------------------------
def verify_run(out: Path, refs_path: str | None = None) -> dict:
    problems = []
    out = Path(out)
    done = json.loads((out / "agent_done.json").read_text(encoding="utf-8")) if (out / "agent_done.json").exists() else None
    env = json.loads((out / "env.json").read_text(encoding="utf-8")) if (out / "env.json").exists() else None
    if not done:
        problems.append("missing agent_done.json")
    elif done.get("status") != "ok":
        problems.append(f"run status={done.get('status')} error={done.get('error')}")
    if not env:
        problems.append("missing env.json")
    else:
        if env.get("exe_sha256") != EXPECTED_EXE_SHA256:
            problems.append(f"exe_sha256 mismatch: {env.get('exe_sha256')}")
        if env.get("seed_game_sha256") != EXPECTED_SEED_GAME_SHA256:
            problems.append(f"seed_game_sha256 mismatch: {env.get('seed_game_sha256')}")
        if env.get("seed_system_sha256") != EXPECTED_SEED_SYSTEM_SHA256:
            problems.append(f"seed_system_sha256 mismatch: {env.get('seed_system_sha256')}")
    if refs_path is None:
        refs_path = env.get("refs") if env else DEFAULT_REFS
        if not refs_path or not Path(refs_path).exists():
            refs_path = DEFAULT_REFS
    refs_doc = load_refs(refs_path)
    refs = refs_doc["refs"]
    trace_path = out / "trace.jsonl"
    records = []
    if not trace_path.exists():
        problems.append("missing trace.jsonl")
    else:
        for i, line in enumerate(trace_path.read_text(encoding="utf-8").splitlines(), 1):
            try:
                records.append(json.loads(line))
            except Exception as e:
                problems.append(f"trace line {i}: invalid json: {e}")
    shots = [r for r in records if r.get("type") == "screenshot"]
    inputs = [r for r in records if r.get("type") == "input"]
    if len(shots) < 40:
        problems.append(f"too few screenshots: {len(shots)}")
    anchors_found = {}
    matched_refs = set()
    max_bytes = 0
    for rec in shots:
        f = out / rec["file"]
        if not f.exists():
            problems.append(f"missing shot file {rec['file']}")
            continue
        data = f.read_bytes()
        max_bytes = max(max_bytes, len(data))
        if len(data) > MAX_SHOT_BYTES:
            problems.append(f"shot {rec['file']} exceeds 1 MiB: {len(data)}")
        if sha256_bytes(data) != rec.get("png_sha256"):
            problems.append(f"sha256 mismatch for {rec['file']}")
        try:
            w, h, rows = decode_png_pixels(f)
        except Exception as e:
            problems.append(f"decode failed {rec['file']}: {e}")
            continue
        if (w, h) != (rec.get("width"), rec.get("height")):
            problems.append(f"dimension mismatch {rec['file']}: png {w}x{h} vs trace {rec.get('width')}x{rec.get('height')}")
        rgb = rows_to_rgb(rows)
        if rec.get("scale") == 1.0 and (w, h) == (960, 540):
            sig, luma, nb = rgb_sig_stats(rgb, w, h)
            top, best = nearest_refs(sig, refs, 3)
            if best[1] != rec.get("nearest") or abs(best[0] - rec.get("nearest_score", -1)) > 2e-4:
                problems.append(f"nearest mismatch {rec['file']}: recomputed {best[1]}:{best[0]:.6f} vs trace {rec.get('nearest')}:{rec.get('nearest_score')}")
            if abs(luma - rec.get("luma", -1)) > 0.05:
                problems.append(f"luma mismatch {rec['file']}: recomputed {luma:.3f} vs trace {rec.get('luma')}")
            if abs(nb - rec.get("nonblack_pct", -1)) > 0.05:
                problems.append(f"nonblack mismatch {rec['file']}: recomputed {nb:.3f} vs trace {rec.get('nonblack_pct')}")
            anch = rec.get("anchor")
            if anch:
                key = anch.get("anchor")
                if key not in ANCHOR_SPECS:
                    problems.append(f"unknown anchor key {key} in {rec['file']}")
                else:
                    ev = anchor_eval(sig, refs, key)
                    if abs(ev["best_score"] - anch.get("best_score", -1)) > 2e-4 or ev["best_ref"] != anch.get("best_ref"):
                        problems.append(f"anchor recompute mismatch {key} in {rec['file']}: {ev} vs {anch}")
                    if ev["ok"] != anch.get("ok"):
                        problems.append(f"anchor ok mismatch {key} in {rec['file']}")
                    prev = anchors_found.get(key)
                    if prev is None or (ev["ok"] and not prev.get("ok")) or \
                            (ev["ok"] == prev.get("ok") and ev["best_score"] < prev.get("best_score", 1.0)):
                        anchors_found[key] = {"tag": rec["tag"], "file": rec["file"], **ev}
                    if ev["ok"]:
                        matched_refs.add(ev["best_ref"])
        else:
            if rec.get("anchor"):
                problems.append(f"anchor {rec['anchor'].get('anchor')} was recorded on a downscaled shot {rec['file']} (scale={rec.get('scale')})")
    for key in REQUIRED_ANCHORS:
        a = anchors_found.get(key)
        if not a:
            problems.append(f"required anchor missing from trace: {key}")
        elif not a["ok"]:
            problems.append(f"required anchor FAILED: {key} {a['best_ref']}:{a['best_score']} > {a['threshold']}")
    clicks = [i for i in inputs if i.get("action") == "click"]
    # Sanity floor against a scenario truncated before the late stages: the
    # scenario has 39 click call sites (some in loops) and issues ~54 clicks
    # cleanly; the complete run4 recorded 57 (final_explore retries), while
    # the partial runs stopped at 17/30/36 clicks.
    if len(clicks) < 45:
        problems.append(f"too few clicks recorded: {len(clicks)}")
    if not any(i.get("action") == "hold" and i.get("key") == "W" for i in inputs):
        problems.append("no W hold recorded")
    if not any(i.get("action") == "key" and i.get("key") == "E" for i in inputs):
        problems.append("no E key recorded")
    if any(i.get("mode") != "sendinput" for i in inputs):
        problems.append("non-SendInput input recorded")
    seed_rec = next((r for r in records if r.get("type") == "seed_installed"), None)
    save_recs = [r for r in records if r.get("type") == "save_state"]
    post_rec = next((r for r in reversed(save_recs) if r.get("phase") == "final"), None)
    save_changed = False
    if not seed_rec or not post_rec or not post_rec.get("post_saves") or not post_rec["post_saves"].get("GameData.sav"):
        problems.append("missing post-run save_state")
    else:
        post_g = post_rec["post_saves"]["GameData.sav"]
        pre_g = (seed_rec.get("pre_saves") or {}).get("GameData.sav")
        if pre_g and post_g["sha256"] == pre_g["sha256"]:
            problems.append("GameData.sav unchanged after round (expected autosave rewrite)")
        else:
            save_changed = True
    distinct_anchor_refs = sorted(matched_refs)
    if len(distinct_anchor_refs) < 12:
        problems.append(f"too few distinct golden anchor refs matched: {len(distinct_anchor_refs)}")
    report = {
        "schema": SCHEMA_VERIFY, "verified_utc": utc_now(), "out": str(out),
        "ok": not problems, "problems": problems,
        "shot_count": len(shots), "input_count": len(inputs), "click_count": len(clicks),
        "max_shot_bytes": max_bytes,
        "exe_sha256": env.get("exe_sha256") if env else None,
        "seed_game_sha256": env.get("seed_game_sha256") if env else None,
        "seed_system_sha256": env.get("seed_system_sha256") if env else None,
        "refs_sha256": sha256_file(refs_path) if refs_path and Path(refs_path).exists() else None,
        "anchors": anchors_found,
        "missing_anchors": [k for k in REQUIRED_ANCHORS if k not in anchors_found],
        "distinct_anchor_refs": distinct_anchor_refs,
        "save_changed_after_round": save_changed,
        "post_saves": (post_rec or {}).get("post_saves"),
    }
    (out / "verify_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


# ---------------------------------------------------------------------------
# Offline self-test (no game needed)
# ---------------------------------------------------------------------------
def self_test() -> int:
    # 4x4 block signature on a synthetic 8x8 RGB image: left 4x4 black, right 4x4 white
    w = h = 8
    rgb = bytearray(w * h * 3)
    for y in range(4):
        for x in range(4):
            o = (y * w + x) * 3
            rgb[o:o + 3] = b"\x10\x20\x30"
    # right half white
    for y in range(h):
        for x in range(4, 8):
            o = (y * w + x) * 3
            rgb[o:o + 3] = b"\xff\xff\xff"
    sig, luma, nb = rgb_sig_stats(bytes(rgb), w, h)
    assert sig == [29, 255, 0, 255], sig  # top-left colored 4x4 block, rest left black; right white
    assert abs(sig_diff(sig, sig)) == 0.0
    assert sig_diff(sig, [255, 0, 255, 0]) == 1.0
    png = encode_png_rgb(bytes(rgb), w, h)
    tmp = Path(os.environ.get("TEMP", ".")) / f"p49_agent33_selftest_{os.getpid()}.png"
    try:
        tmp.write_bytes(png)
        dw, dh, rows = decode_png_pixels(tmp)
        assert (dw, dh) == (w, h)
        sig2, luma2, nb2 = rgb_sig_stats(rows_to_rgb(rows), dw, dh)
        assert sig2 == sig and abs(luma2 - luma) < 1e-9 and abs(nb2 - nb) < 1e-9
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    if Path(DEFAULT_REFS).exists():
        doc = load_refs(DEFAULT_REFS)
        assert len(doc["refs"]) >= 30, len(doc["refs"])
        missing = [n for allowed, _t in ANCHOR_SPECS.values() for n in allowed if n not in doc["refs"]]
        assert not missing, f"anchor refs missing from dataset: {missing}"
        print(f"self-test ok: sig/PNG roundtrip + {len(doc['refs'])} refs loaded from {DEFAULT_REFS} "
              f"(all {len(ANCHOR_SPECS)} anchor specs resolve)")
    else:
        print("self-test ok: sig/PNG roundtrip (refs file not present)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="p49 agent-13 seeded-Continue deep capture (agent-33 driver derivative)")
    ap.add_argument("--out", help="run output directory")
    ap.add_argument("--seed-game", help="GameData.sav seed (Round 1 Turn 1 autosave, 2190 B)")
    ap.add_argument("--seed-system", help="SystemData.sav seed (1866 B)")
    ap.add_argument("--refs", default=DEFAULT_REFS, help="refs_p02_4x4.json")
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--game-args", default=DEFAULT_ARGS)
    ap.add_argument("--inner", action="store_true", help="run the capture worker (scheduled task)")
    ap.add_argument("--verify", nargs="?", const="__FROM_OUT__", default=None, help="verify an output directory")
    ap.add_argument("--self-test", action="store_true", help="run offline signature/PNG self-test")
    ap.add_argument("--task-name", default="DG_P49_A13_CONTINUE")
    ap.add_argument("--session-user", default="runneradmin")
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--allow-any-seed", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if a.verify is not None:
        target = a.out if a.verify == "__FROM_OUT__" else a.verify
        if not target:
            ap.error("--verify requires a directory or --out")
        rep = verify_run(Path(target), a.refs if a.refs != DEFAULT_REFS else None)
        print(json.dumps({k: rep[k] for k in ("ok", "problems", "shot_count", "input_count",
                                              "max_shot_bytes", "distinct_anchor_refs",
                                              "missing_anchors", "save_changed_after_round")}, indent=2))
        return 0 if rep["ok"] else 1
    if not a.out:
        ap.error("--out is required")
    if a.inner:
        if not a.seed_game or not a.seed_system:
            ap.error("--inner requires --seed-game and --seed-system")
        return inner_main(a)
    if not a.seed_game or not a.seed_system:
        ap.error("--seed-game and --seed-system are required on host")
    if not Path(a.seed_game).is_file() or not Path(a.seed_system).is_file():
        ap.error("seed files not found")
    return host_launch(a)


if __name__ == "__main__":
    sys.exit(main())
