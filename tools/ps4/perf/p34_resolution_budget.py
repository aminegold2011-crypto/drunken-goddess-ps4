#!/usr/bin/env python3
"""p34 helper: PS4 resolution, frame-pacing and buffer-budget model.

Additive to the p81 performance harness (`src/perf`, `tools/ps4/perf/`). It
does not touch p81 files; it consumes their committed derived evidence:

  * analysis/perf/host_baselines.json          (p81 host measurements)
  * analysis/perf/memory_footprint_model.json  (p81 budget + asset footprint)
  * analysis/video/prepared_movies_manifest.json
  * analysis/audio/extracted_manifest.json
  * analysis/perf/p34_agent34_frame_samples.json (compact per-frame series
    extracted from real `dg_runtime --perf` telemetry logs; --extract-frames)

and models the base-PS4 (8 GiB unified, 5.0 GiB game pool) budgets for the
four pacing targets 1280x720@60, 1280x720@30, 1920x1080@60, 1920x1080@30:

  1. render-target memory per resolution (RGBA8 scanout ring, D24S8 depth,
     UI compose, optional separate scene RT) against render_targets 40/64 MiB;
  2. AudioOut ring buffer memory/latency (S16LE 48 kHz stereo, 256/512/1024
     frame blocks, 2-8 block rings) and audio sub-budget composition against
     audio 48/64 MiB; BGM/voice streaming ring capacity;
  3. video decode ring (NV12 frames x slots) against video 96/128 MiB, plus
     prepared-movie bitrate / buffer-ahead / HDD-read share;
  4. texture streaming pool residency and upload-slot budget;
  5. frame-time stage budgets at 60 and 30 fps (docs/ps4/runtime_constraints.md
     sections 3, 4.1-4.3, 5.1) and a vsync-locked frame-pacing simulation over
     the real host per-frame runtime series, both as measured at 640x360 and
     projected to 720p/1080p by linear pixel scaling of the measured host
     software-rasterizer `render_record` stage (explicit MODEL label);
  6. an analytical PS4 GPU draw-submission / fill-bandwidth budget using the
     public base-PS4 specs and the ps4-kit draw cost cited in the docs.

Evidence labels used in the outputs:

  [CONFIRMED]  arithmetic over committed manifests / compiled budget profile.
  [MEASURED-HOST] real host telemetry measurements (not PS4 console numbers).
  [MODEL]      documented analytical projection with explicit assumptions.
  [PENDING-HARDWARE] requires a real PS4 console run; never claimed here.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Iterable

SCHEMA = "dg.perf.p34_resolution_budget/1"
FRAME_SAMPLES_SCHEMA = "dg.perf.p34_frame_samples/1"
RESOLUTION_SAMPLES_SCHEMA = "dg.perf.p34_resolution_samples/1"

MIB = 1024 * 1024
GIB = 1024 * MIB

CONSOLE_MEMORY_TOTAL_BYTES = 8 * GIB
GAME_POOL_BYTES = 5 * GIB
FRAME_BUDGET_MS = 16.667
FRAME_HARD_CAP_MS = 33.333

# docs/ps4/runtime_constraints.md section 3 (base PS4 1080p profile).
CATEGORY_BUDGETS_MIB: dict[str, tuple[int, int]] = {
    "executable": (96, 160),
    "runtime": (48, 96),
    "gpu_driver": (160, 256),
    "render_targets": (40, 64),
    "textures": (768, 1024),
    "geometry": (192, 256),
    "audio": (48, 64),
    "video": (96, 128),
    "gameplay": (192, 256),
    "streaming": (96, 128),
    "file_cache": (32, 64),
}
TOTAL_VIDEO_ACTIVE_TARGET_MIB = 1768
TOTAL_VIDEO_ACTIVE_CAP_MIB = 2496
TOTAL_NO_VIDEO_TARGET_MIB = 1672
TOTAL_NO_VIDEO_CAP_MIB = 2368

DRAW_CALLS_TARGET = 400
DRAW_CALLS_HARD_CAP = 1000
TEX_SWITCHES_TARGET = 128
TEX_SWITCHES_CAP = 256

# Public base-PS4 specs from docs/ps4/runtime_constraints.md section 1/2.3.
GPU_SPECS = {
    "compute_units": 18,
    "shader_cores": 1152,
    "tflops_fp32": 1.843,
    "tmus": 72,
    "rops": 32,
    "clock_mhz": 800,
    "memory_bandwidth_gbs": 176.0,
    "memory_total_bytes": CONSOLE_MEMORY_TOTAL_BYTES,
    "game_pool_bytes": GAME_POOL_BYTES,
    "hdd_sustained_target_mb_s": 20.0,
}
# ps4-kit RADV public measurement cited in runtime_constraints.md section 2.3.
RADOV_US_PER_DRAW = 6.2
RADOV_US_PER_CMD_DRAW = 2.0

RESOLUTIONS: tuple[tuple[int, int, str], ...] = (
    (1280, 720, "720p"),
    (1920, 1080, "1080p"),
)
PACING_TARGETS: tuple[tuple[int, int, int], ...] = (
    (1280, 720, 60),
    (1280, 720, 30),
    (1920, 1080, 60),
    (1920, 1080, 30),
)

AUDIO_SAMPLE_RATE = 48_000
AUDIO_CHANNELS = 2
AUDIO_BYTES_PER_SAMPLE = 2  # S16LE
AUDIO_BYTES_PER_FRAME = AUDIO_CHANNELS * AUDIO_BYTES_PER_SAMPLE
AUDIO_BLOCK_FRAMES = (256, 512, 1024)
AUDIO_RING_DEPTHS = (2, 3, 4, 6, 8)
AUDIO_COMPRESSED_BITRATE_BPS = (128_000, 160_000, 320_000)

# docs/ps4/runtime_constraints.md section 4.2 sub-budgets (MiB target/cap).
AUDIO_SUBBUDGETS_MIB: tuple[tuple[str, int, int], ...] = (
    ("sfx_preload_pool", 24, 32),
    ("bgm_voice_streaming_rings", 16, 24),
    ("mixer_working_buffers", 4, 8),
)

NV12_BYTES_PER_PIXEL_NUM = 3
NV12_BYTES_PER_PIXEL_DEN = 2
VIDEO_RING_SLOTS = (4, 8, 12, 16)

TEXTURE_UPLOAD_EXAMPLE = {"format": "BC7", "width": 2048, "height": 2048, "mips_pct": 33}


def r6(value: float) -> float:
    return round(float(value), 6)


def mib_bytes(mib: float) -> int:
    return int(round(mib * MIB))


def sha256_file(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _percentile(sorted_values: list[float], pct: float) -> float:
    """Nearest-rank percentile (same convention as p81 TimingStats)."""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = max(1, math.ceil(pct / 100.0 * len(sorted_values)))
    return sorted_values[min(rank, len(sorted_values)) - 1]


def _summarize(values: Iterable[float]) -> dict[str, Any]:
    vals = [float(v) for v in values]
    if not vals:
        return {"count": 0, "mean": 0.0, "min": 0.0, "p50": 0.0, "p95": 0.0, "p99": 0.0, "max": 0.0}
    ordered = sorted(vals)
    return {
        "count": len(vals),
        "mean": r6(sum(vals) / len(vals)),
        "min": r6(ordered[0]),
        "p50": r6(_percentile(ordered, 50)),
        "p95": r6(_percentile(ordered, 95)),
        "p99": r6(_percentile(ordered, 99)),
        "max": r6(ordered[-1]),
    }


# ---------------------------------------------------------------------------
# Budget profile cross-check
# ---------------------------------------------------------------------------


def build_budget_profile(footprint: dict[str, Any] | None) -> dict[str, Any]:
    categories: dict[str, dict[str, int]] = {}
    for name, (target_mib, cap_mib) in CATEGORY_BUDGETS_MIB.items():
        categories[name] = {
            "target_mib": target_mib,
            "cap_mib": cap_mib,
            "target_bytes": mib_bytes(target_mib),
            "cap_bytes": mib_bytes(cap_mib),
        }
    target_sum = sum(row["target_bytes"] for row in categories.values())
    cap_sum = sum(row["cap_bytes"] for row in categories.values())
    video_target = categories["video"]["target_bytes"]
    video_cap = categories["video"]["cap_bytes"]
    profile = {
        "name": "base_ps4_8gb",
        "source": "docs/ps4/runtime_constraints.md sections 3, 4.1-4.3, 5.1; "
        "mirrors dg::perf::base_ps4_budget_profile (src/perf/perf_harness.cpp)",
        "console_memory_total_bytes": CONSOLE_MEMORY_TOTAL_BYTES,
        "game_pool_bytes": GAME_POOL_BYTES,
        "frame_budget_ms": FRAME_BUDGET_MS,
        "frame_hard_cap_ms": FRAME_HARD_CAP_MS,
        "draw_calls_target": DRAW_CALLS_TARGET,
        "draw_calls_hard_cap": DRAW_CALLS_HARD_CAP,
        "texture_switches_target": TEX_SWITCHES_TARGET,
        "texture_switches_hard_cap": TEX_SWITCHES_CAP,
        "categories": categories,
        "totals": {
            "video_active_target_bytes": target_sum,
            "video_active_cap_bytes": cap_sum,
            "no_video_target_bytes": target_sum - video_target,
            "no_video_cap_bytes": cap_sum - video_cap,
            "game_pool_headroom_video_active_target_bytes": GAME_POOL_BYTES - target_sum,
            "game_pool_headroom_no_video_target_bytes": GAME_POOL_BYTES - (target_sum - video_target),
        },
        "footprint_model_totals_match": None,
    }
    if footprint is not None:
        fp = footprint.get("budget_profile", {})
        fp_cats = fp.get("categories", {})
        mismatches: list[str] = []
        for name, row in categories.items():
            other = fp_cats.get(name, {})
            if int(other.get("target_bytes", -1)) != row["target_bytes"]:
                mismatches.append(f"{name}.target_bytes")
            if int(other.get("cap_bytes", -1)) != row["cap_bytes"]:
                mismatches.append(f"{name}.cap_bytes")
        totals = fp.get("totals", {})
        expect = {
            "video_active": (target_sum, cap_sum),
            "video_inactive": (target_sum - video_target, cap_sum - video_cap),
        }
        for key, (tgt, cap) in expect.items():
            row = totals.get(key, {})
            if int(row.get("target_bytes", -1)) != tgt:
                mismatches.append(f"totals.{key}.target_bytes")
            if int(row.get("cap_bytes", -1)) != cap:
                mismatches.append(f"totals.{key}.cap_bytes")
        profile["footprint_model_totals_match"] = not mismatches
        profile["footprint_model_mismatches"] = mismatches
    return profile


# ---------------------------------------------------------------------------
# Resolution / render-target model
# ---------------------------------------------------------------------------


def build_resolution_profile(width: int, height: int, label: str, profile: dict[str, Any]) -> dict[str, Any]:
    pixels = width * height
    rgba8 = pixels * 4
    depth = pixels * 4  # D24S8
    nv12 = pixels * NV12_BYTES_PER_PIXEL_NUM // NV12_BYTES_PER_PIXEL_DEN
    r8 = pixels
    rt_target = profile["categories"]["render_targets"]["target_bytes"]
    rt_cap = profile["categories"]["render_targets"]["cap_bytes"]
    # Section 3: "3 x RGBA8 1920x1080 = 23.7 MiB + depth ~8 MiB + UI/compose
    # ~8 MiB. No MSAA by default."  -> 3 scanout RGBA8 + UI/compose RGBA8 + depth.
    layout_ui = 3 * rgba8 + rgba8 + depth
    # If a separate 3D scene RT is added on top of the scanout ring + UI compose.
    layout_scene = layout_ui + rgba8
    return {
        "label": label,
        "width": width,
        "height": height,
        "pixels": pixels,
        "megapixels": r6(pixels / 1_000_000.0),
        "rgba8_frame_bytes": rgba8,
        "depth24s8_frame_bytes": depth,
        "nv12_frame_bytes": nv12,
        "r8_frame_bytes": r8,
        "render_targets_target_bytes": rt_target,
        "render_targets_cap_bytes": rt_cap,
        "layouts": {
            "scanout_2x_rgba8_bytes": 2 * rgba8,
            "scanout_3x_rgba8_bytes": 3 * rgba8,
            "ui_compose_rgba8_bytes": rgba8,
            "depth_d24s8_bytes": depth,
            "scene_rt_rgba8_bytes": rgba8,
            "three_scanout_ui_depth": {
                "description": "3x RGBA8 scanout + 1x UI/compose RGBA8 + D24S8 depth "
                "(docs section 3 1080p render-target composition)",
                "bytes": layout_ui,
                "mib": r6(layout_ui / MIB),
                "over_target": layout_ui > rt_target,
                "over_cap": layout_ui > rt_cap,
                "headroom_to_target_bytes": rt_target - layout_ui,
                "headroom_to_cap_bytes": rt_cap - layout_ui,
            },
            "three_scanout_ui_depth_scene_rt": {
                "description": "previous layout + separate 3D scene RGBA8 RT",
                "bytes": layout_scene,
                "mib": r6(layout_scene / MIB),
                "over_target": layout_scene > rt_target,
                "over_cap": layout_scene > rt_cap,
                "headroom_to_target_bytes": rt_target - layout_scene,
                "headroom_to_cap_bytes": rt_cap - layout_scene,
            },
        },
        "headroom_bytes": {
            "rgba8_buffers_within_target": rt_target // rgba8,
            "rgba8_buffers_within_cap": rt_cap // rgba8,
        },
    }


# ---------------------------------------------------------------------------
# AudioOut ring buffer model
# ---------------------------------------------------------------------------


def build_audio_model(profile: dict[str, Any], audio_manifest: dict[str, Any] | None, footprint: dict[str, Any] | None) -> dict[str, Any]:
    block_rows: list[dict[str, Any]] = []
    for block in AUDIO_BLOCK_FRAMES:
        block_bytes = block * AUDIO_BYTES_PER_FRAME
        block_ms = block * 1000.0 / AUDIO_SAMPLE_RATE
        for depth in AUDIO_RING_DEPTHS:
            block_rows.append(
                {
                    "block_frames": block,
                    "block_bytes": block_bytes,
                    "block_ms": r6(block_ms),
                    "ring_depth": depth,
                    "ring_bytes": block_bytes * depth,
                    "ring_kib": r6(block_bytes * depth / 1024.0),
                    "latency_ms": r6(block_ms * depth),
                    "jitter_tolerance_ms": r6(block_ms * (depth - 1)),
                    "mixer_deadline_ms_60fps": r6(1000.0 / 60.0),
                }
            )
    recommended = next(
        row for row in block_rows if row["block_frames"] == 1024 and row["ring_depth"] == 4
    )
    min_latency = next(
        row for row in block_rows if row["block_frames"] == 512 and row["ring_depth"] == 4
    )
    subbudgets = []
    sub_target_sum = 0
    sub_cap_sum = 0
    for name, target_mib, cap_mib in AUDIO_SUBBUDGETS_MIB:
        sub_target_sum += target_mib * MIB
        sub_cap_sum += cap_mib * MIB
        subbudgets.append(
            {
                "name": name,
                "target_mib": target_mib,
                "cap_mib": cap_mib,
                "target_bytes": target_mib * MIB,
                "cap_bytes": cap_mib * MIB,
            }
        )
    audio_target = profile["categories"]["audio"]["target_bytes"]
    audio_cap = profile["categories"]["audio"]["cap_bytes"]
    total_with_ring = sub_target_sum + recommended["ring_bytes"]

    pcm_bytes_per_s = AUDIO_SAMPLE_RATE * AUDIO_BYTES_PER_FRAME
    streaming_ring_target = mib_bytes(16)
    streaming_ring_cap = mib_bytes(24)
    stream_capacity = {
        "ring_target_bytes": streaming_ring_target,
        "ring_cap_bytes": streaming_ring_cap,
        "pcm_equivalent_seconds_at_target": r6(streaming_ring_target / pcm_bytes_per_s),
        "read_chunk_kib": 64,
        "seconds_per_64kib_read": {},
        "reads_per_second_per_stream": {},
        "reads_per_second_4_streams": {},
    }
    for bps in AUDIO_COMPRESSED_BITRATE_BPS:
        byte_rate = bps / 8.0
        key = f"{bps // 1000}kbps"
        seconds_per_chunk = (64 * 1024) / byte_rate
        reads_per_s = byte_rate / (64 * 1024)
        stream_capacity["seconds_per_64kib_read"][key] = r6(seconds_per_chunk)
        stream_capacity["reads_per_second_per_stream"][key] = r6(reads_per_s)
        stream_capacity["reads_per_second_4_streams"][key] = r6(reads_per_s * 4)

    manifest_audio = None
    if audio_manifest is not None:
        summary = audio_manifest.get("summary", {})
        manifest_audio = {
            "file_count": summary.get("file_count"),
            "total_bytes": summary.get("total_bytes"),
            "total_duration_seconds": r6(summary.get("total_duration_seconds", 0.0)),
            "pcm_bytes_per_second": pcm_bytes_per_s,
            "pcm_equivalent_seconds_all_assets": r6(
                float(summary.get("total_bytes", 0)) / pcm_bytes_per_s
            ),
            "bundled_preload_pool_must_not_hold_all": (summary.get("total_bytes", 0) > audio_cap),
        }
        by_category = summary.get("by_category", {})
        manifest_audio["by_category"] = {
            cat: {
                "files": row.get("files"),
                "bytes": row.get("bytes"),
                "duration_seconds": r6(row.get("duration_seconds", 0.0)),
                "pcm_bytes_per_second_if_streamed": pcm_bytes_per_s,
            }
            for cat, row in sorted(by_category.items())
        }

    footprint_audio = None
    if footprint is not None:
        cm = footprint.get("category_model", {}).get("audio", {})
        total_audio = cm.get("total_audio_bytes")
        footprint_audio = {
            "all_resident_status": cm.get("all_resident_status"),
            "total_audio_bytes": total_audio,
            "total_audio_mib": cm.get("total_audio_mib"),
            "ondemand_residency_bytes": cm.get("ondemand_residency_bytes"),
            "stream_residency_bytes": cm.get("stream_residency_bytes"),
            "forced_preload_bytes": cm.get("forced_preload_bytes"),
            "forced_preload_mib": cm.get("forced_preload_mib"),
            "largest_single_audio": cm.get("largest_single_audio"),
            "needs_streaming": cm.get("needs_streaming"),
            "headroom_to_target_bytes": cm.get("headroom_to_target_bytes"),
        }
        if isinstance(total_audio, (int, float)) and audio_cap > 0:
            footprint_audio["all_resident_multiple_of_cap"] = r6(total_audio / audio_cap)
        if isinstance(total_audio, (int, float)) and audio_target > 0:
            footprint_audio["all_resident_multiple_of_target"] = r6(total_audio / audio_target)

    return {
        "format": {
            "sample_rate_hz": AUDIO_SAMPLE_RATE,
            "channels": AUDIO_CHANNELS,
            "sample_format": "S16LE signed 16-bit little-endian",
            "bytes_per_frame": AUDIO_BYTES_PER_FRAME,
            "pcm_bytes_per_second": pcm_bytes_per_s,
        },
        "block_and_ring_table": block_rows,
        "recommended": {
            "description": "docs section 4.2: 1024 frames (21.33 ms) per block, 3-4 block ring",
            "block_frames": 1024,
            "ring_depth": 4,
            "ring_bytes": recommended["ring_bytes"],
            "latency_ms": recommended["latency_ms"],
            "jitter_tolerance_ms": recommended["jitter_tolerance_ms"],
            "ring_share_of_audio_target_pct": r6(100.0 * recommended["ring_bytes"] / audio_target),
        },
        "low_latency_alternative": {
            "block_frames": 512,
            "ring_depth": 4,
            "ring_bytes": min_latency["ring_bytes"],
            "latency_ms": min_latency["latency_ms"],
            "jitter_tolerance_ms": min_latency["jitter_tolerance_ms"],
        },
        "subbudgets": subbudgets,
        "subbudget_sum_target_bytes": sub_target_sum,
        "subbudget_sum_cap_bytes": sub_cap_sum,
        "subbudget_plus_ring_target_bytes": total_with_ring,
        "subbudget_plus_ring_cap_bytes": sub_cap_sum + recommended["ring_bytes"],
        "category_target_bytes": audio_target,
        "category_cap_bytes": audio_cap,
        "headroom_after_subbudgets_target_bytes": audio_target - sub_target_sum,
        "headroom_after_ring_target_bytes": audio_target - total_with_ring,
        "streaming_ring_capacity": stream_capacity,
        "audio_manifest": manifest_audio,
        "footprint_audio": footprint_audio,
    }


# ---------------------------------------------------------------------------
# Video decode ring / prepared movie model
# ---------------------------------------------------------------------------


def build_video_model(profile: dict[str, Any], movies_manifest: dict[str, Any] | None) -> dict[str, Any]:
    video_target = profile["categories"]["video"]["target_bytes"]
    video_cap = profile["categories"]["video"]["cap_bytes"]
    ring_table: list[dict[str, Any]] = []
    for width, height, label in RESOLUTIONS:
        frame_bytes = width * height * NV12_BYTES_PER_PIXEL_NUM // NV12_BYTES_PER_PIXEL_DEN
        for slots in VIDEO_RING_SLOTS:
            ring_bytes = frame_bytes * slots
            ring_table.append(
                {
                    "resolution": label,
                    "width": width,
                    "height": height,
                    "nv12_frame_bytes": frame_bytes,
                    "slots": slots,
                    "ring_bytes": ring_bytes,
                    "ring_mib": r6(ring_bytes / MIB),
                    "over_target": ring_bytes > video_target,
                    "over_cap": ring_bytes > video_cap,
                    "headroom_to_target_bytes": video_target - ring_bytes,
                    "headroom_to_cap_bytes": video_cap - ring_bytes,
                }
            )
    max_slots = {}
    for width, height, label in RESOLUTIONS:
        frame_bytes = width * height * NV12_BYTES_PER_PIXEL_NUM // NV12_BYTES_PER_PIXEL_DEN
        max_slots[label] = {
            "nv12_frame_bytes": frame_bytes,
            "max_slots_within_target": video_target // frame_bytes,
            "max_slots_within_cap": video_cap // frame_bytes,
            "recommended_12_slots_bytes": 12 * frame_bytes,
            "recommended_12_slots_headroom_target_bytes": video_target - 12 * frame_bytes,
            "recommended_16_slots_bytes": 16 * frame_bytes,
            "recommended_16_slots_headroom_target_bytes": video_target - 16 * frame_bytes,
        }

    prepared = None
    if movies_manifest is not None:
        videos = movies_manifest.get("videos", [])
        summary = movies_manifest.get("summary", {})
        out_bytes = [int(v["output"]["bytes"]) for v in videos]
        bitrates = [float(v["output"].get("video_bit_rate", 0)) for v in videos]
        durations = [float(v["output"].get("duration", 0.0)) for v in videos]
        total_bytes = sum(out_bytes)
        total_duration = sum(durations)
        max_bps = max(bitrates) if bitrates else 0.0
        sorted_br = sorted(bitrates)
        res_counts: dict[str, int] = {}
        for v in videos:
            key = f"{v['output'].get('width')}x{v['output'].get('height')}"
            res_counts[key] = res_counts.get(key, 0) + 1
        largest = max(videos, key=lambda v: int(v["output"]["bytes"])) if videos else None
        # 2 s / 4 s buffer-ahead at the highest per-movie video bitrate.
        max_video_byte_rate = max_bps / 8.0
        prepared = {
            "videos": len(videos),
            "total_output_bytes": total_bytes,
            "total_output_mib": r6(total_bytes / MIB),
            "total_duration_seconds": r6(total_duration),
            "avg_output_megabits_per_s": r6(total_bytes * 8.0 / total_duration / 1_000_000.0) if total_duration > 0 else 0.0,
            "video_bitrate_bps": {
                "mean": r6(sum(bitrates) / len(bitrates)) if bitrates else 0.0,
                "p95": r6(_percentile(sorted_br, 95)),
                "max": r6(max_bps),
                "max_mbps": r6(max_bps / 1_000_000.0),
            },
            "output_resolution_counts": dict(sorted(res_counts.items())),
            "largest_output": {
                "index": largest["index"] if largest else None,
                "filename": largest.get("filename") if largest else None,
                "bytes": int(largest["output"]["bytes"]) if largest else 0,
                "mib": r6(int(largest["output"]["bytes"]) / MIB) if largest else 0.0,
            } if largest else None,
            "buffer_ahead_at_max_bitrate": {
                "max_video_byte_rate_bps": r6(max_video_byte_rate),
                "buffer_2s_bytes": int(round(max_video_byte_rate * 2.0)),
                "buffer_4s_bytes": int(round(max_video_byte_rate * 4.0)),
                "buffer_4s_kib": r6(max_video_byte_rate * 4.0 / 1024.0),
            },
            "hdd_read_model": {
                "hdd_sustained_target_mb_s": GPU_SPECS["hdd_sustained_target_mb_s"],
                "max_movie_mb_s": r6(max_video_byte_rate / 1_000_000.0),
                "max_movie_share_of_hdd_target_pct": r6(
                    100.0 * (max_video_byte_rate / 1_000_000.0) / GPU_SPECS["hdd_sustained_target_mb_s"]
                ),
            },
            "manifest_summary_matches": (
                int(summary.get("outputs", -1)) == len(videos)
                and int(summary.get("output_bytes", -1)) == total_bytes
            ),
        }

    return {
        "category_target_bytes": video_target,
        "category_cap_bytes": video_cap,
        "nv12_bytes_per_pixel": 1.5,
        "ring_table": ring_table,
        "per_resolution": max_slots,
        "decode_surfaces_note": "docs section 4.3: 96 MiB = 8-12 NV12 1080p frames (3.04 MiB each) "
        "+ decoder work buffers/ring; released when video stops",
        "prepared_movies": prepared,
    }


# ---------------------------------------------------------------------------
# Texture streaming pool model (resolution independent)
# ---------------------------------------------------------------------------


def build_texture_model(profile: dict[str, Any], footprint: dict[str, Any] | None) -> dict[str, Any]:
    tex_target = profile["categories"]["textures"]["target_bytes"]
    tex_cap = profile["categories"]["textures"]["cap_bytes"]
    bc7_2k = TEXTURE_UPLOAD_EXAMPLE["width"] * TEXTURE_UPLOAD_EXAMPLE["height"]  # 1 byte/px BC7
    bc7_2k_with_mips = int(round(bc7_2k * (1.0 + TEXTURE_UPLOAD_EXAMPLE["mips_pct"] / 100.0)))
    staging_target = mib_bytes(64)
    staging_cap = mib_bytes(128)
    docs_upload_figure = mib_bytes(8)  # docs 4.1 conservative: one 2048^2 BC7 upload = 8 MiB
    model: dict[str, Any] = {
        "texture_pool_target_bytes": tex_target,
        "texture_pool_cap_bytes": tex_cap,
        "single_2048x2048_bc7_bytes": bc7_2k,
        "single_2048x2048_bc7_with_mips_bytes": bc7_2k_with_mips,
        "docs_upload_planning_figure_bytes": docs_upload_figure,
        "docs_upload_note": "docs section 4.1 budget row uses a conservative 8 MiB per 2048x2048 BC7 "
        "upload and 2-3 async upload slots; raw BC7 payload arithmetic is 4 MiB (1 B/px) "
        "+33% mips = 5.33 MiB, so 8 MiB is conservative",
        "upload_slots_in_64mib_staging_ring": staging_target // bc7_2k_with_mips,
        "upload_slots_in_128mib_staging_ring": staging_cap // bc7_2k_with_mips,
        "upload_slots_docs_8mib_64mib_ring": staging_target // docs_upload_figure,
        "upload_slots_docs_8mib_128mib_ring": staging_cap // docs_upload_figure,
        "staging_ring_target_bytes": staging_target,
        "staging_ring_cap_bytes": staging_cap,
        "streaming_category_target_bytes": profile["categories"]["streaming"]["target_bytes"],
        "streaming_category_cap_bytes": profile["categories"]["streaming"]["cap_bytes"],
        "staging_composition": "docs section 4.1: streaming staging ring 64 MiB target / 128 MiB cap "
        "(2-3 async upload slots); section 3: 2 x 32 MiB staging + 32 MiB decompression scratch = "
        "96 MiB target / 128 MiB cap",
    }
    if footprint is not None:
        textures = footprint.get("category_model", {}).get("textures", {})
        model["footprint_textures"] = {
            "all_resident_status": textures.get("all_resident_status"),
            "all_textures_packed_bytes": textures.get("all_textures_packed_bytes"),
            "ondemand_plus_stream_total_raw_bytes": textures.get("ondemand_plus_stream_total_raw_bytes"),
            "forced_preload_bytes": textures.get("forced_preload_bytes"),
            "forced_preload_mib": textures.get("forced_preload_mib"),
            "forced_preload_components": textures.get("forced_preload_components"),
            "largest_single_texture": textures.get("largest_single_texture"),
            "needs_streaming": textures.get("needs_streaming"),
        }
        packed = textures.get("all_textures_packed_bytes")
        if isinstance(packed, (int, float)) and packed > 0:
            model["footprint_textures"]["likely_resident_pct_at_target"] = r6(100.0 * tex_target / packed)
            model["footprint_textures"]["likely_resident_pct_at_cap"] = r6(100.0 * tex_cap / packed)
            model["footprint_textures"]["packed_multiple_of_target"] = r6(packed / tex_target)
            model["footprint_textures"]["packed_multiple_of_cap"] = r6(packed / tex_cap)
    return model


# ---------------------------------------------------------------------------
# Frame budgets (docs section 5.1)
# ---------------------------------------------------------------------------


def build_frame_budgets() -> dict[str, Any]:
    targets: dict[str, Any] = {}
    for width, height, fps in PACING_TARGETS:
        key = f"{width}x{height}@{fps}"
        period = 1000.0 / fps
        if fps == 60:
            update_target, update_cap = 4.0, 7.0
            render_target, render_cap = 4.0, 7.0
            audio_target, audio_cap = 0.5, 1.5
            stream_target, stream_cap = 1.0, 3.0
            margin_target = 4.0
            basis = "docs section 5.1 table (60 FPS): update 4.0/7.0, render_record 4.0/7.0, "
            "audio 0.5/1.5 per block, streaming 1.0/3.0, margin >= 4.0"
        else:
            # docs section 5.1: "At 30 FPS, scale main/render caps proportionally
            # (e.g. <= 12 ms each) but keep streaming/audio budgets unchanged."
            update_target, update_cap = 8.0, 12.0
            render_target, render_cap = 8.0, 12.0
            audio_target, audio_cap = 0.5, 1.5
            stream_target, stream_cap = 1.0, 3.0
            margin_target = 4.0
            basis = "docs section 5.1 30 FPS note: main/render scaled <= 12 ms cap each "
            "(2x target = 8.0 ms), audio/streaming unchanged, margin >= 4.0 preserved"
        main_target = update_target + render_target
        main_cap = update_cap + render_cap
        targets[key] = {
            "width": width,
            "height": height,
            "fps": fps,
            "period_ms": r6(period),
            "stages_ms": {
                "input": {"target": 0.0, "cap": 0.0, "budgeted": False},
                "update": {"target": update_target, "cap": update_cap, "budgeted": True},
                "ui": {"target": 0.0, "cap": 0.0, "budgeted": False},
                "render_record": {"target": render_target, "cap": render_cap, "budgeted": True},
                "present": {"target": 0.0, "cap": 0.0, "budgeted": False},
                "audio": {"target": audio_target, "cap": audio_cap, "budgeted": True, "thread": "audio"},
                "streaming": {"target": stream_target, "cap": stream_cap, "budgeted": True, "thread": "streaming"},
            },
            "main_thread_target_ms": r6(main_target),
            "main_thread_cap_ms": r6(main_cap),
            "margin_target_ms": r6(margin_target),
            "allocated_target_ms": r6(main_target + margin_target),
            "unallocated_target_ms": r6(period - main_target - margin_target),
            "allocated_cap_ms": r6(main_cap),
            "cap_headroom_ms": r6(period - main_cap),
            "basis": basis,
        }
    return targets


# ---------------------------------------------------------------------------
# Vsync frame-pacing simulation
# ---------------------------------------------------------------------------


def simulate_vsync(work_ms: Iterable[float], period_ms: float) -> dict[str, Any]:
    """Blocking-present vsync pacing simulation.

    Each frame starts when the previous frame's present returns (vsync
    boundary) and is presented at the first vsync boundary at or after
    `start + work_ms`. A frame with work <= period takes exactly one period;
    a longer frame misses ceil(work/period)-1 vsyncs.
    """
    series = [max(0.0, float(w)) for w in work_ms]
    eps = 1e-9
    missed = 0
    intervals: list[float] = []
    hist: dict[str, int] = {}
    over_budget = 0
    for work in series:
        if work <= period_ms + eps:
            k = 1
        else:
            k = int(math.ceil((work - eps) / period_ms))
        missed += k - 1
        if k > 1:
            interval = k * period_ms
            intervals.append(interval)
        else:
            intervals.append(period_ms)
        key = f"{k}T" if k <= 3 else "4T+"
        hist[key] = hist.get(key, 0) + 1
        if work > period_ms + eps:
            over_budget += 1
    n = len(series)
    span_ms = sum(intervals[1:]) if n >= 2 else 0.0
    frames_counted = max(n - 1, 1)
    effective_fps = (frames_counted * 1000.0 / span_ms) if span_ms > 0 else 0.0
    ordered = sorted(intervals)
    work_summary = _summarize(series)
    return {
        "frames": n,
        "period_ms": r6(period_ms),
        "work_ms": work_summary,
        "present_interval_ms": {
            "mean": r6(sum(intervals) / n) if n else 0.0,
            "p50": r6(_percentile(ordered, 50)),
            "p95": r6(_percentile(ordered, 95)),
            "p99": r6(_percentile(ordered, 99)),
            "max": r6(ordered[-1]) if ordered else 0.0,
        },
        "interval_histogram": dict(sorted(hist.items())),
        "missed_vsyncs": missed,
        "dropped_frames": missed,
        "frames_over_budget": over_budget,
        "presented_frames_per_second": r6(effective_fps),
        "vsync_miss_ratio": r6(missed / n) if n else 0.0,
    }


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return 0.5 * (ordered[mid - 1] + ordered[mid])


def _median_aggregate(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate per-run dicts numerically (median and min/max per key)."""
    if not runs:
        return {}
    keys = [k for k, v in runs[0].items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    out: dict[str, Any] = {}
    for key in keys:
        vals = [float(r[key]) for r in runs]
        out[key] = {
            "median": r6(_median(vals)),
            "min": r6(min(vals)),
            "max": r6(max(vals)),
            "values": [r6(v) for v in vals],
        }
    return out


def build_pacing_model(
    frame_samples: dict[str, Any] | None,
    resolutions: dict[str, Any],
    budgets: dict[str, Any],
    baseline_resolution: tuple[int, int] = (640, 360),
) -> dict[str, Any]:
    """Simulate vsync pacing for each target using real host frame series.

    For each measured host run the model reports:
      * measured_640x360: work = measured frame total_ms (unprojected);
      * projected_<res>: work = (total_ms - render_ms) + render_ms * pixel_ratio
        (linear pixel-fill projection of the measured host software
        rasterizer `render_record` stage; MODEL, not a PS4 GPU number).
    """
    result: dict[str, Any] = {
        "model": "blocking-present vsync-locked pacing; frame present interval = "
        "ceil(work_ms / period_ms) * period_ms; effective fps excludes first-frame latency",
        "baseline_resolution": f"{baseline_resolution[0]}x{baseline_resolution[1]}",
        "targets": {},
        "status": "no_frame_samples" if not frame_samples else "modeled",
    }
    if not frame_samples:
        return result
    base_pixels = baseline_resolution[0] * baseline_resolution[1]
    workloads = frame_samples.get("workloads", {})
    for width, height, fps in PACING_TARGETS:
        key = f"{width}x{height}@{fps}"
        budget = budgets[key]
        period = 1000.0 / fps
        pixel_ratio = (width * height) / base_pixels
        series_models: dict[str, Any] = {}
        for workload_name, runs in sorted(workloads.items()):
            scale_applies = "software" in workload_name
            run_scale = pixel_ratio if scale_applies else 1.0
            measured_runs: list[dict[str, Any]] = []
            projected_runs: list[dict[str, Any]] = []
            projected_render_stats: list[dict[str, Any]] = []
            for run in runs:
                frames = run.get("frames", [])
                if not frames:
                    continue
                totals = [float(f["total_ms"]) for f in frames]
                render = [float(f.get("render_ms", f.get("render_record_ms", 0.0))) for f in frames]
                measured_runs.append(simulate_vsync(totals, period))
                proj = []
                for total, rend in zip(totals, render):
                    non_render = max(0.0, total - rend)
                    proj.append(non_render + rend * run_scale)
                projected_runs.append(simulate_vsync(proj, period))
                projected_render_stats.append(_summarize([r * run_scale for r in render]))
            if measured_runs:
                projection = {
                    "pixel_ratio_vs_640x360": r6(run_scale),
                    "label": (
                        "MODEL: linear pixel scaling of host software render_record"
                        if scale_applies
                        else "MODEL/control: non-raster backend; measured work held constant across resolutions"
                    ),
                    "per_run": projected_runs,
                    "aggregate": _median_aggregate(projected_runs),
                    "projected_render_ms": {
                        "per_run": projected_render_stats,
                        "median_mean": r6(_median([s["mean"] for s in projected_render_stats])),
                        "median_p99": r6(_median([s["p99"] for s in projected_render_stats])),
                        "max": r6(max(s["max"] for s in projected_render_stats)),
                    },
                }
                series_models[workload_name] = {
                    "runs": len(measured_runs),
                    "measured_host_640x360": {
                        "per_run": measured_runs,
                        "aggregate": _median_aggregate(measured_runs),
                    },
                    ("projected_by_pixel_scaling" if scale_applies else "projected_control_no_scaling"): projection,
                }
        result["targets"][key] = {
            "width": width,
            "height": height,
            "fps": fps,
            "period_ms": r6(period),
            "pixel_ratio_vs_640x360": r6(pixel_ratio),
            "budget_main_thread_cap_ms": budget["main_thread_cap_ms"],
            "series": series_models,
        }
    return result


# ---------------------------------------------------------------------------
# GPU analytical model
# ---------------------------------------------------------------------------


def build_gpu_model(host_baselines: dict[str, Any], resolutions: dict[str, Any]) -> dict[str, Any]:
    workloads: dict[str, Any] = {}
    for name in ("runtime_session_software", "runtime_session_null", "render_2d_batch_software", "render_2d_batch_null"):
        entry = host_baselines.get("workloads", {}).get(name)
        if not entry:
            continue
        runs = entry.get("runs", [])
        if not runs:
            continue
        metrics = runs[0].get("metrics", {})
        draws = metrics.get("draw_summary", {})
        draws_mean = float(draws.get("draw_calls_mean", 0.0))
        draws_max = float(draws.get("draw_calls_max", 0))
        tris_mean = float(draws.get("tris_mean", 0.0))
        workloads[name] = {
            "draw_calls_mean": r6(draws_mean),
            "draw_calls_max": draws_max,
            "tris_mean": r6(tris_mean),
            "draw_submit_ms_at_mean_6_2us": r6(draws_mean * RADOV_US_PER_DRAW / 1000.0),
            "draw_submit_ms_at_max_6_2us": r6(draws_max * RADOV_US_PER_DRAW / 1000.0),
            "draw_submit_ms_at_mean_2us": r6(draws_mean * RADOV_US_PER_CMD_DRAW / 1000.0),
        }
    fill: dict[str, Any] = {}
    bytes_per_pixel = 8  # RGBA8 color write + D24S8 depth access
    for width, height, fps in PACING_TARGETS:
        key = f"{width}x{height}@{fps}"
        rows = []
        for overdraw in (1, 2, 4):
            traffic = width * height * bytes_per_pixel * overdraw * fps
            rows.append(
                {
                    "overdraw": overdraw,
                    "traffic_bytes_per_s": int(traffic),
                    "traffic_gb_per_s": r6(traffic / 1e9),
                    "pct_of_176gbs": r6(100.0 * traffic / (GPU_SPECS["memory_bandwidth_gbs"] * 1e9)),
                }
            )
        fill[key] = rows
    return {
        "label": "MODEL: public base-PS4 specs + ps4-kit RADV draw-cost measurement cited in docs; "
        "not a console measurement",
        "public_specs": GPU_SPECS,
        "draw_submission": {
            "assumed_us_per_draw_radv": RADOV_US_PER_DRAW,
            "assumed_us_per_cmd_draw": RADOV_US_PER_CMD_DRAW,
            "draw_calls_target": DRAW_CALLS_TARGET,
            "draw_calls_hard_cap": DRAW_CALLS_HARD_CAP,
            "workloads": workloads,
        },
        "fill_bandwidth": {
            "assumed_bytes_per_pixel": bytes_per_pixel,
            "assumption": "color RGBA8 write + depth D24S8 read/write per shaded pixel; no MSAA; "
            "excludes texture/filtering traffic",
            "by_target": fill,
        },
    }


# ---------------------------------------------------------------------------
# Frame sample extraction / loading
# ---------------------------------------------------------------------------


def extract_frame_samples(runs_dir: Path, tools_dir: Path | None = None) -> dict[str, Any]:
    """Extract compact per-frame series from p81 runtime telemetry logs."""
    local_dir = Path(__file__).resolve().parent
    if str(local_dir) not in sys.path:
        sys.path.insert(0, str(local_dir))
    import perf_report  # noqa: E402

    workloads: dict[str, list[dict[str, Any]]] = {}
    sources: dict[str, dict[str, Any]] = {}
    for log_path in sorted(runs_dir.glob("runtime_session_*.log")):
        report = perf_report.analyze_file(log_path)
        source = {
            "path": log_path.name,
            "sha256": report.get("source_sha256"),
            "bytes": report.get("source_bytes"),
        }
        sources[log_path.name] = source
        for session_index, session in enumerate(report.get("sessions", [])):
            info = session.get("session", {})
            workload = str(info.get("workload", "unknown"))
            backend = info.get("backend")
            if backend:
                workload = f"{workload}_{backend}"
            frames = []
            for frame in session.get("frame_records", []):
                entry = {
                    "frame": int(frame.get("index", len(frames) + 1)),
                    "total_ms": float(frame.get("total_ms", 0.0)),
                    "input_ms": float(frame.get("input_ms", 0.0)),
                    "update_ms": float(frame.get("update_ms", 0.0)),
                    "ui_ms": float(frame.get("ui_ms", 0.0)),
                    "render_ms": float(frame.get("render_ms", 0.0)),
                    "present_ms": float(frame.get("present_ms", 0.0)),
                    "audio_ms": float(frame.get("audio_ms", 0.0)),
                    "stream_ms": float(frame.get("stream_ms", 0.0)),
                }
                frames.append(entry)
            if not frames:
                continue
            digest = log_path.stem
            run_index = 1
            if "_run" in digest:
                try:
                    run_index = int(digest.rsplit("_run", 1)[1])
                except ValueError:
                    run_index = len(workloads.get(workload, [])) + 1
            workloads.setdefault(workload, []).append(
                {
                    "run": run_index,
                    "log": log_path.name,
                    "log_sha256": source["sha256"],
                    "session_index": session_index,
                    "session": {
                        "workload": workload,
                        "target": info.get("target"),
                        "backend": info.get("backend"),
                        "width": info.get("width"),
                        "height": info.get("height"),
                        "profile": info.get("profile"),
                    },
                    "frame_summary": session.get("frame_summary"),
                    "frames": frames,
                }
            )
    for runs in workloads.values():
        runs.sort(key=lambda r: r["run"])
    return {
        "schema": FRAME_SAMPLES_SCHEMA,
        "scope": "per-frame PERF_FRAME samples extracted from p81 dg_runtime --perf "
        "telemetry logs (MEASURED-HOST, not PS4 console data)",
        "sources": sources,
        "workloads": {k: workloads[k] for k in sorted(workloads)},
    }


def extract_resolution_samples(res_dir: Path) -> dict[str, Any]:
    """Extract compact per-frame 720p/1080p host runtime series from p81 baseline logs."""
    local_dir = Path(__file__).resolve().parent
    if str(local_dir) not in sys.path:
        sys.path.insert(0, str(local_dir))
    import perf_report  # noqa: E402

    runs: list[dict[str, Any]] = []
    sources: dict[str, dict[str, Any]] = {}
    pattern = re.compile(r"runtime_session_software_(720p|1080p)_run(\d+)\.log$")
    for log_path in sorted(res_dir.glob("runtime_session_software_*p_run*.log")):
        match = pattern.search(log_path.name)
        if not match:
            continue
        resolution = match.group(1)
        run_index = int(match.group(2))
        report = perf_report.analyze_file(log_path)
        source = {
            "path": log_path.name,
            "sha256": report.get("source_sha256"),
            "bytes": report.get("source_bytes"),
        }
        sources[log_path.name] = source
        sessions = report.get("sessions", [])
        if not sessions:
            continue
        session = sessions[0]
        info = session.get("session", {})
        frames = session.get("frame_records", [])
        if not frames:
            continue
        fs = session.get("frame_summary", {})
        render_stage = (session.get("stages", {}) or {}).get("render_record", {})
        draws = session.get("draw_summary", {})
        memory_total = session.get("memory_total", {})
        render_targets = (session.get("memory", {}) or {}).get("render_targets", {})
        runs.append(
            {
                "resolution": resolution,
                "width": int(info.get("width", 0)),
                "height": int(info.get("height", 0)),
                "run": run_index,
                "log": log_path.name,
                "log_sha256": source["sha256"],
                "frame_summary": {
                    k: fs.get(k)
                    for k in (
                        "frames",
                        "mean_ms",
                        "min_ms",
                        "p50_ms",
                        "p95_ms",
                        "p99_ms",
                        "max_ms",
                        "fps",
                        "budget_ms",
                        "hard_cap_ms",
                        "over_budget",
                        "over_hard_cap",
                    )
                },
                "render_stage_ms": {
                    k: render_stage.get(k)
                    for k in ("mean_ms", "p50_ms", "p95_ms", "p99_ms", "max_ms", "over_target", "over_cap")
                },
                "draw_calls_mean": draws.get("draw_calls_mean"),
                "draw_calls_max": draws.get("draw_calls_max"),
                "memory_total": {
                    k: memory_total.get(k)
                    for k in ("profile", "current_bytes", "peak_bytes", "target_bytes", "cap_bytes", "over_target", "over_cap")
                },
                "render_targets_memory": {
                    k: render_targets.get(k)
                    for k in ("current_bytes", "peak_bytes", "target_bytes", "cap_bytes")
                },
                "total_ms": [round(float(f["total_ms"]), 3) for f in frames],
                "render_ms": [round(float(f["render_ms"]), 3) for f in frames],
            }
        )
    order = {"720p": 0, "1080p": 1}
    runs.sort(key=lambda r: (order.get(r["resolution"], 9), r["run"]))
    return {
        "schema": RESOLUTION_SAMPLES_SCHEMA,
        "scope": "720p/1080p dg_runtime --perf software-backend baseline logs (120 ticks, "
        "boot_logo state) on the developer VM; MEASURED-HOST, not PS4 console data",
        "sources": sources,
        "runs": runs,
    }


def build_resolution_validation(
    res_samples: dict[str, Any] | None,
    pacing: dict[str, Any],
    budgets: dict[str, Any],
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": "no_resolution_samples" if not res_samples else "measured",
        "note": "MEASURED-HOST baseline p81 software backend (unoptimized, 120-tick boot_logo "
        "session); comparison against the linear pixel-scaling projection is MODEL",
        "by_resolution": {},
    }
    if not res_samples:
        return result
    grouped: dict[str, list[dict[str, Any]]] = {}
    for run in res_samples.get("runs", []):
        grouped.setdefault(str(run.get("resolution", "?")), []).append(run)
    for label, runs in sorted(grouped.items()):
        runs = sorted(runs, key=lambda r: int(r.get("run", 0)))
        width = int(runs[0].get("width", 0))
        height = int(runs[0].get("height", 0))
        all_total = [float(x) for r in runs for x in r.get("total_ms", [])]
        all_render = [float(x) for r in runs for x in r.get("render_ms", [])]
        recomputed_diff = 0.0
        for r in runs:
            arr = [float(x) for x in r.get("total_ms", [])]
            if arr:
                recomputed_diff = max(
                    recomputed_diff,
                    abs(sum(arr) / len(arr) - float(r.get("frame_summary", {}).get("mean_ms", 0.0))),
                )
        pacing_fps: dict[str, Any] = {}
        for fps in (60, 30):
            period = 1000.0 / fps
            sims = [
                simulate_vsync([float(x) for x in r.get("total_ms", [])], period)
                for r in runs
                if r.get("total_ms")
            ]
            if not sims:
                continue
            target_key = f"{width}x{height}@{fps}"
            proj_series = (
                pacing.get("targets", {})
                .get(target_key, {})
                .get("series", {})
                .get("runtime-session_software", {})
            )
            proj = proj_series.get("projected_by_pixel_scaling") or {}
            pacing_fps[f"{fps}fps"] = {
                "period_ms": r6(period),
                "budget": budgets.get(target_key, {}),
                "measured_vsync_sim": {
                    "runs": sims,
                    "aggregate": _median_aggregate(sims),
                },
                "linear_projected_from_640x360": {
                    "pixel_ratio_vs_640x360": proj.get("pixel_ratio_vs_640x360"),
                    "presented_fps_median": (
                        proj.get("aggregate", {}).get("presented_frames_per_second", {}) or {}
                    ).get("median"),
                    "missed_vsyncs_median": (
                        proj.get("aggregate", {}).get("missed_vsyncs", {}) or {}
                    ).get("median"),
                    "render_mean_ms": (proj.get("projected_render_ms", {}) or {}).get("median_mean"),
                    "render_p99_ms": (proj.get("projected_render_ms", {}) or {}).get("median_p99"),
                    "render_max_ms": (proj.get("projected_render_ms", {}) or {}).get("max"),
                }
                if proj
                else None,
            }
        linear = None
        if "60fps" in pacing_fps and pacing_fps["60fps"].get("linear_projected_from_640x360"):
            linear = dict(pacing_fps["60fps"]["linear_projected_from_640x360"])
            proj_mean = linear.get("render_mean_ms")
            measured_mean = _summarize(all_render)["mean"]
            if proj_mean:
                linear["measured_render_mean_ms"] = measured_mean
                linear["projection_minus_measured_ms"] = r6(float(proj_mean) - measured_mean)
                linear["projection_overestimate_pct"] = (
                    r6(100.0 * (float(proj_mean) - measured_mean) / measured_mean) if measured_mean else None
                )
        mem0 = runs[0].get("memory_total", {})
        rt0 = runs[0].get("render_targets_memory", {})
        result["by_resolution"][label] = {
            "width": width,
            "height": height,
            "runs": len(runs),
            "frames_total": len(all_total),
            "frames_per_run": [len(r.get("total_ms", [])) for r in runs],
            "frame_summary_all_frames": _summarize(all_total),
            "render_ms_all_frames": _summarize(all_render),
            "render_stage_ms_median_of_runs": {
                "mean": r6(_median([float(r.get("render_stage_ms", {}).get("mean_ms", 0.0)) for r in runs])),
                "p99": r6(_median([float(r.get("render_stage_ms", {}).get("p99_ms", 0.0)) for r in runs])),
                "max": r6(max(float(r.get("render_stage_ms", {}).get("max_ms", 0.0)) for r in runs)),
            },
            "max_abs_recomputed_mean_diff_ms": r6(recomputed_diff),
            "frames_over_budget": sum(int(r.get("frame_summary", {}).get("over_budget", 0) or 0) for r in runs),
            "frames_over_hard_cap": sum(
                int(r.get("frame_summary", {}).get("over_hard_cap", 0) or 0) for r in runs
            ),
            "draw_calls_mean": r6(_median([float(r.get("draw_calls_mean", 0.0)) for r in runs])),
            "memory_total": mem0,
            "render_targets_memory": rt0,
            "single_rgba8_frame_bytes": width * height * 4,
            "render_targets_current_equals_single_rgba8": int(rt0.get("current_bytes") or 0)
            == width * height * 4,
            "pacing": pacing_fps,
            "linear_projection_comparison": linear,
        }
    return result


# ---------------------------------------------------------------------------
# Analysis assembly
# ---------------------------------------------------------------------------


def _load_optional(path: Path | None) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if path is None or not path.is_file():
        return None, None
    data = load_json(path)
    meta = {"path": path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size}
    return data, meta


def run_analysis(args: argparse.Namespace) -> tuple[dict[str, Any], str]:
    base_dir = Path(args.base_dir).resolve() if args.base_dir else Path(__file__).resolve().parents[3]
    def resolve(p: str | None, default: str) -> Path:
        if p:
            return Path(p).resolve()
        return (base_dir / default).resolve()

    baselines_path = resolve(args.baselines, "analysis/perf/host_baselines.json")
    footprint_path = resolve(args.footprint, "analysis/perf/memory_footprint_model.json")
    movies_path = resolve(args.movies, "analysis/video/prepared_movies_manifest.json")
    audio_path = resolve(args.audio, "analysis/audio/extracted_manifest.json")
    frames_path = resolve(args.frame_samples, "analysis/perf/p34_agent34_frame_samples.json")
    res_path = resolve(args.resolution_samples, "analysis/perf/p34_agent34_resolution_samples.json")

    host_baselines = load_json(baselines_path)
    footprint, footprint_meta = _load_optional(footprint_path)
    movies, movies_meta = _load_optional(movies_path)
    audio_manifest, audio_meta = _load_optional(audio_path)
    frame_samples, frames_meta = _load_optional(frames_path)
    resolution_samples, resolution_meta = _load_optional(res_path)

    sources: dict[str, dict[str, Any]] = {
        "host_baselines": {
            "path": baselines_path.name,
            "sha256": sha256_file(baselines_path),
            "bytes": baselines_path.stat().st_size,
        }
    }
    if footprint_meta:
        sources["footprint"] = footprint_meta
    if movies_meta:
        sources["prepared_movies"] = movies_meta
    if audio_meta:
        sources["audio_manifest"] = audio_meta
    if frames_meta:
        sources["frame_samples"] = frames_meta
    if resolution_meta:
        sources["resolution_samples"] = resolution_meta

    profile = build_budget_profile(footprint)
    resolutions = {
        f"{width}x{height}": build_resolution_profile(width, height, label, profile)
        for width, height, label in RESOLUTIONS
    }
    audio = build_audio_model(profile, audio_manifest, footprint)
    video = build_video_model(profile, movies)
    textures = build_texture_model(profile, footprint)
    frame_budgets = build_frame_budgets()
    pacing = build_pacing_model(frame_samples, resolutions, frame_budgets)
    resolution_validation = build_resolution_validation(resolution_samples, pacing, frame_budgets)
    gpu = build_gpu_model(host_baselines, resolutions)

    # Host measured stage compliance against each target (from p81 baselines).
    compliance: dict[str, Any] = {}
    for width, height, fps in PACING_TARGETS:
        key = f"{width}x{height}@{fps}"
        tgt = frame_budgets[key]
        period = tgt["period_ms"]
        rows: dict[str, Any] = {}
        for name, wl in sorted(host_baselines.get("workloads", {}).items()):
            runs = wl.get("runs", [])
            if not runs:
                continue
            metrics = runs[0].get("metrics", {})
            fs = metrics.get("frame_summary", {})
            stages = metrics.get("stages", {})
            if int(fs.get("frames", 0)) <= 0:
                continue
            max_ms = float(fs.get("max_ms", 0.0))
            mean_ms = float(fs.get("mean_ms", 0.0))
            row: dict[str, Any] = {
                "frames": int(fs.get("frames", 0)),
                "frame_mean_ms": r6(mean_ms),
                "frame_max_ms": r6(max_ms),
                "frame_within_period_mean": mean_ms <= period,
                "frame_within_period_max": max_ms <= period,
                "stage_checks": {},
            }
            for stage_name in ("update", "render_record", "audio", "streaming"):
                budget = tgt["stages_ms"][stage_name]
                stage = stages.get(stage_name)
                if not stage:
                    continue
                smax = float(stage.get("max_ms", 0.0))
                smean = float(stage.get("mean_ms", 0.0))
                row["stage_checks"][stage_name] = {
                    "mean_ms": r6(smean),
                    "max_ms": r6(smax),
                    "target_ms": budget["target"],
                    "cap_ms": budget["cap"],
                    "mean_within_target": smean <= budget["target"] + 1e-9,
                    "max_within_cap": smax <= budget["cap"] + 1e-9,
                }
            rows[name] = row
        compliance[key] = rows

    checks: list[dict[str, Any]] = []

    def add_check(check_id: str, ok: bool, detail: str) -> None:
        checks.append({"id": check_id, "ok": bool(ok), "detail": detail})

    add_check(
        "budget_profile_matches_constants",
        profile["totals"]["video_active_target_bytes"] == mib_bytes(TOTAL_VIDEO_ACTIVE_TARGET_MIB)
        and profile["totals"]["video_active_cap_bytes"] == mib_bytes(TOTAL_VIDEO_ACTIVE_CAP_MIB)
        and profile["totals"]["no_video_target_bytes"] == mib_bytes(TOTAL_NO_VIDEO_TARGET_MIB)
        and profile["totals"]["no_video_cap_bytes"] == mib_bytes(TOTAL_NO_VIDEO_CAP_MIB),
        f"video_active={profile['totals']['video_active_target_bytes']}/{profile['totals']['video_active_cap_bytes']} "
        f"no_video={profile['totals']['no_video_target_bytes']}/{profile['totals']['no_video_cap_bytes']} bytes",
    )
    if footprint is not None:
        add_check(
            "footprint_model_budget_categories_match",
            bool(profile.get("footprint_model_totals_match")),
            "mismatches=" + (",".join(profile.get("footprint_model_mismatches", [])) or "none"),
        )
    res720 = resolutions["1280x720"]
    res1080 = resolutions["1920x1080"]
    add_check(
        "resolution_frame_bytes",
        res720["rgba8_frame_bytes"] == 1280 * 720 * 4
        and res1080["rgba8_frame_bytes"] == 1920 * 1080 * 4
        and res720["nv12_frame_bytes"] == 1280 * 720 * 3 // 2
        and res1080["nv12_frame_bytes"] == 1920 * 1080 * 3 // 2,
        f"720p rgba8={res720['rgba8_frame_bytes']} nv12={res720['nv12_frame_bytes']}; "
        f"1080p rgba8={res1080['rgba8_frame_bytes']} nv12={res1080['nv12_frame_bytes']}",
    )
    layout_1080 = res1080["layouts"]["three_scanout_ui_depth"]
    layout_720 = res720["layouts"]["three_scanout_ui_depth"]
    layout_1080_scene = res1080["layouts"]["three_scanout_ui_depth_scene_rt"]
    layout_720_scene = res720["layouts"]["three_scanout_ui_depth_scene_rt"]
    add_check(
        "render_targets_base_layout_fits_target",
        not layout_1080["over_target"] and not layout_720["over_target"],
        f"720p={layout_720['mib']} MiB, 1080p={layout_1080['mib']} MiB vs target 40 MiB",
    )
    add_check(
        "render_targets_base_layout_fits_cap",
        not layout_1080["over_cap"] and not layout_720["over_cap"],
        f"1080p headroom to cap={layout_1080['headroom_to_cap_bytes']} bytes",
    )
    add_check(
        "render_targets_720p_extra_scene_rt_fits_target",
        not layout_720_scene["over_target"],
        f"720p 3scanout+ui+depth+scene={layout_720_scene['mib']} MiB vs target 40 MiB",
    )
    add_check(
        "render_targets_1080p_extra_scene_rt_over_target_but_under_cap",
        layout_1080_scene["over_target"] and not layout_1080_scene["over_cap"],
        f"1080p 3scanout+ui+depth+scene={layout_1080_scene['mib']} MiB "
        f"(over target by {-layout_1080_scene['headroom_to_target_bytes']} B, "
        f"under cap by {layout_1080_scene['headroom_to_cap_bytes']} B)",
    )
    rec = audio["recommended"]
    add_check(
        "audio_recommended_ring_matches_doc",
        rec["block_frames"] == 1024
        and rec["ring_depth"] == 4
        and rec["ring_bytes"] == 16384
        and abs(rec["latency_ms"] - 85.333333) < 1e-4,
        f"block={rec['block_frames']} depth={rec['ring_depth']} ring={rec['ring_bytes']} B "
        f"latency={rec['latency_ms']} ms",
    )
    add_check(
        "audio_subbudget_caps_leave_zero_room_for_ring",
        audio["subbudget_sum_cap_bytes"] == audio["category_cap_bytes"]
        and audio["subbudget_plus_ring_cap_bytes"] > audio["category_cap_bytes"],
        f"sub-budget caps sum={audio['subbudget_sum_cap_bytes']} B == audio category cap "
        f"{audio['category_cap_bytes']} B; adding the {rec['ring_bytes']} B AudioOut ring "
        f"exceeds cap by {audio['subbudget_plus_ring_cap_bytes'] - audio['category_cap_bytes']} B "
        f"(ring must be charged inside a sub-budget or caps trimmed)",
    )
    add_check(
        "audio_subbudgets_fit_category_target",
        audio["subbudget_plus_ring_target_bytes"] <= audio["category_target_bytes"],
        f"subbudget target={audio['subbudget_sum_target_bytes']} B + ring={rec['ring_bytes']} B "
        f"vs category target={audio['category_target_bytes']} B "
        f"(headroom {audio['headroom_after_ring_target_bytes']} B)",
    )
    if audio["audio_manifest"] is not None:
        add_check(
            "audio_manifest_total_exceeds_cap_requires_streaming",
            audio["audio_manifest"]["total_bytes"] > audio["category_cap_bytes"],
            f"manifest total={audio['audio_manifest']['total_bytes']} B vs cap={audio['category_cap_bytes']} B",
        )
    ring_12_1080 = next(
        row for row in video["ring_table"] if row["resolution"] == "1080p" and row["slots"] == 12
    )
    add_check(
        "video_12x1080p_nv12_fits_target",
        not ring_12_1080["over_target"],
        f"12x1080p NV12={ring_12_1080['ring_mib']} MiB vs target 96 MiB "
        f"(headroom {ring_12_1080['headroom_to_target_bytes']} B)",
    )
    add_check(
        "video_16x1080p_nv12_fits_target",
        not next(row for row in video["ring_table"] if row["resolution"] == "1080p" and row["slots"] == 16)["over_target"],
        "16x1080p NV12 ring within 96 MiB target",
    )
    add_check(
        "video_max_slots_at_least_12",
        video["per_resolution"]["1080p"]["max_slots_within_target"] >= 12,
        f"1080p max slots within target={video['per_resolution']['1080p']['max_slots_within_target']}",
    )
    if video["prepared_movies"] is not None:
        pm = video["prepared_movies"]
        add_check(
            "prepared_movies_summary_recomputed",
            pm["manifest_summary_matches"] and pm["videos"] == 85,
            f"videos={pm['videos']} total_bytes={pm['total_output_bytes']} "
            f"duration={pm['total_duration_seconds']} s avg={pm['avg_output_megabits_per_s']} Mbps",
        )
        add_check(
            "prepared_movies_read_within_hdd_target",
            pm["hdd_read_model"]["max_movie_share_of_hdd_target_pct"] < 100.0,
            f"max movie {pm['hdd_read_model']['max_movie_mb_s']} MB/s = "
            f"{pm['hdd_read_model']['max_movie_share_of_hdd_target_pct']}% of 20 MB/s",
        )
    add_check(
        "texture_upload_ring_slots",
        textures["upload_slots_in_64mib_staging_ring"] >= 4
        and textures["upload_slots_in_128mib_staging_ring"] >= 8,
        f"BC7 2048^2+mips={textures['single_2048x2048_bc7_with_mips_bytes']} B; "
        f"slots 64MiB={textures['upload_slots_in_64mib_staging_ring']} 128MiB={textures['upload_slots_in_128mib_staging_ring']}",
    )
    for key, tgt in frame_budgets.items():
        global_period = FRAME_BUDGET_MS if tgt["fps"] == 60 else FRAME_HARD_CAP_MS
        add_check(
            f"frame_budget_{key}_consistent",
            abs(tgt["period_ms"] - global_period) < 1e-3
            and tgt["main_thread_target_ms"] <= tgt["period_ms"]
            and tgt["main_thread_cap_ms"] <= tgt["period_ms"],
            f"period={tgt['period_ms']} main_target={tgt['main_thread_target_ms']} "
            f"main_cap={tgt['main_thread_cap_ms']} headroom={tgt['unallocated_target_ms']}",
        )
    if frame_samples is not None:
        add_check(
            "frame_samples_schema_and_frames",
            frame_samples.get("schema") == FRAME_SAMPLES_SCHEMA
            and sum(len(r.get("frames", [])) for runs in frame_samples.get("workloads", {}).values() for r in runs) > 0,
            "workloads=" + ",".join(sorted(frame_samples.get("workloads", {}).keys())),
        )
    if resolution_samples is not None:
        rv = resolution_validation["by_resolution"]
        expected_dims = {"720p": (1280, 720), "1080p": (1920, 1080)}
        add_check(
            "resolution_samples_schema_and_counts",
            resolution_samples.get("schema") == RESOLUTION_SAMPLES_SCHEMA
            and set(rv) == set(expected_dims)
            and all(
                rv[k]["runs"] == 3
                and rv[k]["frames_total"] == 360
                and (rv[k]["width"], rv[k]["height"]) == expected_dims[k]
                for k in expected_dims
            ),
            "; ".join(
                f"{k}: {row['width']}x{row['height']} runs={row['runs']} frames={row['frames_total']}"
                for k, row in sorted(rv.items())
            ),
        )
        add_check(
            "resolution_samples_summary_matches_per_frame_arrays",
            all(row["max_abs_recomputed_mean_diff_ms"] <= 0.005 for row in rv.values()),
            "max |mean(array) - frame_summary.mean_ms| = "
            + ", ".join(f"{k}:{row['max_abs_recomputed_mean_diff_ms']} ms" for k, row in sorted(rv.items())),
        )
        add_check(
            "resolution_samples_linear_projection_conservative",
            all(
                row["linear_projection_comparison"] is not None
                and row["linear_projection_comparison"].get("projection_overestimate_pct") is not None
                and 0.0 <= row["linear_projection_comparison"]["projection_overestimate_pct"] <= 50.0
                for row in rv.values()
            ),
            "; ".join(
                f"{k}: linear mean={row['linear_projection_comparison']['render_mean_ms']} ms vs "
                f"measured={row['linear_projection_comparison']['measured_render_mean_ms']} ms "
                f"(+{row['linear_projection_comparison']['projection_overestimate_pct']}%)"
                for k, row in sorted(rv.items())
                if row.get("linear_projection_comparison")
            ),
        )
        add_check(
            "resolution_samples_render_targets_single_rgba8_frame",
            all(row["render_targets_current_equals_single_rgba8"] for row in rv.values()),
            "; ".join(
                f"{k}: render_targets current={row['render_targets_memory'].get('current_bytes')} B "
                f"== single RGBA8 frame {row['single_rgba8_frame_bytes']} B"
                for k, row in sorted(rv.items())
            ),
        )
    add_check(
        "gpu_draw_submission_within_target",
        all(
            row["draw_submit_ms_at_mean_6_2us"] <= 4.0
            for row in gpu["draw_submission"]["workloads"].values()
        ),
        "measured draws/frame x 6.2 us/draw <= 4.0 ms render target (RADV public data)",
    )
    add_check(
        "gpu_fill_traffic_below_5pct_bandwidth",
        all(
            row["pct_of_176gbs"] < 5.0
            for rows in gpu["fill_bandwidth"]["by_target"].values()
            for row in rows
        ),
        "worst case 1080p60 4x overdraw colour+depth traffic vs 176 GB/s",
    )

    findings: list[dict[str, Any]] = []
    findings.append(
        {
            "id": "render_targets_1080p_scene_rt_headroom",
            "label": "MODEL/DERIVED",
            "detail": f"1080p 3x scanout + UI compose + depth = {layout_1080['mib']} MiB, only "
            f"{layout_1080['headroom_to_target_bytes']} B under the 40 MiB target; adding a separate "
            f"RGBA8 scene RT makes {layout_1080_scene['mib']} MiB (over target by "
            f"{-layout_1080_scene['headroom_to_target_bytes']} B, still {layout_1080_scene['headroom_to_cap_bytes']} B "
            f"under the 64 MiB cap). 720p has {layout_720['headroom_to_target_bytes']} B headroom at the "
            f"base layout and {layout_720_scene['headroom_to_target_bytes']} B with a scene RT.",
        }
    )
    findings.append(
        {
            "id": "audio_ring_cap_charge",
            "label": "DERIVED",
            "detail": f"audio sub-budget caps (32+24+8 MiB) sum exactly to the 64 MiB audio category "
            f"cap, so the {rec['ring_bytes']} B 4x1024-frame AudioOut ring must be charged inside one "
            f"of the sub-budgets (or caps trimmed); against the 48 MiB target, sub-budgets + ring "
            f"leave {audio['headroom_after_ring_target_bytes']} B headroom",
        }
    )
    findings.append(
        {
            "id": "audio_ring_memory_vs_latency",
            "label": "DERIVED",
            "detail": f"4x1024-frame S16 stereo ring costs {rec['ring_bytes']} B "
            f"({rec['ring_share_of_audio_target_pct']}% of the 48 MiB audio target) and adds "
            f"{rec['latency_ms']} ms latency with {rec['jitter_tolerance_ms']} ms audio-thread jitter "
            f"tolerance; 4x512-frame low-latency alternative = {audio['low_latency_alternative']['latency_ms']} ms "
            f"latency / {audio['low_latency_alternative']['ring_bytes']} B. Sub-budgets "
            f"{audio['subbudget_sum_target_bytes']} B + ring vs 48 MiB target leaves "
            f"{audio['headroom_after_ring_target_bytes']} B.",
        }
    )
    findings.append(
        {
            "id": "video_decode_ring_headroom",
            "label": "DERIVED",
            "detail": f"12x1080p NV12 = {ring_12_1080['ring_mib']} MiB ({ring_12_1080['ring_bytes']} B) leaving "
            f"{ring_12_1080['headroom_to_target_bytes']} B of the 96 MiB video target for decoder work "
            f"buffers/ring; 16 slots leaves "
            f"{video['per_resolution']['1080p']['recommended_16_slots_headroom_target_bytes']} B; "
            f"max pure-frame slots {video['per_resolution']['1080p']['max_slots_within_target']} target / "
            f"{video['per_resolution']['1080p']['max_slots_within_cap']} cap.",
        }
    )
    if video["prepared_movies"] is not None:
        pm = video["prepared_movies"]
        findings.append(
            {
                "id": "prepared_movies_streaming",
                "label": "DERIVED(manifest)",
                "detail": f"{pm['videos']} prepared movies, {pm['total_output_bytes']} B, "
                f"{pm['total_duration_seconds']} s, avg {pm['avg_output_megabits_per_s']} Mbps; "
                f"peak video bitrate {pm['video_bitrate_bps']['max_mbps']} Mbps -> "
                f"2 s buffer {pm['buffer_ahead_at_max_bitrate']['buffer_2s_bytes']} B / 4 s buffer "
                f"{pm['buffer_ahead_at_max_bitrate']['buffer_4s_bytes']} B; peak read "
                f"{pm['hdd_read_model']['max_movie_mb_s']} MB/s = "
                f"{pm['hdd_read_model']['max_movie_share_of_hdd_target_pct']}% of the 20 MB/s HDD target. "
                f"Resolutions: {pm['output_resolution_counts']}.",
            }
        )
    if frame_samples is not None:
        for key in sorted(pacing["targets"]):
            target = pacing["targets"][key]
            for wl_name, wl in sorted(target["series"].items()):
                meas = wl["measured_host_640x360"]["aggregate"]
                proj = wl.get("projected_by_pixel_scaling") or wl["projected_control_no_scaling"]
                findings.append(
                    {
                        "id": f"pacing_{key}_{wl_name}",
                        "label": "MODEL(host-measured series)",
                        "detail": f"{key} {wl_name}: measured-640x360 median presented_fps="
                        f"{meas.get('presented_frames_per_second', {}).get('median')} missed_vsyncs="
                        f"{meas.get('missed_vsyncs', {}).get('median')}; projected "
                        f"(x{proj['pixel_ratio_vs_640x360']} render scaling, {proj['label']}): median "
                        f"presented_fps={proj['aggregate'].get('presented_frames_per_second', {}).get('median')} "
                        f"missed_vsyncs={proj['aggregate'].get('missed_vsyncs', {}).get('median')} "
                        f"projected_render mean/p99/max={proj['projected_render_ms']['median_mean']}/"
                        f"{proj['projected_render_ms']['median_p99']}/{proj['projected_render_ms']['max']} ms",
                    }
                )
    findings.append(
        {
            "id": "texture_pool_streaming",
            "label": "DERIVED(manifest)",
            "detail": (
                f"texture pool target={textures['texture_pool_target_bytes']} B / "
                f"cap={textures['texture_pool_cap_bytes']} B; footprint textures="
                + (
                    f"packed {textures['footprint_textures'].get('all_textures_packed_bytes')} B "
                    f"({textures['footprint_textures'].get('likely_resident_pct_at_target')}% fits at target, "
                    f"{textures['footprint_textures'].get('likely_resident_pct_at_cap')}% at cap), "
                    f"forced preload={textures['footprint_textures'].get('forced_preload_mib')} MiB; "
                    if textures.get("footprint_textures")
                    else ""
                )
                + f"BC7 2048^2 payload=4 MiB (+33% mips={textures['single_2048x2048_bc7_with_mips_bytes']} B) "
                f"-> {textures['upload_slots_in_64mib_staging_ring']}/{textures['upload_slots_in_128mib_staging_ring']} "
                f"texture slots in 64/128 MiB staging rings; docs conservative 8 MiB figure -> "
                f"{textures['upload_slots_docs_8mib_64mib_ring']}/{textures['upload_slots_docs_8mib_128mib_ring']} slots"
            ),
        }
    )
    if footprint is not None:
        vcm = footprint.get("category_model", {}).get("video", {})
        bundle_v = vcm.get("bundle_video_on_disk_bytes")
        if bundle_v is not None and video.get("prepared_movies"):
            prepared_bytes = video["prepared_movies"]["total_output_bytes"]
            delta = prepared_bytes - int(bundle_v)
            # Wave-5 uniform720: bundle manifest video entries and the committed
            # prepared_movies_manifest (370f53cf) agree byte-for-byte (delta=0),
            # so there is no mismatch finding to emit. Only report when the two
            # sources actually disagree.
            if delta != 0:
                findings.append(
                    {
                        "id": "video_manifest_mismatch",
                        "label": "DERIVED(mismatch)",
                        "detail": f"bundle manifest video total={bundle_v} B vs prepared movie outputs="
                        f"{prepared_bytes} B (delta={delta} B); needs bundle manifest regeneration or "
                        f"explicit source decision (prepared /app0/movies are the streamed files)",
                    }
                )
    if resolution_samples is not None:
        for label, row in sorted(resolution_validation["by_resolution"].items()):
            fs = row["frame_summary_all_frames"]
            lc = row["linear_projection_comparison"] or {}
            sim60 = row["pacing"].get("60fps", {}).get("measured_vsync_sim", {}).get("aggregate", {})
            sim30 = row["pacing"].get("30fps", {}).get("measured_vsync_sim", {}).get("aggregate", {})
            res_key = f"{row['width']}x{row['height']}"
            layout_mib = resolutions[res_key]["layouts"]["three_scanout_ui_depth"]["mib"]
            findings.append(
                {
                    "id": f"host_resolution_validation_{label}",
                    "label": "MEASURED-HOST(baseline p81 software backend)",
                    "detail": f"{label} {row['width']}x{row['height']}: {row['runs']} runs x "
                    f"{row['frames_per_run'][0] if row['frames_per_run'] else 0} frames; pooled frame "
                    f"mean/p95/p99/max={fs['mean']}/{fs['p95']}/{fs['p99']}/{fs['max']} ms; render mean="
                    f"{row['render_ms_all_frames']['mean']} ms; over-budget(16.667ms)="
                    f"{row['frames_over_budget']}/{row['frames_total']}, over-cap(33.333ms)="
                    f"{row['frames_over_hard_cap']}/{row['frames_total']}; pure linear projection from "
                    f"640x360 overestimates render mean by {lc.get('projection_overestimate_pct')}% "
                    f"({lc.get('render_mean_ms')} vs {lc.get('measured_render_mean_ms')} ms) because fixed "
                    f"per-frame draw overhead is not pixel-proportional; render_targets telemetry="
                    f"{row['render_targets_memory'].get('current_bytes')} B (single RGBA8 frame; full "
                    f"3x scanout+UI+depth model is {layout_mib} MiB); vsync sim medians 60fps: fps="
                    f"{sim60.get('presented_frames_per_second', {}).get('median')} missed="
                    f"{sim60.get('missed_vsyncs', {}).get('median')}; 30fps: fps="
                    f"{sim30.get('presented_frames_per_second', {}).get('median')} missed="
                    f"{sim30.get('missed_vsyncs', {}).get('median')}",
                }
            )
    for key, rows in compliance.items():
        for name, row in rows.items():
            findings.append(
                {
                    "id": f"host_stage_compliance_{key}_{name}",
                    "label": "MEASURED-HOST",
                    "detail": f"{key} {name}: frame mean/max {row['frame_mean_ms']}/{row['frame_max_ms']} ms "
                    f"within_period(mean={row['frame_within_period_mean']},max={row['frame_within_period_max']}); "
                    + "; ".join(
                        f"{s} mean/max {v['mean_ms']}/{v['max_ms']} vs {v['target_ms']}/{v['cap_ms']} "
                        f"(mean<=t {v['mean_within_target']}, max<=cap {v['max_within_cap']})"
                        for s, v in row["stage_checks"].items()
                    ),
                }
            )

    passed = sum(1 for c in checks if c["ok"])
    failed = len(checks) - passed
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "scope": "p34 helper slice: base-PS4 1280x720/1920x1080 frame pacing (30/60 fps) + "
        "render-target / AudioOut ring / video ring / texture streaming buffer budgets",
        "labels": {
            "CONFIRMED": "arithmetic over committed manifests and budget constants",
            "MEASURED-HOST": "real host telemetry from p81 baseline on the developer VM",
            "MODEL": "documented analytical projection with explicit assumptions",
            "PENDING-HARDWARE": "requires a real PS4 console run; not claimed here",
        },
        "sources": sources,
        "budget_profile": profile,
        "resolutions": resolutions,
        "audio": audio,
        "video": video,
        "textures": textures,
        "frame_budgets": frame_budgets,
        "host_stage_compliance": compliance,
        "pacing": pacing,
        "resolution_validation": resolution_validation,
        "gpu_model": gpu,
        "findings": findings,
        "checks": checks,
        "summary": {
            "checks_total": len(checks),
            "checks_passed": passed,
            "checks_failed": failed,
            "ok": failed == 0,
            "targets": [f"{w}x{h}@{f}" for w, h, f in PACING_TARGETS],
            "resolution_validation": resolution_validation["status"],
            "console_numbers": "PENDING-HARDWARE",
        },
    }
    markdown = render_markdown(result)
    return result, markdown


def render_markdown(result: dict[str, Any]) -> str:
    lines: list[str] = []
    s = result["summary"]
    lines.append("# p34 helper — 720p/1080p frame pacing and buffer-budget model")
    lines.append("")
    lines.append(f"- schema: `{result['schema']}`")
    lines.append(f"- checks: **{s['checks_passed']}/{s['checks_total']} passed** (failed={s['checks_failed']})")
    lines.append(f"- resolution validation: `{s.get('resolution_validation', 'none')}`")
    lines.append("- console numbers: `PENDING-HARDWARE` (no PS4 console attached; host/model evidence only)")
    lines.append("")
    lines.append("## Budget profile (`base_ps4_8gb`)")
    lines.append("")
    lines.append(
        f"- console memory {result['budget_profile']['console_memory_total_bytes']} B, game pool "
        f"{result['budget_profile']['game_pool_bytes']} B; frame budget {FRAME_BUDGET_MS} ms, hard cap {FRAME_HARD_CAP_MS} ms"
    )
    lines.append(
        f"- totals: video active target/cap = {result['budget_profile']['totals']['video_active_target_bytes']}/"
        f"{result['budget_profile']['totals']['video_active_cap_bytes']} B; no video = "
        f"{result['budget_profile']['totals']['no_video_target_bytes']}/"
        f"{result['budget_profile']['totals']['no_video_cap_bytes']} B"
    )
    lines.append("")
    lines.append("## Render targets by resolution")
    lines.append("")
    lines.append("| Target | RGBA8 frame | NV12 frame | 3x scanout+UI+depth | + separate scene RT | Headroom to target (base / +scene) |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for key in ("1280x720", "1920x1080"):
        res = result["resolutions"][key]
        base = res["layouts"]["three_scanout_ui_depth"]
        scene = res["layouts"]["three_scanout_ui_depth_scene_rt"]
        lines.append(
            f"| {res['label']} ({key}) | {res['rgba8_frame_bytes']} | {res['nv12_frame_bytes']} | "
            f"{base['bytes']} B ({base['mib']} MiB) | {scene['bytes']} B ({scene['mib']} MiB) | "
            f"{base['headroom_to_target_bytes']} B / {scene['headroom_to_target_bytes']} B |"
        )
    lines.append("")
    lines.append("Target 40 MiB / cap 64 MiB. `3x scanout+UI+depth` = 3 RGBA8 scanout + 1 RGBA8 UI/compose + D24S8 depth.")
    lines.append("")
    lines.append("## AudioOut ring and sub-budgets")
    lines.append("")
    lines.append("| Block frames | Block ms | Ring depth | Ring bytes | Latency ms | Jitter tolerance ms |")
    lines.append("|---:|---:|---:|---:|---:|---:|")
    for row in result["audio"]["block_and_ring_table"]:
        if row["ring_depth"] in (3, 4):
            lines.append(
                f"| {row['block_frames']} | {row['block_ms']} | {row['ring_depth']} | {row['ring_bytes']} | "
                f"{row['latency_ms']} | {row['jitter_tolerance_ms']} |"
            )
    rec = result["audio"]["recommended"]
    lines.append("")
    lines.append(
        f"- recommended 1024-frame x 4 ring: {rec['ring_bytes']} B, {rec['latency_ms']} ms latency, "
        f"{rec['jitter_tolerance_ms']} ms jitter tolerance ({rec['ring_share_of_audio_target_pct']}% of 48 MiB audio target)"
    )
    lines.append(
        f"- sub-budgets {result['audio']['subbudget_sum_target_bytes']} B target / "
        f"{result['audio']['subbudget_sum_cap_bytes']} B cap; + ring leaves "
        f"{result['audio']['headroom_after_ring_target_bytes']} B of the 48 MiB target"
    )
    sr = result["audio"]["streaming_ring_capacity"]
    lines.append(
        f"- 16 MiB BGM/voice streaming ring = {sr['pcm_equivalent_seconds_at_target']} s PCM-equivalent; "
        f"at 160 kbps a 64 KiB read covers {sr['seconds_per_64kib_read'].get('160kbps')} s "
        f"({sr['reads_per_second_4_streams'].get('160kbps')} reads/s for 4 streams)")
    lines.append("")
    lines.append("## Video decode ring and prepared movies")
    lines.append("")
    lines.append("| Resolution | NV12 frame | 8 slots | 12 slots | 16 slots | Headroom (12 slots) vs 96 MiB | Max slots target/cap |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for label in ("720p", "1080p"):
        pr = result["video"]["per_resolution"][label]
        nv12 = pr["nv12_frame_bytes"]
        lines.append(
            f"| {label} | {nv12} B | {8*nv12} B | {12*nv12} B | {16*nv12} B | "
            f"{pr['recommended_12_slots_headroom_target_bytes']} B | "
            f"{pr['max_slots_within_target']}/{pr['max_slots_within_cap']} |"
        )
    pm = result["video"].get("prepared_movies")
    if pm:
        lines.append("")
        lines.append(
            f"- prepared movies: {pm['videos']} files, {pm['total_output_bytes']} B, "
            f"{pm['total_duration_seconds']} s, avg {pm['avg_output_megabits_per_s']} Mbps, "
            f"peak {pm['video_bitrate_bps']['max_mbps']} Mbps, resolutions {pm['output_resolution_counts']}"
        )
        lines.append(
            f"- peak read {pm['hdd_read_model']['max_movie_mb_s']} MB/s = "
            f"{pm['hdd_read_model']['max_movie_share_of_hdd_target_pct']}% of 20 MB/s; "
            f"2 s buffer {pm['buffer_ahead_at_max_bitrate']['buffer_2s_bytes']} B, "
            f"4 s buffer {pm['buffer_ahead_at_max_bitrate']['buffer_4s_bytes']} B"
        )
    tex = result["textures"]
    lines.append("")
    lines.append("## Texture streaming pool")
    lines.append("")
    lines.append(
        f"- pool target {tex['texture_pool_target_bytes']} B ({tex['texture_pool_target_bytes']//MIB} MiB) / "
        f"cap {tex['texture_pool_cap_bytes']} B ({tex['texture_pool_cap_bytes']//MIB} MiB)"
    )
    ft = tex.get("footprint_textures")
    if ft:
        lines.append(
            f"- footprint packed textures {ft.get('all_textures_packed_bytes')} B -> "
            f"{ft.get('likely_resident_pct_at_target')}% fits at target, "
            f"{ft.get('likely_resident_pct_at_cap')}% at cap; forced preload {ft.get('forced_preload_mib')} MiB "
            f"(components: {ft.get('forced_preload_components')})"
        )
    lines.append(
        f"- 2048x2048 BC7 payload {tex['single_2048x2048_bc7_bytes']} B, +33% mips "
        f"{tex['single_2048x2048_bc7_with_mips_bytes']} B; slots in 64/128 MiB staging rings: "
        f"{tex['upload_slots_in_64mib_staging_ring']}/{tex['upload_slots_in_128mib_staging_ring']}; "
        f"using docs conservative 8 MiB per upload: {tex['upload_slots_docs_8mib_64mib_ring']}/"
        f"{tex['upload_slots_docs_8mib_128mib_ring']}"
    )
    lines.append("")
    lines.append("## Frame budgets (ms)")
    lines.append("")
    lines.append("| Target | Period | update t/c | render t/c | audio t/c | streaming t/c | main thread cap | margin target |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for key, tgt in result["frame_budgets"].items():
        st = tgt["stages_ms"]
        lines.append(
            f"| {key} | {tgt['period_ms']} | {st['update']['target']}/{st['update']['cap']} | "
            f"{st['render_record']['target']}/{st['render_record']['cap']} | {st['audio']['target']}/{st['audio']['cap']} | "
            f"{st['streaming']['target']}/{st['streaming']['cap']} | {tgt['main_thread_cap_ms']} | {tgt['margin_target_ms']} |"
        )
    lines.append("")
    lines.append("## Host stage compliance (MEASURED-HOST, 640x360)")
    lines.append("")
    lines.append("| Target | Workload | Frame mean/max ms | Within period (mean/max) | render_record mean/max vs t/c |")
    lines.append("|---|---|---:|---|---|")
    for key, rows in result["host_stage_compliance"].items():
        for name, row in sorted(rows.items()):
            rr = row["stage_checks"].get("render_record", {})
            lines.append(
                f"| {key} | {name} | {row['frame_mean_ms']}/{row['frame_max_ms']} | "
                f"{row['frame_within_period_mean']}/{row['frame_within_period_max']} | "
                f"{rr.get('mean_ms')}/{rr.get('max_ms')} vs {rr.get('target_ms')}/{rr.get('cap_ms')} |"
            )
    lines.append("")
    lines.append("## Vsync pacing simulation over real host frame series (MODEL over MEASURED-HOST)")
    lines.append("")
    if result["pacing"]["status"] == "no_frame_samples":
        lines.append("No frame samples supplied.")
    else:
        lines.append("| Target | Workload | Measured 640x360: fps / missed vsyncs | Projected: fps / missed vsyncs | Projected render mean/p99/max ms |")
        lines.append("|---|---|---:|---:|---:|")
        for key, target in result["pacing"]["targets"].items():
            for wl_name, wl in sorted(target["series"].items()):
                meas = wl["measured_host_640x360"]["aggregate"]
                proj = wl.get("projected_by_pixel_scaling") or wl["projected_control_no_scaling"]
                lines.append(
                    f"| {key} | {wl_name} | {meas['presented_frames_per_second']['median']} / "
                    f"{meas['missed_vsyncs']['median']} | {proj['aggregate']['presented_frames_per_second']['median']} / "
                    f"{proj['aggregate']['missed_vsyncs']['median']} | "
                    f"{proj['projected_render_ms']['median_mean']}/{proj['projected_render_ms']['median_p99']}/"
                    f"{proj['projected_render_ms']['max']} |"
                )
        lines.append("")
        lines.append("Software rows project render_record linearly by pixel ratio (MODEL); null rows are a x1.0 "
                     "non-raster control (MODEL). Projection is not a PS4 GNM measurement.")
    lines.append("")
    lines.append("## Host 720p/1080p resolution validation (MEASURED-HOST, p81 baseline software backend)")
    lines.append("")
    rv = result.get("resolution_validation", {})
    if rv.get("status") != "measured":
        lines.append("No resolution samples supplied.")
    else:
        lines.append("| Resolution | Runs x frames | Pooled frame mean/p95/p99/max ms | Over 16.667 ms / over 33.333 ms frames | render_targets current bytes | Linear proj vs measured render mean | 60fps sim fps / missed | 30fps sim fps / missed |")
        lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
        for label, row in sorted(rv["by_resolution"].items()):
            fs = row["frame_summary_all_frames"]
            lc = row.get("linear_projection_comparison") or {}
            s60 = row["pacing"].get("60fps", {}).get("measured_vsync_sim", {}).get("aggregate", {})
            s30 = row["pacing"].get("30fps", {}).get("measured_vsync_sim", {}).get("aggregate", {})
            frames_per_run = row["frames_per_run"][0] if row["frames_per_run"] else 0
            lines.append(
                f"| {label} ({row['width']}x{row['height']}) | {row['runs']} x {frames_per_run} | "
                f"{fs['mean']}/{fs['p95']}/{fs['p99']}/{fs['max']} | "
                f"{row['frames_over_budget']}/{row['frames_total']} / {row['frames_over_hard_cap']}/{row['frames_total']} | "
                f"{row['render_targets_memory'].get('current_bytes')} (single RGBA8 {row['single_rgba8_frame_bytes']}) | "
                f"{lc.get('render_mean_ms')} vs {lc.get('measured_render_mean_ms')} ms (+{lc.get('projection_overestimate_pct')}%) | "
                f"{s60.get('presented_frames_per_second', {}).get('median')} / {s60.get('missed_vsyncs', {}).get('median')} | "
                f"{s30.get('presented_frames_per_second', {}).get('median')} / {s30.get('missed_vsyncs', {}).get('median')} |"
            )
        lines.append("")
        lines.append("Baseline p81 software backend (unoptimized), 120 ticks boot_logo on the developer VM; not PS4 GNM "
                     "hardware. The pure pixel-scaling projection overestimates because fixed per-frame draw overhead "
                     "is not pixel-proportional. Telemetry render_targets counts one RGBA8 frame only, whereas the PS4 "
                     "layout model assumes 3 scanout + UI/compose + depth (see table above).")
    lines.append("")
    lines.append("## GPU analytical model (MODEL)")
    lines.append("")
    lines.append(
        "| Workload | Draws mean/max | Submit ms @6.2us mean/max | @2us mean |"
    )
    lines.append("|---|---:|---:|---:|")
    for name, row in result["gpu_model"]["draw_submission"]["workloads"].items():
        lines.append(
            f"| {name} | {row['draw_calls_mean']}/{row['draw_calls_max']} | "
            f"{row['draw_submit_ms_at_mean_6_2us']}/{row['draw_submit_ms_at_max_6_2us']} | "
            f"{row['draw_submit_ms_at_mean_2us']} |"
        )
    lines.append("")
    lines.append("| Target | Overdraw 1x %BW | 2x %BW | 4x %BW |")
    lines.append("|---|---:|---:|---:|")
    for key, rows in result["gpu_model"]["fill_bandwidth"]["by_target"].items():
        by_od = {row["overdraw"]: row["pct_of_176gbs"] for row in rows}
        lines.append(f"| {key} | {by_od[1]} | {by_od[2]} | {by_od[4]} |")
    lines.append("")
    lines.append("## Checks")
    lines.append("")
    for check in result["checks"]:
        lines.append(f"- `{'PASS' if check['ok'] else 'FAIL'}` `{check['id']}` — {check['detail']}")
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    for finding in result["findings"]:
        lines.append(f"- **{finding['id']}** [{finding['label']}]: {finding['detail']}")
    lines.append("")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="p34 helper: PS4 720p/1080p frame-pacing + buffer-budget model"
    )
    parser.add_argument("--base-dir", default="", help="repository root (default: inferred)")
    parser.add_argument("--baselines", default="", help="p81 host_baselines.json")
    parser.add_argument("--footprint", default="", help="p81 memory_footprint_model.json")
    parser.add_argument("--movies", default="", help="prepared_movies_manifest.json")
    parser.add_argument("--audio", default="", help="audio extracted_manifest.json")
    parser.add_argument("--frame-samples", default="", help="compact per-frame samples JSON")
    parser.add_argument("--resolution-samples", default="", help="compact 720p/1080p samples JSON")
    parser.add_argument("--json-out", default="", help="write JSON result here")
    parser.add_argument("--md-out", default="", help="write Markdown report here")
    parser.add_argument("--extract-frames", default="", help="extract frame samples from this runs/ dir and exit")
    parser.add_argument("--frames-out", default="", help="output path for --extract-frames")
    parser.add_argument("--extract-resolution", default="", help="extract 720p/1080p samples from this dir and exit")
    parser.add_argument("--resolution-out", default="", help="output path for --extract-resolution")
    parser.add_argument("--quiet", action="store_true", help="suppress stdout summary")
    return parser


def _write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.extract_frames:
        runs_dir = Path(args.extract_frames).resolve()
        if not runs_dir.is_dir():
            print(f"error: runs dir not found: {runs_dir}", file=sys.stderr)
            return 2
        data = extract_frame_samples(runs_dir)
        if not data["workloads"]:
            print(f"error: no runtime_session_*.log with PERF_FRAME samples in {runs_dir}", file=sys.stderr)
            return 2
        text = json.dumps(data, indent=2, sort_keys=True) + "\n"
        if args.frames_out:
            _write_lf(Path(args.frames_out), text)
            if not args.quiet:
                runs = sum(len(v) for v in data["workloads"].values())
                frames = sum(len(r["frames"]) for v in data["workloads"].values() for r in v)
                print(f"wrote {args.frames_out}: workloads={list(data['workloads'])} runs={runs} frames={frames}")
        elif not args.quiet:
            print(text)
        return 0
    if args.extract_resolution:
        res_dir = Path(args.extract_resolution).resolve()
        if not res_dir.is_dir():
            print(f"error: resolution dir not found: {res_dir}", file=sys.stderr)
            return 2
        data = extract_resolution_samples(res_dir)
        if not data["runs"]:
            print(
                f"error: no runtime_session_software_(720p|1080p)_run*.log with PERF_FRAME samples in {res_dir}",
                file=sys.stderr,
            )
            return 2
        text = json.dumps(data, indent=2, sort_keys=True) + "\n"
        if args.resolution_out:
            _write_lf(Path(args.resolution_out), text)
            if not args.quiet:
                runs = len(data["runs"])
                frames = sum(len(r["total_ms"]) for r in data["runs"])
                res = sorted({r["resolution"] for r in data["runs"]})
                print(f"wrote {args.resolution_out}: resolutions={res} runs={runs} frames={frames}")
        elif not args.quiet:
            print(text)
        return 0
    try:
        result, markdown = run_analysis(args)
    except FileNotFoundError as exc:
        print(f"error: missing input: {exc}", file=sys.stderr)
        return 2
    json_text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        _write_lf(Path(args.json_out), json_text)
    if args.md_out:
        _write_lf(Path(args.md_out), markdown)
    if not args.quiet:
        summary = result["summary"]
        print(
            f"p34 budget model: checks {summary['checks_passed']}/{summary['checks_total']} ok={summary['ok']} "
            f"targets={len(summary['targets'])} pacing={result['pacing']['status']} "
            f"resolution_validation={summary.get('resolution_validation')}"
        )
        if not args.json_out and not args.md_out:
            print(markdown)
    return 0 if result["summary"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
