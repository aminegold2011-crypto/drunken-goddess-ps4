#!/usr/bin/env python3
"""build_ui_texture_index.py - compact UE-asset-name -> dgpack texture index.

The wave-5 UI layouts reference textures by UE object name/path (for example
``Base_Button_Normal_`` /
``/Game/Bacchus/Art/UI/Common/Texture/Base_Button_Normal_.Base_Button_Normal_``).
Runtime code cannot open unpacked UE assets; it loads converted textures from
``ui.dgpack`` / ``textures.dgpack``. This tool derives a small committed lookup
index ``analysis/ui/runtime/ui_texture_index.json`` (schema
``dg.ui-texture-index/1``) joining:

  * ``analysis/ui/runtime/ui_layouts_bundle.json`` assets.textures
    (asset name -> runtime path / converted sha256 / dimensions),
  * ``analysis/textures/texture_inventory.json`` (UE asset path -> export name,
    converted filename, dimensions, sha256),
  * ``analysis/textures/texture_fragment.json`` (``note`` asset=/Game/... ->
    pack path, format, sizes),
  * a bundle ``manifest.json`` (pack entry path/format/size/raw_size/sha256) or
    ``--ui-pack``/``--textures-pack`` dgpack files when the textual manifest is
    unavailable.

Resolution order for a layout texture entry:
  1. exact runtime path in the bundle manifest,
  2. runtime path + ``_`` (UE textures with a trailing underscore, e.g.
     ``base_button_normal_``),
  3. ``textures/ui/art/...`` -> ``textures/art/...`` (+ trailing ``_``),
  4. inventory record matching the export name -> fragment ``note`` asset path
     -> pack path.

Outputs a deterministic JSON file (sorted keys, LF, trailing newline) with an
``entries`` map keyed by lower-cased UE asset name plus ``by_runtime_path`` and
``unresolved`` lists. Usage:

  python tools/assets/build_ui_texture_index.py \
      --manifest C:/dgps4-cache/bundle/manifest.json \
      --out analysis/ui/runtime/ui_texture_index.json --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
from typing import Any

TOOL_ID = "tools/assets/build_ui_texture_index.py/1.0"
SCHEMA = "dg.ui-texture-index/1"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]

_ASSET_NOTE_RE = re.compile(r"asset=([^;]+)")


def load_json(path: pathlib.Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_tex_path(path: str) -> str:
    s = path.replace("\\", "/").strip().lower()
    while s.startswith("/"):
        s = s[1:]
    return s


def ue_object_to_asset_path(ue_path: str) -> str:
    """``/Game/A/B.B`` -> ``/Game/A/B`` (object path without the .Object suffix)."""
    if not ue_path:
        return ""
    base = ue_path.split(":", 1)[0]
    head, sep, tail = base.rpartition("/")
    if sep and "." in tail:
        tail = tail.split(".", 1)[0]
    return (head + "/" + tail) if sep else base.split(".", 1)[0]


def load_manifest_entries(manifest_path: pathlib.Path) -> dict[str, dict[str, Any]]:
    m = load_json(manifest_path)
    out: dict[str, dict[str, Any]] = {}
    for e in m.get("entries", []):
        if e.get("type") != "texture":
            continue
        path = normalize_tex_path(str(e.get("path", "")))
        if not path:
            continue
        meta = e.get("meta") or {}
        out[path] = {
            "pack": e.get("pack", ""),
            "path": path,
            "format": e.get("format") or meta.get("pixel_format") or "",
            "width": int(meta.get("width") or 0),
            "height": int(meta.get("height") or 0),
            "storage": e.get("storage", "pack"),
            "codec": e.get("codec", "none"),
            "stored_size": int(e.get("size") or 0),
            "raw_size": int(e.get("raw_size") or 0),
            "sha256": e.get("sha256", ""),
        }
    return out


def pack_entries_from_pack(pack_path: pathlib.Path) -> dict[str, dict[str, Any]]:
    """Fallback: read a dgpack directly (no manifest.json available)."""
    data = pack_path.read_bytes()
    import struct
    if len(data) < 64 or data[:8] != b"DGPACK\r\n":
        raise ValueError(f"not a dgpack v1 file: {pack_path}")
    major, minor = struct.unpack_from("<HH", data, 8)
    if (major, minor) != (1, 0):
        raise ValueError(f"unsupported dgpack version {major}.{minor}: {pack_path}")
    flags, entry_count, index_offset, index_size = struct.unpack_from("<IIQQ", data, 12)
    out: dict[str, dict[str, Any]] = {}
    for i in range(entry_count):
        off = index_offset + i * 48
        path = data[off:off + 1024].split(b"\x00", 1)[0].decode("utf-8")
        asset_type, compression, _flags = struct.unpack_from("<HHH", data, off + 1024)
        if asset_type != 1:  # texture
            continue
        payload_off, stored_size, raw_size, _crc = struct.unpack_from("<QQQI", data, off + 1030)
        out[normalize_tex_path(path)] = {
            "pack": pack_path.stem.replace(".dgpack", ""),
            "path": normalize_tex_path(path),
            "format": "",
            "width": 0,
            "height": 0,
            "storage": "pack",
            "codec": "zlib" if compression == 1 else "none",
            "stored_size": int(stored_size),
            "raw_size": int(raw_size),
            "sha256": "",
        }
    return out


def resolve_pack_path(runtime_path: str, pack_entries: dict[str, dict[str, Any]]) -> str:
    rt = normalize_tex_path(runtime_path)
    candidates = [rt, rt + "_"]
    if rt.startswith("textures/ui/art/"):
        alt = "textures/art/" + rt[len("textures/ui/art/"):]
        candidates += [alt, alt + "_"]
    if not rt.startswith("textures/"):
        candidates += ["textures/" + rt, "textures/" + rt + "_"]
    for c in candidates:
        if c in pack_entries:
            return c
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", default=str(REPO_ROOT))
    ap.add_argument("--manifest", default="", help="bundle manifest.json (dg.asset-manifest/1)")
    ap.add_argument("--bundle-ui-pack", default="", help="fallback ui.dgpack")
    ap.add_argument("--bundle-textures-pack", default="", help="fallback textures.dgpack")
    ap.add_argument("--out", default="analysis/ui/runtime/ui_texture_index.json")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    repo = pathlib.Path(args.repo_root).resolve()
    bundle = load_json(repo / "analysis/ui/runtime/ui_layouts_bundle.json")
    inventory = load_json(repo / "analysis/textures/texture_inventory.json")
    fragment = load_json(repo / "analysis/textures/texture_fragment.json")

    if args.manifest:
        manifest_path = pathlib.Path(args.manifest)
        pack_entries = load_manifest_entries(manifest_path)
        manifest_ref = {
            "path": manifest_path.name,
            "sha256": sha256_file(manifest_path),
        }
    else:
        pack_entries = {}
        if args.bundle_ui_pack and pathlib.Path(args.bundle_ui_pack).is_file():
            pack_entries.update(pack_entries_from_pack(pathlib.Path(args.bundle_ui_pack)))
        if args.bundle_textures_pack and pathlib.Path(args.bundle_textures_pack).is_file():
            pack_entries.update(pack_entries_from_pack(pathlib.Path(args.bundle_textures_pack)))
        manifest_ref = {"path": "dgpack fallback", "sha256": ""}

    # inventory: export_name(lower) -> record; asset_path -> record
    inv_by_name: dict[str, dict[str, Any]] = {}
    inv_by_asset: dict[str, dict[str, Any]] = {}
    for rec in inventory.get("textures", []):
        name = str(rec.get("export_name") or "").lower()
        asset = str(rec.get("asset_path") or "")
        if name:
            inv_by_name.setdefault(name, rec)
        if asset:
            inv_by_asset.setdefault(asset.lower(), rec)

    # fragment: asset path (lower) -> pack path
    frag_by_asset: dict[str, str] = {}
    for e in fragment.get("entries", []):
        if e.get("type") != "texture":
            continue
        note = str(e.get("note") or "")
        m = _ASSET_NOTE_RE.search(note)
        if not m:
            continue
        asset = m.group(1).strip().lower()
        if asset.startswith("/game/"):
            asset = "/" + asset[6:]
        frag_by_asset.setdefault(asset, normalize_tex_path(str(e.get("path", ""))))
        # also index by the short /Game/Bacchus/... path if the note has another prefix
        if asset.startswith("/game/"):
            frag_by_asset.setdefault("/" + asset[len("/game/"):], normalize_tex_path(str(e.get("path", ""))))

    entries: dict[str, dict[str, Any]] = {}
    by_runtime_path: dict[str, str] = {}
    unresolved: list[dict[str, str]] = []
    resolved_by: dict[str, int] = {"exact": 0, "trailing_underscore": 0,
                                    "ui_art_to_art": 0, "inventory_fragment": 0}

    textures = bundle.get("assets", {}).get("textures", {})
    for runtime_path, v in sorted(textures.items()):
        rt = normalize_tex_path(runtime_path)
        name = str(v.get("name") or "")
        key = name.lower()
        pack_path = ""
        how = ""
        direct = resolve_pack_path(rt, pack_entries)
        if direct:
            pack_path = direct
            if direct == rt:
                how = "exact"
            elif direct == rt + "_":
                how = "trailing_underscore"
            else:
                how = "ui_art_to_art"
        inv = inv_by_name.get(key) or inv_by_asset.get(rt)
        ue_asset = str(inv.get("asset_path")) if inv else ""
        if not pack_path and inv:
            asset_l = ue_asset.lower()
            for cand_asset in (asset_l, "/" + asset_l[len("/game/"):] if asset_l.startswith("/game/") else ""):
                if cand_asset and cand_asset in frag_by_asset:
                    p = frag_by_asset[cand_asset]
                    if p in pack_entries:
                        pack_path = p
                        how = "inventory_fragment"
                        break
        if not pack_path:
            unresolved.append({"name": name, "runtime_path": rt,
                               "ue_path": ue_asset or "",
                               "reason": "no matching texture entry in bundle packs"})
            continue
        pe = pack_entries[pack_path]
        rec = {
            "name": name,
            "ue_path": ue_asset,
            "runtime_path": rt,
            "pack": pe.get("pack", ""),
            "pack_path": pack_path,
            "format": pe.get("format", ""),
            "width": pe.get("width") or int(v.get("width") or 0),
            "height": pe.get("height") or int(v.get("height") or 0),
            "storage": pe.get("storage", "pack"),
            "codec": pe.get("codec", "none"),
            "stored_size": pe.get("stored_size", 0),
            "raw_size": pe.get("raw_size", 0),
            "sha256": pe.get("sha256", ""),
            "resolved_by": how,
        }
        # merge runtime dimensions if the manifest lacked meta (pack fallback)
        if not rec["width"] and v.get("width"):
            rec["width"] = int(v["width"])
        if not rec["height"] and v.get("height"):
            rec["height"] = int(v["height"])
        entries[key] = rec
        by_runtime_path[rt] = key
        resolved_by[how] = resolved_by.get(how, 0) + 1

    # Extra aliases: inventory records whose fragment maps to a pack entry even
    # when the layout bundle did not list them (e.g. heading frames used from
    # runtime code), plus pack entries for direct runtime-path lookups.
    for asset_l, pack_path in sorted(frag_by_asset.items()):
        rec = inv_by_asset.get(asset_l)
        if not rec:
            continue
        name = str(rec.get("export_name") or "")
        if not name:
            continue
        key = name.lower()
        if key in entries or pack_path not in pack_entries:
            continue
        pe = pack_entries[pack_path]
        entries[key] = {
            "name": name,
            "ue_path": str(rec.get("asset_path") or ""),
            "runtime_path": "",
            "pack": pe.get("pack", ""),
            "pack_path": pack_path,
            "format": pe.get("format", ""),
            "width": pe.get("width") or int(rec.get("width") or 0),
            "height": pe.get("height") or int(rec.get("height") or 0),
            "storage": pe.get("storage", "pack"),
            "codec": pe.get("codec", "none"),
            "stored_size": pe.get("stored_size", 0),
            "raw_size": pe.get("raw_size", 0),
            "sha256": pe.get("sha256", ""),
            "resolved_by": "inventory_fragment_extra",
        }

    out_doc = {
        "schema": SCHEMA,
        "generator": TOOL_ID,
        "sources": {
            "ui_layouts_bundle": "analysis/ui/runtime/ui_layouts_bundle.json",
            "texture_inventory": "analysis/textures/texture_inventory.json",
            "texture_fragment": "analysis/textures/texture_fragment.json",
            "bundle_manifest": manifest_ref,
        },
        "summary": {
            "layout_textures": len(textures),
            "resolved": len(textures) - len(unresolved),
            "unresolved": len(unresolved),
            "entries": len(entries),
            "resolved_by": dict(sorted(resolved_by.items())),
        },
        "entries": dict(sorted(entries.items())),
        "by_runtime_path": dict(sorted(by_runtime_path.items())),
        "unresolved": unresolved,
    }
    out_path = pathlib.Path(args.out)
    if not out_path.is_absolute():
        out_path = repo / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(out_doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
           + "\n").encode("utf-8")
    out_path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    summary = {
        "ok": True,
        "schema": SCHEMA,
        "out": str(out_path),
        "bytes": len(raw),
        "sha256": digest,
        "summary": out_doc["summary"],
    }
    if args.json:
        print(json.dumps(summary, sort_keys=True))
    else:
        print(f"wrote {out_path} ({len(raw)} bytes, sha256={digest})")
        print(json.dumps(out_doc["summary"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
