#!/usr/bin/env python3
"""One-shot session-2 diagnostic: window state + optional PostMessage click.

Run via Task Scheduler (/ru runneradmin /it) so it executes on the same
interactive desktop as the game.  Writes JSON to --out.
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import json
import sys
import time
from pathlib import Path

u = ctypes.windll.user32
u.SetProcessDPIAware()


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]


def win_info(h):
    buf = ctypes.create_unicode_buffer(256)
    u.GetWindowTextW(h, buf, 256)
    cls = ctypes.create_unicode_buffer(128)
    u.GetClassNameW(h, cls, 128)
    pid = wt.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    r = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    cr = wt.RECT()
    u.GetClientRect(h, ctypes.byref(cr))
    pt = wt.POINT(0, 0)
    u.ClientToScreen(h, ctypes.byref(pt))
    return {
        "hwnd": int(h), "title": buf.value, "class": cls.value, "pid": pid.value,
        "visible": bool(u.IsWindowVisible(h)), "enabled": bool(u.IsWindowEnabled(h)),
        "iconic": bool(u.IsIconic(h)), "rect": [r.left, r.top, r.right, r.bottom],
        "client": [cr.right, cr.bottom], "client_origin": [pt.x, pt.y],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, default=2448)
    ap.add_argument("--out", required=True)
    ap.add_argument("--post-click", default="", help="x,y to PostMessage WM_LBUTTONDOWN/UP")
    ap.add_argument("--post-double", action="store_true")
    ap.add_argument("--send-click", default="", help="x,y SendMessage WM_LBUTTONDOWN/UP")
    a = ap.parse_args()

    res = {"ts": time.time()}
    fg = u.GetForegroundWindow()
    res["foreground"] = win_info(fg) if fg else None
    res["active_window"] = int(u.GetActiveWindow() or 0)
    res["focus_hwnd"] = int(u.GetFocus() or 0)
    res["capture_hwnd"] = int(u.GetCapture() or 0)
    cur = wt.POINT()
    u.GetCursorPos(ctypes.byref(cur))
    res["cursor"] = [cur.x, cur.y]
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
    u.GetLastInputInfo(ctypes.byref(lii))
    res["last_input_tick"] = lii.dwTime
    res["tick_now"] = ctypes.windll.kernel32.GetTickCount()
    wins = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        pid = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value == a.pid:
            wins.append(win_info(h))
        return True

    u.EnumWindows(cb, 0)
    res["proc_windows"] = wins
    hwnd = wins[0]["hwnd"] if wins else 0
    ox, oy = wins[0]["client_origin"] if wins else (0, 0)

    WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0200, 0x0201, 0x0202
    MK_LBUTTON = 0x0001

    def post_click(x, y):
        lp = (y << 16) | (x & 0xFFFF)
        u.PostMessageW(hwnd, WM_MOUSEMOVE, 0, lp)
        time.sleep(0.15)
        u.PostMessageW(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lp)
        time.sleep(0.09)
        u.PostMessageW(hwnd, WM_LBUTTONUP, 0, lp)

    def send_click(x, y):
        lp = (y << 16) | (x & 0xFFFF)
        u.SendMessageW(hwnd, WM_MOUSEMOVE, 0, lp)
        time.sleep(0.15)
        u.SendMessageW(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lp)
        time.sleep(0.09)
        u.SendMessageW(hwnd, WM_LBUTTONUP, 0, lp)

    if a.post_click:
        x, y = [int(v) for v in a.post_click.split(",")]
        post_click(x, y)
        res["post_click"] = [x, y]
        if a.post_double:
            time.sleep(0.12)
            post_click(x, y)
            res["post_click"] += " (double)"
    if a.send_click:
        x, y = [int(v) for v in a.send_click.split(",")]
        send_click(x, y)
        res["send_click"] = [x, y]

    time.sleep(0.5)
    res["after"] = {
        "foreground": int(u.GetForegroundWindow() or 0),
        "cursor": [cur.x, cur.y],
    }
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
