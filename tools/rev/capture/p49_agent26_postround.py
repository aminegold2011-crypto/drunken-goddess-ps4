#!/usr/bin/env python3
"""agent-26 (helper p49): post-round autosave late-flow capture driver.

Launches the ORIGINAL shipping executable under D3D11 WARP (960x540, session 2
via the p02 scheduled-task harness), installs a real in-game autosave produced by
the original game after the Level 1 Round 1 result screen (GameData.sav 3983 B,
sha256 7dd9ed04d5e52ee05418696e34b30eaf6b0ef8d02f5b48d2319f3da3481e4853) and
captures the post-round / pause / settings / search-branch lead-up with closed-loop
signature-gated real SendInput events:

  boot -> health notice -> splash -> title (Continue lit)
  -> Continue -> post-round exploration (142/149)
  -> ESC pause menu (127) -> Settings General (129) / Sound / Language (012)
  -> back -> Drunken Deception cards (144) -> back
  -> Title Screen confirm (137) -> YES -> title (139) -> Continue -> exploration
  -> ESC pause -> Drunken Deception (144) -> back -> ESC resume
  -> ESC -> W holds x3 walk to Fam Soule exploration spot (golden 149_explore_w3)
  (stops before pressing E; the E-Talk / search bar choose / result segment is
  agent-11's slice)

Every probe/screenshot is a real BitBlt of the live game client area taken by
the p02 interactive capture agent and classified against the 32 curated p02
golden reference PNGs with the documented 4x4 block-luma signature
(240x135 blocks, score = fraction of blocks with |d| > 12, calibrated in
docs/rev/capture.md / agent-33 / agent-51 reports).  No frame is synthesized.

Runtime dependency (not duplicated on this helper branch)
---------------------------------------------------------
The p02 capture harness (branch agent-6/p02 @ cd65c4ac) must be extracted at a
local directory and passed with --p02-tools (containing
dg_capture_interactive.py + dg_capture_agent.py + run_in_session.ps1) and
--golden-dir (containing golden_manifest.json + shots/*.png, 32 golden refs).

Usage
-----
::

    python tools/rev/capture/p49_agent26_postround.py --launch ^
        --out  C:\\dgps4-a26\\work\\p49a26\\run1\\out ^
        --ctl  C:\\dgps4-a26\\work\\p49a26\\run1\\ctl ^
        --p02-tools C:\\dgps4-a26\\work\\p49a26\\p02ref\\tools\\rev\\capture ^
        --golden-dir C:\\dgps4-a26\\work\\p49a26\\p02ref\\analysis\\rev\\captures ^
        --seed-game C:\\dgps4-a26\\work\\p49a26\\seed\\GameData_postround.sav ^
        --seed-system C:\\dgps4-a26\\work\\p49a26\\seed\\SystemData.sav

Stdlib only (Python 3.10+).  Writes raw PNGs + p02 trace.jsonl/env.json to
--out, and its own driver_log.jsonl / driver_state.json.  Raw PNGs stay outside
the repo; p49_agent26_publish.py turns a raw run into the committed text-only
bundle (base64 PNGs + sha256 + manifest + 4x4 reference signatures).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_EXE = (r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries"
               r"\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
SAVE_DIR = Path(r"C:\Users\runneradmin\AppData\LocalLow\AllianceArts"
                r"\PUKEY_GODDESS_SHOT_TRICK")
GAME_SAVE = "GameData.sav"
SYSTEM_SAVE = "SystemData.sav"
DEFAULT_PYTHON = r"C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe"

SIG_BLOCK = 4
SIG_DIFF_LUMA = 12

# p02 golden reference names (analysis/rev/captures/shots of branch agent-6/p02)
R_TITLE_CONTINUE = "139_title_after_save_b.png"
R_CONTINUE_EXPLORE = "142_continue_load3.png"
R_PAUSE = "127_ingame_pause4.png"
R_SETTINGS_GEN = "129_ingame_settings2.png"
R_SETTINGS_LANG = "012_settings_language.png"
R_DECEPTION = "144_deception_click_b.png"
R_TITLE_CONFIRM = "137_to_title_dlg_b.png"
R_EXPLORE_W3 = "149_explore_w3.png"
R_TITLE_DISABLED = "006_video_05.png"


class StageError(RuntimeError):
    pass


class CtlError(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# PNG decode -> 4x4 block-luma signature + frame stats (independent impl.)
# ---------------------------------------------------------------------------
def decode_png_rgb(path: Path) -> tuple[int, int, bytes]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path}")
    pos = 8
    idat = bytearray()
    w = h = ct = None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bd, ct, _cm, _fm, im = struct.unpack(">IIBBBBB", chunk)
            if bd != 8 or im != 0 or ct not in (2, 6):
                raise ValueError(f"unsupported PNG format bd={bd} ct={ct} im={im}: {path}")
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
    if w is None:
        raise ValueError(f"missing IHDR: {path}")
    bpp = 3 if ct == 2 else 4
    stride = w * bpp
    raw = zlib.decompress(bytes(idat))
    out = bytearray(w * h * 3)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        elif f != 0:
            raise ValueError(f"bad PNG filter {f}: {path}")
        prev = line
        if bpp == 3:
            out[y * w * 3:(y + 1) * w * 3] = line
        else:
            base = y * w * 3
            for x in range(w):
                o = x * 4
                out[base + x * 3] = line[o]
                out[base + x * 3 + 1] = line[o + 1]
                out[base + x * 3 + 2] = line[o + 2]
    return w, h, bytes(out)


def block_sig(rgb: bytes, w: int, h: int, bs: int = SIG_BLOCK) -> tuple[list[int], int, int]:
    """4x4 block mean luma signature (240x135 blocks for 960x540)."""
    bw, bh = w // bs, h // bs
    sig = [0] * (bw * bh)
    inv = 1.0 / (bs * bs)
    row_bytes = w * 3
    for by in range(bh):
        y0 = by * bs
        idx = by * bw
        for bx in range(bw):
            base = y0 * row_bytes + bx * bs * 3
            r = g = b = 0
            for dy in range(bs):
                o = base + dy * row_bytes
                for dx in range(bs):
                    q = o + dx * 3
                    r += rgb[q]
                    g += rgb[q + 1]
                    b += rgb[q + 2]
            sig[idx + bx] = int((0.299 * r + 0.587 * g + 0.114 * b) * inv)
    return sig, bw, bh


def grid_sig(rgb: bytes, w: int, h: int, cols: int = 16, rows: int = 9) -> list[float]:
    """16x9 cell mean-luma grid (60x60 px cells) used as a secondary metric."""
    cw, ch = w // cols, h // rows
    inv = 1.0 / (cw * ch)
    grid = []
    for gy in range(rows):
        for gx in range(cols):
            r = g = b = 0
            for y in range(gy * ch, (gy + 1) * ch):
                o = y * w * 3 + gx * cw * 3
                for x in range(cw):
                    q = o + x * 3
                    r += rgb[q]
                    g += rgb[q + 1]
                    b += rgb[q + 2]
            grid.append(round((0.299 * r + 0.587 * g + 0.114 * b) * inv, 2))
    return grid


def sig_diff(a: list[int], b: list[int]) -> float:
    if len(a) != len(b) or not a:
        return 1.0
    changed = 0
    for x, y in zip(a, b):
        if abs(x - y) > SIG_DIFF_LUMA:
            changed += 1
    return changed / len(a)


def grid_mad(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 255.0
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def frame_stats(rgb: bytes, w: int, h: int) -> dict:
    """p02-compatible stats: 77/150/29 luma, sampled every 2nd pixel, lit>24."""
    n = total = lit = 0
    sumsq = 0.0
    step = 2
    row_bytes = w * 3
    for y in range(0, h, step):
        base = y * row_bytes
        for x in range(0, w, step):
            o = base + x * 3
            luma = (77 * rgb[o] + 150 * rgb[o + 1] + 29 * rgb[o + 2]) >> 8
            total += luma
            sumsq += luma * luma
            if luma > 24:
                lit += 1
            n += 1
    mean = total / n
    var = max(0.0, sumsq / n - mean * mean)
    return {"mean_luma": round(mean, 3), "std_luma": round(var ** 0.5, 3),
            "lit_ratio": round(lit / n, 5)}


class RefBank:
    def __init__(self, shots_dir: Path, cache_path: Path | None = None):
        self.sigs: dict[str, list[int]] = {}
        self.grids: dict[str, list[float]] = {}
        cache = {}
        if cache_path and cache_path.exists():
            try:
                cache = json.loads(cache_path.read_text(encoding="utf-8"))
            except Exception:
                cache = {}
        dirty = False
        files = sorted(shots_dir.glob("*.png"))
        if len(files) < 10:
            raise StageError(f"golden reference dir {shots_dir} has only {len(files)} PNGs")
        for p in files:
            sha = sha256_file(p)
            c = cache.get(p.name)
            if isinstance(c, dict) and c.get("sha256") == sha:
                self.sigs[p.name] = c["sig"]
                self.grids[p.name] = c["grid"]
            else:
                w, h, rgb = decode_png_rgb(p)
                sig, _bw, _bh = block_sig(rgb, w, h)
                self.sigs[p.name] = sig
                self.grids[p.name] = grid_sig(rgb, w, h)
                cache[p.name] = {"sha256": sha, "sig": sig, "grid": self.grids[p.name]}
                dirty = True
        if cache_path and dirty:
            try:
                cache_path.write_text(json.dumps(cache), encoding="utf-8")
            except Exception:
                pass

    def classify(self, sig: list[int], grid: list[float]) -> list[dict]:
        out = []
        for name, ref_sig in self.sigs.items():
            out.append({"ref": name, "score": round(sig_diff(sig, ref_sig), 6),
                        "mad": round(grid_mad(grid, self.grids[name]), 3)})
        out.sort(key=lambda d: (d["score"], d["mad"]))
        return out


# ---------------------------------------------------------------------------
# p02 interactive agent control client
# ---------------------------------------------------------------------------
class Ctl:
    def __init__(self, ctl_dir: Path, timeout: float = 240.0):
        self.ctl = ctl_dir
        self.timeout = timeout
        self.cid = 0
        st = self.ctl / "_id.txt"
        if st.exists():
            try:
                self.cid = int(st.read_text(encoding="utf-8").strip())
            except Exception:
                self.cid = 0
        for p in self.ctl.glob("result_*.json"):
            try:
                self.cid = max(self.cid, int(p.stem.split("_")[1]))
            except Exception:
                pass

    def send(self, steps: list[dict], timeout: float | None = None) -> dict:
        self.cid += 1
        cid = self.cid
        cmd = {"id": cid, "steps": steps}
        tmp = self.ctl / "command.json.tmp"
        tmp.write_text(json.dumps(cmd), encoding="utf-8")
        for _ in range(60):
            try:
                os.replace(tmp, self.ctl / "command.json")
                break
            except PermissionError:
                time.sleep(0.15)
        else:
            raise CtlError("could not publish command.json")
        res_path = self.ctl / f"result_{cid}.json"
        deadline = time.time() + (timeout if timeout is not None else self.timeout)
        while time.time() < deadline:
            if res_path.exists():
                d = json.loads(res_path.read_text(encoding="utf-8"))
                (self.ctl / "_id.txt").write_text(str(cid), encoding="utf-8")
                if d.get("status") not in ("ok", "exit"):
                    raise CtlError(f"ctl id={cid} status={d.get('status')} error={d.get('error')}")
                return d
            time.sleep(0.15)
        raise CtlError(f"TIMEOUT waiting for {res_path}")


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------
class Driver:
    def __init__(self, out_dir: Path, ctl_dir: Path, refs: RefBank):
        self.out = out_dir
        self.shots_dir = out_dir / "shots"
        self.refs = refs
        self.ctl = Ctl(ctl_dir)
        self.state_path = out_dir / "driver_state.json"
        if self.state_path.exists():
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
        else:
            self.state = {"schema": "dgps4.agent26.p49_postround_state/1",
                          "created_utc": utc_now(), "stages": {}, "curated": []}
        self.state.setdefault("stages", {})
        self.state.setdefault("curated", [])
        self.log_path = out_dir / "driver_log.jsonl"
        self.events = 0

    def ev(self, kind: str, **fields) -> None:
        rec = {"ts_utc": utc_now(), "kind": kind}
        rec.update(fields)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self.events += 1
        print(json.dumps(rec, ensure_ascii=False), flush=True)

    def save_state(self) -> None:
        self.state["updated_utc"] = utc_now()
        self.state["events"] = self.events
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
        os.replace(tmp, self.state_path)

    def stage_done(self, name: str) -> None:
        self.state["stages"][name] = {"done_utc": utc_now()}
        self.save_state()

    def done(self, name: str) -> bool:
        return name in self.state["stages"]

    # -- primitives --------------------------------------------------------
    def _locate_shot(self, tag: str, before: set[str]) -> Path:
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", tag)[:64]
        cands = sorted(p for p in self.shots_dir.glob(f"*_{safe}.png") if p.name not in before)
        if not cands:
            cands = sorted(self.shots_dir.glob(f"*_{safe}.png"))
        if not cands:
            raise CtlError(f"shot file for tag {tag!r} not found in {self.shots_dir}")
        return cands[-1]

    def shot(self, tag: str, note: str | None = None) -> dict:
        step = {"op": "shot", "tag": tag}
        if note:
            step["note"] = note
        before = {p.name for p in self.shots_dir.glob(f"*_{re.sub(r'[^A-Za-z0-9_.-]+', '_', tag)[:64]}.png")}
        self._send([step])
        path = self._locate_shot(tag, before)
        w, h, rgb = decode_png_rgb(path)
        sig, bw, bh = block_sig(rgb, w, h)
        grid = grid_sig(rgb, w, h)
        stats = frame_stats(rgb, w, h)
        ranked = self.refs.classify(sig, grid)
        info = {
            "tag": tag, "file": f"shots/{path.name}", "path": str(path),
            "sha256": sha256_file(path), "bytes": path.stat().st_size,
            "width": w, "height": h,
            "stats": stats,
            "nearest": ranked[0]["ref"], "score": ranked[0]["score"], "mad": ranked[0]["mad"],
            "top5": ranked[:5],
            "signature_blocks": [bw, bh],
        }
        self.ev("probe", tag=tag, file=info["file"], sha256=info["sha256"],
                nearest=info["nearest"], score=info["score"], mad=info["mad"],
                luma=stats["mean_luma"], lit_ratio=stats["lit_ratio"],
                top3=[(r["ref"], r["score"], r["mad"]) for r in ranked[:3]])
        return info

    def _send(self, steps: list[dict], timeout: float | None = None) -> dict:
        return self.ctl.send(steps, timeout=timeout)

    def click(self, x: int, y: int, wait_ms: int = 1500) -> None:
        self.ev("input_click", x=x, y=y, wait_ms=wait_ms)
        # explicit hover + click: UMG occasionally drops a click sent in the
        # same frame as the pointer move on slow WARP (observed by p49 helpers)
        self._send([{"op": "move", "x": x, "y": y, "wait_ms": 350},
                    {"op": "click", "x": x, "y": y, "button": "left", "wait_ms": wait_ms}])

    def key(self, name: str, hold_ms: int = 90, wait_ms: int = 1800) -> None:
        self.ev("input_key", key=name, hold_ms=hold_ms, wait_ms=wait_ms)
        self._send([{"op": "key", "key": name, "hold_ms": hold_ms, "wait_ms": wait_ms}])

    def hold(self, name: str, ms: int, sleep_ms: int = 800) -> None:
        self.ev("input_hold", key=name, ms=ms, sleep_ms=sleep_ms)
        self._send([{"op": "hold", "key": name, "ms": ms, "sleep_ms": sleep_ms}])

    # -- curation ----------------------------------------------------------
    def curate(self, name: str, info: dict, ref: str | None, segment: str, state: str,
               description: str, match: bool | None) -> None:
        if any(c["name"] == name for c in self.state["curated"]):
            return
        entry = {"name": name, "segment": segment, "state": state, "description": description,
                 "tag": info["tag"], "file": info["file"], "sha256": info["sha256"],
                 "bytes": info["bytes"], "width": info["width"], "height": info["height"],
                 "stats": info["stats"], "nearest": info["nearest"],
                 "nearest_score": info["score"], "grid_mad": info["mad"],
                 "golden_reference": ref, "match": match,
                 "top5": info["top5"]}
        self.state["curated"].append(entry)
        self.ev("curated", name=name, file=info["file"], nearest=info["nearest"],
                score=info["score"], ref=ref, match=match)
        self.save_state()

    def curate_matched(self, name: str, info: dict, ref: str, segment: str, state: str,
                       description: str) -> None:
        ok = info["nearest"] == ref
        self.curate(name, info, ref, segment, state, description, bool(ok))

    def wait_match(self, prefix: str, pred, timeout_s: float, interval_s: float = 1.5,
                   note: str | None = None) -> dict | None:
        t0 = time.time()
        i = 0
        while time.time() - t0 < timeout_s:
            i += 1
            tag = f"{prefix}_{i}"
            info = self.shot(tag, note=note)
            if pred(info):
                return info
            time.sleep(interval_s)
        return None


def near(info: dict, ref: str, thr: float) -> bool:
    return info["nearest"] == ref and info["score"] <= thr


EXPLORE_REFS = (R_CONTINUE_EXPLORE, R_EXPLORE_W3)


def is_explore(info: dict, thr: float = 0.30) -> bool:
    return info["nearest"] in EXPLORE_REFS and info["score"] <= thr


# ---------------------------------------------------------------------------
# Stages
# ---------------------------------------------------------------------------
def stage_boot_title(drv: Driver, timeout_s: float = 720.0) -> None:
    if drv.done("boot_title"):
        return
    t0 = time.time()
    dismissed = 0
    last_dismiss = 0.0
    i = 0
    while time.time() - t0 < timeout_s:
        i += 1
        info = drv.shot(f"boot_wait_{i}")
        if near(info, R_TITLE_CONTINUE, 0.15):
            drv.curate_matched("title_continue", info, R_TITLE_CONTINUE, "boot_title",
                               "title_main_menu_continue_lit",
                               "Title screen after boot with Continue enabled (post-round autosave present); golden 139_title_after_save_b")
            drv.stage_done("boot_title")
            return
        now = time.time()
        st = info["stats"]
        lit = st["lit_ratio"] * 100.0
        if (now - t0 > 40.0 and 2.0 <= st["mean_luma"] <= 16.0
                and 1.0 <= lit <= 15.0
                and (dismissed == 0 or now - last_dismiss > 18.0) and dismissed < 6):
            drv.ev("boot_health_notice", attempt=info["tag"], luma=st["mean_luma"], lit=lit,
                   file=info["file"])
            drv.key("ENTER", 100, 2500)
            dismissed += 1
            last_dismiss = time.time()
            continue
        time.sleep(2.0)
    diag = drv.shot("boot_title_FAILED")
    drv.ev("stage_failed", stage="boot_title", expected=R_TITLE_CONTINUE,
           actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
    raise StageError("title with Continue lit not reached within timeout")


def stage_continue_explore(drv: Driver) -> None:
    if drv.done("continue_explore"):
        return
    drv.click(479, 356, 1500)
    info = drv.wait_match("continue_wait", lambda i: is_explore(i, 0.30), timeout_s=110.0,
                          interval_s=1.5, note="Continue -> post-round exploration")
    if info is None:
        drv.ev("retry", stage="continue_explore", reason="no exploration frame after first Continue click")
        drv.click(479, 356, 1500)
        info = drv.wait_match("continue_wait2", lambda i: is_explore(i, 0.30), timeout_s=60.0)
    if info is None:
        diag = drv.shot("continue_explore_FAILED")
        drv.ev("stage_failed", stage="continue_explore", expected=R_CONTINUE_EXPLORE,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError("Continue did not reach post-round exploration")
    drv.curate_matched("continue_explore", info, info["nearest"], "search",
                       "post_round_exploration",
                       "Continue from post-round autosave -> post-round exploration")
    drv.stage_done("continue_explore")


def ensure_pause(drv: Driver, prefix: str, timeout_s: float = 50.0) -> dict | None:
    pre = drv.shot(f"{prefix}_pre")
    if near(pre, R_PAUSE, 0.12):
        return pre
    if is_explore(pre, 0.30):
        drv.key("ESC", 90, 2000)
        return drv.wait_match(f"{prefix}_wait", lambda i: near(i, R_PAUSE, 0.12), timeout_s=timeout_s)
    # unknown frame: try ESC once and probe
    drv.ev("ensure_pause_unknown_pre", stage=prefix, nearest=pre["nearest"], score=pre["score"])
    drv.key("ESC", 90, 2000)
    return drv.wait_match(f"{prefix}_wait", lambda i: near(i, R_PAUSE, 0.12), timeout_s=timeout_s)


def stage_pause_settings(drv: Driver) -> None:
    if drv.done("pause_settings"):
        return
    info = ensure_pause(drv, "pause_open")
    if info is None:
        diag = drv.shot("pause_open_FAILED")
        drv.ev("stage_failed", stage="pause_open", expected=R_PAUSE,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError("post-round pause menu (127) not reached after ESC")
    drv.curate_matched("postround_pause", info, R_PAUSE, "pause_settings",
                       "post_round_pause_menu",
                       "In-game pause menu opened from post-round exploration (Level 1 Round 2)")
    drv.click(640, 263, 2200)
    info = drv.wait_match("settings_gen", lambda i: near(i, R_SETTINGS_GEN, 0.12), timeout_s=50.0)
    if info is None:
        diag = drv.shot("settings_gen_FAILED")
        drv.ev("stage_failed", stage="settings_general", expected=R_SETTINGS_GEN,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError("in-game Settings General tab (129) not reached")
    drv.curate_matched("settings_general", info, R_SETTINGS_GEN, "pause_settings",
                       "ingame_settings_general",
                       "In-game Settings General tab opened from post-round pause menu")
    # Sound tab (no curated p02 golden ref -> live-only evidence)
    drv.click(482, 156, 1800)
    info = drv.shot("settings_sound")
    drv.curate("settings_sound", info, None, "pause_settings", "ingame_settings_sound",
               "In-game Settings Sound tab (live-only frame; no curated p02 golden reference)", None)
    # Language tab
    drv.click(749, 156, 1800)
    info = drv.wait_match("settings_lang", lambda i: near(i, R_SETTINGS_LANG, 0.12), timeout_s=50.0)
    if info is None:
        diag = drv.shot("settings_lang_FAILED")
        drv.ev("stage_failed", stage="settings_language", expected=R_SETTINGS_LANG,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError("in-game Settings Language tab (012) not reached")
    drv.curate_matched("settings_language", info, R_SETTINGS_LANG, "pause_settings",
                       "ingame_settings_language",
                       "In-game Settings Language tab (15 languages; English selected)")
    # Back from Settings -> pause menu
    drv.click(810, 450, 1800)
    info = drv.shot("settings_back")
    if near(info, R_PAUSE, 0.15):
        drv.curate("pause_after_settings", info, R_PAUSE, "pause_settings",
                   "pause_after_settings",
                   "Returned to pause menu after Settings (back button)", True)
        # close pause -> exploration
        drv.click(810, 450, 2500)
        info2 = drv.wait_match("pause_closed", lambda i: is_explore(i, 0.30), timeout_s=40.0)
        if info2 is not None:
            drv.curate("explore_after_settings", info2, info2["nearest"], "search",
                       "explore_after_settings",
                       "Post-round exploration resumed after closing pause/settings", True)
        else:
            drv.ev("note", stage="pause_settings", msg="exploration not confirmed after closing pause")
    elif is_explore(info, 0.30):
        # Back closed Settings + pause in one step on this timing
        drv.curate("explore_after_settings", info, info["nearest"], "search",
                   "explore_after_settings",
                   "Post-round exploration resumed after Settings Back", True)
    else:
        drv.curate("settings_back", info, None, "pause_settings", "settings_back",
                   "Frame after Settings Back (unclassified)", None)
    drv.stage_done("pause_settings")


def stage_deception(drv: Driver, prefix: str, segment: str, state: str, description: str) -> None:
    """Ensure pause is open, open Drunken Deception (640,205), verify 144, go Back."""
    info = ensure_pause(drv, f"{prefix}_pause")
    if info is None:
        diag = drv.shot(f"{prefix}_pause_FAILED")
        drv.ev("stage_failed", stage=f"{prefix}_pause", expected=R_PAUSE,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError(f"{prefix}: pause menu not reached")
    if not any(c["state"] == f"{prefix}_pause_frame" for c in drv.state["curated"]):
        drv.curate(f"{prefix}_pause_frame", info, R_PAUSE, segment, f"{prefix}_pause_frame",
                   "Pause menu before opening Drunken Deception", True)
    drv.click(640, 205, 2500)
    info = drv.wait_match(f"{prefix}_deception",
                          lambda i: near(i, R_DECEPTION, 0.06), timeout_s=50.0)
    if info is None:
        diag = drv.shot(f"{prefix}_deception_FAILED")
        drv.ev("stage_failed", stage=f"{prefix}_deception", expected=R_DECEPTION,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError(f"{prefix}: Drunken Deception card grid (144) not reached")
    drv.curate_matched(f"{prefix}_deception_cards", info, R_DECEPTION, segment, state, description)
    drv.click(810, 450, 2500)
    info = drv.shot(f"{prefix}_deception_back")
    if near(info, R_PAUSE, 0.15):
        drv.curate(f"{prefix}_pause_after_deception", info, R_PAUSE, segment,
                   f"{prefix}_pause_after_deception",
                   "Pause menu after Drunken Deception Back", True)
    else:
        drv.ev("note", stage=f"{prefix}_deception_back", nearest=info["nearest"],
               score=info["score"])


def stage_title_roundtrip(drv: Driver) -> None:
    if drv.done("title_roundtrip"):
        return
    info = ensure_pause(drv, "title_pause")
    if info is None:
        diag = drv.shot("title_pause_FAILED")
        drv.ev("stage_failed", stage="title_roundtrip_pause", expected=R_PAUSE,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError("title roundtrip: pause menu not reached")
    drv.click(640, 322, 3000)
    info = drv.wait_match("totitle", lambda i: near(i, R_TITLE_CONFIRM, 0.06), timeout_s=50.0)
    if info is None:
        diag = drv.shot("totitle_FAILED")
        drv.ev("stage_failed", stage="title_confirm", expected=R_TITLE_CONFIRM,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError("Title Screen confirm dialog (137) not reached")
    drv.curate_matched("title_confirm", info, R_TITLE_CONFIRM, "pause_settings",
                       "to_title_confirm",
                       "Title Screen confirm dialog: Return to the title screen? The current round will not be saved")
    drv.click(479, 300, 4000)  # YES
    time.sleep(1.5)
    info = drv.wait_match("title_return", lambda i: near(i, R_TITLE_CONTINUE, 0.15),
                          timeout_s=90.0, interval_s=2.0)
    if info is None:
        diag = drv.shot("title_return_FAILED")
        drv.ev("stage_failed", stage="title_after_return", expected=R_TITLE_CONTINUE,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError("title after return-to-title (139) not reached")
    drv.curate_matched("title_after_return", info, R_TITLE_CONTINUE, "title",
                       "title_after_return",
                       "Title after YES on return-to-title confirm; Continue lit (post-round autosave)")
    drv.click(479, 356, 1500)  # Continue
    info = drv.wait_match("continue2", lambda i: is_explore(i, 0.30), timeout_s=120.0,
                          interval_s=2.0)
    if info is None:
        drv.ev("retry", stage="continue_explore_again", reason="no exploration frame after Continue")
        drv.click(479, 356, 1500)
        info = drv.wait_match("continue2b", lambda i: is_explore(i, 0.30), timeout_s=60.0)
    if info is None:
        diag = drv.shot("continue_explore_again_FAILED")
        drv.ev("stage_failed", stage="continue_explore_again", expected=R_CONTINUE_EXPLORE,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError("Continue again from post-round autosave -> exploration not reached")
    drv.curate_matched("continue_explore_again", info, info["nearest"], "search",
                       "post_round_exploration_again",
                       "Continue again from post-round autosave -> post-round exploration")
    drv.stage_done("title_roundtrip")


def stage_search_approach(drv: Driver) -> None:
    """Exploration pause -> Deception -> back -> ESC resume -> W x3 -> [E] Talk frame.

    Deliberately stops before pressing E: the E-Talk dialogue / search bar choose
    segment is being captured by agent-11 on the same post-round seed.
    """
    if drv.done("search_approach"):
        return
    info = ensure_pause(drv, "search_pause")
    if info is None:
        diag = drv.shot("search_pause_FAILED")
        drv.ev("stage_failed", stage="search_pause", expected=R_PAUSE,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError("exploration pause menu (127) not reached")
    drv.curate_matched("explore_pause", info, R_PAUSE, "pause_settings",
                       "explore_pause_menu", "ESC during post-round exploration -> pause menu")
    drv.click(640, 205, 2500)
    info = drv.wait_match("explore_deception",
                          lambda i: near(i, R_DECEPTION, 0.06), timeout_s=50.0)
    if info is None:
        diag = drv.shot("explore_deception_FAILED")
        drv.ev("stage_failed", stage="explore_deception", expected=R_DECEPTION,
               actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
        raise StageError("exploration Drunken Deception (144) not reached")
    drv.curate_matched("explore_deception_cards", info, R_DECEPTION, "search",
                       "explore_deception_cards",
                       "Drunken Deception card grid opened from post-round exploration pause menu")
    drv.click(810, 450, 2500)  # Back -> pause
    back = drv.shot("explore_deception_back")
    drv.key("ESC", 90, 2500)  # close pause -> exploration
    info = drv.wait_match("resumed", lambda i: is_explore(i, 0.30), timeout_s=45.0)
    if info is None:
        diag = drv.shot("resumed_FAILED")
        drv.ev("stage_failed", stage="resumed_explore", expected=R_EXPLORE_W3,
               actual_nearest=diag["nearest"], actual_score=diag["score"],
               diag_file=diag["file"], back_nearest=back["nearest"], back_score=back["score"])
        raise StageError("exploration not resumed after closing pause (ESC)")
    drv.curate("resumed_explore", info, info["nearest"], "search", "resumed_explore",
               "Post-round exploration resumed after closing pause menu", True)
    drv.hold("W", 1500, 800)
    w1 = drv.shot("walk_w1")
    drv.hold("W", 2200, 800)
    w2 = drv.shot("walk_w2")
    drv.hold("W", 2200, 800)
    w3 = drv.shot("walk_w3")
    time.sleep(1.0)
    w3b = drv.shot("walk_w3_b")
    pick = w3b if near(w3b, R_EXPLORE_W3, 0.20) else w3
    if near(pick, R_EXPLORE_W3, 0.20):
        drv.curate_matched("explore_walk_spot", pick, R_EXPLORE_W3, "search",
                           "explore_walk_spot",
                           "Post-round exploration after W x3 holds: [E] Talk prompt at Fam Soule (search branch; E-Talk left to agent-11)")
    else:
        drv.curate("explore_walk_spot", pick, R_EXPLORE_W3, "search", "explore_walk_spot",
                   "Post-round exploration after W x3 holds (walk frame; nearest not within 149 threshold)",
                   False)
    drv.ev("walk_frames", w1=[w1["nearest"], w1["score"], w1["mad"]],
           w2=[w2["nearest"], w2["score"], w2["mad"]],
           w3=[w3["nearest"], w3["score"], w3["mad"]],
           w3b=[w3b["nearest"], w3b["score"], w3b["mad"]])
    drv.stage_done("search_approach")


# ---------------------------------------------------------------------------
# Seed install / launch helpers (outer process, runs as RDP admin in session 0)
# ---------------------------------------------------------------------------
def prepare_seeds(out: Path, seed_game: Path | None, seed_system: Path | None) -> dict:
    info = {"save_dir": str(SAVE_DIR), "pre": {}, "installed": {}}
    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    backup_dir = out / "pre_saves"
    backup_dir.mkdir(parents=True, exist_ok=True)
    for name in (GAME_SAVE, SYSTEM_SAVE):
        p = SAVE_DIR / name
        if p.exists():
            blob = p.read_bytes()
            (backup_dir / name).write_bytes(blob)
            info["pre"][name] = {"bytes": len(blob), "sha256": sha256_file(p)}
        else:
            info["pre"][name] = None
    for src, name in ((seed_game, GAME_SAVE), (seed_system, SYSTEM_SAVE)):
        if src is None:
            continue
        blob = Path(src).read_bytes()
        dst = SAVE_DIR / name
        dst.write_bytes(blob)
        info["installed"][name] = {"source": str(src), "bytes": len(blob),
                                   "sha256": sha256_file(dst)}
    return info


def save_state_hashes() -> dict:
    out = {}
    for name in (GAME_SAVE, SYSTEM_SAVE):
        p = SAVE_DIR / name
        out[name] = ({"bytes": p.stat().st_size, "sha256": sha256_file(p)}
                     if p.exists() else None)
    return out


def launch_p02_agent(p02_tools: Path, out: Path, ctl: Path, task_name: str,
                     python_exe: str, timeout_s: float = 90.0) -> dict:
    script = p02_tools / "run_in_session.ps1"
    if not script.exists():
        raise StageError(f"p02 launcher missing: {script}")
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
           "-TaskName", task_name, "-Mode", "Interactive",
           "-OutDir", str(out), "-CtlDir", str(ctl),
           "-Exe", DEFAULT_EXE,
           "-GameArgs", "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash",
           "-Python", python_exe]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    ready = ctl / "ready.json"
    if ready.exists():
        return json.loads(ready.read_text(encoding="utf-8"))
    raise StageError(f"p02 agent not ready: rc={proc.returncode} out={proc.stdout[-400:]} err={proc.stderr[-400:]}")


def self_test() -> int:
    # synthetic PNG roundtrip through struct/zlib (no external deps) + sig math
    w, h = 64, 32
    rgb = bytearray()
    for y in range(h):
        for x in range(w):
            rgb += bytes((x * 4 & 255, y * 8 & 255, 128))
    sig, bw, bh = block_sig(bytes(rgb), w, h)
    assert (bw, bh) == (16, 8) and len(sig) == 128, (bw, bh, len(sig))
    assert sig_diff(sig, sig) == 0.0
    sig2 = [v + 20 for v in sig]
    assert sig_diff(sig, sig2) == 1.0
    grid = grid_sig(bytes(rgb), w, h)
    assert len(grid) == 144 and grid_mad(grid, grid) == 0.0
    st = frame_stats(bytes(rgb), w, h)
    assert 0 <= st["mean_luma"] <= 255 and 0 <= st["lit_ratio"] <= 1
    print(json.dumps({"self_test": "ok", "sig_blocks": len(sig), "grid_cells": len(grid),
                      "stats": st}))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent-26 p49 post-round autosave capture driver")
    ap.add_argument("--out", help="raw output directory (trace/shots/driver log)")
    ap.add_argument("--ctl", help="p02 interactive agent control directory")
    ap.add_argument("--p02-tools", help="directory with p02 dg_capture_interactive.py + run_in_session.ps1")
    ap.add_argument("--golden-dir", help="directory with golden_manifest.json + shots/*.png")
    ap.add_argument("--seed-game", help="GameData.sav seed (real post-round autosave, 3983 B)")
    ap.add_argument("--seed-system", help="SystemData.sav seed (1866 B)")
    ap.add_argument("--launch", action="store_true", help="install seeds (if given) and launch via p02 harness")
    ap.add_argument("--task-name", default="DG_A26_P49_POSTROUND")
    ap.add_argument("--python", default=DEFAULT_PYTHON)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.out:
        ap.error("--out is required")
    if not args.golden_dir:
        ap.error("--golden-dir is required")
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    ctl = Path(args.ctl).resolve() if args.ctl else None

    refs = RefBank(Path(args.golden_dir) / "shots", cache_path=out / "_ref_sigs_cache.json")
    print(f"[a26] loaded {len(refs.sigs)} p02 golden reference signatures", flush=True)

    if args.launch:
        if ctl is None:
            ap.error("--ctl is required with --launch")
        ctl.mkdir(parents=True, exist_ok=True)
        if args.seed_game or args.seed_system:
            seeds = prepare_seeds(out, Path(args.seed_game) if args.seed_game else None,
                                  Path(args.seed_system) if args.seed_system else None)
            (out / "seed_install.json").write_text(json.dumps(seeds, indent=2), encoding="utf-8")
            print("[a26] seed install: " + json.dumps(seeds), flush=True)
        ready = launch_p02_agent(Path(args.p02_tools), out, ctl, args.task_name, args.python)
        print("[a26] p02 agent ready: " + json.dumps(ready), flush=True)
    if ctl is None:
        ap.error("--ctl is required")

    drv = Driver(out, ctl, refs)
    drv.ev("driver_start", exe=DEFAULT_EXE, exe_sha256=EXE_SHA256,
           out=str(out), ctl=str(ctl), env_ready=(ctl / "ready.json").exists())
    stages = [("boot_title", lambda: stage_boot_title(drv)),
              ("continue_explore", lambda: stage_continue_explore(drv)),
              ("pause_settings", lambda: stage_pause_settings(drv)),
              ("deception", lambda: stage_deception(
                  drv, "postround", "pause_settings", "deception_cards",
                  "Drunken Deception card collection opened from post-round pause menu")),
              ("title_roundtrip", lambda: stage_title_roundtrip(drv)),
              ("search_approach", lambda: stage_search_approach(drv))]
    status = "ok"
    err = None
    try:
        for name, fn in stages:
            drv.marker_done = None  # no-op to keep attribute explicit
            fn()
    except StageError as e:
        status = "error"
        err = str(e)
        drv.ev("run_error", error=err)
    except CtlError as e:
        status = "error"
        err = f"ctl: {e}"
        drv.ev("run_error", error=err)
    except Exception as e:  # noqa: BLE001
        status = "error"
        err = f"{type(e).__name__}: {e}"
        drv.ev("run_error", error=err)
    finally:
        try:
            drv.state["post_saves"] = save_state_hashes()
        except Exception:
            pass
        drv.state["status"] = status
        drv.state["error"] = err
        drv.save_state()
        drv.ev("driver_end", status=status, error=err,
               curated_count=len(drv.state["curated"]),
               stages=sorted(drv.state["stages"].keys()))
        try:
            drv._send([{"op": "exit"}], timeout=20.0)
        except Exception:
            pass
    print(f"[a26] DONE status={status} error={err!r} curated={len(drv.state['curated'])}", flush=True)
    return 0 if status == "ok" else 2


if __name__ == "__main__":
    sys.exit(main())
