#!/usr/bin/env python3
"""Independent auditor for p49 original-runtime capture evidence.

Written by agent-42 (HELPER on p49) as a second, independent implementation
of the evidence checks, deliberately sharing NO code with the owner's
decode_evidence.py / validate_evidence.py / pngpack.py / make_sig.py. It is
used to cross-check published capture bundles (`analysis/rev/captures/p49/*`)
and to compare two bundles/runs screen-by-screen (cross-VM reproducibility).

Pure Python stdlib (zlib/struct/base64/json/hashlib); no third-party modules.

Subcommands
-----------
  audit <bundle-or-run> [--json OUT] [--expect-exe-sha256 HEX]
      Verify a published bundle (`manifest.json` + `*.png.b64` + `*.sha256` +
      `trace.jsonl` + `result.json` + `scenario.dsl` + `pre_run.json`) or a raw
      run directory (`screens/*.png` + `trace.jsonl` + `result.json`).
      Checks: independent PNG decode -> width/height/bytes/sha256/canonical
      RGB pixel digest, 1 MiB cap, distinct pixel digests, trace schema/seq/
      time monotonicity, fresh `launch` (no `attach`) with the expected exe
      SHA-256 and WARP args, WARP software-rendering flags, input/sync counts,
      every trace screenshot resolves to a decoded image (and omitted-screen
      ledger for partial bundles), manifest/result/scenario/trace hashes.

  compare <A> <B> [--json OUT] [--max-mad 2.0] [--min-match-pct 100]
      Match screens by name between two bundles/runs and compute per-screen
      exact-RGB equality, changed-pixel ratio, mean/max channel diff, channel
      counts above 8/24, and the 16x9 luma-grid MAD used by the capture
      signatures. Exit 1 if any name is missing or a screen exceeds --max-mad.

  labels <bundle-or-run> --sigs DIR [--map name=sig,...] [--map-file JSON]
         [--max-mad 8.0] [--ref-shot NAME] [--json OUT]
      Semantic label check: recompute each stored screenshot's 16x9 luma-grid
      signature from the decoded pixels and compare it with the expected
      signature for that shot name (explicit map, or auto by stripping the
      leading `NN_` prefix). Catches desynchronised scripts whose screenshots
      carry the right names but show the wrong screen (e.g. a stuck drink
      selection screen labelled `36_level_result`). Also reports the
      best-matching signature for every shot. With --ref-shot NAME it adds
      `mad_vs_ref` (MAD of each shot's signature against that shot in the
      same bundle), which quantifies how many "different" shots are actually
      the same stuck screen.

Nothing here modifies the inputs. Exit code 0 = pass, 1 = findings, 2 = usage.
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

MAX_PNG_BYTES = 1024 * 1024
TRACE_SCHEMA = "dg.original.capture.v1"
MANIFEST_SCHEMA = "dg.original.capture.manifest.v2"
EXPECTED_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
WARP_FLAGS = ("-d3d11", "-AllowSoftwareRendering")
GRID_W, GRID_H = 16, 9


# ---------------------------------------------------------------------------
# PNG decoding (independent, 8-bit non-interlaced gray/RGB/gray+A/RGBA)
# ---------------------------------------------------------------------------
def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png(data: bytes) -> dict:
    """Decode an 8-bit non-interlaced PNG to canonical RGB bytes."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG (bad signature)")
    pos = 8
    ihdr = None
    idat = bytearray()
    seen_iend = False
    chunks = []
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        crc = data[pos + 8 + length:pos + 12 + length]
        if len(body) != length or len(crc) != 4:
            raise ValueError(f"truncated PNG chunk {ctype!r}")
        want = zlib.crc32(ctype + body) & 0xFFFFFFFF
        (got,) = struct.unpack(">I", crc)
        if got != want:
            raise ValueError(f"bad CRC on chunk {ctype!r}")
        chunks.append(ctype.decode("ascii", "replace"))
        if ctype == b"IHDR":
            w, h, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
            ihdr = {"width": w, "height": h, "bit_depth": depth, "color_type": color,
                    "compression": comp, "filter": filt, "interlace": interlace}
        elif ctype == b"IDAT":
            idat += body
        elif ctype == b"IEND":
            seen_iend = True
            break
        pos += 12 + length
    if ihdr is None or not seen_iend:
        raise ValueError("missing IHDR/IEND")
    if ihdr["compression"] != 0 or ihdr["filter"] != 0 or ihdr["interlace"] != 0:
        raise ValueError(f"unsupported PNG options: {ihdr}")
    w, h, depth, color = ihdr["width"], ihdr["height"], ihdr["bit_depth"], ihdr["color_type"]
    if depth != 8 or color not in (0, 2, 4, 6):
        raise ValueError(f"unsupported PNG format depth={depth} color={color}")
    ch = {0: 1, 2: 3, 4: 2, 6: 4}[color]
    bpp = ch
    stride = w * bpp
    raw = zlib.decompress(bytes(idat))
    if len(raw) != h * (stride + 1):
        raise ValueError(f"decompressed size {len(raw)} != expected {h * (stride + 1)}")
    out = bytearray(h * stride)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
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
        elif ft == 4:  # Paeth
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 0xFF
        else:
            raise ValueError(f"bad PNG filter type {ft} on row {y}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    pixels = bytes(out)
    if ch == 3:
        rgb = pixels
    elif ch == 4:
        rgb = bytearray(w * h * 3)
        rgb[0::3] = pixels[0::4]
        rgb[1::3] = pixels[1::4]
        rgb[2::3] = pixels[2::4]
        rgb = bytes(rgb)
    elif ch == 1:
        rgb = bytes(b for g in pixels for b in (g, g, g))
    else:  # gray+alpha
        rgb = bytes(b for i in range(0, len(pixels), 2) for b in (pixels[i],) * 3)
    return {"width": w, "height": h, "channels": ch, "rgb": rgb, "ihdr": ihdr}


def canonical_pixel_sha256(width: int, height: int, rgb: bytes) -> str:
    """Canonical RGB digest; same definition as the p49 manifest field."""
    hsh = hashlib.sha256()
    hsh.update(f"{width}x{height}:rgb8\n".encode("ascii"))
    hsh.update(rgb)
    return hsh.hexdigest()


def luma_grid(rgb: bytes, w: int, h: int) -> list:
    """16x9 grid of exact per-cell mean luma (0-255, 3 decimals)."""
    vals = []
    for gy in range(GRID_H):
        y0, y1 = gy * h // GRID_H, (gy + 1) * h // GRID_H
        for gx in range(GRID_W):
            x0, x1 = gx * w // GRID_W, (gx + 1) * w // GRID_W
            sr = sg = sb = 0
            n = 0
            for y in range(y0, y1):
                row = rgb[y * w * 3:(y + 1) * w * 3]
                seg = row[x0 * 3:x1 * 3]
                sr += sum(seg[0::3])
                sg += sum(seg[1::3])
                sb += sum(seg[2::3])
                n += x1 - x0
            vals.append(round((299 * sr + 587 * sg + 114 * sb) / (1000.0 * n), 3) if n else 0.0)
    return vals


def frame_stats(rgb: bytes, w: int, h: int) -> dict:
    """Full-frame statistics (independent of the worker's sampled metric)."""
    n = w * h
    sr = sum(rgb[0::3])
    sg = sum(rgb[1::3])
    sb = sum(rgb[2::3])
    mean_luma = (299 * sr + 587 * sg + 114 * sb) / (1000.0 * n)
    nonblack = 0
    for i in range(0, len(rgb), 3):
        if rgb[i] > 8 or rgb[i + 1] > 8 or rgb[i + 2] > 8:
            nonblack += 1
    return {"mean_luma": round(mean_luma, 4), "nonblack_pct": round(100.0 * nonblack / n, 4)}


def worker_frame_metrics(rgb: bytes, w: int, h: int) -> dict:
    """Recompute the worker trace metrics from decoded pixels.

    The trace screenshot record stores mean_luma / nonblack_pct / color_classes
    computed by the capture worker with a stride-4 sample, Rec.601 luma and
    4-bit-per-channel colour buckets. Recomputing them from the decoded PNG is
    an independent check that the stored image is the exact frame recorded in
    the trace (not a swapped/stale screenshot).
    """
    total = 0.0
    n = 0
    nonblack = 0
    colors = set()
    for y in range(0, h, 4):
        base = y * w * 3
        for x in range(0, w, 4):
            i = base + x * 3
            r, g, b = rgb[i], rgb[i + 1], rgb[i + 2]
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            total += luma
            n += 1
            if luma > 12.0:
                nonblack += 1
            colors.add(((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4))
    return {"trace_mean_luma": round(total / n, 4) if n else 0.0,
            "trace_nonblack_pct": round(100.0 * nonblack / n, 4) if n else 0.0,
            "trace_color_classes": len(colors)}


# ---------------------------------------------------------------------------
# Loading bundles / raw runs
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_source(path: Path) -> dict:
    """Load a published bundle or a raw run dir into a uniform structure."""
    path = path.resolve()
    manifest_path = path / "manifest.json"
    if manifest_path.exists():
        kind = "bundle"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        kind = "run"
        manifest = None
    trace_path = path / "trace.jsonl"
    events = []
    if trace_path.exists():
        for i, line in enumerate(trace_path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                try:
                    events.append(json.loads(line))
                except Exception as e:
                    events.append({"__parse_error__": f"line {i}: {e}"})
    screens = {}
    errors = []
    if kind == "bundle":
        for s in manifest.get("screens", []):
            name = s["name"]
            b64_path = path / s["stored_as"]
            try:
                b64_text = "".join(b64_path.read_text(encoding="ascii").split())
                png = base64.b64decode(b64_text, validate=True)
            except Exception as e:
                errors.append(f"{name}: cannot decode {b64_path.name}: {e}")
                continue
            try:
                dec = decode_png(png)
            except Exception as e:
                errors.append(f"{name}: PNG decode failed: {e}")
                continue
            screens[name] = {
                "png": png,
                "png_bytes": len(png),
                "png_sha256": hashlib.sha256(png).hexdigest(),
                "width": dec["width"], "height": dec["height"],
                "rgb": dec["rgb"],
                "pixel_sha256": canonical_pixel_sha256(dec["width"], dec["height"], dec["rgb"]),
            }
    else:
        for png_path in sorted((path / "screens").glob("*.png")):
            png = png_path.read_bytes()
            try:
                dec = decode_png(png)
            except Exception as e:
                errors.append(f"{png_path.stem}: PNG decode failed: {e}")
                continue
            screens[png_path.stem] = {
                "png": png, "png_bytes": len(png), "png_sha256": hashlib.sha256(png).hexdigest(),
                "width": dec["width"], "height": dec["height"], "rgb": dec["rgb"],
                "pixel_sha256": canonical_pixel_sha256(dec["width"], dec["height"], dec["rgb"]),
            }
    return {"path": path, "kind": kind, "manifest": manifest, "events": events,
            "screens": screens, "errors": errors}


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------
def audit(path: Path, expect_exe: str = EXPECTED_EXE_SHA) -> tuple[int, dict]:
    src = load_source(path)
    errors = list(src["errors"])
    warnings = []
    events = src["events"]
    manifest = src["manifest"]
    kind = src["kind"]
    screens = src["screens"]

    # --- trace integrity ---
    parse_errors = [e["__parse_error__"] for e in events if "__parse_error__" in e]
    errors.extend(parse_errors)
    bad_schema = [e.get("seq") for e in events if "event" in e and e.get("schema") != TRACE_SCHEMA]
    if bad_schema:
        errors.append(f"{len(bad_schema)} trace events with schema != {TRACE_SCHEMA}")
    seqs = [e.get("seq") for e in events if "seq" in e]
    if seqs != list(range(1, len(seqs) + 1)):
        errors.append("trace seq is not contiguous 1..N")
    times = [e.get("t_ms") for e in events if isinstance(e.get("t_ms"), (int, float))]
    if any(b < a for a, b in zip(times, times[1:])):
        errors.append("trace t_ms is not monotonic")

    type_counts = {}
    for e in events:
        t = e.get("event", "?")
        type_counts[t] = type_counts.get(t, 0) + 1
    launches = [e for e in events if e.get("event") == "launch"]
    attaches = [e for e in events if e.get("event") == "attach"]
    envs = [e for e in events if e.get("event") == "env"]
    if len(launches) != 1:
        errors.append(f"expected exactly 1 launch event, got {len(launches)}")
    if attaches:
        errors.append("attach event present (expected fresh launch only)")
    launch = launches[0] if launches else {}
    launch_sha = launch.get("exe_sha256", "")
    if launch_sha != expect_exe:
        errors.append(f"launch exe_sha256 {launch_sha!r} != expected {expect_exe}")
    if envs and envs[0].get("exe_sha256") not in ("", expect_exe):
        errors.append(f"env exe_sha256 {envs[0].get('exe_sha256')!r} != expected")
        if launch_sha and envs[0].get("exe_sha256") != launch_sha:
            errors.append("env/launch exe_sha256 differ")
    args = launch.get("args", "")
    for flag in WARP_FLAGS:
        if flag not in args:
            errors.append(f"launch args lack {flag}: {args!r}")
    if "-windowed" not in args:
        warnings.append(f"launch args lack -windowed: {args!r}")

    # --- inputs / syncs ---
    input_events = [e for e in events if e.get("event") in ("click", "key", "hover")]
    input_kinds = {k: sum(1 for e in input_events if e.get("event") == k) for k in ("click", "key", "hover")}
    sync_names = ("wait_screen", "wait_not_screen", "wait_screen_any", "wait_color",
                  "wait_nonblack", "wait_stable")
    syncs = [e for e in events if e.get("event") in sync_names and e.get("ok") is not False]
    syncs += [e for e in events if e.get("event") in ("advance_screen", "click_screen", "click_not_screen")
              and e.get("ok") is True]
    failed_syncs = [e for e in events
                    if e.get("event") in sync_names + ("advance_screen", "click_screen", "click_not_screen")
                    and e.get("ok") is False]
    markers = [e.get("text") for e in events if e.get("event") == "marker"]

    # --- screenshots vs trace ---
    trace_shots = {}
    for e in events:
        if e.get("event") == "screenshot":
            name = e.get("name")
            if name in trace_shots:
                errors.append(f"duplicate screenshot name in trace: {name}")
            trace_shots[name] = e
    manifest_by_name = {}
    if manifest is not None:
        manifest_by_name = {s.get("name"): s for s in manifest.get("screens", [])}
    screen_rows = []
    for name, sc in screens.items():
        row = {
            "name": name, "width": sc["width"], "height": sc["height"],
            "png_bytes": sc["png_bytes"], "png_sha256": sc["png_sha256"],
            "pixel_sha256": sc["pixel_sha256"],
        }
        stats = frame_stats(sc["rgb"], sc["width"], sc["height"])
        row.update(stats)
        if sc["png_bytes"] > MAX_PNG_BYTES:
            if kind == "bundle":
                errors.append(f"{name}: {sc['png_bytes']} bytes exceeds 1 MiB")
            else:
                warnings.append(f"{name}: raw PNG {sc['png_bytes']} bytes > 1 MiB (publish must losslessly repack)")
        te = trace_shots.get(name)
        if te is None:
            errors.append(f"{name}: no matching screenshot event in trace")
        else:
            ms = manifest_by_name.get(name)
            repacked = bool(ms and ms.get("lossless_repack"))
            exp_sha = ms.get("raw_sha256") if repacked else sc["png_sha256"]
            exp_bytes = int(ms.get("raw_bytes", -1)) if repacked else sc["png_bytes"]
            if repacked:
                row["lossless_repack"] = True
                row["raw_bytes"] = exp_bytes
            if te.get("sha256") != exp_sha:
                errors.append(f"{name}: trace sha256 {te.get('sha256')} != expected {'raw ' if repacked else ''}sha256 {exp_sha}")
            if int(te.get("bytes", -1)) != exp_bytes:
                errors.append(f"{name}: trace bytes {te.get('bytes')} != expected {'raw ' if repacked else ''}bytes {exp_bytes}")
            if te.get("width") != sc["width"] or te.get("height") != sc["height"]:
                errors.append(f"{name}: trace dimensions != decoded PNG dimensions")
            row["trace_t_ms"] = te.get("t_ms")
            wm = worker_frame_metrics(sc["rgb"], sc["width"], sc["height"])
            row.update(wm)
            for field in ("trace_mean_luma", "trace_nonblack_pct"):
                if field in te and abs(float(te[field]) - wm[field]) > 0.0015:
                    errors.append(f"{name}: {field} {te[field]} != recomputed {wm[field]}")
            if "color_classes" in te and int(te["color_classes"]) != wm["trace_color_classes"]:
                errors.append(f"{name}: trace color_classes {te['color_classes']} != recomputed {wm['trace_color_classes']}")
        screen_rows.append(row)

    for name in trace_shots:
        if name not in screens and not (manifest and manifest.get("partial")):
            errors.append(f"trace screenshot {name} missing from stored screens")

    digests = [r["pixel_sha256"] for r in screen_rows]
    if len(set(digests)) != len(digests):
        errors.append("duplicate pixel digests among screens (not distinct frames)")

    # --- manifest cross-checks ---
    result = None
    omitted = []
    if kind == "bundle":
        if manifest.get("schema") != MANIFEST_SCHEMA:
            errors.append(f"unexpected manifest schema {manifest.get('schema')!r}")
        result = manifest.get("result")
        # stored sha256 sidecar
        for s in manifest.get("screens", []):
            name = s["name"]
            sidecar = src["path"] / (s["png"] + ".sha256")
            if not sidecar.exists():
                errors.append(f"{name}: missing sidecar {sidecar.name}")
            else:
                txt = sidecar.read_text(encoding="ascii").strip()
                parts = txt.split()
                if not parts or parts[0] != s.get("sha256"):
                    errors.append(f"{name}: sidecar digest mismatch")
                elif len(parts) < 2 or parts[1] != s.get("png"):
                    errors.append(f"{name}: sidecar filename mismatch")
            sc = screens.get(name)
            if sc is None:
                continue
            if sc["png_sha256"] != s.get("sha256"):
                errors.append(f"{name}: manifest sha256 mismatch")
            if int(s.get("bytes", -1)) != sc["png_bytes"]:
                errors.append(f"{name}: manifest bytes {s.get('bytes')} != decoded {sc['png_bytes']}")
            if sc["pixel_sha256"] != s.get("pixel_sha256"):
                errors.append(f"{name}: manifest pixel_sha256 mismatch")
            if int(s.get("width", -1)) != sc["width"] or int(s.get("height", -1)) != sc["height"]:
                errors.append(f"{name}: manifest dimensions mismatch")
            te = trace_shots.get(name)
            if s.get("lossless_repack"):
                if te and int(s.get("raw_bytes", -1)) != int(te.get("bytes", -2)):
                    errors.append(f"{name}: repack raw_bytes != trace bytes")
                if te and s.get("raw_sha256") != te.get("sha256"):
                    errors.append(f"{name}: repack raw_sha256 != trace sha256")
            else:
                if s.get("raw_sha256") != s.get("sha256") or s.get("raw_bytes") != s.get("bytes"):
                    errors.append(f"{name}: non-repack raw fields differ from stored fields")
                if te and s.get("raw_sha256") != te.get("sha256"):
                    errors.append(f"{name}: raw_sha256 != trace sha256")
        # trace/scenario/pre_run file hashes
        tp = src["path"] / "trace.jsonl"
        if tp.exists() and manifest.get("trace_sha256") != sha256_file(tp):
            errors.append("manifest trace_sha256 != trace.jsonl")
        sp = src["path"] / "scenario.dsl"
        if sp.exists() and manifest.get("scenario_sha256") != sha256_file(sp):
            errors.append("manifest scenario_sha256 != scenario.dsl")
        if sp.exists() and manifest.get("scenario") != sp.read_text(encoding="utf-8"):
            errors.append("manifest.scenario text != scenario.dsl")
        pp = src["path"] / "pre_run.json"
        if pp.exists() and manifest.get("pre_run_sha256") != sha256_file(pp):
            errors.append("manifest pre_run_sha256 != pre_run.json")
        rp = src["path"] / "result.json"
        if rp.exists():
            rfile = json.loads(rp.read_text(encoding="utf-8"))
            if rfile != result:
                errors.append("result.json != manifest.result")
            if rfile.get("schema") != "dg.original.capture.result.v1":
                errors.append(f"unexpected result schema {rfile.get('schema')!r}")
        else:
            errors.append("missing result.json")
        # partial / omitted ledger
        run_total = manifest.get("run_screens_total")
        omitted = manifest.get("omitted_screens", [])
        if manifest.get("partial"):
            if run_total != len(screen_rows) + len(omitted):
                errors.append(f"run_screens_total {run_total} != stored {len(screen_rows)} + omitted {len(omitted)}")
        else:
            if omitted:
                errors.append("non-partial bundle carries omitted_screens")
            if run_total != len(screen_rows):
                errors.append(f"run_screens_total {run_total} != stored screens {len(screen_rows)}")
        for o in omitted:
            te = trace_shots.get(o.get("name"))
            if te is None:
                errors.append(f"omitted screen {o.get('name')} not in trace")
            elif te.get("sha256") != o.get("sha256") or int(te.get("bytes", -1)) != int(o.get("bytes", -2)):
                errors.append(f"omitted screen {o.get('name')} ledger != trace record")
    else:
        rp = src["path"] / "result.json"
        if rp.exists():
            result = json.loads(rp.read_text(encoding="utf-8"))
        else:
            errors.append("missing result.json")
    if not isinstance(result, dict):
        errors.append("missing result object")
        result = {}
    if result.get("status") != "ok":
        errors.append(f"result.status={result.get('status')!r}")
    if result.get("failures", 0):
        errors.append(f"result.failures={result.get('failures')}")
    if result.get("attach"):
        errors.append("result.attach=true (not a fresh launch)")
    rsh = result.get("screens")
    if rsh is not None and rsh != list(trace_shots.keys()):
        errors.append("result.screens order/content != trace screenshot order")
    rargs = result.get("launch_args", "")
    for flag in WARP_FLAGS:
        if flag not in rargs:
            errors.append(f"result.launch_args lack {flag}: {rargs!r}")

    n_screens = len(screen_rows)
    if input_events.__len__() < max(5, n_screens // 2):
        errors.append(f"too few input events ({len(input_events)} for {n_screens} screens)")
    if len(syncs) < 2:
        errors.append(f"too few screen syncs ({len(syncs)})")
    if n_screens == 0:
        errors.append("no screens decoded")

    report = {
        "schema": "dgps4.p49.independent_audit/1",
        "path": str(src["path"]),
        "kind": kind,
        "expected_exe_sha256": expect_exe,
        "screens": n_screens,
        "distinct_pixel_digests": len(set(digests)),
        "omitted_screens": len(omitted),
        "run_screens_total": manifest.get("run_screens_total") if manifest else n_screens,
        "max_png_bytes": max([r["png_bytes"] for r in screen_rows], default=0),
        "total_png_bytes": sum(r["png_bytes"] for r in screen_rows),
        "trace": {
            "events": len(events),
            "types": type_counts,
            "launch_count": len(launches),
            "attach_count": len(attaches),
            "exe_sha256": launch_sha,
            "launch_args": args,
            "inputs": {"total": len(input_events), **input_kinds},
            "syncs_ok": len(syncs),
            "syncs_failed": len(failed_syncs),
            "markers": markers,
        },
        "screen_rows": screen_rows,
        "warnings": warnings,
        "errors": errors,
        "ok": not errors,
    }
    return (0 if not errors else 1), report


# ---------------------------------------------------------------------------
# compare
# ---------------------------------------------------------------------------
def compare_screen(a: dict, b: dict) -> dict:
    w, h = a["width"], a["height"]
    row = {"same_dimensions": (a["width"], a["height"]) == (b["width"], b["height"]),
           "pixel_sha256_a": a["pixel_sha256"], "pixel_sha256_b": b["pixel_sha256"]}
    if not row["same_dimensions"]:
        row["error"] = "dimension mismatch"
        return row
    ra, rb = a["rgb"], b["rgb"]
    row["exact_rgb_equal"] = ra == rb
    ga = luma_grid(ra, w, h)
    gb = luma_grid(rb, w, h)
    row["luma_grid_mad"] = round(sum(abs(x - y) for x, y in zip(ga, gb)) / len(ga), 4)
    row["luma_grid_max_cell_diff"] = round(max(abs(x - y) for x, y in zip(ga, gb)), 3)
    npx = w * h
    changed_px = 0
    diff_bytes = 0
    sum_abs = 0
    max_abs = 0
    gt8 = 0
    gt24 = 0
    if ra == rb:
        pass
    else:
        for i in range(0, len(ra), 3):
            dr = ra[i] - rb[i]
            if dr < 0:
                dr = -dr
            dg = ra[i + 1] - rb[i + 1]
            if dg < 0:
                dg = -dg
            db = ra[i + 2] - rb[i + 2]
            if db < 0:
                db = -db
            if dr or dg or db:
                changed_px += 1
                if dr:
                    diff_bytes += 1
                if dg:
                    diff_bytes += 1
                if db:
                    diff_bytes += 1
                if dr > max_abs:
                    max_abs = dr
                if dg > max_abs:
                    max_abs = dg
                if db > max_abs:
                    max_abs = db
                sum_abs += dr + dg + db
                for d in (dr, dg, db):
                    if d > 8:
                        gt8 += 1
                    if d > 24:
                        gt24 += 1
    row.update({
        "changed_pixels": changed_px,
        "changed_pixel_pct": round(100.0 * changed_px / npx, 4),
        "diff_bytes": diff_bytes,
        "mean_abs_channel_diff": round(sum_abs / (npx * 3.0), 5),
        "max_abs_channel_diff": max_abs,
        "channel_diff_gt8": gt8,
        "channel_diff_gt24": gt24,
        "mean_luma_a": frame_stats(ra, w, h)["mean_luma"],
        "mean_luma_b": frame_stats(rb, w, h)["mean_luma"],
    })
    return row


def compare(path_a: Path, path_b: Path, max_mad: float = 2.0,
            min_match_pct: float = 100.0) -> tuple[int, dict]:
    a = load_source(path_a)
    b = load_source(path_b)
    errors = list(a["errors"]) + list(b["errors"])
    names_a, names_b = set(a["screens"]), set(b["screens"])
    # Compare intersection; for partial bundles only common names are expected.
    only_a = sorted(names_a - names_b)
    only_b = sorted(names_b - names_a)
    if a["kind"] == "bundle" and a["manifest"].get("partial") and only_b:
        errors.append(f"B-only screens not in partial bundle A: {only_b}")
    if b["kind"] == "bundle" and b["manifest"].get("partial") and only_a:
        errors.append(f"A-only screens not in partial bundle B: {only_a}")
    rows = []
    for name in sorted(names_a & names_b):
        r = compare_screen(a["screens"][name], b["screens"][name])
        r["name"] = name
        if "error" in r:
            errors.append(f"{name}: {r['error']}")
        else:
            if r["luma_grid_mad"] > max_mad:
                errors.append(f"{name}: luma MAD {r['luma_grid_mad']} > {max_mad}")
            if min_match_pct < 100.0 and r["changed_pixel_pct"] > (100.0 - min_match_pct):
                errors.append(f"{name}: changed pixels {r['changed_pixel_pct']}% exceeds {100.0 - min_match_pct:.3f}%")
        rows.append(r)
    if not rows:
        errors.append("no common screens to compare")
    mads = [r["luma_grid_mad"] for r in rows if "luma_grid_mad" in r]
    report = {
        "schema": "dgps4.p49.cross_capture_compare/1",
        "a": {"path": str(a["path"]), "kind": a["kind"], "screens": len(names_a)},
        "b": {"path": str(b["path"]), "kind": b["kind"], "screens": len(names_b)},
        "thresholds": {"max_luma_mad": max_mad, "require_pixel_match_pct": min_match_pct},
        "common_screens": len(rows),
        "only_in_a": only_a,
        "only_in_b": only_b,
        "exact_rgb_equal_screens": sum(1 for r in rows if r.get("exact_rgb_equal")),
        "max_luma_mad": max(mads) if mads else None,
        "mean_luma_mad": round(sum(mads) / len(mads), 4) if mads else None,
        "rows": rows,
        "errors": errors,
        "ok": not errors,
    }
    return (0 if not errors else 1), report


# ---------------------------------------------------------------------------
# labels (semantic signature check)
# ---------------------------------------------------------------------------
def sig_grid(rgb: bytes, w: int, h: int) -> list:
    """16x9 luma grid with the capture worker's signature formula: per-cell
    mean of full-pixel Rec.601 luma, rounded to int (same format as .sig)."""
    out = []
    for gy in range(GRID_H):
        y0, y1 = gy * h // GRID_H, (gy + 1) * h // GRID_H
        for gx in range(GRID_W):
            x0, x1 = gx * w // GRID_W, (gx + 1) * w // GRID_W
            sr = sg = sb = 0
            n = 0
            for y in range(y0, y1):
                row = rgb[y * w * 3:(y + 1) * w * 3]
                seg = row[x0 * 3:x1 * 3]
                sr += sum(seg[0::3])
                sg += sum(seg[1::3])
                sb += sum(seg[2::3])
                n += x1 - x0
            out.append(int(round((0.299 * sr + 0.587 * sg + 0.114 * sb) / n)) if n else 0)
    return out


def load_sig(path: Path) -> list:
    nums = [int(x) for x in path.read_text(encoding="ascii").split()]
    if len(nums) < 2 or nums[0] != GRID_W or nums[1] != GRID_H:
        raise ValueError(f"{path.name}: expected '{GRID_W} {GRID_H}' header")
    vals = nums[2:2 + GRID_W * GRID_H]
    if len(vals) != GRID_W * GRID_H:
        raise ValueError(f"{path.name}: expected {GRID_W * GRID_H} values, got {len(vals)}")
    return vals


def _mad(a: list, b: list) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def labels(path: Path, sig_dir: Path, mapping: dict, max_mad: float,
           ref_shot: str = "") -> tuple[int, dict]:
    import re
    src = load_source(path)
    errors = list(src["errors"])
    sigs = {}
    for p in sorted(sig_dir.glob("*.sig")):
        try:
            sigs[p.stem] = load_sig(p)
        except Exception as e:
            errors.append(str(e))
    shot_sigs = {}
    for name, sc in src["screens"].items():
        shot_sigs[name] = sig_grid(sc["rgb"], sc["width"], sc["height"])
    ref_sig = None
    if ref_shot:
        if ref_shot in shot_sigs:
            ref_sig = shot_sigs[ref_shot]
        else:
            errors.append(f"--ref-shot {ref_shot!r} not among screens")
    rows = []
    checked = passed = unlabeled = 0
    for name in sorted(src["screens"]):
        shot_sig = shot_sigs[name]
        best_name, best_mad = None, None
        for sn, sv in sigs.items():
            m = _mad(shot_sig, sv)
            if best_mad is None or m < best_mad:
                best_name, best_mad = sn, m
        expected = mapping.get(name)
        if expected is None:
            auto = re.sub(r"^\d+_", "", name)
            if auto in sigs:
                expected = auto
        row = {"name": name, "expected_sig": expected,
               "best_sig": best_name, "best_mad": round(best_mad, 3) if best_mad is not None else None}
        if ref_sig is not None:
            row["mad_vs_ref"] = round(_mad(shot_sig, ref_sig), 3)
        if expected is None or expected not in sigs:
            unlabeled += 1
            row["status"] = "no_sig_mapping"
        else:
            checked += 1
            m = _mad(shot_sig, sigs[expected])
            row["expected_mad"] = round(m, 3)
            if m <= max_mad:
                passed += 1
                row["status"] = "ok"
            else:
                row["status"] = "mismatch"
                errors.append(f"{name}: shot does not match expected sig {expected} (MAD {m:.2f} > {max_mad})")
        rows.append(row)
    report = {
        "schema": "dgps4.p49.label_check/1",
        "path": str(src["path"]),
        "sig_dir": str(sig_dir),
        "max_mad": max_mad,
        "ref_shot": ref_shot or None,
        "screens": len(rows),
        "labels_checked": checked,
        "labels_ok": passed,
        "labels_failed": checked - passed,
        "unmapped": unlabeled,
        "rows": rows,
        "errors": errors,
        "ok": not errors,
    }
    return (0 if not errors else 1), report


def print_labels(rep: dict) -> None:
    print(f"[labels] {rep['path']}: screens={rep['screens']} checked={rep['labels_checked']} "
          f"ok={rep['labels_ok']} failed={rep['labels_failed']} unmapped={rep['unmapped']} "
          f"errors={len(rep['errors'])} (max_mad={rep['max_mad']})")
    for r in rep["rows"]:
        ref = f" vsRef={r['mad_vs_ref']:6.2f}" if "mad_vs_ref" in r else ""
        if r["status"] == "ok":
            print(f"  OK    {r['name']:28s} -> {r['expected_sig']:22s} mad={r['expected_mad']:6.2f}{ref} "
                  f"(best {r['best_sig']}:{r['best_mad']})")
        elif r["status"] == "mismatch":
            print(f"  FAIL  {r['name']:28s} -> {r['expected_sig']:22s} mad={r['expected_mad']:6.2f}{ref} "
                  f"(best {r['best_sig']}:{r['best_mad']})")
        else:
            print(f"  skip  {r['name']:28s} no sig mapping{ref} (best {r['best_sig']}:{r['best_mad']})")
    for e in rep["errors"]:
        print(f"  ERROR {e}")
    print("[labels] " + ("OK" if rep["ok"] else "FAIL"))


def print_audit(rep: dict) -> None:
    print(f"[audit] {rep['path']} ({rep['kind']}): screens={rep['screens']} distinct={rep['distinct_pixel_digests']} "
          f"omitted={rep['omitted_screens']} trace_events={rep['trace']['events']} "
          f"inputs={rep['trace']['inputs']['total']} syncs={rep['trace']['syncs_ok']} "
          f"errors={len(rep['errors'])}")
    for r in rep["screen_rows"]:
        print(f"  {r['name']:28s} {r['width']}x{r['height']} {r['png_bytes']:7d} B "
              f"png={r['png_sha256'][:16]}... px={r['pixel_sha256'][:16]}... luma={r['mean_luma']}")
    for w in rep["warnings"]:
        print(f"  WARN {w}")
    for e in rep["errors"]:
        print(f"  ERROR {e}")
    print("[audit] " + ("OK" if rep["ok"] else "FAIL"))


def print_compare(rep: dict) -> None:
    print(f"[compare] common={rep['common_screens']} only_a={len(rep['only_in_a'])} only_b={len(rep['only_in_b'])} "
          f"max_mad={rep['max_luma_mad']} mean_mad={rep['mean_luma_mad']} "
          f"exact_equal={rep['exact_rgb_equal_screens']} errors={len(rep['errors'])}")
    for r in rep["rows"]:
        if "error" in r:
            print(f"  {r['name']:28s} ERROR {r['error']}")
            continue
        print(f"  {r['name']:28s} mad={r['luma_grid_mad']:7.3f} maxcell={r['luma_grid_max_cell_diff']:6.2f} "
              f"changed={r['changed_pixel_pct']:6.2f}% meanAbs={r['mean_abs_channel_diff']:6.3f} "
              f"max={r['max_abs_channel_diff']:3d} >8:{r['channel_diff_gt8']:6d} >24:{r['channel_diff_gt24']:5d} "
              f"exact={r['exact_rgb_equal']}")
    for e in rep["errors"]:
        print(f"  ERROR {e}")
    print("[compare] " + ("OK" if rep["ok"] else "FAIL"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audit")
    a.add_argument("path")
    a.add_argument("--json", default="")
    a.add_argument("--expect-exe-sha256", default=EXPECTED_EXE_SHA)
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--json", default="")
    c.add_argument("--max-mad", type=float, default=2.0)
    c.add_argument("--min-match-pct", type=float, default=100.0,
                   help="required percentage of pixels identical (default 100 skips this gate)")
    l = sub.add_parser("labels")
    l.add_argument("path")
    l.add_argument("--sigs", required=True, help="directory of *.sig files")
    l.add_argument("--map", default="", help="comma separated shot=sig pairs (overrides auto mapping)")
    l.add_argument("--map-file", default="", help="JSON object {shot: sig} (overrides auto mapping)")
    l.add_argument("--max-mad", type=float, default=8.0)
    l.add_argument("--ref-shot", default="", help="add mad_vs_ref against this shot name in the same bundle")
    l.add_argument("--json", default="")
    args = ap.parse_args(argv)
    if args.cmd == "audit":
        rc, rep = audit(Path(args.path), args.expect_exe_sha256)
        print_audit(rep)
    elif args.cmd == "compare":
        rc, rep = compare(Path(args.a), Path(args.b), args.max_mad, args.min_match_pct)
        print_compare(rep)
    else:
        mapping = {}
        if args.map_file:
            raw = json.loads(Path(args.map_file).read_text(encoding="utf-8"))
            mapping.update(raw.get("screens", raw) if isinstance(raw, dict) else {})
        for item in args.map.split(","):
            if item.strip():
                k, _, v = item.partition("=")
                mapping[k.strip()] = v.strip()
        rc, rep = labels(Path(args.path), Path(args.sigs), mapping, args.max_mad, args.ref_shot)
        print_labels(rep)
    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
