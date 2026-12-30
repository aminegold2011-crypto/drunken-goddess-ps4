#!/usr/bin/env python3
"""Verify decoded WAV files against analysis/audio/extracted_manifest.json.

Task e03 (agent-38). Does not need the original game files or the Oodle/BINKA
DLLs: it validates the committed manifest and the decoded WAV tree.

Checks:
  * manifest required fields (path, source_asset, output_name, duration, sha256)
    and duration == frames / sample_rate
  * summary / by_category consistency with the per-asset records
  * every WAV exists, has a valid 44-byte RIFF/WAVE PCM s16le header matching
    the manifest (channels, sample rate, frames, bytes), and its SHA-256 matches
  * no missing or extra *.wav files under --decoded-dir
  * optional --stats: peak, RMS, clipped sample count, all-zero files
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "analysis" / "audio" / "extracted_manifest.json"
DEFAULT_DECODED_DIR = Path(r"C:\dgps4-cache\analysis\audio\decoded")
WAV_HEADER_SIZE = 44


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check_wav_header(data: bytes, rec: dict) -> list[str]:
    errs: list[str] = []
    if len(data) < WAV_HEADER_SIZE:
        return [f"{rec['path']}: shorter than WAV header"]
    (
        riff,
        riff_sz,
        wave,
        fmt,
        fmt_sz,
        tag,
        ch,
        sr,
        byte_rate,
        block_align,
        bits,
        dat,
        dat_sz,
    ) = struct.unpack_from("<4sI4s4sIHHIIHH4sI", data, 0)
    exp_data = rec["frames"] * rec["channels"] * 2
    if riff != b"RIFF" or wave != b"WAVE" or fmt != b"fmt " or dat != b"data":
        errs.append(f"{rec['path']}: bad RIFF/WAVE chunk tags")
    if fmt_sz != 16 or tag != 1 or bits != 16:
        errs.append(f"{rec['path']}: not PCM16 (fmt_sz={fmt_sz}, tag={tag}, bits={bits})")
    if ch != rec["channels"] or sr != rec["sample_rate"]:
        errs.append(
            f"{rec['path']}: header ch/sr {ch}/{sr} != manifest "
            f"{rec['channels']}/{rec['sample_rate']}"
        )
    if byte_rate != sr * ch * 2 or block_align != ch * 2:
        errs.append(f"{rec['path']}: bad byte_rate/block_align")
    if dat_sz != exp_data:
        errs.append(f"{rec['path']}: data size {dat_sz} != expected {exp_data}")
    if riff_sz != 36 + exp_data:
        errs.append(f"{rec['path']}: RIFF size {riff_sz} != {36 + exp_data}")
    if len(data) != WAV_HEADER_SIZE + exp_data or rec["bytes"] != len(data):
        errs.append(
            f"{rec['path']}: file size {len(data)} / manifest {rec['bytes']} "
            f"!= {WAV_HEADER_SIZE + exp_data}"
        )
    return errs


def waveform_stats(pcm: bytes):
    """Return (peak_abs, rms, clipped_samples, nonzero_samples, n_samples)."""
    n = len(pcm) // 2
    try:
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            import audioop

            peak = audioop.max(pcm, 2)
            rms = audioop.rms(pcm, 2)
        samples = struct.unpack(f"<{n}h", pcm)
        clipped = samples.count(32767) + samples.count(-32768)
        nonzero = n - samples.count(0)
        return peak, rms, clipped, nonzero, n
    except Exception:
        # Python 3.13+: audioop removed; slower pure-Python fallback.
        import array

        samples = array.array("h")
        samples.frombytes(pcm)
        if sys.byteorder != "little":
            samples.byteswap()
        peak = 0
        s2 = 0
        clipped = 0
        nonzero = 0
        for v in samples:
            av = -v if v < 0 else v
            if av > peak:
                peak = av
            if av >= 32767:
                clipped += 1
            if v:
                nonzero += 1
            s2 += v * v
        return peak, int(math.isqrt(s2 // n)) if n else 0, clipped, nonzero, n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--decoded-dir", default=str(DEFAULT_DECODED_DIR))
    ap.add_argument("--stats", action="store_true", help="Compute waveform statistics")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    manifest_path = Path(args.manifest)
    out_dir = Path(args.decoded_dir)
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    assets = m["assets"]
    problems: list[str] = []

    req = ["path", "source_asset", "output_name", "duration", "sha256"]
    for rec in assets:
        for k in req:
            if k not in rec or rec[k] in (None, ""):
                problems.append(f"{rec.get('path', '?')}: missing manifest field {k}")
        if abs(rec["duration"] - rec["frames"] / rec["sample_rate"]) > 1e-9:
            problems.append(f"{rec['path']}: duration != frames / sample_rate")
        if rec["output_name"] != Path(rec["path"]).name:
            problems.append(f"{rec['path']}: output_name mismatch")

    expected = {r["path"] for r in assets}
    on_disk = sorted(out_dir.rglob("*.wav"))
    actual = {str(p.relative_to(out_dir)).replace("\\", "/") for p in on_disk}
    for rel in sorted(expected - actual)[:20]:
        problems.append(f"missing WAV: {rel}")
    for rel in sorted(actual - expected)[:20]:
        problems.append(f"unexpected WAV: {rel}")

    sha_ok = 0
    peak_global = 0
    clipped_total = 0
    clipped_files = 0
    zero_files: list[str] = []
    sum_sq = 0
    total_samples = 0
    for rec in assets:
        p = out_dir / Path(rec["path"])
        if not p.is_file():
            continue
        data = p.read_bytes()
        problems.extend(check_wav_header(data, rec))
        h = hashlib.sha256(data).hexdigest()
        if h == rec["sha256"]:
            sha_ok += 1
        else:
            problems.append(f"{rec['path']}: sha256 {h} != manifest {rec['sha256']}")
        if args.stats:
            peak, rms, clip, nonzero, n = waveform_stats(data[WAV_HEADER_SIZE:])
            peak_global = max(peak_global, peak)
            clipped_total += clip
            if clip:
                clipped_files += 1
            if nonzero == 0:
                zero_files.append(rec["path"])
            sum_sq += rms * rms * n
            total_samples += n

    # Summary consistency
    s = m["summary"]
    if s["file_count"] != len(assets):
        problems.append(f"summary.file_count {s['file_count']} != {len(assets)}")
    if s["total_bytes"] != sum(r["bytes"] for r in assets):
        problems.append("summary.total_bytes mismatch")
    if s["total_frames"] != sum(r["frames"] for r in assets):
        problems.append("summary.total_frames mismatch")
    if abs(s["total_duration_seconds"] - sum(r["duration"] for r in assets)) > 1e-6:
        problems.append("summary.total_duration_seconds mismatch")
    if m["extraction"]["stale_wav_files_in_out_dir"]:
        problems.append(
            f"manifest lists stale WAVs: {m['extraction']['stale_wav_files_in_out_dir']}"
        )
    if s["failure_count"] != 0:
        problems.append(f"manifest has {s['failure_count']} failures")

    cats: dict[str, dict] = defaultdict(
        lambda: {"files": 0, "duration": 0.0, "bytes": 0, "frames": 0, "channels": Counter(), "rates": Counter()}
    )
    for r in assets:
        c = cats[r["category"]]
        c["files"] += 1
        c["duration"] += r["duration"]
        c["bytes"] += r["bytes"]
        c["frames"] += r["frames"]
        c["channels"][r["channels"]] += 1
        c["rates"][r["sample_rate"]] += 1
    for cat, c in cats.items():
        sc = s["by_category"].get(cat)
        if not sc:
            problems.append(f"category {cat} missing from summary.by_category")
            continue
        if (
            sc["files"] != c["files"]
            or sc["bytes"] != c["bytes"]
            or sc["frames"] != c["frames"]
            or abs(sc["duration_seconds"] - c["duration"]) > 1e-6
        ):
            problems.append(f"summary.by_category[{cat}] mismatch")

    if not args.quiet:
        print(f"manifest: {manifest_path} ({manifest_path.stat().st_size} bytes, sha256={sha256_file(manifest_path)})")
        print(f"decoded dir: {out_dir}")
        print(f"wav files on disk: {len(on_disk)}; manifest assets: {len(assets)}")
        print(f"sha256 matched: {sha_ok}/{len(assets)}")
        for cat in sorted(cats):
            c = cats[cat]
            print(
                f"  {cat}: {c['files']} files, {c['duration']:.3f}s, {c['bytes']} B, "
                f"channels={dict(sorted(c['channels'].items()))}, rates={dict(sorted(c['rates'].items()))}"
            )
        if args.stats and total_samples:
            print(
                f"waveform stats: peak={peak_global}, global RMS={math.sqrt(sum_sq / total_samples):.3f} LSB, "
                f"clipped samples={clipped_total} in {clipped_files} files, all-zero files={len(zero_files)}"
            )
    if problems:
        print(f"FAILED: {len(problems)} problem(s)", file=sys.stderr)
        for p in problems[:50]:
            print(f"  {p}", file=sys.stderr)
        return 1
    print("OK: manifest and decoded WAV tree verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
