#!/usr/bin/env python3
"""P12-B: pin the ORIGINAL shipping build's shader-pipeline evidence.

Scans the original Windows UE 5.8 shipping executable and cooked pak under
``C:/dgps4-cache/original`` for shader-container/pipeline tokens and records
file hashes, counts and first-occurrence context. The original build is a
D3D11/SM5 target; the port ships PS4 GNM ``.sb`` shader binaries, so the two
shader sets are not byte-comparable. This evidence documents that fact with
exact hashes and counted markers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib

TOKENS = [
    b"OrbShdr",
    b"PSSL",
    b"PSSLC",
    b"GnmShader",
    b"sceGnm",
    b"D3D11",
    b"DXBC",
    b"dxc",
    b"PCD3D_SM5",
    b"SM5",
    b".ushaderbytecode",
    b"FShaderMap",
    b"ShaderModel",
    b"glslang",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def scan(path: pathlib.Path) -> dict:
    data = path.read_bytes()
    counts = {}
    contexts = {}
    for token in TOKENS:
        name = token.decode("ascii")
        count = data.count(token)
        counts[name] = count
        if 1 <= count <= 2:
            idx = data.find(token)
            lo = max(0, idx - 24)
            hi = min(len(data), idx + len(token) + 24)
            snippet = data[lo:hi]
            contexts[name] = {
                "offset": idx,
                "ascii": "".join(chr(b) if 32 <= b < 127 else "." for b in snippet),
            }
    return {
        "path": str(path),
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "token_counts": counts,
        "first_occurrence_context": contexts,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--original-root", default=r"C:\dgps4-cache\original")
    ap.add_argument("--port-manifest", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    root = pathlib.Path(args.original_root)
    game = root / "PUKEY_GODDESS_SHOT_TRICK"
    exe = game / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    pak = game / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    missing = [str(p) for p in (exe, pak) if not p.is_file()]
    if missing:
        raise SystemExit(
            "original cache incomplete: missing " + ", ".join(missing)
            + " (run: python bin/ps4-fetch.py ensure)"
        )

    exe_scan = scan(exe)
    pak_scan = scan(pak)
    gnm_markers = ["OrbShdr", "PSSLC", "GnmShader", "sceGnm"]
    d3d_markers = ["D3D11", "DXBC", "dxc", "PCD3D_SM5", "SM5", ".ushaderbytecode", "FShaderMap"]
    out = {
        "schema": "par12-agent56-original-shader-scan/1",
        "original_root": str(root),
        "executable": exe_scan,
        "pak": pak_scan,
        "ps4_gnm_marker_totals": {
            t: exe_scan["token_counts"][t] + pak_scan["token_counts"][t]
            for t in gnm_markers
        },
        "d3d11_sm5_marker_totals": {
            t: exe_scan["token_counts"][t] + pak_scan["token_counts"][t]
            for t in d3d_markers
        },
    }
    if args.port_manifest:
        mp = pathlib.Path(args.port_manifest)
        raw = mp.read_bytes()
        man = json.loads(raw.decode("utf-8"))
        out["port_manifest"] = {
            "path": str(mp),
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "target": man.get("target"),
            "shaders": [
                {"file": e["file"], "size": e["size"], "sha256": e["sha256"]}
                for e in man.get("shaders", [])
            ],
        }
    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"original exe: {exe_scan['bytes']} bytes sha256={exe_scan['sha256']}")
    print(f"original pak: {pak_scan['bytes']} bytes sha256={pak_scan['sha256']}")
    print(f"PS4 GNM marker totals: {out['ps4_gnm_marker_totals']}")
    print(f"D3D11/SM5 marker totals: {out['d3d11_sm5_marker_totals']}")
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
