#!/usr/bin/env python3
"""Independent verifier and cross-run comparator for p49 capture evidence.

Task p49 publishes real original-runtime captures as compact ASCII text bundles
(``<shot>.png.b64`` + ``<shot>.png.sha256`` + ``trace.jsonl`` + ``manifest.json``
+ ``result.json`` + ``pre_run.json`` + ``scenario.dsl``).  ``ps4-git.py`` refuses
raw ``.png`` files, so the published evidence is text-only and must be
independently checkable from the committed bytes alone.

This module is a deliberately **independent** implementation (Python stdlib
only; it does not import the capture pipeline's ``pngpack``/``make_sig``/
``decode_evidence``/``validate_evidence`` helpers).  It re-implements the PNG
container parser (including chunk CRC-32 validation), zlib inflate + scanline
unfiltering, pixel/luma statistics and the trace checks, so that agreement with
the publisher's validator is a real cross-check rather than the same code run
twice.

Checks performed by ``verify`` (exit 0 only when ``errors`` is empty):

* manifest schema ``dg.original.capture.manifest.v2`` and required fields;
* SHA-256 of ``trace.jsonl`` / ``scenario.dsl`` / ``pre_run.json`` against
  ``manifest.*_sha256``; ``manifest.scenario`` text equals ``scenario.dsl``;
* ``result.json`` equals ``manifest.result``, ``status == "ok"``,
  ``failures == 0`` and ``attach`` is false;
* ``trace.jsonl``: one JSON object per LF line, schema
  ``dg.original.capture.v1``, contiguous ``seq`` starting at 1, monotonic
  ``t_ms``, first event ``env``, exactly one ``launch`` (never ``attach``),
  ``window_found`` present, final event ``run_end`` with ``status == "ok"``;
* every stored PNG: strict base64, ``bytes == len(data) <= 1 MiB``, SHA-256
  equals ``.sha256`` sidecar and manifest, PNG signature/chunk lengths/CRCs/
  IHDR/IEND/IDAT integrity, 8-bit RGB or RGBA non-interlaced, dimensions match,
  recomputed RGB ``pixel_sha256`` matches manifest and is unique across shots;
* the decoded pixels' own statistics (mean luma, non-black %, 4-bit colour
  classes, sampled every 4th pixel like the capture worker) match the
  screenshot event recorded in ``trace.jsonl`` -- this links the stored pixels
  to the capture trace even for losslessly repacked shots whose raw PNG bytes
  are not committed;
* trace screenshot ledger: every trace screenshot is either in
  ``manifest.screens`` (raw sha256/bytes/dimensions equal) or, for partial
  publishes, in ``manifest.omitted_screens``; ``run_screens_total`` agrees;
* acceptance bar: ``>= --min-screens`` distinct screens (default 6), real
  input events and wait/sync events recorded, required names/labels present,
  original exe SHA-256 equals the shipping build, launch args contain
  ``-d3d11`` and ``-AllowSoftwareRendering``.

``compare`` decodes two evidence sources (published bundle directory or raw run
directory with ``screens/*.png``) and reports per-screen cross-run metrics:
pixel equality, identical-pixel ratio, mean/max channel difference and 16x9
luma-grid MAD (the same metric the capture worker's ``wait-screen`` uses).

Usage:
  python tools/rev/capture/verify_p49_evidence.py verify <bundle> \
      [--min-screens 6] [--require 03_title,36_level_result] \
      [--expect-exe-sha256 9c65...a082] [--json-out report.json]
  python tools/rev/capture/verify_p49_evidence.py compare <bundle_a> <bundle_b> \
      [--json-out compare.json]
  python tools/rev/capture/verify_p49_evidence.py sig-check <bundle_or_rawrun> \
      --sigs <dir_with_sig_files> [--expect-json map.json] [--max-mad 8]
      [--json-out audit.json]
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

SCHEMA = "dg.p49.independent_verify.v1"
COMPARE_SCHEMA = "dg.p49.cross_run_compare.v1"
MANIFEST_SCHEMA = "dg.original.capture.manifest.v2"
TRACE_SCHEMA = "dg.original.capture.v1"
RESULT_SCHEMA = "dg.original.capture.result.v1"
DEFAULT_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
MAX_PNG_BYTES = 1024 * 1024
PNG_SIG = b"\x89PNG\r\n\x1a\n"

INPUT_EVENTS = frozenset({"click", "key", "hover", "move", "hold"})
SYNC_SUCCESS_EVENTS = frozenset({
    "wait_screen", "wait_not_screen", "wait_screen_any", "wait_color",
    "wait_nonblack", "wait_stable",
})
SYNC_RETRY_EVENTS = frozenset({"advance_screen", "click_screen", "click_not_screen"})
KNOWN_EVENTS = frozenset({
    "env", "set", "coords", "launch", "attach", "window_found", "focus",
    "sleep", "marker", "kill", "run_end", "screenshot", "windows",
    "step_error", "game_kill", "wait_stable_progress",
}) | INPUT_EVENTS | SYNC_SUCCESS_EVENTS | SYNC_RETRY_EVENTS

SIG_COLS, SIG_ROWS = 16, 9


class PngError(ValueError):
    """Raised when a PNG byte stream violates the container spec."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------
# Independent PNG decoder (8-bit RGB / RGBA, non-interlaced)
# --------------------------------------------------------------------------
def decode_png(data: bytes) -> dict:
    """Decode and structurally validate a PNG byte stream.

    Returns {width, height, bpp, pixels, chunks, filtered_rows} where
    ``pixels`` is tightly packed RGB (bpp=3) or RGBA (bpp=4) rows.
    """
    if len(data) < 8 or data[:8] != PNG_SIG:
        raise PngError("bad PNG signature")
    pos = 8
    chunks: list[str] = []
    ihdr = None
    idat = bytearray()
    seen_idat = False
    idat_closed = False
    seen_iend = False
    seen_plte = False
    while pos < len(data):
        if pos + 12 > len(data):
            raise PngError(f"truncated chunk header at offset {pos}")
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        if length > 0x7FFFFFFF:
            raise PngError(f"chunk length {length} exceeds PNG limit")
        body_start = pos + 8
        body_end = body_start + length
        if body_end + 4 > len(data):
            raise PngError(f"chunk {ctype!r} truncated at offset {pos}")
        body = data[body_start:body_end]
        (stored_crc,) = struct.unpack(">I", data[body_end:body_end + 4])
        actual_crc = zlib.crc32(body, zlib.crc32(ctype)) & 0xFFFFFFFF
        if stored_crc != actual_crc:
            raise PngError(f"chunk {ctype!r} CRC mismatch at offset {pos}")
        if any(not (65 <= b <= 90 or 97 <= b <= 122) for b in ctype):
            raise PngError(f"invalid chunk type {ctype!r}")
        try:
            name = ctype.decode("ascii")
        except UnicodeDecodeError as exc:  # pragma: no cover - guarded above
            raise PngError(f"invalid chunk type {ctype!r}") from exc
        chunks.append(name)
        if not chunks[:-1] and name != "IHDR":
            raise PngError("first chunk must be IHDR")
        if name == "IHDR":
            if ihdr is not None:
                raise PngError("duplicate IHDR")
            if length != 13:
                raise PngError(f"IHDR length {length} != 13")
            ihdr = struct.unpack(">IIBBBBB", body)
            w, h, depth, color, comp, filt, interlace = ihdr
            if w == 0 or h == 0 or w > 65535 or h > 65535:
                raise PngError(f"invalid dimensions {w}x{h}")
            if depth != 8:
                raise PngError(f"unsupported bit depth {depth}")
            if color not in (2, 6):
                raise PngError(f"unsupported colour type {color}")
            if comp != 0 or filt != 0 or interlace != 0:
                raise PngError("unsupported compression/filter/interlace method")
        elif name == "IDAT":
            if seen_idat and idat_closed:
                raise PngError("non-contiguous IDAT chunks")
            seen_idat = True
            idat.extend(body)
        elif name == "IEND":
            if length != 0:
                raise PngError("IEND must be empty")
            seen_iend = True
            pos = body_end + 4
            break
        elif name == "PLTE":
            if seen_idat:
                raise PngError("PLTE after IDAT")
            if length % 3 != 0 or length == 0 or length > 768:
                raise PngError("invalid PLTE length")
            seen_plte = True
        else:
            if seen_idat:
                idat_closed = True
            # Critical chunks (uppercase first letter) that we do not know must
            # not be silently skipped.
            if ctype[0] & 0x20 == 0:
                raise PngError(f"unknown critical chunk {name}")
        pos = body_end + 4
    if ihdr is None:
        raise PngError("missing IHDR")
    if not seen_idat:
        raise PngError("missing IDAT")
    if not seen_iend:
        raise PngError("missing IEND")
    if pos != len(data):
        raise PngError(f"{len(data) - pos} trailing bytes after IEND")
    w, h, _, color, _, _, _ = ihdr
    bpp = 3 if color == 2 else 4
    del seen_plte  # accepted (suggested palette) but unused for RGB/RGBA
    try:
        inflater = zlib.decompressobj()
        raw = inflater.decompress(bytes(idat))
        raw += inflater.flush()
    except zlib.error as exc:
        raise PngError(f"zlib inflate failed: {exc}") from exc
    if not inflater.eof:
        raise PngError("truncated zlib stream in IDAT")
    if inflater.unused_data:
        raise PngError(f"{len(inflater.unused_data)} unused bytes after zlib stream")
    stride = w * bpp
    expected = (stride + 1) * h
    if len(raw) != expected:
        raise PngError(f"inflated size {len(raw)} != expected {expected}")
    out = bytearray(stride * h)
    prev = bytearray(stride)
    p = 0
    filter_counts = [0, 0, 0, 0, 0]
    for y in range(h):
        ft = raw[p]
        p += 1
        if ft > 4:
            raise PngError(f"invalid filter type {ft} on row {y}")
        filter_counts[ft] += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 0:
            pass
        elif ft == 1:  # Sub
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ft == 2:  # Up
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ft == 3:  # Average
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        else:  # Paeth
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                if pa <= pb and pa <= pc:
                    pr = a
                elif pb <= pc:
                    pr = b
                else:
                    pr = c
                line[i] = (line[i] + pr) & 0xFF
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return {
        "width": w,
        "height": h,
        "bpp": bpp,
        "pixels": bytes(out),
        "chunks": chunks,
        "filter_counts": filter_counts,
    }


def rgb_pixels(decoded: dict) -> bytes:
    """Return packed RGB24 bytes (alpha dropped, like the publisher)."""
    px = decoded["pixels"]
    if decoded["bpp"] == 3:
        return px
    rgb = bytearray(decoded["width"] * decoded["height"] * 3)
    rgb[0::3] = px[0::4]
    rgb[1::3] = px[1::4]
    rgb[2::3] = px[2::4]
    return bytes(rgb)


def pixel_sha256(width: int, height: int, rgb: bytes) -> str:
    """Canonical RGB pixel digest used by p49 evidence manifests."""
    h = hashlib.sha256()
    h.update(f"{width}x{height}:rgb8\n".encode("ascii"))
    h.update(rgb)
    return h.hexdigest()


def frame_stats(width: int, height: int, rgb: bytes) -> dict:
    """Recompute the capture worker's frame statistics from RGB pixels.

    The worker samples every 4th pixel in x and y, uses Rec.601 luma (floating
    point) and counts non-black as luma > 12.0; colour classes quantise each
    channel to its top 4 bits.
    """
    step = 4
    total = 0.0
    n = 0
    nonblack = 0
    colors = set()
    for y in range(0, height, step):
        row = y * width * 3
        for x in range(0, width, step):
            i = row + x * 3
            r = rgb[i]
            g = rgb[i + 1]
            b = rgb[i + 2]
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            total += luma
            n += 1
            if luma > 12.0:
                nonblack += 1
            colors.add(((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4))
    return {
        "mean_luma": total / n if n else 0.0,
        "nonblack_pct": (100.0 * nonblack / n) if n else 0.0,
        "color_classes": len(colors),
    }


def luma_grid(width: int, height: int, rgb: bytes, cols: int = SIG_COLS, rows: int = SIG_ROWS) -> list[int]:
    """16x9 mean-luma grid, same formula as the capture signatures."""
    grid = [0] * (cols * rows)
    for r in range(rows):
        y0 = r * height // rows
        y1 = (r + 1) * height // rows
        for c in range(cols):
            x0 = c * width // cols
            x1 = (c + 1) * width // cols
            s = 0.0
            n = 0
            for y in range(y0, y1):
                base = y * width * 3
                for x in range(x0, x1):
                    i = base + x * 3
                    s += 0.299 * rgb[i] + 0.587 * rgb[i + 1] + 0.114 * rgb[i + 2]
                    n += 1
            grid[r * cols + c] = int(round(s / n)) if n else 0
    return grid


def grid_mad(a: list[int], b: list[int]) -> float:
    if len(a) != len(b) or not a:
        raise ValueError("grid size mismatch")
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


# --------------------------------------------------------------------------
# Independent bundle verification
# --------------------------------------------------------------------------
def _read_json(path: Path, errors: list[str]):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        errors.append(f"missing file: {path.name}")
    except Exception as exc:  # noqa: BLE001 - report any parse problem
        errors.append(f"{path.name}: invalid JSON: {exc}")
    return None


def verify_bundle(
    bundle: str | Path,
    *,
    min_screens: int = 6,
    require: tuple[str, ...] | list[str] = (),
    expect_exe_sha256: str = DEFAULT_EXE_SHA256,
    check_stats: bool = True,
) -> dict:
    ev = Path(bundle).resolve()
    errors: list[str] = []
    warnings: list[str] = []
    report: dict = {
        "schema": SCHEMA,
        "bundle": str(ev),
        "ok": False,
        "manifest_schema": None,
        "run": None,
        "partial": None,
        "summary": {},
        "screens": [],
        "markers": [],
        "required": {"requested": list(require), "missing": []},
        "errors": errors,
        "warnings": warnings,
    }
    if not ev.is_dir():
        errors.append(f"not a directory: {ev}")
        return report
    manifest = _read_json(ev / "manifest.json", errors)
    if manifest is None:
        return report
    if not isinstance(manifest, dict):
        errors.append("manifest.json root is not an object")
        return report
    report["manifest_schema"] = manifest.get("schema")
    report["run"] = manifest.get("run")
    report["partial"] = manifest.get("partial")
    if manifest.get("schema") != MANIFEST_SCHEMA:
        errors.append(f"manifest schema {manifest.get('schema')!r} != {MANIFEST_SCHEMA!r}")
    max_png = int(manifest.get("max_png_bytes", MAX_PNG_BYTES))
    if max_png > MAX_PNG_BYTES:
        errors.append(f"manifest max_png_bytes {max_png} exceeds 1 MiB acceptance cap")

    # --- result.json / embedded result -----------------------------------
    result_file = ev / "result.json"
    result = _read_json(result_file, errors) if result_file.exists() else None
    mres = manifest.get("result")
    if result_file.exists() and result is not None and isinstance(mres, dict) and result != mres:
        errors.append("result.json differs from manifest.result")
    if isinstance(mres, dict):
        if mres.get("schema") != RESULT_SCHEMA:
            errors.append(f"result schema {mres.get('schema')!r} != {RESULT_SCHEMA!r}")
        if mres.get("status") != "ok":
            errors.append(f"result.status={mres.get('status')!r}")
        if int(mres.get("failures", -1)) != 0:
            errors.append(f"result.failures={mres.get('failures')!r}")
        if mres.get("attach") is not False:
            errors.append("result.attach is not false")
        res_args = str(mres.get("launch_args", ""))
        for flag in ("-d3d11", "-AllowSoftwareRendering"):
            if flag not in res_args.split():
                errors.append(f"result.launch_args missing {flag}")
    else:
        errors.append("manifest.result missing or not an object")

    # --- scenario / pre_run / trace hashes --------------------------------
    scen_path = ev / "scenario.dsl"
    if not scen_path.exists():
        errors.append("missing scenario.dsl")
    else:
        scen_bytes = scen_path.read_bytes()
        if manifest.get("scenario_sha256") and sha256_bytes(scen_bytes) != manifest["scenario_sha256"]:
            errors.append("scenario.dsl sha256 != manifest.scenario_sha256")
        if isinstance(manifest.get("scenario"), str) and manifest["scenario"].encode("utf-8") != scen_bytes:
            errors.append("manifest.scenario text differs from scenario.dsl bytes")
    pre_path = ev / "pre_run.json"
    if pre_path.exists():
        if manifest.get("pre_run_sha256") and sha256_file(pre_path) != manifest["pre_run_sha256"]:
            errors.append("pre_run.json sha256 != manifest.pre_run_sha256")
    elif manifest.get("pre_run_sha256"):
        errors.append("manifest declares pre_run_sha256 but pre_run.json is missing")
    trace_path = ev / "trace.jsonl"
    events: list[dict] = []
    if not trace_path.exists():
        errors.append("missing trace.jsonl")
    else:
        raw_trace = trace_path.read_bytes()
        if sha256_bytes(raw_trace) != manifest.get("trace_sha256"):
            errors.append("trace.jsonl sha256 != manifest.trace_sha256")
        if b"\r" in raw_trace:
            errors.append("trace.jsonl contains CR (expected LF line endings)")
        try:
            text = raw_trace.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"trace.jsonl is not UTF-8: {exc}")
            text = ""
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                errors.append(f"trace.jsonl line {lineno}: blank line")
                continue
            try:
                obj = json.loads(line)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"trace.jsonl line {lineno}: invalid JSON: {exc}")
                continue
            if not isinstance(obj, dict):
                errors.append(f"trace.jsonl line {lineno}: not a JSON object")
                continue
            events.append(obj)

    # --- trace structure --------------------------------------------------
    last_seq = 0
    last_t = -1
    first_env = None
    launch_events: list[dict] = []
    attach_events: list[dict] = []
    window_found = 0
    run_end = None
    markers: list[str] = []
    trace_shots: dict[str, dict] = {}
    dup_trace_shots: list[str] = []
    input_count = 0
    sync_count = 0
    unknown_events: dict[str, int] = {}
    for idx, evn in enumerate(events):
        seq = evn.get("seq")
        if not isinstance(seq, int) or seq != last_seq + 1:
            errors.append(f"trace event #{idx}: seq {seq!r} is not contiguous (expected {last_seq + 1})")
            if isinstance(seq, int):
                last_seq = seq
        else:
            last_seq = seq
        t = evn.get("t_ms")
        if not isinstance(t, (int, float)):
            errors.append(f"trace seq {seq}: t_ms missing/not numeric")
        else:
            if t < last_t:
                errors.append(f"trace seq {seq}: t_ms {t} < previous {last_t}")
            last_t = t
        if evn.get("schema") != TRACE_SCHEMA:
            errors.append(f"trace seq {seq}: schema {evn.get('schema')!r} != {TRACE_SCHEMA!r}")
            break
        name = evn.get("event")
        if idx == 0:
            first_env = evn if name == "env" else None
            if name != "env":
                errors.append(f"trace first event is {name!r}, expected 'env'")
        if name not in KNOWN_EVENTS:
            unknown_events[name] = unknown_events.get(name, 0) + 1
        if name == "launch":
            launch_events.append(evn)
        elif name == "attach":
            attach_events.append(evn)
        elif name == "window_found":
            window_found += 1
        elif name == "run_end":
            run_end = evn
        elif name == "marker":
            markers.append(str(evn.get("text", "")))
        elif name == "screenshot":
            sname = evn.get("name")
            if not isinstance(sname, str) or not sname:
                errors.append(f"trace seq {seq}: screenshot without name")
            elif sname in trace_shots:
                dup_trace_shots.append(sname)
            else:
                trace_shots[sname] = evn
        elif name in INPUT_EVENTS:
            input_count += 1
        elif name in SYNC_SUCCESS_EVENTS:
            if evn.get("ok", True) is True:
                sync_count += 1
        elif name in SYNC_RETRY_EVENTS:
            if evn.get("ok") is True:
                sync_count += 1
    if events and events[0].get("event") != "env":
        if first_env is None and not any(e.startswith("trace first event") for e in errors):
            errors.append("trace first event is not env")
    if events and events[-1].get("event") != "run_end":
        errors.append("trace last event is not run_end")
    if len(launch_events) != 1:
        errors.append(f"expected exactly 1 launch event, found {len(launch_events)}")
    if attach_events:
        errors.append(f"attach event present ({len(attach_events)}); expected fresh launch only")
    if window_found < 1:
        errors.append("no window_found event in trace")
    if run_end is None:
        errors.append("no run_end event in trace")
    else:
        if run_end.get("status") != "ok":
            errors.append(f"run_end.status={run_end.get('status')!r}")
        if int(run_end.get("failures", -1)) != 0:
            errors.append(f"run_end.failures={run_end.get('failures')!r}")
        if isinstance(result_file, Path) and result is not None and isinstance(mres, dict):
            if run_end.get("steps") != result.get("steps"):
                errors.append("run_end.steps != result.steps")
            if run_end.get("elapsed_ms") != result.get("elapsed_ms"):
                errors.append("run_end.elapsed_ms != result.elapsed_ms")
    # exe provenance
    expected_exe = (expect_exe_sha256 or "").lower()
    env_sha = None
    if isinstance(first_env, dict):
        env_sha = str(first_env.get("exe_sha256", "")).lower()
        if expected_exe and env_sha != expected_exe:
            errors.append(f"env.exe_sha256 {env_sha!r} != expected {expected_exe!r}")
        if first_env.get("attach") is not False:
            errors.append("env.attach is not false")
    for lev in launch_events:
        lsha = str(lev.get("exe_sha256", "")).lower()
        if expected_exe and lsha != expected_exe:
            errors.append(f"launch.exe_sha256 {lsha!r} != expected {expected_exe!r}")
        if env_sha and lsha != env_sha:
            errors.append("launch.exe_sha256 != env.exe_sha256")
        largs = str(lev.get("args", "")).split()
        for flag in ("-d3d11", "-AllowSoftwareRendering"):
            if flag not in largs:
                errors.append(f"launch.args missing {flag}")

    # --- screens ----------------------------------------------------------
    m_screens = manifest.get("screens")
    if not isinstance(m_screens, list) or not m_screens:
        errors.append("manifest.screens missing or empty")
        m_screens = []
    manifest_names: list[str] = []
    pixel_digests: dict[str, str] = {}
    screens_report: list[dict] = []
    total_stored = 0
    max_screen_bytes = 0
    stats_checked = 0
    stats_mismatch = 0
    for s in m_screens:
        if not isinstance(s, dict):
            errors.append("manifest.screens entry is not an object")
            continue
        name = s.get("name")
        if not isinstance(name, str) or not name:
            errors.append("manifest screen without name")
            continue
        if name in manifest_names:
            errors.append(f"{name}: duplicate screen name in manifest.screens")
        manifest_names.append(name)
        err_before = len(errors)
        png_name = s.get("png", f"{name}.png")
        b64_name = s.get("stored_as", f"{png_name}.b64")
        item = {
            "name": name,
            "png": png_name,
            "bytes": s.get("bytes"),
            "sha256": s.get("sha256"),
            "pixel_sha256": s.get("pixel_sha256"),
            "recomputed_pixel_sha256": None,
            "lossless_repack": bool(s.get("lossless_repack")),
        }
        screens_report.append(item)
        b64_path = ev / b64_name
        if not b64_path.exists():
            errors.append(f"{name}: missing {b64_name}")
            item["ok"] = False
            continue
        try:
            b64_text = b64_path.read_text(encoding="ascii")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{name}: {b64_name} not ASCII: {exc}")
            item["ok"] = False
            continue
        if "\r" in b64_text or "\n" in b64_text.strip():
            errors.append(f"{name}: {b64_name} has unexpected line breaks")
        try:
            data = base64.b64decode("".join(b64_text.split()), validate=True)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{name}: base64 decode failed: {exc}")
            item["ok"] = False
            continue
        digest = sha256_bytes(data)
        item["recomputed_sha256"] = digest
        if digest != s.get("sha256"):
            errors.append(f"{name}: stored PNG sha256 != manifest.sha256")
        if int(s.get("bytes", -1)) != len(data):
            errors.append(f"{name}: stored PNG bytes {len(data)} != manifest.bytes {s.get('bytes')}")
        if len(data) > MAX_PNG_BYTES or len(data) > max_png:
            errors.append(f"{name}: stored PNG {len(data)} bytes exceeds 1 MiB / manifest cap")
        sha_path = ev / (png_name + ".sha256")
        if not sha_path.exists():
            errors.append(f"{name}: missing {png_name}.sha256 sidecar")
        else:
            parts = sha_path.read_text(encoding="ascii").split()
            if not parts or parts[0] != digest:
                errors.append(f"{name}: .sha256 sidecar digest mismatch")
            if len(parts) > 1 and parts[1] != png_name:
                errors.append(f"{name}: .sha256 sidecar filename {parts[1]!r} != {png_name!r}")
        total_stored += len(data)
        max_screen_bytes = max(max_screen_bytes, len(data))
        try:
            dec = decode_png(data)
        except PngError as exc:
            errors.append(f"{name}: invalid PNG: {exc}")
            item["ok"] = False
            continue
        item["width"] = dec["width"]
        item["height"] = dec["height"]
        item["bpp"] = dec["bpp"]
        item["filter_counts"] = dec["filter_counts"]
        if int(s.get("width", -1)) != dec["width"] or int(s.get("height", -1)) != dec["height"]:
            errors.append(f"{name}: PNG dimensions {dec['width']}x{dec['height']} != manifest "
                          f"{s.get('width')}x{s.get('height')}")
        rgb = rgb_pixels(dec)
        psha = pixel_sha256(dec["width"], dec["height"], rgb)
        item["recomputed_pixel_sha256"] = psha
        if psha != s.get("pixel_sha256"):
            errors.append(f"{name}: recomputed pixel_sha256 != manifest.pixel_sha256")
        if psha in pixel_digests:
            errors.append(f"{name}: duplicate pixel digest with {pixel_digests[psha]}")
        else:
            pixel_digests[psha] = name
        if s.get("lossless_repack"):
            if s.get("raw_sha256") == s.get("sha256") and s.get("raw_bytes") == s.get("bytes"):
                warnings.append(f"{name}: lossless_repack=true but raw and stored hashes/bytes are identical")
        else:
            if s.get("raw_sha256") != s.get("sha256") or s.get("raw_bytes") != s.get("bytes"):
                errors.append(f"{name}: lossless_repack=false but raw_sha256/raw_bytes differ from stored")
        # Trace linkage: screenshot event must carry the raw hash/bytes/dims.
        tev = trace_shots.get(name)
        if tev is None:
            errors.append(f"{name}: no screenshot event in trace.jsonl")
        else:
            if tev.get("sha256") != s.get("raw_sha256", s.get("sha256")):
                errors.append(f"{name}: trace raw sha256 != manifest raw_sha256")
            if int(tev.get("bytes", -1)) != int(s.get("raw_bytes", s.get("bytes", -2))):
                errors.append(f"{name}: trace raw bytes != manifest raw_bytes")
            if int(tev.get("width", -1)) != dec["width"] or int(tev.get("height", -1)) != dec["height"]:
                errors.append(f"{name}: trace dimensions != decoded PNG dimensions")
            if check_stats:
                stats = frame_stats(dec["width"], dec["height"], rgb)
                item["stats"] = stats
                stats_checked += 1
                d_luma = abs(stats["mean_luma"] - float(tev.get("mean_luma", -999)))
                d_nb = abs(stats["nonblack_pct"] - float(tev.get("nonblack_pct", -999)))
                item["mean_luma_trace"] = tev.get("mean_luma")
                item["mean_luma_delta"] = round(d_luma, 4)
                item["nonblack_pct_trace"] = tev.get("nonblack_pct")
                item["nonblack_pct_delta"] = round(d_nb, 4)
                d_classes = tev.get("color_classes")
                item["color_classes"] = stats["color_classes"]
                if d_luma > 0.01:
                    stats_mismatch += 1
                    errors.append(f"{name}: decoded mean_luma {stats['mean_luma']:.4f} != trace "
                                  f"{tev.get('mean_luma')}")
                if d_nb > 0.02:
                    stats_mismatch += 1
                    errors.append(f"{name}: decoded nonblack_pct {stats['nonblack_pct']:.4f} != trace "
                                  f"{tev.get('nonblack_pct')}")
                if isinstance(d_classes, int) and stats["color_classes"] != d_classes:
                    stats_mismatch += 1
                    errors.append(f"{name}: decoded color_classes {stats['color_classes']} != trace {d_classes}")
        item["ok"] = len(errors) == err_before

    # --- files on disk must equal the manifest ledger ---------------------
    listed_b64 = set()
    listed_sha = set()
    for s in m_screens:
        if not isinstance(s, dict):
            continue
        png_name = s.get("png", f"{s.get('name')}.png")
        listed_b64.add(s.get("stored_as", f"{png_name}.b64"))
        listed_sha.add(png_name + ".sha256")
    for f in sorted(ev.glob("*.png.b64")):
        if f.name not in listed_b64:
            errors.append(f"stray base64 file not listed in manifest: {f.name}")
    for f in sorted(ev.glob("*.png.sha256")):
        if f.name not in listed_sha:
            errors.append(f"stray sha256 sidecar not listed in manifest: {f.name}")
    if isinstance(result, dict) and isinstance(result.get("screens"), list):
        if list(trace_shots) != result["screens"]:
            errors.append(f"result.json screens {result['screens']} != trace screenshot order {list(trace_shots)}")

    # --- trace ledger consistency ----------------------------------------
    if dup_trace_shots:
        errors.append(f"duplicate screenshot names in trace: {sorted(set(dup_trace_shots))}")
    manifest_name_set = set(manifest_names)
    omitted = manifest.get("omitted_screens") or []
    omitted_by_name: dict[str, dict] = {}
    if not isinstance(omitted, list):
        errors.append("manifest.omitted_screens is not a list")
        omitted = []
    for o in omitted:
        if isinstance(o, dict) and isinstance(o.get("name"), str):
            omitted_by_name[o["name"]] = o
        else:
            errors.append("manifest.omitted_screens entry without name")
    partial = bool(manifest.get("partial"))
    if not partial and omitted_by_name:
        errors.append("manifest.partial=false but omitted_screens is non-empty")
    for tname, tev in trace_shots.items():
        if tname in manifest_name_set:
            continue
        if partial and tname in omitted_by_name:
            o = omitted_by_name[tname]
            if o.get("sha256") != tev.get("sha256") or int(o.get("bytes", -1)) != int(tev.get("bytes", -2)):
                errors.append(f"omitted screen {tname}: ledger sha256/bytes != trace screenshot event")
        else:
            errors.append(f"trace screenshot {tname!r} missing from manifest.screens/omitted_screens")
    for oname in omitted_by_name:
        if oname not in trace_shots:
            errors.append(f"omitted screen {oname!r} absent from trace screenshots")
        if oname in manifest_name_set:
            errors.append(f"screen {oname!r} is in both manifest.screens and omitted_screens")
    total_from_trace = len(trace_shots) + len(dup_trace_shots)
    if manifest.get("run_screens_total") is not None:
        if int(manifest["run_screens_total"]) != total_from_trace:
            errors.append(f"manifest.run_screens_total {manifest['run_screens_total']} != trace screenshots "
                          f"{total_from_trace}")
    elif not partial:
        if len(manifest_names) != total_from_trace:
            errors.append(f"manifest screens {len(manifest_names)} != trace screenshots {total_from_trace}")

    # --- acceptance thresholds -------------------------------------------
    if len(m_screens) < min_screens:
        errors.append(f"only {len(m_screens)} screens (< required {min_screens})")
    if len(pixel_digests) != len(m_screens):
        errors.append(f"distinct pixel digests {len(pixel_digests)} != screens {len(m_screens)}")
    if input_count < max(5, len(m_screens) // 2):
        errors.append(f"too few input events ({input_count})")
    if sync_count < 2:
        errors.append(f"too few successful screen syncs ({sync_count})")
    req = [x.strip() for x in require if isinstance(x, str) and x.strip()]
    names_and_markers = manifest_name_set | set(markers)
    missing = [x for x in req if x not in names_and_markers]
    report["required"] = {"requested": req, "missing": missing,
                          "matched_as_screens": [x for x in req if x in manifest_name_set],
                          "matched_as_markers": [x for x in req if x not in manifest_name_set and x in set(markers)]}
    if missing:
        errors.append(f"missing required screens/labels: {missing}")
    report["markers"] = markers
    if unknown_events:
        warnings.append(f"unknown trace event names (tolerated): {unknown_events}")

    report["screens"] = screens_report
    report["summary"] = {
        "screens": len(m_screens),
        "distinct_pixel_digests": len(pixel_digests),
        "total_stored_png_bytes": total_stored,
        "max_screen_bytes": max_screen_bytes,
        "max_png_bytes_cap": MAX_PNG_BYTES,
        "trace_events": len(events),
        "trace_screenshots": len(trace_shots),
        "input_events": input_count,
        "sync_events": sync_count,
        "markers": len(markers),
        "stats_checked": stats_checked,
        "stats_mismatch": stats_mismatch,
        "launch_events": len(launch_events),
        "attach_events": len(attach_events),
        "exe_sha256": env_sha,
        "result_status": (mres or {}).get("status") if isinstance(mres, dict) else None,
        "result_steps": (mres or {}).get("steps") if isinstance(mres, dict) else None,
        "elapsed_ms": (mres or {}).get("elapsed_ms") if isinstance(mres, dict) else None,
        "host": (first_env or {}).get("host") if isinstance(first_env, dict) else None,
    }
    report["ok"] = not errors
    return report


# --------------------------------------------------------------------------
# Cross-run screen comparison (published bundle or raw run directory)
# --------------------------------------------------------------------------
def load_screens(source: str | Path) -> dict[str, dict]:
    """Load named RGB screens from a published bundle or raw run directory."""
    src = Path(source).resolve()
    screens: dict[str, dict] = {}
    manifest_path = src / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for s in manifest.get("screens", []):
            b64 = src / s.get("stored_as", s.get("png", s["name"] + ".png") + ".b64")
            data = base64.b64decode("".join(b64.read_text(encoding="ascii").split()), validate=True)
            dec = decode_png(data)
            screens[s["name"]] = {
                "width": dec["width"],
                "height": dec["height"],
                "rgb": rgb_pixels(dec),
                "pixel_sha256": pixel_sha256(dec["width"], dec["height"], rgb_pixels(dec)),
                "stored_sha256": sha256_bytes(data),
                "stored_bytes": len(data),
            }
        return screens
    raw_dir = src / "screens" if (src / "screens").is_dir() else src
    for png in sorted(raw_dir.glob("*.png")):
        data = png.read_bytes()
        dec = decode_png(data)
        rgb = rgb_pixels(dec)
        screens[png.stem] = {
            "width": dec["width"],
            "height": dec["height"],
            "rgb": rgb,
            "pixel_sha256": pixel_sha256(dec["width"], dec["height"], rgb),
            "stored_sha256": sha256_bytes(data),
            "stored_bytes": len(data),
        }
    if not screens:
        raise SystemExit(f"no screenshots found in {src}")
    return screens


def compare_screens(name: str, a: dict, b: dict) -> dict:
    same_dims = (a["width"], a["height"]) == (b["width"], b["height"])
    out = {
        "name": name,
        "a": {"width": a["width"], "height": a["height"], "pixel_sha256": a["pixel_sha256"],
              "stored_sha256": a["stored_sha256"], "stored_bytes": a["stored_bytes"]},
        "b": {"width": b["width"], "height": b["height"], "pixel_sha256": b["pixel_sha256"],
              "stored_sha256": b["stored_sha256"], "stored_bytes": b["stored_bytes"]},
        "same_dimensions": same_dims,
        "pixel_equal": a["pixel_sha256"] == b["pixel_sha256"],
    }
    if not same_dims:
        out.update({"identical_pixel_pct": None, "mean_abs_diff": None, "max_abs_diff": None,
                    "luma_grid_mad": None})
        return out
    pa, pb = a["rgb"], b["rgb"]
    n_px = a["width"] * a["height"]
    identical = 0
    total_abs = 0
    max_diff = 0
    for i in range(0, len(pa), 3):
        dr = abs(pa[i] - pb[i])
        dg = abs(pa[i + 1] - pb[i + 1])
        db = abs(pa[i + 2] - pb[i + 2])
        if dr == 0 and dg == 0 and db == 0:
            identical += 1
        s = dr + dg + db
        total_abs += s
        if s > max_diff:
            max_diff = s
    ga = luma_grid(a["width"], a["height"], pa)
    gb = luma_grid(b["width"], b["height"], pb)
    out.update({
        "identical_pixel_pct": round(100.0 * identical / n_px, 4) if n_px else 0.0,
        "mean_abs_diff": round(total_abs / (n_px * 3), 4) if n_px else 0.0,
        "max_abs_diff": max_diff,
        "luma_grid_mad": round(grid_mad(ga, gb), 4),
    })
    return out


def compare_sources(a: str | Path, b: str | Path, *, max_grid_mad: float | None = None) -> dict:
    sa = load_screens(a)
    sb = load_screens(b)
    common = sorted(set(sa) & set(sb))
    only_a = sorted(set(sa) - set(sb))
    only_b = sorted(set(sb) - set(sa))
    rows = [compare_screens(n, sa[n], sb[n]) for n in common]
    matched = [r for r in rows if r["same_dimensions"]]
    errors: list[str] = []
    if only_a:
        errors.append(f"screens only in A: {only_a}")
    if only_b:
        errors.append(f"screens only in B: {only_b}")
    for r in rows:
        if not r["same_dimensions"]:
            errors.append(f"{r['name']}: dimension mismatch")
        if max_grid_mad is not None and r.get("luma_grid_mad") is not None and r["luma_grid_mad"] > max_grid_mad:
            errors.append(f"{r['name']}: luma_grid_mad {r['luma_grid_mad']} > {max_grid_mad}")
    return {
        "schema": COMPARE_SCHEMA,
        "a": str(Path(a).resolve()),
        "b": str(Path(b).resolve()),
        "common_screens": len(common),
        "only_in_a": only_a,
        "only_in_b": only_b,
        "pixel_identical": sum(1 for r in rows if r["pixel_equal"]),
        "summary": {
            "max_luma_grid_mad": max((r["luma_grid_mad"] for r in matched if r["luma_grid_mad"] is not None), default=None),
            "mean_luma_grid_mad": (round(sum(r["luma_grid_mad"] for r in matched
                                           if r["luma_grid_mad"] is not None) / len(matched), 4) if matched else None),
            "min_identical_pixel_pct": min((r["identical_pixel_pct"] for r in matched
                                            if r["identical_pixel_pct"] is not None), default=None),
            "max_mean_abs_diff": max((r["mean_abs_diff"] for r in matched
                                      if r["mean_abs_diff"] is not None), default=None),
            "max_grid_mad_threshold": max_grid_mad,
        },
        "screens": rows,
        "errors": errors,
        "ok": not errors,
    }


# --------------------------------------------------------------------------
# Semantic screen-signature audit (catches mislabeled/mis-timed shots)
# --------------------------------------------------------------------------
def load_sig(path: Path) -> list[int]:
    toks = path.read_text(encoding="ascii").split()
    if len(toks) < 2:
        raise ValueError(f"{path.name}: missing header")
    cols, rows = int(toks[0]), int(toks[1])
    vals = [int(x) for x in toks[2:]]
    if cols <= 0 or rows <= 0 or len(vals) != cols * rows:
        raise ValueError(f"{path.name}: expected {cols * rows} values, got {len(vals)}")
    return vals


def sig_check(
    source: str | Path,
    sigs_dir: str | Path,
    *,
    expect: dict[str, list[str]] | None = None,
    max_mad: float = 8.0,
) -> dict:
    """Compare each screen's 16x9 luma grid against all reference .sig files.

    ``expect`` optionally maps a screen name to acceptable reference signature
    names; the screen passes if any of them is within ``max_mad``.  This is a
    semantic sanity check: a run can be hash-valid yet capture the wrong game
    state when an optional wait timed out and later fixed sleeps fired.
    """
    screens = load_screens(source)
    sig_paths = sorted(Path(sigs_dir).glob("*.sig"))
    sigs = {p.stem: load_sig(p) for p in sig_paths}
    if not sigs:
        raise SystemExit(f"no .sig files in {sigs_dir}")
    rows: list[dict] = []
    errors: list[str] = []
    for name, scr in screens.items():
        grid = luma_grid(scr["width"], scr["height"], scr["rgb"])
        mads = sorted((round(grid_mad(grid, sg), 4), sn) for sn, sg in sigs.items())
        row: dict = {
            "name": name,
            "width": scr["width"],
            "height": scr["height"],
            "pixel_sha256": scr["pixel_sha256"],
            "best_sig": mads[0][1],
            "best_mad": mads[0][0],
            "top3": [{"sig": sn, "mad": m} for m, sn in mads[:3]],
        }
        if expect is not None:
            wanted = list(expect.get(name, []))
            row["expect"] = wanted
            missing_sigs = [sn for sn in wanted if sn not in sigs]
            if missing_sigs:
                errors.append(f"{name}: expected signature(s) not found: {missing_sigs}")
            emads = {sn: round(grid_mad(grid, sigs[sn]), 4) for sn in wanted if sn in sigs}
            row["expect_mads"] = emads
            row["expect_pass"] = ((bool(emads) and any(m <= max_mad for m in emads.values()) and not missing_sigs)
                                  if wanted else None)
            if wanted and not row["expect_pass"]:
                errors.append(f"{name}: no expected signature within MAD {max_mad}: {emads}")
        rows.append(row)
    return {
        "schema": "dg.p49.sig_audit.v1",
        "source": str(Path(source).resolve()),
        "sigs_dir": str(Path(sigs_dir).resolve()),
        "max_mad": max_mad,
        "screens": rows,
        "errors": errors,
        "ok": not errors,
    }


def _print_sig(rep: dict, quiet: bool = False) -> None:
    if quiet:
        return
    print(f"[sig-check] {Path(rep['source']).name}: screens={len(rep['screens'])} "
          f"max_mad={rep['max_mad']} errors={len(rep['errors'])}")
    for row in rep["screens"]:
        extra = ""
        if "expect" in row:
            extra = f" expect={row['expect']} mads={row.get('expect_mads')} pass={row.get('expect_pass')}"
        print(f"  {row['name']:28s} best={row['best_sig']}({row['best_mad']}){extra}")
    for e in rep["errors"]:
        print(f"  ERROR {e}")
    print("[sig-check] OK" if rep["ok"] else "[sig-check] FAILED")


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _print_verify(rep: dict, quiet: bool = False) -> None:
    s = rep.get("summary", {})
    if quiet:
        return
    print(f"[verify] {Path(rep['bundle']).name}: screens={s.get('screens')} "
          f"distinct={s.get('distinct_pixel_digests')} bytes={s.get('total_stored_png_bytes')} "
          f"max={s.get('max_screen_bytes')} events={s.get('trace_events')} "
          f"inputs={s.get('input_events')} syncs={s.get('sync_events')} errors={len(rep['errors'])}")
    for row in rep.get("screens", []):
        extra = ""
        if row.get("stats"):
            extra = f" dLuma={row.get('mean_luma_delta')} dNB={row.get('nonblack_pct_delta')} cls={row.get('color_classes')}"
        print(f"  {row['name']:28s} {str(row.get('bytes')):>8s} B {row.get('width')}x{row.get('height')} "
              f"px={str(row.get('recomputed_pixel_sha256'))[:16]}...{extra}")
    for w in rep.get("warnings", []):
        print(f"  WARN {w}")
    for e in rep["errors"]:
        print(f"  ERROR {e}")
    print("[verify] OK" if rep["ok"] else "[verify] FAILED")


def _print_compare(rep: dict, quiet: bool = False) -> None:
    if quiet:
        return
    s = rep["summary"]
    print(f"[compare] common={rep['common_screens']} identical={rep['pixel_identical']} "
          f"max_grid_mad={s['max_luma_grid_mad']} mean_grid_mad={s['mean_luma_grid_mad']} "
          f"min_identical_pct={s['min_identical_pixel_pct']} msg/px={s['max_mean_abs_diff']}")
    for r in rep["screens"]:
        print(f"  {r['name']:28s} equal={str(r['pixel_equal']):5s} same_dims={str(r['same_dimensions']):5s} "
              f"identical={r['identical_pixel_pct']}% mad={r['mean_abs_diff']} grid_mad={r['luma_grid_mad']}")
    for e in rep["errors"]:
        print(f"  ERROR {e}")
    print("[compare] OK" if rep["ok"] else "[compare] FAILED")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    vp = sub.add_parser("verify", help="independently verify a published p49 evidence bundle")
    vp.add_argument("bundle")
    vp.add_argument("--min-screens", type=int, default=6)
    vp.add_argument("--require", default="", help="comma separated screenshot names or trace marker labels")
    vp.add_argument("--expect-exe-sha256", default=DEFAULT_EXE_SHA256)
    vp.add_argument("--no-stats", action="store_true", help="skip decoded-pixel vs trace statistics check")
    vp.add_argument("--json-out", default="")
    vp.add_argument("--quiet", action="store_true")

    cp = sub.add_parser("compare", help="compare two bundles/raw runs screen by screen")
    cp.add_argument("a")
    cp.add_argument("b")
    cp.add_argument("--max-grid-mad", type=float, default=None)
    cp.add_argument("--json-out", default="")
    cp.add_argument("--quiet", action="store_true")

    sp = sub.add_parser("sig-check", help="audit screen states against 16x9 luma .sig references")
    sp.add_argument("source")
    sp.add_argument("--sigs", required=True, help="directory containing *.sig files")
    sp.add_argument("--expect-json", default="", help="JSON object {screen_name: [acceptable_sig, ...]}")
    sp.add_argument("--max-mad", type=float, default=8.0)
    sp.add_argument("--json-out", default="")
    sp.add_argument("--quiet", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "sig-check":
        exp = None
        if args.expect_json:
            exp = json.loads(Path(args.expect_json).read_text(encoding="utf-8"))
        rep = sig_check(args.source, args.sigs, expect=exp, max_mad=args.max_mad)
        _print_sig(rep, args.quiet)
        if args.json_out:
            out = Path(args.json_out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return 0 if rep["ok"] else 1
    if args.cmd == "verify":
        req = [x.strip() for x in args.require.split(",") if x.strip()]
        rep = verify_bundle(args.bundle, min_screens=args.min_screens, require=req,
                            expect_exe_sha256=args.expect_exe_sha256, check_stats=not args.no_stats)
        _print_verify(rep, args.quiet)
        if args.json_out:
            out = Path(args.json_out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return 0 if rep["ok"] else 1
    rep = compare_sources(args.a, args.b, max_grid_mad=args.max_grid_mad)
    _print_compare(rep, args.quiet)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
