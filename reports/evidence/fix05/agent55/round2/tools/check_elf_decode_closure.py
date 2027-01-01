#!/usr/bin/env python3
"""Agent-12 fix05: verify that a PS4 ELF links a real video decode backend.

Stdlib-only ELF64 reader (no external tools). Checks the decode-hook closure
of a `drunken_goddess` PS4 ELF and classifies the hook factory symbols:

  * symbol table lookups (.symtab preferred, .dynsym fallback):
      _ZN2dg5video23ps4OpenH264HookCompiledEv
      _ZN2dg5video27createPs4OpenH264DecodeHookEv
      _ZN2dg5video21ps4FfmpegHookCompiledEv
      _ZN2dg5video25createPs4FfmpegDecodeHookEv
      WelsCreateDecoder / WelsDestroyDecoder
  * OpenH264 hook classification from the actual code bytes:
      ps4OpenH264HookCompiled:
        55 48 89 e5 31 c0 5d c3              -> False (stub, canonical)
        55 48 89 e5 b0 01 5d c3              -> True  (compiled in)
        anything else                         -> unknown (bytes shown)
      createPs4OpenH264DecodeHook:
        55 48 89 e5 48 89 f8 48 c7 07 00 00 00 00 5d c3
                                              -> stub (null writer)
        anything else (size > 16, alloc call) -> real implementation
  * DT_NEEDED shared libraries (.dynamic + linked strtab)
  * byte-string counts across the ELF image:
      ps4-openh264-software-decode, OpenH264 decode hook,
      OpenH264 decode hook: video track has zero size, WelsCreateDecoder,
      DG_VIDEO_ENABLE_OPENH264=ON, DG_VIDEO_ENABLE_OPENH264=OFF,
      OpenH264 v2.6.0 software decode hook, /app0/assets/shaders,
      ps4 gnm device, no PS4 decode backend available

    Note (measured against the canonical p95 ELF a1b86d9f): the literals
    `DG_VIDEO_ENABLE_OPENH264=ON`, `DG_VIDEO_ENABLE_OPENH264=OFF` and
    `OpenH264 v2.6.0 software decode hook` are present in BOTH the stub
    (OpenH264 OFF) and the real-hook (OpenH264 ON) binaries because the OFF
    build still embeds the unavailable/reason strings.  They are reported for
    diagnostics but are NOT used as positive closure gates.  require_openh264_ok
    requires the actual hook code bytes (`b0 01` in ps4OpenH264HookCompiled,
    non-stub factory), defined WelsCreateDecoder/WelsDestroyDecoder symbols and
    the hook-only strings `ps4-openh264-software-decode`,
    `OpenH264 decode hook` and `OpenH264 decode hook: video track has zero size`.

This is the closure gate proposed in
reports/evidence/fix05/agent12/ci_closure_and_archive_notes.md: a packaged ELF
that was built to include the OpenH264 software decoder must report
require_openh264_ok=true (and, for GNM packages, require_gnm_ok=true).

Usage:
  python tools/ps4/fix05/agent12/check_elf_decode_closure.py ELF [ELF ...]
      [--require-openh264] [--require-gnm] [--json-out FILE]

Exit codes: 0 = required closure present (or no requirement given),
1 = required closure missing, 2 = usage/parse error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.fix05.agent12.elf-decode-closure/1"

SYM_OPENH264_COMPILED = "_ZN2dg5video23ps4OpenH264HookCompiledEv"
SYM_OPENH264_CREATE = "_ZN2dg5video27createPs4OpenH264DecodeHookEv"
SYM_FFMPEG_COMPILED = "_ZN2dg5video21ps4FfmpegHookCompiledEv"
SYM_FFMPEG_CREATE = "_ZN2dg5video25createPs4FfmpegDecodeHookEv"
SYM_WELS_CREATE = "WelsCreateDecoder"
SYM_WELS_DESTROY = "WelsDestroyDecoder"

# Compiled-closure stubs emitted by the p95 sources when the hook is OFF.
STUB_COMPILED_FALSE = bytes.fromhex("554889e531c05dc3")
STUB_COMPILED_TRUE = bytes.fromhex("554889e5b0015dc3")
STUB_CREATE_NULL = bytes.fromhex("554889e54889f848c707000000005dc3")

STRING_NEEDLES = [
    "ps4-openh264-software-decode",
    "OpenH264 decode hook",
    "OpenH264 decode hook: video track has zero size",
    "WelsCreateDecoder",
    "DG_VIDEO_ENABLE_OPENH264=ON",
    "DG_VIDEO_ENABLE_OPENH264=OFF",
    "OpenH264 v2.6.0 software decode hook",
    "composition offsets (B-frame",
    "/app0/assets/shaders",
    "ps4 gnm device",
    "no PS4 decode backend available",
]

SHT_PROGBITS = 1
SHT_SYMTAB = 2
SHT_STRTAB = 3
SHT_DYNAMIC = 6
SHT_DYNSYM = 11
SHF_ALLOC = 0x2

DT_NEEDED = 1
DT_NULL = 0


class ElfError(Exception):
    pass


def _u16(data: bytes, off: int) -> int:
    return struct.unpack_from("<H", data, off)[0]


def _u32(data: bytes, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


def _u64(data: bytes, off: int) -> int:
    return struct.unpack_from("<Q", data, off)[0]


def _cstr(blob: bytes, off: int) -> str:
    if off < 0 or off >= len(blob):
        return ""
    end = blob.find(b"\0", off)
    if end < 0:
        end = len(blob)
    return blob[off:end].decode("utf-8", errors="replace")


def _parse_sections(data: bytes):
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ElfError("not an ELF file")
    if data[4] != 2:
        raise ElfError("not ELF64")
    if data[5] != 1:
        raise ElfError("not little-endian")
    machine = _u16(data, 0x12)
    e_shoff = _u64(data, 0x28)
    e_shentsize = _u16(data, 0x3A)
    e_shnum = _u16(data, 0x3C)
    e_shstrndx = _u16(data, 0x3E)
    if e_shoff == 0 or e_shnum == 0 or e_shentsize < 64:
        raise ElfError("ELF has no usable section header table")
    sections = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        if off + 64 > len(data):
            raise ElfError(f"section header {i} out of bounds")
        sections.append(
            {
                "index": i,
                "name_off": _u32(data, off),
                "type": _u32(data, off + 4),
                "flags": _u64(data, off + 8),
                "addr": _u64(data, off + 16),
                "offset": _u64(data, off + 24),
                "size": _u64(data, off + 32),
                "link": _u32(data, off + 40),
                "info": _u32(data, off + 44),
                "entsize": _u64(data, off + 56),
            }
        )
    shstr = b""
    if 0 <= e_shstrndx < len(sections):
        s = sections[e_shstrndx]
        shstr = data[s["offset"] : s["offset"] + s["size"]]
    for sec in sections:
        sec["name"] = _cstr(shstr, sec["name_off"])
    return machine, sections


def _read_symbols(data: bytes, sections, sym_type: int):
    out = {}
    for sec in sections:
        if sec["type"] != sym_type:
            continue
        if not (0 <= sec["link"] < len(sections)):
            continue
        strtab = sections[sec["link"]]
        str_blob = data[strtab["offset"] : strtab["offset"] + strtab["size"]]
        entsize = sec["entsize"] or 24
        count = sec["size"] // entsize
        for i in range(count):
            off = sec["offset"] + i * entsize
            if off + 24 > len(data):
                break
            st_name = _u32(data, off)
            st_info = data[off + 4]
            st_value = _u64(data, off + 8)
            st_size = _u64(data, off + 16)
            name = _cstr(str_blob, st_name)
            if not name:
                continue
            bind = st_info >> 4
            kind = st_info & 0xF
            prev = out.get(name)
            # Prefer defined global symbols over undefined/local ones.
            candidate = {
                "name": name,
                "value": st_value,
                "size": st_size,
                "bind": bind,
                "kind": kind,
                "table": sec["name"],
            }
            if prev is None or (prev["value"] == 0 and st_value != 0):
                out[name] = candidate
    return out


def _file_offset_for_vaddr(sections, vaddr: int):
    for sec in sections:
        if sec["type"] != SHT_PROGBITS:
            continue
        start = sec["addr"]
        end = start + sec["size"]
        if start <= vaddr < end:
            return sec["offset"] + (vaddr - start)
    return None


def _sym_code(data: bytes, sections, sym):
    if sym is None or sym["value"] == 0:
        return None
    off = _file_offset_for_vaddr(sections, sym["value"])
    if off is None:
        return None
    size = sym["size"] if sym["size"] > 0 else 32
    size = min(size, 4096)
    return data[off : off + size]


def _classify_compiled(code):
    if code is None:
        return {"present": False, "returns_true": None, "classification": "missing"}
    head = code[: len(STUB_COMPILED_FALSE)]
    if head == STUB_COMPILED_FALSE:
        return {"present": True, "returns_true": False, "classification": "stub_false"}
    if head == STUB_COMPILED_TRUE:
        return {"present": True, "returns_true": True, "classification": "compiled_true"}
    # A compiled-in hook returns 1 via a non-trivial sequence; report unknown
    # with bytes rather than guessing.
    return {"present": True, "returns_true": None, "classification": "non_stub_other"}


def _classify_create(code):
    if code is None:
        return {"present": False, "is_stub": None, "classification": "missing"}
    head = code[: len(STUB_CREATE_NULL)]
    if head == STUB_CREATE_NULL:
        return {"present": True, "is_stub": True, "classification": "stub_null_writer"}
    # Real hook: operator new(0x200) + memset + vtable store follows the prologue.
    alloc = b"\xbf\x00\x02\x00\x00" in code[:48]  # movl $0x200, %edi
    return {
        "present": True,
        "is_stub": False,
        "classification": "real_alloc_0x200" if alloc else "non_stub_other",
        "bytes_prefix_hex": code[:48].hex(),
    }


def _needed(data: bytes, sections):
    out = []
    for sec in sections:
        if sec["type"] != SHT_DYNAMIC:
            continue
        if not (0 <= sec["link"] < len(sections)):
            continue
        strsec = sections[sec["link"]]
        str_blob = data[strsec["offset"] : strsec["offset"] + strsec["size"]]
        entsize = sec["entsize"] or 16
        count = sec["size"] // entsize
        for i in range(count):
            off = sec["offset"] + i * entsize
            if off + 16 > len(data):
                break
            tag = _u64(data, off)
            val = _u64(data, off + 8)
            if tag == DT_NULL:
                break
            if tag == DT_NEEDED:
                out.append(_cstr(str_blob, val))
    return out


def inspect_elf(path: Path):
    data = path.read_bytes()
    machine, sections = _parse_sections(data)
    syms = _read_symbols(data, sections, SHT_SYMTAB)
    if not syms:
        syms = _read_symbols(data, sections, SHT_DYNSYM)
    symtab_used = "symtab" if any(s["type"] == SHT_SYMTAB for s in sections) else "dynsym"
    openh264_compiled = _classify_compiled(_sym_code(data, sections, syms.get(SYM_OPENH264_COMPILED)))
    openh264_create = _classify_create(_sym_code(data, sections, syms.get(SYM_OPENH264_CREATE)))
    ffmpeg_compiled = _classify_compiled(_sym_code(data, sections, syms.get(SYM_FFMPEG_COMPILED)))
    ffmpeg_create = _classify_create(_sym_code(data, sections, syms.get(SYM_FFMPEG_CREATE)))
    strings = {needle: data.count(needle.encode("utf-8")) for needle in STRING_NEEDLES}
    needed = _needed(data, sections)

    openh264_ok = bool(
        openh264_compiled.get("returns_true") is True
        and openh264_create.get("is_stub") is False
        and SYM_WELS_CREATE in syms
        and SYM_WELS_DESTROY in syms
        and syms[SYM_WELS_CREATE]["value"] != 0
        and strings.get("ps4-openh264-software-decode", 0) >= 1
        and strings.get("OpenH264 decode hook", 0) >= 1
        and strings.get("OpenH264 decode hook: video track has zero size", 0) >= 1
    )
    gnm_ok = bool(
        strings.get("/app0/assets/shaders", 0) >= 1
        and strings.get("ps4 gnm device", 0) >= 1
        and "libSceGnmDriver.so" in needed
    )

    def sym_row(name, sym):
        if sym is None:
            return None
        code = _sym_code(data, sections, sym)
        return {
            "name": name,
            "value": f"0x{sym['value']:x}",
            "size": sym["size"],
            "bind": sym["bind"],
            "kind": sym["kind"],
            "table": sym["table"],
            "code_hex_prefix": code[:32].hex() if code else None,
        }

    return {
        "path": str(path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "machine_hex": f"0x{machine:x}",
        "symbol_table_used": symtab_used,
        "sections": {s["name"]: {"type": s["type"], "addr": f"0x{s['addr']:x}", "size": s["size"]} for s in sections if s["name"] in (".text", ".rodata", ".dynamic", ".dynstr", ".dynsym", ".symtab", ".strtab")},
        "symbols": {
            SYM_OPENH264_COMPILED: sym_row(SYM_OPENH264_COMPILED, syms.get(SYM_OPENH264_COMPILED)),
            SYM_OPENH264_CREATE: sym_row(SYM_OPENH264_CREATE, syms.get(SYM_OPENH264_CREATE)),
            SYM_FFMPEG_COMPILED: sym_row(SYM_FFMPEG_COMPILED, syms.get(SYM_FFMPEG_COMPILED)),
            SYM_FFMPEG_CREATE: sym_row(SYM_FFMPEG_CREATE, syms.get(SYM_FFMPEG_CREATE)),
            SYM_WELS_CREATE: sym_row(SYM_WELS_CREATE, syms.get(SYM_WELS_CREATE)),
            SYM_WELS_DESTROY: sym_row(SYM_WELS_DESTROY, syms.get(SYM_WELS_DESTROY)),
        },
        "hooks": {
            "ps4OpenH264HookCompiled": openh264_compiled,
            "createPs4OpenH264DecodeHook": openh264_create,
            "ps4FfmpegHookCompiled": ffmpeg_compiled,
            "createPs4FfmpegDecodeHook": ffmpeg_create,
        },
        "wels_symbols_present": {
            SYM_WELS_CREATE: SYM_WELS_CREATE in syms,
            SYM_WELS_DESTROY: SYM_WELS_DESTROY in syms,
        },
        "strings": strings,
        "needed": needed,
        "require_openh264_ok": openh264_ok,
        "require_gnm_ok": gnm_ok,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("elfs", nargs="+", type=Path)
    parser.add_argument("--require-openh264", action="store_true",
                        help="fail (exit 1) unless every ELF links the real OpenH264 hook")
    parser.add_argument("--require-gnm", action="store_true",
                        help="fail (exit 1) unless every ELF carries the GNM backend closure")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    report = {
        "schema": SCHEMA,
        "tool": "tools/ps4/fix05/agent12/check_elf_decode_closure.py",
        "tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "elfs": [],
    }
    rc = 0
    for elf in args.elfs:
        try:
            row = inspect_elf(elf)
        except (OSError, ElfError) as exc:
            print(f"ERROR {elf}: {exc}", file=sys.stderr)
            return 2
        report["elfs"].append(row)
        h = row["hooks"]
        print(
            f"{elf}: bytes={row['bytes']} sha256={row['sha256']} "
            f"openh264_compiled={h['ps4OpenH264HookCompiled']['classification']} "
            f"openh264_create={h['createPs4OpenH264DecodeHook']['classification']} "
            f"ffmpeg_compiled={h['ps4FfmpegHookCompiled']['classification']} "
            f"wels={row['wels_symbols_present'][SYM_WELS_CREATE]}/{row['wels_symbols_present'][SYM_WELS_DESTROY]} "
            f"openh264_ok={row['require_openh264_ok']} gnm_ok={row['require_gnm_ok']}"
        )
        print(
            "  strings: "
            + ", ".join(f"{k}={v}" for k, v in row["strings"].items())
        )
        print("  needed: " + ", ".join(row["needed"]))
        if args.require_openh264 and not row["require_openh264_ok"]:
            print(f"  FAIL: {elf} does not link the real OpenH264 decode hook", file=sys.stderr)
            rc = 1
        if args.require_gnm and not row["require_gnm_ok"]:
            print(f"  FAIL: {elf} does not carry the GNM backend closure", file=sys.stderr)
            rc = 1
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {args.json_out}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
