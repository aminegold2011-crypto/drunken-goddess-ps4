#!/usr/bin/env python3
"""fix05 helper probe - independent decode/metadata evidence for the original movies.

Task fix05 (agent-44 owner, agent-47 helper): the PS4 candidate ELF has no
compiled video decode backend. This probe establishes the ORIGINAL reference
side independently from the committed manifests:

* Re-hashes every extracted original movie (85 MP4s carved from the shipping
  pak) and measures it with ffprobe (streams, codec/profile/level, dimensions,
  fps, frame/packet counts, duration, audio format) and ffmpeg full-decode
  hashes (decoded video frames hash + decoded audio PCM hash).
* For the 3 localized boot logo movies (T_PRERENDER_OP_EN/JP/SC) it also
  counts decoded frames (``-count_frames``) and records SHA-256 hashes of
  sampled decoded PNG frames (indices 0/100/200/300/400/486/600/700/800/900/972).
* Cross-checks the committed e04 extracted manifest, the e10 prepared action
  manifest and the uniform720 fragment, and flags the resolution downscale
  between the original 1920x1080 boot logos and the prepared 720p variants.

Only small derived JSON is written (no game bytes). The MP4s and sampled PNGs
are read from / written to cache/work directories outside the repo.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

DEFAULT_MOVIES_ROOT = Path(r"C:\dgps4-a47\work\fix05\original_movies")
DEFAULT_EXTRACTED = Path(r"C:\dgps4-a47\work\fix05\extracted_manifest_full.json")
DEFAULT_REPO = Path(__file__).resolve().parents[2]
DEFAULT_OUT = DEFAULT_REPO / "reports" / "evidence" / "fix05" / "original_media_probe.json"
DEFAULT_TMP = Path(r"C:\dgps4-a47\work\fix05\probe_tmp")
DEFAULT_FFMPEG = Path(r"C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffmpeg.exe")
DEFAULT_FFPROBE = Path(r"C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffprobe.exe")

LOGO_SAMPLE_FRAMES = (0, 100, 200, 300, 400, 486, 600, 700, 800, 900, 972)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def tool_version(exe: Path) -> str:
    p = run([str(exe), "-version"], timeout=30)
    lines = (p.stdout or "").splitlines()
    return lines[0].strip() if lines else ""


def ffprobe_json(ffprobe: Path, path: Path, args: list[str]) -> dict:
    p = run([str(ffprobe), "-v", "error", "-of", "json", *args, str(path)], timeout=180)
    if p.returncode != 0:
        raise RuntimeError(f"ffprobe failed rc={p.returncode} stderr={p.stderr.strip()[:300]}")
    return json.loads(p.stdout)


def ffmpeg_hash(ffmpeg: Path, path: Path, selector: str) -> str:
    p = run([str(ffmpeg), "-v", "error", "-nostdin", "-i", str(path), "-map", selector,
             "-f", "hash", "-hash", "sha256", "-"], timeout=1200)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg decode failed rc={p.returncode} stderr={p.stderr.strip()[:300]}")
    m = re.search(r"SHA256=([0-9a-f]{64})", p.stdout)
    if not m:
        raise RuntimeError(f"ffmpeg hash output missing: {p.stdout[:120]!r}")
    return m.group(1)


def parse_rate(rate: str | None) -> float | None:
    if not rate or "/" not in rate:
        return None
    num, den = rate.split("/", 1)
    try:
        d = float(den)
        return float(num) / d if d else None
    except ValueError:
        return None


CONTAINER_BOXES = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts"}


def scan_ctts_boxes(path: Path) -> dict:
    """Minimal ISO-BMFF walker: counts ctts boxes under moov/trak/*/stbl and
    returns the non-zero composition offsets if present."""
    data = path.read_bytes()
    out = {"ctts_boxes": 0, "ctts_nonzero_offsets": 0, "ctts_entries": []}

    def walk(start: int, end: int, in_moov: bool, in_trak: bool) -> None:
        pos = start
        while pos + 8 <= end:
            size = int.from_bytes(data[pos:pos + 4], "big")
            typ = data[pos + 4:pos + 8]
            hdr = 8
            if size == 1:
                if pos + 16 > end:
                    return
                size = int.from_bytes(data[pos + 8:pos + 16], "big")
                hdr = 16
            elif size == 0:
                size = end - pos
            if size < hdr or pos + size > end:
                return
            body = pos + hdr
            bend = pos + size
            if typ in CONTAINER_BOXES:
                walk(body, bend, in_moov or typ == b"moov", in_trak or typ == b"trak")
            elif typ == b"ctts" and in_trak and bend - body >= 8:
                out["ctts_boxes"] += 1
                version = data[body]
                count = int.from_bytes(data[body + 4:body + 8], "big")
                for i in range(min(count, 100000)):
                    off = body + 8 + i * 8
                    if off + 8 > bend:
                        break
                    delta = int.from_bytes(data[off + 4:off + 8], "big")
                    if version == 1 and delta & 0x80000000:
                        delta -= 1 << 32
                    if delta != 0:
                        out["ctts_nonzero_offsets"] += 1
                    if len(out["ctts_entries"]) < 8:
                        out["ctts_entries"].append({
                            "count": int.from_bytes(data[off:off + 4], "big"),
                            "offset": delta,
                        })
            pos = bend

    walk(0, len(data), False, False)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--movies-root", type=Path, default=DEFAULT_MOVIES_ROOT)
    ap.add_argument("--extracted-manifest", type=Path, default=DEFAULT_EXTRACTED)
    ap.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--tmp-dir", type=Path, default=DEFAULT_TMP)
    ap.add_argument("--ffmpeg", type=Path, default=DEFAULT_FFMPEG)
    ap.add_argument("--ffprobe", type=Path, default=DEFAULT_FFPROBE)
    ap.add_argument("--skip-decode-hash", action="store_true",
                    help="only probe metadata (no decoded video/audio hashes)")
    args = ap.parse_args()

    extracted = json.loads(args.extracted_manifest.read_text(encoding="utf-8"))
    committed_manifest_path = args.repo / "analysis" / "video" / "extracted_manifest.json"
    committed = json.loads(committed_manifest_path.read_text(encoding="utf-8"))
    prepared_path = args.repo / "analysis" / "video" / "prepared_movies_manifest.json"
    prepared = json.loads(prepared_path.read_text(encoding="utf-8"))
    uniform_path = args.repo / "analysis" / "video" / "video_fragment_uniform720.json"
    uniform = json.loads(uniform_path.read_text(encoding="utf-8"))

    committed_by_name = {v["filename"]: v for v in committed["videos"]}
    prepared_by_name = {v["filename"]: v for v in prepared["videos"]}
    uniform_by_index = {}
    for e in uniform["entries"]:
        m = re.search(r"index (\d+)\b", e.get("note", ""))
        if m:
            uniform_by_index[int(m.group(1))] = e

    if args.tmp_dir.exists():
        shutil.rmtree(args.tmp_dir)
    args.tmp_dir.mkdir(parents=True, exist_ok=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)

    movies = []
    e04_match = 0
    e04_mismatch = []
    errors = []
    for i, v in enumerate(extracted["videos"]):
        name = v["filename"]
        rel = v["pak_path"]
        path = args.movies_root / rel
        rec: dict = {
            "index": v["index"],
            "filename": name,
            "category": v["category"],
            "pak_path": rel,
            "expected_bytes": v["bytes"],
            "expected_sha256": v["sha256"],
        }
        if not path.is_file():
            rec["error"] = f"missing extracted file {path}"
            errors.append(rec)
            movies.append(rec)
            continue
        actual_bytes = path.stat().st_size
        actual_sha = sha256_file(path)
        rec["bytes"] = actual_bytes
        rec["sha256"] = actual_sha
        rec["sha256_verified"] = (actual_sha == v["sha256"] and actual_bytes == v["bytes"])

        c = committed_by_name.get(name)
        if c and c["sha256"] == actual_sha and c["bytes"] == actual_bytes:
            e04_match += 1
        else:
            e04_mismatch.append(name)

        probe = ffprobe_json(args.ffprobe, path, ["-show_streams", "-show_format"])
        vstreams = [s for s in probe.get("streams", []) if s.get("codec_type") == "video"]
        astreams = [s for s in probe.get("streams", []) if s.get("codec_type") == "audio"]
        if not vstreams:
            rec["error"] = "ffprobe returned no video stream"
            errors.append(rec)
            movies.append(rec)
            continue
        vs = vstreams[0]
        fmt = probe.get("format", {})
        pkt = ffprobe_json(
            args.ffprobe, path,
            ["-select_streams", "v:0", "-count_packets", "-show_entries",
             "stream=nb_read_packets"])
        nb_packets = int(pkt["streams"][0]["nb_read_packets"])

        info = {
            "video_codec": vs.get("codec_name"),
            "profile": vs.get("profile"),
            "level": vs.get("level"),
            "width": vs.get("width"),
            "height": vs.get("height"),
            "pix_fmt": vs.get("pix_fmt"),
            "avg_frame_rate": vs.get("avg_frame_rate"),
            "r_frame_rate": vs.get("r_frame_rate"),
            "fps": parse_rate(vs.get("avg_frame_rate") or vs.get("r_frame_rate")),
            "nb_frames": int(vs["nb_frames"]) if str(vs.get("nb_frames", "")).isdigit() else None,
            "nb_read_packets": nb_packets,
            "duration": float(vs["duration"]) if vs.get("duration") not in (None, "N/A") else None,
            "bit_rate": int(vs["bit_rate"]) if str(vs.get("bit_rate", "")).isdigit() else None,
            "format_duration": float(fmt["duration"]) if fmt.get("duration") not in (None, "N/A") else None,
            "format_size": int(fmt["size"]) if str(fmt.get("size", "")).isdigit() else None,
            "format_bit_rate": int(fmt["bit_rate"]) if str(fmt.get("bit_rate", "")).isdigit() else None,
            "has_b_frames": int(vs["has_b_frames"]) if str(vs.get("has_b_frames", "")).isdigit() else None,
            "refs": vs.get("refs"),
            "color_range": vs.get("color_range"),
            "color_space": vs.get("color_space"),
            "color_transfer": vs.get("color_transfer"),
            "color_primaries": vs.get("color_primaries"),
            "audio": None,
        }
        pkt_pts_dts = ffprobe_json(
            args.ffprobe, path,
            ["-select_streams", "v:0", "-show_entries", "packet=pts,dts"])
        pts_ne_dts = 0
        first_mismatches = []
        for pk in pkt_pts_dts.get("packets", []):
            pts, dts = pk.get("pts"), pk.get("dts")
            if pts is not None and dts is not None and pts != dts:
                pts_ne_dts += 1
                if len(first_mismatches) < 6:
                    first_mismatches.append({"pts": pts, "dts": dts, "delta": pts - dts})
        info["packets"] = len(pkt_pts_dts.get("packets", []))
        info["packets_with_pts_ne_dts"] = pts_ne_dts
        info["first_pts_dts_mismatches"] = first_mismatches
        info["ctts_scan"] = scan_ctts_boxes(path)
        if astreams:
            a = astreams[0]
            info["audio"] = {
                "codec": a.get("codec_name"),
                "profile": a.get("profile"),
                "sample_rate": int(a["sample_rate"]) if str(a.get("sample_rate", "")).isdigit() else None,
                "channels": a.get("channels"),
                "channel_layout": a.get("channel_layout"),
                "duration": float(a["duration"]) if a.get("duration") not in (None, "N/A") else None,
                "bit_rate": int(a["bit_rate"]) if str(a.get("bit_rate", "")).isdigit() else None,
            }
        rec["probe"] = info

        if not args.skip_decode_hash:
            rec["decoded_video_hash_sha256"] = ffmpeg_hash(args.ffmpeg, path, "0:v:0")
            if astreams:
                rec["decoded_audio_hash_sha256"] = ffmpeg_hash(args.ffmpeg, path, "0:a:0")

        prep = prepared_by_name.get(name)
        if prep:
            rec["prepared_action"] = prep.get("action")
            rec["prepared_output_relpath"] = prep.get("output_relpath")
            rec["prepared_output"] = {
                k: prep.get("output", {}).get(k)
                for k in ("bytes", "sha256", "width", "height", "profile", "level",
                          "nb_frames", "duration", "faststart")
            }
        u = uniform_by_index.get(v["index"])
        if u:
            rec["uniform720"] = {
                "path": u.get("path"),
                "raw_size": u.get("raw_size"),
                "sha256": u.get("sha256"),
                "meta": u.get("meta"),
                "note": u.get("note"),
            }

        if v["category"] == "Logo":
            counted = ffprobe_json(
                args.ffprobe, path,
                ["-select_streams", "v:0", "-count_frames", "-show_entries",
                 "stream=nb_read_frames"])
            rec["decoded_frame_count"] = int(counted["streams"][0]["nb_read_frames"])
            samples = []
            for n in LOGO_SAMPLE_FRAMES:
                out_png = args.tmp_dir / f"{name}_frame_{n:03d}.png"
                p = run([str(args.ffmpeg), "-v", "error", "-y", "-nostdin", "-i", str(path),
                         "-vf", f"select=eq(n\\,{n})", "-fps_mode", "passthrough",
                         "-frames:v", "1", "-update", "1", str(out_png)], timeout=300)
                if p.returncode != 0 or not out_png.is_file():
                    samples.append({"frame": n, "error": p.stderr.strip()[:200]})
                    continue
                samples.append({
                    "frame": n,
                    "png_bytes": out_png.stat().st_size,
                    "png_sha256": sha256_file(out_png),
                })
                out_png.unlink(missing_ok=True)
            rec["sampled_frame_png_hashes"] = samples

        movies.append(rec)
        print(f"[{i + 1:02d}/85] {name}: {info['width']}x{info['height']} "
              f"{info['video_codec']} {info['profile']}@{info['level']} "
              f"{info['nb_read_packets']} packets audio={bool(astreams)}", flush=True)

    shutil.rmtree(args.tmp_dir, ignore_errors=True)

    good = [m for m in movies if "probe" in m]
    video_codecs = Counter(m["probe"]["video_codec"] for m in good)
    profiles = Counter(f"{m['probe']['profile']}@{m['probe']['level']}" for m in good)
    resolutions = Counter(f"{m['probe']['width']}x{m['probe']['height']}" for m in good)
    fps = Counter(m["probe"]["avg_frame_rate"] for m in good)
    audio_formats = Counter(
        f"{m['probe']['audio']['codec']} {m['probe']['audio']['profile']} "
        f"{m['probe']['audio']['sample_rate']}Hz {m['probe']['audio']['channels']}ch"
        if m["probe"]["audio"] else "none"
        for m in good)
    frame_total = sum(m["probe"]["nb_read_packets"] for m in good)
    duration_total = sum(m["probe"]["duration"] or 0.0 for m in good)
    logos = [m for m in movies if m.get("category") == "Logo"]
    logo_summary = []
    for m in logos:
        pr = m.get("probe", {})
        logo_summary.append({
            "filename": m["filename"],
            "bytes": m.get("bytes"),
            "sha256": m.get("sha256"),
            "video_codec": pr.get("video_codec"),
            "profile": pr.get("profile"),
            "level": pr.get("level"),
            "width": pr.get("width"),
            "height": pr.get("height"),
            "fps": pr.get("avg_frame_rate"),
            "nb_frames": pr.get("nb_frames"),
            "nb_read_packets": pr.get("nb_read_packets"),
            "decoded_frame_count": m.get("decoded_frame_count"),
            "video_duration": pr.get("duration"),
            "audio": pr.get("audio"),
            "decoded_video_hash_sha256": m.get("decoded_video_hash_sha256"),
            "decoded_audio_hash_sha256": m.get("decoded_audio_hash_sha256"),
            "sampled_frame_png_hashes": m.get("sampled_frame_png_hashes"),
            "prepared_action": m.get("prepared_action"),
            "prepared_output": m.get("prepared_output"),
            "uniform720": m.get("uniform720"),
        })

    doc = {
        "schema": "dgps4.fix05.original-media-probe/1",
        "task": "fix05",
        "role": "helper",
        "agent": "agent-47",
        "tools": {
            "ffmpeg": tool_version(args.ffmpeg),
            "ffprobe": tool_version(args.ffprobe),
            "ffmpeg_sha256": sha256_file(args.ffmpeg),
            "ffprobe_sha256": sha256_file(args.ffprobe),
            "python": sys.version.split()[0],
            "probe_script": "tools/video/fix05_original_media_probe.py",
        },
        "inputs": {
            "movies_root": str(args.movies_root),
            "extracted_manifest": str(args.extracted_manifest),
            "committed_extracted_manifest": str(committed_manifest_path),
            "committed_extracted_manifest_sha256": sha256_file(committed_manifest_path),
            "prepared_manifest": str(prepared_path),
            "prepared_manifest_sha256": sha256_file(prepared_path),
            "uniform720_fragment": str(uniform_path),
            "uniform720_fragment_sha256": sha256_file(uniform_path),
        },
        "method": {
            "metadata": "ffprobe -show_streams -show_format json; video packet count via -count_packets",
            "decoded_video_hash": "ffmpeg -i <mp4> -map 0:v:0 -f hash -hash sha256 - (all decoded frames, yuv420p)",
            "decoded_audio_hash": "ffmpeg -i <mp4> -map 0:a:0 -f hash -hash sha256 - (decoded PCM frames)",
            "logo_frame_count": "ffprobe -select_streams v:0 -count_frames -show_entries stream=nb_read_frames",
            "logo_sample_frames": list(LOGO_SAMPLE_FRAMES),
            "logo_sample_frame_hash": "ffmpeg -vf select=eq(n\\,K) -fps_mode passthrough -frames:v 1 PNG -> sha256",
        },
        "summary": {
            "movie_count": len(movies),
            "probed": len(good),
            "errors": len(errors),
            "sha256_verified": sum(1 for m in movies if m.get("sha256_verified")),
            "total_bytes": sum(m.get("bytes", 0) for m in movies),
            "total_video_packets": frame_total,
            "total_video_duration_s": round(duration_total, 6),
            "video_codecs": dict(video_codecs),
            "video_profiles": dict(profiles),
            "resolutions": dict(resolutions),
            "fps": dict(fps),
            "audio_formats": dict(audio_formats),
            "movies_with_b_frames": [
                {"filename": m["filename"], "index": m["index"],
                 "has_b_frames": m["probe"]["has_b_frames"],
                 "packets_with_pts_ne_dts": m["probe"]["packets_with_pts_ne_dts"],
                 "ctts_boxes": m["probe"]["ctts_scan"]["ctts_boxes"],
                 "ctts_nonzero_offsets": m["probe"]["ctts_scan"]["ctts_nonzero_offsets"]}
                for m in good if (m["probe"]["has_b_frames"] or
                                  m["probe"]["ctts_scan"]["ctts_boxes"] or
                                  m["probe"]["packets_with_pts_ne_dts"])],
            "color_tags": dict(Counter(
                f"{m['probe']['color_range']}/{m['probe']['color_space']}/"
                f"{m['probe']['color_transfer']}/{m['probe']['color_primaries']}"
                for m in good)),
            "matches_e04_committed_manifest": {"matched": e04_match, "mismatched": e04_mismatch},
            "logo_movies": logo_summary,
        },
        "movies": movies,
    }
    args.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.out} ({args.out.stat().st_size} bytes)")
    print(json.dumps({k: doc["summary"][k] for k in (
        "movie_count", "probed", "errors", "sha256_verified", "total_bytes",
        "total_video_packets", "total_video_duration_s", "video_codecs",
        "video_profiles", "resolutions", "fps", "audio_formats",
        "movies_with_b_frames", "color_tags",
        "matches_e04_committed_manifest")}, indent=1))
    for l in logo_summary:
        print("LOGO", l["filename"], f"{l['width']}x{l['height']}",
              f"{l['profile']}@{l['level']}", l["fps"], "frames", l["nb_frames"],
              "decoded", l["decoded_frame_count"], "vdur", l["video_duration"],
              "audio", l["audio"], "prep", l["prepared_action"])
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
