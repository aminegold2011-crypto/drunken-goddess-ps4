#!/usr/bin/env python3
"""Generate the tiny deterministic TrueType fixtures used by dg::ui tests.

The real game fonts are large extracted sfnt payloads that are never committed
(see docs/ui/fonts.md).  Host/PS4 unit tests still need real TrueType outlines
to exercise cmap lookup, per-face replacement policies, `.notdef` glyph 0,
kerning-less metrics and the glyph atlas.  This script writes three small
synthetic fonts from scratch with only the Python standard library:

* ``dg_fixture_primary.ttf`` - ASCII 0x20..0x7E + U+FFFD.  Replacement
  candidate order 0xFFFD, 0x3F therefore picks U+FFFD.
* ``dg_fixture_question.ttf`` - ASCII 0x20..0x7E, no U+FFFD.  Replacement
  candidate order picks ASCII '?'.
* ``dg_fixture_notdef.ttf`` - ASCII except '?' and no U+FFFD.  No replacement
  candidate exists, so the face's `.notdef` hollow box (glyph 0) is drawn.

Every face has upem=1000, ascender=800, descender=-200, lineGap=0, advance
500 (space 250), a glyph-unique 3x4 cell pattern for visible glyphs and a
hollow 400x700 box for `.notdef`.  Output bytes are deterministic.

The ``.ttf`` bytes are not committed: CMake runs ``--write --out <build-dir>``
at build time (target ``dg_ui_fixture_fonts``) and exposes the output
directory to host tests through ``DG_UI_FIXTURE_FONT_DIR``.  Only the small
``tests/fixtures/fonts/manifest.json`` (hashes/sizes/cmap/replacement policy)
is committed.

Usage::

    # Verify the committed manifest and any generated .ttf files in --out.
    # A source-tree --out with no .ttf files checks the manifest only.
    python tools/text/gen_test_fixture_font.py --check
    # Generate all fixture files into a build directory.
    python tools/text/gen_test_fixture_font.py --write --out build/host/src/ui/dg_fixture_fonts
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "tests" / "fixtures" / "fonts"

FIXTURE_VERSION = "dg-fixture-font/1"

UPEM = 1000
ASCENT = 800
DESCENT = -200
LINE_GAP = 0
ADVANCE = 500
SPACE_ADVANCE = 250
LSB = 50
GLYPH_X0 = 50
GLYPH_X1 = 450
GLYPH_Y0 = 0
GLYPH_Y1 = 700

# 16-bit signed delta packing helpers.


def pad4(data: bytes) -> bytes:
    return data + b"\x00" * ((4 - len(data) % 4) % 4)


def pad2(data: bytes) -> bytes:
    return data + b"\x00" * (len(data) % 2)


def simple_glyph(contours: list[list[tuple[int, int]]]) -> bytes:
    """Encodes a simple TrueType glyph (all points on-curve, long deltas)."""
    if not contours:
        return b""
    points: list[tuple[int, int]] = []
    end_pts: list[int] = []
    for contour in contours:
        points.extend(contour)
        end_pts.append(len(points) - 1)
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    out = bytearray()
    out += struct.pack(
        ">hhhhh",
        len(contours),
        min(xs),
        min(ys),
        max(xs),
        max(ys),
    )
    for e in end_pts:
        out += struct.pack(">H", e)
    out += struct.pack(">H", 0)  # instructionLength
    # Every point: on-curve, long signed 16-bit x/y delta.  Flag bits 0x02
    # (x-short) and 0x04 (y-short) clear => int16 deltas follow.
    out += bytes([0x01] * len(points))
    prev_x = 0
    for x in xs:
        out += struct.pack(">h", x - prev_x)
        prev_x = x
    prev_y = 0
    for y in ys:
        out += struct.pack(">h", y - prev_y)
        prev_y = y
    return pad2(bytes(out))


def bay_rectangle(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def notdef_glyph() -> bytes:
    outer = bay_rectangle(GLYPH_X0, GLYPH_Y0, GLYPH_X1, GLYPH_Y1)
    inner = [
        (GLYPH_X0 + 100, GLYPH_Y0 + 100),
        (GLYPH_X0 + 100, GLYPH_Y1 - 100),
        (GLYPH_X1 - 100, GLYPH_Y1 - 100),
        (GLYPH_X1 - 100, GLYPH_Y0 + 100),
    ]
    return simple_glyph([outer, inner])


def visible_glyph(codepoint: int) -> bytes:
    """Builds a deterministic, glyph-unique 3x4 cell pattern for a codepoint.

    Every mapped codepoint gets a distinct 12-bit pattern derived from an odd
    multiplicative hash of the codepoint (bijective modulo 4096, so all ASCII
    and U+FFFD are unique).  Cells are disjoint 90x90 rectangles on a 3x4
    grid inside the 400x700 em box; at least one cell is always filled so the
    glyph always produces a non-empty bitmap.  The advance is still the shared
    500 units, so metrics stay uniform while rendered pixels depend on the
    actual text (important for deterministic render-hash tests).
    """
    bits = (codepoint * 0x9E3779B1) & 0xFFF
    if bits == 0:
        bits = 1
    contours: list[list[tuple[int, int]]] = []
    for cell in range(12):
        if (bits >> cell) & 1:
            col = cell % 3
            row = cell // 3
            x0 = 70 + 120 * col
            y0 = 80 + 140 * row
            contours.append(bay_rectangle(x0, y0, x0 + 90, y0 + 90))
    return simple_glyph(contours)


def build_cmap(segments: list[tuple[int, int, int]]) -> bytes:
    """Builds a format-4 cmap subtable.

    ``segments`` is a list of (start_cp, end_cp, first_gid) contiguous runs.
    A terminating 0xFFFF segment is appended automatically.
    """
    segs = list(segments) + [(0xFFFF, 0xFFFF, 0)]
    seg_count = len(segs)
    seg_count_x2 = seg_count * 2
    entry_selector = 0
    search_range = 2
    while search_range * 2 <= seg_count_x2:
        search_range *= 2
        entry_selector += 1
    range_shift = seg_count_x2 - search_range

    body = bytearray()
    body += struct.pack(
        ">HHHHHHH",
        4,  # format
        0,  # length placeholder
        0,  # language
        seg_count_x2,
        search_range,
        entry_selector,
        range_shift,
    )
    for _, end_cp, _ in segs:
        body += struct.pack(">H", end_cp)
    body += struct.pack(">H", 0)  # reservedPad
    for start_cp, _, _ in segs:
        body += struct.pack(">H", start_cp)
    for start_cp, end_cp, first_gid in segs:
        if start_cp == 0xFFFF and end_cp == 0xFFFF:
            delta = 1
        else:
            delta = (first_gid - start_cp) & 0xFFFF
        body += struct.pack(">H", delta)
    for _ in segs:
        body += struct.pack(">H", 0)  # idRangeOffset
    struct.pack_into(">H", body, 2, len(body))
    # The `cmap` table itself: version 0, one encoding record pointing at the
    # format-4 subtable (Microsoft / Unicode BMP, platform 3 encoding 1).
    subtable = bytes(body)
    header = struct.pack(">HH", 0, 1)
    record = struct.pack(">HHI", 3, 1, 12)
    return pad4(header + record + subtable)


def build_font(cmap_runs: list[tuple[int, int, int]]) -> bytes:
    # Assign glyph ids: gid 0 = .notdef; gid 1..N = one per mapped codepoint.
    mapped: list[int] = []
    for start_cp, end_cp, _ in cmap_runs:
        mapped.extend(range(start_cp, end_cp + 1))
    # Re-number contiguous runs sequentially starting at gid 1.
    segments: list[tuple[int, int, int]] = []
    gid = 1
    for start_cp, end_cp in cmap_runs_as_ranges(cmap_runs):
        segments.append((start_cp, end_cp, gid))
        gid += end_cp - start_cp + 1
    num_glyphs = gid

    cp_to_gid: dict[int, int] = {}
    for start_cp, end_cp, first_gid in segments:
        for offset, cp in enumerate(range(start_cp, end_cp + 1)):
            cp_to_gid[cp] = first_gid + offset

    glyphs: list[bytes] = [notdef_glyph()]
    for g in range(1, num_glyphs):
        # Find which codepoint this gid maps to; space is empty, others box.
        cp = next(c for c, gg in cp_to_gid.items() if gg == g)
        glyphs.append(b"" if cp == 0x20 else visible_glyph(cp))

    # glyf + short-format loca.
    glyf = bytearray()
    offsets: list[int] = []
    for glyph in glyphs:
        offsets.append(len(glyf))
        glyf += glyph
        if len(glyf) % 2:
            glyf += b"\x00"
    offsets.append(len(glyf))
    loca = b"".join(struct.pack(">H", off // 2) for off in offsets)

    num_hmetrics = num_glyphs
    hmtx = bytearray()
    for g in range(num_glyphs):
        cp = next((c for c, gg in cp_to_gid.items() if gg == g), None)
        advance = SPACE_ADVANCE if cp == 0x20 else (ADVANCE if g != 0 else ADVANCE)
        hmtx += struct.pack(">Hh", advance, LSB if g != 0 else GLYPH_X0)

    cmap = build_cmap(segments)

    head = bytearray(54)
    struct.pack_into(
        ">IIIIHHqqhhhhHHhhh",
        head,
        0,
        0x00010000,  # version
        0x00010000,  # fontRevision
        0,  # checkSumAdjustment (filled later)
        0x5F0F3CF5,  # magicNumber
        0x000B,  # flags
        UPEM,
        0,
        0,
        GLYPH_X0,
        GLYPH_Y0,
        GLYPH_X1,
        GLYPH_Y1,
        0,  # macStyle
        8,  # lowestRecPPEM
        2,  # fontDirectionHint
        0,  # indexToLocFormat (short)
        0,  # glyphDataFormat
    )

    hhea = bytearray(36)
    struct.pack_into(
        ">IhhhHhhhhhhhhhhhH",
        hhea,
        0,
        0x00010000,
        ASCENT,
        DESCENT,
        LINE_GAP,
        ADVANCE,
        GLYPH_X0,
        GLYPH_X0,
        GLYPH_X1,
        1,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        num_hmetrics,
    )

    maxp = bytearray(32)
    struct.pack_into(
        ">IHHHHHHHHHHHHHH",
        maxp,
        0,
        0x00010000,
        num_glyphs,
        8,
        2,
        0,
        0,
        2,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
    )

    tables = {
        b"cmap": cmap,
        b"glyf": bytes(glyf),
        b"head": bytes(head),
        b"hhea": bytes(hhea),
        b"hmtx": bytes(hmtx),
        b"loca": loca,
        b"maxp": bytes(maxp),
    }

    tags = sorted(tables)
    num_tables = len(tags)
    entry_selector = 0
    search_range = 16
    while search_range * 2 <= num_tables * 16:
        search_range *= 2
        entry_selector += 1
    range_shift = num_tables * 16 - search_range

    def checksum(data: bytes) -> int:
        padded = pad4(data)
        total = 0
        for i in range(0, len(padded), 4):
            total = (total + struct.unpack(">I", padded[i : i + 4])[0]) & 0xFFFFFFFF
        return total

    offset = 12 + 16 * num_tables
    records = []
    body = bytearray()
    for tag in tags:
        data = tables[tag]
        records.append((tag, checksum(data), offset, len(data)))
        body += pad4(data)
        offset += len(pad4(data))

    header = struct.pack(
        ">IHHHH", 0x00010000, num_tables, search_range, entry_selector, range_shift
    )
    directory = b"".join(
        struct.pack(">4sIII", tag, csum, off, length)
        for tag, csum, off, length in records
    )
    font = bytearray(header + directory + body)
    # Compute head checkSumAdjustment over the whole font with the field zeroed.
    whole = checksum(bytes(font))
    adjustment = (0xB1B0AFBA - whole) & 0xFFFFFFFF
    head_offset = next(off for tag, _, off, _ in records if tag == b"head")
    struct.pack_into(">I", font, head_offset + 8, adjustment)
    return bytes(font)


def cmap_runs_as_ranges(runs: list[tuple[int, int, int]]) -> list[tuple[int, int]]:
    return [(start, end) for start, end, _ in runs]


def generate() -> dict[str, bytes]:
    ascii_full = [(0x20, 0x7E, 1)]
    # ASCII without '?' (0x3F).
    ascii_no_question = [(0x20, 0x3E, 1), (0x40, 0x7E, 1)]
    return {
        "dg_fixture_primary.ttf": build_font(ascii_full + [(0xFFFD, 0xFFFD, 1)]),
        "dg_fixture_question.ttf": build_font(ascii_full),
        "dg_fixture_notdef.ttf": build_font(ascii_no_question),
    }


def manifest_for(data: dict[str, bytes]) -> dict:
    return {
        "schema": "dg.test-fixture-fonts/1",
        "generator": "tools/text/gen_test_fixture_font.py",
        "fixture_version": FIXTURE_VERSION,
        "synthetic": True,
        "note": "Synthetic test-only TrueType faces generated from scratch; not game assets.",
        "upem": UPEM,
        "ascent": ASCENT,
        "descent": DESCENT,
        "line_gap": LINE_GAP,
        "advance": ADVANCE,
        "space_advance": SPACE_ADVANCE,
        "faces": {
            "dg_fixture_primary.ttf": {
                "sha256": hashlib.sha256(data["dg_fixture_primary.ttf"]).hexdigest(),
                "size": len(data["dg_fixture_primary.ttf"]),
                "cmap": "ASCII 0x20..0x7E + U+FFFD",
                "replacement_codepoint": 0xFFFD,
                "replacement_policy": "derived candidate order picks U+FFFD",
            },
            "dg_fixture_question.ttf": {
                "sha256": hashlib.sha256(data["dg_fixture_question.ttf"]).hexdigest(),
                "size": len(data["dg_fixture_question.ttf"]),
                "cmap": "ASCII 0x20..0x7E (includes '?')",
                "replacement_codepoint": 0x3F,
                "replacement_policy": "derived candidate order picks '?'",
            },
            "dg_fixture_notdef.ttf": {
                "sha256": hashlib.sha256(data["dg_fixture_notdef.ttf"]).hexdigest(),
                "size": len(data["dg_fixture_notdef.ttf"]),
                "cmap": "ASCII except '?' (no U+FFFD)",
                "replacement_codepoint": None,
                "replacement_policy": "no replacement candidate -> glyph 0 .notdef box",
            },
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    data = generate()
    manifest = manifest_for(data)
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    outputs = dict(data)
    outputs["manifest.json"] = manifest_bytes

    if args.write:
        args.out.mkdir(parents=True, exist_ok=True)
        for name, blob in sorted(outputs.items()):
            (args.out / name).write_bytes(blob)
        print(f"wrote {len(outputs)} fixture files to {args.out}")
        return 0

    bad = 0
    source_tree = args.out.resolve() == DEFAULT_OUT.resolve()

    def check_file(name: str, blob: bytes, missing_ok: bool) -> None:
        nonlocal bad
        path = args.out / name
        if not path.exists():
            if missing_ok:
                print(f"ABSENT {name} (generated at build time; not committed)")
            else:
                print(f"MISSING {path}")
                bad += 1
            return
        actual = path.read_bytes()
        if actual != blob:
            print(
                f"MISMATCH {path} (expected sha256 "
                f"{hashlib.sha256(blob).hexdigest()}, got {hashlib.sha256(actual).hexdigest()})"
            )
            bad += 1
            return
        print(f"OK {name} {len(blob)} bytes sha256={hashlib.sha256(blob).hexdigest()}")

    for name in sorted(outputs):
        is_manifest = name == "manifest.json"
        check_file(name, outputs[name], missing_ok=(not is_manifest and source_tree))
    if bad:
        return 1
    print(f"fixture check OK: {len(outputs)} entries in {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
