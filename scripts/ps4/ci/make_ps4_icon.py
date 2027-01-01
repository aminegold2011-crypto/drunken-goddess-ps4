#!/usr/bin/env python3
"""Generate the clean-room PS4 package icon (512x512, 8-bit RGB PNG).

OpenOrbis packaging requires sce_sys/icon0.png to be a 512x512 PNG with no
alpha channel (bit depth 8, PNG color type 2). The binary asset is generated
deterministically from this script instead of committing a PNG: the repository
git-ignores image binaries and the game's original artwork must never be used.

The art is an original procedural mark (gold goblet on an indigo gradient),
generated only from the standard library (struct + zlib). Running the script
twice produces byte-identical output.
"""

from __future__ import annotations

import argparse
import hashlib
import struct
import zlib
from pathlib import Path

ICON_SIZE = 512
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    body = tag + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def render_rgb() -> bytes:
    size = ICON_SIZE
    rows = bytearray()
    for y in range(size):
        rows.append(0)  # PNG filter type 0 (None)
        fy = y / (size - 1)
        for x in range(size):
            fx = x / (size - 1)
            # Deep indigo vertical gradient with a soft central glow.
            r = 16 + 26 * fy
            g = 10 + 18 * fy
            b = 40 + 62 * fy
            dx = x - 256.0
            dy = y - 230.0
            glow = max(0.0, 1.0 - (dx * dx + dy * dy) / (250.0 * 250.0))
            r += 38 * glow
            g += 20 * glow
            b += 70 * glow

            cx = x - 256
            # Goblet bowl: wide rim tapering to the stem.
            in_bowl = False
            if 126 <= y <= 262:
                t = (y - 126) / 136.0
                half = 124.0 - 94.0 * (t * t)
                in_bowl = abs(cx) <= half
            in_stem = abs(cx) <= (11 + max(0, (y - 262)) * 0.018) and 262 < y <= 398
            in_foot = False
            if 390 <= y <= 408:
                t = (y - 390) / 18.0
                half = 22 + 88 * t
                in_foot = abs(cx) <= half

            if in_bowl or in_stem or in_foot:
                # Gold with a vertical sheen and a darker right-hand edge.
                shade = 0.82 + 0.18 * (1.0 - fy)
                edge = 1.0 - 0.16 * abs(cx) / 130.0
                r, g, b = 238 * shade * edge, 196 * shade * edge, 86 * shade * edge

            # Deep red wine surface inside the bowl rim.
            if 134 <= y <= 156:
                t = (y - 134) / 22.0
                half = 108.0 * (1.0 - abs(t - 0.5) * 1.8)
                if half > 0 and abs(cx) <= half:
                    r, g, b = 148 + 20 * (1 - t), 24, 74

            rows += bytes((max(0, min(255, int(r))), max(0, min(255, int(g))), max(0, min(255, int(b)))))
    return bytes(rows)


def build_png() -> bytes:
    ihdr = struct.pack(">IIBBBBB", ICON_SIZE, ICON_SIZE, 8, 2, 0, 0, 0)
    idat = zlib.compress(render_rgb(), 9)
    return PNG_SIGNATURE + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b"")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="output path for icon0.png")
    args = parser.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    data = build_png()
    out.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    print(f"wrote {out} ({ICON_SIZE}x{ICON_SIZE} RGB, {len(data)} bytes, sha256 {digest})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
