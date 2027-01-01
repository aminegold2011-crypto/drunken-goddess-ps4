#!/usr/bin/env python3
"""par09 P09-E: sampled/all-frame visual comparison original vs prepared movies.

For every one of the 85 movies:
  * decodes the original (scaled + padded with the exact uniform720 recipe:
    scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,
    pad=1280:720:(ow-iw)/2:(oh-ih)/2:black) and the shipped prepared payload
    (canonical PKG /app0/movies/movie_XX.mp4) and runs FFmpeg's ssim and psnr
    filters over every aligned frame;
  * runs blackdetect (d=0.04, pic_th=0.98, pix_th=0.10) on both sides to flag
    black frames/segments and compare them;
  * reports per-frame metrics for up to 5 sampled quantile frames per movie
    (0%, 25%, 50%, 75%, 100% of the aligned range; a 2-frame movie contributes
    its 2 frames only) plus full per-movie aggregate stats, worst frames above
    the mismatch thresholds, and concrete mismatch lists.

All-frame SSIM/PSNR is a strict superset of the sampled-frame requirement.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

FFMPEG_DEFAULT = r"C:\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe"
ORIG_SCALE = ("scale=1280:720:force_original_aspect_ratio=decrease:"
              "force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2:black,"
              "format=yuv420p")
BLACKDETECT = "blackdetect=d=0.04:pic_th=0.98:pix_th=0.10"
SAMPLED_FRACTIONS = (0.0, 0.25, 0.5, 0.75, 1.0)

SSIM_RE = re.compile(r"n:(\d+)\s+Y:([0-9.]+)\s+U:([0-9.]+)\s+V:([0-9.]+)\s+All:([0-9.]+)\s+\(([-0-9.a-z]+)\)")
PSNR_RE = re.compile(r"n:(\d+)\s+mse_avg:([0-9.]+)\s+.*?psnr_avg:([0-9.]+|inf)")
BLACK_RE = re.compile(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)")


def parse_black(stderr: str) -> list[dict]:
    segs = []
    for m in BLACK_RE.finditer(stderr):
        segs.append({"start": round(float(m.group(1)), 3),
                     "end": round(float(m.group(2)), 3),
                     "duration": round(float(m.group(3)), 3)})
    return segs


def quantile(sorted_vals: list[float], q: float) -> float | None:
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def stats_dict(vals: list[float], ndigits: int) -> dict:
    if not vals:
        return {"min": None, "p05": None, "median": None, "mean": None, "max": None}
    s = sorted(vals)
    return {"min": round(s[0], ndigits),
            "p05": round(quantile(s, 0.05), ndigits),
            "median": round(quantile(s, 0.5), ndigits),
            "mean": round(sum(s) / len(s), ndigits),
            "max": round(s[-1], ndigits)}


def seg_matches(a: dict, b: dict, tolerance: float = 0.1) -> bool:
    """Black segments match if they overlap or their boundaries are within tolerance."""
    if max(a["start"], b["start"]) <= min(a["end"], b["end"]) + 1e-6:
        return True
    return abs(a["start"] - b["start"]) <= tolerance and abs(a["end"] - b["end"]) <= tolerance


def run_blackdetect(ffmpeg: str, path: str, vf: str) -> tuple[int, list[dict], str]:
    cmd = [ffmpeg, "-hide_banner", "-nostdin", "-v", "info", "-i", path,
           "-an", "-vf", vf, "-f", "null", "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    return proc.returncode, parse_black(proc.stderr), proc.stderr[-300:]


def run_one(t):
    (idx, orig_path, prep_path, ffmpeg, log_dir, nb_orig, nb_prep, filename,
     orig_fps) = t
    log_dir = Path(log_dir)
    ssim_name = f"ssim_{idx:02d}.log"
    psnr_name = f"psnr_{idx:02d}.log"
    ssim_path = log_dir / ssim_name
    psnr_path = log_dir / psnr_name
    for p in (ssim_path, psnr_path):
        if p.exists():
            p.unlink()
    graph = (
        f"[0:v]{ORIG_SCALE},split[a1][a2];"
        f"[1:v]format=yuv420p,split[b1][b2];"
        f"[a1][b1]ssim=stats_file={ssim_name}[o1];"
        f"[a2][b2]psnr=stats_file={psnr_name}[o2]"
    )
    t0 = time.time()
    cmd = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", orig_path,
           "-i", prep_path, "-lavfi", graph, "-map", "[o1]", "-map", "[o2]",
           "-f", "null", "-"]
    proc = subprocess.run(cmd, cwd=str(log_dir), capture_output=True, text=True, timeout=1800)
    wall_cmp = time.time() - t0
    rec: dict = {"index": idx, "filename": filename, "ffmpeg_rc": proc.returncode,
                 "ffmpeg_stderr_tail": proc.stderr[-300:], "wall_compare_s": round(wall_cmp, 2),
                 "orig_expected_frames": nb_orig, "prepared_expected_frames": nb_prep}
    if proc.returncode != 0 or not ssim_path.exists() or not psnr_path.exists():
        rec["error"] = "ffmpeg ssim/psnr failed"
        return rec

    ssim_lines = ssim_path.read_text(encoding="utf-8", errors="replace").splitlines()
    psnr_lines = psnr_path.read_text(encoding="utf-8", errors="replace").splitlines()
    ssim: dict[int, dict] = {}
    for line in ssim_lines:
        m = SSIM_RE.search(line)
        if m:
            db_txt = m.group(6)
            all_db = None if db_txt in ("inf", "-inf", "nan") else float(db_txt)
            ssim[int(m.group(1))] = {
                "y": float(m.group(2)), "u": float(m.group(3)), "v": float(m.group(4)),
                "all": float(m.group(5)), "all_db": all_db,
                "identical_inf": db_txt == "inf"}
    psnr: dict[int, float] = {}
    for line in psnr_lines:
        m = PSNR_RE.search(line)
        if m:
            psnr[int(m.group(1))] = float("inf") if m.group(3) == "inf" else float(m.group(3))
    rec["ssim_lines"] = len(ssim_lines)
    rec["psnr_lines"] = len(psnr_lines)
    ns = sorted(set(ssim) & set(psnr))
    max_n = max([0] + list(ssim) + list(psnr))
    rec["compared_frames"] = len(ns)
    rec["missing_frame_numbers"] = [n for n in range(1, max_n + 1) if n not in ssim or n not in psnr]
    fps = float(orig_fps.split("/")[0]) / float(orig_fps.split("/")[1]) if "/" in orig_fps else float(orig_fps)
    rec["original_fps"] = orig_fps

    ssim_vals = [ssim[n]["all"] for n in ns]
    inf_psnr_frames = [n - 1 for n in ns if math.isinf(psnr[n])]
    finite_psnr = [psnr[n] for n in ns if math.isfinite(psnr[n])]
    rec["ssim_all"] = stats_dict(ssim_vals, 5)
    rec["psnr_avg_db"] = stats_dict(finite_psnr, 3)
    rec["psnr_avg_db_inf_frames"] = len(inf_psnr_frames)
    rec["pixel_identical_frames"] = sorted(n - 1 for n in ns if ssim[n]["identical_inf"])
    rec["pixel_identical_frame_count"] = len(rec["pixel_identical_frames"])

    if ns:
        worst_n = min(ns, key=lambda n: (ssim[n]["all"], n))
        rec["worst_ssim_frame_index"] = worst_n - 1
        rec["worst_ssim"] = round(ssim[worst_n]["all"], 5)
        finite_ns = [n for n in ns if math.isfinite(psnr[n])]
        if finite_ns:
            worst_p = min(finite_ns, key=lambda n: (psnr[n], n))
            rec["worst_psnr_frame_index"] = worst_p - 1
            rec["worst_psnr_db"] = round(psnr[worst_p], 3)
        else:
            rec["worst_psnr_frame_index"] = None
            rec["worst_psnr_db"] = None
    else:
        rec["worst_ssim_frame_index"] = None
        rec["worst_ssim"] = None
        rec["worst_psnr_frame_index"] = None
        rec["worst_psnr_db"] = None

    rec["frames_below_ssim_0.98"] = sum(1 for v in ssim_vals if v < 0.98)
    rec["frames_below_ssim_0.95"] = sum(1 for v in ssim_vals if v < 0.95)
    rec["frames_below_psnr_35"] = sum(1 for v in finite_psnr if v < 35.0)
    rec["frames_below_psnr_30"] = sum(1 for v in finite_psnr if v < 30.0)
    rec["pixel_identical_frames_excluded_from_psnr_stats"] = len(inf_psnr_frames)

    worst_frames = []
    for n in sorted(ns, key=lambda n: (ssim[n]["all"], n))[:3]:
        pv = psnr[n]
        worst_frames.append({
            "frame_index": n - 1, "time_s": round((n - 1) / fps, 4),
            "ssim_all": round(ssim[n]["all"], 5),
            "psnr_avg_db": (None if math.isinf(pv) else round(pv, 3)),
            "psnr_inf": bool(math.isinf(pv))})
    rec["worst_frames"] = worst_frames

    sampled = []
    if ns:
        nframes = len(ns)
        sample_idx = sorted({int(round((nframes - 1) * q)) for q in SAMPLED_FRACTIONS})
        for i in sample_idx:
            n = i + 1
            if n in ssim and n in psnr:
                pv = psnr[n]
                sampled.append({
                    "frame_index": i, "frame_n": n, "time_s": round(i / fps, 4),
                    "ssim_all": round(ssim[n]["all"], 5),
                    "ssim_y": round(ssim[n]["y"], 5),
                    "psnr_avg_db": (None if math.isinf(pv) else round(pv, 3)),
                    "psnr_inf": bool(math.isinf(pv))})
    rec["sampled_frames"] = sampled

    # Black-frame detection on both sides (original scaled/padded with the exact recipe).
    tb = time.time()
    prep_rc, prep_segs, _ = run_blackdetect(ffmpeg, prep_path, BLACKDETECT)
    orig_rc, orig_segs, _ = run_blackdetect(
        ffmpeg, orig_path, ORIG_SCALE + "," + BLACKDETECT)
    rec["blackdetect"] = {
        "prepared_rc": prep_rc, "original_rc": orig_rc,
        "prepared_segments": prep_segs, "original_segments": orig_segs,
        "prepared_black_seconds": round(sum(s["duration"] for s in prep_segs), 3),
        "original_black_seconds": round(sum(s["duration"] for s in orig_segs), 3),
        "wall_blackdetect_s": round(time.time() - tb, 2)}
    rec["black_mismatches"] = {
        "prepared_black_not_in_original": [s for s in prep_segs
                                           if not any(seg_matches(s, o) for o in orig_segs)],
        "original_black_not_in_prepared": [s for s in orig_segs
                                           if not any(seg_matches(s, p) for p in prep_segs)]}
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
    ap.add_argument("--ffmpeg", default=FFMPEG_DEFAULT)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--log-dir", default=r"C:\dgps4-a4\work\par09\frames_logs")
    ap.add_argument("--out", default="reports/evidence/par09/par09_row_e.json")
    ap.add_argument("--min-ssim", type=float, default=0.80)
    ap.add_argument("--min-psnr", type=float, default=20.0)
    ap.add_argument("--median-ssim", type=float, default=0.94)
    ap.add_argument("--median-psnr", type=float, default=35.0)
    ap.add_argument("--indices", default="")
    args = ap.parse_args(argv)
    t_start = time.time()

    repo = Path(args.repo)
    orig = json.loads((repo / "analysis" / "video" / "extracted_manifest.json")
                      .read_text(encoding="utf-8"))
    uroot = Path(args.candidate_uroot)
    cand = json.loads((uroot / "movies" / "prepared_movies_manifest.json")
                      .read_text(encoding="utf-8"))
    orig_by_idx = {v["index"]: v for v in orig["videos"]}
    log_dir = Path(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    wanted = None
    if args.indices.strip():
        wanted = {int(x) for x in args.indices.split(",") if x.strip()}

    tasks = []
    for v in sorted(cand["videos"], key=lambda x: x["index"]):
        idx = v["index"]
        if wanted is not None and idx not in wanted:
            continue
        ov = orig_by_idx[idx]
        nb_orig = int(ov["probe"]["video"][0]["nb_frames"])
        nb_prep = int(v["output"]["nb_frames"])
        orig_fps = ov["probe"]["video"][0].get("r_frame_rate", "24/1")
        tasks.append((idx, ov["extracted_path"], str(uroot / v["output_relpath"]),
                      args.ffmpeg, str(log_dir), nb_orig, nb_prep, v["filename"], orig_fps))

    videos: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(run_one, t): t[0] for t in tasks}
        for fut in concurrent.futures.as_completed(futs):
            rec = fut.result()
            videos.append(rec)
            if "error" in rec:
                print(f"[{rec['index']}] ERROR {rec['error']} rc={rec.get('ffmpeg_rc')}", flush=True)
            else:
                bd = rec["blackdetect"]
                print(f"[{rec['index']}] rc={rec['ffmpeg_rc']} frames={rec['compared_frames']}/"
                      f"{rec['orig_expected_frames']}/{rec['prepared_expected_frames']} "
                      f"ssim_min={rec['worst_ssim']} median={rec['ssim_all']['median']} "
                      f"psnr_med={rec['psnr_avg_db']['median']} "
                      f"black_segs={len(bd['prepared_segments'])}/{len(bd['original_segments'])}",
                      flush=True)
    videos.sort(key=lambda r: r["index"])
    ok_recs = [v for v in videos if "error" not in v and v.get("compared_frames", 0) > 0]
    checks: list[dict] = []

    check(checks, "frames.all_ffmpeg_compare_rc0", len(ok_recs) == len(videos),
          f"bad={[(v['index'], v.get('error'), v.get('ffmpeg_rc'), v.get('ffmpeg_stderr_tail')) for v in videos if 'error' in v or v.get('compared_frames', 0) <= 0][:5]}")

    count_bad = []
    for v in videos:
        if "error" in v:
            count_bad.append((v["index"], "error"))
            continue
        if not (v["compared_frames"] == v["orig_expected_frames"] == v["prepared_expected_frames"]
                and not v["missing_frame_numbers"]):
            count_bad.append((v["index"], v["compared_frames"], v["orig_expected_frames"],
                              v["prepared_expected_frames"], len(v["missing_frame_numbers"])))
    check(checks, "frames.compared_frame_count_equals_original_and_prepared_all", not count_bad,
          f"bad={count_bad[:8]} total_compared={sum(v.get('compared_frames', 0) for v in videos)}")

    # Concrete per-frame mismatch scan from the full stats logs (not just movie aggregates).
    low_ssim: list[dict] = []
    low_psnr: list[dict] = []
    for v in ok_recs:
        idx = v["index"]
        ssim_path = log_dir / f"ssim_{idx:02d}.log"
        psnr_path = log_dir / f"psnr_{idx:02d}.log"
        for line in ssim_path.read_text(encoding="utf-8", errors="replace").splitlines():
            m = SSIM_RE.search(line)
            if m and float(m.group(5)) < args.min_ssim:
                low_ssim.append({"index": idx, "frame_index": int(m.group(1)) - 1,
                                 "ssim_all": float(m.group(5))})
        for line in psnr_path.read_text(encoding="utf-8", errors="replace").splitlines():
            m = PSNR_RE.search(line)
            if m and m.group(3) != "inf" and float(m.group(3)) < args.min_psnr:
                low_psnr.append({"index": idx, "frame_index": int(m.group(1)) - 1,
                                 "psnr_avg_db": float(m.group(3))})

    ssim_mins = [(v["worst_ssim"], v["index"]) for v in ok_recs if v.get("worst_ssim") is not None]
    psnr_mins = [(v["worst_psnr_db"], v["index"]) for v in ok_recs if v.get("worst_psnr_db") is not None]
    check(checks, f"frames.per_frame_ssim_all_min_ge_{args.min_ssim}", not low_ssim,
          f"movies_below={sorted({x['index'] for x in low_ssim})[:8]} overall_min={min(ssim_mins)[0]:.5f} "
          f"overall_min_at_index={min(ssim_mins)[1]} frames_below={len(low_ssim)}")
    ssim_meds = [v["ssim_all"]["median"] for v in ok_recs if v["ssim_all"]["median"] is not None]
    ss_med_bad = [(v["index"], v["ssim_all"]["median"]) for v in ok_recs
                  if v["ssim_all"]["median"] is not None and v["ssim_all"]["median"] < args.median_ssim]
    check(checks, f"frames.per_movie_ssim_all_median_ge_{args.median_ssim}",
          len(ssim_meds) == len(ok_recs) and not ss_med_bad,
          f"min_of_medians={min(ssim_meds):.5f} bad={ss_med_bad[:8]}")
    check(checks, f"frames.per_frame_psnr_avg_min_ge_{args.min_psnr}db", not low_psnr,
          f"movies_below={sorted({x['index'] for x in low_psnr})[:8]} overall_min={min(psnr_mins)[0]:.3f}dB "
          f"overall_min_at_index={min(psnr_mins)[1]} frames_below={len(low_psnr)}")
    psnr_meds = [v["psnr_avg_db"]["median"] for v in ok_recs if v["psnr_avg_db"]["median"] is not None]
    ps_med_bad = [(v["index"], v["psnr_avg_db"]["median"]) for v in ok_recs
                  if v["psnr_avg_db"]["median"] is not None and v["psnr_avg_db"]["median"] < args.median_psnr]
    check(checks, f"frames.per_movie_psnr_avg_median_ge_{args.median_psnr}db",
          len(psnr_meds) == len(ok_recs) and not ps_med_bad,
          f"min_of_medians={min(psnr_meds):.3f}dB bad={ps_med_bad[:8]}")

    sampled = []
    sample_bad = []
    short_movies = []
    for v in ok_recs:
        n = v["compared_frames"]
        exp_idx = sorted({int(round((n - 1) * q)) for q in SAMPLED_FRACTIONS}) if n > 0 else []
        got_idx = [s["frame_index"] for s in v["sampled_frames"]]
        if len(exp_idx) < 5:
            short_movies.append((v["index"], n, len(got_idx)))
        if got_idx != exp_idx:
            sample_bad.append((v["index"], got_idx, exp_idx))
        sampled.extend((v["index"], s) for s in v["sampled_frames"])
    check(checks, "frames.sampled_frames_present_5_per_movie",
          len(sampled) > 0 and not sample_bad,
          f"sampled={len(sampled)} movies={len(ok_recs)} "
          f"expected_total={sum(min(5, v['compared_frames']) for v in ok_recs)} "
          f"short_movies_with_all_frames_sampled={short_movies} bad={sample_bad[:5]}")
    sampled_bad = []
    for idx, s in sampled:
        if s["ssim_all"] < args.min_ssim:
            sampled_bad.append((idx, s["frame_index"], "ssim", s["ssim_all"]))
        if s["psnr_avg_db"] is not None and s["psnr_avg_db"] < args.min_psnr:
            sampled_bad.append((idx, s["frame_index"], "psnr", s["psnr_avg_db"]))
    check(checks, "frames.sampled_frames_all_above_mismatch_thresholds", not sampled_bad,
          f"bad={sampled_bad[:8]} sampled_ssim_min={min(s['ssim_all'] for _, s in sampled):.5f} "
          f"sampled_psnr_min_db={min(s['psnr_avg_db'] for _, s in sampled if s['psnr_avg_db'] is not None):.3f}")

    prep_black_bad = []
    orig_black_bad = []
    black_segments_summary: dict[str, list[dict]] = {}
    movies_with_black = set()
    for v in ok_recs:
        bd = v["blackdetect"]
        bm = v["black_mismatches"]
        for seg in bm["prepared_black_not_in_original"]:
            prep_black_bad.append((v["index"], seg))
        for seg in bm["original_black_not_in_prepared"]:
            orig_black_bad.append((v["index"], seg))
        if bd["prepared_segments"] or bd["original_segments"]:
            movies_with_black.add(v["index"])
            black_segments_summary[str(v["index"])] = bd["prepared_segments"]
    check(checks, "frames.black_frames_no_unexpected_prepared_black", not prep_black_bad,
          f"bad={prep_black_bad[:8]}")
    check(checks, "frames.black_frames_original_black_segments_preserved", not orig_black_bad,
          f"bad={orig_black_bad[:8]}")

    failed = [c for c in checks if not c["ok"]]
    verdict = "PASS" if not failed else "MISMATCH"
    ssim_medians = sorted(ssim_meds)
    psnr_medians = sorted(psnr_meds)
    summary = {
        "total": len(checks), "passed": len(checks) - len(failed), "failed": len(failed),
        "failed_checks": [c["check"] for c in failed],
        "movies_compared": len(ok_recs),
        "total_frames_compared": sum(v["compared_frames"] for v in ok_recs),
        "ssim_all_min_overall": min(ssim_mins)[0],
        "ssim_all_min_overall_index": min(ssim_mins)[1],
        "ssim_all_median_of_movie_medians": round(quantile(ssim_medians, 0.5), 5),
        "psnr_avg_min_overall_db": min(psnr_mins)[0],
        "psnr_avg_min_overall_index": min(psnr_mins)[1],
        "psnr_avg_median_of_movie_medians_db": round(quantile(psnr_medians, 0.5), 3),
        "sampled_frames_total": len(sampled),
        "pixel_identical_frames_total": sum(v.get("pixel_identical_frame_count", 0) for v in ok_recs),
        "pixel_identical_frames_by_movie": {str(v["index"]): v["pixel_identical_frame_count"]
                                             for v in ok_recs if v.get("pixel_identical_frame_count")},
        "sampled_frames_ssim_min": min(s["ssim_all"] for _, s in sampled),
        "sampled_frames_psnr_min_db": min(s["psnr_avg_db"] for _, s in sampled
                                          if s["psnr_avg_db"] is not None),
        "movies_with_black_segments": sorted(movies_with_black),
        "black_seconds_prepared_total": round(sum(v["blackdetect"]["prepared_black_seconds"] for v in ok_recs), 3),
        "black_seconds_original_total": round(sum(v["blackdetect"]["original_black_seconds"] for v in ok_recs), 3),
        "black_segments": black_segments_summary,
        "mismatch_list": {
            "low_ssim_frames": low_ssim[:100],
            "low_psnr_frames": low_psnr[:100],
            "low_ssim_frames_count": len(low_ssim),
            "low_psnr_frames_count": len(low_psnr),
            "prepared_black_not_original": prep_black_bad,
            "original_black_not_prepared": orig_black_bad,
        },
        "wall_seconds_elapsed": round(time.time() - t_start, 2),
    }
    out = {
        "row": "P09-E",
        "title": "Sampled (5 frames/movie) + all-frame SSIM/PSNR and blackdetect comparison: original scaled/padded vs shipped prepared payloads",
        "verdict": verdict,
        "candidate_label": args.candidate_label,
        "original_scale_pad_filter": ORIG_SCALE,
        "prepared_decode_filter": "format=yuv420p (payload decoded as-is)",
        "metrics": "FFmpeg ssim filter (All/Y/U/V) and psnr filter (mse_avg, psnr_avg); all frames aligned 1:1 by frame number (same fps/nb_frames)",
        "sampling_policy": "up to 5 unique sampled quantile frames per movie (0%, 25%, 50%, 75%, 100% of the aligned range; a 2-frame movie has only 2 unique frames); full all-frame metrics also computed",
        "blackdetect": BLACKDETECT,
        "thresholds": {
            "min_ssim_all_any_frame": args.min_ssim,
            "min_psnr_avg_db_any_frame": args.min_psnr,
            "median_ssim_all_per_movie": args.median_ssim,
            "median_psnr_avg_db_per_movie": args.median_psnr},
        "checks": checks,
        "summary": summary,
        "videos": videos,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"P09-E verdict={verdict} checks={len(checks) - len(failed)}/{len(checks)} "
          f"movies={len(ok_recs)} frames={summary['total_frames_compared']} "
          f"ssim_min={summary['ssim_all_min_overall']:.5f} "
          f"psnr_min={summary['psnr_avg_min_overall_db']:.3f} "
          f"elapsed={time.time() - t_start:.2f}s")
    for c in failed:
        print(f"  FAIL {c['check']} :: {c['detail'][:300]}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
