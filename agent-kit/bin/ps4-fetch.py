#!/usr/bin/env python3
"""Fetch and unpack the canonical original Drunken Goddess Reflux UE5 core files.

The original archive is mirrored as a public GitHub release asset on the main
project repository so every Windows/Linux fleet agent can populate a local
cache without using expiring file hosts. Nothing downloaded here is committed
to git; extracted originals live under C:\\dgps4-cache by default.

Usage:
  python bin/ps4-fetch.py ensure
  python bin/ps4-fetch.py locate
  python bin/ps4-fetch.py ensure --cache D:\\dgps4-cache --force
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

RELEASE_URL = (
    "https://github.com/aminegold2011-crypto/drunken-goddess-ps4/"
    "releases/download/originals/original-ue5-core.zip"
)
ZIP_NAME = "original-ue5-core.zip"
EXPECTED_ZIP_BYTES = 1195412703
EXPECTED_ZIP_SHA256 = "221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7"
MARKER = ".dgps4-core-ready-v1"
KEY_FILES = (
    "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
)


def default_cache() -> Path:
    if os.name == "nt":
        return Path(r"C:\dgps4-cache")
    env = os.environ.get("DG_CACHE_DIR")
    if env:
        return Path(env)
    return Path.home() / ".cache" / "dgps4"


def sha256_file(path: Path, progress=False) -> str:
    h = hashlib.sha256()
    done = 0
    last = time.time()
    with path.open("rb") as f:
        while True:
            b = f.read(8 * 1024 * 1024)
            if not b:
                break
            h.update(b)
            done += len(b)
            if progress and time.time() - last > 5:
                print(f"  verifying {done / 1e6:.0f} MB", flush=True)
                last = time.time()
    return h.hexdigest()


def download(url: str, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    if part.exists():
        part.unlink()
    req = urllib.request.Request(url, headers={"User-Agent": "dgps4-fleet-agent"})
    t0 = time.time()
    done = 0
    last = t0
    with urllib.request.urlopen(req, timeout=120) as resp, part.open("wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        while True:
            b = resp.read(4 * 1024 * 1024)
            if not b:
                break
            out.write(b)
            done += len(b)
            if time.time() - last > 10:
                mbps = done / 1e6 / max(0.1, time.time() - t0)
                print(f"  downloaded {done / 1e6:.0f}/{total / 1e6:.0f} MB ({mbps:.1f} MB/s)", flush=True)
                last = time.time()
    part.replace(dest)
    print(f"Downloaded {dest} ({dest.stat().st_size} bytes in {time.time() - t0:.0f}s)", flush=True)


def core_ready(extract_dir: Path) -> bool:
    marker = extract_dir / MARKER
    if not marker.exists():
        return False
    return all((extract_dir / k).exists() for k in KEY_FILES)


def extract_core(zip_path: Path, extract_dir: Path):
    extract_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    n = 0
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            # The archive was built from the 'Drunken Goddess Reflux' directory;
            # reject absolute/traversal paths defensively.
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or ".." in Path(name).parts:
                raise RuntimeError(f"unsafe zip member: {info.filename}")
            z.extract(info, extract_dir)
            n += 1
            if n % 50 == 0:
                print(f"  extracted {n} files", flush=True)
    (extract_dir / MARKER).write_text("original-ue5-core.zip " + EXPECTED_ZIP_SHA256 + "\n", encoding="utf-8")
    print(f"Extracted {n} files into {extract_dir} in {time.time() - t0:.0f}s", flush=True)


def cmd_ensure(args):
    cache = Path(args.cache) if args.cache else default_cache()
    zip_path = cache / ZIP_NAME
    extract_dir = cache / "original"
    if core_ready(extract_dir) and not args.force:
        print(f"CORE READY: {extract_dir}")
        print(f"Game root: {extract_dir / 'PUKEY_GODDESS_SHOT_TRICK'}")
        return 0
    if args.force and zip_path.exists():
        zip_path.unlink()
    if not zip_path.exists() or zip_path.stat().st_size != EXPECTED_ZIP_BYTES:
        print(f"Downloading original UE5 core asset from {RELEASE_URL}", flush=True)
        download(RELEASE_URL, zip_path)
    actual_size = zip_path.stat().st_size
    if actual_size != EXPECTED_ZIP_BYTES:
        print(f"ERROR: size mismatch for {zip_path}: {actual_size} != {EXPECTED_ZIP_BYTES}", file=sys.stderr)
        return 1
    digest = sha256_file(zip_path, progress=True)
    if digest != EXPECTED_ZIP_SHA256:
        print(f"ERROR: sha256 mismatch for {zip_path}: {digest} != {EXPECTED_ZIP_SHA256}", file=sys.stderr)
        return 1
    print("SHA256 verified.", flush=True)
    extract_core(zip_path, extract_dir)
    # The runner VM has limited disk; keep only the extracted tree. A future runner
    # re-downloads the public release asset (or restores the checkpoint cache).
    try:
        zip_path.unlink()
        print(f"Removed {zip_path} after extraction to save disk space.", flush=True)
    except OSError as e:
        print(f"Warning: could not remove {zip_path}: {e}", flush=True)
    print(f"CORE READY: {extract_dir}")
    print(f"Game root: {extract_dir / 'PUKEY_GODDESS_SHOT_TRICK'}")
    return 0


def cmd_locate(args):
    cache = Path(args.cache) if args.cache else default_cache()
    extract_dir = cache / "original"
    print(f"cache={cache}")
    print(f"zip={cache / ZIP_NAME}")
    print(f"extracted={extract_dir}")
    print(f"game_root={extract_dir / 'PUKEY_GODDESS_SHOT_TRICK'}")
    print(f"ready={'yes' if core_ready(extract_dir) else 'no'}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Fetch canonical original Drunken Goddess UE5 core files")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("ensure")
    sp.add_argument("--cache", default="")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(fn=cmd_ensure)
    sp = sub.add_parser("locate")
    sp.add_argument("--cache", default="")
    sp.set_defaults(fn=cmd_locate)
    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
