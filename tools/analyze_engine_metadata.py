#!/usr/bin/env python3
"""Deterministic engine/build metadata analyzer for the Drunken Goddess PS4 port (task a05).

Reads the original Windows UE5 build from a local cache (never committed) and emits
``analysis/metadata/engine.json``: PE/version/source-path/script-package evidence from the
launcher and Shipping executables, pak/IoStore container structure, the ``global.ucas``
ScriptObjects name table, staged plugin descriptors, and the project/engine configs needed
to reproduce the build.  EOS ProductId/ClientId/ClientSecret values are never emitted.

Usage:
    python tools/analyze_engine_metadata.py --original-root C:/dgps4-cache/original \
        --configs-dir C:/path/to/extracted_pak_text --out analysis/metadata/engine.json

``--configs-dir`` contains the pak text files (.ini/.uproject/.uplugin/.upluginmanifest)
with their staged relative paths, extracted with a Kraken/Oodle CLI kept outside the repo.
Alternatively pass ``--oodle-dll PATH`` (a user-supplied Oodle runtime exporting
``OodleLZ_Decompress``, e.g. the public OodleUE ``oodle-data-shared.dll``) to decompress
the pak entries on demand.  ``--kraken PATH`` (CLI: ``in 0 <clen> <ulen> out``) remains
supported for an external Kraken command-line decoder.
"""
from __future__ import annotations

import argparse
import collections
import ctypes
import datetime
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "dgps4.engine-metadata/1"
PROJECT = "PUKEY_GODDESS_SHOT_TRICK"
PAK_REL = f"{PROJECT}/Content/Paks/{PROJECT}-Windows.pak"
UTOC_REL = f"{PROJECT}/Content/Paks/{PROJECT}-Windows.utoc"
GLOBAL_UTOC_REL = f"{PROJECT}/Content/Paks/global.utoc"
GLOBAL_UCAS_REL = f"{PROJECT}/Content/Paks/global.ucas"
EXE_REL = f"{PROJECT}/Binaries/Win64/{PROJECT}-Win64-Shipping.exe"
LAUNCHER_REL = f"{PROJECT}.exe"

# Tokens counted in the Shipping executable (ASCII + UTF-16LE occurrences).
MARKER_TOKENS = [
    "++UE5+Release-5.8", "++UE5+Release-5.8-CL-58902052", "Oct  6 2026", "ShippingBuild",
    "UnrealEditor", "EditorEngine", "-ExecCmds", "-windowed", "-fullscreen", "-dx11", "-dx12",
    "-d3d11", "-d3d12", "-nullrhi", "-log", "-language", "-NoEOS", "NoEOS",
    "EOSSDK-Win64-Shipping.dll", "steam_api64.dll", "steam_api.dll", "d3d11.dll", "d3d12.dll",
    "vulkan-1.dll", "XAudio2_9.dll", "XAudio2_8.dll", "libvorbisfile_64.dll",
    "oo2core", "Oodle", "ODSC", "OodleData", "Kraken", "Mermaid", "Selkie", "Leviathan", "LZ4",
    "PCD3D_SM5", "PCD3D_SM6", "Substrate", "Nanite", "Lumen", "WorldPartition",
    "D3D11RHI", "D3D12RHI", "VulkanRHI", "WindowsMoviePlayer", "ElectraPlayer", "BinkMedia",
    "WmfMedia", "OpenGL", "PS4", "PS5", "GDK",
    "Bacchus", "BacchusBoot", "BacchusAutoPlay", "BacchusEd", "ChobiScript",
    "GameplayCameras", "SteamInputBridge", "PaperZD", "UINavigation",
    "LowEntryExtendedStandardLibrary", "CustomThumbnail", "LocalizeSystem",
    "GameplayMessageRuntime", "GameplayMessageNodes", "GameplayMessageRouter",
    "EOSShared", "OnlineSubsystemSteam", "OnlineSubsystemEOS",
]

EDITOR_LIKE_RE = re.compile(
    r"(Editor|Ed$|Toolset|Tools$|Compiler|Factory$|Importer|Preview|Thumbnail|AssetDefinition|"
    r"ContentBrowser|BlueprintGraph|UnrealEd|LevelEditor|SourceControl|Cook|Automation|"
    r"TraceInsights|Dashboard|Tests?$)"
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def hx(n):
    return hex(n) if isinstance(n, int) else n


def read_at(f, off, size):
    f.seek(off)
    return f.read(size)


def sort_dict(d):
    return {k: d[k] for k in sorted(d)}


# --------------------------------------------------------------------------- PE parsing
class _Reader:
    def __init__(self, buf, pos=0):
        self.b = buf
        self.p = pos

    def i32(self):
        v = struct.unpack_from("<i", self.b, self.p)[0]
        self.p += 4
        return v

    def u32(self):
        v = struct.unpack_from("<I", self.b, self.p)[0]
        self.p += 4
        return v

    def i64(self):
        v = struct.unpack_from("<q", self.b, self.p)[0]
        self.p += 8
        return v

    def u64(self):
        v = struct.unpack_from("<Q", self.b, self.p)[0]
        self.p += 8
        return v

    def u8(self):
        v = self.b[self.p]
        self.p += 1
        return v

    def boolean(self):
        return self.i32() != 0

    def fstring(self):
        n = self.i32()
        if n == 0:
            return ""
        if n > 0:
            raw = self.b[self.p:self.p + n]
            self.p += n
            return raw.rstrip(b"\x00").decode("utf-8", errors="replace")
        raw = self.b[self.p:self.p + (-n) * 2]
        self.p += (-n) * 2
        return raw.rstrip(b"\x00").decode("utf-16-le", errors="replace")


def _align4(n):
    return (n + 3) & ~3


def _parse_version_block(blob, off, end):
    if off + 6 > end:
        return None
    wlen, vlen, wtype = struct.unpack_from("<HHH", blob, off)
    if wlen < 6 or off + wlen > end:
        return None
    j = off + 6
    while j + 1 < off + wlen and blob[j:j + 2] != b"\x00\x00":
        j += 2
    key = blob[off + 6:j].decode("utf-16-le", errors="replace")
    p = _align4(j + 2)
    vbytes = vlen * (2 if wtype == 1 else 1)
    vraw = blob[p:p + vbytes]
    p2 = _align4(p + vbytes)
    children = []
    while p2 + 6 <= off + wlen:
        ch = _parse_version_block(blob, p2, off + wlen)
        if not ch or ch["length"] <= 0:
            break
        children.append(ch)
        p2 = _align4(p2 + ch["length"])
    return {"key": key, "type": wtype, "value_len": vlen, "value_raw": vraw,
            "length": wlen, "children": children}


def _parse_version_info(data, raw_off, size):
    blob = data[raw_off:raw_off + size]
    root = _parse_version_block(blob, 0, len(blob))
    if not root:
        return {}
    fixed = {}
    vr = root["value_raw"]
    if len(vr) >= 52:
        vals = struct.unpack_from("<13I", vr, 0)
        sig, struc, fvms, fvls, pvms, pvls, ffmask, fflags, fos, ftype, fsub, fdms, fdls = vals
        fixed = {
            "signature": hex(sig),
            "file_version": f"{fvms >> 16}.{fvms & 0xffff}.{fvls >> 16}.{fvls & 0xffff}",
            "product_version": f"{pvms >> 16}.{pvms & 0xffff}.{pvls >> 16}.{pvls & 0xffff}",
            "file_flags": hex(fflags), "file_os": hex(fos), "file_type": hex(ftype),
        }
    strings = {}
    translations = []

    def walk(node, parent):
        k = node["key"]
        if k == "Translation" and node["type"] == 0 and node["value_len"] >= 4:
            raw = node["value_raw"]
            for i in range(0, len(raw) - 3, 4):
                lang, cp = struct.unpack_from("<HH", raw, i)
                translations.append(f"{lang:04x}{cp:04x}")
        elif k not in ("VS_VERSION_INFO", "StringFileInfo", "VarFileInfo") and node["type"] == 1 \
                and node["value_len"] > 0 and len(node["children"]) == 0:
            strings[k] = node["value_raw"].decode("utf-16-le", errors="replace").rstrip("\x00")
        for ch in node["children"]:
            walk(ch, k)

    walk(root, "")
    return {"fixed": fixed, "strings": sort_dict(strings), "translations": translations}


def parse_pe(data: bytes, want_version=True):
    if data[:2] != b"MZ":
        raise ValueError("not MZ")
    lf = struct.unpack_from("<I", data, 0x3C)[0]
    if data[lf:lf + 4] != b"PE\x00\x00":
        raise ValueError("not PE")
    coff = lf + 4
    machine, nsec, ts, symptr, nsym, optsz, chars = struct.unpack_from("<HHIIIHH", data, coff)
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    is64 = magic == 0x20B
    link_major, link_minor = data[opt + 2], data[opt + 3]
    if is64:
        image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        subsystem, dllchars = struct.unpack_from("<HH", data, opt + 68)
        ndirs = struct.unpack_from("<I", data, opt + 108)[0]
        dd_off = opt + 112
    else:
        image_base = struct.unpack_from("<I", data, opt + 28)[0]
        subsystem, dllchars = struct.unpack_from("<HH", data, opt + 68)
        ndirs = struct.unpack_from("<I", data, opt + 92)[0]
        dd_off = opt + 96
    size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
    dirs = []
    for i in range(min(ndirs, 16)):
        rva, sz = struct.unpack_from("<II", data, dd_off + i * 8)
        dirs.append((rva, sz))
    sec_off = opt + optsz
    secs = []
    for i in range(nsec):
        o = sec_off + i * 40
        name = data[o:o + 8].rstrip(b"\x00").decode("latin1")
        vsize, va, rsize, rptr, schars = struct.unpack_from("<IIIII", data, o + 8)
        secs.append({"name": name, "virtual_size": vsize, "virtual_address": va,
                     "raw_size": rsize, "raw_pointer": rptr, "characteristics": hex(schars)})

    def r2o(rva):
        for s in secs:
            if s["virtual_address"] <= rva < s["virtual_address"] + max(s["virtual_size"], s["raw_size"]):
                return s["raw_pointer"] + (rva - s["virtual_address"])
        return None

    def cstr_rva(rva):
        o = r2o(rva)
        if o is None or o >= len(data):
            return None
        e = data.find(b"\x00", o)
        return data[o:e].decode("latin1", errors="replace") if e > o else None

    imports, delay_dlls = [], []
    irva, isz = dirs[1] if len(dirs) > 1 else (0, 0)
    if irva:
        o = r2o(irva)
        while o is not None and o + 20 <= len(data):
            ilt, its, fwd, nrva, iat = struct.unpack_from("<IIIII", data, o)
            if not nrva:
                break
            dll = cstr_rva(nrva) or "?"
            funcs = []
            t = r2o(ilt or iat)
            while t is not None and t + 8 <= len(data):
                v = struct.unpack_from("<Q" if is64 else "<I", data, t)[0]
                if not v:
                    break
                if is64 and (v & (1 << 63)):
                    funcs.append(f"ord#{v & 0xffff}")
                elif not is64 and (v & (1 << 31)):
                    funcs.append(f"ord#{v & 0xffff}")
                else:
                    fo = r2o(v & 0x7FFFFFFF)
                    if fo is not None and fo + 2 <= len(data):
                        e = data.find(b"\x00", fo + 2)
                        funcs.append(data[fo + 2:e].decode("latin1", errors="replace"))
                t += 8 if is64 else 4
            imports.append({"dll": dll, "function_count": len(funcs),
                            "functions_sample": funcs[:6]})
            o += 20
    drva, dsz = dirs[13] if len(dirs) > 13 else (0, 0)
    if drva:
        o = r2o(drva)
        while o is not None and o + 32 <= len(data):
            vals = struct.unpack_from("<8I", data, o)
            if not vals[1]:
                break
            delay_dlls.append(cstr_rva(vals[1]) or "?")
            o += 32

    debug = {}
    dbg_rva, dbg_sz = dirs[6] if len(dirs) > 6 else (0, 0)
    if dbg_rva and dbg_sz:
        o = r2o(dbg_rva)
        for i in range(dbg_sz // 28):
            ch, dts, maj, minr, typ, sz, addr, ptr = struct.unpack_from("<IIHHIIII", data, o + i * 28)
            if typ == 2 and ptr + sz <= len(data):
                cv = data[ptr:ptr + sz]
                if cv[:4] == b"RSDS":
                    guid = cv[4:20]
                    age = struct.unpack_from("<I", cv, 20)[0]
                    pdb = cv[24:].split(b"\x00")[0].decode("latin1", errors="replace")
                    debug = {"type": "CodeView", "pdb": pdb, "guid_le_hex": guid.hex(), "age": age,
                             "debug_timestamp": hx(dts)}
                elif cv[:4] == b"NB10":
                    debug = {"type": "CodeView_NB10", "pdb": cv[16:].split(b"\x00")[0].decode("latin1", "replace")}

    version = {}
    if want_version:
        rrva, rsz = dirs[2] if len(dirs) > 2 else (0, 0)
        if rrva and rsz:
            base = r2o(rrva)
            found = []

            def walk_res(rel, path):
                doff = base + rel
                if doff + 16 > len(data):
                    return
                _, _, _, _, nnamed, nid = struct.unpack_from("<IIHHHH", data, doff)
                for i in range(nnamed + nid):
                    name_or_id, data_or_off = struct.unpack_from("<II", data, doff + 16 + i * 8)
                    if data_or_off & 0x80000000:
                        if path or name_or_id == 16:
                            walk_res(data_or_off & 0x7FFFFFFF, path + [name_or_id])
                    elif path and path[0] == 16:
                        de = base + data_or_off
                        if de + 16 <= len(data):
                            drva, dsz2, _, _ = struct.unpack_from("<IIII", data, de)
                            raw = r2o(drva)
                            if raw is not None:
                                found.append((raw, dsz2))

            walk_res(0, [])
            if found:
                raw, vsz = found[0]
                version = _parse_version_info(data, raw, vsz)

    ts_utc = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    return {
        "pe_offset": hx(lf), "machine": hx(machine),
        "machine_name": "x86-64" if machine == 0x8664 else hx(machine),
        "number_of_sections": nsec, "timestamp": hx(ts), "timestamp_utc": ts_utc,
        "optional_header_magic": hx(magic), "linker_version": f"{link_major}.{link_minor}",
        "subsystem": subsystem, "dll_characteristics": hx(dllchars),
        "size_of_image": size_of_image, "image_base": hx(image_base),
        "characteristics": hx(chars),
        "debug": debug, "imports": imports, "delay_import_dlls": delay_dlls,
        "sections": secs, "version_info": version,
    }
# --------------------------------------------------------------------------- exe string evidence
def scan_exe_strings(data: bytes):
    """Return engine-version offsets, /Script package strings, source-path inventory, markers."""
    def find_wide(s):
        b = s.encode("utf-16-le")
        return [hx(m.start()) for m in re.finditer(re.escape(b), data)]

    def find_ascii(s):
        b = s.encode("ascii")
        return [hx(m.start()) for m in re.finditer(re.escape(b), data)]

    engine_strings = []
    for s in ("++UE5+Release-5.8", "++UE5+Release-5.8-CL-58902052", "Oct  6 2026", "1110"):
        engine_strings.append({"string": s, "encoding": "utf-16-le", "offsets": find_wide(s)})
    build_root = ("Z:\\UEVFS\\Root;D:\\build\\++UE5\\Sync;Z:\\UEVFS\\MSVC;"
                  "d:\\build\\AutoSDK\\Sync\\HostWin64\\Win64\\VS2022\\14.44.35229;Z:\\UEVFS\\WinSDK;"
                  "d:\\build\\AutoSDK\\Sync\\HostWin64\\Win64\\Windows Kits\\10.0.22621.0;")
    engine_strings.append({"string": "build_toolchain_env_path", "value": build_root,
                           "encoding": "ascii", "offsets": find_ascii(build_root)})

    counts = collections.Counter()
    tok_counts = {}
    for s in MARKER_TOKENS:
        a = data.count(s.encode("ascii"))
        w = data.count(s.encode("utf-16-le"))
        if a or w:
            tok_counts[s] = {"ascii": a, "utf16le": w}

    asc_scripts = collections.Counter(m.group(0).decode("ascii") for m in re.finditer(rb"/Script/[A-Za-z0-9_]+", data))
    wide_scripts = collections.Counter(
        m.group(0).decode("utf-16-le") for m in
        re.finditer(rb"/\x00S\x00c\x00r\x00i\x00p\x00t\x00/\x00(?:[A-Za-z0-9_]\x00)+", data))
    union = sorted(set(asc_scripts) | set(wide_scripts))
    script_packages = [{"name": n, "ascii": asc_scripts.get(n, 0), "utf16le": wide_scripts.get(n, 0)}
                       for n in union]

    # Project console variables embedded as UTF-16 strings: Bacchus.<Name>
    cvars = sorted({m.group(0).decode("utf-16-le") for m in re.finditer(
        rb"B\x00a\x00c\x00c\x00h\x00u\x00s\x00\.\x00(?:[A-Za-z0-9_.]\x00)+", data)})

    # Windows-style source paths (cpp/h/inl/c/hpp/cs/usf/ush/ini)
    path_re = re.compile(rb"[A-Za-z]:\\[^\x00\r\n\"<>|]{4,300}\.(?:cpp|h|inl|c|hpp|cs|usf|ush|ini)")
    paths = sorted({m.group(0).decode("latin1") for m in path_re.finditer(data)})
    roots = collections.Counter()
    engine_source_mods = collections.Counter()
    engine_plugin_roots = collections.Counter()
    project_source_mods = collections.Counter()
    project_plugin_roots = collections.Counter()
    third_party = collections.Counter()
    project_paths = []
    for p in paths:
        pl = p.lower()
        if "\\engine\\source\\" in pl:
            idx = p.index("\\Engine\\Source\\") + len("\\Engine\\Source\\")
            rest = p[idx:]
            parts = rest.split("\\")
            root = p[:p.index("\\Engine\\Source\\") + len("\\Engine\\Source")] if "\\Engine\\Source\\" in p else ""
            roots["Engine/Source"] += 1
            engine_source_mods["Engine/Source/" + "/".join(parts[:2])] += 1
        elif "\\engine\\plugins\\" in pl:
            idx = p.index("\\Engine\\Plugins\\") + len("\\Engine\\Plugins\\")
            parts = p[idx:].split("\\")
            if "Source" in parts:
                pi = parts.index("Source")
                plugin = "/".join(parts[:pi])
            else:
                plugin = "/".join(parts[:3])
            roots["Engine/Plugins"] += 1
            engine_plugin_roots["Engine/Plugins/" + plugin] += 1
        elif "\\workspaces\\bacchus\\" in pl:
            idx = p.index("\\workspaces\\Bacchus\\") + len("\\workspaces\\Bacchus\\")
            rest = p[idx:]
            parts = rest.split("\\")
            project_paths.append(rest)
            if parts[0].lower() == "source" and len(parts) > 2:
                project_source_mods["Bacchus/Source/" + parts[1]] += 1
            elif parts[0].lower() == "plugins" and "Source" in parts:
                si = parts.index("Source")
                project_plugin_roots["Bacchus/Plugins/" + "/".join(parts[1:si])] += 1
            else:
                project_source_mods["Bacchus/" + "/".join(parts[:2])] += 1
        elif "oodle2\\" in pl:
            third_party["oodle2"] += 1
        elif "openapv" in pl:
            third_party["openapv"] += 1
        elif "openssl" in pl:
            third_party["openssl"] += 1
        elif "\\p4\\" in pl or "fnmain" in pl:
            third_party["other_epic_engine_paths"] += 1
        else:
            third_party["other"] += 1
            roots["other"] += 1
    return {
        "engine_version_offsets": engine_strings,
        "marker_counts": tok_counts,
        "script_packages": script_packages,
        "script_packages_ascii_unique": len(asc_scripts),
        "script_packages_ascii_occurrences": sum(asc_scripts.values()),
        "script_packages_utf16le_unique": len(wide_scripts),
        "script_packages_utf16le_occurrences": sum(wide_scripts.values()),
        "script_packages_union_unique": len(union),
        "project_console_variables": cvars,
        "source_paths": {
            "unique_total": len(paths),
            "category_counts": {
                "engine_source": sum(engine_source_mods.values()),
                "engine_plugins": sum(engine_plugin_roots.values()),
                "project_source": sum(project_source_mods.values()),
                "project_plugins": sum(project_plugin_roots.values()),
                "third_party": sum(third_party.values()),
            },
            "third_party_counts": sort_dict(third_party),
            "engine_source_module_counts": sort_dict(engine_source_mods),
            "engine_plugin_source_counts": sort_dict(engine_plugin_roots),
            "project_source_module_counts": sort_dict(project_source_mods),
            "project_plugin_source_counts": sort_dict(project_plugin_roots),
            "project_source_paths": sorted(project_paths),
        },
    }


# --------------------------------------------------------------------------- INI helpers
def parse_ini(text: str):
    sections = {}
    order = []
    cur = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith((";", "#")):
            continue
        m = re.match(r"^\[([^\]]+)\]$", line)
        if m:
            cur = m.group(1)
            if cur not in sections:
                sections[cur] = []
                order.append(cur)
            continue
        if cur:
            sections[cur].append(line)
    return sections, order


def line_value(line: str):
    """Return (prefix, key, value) for 'Key=Value', '+Key=Value' or '-Key=Value'."""
    m = re.match(r"^([+-]?)([^=]+)=(.*)$", line.strip())
    if not m:
        return None
    return m.group(1), m.group(2).strip(), m.group(3).strip()


def plain_dict(lines):
    out = {}
    for ln in lines:
        lv = line_value(ln)
        if lv and lv[0] == "":
            out[lv[1]] = lv[2]
    return out


def plus_list(lines, key):
    vals = []
    for ln in lines:
        lv = line_value(ln)
        if lv and lv[0] == "+" and lv[1] == key:
            vals.append(lv[2])
    return vals


def path_list(lines, key):
    vals = []
    for v in plus_list(lines, key):
        m = re.search(r'(?:FilePath|Path)="([^"]*)"', v)
        vals.append(m.group(1) if m else v)
    return vals


def section_text(sections, name):
    return sections.get(name, [])


# --------------------------------------------------------------------------- staged text source
class TextSource:
    def __init__(self, configs_dir=None, pak=None, kraken=None, oodle_dll=None):
        self.dir = Path(configs_dir) if configs_dir else None
        self.pak = pak
        self.kraken = kraken
        self.oodle_dll = oodle_dll
        self._tmp = None
        self._cache = {}
        self._suffix_map = None

    def find_pak_entry(self, relpath):
        relpath = relpath.replace("\\", "/")
        if self._suffix_map is None:
            self._suffix_map = {}
            if self.pak:
                for e in self.pak["entries"]:
                    p = e["path"].replace("\\", "/")
                    if p.startswith("../../../"):
                        p = p[len("../../../"):]
                    self._suffix_map[p.lower()] = e
        return self._suffix_map.get(relpath.lower())

    def read(self, relpath):
        key = relpath.replace("\\", "/")
        if key in self._cache:
            return self._cache[key]
        data = None
        if self.dir is not None:
            p = self.dir / key
            if p.is_file():
                data = p.read_bytes()
        if data is None and self.pak is not None and (self.kraken or self.oodle_dll):
            e = self.find_pak_entry(key)
            if e is not None:
                data = self.pak["extract"](e, self.kraken)
        if data is None:
            raise FileNotFoundError(f"staged text not found: {key} (pass --configs-dir or --kraken)")
        e = self.find_pak_entry(key) if self.pak else None
        if e is not None and len(data) != e["usize"]:
            raise ValueError(f"size mismatch for {key}: {len(data)} != {e['usize']}")
        self._cache[key] = data
        return data

    def read_text(self, relpath):
        raw = self.read(relpath)
        return raw.decode("utf-8-sig", errors="replace")

    def read_json(self, relpath):
        return json.loads(self.read_text(relpath))
# --------------------------------------------------------------------------- pak parsing
def decode_pak_entry(buf, off):
    r = _Reader(buf, off)
    bf = r.u32()
    cbs = r.u32() if (bf & 0x3F) == 0x3F else (bf & 0x3F) << 11
    method = (bf >> 23) & 0x3F
    off32 = (bf >> 31) & 1
    us32 = (bf >> 30) & 1
    offset = r.u32() if off32 else r.i64()
    usize = r.u32() if us32 else r.i64()
    encrypted = (bf >> 22) & 1
    if method != 0:
        cs32 = (bf >> 29) & 1
        csize = r.u32() if cs32 else r.i64()
    else:
        csize = usize
    nblocks = (bf >> 6) & 0xFFFF
    blocks = []
    if nblocks > 1 or (nblocks > 0 and encrypted):
        blocks = [r.u32() for _ in range(nblocks)]
    struct_size = 53 + ((4 + nblocks * 16) if method != 0 else 0)
    return {"bitfield": bf, "method": method, "offset": offset, "usize": usize,
            "csize": csize, "blocks": blocks, "encrypted": encrypted, "cbs": cbs,
            "struct": struct_size}


class _OodleRuntime:
    """Minimal ctypes wrapper around a user-supplied Oodle runtime DLL."""

    def __init__(self, dll_path):
        path = Path(dll_path)
        if not path.is_file():
            raise FileNotFoundError(f"Oodle runtime DLL not found: {path}")
        try:
            lib = ctypes.CDLL(str(path))
            fn = lib.OodleLZ_Decompress
        except (OSError, AttributeError) as exc:
            raise RuntimeError(f"could not load OodleLZ_Decompress from {path}: {exc}") from exc
        fn.restype = ctypes.c_ssize_t
        fn.argtypes = [
            ctypes.c_void_p, ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_ssize_t,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_ssize_t,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ssize_t, ctypes.c_int,
        ]
        self._fn = fn
        self.path = str(path)

    def decompress(self, src: bytes, raw_len: int) -> bytes:
        if raw_len == 0:
            return b""
        out = ctypes.create_string_buffer(raw_len)
        ret = self._fn(src, len(src), out, raw_len, 1, 0, 0, None, 0, None, None, None, 0, 3)
        if ret != raw_len:
            raise RuntimeError(f"OodleLZ_Decompress returned {ret}, expected {raw_len}")
        return out.raw[:ret]


def parse_pak(path: Path, kraken=None, oodle_dll=None):
    oodle = _OodleRuntime(oodle_dll) if oodle_dll else None
    size = path.stat().st_size
    with open(path, "rb") as f:
        tail = read_at(f, max(0, size - 300), min(size, 300))
        rel_magic = tail.rfind(struct.pack("<I", 0x5A6F12E1))
        if rel_magic < 0:
            raise ValueError("pak magic not found in tail")
        magic_off = size - len(tail) + rel_magic
        footer_start = magic_off - 17
        if footer_start < 0:
            raise ValueError("bad footer")
        f.seek(footer_start)
        fbuf = f.read(size - footer_start)
        guid = fbuf[:16]
        encrypted_index = fbuf[16]
        # fixed footer starts at magic_off: magic, version, index offset/size, sha1, then 5*32 method slots
        magic, version, index_offset, index_size = struct.unpack_from("<Iiqq", fbuf, 17)
        index_hash = fbuf[17 + 24:17 + 24 + 20]
        slots = []
        slot_base = 17 + 44
        for i in range(5):
            raw = fbuf[slot_base + i * 32:slot_base + (i + 1) * 32]
            if raw.strip(b"\x00"):
                slots.append(raw.split(b"\x00")[0].decode("latin1"))
        if magic != 0x5A6F12E1:
            raise ValueError("pak magic mismatch")
        idx = read_at(f, index_offset, index_size)
        prim = _Reader(idx)
        mount = prim.fstring()
        file_count = prim.i32()
        path_hash_seed = prim.i64()
        has_phi = prim.boolean()
        phi_off, phi_size = prim.i64(), prim.i64()
        phi_hash = idx[prim.p:prim.p + 20]
        prim.p += 20
        has_di = prim.boolean()
        di_off, di_size = prim.i64(), prim.i64()
        di_hash = idx[prim.p:prim.p + 20]
        prim.p += 20
        enc_size = prim.i32()
        enc_data = idx[prim.p:prim.p + enc_size]
        prim.p += enc_size
        files_num = prim.i32()
        nonenc = []
        for _ in range(files_num):
            start = prim.p
            off = prim.i64()
            csize = prim.i64()
            usize = prim.i64()
            method = prim.i32()
            prim.p += 20
            blocks = []
            if method != 0:
                n = prim.i32()
                for _ in range(n):
                    blocks.append((prim.i64(), prim.i64()))
            flags = prim.u8()
            bsize = prim.u32()
            nonenc.append({"offset": off, "csize": csize, "usize": usize, "method": method,
                           "blocks": blocks, "struct": prim.p - start})
        consumed_primary = prim.p
        di = _Reader(read_at(f, di_off, di_size))
        num_dirs = di.i32()
        entries = []
        decode_errors = []
        for _ in range(num_dirs):
            dirname = di.fstring()
            nfiles = di.i32()
            for _ in range(nfiles):
                fname = di.fstring()
                loc = di.i32()
                try:
                    if loc >= 0:
                        e = decode_pak_entry(enc_data, loc)
                    else:
                        e = dict(nonenc[-loc - 1])
                except Exception as ex:  # pragma: no cover - diagnostic path
                    decode_errors.append({"dir": dirname, "name": fname, "error": str(ex)})
                    continue
                e["dir"] = dirname
                e["name"] = fname
                e["path"] = mount + dirname + fname
                entries.append(e)
        consumed_di = di.p

    def extract(entry, kraken_cli):
        with open(path, "rb") as fh:
            if entry["encrypted"]:
                raise ValueError("encrypted entry")
            base = entry["offset"] + entry["struct"]
            if entry["method"] == 0:
                d = read_at(fh, base, entry["usize"])
                if len(d) != entry["usize"]:
                    raise ValueError("short read")
                return d
            if entry["method"] != 1:
                raise ValueError(f"unsupported method {entry['method']}")
            tmpdir = None
            if oodle is not None:
                def dec(src_off, src_len, dst_len):
                    return oodle.decompress(read_at(fh, src_off, src_len), dst_len)
            elif kraken_cli:
                tmpdir = tempfile.mkdtemp(prefix="dg_kraken_")

                def dec(src_off, src_len, dst_len):
                    ti = os.path.join(tmpdir, "in.bin")
                    to = os.path.join(tmpdir, "out.bin")
                    with open(ti, "wb") as tf:
                        tf.write(read_at(fh, src_off, src_len))
                    r = subprocess.run([kraken_cli, ti, "0", str(src_len), str(dst_len), to],
                                       capture_output=True)
                    if r.returncode != 0:
                        raise RuntimeError(f"kraken failed rc={r.returncode}: {r.stderr[:200]!r}")
                    return Path(to).read_bytes()
            else:
                raise RuntimeError("compressed pak entry needs --oodle-dll or --kraken "
                                   "(or pass a pre-extracted --configs-dir)")

            n = (entry["bitfield"] >> 6) & 0xFFFF
            try:
                if n <= 1:
                    return dec(base, entry["csize"], entry["usize"])
                cbs = entry["cbs"] or 65536
                out = bytearray()
                pos = base
                remaining = entry["usize"]
                for L in entry["blocks"]:
                    dlen = min(cbs, remaining)
                    out += dec(pos, L, dlen)
                    pos += L
                    remaining -= dlen
                if len(out) != entry["usize"]:
                    raise ValueError("block size mismatch")
                return bytes(out)
            finally:
                if tmpdir:
                    for p in Path(tmpdir).glob("*"):
                        p.unlink(missing_ok=True)
                    Path(tmpdir).rmdir()

    ext_counts = collections.Counter(Path(e["name"]).suffix.lower() for e in entries)
    methods = collections.Counter(e["method"] for e in entries)
    mp4 = [e for e in entries if e["name"].lower().endswith(".mp4")]
    mp4_dirs = collections.Counter(e["dir"] for e in mp4)
    ini_files = []
    for e in sorted(entries, key=lambda x: x["path"]):
        if e["name"].lower().endswith(".ini"):
            ini_files.append({"path": e["path"].replace("../../../", ""), "usize": e["usize"],
                              "method": e["method"]})

    def brief(e):
        return {"path": e["path"].replace("../../../", ""), "method": e["method"],
                "offset_hex": hx(e["offset"]), "usize": e["usize"], "csize": e["csize"],
                "struct_size": e["struct"], "block_count": len(e["blocks"]), "encrypted": e["encrypted"]}

    key_suffixes = [
        f"{PROJECT}/{PROJECT}.uproject", f"{PROJECT}/Plugins/{PROJECT}.upluginmanifest",
        f"{PROJECT}/Config/DefaultEngine.ini", f"{PROJECT}/Config/DefaultGame.ini",
        f"{PROJECT}/Config/DefaultGameplayTags.ini", f"{PROJECT}/Config/DefaultInput.ini",
        f"{PROJECT}/Config/DefaultScalability.ini", f"{PROJECT}/Config/DefaultUINavSettings.ini",
        f"{PROJECT}/Plugins/Cameras/GameplayCameras/Config/DefaultGameplayCameras.ini",
        f"{PROJECT}/Plugins/PaperZD/Config/DefaultPaperZD.ini",
        f"{PROJECT}/Plugins/UINavigation/Config/DefaultUINavigation.ini",
        "Engine/GlobalShaderCache-PCD3D_SM5.bin",
    ]
    key_entries = {}
    for suf in key_suffixes:
        hit = next((e for e in entries if e["path"].replace("../../../", "") == suf), None)
        if hit is None:
            hit = next((e for e in entries if e["path"].endswith("/" + suf)), None)
        if hit is not None:
            key_entries[suf] = brief(hit)

    summary = {
        "file": PAK_REL, "file_size": size,
        "footer": {
            "footer_start_hex": hx(footer_start), "magic_offset_hex": hx(magic_off),
            "bytes_from_footer_start_to_eof": size - footer_start,
            "encryption_key_guid_hex": guid.hex(), "encrypted_index": encrypted_index,
            "version": version, "version_name": "PakFile_Version_Utf8PakDirectory",
            "index_offset_hex": hx(index_offset), "index_size": index_size,
            "index_sha1": index_hash.hex(), "compression_method_slots": 5,
            "compression_methods": slots,
        },
        "primary_index": {
            "mount_point": mount, "file_count": file_count, "path_hash_seed": path_hash_seed,
            "path_hash_index": {"present": has_phi, "offset_hex": hx(phi_off), "size": phi_size,
                                "sha1": phi_hash.hex()},
            "directory_index": {"present": has_di, "offset_hex": hx(di_off), "size": di_size,
                                "sha1": di_hash.hex()},
            "encoded_entry_bytes": enc_size, "non_encoded_file_count": files_num,
            "consumed_bytes": consumed_primary, "index_size": index_size,
            "fully_consumed": consumed_primary == index_size,
        },
        "directory_index": {
            "directory_count": num_dirs, "entry_count": len(entries),
            "decode_errors": len(decode_errors), "consumed_bytes": consumed_di,
            "size": di_size, "fully_consumed": consumed_di == di_size,
        },
        "entries_summary": {
            "count": len(entries), "total_uncompressed_bytes": sum(e["usize"] for e in entries),
            "total_compressed_bytes": sum(e["csize"] for e in entries),
            "method_counts": {str(k): v for k, v in sorted(methods.items())},
            "extension_counts": dict(sorted(ext_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
            "extension_kind_count": len(ext_counts),
        },
        "key_entries": key_entries,
        "ini_files": ini_files,
        "movies": {
            "mp4_count": len(mp4),
            "mp4_total_uncompressed_bytes": sum(e["usize"] for e in mp4),
            "mp4_by_directory": dict(sorted(mp4_dirs.items())),
            "mp4_sample_names": sorted(e["name"] for e in mp4)[:12],
        },
    }
    return {"summary": summary, "entries": entries, "extract": extract}


# --------------------------------------------------------------------------- IoStore parsing
def _toc_header(data: bytes):
    if len(data) < 0x90:
        raise ValueError("utoc too short")
    h = {
        "magic_hex": data[:16].hex(),
        "version": data[16],
        "header_size": struct.unpack_from("<I", data, 0x14)[0],
        "toc_entry_count": struct.unpack_from("<I", data, 0x18)[0],
        "compressed_block_entry_count": struct.unpack_from("<I", data, 0x1C)[0],
        "compressed_block_entry_size": struct.unpack_from("<I", data, 0x20)[0],
        "compression_method_name_count": struct.unpack_from("<I", data, 0x24)[0],
        "compression_method_name_length": struct.unpack_from("<I", data, 0x28)[0],
        "compression_block_size": struct.unpack_from("<I", data, 0x2C)[0],
        "directory_index_size": struct.unpack_from("<I", data, 0x30)[0],
        "partition_count": struct.unpack_from("<I", data, 0x34)[0],
        "container_id_hex": f"{struct.unpack_from('<Q', data, 0x38)[0]:016x}",
        "container_id_le_bytes_hex": data[0x38:0x40].hex(),
        "encryption_key_guid_hex": data[0x40:0x50].hex(),
        "toc_chunk_perfect_hash_seeds_count": struct.unpack_from("<I", data, 0x50)[0],
        "toc_chunks_without_perfect_hash_count": struct.unpack_from("<I", data, 0x54)[0],
    }
    return h


def _decode_block_entry(data, off):
    u64 = struct.unpack_from("<Q", data, off)[0]
    u32 = struct.unpack_from("<I", data, off + 8)[0]
    return {"offset": u64 & ((1 << 40) - 1), "csize": (u64 >> 40) & 0xFFFFFF,
            "usize": u32 & 0xFFFFFF, "method": (u32 >> 24) & 0xFF}


def parse_main_utoc(path: Path):
    data = path.read_bytes()
    h = _toc_header(data)
    h["file_size"] = len(data)
    # Verified layout: header (0x90) -> TOC entry region (24 bytes/entry) ->
    # compressed block entry table (12 bytes/entry) -> compression method names ->
    # mount point FString -> ... -> directory index -> 32-byte trailer.
    toc_end = h["header_size"] + h["toc_entry_count"] * 24
    blk_off = toc_end
    nblk, esz = h["compressed_block_entry_count"], h["compressed_block_entry_size"]
    if blk_off + nblk * esz > len(data):
        raise ValueError("main utoc block entry table out of range")
    blocks = [_decode_block_entry(data, blk_off + i * esz) for i in range(nblk)]
    bad = 0
    prev_off = -1
    for b in blocks:
        if not (b["offset"] >= prev_off and 0 < b["csize"] <= 0xFFFFFF and
                0 < b["usize"] <= h["compression_block_size"] and b["method"] in (0, 1)):
            bad += 1
        prev_off = b["offset"]
    name_off = blk_off + nblk * esz
    names = []
    mlen = h["compression_method_name_length"]
    for i in range(h["compression_method_name_count"]):
        raw = data[name_off + i * mlen:name_off + (i + 1) * mlen]
        names.append(raw.split(b"\x00")[0].decode("latin1", errors="replace"))
    mount_off = name_off + h["compression_method_name_count"] * mlen
    mount_point = None
    mlen_i = struct.unpack_from("<i", data, mount_off)[0] if mount_off + 4 <= len(data) else None
    if mlen_i is not None and 0 < mlen_i < 512 and mount_off + 4 + mlen_i <= len(data):
        mount_point = data[mount_off + 4:mount_off + 4 + mlen_i].rstrip(b"\x00").decode("utf-8", "replace")
    ucas_size = None
    ucas_side = path.with_suffix(".ucas")
    if ucas_side.is_file():
        ucas_size = ucas_side.stat().st_size
    methods = collections.Counter(b["method"] for b in blocks)
    last = blocks[-1]
    tail = 32
    di_off = len(data) - tail - h["directory_index_size"]
    h.update({
        "toc_entry_region_end_hex": hx(toc_end),
        "toc_entry_stride_bytes": (toc_end - h["header_size"]) // h["toc_entry_count"]
        if h["toc_entry_count"] else None,
        "compressed_block_entry_table_offset_hex": hx(blk_off),
        "compressed_block_entry_table_end_hex": hx(name_off),
        "block_entries_valid": nblk - bad,
        "block_entries_invalid": bad,
        "block_summary": {
            "count": nblk,
            "method_counts": {str(k): v for k, v in sorted(methods.items())},
            "total_compressed_bytes": sum(b["csize"] for b in blocks),
            "total_uncompressed_bytes": sum(b["usize"] for b in blocks),
            "first_block": blocks[0],
            "last_block": last,
            "last_block_end_offset": last["offset"] + last["csize"],
            "matches_ucas_size": (last["offset"] + last["csize"] == ucas_size) if ucas_size else None,
        },
        "compression_method_name_offset_hex": hx(name_off),
        "compression_method_names": names,
        "mount_point_offset_hex": hx(mount_off),
        "mount_point": mount_point,
        "directory_index_offset_hex": hx(di_off),
        "directory_index_size": h["directory_index_size"],
        "directory_index_end_hex": hx(di_off + h["directory_index_size"]),
        "trailer_bytes_hex": data[di_off + h["directory_index_size"]:].hex(),
        "layout_note": "Header -> TOC entry region (24 bytes x 5970) -> compressed block entry table "
                       "(12 bytes x 24930, all entries decode with method 0/1) -> compression method "
                       "names -> mount point -> directory index (derived from EOF minus trailer and "
                       "header DirectoryIndexSize) -> 32-byte trailer. Intermediate bytes between the "
                       "mount point and directory index were not decoded.",
    })
    return h


def parse_global_iostore(utoc_path: Path, ucas_path: Path):
    data = utoc_path.read_bytes()
    h = _toc_header(data)
    h["file_size"] = len(data)
    ucas_size = ucas_path.stat().st_size
    count = h["compressed_block_entry_count"]
    esz = h["compressed_block_entry_size"]
    block_start = None
    blocks = None
    for start in range(h["header_size"], min(len(data), h["header_size"] + 512)):
        if start + count * esz > len(data):
            break
        ents = [_decode_block_entry(data, start + i * esz) for i in range(count)]
        if ents[0]["offset"] != 0 or ents[0]["csize"] != h["compression_block_size"]:
            continue
        ok = True
        for i in range(1, count):
            if ents[i]["offset"] != ents[i - 1]["offset"] + ents[i - 1]["csize"]:
                ok = False
                break
        if not ok:
            continue
        if ents[-1]["offset"] + ents[-1]["csize"] > ucas_size:
            continue
        blocks = ents
        block_start = start
        break
    if block_start is None:
        raise ValueError("could not locate global.utoc block entry table")
    chunk_id = data[block_start - 26:block_start - 14]
    chunk_type = chunk_id[11]
    chunk_types = {0: "Invalid", 1: "ExportBundleData", 2: "BulkData", 3: "OptionalBulkData",
                   4: "MemoryMappedBulkData", 5: "ScriptObjects", 6: "ContainerHeader",
                   7: "ExportBundleData2", 8: "BulkData2"}
    uc = ucas_path.read_bytes()
    chunk_len = min(ucas_size, sum(b["usize"] for b in blocks))
    chunk = uc[:chunk_len]
    num, num_string_bytes, u32_8, u32_12 = struct.unpack_from("<IIII", chunk, 0)
    pos = 16 + num * 8
    str_start = pos + num * 2
    names = []
    o = str_start
    utf16 = 0
    for i in range(num):
        b0, b1 = chunk[pos + i * 2], chunk[pos + i * 2 + 1]
        is_utf16 = (b0 & 0x80) != 0
        ln = ((b0 & 0x7F) << 8) + b1
        if is_utf16:
            utf16 += 1
            names.append(chunk[o:o + ln * 2].decode("utf-16-le", errors="replace"))
            o += ln * 2
        else:
            names.append(chunk[o:o + ln].decode("utf-8", errors="replace"))
            o += ln
    script_names = sorted({n for n in names if re.fullmatch(r"/Script/[A-Za-z0-9_]+", n)})
    modules = sorted({n.split("/", 2)[2] for n in script_names})
    editor_like = [m for m in modules if EDITOR_LIKE_RE.search(m)]
    runtime_like = [m for m in modules if m not in set(editor_like)]
    project_kw = ("Bacchus", "Chobi", "SteamInputBridge", "LocalizeSystem", "UINavigation",
                  "PaperZD", "GameplayCameras", "GameplayMessage", "CustomThumbnail", "LowEntry", "ActorLocker")
    project_related = [m for m in modules if any(k in m for k in project_kw)]
    online_media_kw = ("EOS", "Steam", "Online", "AchievementBackend", "Electra", "TmvMedia",
                       "ApvMedia", "Bink", "Wmf", "Media", "Movie")
    online_media = [m for m in modules if any(k in m for k in online_media_kw)]
    eos_steam_names = sorted(n for n in names if ("EOS" in n or "Steam" in n or "AchievementBackend" in n))
    methods = collections.Counter(b["method"] for b in blocks)
    return {
        "utoc": dict(h, **{
            "block_entry_table_offset_hex": hx(block_start),
            "toc_entry_size_bytes": (block_start - h["header_size"]) // h["toc_entry_count"]
            if h["toc_entry_count"] else None,
            "layout_note": "Header -> 26-byte TOC entry (12-byte chunk id, type 5 ScriptObjects, "
                           "followed by size) -> 54 compressed block entries (12 bytes each, stored "
                           "uncompressed, method 0 at 0x10000 per block) -> 24-byte trailer. Block "
                           "offsets form a cumulative chain starting at 0 inside the chunk payload.",
        }),
        "ucas": {
            "file": GLOBAL_UCAS_REL, "file_size": ucas_size,
            "chunk_id_hex": chunk_id.hex(), "chunk_type_id": chunk_type,
            "chunk_type": chunk_types.get(chunk_type, f"Type{chunk_type}"),
            "chunk_offset": 0, "chunk_uncompressed_bytes": chunk_len,
            "blocks": {
                "count": len(blocks),
                "method_counts": {str(k): v for k, v in sorted(methods.items())},
                "total_compressed_bytes": sum(b["csize"] for b in blocks),
                "total_uncompressed_bytes": sum(b["usize"] for b in blocks),
                "first_block": blocks[0], "last_block": blocks[-1],
                "block_chain_end_offset": blocks[-1]["offset"] + blocks[-1]["csize"],
                "ucas_bytes_after_block_chain": ucas_size - (blocks[-1]["offset"] + blocks[-1]["csize"]),
                "utoc_trailing_bytes_hex": data[block_start + count * esz:].hex(),
            },
            "script_objects_name_table": {
                "header": {"name_count": num, "string_bytes": num_string_bytes,
                           "u32_at_8_hex": hx(u32_8), "u32_at_12": u32_12},
                "name_count_parsed": len(names), "utf16_name_count": utf16,
                "strings_start_hex": hx(str_start), "strings_end_hex": hx(o),
                "expected_strings_end_hex": hx(str_start + num_string_bytes),
                "strings_end_matches": o == str_start + num_string_bytes,
                "unparsed_tail_bytes": max(0, chunk_len - o),
            },
            "script_objects": {
                "script_package_names_count": len(script_names),
                "module_count": len(modules),
                "modules": modules,
                "editor_like_heuristic_count": len(editor_like),
                "editor_like_heuristic_modules": editor_like,
                "runtime_like_heuristic_count": len(runtime_like),
                "note": "Presence in global.ucas ScriptObjects name table proves the name is stored in "
                        "the container, not that the module is loaded by Shipping. Includes editor/plugin "
                        "script package names.",
                "project_related_modules": project_related,
                "online_media_modules": online_media,
                "eos_steam_related_names": eos_steam_names,
            },
        },
    }
# --------------------------------------------------------------------------- config summaries
def prefix_list(lines, prefix, key):
    out = []
    for ln in lines:
        lv = line_value(ln)
        if lv and lv[0] == prefix and lv[1] == key:
            out.append(lv[2])
    return out


def summarize_engine_ini(text):
    sections, order = parse_ini(text)
    wt = section_text(sections, "/Script/WindowsTargetPlatform.WindowsTargetSettings")
    wt_kv = plain_dict(wt)
    return {
        "section_names": order,
        "section_line_counts": {k: len(sections[k]) for k in order},
        "game_maps": plain_dict(section_text(sections, "/Script/EngineSettings.GameMapsSettings")),
        "renderer_settings": plain_dict(section_text(sections, "/Script/Engine.RendererSettings")),
        "windows_target_settings": {
            "key_values": wt_kv,
            "d3d11_targeted_shader_formats_added": prefix_list(wt, "+", "D3D11TargetedShaderFormats"),
            "d3d12_targeted_shader_formats_added": prefix_list(wt, "+", "D3D12TargetedShaderFormats"),
            "removed_lines": [l for l in wt if l.startswith("-")],
            "raw_lines": wt,
        },
        "hardware_targeting": plain_dict(section_text(sections, "/Script/HardwareTargeting.HardwareTargetingSettings")),
        "engine_settings": section_text(sections, "/Script/Engine.Engine"),
        "ui_settings": section_text(sections, "/Script/Engine.UserInterfaceSettings"),
        "system_settings": section_text(sections, "SystemSettings"),
        "slate_renderer": section_text(sections, "SlateRenderer"),
        "core_log": section_text(sections, "Core.Log"),
        "url": plain_dict(section_text(sections, "URL")),
        "audio": plain_dict(section_text(sections, "Audio")),
        "engine_audio_settings": plain_dict(section_text(sections, "/Script/Engine.AudioSettings")),
        "online_subsystem": plain_dict(section_text(sections, "OnlineSubsystem")),
        "online_subsystem_steam": plain_dict(section_text(sections, "OnlineSubsystemSteam")),
        "eossdk": plain_dict(section_text(sections, "EOSSDK")),
        "platform_features": plain_dict(section_text(sections, "PlatformFeatures")),
        "build_settings": plain_dict(section_text(sections, "/Script/BuildSettings.BuildSettings")),
        "asset_registry": section_text(sections, "AssetRegistry"),
        "core_redirects_line_count": len(section_text(sections, "CoreRedirects")),
        "collision_profile_line_count": len(section_text(sections, "/Script/Engine.CollisionProfile")),
        "garbage_collection": plain_dict(section_text(sections, "/Script/Engine.GarbageCollectionSettings")),
        "data_driven_cvars": section_text(sections, "/Script/Engine.DataDrivenConsoleVariableSettings"),
    }


def summarize_game_ini(text):
    sections, order = parse_ini(text)
    pkg_lines = section_text(sections, "/Script/UnrealEd.ProjectPackagingSettings")
    scalars, lists, removed = {}, {}, []
    for ln in pkg_lines:
        lv = line_value(ln)
        if not lv:
            continue
        if lv[0] == "":
            scalars[lv[1]] = lv[2]
        elif lv[0] == "+":
            lists.setdefault(lv[1], []).append(lv[2])
        else:
            removed.append(ln)

    def extract_paths(key):
        out = []
        for v in lists.get(key, []):
            m = re.search(r'(?:FilePath|Path)="([^"]*)"', v)
            out.append(m.group(1) if m else v)
        return out

    cultures = []
    for v in lists.get("CulturesToStage", []):
        if v not in cultures:
            cultures.append(v)
    staging_raw = section_text(sections, "Staging")
    st_sections, _ = parse_ini("[Staging]\n" + "\n".join(staging_raw))

    # EOS settings: never emit ProductId / ClientId / ClientSecret values.
    eos_raw = section_text(sections, "/Script/Bacchus.BCS_DeveloperSettings_EOS")
    eos = {"credentials_present_redacted": {}}
    deployments = []
    for ln in eos_raw:
        lv = line_value(ln)
        if lv and lv[1] in ("ProductId", "ClientId", "ClientSecret"):
            eos["credentials_present_redacted"][lv[1]] = bool(lv[2])
            eos["credentials_present_redacted"][lv[1] + "_length"] = len(lv[2])
            continue
        if lv and lv[0] == "" and lv[1] in ("DefaultDeploymentName", "ShippingDefaultDeploymentName"):
            eos[lv[1]] = lv[2]
        elif ln.startswith("+Deployments="):
            m = re.search(r'Name="([^"]+)"', ln)
            deployments.append(m.group(1) if m else "?")
    eos["deployment_names"] = deployments
    eos["deployment_sandbox_and_ids_omitted"] = True
    eos["note"] = "EOS ProductId/ClientId/ClientSecret are present in DefaultGame.ini and redacted here."

    ach_raw = section_text(sections, "/Script/Bacchus.BCS_DeveloperSettings_Achievement")
    ach = {"backend_classes": [], "epic_backend_classes": [], "achievements": [], "stats": []}
    for ln in ach_raw:
        lv = line_value(ln)
        if not lv:
            continue
        if lv[1] == "BackendClasses":
            ach["backend_classes"].append(lv[2])
        elif lv[1] == "EpicBackendClasses":
            ach["epic_backend_classes"].append(lv[2])
        elif lv[1] == "Achievements":
            m = re.search(r'Id="([^"]+)"', lv[2])
            if m:
                ach["achievements"].append(m.group(1))
        elif lv[1] == "Stats":
            m = re.search(r'Id="([^"]+)"', lv[2])
            if m:
                ach["stats"].append(m.group(1))
    ach["achievement_count"] = len(ach["achievements"])
    ach["stat_count"] = len(ach["stats"])

    demo_raw = section_text(sections, "/Script/Bacchus.BCS_DeveloperSettings_Demo")
    demo = {"scalars": {}, "list_counts": {}}
    for ln in demo_raw:
        lv = line_value(ln)
        if lv and lv[0] == "":
            demo["scalars"][lv[1]] = lv[2]
        elif lv and lv[0] == "+":
            demo["list_counts"][lv[1]] = demo["list_counts"].get(lv[1], 0) + 1

    user_settings_raw = section_text(sections, "/Script/Bacchus.BCS_DeveloperSettings_UserSettings")
    langs = []
    for v in plus_list(user_settings_raw, "SupportedLanguages"):
        cm = re.search(r'CultureName="([^"]+)"', v)
        sm = re.search(r'SteamLanguage="([^"]+)"', v)
        langs.append({"culture": cm.group(1) if cm else None, "steam_language": sm.group(1) if sm else None})

    return {
        "section_names": order,
        "section_line_counts": {k: len(sections[k]) for k in order},
        "general_project_settings": plain_dict(section_text(sections, "/Script/EngineSettings.GeneralProjectSettings")),
        "packaging_settings": {
            "scalars": scalars,
            "lists_raw": lists,
            "removed_lines": removed,
            "cultures_to_stage": cultures,
            "maps_to_cook": extract_paths("MapsToCook"),
            "directories_to_always_cook": extract_paths("DirectoriesToAlwaysCook"),
            "directories_to_never_cook": extract_paths("DirectoriesToNeverCook"),
            "directories_to_always_stage_as_ufs": extract_paths("DirectoriesToAlwaysStageAsUFS"),
            "directories_to_always_stage_as_nonufs": extract_paths("DirectoriesToAlwaysStageAsNonUFS"),
        },
        "staging": {
            "allowed_config_files": plus_list(staging_raw, "AllowedConfigFiles"),
            "disallowed_config_files": plus_list(staging_raw, "DisallowedConfigFiles"),
        },
        "demo": demo,
        "eos": eos,
        "achievement_settings": ach,
        "user_settings_languages": langs,
        "steam_input_settings": plain_dict(section_text(sections, "/Script/SteamInputBridge.SIB_SteamInputSettings")),
        "chobi_settings": plain_dict(section_text(sections, "/Script/Bacchus.BCS_ChobiSettings")),
        "chobi_script_settings": plain_dict(section_text(sections, "/Script/ChobiScript.CBS_Settings")),
        "gameplay_abilities_globals": section_text(sections, "/Script/GameplayAbilities.AbilitySystemGlobals"),
        "asset_manager_settings": section_text(sections, "/Script/Engine.AssetManagerSettings"),
        "bink_movie_player_settings": plain_dict(section_text(sections, "/Script/BinkMediaPlayer.BinkMoviePlayerSettings")),
        "commonui_settings": plain_dict(section_text(sections, "/Script/CommonUI.CommonUISettings")),
    }


def summarize_input_ini(text):
    sections, order = parse_ini(text)
    lines = section_text(sections, "/Script/Engine.InputSettings")
    non_axis = [l for l in lines if "AxisConfig" not in l]
    return {
        "section_names": order,
        "line_count": len(lines),
        "axis_config_count": sum(1 for l in lines if "AxisConfig" in l),
        "scalars": plain_dict(non_axis),
        "console_keys": prefix_list(lines, "+", "ConsoleKeys"),
        "non_axis_lines": non_axis,
    }


def summarize_uinav_ini(text):
    sections, _ = parse_ini(text)
    return {"section_names": list(sections), "values": {k: plain_dict(v) for k, v in sections.items()},
            "raw_lines": [l for v in sections.values() for l in v]}


def summarize_scalability_ini(text):
    sections, order = parse_ini(text)
    return {"section_names": order, "sections": {k: sections[k] for k in order}}


def summarize_gameplay_tags(text):
    sections, order = parse_ini(text)
    lines = section_text(sections, "/Script/GameplayTags.GameplayTagsSettings")
    tags, redirects = [], []
    for ln in lines:
        lv = line_value(ln)
        if lv and lv[1] == "GameplayTagList":
            m = re.search(r'Tag="([^"]+)"', lv[2])
            if m:
                tags.append(m.group(1))
        elif lv and lv[1] == "GameplayTagRedirects":
            om = re.search(r'OldTagName="([^"]+)"', lv[2])
            nm = re.search(r'NewTagName="([^"]+)"', lv[2])
            redirects.append({"old": om.group(1) if om else None, "new": nm.group(1) if nm else None})
    return {
        "section_names": order, "scalars": plain_dict(lines),
        "gameplay_tag_count": len(tags), "gameplay_tags": sorted(tags),
        "redirect_count": len(redirects), "redirects": redirects,
    }
# --------------------------------------------------------------------------- manifest / plugins
RUNTIME_MODULE_TYPES = ("Runtime", "RuntimeNoCommandlet", "RuntimeAndProgram")


def build_plugins(manifest, uproject, exe_scan, global_modules, text_source, config_hashes):
    up_plugins_list = uproject.get("Plugins", [])
    up_plugins = {p["Name"]: p for p in up_plugins_list}
    exe_pkgs = {x["name"] for x in exe_scan["script_packages"]}
    exe_pkg_set = {n[len("/Script/"):] for n in exe_pkgs if n.startswith("/Script/")}
    global_set = set(global_modules)
    eng_counts = exe_scan["source_paths"]["engine_plugin_source_counts"]
    proj_counts = exe_scan["source_paths"]["project_plugin_source_counts"]

    def normalize_file(f):
        p = f.replace("\\", "/")
        while p.startswith("../../../"):
            p = p[9:]
        return p

    plugins = []
    all_module_types = collections.Counter()
    for it in manifest.get("Contents", []):
        d = it["Descriptor"]
        rel = normalize_file(it["File"])
        name = Path(rel).name[:-len(".uplugin")]
        is_project = rel.startswith(f"{PROJECT}/Plugins/")
        origin = "project" if is_project else "engine"
        mods = []
        runtime_mods = []
        for m in d.get("Modules", []):
            mm = {"name": m.get("Name"), "type": m.get("Type"),
                  "loading_phase": m.get("LoadingPhase")}
            for k in ("PlatformAllowList", "PlatformDenyList", "TargetAllowList", "TargetConfigurationDenyList"):
                if m.get(k):
                    mm[k] = m[k]
            mods.append(mm)
            all_module_types[m.get("Type")] += 1
            if m.get("Type") in RUNTIME_MODULE_TYPES:
                runtime_mods.append(m.get("Name"))
        deps = [x.get("Name") for x in d.get("Plugins", [])]
        up = up_plugins.get(name)
        if up is None:
            uproj = {"status": "not_listed"}
        else:
            uproj = {"status": "enabled" if up.get("Enabled") else "disabled"}
            for k in ("TargetAllowList", "TargetConfigurationDenyList", "PlatformAllowList", "PlatformDenyList"):
                if up.get(k):
                    uproj[k] = up[k]
        # evidence cross-reference
        src_count = 0
        if origin == "engine" and rel.startswith("Engine/Plugins/"):
            root = rel.rsplit("/", 1)[0]
            src_count = eng_counts.get(root, 0)
        elif origin == "project":
            root = rel[len(f"{PROJECT}/Plugins/"):].rsplit("/", 1)[0]
            src_count = proj_counts.get("Bacchus/Plugins/" + root, 0)
        exe_mods = sorted(m for m in (x["name"] for x in mods) if m in exe_pkg_set)
        glob_mods = sorted(m for m in (x["name"] for x in mods) if m in global_set)
        ev = {}
        if src_count:
            ev["exe_source_path_count"] = src_count
        if exe_mods:
            ev["exe_script_packages"] = [f"/Script/{m}" for m in exe_mods]
        if glob_mods:
            ev["global_script_modules"] = glob_mods
        tok = {}
        for t in [name] + [x["name"] for x in mods]:
            if t and t in exe_scan["marker_counts"]:
                tok[t] = exe_scan["marker_counts"][t]
        if tok and origin == "project":
            ev["exe_token_counts"] = tok
        rec = {
            "name": name, "origin": origin, "path": rel,
            "category": d.get("Category"), "version_name": d.get("VersionName"),
            "version": d.get("Version"),
            "enabled_by_default": d.get("EnabledByDefault"),
            "installed": d.get("Installed", False),
            "is_beta": bool(d.get("IsBetaVersion", False)),
            "is_experimental": bool(d.get("IsExperimentalVersion", False)),
            "can_contain_content": d.get("CanContainContent"),
            "created_by": d.get("CreatedBy"),
            "modules": mods, "runtime_modules": runtime_mods, "dependencies": deps,
            "uproject": uproj,
        }
        if ev:
            rec["evidence"] = ev
        plugins.append(rec)
        if origin == "project":
            try:
                raw = text_source.read(rel)
                config_hashes[rel] = {"bytes": len(raw), "sha256": sha256_bytes(raw)}
            except Exception:
                pass

    manifest_names = {p["name"] for p in plugins}
    en = [p for p in up_plugins_list if p.get("Enabled")]
    dis = [p for p in up_plugins_list if not p.get("Enabled")]
    en_editor_only = [p["Name"] for p in en if p.get("TargetAllowList") == ["Editor"]]
    en_deny_shipping = [p["Name"] for p in en if "Shipping" in (p.get("TargetConfigurationDenyList") or [])]
    en_other = [p["Name"] for p in en
                if p["Name"] not in set(en_editor_only) and p["Name"] not in set(en_deny_shipping)]
    up_enabled_not_staged = sorted(p["Name"] for p in en if p["Name"] not in manifest_names)
    up_disabled_not_staged = sorted(p["Name"] for p in dis if p["Name"] not in manifest_names)
    staged_not_listed = sorted(p["name"] for p in plugins if p["name"] not in up_plugins)
    project_plugins = [p for p in plugins if p["origin"] == "project"]
    engine_plugins = [p for p in plugins if p["origin"] == "engine"]
    summary = {
        "uproject": {
            "engine_association": uproject.get("EngineAssociation"),
            "file_version": uproject.get("FileVersion"),
            "category": uproject.get("Category"),
            "description": uproject.get("Description"),
            "target_platforms": uproject.get("TargetPlatforms"),
            "modules": uproject.get("Modules", []),
            "plugin_entry_count": len(up_plugins_list),
            "enabled_count": len(en), "disabled_count": len(dis),
            "enabled_editor_only_count": len(en_editor_only),
            "enabled_editor_only": sorted(en_editor_only),
            "enabled_deny_shipping": sorted(en_deny_shipping),
            "enabled_other_count": len(en_other),
            "enabled_other": sorted(en_other),
            "disabled_names": sorted(p["Name"] for p in dis),
            "enabled_not_in_manifest": up_enabled_not_staged,
            "disabled_not_in_manifest": up_disabled_not_staged,
        },
        "staged_manifest": {
            "total": len(plugins), "project_plugins": len(project_plugins),
            "engine_plugins": len(engine_plugins),
            "module_type_counts": dict(sorted(all_module_types.items(), key=lambda kv: (-kv[1], kv[0]))),
            "runtime_type_module_count": sum(v for k, v in all_module_types.items() if k in RUNTIME_MODULE_TYPES),
            "staged_not_listed_in_uproject_count": len(staged_not_listed),
            "staged_not_listed_in_uproject": staged_not_listed,
            "project_plugins_not_listed_in_uproject": sorted(
                p["name"] for p in project_plugins if p["uproject"]["status"] == "not_listed"),
            "plugins_with_exe_evidence": sorted(
                p["name"] for p in plugins
                if any(k in p.get("evidence", {})
                       for k in ("exe_source_path_count", "exe_script_packages", "exe_token_counts"))),
            "plugins_with_global_script_modules": sorted(
                p["name"] for p in plugins if "global_script_modules" in p.get("evidence", {})),
            "plugins_with_any_evidence": sorted(p["name"] for p in plugins if "evidence" in p),
            "plugins": plugins,
        },
        "project_plugins": project_plugins,
    }
    return summary


def build_base_configs(texts):
    def sec(rel):
        return parse_ini(texts[rel])[0]

    bwe = sec("Engine/Config/Windows/BaseWindowsEngine.ini")
    ddi = sec("Engine/Config/Windows/DataDrivenPlatformInfo.ini")
    top = plain_dict(ddi.get("DataDrivenPlatformInfo", []))
    sm5 = plain_dict(ddi.get("ShaderPlatform PCD3D_SM5", []))
    sm6 = plain_dict(ddi.get("ShaderPlatform PCD3D_SM6", []))
    sm6_keys = ["Language", "MaxFeatureLevel", "ShaderFormat", "bIsPC", "bSupportsRayTracing",
                "bSupportsRayTracingShaders", "bSupportsInlineRayTracing", "bSupportsNanite",
                "bSupportsLumenGI", "bSupportsDistanceFields", "bSupportsComputeFramework",
                "bSupportsVariableRateShading", "bSupportsBindless", "bSupportsWorkGraphs",
                "bSupportsMeshShadersTier0", "bSupportsMeshShadersTier1", "bSupportsAdaptiveGBuffer",
                "bSupportsDxc", "EnablesHLSL2021ByDefault", "MaxSamplers",
                "StaticShaderBindingLayoutSupport", "SupportsMultiViewport", "bSupportsRealTypes"]
    return {
        "windows_target_base": {
            "sections": {k: bwe.get(k, []) for k in bwe},
        },
        "data_driven_platform_info": {
            "top_level": {k: top.get(k) for k in (
                "PlatformNameAliases", "IniParent", "TargetSettingsIniSectionName", "BinariesDirectoryName",
                "PlatformGroupName", "UBTPlatformName", "ICUDataVersion", "DefaultInputType",
                "bSupportsMouseAndKeyboard", "bSupportsGamepad", "bSupportsTouch", "bHasDedicatedGamepad",
                "bCanChangeGamepadType", "GlobalIdentifier") if k in top},
            "preview_platform_pcd3d_sm5_tooltip": next(
                (l.split("=", 1)[1] for l in ddi.get("PreviewPlatform PCD3D_SM5", []) if l.startswith("MenuTooltip=")), None),
            "shader_platform_pcd3d_sm5": sm5,
            "shader_platform_pcd3d_sm6_selected": {k: sm6.get(k) for k in sm6_keys if k in sm6},
        },
        "windows_game_ini": sec("Engine/Config/Windows/WindowsGame.ini"),
        "base_windows_game_ini": sec("Engine/Config/Windows/BaseWindowsGame.ini"),
        "windows_input_ini": sec("Engine/Config/Windows/WindowsInput.ini"),
        "base_windows_input_ini": sec("Engine/Config/Windows/BaseWindowsInput.ini"),
    }
def summarize_generic_ini(text):
    sections, order = parse_ini(text)
    return {"section_names": order, "line_counts": {k: len(sections[k]) for k in order},
            "sections": {k: sections[k] for k in order}}


def inspect_steam_settings(root: Path):
    """Inspect the Steamworks steam_settings directory, if present.

    The a05 build ships files under Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/
    steam_settings that look like a repack/emulator profile (configs.user.ini etc.).  They are
    recorded only as container context, never as authoritative retail metadata.
    """
    base = (root / "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings")
    out = {"path": "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings",
           "present": base.is_dir()}
    if not base.is_dir():
        return out
    files = sorted(p for p in base.rglob("*") if p.is_file())
    rels = [p.relative_to(base).as_posix() for p in files]
    out["file_count"] = len(files)
    out["image_file_count"] = sum(1 for r in rels if r.startswith("images/"))
    out["top_level_files"] = sorted(r for r in rels if "/" not in r)
    appid_path = base / "steam_appid.txt"
    if appid_path.is_file():
        out["steam_appid.txt"] = appid_path.read_text(encoding="utf-8", errors="replace").strip()
    for fname in ("configs.main.ini", "configs.app.ini", "configs.user.ini", "configs.overlay.ini"):
        f = base / fname
        if f.is_file():
            text = f.read_text(encoding="utf-8", errors="replace")
            sections, _ = parse_ini(text)
            keys = {}
            for sec, lines in sections.items():
                for ln in lines:
                    lv = line_value(ln)
                    if lv:
                        keys[lv[1]] = "[redacted]" if lv[1] in ("account_name",) else lv[2]
            out.setdefault("ini_files", {})[fname] = {"sections": list(sections), "keys": keys}
    for fname in ("depots.txt", "supported_languages.txt"):
        f = base / fname
        if f.is_file():
            lines = [l.strip() for l in f.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
            out[fname] = {"line_count": len(lines), "lines": lines}
    for fname in ("achievements.json", "stats.json"):
        f = base / fname
        if f.is_file():
            try:
                obj = json.loads(f.read_text(encoding="utf-8", errors="replace"))
            except Exception as ex:
                out[fname] = {"parse_error": str(ex)}
                continue
            items = obj if isinstance(obj, list) else (obj.get("achievements") or obj.get("stats") or [])
            names = []
            if isinstance(items, list):
                for it in items:
                    if isinstance(it, dict):
                        names.append(str(it.get("name") or it.get("id") or sorted(it.items())[0]))
            out[fname] = {"entry_count": len(items) if isinstance(items, list) else None,
                          "names_sample": sorted(names)[:8]}
    out["assessment"] = (
        "Likely repack/emulator artifact (Goldberg-style steam_settings layout with "
        "configs.user.ini/account_name). Names/AppID agree with project configs, but this "
        "directory is not treated as authoritative retail Steam metadata.")
    return out


def scan_launcher(data: bytes):
    """Strings of interest in the small root launcher executable."""
    res = {"size": len(data)}
    wide = sorted({m.group(0).decode("utf-16-le", errors="replace")
                   for m in re.finditer(rb"(?:[\x20-\x7e]\x00){5,}", data)})
    ascii_s = sorted({m.group(0).decode("latin1")
                      for m in re.finditer(rb"[\x20-\x7e]{6,}", data)})
    keys = ("Binaries\\Win64", "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "Engine\\Extras\\Redist", "GameInputRedist.msi", "vc_redist")
    res["wide_paths_matching"] = [s for s in wide if any(k.lower() in s.lower() for k in keys)][:12]
    res["strings_indicating"] = {
        "bootstrapper_mentions_Shipping_exe": any("Win64-Shipping.exe" in s for s in wide + ascii_s),
        "mentions_vc_redist": any("vc_redist" in s.lower() for s in wide + ascii_s),
        "mentions_GameInputRedist": any("GameInputRedist" in s for s in wide + ascii_s),
        "mentions_steam": any("steam" in s.lower() for s in wide + ascii_s),
        "mentions_eos": any("eossdk" in s.lower() for s in wide + ascii_s),
    }
    return res


def build_porting_implications(cfg_engine, cfg_game, plugins, pak_summary, global_info,
                               main_utoc, exe_pe, exe_scan):
    """Curated must-reproduce vs engine-only/online classification backed by the evidence above."""
    pack = cfg_game["packaging_settings"]
    wt = cfg_engine["windows_target_settings"]
    rs = cfg_engine["renderer_settings"]
    return {
        "must_reproduce": {
            "engine": {
                "version_line": "UE 5.8 (++UE5+Release-5.8-CL-58902052, Oct  6 2026)",
                "target": "Win64 Shipping (monolithic-style Shipping exe; PDB PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.pdb)",
                "note": "Clean-room PS4 runtime does not embed UE; this fixes the asset/container/script "
                        "formats and feature semantics to reproduce.",
            },
            "project_modules": [
                {"name": "BacchusBoot", "type": "Runtime", "loading_phase": "PostConfigInit"},
                {"name": "Bacchus", "type": "Runtime", "loading_phase": "Default"},
                {"name": "BacchusAutoPlay", "type": "Runtime", "loading_phase": "Default",
                 "note": "TargetConfigurationDenyList=[Shipping] in .uproject"},
                {"name": "BacchusEd", "type": "Editor", "loading_phase": "Default",
                 "note": "editor-only; not part of Shipping runtime"},
            ],
            "runtime_plugins": [
                "ChobiScript (Runtime module; Win64 allow-list in descriptor)",
                "GameplayCameras (Runtime + UncookedOnly + Editor modules; depends EnhancedInput/StateTree/TemplateSequence)",
                "CustomThumbnail (Runtime PreLoadingScreen + Editor module)",
                "GameplayMessageRouter (Runtime GameplayMessageRuntime; Epic plugin)",
                "LocalizeSystem (Runtime)",
                "LowEntryExtStdLib (Runtime LowEntryExtendedStandardLibrary PreDefault)",
                "PaperZD (Runtime PaperZD PreDefault; depends Paper2D/Niagara)",
                "SteamInputBridge (Runtime, CanContainContent=false; depends OnlineSubsystemSteam/EnhancedInput/GameplayAbilities) - platform input mapping layer",
                "UINavigation (Runtime UINavigation PreDefault + Editor; depends EnhancedInput)",
                "EnhancedInput, CommonUI/CommonInput, GameplayAbilities, StateTree, TargetingSystem, ModelViewViewModel, Niagara, Paper2D (engine runtime plugins staged/used)",
            ],
            "graphics": {
                "default_rhi": wt["key_values"].get("DefaultGraphicsRHI"),
                "shader_platform": wt.get("d3d11_targeted_shader_formats_added"),
                "shader_cache": "Engine/GlobalShaderCache-PCD3D_SM5.bin",
                "substrate": rs.get("r.Substrate"),
                "nanite_project_enabled": rs.get("r.Nanite.ProjectEnabled"),
                "lumen": {"DynamicGlobalIlluminationMethod": rs.get("r.DynamicGlobalIlluminationMethod"),
                          "ReflectionMethod": rs.get("r.ReflectionMethod")},
                "virtual_shadow_maps": rs.get("r.Shadow.Virtual.Enable"),
                "static_lighting": rs.get("r.AllowStaticLighting"),
                "mesh_distance_fields": rs.get("r.GenerateMeshDistanceFields"),
                "motion_blur": rs.get("r.DefaultFeature.MotionBlur"),
                "anti_aliasing_method": rs.get("r.AntiAliasingMethod"),
                "auto_exposure_method": rs.get("r.DefaultFeature.AutoExposure.Method") or rs.get("r.DefaultFeature.AutoExposure"),
                "custom_depth_stencil": rs.get("r.CustomDepth"),
                "platform_feature_flags": "DataDrivenPlatformInfo PCD3D_SM5: GPUScene/ComputeFramework/Lumen/DistanceFields/VRS on; Nanite/RayTracing off",
            },
            "containers": {
                "pak_version": 12,
                "pak_compression": "Oodle (method slot 'Oodle'); entry method 1",
                "compression_method_from_project": pack["scalars"].get("PackageCompressionMethod"),
                "iostore": "bUseIoStore=True; .utoc version 8; block size 65536",
                "pak_entry_count": pak_summary["entries_summary"]["count"],
                "major_extensions": {k: v for k, v in pak_summary["entries_summary"]["extension_counts"].items()
                                     if v >= 10},
                "global_script_objects": {
                    "container": "global.utoc/global.ucas",
                    "chunk_type": global_info["ucas"]["chunk_type"],
                    "name_count": global_info["ucas"]["script_objects_name_table"]["name_count_parsed"],
                    "script_module_count": global_info["ucas"]["script_objects"]["module_count"],
                },
            },
            "packaging_settings_relevant": {
                "UsePakFile": pack["scalars"].get("UsePakFile"),
                "bUseIoStore": pack["scalars"].get("bUseIoStore"),
                "bCompressed": pack["scalars"].get("bCompressed"),
                "PackageCompressionFormat": pack["scalars"].get("PackageCompressionFormat"),
                "PackageCompressionMethod": pack["scalars"].get("PackageCompressionMethod"),
                "bShareMaterialShaderCode": pack["scalars"].get("bShareMaterialShaderCode"),
                "bSkipEditorContent": pack["scalars"].get("bSkipEditorContent"),
                "bCookAll": pack["scalars"].get("bCookAll"),
                "bCookMapsOnly": pack["scalars"].get("bCookMapsOnly"),
                "maps_to_cook": pack["maps_to_cook"],
                "cultures_to_stage": pack["cultures_to_stage"],
                "shipped_build_note": "Actual binary is Shipping (-Win64-Shipping.exe, ShippingBuild string, "
                                      "Shipping PDB); DefaultGame.ini BuildConfiguration=PPBC_Development is the "
                                      "editor-side default and was overridden by the packaging command line.",
            },
            "localization": {
                "culture_count": len(pack["cultures_to_stage"]),
                "cultures": pack["cultures_to_stage"],
                "user_setting_languages": cfg_game["user_settings_languages"],
                "locres_count_in_pak": pak_summary["entries_summary"]["extension_counts"].get(".locres"),
            },
            "gameplay_config": {
                "default_map": cfg_engine["game_maps"].get("GameDefaultMap"),
                "game_instance": cfg_engine["game_maps"].get("GameInstanceClass"),
                "gameplay_tag_count": None,
                "achievement_count": cfg_game["achievement_settings"]["achievement_count"],
                "stat_count": cfg_game["achievement_settings"]["stat_count"],
                "mp4_movies": {
                    "count": pak_summary["movies"]["mp4_count"],
                    "total_uncompressed_bytes": pak_summary["movies"]["mp4_total_uncompressed_bytes"],
                },
            },
        },
        "engine_only_or_online": {
            "third_party_sdks_detected": {
                "EOSSDK-Win64-Shipping.dll": exe_scan["marker_counts"].get("EOSSDK-Win64-Shipping.dll"),
                "steam_api64.dll": exe_scan["marker_counts"].get("steam_api64.dll"),
                "XAudio2_9.dll": exe_scan["marker_counts"].get("XAudio2_9.dll"),
                "libvorbisfile_64.dll": exe_scan["marker_counts"].get("libvorbisfile_64.dll"),
                "GFSDK_Aftermath_Lib.x64.dll": "delay import (see executables.shipping.delay_import_dlls)",
                "d3d11/d3d12/XINPUT1_4/MFPlat/MFReadWrite/MF": "delay imports (Windows platform only)",
            },
            "online_subsystems": {
                "DefaultPlatformService": cfg_engine["online_subsystem"].get("DefaultPlatformService"),
                "OnlineSubsystemSteam": cfg_engine["online_subsystem_steam"],
                "EOSSDK": cfg_engine["eossdk"],
                "achievement_backends": cfg_game["achievement_settings"]["backend_classes"],
                "achievement_epic_backends": cfg_game["achievement_settings"]["epic_backend_classes"],
                "eos_settings": cfg_game["eos"],
                "note": "PS4 port can stub/replace EOS and Steam online services; preserve local achievement/"
                        "stat definitions and unlock semantics where the game logic depends on them.",
            },
            "editor_and_cook_only": {
                "uproject_plugins_editor_only_count": None,
                "examples": ["ActorLocker (Editor module only)", "BacchusEd",
                             "UncookedOnly/Editor modules of GameplayCameras, ChobiScript, PaperZD, UINavigation, "
                             "CustomThumbnail, LowEntryExtStdLib, GameplayMessageNodes"],
                "manifest_editor_only_note": "The staged .upluginmanifest includes Editor/UncookedOnly plugin "
                                             "descriptors (e.g. AudioWidgets, DeformerGraph, ComputeFramework, "
                                             "ControlRigPhysics, Takes, NamingTokens); descriptor staging does not "
                                             "mean Shipping loads them.",
            },
            "windows_platform": {
                "delay_import_dlls": "Direct3D 11/12, XInput 1.4, XAudio2_9, Media Foundation, GFSDK Aftermath, "
                                     "steam_api64, EOSSDK; must map to PS4 equivalents or clean-room fallbacks",
                "dx11_sm5_only": True,
                "awdl_note": "PS4 uses GNM/ShaderBinary; SM5/DXBC shaders in pak cannot be executed directly.",
            },
            "redacted": {
                "EOS_ProductId_ClientId_ClientSecret": "present in DefaultGame.ini, values withheld",
            },
        },
    }
# --------------------------------------------------------------------------- main
PROJECT_UPLUGIN_RELS = [
    f"{PROJECT}/Plugins/ActorLocker/ActorLocker.uplugin",
    f"{PROJECT}/Plugins/Cameras/GameplayCameras/GameplayCameras.uplugin",
    f"{PROJECT}/Plugins/ChobiScript/ChobiScript.uplugin",
    f"{PROJECT}/Plugins/CustomThumbnail/CustomThumbnail.uplugin",
    f"{PROJECT}/Plugins/GameplayMessageRouter/GameplayMessageRouter.uplugin",
    f"{PROJECT}/Plugins/LocalizeSystem/LocalizeSystem.uplugin",
    f"{PROJECT}/Plugins/LowEntryExtStdLib/LowEntryExtStdLib.uplugin",
    f"{PROJECT}/Plugins/PaperZD/PaperZD.uplugin",
    f"{PROJECT}/Plugins/SteamInputBridge/SteamInputBridge.uplugin",
    f"{PROJECT}/Plugins/UINavigation/UINavigation.uplugin",
]

TEXT_FILES = [
    f"{PROJECT}/{PROJECT}.uproject",
    f"{PROJECT}/Plugins/{PROJECT}.upluginmanifest",
    f"{PROJECT}/Config/DefaultEngine.ini",
    f"{PROJECT}/Config/DefaultGame.ini",
    f"{PROJECT}/Config/DefaultGameplayTags.ini",
    f"{PROJECT}/Config/DefaultInput.ini",
    f"{PROJECT}/Config/DefaultScalability.ini",
    f"{PROJECT}/Config/DefaultUINavSettings.ini",
    f"{PROJECT}/Plugins/Cameras/GameplayCameras/Config/DefaultGameplayCameras.ini",
    f"{PROJECT}/Plugins/PaperZD/Config/DefaultPaperZD.ini",
    f"{PROJECT}/Plugins/UINavigation/Config/DefaultUINavigation.ini",
    "Engine/Config/Windows/BaseWindowsEngine.ini",
    "Engine/Config/Windows/DataDrivenPlatformInfo.ini",
    "Engine/Config/Windows/WindowsGame.ini",
    "Engine/Config/Windows/BaseWindowsGame.ini",
    "Engine/Config/Windows/WindowsInput.ini",
    "Engine/Config/Windows/BaseWindowsInput.ini",
] + PROJECT_UPLUGIN_RELS


def collect_secret_values(game_ini_text):
    """Return EOS credential/deployment-id values purely to assert they never reach the output."""
    vals = []
    m = re.search(r"^\[/Script/Bacchus\.BCS_DeveloperSettings_EOS\]\s*$(.*?)(?=^\[|\Z)",
                  game_ini_text, re.M | re.S)
    if m:
        for ln in m.group(1).splitlines():
            lv = line_value(ln.strip())
            if lv and lv[1] in ("ProductId", "ClientId", "ClientSecret") and len(lv[2]) >= 4:
                vals.append(lv[2])
            if ln.strip().startswith("+Deployments="):
                for key in ("SandboxId", "DeploymentId"):
                    mm = re.search(key + r'="([^"]{4,})"', ln)
                    if mm:
                        vals.append(mm.group(1))
    return vals


def build_command_line_and_asset_hints(engine_ini, game_ini, pak, exe_scan):
    """Compact hints for task consumers: CLI-like strings and key asset locations."""
    mc = exe_scan["marker_counts"]
    switches = {}
    for tok in ("-ExecCmds", "-windowed", "-fullscreen", "-dx11", "-dx12", "-d3d11", "-d3d12",
                "-nullrhi", "-log", "-language", "-NoEOS", "NoEOS", "-NoSteam"):
        if tok in mc:
            switches[tok] = mc[tok]
    pack = game_ini["packaging_settings"]
    entries = pak["entries"]
    shader_entries = []
    for e in sorted(entries, key=lambda x: x["path"]):
        p = e["path"].replace("../../../", "")
        if "GlobalShaderCache" in p or p.endswith(".stinfo"):
            shader_entries.append({"path": p, "usize": e["usize"], "method": e["method"]})
    buckets = collections.Counter()
    for e in entries:
        p = e["path"].replace("../../../", "")
        parts = p.split("/")
        key = "/".join(parts[:2]) if len(parts) > 1 else parts[0]
        buckets[key] += 1
    return {
        "command_line_like_strings_in_shipping_exe": switches,
        "command_line_note": "Most tokens are generic UE engine command-line/help/error strings. "
                             "'-NoEOS'/'NoEOS' is the only project-specific-looking switch; it sits near "
                             "BacchusBoot / BacchusBootWindowTitle / /Script/Bacchus.BCS_UserSettingsSubsystem "
                             "UTF-16 strings (hypothesis: disables EOS startup; not runtime-verified).",
        "default_map": engine_ini["game_maps"].get("GameDefaultMap"),
        "editor_startup_map": engine_ini["game_maps"].get("EditorStartupMap"),
        "maps_to_cook": pack["maps_to_cook"],
        "directories_to_always_cook": pack["directories_to_always_cook"],
        "directories_to_never_cook": pack["directories_to_never_cook"],
        "directories_to_always_stage_as_ufs": pack["directories_to_always_stage_as_ufs"],
        "directories_to_always_stage_as_nonufs": pack["directories_to_always_stage_as_nonufs"],
        "shader_platform_artifacts_in_pak": shader_entries,
        "pak_top_level_bucket_counts": dict(sorted(buckets.items(), key=lambda kv: (-kv[1], kv[0]))),
        "extension_counts_in_pak": pak["summary"]["entries_summary"]["extension_counts"],
        "audio_class_reference": engine_ini.get("engine_audio_settings", {}).get("DefaultSoundClassName"),
        "steam_input_default_mappings": game_ini["steam_input_settings"].get("DefaultActionMappings"),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--original-root", default=r"C:\dgps4-cache\original",
                    help="extracted original game root (never committed)")
    ap.add_argument("--configs-dir", default=None,
                    help="directory with pak text entries (.ini/.uproject/.uplugin/.upluginmanifest) "
                         "extracted with the same staged relative layout")
    ap.add_argument("--kraken", default=None,
                    help="optional Kraken/Oodle decompressor CLI (in 0 clen ulen out)")
    ap.add_argument("--oodle-dll", default=None,
                    help="optional Oodle runtime DLL exporting OodleLZ_Decompress "
                         "(e.g. public OodleUE oodle-data-shared.dll); decompresses pak text "
                         "entries on demand instead of --configs-dir/--kraken")
    ap.add_argument("--out", default="analysis/metadata/engine.json")
    args = ap.parse_args(argv)

    root = Path(args.original_root)
    shipping_path = root / EXE_REL
    launcher_path = root / LAUNCHER_REL
    pak_path = root / PAK_REL
    utoc_path = root / UTOC_REL
    global_utoc_path = root / GLOBAL_UTOC_REL
    global_ucas_path = root / GLOBAL_UCAS_REL
    needed = [shipping_path, launcher_path, pak_path, utoc_path, global_utoc_path, global_ucas_path]
    missing = [str(p) for p in needed if not p.is_file()]
    if missing:
        ap.error("missing original files: " + "; ".join(missing))

    source_files = {}
    for label, p in (("shipping_exe", shipping_path), ("launcher_exe", launcher_path),
                     ("main_pak", pak_path), ("main_utoc", utoc_path),
                     ("global_utoc", global_utoc_path), ("global_ucas", global_ucas_path)):
        source_files[label] = {"path": p.relative_to(root).as_posix(),
                               "bytes": p.stat().st_size, "sha256": sha256_file(p)}

    shipping_data = shipping_path.read_bytes()
    launcher_data = launcher_path.read_bytes()
    shipping_pe = parse_pe(shipping_data)
    launcher_pe = parse_pe(launcher_data)
    exe_scan = scan_exe_strings(shipping_data)
    launcher_scan = scan_launcher(launcher_data)

    pak = parse_pak(pak_path, args.kraken, args.oodle_dll)
    main_utoc = parse_main_utoc(utoc_path)
    global_info = parse_global_iostore(global_utoc_path, global_ucas_path)
    source = TextSource(configs_dir=args.configs_dir, pak=pak, kraken=args.kraken,
                        oodle_dll=args.oodle_dll)

    texts = {}
    config_files = {}
    for rel in TEXT_FILES:
        raw = source.read(rel)
        texts[rel] = raw.decode("utf-8-sig", errors="replace")
        e = source.find_pak_entry(rel) if pak else None
        config_files[rel] = {
            "bytes": len(raw), "sha256": sha256_bytes(raw),
            "pak_usize": e["usize"] if e else None,
            "pak_method": e["method"] if e else None,
        }

    uproject = json.loads(texts[f"{PROJECT}/{PROJECT}.uproject"])
    manifest = json.loads(texts[f"{PROJECT}/Plugins/{PROJECT}.upluginmanifest"])
    engine_ini = summarize_engine_ini(texts[f"{PROJECT}/Config/DefaultEngine.ini"])
    game_ini = summarize_game_ini(texts[f"{PROJECT}/Config/DefaultGame.ini"])
    input_ini = summarize_input_ini(texts[f"{PROJECT}/Config/DefaultInput.ini"])
    uinav_ini = summarize_uinav_ini(texts[f"{PROJECT}/Config/DefaultUINavSettings.ini"])
    scalability_ini = summarize_scalability_ini(texts[f"{PROJECT}/Config/DefaultScalability.ini"])
    gameplay_tags = summarize_gameplay_tags(texts[f"{PROJECT}/Config/DefaultGameplayTags.ini"])
    plugin_configs = {
        "DefaultGameplayCameras.ini": summarize_generic_ini(
            texts[f"{PROJECT}/Plugins/Cameras/GameplayCameras/Config/DefaultGameplayCameras.ini"]),
        "DefaultPaperZD.ini": summarize_generic_ini(
            texts[f"{PROJECT}/Plugins/PaperZD/Config/DefaultPaperZD.ini"]),
        "DefaultUINavigation.ini": summarize_generic_ini(
            texts[f"{PROJECT}/Plugins/UINavigation/Config/DefaultUINavigation.ini"]),
    }
    base_configs = build_base_configs(texts)

    extra_hashes = {}
    plugins = build_plugins(manifest, uproject, exe_scan,
                            global_info["ucas"]["script_objects"]["modules"], source, extra_hashes)
    for rel, h in extra_hashes.items():
        config_files.setdefault(rel, {"bytes": h["bytes"], "sha256": h["sha256"],
                                      "pak_usize": None, "pak_method": None})

    implications = build_porting_implications(engine_ini, game_ini, plugins, pak["summary"],
                                              global_info, main_utoc, shipping_pe, exe_scan)
    implications["must_reproduce"]["gameplay_config"]["gameplay_tag_count"] = gameplay_tags["gameplay_tag_count"]
    implications["must_reproduce"]["gameplay_config"]["game_instance"] = engine_ini["game_maps"].get("GameInstanceClass")
    implications["engine_only_or_online"]["editor_and_cook_only"]["uproject_plugins_editor_only_count"] = \
        plugins["uproject"]["enabled_editor_only_count"]
    implications["engine_only_or_online"]["editor_and_cook_only"]["uproject_plugins_editor_only"] = \
        plugins["uproject"]["enabled_editor_only"]
    hints = build_command_line_and_asset_hints(engine_ini, game_ini, pak, exe_scan)

    def ev_offsets(s):
        for item in exe_scan["engine_version_offsets"]:
            if item["string"] == s or item.get("value") == s:
                return item["offsets"]
        return []

    engine_version = {
        "version": "5.8",
        "branch": "++UE5+Release-5.8",
        "changelist": "58902052",
        "build_version_string": "++UE5+Release-5.8-CL-58902052",
        "build_date": "Oct  6 2026",
        "host_program_version": "1110",
        "toolchain": {
            "compiler": "MSVC 14.44.35229 (VS2022)",
            "windows_sdk": "10.0.22621.0",
            "build_root": "D:\\build\\++UE5\\Sync",
            "source_roots": ["Z:\\UEVFS\\Root", "Z:\\UEVFS\\MSVC", "Z:\\UEVFS\\WinSDK"],
        },
        "evidence": {
            "source": "shipping_exe UTF-16LE strings",
            "utf16le_offsets": {
                "++UE5+Release-5.8": ev_offsets("++UE5+Release-5.8"),
                "Oct  6 2026": ev_offsets("Oct  6 2026"),
                "++UE5+Release-5.8-CL-58902052": ev_offsets("++UE5+Release-5.8-CL-58902052"),
                "1110": ev_offsets("1110"),
                "build_toolchain_env_path": ev_offsets(
                    "Z:\\UEVFS\\Root;D:\\build\\++UE5\\Sync;Z:\\UEVFS\\MSVC;"
                    "d:\\build\\AutoSDK\\Sync\\HostWin64\\Win64\\VS2022\\14.44.35229;Z:\\UEVFS\\WinSDK;"
                    "d:\\build\\AutoSDK\\Sync\\HostWin64\\Win64\\Windows Kits\\10.0.22621.0;"),
            },
            "uproject_engine_association": uproject.get("EngineAssociation"),
            "conflict_note": "Supersedes the earlier PROJECT_CONTEXT.md assumption of UE 5.5.x; no UE 5.5 "
                             "version strings were observed in the Shipping executable.",
        },
    }

    doc = {
        "schema": SCHEMA,
        "task": "a05",
        "generated_by": "tools/analyze_engine_metadata.py",
        "content_policy": {
            "original_game_files_committed": False,
            "secrets_redacted": ["EOS ProductId", "EOS ClientId", "EOS ClientSecret",
                                 "EOS deployment SandboxId/DeploymentId", "steam_settings account_name"],
            "notes": "Small derived metadata only; original binaries and containers stay in the local cache.",
        },
        "engine_version": engine_version,
        "source_files": dict(sorted(source_files.items())),
        "executables": {
            "shipping": dict(shipping_pe, file_size=len(shipping_data),
                             string_evidence=exe_scan),
            "launcher": dict(launcher_pe, file_size=len(launcher_data),
                             string_evidence=launcher_scan,
                             role="Root bootstrapper/launcher: checks VC++ redistributables/GameInput and "
                                  "starts <Project>\\Binaries\\Win64\\<Project>-Win64-Shipping.exe"),
        },
        "containers": {
            "main_pak": pak["summary"],
            "main_utoc": main_utoc,
            "global_iostore": global_info,
        },
        "configs": {
            "files": dict(sorted(config_files.items())),
            "uproject": uproject,
            "default_engine_ini": engine_ini,
            "default_game_ini": game_ini,
            "default_input_ini": input_ini,
            "default_uinav_settings_ini": uinav_ini,
            "default_scalability_ini": scalability_ini,
            "default_gameplay_tags_ini": gameplay_tags,
            "plugin_configs": plugin_configs,
            "engine_base_configs": base_configs,
        },
        "staging_and_plugins": plugins,
        "steam_settings_directory": inspect_steam_settings(root),
        "command_line_and_asset_hints": hints,
        "porting_implications": implications,
        "methodology_and_limits": [
            "All values are derived from the original Windows build files in --original-root and the "
            "staged pak text entries in --configs-dir.",
            "Pak is Unreal pak version 12 with an encrypted-index flag byte 0 from packaging; footer magic "
            "0x5A6F12E1 is located by scanning the tail, followed by version/index offset/size/SHA-1 and a "
            "160-byte block of five 32-byte compression method slots (first slot 'Oodle').",
            "Staged .upluginmanifest descriptors do not prove a plugin/module is loaded by the Shipping "
            "executable; runtime evidence comes from Shipping exe source paths, strings, delay imports, "
            "default configs and /Script packages.",
            "global.ucas ScriptObjects name table lists package and object names stored in the container, "
            "including editor-side script modules; presence is not runtime-load proof.",
            "Main .utoc verified layout: header (0x90) -> TOC entry region (24 bytes x 5970) -> compressed "
            "block entries (12 bytes x 24930; all entries valid) -> compression method names ('Oodle') -> "
            "mount point ('../../../') -> unexplained intermediate bytes -> directory index -> 32-byte "
            "trailer. The directory-index offset is derived as EOF - trailer(32) - DirectoryIndexSize; the "
            "intermediate region between the mount point and the directory index was not decoded.",
            "EOS deployment SandboxId/DeploymentId and ProductId/ClientId/ClientSecret were intentionally "
            "omitted from this file.",
            "steam_settings under Engine/Binaries/ThirdParty/Steamworks is likely a repack/emulator artifact "
            "and is not used as authoritative metadata.",
        ],
    }

    out_text = json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    for secret in collect_secret_values(texts[f"{PROJECT}/Config/DefaultGame.ini"]):
        if secret in out_text:
            raise RuntimeError("refusing to write output: a redacted EOS credential value would leak")
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(out_text, encoding="utf-8", newline="\n")

    print(f"wrote {out_path} ({len(out_text.encode('utf-8'))} bytes)")
    print("  engine:", f"UE {engine_version['version']} {engine_version['branch']} "
                      f"CL-{engine_version['changelist']} ({engine_version['build_date'].strip()})")
    print("  pak entries:", pak["summary"]["entries_summary"]["count"],
          "extensions:", pak["summary"]["entries_summary"]["extension_kind_count"])
    print("  global modules:", global_info["ucas"]["script_objects"]["module_count"],
          "names:", global_info["ucas"]["script_objects_name_table"]["name_count_parsed"])
    print("  plugins: manifest", plugins["staged_manifest"]["total"],
          "project", plugins["staged_manifest"]["project_plugins"],
          "| uproject enabled/disabled", plugins["uproject"]["enabled_count"],
          plugins["uproject"]["disabled_count"])
    print("  exe script packages:", exe_scan["script_packages_union_unique"],
          "| source paths:", exe_scan["source_paths"]["unique_total"])
    print("  config text files:", len(config_files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
