#!/usr/bin/env python3
"""Independent verifier for the p93 uniform720 prepared-movies manifest and deliverable.

Task p93 helper agent-11.  Verifies, fail-closed:

* manifest schema/policy/85-video layout, canonical transcode args, verify flags,
  input projection vs committed analysis/video/extracted_manifest.json,
  summary totals, and the e10 pack digest recipe
  (sha256 of "index\\taction\\tinput_sha\\toutput_sha\\toutput_bytes\\n");
* the actual movie payloads on disk (bytes, sha256, ISO-BMFF boxes/faststart/no
  ctts/tkhd 1280x720/avc1/mp4a 48k stereo) and optional ffprobe re-probe;
* bundle-uniform720-v2 reference hashes (if --bundle-dir given);
* the three staged manifest copies are byte-identical (if --root given);
* the delta against the committed action-policy manifest (1df0c144...).

This script does not edit anything and never relies on the network.
Exit code 0 iff every check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
REPO_ROOT = next(
    (p for p in _HERE.parents if (p / "analysis" / "video" / "extracted_manifest.json").is_file()),
    _HERE.parent,
)
DEFAULT_EXTRACTED = REPO_ROOT / "analysis" / "video" / "extracted_manifest.json"
DEFAULT_ACTION = REPO_ROOT / "analysis" / "video" / "prepared_movies_manifest.json"
MANIFEST_COPIES = (
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
)
VIDEO_FILTER = (
    "scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,"
    "pad=1280:720:(ow-iw)/2:(oh-ih)/2:black"
)
X264_ARGS = [
    "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-profile:v", "high",
    "-level", "4.0", "-pix_fmt", "yuv420p", "-g", "48", "-bf", "0",
]
AUDIO_ARGS = ["-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2"]
MOVFLAGS = ["-movflags", "+faststart"]
PACK_DIGEST_RECIPE = (
    "sha256 over ASCII lines 'index\\taction\\tinput_sha256\\toutput_sha256\\toutput_bytes\\n' "
    "for videos sorted by index (tools/ps4/prepare_movies.py compute_pack_digest)"
)
EXPECTED_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
EXPECTED_ESCALATED = 0
CHECK_KEYS = (
    "probe_ok", "faststart_ok", "decode_ok", "frames_ok", "fps_ok",
    "duration_ok", "audio_ok", "no_ctts_ok",
)

CHECKS: list[dict[str, Any]] = []


def check(group: str, name: str, ok: bool, detail: Any = "") -> bool:
    CHECKS.append({"group": group, "name": name, "ok": bool(ok), "detail": detail})
    if not ok:
        print(f"FAIL [{group}] {name}: {detail}", file=sys.stderr)
    return bool(ok)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def round6(x: Any) -> Any:
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return round(float(x), 6)
    return x


# ---------------------------------------------------------------------------
# Independent ISO-BMFF (MP4) parser
# ---------------------------------------------------------------------------

class BoxError(Exception):
    pass


def iter_boxes(data: bytes, start: int, end: int):
    off = start
    while off < end:
        if off + 8 > end:
            raise BoxError(f"truncated box header at {off}")
        size, typ = struct.unpack(">I4s", data[off:off + 8])
        hdr = 8
        if size == 1:
            if off + 16 > end:
                raise BoxError(f"truncated largesize at {off}")
            size = struct.unpack(">Q", data[off + 8:off + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - off
        if size < hdr or off + size > end:
            raise BoxError(f"invalid box size {size} at {off} (end {end})")
        yield typ.decode("latin1"), off + hdr, off + size
        off += size
    if off != end:
        raise BoxError(f"trailing bytes at {off} != {end}")


def top_level_boxes(data: bytes) -> list[tuple[str, int, int]]:
    boxes = list(iter_boxes(data, 0, len(data)))
    return boxes


def find_child(data: bytes, start: int, end: int, typ: str) -> tuple[int, int] | None:
    for t, s, e in iter_boxes(data, start, end):
        if t == typ:
            return s, e
    return None


def has_descendant(data: bytes, start: int, end: int, typ: str, depth: int = 0) -> bool:
    if depth > 8:
        return False
    containers = {"moov", "trak", "mdia", "minf", "stbl", "edts", "dinf", "mvex", "udta"}
    for t, s, e in iter_boxes(data, start, end):
        if t == typ:
            return True
        if t in containers and has_descendant(data, s, e, typ, depth + 1):
            return True
    return False


def parse_tkhd(data: bytes, start: int, end: int) -> dict[str, Any]:
    if end - start < 84:
        raise BoxError("tkhd too small")
    version = data[start]
    if version == 0:
        woff, hoff = 76, 80
    elif version == 1:
        woff, hoff = 88, 92
    else:
        raise BoxError(f"unsupported tkhd version {version}")
    if end - start < hoff + 4:
        raise BoxError("tkhd truncated")
    w = struct.unpack(">I", data[start + woff:start + woff + 4])[0] / 65536.0
    h = struct.unpack(">I", data[start + hoff:start + hoff + 4])[0] / 65536.0
    track_id = struct.unpack(">I", data[start + (20 if version == 0 else 28):
                                             start + (20 if version == 0 else 28) + 4])[0]
    return {"width": w, "height": h, "track_id": track_id}


def parse_stsd(data: bytes, start: int, end: int) -> list[dict[str, Any]]:
    if end - start < 8:
        raise BoxError("stsd too small")
    count = struct.unpack(">I", data[start + 4:start + 8])[0]
    entries: list[dict[str, Any]] = []
    off = start + 8
    for _ in range(count):
        if off + 8 > end:
            raise BoxError("stsd entry truncated")
        size, fmt = struct.unpack(">I4s", data[off:off + 8])
        if size < 8 or off + size > end:
            raise BoxError("bad stsd entry size")
        payload = off + 8
        entry: dict[str, Any] = {"format": fmt.decode("latin1"), "bytes": size}
        # AudioSampleEntry fields (channelcount/samplerate) at fixed offsets.
        if size >= 36:
            channels = struct.unpack(">H", data[payload + 16:payload + 18])[0]
            sample_rate = struct.unpack(">I", data[payload + 24:payload + 28])[0] / 65536.0
            entry["channels"] = channels
            entry["sample_rate"] = sample_rate
        entries.append(entry)
        off += size
    return entries


def parse_mp4(data: bytes) -> dict[str, Any]:
    top = top_level_boxes(data)
    types = [t for t, _, _ in top]
    faststart = "moov" in types and "mdat" in types and types.index("moov") < types.index("mdat")
    moov = next(((s, e) for t, s, e in top if t == "moov"), None)
    info: dict[str, Any] = {
        "top_level_boxes": types,
        "faststart": faststart,
        "has_ctts": False,
        "tracks": [],
    }
    if moov is None:
        return info
    ms, me = moov
    info["has_ctts"] = has_descendant(data, ms, me, "ctts")
    for t, ts, te in iter_boxes(data, ms, me):
        if t != "trak":
            continue
        track: dict[str, Any] = {"tkhd": None, "handler": None, "stsd": []}
        tkhd = find_child(data, ts, te, "tkhd")
        if tkhd:
            track["tkhd"] = parse_tkhd(data, tkhd[0], tkhd[1])
        mdia = find_child(data, ts, te, "mdia")
        if mdia:
            hdlr = find_child(data, mdia[0], mdia[1], "hdlr")
            if hdlr and hdlr[1] - hdlr[0] >= 12:
                track["handler"] = data[hdlr[0] + 8:hdlr[0] + 12].decode("latin1")
            minf = find_child(data, mdia[0], mdia[1], "minf")
            if minf:
                stbl = find_child(data, minf[0], minf[1], "stbl")
                if stbl:
                    stsd = find_child(data, stbl[0], stbl[1], "stsd")
                    if stsd:
                        track["stsd"] = parse_stsd(data, stsd[0], stsd[1])
        info["tracks"].append(track)
    return info


# ---------------------------------------------------------------------------
# Manifest helpers
# ---------------------------------------------------------------------------

def expected_transcode_args(has_audio: bool, threads: int) -> list[str]:
    args = [
        "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
        "-i", "{src}", "-map", "0:v:0",
    ]
    if has_audio:
        args += ["-map", "0:a:0"]
    else:
        args += ["-an"]
    args += ["-vf", VIDEO_FILTER]
    args += X264_ARGS
    if threads and threads > 0:
        args += ["-threads", str(threads)]
    if has_audio:
        args += AUDIO_ARGS
    args += MOVFLAGS
    args += ["{dst}"]
    return args


def input_projection(entry: dict[str, Any]) -> dict[str, Any]:
    probe = entry["probe"]
    v = probe["video"][0]
    a = probe["audio"][0] if probe.get("audio") else None
    out: dict[str, Any] = {
        "bytes": entry["bytes"],
        "sha256": entry["sha256"],
        "width": v["width"],
        "height": v["height"],
        "video_codec": v["codec"],
        "profile": v["profile"],
        "level": v["level"],
        "pix_fmt": v["pix_fmt"],
        "fps": v["avg_frame_rate"],
        "nb_frames": v["nb_frames"],
        "duration": round6(v["duration"]),
        "video_bit_rate": v.get("bit_rate"),
        "faststart": bool(entry["mp4"]["faststart"]),
        "has_audio": a is not None,
    }
    if a:
        out.update({
            "audio_codec": a["codec"],
            "audio_profile": a["profile"],
            "audio_sample_rate": a["sample_rate"],
            "audio_channels": a["channels"],
            "audio_duration": round6(a["duration"]),
            "audio_bit_rate": a.get("bit_rate"),
        })
    return out


def compute_pack_digest(videos: list[dict[str, Any]]) -> str:
    lines = []
    for rec in sorted(videos, key=lambda r: r["index"]):
        lines.append(
            f"{rec['index']}\t{rec.get('action', '')}\t{rec.get('input', {}).get('sha256', '')}\t"
            f"{rec.get('output', {}).get('sha256', '')}\t{rec.get('output', {}).get('bytes', 0)}\n"
        )
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def ffprobe_json(ffprobe: str, path: Path) -> dict[str, Any]:
    proc = subprocess.run(
        [ffprobe, "-v", "error", "-print_format", "json", "-show_format",
         "-show_streams", str(path)],
        capture_output=True, text=True, timeout=120, encoding="utf-8", errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe rc={proc.returncode}: {proc.stderr[:200]}")
    return json.loads(proc.stdout)


def load_bundle_refs(bundle_dir: Path) -> dict[int, dict[str, Any]]:
    refs: dict[int, dict[str, Any]] = {}
    sha_file = bundle_dir / "SHA256SUMS"
    if sha_file.is_file():
        for line in sha_file.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) != 2:
                continue
            sha, rel = parts[0], parts[1].lstrip("*")
            if rel.startswith("video/movie_") and rel.endswith(".mp4"):
                idx = int(rel.rsplit("movie_", 1)[1][:2])
                refs.setdefault(idx, {})["sha256"] = sha.lower()
    mf = bundle_dir / "manifest.json"
    if mf.is_file():
        data = json.loads(mf.read_text(encoding="utf-8"))
        for e in data.get("entries") or []:
            p = str(e.get("path") or "")
            if p.startswith("video/movie_") and p.endswith(".mp4"):
                idx = int(p.rsplit("movie_", 1)[1][:2])
                refs.setdefault(idx, {}).update({
                    "sha256": str(e.get("sha256") or "").lower(),
                    "bytes": int(e.get("raw_size") or e.get("bytes") or 0),
                })
    return refs


def verify(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(args.root).resolve() if args.root else None
    if args.manifest:
        manifest_path = Path(args.manifest).resolve()
    elif root is not None:
        manifest_path = root / "assets" / "prepared_movies_manifest.json"
    else:
        raise SystemExit("either --manifest or --root is required")
    movies_dir = Path(args.movies_dir).resolve() if args.movies_dir else (root / "movies" if root else None)
    extracted_path = Path(args.extracted_manifest).resolve()
    action_path = Path(args.action_manifest).resolve()
    bundle_dir = Path(args.bundle_dir).resolve() if args.bundle_dir else None

    check("manifest", "file_exists", manifest_path.is_file(), str(manifest_path))
    if not manifest_path.is_file():
        return {"ok": False, "checks": CHECKS}
    raw = manifest_path.read_bytes()
    man_sha = hashlib.sha256(raw).hexdigest()
    man_bytes = len(raw)
    evidence: dict[str, Any] = {
        "manifest_path": str(manifest_path),
        "manifest_sha256": man_sha,
        "manifest_bytes": man_bytes,
        "root": str(root) if root else None,
        "movies_dir": str(movies_dir) if movies_dir else None,
        "manifest_copies": {},
        "bundle_reference_checked": False,
        "payloads_checked": 0,
        "ffprobe_checked": 0,
    }
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        check("manifest", "json_parse", False, repr(exc))
        return {"ok": False, "checks": CHECKS, "evidence": evidence}
    check("manifest", "json_object", isinstance(manifest, dict), type(manifest).__name__)
    if not isinstance(manifest, dict):
        return {"ok": False, "checks": CHECKS, "evidence": evidence}

    check("manifest", "schema", manifest.get("schema") == "dgps4.prepared-movies.v1", manifest.get("schema"))
    check("manifest", "policy", manifest.get("policy") == "uniform720", manifest.get("policy"))
    check("manifest", "task", manifest.get("task") == "e10", manifest.get("task"))
    check("manifest", "generator", manifest.get("generator") == "tools/ps4/prepare_movies.py", manifest.get("generator"))

    extracted = json.loads(extracted_path.read_text(encoding="utf-8"))
    extracted_sha = sha256_file(extracted_path)
    ext_by_idx = {int(v["index"]): v for v in extracted.get("videos") or []}
    srcm = manifest.get("source_manifest") or {}
    check("manifest", "source_manifest.sha256", str(srcm.get("sha256") or "").lower() == extracted_sha,
          f"manifest={srcm.get('sha256')} extracted={extracted_sha}")
    check("manifest", "source_manifest.videos", srcm.get("videos") == 85, srcm.get("videos"))
    check("manifest", "source_manifest.schema", srcm.get("schema") == extracted.get("schema"), srcm.get("schema"))
    evidence["source_manifest_sha256"] = extracted_sha

    videos = manifest.get("videos") or []
    check("manifest", "videos_count", len(videos) == 85, len(videos))
    indices = [v.get("index") for v in videos]
    check("manifest", "videos_indices_0_84", indices == list(range(85)), indices[:5])

    summary = manifest.get("summary") or {}
    expected_checks = {k: 85 for k in CHECK_KEYS}
    check("summary", "inputs", summary.get("inputs") == 85, summary.get("inputs"))
    check("summary", "outputs", summary.get("outputs") == 85, summary.get("outputs"))
    check("summary", "passed", summary.get("passed") == 85, summary.get("passed"))
    check("summary", "failed", summary.get("failed") == 0, summary.get("failed"))
    check("summary", "escalated", summary.get("escalated") == EXPECTED_ESCALATED, summary.get("escalated"))
    check("summary", "actions", summary.get("actions") == {"transcode": 85}, summary.get("actions"))
    check("summary", "output_bytes", summary.get("output_bytes") == 118386369, summary.get("output_bytes"))
    check("summary", "input_bytes", summary.get("input_bytes") == 484012981, summary.get("input_bytes"))
    check("summary", "output_resolutions", summary.get("output_resolutions") == {"1280x720": 85},
          summary.get("output_resolutions"))
    check("summary", "output_video_profiles", summary.get("output_video_profiles") == {"High@L4.0": 85},
          summary.get("output_video_profiles"))
    check("summary", "checks_all_85", summary.get("checks") == expected_checks, summary.get("checks"))
    check("summary", "input_audio_tracks", summary.get("input_audio_tracks") == 84, summary.get("input_audio_tracks"))
    check("summary", "output_ratio", abs(float(summary.get("output_ratio", 0)) - round(118386369 / 484012981, 6)) < 1e-9,
          summary.get("output_ratio"))
    declared_pack = str(summary.get("pack_digest_sha256") or "").lower()
    recomputed_pack = compute_pack_digest(videos)
    check("summary", "pack_digest_recomputed_matches_declared", recomputed_pack == declared_pack,
          f"recomputed={recomputed_pack} declared={declared_pack}")
    check("summary", "pack_digest_expected_a670e088", recomputed_pack == EXPECTED_PACK_DIGEST, recomputed_pack)
    evidence["pack_digest_sha256"] = recomputed_pack
    evidence["summary"] = {k: summary.get(k) for k in (
        "inputs", "outputs", "passed", "failed", "escalated", "actions", "input_bytes",
        "output_bytes", "output_resolutions", "output_video_profiles", "checks",
        "pack_digest_sha256",
    )}

    threads = int((manifest.get("tools") or {}).get("x264_threads") or 1)
    check("manifest", "tools_x264_threads", threads == 1, threads)

    bundle_refs = load_bundle_refs(bundle_dir) if bundle_dir else {}
    if bundle_dir:
        check("bundle", "refs_85", len(bundle_refs) == 85, len(bundle_refs))
        evidence["bundle_reference_checked"] = True
        evidence["bundle_sha256sums_sha256"] = sha256_file(bundle_dir / "SHA256SUMS") if (bundle_dir / "SHA256SUMS").is_file() else None

    payload_stats = {"bytes": 0, "sha_ok": 0, "dims_ok": 0, "boxes_ok": 0, "audio_ok": 0}
    ffprobe_path = args.ffprobe
    for rec in videos:
        idx = int(rec["index"])
        p = f"video[{idx:02d}]"
        ext = ext_by_idx.get(idx)
        check("video", f"{p}.extracted_present", ext is not None, idx)
        if ext is None:
            continue
        check("video", f"{p}.action_transcode", rec.get("action") == "transcode", rec.get("action"))
        check("video", f"{p}.output_relpath", rec.get("output_relpath") == f"movies/movie_{idx:02d}.mp4", rec.get("output_relpath"))
        check("video", f"{p}.app0_path", rec.get("app0_path") == f"/app0/movies/movie_{idx:02d}.mp4", rec.get("app0_path"))
        check("video", f"{p}.source_relpath", rec.get("source_relpath") == ext.get("pak_path"), rec.get("source_relpath"))
        check("video", f"{p}.filename", rec.get("filename") == ext.get("filename"), rec.get("filename"))
        check("video", f"{p}.category", rec.get("category") == ext.get("category"), rec.get("category"))
        exp_in = input_projection(ext)
        check("video", f"{p}.input_projection", rec.get("input") == exp_in, "input projection mismatch")
        has_audio = bool(exp_in["has_audio"])
        exp_args = expected_transcode_args(has_audio, threads)
        check("video", f"{p}.ffmpeg_args_canonical", rec.get("ffmpeg_args") == exp_args, "ffmpeg_args mismatch")
        out = rec.get("output") or {}
        check("video", f"{p}.out_dims_1280x720", out.get("width") == 1280 and out.get("height") == 720,
              f"{out.get('width')}x{out.get('height')}")
        check("video", f"{p}.out_video_envelope",
              out.get("video_codec") == "h264" and out.get("profile") == "High" and out.get("level") == 40
              and out.get("pix_fmt") == "yuv420p",
              f"{out.get('video_codec')}/{out.get('profile')}/L{out.get('level')}/{out.get('pix_fmt')}")
        check("video", f"{p}.out_faststart_no_ctts",
              out.get("faststart") is True and out.get("has_ctts") is False
              and out.get("top_level_boxes") and out["top_level_boxes"][0] == "ftyp",
              f"faststart={out.get('faststart')} has_ctts={out.get('has_ctts')} boxes={out.get('top_level_boxes')}")
        check("video", f"{p}.out_has_audio", out.get("has_audio") == has_audio, out.get("has_audio"))
        if has_audio:
            check("video", f"{p}.out_audio_aac_lc_48k_stereo",
                  out.get("audio_codec") == "aac" and out.get("audio_profile") == "LC"
                  and out.get("audio_sample_rate") == 48000 and out.get("audio_channels") == 2,
                  f"{out.get('audio_codec')}/{out.get('audio_profile')}/{out.get('audio_sample_rate')}/{out.get('audio_channels')}")
        ver = rec.get("verify") or {}
        vflags = {k: ver.get(k) for k in ("probe", "decode", "faststart", "no_ctts", "frames", "fps", "duration", "audio")}
        check("video", f"{p}.verify_all_true", all(v is True for v in vflags.values()), vflags)
        check("video", f"{p}.errors_empty_ok", rec.get("errors") == [] and rec.get("ok") is True,
              f"ok={rec.get('ok')} errors={rec.get('errors')}")
        out_sha = str(out.get("sha256") or "").lower()
        out_bytes = int(out.get("bytes") or 0)
        if bundle_refs:
            ref = bundle_refs.get(idx) or {}
            check("bundle", f"{p}.bundle_sha256", out_sha == ref.get("sha256"), f"manifest={out_sha} bundle={ref.get('sha256')}")
            if ref.get("bytes"):
                check("bundle", f"{p}.bundle_bytes", out_bytes == ref["bytes"], f"manifest={out_bytes} bundle={ref['bytes']}")

        if movies_dir is not None:
            mp = movies_dir / f"movie_{idx:02d}.mp4"
            if not check("payload", f"{p}.file_exists", mp.is_file(), str(mp)):
                continue
            data = mp.read_bytes()
            actual_sha = hashlib.sha256(data).hexdigest()
            payload_stats["bytes"] += len(data)
            check("payload", f"{p}.bytes_match", len(data) == out_bytes, f"disk={len(data)} manifest={out_bytes}")
            check("payload", f"{p}.sha256_match", actual_sha == out_sha, f"disk={actual_sha} manifest={out_sha}")
            if actual_sha == out_sha:
                payload_stats["sha_ok"] += 1
            try:
                parsed = parse_mp4(data)
            except Exception as exc:
                check("payload", f"{p}.iso_bmff_parse", False, repr(exc))
                continue
            check("payload", f"{p}.boxes_match",
                  parsed["top_level_boxes"] == out.get("top_level_boxes"), parsed["top_level_boxes"])
            check("payload", f"{p}.faststart_no_ctts",
                  parsed["faststart"] is True and parsed["has_ctts"] is False,
                  f"faststart={parsed['faststart']} has_ctts={parsed['has_ctts']}")
            vtrack = [t for t in parsed["tracks"] if t.get("handler") == "vide"]
            atrack = [t for t in parsed["tracks"] if t.get("handler") == "soun"]
            if check("payload", f"{p}.video_track_present", len(vtrack) == 1, len(vtrack)):
                tkhd = vtrack[0].get("tkhd") or {}
                dims_ok = math.isclose(tkhd.get("width", 0), 1280.0) and math.isclose(tkhd.get("height", 0), 720.0)
                if dims_ok:
                    payload_stats["dims_ok"] += 1
                check("payload", f"{p}.tkhd_1280x720", dims_ok, tkhd)
                fmts = [e.get("format") for e in vtrack[0].get("stsd") or []]
                check("payload", f"{p}.avc1", "avc1" in fmts, fmts)
            check("payload", f"{p}.audio_track_count", len(atrack) == (1 if has_audio else 0), len(atrack))
            if has_audio and len(atrack) == 1:
                fmts = [e.get("format") for e in atrack[0].get("stsd") or []]
                ae = (atrack[0].get("stsd") or [{}])[0]
                aok = ("mp4a" in fmts and ae.get("channels") == 2
                       and math.isclose(ae.get("sample_rate", 0), 48000.0))
                if aok:
                    payload_stats["audio_ok"] += 1
                check("payload", f"{p}.mp4a_48k_stereo", aok, f"fmt={fmts} ch={ae.get('channels')} sr={ae.get('sample_rate')}")
            if parsed["top_level_boxes"] == out.get("top_level_boxes") and parsed["faststart"] and not parsed["has_ctts"]:
                payload_stats["boxes_ok"] += 1
            if ffprobe_path:
                try:
                    pr = ffprobe_json(ffprobe_path, mp)
                    streams = pr.get("streams") or []
                    vs = [s for s in streams if s.get("codec_type") == "video"]
                    aus = [s for s in streams if s.get("codec_type") == "audio"]
                    v = vs[0] if vs else {}
                    a = aus[0] if aus else None
                    f_ok = (
                        v.get("codec_name") == "h264" and v.get("width") == 1280 and v.get("height") == 720
                        and v.get("profile") == "High" and int(v.get("level") or 0) == 40
                        and v.get("pix_fmt") == "yuv420p" and v.get("avg_frame_rate") == out.get("fps")
                        and int(v.get("nb_frames") or 0) == out.get("nb_frames")
                    )
                    if has_audio:
                        f_ok = f_ok and a is not None and a.get("codec_name") == "aac" and a.get("profile") == "LC" \
                            and int(a.get("sample_rate") or 0) == 48000 and int(a.get("channels") or 0) == 2
                    else:
                        f_ok = f_ok and a is None
                    evidence["ffprobe_checked"] += 1
                    check("ffprobe", f"{p}.probe_matches_manifest", f_ok,
                          f"v={v.get('codec_name')}/{v.get('width')}x{v.get('height')}/{v.get('profile')}/L{v.get('level')}/{v.get('pix_fmt')} a={a and (a.get('codec_name'), a.get('profile'), a.get('sample_rate'), a.get('channels'))}")
                except Exception as exc:
                    check("ffprobe", f"{p}.probe_ok", False, repr(exc))

    if movies_dir is not None:
        check("payload", "total_bytes_118386369", payload_stats["bytes"] == 118386369, payload_stats["bytes"])
        check("payload", "all_85_sha_match", payload_stats["sha_ok"] == 85, payload_stats["sha_ok"])
        check("payload", "all_85_tkhd_1280x720", payload_stats["dims_ok"] == 85, payload_stats["dims_ok"])
        check("payload", "all_85_boxes_ok", payload_stats["boxes_ok"] == 85, payload_stats["boxes_ok"])
        check("payload", "all_84_audio_ok", payload_stats["audio_ok"] == 84, payload_stats["audio_ok"])
        extra = sorted(p.name for p in movies_dir.glob("*.mp4") if p.name not in {f"movie_{i:02d}.mp4" for i in range(85)})
        check("payload", "no_extra_mp4", not extra, extra)
        evidence["payloads_checked"] = payload_stats["sha_ok"]
        evidence["payload_bytes"] = payload_stats["bytes"]

    if root is not None:
        copies = {}
        shas = set()
        byte_lens = set()
        for rel in MANIFEST_COPIES:
            cp = root / rel
            ok = cp.is_file()
            if ok:
                csha = sha256_file(cp)
                clen = cp.stat().st_size
                copies[rel] = {"exists": True, "sha256": csha, "bytes": clen}
                shas.add(csha)
                byte_lens.add(clen)
            else:
                copies[rel] = {"exists": False}
            check("copies", f"exists.{rel}", ok, str(cp))
        evidence["manifest_copies"] = copies
        check("copies", "three_copies_identical_sha256", len(shas) == 1, sorted(shas))
        check("copies", "three_copies_identical_bytes", len(byte_lens) == 1, sorted(byte_lens))
        check("copies", "copies_equal_input_manifest", shas == {man_sha}, f"copies={sorted(shas)} input={man_sha}")
        check("copies", "not_stale_action_manifest",
              man_sha != "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab", man_sha)

    # Delta against committed action-policy manifest.
    action = json.loads(action_path.read_text(encoding="utf-8"))
    act_by_idx = {int(v["index"]): v for v in action.get("videos") or []}
    changed = []
    for rec in videos:
        idx = int(rec["index"])
        old = act_by_idx.get(idx)
        if old is None:
            continue
        out, oout = rec.get("output") or {}, old.get("output") or {}
        if (
            old.get("action") != rec.get("action")
            or oout.get("sha256") != out.get("sha256")
            or oout.get("bytes") != out.get("bytes")
            or oout.get("width") != out.get("width")
            or oout.get("height") != out.get("height")
        ):
            changed.append({
                "index": idx,
                "filename": rec.get("filename"),
                "action_before": old.get("action"),
                "action_after": rec.get("action"),
                "resolution_before": f"{oout.get('width')}x{oout.get('height')}",
                "resolution_after": f"{out.get('width')}x{out.get('height')}",
                "bytes_before": oout.get("bytes"),
                "bytes_after": out.get("bytes"),
                "sha256_before": oout.get("sha256"),
                "sha256_after": out.get("sha256"),
                "input_sha256_unchanged": (old.get("input") or {}).get("sha256") == (rec.get("input") or {}).get("sha256"),
            })
    old_sum = action.get("summary") or {}
    diff = {
        "action_manifest_sha256": sha256_file(action_path),
        "action_manifest_bytes": action_path.stat().st_size,
        "changed_count": len(changed),
        "changed_indices": [c["index"] for c in changed],
        "changed": changed,
        "summary_before": {k: old_sum.get(k) for k in (
            "policy", "actions", "output_bytes", "output_resolutions", "output_video_profiles", "pack_digest_sha256", "escalated"
        )},
        "summary_after": {k: (manifest.get("summary") or {}).get(k) for k in (
            "actions", "output_bytes", "output_resolutions", "output_video_profiles", "pack_digest_sha256", "escalated"
        )},
    }
    diff["summary_before"]["policy"] = action.get("policy")
    evidence["diff_vs_action_policy"] = diff
    announced_mismatch = [0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 51, 68, 69, 70, 83, 84]
    check("diff", "changed_19", len(changed) == 19, len(changed))
    check("diff", "changed_indices_match_expected", [c["index"] for c in changed] == announced_mismatch,
          [c["index"] for c in changed])
    check("diff", "inputs_unchanged_all_changed", all(c["input_sha256_unchanged"] for c in changed), "input sha mismatch")
    check("diff", "output_bytes_delta",
          old_sum.get("output_bytes") == 376766973 and (manifest.get("summary") or {}).get("output_bytes") == 118386369,
          f"before={old_sum.get('output_bytes')} after={(manifest.get('summary') or {}).get('output_bytes')}")

    failed = [c for c in CHECKS if not c["ok"]]
    evidence["total_checks"] = len(CHECKS)
    evidence["failed_checks"] = len(failed)
    evidence["failed"] = failed[:50]
    return {"ok": not failed, "checks": CHECKS, "evidence": evidence}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify p93 uniform720 prepared-movies manifest + payloads + 3 copies + action-policy delta.")
    ap.add_argument("--manifest", help="manifest JSON to verify (default with --root: <root>/assets/prepared_movies_manifest.json)")
    ap.add_argument("--root", help="staged root containing movies/, assets/, analysis/video/")
    ap.add_argument("--movies-dir", help="directory holding movie_00.mp4..movie_84.mp4 (default: <root>/movies)")
    ap.add_argument("--bundle-dir", help="bundle-uniform720-v2 directory (SHA256SUMS + manifest.json)")
    ap.add_argument("--ffprobe", help="optional ffprobe executable for independent payload re-probe")
    ap.add_argument("--extracted-manifest", default=str(DEFAULT_EXTRACTED))
    ap.add_argument("--action-manifest", default=str(DEFAULT_ACTION))
    ap.add_argument("--json-out", help="write full evidence JSON here")
    args = ap.parse_args(argv)
    if not args.manifest and not args.root:
        ap.error("either --manifest or --root is required")
    result = verify(args)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    ev = result.get("evidence") or {}
    print(f"RESULT: {'PASS' if result['ok'] else 'FAIL'} checks={len(result.get('checks') or [])} failed={ev.get('failed_checks', '?')} "
          f"manifest_sha256={ev.get('manifest_sha256')} bytes={ev.get('manifest_bytes')} "
          f"payloads={ev.get('payloads_checked')} ffprobe={ev.get('ffprobe_checked')}")
    if result["ok"]:
        print("PACK_DIGEST:", ev.get("pack_digest_sha256"))
        print("DIFF:", (ev.get("diff_vs_action_policy") or {}).get("changed_count"), "clips changed")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
