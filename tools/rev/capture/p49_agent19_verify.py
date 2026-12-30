#!/usr/bin/env python3
"""Independent verifier for the agent-19 p49 capture bundle (stdlib only).

The bundle (analysis/rev/captures/p49_agent19/) is text-only evidence produced from a
fresh launch of the original Windows UE 5.8 shipping build under D3D11 WARP at
960x540 by tools/rev/capture/p49_agent19_capture.py:

  manifest.json              dgps4.capture_bundle/1 index with hashes/sizes/states
  trace.jsonl                dgps4.capture_trace/1 JSONL (same schema as agent-6/p02)
  env.json                   dgps4.capture_env/1
  scenario_960x540.json      dgps4.capture_plan/1 plan that was executed
  shots/NNN_<tag>.png.b64    strict single-line base64 of each raw PNG (PS4 git
                             delivery branches reject raw .png files)
  shots/NNN_<tag>.png.sha256 "<sha256>  <basename>\n" sidecar

This verifier does NOT import the capture agent or the packager.  It re-implements the
PNG container parser (chunk CRCs, inflate, scanline unfiltering, 8-bit RGB/RGBA),
pixel hashing, luma statistics and the 16x9 luma-grid signature, then checks that:

  * manifest/trace/scenario/env hashes and byte counts agree with the stored files;
  * trace.jsonl is LF-only, schema dgps4.capture_trace/1, seq contiguous from 1,
    t_ms non-decreasing, one fresh launch of the original exe (SHA-256
    ``9c657b78...5aa082``), WARP flags present, window 960x540, real SendInput
    keyboard/mouse records, wait gates, session_end ok;
  * every stored .png.b64 decodes strictly, is <= 1 MiB, matches its .sha256 sidecar
    and the trace screenshot record, decodes as a valid non-interlaced 8-bit PNG
    with CRC-valid chunks, and its pixels reproduce the manifest pixel_sha256, the
    trace mean_luma/std_luma/lit_ratio statistics and the trace 16x9 luma signature;
  * the exported frames cover >= --min-screens (default 6) distinct states with
    unique pixel digests, and no raw .png files are present in the bundle.

Exit status is 0 only when ``errors`` is empty.  ``--json-out`` writes the report.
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

VERIFY_SCHEMA = "dgps4.capture_verify/1"
BUNDLE_SCHEMA = "dgps4.capture_bundle/1"
TRACE_SCHEMA = "dgps4.capture_trace/1"
ENV_SCHEMA = "dgps4.capture_env/1"
PLAN_SCHEMA = "dgps4.capture_plan/1"
DEFAULT_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
MAX_PNG_BYTES = 1024 * 1024
PNG_SIG = b"\x89PNG\r\n\x1a\n"
REQUIRED_WARP_FLAGS = ("-d3d11", "-AllowSoftwareRendering")


class PngError(ValueError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


# ---------------------------------------------------------------------------
# Strict PNG decoding (8-bit RGB / RGBA, non-interlaced, all filter types)
# ---------------------------------------------------------------------------
def decode_png(data: bytes) -> dict:
    if len(data) < 8 or data[:8] != PNG_SIG:
        raise PngError("bad PNG signature")
    pos = 8
    ihdr = None
    idat = bytearray()
    seen_idat = False
    idat_closed = False
    seen_iend = False
    chunks: list[str] = []
    while pos < len(data):
        if pos + 12 > len(data):
            raise PngError(f"truncated chunk header at {pos}")
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        body_start = pos + 8
        body_end = body_start + length
        if body_end + 4 > len(data):
            raise PngError(f"chunk {ctype!r} truncated at {pos}")
        body = data[body_start:body_end]
        (stored_crc,) = struct.unpack(">I", data[body_end:body_end + 4])
        actual_crc = zlib.crc32(body, zlib.crc32(ctype)) & 0xFFFFFFFF
        if stored_crc != actual_crc:
            raise PngError(f"chunk {ctype!r} CRC mismatch at {pos}")
        try:
            name = ctype.decode("ascii")
        except UnicodeDecodeError as exc:
            raise PngError(f"invalid chunk type {ctype!r}") from exc
        if not chunks and name != "IHDR":
            raise PngError("first chunk is not IHDR")
        chunks.append(name)
        if name == "IHDR":
            if ihdr is not None:
                raise PngError("duplicate IHDR")
            if length != 13:
                raise PngError("IHDR length != 13")
            w, h, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
            if w == 0 or h == 0 or w > 65535 or h > 65535:
                raise PngError(f"invalid dimensions {w}x{h}")
            if depth != 8 or color not in (2, 6) or comp or filt or interlace:
                raise PngError(f"unsupported PNG format depth={depth} color={color} "
                               f"comp={comp} filt={filt} interlace={interlace}")
            ihdr = (w, h, 3 if color == 2 else 4)
        elif name == "IDAT":
            if seen_idat and idat_closed:
                raise PngError("non-contiguous IDAT chunks")
            seen_idat = True
            idat.extend(body)
        elif name == "IEND":
            if length != 0:
                raise PngError("IEND not empty")
            seen_iend = True
            pos = body_end + 4
            break
        else:
            if seen_idat:
                idat_closed = True
            if ctype[0] & 0x20 == 0:
                raise PngError(f"unknown critical chunk {name}")
        pos = body_end + 4
    if ihdr is None or not seen_idat or not seen_iend:
        raise PngError("missing IHDR/IDAT/IEND")
    w, h, bpp = ihdr
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error as exc:
        raise PngError(f"IDAT inflate failed: {exc}") from exc
    stride = w * bpp
    if len(raw) != (stride + 1) * h:
        raise PngError(f"inflated size {len(raw)} != expected {(stride + 1) * h}")
    out = bytearray(w * h * 3)
    prev = bytearray(stride)
    pos = 0
    for y in range(h):
        ftype = raw[pos]
        pos += 1
        line = bytearray(raw[pos:pos + stride])
        pos += stride
        if ftype == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        elif ftype != 0:
            raise PngError(f"invalid filter type {ftype} on row {y}")
        prev = line
        d = y * w * 3
        if bpp == 3:
            out[d:d + w * 3] = line
        else:
            out[d:d + w * 3:3] = line[0::4]
            out[d + 1:d + w * 3:3] = line[1::4]
            out[d + 2:d + w * 3:3] = line[2::4]
    return {"width": w, "height": h, "bpp": bpp, "rgb": bytes(out), "chunks": chunks}


def pixel_sha256(w: int, h: int, rgb: bytes) -> str:
    """SHA-256 over a dimension-tagged tightly packed RGB8 raster."""
    return sha256_bytes(f"p49rgb8:{w}x{h}\n".encode("ascii") + rgb)


def rgb_stats(rgb: bytes, w: int, h: int) -> dict:
    """Same statistics as the capture agent: sample every 2nd pixel, luma=(77R+150G+29B)>>8."""
    total = lit = n = 0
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
            n += 1
    mean = total / n
    var = max(0.0, sumsq / n - mean * mean)
    return {"mean_luma": round(mean, 3), "std_luma": round(var ** 0.5, 3),
            "lit_ratio": round(lit / n, 5), "sample_step": 2}


def rgb_sig16x9(rgb: bytes, w: int, h: int) -> list[float]:
    sig: list[float] = []
    for gy in range(9):
        y0 = gy * h // 9
        y1 = max(y0 + 1, (gy + 1) * h // 9)
        sy = max(1, (y1 - y0) // 24)
        for gx in range(16):
            x0 = gx * w // 16
            x1 = max(x0 + 1, (gx + 1) * w // 16)
            sx = max(1, (x1 - x0) // 24)
            s = cnt = 0
            for y in range(y0, y1, sy):
                base = y * w * 3
                for x in range(x0, x1, sx):
                    o = base + x * 3
                    s += (77 * rgb[o] + 150 * rgb[o + 1] + 29 * rgb[o + 2]) >> 8
                    cnt += 1
            sig.append(round(s / max(1, cnt), 2))
    return sig


def decode_b64_png(path: Path) -> tuple[bytes, list[str]]:
    errs: list[str] = []
    try:
        text = path.read_text(encoding="ascii")
    except UnicodeDecodeError as exc:
        return b"", [f"not ASCII: {exc}"]
    body = text[:-1] if text.endswith("\n") else text
    if "\r" in body or "\n" in body or body.strip() != body or not body:
        errs.append("unexpected whitespace/line breaks (expected one wrapped-free base64 line + LF)")
    try:
        data = base64.b64decode(body, validate=True)
    except Exception as exc:  # noqa: BLE001
        errs.append(f"base64 decode failed: {exc}")
        data = b""
    return data, errs


# ---------------------------------------------------------------------------
# Bundle verification
# ---------------------------------------------------------------------------
def verify_bundle(bundle: str | Path, *, min_screens: int = 6,
                  expected_exe_sha256: str = DEFAULT_EXE_SHA256) -> dict:
    root = Path(bundle).resolve()
    errors: list[str] = []
    warnings: list[str] = []
    report: dict = {
        "schema": VERIFY_SCHEMA, "bundle": str(root), "ok": False,
        "manifest_schema": None, "summary": {}, "screens": [],
        "errors": errors, "warnings": warnings,
    }
    if not root.is_dir():
        errors.append(f"bundle dir missing: {root}")
        return report
    raw_pngs = [str(p.relative_to(root)) for p in root.rglob("*.png")]
    if raw_pngs:
        errors.append(f"raw .png files present in bundle: {raw_pngs}")
    manifest_path = root / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"manifest.json unreadable: {exc}")
        return report
    report["manifest_schema"] = manifest.get("schema")
    if manifest.get("schema") != BUNDLE_SCHEMA:
        errors.append(f"manifest schema {manifest.get('schema')!r} != {BUNDLE_SCHEMA!r}")
    if manifest.get("task") != "p49" or manifest.get("helper") != "agent-19":
        errors.append("manifest task/helper is not p49/agent-19")
    if int(manifest.get("max_png_bytes", 0)) != MAX_PNG_BYTES:
        errors.append("manifest.max_png_bytes is not 1048576")

    # ---- hashed files ------------------------------------------------------
    files = manifest.get("files")
    if not isinstance(files, dict):
        errors.append("manifest.files missing")
        files = {}
    file_bytes: dict[str, bytes] = {}
    for key in ("trace", "env", "scenario"):
        entry = files.get(key)
        if not isinstance(entry, dict) or not entry.get("path"):
            errors.append(f"manifest.files.{key} missing")
            continue
        p = root / entry["path"]
        if not p.is_file():
            errors.append(f"missing bundle file {entry['path']}")
            continue
        data = p.read_bytes()
        file_bytes[key] = data
        if sha256_bytes(data) != entry.get("sha256"):
            errors.append(f"{entry['path']} sha256 != manifest.files.{key}.sha256")
        if len(data) != entry.get("bytes"):
            errors.append(f"{entry['path']} bytes {len(data)} != manifest.files.{key}.bytes {entry.get('bytes')}")

    # ---- scenario / env ----------------------------------------------------
    if "scenario" in file_bytes:
        try:
            scen = json.loads(file_bytes["scenario"].decode("utf-8"))
            if scen.get("schema") != PLAN_SCHEMA:
                errors.append(f"scenario schema {scen.get('schema')!r} != {PLAN_SCHEMA!r}")
            if scen.get("resolution") != [960, 540]:
                errors.append("scenario resolution is not [960, 540]")
            if not isinstance(scen.get("steps"), list) or len(scen["steps"]) < 10:
                errors.append("scenario steps missing/too few")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"scenario JSON invalid: {exc}")
    if "env" in file_bytes:
        try:
            env = json.loads(file_bytes["env"].decode("utf-8"))
            if env.get("schema") != ENV_SCHEMA:
                errors.append(f"env schema {env.get('schema')!r} != {ENV_SCHEMA!r}")
            if str(env.get("exe_sha256", "")).lower() != expected_exe_sha256:
                errors.append("env.exe_sha256 mismatch")
            if env.get("fresh_userdata") is not True:
                errors.append("env.fresh_userdata is not true")
            for flag in REQUIRED_WARP_FLAGS:
                if flag not in str(env.get("game_args", "")).split():
                    errors.append(f"env.game_args missing {flag}")
            if env.get("capture_method") != "screen":
                warnings.append(f"capture_method={env.get('capture_method')!r}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"env JSON invalid: {exc}")

    # ---- trace structural checks ------------------------------------------
    events: list[dict] = []
    if "trace" in file_bytes:
        raw = file_bytes["trace"]
        if b"\r" in raw:
            errors.append("trace.jsonl contains CR bytes")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"trace.jsonl not UTF-8: {exc}")
            text = ""
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                errors.append(f"trace line {lineno} blank")
                continue
            try:
                obj = json.loads(line)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"trace line {lineno} invalid JSON: {exc}")
                continue
            if not isinstance(obj, dict):
                errors.append(f"trace line {lineno} not an object")
                continue
            events.append(obj)
    last_seq = 0
    last_t = -1
    for idx, ev in enumerate(events):
        seq, t = ev.get("seq"), ev.get("t_ms")
        if seq != last_seq + 1:
            errors.append(f"trace event #{idx}: seq {seq!r} != {last_seq + 1}")
        if isinstance(seq, int):
            last_seq = seq
        if not isinstance(t, (int, float)):
            errors.append(f"trace seq {seq}: t_ms not numeric")
        else:
            if t < last_t:
                errors.append(f"trace seq {seq}: t_ms {t} < previous {last_t}")
            last_t = t
        if ev.get("schema") != TRACE_SCHEMA:
            errors.append(f"trace seq {seq}: schema {ev.get('schema')!r} != {TRACE_SCHEMA!r}")
            break

    types: dict[str, int] = {}
    for ev in events:
        types[ev["type"]] = types.get(ev["type"], 0) + 1
    session_starts = [e for e in events if e["type"] == "session_start"]
    launches = [e for e in events if e["type"] == "process_launch"]
    terms = [e for e in events if e["type"] == "process_terminated"]
    windows = [e for e in events if e["type"] == "window_found"]
    inputs = [e for e in events if e["type"] == "input"]
    waits = [e for e in events if e["type"] == "wait_done"]
    screens_end = [e for e in events if e["type"] == "session_end"]
    ud_resets = [e for e in events if e["type"] == "userdata_reset"]
    trace_shots = [e for e in events if e["type"] == "screenshot"]
    if len(session_starts) != 1:
        errors.append(f"expected 1 session_start, found {len(session_starts)}")
    else:
        ss = session_starts[0]
        if str(ss.get("exe_sha256", "")).lower() != expected_exe_sha256:
            errors.append("session_start.exe_sha256 mismatch")
        args = str(ss.get("game_args", "")).split()
        for flag in REQUIRED_WARP_FLAGS + ("-windowed", "-ResX=960", "-ResY=540"):
            if flag not in args:
                errors.append(f"session_start.game_args missing {flag}")
        if ss.get("fresh_userdata") is not True:
            errors.append("session_start.fresh_userdata is not true")
    if len(launches) != 1:
        errors.append(f"expected 1 process_launch, found {len(launches)}")
    if not terms:
        warnings.append("no process_terminated record")
    if not windows:
        errors.append("no window_found record")
    else:
        lastw = windows[-1]
        if lastw.get("client_size") != [960, 540]:
            errors.append(f"window client_size {lastw.get('client_size')} != [960, 540]")
        if lastw.get("class") != "UnrealWindow":
            warnings.append(f"window class {lastw.get('class')!r}")
    if ss and len(session_starts) == 1 and session_starts[0].get("fresh_userdata") and not ud_resets:
        errors.append("fresh_userdata run without userdata_reset record")
    modes: dict[str, int] = {}
    actions: dict[str, int] = {}
    for ev in inputs:
        modes[str(ev.get("mode"))] = modes.get(str(ev.get("mode")), 0) + 1
        actions[str(ev.get("action"))] = actions.get(str(ev.get("action")), 0) + 1
    if len(inputs) < 8:
        errors.append(f"too few input records: {len(inputs)}")
    bad_modes = [m for m in modes if m not in ("sendinput", "both")]
    if bad_modes:
        warnings.append(f"non-SendInput input modes present: {bad_modes}")
    wait_ops: dict[str, int] = {}
    for ev in waits:
        wait_ops[str(ev.get("op"))] = wait_ops.get(str(ev.get("op")), 0) + 1
    if sum(wait_ops.values()) < 5 or "wait_change" not in wait_ops:
        errors.append(f"insufficient wait gates: {wait_ops}")
    if not screens_end:
        errors.append("missing session_end record")
    else:
        se = screens_end[-1]
        if se.get("status") != "ok" or se.get("error") is not None:
            errors.append(f"session_end not ok: status={se.get('status')!r} error={se.get('error')!r}")
        if se.get("shots") != len(trace_shots):
            errors.append(f"session_end.shots {se.get('shots')} != trace screenshots {len(trace_shots)}")
        if events and events[-1] is not se and (len(events) < 2 or events[-2] is not se):
            errors.append("session_end is not at the end of the trace")

    # ---- screens -----------------------------------------------------------
    screens = manifest.get("screens")
    if not isinstance(screens, list) or not screens:
        errors.append("manifest.screens missing/empty")
        screens = []
    trace_by_tag = {e.get("tag"): e for e in trace_shots}
    if len(trace_by_tag) != len(trace_shots):
        errors.append("duplicate screenshot tags in trace")
    manifest_tags = [s.get("name") for s in screens]
    if sorted(t for t in manifest_tags if isinstance(t, str)) != sorted(str(t) for t in trace_by_tag):
        errors.append("manifest screens do not match trace screenshot tags")
    pixel_digests: dict[str, str] = {}
    states: dict[str, int] = {}
    total_bytes = 0
    max_bytes = 0
    for s in screens:
        name = s.get("name")
        tag = s.get("tag") or name
        item: dict = {"name": name, "tag": tag, "state": s.get("state"), "ok": False}
        report["screens"].append(item)
        err_before = len(errors)
        if not isinstance(name, str) or not name:
            errors.append("manifest screen without name")
            continue
        if not isinstance(s.get("state"), str) or not s["state"]:
            errors.append(f"{name}: missing state")
        else:
            states[s["state"]] = states.get(s["state"], 0) + 1
        b64_rel = s.get("stored_as")
        sha_rel = s.get("sha256_file")
        if not b64_rel or not sha_rel:
            errors.append(f"{name}: stored_as/sha256_file missing")
            continue
        b64_path, sha_path = root / b64_rel, root / sha_rel
        if not b64_path.is_file():
            errors.append(f"{name}: missing {b64_rel}")
            continue
        data, b64_errs = decode_b64_png(b64_path)
        for e in b64_errs:
            errors.append(f"{name}: {b64_rel}: {e}")
        if not data:
            continue
        digest = sha256_bytes(data)
        item.update({"png_sha256": digest, "png_bytes": len(data)})
        if digest != s.get("sha256"):
            errors.append(f"{name}: PNG sha256 != manifest.sha256")
        if len(data) != s.get("bytes"):
            errors.append(f"{name}: PNG bytes {len(data)} != manifest.bytes {s.get('bytes')}")
        if len(data) > MAX_PNG_BYTES:
            errors.append(f"{name}: PNG {len(data)} B exceeds 1 MiB")
        ts = trace_by_tag.get(tag)
        if ts is None:
            errors.append(f"{name}: no trace screenshot record with tag {tag!r}")
        else:
            if ts.get("png_sha256") != digest:
                errors.append(f"{name}: trace png_sha256 mismatch")
            if ts.get("png_bytes") != len(data):
                errors.append(f"{name}: trace png_bytes mismatch")
            if ts.get("width") != s.get("width") or ts.get("height") != s.get("height"):
                errors.append(f"{name}: trace dimensions mismatch manifest")
        if not sha_path.is_file():
            errors.append(f"{name}: missing sidecar {sha_rel}")
        else:
            parts = sha_path.read_text(encoding="ascii").split()
            if len(parts) != 2 or parts[0] != digest or parts[1] != Path(s.get("file", "")).name:
                errors.append(f"{name}: .sha256 sidecar mismatch")
        try:
            dec = decode_png(data)
        except PngError as exc:
            errors.append(f"{name}: invalid PNG: {exc}")
            continue
        w, h, rgb = dec["width"], dec["height"], dec["rgb"]
        if [w, h] != [s.get("width"), s.get("height")]:
            errors.append(f"{name}: decoded dims {w}x{h} != manifest {s.get('width')}x{s.get('height')}")
        psha = pixel_sha256(w, h, rgb)
        item["pixel_sha256"] = psha
        if psha != s.get("pixel_sha256"):
            errors.append(f"{name}: pixel_sha256 != manifest")
        if psha in pixel_digests:
            errors.append(f"{name}: duplicate pixels with {pixel_digests[psha]}")
        pixel_digests[psha] = name
        stats = rgb_stats(rgb, w, h)
        item["stats"] = stats
        if ts is not None:
            ts_stats = ts.get("stats", {})
            for k in ("mean_luma", "std_luma", "lit_ratio"):
                if abs(float(ts_stats.get(k, -999)) - float(stats[k])) > (0.001 if k == "lit_ratio" else 0.02):
                    errors.append(f"{name}: recomputed {k} {stats[k]} != trace {ts_stats.get(k)}")
            sig = rgb_sig16x9(rgb, w, h)
            ts_sig = ts.get("sig")
            if not isinstance(ts_sig, list) or len(ts_sig) != 144:
                errors.append(f"{name}: trace sig missing/wrong length")
            else:
                worst = max(abs(a - b) for a, b in zip(sig, [float(v) for v in ts_sig]))
                if worst > 0.05:
                    errors.append(f"{name}: recomputed 16x9 luma sig differs from trace by {worst:.3f}")
        total_bytes += len(data)
        max_bytes = max(max_bytes, len(data))
        item["ok"] = len(errors) == err_before

    distinct_states = sum(1 for v in states.values() if v >= 1)
    if len(screens) < min_screens:
        errors.append(f"only {len(screens)} screens < min {min_screens}")
    if distinct_states < min_screens:
        errors.append(f"only {distinct_states} distinct states < min {min_screens}")
    if len(pixel_digests) < min_screens:
        errors.append(f"only {len(pixel_digests)} distinct pixel frames < min {min_screens}")
    if total_bytes != manifest.get("total_png_bytes"):
        errors.append("manifest.total_png_bytes mismatch")
    if max_bytes != manifest.get("max_png_bytes_seen"):
        errors.append("manifest.max_png_bytes_seen mismatch")

    report["summary"] = {
        "ok": not errors, "screens": len(screens), "distinct_states": distinct_states,
        "distinct_pixel_frames": len(pixel_digests), "total_png_bytes": total_bytes,
        "max_png_bytes": max_bytes, "trace_records": len(events), "trace_types": types,
        "input_records": len(inputs), "input_modes": modes, "input_actions": actions,
        "wait_done_ops": wait_ops, "states": states, "warnings": warnings,
    }
    report["ok"] = not errors
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Verify the agent-19 p49 capture bundle")
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--min-screens", type=int, default=6)
    ap.add_argument("--expected-exe-sha256", default=DEFAULT_EXE_SHA256)
    ap.add_argument("--json-out")
    a = ap.parse_args(argv)
    rep = verify_bundle(a.bundle, min_screens=a.min_screens,
                        expected_exe_sha256=a.expected_exe_sha256.lower())
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": rep["ok"], "summary": rep["summary"], "errors": rep["errors"]},
                     indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
