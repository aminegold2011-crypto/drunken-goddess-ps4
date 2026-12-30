#!/usr/bin/env python3
"""make_fixture.py - Generate the deterministic synthetic dgpack test fixture.

Everything written here is synthetic data produced by this script (no original
game files, no third-party assets).  The same generator produces:

  <out>/manifest.json          source manifest (dgpack-manifest-v1)
  <out>/source/...             synthetic payload files
  <out>/sample.dgpack          packed fixture (auto compression, align 16)

With --extra (used for host build/test regeneration):
  <out>/sample_stored.dgpack   all entries stored (no zlib needed)
  <out>/aligned_4k.dgpack      same entries with 4096-byte alignment
  <out>/empty.dgpack           zero-entry pack
  <out>/manifest_empty.json    manifest for empty.dgpack

--check DIR regenerates into a temp directory and semantically compares the
result with DIR (manifest, sources, pack entries/payloads).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Callable

# Allow running both as a script and via import from test_dgpack.py.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dgpack  # noqa: E402

FIXTURE_ENTRY_COUNT = 13


# ---------------------------------------------------------------------------
# Synthetic deterministic payload builders
# ---------------------------------------------------------------------------


def _texture_checker_rgba() -> bytes:
    width, height = 32, 32
    out = bytearray(b"DGFIX-TEXTURE-RGBA8-V1\n")
    out += width.to_bytes(4, "little") + height.to_bytes(4, "little")
    for y in range(height):
        for x in range(width):
            r = (x * 8) & 0xFF
            g = (y * 8) & 0xFF
            b = ((x + y) * 4) & 0xFF
            a = 255 if ((x // 4) + (y // 4)) % 2 == 0 else 128
            out += bytes((r, g, b, a))
    return bytes(out)


def _texture_gradient_r8() -> bytes:
    width, height = 64, 16
    out = bytearray(b"DGFIX-TEXTURE-R8-V1\n")
    out += width.to_bytes(4, "little") + height.to_bytes(4, "little")
    for y in range(height):
        for x in range(width):
            out.append((x * 4 + y * 2) & 0xFF)
    return bytes(out)


def _audio_beep_pcm16() -> bytes:
    # 8000 Hz mono 16-bit LE, 0.25 s = 2000 samples of synthetic sawtooth.
    rate, samples = 8000, 2000
    out = bytearray(b"DGFIX-AUDIO-PCM16LE-MONO-V1\n")
    out += rate.to_bytes(4, "little") + samples.to_bytes(4, "little")
    for i in range(samples):
        value = ((i * 440 * 3) % 16000) - 8000
        out += int(value).to_bytes(2, "little", signed=True)
    return bytes(out)


def _video_intro_rgb24() -> bytes:
    # 8 frames 16x16 RGB24 built from 4x4 color blocks with a slow frame fade,
    # so zlib compresses it comfortably while remaining deterministic.
    frames, width, height = 8, 16, 16
    out = bytearray(b"DGFIX-VIDEO-RGB24-V1\n")
    out += frames.to_bytes(4, "little") + width.to_bytes(4, "little")
    out += height.to_bytes(4, "little")
    for f in range(frames):
        fade = f * 24
        for y in range(height):
            for x in range(width):
                block = (x // 4) + (y // 4) * 4
                r = max(0, 200 - block * 8 - fade)
                g = max(0, 40 + block * 10 - fade // 2)
                b = max(0, 220 - fade - (block % 4) * 32)
                out += bytes((r, g, b))
    return bytes(out)


def _font_glyphs_8x8() -> bytes:
    # 64 synthetic 8x8 1bpp glyph bitmaps (opaque synthetic atlas, not a font).
    glyphs = 64
    out = bytearray(b"DGFIX-FONT-GLYPHS-8X8-V1\n")
    out += glyphs.to_bytes(4, "little")
    for g in range(glyphs):
        for row in range(8):
            byte = 0
            for col in range(8):
                if (g * 37 + row * 11 + col * 7) % 5 < 2:
                    byte |= 1 << (7 - col)
            out.append(byte)
    return bytes(out)


def _data_game_config_json() -> bytes:
    doc = {
        "format": "dgfix-config-v1",
        "game": "synthetic-fixture",
        "synthetic": True,
        "window": {"width": 1280, "height": 720, "vsync": True},
        "audio": {"sample_rate": 48000, "channels": 2, "master": 0.8},
        "input": {"bindings": ["confirm", "cancel", "pause"]},
    }
    return (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _text_ui_strings() -> bytes:
    lines = [
        "# synthetic fixture strings (not game text)",
        "ui.title=Fixture Title",
        "menu.start=Start Game",
        "menu.continue=Continue",
        "menu.settings=Settings",
        "menu.quit=Quit",
        "menu.start=Start Game",
        "menu.continue=Continue",
        "menu.settings=Settings",
        "menu.quit=Quit",
        "dialog.confirm=Yes",
        "dialog.cancel=No",
        "dialog.confirm=Yes",
        "dialog.cancel=No",
        "ui.accent=Caf\u00e9 \u2603",
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


def _synthetic_random(size: int, seed: str) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < size:
        out += hashlib.sha256(f"{seed}:{counter}".encode("ascii")).digest()
        counter += 1
    return bytes(out[:size])


def _misc_random_2k() -> bytes:
    return _synthetic_random(2048, "dgfix-random-2k")


def _misc_repetitive_48k() -> bytes:
    size = 48 * 1024
    pattern_a = b"synthetic-fixture-pattern-A-0123456789abcdef\n"
    pattern_b = b"synthetic-fixture-pattern-B-FEDCBA9876543210\n"
    out = bytearray()
    block = 0
    while len(out) < size:
        pattern = pattern_a if block % 2 == 0 else pattern_b
        out += pattern * (2048 // len(pattern) + 1)
        block += 1
    return bytes(out[:size])


def _misc_mixed_8k_lvl0() -> bytes:
    # 8 KiB structured data forced through zlib level 0 (stored DEFLATE blocks).
    out = bytearray()
    for i in range(8192):
        out.append((i * 73 + (i >> 3) * 29 + (i >> 7) * 17) & 0xFF)
    return bytes(out)


def _misc_mixed_8k_fixed() -> bytes:
    # 8 KiB highly structured data compressed with Z_FIXED (fixed Huffman).
    out = bytearray()
    for i in range(8192):
        if i % 256 < 128:
            out.append((i % 16) + 65)
        else:
            out.append((i * 3) & 0x7F)
    return bytes(out)


# path -> (asset type, builder, compression, extra manifest keys, note)
FIXTURE_SPECS: list[tuple[str, str, str, Callable[[], bytes], dict, str]] = [
    ("audio/beep_pcm16.bin", "audio", "auto", _audio_beep_pcm16, {},
     "synthetic 8 kHz mono PCM16 sawtooth"),
    ("data/game_config.json", "data", "zlib", _data_game_config_json,
     {"level": 9}, "synthetic JSON config"),
    ("fonts/synthetic_glyphs.bin", "font", "auto", _font_glyphs_8x8, {},
     "synthetic 64x 8x8 glyph bitmaps"),
    ("misc/empty.bin", "other", "stored", lambda: b"", {},
     "empty payload stored uncompressed"),
    ("misc/empty_zlib.bin", "other", "zlib", lambda: b"", {"level": 6},
     "empty payload forced through zlib stream"),
    ("misc/mixed_8k_fixed.bin", "other", "zlib", _misc_mixed_8k_fixed,
     {"level": 6, "strategy": "fixed"}, "8 KiB forced Z_FIXED Huffman"),
    ("misc/mixed_8k_lvl0.bin", "other", "zlib", _misc_mixed_8k_lvl0,
     {"level": 0}, "8 KiB forced zlib level 0 (DEFLATE stored blocks)"),
    ("misc/random_2k.bin", "other", "auto", _misc_random_2k, {},
     "incompressible SHA-256 stream (auto chooses stored)"),
    ("misc/repetitive_48k.bin", "other", "zlib", _misc_repetitive_48k,
     {"level": 9}, "48 KiB repetitive pattern (dynamic Huffman, long matches)"),
    ("text/ui_strings.txt", "text", "auto", _text_ui_strings, {},
     "synthetic UTF-8 strings"),
    ("textures/checker_rgba.bin", "texture", "auto", _texture_checker_rgba, {},
     "synthetic 32x32 RGBA8 checker texture"),
    ("textures/gradient_r8.bin", "texture", "zlib", _texture_gradient_r8, {},
     "synthetic 64x16 grayscale gradient"),
    ("video/intro_rgb24.bin", "video", "auto", _video_intro_rgb24, {},
     "synthetic 8 frames 16x16 RGB24"),
]

assert len(FIXTURE_SPECS) == FIXTURE_ENTRY_COUNT


# ---------------------------------------------------------------------------
# Fixture generation
# ---------------------------------------------------------------------------


def build_manifest_document() -> dict:
    entries = []
    for path, type_name, compression, _builder, extra, note in FIXTURE_SPECS:
        item = {
            "path": path,
            "type": type_name,
            "source": f"source/{path}",
            "compression": compression,
            "note": note,
        }
        for key in ("level", "strategy"):
            if key in extra:
                item[key] = extra[key]
        entries.append(item)
    return {
        "format": dgpack.MANIFEST_FORMAT,
        "alignment": 16,
        "zlib_level": 9,
        "entries": entries,
    }


def generate_fixture(out_dir: Path | str, *, extra: bool = False, quiet: bool = False) -> dict:
    out = Path(out_dir)
    source_root = out / "source"
    manifest_doc = build_manifest_document()
    for item, (_path, _type, _comp, builder, _extra, _note) in zip(
        manifest_doc["entries"], FIXTURE_SPECS
    ):
        source_file = out / item["source"]
        source_file.parent.mkdir(parents=True, exist_ok=True)
        source_file.write_bytes(builder())
    manifest_path = out / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest_doc, indent=2) + "\n", encoding="utf-8"
    )

    result: dict = {"manifest": str(manifest_path), "packs": {}}
    result["packs"]["sample.dgpack"] = dgpack.pack_manifest(
        manifest_path, out / "sample.dgpack"
    )
    if extra:
        result["packs"]["sample_stored.dgpack"] = dgpack.pack_manifest(
            manifest_path, out / "sample_stored.dgpack", compression_override="stored"
        )
        result["packs"]["aligned_4k.dgpack"] = dgpack.pack_manifest(
            manifest_path, out / "aligned_4k.dgpack", align=4096
        )
        empty_manifest = {
            "format": dgpack.MANIFEST_FORMAT,
            "alignment": 16,
            "entries": [],
        }
        empty_manifest_path = out / "manifest_empty.json"
        empty_manifest_path.write_text(
            json.dumps(empty_manifest, indent=2) + "\n", encoding="utf-8"
        )
        result["packs"]["empty.dgpack"] = dgpack.pack_manifest(
            empty_manifest_path, out / "empty.dgpack"
        )
    if not quiet:
        print(f"FIXTURE generated at {out}")
        for name, summary in result["packs"].items():
            print(
                f"  {name}: entries={summary['entry_count']} "
                f"stored={summary['stored_entries']} zlib={summary['zlib_entries']} "
                f"raw_bytes={summary['raw_bytes']} "
                f"stored_bytes={summary['stored_payload_bytes']} "
                f"total_size={summary['total_size']} "
                f"sha256={summary['sha256']}"
            )
    return result


# ---------------------------------------------------------------------------
# Semantic fixture comparison (for --check / tests)
# ---------------------------------------------------------------------------


def compare_fixtures(committed_dir: Path | str, regen_dir: Path | str) -> list[str]:
    """Compare two fixture directories semantically; returns list of diffs."""
    a = Path(committed_dir)
    b = Path(regen_dir)
    diffs: list[str] = []

    # 1. Manifests must be structurally identical.
    try:
        manifest_a = json.loads((a / "manifest.json").read_text(encoding="utf-8"))
        manifest_b = json.loads((b / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"manifest read/parse failed: {exc}"]
    if manifest_a != manifest_b:
        diffs.append("manifest.json differs")

    # 2. Source files must match exactly.
    source_a = a / "source"
    source_b = b / "source"
    files_a = sorted(
        p.relative_to(source_a).as_posix()
        for p in source_a.rglob("*") if p.is_file()
    ) if source_a.is_dir() else []
    files_b = sorted(
        p.relative_to(source_b).as_posix()
        for p in source_b.rglob("*") if p.is_file()
    ) if source_b.is_dir() else []
    if files_a != files_b:
        diffs.append(f"source file lists differ: {len(files_a)} vs {len(files_b)} files")
    else:
        for rel in files_a:
            if (source_a / rel).read_bytes() != (source_b / rel).read_bytes():
                diffs.append(f"source file differs: {rel}")

    # 3. Packs must verify and decode to identical entry metadata + payloads.
    for pack_name in ("sample.dgpack", "sample_stored.dgpack", "aligned_4k.dgpack",
                      "empty.dgpack"):
        pa = a / pack_name
        pb = b / pack_name
        if not pb.exists():
            continue
        if not pa.exists():
            diffs.append(f"{pack_name} missing from {a}")
            continue
        try:
            va = dgpack.verify_pack(pa.read_bytes())
            vb = dgpack.verify_pack(pb.read_bytes())
        except dgpack.DgpackError as exc:
            diffs.append(f"{pack_name} verification failed: {exc}")
            continue
        ha, hb = va["header"], vb["header"]
        # total_size depends on the local zlib encoder's deflate output length,
        # so compare only layout/format invariants that are encoder-independent.
        for key in ("version", "flags", "entry_count", "alignment", "index_offset"):
            if ha[key] != hb[key]:
                diffs.append(
                    f"{pack_name} header.{key} differs: {ha[key]!r} vs {hb[key]!r}"
                )
        ea, eb = va["entries"], vb["entries"]
        if len(ea) != len(eb):
            diffs.append(f"{pack_name} entry count differs: {len(ea)} vs {len(eb)}")
            continue
        data_a = pa.read_bytes()
        data_b = pb.read_bytes()
        for x, y in zip(ea, eb):
            for key in ("path", "type", "compression", "raw_size", "crc32"):
                if x[key] != y[key]:
                    diffs.append(
                        f"{pack_name} {x['path']} {key} differs: {x[key]!r} vs {y[key]!r}"
                    )
            if x["path"] != y["path"]:
                continue
            payload_a = dgpack._decode_payload(
                data_a[x["offset"]:x["offset"] + x["stored_size"]], x
            )
            payload_b = dgpack._decode_payload(
                data_b[y["offset"]:y["offset"] + y["stored_size"]], y
            )
            if payload_a != payload_b:
                diffs.append(f"{pack_name} payload differs for {x['path']}")
    return diffs


def _cmd_check(directory: str, quiet: bool) -> int:
    with tempfile.TemporaryDirectory(prefix="dgpack_fixture_") as tmp:
        generate_fixture(tmp, extra=False, quiet=True)
        diffs = compare_fixtures(directory, tmp)
        if diffs:
            print("FIXTURE CHECK FAILED:", file=sys.stderr)
            for diff in diffs:
                print(f"  - {diff}", file=sys.stderr)
            return 1
        exact = False
        committed = Path(directory) / "sample.dgpack"
        regen = Path(tmp) / "sample.dgpack"
        if committed.exists():
            exact = committed.read_bytes() == regen.read_bytes()
        if not quiet:
            print(
                f"FIXTURE CHECK OK dir={directory} entries={FIXTURE_ENTRY_COUNT} "
                f"semantic_match=True exact_pack_bytes_equal={exact}"
            )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--out-dir", help="directory to write the fixture into")
    group.add_argument("--check", metavar="DIR", help="compare DIR with a fresh build")
    parser.add_argument("--extra", action="store_true",
                        help="also emit stored/aligned/empty packs (build dirs)")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.check:
            return _cmd_check(args.check, args.quiet)
        generate_fixture(args.out_dir, extra=args.extra, quiet=args.quiet)
        return 0
    except dgpack.DgpackError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
