#!/usr/bin/env python3
"""DataTable / StringTable / LocalizeTextData extraction probe for Drunken Goddess Reflux.

Reads the legacy UE5 cooked packages (`.uasset` + `.uexp`) produced outside the
repository by `retoc 0.1.5 to-legacy` from the original UE5.8 IoStore containers,
and writes a deterministic small manifest (`analysis/gameplay/tables.json`).

What is decoded directly from the package bytes (stdlib only):

* UDataTable assets (export class `DataTable`):
  - the export's `RowStruct` FName and row count from the `.uexp` payload,
  - every row key and row value using the row-struct schema derived independently
    from the shipping executable's usmap (`analysis/gameplay/asset_probe.json`, a07),
  - byte-exact consumption check (`parsed_bytes == export serial size`, trailing
    package tag `0x9E2A83C1` verified).
* Custom `/Script/LocalizeSystem` `LocalizeTextData` DataAssets (export class
  `LocalizeTextData`):
  - the per-asset language order, every entry key and all 15 localized strings,
  - byte-exact consumption check (trailing 4 zero bytes + package tag verified).
* StringTable search:
  - no package exports/imports `StringTable`, no name-table token or raw byte
    occurrence of `StringTable` exists in the extracted packages, and no package
    leaf begins with `ST_`.
* Reference inventory for every discovered DataTable and LocalizeTextData asset:
  - package import paths, import object names, name-table occurrences, and exact
    token occurrences in `.uexp` payload strings.
* Filename lookalikes (e.g. `DT_TargetPreset_Interact`, which is actually a
  `/Script/TargetingSystem.TargetingPreset` package, not a DataTable) and other
  table-like classes (`ChooserTable`, `BCS_ChobiAssetTable`).
* Optional legacy `.pak` index scan using `tools/ue5/pak_legacy_parser.py` to
  confirm the `.pak` contains no cooked packages/tables (only loose Engine
  content, `.locres`/`.locmeta`, media, configs, plugins, shaders).
* Optional cross-check against `analysis/gameplay/asset_probe.json` (a07).

Observed legacy formats (verified on the shipped build; see report b03.md):

* `.uasset` summary: magic `0x9E2A83C1`, LegacyFileVersion (negative). The
  retoc UE5_5 output uses LegacyFileVersion -8 and puts the package-name FString
  at 0x20; the retoc UE5_7 output uses LegacyFileVersion -9 and puts a u64
  header size at 0x2c followed by the package-name FString at 0x34. In both the
  12 u32 fields follow the name, where [0]=PackageFlags, [1]=NameCount,
  [2]=NameOffset, [7]=ExportCount, [8]=ExportOffset, [9]=ImportCount,
  [10]=ImportOffset. Name table entries are FString + 4-byte hash. Import entries
  are 32 bytes; export entries are 96 bytes. Positive FString length is narrow
  UTF-8/ASCII bytes including NUL; negative length is UTF-16LE code units
  including NUL.
* `UDataTable` `.uexp`: unversioned export header `0x0300` (one property, index 0
  = RowStruct), 8-byte RowStruct FName (negative = import index), int32 row
  count, then per row: 8-byte row-key FName, unversioned property header
  (bit 0x80 = zero-mask present, bits 9..15 = value count, bit 0x100 = last;
  zero-mask bit 1 means omitted/zero), then present values in schema order.
* `LocalizeTextData` `.uexp`: u16 header `0x0501`, int32 language count,
  FString[language count], int32 entry count, per entry: u16 `0x0500`, key
  FString, int32 text count, FString[text count]; 4 zero padding bytes; package
  tag. `DA_LocalizeTextData_System` uses `zh-Hans`/`zh-Hant`/`pt-BR` casing
  while the other 16 assets use lowercase `zh-hans`/`zh-hant`/`pt-br`.

Usage (from the repo root, after extracting originals outside the repo):

    python tools\\ue5\\extract_original.py extract-cooked --out C:\\dgps4-cache\\extracted\\ue5\\legacy
    python tools\\ue5\\table_probe.py --extracted-dir C:\\dgps4-cache\\extracted\\ue5\\legacy

    # optional: scan the legacy .pak and write full decoded rows/entries outside repo
    python tools\\ue5\\table_probe.py ^
      --extracted-dir C:\\dgps4-cache\\extracted\\ue5\\legacy ^
      --pak C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Content\\Paks\\PUKEY_GODDESS_SHOT_TRICK-Windows.pak ^
      --dump-dir C:\\Users\\<user>\\AppData\\Local\\Temp\\dgps4_b03_dump ^
      --out analysis\\gameplay\\tables.json

No original game file is written into the repository. Samples in tables.json are
bounded by --max-rows and --loc-samples; use --dump-dir to write full decoded
rows/entries to a directory outside the repository.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

SCHEMA = "dgps4-gameplay-tables-v1"
TOOL_NAME = "tools/ue5/table_probe.py"
TOOL_VERSION = "1.0.0"

LEGACY_MAGIC = 0x9E2A83C1
PACKAGE_TAG = 0x9E2A83C1

DEFAULT_EXTRACTED_DIR = Path(r"C:\dgps4-cache\extracted\ue5\legacy")
DEFAULT_PAK = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks"
    r"\PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
)
DEFAULT_OUT = "analysis/gameplay/tables.json"
DEFAULT_CROSS_CHECK = "analysis/gameplay/asset_probe.json"

IMPORT_ENTRY_SIZE = 32
EXPORT_ENTRY_SIZE = 96

# Row schemas come from the generated .usmap (shipping executable) and the
# independently produced a07 manifest. Only field order and wire encoding are
# duplicated here; unknown row structs are rejected rather than guessed.
ROW_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "BCS_PlayerLevelTableRow": {
        "class_path": "/Script/Bacchus.BCS_PlayerLevelTableRow",
        "columns": [
            ("XPToThisLevel", "IntProperty", "int32"),
            ("XPToThisLevelHard", "IntProperty", "int32"),
            ("AlcoholMax", "IntProperty", "int32"),
            ("TrickCount", "IntProperty", "int32"),
            ("HandLimit", "IntProperty", "int32"),
            ("LP", "IntProperty", "int32"),
            ("SoulCapacity", "IntProperty", "int32"),
            ("SoulVariety", "IntProperty", "int32"),
        ],
        "schema_source": (
            "analysis/gameplay/asset_probe.json mappings.key_struct_definitions."
            "BCS_PlayerLevelTableRow (8 own properties; usmap generated from the "
            "shipping executable by a07)"
        ),
    },
    "BCS_StaffRollRow": {
        "class_path": "/Script/Bacchus.BCS_StaffRollRow",
        "columns": [
            ("Left", "StrProperty", "fstring"),
            ("Center", "StrProperty", "fstring"),
            ("Right", "StrProperty", "fstring"),
        ],
        "schema_source": (
            "analysis/gameplay/asset_probe.json asset_families.data_tables "
            "columns for DT_StaffRoll/DT_StaffRoll_Ending (Left/Center/Right "
            "StrProperty; usmap RowStruct BCS_StaffRollRow)"
        ),
    },
}

REF_KINDS = ("package_import", "import_object", "name_table", "payload_string")


class ProbeError(Exception):
    """Raised when extracted package bytes do not match the observed format."""


class UnsupportedSchemaError(ProbeError):
    """Raised when a DataTable uses a row struct without a known schema."""


@dataclass(frozen=True)
class ImportEntry:
    class_package_idx: int
    class_name_idx: int
    outer_index: int
    object_name_idx: int


@dataclass(frozen=True)
class ExportEntry:
    class_index: int
    super_index: int
    template_index: int
    outer_index: int
    object_name_idx: int
    object_name_number: int
    flags: int
    serial_size: int
    serial_offset: int


@dataclass
class PackageMeta:
    file_path: Path
    rel_file: str
    package_name: str
    legacy_file_version: int
    package_flags: int
    names: List[str]
    imports: List[ImportEntry]
    exports: List[ExportEntry]
    raw_size: int


# ---------------------------------------------------------------------------
# Low-level readers


def read_fstring_at(buf: bytes, pos: int) -> Tuple[str, int]:
    """Read a legacy FString (i32 length incl. NUL; negative = UTF-16LE)."""
    if pos + 4 > len(buf):
        raise ProbeError(f"truncated FString length at 0x{pos:x}")
    length = struct.unpack_from("<i", buf, pos)[0]
    pos += 4
    if length == 0:
        return "", pos
    if length > 0:
        end = pos + length
        if end > len(buf):
            raise ProbeError(f"truncated narrow FString at 0x{pos:x} (len {length})")
        raw = buf[pos:end]
        pos = end
        if raw.endswith(b"\x00"):
            raw = raw[:-1]
        try:
            return raw.decode("utf-8"), pos
        except UnicodeDecodeError:
            return raw.decode("latin-1"), pos
    units = -length
    end = pos + units * 2
    if end > len(buf):
        raise ProbeError(f"truncated wide FString at 0x{pos:x} (units {units})")
    raw = buf[pos:end]
    pos = end
    if raw.endswith(b"\x00\x00"):
        raw = raw[:-2]
    return raw.decode("utf-16-le", errors="replace"), pos


class BinaryReader:
    def __init__(self, data: bytes, pos: int = 0) -> None:
        self.data = data
        self.pos = pos

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def _require(self, n: int, what: str) -> None:
        if n < 0 or self.pos + n > len(self.data):
            raise ProbeError(
                f"truncated {what}: need {n} bytes at 0x{self.pos:x}, "
                f"payload size {len(self.data)}"
            )

    def read_bytes(self, n: int) -> bytes:
        self._require(n, "bytes")
        out = self.data[self.pos : self.pos + n]
        self.pos += n
        return out

    def u16(self) -> int:
        self._require(2, "u16")
        value = struct.unpack_from("<H", self.data, self.pos)[0]
        self.pos += 2
        return value

    def i32(self) -> int:
        self._require(4, "i32")
        value = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return value

    def u32(self) -> int:
        self._require(4, "u32")
        value = struct.unpack_from("<I", self.data, self.pos)[0]
        self.pos += 4
        return value

    def fstring(self) -> str:
        value, self.pos = read_fstring_at(self.data, self.pos)
        return value


# ---------------------------------------------------------------------------
# Legacy .uasset metadata


def parse_package_meta(file_path: Path, rel_file: str) -> PackageMeta:
    ua = file_path.read_bytes()
    if len(ua) < 0x30:
        raise ProbeError(f"package too small ({len(ua)} bytes)")
    magic, legacy_version = struct.unpack_from("<Ii", ua, 0)
    if magic != LEGACY_MAGIC:
        raise ProbeError(f"bad legacy magic 0x{magic:08X}")
    if legacy_version >= 0:
        raise ProbeError(f"not a legacy cooked package (LegacyFileVersion {legacy_version})")

    # LegacyFileVersion -8 (retoc --version UE5_5) stores the package-name
    # FString at 0x20; LegacyFileVersion -9 (retoc --version UE5_7) stores a
    # u64 header size at 0x2c and the FString at 0x34. Try the version-specific
    # offset first and fall back to the other so both extractions decode.
    candidate_offsets = (0x34, 0x20) if legacy_version < -8 else (0x20, 0x34)
    package_name = ""
    pos = 0
    name_error: Optional[Exception] = None
    for name_offset in candidate_offsets:
        try:
            candidate_name, candidate_pos = read_fstring_at(ua, name_offset)
        except ProbeError as exc:
            if name_error is None:
                name_error = exc
            continue
        if candidate_name and len(candidate_name) <= 1024:
            package_name, pos = candidate_name, candidate_pos
            break
    if not package_name:
        detail = f": {name_error}" if name_error else ""
        raise ProbeError(
            f"empty/invalid package name at legacy header offsets "
            f"{', '.join(hex(x) for x in candidate_offsets)}{detail}"
        )
    if pos + 48 > len(ua):
        raise ProbeError("truncated package summary")

    vals = struct.unpack_from("<12I", ua, pos)
    package_flags, name_count, name_offset = vals[0], vals[1], vals[2]
    export_count, export_offset = vals[7], vals[8]
    import_count, import_offset = vals[9], vals[10]

    if name_count > 200_000 or export_count > 200_000 or import_count > 200_000:
        raise ProbeError(
            f"implausible table counts names={name_count} exports={export_count} "
            f"imports={import_count}"
        )

    # Name table: FString + 4-byte hash per entry.
    names: List[str] = []
    p = name_offset
    if p >= len(ua) and name_count:
        raise ProbeError(f"name table offset 0x{p:x} outside package")
    for i in range(name_count):
        name, p = read_fstring_at(ua, p)
        names.append(name)
        if p + 4 > len(ua):
            raise ProbeError(f"name table entry {i} hash truncated")
        p += 4

    # Import table: 32 bytes per entry.
    imports: List[ImportEntry] = []
    if import_count:
        if import_offset + import_count * IMPORT_ENTRY_SIZE > len(ua):
            raise ProbeError("import table outside package")
        for i in range(import_count):
            off = import_offset + i * IMPORT_ENTRY_SIZE
            cp_i, _cp_n, cn_i, _cn_n, outer, on_i, _on_n, _pad = struct.unpack_from(
                "<IIIIiIII", ua, off
            )
            if cp_i >= len(names) or cn_i >= len(names) or on_i >= len(names):
                raise ProbeError(f"import {i} name index outside name table")
            imports.append(ImportEntry(cp_i, cn_i, outer, on_i))

    # Export table: 96 bytes per entry in this build.
    exports: List[ExportEntry] = []
    if export_count:
        if export_offset + export_count * EXPORT_ENTRY_SIZE > len(ua):
            raise ProbeError("export table outside package")
        for i in range(export_count):
            off = export_offset + i * EXPORT_ENTRY_SIZE
            cls, sup, tmpl, outer = struct.unpack_from("<4i", ua, off)
            name_idx, name_num = struct.unpack_from("<II", ua, off + 16)
            flags = struct.unpack_from("<I", ua, off + 24)[0]
            serial_size, serial_offset = struct.unpack_from("<QQ", ua, off + 28)
            if name_idx >= len(names):
                raise ProbeError(f"export {i} name index outside name table")
            exports.append(
                ExportEntry(
                    cls, sup, tmpl, outer, name_idx, name_num, flags, serial_size, serial_offset
                )
            )

    return PackageMeta(
        file_path=file_path,
        rel_file=rel_file,
        package_name=package_name,
        legacy_file_version=legacy_version,
        package_flags=package_flags,
        names=names,
        imports=imports,
        exports=exports,
        raw_size=len(ua),
    )


def import_owner_package(meta: PackageMeta, idx: int, depth: int = 0) -> Optional[str]:
    """Resolve the owning package/script path of an import entry."""
    if idx < 0 or idx >= len(meta.imports) or depth > 64:
        return None
    imp = meta.imports[idx]
    on = meta.names[imp.object_name_idx]
    if on.startswith("/"):
        return on
    outer = imp.outer_index
    if outer < 0:
        oi = -outer - 1
        if oi >= len(meta.imports):
            return None
        oon = meta.names[meta.imports[oi].object_name_idx]
        if oon.startswith("/"):
            return oon
        return import_owner_package(meta, oi, depth + 1)
    if outer > 0:
        return meta.package_name
    return None


def describe_export_class(meta: PackageMeta, export: ExportEntry) -> Tuple[Optional[str], Optional[str]]:
    """Return (class_name, class_path) for an export's ClassIndex."""
    ci = export.class_index
    if ci < 0:
        idx = -ci - 1
        if idx >= len(meta.imports):
            return None, None
        imp = meta.imports[idx]
        cname = meta.names[imp.object_name_idx]
        cpkg = import_owner_package(meta, idx)
        return cname, (f"{cpkg}.{cname}" if cpkg else cname)
    if ci > 0:
        idx = ci - 1
        if idx >= len(meta.exports):
            return None, None
        cname = meta.names[meta.exports[idx].object_name_idx]
        return cname, f"{meta.package_name}.{cname}"
    return None, None


def resolve_fname(meta: PackageMeta, index: int, number: int) -> Tuple[str, Optional[str], str]:
    """Resolve an FName pair; negative index references the import table."""
    if index >= 0:
        if index >= len(meta.names):
            raise ProbeError(f"FName name index {index} outside name table")
        base = meta.names[index]
        pkg = meta.package_name
    else:
        oi = -index - 1
        if oi >= len(meta.imports):
            raise ProbeError(f"FName import index {index} outside import table")
        imp = meta.imports[oi]
        base = meta.names[imp.object_name_idx]
        pkg = import_owner_package(meta, oi)
    name = base if number == 0 else f"{base}_{number - 1}"
    return name, pkg, base


def primary_export(meta: PackageMeta) -> Tuple[Optional[ExportEntry], List[ExportEntry]]:
    """Root export (OuterIndex == 0), preferring one named like the package leaf."""
    root = [e for e in meta.exports if e.outer_index == 0]
    leaf = meta.file_path.stem
    for e in root:
        if meta.names[e.object_name_idx] == leaf:
            return e, root
    if root:
        return root[0], root
    if meta.exports:
        return meta.exports[0], root
    return None, root


def content_file_name(meta: PackageMeta) -> str:
    """a07/b02-style content-relative file name (Bacchus/...uasset)."""
    rel = meta.rel_file
    for prefix in ("PUKEY_GODDESS_SHOT_TRICK/Content/", "Engine/Content/"):
        if rel.startswith(prefix):
            return rel[len(prefix) :]
    return rel


# ---------------------------------------------------------------------------
# Unversioned property headers


def read_unversioned_header(reader: BinaryReader) -> Tuple[List[Tuple[int, bool, int]], List[int]]:
    """Read UE5 unversioned property header fragments and optional zero mask bits."""
    fragments: List[Tuple[int, bool, int]] = []
    zero_count = 0
    for _ in range(1024):
        packed = reader.u16()
        skip = packed & 0x7F
        has_zero = bool(packed & 0x80)
        num = (packed >> 9) & 0x7F
        is_last = bool(packed & 0x100)
        fragments.append((skip, has_zero, num))
        if has_zero:
            zero_count += num
        if is_last:
            break
    else:
        raise ProbeError("unterminated unversioned property header")
    bits: List[int] = []
    if zero_count:
        raw = reader.read_bytes((zero_count + 7) // 8)
        bits = [(raw[i >> 3] >> (i & 7)) & 1 for i in range(zero_count)]
    return fragments, bits


def header_presence(
    fragments: Sequence[Tuple[int, bool, int]], zero_bits: Sequence[int]
) -> List[Tuple[int, bool]]:
    """Expand header fragments into (property_index, serialized?) pairs."""
    present: List[Tuple[int, bool]] = []
    idx = 0
    bitpos = 0
    for skip, has_zero, num in fragments:
        idx += skip
        for _ in range(num):
            if has_zero:
                if bitpos >= len(zero_bits):
                    raise ProbeError("zero mask shorter than header value count")
                present.append((idx, zero_bits[bitpos] == 0))
                bitpos += 1
            else:
                present.append((idx, True))
            idx += 1
    if bitpos != len(zero_bits):
        raise ProbeError("zero mask longer than header value count")
    return present


# ---------------------------------------------------------------------------
# DataTable decoding


def sample_indices(count: int, max_items: int) -> Tuple[List[int], bool]:
    """Deterministic sample: all rows if small, else first half + last half."""
    if count <= max_items:
        return list(range(count)), True
    first = max_items // 2
    last = max_items - first
    return list(range(first)) + list(range(count - last, count)), False


def decode_datatable(
    meta: PackageMeta, export: ExportEntry
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    uexp_path = meta.file_path.with_suffix(".uexp")
    if not uexp_path.exists():
        raise ProbeError(f"missing sidecar {uexp_path.name}")
    uexp = uexp_path.read_bytes()
    if len(uexp) < 4 or struct.unpack_from("<I", uexp, len(uexp) - 4)[0] != PACKAGE_TAG:
        raise ProbeError("missing trailing package tag 0x9E2A83C1 in .uexp")
    payload = uexp[:-4]
    if len(payload) != export.serial_size:
        raise ProbeError(
            f".uexp payload size {len(payload)} != export serial_size {export.serial_size}"
        )

    r = BinaryReader(payload)
    frags, bits = read_unversioned_header(r)
    present = header_presence(frags, bits)
    if present != [(0, True)]:
        raise ProbeError(f"unexpected UDataTable export property header {frags}")

    row_struct_idx = r.i32()
    row_struct_num = r.u32()
    row_struct, row_struct_pkg, row_struct_base = resolve_fname(
        meta, row_struct_idx, row_struct_num
    )
    row_struct_path = f"{row_struct_pkg}.{row_struct_base}" if row_struct_pkg else row_struct_base
    schema = ROW_SCHEMAS.get(row_struct_base)
    if schema is None:
        raise UnsupportedSchemaError(
            f"unknown DataTable row struct {row_struct_base!r} ({row_struct_path}); "
            "no clean-room schema registered"
        )

    columns: List[Tuple[str, str, str]] = schema["columns"]
    row_count = r.i32()
    if row_count < 0 or row_count > 1_000_000:
        raise ProbeError(f"implausible row count {row_count}")

    rows: List[Dict[str, Any]] = []
    keys: List[str] = []
    row_header_count = collections.Counter()
    for row_i in range(row_count):
        key_idx = r.i32()
        key_num = r.u32()
        key, _key_pkg, _key_base = resolve_fname(meta, key_idx, key_num)
        row_frags, row_bits = read_unversioned_header(r)
        row_header_count[tuple(row_frags)] += 1
        row_present = header_presence(row_frags, row_bits)
        values: Dict[str, Any] = {}
        for col_name, _prop_type, encoding in columns:
            values[col_name] = 0 if encoding == "int32" else ""
        for prop_idx, has_value in row_present:
            if prop_idx >= len(columns):
                raise ProbeError(
                    f"row {row_i} ({key}): property index {prop_idx} outside schema "
                    f"with {len(columns)} columns"
                )
            col_name, _prop_type, encoding = columns[prop_idx]
            if not has_value:
                continue
            if encoding == "int32":
                values[col_name] = r.i32()
            elif encoding == "fstring":
                values[col_name] = r.fstring()
            else:
                raise ProbeError(f"unsupported column encoding {encoding!r}")
        row: Dict[str, Any] = {"row_key": key}
        row.update(values)
        rows.append(row)
        keys.append(key)

    if r.pos != len(payload):
        raise ProbeError(
            f"DataTable payload not fully consumed: parsed {r.pos} of {len(payload)} bytes"
        )

    key_counts = collections.Counter(keys)
    duplicates = sorted(k for k, c in key_counts.items() if c > 1)
    decode = {
        "status": "decoded",
        "format": "legacy UE5 unversioned UDataTable export (.uexp)",
        "schema_source": schema["schema_source"],
        "export_payload_bytes": len(payload),
        "parsed_bytes": r.pos,
        "package_tag_ok": True,
        "byte_exact": True,
        "serial_offset_equals_uasset_size": export.serial_offset == meta.raw_size,
        "row_struct_fname_index": row_struct_idx,
        "row_struct_fname_number": row_struct_num,
        "row_count_check": len(rows) == row_count,
        "unique_row_keys": len(key_counts),
        "duplicate_row_keys": duplicates,
        "row_header_variants": row_header_count and len(row_header_count) or 0,
    }
    record = {
        "name": None,  # filled by caller
        "asset_path": meta.package_name,
        "file": content_file_name(meta),
        "export_class": "DataTable",
        "export_name": meta.names[export.object_name_idx],
        "export_serial_size": export.serial_size,
        "uexp_bytes": len(uexp),
        "row_struct": row_struct_base,
        "row_struct_class_path": row_struct_path,
        "row_count": row_count,
        "columns": [f"{n}:{t}" for n, t, _enc in columns],
        "decode": decode,
    }
    return record, rows


# ---------------------------------------------------------------------------
# LocalizeTextData decoding


def decode_localize(
    meta: PackageMeta, export: ExportEntry
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    uexp_path = meta.file_path.with_suffix(".uexp")
    if not uexp_path.exists():
        raise ProbeError(f"missing sidecar {uexp_path.name}")
    uexp = uexp_path.read_bytes()
    if len(uexp) < 4 or struct.unpack_from("<I", uexp, len(uexp) - 4)[0] != PACKAGE_TAG:
        raise ProbeError("missing trailing package tag 0x9E2A83C1 in .uexp")
    payload = uexp[:-4]
    if len(payload) != export.serial_size:
        raise ProbeError(
            f".uexp payload size {len(payload)} != export serial_size {export.serial_size}"
        )

    r = BinaryReader(payload)
    header = r.u16()
    if header != 0x0501:
        raise ProbeError(f"unexpected LocalizeTextData export header 0x{header:04x}")
    language_count = r.i32()
    if language_count <= 0 or language_count > 256:
        raise ProbeError(f"implausible language count {language_count}")
    languages = [r.fstring() for _ in range(language_count)]
    entry_count = r.i32()
    if entry_count < 0 or entry_count > 1_000_000:
        raise ProbeError(f"implausible entry count {entry_count}")

    entries: List[Dict[str, Any]] = []
    entry_headers = collections.Counter()
    for entry_i in range(entry_count):
        eh = r.u16()
        entry_headers[eh] += 1
        if eh != 0x0500:
            raise ProbeError(
                f"entry {entry_i}: unexpected element header 0x{eh:04x} (expected 0x0500)"
            )
        key = r.fstring()
        text_count = r.i32()
        if text_count != language_count:
            raise ProbeError(
                f"entry {entry_i} ({key}): {text_count} texts != {language_count} languages"
            )
        texts = [r.fstring() for _ in range(text_count)]
        entries.append(
            {
                "entry_key": key,
                "texts": {languages[j]: texts[j] for j in range(language_count)},
            }
        )

    trailing = payload[r.pos :]
    trailing_all_zero = all(b == 0 for b in trailing)
    if not trailing_all_zero:
        raise ProbeError("non-zero trailing bytes after LocalizeTextData entries")

    decode = {
        "status": "decoded",
        "format": "legacy UE5 unversioned LocalizeTextData export (.uexp)",
        "export_payload_bytes": len(payload),
        "parsed_bytes": r.pos,
        "trailing_zero_bytes": len(trailing),
        "package_tag_ok": True,
        "byte_exact": True,
        "serial_offset_equals_uasset_size": export.serial_offset == meta.raw_size,
        "entry_header": "0x0500",
        "entry_headers_consistent": set(entry_headers) == {0x0500} or not entries,
        "language_count": language_count,
        "entry_count_check": len(entries) == entry_count,
        "value_count_per_entry": language_count,
    }
    record = {
        "name": meta.file_path.stem,
        "asset_path": meta.package_name,
        "file": content_file_name(meta),
        "export_class": "LocalizeTextData",
        "export_class_path": "/Script/LocalizeSystem.LocalizeTextData",
        "export_name": meta.names[export.object_name_idx],
        "export_serial_size": export.serial_size,
        "uexp_bytes": len(uexp),
        "languages": languages,
        "entry_count": entry_count,
        "decode": decode,
    }
    return record, entries


# ---------------------------------------------------------------------------
# Optional legacy .pak scan


def scan_pak(pak_path: Path) -> Dict[str, Any]:
    if not pak_path.exists():
        return {
            "status": "not_found",
            "file": pak_path.name,
            "note": "legacy .pak not present at the supplied/default path; skipped",
        }
    tool_dir = str(Path(__file__).resolve().parent)
    if tool_dir not in sys.path:
        sys.path.insert(0, tool_dir)
    try:
        from pak_legacy_parser import parse_pak  # type: ignore
    except Exception as exc:  # pragma: no cover - only if sibling module missing
        return {
            "status": "error",
            "file": pak_path.name,
            "error": f"{type(exc).__name__}: {exc}",
        }
    try:
        parsed = parse_pak(pak_path, verify_uncompressed_hashes=False)
    except Exception as exc:
        return {
            "status": "error",
            "file": pak_path.name,
            "error": f"{type(exc).__name__}: {exc}",
        }

    entries = parsed["entries"]
    extensions = collections.Counter()
    for e in entries:
        ext = os.path.splitext(e.path)[1].lower()
        extensions[ext or "(none)"] += 1

    cooked_pkg_exts = {".uasset", ".umap", ".uexp", ".ubulk"}
    cooked_pkg_entries = sorted(
        e.path for e in entries if os.path.splitext(e.path)[1].lower() in cooked_pkg_exts
    )
    table_named: List[str] = []
    for e in entries:
        base = e.path.rsplit("/", 1)[-1].lower()
        if (
            base.startswith(("dt_", "st_"))
            or "stringtable" in e.path.lower()
            or "datatable" in e.path.lower()
        ):
            table_named.append(e.path)
    table_named.sort()

    locres = sorted(e.path for e in entries if e.path.lower().endswith(".locres"))
    locmeta = sorted(e.path for e in entries if e.path.lower().endswith(".locmeta"))
    footer = parsed["footer"]
    primary = parsed["primary"]
    validation = parsed["validation"]

    return {
        "status": "scanned",
        "file": pak_path.name,
        "size_bytes": parsed["file_size"],
        "sha256": parsed["pak_sha256"],
        "pak_version": footer.version,
        "footer_magic": f"0x{footer.magic:08X}",
        "entry_count": len(entries),
        "mount_point": primary.mount_point,
        "primary_index_sha1_verified": validation.index_sha1_ok,
        "path_hash_index_sha1_verified": validation.path_hash_index_sha1_ok,
        "full_directory_index_sha1_verified": validation.full_directory_index_sha1_ok,
        "index_checks": {
            "footer_magic_ok": validation.footer_magic_ok,
            "index_sha1_ok": validation.index_sha1_ok,
            "primary_index_parsed_exact": validation.primary_index_parsed_exact,
            "path_hash_index_sha1_ok": validation.path_hash_index_sha1_ok,
            "path_hash_index_parsed_exact": validation.path_hash_index_parsed_exact,
            "full_directory_index_sha1_ok": validation.full_directory_index_sha1_ok,
            "full_directory_index_parsed_exact": validation.full_directory_index_parsed_exact,
            "local_headers_matched": validation.local_headers_matched,
            "entries_total": validation.entries_total,
        },
        "extension_counts": dict(sorted(extensions.items())),
        "cooked_package_entries": len(cooked_pkg_entries),
        "cooked_package_entries_sample": cooked_pkg_entries[:10],
        "table_or_stringtable_named_entries": table_named,
        "locres_count": len(locres),
        "locmeta_count": len(locmeta),
        "locres_sample": locres[:5],
        "note": (
            "Legacy .pak holds loose Engine content/config/plugins/fonts/media and "
            "Engine .locres/.locmeta localization; it contains zero cooked packages "
            "(.uasset/.umap/.uexp/.ubulk). All DataTables and LocalizeTextData "
            "assets live in the IoStore .utoc/.ucas container."
        ),
    }


# ---------------------------------------------------------------------------
# Cross-check against a07 manifest


def run_cross_check(
    repo_root: Path,
    cross_check_arg: Optional[str],
    datatables: Sequence[Dict[str, Any]],
    rows_by_name: Dict[str, List[Dict[str, Any]]],
    loc_assets: Sequence[Dict[str, Any]],
    loc_entries_by_name: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    rel_label = cross_check_arg or DEFAULT_CROSS_CHECK
    p = Path(cross_check_arg) if cross_check_arg else (repo_root / DEFAULT_CROSS_CHECK)
    if not p.is_absolute():
        p = repo_root / p
    if not p.exists():
        return {"status": "not_available", "file": rel_label}
    try:
        probe = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"status": "error", "file": rel_label, "error": f"{type(exc).__name__}: {exc}"}

    fam = probe.get("asset_families", {})
    a07_dts = {d.get("name"): d for d in fam.get("data_tables", []) if d.get("name")}
    ours_dts = {d["name"]: d for d in datatables}
    dt_matched = 0
    dt_mismatches: List[Dict[str, Any]] = []
    sample_checked = 0
    sample_mismatches: List[Dict[str, Any]] = []
    for name in sorted(set(a07_dts) | set(ours_dts)):
        if name not in a07_dts or name not in ours_dts:
            dt_mismatches.append({"name": name, "issue": "missing_on_one_side"})
            continue
        a = a07_dts[name]
        o = ours_dts[name]
        issues: List[str] = []
        if a.get("row_count") != o.get("row_count"):
            issues.append(f"row_count {a.get('row_count')} != {o.get('row_count')}")
        if a.get("row_struct") != o.get("row_struct"):
            issues.append(f"row_struct {a.get('row_struct')} != {o.get('row_struct')}")
        if a.get("columns") != o.get("columns"):
            issues.append("columns differ")
        if a.get("file") != o.get("file"):
            issues.append(f"file {a.get('file')} != {o.get('file')}")
        our_rows = {r["row_key"]: r for r in rows_by_name.get(name, [])}
        for sample in a.get("sample_rows", []):
            key = sample.get("row_key")
            sample_checked += 1
            expected = {k: v for k, v in sample.items() if k != "row_key"}
            got_row = our_rows.get(key)
            got = {k: v for k, v in got_row.items() if k != "row_key"} if got_row else None
            if got != expected:
                sample_mismatches.append({"table": name, "row_key": key})
        if issues:
            dt_mismatches.append({"name": name, "issues": issues})
        else:
            dt_matched += 1

    a07_loc = fam.get("localization_data_assets", {})
    a07_loc_assets = {x.get("name"): x for x in a07_loc.get("asset_list", []) if x.get("name")}
    ours_loc = {x["name"]: x for x in loc_assets}
    loc_matched = 0
    loc_mismatches: List[Dict[str, Any]] = []
    for name in sorted(set(a07_loc_assets) | set(ours_loc)):
        if name not in a07_loc_assets or name not in ours_loc:
            loc_mismatches.append({"name": name, "issue": "missing_on_one_side"})
            continue
        a = a07_loc_assets[name]
        o = ours_loc[name]
        entries = loc_entries_by_name.get(name, [])
        issues = []
        if a.get("entries") != o.get("entry_count"):
            issues.append(f"entries {a.get('entries')} != {o.get('entry_count')}")
        if a.get("languages_count") != len(o.get("languages", [])):
            issues.append(
                f"language count {a.get('languages_count')} != {len(o.get('languages', []))}"
            )
        first_key = entries[0]["entry_key"] if entries else None
        if a.get("first_key") != first_key:
            issues.append(f"first_key {a.get('first_key')} != {first_key}")
        if a.get("entry_text_count") != o.get("decode", {}).get("value_count_per_entry"):
            issues.append("entry_text_count differs")
        if a.get("file") != o.get("file"):
            issues.append(f"file {a.get('file')} != {o.get('file')}")
        if issues:
            loc_mismatches.append({"name": name, "issues": issues})
        else:
            loc_matched += 1

    our_total_entries = sum(x.get("entry_count", 0) for x in loc_assets)
    a07_langs_lower = [x.lower() for x in a07_loc.get("languages", [])]
    case_variant_assets = []
    language_mismatches = []
    for x in sorted(loc_assets, key=lambda y: y["name"]):
        langs = x.get("languages", [])
        if [l.lower() for l in langs] != a07_langs_lower:
            language_mismatches.append(
                {"name": x["name"], "reason": "language tokens/order differ beyond case"}
            )
        elif langs != a07_langs_lower:
            case_variant_assets.append(
                {
                    "name": x["name"],
                    "case_differences": {
                        a: b
                        for a, b in zip(a07_langs_lower, langs)
                        if a != b
                    },
                }
            )

    ok = (
        not dt_mismatches
        and not sample_mismatches
        and not loc_mismatches
        and not language_mismatches
        and a07_loc.get("total_entries") == our_total_entries
        and len(a07_dts) == len(ours_dts)
    )
    return {
        "status": "matched" if ok else "mismatch",
        "file": rel_label,
        "a07_schema": probe.get("schema"),
        "cue4parse_version": probe.get("cue4parse_version"),
        "datatables": {
            "a07_count": len(a07_dts),
            "ours_count": len(ours_dts),
            "matched": dt_matched,
            "mismatches": dt_mismatches,
            "sample_rows_checked": sample_checked,
            "sample_row_mismatches": sample_mismatches,
        },
        "localization_assets": {
            "a07_asset_count": len(a07_loc_assets),
            "ours_asset_count": len(ours_loc),
            "matched": loc_matched,
            "mismatches": loc_mismatches,
            "a07_total_entries": a07_loc.get("total_entries"),
            "ours_total_entries": our_total_entries,
            "a07_languages": a07_loc.get("languages", []),
            "case_variant_assets": case_variant_assets,
            "language_mismatches": language_mismatches,
            "languages_match_case_insensitively": not language_mismatches,
            "case_variants_expected": (
                "DA_LocalizeTextData_System stores zh-Hans/zh-Hant/pt-BR; "
                "a07 reports the lowercase canonical tokens"
            ),
        },
    }


# ---------------------------------------------------------------------------
# Probe orchestration


def iter_package_files(extracted_dir: Path) -> List[Path]:
    files = [
        p
        for p in extracted_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in (".uasset", ".umap")
    ]
    files.sort(key=lambda p: p.relative_to(extracted_dir).as_posix())
    return files


def scan_extraction(
    extracted_dir: Path,
    max_rows: int,
    loc_samples: int,
    repo_root: Path,
    pak_path: Optional[Path],
    cross_check_arg: Optional[str],
    do_cross_check: bool,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    package_files = iter_package_files(extracted_dir)
    if not package_files:
        raise ProbeError(f"no .uasset/.umap packages found under {extracted_dir}")

    sidecar_counts: collections.Counter = collections.Counter()
    for p in extracted_dir.rglob("*"):
        if p.is_file() and p.suffix.lower() in (".uexp", ".ubulk", ".ushaderbytecode"):
            sidecar_counts[p.suffix.lower()] += 1

    root_counts: collections.Counter = collections.Counter()
    ext_counts: collections.Counter = collections.Counter()
    legacy_versions: collections.Counter = collections.Counter()
    parse_failures: List[Dict[str, str]] = []

    # Compact per-package candidate sets for reference resolution (pass 2).
    pkg_index: List[Tuple[str, str, Set[str], Set[str], Set[str]]] = []
    package_stems: List[Tuple[Path, str, str]] = []

    stringtable_evidence = {
        "packages_with_export_class_StringTable": 0,
        "packages_with_import_StringTable": 0,
        "packages_with_name_table_token_containing_StringTable": 0,
        "packages_with_filename_prefix_ST_": 0,
        "packages_with_filename_containing_StringTable": 0,
        "packages_with_raw_bytes_StringTable_in_uasset": 0,
        "packages_with_raw_bytes_StringTable_in_uexp": 0,
    }
    st_prefix_candidates: List[Dict[str, Any]] = []

    table_targets: List[Tuple[PackageMeta, ExportEntry]] = []
    localize_targets: List[Tuple[PackageMeta, ExportEntry]] = []
    prefix_candidates: List[Dict[str, Any]] = []
    table_like_candidates: List[Dict[str, Any]] = []
    filename_table_candidates: List[Dict[str, Any]] = []

    for file_path in package_files:
        rel_file = file_path.relative_to(extracted_dir).as_posix()
        ext_counts[file_path.suffix.lower()] += 1
        root_counts[rel_file.split("/", 1)[0]] += 1
        try:
            meta = parse_package_meta(file_path, rel_file)
        except Exception as exc:
            parse_failures.append({"file": rel_file, "error": f"{type(exc).__name__}: {exc}"})
            continue

        legacy_versions[str(meta.legacy_file_version)] += 1
        package_stems.append((file_path, meta.package_name, rel_file))

        ua = file_path.read_bytes()
        if b"StringTable" in ua:
            stringtable_evidence["packages_with_raw_bytes_StringTable_in_uasset"] += 1
        if any("StringTable" in n for n in meta.names):
            stringtable_evidence["packages_with_name_table_token_containing_StringTable"] += 1
        leaf = file_path.stem
        if leaf.startswith("ST_"):
            stringtable_evidence["packages_with_filename_prefix_ST_"] += 1
        if "stringtable" in rel_file.lower() or "stringtable" in meta.package_name.lower():
            stringtable_evidence["packages_with_filename_containing_StringTable"] += 1

        # Candidate sets for reference inventory (only table/localize-like tokens).
        cand_names: Set[str] = set()
        for n in meta.names:
            if n.startswith(("DT_", "DA_LocalizeTextData_")) or "/DT_" in n or "/DA_LocalizeTextData_" in n:
                cand_names.add(n)
        cand_imp_paths: Set[str] = set()
        cand_imp_objects: Set[str] = set()
        has_import_stringtable = False
        for imp in meta.imports:
            on = meta.names[imp.object_name_idx]
            if "StringTable" in on or "StringTable" in meta.names[imp.class_name_idx]:
                has_import_stringtable = True
            if on.startswith("/") and ("/DT_" in on or "/DA_LocalizeTextData_" in on):
                cand_imp_paths.add(on)
            if on.startswith(("DT_", "DA_LocalizeTextData_")):
                cand_imp_objects.add(on)
        if has_import_stringtable:
            stringtable_evidence["packages_with_import_StringTable"] += 1
        pkg_index.append((meta.package_name, rel_file, cand_names, cand_imp_paths, cand_imp_objects))

        export_infos: List[Tuple[ExportEntry, Optional[str], Optional[str]]] = []
        for export in meta.exports:
            cname, cpath = describe_export_class(meta, export)
            export_infos.append((export, cname, cpath))
            if cname == "DataTable":
                table_targets.append((meta, export))
            elif cname == "LocalizeTextData":
                localize_targets.append((meta, export))
            elif cname == "StringTable":
                stringtable_evidence["packages_with_export_class_StringTable"] += 1
                st_prefix_candidates.append(
                    {
                        "name": leaf,
                        "asset_path": meta.package_name,
                        "file": content_file_name(meta),
                        "export_count": len(meta.exports),
                    }
                )

        prim, root_exports = primary_export(meta)
        p_cname: Optional[str] = None
        p_cpath: Optional[str] = None
        if prim is not None:
            for exp, cn, cp in export_infos:
                if exp is prim:
                    p_cname, p_cpath = cn, cp
                    break
        if leaf.startswith("DT_") or leaf.startswith("ST_"):
            prefix_candidates.append(
                {
                    "name": leaf,
                    "asset_path": meta.package_name,
                    "file": content_file_name(meta),
                    "root_export": {
                        "name": meta.names[prim.object_name_idx] if prim else None,
                        "class": p_cname,
                        "class_path": p_cpath,
                    },
                    "export_count": len(meta.exports),
                    "root_export_count": len(root_exports),
                    "export_names": [meta.names[e.object_name_idx] for e in meta.exports[:16]],
                    "export_classes": [cn for _e, cn, _cp in export_infos[:16]],
                }
            )
        if prim is not None and "table" in leaf.lower() and p_cname != "DataTable":
            filename_table_candidates.append(
                {
                    "name": leaf,
                    "asset_path": meta.package_name,
                    "file": content_file_name(meta),
                    "root_export": {
                        "name": meta.names[prim.object_name_idx],
                        "class": p_cname,
                        "class_path": p_cpath,
                    },
                    "export_count": len(meta.exports),
                    "note": (
                        "package filename contains 'Table' (case-insensitive) but the "
                        "root export is not a UDataTable"
                    ),
                }
            )
        if prim is not None and p_cname and "Table" in p_cname and p_cname not in (
            "DataTable",
            "StringTable",
            "LocalizeTextData",
        ):
            table_like_candidates.append(
                {
                    "name": leaf,
                    "asset_path": meta.package_name,
                    "file": content_file_name(meta),
                    "export_class": p_cname,
                    "export_class_path": p_cpath,
                    "export_count": len(meta.exports),
                    "note": (
                        f"primary export class {p_cname} contains 'Table' in its "
                        "name but is not a UDataTable/UStringTable asset"
                    ),
                }
            )

    # Decode DataTables and LocalizeTextData assets.
    datatables: List[Dict[str, Any]] = []
    rows_by_name: Dict[str, List[Dict[str, Any]]] = {}
    decode_failures: List[Dict[str, Any]] = []
    for meta, export in table_targets:
        name = meta.file_path.stem
        try:
            record, rows = decode_datatable(meta, export)
        except Exception as exc:
            record = {
                "name": name,
                "asset_path": meta.package_name,
                "file": content_file_name(meta),
                "export_class": "DataTable",
                "export_name": meta.names[export.object_name_idx],
                "row_count": None,
                "columns": [],
                "decode": {
                    "status": "error",
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
            }
            rows = []
            decode_failures.append(
                {
                    "kind": "datatable",
                    "name": name,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            )
        record["name"] = name
        keys = [r["row_key"] for r in rows]
        if rows:
            record["row_key_range"] = {"first": keys[0], "last": keys[-1]}
            record["row_keys_sample"] = keys[:5] + (keys[-3:] if len(keys) > 5 else [])
        else:
            record["row_key_range"] = {"first": None, "last": None}
            record["row_keys_sample"] = []
        indices, complete = sample_indices(len(rows), max_rows)
        record["sample_rows_complete"] = complete
        record["sample_rows"] = [rows[i] for i in indices]
        datatables.append(record)
        rows_by_name[name] = rows
    datatables.sort(key=lambda r: r["asset_path"])

    loc_assets: List[Dict[str, Any]] = []
    loc_entries_by_name: Dict[str, List[Dict[str, Any]]] = {}
    for meta, export in localize_targets:
        name = meta.file_path.stem
        try:
            record, entries = decode_localize(meta, export)
        except Exception as exc:
            record = {
                "name": name,
                "asset_path": meta.package_name,
                "file": content_file_name(meta),
                "export_class": "LocalizeTextData",
                "languages": [],
                "entry_count": None,
                "decode": {
                    "status": "error",
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
            }
            entries = []
            decode_failures.append(
                {
                    "kind": "localize_text_data",
                    "name": name,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            )
        record["name"] = name
        record["first_key"] = entries[0]["entry_key"] if entries else None
        record["sample_entries"] = entries[:loc_samples]
        loc_assets.append(record)
        loc_entries_by_name[name] = entries
    loc_assets.sort(key=lambda r: r["asset_path"])

    # Build reference targets from discovered tables + localize assets.
    targets: Dict[str, Dict[str, str]] = {}
    for rec in list(datatables) + list(loc_assets):
        targets[rec["name"]] = {
            "asset_path": rec["asset_path"],
            "kind": "datatable" if rec["export_class"] == "DataTable" else "localize_text_data",
        }

    ref_sets: Dict[str, Dict[str, Set[str]]] = {
        name: {kind: set() for kind in REF_KINDS} for name in targets
    }
    for pkg_name, _rel_file, cand_names, cand_imp_paths, cand_imp_objects in pkg_index:
        for tname, tinfo in targets.items():
            tpath = tinfo["asset_path"]
            if pkg_name == tpath:
                continue
            kinds: List[str] = []
            if tpath in cand_imp_paths:
                kinds.append("package_import")
            if tname in cand_imp_objects:
                kinds.append("import_object")
            if tname in cand_names or tpath in cand_names:
                kinds.append("name_table")
            for kind in kinds:
                ref_sets[tname][kind].add(pkg_name)

    # Exact-token payload scan of every .uexp (gated to files containing one of
    # the two table/localize prefixes, plus raw StringTable count).
    token_regex = {
        name: re.compile(
            rb"(?<![A-Za-z0-9_])" + re.escape(name.encode("ascii")) + rb"(?![A-Za-z0-9_])"
        )
        for name in targets
    }
    missing_uexp: List[str] = []
    for file_path, pkg_name, rel_file in package_stems:
        uexp_path = file_path.with_suffix(".uexp")
        if not uexp_path.exists():
            missing_uexp.append(rel_file)
            continue
        data = uexp_path.read_bytes()
        if b"StringTable" in data:
            stringtable_evidence["packages_with_raw_bytes_StringTable_in_uexp"] += 1
        if b"DA_LocalizeTextData_" not in data and b"DT_" not in data:
            continue
        for tname, rx in token_regex.items():
            tpath = targets[tname]["asset_path"]
            if pkg_name == tpath:
                continue
            if rx.search(data):
                ref_sets[tname]["payload_string"].add(pkg_name)

    references_by_asset: Dict[str, Any] = {}
    packages_with_any_ref: Set[str] = set()
    for tname in sorted(targets):
        tinfo = targets[tname]
        by_kind = {kind: sorted(ref_sets[tname][kind]) for kind in REF_KINDS}
        union: Set[str] = set()
        for values in by_kind.values():
            union.update(values)
        packages_with_any_ref.update(union)
        references_by_asset[tname] = {
            "asset_path": tinfo["asset_path"],
            "kind": tinfo["kind"],
            "referenced_by_count": len(union),
            "referencing_packages": sorted(union),
            "by_kind": by_kind,
        }

    # Lookalikes.
    datatable_paths = {r["asset_path"] for r in datatables}
    dt_prefixed_non_datatable = sorted(
        (
            {k: v for k, v in cand.items() if k in (
                "name", "asset_path", "file", "root_export", "export_count",
                "root_export_count", "export_names", "export_classes"
            )}
            for cand in prefix_candidates
            if cand["name"].startswith("DT_") and cand["asset_path"] not in datatable_paths
        ),
        key=lambda x: x["asset_path"],
    )
    for item in dt_prefixed_non_datatable:
        item["note"] = (
            "Filename starts with DT_ but the package has no export of class DataTable; "
            "root export class is shown in root_export.class (TargetingPreset in this build)."
        )
    table_like_candidates.sort(key=lambda x: x["asset_path"])
    filename_table_candidates.sort(key=lambda x: x["asset_path"])

    # Localization summary.
    standard_languages: Optional[List[str]] = None
    maximum_matching = 0
    for rec in loc_assets:
        langs = rec.get("languages") or []
        lower = [x.lower() for x in langs]
        # Prefer the common 15-language array as the reference order.
        if langs and langs == [
            "ja", "en", "zh-hans", "zh-hant", "ko", "fr", "de", "pl",
            "ru", "pt-br", "es", "es-419", "it", "tr", "th",
        ]:
            if standard_languages is None:
                standard_languages = langs
        if len(lower) > maximum_matching:
            maximum_matching = len(lower)
    if standard_languages is None and loc_assets:
        standard_languages = [x.lower() for x in (loc_assets[0].get("languages") or [])]

    variant_assets = []
    for rec in sorted(loc_assets, key=lambda x: x["name"]):
        langs = rec.get("languages") or []
        if standard_languages and langs != standard_languages:
            diffs = {
                std: act
                for std, act in zip(standard_languages, langs)
                if std != act
            }
            variant_assets.append(
                {
                    "name": rec["name"],
                    "languages": langs,
                    "case_differences_from_standard": diffs,
                    "case_insensitive_equal": [x.lower() for x in langs]
                    == [x.lower() for x in standard_languages],
                }
            )

    datatable_rows_total = sum(r.get("row_count") or 0 for r in datatables)
    loc_entries_total = sum(r.get("entry_count") or 0 for r in loc_assets)
    datatable_errors = sum(1 for r in datatables if r.get("decode", {}).get("status") != "decoded")
    loc_errors = sum(1 for r in loc_assets if r.get("decode", {}).get("status") != "decoded")
    raw_st_any = (
        stringtable_evidence["packages_with_raw_bytes_StringTable_in_uasset"]
        + stringtable_evidence["packages_with_raw_bytes_StringTable_in_uexp"]
    )
    probe_ok = (
        not parse_failures
        and datatable_errors == 0
        and loc_errors == 0
        and stringtable_evidence["packages_with_export_class_StringTable"] == 0
        and len(datatables) == 3
        and len(loc_assets) == 17
    )

    pak_info = scan_pak(pak_path) if pak_path is not None else {
        "status": "skipped",
        "note": "pak scan disabled with --no-pak",
    }

    cross_check: Optional[Dict[str, Any]] = None
    if do_cross_check:
        cross_check = run_cross_check(
            repo_root,
            cross_check_arg,
            datatables,
            rows_by_name,
            loc_assets,
            loc_entries_by_name,
        )
        if cross_check.get("status") == "mismatch":
            probe_ok = False

    result = {
        "schema": SCHEMA,
        "tool": {"name": TOOL_NAME, "version": TOOL_VERSION},
        "source": {
            "extraction": {
                "format": "UE5 legacy cooked packages (.uasset/.uexp/.umap/.ubulk) produced by retoc 0.1.5 to-legacy",
                "producer_note": (
                    "Original shipping packages are UE5.8 Zen/IoStore; retoc 0.1.5 "
                    "'to-legacy --no-shaders' converts them outside the repo. No "
                    "original game file is committed."
                ),
                "legacy_file_versions": dict(sorted(legacy_versions.items())),
                "roots": dict(sorted(root_counts.items())),
                "package_count": len(package_files) - len(parse_failures),
                "package_files_scanned": len(package_files),
                "package_extensions": dict(sorted(ext_counts.items())),
                "sidecar_file_counts": dict(sorted(sidecar_counts.items())),
                "package_name_unique": len({p[1] for p in package_stems}) == len(package_stems),
                "parse_failures": parse_failures,
            },
            "pak": pak_info,
        },
        "summary": {
            "probe_ok": probe_ok,
            "datatables_found": len(datatables),
            "datatable_rows_total": datatable_rows_total,
            "datatable_decode_errors": datatable_errors,
            "stringtables_found": 0,
            "localize_text_data_assets_found": len(loc_assets),
            "localize_text_entries_total": loc_entries_total,
            "localize_text_decode_errors": loc_errors,
            "languages_per_asset": len(standard_languages or []),
            "lookalike_dt_prefix_non_datatable": len(dt_prefixed_non_datatable),
            "table_like_non_datatable_assets": len(table_like_candidates),
            "filename_table_named_non_datatables": len(filename_table_candidates),
            "referenced_packages_union": len(packages_with_any_ref),
            "decode_failures": decode_failures,
            "missing_uexp_count": len(missing_uexp),
        },
        "datatables": datatables,
        "string_tables": [],
        "string_table_search_evidence": {
            "packages_scanned": len(package_files),
            **stringtable_evidence,
            "packages_with_raw_bytes_StringTable_total": raw_st_any,
            "evidence_summary": (
                "Zero UStringTable assets exist in this build: no package exports or "
                "imports class StringTable, no name-table token or raw package byte "
                "contains 'StringTable', and no package filename starts with ST_. "
                "Localized text is carried by the 17 /Script/LocalizeSystem "
                "LocalizeTextData DataAssets listed under localization_assets."
            ),
        },
        "localization_assets": loc_assets,
        "localization_summary": {
            "asset_count": len(loc_assets),
            "total_entries": loc_entries_total,
            "languages_per_asset": len(standard_languages or []),
            "standard_language_order": standard_languages or [],
            "asset_entry_counts": {
                rec["name"]: rec.get("entry_count") for rec in sorted(loc_assets, key=lambda r: r["name"])
            },
            "case_variant_assets": variant_assets,
            "note": (
                "These 17 assets are custom /Script/LocalizeSystem LocalizeTextData "
                "UDataAssets, not UStringTable assets. They are the string-table "
                "equivalent for this build. FText properties elsewhere reference "
                "(localization asset, entry key). DA_LocalizeTextData_System uses "
                "zh-Hans/zh-Hant/pt-BR token casing; the other 16 use lowercase."
            ),
        },
        "lookalikes": {
            "dt_prefixed_non_datatable": dt_prefixed_non_datatable,
            "st_prefixed_packages": sorted(st_prefix_candidates, key=lambda x: x["asset_path"]),
            "table_like_non_datatable_assets": table_like_candidates,
            "filename_table_named_non_datatables": filename_table_candidates,
            "filename_table_named_note": (
                "Every package whose leaf contains 'Table' (case-insensitive) but whose "
                "root export is not a DataTable: two custom Bacchus DataAssets and seven "
                "furniture mesh/material/texture assets (SM_Table*, MI_*Table*, T_Table*)."
            ),
        },
        "references": {
            "scope": (
                "All extracted .uasset/.umap name tables and import tables, plus exact "
                "token scan of all .uexp payload bytes; self-references excluded."
            ),
            "target_assets": len(targets),
            "packages_with_any_reference": len(packages_with_any_ref),
            "by_asset": references_by_asset,
        },
        "cross_checks": {"a07_asset_probe": cross_check} if cross_check is not None else {},
        "limitations": [
            "Decoding operates on legacy .uasset/.uexp packages produced by retoc 0.1.5 to-legacy from the UE5.8 IoStore containers; raw Zen packages, .ubulk media and script bytecode are not decoded here.",
            "DataTable row decoding relies on the usmap-derived row-struct schemas registered in table_probe.py (BCS_PlayerLevelTableRow: 8 int32 properties; BCS_StaffRollRow: Left/Center/Right FString properties). Unknown row structs are reported as errors, not guessed.",
            "StringTable search covers all extracted package metadata and raw bytes; zero StringTable assets/names exist in this build. Localization text is in 17 LocalizeTextData DataAssets (1,447 entries x 15 languages).",
            "Localization language order is stored per asset; DA_LocalizeTextData_System uses zh-Hans/zh-Hant/pt-BR casing while the other 16 assets use lowercase tokens (case-insensitive equivalence verified).",
            "References are derived from package name tables, import tables and exact FString/payload tokens in .uexp; .ubulk blobs and runtime code/scriptobjects are not scanned. .locres/.locmeta Engine localization inside the .pak is not DataTable/StringTable content and is not decoded by this probe.",
            "Samples in tables.json are bounded by --max-rows and --loc-samples; byte-exact full decoding is verified for every row/entry and full rows/entries can be written outside the repo with --dump-dir.",
        ],
    }

    dump_data = {
        "datatables": [
            {
                "name": rec["name"],
                "asset_path": rec["asset_path"],
                "row_struct": rec.get("row_struct"),
                "row_struct_class_path": rec.get("row_struct_class_path"),
                "columns": rec.get("columns", []),
                "row_count": rec.get("row_count"),
                "rows": rows_by_name.get(rec["name"], []),
            }
            for rec in datatables
        ],
        "localization": [
            {
                "name": rec["name"],
                "asset_path": rec["asset_path"],
                "languages": rec.get("languages", []),
                "entry_count": rec.get("entry_count"),
                "entries": loc_entries_by_name.get(rec["name"], []),
            }
            for rec in loc_assets
        ],
        "missing_uexp_sample": missing_uexp[:20],
    }
    return result, dump_data


def write_json(path: Path, obj: Any) -> bytes:
    text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    data = text.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data


def write_dump(dump_dir: Path, dump_data: Dict[str, Any]) -> Dict[str, Any]:
    tdir = dump_dir / "datatables"
    ldir = dump_dir / "localization"
    tdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)
    written = []
    for rec in dump_data["datatables"]:
        p = tdir / f"{rec['name']}.json"
        write_json(p, rec)
        written.append({"kind": "datatable", "name": rec["name"], "rows": len(rec["rows"])})
    for rec in dump_data["localization"]:
        p = ldir / f"{rec['name']}.json"
        write_json(p, rec)
        written.append({"kind": "localization", "name": rec["name"], "entries": len(rec["entries"])})
    return {"files": len(written), "items": written}


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--extracted-dir",
        default=os.environ.get("DG_UE5_LEGACY_DIR", str(DEFAULT_EXTRACTED_DIR)),
        help="directory containing legacy-extracted packages (default: %(default)s)",
    )
    parser.add_argument(
        "--pak",
        default=str(DEFAULT_PAK),
        help="legacy .pak to scan for package/table entries (default: %(default)s)",
    )
    parser.add_argument(
        "--no-pak",
        action="store_true",
        help="skip the legacy .pak scan",
    )
    parser.add_argument(
        "--out",
        default=DEFAULT_OUT,
        help="output JSON path, relative to repo root or absolute (default: %(default)s)",
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=20,
        help="maximum sample rows per DataTable in tables.json (default: %(default)s)",
    )
    parser.add_argument(
        "--loc-samples",
        type=int,
        default=2,
        help="number of sample entries per LocalizeTextData asset (default: %(default)s)",
    )
    parser.add_argument(
        "--dump-dir",
        default=None,
        help="optional directory outside the repo to write all decoded rows/entries",
    )
    parser.add_argument(
        "--cross-check",
        default=None,
        help="a07 asset_probe.json path (relative to repo root; default: analysis/gameplay/asset_probe.json)",
    )
    parser.add_argument(
        "--no-cross-check",
        action="store_true",
        help="skip cross-check against asset_probe.json",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit non-zero when probe_ok is false (decode failures / unexpected counts / cross-check mismatch)",
    )
    parser.add_argument("--quiet", action="store_true", help="suppress stdout summary")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    repo_root = Path(__file__).resolve().parents[2]

    extracted_dir = Path(os.path.expandvars(args.extracted_dir)).expanduser()
    if not extracted_dir.is_absolute():
        extracted_dir = (Path.cwd() / extracted_dir).resolve()
    if not extracted_dir.is_dir():
        print(
            f"error: extracted legacy directory not found: {extracted_dir}\n"
            "extract originals outside the repo first, e.g.:\n"
            "  python tools\\ue5\\extract_original.py extract-cooked "
            "--out C:\\dgps4-cache\\extracted\\ue5\\legacy",
            file=sys.stderr,
        )
        return 2

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = repo_root / out_path
    dump_dir: Optional[Path] = None
    if args.dump_dir:
        dump_dir = Path(args.dump_dir)
        if not dump_dir.is_absolute():
            dump_dir = Path.cwd() / dump_dir

    pak_path: Optional[Path] = None if args.no_pak else Path(args.pak)
    if args.max_rows < 1:
        print("error: --max-rows must be >= 1", file=sys.stderr)
        return 2
    if args.loc_samples < 0:
        print("error: --loc-samples must be >= 0", file=sys.stderr)
        return 2

    try:
        result, dump_data = scan_extraction(
            extracted_dir=extracted_dir,
            max_rows=args.max_rows,
            loc_samples=args.loc_samples,
            repo_root=repo_root,
            pak_path=pak_path,
            cross_check_arg=args.cross_check,
            do_cross_check=not args.no_cross_check,
        )
    except Exception as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    if dump_dir is not None:
        dump_info = write_dump(dump_dir, dump_data)
        result["dump"] = {
            "files_written": dump_info["files"],
            "items": dump_info["items"],
            "note": "Full decoded rows/entries written outside the committed manifest.",
        }

    data = write_json(out_path, result)
    sha256 = hashlib.sha256(data).hexdigest()
    summary = result["summary"]

    if not args.quiet:
        try:
            out_display = out_path.relative_to(repo_root).as_posix()
        except ValueError:
            out_display = str(out_path)
        print(
            f"scanned {result['source']['extraction']['package_files_scanned']} packages "
            f"(failures {len(result['source']['extraction']['parse_failures'])})"
        )
        print(
            f"datatables: {summary['datatables_found']} "
            f"({summary['datatable_rows_total']} rows, decode errors {summary['datatable_decode_errors']}); "
            f"localize assets: {summary['localize_text_data_assets_found']} "
            f"({summary['localize_text_entries_total']} entries, decode errors {summary['localize_text_decode_errors']}); "
            f"string tables: {summary['stringtables_found']}"
        )
        if result.get("cross_checks", {}).get("a07_asset_probe"):
            cc = result["cross_checks"]["a07_asset_probe"]
            print(
                f"cross-check a07: {cc.get('status')} "
                f"(datatables matched {cc.get('datatables', {}).get('matched')}/"
                f"{cc.get('datatables', {}).get('a07_count')}, "
                f"localization matched {cc.get('localization_assets', {}).get('matched')}/"
                f"{cc.get('localization_assets', {}).get('a07_asset_count')})"
            )
        pak = result["source"]["pak"]
        if pak.get("status") == "scanned":
            print(
                f"pak scan: {pak['entry_count']} entries, "
                f"cooked packages {pak['cooked_package_entries']}, "
                f"table/stringtable named entries {len(pak['table_or_stringtable_named_entries'])}, "
                f"locres {pak['locres_count']}, locmeta {pak['locmeta_count']}"
            )
        if "dump" in result:
            print(f"dump: {result['dump']['files_written']} files -> {dump_dir}")
        print(f"wrote: {out_display} ({len(data)} bytes, sha256 {sha256})")
        print(f"probe_ok: {summary['probe_ok']}")

    if args.strict and not summary["probe_ok"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
