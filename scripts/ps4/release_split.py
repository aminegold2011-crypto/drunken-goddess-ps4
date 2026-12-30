#!/usr/bin/env python3
"""Split a built PS4 fake PKG release into <2 GiB parts; verify and rejoin it.

The GitHub release asset limit is 2 GiB, while a full Drunken Goddess Reflux
fake PKG (runtime ELF + real x12 asset bundle) is expected to be larger than
that.  This stdlib-only helper implements the split-release contract used by
task p66/p30 (see ``docs/ps4/packaging.md`` section 9):

* ``split`` writes ``<pkg>.part-aa``, ``<pkg>.part-ab``, ... (default chunk
  size 1,900 MiB = 1,992,294,400 bytes, every part strictly < 2 GiB), copies
  ``package-report.json`` / ``build-info.txt`` / ``reproduce.sh`` alongside,
  writes ``release-manifest.json`` (full-PKG hash/size, part list, chunk size,
  file list) and ``SHA256SUMS.txt`` (parts + shipped files, suitable for
  ``sha256sum -c``), then verifies the whole release directory.
* ``verify`` checks part sizes/hashes/order, concatenated full-PKG SHA-256 and
  size, every shipped file's hash, ``SHA256SUMS.txt`` coverage, and the
  package report / build-info consistency.  ``--full-pkg`` additionally
  verifies an already joined file.
* ``join`` verifies the release and concatenates the parts into the exact
  original PKG bytes at ``--out`` (outside the release directory), checking
  the resulting size and SHA-256.

This tool performs no packaging and never touches game originals or release
publication; it only produces/verifies local split artifacts.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

SCHEMA = "dg.ps4-release-split/1"
REPORT_SCHEMA = "dg.ps4-package-report/1"
PKG_MAGIC_HEX = "7f434e54"
PKG_MAGIC_BYTES = b"\x7fCNT"

DEFAULT_CHUNK_BYTES = 1900 * 1024 * 1024  # 1,992,294,400 bytes (1,900 MiB)
MAX_ASSET_BYTES = 2 * 1024 * 1024 * 1024  # 2,147,483,648 bytes (2 GiB ceiling)
READ_BLOCK = 8 * 1024 * 1024

MANIFEST_NAME = "release-manifest.json"
SUMS_NAME = "SHA256SUMS.txt"
RESERVED_NAMES = {MANIFEST_NAME, SUMS_NAME}

SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")


class ReleaseError(RuntimeError):
    """A split/verify/join invariant failed."""


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path, chunk_size: int = READ_BLOCK) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(chunk_size)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def part_suffix(index: int) -> str:
    """Return the v1-compatible two-letter (then three-letter) part suffix.

    0 -> "aa", 1 -> "ab", ..., 25 -> "az", 26 -> "ba", ..., 675 -> "zz",
    676 -> "aaa".
    """
    if index < 0:
        raise ReleaseError(f"part index must be >= 0 (got {index})")
    # Excel-style bijective base-26: 27 ("aa"), 28 ("ab"), ..., 702 ("zz").
    value = index + 27
    chars: list[str] = []
    while value > 0:
        value, rem = divmod(value - 1, 26)
        chars.append(chr(ord("a") + rem))
    suffix = "".join(reversed(chars))
    if len(suffix) < 2:
        suffix = "a" + suffix
    return suffix


def part_name(pkg_name: str, index: int) -> str:
    return f"{pkg_name}.part-{part_suffix(index)}"


def validate_chunk_size(chunk_bytes: int) -> int:
    if not isinstance(chunk_bytes, int) or isinstance(chunk_bytes, bool):
        raise ReleaseError(f"chunk size must be an integer (got {chunk_bytes!r})")
    if chunk_bytes <= 0:
        raise ReleaseError(f"chunk size must be positive (got {chunk_bytes})")
    if chunk_bytes >= MAX_ASSET_BYTES:
        raise ReleaseError(
            f"chunk size {chunk_bytes} must be strictly below the 2 GiB asset limit "
            f"({MAX_ASSET_BYTES})"
        )
    return chunk_bytes


def _validate_release_name(name: object, what: str) -> str:
    if not isinstance(name, str) or not SAFE_NAME_RE.fullmatch(name) or name in (".", ".."):
        raise ReleaseError(f"unsafe {what} name: {name!r}")
    return name


def _validate_pkg_name(pkg_name: str) -> str:
    name = _validate_release_name(pkg_name, "package")
    if not name.endswith(".pkg"):
        raise ReleaseError(f"package name must end with .pkg (got {name!r})")
    return name


def _validate_package_report(report_path: Path, pkg_name: str, pkg_bytes: int, pkg_sha: str) -> dict:
    if not report_path.is_file():
        raise ReleaseError(f"package report not found: {report_path}")
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReleaseError(f"cannot parse package report {report_path}: {exc}") from exc
    if not isinstance(report, dict):
        raise ReleaseError(f"package report root must be an object: {report_path}")
    if report.get("schema") != REPORT_SCHEMA:
        raise ReleaseError(
            f"package report schema {report.get('schema')!r} != {REPORT_SCHEMA!r}"
        )
    if report.get("dry_run") is True:
        raise ReleaseError("package report is a dry-run report; refusing to split")
    if report.get("status") != "ok":
        raise ReleaseError(f"package report status {report.get('status')!r} != 'ok'")
    package = report.get("package")
    if not isinstance(package, dict):
        raise ReleaseError("package report is missing the 'package' object")
    checks = [
        ("name", package.get("name"), pkg_name),
        ("bytes", package.get("bytes"), pkg_bytes),
        ("sha256", package.get("sha256"), pkg_sha),
    ]
    mismatches = [f"{key}: report {actual!r} != pkg {expected!r}" for key, actual, expected in checks if actual != expected]
    if package.get("magic") not in (None, PKG_MAGIC_HEX):
        mismatches.append(f"magic: report {package.get('magic')!r} != {PKG_MAGIC_HEX!r}")
    if mismatches:
        raise ReleaseError(
            "package report does not describe the PKG being split: " + "; ".join(mismatches)
        )
    return report


def _validate_build_info(build_info: Path, pkg_name: str, pkg_bytes: int, pkg_sha: str) -> None:
    if not build_info.is_file():
        raise ReleaseError(f"build-info not found: {build_info}")
    text = build_info.read_text(encoding="utf-8", errors="replace")
    values: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values.setdefault(key.strip(), value.strip())
    expected = {
        "pkg_name": pkg_name,
        "pkg_bytes": str(pkg_bytes),
        "pkg_sha256": pkg_sha,
    }
    mismatches = [
        f"{key}: build-info {values.get(key)!r} != pkg {value!r}"
        for key, value in expected.items()
        if values.get(key) != value
    ]
    if "packaging" in values and values["packaging"] not in ("ok", "dry-run-ok"):
        mismatches.append(f"packaging: build-info reports {values['packaging']!r}")
    if mismatches:
        raise ReleaseError("build-info.txt does not describe the PKG being split: " + "; ".join(mismatches))


def _read_sums(path: Path) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    seen: set[str] = set()
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            raise ReleaseError(f"{path.name}:{lineno}: malformed line (expected '<sha256>  <name>')")
        digest, name = parts[0].lower(), parts[1].strip()
        if name.startswith("*"):
            name = name[1:]
        if not HASH_RE.fullmatch(digest):
            raise ReleaseError(f"{path.name}:{lineno}: invalid sha256 {parts[0]!r}")
        if not SAFE_NAME_RE.fullmatch(name):
            raise ReleaseError(f"{path.name}:{lineno}: unsafe file name {name!r}")
        if name in seen:
            raise ReleaseError(f"{path.name}:{lineno}: duplicate entry for {name!r}")
        seen.add(name)
        entries.append((digest, name))
    return entries


def _write_sums(path: Path, full_pkg_name: str, pkg_bytes: int, pkg_sha: str,
                entries: list[tuple[str, str]]) -> None:
    lines = [
        f"# full_package={full_pkg_name} bytes={pkg_bytes} sha256={pkg_sha}",
        "# split parts concatenate in listed order; verify with scripts/ps4/release_split.py verify",
    ]
    lines.extend(f"{digest}  {name}" for digest, name in entries)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def load_manifest(release_dir: Path) -> dict:
    manifest_path = release_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        raise ReleaseError(f"release manifest not found: {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReleaseError(f"cannot parse {manifest_path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ReleaseError("release-manifest.json root must be an object")
    if manifest.get("schema") != SCHEMA:
        raise ReleaseError(f"release manifest schema {manifest.get('schema')!r} != {SCHEMA!r}")
    package = manifest.get("package")
    split = manifest.get("split")
    parts = manifest.get("parts")
    files = manifest.get("files")
    if not isinstance(package, dict) or not isinstance(split, dict):
        raise ReleaseError("release manifest is missing 'package' or 'split'")
    if not isinstance(parts, list) or not parts or not isinstance(files, list):
        raise ReleaseError("release manifest is missing 'parts' or 'files'")
    pkg_name = _validate_pkg_name(package.get("name"))
    pkg_bytes = package.get("bytes")
    pkg_sha = package.get("sha256")
    if not isinstance(pkg_bytes, int) or isinstance(pkg_bytes, bool) or pkg_bytes <= 0:
        raise ReleaseError(f"release manifest package.bytes invalid: {pkg_bytes!r}")
    if not isinstance(pkg_sha, str) or not HASH_RE.fullmatch(pkg_sha):
        raise ReleaseError(f"release manifest package.sha256 invalid: {pkg_sha!r}")
    if package.get("magic") not in (None, PKG_MAGIC_HEX):
        raise ReleaseError(f"release manifest package.magic invalid: {package.get('magic')!r}")
    chunk_bytes = validate_chunk_size(split.get("chunk_bytes"))
    if split.get("part_count") != len(parts):
        raise ReleaseError(
            f"release manifest split.part_count {split.get('part_count')!r} != {len(parts)} parts"
        )
    parsed_parts: list[dict] = []
    total = 0
    for index, part in enumerate(parts):
        if not isinstance(part, dict):
            raise ReleaseError(f"release manifest part {index} is not an object")
        expected_name = part_name(pkg_name, index)
        if part.get("name") != expected_name:
            raise ReleaseError(
                f"release manifest part {index} name {part.get('name')!r} != {expected_name!r}"
            )
        size = part.get("bytes")
        digest = part.get("sha256")
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            raise ReleaseError(f"release manifest part {expected_name} invalid bytes: {size!r}")
        if size > chunk_bytes or size >= MAX_ASSET_BYTES:
            raise ReleaseError(
                f"release manifest part {expected_name} size {size} exceeds chunk/2 GiB limit "
                f"(chunk={chunk_bytes}, limit={MAX_ASSET_BYTES})"
            )
        if not isinstance(digest, str) or not HASH_RE.fullmatch(digest):
            raise ReleaseError(f"release manifest part {expected_name} invalid sha256: {digest!r}")
        total += size
        parsed_parts.append({"name": expected_name, "bytes": size, "sha256": digest})
    if total != pkg_bytes:
        raise ReleaseError(
            f"release manifest part bytes total {total} != package.bytes {pkg_bytes}"
        )
    parsed_files: list[dict] = []
    seen_names: set[str] = set(RESERVED_NAMES)
    for index, record in enumerate(files):
        if not isinstance(record, dict):
            raise ReleaseError(f"release manifest file {index} is not an object")
        name = _validate_release_name(record.get("name"), "release file")
        if name in seen_names:
            raise ReleaseError(f"release manifest duplicate or reserved file name: {name!r}")
        seen_names.add(name)
        size = record.get("bytes")
        digest = record.get("sha256")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            raise ReleaseError(f"release manifest file {name} invalid bytes: {size!r}")
        if not isinstance(digest, str) or not HASH_RE.fullmatch(digest):
            raise ReleaseError(f"release manifest file {name} invalid sha256: {digest!r}")
        if name.endswith(".pkg") or ".part-" in name:
            raise ReleaseError(f"release manifest file {name!r} collides with PKG/part naming")
        parsed_files.append({"name": name, "bytes": size, "sha256": digest})
    return {
        "raw": manifest,
        "package": {"name": pkg_name, "bytes": pkg_bytes, "sha256": pkg_sha},
        "split": {"chunk_bytes": chunk_bytes, "part_count": len(parsed_parts)},
        "parts": parsed_parts,
        "files": parsed_files,
    }


def verify_release(release_dir: Path, full_pkg: Path | None = None) -> dict:
    """Verify every release invariant and return a machine-readable summary."""
    if not release_dir.is_dir():
        raise ReleaseError(f"release directory not found: {release_dir}")
    manifest = load_manifest(release_dir)
    package = manifest["package"]
    pkg_name = package["name"]
    chunk_bytes = manifest["split"]["chunk_bytes"]
    parts = manifest["parts"]
    files = manifest["files"]

    # 1. Parts: existence, exact size, per-part SHA-256, contiguous order, joined hash.
    combined = hashlib.sha256()
    total = 0
    for part in parts:
        path = release_dir / part["name"]
        if not path.is_file():
            raise ReleaseError(f"release part missing: {path}")
        size = path.stat().st_size
        if size != part["bytes"]:
            raise ReleaseError(
                f"release part {part['name']} size {size} != manifest {part['bytes']}"
            )
        if size > chunk_bytes or size >= MAX_ASSET_BYTES:
            raise ReleaseError(f"release part {part['name']} exceeds chunk/2 GiB limit: {size}")
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            while True:
                block = handle.read(READ_BLOCK)
                if not block:
                    break
                digest.update(block)
                combined.update(block)
        actual = digest.hexdigest()
        if actual != part["sha256"]:
            raise ReleaseError(
                f"release part {part['name']} sha256 {actual} != manifest {part['sha256']}"
            )
        total += size
    if total != package["bytes"]:
        raise ReleaseError(f"joined size {total} != package bytes {package['bytes']}")
    joined_sha = combined.hexdigest()
    if joined_sha != package["sha256"]:
        raise ReleaseError(
            f"joined sha256 {joined_sha} != package sha256 {package['sha256']}"
        )

    # 2. Shipped metadata files: existence, exact size and SHA-256.
    file_records: dict[str, dict] = {}
    for record in files:
        path = release_dir / record["name"]
        if not path.is_file():
            raise ReleaseError(f"release file missing: {path}")
        size = path.stat().st_size
        if size != record["bytes"]:
            raise ReleaseError(
                f"release file {record['name']} size {size} != manifest {record['bytes']}"
            )
        digest = sha256_file(path)
        if digest != record["sha256"]:
            raise ReleaseError(
                f"release file {record['name']} sha256 {digest} != manifest {record['sha256']}"
            )
        file_records[record["name"]] = record

    # 3. No unexpected files in the release directory.
    expected_names = {MANIFEST_NAME, SUMS_NAME}
    expected_names.update(part["name"] for part in parts)
    expected_names.update(record["name"] for record in files)
    actual_names = {entry.name for entry in release_dir.iterdir() if entry.is_file()}
    extras = sorted(actual_names - expected_names)
    missing = sorted(expected_names - actual_names)
    if missing:
        raise ReleaseError("release directory missing files: " + ", ".join(missing))
    if extras:
        raise ReleaseError("unexpected files in release directory: " + ", ".join(extras))
    subdirs = sorted(entry.name for entry in release_dir.iterdir() if entry.is_dir())
    if subdirs:
        raise ReleaseError("unexpected subdirectories in release directory: " + ", ".join(subdirs))

    # 4. SHA256SUMS.txt covers parts + files + release-manifest.json and matches.
    sums_path = release_dir / SUMS_NAME
    if not sums_path.is_file():
        raise ReleaseError(f"checksum file missing: {sums_path}")
    sums_entries = _read_sums(sums_path)
    sums_map = {name: digest for digest, name in sums_entries}
    expected_sums: dict[str, str] = {}
    for part in parts:
        expected_sums[part["name"]] = part["sha256"]
    for record in files:
        expected_sums[record["name"]] = record["sha256"]
    expected_sums[MANIFEST_NAME] = sha256_file(release_dir / MANIFEST_NAME)
    if set(sums_map) != set(expected_sums):
        extra = sorted(set(sums_map) - set(expected_sums))
        absent = sorted(set(expected_sums) - set(sums_map))
        detail = []
        if extra:
            detail.append("unexpected: " + ", ".join(extra))
        if absent:
            detail.append("missing: " + ", ".join(absent))
        raise ReleaseError(f"{SUMS_NAME} coverage mismatch ({'; '.join(detail)})")
    for name, expected in expected_sums.items():
        if sums_map[name] != expected:
            raise ReleaseError(
                f"{SUMS_NAME} entry for {name} {sums_map[name]} != expected {expected}"
            )

    # 5. Report / build-info consistency when shipped.
    if "package-report.json" in file_records:
        _validate_package_report(
            release_dir / "package-report.json", pkg_name, package["bytes"], package["sha256"]
        )
    if "build-info.txt" in file_records:
        _validate_build_info(
            release_dir / "build-info.txt", pkg_name, package["bytes"], package["sha256"]
        )
    if "reproduce.sh" in file_records and file_records["reproduce.sh"]["bytes"] == 0:
        raise ReleaseError("reproduce.sh is empty")

    # 6. Optional external joined full-PKG check.
    if full_pkg is not None:
        if not full_pkg.is_file():
            raise ReleaseError(f"joined full PKG not found: {full_pkg}")
        size = full_pkg.stat().st_size
        if size != package["bytes"]:
            raise ReleaseError(
                f"full PKG {full_pkg} size {size} != manifest {package['bytes']}"
            )
        digest = sha256_file(full_pkg)
        if digest != package["sha256"]:
            raise ReleaseError(
                f"full PKG {full_pkg} sha256 {digest} != manifest {package['sha256']}"
            )

    return {
        "schema": SCHEMA,
        "release_dir": str(release_dir),
        "package": package,
        "parts": len(parts),
        "chunk_bytes": chunk_bytes,
        "total_bytes": total,
        "joined_sha256": joined_sha,
        "files_verified": sorted(file_records),
        "sums_entries": len(sums_entries),
        "full_pkg_verified": str(full_pkg) if full_pkg is not None else None,
    }


def split_release(
    *,
    pkg_path: Path,
    out_dir: Path,
    chunk_bytes: int = DEFAULT_CHUNK_BYTES,
    report_path: Path | None = None,
    build_info_path: Path | None = None,
    reproduce_path: Path | None = None,
    force: bool = False,
    generated_utc: str | None = None,
) -> dict:
    chunk_bytes = validate_chunk_size(chunk_bytes)
    if not pkg_path.is_file():
        raise ReleaseError(f"PKG not found: {pkg_path}")
    pkg_name = _validate_pkg_name(pkg_path.name)
    pkg_bytes = pkg_path.stat().st_size
    if pkg_bytes <= 0:
        raise ReleaseError(f"PKG is empty: {pkg_path}")
    with pkg_path.open("rb") as handle:
        magic = handle.read(4)
    if magic != PKG_MAGIC_BYTES:
        raise ReleaseError(
            f"{pkg_path} does not have fake PKG magic {PKG_MAGIC_HEX} "
            f"(got {magic.hex()})"
        )
    pkg_sha = sha256_file(pkg_path)

    if report_path is not None:
        _validate_package_report(report_path, pkg_name, pkg_bytes, pkg_sha)
    if build_info_path is not None:
        _validate_build_info(build_info_path, pkg_name, pkg_bytes, pkg_sha)
    if reproduce_path is not None and not reproduce_path.is_file():
        raise ReleaseError(f"reproduce script not found: {reproduce_path}")

    out_dir = out_dir.expanduser().resolve()
    if out_dir == pkg_path.resolve().parent:
        raise ReleaseError(
            "release directory must differ from the PKG directory (refusing to mix full "
            "PKG and split parts); use --out <pkg-dir>/release"
        )
    if out_dir.exists():
        if not out_dir.is_dir():
            raise ReleaseError(f"--out exists and is not a directory: {out_dir}")
        entries = list(out_dir.iterdir())
        if entries:
            if not force:
                raise ReleaseError(f"release directory is not empty: {out_dir} (use --force to replace)")
            shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Split into chunks with bounded memory; hash each part + concatenation.
    part_count = (pkg_bytes + chunk_bytes - 1) // chunk_bytes
    parts: list[dict] = []
    combined = hashlib.sha256()
    written_total = 0
    with pkg_path.open("rb") as src:
        for index in range(part_count):
            remaining = min(chunk_bytes, pkg_bytes - written_total)
            name = part_name(pkg_name, index)
            part_path = out_dir / name
            digest = hashlib.sha256()
            part_written = 0
            with part_path.open("wb") as dst:
                while remaining > 0:
                    block = src.read(min(READ_BLOCK, remaining))
                    if not block:
                        raise ReleaseError(
                            f"unexpected EOF while splitting {pkg_path} at part {name}"
                        )
                    dst.write(block)
                    digest.update(block)
                    combined.update(block)
                    remaining -= len(block)
                    part_written += len(block)
            part_sha = digest.hexdigest()
            if part_written > chunk_bytes or part_written >= MAX_ASSET_BYTES:
                raise ReleaseError(f"part {name} size {part_written} exceeds limits")
            parts.append({"name": name, "bytes": part_written, "sha256": part_sha})
            written_total += part_written
    if written_total != pkg_bytes:
        raise ReleaseError(f"split wrote {written_total} bytes != PKG size {pkg_bytes}")
    if combined.hexdigest() != pkg_sha:
        raise ReleaseError(
            f"split concatenation sha256 {combined.hexdigest()} != PKG sha256 {pkg_sha}"
        )

    # 2. Copy metadata artifacts into the release directory.
    shipped_files: list[dict] = []

    def _copy_meta(src: Path | None) -> None:
        if src is None:
            return
        src = src.expanduser().resolve()
        dst_name = _validate_release_name(src.name, "release file")
        if dst_name in RESERVED_NAMES or dst_name.endswith(".pkg") or ".part-" in dst_name:
            raise ReleaseError(f"metadata file name collides with release naming: {dst_name!r}")
        dst = out_dir / dst_name
        if dst.exists():
            raise ReleaseError(f"duplicate release metadata file name: {dst_name!r}")
        shutil.copyfile(src, dst)
        size = dst.stat().st_size
        digest = sha256_file(dst)
        shipped_files.append({"name": dst_name, "bytes": size, "sha256": digest})

    _copy_meta(report_path)
    _copy_meta(build_info_path)
    _copy_meta(reproduce_path)

    # 3. release-manifest.json.
    manifest = {
        "schema": SCHEMA,
        "generated_utc": generated_utc or utc_now(),
        "package": {
            "name": pkg_name,
            "bytes": pkg_bytes,
            "sha256": pkg_sha,
            "magic": PKG_MAGIC_HEX,
        },
        "split": {
            "algorithm": "concatenate parts in listed order",
            "chunk_bytes": chunk_bytes,
            "part_count": part_count,
            "part_size_limit_bytes": MAX_ASSET_BYTES,
            "max_part_bytes": max(part["bytes"] for part in parts),
            "naming": f"{pkg_name}.part-aa .. {part_name(pkg_name, part_count - 1)}",
        },
        "parts": parts,
        "files": shipped_files,
        "join": {
            "command": (
                "python scripts/ps4/release_split.py join --release-dir <release-dir> "
                f"--out <path>/{pkg_name}"
            ),
            "verify_command": "python scripts/ps4/release_split.py verify --release-dir <release-dir>",
            "sha256sums": SUMS_NAME,
        },
    }
    manifest_path = out_dir / MANIFEST_NAME
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    manifest_sha = sha256_file(manifest_path)

    # 4. SHA256SUMS.txt over every shipped file + release-manifest.json.
    sums_entries: list[tuple[str, str]] = []
    for part in parts:
        sums_entries.append((part["sha256"], part["name"]))
    for record in shipped_files:
        sums_entries.append((record["sha256"], record["name"]))
    sums_entries.append((manifest_sha, MANIFEST_NAME))
    _write_sums(out_dir / SUMS_NAME, pkg_name, pkg_bytes, pkg_sha, sums_entries)

    # 5. Verify the release directory before returning success.
    summary = verify_release(out_dir)
    summary["release_dir"] = str(out_dir)
    return summary


def join_release(release_dir: Path, out_path: Path, *, force: bool = False) -> dict:
    release_dir = release_dir.expanduser().resolve()
    out_path = out_path.expanduser().resolve()
    if not release_dir.is_dir():
        raise ReleaseError(f"release directory not found: {release_dir}")
    if out_path == release_dir or release_dir in out_path.parents:
        raise ReleaseError(
            f"join output {out_path} must be outside the release directory {release_dir}"
        )
    if out_path.exists() and not force:
        raise ReleaseError(f"join output already exists: {out_path} (use --force to overwrite)")
    summary = verify_release(release_dir)
    manifest = load_manifest(release_dir)
    package = manifest["package"]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(f".{out_path.name}.join-{os.getpid()}.tmp")
    digest = hashlib.sha256()
    written = 0
    try:
        with tmp_path.open("wb") as dst:
            for part in manifest["parts"]:
                with (release_dir / part["name"]).open("rb") as src:
                    while True:
                        block = src.read(READ_BLOCK)
                        if not block:
                            break
                        dst.write(block)
                        digest.update(block)
                        written += len(block)
        if written != package["bytes"]:
            raise ReleaseError(f"joined size {written} != manifest {package['bytes']}")
        joined_sha = digest.hexdigest()
        if joined_sha != package["sha256"]:
            raise ReleaseError(f"joined sha256 {joined_sha} != manifest {package['sha256']}")
        os.replace(tmp_path, out_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    summary["joined_path"] = str(out_path)
    summary["joined_bytes"] = written
    summary["joined_sha256"] = joined_sha
    return summary


def _print_verify(summary: dict) -> None:
    pkg = summary["package"]
    print(
        f"[release-split] verify OK: package={pkg['name']} bytes={pkg['bytes']} "
        f"sha256={pkg['sha256']} parts={summary['parts']} "
        f"joined_sha256={summary['joined_sha256']}",
        flush=True,
    )
    if summary.get("full_pkg_verified"):
        print(f"[release-split] full PKG verified: {summary['full_pkg_verified']}", flush=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Split a built PS4 fake PKG into <2 GiB release parts, verify a split "
            "release, or join parts back into the exact original PKG."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    split = sub.add_parser("split", help="split a PKG into release parts + manifests/checksums")
    split.add_argument("--pkg", required=True, help="built <content-id>.pkg")
    split.add_argument("--out", required=True, help="release output directory (must differ from PKG dir)")
    split.add_argument(
        "--chunk-size",
        type=int,
        default=DEFAULT_CHUNK_BYTES,
        help=f"max bytes per part (strictly < 2 GiB; default {DEFAULT_CHUNK_BYTES} = 1,900 MiB)",
    )
    split.add_argument("--report", default=None, help="package-report.json to validate + ship")
    split.add_argument("--build-info", default=None, help="build-info.txt to validate + ship")
    split.add_argument("--reproduce", default=None, help="reproduction shell script to ship")
    split.add_argument("--force", action="store_true", help="replace a non-empty release dir")
    split.add_argument("--generated-utc", default=None, help="manifest timestamp override (testing)")

    verify = sub.add_parser("verify", help="verify a split release directory")
    verify.add_argument("--release-dir", required=True)
    verify.add_argument("--full-pkg", default=None, help="optional joined full PKG to compare")
    verify.add_argument("--json", action="store_true", help="print the summary as JSON")

    join = sub.add_parser("join", help="join release parts into the exact original PKG")
    join.add_argument("--release-dir", required=True)
    join.add_argument("--out", required=True, help="output PKG path (outside the release dir)")
    join.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    join.add_argument("--json", action="store_true", help="print the summary as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "split":
            summary = split_release(
                pkg_path=Path(args.pkg),
                out_dir=Path(args.out),
                chunk_bytes=args.chunk_size,
                report_path=Path(args.report) if args.report else None,
                build_info_path=Path(args.build_info) if args.build_info else None,
                reproduce_path=Path(args.reproduce) if args.reproduce else None,
                force=bool(args.force),
                generated_utc=args.generated_utc,
            )
            pkg = summary["package"]
            print(
                f"[release-split] split OK: package={pkg['name']} bytes={pkg['bytes']} "
                f"sha256={pkg['sha256']} parts={summary['parts']} "
                f"chunk_bytes={summary['chunk_bytes']}",
                flush=True,
            )
            release_dir = Path(summary["release_dir"])
            manifest = load_manifest(release_dir)
            for part in manifest["parts"]:
                print(
                    f"[release-split] part {part['name']} bytes={part['bytes']} "
                    f"sha256={part['sha256']}",
                    flush=True,
                )
            print(f"[release-split] release dir: {release_dir}", flush=True)
            print(f"[release-split] checksums: {release_dir / SUMS_NAME}", flush=True)
            _print_verify(summary)
            return 0
        if args.command == "verify":
            summary = verify_release(
                Path(args.release_dir), Path(args.full_pkg) if args.full_pkg else None
            )
            if args.json:
                print(json.dumps(summary, indent=2, sort_keys=True))
            else:
                _print_verify(summary)
            return 0
        if args.command == "join":
            summary = join_release(Path(args.release_dir), Path(args.out), force=bool(args.force))
            if args.json:
                print(json.dumps(summary, indent=2, sort_keys=True))
            else:
                print(
                    f"[release-split] join OK: {summary['joined_path']} "
                    f"bytes={summary['joined_bytes']} sha256={summary['joined_sha256']}",
                    flush=True,
                )
                _print_verify(summary)
            return 0
    except ReleaseError as exc:
        print(f"release-split: error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"release-split: I/O error: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
