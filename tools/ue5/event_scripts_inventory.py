#!/usr/bin/env python3
"""Inventory /Game/Bacchus/EventScript and related event assets from the retail
UE5 IoStore containers.

Reads the original game files only (never modifies them) and writes a compact,
deterministic JSON inventory:

  analysis/gameplay/event_scripts.json

Parsed directly from the cooked containers:
  * IoStore v8 .utoc / .ucas directory index and blocks
  * Oodle block decompression through the public oo2core runtime (ctypes)
  * global.utoc / global.ucas script-object names (class resolution)
  * Zen package name maps, imports, exports and serial payloads
  * CBS_ScriptAsset command ordering (root export array of export refs)
  * FString/FName readable strings inside export payloads
  * DA_LocalizeTextData_Event (15 languages, 200 entries)

Usage:
  python tools/ue5/event_scripts_inventory.py ^
      --game-dir C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK ^
      --oodle-dll C:\\dgps4-cache\\third_party\\oodle\\oo2core_win64.dll ^
      --output analysis/gameplay/event_scripts.json

The Oodle DLL is a public third-party runtime and is intentionally NOT stored
in this repository. Pass --oodle-dll or set OO2CORE_DLL (or OODLE_DLL).
"""

from __future__ import annotations

import argparse
import collections
import ctypes
import hashlib
import json
import os
import re
import struct
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

IOSTORE_MAGIC = b"-==--==--==--==-"
LOCALIZATION_ASSET_PATH = "/Game/Bacchus/Text/DA_LocalizeTextData_Event"
GLOBAL_SCRIPT_ROOT_CLASS = "/Script/ChobiScript::CBS_ScriptAsset"
NULL_INDEX = 0xFFFFFFFFFFFFFFFF
EXPORT_REF_MASK = (1 << 62) - 1
EVENT_KEY_RE = re.compile(r"^(EVE|SYS|BAR|BATTLE|END|PAST|EPILOGUE)_[A-Za-z0-9_]+$")
LOCALIZATION_KEY_RE = re.compile(r"^EVE_[A-Za-z0-9_]+$")


# ---------------------------------------------------------------------------
# Oodle
# ---------------------------------------------------------------------------


class OodleDecompressor:
    def __init__(self, dll_path: str):
        if not dll_path or not os.path.isfile(dll_path):
            raise FileNotFoundError(
                "Oodle runtime DLL not found. Pass --oodle-dll <path> or set "
                "OO2CORE_DLL. The DLL is not committed to this repository. "
                "Checked: %r" % (dll_path,)
            )
        self.path = dll_path
        self.dll = ctypes.CDLL(dll_path)
        fn = self.dll.OodleLZ_Decompress
        fn.restype = ctypes.c_ssize_t
        fn.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_ssize_t,
            ctypes.c_int,
        ]
        self._fn = fn

    def decompress(self, src: bytes, uncompressed_size: int) -> bytes:
        src_buf = ctypes.create_string_buffer(src, len(src))
        dst_buf = ctypes.create_string_buffer(uncompressed_size)
        got = self._fn(
            src_buf,
            len(src),
            dst_buf,
            uncompressed_size,
            1,      # fuzz safe
            0,      # verbosity
            0,      # thread phase? (unused by OodleLZ_Decompress)
            None,   # decode buffer base (not used for whole-buffer decode)
            0,      # decode buffer size
            None,
            None,
            None,
            0,      # callback context
            3,      # OodleLZ_FuzzSafe_Yes / decode thread phase
        )
        if got != uncompressed_size:
            raise RuntimeError(
                "OodleLZ_Decompress failed: got=%r expected=%d compressed=%d"
                % (got, uncompressed_size, len(src))
            )
        return dst_buf.raw[:uncompressed_size]


# ---------------------------------------------------------------------------
# IoStore v8 reader
# ---------------------------------------------------------------------------


class IoStoreContainer:
    """Minimal read-only UE5 IoStore (.utoc/.ucas) parser."""

    def __init__(self, utoc_path: str, ucas_path: str, oodle: Optional[OodleDecompressor]):
        self.utoc_path = utoc_path
        self.ucas_path = ucas_path
        self.oodle = oodle
        with open(utoc_path, "rb") as f:
            d = f.read()
        if d[:16] != IOSTORE_MAGIC:
            raise ValueError("bad IoStore magic in %s" % utoc_path)
        self.version = d[16]
        if self.version != 8:
            raise ValueError("unsupported IoStore version %d in %s" % (self.version, utoc_path))
        (
            self.header_size,
            self.toc_count,
            self.cbe_count,
            self.cbe_size,
            self.cm_count,
            self.cm_len,
            self.block_size,
            self.dir_size,
            self.part_count,
        ) = struct.unpack_from("<9I", d, 20)
        self.flags = d[80]
        self.enc_method = d[81]
        self.seeds_count = struct.unpack_from("<I", d, 84)[0]
        self.wo_hash_count = struct.unpack_from("<I", d, 96)[0]
        if self.enc_method != 0 or self.flags not in (0, 9):
            # Flags 9 is observed for the main cooked container (indexed);
            # global.utoc uses 0 and has no directory index.
            pass

        pos = self.header_size
        self.chunk_ids: List[Tuple[int, int, int]] = []
        for _ in range(self.toc_count):
            b = d[pos : pos + 12]
            pos += 12
            cid = struct.unpack_from("<Q", b, 0)[0]
            self.chunk_ids.append((cid, b[8] | (b[9] << 8), b[11]))
        self.offsets: List[Tuple[int, int]] = []
        for _ in range(self.toc_count):
            b = d[pos : pos + 10]
            pos += 10
            self.offsets.append(
                (int.from_bytes(b[0:5], "big"), int.from_bytes(b[5:10], "big"))
            )
        pos += 4 * self.seeds_count
        pos += 4 * self.wo_hash_count
        self.blocks: List[Tuple[int, int, int, int]] = []
        for _ in range(self.cbe_count):
            ocs, usm = struct.unpack_from("<QI", d, pos)
            pos += 12
            self.blocks.append(
                (
                    ocs & ((1 << 40) - 1),     # physical offset in .ucas
                    (ocs >> 40) & 0xFFFFFF,    # compressed size
                    usm & 0xFFFFFF,            # uncompressed size
                    (usm >> 24) & 0xFF,        # method index (0 raw, 1 Oodle)
                )
            )
        self.compression_methods = [
            d[pos + i * self.cm_len : pos + (i + 1) * self.cm_len].rstrip(b"\0").decode("utf-8", "replace")
            for i in range(self.cm_count)
        ]
        pos += self.cm_count * self.cm_len
        self.dir_start = pos
        self.entries: List[Tuple[str, int]] = []
        self.mount = ""
        if self.dir_size > 0:
            self._parse_directory(d[pos : pos + self.dir_size])
        self._ucas = open(ucas_path, "rb")
        self._block_cache: "collections.OrderedDict[int, bytes]" = collections.OrderedDict()
        self._cache_limit = 192

    def close(self) -> None:
        try:
            self._ucas.close()
        except Exception:
            pass

    def _parse_directory(self, d: bytes) -> None:
        def rd_fstring(p: int) -> Tuple[str, int]:
            n = struct.unpack_from("<i", d, p)[0]
            p += 4
            if n >= 0:
                s = d[p : p + n].decode("utf-8", "replace")
                p += n
            else:
                n = -n
                s = d[p : p + 2 * n].decode("utf-16le", "replace")
                p += 2 * n
            return s.rstrip("\0"), p

        p = 0
        mount, p = rd_fstring(p)
        self.mount = mount
        ndir = struct.unpack_from("<I", d, p)[0]
        p += 4
        dirs = [struct.unpack_from("<4I", d, p + i * 16) for i in range(ndir)]
        p += ndir * 16
        nfile = struct.unpack_from("<I", d, p)[0]
        p += 4
        files = [struct.unpack_from("<3I", d, p + i * 12) for i in range(nfile)]
        p += nfile * 12
        nstr = struct.unpack_from("<I", d, p)[0]
        p += 4
        strs = []
        for _ in range(nstr):
            s, p = rd_fstring(p)
            strs.append(s)
        self.str_names = strs
        inv = 0xFFFFFFFF
        entries: List[Tuple[str, int]] = []

        def walk(di: int, prefix: str) -> None:
            name_idx, first_child, next_sib, first_file = dirs[di]
            if name_idx != inv:
                nm = strs[name_idx]
                if nm:
                    prefix = prefix + nm + "/"
            if first_file != inv:
                f = first_file
                while f != inv:
                    fn, nextf, ud = files[f]
                    entries.append((prefix + strs[fn], ud))
                    f = nextf
            c = first_child
            while c != inv:
                walk(c, prefix)
                c = dirs[c][2]

        walk(0, mount)
        self.entries = entries

    def read_chunk(self, offset: int, length: int) -> bytes:
        if length == 0:
            return b""
        bs = self.block_size
        first = offset // bs
        last = (offset + length + bs - 1) // bs - 1
        if last >= len(self.blocks):
            raise ValueError(
                "chunk range beyond block table: blocks %d..%d of %d"
                % (first, last, len(self.blocks))
            )
        out = bytearray()
        for bi in range(first, last + 1):
            block = self._block_cache.get(bi)
            if block is None:
                phys, csize, usize, method = self.blocks[bi]
                self._ucas.seek(phys)
                raw = self._ucas.read(csize)
                if len(raw) != csize:
                    raise IOError("short read from %s block %d" % (self.ucas_path, bi))
                if method == 0:
                    block = raw[:usize]
                elif method == 1:
                    if self.oodle is None:
                        raise RuntimeError("Oodle block %d requires an Oodle runtime DLL" % bi)
                    block = self.oodle.decompress(raw, usize)
                else:
                    raise ValueError("unsupported IoStore block method %d at block %d" % (method, bi))
                if len(block) != usize:
                    raise ValueError("block %d uncompressed size mismatch" % bi)
                self._block_cache[bi] = block
                if len(self._block_cache) > self._cache_limit:
                    self._block_cache.popitem(last=False)
            else:
                self._block_cache.move_to_end(bi)
            out += block
        in_block = offset % bs
        return bytes(out[in_block : in_block + length])

    def read_entry(self, ud: int) -> bytes:
        offset, length = self.offsets[ud]
        return self.read_chunk(offset, length)

    def file_map(self) -> Dict[str, int]:
        return {path: ud for path, ud in self.entries}


# ---------------------------------------------------------------------------
# Global script objects (class name resolution)
# ---------------------------------------------------------------------------


def parse_zen_name_batch(data: bytes, pos: int) -> Tuple[List[str], int]:
    num, _nbytes = struct.unpack_from("<iI", data, pos)
    pos += 8
    if num < 0 or num > 2_000_000:
        raise ValueError("implausible name count %d at 0x%x" % (num, pos - 8))
    pos += 8 + 8 * num  # hash version u64 + num hashes u64
    headers_pos = pos
    pos += 2 * num
    out: List[str] = []
    for i in range(num):
        b0 = data[headers_pos + 2 * i]
        b1 = data[headers_pos + 2 * i + 1]
        length = ((b0 & 0x7F) << 8) + b1
        if b0 & 0x80:
            s = data[pos : pos + 2 * length].decode("utf-16le", "replace")
            pos += 2 * length
        else:
            s = data[pos : pos + length].decode("latin1", "replace")
            pos += length
        out.append(s)
    return out, pos


class GlobalScriptObjects:
    """Names and package-index map from global.utoc/global.ucas."""

    def __init__(self, pak_dir: str, oodle: Optional[OodleDecompressor]):
        utoc = os.path.join(pak_dir, "global.utoc")
        ucas = os.path.join(pak_dir, "global.ucas")
        self.container = IoStoreContainer(utoc, ucas, oodle)
        # global.utoc has one chunk (offset 0, length = logical object stream)
        offset, length = self.container.offsets[0]
        data = self.container.read_chunk(offset, length)
        self.data_length = len(data)
        names, pos = parse_zen_name_batch(data, 0)
        self.names = names
        nso = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if nso > 2_000_000 or pos + nso * 32 > len(data) + 16:
            raise ValueError("implausible global script object count %d" % nso)
        self.object_count = nso
        self.by_gi: Dict[int, Tuple[int, int, int]] = {}
        for i in range(nso):
            ni, ne, gi, oi, _ci = struct.unpack_from("<IIQQQ", data, pos + i * 32)
            self.by_gi[gi] = (ni, ne, oi)
        self._cache: Dict[int, str] = {NULL_INDEX: ""}

    def name_for(self, gi: int, depth: int = 0) -> str:
        cached = self._cache.get(gi)
        if cached is not None:
            return cached
        if depth > 24:
            return "<cycle:%016x>" % gi
        e = self.by_gi.get(gi)
        if e is None:
            r = "<%016x>" % gi
        else:
            ni, ne, oi = e
            base = self.names[ni & 0x3FFFFFFF]
            if ne:
                base += "_%d" % (ne - 1)
            parent = self.name_for(oi, depth + 1) if oi != NULL_INDEX else ""
            r = (parent + "::" + base) if parent else base
        self._cache[gi] = r
        return r


# ---------------------------------------------------------------------------
# Package parsing
# ---------------------------------------------------------------------------


def parse_package(data: bytes) -> Dict[str, Any]:
    if len(data) < 0x3C:
        raise ValueError("package too small")
    # 0x00 has_versioning_info (u32), 0x04 header_size
    _bhv, header_size = struct.unpack_from("<II", data, 0)
    pkg_name_idx, pkg_name_extra = struct.unpack_from("<II", data, 8)
    package_flags, cooked_header_size = struct.unpack_from("<II", data, 0x10)
    (
        iphe,
        imp_off,
        exp_off,
        bundle_off,
        dep_h,
        dep_e,
        ipn_off,
        cell_imp,
        cell_exp,
    ) = struct.unpack_from("<9i", data, 0x18)
    if not (0x3C <= header_size <= len(data)):
        raise ValueError("bad header size %d for package len %d" % (header_size, len(data)))
    names, names_end = parse_zen_name_batch(data, 0x3C)
    if names_end > header_size:
        raise ValueError("name map ends after header: 0x%x > 0x%x" % (names_end, header_size))
    if not (0 <= imp_off <= exp_off <= bundle_off <= len(data)):
        raise ValueError("bad import/export offsets")
    import_count = (exp_off - imp_off) // 8
    export_count = (bundle_off - exp_off) // 72
    imports = [struct.unpack_from("<Q", data, imp_off + 8 * i)[0] for i in range(import_count)]
    exports = []
    for i in range(export_count):
        so, ss, oni, one, outer, cls, sup, tmpl, pub, oflags, ff = struct.unpack_from(
            "<QQIIQQQQQIB", data, exp_off + 72 * i
        )
        on = names[oni] if oni < len(names) else "?%d" % oni
        if one:
            on += "_%d" % (one - 1)
        exports.append(
            {
                "i": i,
                "name": on,
                "so": so,
                "ss": ss,
                "outer": outer,
                "cls": cls,
                "sup": sup,
                "tmpl": tmpl,
                "pub": pub,
                "oflags": oflags,
            }
        )
    # Package name from name map
    pkg_display = names[pkg_name_idx] if pkg_name_idx < len(names) else "?%d" % pkg_name_idx
    if pkg_name_extra:
        pkg_display += "_%d" % (pkg_name_extra - 1)
    return {
        "header_size": header_size,
        "package_flags": package_flags,
        "cooked_header_size": cooked_header_size,
        "name_map_count": len(names),
        "names": names,
        "iphe": iphe,
        "imp_off": imp_off,
        "exp_off": exp_off,
        "bundle_off": bundle_off,
        "dep_h": dep_h,
        "dep_e": dep_e,
        "ipn_off": ipn_off,
        "cell_imp": cell_imp,
        "cell_exp": cell_exp,
        "imports": imports,
        "exports": exports,
        "package_name": pkg_display,
        "public_hashes": [
            struct.unpack_from("<Q", data, iphe + 8 * i)[0] for i in range(import_count)
        ],
    }


def parse_imported_package_names(data: bytes, p: Dict[str, Any]) -> Tuple[List[str], Dict[str, Any]]:
    off = p["ipn_off"]
    h = p["header_size"]
    if not (0 < off < h):
        return [], {"segment_size": 0}
    seg = data[off:h]
    meta: Dict[str, Any] = {"segment_size": len(seg)}
    if len(seg) >= 8:
        cnt, total = struct.unpack_from("<II", seg, 0)
        meta["declared_count"] = cnt
        meta["declared_total_length"] = total
    # Paths are stored concatenated after a small header/hash table. Split at
    # every /Game/ boundary and stop each string at a non-path byte (NUL etc.).
    paths = [
        m.group(0).decode("utf-8", "replace")
        for m in re.finditer(rb"/Game/(?:(?!/Game/)[A-Za-z0-9_/.\-])+", seg)
    ]
    meta["parsed_paths"] = len(paths)
    return paths, meta


def resolve_class_value(
    raw: int,
    p: Dict[str, Any],
    pkg: Dict[str, Any],
    imported_pkg_names: Sequence[str],
) -> Dict[str, Any]:
    """Resolve an export class package index into a readable object path."""
    if raw == NULL_INDEX:
        return {"raw": "0xffffffffffffffff", "kind": "null", "name": None, "path": None}
    typ = raw >> 62
    val = raw & EXPORT_REF_MASK
    if typ == 0:
        idx = val
        exps = p["exports"]
        if idx < len(exps):
            e = exps[idx]
            return {
                "raw": "0x%016x" % raw,
                "kind": "local_export",
                "export_index": idx,
                "name": e["name"],
                "path": pkg["asset_path"] + ":" + e["name"],
            }
        return {"raw": "0x%016x" % raw, "kind": "local_export", "export_index": idx, "name": "<invalid>", "path": None}
    if typ == 1:
        full = pkg["global_names"].name_for(raw) if pkg.get("global_names") is not None else "<unresolved>"
        # global names use :: separators; convert to UE object path form.
        path = full.replace("::", ".")
        short = full.split("::")[-1] if full else ""
        return {"raw": "0x%016x" % raw, "kind": "script_import", "name": short, "path": path}
    if typ == 2:
        pkg_idx = (val >> 32) & 0x3FFFFFFF
        hash_idx = val & 0xFFFFFFFF
        ppath = imported_pkg_names[pkg_idx] if pkg_idx < len(imported_pkg_names) else None
        if ppath:
            base = ppath.rsplit("/", 1)[-1]
            cname = base + "_C"
            cpath = ppath + "." + cname
        else:
            cname = "pkg_%d_hash_%d" % (pkg_idx, hash_idx)
            cpath = None
        return {
            "raw": "0x%016x" % raw,
            "kind": "package_import",
            "package_index": pkg_idx,
            "public_export_hash_index": hash_idx,
            "package_path": ppath,
            "name": cname,
            "path": cpath,
        }
    return {"raw": "0x%016x" % raw, "kind": "unknown_type_3", "name": None, "path": None}


def resolve_import_value(
    raw: int,
    pkg: Dict[str, Any],
    imported_pkg_names: Sequence[str],
) -> Dict[str, Any]:
    if raw == NULL_INDEX:
        return {"kind": "null"}
    typ = raw >> 62
    val = raw & EXPORT_REF_MASK
    if typ == 1:
        full = pkg["global_names"].name_for(raw) if pkg.get("global_names") is not None else "<unresolved>"
        return {"kind": "script_import", "name": full.replace("::", ".")}
    if typ == 2:
        pkg_idx = (val >> 32) & 0x3FFFFFFF
        return {
            "kind": "package_import",
            "package_index": pkg_idx,
            "package_path": imported_pkg_names[pkg_idx] if pkg_idx < len(imported_pkg_names) else None,
            "public_export_hash_index": val & 0xFFFFFFFF,
        }
    if typ == 0:
        return {"kind": "local_export", "export_index": val}
    return {"kind": "unknown"}


# ---------------------------------------------------------------------------
# String extraction
# ---------------------------------------------------------------------------


def extract_fstrings(payload: bytes) -> List[Dict[str, Any]]:
    """Extract length-prefixed UE FString values from a binary payload."""
    out: List[Dict[str, Any]] = []
    n = len(payload)
    i = 0
    while i + 4 <= n:
        ln = struct.unpack_from("<i", payload, i)[0]
        if 1 <= ln <= n - i - 4:
            raw = payload[i + 4 : i + 4 + ln]
            if raw.endswith(b"\0") and len(raw) >= 2:
                body = raw[:-1]
                if all((32 <= c < 127 or c in (9, 10, 13)) for c in body) and sum(
                    chr(c).isalnum() for c in body
                ) >= 2:
                    out.append({"offset": i, "encoding": "ascii", "text": body.decode("ascii")})
                    i += 4 + ln
                    continue
        elif -ln >= 2 and (-ln) * 2 <= n - i - 4:
            nb = (-ln) * 2
            raw = payload[i + 4 : i + 4 + nb]
            if raw.endswith(b"\0\0"):
                try:
                    s = raw[:-2].decode("utf-16le")
                except UnicodeDecodeError:
                    s = None
                if s and all(32 <= ord(c) < 127 or c in "\t\n\r" for c in s) and sum(
                    c.isalnum() for c in s
                ) >= 2:
                    out.append({"offset": i, "encoding": "utf16le", "text": s})
                    i += 4 + nb
                    continue
        i += 1
    return out


def is_readable_run(s: str) -> bool:
    if len(s) < 4:
        return False
    if not any(c.isalpha() for c in s):
        return False
    good = sum(1 for c in s if c.isalnum() or c in " _-./:'\"()!?,&+[]#%")
    return good >= int(0.8 * len(s))


def extract_readable_runs(payload: bytes, limit: int = 6000) -> List[str]:
    """ASCII + UTF-16LE printable runs (used for non-script data payloads)."""
    out: List[str] = []
    seen = set()
    for m in re.finditer(rb"[\x20-\x7e]{4,}", payload):
        s = m.group(0).decode("ascii")
        if is_readable_run(s) and s not in seen:
            seen.add(s)
            out.append(s)
            if len(out) >= limit:
                return out
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){4,}", payload):
        try:
            s = m.group(0).decode("utf-16le")
        except UnicodeDecodeError:
            continue
        if is_readable_run(s) and s not in seen:
            seen.add(s)
            out.append(s)
            if len(out) >= limit:
                return out
    return out


# ---------------------------------------------------------------------------
# Localization data asset
# ---------------------------------------------------------------------------


def read_fstring_auto(data: bytes, pos: int) -> Tuple[str, int]:
    if pos + 4 > len(data):
        raise ValueError("truncated FString length at 0x%x" % pos)
    ln = struct.unpack_from("<i", data, pos)[0]
    pos += 4
    if ln > 0:
        raw = data[pos : pos + ln]
        if len(raw) != ln:
            raise ValueError("truncated ASCII FString at 0x%x" % (pos - 4))
        s = raw[:-1].decode("utf-8", "replace") if raw.endswith(b"\0") else raw.decode("utf-8", "replace")
        pos += ln
    elif ln < 0:
        nb = -ln * 2
        raw = data[pos : pos + nb]
        if len(raw) != nb:
            raise ValueError("truncated UTF-16 FString at 0x%x" % (pos - 4))
        s = raw[:-2].decode("utf-16le", "replace") if raw.endswith(b"\0\0") else raw.decode("utf-16le", "replace")
        pos += nb
    else:
        s = ""
    return s, pos


def parse_localization_payload(payload: bytes) -> Dict[str, Any]:
    pos = 0
    tag0 = struct.unpack_from("<H", payload, pos)[0]
    pos += 2
    if tag0 != 0x0501:
        raise ValueError("unexpected localization header tag 0x%04x" % tag0)
    nlang = struct.unpack_from("<I", payload, pos)[0]
    pos += 4
    languages = []
    for _ in range(nlang):
        s, pos = read_fstring_auto(payload, pos)
        languages.append(s)
    nentries = struct.unpack_from("<I", payload, pos)[0]
    pos += 4
    entries: List[Tuple[str, List[str]]] = []
    tags = collections.Counter()
    for _ in range(nentries):
        tag = struct.unpack_from("<H", payload, pos)[0]
        pos += 2
        tags["0x%04x" % tag] += 1
        if tag != 0x0500:
            raise ValueError("unexpected localization entry tag 0x%04x" % tag)
        key, pos = read_fstring_auto(payload, pos)
        cnt = struct.unpack_from("<I", payload, pos)[0]
        pos += 4
        vals = []
        for _ in range(cnt):
            v, pos = read_fstring_auto(payload, pos)
            vals.append(v)
        entries.append((key, vals))
    trailing = payload[pos:]
    return {
        "header_tag": "0x%04x" % tag0,
        "entry_tag_counts": dict(tags),
        "languages": languages,
        "entries": entries,
        "trailing_bytes_hex": trailing.hex(),
        "parsed_bytes": pos,
        "payload_size": len(payload),
    }


# ---------------------------------------------------------------------------
# Asset path helpers
# ---------------------------------------------------------------------------


def normalize_container_entry(entry_path: str) -> Optional[Tuple[str, str, str]]:
    """Return (asset_path, container_path, extension) for a main-container path."""
    p = entry_path
    if p.startswith("../../../"):
        p = p[len("../../../") :]
    marker = "/Content/"
    if marker not in p:
        return None
    after = p.split(marker, 1)[1]
    if not after.startswith("Bacchus/"):
        return None
    ext = os.path.splitext(after)[1].lower()
    if ext not in (".uasset", ".umap"):
        return None
    asset_path = "/Game/" + after[: -len(ext)]
    return asset_path, p, ext


def is_selected_event_asset(asset_path: str) -> bool:
    base = asset_path.rsplit("/", 1)[-1]
    return (
        "/EventScript/" in asset_path
        or "/Movie/Event/" in asset_path
        or "Event" in base
        or "EventScript" in base
    )


def short_class(class_path: Optional[str], fallback: str = "?") -> str:
    if not class_path:
        return fallback
    if "::" in class_path:
        return class_path.split("::")[-1]
    if "." in class_path:
        return class_path.rsplit(".", 1)[-1]
    return class_path


def localization_group_for_key(key: str) -> str:
    m = re.match(r"^EVE_END(\d+)_", key)
    if m:
        return "END" + m.group(1)
    m = re.match(r"^EVE_CHALLENGE_(\d+)_", key)
    if m:
        return "CHALLENGE_" + m.group(1)
    m = re.match(r"^EVE_(\d{3})_", key)
    if m:
        return m.group(1)
    m = re.match(r"^EVE_DEMO_END", key)
    if m:
        return "DEMO_END"
    m = re.match(r"^EVE_(GoddessFragment)", key)
    if m:
        return m.group(1)
    return "OTHER"


# ---------------------------------------------------------------------------
# Main inventory
# ---------------------------------------------------------------------------


def build_inventory(game_dir: str, oodle_dll: str) -> Dict[str, Any]:
    pak_dir = os.path.join(game_dir, "Content", "Paks")
    main_base = "PUKEY_GODDESS_SHOT_TRICK-Windows"
    utoc_path = os.path.join(pak_dir, main_base + ".utoc")
    ucas_path = os.path.join(pak_dir, main_base + ".ucas")
    global_utoc = os.path.join(pak_dir, "global.utoc")
    global_ucas = os.path.join(pak_dir, "global.ucas")
    for req in (utoc_path, ucas_path, global_utoc, global_ucas):
        if not os.path.isfile(req):
            raise FileNotFoundError("missing original container file: %s" % req)

    oodle = OodleDecompressor(oodle_dll)
    main = IoStoreContainer(utoc_path, ucas_path, oodle)
    global_objs = GlobalScriptObjects(pak_dir, oodle)

    def sha256_file(path: str) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while True:
                b = f.read(1024 * 1024)
                if not b:
                    break
                h.update(b)
        return h.hexdigest()

    # Select files deterministically.
    selected: List[Tuple[str, str, str, str, int]] = []
    for entry_path, ud in main.entries:
        norm = normalize_container_entry(entry_path)
        if norm is None:
            continue
        asset_path, container_path, ext = norm
        if not is_selected_event_asset(asset_path):
            continue
        cid, _ci, ctype = main.chunk_ids[ud]
        if ctype != 1:
            continue
        selected.append((asset_path, container_path, ext, entry_path, ud))
    selected.sort(key=lambda x: (0 if "/EventScript/" in x[0] else 1, x[0]))

    assets: List[Dict[str, Any]] = []
    parsed_meta: Dict[str, Dict[str, Any]] = {}
    loc_raw_payload: Optional[bytes] = None

    for asset_path, container_path, ext, entry_path, ud in selected:
        offset, length = main.offsets[ud]
        chunk_id, chunk_index, chunk_type = main.chunk_ids[ud]
        data = main.read_entry(ud)
        p = parse_package(data)
        header_size = p["header_size"]
        names = p["names"]
        ipaths, ipn_meta = parse_imported_package_names(data, p)
        ctx = {"asset_path": asset_path, "global_names": global_objs}
        # Resolve classes for all exports and imports.
        exports_resolved = []
        for e in p["exports"]:
            cres = resolve_class_value(e["cls"], p, ctx, ipaths)
            outer = e["outer"]
            outer_idx = (outer & EXPORT_REF_MASK) if (outer >> 62) == 0 and outer != NULL_INDEX else None
            payload = data[header_size + e["so"] : header_size + e["so"] + e["ss"]]
            exports_resolved.append(
                {
                    "export_index": e["i"],
                    "name": e["name"],
                    "class_name": cres["name"],
                    "class_path": cres["path"],
                    "class_raw": cres["raw"],
                    "class_kind": cres["kind"],
                    "class_package_path": cres.get("package_path"),
                    "outer_export_index": outer_idx,
                    "serial_offset": e["so"],
                    "serial_size": e["ss"],
                    "public_export_hash": "0x%016x" % e["pub"],
                    "payload": payload,
                }
            )
        roots = [e for e in exports_resolved if e["outer_export_index"] is None]
        root = None
        # Prefer the CBS_ScriptAsset root when present.
        for e in roots:
            if e["class_name"] == "CBS_ScriptAsset":
                root = e
                break
        if root is None:
            base = asset_path.rsplit("/", 1)[-1]
            for e in roots:
                if e["name"] == base or e["name"].startswith(base):
                    root = e
                    break
        if root is None and roots:
            root = roots[0]

        is_script = bool(root and root["class_name"] == "CBS_ScriptAsset")
        root_cls = root["class_name"] if root else None
        if root is not None and asset_path == LOCALIZATION_ASSET_PATH:
            loc_raw_payload = root["payload"]

        # References from name map + imported-package-name table.
        name_refs: List[str] = []
        for n in names:
            if (n.startswith("/Game/") or n.startswith("/Script/")) and n != asset_path:
                if n not in name_refs:
                    name_refs.append(n)
        pkg_refs: List[str] = []
        for n in name_refs:
            if n.startswith("/Game/") and n not in pkg_refs:
                pkg_refs.append(n)
        for n in ipaths:
            if n != asset_path and n not in pkg_refs:
                pkg_refs.append(n)
        script_refs = [n for n in name_refs if n.startswith("/Script/")]

        imports_resolved = []
        for idx, raw in enumerate(p["imports"], 1):
            r = resolve_import_value(raw, p, ipaths)
            r["index"] = idx
            r["raw"] = "0x%016x" % raw
            imports_resolved.append(r)

        asset_entry: Dict[str, Any] = {
            "asset_path": asset_path,
            "scope": "event_script" if "/EventScript/" in asset_path else "related_event_asset",
            "container_path": container_path,
            "container_extension": ext,
            "container_chunk": {
                "chunk_id": "0x%016x" % chunk_id,
                "index": chunk_index,
                "type": chunk_type,
                "logical_offset": offset,
                "logical_length": length,
            },
            "package_size": len(data),
            "package_sha256": hashlib.sha256(data).hexdigest(),
            "package_flags": p["package_flags"],
            "package_name": p["package_name"],
            "name_map_count": len(names),
            "names": names,
            "root_export": None,
            "root_exports": [
                {"export_index": e["export_index"], "name": e["name"], "class_name": e["class_name"], "class_path": e["class_path"]}
                for e in roots
            ],
            "referenced_package_names": ipaths,
            "references": {
                "package_paths": pkg_refs,
                "script_module_paths": script_refs,
            },
            "imported_package_names_table": ipn_meta,
        }
        if "/EventScript/" in asset_path:
            rel_es = asset_path.split("/EventScript/", 1)[1]
            asset_entry["event_script_relative_path"] = rel_es
            asset_entry["event_script_directory"] = rel_es.rsplit("/", 1)[0] if "/" in rel_es else ""
            asset_entry["event_script_category"] = rel_es.split("/", 1)[0]
        if root:
            asset_entry["root_export"] = {
                "export_index": root["export_index"],
                "name": root["name"],
                "class_name": root["class_name"],
                "class_path": root["class_path"],
                "class_raw": root["class_raw"],
                "serial_size": root["serial_size"],
            }
            asset_entry["kind"] = (
                "event_script"
                if is_script
                else short_class(root["class_path"], root["class_name"] or "unknown")
            )
        else:
            asset_entry["kind"] = "no_root_export"

        if is_script and root is not None:
            rp = root["payload"]
            order_indices: List[int] = []
            order_error = None
            if len(rp) >= 6:
                count = struct.unpack_from("<i", rp, 2)[0]
                if 0 <= count <= 100000 and 6 + 4 * count <= len(rp):
                    raw_vals = list(struct.unpack_from("<%di" % count, rp, 6))
                    valid = all(1 <= v <= len(p["exports"]) and (v - 1) != root["export_index"] for v in raw_vals)
                    unique = len(set(raw_vals)) == len(raw_vals)
                    if valid and unique:
                        order_indices = [v - 1 for v in raw_vals]
                    else:
                        order_error = "invalid root export order array (valid=%s unique=%s)" % (valid, unique)
                else:
                    order_error = "root payload too short for declared command count %d" % count
            else:
                order_error = "root payload too short"
            order_pos_by_idx = {idx: pos for pos, idx in enumerate(order_indices)}
            exports_out = []
            loc_keys_asset = []
            for e in exports_resolved:
                payload = e["payload"]
                strings_from_payload = [x["text"] for x in extract_fstrings(payload)]
                keys = [s for s in strings_from_payload if LOCALIZATION_KEY_RE.match(s)]
                for k in keys:
                    if k not in loc_keys_asset:
                        loc_keys_asset.append(k)
                node = {
                    "export_index": e["export_index"],
                    "name": e["name"],
                    "class_name": e["class_name"],
                    "class_path": e["class_path"],
                    "class_raw": e["class_raw"],
                    "outer_export_index": e["outer_export_index"],
                    "serial_size": e["serial_size"],
                    "top_level_order": order_pos_by_idx.get(e["export_index"]),
                    "strings": strings_from_payload,
                    "localization_keys": keys,
                    "payload_hex": payload.hex(),
                }
                exports_out.append(node)
            script_obj = {
                "root_export_index": root["export_index"],
                "execution_order_export_indices": order_indices,
                "execution_order_names": [
                    next((e["name"] for e in exports_resolved if e["export_index"] == idx), None)
                    for idx in order_indices
                ],
                "order_parse_error": order_error,
                "top_level_node_count": len(order_indices),
                "total_export_count": len(exports_resolved),
                "non_root_export_count": len(exports_resolved) - 1,
                "subobject_count": max(0, len(exports_resolved) - 1 - len(order_indices)),
                "localization_keys": loc_keys_asset,
                "exports": exports_out,
                "root_payload_hex": root["payload"].hex(),
            }
            asset_entry["script"] = script_obj
            # Top-level vs nested class census
            top_classes = collections.Counter()
            all_classes = collections.Counter()
            for e in exports_resolved:
                if e["export_index"] == root["export_index"]:
                    continue
                cls = e["class_name"] or "unknown"
                all_classes[cls] += 1
                if e["export_index"] in order_pos_by_idx:
                    top_classes[cls] += 1
            asset_entry["class_census"] = {
                "top_level": dict(sorted(top_classes.items(), key=lambda kv: (-kv[1], kv[0]))),
                "all_non_root": dict(sorted(all_classes.items(), key=lambda kv: (-kv[1], kv[0]))),
            }
            asset_entry["imports"] = imports_resolved
        else:
            # Non-script package: metadata + light readable-string extraction.
            payloads_scan: List[Dict[str, Any]] = []
            scan_enabled = asset_path != LOCALIZATION_ASSET_PATH
            readable: List[str] = []
            seen_readable = set()
            for e in exports_resolved:
                node = {
                    "export_index": e["export_index"],
                    "name": e["name"],
                    "class_name": e["class_name"],
                    "class_path": e["class_path"],
                    "class_raw": e["class_raw"],
                    "outer_export_index": e["outer_export_index"],
                    "serial_size": e["serial_size"],
                }
                exports_out_node = node
                payloads_scan.append({"node": node, "payload": e["payload"]})
            asset_entry["exports"] = [x["node"] for x in payloads_scan]
            if scan_enabled:
                for x in payloads_scan:
                    payload = x["payload"]
                    if len(payload) > 300_000:
                        continue
                    for s in extract_readable_runs(payload, limit=4000):
                        if s not in seen_readable:
                            seen_readable.add(s)
                            readable.append(s)
                if readable:
                    asset_entry["readable_strings"] = readable
            # Asset-level FString hits from root/near-root payloads are kept
            # above in readable_strings; no raw payload hex for non-scripts.
            if asset_path.startswith("/Game/Bacchus/Movie/Event/") and readable:
                asset_entry["media_source_paths"] = [
                    s for s in readable if s.endswith(".mp4") or s.startswith("./")
                ]
            asset_entry["imports"] = imports_resolved

        assets.append(asset_entry)
        parsed_meta[asset_path] = {
            "names": names,
            "root_export": root,
            "exports": exports_resolved,
        }

    # Parse localization data asset separately (it is one of the selected assets).
    localization_obj: Dict[str, Any] = {
        "asset_path": LOCALIZATION_ASSET_PATH,
        "languages": [],
        "entry_count": 0,
        "entries": {},
        "key_order": [],
        "groups": {},
        "referenced_keys": [],
        "unreferenced_keys": [],
    }
    if loc_raw_payload is not None:
        loc = parse_localization_payload(loc_raw_payload)
        langs = loc["languages"]
        entries_map: Dict[str, Dict[str, str]] = {}
        key_order = []
        char_counts = {l: 0 for l in langs}
        empty_counts = {l: 0 for l in langs}
        for key, vals in loc["entries"]:
            if len(vals) != len(langs):
                raise ValueError("localization entry %s has %d values for %d languages" % (key, len(vals), len(langs)))
            d = {lang: vals[i] for i, lang in enumerate(langs)}
            entries_map[key] = d
            key_order.append(key)
            for lang, txt in d.items():
                char_counts[lang] += len(txt)
                if not txt:
                    empty_counts[lang] += 1
        # Which keys are referenced by EventScript assets (all strings, not just EVE)?
        key_users: Dict[str, List[str]] = {k: [] for k in key_order}
        for a in assets:
            if a.get("kind") != "event_script":
                continue
            sc = a.get("script") or {}
            for k in sc.get("localization_keys", []):
                if k in key_users:
                    key_users[k].append(a["asset_path"])
        referenced = [k for k in key_order if key_users.get(k)]
        unreferenced = [k for k in key_order if not key_users.get(k)]
        groups: Dict[str, Dict[str, Any]] = {}
        for k in key_order:
            g = localization_group_for_key(k)
            gobj = groups.setdefault(
                g,
                {"keys": [], "referenced_keys": [], "referenced_by_scripts": []},
            )
            gobj["keys"].append(k)
            if key_users.get(k):
                gobj["referenced_keys"].append(k)
                for p in key_users[k]:
                    if p not in gobj["referenced_by_scripts"]:
                        gobj["referenced_by_scripts"].append(p)
        localization_obj = {
            "asset_path": LOCALIZATION_ASSET_PATH,
            "header_tag": loc["header_tag"],
            "entry_tag_counts": loc["entry_tag_counts"],
            "languages": langs,
            "entry_count": len(key_order),
            "trailing_bytes_hex": loc["trailing_bytes_hex"],
            "parsed_bytes": loc["parsed_bytes"],
            "payload_size": loc["payload_size"],
            "character_counts_by_language": char_counts,
            "empty_counts_by_language": empty_counts,
            "key_order": key_order,
            "entries": entries_map,
            "keys_referenced_by_event_scripts": referenced,
            "keys_not_referenced_by_event_scripts": unreferenced,
            "reference_counts": {k: len(v) for k, v in key_users.items() if v},
            "groups": {
                g: {
                    "key_count": len(gobj["keys"]),
                    "referenced_key_count": len(gobj["referenced_keys"]),
                    "keys": gobj["keys"],
                    "referenced_keys": gobj["referenced_keys"],
                    "referenced_by_scripts": gobj["referenced_by_scripts"],
                }
                for g, gobj in sorted(groups.items())
            },
        }

    # --- Summaries ---------------------------------------------------------
    es_assets = [a for a in assets if a["scope"] == "event_script"]
    rel_assets = [a for a in assets if a["scope"] == "related_event_asset"]
    scripts = [a for a in es_assets if a.get("kind") == "event_script"]
    es_kinds = collections.Counter(a.get("kind") for a in es_assets)
    rel_kinds = collections.Counter(a.get("kind") for a in rel_assets)
    dir_counts = collections.Counter(a.get("event_script_directory", "") for a in es_assets)
    script_dir_counts = collections.Counter(a.get("event_script_directory", "") for a in scripts)
    es_dir_assets: Dict[str, Dict[str, Any]] = {}
    for a in es_assets:
        d = a.get("event_script_directory", "")
        obj = es_dir_assets.setdefault(d, {"asset_count": 0, "scripts": [], "non_script_assets": []})
        obj["asset_count"] += 1
        if a.get("kind") == "event_script":
            obj["scripts"].append(a["asset_path"].rsplit("/", 1)[-1])
        else:
            obj["non_script_assets"].append(
                {"name": a["asset_path"].rsplit("/", 1)[-1], "kind": a.get("kind")}
            )
    for obj in es_dir_assets.values():
        obj["scripts"].sort()
        obj["non_script_assets"].sort(key=lambda x: x["name"])

    top_class_census = collections.Counter()
    all_class_census = collections.Counter()
    for a in scripts:
        cc = a.get("class_census") or {}
        top_class_census.update(cc.get("top_level") or {})
        all_class_census.update(cc.get("all_non_root") or {})
    total_top_nodes = sum((a.get("script") or {}).get("top_level_node_count", 0) for a in scripts)
    total_subobjects = sum((a.get("script") or {}).get("subobject_count", 0) for a in scripts)
    total_exports_scripts = sum((a.get("script") or {}).get("total_export_count", 0) for a in scripts)
    order_errors = [
        {"asset_path": a["asset_path"], "error": (a.get("script") or {}).get("order_parse_error")}
        for a in scripts
        if (a.get("script") or {}).get("order_parse_error")
    ]
    # Reference census across EventScript scripts.
    ref_cat_counts = collections.Counter()
    all_pkg_refs = collections.Counter()
    internal_edges = []
    script_asset_paths = {a["asset_path"] for a in es_assets}
    for a in es_assets:
        for r in a.get("references", {}).get("package_paths", []):
            all_pkg_refs[r] += 1
            parts = r.split("/")
            cat = "/".join(parts[2:4]) if len(parts) >= 4 else r
            ref_cat_counts[cat] += 1
            if r in script_asset_paths and r != a["asset_path"]:
                internal_edges.append({"from": a["asset_path"], "to": r})
    # String-key prefix census in all EventScript scripts.
    key_prefix_counts = collections.Counter()
    key_total = 0
    for a in scripts:
        for e in (a.get("script") or {}).get("exports", []):
            for s in e.get("strings", []):
                if EVENT_KEY_RE.match(s):
                    key_prefix_counts[s.split("_", 1)[0]] += 1
                    key_total += 1

    loc_summary = {
        "asset_path": LOCALIZATION_ASSET_PATH,
        "languages": localization_obj.get("languages", []),
        "entry_count": localization_obj.get("entry_count", 0),
        "character_counts_by_language": localization_obj.get("character_counts_by_language", {}),
        "keys_referenced_by_event_scripts": len(localization_obj.get("keys_referenced_by_event_scripts", [])),
        "keys_not_referenced_by_event_scripts": localization_obj.get("keys_not_referenced_by_event_scripts", []),
        "groups": {
            g: {
                "key_count": v["key_count"],
                "referenced_key_count": v["referenced_key_count"],
                "referenced_by_scripts": v["referenced_by_scripts"],
            }
            for g, v in localization_obj.get("groups", {}).items()
        },
    }

    summary = {
        "event_script_directory_assets": len(es_assets),
        "event_script_directory_kinds": dict(sorted(es_kinds.items(), key=lambda kv: (-kv[1], kv[0]))),
        "cbs_scriptasset_count": len(scripts),
        "related_event_assets": len(rel_assets),
        "related_event_asset_kinds": dict(sorted(rel_kinds.items(), key=lambda kv: (-kv[1], kv[0]))),
        "total_assets": len(assets),
        "script_total_exports_including_roots": total_exports_scripts,
        "script_total_top_level_nodes": total_top_nodes,
        "script_total_subobjects": total_subobjects,
        "script_total_non_root_exports": sum(
            (a.get("script") or {}).get("non_root_export_count", 0) for a in scripts
        ),
        "script_order_parse_errors": order_errors,
        "top_level_command_class_census": dict(
            sorted(top_class_census.items(), key=lambda kv: (-kv[1], kv[0]))
        ),
        "all_non_root_export_class_census": dict(
            sorted(all_class_census.items(), key=lambda kv: (-kv[1], kv[0]))
        ),
        "event_script_directory_counts": dict(sorted(dir_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "event_script_scripts_by_directory": dict(sorted(script_dir_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "referenced_asset_categories": dict(sorted(ref_cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "distinct_referenced_package_paths": len(all_pkg_refs),
        "internal_event_script_reference_edges": len(internal_edges),
        "localization_key_prefix_occurrences_in_scripts": dict(
            sorted(key_prefix_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        ),
        "localization": loc_summary,
    }

    naming = {
        "directories": es_dir_assets,
        "script_ordering_model": {
            "description": (
                "Each CBS_ScriptAsset root export payload starts with a 2-byte "
                "unversioned-property header (0x0700) followed by an int32 count and "
                "that many 1-based export indices. Those indices are the top-level "
                "command/comment list in authored order. Non-root exports not in "
                "that list are nested subobjects (conditions, branch commands, "
                "arguments) linked by outer_export_index."
            ),
            "root_payload_prefix": "00 07 <i32 count> <i32 export_index_1based> * count",
            "execution_order_export_indices_basis": "0-based export indices derived from the 1-based array",
            "verified_scripts": len(scripts) - len(order_errors),
            "order_errors": len(order_errors),
        },
        "naming_patterns": {
            "event_scripts": "CS_EVENT_<NNN>_<NN>  (e.g. CS_EVENT_010_00, CS_EVENT_010_01)",
            "event_endings": "CS_EVENT_END<NN>_<NN>  (EVENT_END02..END10 directories; END01/END04 have localization keys but no separate directory)",
            "challenges": "CS_EVENT_CHALLENGE_<NNN>_<NN>",
            "special_event": "CS_EVENT_GoddessFragment_00",
            "battle": "CS_Battle_<Action>[_<Variant>]; reaction/hook scripts include _Reaction and _Trick_PukeyKiss_AfterCheer",
            "search": "CS_Search_<Subject>[_<Sub>] plus legacy typo CS_Serach_ConfirmFinishSearch (kept verbatim)",
            "trick": "CS_Trick_<Name> and CS_Trick_<Name>_Reaction pairs; CS_Trick_PukeyKiss has extra variant scripts",
            "comic": "CS_Comic_<Transition>, e.g. Enter/Exit/ImageIn/ImageOut/MovieToMovie",
            "fam_anim": "CS_FamAnim_<Action>_<Strength>_<Take>_00 (Drink_Weak/Strong/Final A/B/C, Win)",
            "title_menu_staffroll": "CS_Title_<Action>, CS_Menu_Exit, StaffRoll data assets/tables",
            "localization": "EVE_<NNN>_<NNN>[: _CHOICE_*] for numbered events; EVE_END<NN>_*; EVE_CHALLENGE_*; EVE_220_000_00/01/02 sub-beats",
        },
    }

    source = {
        "game_dir": game_dir,
        "containers": {
            "main": {
                "utoc": main_base + ".utoc",
                "utoc_sha256": sha256_file(utoc_path),
                "ucas": main_base + ".ucas",
                "ucas_sha256": sha256_file(ucas_path),
                "ucas_size": os.path.getsize(ucas_path),
                "toc_entries": main.toc_count,
                "indexed_files": len(main.entries),
                "blocks": len(main.blocks),
                "block_size": main.block_size,
                "compression_methods": main.compression_methods,
                "flags": main.flags,
                "directory_size": main.dir_size,
            },
            "global": {
                "utoc": "global.utoc",
                "utoc_sha256": sha256_file(global_utoc),
                "ucas": "global.ucas",
                "ucas_sha256": sha256_file(global_ucas),
                "ucas_size": os.path.getsize(global_ucas),
                "toc_entries": global_objs.container.toc_count,
                "blocks": len(global_objs.container.blocks),
                "global_names": len(global_objs.names),
                "global_script_objects": global_objs.object_count,
                "logical_data_size": global_objs.data_length,
            },
        },
        "oodle_dll": {
            "path": oodle_dll,
            "size": os.path.getsize(oodle_dll),
            "sha256": sha256_file(oodle_dll),
            "committed_to_repo": False,
        },
        "package_format": "UE5 Zen package (unversioned properties; name map at 0x3c; IoStore v8)",
    }

    inventory = {
        "schema": "dgps4.event_scripts.v1",
        "generator": "tools/ue5/event_scripts_inventory.py",
        "source": source,
        "summary": summary,
        "naming_and_ordering": naming,
        "localization": localization_obj,
        "assets": assets,
    }
    main.close()
    global_objs.container.close()
    return inventory


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--game-dir",
        default=os.environ.get("DG_ORIGINAL_GAME_DIR", r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK"),
        help="Original extracted game root containing Content/Paks",
    )
    ap.add_argument(
        "--oodle-dll",
        default=os.environ.get("OO2CORE_DLL") or os.environ.get("OODLE_DLL") or r"C:\dgps4-cache\third_party\oodle\oo2core_win64.dll",
        help="Path to public oo2core_win64.dll (not committed)",
    )
    ap.add_argument(
        "--output",
        default=os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "analysis",
            "gameplay",
            "event_scripts.json",
        ),
        help="Output JSON path (default: <repo>/analysis/gameplay/event_scripts.json)",
    )
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    inv = build_inventory(os.path.abspath(args.game_dir), os.path.abspath(args.oodle_dll))
    out = os.path.abspath(args.output)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(inv, f, ensure_ascii=False, indent=1)
        f.write("\n")
    if not args.quiet:
        s = inv["summary"]
        print("wrote %s (%d bytes)" % (out, os.path.getsize(out)))
        print(
            "assets: %d total (%d event_script dir, %d related); scripts=%d; "
            "top_nodes=%d; subobjects=%d; loc=%d keys/%d langs"
            % (
                s["total_assets"],
                s["event_script_directory_assets"],
                s["related_event_assets"],
                s["cbs_scriptasset_count"],
                s["script_total_top_level_nodes"],
                s["script_total_subobjects"],
                s["localization"]["entry_count"],
                len(s["localization"]["languages"]),
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
