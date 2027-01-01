#!/usr/bin/env python3
"""fix05 helper parity driver (agent-24): original-vs-port movie playback.

Compares every original movie from the shipping UE5 pak against the port's
real playback path on the host:

  * video: runtime::VideoService + VideoPlayer + Ps4Decode backend +
    createPs4OpenH264DecodeHook (OpenH264) driven by update(1/fps), produced
    by tools/video/fix05_agent24_movie_playback_probe.cpp in two output
    formats:
      - yuv420p: every decoded frame's tight Y|U|V SHA-256 vs FFmpeg 9.1
        rawvideo yuv420p decode (per-frame decoder parity on all frames);
      - rgba8 (production default): every uploaded frame's RGBA SHA-256 vs an
        independent NumPy re-implementation of the port's BT.709 limited-range
        fixed-point YUV->RGBA converter applied to the FFmpeg YUV reference
        at sampled frames (0, mid, last).
  * audio: Mp4Demuxer -> Mp4MovieAudioPcmSource (FDK-AAC) ->
    MovieAudioGrainFeeder (256-frame grains) -> Ps4AudioOutClock vs FFmpeg
    s16le 48 kHz stereo decode: frame counts, SHA-256, silence bit-exactness
    and <=4 LSB sample tolerance for the non-silent tracks.

The originals are never committed; pass --originals / --work pointing at the
extracted originals and the probe output directory.
"""
import argparse
import hashlib
import json
import pathlib
import struct
import subprocess
import sys

try:
    import numpy as np
except Exception as exc:  # pragma: no cover
    np = None
    NUMPY_ERROR = str(exc)
else:
    NUMPY_ERROR = ""


def run(cmd, timeout=1800):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout)


def probe_json(ffprobe, path):
    res = run([str(ffprobe), "-v", "error", "-print_format", "json",
               "-show_streams", "-show_format", str(path)])
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {path}: {res.stderr.decode(errors='replace')}")
    return json.loads(res.stdout.decode("utf-8", errors="replace"))


def parse_ratio(text):
    if not text or text in ("0/0", "N/A"):
        return None
    if "/" in text:
        n, d = text.split("/", 1)
        return float(n) / float(d) if float(d) != 0 else None
    return float(text)


def yuv_to_rgba_ref(yuv, w, h):
    """Bit-exact NumPy port of dg::video::videoFrameToRgba8 (BT.709 limited).

    Coefficients from src/video/video_convert.cpp kBt709Limited:
      cy=76309 rv=117504 gu=-13975 gv=-34925 bu=138423 yOffset=16
      r = roundShift16(cy*max(y-16,0) + rv*(v-128))
      g = roundShift16(cy*max(y-16,0) + gu*(u-128) + gv*(v-128))
      b = roundShift16(cy*max(y-16,0) + bu*(u-128))
      roundShift16(x) = x>=0 ? (x+32768)>>16 : -(((-x)+32768)>>16)
      alpha = 255
    """
    csize = (w // 2) * (h // 2)
    y = np.frombuffer(yuv[: w * h], dtype=np.uint8).astype(np.int32).reshape(h, w)
    u = np.frombuffer(yuv[w * h: w * h + csize], dtype=np.uint8).astype(np.int32).reshape(h // 2, w // 2)
    v = np.frombuffer(yuv[w * h + csize:], dtype=np.uint8).astype(np.int32).reshape(h // 2, w // 2)
    ys = y - 16
    np.maximum(ys, 0, out=ys)
    ys = ys * 76309
    U = np.repeat(np.repeat(u, 2, axis=0), 2, axis=1) - 128
    V = np.repeat(np.repeat(v, 2, axis=0), 2, axis=1) - 128

    def rs16(val):
        return np.where(val >= 0, (val + 32768) >> 16, -(((-val) + 32768) >> 16))

    r = np.clip(rs16(ys + 117504 * V), 0, 255).astype(np.uint8)
    g = np.clip(rs16(ys - 13975 * U - 34925 * V), 0, 255).astype(np.uint8)
    b = np.clip(rs16(ys + 138423 * U), 0, 255).astype(np.uint8)
    rgba = np.empty((h, w, 4), dtype=np.uint8)
    rgba[..., 0] = r
    rgba[..., 1] = g
    rgba[..., 2] = b
    rgba[..., 3] = 255
    return rgba


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pcm_stats(raw):
    frames = len(raw) // 4
    samples = np.frombuffer(raw[: frames * 4], dtype="<i2")
    peak = int(np.max(np.abs(samples.astype(np.int32)))) if samples.size else 0
    nonzero = int(np.count_nonzero(samples))
    return frames, sha256_bytes(raw[: frames * 4]), peak, nonzero


def parse_dump_compare(port_raw, ref_raw):
    a = np.frombuffer(port_raw, dtype=np.uint8).astype(np.int32)
    b = np.frombuffer(ref_raw, dtype=np.uint8).astype(np.int32)
    if a.size != b.size:
        return {"comparable": False, "port_bytes": int(a.size), "ref_bytes": int(b.size)}
    diff = np.abs(a - b)
    n = int(a.size)
    max_abs = int(diff.max()) if n else 0
    mean_abs = float(diff.mean()) if n else 0.0
    mse = float(np.mean((a - b).astype(np.float64) ** 2)) if n else 0.0
    psnr = "inf" if mse == 0 else round(float(10.0 * np.log10(255.0 * 255.0 / mse)), 3)
    return {
        "comparable": True,
        "bytes": n,
        "differing_bytes": int(np.count_nonzero(diff)),
        "max_abs": max_abs,
        "mean_abs": round(mean_abs, 6),
        "psnr_db": psnr,
        "identical": max_abs == 0,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--movies-tsv", required=True)
    ap.add_argument("--originals", required=True)
    ap.add_argument("--work", required=True,
                    help="directory with raw probe JSONs (probe_rgba.json, probe_yuv.json, probe_audio.json)")
    ap.add_argument("--ffmpeg", required=True)
    ap.add_argument("--ffprobe", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--movies", default="all")
    ap.add_argument("--max-mismatch-dumps", type=int, default=24)
    args = ap.parse_args()

    if np is None:
        print(f"numpy required: {NUMPY_ERROR}", file=sys.stderr)
        return 2

    work = pathlib.Path(args.work)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    originals = pathlib.Path(args.originals)
    manifest = json.loads(pathlib.Path(args.manifest).read_text(encoding="utf-8"))
    rows = []
    for line in pathlib.Path(args.movies_tsv).read_text(encoding="ascii").splitlines():
        if not line.strip():
            continue
        idx, fname, rel, has_audio = line.split("\t")
        rows.append({"index": int(idx), "filename": fname, "source_relpath": rel,
                     "manifest_has_audio": has_audio == "1"})
    if args.movies and args.movies != "all":
        wanted = {int(x) for x in args.movies.split(",") if x.strip()}
        rows = [r for r in rows if r["index"] in wanted]
    manifest_by_index = {v["index"]: v for v in manifest["videos"]}

    rgba_port = json.loads((work / "probe_rgba.json").read_text(encoding="utf-8"))["movies"]
    yuv_port = json.loads((work / "probe_yuv.json").read_text(encoding="utf-8"))["movies"]
    audio_port = json.loads((work / "probe_audio.json").read_text(encoding="utf-8"))["movies"]

    ffmpeg_ver_res = run([str(args.ffmpeg), "-version"])
    ffmpeg_version = (ffmpeg_ver_res.stdout.decode(errors="replace").splitlines() or ["?"])[0]

    movie_reports = []
    checks_total = 0
    checks_failed = 0
    issues = []
    totals = {
        "movies": 0, "movies_ok": 0,
        "port_rgba_uploads": 0, "port_yuv_frames": 0, "ref_yuv_frames": 0,
        "yuv_exact_frames": 0, "yuv_mismatch_frames": 0,
        "yuv_rounding_tolerated_frames": 0,
        "rgba_sampled_frames": 0, "rgba_sampled_exact": 0,
        "audio_tracks": 0, "audio_silent_exact": 0, "audio_nonsilent": 0,
        "audio_absent": 0,
        "audio_frames_port": 0, "audio_frames_ref": 0,
        "prepared_input_sha_matches": 0, "prepared_transcoded": 0,
    }
    mismatch_dumps = 0

    def check(cond, name, detail=None):
        nonlocal checks_total, checks_failed
        checks_total += 1
        if not cond:
            checks_failed += 1
            issues.append({"check": name, "detail": detail})
        return bool(cond)

    for row in rows:
        idx = row["index"]
        filename = row["filename"]
        path = originals / row["source_relpath"]
        rp = rgba_port[str(idx)]
        yp = yuv_port[str(idx)]
        ap = audio_port[str(idx)]
        man = manifest_by_index[idx]
        mi = man["input"]
        mp = man["output"]
        issues_before = len(issues)
        meta = probe_json(args.ffprobe, path)
        vstreams = [s for s in meta["streams"] if s["codec_type"] == "video"]
        astreams = [s for s in meta["streams"] if s["codec_type"] == "audio"]
        vs = vstreams[0]
        w, h = int(vs["width"]), int(vs["height"])
        fps = parse_ratio(vs.get("avg_frame_rate"))
        nb_frames = int(vs.get("nb_frames") or 0)
        stream_duration = float(vs.get("duration") or meta["format"].get("duration") or 0.0)
        has_audio = len(astreams) > 0

        # ---- container / geometry / timeline facts ----
        check(rp["ok"] and yp["ok"],
              f"{idx}:{filename}: VideoService playback ok (rgba+yuv)",
              {"rgba_ok": rp["ok"], "yuv_ok": yp["ok"],
               "rgba_err": [rp.get("preload_error"), rp.get("play_error")],
               "yuv_err": [yp.get("preload_error"), yp.get("play_error")]})
        check(rp["width"] == w and rp["height"] == h and
              yp["width"] == w and yp["height"] == h,
              f"{idx}:{filename}: port dims == ffprobe dims",
              {"port_rgba": [rp["width"], rp["height"]], "port_yuv": [yp["width"], yp["height"]],
               "ffprobe": [w, h]})
        check(fps is not None and abs(rp["fps"] - fps) < 1e-6 and abs(yp["fps"] - fps) < 1e-6,
              f"{idx}:{filename}: port fps == ffprobe fps", {"port": rp["fps"], "ffprobe": fps})
        check(rp["frame_count"] == nb_frames and yp["frame_count"] == nb_frames,
              f"{idx}:{filename}: port frame_count == ffprobe nb_frames",
              {"port": rp["frame_count"], "ffprobe": nb_frames})
        # The probe stages the ORIGINAL movies, so port geometry/frame facts must
        # match the manifest's input (original) facts. The prepared derivative
        # may differ in resolution (66 originals are transcoded 2560x1440 ->
        # 1280x720 for the PS4 hardware decoder) but must preserve the timeline.
        orig_sha = sha256_file(path)
        if orig_sha == mi["sha256"]:
            totals["prepared_input_sha_matches"] += 1
        check(orig_sha == mi["sha256"],
              f"{idx}:{filename}: staged original sha256 == manifest input sha256",
              {"staged": orig_sha, "manifest": mi["sha256"]})
        mi_fps = parse_ratio(mi.get("fps"))
        check(rp["frame_count"] == mi["nb_frames"] and rp["width"] == mi["width"] and
              rp["height"] == mi["height"] and mi_fps is not None and
              abs(rp["fps"] - mi_fps) < 1e-6 and yp["frame_count"] == mi["nb_frames"] and
              yp["width"] == mi["width"] and yp["height"] == mi["height"],
              f"{idx}:{filename}: port facts == original manifest input facts",
              {"port": [rp["width"], rp["height"], rp["frame_count"], rp["fps"]],
               "manifest_input": [mi["width"], mi["height"], mi["nb_frames"], mi["fps"]]})
        check(mp["nb_frames"] == mi["nb_frames"] and mp["fps"] == mi["fps"],
              f"{idx}:{filename}: prepared derivative timeline == original timeline",
              {"input": [mi["nb_frames"], mi["fps"]], "output": [mp["nb_frames"], mp["fps"]],
               "action": man.get("action")})
        if (mp["width"], mp["height"]) != (mi["width"], mi["height"]):
            totals["prepared_transcoded"] += 1
        dur_ok = fps is not None and abs(rp["duration_seconds"] - stream_duration) <= 1.5 / fps
        check(dur_ok, f"{idx}:{filename}: port duration == ffprobe stream duration (<=1 frame)",
              {"port": rp["duration_seconds"], "ffprobe": stream_duration})
        check(rp["uploads"] == nb_frames and yp["uploads"] == nb_frames and
              rp["uploads_match_frame_count"] and yp["uploads_match_frame_count"] and
              rp["sequence_ok"] and rp["format_ok"] and yp["sequence_ok"] and yp["format_ok"] and
              rp["uploader_errors"] == 0 and yp["uploader_errors"] == 0 and
              rp["decode_failures"] == 0 and rp["upload_failures"] == 0 and
              yp["decode_failures"] == 0 and yp["upload_failures"] == 0 and
              rp["ended"] and yp["ended"],
              f"{idx}:{filename}: full presentation sequence 0..N-1 uploaded once",
              {"rgba": {k: rp.get(k) for k in ("uploads", "sequence_ok", "format_ok", "uploader_errors",
                                               "decode_failures", "upload_failures", "ended")},
               "yuv": {k: yp.get(k) for k in ("uploads", "sequence_ok", "format_ok", "uploader_errors",
                                              "decode_failures", "upload_failures", "ended")}})
        check(rp["has_audio_manifest"] == bool(mp["has_audio"]) and rp["has_audio_manifest"] == has_audio,
              f"{idx}:{filename}: manifest has_audio == ffprobe audio presence",
              {"port": rp["has_audio_manifest"], "manifest": mp["has_audio"], "ffprobe": has_audio})

        # ---- FFmpeg reference decode: YUV hash every frame + RGBA at samples ----
        sample_indices = sorted({0, nb_frames // 2, nb_frames - 1})
        frame_size = w * h * 3 // 2
        yuv_hashes_port = yp["frame_hashes"]
        rgba_hashes_port = rp["frame_hashes"]
        proc = subprocess.Popen(
            [str(args.ffmpeg), "-v", "error", "-nostdin", "-i", str(path),
             "-map", "0:v:0", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        ref_frames = 0
        yuv_exact = 0
        yuv_mismatches = []
        mismatch_ref_bytes = {}
        rgba_samples = {}
        while True:
            frame = proc.stdout.read(frame_size)
            if not frame:
                break
            if len(frame) != frame_size:
                issues.append({"check": f"{idx}:{filename}: ffmpeg short read",
                               "detail": {"got": len(frame), "want": frame_size}})
                break
            if ref_frames < len(yuv_hashes_port):
                ref_hash = sha256_bytes(frame)
                if ref_hash == yuv_hashes_port[ref_frames]:
                    yuv_exact += 1
                else:
                    yuv_mismatches.append(ref_frames)
                    if len(mismatch_ref_bytes) < args.max_mismatch_dumps:
                        mismatch_ref_bytes[ref_frames] = frame
            if ref_frames in sample_indices and ref_frames < len(rgba_hashes_port):
                rgba = yuv_to_rgba_ref(frame, w, h)
                ref_rgba_hash = sha256_bytes(rgba.tobytes())
                port_hash = rgba_hashes_port[ref_frames]
                rgba_samples[str(ref_frames)] = {
                    "port_sha256": port_hash,
                    "ref_sha256": ref_rgba_hash,
                    "match": port_hash == ref_rgba_hash,
                }
            ref_frames += 1
        stderr_text = proc.stderr.read().decode(errors="replace")
        proc.wait()
        check(proc.returncode == 0, f"{idx}:{filename}: ffmpeg YUV reference decode rc=0",
              {"rc": proc.returncode, "stderr": stderr_text[:400]})
        check(ref_frames == nb_frames, f"{idx}:{filename}: ffmpeg decoded frames == nb_frames",
              {"ref_frames": ref_frames, "nb_frames": nb_frames})
        check(len(yuv_hashes_port) == ref_frames,
              f"{idx}:{filename}: port YUV frame list length == ffmpeg frames",
              {"port": len(yuv_hashes_port), "ref": ref_frames})
        check(len(rgba_hashes_port) == ref_frames,
              f"{idx}:{filename}: port RGBA frame list length == ffmpeg frames",
              {"port": len(rgba_hashes_port), "ref": ref_frames})
        # Quantify decoder mismatches by dumping the port frame through the hook.
        mismatch_details = []
        for frame_idx in yuv_mismatches:
            if frame_idx not in mismatch_ref_bytes or mismatch_dumps >= args.max_mismatch_dumps:
                break
            dump_path = work / f"dump_yuv_{idx}_{frame_idx}.bin"
            res = run([str(args.probe), "dump-frame", "--list", str(args.movies_tsv),
                       "--originals", str(originals), "--index", str(idx),
                       "--frame", str(frame_idx), "--format", "yuv420p",
                       "--out", str(dump_path)])
            mismatch_dumps += 1
            if res.returncode == 0 and dump_path.exists():
                st = parse_dump_compare(dump_path.read_bytes(), mismatch_ref_bytes[frame_idx])
                st["frame"] = frame_idx
                mismatch_details.append(st)
                dump_path.unlink(missing_ok=True)
            else:
                mismatch_details.append({"frame": frame_idx, "error": res.stderr.decode(errors="replace")[:200]})

        # OpenH264 and FFmpeg are independent H.264 implementations; a sparse
        # <=1 LSB rounding difference on a single byte is tolerated only when
        # every mismatching frame was dumped and quantified (max_abs <= 1 and
        # PSNR >= 80 dB). Any larger difference fails.
        rounding_tolerated = [
            d for d in mismatch_details
            if d.get("comparable") and d.get("max_abs") is not None and
            d["max_abs"] <= 1 and
            (d.get("psnr_db") == "inf" or
             (isinstance(d.get("psnr_db"), (int, float)) and d["psnr_db"] >= 80.0))
        ]
        yuv_parity_ok = (len(mismatch_details) == len(yuv_mismatches) and
                         len(rounding_tolerated) == len(yuv_mismatches))
        check(yuv_parity_ok,
              f"{idx}:{filename}: OpenH264 YUV420p == FFmpeg 9.1 (all frames bit-exact or <=1 LSB sparse rounding)",
              {"exact": yuv_exact, "total": len(yuv_hashes_port),
               "mismatch_indices": yuv_mismatches[:32],
               "mismatch_count": len(yuv_mismatches),
               "rounding_tolerated": len(rounding_tolerated),
               "details": mismatch_details[:4]})

        sampled_exact = 0
        for k, v in rgba_samples.items():
            ok = v["match"]
            sampled_exact += 1 if ok else 0
            check(ok, f"{idx}:{filename}: production RGBA frame {k} == FFmpeg YUV + port converter",
                  {"port_sha256": v["port_sha256"], "ref_sha256": v["ref_sha256"]})
        check(len(rgba_samples) == len(sample_indices),
              f"{idx}:{filename}: RGBA sampled frames present",
              {"sampled": sorted(int(k) for k in rgba_samples), "want": sample_indices})

        # ---- audio parity vs FFmpeg ----
        audio_entry = None
        if has_audio:
            totals["audio_tracks"] += 1
            check(ap["has_audio"] and ap["demux_ok"] and ap["source_open_ok"],
                  f"{idx}:{filename}: port audio track opened (Mp4Demuxer+FDK-AAC)",
                  {k: ap.get(k) for k in ("has_audio", "demux_ok", "source_open_ok", "source_open_error", "demux_error")})
            check(ap["ok"] and ap["feeder_hash_matches_direct"] and ap["feeder_frames_match_direct"],
                  f"{idx}:{filename}: feeder PCM == direct PCM (production grain path)",
                  {"feeder_hash_matches_direct": ap["feeder_hash_matches_direct"],
                   "feeder_frames_match_direct": ap["feeder_frames_match_direct"],
                   "feeder_error": ap["feeder_error"]})
            res = run([str(args.ffmpeg), "-v", "error", "-nostdin", "-i", str(path),
                       "-map", "0:a:0", "-f", "s16le", "-acodec", "pcm_s16le",
                       "-ac", "2", "-ar", "48000", "-"])
            check(res.returncode == 0, f"{idx}:{filename}: ffmpeg s16le reference decode rc=0",
                  {"rc": res.returncode, "stderr": res.stderr.decode(errors="replace")[:300]})
            audio_ref_frames, ref_sha, ref_peak, ref_nonzero = pcm_stats(res.stdout)
            totals["audio_frames_ref"] += audio_ref_frames
            totals["audio_frames_port"] += ap["direct_frames"]
            check(ap["direct_frames"] == audio_ref_frames and ap["feeder_frames"] == audio_ref_frames,
                  f"{idx}:{filename}: audio frame count port == ffmpeg",
                  {"port_direct": ap["direct_frames"], "port_feeder": ap["feeder_frames"],
                   "ffmpeg": audio_ref_frames, "presentation": ap["presentation_frames"]})
            check(ap["presentation_frames"] == audio_ref_frames,
                  f"{idx}:{filename}: presentation frames == ffmpeg frames",
                  {"presentation": ap["presentation_frames"], "ffmpeg": audio_ref_frames})
            pcm_exact = ap["direct_sha256"] == ref_sha
            max_abs = None
            mean_abs = None
            exact_pct = None
            snr_db = None
            port_pcm_file = work / "pcm" / f"{idx}.s16le"
            if pcm_exact:
                totals["audio_silent_exact"] += 1
                check(ap["direct_peak"] == ref_peak and ap["direct_nonzero_samples"] == ref_nonzero,
                      f"{idx}:{filename}: silent/exact track peak+nonzero == ffmpeg",
                      {"port_peak": ap["direct_peak"], "ref_peak": ref_peak})
            else:
                totals["audio_nonsilent"] += 1
                check(port_pcm_file.exists(),
                      f"{idx}:{filename}: non-silent port PCM dumped for sample diff", str(port_pcm_file))
                if port_pcm_file.exists():
                    port_raw = port_pcm_file.read_bytes()
                    p = np.frombuffer(port_raw, dtype="<i2").astype(np.int32)
                    r = np.frombuffer(res.stdout[: audio_ref_frames * 4], dtype="<i2").astype(np.int32)
                    if p.size == r.size and p.size > 0:
                        d = np.abs(p - r)
                        max_abs = int(d.max())
                        mean_abs = round(float(d.mean()), 4)
                        exact_pct = round(float(np.count_nonzero(d == 0)) * 100.0 / p.size, 4)
                        err_sq = float(np.sum((p - r).astype(np.float64) ** 2))
                        ref_sq = float(np.sum(r.astype(np.float64) ** 2))
                        snr_db = "inf" if err_sq == 0 else round(float(10.0 * np.log10(ref_sq / err_sq)), 3)
                        check(max_abs <= 4,
                              f"{idx}:{filename}: FDK-AAC vs FFmpeg PCM max abs diff <= 4 LSB",
                              {"max_abs": max_abs, "mean_abs": mean_abs, "snr_db": snr_db})
                        check(ap["direct_peak"] <= ref_peak + 4,
                              f"{idx}:{filename}: FDK-AAC peak within 4 LSB of ffmpeg",
                              {"port_peak": ap["direct_peak"], "ref_peak": ref_peak})
                    else:
                        check(False, f"{idx}:{filename}: PCM sizes comparable",
                              {"port_samples": int(p.size), "ref_samples": int(r.size)})
            audio_entry = {
                "present": True,
                "manifest_has_audio": row["manifest_has_audio"],
                "codec": ap["codec"], "aac_lc": ap["aac_lc"],
                "sample_rate": ap["sample_rate"], "channels": ap["channels"],
                "access_units": ap["access_units"],
                "edit_media_time": ap["edit_media_time"],
                "head_trim_frames": ap["head_trim_frames"],
                "presentation_frames": ap["presentation_frames"],
                "port_direct_frames": ap["direct_frames"],
                "port_feeder_frames": ap["feeder_frames"],
                "ffmpeg_frames": audio_ref_frames,
                "port_sha256": ap["direct_sha256"],
                "feeder_sha256": ap["feeder_sha256"],
                "ffmpeg_sha256": ref_sha,
                "pcm_exact": pcm_exact,
                "port_peak": ap["direct_peak"], "ffmpeg_peak": ref_peak,
                "port_nonzero_samples": ap["direct_nonzero_samples"],
                "ffmpeg_nonzero_samples": ref_nonzero,
                "feeder_grains": ap["feeder_grains"],
                "feeder_device_frames": ap["feeder_device_frames"],
                "feeder_full_grains": ap["feeder_full_grains"],
                "feeder_partial_grains": ap["feeder_partial_grains"],
                "feeder_starved_grains": ap["feeder_starved_grains"],
                "feeder_eof_grains": ap["feeder_eof_grains"],
                "feeder_priming_trimmed": ap["feeder_priming_trimmed"],
                "feeder_repay_dropped": ap["feeder_repay_dropped"],
                "clock_media_time": ap["clock_media_time"],
                "clock_hardware_frames": ap["clock_hardware_frames"],
                "max_abs_diff": max_abs, "mean_abs_diff": mean_abs,
                "exact_pct": exact_pct, "snr_db": snr_db,
            }
        else:
            totals["audio_absent"] += 1
            check((not ap["has_audio"]) and (not ap["source_open_ok"]) and
                  "no audio track" in ap["source_open_error"] and ap["ok"],
                  f"{idx}:{filename}: no-audio movie fails closed in PCM source",
                  {"has_audio": ap["has_audio"], "source_open_ok": ap["source_open_ok"],
                   "source_open_error": ap["source_open_error"], "ok": ap["ok"]})
            audio_entry = {
                "present": False, "manifest_has_audio": row["manifest_has_audio"],
                "port_has_audio": ap["has_audio"],
                "source_open_ok": ap["source_open_ok"],
                "source_open_error": ap["source_open_error"],
                "ok": ap["ok"],
            }

        yuv_stream_sha = sha256_bytes("\n".join(yuv_hashes_port).encode("ascii"))
        rgba_stream_sha = sha256_bytes("\n".join(rgba_hashes_port).encode("ascii"))
        movie_issues = issues[issues_before:]
        movie_ok = len(movie_issues) == 0
        totals["movies"] += 1
        totals["movies_ok"] += 1 if movie_ok else 0
        totals["port_rgba_uploads"] += rp["uploads"]
        totals["port_yuv_frames"] += yp["uploads"]
        totals["ref_yuv_frames"] += ref_frames
        totals["yuv_exact_frames"] += yuv_exact
        totals["yuv_mismatch_frames"] += len(yuv_mismatches)
        totals["yuv_rounding_tolerated_frames"] += len(rounding_tolerated)
        totals["rgba_sampled_frames"] += len(rgba_samples)
        totals["rgba_sampled_exact"] += sampled_exact
        movie_reports.append({
            "index": idx, "filename": filename, "ok": movie_ok,
            "width": w, "height": h, "fps": fps, "nb_frames": nb_frames,
            "duration_seconds": stream_duration,
            "video": {
                "port_rgba": {
                    "ok": rp["ok"], "uploads": rp["uploads"],
                    "frame_count": rp["frame_count"], "fps": rp["fps"],
                    "duration_seconds": rp["duration_seconds"],
                    "frame_hash_stream_sha256": rgba_stream_sha,
                },
                "port_yuv420p": {
                    "ok": yp["ok"], "uploads": yp["uploads"],
                    "frame_hash_stream_sha256": yuv_stream_sha,
                },
                "yuv_exact_frames": yuv_exact,
                "yuv_bit_exact": yuv_exact == len(yuv_hashes_port),
                "yuv_mismatch_count": len(yuv_mismatches),
                "yuv_mismatch_indices": yuv_mismatches[:32],
                "yuv_mismatch_details": mismatch_details,
                "yuv_rounding_tolerated_frames": len(rounding_tolerated),
                "rgba_sampled_frames": rgba_samples,
                "rgba_sampled_exact": sampled_exact,
                "rgba_sampled_total": len(rgba_samples),
            },
            "prepared": {
                "action": man.get("action"),
                "input": {"width": mi["width"], "height": mi["height"], "nb_frames": mi["nb_frames"], "fps": mi["fps"], "sha256": mi["sha256"]},
                "output": {"width": mp["width"], "height": mp["height"], "nb_frames": mp["nb_frames"], "fps": mp["fps"], "sha256": mp["sha256"], "profile": mp.get("profile"), "level": mp.get("level")},
            },
            "audio": audio_entry,
            "issues": movie_issues,
        })
        print(f"[{idx:02d}/{len(rows)}] {filename} ok={movie_ok} "
              f"{w}x{h}@{fps} frames={nb_frames} yuv_exact={yuv_exact}/{len(yuv_hashes_port)} "
              f"rgba_sample_exact={sampled_exact}/{len(rgba_samples)} "
              f"audio={'exact' if audio_entry.get('pcm_exact') else ('nonsilent' if audio_entry.get('present') else 'none')}",
              flush=True)

    summary = {
        "schema": "fix05.agent24.parity.v1",
        "helper": "agent-24",
        "task": "fix05",
        "owner_commit": "58eb89f8",
        "ffmpeg_version": ffmpeg_version,
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "movies_checked": len(movie_reports),
        "checks": checks_total,
        "checks_failed": checks_failed,
        "all_ok": checks_failed == 0,
        "issues": issues[:200],
        "totals": totals,
        "prepared_pipeline": {
            "note": "probe staged the ORIGINALS; the prepared manifest transcodes 66 2560x1440 Main@L5.0 originals to 1280x720 for the PS4 hardware decoder (pre-existing e04 pipeline decision)",
            "schema": manifest.get("schema"),
            "policy": manifest.get("policy"),
            "summary": manifest.get("summary"),
            "input_sha256_matches": totals["prepared_input_sha_matches"],
            "transcoded_count": totals["prepared_transcoded"],
        },
    }
    (out_dir / "parity_summary.json").write_text(
        json.dumps({"summary": summary, "movies": movie_reports}, indent=1) + "\n",
        encoding="utf-8")
    print(json.dumps({"checks": checks_total, "checks_failed": checks_failed,
                      "all_ok": checks_failed == 0, "totals": totals}, indent=1))
    for it in issues[:40]:
        print("FAIL:", it["check"], json.dumps(it.get("detail"))[:300])
    return 0 if checks_failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
