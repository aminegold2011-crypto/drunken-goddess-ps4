#!/usr/bin/env python3
"""Derive compact per-texture flags from an e09 rendering probe dump.

Input: JSONL written by ``tools/rendering/probe`` (``dumpall`` mode) or any
JSONL with one package per line containing an ``exports`` list of
``{"n": name, "clr": "UTexture2D"|"UTexture2DArray", "data": {...}}`` records.
The raw 31 MB probe dump is not committed; the small derived sidecar
``analysis/textures/texture_semantics.json`` is.

Task x01.  The derived fields are limited to UTexture serialized properties
needed by the texture converter:

* ``srgb``: ``false`` only when the asset serialized ``SRGB = false``; omitted
  ``SRGB`` follows the UTexture default ``true`` (see e09 R-15).
* ``compression``: ``TextureCompressionSettings`` enum value without namespace
  (``TC_Normalmap``, ...) or ``null`` when omitted.
* ``lod_group``: ``TextureGroup`` enum value without namespace or ``null``.
* ``never_stream`` / ``virtual_texture``: serialized booleans (default false).
* ``pixel_format`` / ``mip_count``: cooked format and serialized mip count.

Only ``/Game/...`` Texture2D / Texture2DArray exports are recorded.  The one
game texture whose package key is not representable in the probe dump
(non-ASCII Hiragana name under ``Bacchus/Art/UI/Daialogue``) is absent here;
the converter falls back to the format/path policy and reports it as a
fallback.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.texture_semantics.v1"
GENERATOR = "tools/assets/derive_texture_semantics.py/1.0"


def _strip_ns(value: Any, prefix: str) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    if value.startswith(prefix):
        value = value[len(prefix):]
    return value or None


def derive_from_dump(dump_path: Path) -> dict[str, dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}
    with dump_path.open("r", encoding="utf-8", errors="replace") as fh:
        for line_no, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{dump_path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(record, dict) or "error" in record:
                continue
            for export in record.get("exports") or []:
                if not isinstance(export, dict):
                    continue
                if export.get("clr") not in ("UTexture2D", "UTexture2DArray"):
                    continue
                data = export.get("data")
                if not isinstance(data, dict):
                    continue
                package = data.get("Package")
                if not isinstance(package, str) or not package.startswith("/Game/"):
                    continue
                props = data.get("Properties") or {}
                if not isinstance(props, dict):
                    props = {}
                raw_srgb = props.get("SRGB", None)
                srgb_explicit = "SRGB" in props and raw_srgb is not None
                srgb = bool(raw_srgb) if srgb_explicit else True
                mips = data.get("Mips")
                mip_count = len(mips) if isinstance(mips, list) else None
                entry = {
                    "srgb": srgb,
                    "srgb_explicit": bool(srgb_explicit),
                    "compression": _strip_ns(props.get("CompressionSettings"), "TextureCompressionSettings::"),
                    "lod_group": _strip_ns(props.get("LODGroup"), "TextureGroup::"),
                    "never_stream": bool(props.get("NeverStream", False)),
                    "virtual_texture": bool(props.get("VirtualTextureStreaming", False)),
                    "pixel_format": data.get("PixelFormat"),
                    "mip_count": mip_count,
                    "class": "Texture2DArray" if export.get("clr") == "UTexture2DArray" else "Texture2D",
                }
                previous = entries.get(package)
                if previous is not None and previous != entry:
                    raise ValueError(f"conflicting duplicate export for {package!r}")
                entries[package] = entry
    return dict(sorted(entries.items()))


def build_document(entries: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "source": (
            "e09 render probe dumpall JSONL (tools/rendering/probe; not committed); "
            "/Game/ UTexture2D and UTexture2DArray exports"
        ),
        "count": len(entries),
        "entries": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--render-dump", required=True, type=Path, help="e09 probe JSONL dump")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("analysis/textures/texture_semantics.json"),
        help="output sidecar JSON (default: analysis/textures/texture_semantics.json)",
    )
    args = parser.parse_args(argv)
    try:
        entries = derive_from_dump(args.render_dump)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not entries:
        print("error: no /Game/ texture exports found in dump", file=sys.stderr)
        return 1
    doc = build_document(entries)
    payload = json.dumps(doc, ensure_ascii=True, separators=(",", ":"), sort_keys=False) + "\n"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(payload)
    srgb_false = sum(1 for e in entries.values() if not e["srgb"])
    omitted = sum(1 for e in entries.values() if not e["srgb_explicit"])
    print(
        f"wrote {args.out} ({len(payload)} bytes): {len(entries)} entries, "
        f"srgb=false {srgb_false}, srgb omitted/default-true {omitted}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
