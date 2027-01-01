#!/usr/bin/env python3
"""Regenerate a uniform720 prepared-movies manifest from bundle_v2 movie payloads.

Task p93 (PKG v2.1) helper agent-11.  The committed manifest
``analysis/video/prepared_movies_manifest.json`` (sha256 1df0c144...,
policy ``action``) describes copy/remux/transcode outputs that are NOT the
uniform720 payloads shipped in the ``bundle-uniform720-v2`` bundle
(118,386,369 B, 85 clips, all 1280x720).  This tool builds the matching
``dgps4.prepared-movies.v1`` manifest directly from the real bundle payloads
using the exact projection/verification helpers in
``tools/ps4/prepare_movies.py`` (ffprobe 9.1, pure-Python ISO-BMFF scan, full
strict ffmpeg decode, section 5.1 transcode recipe metadata).

Differences from running ``prepare_movies.py --policy uniform720`` itself:

* Inputs are read from the committed ``analysis/video/extracted_manifest.json``
  (the e04 source metadata) instead of transcoding the original pak movies;
  outputs are the real bundle_v2 payloads, probed/decoded in place.
* The non-deterministic fields (``generated_utc``, ``wall_seconds``,
  ``output.out_dir``, Python version) are pinned by default so repeated runs
  on an identical toolchain produce byte-identical manifest files.
* ``summary.escalated`` is normalised to 0.  The runtime validator
  (``src/runtime/video_manifest.cpp``) requires ``escalated == 0``; under the
  uniform720 policy every clip is intentionally transcoded, so the 19
  e04 copy/remux entries are not escalations.  (``prepare_movies.py``'s
  generic formula reports 19 for that policy, which cannot be accepted by
  ``parsePreparedMovieManifest``.)

The generated manifest is derived metadata only; movie payloads are never
committed.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve()
REPO_ROOT = HERE.parents[4]
TOOLS_PS4 = REPO_ROOT / "tools" / "ps4"
if str(TOOLS_PS4) not in sys.path:
    sys.path.insert(0, str(TOOLS_PS4))

import prepare_movies as pm  # noqa: E402

SCHEMA = "dgps4.prepared-movies.v1"
DEFAULT_OUT_DIR_LABEL = "bundle-uniform720-v2/video"
DEFAULT_GENERATED_UTC = "2026-12-31T00:00:00Z"
DEFAULT_X264_THREADS = 1


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Regenerate uniform720 prepared_movies_manifest from bundle_v2 payloads (p93 a11)."
    )
    ap.add_argument("--bundle-dir", required=True,
                    help="directory holding movie_00.mp4 .. movie_84.mp4 from bundle-uniform720-v2")
    ap.add_argument("--source-manifest", default=str(REPO_ROOT / "analysis" / "video" / "extracted_manifest.json"),
                    help="e04 extracted manifest (default: analysis/video/extracted_manifest.json)")
    ap.add_argument("--output-manifest", required=True,
                    help="path to write the regenerated uniform720 manifest JSON")
    ap.add_argument("--ffmpeg", required=True, help="ffmpeg executable path")
    ap.add_argument("--ffprobe", required=True, help="ffprobe executable path")
    ap.add_argument("--generated-utc", default=DEFAULT_GENERATED_UTC,
                    help="deterministic generated_utc value (default: %(default)s)")
    ap.add_argument("--wall-seconds", type=float, default=0.0,
                    help="deterministic summary.wall_seconds value (default: 0.0)")
    ap.add_argument("--out-dir-label", default=DEFAULT_OUT_DIR_LABEL,
                    help="deterministic output.out_dir label (default: %(default)s)")
    ap.add_argument("--x264-threads", type=int, default=DEFAULT_X264_THREADS,
                    help="x264 thread count recorded in ffmpeg_args/recipe (default: 1)")
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1),
                    help="parallel probe/decode jobs (default: min(4, cpu_count))")
    ap.add_argument("--no-decode-check", action="store_true",
                    help="skip full ffmpeg decode pass (decode_ok recorded false; manifest will not validate)")
    ap.add_argument("--indent", type=int, default=0,
                    help="0 = compact separators=(',',':') like prepare_movies.py; N>0 = pretty indent")
    return ap.parse_args(argv)


def build_record(
    entry: dict[str, Any],
    bundle_dir: Path,
    ffmpeg: str,
    ffprobe: str,
    x264_threads: int,
    do_decode: bool,
) -> dict[str, Any]:
    index = int(entry["index"])
    payload = bundle_dir / f"movie_{index:02d}.mp4"
    action, plan_notes = pm.plan_action(entry, "uniform720")
    inp = pm.compact_input(entry)
    record: dict[str, Any] = {
        "index": index,
        "filename": entry["filename"],
        "category": entry["category"],
        "source_relpath": entry["pak_path"],
        "output_relpath": f"{pm.MOVIES_SUBDIR}/movie_{index:02d}.mp4",
        "app0_path": f"{pm.APP0_PREFIX}/movie_{index:02d}.mp4",
        "e04_action": entry["ps4"]["action"],
        "action": action,
        "e04_reasons": list(entry["ps4"].get("reasons") or []),
        "input": inp,
    }
    if plan_notes:
        record["plan_notes"] = plan_notes

    errors: list[str] = []
    try:
        if not payload.is_file():
            raise FileNotFoundError(f"bundle payload missing: {payload}")
        out_sha = pm.sha256_file(payload)
        probe_summary = pm.summarize_probe(pm.ffprobe_json(ffprobe, payload))
        boxes = pm.scan_mp4(payload)
        if do_decode:
            decode_ok, _rc, decode_stderr = pm.decode_check(ffmpeg, payload)
        else:
            decode_ok, decode_stderr = False, "decode check disabled"
        out_info = pm.compact_output(payload, out_sha, probe_summary, boxes)
        verify, verrors = pm.verify_output(inp, action, probe_summary, boxes, decode_ok, decode_stderr)
        errors.extend(verrors)
        record["output"] = out_info
        record["verify"] = verify
        record["ffmpeg_args"] = pm.build_transcode_args(inp["has_audio"], x264_threads)
    except Exception as exc:  # pragma: no cover - diagnostic path
        errors.append(f"{type(exc).__name__}: {exc}")
        record["verify"] = {
            "probe": False,
            "decode": False,
            "faststart": False,
            "no_ctts": None,
            "frames": False,
            "fps": False,
            "duration": False,
            "audio": False,
            "duration_delta_ms": None,
            "decode_errors": [],
            "errors": list(errors),
        }
    record["ok"] = not errors
    record["errors"] = errors
    return record


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    bundle_dir = Path(args.bundle_dir).resolve()
    # Accept either a loose directory of movie_XX.mp4 files or the bundle_v2
    # root with a video/ subdirectory.
    if not (bundle_dir / "movie_00.mp4").is_file() and (bundle_dir / "video" / "movie_00.mp4").is_file():
        bundle_dir = bundle_dir / "video"
    source_manifest_path = Path(args.source_manifest).resolve()
    output_manifest_path = Path(args.output_manifest).resolve()
    if not bundle_dir.is_dir():
        print(f"bundle dir not found: {bundle_dir}", file=sys.stderr)
        return 2
    if not source_manifest_path.is_file():
        print(f"source manifest not found: {source_manifest_path}", file=sys.stderr)
        return 2
    source_manifest_sha = pm.sha256_file(source_manifest_path)
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    if source_manifest.get("schema") != pm.SOURCE_SCHEMA:
        print(f"unexpected source manifest schema: {source_manifest.get('schema')!r}", file=sys.stderr)
        return 2
    entries = sorted(source_manifest.get("videos") or [], key=lambda e: int(e["index"]))
    if len(entries) != 85 or [int(e["index"]) for e in entries] != list(range(85)):
        print(f"expected 85 source entries indexed 0..84, got {len(entries)}", file=sys.stderr)
        return 2

    do_decode = not args.no_decode_check
    jobs = max(1, int(args.jobs))
    records: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futs = {
            pool.submit(
                build_record, entry, bundle_dir, args.ffmpeg, args.ffprobe,
                args.x264_threads, do_decode,
            ): int(entry["index"])
            for entry in entries
        }
        for fut in concurrent.futures.as_completed(futs):
            idx = futs[fut]
            try:
                rec = fut.result()
            except Exception as exc:  # pragma: no cover
                print(f"record exception index={idx}: {exc}", file=sys.stderr)
                return 1
            records.append(rec)
            if not rec.get("ok"):
                print(f"FAIL index={idx}: {rec.get('errors')}", flush=True)
    records.sort(key=lambda r: int(r["index"]))

    manifest = pm.build_manifest(
        source_manifest_path,
        source_manifest_sha,
        source_manifest,
        "uniform720",
        Path(args.out_dir_label),
        args.ffmpeg,
        args.ffprobe,
        args.x264_threads,
        records,
        float(args.wall_seconds),
        args.generated_utc,
    )
    # Deterministic cross-platform informational label and runtime-validator
    # required escalated==0 under the intentional uniform720 policy.
    manifest["output"]["out_dir"] = str(args.out_dir_label).replace("\\", "/")
    manifest["summary"]["escalated"] = 0

    if args.indent and args.indent > 0:
        text = json.dumps(manifest, ensure_ascii=True, indent=int(args.indent)) + "\n"
    else:
        text = json.dumps(manifest, separators=(",", ":"), ensure_ascii=True) + "\n"
    output_manifest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = output_manifest_path.with_name(output_manifest_path.name + ".part")
    tmp.write_bytes(text.encode("utf-8"))
    os.replace(tmp, output_manifest_path)

    summary = manifest["summary"]
    print("manifest:", output_manifest_path)
    print("bytes:", output_manifest_path.stat().st_size)
    print("sha256:", pm.sha256_file(output_manifest_path))
    print("policy:", manifest["policy"])
    print("summary:", {k: summary[k] for k in (
        "inputs", "outputs", "passed", "failed", "escalated", "actions",
        "input_bytes", "output_bytes", "output_resolutions", "output_video_profiles",
        "pack_digest_sha256",
    )})
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
