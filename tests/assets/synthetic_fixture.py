#!/usr/bin/env python3
"""Deterministic synthetic fixture for the .dgpack format tests.

Everything generated here is fake test data. No original game files, media,
fonts or binaries are read or embedded. The fixture is built at runtime from
deterministic byte generators; the only committed binary is the small
synthetic pack under tests/assets/fixtures/synthetic.dgpack, regenerated with:

  python tests/assets/synthetic_fixture.py \
      --work-dir build/dgpack_fixture \
      --pack tests/assets/fixtures/synthetic.dgpack
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Dict, List

TESTS_ASSETS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_ASSETS_DIR.parents[1]
TOOLS_ASSETS_DIR = REPO_ROOT / "tools" / "assets"
if str(TOOLS_ASSETS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_ASSETS_DIR))

FIXTURE_CHUNK_SIZE = 4096
FIXTURE_ALIGNMENT = 4096
FIXTURE_PACK_REL = Path("fixtures") / "synthetic.dgpack"


def seeded_bytes(tag: str, size: int) -> bytes:
    """Deterministic, effectively incompressible bytes from SHA-256 blocks."""
    out = bytearray()
    counter = 0
    prefix = f"dgpack-synthetic-v1:{tag}:".encode("utf-8")
    while len(out) < size:
        out += hashlib.sha256(prefix + str(counter).encode("ascii")).digest()
        counter += 1
    return bytes(out[:size])


def repeated_pattern(pattern: bytes, size: int) -> bytes:
    """Deterministic, highly compressible bytes."""
    if not pattern:
        raise ValueError("pattern must not be empty")
    repeats = (size + len(pattern) - 1) // len(pattern)
    return (pattern * repeats)[:size]


def json_bytes(obj) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def build_fixture_entries() -> List[dict]:
    """Return the canonical synthetic fixture asset definitions (in logical path order)."""
    font_payload = b"SYNTHETIC-NOT-A-REAL-FONT-V1\x00" + repeated_pattern(
        b"glyph-row-0123456789abcdef-synthetic-", 7777
    )
    font_payload = font_payload[:7777]

    entries = [
        {
            "path": "audio/bgm/theme_pcm.s16le",
            "type": "audio",
            "data": repeated_pattern(b"synth_bgm_pcm16_frame_0000_silence_like_data__", 10000),
            "codec": "zlib",
            "flags": ["stream"],
            "load_align": 4096,
        },
        {
            "path": "audio/sfx/click_pcm.s16le",
            "type": "audio",
            "data": seeded_bytes("sfx-click", 2048),
            "codec": "store",
            "flags": [],
            "load_align": 4096,
        },
        {
            "path": "bin/empty.bin",
            "type": "binary",
            "data": b"",
            "codec": "zlib",
            "flags": [],
            "load_align": 16,
        },
        {
            "path": "bin/raw_blob.bin",
            "type": "binary",
            "data": seeded_bytes("raw-blob", 5000),
            "codec": "zlib",
            "flags": [],
            "load_align": 16,
        },
        {
            "path": "fonts/synthetic_font.ttf",
            "type": "font",
            "data": font_payload,
            "codec": "zlib",
            "flags": ["prefetch"],
            "load_align": 4096,
        },
        {
            "path": "loc/en.json",
            "type": "localization",
            "data": json_bytes({"ui.play": "Play", "ui.greet": "Hello", "ui.puke": "Puke"}),
            "codec": "zlib",
            "flags": ["prefetch"],
            "load_align": 4096,
        },
        {
            "path": "loc/ja.json",
            "type": "localization",
            "data": json_bytes({"ui.play": "プレイ", "ui.greet": "こんにちは", "ui.puke": "吐く"}),
            "codec": "zlib",
            "flags": ["prefetch"],
            "load_align": 4096,
        },
        {
            "path": "tables/gameplay.json",
            "type": "data_table",
            "data": json_bytes(
                {
                    "version": 1,
                    "items": [
                        {"id": "drink_01", "score": 100},
                        {"id": "drink_02", "score": 250},
                    ],
                }
            ),
            "codec": "zlib",
            "flags": ["prefetch"],
            "load_align": 4096,
        },
        {
            "path": "text/readme.txt",
            "type": "text",
            "data": b"Synthetic dgpack fixture asset. Not game data.\n",
            "codec": "zlib",
            "flags": [],
            "load_align": 16,
        },
        {
            "path": "textures/ui/atlas_sheet.dgta",
            "type": "texture_atlas",
            "data": repeated_pattern(b"atlas-cell-index-0001-rgba8-pattern-", 12000),
            "codec": "zlib",
            "flags": ["stream"],
            "load_align": 4096,
        },
        {
            "path": "textures/ui/title.rgba",
            "type": "texture",
            "data": seeded_bytes("title-rgba", 9000),
            "codec": "zlib",
            "flags": ["stream"],
            "load_align": 4096,
        },
        {
            "path": "ui/layouts/title_screen.json",
            "type": "ui_layout",
            "data": json_bytes(
                {
                    "screen": "title",
                    "widgets": [
                        {"id": "start", "kind": "button", "rect": [100, 200, 320, 64]},
                        {"id": "quit", "kind": "button", "rect": [100, 300, 320, 64]},
                    ],
                }
            ),
            "codec": "zlib",
            "flags": [],
            "load_align": 16,
        },
        {
            "path": "vendor/extension_blob.dat",
            "type": 0x8020,
            "data": seeded_bytes("extension-blob", 333),
            "codec": "store",
            "flags": [],
            "load_align": 64,
        },
        {
            "path": "video/movies/opening.dgvref.json",
            "type": "video_ref",
            "data": json_bytes(
                {
                    "kind": "video_ref",
                    "file": "movies/opening.mp4",
                    "codec": "h264",
                    "audio": "aac",
                    "width": 1280,
                    "height": 720,
                    "fps": 30,
                    "duration_ms": 30000,
                    "source": "synthetic-fixture",
                }
            ),
            "codec": "zlib",
            "flags": ["stream"],
            "load_align": 4096,
        },
    ]
    entries.sort(key=lambda e: e["path"].encode("utf-8"))
    return entries


def fixture_data_map() -> Dict[str, bytes]:
    return {e["path"]: e["data"] for e in build_fixture_entries()}


def write_fixture(work_dir: Path) -> Path:
    """Materialize fixture source files + manifest under work_dir; return manifest path."""
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    entries = build_fixture_entries()
    doc = {
        "format": "dgpack-manifest/1",
        "description": "Synthetic dgpack test fixture (no game files; generated by tests/assets/synthetic_fixture.py)",
        "chunk_size": FIXTURE_CHUNK_SIZE,
        "alignment": FIXTURE_ALIGNMENT,
        "assets": [],
    }
    for entry in entries:
        rel_source = "sources/" + entry["path"]
        dest = work_dir / rel_source
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(entry["data"])
        item = {
            "path": entry["path"],
            "type": entry["type"],
            "file": rel_source,
            "codec": entry["codec"],
            "flags": list(entry["flags"]),
            "load_align": entry["load_align"],
        }
        doc["assets"].append(item)
    manifest_path = work_dir / "manifest.json"
    manifest_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest_path


def build_fixture_pack(out_pack: Path, work_dir: Path) -> dict:
    import dgpack

    manifest = write_fixture(work_dir)
    return dgpack.pack(manifest, Path(out_pack))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Generate the synthetic dgpack fixture and optionally pack it.")
    parser.add_argument("--work-dir", default=str(REPO_ROOT / "build" / "dgpack_fixture"))
    parser.add_argument("--pack", default=None, help="write a .dgpack to this path")
    args = parser.parse_args(argv)
    work_dir = Path(args.work_dir)
    manifest = write_fixture(work_dir)
    print(f"wrote synthetic fixture sources + manifest: {manifest}")
    if args.pack:
        result = build_fixture_pack(Path(args.pack), work_dir)
        print(
            f"packed {args.pack}: assets={result['asset_count']} chunks={result['chunk_count']} "
            f"file_size={result['file_size']} sha256={hashlib.sha256(Path(args.pack).read_bytes()).hexdigest()}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
