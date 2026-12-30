#!/usr/bin/env python3
"""Independent verifier for p49 compact capture bundles (schema dgps4.p49_bundle/1).

Agent-37 (p49 owner) wrote this as a second, standalone implementation of the
evidence checks that does NOT import `p49_evidence.py` or `p49_capture.py`.
It reads only the committed text files of a bundle (manifest.json, trace.jsonl,
env.json, scenario.json and shots/*.png.b64 + *.sha256), re-implements the PNG
container decoder (chunk CRC-32, zlib inflate, scanline unfiltering), recomputes
every SHA-256, pixel digest, luma statistic and 16x9 signature from scratch, and
cross-checks them against the trace, manifest and sidecar files.

It also exercises optional `--tamper-check` negative tests in a temporary copy
(flipped base64 byte, tampered manifest hash, truncated trace, dropped shot) and
requires every mutation to be rejected.

Usage:
  python tools/rev/capture/p49_verify_independent.py --bundle analysis/rev/captures/p49/boot_title
  python tools/rev/capture/p49_verify_independent.py --bundle DIR --json-out report.json --tamper-check
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import struct
import sys
import tempfile
import zlib
from pathlib import Path

SCHEMA_BUNDLE = "dgps4.p49_bundle/1"
SCHEMA_TRACE = "dgps4.capture_trace/1"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
MAX_PNG = 1024 * 1024


def h256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decode_png_rgb(data: bytes) -> tuple[int, int, bytes]:
    """Decode an 8-bit RGB/RGBA non-interlaced PNG to packed RGB bytes."""
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("bad PNG signature/header")
    pos = 8
    seen_ihdr = False
    seen_iend = False
    idat = bytearray()
    w = h = ctype = 0
    while pos + 12 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        end = pos + 8 + length
        if end + 4 > len(data):
            raise ValueError("truncated PNG chunk")
        body = data[pos + 8:end]
        stored_crc = struct.unpack(">I", data[end:end + 4])[0]
        if (zlib.crc32(tag + body) & 0xFFFFFFFF) != stored_crc:
            raise ValueError(f"CRC mismatch in {tag!r}")
        if tag == b"IHDR":
            if length != 13:
                raise ValueError("bad IHDR length")
            w, h, depth, ctype, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or ctype not in (2, 6) or comp or filt or interlace:
                raise ValueError("unsupported PNG format")
            if w <= 0 or h <= 0 or w > 8192 or h > 8192:
                raise ValueError("implausible PNG dimensions")
            seen_ihdr = True
        elif tag == b"IDAT":
            if not seen_ihdr:
                raise ValueError("IDAT before IHDR")
            idat += body
        elif tag == b"IEND":
            seen_iend = True
            break
        pos = end + 4
    if not (seen_ihdr and seen_iend and idat):
        raise ValueError("missing IHDR/IDAT/IEND")
    channels = 3 if ctype == 2 else 4
    row_bytes = w * channels
    raw = zlib.decompress(bytes(idat))
    if len(raw) != h * (row_bytes + 1):
        raise ValueError("decompressed IDAT size mismatch")
    rgb = bytearray(w * h * 3)
    prev = bytes(row_bytes)
    i = 0
    for y in range(h):
        ft = raw[i]
        i += 1
        row = bytearray(raw[i:i + row_bytes])
        i += row_bytes
        if ft == 1:
            for x in range(channels, row_bytes):
                row[x] = (row[x] + row[x - channels]) & 0xFF
        elif ft == 2:
            for x in range(row_bytes):
                row[x] = (row[x] + prev[x]) & 0xFF
        elif ft == 3:
            for x in range(row_bytes):
                left = row[x - channels] if x >= channels else 0
                row[x] = (row[x] + ((left + prev[x]) >> 1)) & 0xFF
        elif ft == 4:
            for x in range(row_bytes):
                a = row[x - channels] if x >= channels else 0
                b = prev[x]
                c = prev[x - channels] if x >= channels else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[x] = (row[x] + pr) & 0xFF
        elif ft != 0:
            raise ValueError(f"bad filter type {ft}")
        prev = bytes(row)
        out = y * w * 3
        if channels == 3:
            rgb[out:out + w * 3] = row
        else:
            rgb[out:out + w * 3:3] = row[0::4]
            rgb[out + 1:out + w * 3:3] = row[1::4]
            rgb[out + 2:out + w * 3:3] = row[2::4]
    return w, h, bytes(rgb)


def recompute_stats_sig(rgb: bytes, w: int, h: int):
    total = sumsq = 0.0
    lit = n = 0
    for y in range(0, h, 2):
        row = y * w * 3
        for x in range(0, w, 2):
            o = row + x * 3
            lum = (77 * rgb[o] + 150 * rgb[o + 1] + 29 * rgb[o + 2]) >> 8
            total += lum
            sumsq += lum * lum
            lit += 1 if lum > 24 else 0
            n += 1
    mean = total / n
    var = max(0.0, sumsq / n - mean * mean)
    stats = {"mean_luma": round(mean, 3), "std_luma": round(var ** 0.5, 3),
             "lit_ratio": round(lit / n, 5), "sample_step": 2}
    sig = []
    for gy in range(9):
        y0, y1 = gy * h // 9, max(gy * h // 9 + 1, (gy + 1) * h // 9)
        sy = max(1, (y1 - y0) // 24)
        for gx in range(16):
            x0, x1 = gx * w // 16, max(gx * w // 16 + 1, (gx + 1) * w // 16)
            sx = max(1, (x1 - x0) // 24)
            s = c = 0
            for y in range(y0, y1, sy):
                row = y * w * 3
                for x in range(x0, x1, sx):
                    o = row + x * 3
                    s += (77 * rgb[o] + 150 * rgb[o + 1] + 29 * rgb[o + 2]) >> 8
                    c += 1
            sig.append(s / max(1, c))
    return stats, sig


def verify_bundle(bundle: Path, min_shots: int = 6) -> dict:
    errs: list[str] = []
    report: dict = {"bundle": str(bundle), "ok": False, "errors": errs}

    def need(cond: bool, msg: str) -> bool:
        if not cond:
            errs.append(msg)
        return cond

    mpath = bundle / "manifest.json"
    if not mpath.is_file():
        errs.append("manifest.json missing")
        return report
    m = json.loads(mpath.read_text(encoding="utf-8"))
    need(m.get("schema") == SCHEMA_BUNDLE, f"unexpected bundle schema {m.get('schema')!r}")

    # --- trace.jsonl ---
    tp = bundle / "trace.jsonl"
    recs: list[dict] = []
    if not tp.is_file():
        errs.append("trace.jsonl missing")
    else:
        tbytes = tp.read_bytes()
        need(b"\r\n" not in tbytes, "trace.jsonl contains CRLF")
        mt = m.get("trace", {})
        need(mt.get("bytes") == len(tbytes), f"trace bytes {mt.get('bytes')} != {len(tbytes)}")
        need(mt.get("sha256") == h256(tbytes), "trace sha256 mismatch")
        for lineno, line in enumerate(tbytes.decode("utf-8", "replace").splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except Exception as exc:
                errs.append(f"trace line {lineno}: invalid JSON: {exc}")
                continue
            if not isinstance(r, dict):
                errs.append(f"trace line {lineno}: not an object")
                continue
            if r.get("schema") != SCHEMA_TRACE:
                errs.append(f"trace line {lineno}: schema {r.get('schema')!r}")
            if r.get("seq") != len(recs) + 1:
                errs.append(f"trace line {lineno}: seq {r.get('seq')} != {len(recs) + 1}")
            recs.append(r)
        need(mt.get("records") == len(recs), f"trace records {mt.get('records')} != {len(recs)}")
    types: dict[str, int] = {}
    for r in recs:
        types[r.get("type", "?")] = types.get(r.get("type", "?"), 0) + 1
    trace_shots = {r["tag"]: r for r in recs if r.get("type") == "screenshot" and "tag" in r}
    inputs = [r for r in recs if r.get("type") == "input"]
    ends = [r for r in recs if r.get("type") == "session_end"]
    starts = [r for r in recs if r.get("type") == "session_start"]
    interactive = bool((starts and starts[0].get("mode") == "interactive")
                       or any(r.get("type") == "ctl_step" for r in recs))
    kind = "interactive" if interactive else "plan"
    need(m.get("kind", kind) == kind, f"manifest kind {m.get('kind')!r} != trace kind {kind!r}")
    report["kind"] = kind
    if interactive:
        # p02 interactive ctl harness: harness session_start + launch session_start,
        # closed by real ctl_step {"op":"exit"} + process_terminated (no session_end).
        # p49_capture.py --mode interactive: one session_start (mode=interactive),
        # closed by ctl_step exit + session_end(status=ok) + process_terminated.
        need(len(starts) in (1, 2) and starts[0].get("mode") == "interactive",
             f"interactive trace expected 1-2 session_start records (first mode=interactive), got {len(starts)}")
        for r in starts:
            need(r.get("exe_sha256") == EXE_SHA256, "session_start exe_sha256 mismatch")
        ctl_exit = next((i for i, r in enumerate(recs) if r.get("type") == "ctl_step"
                         and (r.get("step") or {}).get("op") == "exit"), None)
        need(ctl_exit is not None, "interactive trace has no ctl_step exit")
        if ctl_exit is not None:
            need(any(r.get("type") == "process_terminated" for r in recs[ctl_exit + 1:]),
                 "interactive ctl_step exit not followed by process_terminated")
        if ends:
            need(len(ends) == 1 and ends[0].get("status") == "ok",
                 "session_end present but not ok")
        need(any(r.get("type") == "ctl_step" for r in recs), "no ctl_step records")
    else:
        need(len(starts) == 1, f"expected 1 session_start, got {len(starts)}")
        need(len(ends) == 1 and ends[0].get("status") == "ok",
             f"session_end missing or not ok: {ends[0].get('status') if ends else None}")
    need(any(r.get("type") == "process_launch" for r in recs), "no process_launch event")
    need(len(inputs) > 0, "no input events")
    modes = sorted({str(r.get("mode")) for r in inputs})
    need(all(x == "sendinput" for x in modes), f"non-sendinput input modes: {modes}")
    need(mt.get("screenshots_in_trace") == len(trace_shots),
         f"trace screenshots {mt.get('screenshots_in_trace')} != {len(trace_shots)}")
    report["trace"] = {"records": len(recs), "types": types, "inputs": len(inputs),
                       "input_modes": modes, "screenshots": len(trace_shots),
                       "session_end": ends[0] if ends else None}

    # --- env.json ---
    ep = bundle / "env.json"
    if ep.is_file():
        eb = ep.read_bytes()
        me = m.get("env", {})
        if me:
            need(me.get("bytes") == len(eb), "env bytes mismatch")
            need(me.get("sha256") == h256(eb), "env sha256 mismatch")
        env = json.loads(eb.decode("utf-8"))
        need(env.get("exe_sha256") == EXE_SHA256 == m.get("exe_sha256"), "exe_sha256 mismatch")
        args = str(env.get("game_args", ""))
        need("-d3d11" in args and "-AllowSoftwareRendering" in args,
             "launch args missing D3D11 WARP flags")
        fresh = env.get("fresh_userdata")
        seed_env = env.get("userdata_seed")

        def seed_list_ok(seed):
            return (isinstance(seed, list) and len(seed) > 0 and all(
                isinstance(x, dict) and x.get("name") and isinstance(x.get("bytes"), int)
                and x["bytes"] > 0 and isinstance(x.get("sha256"), str)
                and len(x["sha256"]) == 64 and all(c in "0123456789abcdef" for c in x["sha256"])
                for x in seed))

        if fresh is True:
            need(not seed_env, "env has both fresh_userdata=true and userdata_seed")
        elif seed_env is not None:
            need(seed_list_ok(seed_env), "env userdata_seed provenance is invalid")
            trace_seeds = [r for r in recs if r.get("type") == "userdata_seed"]
            need(bool(trace_seeds), "seeded run has no userdata_seed trace record")
            if seed_list_ok(seed_env) and trace_seeds:
                tfiles = {f.get("name"): f for d in trace_seeds[0].get("dirs", []) for f in d.get("files", [])}
                for x in seed_env:
                    tf = tfiles.get(x.get("name"))
                    need(bool(tf) and tf.get("sha256") == x.get("sha256") and tf.get("bytes") == x.get("bytes"),
                         f"userdata_seed trace/env mismatch for {x.get('name')}")
                launch_i = next((i for i, r in enumerate(recs) if r.get("type") == "process_launch"), None)
                seed_i = next((i for i, r in enumerate(recs) if r.get("type") == "userdata_seed"), None)
                need(launch_i is None or seed_i is None or seed_i < launch_i,
                     "userdata_seed record occurs after process_launch")
        elif kind == "interactive":
            seed_m = m.get("userdata_seed")
            need(seed_list_ok(seed_m), "interactive bundle missing valid manifest userdata_seed provenance")
            prov = m.get("provenance")
            need(bool(prov), "interactive seeded bundle missing provenance.json entry")
            if prov:
                pp = bundle / prov.get("file", "")
                need(pp.is_file(), "provenance.json file missing")
                if pp.is_file():
                    pb = pp.read_bytes()
                    need(len(pb) == prov.get("bytes") and h256(pb) == prov.get("sha256"),
                         "provenance.json hash/size mismatch")
                    try:
                        pdoc = json.loads(pb.decode("utf-8"))
                        need(pdoc.get("kind") == "seeded_userdata", f"provenance kind={pdoc.get('kind')!r}")
                        if seed_list_ok(seed_m):
                            psaves = {x.get("name"): x for x in pdoc.get("saves", [])}
                            for x in seed_m:
                                px = psaves.get(x.get("name"))
                                need(bool(px) and px.get("sha256") == x.get("sha256")
                                     and px.get("bytes") == x.get("bytes"),
                                     f"provenance.json save mismatch for {x.get('name')}")
                    except Exception as exc:
                        errs.append(f"provenance.json invalid: {exc}")
        else:
            errs.append("env fresh_userdata is not true and userdata_seed provenance is missing")
        report["env"] = {k: env.get(k) for k in ("host", "user", "screen", "exe_sha256",
                                                 "game_args", "fresh_userdata", "userdata_seed")}
    else:
        errs.append("env.json missing")

    # --- scenario.json ---
    sp = bundle / "scenario.json"
    if sp.is_file():
        sb = sp.read_bytes()
        ms = m.get("scenario", {})
        need(ms.get("bytes") == len(sb), "scenario bytes mismatch")
        need(ms.get("sha256") == h256(sb), "scenario sha256 mismatch")
        try:
            scen = json.loads(sb.decode("utf-8"))
            report["scenario"] = {"schema": scen.get("schema"), "name": scen.get("name"),
                                  "steps": len(scen.get("steps", [])) if isinstance(scen.get("steps"), list) else None}
        except Exception as exc:
            errs.append(f"scenario.json invalid: {exc}")
    elif m.get("scenario"):
        errs.append("scenario.json listed in manifest but missing")

    # --- shots ---
    shots = m.get("shots", [])
    need(len(shots) >= min_shots, f"only {len(shots)} shots (< {min_shots})")
    need(m.get("shot_count") == len(shots), "manifest shot_count mismatch")
    seen_tags, seen_pixels = set(), set()
    total_bytes = max_bytes = 0
    decoded_sizes = {}
    for s in shots:
        tag = s.get("tag", "?")
        if tag in seen_tags:
            errs.append(f"duplicate tag {tag}")
        seen_tags.add(tag)
        try:
            b64_path = bundle / s["b64_file"]
            txt = b64_path.read_text(encoding="ascii")
            need(h256(txt.encode("utf-8")) == s.get("b64_sha256"), f"{tag}: b64 text sha mismatch")
            raw = base64.b64decode("".join(txt.split()), validate=True)
        except Exception as exc:
            errs.append(f"{tag}: b64 decode failed: {exc}")
            continue
        need(len(raw) == s.get("png_bytes"), f"{tag}: png_bytes mismatch")
        need(len(raw) <= MAX_PNG, f"{tag}: PNG {len(raw)} > 1 MiB")
        need(h256(raw) == s.get("png_sha256"), f"{tag}: png sha mismatch")
        total_bytes += len(raw)
        max_bytes = max(max_bytes, len(raw))
        sidecar = (bundle / s.get("sha256_file", "")).read_text(encoding="ascii").split()
        need(bool(sidecar) and sidecar[0] == s.get("png_sha256"), f"{tag}: .sha256 sidecar mismatch")
        try:
            w, h, rgb = decode_png_rgb(raw)
            stats, sig = recompute_stats_sig(rgb, w, h)
        except Exception as exc:
            errs.append(f"{tag}: PNG decode failed: {exc}")
            continue
        decoded_sizes[tag] = len(raw)
        need(w == s.get("width") and h == s.get("height"), f"{tag}: dims mismatch")
        psha = h256(rgb)
        need(psha == s.get("pixel_sha256"), f"{tag}: pixel_sha256 mismatch")
        if psha in seen_pixels:
            errs.append(f"{tag}: duplicate decoded pixel frame")
        seen_pixels.add(psha)
        for k in ("mean_luma", "std_luma", "lit_ratio"):
            if abs(float(stats[k]) - float(s.get("stats", {}).get(k, 1e9))) > 0.02:
                errs.append(f"{tag}: stats.{k} mismatch {stats[k]} vs {s.get('stats', {}).get(k)}")
        msig = s.get("sig", [])
        if len(msig) != 144 or max(abs(a - b) for a, b in zip(sig, msig)) > 0.02:
            errs.append(f"{tag}: 16x9 sig mismatch")
        tr = trace_shots.get(tag)
        if tr is None:
            errs.append(f"{tag}: not found in trace screenshots")
        else:
            for k in ("png_sha256", "png_bytes", "width", "height"):
                if tr.get(k) != s.get(k):
                    errs.append(f"{tag}: trace/manifest {k} mismatch")
            if tr.get("seq") != s.get("trace_seq"):
                errs.append(f"{tag}: trace_seq mismatch")
    need(m.get("total_png_bytes") == total_bytes, "manifest total_png_bytes mismatch")
    need(m.get("max_png_bytes") == max_bytes, "manifest max_png_bytes mismatch")
    omitted = len(trace_shots) - len(shots)
    need(m.get("omitted_shot_count", 0) == omitted, "omitted_shot_count mismatch")
    coverage = [{"tag": s.get("tag"), "state": s.get("state"), "width": s.get("width"),
                 "height": s.get("height"), "png_bytes": s.get("png_bytes"),
                 "png_sha256": s.get("png_sha256")} for s in shots]
    report.update({"shots": len(shots), "distinct_pixel_frames": len(seen_pixels),
                   "max_png_bytes": max_bytes, "total_png_bytes": total_bytes,
                   "coverage": coverage})
    report["ok"] = not errs
    return report


def tamper_check(bundle: Path) -> list[dict]:
    """Negative controls: each mutation must make verify_bundle fail."""
    results = []

    def run(name: str, mutate) -> None:
        with tempfile.TemporaryDirectory(prefix="p49tamper_") as td:
            dst = Path(td) / "b"
            shutil.copytree(bundle, dst)
            mutate(dst)
            rep = verify_bundle(dst)
            results.append({"case": name, "rejected": not rep["ok"],
                            "errors": rep["errors"][:3]})

    def flip_b64(d: Path) -> None:
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        p = d / m["shots"][0]["b64_file"]
        t = p.read_text(encoding="ascii")
        i = len(t) // 2
        ch = t[i]
        p.write_text(t[:i] + ("A" if ch != "A" else "B") + t[i + 1:], encoding="ascii", newline="")

    def bad_manifest_hash(d: Path) -> None:
        p = d / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["shots"][1]["png_sha256"] = "0" * 64
        p.write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="")

    def truncate_trace(d: Path) -> None:
        p = d / "trace.jsonl"
        p.write_bytes(p.read_bytes()[:-25])

    def drop_shot(d: Path) -> None:
        p = d / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["shots"] = m["shots"][:-1]
        p.write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8", newline="")

    for name, fn in (("flip_b64_char", flip_b64), ("tamper_manifest_png_sha", bad_manifest_hash),
                     ("truncate_trace", truncate_trace), ("drop_last_shot", drop_shot)):
        run(name, fn)
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Independent verifier for p49 compact capture bundles")
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--min-shots", type=int, default=6)
    ap.add_argument("--json-out", default="")
    ap.add_argument("--tamper-check", action="store_true")
    a = ap.parse_args(argv)
    rep = verify_bundle(Path(a.bundle), a.min_shots)
    if a.tamper_check:
        tc = tamper_check(Path(a.bundle))
        rep["tamper_checks"] = tc
        rep["tamper_all_rejected"] = all(x["rejected"] for x in tc)
        if not rep["tamper_all_rejected"]:
            rep["ok"] = False
            rep["errors"].append("tamper check was not rejected")
    text = json.dumps(rep, indent=1)
    if a.json_out:
        Path(a.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json_out).write_bytes((text + "\n").encode("utf-8"))
    # concise console output
    print(json.dumps({k: rep[k] for k in ("bundle", "ok", "errors", "shots",
                                          "distinct_pixel_frames", "max_png_bytes",
                                          "total_png_bytes") if k in rep}, indent=1))
    if "trace" in rep:
        print("trace:", json.dumps(rep["trace"]["types"], sort_keys=True),
              "inputs:", rep["trace"]["inputs"], "modes:", rep["trace"]["input_modes"])
    if "tamper_checks" in rep:
        for t in rep["tamper_checks"]:
            print("tamper", t["case"], "rejected=", t["rejected"], t["errors"][:1])
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
