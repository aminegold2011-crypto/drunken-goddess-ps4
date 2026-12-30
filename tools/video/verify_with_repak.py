#!/usr/bin/env python3
"""Independent cross-check of the extracted video manifest using ``repak``.

``repak`` is a third-party Rust/Python UE pak reader (pip install repak).  The
main extractor (``extract_videos.py``) uses only the Python standard library;
this script re-reads every video directly from the pak with ``repak`` and
compares its SHA-256 against the committed manifest.  It is optional and is
not required to run the extractor or verify the extracted files.

Usage:
    python tools/video/verify_with_repak.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "analysis" / "video" / "extracted_manifest.json"
DEFAULT_CACHE = Path(os.environ.get("DGPS4_CACHE", r"C:\dgps4-cache"))
DEFAULT_PAK = (
    DEFAULT_CACHE
    / "original"
    / "PUKEY_GODDESS_SHOT_TRICK"
    / "Content"
    / "Paks"
    / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--pak", default=str(DEFAULT_PAK))
    args = ap.parse_args(argv)

    try:
        import repak
    except ImportError:
        print("repak is not installed (pip install repak); skipping independent pak check", file=sys.stderr)
        return 2

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    reader = repak.PakBuilder().reader(args.pak)
    pak_files = set(reader.files())
    errors = []
    checked = 0
    for v in manifest["videos"]:
        path = v["pak_path"]
        if path not in pak_files:
            errors.append("%s: not listed by repak" % path)
            continue
        data = reader.get(path)
        if len(data) != v["bytes"]:
            errors.append("%s: size %d != manifest %d" % (path, len(data), v["bytes"]))
        digest = hashlib.sha256(data).hexdigest()
        if digest != v["sha256"]:
            errors.append("%s: sha256 %s != manifest %s" % (path, digest, v["sha256"]))
        checked += 1
    repak_movies = sorted(f for f in pak_files if f.lower().endswith(".mp4"))
    manifest_movies = sorted(v["pak_path"] for v in manifest["videos"])
    if repak_movies != manifest_movies:
        errors.append(
            "pak movie list differs from manifest (%d vs %d)" % (len(repak_movies), len(manifest_movies))
        )
    print("repak cross-check: %d/%d files match, %d errors" % (checked, len(manifest["videos"]), len(errors)))
    for e in errors[:20]:
        print("  ERROR:", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
