#!/usr/bin/env python3
"""make_audio_service_fixture.py - generate the synthetic r20 AudioService fixture.

Builds, inside a build directory (never committed):
  <out>/assets/manifest.json + packs/*.dgpack   real AssetRegistry root (x12)
  <out>/audio_cue_manifest.json                 synthetic g05 cue manifest
  <out>/audio_catalog.json                      catalog built by tools/audio/build_audio_catalog.py

Synthetic assets cover every runtime path:
  * ondemand 48 kHz stereo SE (constant L/R for exact mix assertions)
  * ondemand 44.1 kHz stereo SE (Mixer linear resampling)
  * loop SE (defaultLoop + LoopMode)
  * mono ME
  * stream BGM (3 chunks, loop) and stream BGM once (2 chunks)
  * stream voice (2 chunks; CueController voices use loadClip())
  * ondemand voice (for primary+queued voice tests)
  * missing-from-registry asset (catalog + cue manifest only) -> registryMiss
  * metadata mismatch asset (catalog says stereo, registry mono) -> metadataMismatch
  * unsupported format asset (registry says ogg_vorbis/vorbis) -> unsupportedFormat

Usage:
  python tests/audio/make_audio_service_fixture.py --out-dir DIR [--quiet]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
BUILD_MANIFEST = REPO_ROOT / "tools" / "assets" / "build_manifest.py"
BUILD_CATALOG = REPO_ROOT / "tools" / "audio" / "build_audio_catalog.py"

FIXED_BUILD_ID = "r20-audio-service-fixture"
FIXED_UTC = "2026-12-29T00:00:00Z"
STREAM_CHUNK_SIZE = 4096


def pcm_const(frames: int, values: list[int]) -> bytes:
    """Interleaved s16le constant per channel."""
    out = bytearray()
    for _ in range(frames):
        for v in values:
            out += struct.pack("<h", v)
    return bytes(out)


# Asset definitions. `pcm` is the raw payload.
#   registry=False  -> only in cue manifest + catalog (registry miss test)
#   reg_format      -> override manifest entry format/sample_format
#   reg_channels    -> override manifest entry channel count
#   catalog_channels/duration_ms -> override catalog metadata (mismatch test)
ASSETS = [
    {
        "id": "se/ClickButton", "fam": "ui", "prio": "P0", "conf": "high",
        "loop": False, "residency": "ondemand", "rate": 48000, "channels": 2,
        "frames": 480, "pcm": pcm_const(480, [16384, 8192]),
    },
    {
        "id": "se/YourMemoOpen", "fam": "ui", "prio": "P1", "conf": "high",
        "loop": False, "residency": "ondemand", "rate": 44100, "channels": 2,
        "frames": 441, "pcm": pcm_const(441, [16384, 16384]),
    },
    {
        "id": "se/ExpGauge_Loop", "fam": "gameplay_se", "prio": "P1", "conf": "high",
        "loop": True, "residency": "ondemand", "rate": 48000, "channels": 1,
        "frames": 240, "pcm": pcm_const(240, [8192]),
    },
    {
        "id": "se/GhostAsset", "fam": "test_se", "prio": "P1", "conf": "high",
        "loop": False, "residency": "ondemand", "rate": 48000, "channels": 1,
        "frames": 480, "pcm": pcm_const(480, [4096]), "registry": False,
    },
    {
        "id": "se/MismatchMeta", "fam": "test_se", "prio": "P2", "conf": "medium",
        "loop": False, "residency": "ondemand", "rate": 48000, "channels": 1,
        "frames": 4800, "pcm": pcm_const(4800, [4096]),
        "catalog_channels": 2,
    },
    {
        "id": "se/UnsupportedFormat", "fam": "test_se", "prio": "P2", "conf": "medium",
        "loop": False, "residency": "ondemand", "rate": 48000, "channels": 1,
        "frames": 2400, "reg_format": "ogg_vorbis", "reg_sample_format": "vorbis",
        "reg_bytes_per_frame": 4,
        "pcm": bytes((i * 13 + 5) & 0xFF for i in range(2400 * 4)),
        "catalog_duration_ms": 100,
    },
    {
        "id": "me/Me001", "fam": "event_me", "prio": "P2", "conf": "medium",
        "loop": False, "residency": "ondemand", "rate": 48000, "channels": 1,
        "frames": 480, "pcm": pcm_const(480, [8192]),
    },
    {
        "id": "bgm/LoopBgm", "fam": "LoopBgm", "prio": "P0", "conf": "high",
        "loop": True, "residency": "stream", "rate": 48000, "channels": 2,
        "frames": 3000, "pcm": pcm_const(3000, [16384, 16384]),
    },
    {
        "id": "bgm/BgmOnce", "fam": "BgmOnce", "prio": "P0", "conf": "high",
        "loop": False, "residency": "stream", "rate": 48000, "channels": 2,
        "frames": 1500, "pcm": pcm_const(1500, [8192, 8192]),
    },
    {
        "id": "voice/Line", "fam": "test_voice", "prio": "P1", "conf": "high",
        "loop": False, "residency": "stream", "rate": 48000, "channels": 1,
        "frames": 2400, "pcm": pcm_const(2400, [16384]),
    },
    {
        "id": "voice/Line2", "fam": "test_voice", "prio": "P2", "conf": "medium",
        "loop": False, "residency": "ondemand", "rate": 48000, "channels": 1,
        "frames": 2400, "pcm": pcm_const(2400, [16384]),
    },
]


def registry_path(asset_id: str) -> str:
    return "audio/" + asset_id.lower()


def duration_ms_for(frames: int, rate: int) -> int:
    return max(1, round(frames * 1000 / rate))


def fail(message: str) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, metavar="DIR")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir).resolve()
    if out_dir == out_dir.parent or out_dir == Path.home().resolve():
        return fail(f"refusing to clear unsafe --out-dir {out_dir}")
    if not BUILD_MANIFEST.is_file() or not BUILD_CATALOG.is_file():
        return fail("missing build_manifest.py / build_audio_catalog.py")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    gen_dir = out_dir / "_generated"
    src_dir = gen_dir / "sources"
    assets_dir = out_dir / "assets"
    src_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(parents=True, exist_ok=True)

    registry_entries = []
    catalog_entries = []
    manifest_assets = {}
    manifest_asset_ids = []

    for asset in ASSETS:
        asset_id = asset["id"]
        category = asset_id.split("/", 1)[0]
        path = registry_path(asset_id)
        payload = asset["pcm"]
        raw_size = len(payload)
        src_file = src_dir / (asset_id.replace("/", "_") + ".pcm")
        src_file.write_bytes(payload)

        reg_channels = int(asset.get("reg_channels", asset["channels"]))
        reg_format = asset.get("reg_format", "pcm_s16le")
        reg_sample_format = asset.get("reg_sample_format", "s16le")
        reg_duration = duration_ms_for(asset["frames"], asset["rate"])
        reg_loop = bool(asset["loop"])

        manifest_assets[asset_id] = {
            "cat": category,
            "fam": asset["fam"],
            "prio": asset["prio"],
            "conf": asset["conf"],
            **({"flags": ["loop"]} if reg_loop else {}),
        }
        manifest_asset_ids.append(asset_id)

        # ---- registry fragment entry (real AssetRegistry manifest)
        if asset.get("registry", True):
            entry = {
                "path": path,
                "type": "audio",
                "format": reg_format,
                "source": src_file.relative_to(gen_dir).as_posix(),
                "residency": asset["residency"],
                "priority": 16 + len(registry_entries),
                "codec": "none",
                "meta": {
                    "sample_rate": asset["rate"],
                    "channels": reg_channels,
                    "sample_format": reg_sample_format,
                    "duration_ms": reg_duration,
                    "loop": reg_loop,
                },
                "note": f"asset_id={asset_id}",
            }
            if asset["residency"] == "stream":
                entry["chunk_size"] = STREAM_CHUNK_SIZE
            registry_entries.append(entry)

        # ---- catalog fragment entry (x02-style converted PCM metadata)
        cat_channels = int(asset.get("catalog_channels", asset["channels"]))
        frame_bytes = cat_channels * 2
        if raw_size % frame_bytes != 0:
            return fail(f"catalog raw_size {raw_size} not frame aligned for {asset_id}")
        cat_frames = raw_size // frame_bytes
        cat_duration = int(
            asset.get("catalog_duration_ms", duration_ms_for(cat_frames, asset["rate"]))
        )
        cat_entry = {
            "path": path,
            "type": "audio",
            "format": "pcm_s16le",
            "source": src_file.relative_to(gen_dir).as_posix(),
            "residency": asset["residency"],
            "priority": 16 + len(catalog_entries),
            "codec": "none",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "raw_size": raw_size,
            "meta": {
                "sample_rate": asset["rate"],
                "channels": cat_channels,
                "sample_format": "s16le",
                "duration_ms": cat_duration,
                "loop": reg_loop,
            },
            "note": f"asset_id={asset_id}",
        }
        if asset["residency"] == "stream":
            cat_entry["chunk_size"] = STREAM_CHUNK_SIZE
        catalog_entries.append(cat_entry)

    # ---- synthetic cue manifest (g05)
    cues = {
        "SC_ClickButton": {
            "src": "SC", "cat": "se", "bus": "SFX", "mode": "single",
            "variants": ["se/ClickButton"], "nodes": ["SoundNodeWavePlayer"],
            "switch": [], "cs_refs": [],
        },
        "SC_ClickVariants": {
            "src": "SC", "cat": "se", "bus": "SFX", "mode": "variants",
            "variants": ["se/ClickButton", "se/YourMemoOpen"],
            "nodes": ["SoundNodeWavePlayer", "SoundNodeSwitch"],
            "switch": ["Index"], "cs_refs": [],
        },
        "SC_LoopBgm": {
            "src": "SC", "cat": "bgm", "bus": "BGM", "mode": "once",
            "variants": ["bgm/LoopBgm"], "nodes": ["SoundNodeWavePlayer"],
            "switch": [], "cs_refs": [],
        },
        "SC_BgmOnce": {
            "src": "SC", "cat": "bgm", "bus": "BGM", "mode": "once",
            "variants": ["bgm/BgmOnce"], "nodes": ["SoundNodeWavePlayer"],
            "switch": [], "cs_refs": [],
        },
        "SC_Ghost": {
            "src": "SC", "cat": "se", "bus": "SFX", "mode": "single",
            "variants": ["se/GhostAsset"], "nodes": ["SoundNodeWavePlayer"],
            "switch": [], "cs_refs": [],
        },
        "SC_Me": {
            "src": "SC", "cat": "me", "bus": "SFX", "mode": "single",
            "variants": ["me/Me001"], "nodes": ["SoundNodeWavePlayer"],
            "switch": [], "cs_refs": [],
        },
        "CS_MixedEvent": {
            "src": "CS", "pkg": "EventScript/Test", "cat": "mixed",
            "refs": {
                "bgm": ["bgm/LoopBgm"],
                "se": ["se/ClickButton"],
                "me": [],
                "voice": [],
            },
            "cues": ["SC_ClickVariants"],
        },
    }
    cue_manifest = {
        "schema": "dgps4.audio_cue_manifest/v1",
        "task": "r20-fixture",
        "description": "Synthetic r20 AudioService fixture (not game content).",
        "generator": "tests/audio/make_audio_service_fixture.py",
        "source": {"sha256": "synthetic", "sha256_match": True},
        "summary": {
            "b12_assets": len(ASSETS),
            "waves": len(ASSETS),
            "sound_cues": sum(1 for c in cues.values() if c["src"] == "SC"),
            "controls": 0,
            "sc_cues": sum(1 for c in cues.values() if c["src"] == "SC"),
            "cs_cues": sum(1 for c in cues.values() if c["src"] == "CS"),
            "total_cues": len(cues),
            "mapped_assets": 0,
            "unmapped_waves": 0,
            "unreferenced_assets": 0,
            "unresolved_sound_class": 0,
            "waves_by_category": {"bgm": 2, "se": 5, "me": 1, "voice": 2},
            "cs_cues_by_category": {"mixed": 1},
            "cs_effective_by_category": {"bgm": 1, "se": 2, "me": 0, "voice": 0},
        },
        "mix": {
            "sample_rate": 48000,
            "channels": 2,
            "buses": {"Master": 1.0, "BGM": 1.0, "SFX": 1.0, "Voice": 1.0, "UI": 1.0},
            "bgm_slots": ["A", "B"],
            "bgm_fade_in_ms": 100.0,
            "bgm_crossfade_ms": 400.0,
            "fade_quantum_frames": 64,
            "se_pool_size": 4,
            "se_pool_max_size": 8,
            "se_pool_max_per_cue": 2,
            "voice_slots": 2,
            "ducking": [
                {
                    "id": "voice_active",
                    "trigger": "voice_active",
                    "target": "BGM",
                    "gain": 0.5,
                    "attack_ms": 0.0,
                    "release_ms": 0.0,
                    "priority": 30,
                }
            ],
        },
        "sound_classes": {
            "SC_Master": {"bus": "Master", "parent": None, "children": ["SC_BGM", "SC_SE", "SC_Voice"]},
            "SC_BGM": {"bus": "BGM", "parent": "SC_Master", "children": []},
            "SC_SE": {"bus": "SFX", "parent": "SC_Master", "children": []},
            "SC_Voice": {"bus": "Voice", "parent": "SC_Master", "children": []},
            "SC_UI": {"bus": "UI", "parent": "SC_Master", "children": []},
        },
        "assets": manifest_assets,
        "cues": cues,
    }
    cue_manifest_path = out_dir / "audio_cue_manifest.json"
    cue_manifest_path.write_text(
        json.dumps(cue_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    # ---- registry + catalog fragments
    registry_fragment = gen_dir / "registry_fragment.json"
    registry_fragment.write_text(
        json.dumps(
            {
                "schema": "dg.asset-fragment/1",
                "producer": "r20-audio-service-fixture/1.0",
                "notes": "build-dir synthetic audio fixture (not committed)",
                "entries": registry_entries,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    catalog_fragment = gen_dir / "catalog_fragment.json"
    catalog_fragment.write_text(
        json.dumps(
            {
                "schema": "dg.asset-fragment/1",
                "producer": "r20-audio-service-fixture/1.0",
                "notes": "build-dir synthetic catalog fragment (not committed)",
                "entries": catalog_entries,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    # ---- build AssetRegistry root (packs + manifest)
    cmd = [
        sys.executable, str(BUILD_MANIFEST),
        "--fragment", str(registry_fragment),
        "--out", str(assets_dir / "manifest.json"),
        "--build-id", FIXED_BUILD_ID,
        "--generated-utc", FIXED_UTC,
        "--verify",
        "--no-jsonschema",
        "--quiet",
    ]
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        return fail(f"build_manifest.py failed with exit code {proc.returncode}")

    # ---- build catalog with the real r20 tool
    catalog_path = out_dir / "audio_catalog.json"
    cmd = [
        sys.executable, str(BUILD_CATALOG),
        "--fragment", str(catalog_fragment),
        "--manifest", str(cue_manifest_path),
        "--out", str(catalog_path),
        "--expect-entries", str(len(ASSETS)),
    ]
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        return fail(f"build_audio_catalog.py failed with exit code {proc.returncode}")

    if not (assets_dir / "manifest.json").is_file() or not catalog_path.is_file():
        return fail("fixture outputs missing after generation")

    if not args.quiet:
        registry_manifest = json.loads((assets_dir / "manifest.json").read_text(encoding="utf-8"))
        print(
            f"AUDIO_SERVICE_FIXTURE {out_dir} registry_entries={len(registry_manifest['entries'])} "
            f"packs={len(registry_manifest['packs'])} cue_assets={len(ASSETS)} "
            f"catalog_entries={len(catalog_entries)} cues={len(cues)}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
