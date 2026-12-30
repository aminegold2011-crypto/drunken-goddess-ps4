#!/usr/bin/env python3
"""Clean-room EventScript command payload decoder (task r02).

Decodes the unversioned UE5 property streams captured by b04 in
``analysis/gameplay/event_scripts.json`` using only the derived schema
metadata in ``analysis/gameplay/event_command_schema.json`` (class/struct/enum
layouts + package import names).  No CUE4Parse or game binaries are required at
runtime, and no raw game bytes are embedded in this script.

Usage:
    python tools/gameplay/event_script_decoder.py \
        --inventory analysis/gameplay/event_scripts.json \
        --schema analysis/gameplay/event_command_schema.json \
        --out <decoded.json>

Optional verification against a companion schema-dump oracle:
    --verify-dump <event_dump_full.json>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from collections import Counter, OrderedDict
from typing import Any, Dict, List, Optional, Tuple

DECODER_VERSION = "dgps4.event_script_decoded/1"

# Native UE5 struct names handled without a nested FUnversionedHeader.
NATIVE_STRUCTS = {
    "Vector",
    "Vector2D",
    "Rotator",
    "Color",
    "LinearColor",
    "Guid",
    "GUID",
    "SoftObjectPath",
    "SoftClassPath",
}

# FTextHistoryType enum (sbyte wire values).
TEXT_HISTORY_NAMES = {
    -1: "None",
    0: "Base",
    1: "NamedFormat",
    2: "OrderedFormat",
    3: "ArgumentFormat",
    4: "AsNumber",
    5: "AsPercent",
    6: "AsCurrency",
    7: "AsDate",
    8: "AsTime",
    9: "AsDateTime",
    10: "Transform",
    11: "StringTableEntry",
    12: "TextGenerator",
}


class DecodeError(Exception):
    """Raised when a payload cannot be decoded with the derived schema."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def f32_from_double(v: float) -> float:
    """Mirror CUE4Parse ReadFReal(): read double, narrow to float32."""
    return struct.unpack("<f", struct.pack("<f", v))[0]


def f32(v: float) -> float:
    return struct.unpack("<f", struct.pack("<f", v))[0]


class Reader:
    __slots__ = ("buf", "pos", "names", "context")

    def __init__(self, buf: bytes, names: List[str], context: str = ""):
        self.buf = buf
        self.pos = 0
        self.names = names
        self.context = context

    @property
    def remaining(self) -> int:
        return len(self.buf) - self.pos

    def _need(self, n: int) -> None:
        if n < 0 or self.pos + n > len(self.buf):
            raise DecodeError(
                f"{self.context}: need {n} bytes at offset {self.pos}, only {self.remaining} left"
            )

    def read_bytes(self, n: int) -> bytes:
        self._need(n)
        out = self.buf[self.pos : self.pos + n]
        self.pos += n
        return out

    def u8(self) -> int:
        self._need(1)
        v = self.buf[self.pos]
        self.pos += 1
        return v

    def i8(self) -> int:
        self._need(1)
        v = struct.unpack_from("<b", self.buf, self.pos)[0]
        self.pos += 1
        return v

    def u16(self) -> int:
        self._need(2)
        v = struct.unpack_from("<H", self.buf, self.pos)[0]
        self.pos += 2
        return v

    def i32(self) -> int:
        self._need(4)
        v = struct.unpack_from("<i", self.buf, self.pos)[0]
        self.pos += 4
        return v

    def u32(self) -> int:
        self._need(4)
        v = struct.unpack_from("<I", self.buf, self.pos)[0]
        self.pos += 4
        return v

    def u64(self) -> int:
        self._need(8)
        v = struct.unpack_from("<Q", self.buf, self.pos)[0]
        self.pos += 8
        return v

    def f32(self) -> float:
        self._need(4)
        v = struct.unpack_from("<f", self.buf, self.pos)[0]
        self.pos += 4
        return v

    def f64(self) -> float:
        self._need(8)
        v = struct.unpack_from("<d", self.buf, self.pos)[0]
        self.pos += 8
        return v

    def fname(self) -> str:
        index = self.i32()
        number = self.i32()
        if index < 0 or index >= len(self.names):
            raise DecodeError(
                f"{self.context}: FName index {index} out of range (name map {len(self.names)})"
            )
        base = self.names[index]
        if number != 0:
            return f"{base}_{number - 1}"
        return base

    def fstring(self) -> str:
        n = self.i32()
        if n == 0:
            return ""
        if n > 0:
            raw = self.read_bytes(n)
            if raw.endswith(b"\x00"):
                raw = raw[:-1]
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError:
                return raw.decode("latin-1")
        # Negative length: UTF-16LE code units including terminator.
        raw = self.read_bytes((-n) * 2)
        if raw.endswith(b"\x00\x00"):
            raw = raw[:-2]
        return raw.decode("utf-16-le", errors="replace")


# ---------------------------------------------------------------------------
# FUnversionedHeader
# ---------------------------------------------------------------------------


def read_unversioned_entries(r: Reader) -> List[Tuple[int, bool]]:
    """Parse FUnversionedHeader and return [(schema_index, is_nonzero)]."""
    frags: List[Tuple[int, bool, bool, int]] = []
    zero_bits = 0
    plain_values = 0
    while True:
        packed = r.u16()
        skip = packed & 0x7F
        has_zeros = bool(packed & 0x80)
        is_last = bool(packed & 0x100)
        value_num = (packed >> 9) & 0x7F
        frags.append((skip, has_zeros, is_last, value_num))
        if has_zeros:
            zero_bits += value_num
        else:
            plain_values += value_num
        if is_last:
            break
        if len(frags) > 4096:
            raise DecodeError(f"{r.context}: runaway fragment chain")

    zero_mask = 0
    if zero_bits > 0:
        if zero_bits <= 8:
            nbytes = 1
        elif zero_bits <= 16:
            nbytes = 2
        else:
            nbytes = ((zero_bits + 31) // 32) * 4
        zero_mask = int.from_bytes(r.read_bytes(nbytes), "little")

    has_values = zero_bits > 0 or plain_values != 0
    if not has_values:
        return []

    entries: List[Tuple[int, bool]] = []
    schema_idx = 0
    zero_idx = 0
    for skip, has_zeros, _is_last, value_num in frags:
        schema_idx += skip
        for _ in range(value_num):
            if has_zeros:
                is_nonzero = ((zero_mask >> zero_idx) & 1) == 0
                zero_idx += 1
            else:
                is_nonzero = True
            entries.append((schema_idx, is_nonzero))
            schema_idx += 1
    return entries


# ---------------------------------------------------------------------------
# Schema-driven decoder
# ---------------------------------------------------------------------------


class AssetContext:
    def __init__(self, asset_path: str, names: List[str], exports: List[dict], imports: List[dict]):
        self.asset_path = asset_path
        self.names = names
        self.exports = exports
        self.exports_by_index = {e["export_index"]: e for e in exports}
        self.imports = imports or []
        self.stats: Counter = Counter()

    def export_name(self, idx: int) -> str:
        e = self.exports_by_index.get(idx)
        if e is None:
            raise DecodeError(f"{self.asset_path}: export index {idx} not in export map")
        return e["name"]

    def import_entry(self, idx: int) -> Optional[dict]:
        imp = -idx - 1
        if 0 <= imp < len(self.imports):
            return self.imports[imp]
        return None

    def resolve_package_index(self, idx: int) -> Tuple[str, str]:
        """Return (name, kind) matching CUE4Parse ResolvedObject.Name / fallbacks."""
        if idx == 0:
            return "0", "null"
        if idx > 0:
            return self.export_name(idx - 1), "export"
        imp = self.import_entry(idx)
        if imp is None:
            return "None", "import"
        name = imp.get("name", "")
        return name if name else "", "import"


class ScriptDecoder:
    def __init__(self, schema: dict):
        self.schema = schema
        self.classes: Dict[str, dict] = schema["classes"]
        self.structs: Dict[str, dict] = schema["structs"]
        self.enums: Dict[str, dict] = schema["enums"]
        self.enum_zero: Dict[str, str] = {}
        self.enum_by_value: Dict[str, Dict[int, str]] = {}
        for en, ent in self.enums.items():
            entries = ent.get("entries", [])
            by_val = {int(e["value"]): e["name"] for e in entries}
            self.enum_by_value[en] = by_val
            if 0 in by_val:
                self.enum_zero[en] = f"{en}::{by_val[0]}"
            else:
                self.enum_zero[en] = f"{en}::0"
        self.asset_imports: Dict[str, List[dict]] = schema.get("asset_imports", {})
        self.stats: Counter = Counter()

    # -- zero defaults -------------------------------------------------------
    def zero_value(self, t: dict, ctx: AssetContext) -> Any:
        kind = t["kind"]
        if kind == "BoolProperty":
            return bool(t.get("default_bool", False))
        if kind == "FloatProperty":
            return 0.0
        if kind in ("IntProperty", "Int16Property", "Int8Property", "Int64Property",
                    "UInt16Property", "UInt32Property", "UInt64Property", "ByteProperty"):
            return 0
        if kind == "NameProperty":
            return "None"
        if kind in ("StrProperty", "Utf8StrProperty", "AnsiStrProperty"):
            return ""
        if kind == "TextProperty":
            return {"flags": 0, "history_type": "None", "text": ""}
        if kind == "EnumProperty":
            return self.enum_zero.get(t.get("enum", ""), f"{t.get('enum', '')}::0")
        if kind in ("ObjectProperty", "ClassProperty", "WeakObjectProperty"):
            return {"package_index": 0, "name": "0"}
        if kind == "ArrayProperty":
            return []
        if kind == "StructProperty":
            sn = t.get("struct", "")
            if sn == "Vector":
                return {"x": 0.0, "y": 0.0, "z": 0.0}
            if sn == "Vector2D":
                return {"x": 0.0, "y": 0.0}
            if sn == "Rotator":
                return {"pitch": 0.0, "yaw": 0.0, "roll": 0.0}
            if sn == "Color":
                return {"r": 0, "g": 0, "b": 0, "a": 0}
            if sn == "LinearColor":
                return {"r": 0.0, "g": 0.0, "b": 0.0, "a": 0.0}
            if sn in ("Guid", "GUID"):
                return "00000000000000000000000000000000"
            if sn in ("SoftObjectPath", "SoftClassPath"):
                return ""
            # Custom mapped structs / GameplayTag: FStructFallback() => empty.
            return {}
        raise DecodeError(f"no zero default for type {t}")

    # -- property bags -------------------------------------------------------
    def decode_property_bag(self, r: Reader, props_schema: List[dict], ctx: AssetContext,
                            dict_output: bool = False) -> Any:
        entries = read_unversioned_entries(r)
        out_list: List[dict] = []
        out_dict: "OrderedDict[str, Any]" = OrderedDict()
        for idx, is_nonzero in entries:
            if idx < 0 or idx >= len(props_schema):
                raise DecodeError(
                    f"{r.context}: schema property index {idx} out of range (0..{len(props_schema)-1})"
                )
            p = props_schema[idx]
            t = p["type"]
            if is_nonzero:
                val = self.decode_value(r, t, ctx, "normal")
                ctx.stats["values_nonzero"] += 1
            else:
                # CUE4Parse quirk: StructProperty("InstancedStruct") ignores
                # ReadType.ZERO and still consumes an instanced struct from the
                # archive; mirror that if it ever occurs.
                if t["kind"] == "StructProperty" and t.get("struct") == "InstancedStruct":
                    val = self.decode_value(r, t, ctx, "normal")
                    ctx.stats["zero_instanced_reads"] += 1
                else:
                    val = self.zero_value(t, ctx)
                    ctx.stats["values_zero"] += 1
            if dict_output:
                out_dict[p["name"]] = val
            else:
                out_list.append({"name": p["name"], "type": t["kind"], "value": val})
        return out_dict if dict_output else out_list

    def decode_struct_fallback(self, r: Reader, struct_name: str, ctx: AssetContext) -> dict:
        st = self.structs.get(struct_name)
        if st is None:
            raise DecodeError(
                f"{r.context}: struct '{struct_name}' absent from derived struct schema"
            )
        ctx.stats[f"struct_fallback:{struct_name}"] += 1
        return self.decode_property_bag(r, st["properties"], ctx, dict_output=True)

    # -- values --------------------------------------------------------------
    def decode_value(self, r: Reader, t: dict, ctx: AssetContext, mode: str) -> Any:
        kind = t["kind"]
        if kind == "BoolProperty":
            b = r.u8()
            if b == 0:
                return False
            if b == 1:
                return True
            raise DecodeError(f"{r.context}: invalid unversioned bool byte {b}")
        if kind == "ByteProperty":
            return r.u8()
        if kind == "IntProperty":
            return r.i32()
        if kind == "FloatProperty":
            return r.f32()
        if kind == "UInt64Property":
            return r.u64()
        if kind == "NameProperty":
            return r.fname()
        if kind in ("StrProperty", "Utf8StrProperty", "AnsiStrProperty"):
            return r.fstring()
        if kind == "TextProperty":
            return self.decode_ftext(r, ctx)
        if kind == "EnumProperty":
            enum_name = t.get("enum", "")
            if mode == "array":
                # CUE4Parse EnumProperty falls through to Ar.ReadFName() for
                # array elements (ReadType.ARRAY); cooked names carry the full
                # "Enum::Value" string.
                return r.fname()
            inner = t.get("inner")
            if inner is None:
                idx = r.u8()
            else:
                idx = int(self.decode_value(r, inner, ctx, "normal"))
            by_val = self.enum_by_value.get(enum_name, {})
            if idx in by_val:
                return f"{enum_name}::{by_val[idx]}"
            return f"{enum_name}::{idx}"
        if kind in ("ObjectProperty", "ClassProperty", "WeakObjectProperty"):
            pkg_idx = r.i32()
            name, _kind = ctx.resolve_package_index(pkg_idx)
            return {"package_index": pkg_idx, "name": name}
        if kind == "ArrayProperty":
            count = r.i32()
            if count < 0 or count > r.remaining:
                raise DecodeError(
                    f"{r.context}: invalid array count {count} (remaining {r.remaining})"
                )
            inner = t["inner"]
            arr = []
            for _ in range(count):
                arr.append(self.decode_value(r, inner, ctx, "array"))
            return arr
        if kind == "StructProperty":
            return self.decode_struct(r, t, ctx, mode)
        raise DecodeError(f"{r.context}: unsupported property kind '{kind}'")

    def decode_ftext(self, r: Reader, ctx: AssetContext) -> dict:
        flags = r.u32()
        hist = r.i8()
        hist_name = TEXT_HISTORY_NAMES.get(hist, f"Unknown({hist})")
        ctx.stats[f"text_history:{hist_name}"] += 1
        if hist_name == "StringTableEntry":
            table_id = r.fname()
            key = r.fstring()
            return {
                "flags": flags,
                "history_type": "StringTableEntry",
                "table_id": table_id,
                "key": key,
                "source_string": "",
                "localized_string": "",
            }
        if hist_name == "Base":
            namespace = r.fstring()
            key = r.fstring()
            source_string = r.fstring()
            # Cooked UE5.8 exports omit editor-only DevNotes: the bytes that
            # follow are the standard 4-byte zero export terminator (verified
            # against all 1,108 FText values in the 126 scripts).
            return {
                "flags": flags,
                "history_type": "Base",
                "namespace": namespace,
                "key": key,
                "source_string": source_string,
                "localized_string": source_string,
            }
        if hist_name == "None":
            # FTextHistory.None: bool has_culture_invariant_string + optional FString.
            has_culture = r.u8()
            if has_culture not in (0, 1):
                raise DecodeError(f"{r.context}: invalid FText None bool byte {has_culture}")
            text = r.fstring() if has_culture else ""
            return {"flags": flags, "history_type": "None", "text": text}
        raise DecodeError(
            f"{r.context}: unsupported FText history type {hist} ({hist_name}); "
            "extend decode_ftext with the CUE4Parse layout if new histories appear"
        )

    def decode_soft_object_path(self, r: Reader) -> str:
        # UE5.8 FSOFTOBJECTPATH_REMOVE_ASSET_PATH_FNAMES layout:
        #   FTopLevelAssetPath { FName PackageName; FName AssetName; } + FString SubPath.
        package_name = r.fname()
        asset_name = r.fname()
        sub_path = r.fstring()
        if package_name == "None" and asset_name == "None":
            top = ""
        elif package_name == "None":
            top = ""
        else:
            top = package_name
            if asset_name != "None":
                top = f"{top}.{asset_name}"
        if sub_path:
            return f"{top}:{sub_path}"
        return top

    def decode_guid(self, r: Reader) -> str:
        a = r.u32()
        b = r.u32()
        c = r.u32()
        d = r.u32()
        return f"{a:08X}{b:08X}{c:08X}{d:08X}"

    def decode_struct(self, r: Reader, t: dict, ctx: AssetContext, mode: str) -> Any:
        sn = t.get("struct", "")
        if sn == "Vector":
            x = f32_from_double(r.f64())
            y = f32_from_double(r.f64())
            z = f32_from_double(r.f64())
            return {"x": x, "y": y, "z": z}
        if sn == "Vector2D":
            x = f32_from_double(r.f64())
            y = f32_from_double(r.f64())
            return {"x": x, "y": y}
        if sn == "Rotator":
            pitch = f32_from_double(r.f64())
            yaw = f32_from_double(r.f64())
            roll = f32_from_double(r.f64())
            return {"pitch": pitch, "yaw": yaw, "roll": roll}
        if sn == "Color":
            b = r.u8()
            g = r.u8()
            red = r.u8()
            a = r.u8()
            return {"r": red, "g": g, "b": b, "a": a}
        if sn == "LinearColor":
            red = r.f32()
            g = r.f32()
            b = r.f32()
            a = r.f32()
            return {"r": red, "g": g, "b": b, "a": a}
        if sn in ("Guid", "GUID"):
            return self.decode_guid(r)
        if sn in ("SoftObjectPath", "SoftClassPath"):
            return self.decode_soft_object_path(r)
        if sn == "InstancedStruct":
            return self.decode_instanced_struct(r, ctx)
        if sn == "TopLevelAssetPath":
            # Not in CUE4Parse FScriptStruct native switch: mapped struct
            # fallback with a nested FUnversionedHeader (PackageName/AssetName).
            return self.decode_struct_fallback(r, sn, ctx)
        if sn in self.structs:
            return self.decode_struct_fallback(r, sn, ctx)
        raise DecodeError(f"{r.context}: unsupported struct type '{sn}'")

    def decode_instanced_struct(self, r: Reader, ctx: AssetContext) -> dict:
        type_index = r.i32()
        size = r.i32()
        if size < 0:
            raise DecodeError(f"{r.context}: negative instanced struct size {size}")
        start = r.pos
        end = start + size
        if end > len(r.buf):
            raise DecodeError(
                f"{r.context}: instanced struct size {size} overruns buffer ({r.remaining} left)"
            )
        ctx.stats["instanced_structs"] += 1
        if type_index == 0:
            r.pos = end
            return {"instanced_struct": {}}
        type_name, _ = ctx.resolve_package_index(type_index)
        if not type_name:
            # Unresolved import: CUE4Parse logs warning and skips the payload.
            ctx.stats["instanced_unresolved_type"] += 1
            r.pos = end
            return {"instanced_struct": {}}
        ctx.stats[f"instanced_type:{type_name}"] += 1
        # Dispatch exactly like CUE4Parse FScriptStruct(Ar, type_name, null, NORMAL).
        if type_name in ("Vector", "Vector2D", "Rotator", "Color", "LinearColor",
                         "Guid", "GUID", "SoftObjectPath", "SoftClassPath"):
            value = self.decode_native_struct_no_header(r, type_name)
            result = {"instanced_struct": {"value": value}}
        elif type_name == "TopLevelAssetPath":
            value = self.decode_struct_fallback(r, type_name, ctx)
            result = {"instanced_struct": {"properties": value}}
        elif type_name in self.structs:
            value = self.decode_struct_fallback(r, type_name, ctx)
            result = {"instanced_struct": {"properties": value}}
        else:
            # FStructFallback in CUE4Parse would throw "Missing prop mappings";
            # record as unknown and skip declared size.
            ctx.stats[f"instanced_unknown_type:{type_name}"] += 1
            r.pos = end
            return {"instanced_struct": {}}
        if r.pos > end:
            raise DecodeError(
                f"{r.context}: instanced struct '{type_name}' overran declared size {size} "
                f"(consumed {r.pos - start})"
            )
        if r.pos < end:
            pad = r.buf[r.pos:end]
            ctx.stats["instanced_padding_bytes"] += end - r.pos
            if any(pad):
                raise DecodeError(
                    f"{r.context}: non-zero padding in instanced struct '{type_name}': {pad.hex()}"
                )
            r.pos = end
        return result

    def decode_native_struct_no_header(self, r: Reader, type_name: str) -> Any:
        if type_name == "Vector":
            x = f32_from_double(r.f64()); y = f32_from_double(r.f64()); z = f32_from_double(r.f64())
            return {"x": x, "y": y, "z": z}
        if type_name == "Vector2D":
            x = f32_from_double(r.f64()); y = f32_from_double(r.f64())
            return {"x": x, "y": y}
        if type_name == "Rotator":
            pitch = f32_from_double(r.f64()); yaw = f32_from_double(r.f64()); roll = f32_from_double(r.f64())
            return {"pitch": pitch, "yaw": yaw, "roll": roll}
        if type_name == "Color":
            b = r.u8(); g = r.u8(); red = r.u8(); a = r.u8()
            return {"r": red, "g": g, "b": b, "a": a}
        if type_name == "LinearColor":
            return {"r": r.f32(), "g": r.f32(), "b": r.f32(), "a": r.f32()}
        if type_name in ("Guid", "GUID"):
            return self.decode_guid(r)
        if type_name in ("SoftObjectPath", "SoftClassPath"):
            return self.decode_soft_object_path(r)
        raise DecodeError(f"unsupported native instanced struct '{type_name}'")

    # -- exports -------------------------------------------------------------
    def decode_export(self, payload: bytes, ctx: AssetContext, class_name: str,
                      position: str = "export") -> Tuple[List[dict], int, bytes]:
        cls = self.classes.get(class_name)
        if cls is None:
            raise DecodeError(
                f"{ctx.asset_path} {position}: class '{class_name}' not in derived schema"
            )
        r = Reader(payload, ctx.names, context=f"{ctx.asset_path}:{position}:{class_name}")
        props = self.decode_property_bag(r, cls["properties"], ctx, dict_output=False)
        trailing = payload[r.pos:]
        return props, r.pos, trailing


# ---------------------------------------------------------------------------
# Inventory decoding
# ---------------------------------------------------------------------------


def decode_inventory(inventory: dict, schema: dict, only_asset: Optional[str] = None,
                     progress=None) -> dict:
    decoder = ScriptDecoder(schema)
    stats: Counter = Counter()
    assets_out: List[dict] = []
    errors: List[dict] = []

    assets = [a for a in inventory.get("assets", []) if a.get("kind") == "event_script"]
    assets.sort(key=lambda a: a["asset_path"])

    export_total = 0
    prop_total = 0
    trailing_ok = 0
    trailing_bytes = 0

    for ai, asset in enumerate(assets):
        ap = asset["asset_path"]
        if only_asset and only_asset not in ap:
            continue
        script = asset["script"]
        names = asset["names"]
        exports = script["exports"]
        imports = decoder.asset_imports.get(ap, [])
        if len(imports) != len(asset.get("imports", [])):
            errors.append({
                "asset_path": ap,
                "error": f"schema asset_imports length {len(imports)} != inventory imports {len(asset.get('imports', []))}",
            })
            continue
        ctx = AssetContext(ap, names, exports, imports)
        ctx.stats = stats
        assets_out_exports: List[dict] = []
        root_idx = script["root_export_index"]
        root_hex = script.get("root_payload_hex", "")

        for e in exports:
            export_total += 1
            eidx = e["export_index"]
            payload_hex = e.get("payload_hex", "")
            if eidx == root_idx and root_hex and (not payload_hex or payload_hex == root_hex):
                payload_hex = root_hex
            try:
                payload = bytes.fromhex(payload_hex)
            except ValueError as ex:
                errors.append({"asset_path": ap, "export_index": eidx, "error": f"bad payload_hex: {ex}"})
                continue
            try:
                props, consumed, trailing = decoder.decode_export(payload, ctx, e["class_name"])
            except DecodeError as ex:
                errors.append({"asset_path": ap, "export_index": eidx, "class_name": e["class_name"], "error": str(ex)})
                continue
            if len(trailing) == 4 and trailing == b"\x00\x00\x00\x00":
                trailing_ok += 1
            else:
                errors.append({
                    "asset_path": ap,
                    "export_index": eidx,
                    "class_name": e["class_name"],
                    "error": f"unexpected trailing bytes after {consumed}/{len(payload)}: {trailing.hex()}",
                })
                continue
            trailing_bytes += len(trailing)
            prop_total += len(props)
            assets_out_exports.append({
                "export_index": eidx,
                "name": e["name"],
                "class_name": e["class_name"],
                "outer_export_index": e.get("outer_export_index"),
                "top_level_order": e.get("top_level_order"),
                "is_root": eidx == root_idx,
                "properties": props,
            })

        # Record top-level ordering + graph metadata from b04.
        assets_out.append({
            "asset_path": ap,
            "event_script_relative_path": asset.get("event_script_relative_path"),
            "event_script_directory": asset.get("event_script_directory"),
            "event_script_category": asset.get("event_script_category"),
            "root_export_index": root_idx,
            "execution_order_export_indices": script.get("execution_order_export_indices", []),
            "execution_order_names": script.get("execution_order_names", []),
            "exports": assets_out_exports,
        })
        if progress and (ai + 1) % 25 == 0:
            progress(ai + 1, len(assets))

    decoded_exports = sum(len(a["exports"]) for a in assets_out)
    counts = {
        "assets": len(assets_out),
        "exports_total": export_total,
        "exports_decoded": decoded_exports,
        "exports_failed": export_total - decoded_exports,
        "properties_decoded": prop_total,
        "trailing_4_zero_bytes_ok": trailing_ok,
        "trailing_bytes_stripped": trailing_bytes,
        "errors": len(errors),
    }
    return {
        "schema": DECODER_VERSION,
        "decoder": "tools/gameplay/event_script_decoder.py",
        "inventory_schema": inventory.get("schema"),
        "schema_ref": schema.get("schema"),
        "counts": counts,
        "stats": dict(sorted(stats.items())),
        "assets": assets_out,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# Oracle verification (optional; compares against event_dump_full.json)
# ---------------------------------------------------------------------------


def values_equal(a: Any, b: Any, path: str = "") -> Optional[str]:
    """Return None if equal, else a short difference description."""
    if isinstance(a, bool) or isinstance(b, bool):
        if isinstance(a, bool) and isinstance(b, bool) and a == b:
            return None
        return f"{path}: bool {a!r} != {b!r}"
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if a == b:
            return None
        if isinstance(a, float) or isinstance(b, float):
            if abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(a)), abs(float(b))):
                return None
        return f"{path}: number {a!r} != {b!r}"
    if isinstance(a, dict) and isinstance(b, dict):
        pass
    elif type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()) and set(a.keys()) != set(b.keys()):
            return f"{path}: keys {sorted(a.keys())} != {sorted(b.keys())}"
        for k in a:
            if k not in b:
                return f"{path}: missing key {k} in oracle"
            d = values_equal(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        for k in b:
            if k not in a:
                return f"{path}: extra oracle key {k}"
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: list len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = values_equal(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def verify_against_dump(decoded: dict, dump: dict) -> dict:
    dump_assets = {a["asset_path"]: a for a in dump.get("assets", [])}
    mismatches: List[dict] = []
    checked_exports = 0
    checked_props = 0
    for asset in decoded["assets"]:
        ap = asset["asset_path"]
        da = dump_assets.get(ap)
        if da is None:
            mismatches.append({"asset_path": ap, "error": "asset missing from oracle dump"})
            continue
        oracle_exports = {e["export_index"]: e for e in da["exports"]}
        for e in asset["exports"]:
            oe = oracle_exports.get(e["export_index"])
            if oe is None:
                mismatches.append({"asset_path": ap, "export_index": e["export_index"], "error": "missing oracle export"})
                continue
            checked_exports += 1
            if oe["name"] != e["name"] or oe["class_name"] != e["class_name"]:
                mismatches.append({
                    "asset_path": ap, "export_index": e["export_index"],
                    "error": f"identity mismatch: {e['name']}/{e['class_name']} vs {oe['name']}/{oe['class_name']}",
                })
                continue
            ours = e["properties"]
            theirs = oe["properties"]
            if len(ours) != len(theirs):
                mismatches.append({
                    "asset_path": ap, "export_index": e["export_index"], "class_name": e["class_name"],
                    "error": f"property count {len(ours)} != {len(theirs)}: "
                             f"{[p['name'] for p in ours]} vs {[p['name'] for p in theirs]}",
                })
                continue
            for p, q in zip(ours, theirs):
                checked_props += 1
                if p["name"] != q["name"] or p["type"] != q["type"]:
                    mismatches.append({
                        "asset_path": ap, "export_index": e["export_index"],
                        "error": f"property identity {p['name']}/{p['type']} != {q['name']}/{q['type']}",
                    })
                    break
                diff = values_equal(p["value"], q["value"], f"{e['class_name']}.{p['name']}")
                if diff:
                    mismatches.append({
                        "asset_path": ap, "export_index": e["export_index"], "class_name": e["class_name"],
                        "property": p["name"], "error": diff,
                    })
                    break
            if len(mismatches) >= 50:
                break
        if len(mismatches) >= 50:
            break
    return {
        "checked_exports": checked_exports,
        "checked_properties": checked_props,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches[:50],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Decode EventScript command payloads using derived schema metadata")
    parser.add_argument("--inventory", default=os.path.join("analysis", "gameplay", "event_scripts.json"))
    parser.add_argument("--schema", default=os.path.join("analysis", "gameplay", "event_command_schema.json"))
    parser.add_argument("--out", default=os.path.join("analysis", "gameplay", "event_scripts_decoded.json"))
    parser.add_argument("--asset", default=None, help="decode only assets whose path contains this substring")
    parser.add_argument("--verify-dump", default=None, help="compare decoded values against companion CUE4Parse dump JSON")
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args(argv)

    with open(args.inventory, "r", encoding="utf-8") as f:
        inventory = json.load(f)
    with open(args.schema, "r", encoding="utf-8") as f:
        schema = json.load(f)

    def progress(done: int, total: int) -> None:
        print(f"[decode] assets {done}/{total}", file=sys.stderr)

    decoded = decode_inventory(inventory, schema, only_asset=args.asset,
                               progress=progress if not args.summary else None)
    decoded["source_inventory_sha256"] = sha256_file(args.inventory)
    decoded["source_schema_sha256"] = sha256_file(args.schema)

    if args.verify_dump:
        with open(args.verify_dump, "r", encoding="utf-8") as f:
            dump = json.load(f)
        verification = verify_against_dump(decoded, dump)
        decoded["verification"] = verification

    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    text = json.dumps(decoded, ensure_ascii=False, indent=1)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.write("\n")

    print(f"[decode] {json.dumps(decoded['counts'], sort_keys=True)}")
    print(f"[decode] wrote {args.out} ({len(text)} chars, sha256={sha256_bytes((text + chr(10)).encode('utf-8'))})")
    if args.verify_dump:
        v = decoded["verification"]
        print(f"[verify] checked_exports={v['checked_exports']} checked_properties={v['checked_properties']} mismatches={v['mismatch_count']}")
        for m in v["mismatches"][:20]:
            print("[verify] " + json.dumps(m, ensure_ascii=False))
    if args.summary:
        print("[stats] " + json.dumps(decoded["stats"], sort_keys=True, indent=1))
    return 0 if not decoded["errors"] and (not args.verify_dump or decoded["verification"]["mismatch_count"] == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
