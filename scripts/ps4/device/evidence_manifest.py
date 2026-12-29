#!/usr/bin/env python3
"""Create or verify a deterministic SHA-256 manifest for device-test evidence.

Default mode walks DIR recursively, hashes every regular file (excluding the
output manifest itself), and writes a small JSON manifest suitable for
committing or attaching to a test report. Paths in the manifest are relative
and forward-slash normalized so absolute workstation paths are not leaked.

--verify checks an existing manifest against the directory: every listed file
must exist with the same byte size and SHA-256, and no unlisted regular file
(other than the manifest itself) may be present. --dry-run validates the
directory and prints what would be hashed without writing a manifest.

Exit codes:
  0  manifest written / verified / dry-run planned
  2  verification mismatch (--verify only)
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
# Workflow control files at the evidence root are not hashed: run_record.json
# and signoff.md are rewritten by device_run.py after the manifest is created.
CONTROL_FILES = frozenset(
    {"evidence_manifest.json", "run_record.json", "checklist.md", "signoff.md"}
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_files(root: Path, exclude: Path | None = None) -> list[Path]:
    exclude_resolved = exclude.resolve() if exclude is not None else None
    files: list[Path] = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        if exclude_resolved is not None and path.resolve() == exclude_resolved:
            continue
        rel = path.relative_to(root).as_posix()
        if rel in CONTROL_FILES:
            continue
        files.append(path)
    return files


def build_manifest(root: Path, out_path: Path, run_id: str = "", note: str = "") -> dict:
    files = []
    total_bytes = 0
    for path in scan_files(root, exclude=out_path):
        size = path.stat().st_size
        total_bytes += size
        files.append(
            {
                "path": path.relative_to(root).as_posix(),
                "bytes": size,
                "sha256": sha256_file(path),
            }
        )
    return {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": run_id,
        "note": note,
        "root_name": root.resolve().name,
        "file_count": len(files),
        "total_bytes": total_bytes,
        "files": files,
    }


def verify_manifest(root: Path, manifest_path: Path) -> dict:
    result: dict = {
        "schema": SCHEMA,
        "manifest": str(manifest_path),
        "ok": False,
        "checked": 0,
        "missing": [],
        "mismatched": [],
        "extra": [],
        "errors": [],
    }
    if not manifest_path.is_file():
        result["errors"].append(f"manifest not found: {manifest_path}")
        return result
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        result["errors"].append(f"cannot parse manifest: {exc}")
        return result
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA:
        result["errors"].append(f"unexpected manifest schema: {manifest.get('schema') if isinstance(manifest, dict) else type(manifest).__name__}")
        return result
    entries = manifest.get("files")
    if not isinstance(entries, list):
        result["errors"].append("manifest files list is missing or invalid")
        return result
    listed: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            result["errors"].append("malformed manifest file entry")
            continue
        rel = entry["path"]
        listed.add(rel)
        target = root / rel
        if not target.is_file():
            result["missing"].append(rel)
            continue
        result["checked"] += 1
        actual_size = target.stat().st_size
        actual_sha = sha256_file(target)
        if actual_size != entry.get("bytes") or actual_sha != entry.get("sha256"):
            result["mismatched"].append(
                {
                    "path": rel,
                    "expected_bytes": entry.get("bytes"),
                    "actual_bytes": actual_size,
                    "expected_sha256": entry.get("sha256"),
                    "actual_sha256": actual_sha,
                }
            )
    actual_rel = {p.relative_to(root).as_posix() for p in scan_files(root, exclude=manifest_path)}
    result["extra"] = sorted(actual_rel - listed)
    result["ok"] = (
        not result["errors"]
        and not result["missing"]
        and not result["mismatched"]
        and not result["extra"]
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Hash or verify an evidence directory manifest.")
    parser.add_argument("directory", help="evidence directory to scan recursively")
    parser.add_argument("--out", help="manifest path (default: DIRECTORY/evidence_manifest.json)")
    parser.add_argument("--run-id", default="", help="optional test run identifier recorded in the manifest")
    parser.add_argument("--note", default="", help="optional free-text note recorded in the manifest")
    parser.add_argument("--verify", action="store_true", help="verify an existing manifest against the directory")
    parser.add_argument("--dry-run", action="store_true", help="print the planned file list; write no manifest")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON (verify/dry-run)")
    args = parser.parse_args(argv)

    root = Path(args.directory)
    if not root.is_dir():
        print(f"ERROR: not a directory: {root}", file=sys.stderr)
        return 1
    out_path = Path(args.out) if args.out else root / "evidence_manifest.json"

    if args.verify:
        if args.dry_run:
            parser.error("--verify and --dry-run are mutually exclusive")
        result = verify_manifest(root, out_path)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            if result["ok"]:
                print(
                    f"VERIFIED {out_path} checked={result['checked']} "
                    f"manifest_sha256={sha256_file(out_path)}"
                )
            else:
                print(
                    f"VERIFY FAILED {out_path} checked={result['checked']} "
                    f"missing={len(result['missing'])} mismatched={len(result['mismatched'])} "
                    f"extra={len(result['extra'])} errors={len(result['errors'])}"
                )
                for path in result["missing"]:
                    print(f"  MISSING {path}")
                for item in result["mismatched"]:
                    print(f"  MISMATCH {item['path']}")
                for path in result["extra"]:
                    print(f"  EXTRA {path}")
                for error in result["errors"]:
                    print(f"  ERROR {error}")
        return 0 if result["ok"] else 2

    if args.dry_run:
        files = scan_files(root, exclude=out_path)
        total_bytes = sum(p.stat().st_size for p in files)
        plan = {
            "dry_run": True,
            "manifest_written": False,
            "directory": str(root),
            "out": str(out_path),
            "file_count": len(files),
            "total_bytes": total_bytes,
            "files": [p.relative_to(root).as_posix() for p in files],
        }
        if args.json:
            print(json.dumps(plan, indent=2))
        else:
            for rel in plan["files"]:
                print(f"PLANNED HASH {rel}")
            print(
                f"DRY-RUN: would write {out_path} with {len(files)} file(s), "
                f"{total_bytes} bytes; no manifest written"
            )
        return 0

    manifest = build_manifest(root, out_path, run_id=args.run_id, note=args.note)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with out_path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(manifest, indent=2, sort_keys=False) + "\n")
    except OSError as exc:
        print(f"ERROR: cannot write manifest {out_path}: {exc}", file=sys.stderr)
        return 1
    print(
        f"MANIFEST {out_path} files={manifest['file_count']} total_bytes={manifest['total_bytes']} "
        f"sha256={sha256_file(out_path)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
