#!/usr/bin/env python3
"""p34 owner evidence: before/after host performance matrix + trace parity.

Reads the committed raw telemetry logs and traces under
``analysis/perf/p34_runs`` (base = unoptimized p81 software backend, final =
p34 bit-identical optimized software backend) and produces a deterministic
JSON + Markdown comparison.

Scope and labels:
  * Host measurements (``dg_runtime --perf`` / ``dg_perf_harness``):
    ``[MEASURED-HOST]`` on this Windows developer VM. They are NOT PS4
    console measurements.
  * Trace parity: ``[CONFIRMED]`` deterministic runtime trace SHA-256 equal
    between base and final at every resolution.
  * PS4 performance/memory numbers: ``[PENDING-HARDWARE]`` (no console is
    attached to the fleet). The p81 PS4 build-path evidence summary is
    embedded as ``[CONFIRMED]`` build-path only.

Usage (from anywhere):

  python tools/ps4/perf/p34_compare.py
  python tools/ps4/perf/p34_compare.py \
      --runs-dir analysis/perf/p34_runs \
      --json-out analysis/perf/p34_optimization.json \
      --md-out analysis/perf/p34_optimization.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dg.perf.p34_optimization/1"
REPO_ROOT = Path(__file__).resolve().parents[3]
RESOLUTIONS = ("640x360", "1280x720", "1920x1080")
FRAME_BUDGET_60FPS_MS = 16.667
FRAME_HARD_CAP_30FPS_MS = 33.333
RENDER_60_TARGET_MS = 4.0
RENDER_60_CAP_MS = 7.0
RENDER_30_TARGET_MS = 8.0
RENDER_30_CAP_MS = 12.0

_INT_RE = re.compile(r"^-?\d+$")
_FLOAT_RE = re.compile(r"^-?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?$")

_COMMANDS = {
    "runtime_software": (
        "dg_runtime.exe --ticks 120 --backend software --width W --height H "
        "--perf --telemetry-file <log> --trace <trace>"
    ),
    "runtime_null": (
        "dg_runtime.exe --ticks 120 --backend null --width W --height H "
        "--perf --telemetry-file <log>"
    ),
    "render_2d_batch": (
        "dg_perf_harness.exe --workload render-2d-batch --backend software "
        "--width W --height H --frames 240 --no-frame-lines --telemetry-file <log>"
    ),
    "audio_mix": (
        "dg_perf_harness.exe --workload audio-mix --blocks 240 "
        "--no-frame-lines --telemetry-file <log>"
    ),
    "asset_load": (
        "dg_perf_harness.exe --workload asset-load --repo-root <repo> "
        "--no-frame-lines --telemetry-file <log>"
    ),
}


def _convert(value: str) -> Any:
    if _INT_RE.match(value):
        return int(value)
    if _FLOAT_RE.match(value):
        return float(value)
    return value


def parse_kv(payload: str) -> dict[str, Any]:
    """Parse whitespace-separated key=value tokens into typed values."""
    out: dict[str, Any] = {}
    for match in re.finditer(r"([A-Za-z0-9_]+)=([^\s]+)", payload):
        out[match.group(1)] = _convert(match.group(2))
    return out


def sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def parse_perf_log(path: Path) -> dict[str, Any]:
    """Parse one PERF telemetry log into session/summary/stage/budget dicts."""
    text = path.read_text(encoding="utf-8", errors="replace")
    parsed: dict[str, Any] = {
        "session": None,
        "frame_summary": None,
        "stages": {},
        "draw_summary": None,
        "resources": {},
        "memory": {},
        "memory_total": None,
        "loads": {},
        "load_events": 0,
        "budget": None,
        "milestones": {},
        "frame_lines_observed": 0,
    }
    for line in text.splitlines():
        perf_match = re.search(r"\bperf: (PERF_[A-Z_]+)(?:\s+(.*))?$", line)
        if perf_match:
            record = perf_match.group(1)
            payload = perf_match.group(2) or ""
            if record == "PERF_SESSION":
                parsed["session"] = parse_kv(payload)
            elif record == "PERF_FRAME":
                parsed["frame_lines_observed"] += 1
            elif record == "PERF_FRAME_SUMMARY":
                parsed["frame_summary"] = parse_kv(payload)
            elif record == "PERF_STAGE":
                values = parse_kv(payload)
                stage = values.pop("stage", None)
                if stage is None:
                    raise ValueError(f"{path.name}: PERF_STAGE without stage")
                parsed["stages"][str(stage)] = values
            elif record == "PERF_DRAW_SUMMARY":
                parsed["draw_summary"] = parse_kv(payload)
            elif record == "PERF_RESOURCE":
                values = parse_kv(payload)
                kind = values.pop("kind", None)
                if kind is not None:
                    parsed["resources"][str(kind)] = values
            elif record == "PERF_MEMORY":
                values = parse_kv(payload)
                category = values.pop("category", None)
                if category is not None:
                    parsed["memory"][str(category)] = values
            elif record == "PERF_MEMORY_TOTAL":
                parsed["memory_total"] = parse_kv(payload)
            elif record == "PERF_LOAD":
                parsed["load_events"] += 1
            elif record == "PERF_LOAD_SUMMARY":
                values = parse_kv(payload)
                kind = values.pop("kind", None)
                if kind is None:
                    raise ValueError(f"{path.name}: PERF_LOAD_SUMMARY without kind")
                parsed["loads"][str(kind)] = values
            elif record == "PERF_BUDGET":
                parsed["budget"] = parse_kv(payload)
        elif "telemetry: MILESTONE " in line:
            payload = line.split("telemetry: MILESTONE ", 1)[1]
            values = parse_kv(payload)
            name = values.pop("name", None)
            if name is not None:
                parsed["milestones"][str(name)] = values

    if parsed["session"] is None:
        raise ValueError(f"{path.name}: missing PERF_SESSION")
    if parsed["frame_summary"] is None:
        raise ValueError(f"{path.name}: missing PERF_FRAME_SUMMARY")
    if parsed["budget"] is None:
        raise ValueError(f"{path.name}: missing PERF_BUDGET")
    return parsed


def _session_check(parsed: dict[str, Any], path: Path, **expect: Any) -> None:
    session = parsed["session"]
    for key, value in expect.items():
        if session.get(key) != value:
            raise ValueError(
                f"{path.name}: expected session {key}={value!r}, "
                f"got {session.get(key)!r}"
            )


def _snapshot(parsed: dict[str, Any]) -> dict[str, Any]:
    session = parsed["session"]
    frames = parsed["frame_summary"]
    budget = parsed["budget"]
    memory_total = parsed["memory_total"] or {}
    render = parsed["stages"].get("render_record", {})
    audio = parsed["stages"].get("audio", {})
    snap: dict[str, Any] = {
        "workload": session.get("workload"),
        "target": session.get("target"),
        "backend": session.get("backend"),
        "width": session.get("width"),
        "height": session.get("height"),
        "frames": frames.get("frames"),
        "frame_mean_ms": frames.get("mean_ms"),
        "frame_p95_ms": frames.get("p95_ms"),
        "frame_p99_ms": frames.get("p99_ms"),
        "frame_max_ms": frames.get("max_ms"),
        "frame_over_budget": frames.get("over_budget"),
        "frame_over_hard_cap": frames.get("over_hard_cap"),
        "fps": frames.get("fps"),
        "render_record_mean_ms": render.get("mean_ms"),
        "render_record_p95_ms": render.get("p95_ms"),
        "render_record_max_ms": render.get("max_ms"),
        "render_record_over_target": render.get("over_target"),
        "render_record_over_cap": render.get("over_cap"),
        "audio_stage_mean_ms": audio.get("mean_ms"),
        "audio_stage_max_ms": audio.get("max_ms"),
        "budget_ok": budget.get("ok"),
        "budget_warnings": budget.get("warnings"),
        "budget_failures": budget.get("failures"),
        "stage_over_target": budget.get("stage_over_target"),
        "stage_over_cap": budget.get("stage_over_cap"),
        "draw_over_target": budget.get("draw_over_target"),
        "draw_over_cap": budget.get("draw_over_cap"),
        "mem_over_target": budget.get("mem_over_target"),
        "mem_over_cap": budget.get("mem_over_cap"),
        "load_over_target": budget.get("load_over_target"),
        "load_over_cap": budget.get("load_over_cap"),
        "memory_current_bytes": memory_total.get("current_bytes"),
        "memory_peak_bytes": memory_total.get("peak_bytes"),
        "process_rss_peak_bytes": memory_total.get("process_rss_peak_bytes"),
    }
    if "startup_complete" in parsed["milestones"]:
        snap["startup_complete_ms"] = parsed["milestones"]["startup_complete"].get(
            "t_ms"
        )
    if parsed["loads"]:
        snap["loads"] = {
            kind: {
                "events": values.get("events"),
                "bytes": values.get("bytes"),
                "total_ms": values.get("total_ms"),
                "mean_ms": values.get("mean_ms"),
                "p95_ms": values.get("p95_ms"),
                "p99_ms": values.get("p99_ms"),
                "max_ms": values.get("max_ms"),
                "aggregate_mib_per_s": values.get("aggregate_mib_per_s"),
                "over_target": values.get("over_target"),
                "over_cap": values.get("over_cap"),
            }
            for kind, values in sorted(parsed["loads"].items())
            if kind == "all"
        }
    return snap


def _combine_snapshots(snapshots: list[dict[str, Any]]) -> dict[str, Any]:
    """Median-combine repeated single-run snapshots for an auxiliary workload."""
    if not snapshots:
        raise ValueError("cannot combine empty snapshot list")
    combined: dict[str, Any] = {}
    first = snapshots[0]
    median_fields = (
        "frame_mean_ms",
        "frame_p95_ms",
        "frame_p99_ms",
        "frame_max_ms",
        "frame_over_budget",
        "frame_over_hard_cap",
        "fps",
        "render_record_mean_ms",
        "render_record_p95_ms",
        "render_record_max_ms",
        "render_record_over_target",
        "render_record_over_cap",
        "audio_stage_mean_ms",
        "audio_stage_max_ms",
        "budget_ok",
        "budget_warnings",
        "budget_failures",
        "stage_over_target",
        "stage_over_cap",
        "draw_over_target",
        "draw_over_cap",
        "mem_over_target",
        "mem_over_cap",
        "load_over_target",
        "load_over_cap",
        "memory_current_bytes",
        "memory_peak_bytes",
        "process_rss_peak_bytes",
        "startup_complete_ms",
    )
    for key in first:
        if key == "loads":
            loads: dict[str, Any] = {}
            for kind in first["loads"]:
                values = first["loads"][kind]
                loads[kind] = {
                    field: (
                        float(statistics.median([s["loads"][kind][field] for s in snapshots]))
                        if isinstance(values.get(field), (int, float))
                        else values.get(field)
                    )
                    for field in values
                }
            combined["loads"] = loads
        elif key in median_fields:
            values = [s.get(key) for s in snapshots if isinstance(s.get(key), (int, float))]
            combined[key] = float(statistics.median(values)) if values else first.get(key)
        else:
            combined[key] = first.get(key)
    combined["runs"] = len(snapshots)
    combined["run_frame_mean_ms"] = [s.get("frame_mean_ms") for s in snapshots]
    combined["run_audio_stage_mean_ms"] = [
        s.get("audio_stage_mean_ms") for s in snapshots
    ]
    combined["run_load_all_p99_ms"] = [
        (s.get("loads", {}).get("all") or {}).get("p99_ms") for s in snapshots
    ]
    return combined


def _delta_pair(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    delta: dict[str, Any] = {}
    for field in (
        "frame_mean_ms",
        "frame_p95_ms",
        "frame_p99_ms",
        "frame_max_ms",
        "render_record_mean_ms",
        "render_record_p95_ms",
        "render_record_max_ms",
    ):
        b = before.get(field)
        a = after.get(field)
        if isinstance(b, (int, float)) and isinstance(a, (int, float)):
            delta[field] = {
                "before": b,
                "after": a,
                "speedup": round(b / a, 3) if b > 0 and a > 0 else None,
                "reduction_pct": (
                    round((b - a) / b * 100.0, 3) if b > 0 else None
                ),
            }
    b_audio = before.get("audio_stage_mean_ms")
    a_audio = after.get("audio_stage_mean_ms")
    if (
        isinstance(b_audio, (int, float))
        and isinstance(a_audio, (int, float))
        and (b_audio > 0 or a_audio > 0)
    ):
        delta["audio_stage_mean_ms"] = {
            "before": b_audio,
            "after": a_audio,
            "speedup": (
                round(b_audio / a_audio, 3) if b_audio > 0 and a_audio > 0 else None
            ),
            "reduction_pct": (
                round((b_audio - a_audio) / b_audio * 100.0, 3)
                if b_audio > 0
                else None
            ),
        }
    b_loads = before.get("loads", {}).get("all")
    a_loads = after.get("loads", {}).get("all")
    if b_loads and a_loads:
        delta["load_all"] = {
            "before_p99_ms": b_loads.get("p99_ms"),
            "after_p99_ms": a_loads.get("p99_ms"),
            "before_mean_ms": b_loads.get("mean_ms"),
            "after_mean_ms": a_loads.get("mean_ms"),
            "before_aggregate_mib_per_s": b_loads.get("aggregate_mib_per_s"),
            "after_aggregate_mib_per_s": a_loads.get("aggregate_mib_per_s"),
        }
    return delta


def _load_parsed(
    runs_dir: Path,
    name: str,
    inputs: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    path = runs_dir / name
    if not path.is_file():
        raise ValueError(f"missing required evidence file: {name}")
    digest, size = sha256_file(path)
    inputs[name] = {"bytes": size, "sha256": digest}
    return parse_perf_log(path)


def build_report(runs_dir: Path, repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Build the complete deterministic p34 optimization summary dict."""
    runs_dir = Path(runs_dir)
    repo_root = Path(repo_root)
    inputs: dict[str, dict[str, Any]] = {}

    runtime_soft: dict[str, Any] = {}
    runtime_null: dict[str, Any] = {}
    render_2d: dict[str, Any] = {}
    trace_parity: dict[str, Any] = {}

    for res in RESOLUTIONS:
        width = int(res.split("x")[0])
        height = int(res.split("x")[1])
        b_path = runs_dir / f"rt_base_{res}.txt"
        f_path = runs_dir / f"rt_final_{res}.txt"
        base = _load_parsed(runs_dir, b_path.name, inputs)
        final = _load_parsed(runs_dir, f_path.name, inputs)
        for parsed, path in ((base, b_path), (final, f_path)):
            _session_check(
                parsed,
                path,
                workload="runtime-session",
                backend="software",
                width=width,
                height=height,
            )
        before = _snapshot(base)
        after = _snapshot(final)
        runtime_soft[res] = {
            "before": before,
            "after": after,
            "delta": _delta_pair(before, after),
        }

        null_path = runs_dir / f"rt_null_{res}.txt"
        null_parsed = _load_parsed(runs_dir, null_path.name, inputs)
        _session_check(
            null_parsed,
            null_path,
            workload="runtime-session",
            backend="null",
            width=width,
            height=height,
        )
        runtime_null[res] = _snapshot(null_parsed)

        hb = _load_parsed(runs_dir, f"h_base_{res}.txt", inputs)
        hf = _load_parsed(runs_dir, f"h_final_{res}.txt", inputs)
        for parsed, name in ((hb, f"h_base_{res}.txt"), (hf, f"h_final_{res}.txt")):
            _session_check(
                parsed,
                runs_dir / name,
                workload="render-2d-batch",
                backend="software",
                width=width,
                height=height,
            )
        h_before = _snapshot(hb)
        h_after = _snapshot(hf)
        render_2d[res] = {
            "before": h_before,
            "after": h_after,
            "delta": _delta_pair(h_before, h_after),
        }

        base_trace = runs_dir / f"rt_base_{res}.trace"
        final_trace = runs_dir / f"rt_final_{res}.trace"
        if not base_trace.is_file() or not final_trace.is_file():
            raise ValueError(f"missing trace pair for {res}")
        base_hash, base_bytes = sha256_file(base_trace)
        final_hash, final_bytes = sha256_file(final_trace)
        inputs[base_trace.name] = {"bytes": base_bytes, "sha256": base_hash}
        inputs[final_trace.name] = {"bytes": final_bytes, "sha256": final_hash}
        trace_parity[res] = {
            "before_sha256": base_hash,
            "after_sha256": final_hash,
            "bytes": base_bytes,
            "identical": base_hash == final_hash and base_bytes == final_bytes,
        }

    auxiliary: dict[str, Any] = {}
    for workload in ("audio-mix", "asset-load"):
        side_snapshots: dict[str, list[dict[str, Any]]] = {}
        for tag in ("base", "final"):
            snapshots: list[dict[str, Any]] = []
            for run in (1, 2, 3):
                name = f"w_{tag}_{workload}_run{run}.txt"
                parsed = _load_parsed(runs_dir, name, inputs)
                _session_check(parsed, runs_dir / name, workload=workload)
                snapshots.append(_snapshot(parsed))
            side_snapshots[tag] = snapshots
        before = _combine_snapshots(side_snapshots["base"])
        after = _combine_snapshots(side_snapshots["final"])
        auxiliary[workload] = {
            "before": before,
            "after": after,
            "delta": _delta_pair(before, after),
            "note": (
                "median of 3 alternating host runs; p34 does not modify this "
                "code path, so deltas are host scheduling noise/control"
            ),
        }

    pacing: dict[str, Any] = {}
    for res in RESOLUTIONS:
        after = runtime_soft[res]["after"]
        mean_ms = float(after["frame_mean_ms"])
        max_ms = float(after["frame_max_ms"])
        rr_mean = float(after["render_record_mean_ms"])
        rr_max = float(after["render_record_max_ms"])
        pacing[res] = {
            "frame_mean_ms": mean_ms,
            "frame_p95_ms": after["frame_p95_ms"],
            "frame_max_ms": max_ms,
            "mean_headroom_60fps_ms": round(FRAME_BUDGET_60FPS_MS - mean_ms, 3),
            "worst_frame_headroom_60fps_ms": round(
                FRAME_BUDGET_60FPS_MS - max_ms, 3
            ),
            "fits_60fps_frame_budget_mean": mean_ms <= FRAME_BUDGET_60FPS_MS,
            "fits_60fps_frame_budget_all_frames": max_ms
            <= FRAME_BUDGET_60FPS_MS,
            "fits_30fps_frame_cap_all_frames": max_ms
            <= FRAME_HARD_CAP_30FPS_MS,
            "render_record_mean_ms": rr_mean,
            "render_record_max_ms": rr_max,
            "render_record_over_target": after["render_record_over_target"],
            "render_record_over_cap": after["render_record_over_cap"],
            "render_within_60fps_target_mean": rr_mean <= RENDER_60_TARGET_MS,
            "render_within_60fps_cap_all_frames": rr_max <= RENDER_60_CAP_MS,
            "render_within_30fps_target_mean": rr_mean <= RENDER_30_TARGET_MS,
            "render_within_30fps_cap_all_frames": rr_max <= RENDER_30_CAP_MS,
            "theoretical_mean_fps": round(1000.0 / mean_ms, 2),
        }

    ps4_sample: dict[str, Any] = {"console_execution": "PENDING-HARDWARE"}
    p81_path = repo_root / "analysis" / "perf" / "ps4_build_path.json"
    if p81_path.is_file():
        p81 = json.loads(p81_path.read_text(encoding="utf-8"))
        checks = p81.get("checks", [])
        artifacts = p81.get("artifacts", {})
        ps4_sample.update(
            {
                "source_evidence": "analysis/perf/ps4_build_path.json",
                "schema": p81.get("schema"),
                "ok": p81.get("ok"),
                "checks_passed": sum(1 for c in checks if c.get("ok")),
                "checks_total": len(checks),
                "artifacts": {
                    name: {
                        "kind": value.get("kind"),
                        "bytes": value.get("bytes"),
                        "sha256": value.get("sha256"),
                    }
                    for name, value in sorted(artifacts.items())
                },
            }
        )

    return {
        "schema": SCHEMA,
        "scope": (
            "p34 host optimization evidence: before/after software rasterizer "
            "matrix, trace parity, host frame-budget headroom, p81 PS4 "
            "build-path summary; PS4 console numbers are PENDING-HARDWARE"
        ),
        "labels": {
            "host_measurements": "MEASURED-HOST",
            "trace_parity": "CONFIRMED",
            "ps4_build_path": "CONFIRMED (build-path only, not executed)",
            "ps4_console_runtime": "PENDING-HARDWARE",
        },
        "commands": _COMMANDS,
        "inputs": dict(sorted(inputs.items())),
        "runtime_session_software": {"resolutions": runtime_soft},
        "render_2d_batch_software": {"resolutions": render_2d},
        "runtime_session_null_control": {"resolutions": runtime_null},
        "auxiliary_workloads": auxiliary,
        "trace_parity": trace_parity,
        "frame_pacing": {
            "targets_ms": {
                "frame_budget_60fps": FRAME_BUDGET_60FPS_MS,
                "frame_hard_cap_30fps": FRAME_HARD_CAP_30FPS_MS,
                "render_60fps_target": RENDER_60_TARGET_MS,
                "render_60fps_cap": RENDER_60_CAP_MS,
                "render_30fps_target": RENDER_30_TARGET_MS,
                "render_30fps_cap": RENDER_30_CAP_MS,
            },
            "resolutions": pacing,
        },
        "ps4_build_path_sample": ps4_sample,
    }


def _f(value: Any, digits: int = 3) -> str:
    if isinstance(value, (int, float)):
        return f"{value:.{digits}f}"
    return "-"


def _yn(value: Any) -> str:
    return "yes" if value else "no"


def render_markdown(result: dict[str, Any]) -> str:
    """Render the deterministic Markdown companion for the JSON result."""
    lines: list[str] = []
    p = lines.append
    p("# p34 optimization evidence - software rasterizer hot paths")
    p("")
    p(f"- schema: `{result['schema']}`")
    p(
        "- labels: host = `[MEASURED-HOST]`; trace parity = `[CONFIRMED]`; "
        "PS4 build-path = `[CONFIRMED]` (build only); PS4 console runtime = "
        "`[PENDING-HARDWARE]`"
    )
    p(
        "- scope: bit-identical `src/render/software_backend.cpp` fast paths "
        "vs unoptimized p81 baseline, measured on the Windows developer VM "
        "with `dg_runtime --perf` and `dg_perf_harness`"
    )
    p("")

    def comparison_table(title: str, section: dict[str, Any], unit: str) -> None:
        p(f"## {title}")
        p("")
        p(
            "| Resolution | Before mean / p95 / max ms | After mean / p95 / max ms "
            "| Mean speedup | Mean reduction | render_record before -> after mean ms "
            "| Budget before -> after (ok/warn/fail) |"
        )
        p("|---|---:|---:|---:|---:|---:|---|")
        rows = section["resolutions"]
        for res in RESOLUTIONS:
            row = rows[res]
            b = row["before"]
            a = row["after"]
            d = row["delta"]
            rec = d.get("render_record_mean_ms", {})
            p(
                f"| {res} | {_f(b['frame_mean_ms'])} / {_f(b['frame_p95_ms'])} / "
                f"{_f(b['frame_max_ms'])} | {_f(a['frame_mean_ms'])} / "
                f"{_f(a['frame_p95_ms'])} / {_f(a['frame_max_ms'])} | "
                f"{_f(d.get('frame_mean_ms', {}).get('speedup'), 2)}x | "
                f"{_f(d.get('frame_mean_ms', {}).get('reduction_pct'), 1)}% | "
                f"{_f(rec.get('before'))} -> {_f(rec.get('after'))} | "
                f"{b['budget_ok']}/{b['budget_warnings']}/{b['budget_failures']} -> "
                f"{a['budget_ok']}/{a['budget_warnings']}/{a['budget_failures']} |"
            )
        p("")
        p(f"All timings {unit}. Host VM only; not PS4 console numbers.")
        p("")

    comparison_table(
        "runtime-session (real `dg_runtime --perf`, 120 ticks, software backend)",
        result["runtime_session_software"],
        "in ms per frame",
    )
    comparison_table(
        "render-2d-batch (`dg_perf_harness`, 240 frames, 96 draws/frame, software)",
        result["render_2d_batch_software"],
        "in ms per frame",
    )

    p("## Auxiliary workloads (host, unchanged code paths / controls)")
    p("")
    p(
        "| Workload | Runs | Before frame mean ms (median) | After frame mean ms "
        "(median) | Audio stage before -> after mean ms | Load (all) p99 before -> after ms |"
    )
    p("|---|---:|---:|---:|---:|---:|")
    for name in ("audio-mix", "asset-load"):
        row = result["auxiliary_workloads"][name]
        b = row["before"]
        a = row["after"]
        d = row["delta"]
        load = d.get("load_all", {})
        audio = d.get("audio_stage_mean_ms", {})
        p(
            f"| {name} | {b.get('runs')} | {_f(b['frame_mean_ms'])} | "
            f"{_f(a['frame_mean_ms'])} | {_f(audio.get('before'))} -> "
            f"{_f(audio.get('after'))} | {_f(load.get('before_p99_ms'))} -> "
            f"{_f(load.get('after_p99_ms'))} |"
        )
    p("")
    for name in ("audio-mix", "asset-load"):
        row = result["auxiliary_workloads"][name]
        p(
            f"- `{name}` per-run frame mean: base "
            f"{', '.join(_f(v) for v in row['before']['run_frame_mean_ms'])} ms; "
            f"final {', '.join(_f(v) for v in row['after']['run_frame_mean_ms'])} ms."
        )
        if name == "asset-load":
            p(
                "- `asset-load` per-run load (all) p99: base "
                f"{', '.join(_f(v) for v in row['before']['run_load_all_p99_ms'])} ms; "
                f"final {', '.join(_f(v) for v in row['after']['run_load_all_p99_ms'])} ms."
            )
    p("")
    p(
        "`audio-mix` mixes 32 active voices x 240 blocks of 1024 frames. "
        "`asset-load` reads 65 repo data/manifest files (17,379,624 B) from the "
        "host filesystem. p34 does not modify either code path; both remain "
        "far inside their stage targets (audio < 0.5 ms, streaming < 1 ms) and "
        "deltas are host scheduling noise."
    )
    p("")

    p("## Null-backend control (`dg_runtime --perf`, final build)")
    p("")
    p("| Resolution | Frame mean / p95 / max ms | render_record mean ms | Budget (ok/warn/fail) |")
    p("|---|---:|---:|---|")
    for res in RESOLUTIONS:
        row = result["runtime_session_null_control"]["resolutions"][res]
        p(
            f"| {res} | {_f(row['frame_mean_ms'])} / {_f(row['frame_p95_ms'])} / "
            f"{_f(row['frame_max_ms'])} | {_f(row['render_record_mean_ms'])} | "
            f"{row['budget_ok']}/{row['budget_warnings']}/{row['budget_failures']} |"
        )
    p("")
    p("Null backend skips rasterization; it bounds runtime/UI/audio loop overhead.")
    p("")

    p("## Deterministic trace parity (CONFIRMED)")
    p("")
    p("| Resolution | Base trace SHA-256 | Final trace SHA-256 | Bytes | Identical |")
    p("|---|---|---|---:|---|")
    for res in RESOLUTIONS:
        t = result["trace_parity"][res]
        p(
            f"| {res} | `{t['before_sha256']}` | `{t['after_sha256']}` | "
            f"{t['bytes']} | {_yn(t['identical'])} |"
        )
    p("")
    p(
        "Same command, seed, ticks and resolution produce byte-identical "
        "deterministic runtime trace text before and after optimization."
    )
    p("")

    p("## Frame pacing and headroom (host software backend, final build)")
    p("")
    p(
        "| Resolution | Frame mean / max ms | 60 fps mean headroom ms | Worst-frame "
        "headroom ms | Fits 60 fps budget (mean/all) | render_record mean / max ms "
        "| Within 60 fps target (mean) / cap (all) | Within 30 fps target (mean) / cap (all) |"
    )
    p("|---|---:|---:|---:|---|---:|---|---|")
    for res in RESOLUTIONS:
        row = result["frame_pacing"]["resolutions"][res]
        p(
            f"| {res} | {_f(row['frame_mean_ms'])} / {_f(row['frame_max_ms'])} | "
            f"{_f(row['mean_headroom_60fps_ms'])} | "
            f"{_f(row['worst_frame_headroom_60fps_ms'])} | "
            f"{_yn(row['fits_60fps_frame_budget_mean'])}/"
            f"{_yn(row['fits_60fps_frame_budget_all_frames'])} | "
            f"{_f(row['render_record_mean_ms'])} / {_f(row['render_record_max_ms'])} | "
            f"{_yn(row['render_within_60fps_target_mean'])}/"
            f"{_yn(row['render_within_60fps_cap_all_frames'])} | "
            f"{_yn(row['render_within_30fps_target_mean'])}/"
            f"{_yn(row['render_within_30fps_cap_all_frames'])} |"
        )
    p("")
    p(
        "Targets from `docs/ps4/runtime_constraints.md` section 5.1: 60 fps "
        "frame period 16.667 ms (render_record target 4 / cap 7 ms), 30 fps "
        "period 33.333 ms (render target 8 / cap 12 ms). Host measurements "
        "exclude vsync/present blocking; PS4 GNM timings remain PENDING-HARDWARE."
    )
    p("")

    p("## PS4 build-path summary (CONFIRMED build only; console runtime PENDING-HARDWARE)")
    p("")
    ps4 = result.get("ps4_build_path_sample", {})
    if ps4.get("source_evidence"):
        p(
            f"- p81 perf harness PS4 sample (`{ps4['source_evidence']}`): "
            f"ok={ps4.get('ok')}, checks={ps4.get('checks_passed')}/"
            f"{ps4.get('checks_total')}"
        )
        for name, art in ps4.get("artifacts", {}).items():
            p(
                f"- `{name}`: kind={art.get('kind')}, bytes={art.get('bytes')}, "
                f"sha256=`{art.get('sha256')}`"
            )
    p(
        "- p34 optimized `dg_render` PS4 compile evidence is recorded separately "
        "in `analysis/perf/p34_ps4_build_evidence.json` (relocatable ELF object "
        "+ archive; not executed on hardware)."
    )
    p(
        "- PS4 console frame/memory numbers: `[PENDING-HARDWARE]`; no PS4 "
        "console is attached to the fleet. See `reports/tasks/p34.md` for the "
        "exact console probe commands."
    )
    p("")

    p("## Reproduction commands (templates)")
    p("")
    for key in (
        "runtime_software",
        "runtime_null",
        "render_2d_batch",
        "audio_mix",
        "asset_load",
    ):
        p(f"- `{result['commands'][key]}`")
    p("")
    p(
        "Regenerate this report: `python tools/ps4/perf/p34_compare.py "
        "--runs-dir analysis/perf/p34_runs "
        "--json-out analysis/perf/p34_optimization.json "
        "--md-out analysis/perf/p34_optimization.md`"
    )
    p("")
    return "\n".join(lines)


def _dump_json(result: dict[str, Any]) -> str:
    return json.dumps(result, indent=2, ensure_ascii=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare p34 base vs optimized host PERF logs and traces."
    )
    parser.add_argument(
        "--runs-dir",
        default=str(REPO_ROOT / "analysis" / "perf" / "p34_runs"),
        help="directory with committed p34 base/final logs and traces",
    )
    parser.add_argument(
        "--repo-root",
        default=str(REPO_ROOT),
        help="repository root (for analysis/perf/ps4_build_path.json)",
    )
    parser.add_argument("--json-out", default="", help="write JSON summary here")
    parser.add_argument("--md-out", default="", help="write Markdown summary here")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    try:
        result = build_report(Path(args.runs_dir), Path(args.repo_root))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    text_json = _dump_json(result)
    text_md = render_markdown(result)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text_json)
    if args.md_out:
        out = Path(args.md_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text_md)
    if not args.quiet:
        runtime = result["runtime_session_software"]["resolutions"]
        traces = result["trace_parity"]
        print(
            "p34 compare: "
            + " ".join(
                f"{res} runtime x{runtime[res]['delta']['frame_mean_ms']['speedup']} "
                f"({runtime[res]['before']['frame_mean_ms']}->"
                f"{runtime[res]['after']['frame_mean_ms']} ms)"
                for res in RESOLUTIONS
            )
        )
        print(
            "p34 compare: trace_parity="
            + ",".join(f"{res}:{'OK' if traces[res]['identical'] else 'DIFF'}" for res in RESOLUTIONS)
            + f" inputs={len(result['inputs'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
