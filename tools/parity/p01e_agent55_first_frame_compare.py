#!/usr/bin/env python3
"""P01-E helper (agent-55): original p49 boot/title capture vs port boot/first-frame evidence.

Stdlib-only recomputation of first-frame / screen statistics, diffs, timelines and
input hashes from:
  * the original UE 5.8 shipping-build WARP capture
    analysis/rev/captures/p49/boot_title (manifest.json, trace.jsonl, shots/*.png.b64);
  * port host outputs produced by dg_runtime, dg_boot_slice_cli and dg_boot_harness_cli
    (golden.txt / trace.txt / summary.json / frame.ppm), plus optional ffmpeg-extracted
    frames of the original T_PRERENDER_OP_EN.mp4 for splash/video-card matching.

It does not judge PS4 GNM pixels (no console here); see reports/helpers/par01-agent-55.md.
Usage (from a checkout that has the candidate work/cand1 and port outputs):
  python tools/parity/p01e_agent55_first_frame_compare.py ^
    --repo C:/dgps4-a55/work/cand1 ^
    --capture C:/dgps4-a55/work/cand1/analysis/rev/captures/p49/boot_title ^
    --port-dir C:/dgps4-a55/work/par01_e_agent55 ^
    --movie-frames-dir C:/dgps4-a55/work/par01_e_agent55/logo_scan ^
    --build-bin C:/dgps4-a55/work/build-cand1/bin ^
    --elf C:/dgps4-a55/work/final_a44/drunken_goddess.elf ^
    --orig-movie C:/dgps4-a55/work/orig_video/Logo/T_PRERENDER_OP_EN.mp4 ^
    --out analysis/parity/p01e_agent55_boot_first_frame.json
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
import struct
import sys
import zlib


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------- images
def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png_rgb(data: bytes):
    """Decode an 8-bit non-interlaced PNG into 960x540 RGB bytes (stdlib only)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos = 8
    width = height = bit_depth = color_type = interlace = None
    idat = bytearray()
    palette = None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            palette = chunk
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if bit_depth != 8 or interlace != 0 or color_type not in (0, 2, 4, 6):
        raise ValueError(f"unsupported PNG bit_depth={bit_depth} color_type={color_type} interlace={interlace}")
    bpp = {0: 1, 2: 3, 4: 2, 6: 4}[color_type]
    raw = zlib.decompress(bytes(idat))
    stride = width * bpp
    prev = bytearray(stride)
    rgb = bytearray(width * height * 3)
    out = 0
    p = 0
    for _y in range(height):
        ftype = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ftype == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                up = prev[i]
                upleft = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(left, up, upleft)) & 0xFF
        elif ftype != 0:
            raise ValueError(f"bad PNG filter {ftype}")
        if color_type == 2:
            rgb[out:out + width * 3] = line
            out += width * 3
        elif color_type == 6:
            for x in range(width):
                rgb[out:out + 3] = line[x * 4:x * 4 + 3]
                out += 3
        elif color_type == 0:
            for x in range(width):
                v = line[x]
                rgb[out:out + 3] = bytes((v, v, v))
                out += 3
        else:  # 4 = gray+alpha
            for x in range(width):
                v = line[x * 2]
                rgb[out:out + 3] = bytes((v, v, v))
                out += 3
        prev = line
    if palette is not None and color_type == 3:
        raise ValueError("palette PNG not supported")
    return width, height, bytes(rgb)


def decode_ppm_rgb(data: bytes):
    if not data.startswith(b"P6"):
        raise ValueError("not a P6 PPM")
    pos = 2
    tokens = []

    def next_token():
        nonlocal pos
        while pos < len(data) and data[pos:pos + 1].isspace():
            pos += 1
        if data[pos:pos + 1] == b"#":
            while pos < len(data) and data[pos:pos + 1] != b"\n":
                pos += 1
            return next_token()
        start = pos
        while pos < len(data) and not data[pos:pos + 1].isspace():
            pos += 1
        return data[start:pos]

    width = int(next_token())
    height = int(next_token())
    maxval = int(next_token())
    pos += 1
    if maxval != 255:
        raise ValueError("only 8-bit PPM supported")
    rgb = data[pos:pos + width * height * 3]
    if len(rgb) != width * height * 3:
        raise ValueError("truncated PPM")
    return width, height, rgb


def luma_array(rgb: bytes):
    """Integer luma 0..255 per pixel (Rec.709 weights, rounded) as list/array."""
    n = len(rgb) // 3
    out = [0] * n
    for i in range(n):
        r = rgb[i * 3]
        g = rgb[i * 3 + 1]
        b = rgb[i * 3 + 2]
        out[i] = int(round(0.2126 * r + 0.7152 * g + 0.0722 * b))
    return out


def stats_from_rgb(rgb: bytes, width: int, height: int, luma=None):
    if luma is None:
        luma = luma_array(rgb)
    n = len(luma)
    total = sum(luma)
    mean = total / n if n else 0.0
    var = sum((v - mean) ** 2 for v in luma) / n if n else 0.0
    lit16 = sum(1 for v in luma if v >= 16)
    nonzero_l = sum(1 for v in luma if v > 0)
    nonzero_rgb = 0
    for i in range(n):
        if rgb[i * 3] or rgb[i * 3 + 1] or rgb[i * 3 + 2]:
            nonzero_rgb += 1
    return {
        "width": width,
        "height": height,
        "mean_luma": round(mean, 3),
        "std_luma": round(math.sqrt(var), 3),
        "max_luma": max(luma) if luma else 0,
        "lit16_ratio": round(lit16 / n, 5) if n else 0.0,
        "nonzero_luma_ratio": round(nonzero_l / n, 5) if n else 0.0,
        "nonzero_rgb_ratio": round(nonzero_rgb / n, 5) if n else 0.0,
        "frame_sha256_rgb16": sha256_bytes(rgb)[:16],
    }


def diff_rgb(luma_a, luma_b):
    n = min(len(luma_a), len(luma_b))
    if n == 0:
        return None
    sad = 0
    maxd = 0
    changed = 0
    for i in range(n):
        a = luma_a[i]
        b = luma_b[i]
        d = a - b
        if d < 0:
            d = -d
        sad += d
        if d > maxd:
            maxd = d
        if a != b:
            changed += 1
    return {
        "mad_luma": round(sad / n, 3),
        "max_luma_delta": float(maxd),
        "changed_pixel_ratio": round(changed / n, 5),
    }


def diff_rgb3(rgb_a: bytes, rgb_b: bytes):
    n = min(len(rgb_a), len(rgb_b)) // 3
    if n == 0:
        return None
    sad = 0
    changed = 0
    for i in range(n):
        d0 = abs(rgb_a[i * 3] - rgb_b[i * 3])
        d1 = abs(rgb_a[i * 3 + 1] - rgb_b[i * 3 + 1])
        d2 = abs(rgb_a[i * 3 + 2] - rgb_b[i * 3 + 2])
        sad += d0 + d1 + d2
        if d0 or d1 or d2:
            changed += 1
    return {
        "mad_rgb3": round(sad / (n * 3), 3),
        "changed_rgb_ratio": round(changed / n, 5),
    }


# --------------------------------------------------------------------------- capture
def analyze_capture(cap_dir: str):
    manifest_path = os.path.join(cap_dir, "manifest.json")
    trace_path = os.path.join(cap_dir, "trace.jsonl")
    scenario_path = os.path.join(cap_dir, "scenario.json")
    env_path = os.path.join(cap_dir, "env.json")
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    out = {
        "capture_dir": os.path.abspath(cap_dir),
        "files": {},
    }
    for key, path in (("manifest.json", manifest_path), ("trace.jsonl", trace_path),
                      ("scenario.json", scenario_path), ("env.json", env_path)):
        if os.path.isfile(path):
            out["files"][key] = {"bytes": os.path.getsize(path), "sha256": sha256_file(path)}
    m_trace = manifest.get("trace", {})
    out["files"]["trace.jsonl"]["manifest_bytes"] = m_trace.get("bytes")
    out["files"]["trace.jsonl"]["manifest_sha256"] = m_trace.get("sha256")
    out["files"]["trace.jsonl"]["matches_manifest"] = (
        out["files"]["trace.jsonl"]["bytes"] == m_trace.get("bytes")
        and out["files"]["trace.jsonl"]["sha256"] == m_trace.get("sha256")
    )
    m_scn = manifest.get("scenario", {})
    if "scenario.json" in out["files"]:
        out["files"]["scenario.json"]["manifest_sha256"] = m_scn.get("sha256")
        out["files"]["scenario.json"]["matches_manifest"] = (
            out["files"]["scenario.json"]["sha256"] == m_scn.get("sha256")
        )
    out["identity"] = {
        "schema": manifest.get("schema"),
        "name": manifest.get("name"),
        "exe": manifest.get("exe"),
        "exe_sha256": manifest.get("exe_sha256"),
        "exe_bytes": manifest.get("exe_bytes"),
        "game_args": manifest.get("game_args"),
        "fresh_userdata": manifest.get("fresh_userdata"),
        "host": manifest.get("host"),
        "screen": manifest.get("screen"),
        "shot_count": manifest.get("shot_count"),
        "run_result": manifest.get("run_result"),
        "manifest_trace_records": m_trace.get("records"),
    }

    # trace records and derived timeline
    records = []
    with open(trace_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    out["trace_record_count"] = len(records)

    timeline = {
        "process_launch": None,
        "window_found": None,
        "first_nonblack": None,
        "state_matches": [],
        "luma_changes": [],
        "inputs": [],
        "session_end": None,
    }
    trace_shots = {}
    nonblack_polls = []
    for rec in records:
        t = rec.get("type")
        t_ms = rec.get("t_ms")
        op = rec.get("op")
        if t == "process_launch":
            timeline["process_launch"] = {"t_ms": t_ms, "pid": rec.get("pid")}
        elif t == "window_found":
            timeline["window_found"] = {
                "t_ms": t_ms,
                "title": rec.get("title"),
                "window_rect": rec.get("window_rect"),
                "client_size": rec.get("client_size"),
            }
        elif t == "poll" and op == "wait_nonblack":
            nonblack_polls.append({
                "t_ms": t_ms, "elapsed_ms": rec.get("elapsed_ms"),
                "mean_luma": rec.get("mean_luma"), "std_luma": rec.get("std_luma"),
                "lit_ratio": rec.get("lit_ratio"),
            })
        elif t == "wait_done":
            if op == "wait_nonblack":
                timeline["first_nonblack"] = {
                    "t_ms": t_ms, "elapsed_ms": rec.get("elapsed_ms"),
                    "mean_luma": rec.get("mean_luma"), "std_luma": rec.get("std_luma"),
                    "lit_ratio": rec.get("lit_ratio"),
                }
            elif op in ("wait_any_sig", "wait_nearest_sig"):
                timeline["state_matches"].append({
                    "t_ms": t_ms, "elapsed_ms": rec.get("elapsed_ms"), "op": op,
                    "target": rec.get("name") or rec.get("target"),
                    "mad": rec.get("mad"), "polls": rec.get("polls"),
                    "runner_up": rec.get("runner_up"), "runner_mad": rec.get("runner_mad"),
                })
            elif op in ("wait_color", "wait_change"):
                timeline["luma_changes"].append({
                    "t_ms": t_ms, "op": op, "elapsed_ms": rec.get("elapsed_ms"),
                    "mean_luma": rec.get("mean_luma"), "std_luma": rec.get("std_luma"),
                    "lit_ratio": rec.get("lit_ratio"), "mad": rec.get("mad"),
                    "polls": rec.get("polls"), "rgb": rec.get("rgb"),
                    "target": rec.get("target"), "delta": rec.get("delta"),
                })
        elif t == "input":
            timeline["inputs"].append({
                "t_ms": t_ms,
                "action": rec.get("action"),
                "x": rec.get("x"), "y": rec.get("y"),
                "button": rec.get("button"), "key": rec.get("key"),
                "hold_ms": rec.get("hold_ms"),
            })
        elif t == "screenshot":
            trace_shots[rec.get("tag")] = {
                "t_ms": t_ms,
                "tag": rec.get("tag"),
                "file": rec.get("file"),
                "png_sha256": rec.get("png_sha256"),
                "width": rec.get("width"), "height": rec.get("height"),
                "frame_decoded_sha16": rec.get("frame_decoded_sha16"),
            }
        elif t == "session_end":
            timeline["session_end"] = {
                "t_ms": t_ms, "status": rec.get("status"), "error": rec.get("error"),
                "shots": rec.get("shots"), "records": rec.get("records"), "elapsed_ms": rec.get("elapsed_ms"),
            }
        elif t == "process_terminated":
            timeline["process_terminated"] = {"t_ms": t_ms, "pid": rec.get("pid"), "rc": rec.get("rc")}
    if timeline["first_nonblack"] is None and nonblack_polls:
        timeline["first_nonblack"] = nonblack_polls[-1]
    timeline["nonblack_polls"] = nonblack_polls
    out["timeline"] = timeline

    # shots: decode every b64, verify file sha + manifest sha
    shots = []
    decoded = {}
    for idx, sh in enumerate(manifest.get("shots", [])):
        b64_path = os.path.join(cap_dir, sh["b64_file"])
        sha_path = os.path.join(cap_dir, sh["sha256_file"])
        b64_bytes = open(b64_path, "rb").read()
        png_bytes = base64.b64decode(b64_bytes)
        png_sha = sha256_bytes(png_bytes)
        expected_sha = open(sha_path, encoding="utf-8").read().strip().split()[0]
        w, h, rgb = decode_png_rgb(png_bytes)
        luma = luma_array(rgb)
        st = stats_from_rgb(rgb, w, h, luma)
        tag = sh.get("tag")
        trace_shot = trace_shots.get(tag, {})
        entry = {
            "index": idx,
            "file_stem": os.path.splitext(os.path.basename(sh["raw_name"]))[0],
            "tag": tag,
            "state": sh.get("state"),
            "note": sh.get("note"),
            "b64_file": sh["b64_file"],
            "b64_bytes": len(b64_bytes),
            "b64_sha256": sha256_bytes(b64_bytes),
            "png_bytes": len(png_bytes),
            "png_sha256": png_sha,
            "manifest_png_sha256": sh.get("png_sha256"),
            "sha256_file_value": expected_sha,
            "sha256_file_matches": png_sha == expected_sha,
            "png_sha256_matches_manifest": png_sha == sh.get("png_sha256"),
            "trace": trace_shot,
            "stats_decoded": st,
        }
        shots.append(entry)
        decoded[entry["file_stem"]] = {"w": w, "h": h, "rgb": rgb, "luma": luma, "stats": st}
    out["shots"] = shots
    return out, decoded, manifest


# --------------------------------------------------------------------------- port runs
def parse_kv_file(path: str):
    d = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.strip()
        if "=" in line:
            k, v = line.split("=", 1)
            d[k] = v
    return d


def parse_dg_runtime_dir(run_dir: str, limit_transitions: int = 40):
    out = {"dir": os.path.basename(run_dir), "files": {}}
    golden = os.path.join(run_dir, "golden.txt")
    trace = os.path.join(run_dir, "trace.txt")
    if os.path.isfile(golden):
        raw = open(golden, encoding="utf-8", errors="replace").read().splitlines()
        out["files"]["golden.txt"] = {"bytes": os.path.getsize(golden), "sha256": sha256_file(golden)}
        out["golden_lines"] = raw[:40]
        out["golden"] = parse_kv_file(golden)
    if os.path.isfile(trace):
        out["files"]["trace.txt"] = {"bytes": os.path.getsize(trace), "sha256": sha256_file(trace)}
        lines = open(trace, encoding="utf-8", errors="replace").read().splitlines()
        out["trace_header"] = lines[:3]
        states = []
        last_state = None
        summary = None
        for line in lines:
            if line.startswith("summary "):
                summary = line
                continue
            if line.startswith("tick="):
                parts = line.split()
                tick = int(parts[0].split("=")[1])
                kv = {"tick": tick}
                for p in parts[1:]:
                    if "=" in p:
                        k, v = p.split("=", 1)
                        kv[k] = v
                st = kv.get("state")
                if st != last_state:
                    states.append({
                        "tick": tick, "state": st, "stack": kv.get("stack"),
                        "phase": kv.get("phase"), "audio_nz": kv.get("audio_nz"),
                        "audio_frames": kv.get("audio_frames"), "draws": kv.get("draws"),
                    })
                    last_state = st
        out["state_transitions"] = states[:limit_transitions]
        out["state_transition_count"] = len(states)
        out["summary_line"] = summary
        out["summary"] = parse_kv_file_text(summary[8:]) if summary else {}
        out["trace_tail"] = lines[-3:]
    return out


def parse_kv_file_text(text: str):
    d = {}
    for tok in text.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            d[k] = v
    return d


def analyze_port(port_dir: str, decoded_orig: dict, movie_frames_dir: str | None):
    out = {"port_dir": os.path.abspath(port_dir), "runs": {}, "frames": [], "pairs": []}

    # boot_slice CLI (g06 BootFlow, same library used by PS4 RuntimeEngine)
    bs_dir = os.path.join(port_dir, "boot_slice")
    if os.path.isdir(bs_dir):
        summary_path = os.path.join(bs_dir, "summary.json")
        bs = {"dir": "boot_slice", "files": {}}
        if os.path.isfile(summary_path):
            s = json.load(open(summary_path, encoding="utf-8"))
            bs["files"]["summary.json"] = {"bytes": os.path.getsize(summary_path), "sha256": sha256_file(summary_path)}
            bs["summary"] = {
                k: s.get(k) for k in ("schema", "ok", "reached_title", "error", "final_phase",
                                      "entered_states", "ticks", "simulated_seconds", "active_language",
                                      "ui_language", "golden_format", "golden_entry_count", "warnings")
            }
            bs["logo"] = s.get("logo")
            bs["notice"] = s.get("notice")
            bs["title"] = s.get("title")
            bs["save"] = s.get("save")
            bs["trace"] = s.get("trace")
            bs["media"] = s.get("media")
            ui_screens = []
            for scr in s.get("ui_screens", []):
                ui_screens.append({
                    "phase": scr.get("phase"), "asset": scr.get("asset"), "language": scr.get("language"),
                    "node_count": scr.get("node_count"), "drawn_count": scr.get("drawn_count"),
                    "focusable_count": scr.get("focusable_count"), "text_count": scr.get("text_count"),
                    "texts": scr.get("texts"),
                })
            bs["ui_screens"] = ui_screens
            # compact golden transitions from trace if present
            tr = s.get("trace") or {}
            if isinstance(tr, dict) and tr.get("lines"):
                bs["trace_lines"] = tr.get("lines")
        for name in ("trace.txt", "golden.txt"):
            p = os.path.join(bs_dir, name)
            if os.path.isfile(p):
                bs["files"][name] = {"bytes": os.path.getsize(p), "sha256": sha256_file(p)}
                if name == "trace.txt":
                    bs["trace_tail"] = open(p, encoding="utf-8", errors="replace").read().splitlines()[-30:]
        out["runs"]["dg_boot_slice_cli"] = bs

    # dg_runtime host software runs
    for name in ("dg_runtime_60", "dg_runtime_2500", "dg_runtime_title_skip"):
        d = os.path.join(port_dir, name)
        if os.path.isdir(d):
            out["runs"][name] = parse_dg_runtime_dir(d)

    # frame ppm files: frames/tXXXX/frame.ppm plus dg_runtime run frame.ppm
    frame_sources = []
    frames_root = os.path.join(port_dir, "frames")
    if os.path.isdir(frames_root):
        for sub in sorted(os.listdir(frames_root)):
            fp = os.path.join(frames_root, sub, "frame.ppm")
            if os.path.isfile(fp):
                frame_sources.append((sub, fp))
    for name in ("dg_runtime_2500", "dg_runtime_title_skip"):
        fp = os.path.join(port_dir, name, "frame.ppm")
        if os.path.isfile(fp):
            frame_sources.append((name, fp))
    frame_data = {}
    for label, fp in frame_sources:
        data = open(fp, "rb").read()
        w, h, rgb = decode_ppm_rgb(data)
        luma = luma_array(rgb)
        st = stats_from_rgb(rgb, w, h, luma)
        entry = {
            "name": label,
            "path": os.path.abspath(fp),
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "stats": st,
        }
        out["frames"].append(entry)
        frame_data[label] = {"w": w, "h": h, "rgb": rgb, "luma": luma, "stats": st}

    # pairs: original shot stem vs port frame/run label (fixed mapping documented in report)
    pair_map = [
        ("001_01_lang_select", "dg_runtime_2500"),
        ("003_03_legal_notice", "t0010"),
        ("005_04b_boot_video_card", "t0060"),
        ("006_05_title", "dg_runtime_title_skip"),
        ("004_04_splash_alliance", "t0001"),
    ]
    for orig_stem, port_label in pair_map:
        if orig_stem in decoded_orig and port_label in frame_data:
            o = decoded_orig[orig_stem]
            p = frame_data[port_label]
            dl = diff_rgb(o["luma"], p["luma"])
            dr = diff_rgb3(o["rgb"], p["rgb"])
            out["pairs"].append({
                "orig": orig_stem,
                "port": port_label,
                "dimensions_match": (o["w"], o["h"]) == (p["w"], p["h"]),
                "diff": {**({"mad_luma": dl["mad_luma"], "max_luma_delta": dl["max_luma_delta"],
                             "changed_pixel_ratio_luma": dl["changed_pixel_ratio"]} if dl else {}),
                         **({"changed_rgb_ratio": dr["changed_rgb_ratio"], "mad_rgb3": dr["mad_rgb3"]} if dr else {})},
            })
        else:
            out["pairs"].append({"orig": orig_stem, "port": port_label, "missing": True})

    # p75 host-only boot harness (not wired into PS4 entry)
    hdir = os.path.join(port_dir, "boot_harness_first_run")
    if os.path.isdir(hdir):
        h = {"dir": "boot_harness_first_run", "files": {}}
        sp = os.path.join(hdir, "summary.json")
        if os.path.isfile(sp):
            s = json.load(open(sp, encoding="utf-8"))
            h["files"]["summary.json"] = {"bytes": os.path.getsize(sp), "sha256": sha256_file(sp)}
            h["summary"] = {k: s.get(k) for k in (
                "schema", "result", "ok", "error", "final_state", "final_screen", "ticks", "last_tick",
                "active_language", "scenario", "description", "state_sequence", "trace_records",
                "trace_sha256", "trace_lines", "golden_path", "screens_dir", "counters", "snapshots",
                "saves", "save_mode", "logo", "notice", "title", "warnings")}
        tp = os.path.join(hdir, "trace.jsonl")
        if os.path.isfile(tp):
            h["files"]["trace.jsonl"] = {"bytes": os.path.getsize(tp), "sha256": sha256_file(tp)}
            events = []
            transitions = []
            for line in open(tp, encoding="utf-8", errors="replace"):
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                events.append(rec)
                if rec.get("type") == "state":
                    transitions.append(rec)
            h["events"] = events
            h["transitions"] = transitions
        sdir = os.path.join(hdir, "screens")
        if os.path.isdir(sdir):
            snaps = []
            for fn in sorted(os.listdir(sdir)):
                fp = os.path.join(sdir, fn)
                if not os.path.isfile(fp):
                    continue
                snap = json.load(open(fp, encoding="utf-8"))
                snaps.append({
                    "file": fn, "bytes": os.path.getsize(fp),
                    "nodes": len(snap.get("nodes", [])) if isinstance(snap.get("nodes"), list) else snap.get("node_count"),
                    "keys": list(snap.keys())[:14],
                })
            h["snapshots_decoded"] = snaps
        out["runs"]["dg_boot_harness_cli"] = h

    # optional: original movie frames (ffmpeg-extracted PNGs) vs original splash/video-card shots
    movie_checks = {"available": False}
    if movie_frames_dir and os.path.isdir(movie_frames_dir):
        names = sorted(fn for fn in os.listdir(movie_frames_dir) if fn.lower().endswith(".png"))
        if names and "004_04_splash_alliance" in decoded_orig and "005_04b_boot_video_card" in decoded_orig:
            a004 = decoded_orig["004_04_splash_alliance"]
            a005 = decoded_orig["005_04b_boot_video_card"]
            scored = []
            for fn in names:
                idx = None
                if fn.startswith("f") and fn[1:4].isdigit():
                    idx = int(fn[1:4])
                data = open(os.path.join(movie_frames_dir, fn), "rb").read()
                w, h, rgb = decode_png_rgb(data)
                luma = luma_array(rgb)
                st = stats_from_rgb(rgb, w, h, luma)
                d004 = diff_rgb(a004["luma"], luma)
                d005 = diff_rgb(a005["luma"], luma)
                scored.append({
                    "file": fn, "t_seconds": round((idx - 1) * 0.5, 3) if idx else None,
                    "width": w, "height": h, "mean_luma": st["mean_luma"], "lit16_ratio": st["lit16_ratio"],
                    "mad_vs_004": d004["mad_luma"] if d004 else None,
                    "mad_vs_005": d005["mad_luma"] if d005 else None,
                    "stats": st,
                })
            movie_checks = {
                "available": True,
                "frames_dir": os.path.abspath(movie_frames_dir),
                "frame_count": len(scored),
                "frame_sha256": {s["file"]: sha256_file(os.path.join(movie_frames_dir, s["file"])) for s in scored[:3]},
                "best_matches_004": sorted(scored, key=lambda x: x["mad_vs_004"])[:5],
                "best_matches_005": sorted(scored, key=lambda x: x["mad_vs_005"])[:5],
                "frames": scored,
            }
    out["logo_movie_frame_checks"] = movie_checks
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="candidate UE/port source checkout (label/default capture parent)")
    ap.add_argument("--capture", default=None, help="original p49 boot_title capture dir")
    ap.add_argument("--port-dir", default=None, help="port host output dir (boot_slice, dg_runtime_*, frames, boot_harness_first_run)")
    ap.add_argument("--movie-frames-dir", default=None, help="optional ffmpeg frames of original T_PRERENDER_OP_EN.mp4 (f001.png..)")
    ap.add_argument("--build-bin", default=None, help="optional build bin dir to hash port host binaries")
    ap.add_argument("--elf", default=None, help="optional canonical PS4 ELF to hash")
    ap.add_argument("--orig-movie", default=None, help="optional original T_PRERENDER_OP_EN.mp4 to hash")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    repo = os.path.abspath(args.repo)
    cap_dir = args.capture or os.path.join(repo, "analysis", "rev", "captures", "p49", "boot_title")
    port_dir = args.port_dir
    if not port_dir:
        ap.error("--port-dir is required")

    capture, decoded, manifest = analyze_capture(cap_dir)
    port = analyze_port(port_dir, decoded, args.movie_frames_dir)

    inputs = {
        "repo_checkout": repo,
        "capture_dir": os.path.abspath(cap_dir),
        "port_dir": os.path.abspath(port_dir),
        "binaries": {},
        "elf": None,
        "original_movie": None,
    }
    if args.build_bin:
        for bn in ("dg_runtime.exe", "dg_boot_slice_cli.exe", "dg_boot_harness_cli.exe"):
            bp = os.path.join(args.build_bin, bn)
            if os.path.isfile(bp):
                inputs["binaries"][bn] = {"bytes": os.path.getsize(bp), "sha256": sha256_file(bp)}
    if args.elf and os.path.isfile(args.elf):
        inputs["elf"] = {"path": os.path.abspath(args.elf), "bytes": os.path.getsize(args.elf), "sha256": sha256_file(args.elf)}
    if args.orig_movie and os.path.isfile(args.orig_movie):
        inputs["original_movie"] = {"path": os.path.abspath(args.orig_movie), "bytes": os.path.getsize(args.orig_movie),
                                     "sha256": sha256_file(args.orig_movie)}

    doc = {
        "schema": "dg.par01.p01e_agent55/1",
        "generated_by": "tools/parity/p01e_agent55_first_frame_compare.py",
        "note": "Host-side derived evidence for P01-E (original p49 WARP capture vs port host software outputs). "
                "PS4 GNM pixel output is console-PENDING and not measured here.",
        "inputs": inputs,
        "capture": capture,
        "port": port,
    }
    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"wrote {args.out} {os.path.getsize(args.out)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
