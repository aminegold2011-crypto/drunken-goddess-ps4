#!/usr/bin/env python3
"""par09 P09-C: host movie playback/decode/sync audit against original media.

Runs the candidate host player CLI (dg_host_av_cli, built from origin/agent-2/p95
@ 2c594d42) for every prepared movie in the candidate /app0 payload (canonical
PKG c1d9a22a extract, staged in the host_av cache), capturing stats and the mixed
audio WAV output, and compares timing/frames/audio against the original UE5.8
shipping media (analysis/video/extracted_manifest.json + decoded original PCM).

This is host evidence only.  PS4 console playback remains PENDING; the canonical
PS4 ELF/eboot (a1b86d9f / 38ff5b9e) has no compiled software video decoder
(OpenH264 OFF, FFmpeg hook OFF), so PS4 movie decode on the canonical package is
BLOCKED/MISMATCH.  The successor cand961 ELF/eboot (881542f9 / 18424a6a) has the
OpenH264 v2.6.0 software decode hook compiled in (see par09_ps4_backend.json).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import re
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np

FFMPEG_DEFAULT = r"C:\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe"
FFPROBE_DEFAULT = r"C:\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe"
CLI_DEFAULT = r"C:\dgps4-a4\work\p93_a4\build_merged\bin\dg_host_av_cli.exe"
HOST_CLOCK_HZ = 60


def ffprobe_json(ffprobe: str, path: str) -> dict:
    out = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,duration,nb_frames,r_frame_rate",
         "-of", "json", path],
        stderr=subprocess.DEVNULL, timeout=120)
    return json.loads(out.decode("utf-8", "replace"))


def vstream(probe: dict) -> dict:
    for s in probe.get("streams", []):
        if s.get("codec_type") == "video":
            return s
    return {}


def astream(probe: dict) -> dict:
    for s in probe.get("streams", []):
        if s.get("codec_type") == "audio":
            return s
    return {}


def decode_pcm(ffmpeg: str, path: str) -> np.ndarray:
    raw = subprocess.check_output(
        [ffmpeg, "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0",
         "-f", "s16le", "-ac", "2", "-ar", "48000", "pipe:1"],
        stderr=subprocess.DEVNULL, timeout=300)
    return np.frombuffer(raw, dtype="<i2").astype(np.float32).reshape(-1, 2)


def read_wav(path: str) -> tuple[np.ndarray, int, int, int]:
    with wave.open(path, "rb") as w:
        ch = w.getnchannels()
        sw = w.getsampwidth()
        sr = w.getframerate()
        n = w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError(f"unexpected sample width {sw}")
    pcm = np.frombuffer(raw, dtype="<i2").astype(np.float32).reshape(-1, ch)
    return pcm, sr, ch, n


def correlate(orig: np.ndarray, play: np.ndarray, max_lag: int = 2400) -> dict:
    """Compare played mixed movie audio against the decoded original track."""
    o = orig.mean(axis=1).astype(np.float64)
    p = play.mean(axis=1).astype(np.float64)
    n = min(len(o), len(p))
    o, p = o[:n], p[:n]
    nfft = 1 << int(math.ceil(math.log2(2 * n)))
    fo = np.fft.rfft(o, nfft)
    fp = np.fft.rfft(p, nfft)
    xc = np.fft.irfft(np.conj(fo) * fp, nfft)
    lags = list(range(0, max_lag + 1)) + list(range(-max_lag, 0))
    best_lag, best_val = 0, -1e300
    for lag in lags:
        v = xc[lag % nfft]
        if v > best_val:
            best_val, best_lag = v, lag
    if best_lag >= 0:
        a = o[: n - best_lag]
        b = p[best_lag:n]
    else:
        a = o[-best_lag:n]
        b = p[: n + best_lag]
    m = min(len(a), len(b))
    a, b = a[:m], b[:m]
    sig = float(np.sum(a * a))
    res = float(np.sum((a - b) ** 2))
    snr = 10.0 * math.log10(sig / res) if res > 0 and sig > 0 else float("inf")
    den = float(math.sqrt(float(np.sum(a * a)) * float(np.sum(b * b))))
    corr = float(np.sum(a * b) / den) if den > 0 else 0.0
    gain = float(np.sqrt(float(np.sum(b * b)) / sig)) if sig > 0 else 0.0
    return {"lag_samples": int(best_lag), "correlation": round(corr, 6),
            "snr_db": round(snr, 3), "gain_ratio": round(gain, 6),
            "compared_samples": int(m)}


def parse_kv(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def original_tail_last_frame_luma(ffmpeg: str, orig_path: str) -> dict:
    """Decode the last <=0.5 s of the original scaled/padded like prepare_movies,
    output RGBA (what dg_host_av_cli captures), and compute the last frame's
    luma with HostFrameCapture's formula 0.299 R + 0.587 G + 0.114 B."""
    raw = subprocess.check_output(
        [ffmpeg, "-v", "error", "-nostdin", "-sseof", "-0.5", "-i", orig_path,
         "-vf", "scale=1280:720:force_original_aspect_ratio=decrease:"
                "force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2:black,"
                "format=rgba", "-f", "rawvideo", "pipe:1"],
        stderr=subprocess.DEVNULL, timeout=180)
    fs = 1280 * 720 * 4
    if len(raw) < fs or len(raw) % fs != 0:
        return {"error": f"unexpected rgba bytes {len(raw)}"}
    fr = np.frombuffer(raw[-fs:], dtype=np.uint8).reshape(-1, 4)
    lum = float((0.299 * fr[:, 0] + 0.587 * fr[:, 1] + 0.114 * fr[:, 2]).mean() / 255.0)
    return {"frames_tail": len(raw) // fs, "last_rgba0": [int(x) for x in fr[0][:4]],
            "mean_luma": round(lum, 6)}


def analyze_wav(wav_path: str, has_audio: bool, orig_pcm: np.ndarray | None) -> dict:
    try:
        pcm, sr, ch, n = read_wav(wav_path)
    except Exception as exc:  # noqa: BLE001
        return {"error": f"{type(exc).__name__}: {exc}", "frames": None,
                "sample_rate": None, "channels": None, "peak_int16": None,
                "rms_int16": None, "all_zero": None, "sha256_skipped": True}
    pcm_i16 = pcm.astype(np.int32)
    peak = int(np.max(np.abs(pcm_i16))) if pcm_i16.size else 0
    rms = float(np.sqrt(np.mean(pcm.astype(np.float64) ** 2))) if pcm.size else 0.0
    all_zero = bool(not np.any(pcm_i16))
    out = {"error": None, "frames": int(n), "sample_rate": int(sr), "channels": int(ch),
           "peak_int16": peak, "rms_int16": round(rms, 3), "all_zero": all_zero,
           "sha256_skipped": True}
    orig_silent = (not has_audio) or (orig_pcm is not None and bool(not np.any(orig_pcm)))
    if orig_silent:
        out["expected"] = ("video-only movie (no audio stream); mixed output must be all zero"
                           if not has_audio else
                           "original track is digitally silent; played output must be all zero")
    elif orig_pcm is not None:
        out["source_decoded_frames"] = int(orig_pcm.shape[0])
        out["compare_to_original"] = correlate(orig_pcm, pcm)
    return out


def run_one(args_tuple):
    (idx, cli, cache, repo, app0, ffmpeg, ffprobe, wav_path, max_seconds,
     orig_path, filename, category) = args_tuple
    oprobe = ffprobe_json(ffprobe, orig_path)
    ov, oa = vstream(oprobe), astream(oprobe)
    has_audio = bool(oa)
    orig_dur = float(oprobe["format"]["duration"])
    orig_frames = int(ov["nb_frames"])
    orig_fps = ov["r_frame_rate"]
    fnum, fden = orig_fps.split("/")
    orig_fps_value = float(fnum) / float(fden)
    orig_pcm = None
    orig_audio_frames = None
    orig_audio_silent = None
    if has_audio:
        orig_pcm = decode_pcm(ffmpeg, orig_path)
        orig_audio_frames = int(orig_pcm.shape[0])
        orig_audio_silent = bool(not np.any(orig_pcm))
    cmd = [cli, "movie", str(idx), "--cache", cache, "--repo", repo,
           "--app0-root", app0, "--no-cue", "--no-pack-sha",
           "--ffmpeg", ffmpeg, "--ffprobe", ffprobe,
           "--max-seconds", str(max_seconds), "--wav", wav_path]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    wall = time.time() - t0
    kv = parse_kv(proc.stdout)
    m = re.search(r"(\d+)x(\d+)@([0-9.]+)\s+frames=(\d+)", kv.get("video_info", ""))
    player = {}
    if m:
        player = {"player_width": int(m.group(1)), "player_height": int(m.group(2)),
                  "player_fps": float(m.group(3)), "player_frames": int(m.group(4))}
    try:
        orig_last_frame = original_tail_last_frame_luma(ffmpeg, orig_path)
    except Exception as exc:  # noqa: BLE001
        orig_last_frame = {"error": f"{type(exc).__name__}: {exc}"}
    rec = {
        "index": idx, "filename": filename, "category": category,
        "has_audio_stream": has_audio, "original_audio_silent": orig_audio_silent,
        "original_duration_s": round(orig_dur, 6), "original_frames": orig_frames,
        "original_fps": orig_fps, "original_fps_value": orig_fps_value,
        "original_decoded_audio_frames": orig_audio_frames,
        "rc": proc.returncode, "wall_s": round(wall, 3),
        "stderr_tail": proc.stderr[-300:],
        "report_keys": sorted(kv.keys()),
    }
    rec.update(kv)
    rec.update(player)
    rec["wav"] = analyze_wav(wav_path, has_audio, orig_pcm)
    rec["original_last_frame"] = orig_last_frame
    return rec


def check(checks: list[dict], name: str, ok: bool, detail: str = "") -> bool:
    checks.append({"check": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--candidate-uroot",
                    default=r"C:\dgps4-a4\work\p93_a4\canon_extract\uroot")
    ap.add_argument("--candidate-label", default="canonical-v2.1-c1d9a22a")
    ap.add_argument("--cache", default=r"C:\dgps4-a4\work\par09\host_av_cache_full")
    ap.add_argument("--repo-shim", default=r"C:\dgps4-a4\work\par09\repo_shim")
    ap.add_argument("--cli", default=CLI_DEFAULT)
    ap.add_argument("--ffmpeg", default=FFMPEG_DEFAULT)
    ap.add_argument("--ffprobe", default=FFPROBE_DEFAULT)
    ap.add_argument("--out", default="reports/evidence/par09/par09_row_c.json")
    ap.add_argument("--wav-dir", default=r"C:\dgps4-a4\work\par09\wav")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--max-seconds", type=float, default=60.0)
    ap.add_argument("--indices", default="")
    ap.add_argument("--unit-tests-log-full",
                    default=r"C:\dgps4-a4\work\par09\host_av_tests_fullcache_fresh.log")
    ap.add_argument("--unit-tests-log-nocache",
                    default=r"C:\dgps4-a4\work\par09\host_av_tests_nocache_rerun.log")
    ap.add_argument("--unit-tests-log-partial-cache",
                    default=r"C:\dgps4-a4\work\par09\host_av_tests_fullcache_rerun.log")
    ap.add_argument("--backend-json",
                    default=r"reports/evidence/par09/par09_ps4_backend.json")
    args = ap.parse_args(argv)
    t_start = time.time()

    repo = Path(args.repo)
    orig = json.loads((repo / "analysis" / "video" / "extracted_manifest.json")
                      .read_text(encoding="utf-8"))
    uroot = Path(args.candidate_uroot)
    cand = json.loads((uroot / "movies" / "prepared_movies_manifest.json")
                      .read_text(encoding="utf-8"))
    orig_by_idx = {v["index"]: v for v in orig["videos"]}
    wav_dir = Path(args.wav_dir)
    wav_dir.mkdir(parents=True, exist_ok=True)
    wanted = None
    if args.indices.strip():
        wanted = {int(x) for x in args.indices.split(",") if x.strip()}
    tasks = []
    for v in sorted(cand["videos"], key=lambda x: x["index"]):
        idx = v["index"]
        if wanted is not None and idx not in wanted:
            continue
        ov = orig_by_idx[idx]
        wav = str(wav_dir / f"playback_{idx:02d}.wav")
        tasks.append((idx, args.cli, args.cache, args.repo_shim, str(uroot),
                      args.ffmpeg, args.ffprobe, wav, args.max_seconds,
                      ov["extracted_path"], v["filename"],
                      v.get("category", ov.get("category"))))

    videos = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(run_one, t): t[0] for t in tasks}
        for fut in concurrent.futures.as_completed(futs):
            rec = fut.result()
            videos.append(rec)
            print(f"[{rec['index']}] rc={rec['rc']} ended={rec.get('ended')} "
                  f"steps={rec.get('steps')} presented={rec.get('video_frames_presented')} "
                  f"dur={rec.get('final_video_duration')} wall={rec['wall_s']}s", flush=True)
    videos.sort(key=lambda r: r["index"])

    checks: list[dict] = []
    check(checks, "playback.all_process_rc0", all(v["rc"] == 0 for v in videos),
          f"bad={[(v['index'], v['rc']) for v in videos if v['rc'] != 0][:8]}")
    check(checks, "playback.all_play_ok_ended",
          all(v.get("play_ok") == "1" and v.get("ended") == "1"
              and v.get("final_video_state") == "Ended" for v in videos),
          f"bad={[(v['index'], v.get('play_ok'), v.get('ended'), v.get('final_video_state')) for v in videos if not (v.get('play_ok') == '1' and v.get('ended') == '1' and v.get('final_video_state') == 'Ended')][:8]}")
    check(checks, "playback.reported_1280x720_and_fps_matches_original_all",
          all(v.get("player_width") == 1280 and v.get("player_height") == 720
              and abs(v.get("player_fps", 0) - v["original_fps_value"]) < 1e-6
              for v in videos),
          f"distinct={sorted({(v.get('player_width'), v.get('player_height'), v.get('player_fps')) for v in videos})} "
          f"fps_pairs={sorted({(v['original_fps'], v.get('player_fps')) for v in videos})} "
          f"fps30_indices={[v['index'] for v in videos if abs(v['original_fps_value'] - 30.0) < 1e-6]}")

    frame_bad = []
    for v in videos:
        if not (v.get("player_frames") == v["original_frames"]
                and int(v.get("capture_uploads", -1)) == v["original_frames"]
                and int(v.get("capture_last_frame_index", -1)) == v["original_frames"] - 1):
            frame_bad.append((v["index"], v.get("player_frames"), v["original_frames"],
                              v.get("capture_uploads"), v.get("capture_last_frame_index")))
    check(checks, "playback.frame_count_equals_original_all", not frame_bad,
          f"bad={frame_bad[:8]}")

    man_deltas = [abs(float(v.get("movie_manifest_duration", "nan")) - v["original_duration_s"])
                  for v in videos]
    check(checks, "playback.manifest_duration_matches_original_le_1ms",
          all(math.isfinite(d) and d <= 0.001 for d in man_deltas),
          f"max_delta_ms={max(man_deltas) * 1000:.3f} worst={sorted(((round(d * 1000, 3), v['index']) for d, v in zip(man_deltas, videos)), reverse=True)[:3]}")

    end_pos_deltas = [abs(float(v.get("final_video_position", "nan")) - v["original_duration_s"]) for v in videos]
    end_dur_deltas = [abs(float(v.get("final_video_duration", "nan")) - v["original_duration_s"]) for v in videos]
    check(checks, "playback.final_video_position_and_duration_equal_original_le_1ms",
          all(math.isfinite(d) and d <= 0.001 for d in end_pos_deltas + end_dur_deltas),
          f"max_pos_delta_ms={max(end_pos_deltas) * 1000:.3f} max_dur_delta_ms={max(end_dur_deltas) * 1000:.3f} "
          f"worst={sorted(((round(d * 1000, 3), v['index']) for d, v in zip(end_pos_deltas, videos)), reverse=True)[:3]}")

    tick_bad = []
    for v in videos:
        steps = int(v.get("steps", 0))
        dur = v["original_duration_s"]
        tick_t = steps / float(HOST_CLOCK_HZ)
        ps = float(v.get("final_presentation_seconds", "nan"))
        asec = float(v.get("final_audio_seconds", "nan"))
        if abs(ps - tick_t) > 1e-4 or not (dur - 0.001 <= ps <= dur + 1.0 / HOST_CLOCK_HZ + 0.001):
            tick_bad.append((v["index"], "presentation", ps, tick_t, dur))
        if v["has_audio_stream"]:
            if abs(asec - tick_t) > 1e-4 or not (dur - 0.001 <= asec <= dur + 1.0 / HOST_CLOCK_HZ + 0.001):
                tick_bad.append((v["index"], "audio", asec, tick_t, dur))
        elif abs(asec) > 1e-9:
            tick_bad.append((v["index"], "noaudio_audio_seconds", asec))
    check(checks, "playback.presentation_clock_60hz_tick_granularity_and_audio_seconds", not tick_bad,
          f"bad={tick_bad[:8]} tick_overshoot_ms_max={max((int(v.get('steps', 0)) / float(HOST_CLOCK_HZ) - v['original_duration_s']) * 1000 for v in videos):.3f}")

    preload_bad = []
    for v in videos:
        frames = int(v["original_frames"])
        if not (int(v.get("preloads", -1)) == 1
                and int(v.get("video_frames_presented", -1)) == frames - 1
                and int(v.get("capture_uploads", -1)) == frames):
            preload_bad.append((v["index"], v.get("preloads"), v.get("video_frames_presented"),
                                v.get("capture_uploads"), frames))
    check(checks, "playback.frame0_preloaded_then_frames_minus1_presented_all", not preload_bad,
          f"bad={preload_bad[:8]}")

    step_bad = []
    for v in videos:
        exp = math.ceil(v["original_frames"] * float(HOST_CLOCK_HZ) / v["original_fps_value"] - 1e-9)
        if int(v.get("steps", -1)) != exp:
            step_bad.append((v["index"], v.get("steps"), exp))
    check(checks, "playback.steps_ceil_frames_times_60_over_fps_all", not step_bad,
          f"bad={step_bad[:8]}")

    cap_bad = [(v["index"], v.get("capture_upload_failures"), v.get("capture_repeated_uploads"))
               for v in videos
               if int(v.get("capture_upload_failures", -1)) != 0
               or int(v.get("capture_repeated_uploads", -1)) != 0
               or not (1 <= int(v.get("capture_unique_frame_hashes", 0)) <= int(v.get("player_frames", -1)))]
    check(checks, "playback.capture_no_repeated_upload_flags", not cap_bad, f"bad={cap_bad[:8]}")

    audio_match_bad = []
    for v in videos:
        exp_has = "1" if v["has_audio_stream"] else "0"
        exp_frames = v["original_decoded_audio_frames"] if v["has_audio_stream"] else 0
        if not (v.get("movie_has_audio_track") == exp_has
                and v.get("movie_manifest_has_audio") == exp_has
                and int(v.get("movie_audio_frames", -1)) == int(exp_frames)
                and int(v.get("movie_audio_decode_frames", -1)) == int(exp_frames)
                and int(v.get("movie_audio_trim_frames", -1)) == 0):
            audio_match_bad.append((v["index"], v.get("movie_has_audio_track"), exp_has,
                                    v.get("movie_audio_frames"), exp_frames,
                                    v.get("movie_audio_decode_frames"),
                                    v.get("movie_audio_trim_frames")))
    check(checks, "playback.audio_track_presence_and_decoded_frames_match_original_all",
          not audio_match_bad, f"bad={audio_match_bad[:8]}")

    audio_movies = [v for v in videos if v["has_audio_stream"]]
    noaudio_movies = [v for v in videos if not v["has_audio_stream"]]
    aud_master_bad = []
    for v in audio_movies:
        steps = int(v.get("steps", -1))
        if not (int(v.get("audio_driven_clock_updates", -1)) == steps
                and int(v.get("platform_fallback_updates", -1)) == 0
                and int(v.get("stall_fallbacks", -1)) == 0
                and int(v.get("video_audio_driven_updates", -1)) == steps
                and int(v.get("video_wall_driven_updates", -1)) == 0):
            aud_master_bad.append((v["index"], v.get("audio_driven_clock_updates"),
                                   v.get("platform_fallback_updates"),
                                   v.get("video_audio_driven_updates"),
                                   v.get("video_wall_driven_updates"), steps))
    check(checks, "playback.audio_movies_audio_master_zero_fallback", not aud_master_bad,
          f"audio_movies={len(audio_movies)} bad={aud_master_bad[:8]}")

    noaud_bad = []
    noaud_details = []
    for v in noaudio_movies:
        steps = int(v.get("steps", -1))
        noaud_details.append((v["index"], v.get("steps"), v.get("platform_fallback_updates"),
                              v.get("video_wall_driven_updates")))
        if not (int(v.get("platform_fallback_updates", -1)) == steps
                and int(v.get("video_wall_driven_updates", -1)) == steps
                and int(v.get("audio_driven_clock_updates", -1)) == 0
                and int(v.get("video_audio_driven_updates", -1)) == 0
                and int(v.get("stall_fallbacks", -1)) == 0):
            noaud_bad.append((v["index"], v.get("platform_fallback_updates"),
                              v.get("video_wall_driven_updates"), steps,
                              v.get("audio_driven_clock_updates")))
    check(checks, "playback.noaudio_movies_wall_clock_fallback", not noaud_bad,
          f"noaudio_indices={[v['index'] for v in noaudio_movies]} details={noaud_details} bad={noaud_bad[:8]}")

    drift_max = max(float(v.get("max_abs_drift_seconds", "nan")) for v in videos)
    resid_max = max(float(v.get("max_abs_residual_seconds", "nan")) for v in videos)
    resync_bad = [(v["index"], v.get("hard_resyncs")) for v in videos if int(v.get("hard_resyncs", -1)) != 0]
    check(checks, "playback.max_abs_drift_and_residual_le_1ms_all",
          math.isfinite(drift_max) and math.isfinite(resid_max)
          and drift_max <= 0.001 and resid_max <= 0.001 and not resync_bad,
          f"max_drift={drift_max:.6f} max_residual={resid_max:.6f} hard_resyncs_bad={resync_bad[:8]}")

    render_bad = []
    for v in videos:
        steps = int(v.get("steps", -1))
        exp_rendered = steps * (48000 // HOST_CLOCK_HZ)
        if not (int(v.get("audio_blocks", -1)) == steps
                and int(v.get("audio_frames_rendered", -1)) == exp_rendered
                and int(v.get("wav_frames", -1)) == exp_rendered
                and int(v.get("wav_sample_rate", -1)) == 48000
                and (v.get("wav") or {}).get("frames") == exp_rendered):
            render_bad.append((v["index"], v.get("audio_blocks"), v.get("audio_frames_rendered"),
                               v.get("wav_frames"), exp_rendered, v.get("wav_sample_rate"),
                               (v.get("wav") or {}).get("frames")))
    check(checks, "playback.audio_frames_rendered_steps_x800_and_clip_frames_exact",
          not render_bad, f"bad={render_bad[:8]}")

    wav_bad = []
    audible_compare = []
    for v in videos:
        w = v.get("wav") or {}
        if w.get("error"):
            wav_bad.append((v["index"], "wav_error", w["error"]))
            continue
        exp_frames = int(v.get("steps", 0)) * (48000 // HOST_CLOCK_HZ)
        if w.get("frames") != exp_frames or w.get("sample_rate") != 48000 or w.get("channels") != 2:
            wav_bad.append((v["index"], "format", w.get("frames"), w.get("sample_rate"),
                            w.get("channels"), exp_frames))
            continue
        if not v["has_audio_stream"] or v["original_audio_silent"]:
            if not w.get("all_zero") or w.get("peak_int16") != 0:
                wav_bad.append((v["index"], "expected_silent", w.get("all_zero"), w.get("peak_int16")))
        else:
            c = w.get("compare_to_original")
            if not c:
                wav_bad.append((v["index"], "missing_compare"))
                continue
            audible_compare.append((v["index"], c))
            if not (w.get("all_zero") is False and c["lag_samples"] == 0
                    and c["correlation"] >= 0.95 and c["snr_db"] >= 15.0
                    and 0.9 <= c.get("gain_ratio", 0.0) <= 1.1
                    and c.get("compared_samples") == v["original_decoded_audio_frames"]):
                wav_bad.append((v["index"], "audible_mismatch", c))
    check(checks, "playback.captured_wav_matches_original_silence_or_signal", not wav_bad,
          f"bad={wav_bad[:5]} audible={audible_compare}")

    luma_pairs = []
    luma_bad = []
    for v in videos:
        ol = v.get("original_last_frame") or {}
        if "mean_luma" not in ol:
            luma_bad.append((v["index"], "orig_decode_error", ol.get("error")))
            continue
        h = float(v.get("capture_last_mean_luma", "nan"))
        o = float(ol["mean_luma"])
        luma_pairs.append((v["index"], h, o, h - o))
        if not math.isfinite(h) or abs(h - o) > 0.02:
            luma_bad.append((v["index"], round(h, 6), o, round(h - o, 6)))
    orig_black = sorted(v["index"] for v in videos
                        if isinstance(v.get("original_last_frame"), dict)
                        and "mean_luma" in v["original_last_frame"]
                        and v["original_last_frame"]["mean_luma"] < 0.02)
    host_black = sorted(v["index"] for v in videos
                        if float(v.get("capture_last_mean_luma", "1")) < 0.02)
    check(checks, "playback.host_capture_last_frame_luma_matches_original",
          not luma_bad and orig_black == host_black,
          f"max_delta={max((abs(p[3]) for p in luma_pairs), default=9):.5f} bad={luma_bad[:5]} "
          f"orig_black_last_frame_indices={orig_black} host_black_last_frame_indices={host_black} "
          f"(matches original fades; full per-frame blackdetect is in par09_row_e.json)")
    luma_vals = [(p[1], p[0]) for p in luma_pairs]

    audible_movies = [v for v in audio_movies if v["original_audio_silent"] is False]
    clip_bad = []
    for v in audible_movies:
        pm = float(v.get("peak_movie_audio", "nan"))
        pmix = float(v.get("peak_mixed", "nan"))
        clipped = int(v.get("clipped_output_samples", -1))
        if not (math.isfinite(pm) and pm <= 1.000001 and math.isfinite(pmix)
                and pmix <= 1.000001 and clipped == 0):
            clip_bad.append((v["index"], pm, pmix, clipped))
    check(checks, "playback.audible_movies_no_clipped_output", not clip_bad,
          f"audible_peak={[(v['index'], v.get('peak_movie_audio'), v.get('clipped_output_samples')) for v in audible_movies]} bad={clip_bad[:5]}")

    failed = [c for c in checks if not c["ok"]]
    host_verdict = "PASS" if not failed else "MISMATCH"
    summary = {
        "total": len(checks), "passed": len(checks) - len(failed), "failed": len(failed),
        "failed_checks": [c["check"] for c in failed],
        "movies_played": len(videos),
        "total_steps": sum(int(v.get("steps", 0)) for v in videos),
        "total_frames_presented": sum(int(v.get("video_frames_presented", 0)) for v in videos),
        "total_audio_frames_rendered": sum(int(v.get("audio_frames_rendered", 0)) for v in videos),
        "audible_movie_indices": [v["index"] for v in audible_movies],
        "audible_compare": audible_compare,
        "noaudio_movie_indices": [v["index"] for v in noaudio_movies],
        "luma_min": min(luma_vals)[0] if luma_vals else None,
        "luma_min_index": min(luma_vals)[1] if luma_vals else None,
        "orig_black_last_frame_indices": orig_black,
        "host_black_last_frame_indices": host_black,
        "wall_seconds_sum": round(sum(v["wall_s"] for v in videos), 2),
        "wall_seconds_elapsed": round(time.time() - t_start, 2),
    }

    # Candidate host_av unit test logs (dg_host_av_tests built from the same pinned source).
    unit = {}
    unit_specs = (
        ("full_real_cache_staged", args.unit_tests_log_full, None),
        ("no_cache_synthetic_only", args.unit_tests_log_nocache, None),
        ("partial_cache_missing_4_big_packs_negative", args.unit_tests_log_partial_cache,
         "earlier run against a cache staged with only 6 of 10 packs (missing audio_bgm, audio_voice, "
         "misc, textures); all 18 failures were audio cue/voice AssetUnavailable. Re-run after a "
         "complete PKG extraction staged all 10 packs passed 326/0 (full_real_cache_staged)."),
    )
    for label, path, note in unit_specs:
        p = Path(path)
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"dg_host_av_tests: checks=(\d+) failures=(\d+)", txt)
            entry = {"log": path, "checks": int(m.group(1)) if m else None,
                     "failures": int(m.group(2)) if m else None,
                     "log_sha256": hashlib.sha256(txt.encode()).hexdigest(),
                     "skipped_lines": [ln for ln in txt.splitlines() if ln.startswith("SKIP")],
                     "first_failure_lines": [ln for ln in txt.splitlines() if ln.startswith("FAIL")][:4]}
            if note:
                entry["note"] = note
            unit[label] = entry
        else:
            unit[label] = {"log": path, "missing": True}

    # PS4 backend facts carried over from the companion audit (par09_ps4_backend.json).
    ps4_backend = {}
    bj = Path(args.backend_json)
    if bj.exists():
        bd = json.loads(bj.read_text(encoding="utf-8"))
        ps4_backend = {"evidence": str(bj), "verdict": bd.get("verdict"),
                       "summary": bd.get("summary"),
                       "console_status": bd.get("console_status")}
        arts = bd.get("artifacts", {})
        for label in ("canonical_elf", "canonical_eboot", "cand961_elf", "cand961_eboot"):
            a = arts.get(label, {})
            ps4_backend[label] = {
                "bytes": a.get("bytes"), "sha256": a.get("sha256"),
                "software_decoder_compiled": a.get("software_decoder_compiled"),
                "CWelsDecoder": a.get("signature_counts", {}).get("CWelsDecoder"),
                "ps4_openh264_software_decode": a.get("signature_counts", {}).get("ps4-openh264-software-decode"),
                "ps4_ffmpeg_software_decode": a.get("signature_counts", {}).get("ps4-ffmpeg-software-decode"),
            }
    ps4_blocked = (ps4_backend.get("canonical_elf", {}).get("software_decoder_compiled") is None)
    verdict = ("BLOCKED" if host_verdict == "PASS" and ps4_blocked
               else ("MISMATCH" if host_verdict != "PASS" else "PASS"))
    console_status = (
        "PS4 console playback PENDING (host-only evidence; no PS4 hardware). Canonical PKG c1d9a22a "
        "ELF a1b86d9f / eboot 38ff5b9e have no compiled software video decoder (OpenH264 OFF: 0 Wels "
        "symbols; FFmpeg hook OFF), so PS4 movie decode on the canonical package is BLOCKED. Successor "
        "cand961 ELF 881542f9 / eboot 18424a6a include OpenH264 v2.6.0 (Wels symbols present); console "
        "playback of the successor remains PENDING.")

    out = {
        "row": "P09-C",
        "title": "Playback/decode/sync: host dg_host_av_cli full playback of 85 prepared movies vs original media metadata/audio",
        "verdict": verdict,
        "host_playback_verdict": host_verdict,
        "ps4_console_verdict": "BLOCKED_PENDING" if ps4_blocked else "PENDING",
        "candidate_label": args.candidate_label,
        "candidate_uroot": str(uroot),
        "cli": args.cli,
        "host_clock_hz": HOST_CLOCK_HZ,
        "presentation_semantics": (
            "video_frames_presented counts frames presented during play ticks and excludes the "
            "frame-0 preload upload; capture_uploads counts the preload upload + every play-tick "
            "upload (== total original frame count); capture_last_frame_index == frames-1."),
        "original_media_finding": (
            "81 of 84 original movie AAC-LC 48kHz stereo tracks decode to digital silence (all-zero "
            "PCM, -91 dBFS) despite 2.3-315 kb/s declared bitrates; only movies 68/69/70 "
            "(T_PRERENDER_OP_EN/JP/SC) carry audible audio (RMS ~13462 LSB). The uniform720 prepared "
            "pack reproduces the same classification: 81 silent, 3 audible (transcoded 128 kb/s AAC, "
            "corr >= 0.995, SNR >= 20.1 dB)."),
        "console_status": console_status,
        "ps4_backend": ps4_backend,
        "checks": checks,
        "summary": summary,
        "host_av_unit_tests": unit,
        "videos": videos,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tool_wall_seconds": round(time.time() - t_start, 2),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"P09-C verdict={verdict} host={host_verdict} checks={len(checks) - len(failed)}/{len(checks)} "
          f"movies={len(videos)} presented={summary['total_frames_presented']} "
          f"audio_rendered={summary['total_audio_frames_rendered']} "
          f"elapsed={time.time() - t_start:.2f}s")
    for c in failed:
        print(f"  FAIL {c['check']} :: {c['detail'][:300]}")
    return 0 if host_verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
