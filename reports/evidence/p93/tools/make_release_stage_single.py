#!/usr/bin/env python3
"""Owner a51 (p93): stage the single-file final release dir on a30 and run checks.

Creates <stage-dir> containing ONLY:
  * the one full .pkg (hardlinked from out when possible, else copied)
  * package-report.json, build-info.txt, reproduce.sh (copied from out)
  * release-manifest.json (schema dg.ps4-release-single/1, no split parts)
  * SHA256SUMS.txt (full_package comment + package + manifest + metadata hashes)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
META_FILES = ["package-report.json", "build-info.txt", "reproduce.sh"]
SCHEMA = "dg.ps4-release-single/1"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(8 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def main() -> int:
    out_dir = Path(sys.argv[1])
    stage = Path(sys.argv[2])
    pkg_src = out_dir / PKG_NAME
    if not pkg_src.is_file():
        print(f"ERROR: missing pkg {pkg_src}", file=sys.stderr)
        return 2
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    pkg_dst = stage / PKG_NAME
    try:
        os.link(pkg_src, pkg_dst)
        pkg_mode = "hardlink"
    except OSError:
        shutil.copy2(pkg_src, pkg_dst)
        pkg_mode = "copy"

    for name in META_FILES:
        shutil.copy2(out_dir / name, stage / name)

    pkg_bytes = pkg_dst.stat().st_size
    pkg_sha = sha256_file(pkg_dst)
    with pkg_dst.open("rb") as f:
        magic = f.read(4).hex()

    files = []
    for name in META_FILES:
        p = stage / name
        files.append({"name": name, "bytes": p.stat().st_size, "sha256": sha256_file(p)})

    manifest = {
        "schema": SCHEMA,
        "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "package": {
            "name": PKG_NAME,
            "bytes": pkg_bytes,
            "sha256": pkg_sha,
            "magic": magic,
        },
        "files": files,
    }
    manifest_path = stage / "release-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest_sha = sha256_file(manifest_path)

    lines = [
        f"# full_package={PKG_NAME} bytes={pkg_bytes} sha256={pkg_sha}",
        "# single-file release: ONE full .pkg, no split parts",
        f"{pkg_sha}  {PKG_NAME}",
    ]
    for rec in files:
        lines.append(f"{rec['sha256']}  {rec['name']}")
    lines.append(f"{manifest_sha}  release-manifest.json")
    (stage / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    summary = {
        "stage_dir": str(stage),
        "pkg_mode": pkg_mode,
        "pkg_name": PKG_NAME,
        "pkg_bytes": pkg_bytes,
        "pkg_sha256": pkg_sha,
        "pkg_magic": magic,
        "manifest_sha256": manifest_sha,
        "files": files,
        "stage_entries": sorted(p.name for p in stage.iterdir()),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
