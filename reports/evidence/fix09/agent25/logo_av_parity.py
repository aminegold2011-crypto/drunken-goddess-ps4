#!/usr/bin/env python3
"""fix09 helper (agent-25): decoded A/V parity of original boot logos vs canonical 720p payloads.

Compares, for the three boot logos (EN/JP/SC):
  original UE5 pak-extracted 1920x1080 High@L4.2 MP4
  canonical uniform720 port payload (byte-identical to 370f53cf outputs movie_68/69/70)

Measured:
  * ffprobe stream/format metadata side-by-side
  * full ffmpeg decode error scan both sides
  * video: original scaled/padded with the exact section 5.1 filter vs port video:
    SSIM + PSNR per-frame stats (frame count must equal 973)
  * audio: decoded s16le PCM comparison (sample counts, best cross-correlation lag,
    correlation coefficient, SNR dB, max abs diff, RMS)
  * file hashes/sizes

Run with pinned ffmpeg 9.1 (sha256 ed8f66cb...) and Python 3.12.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

FFMPEG = Path(r"C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe")
FFPROBE = Path(r"C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe")
LOGO_EN = "T_PRERENDER_OP_EN.mp4"
LOGO_JP = "T_PRERENDER_OP_JP.mp4"
LOGO_SC = "T_PRERENDER_OP_SC.mp4"
LOGOS = [("EN", LOGO_EN, 68), ("JP", LOGO_JP, 69), ("SC", LOGO_SC, 70)]
SCALE_FILTER = (
    "scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,"
    "pad=1280:720:(ow-iw)/2:(oh-ih)/2:black"
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def probe(path: Path) -> dict:
    out = subprocess.run(
        [str(FFPROBE), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, check=False,
    )
    doc = json.loads(out.stdout or "{}")
    v = next(s for s in doc["streams"] if s["codec_type"] == "video")
    a = next((s for s in doc["streams"] if s["codec_type"] == "audio"), None)
    return {
        "format": {k: doc["format"].get(k) for k in ("format_name", "duration", "size", "bit_rate", "start_time")},
        "video": {k: v.get(k) for k in (
            "codec_name", "profile", "level", "width", "height", "pix_fmt", "r_frame_rate",
            "avg_frame_rate", "nb_frames", "duration", "start_time", "bit_rate", "has_b_frames",
            "sample_aspect_ratio", "display_aspect_ratio", "color_space", "color_range",
        )},
        "audio": None if a is None else {k: a.get(k) for k in (
            "codec_name", "profile", "sample_rate", "channels", "channel_layout", "nb_frames",
            "duration", "start_time", "bit_rate",
        )},
    }


def decode_scan(path: Path) -> dict:
    res = subprocess.run(
        [str(FFMPEG), "-hide_banner", "-nostdin", "-v", "error", "-i", str(path), "-f", "null", "-"],
        capture_output=True, text=True, check=False,
    )
    lines = [ln for ln in res.stderr.splitlines() if ln.strip()]
    return {"returncode": res.returncode, "error_lines": len(lines), "first_errors": lines[:3]}


def quality_pass(orig: Path, port: Path, kind: str, stats_path: Path, threads: int) -> dict:
    stats_path.parent.mkdir(parents=True, exist_ok=True)
    if stats_path.exists():
        stats_path.unlink()
    filt = kind if kind == "ssim" else "psnr"
    lavfi = (
        f"[0:v]{SCALE_FILTER},format=yuv420p[ref];"
        f"[ref][1:v]{filt}=stats_file={stats_path.as_posix()}"
    )
    cmd = [
        str(FFMPEG), "-hide_banner", "-nostdin", "-v", "info", "-y",
        "-threads", str(threads), "-i", str(orig), "-threads", str(threads), "-i", str(port),
        "-lavfi", lavfi, "-an", "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    summary = None
    if kind == "ssim":
        m = re.search(
            r"SSIM Y:([0-9.]+) \(([0-9.]+)\) U:([0-9.]+) \([0-9.]+\) V:([0-9.]+) \([0-9.]+\) "
            r"All:([0-9.]+) \(([0-9.]+)\)",
            res.stderr,
        )
        if m:
            summary = {"Y": float(m.group(1)), "U": float(m.group(3)), "V": float(m.group(4)),
                       "All": float(m.group(5)), "All_dB": float(m.group(6))}
    else:
        m = re.search(r"PSNR y:([0-9.inf]+) u:([0-9.inf]+) v:([0-9.inf]+) average:([0-9.inf]+) min:([0-9.inf]+) max:([0-9.inf]+)", res.stderr)
        if m:
            summary = {k: float(v) for k, v in zip(("y", "u", "v", "average", "min", "max"), m.groups())}
    per_frame = []
    if stats_path.exists():
        for ln in stats_path.read_text(encoding="ascii", errors="replace").splitlines():
            fields = dict(tok.split(":", 1) for tok in ln.split() if ":" in tok)
            if kind == "ssim":
                per_frame.append(float(fields.get("All", "nan")))
            else:
                per_frame.append(float(fields.get("psnr_avg", "nan")))
    arr = np.array(per_frame, dtype=np.float64)
    finite = arr[np.isfinite(arr)]
    return {
        "returncode": res.returncode,
        "summary": summary,
        "frames": int(arr.size),
        "frames_infinite": int(arr.size - finite.size) if kind == "psnr" and arr.size else None,
        "frame_mean_finite": float(np.mean(finite)) if finite.size else None,
        "frame_min_finite": float(np.min(finite)) if finite.size else None,
        "frame_max_finite": float(np.max(finite)) if finite.size else None,
        "frames_below_30db": int(np.sum(finite < 30.0)) if kind == "psnr" and finite.size else None,
        "tail": [ln for ln in res.stderr.splitlines() if ln.strip()][-3:],
    }


def decode_pcm(path: Path) -> np.ndarray:
    res = subprocess.run(
        [str(FFMPEG), "-hide_banner", "-nostdin", "-v", "error", "-i", str(path),
         "-vn", "-ac", "2", "-ar", "48000", "-f", "s16le", "-acodec", "pcm_s16le", "-"],
        capture_output=True, check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"pcm decode failed for {path}: {res.stderr[:300]!r}")
    return np.frombuffer(res.stdout, dtype=np.int16).reshape(-1, 2).astype(np.float64)


def xcorr_best_lag(ref: np.ndarray, other: np.ndarray, max_lag: int = 12000) -> tuple[int, float]:
    """Best integer lag (samples) maximizing normalized correlation in [-max_lag, +max_lag]."""
    n = len(ref)
    m = len(other)
    size = 1
    while size < n + m:
        size <<= 1
    fr = np.fft.rfft(ref - ref.mean(), size)
    fo = np.fft.rfft(other - other.mean(), size)
    cc = np.fft.irfft(fr * np.conj(fo), size)
    norms = np.sqrt(np.sum((ref - ref.mean()) ** 2) * np.sum((other - other.mean()) ** 2))
    # lag L means ref[i] aligns with other[i-L] -> index L (mod size) in cc
    lags = np.arange(-max_lag, max_lag + 1)
    vals = np.array([cc[L % size] for L in lags]) / norms
    idx = int(np.argmax(vals))
    return int(lags[idx]), float(vals[idx])


def audio_compare(orig_pcm: np.ndarray, port_pcm: np.ndarray) -> dict:
    out = {"orig_samples": int(orig_pcm.shape[0]), "port_samples": int(port_pcm.shape[0]),
           "channels": 2, "sample_rate": 48000}
    out["orig_duration_s"] = orig_pcm.shape[0] / 48000.0
    out["port_duration_s"] = port_pcm.shape[0] / 48000.0
    n = min(orig_pcm.shape[0], port_pcm.shape[0])
    per_ch = []
    for ch in range(2):
        a = orig_pcm[:n, ch]
        b = port_pcm[:n, ch]
        ra = float(np.sqrt(np.mean(a * a)))
        rb = float(np.sqrt(np.mean(b * b)))
        diff0 = a - b
        rms0 = float(np.sqrt(np.mean(diff0 * diff0)))
        corr0 = float(np.corrcoef(a, b)[0, 1]) if ra > 0 and rb > 0 else 0.0
        snr0 = float(20 * np.log10(ra / rms0)) if rms0 > 0 else float("inf")
        lag, corr_best = xcorr_best_lag(a, b)
        if lag >= 0:
            aa = a[lag:n]
            bb = b[:n - lag]
        else:
            aa = a[:n + lag]
            bb = b[-lag:n]
        diff = aa - bb
        rms_ref = float(np.sqrt(np.mean(aa * aa)))
        rms_d = float(np.sqrt(np.mean(diff * diff)))
        snr = float(20 * np.log10(rms_ref / rms_d)) if rms_d > 0 else float("inf")
        per_ch.append({
            "channel": ch,
            "rms_orig": ra, "rms_port": rb,
            "corr_lag0": corr0, "snr_db_lag0": snr0,
            "best_lag_samples": lag, "best_lag_ms": lag / 48.0,
            "corr_best": corr_best, "snr_db_best": snr,
            "max_abs_diff_best": float(np.max(np.abs(diff))) if diff.size else None,
            "rms_diff_best": rms_d,
            "orig_peak": float(np.max(np.abs(a))), "port_peak": float(np.max(np.abs(b))),
        })
    out["channels_detail"] = per_ch
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig-dir", default=r"work\fix09\video_src\Logo")
    ap.add_argument("--port-dir", default=r"work\fix09\prep_main\movies")
    ap.add_argument("--out", default=r"work\fix09\logo_av_parity.json")
    ap.add_argument("--stats-dir", default=r"work\fix09\parity_stats")
    ap.add_argument("--threads", type=int, default=4)
    args = ap.parse_args()

    orig_dir = Path(args.orig_dir)
    port_dir = Path(args.port_dir)
    stats_dir = Path(args.stats_dir)
    results = {
        "agent": "agent-25",
        "task": "fix09",
        "ffmpeg_sha256": sha256_file(FFMPEG),
        "ffprobe_sha256": sha256_file(FFPROBE),
        "orig_dir": str(orig_dir),
        "port_dir": str(port_dir),
        "scale_filter": SCALE_FILTER,
        "logos": {},
    }
    all_ok = True
    for tag, orig_name, idx in LOGOS:
        orig = orig_dir / orig_name
        port = port_dir / f"movie_{idx:02d}.mp4"
        entry = {
            "index": idx,
            "orig_path": str(orig),
            "port_path": str(port),
            "orig_bytes": orig.stat().st_size,
            "orig_sha256": sha256_file(orig),
            "port_bytes": port.stat().st_size,
            "port_sha256": sha256_file(port),
        }
        entry["probe_orig"] = probe(orig)
        entry["probe_port"] = probe(port)
        entry["decode_orig"] = decode_scan(orig)
        entry["decode_port"] = decode_scan(port)
        entry["ssim"] = quality_pass(orig, port, "ssim", stats_dir / f"{tag}_ssim.log", args.threads)
        entry["psnr"] = quality_pass(orig, port, "psnr", stats_dir / f"{tag}_psnr.log", args.threads)
        pcm_o = decode_pcm(orig)
        pcm_p = decode_pcm(port)
        entry["audio"] = audio_compare(pcm_o, pcm_p)
        keep = (
            entry["decode_orig"]["returncode"] == 0
            and entry["decode_orig"]["error_lines"] == 0
            and entry["decode_port"]["returncode"] == 0
            and entry["decode_port"]["error_lines"] == 0
            and entry["ssim"]["frames"] == 973
            and entry["psnr"]["frames"] == 973
            and entry["ssim"]["summary"] is not None
            and entry["psnr"]["summary"] is not None
        )
        entry["parity_checks_ok"] = bool(keep)
        all_ok = all_ok and keep
        results["logos"][tag] = entry
        print(
            f"[{tag}] idx={idx} orig={entry['orig_bytes']}B {entry['orig_sha256'][:16]} "
            f"port={entry['port_bytes']}B {entry['port_sha256'][:16]} "
            f"ssim_all={entry['ssim']['summary']['All'] if entry['ssim']['summary'] else None} "
            f"ssim_frames={entry['ssim']['frames']} psnr_avg={entry['psnr']['summary']['average'] if entry['psnr']['summary'] else None} "
            f"psnr_min={entry['psnr']['summary']['min'] if entry['psnr']['summary'] else None} "
            f"decode_err={entry['decode_orig']['error_lines']}/{entry['decode_port']['error_lines']} "
            f"audio_corr0={entry['audio']['channels_detail'][0]['corr_lag0']:.6f} "
            f"audio_lag={entry['audio']['channels_detail'][0]['best_lag_samples']} "
            f"audio_snr={entry['audio']['channels_detail'][0]['snr_db_best']:.2f}dB",
            flush=True,
        )
    results["all_parity_checks_ok"] = bool(all_ok)
    Path(args.out).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {args.out} all_ok={all_ok}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
