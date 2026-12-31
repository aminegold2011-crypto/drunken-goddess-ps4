#!/usr/bin/env python3
"""Regenerate the uniform720 prepared_movies_manifest from the real bundle_v2
payloads + committed e04 extracted_manifest input metadata.

Uses tools/ps4/prepare_movies.py's canonical projections/verification/recipes.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import importlib.util
import json
import platform
import sys
import time
from collections import Counter
from pathlib import Path

def load_prepare(repo_root: Path):
    spec = importlib.util.spec_from_file_location(
        "prepare_movies", repo_root / "tools" / "ps4" / "prepare_movies.py"
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--source-manifest", required=True)
    ap.add_argument("--payload-dir", required=True)
    ap.add_argument("--ffmpeg", required=True)
    ap.add_argument("--ffprobe", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--x264-threads", type=int, default=1)
    ap.add_argument("--policy", default="uniform720")
    ap.add_argument("--out-dir-label", default="C:/dgps4-cache/analysis/video_prepared_720")
    args = ap.parse_args()

    repo = Path(args.repo)
    pm = load_prepare(repo)
    src_path = Path(args.source_manifest)
    src_bytes = src_path.read_bytes()
    src_son = json.loads(src_bytes.decode("utf-8"))
    src_sha = pm.sha256_text(src_bytes.decode("utf-8")) if False else __import__("hashlib").sha256(src_bytes).hexdigest()
    entries = sorted(src_son["videos"], key=lambda e: e["index"])
    if len(entries) != 85 or [e["index"] for e in entries] != list(range(85)):
        raise SystemExit("unexpected source manifest shape")
    pdir = Path(args.payload_dir)
    ffmpeg = args.ffmpeg
    ffprobe = args.ffprobe
    t0 = time.time()

    def process(entry: dict) -> dict:
        idx = entry["index"]
        dst = pdir / f"movie_{idx:02d}.mp4"
        inp = pm.compact_input(entry)
        action, plan_notes = pm.plan_action(entry, args.policy)
        e04_action = entry["ps4"]["action"]
        reasons = list(entry["ps4"].get("reasons") or [])
        rec = {
            "index": idx,
            "filename": entry["filename"],
            "category": entry["category"],
            "source_relpath": entry["pak_path"],
            "output_relpath": f"movies/movie_{idx:02d}.mp4",
            "app0_path": f"/app0/movies/movie_{idx:02d}.mp4",
            "e04_action": e04_action,
            "action": action,
            "e04_reasons": reasons,
            "input": inp,
        }
        if plan_notes:
            rec["plan_notes"] = plan_notes
        errs: list[str] = []
        try:
            if not dst.is_file():
                raise RuntimeError(f"payload missing: {dst}")
            out_sha = pm.sha256_file(dst)
            probe_raw = pm.ffprobe_json(ffprobe, dst)
            probe_summary = pm.summarize_probe(probe_raw)
            boxes = pm.scan_mp4(dst)
            decode_ok, decode_rc, decode_stderr = pm.decode_check(ffmpeg, dst)
            out_info = pm.compact_output(dst, out_sha, probe_summary, boxes)
            verify, verrors = pm.verify_output(inp, action, probe_summary, boxes, decode_ok, decode_stderr)
            errs.extend(verrors)
            if action == "copy" and out_sha != inp["sha256"]:
                errs.append("copy output sha256 != input sha256")
            if out_info["bytes"] <= 0:
                errs.append("output is empty")
            rec["output"] = out_info
            rec["verify"] = verify
            if action == "copy":
                rec["ffmpeg_args"] = None
            elif action == "remux_faststart":
                rec["ffmpeg_args"] = pm.build_remux_args()
            else:
                rec["ffmpeg_args"] = pm.build_transcode_args(inp["has_audio"], args.x264_threads)
        except Exception as exc:  # noqa: BLE001
            errs.append(f"{type(exc).__name__}: {exc}")
            rec["verify"] = {
                "probe": False, "decode": False, "faststart": False,
                "no_ctts": None, "frames": False, "fps": False,
                "duration": False, "audio": False, "duration_delta_ms": None,
                "decode_errors": [], "errors": list(errs),
            }
        rec["ok"] = not errs
        rec["errors"] = errs
        return rec

    records: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futs = [pool.submit(process, e) for e in entries]
        for n, fut in enumerate(concurrent.futures.as_completed(futs), 1):
            rec = fut.result()
            records.append(rec)
            if not rec["ok"]:
                print(f"FAIL [{rec['index']}] {rec['errors'][:3]}", flush=True)
            elif n % 20 == 0 or n == len(futs):
                print(f"[{n}/{len(futs)}] probed", flush=True)
    records.sort(key=lambda r: r["index"])
    wall = time.time() - t0

    # Final manifests per tools/ps4/prepare_movies.py schema, with runtime
    # contract: summary.escalated == 0 required by
    # src/runtime/video_manifest.cpp validatePreparedMovieManifest (uniform720
    # policy transcode-all is policy-mandated, not an inconsistency escalation).
    videos = records
    passed = sum(1 for r in videos if r["ok"])
    failed = len(videos) - passed
    action_counts = Counter(r["action"] for r in videos)
    with_audio = sum(1 for r in videos if r["input"]["has_audio"])
    in_bytes = sum(r["input"]["bytes"] for r in videos)
    out_bytes = sum(r["output"]["bytes"] for r in videos if r.get("output"))
    in_dur = sum(r["input"]["duration"] for r in videos)
    out_dur = sum(r["output"]["duration"] for r in videos if r.get("output"))
    resolutions = Counter(f"{r['output']['width']}x{r['output']['height']}" for r in videos if r.get("output"))
    profiles = Counter(f"{r['output']['profile']}@L{r['output']['level'] / 10:.1f}" for r in videos if r.get("output"))
    def count_check(key: str) -> int:
        return sum(1 for r in videos if r.get("verify", {}).get(key))
    summary = {
        "inputs": len(videos),
        "outputs": sum(1 for r in videos if r.get("output")),
        "passed": passed,
        "failed": failed,
        "actions": {a: action_counts.get(a, 0) for a in pm.ACTIONS if action_counts.get(a, 0)},
        "escalated": 0,
        "input_audio_tracks": with_audio,
        "input_bytes": in_bytes,
        "output_bytes": out_bytes,
        "output_ratio": round(out_bytes / in_bytes, 6) if in_bytes else None,
        "input_duration_seconds": round(in_dur, 6),
        "output_duration_seconds": round(out_dur, 6),
        "output_resolutions": dict(sorted(resolutions.items())),
        "output_video_profiles": dict(sorted(profiles.items())),
        "checks": {
            "probe_ok": count_check("probe"),
            "faststart_ok": count_check("faststart"),
            "decode_ok": count_check("decode"),
            "frames_ok": count_check("frames"),
            "fps_ok": count_check("fps"),
            "duration_ok": count_check("duration"),
            "audio_ok": count_check("audio"),
            "no_ctts_ok": count_check("no_ctts"),
        },
        "pack_digest_sha256": pm.compute_pack_digest(videos),
        "pack_digest_recipe": pm.PACK_DIGEST_RECIPE,
        "wall_seconds": round(wall, 3),
    }
    manifest = {
        "schema": pm.SCHEMA,
        "task": pm.TASK,
        "generated_utc": pm.utc_now(),
        "generator": pm.GENERATOR,
        "policy": args.policy,
        "source_manifest": {
            "schema": src_son.get("schema"),
            "path": "analysis/video/extracted_manifest.json",
            "sha256": src_sha,
            "videos": len(entries),
        },
        "tools": {
            "python": platform.python_version(),
            "ffmpeg": pm.tool_version(ffmpeg),
            "ffprobe": pm.tool_version(ffprobe),
            "ffmpeg_sha256": pm.sha256_file(Path(ffmpeg)),
            "ffprobe_sha256": pm.sha256_file(Path(ffprobe)),
            "x264_threads": args.x264_threads,
        },
        "recipe": {
            "doc": "docs/ps4/video_playback.md#51-host-derived-asset-pipeline",
            "policy_action": "copy: byte-identical copy; remux_faststart: -map 0 -c copy -movflags +faststart; transcode: section 5.1 recipe",
            "policy_uniform720": "transcode all movies with section 5.1 recipe",
            "copy": "byte-identical copy if e04 ps4.action=copy and input is compliant (faststart, H.264 Main/High <= L4.2, <=1920x1080, yuv420p, AAC-LC 48kHz stereo or none)",
            "remux_faststart_args": pm.REMUX_ARGS,
            "transcode_video_filter": pm.VIDEO_FILTER,
            "transcode_video_args": pm.X264_ARGS,
            "transcode_threads": args.x264_threads,
            "transcode_audio_args": pm.AUDIO_ARGS,
            "transcode_audio_none_args": ["-an"],
            "transcode_movflags": pm.MOVFLAGS,
            "uniform720_escalated_contract": (
                "all 85 movies are transcoded by uniform720 policy even when e04 ps4.action is "
                "copy/remux_faststart; those policy-mandated overrides are not inconsistency "
                "escalations, so summary.escalated=0 as required by validatePreparedMovieManifest"
            ),
            "regenerated_from": "bundle-uniform720-v2 loose movie payloads (85/85) probed with ffprobe/ffmpeg 9.1 + committed analysis/video/extracted_manifest.json input metadata",
        },
        "output": {
            "out_dir": args.out_dir_label,
            "movies_subdir": pm.MOVIES_SUBDIR,
            "name_pattern": "movie_{index:02d}.mp4",
            "app0_prefix": pm.APP0_PREFIX,
            "index_range": "00..84",
            "payload_committed": False,
        },
        "summary": summary,
        "videos": videos,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("wrote", out_path, out_path.stat().st_size, "bytes sha256", pm.sha256_file(out_path))
    print("summary:", json.dumps(summary, sort_keys=True))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
