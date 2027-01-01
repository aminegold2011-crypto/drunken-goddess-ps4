#!/usr/bin/env python3
"""Build the runtime audio catalog (task r20) from x02 + g05 metadata.

Inputs:
  analysis/audio/audio_fragment.json       x02 converted-asset fragment
  data/audio/audio_cue_manifest.json       g05 cue manifest

Output:
  data/audio/audio_catalog.json            schema dgps4.audio_catalog/v1

The catalog maps every playable g05 asset ID ("se/ClickButton") to its
AssetRegistry logical path ("audio/se/clickbutton") plus the x02 PCM metadata
used by the runtime asset provider.  It is pure metadata: no original audio
bytes are included or read.  Output is deterministic (sorted keys / entries,
LF line endings).

Usage:
  python tools/audio/build_audio_catalog.py --check
  python tools/audio/build_audio_catalog.py \
      --fragment analysis/audio/audio_fragment.json \
      --manifest data/audio/audio_cue_manifest.json \
      --out data/audio/audio_catalog.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FRAGMENT = REPO_ROOT / "analysis" / "audio" / "audio_fragment.json"
DEFAULT_MANIFEST = REPO_ROOT / "data" / "audio" / "audio_cue_manifest.json"
DEFAULT_OUT = REPO_ROOT / "data" / "audio" / "audio_catalog.json"

SCHEMA = "dgps4.audio_catalog/v1"
FRAGMENT_SCHEMA = "dg.asset-fragment/1"
MANIFEST_SCHEMA = "dgps4.audio_cue_manifest/v1"
PLAYABLE_CATEGORIES = ("bgm", "se", "me", "voice")
CATEGORY_BUS = {"bgm": "BGM", "se": "SFX", "me": "SFX", "voice": "Voice"}


def fail(message: str) -> None:
    raise SystemExit(f"build_audio_catalog: {message}")


def expected_registry_path(asset_id: str) -> str:
    return "audio/" + asset_id.lower()


def build(fragment_bytes: bytes, manifest_bytes: bytes,
          expected_entries: int = 890) -> dict:
    fragment_sha = hashlib.sha256(fragment_bytes).hexdigest()
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    fragment = json.loads(fragment_bytes.decode("utf-8"))
    manifest = json.loads(manifest_bytes.decode("utf-8"))

    if fragment.get("schema") != FRAGMENT_SCHEMA:
        fail(f"unexpected fragment schema {fragment.get('schema')!r}")
    if manifest.get("schema") != MANIFEST_SCHEMA:
        fail(f"unexpected cue manifest schema {manifest.get('schema')!r}")

    raw_entries = fragment.get("entries")
    manifest_assets = manifest.get("assets")
    if not isinstance(raw_entries, list) or not isinstance(manifest_assets, dict):
        fail("fragment.entries / cue_manifest.assets missing or wrong type")

    # Index x02 entries by the asset_id carried in note ("asset_id=...").
    by_asset_id: dict[str, dict] = {}
    by_path: dict[str, dict] = {}
    for idx, entry in enumerate(raw_entries):
        if not isinstance(entry, dict):
            fail(f"fragment entry #{idx} is not an object")
        if entry.get("type") != "audio":
            fail(f"fragment entry #{idx} has non-audio type {entry.get('type')!r}")
        note = entry.get("note", "")
        if not isinstance(note, str) or not note.startswith("asset_id="):
            fail(f"fragment entry #{idx} has no asset_id note")
        asset_id = note[len("asset_id="):]
        if asset_id in by_asset_id:
            fail(f"duplicate fragment asset_id {asset_id!r}")
        path = entry.get("path")
        if not isinstance(path, str) or not path:
            fail(f"fragment entry {asset_id!r} has no path")
        if path in by_path:
            fail(f"duplicate fragment registry path {path!r}")
        if path != expected_registry_path(asset_id):
            fail(
                f"fragment entry {asset_id!r} path {path!r} != expected "
                f"{expected_registry_path(asset_id)!r}"
            )
        by_asset_id[asset_id] = entry
        by_path[path] = entry

    manifest_ids = set(manifest_assets)
    fragment_ids = set(by_asset_id)
    missing_in_fragment = sorted(manifest_ids - fragment_ids)
    extra_in_fragment = sorted(fragment_ids - manifest_ids)
    if missing_in_fragment:
        fail(
            f"{len(missing_in_fragment)} g05 assets missing from x02 fragment: "
            + ", ".join(missing_in_fragment[:8])
        )
    if extra_in_fragment:
        fail(
            f"{len(extra_in_fragment)} x02 fragment entries not in g05 manifest: "
            + ", ".join(extra_in_fragment[:8])
        )

    entries = []
    residency_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    priority_counts: Counter[str] = Counter()
    channel_counts: Counter[str] = Counter()
    rate_counts: Counter[str] = Counter()
    raw_bytes_by_residency: Counter[str] = Counter()
    loop_count = 0

    for asset_id in sorted(manifest_assets):
        m = manifest_assets[asset_id]
        f = by_asset_id[asset_id]
        category = m.get("cat")
        if category not in PLAYABLE_CATEGORIES:
            fail(f"asset {asset_id!r} has unsupported category {category!r}")
        if not asset_id.startswith(category + "/"):
            fail(f"asset id {asset_id!r} does not start with category {category!r}")

        residency = f.get("residency")
        if residency not in ("ondemand", "stream"):
            fail(f"asset {asset_id!r} has unsupported residency {residency!r}")
        fmt = f.get("format")
        codec = f.get("codec")
        if fmt != "pcm_s16le" or codec != "none":
            fail(f"asset {asset_id!r}: expected format=pcm_s16le codec=none, got {fmt!r}/{codec!r}")
        meta = f.get("meta")
        if not isinstance(meta, dict):
            fail(f"asset {asset_id!r} has no meta object")
        sample_rate = meta.get("sample_rate")
        channels = meta.get("channels")
        sample_format = meta.get("sample_format")
        duration_ms = meta.get("duration_ms")
        loop = bool(meta.get("loop", False))
        if sample_format != "s16le":
            fail(f"asset {asset_id!r}: unsupported sample_format {sample_format!r}")
        if not isinstance(sample_rate, int) or sample_rate <= 0:
            fail(f"asset {asset_id!r}: invalid sample_rate {sample_rate!r}")
        if channels not in (1, 2):
            fail(f"asset {asset_id!r}: runtime supports 1/2 channels, got {channels!r}")
        if not isinstance(duration_ms, int) or duration_ms < 1:
            fail(f"asset {asset_id!r}: invalid duration_ms {duration_ms!r}")
        raw_size = f.get("raw_size")
        if not isinstance(raw_size, int) or raw_size <= 0:
            fail(f"asset {asset_id!r}: invalid raw_size {raw_size!r}")
        frame_bytes = channels * 2
        if raw_size % frame_bytes != 0:
            fail(f"asset {asset_id!r}: raw_size {raw_size} not frame aligned ({frame_bytes})")
        sha256 = f.get("sha256")
        if not isinstance(sha256, str) or len(sha256) != 64:
            fail(f"asset {asset_id!r}: invalid sha256 {sha256!r}")
        priority = f.get("priority")
        if not isinstance(priority, int) or priority < 0:
            fail(f"asset {asset_id!r}: invalid priority {priority!r}")
        priority_label = m.get("prio")
        if priority_label not in ("P0", "P1", "P2", "P3"):
            fail(f"asset {asset_id!r}: invalid priority label {priority_label!r}")

        # Loop hints must agree between x02 metadata and g05 manifest flags.
        manifest_loop = "loop" in (m.get("flags") or [])
        if manifest_loop != loop:
            fail(f"asset {asset_id!r}: loop mismatch (x02={loop}, g05={manifest_loop})")

        out_entry: dict = {
            "asset_id": asset_id,
            "registry_path": f["path"],
            "category": category,
            "bus": CATEGORY_BUS[category],
            "residency": residency,
            "format": fmt,
            "codec": codec,
            "raw_size": raw_size,
            "sha256": sha256,
            "priority": priority,
            "priority_label": priority_label,
            "loop": loop,
            "meta": {
                "sample_rate": sample_rate,
                "channels": channels,
                "sample_format": sample_format,
                "duration_ms": duration_ms,
                "loop": loop,
            },
        }
        if residency == "stream":
            chunk_size = f.get("chunk_size")
            if not isinstance(chunk_size, int) or chunk_size <= 0:
                fail(f"stream asset {asset_id!r}: missing/invalid chunk_size {chunk_size!r}")
            if chunk_size % frame_bytes != 0:
                fail(f"stream asset {asset_id!r}: chunk_size {chunk_size} not frame aligned")
            out_entry["chunk_size"] = chunk_size
            raw_bytes_by_residency["stream"] += raw_size
        else:
            if "chunk_size" in f:
                fail(f"ondemand asset {asset_id!r}: unexpected chunk_size")
            raw_bytes_by_residency["ondemand"] += raw_size
        entries.append(out_entry)

        residency_counts[residency] += 1
        category_counts[category] += 1
        priority_counts[priority_label] += 1
        channel_counts[str(channels)] += 1
        rate_counts[str(sample_rate)] += 1
        loop_count += 1 if loop else 0

    if expected_entries > 0 and len(entries) != expected_entries:
        fail(f"expected {expected_entries} catalog entries, built {len(entries)}")

    doc = {
        "schema": SCHEMA,
        "producer": "tools/audio/build_audio_catalog.py/1.0",
        "notes": (
            "Runtime audio catalog for r20: maps each g05 playable wave asset ID to "
            "its x02 AssetRegistry path and PCM s16le metadata. Pure metadata; no "
            "original audio payloads. Generated deterministically from the committed "
            "x02 fragment and g05 cue manifest."
        ),
        "sources": {
            "audio_fragment": {
                "path": "analysis/audio/audio_fragment.json",
                "sha256": fragment_sha,
                "entries": len(raw_entries),
            },
            "cue_manifest": {
                "path": "data/audio/audio_cue_manifest.json",
                "sha256": manifest_sha,
                "assets": len(manifest_assets),
            },
        },
        "summary": {
            "entries": len(entries),
            "ondemand": residency_counts.get("ondemand", 0),
            "stream": residency_counts.get("stream", 0),
            "loop_assets": loop_count,
            "raw_bytes_total": sum(raw_bytes_by_residency.values()),
            "raw_bytes_ondemand": raw_bytes_by_residency.get("ondemand", 0),
            "raw_bytes_stream": raw_bytes_by_residency.get("stream", 0),
            "by_category": dict(sorted(category_counts.items())),
            "by_priority_label": dict(sorted(priority_counts.items())),
            "by_channels": dict(sorted(channel_counts.items())),
            "by_sample_rate": dict(sorted(rate_counts.items())),
            "frame_bytes": 2,
        },
        "entries": entries,
    }
    return doc


def render(doc: dict) -> bytes:
    return (json.dumps(doc, indent=2, ensure_ascii=True) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fragment", type=Path, default=DEFAULT_FRAGMENT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--expect-entries", type=int, default=890,
                        help="required catalog entry count (default: 890; 0 disables)")
    parser.add_argument("--check", action="store_true",
                        help="compare generated bytes with --out; do not write")
    args = parser.parse_args(argv)

    try:
        fragment_bytes = args.fragment.read_bytes()
        manifest_bytes = args.manifest.read_bytes()
    except OSError as exc:
        fail(f"cannot read input: {exc}")

    doc = build(fragment_bytes, manifest_bytes, args.expect_entries)
    data = render(doc)

    if args.check:
        try:
            existing = args.out.read_bytes()
        except OSError as exc:
            fail(f"cannot read {args.out}: {exc}")
        if existing != data:
            fail(f"{args.out} is stale; rerun build_audio_catalog.py")
        print(
            f"AUDIO_CATALOG_OK entries={len(doc['entries'])} "
            f"stream={doc['summary']['stream']} ondemand={doc['summary']['ondemand']} "
            f"sha256={hashlib.sha256(data).hexdigest()}"
        )
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    print(
        f"wrote {args.out} entries={len(doc['entries'])} "
        f"stream={doc['summary']['stream']} ondemand={doc['summary']['ondemand']} "
        f"sha256={hashlib.sha256(data).hexdigest()}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
