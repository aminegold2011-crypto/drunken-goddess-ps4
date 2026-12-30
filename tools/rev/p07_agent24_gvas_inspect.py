#!/usr/bin/env python3
"""p07 helper (agent-24): deterministic UE 5.8 GVAS reader for Bacchus saves.

The layout implemented here was derived empirically from the four saves written
by the shipping build during the live WARP capture on 2026-12-30
(``C:\\dgps4-a24\\work\\p07rt\\evidence``; raw ``.sav`` files are never committed):

* File starts with ``GVAS`` + uint32 GVAS file version (3 in the observed files).
* A variable-size engine-version / custom-version header precedes the save-game
  class ``FString`` (``/Script/Bacchus.BCS_SaveGame`` or
  ``/Script/Bacchus.BCS_SystemSaveGame``).  The class string is preceded by its
  length prefix; exactly one zero byte follows the class string.
* The body is a UE5.8 *unversioned tagged property list*.  Each tag is::

      FString  name
      TypeTree type          (FString type_name, int32 child_count, child*)
      int32    payload_size
      uint8    flags         (BoolProperty: bit 0x10 = true, payload_size == 0;
                              StructProperty DateTime: flags == 0x08)
      uint8    payload[payload_size]

  TypeTree children observed:
    - ArrayProperty: 1 child (the element type tree, recursively)
    - MapProperty:   2 children (key type tree, value type tree)
    - StructProperty: 2 children (struct name, package path e.g. /Script/Bacchus)

  Payload encodings observed:
    - IntProperty / UInt32Property / Int64Property / FloatProperty /
      DoubleProperty: little-endian scalar.
    - BoolProperty: no payload; value is ``bool(flags & 0x10)``.
    - StrProperty / NameProperty: one FString.
    - ArrayProperty over IntProperty: int32 count + count*int32.
    - ArrayProperty over NameProperty: int32 count + count FStrings.
    - ArrayProperty over StructProperty: int32 count + count tagged property
      lists (each terminated by FString "None", with no extra trailing bytes).
    - MapProperty over IntProperty->IntProperty: uint32 zero + uint32 count +
      count*(int32 key, int32 value).
    - StructProperty DateTime: 8-byte .NET ticks (100 ns since 0001-01-01 UTC).
    - Any other StructProperty: nested tagged property list inside the payload
      (its final FString "None" is the last bytes of the payload).

* The top-level property list is terminated by FString "None" followed by a
  uint32 zero footer.

No clean-room game logic is implemented here: this module only decodes the
binary save container so tests can prove the live saves agree with the UI.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p07_agent24.gvas_parsed/1"

_INT32 = struct.Struct("<i")
_UINT32 = struct.Struct("<I")
_INT64 = struct.Struct("<q")
_SCALARS = {
    "IntProperty": (struct.Struct("<i"), 4),
    "UInt32Property": (struct.Struct("<I"), 4),
    "Int64Property": (struct.Struct("<q"), 8),
    "FloatProperty": (struct.Struct("<f"), 4),
    "DoubleProperty": (struct.Struct("<d"), 8),
}
_SCALAR_ARRAYS = {
    "IntProperty": (struct.Struct("<i"), 4),
    "UInt32Property": (struct.Struct("<I"), 4),
    "Int64Property": (struct.Struct("<q"), 8),
    "FloatProperty": (struct.Struct("<f"), 4),
    "DoubleProperty": (struct.Struct("<d"), 8),
}
_EPOCH_0001 = _dt.datetime(1, 1, 1, tzinfo=_dt.timezone.utc)
_MAX_NESTING = 32


class GvasError(ValueError):
    """Raised when a byte stream does not match the observed GVAS layout."""


def _need(data: bytes, off: int, size: int, limit: int, what: str) -> None:
    if size < 0 or off < 0 or off + size > limit:
        raise GvasError(
            "truncated %s at 0x%x (need %d bytes, limit 0x%x)" % (what, off, size, limit)
        )


def read_fstring(data: bytes, off: int, limit: int) -> tuple[str, int]:
    _need(data, off, 4, limit, "FString length")
    n = _INT32.unpack_from(data, off)[0]
    off += 4
    if n == 0:
        return "", off
    if n > 0:
        _need(data, off, n, limit, "FString body")
        raw = data[off : off + n]
        if b"\x00" not in raw:
            raise GvasError("FString at 0x%x has no NUL terminator" % off)
        text = raw.split(b"\x00", 1)[0].decode("utf-8", "replace")
        return text, off + n
    count = -n
    _need(data, off, count * 2, limit, "UTF-16 FString body")
    raw = data[off : off + count * 2]
    if raw[-2:] != b"\x00\x00":
        raise GvasError("UTF-16 FString at 0x%x has no NUL terminator" % off)
    text = raw[:-2].decode("utf-16-le", "replace")
    return text, off + count * 2


def read_type_tree(data: bytes, off: int, limit: int, depth: int = 0) -> tuple[dict, int]:
    if depth > _MAX_NESTING:
        raise GvasError("type tree nesting exceeds %d" % _MAX_NESTING)
    type_name, off = read_fstring(data, off, limit)
    _need(data, off, 4, limit, "type-tree child count")
    child_count = _INT32.unpack_from(data, off)[0]
    off += 4
    if child_count < 0 or child_count > 8:
        raise GvasError("implausible type-tree child count %d for %r" % (child_count, type_name))
    children = []
    for _ in range(child_count):
        child, off = read_type_tree(data, off, limit, depth + 1)
        children.append(child)
    return {"type": type_name, "children": children}, off


def _parse_map_payload(key_type: str, value_type: str, payload: bytes, path: str) -> dict:
    if len(payload) < 8:
        raise GvasError("%s: MapProperty payload shorter than 8 bytes" % path)
    zero = _UINT32.unpack_from(payload, 0)[0]
    count = _UINT32.unpack_from(payload, 4)[0]
    if zero != 0:
        raise GvasError("%s: MapProperty leading uint32 is 0x%x (expected 0)" % (path, zero))
    if key_type != "IntProperty" or value_type != "IntProperty":
        raise GvasError(
            "%s: unsupported MapProperty %s -> %s" % (path, key_type, value_type)
        )
    if len(payload) != 8 + count * 8:
        raise GvasError(
            "%s: MapProperty payload size %d != 8 + %d*8" % (path, len(payload), count)
        )
    out: dict[str, int] = {}
    off = 8
    for _ in range(count):
        key, value = struct.unpack_from("<ii", payload, off)
        off += 8
        out[str(key)] = value
    return out


def _parse_array_payload(inner: dict, payload: bytes, path: str, depth: int) -> list:
    if len(payload) < 4:
        raise GvasError("%s: ArrayProperty payload shorter than 4 bytes" % path)
    count = _INT32.unpack_from(payload, 0)[0]
    if count < 0:
        raise GvasError("%s: negative ArrayProperty count %d" % (path, count))
    inner_type = inner["type"]
    off = 4
    if inner_type in _SCALAR_ARRAYS:
        scalar, size = _SCALAR_ARRAYS[inner_type]
        if len(payload) != 4 + count * size:
            raise GvasError(
                "%s: ArrayProperty<%s> payload size %d != 4 + %d*%d"
                % (path, inner_type, len(payload), count, size)
            )
        out = []
        for _ in range(count):
            out.append(scalar.unpack_from(payload, off)[0])
            off += size
        return out
    if inner_type in ("NameProperty", "StrProperty"):
        out = []
        for _ in range(count):
            text, off = read_fstring(payload, off, len(payload))
            out.append(text)
        if off != len(payload):
            raise GvasError("%s: trailing bytes in %s array" % (path, inner_type))
        return out
    if inner_type == "StructProperty":
        out = []
        for idx in range(count):
            props, order, off, footer = _parse_property_list(
                payload, off, len(payload), top_level=False, depth=depth + 1,
                path="%s[%d]" % (path, idx),
            )
            if footer is not None:
                raise GvasError("%s[%d]: unexpected footer in array element" % (path, idx))
            out.append(props)
        if off != len(payload):
            raise GvasError(
                "%s: ArrayProperty<StructProperty> has %d trailing bytes"
                % (path, len(payload) - off)
            )
        return out
    raise GvasError("%s: unsupported ArrayProperty inner type %r" % (path, inner_type))


def _decode_struct(
    tree: dict, payload: bytes, depth: int, path: str
) -> dict:
    children = tree["children"]
    if not children:
        raise GvasError("%s: StructProperty type tree has no struct-name child" % path)
    struct_name = children[0]["type"]
    package = children[1]["type"] if len(children) > 1 else None
    if struct_name == "DateTime":
        if len(payload) != 8:
            raise GvasError("%s: DateTime payload size %d != 8" % (path, len(payload)))
        ticks = _INT64.unpack_from(payload, 0)[0]
        utc = _EPOCH_0001 + _dt.timedelta(microseconds=ticks // 10)
        return {
            "ticks": ticks,
            "utc": utc.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        }
    sub, _order, off, footer = _parse_property_list(
        payload, 0, len(payload), top_level=False, depth=depth + 1, path=path
    )
    if footer is not None or off != len(payload):
        raise GvasError(
            "%s: struct %s payload consumed %d of %d bytes"
            % (path, struct_name, off, len(payload))
        )
    return sub


def _parse_property_list(
    data: bytes,
    off: int,
    limit: int,
    *,
    top_level: bool,
    depth: int,
    path: str,
) -> tuple[dict, list[str], int, bytes | None]:
    if depth > _MAX_NESTING:
        raise GvasError("%s: property nesting exceeds %d" % (path, _MAX_NESTING))
    props: dict = {}
    order: list[str] = []
    while True:
        name, off = read_fstring(data, off, limit)
        if name == "None":
            footer = None
            if top_level:
                _need(data, off, 4, limit, "top-level footer")
                footer = data[off : off + 4]
                off += 4
            return props, order, off, footer
        if name in props:
            raise GvasError("%s: duplicate property %r" % (path, name))
        tree, off = read_type_tree(data, off, limit)
        _need(data, off, 4, limit, "payload size for %r" % name)
        size = _INT32.unpack_from(data, off)[0]
        off += 4
        if size < 0:
            raise GvasError("%s.%s: negative payload size %d" % (path, name, size))
        _need(data, off, 1, limit, "flags for %r" % name)
        flags = data[off]
        off += 1
        _need(data, off, size, limit, "payload for %r" % name)
        payload = data[off : off + size]
        off += size
        type_name = tree["type"]
        prop_path = "%s.%s" % (path, name)
        if type_name == "BoolProperty":
            if size != 0:
                raise GvasError("%s: BoolProperty payload size %d != 0" % (prop_path, size))
            if flags & ~0x10:
                raise GvasError("%s: unexpected BoolProperty flags 0x%02x" % (prop_path, flags))
            value: object = bool(flags & 0x10)
        elif type_name in _SCALARS:
            scalar, width = _SCALARS[type_name]
            if size != width:
                raise GvasError(
                    "%s: %s payload size %d != %d" % (prop_path, type_name, size, width)
                )
            value = scalar.unpack_from(payload, 0)[0]
        elif type_name in ("StrProperty", "NameProperty"):
            text, used = read_fstring(payload, 0, len(payload))
            if used != len(payload):
                raise GvasError("%s: trailing bytes in %s payload" % (prop_path, type_name))
            value = text
        elif type_name == "ArrayProperty":
            if len(tree["children"]) != 1:
                raise GvasError("%s: ArrayProperty must have exactly 1 type child" % prop_path)
            value = _parse_array_payload(
                tree["children"][0], payload, prop_path, depth
            )
        elif type_name == "MapProperty":
            if len(tree["children"]) != 2:
                raise GvasError("%s: MapProperty must have exactly 2 type children" % prop_path)
            value = _parse_map_payload(
                tree["children"][0]["type"],
                tree["children"][1]["type"],
                payload,
                prop_path,
            )
        elif type_name == "StructProperty":
            value = _decode_struct(tree, payload, depth, prop_path)
        else:
            raise GvasError("%s: unsupported property type %r" % (prop_path, type_name))
        props[name] = value
        order.append(name)


def parse_gvas(data: bytes, *, sha256: str | None = None) -> dict:
    """Decode one GVAS save file into a JSON-serialisable dict."""
    if len(data) < 16 or data[:4] != b"GVAS":
        raise GvasError("missing GVAS magic")
    gvas_file_version = _UINT32.unpack_from(data, 4)[0]
    marker = data.find(b"/Script/")
    if marker < 0:
        raise GvasError("no /Script/ class name found")
    class_off = -1
    for back in range(4, 10):
        cand = marker - back
        if cand < 8:
            continue
        n = _INT32.unpack_from(data, cand)[0]
        if 4 < n < 200 and marker + n <= len(data) and data[marker + n - 1] == 0:
            text = data[marker : marker + n - 1].decode("utf-8", "replace")
            if text.startswith("/Script/") and "Save" in text:
                class_off = cand
                break
    if class_off < 0:
        raise GvasError("cannot locate length-prefixed save class FString before /Script/")
    save_class, off = read_fstring(data, class_off, len(data))
    if off >= len(data):
        raise GvasError("truncated after save class")
    post_class_byte = data[off]
    if post_class_byte != 0:
        raise GvasError("post-class byte is 0x%02x (expected 0)" % post_class_byte)
    off += 1
    props, order, off, footer = _parse_property_list(
        data, off, len(data), top_level=True, depth=0, path="$"
    )
    if footer != b"\x00\x00\x00\x00":
        raise GvasError("top-level footer is %r (expected 4 zero bytes)" % (footer,))
    if off != len(data):
        raise GvasError("trailing bytes after footer: %d" % (len(data) - off))
    if sha256 is None:
        sha256 = hashlib.sha256(data).hexdigest()
    return {
        "sha256": sha256,
        "bytes": len(data),
        "gvas_file_version": gvas_file_version,
        "header_bytes": class_off,
        "header_sha256": hashlib.sha256(data[:class_off]).hexdigest(),
        "save_class": save_class,
        "class_offset": class_off,
        "post_class_byte": post_class_byte,
        "property_order": order,
        "properties": props,
        "footer_hex": footer.hex(),
    }


def inspect_sav_dir(sav_dir: Path) -> dict:
    files = sorted(p for p in sav_dir.glob("*.sav") if p.is_file())
    if not files:
        raise GvasError("no .sav files under %s" % sav_dir)
    out = {}
    for path in files:
        data = path.read_bytes()
        out[path.name] = parse_gvas(data)
    return {"schema": SCHEMA, "files": out}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sav-dir", type=Path, help="directory containing raw .sav files")
    ap.add_argument("--sav", type=Path, action="append", default=[], help="individual .sav file")
    ap.add_argument("--out", type=Path, help="write JSON here instead of stdout")
    ap.add_argument("--pretty", action="store_true", help="indent JSON")
    args = ap.parse_args(argv)
    if args.sav_dir:
        doc = inspect_sav_dir(args.sav_dir)
    elif args.sav:
        doc = {"schema": SCHEMA, "files": {}}
        for path in sorted(args.sav):
            doc["files"][path.name] = parse_gvas(path.read_bytes())
    else:
        ap.error("provide --sav-dir or at least one --sav")
    text = json.dumps(doc, indent=2 if args.pretty else None, ensure_ascii=True)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
