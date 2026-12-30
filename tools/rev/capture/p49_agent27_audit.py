#!/usr/bin/env python3
"""Agent-27 independent audit / signature export for the p49 capture bundles.

This is a standalone, stdlib-only verifier written for the p49 helper slice.  It
does not import the owner's p49_evidence.py or p49_verify_independent.py.  It
reads the committed compact text bundles, decodes every base64 PNG itself
(PNG chunk CRC, zlib inflate, scanline unfiltering), recomputes every hash,
pixel digest, luma statistic and 16x9 signature, cross-checks manifest,
trace, sidecars and env/scenario/provenance, and enforces the capture contract
(original exe sha256, WARP flags, SendInput inputs, 960x540 <= 1 MiB frames,
no raw game/binary files).

It also applies a small visual-review ledger (agent-27 inspected every decoded
frame) so that mislabelled owner records are reported explicitly instead of
being silently trusted, and can export an independent 16x9 signature pack for
states missing from the p02 32-reference set.

Usage:
  python tools/rev/capture/p49_agent27_audit.py audit \
    --bundle analysis/rev/captures/p49/boot_title \
    --bundle analysis/rev/captures/p49/late_flow \
    --ledger tools/rev/capture/p49_agent27_visual_ledger.json \
    --json-out analysis/rev/captures/p49_verify_agent27/audit.json

  python tools/rev/capture/p49_agent27_audit.py pack \
    --boot-bundle analysis/rev/captures/p49/boot_title \
    --late-bundle analysis/rev/captures/p49/late_flow \
    --ledger tools/rev/capture/p49_agent27_visual_ledger.json \
    --plan tools/rev/capture/p49_agent27_sig_plan.json \
    --p02-refs tools/rev/capture/refs/p02_golden_refs.json \
    --out analysis/rev/captures/p49_verify_agent27/sigs_960x540.json
"""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import math
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

SCHEMA_BUNDLE = "dgps4.p49_bundle/1"
SCHEMA_TRACE = "dgps4.capture_trace/1"
SCHEMA_LEDGER = "dgps4.p49_agent27_visual_review/1"
SCHEMA_PACK = "dgps4.p49_agent27_sigs/1"
SCHEMA_PLAN = "dgps4.p49_agent27_sig_plan/1"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_BYTES = 151393064
EXE_BASENAME = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
MAX_PNG_BYTES = 1024 * 1024
EXPECTED_WIDTH = 960
EXPECTED_HEIGHT = 540
SIG_GRID = (16, 9)
SIG_LEN = SIG_GRID[0] * SIG_GRID[1]
FORBIDDEN_SUFFIXES = (
    ".exe", ".dll", ".pak", ".ucas", ".utoc", ".sav", ".wav", ".wem",
    ".ogg", ".mp3", ".mp4", ".png", ".jpg", ".jpeg", ".bmp", ".gif",
    ".zip", ".7z", ".rar", ".tar", ".gz", ".bin",
)
HEX64 = set("0123456789abcdef")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_hex64(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in HEX64 for c in value)


def utc_text(value) -> bool:
    """Validate the fixed ISO-8601 Z form used by dgps4.capture_trace/1."""
    if not isinstance(value, str) or len(value) < 20 or not value.endswith("Z"):
        return False
    return value[4:5] == "-" and value[7:8] == "-" and value[10:11] == "T" and value[13:14] == ":"


def load_jsonl(path: Path) -> tuple[bytes, list[dict]]:
    raw = path.read_bytes()
    if b"\r" in raw:
        raise ValueError("CRLF trace (published bundles must be LF-normalized)")
    records = []
    for lineno, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        obj = json.loads(line)
        if not isinstance(obj, dict):
            raise ValueError(f"trace line {lineno} is not an object")
        records.append(obj)
    return raw, records


def decode_png(data: bytes) -> dict:
    """Decode an 8-bit RGB/RGBA non-interlaced PNG to packed RGB bytes."""
    sig = b"\x89PNG\r\n\x1a\n"
    if len(data) < 8 or data[:8] != sig:
        raise ValueError("bad PNG signature")
    pos = 8
    ihdr = None
    idat = bytearray()
    chunks: list[tuple[str, int]] = []
    ended = False
    while pos < len(data):
        if pos + 12 > len(data):
            raise ValueError("truncated PNG chunk header")
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        body_end = pos + 8 + length
        if body_end + 4 > len(data):
            raise ValueError(f"truncated PNG chunk {tag!r}")
        body = data[pos + 8:body_end]
        (stored_crc,) = struct.unpack(">I", data[body_end:body_end + 4])
        if (zlib.crc32(tag + body) & 0xFFFFFFFF) != stored_crc:
            raise ValueError(f"CRC mismatch in {tag!r}")
        chunks.append((tag.decode("latin1"), length))
        if tag == b"IHDR":
            if length != 13 or ihdr is not None:
                raise ValueError("bad IHDR")
            w, h, depth, ctype, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or ctype not in (2, 6) or comp != 0 or filt != 0 or interlace != 0:
                raise ValueError("only non-interlaced 8-bit RGB/RGBA PNG is supported")
            if not (1 <= w <= 8192 and 1 <= h <= 8192):
                raise ValueError("implausible PNG dimensions")
            ihdr = (w, h, ctype)
        elif tag == b"IDAT":
            if ihdr is None:
                raise ValueError("IDAT before IHDR")
            idat += body
        elif tag == b"IEND":
            if length != 0:
                raise ValueError("non-empty IEND")
            ended = True
            pos = body_end + 4
            break
        pos = body_end + 4
    if not ended or ihdr is None or not idat:
        raise ValueError("missing IHDR/IDAT/IEND")
    w, h, ctype = ihdr
    ch = 3 if ctype == 2 else 4
    stride = w * ch
    raw = zlib.decompress(bytes(idat))
    expect = h * (stride + 1)
    if len(raw) != expect:
        raise ValueError(f"PNG scanline size {len(raw)} != {expect}")
    rgb = bytearray(w * h * 3)
    prev = bytearray(stride)
    off = 0
    for y in range(h):
        ftype = raw[off]
        off += 1
        row = bytearray(raw[off:off + stride])
        off += stride
        if ftype == 0:
            pass
        elif ftype == 1:
            for i in range(ch, stride):
                row[i] = (row[i] + row[i - ch]) & 255
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 255
        elif ftype == 3:
            for i in range(stride):
                left = row[i - ch] if i >= ch else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 255
        elif ftype == 4:
            for i in range(stride):
                a = row[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[i] = (row[i] + pred) & 255
        else:
            raise ValueError(f"unsupported PNG filter {ftype}")
        prev = row
        d = y * w * 3
        if ch == 3:
            rgb[d:d + w * 3] = row
        else:
            rgb[d:d + w * 3:3] = row[0::4]
            rgb[d + 1:d + w * 3:3] = row[1::4]
            rgb[d + 2:d + w * 3:3] = row[2::4]
    return {"width": w, "height": h, "ctype": ctype, "chunks": chunks, "rgb": bytes(rgb)}


def luma_stats_sig(rgb: bytes, w: int, h: int) -> tuple[dict, list[float]]:
    """Recompute the published 16x9 block-mean luma signature and stats."""
    count = total = lit = 0
    sumsq = 0.0
    for y in range(0, h, 2):
        base = y * w * 3
        for x in range(0, w, 2):
            o = base + x * 3
            luma = (77 * rgb[o] + 150 * rgb[o + 1] + 29 * rgb[o + 2]) >> 8
            total += luma
            sumsq += luma * luma
            if luma > 24:
                lit += 1
            count += 1
    mean = total / count
    var = max(0.0, sumsq / count - mean * mean)
    stats = {
        "mean_luma": round(mean, 3),
        "std_luma": round(var ** 0.5, 3),
        "lit_ratio": round(lit / count, 5),
        "sample_step": 2,
    }
    sig: list[float] = []
    gx, gy = SIG_GRID
    for gy_i in range(gy):
        y0 = gy_i * h // gy
        y1 = max(y0 + 1, (gy_i + 1) * h // gy)
        for gx_i in range(gx):
            x0 = gx_i * w // gx
            x1 = max(x0 + 1, (gx_i + 1) * w // gx)
            s = cnt = 0
            for y in range(y0, y1, max(1, (y1 - y0) // 24)):
                base = y * w * 3
                for x in range(x0, x1, max(1, (x1 - x0) // 24)):
                    o = base + x * 3
                    s += (77 * rgb[o] + 150 * rgb[o + 1] + 29 * rgb[o + 2]) >> 8
                    cnt += 1
            sig.append(s / max(1, cnt))
    return stats, sig


def sig_mad(a, b) -> float:
    if not isinstance(a, list) or not isinstance(b, list) or len(a) != SIG_LEN or len(b) != SIG_LEN:
        return 255.0
    return sum(abs(float(x) - float(y)) for x, y in zip(a, b)) / SIG_LEN


def load_ledger(path: Path | None) -> dict:
    if path is None:
        return {"reviewed": {}, "corrections": []}
    led = json.loads(path.read_text(encoding="utf-8"))
    if led.get("schema") != SCHEMA_LEDGER:
        raise ValueError("bad visual ledger schema")
    return led


def audit_bundle(bundle: Path, ledger: dict | None = None, collect_sigs: bool = False) -> dict:
    bundle = Path(bundle)
    errors: list[str] = []
    warnings: list[str] = []
    checks: dict[str, object] = {}
    report: dict = {
        "bundle": bundle.name,
        "ok": False,
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
        "shots": [],
    }
    sigs_by_tag: dict[str, list[float]] = {}

    def err(msg: str) -> None:
        errors.append(msg)

    def warn(msg: str) -> None:
        warnings.append(msg)

    if not bundle.is_dir():
        err(f"bundle directory missing: {bundle}")
        return report

    # Raw game/media/binaries must never be present in a committed text bundle.
    raw_hits = []
    for p in sorted(bundle.rglob("*")):
        if p.is_file() and any(p.name.lower().endswith(sfx) for sfx in FORBIDDEN_SUFFIXES):
            raw_hits.append(p.relative_to(bundle).as_posix())
    checks["no_forbidden_raw_files"] = not raw_hits
    if raw_hits:
        err(f"forbidden raw files in bundle: {raw_hits}")

    manifest_path = bundle / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        err(f"cannot read manifest.json: {exc}")
        return report
    report["name"] = manifest.get("name")
    report["kind"] = manifest.get("kind")
    report["description"] = manifest.get("description")
    report["host"] = manifest.get("host")
    report["user"] = manifest.get("user")
    report["fresh_userdata"] = manifest.get("fresh_userdata")
    report["game_args"] = manifest.get("game_args")

    checks["schema_bundle"] = manifest.get("schema") == SCHEMA_BUNDLE
    if not checks["schema_bundle"]:
        err(f"manifest schema is {manifest.get('schema')!r}")
    checks["exe_sha256"] = manifest.get("exe_sha256") == EXE_SHA256
    if not checks["exe_sha256"]:
        err("manifest exe_sha256 does not match the pinned original shipping exe")
    checks["exe_bytes"] = manifest.get("exe_bytes") == EXE_BYTES
    if not checks["exe_bytes"]:
        err("manifest exe_bytes does not match pinned original shipping exe size")
    exe_path = str(manifest.get("exe", ""))
    checks["exe_path_basename"] = exe_path.replace("\\", "/").rsplit("/", 1)[-1] == EXE_BASENAME
    if not checks["exe_path_basename"]:
        err("manifest exe path is not the original shipping exe")
    args = str(manifest.get("game_args", ""))
    checks["warp_args"] = all(tok in args.split() for tok in ("-d3d11", "-AllowSoftwareRendering"))
    if not checks["warp_args"]:
        err("manifest game_args missing -d3d11/-AllowSoftwareRendering WARP flags")
    checks["windowed_args"] = all(tok in args.split() for tok in ("-windowed", "-ResX=960", "-ResY=540"))
    if not checks["windowed_args"]:
        warn("manifest game_args does not record the 960x540 windowed args")

    # File hash checks for env/scenario/provenance blocks.
    def verify_file_block(label: str, block, required: bool) -> None:
        if block is None:
            if required:
                err(f"manifest missing {label} block")
            return
        rel = block.get("file") if isinstance(block, dict) else None
        if not isinstance(rel, str):
            err(f"manifest {label} block missing file")
            return
        fp = bundle / rel
        if not fp.is_file():
            err(f"{label} file missing: {rel}")
            return
        data = fp.read_bytes()
        if block.get("bytes") != len(data):
            err(f"{label} bytes mismatch ({block.get('bytes')} != {len(data)})")
        if block.get("sha256") != sha256_hex(data):
            err(f"{label} sha256 mismatch")
        if label == "trace" and block is not None and "source_trace" in block:
            # Interactive p02 traces may be LF-normalized; verify metadata shape.
            src = block["source_trace"]
            if not isinstance(src, dict) or not is_hex64(src.get("raw_sha256")):
                err("trace.source_trace metadata invalid")

    verify_file_block("trace", manifest.get("trace"), True)
    verify_file_block("env", manifest.get("env"), True)
    verify_file_block("scenario", manifest.get("scenario"), True)
    verify_file_block("provenance", manifest.get("provenance"), False)

    env = {}
    try:
        env = json.loads((bundle / "env.json").read_text(encoding="utf-8"))
        report["env"] = {
            "host": env.get("host"), "user": env.get("user"), "screen": env.get("screen"),
            "exe_sha256": env.get("exe_sha256"), "game_args": env.get("game_args"),
            "producer": env.get("producer"),
        }
        if env.get("exe_sha256") != EXE_SHA256:
            err("env.json exe_sha256 mismatch")
        if env.get("host") != manifest.get("host") or env.get("user") != manifest.get("user"):
            warn("env host/user differs from manifest")
    except Exception as exc:
        err(f"cannot read env.json: {exc}")

    # Parse and validate the LF trace.
    trace_bytes = b""
    records: list[dict] = []
    try:
        trace_bytes, records = load_jsonl(bundle / "trace.jsonl")
    except Exception as exc:
        err(f"cannot read trace.jsonl: {exc}")

    seq_ok = bool(records) and all(r.get("seq") == i for i, r in enumerate(records, 1))
    checks["trace_seq_contiguous"] = seq_ok
    if not seq_ok:
        err("trace seq is not contiguous 1..N in file order")
    schema_ok = bool(records) and all(r.get("schema") == SCHEMA_TRACE for r in records)
    checks["trace_schema"] = schema_ok
    if not schema_ok:
        err("trace record schema mismatch")
    ts_ok = all(utc_text(r.get("ts_utc")) for r in records)
    ts_mono = ts_ok and all(records[i]["ts_utc"] <= records[i + 1]["ts_utc"] for i in range(len(records) - 1))
    checks["trace_timestamps_monotonic"] = ts_mono
    if not ts_mono:
        err("trace timestamps missing/malformed or not monotonic")
    t_ms_ok = all(isinstance(r.get("t_ms"), int) and r["t_ms"] >= 0 for r in records)
    t_ms_mono = t_ms_ok and all(records[i]["t_ms"] <= records[i + 1]["t_ms"] for i in range(len(records) - 1))
    checks["trace_t_ms_monotonic"] = t_ms_mono
    if not t_ms_mono:
        err("trace t_ms missing or not monotonic")

    types = Counter(r.get("type") for r in records)
    sessions = [r for r in records if r.get("type") == "session_start"]
    sessions_ok = bool(sessions) and all(r.get("exe_sha256") == EXE_SHA256 for r in sessions)
    checks["trace_session_exe"] = sessions_ok
    if not sessions_ok:
        err("trace session_start missing or exe_sha256 mismatch")
    launches = [r for r in records if r.get("type") == "process_launch"]
    checks["trace_process_launch"] = len(launches) >= 1
    if not launches:
        err("trace has no process_launch")
    inputs = [r for r in records if r.get("type") == "input"]
    modes = sorted({r.get("mode") for r in inputs})
    inputs_ok = bool(inputs) and modes == ["sendinput"]
    checks["inputs_sendinput_only"] = inputs_ok
    if not inputs_ok:
        err(f"inputs missing or not SendInput-only: modes={modes}")
    trace_ok_launch = all(r.get("exe_sha256") in (None, EXE_SHA256) for r in sessions)
    if not trace_ok_launch:
        err("trace session exe hash mismatch")

    trace_shots = [r for r in records if r.get("type") == "screenshot"]
    trace_by_tag: dict[str, list[dict]] = {}
    for r in trace_shots:
        trace_by_tag.setdefault(r.get("tag"), []).append(r)
    trace_block = manifest.get("trace", {})
    checks["trace_sha256"] = bool(trace_bytes) and sha256_hex(trace_bytes) == trace_block.get("sha256")
    if not checks["trace_sha256"]:
        err("trace sha256 mismatch")
    checks["trace_record_count"] = trace_block.get("records") == len(records)
    if not checks["trace_record_count"]:
        err(f"trace records {trace_block.get('records')} != {len(records)}")
    checks["trace_screenshot_count"] = trace_block.get("screenshots_in_trace") == len(trace_shots)
    if not checks["trace_screenshot_count"]:
        err(f"trace screenshots_in_trace {trace_block.get('screenshots_in_trace')} != {len(trace_shots)}")

    kind = manifest.get("kind")
    rr = manifest.get("run_result") or {}
    allowed_rr = {"ok"} if kind == "plan" else {"ok", "interactive-ctl-exit"}
    checks["run_result_status"] = rr.get("status") in allowed_rr
    if not checks["run_result_status"]:
        err(f"run_result status {rr.get('status')!r} not in {sorted(allowed_rr)}")
    checks["run_result_shots"] = rr.get("shots") == len(trace_shots)
    if not checks["run_result_shots"]:
        err(f"run_result shots {rr.get('shots')} != {len(trace_shots)} trace screenshots")
    if rr.get("records") != len(records):
        warn(f"run_result.records {rr.get('records')} != trace record count {len(records)}")
    if records and rr.get("finished_utc") is not None and rr.get("finished_utc") != records[-1].get("ts_utc"):
        err("run_result finished_utc != last trace timestamp")
    if records and rr.get("derived_from_trace"):
        if rr.get("elapsed_ms") != records[-1].get("t_ms"):
            err("run_result elapsed_ms != last trace t_ms with derived_from_trace=true")
    checks["trace_terminal_process_terminated"] = dict(types).get("process_terminated", 0) >= 1
    if not checks["trace_terminal_process_terminated"]:
        warn("trace has no process_terminated record")

    distinct_pixels: set[str] = set()
    shot_tags: list[str] = []
    total_png_bytes = 0
    max_png_bytes = 0
    reports_shots: list[dict] = []
    effective_labels: dict[str, str] = {}
    ledger_corrections = []
    review_info: dict = {}
    manifest_shots = manifest.get("shots", [])
    if not isinstance(manifest_shots, list) or not manifest_shots:
        err("manifest shots missing")
        manifest_shots = []

    checks["shot_count"] = manifest.get("shot_count") == len(manifest_shots)
    if not checks["shot_count"]:
        err(f"manifest shot_count {manifest.get('shot_count')} != {len(manifest_shots)}")
    if manifest.get("omitted_shot_count") != max(0, len(trace_shots) - len(manifest_shots)):
        err("manifest omitted_shot_count inconsistent with trace screenshot count")

    labels = manifest.get("labels", {})
    if not isinstance(labels, dict):
        err("manifest labels missing/not dict")
        labels = {}

    for idx, shot in enumerate(manifest_shots):
        if not isinstance(shot, dict):
            err(f"shot #{idx} is not an object")
            continue
        tag = shot.get("tag", f"shot_{idx}")
        raw_name = shot.get("raw_name")
        shot_tags.append(tag)
        entry: dict = {
            "tag": tag, "state": shot.get("state"), "note": shot.get("note"),
            "trace_seq": shot.get("trace_seq"), "raw_name": raw_name,
        }
        if not isinstance(tag, str) or not tag:
            err(f"shot #{idx} has invalid tag")
        if labels.get(tag) != shot.get("state"):
            err(f"{tag}: manifest labels map != shot.state")
        rel_b64 = shot.get("b64_file")
        rel_side = shot.get("sha256_file")
        if not isinstance(rel_b64, str) or not isinstance(rel_side, str):
            err(f"{tag}: b64_file/sha256_file missing")
            reports_shots.append(entry)
            continue
        b64_path = bundle / rel_b64
        side_path = bundle / rel_side
        if not b64_path.is_file():
            err(f"{tag}: missing {rel_b64}")
            reports_shots.append(entry)
            continue
        if not side_path.is_file():
            err(f"{tag}: missing {rel_side}")
        try:
            b64_bytes = b64_path.read_bytes()
            if len(b64_bytes) != shot.get("b64_bytes"):
                err(f"{tag}: b64_bytes mismatch")
            if sha256_hex(b64_bytes) != shot.get("b64_sha256"):
                err(f"{tag}: b64_sha256 mismatch")
            b64_text = b64_bytes.decode("ascii").strip()
            png = base64.b64decode(b64_text, validate=True)
        except (UnicodeDecodeError, binascii.Error, ValueError) as exc:
            err(f"{tag}: base64 decode failed: {exc}")
            reports_shots.append(entry)
            continue
        if len(png) != shot.get("png_bytes"):
            err(f"{tag}: png_bytes mismatch")
        if sha256_hex(png) != shot.get("png_sha256"):
            err(f"{tag}: png_sha256 mismatch")
        if len(png) > MAX_PNG_BYTES:
            err(f"{tag}: PNG {len(png)} B exceeds 1 MiB")
        if side_path.is_file():
            parts = side_path.read_text(encoding="ascii").strip().split()
            if not parts or parts[0] != shot.get("png_sha256"):
                err(f"{tag}: .sha256 sidecar mismatch")
        try:
            decoded = decode_png(png)
        except Exception as exc:
            err(f"{tag}: PNG decode failed: {exc}")
            reports_shots.append(entry)
            continue
        w, h = decoded["width"], decoded["height"]
        if (w, h) != (shot.get("width"), shot.get("height")):
            err(f"{tag}: decoded dims {w}x{h} != manifest {shot.get('width')}x{shot.get('height')}")
        if (w, h) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
            warn(f"{tag}: non-reference resolution {w}x{h}")
        pixel_sha = sha256_hex(decoded["rgb"])
        if pixel_sha != shot.get("pixel_sha256"):
            err(f"{tag}: pixel_sha256 mismatch")
        # The driver records frame_sha256 over the raw 32-bit BGRA client
        # capture.  For 8-bit RGB PNGs the alpha channel is opaque, so the
        # original BGRA buffer can be reconstructed exactly and hashed here;
        # this is a stronger check than the owner verifiers' format-only test.
        if decoded["ctype"] != 2:
            warn(f"{tag}: RGBA PNG; raw BGRA frame_sha256 not recomputed")
        else:
            bgra = bytearray(w * h * 4)
            bgra[0::4] = decoded["rgb"][2::3]
            bgra[1::4] = decoded["rgb"][1::3]
            bgra[2::4] = decoded["rgb"][0::3]
            bgra[3::4] = b"\xff" * (w * h)
            frame_sha = sha256_hex(bytes(bgra))
            if not is_hex64(shot.get("frame_sha256")) or frame_sha != shot.get("frame_sha256"):
                err(f"{tag}: frame_sha256 does not match reconstructed BGRA capture")
            entry["frame_sha256_recomputed"] = frame_sha
        stats, raw_sig = luma_stats_sig(decoded["rgb"], w, h)
        sig_round = [round(v, 2) for v in raw_sig]
        mstats = shot.get("stats", {})
        for key in ("mean_luma", "std_luma", "lit_ratio"):
            if key not in mstats or not isinstance(mstats[key], (int, float)) or abs(float(mstats[key]) - float(stats[key])) > 0.0011:
                err(f"{tag}: stats.{key} mismatch (manifest {mstats.get(key)} vs {stats[key]})")
        if mstats.get("sample_step") != 2:
            err(f"{tag}: stats.sample_step != 2")
        msig = shot.get("sig")
        if not isinstance(msig, list) or len(msig) != SIG_LEN:
            err(f"{tag}: manifest sig length != {SIG_LEN}")
        elif any(abs(float(a) - float(b)) > 0.001 for a, b in zip(msig, sig_round)):
            err(f"{tag}: manifest sig mismatch")
        # Cross-check against the matching raw trace screenshot record.
        tmatches = trace_by_tag.get(tag, [])
        if len(tmatches) != 1:
            err(f"{tag}: expected 1 trace screenshot record, found {len(tmatches)}")
        else:
            tr = tmatches[0]
            if shot.get("trace_seq") != tr.get("seq"):
                err(f"{tag}: trace_seq mismatch")
            if tr.get("file") != f"shots/{raw_name}":
                err(f"{tag}: trace file {tr.get('file')!r} != shots/{raw_name}")
            if tr.get("png_sha256") != shot.get("png_sha256") or tr.get("png_bytes") != shot.get("png_bytes"):
                err(f"{tag}: trace PNG hash/bytes mismatch")
            if tr.get("frame_sha256") != shot.get("frame_sha256"):
                err(f"{tag}: trace frame_sha256 mismatch")
            if tr.get("width") != w or tr.get("height") != h:
                err(f"{tag}: trace dims mismatch")
            tstats = tr.get("stats")
            if isinstance(tstats, dict):
                for key in ("mean_luma", "std_luma", "lit_ratio"):
                    if abs(float(tstats.get(key, -1)) - float(stats[key])) > 0.0011:
                        err(f"{tag}: trace stats.{key} mismatch")
            tsig = tr.get("sig")
            if isinstance(tsig, list) and len(tsig) == SIG_LEN:
                if any(abs(float(a) - float(b)) > 0.001 for a, b in zip(tsig, sig_round)):
                    err(f"{tag}: trace sig mismatch")
        distinct_pixels.add(pixel_sha)
        total_png_bytes += len(png)
        max_png_bytes = max(max_png_bytes, len(png))
        sigs_by_tag[tag] = sig_round
        entry.update({
            "png_bytes": len(png), "width": w, "height": h,
            "png_sha256": shot.get("png_sha256"), "frame_sha256": shot.get("frame_sha256"),
            "pixel_sha256": pixel_sha,
            "stats": stats, "sig_sha256": sha256_hex(json.dumps(sig_round).encode()),
        })
        reports_shots.append(entry)

    if len(set(shot_tags)) != len(shot_tags):
        err("duplicate shot tags in manifest")
    order_seqs = [s.get("trace_seq") for s in manifest_shots if isinstance(s, dict)]
    if order_seqs != sorted(x for x in order_seqs if isinstance(x, int)):
        err("manifest shots are not ordered by trace_seq")
    checks["distinct_pixel_frames"] = len(distinct_pixels)
    if manifest.get("total_png_bytes") != total_png_bytes:
        err(f"total_png_bytes mismatch ({manifest.get('total_png_bytes')} != {total_png_bytes})")
    if manifest.get("max_png_bytes") != max_png_bytes:
        err(f"max_png_bytes mismatch ({manifest.get('max_png_bytes')} != {max_png_bytes})")
    if max_png_bytes > MAX_PNG_BYTES:
        err("max PNG exceeds 1 MiB")

    # Visual review ledger: every published tag must have been inspected, and
    # known label mistakes are applied explicitly (never silently trusted).
    if ledger:
        reviewed = ledger.get("reviewed", {})
        bname = manifest.get("name", "")
        # Ledger uses short bundle keys boot_title / late_flow derived from path.
        key = bundle.name
        if key not in reviewed:
            err(f"visual ledger has no reviewed tag list for bundle {key!r}")
        else:
            rev = set(reviewed[key])
            tags = set(shot_tags)
            missing = sorted(tags - rev)
            extra = sorted(rev - tags)
            if missing:
                err(f"visual ledger unreviewed shots: {missing}")
            if extra:
                err(f"visual ledger lists tags not in bundle: {extra}")
        corr_by_tag = {}
        for c in ledger.get("corrections", []):
            if c.get("bundle") == key:
                corr_by_tag.setdefault(c.get("tag"), []).append(c)
        for tag, cs in corr_by_tag.items():
            if tag not in shot_tags:
                err(f"visual ledger correction for unknown tag {tag!r}")
        corrected_states: dict[str, str] = {}
        corrected_notes: dict[str, str] = {}
        manifest_by_tag = {s.get("tag"): s for s in manifest_shots if isinstance(s, dict)}
        for tag, cs in corr_by_tag.items():
            shot = manifest_by_tag.get(tag)
            if shot is None:
                continue
            for c in cs:
                for field in ("state", "note"):
                    fix = c.get("fields", {}).get(field)
                    if not fix:
                        continue
                    claimed = fix.get("claimed")
                    corrected = fix.get("corrected")
                    if shot.get(field) != claimed:
                        err(f"{tag}: visual ledger {field} claimed value does not match manifest")
                    if field == "state":
                        corrected_states[tag] = corrected
                    else:
                        corrected_notes[tag] = corrected
                    ledger_corrections.append({
                        "bundle": key, "tag": tag, "field": field,
                        "manifest_value": claimed, "corrected_value": corrected,
                        "observed": c.get("observed"),
                    })
        for shot in reports_shots:
            tag = shot["tag"]
            st = corrected_states.get(tag, shot.get("state"))
            effective_labels[tag] = st
            if tag in corrected_states:
                shot["corrected_state"] = corrected_states[tag]
            if tag in corrected_notes:
                shot["corrected_note"] = corrected_notes[tag]
            if tag in corrected_states or tag in corrected_notes:
                shot["visually_corrected"] = True
        review_info = {
            "reviewed_tags": len(reviewed.get(key, [])),
            "corrections_applied": len(ledger_corrections),
            "ledger_sha256": None,  # filled by caller if needed
        }
    report.update({
        "shots": reports_shots,
        "shot_count": len(manifest_shots),
        "distinct_pixel_frames": len(distinct_pixels),
        "total_png_bytes": total_png_bytes,
        "max_png_bytes": max_png_bytes,
        "trace": {
            "bytes": len(trace_bytes), "records": len(records),
            "sha256": sha256_hex(trace_bytes) if trace_bytes else None,
            "types": dict(sorted(types.items())),
            "screenshots_in_trace": len(trace_shots),
            "sessions": len(sessions), "launches": len(launches),
            "inputs": len(inputs), "input_modes": modes,
            "seq_contiguous": seq_ok, "timestamps_monotonic": ts_mono,
        },
        "inputs": {
            "count": len(inputs), "modes": modes,
            "actions": dict(sorted(Counter(r.get("action") for r in inputs).items())),
        },
        "run_result": rr,
        "visual_review": review_info,
        "corrections": ledger_corrections,
        "effective_labels": effective_labels,
    })
    checks["visual_ledger_reviewed"] = bool(ledger) and review_info.get("reviewed_tags") == len(manifest_shots)
    report["ok"] = not errors
    if collect_sigs:
        report["_sigs"] = sigs_by_tag
    return report


def load_plan(path: Path) -> list[dict]:
    plan = json.loads(path.read_text(encoding="utf-8"))
    if plan.get("schema") != SCHEMA_PLAN:
        raise ValueError("bad sig plan schema")
    entries = plan.get("entries", [])
    if not isinstance(entries, list) or not entries:
        raise ValueError("sig plan entries missing")
    names = set()
    sources = set()
    for e in entries:
        if not isinstance(e, dict) or not e.get("name") or e.get("bundle") not in ("boot_title", "late_flow") or not e.get("tag"):
            raise ValueError(f"bad sig plan entry: {e!r}")
        if e["name"] in names or (e["bundle"], e["tag"]) in sources:
            raise ValueError(f"duplicate sig plan name/source: {e!r}")
        names.add(e["name"])
        sources.add((e["bundle"], e["tag"]))
    return entries


def build_pack(boot_bundle: Path, late_bundle: Path, ledger_path: Path, plan_path: Path,
               p02_refs_path: Path | None, source_ref: str) -> dict:
    ledger = load_ledger(ledger_path)
    plan = load_plan(plan_path)
    bundles = {"boot_title": Path(boot_bundle), "late_flow": Path(late_bundle)}
    audits: dict[str, dict] = {}
    all_sigs: dict[str, dict[str, list[float]]] = {}
    for name, path in bundles.items():
        rep = audit_bundle(path, ledger=ledger, collect_sigs=True)
        audits[name] = rep
        all_sigs[name] = rep.pop("_sigs", {})
        if not rep["ok"]:
            raise SystemExit(f"bundle {name} failed audit: {rep['errors']}")
    p02 = {}
    if p02_refs_path and p02_refs_path.is_file():
        refs = json.loads(p02_refs_path.read_text(encoding="utf-8"))
        for k, v in refs.get("shots", {}).items():
            if isinstance(v, dict) and isinstance(v.get("sig"), list):
                p02[k] = [float(x) for x in v["sig"]]

    sigs: dict[str, list[float]] = {}
    provenance: dict[str, dict] = {}
    for e in plan:
        bname, tag = e["bundle"], e["tag"]
        if tag not in all_sigs[bname]:
            raise SystemExit(f"plan references missing tag {bname}:{tag}")
        shot = next((s for s in audits[bname]["shots"] if s["tag"] == tag), None)
        if shot is None:
            raise SystemExit(f"plan references unparsed tag {bname}:{tag}")
        sig = all_sigs[bname][tag]
        sigs[e["name"]] = sig
        provenance[e["name"]] = {
            "bundle": bname,
            "bundle_name": audits[bname].get("name"),
            "tag": tag,
            "manifest_state": shot.get("state"),
            "effective_state": audits[bname]["effective_labels"].get(tag, shot.get("state")),
            "expected_effective_state": e.get("expected_effective_state"),
            "shot_corrected": bool(shot.get("visually_corrected")),
            "raw_name": shot.get("raw_name"),
            "trace_seq": shot.get("trace_seq"),
            "png_sha256": shot.get("png_sha256"),
            "pixel_sha256": shot.get("pixel_sha256"),
            "frame_sha256": shot.get("frame_sha256"),
            "width": shot.get("width"), "height": shot.get("height"),
        }
        if e.get("expected_effective_state") and provenance[e["name"]]["effective_state"] != e["expected_effective_state"]:
            raise SystemExit(f"plan expected state mismatch for {e['name']}: {provenance[e['name']]['effective_state']}")

    # Separability: nearest neighbour inside the new pack and against p02 refs.
    names = sorted(sigs)
    pairs = []
    nearest_pack: dict[str, tuple[str, float]] = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            mad = sig_mad(sigs[a], sigs[b])
            pairs.append((mad, a, b))
            for x, y in ((a, b), (b, a)):
                if x not in nearest_pack or mad < nearest_pack[x][1]:
                    nearest_pack[x] = (y, mad)
    nearest_p02: dict[str, tuple[str, float]] = {}
    if p02:
        for a in names:
            best = min(((k, sig_mad(sigs[a], v)) for k, v in p02.items()), key=lambda kv: kv[1])
            nearest_p02[a] = best
    pairs.sort()
    per_sig = {}
    for a in names:
        np = nearest_pack.get(a, ("", 255.0))
        item = {"nearest_pack": np[0], "nearest_pack_mad": round(np[1], 3)}
        if a in nearest_p02:
            item["nearest_p02"] = nearest_p02[a][0]
            item["nearest_p02_mad"] = round(nearest_p02[a][1], 3)
        per_sig[a] = item
    return {
        "schema": SCHEMA_PACK,
        "description": "Independent 16x9 block-mean luma signatures recomputed by agent-27 from decoded, audited 960x540 frames in the owner p49 bundles. Corrected labels applied from the visual ledger.",
        "source_ref": source_ref,
        "ledger_file": Path(ledger_path).name,
        "ledger_sha256": sha256_hex(Path(ledger_path).read_bytes()),
        "plan_file": Path(plan_path).name,
        "plan_sha256": sha256_hex(Path(plan_path).read_bytes()),
        "p02_refs": {
            "file": Path(p02_refs_path).name if p02_refs_path else None,
            "sha256": sha256_hex(Path(p02_refs_path).read_bytes()) if p02_refs_path and Path(p02_refs_path).is_file() else None,
            "signatures": len(p02),
        },
        "resolution": [EXPECTED_WIDTH, EXPECTED_HEIGHT],
        "grid": list(SIG_GRID),
        "metric": "16x9 block mean luma, sampled every max(1, block_span//24) px, RGB luma (77R+150G+29B)>>8, rounded 2 decimals (same metric as p49 owner/p02 harness)",
        "sigs": sigs,
        "provenance": provenance,
        "separability": {
            "pack_size": len(names),
            "pair_count": len(pairs),
            "thresholds": [4.0, 6.0, 8.0, 12.0],
            "pairs_below": {
                str(t): [{"a": a, "b": b, "mad": round(m, 3)} for m, a, b in pairs if m < t]
                for t in (4.0, 6.0, 8.0, 12.0)
            },
            "closest_pairs": [{"a": a, "b": b, "mad": round(m, 3)} for m, a, b in pairs[:20]],
            "per_sig": per_sig,
        },
        "audit_summary": {
            "boot_title": {"ok": True, "shots": audits["boot_title"]["shot_count"], "distinct_pixel_frames": audits["boot_title"]["distinct_pixel_frames"], "corrections": len(audits["boot_title"]["corrections"])},
            "late_flow": {"ok": True, "shots": audits["late_flow"]["shot_count"], "distinct_pixel_frames": audits["late_flow"]["distinct_pixel_frames"], "corrections": len(audits["late_flow"]["corrections"])},
        },
    }


def parse_bundle_specs(specs: list[str]) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for spec in specs:
        if "=" not in spec:
            raise SystemExit(f"--bundle must be LABEL=PATH: {spec!r}")
        label, path = spec.split("=", 1)
        if not label or label in out:
            raise SystemExit(f"invalid/duplicate bundle label: {label!r}")
        out[label] = Path(path)
    return out


def load_flat_sigs(path: Path) -> dict[str, list[float]]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(obj, dict) and isinstance(obj.get("sigs"), dict):
        obj = obj["sigs"]
    if isinstance(obj, dict) and isinstance(obj.get("shots"), dict):
        obj = {k: v["sig"] for k, v in obj["shots"].items() if isinstance(v, dict) and isinstance(v.get("sig"), list)}
    out: dict[str, list[float]] = {}
    for k, v in obj.items():
        if str(k).startswith("_"):
            continue
        if isinstance(v, list) and len(v) == SIG_LEN:
            out[str(k)] = [float(x) for x in v]
    return out


def audit_refs(sigs_path: Path, bundle_specs: dict[str, Path], p02_refs_path: Path | None,
               near_threshold: float, cutoff: float) -> dict:
    refs = load_flat_sigs(sigs_path)
    try:
        raw_sig_obj = json.loads(sigs_path.read_text(encoding="utf-8"))
    except Exception:
        raw_sig_obj = {}
    provenance = raw_sig_obj.get("provenance") if isinstance(raw_sig_obj, dict) else None
    if not isinstance(provenance, dict):
        provenance = {}
    if not refs:
        raise SystemExit(f"no {SIG_LEN}-valued signatures in {sigs_path}")
    frames: list[tuple[str, str, list[float]]] = []
    bundle_meta: dict[str, dict] = {}
    for label, path in bundle_specs.items():
        rep = audit_bundle(path, ledger=None, collect_sigs=True)
        sigs = rep.pop("_sigs", {})
        bundle_meta[label] = {
            "dir": path.name, "name": rep.get("name"), "ok": rep["ok"],
            "errors": rep["errors"], "shots": rep.get("shot_count"),
        }
        for tag, sig in sigs.items():
            frames.append((label, tag, sig))
    if not frames:
        raise SystemExit("no frames available to match reference signatures")
    p02 = load_flat_sigs(p02_refs_path) if p02_refs_path and p02_refs_path.is_file() else {}

    ref_rows = {}
    prov_mismatches = []
    prov_checked = 0
    for name, sig in sorted(refs.items()):
        best = min(((sig_mad(sig, fsig), label, tag) for label, tag, fsig in frames), key=lambda t: t[0])
        row = {
            "mean_luma": round(sum(sig) / len(sig), 3),
            "nearest_frame": {"bundle": best[1], "tag": best[2], "mad": round(best[0], 3)},
            "matches_frame_below_cutoff": best[0] <= cutoff,
        }
        if p02:
            bp = min(((sig_mad(sig, psig), k) for k, psig in p02.items()), key=lambda t: t[0])
            row["nearest_p02"] = {"name": bp[1], "mad": round(bp[0], 3)}
        prov = provenance.get(name)
        if isinstance(prov, dict):
            prov_checked += 1
            expected = (prov.get("bundle"), prov.get("tag"))
            exact = best[1] == expected[0] and best[2] == expected[1] and best[0] <= 0.001
            row["provenance_source"] = {"bundle": expected[0], "tag": expected[1]}
            row["matches_provenance"] = exact
            if not exact:
                prov_mismatches.append({"name": name, "expected": list(expected),
                                        "nearest": row["nearest_frame"]})
        ref_rows[name] = row

    names = sorted(refs)
    pairs = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            pairs.append({"a": a, "b": b, "mad": round(sig_mad(refs[a], refs[b]), 3)})
    pairs.sort(key=lambda p: (p["mad"], p["a"], p["b"]))
    near = [p for p in pairs if p["mad"] < near_threshold]
    unmatched = [
        {"name": n, **row["nearest_frame"]}
        for n, row in ref_rows.items() if not row["matches_frame_below_cutoff"]
    ]
    return {
        "schema": "dgps4.p49_agent27_ref_audit/1",
        "sigs_file": sigs_path.name,
        "sigs_sha256": sha256_hex(sigs_path.read_bytes()),
        "ref_count": len(refs),
        "frame_count": len(frames),
        "grid": list(SIG_GRID),
        "cutoff_mad": cutoff,
        "near_duplicate_threshold": near_threshold,
        "bundles": bundle_meta,
        "provenance_checked": prov_checked,
        "provenance_mismatches": prov_mismatches,
        "refs": ref_rows,
        "unmatched_refs": unmatched,
        "near_duplicate_pairs": near,
        "closest_pairs": pairs[:20],
    }


def cmd_refs(a) -> int:
    specs = parse_bundle_specs(a.bundle)
    out = audit_refs(Path(a.sigs), specs, Path(a.p02_refs) if a.p02_refs else None,
                     a.near_threshold, a.cutoff)
    text = json.dumps(out, indent=2) + "\n"
    p = Path(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({
        "out": str(p), "bytes": len(text.encode()), "sha256": sha256_hex(text.encode()),
        "refs": out["ref_count"], "frames": out["frame_count"],
        "unmatched": out["unmatched_refs"],
        "provenance_checked": out["provenance_checked"],
        "provenance_mismatches": out["provenance_mismatches"],
        "near_duplicate_count": len(out["near_duplicate_pairs"]),
        "near_duplicate_pairs": out["near_duplicate_pairs"],
    }, indent=2))
    return 0


def cmd_audit(a) -> int:
    ledger = load_ledger(Path(a.ledger)) if a.ledger else None
    reports = [audit_bundle(Path(b), ledger=ledger) for b in a.bundle]
    out = {
        "schema": "dgps4.p49_agent27_audit/1",
        "reviewer": "agent-27",
        "tool": "tools/rev/capture/p49_agent27_audit.py",
        "ledger_file": a.ledger,
        "all_ok": all(r["ok"] for r in reports),
        "bundles": reports,
    }
    if a.ledger:
        lp = Path(a.ledger)
        if lp.is_file():
            out["ledger_sha256"] = sha256_hex(lp.read_bytes())
            for r in reports:
                r["visual_review"]["ledger_sha256"] = out["ledger_sha256"]
    text = json.dumps(out, indent=2, sort_keys=False) + "\n"
    if a.json_out:
        p = Path(a.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({
        "all_ok": out["all_ok"],
        "bundles": [
            {"bundle": r["bundle"], "ok": r["ok"], "errors": len(r["errors"]), "shots": r.get("shot_count"),
             "distinct": r.get("distinct_pixel_frames"), "max_png_bytes": r.get("max_png_bytes"),
             "inputs": r.get("inputs", {}).get("count"), "corrections": len(r.get("corrections", []))}
            for r in reports
        ],
    }, indent=2))
    for r in reports:
        for e in r["errors"]:
            print(f"ERROR {r.get('name')}: {e}", file=sys.stderr)
    return 0 if out["all_ok"] else 1


def cmd_pack(a) -> int:
    pack = build_pack(Path(a.boot_bundle), Path(a.late_bundle), Path(a.ledger), Path(a.plan),
                      Path(a.p02_refs) if a.p02_refs else None, a.source_ref)
    text = json.dumps(pack, indent=2) + "\n"
    p = Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")
    sep = pack["separability"]
    print(json.dumps({
        "out": str(p), "sigs": len(pack["sigs"]), "bytes": len(text.encode()),
        "sha256": sha256_hex(text.encode()),
        "pairs_below": {k: len(v) for k, v in sep["pairs_below"].items()},
        "closest_pairs": sep["pairs_below"].get("8.0", [])[:10],
    }, indent=2))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pa = sub.add_parser("audit", help="independently audit one or more compact p49 bundles")
    pa.add_argument("--bundle", action="append", required=True)
    pa.add_argument("--ledger")
    pa.add_argument("--json-out")
    pa.set_defaults(func=cmd_audit)
    pp = sub.add_parser("pack", help="export an independent 16x9 signature pack")
    pp.add_argument("--boot-bundle", required=True)
    pp.add_argument("--late-bundle", required=True)
    pp.add_argument("--ledger", required=True)
    pp.add_argument("--plan", required=True)
    pp.add_argument("--p02-refs")
    pp.add_argument("--source-ref", default="origin/agent-37/p49@16c1379")
    pp.add_argument("--out", required=True)
    pp.set_defaults(func=cmd_pack)
    pr = sub.add_parser("refs", help="compare a reference signature file with audited bundle frames")
    pr.add_argument("--sigs", required=True)
    pr.add_argument("--bundle", action="append", required=True, help="LABEL=PATH (repeatable)")
    pr.add_argument("--p02-refs")
    pr.add_argument("--near-threshold", type=float, default=2.0)
    pr.add_argument("--cutoff", type=float, default=4.5)
    pr.add_argument("--json-out", required=True)
    pr.set_defaults(func=cmd_refs)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
