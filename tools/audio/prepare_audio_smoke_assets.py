#!/usr/bin/env python3
"""Stage the real converted WAV subset used by the PS4 audio smoke (task p64).

Reads data/audio/audio_smoke_assets.json, verifies every selected WAV in the
decoded cache (sha256, byte size, RIFF/WAVE PCM16 header fields) and copies it
to <out>/wav/<wav_path>, then writes <out>/audio_smoke_assets.tsv which the
smoke binary (host and PS4 /app0 layout) reads at runtime.

The WAV files are original game media and must never be committed. The output
directory is a local build/staging directory (default build/audio_smoke_assets).

Usage:
  python tools/audio/prepare_audio_smoke_assets.py [--out DIR]
  python tools/audio/prepare_audio_smoke_assets.py --decoded-dir DIR --out DIR
  python tools/audio/prepare_audio_smoke_assets.py --verify-only [--out DIR]
  python tools/audio/prepare_audio_smoke_assets.py --tsv-only [--out DIR]
  python tools/audio/prepare_audio_smoke_assets.py --verify-tsv-only [--out DIR]

Decoded cache search order when --decoded-dir is omitted:
  1. $DG_AUDIO_SMOKE_REAL_DIR
  2. $DG_CACHE_DIR/analysis/audio/decoded (DG_CACHE_DIR defaults to
     C:/dgps4-cache on Windows, ~/.cache/dgps4 on other platforms)
  3. C:/dgps4-cache/analysis/audio/decoded
  4. <repo>/analysis/audio/decoded
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "data" / "audio" / "audio_smoke_assets.json"
DEFAULT_OUT = REPO_ROOT / "build" / "audio_smoke_assets"
TSV_COLUMNS = ("asset_id", "wav_path", "frames", "sample_rate", "channels", "bytes", "sha256")


class StageError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_wav_pcm16_header(path: Path) -> Tuple[int, int, int, int, int, int]:
    """Return (sample_rate, channels, bits, frames, data_bytes, file_bytes)."""
    data = path.read_bytes()
    if len(data) < 12 or data[0:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise StageError(f"{path}: not a RIFF/WAVE file")
    pos = 12
    fmt = None
    data_size = None
    while pos + 8 <= len(data):
        chunk_id = data[pos : pos + 4]
        chunk_size = struct.unpack_from("<I", data, pos + 4)[0]
        body = pos + 8
        if body + chunk_size > len(data):
            raise StageError(f"{path}: truncated {chunk_id!r} chunk")
        if chunk_id == b"fmt ":
            if chunk_size < 16:
                raise StageError(f"{path}: short fmt chunk ({chunk_size} bytes)")
            tag, channels, rate, _byte_rate, _block_align, bits = struct.unpack_from(
                "<HHIIHH", data, body
            )
            if tag != 1:
                raise StageError(f"{path}: expected PCM format tag 1, got {tag}")
            fmt = (channels, rate, bits)
        elif chunk_id == b"data":
            data_size = chunk_size
        pos = body + chunk_size + (chunk_size & 1)
    if fmt is None or data_size is None:
        raise StageError(f"{path}: missing fmt or data chunk")
    channels, rate, bits = fmt
    if bits != 16 or channels not in (1, 2):
        raise StageError(f"{path}: expected PCM16 mono/stereo, got {bits}-bit {channels}ch")
    frame_bytes = channels * 2
    if data_size % frame_bytes != 0:
        raise StageError(f"{path}: data chunk size {data_size} not frame aligned")
    return rate, channels, bits, data_size // frame_bytes, data_size, len(data)


def load_manifest(path: Path) -> Dict:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StageError(f"cannot read asset manifest {path}: {exc}") from exc
    if manifest.get("schema") != "dgps4.audio_smoke_assets/v1":
        raise StageError(f"{path}: unexpected schema {manifest.get('schema')!r}")
    assets = manifest.get("assets")
    if not isinstance(assets, list) or not assets:
        raise StageError(f"{path}: assets must be a non-empty list")
    seen = set()
    for asset in assets:
        for key in ("asset_id", "wav_path", "frames", "sample_rate", "channels", "bytes", "sha256"):
            if key not in asset:
                raise StageError(f"{path}: asset missing field {key!r}")
        if asset["asset_id"] in seen:
            raise StageError(f"{path}: duplicate asset_id {asset['asset_id']}")
        seen.add(asset["asset_id"])
        if len(asset["sha256"]) != 64:
            raise StageError(f"{path}: bad sha256 for {asset['asset_id']}")
    return manifest


def verify_source(asset: Dict, source_root: Path) -> Path:
    src = source_root / asset["wav_path"]
    if not src.is_file():
        raise StageError(f"missing decoded WAV for {asset['asset_id']}: {src}")
    size = src.stat().st_size
    if size != asset["bytes"]:
        raise StageError(
            f"{src}: size {size} != manifest bytes {asset['bytes']} for {asset['asset_id']}"
        )
    digest = sha256_file(src)
    if digest != asset["sha256"]:
        raise StageError(
            f"{src}: sha256 {digest} != manifest sha256 {asset['sha256']} "
            f"for {asset['asset_id']}"
        )
    rate, channels, bits, frames, data_bytes, file_bytes = parse_wav_pcm16_header(src)
    if (
        rate != asset["sample_rate"]
        or channels != asset["channels"]
        or frames != asset["frames"]
        or file_bytes != asset["bytes"]
    ):
        raise StageError(
            f"{src}: header mismatch for {asset['asset_id']}: "
            f"rate={rate} channels={channels} bits={bits} frames={frames} "
            f"data_bytes={data_bytes} file_bytes={file_bytes} "
            f"(manifest rate={asset['sample_rate']} channels={asset['channels']} "
            f"frames={asset['frames']} bytes={asset['bytes']})"
        )
    return src


def default_decoded_candidates() -> List[Path]:
    candidates: List[Path] = []
    env_dir = os.environ.get("DG_AUDIO_SMOKE_REAL_DIR")
    if env_dir:
        candidates.append(Path(env_dir))
    cache_dir = os.environ.get("DG_CACHE_DIR")
    if not cache_dir:
        cache_dir = r"C:\dgps4-cache" if os.name == "nt" else str(Path.home() / ".cache" / "dgps4")
    candidates.append(Path(cache_dir) / "analysis" / "audio" / "decoded")
    if Path(r"C:\dgps4-cache\analysis\audio\decoded") not in candidates:
        candidates.append(Path(r"C:\dgps4-cache\analysis\audio\decoded"))
    candidates.append(REPO_ROOT / "analysis" / "audio" / "decoded")
    return candidates


def resolve_decoded_dir(explicit: Optional[str]) -> Path:
    if explicit:
        path = Path(explicit)
        if not path.is_dir():
            raise StageError(f"--decoded-dir does not exist: {path}")
        return path
    tried = default_decoded_candidates()
    for candidate in tried:
        if candidate.is_dir():
            return candidate
    raise StageError(
        "no decoded WAV directory found; tried: "
        + ", ".join(str(p) for p in tried)
        + " (pass --decoded-dir or set DG_AUDIO_SMOKE_REAL_DIR)"
    )


def write_tsv(path: Path, assets: Sequence[Dict]) -> None:
    lines = [
        "# dgps4.audio_smoke_assets/v1 (generated by tools/audio/prepare_audio_smoke_assets.py)",
        "# asset_id\twav_path\tframes\tsample_rate\tchannels\tbytes\tsha256",
        "\t".join(TSV_COLUMNS),
    ]
    for asset in assets:
        lines.append(
            "\t".join(
                [
                    asset["asset_id"],
                    asset["wav_path"],
                    str(asset["frames"]),
                    str(asset["sample_rate"]),
                    str(asset["channels"]),
                    str(asset["bytes"]),
                    asset["sha256"],
                ]
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def read_tsv(path: Path) -> Dict[str, Dict[str, str]]:
    rows: Dict[str, Dict[str, str]] = {}
    header_seen = False
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if not header_seen:
            if tuple(fields) != TSV_COLUMNS:
                raise StageError(f"{path}:{lineno}: unexpected header {fields!r}")
            header_seen = True
            continue
        if len(fields) != len(TSV_COLUMNS):
            raise StageError(f"{path}:{lineno}: expected {len(TSV_COLUMNS)} columns")
        row = dict(zip(TSV_COLUMNS, fields))
        rows[row["asset_id"]] = row
    if not header_seen:
        raise StageError(f"{path}: missing column header")
    return rows


def stage(manifest: Dict, decoded_dir: Path, out_dir: Path) -> List[Dict]:
    assets = manifest["assets"]
    wav_subdir = manifest.get("wav_subdir", "wav")
    tsv_name = manifest.get("tsv_name", "audio_smoke_assets.tsv")
    wav_root = out_dir / wav_subdir
    wav_root.mkdir(parents=True, exist_ok=True)
    for asset in assets:
        src = verify_source(asset, decoded_dir)
        dst = wav_root / asset["wav_path"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        if dst.stat().st_size != asset["bytes"] or sha256_file(dst) != asset["sha256"]:
            raise StageError(f"staged copy {dst} failed sha256/bytes verification")
        print(
            f"staged {asset['asset_id']} path={asset['wav_path']} frames={asset['frames']} "
            f"rate={asset['sample_rate']} channels={asset['channels']} bytes={asset['bytes']} "
            f"sha256={asset['sha256']}"
        )
    tsv_path = out_dir / tsv_name
    write_tsv(tsv_path, assets)
    return assets


def verify_staged(manifest: Dict, out_dir: Path) -> None:
    assets = manifest["assets"]
    wav_subdir = manifest.get("wav_subdir", "wav")
    tsv_name = manifest.get("tsv_name", "audio_smoke_assets.tsv")
    tsv_path = out_dir / tsv_name
    if not tsv_path.is_file():
        raise StageError(f"missing staged TSV: {tsv_path}")
    rows = read_tsv(tsv_path)
    if len(rows) != len(assets):
        raise StageError(f"{tsv_path}: {len(rows)} rows, expected {len(assets)}")
    total_bytes = 0
    for asset in assets:
        row = rows.get(asset["asset_id"])
        if row is None:
            raise StageError(f"{tsv_path}: missing asset_id {asset['asset_id']}")
        expected_row = {
            "asset_id": asset["asset_id"],
            "wav_path": asset["wav_path"],
            "frames": str(asset["frames"]),
            "sample_rate": str(asset["sample_rate"]),
            "channels": str(asset["channels"]),
            "bytes": str(asset["bytes"]),
            "sha256": asset["sha256"],
        }
        if row != expected_row:
            raise StageError(f"{tsv_path}: row mismatch for {asset['asset_id']}: {row} != {expected_row}")
        wav = out_dir / wav_subdir / asset["wav_path"]
        if not wav.is_file():
            raise StageError(f"missing staged WAV: {wav}")
        if wav.stat().st_size != asset["bytes"]:
            raise StageError(f"{wav}: size {wav.stat().st_size} != {asset['bytes']}")
        digest = sha256_file(wav)
        if digest != asset["sha256"]:
            raise StageError(f"{wav}: sha256 {digest} != {asset['sha256']}")
        rate, channels, bits, frames, _data_bytes, _file_bytes = parse_wav_pcm16_header(wav)
        if (rate, channels, bits, frames) != (
            asset["sample_rate"],
            asset["channels"],
            16,
            asset["frames"],
        ):
            raise StageError(f"{wav}: header mismatch rate={rate} ch={channels} bits={bits} frames={frames}")
        total_bytes += asset["bytes"]
        print(f"verified {asset['asset_id']} path={wav_subdir}/{asset['wav_path']} bytes={asset['bytes']} sha256={digest}")
    print(f"verify_ok assets={len(assets)} total_wav_bytes={total_bytes} tsv={tsv_path}")


def verify_metadata_only(manifest: Dict, out_dir: Path) -> None:
    """Validate a metadata-only stage: exact TSV rows, and no WAV files staged."""
    assets = manifest["assets"]
    tsv_name = manifest.get("tsv_name", "audio_smoke_assets.tsv")
    wav_subdir = manifest.get("wav_subdir", "wav")
    tsv_path = out_dir / tsv_name
    if not tsv_path.is_file():
        raise StageError(f"missing staged TSV: {tsv_path}")
    rows = read_tsv(tsv_path)
    if len(rows) != len(assets):
        raise StageError(f"{tsv_path}: {len(rows)} rows, expected {len(assets)}")
    for asset in assets:
        row = rows.get(asset["asset_id"])
        if row is None:
            raise StageError(f"{tsv_path}: missing asset_id {asset['asset_id']}")
        expected_row = {
            "asset_id": asset["asset_id"],
            "wav_path": asset["wav_path"],
            "frames": str(asset["frames"]),
            "sample_rate": str(asset["sample_rate"]),
            "channels": str(asset["channels"]),
            "bytes": str(asset["bytes"]),
            "sha256": asset["sha256"],
        }
        if row != expected_row:
            raise StageError(f"{tsv_path}: row mismatch for {asset['asset_id']}: {row} != {expected_row}")
    wav_root = out_dir / wav_subdir
    wav_files = sorted(wav_root.rglob("*.wav")) if wav_root.is_dir() else []
    if wav_files:
        raise StageError(f"metadata-only stage unexpectedly contains WAV files: {wav_files[0]}")
    total_frames = sum(int(a["frames"]) for a in assets)
    total_bytes = sum(int(a["bytes"]) for a in assets)
    print(
        f"verify_metadata_ok assets={len(assets)} wavs=absent total_frames={total_frames} "
        f"total_wav_bytes={total_bytes} tsv={tsv_path}"
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="audio_smoke_assets.json path")
    parser.add_argument("--decoded-dir", default=None, help="root of the decoded WAV tree (BGM/, SE/, Voice/, ...)")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="staging asset directory (contains wav/ + TSV)")
    parser.add_argument("--verify-only", action="store_true", help="verify an existing staged directory, do not copy")
    parser.add_argument(
        "--verify-tsv-only",
        action="store_true",
        help="verify a metadata-only stage (exact TSV rows, no WAV files staged)",
    )
    parser.add_argument("--tsv-only", action="store_true", help="write only the TSV (metadata-only stage; no WAV copies)")
    args = parser.parse_args(argv)

    try:
        manifest = load_manifest(Path(args.manifest))
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        if args.verify_only:
            verify_staged(manifest, out_dir)
            return 0
        if args.verify_tsv_only:
            verify_metadata_only(manifest, out_dir)
            return 0
        if args.tsv_only:
            tsv_name = manifest.get("tsv_name", "audio_smoke_assets.tsv")
            (out_dir / manifest.get("wav_subdir", "wav")).mkdir(parents=True, exist_ok=True)
            write_tsv(out_dir / tsv_name, manifest["assets"])
            print(f"tsv_written path={out_dir / tsv_name} assets={len(manifest['assets'])} wavs=absent")
            return 0
        decoded_dir = resolve_decoded_dir(args.decoded_dir)
        print(f"decoded_dir={decoded_dir}")
        print(f"out_dir={out_dir}")
        assets = stage(manifest, decoded_dir, out_dir)
        verify_staged(manifest, out_dir)
        total = sum(a["bytes"] for a in assets)
        print(f"stage_ok assets={len(assets)} total_wav_bytes={total} out={out_dir}")
        return 0
    except StageError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
