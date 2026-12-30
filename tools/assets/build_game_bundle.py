#!/usr/bin/env python3
"""build_game_bundle.py - orchestrate the full game asset bundle build (task x12).

Collects the wave3 converter fragments (x01-x11), resolves per-fragment payload
roots, stages normalized fragment copies, invokes tools/assets/build_manifest.py
(validation, pack sizing/budgets, deterministic pack assignment) and emits:

  <out>/manifest.json          dg.asset-manifest/1 (from build_manifest.py)
  <out>/packs/<id>.dgpack      .dgpack v1.0 packs (from build_manifest.py)
  <out>/video/movie_XX.mp4     staged loose video payloads
  <out>/sha256_index.json      machine-readable sha256 index of every artifact
  <out>/SHA256SUMS             sha256sum-compatible checksum list
  <out>/budget_report.json     pack list/sizes/entry counts, budget + gaps
  <out>/budget_report.md       human-readable budget report
  <out>/bundle_lock.json       deterministic lock: fragments, packs, totals
  <out>/bundle_report.json     verification + determinism log

Verification performed on every primary build:
  * build_manifest.py --verify (manifest schema/semantics + pack cross-checks)
  * tools/ps4/validate_asset_manifest.py --root <out> --verify-payloads
  * tools/assets/dgpack.py verify <pack> --json for every pack, cross-checked
    against the manifest sha256 / byte size / entry count
  * C++ reader probe (tests/assets/dgpack_probe.cpp built through
    src/assets/CMakeLists.txt) compares header + entry table for every pack
    (or a deterministic --cpp-spot N subset). SKIP when cmake/toolchain is
    unavailable; use --no-cpp to skip explicitly.
  * optional --check-determinism: rebuild into a temp directory and compare
    sha256 of every deterministic artifact (manifest, packs, loose files,
    sha256 index, SHA256SUMS, budget reports, bundle lock).

Exit codes: 0 = success (partial/over-budget allowed only when the matching
--allow-* flag is passed), 1 = build/validation/verification failure.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Sequence

TOOL_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOL_DIR.parents[1]
BUILD_MANIFEST_SCRIPT = TOOL_DIR / "build_manifest.py"
DGPACK_SCRIPT = TOOL_DIR / "dgpack.py"
VALIDATOR_SCRIPT = REPO_ROOT / "tools" / "ps4" / "validate_asset_manifest.py"

ORCHESTRATOR_ID = "tools/assets/build_game_bundle.py/1.0"
FRAGMENT_SCHEMA = "dg.asset-fragment/1"
MANIFEST_SCHEMA = "dg.asset-manifest/1"
LOCK_SCHEMA = "dg.game-bundle-lock/1"
SHA256_INDEX_SCHEMA = "dg.bundle-sha256-index/1"
BUDGET_REPORT_SCHEMA = "dg.game-bundle-budget/1"
BUNDLE_REPORT_SCHEMA = "dg.game-bundle-report/1"

BUDGET_BYTES = 2684354560                       # pipeline ceiling: 2.5 GiB
MAX_PACK_BYTES = 2 * 1024 * 1024 * 1024         # per-pack schema cap: 2 GiB
DEFAULT_BUILD_ID = "game-bundle-v1"
DEFAULT_GENERATED_UTC = "2026-01-01T00:00:00Z"  # fixed default for reproducibility

# Canonical wave3 fragment registry (x01-x11). Order is deterministic and does
# not depend on filesystem enumeration. `fragment` is relative to the repo (or
# to a --fragment-overlay root that mirrors the repo layout).
FRAGMENT_REGISTRY: tuple[dict[str, Any], ...] = (
    {
        "id": "x01",
        "name": "textures",
        "fragment": "analysis/textures/texture_fragment.json",
        "producer": "x01-convert-textures/1.0",
        "description": "converted GPU texture payloads",
    },
    {
        "id": "x02",
        "name": "audio",
        "fragment": "analysis/audio/audio_fragment.json",
        "producer": "x02-convert-audio/1.0",
        "description": "converted audio PCM payloads",
    },
    {
        "id": "x03",
        "name": "fonts",
        "fragment": "analysis/fonts/font_fragment.json",
        "producer": "x03-convert-fonts/1.0",
        "description": "converted font faces + atlases",
    },
    {
        "id": "x04",
        "name": "localization",
        "fragment": "analysis/localization/localization_fragment.json",
        "producer": "x04-localization/1.0",
        "description": "localization string tables",
    },
    {
        "id": "x05",
        "name": "gameplay",
        "fragment": "analysis/gameplay/gameplay_fragment.json",
        "producer": "x05-gameplay-data/1.0",
        "description": "gameplay data tables",
    },
    {
        "id": "x06",
        "name": "story",
        "fragment": "analysis/gameplay/story_fragment.json",
        "producer": "x06-story/1.0",
        "description": "story script data",
    },
    {
        "id": "x07",
        "name": "ui",
        "fragment": "analysis/ui/ui_fragment.json",
        "producer": "x07-ui-layouts/1.0",
        "description": "UI layout data",
    },
    {
        "id": "x08",
        "name": "models",
        "fragment": "analysis/models/model_fragment.json",
        "producer": "x08-convert-models/1.0",
        "description": "static model GLBs + material data",
    },
    {
        "id": "x09",
        "name": "flipbooks",
        "fragment": "analysis/flipbooks/flipbook_fragment.json",
        "producer": "x09-flipbooks/1.0",
        "description": "flipbook atlas descriptors + textures",
    },
    {
        "id": "x10",
        "name": "video",
        "fragment": "analysis/video/video_fragment.json",
        "producer": "x10-video/1.0",
        "description": "loose MP4 movie payloads",
        "variants": {
            "uniform720": "analysis/video/video_fragment_uniform720.json",
        },
    },
    {
        "id": "x11",
        "name": "config",
        "fragment": "analysis/config/config_fragment.json",
        "producer": "x11-config/1.0",
        "description": "runtime configuration JSON",
    },
)
REGISTRY_IDS = tuple(spec["id"] for spec in FRAGMENT_REGISTRY)
REGISTRY_BY_ID = {spec["id"]: spec for spec in FRAGMENT_REGISTRY}

_WIN_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")
_CACHE_DECL_RE = re.compile(r"^(?:[A-Za-z]:)?[\\/]dgps4-cache[\\/](.+)$", re.IGNORECASE)

_PROBE_MISSING_TOOLCHAIN_MARKERS = (
    "no cmake_cxx_compiler could be found",
    "no cmake_cxx_compiler",
    "cmake_cxx_compiler not set",
    "could not find any instance of visual studio",
    "no such file or directory",
    "is not a full path",
)
_PROBE_HEADER_FIELDS = (
    "version_major",
    "version_minor",
    "flags",
    "entry_count",
    "index_offset",
    "index_size",
    "total_size",
    "index_crc32",
    "alignment",
)
_PROBE_ENTRY_FIELDS = (
    "path",
    "type",
    "compression",
    "flags",
    "offset",
    "stored_size",
    "raw_size",
    "crc32",
)


class BundleError(Exception):
    """Raised for any fragment resolution, build, validation or verify error."""


@dataclasses.dataclass
class BundleConfig:
    out_dir: Path
    build_id: str
    generated_utc: str
    fragment_dir: Path
    fragment_overlays: list[Path]
    fragment_overrides: dict[str, Path]
    extra_fragments: list[Path]
    payload_roots: dict[str, Path]
    cache_root: Path
    video_variant: str
    budget_bytes: int
    split_threshold: int | None
    allow_missing: bool
    allow_missing_payloads: bool
    allow_over_budget: bool
    clean: bool
    no_jsonschema: bool
    no_cpp: bool
    cpp_probe: Path | None
    cpp_build_dir: Path | None
    cpp_spot: int
    check_determinism: bool
    build_manifest_script: Path
    dgpack_script: Path
    validator_script: Path


@dataclasses.dataclass
class StagedFragment:
    id: str
    name: str
    display_fragment: str
    producer: str
    staged_path: Path
    kind: str  # "registry" or "extra"


@dataclasses.dataclass
class BuildResult:
    out_dir: Path
    manifest_doc: dict[str, Any]
    manifest_sha256: str
    manifest_bytes: int
    pack_rows: list[dict[str, Any]]
    loose_rows: list[dict[str, Any]]
    totals: dict[str, Any]
    budget_compliant: bool
    complete: bool
    fragments_info: list[dict[str, Any]]
    gaps: dict[str, Any]
    budget_report: dict[str, Any]
    fragments_info_for_lock: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    artifacts: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    verification: dict[str, Any] = dataclasses.field(default_factory=dict)
    verification_errors: list[str] = dataclasses.field(default_factory=list)
    verify_docs: dict[str, dict[str, Any]] = dataclasses.field(default_factory=dict)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_json(path: Path, doc: Any) -> bytes:
    data = (json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    return data


def _write_text(path: Path, text: str) -> bytes:
    data = text.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    return data


def _run(cmd: Sequence[str], *, cwd: Path | None = None, timeout: int | None = None) -> tuple[int, str, str]:
    """Run a subprocess, returning (returncode, stdout, stderr)."""
    try:
        proc = subprocess.run(
            list(cmd),
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout if isinstance(exc.stdout, str) else ""
        err = exc.stderr if isinstance(exc.stderr, str) else ""
        return 124, out, (err + f"\ncommand timed out after {timeout}s").strip()
    except OSError as exc:
        return 127, "", f"cannot execute {cmd[0]!r}: {exc}"


def _clip(text: str, limit: int = 600) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def _looks_abs(text: str) -> bool:
    return Path(text).is_absolute() or bool(_WIN_ABS_RE.match(text)) or text.startswith("/")


def _default_cache_root() -> Path:
    env = os.environ.get("DGPS4_CACHE_ROOT")
    if env:
        return Path(env)
    if os.name == "nt":
        return Path("C:/dgps4-cache")
    return Path.home() / ".cache" / "dgps4-cache"


def _resolve_generated_utc(explicit: str | None) -> str:
    if explicit is not None:
        if not explicit.strip():
            raise BundleError("--generated-utc must not be empty")
        return explicit
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch:
        try:
            dt = _dt.datetime.fromtimestamp(int(epoch), tz=_dt.timezone.utc)
        except (ValueError, OverflowError, OSError) as exc:
            raise BundleError(f"invalid SOURCE_DATE_EPOCH={epoch!r}: {exc}") from exc
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return DEFAULT_GENERATED_UTC


def _parse_kv(value: str) -> tuple[str, str]:
    if "=" not in value:
        raise argparse.ArgumentTypeError(f"expected ID=PATH, got {value!r}")
    key, rest = value.split("=", 1)
    key = key.strip()
    rest = rest.strip()
    if not key or not rest:
        raise argparse.ArgumentTypeError(f"expected ID=PATH, got {value!r}")
    return key, rest


def _check_output_dir_cleanable(path: Path) -> None:
    resolved = path.resolve()
    if resolved == REPO_ROOT.resolve() or (resolved / ".git").exists():
        raise BundleError(f"refusing to clean repository directory: {path}")
    if resolved.parent == resolved:
        raise BundleError(f"refusing to clean filesystem root: {path}")


# ---------------------------------------------------------------------------
# Fragment discovery + payload root resolution
# ---------------------------------------------------------------------------


def _display_fragment_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return path.name


def _looks_like_fragment(doc: Any) -> bool:
    return isinstance(doc, dict) and doc.get("schema") == FRAGMENT_SCHEMA and isinstance(doc.get("entries"), list)


def _entry_source_path(base: Path, source: str) -> Path:
    if _looks_abs(source):
        return Path(source)
    return base / source


def _scan_entries_payloads(
    entries: list[Any], base: Path
) -> tuple[list[Any], list[dict[str, str]]]:
    """Split entries into (present, missing) by source-file existence.

    Malformed entries (not dicts / no source string) are kept so that
    build_manifest.py reports the real validation error.
    """
    kept: list[Any] = []
    missing: list[dict[str, str]] = []
    for item in entries:
        if not isinstance(item, dict) or not isinstance(item.get("source"), str) or not item["source"].strip():
            kept.append(item)
            continue
        source = item["source"]
        src_path = _entry_source_path(base, source)
        if src_path.is_file():
            kept.append(item)
        else:
            path = item.get("path") if isinstance(item.get("path"), str) else source
            missing.append({"path": path, "source": source})
    return kept, missing


def _candidate_bases(
    fragment_path: Path,
    doc: dict[str, Any],
    cache_root: Path,
    registry_rel: str | None,
    override: Path | None,
) -> list[Path]:
    if override is not None:
        return [override]
    declared = doc.get("source_root")
    candidates: list[Path] = []
    if declared is not None:
        if not isinstance(declared, str) or not declared.strip():
            raise BundleError(f"{fragment_path}: 'source_root' must be a non-empty string")
        if _looks_abs(declared):
            if os.name == "nt" and Path(declared).is_absolute():
                candidates.append(Path(declared))
            if declared.startswith("/"):
                candidates.append(Path(declared))
            match = _CACHE_DECL_RE.match(declared)
            if match:
                rel = match.group(1).replace("\\", "/")
                candidates.append(cache_root / rel)
        else:
            candidates.append((fragment_path.resolve().parent / declared).resolve())
    else:
        candidates.append(fragment_path.resolve().parent)
    if registry_rel:
        candidates.append(cache_root / Path(registry_rel).parent)
    deduped: list[Path] = []
    seen: set[str] = set()
    for cand in candidates:
        key = str(cand).replace("\\", "/").lower() if os.name == "nt" else str(cand)
        if key not in seen:
            seen.add(key)
            deduped.append(cand)
    return deduped


def _choose_base(
    fragment_path: Path,
    doc: dict[str, Any],
    cache_root: Path,
    registry_rel: str | None,
    override: Path | None,
) -> tuple[Path, list[Any], list[dict[str, str]]]:
    candidates = _candidate_bases(fragment_path, doc, cache_root, registry_rel, override)
    if override is not None:
        if not override.is_dir():
            raise BundleError(f"--payload-root directory does not exist: {override}")
        search = [override]
    else:
        existing = [c for c in candidates if c.is_dir()]
        search = existing or candidates[:1]

    entries = doc.get("entries")
    if not isinstance(entries, list):
        raise BundleError(f"{fragment_path}: 'entries' must be a list")

    best: tuple[Path, list[Any], list[dict[str, str]]] | None = None
    for base in search:
        kept, missing = _scan_entries_payloads(entries, base)
        if not missing:
            return base, kept, missing
        if best is None or len(missing) < len(best[2]):
            best = (base, kept, missing)
    assert best is not None
    return best


def _resolve_fragment_inputs(
    cfg: BundleConfig, staging_dir: Path
) -> tuple[list[StagedFragment], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Discover fragments, resolve payload roots and stage normalized copies.

    Returns (staged_fragments, fragments_info, lock_fragments, gaps).
    """
    for overlay in cfg.fragment_overlays:
        if not overlay.is_dir():
            raise BundleError(f"--fragment-overlay directory does not exist: {overlay}")

    staged: list[StagedFragment] = []
    fragments_info: list[dict[str, Any]] = []
    lock_fragments: list[dict[str, Any]] = []
    missing_fragments: list[dict[str, Any]] = []
    missing_payload_fragments: list[dict[str, Any]] = []
    unresolved_payload_errors: list[str] = []
    omitted_empty: list[dict[str, Any]] = []

    def process_fragment(
        *,
        frag_id: str,
        name: str,
        display: str,
        src_path: Path,
        kind: str,
        registry_rel: str | None,
        override: Path | None,
        override_kind: str,
    ) -> None:
        try:
            raw_bytes = src_path.read_bytes()
            doc = json.loads(raw_bytes.decode("utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BundleError(f"{display}: cannot read fragment {src_path}: {exc}") from exc
        if not _looks_like_fragment(doc):
            raise BundleError(
                f"{display}: not a {FRAGMENT_SCHEMA} document with an 'entries' list"
            )
        producer = doc.get("producer") if isinstance(doc.get("producer"), str) else ""
        entries = doc["entries"]
        entries_total = len(entries)
        fragment_sha = _sha256_bytes(raw_bytes)

        base, kept, missing = _choose_base(
            src_path, doc, cfg.cache_root, registry_rel, override
        )

        skipped_paths = [m["path"] for m in missing]
        if missing:
            if not cfg.allow_missing_payloads:
                sample = ", ".join(m["source"] for m in missing[:3])
                unresolved_payload_errors.append(
                    f"{frag_id} ({display}): {len(missing)}/{entries_total} payload(s) missing "
                    f"under resolved base {base} (e.g. {sample})"
                )
            missing_payload_fragments.append(
                {
                    "id": frag_id,
                    "fragment": display,
                    "entries_total": entries_total,
                    "entries_missing": len(missing),
                    "entries_included": len(kept),
                    "skipped_paths": skipped_paths[:200],
                    "skipped_paths_truncated": len(skipped_paths) > 200,
                }
            )

        included = kept
        if not included:
            omitted_empty.append({"id": frag_id, "fragment": display, "entries_total": entries_total})
            fragments_info.append(
                {
                    "id": frag_id,
                    "name": name,
                    "fragment": display,
                    "kind": kind,
                    "resolution": override_kind,
                    "present": True,
                    "producer": producer,
                    "fragment_sha256": fragment_sha,
                    "fragment_bytes": len(raw_bytes),
                    "entries_in_fragment": entries_total,
                    "entries_included": 0,
                    "entries_skipped_missing_payloads": len(missing),
                }
            )
            lock_fragments.append(
                {
                    "id": frag_id,
                    "name": name,
                    "fragment": display,
                    "kind": kind,
                    "sha256": fragment_sha,
                    "bytes": len(raw_bytes),
                    "producer": producer,
                    "entries_in_fragment": entries_total,
                    "entries_included": 0,
                }
            )
            return

        # Stage a normalized copy with an absolute source_root so build_manifest
        # uses the resolved per-fragment payload base. The manifest/lock never
        # embed these paths, so outputs stay machine-independent.
        staged_doc = dict(doc)
        staged_doc["source_root"] = base.resolve().as_posix()
        staged_doc["entries"] = included
        staged_path = staging_dir / f"{frag_id.replace(':', '_')}.json"
        _write_json(staged_path, staged_doc)

        staged.append(
            StagedFragment(
                id=frag_id,
                name=name,
                display_fragment=display,
                producer=producer,
                staged_path=staged_path,
                kind=kind,
            )
        )
        fragments_info.append(
            {
                "id": frag_id,
                "name": name,
                "fragment": display,
                "kind": kind,
                "resolution": override_kind,
                "present": True,
                "producer": producer,
                "fragment_sha256": fragment_sha,
                "fragment_bytes": len(raw_bytes),
                "entries_in_fragment": entries_total,
                "entries_included": len(included),
                "entries_skipped_missing_payloads": len(missing),
            }
        )
        lock_fragments.append(
            {
                "id": frag_id,
                "name": name,
                "fragment": display,
                "kind": kind,
                "sha256": fragment_sha,
                "bytes": len(raw_bytes),
                "producer": producer,
                "entries_in_fragment": entries_total,
                "entries_included": len(included),
            }
        )

    # 1. Registry fragments x01-x11 in deterministic order.
    for spec in FRAGMENT_REGISTRY:
        frag_id = spec["id"]
        display_rel = spec["fragment"]
        if frag_id == "x10" and cfg.video_variant == "uniform720":
            display_rel = spec["variants"]["uniform720"]
        if frag_id in cfg.fragment_overrides:
            src_path = cfg.fragment_overrides[frag_id]
            if not src_path.is_file():
                raise BundleError(f"--fragment {frag_id}={src_path}: fragment file not found")
            process_fragment(
                frag_id=frag_id,
                name=spec["name"],
                display=display_rel,
                src_path=src_path,
                kind="registry",
                registry_rel=spec["fragment"],
                override=cfg.payload_roots.get(frag_id),
                override_kind="fragment-override",
            )
            continue
        found: Path | None = None
        found_in = ""
        for overlay in cfg.fragment_overlays:
            cand = overlay / display_rel
            if cand.is_file():
                found = cand
                found_in = "overlay"
                break
        if found is None:
            cand = cfg.fragment_dir / display_rel
            if cand.is_file():
                found = cand
                found_in = "repo"
        if found is None:
            missing_fragments.append(
                {"id": frag_id, "name": spec["name"], "fragment": display_rel, "description": spec["description"]}
            )
            fragments_info.append(
                {
                    "id": frag_id,
                    "name": spec["name"],
                    "fragment": display_rel,
                    "kind": "registry",
                    "resolution": "missing",
                    "present": False,
                    "producer": spec["producer"],
                    "fragment_sha256": None,
                    "fragment_bytes": 0,
                    "entries_in_fragment": 0,
                    "entries_included": 0,
                    "entries_skipped_missing_payloads": 0,
                }
            )
            lock_fragments.append(
                {
                    "id": frag_id,
                    "name": spec["name"],
                    "fragment": display_rel,
                    "kind": "registry",
                    "sha256": None,
                    "bytes": 0,
                    "producer": spec["producer"],
                    "entries_in_fragment": 0,
                    "entries_included": 0,
                }
            )
            continue
        process_fragment(
            frag_id=frag_id,
            name=spec["name"],
            display=display_rel,
            src_path=found,
            kind="registry",
            registry_rel=spec["fragment"],
            override=cfg.payload_roots.get(frag_id),
            override_kind=found_in,
        )

    if unresolved_payload_errors:
        shown = "\n  - ".join(unresolved_payload_errors)
        raise BundleError(
            "missing payload files for fragment(s):\n  - "
            + shown
            + "\nPass --payload-root ID=DIR (or --cache-root DIR), or use "
            "--allow-missing-payloads to build a partial bundle with gaps recorded."
        )

    if missing_fragments and not cfg.allow_missing:
        ids = ", ".join(m["id"] for m in missing_fragments)
        listing = "\n  - ".join(
            f"{m['id']} ({m['name']}): {m['fragment']}" for m in missing_fragments
        )
        raise BundleError(
            f"missing {len(missing_fragments)} of {len(FRAGMENT_REGISTRY)} registry fragments "
            f"({ids}):\n  - {listing}\nStage them under --fragment-overlay DIR (repo layout), "
            "override with --fragment ID=PATH, or pass --allow-missing for a partial build."
        )

    # 2. Extra fragments (not part of x01-x11 completeness).
    for idx, extra_path in enumerate(cfg.extra_fragments):
        if not extra_path.is_file():
            raise BundleError(f"--extra-fragment not found: {extra_path}")
        display = _display_fragment_path(extra_path)
        process_fragment(
            frag_id=f"extra{idx}:{extra_path.stem}",
            name=extra_path.stem,
            display=display,
            src_path=extra_path,
            kind="extra",
            registry_rel=None,
            override=None,
            override_kind="extra",
        )

    if unresolved_payload_errors:
        shown = "\n  - ".join(unresolved_payload_errors)
        raise BundleError(
            "missing payload files for fragment(s):\n  - "
            + shown
            + "\nPass --payload-root ID=DIR (or --cache-root DIR), or use "
            "--allow-missing-payloads to build a partial bundle with gaps recorded."
        )

    if not staged:
        raise BundleError("no fragment entries available to build the bundle")

    complete = (
        not missing_fragments
        and not missing_payload_fragments
        and not omitted_empty
        and all(
            info["present"] and info["entries_in_fragment"] > 0
            and info["entries_included"] == info["entries_in_fragment"]
            for info in fragments_info
            if info["kind"] == "registry"
        )
    )
    gaps: dict[str, Any] = {
        "complete": complete,
        "missing_fragments": missing_fragments,
        "omitted_empty_fragments": omitted_empty,
        "missing_payloads": missing_payload_fragments,
        "budget_overage_bytes": 0,
    }
    return staged, fragments_info, lock_fragments, gaps


# ---------------------------------------------------------------------------
# C++ reader probe
# ---------------------------------------------------------------------------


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


def _ensure_probe(cfg: BundleConfig) -> tuple[Path | None, str, str, list[str]]:
    """Return (probe_path, status, detail, logs) with status READY|SKIP|FAIL."""
    if cfg.cpp_probe is not None:
        probe = cfg.cpp_probe.resolve()
        if probe.is_file():
            return probe, "READY", "", []
        return None, "FAIL", "explicit --cpp-probe not found", []
    build_dir = (
        cfg.cpp_build_dir.resolve()
        if cfg.cpp_build_dir is not None
        else (REPO_ROOT / "build" / "dgpack-probe")
    )
    existing = _find_probe_binary(build_dir)
    if existing is not None:
        return existing, "READY", "", []

    cmake = shutil.which("cmake")
    if not cmake:
        return None, "SKIP", "cmake not found on PATH", []

    logs: list[str] = []
    gen_args: list[str] = []
    ninja = shutil.which("ninja")
    if ninja:
        if os.name != "nt" or shutil.which("g++") or (
            shutil.which("cl") and os.environ.get("INCLUDE") and os.environ.get("LIB")
        ):
            gen_args = ["-G", "Ninja"]
    configure = [
        cmake,
        "-S",
        str(REPO_ROOT / "src" / "assets"),
        "-B",
        str(build_dir),
        "-DCMAKE_BUILD_TYPE=Release",
        "-DDGPACK_BUILD_TESTS=ON",
        *gen_args,
    ]
    rc, out, err = _run(configure, timeout=600)
    combined = (out + "\n" + err).strip()
    logs.append(f"configure rc={rc} ({_clip(combined, 300)})")
    if rc != 0:
        if any(marker in combined.lower() for marker in _PROBE_MISSING_TOOLCHAIN_MARKERS):
            return None, "SKIP", "CMake configure could not find a C++ toolchain", logs
        logs.extend(combined.splitlines()[-20:])
        return None, "FAIL", "failed to configure dgpack_probe", logs

    build = [
        cmake,
        "--build",
        str(build_dir),
        "--config",
        "Release",
        "--target",
        "dgpack_probe",
    ]
    rc, out, err = _run(build, timeout=600)
    combined = (out + "\n" + err).strip()
    logs.append(f"build rc={rc} ({_clip(combined, 300)})")
    if rc != 0:
        logs.extend(combined.splitlines()[-20:])
        return None, "FAIL", "failed to build dgpack_probe", logs
    probe = _find_probe_binary(build_dir)
    if probe is None:
        logs.append(f"dgpack_probe binary not found under {build_dir}")
        return None, "FAIL", "dgpack_probe binary not found after build", logs
    return probe, "READY", "", logs


def _select_spot_packs(packs: list[dict[str, Any]], spot: int) -> list[dict[str, Any]]:
    if spot <= 0 or spot >= len(packs):
        return list(packs)
    if spot == 1:
        return [packs[0]]
    indices = sorted({round(i * (len(packs) - 1) / (spot - 1)) for i in range(spot)})
    return [packs[i] for i in indices]


def _run_cpp_probe(
    cfg: BundleConfig,
    out_dir: Path,
    pack_rows: list[dict[str, Any]],
    verify_docs: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], list[str]]:
    if cfg.no_cpp:
        return (
            {
                "status": "SKIP",
                "reason": "disabled by --no-cpp",
                "probe": None,
                "packs_checked": [],
                "entries_checked": 0,
            },
            [],
        )
    selected = _select_spot_packs(pack_rows, cfg.cpp_spot)
    probe, status, detail, logs = _ensure_probe(cfg)
    if status == "SKIP":
        return (
            {
                "status": "SKIP",
                "reason": detail,
                "probe": None,
                "packs_checked": [],
                "entries_checked": 0,
            },
            [],
        )
    if status != "READY" or probe is None:
        for line in logs[-10:]:
            print(line, file=sys.stderr)
        return (
            {
                "status": "FAIL",
                "reason": detail,
                "probe": None,
                "packs_checked": [],
                "entries_checked": 0,
            },
            [f"cpp probe: {detail}"],
        )

    errors: list[str] = []
    entries_checked = 0
    checked_ids: list[str] = []
    for row in selected:
        pack_id = row["id"]
        checked_ids.append(pack_id)
        pack_path = out_dir / row["path"]
        rc, out, err = _run([str(probe), str(pack_path)], timeout=300)
        if rc != 0:
            errors.append(f"cpp probe pack {pack_id}: probe exited {rc}: {_clip(out + ' ' + err, 240)}")
            continue
        try:
            probe_doc = json.loads(out)
        except json.JSONDecodeError as exc:
            errors.append(f"cpp probe pack {pack_id}: probe output is not JSON: {exc}")
            continue
        if not isinstance(probe_doc, dict) or probe_doc.get("ok") is not True:
            errors.append(f"cpp probe pack {pack_id}: probe reported error: {_clip(out, 240)}")
            continue
        py_doc = verify_docs.get(pack_id)
        if not py_doc:
            errors.append(f"cpp probe pack {pack_id}: no Python verify document available")
            continue
        probe_header = probe_doc.get("header", {})
        py_header = py_doc.get("header", {})
        for field in _PROBE_HEADER_FIELDS:
            if probe_header.get(field) != py_header.get(field):
                errors.append(
                    f"cpp probe pack {pack_id}: header.{field} C++={probe_header.get(field)!r} "
                    f"Python={py_header.get(field)!r}"
                )
        probe_entries = probe_doc.get("entries", [])
        py_entries = py_doc.get("entries", [])
        if len(probe_entries) != len(py_entries):
            errors.append(
                f"cpp probe pack {pack_id}: entry count C++={len(probe_entries)} Python={len(py_entries)}"
            )
            continue
        for idx, (pe, ye) in enumerate(zip(probe_entries, py_entries)):
            entries_checked += 1
            for field in _PROBE_ENTRY_FIELDS:
                if pe.get(field) != ye.get(field):
                    errors.append(
                        f"cpp probe pack {pack_id}: entry[{idx}].{field} "
                        f"C++={pe.get(field)!r} Python={ye.get(field)!r}"
                    )
            if pe.get("read_size") != ye.get("raw_size"):
                errors.append(
                    f"cpp probe pack {pack_id}: entry[{idx}].read_size={pe.get('read_size')!r} "
                    f"!= raw_size {ye.get('raw_size')!r}"
                )
    if errors:
        for err in errors[:20]:
            print(err, file=sys.stderr)
        return (
            {
                "status": "FAIL",
                "reason": f"{len(errors)} mismatch(es) across {len(selected)} pack(s)",
                "probe": probe.name,
                "packs_checked": checked_ids,
                "entries_checked": entries_checked,
            },
            errors,
        )
    return (
        {
            "status": "PASS",
            "reason": f"{len(selected)} pack(s) / {entries_checked} entries match C++ reader",
            "probe": probe.name,
            "packs_checked": checked_ids,
            "entries_checked": entries_checked,
        },
        [],
    )


# ---------------------------------------------------------------------------
# Budget / lock / markdown builders
# ---------------------------------------------------------------------------


def _format_mib(n: int) -> str:
    return f"{n / (1024 * 1024):.2f}"


def _budget_markdown(report: dict[str, Any]) -> str:
    totals = report["totals"]
    budget = report["budget"]
    gaps = report["gaps"]
    lines: list[str] = []
    lines.append("# Game asset bundle budget report")
    lines.append("")
    lines.append(f"- Build ID: `{report['build_id']}`")
    lines.append(f"- Generated UTC: `{report['generated_utc']}`")
    lines.append(f"- Bundle complete: `{'yes' if report['complete'] else 'no'}`")
    lines.append(f"- Budget compliant: `{'yes' if totals['budget_compliant'] else 'no'}`")
    lines.append(
        f"- Total payload: {totals['total_bytes']} bytes ({_format_mib(totals['total_bytes'])} MiB)"
    )
    lines.append(
        f"- Budget ceiling: {budget['budget_bytes']} bytes ({_format_mib(budget['budget_bytes'])} MiB); "
        f"headroom {totals['headroom_bytes']} bytes"
    )
    lines.append(
        f"- Packs: {totals['packs']} ({totals['pack_bytes']} bytes), loose: {totals['entries_loose']} "
        f"({totals['loose_bytes']} bytes), entries: {totals['entries_total']}"
    )
    lines.append(
        f"- Per-pack 2 GiB cap: max observed {totals['max_pack_bytes_observed']} bytes "
        f"(all within cap: `{'yes' if totals['all_packs_within_2gib'] else 'no'}`)"
    )
    lines.append("")
    lines.append("## Packs")
    lines.append("")
    lines.append("| Pack | Kind | Priority | Entries | Stored | Zlib | Bytes | MiB | Within 2 GiB | SHA-256 |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |")
    for pack in report["packs"]:
        lines.append(
            f"| `{pack['id']}` | {pack['kind']} | {pack['priority']} | {pack['entries']} | "
            f"{pack['stored_entries']} | {pack['zlib_entries']} | {pack['bytes']} | "
            f"{_format_mib(pack['bytes'])} | {'yes' if pack['within_2gib'] else 'NO'} | "
            f"`{pack['sha256']}` |"
        )
    lines.append("")
    lines.append(f"Total packs: {len(report['packs'])}; pack bytes: {totals['pack_bytes']}.")
    lines.append("")
    lines.append("## Loose assets")
    lines.append("")
    lines.append("| Path | Bytes | SHA-256 |")
    lines.append("| --- | ---: | --- |")
    for item in report["loose"]:
        lines.append(f"| `{item['path']}` | {item['bytes']} | `{item['sha256']}` |")
    lines.append("")
    lines.append(f"Total loose files: {len(report['loose'])}; loose bytes: {totals['loose_bytes']}.")
    lines.append("")
    lines.append("## Fragments")
    lines.append("")
    lines.append("| ID | Name | Fragment | Kind | Present | Included/Total | Skipped | Bytes | SHA-256 |")
    lines.append("| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |")
    for frag in report["fragments"]:
        sha = f"`{frag['fragment_sha256']}`" if frag.get("fragment_sha256") else "-"
        lines.append(
            f"| {frag['id']} | {frag['name']} | `{frag['fragment']}` | {frag['kind']} | "
            f"{'yes' if frag['present'] else 'NO'} | "
            f"{frag['entries_included']}/{frag['entries_in_fragment']} | "
            f"{frag['entries_skipped_missing_payloads']} | {frag['fragment_bytes']} | {sha} |"
        )
    lines.append("")
    lines.append("## Gaps")
    lines.append("")
    if report["complete"] and gaps.get("budget_overage_bytes", 0) <= 0:
        lines.append("- No gaps: all 11 registry fragments present with every payload included.")
    else:
        if report["complete"]:
            lines.append("- Fragment coverage is complete, but the bundle exceeds the budget.")
        if gaps.get("missing_fragments"):
            ids = ", ".join(m["id"] for m in gaps["missing_fragments"])
            lines.append(f"- Missing fragments ({len(gaps['missing_fragments'])}): {ids}")
            for m in gaps["missing_fragments"]:
                lines.append(f"  - `{m['id']}` ({m['name']}): `{m['fragment']}`")
        if gaps.get("omitted_empty_fragments"):
            for m in gaps["omitted_empty_fragments"]:
                lines.append(
                    f"- Omitted empty fragment: `{m['id']}` ({m['fragment']}; "
                    f"{m['entries_total']} entries, 0 available)"
                )
        if gaps.get("missing_payloads"):
            for m in gaps["missing_payloads"]:
                sample = ", ".join(f"`{p}`" for p in m["skipped_paths"][:5])
                more = f" (+{m['entries_missing'] - 5} more)" if m["entries_missing"] > 5 else ""
                lines.append(
                    f"- `{m['id']}`: {m['entries_missing']}/{m['entries_total']} payload(s) "
                    f"missing; skipped: {sample}{more}"
                )
        if gaps.get("budget_overage_bytes", 0) > 0:
            lines.append(f"- Over budget by {gaps['budget_overage_bytes']} bytes.")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Core build
# ---------------------------------------------------------------------------


def _prepare_out_dir(cfg: BundleConfig, out_dir: Path) -> None:
    if out_dir.exists():
        if not out_dir.is_dir():
            raise BundleError(f"output path is not a directory: {out_dir}")
        contents = list(out_dir.iterdir())
        if contents:
            raise BundleError(
                f"output directory is not empty: {out_dir} (pass --clean to replace it)"
            )
    out_dir.mkdir(parents=True, exist_ok=True)


def _build_into(
    cfg: BundleConfig,
    out_dir: Path,
    staged_fragments: list[StagedFragment],
    fragments_info: list[dict[str, Any]],
    lock_fragments: list[dict[str, Any]],
    gaps_template: dict[str, Any],
    *,
    verify_extra: bool,
) -> BuildResult:
    _prepare_out_dir(cfg, out_dir)

    manifest_path = out_dir / "manifest.json"
    build_budget = (1 << 50) if cfg.allow_over_budget else cfg.budget_bytes

    cmd: list[str] = [
        sys.executable,
        str(cfg.build_manifest_script),
        "--out",
        str(manifest_path),
        "--build-id",
        cfg.build_id,
        "--generated-utc",
        cfg.generated_utc,
        "--total-budget-bytes",
        str(build_budget),
        "--verify",
        "--json",
    ]
    for frag in staged_fragments:
        cmd += ["--fragment", str(frag.staged_path)]
    if cfg.split_threshold is not None:
        cmd += ["--split-threshold", str(cfg.split_threshold)]
    if cfg.no_jsonschema:
        cmd.append("--no-jsonschema")

    rc, out, err = _run(cmd, cwd=REPO_ROOT)
    if rc != 0:
        message = _clip((err.strip() or out.strip()), 1200)
        hint = ""
        if "--total-budget-bytes" in message:
            hint = (
                "\nHint: the bundle exceeds the 2.5 GiB budget; try --video-variant uniform720 "
                "or pass --allow-over-budget to build and report the overage."
            )
        raise BundleError(f"build_manifest.py failed (exit {rc}): {message}{hint}")
    try:
        build_summary = json.loads(out)
    except json.JSONDecodeError as exc:
        raise BundleError(f"build_manifest.py did not emit JSON: {exc}: {_clip(out, 400)}") from exc
    if not isinstance(build_summary, dict):
        raise BundleError("build_manifest.py JSON summary is not an object")

    if not manifest_path.is_file():
        raise BundleError(f"build_manifest.py did not create {manifest_path.name}")
    manifest_raw = manifest_path.read_bytes()
    manifest_sha = _sha256_bytes(manifest_raw)
    manifest_bytes = len(manifest_raw)
    try:
        manifest = json.loads(manifest_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BundleError(f"generated manifest is not valid JSON: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("schema") != MANIFEST_SCHEMA:
        raise BundleError("generated manifest does not have schema dg.asset-manifest/1")
    entries = manifest.get("entries")
    packs_doc = manifest.get("packs")
    if not isinstance(entries, list) or not isinstance(packs_doc, list):
        raise BundleError("generated manifest has invalid 'entries'/'packs' arrays")

    entries_by_pack: dict[str, list[dict[str, Any]]] = {}
    loose_entries: list[dict[str, Any]] = []
    for entry in entries:
        if entry.get("storage") == "pack":
            entries_by_pack.setdefault(entry.get("pack"), []).append(entry)
        elif entry.get("storage") == "loose":
            loose_entries.append(entry)
    loose_entries.sort(key=lambda e: e.get("path", ""))

    # Verify pack files against manifest and collect per-pack rows.
    pack_rows: list[dict[str, Any]] = []
    for pack in sorted(packs_doc, key=lambda p: (p.get("priority", 0), p.get("id", ""))):
        pack_id = pack.get("id")
        rel_path = pack.get("path")
        if not isinstance(pack_id, str) or not isinstance(rel_path, str):
            raise BundleError("manifest pack entry missing id/path")
        pack_path = out_dir / rel_path
        if not pack_path.is_file():
            raise BundleError(f"manifest pack file missing: {rel_path}")
        actual_size = pack_path.stat().st_size
        actual_sha = _sha256_file(pack_path)
        if actual_size != pack.get("bytes"):
            raise BundleError(
                f"pack {pack_id}: file size {actual_size} != manifest bytes {pack.get('bytes')}"
            )
        if actual_sha != pack.get("sha256"):
            raise BundleError(
                f"pack {pack_id}: file sha256 {actual_sha} != manifest sha256 {pack.get('sha256')}"
            )
        pack_entries = entries_by_pack.get(pack_id, [])
        pack_rows.append(
            {
                "id": pack_id,
                "path": rel_path,
                "kind": pack.get("kind", ""),
                "priority": pack.get("priority", 0),
                "bytes": actual_size,
                "sha256": actual_sha,
                "entries": len(pack_entries),
                "stored_entries": sum(1 for e in pack_entries if e.get("codec") == "none"),
                "zlib_entries": sum(1 for e in pack_entries if e.get("codec") == "zlib"),
                "within_2gib": actual_size <= MAX_PACK_BYTES,
            }
        )

    # Verify loose payloads and collect rows.
    loose_rows: list[dict[str, Any]] = []
    for entry in loose_entries:
        rel_path = entry.get("path")
        if not isinstance(rel_path, str):
            raise BundleError("loose manifest entry missing path")
        loose_path = out_dir / rel_path
        if not loose_path.is_file():
            raise BundleError(f"loose asset missing under output root: {rel_path}")
        actual_size = loose_path.stat().st_size
        actual_sha = _sha256_file(loose_path)
        if actual_size != entry.get("raw_size") or actual_size != entry.get("size"):
            raise BundleError(
                f"loose asset {rel_path}: size {actual_size} != manifest "
                f"raw_size {entry.get('raw_size')} / size {entry.get('size')}"
            )
        if actual_sha != entry.get("sha256"):
            raise BundleError(f"loose asset {rel_path}: sha256 mismatch vs manifest")
        loose_rows.append(
            {"path": rel_path, "bytes": actual_size, "sha256": actual_sha}
        )

    pack_bytes = sum(p["bytes"] for p in pack_rows)
    loose_bytes = sum(l["bytes"] for l in loose_rows)
    total_bytes = pack_bytes + loose_bytes
    max_pack_observed = max((p["bytes"] for p in pack_rows), default=0)
    all_packs_within_2gib = all(p["within_2gib"] for p in pack_rows)
    budget_compliant = total_bytes <= cfg.budget_bytes and all_packs_within_2gib
    headroom = cfg.budget_bytes - total_bytes

    totals: dict[str, Any] = {
        "entries_total": len(entries),
        "entries_packed": sum(p["entries"] for p in pack_rows),
        "entries_loose": len(loose_rows),
        "packs": len(pack_rows),
        "pack_bytes": pack_bytes,
        "loose_bytes": loose_bytes,
        "total_bytes": total_bytes,
        "budget_bytes": cfg.budget_bytes,
        "headroom_bytes": headroom,
        "max_pack_bytes_observed": max_pack_observed,
        "all_packs_within_2gib": all_packs_within_2gib,
        "budget_compliant": budget_compliant,
    }

    gaps = json.loads(json.dumps(gaps_template))
    gaps["budget_overage_bytes"] = max(0, total_bytes - cfg.budget_bytes)
    if gaps.get("complete") and not budget_compliant:
        # Completeness is about fragment/payload coverage, not budget; keep as-is.
        pass
    complete = bool(gaps.get("complete"))

    budget_report: dict[str, Any] = {
        "schema": BUDGET_REPORT_SCHEMA,
        "build_id": cfg.build_id,
        "generated_utc": cfg.generated_utc,
        "complete": complete,
        "budget": {
            "budget_bytes": cfg.budget_bytes,
            "budget_gib": round(cfg.budget_bytes / (1024 ** 3), 6),
            "max_pack_bytes": MAX_PACK_BYTES,
        },
        "totals": totals,
        "packs": [
            {
                "id": p["id"],
                "path": p["path"],
                "kind": p["kind"],
                "priority": p["priority"],
                "entries": p["entries"],
                "stored_entries": p["stored_entries"],
                "zlib_entries": p["zlib_entries"],
                "bytes": p["bytes"],
                "sha256": p["sha256"],
                "within_2gib": p["within_2gib"],
            }
            for p in pack_rows
        ],
        "loose": loose_rows,
        "fragments": fragments_info,
        "gaps": gaps,
    }
    _write_json(out_dir / "budget_report.json", budget_report)
    _write_text(out_dir / "budget_report.md", _budget_markdown(budget_report))

    # sha256 index + sha256sum-compatible list.
    indexed: list[dict[str, Any]] = [
        {"path": "manifest.json", "bytes": manifest_bytes, "sha256": manifest_sha}
    ]
    indexed.extend(
        {"path": p["path"], "bytes": p["bytes"], "sha256": p["sha256"]} for p in pack_rows
    )
    indexed.extend(
        {"path": l["path"], "bytes": l["bytes"], "sha256": l["sha256"]} for l in loose_rows
    )
    indexed.sort(key=lambda item: item["path"])
    sha_index_doc = {
        "schema": SHA256_INDEX_SCHEMA,
        "algorithm": "sha256",
        "files": indexed,
        "totals": {
            "files": len(indexed),
            "bytes": sum(item["bytes"] for item in indexed),
        },
    }
    index_bytes = _write_json(out_dir / "sha256_index.json", sha_index_doc)
    sums_text = "".join(f"{item['sha256']}  {item['path']}\n" for item in indexed)
    sums_bytes = _write_text(out_dir / "SHA256SUMS", sums_text)

    lock_doc: dict[str, Any] = {
        "schema": LOCK_SCHEMA,
        "orchestrator": ORCHESTRATOR_ID,
        "build_id": cfg.build_id,
        "generated_utc": cfg.generated_utc,
        "manifest": {
            "path": "manifest.json",
            "bytes": manifest_bytes,
            "sha256": manifest_sha,
            "entries": len(entries),
            "packs": len(pack_rows),
            "loose": len(loose_rows),
        },
        "sha256_index": {
            "path": "sha256_index.json",
            "bytes": len(index_bytes),
            "sha256": _sha256_bytes(index_bytes),
        },
        "sha256sums": {
            "path": "SHA256SUMS",
            "bytes": len(sums_bytes),
            "sha256": _sha256_bytes(sums_bytes),
        },
        "fragments": lock_fragments,
        "packs": [
            {
                "id": p["id"],
                "path": p["path"],
                "kind": p["kind"],
                "priority": p["priority"],
                "bytes": p["bytes"],
                "sha256": p["sha256"],
                "entries": p["entries"],
                "stored_entries": p["stored_entries"],
                "zlib_entries": p["zlib_entries"],
            }
            for p in pack_rows
        ],
        "loose": loose_rows,
        "totals": {
            "entries_total": totals["entries_total"],
            "entries_packed": totals["entries_packed"],
            "entries_loose": totals["entries_loose"],
            "packs": totals["packs"],
            "pack_bytes": pack_bytes,
            "loose_bytes": loose_bytes,
            "total_bytes": total_bytes,
            "budget_bytes": cfg.budget_bytes,
            "headroom_bytes": headroom,
            "budget_compliant": budget_compliant,
        },
        "complete": complete,
        "gaps": {
            "missing_fragments": [m["id"] for m in gaps.get("missing_fragments", [])],
            "missing_payloads": {
                m["id"]: m["entries_missing"] for m in gaps.get("missing_payloads", [])
            },
            "omitted_empty_fragments": [m["id"] for m in gaps.get("omitted_empty_fragments", [])],
            "budget_overage_bytes": gaps["budget_overage_bytes"],
        },
    }
    _write_json(out_dir / "bundle_lock.json", lock_doc)

    # Deterministic artifacts (exclude bundle_report.json, which holds the
    # verification/determinism log and is excluded from rebuild comparison).
    deterministic_paths = sorted(
        {"manifest.json", "sha256_index.json", "SHA256SUMS", "budget_report.json",
         "budget_report.md", "bundle_lock.json"}
        | {p["path"] for p in pack_rows}
        | {l["path"] for l in loose_rows}
    )
    artifacts = [
        {
            "path": rel,
            "bytes": (out_dir / rel).stat().st_size,
            "sha256": _sha256_file(out_dir / rel),
        }
        for rel in deterministic_paths
    ]

    result = BuildResult(
        out_dir=out_dir,
        manifest_doc=manifest,
        manifest_sha256=manifest_sha,
        manifest_bytes=manifest_bytes,
        pack_rows=pack_rows,
        loose_rows=loose_rows,
        totals=totals,
        budget_compliant=budget_compliant,
        complete=complete,
        fragments_info=fragments_info,
        gaps=gaps,
        budget_report=budget_report,
        fragments_info_for_lock=lock_fragments,
        artifacts=artifacts,
    )

    if not verify_extra:
        result.verification = {
            "build_manifest": {"passed": True, "script": "tools/assets/build_manifest.py"},
            "manifest_validator": None,
            "dgpack_cli_verify": None,
            "cpp_probe": None,
        }
        return result

    verification_errors: list[str] = []

    # 1. Independent validator CLI with payload verification.
    validator_cmd = [
        sys.executable,
        str(cfg.validator_script),
        str(manifest_path),
        "--root",
        str(out_dir),
        "--verify-payloads",
    ]
    if cfg.no_jsonschema:
        validator_cmd.append("--no-jsonschema")
    v_rc, v_out, v_err = _run(validator_cmd, cwd=REPO_ROOT)
    validator_ok = v_rc == 0
    validator_detail = "passed" if validator_ok else _clip(v_err or v_out, 300)
    if not validator_ok:
        verification_errors.append(f"manifest validator failed: {validator_detail}")
    validator_result = {
        "passed": validator_ok,
        "detail": validator_detail,
        "command": "tools/ps4/validate_asset_manifest.py <manifest> --root <out> --verify-payloads",
    }

    # 2. Explicit tools/assets/dgpack.py verify CLI on every pack.
    cli_rows: list[dict[str, Any]] = []
    verify_docs: dict[str, dict[str, Any]] = {}
    cli_all_ok = True
    for row in pack_rows:
        pack_path = out_dir / row["path"]
        d_rc, d_out, d_err = _run(
            [sys.executable, str(cfg.dgpack_script), "verify", str(pack_path), "--json"],
            cwd=REPO_ROOT,
            timeout=600,
        )
        doc: dict[str, Any] | None = None
        if d_rc == 0:
            try:
                parsed = json.loads(d_out)
                if isinstance(parsed, dict):
                    doc = parsed
            except json.JSONDecodeError:
                doc = None
        summary = (doc or {}).get("summary", {}) if doc else {}
        summary_sha = summary.get("sha256")
        summary_size = summary.get("total_size")
        summary_count = summary.get("entry_count")
        sha_match = summary_sha == row["sha256"]
        size_match = summary_size == row["bytes"]
        count_match = summary_count == row["entries"]
        passed = d_rc == 0 and doc is not None and sha_match and size_match and count_match
        if not passed:
            cli_all_ok = False
            verification_errors.append(
                f"dgpack.py verify failed for pack {row['id']} (exit {d_rc}, sha_match={sha_match}, "
                f"size_match={size_match}, entry_count_match={count_match})"
            )
        cli_rows.append(
            {
                "id": row["id"],
                "path": row["path"],
                "exit_code": d_rc,
                "bytes": summary_size,
                "sha256": summary_sha,
                "entries": summary_count,
                "sha_match": sha_match,
                "size_match": size_match,
                "entry_count_match": count_match,
                "passed": passed,
            }
        )
        if doc is not None:
            verify_docs[row["id"]] = doc

    dgpack_cli_result = {
        "passed": cli_all_ok,
        "tool": "tools/assets/dgpack.py",
        "packs_verified": len(cli_rows),
        "packs": cli_rows,
    }

    # 3. C++ reader probe cross-check (all packs or --cpp-spot subset).
    cpp_result, cpp_errors = _run_cpp_probe(cfg, out_dir, pack_rows, verify_docs)
    verification_errors.extend(cpp_errors)

    result.verify_docs = verify_docs
    result.verification = {
        "build_manifest": {
            "passed": True,
            "script": "tools/assets/build_manifest.py",
            "verify_flag": True,
            "entries": build_summary.get("entries"),
            "packs": len(build_summary.get("packs", [])),
        },
        "manifest_validator": validator_result,
        "dgpack_cli_verify": dgpack_cli_result,
        "cpp_probe": cpp_result,
    }
    result.verification_errors = verification_errors
    return result


# ---------------------------------------------------------------------------
# Determinism check
# ---------------------------------------------------------------------------


def _check_determinism(
    cfg: BundleConfig,
    primary: BuildResult,
    staged_fragments: list[StagedFragment],
    fragments_info: list[dict[str, Any]],
    lock_fragments: list[dict[str, Any]],
    gaps_template: dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix="dg_bundle_determinism_") as td:
        second_dir = Path(td) / "bundle"
        second = _build_into(
            cfg,
            second_dir,
            staged_fragments,
            fragments_info,
            lock_fragments,
            gaps_template,
            verify_extra=False,
        )
        map1 = {a["path"]: a for a in primary.artifacts}
        map2 = {a["path"]: a for a in second.artifacts}
        all_paths = sorted(set(map1) | set(map2))
        mismatches: list[dict[str, Any]] = []
        for rel in all_paths:
            a1 = map1.get(rel)
            a2 = map2.get(rel)
            if a1 is None or a2 is None or a1["sha256"] != a2["sha256"] or a1["bytes"] != a2["bytes"]:
                mismatches.append(
                    {
                        "path": rel,
                        "first": None if a1 is None else a1["sha256"],
                        "second": None if a2 is None else a2["sha256"],
                    }
                )
        if mismatches:
            errors.append(
                f"determinism check failed: {len(mismatches)} artifact(s) differ between two runs"
            )
        artifacts = [
            {"path": rel, "bytes": map1[rel]["bytes"], "sha256": map1[rel]["sha256"]}
            for rel in all_paths
            if rel in map1
        ]
        doc = {
            "checked": True,
            "identical": len(mismatches) == 0,
            "compared_files": len(all_paths),
            "second_run": "temporary directory, same staged fragments/options",
            "artifacts": artifacts,
            "mismatches": mismatches,
        }
    return doc, errors


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="build_game_bundle.py",
        description=(
            "Build the full game asset bundle (manifest + dgpack packs + loose video + "
            "sha256 index + budget report) from the x01-x11 fragments."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument(
        "--out",
        default=str(REPO_ROOT / "build" / "assets" / "bundle"),
        metavar="DIR",
        help="output bundle directory (manifest.json, packs/, video/, reports)",
    )
    ap.add_argument("--build-id", default=DEFAULT_BUILD_ID, help="manifest build_id")
    ap.add_argument(
        "--generated-utc",
        default=None,
        help="manifest generated_utc (default: SOURCE_DATE_EPOCH or fixed "
             f"{DEFAULT_GENERATED_UTC} for reproducible builds)",
    )
    ap.add_argument(
        "--fragment-dir",
        default=str(REPO_ROOT),
        metavar="DIR",
        help="root holding the repo-layout analysis/** fragments",
    )
    ap.add_argument(
        "--fragment-overlay",
        action="append",
        default=[],
        metavar="DIR",
        help="repo-layout overlay checked before --fragment-dir (repeatable; for fragments "
             "not yet merged into main)",
    )
    ap.add_argument(
        "--fragment",
        action="append",
        default=[],
        metavar="ID=PATH",
        help="override a registry fragment (IDs x01..x11), repeatable",
    )
    ap.add_argument(
        "--extra-fragment",
        action="append",
        default=[],
        metavar="FILE",
        help="additional fragment JSON outside the x01-x11 registry (repeatable)",
    )
    ap.add_argument(
        "--payload-root",
        action="append",
        default=[],
        metavar="ID=DIR",
        help="override the payload source root for a registry fragment, repeatable",
    )
    ap.add_argument(
        "--cache-root",
        default=None,
        metavar="DIR",
        help="fleet cache root used to map declared C:/dgps4-cache source_roots "
             "(default: $DGPS4_CACHE_ROOT or C:/dgps4-cache on Windows, "
             "~/.cache/dgps4-cache elsewhere)",
    )
    ap.add_argument(
        "--video-variant",
        choices=("action", "uniform720"),
        default="action",
        help="x10 video fragment variant (uniform720 uses video_fragment_uniform720.json "
             "to stay under the 2.5 GiB budget)",
    )
    ap.add_argument(
        "--budget-bytes",
        type=int,
        default=BUDGET_BYTES,
        help="total bundle budget in bytes (pipeline ceiling 2.5 GiB = 2684354560)",
    )
    ap.add_argument(
        "--split-threshold",
        type=int,
        default=None,
        help="pass-through build_manifest.py --split-threshold",
    )
    ap.add_argument(
        "--allow-missing",
        action="store_true",
        help="build from available registry fragments and record missing fragments as gaps",
    )
    ap.add_argument(
        "--allow-missing-payloads",
        action="store_true",
        help="skip entries whose payload files are missing and record them as gaps",
    )
    ap.add_argument(
        "--allow-over-budget",
        action="store_true",
        help="build even when total bytes exceed --budget-bytes (report marks budget_compliant false)",
    )
    ap.add_argument(
        "--clean",
        action="store_true",
        help="remove an existing non-empty --out directory before building",
    )
    ap.add_argument(
        "--no-jsonschema",
        action="store_true",
        help="pass --no-jsonschema to build_manifest.py and the manifest validator",
    )
    ap.add_argument(
        "--no-cpp",
        action="store_true",
        help="skip the C++ dgpack reader probe cross-check",
    )
    ap.add_argument(
        "--cpp-probe",
        default=None,
        metavar="EXE",
        help="path to a prebuilt dgpack_probe executable",
    )
    ap.add_argument(
        "--cpp-build-dir",
        default=None,
        metavar="DIR",
        help="CMake build dir for dgpack_probe (default: build/dgpack-probe)",
    )
    ap.add_argument(
        "--cpp-spot",
        type=int,
        default=0,
        metavar="N",
        help="cross-check only N evenly spaced packs with the C++ probe (0 = all packs)",
    )
    ap.add_argument(
        "--check-determinism",
        action="store_true",
        help="rebuild into a temp directory and verify identical hashes for all deterministic artifacts",
    )
    ap.add_argument("--json", action="store_true", help="print a machine-readable summary")
    return ap


def _config_from_args(args: argparse.Namespace, parser: argparse.ArgumentParser) -> BundleConfig:
    def _unique_map(values: list[str], label: str, valid_ids: set[str] | None = None) -> dict[str, Path]:
        mapping: dict[str, Path] = {}
        for value in values:
            try:
                key, raw_path = _parse_kv(value)
            except argparse.ArgumentTypeError as exc:
                parser.error(f"{label}: {exc}")
            if valid_ids is not None and key not in valid_ids:
                parser.error(f"{label}: unknown fragment id {key!r} (expected one of {', '.join(REGISTRY_IDS)})")
            if key in mapping:
                parser.error(f"{label}: duplicate id {key!r}")
            path = Path(raw_path).expanduser()
            if not path.is_absolute():
                path = (Path.cwd() / path).resolve()
            mapping[key] = path
        return mapping

    if args.budget_bytes < 1:
        parser.error("--budget-bytes must be >= 1")
    if args.split_threshold is not None and not (1 <= args.split_threshold <= MAX_PACK_BYTES):
        parser.error(f"--split-threshold must be in [1, {MAX_PACK_BYTES}]")
    if args.cpp_spot < 0:
        parser.error("--cpp-spot must be >= 0")

    out_dir = Path(args.out).expanduser()
    if not out_dir.is_absolute():
        out_dir = (Path.cwd() / out_dir).resolve()
    fragment_dir = Path(args.fragment_dir).expanduser()
    if not fragment_dir.is_absolute():
        fragment_dir = (Path.cwd() / fragment_dir).resolve()
    overlays = []
    for raw in args.fragment_overlay:
        p = Path(raw).expanduser()
        overlays.append(p if p.is_absolute() else (Path.cwd() / p).resolve())
    fragment_overrides = _unique_map(args.fragment, "--fragment", set(REGISTRY_IDS))
    payload_roots = _unique_map(args.payload_root, "--payload-root", set(REGISTRY_IDS))
    extras = []
    for raw in args.extra_fragment:
        p = Path(raw).expanduser()
        extras.append(p if p.is_absolute() else (Path.cwd() / p).resolve())
    cache_root = (
        Path(args.cache_root).expanduser()
        if args.cache_root is not None
        else _default_cache_root()
    )
    if not cache_root.is_absolute():
        cache_root = (Path.cwd() / cache_root).resolve()
    cpp_probe = None
    if args.cpp_probe is not None:
        cpp_probe = Path(args.cpp_probe).expanduser()
        if not cpp_probe.is_absolute():
            cpp_probe = (Path.cwd() / cpp_probe).resolve()
    cpp_build_dir = None
    if args.cpp_build_dir is not None:
        cpp_build_dir = Path(args.cpp_build_dir).expanduser()
        if not cpp_build_dir.is_absolute():
            cpp_build_dir = (Path.cwd() / cpp_build_dir).resolve()

    return BundleConfig(
        out_dir=out_dir,
        build_id=args.build_id,
        generated_utc=_resolve_generated_utc(args.generated_utc),
        fragment_dir=fragment_dir,
        fragment_overlays=overlays,
        fragment_overrides=fragment_overrides,
        extra_fragments=extras,
        payload_roots=payload_roots,
        cache_root=cache_root.resolve(),
        video_variant=args.video_variant,
        budget_bytes=args.budget_bytes,
        split_threshold=args.split_threshold,
        allow_missing=args.allow_missing,
        allow_missing_payloads=args.allow_missing_payloads,
        allow_over_budget=args.allow_over_budget,
        clean=args.clean,
        no_jsonschema=args.no_jsonschema,
        no_cpp=args.no_cpp,
        cpp_probe=cpp_probe,
        cpp_build_dir=cpp_build_dir,
        cpp_spot=args.cpp_spot,
        check_determinism=args.check_determinism,
        build_manifest_script=BUILD_MANIFEST_SCRIPT,
        dgpack_script=DGPACK_SCRIPT,
        validator_script=VALIDATOR_SCRIPT,
    )


def run(config: BundleConfig) -> tuple[int, dict[str, Any]]:
    """Execute a bundle build; returns (exit_code, summary_dict)."""
    if config.clean and config.out_dir.exists():
        _check_output_dir_cleanable(config.out_dir)
        shutil.rmtree(config.out_dir)
    elif config.out_dir.exists() and any(config.out_dir.iterdir()):
        raise BundleError(
            f"output directory is not empty: {config.out_dir} (pass --clean to replace it)"
        )

    with tempfile.TemporaryDirectory(prefix="dg_bundle_fragments_") as staging_td:
        staging_dir = Path(staging_td)
        staged, fragments_info, lock_fragments, gaps_template = _resolve_fragment_inputs(
            config, staging_dir
        )
        result = _build_into(
            config,
            config.out_dir,
            staged,
            fragments_info,
            lock_fragments,
            gaps_template,
            verify_extra=True,
        )
        verification_errors = list(result.verification_errors)

        determinism_doc: dict[str, Any] = {
            "checked": False,
            "identical": None,
            "reason": "disabled (pass --check-determinism to rebuild and compare hashes)",
        }
        if config.check_determinism and not verification_errors:
            determinism_doc, det_errors = _check_determinism(
                config,
                result,
                staged,
                fragments_info,
                lock_fragments,
                gaps_template,
            )
            verification_errors.extend(det_errors)

    budget_compliant = result.budget_compliant
    if not budget_compliant and not config.allow_over_budget:
        verification_errors.append(
            f"bundle exceeds budget by {result.gaps.get('budget_overage_bytes', 0)} bytes "
            f"(total {result.totals['total_bytes']} > {config.budget_bytes})"
        )

    verification = dict(result.verification)
    verification["determinism"] = determinism_doc

    bundle_report: dict[str, Any] = {
        "schema": BUNDLE_REPORT_SCHEMA,
        "orchestrator": ORCHESTRATOR_ID,
        "build_id": config.build_id,
        "generated_utc": config.generated_utc,
        "complete": result.complete,
        "budget_compliant": budget_compliant,
        "manifest": {
            "path": "manifest.json",
            "bytes": result.manifest_bytes,
            "sha256": result.manifest_sha256,
            "entries": len(result.manifest_doc.get("entries", [])),
            "packs": len(result.pack_rows),
            "loose": len(result.loose_rows),
        },
        "packs": [
            {
                "id": p["id"],
                "path": p["path"],
                "kind": p["kind"],
                "priority": p["priority"],
                "bytes": p["bytes"],
                "sha256": p["sha256"],
                "entries": p["entries"],
                "stored_entries": p["stored_entries"],
                "zlib_entries": p["zlib_entries"],
                "within_2gib": p["within_2gib"],
            }
            for p in result.pack_rows
        ],
        "loose": result.loose_rows,
        "totals": result.totals,
        "fragments": result.fragments_info,
        "gaps": result.gaps,
        "verification": verification,
        "verification_passed": not verification_errors,
        "artifacts": result.artifacts,
    }
    _write_json(config.out_dir / "bundle_report.json", bundle_report)

    ok = not verification_errors
    summary = {
        "ok": ok,
        "out": str(config.out_dir),
        "build_id": config.build_id,
        "generated_utc": config.generated_utc,
        "complete": result.complete,
        "budget_compliant": budget_compliant,
        "budget_bytes": config.budget_bytes,
        "total_bytes": result.totals["total_bytes"],
        "pack_bytes": result.totals["pack_bytes"],
        "loose_bytes": result.totals["loose_bytes"],
        "headroom_bytes": result.totals["headroom_bytes"],
        "entries": result.totals["entries_total"],
        "packs": [
            {
                "id": p["id"],
                "bytes": p["bytes"],
                "entries": p["entries"],
                "sha256": p["sha256"],
            }
            for p in result.pack_rows
        ],
        "fragments": [
            {
                "id": f["id"],
                "present": f["present"],
                "entries_included": f["entries_included"],
                "entries_in_fragment": f["entries_in_fragment"],
            }
            for f in result.fragments_info
        ],
        "gaps": {
            "complete": result.complete,
            "missing_fragments": [m["id"] for m in result.gaps.get("missing_fragments", [])],
            "missing_payloads": {
                m["id"]: m["entries_missing"] for m in result.gaps.get("missing_payloads", [])
            },
            "budget_overage_bytes": result.gaps.get("budget_overage_bytes", 0),
        },
        "verification": {
            "manifest_validator": (verification.get("manifest_validator") or {}).get("passed"),
            "dgpack_cli_verify": (verification.get("dgpack_cli_verify") or {}).get("passed"),
            "cpp_probe": (verification.get("cpp_probe") or {}).get("status"),
            "determinism": determinism_doc.get("identical"),
            "errors": verification_errors,
        },
    }

    if config.allow_over_budget and not budget_compliant:
        print(
            f"WARNING: bundle is over budget by {result.gaps.get('budget_overage_bytes', 0)} bytes "
            "(allowed by --allow-over-budget; budget_compliant=false)",
            file=sys.stderr,
        )
    if not result.complete:
        print(
            "WARNING: partial bundle: " + ", ".join(
                [f"missing={','.join(m['id'] for m in result.gaps.get('missing_fragments', []))}"]
                + [
                    f"{m['id']}:{m['entries_missing']} missing payload(s)"
                    for m in result.gaps.get("missing_payloads", [])
                ]
            ),
            file=sys.stderr,
        )

    if not ok:
        for err in verification_errors[:40]:
            print(f"ERROR: {err}", file=sys.stderr)
    return (0 if ok else 1), summary


def _print_human(config: BundleConfig, summary: dict[str, Any]) -> None:
    packs = summary["packs"]
    print(f"BUNDLE {summary['out']} build_id={summary['build_id']} generated_utc={summary['generated_utc']}")
    present = sum(1 for f in summary["fragments"] if f["present"])
    print(
        f"  fragments: {present}/{len(FRAGMENT_REGISTRY)} registry present "
        f"(complete={'true' if summary['complete'] else 'false'})"
    )
    print(
        f"  payload: total={summary['total_bytes']} bytes "
        f"(packs={summary['pack_bytes']} + loose={summary['loose_bytes']}) "
        f"entries={summary['entries']} packs={len(packs)} "
        f"budget={summary['budget_bytes']} headroom={summary['headroom_bytes']} "
        f"compliant={'true' if summary['budget_compliant'] else 'false'}"
    )
    for pack in packs:
        print(
            f"  pack {pack['id']} entries={pack['entries']} bytes={pack['bytes']} "
            f"sha256={pack['sha256']}"
        )
    gaps = summary["gaps"]
    if summary["complete"]:
        print("  gaps: none")
    else:
        print(
            f"  gaps: missing_fragments={','.join(gaps['missing_fragments']) or '-'} "
            f"missing_payloads={gaps['missing_payloads'] or '-'} "
            f"budget_overage_bytes={gaps['budget_overage_bytes']}"
        )
    v = summary["verification"]
    print(
        f"  verify: manifest_validator={v['manifest_validator']} "
        f"dgpack_cli={v['dgpack_cli_verify']} cpp_probe={v['cpp_probe']} "
        f"determinism={v['determinism']}"
    )
    if v["errors"]:
        print(f"  errors: {len(v['errors'])}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    try:
        config = _config_from_args(args, parser)
        code, summary = run(config)
    except BundleError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        _print_human(config, summary)
    return code


if __name__ == "__main__":
    sys.exit(main())
