#!/usr/bin/env python3
"""make_asset_registry_fixture.py - deterministically generate the synthetic
multi-pack + loose-file fixture used by the AssetRegistry host tests (task r10).

The fixture is assembled from committed, text-only converter fragments plus
the already-committed synthetic source payloads under
tests/fixtures/manifest_builder/source/. Nothing is committed as a generated
binary: CMake/CTest invokes this script into the build directory so the
`tests/assets/test_asset_registry.cpp` tests can mount a real x12-layout
multi-pack asset root.

Usage:
  python tests/assets/make_asset_registry_fixture.py --out-dir DIR [--quiet]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
BUILD_MANIFEST = REPO_ROOT / "tools" / "assets" / "build_manifest.py"
BASE_FRAGMENT_DIR = REPO_ROOT / "tests" / "fixtures" / "manifest_builder" / "fragments"
EXTRA_FRAGMENT_DIR = REPO_ROOT / "tests" / "fixtures" / "asset_registry" / "fragments"

# (fragment file, expected) - seven original converter fragments plus the r10
# registry-only fragment (LRU tie + transitive dependency chain).
FRAGMENTS = [
    BASE_FRAGMENT_DIR / "core.json",
    BASE_FRAGMENT_DIR / "fonts.json",
    BASE_FRAGMENT_DIR / "localization.json",
    BASE_FRAGMENT_DIR / "audio.json",
    BASE_FRAGMENT_DIR / "textures.json",
    BASE_FRAGMENT_DIR / "video.json",
    BASE_FRAGMENT_DIR / "gameplay.json",
    EXTRA_FRAGMENT_DIR / "registry_extra.json",
]

FIXED_BUILD_ID = "r10-synthetic-fixture"
FIXED_UTC = "2026-12-29T00:00:00Z"

# Deterministic 10,000-byte stream probe payload generated inside the build
# directory (never committed) so tests can exercise multiple stream chunks.
STREAM_PROBE_PATH = "testdata/stream/probe"
STREAM_PROBE_SIZE = 10000
STREAM_PROBE_CHUNK = 4096
STREAM_FRAGMENT_NAME = "_generated_stream_fragment.json"


def stream_probe_byte(index: int) -> int:
    return (index * 31 + 7) & 0xFF


def write_stream_probe_fragment(out_dir: Path) -> Path:
    """Create the stream probe source + fragment inside `out_dir`.

    Returns the generated fragment path. The generated payload uses a simple
    byte pattern that the C++ test reproduces independently.
    """
    gen_dir = out_dir / "_generated"
    gen_dir.mkdir(parents=True, exist_ok=True)
    source = gen_dir / "stream_probe.bin"
    source.write_bytes(bytes(stream_probe_byte(i) for i in range(STREAM_PROBE_SIZE)))
    fragment = gen_dir / STREAM_FRAGMENT_NAME
    doc = {
        "schema": "dg.asset-fragment/1",
        "producer": "r10-asset-registry-tests/1.0",
        "notes": "generated stream chunk probe (build-dir only, not committed)",
        "entries": [
            {
                "path": STREAM_PROBE_PATH,
                "type": "raw",
                "format": "bin",
                "source": source.as_posix(),
                "residency": "stream",
                "priority": 190,
                "align": 4096,
                "chunk_size": STREAM_PROBE_CHUNK,
                "meta": {"category": "stream_probe"},
            }
        ],
    }
    fragment.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return fragment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, metavar="DIR",
                        help="output asset root directory (manifest.json + packs/ + video/)")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir).resolve()
    if out_dir == out_dir.parent or out_dir == Path.home().resolve():
        print(f"ERROR: refusing to clear unsafe --out-dir {out_dir}", file=sys.stderr)
        return 2
    if not BUILD_MANIFEST.is_file():
        print(f"ERROR: missing builder {BUILD_MANIFEST}", file=sys.stderr)
        return 1
    for fragment in FRAGMENTS:
        if not fragment.is_file():
            print(f"ERROR: missing fragment {fragment}", file=sys.stderr)
            return 1

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    stream_fragment = write_stream_probe_fragment(out_dir)

    cmd = [sys.executable, str(BUILD_MANIFEST)]
    for fragment in FRAGMENTS:
        cmd.extend(["--fragment", str(fragment)])
    cmd.extend(["--fragment", str(stream_fragment)])
    cmd.extend([
        "--out", str(out_dir / "manifest.json"),
        "--build-id", FIXED_BUILD_ID,
        "--generated-utc", FIXED_UTC,
        "--verify",
        "--no-jsonschema",
        "--quiet",
    ])
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        print(f"ERROR: build_manifest.py failed with exit code {proc.returncode}",
              file=sys.stderr)
        return proc.returncode or 1

    manifest_path = out_dir / "manifest.json"
    if not manifest_path.is_file():
        print("ERROR: manifest.json was not produced", file=sys.stderr)
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not args.quiet:
        print(
            f"ASSET_REGISTRY_FIXTURE {out_dir} packs={len(manifest['packs'])} "
            f"entries={len(manifest['entries'])}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
