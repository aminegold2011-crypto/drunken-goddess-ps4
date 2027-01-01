#!/usr/bin/env python3
"""Golden corpus manifest loader / validator / writer (p14).

The corpus index lives at ``tools/parity/goldens/manifest.json``::

    {
      "schema": "dg-parity-golden-index",
      "version": 1,
      "entries": [
        {
          "id": "synthetic.boot_title_menu",
          "scenario": "boot_title_menu",
          "path": "synthetic/boot_title_menu.jsonl",
          "source": "synthetic",
          "provenance": "synthetic-unit-vector",
          "screens": ["boot", "title", "menu"],
          "sha256": "<sha256 of the .jsonl file bytes>",
          "bytes": 1234,
          "records": 20,
          "tolerance_profile": "exact",
          "gate": true,
          "replay": "replays/synthetic_boot_title_menu.replay.json"
        }
      ]
    }

Golden traces are either ``source: "original"`` (real captures of the shipping
game, e.g. p02, with ``header.original_exe_sha256`` pinned to the shipping
executable hash) or ``source: "synthetic"`` (clearly labelled harness unit
vectors; never presented as game evidence).  ``path`` and ``replay`` are
relative to the directory containing the manifest and may not escape it.
Every entry pins the exact file SHA-256, byte size and record count, so a
tampered or mislabelled golden fails loading.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from tools.parity import diff, schema

GOLDEN_INDEX_SCHEMA = schema.GOLDEN_INDEX_SCHEMA
GOLDEN_INDEX_VERSION = schema.GOLDEN_INDEX_VERSION

ENTRY_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
REPLAY_PATH_RE = re.compile(r"^[A-Za-z0-9_.-][A-Za-z0-9_./-]*\.replay\.json$")

TOP_LEVEL_REQUIRED = ("schema", "version", "entries")
TOP_LEVEL_OPTIONAL = ("description",)
ENTRY_REQUIRED = (
    "id",
    "scenario",
    "path",
    "source",
    "provenance",
    "screens",
    "sha256",
    "bytes",
    "records",
    "tolerance_profile",
    "gate",
)
ENTRY_OPTIONAL = (
    "replay",
    "tolerance",
    "capture",
    "description",
    "gate_reason",
    "added_by",
)


class GoldenError(ValueError):
    """Raised when the golden corpus manifest or an entry is invalid."""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _safe_rel_path(value: Any, field: str, errors: List[str]) -> Optional[str]:
    if not isinstance(value, str) or not schema.REL_PATH_RE.match(value):
        errors.append(f"{field}: invalid relative path {value!r}")
        return None
    if value.startswith("/") or "\\" in value or ":" in value:
        errors.append(f"{field}: path must be relative POSIX without ':'")
        return None
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        errors.append(f"{field}: path segments may not be empty, '.' or '..'")
        return None
    return value


def _resolve_under(base: Path, rel: str) -> Path:
    target = (base / rel).resolve()
    root = base.resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:  # pragma: no cover - guarded by rel validation
        raise GoldenError(f"path {rel!r} escapes manifest directory {base}") from exc
    return target


def empty_manifest(description: Optional[str] = None) -> Dict[str, Any]:
    manifest: Dict[str, Any] = {
        "schema": GOLDEN_INDEX_SCHEMA,
        "version": GOLDEN_INDEX_VERSION,
        "entries": [],
    }
    if description:
        manifest["description"] = description
    return manifest


def canonical_manifest_text(manifest: Dict[str, Any]) -> str:
    """Canonical deterministic manifest JSON (sorted keys, stable entry order)."""
    normalized = dict(manifest)
    entries = list(normalized.get("entries", []))
    entries.sort(key=lambda item: str(item.get("id", "")))
    normalized["entries"] = entries
    return (
        json.dumps(
            normalized,
            ensure_ascii=True,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    )


def write_manifest(path: Path, manifest: Dict[str, Any]) -> None:
    errors = validate_manifest_data(manifest, Path(path).parent)
    if errors:
        raise GoldenError("refusing to write invalid manifest: " + errors[0])
    Path(path).write_bytes(canonical_manifest_text(manifest).encode("utf-8"))


def parse_json_strict(text: str, origin: str) -> Any:
    def reject_constant(token: str) -> Any:
        raise ValueError(f"non-finite JSON number literal {token!r}")

    def no_dup(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"duplicate JSON key {key!r}")
            out[key] = value
        return out

    try:
        return json.loads(
            text, object_pairs_hook=no_dup, parse_constant=reject_constant
        )
    except Exception as exc:  # noqa: BLE001
        raise GoldenError(f"{origin}: invalid JSON: {exc}") from exc


def _validate_entry(
    entry: Any,
    index: int,
    base_dir: Path,
    *,
    verify_files: bool,
) -> List[str]:
    errors: List[str] = []
    prefix = f"entries[{index}]"
    if not isinstance(entry, dict):
        return [f"{prefix}: must be a JSON object"]
    entry_id = entry.get("id")
    if isinstance(entry_id, str):
        prefix = f"entry {entry_id!r}"
    for key in ENTRY_REQUIRED:
        if key not in entry:
            errors.append(f"{prefix}: missing required field '{key}'")
    for key in entry:
        if key not in ENTRY_REQUIRED and key not in ENTRY_OPTIONAL:
            errors.append(f"{prefix}: unknown field '{key}'")
    if not isinstance(entry_id, str) or not ENTRY_ID_RE.match(entry_id):
        errors.append(f"{prefix}: field 'id' must match {ENTRY_ID_RE.pattern}")
    scenario = entry.get("scenario")
    if not isinstance(scenario, str) or not schema.ID_RE.match(scenario):
        errors.append(f"{prefix}: field 'scenario' must match {schema.ID_RE.pattern}")
    source = entry.get("source")
    if source not in schema.GOLDEN_SOURCES:
        errors.append(
            f"{prefix}: field 'source' must be one of {list(schema.GOLDEN_SOURCES)}"
        )
    provenance = entry.get("provenance")
    if not isinstance(provenance, str) or not provenance.strip():
        errors.append(f"{prefix}: field 'provenance' must be a non-empty string")
    elif len(provenance) > 512:
        errors.append(f"{prefix}: field 'provenance' exceeds 512 characters")
    screens = entry.get("screens")
    if not isinstance(screens, list) or not screens:
        errors.append(f"{prefix}: field 'screens' must be a non-empty list")
    else:
        seen = set()
        for screen in screens:
            if screen not in schema.SCREENS:
                errors.append(f"{prefix}: unknown screen {screen!r} in 'screens'")
            elif screen in seen:
                errors.append(f"{prefix}: duplicate screen {screen!r} in 'screens'")
            seen.add(screen)
    sha = entry.get("sha256")
    if not isinstance(sha, str) or not schema.SHA256_RE.match(sha):
        errors.append(f"{prefix}: field 'sha256' must be 64 lowercase hex characters")
    if not _is_int(entry.get("bytes")) or entry.get("bytes", -1) < 0:
        errors.append(f"{prefix}: field 'bytes' must be a non-negative integer")
    if not _is_int(entry.get("records")) or entry.get("records", 0) < 1:
        errors.append(f"{prefix}: field 'records' must be a positive integer")
    profile = entry.get("tolerance_profile")
    if profile not in diff.PROFILES:
        errors.append(
            f"{prefix}: field 'tolerance_profile' must be one of {sorted(diff.PROFILES)}"
        )
    gate = entry.get("gate")
    if not isinstance(gate, bool):
        errors.append(f"{prefix}: field 'gate' must be a boolean")
    if gate is False:
        reason = entry.get("gate_reason")
        if not isinstance(reason, str) or not reason.strip():
            errors.append(
                f"{prefix}: 'gate_reason' is required when gate is false"
            )
    if "gate_reason" in entry:
        reason = entry["gate_reason"]
        if not isinstance(reason, str) or len(reason) > 500:
            errors.append(f"{prefix}: 'gate_reason' must be a string <= 500 characters")
    if "description" in entry:
        desc = entry["description"]
        if not isinstance(desc, str) or len(desc) > 2000:
            errors.append(f"{prefix}: 'description' must be a string <= 2000 characters")
    if "added_by" in entry:
        added = entry["added_by"]
        if not isinstance(added, str) or not added or len(added) > 128:
            errors.append(f"{prefix}: 'added_by' must be a non-empty string <= 128 chars")
    if "capture" in entry:
        capture = entry["capture"]
        if not isinstance(capture, dict) or len(capture) > 16:
            errors.append(f"{prefix}: 'capture' must be an object with <= 16 keys")
        else:
            for key, value in capture.items():
                if not isinstance(key, str) or not schema.DATA_KEY_RE.match(key):
                    errors.append(f"{prefix}: invalid capture key {key!r}")
                elif not isinstance(value, (str, int, float, bool)) or (
                    isinstance(value, float) and not schema._is_number(value)
                ):
                    errors.append(f"{prefix}: capture value for {key!r} must be scalar")
    if "tolerance" in entry:
        tolerance = entry["tolerance"]
        if not isinstance(tolerance, dict):
            errors.append(f"{prefix}: 'tolerance' must be an object")
        else:
            try:
                merged = dict(tolerance)
                tol_profile = merged.get("profile", profile)
                if tol_profile != profile:
                    errors.append(
                        f"{prefix}: tolerance.profile {tol_profile!r} conflicts with "
                        f"tolerance_profile {profile!r}"
                    )
                merged["profile"] = profile
                diff.policy_from_spec(merged)
            except diff.PolicyError as exc:
                errors.append(f"{prefix}: invalid tolerance: {exc}")
    replay = entry.get("replay")
    if replay is not None:
        if not isinstance(replay, str) or not REPLAY_PATH_RE.match(replay):
            errors.append(
                f"{prefix}: 'replay' must be a relative *.replay.json path"
            )
        elif any(part in ("", ".", "..") for part in replay.split("/")):
            errors.append(f"{prefix}: 'replay' path may not contain '.'/'..'/empty segments")
    path_rel = entry.get("path")
    if not isinstance(path_rel, str) or not path_rel.endswith(".jsonl"):
        errors.append(f"{prefix}: field 'path' must be a relative .jsonl path")
    elif _safe_rel_path(path_rel, f"{prefix}.path", errors) is not None:
        trace_path = _resolve_under(base_dir, path_rel)
        if not trace_path.is_file():
            if verify_files:
                errors.append(f"{prefix}: golden trace file missing: {path_rel}")
        elif verify_files and not errors:
            try:
                raw = trace_path.read_bytes()
            except OSError as exc:
                errors.append(f"{prefix}: cannot read {path_rel}: {exc}")
            else:
                actual_sha = hashlib.sha256(raw).hexdigest()
                if isinstance(sha, str) and actual_sha != sha:
                    errors.append(
                        f"{prefix}: sha256 mismatch for {path_rel}: manifest {sha} "
                        f"!= file {actual_sha}"
                    )
                if _is_int(entry.get("bytes")) and len(raw) != entry["bytes"]:
                    errors.append(
                        f"{prefix}: byte size mismatch for {path_rel}: manifest "
                        f"{entry['bytes']} != file {len(raw)}"
                    )
                try:
                    records = schema.parse_trace_text(
                        raw.decode("utf-8"), origin=str(trace_path)
                    )
                except (UnicodeDecodeError, schema.TraceError) as exc:
                    errors.append(f"{prefix}: invalid golden trace {path_rel}: {exc}")
                else:
                    if _is_int(entry.get("records")) and len(records) != entry["records"]:
                        errors.append(
                            f"{prefix}: record count mismatch for {path_rel}: manifest "
                            f"{entry['records']} != file {len(records)}"
                        )
                    header = records[0]
                    if header.get("scenario") != scenario:
                        errors.append(
                            f"{prefix}: header scenario {header.get('scenario')!r} != "
                            f"manifest scenario {scenario!r}"
                        )
                    if header.get("source") != source:
                        errors.append(
                            f"{prefix}: header source {header.get('source')!r} != "
                            f"manifest source {source!r}"
                        )
                    if header.get("provenance") != provenance:
                        errors.append(
                            f"{prefix}: header provenance {header.get('provenance')!r} != "
                            f"manifest provenance {provenance!r}"
                        )
                    if header.get("screens") != screens:
                        errors.append(
                            f"{prefix}: header screens {header.get('screens')!r} != "
                            f"manifest screens {screens!r}"
                        )
                    if source == "original":
                        if header.get("original_exe_sha256") != schema.SHIPPING_EXE_SHA256:
                            errors.append(
                                f"{prefix}: original golden header must pin the shipping "
                                "executable sha256"
                            )
    if replay is not None and isinstance(replay, str) and REPLAY_PATH_RE.match(replay) and not any(
        part in ("", ".", "..") for part in replay.split("/")
    ):
        replay_path = _resolve_under(base_dir, replay)
        if not replay_path.is_file() and verify_files:
            errors.append(f"{prefix}: replay spec file missing: {replay}")
    if gate is True and replay is None:
        # Synthetic entries without a replay spec are still legal if a caller
        # diffs an externally produced trace, but the built-in gate needs one.
        # We only require replay for gate entries with source 'original'.
        if source == "original":
            errors.append(
                f"{prefix}: gate=true original golden requires a 'replay' spec"
            )
    return errors


def validate_manifest_data(
    manifest: Any, base_dir: Path, *, verify_files: bool = True
) -> List[str]:
    errors: List[str] = []
    if not isinstance(manifest, dict):
        return ["manifest root must be a JSON object"]
    for key in TOP_LEVEL_REQUIRED:
        if key not in manifest:
            errors.append(f"manifest: missing required field '{key}'")
    for key in manifest:
        if key not in TOP_LEVEL_REQUIRED and key not in TOP_LEVEL_OPTIONAL:
            errors.append(f"manifest: unknown top-level field '{key}'")
    if manifest.get("schema") != GOLDEN_INDEX_SCHEMA:
        errors.append(
            f"manifest: schema must be {GOLDEN_INDEX_SCHEMA!r} (got {manifest.get('schema')!r})"
        )
    if manifest.get("version") != GOLDEN_INDEX_VERSION:
        errors.append(
            f"manifest: version must be {GOLDEN_INDEX_VERSION} (got {manifest.get('version')!r})"
        )
    if "description" in manifest and (
        not isinstance(manifest["description"], str)
        or len(manifest["description"]) > 2000
    ):
        errors.append("manifest: description must be a string <= 2000 characters")
    entries = manifest.get("entries")
    if not isinstance(entries, list):
        errors.append("manifest: 'entries' must be a list")
        return errors
    seen_ids = set()
    for index, entry in enumerate(entries):
        entry_errors = _validate_entry(
            entry, index, base_dir, verify_files=verify_files
        )
        errors.extend(entry_errors)
        if isinstance(entry, dict) and isinstance(entry.get("id"), str):
            entry_id = entry["id"]
            if entry_id in seen_ids:
                errors.append(f"entry {entry_id!r}: duplicate id")
            seen_ids.add(entry_id)
    return errors


def load_manifest(
    manifest_path: Path, *, verify_files: bool = True
) -> Dict[str, Any]:
    path = Path(manifest_path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise GoldenError(f"{path}: cannot read golden manifest: {exc}") from exc
    manifest = parse_json_strict(raw, str(path))
    errors = validate_manifest_data(manifest, path.parent, verify_files=verify_files)
    if errors:
        raise GoldenError(
            f"{path}: golden manifest invalid ({len(errors)} error(s)): " + "; ".join(errors)
        )
    return manifest


def validate_manifest(manifest_path: Path) -> List[str]:
    path = Path(manifest_path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"{path}: cannot read golden manifest: {exc}"]
    try:
        manifest = parse_json_strict(raw, str(path))
    except GoldenError as exc:
        return [str(exc)]
    return validate_manifest_data(manifest, path.parent, verify_files=True)


def find_entry(manifest: Dict[str, Any], entry_id: str) -> Optional[Dict[str, Any]]:
    for entry in manifest.get("entries", []):
        if entry.get("id") == entry_id:
            return entry
    return None


def policy_for_entry(entry: Dict[str, Any]) -> diff.TolerancePolicy:
    profile = entry.get("tolerance_profile", "exact")
    overrides = entry.get("tolerance")
    if overrides:
        merged = dict(overrides)
        merged["profile"] = profile
        return diff.policy_from_spec(merged)
    return diff.make_policy(profile)


def coverage(entries: Iterable[Dict[str, Any]]) -> Dict[str, Dict[str, List[str]]]:
    matrix: Dict[str, Dict[str, List[str]]] = {
        screen: {"all": [], "gate": []} for screen in schema.REQUIRED_COVERAGE_SCREENS
    }
    for entry in entries:
        for screen in entry.get("screens", []):
            if screen in matrix:
                matrix[screen]["all"].append(entry["id"])
                if entry.get("gate"):
                    matrix[screen]["gate"].append(entry["id"])
    for screen in matrix:
        matrix[screen]["all"].sort()
        matrix[screen]["gate"].sort()
    return matrix


def coverage_gaps(manifest: Dict[str, Any]) -> List[str]:
    matrix = coverage(manifest.get("entries", []))
    return [
        screen
        for screen in schema.REQUIRED_COVERAGE_SCREENS
        if not matrix[screen]["gate"]
    ]


def _load_header(trace_path: Path) -> Tuple[bytes, List[Dict[str, Any]]]:
    raw = trace_path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GoldenError(f"{trace_path}: not valid UTF-8: {exc}") from exc
    records = schema.parse_trace_text(text, origin=str(trace_path))
    return raw, records


def add_golden(
    manifest_path: Path,
    trace_path: Path,
    entry_id: str,
    *,
    replay: Optional[str] = None,
    gate: Optional[bool] = None,
    gate_reason: Optional[str] = None,
    tolerance_profile: Optional[str] = None,
    tolerance: Optional[Dict[str, Any]] = None,
    description: Optional[str] = None,
    added_by: Optional[str] = None,
    capture: Optional[Dict[str, Any]] = None,
    subdir: Optional[str] = None,
    replace: bool = False,
    write: bool = True,
) -> Dict[str, Any]:
    """Validate a trace, copy it into the corpus and update the manifest.

    Returns the new manifest entry.  Existing ids are rejected unless
    ``replace=True``.  The manifest is rewritten canonically when ``write`` is
    true (tests pass ``write=False`` to inspect the entry).
    """
    manifest_path = Path(manifest_path)
    base_dir = manifest_path.parent
    if manifest_path.is_file():
        manifest = load_manifest(manifest_path)
    else:
        manifest = empty_manifest()
        manifest["description"] = (
            "p14 golden parity corpus index: synthetic unit vectors (clearly "
            "labelled harness fixtures) plus original captures added via "
            "tools/parity/run_parity.py add-golden/import-p02."
        )
    if not ENTRY_ID_RE.match(entry_id):
        raise GoldenError(f"invalid entry id {entry_id!r} (pattern {ENTRY_ID_RE.pattern})")
    existing = find_entry(manifest, entry_id)
    if existing is not None and not replace:
        raise GoldenError(
            f"golden id {entry_id!r} already exists; pass replace=True / --replace"
        )
    source_path = Path(trace_path)
    raw, records = _load_header(source_path)
    header = records[0]
    source = header["source"]
    if source not in schema.GOLDEN_SOURCES:
        raise GoldenError(
            f"{source_path}: trace source {source!r} cannot be a golden; expected "
            f"one of {list(schema.GOLDEN_SOURCES)}"
        )
    if source == "original":
        if header.get("original_exe_sha256") != schema.SHIPPING_EXE_SHA256:
            raise GoldenError(
                f"{source_path}: original trace must pin shipping exe sha256"
            )
    chosen_subdir = subdir or ("p02" if source == "original" else "synthetic")
    if not re.match(r"^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$", chosen_subdir):
        raise GoldenError(f"invalid subdir {chosen_subdir!r}")
    rel_path = f"{chosen_subdir}/{entry_id}.jsonl"
    dest = _resolve_under(base_dir, rel_path)
    if dest.exists():
        if dest.read_bytes() != raw and not replace:
            raise GoldenError(
                f"destination {rel_path} exists with different bytes; pass replace=True"
            )
    if gate is None:
        if source == "original":
            gate = False
            if not gate_reason:
                gate_reason = (
                    "original reference golden loaded; port parity replay wiring "
                    "pending (set gate=true with a replay spec once port matches)"
                )
        else:
            gate = True
    if gate is False and not (gate_reason and gate_reason.strip()):
        raise GoldenError("gate=false requires a non-empty gate_reason")
    if source == "original" and gate and not replay:
        raise GoldenError("gate=true original golden requires a replay spec")
    profile = tolerance_profile or "exact"
    tol_obj = tolerance
    if tol_obj is not None and "profile" in tol_obj and tol_obj["profile"] != profile:
        raise GoldenError("tolerance.profile conflicts with tolerance_profile")
    replay_rel = replay
    if replay_rel is not None:
        replay_rel = replay_rel.replace("\\", "/")
        if not REPLAY_PATH_RE.match(replay_rel) or any(
            part in ("", ".", "..") for part in replay_rel.split("/")
        ):
            raise GoldenError(f"invalid replay path {replay!r}")
        if not _resolve_under(base_dir, replay_rel).is_file():
            raise GoldenError(f"replay spec not found: {replay_rel}")
    sha = hashlib.sha256(raw).hexdigest()
    entry: Dict[str, Any] = {
        "id": entry_id,
        "scenario": header["scenario"],
        "path": rel_path,
        "source": source,
        "provenance": header["provenance"],
        "screens": list(header["screens"]),
        "sha256": sha,
        "bytes": len(raw),
        "records": len(records),
        "tolerance_profile": profile,
        "gate": bool(gate),
    }
    if replay_rel is not None:
        entry["replay"] = replay_rel
    if tol_obj is not None:
        entry["tolerance"] = tol_obj
    if gate_reason:
        entry["gate_reason"] = gate_reason
    if description:
        entry["description"] = description
    if added_by:
        entry["added_by"] = added_by
    if capture:
        entry["capture"] = capture
    # Validate the entry shape before touching files.
    probe = {
        "schema": GOLDEN_INDEX_SCHEMA,
        "version": GOLDEN_INDEX_VERSION,
        "entries": [entry],
    }
    # Validate everything except file existence at destination (not written yet).
    temp_errors = []
    if profile not in diff.PROFILES:
        raise GoldenError(f"unknown tolerance profile {profile!r}")
    try:
        if tol_obj is not None:
            merged = dict(tol_obj)
            merged["profile"] = profile
            diff.policy_from_spec(merged)
    except diff.PolicyError as exc:
        raise GoldenError(f"invalid tolerance: {exc}") from exc
    del probe, temp_errors
    existed_before = dest.exists()
    new_entries = [e for e in manifest["entries"] if e.get("id") != entry_id]
    new_entries.append(entry)
    new_entries.sort(key=lambda item: item["id"])
    updated = dict(manifest)
    updated["entries"] = new_entries
    if write:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        errors = validate_manifest_data(updated, base_dir, verify_files=True)
        if errors:
            # Roll back the copied file if it was newly created by this call.
            if not existed_before and dest.exists():
                dest.unlink()
            raise GoldenError(
                "updated manifest failed validation: " + "; ".join(errors)
            )
        manifest_path.write_bytes(canonical_manifest_text(updated).encode("utf-8"))
    else:
        errors = validate_manifest_data(updated, base_dir, verify_files=False)
        if errors:
            raise GoldenError(
                "updated manifest failed validation: " + "; ".join(errors)
            )
    manifest["entries"] = new_entries
    return entry


def remove_golden(
    manifest_path: Path, entry_id: str, *, delete_file: bool = False
) -> Dict[str, Any]:
    manifest_path = Path(manifest_path)
    manifest = load_manifest(manifest_path)
    entry = find_entry(manifest, entry_id)
    if entry is None:
        raise GoldenError(f"golden id {entry_id!r} not found")
    manifest["entries"] = [e for e in manifest["entries"] if e["id"] != entry_id]
    target = _resolve_under(manifest_path.parent, entry["path"])
    if delete_file and target.is_file():
        target.unlink()
    manifest_path.write_bytes(canonical_manifest_text(manifest).encode("utf-8"))
    return entry
