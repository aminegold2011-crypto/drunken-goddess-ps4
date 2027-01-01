#!/usr/bin/env python3
"""fix05 helper parity probe (agent-33): original movies vs the port's PS4
OpenH264 decode hook.

Reads the original extracted movies (never committed), probes them with
FFmpeg/ffprobe, decodes the same frames through the port's OpenH264 hook with
tools/video/fix05_agent33_openh264_probe.cpp and checks:

  * original container facts (bytes, sha256, codec/dimensions/fps/frames/
    duration, decoded frame count);
  * original PCM (AAC -> s16le 48 kHz stereo) frame count and sha256 against
    the goldens recorded by agent-10 / agent-47;
  * localized boot logos (EN/JP/SC): OpenH264 frame count/duration and RGBA
    frames 0/480/972 vs FFmpeg RGBA decoded with explicit BT.709 limited and
    BT.601 matrices (PSNR; frame 972 is the fade-to-black tail frame);
  * action-policy original T_EVENT_010_090.mp4 (movie_00): the original
    carries B-frame composition offsets (ctts); the hook is expected to reject
    it (the canonical uniform720 pack transcodes it with -bf 0).

Usage:
  python tools/video/fix05_agent33_parity.py \
      --originals C:/dgps4-a33/work/fix05_verify/originals \
      --hook-probe C:/dgps4-a33/work/fix05_verify/fix05_agent33_openh264_probe.exe \
      --out reports/evidence/fix05/agent33/original_parity.json

The JSON report contains tool versions, hashes, per-check booleans and the
exact commands used. Exit code 0 only when every check passes.
"""
import argparse
import hashlib
import json
import math
import pathlib
import shutil
import subprocess
import sys
import tempfile

LOGOS = [
    ("EN", "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4"),
    ("JP", "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_JP.mp4"),
    ("SC", "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_SC.mp4"),
]
MOVIE0 = ("movie_00", "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Event/T_EVENT_010_090.mp4")

EXPECTED_MP4_SHA256 = {
    "T_PRERENDER_OP_EN.mp4": "3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423",
    "T_PRERENDER_OP_JP.mp4": "d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57",
    "T_PRERENDER_OP_SC.mp4": "a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a",
    "T_EVENT_010_090.mp4": "6a3a400293abac597c005ab48116e9380af06002ffadc2f872a149e7b6a6e68d",
}
EXPECTED_PCM = {
    # FFmpeg AAC decode (and agent-10 extract_audio_pcm.py) goldens.
    "T_PRERENDER_OP_EN.mp4": (1946000, "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc"),
    "T_PRERENDER_OP_JP.mp4": (1946000, "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc"),
    "T_PRERENDER_OP_SC.mp4": (1946000, "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc"),
    "T_EVENT_010_090.mp4": (52000, "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c"),
}
EN_FRAME0_HOOK_SHA256 = "32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df"
BLACK_TAIL_FRAME_HOOK_SHA256 = "d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(cmd):
    return subprocess.run(cmd, capture_output=True)


def ffmpeg_version(ffmpeg):
    return run([ffmpeg, "-version"]).stdout.decode(errors="replace").splitlines()[0]


def probe(ffprobe, path):
    res = run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {res.stderr.decode(errors='replace')}")
    return json.loads(res.stdout.decode())


def decode_rgba(ffmpeg, path, frame_index, matrix=None, flags=None):
    vf = f"select=eq(n\\,{frame_index})"
    if matrix is not None:
        vf += f",scale=in_range=tv:in_color_matrix={matrix}:out_range=pc,format=rgba"
    cmd = [ffmpeg, "-v", "error", "-i", str(path), "-vf", vf, "-frames:v", "1",
           "-pix_fmt", "rgba", "-f", "rawvideo", "-"]
    if flags:
        cmd[1:2] = ["-v", "error", "-sws_flags", flags]
    res = run(cmd)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg frame {frame_index} decode failed: {res.stderr.decode(errors='replace')}")
    return res.stdout


def decode_pcm(ffmpeg, path):
    cmd = [ffmpeg, "-v", "error", "-i", str(path), "-vn", "-acodec", "pcm_s16le",
           "-ar", "48000", "-ac", "2", "-f", "s16le", "-"]
    res = run(cmd)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg audio decode failed: {res.stderr.decode(errors='replace')}")
    return res.stdout


def count_video_frames(ffprobe, path):
    res = run([ffprobe, "-v", "error", "-select_streams", "v:0", "-count_frames",
               "-show_entries", "stream=nb_read_frames", "-of", "default=nw=1:nk=1", str(path)])
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe count_frames failed: {res.stderr.decode(errors='replace')}")
    return int(res.stdout.decode().strip())


def rgba_diff_stats(a: bytes, b: bytes):
    if len(a) != len(b):
        return {"comparable": False, "len_a": len(a), "len_b": len(b)}
    n = len(a)
    max_abs = 0
    total = 0
    sse = 0
    for x, y in zip(a, b):
        d = x - y
        if d < 0:
            d = -d
        if d > max_abs:
            max_abs = d
        total += d
        sse += d * d
    mse = sse / float(n) if n else 0.0
    psnr = float("inf") if mse == 0.0 else 10.0 * math.log10((255.0 * 255.0) / mse)
    return {
        "comparable": True,
        "bytes": n,
        "max_abs": max_abs,
        "mean_abs": round(total / float(n), 4),
        "rmse": round(math.sqrt(mse), 4),
        "psnr_db": "inf" if math.isinf(psnr) else round(psnr, 2),
        "identical": max_abs == 0,
    }


def hook_probe(probe_exe, path, frame_index, tmpdir, tag):
    out = pathlib.Path(tmpdir) / f"{tag}_f{frame_index}.rgba"
    if out.exists():
        out.unlink()
    cmd = [str(probe_exe), str(path), str(frame_index), str(out)]
    res = run(cmd)
    result = {
        "command": cmd,
        "returncode": res.returncode,
        "stdout": res.stdout.decode(errors="replace").strip(),
        "stderr": res.stderr.decode(errors="replace").strip(),
    }
    if res.returncode == 0 and out.exists():
        data = out.read_bytes()
        result["frame_index"] = frame_index
        result["bytes"] = len(data)
        result["rgba_sha256"] = sha256_bytes(data)
        result["_data"] = data  # stripped before JSON serialisation
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--originals", required=True, help="root containing PUKEY_GODDESS_SHOT_TRICK/Content/...")
    parser.add_argument("--hook-probe", default="", help="fix05_agent33_openh264_probe executable")
    parser.add_argument("--out", default="", help="write JSON report here")
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg") or "ffmpeg")
    parser.add_argument("--ffprobe", default=shutil.which("ffprobe") or "ffprobe")
    args = parser.parse_args()

    originals = pathlib.Path(args.originals)
    checks = []

    def check(name, ok, detail=None):
        entry = {"check": name, "ok": bool(ok)}
        if detail is not None:
            entry["detail"] = detail
        checks.append(entry)
        return ok

    report = {
        "schema": "fix05.agent33.original_parity.v1",
        "helper": "agent-33",
        "task": "fix05",
        "tools": {
            "ffmpeg": ffmpeg_version(args.ffmpeg),
            "ffprobe": ffmpeg_version(args.ffprobe),
            "hook_probe": str(args.hook_probe),
            "python": sys.version.split()[0],
        },
        "originals_root": str(originals),
        "movies": {},
        "checks": checks,
    }

    targets = [(tag, rel, "logo") for tag, rel in LOGOS] + [(MOVIE0[0], MOVIE0[1], "movie0_action_policy")]
    with tempfile.TemporaryDirectory(prefix="fix05_a33_parity_") as tmpdir:
        for tag, rel, kind in targets:
            path = originals / rel
            if not path.exists():
                check(f"{tag}: original present", False, str(path))
                continue
            data = path.read_bytes()
            sha = sha256_bytes(data)
            meta = probe(args.ffprobe, path)
            vstreams = [s for s in meta["streams"] if s["codec_type"] == "video"]
            astreams = [s for s in meta["streams"] if s["codec_type"] == "audio"]
            entry = {
                "kind": kind,
                "relative_path": rel,
                "bytes": len(data),
                "mp4_sha256": sha,
                "ffprobe": {
                    "format": {k: meta["format"].get(k) for k in ("format_name", "duration", "size", "bit_rate")},
                    "video": [
                        {k: s.get(k) for k in ("codec_name", "profile", "pix_fmt", "width", "height",
                                               "r_frame_rate", "avg_frame_rate", "nb_frames", "duration",
                                               "time_base", "color_range", "color_space", "color_transfer",
                                               "color_primaries")}
                        for s in vstreams
                    ],
                    "audio": [
                        {k: s.get(k) for k in ("codec_name", "profile", "sample_rate", "channels", "channel_layout",
                                               "nb_frames", "duration")}
                        for s in astreams
                    ],
                },
            }
            check(f"{tag}: mp4 sha256", sha == EXPECTED_MP4_SHA256[path.name], sha)
            ffprobe_size = int(meta["format"].get("size", len(data)))
            check(f"{tag}: bytes == ffprobe format.size", len(data) == ffprobe_size,
                  {"file_bytes": len(data), "ffprobe_size": ffprobe_size})
            check(f"{tag}: one h264 video stream", len(vstreams) == 1 and vstreams[0]["codec_name"] == "h264")
            entry["decoded_video_frame_count"] = count_video_frames(args.ffprobe, path)
            check(f"{tag}: decoded frame count == nb_frames",
                  str(entry["decoded_video_frame_count"]) == vstreams[0].get("nb_frames"),
                  {"decoded": entry["decoded_video_frame_count"], "nb_frames": vstreams[0].get("nb_frames")})

            pcm = decode_pcm(args.ffmpeg, path)
            pcm_frames = len(pcm) // 4
            pcm_sha = sha256_bytes(pcm)
            entry["ffmpeg_pcm_s16le_48k_stereo"] = {
                "bytes": len(pcm),
                "frames": pcm_frames,
                "sha256": pcm_sha,
                "expected_frames": EXPECTED_PCM[path.name][0],
                "expected_sha256": EXPECTED_PCM[path.name][1],
            }
            check(f"{tag}: PCM frame count",
                  pcm_frames == EXPECTED_PCM[path.name][0], pcm_frames)
            check(f"{tag}: PCM sha256", pcm_sha == EXPECTED_PCM[path.name][1], pcm_sha)

            frame_indices = [0, 480, 972] if kind == "logo" else [0]
            entry["ffmpeg_rgba_frames"] = {}
            for n in frame_indices:
                rgba = decode_rgba(args.ffmpeg, path, n)
                entry["ffmpeg_rgba_frames"][str(n)] = {
                    "bytes": len(rgba),
                    "sha256": sha256_bytes(rgba),
                    "min_channel": min(rgba) if rgba else None,
                    "max_channel": max(rgba) if rgba else None,
                }
                check(f"{tag}: frame {n} RGBA bytes == width*height*4",
                      len(rgba) == int(vstreams[0]["width"]) * int(vstreams[0]["height"]) * 4, len(rgba))
            if kind == "logo":
                # The logo fades to black on its final 12 frames; frame 972
                # must be fully black RGB with opaque alpha.
                tail = decode_rgba(args.ffmpeg, path, 972)
                rgb_nonzero = sum(1 for i in range(0, len(tail), 4) if tail[i] or tail[i + 1] or tail[i + 2])
                check(f"{tag}: tail frame 972 is black RGB", rgb_nonzero == 0, {"nonblack_pixels": rgb_nonzero})
                entry["ffmpeg_rgba_frames"]["972"]["nonblack_pixels"] = rgb_nonzero

            if args.hook_probe:
                hook_entry = {"frames": {}, "refs": {}}
                for n in frame_indices:
                    h = hook_probe(args.hook_probe, path, n, tmpdir, tag)
                    hdata = h.pop("_data", None)
                    hook_entry["frames"][str(n)] = h
                    if kind == "movie0_action_policy":
                        # The original action-policy movie carries ctts
                        # composition offsets: the hook is documented to
                        # reject it (checked after the loop below).
                        continue
                    if h["returncode"] != 0:
                        check(f"{tag}: hook frame {n} decoded", False, h.get("stderr") or h.get("stdout"))
                        continue
                    check(f"{tag}: hook frame {n} decoded", True, h.get("bytes"))
                    if kind == "logo":
                        ff709 = decode_rgba(args.ffmpeg, path, n, matrix="bt709")
                        ff601 = decode_rgba(args.ffmpeg, path, n, matrix="bt601")
                        st709 = rgba_diff_stats(hdata, ff709)
                        st601 = rgba_diff_stats(hdata, ff601)
                        hook_entry["refs"][str(n)] = {
                            "vs_ffmpeg_bt709_limited": st709,
                            "vs_ffmpeg_bt601_limited": st601,
                        }
                        check(f"{tag}: hook frame {n} vs FFmpeg BT.709 PSNR >= 40 dB",
                              st709.get("comparable") and (st709["psnr_db"] == "inf" or st709["psnr_db"] >= 40.0),
                              st709)
                        if tag == "EN" and path.name == "T_PRERENDER_OP_EN.mp4" and n == 0:
                            check("EN: hook frame 0 sha256 == agent-13 golden",
                                  h["rgba_sha256"] == EN_FRAME0_HOOK_SHA256, h["rgba_sha256"])
                            # The hook converts YUV->RGBA with the BT.709 matrix
                            # (the file's color_space is unspecified/unknown in
                            # its container); st601 stays in the JSON as
                            # informational provenance only.
                            check("EN: hook frame 0 closer to BT.709 than BT.601",
                                  st709["psnr_db"] == "inf" or (
                                      isinstance(st709["psnr_db"], (int, float)) and
                                      st709["psnr_db"] > (st601["psnr_db"] if isinstance(st601["psnr_db"], (int, float)) else -1)),
                                  {"bt709_psnr_db": st709["psnr_db"], "bt601_psnr_db": st601["psnr_db"]})
                        if n == 972:
                            check(f"{tag}: hook tail frame 972 == FFmpeg RGBA sha256",
                                  h["rgba_sha256"] == entry["ffmpeg_rgba_frames"]["972"]["sha256"],
                                  h["rgba_sha256"])
                            check(f"{tag}: hook tail frame 972 == fade-to-black golden",
                                  h["rgba_sha256"] == BLACK_TAIL_FRAME_HOOK_SHA256,
                                  h["rgba_sha256"])
                if kind == "movie0_action_policy":
                    # Original carries B-frame composition offsets (ctts): the
                    # hook is documented to reject it; the canonical uniform720
                    # prepared pack transcodes with libx264 -bf 0 (agent-47 F3).
                    h0 = hook_entry["frames"].get("0", {})
                    check("movie_00: original ctts stream rejected by OpenH264 hook (expected)",
                          h0.get("returncode") == 4 and "composition offsets" in h0.get("stderr", ""),
                          h0.get("stderr"))
                entry["hook_probe"] = hook_entry
            report["movies"][tag] = entry

    report["summary"] = {
        "checks": len(checks),
        "passed": sum(1 for c in checks if c["ok"]),
        "failed": sum(1 for c in checks if not c["ok"]),
        "all_ok": all(c["ok"] for c in checks),
    }
    out_text = json.dumps(report, indent=2, sort_keys=False) + "\n"
    if args.out:
        out_path = pathlib.Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out_text, encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    for c in checks:
        if not c["ok"]:
            print("FAIL:", c["check"], c.get("detail"))
    return 0 if report["summary"]["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
