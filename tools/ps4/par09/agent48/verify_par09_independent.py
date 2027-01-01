#!/usr/bin/env python3
"""par09 helper agent-48: independent original-vs-port verification (P09-A/B/E + fix review).

Independent re-implementation (pure stdlib + pinned FFmpeg 9.1) of the par09
rows comparing the ORIGINAL shipping movies carved from the original pak against
the canonical uniform720 prepared payloads:

  P09-A  fresh original carving (85/85, 484,012,981 B) vs committed extraction
         manifest; canonical prepared manifest 370f53cf (292,017 B, uniform720,
         pack_digest a670e088 recomputed from records) vs prepared payloads on
         disk (85/85 sha256+bytes, 118,386,369 B); optional fix-branch manifest
         and fragment cross-check + stale tracked-manifest negative evidence.
  P09-B  ffprobe metadata/streams/duration for all 85 pairs; full audio decode
         to PCM s16le 48 kHz stereo: silence detection, PCM hash equality for
         silent tracks, correlation/lag/SNR for audible tracks (68/69/70).
  P09-E  every aligned frame compared with FFmpeg ssim+psnr filters after the
         canonical uniform720 original recipe (scale/pad 1280x720 yuv420p);
         sampled quantile frames (0/25/50/75/100%); blackdetect both sides;
         cross-check against the owner's committed par09_row_e.json.

No original media or binaries are committed; only this script and small JSON
evidence. Original files stay under C:/dgps4-cache/original.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FFMPEG_DEFAULT = r"C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe"
FFPROBE_DEFAULT = r"C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe"
PAK_PIN_SHA = "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
PAK_PIN_BYTES = 592471391
CANON_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
CANON_MANIFEST_BYTES = 292017
CANON_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
CANON_OUTPUT_BYTES = 118386369
ORIG_TOTAL_BYTES = 484012981
FFMPEG_SHA = "ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07"
FFPROBE_SHA = "df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08"

ORIG_SCALE = ("scale=1280:720:force_original_aspect_ratio=decrease:"
              "force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2:black,"
              "format=yuv420p")
BLACKDETECT = "blackdetect=d=0.04:pic_th=0.98:pix_th=0.10"
SAMPLED_FRACTIONS = (0.0, 0.25, 0.5, 0.75, 1.0)
SSIM_RE = re.compile(r"n:(\d+)\s+Y:([0-9.]+)\s+U:([0-9.]+)\s+V:([0-9.]+)\s+All:([0-9.]+)\s+\(([-0-9.a-z]+)\)")
PSNR_RE = re.compile(r"n:(\d+)\s+mse_avg:([0-9.]+)\s+.*?psnr_avg:([0-9.]+|inf)")
BLACK_RE = re.compile(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Checks:
    def __init__(self):
        self.items: list[dict] = []

    def add(self, name: str, ok: bool, detail="") -> bool:
        self.items.append({"check": name, "ok": bool(ok), "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} :: {detail}", flush=True)
        return bool(ok)

    def summary(self):
        failed = [c for c in self.items if not c["ok"]]
        return {"checks_total": len(self.items), "checks_passed": len(self.items) - len(failed),
                "checks_failed": len(failed), "failed_checks": [c["check"] for c in failed]}


# --------------------------------------------------------------------------
# P09-A inventory / manifest / payloads
# --------------------------------------------------------------------------
def check_row_a(opts, checks: Checks) -> dict:
    print("== P09-A original inventory / manifest / payloads ==", flush=True)
    out: dict = {}
    pak = Path(opts.pak)
    pak_bytes = pak.stat().st_size
    pak_sha = sha256_file(pak)
    out["pak"] = {"path": str(pak), "bytes": pak_bytes, "sha256": pak_sha}
    checks.add("p09a.pak_pin", pak_bytes == PAK_PIN_BYTES and pak_sha == PAK_PIN_SHA,
               f"{pak_sha[:16]} {pak_bytes}")

    committed = load_json(Path(opts.repo) / "analysis" / "video" / "extracted_manifest.json")
    fresh = load_json(Path(opts.orig_manifest))
    orig_root = Path(opts.orig_dir)
    cv = committed["videos"]
    fv = fresh["videos"]
    mism = []
    if len(cv) != 85 or len(fv) != 85:
        mism.append(f"counts committed={len(cv)} fresh={len(fv)}")
    for i in range(min(len(cv), len(fv))):
        a, b = cv[i], fv[i]
        for key in ("index", "filename", "category", "pak_path", "bytes", "sha256"):
            if a.get(key) != b.get(key):
                mism.append(f"v{i}.{key}: {a.get(key)!r} != {b.get(key)!r}")
    disk_count = 0
    disk_bytes = 0
    disk_mism = []
    for v in fv:
        rel = v["pak_path"]
        p = orig_root / rel
        if not p.is_file():
            disk_mism.append(f"missing {rel}")
            continue
        disk_count += 1
        disk_bytes += p.stat().st_size
        if p.stat().st_size != v["bytes"] or sha256_file(p) != v["sha256"]:
            disk_mism.append(f"hash/size {rel}")
    out["originals"] = {
        "committed_manifest_sha256": sha256_file(Path(opts.repo) / "analysis" / "video" / "extracted_manifest.json"),
        "fresh_manifest_sha256": sha256_file(Path(opts.orig_manifest)),
        "committed_videos": len(cv), "fresh_videos": len(fv),
        "manifest_diffs": mism[:20], "manifest_diff_count": len(mism),
        "disk_files": disk_count, "disk_bytes": disk_bytes,
        "disk_mismatch_count": len(disk_mism), "disk_mismatches": disk_mism[:10],
        "total_bytes_field": fresh.get("extraction", {}).get("total_bytes"),
        "resolutions": fresh.get("summary", {}).get("resolutions"),
        "profiles": fresh.get("summary", {}).get("h264_profile_level"),
        "frame_rates": fresh.get("summary", {}).get("frame_rates"),
        "audio_tracks": fresh.get("summary", {}).get("audio_tracks"),
    }
    checks.add("p09a.originals_85_fresh_disk_and_manifest",
               len(cv) == 85 and len(fv) == 85 and not mism and not disk_mism
               and disk_count == 85 and disk_bytes == ORIG_TOTAL_BYTES,
               f"fresh=85 committed=85 disk={disk_count} bytes={disk_bytes} diff={len(mism)}/{len(disk_mism)}")

    cand_path = Path(opts.candidate_manifest)
    cand_bytes = cand_path.read_bytes()
    cand_sha = hashlib.sha256(cand_bytes).hexdigest()
    cman = json.loads(cand_bytes.decode("utf-8"))
    vids = cman.get("videos", [])
    lines = "".join(
        f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n"
        for v in sorted(vids, key=lambda r: r["index"])
    )
    digest = hashlib.sha256(lines.encode("ascii")).hexdigest()
    actions = {}
    for v in vids:
        actions[v["action"]] = actions.get(v["action"], 0) + 1
    out_bytes = sum(v["output"]["bytes"] for v in vids if v.get("output"))
    out["candidate_manifest"] = {
        "path": str(cand_path), "bytes": len(cand_bytes), "sha256": cand_sha,
        "policy": cman.get("policy"), "videos": len(vids), "actions": actions,
        "escalated": cman.get("summary", {}).get("escalated"),
        "output_bytes": out_bytes,
        "pack_digest_recorded": cman.get("summary", {}).get("pack_digest_sha256"),
        "pack_digest_recomputed": digest,
        "output_resolutions": cman.get("summary", {}).get("output_resolutions"),
        "output_profiles": cman.get("summary", {}).get("output_video_profiles"),
    }
    checks.add("p09a.canonical_manifest_pin_and_digest",
               len(cand_bytes) == CANON_MANIFEST_BYTES and cand_sha == CANON_MANIFEST_SHA
               and cman.get("policy") == "uniform720" and len(vids) == 85
               and actions == {"transcode": 85} and cman.get("summary", {}).get("escalated") == 0
               and out_bytes == CANON_OUTPUT_BYTES and digest == CANON_PACK_DIGEST
               and cman.get("summary", {}).get("pack_digest_sha256") == digest,
               f"sha={cand_sha[:16]} policy={cman.get('policy')} bytes={out_bytes} digest={digest[:16]}")

    prep_dir = Path(opts.prepared_dir)
    files = sorted(p.name for p in prep_dir.iterdir() if p.is_file())
    mp4s = [f for f in files if f.endswith(".mp4")]
    other = [f for f in files if not f.endswith(".mp4")]
    pay_mism = []
    total = 0
    for v in vids:
        name = f"movie_{v['index']:02d}.mp4"
        p = prep_dir / name
        if not p.is_file():
            pay_mism.append(f"missing {name}")
            continue
        sz = p.stat().st_size
        total += sz
        if sz != v["output"]["bytes"] or sha256_file(p) != v["output"]["sha256"]:
            pay_mism.append(name)
    extra_mp4 = [f for f in mp4s if f not in {f"movie_{i:02d}.mp4" for i in range(85)}]
    out["prepared_payloads"] = {
        "dir": str(prep_dir), "files": len(files), "mp4_count": len(mp4s), "other": other,
        "total_bytes": total, "mismatch_count": len(pay_mism), "mismatches": pay_mism[:10],
        "extra_mp4": extra_mp4,
    }
    checks.add("p09a.prepared_payloads_85_match_manifest",
               len(mp4s) == 85 and not pay_mism and not extra_mp4 and total == CANON_OUTPUT_BYTES,
               f"mp4s={len(mp4s)} bytes={total} mismatches={len(pay_mism)} other={other}")
    return out


# --------------------------------------------------------------------------
# P09-B metadata + decoded audio
# --------------------------------------------------------------------------
def probe(ffprobe: str, path: Path) -> dict:
    proc = subprocess.run(
        [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, timeout=120)
    return json.loads(proc.stdout) if proc.returncode == 0 and proc.stdout.strip() else {"error": proc.stderr[-300:]}


def probe_summary(raw: dict) -> dict:
    vs = [s for s in raw.get("streams", []) if s.get("codec_type") == "video"]
    aus = [s for s in raw.get("streams", []) if s.get("codec_type") == "audio"]
    v = vs[0] if vs else {}
    a = aus[0] if aus else None
    fmt = raw.get("format", {})

    def f(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None

    return {
        "video_codec": v.get("codec_name"), "profile": v.get("profile"),
        "level": v.get("level"), "width": v.get("width"), "height": v.get("height"),
        "pix_fmt": v.get("pix_fmt"), "r_frame_rate": v.get("r_frame_rate"),
        "nb_frames": int(v["nb_frames"]) if str(v.get("nb_frames", "")).isdigit() else None,
        "video_duration": f(v.get("duration")), "format_duration": f(fmt.get("duration")),
        "size": int(fmt.get("size", 0) or 0),
        "has_audio": a is not None,
        "audio_codec": a.get("codec_name") if a else None,
        "audio_profile": a.get("profile") if a else None,
        "audio_sample_rate": a.get("sample_rate") if a else None,
        "audio_channels": a.get("channels") if a else None,
        "audio_duration": f(a.get("duration")) if a else None,
    }


def decode_pcm(ffmpeg: str, path: Path) -> bytes:
    proc = subprocess.run(
        [ffmpeg, "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0",
         "-f", "s16le", "-acodec", "pcm_s16le", "-ac", "2", "-ar", "48000", "-"],
        capture_output=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"pcm decode failed rc={proc.returncode}: {proc.stderr[-200:]!r}")
    return proc.stdout


def pcm_metrics(orig: bytes, prep: bytes) -> dict:
    import array
    n = len(orig) // 2
    o = array.array("h")
    o.frombytes(orig[: n * 2])
    p = array.array("h")
    p.frombytes(prep[: n * 2])
    m = min(len(o), len(p))
    orig_nonzero = any(o)
    prep_nonzero = any(p)
    res = {
        "orig_samples": n, "prep_samples": len(p), "orig_nonzero": orig_nonzero,
        "prep_nonzero": prep_nonzero,
        "orig_pcm_sha256": hashlib.sha256(orig).hexdigest(),
        "prep_pcm_sha256": hashlib.sha256(prep).hexdigest(),
    }
    if not orig_nonzero and not prep_nonzero:
        res["silent_or_no_audio"] = True
        return res
    res["silent_or_no_audio"] = False
    # mono downmix (mean of interleaved stereo frames)
    om = [(o[2 * i] + o[2 * i + 1]) * 0.5 for i in range(m // 2)]
    pm = [(p[2 * i] + p[2 * i + 1]) * 0.5 for i in range(m // 2)]
    nn = len(om)
    so = sum(x * x for x in om)
    sp = sum(x * x for x in pm)
    sop = sum(x * y for x, y in zip(om, pm))
    corr = sop / math.sqrt(so * sp) if so > 0 and sp > 0 else 0.0
    err = sum((x - y) ** 2 for x, y in zip(om, pm))
    snr = 10.0 * math.log10(so / err) if err > 0 else float("inf")
    # lag via small cross-correlation search (-2..2 stereo frames)
    best_lag, best_c = 0, -2.0
    frames = m // 2
    for lag in range(-2, 3):
        lo = max(0, -lag)
        hi = min(frames, frames - lag)
        if hi - lo < 100:
            continue
        c = sum(om[i] * pm[i + lag] for i in range(lo, hi))
        if c > best_c:
            best_c, best_lag = c, lag
    res.update({
        "compared_mono_samples": nn,
        "rms_orig": round(math.sqrt(so / nn), 3) if nn else 0.0,
        "rms_prep": round(math.sqrt(sp / nn), 3) if nn else 0.0,
        "correlation": round(corr, 6), "snr_db": round(snr, 3) if math.isfinite(snr) else "inf",
        "lag_frames": best_lag, "gain": round(math.sqrt(sp / so), 6) if so > 0 else 0.0,
    })
    return res


def check_row_b(opts, checks: Checks, orig_root: Path, prep_dir: Path, orig_videos: list, cand: dict) -> dict:
    print("== P09-B metadata/decode/audio ==", flush=True)
    ffmpeg, ffprobe = opts.ffmpeg, opts.ffprobe

    def one(v):
        idx = v["index"]
        op = orig_root / v["pak_path"]
        pp = prep_dir / f"movie_{idx:02d}.mp4"
        om = probe_summary(probe(ffprobe, op))
        pm = probe_summary(probe(ffprobe, pp))
        dec = {}
        if om["has_audio"]:
            try:
                dec = pcm_metrics(decode_pcm(ffmpeg, op), decode_pcm(ffmpeg, pp))
            except Exception as exc:  # noqa: BLE001
                dec = {"error": str(exc)}
        return idx, om, pm, dec

    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, opts.jobs)) as ex:
        for idx, om, pm, dec in ex.map(one, orig_videos):
            results[idx] = (om, pm, dec)

    meta_mism = []
    audio_pairs = {}
    silent, audible, audible_bad = [], [], []
    max_vdur_delta = 0.0
    max_adur_delta = 0.0
    max_frames_delta = 0
    for v in sorted(cand["videos"], key=lambda r: r["index"]):
        idx = v["index"]
        om, pm, dec = results[idx]
        exp = v["output"]
        if pm["size"] != exp["bytes"]:
            meta_mism.append(f"{idx}: size {pm['size']} != {exp['bytes']}")
        if (pm["width"], pm["height"]) != (exp["width"], exp["height"]):
            meta_mism.append(f"{idx}: WxH {pm['width']}x{pm['height']} != {exp['width']}x{exp['height']}")
        if pm["video_codec"] != om["video_codec"] or pm["video_codec"] != "h264":
            meta_mism.append(f"{idx}: video codec {om['video_codec']}->{pm['video_codec']}")
        if om["r_frame_rate"] != pm["r_frame_rate"]:
            meta_mism.append(f"{idx}: fps {om['r_frame_rate']} != {pm['r_frame_rate']}")
        if om["nb_frames"] != pm["nb_frames"]:
            meta_mism.append(f"{idx}: nb_frames {om['nb_frames']} != {pm['nb_frames']}")
        if om["has_audio"] != pm["has_audio"]:
            meta_mism.append(f"{idx}: audio presence {om['has_audio']} != {pm['has_audio']}")
        for key in ("audio_codec", "audio_profile", "audio_sample_rate", "audio_channels"):
            if om[key] != pm[key]:
                meta_mism.append(f"{idx}: {key} {om[key]} != {pm[key]}")
        if om["video_duration"] is not None and pm["video_duration"] is not None:
            d = abs(om["video_duration"] - pm["video_duration"]) * 1000.0
            max_vdur_delta = max(max_vdur_delta, d)
            if d > 1.0:
                meta_mism.append(f"{idx}: video duration delta {d:.3f} ms")
        if om["audio_duration"] is not None and pm["audio_duration"] is not None:
            d = abs(om["audio_duration"] - pm["audio_duration"]) * 1000.0
            max_adur_delta = max(max_adur_delta, d)
            if d > 1.0:
                meta_mism.append(f"{idx}: audio duration delta {d:.3f} ms")
        if "error" in dec:
            meta_mism.append(f"{idx}: decode error {dec['error']}")
            continue
        if om["has_audio"]:
            if dec["orig_samples"] != dec["prep_samples"]:
                meta_mism.append(f"{idx}: pcm samples {dec['orig_samples']} != {dec['prep_samples']}")
            max_frames_delta = max(max_frames_delta, abs(dec["orig_samples"] - dec["prep_samples"]))
            audio_pairs[idx] = dec
            if dec.get("silent_or_no_audio"):
                silent.append(idx)
                if dec["orig_pcm_sha256"] != dec["prep_pcm_sha256"]:
                    meta_mism.append(f"{idx}: silent PCM hash differs")
            else:
                audible.append(idx)
                ok = (dec["lag_frames"] == 0 and dec["correlation"] >= 0.99
                      and (dec["snr_db"] == "inf" or float(dec["snr_db"]) >= 20.0))
                if not ok:
                    audible_bad.append(idx)

    meta = {
        "movies": len(results),
        "mismatch_count": len(meta_mism), "mismatches": meta_mism[:30],
        "max_video_duration_delta_ms": round(max_vdur_delta, 4),
        "max_audio_duration_delta_ms": round(max_adur_delta, 4),
        "max_pcm_frames_delta": max_frames_delta,
        "audio_tracks_total": len(audio_pairs),
        "silent_aac_tracks": len(silent), "silent_indices": silent,
        "audible_indices": audible, "audible_metrics": {str(i): audio_pairs[i] for i in audible},
        "audible_failures": audible_bad,
        "no_audio_stream_indices": [v["index"] for v in sorted(cand["videos"], key=lambda r: r["index"])
                                    if not results[v["index"]][0]["has_audio"]],
    }
    checks.add("p09b.metadata_85_pairs_zero_mismatch", len(results) == 85 and not meta_mism,
               f"movies={len(results)} mismatches={len(meta_mism)} max_vdur_delta_ms={meta['max_video_duration_delta_ms']}")
    checks.add("p09b.audio_sample_counts_silence_preserved",
               len(silent) == 81 and audible == [68, 69, 70] and not meta_mism,
               f"silent={len(silent)}/84 audible={audible} max_frames_delta={max_frames_delta}")
    checks.add("p09b.audible_tracks_corr_lag_snr",
               len(audible) == 3 and not audible_bad
               and all(audio_pairs[i]["correlation"] >= 0.99 and audio_pairs[i]["lag_frames"] == 0
                       and (audio_pairs[i]["snr_db"] == "inf" or float(audio_pairs[i]["snr_db"]) >= 20.0)
                       for i in audible),
               json.dumps([{k: audio_pairs[i][k] for k in ("index" if False else "correlation", "snr_db", "lag_frames", "rms_orig", "rms_prep")} for i in audible] if False else
                          [{**{"index": i}, **{k: audio_pairs[i][k] for k in ("correlation", "snr_db", "lag_frames")}} for i in audible]))
    return {"summary": meta, "per_movie": {str(k): {"orig": v[0], "prep": v[1], "audio": v[2]} for k, v in sorted(results.items())}}


# --------------------------------------------------------------------------
# P09-E frames
# --------------------------------------------------------------------------
def quantile(sorted_vals, q):
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def stats(vals, nd):
    if not vals:
        return {"min": None, "p05": None, "median": None, "mean": None, "max": None}
    s = sorted(vals)
    return {"min": round(s[0], nd), "p05": round(quantile(s, 0.05), nd),
            "median": round(quantile(s, 0.5), nd), "mean": round(sum(s) / len(s), nd),
            "max": round(s[-1], nd)}


def parse_black(stderr: str):
    return [{"start": round(float(m.group(1)), 3), "end": round(float(m.group(2)), 3),
             "duration": round(float(m.group(3)), 3)} for m in BLACK_RE.finditer(stderr)]


def seg_overlap(a, b):
    return max(a["start"], b["start"]) <= min(a["end"], b["end"]) + 1e-6


def compare_movie(task):
    ffmpeg, idx, filename, orig_path, prep_path, orig_fps, nb_orig, nb_prep, logs = task
    logs = Path(logs)
    tmp = logs / f"cmp_{idx:02d}"
    tmp.mkdir(parents=True, exist_ok=True)
    ssim_name, psnr_name = f"ssim_{idx:02d}.log", f"psnr_{idx:02d}.log"
    for p in (tmp / ssim_name, tmp / psnr_name):
        if p.exists():
            p.unlink()
    graph = (f"[0:v]{ORIG_SCALE},split[a1][a2];[1:v]format=yuv420p,split[b1][b2];"
             f"[a1][b1]ssim=stats_file={ssim_name}[o1];[a2][b2]psnr=stats_file={psnr_name}[o2]")
    t0 = time.time()
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", str(orig_path), "-i", str(prep_path),
         "-lavfi", graph, "-map", "[o1]", "-map", "[o2]", "-f", "null", "-"],
        cwd=str(tmp), capture_output=True, text=True, timeout=1800)
    rec = {"index": idx, "filename": filename, "ffmpeg_rc": proc.returncode,
           "stderr_tail": proc.stderr[-200:], "nb_orig": nb_orig, "nb_prep": nb_prep}
    if proc.returncode != 0 or not (tmp / ssim_name).exists() or not (tmp / psnr_name).exists():
        rec["error"] = "ffmpeg ssim/psnr failed"
        return rec
    ssim_map, psnr_map = {}, {}
    for line in (tmp / ssim_name).read_text(errors="replace").splitlines():
        m = SSIM_RE.search(line)
        if m:
            db = m.group(6)
            ssim_map[int(m.group(1))] = {"y": float(m.group(2)), "all": float(m.group(5)),
                                         "inf": db == "inf"}
    for line in (tmp / psnr_name).read_text(errors="replace").splitlines():
        m = PSNR_RE.search(line)
        if m:
            psnr_map[int(m.group(1))] = float("inf") if m.group(3) == "inf" else float(m.group(3))
    ns = sorted(set(ssim_map) & set(psnr_map))
    max_n = max([0] + list(ssim_map) + list(psnr_map))
    rec["compared_frames"] = len(ns)
    rec["missing_frames"] = [n for n in range(1, max_n + 1) if n not in ssim_map or n not in psnr_map]
    fps = float(orig_fps.split("/")[0]) / float(orig_fps.split("/")[1]) if "/" in orig_fps else float(orig_fps)
    ssim_vals = [ssim_map[n]["all"] for n in ns]
    inf_frames = [n - 1 for n in ns if ssim_map[n]["inf"]]
    finite_psnr = [psnr_map[n] for n in ns if math.isfinite(psnr_map[n])]
    rec["ssim_all"] = stats(ssim_vals, 5)
    rec["psnr_avg_db"] = stats(finite_psnr, 3)
    rec["pixel_identical_frame_count"] = len(inf_frames)
    rec["pixel_identical_frames"] = inf_frames
    if ns:
        wn = min(ns, key=lambda n: (ssim_map[n]["all"], n))
        rec["worst_ssim_frame_index"] = wn - 1
        rec["worst_ssim"] = round(ssim_map[wn]["all"], 5)
        fns = [n for n in ns if math.isfinite(psnr_map[n])]
        if fns:
            wp = min(fns, key=lambda n: (psnr_map[n], n))
            rec["worst_psnr_frame_index"] = wp - 1
            rec["worst_psnr_db"] = round(psnr_map[wp], 3)
        else:
            rec["worst_psnr_frame_index"] = None
            rec["worst_psnr_db"] = None
    rec["frames_below_ssim_0.98"] = sum(1 for x in ssim_vals if x < 0.98)
    rec["frames_below_ssim_0.95"] = sum(1 for x in ssim_vals if x < 0.95)
    rec["frames_below_psnr_35"] = sum(1 for x in finite_psnr if x < 35.0)
    rec["frames_below_psnr_30"] = sum(1 for x in finite_psnr if x < 30.0)
    sampled = []
    if ns:
        nf = len(ns)
        for i in sorted({int(round((nf - 1) * q)) for q in SAMPLED_FRACTIONS}):
            n = i + 1
            if n in ssim_map and n in psnr_map:
                pv = psnr_map[n]
                sampled.append({"frame_index": i, "time_s": round(i / fps, 4),
                                "ssim_all": round(ssim_map[n]["all"], 5),
                                "ssim_y": round(ssim_map[n]["y"], 5),
                                "psnr_avg_db": None if math.isinf(pv) else round(pv, 3),
                                "psnr_inf": bool(math.isinf(pv))})
    rec["sampled_frames"] = sampled

    def black(path, vf):
        p = subprocess.run([ffmpeg, "-hide_banner", "-nostdin", "-v", "info", "-i", str(path),
                            "-an", "-vf", vf, "-f", "null", "-"], capture_output=True, text=True, timeout=900)
        return p.returncode, parse_black(p.stderr)

    prc, psegs = black(prep_path, BLACKDETECT)
    orc, osegs = black(orig_path, ORIG_SCALE + "," + BLACKDETECT)
    rec["blackdetect"] = {
        "prepared_rc": prc, "original_rc": orc,
        "prepared_segments": psegs, "original_segments": osegs,
        "prepared_black_seconds": round(sum(s["duration"] for s in psegs), 3),
        "original_black_seconds": round(sum(s["duration"] for s in osegs), 3),
    }
    rec["black_mismatches"] = {
        "prepared_black_not_in_original": [s for s in psegs if not any(seg_overlap(s, o) for o in osegs)],
        "original_black_not_in_prepared": [s for s in osegs if not any(seg_overlap(s, p) for p in psegs)],
    }
    rec["wall_s"] = round(time.time() - t0, 2)
    return rec


def check_row_e(opts, checks: Checks, orig_root: Path, prep_dir: Path, orig_videos: list,
                cand: dict, owner_e_path: str | None) -> dict:
    print("== P09-E all-frame/sampled/black comparison ==", flush=True)
    logs = Path(opts.work_dir) / "frames_logs"
    logs.mkdir(parents=True, exist_ok=True)
    orig_by_idx = {v["index"]: v for v in orig_videos}
    tasks = []
    for v in sorted(cand["videos"], key=lambda r: r["index"]):
        idx = v["index"]
        op = orig_root / orig_by_idx[idx]["pak_path"]
        pp = prep_dir / f"movie_{idx:02d}.mp4"
        tasks.append((opts.ffmpeg, idx, v["filename"], op, pp, v["input"]["fps"],
                      v["input"]["nb_frames"], v["output"]["nb_frames"], logs))
    t0 = time.time()
    recs = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, opts.jobs)) as ex:
        for rec in ex.map(compare_movie, tasks):
            recs.append(rec)
    wall = time.time() - t0
    recs.sort(key=lambda r: r["index"])
    errors = [r["index"] for r in recs if r.get("error")]
    frame_mism = [r["index"] for r in recs
                  if r.get("compared_frames") != r.get("nb_orig") or r.get("compared_frames") != r.get("nb_prep")
                  or r.get("missing_frames")]
    total_frames = sum(r.get("compared_frames", 0) for r in recs)
    ssim_min, ssim_min_idx = 1.0, None
    psnr_min, psnr_min_idx = float("inf"), None
    movie_ssim_medians, movie_psnr_medians = [], []
    sampled_total = 0
    sampled_ssim_min, sampled_psnr_min = 1.0, float("inf")
    ident_total, ident_by_movie = 0, {}
    below_098 = below_095 = below_35 = below_30 = 0
    orig_black_total = prep_black_total = 0.0
    black_movies = []
    prep_not_orig = []
    orig_not_prep = []
    low_ssim, low_psnr = [], []
    for r in recs:
        if r.get("error"):
            continue
        idx = r["index"]
        if r["ssim_all"]["min"] is not None:
            if r["ssim_all"]["min"] < ssim_min:
                ssim_min, ssim_min_idx = r["ssim_all"]["min"], idx
            movie_ssim_medians.append(r["ssim_all"]["median"])
        if r["psnr_avg_db"]["min"] is not None:
            if r["psnr_avg_db"]["min"] < psnr_min:
                psnr_min, psnr_min_idx = r["psnr_avg_db"]["min"], idx
            movie_psnr_medians.append(r["psnr_avg_db"]["median"])
        sampled_total += len(r["sampled_frames"])
        for s in r["sampled_frames"]:
            sampled_ssim_min = min(sampled_ssim_min, s["ssim_all"])
            if s["psnr_avg_db"] is not None:
                sampled_psnr_min = min(sampled_psnr_min, s["psnr_avg_db"])
        if r["pixel_identical_frame_count"]:
            ident_total += r["pixel_identical_frame_count"]
            ident_by_movie[str(idx)] = r["pixel_identical_frame_count"]
        below_098 += r["frames_below_ssim_0.98"]
        below_095 += r["frames_below_ssim_0.95"]
        below_35 += r["frames_below_psnr_35"]
        below_30 += r["frames_below_psnr_30"]
        b = r["blackdetect"]
        orig_black_total += b["original_black_seconds"]
        prep_black_total += b["prepared_black_seconds"]
        if b["original_segments"] or b["prepared_segments"]:
            black_movies.append(idx)
        if r["black_mismatches"]["prepared_black_not_in_original"]:
            prep_not_orig.append({"index": idx, "segments": r["black_mismatches"]["prepared_black_not_in_original"]})
        if r["black_mismatches"]["original_black_not_in_prepared"]:
            orig_not_prep.append({"index": idx, "segments": r["black_mismatches"]["original_black_not_in_prepared"]})
        if r["ssim_all"]["min"] is not None and r["ssim_all"]["min"] < 0.80:
            low_ssim.append({"index": idx, "min": r["ssim_all"]["min"]})
        if r["psnr_avg_db"]["min"] is not None and r["psnr_avg_db"]["min"] < 20.0:
            low_psnr.append({"index": idx, "min": r["psnr_avg_db"]["min"]})

    summary = {
        "movies_compared": len([r for r in recs if not r.get("error")]),
        "total_frames_compared": total_frames,
        "frame_count_mismatches": frame_mism, "ffmpeg_errors": errors,
        "ssim_all_min_overall": round(ssim_min, 5), "ssim_all_min_overall_index": ssim_min_idx,
        "ssim_all_median_of_movie_medians": round(statistics.median(movie_ssim_medians), 5) if movie_ssim_medians else None,
        "psnr_avg_min_overall_db": round(psnr_min, 3) if math.isfinite(psnr_min) else None,
        "psnr_avg_min_overall_index": psnr_min_idx,
        "psnr_avg_median_of_movie_medians_db": round(statistics.median(movie_psnr_medians), 3) if movie_psnr_medians else None,
        "sampled_frames_total": sampled_total,
        "sampled_frames_ssim_min": round(sampled_ssim_min, 5),
        "sampled_frames_psnr_min_db": round(sampled_psnr_min, 3),
        "pixel_identical_frames_total": ident_total,
        "pixel_identical_frames_by_movie": ident_by_movie,
        "frames_below_ssim_0.98": below_098, "frames_below_ssim_0.95": below_095,
        "frames_below_psnr_35": below_35, "frames_below_psnr_30": below_30,
        "movies_with_black_segments": black_movies,
        "black_seconds_original_total": round(orig_black_total, 3),
        "black_seconds_prepared_total": round(prep_black_total, 3),
        "prepared_black_not_original_count": len(prep_not_orig),
        "original_black_not_prepared_count": len(orig_not_prep),
        "low_ssim_frames": low_ssim, "low_psnr_frames": low_psnr,
        "wall_seconds": round(wall, 2),
    }
    checks.add("p09e.all_85_movies_all_frames_compared",
               len(recs) == 85 and not errors and not frame_mism and total_frames == 8811,
               f"movies={summary['movies_compared']} frames={total_frames} errors={len(errors)} frame_mismatch={len(frame_mism)}")
    checks.add("p09e.ssim_psnr_above_mismatch_floors",
               ssim_min >= 0.80 and psnr_min >= 20.0 and not low_ssim and not low_psnr,
               f"ssim_min={summary['ssim_all_min_overall']}@{ssim_min_idx} psnr_min={summary['psnr_avg_min_overall_db']}@{psnr_min_idx}")
    checks.add("p09e.black_segments_match_no_introduced_black",
               len(prep_not_orig) == 0 and len(orig_not_prep) == 0,
               f"orig_black_s={summary['black_seconds_original_total']} prep_black_s={summary['black_seconds_prepared_total']} movies={black_movies}")
    checks.add("p09e.sampled_frames_422",
               sampled_total == 422 and sampled_ssim_min >= 0.80 and sampled_psnr_min >= 20.0,
               f"sampled={sampled_total} ssim_min={summary['sampled_frames_ssim_min']} psnr_min={summary['sampled_frames_psnr_min_db']}")

    owner_x = {"compared": 0, "diffs": []}
    if owner_e_path and Path(owner_e_path).is_file():
        owner = load_json(Path(owner_e_path))
        ov = {r["index"]: r for r in owner.get("videos", [])}
        keys = ("compared_frames", "worst_ssim_frame_index", "worst_ssim", "worst_psnr_frame_index",
                "worst_psnr_db", "pixel_identical_frame_count", "frames_below_ssim_0.98",
                "frames_below_ssim_0.95", "frames_below_psnr_35", "frames_below_psnr_30")
        for r in recs:
            idx = r["index"]
            o = ov.get(idx)
            if not o:
                owner_x["diffs"].append(f"{idx}: missing in owner")
                continue
            for k in keys:
                owner_x["compared"] += 1
                if r.get(k) != o.get(k):
                    owner_x["diffs"].append(f"{idx}.{k}: mine={r.get(k)!r} owner={o.get(k)!r}")
            for k in ("ssim_all", "psnr_avg_db"):
                for sub in ("min", "median", "mean"):
                    owner_x["compared"] += 1
                    if r[k][sub] != o[k].get(sub):
                        owner_x["diffs"].append(f"{idx}.{k}.{sub}: mine={r[k][sub]} owner={o[k].get(sub)}")
            owner_x["compared"] += 1
            if r["blackdetect"]["prepared_black_seconds"] != o["blackdetect"]["prepared_black_seconds"] or \
               r["blackdetect"]["original_black_seconds"] != o["blackdetect"]["original_black_seconds"]:
                owner_x["diffs"].append(f"{idx}.black_seconds differs")
            owner_x["compared"] += 1
            if len(r["sampled_frames"]) != len(o.get("sampled_frames", [])):
                owner_x["diffs"].append(f"{idx}.sampled_count mine={len(r['sampled_frames'])} owner={len(o.get('sampled_frames', []))}")
        summary["owner_crosscheck"] = {"compared": owner_x["compared"], "diff_count": len(owner_x["diffs"]),
                                       "diffs": owner_x["diffs"][:20]}
        checks.add("p09e.owner_evidence_crosscheck_zero_diffs",
                   len(owner_x["diffs"]) == 0 and owner_x["compared"] > 0,
                   f"compared={owner_x['compared']} diffs={len(owner_x['diffs'])}")
    return {"summary": summary, "videos": recs}


# --------------------------------------------------------------------------
# optional fix-branch manifest review (P09-A/D fix re-check)
# --------------------------------------------------------------------------
def check_fix_tree(opts, checks: Checks, orig_videos: list, cand: dict, cand_sha: str) -> dict:
    out: dict = {}
    if not opts.fix09_tree:
        return out
    print("== fix-tree manifest/fragment cross-check ==", flush=True)
    root = Path(opts.fix09_tree)
    man_p = root / "analysis" / "video" / "prepared_movies_manifest.json"
    man_bytes = man_p.read_bytes()
    man_sha = hashlib.sha256(man_bytes).hexdigest()
    man = json.loads(man_bytes.decode("utf-8"))
    digest = hashlib.sha256("".join(
        f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n"
        for v in sorted(man["videos"], key=lambda r: r["index"])).encode()).hexdigest()
    out["fix_manifest"] = {
        "path": str(man_p), "bytes": len(man_bytes), "sha256": man_sha,
        "policy": man.get("policy"), "videos": len(man.get("videos", [])),
        "pack_digest": digest, "equals_canonical_manifest_sha": man_sha == CANON_MANIFEST_SHA,
        "pack_digest_matches_canonical": digest == CANON_PACK_DIGEST,
        "recorded_digest": man.get("summary", {}).get("pack_digest_sha256"),
    }
    checks.add("fix09.tracked_manifest_equals_canonical_370f53cf",
               man_sha == CANON_MANIFEST_SHA and len(man_bytes) == CANON_MANIFEST_BYTES
               and digest == CANON_PACK_DIGEST,
               f"sha={man_sha[:16]} bytes={len(man_bytes)} digest={digest[:16]}")
    out["manifests_byte_equal"] = man_bytes == Path(opts.candidate_manifest).read_bytes()
    checks.add("fix09.tracked_manifest_byte_identical_to_canonical_candidate",
               out["manifests_byte_equal"], f"{out['manifests_byte_equal']}")

    # fragments
    f720 = load_json(root / "analysis" / "video" / "video_fragment_uniform720.json")
    fgen = load_json(root / "analysis" / "video" / "video_fragment.json")
    for label, doc in (("uniform720", f720), ("video_fragment", fgen)):
        entries = doc.get("entries", [])
        bad = 0
        for e in entries:
            m = re.search(r"movie_(\d+)\.mp4$", e.get("path", ""))
            if not m:
                bad += 1
                continue
            v = man["videos"][int(m.group(1))]
            if e.get("sha256") != v["output"]["sha256"] or e.get("raw_size") != v["output"]["bytes"]:
                bad += 1
        out.setdefault("fragments", {})[label] = {
            "entries": len(entries), "mismatches": bad,
            "source_root": doc.get("source_root"), "sha256": sha256_file(root / "analysis" / "video" /
                                                                         ("video_fragment_uniform720.json" if label == "uniform720" else "video_fragment.json")),
        }
        checks.add(f"fix09.fragment_{label}_85_match_manifest_outputs",
                   len(entries) == 85 and bad == 0, f"entries={len(entries)} mismatches={bad}")
    if opts.stale_manifest:
        sm = Path(opts.stale_manifest).read_bytes()
        out["stale_manifest"] = {"path": opts.stale_manifest, "bytes": len(sm),
                                 "sha256": hashlib.sha256(sm).hexdigest(),
                                 "equals_fix_manifest": sm == man_bytes}
        checks.add("fix09.stale_manifest_differs_from_fixed",
                   sm != man_bytes and hashlib.sha256(sm).hexdigest() != CANON_MANIFEST_SHA,
                   f"stale_sha={out['stale_manifest']['sha256'][:16]} bytes={len(sm)}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[4]))
    ap.add_argument("--pak", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak")
    ap.add_argument("--orig-dir", required=True, help="fresh extracted original root containing PUKEY_GODDESS_SHOT_TRICK/...")
    ap.add_argument("--orig-manifest", required=True, help="fresh extraction manifest from extract_videos.py")
    ap.add_argument("--prepared-dir", required=True, help="canonical prepared movies dir (85 mp4 + manifest)")
    ap.add_argument("--candidate-manifest", required=True)
    ap.add_argument("--owner-e", default=None)
    ap.add_argument("--fix09-tree", default=None)
    ap.add_argument("--stale-manifest", default=None)
    ap.add_argument("--ffmpeg", default=FFMPEG_DEFAULT)
    ap.add_argument("--ffprobe", default=FFPROBE_DEFAULT)
    ap.add_argument("--work-dir", default=r"C:\dgps4-a48\work\par09\run48")
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=min(6, os.cpu_count() or 2))
    ap.add_argument("--skip-frames", action="store_true")
    ap.add_argument("--skip-audio", action="store_true")
    opts = ap.parse_args(argv)

    t0 = time.time()
    checks = Checks()
    out: dict = {"row": "par09", "helper": "agent-48", "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    ff_sha, fp_sha = sha256_file(Path(opts.ffmpeg)), sha256_file(Path(opts.ffprobe))
    out["tools"] = {"ffmpeg_sha256": ff_sha, "ffprobe_sha256": fp_sha}
    checks.add("tools.ffmpeg_ffprobe_pins",
               ff_sha == FFMPEG_SHA and fp_sha == FFPROBE_SHA, f"ffmpeg={ff_sha[:16]} ffprobe={fp_sha[:16]}")

    out["row_a"] = check_row_a(opts, checks)
    cand = load_json(Path(opts.candidate_manifest))
    orig_root = Path(opts.orig_dir)
    prep_dir = Path(opts.prepared_dir)
    fresh = load_json(Path(opts.orig_manifest))
    orig_videos = fresh["videos"]
    if not opts.skip_audio:
        out["row_b"] = check_row_b(opts, checks, orig_root, prep_dir, orig_videos, cand)
    if not opts.skip_frames:
        out["row_e"] = check_row_e(opts, checks, orig_root, prep_dir, orig_videos, cand, opts.owner_e)
    if opts.fix09_tree:
        out["fix09"] = check_fix_tree(opts, checks, orig_videos, cand,
                                      out["row_a"]["candidate_manifest"]["sha256"])

    summary = checks.summary()
    verdict = "PASS" if summary["checks_failed"] == 0 else "MISMATCH"
    out["checks"] = checks.items
    out["summary"] = {**summary, "verdict": verdict, "wall_seconds": round(time.time() - t0, 2)}
    outp = Path(opts.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, indent=1, ensure_ascii=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"verdict={verdict} out={outp} ({outp.stat().st_size} bytes) wall={out['summary']['wall_seconds']}s")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
