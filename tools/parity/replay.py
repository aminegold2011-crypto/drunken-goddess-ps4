#!/usr/bin/env python3
"""Host input replay runner and dg-parity-trace-v1 trace utility.

Runs the deterministic host runtime (``dg_runtime``) with scripted keyboard or
DualShock 4 inputs and emits a versioned JSONL trace plus SHA-256 sidecar and
run manifest.  Pure standard library so it works in host CI without building
extra Python dependencies.

Commands:
  replay.py run --scenario <name|script> --out-dir <dir>
  replay.py validate <trace.jsonl> [<more.jsonl> ...] [--json]
  replay.py check <run-dir|manifest.json|samples-dir> [--json]
  replay.py check <expected.jsonl> <actual.jsonl>
  replay.py hash <file>
  replay.py list
  replay.py emit-samples [--out-dir tests/parity/samples] [--check]

The trace schema and invariants are documented in docs/parity/trace_schema.md
and enforced by tools/parity/trace_contract.py (mirrored by
schemas/parity/dg-parity-trace-v1.schema.json).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = Path(__file__).resolve().parent
SCENARIOS_PATH = TOOLS_DIR / "scenarios.json"
SAMPLES_DIR = REPO_ROOT / "tests" / "parity" / "samples"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import trace_contract  # noqa: E402

TraceValidationError = trace_contract.TraceValidationError
SCHEMA_ID = trace_contract.SCHEMA_ID
RUN_CONTRACT = "dg-parity-trace-run"
SCENARIO_CONTRACT = "dg-parity-scenarios"
SAMPLES_CONTRACT = "dg-parity-samples"
TRACE_FILE = "trace.jsonl"
SIDECAR_FILE = "trace.sha256"
MANIFEST_FILE = "manifest.json"
SCENARIO_NAME_RE = trace_contract.SCENARIO_RE


class ReplayError(RuntimeError):
    """User-facing replay runner error."""


# ---------------------------------------------------------------------------
# Deterministic helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_json(obj: Any, *, indent: Optional[int] = None) -> str:
    if indent is None:
        return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False)
    return json.dumps(obj, sort_keys=True, indent=indent, ensure_ascii=False) + "\n"


def _write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _sidecar_line(digest: str, filename: str) -> str:
    return f"{digest}  {filename}\n"


def _is_u64(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and \
        0 <= value <= trace_contract.U64_MAX


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _split_trace_records(text: str) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in text[:-1].split("\n")]


# ---------------------------------------------------------------------------
# Runtime discovery / scenario loading
# ---------------------------------------------------------------------------


def _check_runtime_path(path: Path) -> Path:
    candidate = path
    if candidate.suffix == "" and os.name == "nt":
        with_exe = candidate.with_suffix(".exe")
        if with_exe.is_file():
            candidate = with_exe
    if not candidate.is_file():
        raise ReplayError(f"dg_runtime binary not found: {path}")
    return candidate.resolve()


def find_runtime(explicit: Optional[str] = None) -> Path:
    """Locate dg_runtime via --dg-runtime, DG_RUNTIME, build dirs or PATH."""
    if explicit:
        return _check_runtime_path(Path(explicit))
    env_value = os.environ.get("DG_RUNTIME")
    if env_value:
        return _check_runtime_path(Path(env_value))
    names = ("dg_runtime.exe", "dg_runtime") if os.name == "nt" else \
        ("dg_runtime", "dg_runtime.exe")
    candidates: List[Path] = []
    build_dirs = [
        REPO_ROOT / "build" / "host" / "bin",
        REPO_ROOT / "build" / "host" / "bin" / "Release",
        REPO_ROOT / "build" / "host" / "bin" / "Debug",
        REPO_ROOT / "build" / "Release" / "bin",
        REPO_ROOT / "build-host" / "bin",
        REPO_ROOT / "build-host" / "bin" / "Release",
        REPO_ROOT / "build" / "bin",
        REPO_ROOT.parent / "build-host" / "bin",
        REPO_ROOT.parent / "build-host" / "bin" / "Release",
        REPO_ROOT.parent / "build" / "host" / "bin",
    ]
    for directory in build_dirs:
        for name in names:
            candidates.append(directory / name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    for name in ("dg_runtime", "dg_runtime.exe"):
        found = shutil.which(name)
        if found:
            return Path(found).resolve()
    raise ReplayError(
        "cannot locate dg_runtime; build the host target or pass "
        "--dg-runtime / set DG_RUNTIME")


def _resolve_data_root(explicit: Optional[str]) -> Path:
    path = Path(explicit).resolve() if explicit else REPO_ROOT
    if not path.is_dir():
        raise ReplayError(f"data root is not a directory: {path}")
    return path


def _relative_to_repo(path: Optional[Path]) -> Optional[str]:
    if path is None:
        return None
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.name


def load_scenarios(path: Path = SCENARIOS_PATH) -> List[Dict[str, Any]]:
    """Load and strictly validate tools/parity/scenarios.json."""
    try:
        doc = json.loads(_read_text(path))
    except FileNotFoundError as exc:
        raise ReplayError(f"scenario manifest not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ReplayError(f"invalid scenario manifest JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise ReplayError("scenario manifest must be a JSON object")
    if doc.get("contract") != SCENARIO_CONTRACT or doc.get("version") != 1:
        raise ReplayError(
            f"scenario manifest must be contract={SCENARIO_CONTRACT!r} version=1")
    raw_scenarios = doc.get("scenarios")
    if not isinstance(raw_scenarios, list) or not raw_scenarios:
        raise ReplayError("scenario manifest needs a non-empty scenarios list")
    scenarios: List[Dict[str, Any]] = []
    seen = set()
    for index, raw in enumerate(raw_scenarios):
        label = f"scenarios[{index}]"
        if not isinstance(raw, dict):
            raise ReplayError(f"{label} must be an object")
        allowed = {
            "name", "description", "script", "ticks", "flags", "seed",
            "rng_probe", "width", "height", "backend", "fixed_dt",
        }
        extra = sorted(set(raw) - allowed)
        if extra:
            raise ReplayError(f"{label} has unknown keys: {extra}")
        name = raw.get("name")
        if not isinstance(name, str) or SCENARIO_NAME_RE.match(name) is None:
            raise ReplayError(f"{label}.name must match [A-Za-z0-9._-]{{1,64}}")
        if name in seen:
            raise ReplayError(f"duplicate scenario name: {name}")
        seen.add(name)
        description = raw.get("description")
        if not isinstance(description, str) or not description:
            raise ReplayError(f"{label}.description must be a non-empty string")
        script_raw = raw.get("script")
        script_path: Optional[Path] = None
        script_rel: Optional[str] = None
        if script_raw is not None:
            if not isinstance(script_raw, str) or not script_raw:
                raise ReplayError(f"{label}.script must be a non-empty string or null")
            rel = Path(script_raw)
            if rel.is_absolute() or ".." in rel.parts:
                raise ReplayError(f"{label}.script must be a relative path under tools/parity")
            script_path = (TOOLS_DIR / rel).resolve()
            if not script_path.is_file():
                raise ReplayError(f"{label}.script not found: {script_raw}")
            script_rel = _relative_to_repo(script_path)
        ticks = raw.get("ticks")
        if not _is_int(ticks) or not (1 <= ticks <= 100_000_000):
            raise ReplayError(f"{label}.ticks must be an integer in 1..100000000")
        seed = raw.get("seed", 0)
        if not _is_u64(seed):
            raise ReplayError(f"{label}.seed must be an unsigned 64-bit integer")
        rng_probe = raw.get("rng_probe", 0)
        if not _is_int(rng_probe) or not (0 <= rng_probe <= 100_000):
            raise ReplayError(f"{label}.rng_probe must be an integer in 0..100000")
        width = raw.get("width", 160)
        height = raw.get("height", 90)
        if not _is_int(width) or not (1 <= width <= 16384):
            raise ReplayError(f"{label}.width must be an integer in 1..16384")
        if not _is_int(height) or not (1 <= height <= 16384):
            raise ReplayError(f"{label}.height must be an integer in 1..16384")
        backend = raw.get("backend", "software")
        if backend not in ("software", "null"):
            raise ReplayError(f"{label}.backend must be software or null")
        fixed_dt = raw.get("fixed_dt")
        if fixed_dt is not None and (
                isinstance(fixed_dt, bool) or not isinstance(fixed_dt, (int, float))
                or not (0.0 < float(fixed_dt) <= 1.0)):
            raise ReplayError(f"{label}.fixed_dt must be null or a number in (0, 1]")
        flags = raw.get("flags", [])
        if not isinstance(flags, list) or not all(
                isinstance(item, str) and item for item in flags):
            raise ReplayError(f"{label}.flags must be a list of non-empty strings")
        scenarios.append({
            "name": name,
            "description": description,
            "script_path": script_path,
            "script_rel": script_rel,
            "ticks": ticks,
            "flags": list(flags),
            "seed": seed,
            "rng_probe": rng_probe,
            "width": width,
            "height": height,
            "backend": backend,
            "fixed_dt": float(fixed_dt) if fixed_dt is not None else None,
        })
    return scenarios


def _sanitize_label(text: str) -> str:
    cleaned = "".join(
        ch if (ch.isalnum() or ch in "._-") else "_" for ch in text)
    cleaned = cleaned[:64]
    return cleaned or "adhoc"


def _resolve_run_config(
    scenario_spec: str,
    *,
    ticks: Optional[int] = None,
    seed: Optional[int] = None,
    rng_probe: Optional[int] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    fixed_dt: Optional[float] = None,
    extra_flags: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    scenarios = load_scenarios()
    by_name = {item["name"]: item for item in scenarios}
    if scenario_spec in by_name:
        config = dict(by_name[scenario_spec])
        config["flags"] = list(config["flags"])
    else:
        script_path = Path(scenario_spec).resolve()
        if not script_path.is_file():
            raise ReplayError(
                f"unknown scenario {scenario_spec!r}; expected one of "
                f"{sorted(by_name)} or a path to an input script")
        name = _sanitize_label(script_path.stem)
        config = {
            "name": name,
            "description": f"ad-hoc input script {script_path.name}",
            "script_path": script_path,
            "script_rel": _relative_to_repo(script_path),
            "ticks": 120,
            "flags": [],
            "seed": 0,
            "rng_probe": 0,
            "width": 160,
            "height": 90,
            "backend": "software",
            "fixed_dt": None,
        }
    if ticks is not None:
        if not (1 <= ticks <= 100_000_000):
            raise ReplayError("--ticks must be in 1..100000000")
        config["ticks"] = ticks
    if seed is not None:
        if not (0 <= seed <= trace_contract.U64_MAX):
            raise ReplayError("--seed must be an unsigned 64-bit integer")
        config["seed"] = seed
    if rng_probe is not None:
        if not (0 <= rng_probe <= 100_000):
            raise ReplayError("--rng-probe must be in 0..100000")
        config["rng_probe"] = rng_probe
    if width is not None:
        if not (1 <= width <= 16384):
            raise ReplayError("--width must be in 1..16384")
        config["width"] = width
    if height is not None:
        if not (1 <= height <= 16384):
            raise ReplayError("--height must be in 1..16384")
        config["height"] = height
    if fixed_dt is not None:
        if not (0.0 < fixed_dt <= 1.0):
            raise ReplayError("--fixed-dt must be in (0, 1]")
        config["fixed_dt"] = float(fixed_dt)
    if extra_flags:
        for flag in extra_flags:
            if not isinstance(flag, str) or not flag:
                raise ReplayError("--flag values must be non-empty strings")
            config["flags"].append(flag)
    return config


def _runtime_command(
    runtime: Path,
    data_root: Path,
    trace_path: Path,
    config: Dict[str, Any],
) -> List[str]:
    cmd = [
        str(runtime),
        "--data-root", str(data_root),
        "--no-telemetry",
        "--jsonl-trace", str(trace_path),
        "--scenario", str(config["name"]),
        "--seed", str(config["seed"]),
        "--rng-probe", str(config["rng_probe"]),
        "--ticks", str(config["ticks"]),
        "--width", str(config["width"]),
        "--height", str(config["height"]),
        "--backend", str(config["backend"]),
    ]
    if config.get("fixed_dt") is not None:
        cmd += ["--fixed-dt", format(config["fixed_dt"], ".17g")]
    for flag in config["flags"]:
        cmd.append(str(flag))
    if config.get("script_path") is not None:
        cmd += ["--script", str(config["script_path"])]
    return cmd


def _execute_runtime(cmd: Sequence[str], timeout: float) -> str:
    try:
        proc = subprocess.run(
            list(cmd),
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ReplayError(f"failed to launch dg_runtime: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise ReplayError(
            f"dg_runtime timed out after {timeout:g}s") from exc
    if proc.returncode != 0:
        detail = (proc.stdout + proc.stderr).strip()
        raise ReplayError(
            f"dg_runtime exited {proc.returncode}: {detail or '(no output)'}")
    return proc.stdout


# ---------------------------------------------------------------------------
# Run replay and emit trace + sidecar + manifest
# ---------------------------------------------------------------------------


def run_replay(
    scenario_spec: str,
    out_dir: Path,
    *,
    runtime_path: Optional[str] = None,
    data_root: Optional[str] = None,
    ticks: Optional[int] = None,
    seed: Optional[int] = None,
    rng_probe: Optional[int] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    fixed_dt: Optional[float] = None,
    extra_flags: Optional[Sequence[str]] = None,
    timeout: float = 120.0,
) -> Dict[str, Any]:
    """Run one deterministic replay and write trace.jsonl/trace.sha256/manifest.json."""
    runtime = find_runtime(runtime_path)
    root = _resolve_data_root(data_root)
    config = _resolve_run_config(
        scenario_spec,
        ticks=ticks,
        seed=seed,
        rng_probe=rng_probe,
        width=width,
        height=height,
        fixed_dt=fixed_dt,
        extra_flags=extra_flags,
    )
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".parity-run-", dir=str(out)) as tmp:
        tmp_dir = Path(tmp)
        tmp_trace = tmp_dir / TRACE_FILE
        cmd = _runtime_command(runtime, root, tmp_trace, config)
        _execute_runtime(cmd, timeout)
        if not tmp_trace.is_file():
            raise ReplayError("dg_runtime exited 0 but did not write the JSONL trace")
        trace_bytes = tmp_trace.read_bytes()
    try:
        trace_text = trace_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ReplayError(f"emitted trace is not UTF-8: {exc}") from exc
    try:
        info = trace_contract.validate_trace_text(trace_text)
    except TraceValidationError as exc:
        raise ReplayError(f"emitted trace failed validation: {exc}") from exc
    records = _split_trace_records(trace_text)
    header = records[0]
    summary = records[-1]
    digest = sha256_bytes(trace_bytes)

    runtime_options: Dict[str, Any] = {
        "ticks": config["ticks"],
        "seed": config["seed"],
        "rng_probe": config["rng_probe"],
        "width": config["width"],
        "height": config["height"],
        "backend": config["backend"],
        "fixed_dt": config.get("fixed_dt"),
        "flags": list(config["flags"]),
        "script": config.get("script_rel"),
    }
    manifest: Dict[str, Any] = {
        "contract": RUN_CONTRACT,
        "version": 1,
        "schema": header["schema"],
        "producer": header["producer"],
        "scenario": header["scenario"],
        "description": config["description"],
        "source": header["source"],
        "synthetic": header["synthetic"],
        "script": config.get("script_rel"),
        "script_sha256": header["input_script_sha256"],
        "input_script_frames": header["input_script_frames"],
        "ticks_requested": header["ticks_requested"],
        "ticks_run": summary["ticks_run"],
        "width": header["width"],
        "height": header["height"],
        "backend": header["backend"],
        "seed": header["seed"],
        "rng_probe": summary["rng_draws"],
        "trace_file": TRACE_FILE,
        "sha256_file": SIDECAR_FILE,
        "trace_sha256": digest,
        "trace_bytes": len(trace_bytes),
        "records": len(records),
        "final_state": summary["final_state"],
        "final_stack": summary["final_stack"],
        "score": summary["score"],
        "record_counts": summary["record_counts"],
        "hashes": summary["hashes"],
        "runtime_options": runtime_options,
    }
    sidecar = _sidecar_line(digest, TRACE_FILE).encode("ascii")
    manifest_bytes = _canonical_json(manifest, indent=2).encode("utf-8")
    _write_bytes(out / TRACE_FILE, trace_bytes)
    _write_bytes(out / SIDECAR_FILE, sidecar)
    _write_bytes(out / MANIFEST_FILE, manifest_bytes)
    result = dict(manifest)
    result["out_dir"] = str(out)
    result["validation"] = info
    return result


# ---------------------------------------------------------------------------
# Validation / integrity checks
# ---------------------------------------------------------------------------


def _safe_relative(name: Any, label: str) -> Path:
    if not isinstance(name, str) or not name:
        raise ReplayError(f"{label} must be a non-empty relative path")
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or ":" in name:
        raise ReplayError(f"{label} must be a safe relative path: {name!r}")
    return path


def _verify_sidecar(path: Path, expected_sha: str, trace_filename: str) -> None:
    if not path.is_file():
        raise ReplayError(f"missing SHA-256 sidecar: {path}")
    expected = _sidecar_line(expected_sha, trace_filename)
    actual = _read_text(path)
    if actual != expected:
        raise ReplayError(
            f"SHA-256 sidecar mismatch in {path}: expected {expected!r}, "
            f"got {actual!r}")


def _compare_field(obj: Dict[str, Any], key: str, expected: Any,
                   label: str, *, optional: bool = False) -> None:
    if optional and key not in obj:
        return
    if key not in obj:
        raise ReplayError(f"{label} missing field {key!r}")
    if obj[key] != expected:
        raise ReplayError(
            f"{label} field {key!r} mismatch: manifest={obj[key]!r} "
            f"trace={expected!r}")


def check_run_manifest(manifest_path: Path) -> Dict[str, Any]:
    path = Path(manifest_path)
    if path.is_dir():
        path = path / MANIFEST_FILE
    try:
        manifest = json.loads(_read_text(path))
    except FileNotFoundError as exc:
        raise ReplayError(f"manifest not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ReplayError(f"invalid manifest JSON {path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ReplayError("run manifest must be a JSON object")
    if manifest.get("contract") == SAMPLES_CONTRACT:
        return check_samples_manifest(path)
    if manifest.get("contract") != RUN_CONTRACT or manifest.get("version") != 1:
        raise ReplayError(
            f"unsupported manifest contract: {manifest.get('contract')!r} "
            f"version {manifest.get('version')!r}")
    base = path.parent
    trace_rel = _safe_relative(manifest.get("trace_file"), "trace_file")
    trace_path = base / trace_rel
    if not trace_path.is_file():
        raise ReplayError(f"trace file missing: {trace_path}")
    trace_bytes = trace_path.read_bytes()
    digest = sha256_bytes(trace_bytes)
    if digest != manifest.get("trace_sha256"):
        raise ReplayError(
            f"trace SHA-256 mismatch: manifest={manifest.get('trace_sha256')!r} "
            f"actual={digest!r}")
    if manifest.get("trace_bytes") != len(trace_bytes):
        raise ReplayError(
            f"trace byte count mismatch: manifest={manifest.get('trace_bytes')!r} "
            f"actual={len(trace_bytes)}")
    sidecar_name = manifest.get("sha256_file")
    if sidecar_name is not None:
        sidecar_rel = _safe_relative(sidecar_name, "sha256_file")
        _verify_sidecar(base / sidecar_rel, digest, trace_path.name)
    try:
        text = trace_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ReplayError(f"trace is not valid UTF-8: {exc}") from exc
    try:
        info = trace_contract.validate_trace_text(text)
    except TraceValidationError as exc:
        raise ReplayError(f"trace failed validation: {exc}") from exc
    records = _split_trace_records(text)
    header = records[0]
    summary = records[-1]
    checks = [
        ("records", len(records)),
        ("scenario", header["scenario"]),
        ("source", header["source"]),
        ("synthetic", header["synthetic"]),
        ("seed", header["seed"]),
        ("width", header["width"]),
        ("height", header["height"]),
        ("backend", header["backend"]),
        ("ticks_requested", header["ticks_requested"]),
        ("ticks_run", summary["ticks_run"]),
        ("final_state", summary["final_state"]),
        ("final_stack", summary["final_stack"]),
        ("score", summary["score"]),
        ("record_counts", summary["record_counts"]),
        ("rng_probe", summary["rng_draws"]),
        ("script_sha256", header["input_script_sha256"]),
        ("input_script_frames", header["input_script_frames"]),
        ("hashes", summary["hashes"]),
    ]
    for key, expected in checks:
        _compare_field(manifest, key, expected, "manifest")
    return {
        "ok": True,
        "kind": "run",
        "manifest": str(path),
        "scenario": header["scenario"],
        "trace_sha256": digest,
        "records": len(records),
        "ticks_run": summary["ticks_run"],
        "final_state": summary["final_state"],
        "validation": info,
    }


def check_samples_manifest(manifest_path: Path) -> Dict[str, Any]:
    path = Path(manifest_path)
    if path.is_dir():
        path = path / MANIFEST_FILE
    try:
        manifest = json.loads(_read_text(path))
    except FileNotFoundError as exc:
        raise ReplayError(f"samples manifest not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ReplayError(f"invalid samples manifest JSON {path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ReplayError("samples manifest must be a JSON object")
    if manifest.get("contract") != SAMPLES_CONTRACT or manifest.get("version") != 1:
        raise ReplayError(
            f"samples manifest must be contract={SAMPLES_CONTRACT!r} version=1")
    if manifest.get("schema") != SCHEMA_ID:
        raise ReplayError(f"samples manifest schema must be {SCHEMA_ID!r}")
    samples = manifest.get("samples")
    if not isinstance(samples, list) or not samples:
        raise ReplayError("samples manifest needs a non-empty samples list")
    base = path.parent
    seen = set()
    results = []
    for index, sample in enumerate(samples):
        label = f"samples[{index}]"
        if not isinstance(sample, dict):
            raise ReplayError(f"{label} must be an object")
        trace_rel = _safe_relative(sample.get("trace_file"), f"{label}.trace_file")
        trace_name = sample["trace_file"]
        if "/" in trace_name or trace_name in seen:
            raise ReplayError(f"{label}.trace_file must be a unique file name")
        seen.add(trace_name)
        trace_path = base / trace_rel
        if not trace_path.is_file():
            raise ReplayError(f"{label} trace missing: {trace_path}")
        trace_bytes = trace_path.read_bytes()
        digest = sha256_bytes(trace_bytes)
        if digest != sample.get("trace_sha256"):
            raise ReplayError(
                f"{label} trace SHA-256 mismatch: manifest="
                f"{sample.get('trace_sha256')!r} actual={digest!r}")
        if sample.get("trace_bytes") != len(trace_bytes):
            raise ReplayError(
                f"{label} trace bytes mismatch: manifest="
                f"{sample.get('trace_bytes')!r} actual={len(trace_bytes)}")
        sidecar_name = sample.get("sha256_file")
        if sidecar_name is not None:
            sidecar_rel = _safe_relative(sidecar_name, f"{label}.sha256_file")
            _verify_sidecar(base / sidecar_rel, digest, trace_path.name)
        try:
            text = trace_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ReplayError(f"{label} trace is not valid UTF-8: {exc}") from exc
        try:
            info = trace_contract.validate_trace_text(text)
        except TraceValidationError as exc:
            raise ReplayError(f"{label} trace failed validation: {exc}") from exc
        records = _split_trace_records(text)
        header = records[0]
        summary = records[-1]
        checks = [
            ("records", len(records)),
            ("scenario", header["scenario"]),
            ("source", header["source"]),
            ("synthetic", header["synthetic"]),
            ("seed", header["seed"]),
            ("width", header["width"]),
            ("height", header["height"]),
            ("backend", header["backend"]),
            ("ticks_requested", header["ticks_requested"]),
            ("ticks_run", summary["ticks_run"]),
            ("final_state", summary["final_state"]),
            ("final_stack", summary["final_stack"]),
            ("score", summary["score"]),
            ("record_counts", summary["record_counts"]),
            ("rng_probe", summary["rng_draws"]),
            ("script_sha256", header["input_script_sha256"]),
            ("input_script_frames", header["input_script_frames"]),
        ]
        for key, expected in checks:
            _compare_field(sample, key, expected, label)
        results.append({
            "scenario": header["scenario"],
            "trace_file": trace_name,
            "trace_sha256": digest,
            "records": len(records),
            "ticks_run": summary["ticks_run"],
            "final_state": summary["final_state"],
            "validation": info,
        })
    return {
        "ok": True,
        "kind": "samples",
        "manifest": str(path),
        "manifest_sha256": sha256_file(path),
        "samples": results,
    }


def _first_diff(expected: Any, actual: Any, path: str = "$") -> Optional[Tuple[str, Any, Any]]:
    if type(expected) is not type(actual):
        # ints and floats are distinct JSON number types but equal numerically.
        if isinstance(expected, (int, float)) and not isinstance(expected, bool) and \
                isinstance(actual, (int, float)) and not isinstance(actual, bool):
            if float(expected) == float(actual):
                return None
        return (path, expected, actual)
    if isinstance(expected, dict):
        keys = sorted(set(expected) | set(actual))
        for key in keys:
            child = f"{path}.{key}"
            if key not in expected:
                return (child, "<missing>", actual[key])
            if key not in actual:
                return (child, expected[key], "<missing>")
            diff = _first_diff(expected[key], actual[key], child)
            if diff is not None:
                return diff
        return None
    if isinstance(expected, list):
        if len(expected) != len(actual):
            return (f"{path}.length", len(expected), len(actual))
        for index, (left, right) in enumerate(zip(expected, actual)):
            diff = _first_diff(left, right, f"{path}[{index}]")
            if diff is not None:
                return diff
        return None
    if expected != actual:
        return (path, expected, actual)
    return None


def compare_traces(expected_path: Path, actual_path: Path) -> Dict[str, Any]:
    expected_path = Path(expected_path)
    actual_path = Path(actual_path)
    expected_text = _read_text(expected_path)
    actual_text = _read_text(actual_path)
    try:
        expected_info = trace_contract.validate_trace_text(expected_text)
        actual_info = trace_contract.validate_trace_text(actual_text)
    except TraceValidationError as exc:
        raise ReplayError(f"trace validation failed: {exc}") from exc
    expected_records = _split_trace_records(expected_text)
    actual_records = _split_trace_records(actual_text)
    limit = min(len(expected_records), len(actual_records))
    for index in range(limit):
        if expected_records[index] == actual_records[index]:
            continue
        diff = _first_diff(expected_records[index], actual_records[index])
        path, left, right = diff if diff is not None else ("$", "<diff>", "<diff>")
        raise ReplayError(
            f"trace mismatch at seq={index}: {path} expected={left!r} "
            f"actual={right!r}")
    if len(expected_records) != len(actual_records):
        raise ReplayError(
            f"trace record count mismatch: expected={len(expected_records)} "
            f"actual={len(actual_records)}")
    return {
        "ok": True,
        "equal": True,
        "records": len(expected_records),
        "expected_sha256": sha256_bytes(expected_text.encode("utf-8")),
        "actual_sha256": sha256_bytes(actual_text.encode("utf-8")),
        "scenario": actual_info["scenario"],
        "final_state": actual_info["final_state"],
    }


def check_paths(paths: Sequence[str]) -> Dict[str, Any]:
    if len(paths) == 1:
        path = Path(paths[0])
        if path.is_dir():
            candidate = path / MANIFEST_FILE
            if not candidate.is_file():
                raise ReplayError(f"directory has no {MANIFEST_FILE}: {path}")
            return check_run_manifest(candidate)
        if path.is_file():
            try:
                obj = json.loads(_read_text(path))
            except json.JSONDecodeError as exc:
                raise ReplayError(f"invalid JSON {path}: {exc}") from exc
            if isinstance(obj, dict) and obj.get("contract") == SAMPLES_CONTRACT:
                return check_samples_manifest(path)
            return check_run_manifest(path)
        raise ReplayError(f"path not found: {path}")
    if len(paths) == 2:
        return compare_traces(Path(paths[0]), Path(paths[1]))
    raise ReplayError("check accepts one manifest/directory or two trace files")


# ---------------------------------------------------------------------------
# Synthetic sample corpus
# ---------------------------------------------------------------------------


def _sample_manifest_entry(run_manifest: Dict[str, Any], name: str) -> Dict[str, Any]:
    return {
        "scenario": run_manifest["scenario"],
        "description": run_manifest["description"],
        "source": run_manifest["source"],
        "synthetic": run_manifest["synthetic"],
        "seed": run_manifest["seed"],
        "width": run_manifest["width"],
        "height": run_manifest["height"],
        "backend": run_manifest["backend"],
        "trace_file": f"{name}.jsonl",
        "sha256_file": f"{name}.sha256",
        "trace_sha256": run_manifest["trace_sha256"],
        "trace_bytes": run_manifest["trace_bytes"],
        "records": run_manifest["records"],
        "ticks_requested": run_manifest["ticks_requested"],
        "ticks_run": run_manifest["ticks_run"],
        "final_state": run_manifest["final_state"],
        "final_stack": run_manifest["final_stack"],
        "score": run_manifest["score"],
        "rng_probe": run_manifest["rng_probe"],
        "record_counts": run_manifest["record_counts"],
        "input_script_frames": run_manifest["input_script_frames"],
        "script": run_manifest["script"],
        "script_sha256": run_manifest["script_sha256"],
        "runtime_options": run_manifest["runtime_options"],
    }


def emit_samples(
    out_dir: Optional[Path] = None,
    *,
    check: bool = False,
    runtime_path: Optional[str] = None,
    data_root: Optional[str] = None,
    timeout: float = 120.0,
) -> Dict[str, Any]:
    """Regenerate (or --check) the committed synthetic sample trace corpus."""
    out = Path(out_dir) if out_dir is not None else SAMPLES_DIR
    scenarios = load_scenarios()
    generated: List[Tuple[Dict[str, Any], bytes, bytes]] = []
    with tempfile.TemporaryDirectory(prefix="dg-parity-samples-") as tmp:
        tmp_root = Path(tmp)
        for scenario in scenarios:
            run_dir = tmp_root / scenario["name"]
            manifest = run_replay(
                scenario["name"], run_dir,
                runtime_path=runtime_path,
                data_root=data_root,
                timeout=timeout,
            )
            trace_bytes = (run_dir / TRACE_FILE).read_bytes()
            entry = _sample_manifest_entry(manifest, scenario["name"])
            sidecar = _sidecar_line(entry["trace_sha256"], entry["trace_file"]).encode("ascii")
            generated.append((entry, trace_bytes, sidecar))
    samples_manifest = {
        "contract": SAMPLES_CONTRACT,
        "version": 1,
        "schema": SCHEMA_ID,
        "provenance": (
            "Synthetic host-runtime samples emitted by tools/parity/replay.py "
            "emit-samples; NOT original-game captures and NOT parity-qualified."
        ),
        "samples": [entry for entry, _, _ in generated],
    }
    manifest_bytes = _canonical_json(samples_manifest, indent=2).encode("utf-8")
    if check:
        errors: List[str] = []
        for entry, trace_bytes, sidecar in generated:
            for filename, expected in (
                    (entry["trace_file"], trace_bytes),
                    (entry["sha256_file"], sidecar)):
                target = out / filename
                if not target.is_file():
                    errors.append(f"missing {target}")
                elif target.read_bytes() != expected:
                    errors.append(
                        f"{filename}: regenerated bytes differ from committed "
                        f"sample (committed sha256={sha256_bytes(target.read_bytes())}, "
                        f"regenerated sha256={sha256_bytes(expected)})")
        manifest_target = out / MANIFEST_FILE
        if not manifest_target.is_file():
            errors.append(f"missing {manifest_target}")
        elif manifest_target.read_bytes() != manifest_bytes:
            errors.append("manifest.json differs from regenerated sample manifest")
        if errors:
            raise ReplayError(
                "sample corpus check failed:\n  - " + "\n  - ".join(errors))
        return {"ok": True, "check": True, "out_dir": str(out),
                "samples": [entry["scenario"] for entry, _, _ in generated]}
    out.mkdir(parents=True, exist_ok=True)
    for entry, trace_bytes, sidecar in generated:
        _write_bytes(out / entry["trace_file"], trace_bytes)
        _write_bytes(out / entry["sha256_file"], sidecar)
    _write_bytes(out / MANIFEST_FILE, manifest_bytes)
    return {"ok": True, "check": False, "out_dir": str(out),
            "samples": [entry["scenario"] for entry, _, _ in generated]}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _add_runtime_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--dg-runtime", help="path to dg_runtime binary")
    parser.add_argument("--data-root", help="runtime data root (default: repo root)")
    parser.add_argument("--timeout", type=float, default=120.0,
                        help="dg_runtime timeout in seconds (default 120)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="replay.py",
        description="Deterministic host input replay runner and dg-parity-trace-v1 utility.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="run one replay scenario and emit a trace")
    run_p.add_argument("--scenario", required=True,
                       help="scenario name from tools/parity/scenarios.json or path to .script")
    run_p.add_argument("--out-dir", required=True, help="output directory")
    run_p.add_argument("--ticks", type=int, help="override ticks requested")
    run_p.add_argument("--seed", type=int, help="override u64 RNG probe seed")
    run_p.add_argument("--rng-probe", type=int, help="override probe draw count")
    run_p.add_argument("--width", type=int, help="override width")
    run_p.add_argument("--height", type=int, help="override height")
    run_p.add_argument("--fixed-dt", type=float, help="override fixed dt")
    run_p.add_argument("--flag", action="append", default=[],
                       help="extra dg_runtime argument (repeatable)")
    run_p.add_argument("--quiet", action="store_true")
    _add_runtime_args(run_p)

    validate_p = sub.add_parser("validate", help="validate JSONL trace files")
    validate_p.add_argument("paths", nargs="+")
    validate_p.add_argument("--json", action="store_true", dest="as_json")

    check_p = sub.add_parser(
        "check", help="verify a run/samples manifest or compare two traces")
    check_p.add_argument("paths", nargs="+")
    check_p.add_argument("--json", action="store_true", dest="as_json")

    hash_p = sub.add_parser("hash", help="print SHA-256 of a file")
    hash_p.add_argument("path")

    sub.add_parser("list", help="list built-in replay scenarios")

    samples_p = sub.add_parser(
        "emit-samples", help="regenerate committed synthetic sample traces/hashes")
    samples_p.add_argument("--out-dir", default=str(SAMPLES_DIR))
    samples_p.add_argument("--check", action="store_true",
                           help="verify committed samples match a fresh run")
    _add_runtime_args(samples_p)
    return parser


def _cmd_validate(args: argparse.Namespace) -> int:
    results = []
    for raw in args.paths:
        path = Path(raw)
        try:
            text = _read_text(path)
        except OSError as exc:
            raise ReplayError(f"cannot read {path}: {exc}") from exc
        try:
            info = trace_contract.validate_trace_text(text)
        except TraceValidationError as exc:
            raise ReplayError(f"{raw}: {exc}") from exc
        info["path"] = raw
        info["sha256"] = sha256_bytes(text.encode("utf-8"))
        results.append(info)
    if args.as_json:
        print(json.dumps(results, sort_keys=True, indent=2))
    else:
        for info in results:
            fmt = dict(info)
            fmt["synthetic"] = str(fmt["synthetic"]).lower()
            print(
                "PASS {path} scenario={scenario} source={source} "
                "synthetic={synthetic} records={records} ticks={ticks_run} "
                "final_state={final_state} sha256={sha256}".format(**fmt))
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    result = check_paths(args.paths)
    if args.as_json:
        print(json.dumps(result, sort_keys=True, indent=2))
    elif result.get("kind") == "samples":
        print(
            f"PASS samples manifest={result['manifest']} "
            f"count={len(result['samples'])} "
            f"manifest_sha256={result['manifest_sha256']}")
        for sample in result["samples"]:
            print(
                f"  PASS {sample['trace_file']} scenario={sample['scenario']} "
                f"records={sample['records']} sha256={sample['trace_sha256']}")
    elif result.get("kind") == "run":
        print(
            f"PASS run manifest={result['manifest']} scenario={result['scenario']} "
            f"records={result['records']} trace_sha256={result['trace_sha256']}")
    else:
        print(
            f"PASS equal records={result['records']} "
            f"scenario={result['scenario']} "
            f"expected_sha256={result['expected_sha256']} "
            f"actual_sha256={result['actual_sha256']}")
    return 0


def _cmd_hash(args: argparse.Namespace) -> int:
    path = Path(args.path)
    if not path.is_file():
        raise ReplayError(f"file not found: {path}")
    print(sha256_file(path))
    return 0


def _cmd_list(_: argparse.Namespace) -> int:
    for scenario in load_scenarios():
        print(
            f"{scenario['name']}: ticks={scenario['ticks']} "
            f"seed={scenario['seed']} rng_probe={scenario['rng_probe']} "
            f"flags={' '.join(scenario['flags']) or '-'} "
            f"script={scenario['script_rel'] or '-'} -- {scenario['description']}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    manifest = run_replay(
        args.scenario,
        Path(args.out_dir),
        runtime_path=args.dg_runtime,
        data_root=args.data_root,
        ticks=args.ticks,
        seed=args.seed,
        rng_probe=args.rng_probe,
        width=args.width,
        height=args.height,
        fixed_dt=args.fixed_dt,
        extra_flags=args.flag,
        timeout=args.timeout,
    )
    if not args.quiet:
        print(
            "replay: scenario={scenario} records={records} ticks={ticks_run} "
            "final_state={final_state} score={score} "
            "trace_sha256={trace_sha256}".format(**manifest))
    return 0


def _cmd_emit_samples(args: argparse.Namespace) -> int:
    result = emit_samples(
        Path(args.out_dir),
        check=args.check,
        runtime_path=args.dg_runtime,
        data_root=args.data_root,
        timeout=args.timeout,
    )
    verb = "OK" if result["check"] else "wrote"
    print(f"samples: {verb} {len(result['samples'])} scenario(s) in {result['out_dir']}")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            return _cmd_run(args)
        if args.command == "validate":
            return _cmd_validate(args)
        if args.command == "check":
            return _cmd_check(args)
        if args.command == "hash":
            return _cmd_hash(args)
        if args.command == "list":
            return _cmd_list(args)
        if args.command == "emit-samples":
            return _cmd_emit_samples(args)
        raise ReplayError(f"unknown command: {args.command}")
    except (ReplayError, TraceValidationError) as exc:
        print(f"replay.py: error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
