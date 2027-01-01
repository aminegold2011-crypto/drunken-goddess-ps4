#!/usr/bin/env python3
"""P09-B independent original-vs-port media metadata/streams/decoded-sample verifier.

Agent-54 helper (par09). Compares the 85 original UE5 movies (freshly carved
from the original shipping pak) against the uniform720 port movies -- either
the shipped candidate payload set (--port-payload-source canonical, manifest
370f53cf) or a local regeneration from those originals with
tools/ps4/prepare_movies.py + pinned FFmpeg 9.1 (--port-payload-source regen) --
and cross-checks the shipped candidate manifest (370f53cf) and its payload
hashes.

What it measures (original vs port):
  * payload identity: original sha256/bytes vs committed e04 manifest and shipped
    manifest input; regenerated port sha256/bytes vs shipped manifest output and
    pack_digest recipe.
  * streams/metadata: codecs, profiles/levels, resolution, pixel format, fps,
    frame counts, video/container/audio durations, audio sample rate/channels,
    B-frames/ctts, faststart box order, stream counts.
  * manifest record accuracy: shipped manifest input/output field values vs the
    live ffprobe of the fresh original and regenerated port files.
  * decoded audio samples: full PCM decode of both tracks, digital-silence
    preservation, correlation/SNR/lag for audible tracks (owner P09-B claim to
    be reproduced: 81/84 silent, OP 68/69/70 audible corr 0.99514 SNR 20.13 dB
    lag 0).
  * decoded video samples: 5 deterministic sampled frames per movie (YUV
    1280x720 after the same uniform720 scale+pad geometry), block SSIM / PSNR
    vs the original, black-frame regression check, and for wider-than-16:9
    sources (1320x600 -> 1280x582 active) a pad-band (69 rows top/bottom) plus
    wrong-stretch (direct 1280x720) negative-control geometry check.

No game media is written into git; the JSON evidence file is small.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

import numpy as np

VIDEO_FILTER = (
    "scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,"
    "pad=1280:720:(ow-iw)/2:(oh-ih)/2:black"
)
W, H = 1280, 720
Y_SIZE = W * H
FRAME_BYTES = W * H * 3 // 2  # yuv420p
SAMPLE_FRACTIONS = (0.1, 0.3, 0.5, 0.7, 0.9)
# yuv420p limited-range (color_range=tv) black is Y=16; full-black frame mean ~16.
# A frame is called black when its mean luma is <= BLACK_Y_MEAN_MAX. Letterbox
# pads are verified as band mean near 16 + no bright row, plus a wrong-stretch
# negative control (see luma_ssim / the geometry check below).
BLACK_Y_MEAN_MAX = 20.0


def sha256_file(path: Path, chunk: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def to_float(v):
    try:
        return float(v)
    except Exception:
        return None


def to_int(v):
    try:
        return int(v)
    except Exception:
        return None


def ffprobe_json(ffprobe: str, path: Path, timeout: int = 180) -> dict:
    cmd = [ffprobe, "-v", "error", "-print_format", "json",
           "-show_format", "-show_streams", str(path)]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(f"ffprobe rc={p.returncode}: {p.stderr.strip()[:300]}")
    return json.loads(p.stdout)


def summarize_probe(probe: dict) -> dict:
    streams = probe.get("streams") or []
    fmt = probe.get("format") or {}
    vs = [s for s in streams if s.get("codec_type") == "video"]
    aus = [s for s in streams if s.get("codec_type") == "audio"]
    other = len(streams) - len(vs) - len(aus)
    out = {
        "format_name": fmt.get("format_name"),
        "container_duration": to_float(fmt.get("duration")),
        "size": to_int(fmt.get("size")),
        "bit_rate": to_int(fmt.get("bit_rate")),
        "start_time": to_float(fmt.get("start_time")),
        "video_stream_count": len(vs),
        "audio_stream_count": len(aus),
        "other_stream_count": other,
    }
    if vs:
        v = vs[0]
        out["video"] = {
            "codec": v.get("codec_name"),
            "codec_tag": v.get("codec_tag_string"),
            "profile": v.get("profile"),
            "level": to_int(v.get("level")),
            "width": to_int(v.get("width")),
            "height": to_int(v.get("height")),
            "coded_width": to_int(v.get("coded_width")),
            "coded_height": to_int(v.get("coded_height")),
            "pix_fmt": v.get("pix_fmt"),
            "field_order": v.get("field_order"),
            "fps": v.get("avg_frame_rate"),
            "r_fps": v.get("r_frame_rate"),
            "time_base": v.get("time_base"),
            "start_time": to_float(v.get("start_time")),
            "nb_frames": to_int(v.get("nb_frames")),
            "duration": to_float(v.get("duration")),
            "bit_rate": to_int(v.get("bit_rate")),
            "has_b_frames": to_int(v.get("has_b_frames")),
            "sample_aspect_ratio": v.get("sample_aspect_ratio"),
            "display_aspect_ratio": v.get("display_aspect_ratio"),
            "color_space": v.get("color_space"),
            "color_range": v.get("color_range"),
            "color_transfer": v.get("color_transfer"),
            "color_primaries": v.get("color_primaries"),
        }
    if aus:
        a = aus[0]
        out["audio"] = {
            "codec": a.get("codec_name"),
            "codec_tag": a.get("codec_tag_string"),
            "profile": a.get("profile"),
            "sample_rate": to_int(a.get("sample_rate")),
            "channels": to_int(a.get("channels")),
            "channel_layout": a.get("channel_layout"),
            "sample_fmt": a.get("sample_fmt"),
            "start_time": to_float(a.get("start_time")),
            "duration": to_float(a.get("duration")),
            "nb_frames": to_int(a.get("nb_frames")),
            "bit_rate": to_int(a.get("bit_rate")),
        }
    return out


def scan_boxes(path: Path) -> dict:
    """Top-level MP4 box order, faststart, ctts (B-frames) and sync sample count."""
    total = path.stat().st_size
    boxes = []
    with path.open("rb") as f:
        pos = 0
        guard = 0
        while pos + 8 <= total and guard < 128:
            guard += 1
            f.seek(pos)
            hdr = f.read(16)
            if len(hdr) < 8:
                break
            size = int.from_bytes(hdr[0:4], "big")
            typ = hdr[4:8].decode("latin1")
            hdr_size = 8
            if size == 1:
                if len(hdr) < 16:
                    break
                size = int.from_bytes(hdr[8:16], "big")
                hdr_size = 16
            elif size == 0:
                size = total - pos
            if size < 8 or pos + size > total:
                break
            boxes.append({"type": typ, "offset": pos, "size": size, "hdr": hdr_size})
            pos += size
    types = [b["type"] for b in boxes]
    has_moov = "moov" in types
    has_mdat = "mdat" in types
    faststart = bool(has_moov and has_mdat and types.index("moov") < types.index("mdat"))
    has_ctts = False
    sync_samples = None
    if has_moov:
        mb = next(b for b in boxes if b["type"] == "moov")
        if mb["size"] <= 64 * 1024 * 1024:
            with path.open("rb") as f:
                f.seek(mb["offset"] + mb["hdr"])
                moov = f.read(mb["size"] - mb["hdr"])
            has_ctts = b"ctts" in moov
            # stss sample count (sync samples) via minimal recursive box walk
            sync_samples = _count_stss(moov)
    return {
        "top_level_boxes": types,
        "faststart": faststart,
        "has_ctts": has_ctts,
        "sync_samples": sync_samples,
    }


def _iter_child_boxes(data: bytes, start: int, end: int):
    pos = start
    guard = 0
    while pos + 8 <= end and guard < 100000:
        guard += 1
        size = int.from_bytes(data[pos:pos + 4], "big")
        typ = data[pos + 4:pos + 8].decode("latin1")
        hdr = 8
        if size == 1:
            if pos + 16 > end:
                break
            size = int.from_bytes(data[pos + 8:pos + 16], "big")
            hdr = 16
        elif size == 0:
            size = end - pos
        if size < 8 or pos + size > end:
            break
        yield typ, pos + hdr, pos + size
        pos += size


def _count_stss(moov: bytes) -> int | None:
    CONTAINERS = {"moov", "trak", "mdia", "minf", "stbl", "edts", "udta", "dinf"}

    def walk(start, end, depth=0):
        if depth > 8:
            return None
        for typ, bstart, bend in _iter_child_boxes(moov, start, end):
            if typ == "stss":
                payload = moov[bstart:bend]
                if len(payload) >= 8:
                    return int.from_bytes(payload[4:8], "big")
                return 0
            if typ in CONTAINERS:
                r = walk(bstart, bend, depth + 1)
                if r is not None:
                    return r
        return None

    return walk(0, len(moov))


def decode_pcm(ffmpeg: str, path: Path, timeout: int = 300):
    """Decode the first audio stream to s16le 48 kHz stereo PCM."""
    cmd = [ffmpeg, "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0",
           "-f", "s16le", "-acodec", "pcm_s16le", "-ar", "48000", "-ac", "2", "-"]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(f"audio decode rc={p.returncode}: {p.stderr[-300:]!r}")
    if len(p.stdout) % 4 != 0:
        raise RuntimeError(f"pcm bytes {len(p.stdout)} not multiple of 4")
    return np.frombuffer(p.stdout, dtype="<i2").reshape(-1, 2).astype(np.int32)


def _corr_snr(a: np.ndarray, b: np.ndarray):
    """Correlation and SNR (dB) between two float64 mono arrays of equal length."""
    ea = float(np.dot(a, a))
    eb = float(np.dot(b, b))
    if ea == 0.0 or eb == 0.0:
        return None, None
    corr = float(np.dot(a, b) / math.sqrt(ea * eb))
    err = a - b
    ee = float(np.dot(err, err))
    snr = float("inf") if ee == 0.0 else 10.0 * math.log10(ea / ee)
    return corr, snr


def _aligned(orig: np.ndarray, prep: np.ndarray, lag: int):
    """Return orig/prep slices aligned at a frame lag (positive = prep delayed)."""
    if lag >= 0:
        a = orig[lag:]
        b = prep[:len(a)]
    else:
        b = prep[-lag:]
        a = orig[:len(b)]
    n = min(len(a), len(b))
    return a[:n], b[:n]


def audio_compare(orig: np.ndarray, prep: np.ndarray, max_lag: int = 9600) -> dict:
    """Compare original vs port decoded PCM (int32 stereo, LSB units).

    Primary numbers (corr_stereo_lag0, snr_stereo_lag0_db) use the interleaved
    stereo L/R stream flattened exactly like the owner's P09-B claim
    (corr 0.99514, SNR 20.13 dB, lag 0). Mono-mix variants are supplementary.
    Best lag is searched on the mono mix over +-max_lag 48 kHz samples and the
    stereo metrics are then re-evaluated at that aligned lag.
    """
    n_frames = min(int(orig.shape[0]), int(prep.shape[0]))
    res = {
        "orig_samples": int(orig.shape[0]),
        "prep_samples": int(prep.shape[0]),
        "sample_delta": int(prep.shape[0] - orig.shape[0]),
        "orig_max_abs": int(np.abs(orig).max()) if orig.size else 0,
        "prep_max_abs": int(np.abs(prep).max()) if prep.size else 0,
        "orig_rms": float(np.sqrt(np.mean(orig.astype(np.float64) ** 2))) if orig.size else 0.0,
        "prep_rms": float(np.sqrt(np.mean(prep.astype(np.float64) ** 2))) if prep.size else 0.0,
        "orig_nonzero": int(np.count_nonzero(orig)),
        "prep_nonzero": int(np.count_nonzero(prep)),
    }
    res["orig_all_zero"] = res["orig_max_abs"] == 0
    res["prep_all_zero"] = res["prep_max_abs"] == 0
    if res["orig_all_zero"] or n_frames == 0:
        return res
    o = orig[:n_frames].astype(np.float64)
    p = prep[:n_frames].astype(np.float64)
    # stereo-interleaved (primary; reproduces the owner's P09-B metric)
    c0, s0 = _corr_snr(o.reshape(-1), p.reshape(-1))
    res["corr_stereo_lag0"] = c0
    res["snr_stereo_lag0_db"] = s0
    # mono mix (supplementary + lag search)
    o_m = o.mean(axis=1)
    p_m = p.mean(axis=1)
    cm0, sm0 = _corr_snr(o_m, p_m)
    res["corr_mono_lag0"] = cm0
    res["snr_mono_lag0_db"] = sm0
    nfft = 1 << int(math.ceil(math.log2(max(2, 2 * n_frames))))
    A = np.fft.rfft(o_m, nfft)
    B = np.fft.rfft(p_m, nfft)
    cc = np.fft.irfft(A * np.conj(B), nfft)
    lags = np.arange(-max_lag, max_lag + 1)
    # cc[k] = sum a[i+k]*b[i] (circular); index k mod nfft
    vals = cc[lags % nfft]
    coarse_lag = int(lags[int(np.argmax(vals))])
    best = None
    for lag in range(coarse_lag - 2, coarse_lag + 3):
        a, b = _aligned(o_m, p_m, lag)
        if len(a) < 16:
            continue
        c, s = _corr_snr(a, b)
        if c is None:
            continue
        if best is None or c > best[0]:
            best = (c, s, lag)
    if best:
        res["corr_mono_best"] = best[0]
        res["snr_mono_best_db"] = best[1]
        res["best_lag_samples"] = best[2]
        res["best_lag_ms"] = round(best[2] * 1000.0 / 48000.0, 4)
        oa, pb = _aligned(o, p, best[2])
        cb, sb = _corr_snr(oa.reshape(-1), pb.reshape(-1))
        res["corr_stereo_best"] = cb
        res["snr_stereo_best_db"] = sb
    else:
        res["corr_mono_best"] = None
        res["snr_mono_best_db"] = None
        res["corr_stereo_best"] = None
        res["snr_stereo_best_db"] = None
        res["best_lag_samples"] = None
    return res


def extract_frame(ffmpeg: str, path: Path, t: float, vf: str | None, timeout: int = 120):
    cmd = [ffmpeg, "-v", "error", "-nostdin", "-ss", f"{t:.6f}", "-i", str(path),
           "-frames:v", "1", "-an", "-sn"]
    if vf:
        cmd += ["-vf", vf]
    cmd += ["-pix_fmt", "yuv420p", "-f", "rawvideo", "-"]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout)
    if p.returncode != 0:
        return None, f"rc={p.returncode} stderr={p.stderr[-200:]!r}"
    if len(p.stdout) != FRAME_BYTES:
        return None, f"bytes={len(p.stdout)} != {FRAME_BYTES}"
    return p.stdout, None


def frame_metrics(o_bytes: bytes, p_bytes: bytes) -> dict:
    o = np.frombuffer(o_bytes, dtype=np.uint8)
    p = np.frombuffer(p_bytes, dtype=np.uint8)
    oy = o[:Y_SIZE].reshape(H, W).astype(np.float64)
    py = p[:Y_SIZE].reshape(H, W).astype(np.float64)
    mse_y = float(np.mean((oy - py) ** 2))
    psnr_y = 99.0 if mse_y == 0 else 10.0 * math.log10(255.0 ** 2 / mse_y)
    mse_all = float(np.mean((o.astype(np.float64) - p.astype(np.float64)) ** 2))
    psnr_all = 99.0 if mse_all == 0 else 10.0 * math.log10(255.0 ** 2 / mse_all)
    # 8x8 block SSIM on luma
    C1 = (0.01 * 255.0) ** 2
    C2 = (0.03 * 255.0) ** 2
    bo = oy.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(H // 8, W // 8, 64)
    bp = py.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(H // 8, W // 8, 64)
    mu_o = bo.mean(-1)
    mu_p = bp.mean(-1)
    var_o = bo.var(-1)
    var_p = bp.var(-1)
    cov = ((bo - mu_o[..., None]) * (bp - mu_p[..., None])).mean(-1)
    ssim_map = ((2 * mu_o * mu_p + C1) * (2 * cov + C2)) / (
        (mu_o ** 2 + mu_p ** 2 + C1) * (var_o + var_p + C2))
    # luma means
    mean_o = float(oy.mean())
    mean_p = float(py.mean())
    return {
        "psnr_y": round(psnr_y, 3),
        "psnr_yuv": round(psnr_all, 3),
        "ssim_y": round(float(ssim_map.mean()), 6),
        "mean_y_orig": round(mean_o, 3),
        "mean_y_port": round(mean_p, 3),
        "orig_black": bool(mean_o <= BLACK_Y_MEAN_MAX),
        "port_black": bool(mean_p <= BLACK_Y_MEAN_MAX),
    }


def luma_ssim(a_bytes: bytes, b_bytes: bytes) -> float:
    """8x8 block SSIM on luma of two yuv420p 1280x720 frames."""
    oy = np.frombuffer(a_bytes, dtype=np.uint8)[:Y_SIZE].reshape(H, W).astype(np.float64)
    py = np.frombuffer(b_bytes, dtype=np.uint8)[:Y_SIZE].reshape(H, W).astype(np.float64)
    C1 = (0.01 * 255.0) ** 2
    C2 = (0.03 * 255.0) ** 2
    bo = oy.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(H // 8, W // 8, 64)
    bp = py.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(H // 8, W // 8, 64)
    mo = bo.mean(-1)
    mp = bp.mean(-1)
    vo = bo.var(-1)
    vp = bp.var(-1)
    cov = ((bo - mo[..., None]) * (bp - mp[..., None])).mean(-1)
    ssim_map = ((2 * mo * mp + C1) * (2 * cov + C2)) / ((mo ** 2 + mp ** 2 + C1) * (vo + vp + C2))
    return float(ssim_map.mean())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--original-dir", required=True)
    ap.add_argument("--original-manifest", required=True,
                    help="fresh extraction manifest written this session")
    ap.add_argument("--committed-extracted-manifest", required=True)
    ap.add_argument("--prepared-dir", required=True,
                    help="port payload root containing movies/movie_XX.mp4")
    ap.add_argument("--prepared-manifest", required=True, help="raw prepare_movies.py output manifest")
    ap.add_argument("--port-payload-source", choices=("regen", "canonical"), default="regen",
                    help="regen = --prepared-dir holds this session's regeneration (raw manifest "
                         "outputs are required to match); canonical = --prepared-dir holds the "
                         "shipped canonical PKG extract bytes, so raw regen manifest output "
                         "differences are recorded as determinism evidence, not mismatches")
    ap.add_argument("--shipped-manifest", required=True, help="shipped candidate manifest (370f53cf)")
    ap.add_argument("--ffmpeg", required=True)
    ap.add_argument("--ffprobe", required=True)
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--no-frames", action="store_true")
    ap.add_argument("--no-audio", action="store_true")
    args = ap.parse_args()

    t_start = time.time()
    orig_dir = Path(args.original_dir)
    prep_dir = Path(args.prepared_dir)
    ffmpeg, ffprobe = args.ffmpeg, args.ffprobe

    fresh_m = json.loads(Path(args.original_manifest).read_text(encoding="utf-8"))
    committed_m = json.loads(Path(args.committed_extracted_manifest).read_text(encoding="utf-8"))
    shipped_m = json.loads(Path(args.shipped_manifest).read_text(encoding="utf-8"))
    raw_m = json.loads(Path(args.prepared_manifest).read_text(encoding="utf-8"))

    fv = fresh_m["videos"]
    cv = {v["index"]: v for v in committed_m["videos"]}
    sv = {v["index"]: v for v in shipped_m["videos"]}
    rv = {v["index"]: v for v in raw_m["videos"]}
    assert len(fv) == 85 and len(sv) == 85 and len(rv) == 85, (len(fv), len(sv), len(rv))

    evidence: dict = {
        "schema": "dgps4.par09.p09b.agent54.v1",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "inputs": {
            "original_dir": str(orig_dir),
            "prepared_dir": str(prep_dir),
            "shipped_manifest_sha256": sha256_file(Path(args.shipped_manifest)),
            "raw_manifest_sha256": sha256_file(Path(args.prepared_manifest)),
            "fresh_original_manifest_sha256": sha256_file(Path(args.original_manifest)),
            "committed_extracted_manifest_sha256": sha256_file(Path(args.committed_extracted_manifest)),
        },
        "checks": {},
        "mismatches": [],
        "movies": [],
    }
    mismatches = evidence["mismatches"]

    # ---------------- 1. original payload identity ----------------
    orig_inv_bad = []
    orig_paths = {}
    orig_hashes = {}
    for v in fv:
        idx = v["index"]
        p = orig_dir / v["pak_path"]
        if not p.is_file():
            orig_inv_bad.append(f"movie_{idx:02d} original missing: {p}")
            continue
        orig_paths[idx] = p
        sz = p.stat().st_size
        sh = sha256_file(p)
        orig_hashes[idx] = (sz, sh)
        c = cv.get(idx)
        s = sv.get(idx)
        if not c or c["sha256"] != sh or c["bytes"] != sz:
            orig_inv_bad.append(f"movie_{idx:02d} fresh original {sh[:12]}/{sz} != committed manifest")
        if s["input"]["sha256"] != sh or s["input"]["bytes"] != sz:
            orig_inv_bad.append(f"movie_{idx:02d} fresh original != shipped manifest input")
        if v["sha256"] != sh or v["bytes"] != sz:
            orig_inv_bad.append(f"movie_{idx:02d} fresh extraction manifest != disk hash")
    orig_total_bytes = sum(sz for sz, _ in orig_hashes.values())
    evidence["checks"]["original_payload_identity"] = {
        "count": len(orig_hashes), "total_bytes": orig_total_bytes,
        "mismatch_count": len(orig_inv_bad), "mismatches": orig_inv_bad[:20],
    }
    mismatches.extend(orig_inv_bad)

    # ---------------- 2. prepared payload identity ----------------
    prep_inv_bad = []
    regen_out_bad = []
    prep_paths = {}
    prep_hashes = {}
    for idx in range(85):
        rel = sv[idx]["output_relpath"]  # movies/movie_XX.mp4
        p = prep_dir / rel
        if not p.is_file():
            prep_inv_bad.append(f"movie_{idx:02d} port payload missing: {p}")
            continue
        prep_paths[idx] = p
        sz = p.stat().st_size
        sh = sha256_file(p)
        prep_hashes[idx] = (sz, sh)
        so = sv[idx]["output"]
        if so["sha256"] != sh or so["bytes"] != sz:
            prep_inv_bad.append(
                f"movie_{idx:02d} port payload {sh[:12]}/{sz} != shipped manifest output {so['sha256'][:12]}/{so['bytes']}")
        ro = rv[idx].get("output") or {}
        if ro.get("sha256") != sh or ro.get("bytes") != sz:
            regen_out_bad.append(f"movie_{idx:02d} raw regen manifest output != disk hash")
    if args.port_payload_source == "regen":
        prep_inv_bad.extend(regen_out_bad)
    prep_total_bytes = sum(sz for sz, _ in prep_hashes.values())
    # pack digest from shipped manifest records + from port disk
    lines_rec = []
    lines_disk = []
    for idx in range(85):
        v = sv[idx]
        lines_rec.append(f"{idx}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n")
        sz, sh = prep_hashes.get(idx, (0, ""))
        lines_disk.append(f"{idx}\t{v['action']}\t{v['input']['sha256']}\t{sh}\t{sz}\n")
    pack_digest_rec = hashlib.sha256("".join(lines_rec).encode("ascii")).hexdigest()
    pack_digest_disk = hashlib.sha256("".join(lines_disk).encode("ascii")).hexdigest()
    declared_digest = shipped_m["summary"].get("pack_digest_sha256")
    pack_digest_ok = declared_digest == pack_digest_rec == pack_digest_disk
    evidence["checks"]["prepared_payload_identity"] = {
        "port_payload_source": args.port_payload_source,
        "count": len(prep_hashes), "total_bytes": prep_total_bytes,
        "shipped_output_bytes": shipped_m["summary"].get("output_bytes"),
        "declared_pack_digest": declared_digest,
        "recomputed_pack_digest_from_records": pack_digest_rec,
        "recomputed_pack_digest_from_disk": pack_digest_disk,
        "pack_digest_ok": pack_digest_ok,
        "raw_regen_output_diff_count": len(regen_out_bad),
        "raw_regen_output_diffs": regen_out_bad[:20],
        "mismatch_count": len(prep_inv_bad), "mismatches": prep_inv_bad[:20],
    }
    mismatches.extend(prep_inv_bad)
    if declared_digest != pack_digest_rec or not pack_digest_ok:
        mismatches.append("pack_digest recomputation differs from shipped manifest")
    # raw regen manifest input hashes vs originals
    raw_in_bad = []
    for idx in range(85):
        ri = rv[idx]["input"]
        sz, sh = orig_hashes.get(idx, (0, ""))
        if ri["sha256"] != sh or ri["bytes"] != sz:
            raw_in_bad.append(f"movie_{idx:02d} raw regen input != fresh original")
    evidence["checks"]["raw_regen_inputs_vs_fresh_originals"] = {
        "mismatch_count": len(raw_in_bad), "mismatches": raw_in_bad[:20],
    }
    mismatches.extend(raw_in_bad)

    # ---------------- 3. probes (parallel) ----------------
    def probe_job(item):
        kind, idx, path = item
        try:
            probe = ffprobe_json(ffprobe, path)
            summ = summarize_probe(probe)
            boxes = scan_boxes(path)
            return kind, idx, summ, boxes, None
        except Exception as exc:
            return kind, idx, None, None, f"{type(exc).__name__}: {exc}"

    jobs = []
    for idx in range(85):
        if idx in orig_paths:
            jobs.append(("orig", idx, orig_paths[idx]))
        if idx in prep_paths:
            jobs.append(("prep", idx, prep_paths[idx]))
    orig_probe, prep_probe, orig_boxes, prep_boxes = {}, {}, {}, {}
    probe_errors = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for kind, idx, summ, boxes, err in ex.map(probe_job, jobs):
            if err:
                probe_errors.append(f"{kind} movie_{idx:02d}: {err}")
                continue
            if kind == "orig":
                orig_probe[idx] = summ
                orig_boxes[idx] = boxes
            else:
                prep_probe[idx] = summ
                prep_boxes[idx] = boxes
    mismatches.extend(probe_errors)

    # ---------------- 4. metadata/stream comparison + manifest accuracy ----------------
    meta_bad = []          # hard parity/metadata mismatches original-vs-port
    envelope_bad = []      # port output envelope violations
    manifest_bad = []      # shipped manifest record vs live probe mismatches
    meta_rows = {}
    dist_orig = {"res": {}, "profile_level": {}, "fps": {}, "audio": {}}
    dist_prep = {"res": {}, "profile_level": {}, "fps": {}, "audio": {}}

    def bump(d, k):
        d[k] = d.get(k, 0) + 1

    def close(a, b, tol):
        if a is None or b is None:
            return False
        return abs(float(a) - float(b)) <= tol

    for idx in range(85):
        if idx not in orig_probe or idx not in prep_probe:
            continue
        o, p = orig_probe[idx], prep_probe[idx]
        ob, pb = orig_boxes[idx], prep_boxes[idx]
        ov, pv = o.get("video") or {}, p.get("video") or {}
        oa, pa = o.get("audio"), p.get("audio")
        sv_i = sv[idx]
        row = {"index": idx, "filename": sv_i["filename"], "category": sv_i["category"]}

        # distributions
        bump(dist_orig["res"], f"{ov.get('width')}x{ov.get('height')}")
        bump(dist_prep["res"], f"{pv.get('width')}x{pv.get('height')}")
        bump(dist_orig["profile_level"], f"{ov.get('profile')}@L{ov.get('level')}")
        bump(dist_prep["profile_level"], f"{pv.get('profile')}@L{pv.get('level')}")
        bump(dist_orig["fps"], str(ov.get("fps")))
        bump(dist_prep["fps"], str(pv.get("fps")))
        bump(dist_orig["audio"], "none" if not oa else f"{oa['codec']} {oa.get('profile')} {oa.get('sample_rate')}Hz {oa.get('channels')}ch")
        bump(dist_prep["audio"], "none" if not pa else f"{pa['codec']} {pa.get('profile')} {pa.get('sample_rate')}Hz {pa.get('channels')}ch")

        cf = Fraction(ov.get("fps") or "0/1")
        pf = Fraction(pv.get("fps") or "0/1")
        fps_eq = cf == pf and cf > 0
        nf_eq = ov.get("nb_frames") == pv.get("nb_frames")
        vdur_delta_ms = None
        if ov.get("duration") is not None and pv.get("duration") is not None:
            vdur_delta_ms = round((pv["duration"] - ov["duration"]) * 1000.0, 3)
        cdur_delta_ms = None
        if o.get("container_duration") is not None and p.get("container_duration") is not None:
            cdur_delta_ms = round((p["container_duration"] - o["container_duration"]) * 1000.0, 3)
        audio_presence_eq = (oa is None) == (pa is None)
        adur_delta_ms = None
        if oa and pa and oa.get("duration") is not None and pa.get("duration") is not None:
            adur_delta_ms = round((pa["duration"] - oa["duration"]) * 1000.0, 3)
        frame_period_ms = 1000.0 / float(cf) if cf > 0 else 41.667
        row["orig"] = {
            "video": {k: ov.get(k) for k in ("codec", "profile", "level", "width", "height",
                                              "pix_fmt", "fps", "nb_frames", "duration",
                                              "bit_rate", "has_b_frames", "start_time",
                                              "display_aspect_ratio")},
            "audio": None if not oa else {k: oa.get(k) for k in ("codec", "profile", "sample_rate",
                                                                 "channels", "duration", "bit_rate",
                                                                 "start_time")},
            "container_duration": o.get("container_duration"),
            "format_name": o.get("format_name"),
            "faststart": ob["faststart"], "has_ctts": ob["has_ctts"],
            "sync_samples": ob["sync_samples"], "top_level_boxes": ob["top_level_boxes"],
        }
        row["port"] = {
            "video": {k: pv.get(k) for k in ("codec", "profile", "level", "width", "height",
                                              "pix_fmt", "fps", "nb_frames", "duration",
                                              "bit_rate", "has_b_frames", "start_time",
                                              "display_aspect_ratio")},
            "audio": None if not pa else {k: pa.get(k) for k in ("codec", "profile", "sample_rate",
                                                                 "channels", "duration", "bit_rate",
                                                                 "start_time")},
            "container_duration": p.get("container_duration"),
            "format_name": p.get("format_name"),
            "faststart": pb["faststart"], "has_ctts": pb["has_ctts"],
            "sync_samples": pb["sync_samples"], "top_level_boxes": pb["top_level_boxes"],
        }
        checks = {
            "fps_equal": fps_eq,
            "nb_frames_equal": nf_eq,
            "video_duration_delta_ms": vdur_delta_ms,
            "container_duration_delta_ms": cdur_delta_ms,
            "audio_presence_equal": audio_presence_eq,
            "audio_duration_delta_ms": adur_delta_ms,
        }
        row["checks"] = checks

        m = f"movie_{idx:02d} ({sv_i['filename']}):"
        if not fps_eq:
            meta_bad.append(f"{m} fps orig {ov.get('fps')} != port {pv.get('fps')}")
        if not nf_eq:
            meta_bad.append(f"{m} nb_frames orig {ov.get('nb_frames')} != port {pv.get('nb_frames')}")
        if vdur_delta_ms is not None and abs(vdur_delta_ms) > frame_period_ms + 0.5:
            meta_bad.append(f"{m} video duration delta {vdur_delta_ms} ms > 1 frame ({frame_period_ms:.3f} ms)")
        if not audio_presence_eq:
            meta_bad.append(f"{m} audio presence orig={oa is not None} port={pa is not None}")
        if oa and pa:
            if oa.get("codec") != pa.get("codec") or oa.get("profile") != pa.get("profile"):
                meta_bad.append(f"{m} audio codec/profile orig {oa.get('codec')}/{oa.get('profile')} != port {pa.get('codec')}/{pa.get('profile')}")
            if oa.get("sample_rate") != pa.get("sample_rate") or oa.get("channels") != pa.get("channels"):
                meta_bad.append(f"{m} audio rate/channels orig {oa.get('sample_rate')}/{oa.get('channels')} != port {pa.get('sample_rate')}/{pa.get('channels')}")
            if adur_delta_ms is not None and abs(adur_delta_ms) > 150.0:
                meta_bad.append(f"{m} audio duration delta {adur_delta_ms} ms > 150 ms")

        # output envelope (uniform720 recipe)
        env_ok = True
        def env_fail(msg):
            nonlocal env_ok
            env_ok = False
            envelope_bad.append(f"{m} {msg}")
        if (pv.get("width"), pv.get("height")) != (W, H):
            env_fail(f"resolution {pv.get('width')}x{pv.get('height')} != {W}x{H}")
        if pv.get("codec") != "h264" or pv.get("profile") != "High" or pv.get("level") != 40:
            env_fail(f"video {pv.get('codec')}/{pv.get('profile')}@L{pv.get('level')} != h264/High@L40")
        if pv.get("pix_fmt") != "yuv420p":
            env_fail(f"pix_fmt {pv.get('pix_fmt')} != yuv420p")
        if pv.get("has_b_frames") not in (0, None):
            env_fail(f"has_b_frames {pv.get('has_b_frames')} != 0")
        if pb["has_ctts"]:
            env_fail("prepared has ctts box (B-frames)")
        if not pb["faststart"]:
            env_fail(f"not faststart: {pb['top_level_boxes']}")
        if p.get("video_stream_count") != 1 or p.get("other_stream_count", 0) != 0:
            env_fail(f"stream counts v={p.get('video_stream_count')} a={p.get('audio_stream_count')} other={p.get('other_stream_count')}")
        if pa is not None:
            if pa.get("codec") != "aac" or pa.get("profile") != "LC" or pa.get("sample_rate") != 48000 or pa.get("channels") != 2:
                env_fail(f"audio {pa.get('codec')}/{pa.get('profile')} {pa.get('sample_rate')}Hz {pa.get('channels')}ch")
            if p.get("audio_stream_count") != 1:
                env_fail(f"audio_stream_count {p.get('audio_stream_count')} != 1")
        elif p.get("audio_stream_count") != 0:
            env_fail("port has audio but original has none")
        if "mp4" not in (p.get("format_name") or ""):
            env_fail(f"container {p.get('format_name')}")
        row["envelope_ok"] = env_ok

        # manifest record accuracy vs live probe
        inp = sv_i["input"]
        out = sv_i["output"]
        def rec_cmp(rec, summ, kind):
            v = summ.get("video") or {}
            a = summ.get("audio")
            pairs = [
                ("width", v.get("width")), ("height", v.get("height")),
                ("video_codec", v.get("codec")), ("profile", v.get("profile")),
                ("level", v.get("level")), ("pix_fmt", v.get("pix_fmt")),
                ("fps", v.get("fps")), ("nb_frames", v.get("nb_frames")),
                ("has_audio", a is not None),
            ]
            for k, live in pairs:
                if rec.get(k) != live:
                    manifest_bad.append(f"{m} {kind} manifest.{k}={rec.get(k)!r} != live {live!r}")
            # durations compared at 1e-4 s (manifest rounds to 6 dp)
            if not close(rec.get("duration"), v.get("duration"), 1e-4):
                manifest_bad.append(f"{m} {kind} manifest.duration={rec.get('duration')} != live {v.get('duration')}")
            if a is not None:
                if rec.get("audio_codec") != a.get("codec"):
                    manifest_bad.append(f"{m} {kind} manifest.audio_codec={rec.get('audio_codec')!r} != live {a.get('codec')!r}")
                if rec.get("audio_profile") != a.get("profile"):
                    manifest_bad.append(f"{m} {kind} manifest.audio_profile={rec.get('audio_profile')!r} != live {a.get('profile')!r}")
                if rec.get("audio_sample_rate") != a.get("sample_rate"):
                    manifest_bad.append(f"{m} {kind} manifest.audio_sample_rate={rec.get('audio_sample_rate')} != live {a.get('sample_rate')}")
                if rec.get("audio_channels") != a.get("channels"):
                    manifest_bad.append(f"{m} {kind} manifest.audio_channels={rec.get('audio_channels')} != live {a.get('channels')}")
                if not close(rec.get("audio_duration"), a.get("duration"), 1e-4):
                    manifest_bad.append(f"{m} {kind} manifest.audio_duration={rec.get('audio_duration')} != live {a.get('duration')}")
        rec_cmp(inp, o, "input")
        rec_cmp(out, p, "output")
        if inp.get("faststart") != ob["faststart"]:
            manifest_bad.append(f"{m} input manifest.faststart={inp.get('faststart')} != live {ob['faststart']}")
        if out.get("faststart") != pb["faststart"]:
            manifest_bad.append(f"{m} output manifest.faststart={out.get('faststart')} != live {pb['faststart']}")
        if out.get("has_ctts") != pb["has_ctts"]:
            manifest_bad.append(f"{m} output manifest.has_ctts={out.get('has_ctts')} != live {pb['has_ctts']}")
        meta_rows[idx] = row

    vdur_deltas = [r["checks"]["video_duration_delta_ms"] for r in meta_rows.values()
                   if r["checks"]["video_duration_delta_ms"] is not None]
    cdur_deltas = [r["checks"]["container_duration_delta_ms"] for r in meta_rows.values()
                   if r["checks"]["container_duration_delta_ms"] is not None]
    adur_deltas = [r["checks"]["audio_duration_delta_ms"] for r in meta_rows.values()
                   if r["checks"]["audio_duration_delta_ms"] is not None]
    evidence["checks"]["metadata_streams"] = {
        "movies_compared": len(meta_rows),
        "fps_equal_count": sum(1 for r in meta_rows.values() if r["checks"]["fps_equal"]),
        "nb_frames_equal_count": sum(1 for r in meta_rows.values() if r["checks"]["nb_frames_equal"]),
        "audio_presence_equal_count": sum(1 for r in meta_rows.values() if r["checks"]["audio_presence_equal"]),
        "video_duration_delta_ms": {
            "min": min(vdur_deltas) if vdur_deltas else None,
            "max": max(vdur_deltas) if vdur_deltas else None,
            "max_abs": max((abs(x) for x in vdur_deltas), default=None),
        },
        "container_duration_delta_ms": {
            "min": min(cdur_deltas) if cdur_deltas else None,
            "max": max(cdur_deltas) if cdur_deltas else None,
            "max_abs": max((abs(x) for x in cdur_deltas), default=None),
        },
        "audio_duration_delta_ms": {
            "min": min(adur_deltas) if adur_deltas else None,
            "max": max(adur_deltas) if adur_deltas else None,
            "max_abs": max((abs(x) for x in adur_deltas), default=None),
        },
        "distributions_original": dist_orig,
        "distributions_port": dist_prep,
        "mismatch_count": len(meta_bad),
        "mismatches": meta_bad[:40],
    }
    evidence["checks"]["port_output_envelope"] = {
        "violation_count": len(envelope_bad), "violations": envelope_bad[:40],
        "faststart_count": sum(1 for r in meta_rows.values() if r["port"]["faststart"]),
        "no_ctts_count": sum(1 for r in meta_rows.values() if not r["port"]["has_ctts"]),
        "has_b_frames_zero_count": sum(1 for r in meta_rows.values()
                                       if (r["port"]["video"].get("has_b_frames") in (0, None))),
    }
    evidence["checks"]["manifest_record_accuracy"] = {
        "mismatch_count": len(manifest_bad), "mismatches": manifest_bad[:40],
    }
    mismatches.extend(meta_bad)
    mismatches.extend(envelope_bad)
    mismatches.extend(manifest_bad)

    # ---------------- 5. audio decoded samples ----------------
    audio_rows = {}
    if not args.no_audio:
        audio_jobs = []
        for idx in range(85):
            oa = (orig_probe.get(idx) or {}).get("audio")
            if oa is not None and idx in orig_paths:
                audio_jobs.append(("orig", idx, orig_paths[idx]))
            pa = (prep_probe.get(idx) or {}).get("audio")
            if pa is not None and idx in prep_paths:
                audio_jobs.append(("prep", idx, prep_paths[idx]))

        def pcm_job(item):
            kind, idx, path = item
            try:
                return kind, idx, decode_pcm(ffmpeg, path), None
            except Exception as exc:
                return kind, idx, None, f"{type(exc).__name__}: {exc}"

        pcm = {"orig": {}, "prep": {}}
        pcm_err = []
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            for kind, idx, arr, err in ex.map(pcm_job, audio_jobs):
                if err:
                    pcm_err.append(f"{kind} movie_{idx:02d}: {err}")
                else:
                    pcm[kind][idx] = arr
        mismatches.extend(pcm_err)
        audio_mismatch = []
        silent_orig = silent_ok_zero = silent_ok_near = silent_bad = 0
        audible = []
        for idx in range(85):
            o_arr = pcm["orig"].get(idx)
            p_arr = pcm["prep"].get(idx)
            if o_arr is None and p_arr is None:
                audio_rows[idx] = {"has_audio": False}
                continue
            if o_arr is None or p_arr is None:
                audio_mismatch.append(f"movie_{idx:02d}: audio stream decode missing on one side")
                audio_rows[idx] = {"has_audio": True, "mismatch": "missing_side"}
                continue
            m = audio_compare(o_arr, p_arr)
            m["has_audio"] = True
            audio_rows[idx] = m
            if m["orig_all_zero"]:
                silent_orig += 1
                if m["prep_all_zero"]:
                    silent_ok_zero += 1
                    m["silence_class"] = "original_silent_preserved_exact_zero"
                elif m["prep_max_abs"] <= 8:
                    silent_ok_near += 1
                    m["silence_class"] = "original_silent_preserved_near_zero"
                else:
                    silent_bad += 1
                    m["silence_class"] = "original_silent_port_audible"
                    audio_mismatch.append(
                        f"movie_{idx:02d}: original audio digitally silent but port max_abs={m['prep_max_abs']} rms={m['prep_rms']:.2f}")
            else:
                m["silence_class"] = "original_audible"
                audible.append(idx)
                if m["prep_all_zero"]:
                    audio_mismatch.append(f"movie_{idx:02d}: original audible but port decoded PCM all zero")
                else:
                    if m.get("best_lag_samples") not in (0, None):
                        audio_mismatch.append(
                            f"movie_{idx:02d}: audio lag {m.get('best_lag_samples')} samples ({m.get('best_lag_ms')} ms)")
                    if (m.get("corr_stereo_lag0") or 0) < 0.99:
                        audio_mismatch.append(
                            f"movie_{idx:02d}: stereo audio correlation {m.get('corr_stereo_lag0')} < 0.99")
                    if m.get("snr_stereo_lag0_db") is not None and m["snr_stereo_lag0_db"] < 15.0:
                        audio_mismatch.append(f"movie_{idx:02d}: stereo audio SNR {m['snr_stereo_lag0_db']} dB < 15 dB")
        audible_metrics = [audio_rows[i] for i in audible if isinstance(audio_rows.get(i), dict)]
        evidence["checks"]["audio_decoded_samples"] = {
            "metric_convention": "primary corr/snr = stereo-interleaved L,R PCM (s16le) at lag 0, the "
                                 "same convention as the owner P09-B claim (0.99514 / 20.13 dB / lag 0); "
                                 "mono-mix values are supplementary; lag searched on mono mix +-9600 samples",
            "movies_with_audio": sum(1 for r in audio_rows.values() if r.get("has_audio")),
            "movies_without_audio": sum(1 for r in audio_rows.values() if not r.get("has_audio")),
            "original_digitally_silent": silent_orig,
            "silent_preserved_exact_zero": silent_ok_zero,
            "silent_preserved_near_zero_le8lsb": silent_ok_near,
            "silent_became_audible": silent_bad,
            "original_audible_movies": [f"movie_{i:02d}" for i in audible],
            "audible_metrics": [
                {k: audio_rows[i].get(k) for k in (
                    "orig_samples", "prep_samples", "sample_delta", "orig_max_abs",
                    "prep_max_abs", "orig_rms", "prep_rms", "corr_stereo_lag0", "snr_stereo_lag0_db",
                    "corr_stereo_best", "snr_stereo_best_db", "corr_mono_lag0", "snr_mono_lag0_db",
                    "corr_mono_best", "snr_mono_best_db", "best_lag_samples", "best_lag_ms")}
                | {"index": i} for i in audible
            ],
            "mismatch_count": len(audio_mismatch),
            "mismatches": audio_mismatch[:40],
        }
        mismatches.extend(audio_mismatch)
    evidence["audio_rows"] = {f"movie_{i:02d}": r for i, r in audio_rows.items()}

    # ---------------- 6. video decoded samples ----------------
    frame_summary = None
    if not args.no_frames:
        # timestamps per movie from original fps/nb_frames
        ts_map = {}
        for idx in range(85):
            r = meta_rows.get(idx)
            if not r:
                continue
            v = r["orig"]["video"]
            fps = Fraction(v.get("fps") or "0/1")
            nbf = v.get("nb_frames") or 0
            if fps <= 0 or nbf <= 0:
                continue
            ts = []
            for k, frac in enumerate(SAMPLE_FRACTIONS):
                n = int(round((frac * nbf) - 0.5))
                n = max(1, min(nbf - 1, n))  # avoid frame 0 seek edge on some clips
                t = n * fps.denominator / fps.numerator - 0.0005
                ts.append((k, n, max(0.0, t)))
            ts_map[idx] = ts

        def sample_job(job):
            idx, kind, k, n, t = job
            path = orig_paths[idx] if kind == "orig" else prep_paths[idx]
            vf = VIDEO_FILTER if kind == "orig" else None
            try:
                data, err = extract_frame(ffmpeg, path, t, vf)
                return idx, kind, k, n, t, data, err
            except Exception as exc:
                return idx, kind, k, n, t, None, f"{type(exc).__name__}: {exc}"

        jobs = []
        for idx, ts in ts_map.items():
            for k, n, t in ts:
                jobs.append((idx, "orig", k, n, t))
                jobs.append((idx, "prep", k, n, t))
        frames = {"orig": {}, "prep": {}}
        frame_errors = []
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            for idx, kind, k, n, t, data, err in ex.map(sample_job, jobs):
                if err:
                    frame_errors.append(f"{kind} movie_{idx:02d} sample{k}: {err}")
                else:
                    frames[kind][(idx, k)] = data
        mismatches.extend(frame_errors)

        per_movie = {}
        black_regressions = []
        frame_mismatches = []
        bar_checks = []
        all_ssim, all_psnr = [], []
        for idx, ts in ts_map.items():
            samples = []
            for k, n, t in ts:
                ob = frames["orig"].get((idx, k))
                pb = frames["prep"].get((idx, k))
                if ob is None or pb is None:
                    samples.append({"sample": k, "frame": n, "t": round(t, 6), "error": "missing_frame"})
                    frame_mismatches.append(f"movie_{idx:02d} sample{k} frame {n}: missing decoded frame")
                    continue
                fm = frame_metrics(ob, pb)
                fm.update({"sample": k, "frame": n, "t": round(t, 6)})
                samples.append(fm)
                all_ssim.append(fm["ssim_y"])
                all_psnr.append(fm["psnr_y"])
                if (not fm["orig_black"]) and fm["port_black"]:
                    black_regressions.append(f"movie_{idx:02d} sample{k} frame {n}: original mean_y={fm['mean_y_orig']} but port mean_y={fm['mean_y_port']}")
                if fm["orig_black"] and not fm["port_black"]:
                    frame_mismatches.append(f"movie_{idx:02d} sample{k} frame {n}: original black but port mean_y={fm['mean_y_port']}")
                if fm["ssim_y"] < 0.90:
                    frame_mismatches.append(f"movie_{idx:02d} sample{k} frame {n}: luma SSIM {fm['ssim_y']} < 0.90")
                if fm["psnr_y"] < 25.0:
                    frame_mismatches.append(f"movie_{idx:02d} sample{k} frame {n}: luma PSNR {fm['psnr_y']} dB < 25 dB")
            # uniform720 geometry check for wider-than-16:9 sources:
            # correct reference = original through the same scale+pad filter
            # (ssim_y/psnr_y above); negative control = direct 1280x720 stretch
            # (wrong aspect) which must score far lower. Also assert both pad
            # bands (expected 69 rows each for 1320x600 -> 1280x582 active) are
            # near limited-range black (Y~16; the lossy encode keeps the pad rows
            # at mean ~16.0-16.6 and deblocking bleed stays below row mean 20).
            ov = meta_rows[idx]["orig"]["video"]
            o_w, o_h = ov.get("width") or 0, ov.get("height") or 0
            if o_w > 0 and o_h > 0 and (o_w / o_h) > (16.0 / 9.0 + 0.01):
                expected_active_h = int(round(1280.0 * o_h / o_w))  # 1320x600 -> 582
                expected_each_pad = (H - expected_active_h) // 2    # -> 69
                for s in samples:
                    k = s["sample"]
                    pb = frames["prep"].get((idx, k))
                    if pb is None or s.get("port_black"):
                        continue
                    py = np.frombuffer(pb, dtype=np.uint8)[:Y_SIZE].reshape(H, W).astype(np.float64)
                    row_mean = py.mean(axis=1)
                    top_band = row_mean[:expected_each_pad]
                    bot_band = row_mean[H - expected_each_pad:]
                    s["pad_top_mean_y"] = round(float(top_band.mean()), 3)
                    s["pad_bottom_mean_y"] = round(float(bot_band.mean()), 3)
                    s["pad_top_max_row_mean_y"] = round(float(top_band.max()), 3)
                    s["pad_bottom_max_row_mean_y"] = round(float(bot_band.max()), 3)
                    wrong, werr = extract_frame(ffmpeg, orig_paths[idx], s["t"], "scale=1280:720")
                    if wrong is None:
                        frame_mismatches.append(
                            f"movie_{idx:02d} sample{k}: wrong-stretch control extract failed: {werr}")
                        continue
                    s["ssim_vs_wrong_stretch_ref"] = round(luma_ssim(wrong, pb), 6)
                    if abs(s["pad_top_mean_y"] - 16.0) > 1.5 or abs(s["pad_bottom_mean_y"] - 16.0) > 1.5:
                        frame_mismatches.append(
                            f"movie_{idx:02d} sample{k}: pad band mean Y top={s['pad_top_mean_y']} bottom={s['pad_bottom_mean_y']} not near limited-range black 16")
                    if s["pad_top_max_row_mean_y"] > 20.0 or s["pad_bottom_max_row_mean_y"] > 20.0:
                        frame_mismatches.append(
                            f"movie_{idx:02d} sample{k}: pad band contains bright row top_max={s['pad_top_max_row_mean_y']} bottom_max={s['pad_bottom_max_row_mean_y']}")
                    if s["ssim_y"] <= s["ssim_vs_wrong_stretch_ref"] + 0.1:
                        frame_mismatches.append(
                            f"movie_{idx:02d} sample{k}: geometry control failed correct_ref_ssim={s['ssim_y']} wrong_stretch_ssim={s['ssim_vs_wrong_stretch_ref']}")
                used = [s for s in samples if "ssim_vs_wrong_stretch_ref" in s]
                if used:
                    bar_checks.append({
                        "index": idx, "orig_wh": f"{o_w}x{o_h}",
                        "expected_active_h": expected_active_h,
                        "expected_pad_each": expected_each_pad,
                        "samples_used": len(used),
                        "top_pad_mean_y": [s["pad_top_mean_y"] for s in used],
                        "bottom_pad_mean_y": [s["pad_bottom_mean_y"] for s in used],
                        "top_pad_max_row_mean_y": max(s["pad_top_max_row_mean_y"] for s in used),
                        "bottom_pad_max_row_mean_y": max(s["pad_bottom_max_row_mean_y"] for s in used),
                        "ssim_correct_ref": [s["ssim_y"] for s in used],
                        "ssim_wrong_stretch_ref": [s["ssim_vs_wrong_stretch_ref"] for s in used],
                    })
                else:
                    frame_mismatches.append(f"movie_{idx:02d}: no non-black sample for geometry pad check")
            ok_samples = [s for s in samples if "ssim_y" in s]
            per_movie[idx] = {
                "filename": meta_rows[idx]["filename"],
                "orig_wh": f"{meta_rows[idx]['orig']['video'].get('width')}x{meta_rows[idx]['orig']['video'].get('height')}",
                "nb_frames": meta_rows[idx]["orig"]["video"].get("nb_frames"),
                "samples": samples,
                "ssim_min": min((s["ssim_y"] for s in ok_samples), default=None),
                "ssim_mean": round(sum(s["ssim_y"] for s in ok_samples) / len(ok_samples), 6) if ok_samples else None,
                "psnr_min": min((s["psnr_y"] for s in ok_samples), default=None),
                "psnr_mean": round(sum(s["psnr_y"] for s in ok_samples) / len(ok_samples), 3) if ok_samples else None,
            }
        frame_summary = {
            "movies_sampled": len(per_movie),
            "samples_per_movie": len(SAMPLE_FRACTIONS),
            "total_sample_pairs": len(all_ssim),
            "ssim_y_min": round(min(all_ssim), 6) if all_ssim else None,
            "ssim_y_mean": round(sum(all_ssim) / len(all_ssim), 6) if all_ssim else None,
            "psnr_y_min": min(all_psnr) if all_psnr else None,
            "psnr_y_mean": round(sum(all_psnr) / len(all_psnr), 3) if all_psnr else None,
            "black_regressions": black_regressions,
            "letterbox_bar_checks": bar_checks,
            "mismatch_count": len(frame_mismatches) + len(frame_errors),
            "mismatches": (frame_errors + frame_mismatches)[:40],
        }
        mismatches.extend(frame_mismatches)
    evidence["checks"]["video_decoded_samples"] = frame_summary
    evidence["movie_frames"] = per_movie if not args.no_frames else {}

    # metadata rows in evidence
    evidence["movies"] = [meta_rows[i] for i in sorted(meta_rows)]
    # remove bulky per-sample frames from top-level evidence (per-movie summary only keeps ssim)
    evidence["summary"] = {
        "verdict": "PASS" if not mismatches else "MISMATCH",
        "mismatch_count": len(mismatches),
        "mismatches_sample": mismatches[:50],
        "wall_seconds": round(time.time() - t_start, 2),
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "ffmpeg_sha256": sha256_file(Path(ffmpeg)),
        "ffprobe_sha256": sha256_file(Path(ffprobe)),
    }
    out = Path(args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(evidence, indent=1), encoding="utf-8")
    print(f"VERDICT {evidence['summary']['verdict']} mismatches={len(mismatches)} "
          f"movies={len(meta_rows)} wall={evidence['summary']['wall_seconds']}s")
    for k, v in evidence["checks"].items():
        if isinstance(v, dict):
            keys = {kk: v[kk] for kk in ("mismatch_count", "violation_count", "pack_digest_ok",
                                         "movies_compared", "fps_equal_count", "nb_frames_equal_count",
                                         "audio_presence_equal_count", "mismatch_count",
                                         "original_digitally_silent", "silent_preserved_exact_zero",
                                         "silent_became_audible", "total_sample_pairs",
                                         "ssim_y_min", "ssim_y_mean", "psnr_y_min",
                                         "black_regressions") if kk in v}
            print(f"  {k}: {json.dumps(keys)[:400]}")
        elif v is None:
            print(f"  {k}: skipped")
    return 0 if not mismatches else 2


if __name__ == "__main__":
    raise SystemExit(main())
