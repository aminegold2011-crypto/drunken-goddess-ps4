#!/usr/bin/env python3
"""Run the p81 host performance baseline workloads and write evidence.

Runs dg_perf_harness (render-2d-batch software/null, audio-mix, asset-load)
and dg_runtime --perf (software/null) repeatedly, validates each telemetry log
with perf_report.py, checks deterministic invariants across repeats, and writes:

  <out-dir>/runs/<workload>_run<k>.log    raw telemetry logs (PERF_* records)
  <out-dir>/host_baselines.json           structured metrics + commands
  <out-dir>/host_baselines.md             human-readable baseline report

These are HOST measurements on the developer Windows VM. They validate the
harness, the real renderer/audio mixer/file IO paths on host, and the budget
gating; they are NOT PS4 hardware numbers. Console numbers remain PENDING
(docs/ps4/performance_baselines.md).
"""

from __future__ import annotations

import argparse
import ctypes
import datetime as _dt
import hashlib
import json
import os
import platform
import re
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import perf_report  # noqa: E402

SCHEMA = "dg.perf.baselines/1"
EXPECTED_STAGES = perf_report.EXPECTED_STAGES


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def host_info(build_dir: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
    }
    if sys.platform == "win32":
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                info["total_ram_bytes"] = int(status.ullTotalPhys)
            info["processor"] = os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor()
            info["os_version"] = platform.version()
        except Exception as exc:  # pragma: no cover - non-fatal host detail
            info["host_probe_error"] = str(exc)
    elif sys.platform.startswith("linux"):
        try:
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemTotal:"):
                    info["total_ram_bytes"] = int(line.split()[1]) * 1024
                    break
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.startswith("model name"):
                    info["processor"] = line.split(":", 1)[1].strip()
                    break
        except Exception as exc:  # pragma: no cover
            info["host_probe_error"] = str(exc)

    cache = build_dir / "CMakeCache.txt"
    if cache.is_file():
        for line in cache.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("CMAKE_CXX_COMPILER:"):
                compiler = line.split("=", 1)[1].strip()
                info["compiler_path"] = compiler
                try:
                    proc = subprocess.run(
                        [compiler, "--version"], capture_output=True, text=True, timeout=30
                    )
                    first = (proc.stdout or proc.stderr).splitlines()
                    if first:
                        info["compiler_version"] = first[0].strip()
                except Exception as exc:  # pragma: no cover
                    info["compiler_probe_error"] = str(exc)
                break
        for line in cache.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("CMAKE_BUILD_TYPE:"):
                info["build_type"] = line.split("=", 1)[1].strip()
                break
    return info


def exe_path(build_dir: Path, name: str) -> Path:
    candidate = build_dir / "bin" / (name + (".exe" if os.name == "nt" else ""))
    if not candidate.is_file():
        candidate = build_dir / "bin" / name
    return candidate


def stdout_kv(text: str) -> dict[str, str]:
    """Parse key=value tokens from the single summary line printed by CLIs."""
    values: dict[str, str] = {}
    for match in re.finditer(r"([A-Za-z0-9_]+)=([^\s]+)", text):
        values[match.group(1)] = match.group(2)
    return values


def extract_metrics(session: dict[str, Any], stdout: str) -> dict[str, Any]:
    memory_total = dict(session.get("memory_total", {}))
    metrics: dict[str, Any] = {
        "session": session.get("session", {}),
        "frame_summary": dict(session.get("frame_summary", {})),
        "stages": dict(session.get("stages", {})),
        "draw_summary": dict(session.get("draw_summary", {})),
        "memory_total": memory_total,
        "memory": dict(session.get("memory", {})),
        "resources": list(session.get("resources", [])),
        "load_summary": list(session.get("load_summary", [])),
        "loads": list(session.get("loads", [])),
        "budget": dict(session.get("budget", {})),
        "status": session.get("status"),
        "stdout": stdout.strip(),
    }
    return metrics


def median_value(values: list[Any]) -> Any:
    if not values:
        return None
    if all(isinstance(v, bool) for v in values):
        return all(values)
    if all(isinstance(v, int) and not isinstance(v, bool) for v in values):
        return int(statistics.median(values))
    nums = [float(v) for v in values]
    med = float(statistics.median(nums))
    if all(isinstance(v, int) for v in values) and med == int(med):
        return int(med)
    return round(med, 3)


def aggregate_values(values: list[Any]) -> dict[str, Any]:
    numeric = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return {
        "values": values,
        "median": median_value(values),
        "min": min(numeric) if numeric else None,
        "max": max(numeric) if numeric else None,
    }


def build_workloads(args: argparse.Namespace, repo_root: Path, out_dir: Path, build_dir: Path) -> list[dict[str, Any]]:
    runs_dir = out_dir / "runs"
    size = f"{args.width}x{args.height}"

    def harness_cmd(workload_args: list[str]) -> Callable[[Path], list[str]]:
        def build(log_path: Path) -> list[str]:
            exe = exe_path(build_dir, "dg_perf_harness")
            return [str(exe), *workload_args, "--telemetry-file", str(log_path)]

        return build

    def runtime_cmd(backend: str) -> Callable[[Path], list[str]]:
        def build(log_path: Path) -> list[str]:
            exe = exe_path(build_dir, "dg_runtime")
            return [
                str(exe),
                "--ticks",
                str(args.runtime_ticks),
                "--backend",
                backend,
                "--width",
                str(args.width),
                "--height",
                str(args.height),
                "--perf",
                "--telemetry-file",
                str(log_path),
            ]

        return build

    workloads: list[dict[str, Any]] = [
        {
            "name": "render_2d_batch_software",
            "description": (
                "Real dg::render::Renderer software rasterizer: 8 procedural 128x128 RGBA8 "
                "textures, 2 pipelines, 96 batched quad draws/frame in 8 texture/pipeline batches."
            ),
            "command_builder": harness_cmd(
                [
                    "--workload",
                    "render-2d-batch",
                    "--backend",
                    "software",
                    "--width",
                    str(args.width),
                    "--height",
                    str(args.height),
                    "--frames",
                    str(args.render_frames),
                    "--no-frame-lines",
                ]
            ),
            "command_template": [
                "dg_perf_harness",
                "--workload",
                "render-2d-batch",
                "--backend",
                "software",
                "--width",
                str(args.width),
                "--height",
                str(args.height),
                "--frames",
                str(args.render_frames),
                "--no-frame-lines",
                "--telemetry-file",
                "<log>",
            ],
            "invariants": lambda m: {
                "frames": m["frame_summary"].get("frames"),
                "draw_calls_total": m["draw_summary"].get("draw_calls_total"),
                "draw_calls_max": m["draw_summary"].get("draw_calls_max"),
                "tex_switches_total": m["draw_summary"].get("tex_switches_total"),
                "pipe_switches_total": m["draw_summary"].get("pipe_switches_total"),
                "over_draw_target": m["budget"].get("draw_over_target"),
                "over_tex_switch_target": m["budget"].get("tex_switch_over_target"),
            },
        },
        {
            "name": "render_2d_batch_null",
            "description": (
                "Real dg::render::Renderer null backend command tracker with the same 96-draw "
                "8-texture/2-pipeline workload (records/validates commands, no rasterization)."
            ),
            "command_builder": harness_cmd(
                [
                    "--workload",
                    "render-2d-batch",
                    "--backend",
                    "null",
                    "--width",
                    str(args.width),
                    "--height",
                    str(args.height),
                    "--frames",
                    str(args.render_frames),
                    "--no-frame-lines",
                ]
            ),
            "command_template": [
                "dg_perf_harness",
                "--workload",
                "render-2d-batch",
                "--backend",
                "null",
                "--width",
                str(args.width),
                "--height",
                str(args.height),
                "--frames",
                str(args.render_frames),
                "--no-frame-lines",
                "--telemetry-file",
                "<log>",
            ],
            "invariants": lambda m: {
                "frames": m["frame_summary"].get("frames"),
                "draw_calls_total": m["draw_summary"].get("draw_calls_total"),
                "draw_calls_max": m["draw_summary"].get("draw_calls_max"),
                "tex_switches_total": m["draw_summary"].get("tex_switches_total"),
                "pipe_switches_total": m["draw_summary"].get("pipe_switches_total"),
                "over_draw_target": m["budget"].get("draw_over_target"),
            },
        },
        {
            "name": "audio_mix",
            "description": (
                "Real dg::audio::Mixer at 48 kHz, 1024-frame stereo blocks, ~32 active voices "
                "from synthetic procedural PCM clips (NOT game audio); one block per frame."
            ),
            "command_builder": harness_cmd(
                [
                    "--workload",
                    "audio-mix",
                    "--blocks",
                    str(args.audio_blocks),
                    "--no-frame-lines",
                ]
            ),
            "command_template": [
                "dg_perf_harness",
                "--workload",
                "audio-mix",
                "--blocks",
                str(args.audio_blocks),
                "--no-frame-lines",
                "--telemetry-file",
                "<log>",
            ],
            "invariants": lambda m: {
                "frames": m["frame_summary"].get("frames"),
                "voices_added": stdout_kv(m["stdout"]).get("voices_added"),
                "peak_active_voices": stdout_kv(m["stdout"]).get("peak_active_voices"),
                "frames_rendered": stdout_kv(m["stdout"]).get("frames_rendered"),
                "max_abs_sum": stdout_kv(m["stdout"]).get("max_abs_sum"),
            },
        },
        {
            "name": "asset_load",
            "description": (
                "Real file IO: reads every committed file under data/ plus committed analysis "
                "manifests, then 64 KiB chunked stream reads of analysis/bundle/manifest.json "
                "against the 1.0 ms avg / 3.0 ms spike load budget."
            ),
            "command_builder": harness_cmd(
                [
                    "--workload",
                    "asset-load",
                    "--repo-root",
                    str(repo_root),
                    "--no-frame-lines",
                ]
            ),
            "command_template": [
                "dg_perf_harness",
                "--workload",
                "asset-load",
                "--repo-root",
                "<repo>",
                "--no-frame-lines",
                "--telemetry-file",
                "<log>",
            ],
            "invariants": lambda m: {
                "files": stdout_kv(m["stdout"]).get("files"),
                "data_bytes": stdout_kv(m["stdout"]).get("data_bytes"),
                "manifests": stdout_kv(m["stdout"]).get("manifests"),
                "stream_chunks": stdout_kv(m["stdout"]).get("stream_chunks"),
                "stream_bytes": stdout_kv(m["stdout"]).get("stream_bytes"),
                "fnv1a64": stdout_kv(m["stdout"]).get("fnv1a64"),
                "load_events": (
                    m["load_summary"][0].get("events") if m["load_summary"] else None
                ),
            },
        },
        {
            "name": "runtime_session_software",
            "description": (
                "Real dg_runtime --perf session (boot_logo state) with the software renderer, "
                + str(args.runtime_ticks)
                + " ticks at 640x360; stages instrumented around input/update/render/audio."
            ),
            "command_builder": runtime_cmd("software"),
            "command_template": [
                "dg_runtime",
                "--ticks",
                str(args.runtime_ticks),
                "--backend",
                "software",
                "--width",
                str(args.width),
                "--height",
                str(args.height),
                "--perf",
                "--telemetry-file",
                "<log>",
            ],
            "invariants": lambda m: {
                "ticks_run": stdout_kv(m["stdout"]).get("ticks_run"),
                "final_state": stdout_kv(m["stdout"]).get("final_state"),
                "score": stdout_kv(m["stdout"]).get("score"),
                "audio_blocks": stdout_kv(m["stdout"]).get("audio_blocks"),
                "trace_sha256": stdout_kv(m["stdout"]).get("trace_sha256"),
                "framebuffer_sha256": stdout_kv(m["stdout"]).get("framebuffer_sha256"),
                "boot_trace_hash": stdout_kv(m["stdout"]).get("boot_trace_hash"),
                "frames": m["frame_summary"].get("frames"),
                "draw_calls_total": m["draw_summary"].get("draw_calls_total"),
            },
        },
        {
            "name": "runtime_session_null",
            "description": (
                "Real dg_runtime --perf session with the null render backend, "
                + str(args.runtime_ticks)
                + " ticks at 640x360."
            ),
            "command_builder": runtime_cmd("null"),
            "command_template": [
                "dg_runtime",
                "--ticks",
                str(args.runtime_ticks),
                "--backend",
                "null",
                "--width",
                str(args.width),
                "--height",
                str(args.height),
                "--perf",
                "--telemetry-file",
                "<log>",
            ],
            "invariants": lambda m: {
                "ticks_run": stdout_kv(m["stdout"]).get("ticks_run"),
                "final_state": stdout_kv(m["stdout"]).get("final_state"),
                "score": stdout_kv(m["stdout"]).get("score"),
                "audio_blocks": stdout_kv(m["stdout"]).get("audio_blocks"),
                "trace_sha256": stdout_kv(m["stdout"]).get("trace_sha256"),
                "framebuffer_sha256": stdout_kv(m["stdout"]).get("framebuffer_sha256"),
                "boot_trace_hash": stdout_kv(m["stdout"]).get("boot_trace_hash"),
                "frames": m["frame_summary"].get("frames"),
                "draw_calls_total": m["draw_summary"].get("draw_calls_total"),
            },
        },
    ]
    return workloads


def aggregate_run(workload: dict[str, Any], runs: list[dict[str, Any]]) -> dict[str, Any]:
    metrics_list = [r["metrics"] for r in runs]
    agg: dict[str, Any] = {}

    # Frame summary scalars.
    for key in ("frames", "mean_ms", "min_ms", "p50_ms", "p95_ms", "p99_ms", "max_ms", "fps",
                "budget_ms", "hard_cap_ms", "over_budget", "over_hard_cap"):
        agg[f"frame_{key}"] = aggregate_values([m["frame_summary"].get(key) for m in metrics_list])

    # Stage scalars.
    for stage in EXPECTED_STAGES:
        for key in ("mean_ms", "p50_ms", "p95_ms", "p99_ms", "max_ms", "target_ms", "cap_ms",
                    "over_target", "over_cap"):
            agg[f"stage_{stage}_{key}"] = aggregate_values(
                [m["stages"].get(stage, {}).get(key) for m in metrics_list]
            )

    # Draw summary scalars.
    for key in ("draw_calls_total", "draw_calls_mean", "draw_calls_max", "tris_total",
                "tex_binds_total", "tex_switches_total", "tex_switches_mean", "tex_switches_max",
                "pipe_switches_total", "rt_switches_total", "over_draw_target", "over_draw_cap",
                "over_tex_switch_target", "over_tex_switch_cap"):
        agg[f"draw_{key}"] = aggregate_values([m["draw_summary"].get(key) for m in metrics_list])

    # Memory total scalars.
    for key in ("current_bytes", "peak_bytes", "target_bytes", "cap_bytes", "video_active",
                "over_target", "over_cap", "process_rss_bytes", "process_rss_peak_bytes",
                "process_rss_available"):
        agg[f"memory_total_{key}"] = aggregate_values(
            [m["memory_total"].get(key) for m in metrics_list]
        )

    # Memory category peaks.
    for category in perf_report.EXPECTED_MEMORY_CATEGORIES:
        for key in ("current_bytes", "peak_bytes", "target_bytes", "cap_bytes", "over_target", "over_cap"):
            agg[f"memory_{category}_{key}"] = aggregate_values(
                [m["memory"].get(category, {}).get(key) for m in metrics_list]
            )

    # Load summary (kind=all).
    for key in ("events", "bytes", "total_ms", "mean_ms", "p50_ms", "p95_ms", "p99_ms",
                "max_ms", "mean_mib_per_s", "aggregate_mib_per_s", "over_target", "over_cap"):
        agg[f"load_{key}"] = aggregate_values(
            [m["load_summary"][0].get(key) if m["load_summary"] else None for m in metrics_list]
        )

    # Budget counters.
    for key in ("ok", "warnings", "failures", "frame_over_budget", "frame_over_hard_cap",
                "stage_over_target", "stage_over_cap", "draw_over_target", "draw_over_cap",
                "tex_switch_over_target", "tex_switch_over_cap", "mem_over_target",
                "mem_over_cap", "load_over_target", "load_over_cap"):
        agg[f"budget_{key}"] = aggregate_values([m["budget"].get(key) for m in metrics_list])

    # Deterministic invariants extracted from metrics/stdout.
    invariant_values: dict[str, list[Any]] = {}
    for run in runs:
        try:
            values = workload["invariants"](run["metrics"])
        except Exception as exc:  # pragma: no cover - defensive
            values = {"_error": str(exc)}
        for key, value in values.items():
            invariant_values.setdefault(key, []).append(value)
    invariants = {
        key: {
            "values": vals,
            "all_equal": len(vals) > 0 and all(v == vals[0] for v in vals),
            "value": vals[0] if len(vals) > 0 and all(v == vals[0] for v in vals) else None,
        }
        for key, vals in invariant_values.items()
    }
    return {
        "scalars": agg,
        "invariants": invariants,
        "all_invariants_equal": all(v["all_equal"] for v in invariants.values()) if invariants else False,
    }


def md_num(value: Any, digits: int = 3) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def md_mib(num: Any) -> str:
    if num is None:
        return "-"
    try:
        return f"{float(num) / (1024 * 1024):.2f}"
    except (TypeError, ValueError):
        return "-"


def md_scalar(agg: dict[str, Any], key: str, digits: int = 3) -> str:
    item = agg.get(key)
    if not item:
        return "-"
    med = item.get("median")
    lo, hi = item.get("min"), item.get("max")
    if lo is None or hi is None:
        return md_num(med, digits)
    if lo == hi:
        return md_num(med, digits)
    return f"{md_num(med, digits)} ({md_num(lo, digits)}–{md_num(hi, digits)})"


def render_markdown(data: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Host performance baselines (p81)")
    lines.append("")
    lines.append("> **HOST-ONLY measurements.** These numbers were produced on the developer")
    lines.append("> Windows VM by `dg_perf_harness` and `dg_runtime --perf`. They validate the")
    lines.append("> p81 harness and exercise the real host renderer/mixer/file-IO paths against")
    lines.append("> the base-PS4 budgets. They are **not** PS4 console FPS or memory numbers;")
    lines.append("> console baselines remain PENDING hardware (see `docs/ps4/performance_baselines.md`).")
    lines.append("")
    host = data["host"]
    lines.append("## Host and configuration")
    lines.append("")
    lines.append(f"- generated (UTC): `{data['generated_utc']}`")
    lines.append(f"- platform: `{host.get('platform')}`  machine: `{host.get('machine')}`")
    lines.append(f"- processor: `{host.get('processor', '-')}`  logical CPUs: `{host.get('cpu_count')}`")
    if host.get("total_ram_bytes"):
        lines.append(f"- RAM: {host['total_ram_bytes'] / (1024 ** 3):.2f} GiB")
    lines.append(f"- compiler: `{host.get('compiler_version', '-')}`")
    lines.append(f"- build type: `{host.get('build_type', '-')}`  python: `{host.get('python')}`")
    cfg = data["configuration"]
    lines.append(
        f"- workload config: render_frames={cfg['render_frames']}, audio_blocks={cfg['audio_blocks']}, "
        f"runtime_ticks={cfg['runtime_ticks']}, size={cfg['width']}x{cfg['height']}, repeats={cfg['repeats']}"
    )
    lines.append(f"- overall: **{'PASS' if data['summary']['ok'] else 'FAIL'}**  "
                 f"runs={data['summary']['runs']} failed_runs={data['summary']['failed_runs']} "
                 f"budget_failed_runs={data['summary']['budget_failed_runs']} "
                 f"deterministic={data['summary']['deterministic']}")
    lines.append("- `budget_failed_runs` counts runs where a measured host value exceeded a")
    lines.append("  base-PS4 budget cap; those are reported as findings, not harness failures.")
    lines.append("")

    lines.append("## Summary across workloads (median, min–max across repeats)")
    lines.append("")
    lines.append("| workload | frames | mean ms | p50 ms | p95 ms | p99 ms | max ms | fps | budget ok | warnings | failures |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for name, wl in data["workloads"].items():
        agg = wl["aggregate"]["scalars"]
        lines.append(
            f"| `{name}` | {md_scalar(agg, 'frame_frames', 0)} | {md_scalar(agg, 'frame_mean_ms')} | "
            f"{md_scalar(agg, 'frame_p50_ms')} | {md_scalar(agg, 'frame_p95_ms')} | {md_scalar(agg, 'frame_p99_ms')} | "
            f"{md_scalar(agg, 'frame_max_ms')} | {md_scalar(agg, 'frame_fps', 2)} | {md_scalar(agg, 'budget_ok', 0)} | "
            f"{md_scalar(agg, 'budget_warnings', 0)} | {md_scalar(agg, 'budget_failures', 0)} |"
        )
    lines.append("")

    for name, wl in data["workloads"].items():
        agg = wl["aggregate"]["scalars"]
        lines.append(f"## `{name}`")
        lines.append("")
        lines.append(wl["description"])
        lines.append("")
        lines.append(f"- command template: `{' '.join(wl['command_template'])}`")
        lines.append(f"- repeats: {wl['repeats']}  all invariants equal: **{wl['aggregate']['all_invariants_equal']}**")
        lines.append("")
        lines.append("### Frame time")
        lines.append("")
        lines.append("| metric | value (median, min–max) |")
        lines.append("|---|---:|")
        for label, key, digits in (
            ("frames", "frame_frames", 0),
            ("mean ms", "frame_mean_ms", 3),
            ("min ms", "frame_min_ms", 3),
            ("p50 ms", "frame_p50_ms", 3),
            ("p95 ms", "frame_p95_ms", 3),
            ("p99 ms", "frame_p99_ms", 3),
            ("max ms", "frame_max_ms", 3),
            ("fps", "frame_fps", 2),
            ("budget ms", "frame_budget_ms", 3),
            ("hard cap ms", "frame_hard_cap_ms", 3),
            ("over budget", "frame_over_budget", 0),
            ("over hard cap", "frame_over_hard_cap", 0),
        ):
            lines.append(f"| {label} | {md_scalar(agg, key, digits)} |")
        lines.append("")
        lines.append("### Frame stages")
        lines.append("")
        lines.append("| stage | mean ms | p50 ms | p95 ms | p99 ms | max ms | target ms | cap ms | over target | over cap |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for stage in EXPECTED_STAGES:
            p = f"stage_{stage}_"
            lines.append(
                f"| {stage} | {md_scalar(agg, p + 'mean_ms')} | {md_scalar(agg, p + 'p50_ms')} | "
                f"{md_scalar(agg, p + 'p95_ms')} | {md_scalar(agg, p + 'p99_ms')} | {md_scalar(agg, p + 'max_ms')} | "
                f"{md_scalar(agg, p + 'target_ms')} | {md_scalar(agg, p + 'cap_ms')} | "
                f"{md_scalar(agg, p + 'over_target', 0)} | {md_scalar(agg, p + 'over_cap', 0)} |"
            )
        lines.append("")
        lines.append("### Draw / command counters")
        lines.append("")
        lines.append("| metric | value |")
        lines.append("|---|---:|")
        for label, key, digits in (
            ("draw calls total", "draw_draw_calls_total", 0),
            ("draw calls mean/frame", "draw_draw_calls_mean", 3),
            ("draw calls max/frame", "draw_draw_calls_max", 0),
            ("triangles total", "draw_tris_total", 0),
            ("texture binds total", "draw_tex_binds_total", 0),
            ("texture switches total", "draw_tex_switches_total", 0),
            ("pipeline switches total", "draw_pipe_switches_total", 0),
            ("render-target switches total", "draw_rt_switches_total", 0),
            ("frames over draw target (400)", "draw_over_draw_target", 0),
            ("frames over draw cap (1000)", "draw_over_draw_cap", 0),
            ("frames over tex-switch target (128)", "draw_over_tex_switch_target", 0),
            ("frames over tex-switch cap (256)", "draw_over_tex_switch_cap", 0),
        ):
            lines.append(f"| {label} | {md_scalar(agg, key, digits)} |")
        lines.append("")
        lines.append("### Memory accounting (base_ps4_8gb budget profile)")
        lines.append("")
        lines.append("| category | current MiB | peak MiB | target MiB | cap MiB | over target | over cap |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for category in perf_report.EXPECTED_MEMORY_CATEGORIES:
            p = f"memory_{category}_"
            lines.append(
                f"| {category} | {md_mib(agg[p + 'current_bytes']['median'])} | {md_mib(agg[p + 'peak_bytes']['median'])} | "
                f"{md_mib(agg[p + 'target_bytes']['median'])} | {md_mib(agg[p + 'cap_bytes']['median'])} | "
                f"{md_scalar(agg, p + 'over_target', 0)} | {md_scalar(agg, p + 'over_cap', 0)} |"
            )
        mt = agg
        lines.append(
            f"| **total** | **{md_mib(mt['memory_total_current_bytes']['median'])}** | "
            f"**{md_mib(mt['memory_total_peak_bytes']['median'])}** | "
            f"{md_mib(mt['memory_total_target_bytes']['median'])} | {md_mib(mt['memory_total_cap_bytes']['median'])} | "
            f"{md_scalar(mt, 'memory_total_over_target', 0)} | {md_scalar(mt, 'memory_total_over_cap', 0)} |"
        )
        lines.append("")
        lines.append(
            f"- process RSS: peak median {md_mib(mt['memory_total_process_rss_peak_bytes']['median'])} MiB "
            f"(available={md_scalar(mt, 'memory_total_process_rss_available', 0)}); "
            f"video_active={md_scalar(mt, 'memory_total_video_active', 0)}"
        )
        lines.append("")
        if wl["runs"] and wl["runs"][0]["metrics"].get("resources"):
            lines.append("### Resource ledger")
            lines.append("")
            lines.append("| resource | items | MiB | target MiB | cap MiB | over target | over cap |")
            lines.append("|---|---:|---:|---:|---:|---:|---:|")
            for res in wl["runs"][0]["metrics"]["resources"]:
                lines.append(
                    f"| {res.get('kind')} | {res.get('items')} | {md_mib(res.get('bytes'))} | "
                    f"{md_mib(res.get('target_bytes'))} | {md_mib(res.get('cap_bytes'))} | "
                    f"{res.get('over_target')} | {res.get('over_cap')} |"
                )
            lines.append("")
        if wl["runs"] and wl["runs"][0]["metrics"].get("load_summary"):
            ls_src = wl["runs"][0]["metrics"]["load_summary"][0]
            lines.append("### Load / stream summary")
            lines.append("")
            lines.append("| kind | events | bytes | total ms | mean ms | p95 ms | max ms | mean MiB/s | aggregate MiB/s | over target | over cap |")
            lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
            lines.append(
                f"| {ls_src.get('kind')} | {md_scalar(agg, 'load_events', 0)} | {md_scalar(agg, 'load_bytes', 0)} | "
                f"{md_scalar(agg, 'load_total_ms')} | {md_scalar(agg, 'load_mean_ms')} | {md_scalar(agg, 'load_p95_ms')} | "
                f"{md_scalar(agg, 'load_max_ms')} | {md_scalar(agg, 'load_mean_mib_per_s', 2)} | "
                f"{md_scalar(agg, 'load_aggregate_mib_per_s', 2)} | {md_scalar(agg, 'load_over_target', 0)} | "
                f"{md_scalar(agg, 'load_over_cap', 0)} |"
            )
            lines.append("")
            lines.append(
                f"Budgeted events: {ls_src.get('budgeted_events')} (stream chunk cap 64 KiB); "
                f"events over target={md_scalar(agg, 'load_over_target', 0)}, over cap={md_scalar(agg, 'load_over_cap', 0)}."
            )
            lines.append("")
        lines.append("### Budget verdict counters")
        lines.append("")
        lines.append("| counter | value |")
        lines.append("|---|---:|")
        for key in ("ok", "warnings", "failures", "frame_over_budget", "frame_over_hard_cap",
                    "stage_over_target", "stage_over_cap", "draw_over_target", "draw_over_cap",
                    "tex_switch_over_target", "tex_switch_over_cap", "mem_over_target",
                    "mem_over_cap", "load_over_target", "load_over_cap"):
            lines.append(f"| {key} | {md_scalar(agg, 'budget_' + key, 0)} |")
        lines.append("")
        lines.append("### Determinism invariants across repeats")
        lines.append("")
        lines.append("| invariant | value | all repeats equal |")
        lines.append("|---|---|---|")
        for key, inv in wl["aggregate"]["invariants"].items():
            lines.append(f"| `{key}` | `{inv.get('value')}` | {inv.get('all_equal')} |")
        lines.append("")
        lines.append("### Run logs")
        lines.append("")
        for run in wl["runs"]:
            lines.append(
                f"- repeat {run['repeat']}: `{run['log']}` sha256=`{run['log_sha256']}` "
                f"frames={run['metrics']['frame_summary'].get('frames')} "
                f"mean_ms={run['metrics']['frame_summary'].get('mean_ms')} "
                f"status={run['status']}"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description="Run p81 host performance baseline workloads.")
    parser.add_argument(
        "--build-dir",
        default=str(repo_root.parent / "build-p81"),
        help="CMake host build directory (default: sibling build-p81 next to the repo)",
    )
    parser.add_argument("--out-dir", default=str(repo_root / "analysis" / "perf"), help="evidence output directory")
    parser.add_argument("--repeats", type=int, default=3, help="repeats per workload (default 3)")
    parser.add_argument("--render-frames", type=int, default=240)
    parser.add_argument("--audio-blocks", type=int, default=240)
    parser.add_argument("--runtime-ticks", type=int, default=120)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=360)
    parser.add_argument(
        "--workload",
        action="append",
        default=None,
        help="run only the named workload(s); may be repeated",
    )
    args = parser.parse_args(argv)
    if args.repeats < 1:
        print("run_perf_baseline: --repeats must be >= 1", file=sys.stderr)
        return 2

    build_dir = Path(args.build_dir).resolve()
    out_dir = Path(args.out_dir).resolve()
    runs_dir = out_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

    workloads = build_workloads(args, repo_root, out_dir, build_dir)
    if args.workload:
        wanted = set(args.workload)
        known = {w["name"] for w in workloads}
        unknown = wanted - known
        if unknown:
            print(f"run_perf_baseline: unknown workload(s): {sorted(unknown)}", file=sys.stderr)
            return 2
        workloads = [w for w in workloads if w["name"] in wanted]

    result: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "scope": "host-only developer VM measurements; NOT PS4 console numbers",
        "host": host_info(build_dir),
        "configuration": {
            "repeats": args.repeats,
            "render_frames": args.render_frames,
            "audio_blocks": args.audio_blocks,
            "runtime_ticks": args.runtime_ticks,
            "width": args.width,
            "height": args.height,
        },
        "workloads": {},
        "summary": {},
    }

    failed_runs = 0
    budget_failed_runs = 0
    total_runs = 0
    all_deterministic = True
    for wl in workloads:
        name = wl["name"]
        exe_check = None
        cmd_probe = wl["command_builder"](runs_dir / f"{name}_probe.log")
        exe_check = Path(cmd_probe[0])
        if not exe_check.is_file():
            print(f"run_perf_baseline: missing executable {exe_check} (build first)", file=sys.stderr)
            return 2
        runs: list[dict[str, Any]] = []
        for repeat in range(1, args.repeats + 1):
            log_path = runs_dir / f"{name}_run{repeat}.log"
            if log_path.exists():
                log_path.unlink()
            cmd = wl["command_builder"](log_path)
            started = _dt.datetime.now(_dt.timezone.utc)
            proc = subprocess.run(
                cmd, cwd=str(repo_root), capture_output=True, text=True, timeout=600
            )
            elapsed_ms = round(
                (_dt.datetime.now(_dt.timezone.utc) - started).total_seconds() * 1000.0, 1
            )
            total_runs += 1
            entry: dict[str, Any] = {
                "repeat": repeat,
                "command": cmd,
                "returncode": proc.returncode,
                "wall_ms": elapsed_ms,
                "stdout": (proc.stdout or "").strip(),
                "stderr_tail": (proc.stderr or "").strip()[-2000:],
                "log": str(log_path.relative_to(repo_root)).replace("\\", "/")
                if log_path.is_relative_to(repo_root)
                else str(log_path),
                "status": "fail",
                "metrics": {},
                "report_errors": [],
                "report_budget_errors": [],
                "structural_errors": [],
                "budget_failed": False,
                "structural_ok": False,
            }
            if log_path.is_file():
                entry["log_sha256"] = file_sha256(log_path)
                report = perf_report.analyze_file(log_path)
                entry["report_errors"] = list(report.get("structural_errors", []))
                entry["report_budget_errors"] = list(report.get("budget_errors", []))
                if report["sessions"]:
                    # Single-workload runs emit exactly one session; keep others in errors.
                    if len(report["sessions"]) != 1:
                        entry["report_errors"].append(
                            f"expected 1 session per run log, found {len(report['sessions'])}"
                        )
                    session = report["sessions"][0]
                    entry["metrics"] = extract_metrics(session, proc.stdout or "")
                    entry["status"] = session.get("status", "fail")
                    entry["structural_errors"] = list(session.get("structural_errors", []))
                    entry["budget_failed"] = bool(session.get("budget_failed", False))
                else:
                    entry["report_errors"].append("no sessions in log")
            else:
                entry["report_errors"].append("telemetry log was not written")
                entry["log_sha256"] = None
            entry["structural_ok"] = (
                proc.returncode == 0
                and not entry["structural_errors"]
                and not entry["report_errors"]
                and bool(entry["metrics"])
            )
            if not entry["structural_ok"]:
                failed_runs += 1
                entry["status"] = "fail"
            elif entry["budget_failed"]:
                budget_failed_runs += 1
            runs.append(entry)
            print(
                f"[{name}] run {repeat}/{args.repeats}: rc={proc.returncode} "
                f"status={entry['status']} structural_ok={entry['structural_ok']} "
                f"budget_failed={entry['budget_failed']} wall_ms={elapsed_ms} log={entry['log']}",
                file=sys.stderr,
            )

        aggregate = aggregate_run(wl, runs)
        all_deterministic = all_deterministic and aggregate["all_invariants_equal"]
        wl_ok = all(r["structural_ok"] for r in runs) and aggregate["all_invariants_equal"]
        result["workloads"][name] = {
            "description": wl["description"],
            "command_template": wl["command_template"],
            "repeats": args.repeats,
            "all_ok": wl_ok,
            "runs": runs,
            "aggregate": aggregate,
        }

    result["summary"] = {
        "ok": failed_runs == 0 and all_deterministic,
        "workloads": len(result["workloads"]),
        "runs": total_runs,
        "failed_runs": failed_runs,
        "budget_failed_runs": budget_failed_runs,
        "runs_within_budget": total_runs - budget_failed_runs,
        "deterministic": all_deterministic,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "host_baselines.json"
    md_path = out_dir / "host_baselines.md"
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    md_path.write_text(render_markdown(result), encoding="utf-8", newline="\n")
    print(
        f"run_perf_baseline: wrote {json_path} ({json_path.stat().st_size} B) and "
        f"{md_path} ({md_path.stat().st_size} B); ok={result['summary']['ok']} "
        f"failed_runs={failed_runs} budget_failed_runs={budget_failed_runs} "
        f"deterministic={all_deterministic}",
        file=sys.stderr,
    )
    return 0 if result["summary"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
