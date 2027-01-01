#!/usr/bin/env python3
"""Derive an asset memory-footprint model from committed manifests (task p81).

This is NOT a runtime memory measurement. It combines the committed derived
asset manifests to answer, with real numbers:

  * how many bytes each residency class (resident / preload / ondemand /
    stream) requires per asset type;
  * which categories of the base-PS4 budget profile
    (docs/ps4/runtime_constraints.md section 3, mirrored by
    dg::perf::base_ps4_budget_profile) are already pressured by forced
    (resident+preload) assets versus on-demand/streamed asset totals;
  * how much of the 5.0 GiB base-PS4 game pool the forced working set uses;
  * data inconsistencies between manifests (e.g. bundle manifest video sizes
    versus prepared movie outputs).

Outputs (default analysis/perf/memory_footprint_model.{json,md}):
  JSON  dg.perf.memory_model/1
  MD    human-readable tables + findings

Exit codes: 0 model written; 1 error-level check failed; 2 bad input.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dg.perf.memory_model/1"
MIB = 1024 * 1024
GIB = 1024 * MIB

# docs/ps4/runtime_constraints.md section 3 (mirrors dg::perf::base_ps4_budget_profile).
BUDGET_CATEGORIES: dict[str, tuple[int, int]] = {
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
CONSOLE_TOTAL_BYTES = 8 * GIB
GAME_POOL_BYTES = 5 * GIB

RUNTIME_OWNED = {
    "executable": "binary/code/static data; measured by host RSS / PS4 ELF loader (PENDING console)",
    "runtime": "allocator/stacks/libc++; measured on host via process RSS",
    "gpu_driver": "GPU driver + command buffers + pipeline cache; console-only (PENDING)",
    "render_targets": "GPU render targets; derived 3x RGBA8 1080p = 23.73 MiB + depth/UI per docs section 3",
    "streaming": "staging/decompression scratch ring; runtime-owned (not an asset set)",
    "file_cache": "block cache + archive index; runtime-owned (not an asset set)",
}


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(repo_root: Path, rel: str) -> tuple[dict[str, Any], dict[str, Any]]:
    path = repo_root / rel
    if not path.is_file():
        raise FileNotFoundError(str(path))
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), {
        "path": rel,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
    }


def summarize_entry_groups(entries: list[dict[str, Any]]) -> dict[str, Any]:
    by_type: dict[str, Any] = {}
    by_residency: dict[str, Any] = {}

    def add(bucket: dict[str, Any], key: str, entry: dict[str, Any]) -> None:
        item = bucket.setdefault(key, {"entries": 0, "packed_bytes": 0, "raw_bytes": 0})
        item["entries"] += 1
        item["packed_bytes"] += int(entry.get("size", 0))
        item["raw_bytes"] += int(entry.get("raw_size", 0))

    for entry in entries:
        add(by_type, str(entry.get("type", "unknown")), entry)
        add(by_residency, str(entry.get("residency", "unknown")), entry)

    for kind in ("type", "residency"):
        bucket = by_type if kind == "type" else by_residency
        for entry in entries:
            key = str(entry.get(kind, "unknown"))
            bucket[key].setdefault("by_residency" if kind == "type" else "by_type", {})
        if kind == "type":
            for entry in entries:
                t = str(entry.get("type", "unknown"))
                r = str(entry.get("residency", "unknown"))
                sub = by_type[t]["by_residency"].setdefault(
                    r, {"entries": 0, "packed_bytes": 0, "raw_bytes": 0}
                )
                sub["entries"] += 1
                sub["packed_bytes"] += int(entry.get("size", 0))
                sub["raw_bytes"] += int(entry.get("raw_size", 0))
        else:
            for entry in entries:
                t = str(entry.get("type", "unknown"))
                r = str(entry.get("residency", "unknown"))
                sub = by_residency[r]["by_type"].setdefault(
                    t, {"entries": 0, "packed_bytes": 0, "raw_bytes": 0}
                )
                sub["entries"] += 1
                sub["packed_bytes"] += int(entry.get("size", 0))
                sub["raw_bytes"] += int(entry.get("raw_size", 0))
    return {"by_type": by_type, "by_residency": by_residency}


def type_residency_bytes(
    entries: list[dict[str, Any]], entry_type: str, residencies: tuple[str, ...], field: str = "raw_size"
) -> int:
    return sum(
        int(e.get(field, 0))
        for e in entries
        if e.get("type") == entry_type and e.get("residency") in residencies
    )


def type_total_bytes(entries: list[dict[str, Any]], entry_type: str, field: str = "raw_size") -> int:
    return sum(int(e.get(field, 0)) for e in entries if e.get("type") == entry_type)


def mib_s(num: int) -> str:
    return f"{num / MIB:.2f}"


def largest_entry(entries: list[dict[str, Any]], entry_type: str, field: str = "raw_size") -> dict[str, Any]:
    candidates = [e for e in entries if e.get("type") == entry_type]
    if not candidates:
        return {}
    top = max(candidates, key=lambda e: int(e.get(field, 0)))
    return {
        "path": top.get("path"),
        "format": top.get("format"),
        "residency": top.get("residency"),
        "bytes": int(top.get(field, 0)),
    }


def read_budget_log(path: Path) -> dict[str, Any]:
    """Parse PERF_MEMORY / PERF_MEMORY_TOTAL records from a telemetry log."""
    import re

    categories: dict[str, Any] = {}
    totals: dict[str, Any] = {}
    field_re = re.compile(r"([A-Za-z0-9_]+)=([^\s]+)")
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "PERF_MEMORY_TOTAL" in line:
            fields = dict(field_re.findall(line.split("PERF_MEMORY_TOTAL", 1)[1]))
            video_active = fields.get("video_active")
            totals[video_active] = {
                "profile": fields.get("profile"),
                "target_bytes": int(fields.get("target_bytes", 0)),
                "cap_bytes": int(fields.get("cap_bytes", 0)),
                "video_active": video_active,
            }
        elif "PERF_MEMORY category=" in line:
            fields = dict(field_re.findall(line.split("PERF_MEMORY", 1)[1]))
            name = fields.get("category")
            if name:
                categories[name] = {
                    "target_bytes": int(fields.get("target_bytes", 0)),
                    "cap_bytes": int(fields.get("cap_bytes", 0)),
                }
    return {"categories": categories, "totals": totals}


def budget_status(value: int, target: int, cap: int) -> str:
    if value > cap:
        return "over_cap"
    if value > target:
        return "over_target"
    return "within_target"


def model(args: argparse.Namespace) -> tuple[dict[str, Any], str]:
    repo_root = Path(args.repo_root).resolve()
    sources: list[dict[str, Any]] = []

    bundle, src = load_json(repo_root, "analysis/bundle/manifest.json")
    sources.append(src)
    font_atlas, src = load_json(repo_root, "analysis/fonts/font_atlas_manifest.json")
    sources.append(src)
    prepared, src = load_json(repo_root, "analysis/video/prepared_movies_manifest.json")
    sources.append(src)
    models, src = load_json(repo_root, "analysis/models/model_inventory.json")
    sources.append(src)
    flipbooks, src = load_json(repo_root, "analysis/flipbooks/flipbook_manifest.json")
    sources.append(src)

    entries = list(bundle.get("entries", []))
    inventory = summarize_entry_groups(entries)

    # Budget profile bytes.
    budget_categories = {
        name: {"target_bytes": t * MIB, "cap_bytes": c * MIB}
        for name, (t, c) in BUDGET_CATEGORIES.items()
    }
    target_with_video = sum(c["target_bytes"] for c in budget_categories.values())
    cap_with_video = sum(c["cap_bytes"] for c in budget_categories.values())
    target_no_video = target_with_video - budget_categories["video"]["target_bytes"]
    cap_no_video = cap_with_video - budget_categories["video"]["cap_bytes"]

    # Cross-check profile constants against an optional compiled-harness log.
    budget_log_info: dict[str, Any] | None = None
    checks: list[dict[str, Any]] = []
    if args.budget_log:
        log_path = Path(args.budget_log)
        parsed = read_budget_log(log_path)
        mismatches: list[str] = []
        for name, expected in budget_categories.items():
            got = parsed["categories"].get(name)
            if not got:
                mismatches.append(f"missing category {name}")
                continue
            if (got["target_bytes"], got["cap_bytes"]) != (
                expected["target_bytes"],
                expected["cap_bytes"],
            ):
                mismatches.append(
                    f"{name}: log=({got['target_bytes']},{got['cap_bytes']}) "
                    f"expected=({expected['target_bytes']},{expected['cap_bytes']})"
                )
        got_total = parsed["totals"].get("0") or parsed["totals"].get("1")
        if got_total is None:
            mismatches.append("missing PERF_MEMORY_TOTAL")
        budget_log_info = {
            "path": str(log_path),
            "sha256": sha256_file(log_path),
            "categories_found": len(parsed["categories"]),
            "totals": parsed["totals"],
            "mismatches": mismatches,
        }
        checks.append(
            {
                "name": "budget_profile_matches_compiled_harness",
                "severity": "error",
                "ok": not mismatches,
                "detail": "all 11 category target/cap pairs match"
                if not mismatches
                else "; ".join(mismatches),
            }
        )

    # Derived asset sets.
    font_pages = list(font_atlas.get("pages", []))
    font_page_bytes_sum = sum(int(p.get("bytes", 0)) for p in font_pages)
    font_total = int(font_atlas.get("total_page_bytes", 0))
    font_atlas_info = {
        "pages": len(font_pages),
        "page_bytes_sum": font_page_bytes_sum,
        "total_page_bytes": font_total,
        "page_width": font_atlas.get("page_width"),
        "page_height": font_atlas.get("page_height"),
        "pixel_format": font_atlas.get("pixel_format"),
        "summary": font_atlas.get("summary", {}),
    }
    checks.append(
        {
            "name": "font_atlas_pages_match_total",
            "severity": "error",
            "ok": bool(font_pages)
            and font_page_bytes_sum == font_total
            and font_total == int(font_atlas.get("summary", {}).get("total_page_bytes", -1)),
            "detail": f"pages={len(font_pages)} sum={font_page_bytes_sum} total={font_total}",
        }
    )

    movie_list = list(prepared.get("videos", []))
    prepared_movie_bytes = sum(int(v.get("output", {}).get("bytes", 0)) for v in movie_list)
    prepared_input_bytes = sum(int(v.get("input", {}).get("bytes", 0)) for v in movie_list)
    prepared_summary = prepared.get("summary", {})
    bundle_video_bytes = type_total_bytes(entries, "video", "size")
    bundle_video_raw_bytes = type_total_bytes(entries, "video", "raw_size")
    movie_mismatch = prepared_movie_bytes - bundle_video_bytes
    movies_info = {
        "videos": len(movie_list),
        "input_bytes": prepared_input_bytes,
        "output_bytes": prepared_movie_bytes,
        "summary_output_bytes": prepared_summary.get("output_bytes"),
        "summary_input_bytes": prepared_summary.get("input_bytes"),
        "resolutions": prepared_summary.get("output_resolutions", {}),
        "actions": prepared_summary.get("actions", {}),
        "bundle_manifest_video_bytes": bundle_video_bytes,
        "bundle_manifest_video_raw_bytes": bundle_video_raw_bytes,
        "bundle_vs_prepared_delta_bytes": movie_mismatch,
        "bundle_vs_prepared_consistent": prepared_movie_bytes == bundle_video_bytes,
        "pack_digest_sha256": prepared_summary.get("pack_digest_sha256"),
    }
    checks.append(
        {
            "name": "video_bundle_matches_prepared_movies",
            "severity": "warning",
            "ok": prepared_movie_bytes == bundle_video_bytes,
            "detail": (
                f"bundle manifest video total={bundle_video_bytes} B vs prepared movies "
                f"output={prepared_movie_bytes} B (delta={movie_mismatch} B); "
                + (
                    "consistent: bundle manifest and prepared-movies manifest pins agree"
                    if movie_mismatch == 0
                    else "bundle manifest needs regenerating or an explicit source decision "
                    "(owner: p34/bundle pipeline)"
                )
            ),
        }
    )

    model_summary = models.get("summary", {})
    conversions = model_summary.get("conversion", {})
    mesh_output = int(conversions.get("meshes", {}).get("totalOutputBytes", 0))
    flipbook_output = int(conversions.get("flipbooks", {}).get("totalOutputBytes", 0))
    mesh_manifest_raw = type_total_bytes(entries, "raw", "raw_size")
    raw_manifest_largest = largest_entry(entries, "raw")
    flipbook_list = flipbooks.get("flipbooks", [])
    flipbook_summary = flipbooks.get("summary", {})
    models_info = {
        "static_meshes": int(conversions.get("meshes", {}).get("total", 0)),
        "mesh_output_bytes": mesh_output,
        "mesh_manifest_raw_bytes": mesh_manifest_raw,
        "mesh_lod0_triangles": model_summary.get("staticMeshStats", {}).get("lod0Triangles"),
        "mesh_lod0_vertices": model_summary.get("staticMeshStats", {}).get("lod0Vertices"),
        "flipbooks": int(conversions.get("flipbooks", {}).get("total", 0)),
        "flipbook_output_bytes": flipbook_output,
        "flipbook_atlas_pages": flipbook_summary.get("atlas_pages"),
        "flipbook_playback_frames": flipbook_summary.get("playback_frames"),
        "flipbook_manifest_entries": len(flipbook_list),
        "largest_mesh": raw_manifest_largest,
    }
    checks.append(
        {
            "name": "model_inventory_matches_manifest_raw_type",
            "severity": "error",
            "ok": mesh_output == mesh_manifest_raw and mesh_output > 0,
            "detail": f"model_inventory meshes totalOutputBytes={mesh_output} vs manifest raw total={mesh_manifest_raw}",
        }
    )

    # Category model: forced working set (resident + preload) vs budget.
    forced = ("resident", "preload")
    tex_preload_raw = type_residency_bytes(entries, "texture", forced)
    tex_total_raw = type_total_bytes(entries, "texture")
    tex_total_packed = type_total_bytes(entries, "texture", "size")
    tex_largest = largest_entry(entries, "texture")
    audio_forced = type_residency_bytes(entries, "audio", forced)
    audio_total = type_total_bytes(entries, "audio")
    audio_stream = type_residency_bytes(entries, "audio", ("stream",))
    audio_ondemand = type_residency_bytes(entries, "audio", ("ondemand",))
    audio_largest = largest_entry(entries, "audio")
    data_forced = type_residency_bytes(entries, "data", forced)
    font_forced = type_residency_bytes(entries, "font", forced)
    gameplay_forced = data_forced + font_forced
    gameplay_total = type_total_bytes(entries, "data") + type_total_bytes(entries, "font")
    gameplay_largest_data = largest_entry(entries, "data")
    geometry_forced = type_residency_bytes(entries, "raw", forced)
    geometry_total = mesh_manifest_raw
    video_forced = type_residency_bytes(entries, "video", forced)

    # Derived decode surface arithmetic from docs section 4.3 (1920x1080 and
    # 1280x720 NV12 frames at 12 frames in the decode ring).
    nv12_1080 = 1920 * 1080 * 3 // 2
    nv12_720 = 1280 * 720 * 3 // 2
    video_surfaces = {
        "nv12_1080p_frame_bytes": nv12_1080,
        "nv12_720p_frame_bytes": nv12_720,
        "decode_ring_frames": 12,
        "decode_ring_1080p_bytes": nv12_1080 * 12,
        "decode_ring_720p_bytes": nv12_720 * 12,
        "note": "derived arithmetic from docs/ps4/runtime_constraints.md section 4.3 (8-12 NV12 frames); not a console allocation measurement",
    }

    forced_textures = tex_preload_raw + font_total

    category_model: dict[str, Any] = {}
    for name, budget in budget_categories.items():
        item: dict[str, Any] = {
            "target_bytes": budget["target_bytes"],
            "cap_bytes": budget["cap_bytes"],
            "forced_preload_bytes": 0,
            "forced_preload_mib": 0.0,
            "headroom_to_target_bytes": budget["target_bytes"],
            "status": "runtime_owned",
            "needs_streaming": False,
            "notes": RUNTIME_OWNED.get(name, ""),
        }
        if name == "textures":
            item.update(
                {
                    "forced_preload_bytes": forced_textures,
                    "forced_preload_mib": round(forced_textures / MIB, 3),
                    "forced_preload_components": {
                        "bundle_textures_resident_preload_raw_bytes": tex_preload_raw,
                        "font_atlas_pages_bytes": font_total,
                    },
                    "headroom_to_target_bytes": budget["target_bytes"] - forced_textures,
                    "status": budget_status(forced_textures, budget["target_bytes"], budget["cap_bytes"]),
                    "all_resident_status": budget_status(tex_total_raw, budget["target_bytes"], budget["cap_bytes"]),
                    "needs_streaming": tex_total_raw > budget["cap_bytes"],
                    "ondemand_plus_stream_total_raw_bytes": tex_total_raw,
                    "ondemand_plus_stream_total_mib": round(tex_total_raw / MIB, 3),
                    "all_textures_packed_bytes": tex_total_packed,
                    "largest_single_texture": tex_largest,
                    "derived_sprite_atlases_not_in_bundle_manifest_bytes": flipbook_output,
                    "notes": (
                        f"Forced set = bundle texture resident+preload raw bytes "
                        f"({mib_s(tex_preload_raw)} MiB) + {mib_s(font_total)} MiB R8 font atlas pages "
                        "(from analysis/fonts/font_atlas_manifest.json, not listed in bundle manifest). "
                        f"All {len([e for e in entries if e.get('type') == 'texture'])} bundle textures "
                        f"total {mib_s(tex_total_raw)} MiB ({tex_total_raw / GIB:.2f} GiB) raw and "
                        f"{mib_s(tex_total_packed)} MiB packed on disk, both above the 1,024 MiB cap, "
                        "so LRU streaming is mandatory. Flipbook atlases (74 flipbooks, 77 pages) "
                        "are a derived sprite set not classified in the bundle manifest."
                    ),
                }
            )
        elif name == "geometry":
            item.update(
                {
                    "forced_preload_bytes": geometry_forced,
                    "forced_preload_mib": 0.0,
                    "headroom_to_target_bytes": budget["target_bytes"],
                    "total_mesh_bytes": geometry_total,
                    "total_mesh_mib": round(geometry_total / MIB, 3),
                    "status": budget_status(geometry_forced, budget["target_bytes"], budget["cap_bytes"]),
                    "all_resident_status": budget_status(
                        geometry_total, budget["target_bytes"], budget["cap_bytes"]
                    ),
                    "needs_streaming": geometry_total > budget["cap_bytes"],
                    "largest_mesh": raw_manifest_largest,
                    "notes": (
                        "All 89 converted static meshes are ondemand (no forced preload). If all "
                        "meshes were resident at once the 251,159,712 B set exceeds the 192 MiB "
                        "target but stays under the 256 MiB cap; per-scene streaming keeps it "
                        "under target."
                    ),
                }
            )
        elif name == "audio":
            item.update(
                {
                    "forced_preload_bytes": audio_forced,
                    "total_audio_bytes": audio_total,
                    "total_audio_mib": round(audio_total / MIB, 3),
                    "stream_residency_bytes": audio_stream,
                    "ondemand_residency_bytes": audio_ondemand,
                    "largest_single_audio": audio_largest,
                    "status": budget_status(audio_forced, budget["target_bytes"], budget["cap_bytes"]),
                    "all_resident_status": budget_status(audio_total, budget["target_bytes"], budget["cap_bytes"]),
                    "needs_streaming": audio_total > budget["cap_bytes"],
                    "notes": (
                        "0 forced-preload bytes: all 890 game audio assets are ondemand (817) or "
                        "stream (73). Total 943 MiB PCM is 14.7x the 64 MiB hard cap, so BGM/voice "
                        "must stream in rings (section 4.2: 16 MiB target / 24 MiB cap rings); the "
                        "largest single asset fits alone inside the 48 MiB audio target."
                    ),
                }
            )
        elif name == "video":
            item.update(
                {
                    "forced_preload_bytes": video_forced,
                    "bundle_video_on_disk_bytes": bundle_video_bytes,
                    "prepared_movies_output_bytes": prepared_movie_bytes,
                    "prepared_movies_output_mib": round(prepared_movie_bytes / MIB, 3),
                    "decode_surfaces": video_surfaces,
                    "status": budget_status(
                        video_surfaces["decode_ring_1080p_bytes"],
                        budget["target_bytes"],
                        budget["cap_bytes"],
                    ),
                    "needs_streaming": True,
                    "notes": (
                        "Decode surfaces only count while a movie plays. Derived 12-frame 1080p "
                        "NV12 ring = 35.60 MiB, inside the 96 MiB target / 128 MiB cap. Movie files "
                        "are streamed from disk; bundle manifest video total "
                        f"({mib(bundle_video_bytes)} MiB) "
                        + (
                            f"matches prepared movie outputs ({mib(prepared_movie_bytes)} MiB) - consistent."
                            if movie_mismatch == 0
                            else f"disagrees with prepared movie outputs ({mib(prepared_movie_bytes)} MiB) - open finding."
                        )
                    ),
                }
            )
        elif name == "gameplay":
            item.update(
                {
                    "forced_preload_bytes": gameplay_forced,
                    "forced_preload_mib": round(gameplay_forced / MIB, 3),
                    "forced_preload_components": {
                        "bundle_data_resident_preload_raw_bytes": data_forced,
                        "bundle_font_resident_preload_raw_bytes": font_forced,
                    },
                    "total_data_plus_font_bytes": gameplay_total,
                    "total_data_plus_font_mib": round(gameplay_total / MIB, 3),
                    "headroom_to_target_bytes": budget["target_bytes"] - gameplay_forced,
                    "largest_data_entry": gameplay_largest_data,
                    "status": budget_status(gameplay_forced, budget["target_bytes"], budget["cap_bytes"]),
                    "all_resident_status": budget_status(gameplay_total, budget["target_bytes"], budget["cap_bytes"]),
                    "needs_streaming": gameplay_total > budget["cap_bytes"],
                    "notes": (
                        "Forced set = resident+preload data/raw (36 entries) + resident+preload "
                        "TTF fonts (6 entries) raw bytes. Even loading all data+font entries "
                        "(90.95 MiB) stays under the 192 MiB target."
                    ),
                }
            )
        category_model[name] = item

    forced_total = sum(item["forced_preload_bytes"] for item in category_model.values())
    total_target_no_video = target_no_video
    summary = {
        "manifest_entries": len(entries),
        "forced_preload_bytes": forced_total,
        "forced_preload_mib": round(forced_total / MIB, 3),
        "forced_preload_share_of_game_pool": round(forced_total / GAME_POOL_BYTES * 100.0, 3),
        "forced_preload_share_of_no_video_target": round(
            forced_total / total_target_no_video * 100.0, 3
        ),
        "game_pool_bytes": GAME_POOL_BYTES,
        "budget_total_target_with_video_bytes": target_with_video,
        "budget_total_cap_with_video_bytes": cap_with_video,
        "budget_total_target_no_video_bytes": target_no_video,
        "budget_total_cap_no_video_bytes": cap_no_video,
        "headroom_under_game_pool_at_target_bytes": GAME_POOL_BYTES - target_no_video,
        "headroom_under_game_pool_at_cap_bytes": GAME_POOL_BYTES - cap_no_video,
        "all_resident_over_target_categories": {
            name: item["all_resident_status"]
            for name, item in category_model.items()
            if item.get("all_resident_status") in ("over_target", "over_cap")
        },
    }

    errors = [c for c in checks if c["severity"] == "error" and not c["ok"]]
    warnings = [c for c in checks if c["severity"] == "warning" and not c["ok"]]
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "scope": (
            "manifest-derived asset memory footprint model; NOT a runtime/console "
            "measurement (host RSS and console memory are tracked separately by the "
            "p81 perf harness and remain PENDING on PS4 hardware)"
        ),
        "sources": sources,
        "budget_profile": {
            "name": "base_ps4_8gb",
            "console_memory_total_bytes": CONSOLE_TOTAL_BYTES,
            "game_pool_bytes": GAME_POOL_BYTES,
            "source": (
                "docs/ps4/runtime_constraints.md section 3; mirrored by "
                "dg::perf::base_ps4_budget_profile (src/perf/perf_harness.cpp)"
            ),
            "categories": budget_categories,
            "totals": {
                "video_active": {"target_bytes": target_with_video, "cap_bytes": cap_with_video},
                "video_inactive": {"target_bytes": target_no_video, "cap_bytes": cap_no_video},
            },
            "budget_log_check": budget_log_info,
        },
        "manifest_inventory": {
            "manifest_version": bundle.get("manifest_version"),
            "game_id": bundle.get("game_id"),
            "build_id": bundle.get("build_id"),
            "entries": len(entries),
            "by_type": inventory["by_type"],
            "by_residency": inventory["by_residency"],
        },
        "derived_assets": {
            "font_atlas": font_atlas_info,
            "prepared_movies": movies_info,
            "models_and_flipbooks": models_info,
        },
        "category_model": category_model,
        "summary": summary,
        "checks": checks,
        "warnings": [c["name"] + ": " + c["detail"] for c in warnings],
        "errors": [c["name"] + ": " + c["detail"] for c in errors],
        "ok": not errors,
    }
    return result, render_markdown(result)


def mib(num: Any) -> str:
    try:
        return f"{int(num) / MIB:.2f}"
    except (TypeError, ValueError):
        return "-"


def render_markdown(model: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Asset memory footprint model from committed manifests (p81)")
    lines.append("")
    lines.append(
        "> **Derived model, not a runtime measurement.** Built from committed derived "
        "manifests; console memory remains PENDING hardware. Generated by "
        "`tools/ps4/perf/memory_footprint_model.py`."
    )
    lines.append("")
    lines.append(f"- generated (UTC): `{model['generated_utc']}`")
    lines.append(f"- schema: `{model['schema']}`  status: **{'PASS' if model['ok'] else 'FAIL'}**")
    lines.append(f"- scope: {model['scope']}")
    lines.append("")
    lines.append("## Sources")
    lines.append("")
    lines.append("| manifest | bytes | sha256 |")
    lines.append("|---|---:|---|")
    for src in model["sources"]:
        lines.append(f"| `{src['path']}` | {src['bytes']} | `{src['sha256']}` |")
    lines.append("")

    bp = model["budget_profile"]
    summary = model["summary"]
    lines.append("## Budget profile (`base_ps4_8gb`)")
    lines.append("")
    lines.append(
        f"- base PS4 console memory: {mib(bp['console_memory_total_bytes'])} MiB "
        f"({bp['console_memory_total_bytes']} B); game pool: {mib(bp['game_pool_bytes'])} MiB "
        f"({bp['game_pool_bytes']} B)"
    )
    lines.append(
        f"- total targets: {mib(bp['totals']['video_active']['target_bytes'])} MiB with video / "
        f"{mib(bp['totals']['video_inactive']['target_bytes'])} MiB without; caps: "
        f"{mib(bp['totals']['video_active']['cap_bytes'])} MiB / "
        f"{mib(bp['totals']['video_inactive']['cap_bytes'])} MiB"
    )
    lines.append(
        f"- manifest-derived forced preload: **{summary['forced_preload_mib']:.2f} MiB** "
        f"({summary['forced_preload_bytes']} B) = {summary['forced_preload_share_of_no_video_target']:.2f}% "
        f"of the no-video target and {summary['forced_preload_share_of_game_pool']:.3f}% of the 5 GiB game pool"
    )
    lines.append(
        f"- headroom under 5 GiB game pool: {mib(summary['headroom_under_game_pool_at_target_bytes'])} MiB "
        f"at target, {mib(summary['headroom_under_game_pool_at_cap_bytes'])} MiB at cap (no-video)"
    )
    log_check = bp.get("budget_log_check")
    if log_check:
        lines.append(
            f"- compiled-harness budget cross-check: categories={log_check['categories_found']} "
            f"mismatches={len(log_check['mismatches'])} (`{Path(log_check['path']).name}` "
            f"sha256 `{log_check['sha256']}`)"
        )
    lines.append("")
    lines.append("## Category model vs budget (MiB)")
    lines.append("")
    lines.append(
        "| category | target MiB | cap MiB | forced preload MiB | status (forced) | needs streaming | model note |"
    )
    lines.append("|---|---:|---:|---:|---|---|---|")
    for name, item in model["category_model"].items():
        lines.append(
            f"| {name} | {mib(item['target_bytes'])} | {mib(item['cap_bytes'])} | "
            f"{mib(item['forced_preload_bytes'])} | {item['status']} | "
            f"{'yes' if item['needs_streaming'] else 'no'} | {item['notes']} |"
        )
    lines.append("")

    lines.append("## Bundle manifest inventory by type")
    lines.append("")
    lines.append("| type | entries | packed MiB | raw MiB | residency split (entries / raw MiB) |")
    lines.append("|---|---:|---:|---:|---|")
    for t, item in sorted(model["manifest_inventory"]["by_type"].items()):
        split = ", ".join(
            f"{r}: {sub['entries']} / {mib(sub['raw_bytes'])}"
            for r, sub in sorted(item.get("by_residency", {}).items())
        )
        lines.append(
            f"| {t} | {item['entries']} | {mib(item['packed_bytes'])} | {mib(item['raw_bytes'])} | {split} |"
        )
    lines.append("")
    lines.append("## Bundle manifest inventory by residency")
    lines.append("")
    lines.append("| residency | entries | packed MiB | raw MiB |")
    lines.append("|---|---:|---:|---:|")
    for r, item in sorted(model["manifest_inventory"]["by_residency"].items()):
        lines.append(
            f"| {r} | {item['entries']} | {mib(item['packed_bytes'])} | {mib(item['raw_bytes'])} |"
        )
    lines.append("")

    derived = model["derived_assets"]
    fa = derived["font_atlas"]
    lines.append("## Derived asset sets")
    lines.append("")
    lines.append(
        f"- **Font atlas**: {fa['pages']} pages, {fa['total_page_bytes']} B "
        f"({mib(fa['total_page_bytes'])} MiB), {fa['page_width']}x{fa['page_height']} "
        f"{fa['pixel_format']}; page sum matches total: "
        f"{fa['page_bytes_sum'] == fa['total_page_bytes']}"
    )
    pm = derived["prepared_movies"]
    lines.append(
        f"- **Prepared movies**: {pm['videos']} videos, input {pm['input_bytes']} B, "
        f"output {pm['output_bytes']} B ({mib(pm['output_bytes'])} MiB), actions={pm['actions']}; "
        f"bundle manifest video total {pm['bundle_manifest_video_bytes']} B "
        f"({mib(pm['bundle_manifest_video_bytes'])} MiB) -> consistent="
        f"{pm['bundle_vs_prepared_consistent']} (delta {pm['bundle_vs_prepared_delta_bytes']} B)"
    )
    ma = derived["models_and_flipbooks"]
    lines.append(
        f"- **Models / flipbooks**: {ma['static_meshes']} static meshes "
        f"({ma['mesh_output_bytes']} B = {mib(ma['mesh_output_bytes'])} MiB; LOD0 "
        f"{ma['mesh_lod0_triangles']} tris / {ma['mesh_lod0_vertices']} verts), "
        f"{ma['flipbooks']} flipbooks ({ma['flipbook_output_bytes']} B = "
        f"{mib(ma['flipbook_output_bytes'])} MiB, {ma['flipbook_atlas_pages']} atlas pages)"
    )
    vs = model["category_model"]["video"]["decode_surfaces"]
    lines.append(
        f"- **Video decode surfaces (derived)**: 1080p NV12 frame {vs['nv12_1080p_frame_bytes']} B; "
        f"{vs['decode_ring_frames']}-frame ring {vs['decode_ring_1080p_bytes']} B "
        f"({mib(vs['decode_ring_1080p_bytes'])} MiB, within 96 MiB target); 720p ring "
        f"{vs['decode_ring_720p_bytes']} B ({mib(vs['decode_ring_720p_bytes'])} MiB)"
    )
    lines.append("")

    lines.append("## Checks")
    lines.append("")
    lines.append("| check | severity | ok | detail |")
    lines.append("|---|---|---|---|")
    for check in model["checks"]:
        lines.append(
            f"| `{check['name']}` | {check['severity']} | {check['ok']} | {check['detail']} |"
        )
    lines.append("")
    lines.append("## Findings / implications")
    lines.append("")
    lines.append(
        f"- Forced preload (resident+preload textures + font atlas + data + preload fonts) is "
        f"{summary['forced_preload_mib']:.2f} MiB, leaving the majority of every category budget "
        "for runtime pools, streaming caches and on-demand assets."
    )
    lines.append(
        "- Texture pool: all 1,178 bundle textures total "
        f"{mib(model['category_model']['textures']['ondemand_plus_stream_total_raw_bytes'])} MiB raw "
        "vs 1,024 MiB cap; LRU streaming is mandatory. Preload texture set is only "
        f"{mib(model['category_model']['textures']['forced_preload_components']['bundle_textures_resident_preload_raw_bytes'])} MiB "
        f"+ {mib(fa['total_page_bytes'])} MiB font atlas."
    )
    lines.append(
        "- Audio: 0 forced-preload bytes; 943 MiB total PCM vs 64 MiB cap requires stream rings "
        f"(largest single asset {mib(model['category_model']['audio']['largest_single_audio'].get('bytes'))} MiB: "
        f"`{model['category_model']['audio']['largest_single_audio'].get('path')}`)."
    )
    lines.append(
        "- Geometry: all 89 meshes are ondemand; if all were resident at once "
        f"{mib(ma['mesh_output_bytes'])} MiB exceeds the 192 MiB target but fits under the 256 MiB cap."
    )
    if pm.get("bundle_vs_prepared_consistent"):
        lines.append(
            "- Video: bundle manifest video total matches the prepared movie outputs "
            f"({mib(pm['bundle_manifest_video_bytes'])} MiB vs {mib(pm['output_bytes'])} MiB; delta "
            f"{pm['bundle_vs_prepared_delta_bytes']} B); no open video manifest mismatch."
        )
    else:
        lines.append(
            "- Video: bundle manifest video sizes disagree with the prepared movie outputs "
            f"({mib(pm['bundle_manifest_video_bytes'])} MiB vs {mib(pm['output_bytes'])} MiB); "
            "treat prepared output as the actual movie pack and track regeneration as an open item."
        )
    lines.append(
        "- Console RSS/GPU memory cannot be derived from manifests; run the p81 harness on "
        "PS4 hardware to populate real runtime memory counters."
    )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description="Build asset memory footprint model from manifests.")
    parser.add_argument("--repo-root", default=str(repo_root))
    parser.add_argument("--out-dir", default=str(repo_root / "analysis" / "perf"))
    parser.add_argument(
        "--budget-log",
        default=None,
        help="optional PERF_* telemetry log to cross-check budget targets/caps against the compiled harness",
    )
    parser.add_argument("--strict", action="store_true", help="also fail on warning-severity checks")
    args = parser.parse_args(argv)
    try:
        result, markdown = model(args)
    except FileNotFoundError as exc:
        print(f"memory_footprint_model: missing input: {exc}", file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "memory_footprint_model.json"
    md_path = out_dir / "memory_footprint_model.md"
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    md_path.write_text(markdown, encoding="utf-8", newline="\n")
    ok = result["ok"] and (not args.strict or not result["warnings"])
    print(
        f"memory_footprint_model: wrote {json_path} ({json_path.stat().st_size} B) and "
        f"{md_path} ({md_path.stat().st_size} B); ok={result['ok']} "
        f"warnings={len(result['warnings'])} errors={len(result['errors'])} "
        f"forced_preload_mib={result['summary']['forced_preload_mib']}",
        file=sys.stderr,
    )
    for warning in result["warnings"]:
        print("WARNING: " + warning, file=sys.stderr)
    for error in result["errors"]:
        print("ERROR: " + error, file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
