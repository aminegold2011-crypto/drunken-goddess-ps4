#!/usr/bin/env python3
"""Create or verify a versioned bundle-v2 reference metadata directory.

The original wave-4 packaging stack pinned the x12 bundle metadata hashes as
Python constants in ``scripts/ps4/package_full.py`` (the legacy v1 reference
``analysis/bundle``).  For the wave-5 full real port the asset bundle is
rebuilt from the original game assets ("bundle v2"); its metadata hashes will
differ, and hand-editing pinned constants is error-prone and unauditable.

This helper makes reference metadata generation explicit and verifiable:

* ``create --bundle-dir <dir> --out <reference-dir>`` fully validates the
  candidate bundle with the exact same checks as ``package_full.py``
  (``tools/ps4/validate_asset_manifest.py --verify-payloads``, lock/index/
  SHA256SUMS consistency, 2.5 GiB budget, every loose payload SHA-256), then
  copies ``manifest.json``, ``bundle_lock.json``, ``sha256_index.json`` and
  ``SHA256SUMS`` into ``--out`` and writes ``reference.json``
  (schema ``dg.ps4-bundle-reference/1``) recording their sizes/SHA-256,
  build_id, counts and totals.
* ``verify --reference-dir <reference-dir>`` re-checks ``reference.json``
  against the four metadata files and cross-checks manifest, lock, sha256
  index and SHA256SUMS for self-consistency.

``package_full.py --reference-dir <reference-dir>`` automatically recognizes
a directory containing ``reference.json`` and verifies the candidate bundle
metadata against it (``reference_verified=true`` on exact match).  Directories
without ``reference.json`` keep the legacy pinned v1 behaviour.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import package_full as dg_package_full  # noqa: E402

REFERENCE_SCHEMA = dg_package_full.REFERENCE_SCHEMA
REFERENCE_FILES = tuple(sorted(dg_package_full.REFERENCE_SHA256))
HASH_RE = re.compile(r"^[0-9a-f]{64}$")


class ReferenceError(RuntimeError):
    """Reference generation or verification failed."""


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _parse_sums(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            raise ReferenceError(f"{path.name}:{lineno}: malformed SHA256SUMS line")
        digest, name = parts[0].lower(), parts[1].strip()
        if name.startswith("*"):
            name = name[1:]
        if not HASH_RE.fullmatch(digest):
            raise ReferenceError(f"{path.name}:{lineno}: invalid sha256 {parts[0]!r}")
        if name in entries:
            raise ReferenceError(f"{path.name}:{lineno}: duplicate entry {name!r}")
        entries[name] = digest
    return entries


def verify_reference(reference_dir: Path) -> dict:
    """Verify reference.json + copied metadata for internal consistency."""
    if not reference_dir.is_dir():
        raise ReferenceError(f"reference directory not found: {reference_dir}")
    try:
        ref = dg_package_full.load_bundle_reference(reference_dir)
    except dg_package_full.PackageError as exc:
        raise ReferenceError(str(exc)) from exc
    build_id = ref["build_id"]
    expected_hashes = ref["expected_hashes"]
    expected_sizes = ref["expected_sizes"]
    counts = ref["counts"]
    totals = ref["totals"]

    # manifest.json: build_id, pack/entry counts and byte totals.
    manifest_path = reference_dir / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReferenceError(f"cannot parse {manifest_path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ReferenceError("manifest.json root must be an object")
    if manifest.get("schema") != "dg.asset-manifest/1":
        raise ReferenceError(f"manifest.json schema {manifest.get('schema')!r} != 'dg.asset-manifest/1'")
    if manifest.get("build_id") != build_id:
        raise ReferenceError(
            f"manifest.json build_id {manifest.get('build_id')!r} != reference.json {build_id!r}"
        )
    packs = manifest.get("packs")
    entries = manifest.get("entries")
    if not isinstance(packs, list) or not isinstance(entries, list):
        raise ReferenceError("manifest.json is missing packs/entries lists")
    pack_bytes = 0
    manifest_pack_map: dict[str, tuple[int, str]] = {}
    for pack in packs:
        if not isinstance(pack, dict):
            raise ReferenceError("manifest.json contains a non-object pack")
        path = str(pack.get("path", ""))
        size = pack.get("bytes")
        digest = str(pack.get("sha256", ""))
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise ReferenceError(f"manifest.json pack {path!r} invalid bytes {size!r}")
        if not HASH_RE.fullmatch(digest):
            raise ReferenceError(f"manifest.json pack {path!r} invalid sha256 {digest!r}")
        pack_bytes += size
        manifest_pack_map[path] = (size, digest)
    loose_bytes = 0
    loose_map: dict[str, tuple[int, str]] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ReferenceError("manifest.json contains a non-object entry")
        if entry.get("storage") != "loose":
            continue
        path = str(entry.get("path", ""))
        size = entry.get("size")
        digest = str(entry.get("sha256", ""))
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise ReferenceError(f"manifest.json loose entry {path!r} invalid size {size!r}")
        if not HASH_RE.fullmatch(digest):
            raise ReferenceError(f"manifest.json loose entry {path!r} invalid sha256 {digest!r}")
        loose_bytes += size
        loose_map[path] = (size, digest)
    if len(packs) != counts["packs"]:
        raise ReferenceError(f"manifest.json packs {len(packs)} != reference.json {counts['packs']}")
    if len(entries) != counts["entries"]:
        raise ReferenceError(f"manifest.json entries {len(entries)} != reference.json {counts['entries']}")
    if len(loose_map) != counts["loose_entries"]:
        raise ReferenceError(
            f"manifest.json loose entries {len(loose_map)} != reference.json {counts['loose_entries']}"
        )
    if pack_bytes != totals["pack_bytes"]:
        raise ReferenceError(
            f"manifest.json pack_bytes {pack_bytes} != reference.json {totals['pack_bytes']}"
        )
    if loose_bytes != totals["loose_bytes"]:
        raise ReferenceError(
            f"manifest.json loose_bytes {loose_bytes} != reference.json {totals['loose_bytes']}"
        )

    expected_payload: dict[str, str] = {
        "manifest.json": expected_hashes["manifest.json"],
    }
    expected_payload.update({path: digest for path, (_size, digest) in manifest_pack_map.items()})
    expected_payload.update({path: digest for path, (_size, digest) in loose_map.items()})
    expected_payload_sizes: dict[str, int] = {
        "manifest.json": expected_sizes["manifest.json"],
    }
    expected_payload_sizes.update({path: size for path, (size, _digest) in manifest_pack_map.items()})
    expected_payload_sizes.update({path: size for path, (size, _digest) in loose_map.items()})

    # SHA256SUMS: exactly manifest + every pack + every loose payload, same hashes.
    sums_path = reference_dir / "SHA256SUMS"
    try:
        sums = _parse_sums(sums_path)
    except OSError as exc:
        raise ReferenceError(f"cannot read {sums_path}: {exc}") from exc
    if set(sums) != set(expected_payload):
        extra = sorted(set(sums) - set(expected_payload))
        missing = sorted(set(expected_payload) - set(sums))
        detail = []
        if extra:
            detail.append("unexpected " + ", ".join(extra[:5]))
        if missing:
            detail.append("missing " + ", ".join(missing[:5]))
        raise ReferenceError("SHA256SUMS payload set mismatch: " + "; ".join(detail))
    for path, digest in expected_payload.items():
        if sums[path] != digest:
            raise ReferenceError(
                f"SHA256SUMS entry for {path} {sums[path]} != manifest/reference {digest}"
            )

    # sha256_index.json: same payload set/hashes/sizes as SHA256SUMS + manifest.
    index_path = reference_dir / "sha256_index.json"
    try:
        index = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReferenceError(f"cannot parse {index_path}: {exc}") from exc
    if not isinstance(index, dict) or not isinstance(index.get("files"), list):
        raise ReferenceError("sha256_index.json is missing a 'files' list")
    if index.get("algorithm") != "sha256":
        raise ReferenceError(f"sha256_index.json algorithm {index.get('algorithm')!r} != 'sha256'")
    index_map: dict[str, tuple[int, str]] = {}
    for rec in index["files"]:
        if not isinstance(rec, dict):
            raise ReferenceError("sha256_index.json contains a non-object file entry")
        path = rec.get("path")
        size = rec.get("bytes")
        digest = rec.get("sha256")
        if not isinstance(path, str) or not isinstance(size, int) or isinstance(size, bool):
            raise ReferenceError(f"sha256_index.json entry invalid: {rec!r}")
        if not isinstance(digest, str) or not HASH_RE.fullmatch(digest):
            raise ReferenceError(f"sha256_index.json entry {path!r} invalid sha256 {digest!r}")
        index_map[path] = (size, digest)
    if set(index_map) != set(expected_payload_sizes):
        raise ReferenceError("sha256_index.json payload set does not match manifest.json")
    for path, expected in expected_payload_sizes.items():
        actual = index_map[path]
        if actual != (expected, expected_payload[path]):
            raise ReferenceError(
                f"sha256_index.json entry for {path} {actual} != {(expected, expected_payload[path])}"
            )

    # bundle_lock.json: build_id + manifest/index/sums hashes + counts/totals.
    lock_path = reference_dir / "bundle_lock.json"
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReferenceError(f"cannot parse {lock_path}: {exc}") from exc
    if not isinstance(lock, dict):
        raise ReferenceError("bundle_lock.json root must be an object")
    if lock.get("build_id") != build_id:
        raise ReferenceError(f"bundle_lock.json build_id {lock.get('build_id')!r} != {build_id!r}")
    if lock.get("complete") is not True:
        raise ReferenceError("bundle_lock.json complete != true")
    for key, name in (
        ("manifest", "manifest.json"),
        ("sha256_index", "sha256_index.json"),
        ("sha256sums", "SHA256SUMS"),
    ):
        block = lock.get(key)
        if not isinstance(block, dict):
            raise ReferenceError(f"bundle_lock.json missing {key!r} block")
        if block.get("sha256") != expected_hashes[name]:
            raise ReferenceError(
                f"bundle_lock.json {key}.sha256 {block.get('sha256')!r} != {expected_hashes[name]}"
            )
    lock_totals = lock.get("totals")
    if not isinstance(lock_totals, dict):
        raise ReferenceError("bundle_lock.json is missing totals")
    expected_lock_totals = {
        "packs": counts["packs"],
        "entries_total": counts["entries"],
        "entries_loose": counts["loose_entries"],
        "entries_packed": counts["entries"] - counts["loose_entries"],
        "pack_bytes": totals["pack_bytes"],
        "loose_bytes": totals["loose_bytes"],
        "total_bytes": totals["total_bytes"],
    }
    for key, expected in expected_lock_totals.items():
        if lock_totals.get(key) != expected:
            raise ReferenceError(
                f"bundle_lock.json totals.{key} {lock_totals.get(key)!r} != {expected!r}"
            )
    if lock_totals.get("budget_compliant") is not True:
        raise ReferenceError("bundle_lock.json totals.budget_compliant != true")

    return {
        "schema": REFERENCE_SCHEMA,
        "reference_dir": str(reference_dir),
        "label": ref["label"],
        "build_id": build_id,
        "reference_file_sha256": ref["reference_file_sha256"],
        "files": {
            name: {"bytes": expected_sizes[name], "sha256": expected_hashes[name]}
            for name in REFERENCE_FILES
        },
        "counts": counts,
        "totals": totals,
        "payload_entries_in_sums": len(sums),
    }


def create_reference(
    bundle_dir: Path,
    out_dir: Path,
    *,
    label: str | None = None,
    budget_bytes: int = dg_package_full.BUDGET_BYTES,
    force: bool = False,
    generated_utc: str | None = None,
) -> dict:
    bundle_dir = bundle_dir.expanduser().resolve()
    out_dir = out_dir.expanduser().resolve()
    if not bundle_dir.is_dir():
        raise ReferenceError(f"bundle directory not found: {bundle_dir}")
    if out_dir == bundle_dir:
        raise ReferenceError("reference output directory must differ from the bundle directory")
    if out_dir.exists():
        if not out_dir.is_dir():
            raise ReferenceError(f"--out exists and is not a directory: {out_dir}")
        if any(out_dir.iterdir()):
            if not force:
                raise ReferenceError(
                    f"reference output directory is not empty: {out_dir} (use --force to replace)"
                )
            shutil.rmtree(out_dir)

    with tempfile.TemporaryDirectory(prefix="dgps4-bundle-ref-") as tmp:
        validator_log = Path(tmp) / "validate-asset-manifest.log"
        try:
            info = dg_package_full.validate_bundle(
                bundle_dir,
                mode="full",
                reference_dir=None,
                allow_nonreference=True,
                budget_bytes=budget_bytes,
                validator_log=validator_log,
            )
        except dg_package_full.PackageError as exc:
            detail = ""
            if validator_log.is_file():
                lines = validator_log.read_text(encoding="utf-8", errors="replace").splitlines()
                detail = "\nvalidator log:\n" + "\n".join(lines[:40])
            raise ReferenceError(f"bundle validation failed: {exc}{detail}") from exc
        validator_line = info.get("validator", {}).get("line", "")

    build_id = info["manifest"].get("build_id")
    if not isinstance(build_id, str) or not build_id:
        raise ReferenceError(f"bundle manifest has no build_id: {info['manifest']!r}")
    label_value = (label or f"bundle-{build_id}").strip()
    if not label_value:
        raise ReferenceError("reference label must be non-empty")
    counts = {
        "packs": int(info["counts"]["packs"]),
        "entries": int(info["counts"]["entries"]),
        "loose_entries": int(info["counts"]["loose_entries"]),
    }
    totals = {
        "pack_bytes": int(info["totals"]["pack_bytes"]),
        "loose_bytes": int(info["totals"]["loose_bytes"]),
        "total_bytes": int(info["totals"]["total_bytes"]),
    }
    files: dict[str, dict] = {}
    for name in REFERENCE_FILES:
        src = bundle_dir / name
        if not src.is_file():
            raise ReferenceError(f"bundle is missing metadata file: {src}")
        info_rec = info["manifest"] if name == "manifest.json" else None
        if name == "manifest.json":
            size = int(info_rec["bytes"])  # type: ignore[index]
            digest = str(info_rec["sha256"])  # type: ignore[index]
        else:
            size = src.stat().st_size
            digest = sha256_file(src)
        files[name] = {"bytes": size, "sha256": digest}

    out_dir.mkdir(parents=True, exist_ok=True)
    for name in REFERENCE_FILES:
        src = bundle_dir / name
        dst = out_dir / name
        shutil.copyfile(src, dst)
        actual_size = dst.stat().st_size
        actual_digest = sha256_file(dst)
        if actual_size != files[name]["bytes"] or actual_digest != files[name]["sha256"]:
            raise ReferenceError(f"copied metadata mismatch for {name}: source changed during copy?")
    reference = {
        "schema": REFERENCE_SCHEMA,
        "generated_utc": generated_utc or utc_now(),
        "generator": "scripts/ps4/bundle_reference.py",
        "label": label_value,
        "build_id": build_id,
        "validator_line": validator_line,
        "files": files,
        "counts": counts,
        "totals": totals,
        "budget_bytes": int(info["totals"]["budget_bytes"]),
    }
    ref_path = out_dir / "reference.json"
    ref_path.write_text(
        json.dumps(reference, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    summary = verify_reference(out_dir)
    summary["created"] = True
    return summary


def _print_summary(action: str, summary: dict) -> None:
    print(
        f"[bundle-reference] {action} OK: label={summary['label']} "
        f"build_id={summary['build_id']} packs={summary['counts']['packs']} "
        f"entries={summary['counts']['entries']} "
        f"loose={summary['counts']['loose_entries']} "
        f"total_bytes={summary['totals']['total_bytes']}",
        flush=True,
    )
    for name in REFERENCE_FILES:
        rec = summary["files"][name]
        print(
            f"[bundle-reference] file {name} bytes={rec['bytes']} sha256={rec['sha256']}",
            flush=True,
        )
    print(f"[bundle-reference] reference dir: {summary['reference_dir']}", flush=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Create or verify versioned bundle-v2 reference metadata "
            "(dg.ps4-bundle-reference/1) for package_full.py --reference-dir."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser(
        "create",
        help="validate a bundle and write a reference metadata directory with reference.json",
    )
    create.add_argument("--bundle-dir", required=True, help="validated bundle directory")
    create.add_argument("--out", required=True, help="reference output directory (e.g. analysis/bundle_v2)")
    create.add_argument("--label", default=None, help="human label for reference.json (default: bundle-<build_id>)")
    create.add_argument(
        "--budget-bytes", type=int, default=dg_package_full.BUDGET_BYTES,
        help="bundle total byte budget",
    )
    create.add_argument("--force", action="store_true", help="replace a non-empty output directory")
    create.add_argument("--generated-utc", default=None, help="reference generated_utc override (testing)")
    create.add_argument("--json", action="store_true", help="print summary as JSON")

    verify = sub.add_parser("verify", help="verify a reference metadata directory")
    verify.add_argument("--reference-dir", required=True, help="reference directory containing reference.json")
    verify.add_argument("--json", action="store_true", help="print summary as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            summary = create_reference(
                Path(args.bundle_dir),
                Path(args.out),
                label=args.label,
                budget_bytes=args.budget_bytes,
                force=bool(args.force),
                generated_utc=args.generated_utc,
            )
            if args.json:
                print(json.dumps(summary, indent=2, sort_keys=True))
            else:
                _print_summary("create", summary)
            return 0
        if args.command == "verify":
            summary = verify_reference(Path(args.reference_dir))
            if args.json:
                print(json.dumps(summary, indent=2, sort_keys=True))
            else:
                _print_summary("verify", summary)
            return 0
    except ReferenceError as exc:
        print(f"bundle-reference: error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"bundle-reference: I/O error: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
