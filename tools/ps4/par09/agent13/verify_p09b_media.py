#!/usr/bin/env python3
"""P09-B independent verifier - original vs prepared (uniform720) movie metadata,
streams, decode integrity and decoded samples (audio PCM + sampled video frames).

Helper: agent-13 (task par09).  No original media is copied into git; all
per-movie hashes/metrics are derived evidence written to a small JSON report.

Compared against the ORIGINAL game:
  * original movies are freshly carved from the shipping pak with
    tools/video/extract_videos.py (85 files, 484,012,981 B)
  * prepared movies come from the canonical c1d9a22a PKG extract
    (uroot/movies/movie_00..84.mp4, manifest 370f53cf... 292,017 B)

Checks (all real tool outputs):
  1. prepared manifest provenance/pins + pack_digest recomputation
  2. original fresh extraction vs committed extracted_manifest / video_inventory
  3. prepared disk payload sha256/bytes vs manifest outputs
  4. ffprobe (FFmpeg 9.1) streams/format for all 85 originals + 85 prepared,
     cross-checked against the manifest input/output records
  5. MP4 box parse: faststart (moov before mdat), ctts presence, sync samples
  6. full decode (ffmpeg -xerror -f null -) + exact decoded frame count
     (ffprobe -count_frames) for originals and prepared; frame counts compared
  7. decoded audio samples: PCM s16le 48k stereo sha256 + RMS/peak/silence,
     original-vs-prepared correlation/SNR/lag for every track (silent preserved;
     audible OP tracks compared with numpy at lag 0 and best lag, both
     interleaved-stereo flat and mono downmix)
  8. decoded video sample frames at the 10/50/90% frame indices using mid-frame
     timestamps (avoids seek-at-frame-boundary ambiguity), rendered at 160x90
     with aspect-preserving scale+pad for both files (so the uniform720
     letterbox of non-16:9 originals is compared fairly); sha256 + luma stats
     + original-vs-prepared luma correlation/MAE (full frame and active
     rows); flags introduced black/blank prepared frames and black mismatches.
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

EXPECTED = {
    "prepared_manifest_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "prepared_manifest_bytes": 292017,
    "pack_digest_sha256": "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
    "prepared_output_bytes": 118386369,
    "pkg_sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    "eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    "manifest_sha256": "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b",
    "inventory_sha256": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    "ffmpeg_sha256": "ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07",
    "ffprobe_sha256": "df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08",
    "original_videos": 85,
    "original_bytes": 484012981,
    "prepared_videos": 85,
}


def sha256_file(path: Path, chunk: int = 4 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def run(cmd, timeout=300, binary=False):
    p = subprocess.run(cmd, capture_output=True, timeout=timeout)
    if binary:
        return p.returncode, p.stdout, p.stderr.decode("utf-8", "replace")
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


# ----------------------------------------------------------------------------
# MP4 box parsing
# ----------------------------------------------------------------------------
CONTAINERS = {"moov", "trak", "mdia", "minf", "stbl", "edts", "dinf", "udta",
              "mvex", "moof", "traf", "mfra", "skip", "meta", "ilst"}


def parse_boxes(data: bytes, start: int, end: int, depth: int = 0, maxdepth: int = 8):
    boxes = []
    off = start
    while off + 8 <= end:
        size = int.from_bytes(data[off:off + 4], "big")
        btype = data[off + 4:off + 8].decode("latin1")
        hdr = 8
        if size == 1:
            if off + 16 > end:
                boxes.append({"type": "invalid_largesize", "offset": off})
                break
            size = int.from_bytes(data[off + 8:off + 16], "big")
            hdr = 16
        elif size == 0:
            size = end - off
        if size < hdr or off + size > end:
            boxes.append({"type": "invalid", "offset": off, "size": size, "raw_type": btype})
            break
        b = {"type": btype, "offset": off, "size": size}
        if btype == "meta" and size >= 12:
            # FullBox: 4 bytes version/flags before children in non-QuickTime meta
            try:
                sub = parse_boxes(data, off + hdr + 4, off + size, depth + 1, maxdepth)
                if sub:
                    b["children"] = sub
            except Exception:
                pass
        elif btype in CONTAINERS and depth < maxdepth and size > hdr:
            b["children"] = parse_boxes(data, off + hdr, off + size, depth + 1, maxdepth)
        boxes.append(b)
        off += size
    return boxes


def walk(boxes):
    for b in boxes:
        yield b
        for c in walk(b.get("children", [])):
            yield c


def mp4_box_summary(path: Path):
    data = path.read_bytes()
    top = parse_boxes(data, 0, len(data))
    top_types = [b["type"] for b in top]
    allb = list(walk(top))
    types = [b["type"] for b in allb]
    stbl_children = []
    for b in allb:
        if b["type"] == "stbl":
            stbl_children.extend(c["type"] for c in b.get("children", []))
    sync_samples = None
    for b in allb:
        if b["type"] == "stss":
            # stss payload after 8-byte box header: version/flags(4), entry_count(4)
            ec_off = b["offset"] + 12
            if ec_off + 4 <= len(data):
                sync_samples = int.from_bytes(data[ec_off:ec_off + 4], "big")
    mdat_idx = [i for i, t in enumerate(top_types) if t == "mdat"]
    moov_idx = [i for i, t in enumerate(top_types) if t == "moov"]
    faststart = bool(moov_idx and mdat_idx and moov_idx[0] < mdat_idx[0])
    return {
        "top_level_boxes": top_types,
        "faststart_moov_before_mdat": faststart,
        "has_ctts": "ctts" in types,
        "has_stss": "stss" in types,
        "sync_samples": sync_samples,
        "stbl_child_types": sorted(set(stbl_children)),
    }


# ----------------------------------------------------------------------------
# ffprobe flatten
# ----------------------------------------------------------------------------
def ffprobe_json(ffprobe: str, path: Path):
    rc, out, err = run([ffprobe, "-v", "error", "-print_format", "json",
                        "-show_format", "-show_streams", str(path)], timeout=120)
    if rc != 0:
        return None, err.strip()[:400]
    try:
        return json.loads(out), ""
    except Exception as e:  # noqa: BLE001
        return None, f"probe json parse error: {e}"


def _f(v, default=0.0):
    try:
        return float(v)
    except Exception:
        return default


def _i(v, default=0):
    try:
        return int(v)
    except Exception:
        return default


def flatten_probe(data: dict) -> dict:
    fmt = data.get("format", {}) or {}
    streams = data.get("streams", []) or []
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    out = {
        "format_name": fmt.get("format_name"),
        "major_brand": (fmt.get("tags") or {}).get("major_brand"),
        "size": _i(fmt.get("size")),
        "bit_rate": _i(fmt.get("bit_rate")),
        "duration": round(_f(fmt.get("duration")), 6),
        "start_time": round(_f(fmt.get("start_time")), 6),
        "nb_streams": _i(fmt.get("nb_streams")),
        "has_video": v is not None,
        "has_audio": a is not None,
        "video_stream_count": sum(1 for s in streams if s.get("codec_type") == "video"),
        "audio_stream_count": sum(1 for s in streams if s.get("codec_type") == "audio"),
    }
    if v:
        out.update({
            "video_codec": v.get("codec_name"),
            "video_profile": v.get("profile"),
            "video_level": _i(v.get("level")),
            "width": _i(v.get("width")),
            "height": _i(v.get("height")),
            "pix_fmt": v.get("pix_fmt"),
            "codec_tag": v.get("codec_tag_string"),
            "avg_frame_rate": v.get("avg_frame_rate"),
            "r_frame_rate": v.get("r_frame_rate"),
            "nb_frames": _i(v.get("nb_frames")) if str(v.get("nb_frames", "")).isdigit() else None,
            "video_duration": round(_f(v.get("duration")), 6),
            "video_bit_rate": _i(v.get("bit_rate")),
            "video_start_time": round(_f(v.get("start_time")), 6),
            "has_b_frames": _i(v.get("has_b_frames")),
            "color_space": v.get("color_space"),
            "color_range": v.get("color_range"),
            "time_base": v.get("time_base"),
        })
    if a:
        out.update({
            "audio_codec": a.get("codec_name"),
            "audio_profile": a.get("profile"),
            "audio_sample_rate": _i(a.get("sample_rate")),
            "audio_channels": _i(a.get("channels")),
            "audio_channel_layout": a.get("channel_layout"),
            "audio_duration": round(_f(a.get("duration")), 6),
            "audio_bit_rate": _i(a.get("bit_rate")),
            "audio_start_time": round(_f(a.get("start_time")), 6),
            "audio_nb_frames": _i(a.get("nb_frames")) if str(a.get("nb_frames", "")).isdigit() else None,
        })
    return out


# ----------------------------------------------------------------------------
# Manifest comparisons
# ----------------------------------------------------------------------------
def pack_digest(videos):
    lines = []
    for v in sorted(videos, key=lambda x: x["index"]):
        lines.append(f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n")
    return hashlib.sha256("".join(lines).encode("ascii")).hexdigest()


def manifest_input_view(v):
    """Fresh extracted-manifest video -> canonical input-side view."""
    pr = v.get("probe", {})
    vid = (pr.get("video") or [{}])[0]
    aud = (pr.get("audio") or [{}])
    a = aud[0] if aud else None
    return {
        "bytes": v.get("bytes"),
        "sha256": v.get("sha256"),
        "width": vid.get("width"),
        "height": vid.get("height"),
        "video_codec": vid.get("codec"),
        "profile": vid.get("profile"),
        "level": vid.get("level"),
        "pix_fmt": vid.get("pix_fmt"),
        "fps": vid.get("avg_frame_rate") or vid.get("r_frame_rate"),
        "nb_frames": vid.get("nb_frames"),
        "duration": pr.get("duration"),
        "video_bit_rate": vid.get("bit_rate"),
        "faststart": v.get("mp4", {}).get("faststart"),
        "has_audio": a is not None,
        "audio_codec": a.get("codec") if a else None,
        "audio_profile": a.get("profile") if a else None,
        "audio_sample_rate": a.get("sample_rate") if a else None,
        "audio_channels": a.get("channels") if a else None,
        "audio_duration": a.get("duration") if a else None,
        "audio_bit_rate": a.get("bit_rate") if a else None,
    }


def cmp_fields(actual: dict, expected: dict, fields, tol=None):
    """Return list of {field, expected, actual} mismatches."""
    tol = tol or {}
    diffs = []
    for f in fields:
        if f not in expected:
            continue
        e = expected[f]
        a = actual.get(f)
        if e is None and a is None:
            continue
        if isinstance(e, (int, float)) and isinstance(a, (int, float)) and not isinstance(e, bool):
            t = tol.get(f, 0)
            if t == 0:
                if e != a:
                    diffs.append({"field": f, "expected": e, "actual": a})
            else:
                if abs(e - a) > t:
                    diffs.append({"field": f, "expected": e, "actual": a, "tol": t})
        elif isinstance(e, str) and isinstance(a, str) and f.endswith("bit_rate"):
            # numeric strings never here
            if e != a:
                diffs.append({"field": f, "expected": e, "actual": a})
        else:
            if e != a:
                diffs.append({"field": f, "expected": e, "actual": a})
    return diffs


PROBE_INPUT_FIELDS = ["width", "height", "video_codec", "video_profile", "video_level", "pix_fmt",
                      "avg_frame_rate", "nb_frames", "duration", "video_bit_rate", "has_audio",
                      "audio_codec", "audio_profile", "audio_sample_rate", "audio_channels",
                      "audio_duration", "audio_bit_rate"]
PROBE_OUTPUT_FIELDS = PROBE_INPUT_FIELDS + ["size", "bit_rate"]


def probe_vs_manifest_diffs(flat: dict, rec: dict, kind: str):
    """kind: input|output."""
    exp = {
        "width": rec.get("width"), "height": rec.get("height"),
        "video_codec": rec.get("video_codec"), "video_profile": rec.get("profile"),
        "video_level": rec.get("level"), "pix_fmt": rec.get("pix_fmt"),
        "avg_frame_rate": rec.get("fps"),
        "nb_frames": rec.get("nb_frames"),
        "duration": rec.get("duration"),
        "video_bit_rate": rec.get("video_bit_rate"),
        "has_audio": rec.get("has_audio"),
        "audio_codec": rec.get("audio_codec"),
        "audio_profile": rec.get("audio_profile"),
        "audio_sample_rate": rec.get("audio_sample_rate"),
        "audio_channels": rec.get("audio_channels"),
        "audio_duration": rec.get("audio_duration"),
        "audio_bit_rate": rec.get("audio_bit_rate"),
    }
    if kind == "output":
        exp["size"] = rec.get("bytes")
    fields = PROBE_OUTPUT_FIELDS if kind == "output" else PROBE_INPUT_FIELDS
    tol = {"duration": 0.002, "audio_duration": 0.002, "video_bit_rate": 1.0, "audio_bit_rate": 1.0, "bit_rate": 1.0}
    return cmp_fields(flat, exp, fields, tol)


def stream_pair_diffs(orig: dict, prep: dict, box_o: dict, box_p: dict):
    """Original vs prepared stream/container comparison."""
    diffs = []
    # duration
    d = round((prep["duration"] - orig["duration"]) * 1000.0, 3)
    if abs(d) > 2.0:
        diffs.append({"field": "duration_delta_ms", "expected": "<=2.0", "actual": d})
    # frame count
    if orig.get("nb_frames") != prep.get("nb_frames"):
        diffs.append({"field": "nb_frames", "expected": orig.get("nb_frames"), "actual": prep.get("nb_frames")})
    # fps
    if orig.get("avg_frame_rate") != prep.get("avg_frame_rate"):
        diffs.append({"field": "avg_frame_rate", "expected": orig.get("avg_frame_rate"), "actual": prep.get("avg_frame_rate")})
    if orig.get("r_frame_rate") != orig.get("avg_frame_rate") or prep.get("r_frame_rate") != prep.get("avg_frame_rate"):
        diffs.append({"field": "r_frame_rate!=avg_frame_rate",
                      "expected": "equal", "actual": [orig.get("r_frame_rate"), prep.get("r_frame_rate")]})
    # audio presence
    if orig["has_audio"] != prep["has_audio"]:
        diffs.append({"field": "has_audio", "expected": orig["has_audio"], "actual": prep["has_audio"]})
    if orig["audio_stream_count"] != prep["audio_stream_count"] or orig["video_stream_count"] != 1 or prep["video_stream_count"] != 1:
        diffs.append({"field": "stream_counts",
                      "expected": [1, 1 if orig["has_audio"] else 0],
                      "actual": [prep["video_stream_count"], prep["audio_stream_count"]]})
    if orig["has_audio"] and prep["has_audio"]:
        if orig["audio_codec"] != "aac" or prep["audio_codec"] != "aac":
            diffs.append({"field": "audio_codec", "expected": "aac/aac", "actual": [orig["audio_codec"], prep["audio_codec"]]})
        if prep["audio_profile"] != "LC":
            diffs.append({"field": "audio_profile", "expected": "LC", "actual": prep["audio_profile"]})
        if orig["audio_sample_rate"] != 48000 or prep["audio_sample_rate"] != 48000:
            diffs.append({"field": "audio_sample_rate", "expected": 48000, "actual": [orig["audio_sample_rate"], prep["audio_sample_rate"]]})
        if orig["audio_channels"] != 2 or prep["audio_channels"] != 2:
            diffs.append({"field": "audio_channels", "expected": 2, "actual": [orig["audio_channels"], prep["audio_channels"]]})
        ad = round((prep["audio_duration"] - orig["audio_duration"]) * 1000.0, 3)
        if abs(ad) > 2.0:
            diffs.append({"field": "audio_duration_delta_ms", "expected": "<=2.0", "actual": ad})
    # prepared PS4 uniform720 contract
    contract_checks = {
        "width==1280": prep["width"] == 1280,
        "height==720": prep["height"] == 720,
        "video_codec==h264": prep["video_codec"] == "h264",
        "video_profile==High": prep["video_profile"] == "High",
        "video_level==40": prep["video_level"] == 40,
        "pix_fmt==yuv420p": prep["pix_fmt"] == "yuv420p",
        "ps4_max_1080p_l42": prep["width"] <= 1920 and prep["height"] <= 1080 and prep["video_level"] <= 42,
        "faststart": bool(box_p["faststart_moov_before_mdat"]),
        "no_ctts": not box_p["has_ctts"],
    }
    for k, ok in contract_checks.items():
        if not ok:
            diffs.append({"field": "prepared_contract:" + k, "expected": True, "actual": False})
    # original boxes are informational: movie_51 is moov-after-mdat in the
    # original and is fixed by the faststart remux/transcode; only the prepared
    # output is required to be faststart.
    # start times / AV sync
    if abs(prep.get("start_time", 0.0)) > 0.002:
        diffs.append({"field": "prepared_format_start_time", "expected": 0.0, "actual": prep.get("start_time")})
    if prep["has_audio"]:
        av = abs(prep.get("audio_start_time", 0.0) - prep.get("video_start_time", 0.0))
        if av > 0.001:
            diffs.append({"field": "prepared_av_start_delta_s", "expected": "<=0.001", "actual": round(av, 6)})
    return diffs, {"duration_delta_ms": d, "boxes_prepared": box_p}


# ----------------------------------------------------------------------------
# Decode / frame count / audio / frames
# ----------------------------------------------------------------------------
def full_decode(ffmpeg: str, path: Path):
    rc, out, err = run([ffmpeg, "-v", "error", "-xerror", "-nostdin", "-i", str(path),
                        "-map", "0:v:0?", "-map", "0:a:0?", "-f", "null", "-"], timeout=600)
    return {"rc": rc, "stderr": err.strip()[:600], "ok": rc == 0 and not err.strip()}


def count_frames(ffprobe: str, path: Path):
    rc, out, err = run([ffprobe, "-v", "error", "-select_streams", "v:0", "-count_frames",
                        "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(path)], timeout=600)
    txt = out.strip().splitlines()[0].strip() if out.strip() else ""
    try:
        n = int(txt)
    except Exception:
        n = None
    return {"rc": rc, "nb_read_frames": n, "stderr": err.strip()[:300]}


def decode_pcm_mono(ffmpeg: str, path: Path):
    """Decode first audio stream to s16le 48k stereo; return raw bytes + error."""
    rc, out, err = run([ffmpeg, "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0", "-vn",
                        "-f", "s16le", "-acodec", "pcm_s16le", "-ac", "2", "-ar", "48000", "-"],
                       timeout=300, binary=True)
    if rc != 0:
        return None, err.strip()[:400]
    return out, ""


def pcm_stats(raw: bytes):
    if raw is None:
        return {"error": "decode_failed"}
    a = np.frombuffer(raw, dtype="<i2").astype(np.float64)
    if a.size % 2:
        a = a[:-1]
    st = a.reshape(-1, 2)
    mono = st.mean(axis=1)
    peak = float(np.max(np.abs(a))) if a.size else 0.0
    rms = float(np.sqrt(np.mean(a * a))) if a.size else 0.0
    mono_np = mono / 32768.0
    x = mono / 32768.0
    peak_dbfs = 20.0 * math.log10(max(peak / 32768.0, 1e-12))
    rms_dbfs = 10.0 * math.log10(max(float(np.mean(x * x)), 1e-24))
    silent_frac = float(np.mean(np.abs(a) < 1.0)) if a.size else 1.0
    return {
        "pcm_sha256": hashlib.sha256(raw).hexdigest(),
        "pcm_bytes": len(raw),
        "samples_per_channel": int(st.shape[0]),
        "duration_s": round(st.shape[0] / 48000.0, 6),
        "peak_lsb": round(peak, 3),
        "rms_lsb": round(rms, 4),
        "peak_dbfs": round(peak_dbfs, 3),
        "rms_dbfs": round(rms_dbfs, 3),
        "nonzero_samples": int(np.count_nonzero(a)),
        "zero_fraction": round(float(silent_frac), 6),
        "digitally_silent": bool(peak <= 8.0),
        "_mono": mono_np,  # stripped before JSON output
        "_stereo": (a / 32768.0),  # interleaved L,R; stripped before JSON output
    }


def audio_pair_metrics(orig_raw: bytes, prep_raw: bytes, maxlag: int = 4800):
    so = pcm_stats(orig_raw)
    sp = pcm_stats(prep_raw)
    out = {
        "original": {k: v for k, v in so.items() if not k.startswith("_")},
        "prepared": {k: v for k, v in sp.items() if not k.startswith("_")},
    }
    if "error" in so or "error" in sp:
        out["pair_error"] = "decode_failed"
        return out
    out["length_delta_samples"] = int(sp["samples_per_channel"] - so["samples_per_channel"])
    out["original_silent"] = so["digitally_silent"]
    out["prepared_silent"] = sp["digitally_silent"]
    if so["digitally_silent"]:
        out["class"] = "original_silent"
        out["silent_preserved"] = bool(sp["digitally_silent"])
        return out
    # audible track: compare waveforms
    o = so["_mono"] - float(np.mean(so["_mono"]))
    p = sp["_mono"] - float(np.mean(sp["_mono"]))
    n = min(len(o), len(p))
    o = o[:n]
    p = p[:n]
    if n == 0:
        out["class"] = "audible"
        out["error"] = "empty"
        return out

    def pearson(a, b):
        da = float(np.dot(a, a))
        db = float(np.dot(b, b))
        if da <= 0 or db <= 0:
            return 0.0
        return float(np.dot(a, b) / math.sqrt(da * db))

    def snr_db(a, b):
        g = float(np.dot(a, b) / max(float(np.dot(b, b)), 1e-30))
        res = a - g * b
        eo = float(np.dot(a, a))
        er = float(np.dot(res, res))
        return round(10.0 * math.log10(eo / max(er, 1e-30)), 4), round(g, 6)

    # full interleaved stereo (L+R) flat correlation/SNR at lag 0 - matches the
    # owner-reported figure (0.99514 / 20.133 dB) exactly.
    os_ = so["_stereo"]
    ps_ = sp["_stereo"]
    ns = min(len(os_), len(ps_))
    os_, ps_ = os_[:ns], ps_[:ns]
    os_c = os_ - float(np.mean(os_))
    ps_c = ps_ - float(np.mean(ps_))
    r_s = pearson(os_c, ps_c)
    snr_s, g_s = snr_db(os_c, ps_c)
    # mono downmix (mean of L,R) at lag 0
    r0 = pearson(o, p)
    snr0, g0 = snr_db(o, p)
    # lag search via FFT cross-correlation on the mono downmix
    size = 1 << int(math.ceil(math.log2(len(o) + len(p) + 1)))
    O = np.fft.rfft(o, size)
    P = np.fft.rfft(p, size)
    cc = np.fft.irfft(O * np.conj(P), size)
    lmax = min(maxlag, len(o) - 1, len(p) - 1)
    pos = cc[:lmax + 1]
    neg = cc[size - lmax:]
    vals = np.concatenate([pos, neg])
    lags = np.concatenate([np.arange(0, lmax + 1), np.arange(-lmax, 0)])
    bi = int(np.argmax(np.abs(vals)))
    best_lag = int(lags[bi])
    if best_lag >= 0:
        o2, p2 = o[best_lag:], p[:len(o) - best_lag]
    else:
        o2, p2 = o[:len(o) + best_lag], p[-best_lag:]
    rb = pearson(o2, p2)
    snrb, gb = snr_db(o2, p2)
    out.update({
        "class": "audible",
        "stereo_flat_corr_lag0": round(r_s, 6),
        "stereo_flat_snr_db_lag0": snr_s,
        "stereo_flat_gain_lag0": g_s,
        "mono_corr_lag0": round(r0, 6),
        "mono_snr_db_lag0": snr0,
        "mono_gain_lag0": g0,
        "best_lag_samples": best_lag,
        "best_lag_ms": round(best_lag / 48.0, 3),
        "mono_corr_best_lag": round(rb, 6),
        "mono_snr_db_best_lag": snrb,
        "mono_gain_best_lag": gb,
        "silent_preserved": None,
    })
    return out


SAMPLE_W, SAMPLE_H = 160, 90
SAMPLE_VF = (f"scale={SAMPLE_W}:{SAMPLE_H}:force_original_aspect_ratio=decrease:flags=area,"
             f"pad={SAMPLE_W}:{SAMPLE_H}:(ow-iw)/2:(oh-ih)/2:black")


def sample_frame(ffmpeg: str, path: Path, t: float, w: int = SAMPLE_W, h: int = SAMPLE_H):
    rc, out, err = run([ffmpeg, "-v", "error", "-nostdin", "-ss", f"{t:.6f}", "-i", str(path),
                        "-map", "0:v:0", "-frames:v", "1", "-an",
                        "-vf", SAMPLE_VF, "-pix_fmt", "rgb24",
                        "-f", "rawvideo", "-"], timeout=180, binary=True)
    if rc != 0 or len(out) != w * h * 3:
        return {"t": round(t, 6), "ok": False, "rc": rc, "bytes": len(out), "stderr": err.strip()[:200]}
    arr = np.frombuffer(out, dtype=np.uint8).reshape(h, w, 3).astype(np.float64)
    luma = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    row_mean = luma.mean(axis=1)
    return {
        "t": round(t, 6),
        "ok": True,
        "sha256_rgb24_160x90": hashlib.sha256(out).hexdigest(),
        "luma_mean": round(float(luma.mean()), 3),
        "luma_std": round(float(luma.std()), 3),
        "luma_min": round(float(luma.min()), 1),
        "luma_max": round(float(luma.max()), 1),
        "dark_fraction": round(float(np.mean(luma < 16.0)), 4),
        "black_frame": bool(luma.mean() < 2.0 and luma.max() < 8.0),
        "bar_rows": int((row_mean < 4.0).sum()),
        "content_rows": int((row_mean >= 4.0).sum()),
        "_luma": luma,
    }


def frame_pair_metrics(fo: dict, fp: dict):
    if not fo.get("ok") or not fp.get("ok"):
        return {"error": "sample_failed", "orig_ok": fo.get("ok"), "prep_ok": fp.get("ok")}
    lo = fo["_luma"]
    lp = fp["_luma"]

    def corr2(a, b):
        a = a.ravel()
        b = b.ravel()
        da = a - a.mean()
        db = b - b.mean()
        den = math.sqrt(float(np.dot(da, da)) * float(np.dot(db, db)))
        if den <= 1e-9:
            return None
        return round(float(np.dot(da, db) / den), 6)

    full_mae = float(np.mean(np.abs(lo - lp)))
    full_std = min(float(lo.std()), float(lp.std()))
    full_flat = full_std < 1.0
    full_corr = None if full_flat else corr2(lo, lp)
    # Active (non-letterbox) region: rows where either frame has row mean >= 4.
    row_o = lo.mean(axis=1)
    row_p = lp.mean(axis=1)
    active = (row_o >= 4.0) | (row_p >= 4.0)
    active_info = None
    eff_corr, eff_mae, eff_flat = full_corr, round(full_mae, 3), full_flat
    if active.any() and not active.all():
        la = lo[active]
        pa = lp[active]
        a_std = min(float(la.std()), float(pa.std()))
        a_flat = a_std < 1.0
        active_info = {
            "rows": int(active.sum()),
            "first_row": int(np.argmax(active)),
            "last_row": int(len(active) - 1 - np.argmax(active[::-1])),
            "corr": None if a_flat else corr2(la, pa),
            "mae": round(float(np.mean(np.abs(la - pa))), 3),
            "flat": a_flat,
        }
        eff_corr = active_info["corr"]
        eff_mae = active_info["mae"]
        eff_flat = a_flat
    ob = bool(fo.get("black_frame"))
    pb = bool(fp.get("black_frame"))
    return {
        "luma_mae_0_255": round(full_mae, 3),
        "luma_corr": full_corr,
        "flat_pair": full_flat,
        "active_region": active_info,
        "effective_corr": eff_corr,
        "effective_mae_0_255": eff_mae,
        "effective_flat": eff_flat,
        "orig_black": ob,
        "prep_black": pb,
        "both_black": bool(ob and pb),
        "introduced_black": bool(pb and not ob),
        "black_mismatch": bool(ob != pb),
    }


def strip_private(o):
    if isinstance(o, dict):
        return {k: strip_private(v) for k, v in o.items() if not k.startswith("_")}
    if isinstance(o, list):
        return [strip_private(v) for v in o]
    return o


def diff_json(a, b, path="", ignore=None, out=None):
    """Recursive semantic diff collecting differing JSON paths."""
    if out is None:
        out = []
    ignore = ignore or set()
    if path in ignore:
        return out
    if type(a) is not type(b):
        out.append({"path": path, "a": str(a)[:120], "b": str(b)[:120]})
        return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            p = f"{path}/{k}"
            if p in ignore:
                continue
            if k not in a or k not in b:
                out.append({"path": p, "a": str(a.get(k))[:100], "b": str(b.get(k))[:100]})
            else:
                diff_json(a[k], b[k], p, ignore, out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append({"path": path + "/len", "a": len(a), "b": len(b)})
        for i, (x, y) in enumerate(zip(a, b)):
            diff_json(x, y, f"{path}[{i}]", ignore, out)
    else:
        if a != b:
            out.append({"path": path, "a": str(a)[:120], "b": str(b)[:120]})
    return out


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--original-dir", required=True)
    ap.add_argument("--fresh-extracted-manifest", required=True)
    ap.add_argument("--prepared-dir", required=True)
    ap.add_argument("--prepared-manifest", required=True)
    ap.add_argument("--extracted-manifest-committed", default=None)
    ap.add_argument("--inventory", default=None)
    ap.add_argument("--pkg-sha256", default=None)
    ap.add_argument("--pkg-bytes", type=int, default=None)
    ap.add_argument("--eboot", default=None)
    ap.add_argument("--ffmpeg", required=True)
    ap.add_argument("--ffprobe", required=True)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--only-indices", default=None,
                    help="comma-separated movie indices to analyze (targeted/negative-control runs); manifest checks stay global")
    ap.add_argument("--out", required=True)
    ap.add_argument("--skip-original-decode", action="store_true")
    ap.add_argument("--skip-audio", action="store_true")
    ap.add_argument("--skip-frames", action="store_true")
    args = ap.parse_args()

    t0 = time.time()
    repo = Path(args.repo).resolve()
    orig_dir = Path(args.original_dir)
    prep_dir = Path(args.prepared_dir)
    fresh_man_path = Path(args.fresh_extracted_manifest)
    prep_man_path = Path(args.prepared_manifest)
    committed_man_path = Path(args.extracted_manifest_committed) if args.extracted_manifest_committed else repo / "analysis/video/extracted_manifest.json"
    inventory_path = Path(args.inventory) if args.inventory else repo / "analysis/video/video_inventory.json"
    out_path = Path(args.out)

    mismatches = []  # {id, area, movie, expected, actual, severity}
    notes = []
    checks = {}

    def mm(area, movie, expected, actual, severity="high", note=""):
        mismatches.append({"area": area, "movie": movie, "expected": expected, "actual": actual,
                           "severity": severity, "note": note})

    # ---- tool pins ----
    tools = {
        "ffmpeg_path": args.ffmpeg, "ffmpeg_sha256": sha256_file(Path(args.ffmpeg)),
        "ffprobe_path": args.ffprobe, "ffprobe_sha256": sha256_file(Path(args.ffprobe)),
        "python": sys.version.split()[0], "numpy": np.__version__,
    }
    if tools["ffmpeg_sha256"] != EXPECTED["ffmpeg_sha256"]:
        mm("tools", None, EXPECTED["ffmpeg_sha256"], tools["ffmpeg_sha256"])
    if tools["ffprobe_sha256"] != EXPECTED["ffprobe_sha256"]:
        mm("tools", None, EXPECTED["ffprobe_sha256"], tools["ffprobe_sha256"])

    # ---- manifests ----
    prep_man_bytes = prep_man_path.read_bytes()
    prep_man = json.loads(prep_man_bytes.decode("utf-8"))
    prep_man_sha = hashlib.sha256(prep_man_bytes).hexdigest()
    fresh_man = json.loads(fresh_man_path.read_text(encoding="utf-8"))
    fresh_man_sha = sha256_file(fresh_man_path)
    committed_man = json.loads(committed_man_path.read_text(encoding="utf-8"))
    committed_man_sha = sha256_file(committed_man_path)
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))

    inv_sha = sha256_file(inventory_path)
    manifest_prov = {
        "prepared_manifest": {
            "path": str(prep_man_path), "bytes": len(prep_man_bytes), "sha256": prep_man_sha,
            "pin_sha256": EXPECTED["prepared_manifest_sha256"], "pin_ok": prep_man_sha == EXPECTED["prepared_manifest_sha256"],
            "policy": prep_man.get("policy"),
            "summary": {k: prep_man.get("summary", {}).get(k) for k in
                        ("inputs", "outputs", "passed", "failed", "actions", "escalated",
                         "input_bytes", "output_bytes", "input_duration_seconds", "output_duration_seconds",
                         "output_resolutions", "output_video_profiles", "pack_digest_sha256", "checks")},
            "recomputed_pack_digest": pack_digest(prep_man["videos"]),
        },
        "fresh_extracted_manifest": {"path": str(fresh_man_path), "bytes": fresh_man_path.stat().st_size, "sha256": fresh_man_sha,
                                      "videos": len(fresh_man.get("videos", [])),
                                      "total_bytes": sum(v["bytes"] for v in fresh_man.get("videos", []))},
        "committed_extracted_manifest": {"path": str(committed_man_path), "bytes": committed_man_path.stat().st_size,
                                          "sha256": committed_man_sha, "videos": len(committed_man.get("videos", []))},
        "inventory": {"path": str(inventory_path), "bytes": inventory_path.stat().st_size,
                      "sha256": inv_sha, "pin_sha256": EXPECTED["inventory_sha256"],
                      "pin_ok": inv_sha == EXPECTED["inventory_sha256"], "movies": len(inventory.get("movies", []))},
    }
    manifest_prov["committed_extracted_manifest"]["pin_sha256"] = EXPECTED["manifest_sha256"]
    manifest_prov["committed_extracted_manifest"]["pin_ok"] = committed_man_sha == EXPECTED["manifest_sha256"]
    if prep_man_sha != EXPECTED["prepared_manifest_sha256"]:
        mm("manifest", None, EXPECTED["prepared_manifest_sha256"], prep_man_sha, "high", "prepared manifest pin")
    if len(prep_man_bytes) != EXPECTED["prepared_manifest_bytes"]:
        mm("manifest", None, EXPECTED["prepared_manifest_bytes"], len(prep_man_bytes), "high", "prepared manifest bytes pin")
    if committed_man_sha != EXPECTED["manifest_sha256"]:
        mm("extracted_manifest_pin", None, EXPECTED["manifest_sha256"], committed_man_sha, "high", "committed extracted manifest sha256 pin")
    if inv_sha != EXPECTED["inventory_sha256"]:
        mm("inventory_pin", None, EXPECTED["inventory_sha256"], inv_sha, "high", "video inventory sha256 pin")
    tracked_prep = repo / "analysis/video/prepared_movies_manifest.json"
    if tracked_prep.exists():
        tsha = sha256_file(tracked_prep)
        manifest_prov["tracked_prepared_manifest"] = {
            "path": str(tracked_prep), "bytes": tracked_prep.stat().st_size, "sha256": tsha,
            "matches_shipped": tsha == EXPECTED["prepared_manifest_sha256"],
        }
        if tsha != EXPECTED["prepared_manifest_sha256"]:
            notes.append({
                "kind": "known_mismatch_crossref",
                "area": "tracked_prepared_manifest",
                "detail": f"repo-tracked analysis/video/prepared_movies_manifest.json is sha256 {tsha} ({tracked_prep.stat().st_size} B)"
                          f" vs shipped uniform720 {EXPECTED['prepared_manifest_sha256']} ({EXPECTED['prepared_manifest_bytes']} B);"
                          " already flagged by par09 P09-A (agent-30) / P09-D (agent-28); not a P09-B row failure of the shipped files.",
            })
    rec_digest = manifest_prov["prepared_manifest"]["recomputed_pack_digest"]
    if rec_digest != EXPECTED["pack_digest_sha256"]:
        mm("manifest", None, EXPECTED["pack_digest_sha256"], rec_digest, "high", "recomputed pack digest from manifest records")
    if prep_man.get("policy") != "uniform720" or prep_man.get("summary", {}).get("actions") != {"transcode": 85}:
        mm("manifest", None, "policy=uniform720 actions={transcode:85}", [prep_man.get("policy"), prep_man.get("summary", {}).get("actions")])
    if len(prep_man.get("videos", [])) != 85:
        mm("manifest", None, 85, len(prep_man.get("videos", [])))

    # semantic equality fresh vs committed extracted manifest
    vol_ignore = {"/generated_utc", "/extraction/out_dir"}
    for i in range(85):
        vol_ignore.add(f"/videos[{i}]/extracted_path")
    sem_diffs = diff_json(committed_man, fresh_man, "", vol_ignore)
    manifest_prov["fresh_vs_committed_semantic_diffs"] = sem_diffs[:20]
    manifest_prov["fresh_vs_committed_semantic_diff_count"] = len(sem_diffs)
    for d in sem_diffs[:10]:
        mm("extracted_manifest_equivalence", None, d["a"], d["b"], "medium", d["path"])

    # optional pkg/eboot hash pins
    if args.pkg_sha256:
        manifest_prov["pkg"] = {"declared_sha256": args.pkg_sha256, "bytes": args.pkg_bytes,
                                "pin_ok": args.pkg_sha256 == EXPECTED["pkg_sha256"]}
        if args.pkg_sha256 != EXPECTED["pkg_sha256"]:
            mm("pkg", None, EXPECTED["pkg_sha256"], args.pkg_sha256, "high", "pkg sha256 pin")
    if args.eboot:
        eb_sha = sha256_file(Path(args.eboot))
        manifest_prov["eboot"] = {"path": args.eboot, "sha256": eb_sha, "pin_ok": eb_sha == EXPECTED["eboot_sha256"]}
        if eb_sha != EXPECTED["eboot_sha256"]:
            mm("eboot", None, EXPECTED["eboot_sha256"], eb_sha, "high", "eboot sha256 pin")

    # ---- index originals / prepared ----
    fresh_all = sorted(fresh_man["videos"], key=lambda x: x["index"])
    prep_all = sorted(prep_man["videos"], key=lambda x: x["index"])
    assert len(fresh_all) == 85 and len(prep_all) == 85
    only = None
    if args.only_indices:
        only = {int(x) for x in args.only_indices.split(",") if x.strip() != ""}
    if only is not None:
        fresh_videos = [v for v in fresh_all if v["index"] in only]
        prep_videos = [v for v in prep_all if v["index"] in only]
        if len(fresh_videos) != len(only):
            mm("only_indices", None, sorted(only), [v["index"] for v in fresh_videos], "high", "unknown index requested")
    else:
        fresh_videos = fresh_all
        prep_videos = prep_all
    inv_by_sha = {}
    for m in inventory.get("movies", []):
        inv_by_sha.setdefault(m.get("sha256"), []).append(m)

    # prepared payload disk hashes
    payload_disk = {}
    missing_prep = []
    for rec in prep_videos:
        idx = rec["index"]
        p = prep_dir / f"movie_{idx:02d}.mp4"
        if not p.exists():
            missing_prep.append(idx)
            continue
        payload_disk[idx] = {"path": str(p), "bytes": p.stat().st_size, "sha256": sha256_file(p)}
    if missing_prep:
        mm("payload_disk", missing_prep, "85 prepared files", f"{len(payload_disk)} present")

    # original file sha/bytes vs manifest + inventory
    orig_disk = {}
    for fv in fresh_videos:
        idx = fv["index"]
        op = orig_dir / Path(fv["pak_path"])
        if not op.exists():
            # manifest extracted_path may point to the extraction dir
            op = Path(fv["extracted_path"])
        if not op.exists():
            mm("original_disk", idx, "file exists", str(op))
            continue
        b = op.stat().st_size
        s = sha256_file(op)
        orig_disk[idx] = {"path": str(op), "bytes": b, "sha256": s}
        if b != fv["bytes"] or s != fv["sha256"]:
            mm("original_disk", idx, [fv["bytes"], fv["sha256"]], [b, s], "high", "fresh extraction vs fresh manifest")
        inv = inv_by_sha.get(fv["sha256"], [])
        if not inv:
            mm("original_inventory", idx, fv["sha256"], "not in video_inventory.json", "medium")
        # cross-check manifest input (prepared manifest) == original
        if idx < len(prep_videos):
            pr = prep_videos[idx]
            if pr["input"]["sha256"] != fv["sha256"] or pr["input"]["bytes"] != fv["bytes"]:
                mm("manifest_input", idx, [fv["bytes"], fv["sha256"]], [pr["input"]["bytes"], pr["input"]["sha256"]], "high",
                   "prepared manifest input vs fresh original")
        # fresh extraction manifest vs committed extracted manifest
        cv = committed_man["videos"][idx]
        if cv.get("sha256") != fv["sha256"] or cv.get("bytes") != fv["bytes"]:
            mm("extracted_manifest_input", idx, [fv["bytes"], fv["sha256"]], [cv.get("bytes"), cv.get("sha256")], "high")

    # prepared disk vs manifest output
    for rec in prep_videos:
        idx = rec["index"]
        d = payload_disk.get(idx)
        if not d:
            continue
        if d["bytes"] != rec["output"]["bytes"] or d["sha256"] != rec["output"]["sha256"]:
            mm("prepared_payload", idx, [rec["output"]["bytes"], rec["output"]["sha256"]], [d["bytes"], d["sha256"]], "high",
               "disk bytes vs prepared manifest output")

    # ---- per-movie parallel probes ----
    def probe_one(item):
        idx, o_path, p_path = item
        oj, oerr = ffprobe_json(args.ffprobe, Path(o_path))
        pj, perr = ffprobe_json(args.ffprobe, Path(p_path))
        rec = {"index": idx}
        if oj is None:
            rec["orig_probe_error"] = oerr
        else:
            rec["orig_probe"] = flatten_probe(oj)
            try:
                rec["orig_boxes"] = mp4_box_summary(Path(o_path))
            except Exception as e:  # noqa: BLE001
                rec["orig_boxes_error"] = str(e)
        if pj is None:
            rec["prep_probe_error"] = perr
        else:
            rec["prep_probe"] = flatten_probe(pj)
            try:
                rec["prep_boxes"] = mp4_box_summary(Path(p_path))
            except Exception as e:  # noqa: BLE001
                rec["prep_boxes_error"] = str(e)
        return idx, rec

    items = []
    for fv in fresh_videos:
        idx = fv["index"]
        o_path = orig_disk[idx]["path"] if idx in orig_disk else str(orig_dir / Path(fv["pak_path"]))
        p_path = str(prep_dir / f"movie_{idx:02d}.mp4")
        items.append((idx, o_path, p_path))

    probe_results = {}
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        for idx, rec in ex.map(probe_one, items):
            probe_results[idx] = rec

    # ---- decode integrity + frame counts (parallel per file) ----
    def decode_one(job):
        kind, idx, path = job
        return kind, idx, full_decode(args.ffmpeg, Path(path)), count_frames(args.ffprobe, Path(path))

    jobs = []
    for idx, o_path, p_path in items:
        jobs.append(("orig", idx, o_path))
        jobs.append(("prep", idx, p_path))
    dec_results = {}
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        for kind, idx, dec, cnt in ex.map(decode_one, jobs):
            dec_results.setdefault(idx, {})[kind] = {"decode": dec, "count": cnt}

    # ---- audio decode + pair metrics ----
    audio_results = {}
    if not args.skip_audio:
        def audio_one(job):
            kind, idx, path = job
            raw, err = decode_pcm_mono(args.ffmpeg, Path(path))
            return kind, idx, raw, err

        ajobs = []
        for idx, o_path, p_path in items:
            if probe_results[idx].get("orig_probe", {}).get("has_audio"):
                ajobs.append(("orig", idx, o_path))
            if probe_results[idx].get("prep_probe", {}).get("has_audio"):
                ajobs.append(("prep", idx, p_path))
        raw_store = {}
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            for kind, idx, raw, err in ex.map(audio_one, ajobs):
                raw_store.setdefault(idx, {})[kind] = (raw, err)
        for idx, _, _ in items:
            store = raw_store.get(idx, {})
            o_raw, o_err = store.get("orig", (None, "no audio stream"))
            p_raw, p_err = store.get("prep", (None, "no audio stream"))
            if o_raw is None and p_raw is None:
                audio_results[idx] = {"class": "no_audio_track_both", "original_error": o_err, "prepared_error": p_err}
            elif o_raw is None or p_raw is None:
                audio_results[idx] = {"class": "audio_presence_mismatch", "original_error": o_err, "prepared_error": p_err}
            else:
                audio_results[idx] = strip_private(audio_pair_metrics(o_raw, p_raw))

    # ---- sampled frames (mid-frame timestamps to avoid frame-boundary seek ambiguity) ----
    frame_fracs = [0.1, 0.5, 0.9]
    frame_results = {}
    sample_meta = {}
    if not args.skip_frames:
        def frame_one(job):
            kind, idx, path, fi, t = job
            res = sample_frame(args.ffmpeg, Path(path), t)
            res["frame_index"] = fi
            return kind, idx, fi, res

        fjobs = []
        for idx, o_path, p_path in items:
            pp = probe_results[idx].get("prep_probe") or {}
            op = probe_results[idx].get("orig_probe") or {}
            n = pp.get("nb_frames") or op.get("nb_frames")
            fps_s = pp.get("avg_frame_rate") or op.get("avg_frame_rate") or "24/1"
            try:
                fr = Fraction(fps_s)
            except Exception:
                fr = Fraction(24, 1)
            if not isinstance(n, int) or n <= 0:
                n = 1
            f_idxs = []
            for f in frame_fracs:
                fi = int(round((n - 1) * f))
                if fi not in f_idxs:
                    f_idxs.append(fi)
            sample_meta[idx] = {"frame_rate": fps_s, "nb_frames": n, "frame_indices": f_idxs}
            for fi in f_idxs:
                t = round((fi + 0.5) * fr.denominator / fr.numerator, 6)
                fjobs.append(("orig", idx, o_path, fi, t))
                fjobs.append(("prep", idx, p_path, fi, t))
        fstore = {}
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            for kind, idx, fi, res in ex.map(frame_one, fjobs):
                fstore.setdefault(idx, {}).setdefault(fi, {})[kind] = res
        for idx, _, _ in items:
            flist = []
            for fi in sorted(fstore.get(idx, {}).keys()):
                fo = fstore[idx][fi].get("orig")
                fp = fstore[idx][fi].get("prep")
                if fo is None or fp is None:
                    continue
                mp_ = frame_pair_metrics(fo, fp)
                flist.append({
                    "frame_index": fi,
                    "t": fo.get("t"),
                    "original": {k: v for k, v in fo.items() if not k.startswith("_") and k != "frame_index"},
                    "prepared": {k: v for k, v in fp.items() if not k.startswith("_") and k != "frame_index"},
                    "compare": mp_,
                })
            frame_results[idx] = flist

    # ---- assemble + collect mismatches ----
    movies = []
    agg = {
        "movies": len(fresh_videos), "probe_ok": 0, "probe_errors": 0,
        "probe_orig_vs_manifest_diffs": 0, "probe_prep_vs_manifest_diffs": 0,
        "stream_pair_failures": 0, "decode_fail_orig": [], "decode_fail_prep": [],
        "frame_count_mismatch": [], "orig_read_frames_total": 0, "prep_read_frames_total": 0,
        "original_faststart_false": [], "duration_delta_ms_abs_max": 0.0,
        "original_resolution_counts": {}, "original_fps_counts": {}, "original_profile_level_counts": {},
        "audio_tracks_total": 0, "audio_silent_orig": 0, "audio_silent_prep": 0,
        "audio_silent_not_preserved": [], "audio_audible": [], "audio_other": [],
        "audio_corr": {}, "audio_snr": {}, "audio_mono_corr": {}, "audio_mono_snr": {}, "audio_lags": {},
        "introduced_black_frames": [], "matched_black_frames": [],
        "sampled_frames_total": 0, "sampled_frames_flat_pairs": 0,
        "sampled_frame_active_region_frames": 0,
        "frame_black_mismatch": [], "sampled_frame_effective_corr_min": None,
        "sampled_frame_effective_mae_max": None,
        "prepared_contract_failures": [],
    }

    for fv, pv in zip(fresh_videos, prep_videos):
        idx = fv["index"]
        rec = probe_results.get(idx, {})
        movie = {"index": idx, "filename": fv["filename"], "category": fv["category"],
                 "original_path": orig_disk.get(idx, {}).get("path"),
                 "prepared_path": str(prep_dir / f"movie_{idx:02d}.mp4")}
        if idx in orig_disk:
            movie["original_file"] = {"bytes": orig_disk[idx]["bytes"], "sha256": orig_disk[idx]["sha256"]}
        if idx in payload_disk:
            movie["prepared_file"] = {"bytes": payload_disk[idx]["bytes"], "sha256": payload_disk[idx]["sha256"]}
        if "orig_probe_error" in rec or "prep_probe_error" in rec:
            agg["probe_errors"] += 1
            mm("probe", idx, "ffprobe ok", rec.get("orig_probe_error") or rec.get("prep_probe_error"))
            movie["probe_error"] = rec.get("orig_probe_error") or rec.get("prep_probe_error")
            movies.append(movie)
            continue
        op = rec["orig_probe"]
        pp = rec["prep_probe"]
        agg["probe_ok"] += 1
        movie["original_streams"] = op
        movie["prepared_streams"] = pp
        # probe vs manifest input (fresh manifest input view) and prepared manifest input record
        in_diffs = probe_vs_manifest_diffs(op, pv["input"], "input")
        out_diffs = probe_vs_manifest_diffs(pp, pv["output"], "output")
        agg["probe_orig_vs_manifest_diffs"] += len(in_diffs)
        agg["probe_prep_vs_manifest_diffs"] += len(out_diffs)
        for d in in_diffs:
            mm("probe_orig_vs_manifest", idx, d["expected"], d["actual"], "medium", d["field"])
        for d in out_diffs:
            mm("probe_prep_vs_manifest", idx, d["expected"], d["actual"], "medium", d["field"])
        movie["probe_orig_vs_manifest_diffs"] = in_diffs
        movie["probe_prep_vs_manifest_diffs"] = out_diffs
        # original vs prepared streams + boxes
        sdiffs, smeta = stream_pair_diffs(op, pp, rec["orig_boxes"], rec["prep_boxes"])
        movie["stream_pair_diffs"] = sdiffs
        movie["duration_delta_ms"] = smeta["duration_delta_ms"]
        agg["duration_delta_ms_abs_max"] = max(agg["duration_delta_ms_abs_max"], abs(float(smeta["duration_delta_ms"])))
        movie["prepared_boxes"] = rec["prep_boxes"]
        movie["original_boxes"] = rec["orig_boxes"]
        if not rec["orig_boxes"].get("faststart_moov_before_mdat"):
            agg["original_faststart_false"].append(idx)
        rk = f"{op.get('width')}x{op.get('height')}"
        agg["original_resolution_counts"][rk] = agg["original_resolution_counts"].get(rk, 0) + 1
        fk = str(op.get("avg_frame_rate"))
        agg["original_fps_counts"][fk] = agg["original_fps_counts"].get(fk, 0) + 1
        lvl = op.get("video_level") or 0
        pk = f"{op.get('video_profile')}@L{lvl / 10.0:.1f}"
        agg["original_profile_level_counts"][pk] = agg["original_profile_level_counts"].get(pk, 0) + 1
        # manifest box-field cross-checks
        pob = rec["prep_boxes"]
        mob = pv["output"]
        box_field_diffs = []
        if mob.get("has_ctts") is not None and bool(mob.get("has_ctts")) != bool(pob["has_ctts"]):
            box_field_diffs.append({"field": "has_ctts", "expected": mob.get("has_ctts"), "actual": pob["has_ctts"]})
        if mob.get("top_level_boxes") and mob.get("top_level_boxes") != pob["top_level_boxes"]:
            box_field_diffs.append({"field": "top_level_boxes", "expected": mob.get("top_level_boxes"), "actual": pob["top_level_boxes"]})
        if mob.get("sync_samples") is not None and pob.get("sync_samples") is not None and mob.get("sync_samples") != pob.get("sync_samples"):
            box_field_diffs.append({"field": "sync_samples", "expected": mob.get("sync_samples"), "actual": pob.get("sync_samples")})
        movie["prepared_box_field_diffs"] = box_field_diffs
        for d in box_field_diffs:
            mm("prepared_box_vs_manifest", idx, d["expected"], d["actual"], "medium", d["field"])
        if sdiffs:
            agg["stream_pair_failures"] += 1
            for d in sdiffs:
                mm("stream_pair", idx, d["expected"], d["actual"], "high", d["field"])
                if str(d["field"]).startswith("prepared_contract:"):
                    agg["prepared_contract_failures"].append({"index": idx, "field": d["field"]})
        # decode results
        dr = dec_results.get(idx, {})
        movie["decode_original"] = dr.get("orig")
        movie["decode_prepared"] = dr.get("prep")
        for kind, key in (("orig", "decode_fail_orig"), ("prep", "decode_fail_prep")):
            d = dr.get(kind, {})
            if not d or not d["decode"]["ok"]:
                agg[key].append(idx)
                mm("decode_" + kind, idx, "ok", (d.get("decode") if d else "missing") or "missing")
            cn = d.get("count", {}) if d else {}
            movie[f"read_frames_{kind}"] = cn.get("nb_read_frames")
        o_cnt = (dr.get("orig") or {}).get("count", {}).get("nb_read_frames")
        p_cnt = (dr.get("prep") or {}).get("count", {}).get("nb_read_frames")
        if isinstance(o_cnt, int):
            agg["orig_read_frames_total"] += o_cnt
            if o_cnt != op.get("nb_frames"):
                mm("frame_count_orig", idx, op.get("nb_frames"), o_cnt, "medium", "nb_read_frames vs container nb_frames")
        if isinstance(p_cnt, int):
            agg["prep_read_frames_total"] += p_cnt
            if p_cnt != pp.get("nb_frames"):
                mm("frame_count_prep", idx, pp.get("nb_frames"), p_cnt, "medium", "nb_read_frames vs container nb_frames")
        if o_cnt != p_cnt:
            agg["frame_count_mismatch"].append({"index": idx, "original": o_cnt, "prepared": p_cnt})
            mm("frame_count_pair", idx, o_cnt, p_cnt, "high", "decoded frame count original vs prepared")
        # audio
        if idx in audio_results:
            au = audio_results[idx]
            movie["audio"] = au
            if au.get("class") in ("original_silent", "audible", "no_audio_track_both"):
                agg["audio_tracks_total"] += 0 if au["class"] == "no_audio_track_both" else 1
            if au.get("class") == "original_silent":
                agg["audio_silent_orig"] += 1
                if au.get("prepared_silent"):
                    agg["audio_silent_prep"] += 1
                else:
                    agg["audio_silent_not_preserved"].append(idx)
                    mm("audio_silence", idx, "prepared silent", au["prepared"])
            elif au.get("class") == "audible":
                agg["audio_audible"].append(idx)
                agg["audio_corr"][str(idx)] = au.get("stereo_flat_corr_lag0")
                agg["audio_snr"][str(idx)] = au.get("stereo_flat_snr_db_lag0")
                agg["audio_mono_corr"][str(idx)] = au.get("mono_corr_lag0")
                agg["audio_mono_snr"][str(idx)] = au.get("mono_snr_db_lag0")
                agg["audio_lags"][str(idx)] = au.get("best_lag_samples")
                if (au.get("stereo_flat_corr_lag0") or 0) < 0.98 or (au.get("stereo_flat_snr_db_lag0") or -999) < 10.0:
                    mm("audio_audible", idx, "stereo_flat corr>=0.98 snr>=10dB",
                       {"stereo_flat_corr_lag0": au.get("stereo_flat_corr_lag0"), "stereo_flat_snr_db_lag0": au.get("stereo_flat_snr_db_lag0")}, "high")
                if au.get("best_lag_samples") != 0:
                    mm("audio_lag", idx, 0, au.get("best_lag_samples"), "medium", "best correlation lag samples")
            elif au.get("class") == "no_audio_track_both":
                pass
            else:
                agg["audio_other"].append(idx)
                mm("audio_other", idx, "silent or audible", au.get("class"), "high")
        # sampled frames
        if idx in frame_results:
            fl = frame_results[idx]
            movie["sampled_frames"] = fl
            movie["sampling"] = sample_meta.get(idx)
            for f in fl:
                agg["sampled_frames_total"] += 1
                pc = f["compare"]
                fi = f["frame_index"]
                if pc.get("active_region"):
                    agg["sampled_frame_active_region_frames"] += 1
                if pc.get("introduced_black"):
                    agg["introduced_black_frames"].append({"index": idx, "frame_index": fi, "t": f["t"], "prepared": f["prepared"]})
                    mm("black_frame_introduced", idx, "non-black original frame", f["prepared"], "critical",
                       f"frame={fi} t={f['t']}")
                elif pc.get("both_black"):
                    agg["matched_black_frames"].append({"index": idx, "frame_index": fi, "t": f["t"],
                                                        "orig_luma_mean": f["original"].get("luma_mean"),
                                                        "prep_luma_mean": f["prepared"].get("luma_mean"),
                                                        "orig_luma_std": f["original"].get("luma_std"),
                                                        "prep_luma_std": f["prepared"].get("luma_std")})
                if pc.get("black_mismatch"):
                    agg["frame_black_mismatch"].append({"index": idx, "frame_index": fi, "t": f["t"],
                                                        "original_black": pc.get("orig_black"), "prepared_black": pc.get("prep_black")})
                    mm("black_frame_mismatch", idx, pc.get("orig_black"), pc.get("prep_black"), "medium",
                       f"frame={fi} t={f['t']}")
                if pc.get("effective_flat"):
                    agg["sampled_frames_flat_pairs"] += 1
                c = pc.get("effective_corr")
                if c is not None:
                    agg["sampled_frame_effective_corr_min"] = c if agg["sampled_frame_effective_corr_min"] is None else min(agg["sampled_frame_effective_corr_min"], c)
                    if c < 0.95:
                        mm("sampled_frame_corr_low", idx, ">=0.95", c, "medium",
                           f"frame={fi} t={f['t']} mae={pc.get('effective_mae_0_255')}")
                m = pc.get("effective_mae_0_255")
                if m is not None:
                    agg["sampled_frame_effective_mae_max"] = m if agg["sampled_frame_effective_mae_max"] is None else max(agg["sampled_frame_effective_mae_max"], m)
                    if m > 10.0:
                        mm("sampled_frame_mae_high", idx, "<=10.0", m, "medium",
                           f"frame={fi} t={f['t']} corr={pc.get('effective_corr')}")
        movies.append(movie)

    # ---- informational notes (not failures) ----
    if agg["matched_black_frames"]:
        notes.append({
            "kind": "info",
            "area": "matched_black_frames",
            "detail": "sampled frames black in BOTH original and prepared (original content fades to black); "
                      "not a transcode-introduced black frame: "
                      + ", ".join(f"movie_{x['index']:02d} frame={x['frame_index']} t={x['t']} "
                                  f"(orig luma_mean={x['orig_luma_mean']}/std={x['orig_luma_std']}, "
                                  f"prep luma_mean={x['prep_luma_mean']}/std={x['prep_luma_std']})"
                                  for x in agg["matched_black_frames"]),
        })
    for m in movies:
        fl = m.get("sampled_frames") or []
        act = [f for f in fl if (f.get("compare") or {}).get("active_region")]
        if act:
            os_ = m["original_streams"]
            ps_ = m["prepared_streams"]
            notes.append({
                "kind": "info",
                "area": "letterbox_active_region",
                "detail": f"movie_{m['index']:02d} ({m['filename']}) original {os_['width']}x{os_['height']} "
                          f"-> prepared {ps_['width']}x{ps_['height']}; aspect-preserving scale+pad yields non-content rows "
                          f"(letterbox bars) in {len(act)} sampled frame(s); active-region corr="
                          + ",".join(str(f["compare"]["active_region"]["corr"]) for f in act)
                          + " mae=" + ",".join(str(f["compare"]["active_region"]["mae"]) for f in act)
                          + " (full-frame corr=" + ",".join(str(f["compare"]["luma_corr"]) for f in act) + ")",
            })
    notes.append({
        "kind": "info",
        "area": "original_box_properties",
        "detail": f"original movies with moov after mdat (not faststart): {agg['original_faststart_false']}; "
                  f"original movies with ctts: {[m['index'] for m in movies if m.get('original_boxes', {}).get('has_ctts')]}; "
                  "the uniform720 prepared outputs are all faststart without ctts (fixed by the transcode/remux policy).",
    })

    # ---- verdict ----
    verdict = "PASS" if not mismatches else "MISMATCH"
    evidence = {
        "schema": "dgps4.par09.p09b.agent13.v1",
        "task": "par09",
        "row": "P09-B",
        "helper": "agent-13",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "elapsed_seconds": round(time.time() - t0, 1),
        "verdict": verdict,
        "expected_pins": EXPECTED,
        "tools": tools,
        "manifest_provenance": manifest_prov,
        "aggregate": agg,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "notes": notes,
        "movies": movies,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)

    def _find_bad(o, path="$", acc=None):
        if acc is None:
            acc = []
        if isinstance(o, dict):
            for k, v in o.items():
                _find_bad(v, f"{path}.{k}", acc)
        elif isinstance(o, (list, tuple)):
            for i, v in enumerate(o):
                _find_bad(v, f"{path}[{i}]", acc)
        elif not isinstance(o, (str, int, float, bool, type(None))):
            acc.append((path, type(o).__name__))
        return acc

    bad = _find_bad(evidence)
    if bad:
        print("NON_JSON_VALUES:", bad[:10])
    out_path.write_text(json.dumps(evidence, indent=1, ensure_ascii=False), encoding="utf-8")
    print("P09B_VERDICT", verdict, "mismatches=", len(mismatches), "elapsed=", round(time.time() - t0, 1))
    for k in ("movies", "probe_ok", "probe_errors", "probe_orig_vs_manifest_diffs", "probe_prep_vs_manifest_diffs",
              "stream_pair_failures", "decode_fail_orig", "decode_fail_prep", "frame_count_mismatch",
              "orig_read_frames_total", "prep_read_frames_total",
              "original_faststart_false", "duration_delta_ms_abs_max",
              "original_resolution_counts", "original_fps_counts", "original_profile_level_counts",
              "audio_tracks_total", "audio_silent_orig", "audio_silent_prep", "audio_silent_not_preserved",
              "audio_audible", "audio_other", "audio_corr", "audio_snr", "audio_mono_corr", "audio_mono_snr",
              "audio_lags", "introduced_black_frames", "matched_black_frames",
              "sampled_frames_total", "sampled_frames_flat_pairs", "sampled_frame_active_region_frames",
              "frame_black_mismatch", "sampled_frame_effective_corr_min", "sampled_frame_effective_mae_max",
              "prepared_contract_failures"):
        print(f"  {k}: {agg.get(k)}")
    for m in mismatches[:40]:
        print("  MISMATCH", m["area"], m.get("movie"), m.get("expected"), "!=", m.get("actual"), m.get("note", ""))
    return 0 if verdict == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
