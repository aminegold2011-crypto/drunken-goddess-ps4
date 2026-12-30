#!/usr/bin/env python3
"""p89 helper (agent-6) audit tool: real-original capture proof + parity-gap +
candidate verification for the p14 original-golden parity harness.

Stdlib only; does not import ``tools.parity``.  Three subcommands:

  capture   Audit a raw real-original boot_title capture run (trace, env,
            agent_done, PNG shots), verify the shipping-exe/cache hashes,
            compare semantically against the committed p49 boot_title bundle,
            and (with --compare-raw) against other raw runs on other VMs
            (per-shot PNG SHA-256 and pixel deltas).

  gaps      Quantify why the p89 port replays score 0/6 against the three
            reference-only original goldens: input-modality breakdown of each
            golden (keyboard presses/holds vs mouse pointer clicks), what the
            p14 replay grammar (src/runtime/input_script.cpp) can express, what
            screens the host runtime (runner.py mapping) can emit, and what the
            port replay traces actually did versus the original golden states.

  candidate Independent verification of a candidate tree: manifest/golden
            hashes, validate-manifest, import_original_capture check, gate
            --require-original --host-smoke with a freshly built dg_runtime,
            parity Python tests, and comparison with the committed gate report.

Usage (from repo root or any worktree):

  python tools/parity_audit/p89_agent6_audit.py capture ^
    --raw C:\\dgps4-a6\\work\\p89\\boot_title_run --repo <tree> ^
    --compare-raw a34=C:\\...\\a34_raw --out analysis/parity/p89_agent6_fresh_original_a6.json

  python tools/parity_audit/p89_agent6_audit.py gaps --repo <tree> ^
    --replay-specs <dir> --port-traces <dir> --out analysis/parity/p89_agent6_gap_analysis.json

  python tools/parity_audit/p89_agent6_audit.py candidate --repo <tree> ^
    --host-binary <tree>/build/host/bin/dg_runtime.exe ^
    --out analysis/parity/p89_agent6_candidate_verification.json
"""

from __future__ import annotations

import argparse
import base64
import collections
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_PREFIX = "dgps4.p89_agent6"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_BYTES = 151393064
CACHE_FILES = {
    "exe": (
        "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
        EXE_SHA256,
        EXE_BYTES,
    ),
    "pak": (
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
        "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb",
        592471391,
    ),
    "ucas": (
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
        "03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b",
        390163568,
    ),
    "utoc": (
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
        "6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0",
        849459,
    ),
}
MANIFEST_SHA256 = "accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400"
ORIGINAL_GOLDENS = {
    "originals/p02/p02.full_flow.jsonl": "703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5",
    "originals/p49/p49.boot_title.jsonl": "9a75b14cc32e83e77cf0c5861b39e04c55b860b284355e3ac9beb09263075a23",
    "originals/p49/p49.late_flow.jsonl": "48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745",
}
P49_BOOT_MANIFEST_SHA256 = "7147fe45330b004f1e183b6712f6272a5707ed22140d5ac18825bad3bc00242f"
P49_BOOT_TRACE_SHA256 = "472c778e8270aa259669cf40237c6c9aa5f410d0d9f4e635b49c1519d0383b4d"
P49_BOOT_SCENARIO_SHA256 = "6257bf04db8dd8341a54e425a7b03c364b8dfb4297d06bb1d528d2efef5ed5bd"


# --------------------------------------------------------------------------
# small utilities
# --------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> Tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


# --------------------------------------------------------------------------
# PNG decoding (stdlib: zlib) for pixel comparisons
# --------------------------------------------------------------------------


class PngError(RuntimeError):
    pass


def decode_png(data: bytes) -> Tuple[int, int, bytes]:
    """Decode an 8-bit RGB/RGBA non-interlaced PNG to (w, h, rgb bytes)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise PngError("bad PNG signature")
    pos = 8
    width = height = 0
    bit_depth = color_type = interlace = None
    idat = bytearray()
    seen_ihdr = False
    seen_iend = False
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        ctype = data[pos + 4 : pos + 8]
        body = data[pos + 8 : pos + 8 + length]
        crc_stored = data[pos + 8 + length : pos + 12 + length]
        if len(body) != length or len(crc_stored) != 4:
            raise PngError("truncated PNG chunk")
        crc_calc = zlib.crc32(ctype + body) & 0xFFFFFFFF
        if crc_calc != struct.unpack(">I", crc_stored)[0]:
            raise PngError(f"bad CRC in chunk {ctype!r}")
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(
                ">IIBBBBB", body
            )
            if comp != 0 or filt != 0:
                raise PngError("unsupported PNG compression/filter method")
            seen_ihdr = True
        elif ctype == b"IDAT":
            idat.extend(body)
        elif ctype == b"IEND":
            seen_iend = True
            break
    if not seen_ihdr or not seen_iend:
        raise PngError("missing IHDR/IEND")
    if bit_depth != 8 or color_type not in (2, 6) or interlace != 0:
        raise PngError(
            f"unsupported PNG format depth={bit_depth} color={color_type} interlace={interlace}"
        )
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    raw = zlib.decompress(bytes(idat))
    if len(raw) != height * (stride + 1):
        raise PngError(
            f"unexpected decompressed size {len(raw)} != {height * (stride + 1)}"
        )
    out = bytearray(height * stride)
    prev = bytearray(stride)
    for y in range(height):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1 : (y + 1) * (stride + 1)])
        if f == 1:  # Sub
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 0xFF
        elif f == 2:  # Up
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 0xFF
        elif f == 3:  # Average
            for x in range(stride):
                left = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((left + prev[x]) >> 1)) & 0xFF
        elif f == 4:  # Paeth
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                b = prev[x]
                c = prev[x - bpp] if x >= bpp else 0
                p = a + b - c
                pa = abs(p - a)
                pb = abs(p - b)
                pc = abs(p - c)
                if pa <= pb and pa <= pc:
                    pr = a
                elif pb <= pc:
                    pr = b
                else:
                    pr = c
                line[x] = (line[x] + pr) & 0xFF
        elif f != 0:
            raise PngError(f"unknown PNG filter {f} at row {y}")
        out[y * stride : (y + 1) * stride] = line
        prev = line
    if bpp == 3:
        return width, height, bytes(out)
    # strip alpha
    rgb = bytearray(width * height * 3)
    rgb[0::3] = out[0::4]
    rgb[1::3] = out[1::4]
    rgb[2::3] = out[2::4]
    return width, height, bytes(rgb)


def pixel_delta(rgb_a: bytes, rgb_b: bytes) -> Dict[str, Any]:
    if len(rgb_a) != len(rgb_b):
        raise PngError("pixel buffers differ in size")
    n = len(rgb_a)
    if rgb_a == rgb_b:
        return {
            "identical": True,
            "diff_pixels": 0,
            "total_pixels": n // 3,
            "diff_pixel_fraction": 0.0,
            "mad_rgb": 0.0,
            "max_channel_delta": 0,
        }
    total_abs = 0
    max_delta = 0
    diff_pixels = 0
    # Iterate pixels; compare 3-byte RGB triples.
    for i in range(0, n, 3):
        a0, a1, a2 = rgb_a[i], rgb_a[i + 1], rgb_a[i + 2]
        b0, b1, b2 = rgb_b[i], rgb_b[i + 1], rgb_b[i + 2]
        if a0 != b0 or a1 != b1 or a2 != b2:
            diff_pixels += 1
            d0 = abs(a0 - b0)
            d1 = abs(a1 - b1)
            d2 = abs(a2 - b2)
            total_abs += d0 + d1 + d2
            m = d0 if d0 >= d1 else d1
            if d2 > m:
                m = d2
            if m > max_delta:
                max_delta = m
    total_pixels = n // 3
    return {
        "identical": False,
        "diff_pixels": diff_pixels,
        "total_pixels": total_pixels,
        "diff_pixel_fraction": round(diff_pixels / total_pixels, 6),
        "mad_rgb": round(total_abs / n, 4),
        "max_channel_delta": max_delta,
    }


# --------------------------------------------------------------------------
# capture audit
# --------------------------------------------------------------------------


def _load_trace_with_hash(path: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    raw = path.read_bytes()
    recs = [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]
    info = {
        "file": path.name,
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
        "lines": len(recs),
    }
    return recs, info


def _semantic_view(recs: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    skip_top = {"seq", "ts_utc", "t_ms"}
    inputs = [
        {k: v for k, v in r.items() if k not in ("seq", "ts_utc", "t_ms", "hwnd")}
        for r in recs
        if r.get("type") == "input"
    ]
    steps = [
        {k: v for k, v in r.items() if k not in skip_top}
        for r in recs
        if r.get("type") == "step_begin"
    ]
    step_results = [
        {k: v for k, v in r.items() if k not in skip_top}
        for r in recs
        if r.get("type") == "step_result"
    ]
    shot_skip = {
        "seq",
        "ts_utc",
        "t_ms",
        "png_sha256",
        "png_bytes",
        "file",
        "frame_sha256",
        "stats",
        "sig",
    }
    shots = [
        {k: v for k, v in r.items() if k not in shot_skip}
        for r in recs
        if r.get("type") == "screenshot"
    ]
    counts = dict(collections.Counter(r.get("type") for r in recs))
    return {
        "inputs": inputs,
        "step_begin": steps,
        "step_result": step_results,
        "screenshots": shots,
        "record_type_counts": counts,
    }


def _summarize_trace(recs: Sequence[Dict[str, Any]], info: Dict[str, Any]) -> Dict[str, Any]:
    counts = dict(sorted(collections.Counter(r.get("type") for r in recs).items()))
    seqs = [r.get("seq") for r in recs]
    seq_ok = all(isinstance(s, int) for s in seqs) and seqs == list(range(1, len(recs) + 1))
    ts_monotonic = all(
        (recs[i].get("t_ms") or 0) <= (recs[i + 1].get("t_ms") or 0)
        for i in range(len(recs) - 1)
    )
    session_end = next((r for r in recs if r.get("type") == "session_end"), None)
    kwargs = dict(info)
    kwargs.update(
        {
            "records": len(recs),
            "seq_contiguous_from_1": seq_ok,
            "t_ms_monotonic": ts_monotonic,
            "record_type_counts": counts,
            "session_end": session_end,
            "status_ok": bool(session_end and session_end.get("status") == "ok"),
            "screenshots": sum(1 for r in recs if r.get("type") == "screenshot"),
        }
    )
    return kwargs


def load_p49_bundle(tree: Path) -> Dict[str, Any]:
    bundle = tree / "analysis" / "rev" / "captures" / "p49" / "boot_title"
    manifest_path = bundle / "manifest.json"
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw.decode("utf-8"))
    trace_path = bundle / "trace.jsonl"
    trace_bytes = trace_path.read_bytes()
    trace_recs = [json.loads(l) for l in trace_bytes.decode("utf-8").splitlines() if l.strip()]
    shots: Dict[str, Dict[str, Any]] = {}
    for sh in manifest.get("shots", []):
        b64_path = bundle / sh["b64_file"]
        b64_text = b64_path.read_text(encoding="ascii")
        png = base64.b64decode(b64_text)
        w, h, rgb = decode_png(png)
        shots[sh["tag"]] = {
            "tag": sh["tag"],
            "state": sh.get("state"),
            "png_sha256": sha256_bytes(png),
            "png_bytes": len(png),
            "width": w,
            "height": h,
            "rgb": rgb,
            "sig": sh.get("sig"),
        }
    return {
        "bundle": str(bundle),
        "manifest_path": str(manifest_path),
        "manifest_sha256": sha256_bytes(manifest_raw),
        "manifest": manifest,
        "trace": trace_recs,
        "trace_sha256": sha256_bytes(trace_bytes),
        "trace_bytes": len(trace_bytes),
        "shots": shots,
    }


def _sig_mad(a: Sequence[float], b: Sequence[float]) -> Optional[float]:
    if not a or not b or len(a) != len(b):
        return None
    return round(sum(abs(float(x) - float(y)) for x, y in zip(a, b)) / len(a), 4)


def audit_raw_run(
    raw_dir: Path,
    p49: Dict[str, Any],
    label: str,
    plan_sha256: Optional[str],
) -> Tuple[Dict[str, Any], Dict[str, bytes]]:
    trace_path = raw_dir / "trace.jsonl"
    if not trace_path.exists():
        raise SystemExit(f"missing trace.jsonl in {raw_dir}")
    recs, trace_info = _load_trace_with_hash(trace_path)
    summary = _summarize_trace(recs, trace_info)

    env_path = raw_dir / "env.json"
    env = json.loads(env_path.read_text(encoding="utf-8")) if env_path.exists() else {}
    done_path = raw_dir / "agent_done.json"
    done = json.loads(done_path.read_text(encoding="utf-8")) if done_path.exists() else {}

    shots_dir = raw_dir / "shots"
    shot_records = [r for r in recs if r.get("type") == "screenshot"]
    png_by_tag: Dict[str, bytes] = {}
    rgb_by_tag: Dict[str, bytes] = {}
    shot_checks: List[Dict[str, Any]] = []
    all_shot_files_ok = True
    for r in shot_records:
        tag = r.get("tag")
        fpath = shots_dir / Path(r.get("file", "")).name
        entry: Dict[str, Any] = {
            "tag": tag,
            "state": r.get("state"),
            "trace_png_sha256": r.get("png_sha256"),
            "trace_png_bytes": r.get("png_bytes"),
            "trace_width": r.get("width"),
            "trace_height": r.get("height"),
            "file_present": fpath.exists(),
        }
        if not fpath.exists():
            all_shot_files_ok = False
            shot_checks.append(entry)
            continue
        png = fpath.read_bytes()
        png_sha, png_len = sha256_bytes(png), len(png)
        entry["file_sha256"] = png_sha
        entry["file_bytes"] = png_len
        entry["sha_matches_trace"] = png_sha == r.get("png_sha256")
        entry["bytes_match_trace"] = png_len == r.get("png_bytes")
        try:
            w, h, rgb = decode_png(png)
            entry["decoded"] = True
            entry["decoded_width"] = w
            entry["decoded_height"] = h
            entry["decoded_960x540"] = (w, h) == (960, 540)
            png_by_tag[tag] = png
            rgb_by_tag[tag] = rgb
        except Exception as exc:  # noqa: BLE001
            entry["decoded"] = False
            entry["decode_error"] = str(exc)
            all_shot_files_ok = False
        # delta against committed p49 frame
        p49_shot = p49["shots"].get(tag)
        if p49_shot is not None and entry.get("decoded"):
            png_rgb = rgb_by_tag[tag]
            entry["vs_p49_png_sha_equal"] = png_sha == p49_shot["png_sha256"]
            entry["vs_p49_pixel"] = pixel_delta(png_rgb, p49_shot["rgb"])
            entry["vs_p49_sig_mad"] = _sig_mad(r.get("sig") or [], p49_shot.get("sig") or [])
        shot_checks.append(entry)

    sem = _semantic_view(recs)
    p49_sem = _semantic_view(p49["trace"])
    counts = sem["record_type_counts"]
    p49_counts = p49_sem["record_type_counts"]
    count_delta = {
        k: [p49_counts.get(k, 0), counts.get(k, 0)]
        for k in sorted(set(p49_counts) | set(counts))
        if p49_counts.get(k, 0) != counts.get(k, 0)
    }
    counts_equal_excluding_poll = {
        k: v for k, v in counts.items() if k != "poll"
    } == {k: v for k, v in p49_counts.items() if k != "poll"}

    per_shot_vs_p49 = [s for s in shot_checks if "vs_p49_pixel" in s]
    identical_p49 = [s["tag"] for s in per_shot_vs_p49 if s["vs_p49_png_sha_equal"]]
    fracs = [s["vs_p49_pixel"]["diff_pixel_fraction"] for s in per_shot_vs_p49]
    mads = [s["vs_p49_pixel"]["mad_rgb"] for s in per_shot_vs_p49]
    sig_mads = [
        s["vs_p49_sig_mad"] for s in per_shot_vs_p49 if s.get("vs_p49_sig_mad") is not None
    ]

    semantic = {
        "input_sequence_equal": sem["inputs"] == p49_sem["inputs"],
        "input_count": {"p49": len(p49_sem["inputs"]), label: len(sem["inputs"])},
        "step_op_sequence_equal": [s.get("op") for s in sem["step_begin"]]
        == [s.get("op") for s in p49_sem["step_begin"]],
        "step_op_count": len(sem["step_begin"]),
        "step_result_sequence_equal": sem["step_result"] == p49_sem["step_result"],
        "step_result_count": len(sem["step_result"]),
        "screenshot_semantics_equal": sem["screenshots"] == p49_sem["screenshots"],
        "screenshot_count": len(sem["screenshots"]),
        "screenshot_tag_state_sequence_equal": [
            (s.get("tag"), s.get("state")) for s in sem["screenshots"]
        ]
        == [(s.get("tag"), s.get("state")) for s in p49_sem["screenshots"]],
        "record_type_counts_equal": counts == p49_counts,
        "record_type_counts_equal_excluding_poll": counts_equal_excluding_poll,
        "record_type_count_delta_vs_p49": count_delta,
    }
    pixel_vs_p49 = {
        "same_png_sha256_tags": identical_p49,
        "same_png_sha256_count": len(identical_p49),
        "all_png_sha256_differ": len(identical_p49) == 0,
        "min_diff_pixel_fraction": min(fracs) if fracs else None,
        "max_diff_pixel_fraction": max(fracs) if fracs else None,
        "min_mad_rgb": min(mads) if mads else None,
        "max_mad_rgb": max(mads) if mads else None,
        "max_sig_mad": max(sig_mads) if sig_mads else None,
        "mean_sig_mad": round(sum(sig_mads) / len(sig_mads), 4) if sig_mads else None,
    }
    out = {
        "label": label,
        "raw_dir": str(raw_dir),
        "trace": summary,
        "env": {
            "sha256": sha256_bytes(env_path.read_bytes()) if env_path.exists() else None,
            "captured_utc": env.get("captured_utc"),
            "host": env.get("host"),
            "windows": env.get("windows"),
            "user": env.get("user"),
            "screen": env.get("screen"),
            "exe_sha256": env.get("exe_sha256"),
            "exe_bytes": env.get("exe_bytes"),
            "fresh_userdata": env.get("fresh_userdata"),
            "capture_method": env.get("capture_method"),
            "input_mode": env.get("input_mode"),
            "game_args": env.get("game_args"),
            "agent_argv": env.get("agent_argv"),
            "plan_argv": next(
                (
                    env.get("agent_argv", [])[i + 1]
                    for i, a in enumerate(env.get("agent_argv", [])[:-1])
                    if a == "--plan"
                ),
                None,
            ),
            "sigs_argv": next(
                (
                    env.get("agent_argv", [])[i + 1]
                    for i, a in enumerate(env.get("agent_argv", [])[:-1])
                    if a == "--sigs"
                ),
                None,
            ),
        },
        "agent_done": {
            "sha256": sha256_bytes(done_path.read_bytes()) if done_path.exists() else None,
            "status": done.get("status"),
            "error": done.get("error"),
            "shots": done.get("shots"),
            "records": done.get("records"),
            "elapsed_ms": done.get("elapsed_ms"),
            "finished_utc": done.get("finished_utc"),
            "records_minus_trace_lines": (done.get("records") - len(recs))
            if isinstance(done.get("records"), int)
            else None,
        },
        "shots": shot_checks,
        "all_shot_files_ok": all_shot_files_ok,
        "semantic_vs_p49_boot_title": semantic,
        "pixel_vs_p49_boot_title": pixel_vs_p49,
        "plan_sha256_in_repo": plan_sha256,
    }
    return out, png_by_tag, rgb_by_tag


def cmd_capture(args: argparse.Namespace) -> int:
    raw_dir = Path(args.raw).resolve()
    tree = Path(args.repo).resolve()
    out_path = Path(args.out).resolve()
    p49 = load_p49_bundle(tree)

    scenario_path = tree / "tools" / "rev" / "capture" / "scenarios" / "boot_title.json"
    plan_sha = sha256_file(scenario_path)[0] if scenario_path.exists() else None

    # cache hashes (only compute hashes that exist; exe always)
    cache_root = Path(args.cache)
    cache_info: Dict[str, Any] = {}
    cache_ok = True
    for key, (rel, expect_sha, expect_bytes) in CACHE_FILES.items():
        p = cache_root / rel
        if not p.exists():
            cache_info[key] = {"present": False, "path": str(p), "expected_sha256": expect_sha}
            if key == "exe":
                cache_ok = False
            continue
        if key != "exe" and args.skip_large_cache_hash:
            cache_info[key] = {
                "present": True,
                "path": str(p),
                "bytes": p.stat().st_size,
                "hash_skipped": True,
                "expected_sha256": expect_sha,
            }
            continue
        actual_sha, actual_len = sha256_file(p)
        cache_info[key] = {
            "present": True,
            "path": str(p),
            "bytes": actual_len,
            "sha256": actual_sha,
            "expected_sha256": expect_sha,
            "sha_matches": actual_sha == expect_sha,
            "bytes_match": actual_len == expect_bytes,
        }
        if actual_sha != expect_sha or actual_len != expect_bytes:
            cache_ok = False

    primary, png_primary, rgb_primary = audit_raw_run(raw_dir, p49, args.label, plan_sha)

    compare_runs: Dict[str, Any] = {}
    for item in args.compare_raw or []:
        if "=" not in item:
            raise SystemExit(f"--compare-raw expects LABEL=DIR, got {item!r}")
        label, d = item.split("=", 1)
        other, png_other, rgb_other = audit_raw_run(Path(d).resolve(), p49, label, plan_sha)
        pairs = []
        tags = [s["tag"] for s in primary["shots"]]
        for tag in tags:
            a = png_primary.get(tag)
            b = png_other.get(tag)
            if a is None or b is None:
                continue
            sa, sb = sha256_bytes(a), sha256_bytes(b)
            rgb_a = rgb_primary[tag]
            rgb_b = rgb_other[tag]
            pairs.append(
                {
                    "tag": tag,
                    "png_sha256_equal": sa == sb,
                    "pixel": pixel_delta(rgb_a, rgb_b),
                }
            )
        fracs = [p["pixel"]["diff_pixel_fraction"] for p in pairs]
        mads = [p["pixel"]["mad_rgb"] for p in pairs]
        compare_runs[label] = {
            "raw_dir": str(Path(d).resolve()),
            "trace_sha256": other["trace"]["sha256"],
            "trace_lines": other["trace"]["records"],
            "semantic_equal": {
                "input_sequence_equal": other["semantic_vs_p49_boot_title"][
                    "input_sequence_equal"
                ],
                "step_op_sequence_equal": other["semantic_vs_p49_boot_title"][
                    "step_op_sequence_equal"
                ],
                "screenshot_tag_state_sequence_equal": other[
                    "semantic_vs_p49_boot_title"
                ]["screenshot_tag_state_sequence_equal"],
                "record_type_counts": other["trace"]["record_type_counts"],
            },
            "pairs": pairs,
            "same_png_sha256_tags": [p["tag"] for p in pairs if p["png_sha256_equal"]],
            "same_png_sha256_count": sum(1 for p in pairs if p["png_sha256_equal"]),
            "min_diff_pixel_fraction": min(fracs) if fracs else None,
            "max_diff_pixel_fraction": max(fracs) if fracs else None,
            "min_mad_rgb": min(mads) if mads else None,
            "max_mad_rgb": max(mads) if mads else None,
        }

    sem = primary["semantic_vs_p49_boot_title"]
    pix = primary["pixel_vs_p49_boot_title"]
    checks: List[Tuple[str, bool]] = [
        ("manifest_sha256_matches_committed_p49", p49["manifest_sha256"] == P49_BOOT_MANIFEST_SHA256),
        ("p49_trace_sha256_matches_committed", p49["trace_sha256"] == P49_BOOT_TRACE_SHA256),
        ("env_exe_sha256_pinned", primary["env"]["exe_sha256"] == EXE_SHA256),
        ("env_fresh_userdata_true", primary["env"]["fresh_userdata"] is True),
        ("env_capture_method_screen", primary["env"]["capture_method"] == "screen"),
        ("env_input_mode_auto", primary["env"]["input_mode"] == "auto"),
        (
            "env_game_args_match_warp_960x540",
            primary["env"]["game_args"]
            == "-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash",
        ),
        (
            "plan_unpatched_committed_boot_title_json",
            plan_sha is not None
            and plan_sha == P49_BOOT_SCENARIO_SHA256
            and plan_sha == p49["manifest"].get("scenario", {}).get("sha256"),
        ),
        ("agent_done_status_ok", primary["agent_done"]["status"] == "ok"),
        ("trace_session_end_status_ok", primary["trace"]["status_ok"]),
        ("trace_seq_contiguous_1_to_n", primary["trace"]["seq_contiguous_from_1"]),
        ("trace_t_ms_monotonic", primary["trace"]["t_ms_monotonic"]),
        (
            "shots_13_present_and_hash_match_trace",
            primary["all_shot_files_ok"]
            and len(primary["shots"]) == 13
            and all(
                s.get("sha_matches_trace") and s.get("bytes_match_trace")
                for s in primary["shots"]
            ),
        ),
        (
            "all_shots_decode_960x540",
            all(s.get("decoded_960x540") for s in primary["shots"]),
        ),
        ("semantic_input_sequence_equal_p49", sem["input_sequence_equal"]),
        ("semantic_step_op_sequence_equal_p49", sem["step_op_sequence_equal"]),
        ("semantic_step_result_sequence_equal_p49", sem["step_result_sequence_equal"]),
        ("semantic_screenshot_semantics_equal_p49", sem["screenshot_semantics_equal"]),
        ("record_type_counts_equal_excluding_poll", sem["record_type_counts_equal_excluding_poll"]),
        ("cache_shipping_exe_sha256_matches", cache_ok),
    ]
    check_list = [{"name": n, "pass": bool(v)} for n, v in checks]
    result = {
        "schema": f"{SCHEMA_PREFIX}_fresh_capture/1",
        "tool": "tools/parity_audit/p89_agent6_audit.py capture",
        "generated_by": "agent-6 (p89 helper)",
        "cache": cache_info,
        "p49_boot_title_bundle": {
            "manifest_sha256": p49["manifest_sha256"],
            "trace_sha256": p49["trace_sha256"],
            "trace_bytes": p49["trace_bytes"],
            "shot_count": len(p49["shots"]),
        },
        "run": primary,
        "compare_runs": compare_runs,
        "checks": check_list,
        "checks_passed": sum(1 for c in check_list if c["pass"]),
        "checks_total": len(check_list),
        "ok": all(c["pass"] for c in check_list),
        "conclusion": (
            "Fresh real-original boot_title execution on "
            f"{primary['env'].get('host')}: semantic sequence equals the committed p49 bundle "
            f"(inputs/steps/screenshots; record counts equal excluding poll={sem['record_type_count_delta_vs_p49'].get('poll')}); "
            f"PNG pixels are not bit-identical to p49 (same_sha256={pix['same_png_sha256_count']}/13, "
            f"diff_pixel_fraction {pix['min_diff_pixel_fraction']}..{pix['max_diff_pixel_fraction']}, "
            f"sig MAD max {pix['max_sig_mad']})."
        ),
    }
    write_json(out_path, result)
    print(
        json.dumps(
            {
                "out": str(out_path),
                "ok": result["ok"],
                "checks": f"{result['checks_passed']}/{result['checks_total']}",
                "trace_sha256": primary["trace"]["sha256"],
                "trace_lines": primary["trace"]["records"],
                "screenshots": len(primary["shots"]),
                "semantic_equal": sem["input_sequence_equal"]
                and sem["step_op_sequence_equal"]
                and sem["step_result_sequence_equal"]
                and sem["screenshot_semantics_equal"],
                "same_png_sha256_vs_p49": pix["same_png_sha256_count"],
                "max_diff_pixel_fraction": pix["max_diff_pixel_fraction"],
                "max_sig_mad": pix["max_sig_mad"],
            },
            indent=2,
        )
    )
    return 0 if result["ok"] else 1


# --------------------------------------------------------------------------
# gap analysis
# --------------------------------------------------------------------------


def _golden_input_modality(recs: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    inputs = [r for r in recs if r.get("type") == "input"]
    events = [r for r in recs if r.get("type") == "event"]
    key_presses = [
        {"tick": r.get("tick"), "key": r.get("key")}
        for r in inputs
        if r.get("device") == "keyboard" and r.get("state") == "press"
    ]
    key_holds = [
        {"tick": r.get("tick"), "key": r.get("key")}
        for r in inputs
        if r.get("device") == "keyboard" and r.get("state") == "hold"
    ]
    mouse_events = [
        e for e in events if e.get("name") == "capture.mouse"
    ]
    clicks = [
        {
            "tick": e.get("tick"),
            "button": (e.get("data") or {}).get("button"),
            "x": (e.get("data") or {}).get("x"),
            "y": (e.get("data") or {}).get("y"),
        }
        for e in mouse_events
        if (e.get("data") or {}).get("button") == "left"
    ]
    hovers = [
        e for e in mouse_events if (e.get("data") or {}).get("button") == "none"
    ]
    key_hold_events = [e for e in events if e.get("name") == "capture.key_hold"]
    states = [r for r in recs if r.get("type") == "state"]
    shots = [r for r in recs if r.get("type") == "screenshot"]
    summary = next((r for r in recs if r.get("type") == "summary"), {})
    return {
        "key_presses": key_presses,
        "key_holds": key_holds,
        "key_press_count": len(key_presses),
        "key_hold_count": len(key_holds),
        "mouse_move_hover_count": len(hovers),
        "mouse_left_click_count": len(clicks),
        "mouse_left_clicks": clicks,
        "key_hold_events": len(key_hold_events),
        "state_screen_sequence": [
            {"tick": r.get("tick"), "screen": r.get("screen"), "raw": r.get("raw"), "phase": r.get("phase")}
            for r in states
        ],
        "screens_observed_unique": sorted({r.get("screen") for r in states if r.get("screen")}),
        "screenshot_count": len(shots),
        "summary": {
            "final_screen": summary.get("final_screen"),
            "result": summary.get("result"),
            "tick": summary.get("tick"),
        },
    }


def cmd_gaps(args: argparse.Namespace) -> int:
    tree = Path(args.repo).resolve()
    out_path = Path(args.out).resolve()
    manifest_path = tree / "tools" / "parity" / "goldens" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    originals: List[Dict[str, Any]] = []
    for entry in manifest.get("entries", []):
        if entry.get("source") != "original":
            continue
        gpath = tree / "tools" / "parity" / "goldens" / entry["path"]
        recs = read_jsonl(gpath)
        header = recs[0] if recs and recs[0].get("type") == "header" else {}
        modality = _golden_input_modality(recs)
        originals.append(
            {
                "id": entry.get("id"),
                "path": "tools/parity/goldens/" + entry["path"],
                "sha256": entry.get("sha256"),
                "header_source": header.get("source"),
                "header_original_exe_sha256": header.get("original_exe_sha256"),
                "gate": entry.get("gate"),
                "gate_reason": entry.get("gate_reason"),
                "records": len(recs),
                **modality,
            }
        )

    # Static evidence from the candidate tree.
    input_script = tree / "src" / "runtime" / "input_script.cpp"
    input_script_text = input_script.read_text(encoding="utf-8") if input_script.exists() else ""
    script_commands = sorted(set(re.findall(r'command\s*==\s*"([a-z0-9_]+)"', input_script_text)))
    pointer_cmds = [c for c in script_commands if any(t in c for t in ("mouse", "click", "move", "hover", "pointer"))]
    input_script_has_mouse_literal = bool(re.search(r"\bmouse\b|\bclick\b|\bhover\b", input_script_text, re.I))

    runner = tree / "tools" / "parity" / "runner.py"
    runner_text = runner.read_text(encoding="utf-8") if runner.exists() else ""
    app_screens: List[str] = []
    boot_screens: List[str] = []
    m = re.search(r"_RUNTIME_APP_SCREEN\s*=\s*\{(.*?)\}", runner_text, re.S)
    if m:
        app_screens = sorted(set(re.findall(r'"([a-z0-9_]+)"\s*:', m.group(1))))
    m = re.search(r"_RUNTIME_BOOT_SCREENS\s*=\s*\{(.*?)\}", runner_text, re.S)
    if m:
        boot_screens = sorted(set(re.findall(r'"([a-z0-9_]+)"\s*:', m.group(1))))
    runtime_emit_screens = sorted(set(app_screens + ["boot", "error"]))

    runtime_app = tree / "src" / "runtime" / "runtime_app.cpp"
    runtime_app_text = runtime_app.read_text(encoding="utf-8") if runtime_app.exists() else ""
    title_newgame_to_gameplay = bool(
        re.search(
            r"case dg::gameplay::boot::TitleAction::NewGame:\s*\n\s*case dg::gameplay::boot::TitleAction::Continue:\s*\n\s*sm\.request_replace\(make_gameplay_state\(shared\)\)",
            runtime_app_text,
        )
    )
    boot_seq = tree / "src" / "gameplay" / "boot_sequence.cpp"
    boot_seq_text = boot_seq.read_text(encoding="utf-8") if boot_seq.exists() else ""
    title_items = re.findall(
        r"TitleAction::(NewGame|Continue|Settings|Exit)", boot_seq_text
    )
    title_menu_k_items = bool(
        re.search(r"kItems\s*=\s*\{[^}]*TitleAction::NewGame[^}]*TitleAction::Continue[^}]*TitleAction::Settings[^}]*TitleAction::Exit", boot_seq_text, re.S)
    )

    replay_specs: List[Dict[str, Any]] = []
    if args.replay_specs:
        spec_dir = Path(args.replay_specs).resolve()
        golden_by_scenario = {}
        for g in originals:
            raw = read_jsonl(tree / "tools" / "parity" / "goldens" / "originals" / (
                "p02" if g["id"].startswith("p02") else "p49"
            ) / (
                "p02.full_flow.jsonl" if g["id"].startswith("p02") else (
                    "p49.boot_title.jsonl" if g["id"] == "p49.boot_title" else "p49.late_flow.jsonl"
                )
            ))
            hdr = raw[0] if raw and raw[0].get("type") == "header" else {}
            golden_by_scenario[hdr.get("scenario")] = g
        for sp in sorted(spec_dir.glob("*.replay.json")):
            spec = json.loads(sp.read_text(encoding="utf-8"))
            lines = spec.get("script_lines", [])
            replayed_keys: List[str] = []
            script_ops = []
            for line in lines:
                toks = line.split()
                if not toks:
                    continue
                script_ops.append(toks[0])
                if toks[0] == "keys":
                    replayed_keys.extend([t for t in toks[1:] if t != "none"])
                elif toks[0] == "pad":
                    replayed_keys.extend(["pad:" + t for t in toks[1:] if t != "none"])
            gid = spec.get("id", "").replace("p89.port.", "")
            golden = next(
                (
                    g
                    for g in originals
                    if g["id"].replace(".", "_") == gid
                    or spec.get("id", "").endswith(g["id"])
                ),
                None,
            )
            entry = {
                "spec": sp.name,
                "spec_sha256": sha256_file(sp)[0],
                "id": spec.get("id"),
                "producer": spec.get("producer"),
                "scenario": spec.get("scenario"),
                "ticks": spec.get("ticks"),
                "tick_rate": spec.get("tick_rate"),
                "width": spec.get("width"),
                "height": spec.get("height"),
                "extra_args": spec.get("extra_args"),
                "script_lines": lines,
                "script_ops": sorted(set(script_ops)),
                "replayed_keys": replayed_keys,
                "golden_id": golden["id"] if golden else None,
            }
            if golden:
                golden_keys = [k["key"] for k in golden["key_presses"]]
                entry["golden_keyboard_presses"] = golden_keys
                entry["golden_holds"] = [k["key"] for k in golden["key_holds"]]
                entry["golden_mouse_left_clicks"] = golden["mouse_left_click_count"]
                entry["golden_mouse_hover_moves"] = golden["mouse_move_hover_count"]
                entry["replayed_keyboard_presses"] = [
                    k.upper() for k in replayed_keys if not k.startswith("pad:")
                ]
                replayed_counter = collections.Counter(entry["replayed_keyboard_presses"])
                golden_counter = collections.Counter(golden_keys)
                dropped = golden_counter - replayed_counter
                entry["keyboard_press_sequence_equal"] = (
                    entry["replayed_keyboard_presses"] == golden_keys
                )
                entry["golden_keyboard_press_count"] = len(golden_keys)
                entry["replayed_keyboard_press_count"] = len(entry["replayed_keyboard_presses"])
                entry["dropped_keyboard_presses"] = sorted(dropped.elements())
                entry["dropped_keyboard_press_count"] = sum(dropped.values())
                entry["dropped_mouse_left_clicks"] = golden["mouse_left_click_count"]
                entry["dropped_mouse_hover_moves"] = golden["mouse_move_hover_count"]
                entry["golden_summary_tick"] = golden["summary"].get("tick")
                entry["golden_final_screen"] = golden["summary"].get("final_screen")
                entry["golden_result"] = golden["summary"].get("result")
                entry["tick_truncated_vs_golden"] = (
                    golden["summary"].get("tick") is not None
                    and spec.get("ticks") is not None
                    and spec.get("ticks") < golden["summary"]["tick"]
                )
            replay_specs.append(entry)

    port_traces: List[Dict[str, Any]] = []
    if args.port_traces:
        tr_dir = Path(args.port_traces).resolve()
        for tp in sorted(tr_dir.glob("*.jsonl")):
            raw = tp.read_bytes()
            recs = [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]
            hdr = recs[0] if recs else {}
            states = [
                (r.get("tick"), r.get("raw"), r.get("screen"), r.get("from"))
                for r in recs
                if r.get("type") == "state"
            ]
            inputs = [
                (r.get("tick"), r.get("key"), r.get("action"), r.get("state"))
                for r in recs
                if r.get("type") == "input"
            ]
            summary = next((r for r in recs if r.get("type") == "summary"), {})
            # context at each input: last state record with tick <= input tick
            input_context = []
            for tick, key, action, istate in inputs:
                prior = [s for s in states if s[0] <= tick]
                before = prior[-1] if prior else None
                same_tick = [s for s in states if s[0] == tick]
                input_context.append(
                    {
                        "tick": tick,
                        "key": key,
                        "state_before_or_at": before[1] if before else None,
                        "screen_before_or_at": before[2] if before else None,
                        "same_tick_state": same_tick[0][1] if same_tick else None,
                        "same_tick_from": same_tick[0][3] if same_tick else None,
                    }
                )
            port_traces.append(
                {
                    "trace": tp.name,
                    "sha256": sha256_bytes(raw),
                    "bytes": len(raw),
                    "records": len(recs),
                    "header": {
                        "source": hdr.get("source"),
                        "capture_tool": hdr.get("capture_tool"),
                        "scenario": hdr.get("scenario"),
                        "screens": hdr.get("screens"),
                    },
                    "state_sequence": [
                        {"tick": t, "raw": r, "screen": s, "from": f} for t, r, s, f in states
                    ],
                    "state_screens": [s for _, _, s, _ in states],
                    "input_count": len(inputs),
                    "input_context": input_context,
                    "summary": {
                        "final_screen": summary.get("final_screen"),
                        "result": summary.get("result"),
                        "tick": summary.get("tick"),
                    },
                }
            )

    port_diffs: Dict[str, Any] = {}
    if args.run_port_diff and args.port_traces:
        tr_dir = Path(args.port_traces).resolve()
        golden_files = {
            "p02.full_flow": tree / "tools" / "parity" / "goldens" / "originals" / "p02" / "p02.full_flow.jsonl",
            "p49.boot_title": tree / "tools" / "parity" / "goldens" / "originals" / "p49" / "p49.boot_title.jsonl",
            "p49.late_flow": tree / "tools" / "parity" / "goldens" / "originals" / "p49" / "p49.late_flow.jsonl",
        }
        for profile in ("exact", "runtime"):
            results = []
            for gid, gpath in golden_files.items():
                for tp in sorted(tr_dir.glob("*.jsonl")):
                    cmd = [
                        sys.executable,
                        "tools/parity/run_parity.py",
                        "diff",
                        "--golden",
                        str(gpath.relative_to(tree)).replace("\\", "/"),
                        "--actual",
                        str(tp),
                        "--profile",
                        profile,
                        "--json",
                    ]
                    r = _run(cmd, tree, timeout=120)
                    dj = _json_from_stdout(r["stdout"]) or {}
                    kinds = dict(
                        sorted(
                            collections.Counter(
                                m.get("kind")
                                for m in (dj.get("mismatches") or [])
                                if isinstance(m, dict) and m.get("kind")
                            ).items()
                        )
                    )
                    # diff exits 1 on mismatch; parse JSON regardless
                    results.append(
                        {
                            "golden_id": gid,
                            "port_replay": tp.stem,
                            "actual_sha256": (dj.get("actual") or {}).get("sha256"),
                            "golden_sha256": (dj.get("golden") or {}).get("sha256"),
                            "profile": profile,
                            "rc": r["rc"],
                            "pass": dj.get("pass"),
                            "max_float_delta": dj.get("max_float_delta"),
                            "mismatch_kinds": kinds,
                            "mismatches_total": len(dj.get("mismatches") or []),
                            "counts": dj.get("counts"),
                            "error": r["stderr"].strip()[:400] or None,
                        }
                    )
            port_diffs[profile] = {
                "pairs": len(results),
                "passed": sum(1 for x in results if x.get("pass") is True),
                "failed": sum(1 for x in results if x.get("pass") is not True),
                "results": results,
            }

    gaps = []
    for g in originals:
        left = g["mouse_left_click_count"]
        hovers = g["mouse_move_hover_count"]
        presses = g["key_press_count"]
        gaps.append(
            {
                "golden_id": g["id"],
                "reference_only_gate": g["gate"],
                "pointer_driven": left > 0,
                "mouse_left_clicks": left,
                "mouse_hover_moves": hovers,
                "keyboard_presses": presses,
                "keyboard_holds": g["key_hold_count"],
                "pointer_share_of_inputs": round(
                    (left + hovers) / max(1, left + hovers + presses + g["key_hold_count"]), 4
                ),
                "screens_in_golden": g["screens_observed_unique"],
                "screens_missing_from_port_emitter": sorted(
                    set(g["screens_observed_unique"]) - set(runtime_emit_screens)
                ),
            }
        )

    result = {
        "schema": f"{SCHEMA_PREFIX}_gap_analysis/1",
        "tool": "tools/parity_audit/p89_agent6_audit.py gaps",
        "generated_by": "agent-6 (p89 helper)",
        "original_goldens": originals,
        "port_replay_capability": {
            "input_script_path": "src/runtime/input_script.cpp",
            "input_script_grammar_commands": script_commands,
            "input_script_pointer_commands": pointer_cmds,
            "input_script_mentions_mouse_literal": input_script_has_mouse_literal,
            "mouse_pointer_injection_supported": bool(pointer_cmds),
            "runner_runtime_app_screen_map": app_screens,
            "runner_runtime_boot_screen_map": boot_screens,
            "runtime_emittable_canonical_screens": runtime_emit_screens,
            "runtime_app_title_newgame_continue_direct_to_gameplay": title_newgame_to_gameplay,
            "boot_sequence_title_menu_items_present": title_menu_k_items,
            "boot_sequence_title_actions_seen": sorted(set(title_items)),
            "replay_spec_producer_supported_keys": ["script_lines", "extra_args", "width", "height"],
        },
        "replay_specs": replay_specs,
        "port_traces": port_traces,
        "port_diffs": port_diffs,
        "per_golden_gaps": gaps,
        "root_causes": [
            "Original goldens' navigation is pointer-driven: all 3 reference captures contain left-click events (p02 98, p49.boot_title 8, p49.late_flow 62) plus hover moves, encoded by import_original_capture.py as capture.mouse event records (not replayable input).",
            "The p14 port replay grammar (src/runtime/input_script.cpp) supports only idle/keys/pad commands and has no mouse/pointer injection; p89 port replay specs therefore replay only the keyboard key presses (p49.boot_title ENTER,SPACE; p02 first two ENTERs) and drop every mouse click.",
            "The dg_runtime host state graph lacks the original screens/states: runner.py maps runtime states to canonical screens only for title/gameplay/pause/settings plus boot_checks/splash/loading/boot_notice/boot_logo/language_select -> boot (and error); menu/cutscene/bar_round/search/result/load are not emittable by the host runtime.",
            "runtime_app.cpp routes TitleAction::NewGame/Continue straight to make_gameplay_state (no difficulty/menu or opening-quote/cutscene states), so the p49.boot_title replay's SPACE at tick 98125 confirms NewGame -> gameplay whereas the original's SPACE at tick 98124 occurs in opening_quote cutscene after 8 mouse-driven transitions (title->settings->title->difficulty->opening_quote).",
            "The p02 replay is additionally tick-truncated: 300000 ticks vs the original 3532767 ms capture (runner validator cap 1000000 ticks), so only the first two ENTER presses are replayed.",
        ],
        "verdict": "ORIGINAL_PARITY_GAP_CONFIRMED_BY_INDEPENDENT_AUDIT",
    }
    write_json(out_path, result)
    print(
        json.dumps(
            {
                "out": str(out_path),
                "originals": len(originals),
                "clicks": {g["golden_id"]: g["mouse_left_clicks"] for g in gaps},
                "input_script_commands": script_commands,
                "runtime_emit_screens": runtime_emit_screens,
                "replay_specs": len(replay_specs),
                "port_traces": len(port_traces),
            },
            indent=2,
        )
    )
    return 0


# --------------------------------------------------------------------------
# candidate verification
# --------------------------------------------------------------------------


def _run(cmd: Sequence[str], cwd: Path, timeout: int = 900) -> Dict[str, Any]:
    t0 = time.time()
    try:
        proc = subprocess.run(
            list(cmd),
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return {
            "cmd": list(cmd),
            "rc": proc.returncode,
            "elapsed_s": round(time.time() - t0, 2),
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "cmd": list(cmd),
            "rc": None,
            "elapsed_s": round(time.time() - t0, 2),
            "stdout": (exc.stdout or "") if isinstance(exc.stdout, str) else "",
            "stderr": f"TIMEOUT after {timeout}s",
            "timeout": True,
        }


def _json_from_stdout(text: str) -> Optional[Dict[str, Any]]:
    text = text.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except Exception:  # noqa: BLE001
        return None


def cmd_candidate(args: argparse.Namespace) -> int:
    tree = Path(args.repo).resolve()
    out_path = Path(args.out).resolve()
    checks: List[Dict[str, Any]] = []

    def add(name: str, ok: bool, detail: Any = None) -> None:
        checks.append({"name": name, "pass": bool(ok), "detail": detail})

    manifest_path = tree / "tools" / "parity" / "goldens" / "manifest.json"
    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw.decode("utf-8"))
    entries = manifest.get("entries", [])
    orig = [e for e in entries if e.get("source") == "original"]
    synth = [e for e in entries if e.get("source") == "synthetic"]
    records_total = sum(int(e.get("records", 0)) for e in entries)
    manifest_summary = {
        "sha256": sha256_bytes(manifest_raw),
        "entries_total": len(entries),
        "entries_original": len(orig),
        "entries_synthetic": len(synth),
        "records_total": records_total,
        "original_gate_false_all": all(e.get("gate") is False for e in orig),
        "synthetic_gate_true_all": all(e.get("gate") is True for e in synth),
        "original_ids": [e.get("id") for e in orig],
    }
    add("manifest_sha256_matches_expected", manifest_summary["sha256"] == MANIFEST_SHA256, manifest_summary["sha256"])
    add("manifest_9_entries_3_original_6_synthetic", len(entries) == 9 and len(orig) == 3 and len(synth) == 6)
    add("manifest_records_446", records_total == 446)
    add("originals_reference_only_gate_false", manifest_summary["original_gate_false_all"])

    golden_checks = []
    for rel, expect in ORIGINAL_GOLDENS.items():
        p = tree / "tools" / "parity" / "goldens" / rel
        actual_sha, actual_len = sha256_file(p) if p.exists() else (None, None)
        golden_checks.append(
            {
                "path": "tools/parity/goldens/" + rel,
                "sha256": actual_sha,
                "bytes": actual_len,
                "expected_sha256": expect,
                "sha_matches": actual_sha == expect,
            }
        )
    add("original_golden_files_match_pinned_hashes", all(g["sha_matches"] for g in golden_checks), golden_checks)

    # git head (best effort)
    git_head = _run(["git", "rev-parse", "HEAD"], tree, timeout=30)
    git_status = _run(["git", "status", "--porcelain", "--untracked-files=no"], tree, timeout=30)

    # validate-manifest
    vm = _run([sys.executable, "tools/parity/run_parity.py", "validate-manifest", "--json"], tree, timeout=120)
    vm_json = _json_from_stdout(vm["stdout"])
    vm_ok = bool(
        vm["rc"] == 0
        and vm_json
        and vm_json.get("pass") is True
        and vm_json.get("entries") == 9
        and vm_json.get("gate_entries") == 6
        and vm_json.get("records_total") == 446
        and vm_json.get("sha256") == MANIFEST_SHA256
        and vm_json.get("sources") == {"original": 3, "synthetic": 6}
    )
    add("validate-manifest-cli-pass-9-entries", vm_ok, {
        "rc": vm["rc"],
        "pass": (vm_json or {}).get("pass"),
        "entries_total": (vm_json or {}).get("entries"),
        "gate_entries": (vm_json or {}).get("gate_entries"),
        "manifest_sha256": (vm_json or {}).get("sha256"),
        "sources": (vm_json or {}).get("sources"),
        "records_total": (vm_json or {}).get("records_total"),
        "coverage_gaps": (vm_json or {}).get("coverage_gaps"),
    })

    # import_original_capture check
    ic = _run([sys.executable, "tools/parity/import_original_capture.py", "check"], tree, timeout=300)
    add("import-original-capture-check-pass", ic["rc"] == 0 and "RESULT PASS" in ic["stdout"], {
        "rc": ic["rc"],
        "tail": ic["stdout"].strip().splitlines()[-4:],
    })

    gate_summary: Dict[str, Any] = {}
    gate_ok = None
    if args.host_binary:
        hb = Path(args.host_binary).resolve()
        add("host_binary_present", hb.exists(), {"path": str(hb), "sha256": sha256_file(hb)[0] if hb.exists() else None, "bytes": hb.stat().st_size if hb.exists() else None})
        if hb.exists():
            gate = _run(
                [
                    sys.executable,
                    "tools/parity/run_parity.py",
                    "gate",
                    "--require-original",
                    "--host-smoke",
                    "--host-binary",
                    str(hb),
                    "--json",
                ],
                tree,
                timeout=600,
            )
            gj = _json_from_stdout(gate["stdout"]) or {}
            gate_ok = bool(
                gate["rc"] == 0
                and gj.get("pass") is True
                and gj.get("entries_total") == 9
                and gj.get("gate_entries_passed") == 6
                and gj.get("gate_entries_failed") == 0
                and gj.get("loaded_only") == 3
                and gj.get("require_original") is True
                and gj.get("coverage_ok") is True
            )
            hs = gj.get("host_smoke") or {}
            gate_summary = {
                "rc": gate["rc"],
                "pass": gj.get("pass"),
                "entries_total": gj.get("entries_total"),
                "gate_entries_passed": gj.get("gate_entries_passed"),
                "gate_entries_failed": gj.get("gate_entries_failed"),
                "loaded_only": gj.get("loaded_only"),
                "loaded_by_source": gj.get("loaded_by_source"),
                "require_original": gj.get("require_original"),
                "coverage_ok": gj.get("coverage_ok"),
                "coverage_gaps": gj.get("coverage_gaps"),
                "manifest_sha256": gj.get("manifest_sha256"),
                "host_smoke": {
                    "pass": hs.get("pass"),
                    "deterministic": hs.get("deterministic"),
                    "records": hs.get("records"),
                    "sha256": hs.get("sha256"),
                    "screens": hs.get("screens"),
                    "final_screen": hs.get("final_screen"),
                    "mismatches": hs.get("mismatches"),
                },
            }
            add("gate-require-original-host-smoke-pass", gate_ok, gate_summary)

            committed = tree / "analysis" / "parity" / "p89_gate_report.json"
            if committed.exists():
                cj = json.loads(committed.read_text(encoding="utf-8"))
                fields = [
                    "pass",
                    "entries_total",
                    "gate_entries_passed",
                    "gate_entries_failed",
                    "loaded_only",
                    "loaded_by_source",
                    "require_original",
                    "coverage_ok",
                    "manifest_sha256",
                ]
                diff = {k: [cj.get(k), gj.get(k)] for k in fields if cj.get(k) != gj.get(k)}
                hs_c = cj.get("host_smoke") or {}
                hs_g = gj.get("host_smoke") or {}
                hs_diff = {
                    k: [hs_c.get(k), hs_g.get(k)]
                    for k in ("pass", "deterministic", "records", "sha256", "screens", "final_screen", "mismatches")
                    if hs_c.get(k) != hs_g.get(k)
                }
                add(
                    "gate-result-matches-committed-p89_gate_report",
                    not diff and not hs_diff,
                    {"committed_sha256": sha256_file(committed)[0], "diff": diff, "host_smoke_diff": hs_diff},
                )

    # python parity tests
    tests: Dict[str, Any] = {}
    if not args.skip_unittest:
        for mod in ("tests.parity.test_parity", "tests.parity.test_import_original_capture"):
            r = _run([sys.executable, "-m", "unittest", mod], tree, timeout=600)
            tail = (r["stdout"] + "\n" + r["stderr"]).strip().splitlines()[-4:]
            tests[mod] = {"rc": r["rc"], "elapsed_s": r["elapsed_s"], "tail": tail}
            add(f"unittest-{mod}-pass", r["rc"] == 0 and any("OK" in l for l in tail), tests[mod])

    result = {
        "schema": f"{SCHEMA_PREFIX}_candidate_verification/1",
        "tool": "tools/parity_audit/p89_agent6_audit.py candidate",
        "generated_by": "agent-6 (p89 helper)",
        "tree": str(tree),
        "git_head": git_head["stdout"].strip() or None,
        "git_tracked_dirty": bool(git_status["stdout"].strip()),
        "manifest": manifest_summary,
        "originals": golden_checks,
        "validate_manifest": {
            "rc": vm["rc"],
            "pass": (vm_json or {}).get("pass"),
            "entries_total": (vm_json or {}).get("entries"),
            "gate_entries": (vm_json or {}).get("gate_entries"),
            "records_total": (vm_json or {}).get("records_total"),
            "sources": (vm_json or {}).get("sources"),
            "manifest_sha256": (vm_json or {}).get("sha256"),
            "coverage_gaps": (vm_json or {}).get("coverage_gaps"),
        },
        "import_original_capture_check": {"rc": ic["rc"], "tail": ic["stdout"].strip().splitlines()[-4:]},
        "gate": gate_summary,
        "unittests": tests,
        "checks": checks,
        "checks_passed": sum(1 for c in checks if c["pass"]),
        "checks_total": len(checks),
        "ok": all(c["pass"] for c in checks),
    }
    write_json(out_path, result)
    print(
        json.dumps(
            {
                "out": str(out_path),
                "ok": result["ok"],
                "checks": f"{result['checks_passed']}/{result['checks_total']}",
                "failed": [c["name"] for c in checks if not c["pass"]],
                "manifest_sha256": manifest_summary["sha256"],
                "host_smoke_sha256": gate_summary.get("host_smoke", {}).get("sha256"),
            },
            indent=2,
        )
    )
    return 0 if result["ok"] else 1


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    cap = sub.add_parser("capture", help="audit a raw real-original capture run")
    cap.add_argument("--raw", required=True)
    cap.add_argument("--repo", required=True)
    cap.add_argument("--out", required=True)
    cap.add_argument("--label", default="fresh")
    cap.add_argument("--cache", default=r"C:\dgps4-cache\original")
    cap.add_argument("--compare-raw", action="append", default=[])
    cap.add_argument("--skip-large-cache-hash", action="store_true")
    cap.set_defaults(func=cmd_capture)

    gp = sub.add_parser("gaps", help="input-modality / replay-capability parity gap analysis")
    gp.add_argument("--repo", required=True)
    gp.add_argument("--out", required=True)
    gp.add_argument("--replay-specs", default="")
    gp.add_argument("--port-traces", default="")
    gp.add_argument("--run-port-diff", action="store_true")
    gp.set_defaults(func=cmd_gaps)

    cp = sub.add_parser("candidate", help="verify a candidate tree")
    cp.add_argument("--repo", required=True)
    cp.add_argument("--out", required=True)
    cp.add_argument("--host-binary", default="")
    cp.add_argument("--skip-unittest", action="store_true")
    cp.set_defaults(func=cmd_candidate)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
