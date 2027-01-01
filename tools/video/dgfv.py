#!/usr/bin/env python3
"""Pack/inspect/verify DGFV v1 uncompressed RGBA8 frame containers.

Format matches src/video/host_sources.cpp and docs/architecture/video.md:
48-byte little-endian header ("DGFV", version 1, headerSize 48, width,
height, frameCount, fpsNumerator, fpsDenominator, pixelFormat=0, flags=0,
payloadOffset u64) followed by tightly packed RGBA8 frames.

Intended for synthetic test fixtures and host debugging only; never commit
frames or .dgfv files derived from original game media.
"""

from __future__ import annotations

import argparse
import hashlib
import struct
import sys
from pathlib import Path

MAGIC = b"DGFV"
VERSION = 1
HEADER_SIZE = 48
HEADER_STRUCT = struct.Struct("<4sIIIIIIIIIQ")


def parse_header(data: bytes):
    if len(data) < HEADER_SIZE:
        raise ValueError("file is truncated (smaller than 48-byte header)")
    if data[:4] != MAGIC:
        raise ValueError("bad magic (expected 'DGFV')")
    (
        magic,
        version,
        header_size,
        width,
        height,
        frame_count,
        fps_num,
        fps_den,
        pixel_format,
        flags,
        payload_offset,
    ) = HEADER_STRUCT.unpack_from(data, 0)
    if version != VERSION:
        raise ValueError(f"unsupported version {version} (expected 1)")
    if header_size != HEADER_SIZE:
        raise ValueError(f"unsupported header size {header_size} (expected 48)")
    if pixel_format != 0:
        raise ValueError(f"unsupported pixel format {pixel_format} (expected 0=RGBA8)")
    if flags != 0:
        raise ValueError(f"unsupported flags {flags} (expected 0)")
    if width == 0 or height == 0 or frame_count == 0:
        raise ValueError("dimensions and frame count must be positive")
    if fps_num == 0 or fps_den == 0:
        raise ValueError("fps numerator/denominator must be positive")
    if payload_offset < HEADER_SIZE:
        raise ValueError("payload offset is smaller than header size")
    if payload_offset > len(data):
        raise ValueError("payload offset is outside the file")
    frame_bytes = width * height * 4
    payload_bytes = frame_bytes * frame_count
    expected = payload_offset + payload_bytes
    if expected != len(data):
        raise ValueError(
            f"file size mismatch (file={len(data)}, expected={expected})"
        )
    return {
        "version": version,
        "header_size": header_size,
        "width": width,
        "height": height,
        "frame_count": frame_count,
        "fps_num": fps_num,
        "fps_den": fps_den,
        "fps": fps_num / fps_den,
        "pixel_format": pixel_format,
        "flags": flags,
        "payload_offset": payload_offset,
        "frame_bytes": frame_bytes,
    }


def cmd_pack(args: argparse.Namespace) -> int:
    if args.width <= 0 or args.height <= 0:
        print("width and height must be positive", file=sys.stderr)
        return 2
    if args.fps_num <= 0 or args.fps_den <= 0:
        print("fps numerator and denominator must be positive", file=sys.stderr)
        return 2
    frame_bytes = args.width * args.height * 4
    pattern = args.pattern
    if "%" not in pattern:
        print("--pattern must contain a printf-style integer conversion", file=sys.stderr)
        return 2

    frames = []
    index = 0
    while True:
        name = pattern % index
        path = Path(args.input_dir) / name
        if not path.exists():
            if args.frames and index < args.frames:
                print(f"missing frame: {path}", file=sys.stderr)
                return 1
            break
        if args.frames and index >= args.frames:
            break
        data = path.read_bytes()
        if len(data) != frame_bytes:
            print(
                f"frame {path} has {len(data)} bytes, expected {frame_bytes}",
                file=sys.stderr,
            )
            return 1
        frames.append(data)
        index += 1
        if args.frames and index >= args.frames:
            break
    if not frames:
        print(f"no frames matching {pattern!r} in {args.input_dir}", file=sys.stderr)
        return 1
    if args.frames and len(frames) != args.frames:
        print(
            f"expected {args.frames} frames, found {len(frames)}",
            file=sys.stderr,
        )
        return 1

    header = HEADER_STRUCT.pack(
        MAGIC,
        VERSION,
        HEADER_SIZE,
        args.width,
        args.height,
        len(frames),
        args.fps_num,
        args.fps_den,
        0,
        0,
        HEADER_SIZE,
    )
    assert len(header) == HEADER_SIZE
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as handle:
        handle.write(header)
        for frame in frames:
            handle.write(frame)
    print(
        f"wrote {out_path} frames={len(frames)} size={HEADER_SIZE + len(frames) * frame_bytes}"
    )
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    path = Path(args.file)
    data = path.read_bytes()
    try:
        info = parse_header(data)
    except ValueError as exc:
        print(f"INVALID {path}: {exc}", file=sys.stderr)
        return 1
    print(f"file={path}")
    print(f"size_bytes={len(data)}")
    print(f"version={info['version']} header_size={info['header_size']}")
    print(f"width={info['width']} height={info['height']} frame_count={info['frame_count']}")
    print(f"fps_num={info['fps_num']} fps_den={info['fps_den']} fps={info['fps']:.6f}")
    print(f"pixel_format={info['pixel_format']} flags={info['flags']}")
    print(f"payload_offset={info['payload_offset']} frame_bytes={info['frame_bytes']}")
    print(f"sha256={hashlib.sha256(data).hexdigest()}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    path = Path(args.file)
    data = path.read_bytes()
    try:
        info = parse_header(data)
    except ValueError as exc:
        print(f"INVALID {path}: {exc}", file=sys.stderr)
        return 1
    print(
        f"OK {path}: {info['width']}x{info['height']} frames={info['frame_count']} "
        f"fps={info['fps']:.6f} frame_bytes={info['frame_bytes']}"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    pack = sub.add_parser("pack", help="pack a directory of raw RGBA8 frames into DGFV")
    pack.add_argument("--input-dir", required=True)
    pack.add_argument("--output", required=True)
    pack.add_argument("--width", type=int, required=True)
    pack.add_argument("--height", type=int, required=True)
    pack.add_argument("--fps-num", type=int, required=True)
    pack.add_argument("--fps-den", type=int, required=True)
    pack.add_argument("--pattern", default="frame_%06d.rgba")
    pack.add_argument("--frames", type=int, default=0)
    pack.set_defaults(func=cmd_pack)

    info = sub.add_parser("info", help="print DGFV header fields and sha256")
    info.add_argument("file")
    info.set_defaults(func=cmd_info)

    verify = sub.add_parser("verify", help="validate a DGFV file")
    verify.add_argument("file")
    verify.set_defaults(func=cmd_verify)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
