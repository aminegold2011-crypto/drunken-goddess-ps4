#!/usr/bin/env python3
"""Create a deterministic SHA-256 manifest for a device-test evidence folder.

Walks DIR recursively, hashes every regular file (excluding the output file
itself), and writes a small JSON manifest suitable for committing or attaching
to a test report. Paths in the manifest are relative and forward-slash
normalized so absolute workstation paths are not leaked.

Exit codes:
  0  manifest written
  1  usage or I/O error
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.evidence.v1"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Hash an evidence directory into a JSON manifest.")
    parser.add_argument("directory", help="evidence directory to scan recursively")
    parser.add_argument("--out", help="output manifest path (default: DIRECTORY/evidence_manifest.json)")
    parser.add_argument("--run-id", default="", help="optional test run identifier recorded in the manifest")
    parser.add_argument("--note", default="", help="optional free-text note recorded in the manifest")
    args = parser.parse_args(argv)

    root = Path(args.directory)
    if not root.is_dir():
        print(f"ERROR: not a directory: {root}", file=sys.stderr)
        return 1
    out_path = Path(args.out) if args.out else root / "evidence_manifest.json"
    out_resolved = out_path.resolve()

    files = []
    total_bytes = 0
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        if path.resolve() == out_resolved:
            continue
        size = path.stat().st_size
        total_bytes += size
        files.append(
            {
                "path": path.relative_to(root).as_posix(),
                "bytes": size,
                "sha256": sha256_file(path),
            }
        )

    manifest = {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": args.run_id,
        "note": args.note,
        "root_name": root.resolve().name,
        "file_count": len(files),
        "total_bytes": total_bytes,
        "files": files,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(manifest, indent=2, sort_keys=False) + "\n")
    print(
        f"MANIFEST {out_path} files={len(files)} total_bytes={total_bytes} "
        f"sha256={sha256_file(out_path)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
