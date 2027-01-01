#!/usr/bin/env python3
"""fix05 helper (agent-48): end-to-end A/V playback parity orchestrator.

Compares the merged fix05 production playback path (RuntimeEngine boot logo
backend -> Ps4VideoPresentation -> Ps4VideoPresenter -> VideoService ->
MovieAudioPlayback + Ps4AudioOutClock + OpenH264 decode hook) against the
ORIGINAL shipping movies decoded independently with FFmpeg 9.1.

Inputs (never committed):
  --originals   directory holding the extracted original movie tree
                (PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/...; 5 movies
                used: 3 localized boot logos, movie0 T_EVENT_010_090.mp4,
                no-audio T_FAM_RULE_CUTIN.mp4)
  --test-exe    host build of dg_fix05_av_parity_tests
                (tests/ps4_app/fix05_av_parity_tests.cpp)
  --ffmpeg      FFmpeg executable (comparison oracle)

What it does:
  1. records size + sha256 + ffprobe stream facts and exact decoded video
     frame count for the 5 originals;
  2. extracts reference PCM with the shared agent-10 extractor
     (tools/ps4/fix05/agent10/extract_audio_pcm.py) into <parity-dir>/pcm/ and
     verifies the known 48 kHz stereo frame counts + SHA-256;
  3. extracts probe RGBA frames with FFmpeg (select by presentation order,
     BT.709 limited -> PC full range, matching the port's YUV conversion
     default) into <parity-dir>/frames/ and records sha256/range/non-black
     pixel counts;
  4. runs the test binary with DG_VIDEO_ORIGINAL_DIR and
     DG_FIX05_AV_PARITY_DIR, parses every av-parity / av-parity-pcm /
     av-parity-frame line and cross-checks the parsed values against the
     expected per-movie contract;
  5. writes a JSON evidence report and exits non-zero if any check failed.

Usage:
  python tools/video/fix05_agent48_av_parity.py \
      --originals C:/dgps4-cache/tools/orig_movies \
      --test-exe work/fix05-a48-build/bin/dg_fix05_av_parity_tests.exe \
      --parity-dir work/fix05-a48-parity \
      --json work/fix05-a48-logs/av_parity.json \
      --ffmpeg C:/dgps4-cache/tools/ffmpeg/ffmpeg-9.1-essentials_build/bin/ffmpeg.exe \
      --ffprobe C:/dgps4-cache/tools/ffmpeg/ffmpeg-9.1-essentials_build/bin/ffprobe.exe
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import time

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
EXTRACT_AUDIO_TOOL = (
    REPO_ROOT / "tools" / "ps4" / "fix05" / "agent10" / "extract_audio_pcm.py"
)

SAMPLE_RATE = 48000
GRAIN_FRAMES = 256

# Probe frames are indexed in presentation order (0-based decoded frame).
CASES = [
    {
        "tag": "logo_en",
        "kind": "logo",
        "filename": "T_PRERENDER_OP_EN.mp4",
        "movie_index": 68,
        "has_audio": True,
        "frames": 973,
        "width": 1920,
        "height": 1080,
        "fps": "24/1",
        "duration": 40.541667,
        "pcm_frames": 1_946_000,
        "pcm_sha256": "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
        "mp4_sha256": "3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423",
        "probes": [0, 480, 972],
        "anchors": {
            "0": "32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df",
            "480": "e9f935f802aa023ddd901546325b2defa36687830f87d3a3d25a0345e204c669",
            "972": "d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99",
        },
    },
    {
        "tag": "logo_jp",
        "kind": "logo",
        "filename": "T_PRERENDER_OP_JP.mp4",
        "movie_index": 69,
        "has_audio": True,
        "frames": 973,
        "width": 1920,
        "height": 1080,
        "fps": "24/1",
        "duration": 40.541667,
        "pcm_frames": 1_946_000,
        "pcm_sha256": "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
        "mp4_sha256": "d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57",
        "probes": [0, 480, 972],
        "anchors": {
            "0": "7cc89743c67ac7b84158741e8bc99e04ae3c8a7ba9d6725ac934843fb2bcf9a8",
            "480": "8f0c0ee3014a3de1dbdc02a02189098562d7109d4e1a5c245716bb538725a03e",
            "972": "d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99",
        },
    },
    {
        "tag": "logo_sc",
        "kind": "logo",
        "filename": "T_PRERENDER_OP_SC.mp4",
        "movie_index": 70,
        "has_audio": True,
        "frames": 973,
        "width": 1920,
        "height": 1080,
        "fps": "24/1",
        "duration": 40.541667,
        "pcm_frames": 1_946_000,
        "pcm_sha256": "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
        "mp4_sha256": "a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a",
        "probes": [0, 480, 972],
        "anchors": {
            "0": "d394675bcd16ef15b9c77764eb821c4521858da911d4a9958ff4a7ac7250386b",
            "480": "d12fdaf6e4437da374c623fa7820e0dfe3777e7d19f03059b85655ffa80fcf98",
            "972": "d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99",
        },
    },
    {
        "tag": "movie0",
        "kind": "movie0_action_copy",
        "filename": "T_EVENT_010_090.mp4",
        "movie_index": 0,
        "has_audio": True,
        "frames": 26,
        "width": 1320,
        "height": 600,
        "fps": "24/1",
        "duration": 1.083333,
        "pcm_frames": 52_000,
        "pcm_sha256": "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c",
        "mp4_sha256": "6a3a400293abac597c005ab48116e9380af06002ffadc2f872a149e7b6a6e68d",
        "probes": [0, 1, 5, 12, 25],
        "anchors": {},
    },
    {
        "tag": "cutin",
        "kind": "no_audio_cutin",
        "filename": "T_FAM_RULE_CUTIN.mp4",
        "movie_index": 51,
        "has_audio": False,
        "frames": 42,
        "width": 1920,
        "height": 1080,
        "fps": "24/1",
        "duration": 1.75,
        "pcm_frames": 0,
        "pcm_sha256": None,
        "mp4_sha256": "0e528c17f39fa6115fa473a7fffd34d618ccd53f2f9773d437017833639cf604",
        "probes": [0, 20, 41],
        "anchors": {},
    },
]

BOOT_CASE = {
    "tag": "boot_logo_en",
    "base_tag": "logo_en",
    "frames": 973,
    "pcm_frames": 1_946_000,
    "pcm_sha256": CASES[0]["pcm_sha256"],
    "surface_pixels": 64 * 36,
}

CASE_BY_TAG = {c["tag"]: c for c in CASES}
EXPECTED_MAX_PCM_DIFF_LSB = 8.0
EXPECTED_MIN_PCM_SNR_DB = 75.0
EXPECTED_MIN_FRAME_PSNR_DB = 40.0


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_bytes(cmd: list[str], timeout: float | None = None,
              env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, env=env)


def tool_version(exe: str) -> str:
    try:
        res = run_bytes([exe, "-version"], timeout=30)
    except OSError as exc:
        return f"unavailable: {exc}"
    if res.returncode != 0:
        return f"error rc={res.returncode}: {res.stderr.decode(errors='replace')[:200]}"
    return res.stdout.decode(errors="replace").splitlines()[0].strip()


def find_movie(originals_root: pathlib.Path, filename: str) -> pathlib.Path | None:
    for dirpath, dirnames, filenames in os.walk(originals_root):
        dirnames.sort()
        if filename in filenames:
            return pathlib.Path(dirpath) / filename
    return None


def ffprobe_json(ffprobe: str, path: pathlib.Path) -> dict:
    res = run_bytes([ffprobe, "-v", "error", "-show_streams", "-show_format",
                     "-of", "json", str(path)], timeout=120)
    if res.returncode != 0:
        raise RuntimeError(
            f"ffprobe failed for {path}: "
            f"{res.stderr.decode(errors='replace').strip()}")
    return json.loads(res.stdout.decode())


def count_video_frames(ffprobe: str, path: pathlib.Path) -> int:
    res = run_bytes([ffprobe, "-v", "error", "-select_streams", "v:0",
                     "-count_frames", "-show_entries", "stream=nb_read_frames",
                     "-of", "default=nw=1:nk=1", str(path)], timeout=300)
    if res.returncode != 0:
        raise RuntimeError(
            f"ffprobe -count_frames failed for {path}: "
            f"{res.stderr.decode(errors='replace').strip()}")
    return int(res.stdout.decode().strip())


def extract_frames(ffmpeg: str, path: pathlib.Path, probes: list[int],
                   width: int, height: int) -> tuple[list[bytes], list[str]]:
    select_expr = "+".join(f"eq(n\\,{n})" for n in probes)
    vf = (f"select='{select_expr}',"
          "scale=in_range=tv:in_color_matrix=bt709:out_range=pc,format=rgba")
    cmd = [ffmpeg, "-v", "error", "-i", str(path), "-vf", vf,
           "-fps_mode", "passthrough", "-pix_fmt", "rgba", "-f", "rawvideo",
           "pipe:1"]
    res = run_bytes(cmd, timeout=600)
    if res.returncode != 0:
        raise RuntimeError(
            f"ffmpeg frame extraction failed for {path}: "
            f"{res.stderr.decode(errors='replace').strip()}")
    frame_bytes = width * height * 4
    expected = frame_bytes * len(probes)
    if len(res.stdout) != expected:
        raise RuntimeError(
            f"ffmpeg frame extraction for {path}: got {len(res.stdout)} bytes, "
            f"expected {expected} ({len(probes)} frames of {frame_bytes})")
    frames = [res.stdout[i * frame_bytes:(i + 1) * frame_bytes]
              for i in range(len(probes))]
    return frames, cmd


def rgba_stats(data: bytes, width: int, height: int) -> dict:
    if not data:
        return {"bytes": 0, "min_channel": None, "max_channel": None,
                "nonblack_pixels": 0, "black_tail_rgb": False}
    nonblack = 0
    for i in range(0, len(data), 4):
        if data[i] or data[i + 1] or data[i + 2]:
            nonblack += 1
    return {
        "bytes": len(data),
        "width": width,
        "height": height,
        "min_channel": min(data),
        "max_channel": max(data),
        "nonblack_pixels": nonblack,
        "pixels": width * height,
        "all_black": nonblack == 0,
    }


def parse_kv(line: str, prefix: str) -> dict | None:
    if not line.startswith(prefix):
        return None
    out: dict[str, str] = {}
    for token in line[len(prefix):].strip().split():
        if "=" in token:
            key, value = token.split("=", 1)
            out[key] = value
    return out


def parse_test_output(stdout: str) -> dict:
    cases: dict[str, dict] = {}
    pcm: dict[str, dict] = {}
    frames: list[dict] = []
    summary = None
    for line in stdout.splitlines():
        kv = parse_kv(line, "av-parity:")
        if kv and "case" in kv:
            cases[kv["case"]] = kv
            continue
        kv = parse_kv(line, "av-parity-pcm:")
        if kv and "case" in kv:
            pcm[kv["case"]] = kv
            continue
        kv = parse_kv(line, "av-parity-frame:")
        if kv and "case" in kv and "frame" in kv:
            frames.append(kv)
            continue
        m = re.match(
            r"^dg_fix05_av_parity_tests: (PASS|FAIL) checks=(\d+) failures=(\d+)$",
            line.strip())
        if m:
            summary = {"status": m.group(1), "checks": int(m.group(2)),
                       "failures": int(m.group(3))}
    return {"cases": cases, "pcm": pcm, "frames": frames, "summary": summary}


def parse_inf_number(text: str | None) -> float:
    if text is None:
        return float("nan")
    if text.lower() in ("inf", "infinity", "+inf"):
        return math.inf
    try:
        return float(text)
    except ValueError:
        return float("nan")


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--originals", required=True,
                    help="root holding the extracted original movies")
    ap.add_argument("--test-exe", required=True,
                    help="dg_fix05_av_parity_tests executable")
    ap.add_argument("--parity-dir", required=True,
                    help="directory for FFmpeg PCM + RGBA goldens")
    ap.add_argument("--json", default="",
                    help="write the JSON evidence report here")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--ffprobe", default="ffprobe")
    ap.add_argument("--timeout", type=float, default=1800.0,
                    help="test binary timeout in seconds (default 1800)")
    ap.add_argument("--skip-extract", action="store_true",
                    help="reuse existing PCM/RGBA goldens in --parity-dir")
    args = ap.parse_args()

    originals = pathlib.Path(args.originals).resolve()
    test_exe = pathlib.Path(args.test_exe).resolve()
    parity_dir = pathlib.Path(args.parity_dir).resolve()
    pcm_dir = parity_dir / "pcm"
    frames_dir = parity_dir / "frames"
    pcm_dir.mkdir(parents=True, exist_ok=True)
    frames_dir.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []

    def check(name: str, ok: bool, detail=None) -> bool:
        entry: dict = {"check": name, "ok": bool(ok)}
        if detail is not None:
            entry["detail"] = detail
        checks.append(entry)
        return bool(ok)

    report: dict = {
        "schema": "dgps4.fix05.agent48.av_parity.v1",
        "helper": "agent-48",
        "task": "fix05",
        "tools": {
            "python": sys.version.split()[0],
            "ffmpeg": tool_version(args.ffmpeg),
            "ffprobe": tool_version(args.ffprobe),
            "test_exe": str(test_exe),
            "extract_audio_tool": str(EXTRACT_AUDIO_TOOL),
        },
        "originals_root": str(originals),
        "parity_dir": str(parity_dir),
        "movies": {},
        "pcm_goldens": {},
        "frame_goldens": {},
        "test": {},
        "parsed": {},
        "checks": checks,
    }

    if not originals.is_dir():
        check("originals root is a directory", False, str(originals))
        report["failures"] = len([c for c in checks if not c["ok"]])
        if args.json:
            pathlib.Path(args.json).parent.mkdir(parents=True, exist_ok=True)
            pathlib.Path(args.json).write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"originals root missing: {originals}", file=sys.stderr)
        return 1

    if not test_exe.is_file():
        check("test executable exists", False, str(test_exe))
        report["failures"] = len([c for c in checks if not c["ok"]])
        if args.json:
            pathlib.Path(args.json).parent.mkdir(parents=True, exist_ok=True)
            pathlib.Path(args.json).write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"test executable missing: {test_exe}", file=sys.stderr)
        return 1

    # ------------------------------------------------------------------
    # 1. Original movie facts (size, sha256, ffprobe, decoded frame count).
    # ------------------------------------------------------------------
    resolved_paths: dict[str, pathlib.Path] = {}
    for case in CASES:
        tag = case["tag"]
        path = find_movie(originals, case["filename"])
        if path is None:
            check(f"{tag}: original present", False, case["filename"])
            continue
        resolved_paths[tag] = path
        size = path.stat().st_size
        sha = sha256_file(path)
        entry = {
            "filename": case["filename"],
            "kind": case["kind"],
            "movie_index": case["movie_index"],
            "original_path": str(path),
            "original_bytes": size,
            "original_sha256": sha,
            "expected_sha256": case["mp4_sha256"],
        }
        check(f"{tag}: original present", True, str(path))
        check(f"{tag}: original sha256", sha == case["mp4_sha256"], sha)
        try:
            meta = ffprobe_json(args.ffprobe, path)
            vstreams = [s for s in meta["streams"]
                        if s.get("codec_type") == "video"]
            astreams = [s for s in meta["streams"]
                        if s.get("codec_type") == "audio"]
            entry["ffprobe"] = {
                "format": {k: meta["format"].get(k) for k in
                           ("format_name", "duration", "size", "bit_rate")},
                "video": [
                    {k: s.get(k) for k in
                     ("codec_name", "profile", "pix_fmt", "width", "height",
                      "r_frame_rate", "avg_frame_rate", "nb_frames",
                      "duration", "color_range", "color_space")}
                    for s in vstreams
                ],
                "audio": [
                    {k: s.get(k) for k in
                     ("codec_name", "profile", "sample_rate", "channels",
                      "channel_layout", "nb_frames", "duration")}
                    for s in astreams
                ],
            }
            v = vstreams[0] if vstreams else {}
            check(f"{tag}: one h264 video stream",
                  len(vstreams) == 1 and v.get("codec_name") == "h264",
                  len(vstreams))
            check(f"{tag}: video dimensions {case['width']}x{case['height']}",
                  int(v.get("width", 0)) == case["width"] and
                  int(v.get("height", 0)) == case["height"],
                  {"width": v.get("width"), "height": v.get("height")})
            check(f"{tag}: r_frame_rate {case['fps']}",
                  v.get("r_frame_rate") == case["fps"], v.get("r_frame_rate"))
            if case["has_audio"]:
                a = astreams[0] if astreams else {}
                check(f"{tag}: one aac 48k stereo audio stream",
                      len(astreams) == 1 and a.get("codec_name") == "aac" and
                      int(a.get("sample_rate", 0)) == SAMPLE_RATE and
                      int(a.get("channels", 0)) == 2,
                      {"codec": a.get("codec_name"),
                       "sample_rate": a.get("sample_rate"),
                       "channels": a.get("channels")})
            else:
                check(f"{tag}: no audio stream", len(astreams) == 0,
                      len(astreams))
            decoded = count_video_frames(args.ffprobe, path)
            entry["decoded_video_frame_count"] = decoded
            check(f"{tag}: decoded frame count {case['frames']}",
                  decoded == case["frames"], decoded)
        except Exception as exc:  # noqa: BLE001
            check(f"{tag}: ffprobe checks", False, str(exc))
        report["movies"][tag] = entry

    # ------------------------------------------------------------------
    # 2. Reference PCM goldens (shared agent-10 extractor).
    # ------------------------------------------------------------------
    pcm_manifest_path = parity_dir / "pcm_manifest.json"
    if not args.skip_extract:
        if not EXTRACT_AUDIO_TOOL.is_file():
            check("extract_audio_pcm.py present", False,
                  str(EXTRACT_AUDIO_TOOL))
        else:
            cmd = [sys.executable, str(EXTRACT_AUDIO_TOOL),
                   "--originals", str(originals),
                   "--out-dir", str(pcm_dir),
                   "--manifest", str(pcm_manifest_path),
                   "--ffmpeg", args.ffmpeg]
            res = run_bytes(cmd, timeout=600)
            stdout = res.stdout.decode(errors="replace")
            stderr = res.stderr.decode(errors="replace")
            report["extract_pcm"] = {
                "command": cmd, "returncode": res.returncode,
                "stdout": stdout, "stderr": stderr,
            }
            check("extract_audio_pcm.py rc == 0", res.returncode == 0,
                  stderr.strip()[:300])
    if pcm_manifest_path.is_file():
        try:
            report["extract_pcm_manifest"] = json.loads(
                pcm_manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            check("pcm_manifest.json parses", False, str(exc))

    for case in CASES:
        tag = case["tag"]
        pcm_path = pcm_dir / f"{tag}.s16le"
        entry: dict = {"path": str(pcm_path)}
        if case["has_audio"]:
            if pcm_path.is_file():
                data = pcm_path.read_bytes()
                frames = len(data) // 4
                sha = sha256_bytes(data)
                entry.update({
                    "exists": True, "bytes": len(data), "frames": frames,
                    "sha256": sha,
                    "expected_frames": case["pcm_frames"],
                    "expected_sha256": case["pcm_sha256"],
                    "duration_seconds": round(frames / SAMPLE_RATE, 6),
                })
                check(f"{tag}: golden PCM frames",
                      frames == case["pcm_frames"], frames)
                check(f"{tag}: golden PCM sha256",
                      sha == case["pcm_sha256"], sha)
            else:
                entry["exists"] = False
                check(f"{tag}: golden PCM present", False, str(pcm_path))
        else:
            exists = pcm_path.exists()
            entry.update({"exists": exists, "expected": "no audio track"})
            check(f"{tag}: no PCM golden for no-audio movie", not exists,
                  str(pcm_path))
        report["pcm_goldens"][tag] = entry

    # ------------------------------------------------------------------
    # 3. Reference RGBA frame goldens (FFmpeg presentation-order probes).
    # ------------------------------------------------------------------
    for case in CASES:
        tag = case["tag"]
        path = resolved_paths.get(tag)
        if path is None:
            continue
        case_frames: dict = {}
        frame_files_ok = True
        try:
            if args.skip_extract:
                probe_frames = []
                for index in case["probes"]:
                    fpath = frames_dir / f"{tag}_f{index}.rgba"
                    if not fpath.is_file():
                        frame_files_ok = False
                        check(f"{tag}: golden frame {index} present", False,
                              str(fpath))
                        probe_frames.append(b"")
                    else:
                        probe_frames.append(fpath.read_bytes())
                cmd_used = ["reused existing files in", str(frames_dir)]
            else:
                probe_frames, cmd_used = extract_frames(
                    args.ffmpeg, path, case["probes"],
                    case["width"], case["height"])
            expected_bytes = case["width"] * case["height"] * 4
            for index, data in zip(case["probes"], probe_frames):
                if not data:
                    continue
                fpath = frames_dir / f"{tag}_f{index}.rgba"
                if not args.skip_extract:
                    fpath.write_bytes(data)
                st = rgba_stats(data, case["width"], case["height"])
                st["sha256"] = sha256_bytes(data)
                st["path"] = str(fpath)
                case_frames[str(index)] = st
                check(f"{tag} frame {index}: {expected_bytes} RGBA bytes",
                      len(data) == expected_bytes, len(data))
                if tag.startswith("logo_") and index == 972:
                    check(f"{tag} frame 972: fade-to-black RGB",
                          st["nonblack_pixels"] == 0,
                          st["nonblack_pixels"])
                else:
                    check(f"{tag} frame {index}: non-black content",
                          st["nonblack_pixels"] > 0,
                          st["nonblack_pixels"])
            report["frame_goldens"][tag] = {
                "filter": "select='...',scale=in_range=tv:"
                          "in_color_matrix=bt709:out_range=pc,format=rgba",
                "command": cmd_used,
                "frames": case_frames,
            }
        except Exception as exc:  # noqa: BLE001
            frame_files_ok = False
            check(f"{tag}: FFmpeg frame extraction", False, str(exc))
            report["frame_goldens"][tag] = {"error": str(exc)}

    # ------------------------------------------------------------------
    # 4. Run the production-path A/V parity harness.
    # ------------------------------------------------------------------
    env = os.environ.copy()
    env["DG_VIDEO_ORIGINAL_DIR"] = str(originals)
    env["DG_FIX05_AV_PARITY_DIR"] = str(parity_dir)
    test_cmd = [str(test_exe)]
    start = time.time()
    try:
        res = run_bytes(test_cmd, timeout=args.timeout, env=env)
        elapsed = time.time() - start
        stdout = res.stdout.decode("utf-8", errors="replace")
        stderr = res.stderr.decode("utf-8", errors="replace")
        rc = res.returncode
    except subprocess.TimeoutExpired as exc:
        elapsed = time.time() - start
        stdout = (exc.stdout or b"").decode("utf-8", errors="replace")
        stderr = (exc.stderr or b"").decode("utf-8", errors="replace")
        rc = -999
        stderr += f"\nTIMEOUT after {args.timeout}s"
    report["test"] = {
        "command": test_cmd,
        "env": {"DG_VIDEO_ORIGINAL_DIR": str(originals),
                "DG_FIX05_AV_PARITY_DIR": str(parity_dir)},
        "returncode": rc,
        "elapsed_seconds": round(elapsed, 3),
        "stdout": stdout,
        "stderr": stderr,
    }
    check("test executable returncode == 0", rc == 0, rc)

    parsed = parse_test_output(stdout)
    report["parsed"] = parsed
    summary = parsed["summary"]
    check("test summary PASS",
          summary is not None and summary["status"] == "PASS" and
          summary["failures"] == 0,
          summary)

    # Per-case contract checks from parsed av-parity lines.
    expected_direct = {c["tag"] for c in CASES}
    for tag in expected_direct:
        case = CASE_BY_TAG[tag]
        kv = parsed["cases"].get(tag)
        if kv is None:
            check(f"{tag}: av-parity line present", False)
            continue
        check(f"{tag}: frames_presented == {case['frames']}",
              kv.get("frames_presented") == str(case["frames"]),
              kv.get("frames_presented"))
        check(f"{tag}: frames_dropped == 0",
              kv.get("frames_dropped") == "0", kv.get("frames_dropped"))
        check(f"{tag}: uploads == {case['frames']}",
              kv.get("uploads") == str(case["frames"]), kv.get("uploads"))
        check(f"{tag}: ends == 1", kv.get("ends") == "1", kv.get("ends"))
        check(f"{tag}: display_seq == {case['frames']}",
              kv.get("display_seq") == str(case["frames"]),
              kv.get("display_seq"))
        if case["has_audio"]:
            check(f"{tag}: audio-driven updates",
                  int(kv.get("audio_updates", "0")) > 0 and
                  kv.get("wall_updates") == "0" and
                  kv.get("fallback_updates") == "0",
                  {"audio": kv.get("audio_updates"),
                   "wall": kv.get("wall_updates"),
                   "fallback": kv.get("fallback_updates")})
            check(f"{tag}: presenter used the audio clock",
                  int(kv.get("presenter_audio_ticks", "0")) > 0 and
                  kv.get("presenter_wall_ticks") == "0",
                  {"audio": kv.get("presenter_audio_ticks"),
                   "wall": kv.get("presenter_wall_ticks")})
            check(f"{tag}: audio content frames == {case['pcm_frames']}",
                  kv.get("content_frames") == str(case["pcm_frames"]),
                  kv.get("content_frames"))
            frames_output = int(kv.get("frames_output", "0"))
            silence = int(kv.get("silence_frames", "-1"))
            check(f"{tag}: frames_output is a grain multiple and "
                  "silence == output - content",
                  frames_output > 0 and frames_output % GRAIN_FRAMES == 0 and
                  silence == frames_output - case["pcm_frames"],
                  {"frames_output": frames_output, "silence": silence})
            check(f"{tag}: at least one underrun padded grain",
                  int(kv.get("underrun_grains", "0")) >= 1,
                  kv.get("underrun_grains"))
            check(f"{tag}: max_drift_s < 0.05",
                  parse_inf_number(kv.get("max_drift_s")) < 0.05,
                  kv.get("max_drift_s"))
        else:
            check(f"{tag}: wall-driven updates, no audio clock",
                  kv.get("audio_updates") == "0" and
                  int(kv.get("wall_updates", "0")) > 0 and
                  kv.get("fallback_updates") == "0" and
                  kv.get("presenter_audio_ticks") == "0" and
                  kv.get("presenter_wall_ticks") == "0" and
                  kv.get("clock_s") == "0.000000",
                  {"audio": kv.get("audio_updates"),
                   "wall": kv.get("wall_updates"),
                   "fallback": kv.get("fallback_updates"),
                   "presenter_audio": kv.get("presenter_audio_ticks"),
                   "presenter_wall": kv.get("presenter_wall_ticks"),
                   "clock_s": kv.get("clock_s")})

    boot = parsed["cases"].get(BOOT_CASE["tag"])
    if boot is None:
        check("boot_logo_en: av-parity line present", False)
    else:
        check(f"boot_logo_en: frames_presented == {BOOT_CASE['frames']}",
              boot.get("frames_presented") == str(BOOT_CASE["frames"]),
              boot.get("frames_presented"))
        check("boot_logo_en: frames_dropped == 0",
              boot.get("frames_dropped") == "0", boot.get("frames_dropped"))
        check("boot_logo_en: ends == 1", boot.get("ends") == "1",
              boot.get("ends"))
        check("boot_logo_en: audio-driven updates through RuntimeEngine",
              int(boot.get("audio_updates", "0")) > 0 and
              boot.get("wall_updates") == "0" and
              boot.get("fallback_updates") == "0" and
              int(boot.get("presenter_audio_ticks", "0")) > 0 and
              boot.get("presenter_wall_ticks") == "0",
              {"audio": boot.get("audio_updates"),
               "wall": boot.get("wall_updates"),
               "fallback": boot.get("fallback_updates"),
               "presenter_audio": boot.get("presenter_audio_ticks"),
               "presenter_wall": boot.get("presenter_wall_ticks")})
        check("boot_logo_en: audio content frames == 1946000",
              boot.get("content_frames") == str(BOOT_CASE["pcm_frames"]),
              boot.get("content_frames"))
        check("boot_logo_en: mid-logo surface fully lit",
              boot.get("mid_nonblack") == str(BOOT_CASE["surface_pixels"]),
              boot.get("mid_nonblack"))
        check("boot_logo_en: final surface is the black tail frame",
              boot.get("final_nonblack") == "0",
              boot.get("final_nonblack"))
        mid_frame = boot.get("mid_frame", "")
        check("boot_logo_en: mid capture near frame 480",
              mid_frame.isdigit() and 480 <= int(mid_frame) <= 520,
              mid_frame)

    # PCM golden comparisons parsed from av-parity-pcm lines.
    expected_pcm_cases = {c["tag"] for c in CASES if c["has_audio"]}
    expected_pcm_cases.add(BOOT_CASE["tag"])
    check("PCM parity lines == expected cases",
          set(parsed["pcm"].keys()) == expected_pcm_cases,
          sorted(parsed["pcm"].keys()))
    for tag in sorted(expected_pcm_cases):
        kv = parsed["pcm"].get(tag)
        if kv is None:
            check(f"{tag}: PCM parity line present", False)
            continue
        if tag == BOOT_CASE["tag"]:
            expected_frames = BOOT_CASE["pcm_frames"]
            expected_sha = BOOT_CASE["pcm_sha256"]
        else:
            expected_frames = CASE_BY_TAG[tag]["pcm_frames"]
            expected_sha = CASE_BY_TAG[tag]["pcm_sha256"]
        max_diff = parse_inf_number(kv.get("max_diff_lsb"))
        snr = parse_inf_number(kv.get("snr_db"))
        check(f"{tag}: PCM compared frames == {expected_frames}",
              kv.get("compared_frames") == str(expected_frames) and
              kv.get("golden_frames") == str(expected_frames),
              {"compared": kv.get("compared_frames"),
               "golden": kv.get("golden_frames")})
        check(f"{tag}: PCM golden sha256",
              kv.get("golden_sha256") == expected_sha,
              kv.get("golden_sha256"))
        check(f"{tag}: PCM max diff <= {EXPECTED_MAX_PCM_DIFF_LSB} LSB",
              not math.isnan(max_diff) and
              max_diff <= EXPECTED_MAX_PCM_DIFF_LSB, kv.get("max_diff_lsb"))
        check(f"{tag}: PCM SNR >= {EXPECTED_MIN_PCM_SNR_DB} dB",
              math.isinf(snr) or
              (not math.isnan(snr) and snr >= EXPECTED_MIN_PCM_SNR_DB),
              kv.get("snr_db"))
        check(f"{tag}: PCM tail padding all zero",
              kv.get("tail_all_zero") == "1", kv.get("tail_all_zero"))
        rendered = int(kv.get("rendered_frames", "0"))
        tail = int(kv.get("tail_frames", "0"))
        check(f"{tag}: PCM tail_frames == rendered - golden",
              tail == rendered - expected_frames,
              {"rendered": rendered, "tail": tail})

    # Frame parity checks parsed from av-parity-frame lines.
    expected_frame_keys = set()
    for case in CASES:
        for index in case["probes"]:
            expected_frame_keys.add((case["tag"], str(index)))
    parsed_frame_keys = {(f["case"], f["frame"]) for f in parsed["frames"]}
    check("frame parity lines == expected probes",
          parsed_frame_keys == expected_frame_keys,
          {"got": len(parsed_frame_keys), "expected": len(expected_frame_keys)})
    for kv in parsed["frames"]:
        tag, idx = kv["case"], kv["frame"]
        case = CASE_BY_TAG.get(tag)
        if case is None:
            continue
        psnr = parse_inf_number(kv.get("psnr_db"))
        check(f"{tag} frame {idx}: PSNR >= {EXPECTED_MIN_FRAME_PSNR_DB} dB",
              math.isinf(psnr) or
              (not math.isnan(psnr) and psnr >= EXPECTED_MIN_FRAME_PSNR_DB),
              kv.get("psnr_db"))
        expected_bytes = case["width"] * case["height"] * 4
        check(f"{tag} frame {idx}: bytes == {expected_bytes}",
              kv.get("bytes") == str(expected_bytes), kv.get("bytes"))
        anchor = case["anchors"].get(idx)
        if anchor:
            check(f"{tag} frame {idx}: OpenH264 hook frame sha256 anchor",
                  kv.get("hook_sha256") == anchor, kv.get("hook_sha256"))
        golden = report["frame_goldens"].get(tag, {}).get("frames", {}).get(idx)
        if golden and "sha256" in golden:
            check(f"{tag} frame {idx}: test ffmpeg_sha256 matches golden file",
                  kv.get("ffmpeg_sha256") == golden["sha256"],
                  {"test": kv.get("ffmpeg_sha256"),
                   "golden": golden["sha256"]})

    failed = [c for c in checks if not c["ok"]]
    report["failures"] = len(failed)
    report["passed_checks"] = len(checks) - len(failed)
    report["total_checks"] = len(checks)

    if args.json:
        json_path = pathlib.Path(args.json)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(report, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
        print(f"json: {json_path}")

    for case in CASES:
        tag = case["tag"]
        kv = parsed["cases"].get(tag)
        if kv:
            print(f"[{tag}] presented={kv.get('frames_presented')} "
                  f"dropped={kv.get('frames_dropped')} "
                  f"uploads={kv.get('uploads')} ticks={kv.get('ticks')} "
                  f"audio_updates={kv.get('audio_updates')} "
                  f"wall_updates={kv.get('wall_updates')} "
                  f"fallback={kv.get('fallback_updates')} "
                  f"grains={kv.get('grains', '-')} "
                  f"surface={kv.get('surface', '-')}")
    if boot:
        print(f"[boot_logo_en] presented={boot.get('frames_presented')} "
              f"dropped={boot.get('frames_dropped')} "
              f"ticks={boot.get('ticks')} "
              f"audio_updates={boot.get('audio_updates')} "
              f"mid_frame={boot.get('mid_frame')} "
              f"mid_nonblack={boot.get('mid_nonblack')} "
              f"final_nonblack={boot.get('final_nonblack')}")
    for tag in sorted(expected_pcm_cases):
        kv = parsed["pcm"].get(tag)
        if kv:
            print(f"[pcm {tag}] compared={kv.get('compared_frames')} "
                  f"max_diff_lsb={kv.get('max_diff_lsb')} "
                  f"mean_abs_lsb={kv.get('mean_abs_lsb')} "
                  f"snr_db={kv.get('snr_db')} tail={kv.get('tail_frames')} "
                  f"tail_all_zero={kv.get('tail_all_zero')}")
    for kv in parsed["frames"]:
        print(f"[frame {kv['case']} f{kv['frame']}] "
              f"psnr_db={kv.get('psnr_db')} max_abs={kv.get('max_abs')} "
              f"mean_abs={kv.get('mean_abs')} identical={kv.get('identical')}")
    print(f"checks: {len(checks) - len(failed)}/{len(checks)} passed, "
          f"{len(failed)} failed")
    for c in failed:
        print(f"FAILED: {c['check']}: {c.get('detail')}", file=sys.stderr)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
