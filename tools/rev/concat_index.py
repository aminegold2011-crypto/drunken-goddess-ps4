#!/usr/bin/env python3
"""Deterministically concatenate a split p01 index (or verify a single one).

Reads analysis/rev/index_manifest.json and emits the logical file for
<logical_name> (e.g. functions_index.jsonl) in manifest part order. Every part
and the reassembled bytes are checked against the manifest SHA-256.

Usage:
  python tools/rev/concat_index.py functions_index.jsonl > functions_index.jsonl
  python tools/rev/concat_index.py functions_index.jsonl --out /tmp/f.jsonl
  python tools/rev/concat_index.py --verify-all
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "analysis" / "rev" / "index_manifest.json"


def find_dataset(manifest: dict, name: str) -> dict:
    for ds in manifest["datasets"]:
        if ds["logical_name"] == name or ds["logical_name"].rsplit(".", 1)[0] == name:
            return ds
    raise KeyError(f"dataset not found in manifest: {name}")


def read_dataset(ds: dict, base_dir: Path) -> bytes:
    chunks = []
    if ds["split"]:
        for part in ds["parts"]:
            p = base_dir / part["path"]
            b = p.read_bytes()
            if len(b) != part["bytes"]:
                raise ValueError(f"{p}: size {len(b)} != manifest {part['bytes']}")
            if hashlib.sha256(b).hexdigest() != part["sha256"]:
                raise ValueError(f"{p}: sha256 mismatch")
            chunks.append(b)
    else:
        p = base_dir / ds["parts"][0]["path"]
        b = p.read_bytes()
        chunks.append(b)
    data = b"".join(chunks)
    if len(data) != ds["bytes"]:
        raise ValueError(f"{ds['logical_name']}: total bytes {len(data)} != manifest {ds['bytes']}")
    if hashlib.sha256(data).hexdigest() != ds["sha256"]:
        raise ValueError(f"{ds['logical_name']}: reassembled sha256 mismatch")
    if ds["split"] and data.count(b"\n") != ds["lines"]:
        raise ValueError(f"{ds['logical_name']}: line count mismatch after concat")
    return data


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Concatenate/verify split p01 index")
    ap.add_argument("logical_name", nargs="?")
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--out", default="-")
    ap.add_argument("--verify-all", action="store_true")
    args = ap.parse_args(argv)
    mpath = Path(args.manifest)
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    base_dir = mpath.parent

    if args.verify_all:
        for ds in manifest["datasets"]:
            data = read_dataset(ds, base_dir)
            print(f"OK {ds['logical_name']}: {len(data)} bytes, {ds['lines']} lines, split={ds['split']}", file=sys.stderr)
        return 0
    if not args.logical_name:
        ap.error("logical_name is required unless --verify-all is used")
    ds = find_dataset(manifest, args.logical_name)
    data = read_dataset(ds, base_dir)
    if args.out == "-":
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    else:
        Path(args.out).write_bytes(data)
    print(f"OK {ds['logical_name']} -> {args.out}: {len(data)} bytes, {ds['lines']} lines", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
