#!/usr/bin/env python3
"""Asset pipeline validation gate for Drunken Goddess Reflux (stdlib only).

Validates the converted-asset pipeline in CI without original game files,
third-party packages or large binaries:

  1. metadata - schema/semantic validation of every committed
     `dg.asset-fragment/1` fragment and `dg.asset-manifest/1` manifest under
     `analysis/`, `tests/fixtures/` and `docs/ps4/examples/`.  Payload files are
     NOT required to exist on the validating host (converted payloads live in
     the cache, not in git); canonical paths, type-specific `meta` schemas and
     alignment/codec/storage/stream/deps rules are still checked.
  2. determinism.generated - writes tiny synthetic stand-in payloads
     (textures/audio/fonts/data/video/shader/raw) and fragments into a temp
     dir (nothing committed), builds them twice with build_manifest.py (sorted
     fragments with explicit --generated-utc vs reversed fragments with
     SOURCE_DATE_EPOCH), asserts byte-identical manifests, packs and loose
     files, re-verifies with build_manifest --verify and
     validate_asset_manifest --root --verify-payloads, independently re-checks
     paths/alignment/budgets/pack indexes and repacks every emitted pack
     manifest to prove packer determinism.
  3. determinism.committed - the same two-build determinism + verification
     checks over the committed synthetic fixtures in
     tests/fixtures/manifest_builder/.
  4. dgpack-cpp-crosscheck - builds the C++ reader probe
     (tests/assets/dgpack_probe.cpp via src/assets/CMakeLists.txt) and compares
     its decoded header/entry table against the Python parser on every built
     pack plus the committed dgpack fixture.  Reported SKIP when cmake or a C++
     toolchain is unavailable, or with --no-cpp.
  5. x-compiler-selftests - runs every discovered offline compiler selftest:
     `selftest_*.py` / `*_selftest.py` under tools/assets/ plus the wave3
     x-task compiler regression suites `tests/assets/test_convert_*.py`
     (no arguments, exit 0 = pass).  SKIP when none exist yet.

Usage:
  python3 tools/assets/check_asset_pipeline.py
  python3 tools/assets/check_asset_pipeline.py --no-cpp
  python3 tools/assets/check_asset_pipeline.py --cpp-build-dir build/gate-cpp

Exit status: 0 when no subcheck FAILs (SKIP is allowed), 1 otherwise.
Final line: ASSET-PIPELINE-GATE: PASS|FAIL subchecks=N failed=N skipped=N ...
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

TOOL_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOL_DIR.parents[1]
for _p in (str(TOOL_DIR), str(REPO_ROOT / "tools" / "ps4")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_manifest as bm  # noqa: E402
import dgpack as dgpack_mod  # noqa: E402
import validate_asset_manifest as validator_mod  # noqa: E402

SCHEMA_PATH = REPO_ROOT / "docs" / "ps4" / "asset_manifest.schema.json"
BUILD_TOOL = TOOL_DIR / "build_manifest.py"
VALIDATOR_TOOL = REPO_ROOT / "tools" / "ps4" / "validate_asset_manifest.py"
DGPACK_TOOL = TOOL_DIR / "dgpack.py"
COMMITTED_FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "manifest_builder"
DGPACK_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "dgpack" / "sample.dgpack"

FIXED_UTC = "2026-12-29T00:00:00Z"
FIXED_EPOCH = "1798502400"  # 2026-12-29T00:00:00Z UTC

GEN_PACK_IDS = {
    "core", "ui", "textures", "audio_se", "audio_bgm", "audio_voice",
    "fonts", "data", "misc",
}
GEN_ENTRY_COUNT = 14


@dataclass
class SubResult:
    name: str
    status: str  # PASS / FAIL / SKIP
    detail: str
    logs: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _run(
    cmd: Sequence[object],
    *,
    cwd: Path = REPO_ROOT,
    env: dict[str, str] | None = None,
    timeout: int = 600,
) -> tuple[int, str, str]:
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    try:
        proc = subprocess.run(
            [str(c) for c in cmd],
            cwd=str(cwd),
            env=full_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except subprocess.TimeoutExpired:
        return 124, "", f"timeout after {timeout}s: {cmd[0]}"
    except OSError as exc:
        return 127, "", f"cannot execute {cmd[0]}: {exc}"


def _clip(text: str, limit: int = 400) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


# ---------------------------------------------------------------------------
# 1. Committed fragment / manifest metadata validation (no payloads needed)
# ---------------------------------------------------------------------------


def _validate_fragment_metadata(
    doc: Any, label: str, schema: dict, *, min_align: int = 16
) -> tuple[list[str], int]:
    """Metadata-only mirror of build_manifest fragment/entry validation."""
    errors: list[str] = []
    if not isinstance(doc, dict):
        return [f"{label}: fragment root must be a JSON object"], 0
    unknown = sorted(set(doc) - bm.FRAGMENT_TOP_KEYS)
    if unknown:
        errors.append(f"{label}: unknown top-level field(s): {', '.join(unknown)}")
    if doc.get("schema") != bm.FRAGMENT_SCHEMA:
        errors.append(
            f"{label}: schema is {doc.get('schema')!r}, expected {bm.FRAGMENT_SCHEMA!r}"
        )
    producer = doc.get("producer")
    if not isinstance(producer, str) or not producer.strip() or len(producer) > 128:
        errors.append(f"{label}: 'producer' must be a non-empty string <= 128 chars")
    if "source_root" in doc and (
        not isinstance(doc["source_root"], str) or not doc["source_root"].strip()
    ):
        errors.append(f"{label}: 'source_root' must be a non-empty string")
    if "generated_utc" in doc and not isinstance(doc["generated_utc"], str):
        errors.append(f"{label}: 'generated_utc' must be a string")
    if "notes" in doc and not isinstance(doc["notes"], str):
        errors.append(f"{label}: 'notes' must be a string")
    entries = doc.get("entries")
    if not isinstance(entries, list):
        errors.append(f"{label}: 'entries' must be a list")
        return errors, 0
    if len(entries) > 200000:
        errors.append(f"{label}: {len(entries)} entries exceeds manifest maxItems 200000")
    defs = schema.get("$defs", {})
    seen: dict[str, tuple[tuple, str]] = {}
    for idx, item in enumerate(entries):
        display = item.get("path") if isinstance(item, dict) else None
        elabel = f"{label}: entries[{idx}] ({display!r})"
        if not isinstance(item, dict):
            errors.append(f"{elabel}: entry must be a JSON object")
            continue
        before = len(errors)
        extra = sorted(set(item) - bm.FRAGMENT_ENTRY_KEYS)
        if extra:
            errors.append(f"{elabel}: unknown entry field(s): {', '.join(extra)}")
        if "note" in item and not isinstance(item["note"], str):
            errors.append(f"{elabel}: note must be a string")
        path = item.get("path")
        if not isinstance(path, str) or not path:
            errors.append(f"{elabel}: missing/invalid 'path'")
            path = None
        else:
            prob = bm._path_problem(path)
            if prob:
                errors.append(f"{elabel}: path {path!r} is not canonical: {prob}")
            elif not dgpack_mod.is_canonical_path(path):
                errors.append(f"{elabel}: path {path!r} is not dgpack-canonical")
        etype = item.get("type")
        if etype not in bm.VALID_TYPES:
            errors.append(
                f"{elabel}: invalid type {etype!r} (expected one of {', '.join(bm.VALID_TYPES)})"
            )
        fmt = item.get("format")
        if not isinstance(fmt, str) or len(fmt) > 32 or bm.FORMAT_RE.match(fmt) is None:
            errors.append(
                f"{elabel}: invalid format {fmt!r} (expected [a-z0-9][a-z0-9_+-]*, <= 32 chars)"
            )
        residency = item.get("residency")
        if residency not in bm.RESIDENCY_RANK:
            errors.append(
                f"{elabel}: invalid residency {residency!r} "
                f"(expected one of {', '.join(bm.VALID_RESIDENCIES)})"
            )
        priority = item.get("priority")
        if isinstance(priority, bool) or not isinstance(priority, int) or not 0 <= priority <= 255:
            errors.append(f"{elabel}: priority must be an integer in [0, 255], got {priority!r}")
        meta = item.get("meta")
        if not isinstance(meta, dict):
            errors.append(f"{elabel}: meta must be a JSON object")
        elif etype in bm.VALID_TYPES:
            sub_name = f"{etype}Meta"
            if sub_name not in defs:
                errors.append(f"{elabel}: schema has no $defs/{sub_name}")
            else:
                wrapper = {"$ref": f"#/$defs/{sub_name}", "$defs": defs}
                for merr in validator_mod.validate_with_builtin(meta, wrapper):
                    tail = merr[1:] if merr.startswith("$") else f": {merr}"
                    errors.append(f"{elabel}: meta{tail}")
        source = item.get("source")
        if not isinstance(source, str) or not source.strip():
            errors.append(f"{elabel}: missing/invalid 'source'")
        if "sha256" in item:
            if not isinstance(item["sha256"], str) or bm.SHA256_RE.match(item["sha256"]) is None:
                errors.append(f"{elabel}: invalid expected sha256 {item['sha256']!r}")
        if "raw_size" in item:
            v = item["raw_size"]
            if isinstance(v, bool) or not isinstance(v, int) or v < 1:
                errors.append(f"{elabel}: invalid expected raw_size {v!r}")
        storage = item.get("storage", "pack")
        if storage not in ("pack", "loose"):
            errors.append(f"{elabel}: invalid storage {storage!r} (expected 'pack' or 'loose')")
        gpu_direct = item.get("gpu_direct", False)
        if not isinstance(gpu_direct, bool):
            errors.append(f"{elabel}: gpu_direct must be a boolean, got {gpu_direct!r}")
            gpu_direct = False
        if gpu_direct and etype != "texture":
            errors.append(f"{elabel}: gpu_direct is only allowed for type 'texture'")
        chunk_size = item.get("chunk_size")
        if chunk_size is not None and (
            isinstance(chunk_size, bool)
            or not isinstance(chunk_size, int)
            or not 4096 <= chunk_size <= 16777216
        ):
            errors.append(
                f"{elabel}: chunk_size must be an integer in [4096, 16777216], got {chunk_size!r}"
            )
        deps = item.get("deps")
        deps_norm: list[str] = []
        if deps is not None:
            if not isinstance(deps, list) or len(deps) > 64:
                errors.append(f"{elabel}: deps must be an array of at most 64 paths")
            else:
                for dep in deps:
                    if not isinstance(dep, str):
                        errors.append(f"{elabel}: deps entries must be strings")
                        continue
                    dprob = bm._path_problem(dep)
                    if dprob:
                        errors.append(f"{elabel}: dependency {dep!r} is not canonical: {dprob}")
                    if path is not None and dep == path:
                        errors.append(f"{elabel}: dependency {dep!r} is on itself")
                    if dep in deps_norm:
                        errors.append(f"{elabel}: duplicate dependency {dep!r}")
                    deps_norm.append(dep)
        codec_req = item.get("codec", "auto")
        if codec_req not in ("auto", "none", "zlib"):
            errors.append(f"{elabel}: invalid codec {codec_req!r} (expected 'auto', 'none' or 'zlib')")
        if storage == "loose":
            if etype != "video":
                errors.append(f"{elabel}: storage=loose is only allowed for type 'video'")
            if residency != "ondemand":
                errors.append(f"{elabel}: storage=loose requires residency='ondemand'")
            if codec_req == "zlib":
                errors.append(f"{elabel}: storage=loose requires codec='none'")
        else:
            if residency == "stream":
                if etype not in bm.STREAM_TYPES:
                    errors.append(f"{elabel}: residency=stream is not allowed for type {etype!r}")
                if codec_req == "zlib":
                    errors.append(f"{elabel}: residency=stream requires codec=none")
                if chunk_size is None:
                    errors.append(
                        f"{elabel}: residency=stream requires chunk_size (integer 4096..16777216)"
                    )
            if codec_req == "zlib":
                if residency not in bm.ZLIB_RESIDENCIES or etype not in bm.ZLIB_TYPES:
                    errors.append(
                        f"{elabel}: codec=zlib is not allowed for residency={residency!r} / "
                        f"type={etype!r} (schema allows preload/ondemand + data/font/shader/raw/texture)"
                    )
        align_val = None
        if etype in bm.VALID_TYPES and residency in bm.RESIDENCY_RANK:
            try:
                align_val = bm._resolve_align(
                    etype, residency, gpu_direct, item.get("align"), min_align
                )
            except bm.BuildError as exc:
                errors.append(f"{elabel}: {exc}")
        if path is not None and len(errors) == before:
            fp = (
                etype, fmt, storage, residency, priority, align_val, gpu_direct,
                chunk_size, tuple(sorted(deps_norm)),
                json.dumps(meta, sort_keys=True, separators=(",", ":")),
                item.get("sha256"), item.get("raw_size"),
            )
            prev = seen.get(path)
            if prev is None:
                seen[path] = (fp, codec_req)
            else:
                prev_fp, prev_codec = prev
                # "auto" may resolve to either "none" or "zlib" depending on
                # payload compressibility, so only none-vs-zlib is a
                # metadata-level conflict.
                codec_conflict = {prev_codec, codec_req} == {"none", "zlib"}
                if prev_fp != fp or codec_conflict:
                    errors.append(
                        f"{elabel}: conflicting duplicate entry for path {path!r} within fragment"
                    )
    return errors, len(entries)


def _validate_manifest_metadata(doc: Any, label: str, schema: dict) -> list[str]:
    if not isinstance(doc, dict):
        return [f"{label}: manifest root must be a JSON object"]
    errors = validator_mod.validate_with_builtin(doc, schema)
    errors.extend(validator_mod.validate_semantics(doc, root=None, verify_payloads=False))
    return [f"{label}: {e}" for e in errors]


def _metadata_candidate_files(bases: Sequence[Path] | None = None) -> list[Path]:
    if bases is None:
        bases = [
            REPO_ROOT / "analysis",
            REPO_ROOT / "tests" / "fixtures",
            REPO_ROOT / "docs" / "ps4" / "examples",
        ]
    found: list[Path] = []
    seen: set[Path] = set()
    for base in bases:
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.json")):
            if any(part in ("__pycache__", ".git", "build", "out") for part in path.parts):
                continue
            key = path.resolve()
            if key in seen:
                continue
            seen.add(key)
            found.append(path)
    return found


def check_committed_metadata(
    schema: dict, bases: Sequence[Path] | None = None
) -> SubResult:
    errors: list[str] = []
    fragments = 0
    fragment_entries = 0
    manifests = 0
    fragment_paths: list[str] = []
    manifest_paths: list[str] = []
    candidates = _metadata_candidate_files(bases)
    for path in candidates:
        try:
            rel = path.relative_to(REPO_ROOT).as_posix()
        except ValueError:
            rel = path.as_posix()
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{rel}: cannot parse JSON: {exc}")
            continue
        if not isinstance(doc, dict):
            continue
        schema_id = doc.get("schema")
        if schema_id == bm.FRAGMENT_SCHEMA:
            ferrs, count = _validate_fragment_metadata(doc, rel, schema)
            errors.extend(ferrs)
            fragments += 1
            fragment_entries += count
            fragment_paths.append(rel)
        elif schema_id == bm.MANIFEST_SCHEMA:
            errors.extend(_validate_manifest_metadata(doc, rel, schema))
            manifests += 1
            manifest_paths.append(rel)
        elif "fragment" in rel.lower():
            errors.append(
                f"{rel}: path suggests an asset fragment but schema is {schema_id!r}"
            )
    if fragments == 0:
        errors.append(
            "no dg.asset-fragment/1 fragments found under analysis/, tests/fixtures/ "
            "or docs/ps4/examples/"
        )
    if errors:
        logs = errors[:60]
        if len(errors) > len(logs):
            logs.append(f"... ({len(errors) - len(logs)} more errors)")
        return SubResult(
            "metadata",
            "FAIL",
            f"{len(errors)} metadata error(s) across {fragments} fragment(s), "
            f"{fragment_entries} entries, {manifests} manifest(s)",
            logs,
        )
    detail = (
        f"{fragments} fragment(s), {fragment_entries} entries, "
        f"{manifests} manifest(s) valid (metadata-only)"
    )
    if manifest_paths:
        detail += f"; manifest docs: {', '.join(manifest_paths)}"
    return SubResult("metadata", "PASS", detail)


# ---------------------------------------------------------------------------
# Independent policy / budget / pack cross-checks for built manifests
# ---------------------------------------------------------------------------


def _expected_min_align(
    etype: str, residency: str, gpu_direct: bool, min_entry_align: int
) -> int:
    if etype == "texture":
        base = 256 if gpu_direct else 16
    elif etype == "audio":
        base = 4096 if residency == "stream" else 256
    elif etype == "video":
        base = 4096
    else:
        base = 16
    if residency == "stream":
        base = max(base, 4096)
    if gpu_direct:
        base = max(base, 256)
    return max(base, min_entry_align)


def _check_dependency_cycles(deps_map: dict[str, list[str]]) -> list[str]:
    errors: list[str] = []
    state: dict[str, int] = {}

    def visit(node: str, stack: list[str]) -> None:
        state[node] = 1
        stack.append(node)
        for dep in deps_map.get(node, []):
            if dep not in deps_map:
                continue
            if state.get(dep) == 1:
                cycle = " -> ".join(stack[stack.index(dep):] + [dep])
                errors.append(f"dependency cycle: {cycle}")
            elif state.get(dep, 0) == 0:
                visit(dep, stack)
        stack.pop()
        state[node] = 2

    for node in sorted(deps_map):
        if state.get(node, 0) == 0:
            visit(node, [])
    return errors


def _validate_built_manifest(
    manifest_path: Path, assets_root: Path, schema: dict
) -> tuple[list[str], dict[str, Any]]:
    """Independently re-check a built manifest + packs against pipeline policy."""
    errors: list[str] = []
    doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    for e in validator_mod.validate_with_builtin(doc, schema):
        errors.append(f"schema: {e}")
    for e in validator_mod.validate_semantics(doc, root=None, verify_payloads=False):
        errors.append(f"semantics: {e}")

    packs = doc.get("packs", [])
    entries = doc.get("entries", [])
    if doc.get("schema") != bm.MANIFEST_SCHEMA:
        errors.append(f"manifest schema is {doc.get('schema')!r}")
    if doc.get("game_id") != bm.GAME_ID:
        errors.append(f"game_id is {doc.get('game_id')!r}")
    if doc.get("byte_order") != "little":
        errors.append(f"byte_order is {doc.get('byte_order')!r}")
    if doc.get("asset_root") != bm.ASSET_ROOT:
        errors.append(f"asset_root is {doc.get('asset_root')!r}")
    if not isinstance(packs, list) or not isinstance(entries, list):
        return errors + ["packs/entries must be lists"], {}
    if len(packs) > bm.MAX_PACKS:
        errors.append(f"pack count {len(packs)} exceeds MAX_PACKS {bm.MAX_PACKS}")
    if len(entries) > 200000:
        errors.append(f"entry count {len(entries)} exceeds 200000")
    policy = doc.get("alignment_policy", {})
    min_align = policy.get("min_entry_alignment", 16) if isinstance(policy, dict) else 16
    if not isinstance(min_align, int):
        min_align = 16
    if (
        not isinstance(policy, dict)
        or policy.get("page_alignment") != 4096
        or not isinstance(policy.get("direct_memory_alignment"), int)
        or policy["direct_memory_alignment"] % 4096 != 0
    ):
        errors.append(f"invalid alignment_policy: {policy!r}")

    packs_by_id: dict[str, dict[str, Any]] = {}
    pack_order_keys: list[tuple] = []
    for i, pack in enumerate(packs):
        if not isinstance(pack, dict):
            errors.append(f"packs[{i}] is not an object")
            continue
        pid = pack.get("id")
        loc = f"pack[{i}]({pid})"
        if pid in packs_by_id:
            errors.append(f"{loc}: duplicate pack id")
        else:
            packs_by_id[pid] = pack
        if pack.get("path") != f"packs/{pid}.dgpack":
            errors.append(f"{loc}: path {pack.get('path')!r} != packs/{pid}.dgpack")
        pbytes = pack.get("bytes")
        if not isinstance(pbytes, int) or isinstance(pbytes, bool) or pbytes > bm.MAX_PACK_BYTES:
            errors.append(f"{loc}: bytes {pbytes!r} exceeds 2 GiB cap")
        ppath = pack.get("path")
        if isinstance(ppath, str):
            prob = bm._path_problem(ppath)
            if prob:
                errors.append(f"{loc}: pack path not canonical: {prob}")
            file_path = assets_root / ppath
            if not file_path.is_file():
                errors.append(f"{loc}: missing pack file {ppath}")
            else:
                actual = file_path.stat().st_size
                if actual != pbytes:
                    errors.append(f"{loc}: file size {actual} != declared bytes {pbytes}")
                digest = _sha256_file(file_path)
                if digest != pack.get("sha256"):
                    errors.append(
                        f"{loc}: file sha256 {digest} != declared {pack.get('sha256')}"
                    )
        if isinstance(pack.get("priority"), int):
            pack_order_keys.append((pack["priority"], str(pid)))
    if pack_order_keys != sorted(pack_order_keys):
        errors.append("packs[] are not sorted by (priority, id)")

    # Entry ordering policy: (priority, residency rank, type rank, path bytes)
    order_keys = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        try:
            order_keys.append(
                (
                    entry.get("priority"),
                    bm.RESIDENCY_RANK[entry.get("residency")],
                    bm.TYPE_RANK[entry.get("type")],
                    str(entry.get("path")).encode("ascii"),
                )
            )
        except KeyError:
            order_keys.append((None, None, None, b""))
    if all(k[0] is not None for k in order_keys) and order_keys != sorted(order_keys):
        errors.append("entries[] are not in canonical (priority, residency, type, path) order")

    spans_by_pack: dict[str, list[tuple[int, int, str]]] = {}
    deps_map: dict[str, list[str]] = {}
    entry_by_path: dict[str, dict[str, Any]] = {}
    stats = {
        "entries": len(entries),
        "packs": len(packs),
        "zlib": 0,
        "stored": 0,
        "loose": 0,
        "gpu_direct": 0,
        "stream": 0,
        "deps_entries": 0,
        "types": set(),
        "residencies": set(),
        "pack_ids": sorted(str(p.get("id")) for p in packs if isinstance(p, dict)),
        "pack_paths": [],
    }
    loose_bytes = 0
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f"entries[{i}] is not an object")
            continue
        path = entry.get("path")
        loc = f"entries[{i}]({path})"
        if not isinstance(path, str):
            errors.append(f"{loc}: path is not a string")
            continue
        if path in entry_by_path:
            errors.append(f"{loc}: duplicate path")
        entry_by_path[path] = entry
        prob = bm._path_problem(path)
        if prob:
            errors.append(f"{loc}: path not canonical: {prob}")
        elif not dgpack_mod.is_canonical_path(path):
            errors.append(f"{loc}: path not dgpack-canonical")
        if len(path) > bm.MAX_PATH_LEN:
            errors.append(f"{loc}: path longer than {bm.MAX_PATH_LEN}")
        etype = entry.get("type")
        residency = entry.get("residency")
        storage = entry.get("storage")
        codec = entry.get("codec")
        align = entry.get("align")
        size = entry.get("size")
        raw_size = entry.get("raw_size")
        offset = entry.get("offset")
        gpu_direct = entry.get("gpu_direct") is True
        stats["types"].add(etype)
        stats["residencies"].add(residency)
        if gpu_direct:
            stats["gpu_direct"] += 1
        if residency == "stream":
            stats["stream"] += 1
        if codec == "zlib":
            stats["zlib"] += 1
        elif codec == "none":
            stats["stored"] += 1
        else:
            errors.append(f"{loc}: invalid codec {codec!r}")
        for field_name, value in (("size", size), ("raw_size", raw_size)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                errors.append(f"{loc}: {field_name} must be a positive integer, got {value!r}")
        if isinstance(raw_size, int) and raw_size > bm.MAX_RAW_SIZE:
            errors.append(f"{loc}: raw_size {raw_size} exceeds 1 GiB raw cap")
        if align not in bm.ALIGNMENTS:
            errors.append(f"{loc}: align {align!r} is not in {bm.ALIGNMENTS}")
        else:
            if etype in bm.VALID_TYPES and residency in bm.RESIDENCY_RANK:
                needed = _expected_min_align(etype, residency, gpu_direct, min_align)
                if align < needed:
                    errors.append(f"{loc}: align {align} below required minimum {needed}")
        if gpu_direct:
            if etype != "texture":
                errors.append(f"{loc}: gpu_direct is only valid for textures")
            if isinstance(align, int) and align < 256:
                errors.append(f"{loc}: gpu_direct texture requires align >= 256")
        deps = entry.get("deps", [])
        if isinstance(deps, list):
            deps_map[path] = [d for d in deps if isinstance(d, str)]
            if deps:
                stats["deps_entries"] += 1
            for dep in deps:
                if dep == path:
                    errors.append(f"{loc}: depends on itself")
                if isinstance(dep, str) and dep not in entry_by_path:
                    # second pass below validates existence across all entries
                    pass
        else:
            errors.append(f"{loc}: deps must be a list")

        if codec == "none":
            if isinstance(size, int) and isinstance(raw_size, int) and size != raw_size:
                errors.append(f"{loc}: codec=none requires size == raw_size ({size} != {raw_size})")
        elif codec == "zlib":
            if residency not in bm.ZLIB_RESIDENCIES or etype not in bm.ZLIB_TYPES:
                errors.append(
                    f"{loc}: zlib codec not allowed for residency={residency!r} type={etype!r}"
                )
            if isinstance(size, int) and isinstance(raw_size, int):
                if size >= raw_size:
                    errors.append(f"{loc}: zlib entry does not shrink ({size} >= {raw_size})")
                elif size * 10 > raw_size * 9:
                    errors.append(
                        f"{loc}: zlib savings below 10% policy ({size} vs raw {raw_size})"
                    )

        if storage == "pack":
            pid = entry.get("pack")
            pack = packs_by_id.get(pid)
            if pack is None:
                errors.append(f"{loc}: pack {pid!r} is not declared")
            else:
                pbytes = pack.get("bytes", 0)
                if isinstance(offset, int) and isinstance(size, int):
                    if offset < dgpack_mod.HEADER_SIZE:
                        errors.append(f"{loc}: offset {offset} overlaps header")
                    if offset + size > pbytes:
                        errors.append(f"{loc}: range {offset}+{size} exceeds pack bytes {pbytes}")
                    if isinstance(align, int) and align > 0 and offset % align != 0:
                        errors.append(f"{loc}: offset {offset} not aligned to {align}")
                    spans_by_pack.setdefault(str(pid), []).append((offset, offset + size, path))
            if residency == "stream":
                if etype not in bm.STREAM_TYPES:
                    errors.append(f"{loc}: residency=stream not allowed for type {etype!r}")
                if codec != "none":
                    errors.append(f"{loc}: residency=stream requires codec=none")
                chunk_size = entry.get("chunk_size")
                if (
                    isinstance(chunk_size, bool)
                    or not isinstance(chunk_size, int)
                    or not 4096 <= chunk_size <= 16777216
                ):
                    errors.append(f"{loc}: residency=stream requires chunk_size in [4096, 16777216]")
                if isinstance(align, int) and align < 4096:
                    errors.append(f"{loc}: residency=stream requires align >= 4096")
                if isinstance(offset, int) and offset % 4096 != 0:
                    errors.append(f"{loc}: stream offset {offset} not 4 KiB aligned")
        elif storage == "loose":
            stats["loose"] += 1
            if isinstance(size, int):
                loose_bytes += size
            if etype != "video":
                errors.append(f"{loc}: loose storage only allowed for video")
            if residency != "ondemand":
                errors.append(f"{loc}: loose storage requires residency=ondemand")
            if codec != "none":
                errors.append(f"{loc}: loose storage requires codec=none")
            for bad in ("pack", "offset", "blocks"):
                if bad in entry:
                    errors.append(f"{loc}: loose entry must not have {bad!r}")
            fpath = assets_root / path
            try:
                fpath.resolve().relative_to(assets_root.resolve())
            except ValueError:
                errors.append(f"{loc}: loose path escapes assets root")
            else:
                if not fpath.is_file():
                    errors.append(f"{loc}: missing loose file {path}")
                else:
                    actual = fpath.stat().st_size
                    if actual != size:
                        errors.append(f"{loc}: loose file size {actual} != {size}")
                    digest = _sha256_file(fpath)
                    if digest != entry.get("sha256"):
                        errors.append(f"{loc}: loose sha256 {digest} != {entry.get('sha256')}")
        else:
            errors.append(f"{loc}: invalid storage {storage!r}")

    for path, deps in deps_map.items():
        for dep in deps:
            if dep == path:
                continue
            if dep not in entry_by_path:
                errors.append(f"entry {path!r}: dependency {dep!r} is not in entries")
    errors.extend(_check_dependency_cycles(deps_map))

    for pid, spans in spans_by_pack.items():
        spans_sorted = sorted(spans)
        for (s0, e0, n0), (s1, e1, n1) in zip(spans_sorted, spans_sorted[1:]):
            if s1 < e0:
                errors.append(f"pack {pid!r}: entries {n0!r} and {n1!r} overlap")

    pack_bytes = 0
    for pack in packs:
        if not isinstance(pack, dict):
            continue
        pid = pack.get("id")
        ppath = pack.get("path")
        if not isinstance(ppath, str):
            continue
        pfile = assets_root / ppath
        pack_bytes += pack.get("bytes", 0) if isinstance(pack.get("bytes"), int) else 0
        stats["pack_paths"].append(str(pfile))
        if not pfile.is_file():
            continue
        try:
            result = dgpack_mod.verify_pack_file(pfile)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"pack {pid!r}: dgpack verify failed: {exc}")
            continue
        header = result["header"]
        summary = result["summary"]
        if header["total_size"] != pack.get("bytes"):
            errors.append(f"pack {pid!r}: header total_size != manifest bytes")
        if summary["sha256"] != pack.get("sha256"):
            errors.append(f"pack {pid!r}: summary sha256 != manifest sha256")
        pack_entries = sorted(
            (
                e for e in entries
                if isinstance(e, dict)
                and e.get("storage") == "pack"
                and e.get("pack") == pid
            ),
            key=lambda e: str(e.get("path")).encode("ascii"),
        )
        idx_entries = result["entries"]
        idx_paths = [e["path"] for e in idx_entries]
        exp_paths = [e.get("path") for e in pack_entries]
        if idx_paths != exp_paths:
            errors.append(
                f"pack {pid!r}: pack index paths/order differ from manifest "
                f"(missing={sorted(set(exp_paths) - set(idx_paths))[:4]}, "
                f"extra={sorted(set(idx_paths) - set(exp_paths))[:4]})"
            )
        else:
            for ie, me in zip(idx_entries, pack_entries):
                loc = f"pack {pid!r} entry {ie['path']!r}"
                if ie["compression"] != ("zlib" if me.get("codec") == "zlib" else "stored"):
                    errors.append(f"{loc}: compression {ie['compression']!r} != codec {me.get('codec')!r}")
                if ie["offset"] != me.get("offset"):
                    errors.append(f"{loc}: offset {ie['offset']} != manifest {me.get('offset')}")
                if ie["stored_size"] != me.get("size"):
                    errors.append(f"{loc}: stored_size {ie['stored_size']} != manifest {me.get('size')}")
                if ie["raw_size"] != me.get("raw_size"):
                    errors.append(f"{loc}: raw_size {ie['raw_size']} != manifest {me.get('raw_size')}")
                expected_type = bm.DGPACK_TYPE.get(me.get("type"))
                if ie["type"] != expected_type:
                    errors.append(f"{loc}: dgpack type {ie['type']!r} != expected {expected_type!r}")
        if pack_entries:
            max_align = max(int(e.get("align", 0)) for e in pack_entries)
            if header["alignment"] != max_align:
                errors.append(
                    f"pack {pid!r}: header alignment {header['alignment']} != max entry align {max_align}"
                )
        else:
            errors.append(f"pack {pid!r}: empty pack is not produced by policy")

    total_bytes = pack_bytes + loose_bytes
    if total_bytes > bm.MAX_TOTAL_BYTES:
        errors.append(
            f"total built payload size {total_bytes} exceeds 2.5 GiB budget {bm.MAX_TOTAL_BYTES}"
        )
    stats.update(
        {
            "pack_bytes": pack_bytes,
            "loose_bytes": loose_bytes,
            "total_bytes": total_bytes,
            "manifest_sha256": _sha256_file(manifest_path),
            "manifest_bytes": manifest_path.stat().st_size,
        }
    )
    stats["types"] = sorted(t for t in stats["types"] if t is not None)
    stats["residencies"] = sorted(r for r in stats["residencies"] if r is not None)
    return errors, stats


# ---------------------------------------------------------------------------
# 2/3. Determinism builds + independent verification
# ---------------------------------------------------------------------------


def _repeat_to(data: bytes, size: int) -> bytes:
    if not data:
        raise ValueError("pattern must not be empty")
    return (data * (size // len(data) + 1))[:size]


def _lcg_bytes(size: int, seed: int) -> bytes:
    """Deterministic pseudo-random bytes (zlib cannot shrink >= 10%)."""
    x = (0x12345678 ^ (seed * 0x9E3779B9)) & 0xFFFFFFFF
    out = bytearray()
    for _ in range(size):
        x = (1664525 * x + 1013904223) & 0xFFFFFFFF
        out.append((x >> 16) & 0xFF)
    return bytes(out)


def _jsonish_payload(tag: str, size: int) -> bytes:
    rows = "".join(
        f'{{"gate":"asset-pipeline","tag":"{tag}","row":{i:04d},"synthetic":true}}\n'
        for i in range(32)
    ).encode("utf-8")
    return _repeat_to(rows, size)


def _pcm16_payload(size: int) -> bytes:
    return _repeat_to(bytes((i * 7 + 3) & 0xFF for i in range(64)), size)


def _rgba_pattern(width: int, height: int) -> bytes:
    out = bytearray()
    for y in range(height):
        for x in range(width):
            out += bytes(((x * 13) & 0xFF, (y * 17) & 0xFF, ((x + y) * 7) & 0xFF, 0xFF))
    return bytes(out)


def _write_json(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_generated_fixtures(root: Path) -> list[Path]:
    """Create tiny synthetic stand-ins for all asset types in a temp tree."""
    payloads = root / "payloads"
    frags = root / "fragments"
    payloads.mkdir(parents=True, exist_ok=True)
    frags.mkdir(parents=True, exist_ok=True)

    loc_strings = _jsonish_payload("loc_strings", 2304)
    payload_bytes = {
        "boot_config.json": _jsonish_payload("boot_config", 2048),
        "shader_fetch.bin": _jsonish_payload("shader_fetch", 1536),
        "title_bg.bin": _rgba_pattern(16, 16),
        "sky.bin": _rgba_pattern(32, 32),
        "texture_atlas.bin": _repeat_to(_jsonish_payload("texture_atlas", 1024), 2048),
        "pcm_click.bin": _pcm16_payload(1024),
        "bgm_theme.ogg": _jsonish_payload("bgm_theme", 2000),
        "voice_line.ogg": _jsonish_payload("voice_line", 2560),
        "font_ui.bin": _jsonish_payload("font_ui", 1792),
        "font_atlas.bin": _lcg_bytes(1024, 1),
        "gameplay_tables.json": _jsonish_payload("gameplay_tables", 3072),
        "loc_strings.json": loc_strings,
        "loc_strings_dup.json": loc_strings,
        "raw_probe.bin": _lcg_bytes(1024, 2),
        "intro.mp4": _jsonish_payload("intro_mp4", 2048),
    }
    for name, data in payload_bytes.items():
        (payloads / name).write_bytes(data)

    notes = "runtime-generated synthetic gate fixture (no game content)"
    docs: dict[str, dict[str, Any]] = {
        "core": {
            "schema": bm.FRAGMENT_SCHEMA,
            "producer": "gate-core/1.0",
            "source_root": "../payloads",
            "notes": notes + " - resident shader + boot data",
            "entries": [
                {
                    "path": "data/boot_config", "type": "data", "format": "json",
                    "source": "boot_config.json", "residency": "resident", "priority": 0,
                    "meta": {"dataset": "boot_config", "encoding": "utf-8", "schema": "config.v1"},
                },
                {
                    "path": "shaders/fetch_main", "type": "shader", "format": "gnm_fetch_bin",
                    "source": "shader_fetch.bin", "residency": "resident", "priority": 2,
                    "meta": {"stage": "fetch", "dialect": "gnm-fetch-v1"},
                },
            ],
        },
        "textures": {
            "schema": bm.FRAGMENT_SCHEMA,
            "producer": "gate-textures/1.0",
            "source_root": "../payloads",
            "notes": notes + " - gpu_direct + stream + explicit zlib texture",
            "entries": [
                {
                    "path": "textures/ui/title_bg", "type": "texture", "format": "rgba8",
                    "source": "title_bg.bin", "residency": "preload", "priority": 40,
                    "gpu_direct": True,
                    "meta": {
                        "width": 16, "height": 16, "pixel_format": "rgba8",
                        "srgb": True, "mip_count": 1,
                    },
                },
                {
                    "path": "textures/env/sky", "type": "texture", "format": "bc7",
                    "source": "sky.bin", "residency": "stream", "priority": 130,
                    "chunk_size": 4096,
                    "meta": {
                        "width": 32, "height": 32, "pixel_format": "bc7",
                        "srgb": False, "mip_count": 1,
                    },
                },
                {
                    "path": "textures/atlas/icons", "type": "texture", "format": "rgba8",
                    "source": "texture_atlas.bin", "residency": "ondemand", "priority": 140,
                    "codec": "zlib",
                    "meta": {
                        "width": 16, "height": 16, "pixel_format": "rgba8",
                        "srgb": True, "mip_count": 1,
                    },
                },
            ],
        },
        "audio": {
            "schema": bm.FRAGMENT_SCHEMA,
            "producer": "gate-audio/1.0",
            "source_root": "../payloads",
            "notes": notes + " - PCM + vorbis + streaming voice",
            "entries": [
                {
                    "path": "audio/se/click", "type": "audio", "format": "pcm_s16le",
                    "source": "pcm_click.bin", "residency": "ondemand", "priority": 100,
                    "meta": {
                        "sample_rate": 8000, "channels": 1,
                        "sample_format": "s16le", "duration_ms": 64,
                    },
                },
                {
                    "path": "audio/bgm/theme", "type": "audio", "format": "ogg_vorbis",
                    "source": "bgm_theme.ogg", "residency": "ondemand", "priority": 95,
                    "meta": {
                        "sample_rate": 48000, "channels": 2,
                        "sample_format": "vorbis", "duration_ms": 1000, "loop": True,
                    },
                },
                {
                    "path": "audio/voice/line01", "type": "audio", "format": "ogg_vorbis",
                    "source": "voice_line.ogg", "residency": "stream", "priority": 85,
                    "chunk_size": 4096,
                    "meta": {
                        "sample_rate": 48000, "channels": 1,
                        "sample_format": "vorbis", "duration_ms": 500,
                    },
                },
            ],
        },
        "fonts": {
            "schema": bm.FRAGMENT_SCHEMA,
            "producer": "gate-fonts/1.0",
            "source_root": "../payloads",
            "notes": notes + " - compressible TTF stand-in + incompressible atlas",
            "entries": [
                {
                    "path": "fonts/ui_regular", "type": "font", "format": "ttf",
                    "source": "font_ui.bin", "residency": "preload", "priority": 40,
                    "meta": {
                        "family": "Gate Sans", "style": "Regular",
                        "glyph_count": 64, "kind": "truetype",
                    },
                },
                {
                    "path": "fonts/glyph_atlas", "type": "font", "format": "atlas_bin",
                    "source": "font_atlas.bin", "residency": "preload", "priority": 41,
                    "meta": {
                        "family": "Gate Sans", "style": "Regular",
                        "glyph_count": 64, "kind": "atlas",
                    },
                },
            ],
        },
        "data": {
            "schema": bm.FRAGMENT_SCHEMA,
            "producer": "gate-data/1.0",
            "source_root": "../payloads",
            "notes": notes + " - gameplay data with cross-fragment dependency + raw blob",
            "entries": [
                {
                    "path": "data/gameplay_tables", "type": "data", "format": "json",
                    "source": "gameplay_tables.json", "residency": "ondemand", "priority": 100,
                    "deps": ["data/boot_config"],
                    "meta": {
                        "dataset": "gameplay_tables", "encoding": "utf-8", "schema": "tables.v1",
                    },
                },
                {
                    "path": "data/loc/ui_strings", "type": "data", "format": "json",
                    "source": "loc_strings.json", "residency": "ondemand", "priority": 60,
                    "meta": {"dataset": "loc_ui_strings", "encoding": "utf-8", "schema": "loc.v1"},
                },
                {
                    "path": "misc/raw_probe", "type": "raw", "format": "bin",
                    "source": "raw_probe.bin", "residency": "ondemand", "priority": 200,
                    "meta": {"category": "probe"},
                },
            ],
        },
        "video": {
            "schema": bm.FRAGMENT_SCHEMA,
            "producer": "gate-video/1.0",
            "source_root": "../payloads",
            "notes": notes + " - loose mp4 stand-in",
            "entries": [
                {
                    "path": "video/intro.mp4", "type": "video", "format": "mp4",
                    "source": "intro.mp4", "residency": "ondemand", "priority": 30,
                    "storage": "loose",
                    "meta": {
                        "container": "mp4", "video_codec": "h264",
                        "width": 320, "height": 240, "duration_ms": 1000,
                    },
                },
            ],
        },
        "duplicate": {
            "schema": bm.FRAGMENT_SCHEMA,
            "producer": "gate-data-dup/1.0",
            "source_root": "../payloads",
            "notes": notes + " - exact duplicate of data/loc/ui_strings for dedupe",
            "entries": [
                {
                    "path": "data/loc/ui_strings", "type": "data", "format": "json",
                    "source": "loc_strings_dup.json", "residency": "ondemand", "priority": 60,
                    "meta": {"dataset": "loc_ui_strings", "encoding": "utf-8", "schema": "loc.v1"},
                },
            ],
        },
    }
    written: list[Path] = []
    for name, doc in sorted(docs.items()):
        path = frags / f"{name}.json"
        _write_json(path, doc)
        written.append(path)
    return sorted(written)


def _asset_files(root: Path) -> dict[str, Path]:
    if not root.is_dir():
        return {}
    return {
        p.relative_to(root).as_posix(): p
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.name != "manifest.json"
    }


def _run_determinism_pair(
    label: str,
    fragments: list[Path],
    a_root: Path,
    b_root: Path,
    emit_dir: Path,
    schema: dict,
    errors: list[str],
) -> dict[str, Any] | None:
    if not fragments:
        errors.append(f"{label}: no fragment files found")
        return None
    a_manifest = a_root / "manifest.json"
    b_manifest = b_root / "manifest.json"

    cmd_a: list[object] = [sys.executable, str(BUILD_TOOL)]
    for frag in fragments:
        cmd_a += ["--fragment", str(frag)]
    cmd_a += [
        "--out", str(a_manifest), "--build-id", "gate-v1",
        "--generated-utc", FIXED_UTC, "--verify", "--json",
        "--emit-pack-manifests", str(emit_dir),
    ]
    rc_a, out_a, err_a = _run(cmd_a)
    if rc_a != 0:
        errors.append(
            f"{label}: build A failed (rc={rc_a}): {_clip(err_a or out_a, 700)}"
        )
        return None
    try:
        summary_a = json.loads(out_a)
    except json.JSONDecodeError as exc:
        errors.append(f"{label}: build A stdout is not JSON: {exc}: {_clip(out_a)}")
        return None

    cmd_b: list[object] = [sys.executable, str(BUILD_TOOL)]
    for frag in reversed(fragments):
        cmd_b += ["--fragment", str(frag)]
    cmd_b += [
        "--out", str(b_manifest), "--build-id", "gate-v1",
        "--verify", "--json",
    ]
    rc_b, out_b, err_b = _run(cmd_b, env={"SOURCE_DATE_EPOCH": FIXED_EPOCH})
    if rc_b != 0:
        errors.append(
            f"{label}: build B failed (rc={rc_b}): {_clip(err_b or out_b, 700)}"
        )
        return None
    try:
        summary_b = json.loads(out_b)
    except json.JSONDecodeError as exc:
        errors.append(f"{label}: build B stdout is not JSON: {exc}: {_clip(out_b)}")
        return None

    if summary_a.get("verified") is not True or summary_b.get("verified") is not True:
        errors.append(f"{label}: build summary verified flag is not true")
    try:
        bytes_a = a_manifest.read_bytes()
        bytes_b = b_manifest.read_bytes()
    except OSError as exc:
        errors.append(f"{label}: cannot read built manifests: {exc}")
        return None
    sha_a = _sha256_bytes(bytes_a)
    sha_b = _sha256_bytes(bytes_b)
    if bytes_a != bytes_b:
        errors.append(
            f"{label}: manifest bytes differ between build A (sha256={sha_a}) "
            f"and build B (sha256={sha_b})"
        )
    if summary_a.get("manifest_sha256") != sha_a:
        errors.append(f"{label}: build A summary manifest_sha256 disagrees with file")
    try:
        doc = json.loads(bytes_a.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: built manifest is not valid UTF-8 JSON: {exc}")
        return None
    if doc.get("generated_utc") != FIXED_UTC:
        errors.append(
            f"{label}: generated_utc {doc.get('generated_utc')!r} != {FIXED_UTC!r} "
            "(SOURCE_DATE_EPOCH / --generated-utc mismatch)"
        )
    if summary_a.get("entries") != summary_b.get("entries"):
        errors.append(f"{label}: summary entry counts differ between builds")

    files_a = _asset_files(a_root)
    files_b = _asset_files(b_root)
    if set(files_a) != set(files_b):
        errors.append(
            f"{label}: built file sets differ: only_A={sorted(set(files_a) - set(files_b))[:5]} "
            f"only_B={sorted(set(files_b) - set(files_a))[:5]}"
        )
    compared = 0
    for rel in sorted(set(files_a) & set(files_b)):
        ba = files_a[rel].read_bytes()
        bb = files_b[rel].read_bytes()
        if ba != bb:
            errors.append(
                f"{label}: built file differs between A and B: {rel} "
                f"(sha256 A={_sha256_bytes(ba)[:16]} B={_sha256_bytes(bb)[:16]})"
            )
        compared += 1

    rc_v, out_v, err_v = _run(
        [
            sys.executable, str(BUILD_TOOL), "--manifest", str(a_manifest),
            "--verify", "--no-jsonschema", "--json",
        ]
    )
    if rc_v != 0:
        errors.append(
            f"{label}: build_manifest --verify failed (rc={rc_v}): {_clip(err_v or out_v, 600)}"
        )
    else:
        try:
            if json.loads(out_v).get("ok") is not True:
                errors.append(f"{label}: build_manifest --verify JSON ok != true")
        except json.JSONDecodeError as exc:
            errors.append(f"{label}: build_manifest --verify stdout not JSON: {exc}")

    rc_c, out_c, err_c = _run(
        [
            sys.executable, str(VALIDATOR_TOOL), str(a_manifest),
            "--root", str(a_root), "--verify-payloads", "--no-jsonschema",
        ]
    )
    if rc_c != 0 or not out_c.startswith("OK "):
        errors.append(
            f"{label}: validate_asset_manifest --root --verify-payloads failed "
            f"(rc={rc_c}): {_clip(err_c or out_c, 600)}"
        )

    perrors, stats = _validate_built_manifest(a_manifest, a_root, schema)
    for perr in perrors[:30]:
        errors.append(f"{label}: policy: {perr}")
    if len(perrors) > 30:
        errors.append(f"{label}: policy: ... ({len(perrors) - 30} more errors)")

    # Deterministic direct repack from the emitted dgpack pack manifests.
    repack_dir = a_root.parent / f"{a_root.name}_repack"
    pack_manifests = sorted(emit_dir.glob("*.manifest.json")) if emit_dir.is_dir() else []
    if not pack_manifests:
        errors.append(f"{label}: no emitted pack manifests found in {emit_dir}")
    repacked = 0
    for pm in pack_manifests:
        pack_id = pm.name[: -len(".manifest.json")]
        out_pack = repack_dir / f"{pack_id}.dgpack"
        out_pack.parent.mkdir(parents=True, exist_ok=True)
        rc_p, out_p, err_p = _run(
            [sys.executable, str(DGPACK_TOOL), "pack", str(pm), "-o", str(out_pack), "--json"]
        )
        built_pack = a_root / "packs" / f"{pack_id}.dgpack"
        if rc_p != 0:
            errors.append(
                f"{label}: dgpack repack {pack_id} failed (rc={rc_p}): {_clip(err_p or out_p, 400)}"
            )
            continue
        if not built_pack.is_file():
            errors.append(f"{label}: emitted pack manifest {pack_id} has no built pack")
            continue
        if built_pack.read_bytes() != out_pack.read_bytes():
            errors.append(f"{label}: repacked {pack_id}.dgpack differs from build output")
        repacked += 1
    if len(pack_manifests) != len(summary_a.get("packs", [])):
        errors.append(
            f"{label}: emitted pack manifest count {len(pack_manifests)} != built pack count "
            f"{len(summary_a.get('packs', []))}"
        )

    return {
        "summary_a": summary_a,
        "summary_b": summary_b,
        "manifest": doc,
        "manifest_path": a_manifest,
        "assets_root": a_root,
        "manifest_sha256": sha_a,
        "manifest_bytes": len(bytes_a),
        "files_compared": compared,
        "repacked_packs": repacked,
        "stats": stats,
    }


def _check_coverage(
    label: str,
    info: dict[str, Any],
    *,
    expected_entries: int,
    expected_pack_ids: set[str],
    require_all_types: bool = True,
    require_all_residencies: bool = True,
    require_zlib: bool = False,
    errors: list[str],
) -> None:
    stats = info["stats"]
    summary = info["summary_a"]
    if not stats:
        errors.append(f"{label}: no policy stats available for coverage check")
        return
    if summary.get("entries") != expected_entries:
        errors.append(f"{label}: built entries {summary.get('entries')} != expected {expected_entries}")
    if stats.get("entries") != expected_entries:
        errors.append(f"{label}: manifest entries {stats.get('entries')} != expected {expected_entries}")
    if summary.get("duplicates_removed") != 1:
        errors.append(
            f"{label}: duplicates_removed {summary.get('duplicates_removed')} != expected 1"
        )
    if summary.get("loose_entries") != 1:
        errors.append(f"{label}: loose_entries {summary.get('loose_entries')} != expected 1")
    if set(stats.get("pack_ids", [])) != expected_pack_ids:
        errors.append(
            f"{label}: pack ids {sorted(stats.get('pack_ids', []))} != expected "
            f"{sorted(expected_pack_ids)}"
        )
    if require_all_types and set(stats.get("types", [])) != set(bm.VALID_TYPES):
        errors.append(f"{label}: fixture types {stats.get('types')} do not cover {list(bm.VALID_TYPES)}")
    if require_all_residencies and set(stats.get("residencies", [])) != set(bm.VALID_RESIDENCIES):
        errors.append(
            f"{label}: fixture residencies {stats.get('residencies')} do not cover "
            f"{list(bm.VALID_RESIDENCIES)}"
        )
    if stats.get("loose", 0) < 1:
        errors.append(f"{label}: fixture exercises no loose video entry")
    if stats.get("gpu_direct", 0) < 1:
        errors.append(f"{label}: fixture exercises no gpu_direct texture")
    if stats.get("stream", 0) < 1:
        errors.append(f"{label}: fixture exercises no stream entry")
    if stats.get("deps_entries", 0) < 1:
        errors.append(f"{label}: fixture exercises no entry dependencies")
    if require_zlib and stats.get("zlib", 0) < 1:
        errors.append(f"{label}: fixture exercises no zlib-compressed entry")
    if stats.get("stored", 0) < 1:
        errors.append(f"{label}: fixture exercises no stored (codec=none) entry")


def check_generated_determinism(
    tmp: Path, schema: dict
) -> tuple[SubResult, list[tuple[str, Path]]]:
    name = "determinism.generated"
    errors: list[str] = []
    fragments = _write_generated_fixtures(tmp / "gen_fixtures")
    info = _run_determinism_pair(
        name, fragments, tmp / "gen_a", tmp / "gen_b", tmp / "gen_a_manifests", schema, errors
    )
    if info is None:
        return SubResult(name, "FAIL", "generated fixture build failed", errors[:40]), []
    _check_coverage(
        name, info, expected_entries=GEN_ENTRY_COUNT, expected_pack_ids=GEN_PACK_IDS,
        require_zlib=True, errors=errors,
    )
    packs = [(f"generated:{Path(p).name}", Path(p)) for p in info["stats"].get("pack_paths", [])]
    if errors:
        return (
            SubResult(name, "FAIL", f"{len(errors)} determinism/policy error(s)", errors[:60]),
            packs,
        )
    st = info["stats"]
    detail = (
        f"{len(fragments)} generated fragments -> 2 builds byte-identical "
        f"(manifest {info['manifest_sha256'][:16]}..., {info['manifest_bytes']} B, "
        f"{st['entries']} entries, {st['packs']} packs, {st['loose']} loose, "
        f"{st['zlib']} zlib, {info['files_compared']} files compared, "
        f"{info['repacked_packs']} packs repacked identically)"
    )
    return SubResult(name, "PASS", detail), packs


def check_committed_fixture_determinism(
    tmp: Path, schema: dict
) -> tuple[SubResult, list[tuple[str, Path]]]:
    name = "determinism.committed"
    errors: list[str] = []
    frag_dir = COMMITTED_FIXTURE_DIR / "fragments"
    fragments = sorted(frag_dir.glob("*.json")) if frag_dir.is_dir() else []
    if not fragments:
        return SubResult(name, "FAIL", f"no committed fragments in {frag_dir}"), []
    info = _run_determinism_pair(
        name, fragments, tmp / "committed_a", tmp / "committed_b",
        tmp / "committed_a_manifests", schema, errors,
    )
    if info is None:
        return SubResult(name, "FAIL", "committed fixture build failed", errors[:40]), []
    _check_coverage(
        name, info, expected_entries=13, expected_pack_ids=GEN_PACK_IDS,
        require_zlib=False, errors=errors,
    )
    packs = [(f"committed:{Path(p).name}", Path(p)) for p in info["stats"].get("pack_paths", [])]
    if errors:
        return (
            SubResult(name, "FAIL", f"{len(errors)} determinism/policy error(s)", errors[:60]),
            packs,
        )
    st = info["stats"]
    detail = (
        f"{len(fragments)} committed fixture fragments -> 2 builds byte-identical "
        f"(manifest {info['manifest_sha256'][:16]}..., {info['manifest_bytes']} B, "
        f"{st['entries']} entries, {st['packs']} packs, {st['loose']} loose, "
        f"{st['zlib']} zlib, {info['files_compared']} files compared, "
        f"{info['repacked_packs']} packs repacked identically)"
    )
    return SubResult(name, "PASS", detail), packs


# ---------------------------------------------------------------------------
# 4. C++ dgpack reader probe cross-check
# ---------------------------------------------------------------------------

_PROBE_MISSING_TOOLCHAIN_MARKERS = (
    "no cmake_cxx_compiler could be found",
    "no cmake_cxx_compiler",
    "cmake_cxx_compiler not set",
    "could not find any instance of visual studio",
    "no such file or directory",
    "is not a full path",
)

_PROBE_HEADER_FIELDS = (
    "version_major", "version_minor", "flags", "entry_count", "index_offset",
    "index_size", "total_size", "index_crc32", "alignment",
)

_PROBE_ENTRY_FIELDS = (
    "path", "type", "compression", "flags", "offset", "stored_size", "raw_size", "crc32",
)


def _find_probe_binary(build_dir: Path) -> Path | None:
    candidates = [
        build_dir / "dgpack_probe",
        build_dir / "dgpack_probe.exe",
        build_dir / "Release" / "dgpack_probe.exe",
        build_dir / "bin" / "dgpack_probe",
        build_dir / "bin" / "dgpack_probe.exe",
        build_dir / "bin" / "Release" / "dgpack_probe.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    for pattern in ("dgpack_probe.exe", "dgpack_probe"):
        matches = [p for p in build_dir.rglob(pattern) if p.is_file()]
        if matches:
            return sorted(matches)[0]
    return None


def _build_probe(build_dir: Path) -> tuple[Path | None, str | None, list[str]]:
    logs: list[str] = []
    cmake = shutil.which("cmake")
    if not cmake:
        return None, "cmake not found on PATH", logs
    gen_args: list[str] = []
    ninja = shutil.which("ninja")
    if ninja:
        if os.name != "nt":
            gen_args = ["-G", "Ninja"]
        elif shutil.which("g++") or (
            shutil.which("cl") and os.environ.get("INCLUDE") and os.environ.get("LIB")
        ):
            # MinGW g++ or an MSVC developer prompt works with Ninja without
            # extra discovery; otherwise let CMake pick the Visual Studio
            # generator (clang++/cl on PATH may still need VS link.exe setup).
            gen_args = ["-G", "Ninja"]
    configure = [
        cmake, "-S", str(REPO_ROOT / "src" / "assets"), "-B", str(build_dir),
        "-DCMAKE_BUILD_TYPE=Release", "-DDGPACK_BUILD_TESTS=ON", *gen_args,
    ]
    rc, out, err = _run(configure, timeout=600)
    combined = (out + "\n" + err).strip()
    logs.append(f"configure rc={rc} ({_clip(combined, 300)})")
    if rc != 0:
        combined_lower = combined.lower()
        if any(marker in combined_lower for marker in _PROBE_MISSING_TOOLCHAIN_MARKERS):
            return (
                None,
                f"CMake configure could not find a C++ toolchain: {_clip(combined, 240)}",
                logs,
            )
        logs.extend(combined.splitlines()[-20:])
        return None, None, logs
    build = [
        cmake, "--build", str(build_dir), "--config", "Release", "--target", "dgpack_probe",
    ]
    rc, out, err = _run(build, timeout=600)
    combined = (out + "\n" + err).strip()
    logs.append(f"build rc={rc} ({_clip(combined, 300)})")
    if rc != 0:
        logs.extend(combined.splitlines()[-20:])
        return None, None, logs
    probe = _find_probe_binary(build_dir)
    if probe is None:
        logs.append(f"dgpack_probe binary not found under {build_dir}")
        return None, None, logs
    return probe, None, logs


def _crosscheck_packs_with_probe(
    probe: Path, packs: list[tuple[str, Path]]
) -> tuple[list[str], int]:
    errors: list[str] = []
    entry_count = 0
    for label, pack_path in packs:
        rc, out, err = _run([str(probe), str(pack_path)], timeout=60)
        if rc != 0:
            errors.append(f"{label}: probe exited {rc}: {_clip(out + ' ' + err, 300)}")
            continue
        try:
            probe_doc = json.loads(out)
        except json.JSONDecodeError as exc:
            errors.append(f"{label}: probe output is not JSON: {exc}: {_clip(out, 200)}")
            continue
        if not isinstance(probe_doc, dict) or probe_doc.get("ok") is not True:
            errors.append(f"{label}: probe reported error: {_clip(out, 300)}")
            continue
        try:
            py_doc = dgpack_mod.verify_pack_file(pack_path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{label}: python dgpack verify failed: {exc}")
            continue
        probe_header = probe_doc.get("header", {})
        py_header = py_doc["header"]
        for field_name in _PROBE_HEADER_FIELDS:
            if probe_header.get(field_name) != py_header.get(field_name):
                errors.append(
                    f"{label}: header.{field_name} C++={probe_header.get(field_name)!r} "
                    f"Python={py_header.get(field_name)!r}"
                )
        probe_entries = probe_doc.get("entries", [])
        py_entries = py_doc["entries"]
        if len(probe_entries) != len(py_entries):
            errors.append(
                f"{label}: entry count C++={len(probe_entries)} Python={len(py_entries)}"
            )
            continue
        for idx, (pe, ye) in enumerate(zip(probe_entries, py_entries)):
            entry_count += 1
            for field_name in _PROBE_ENTRY_FIELDS:
                if pe.get(field_name) != ye.get(field_name):
                    errors.append(
                        f"{label}: entry[{idx}].{field_name} C++={pe.get(field_name)!r} "
                        f"Python={ye.get(field_name)!r}"
                    )
            if pe.get("read_size") != ye.get("raw_size"):
                errors.append(
                    f"{label}: entry[{idx}].read_size C++={pe.get('read_size')!r} "
                    f"!= raw_size {ye.get('raw_size')!r}"
                )
    return errors, entry_count


def check_cpp_crosscheck(packs: list[tuple[str, Path]], args: argparse.Namespace) -> SubResult:
    name = "dgpack-cpp-crosscheck"
    if args.no_cpp:
        return SubResult(name, "SKIP", "disabled by --no-cpp")
    all_packs = list(packs)
    if DGPACK_FIXTURE.is_file():
        all_packs.insert(0, (f"fixture:{DGPACK_FIXTURE.name}", DGPACK_FIXTURE))
    if not all_packs:
        return SubResult(name, "SKIP", "no packs available to cross-check")
    logs: list[str] = []
    if args.cpp_probe:
        probe = Path(args.cpp_probe).resolve()
        if not probe.is_file():
            return SubResult(name, "FAIL", f"--cpp-probe not found: {probe}")
    else:
        build_dir = (
            Path(args.cpp_build_dir).resolve()
            if args.cpp_build_dir
            else REPO_ROOT / "build" / "asset-pipeline-gate" / "cpp"
        )
        probe, skip_reason, logs = _build_probe(build_dir)
        if skip_reason:
            return SubResult(name, "SKIP", skip_reason, logs)
        if probe is None:
            return SubResult(name, "FAIL", "failed to build dgpack_probe", logs)
    errors, entry_count = _crosscheck_packs_with_probe(probe, all_packs)
    if errors:
        return SubResult(
            name,
            "FAIL",
            f"{len(errors)} mismatch(es) across {len(all_packs)} packs",
            errors[:60],
        )
    return SubResult(
        name,
        "PASS",
        f"{len(all_packs)} packs / {entry_count} entries match C++ reader ({probe.name})",
    )


# ---------------------------------------------------------------------------
# 5. Wave3 x-task compiler selftests (discovered when present)
# ---------------------------------------------------------------------------


def _discover_x_compiler_selftests() -> list[Path]:
    scripts: set[Path] = set()
    for pattern in ("selftest_*.py", "*_selftest.py"):
        for path in TOOL_DIR.rglob(pattern):
            if path.is_file() and "__pycache__" not in path.parts:
                scripts.add(path)
    tests_dir = REPO_ROOT / "tests" / "assets"
    if tests_dir.is_dir():
        for path in tests_dir.glob("test_convert_*.py"):
            if path.is_file():
                scripts.add(path)
    return sorted(scripts)


def check_x_compiler_selftests() -> SubResult:
    name = "x-compiler-selftests"
    scripts = _discover_x_compiler_selftests()
    if not scripts:
        return SubResult(
            name,
            "SKIP",
            "no compiler selftests present (tools/assets/selftest_*.py, *_selftest.py "
            "or tests/assets/test_convert_*.py)",
        )
    errors: list[str] = []
    for script in scripts:
        rel = script.relative_to(REPO_ROOT).as_posix()
        rc, out, err = _run([sys.executable, str(script)], timeout=300)
        if rc != 0:
            errors.append(f"{rel}: exit {rc}: {_clip(err or out, 400)}")
    if errors:
        return SubResult(name, "FAIL", f"{len(errors)}/{len(scripts)} selftest(s) failed", errors)
    names = ", ".join(p.relative_to(REPO_ROOT).as_posix() for p in scripts)
    return SubResult(name, "PASS", f"{len(scripts)} selftest(s) passed: {names}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="check_asset_pipeline.py",
        description="Asset pipeline metadata, determinism, policy and reader gate.",
    )
    parser.add_argument(
        "--no-cpp", action="store_true", help="skip the C++ dgpack reader cross-check"
    )
    parser.add_argument(
        "--cpp-build-dir", default=None,
        help="CMake build dir for dgpack_probe (default: build/asset-pipeline-gate/cpp)",
    )
    parser.add_argument(
        "--cpp-probe", default=None, help="path to a prebuilt dgpack_probe executable"
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="print logs for passing subchecks too",
    )
    args = parser.parse_args(argv)
    started = time.perf_counter()
    try:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[FAIL] schema: cannot load {SCHEMA_PATH}: {exc}")
        print("ASSET-PIPELINE-GATE: FAIL subchecks=1 failed=1 skipped=0")
        return 1

    results: list[SubResult] = []
    with tempfile.TemporaryDirectory(prefix="dg-asset-gate-") as tmp_name:
        tmp = Path(tmp_name)
        results.append(check_committed_metadata(schema))
        gen_result, gen_packs = check_generated_determinism(tmp, schema)
        results.append(gen_result)
        committed_result, committed_packs = check_committed_fixture_determinism(tmp, schema)
        results.append(committed_result)
        results.append(check_cpp_crosscheck(gen_packs + committed_packs, args))
        results.append(check_x_compiler_selftests())

    for result in results:
        print(f"[{result.status}] {result.name}: {result.detail}")
        if result.logs and (result.status == "FAIL" or args.verbose):
            for line in result.logs:
                print(f"    {line}")
    failed = sum(1 for r in results if r.status == "FAIL")
    skipped = sum(1 for r in results if r.status == "SKIP")
    status = "FAIL" if failed else "PASS"
    elapsed = time.perf_counter() - started
    print(
        f"ASSET-PIPELINE-GATE: {status} subchecks={len(results)} failed={failed} "
        f"skipped={skipped} elapsed={elapsed:.2f}s"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
