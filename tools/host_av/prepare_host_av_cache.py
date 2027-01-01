#!/usr/bin/env python3
"""prepare_host_av_cache.py - stage real converted assets for the host A/V player.

The committed repository never contains original or converted game media. This
tool downloads a verified subset of the `bundle-uniform720-v1` GitHub release
into a local cache (default `C:/dgps4-cache/host_av`) laid out exactly like an
AssetRegistry asset root plus the prepared-movie app0 root expected by
`analysis/video/prepared_movies_manifest.json`:

  <cache>/manifest.json                 release asset manifest (dg.asset-manifest/1)
  <cache>/packs/audio.dgpack            6 ME PCM tracks (5,059,540 B)
  <cache>/packs/audio_se.dgpack         144 SE PCM clips (59,436,256 B)
  <cache>/packs/audio_bgm.dgpack        31 streaming BGM tracks (566,989,288 B)
  <cache>/packs/audio_voice.dgpack      709 voice clips (358,782,048 B)
  <cache>/video/movie_XX.mp4            AssetRegistry loose video path
  <cache>/app0/movies/movie_XX.mp4      prepared-movie app0 root (hardlink/copy)

Every downloaded file is verified against the size and SHA-256 recorded in the
release manifest / pack table before it is moved into place. Release assets are
stored at the release root (`audio.dgpack`, `movie_00.mp4`), while the asset
manifest uses the canonical paths above; this tool performs that mapping.

Usage:
  python tools/host_av/prepare_host_av_cache.py \
      --cache-dir C:/dgps4-cache/host_av \
      --packs audio,audio_se,audio_bgm,audio_voice \
      --movies 00,01,04,51

  python tools/host_av/prepare_host_av_cache.py --cache-dir ... --packs all --movies all
  python tools/host_av/prepare_host_av_cache.py --cache-dir ... --verify-only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

DEFAULT_RELEASE = "bundle-uniform720-v1"
REPO = "aminegold2011-crypto/drunken-goddess-ps4"
ALL_PACKS = ("core", "data", "fonts", "ui", "audio", "audio_bgm", "audio_se",
             "audio_voice", "textures", "misc")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def download_url(release: str, name: str) -> str:
    return (f"https://github.com/{REPO}/releases/download/"
            f"{release}/{name}")


def http_download(url: str, dst: Path, expected_size: int | None,
                  expected_sha: str | None, label: str) -> str:
    """Download url to dst atomically, verifying size and SHA-256.

    Returns "cached" when dst already matched, "downloaded" otherwise.
    """
    if dst.exists():
        if expected_size is not None and dst.stat().st_size != expected_size:
            pass  # stale/partial; re-download
        elif expected_sha and sha256_file(dst) != expected_sha:
            pass
        else:
            return "cached"
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=dst.name + ".", suffix=".part",
                                    dir=str(dst.parent))
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "dgps4-host-av/1.0"})
        h = hashlib.sha256()
        total = 0
        with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as out:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)
                h.update(chunk)
                total += len(chunk)
        if expected_size is not None and total != expected_size:
            raise RuntimeError(f"{label}: size {total} != manifest size {expected_size}")
        digest = h.hexdigest()
        if expected_sha and digest != expected_sha:
            raise RuntimeError(f"{label}: sha256 {digest} != manifest {expected_sha}")
        os.replace(tmp, dst)
        return f"downloaded({total} B, sha256={digest})"
    finally:
        if tmp.exists():
            tmp.unlink()


def ensure_movie_alias(app0_path: Path, movie_path: Path) -> None:
    """Hardlink (fallback copy) video/movie_XX.mp4 to app0/movies/movie_XX.mp4."""
    app0_path.parent.mkdir(parents=True, exist_ok=True)
    if app0_path.exists():
        if app0_path.stat().st_size == movie_path.stat().st_size:
            return
        app0_path.unlink()
    try:
        os.link(movie_path, app0_path)
    except OSError:
        shutil.copy2(movie_path, app0_path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache-dir", default=r"C:/dgps4-cache/host_av")
    ap.add_argument("--release", default=DEFAULT_RELEASE)
    ap.add_argument("--packs", default="audio,audio_se",
                    help="comma list of pack ids, or 'all', or 'none'")
    ap.add_argument("--movies", default="00,01,04,51",
                    help="comma list of 2-digit movie indices, or 'all', or 'none'")
    ap.add_argument("--manifest-only", action="store_true",
                    help="do not download packs/movies")
    ap.add_argument("--verify-only", action="store_true",
                    help="verify already-staged files, no downloads")
    ap.add_argument("--json", action="store_true", help="print JSON summary")
    args = ap.parse_args(argv)

    cache = Path(args.cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    manifest_path = cache / "manifest.json"

    # 1. Manifest (small, always fetched from the release unless cached).
    if args.verify_only and not manifest_path.exists():
        print(f"error: {manifest_path} missing for --verify-only", file=sys.stderr)
        return 2
    if manifest_path.exists() and not manifest_path.with_name(".manifest.src").exists():
        # Locally staged before; trust existing file for verify-only; otherwise
        # re-download to pick up exact bytes (1.1 MB).
        pass
    if not args.verify_only:
        state = http_download(download_url(args.release, "manifest.json"),
                              manifest_path, None, None, "manifest.json")
    else:
        state = "verified"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    packs = {p["id"]: p for p in manifest["packs"]}
    videos = {int(e["path"].split("movie_")[1].split(".")[0]): e
              for e in manifest["entries"]
              if e["type"] == "video" and e["path"].startswith("video/movie_")}

    summary: dict = {
        "cache_dir": str(cache),
        "manifest": str(manifest_path),
        "manifest_bytes": manifest_path.stat().st_size,
        "manifest_sha256": sha256_file(manifest_path),
        "release": args.release,
        "packs": {},
        "movies": {},
        "verified": True,
        "errors": [],
    }

    # 2. Packs.
    if args.packs == "none":
        pack_ids: list[str] = []
    elif args.packs == "all":
        pack_ids = list(ALL_PACKS)
    else:
        pack_ids = [p.strip() for p in args.packs.split(",") if p.strip()]
    for pid in pack_ids:
        if pid not in packs:
            summary["errors"].append(f"unknown pack id {pid}")
            summary["verified"] = False
            continue
        pe = packs[pid]
        dst = cache / pe["path"]
        try:
            if args.verify_only:
                if not dst.exists():
                    raise RuntimeError("missing")
                if dst.stat().st_size != pe["bytes"]:
                    raise RuntimeError(f"size {dst.stat().st_size} != {pe['bytes']}")
                if sha256_file(dst) != pe["sha256"]:
                    raise RuntimeError("sha256 mismatch")
                state = "verified"
            elif args.manifest_only:
                continue
            else:
                state = http_download(download_url(args.release, f"{pid}.dgpack"),
                                      dst, pe["bytes"], pe["sha256"], pid)
            summary["packs"][pid] = {
                "path": str(dst), "bytes": pe["bytes"], "sha256": pe["sha256"],
                "state": state,
            }
        except Exception as exc:  # noqa: BLE001
            summary["errors"].append(f"pack {pid}: {exc}")
            summary["verified"] = False

    # 3. Movies.
    if args.movies == "none":
        movie_indices: list[int] = []
    elif args.movies == "all":
        movie_indices = sorted(videos)
    else:
        movie_indices = [int(x, 10) for x in args.movies.split(",") if x.strip()]
    for idx in movie_indices:
        if idx not in videos:
            summary["errors"].append(f"unknown movie index {idx}")
            summary["verified"] = False
            continue
        ve = videos[idx]
        dst = cache / ve["path"]
        app0 = cache / "app0" / "movies" / dst.name
        try:
            if args.verify_only:
                if not dst.exists():
                    raise RuntimeError("missing")
                if dst.stat().st_size != ve["size"]:
                    raise RuntimeError(f"size {dst.stat().st_size} != {ve['size']}")
                if sha256_file(dst) != ve["sha256"]:
                    raise RuntimeError("sha256 mismatch")
                if not app0.exists() or app0.stat().st_size != ve["size"]:
                    raise RuntimeError("app0 alias missing/size mismatch")
                state = "verified"
            elif args.manifest_only:
                continue
            else:
                state = http_download(download_url(args.release, dst.name),
                                      dst, ve["size"], ve["sha256"], dst.name)
                ensure_movie_alias(app0, dst)
            summary["movies"][f"{idx:02d}"] = {
                "path": str(dst), "app0_path": str(app0),
                "bytes": ve["size"], "sha256": ve["sha256"], "state": state,
            }
        except Exception as exc:  # noqa: BLE001
            summary["errors"].append(f"movie {idx:02d}: {exc}")
            summary["verified"] = False

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"cache: {cache}  manifest_sha256={summary['manifest_sha256']}")
        for pid, info in summary["packs"].items():
            print(f"pack  {pid:12s} {info['bytes']:>11d} B  {info['state']}  {info['sha256']}")
        for mid, info in summary["movies"].items():
            print(f"movie {mid}          {info['bytes']:>11d} B  {info['state']}  {info['sha256']}")
        if summary["errors"]:
            for err in summary["errors"]:
                print(f"error: {err}", file=sys.stderr)
        print("OK" if summary["verified"] else "FAILED")
    return 0 if summary["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
