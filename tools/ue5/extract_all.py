#!/usr/bin/env python3
"""Full verified extraction runner for the shipped Windows UE5 build (task a13).

Resolves every archive entry from the original Windows game cache and writes a
deterministic extraction tree plus a split JSONL manifest
(``manifest.part-NNN.jsonl``, line-boundary chunks of at most 4 MiB) and
``summary.json``:

* IoStore main container (TOC v8, ``PUKEY_GODDESS_SHOT_TRICK-Windows.utoc/.ucas``)
  - all 5,365 directory-index file entries (4,201 packages: 4,201
    ``ExportBundleData`` + 1,162 ``BulkData`` chunks, plus 2
    ``ShaderCodeLibrary`` chunks), resolved through the committed
    ``analysis/iostore`` artifacts and cross-checked against
    ``tools/iostore`` (``utoc_parser.py`` + ``package_index.py``);
  - all 605 unindexed main chunks (604 ``ShaderCode`` + 1 ``ContainerHeader``);
  - all 1 global-container chunk (``ScriptObjects``).
* Legacy pak v12 (``PUKEY_GODDESS_SHOT_TRICK-Windows.pak``)
  - all 4,633 directory-index entries, resolved and validated through
    ``tools/ue5/pak_legacy_parser.py``.

Oodle-compressed blocks (IoStore method index 1, Pak footer slot ``Oodle``) are
decompressed through a caller-supplied Oodle runtime DLL exporting
``OodleLZ_Decompress`` (``--oodle-dll PATH`` or ``DG_OODLE_DLL``).  Neither the
DLL nor any extracted game data is ever committed by this script; the output
defaults to ``C:\\dgps4-cache\\extracted\\full`` outside the repository.

Verification performed for every extracted item:

* IoStore: BLAKE3 (first 20 bytes) == the 20-byte FIoHash in the TOC chunk meta
  table (all 5,971 main + global chunks, including Oodle-compressed ones).
* Pak: SHA-1 of the raw stored bytes (compressed stream for Oodle entries,
  plaintext for stored entries) == the 20-byte hash in the on-disk FPakEntry
  header (all 4,633 entries), plus the pak parser's index/path-hash/directory
  index SHA-1 and header validation.
* All source containers are SHA-256 checked against the committed analysis
  artifacts before extraction.
* Every extracted file gets SHA-256, SHA-1 (plaintext) and BLAKE3-256 hashes in
  the deterministic manifest.  The manifest is split into deterministic
  <=4 MiB line-boundary JSONL parts so publishing into the repository never
  creates a file above the 5 MiB repository hygiene limit; concatenating the
  parts in numeric order is byte-identical to the canonical manifest.

A compatible Oodle runtime DLL is required; this tool does not redistribute
Oodle binaries.  Optional native ``blake3`` acceleration is used when the
``blake3`` Python package is importable (``pip install blake3``); otherwise a
pure-Python BLAKE3 fallback from ``tools/ue5/decompress_probe.py`` is used
(correct but slow on multi-gigabyte inputs).

Usage (from the repository root)::

    python tools\\ue5\\extract_all.py \\
        --oodle-dll C:\\path\\to\\oodle-data-shared.dll \\
        --out C:\\dgps4-cache\\extracted\\full \\
        --publish-dir analysis\\extraction

Exit codes: 0 all resolved entries extracted and verified; 1 one or more
extraction failures or hash mismatches (listed in summary.json); 2 invalid
arguments/inputs, missing Oodle DLL, or container/analysis validation error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
IOSTORE_DIR = REPO_ROOT / "tools" / "iostore"
UE5_DIR = REPO_ROOT / "tools" / "ue5"
for _path in (str(IOSTORE_DIR), str(UE5_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import package_index  # noqa: E402  (tools/iostore/package_index.py)
import pak_legacy_parser  # noqa: E402  (tools/ue5/pak_legacy_parser.py)
import utoc_parser  # noqa: E402  (tools/iostore/utoc_parser.py)
import decompress_probe  # noqa: E402  (tools/ue5/decompress_probe.py)

try:  # optional native acceleration, same switch as decompress_probe.py
    import blake3 as _native_blake3  # type: ignore
except Exception:  # pragma: no cover - depends on environment
    _native_blake3 = None

TOOL_NAME = "tools/ue5/extract_all.py"
SUMMARY_SCHEMA = "dgps4-full-extraction-summary-v1"
MANIFEST_SCHEMA = "dgps4-full-extraction-manifest-v1"
MANIFEST_NAME = "manifest.jsonl"  # logical/canonical concatenated name (not written)
MANIFEST_PART_TEMPLATE = "manifest.part-{index:03d}.jsonl"
MANIFEST_PART_GLOB = "manifest.part-*.jsonl"
MANIFEST_MAX_PART_BYTES = 4 * 1024 * 1024  # 4 MiB, below the 5 MiB repo limit
SUMMARY_NAME = "summary.json"

DEFAULT_ORIGINAL = Path(r"C:\dgps4-cache\original")
DEFAULT_OUT = Path(r"C:\dgps4-cache\extracted\full")
DEFAULT_ANALYSIS_DIR = REPO_ROOT / "analysis" / "iostore"
DEFAULT_PAK_ANALYSIS = REPO_ROOT / "analysis" / "pak" / "pak_summary.json"

PROJECT_NAME = "PUKEY_GODDESS_SHOT_TRICK"
MAIN_PAK_NAME = "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
MAIN_UTOC_NAME = "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"
MAIN_UCAS_NAME = "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"
GLOBAL_UTOC_NAME = "global.utoc"
GLOBAL_UCAS_NAME = "global.ucas"

EXPECTED_DIRECTORY_FILES = 5365
EXPECTED_PAK_ENTRIES = 4633
EXPECTED_MAIN_CHUNKS = 5970
EXPECTED_UNINDEXED_MAIN = 605
EXPECTED_GLOBAL_CHUNKS = 1

BLAKE3_EMPTY_SHA256 = (
    "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262"
)
BLAKE3_ABC_SHA256 = (
    "6437b3ac38465133ffb63b75273a8db548c558465d79db03fd359c6cd5bd9d85"
)


class ExtractionError(RuntimeError):
    """Expected user-facing failure (invalid inputs or container validation)."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def blake3_backend() -> str:
    return "python-blake3-native" if _native_blake3 is not None else "pure-python"


def blake3_32(data: bytes) -> bytes:
    if _native_blake3 is not None:
        return _native_blake3.blake3(data).digest()
    return decompress_probe.blake3_pure(data, 32)


def verify_blake3_selfcheck() -> None:
    got_empty = blake3_32(b"").hex()
    got_abc = blake3_32(b"abc").hex()
    if got_empty != BLAKE3_EMPTY_SHA256 or got_abc != BLAKE3_ABC_SHA256:
        raise ExtractionError(
            "BLAKE3 self-check failed: "
            f"empty={got_empty} (want {BLAKE3_EMPTY_SHA256}), "
            f"abc={got_abc} (want {BLAKE3_ABC_SHA256})"
        )


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_line(obj: Dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def build_manifest_parts(
    records: Sequence[Dict[str, Any]],
    max_part_bytes: int = MANIFEST_MAX_PART_BYTES,
) -> Tuple[List[Dict[str, Any]], List[bytes]]:
    """Split sorted manifest records into deterministic <=max_part_bytes chunks.

    Chunks are cut only on line boundaries; a single record longer than the
    limit is still emitted intact as its own part (with a size warning left to
    callers).  Concatenating part bytes in numeric order reproduces the
    canonical manifest JSONL byte-for-byte.
    """
    parts: List[Dict[str, Any]] = []
    chunks: List[bytes] = []
    current: List[bytes] = []
    current_bytes = 0
    current_records = 0

    def flush() -> None:
        nonlocal current, current_bytes, current_records
        if not current:
            return
        data = b"".join(current)
        index = len(parts)
        parts.append(
            {
                "file": MANIFEST_PART_TEMPLATE.format(index=index),
                "bytes": len(data),
                "records": current_records,
                "sha256": sha256_bytes(data),
            }
        )
        chunks.append(data)
        current = []
        current_bytes = 0
        current_records = 0

    for rec in records:
        line = (json_line(rec) + "\n").encode("utf-8")
        if current and current_bytes + len(line) > max_part_bytes:
            flush()
        current.append(line)
        current_bytes += len(line)
        current_records += 1
    flush()
    return parts, chunks


def safe_rel_path(rel_path: str, what: str = "path") -> str:
    p = rel_path.replace("\\", "/")
    if not p or p.startswith("/") or ":" in p:
        raise ExtractionError(f"unsafe {what}: {rel_path!r}")
    parts = p.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ExtractionError(f"unsafe {what}: {rel_path!r}")
    return p


def write_output_file(out_dir: Path, output_rel: str, data: bytes) -> Path:
    rel = safe_rel_path(output_rel, "output path")
    dest = out_dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "wb") as fh:
        fh.write(data)
    return dest


def check_output_dir_safe(out_dir: Path) -> Path:
    resolved = out_dir.resolve()
    if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
        raise ExtractionError(
            f"refusing to extract into the repository ({resolved}); "
            "use a path under C:\\dgps4-cache"
        )
    if resolved == Path(resolved.anchor) or resolved == Path.home().resolve():
        raise ExtractionError(f"refusing unsafe output directory: {resolved}")
    return resolved


def check_output_dir_available(out_dir: Path, force: bool) -> bool:
    """Return True when an existing directory will be replaced with --force."""
    if not out_dir.exists():
        return False
    if not out_dir.is_dir():
        raise ExtractionError(f"output path exists and is not a directory: {out_dir}")
    entries = list(out_dir.iterdir())
    if not entries:
        return False
    if not force:
        raise ExtractionError(
            f"output directory is not empty: {out_dir}; pass --force to replace it"
        )
    return True


# ---------------------------------------------------------------------------
# Analysis/input loading and validation
# ---------------------------------------------------------------------------


def resolve_paks_dir(original_dir: Path) -> Path:
    candidates = [
        original_dir / PROJECT_NAME / "Content" / "Paks",
        original_dir / "Content" / "Paks",
    ]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    raise ExtractionError(
        f"could not find Content/Paks under --original {original_dir} "
        f"(tried {candidates[0]} and {candidates[1]})"
    )


def read_jsonl_checked(
    path: Path, artifact_meta: Dict[str, Any]
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    if not path.is_file():
        raise ExtractionError(f"missing analysis artifact: {path}")
    raw = path.read_bytes()
    actual = {
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
    }
    lines = raw.decode("utf-8").splitlines()
    actual["records"] = len([line for line in lines if line.strip()])
    for key in ("bytes", "sha256", "records"):
        if key in artifact_meta and artifact_meta[key] != actual[key]:
            raise ExtractionError(
                f"analysis artifact mismatch for {path.name}: {key} "
                f"actual={actual[key]} expected={artifact_meta[key]}"
            )
    records = [json.loads(line) for line in lines if line.strip()]
    return records, actual


def load_iostore_analysis(
    analysis_dir: Path, paks_dir: Path
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any], Dict[str, Any]]:
    summary_path = analysis_dir / "summary.json"
    packages_path = analysis_dir / "packages.jsonl"
    unindexed_path = analysis_dir / "unindexed_chunks.jsonl"
    for path in (summary_path, packages_path, unindexed_path):
        if not path.is_file():
            raise ExtractionError(f"missing analysis/iostore artifact: {path}")
    summary_raw = summary_path.read_bytes()
    summary = json.loads(summary_raw.decode("utf-8"))
    artifacts = summary.get("artifacts", {})
    packages, packages_info = read_jsonl_checked(
        packages_path, artifacts.get("packages.jsonl", {})
    )
    unindexed, unindexed_info = read_jsonl_checked(
        unindexed_path, artifacts.get("unindexed_chunks.jsonl", {})
    )
    if "packages.jsonl" not in artifacts or "unindexed_chunks.jsonl" not in artifacts:
        raise ExtractionError("analysis/iostore/summary.json lacks artifact hashes")

    source_meta = summary.get("source_files", {})
    source_info: Dict[str, Dict[str, Any]] = {}
    for name in (MAIN_UTOC_NAME, MAIN_UCAS_NAME, GLOBAL_UTOC_NAME, GLOBAL_UCAS_NAME):
        path = paks_dir / name
        if not path.is_file():
            raise ExtractionError(f"missing original container: {path}")
        expected = source_meta.get(name)
        if not expected:
            raise ExtractionError(f"analysis/iostore/summary.json lacks source hash for {name}")
        actual_size = path.stat().st_size
        actual_sha = sha256_file(path)
        if actual_size != expected.get("size_bytes") or actual_sha != expected.get("sha256"):
            raise ExtractionError(
                f"source container {name} does not match analysis/iostore summary: "
                f"size {actual_size} vs {expected.get('size_bytes')}, "
                f"sha256 {actual_sha} vs {expected.get('sha256')}"
            )
        source_info[name] = {
            "size_bytes": actual_size,
            "sha256": actual_sha,
            "matches_analysis": True,
        }

    analysis_info = {
        "summary_sha256": sha256_bytes(summary_raw),
        "summary_bytes": len(summary_raw),
        "packages.jsonl": packages_info,
        "unindexed_chunks.jsonl": unindexed_info,
    }
    return packages, unindexed, summary, {"analysis": analysis_info, "source_files": source_info}


def build_indexed_entries(
    packages: Sequence[Dict[str, Any]],
    summary: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Derive the 5,365 directory-index file entries from analysis/iostore."""
    entries: List[Dict[str, Any]] = []
    for package in packages:
        package_path = package["pak_path"]
        for chunk in package["chunks"]:
            ctype = chunk["type"]
            if ctype == "ExportBundleData":
                rel = package_path
            elif ctype == "BulkData":
                base, dot, ext = package_path.rpartition(".")
                if dot != "." or ext.lower() not in ("uasset", "umap"):
                    raise ExtractionError(
                        f"cannot derive .ubulk path for package {package_path!r}"
                    )
                rel = base + ".ubulk"
            else:
                raise ExtractionError(
                    f"unexpected package chunk type {ctype!r} in {package_path!r}"
                )
            entries.append(
                {
                    "toc_index": chunk["toc_index"],
                    "rel_path": rel,
                    "chunk_record": chunk,
                    "origin": "analysis/iostore/packages.jsonl",
                    "package_path": package["package_path"],
                    "package_id": package["package_id"],
                }
            )
    for rec in summary.get("non_package_directory_entries", []):
        entries.append(
            {
                "toc_index": rec["toc_index"],
                "rel_path": rec["pak_path"],
                "chunk_record": rec,
                "origin": "analysis/iostore/summary.json:non_package_directory_entries",
                "package_path": None,
                "package_id": None,
            }
        )
    if len(entries) != EXPECTED_DIRECTORY_FILES:
        raise ExtractionError(
            f"analysis/iostore resolves {len(entries)} directory entries, "
            f"expected {EXPECTED_DIRECTORY_FILES}"
        )
    paths = [e["rel_path"] for e in entries]
    toc_indices = [e["toc_index"] for e in entries]
    if len(set(paths)) != len(paths):
        raise ExtractionError("duplicate directory-index path in analysis/iostore entries")
    if len(set(toc_indices)) != len(toc_indices):
        raise ExtractionError("duplicate toc_index in analysis/iostore entries")
    return entries


def check_chunk_record(
    rec: Dict[str, Any],
    chunk: Dict[str, Any],
    label: str,
) -> None:
    checks = (
        ("chunk_id", chunk["chunk_id"], rec["id"]),
        ("chunk_type", chunk["chunk_type_name"], rec["type"]),
        ("chunk_type_id", chunk["chunk_type"], rec["type_id"]),
        ("offset", chunk["offset"], rec["offset"]),
        ("length", chunk["length"], rec["length"]),
        ("compressed", bool(chunk["compressed"]), bool(rec["compressed"])),
    )
    for field, actual, expected in checks:
        if actual != expected:
            raise ExtractionError(
                f"analysis/TOC mismatch for {label} field {field}: "
                f"TOC={actual!r} analysis={expected!r}"
            )


def validate_and_resolve(
    paks_dir: Path,
    packages: Sequence[Dict[str, Any]],
    unindexed: Sequence[Dict[str, Any]],
    summary: Dict[str, Any],
    pak_analysis_path: Path,
) -> Dict[str, Any]:
    main_utoc = paks_dir / MAIN_UTOC_NAME
    global_utoc = paks_dir / GLOBAL_UTOC_NAME
    main_pak = paks_dir / MAIN_PAK_NAME

    main_parsed = utoc_parser.parse_utoc(main_utoc, compute_file_hashes=False)
    if not main_parsed["validation"]["ok"]:
        raise ExtractionError(
            "utoc_parser validation failed for main TOC: "
            + ", ".join(main_parsed["validation"].get("failures", []))
        )
    global_parsed = utoc_parser.parse_utoc(global_utoc, compute_file_hashes=False)
    if not global_parsed["validation"]["ok"]:
        raise ExtractionError(
            "utoc_parser validation failed for global TOC: "
            + ", ".join(global_parsed["validation"].get("failures", []))
        )
    main_chunks = main_parsed["chunks"]
    global_chunks = global_parsed["chunks"]
    if len(main_chunks) != EXPECTED_MAIN_CHUNKS:
        raise ExtractionError(
            f"main TOC has {len(main_chunks)} chunks, expected {EXPECTED_MAIN_CHUNKS}"
        )
    if len(global_chunks) != EXPECTED_GLOBAL_CHUNKS:
        raise ExtractionError(
            f"global TOC has {len(global_chunks)} chunks, expected {EXPECTED_GLOBAL_CHUNKS}"
        )
    main_container_id = f"{main_parsed['header']['ContainerId']:016x}"
    global_container_id = f"{global_parsed['header']['ContainerId']:016x}"

    # Cross-check tools/iostore/package_index.py TOC + directory index.
    main_toc_info = package_index.parse_toc(main_utoc)
    if len(main_toc_info.chunk_ids) != EXPECTED_MAIN_CHUNKS:
        raise ExtractionError(
            f"package_index parsed {len(main_toc_info.chunk_ids)} main chunks, "
            f"expected {EXPECTED_MAIN_CHUNKS}"
        )
    method_list = list(main_toc_info.compression_methods)
    if len(method_list) != main_parsed["header"]["CompressionMethodNameCount"]:
        raise ExtractionError(
            f"compression method table mismatch: package_index={method_list!r}, "
            f"utoc_parser count={main_parsed['header']['CompressionMethodNameCount']}"
        )
    for name in method_list:
        if name.lower() != "oodle":
            raise ExtractionError(f"unsupported IoStore compression method: {name!r}")
    main_di = package_index.parse_directory_index(
        main_toc_info.directory_index, f"{main_utoc.name}:directory_index"
    )
    if len(main_di.files) != EXPECTED_DIRECTORY_FILES:
        raise ExtractionError(
            f"directory index has {len(main_di.files)} files, expected "
            f"{EXPECTED_DIRECTORY_FILES}"
        )

    indexed_entries = build_indexed_entries(packages, summary)
    actual_by_toc = {f.user_data: f.rel_path for f in main_di.files}
    expected_by_toc = {e["toc_index"]: e["rel_path"] for e in indexed_entries}
    if len(actual_by_toc) != len(main_di.files):
        raise ExtractionError("duplicate user_data in directory index")
    if set(actual_by_toc) != set(expected_by_toc):
        raise ExtractionError(
            "analysis/iostore directory entries do not cover the same TOC indices as "
            "the actual directory index"
        )
    for toc_index, actual_path in actual_by_toc.items():
        if expected_by_toc[toc_index] != actual_path:
            raise ExtractionError(
                f"directory-index path mismatch at toc_index {toc_index}: "
                f"actual={actual_path!r} analysis={expected_by_toc[toc_index]!r}"
            )
    for entry in indexed_entries:
        chunk = main_chunks[entry["toc_index"]]
        check_chunk_record(
            entry["chunk_record"], chunk, f"indexed toc_index={entry['toc_index']} ({entry['rel_path']})"
        )
        entry["chunk"] = chunk

    unindexed_main = [r for r in unindexed if r["container"] == "main"]
    unindexed_global = [r for r in unindexed if r["container"] == "global"]
    if len(unindexed_main) != EXPECTED_UNINDEXED_MAIN:
        raise ExtractionError(
            f"expected {EXPECTED_UNINDEXED_MAIN} unindexed main chunks, got {len(unindexed_main)}"
        )
    if len(unindexed_global) != EXPECTED_GLOBAL_CHUNKS:
        raise ExtractionError(
            f"expected {EXPECTED_GLOBAL_CHUNKS} global chunks, got {len(unindexed_global)}"
        )
    unindexed_main_resolved = []
    for rec in unindexed_main:
        chunk = main_chunks[rec["toc_index"]]
        check_chunk_record(rec, chunk, f"unindexed main toc_index={rec['toc_index']}")
        if rec["container_file"] != MAIN_UTOC_NAME or rec["container_id"] != main_container_id:
            raise ExtractionError(
                f"unindexed main record container mismatch at toc_index {rec['toc_index']}"
            )
        item = dict(rec)
        item["chunk"] = chunk
        unindexed_main_resolved.append(item)
    unindexed_global_resolved = []
    for rec in unindexed_global:
        if rec["toc_index"] != 0:
            raise ExtractionError(f"global unindexed chunk has toc_index {rec['toc_index']}")
        chunk = global_chunks[0]
        check_chunk_record(rec, chunk, "unindexed global toc_index=0")
        if rec["container_file"] != GLOBAL_UTOC_NAME or rec["container_id"] != global_container_id:
            raise ExtractionError("global unindexed record container mismatch")
        item = dict(rec)
        item["chunk"] = chunk
        unindexed_global_resolved.append(item)

    indexed_toc = {e["toc_index"] for e in indexed_entries}
    unindexed_main_toc = {r["toc_index"] for r in unindexed_main_resolved}
    if not indexed_toc.isdisjoint(unindexed_main_toc):
        raise ExtractionError("TOC index appears in both indexed and unindexed sets")
    if indexed_toc | unindexed_main_toc != set(range(len(main_chunks))):
        raise ExtractionError("indexed + unindexed main chunks do not cover all TOC indices")

    # Pak validation through tools/ue5/pak_legacy_parser.py + source hash check.
    if not main_pak.is_file():
        raise ExtractionError(f"missing original pak: {main_pak}")
    if not pak_analysis_path.is_file():
        raise ExtractionError(f"missing pak analysis summary: {pak_analysis_path}")
    pak_analysis_raw = pak_analysis_path.read_bytes()
    pak_analysis = json.loads(pak_analysis_raw.decode("utf-8"))
    expected_pak = pak_analysis.get("source", {})
    parsed_pak = pak_legacy_parser.parse_pak(main_pak, verify_uncompressed_hashes=True)
    pak_validation = parsed_pak["validation"]
    if not pak_validation.ok:
        raise ExtractionError("pak_legacy_parser validation failed for main pak")
    if (
        parsed_pak["file_size"] != expected_pak.get("size_bytes")
        or parsed_pak["pak_sha256"] != expected_pak.get("sha256")
    ):
        raise ExtractionError(
            f"pak source mismatch: size {parsed_pak['file_size']} vs "
            f"{expected_pak.get('size_bytes')}, sha256 {parsed_pak['pak_sha256']} vs "
            f"{expected_pak.get('sha256')}"
        )
    pak_entries = parsed_pak["entries"]
    if len(pak_entries) != EXPECTED_PAK_ENTRIES:
        raise ExtractionError(
            f"pak parser returned {len(pak_entries)} entries, expected {EXPECTED_PAK_ENTRIES}"
        )

    return {
        "main_parsed": main_parsed,
        "global_parsed": global_parsed,
        "main_chunks": main_chunks,
        "global_chunks": global_chunks,
        "main_container_id": main_container_id,
        "global_container_id": global_container_id,
        "indexed_entries": indexed_entries,
        "unindexed_main": unindexed_main_resolved,
        "unindexed_global": unindexed_global_resolved,
        "parsed_pak": parsed_pak,
        "pak_entries": pak_entries,
        "pak_analysis": {
            "pak_summary_sha256": sha256_bytes(pak_analysis_raw),
            "pak_summary_bytes": len(pak_analysis_raw),
            "pak_sha256": parsed_pak["pak_sha256"],
            "pak_size_bytes": parsed_pak["file_size"],
            "matches_analysis": True,
        },
    }


# ---------------------------------------------------------------------------
# Decompression/extraction primitives
# ---------------------------------------------------------------------------


def extract_iostore_chunk(
    fh: Any,
    chunk: Dict[str, Any],
    block_size: int,
    method_names: Dict[int, str],
    oodle: decompress_probe.OodleRuntime,
) -> bytes:
    offset = chunk["offset"]
    length = chunk["length"]
    blocks = chunk["blocks"]
    if length == 0:
        return b""
    remaining = length
    in_block = offset % block_size
    data = bytearray()
    for bi, (phys_offset, csize, usize, midx) in enumerate(blocks):
        if remaining <= 0:
            break
        fh.seek(phys_offset)
        raw = fh.read(csize)
        if len(raw) != csize:
            raise ExtractionError(
                f"block {bi} short read at ucas offset {phys_offset}: "
                f"{len(raw)}/{csize} bytes"
            )
        if midx == 0:
            if csize != usize:
                raise ExtractionError(
                    f"block {bi} stored size {csize} != uncompressed size {usize}"
                )
            plain = raw
        else:
            label = method_names.get(midx, "")
            if label.lower() != "oodle":
                raise ExtractionError(
                    f"block {bi} uses unsupported compression method index {midx} "
                    f"({label!r})"
                )
            plain = oodle.decompress(raw, usize)
        if len(plain) != usize:
            raise ExtractionError(
                f"block {bi} produced {len(plain)} bytes, expected {usize}"
            )
        if in_block >= len(plain):
            raise ExtractionError(
                f"block {bi} has no data at in-block offset {in_block} (size {usize})"
            )
        take = min(remaining, len(plain) - in_block)
        data.extend(plain[in_block:in_block + take])
        remaining -= take
        in_block = 0
    if remaining != 0:
        raise ExtractionError(
            f"blocks ended with {remaining} of {length} bytes still required"
        )
    if len(data) != length:
        raise ExtractionError(
            f"assembled {len(data)} bytes, expected chunk length {length}"
        )
    return bytes(data)


def extract_pak_entry(
    fh: Any,
    entry: Any,
    oodle: decompress_probe.OodleRuntime,
) -> Tuple[bytes, str, int]:
    """Return (plaintext, sha1_of_raw_stored_bytes_hex, stored_size)."""
    local = entry.local
    if local.method_index == 0:
        fh.seek(entry.data_offset)
        stored = fh.read(local.compressed_size)
        if len(stored) != local.compressed_size:
            raise ExtractionError(
                f"short read of stored entry: {len(stored)}/{local.compressed_size} bytes"
            )
        if len(stored) != local.uncompressed_size:
            raise ExtractionError(
                f"stored entry size {len(stored)} != uncompressed size "
                f"{local.uncompressed_size}"
            )
        return stored, hashlib.sha1(stored).hexdigest(), len(stored)

    method = entry.compression_method or ""
    if method.lower() != "oodle":
        raise ExtractionError(
            f"unsupported pak compression method index {local.method_index} ({method!r})"
        )
    block_size = local.compression_block_size
    if block_size <= 0:
        raise ExtractionError(f"invalid compression block size {block_size}")
    fh.seek(entry.data_offset)
    stored = fh.read(local.compressed_size)
    if len(stored) != local.compressed_size:
        raise ExtractionError(
            f"short read of compressed entry: {len(stored)}/{local.compressed_size} bytes"
        )
    stored_sha1 = hashlib.sha1(stored).hexdigest()
    if not local.blocks:
        raise ExtractionError("compressed entry has no block table")
    output = bytearray()
    remaining = local.uncompressed_size
    cursor = 0
    for bi, (start, end) in enumerate(local.blocks):
        rel_start = start - local.header_size
        rel_end = end - local.header_size
        if rel_start != cursor or rel_end < rel_start or rel_end > len(stored):
            raise ExtractionError(
                f"block {bi} range [{start},{end}) is inconsistent with stored payload "
                f"(header_size={local.header_size}, stored_size={len(stored)})"
            )
        raw = stored[rel_start:rel_end]
        want = min(block_size, remaining)
        if want <= 0:
            raise ExtractionError(f"block {bi} has no output space")
        plain = oodle.decompress(raw, want)
        if len(plain) != want:
            raise ExtractionError(
                f"block {bi} decompressed to {len(plain)} bytes, expected {want}"
            )
        output.extend(plain)
        remaining -= want
        cursor = rel_end
    if cursor != len(stored):
        raise ExtractionError(
            f"block table consumed {cursor} of {len(stored)} stored bytes"
        )
    if remaining != 0:
        raise ExtractionError(f"blocks ended with {remaining} bytes still required")
    if len(output) != local.uncompressed_size:
        raise ExtractionError(
            f"decompressed {len(output)} bytes, expected {local.uncompressed_size}"
        )
    return bytes(output), stored_sha1, len(stored)


# ---------------------------------------------------------------------------
# Manifest record builders
# ---------------------------------------------------------------------------


def plaintext_hashes(payload: bytes, blake3_hex: Optional[str] = None) -> Dict[str, str]:
    return {
        "sha256": hashlib.sha256(payload).hexdigest(),
        "sha1": hashlib.sha1(payload).hexdigest(),
        "blake3": blake3_hex if blake3_hex is not None else blake3_32(payload).hex(),
    }


def make_iostore_record(
    output_path: str,
    path: str,
    container: str,
    chunk: Dict[str, Any],
    chunk_type_name: str,
    container_file: str,
    container_id: str,
    indexed: bool,
    payload: bytes,
    blake3_hex: str,
) -> Dict[str, Any]:
    hashes = plaintext_hashes(payload, blake3_hex)
    expected20 = chunk["hash"]
    actual20 = blake3_hex[:40]
    return {
        "path": path,
        "output_path": output_path,
        "container": container,
        "size": len(payload),
        "sha256": hashes["sha256"],
        "sha1": hashes["sha1"],
        "blake3": hashes["blake3"],
        "source": {
            "kind": "iostore",
            "indexed": indexed,
            "container_file": container_file,
            "container_id": container_id,
            "toc_index": chunk["index"],
            "chunk_id": chunk["chunk_id"],
            "chunk_type": chunk_type_name,
            "chunk_type_id": chunk["chunk_type"],
            "logical_offset": chunk["offset"],
            "length": chunk["length"],
            "compressed": bool(chunk["compressed"]),
            "compression_class": chunk["compression_class"],
            "compression_methods": chunk["compression_methods"],
            "blocks": chunk["blocks"],
        },
        "verification": {
            "algorithm": "blake3-160",
            "expected": expected20,
            "actual": actual20,
            "ok": actual20 == expected20,
        },
    }


def make_pak_record(
    entry: Any,
    container_file: str,
    payload: bytes,
    stored_sha1: str,
    stored_size: int,
) -> Dict[str, Any]:
    hashes = plaintext_hashes(payload)
    expected = entry.file_sha1
    return {
        "path": entry.path,
        "output_path": "pak/" + entry.path,
        "container": "pak",
        "size": len(payload),
        "sha256": hashes["sha256"],
        "sha1": hashes["sha1"],
        "blake3": hashes["blake3"],
        "source": {
            "kind": "pak",
            "indexed": True,
            "container_file": container_file,
            "directory_index": entry.encoded.encoded_offset,
            "entry_offset": entry.local.offset,
            "data_offset": entry.data_offset,
            "header_size": entry.local.header_size,
            "stored_size": stored_size,
            "compression": entry.compression_method,
            "compression_method_index": entry.local.method_index,
            "block_count": entry.local.block_count,
            "block_size": entry.local.compression_block_size,
        },
        "verification": {
            "algorithm": "sha1-raw-stored-bytes",
            "expected": expected,
            "actual": stored_sha1,
            "ok": stored_sha1 == expected,
        },
    }


# ---------------------------------------------------------------------------
# Main runner
# ---------------------------------------------------------------------------


def run_extraction(args: argparse.Namespace) -> int:
    start_all = time.perf_counter()
    original_dir = (
        args.original
        or Path(os.environ.get("DG_ORIGINAL_DIR") or str(DEFAULT_ORIGINAL))
    ).expanduser()
    out_dir = (
        args.out or Path(os.environ.get("DG_EXTRACT_OUT") or str(DEFAULT_OUT))
    ).expanduser()
    analysis_dir = args.analysis_dir.expanduser()
    pak_analysis_path = args.pak_analysis.expanduser()
    publish_dir = args.publish_dir.expanduser() if args.publish_dir else None
    oodle_raw = args.oodle_dll or os.environ.get("DG_OODLE_DLL")

    out_dir = check_output_dir_safe(out_dir)
    replace_existing = check_output_dir_available(out_dir, args.force)

    if not oodle_raw:
        raise ExtractionError(
            "Oodle-compressed blocks require a compatible Oodle runtime DLL: pass "
            "--oodle-dll PATH or set DG_OODLE_DLL. This tool does not redistribute "
            "Oodle binaries."
        )
    oodle_path = Path(oodle_raw).expanduser()
    if not oodle_path.is_file():
        raise ExtractionError(f"Oodle runtime DLL not found: {oodle_path}")
    oodle_path = oodle_path.resolve()
    oodle_size = oodle_path.stat().st_size
    oodle_sha256 = sha256_file(oodle_path)
    oodle = decompress_probe.OodleRuntime(str(oodle_path))

    verify_blake3_selfcheck()
    paks_dir = resolve_paks_dir(original_dir)

    packages, unindexed, summary, analysis_inputs = load_iostore_analysis(
        analysis_dir, paks_dir
    )
    resolved = validate_and_resolve(
        paks_dir, packages, unindexed, summary, pak_analysis_path
    )

    # All validation passed; now prepare the output directory.
    if replace_existing:
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest_records: List[Dict[str, Any]] = []
    failures: List[Dict[str, Any]] = []
    mismatches: List[Dict[str, Any]] = []

    main_parsed = resolved["main_parsed"]
    global_parsed = resolved["global_parsed"]
    main_chunks = resolved["main_chunks"]
    global_chunks = resolved["global_chunks"]
    main_container_id = resolved["main_container_id"]
    global_container_id = resolved["global_container_id"]
    block_size = main_parsed["header"]["CompressionBlockSize"]
    global_block_size = global_parsed["header"]["CompressionBlockSize"]
    # parse_utoc chunk method lists are validated by utoc_parser; method 1 is Oodle.
    main_toc_info = package_index.parse_toc(paks_dir / MAIN_UTOC_NAME)
    method_names = {i + 1: name for i, name in enumerate(main_toc_info.compression_methods)}
    global_method_names = {0: "stored"}

    phase_times: Dict[str, float] = {}

    # ---- Pak phase -------------------------------------------------------
    t0 = time.perf_counter()
    pak_entries = resolved["pak_entries"]
    pak_fh = open(paks_dir / MAIN_PAK_NAME, "rb")
    try:
        for entry in sorted(pak_entries, key=lambda e: e.path):
            rel = safe_rel_path(entry.path, "pak entry path")
            output_path = "pak/" + rel
            try:
                payload, stored_sha1, stored_size = extract_pak_entry(pak_fh, entry, oodle)
                if stored_sha1 != entry.file_sha1:
                    mismatches.append(
                        {
                            "container": "pak",
                            "indexed": True,
                            "path": entry.path,
                            "output_path": output_path,
                            "directory_index": entry.encoded.encoded_offset,
                            "entry_offset": entry.local.offset,
                            "algorithm": "sha1-raw-stored-bytes",
                            "expected": entry.file_sha1,
                            "actual": stored_sha1,
                        }
                    )
                    continue
                write_output_file(out_dir, output_path, payload)
                manifest_records.append(
                    make_pak_record(entry, MAIN_PAK_NAME, payload, stored_sha1, stored_size)
                )
            except Exception as exc:  # record exact entry + diagnosis, continue
                failures.append(
                    {
                        "container": "pak",
                        "indexed": True,
                        "path": entry.path,
                        "output_path": output_path,
                        "directory_index": entry.encoded.encoded_offset,
                        "entry_offset": entry.local.offset,
                        "compression": entry.compression_method,
                        "block_count": entry.local.block_count,
                        "compressed_size": entry.local.compressed_size,
                        "uncompressed_size": entry.local.uncompressed_size,
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
    finally:
        pak_fh.close()
    phase_times["pak_seconds"] = round(time.perf_counter() - t0, 3)

    # ---- IoStore indexed (5,365 directory entries) ----------------------
    t0 = time.perf_counter()
    main_ucas_fh = open(paks_dir / MAIN_UCAS_NAME, "rb")
    try:
        for entry in sorted(resolved["indexed_entries"], key=lambda e: e["rel_path"]):
            rel_path = safe_rel_path(entry["rel_path"], "IoStore indexed path")
            output_path = "iostore/" + rel_path
            chunk = entry["chunk"]
            chunk_type = chunk["chunk_type_name"]
            try:
                payload = extract_iostore_chunk(
                    main_ucas_fh, chunk, block_size, method_names, oodle
                )
                b3_hex = blake3_32(payload).hex()
                actual20 = b3_hex[:40]
                if actual20 != chunk["hash"]:
                    mismatches.append(
                        {
                            "container": "iostore",
                            "indexed": True,
                            "path": rel_path,
                            "output_path": output_path,
                            "toc_index": chunk["index"],
                            "chunk_id": chunk["chunk_id"],
                            "chunk_type": chunk_type,
                            "algorithm": "blake3-160",
                            "expected": chunk["hash"],
                            "actual": actual20,
                            "bytes": len(payload),
                        }
                    )
                    continue
                write_output_file(out_dir, output_path, payload)
                manifest_records.append(
                    make_iostore_record(
                        output_path,
                        rel_path,
                        "iostore",
                        chunk,
                        chunk_type,
                        MAIN_UTOC_NAME,
                        main_container_id,
                        True,
                        payload,
                        b3_hex,
                    )
                )
            except Exception as exc:
                failures.append(
                    {
                        "container": "iostore",
                        "indexed": True,
                        "path": rel_path,
                        "output_path": output_path,
                        "toc_index": chunk["index"],
                        "chunk_id": chunk["chunk_id"],
                        "chunk_type": chunk_type,
                        "blocks": chunk["blocks"],
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
    finally:
        main_ucas_fh.close()
    phase_times["iostore_indexed_seconds"] = round(time.perf_counter() - t0, 3)

    # ---- IoStore unindexed main chunks (604 ShaderCode + 1 ContainerHeader)
    t0 = time.perf_counter()
    main_ucas_fh = open(paks_dir / MAIN_UCAS_NAME, "rb")
    try:
        for rec in sorted(resolved["unindexed_main"], key=lambda r: r["toc_index"]):
            chunk = rec["chunk"]
            chunk_type = chunk["chunk_type_name"]
            name = f"{chunk['index']:04d}_{chunk['chunk_id']}_{chunk_type}.bin"
            output_path = "iostore_unindexed/main/" + name
            try:
                payload = extract_iostore_chunk(
                    main_ucas_fh, chunk, block_size, method_names, oodle
                )
                b3_hex = blake3_32(payload).hex()
                actual20 = b3_hex[:40]
                if actual20 != chunk["hash"]:
                    mismatches.append(
                        {
                            "container": "iostore_unindexed_main",
                            "indexed": False,
                            "path": name,
                            "output_path": output_path,
                            "toc_index": chunk["index"],
                            "chunk_id": chunk["chunk_id"],
                            "chunk_type": chunk_type,
                            "algorithm": "blake3-160",
                            "expected": chunk["hash"],
                            "actual": actual20,
                            "bytes": len(payload),
                        }
                    )
                    continue
                write_output_file(out_dir, output_path, payload)
                manifest_records.append(
                    make_iostore_record(
                        output_path,
                        name,
                        "iostore_unindexed_main",
                        chunk,
                        chunk_type,
                        MAIN_UTOC_NAME,
                        main_container_id,
                        False,
                        payload,
                        b3_hex,
                    )
                )
            except Exception as exc:
                failures.append(
                    {
                        "container": "iostore_unindexed_main",
                        "indexed": False,
                        "path": name,
                        "output_path": output_path,
                        "toc_index": chunk["index"],
                        "chunk_id": chunk["chunk_id"],
                        "chunk_type": chunk_type,
                        "blocks": chunk["blocks"],
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
    finally:
        main_ucas_fh.close()
    phase_times["iostore_unindexed_main_seconds"] = round(
        time.perf_counter() - t0, 3
    )

    # ---- IoStore global ScriptObjects chunk ------------------------------
    t0 = time.perf_counter()
    global_ucas_fh = open(paks_dir / GLOBAL_UCAS_NAME, "rb")
    try:
        for rec in resolved["unindexed_global"]:
            chunk = rec["chunk"]
            chunk_type = chunk["chunk_type_name"]
            name = f"{chunk['index']:04d}_{chunk['chunk_id']}_{chunk_type}.bin"
            output_path = "iostore_unindexed/global/" + name
            try:
                payload = extract_iostore_chunk(
                    global_ucas_fh, chunk, global_block_size, global_method_names, oodle
                )
                b3_hex = blake3_32(payload).hex()
                actual20 = b3_hex[:40]
                if actual20 != chunk["hash"]:
                    mismatches.append(
                        {
                            "container": "iostore_unindexed_global",
                            "indexed": False,
                            "path": name,
                            "output_path": output_path,
                            "toc_index": chunk["index"],
                            "chunk_id": chunk["chunk_id"],
                            "chunk_type": chunk_type,
                            "algorithm": "blake3-160",
                            "expected": chunk["hash"],
                            "actual": actual20,
                            "bytes": len(payload),
                        }
                    )
                    continue
                write_output_file(out_dir, output_path, payload)
                manifest_records.append(
                    make_iostore_record(
                        output_path,
                        name,
                        "iostore_unindexed_global",
                        chunk,
                        chunk_type,
                        GLOBAL_UTOC_NAME,
                        global_container_id,
                        False,
                        payload,
                        b3_hex,
                    )
                )
            except Exception as exc:
                failures.append(
                    {
                        "container": "iostore_unindexed_global",
                        "indexed": False,
                        "path": name,
                        "output_path": output_path,
                        "toc_index": chunk["index"],
                        "chunk_id": chunk["chunk_id"],
                        "chunk_type": chunk_type,
                        "blocks": chunk["blocks"],
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
    finally:
        global_ucas_fh.close()
    phase_times["iostore_global_seconds"] = round(time.perf_counter() - t0, 3)

    # ---- Deterministic manifest + summary --------------------------------
    t0 = time.perf_counter()
    manifest_records.sort(key=lambda rec: rec["output_path"])
    output_paths = [rec["output_path"] for rec in manifest_records]
    if len(set(output_paths)) != len(output_paths):
        raise ExtractionError("duplicate output_path in manifest records")
    manifest_bytes = (
        "".join(json_line(rec) + "\n" for rec in manifest_records)
    ).encode("utf-8")
    manifest_parts, manifest_chunks = build_manifest_parts(manifest_records)
    for part, chunk in zip(manifest_parts, manifest_chunks):
        (out_dir / part["file"]).write_bytes(chunk)
    manifest_info = {
        "file_pattern": MANIFEST_PART_GLOB.replace("*", "NNN"),
        "parts": manifest_parts,
        "split": {
            "max_part_bytes": MANIFEST_MAX_PART_BYTES,
            "rule": (
                "line-boundary chunks; concatenating parts in numeric order is "
                "byte-identical to the canonical manifest JSONL"
            ),
        },
        "schema": MANIFEST_SCHEMA,
        "records": len(manifest_records),
        "bytes": len(manifest_bytes),
        "sha256": sha256_bytes(manifest_bytes),
        "fields": (
            "path, output_path, container, size, sha256, sha1, blake3, "
            "source{kind,indexed,container_file,container_id,toc_index,chunk_id,"
            "chunk_type,logical_offset,length,compressed,compression_class,"
            "compression_methods,blocks | pak: directory_index,entry_offset,"
            "data_offset,header_size,stored_size,compression,"
            "compression_method_index,block_count,block_size}, "
            "verification{algorithm,expected,actual,ok}"
        ),
    }

    # Aggregate counts from resolved inputs and successful manifest records.
    pak_entries = resolved["pak_entries"]
    pak_method_counts: Dict[str, int] = {}
    pak_ext_counts: Dict[str, int] = {}
    pak_stored_bytes_resolved = 0
    pak_uncompressed_bytes_resolved = 0
    for entry in pak_entries:
        method = entry.compression_method
        pak_method_counts[method] = pak_method_counts.get(method, 0) + 1
        pak_stored_bytes_resolved += entry.local.compressed_size
        pak_uncompressed_bytes_resolved += entry.local.uncompressed_size
        base = entry.path.rsplit("/", 1)[-1]
        ext = ("." + base.rsplit(".", 1)[1]).lower() if "." in base else ""
        pak_ext_counts[ext] = pak_ext_counts.get(ext, 0) + 1

    pak_records = [r for r in manifest_records if r["container"] == "pak"]
    indexed_records = [r for r in manifest_records if r["container"] == "iostore"]
    unindexed_main_records = [
        r for r in manifest_records if r["container"] == "iostore_unindexed_main"
    ]
    global_records = [
        r for r in manifest_records if r["container"] == "iostore_unindexed_global"
    ]
    indexed_failures = [f for f in failures if f["container"] == "iostore"]
    unindexed_main_failures = [
        f for f in failures if f["container"] == "iostore_unindexed_main"
    ]
    global_failures = [
        f for f in failures if f["container"] == "iostore_unindexed_global"
    ]
    pak_failures = [f for f in failures if f["container"] == "pak"]
    indexed_mismatches = [m for m in mismatches if m["container"] == "iostore"]
    unindexed_main_mismatches = [
        m for m in mismatches if m["container"] == "iostore_unindexed_main"
    ]
    global_mismatches = [
        m for m in mismatches if m["container"] == "iostore_unindexed_global"
    ]
    pak_mismatches = [m for m in mismatches if m["container"] == "pak"]

    indexed_bytes = sum(r["size"] for r in indexed_records)
    unindexed_main_bytes = sum(r["size"] for r in unindexed_main_records)
    global_bytes = sum(r["size"] for r in global_records)
    pak_bytes = sum(r["size"] for r in pak_records)
    total_bytes = sum(r["size"] for r in manifest_records)
    all_main_bytes = indexed_bytes + unindexed_main_bytes
    all_chunks_bytes = all_main_bytes + global_bytes

    indexed_ext_counts: Dict[str, int] = {}
    indexed_type_counts: Dict[str, int] = {}
    for rec in indexed_records:
        base = rec["path"].rsplit("/", 1)[-1]
        ext = ("." + base.rsplit(".", 1)[1]).lower() if "." in base else ""
        indexed_ext_counts[ext] = indexed_ext_counts.get(ext, 0) + 1
        ctype = rec["source"]["chunk_type"]
        indexed_type_counts[ctype] = indexed_type_counts.get(ctype, 0) + 1
    unindexed_main_type_counts: Dict[str, int] = {}
    for rec in unindexed_main_records:
        ctype = rec["source"]["chunk_type"]
        unindexed_main_type_counts[ctype] = unindexed_main_type_counts.get(ctype, 0) + 1

    iostore_checked = len(indexed_records) + len(unindexed_main_records) + len(global_records)
    iostore_mismatch_count = len(indexed_mismatches) + len(unindexed_main_mismatches) + len(global_mismatches)
    iostore_bytes_checked = indexed_bytes + unindexed_main_bytes + global_bytes
    pak_checked = len(pak_records)
    pak_mismatch_count = len(pak_mismatches)
    pak_bytes_checked = sum(r["source"]["stored_size"] for r in pak_records)

    validation_obj = resolved["parsed_pak"]["validation"].to_dict()
    # Keep summary compact: drop long failure arrays (empty on success, already
    # surfaced via failures/mismatches lists when non-empty).
    for key in (
        "local_header_mismatches",
        "offset_bounds_failures",
        "uncompressed_sha1_failures",
        "compressed_block_failures",
    ):
        validation_obj.pop(key, None)

    source_files_summary = dict(analysis_inputs["source_files"])
    source_files_summary[MAIN_PAK_NAME] = {
        "size_bytes": resolved["parsed_pak"]["file_size"],
        "sha256": resolved["parsed_pak"]["pak_sha256"],
        "matches_analysis": True,
    }

    summary_obj: Dict[str, Any] = {
        "schema": SUMMARY_SCHEMA,
        "generator": TOOL_NAME,
        "project": PROJECT_NAME,
        "output_layout": {
            "pak/": "4,633 legacy pak entries at their directory-index relative paths",
            "iostore/": "5,365 IoStore directory-index files at their relative pak paths",
            "iostore_unindexed/main/": (
                "605 unindexed main-container chunks named "
                "<toc_index:04d>_<chunk_id>_<chunk_type>.bin"
            ),
            "iostore_unindexed/global/": (
                "1 global-container chunk named "
                "<toc_index:04d>_<chunk_id>_<chunk_type>.bin"
            ),
            MANIFEST_PART_GLOB: (
                "deterministic JSONL manifest split at 4 MiB line boundaries, one "
                "record per line; concatenating parts in order reproduces the "
                f"canonical {len(manifest_records):,}-record manifest"
            ),
            SUMMARY_NAME: "this summary",
        },
        "inputs": {
            "analysis_iostore": analysis_inputs["analysis"],
            "analysis_pak": resolved["pak_analysis"],
            "source_files": source_files_summary,
            "oodle_runtime": {
                "file": oodle_path.name,
                "size_bytes": oodle_size,
                "sha256": oodle_sha256,
                "symbol": "OodleLZ_Decompress",
            },
        },
        "counts": {
            "pak": {
                "entries_resolved": len(pak_entries),
                "entries_extracted": len(pak_records),
                "entries_failed": len(pak_failures),
                "hash_mismatches": len(pak_mismatches),
                "stored_bytes_resolved": pak_stored_bytes_resolved,
                "uncompressed_bytes_resolved": pak_uncompressed_bytes_resolved,
                "extracted_bytes": pak_bytes,
                "entries_by_method": dict(sorted(pak_method_counts.items())),
                "entries_by_extension": dict(sorted(pak_ext_counts.items())),
            },
            "iostore": {
                "directory_index_entries": EXPECTED_DIRECTORY_FILES,
                "indexed_files_extracted": len(indexed_records),
                "indexed_files_failed": len(indexed_failures),
                "indexed_hash_mismatches": len(indexed_mismatches),
                "indexed_bytes": indexed_bytes,
                "indexed_files_by_extension": dict(sorted(indexed_ext_counts.items())),
                "indexed_files_by_chunk_type": dict(sorted(indexed_type_counts.items())),
                "unindexed_main_chunks_extracted": len(unindexed_main_records),
                "unindexed_main_chunks_failed": len(unindexed_main_failures),
                "unindexed_main_hash_mismatches": len(unindexed_main_mismatches),
                "unindexed_main_bytes": unindexed_main_bytes,
                "unindexed_main_by_chunk_type": dict(
                    sorted(unindexed_main_type_counts.items())
                ),
                "global_chunks_extracted": len(global_records),
                "global_chunks_failed": len(global_failures),
                "global_hash_mismatches": len(global_mismatches),
                "global_bytes": global_bytes,
                "main_toc_entries": EXPECTED_MAIN_CHUNKS,
                "global_toc_entries": EXPECTED_GLOBAL_CHUNKS,
                "all_main_chunks_extracted": len(indexed_records) + len(unindexed_main_records),
                "all_main_bytes": all_main_bytes,
                "all_chunks_extracted": iostore_checked,
                "all_chunks_bytes": all_chunks_bytes,
            },
            "total_files_extracted": len(manifest_records),
            "total_bytes_extracted": total_bytes,
        },
        "verification": {
            "iostore_fiohash_blake3_160": {
                "algorithm": "BLAKE3-160 (first 20 bytes of BLAKE3-256)",
                "scope": (
                    "all 5,971 main+global chunks: 5,365 indexed files + 605 "
                    "unindexed main chunks + 1 global ScriptObjects chunk"
                ),
                "checked": iostore_checked,
                "matched": iostore_checked - iostore_mismatch_count,
                "mismatches": iostore_mismatch_count,
                "bytes_checked": iostore_bytes_checked,
            },
            "pak_header_sha1_raw_stored_bytes": {
                "algorithm": "SHA-1 over raw stored bytes (header hash)",
                "scope": (
                    f"all {len(pak_entries)} pak entries "
                    f"({pak_method_counts.get('Oodle', 0)} Oodle streams decompressed, "
                    f"{pak_method_counts.get('None', 0)} stored)"
                ),
                "checked": pak_checked,
                "matched": pak_checked - pak_mismatch_count,
                "mismatches": pak_mismatch_count,
                "stored_bytes_checked": pak_bytes_checked,
                "decompressed_oodle_entries": pak_method_counts.get("Oodle", 0),
                "stored_entries": pak_method_counts.get("None", 0),
            },
            "pak_index_sha1_and_headers": {
                "index_sha1_ok": validation_obj.get("index_sha1_ok"),
                "path_hash_index_sha1_ok": validation_obj.get("path_hash_index_sha1_ok"),
                "full_directory_index_sha1_ok": validation_obj.get("full_directory_index_sha1_ok"),
                "pak_legacy_parser_validation": validation_obj,
            },
            "source_container_sha256": {
                "files_checked": len(source_files_summary),
                "matched": len(source_files_summary),
                "mismatches": 0,
            },
        },
        "manifest": manifest_info,
        "failures": failures,
        "hash_mismatches": mismatches,
    }

    summary_bytes = (
        json.dumps(summary_obj, ensure_ascii=True, sort_keys=True, indent=2) + "\n"
    ).encode("utf-8")
    (out_dir / SUMMARY_NAME).write_bytes(summary_bytes)

    if publish_dir is not None:
        publish_dir = publish_dir.resolve()
        publish_dir.mkdir(parents=True, exist_ok=True)
        if publish_dir != out_dir.resolve():
            # Remove the pre-q05 single manifest and stale parts before writing
            # the current deterministic split set.
            legacy_manifest = publish_dir / MANIFEST_NAME
            if legacy_manifest.exists():
                legacy_manifest.unlink()
            for stale in publish_dir.glob(MANIFEST_PART_GLOB):
                stale.unlink()
            for part, chunk in zip(manifest_parts, manifest_chunks):
                (publish_dir / part["file"]).write_bytes(chunk)
            (publish_dir / SUMMARY_NAME).write_bytes(summary_bytes)

    phase_times["manifest_summary_seconds"] = round(time.perf_counter() - t0, 3)
    total_seconds = round(time.perf_counter() - start_all, 3)

    ok = not failures and not mismatches
    print(f"blake3_backend: {blake3_backend()}")
    print(f"oodle_dll: {oodle_path.name} sha256={oodle_sha256} bytes={oodle_size}")
    print(f"out: {out_dir}")
    if publish_dir is not None:
        for part in manifest_parts:
            print(f"published: {publish_dir / part['file']}")
        print(f"published: {publish_dir / SUMMARY_NAME}")
    print(
        "pak: resolved={} extracted={} failed={} mismatches={} bytes={}".format(
            len(pak_entries),
            len(pak_records),
            len(pak_failures),
            len(pak_mismatches),
            pak_bytes,
        )
    )
    print(
        "iostore: directory_entries={} indexed_extracted={} failed={} mismatches={} "
        "indexed_bytes={}".format(
            EXPECTED_DIRECTORY_FILES,
            len(indexed_records),
            len(indexed_failures),
            len(indexed_mismatches),
            indexed_bytes,
        )
    )
    print(
        "iostore_unindexed: main_extracted={} global_extracted={} main_bytes={} "
        "global_bytes={} failed={} mismatches={}".format(
            len(unindexed_main_records),
            len(global_records),
            unindexed_main_bytes,
            global_bytes,
            len(unindexed_main_failures) + len(global_failures),
            len(unindexed_main_mismatches) + len(global_mismatches),
        )
    )
    print(
        "verification: iostore_blake3_160={}/{} mismatches={} ; "
        "pak_sha1_stored={}/{} mismatches={} (oodle_decompressed={})".format(
            iostore_checked - iostore_mismatch_count,
            iostore_checked,
            iostore_mismatch_count,
            pak_checked - pak_mismatch_count,
            pak_checked,
            pak_mismatch_count,
            pak_method_counts.get("Oodle", 0),
        )
    )
    print(
        f"total: files={len(manifest_records)} bytes={total_bytes} "
        f"manifest_sha256={manifest_info['sha256']} "
        f"summary_sha256={sha256_bytes(summary_bytes)}"
    )
    print(f"timing: total={total_seconds}s phases={json.dumps(phase_times, sort_keys=True)}")
    if not ok:
        print(
            f"FAILED: {len(failures)} extraction failures, {len(mismatches)} hash "
            "mismatches; see summary.json",
            file=sys.stderr,
        )
        return 1
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--original",
        type=Path,
        default=None,
        help=(
            "original cache root (default: $DG_ORIGINAL_DIR or "
            "C:\\dgps4-cache\\original)"
        ),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help=(
            "extraction output directory (default: $DG_EXTRACT_OUT or "
            "C:\\dgps4-cache\\extracted\\full)"
        ),
    )
    parser.add_argument(
        "--oodle-dll",
        default=None,
        help=(
            "path to an Oodle runtime DLL exporting OodleLZ_Decompress "
            "(default: $DG_OODLE_DLL); required, never committed"
        ),
    )
    parser.add_argument(
        "--analysis-dir",
        type=Path,
        default=DEFAULT_ANALYSIS_DIR,
        help="directory with analysis/iostore artifacts (default: repo analysis/iostore)",
    )
    parser.add_argument(
        "--pak-analysis",
        type=Path,
        default=DEFAULT_PAK_ANALYSIS,
        help="pak summary JSON for source hash cross-check (default: repo analysis/pak/pak_summary.json)",
    )
    parser.add_argument(
        "--publish-dir",
        type=Path,
        default=None,
        help=(
            "optional directory (e.g. analysis/extraction) to receive byte-identical "
            "split manifest.part-*.jsonl files and summary.json for committing"
        ),
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace a non-empty output directory",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    try:
        return run_extraction(args)
    except (
        ExtractionError,
        decompress_probe.ProbeError,
        utoc_parser.UtocError,
        pak_legacy_parser.PakFormatError,
        OSError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
