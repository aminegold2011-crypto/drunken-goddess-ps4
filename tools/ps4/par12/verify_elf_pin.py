#!/usr/bin/env python3
"""P12-B: compare an independently rebuilt PS4 GNM-ON ELF against the canonical ELF."""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib


TOKENS = [
    b"libSceGnmDriver.so",
    b"libSceVideoOut.so",
    b"Ps4GnmBackend",
    b"Ps4GnmDeviceImpl",
    b"/app0/assets/shaders",
    b"clear.frag.sb",
    b"dg_2d.vert.sb",
    b"dg_2d.frag.sb",
    b"dg_scene3d.vert.sb",
    b"dg_scene3d.frag.sb",
    b"tri_static.vert.sb",
    b"tri_static.frag.sb",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rebuilt-elf", required=True)
    ap.add_argument("--canonical-elf", required=True)
    ap.add_argument("--build-info", default=None)
    ap.add_argument("--build-log", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    rebuilt_path = pathlib.Path(args.rebuilt_elf)
    canonical_path = pathlib.Path(args.canonical_elf)
    rebuilt = rebuilt_path.read_bytes()
    canonical = canonical_path.read_bytes()
    same_size = len(rebuilt) == len(canonical)
    same_bytes = None
    first_diff = None
    if same_size:
        same_bytes = 0
        for idx, (a, b) in enumerate(zip(rebuilt, canonical)):
            if a == b:
                same_bytes += 1
            elif first_diff is None:
                first_diff = idx
    byte_identical = same_size and same_bytes == len(rebuilt)

    out = {
        "schema": "par12-agent56-elf-pin-compare/1",
        "rebuilt_elf": {
            "path": str(rebuilt_path),
            "bytes": len(rebuilt),
            "sha256": sha256_bytes(rebuilt),
        },
        "canonical_elf": {
            "path": str(canonical_path),
            "bytes": len(canonical),
            "sha256": sha256_bytes(canonical),
        },
        "same_size": same_size,
        "same_bytes": same_bytes,
        "first_diff_offset": first_diff,
        "byte_identical": byte_identical,
        "canonical_elf_markers": {
            tok.decode("ascii"): canonical.count(tok) for tok in TOKENS
        },
    }
    if args.build_info:
        bi = pathlib.Path(args.build_info)
        out["canonical_build_info"] = {
            "path": str(bi),
            "sha256": sha256_bytes(bi.read_bytes()),
            "text": bi.read_text(encoding="utf-8", errors="replace"),
        }
    if args.build_log:
        bl = pathlib.Path(args.build_log)
        log_raw = bl.read_bytes()
        lines = log_raw.decode("utf-8", errors="replace").splitlines()
        out["rebuild_log"] = {
            "path": str(bl),
            "bytes": len(log_raw),
            "sha256": sha256_bytes(log_raw),
            "tail": lines[-8:],
        }
    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(
        f"rebuilt {len(rebuilt)} bytes sha256={out['rebuilt_elf']['sha256']}\n"
        f"canonical {len(canonical)} bytes sha256={out['canonical_elf']['sha256']}\n"
        f"same_size={same_size} same_bytes={same_bytes} byte_identical={byte_identical}"
    )
    return 0 if byte_identical else 1


if __name__ == "__main__":
    raise SystemExit(main())
