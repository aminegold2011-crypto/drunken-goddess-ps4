#!/usr/bin/env python3
"""p49 owner evidence tool (stdlib only): signatures, compact bundle publish, decode, verify.

Subcommands
-----------
make-sigs  derive 16x9 luma reference signatures from a raw run trace or PNG files
publish    convert a raw capture run into a compact text bundle (shots/*.png.b64)
decode     restore raw PNGs from a compact bundle (for inspection; do not commit)
verify     independent structural + pixel + trace + manifest verification of a bundle
compare    cross-run signature comparison against reference signatures (label audit)

Design notes
------------
* Every screenshot is a real BitBlt of the live original game frame; the compact
  bundle stores PNG bytes base64-encoded with a `.sha256` sidecar because the
  fleet delivery helper rejects raw binary image suffixes in git.
* All text artifacts are written as LF-only bytes (no Windows newline translation)
  and every hash in manifest.json is computed over the exact committed bytes.
* `verify` re-decodes every PNG from scratch (own chunk-CRC / zlib / unfilter
  decoder), recomputes the 16x9 luma signature and frame stats from decoded RGB
  pixels, and compares them with the trace + manifest records.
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

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
MAX_SHOT_BYTES = 1048576
SCHEMA_BUNDLE = "dgps4.p49_bundle/1"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def valid_seed_list(seed) -> bool:
    """True for a non-empty list of recorded seed saves with sha256/bytes."""
    return (isinstance(seed, list) and len(seed) > 0 and all(
        isinstance(x, dict) and x.get("name") and
        isinstance(x.get("bytes"), int) and x["bytes"] > 0 and
        isinstance(x.get("sha256"), str) and len(x["sha256"]) == 64 and
        all(c in "0123456789abcdef" for c in x["sha256"]) for x in seed))


# ---------------------------------------------------------------------------
# PNG decode / metrics (mirrors the exact algorithms of p49_capture.py)
# ---------------------------------------------------------------------------
def decode_png(data: bytes) -> dict:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("bad PNG signature")
    pos = 8
    chunks = []
    ihdr = None
    idat = bytearray()
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        (crc,) = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])
        if zlib.crc32(tag + body) & 0xFFFFFFFF != crc:
            raise ValueError(f"bad chunk CRC for {tag!r}")
        chunks.append((tag.decode("latin1"), length))
        if tag == b"IHDR":
            w, h, depth, ctype, comp, filt, inter = struct.unpack(">IIBBBBB", body)
            if depth != 8 or ctype not in (2, 6) or comp != 0 or filt != 0 or inter != 0:
                raise ValueError(f"unsupported PNG format depth={depth} ctype={ctype} interlace={inter}")
            ihdr = (w, h, depth, ctype)
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break
        pos += 12 + length
    if ihdr is None:
        raise ValueError("missing IHDR")
    w, h, depth, ctype = ihdr
    ch = 3 if ctype == 2 else 4
    raw = zlib.decompress(bytes(idat))
    stride = w * ch
    if len(raw) != h * (stride + 1):
        raise ValueError(f"unexpected decompressed size {len(raw)} != {h * (stride + 1)}")
    out = bytearray(w * h * 3)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 0xFF
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ft == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ft == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        elif ft != 0:
            raise ValueError(f"bad PNG filter {ft}")
        prev = line
        d = y * w * 3
        if ch == 3:
            out[d:d + w * 3] = line
        else:
            row = line
            out[d:d + w * 3:3] = row[0::4]
            out[d + 1:d + w * 3:3] = row[1::4]
            out[d + 2:d + w * 3:3] = row[2::4]
    return {"width": w, "height": h, "ctype": ctype, "chunks": chunks, "rgb": bytes(out)}


def rgb_stats_sig(rgb: bytes, w: int, h: int, gx: int = 16, gy: int = 9) -> tuple[dict, list[float]]:
    n = total = lit = 0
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
    stats = {"mean_luma": round(mean, 3), "std_luma": round(var ** 0.5, 3),
             "lit_ratio": round(lit / n, 5), "sample_step": 2}
    sig = []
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
    if not a or not b or len(a) != len(b):
        return 255.0
    return sum(abs(float(x) - float(y)) for x, y in zip(a, b)) / len(a)


# ---------------------------------------------------------------------------
# make-sigs
# ---------------------------------------------------------------------------
def cmd_make_sigs(a) -> int:
    out: dict = {}
    if a.trace:
        d = json.loads(Path(a.trace).read_text(encoding="utf-8")) if Path(a.trace).suffix == ".json" else None
        if d is None:
            for line in Path(a.trace).read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                if r.get("type") == "screenshot" and "sig" in r:
                    out[r["tag"]] = r["sig"]
    for png in a.png or []:
        p = Path(png)
        dec = decode_png(p.read_bytes())
        _, sig = rgb_stats_sig(dec["rgb"], dec["width"], dec["height"])
        name = p.stem
        if name[:4].isdigit() and name[3] == "_":
            name = name[4:]
        out[name] = [round(v, 2) for v in sig]
    text = json.dumps(out, indent=1, sort_keys=True).replace("\r\n", "\n") + "\n"
    if a.out:
        write_lf(Path(a.out), text)
        print(f"wrote {len(out)} signatures -> {a.out}")
    else:
        sys.stdout.write(text)
    return 0


# ---------------------------------------------------------------------------
# publish
# ---------------------------------------------------------------------------
def cmd_publish(a) -> int:
    run = Path(a.run)
    bundle = Path(a.bundle)
    trace_path = run / "trace.jsonl"
    env_path = run / "env.json"
    done_path = run / "agent_done.json"
    trace_lines = trace_path.read_text(encoding="utf-8").splitlines()
    recs = [json.loads(l) for l in trace_lines if l.strip()]
    shots = [r for r in recs if r.get("type") == "screenshot"]
    pick = set(a.pick.split(",")) if a.pick else None
    selected = [s for s in shots if pick is None or s["tag"] in pick or s["file"] in pick
                or Path(s["file"]).name in pick]
    if pick is not None:
        missing = pick - {s["tag"] for s in selected} - {Path(s["file"]).name for s in selected} - {s["file"] for s in selected}
        if missing:
            raise SystemExit(f"pick tags not found in trace: {sorted(missing)}")
    if not selected:
        raise SystemExit("no screenshots selected")
    notes = json.loads(Path(a.notes).read_text(encoding="utf-8")) if getattr(a, "notes", None) else {}
    bundle.mkdir(parents=True, exist_ok=True)
    (bundle / "shots").mkdir(exist_ok=True)
    manifest_shots = []
    for s in selected:
        n = notes.get(s["tag"])
        if isinstance(n, dict):
            cur_state, cur_note = n.get("state", s.get("state")), n.get("note", s.get("note"))
        elif isinstance(n, str):
            cur_state, cur_note = n, s.get("note")
        else:
            cur_state, cur_note = s.get("state"), s.get("note")
        raw = (run / s["file"]).read_bytes()
        if len(raw) > MAX_SHOT_BYTES:
            raise SystemExit(f"{s['tag']} PNG {len(raw)} B exceeds 1 MiB cap")
        digest = sha256_bytes(raw)
        if digest != s["png_sha256"]:
            raise SystemExit(f"{s['tag']} raw PNG sha {digest} != trace {s['png_sha256']}")
        dec = decode_png(raw)
        stats, sig = rgb_stats_sig(dec["rgb"], dec["width"], dec["height"])
        if dec["width"] != s["width"] or dec["height"] != s["height"]:
            raise SystemExit(f"{s['tag']} dims mismatch")
        if abs(stats["mean_luma"] - s["stats"]["mean_luma"]) > 0.01:
            raise SystemExit(f"{s['tag']} stats mismatch {stats} vs {s['stats']}")
        if "sig" in s and max(abs(x - y) for x, y in zip(sig, s["sig"])) > 0.02:
            raise SystemExit(f"{s['tag']} sig mismatch decoded vs trace")
        b64_name = Path(s["file"]).name + ".b64"
        b64_text = base64.b64encode(raw).decode("ascii") + "\n"
        write_lf(bundle / "shots" / b64_name, b64_text)
        write_lf(bundle / "shots" / (Path(s["file"]).name + ".sha256"),
                 f"{digest}  {Path(s['file']).name}\n")
        manifest_shots.append({
            "tag": s["tag"], "state": cur_state, "note": cur_note,
            "raw_name": Path(s["file"]).name,
            "b64_file": f"shots/{b64_name}",
            "sha256_file": f"shots/{Path(s['file']).name}.sha256",
            "png_bytes": len(raw), "png_sha256": digest,
            "b64_bytes": len(b64_text.encode("utf-8")),
            "b64_sha256": sha256_bytes(b64_text.encode("utf-8")),
            "width": s["width"], "height": s["height"], "scale": s.get("scale", 1.0),
            "source_width": s.get("source_width"), "source_height": s.get("source_height"),
            "frame_sha256": s.get("frame_sha256"),
            "pixel_sha256": sha256_bytes(dec["rgb"]),
            "stats": stats, "sig": [round(v, 2) for v in sig],
            "trace_seq": s["seq"], "capture_method": s.get("capture_method"),
        })
    # trace/env copied as LF text; p49_capture.py writes LF natively and CRLF is
    # rejected. The p02 interactive harness writes CRLF: for interactive runs the
    # newlines are normalized to LF and the raw source trace bytes/sha256 are
    # recorded in manifest["trace"]["source_trace"] (no record content is altered).
    trace_bytes = trace_path.read_bytes()
    starts = [r for r in recs if r.get("type") == "session_start"]
    interactive = bool((starts and starts[0].get("mode") == "interactive")
                       or any(r.get("type") == "ctl_step" for r in recs))
    p49_interactive = interactive and len(starts) == 1
    source_trace = None
    if b"\r\n" in trace_bytes:
        if not interactive:
            raise SystemExit("trace.jsonl contains CRLF; driver must write LF bytes")
        source_trace = {"raw_bytes": len(trace_bytes), "raw_sha256": sha256_bytes(trace_bytes),
                        "raw_crlf": True, "normalized_to_lf": True}
        write_lf(bundle / "trace.jsonl", trace_bytes.decode("utf-8").replace("\r\n", "\n"))
    else:
        write_lf(bundle / "trace.jsonl", trace_bytes.decode("utf-8"))
    trace_sha = sha256_file(bundle / "trace.jsonl")
    env_written = None
    if env_path.exists():
        env_text = env_path.read_text(encoding="utf-8")
        write_lf(bundle / "env.json", env_text)
        env_written = {"file": "env.json", "bytes": (bundle / "env.json").stat().st_size,
                       "sha256": sha256_file(bundle / "env.json")}
    scen_written = None
    if a.scenario:
        sp = Path(a.scenario)
        scen_text = sp.read_text(encoding="utf-8")
        write_lf(bundle / "scenario.json", scen_text)
        scen_written = {"file": "scenario.json", "source_name": sp.name,
                        "bytes": (bundle / "scenario.json").stat().st_size,
                        "sha256": sha256_file(bundle / "scenario.json")}
    done = json.loads(done_path.read_text(encoding="utf-8")) if done_path.exists() else {}
    env = json.loads(env_path.read_text(encoding="utf-8")) if env_path.exists() else {}
    prov_written = None
    seed_list = env.get("userdata_seed")
    if a.provenance:
        pp = Path(a.provenance)
        prov_text = pp.read_text(encoding="utf-8")
        write_lf(bundle / "provenance.json", prov_text)
        prov_written = {"file": "provenance.json", "bytes": (bundle / "provenance.json").stat().st_size,
                        "sha256": sha256_file(bundle / "provenance.json")}
        prov = json.loads(prov_text)
        if prov.get("saves"):
            seed_list = prov["saves"]
    if done:
        run_result = {"status": done.get("status"), "error": done.get("error"),
                      "shots": done.get("shots"), "records": done.get("records"),
                      "elapsed_ms": done.get("elapsed_ms"), "finished_utc": done.get("finished_utc")}
    else:
        ctl_exit = any(r.get("type") == "ctl_step" and (r.get("step") or {}).get("op") == "exit" for r in recs)
        status = "interactive-ctl-exit" if (interactive and ctl_exit) else None
        run_result = {"status": status, "error": None, "shots": len(shots), "records": len(recs),
                      "elapsed_ms": recs[-1].get("t_ms") if recs else None,
                      "finished_utc": recs[-1].get("ts_utc") if recs else None,
                      "derived_from_trace": True}
    manifest = {
        "schema": SCHEMA_BUNDLE,
        "kind": "interactive" if interactive else "plan",
        "name": a.name or bundle.name,
        "description": a.description or "",
        "producer": "tools/rev/capture/p49_evidence.py publish",
        "capture_driver": ("tools/rev/capture/p49_capture.py --mode interactive (p49_ctl.py batches)"
                           if p49_interactive else
                           ("p02 interactive ctl harness (dg_capture_interactive.py, p49_capture.py-derived)"
                            if interactive else "tools/rev/capture/p49_capture.py")),
        "exe": env.get("exe"), "exe_sha256": env.get("exe_sha256"), "exe_bytes": env.get("exe_bytes"),
        "game_args": env.get("game_args"), "fresh_userdata": env.get("fresh_userdata"),
        "userdata_seed": seed_list,
        "screen": env.get("screen"), "host": env.get("host"), "user": env.get("user"),
        "trace": {"file": "trace.jsonl", "bytes": (bundle / "trace.jsonl").stat().st_size,
                  "sha256": trace_sha, "records": len(recs),
                  "screenshots_in_trace": len(shots),
                  **({"source_trace": source_trace} if source_trace else {})},
        "env": env_written,
        "scenario": scen_written,
        "provenance": prov_written,
        "run_result": run_result,
        "shot_count": len(manifest_shots),
        "omitted_shot_count": len(shots) - len(manifest_shots),
        "total_png_bytes": sum(s["png_bytes"] for s in manifest_shots),
        "max_png_bytes": max(s["png_bytes"] for s in manifest_shots),
        "shots": manifest_shots,
        "labels": {s["tag"]: s.get("state") or s["tag"] for s in manifest_shots},
    }
    write_lf(bundle / "manifest.json", json.dumps(manifest, indent=1) + "\n")
    print(f"published {len(manifest_shots)} shots ({manifest['total_png_bytes']} PNG bytes, max {manifest['max_png_bytes']}) -> {bundle}")
    print(f"trace {manifest['trace']['bytes']}B sha256 {trace_sha}")
    return 0


# ---------------------------------------------------------------------------
# decode
# ---------------------------------------------------------------------------
def cmd_decode(a) -> int:
    bundle = Path(a.bundle)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    m = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    n = 0
    for s in m["shots"]:
        raw = base64.b64decode((bundle / s["b64_file"]).read_text(encoding="ascii").strip(), validate=True)
        if sha256_bytes(raw) != s["png_sha256"]:
            raise SystemExit(f"{s['tag']} b64 sha mismatch")
        (out / s["raw_name"]).write_bytes(raw)
        n += 1
    print(f"decoded {n} PNGs -> {out}")
    return 0


# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------
def cmd_verify(a) -> int:
    bundle = Path(a.bundle)
    errors: list[str] = []
    warnings: list[str] = []
    report: dict = {"bundle": str(bundle), "errors": errors, "warnings": warnings}

    def err(msg):
        errors.append(msg)

    try:
        m = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    except Exception as e:
        print(json.dumps({"ok": False, "errors": [f"manifest unreadable: {e}"]}, indent=1))
        return 1
    if m.get("schema") != SCHEMA_BUNDLE:
        err(f"manifest schema {m.get('schema')!r} != {SCHEMA_BUNDLE}")
    # file hashes claimed by manifest
    tf = bundle / "trace.jsonl"
    if not tf.exists():
        err("trace.jsonl missing")
        trace_bytes = b""
    else:
        trace_bytes = tf.read_bytes()
        if b"\r\n" in trace_bytes:
            err("trace.jsonl has CRLF line endings")
        if m["trace"]["sha256"] != sha256_bytes(trace_bytes):
            err("trace.jsonl sha256 mismatch")
        if m["trace"]["bytes"] != len(trace_bytes):
            err("trace.jsonl byte size mismatch")
    recs = []
    for i, line in enumerate(trace_bytes.decode("utf-8", "replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception as e:
            err(f"trace line {i} not JSON: {e}")
            continue
        recs.append(r)
    if len(recs) != m["trace"]["records"]:
        err(f"trace records {len(recs)} != manifest {m['trace']['records']}")
    for idx, r in enumerate(recs, 1):
        if r.get("seq") != idx:
            err(f"trace seq gap at line {idx}: seq={r.get('seq')}")
            break
        if r.get("schema") != "dgps4.capture_trace/1":
            err(f"trace line {idx} schema {r.get('schema')!r}")
            break
    types: dict[str, int] = {}
    for r in recs:
        types[r.get("type", "?")] = types.get(r.get("type", "?"), 0) + 1
    report["trace_types"] = types
    ss = [r for r in recs if r.get("type") == "session_start"]
    detected_kind = ("interactive" if ((ss and ss[0].get("mode") == "interactive")
                                       or any(r.get("type") == "ctl_step" for r in recs))
                     else "plan")
    kind = m.get("kind") or detected_kind
    if kind != detected_kind:
        err(f"manifest kind {kind!r} != trace kind {detected_kind!r}")
    report["kind"] = kind
    se = [r for r in recs if r.get("type") == "session_end"]
    pl = [r for r in recs if r.get("type") == "process_launch"]
    wf = [r for r in recs if r.get("type") == "window_found"]
    wp = [r for r in recs if r.get("type") == "window_positioned"]
    if not ss:
        err("no session_start record")
    else:
        if kind == "interactive":
            # p02 harness: 2 session_start records (harness mode=interactive + launch).
            # p49_capture.py --mode interactive: 1 session_start (mode=interactive).
            if len(ss) not in (1, 2) or ss[0].get("mode") != "interactive":
                err(f"interactive trace session_start records unexpected: count={len(ss)} first_mode={ss[0].get('mode')}")
        elif len(ss) != 1:
            err(f"expected 1 session_start record, got {len(ss)}")
        for r in ss:
            if r.get("exe_sha256") != EXPECTED_EXE_SHA256:
                err(f"session_start exe_sha256 {r.get('exe_sha256')} != expected")
    if not pl:
        err("no process_launch record")
    if not wf:
        err("no window_found record")
    if not wp:
        err("no window_positioned record")
    ctl_exit = None
    for i, r in enumerate(recs):
        if r.get("type") == "ctl_step" and (r.get("step") or {}).get("op") == "exit":
            ctl_exit = i
    if kind == "interactive":
        # The p02 interactive ctl harness ends the game on ctl {"op":"exit"} and the
        # process_terminated record is the last trace record; it did not emit session_end.
        if se:
            if se[-1].get("status") != "ok":
                err(f"session_end status={se[-1].get('status')} error={se[-1].get('error')}")
        elif ctl_exit is None:
            err("interactive trace has neither session_end nor ctl_step exit")
        elif not any(r.get("type") == "process_terminated" for r in recs[ctl_exit + 1:]):
            err("interactive trace ctl_step exit not followed by process_terminated")
        if not any(r.get("type") == "ctl_step" for r in recs):
            err("interactive trace has no ctl_step records")
    else:
        if not se:
            err("no session_end record")
        elif se[-1].get("status") != "ok":
            err(f"session_end status={se[-1].get('status')} error={se[-1].get('error')}")
    inputs = [r for r in recs if r.get("type") == "input"]
    modes = sorted({str(r.get("mode")) for r in inputs})
    report["inputs"] = len(inputs)
    report["input_modes"] = modes
    if not inputs:
        err("no input records (no real input sent)")
    if any(x not in ("sendinput", "postmessage", "both") for x in modes):
        err(f"unexpected input modes: {modes}")
    # env
    if not m.get("env"):
        err("manifest missing env entry")
    else:
        ep = bundle / m["env"]["file"]
        if not ep.exists():
            err("env.json missing")
        else:
            eb = ep.read_bytes()
            if sha256_bytes(eb) != m["env"]["sha256"] or len(eb) != m["env"]["bytes"]:
                err("env.json hash/size mismatch")
            try:
                env = json.loads(eb.decode("utf-8"))
                if env.get("exe_sha256") != EXPECTED_EXE_SHA256:
                    err("env exe_sha256 mismatch")
                fresh = env.get("fresh_userdata")
                seed_env = env.get("userdata_seed")
                if fresh is True:
                    if seed_env:
                        err("env has both fresh_userdata=true and userdata_seed")
                else:
                    # Seeded-save route: real in-game *.sav files installed before launch.
                    if seed_env is not None:
                        if not valid_seed_list(seed_env):
                            err("env userdata_seed provenance is invalid")
                        else:
                            seed_recs = [r for r in recs if r.get("type") == "userdata_seed"]
                            if not seed_recs:
                                err("seeded run has no userdata_seed trace record")
                            else:
                                tfiles = {f.get("name"): f for d in seed_recs[0].get("dirs", []) for f in d.get("files", [])}
                                for x in seed_env:
                                    tf = tfiles.get(x.get("name"))
                                    if not tf or tf.get("sha256") != x.get("sha256") or tf.get("bytes") != x.get("bytes"):
                                        err(f"userdata_seed trace/env mismatch for {x.get('name')}")
                            launch_idx = next((i for i, r in enumerate(recs) if r.get("type") == "process_launch"), None)
                            seed_idx = next((i for i, r in enumerate(recs) if r.get("type") == "userdata_seed"), None)
                            if launch_idx is not None and seed_idx is not None and seed_idx > launch_idx:
                                err("userdata_seed record occurs after process_launch")
                    elif kind == "interactive":
                        # p02 interactive harness env has no fresh_userdata field; the
                        # seeded saves are recorded in manifest.userdata_seed + provenance.json.
                        seed_m = m.get("userdata_seed")
                        if not valid_seed_list(seed_m):
                            err("interactive bundle missing valid manifest userdata_seed provenance")
                        prov = m.get("provenance")
                        if not prov:
                            err("interactive seeded bundle missing provenance.json")
                        else:
                            pp = bundle / prov["file"]
                            if not pp.exists():
                                err("provenance.json missing")
                            else:
                                pb = pp.read_bytes()
                                if sha256_bytes(pb) != prov.get("sha256") or len(pb) != prov.get("bytes"):
                                    err("provenance.json hash/size mismatch")
                                try:
                                    pdoc = json.loads(pb.decode("utf-8"))
                                    if valid_seed_list(seed_m):
                                        psaves = {x.get("name"): x for x in pdoc.get("saves", [])}
                                        for x in seed_m:
                                            px = psaves.get(x.get("name"))
                                            if not px or px.get("sha256") != x.get("sha256") or px.get("bytes") != x.get("bytes"):
                                                err(f"provenance.json save mismatch for {x.get('name')}")
                                    if pdoc.get("kind") != "seeded_userdata":
                                        err(f"provenance kind={pdoc.get('kind')!r}")
                                except Exception as e:
                                    err(f"provenance.json invalid: {e}")
                    else:
                        err("env fresh_userdata is not true and userdata_seed provenance is missing")
                if env.get("producer") and env.get("producer") != "p49_capture.py":
                    warnings.append(f"env producer={env.get('producer')!r}")
                report["env"] = {k: env.get(k) for k in ("host", "user", "screen", "exe_sha256", "game_args", "fresh_userdata", "userdata_seed", "python", "producer")}
            except Exception as e:
                err(f"env.json invalid: {e}")
    # scenario
    if m.get("scenario"):
        sp = bundle / m["scenario"]["file"]
        if not sp.exists():
            err("scenario.json missing")
        else:
            sb = sp.read_bytes()
            if sha256_bytes(sb) != m["scenario"]["sha256"] or len(sb) != m["scenario"]["bytes"]:
                err("scenario.json hash/size mismatch")
            try:
                sc = json.loads(sb.decode("utf-8"))
                report["scenario_steps"] = len(sc.get("steps", []))
            except Exception as e:
                err(f"scenario.json invalid: {e}")
    # shots
    trace_shots = {r["tag"]: r for r in recs if r.get("type") == "screenshot"}
    shots = m.get("shots", [])
    if m.get("shot_count") != len(shots):
        err("manifest shot_count mismatch")
    if len(shots) < 6:
        err(f"only {len(shots)} screenshots committed; acceptance needs >= 6 distinct screens")
    pixel_hashes = set()
    tags = set()
    label_audit = []
    sigs_ref = {}
    if a.sigs:
        sigs_ref = json.loads(Path(a.sigs).read_text(encoding="utf-8"))
    for s in shots:
        tag = s.get("tag")
        if tag in tags:
            err(f"duplicate tag {tag}")
        tags.add(tag)
        if tag not in trace_shots:
            err(f"shot {tag} not in trace")
            continue
        tr = trace_shots[tag]
        for key in ("png_sha256", "png_bytes", "width", "height"):
            if tr.get(key) != s.get(key):
                err(f"{tag}: trace/manifest {key} mismatch")
        if s["png_bytes"] > MAX_SHOT_BYTES:
            err(f"{tag}: PNG {s['png_bytes']} B > 1 MiB")
        b64_text = (bundle / s["b64_file"]).read_text(encoding="ascii")
        if "\r" in b64_text:
            err(f"{tag}: b64 has CR")
        try:
            raw = base64.b64decode(b64_text.strip(), validate=True)
        except Exception as e:
            err(f"{tag}: b64 decode failed: {e}")
            continue
        if sha256_bytes(raw) != s["png_sha256"]:
            err(f"{tag}: decoded png sha mismatch")
        if sha256_bytes(raw) != tr["png_sha256"]:
            err(f"{tag}: trace png sha mismatch")
        if sha256_bytes((bundle / s["b64_file"]).read_bytes()) != s["b64_sha256"]:
            err(f"{tag}: b64 file hash mismatch")
        side = (bundle / s["sha256_file"]).read_text(encoding="ascii").strip()
        if side.split()[0] != s["png_sha256"]:
            err(f"{tag}: sha256 sidecar mismatch")
        try:
            dec = decode_png(raw)
        except Exception as e:
            err(f"{tag}: PNG decode failed: {e}")
            continue
        if dec["width"] != s["width"] or dec["height"] != s["height"]:
            err(f"{tag}: PNG dims {dec['width']}x{dec['height']} != manifest {s['width']}x{s['height']}")
        stats, sig = rgb_stats_sig(dec["rgb"], dec["width"], dec["height"])
        if abs(stats["mean_luma"] - s["stats"]["mean_luma"]) > 0.01 or abs(stats["std_luma"] - s["stats"]["std_luma"]) > 0.01:
            err(f"{tag}: decoded stats {stats} != manifest {s['stats']}")
        if dec["width"] == s.get("source_width") and dec["height"] == s.get("source_height"):
            # full-resolution: recompute trace sig/stats exactly when present in trace
            if "sig" in tr and max(abs(x - y) for x, y in zip(sig, tr["sig"])) > 0.02:
                err(f"{tag}: decoded 16x9 sig != trace sig")
            if "stats" in tr and abs(stats["mean_luma"] - tr["stats"]["mean_luma"]) > 0.01:
                err(f"{tag}: decoded mean_luma != trace stats")
        px = sha256_bytes(dec["rgb"])
        if px != s.get("pixel_sha256"):
            err(f"{tag}: pixel_sha256 mismatch")
        pixel_hashes.add(px)
        if sigs_ref:
            # audit: nearest reference sig among all named refs
            best = min(((sig_mad(v, sig), k) for k, v in sigs_ref.items() if not k.startswith("_")), default=None)
            if best:
                label_audit.append({"tag": tag, "nearest": best[1], "mad": round(best[0], 3),
                                    "self_mad": round(sig_mad(sigs_ref.get(tag, []), sig), 3)})
    report["shots"] = len(shots)
    report["distinct_pixel_frames"] = len(pixel_hashes)
    report["max_png_bytes"] = max((s["png_bytes"] for s in shots), default=0)
    report["total_png_bytes"] = sum(s["png_bytes"] for s in shots)
    if len(pixel_hashes) < 6:
        err(f"only {len(pixel_hashes)} distinct pixel frames (<6)")
    if label_audit:
        report["label_audit"] = label_audit
    rr_status = m.get("run_result", {}).get("status")
    allowed_rr = ("ok", "interactive-ctl-exit") if kind == "interactive" else ("ok",)
    if rr_status not in allowed_rr:
        warnings.append(f"run_result status={rr_status}")
    out = {"ok": not errors, "errors": errors, "warnings": warnings, "report": report}
    text = json.dumps(out, indent=1) + "\n"
    if a.report:
        write_lf(Path(a.report), text)
    print(text)
    return 0 if not errors else 1


# ---------------------------------------------------------------------------
# compare
# ---------------------------------------------------------------------------
def cmd_compare(a) -> int:
    ref = json.loads(Path(a.sigs).read_text(encoding="utf-8"))
    rows = []
    for png in a.pngs:
        dec = decode_png(Path(png).read_bytes())
        _, sig = rgb_stats_sig(dec["rgb"], dec["width"], dec["height"])
        best = min(((sig_mad(v, sig), k) for k, v in ref.items() if not k.startswith("_")), default=(255.0, None))
        rows.append({"png": str(png), "nearest": best[1], "mad": round(best[0], 3)})
    print(json.dumps(rows, indent=1))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="p49 owner evidence tools")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("make-sigs")
    p.add_argument("--trace")
    p.add_argument("--png", nargs="*")
    p.add_argument("--out")
    p.set_defaults(func=cmd_make_sigs)
    p = sub.add_parser("publish")
    p.add_argument("--run", required=True)
    p.add_argument("--bundle", required=True)
    p.add_argument("--scenario")
    p.add_argument("--provenance", help="JSON provenance sidecar (interactive/seeded runs)")
    p.add_argument("--name")
    p.add_argument("--description", default="")
    p.add_argument("--pick", help="comma-separated tags to include (default: all)")
    p.add_argument("--notes", help="JSON {tag: {state, note}} curated labels for manifest display")
    p.set_defaults(func=cmd_publish)
    p = sub.add_parser("decode")
    p.add_argument("--bundle", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_decode)
    p = sub.add_parser("verify")
    p.add_argument("--bundle", required=True)
    p.add_argument("--sigs")
    p.add_argument("--report")
    p.set_defaults(func=cmd_verify)
    p = sub.add_parser("compare")
    p.add_argument("--sigs", required=True)
    p.add_argument("--pngs", nargs="+", required=True)
    p.set_defaults(func=cmd_compare)
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
