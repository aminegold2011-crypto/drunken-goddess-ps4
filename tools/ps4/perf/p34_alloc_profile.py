#!/usr/bin/env python3
"""p34 helper (agent-47): host heap-allocation churn profile + base/after parity.

Runs the host allocation probe (``dg_perf_alloc_probe``, built by the p34
helper slice in ``src/runtime/CMakeLists.txt``) against a base and a new binary
directory for several tick counts and backends, computes the marginal per-tick
allocation count/bytes from the linear part of the tick sweep, and verifies
that deterministic runtime artifacts (trace, golden manifest, software
framebuffer, stdout summary) are byte-identical between the two binaries.

Evidence labels used in the outputs:

  * ``[MEASURED-HOST]`` allocation counters, elapsed time and process RSS from
    the Windows/Linux developer host. These are NOT PS4 console numbers.
  * ``[CONFIRMED]`` trace/golden/framebuffer stdout SHA-256 parity between base
    and new binaries, recomputed from the observed files.
  * ``[PENDING-HARDWARE]`` PS4 console allocator/memory behavior is not
    measured by this tool; no console is attached.

The tool is stdlib-only and deterministic given the same probe outputs (allocation
counts are deterministic; elapsed time and RSS are host measurements and vary
between runs). Exit code is 0 only when every check passes.

Usage (from the repository root):

  python tools/ps4/perf/p34_alloc_profile.py \
      --base-bin-dir ../p34-47-out/basebin \
      --new-bin-dir ../build-p34-47/bin \
      --json-out analysis/perf/p34_agent47_alloc_profile.json \
      --md-out analysis/perf/p34_agent47_alloc_profile.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable, Sequence

SCHEMA = "dg.perf.p34_alloc_profile/1"
PROBE_SCHEMA = "dg.perf.p34_alloc_probe/1"
HERE = Path(__file__).resolve()
REPO_ROOT = HERE.parents[3]

LABELS = {
    "host_measurements": (
        "MEASURED-HOST: allocation counters, elapsed_us and process RSS were "
        "measured by dg_perf_alloc_probe on the developer host; they are not "
        "PS4 console measurements."
    ),
    "parity": (
        "CONFIRMED: trace/golden/framebuffer/stdout SHA-256 equality between "
        "base and new binaries, recomputed from the observed output files."
    ),
    "console": (
        "PENDING-HARDWARE: PS4 console allocator/memory behavior is not "
        "measured by this tool; no PS4 console is attached to the fleet."
    ),
    "marginal": (
        "DERIVED: marginal per-tick numbers are (counter(ticks_b) - "
        "counter(ticks_a)) / (ticks_b - ticks_a) over the observed tick sweep."
    ),
}


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested without binaries)
# ---------------------------------------------------------------------------


def parse_int_list(text: str, *, minimum: int = 1) -> list[int]:
    values: list[int] = []
    for part in str(text).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            value = int(part, 10)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"invalid integer '{part}'") from exc
        if value < minimum:
            raise argparse.ArgumentTypeError(f"value {value} is below minimum {minimum}")
        values.append(value)
    if not values:
        raise argparse.ArgumentTypeError("expected at least one integer")
    return sorted(set(values))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_runtime_summary(stdout: str) -> dict[str, str]:
    """Parse the final ``dg_runtime: key=value ...`` summary line."""
    summary: dict[str, str] = {}
    for line in stdout.splitlines():
        stripped = line.strip()
        if not stripped.startswith("dg_runtime:"):
            continue
        payload = stripped[len("dg_runtime:") :].strip()
        for token in payload.split():
            if "=" in token:
                key, value = token.split("=", 1)
                summary[key] = value
    return summary


def _median_int(values: Sequence[int]) -> int | None:
    if not values:
        return None
    return int(statistics.median(values))


def compute_marginal(points: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Compute per-tick allocation deltas between consecutive tick counts."""
    ordered = sorted(points, key=lambda p: int(p["ticks"]))
    if len(ordered) < 2:
        raise ValueError("marginal cost needs at least two tick counts")
    pairs: list[dict[str, Any]] = []
    for older, newer in zip(ordered, ordered[1:]):
        delta_ticks = int(newer["ticks"]) - int(older["ticks"])
        if delta_ticks <= 0:
            raise ValueError("tick counts must be strictly increasing")
        delta_allocs = int(newer["alloc_count"]) - int(older["alloc_count"])
        delta_bytes = int(newer["alloc_bytes"]) - int(older["alloc_bytes"])
        pairs.append(
            {
                "from_ticks": int(older["ticks"]),
                "to_ticks": int(newer["ticks"]),
                "delta_ticks": delta_ticks,
                "alloc_count_delta": delta_allocs,
                "alloc_bytes_delta": delta_bytes,
                "allocs_per_tick": round(delta_allocs / delta_ticks, 6),
                "bytes_per_tick": round(delta_bytes / delta_ticks, 6),
            }
        )
    first, last = ordered[0], ordered[-1]
    span = int(last["ticks"]) - int(first["ticks"])
    span_allocs = int(last["alloc_count"]) - int(first["alloc_count"])
    span_bytes = int(last["alloc_bytes"]) - int(first["alloc_bytes"])
    overall = {
        "from_ticks": int(first["ticks"]),
        "to_ticks": int(last["ticks"]),
        "delta_ticks": span,
        "alloc_count_delta": span_allocs,
        "alloc_bytes_delta": span_bytes,
        "allocs_per_tick": round(span_allocs / span, 6),
        "bytes_per_tick": round(span_bytes / span, 6),
    }
    return {"pairs": pairs, "overall": overall}


def _pct(before: float, after: float) -> float | None:
    if before == 0:
        return None
    return round((before - after) / before * 100.0, 3)


def build_comparison(variants: dict[str, Any], backends: Iterable[str]) -> dict[str, Any]:
    """Build base-vs-new totals, marginal deltas and peak-live comparison."""
    comparisons: dict[str, Any] = {}
    for backend in backends:
        base_section = variants["base"][backend]
        new_section = variants["new"][backend]
        base_points = base_section["ticks"]
        new_points = new_section["ticks"]
        max_tick = max(max(int(p["ticks"]) for p in base_points), max(int(p["ticks"]) for p in new_points))
        base_max = next(p for p in base_points if int(p["ticks"]) == max_tick)
        new_max = next(p for p in new_points if int(p["ticks"]) == max_tick)
        base_marg = base_section["marginal"]["overall"]
        new_marg = new_section["marginal"]["overall"]

        def total_pair(field: str) -> dict[str, Any]:
            base_val = int(base_max[field])
            new_val = int(new_max[field])
            return {
                "base": base_val,
                "new": new_val,
                "delta": new_val - base_val,
                "reduction_pct": _pct(base_val, new_val),
            }

        comparisons[backend] = {
            "max_ticks": max_tick,
            "totals_at_max_ticks": {
                "alloc_count": total_pair("alloc_count"),
                "alloc_bytes": total_pair("alloc_bytes"),
                "peak_live_bytes": total_pair("peak_live_bytes"),
                "rss_peak_bytes_median": total_pair("rss_peak_bytes_median"),
            },
            "marginal": {
                "base": base_marg,
                "new": new_marg,
                "allocs_per_tick_delta": round(
                    new_marg["allocs_per_tick"] - base_marg["allocs_per_tick"], 6
                ),
                "bytes_per_tick_delta": round(
                    new_marg["bytes_per_tick"] - base_marg["bytes_per_tick"], 6
                ),
                "allocs_per_tick_reduction_pct": _pct(
                    base_marg["allocs_per_tick"], new_marg["allocs_per_tick"]
                ),
                "bytes_per_tick_reduction_pct": _pct(
                    base_marg["bytes_per_tick"], new_marg["bytes_per_tick"]
                ),
            },
        }
    return comparisons


def evaluate_checks(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Generic invariant checks over a completed profile result."""
    checks: list[dict[str, Any]] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    runs_ok = True
    deterministic = True
    live_zero = True
    overflow_zero = True
    peaks_not_higher = True
    totals_not_higher = True
    marginal_not_higher = True
    detail_runs: list[str] = []
    detail_det: list[str] = []
    detail_live: list[str] = []
    detail_overflow: list[str] = []
    detail_peak: list[str] = []
    detail_marg: list[str] = []

    for variant in ("base", "new"):
        for backend, section in result["variants"][variant].items():
            for point in section["ticks"]:
                label = f"{variant}/{backend}/{point['ticks']}ticks"
                if (
                    point.get("probe_rc") != 0
                    or point.get("probe_exit_code") != 0
                    or not point.get("probe_report_ok", False)
                ):
                    runs_ok = False
                    detail_runs.append(f"{label}: probe rc={point.get('probe_rc')}")
                if not point.get("alloc_counts_deterministic", False):
                    deterministic = False
                    detail_det.append(f"{label}: {point.get('alloc_count_runs')}")
                if int(point.get("live_bytes_at_exit", 0)) != 0:
                    live_zero = False
                    detail_live.append(
                        f"{label}: live_bytes_at_exit={point.get('live_bytes_at_exit')}"
                    )
                if int(point.get("site_overflow", 0)) != 0:
                    overflow_zero = False
                    detail_overflow.append(
                        f"{label}: site_overflow={point.get('site_overflow')}"
                    )

    for backend, comparison in result["comparison"].items():
        totals = comparison["totals_at_max_ticks"]
        for field in ("alloc_count", "alloc_bytes"):
            if totals[field]["delta"] > 0:
                totals_not_higher = False
        if totals["peak_live_bytes"]["delta"] > 0:
            peaks_not_higher = False
            detail_peak.append(
                f"{backend}: base={totals['peak_live_bytes']['base']} "
                f"new={totals['peak_live_bytes']['new']}"
            )
        marginal = comparison["marginal"]
        if marginal["new"]["allocs_per_tick"] > marginal["base"]["allocs_per_tick"]:
            marginal_not_higher = False
        if marginal["new"]["bytes_per_tick"] > marginal["base"]["bytes_per_tick"]:
            marginal_not_higher = False
        detail_marg.append(
            f"{backend}: allocs/tick {marginal['base']['allocs_per_tick']} -> "
            f"{marginal['new']['allocs_per_tick']}; bytes/tick "
            f"{marginal['base']['bytes_per_tick']} -> {marginal['new']['bytes_per_tick']}"
        )

    parity = result.get("parity", {})
    parity_cases = parity.get("cases", [])
    parity_ok = bool(parity.get("all_equal", False)) and bool(parity_cases)
    failed_parity = [
        f"{case['backend']}/{case['ticks']}ticks"
        for case in parity_cases
        if not case.get("all_equal", False)
    ]
    if failed_parity:
        parity_ok = False

    add("all_probe_runs_ok", runs_ok, "; ".join(detail_runs) or "all probe runs exited 0 with valid JSON")
    add(
        "deterministic_alloc_counts",
        deterministic,
        "; ".join(detail_det) or "alloc_count/alloc_bytes identical across repeats",
    )
    add("live_bytes_at_exit_zero", live_zero, "; ".join(detail_live) or "no live heap bytes at exit in any run")
    add("site_overflow_zero", overflow_zero, "; ".join(detail_overflow) or "call-site table had no overflow")
    add(
        "new_total_allocs_and_bytes_not_higher",
        totals_not_higher,
        "new <= base at max tick for alloc_count and alloc_bytes"
        if totals_not_higher
        else "new exceeded base at max tick",
    )
    add(
        "new_marginal_not_higher",
        marginal_not_higher,
        "; ".join(detail_marg),
    )
    add(
        "new_peak_live_not_higher",
        peaks_not_higher,
        "; ".join(detail_peak) or "peak_live_bytes(new) <= peak_live_bytes(base) for every backend",
    )
    if parity_cases:
        add(
            "parity_all_equal",
            parity_ok,
            f"{len(parity_cases)} base/new artifact cases byte-identical"
            if parity_ok
            else "parity mismatch: " + ", ".join(failed_parity),
        )
    else:
        add("parity_all_equal", False, "no parity cases were run")
    return checks


# ---------------------------------------------------------------------------
# Binary execution
# ---------------------------------------------------------------------------


def find_exe(bin_dir: Path, stem: str) -> Path:
    for name in (f"{stem}.exe", stem):
        candidate = bin_dir / name
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"cannot find {stem}.exe or {stem} in {bin_dir}"
    )


def _run(cmd: Sequence[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(cmd),
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _runtime_args(
    backend: str, ticks: int, width: int, height: int, script: Path | None
) -> list[str]:
    args = [
        "--ticks",
        str(ticks),
        "--backend",
        backend,
        "--width",
        str(width),
        "--height",
        str(height),
        "--no-telemetry",
        "--quiet",
    ]
    if script is not None:
        args += ["--script", str(script)]
    return args


def run_probe_once(
    probe: Path,
    report_path: Path,
    label: str,
    top_n: int,
    runtime_args: Sequence[str],
    cwd: Path,
) -> dict[str, Any]:
    cmd = [
        str(probe),
        "--alloc-report",
        str(report_path),
        "--alloc-label",
        label,
        "--alloc-top",
        str(top_n),
        "--",
        *runtime_args,
    ]
    proc = _run(cmd, cwd)
    report: dict[str, Any] | None = None
    if report_path.is_file():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"probe report {report_path} is not valid JSON: {exc}") from exc
    return {
        "rc": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "report": report,
    }


def combine_probe_runs(raw_runs: Sequence[dict[str, Any]], ticks: int) -> dict[str, Any]:
    """Combine repeat probe runs for one variant/backend/tick count."""
    for index, raw in enumerate(raw_runs):
        if raw["rc"] != 0:
            raise RuntimeError(
                f"probe run exited {raw['rc']} at {ticks} ticks (repeat {index}): "
                f"{raw['stderr'].strip() or raw['stdout'].strip()}"
            )
        if not isinstance(raw["report"], dict):
            raise RuntimeError(f"probe run at {ticks} ticks did not write a JSON report")
        if raw["report"].get("schema") != PROBE_SCHEMA:
            raise RuntimeError(
                f"probe schema mismatch at {ticks} ticks: {raw['report'].get('schema')!r}"
            )
        if int(raw["report"].get("exit_code", -1)) != 0:
            raise RuntimeError(
                f"runtime inside probe exited {raw['report'].get('exit_code')} at {ticks} ticks"
            )

    reports = [raw["report"] for raw in raw_runs]
    deterministic_fields = (
        "alloc_count",
        "alloc_bytes",
        "free_count",
        "free_bytes",
        "live_bytes_at_exit",
        "peak_live_bytes",
        "site_slots_used",
        "site_overflow",
    )
    deterministic = all(
        len({int(report[field]) for report in reports}) == 1
        for field in deterministic_fields
    )
    first = reports[0]
    elapsed_runs = [int(report.get("elapsed_us", 0)) for report in reports]
    rss_peak_runs = [int(report.get("rss_peak_bytes", 0)) for report in reports]
    rss_runs = [int(report.get("rss_bytes", 0)) for report in reports]
    stdout = raw_runs[0]["stdout"]
    return {
        "ticks": int(ticks),
        "probe_rc": int(raw_runs[0]["rc"]),
        "probe_exit_code": int(first.get("exit_code", -1)),
        "probe_report_ok": True,
        "probe_schema": first.get("schema"),
        "alloc_count": int(first["alloc_count"]),
        "alloc_bytes": int(first["alloc_bytes"]),
        "free_count": int(first["free_count"]),
        "free_bytes": int(first["free_bytes"]),
        "live_bytes_at_exit": int(first["live_bytes_at_exit"]),
        "peak_live_bytes": int(first["peak_live_bytes"]),
        "site_slots_used": int(first["site_slots_used"]),
        "site_overflow": int(first["site_overflow"]),
        "alloc_counts_deterministic": deterministic,
        "alloc_count_runs": [int(report["alloc_count"]) for report in reports],
        "alloc_bytes_runs": [int(report["alloc_bytes"]) for report in reports],
        "peak_live_runs": [int(report["peak_live_bytes"]) for report in reports],
        "elapsed_us_runs": elapsed_runs,
        "elapsed_us_median": _median_int(elapsed_runs),
        "rss_bytes_runs": rss_runs,
        "rss_bytes_median": _median_int(rss_runs),
        "rss_peak_bytes_runs": rss_peak_runs,
        "rss_peak_bytes_median": _median_int(rss_peak_runs),
        "runtime_summary": parse_runtime_summary(stdout),
        "runtime_stdout_sha256": sha256_bytes(stdout.encode("utf-8")),
        "runtime_stderr_sha256": sha256_bytes(raw_runs[0]["stderr"].encode("utf-8")),
        "top_sites": [
            {
                "rva": int(site.get("rva", 0)),
                "count": int(site.get("count", 0)),
                "bytes": int(site.get("bytes", 0)),
            }
            for site in first.get("top_sites", [])
        ],
    }


def run_parity_once(
    runtime: Path,
    out_dir: Path,
    backend: str,
    ticks: int,
    width: int,
    height: int,
    script: Path | None,
    cwd: Path,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = out_dir / "trace.txt"
    golden_path = out_dir / "golden.txt"
    fb_path = out_dir / "framebuffer.ppm" if backend == "software" else None
    cmd = [
        str(runtime),
        *_runtime_args(backend, ticks, width, height, script),
        "--trace",
        str(trace_path),
        "--golden",
        str(golden_path),
    ]
    if fb_path is not None:
        cmd += ["--framebuffer", str(fb_path)]
    proc = _run(cmd, cwd)
    if proc.returncode != 0:
        raise RuntimeError(
            f"parity runtime exited {proc.returncode} ({backend}, {ticks} ticks): "
            f"{proc.stderr.strip() or proc.stdout.strip()}"
        )
    result: dict[str, Any] = {
        "rc": proc.returncode,
        "stdout_sha256": sha256_bytes(proc.stdout.encode("utf-8")),
        "stderr_sha256": sha256_bytes(proc.stderr.encode("utf-8")),
        "trace_sha256": sha256_file(trace_path),
        "trace_bytes": trace_path.stat().st_size if trace_path.is_file() else None,
        "golden_sha256": sha256_file(golden_path),
        "golden_bytes": golden_path.stat().st_size if golden_path.is_file() else None,
        "framebuffer_sha256": sha256_file(fb_path) if fb_path is not None else None,
        "framebuffer_bytes": fb_path.stat().st_size if fb_path and fb_path.is_file() else None,
        "runtime_summary": parse_runtime_summary(proc.stdout),
    }
    if result["trace_sha256"] is None or result["golden_sha256"] is None:
        raise RuntimeError(f"parity run did not produce trace/golden ({backend}, {ticks} ticks)")
    if fb_path is not None and result["framebuffer_sha256"] is None:
        raise RuntimeError(f"software parity run did not produce a framebuffer ({ticks} ticks)")
    return result


def _display_path(path: Path) -> str:
    resolved = path.resolve()
    try:
        rel = os.path.relpath(str(resolved), str(REPO_ROOT.resolve()))
    except ValueError:
        return resolved.as_posix()
    return Path(rel).as_posix()


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def run_profile(
    *,
    base_bin_dir: Path,
    new_bin_dir: Path,
    ticks: Sequence[int],
    backends: Sequence[str],
    width: int,
    height: int,
    repeats: int,
    top_n: int,
    script: Path | None,
    work_dir: Path,
    cwd: Path,
    skip_parity: bool = False,
) -> dict[str, Any]:
    if repeats < 1:
        raise ValueError("repeats must be >= 1")
    if len(ticks) < 2:
        raise ValueError("need at least two tick counts for marginal cost")

    bin_dirs = {"base": base_bin_dir, "new": new_bin_dir}
    binaries: dict[str, dict[str, Path]] = {}
    config_binaries: dict[str, dict[str, Any]] = {}
    for variant, bin_dir in bin_dirs.items():
        probe = find_exe(bin_dir, "dg_perf_alloc_probe")
        runtime = find_exe(bin_dir, "dg_runtime")
        binaries[variant] = {"probe": probe, "runtime": runtime}
        config_binaries[variant] = {
            "bin_dir": _display_path(bin_dir),
            "probe": probe.name,
            "probe_sha256": sha256_file(probe),
            "runtime": runtime.name,
            "runtime_sha256": sha256_file(runtime),
        }

    variants: dict[str, dict[str, Any]] = {"base": {}, "new": {}}
    parity_cases: list[dict[str, Any]] = []

    work_dir.mkdir(parents=True, exist_ok=True)
    for variant in ("base", "new"):
        variants[variant] = {}
        for backend in backends:
            points: list[dict[str, Any]] = []
            for tick_count in ticks:
                raw_runs: list[dict[str, Any]] = []
                for repeat in range(repeats):
                    label = f"{variant}_{backend}_{tick_count}_r{repeat}"
                    report_path = work_dir / "probe" / f"{label}.json"
                    report_path.parent.mkdir(parents=True, exist_ok=True)
                    args = _runtime_args(backend, tick_count, width, height, script)
                    raw_runs.append(
                        run_probe_once(
                            binaries[variant]["probe"],
                            report_path,
                            label,
                            top_n,
                            args,
                            cwd,
                        )
                    )
                points.append(combine_probe_runs(raw_runs, tick_count))
            variants[variant][backend] = {
                "ticks": points,
                "marginal": compute_marginal(points),
            }

    if not skip_parity:
        for backend in backends:
            for tick_count in ticks:
                case_base = run_parity_once(
                    binaries["base"]["runtime"],
                    work_dir / "parity" / f"base_{backend}_{tick_count}",
                    backend,
                    tick_count,
                    width,
                    height,
                    script,
                    cwd,
                )
                case_new = run_parity_once(
                    binaries["new"]["runtime"],
                    work_dir / "parity" / f"new_{backend}_{tick_count}",
                    backend,
                    tick_count,
                    width,
                    height,
                    script,
                    cwd,
                )
                fields = (
                    "stdout_sha256",
                    "trace_sha256",
                    "golden_sha256",
                    "framebuffer_sha256",
                )
                equal = {
                    field: case_base[field] == case_new[field] for field in fields
                }
                case = {
                    "backend": backend,
                    "ticks": int(tick_count),
                    "base": case_base,
                    "new": case_new,
                    "equal": equal,
                    "all_equal": all(equal.values()),
                }
                parity_cases.append(case)

    comparison = build_comparison(variants, backends)
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_by": "tools/ps4/perf/p34_alloc_profile.py",
        "labels": LABELS,
        "config": {
            "ticks": list(ticks),
            "backends": list(backends),
            "width": int(width),
            "height": int(height),
            "repeats": int(repeats),
            "top_sites": int(top_n),
            "script": _display_path(script) if script is not None else None,
            "runtime_cwd": _display_path(cwd),
            "binaries": config_binaries,
            "probe_schema": PROBE_SCHEMA,
        },
        "variants": variants,
        "comparison": comparison,
        "parity": {"all_equal": all(case["all_equal"] for case in parity_cases) if parity_cases else False, "cases": parity_cases},
    }
    checks = evaluate_checks(result)
    result["checks"] = checks
    result["checks_passed"] = all(check["passed"] for check in checks)
    return result


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------


def _fmt_int(value: int | None) -> str:
    if value is None:
        return "-"
    return f"{int(value):,}"


def _fmt_float(value: float | None, digits: int = 2) -> str:
    if value is None:
        return "-"
    return f"{float(value):,.{digits}f}"


def _short_hash(value: str | None, length: int = 16) -> str:
    if not value:
        return "-"
    return f"`{value[:length]}`"


def render_markdown(result: dict[str, Any]) -> str:
    cfg = result["config"]
    lines: list[str] = []
    add = lines.append
    add("# p34 helper (agent-47) - host heap-allocation churn profile")
    add("")
    add("Generated by `tools/ps4/perf/p34_alloc_profile.py` (schema "
        f"`{result['schema']}`).")
    add("")
    add("Evidence labels:")
    add("")
    add(f"- **Host measurements**: {result['labels']['host_measurements']}")
    add(f"- **Parity**: {result['labels']['parity']}")
    add(f"- **Marginal cost**: {result['labels']['marginal']}")
    add(f"- **Console**: {result['labels']['console']}")
    add("")
    add("## Configuration")
    add("")
    add(f"- Tick sweep: {', '.join(str(t) for t in cfg['ticks'])}")
    add(f"- Backends: {', '.join(cfg['backends'])}")
    add(f"- Resolution: {cfg['width']}x{cfg['height']}")
    add(f"- Repeats per point: {cfg['repeats']}")
    add(f"- Input script: {cfg['script'] or '(none)'}")
    add(f"- Runtime working directory: `{cfg['runtime_cwd']}`")
    add("")
    add("| Variant | Binary dir | dg_perf_alloc_probe SHA-256 | dg_runtime SHA-256 |")
    add("|---|---|---|---|")
    for variant in ("base", "new"):
        entry = cfg["binaries"][variant]
        add(
            f"| {variant} | `{entry['bin_dir']}` | `{entry['probe_sha256']}` | "
            f"`{entry['runtime_sha256']}` |"
        )
    add("")

    add("## Measured allocation counters (MEASURED-HOST)")
    add("")
    for backend in cfg["backends"]:
        add(f"### Backend `{backend}`")
        add("")
        add("| Variant | Ticks | Alloc count | Alloc bytes | Live bytes @ exit | Peak live bytes | RSS peak median (B) | Elapsed median (us) |")
        add("|---|---:|---:|---:|---:|---:|---:|---:|")
        for variant in ("base", "new"):
            for point in result["variants"][variant][backend]["ticks"]:
                add(
                    f"| {variant} | {point['ticks']} | {_fmt_int(point['alloc_count'])} | "
                    f"{_fmt_int(point['alloc_bytes'])} | {_fmt_int(point['live_bytes_at_exit'])} | "
                    f"{_fmt_int(point['peak_live_bytes'])} | {_fmt_int(point['rss_peak_bytes_median'])} | "
                    f"{_fmt_int(point['elapsed_us_median'])} |"
                )
        add("")

    add("## Marginal per-tick cost (DERIVED from measured counters)")
    add("")
    add("| Backend | Variant | Interval (ticks) | Allocs/tick | Bytes/tick |")
    add("|---|---|---|---:|---:|")
    for backend in cfg["backends"]:
        for variant in ("base", "new"):
            section = result["variants"][variant][backend]
            for pair in section["marginal"]["pairs"]:
                add(
                    f"| {backend} | {variant} | {pair['from_ticks']} -> {pair['to_ticks']} | "
                    f"{_fmt_float(pair['allocs_per_tick'], 3)} | {_fmt_float(pair['bytes_per_tick'], 1)} |"
                )
            overall = section["marginal"]["overall"]
            add(
                f"| {backend} | {variant} | **{overall['from_ticks']} -> {overall['to_ticks']}** | "
                f"**{_fmt_float(overall['allocs_per_tick'], 3)}** | "
                f"**{_fmt_float(overall['bytes_per_tick'], 1)}** |"
            )
    add("")

    add("## Before/after comparison")
    add("")
    add("| Backend | Base allocs/tick | New allocs/tick | Alloc reduction | Base bytes/tick | New bytes/tick | Byte reduction | Alloc count @ max tick (base -> new, delta, %) | Alloc bytes @ max tick (base -> new, delta, %) | Peak live bytes (base -> new) |")
    add("|---|---:|---:|---:|---:|---:|---:|---|---|---|")
    for backend in cfg["backends"]:
        comp = result["comparison"][backend]
        marg = comp["marginal"]
        totals = comp["totals_at_max_ticks"]
        ac = totals["alloc_count"]
        ab = totals["alloc_bytes"]
        pl = totals["peak_live_bytes"]

        def _pct_str(value: float | None) -> str:
            return "-" if value is None else f"{value:.2f}%"

        add(
            f"| {backend} | {_fmt_float(marg['base']['allocs_per_tick'], 3)} | "
            f"{_fmt_float(marg['new']['allocs_per_tick'], 3)} | "
            f"{_pct_str(marg['allocs_per_tick_reduction_pct'])} | "
            f"{_fmt_float(marg['base']['bytes_per_tick'], 1)} | "
            f"{_fmt_float(marg['new']['bytes_per_tick'], 1)} | "
            f"{_pct_str(marg['bytes_per_tick_reduction_pct'])} | "
            f"{_fmt_int(ac['base'])} -> {_fmt_int(ac['new'])} "
            f"(delta {ac['delta']:+,}, {_pct_str(ac['reduction_pct'])}) | "
            f"{_fmt_int(ab['base'])} -> {_fmt_int(ab['new'])} "
            f"(delta {ab['delta']:+,}, {_pct_str(ab['reduction_pct'])}) | "
            f"{_fmt_int(pl['base'])} -> {_fmt_int(pl['new'])} |"
        )
    add("")

    parity = result["parity"]
    add("## Deterministic output parity (CONFIRMED)")
    add("")
    if not parity["cases"]:
        add("Parity checks were skipped (`--skip-parity`).")
    else:
        add("| Backend | Ticks | Trace SHA-256 | Golden SHA-256 | Framebuffer SHA-256 | Stdout SHA-256 | Equal |")
        add("|---|---:|---|---|---|---|---|")
        for case in parity["cases"]:
            base = case["base"]
            new = case["new"]
            equal = case["all_equal"]
            # Hashes are shown once when equal, or base/new when different.
            def _cell(field: str) -> str:
                if case["equal"][field]:
                    return _short_hash(base[field])
                return f"base {_short_hash(base[field])} / new {_short_hash(new[field])}"

            add(
                f"| {case['backend']} | {case['ticks']} | {_cell('trace_sha256')} | "
                f"{_cell('golden_sha256')} | {_cell('framebuffer_sha256')} | "
                f"{_cell('stdout_sha256')} | {'yes' if equal else 'NO'} |"
            )
    add("")
    add(f"Overall parity: **{'PASS' if parity['all_equal'] else 'FAIL'}** "
        f"({sum(1 for c in parity['cases'] if c['all_equal'])}/{len(parity['cases'])} cases byte-identical).")
    add("")

    add("## Top allocation call sites at max ticks (probe RVAs, MEASURED-HOST)")
    add("")
    max_ticks = max(cfg["ticks"])
    for backend in cfg["backends"]:
        add(f"### Backend `{backend}` at {max_ticks} ticks")
        add("")
        add("| Variant | Rank | RVA | Count | Bytes |")
        add("|---|---:|---|---:|---:|")
        for variant in ("base", "new"):
            point = next(
                p
                for p in result["variants"][variant][backend]["ticks"]
                if int(p["ticks"]) == int(max_ticks)
            )
            for rank, site in enumerate(point.get("top_sites", []), start=1):
                add(
                    f"| {variant} | {rank} | 0x{int(site['rva']):x} | "
                    f"{_fmt_int(site['count'])} | {_fmt_int(site['bytes'])} |"
                )
        add("")

    add("## Checks")
    add("")
    add("| Check | Result | Detail |")
    add("|---|---|---|")
    for check in result["checks"]:
        add(
            f"| `{check['name']}` | {'PASS' if check['passed'] else 'FAIL'} | "
            f"{check['detail']} |"
        )
    add("")
    add(f"Checks passed: **{'PASS' if result['checks_passed'] else 'FAIL'}** "
        f"({sum(1 for c in result['checks'] if c['passed'])}/{len(result['checks'])}).")
    add("")
    add("## Notes")
    add("")
    add("- Allocation counters are deterministic C++ global `operator new`/`delete` counts "
        "observed inside `dg_perf_alloc_probe`; elapsed time and RSS vary between host runs.")
    add("- `trace`/`golden`/`framebuffer` parity is byte-identical SHA-256 equality between the "
        "base and new `dg_runtime` binaries for the same tick sweep and backend.")
    add("- PS4 console allocator behavior, GNM renderer memory traffic and on-console frame "
        "timing remain **PENDING-HARDWARE**; these are host measurements only.")
    add("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Profile runtime host heap-allocation churn and verify base/new deterministic output parity."
    )
    parser.add_argument(
        "--base-bin-dir",
        required=True,
        type=Path,
        help="directory with the base dg_perf_alloc_probe and dg_runtime binaries",
    )
    new_group = parser.add_mutually_exclusive_group(required=True)
    new_group.add_argument(
        "--new-bin-dir",
        type=Path,
        help="directory with the new dg_perf_alloc_probe and dg_runtime binaries",
    )
    new_group.add_argument(
        "--build-dir",
        type=Path,
        help="CMake build directory containing bin/dg_perf_alloc_probe and bin/dg_runtime",
    )
    parser.add_argument(
        "--ticks",
        type=lambda s: parse_int_list(s, minimum=1),
        default=parse_int_list("60,120,240,480"),
        help="comma-separated tick counts (default: 60,120,240,480)",
    )
    parser.add_argument(
        "--backends",
        default="null,software",
        help="comma-separated runtime backends (default: null,software)",
    )
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=360)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument(
        "--top-sites", type=int, default=12, help="top allocation call sites kept per run"
    )
    parser.add_argument("--script", type=Path, default=None, help="optional dg_runtime input script")
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=None,
        help="directory for probe JSON/parity artifacts (default: temporary directory, removed afterwards)",
    )
    parser.add_argument(
        "--cwd",
        type=Path,
        default=REPO_ROOT,
        help="working directory for the probe/runtime processes (default: repository root)",
    )
    parser.add_argument("--skip-parity", action="store_true", help="skip trace/golden/framebuffer parity runs")
    parser.add_argument("--json-out", type=Path, default=None, help="write full result JSON here")
    parser.add_argument("--md-out", type=Path, default=None, help="write markdown summary here")
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="print only failures/check status instead of the markdown summary when outputs are written",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    backends = [b.strip() for b in str(args.backends).split(",") if b.strip()]
    if not backends:
        parser.error("--backends must list at least one backend")
    for backend in backends:
        if backend not in ("null", "software"):
            parser.error(f"unsupported backend '{backend}' (expected null or software)")
    if args.repeats < 1:
        parser.error("--repeats must be >= 1")
    if args.top_sites < 0:
        parser.error("--top-sites must be >= 0")
    if args.script is not None and not args.script.is_file():
        parser.error(f"input script not found: {args.script}")

    base_bin_dir = args.base_bin_dir.resolve()
    new_bin_dir = (
        args.new_bin_dir.resolve()
        if args.new_bin_dir is not None
        else (args.build_dir.resolve() / "bin")
    )
    cwd = args.cwd.resolve()
    script = args.script.resolve() if args.script is not None else None

    temporary: tempfile.TemporaryDirectory[str] | None = None
    if args.work_dir is None:
        temporary = tempfile.TemporaryDirectory(prefix="dg_p34_alloc_profile_")
        work_dir = Path(temporary.name)
    else:
        work_dir = args.work_dir.resolve()

    try:
        result = run_profile(
            base_bin_dir=base_bin_dir,
            new_bin_dir=new_bin_dir,
            ticks=args.ticks,
            backends=backends,
            width=args.width,
            height=args.height,
            repeats=args.repeats,
            top_n=args.top_sites,
            script=script,
            work_dir=work_dir,
            cwd=cwd,
            skip_parity=args.skip_parity,
        )
        markdown = render_markdown(result)
        json_text = json.dumps(result, indent=2, sort_keys=False) + "\n"
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(json_text, encoding="utf-8")
        if args.md_out is not None:
            args.md_out.parent.mkdir(parents=True, exist_ok=True)
            args.md_out.write_text(markdown, encoding="utf-8")
        if args.json_out is None and args.md_out is None:
            sys.stdout.write(markdown)
        elif not args.quiet:
            if args.md_out is not None:
                print(f"wrote {args.md_out}")
            if args.json_out is not None:
                print(f"wrote {args.json_out}")
            print(
                "checks="
                + ("PASS" if result["checks_passed"] else "FAIL")
                + f" ({sum(1 for c in result['checks'] if c['passed'])}/{len(result['checks'])})"
            )
        if not result["checks_passed"]:
            for check in result["checks"]:
                if not check["passed"]:
                    print(f"CHECK FAILED {check['name']}: {check['detail']}", file=sys.stderr)
            return 1
        return 0
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"p34_alloc_profile: error: {exc}", file=sys.stderr)
        return 2
    finally:
        if temporary is not None:
            temporary.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
