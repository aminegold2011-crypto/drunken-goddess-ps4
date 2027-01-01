#!/usr/bin/env python3
"""Decode reference PCM from original Drunken Goddess movies for fix05 tests.

fix05 (agent-10) movie-audio output tests check the port's grain feeder,
Ps4AudioOutClock device timeline and Ps4AudioRuntime callback bridge against
PCM decoded independently with FFmpeg from the ORIGINAL shipping movies.
The originals are packed in the UE5 paks under
C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Content\\Paks; extract the
loose mp4 files first with tools/video/extract_videos.py (this fleet stores
them under work\\orig_movies\\PUKEY_GODDESS_SHOT_TRICK\\Content\\Bacchus\\Movie).

This tool:
  * locates the original mp4 files, records their size + sha256;
  * decodes the first audio stream to raw interleaved signed 16-bit little
    endian stereo 48 kHz PCM with FFmpeg (`-f s16le -acodec pcm_s16le -ac 2
    -ar 48000`) - the exact input format of MovieAudioGrainFeeder;
  * checks the decoded frame count and sha256 against the expected goldens
    (measured on the original pack; all four audio movies are already AAC
    48 kHz stereo, so no resampling occurs);
  * verifies T_FAM_RULE_CUTIN.mp4 (movie 51) really has no audio stream;
  * writes manifest.json (originals, ffmpeg version, PCM hashes) and the PCM
    files into --out-dir (kept OUT of git: raw media is never committed).

Test binaries read the directory from DG_MOVIE_AUDIO_PCM_DIR:
  set DG_MOVIE_AUDIO_PCM_DIR=<out-dir>
  dg_movie_audio_tests.exe
  dg_movie_audio_runtime_tests.exe (root build with dg_audio)

Usage:
  python tools/ps4/fix05/agent10/extract_audio_pcm.py \
      --originals work\\orig_movies \
      --out-dir work\\pcm \
      --ffmpeg C:\\tools\\ffmpeg\\ffmpeg-master-latest-win64-gpl\\bin\\ffmpeg.exe
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

SAMPLE_RATE = 48000
CHANNELS = 2

# (output name, relative path under Content, expected frames, expected PCM sha256)
# Expected values were measured from the original shipping movies with
# FFmpeg N-131233; the three localized logos share identical audio.
AUDIO_CASES = [
    (
        "logo_en.s16le",
        "Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4",
        1_946_000,
        "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
    ),
    (
        "logo_jp.s16le",
        "Bacchus/Movie/Logo/T_PRERENDER_OP_JP.mp4",
        1_946_000,
        "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
    ),
    (
        "logo_sc.s16le",
        "Bacchus/Movie/Logo/T_PRERENDER_OP_SC.mp4",
        1_946_000,
        "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc",
    ),
    (
        "movie0.s16le",
        "Bacchus/Movie/Event/T_EVENT_010_090.mp4",
        52_000,
        "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c",
    ),
]

# Movie 51 in the catalog: video only, no audio track (wall-clock playback).
NO_AUDIO_CASES = [
    ("Bacchus/Movie/Fam/T_FAM_RULE_CUTIN.mp4", 0),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_content_root(originals: Path) -> Path:
    candidates = [
        originals,
        originals / "PUKEY_GODDESS_SHOT_TRICK" / "Content",
        originals / "Content",
        originals / "PUKEY_GODDESS_SHOT_TRICK",
    ]
    for cand in candidates:
        if (cand / "Bacchus" / "Movie").is_dir():
            return cand
    raise SystemExit(
        f"could not find Bacchus/Movie under {originals} "
        "(checked root, root/PUKEY_GODDESS_SHOT_TRICK/Content, root/Content). "
        "Extract the original movies first with tools/video/extract_videos.py "
        "from C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Content\\Paks."
    )


def find_ffmpeg(explicit: str | None) -> list[str]:
    if explicit:
        return [explicit]
    found = shutil.which("ffmpeg")
    if not found:
        raise SystemExit("ffmpeg not found on PATH; pass --ffmpeg <path>")
    return [found]


def find_ffprobe(ffmpeg_cmd: str) -> str | None:
    p = Path(ffmpeg_cmd)
    cand = p.with_name("ffprobe" + p.suffix)
    if cand.is_file():
        return str(cand)
    return shutil.which("ffprobe")


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--originals", default=r"work\orig_movies",
                    help="root holding PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie "
                         "extracted from the original paks (default: work\\orig_movies)")
    ap.add_argument("--out-dir", default="work/pcm",
                    help="directory for decoded .s16le PCM (default: work/pcm)")
    ap.add_argument("--ffmpeg", default=None, help="ffmpeg executable path")
    ap.add_argument("--manifest", default=None,
                    help="manifest path (default: <out-dir>/manifest.json)")
    args = ap.parse_args()

    originals = Path(args.originals)
    content = resolve_content_root(originals)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(args.manifest) if args.manifest else out_dir / "manifest.json"

    ffmpeg_list = find_ffmpeg(args.ffmpeg)
    ffmpeg = ffmpeg_list[0]
    ver = run([ffmpeg, "-version"])
    if ver.returncode != 0:
        raise SystemExit(f"ffmpeg -version failed: {ver.stderr.strip()}")
    ffmpeg_version = ver.stdout.splitlines()[0].strip()
    ffprobe = find_ffprobe(ffmpeg)

    failures = 0
    manifest: dict = {
        "tool": "tools/ps4/fix05/agent10/extract_audio_pcm.py",
        "ffmpeg": ffmpeg_version,
        "format": {
            "container": "raw",
            "codec": "pcm_s16le",
            "sampleRate": SAMPLE_RATE,
            "channels": CHANNELS,
            "interleaved": True,
        },
        "contentRoot": str(content),
        "cases": [],
        "noAudio": [],
    }

    for out_name, rel, expected_frames, expected_sha in AUDIO_CASES:
        src = content / rel
        if not src.is_file():
            print(f"[MISSING] {src}", file=sys.stderr)
            failures += 1
            continue
        dst = out_dir / out_name
        cmd = [
            ffmpeg, "-v", "error", "-y", "-i", str(src),
            "-map", "0:a:0", "-f", "s16le", "-acodec", "pcm_s16le",
            "-ac", str(CHANNELS), "-ar", str(SAMPLE_RATE), str(dst),
        ]
        res = run(cmd)
        if res.returncode != 0:
            print(f"[FAIL] ffmpeg {rel}: {res.stderr.strip()}", file=sys.stderr)
            failures += 1
            continue
        size = dst.stat().st_size
        frames = size // (CHANNELS * 2)
        if size % (CHANNELS * 2) != 0:
            print(f"[FAIL] {out_name}: byte size {size} not a multiple of 4")
            failures += 1
        pcm_sha = sha256_file(dst)
        src_sha = sha256_file(src)
        ok_frames = frames == expected_frames
        ok_sha = pcm_sha == expected_sha
        status = "OK" if (ok_frames and ok_sha) else "MISMATCH"
        if status != "OK":
            failures += 1
        case = {
            "output": out_name,
            "status": status,
            "original": rel,
            "originalBytes": src.stat().st_size,
            "originalSha256": src_sha,
            "frames": frames,
            "bytes": size,
            "durationSeconds": round(frames / SAMPLE_RATE, 6),
            "pcmSha256": pcm_sha,
            "expectedFrames": expected_frames,
            "expectedPcmSha256": expected_sha,
            "command": cmd,
        }
        # Verify the stream layout directly (all originals are 48 kHz stereo AAC).
        if ffprobe:
            probe = run([
                ffprobe, "-v", "error", "-select_streams", "a:0",
                "-show_entries", "stream=codec_name,sample_rate,channels",
                "-of", "json", str(src),
            ])
            if probe.returncode == 0:
                try:
                    streams = json.loads(probe.stdout).get("streams", [])
                except json.JSONDecodeError:
                    streams = []
                if streams:
                    case["originalAudioStream"] = streams[0]
                    if (int(streams[0].get("sample_rate", 0)) != SAMPLE_RATE or
                            int(streams[0].get("channels", 0)) != CHANNELS):
                        case["note"] = "original stream differs from 48k stereo; PCM was resampled"
        manifest["cases"].append(case)
        print(f"[{status}] {out_name}: frames={frames} sha256={pcm_sha} "
              f"(original {rel} {case['originalBytes']} B sha256={src_sha[:16]}..)")

    for rel, expected_streams in NO_AUDIO_CASES:
        src = content / rel
        if not src.is_file():
            print(f"[MISSING] {src}", file=sys.stderr)
            failures += 1
            continue
        audio_streams = None
        if ffprobe:
            probe = run([
                ffprobe, "-v", "error", "-select_streams", "a",
                "-show_entries", "stream=index", "-of", "json", str(src),
            ])
            if probe.returncode == 0:
                try:
                    audio_streams = len(json.loads(probe.stdout).get("streams", []))
                except json.JSONDecodeError:
                    audio_streams = None
        ok = audio_streams == expected_streams
        if not ok:
            failures += 1
        entry = {
            "status": "OK" if ok else "MISMATCH",
            "original": rel,
            "originalBytes": src.stat().st_size,
            "originalSha256": sha256_file(src),
            "audioStreams": audio_streams,
            "expectedAudioStreams": expected_streams,
        }
        manifest["noAudio"].append(entry)
        print(f"[{entry['status']}] {rel}: audioStreams={audio_streams} "
              f"(expected {expected_streams}) sha256={entry['originalSha256'][:16]}..")

    manifest["failures"] = failures
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
    print(f"manifest: {manifest_path} failures={failures}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
