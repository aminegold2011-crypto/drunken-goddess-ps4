#!/usr/bin/env python3
"""scan_text.py - deterministic localization/text/font inventory for the
Drunken Goddess Reflux original Windows UE5 shipping build (board task a12).

What it reads (all read-only, from the extracted original cache):
  * Content/Paks/<Game>-Windows.pak   (UE Pak v12, Utf8PakDirectory, Oodle blocks)
  * Content/Paks/<Game>-Windows.utoc  (IoStore TOC v8) + .ucas (Oodle blocks)
  * Content/Paks/global.utoc/.ucas    (IoStore container header, metadata only)
  * Engine/.../steam_settings/*.json, supported_languages.txt, Roboto-Medium.ttf
  * Binaries/Win64/<Game>-Win64-Shipping.exe (key/value presence probe only)

What it extracts:
  * the 17 DA_LocalizeTextData_*.uasset packages (Zen packages inside IoStore
    ExportBundleData chunks): the 15-language game text table (keys, counts,
    hashes, small samples, full key list, key format statistics)
  * all 49 .locres files (UE LocRes v1 and v3) and 4 .locmeta files in the pak
  * all 32 .ufont and 15 .ttf files in the pak (each .ufont payload is a raw
    sfnt/TTF font after a 4-byte prefix); parses `cmap` for real codepoint
    coverage and compares it with the characters actually used by each
    language's game text
  * composite font chains from Font_Main.uasset / Font_Heading.uasset
  * Steam achievements/stats/supported languages and the Steam overlay font

Oodle: pak blocks and IoStore blocks are Oodle-compressed. Pass a legal copy of
the Oodle data shared library with --oodle-dll (or set OODLE_DLL). This script
was validated with `oodle-data-shared.dll` from the public WorkingRobot/OodleUE
release 2026-06-04-1357 (Oodle 2.9.16). The library is NOT committed to the
repo. If it is missing, the scanner still inventories containers, the pak
directory, the 4 locmeta files and the 23 uncompressed locres files, and marks
the compressed parts as skipped.

Usage:
  python tools/ue5/scan_text.py --original-root C:\\dgps4-cache\\original \
      --oodle-dll path\\to\\oodle-data-shared.dll \
      --out analysis/text/text_catalog.json

The output is deterministic (no timestamps, sorted keys, paths relative to the
game directory).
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
from pathlib import Path

SCHEMA = "dgps4.text_catalog.v1"

PAK_FOOTER_SIZE = 221
PAK_MAGIC = 0x5A6F12E1
IOSTORE_MAGIC = bytes.fromhex("2d3d3d2d2d3d3d2d2d3d3d2d2d3d3d2d")
LOCRES_MAGIC = bytes.fromhex("0e147475674a03fc4a15909dc3377f1b")
LOCMETA_MAGIC = bytes.fromhex("4fee4ca1684855836c4c46bd70da507c")
ZEN_MAGIC = 0x9E2A83C1
SFNT_MAGICS = (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1")

GAME_DIR_NAME = "PUKEY_GODDESS_SHOT_TRICK"
PAK_BASENAME = "PUKEY_GODDESS_SHOT_TRICK-Windows"

# Steam supported_languages.txt codes -> BCP-47 tags used by the game text.
STEAM_TO_BCP47 = {
    "brazilian": "pt-br",
    "english": "en",
    "french": "fr",
    "german": "de",
    "italian": "it",
    "japanese": "ja",
    "koreana": "ko",
    "latam": "es-419",
    "polish": "pl",
    "russian": "ru",
    "schinese": "zh-hans",
    "spanish": "es",
    "tchinese": "zh-hant",
    "thai": "th",
    "turkish": "tr",
}

CHUNK_TYPE_NAMES = {
    1: "ExportBundleData (uasset/umap packages)",
    2: "BulkData (ubulk)",
    6: "ContainerHeader",
    8: "ShaderCodeLibrary (ushaderbytecode)",
    9: "ShaderCode (not in directory index)",
}

FONT_BLOCKS = [
    ("basic_latin", 0x20, 0x7E),
    ("latin1_supplement", 0xA0, 0xFF),
    ("latin_ext_a", 0x100, 0x17F),
    ("greek", 0x370, 0x3FF),
    ("cyrillic", 0x400, 0x4FF),
    ("general_punctuation", 0x2000, 0x206F),
    ("letterlike_symbols", 0x2100, 0x214F),
    ("arrows", 0x2190, 0x21FF),
    ("math_operators", 0x2200, 0x22FF),
    ("box_drawing", 0x2500, 0x257F),
    ("geometric_shapes", 0x25A0, 0x25FF),
    ("hiragana", 0x3040, 0x309F),
    ("katakana", 0x30A0, 0x30FF),
    ("cjk_unified", 0x4E00, 0x9FFF),
    ("hangul_syllables", 0xAC00, 0xD7A3),
    ("thai", 0x0E00, 0x0E7F),
    ("tibetan", 0x0F00, 0x0FFF),
    ("emoji", 0x1F300, 0x1FAFF),
    ("cjk_ext_b", 0x20000, 0x2A6DF),
]

OODLE_PROVIDER = (
    "WorkingRobot/OodleUE release 2026-06-04-1357 (Oodle 2.9.16), "
    "bin/oodle-data-shared.dll"
)


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def truncate(text: str, limit: int) -> str:
    text = text.replace("\r\n", "\n")
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)] + "..."


def read_fstring(buf: bytes, off: int):
    """UE FString: int32 length; >0 ANSI/UTF-8 with NUL, <0 UTF-16LE with NUL."""
    (n,) = struct.unpack_from("<i", buf, off)
    off += 4
    if n == 0:
        return "", off
    if n > 0:
        raw = buf[off : off + n]
        off += n
        if raw.endswith(b"\x00"):
            raw = raw[:-1]
        return raw.decode("utf-8", "replace"), off
    m = -n
    raw = buf[off : off + m * 2]
    off += m * 2
    if raw.endswith(b"\x00\x00"):
        raw = raw[:-2]
    return raw.decode("utf-16le", "replace"), off


def normalize_pak_path(path: str) -> str:
    for prefix in ("../../../", "../../", "../"):
        if path.startswith(prefix):
            return path[len(prefix) :]
    return path


def extract_fstring_runs(data: bytes, max_chars: int = 1024) -> list:
    """Heuristically recover FString-like runs from a serialized UObject payload.

    Scans every byte offset for an int32 length followed by NUL-terminated UTF-8
    (positive length) or UTF-16LE (negative length) printable text. Used for the
    credits DataTables, which do not use the DA_LocalizeTextData_* layout.
    """
    out = []
    n = len(data)
    for off in range(0, max(0, n - 4)):
        (ln,) = struct.unpack_from("<i", data, off)
        if 0 < ln <= max_chars * 4 + 1 and off + 4 + ln <= n:
            raw = data[off + 4 : off + 4 + ln]
            if not raw.endswith(b"\x00"):
                continue
            try:
                text = raw[:-1].decode("utf-8")
            except UnicodeDecodeError:
                continue
            if 1 <= len(text) <= max_chars and all(
                ch.isprintable() or ch in "\t\n\r" for ch in text
            ):
                out.append({"offset": off, "encoding": "utf-8", "text": text})
        elif ln < 0:
            m = -ln
            if m <= max_chars + 1 and off + 4 + m * 2 <= n:
                raw = data[off + 4 : off + 4 + m * 2]
                if not raw.endswith(b"\x00\x00"):
                    continue
                try:
                    text = raw[:-2].decode("utf-16le")
                except UnicodeDecodeError:
                    continue
                if 1 <= len(text) <= max_chars and all(
                    ch.isprintable() or ch in "\t\n\r" for ch in text
                ):
                    out.append(
                        {"offset": off, "encoding": "utf-16le", "text": text}
                    )
    return out


def script_counts(strings: list) -> dict:
    counts = collections.Counter()
    for s in strings:
        for ch in s:
            c = ord(ch)
            if c < 128:
                if ch.isalnum():
                    counts["ascii_alnum"] += 1
                elif ch.isspace():
                    continue
                else:
                    counts["ascii_symbol"] += 1
            elif 0x3040 <= c <= 0x30FF or 0x31F0 <= c <= 0x31FF:
                counts["kana"] += 1
            elif 0x4E00 <= c <= 0x9FFF or 0x3400 <= c <= 0x4DBF:
                counts["han"] += 1
            elif 0xAC00 <= c <= 0xD7AF:
                counts["hangul"] += 1
            elif 0x0400 <= c <= 0x04FF:
                counts["cyrillic"] += 1
            elif 0x0E00 <= c <= 0x0E7F:
                counts["thai"] += 1
            else:
                counts["other_non_ascii"] += 1
    return dict(sorted(counts.items()))


# --------------------------------------------------------------------------- #
# Oodle
# --------------------------------------------------------------------------- #
class OodleDecoder:
    def __init__(self, dll_path: Path):
        self.path = str(dll_path)
        self.dll_name = Path(dll_path).name
        self.dll_sha256 = sha256_file(Path(dll_path))
        self._dll = ctypes.CDLL(self.path)
        fn = self._dll.OodleLZ_Decompress
        fn.restype = ctypes.c_int64
        fn.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int64,
            ctypes.c_void_p,
            ctypes.c_int64,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_void_p,
            ctypes.c_int64,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_int64,
            ctypes.c_int32,
        ]
        self._fn = fn

    def decompress(self, data: bytes, usize: int) -> bytes:
        out = ctypes.create_string_buffer(usize)
        # OodleLZ_Decompress(src, srcLen, dst, dstLen, fuzzSafe=1,
        #                    checkCRC=0, verbosity=0, ..., threadPhase=0)
        got = self._fn(
            data, len(data), out, usize, 1, 0, 0, None, 0, None, None, None, 0, 0
        )
        if got != usize:
            raise RuntimeError(
                "OodleLZ_Decompress returned %d, expected %d" % (got, usize)
            )
        return out.raw


def find_oodle(explicit: str | None, disabled: bool = False) -> Path | None:
    if disabled:
        return None
    candidates = []
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise SystemExit("ERROR: --oodle-dll not found: %s" % explicit)
        candidates.append(p)
    env = os.environ.get("OODLE_DLL")
    if env:
        candidates.append(Path(env))
    here = Path(__file__).resolve().parent
    tmp = os.environ.get("TEMP") or os.environ.get("TMP")
    names = ("oodle-data-shared.dll", "oo2core_9_win64.dll", "oo2core_8_win64.dll")
    for name in names:
        candidates.append(here / name)
        candidates.append(Path.cwd() / name)
        if tmp:
            candidates.append(Path(tmp) / "opencode" / "oodle" / name)
    for p in candidates:
        if p.is_file():
            return p
    return None


# --------------------------------------------------------------------------- #
# Pak v12 reader (own implementation, validated against all 4633 entries)
# --------------------------------------------------------------------------- #
class PakReader:
    def __init__(self, path: Path, oodle: OodleDecoder | None):
        self.path = Path(path)
        self.size = self.path.stat().st_size
        self.oodle = oodle
        self.f = open(self.path, "rb")
        f = self.f
        f.seek(self.size - PAK_FOOTER_SIZE)
        foot = f.read(PAK_FOOTER_SIZE)
        self.encrypted_index = foot[16]
        magic, version = struct.unpack_from("<II", foot, 17)
        if magic != PAK_MAGIC:
            raise ValueError("bad pak magic 0x%08x" % magic)
        if version != 12:
            raise ValueError("unexpected pak version %d (expected 12)" % version)
        if self.encrypted_index != 0:
            raise ValueError("encrypted pak index is not supported")
        self.version = version
        self.index_offset, self.index_size = struct.unpack_from("<qq", foot, 25)
        self.index_hash = foot[41:61].hex()
        self.methods = ["None"]
        for i in range(5):
            raw = foot[61 + i * 32 : 61 + (i + 1) * 32].split(b"\x00")[0]
            if raw:
                self.methods.append(raw.decode("latin1"))
        self.footer_methods = self.methods[1:]

        # Primary index
        f.seek(self.index_offset)
        b = f.read(self.index_size)
        if len(b) != self.index_size:
            raise ValueError("truncated pak primary index")
        o = 0
        self.mount, o = read_fstring(b, o)
        self.file_count, = struct.unpack_from("<i", b, o)
        o += 4
        self.path_hash_seed, = struct.unpack_from("<Q", b, o)
        o += 8
        has_phi, = struct.unpack_from("<I", b, o)
        o += 4
        if has_phi:
            o += 36
        has_fdi, = struct.unpack_from("<I", b, o)
        o += 4
        if not has_fdi:
            raise ValueError("pak has no full directory index")
        fdi_off, fdi_size = struct.unpack_from("<qq", b, o)
        o += 16
        o += 20  # directory index hash
        enc_size, = struct.unpack_from("<i", b, o)
        o += 4
        self.encoded_buffer = b[o : o + enc_size]
        o += enc_size
        self.non_encoded_count, = struct.unpack_from("<i", b, o)
        o += 4
        if self.non_encoded_count != 0:
            raise ValueError("non-encoded pak entries are not supported")

        # Full directory index
        f.seek(fdi_off)
        db = f.read(fdi_size)
        if len(db) != fdi_size:
            raise ValueError("truncated pak full directory index")
        do = 0
        dir_count, = struct.unpack_from("<i", db, do)
        do += 4
        self.files = {}
        dir_file_total = 0
        for _ in range(dir_count):
            d, do = read_fstring(db, do)
            nf, = struct.unpack_from("<i", db, do)
            do += 4
            for _ in range(nf):
                fn, do = read_fstring(db, do)
                (entry_off,) = struct.unpack_from("<i", db, do)
                do += 4
                if d:
                    full = self.mount.rstrip("/") + "/" + d.lstrip("/") + fn
                else:
                    full = self.mount.rstrip("/") + "/" + fn
                full = normalize_pak_path(full)
                if full in self.files:
                    raise ValueError("duplicate pak path: " + full)
                self.files[full] = entry_off
                dir_file_total += 1
        if do != len(db):
            raise ValueError("pak directory index parse ended at %d of %d" % (do, len(db)))
        if dir_file_total != self.file_count:
            raise ValueError(
                "pak directory index file total %d != primary index %d"
                % (dir_file_total, self.file_count)
            )
        self.dir_count = dir_count
        self.entry_table = {p: self.decode_entry(off) for p, off in self.files.items()}

    def decode_entry(self, off: int) -> dict:
        buf = self.encoded_buffer
        if off < 0 or off + 4 > len(buf):
            raise ValueError("encoded pak entry offset out of range: %d" % off)
        bitfield, = struct.unpack_from("<I", buf, off)
        off += 4
        block_size_field = bitfield & 0x3F
        block_size = block_size_field << 11
        if block_size_field == 0x3F:
            block_size, = struct.unpack_from("<I", buf, off)
            off += 4
        method_index = (bitfield >> 23) & 0x3F
        encrypted = bool((bitfield >> 22) & 1)
        size32 = bool((bitfield >> 29) & 1)
        usize32 = bool((bitfield >> 30) & 1)
        off32 = bool((bitfield >> 31) & 1)
        blocks_count = (bitfield >> 6) & 0xFFFF
        if off32:
            offset, = struct.unpack_from("<I", buf, off)
            off += 4
        else:
            offset, = struct.unpack_from("<Q", buf, off)
            off += 8
        if usize32:
            usize, = struct.unpack_from("<I", buf, off)
            off += 4
        else:
            usize, = struct.unpack_from("<Q", buf, off)
            off += 8
        if method_index != 0:
            if size32:
                csize, = struct.unpack_from("<I", buf, off)
                off += 4
            else:
                csize, = struct.unpack_from("<Q", buf, off)
                off += 8
        else:
            csize = usize
        if method_index >= len(self.methods):
            raise ValueError("unknown pak compression method index %d" % method_index)
        lengths = []
        if method_index != 0:
            if blocks_count == 1 and not encrypted:
                lengths = [csize]
            elif blocks_count > 0:
                lengths = list(struct.unpack_from("<%dI" % blocks_count, buf, off))
                off += 4 * blocks_count
        return {
            "offset": offset,
            "usize": usize,
            "csize": csize,
            "method_index": method_index,
            "method": self.methods[method_index],
            "encrypted": encrypted,
            "blocks_count": blocks_count,
            "block_size": block_size,
            "lengths": lengths,
        }

    def read(self, path: str) -> bytes | None:
        """Return uncompressed bytes, or None if Oodle is required but absent."""
        e = self.entry_table[path]
        if e["encrypted"]:
            raise ValueError("encrypted pak files are not supported: " + path)
        f = self.f
        if e["method_index"] == 0:
            f.seek(e["offset"] + 53)
            data = f.read(e["usize"])
            if len(data) != e["usize"]:
                raise ValueError("truncated pak data for " + path)
            return data
        if self.oodle is None:
            return None
        if e["method"].lower() != "oodle":
            raise ValueError("unsupported pak method %s for %s" % (e["method"], path))
        blocks_count = e["blocks_count"]
        base = e["offset"] + 53 + 4 + blocks_count * 16
        cur = base
        out = bytearray()
        remaining = e["usize"]
        for ln in e["lengths"]:
            f.seek(cur)
            raw = f.read(ln)
            cur += ln
            if len(raw) != ln:
                raise ValueError("truncated compressed pak block in " + path)
            want = min(e["block_size"] or remaining, remaining)
            out += self.oodle.decompress(raw, want)
            remaining -= want
        if remaining != 0 or len(out) != e["usize"]:
            raise ValueError(
                "pak entry size mismatch for %s: got %d want %d"
                % (path, len(out), e["usize"])
            )
        return bytes(out)


# --------------------------------------------------------------------------- #
# IoStore TOC v8 reader
# --------------------------------------------------------------------------- #
def parse_global_utoc(path: Path) -> dict:
    d = path.read_bytes()
    if d[:16] != IOSTORE_MAGIC:
        raise ValueError("bad global.utoc magic")
    version = d[0x10]
    (
        header_size,
        chunk_count,
        block_count,
        block_entry_size,
        method_count,
        method_len,
        block_size,
        dir_size,
        partition_count,
    ) = struct.unpack_from("<9I", d, 0x14)
    flags, = struct.unpack_from("<I", d, 0x50)
    seeds, = struct.unpack_from("<I", d, 0x54)
    return {
        "file": path.name,
        "size": len(d),
        "sha256": sha256_bytes(d),
        "version": version,
        "header_size": header_size,
        "chunk_count": chunk_count,
        "block_count": block_count,
        "block_entry_size": block_entry_size,
        "compression_method_count": method_count,
        "compression_block_size": block_size,
        "directory_index_size": dir_size,
        "partition_count": partition_count,
        "flags": "0x%x" % flags,
        "indexed": bool(flags & 1),
        "encrypted": bool(flags & 2),
        "perfect_hash_seeds": seeds,
        "note": "container header only; not parsed for text",
    }


class IoStoreReader:
    def __init__(self, base: Path, oodle: OodleDecoder | None):
        self.base = Path(base)
        self.oodle = oodle
        self.toc_path = self.base.with_suffix(".utoc")
        self.ucas_path = self.base.with_suffix(".ucas")
        self.ucas = open(self.ucas_path, "rb")
        d = self.toc_path.read_bytes()
        self.utoc_size = len(d)
        self.utoc_sha256 = sha256_bytes(d)
        if d[:16] != IOSTORE_MAGIC:
            raise ValueError("bad .utoc magic")
        version = d[0x10]
        if version != 8:
            raise ValueError("unexpected IoStore TOC version %d" % version)
        self.version = version
        (
            header_size,
            chunk_count,
            block_count,
            block_entry_size,
            method_count,
            method_len,
            block_size,
            dir_size,
            partition_count,
        ) = struct.unpack_from("<9I", d, 0x14)
        self.flags, = struct.unpack_from("<I", d, 0x50)
        if not (self.flags & 1) or (self.flags & 2):
            raise ValueError("IoStore TOC must be indexed and unencrypted")
        if header_size != 0x90 or block_entry_size != 12:
            raise ValueError("unexpected IoStore header/block entry size")
        self.header_size = header_size
        self.chunk_count = chunk_count
        self.block_count = block_count
        self.block_size = block_size
        self.dir_size = dir_size
        self.partition_count = partition_count
        self.seed_count, = struct.unpack_from("<I", d, 0x54)

        pos = 0x90
        self.chunk_ids = []
        for _ in range(chunk_count):
            cid, cidx, _pad, ctype = struct.unpack_from("<QHBB", d, pos)
            pos += 12
            self.chunk_ids.append((cid, cidx, ctype))
        self.offsets = []
        for _ in range(chunk_count):
            raw = d[pos : pos + 10]
            pos += 10
            off = (raw[0] << 32) | (raw[1] << 24) | (raw[2] << 16) | (raw[3] << 8) | raw[4]
            ln = (raw[5] << 32) | (raw[6] << 24) | (raw[7] << 16) | (raw[8] << 8) | raw[9]
            self.offsets.append((off, ln))
        pos += self.seed_count * 4
        self.blocks = []
        for _ in range(block_count):
            ocs, usm = struct.unpack_from("<QI", d, pos)
            pos += 12
            boff = ocs & ((1 << 40) - 1)
            csize = (ocs >> 40) & 0xFFFFFF
            usize = usm & 0xFFFFFF
            method = (usm >> 24) & 0xFF
            self.blocks.append((boff, csize, usize, method))
        self.methods = []
        for _ in range(method_count):
            s = d[pos : pos + method_len].split(b"\x00")[0].decode("latin1")
            pos += method_len
            self.methods.append(s)
        if self.methods not in ([], ["Oodle"]):
            raise ValueError("unexpected IoStore compression methods %r" % self.methods)
        didx = d[pos : pos + dir_size]
        pos += dir_size
        o = 0
        mount, o = read_fstring(didx, o)
        dir_count, = struct.unpack_from("<i", didx, o)
        o += 4
        dirs = [struct.unpack_from("<4I", didx, o + i * 16) for i in range(dir_count)]
        o += dir_count * 16
        file_count, = struct.unpack_from("<i", didx, o)
        o += 4
        files = [struct.unpack_from("<3I", didx, o + i * 12) for i in range(file_count)]
        o += file_count * 12
        str_count, = struct.unpack_from("<i", didx, o)
        o += 4
        strs = []
        for _ in range(str_count):
            s, o = read_fstring(didx, o)
            strs.append(s)
        if o != len(didx):
            raise ValueError("IoStore directory index parse ended at %d of %d" % (o, len(didx)))
        self.mount = mount
        self.dir_string_count = str_count
        out = []
        stack = [(0, "")]
        while stack:
            di, parent = stack.pop()
            name_i, first_child, next_sib, first_file = dirs[di]
            path = parent
            if name_i != 0xFFFFFFFF:
                path = parent + ("/" if parent and not parent.endswith("/") else "") + strs[name_i]
            if next_sib != 0xFFFFFFFF:
                stack.append((next_sib, parent))
            if first_child != 0xFFFFFFFF:
                stack.append((first_child, path))
            fi = first_file
            while fi != 0xFFFFFFFF:
                fn, nxt, ud = files[fi]
                full = (path + "/" if path and not path.endswith("/") else path) + strs[fn]
                out.append((full, ud))
                fi = nxt
        self.directory_count = dir_count
        self.files = sorted(out)
        self.file_map = {p: u for p, u in self.files}
        if len(self.file_map) != file_count:
            raise ValueError("IoStore duplicate paths: %d vs %d" % (len(self.file_map), file_count))
        self.ucas_size = self.ucas_path.stat().st_size
        self.ucas_sha256 = sha256_file(self.ucas_path)

    def chunk_blocks(self, idx: int):
        off, ln = self.offsets[idx]
        bs = self.block_size
        b0 = off // bs
        b1 = (off + ln + bs - 1) // bs
        if b1 > self.block_count:
            raise ValueError("chunk %d block range exceeds block table" % idx)
        return off, ln, list(range(b0, b1))

    def chunk_info(self, idx: int) -> dict:
        off, ln, bl = self.chunk_blocks(idx)
        methods = collections.Counter(self.blocks[j][3] for j in bl)
        ctype = self.chunk_ids[idx][2]
        return {
            "index": idx,
            "type": ctype,
            "type_name": CHUNK_TYPE_NAMES.get(ctype, "type_%d" % ctype),
            "size": ln,
            "blocks": len(bl),
            "compressed_blocks": methods.get(1, 0),
            "stored_blocks": methods.get(0, 0),
        }

    def read_chunk(self, idx: int) -> bytes | None:
        off, ln, bl = self.chunk_blocks(idx)
        bs = self.block_size
        need_oodle = any(self.blocks[j][3] != 0 for j in bl)
        if need_oodle and self.oodle is None:
            return None
        out = bytearray()
        for j in bl:
            boff, csize, usize, method = self.blocks[j]
            self.ucas.seek(boff)
            raw = self.ucas.read(csize)
            if len(raw) != csize:
                raise ValueError("truncated .ucas block %d" % j)
            if method == 0:
                data = raw
            elif method == 1:
                if self.oodle is None:
                    return None
                data = self.oodle.decompress(raw, usize)
            else:
                raise ValueError("unknown IoStore block method %d" % method)
            if len(data) != usize:
                raise ValueError("IoStore block %d size mismatch" % j)
            out += data
        skip = off % bs
        chunk = bytes(out[skip : skip + ln])
        if len(chunk) != ln:
            raise ValueError("IoStore chunk %d size mismatch" % idx)
        return chunk


# --------------------------------------------------------------------------- #
# Game text (DA_LocalizeTextData_*.uasset, Zen package)
# --------------------------------------------------------------------------- #
def parse_game_text_chunk(data: bytes) -> dict:
    """Parse the export payload of a DA_LocalizeTextData_* Zen package.

    Header (FZenPackageSummary, UE5.3+ layout, 13 x u32):
      0 bHasVersioningInfo, 1 HeaderSize, 2-3 FMappedName, 4 PackageFlags,
      5 CookedHeaderSize, 6 ImportedPublicExportHashesOffset, 7 ImportMapOffset,
      8 ExportMapOffset, 9 ExportBundleEntriesOffset,
      10 DependencyBundleHeadersOffset, 11 DependencyBundleEntriesOffset,
      12 ImportedPackageNamesOffset.
    Export map entry 0: [0:8] CookedSerialOffset, [8:16] CookedSerialSize.
    Export payload starts at ipn + CookedSerialOffset and has the layout:
      u32 0, u16 0x0501, i32 language_count, FString[language_count],
      u32 entry_count, entry_count * {
          u16 0x0500, u32 key_len, key[key_len] (NUL terminated),
          u32 field_count (= language_count), FString[language_count] }
    8 trailing bytes: u32 0, u32 0x9E2A83C1.
    """
    if len(data) < 0x40:
        raise ValueError("game text chunk too small")
    summary = struct.unpack_from("<13I", data, 0)
    has_versioning = summary[0]
    header_size = summary[1]
    export_map_offset = summary[8]
    ipn = summary[12]
    if has_versioning != 0:
        raise ValueError("unexpected versioning info in DA_LocalizeTextData package")
    if export_map_offset + 16 > len(data) or ipn > len(data):
        raise ValueError("bad Zen header offsets")
    serial_off, serial_size = struct.unpack_from("<QQ", data, export_map_offset)
    base = ipn + serial_off
    end = base + serial_size
    if end != len(data) - 8:
        raise ValueError(
            "export payload end %d does not match file len-8 %d" % (end, len(data) - 8)
        )
    (tail_zero, tail_magic) = struct.unpack_from("<II", data, len(data) - 8)
    if tail_zero != 0 or tail_magic != ZEN_MAGIC:
        raise ValueError("bad Zen package trailer")
    o = base
    pre_zero, pre_flags = struct.unpack_from("<IH", data, o)
    o += 6
    lang_count, = struct.unpack_from("<i", data, o)
    o += 4
    if not (1 <= lang_count <= 64):
        raise ValueError("implausible language count %d" % lang_count)
    langs = []
    for _ in range(lang_count):
        s, o = read_fstring(data, o)
        langs.append(s)
    entry_count, = struct.unpack_from("<I", data, o)
    o += 4
    entries = []
    hash_values = set()
    field_counts = set()
    for _ in range(entry_count):
        (hash_word,) = struct.unpack_from("<H", data, o)
        o += 2
        key_len, = struct.unpack_from("<I", data, o)
        o += 4
        key_raw = data[o : o + key_len]
        o += key_len
        key = key_raw.rstrip(b"\x00").decode("utf-8")
        field_count, = struct.unpack_from("<I", data, o)
        o += 4
        vals = {}
        for lang in langs:
            v, o = read_fstring(data, o)
            vals[lang] = v
        hash_values.add(hash_word)
        field_counts.add(field_count)
        entries.append({"key": key, "values": vals})
    if o != end:
        raise ValueError("game text parse ended at %d, expected %d" % (o, end))
    return {
        "header_size": header_size,
        "cooked_header_size": summary[5],
        "serial_offset": serial_off,
        "serial_size": serial_size,
        "pre_zero": pre_zero,
        "pre_flags": pre_flags,
        "langs": langs,
        "entries": entries,
        "hash_words": sorted(hash_values),
        "field_counts": sorted(field_counts),
    }


# --------------------------------------------------------------------------- #
# LocRes / LocMeta
# --------------------------------------------------------------------------- #
def parse_locres_blob(data: bytes, sample_limit: int = 2) -> dict:
    if data[:16] != LOCRES_MAGIC:
        raise ValueError("bad LocRes magic")
    version = data[16]
    strarr_off, = struct.unpack_from("<q", data, 17)
    if not (25 <= strarr_off <= len(data)):
        raise ValueError("bad LocRes string array offset")
    strings = []
    p = strarr_off
    scount, = struct.unpack_from("<i", data, p)
    p += 4
    if version >= 2:
        for _ in range(scount):
            s, p = read_fstring(data, p)
            _ref, = struct.unpack_from("<i", data, p)
            p += 4
            strings.append(s)
    else:
        for _ in range(scount):
            s, p = read_fstring(data, p)
            strings.append(s)
    if p != len(data):
        raise ValueError(
            "LocRes string array ended at %d, file is %d bytes" % (p, len(data))
        )
    o = 25
    entries_header = None
    if version >= 2:
        entries_header, = struct.unpack_from("<I", data, o)
        o += 4
    ns_count, = struct.unpack_from("<I", data, o)
    o += 4
    total_entries = 0
    found_ns = 0
    samples = []
    for _ in range(ns_count):
        if version >= 2:
            _ns_hash, = struct.unpack_from("<I", data, o)
            o += 4
        ns, o = read_fstring(data, o)
        key_count, = struct.unpack_from("<I", data, o)
        o += 4
        for _ in range(key_count):
            if version >= 2:
                _key_hash, = struct.unpack_from("<I", data, o)
                o += 4
            key, o = read_fstring(data, o)
            _src_hash, = struct.unpack_from("<I", data, o)
            o += 4
            if version >= 1:
                si, = struct.unpack_from("<i", data, o)
                o += 4
                if not (0 <= si < len(strings)):
                    raise ValueError("LocRes string index %d out of range" % si)
                val = strings[si]
            else:
                val, o = read_fstring(data, o)
            total_entries += 1
            if len(samples) < sample_limit and val:
                samples.append(
                    {"namespace": ns, "key": key, "value": truncate(val, 80)}
                )
        found_ns += 1
    if o != strarr_off:
        raise ValueError(
            "LocRes namespace region ended at %d, expected %d" % (o, strarr_off)
        )
    if entries_header is not None and entries_header != total_entries:
        raise ValueError(
            "LocRes header entry count %d != parsed %d" % (entries_header, total_entries)
        )
    return {
        "version": version,
        "entries": total_entries,
        "namespaces": found_ns,
        "string_array_count": scount,
        "samples": samples,
    }


def parse_locmeta_blob(data: bytes) -> dict:
    if data[:16] != LOCMETA_MAGIC:
        raise ValueError("bad LocMeta magic")
    version = data[16]
    o = 17
    native_culture, o = read_fstring(data, o)
    native_locres, o = read_fstring(data, o)
    cultures = None
    if version >= 1:
        n, = struct.unpack_from("<i", data, o)
        o += 4
        cultures = []
        for _ in range(n):
            s, o = read_fstring(data, o)
            cultures.append(s)
    is_ugc = None
    if version >= 2:
        is_ugc = bool(data[o])
        o += 1
    # UE writes trailing padding after bIsUGC; tolerate zero padding.
    trailing = data[o:]
    if any(trailing):
        raise ValueError("unexpected non-zero LocMeta trailing bytes")
    return {
        "version": version,
        "native_culture": native_culture,
        "native_locres": native_locres,
        "compiled_cultures": cultures,
        "is_ugc": is_ugc,
        "trailing_zero_bytes": len(trailing),
    }


# --------------------------------------------------------------------------- #
# sfnt (TTF/OTF) cmap parser
# --------------------------------------------------------------------------- #
def parse_sfnt(data: bytes, base: int = 0) -> dict:
    font = data[base:]
    if len(font) < 12:
        raise ValueError("font too small")
    sfnt = font[:4]
    if sfnt not in SFNT_MAGICS:
        raise ValueError("unrecognized sfnt magic %r" % sfnt)
    (num_tables,) = struct.unpack_from(">H", font, 4)
    tables = {}
    for i in range(num_tables):
        o = 12 + i * 16
        tag = font[o : o + 4].decode("latin1")
        _csum, off, ln = struct.unpack_from(">III", font, o + 4)
        tables[tag] = (off, ln)
    cps = set()
    cmap_format = None
    if "cmap" in tables:
        coff, _clen = tables["cmap"]
        _ver, nsub = struct.unpack_from(">HH", font, coff)
        best = None
        for i in range(nsub):
            plat, enc, off = struct.unpack_from(">HHI", font, coff + 4 + i * 8)
            so = coff + off
            if so + 2 > len(font):
                continue
            fmt, = struct.unpack_from(">H", font, so)
            score = 0
            if fmt == 12:
                score = 100
            elif fmt == 4:
                score = 50 + (10 if (plat == 3 and enc == 1) else 0) + (5 if plat == 0 else 0)
            elif fmt == 6:
                score = 20
            elif fmt == 0:
                score = 10
            if best is None or score > best[0]:
                best = (score, so, fmt)
        if best is not None:
            _score, so, fmt = best
            cmap_format = fmt
            if fmt == 12:
                ngroups, = struct.unpack_from(">I", font, so + 12)
                for g in range(ngroups):
                    sc, ec, sg = struct.unpack_from(">III", font, so + 16 + g * 12)
                    if ec < sc or ec - sc > 0x200000:
                        continue
                    for c in range(sc, ec + 1):
                        if sg + (c - sc) != 0:
                            cps.add(c)
            elif fmt == 4:
                seg2, = struct.unpack_from(">H", font, so + 6)
                seg = seg2 // 2
                end_o = so + 14
                start_o = end_o + seg * 2 + 2
                delta_o = start_o + seg * 2
                range_o = delta_o + seg * 2
                for s in range(seg):
                    end, = struct.unpack_from(">H", font, end_o + s * 2)
                    start, = struct.unpack_from(">H", font, start_o + s * 2)
                    delta, = struct.unpack_from(">h", font, delta_o + s * 2)
                    ro, = struct.unpack_from(">H", font, range_o + s * 2)
                    if start == 0xFFFF and end == 0xFFFF:
                        continue
                    for c in range(start, end + 1):
                        if ro == 0:
                            gid = (c + delta) & 0xFFFF
                        else:
                            gi = range_o + s * 2 + ro + (c - start) * 2
                            if gi + 2 > len(font):
                                continue
                            g, = struct.unpack_from(">H", font, gi)
                            gid = (g + delta) & 0xFFFF if g else 0
                        if gid != 0:
                            cps.add(c)
            elif fmt == 6:
                first, count = struct.unpack_from(">HH", font, so + 6)
                for i in range(count):
                    gid, = struct.unpack_from(">H", font, so + 10 + i * 2)
                    if gid:
                        cps.add(first + i)
            elif fmt == 0:
                for i in range(256):
                    if font[so + 6 + i]:
                        cps.add(i)
    names = {}
    if "name" in tables:
        noff, _nlen = tables["name"]
        try:
            _fmt, count, str_off = struct.unpack_from(">HHH", font, noff)
            wanted = {1: "family", 2: "subfamily", 4: "full_name", 6: "postscript"}
            best = {}
            for i in range(count):
                pid, eid, lid, nid, length, off = struct.unpack_from(
                    ">HHHHHH", font, noff + 6 + i * 12
                )
                if nid not in wanted:
                    continue
                raw = font[noff + str_off + off : noff + str_off + off + length]
                if pid in (0, 3):
                    try:
                        s = raw.decode("utf-16-be")
                    except UnicodeDecodeError:
                        continue
                    rank = 2 if (pid == 3 and lid == 0x409) else 1
                elif pid == 1 and eid == 0:
                    s = raw.decode("latin1", "replace")
                    rank = 0
                else:
                    continue
                key = wanted[nid]
                if key not in best or best[key][0] < rank:
                    best[key] = (rank, s)
            names = {k: v[1] for k, v in best.items()}
        except Exception:
            names = {}
    num_glyphs = None
    if "maxp" in tables:
        moff, _mlen = tables["maxp"]
        try:
            num_glyphs, = struct.unpack_from(">H", font, moff + 4)
        except Exception:
            num_glyphs = None
    return {
        "sfnt_version": sfnt.hex(),
        "sfnt_kind": "opentype" if sfnt == b"OTTO" else "truetype",
        "table_count": num_tables,
        "tables": sorted(tables),
        "cmap_format": cmap_format,
        "num_glyphs": num_glyphs,
        "names": names,
        "codepoints": cps,
    }


def font_block_counts(cps: set[int]) -> dict:
    out = {}
    for name, a, b in FONT_BLOCKS:
        out[name] = sum(1 for c in cps if a <= c <= b)
    return out


# --------------------------------------------------------------------------- #
# Main scan
# --------------------------------------------------------------------------- #
def scan(args) -> dict:
    original_root = Path(args.original_root).resolve()
    game_root = original_root / GAME_DIR_NAME
    paks_dir = game_root / "Content" / "Paks"
    if not paks_dir.is_dir():
        raise SystemExit("ERROR: Paks directory not found: %s" % paks_dir)
    pak_path = paks_dir / (PAK_BASENAME + ".pak")
    utoc_base = paks_dir / PAK_BASENAME
    for req in (
        pak_path,
        utoc_base.with_suffix(".utoc"),
        utoc_base.with_suffix(".ucas"),
    ):
        if not req.is_file():
            raise SystemExit("ERROR: required container not found: %s" % req)

    oodle_path = find_oodle(args.oodle_dll, getattr(args, "no_oodle", False))
    oodle = None
    oodle_info = {
        "available": False,
        "dll_name": None,
        "dll_sha256": None,
        "provider": OODLE_PROVIDER,
        "note": "Pass --oodle-dll or set OODLE_DLL to decompress Oodle blocks "
        "(or run with --no-oodle to inventory only uncompressed parts).",
    }
    if oodle_path is not None:
        oodle = OodleDecoder(oodle_path)
        oodle_info = {
            "available": True,
            "dll_name": oodle.dll_name,
            "dll_sha256": oodle.dll_sha256,
            "provider": OODLE_PROVIDER,
        }

    log = lambda msg: print(msg, flush=True)

    # ---------------------------------------------------------------- containers
    log("[1/7] reading pak v12 index: %s" % pak_path.name)
    pak = PakReader(pak_path, oodle)
    ext_counts = collections.Counter(
        p.rsplit(".", 1)[-1].lower() if "." in p.rsplit("/", 1)[-1] else ""
        for p in pak.files
    )
    comp_counts = collections.Counter(
        pak.entry_table[p]["method"] for p in pak.files
    )
    encrypted_entries = sum(1 for e in pak.entry_table.values() if e["encrypted"])
    if encrypted_entries:
        raise ValueError("unexpected encrypted pak entries: %d" % encrypted_entries)
    pak_info = {
        "file": pak_path.name,
        "size": pak.size,
        "sha256": sha256_file(pak_path),
        "version": pak.version,
        "encrypted_index": False,
        "encrypted_entry_count": encrypted_entries,
        "mount": pak.mount,
        "entry_count": len(pak.files),
        "directory_count": pak.dir_count,
        "footer_compression_methods": pak.footer_methods,
        "entry_compression_counts": dict(sorted(comp_counts.items())),
        "extension_counts": dict(sorted(ext_counts.items())),
        "extensions": sorted(ext_counts),
        "note": "type labels (uplugin/uproject/locres/...) come from the pak "
        "directory index; the shipped build stores a large UE engine payload "
        "in addition to the game files",
    }

    log("[2/7] reading IoStore TOC: %s" % utoc_base.with_suffix(".utoc").name)
    io = IoStoreReader(utoc_base, oodle)
    type_counts = collections.Counter(c[2] for c in io.chunk_ids)
    io_ext_counts = collections.Counter(
        p.rsplit(".", 1)[-1].lower() if "." in p.rsplit("/", 1)[-1] else ""
        for p, _ in io.files
    )
    block_methods = collections.Counter(b[3] for b in io.blocks)
    io_info = {
        "utoc": {
            "file": io.toc_path.name,
            "size": io.utoc_size,
            "sha256": io.utoc_sha256,
        },
        "ucas": {
            "file": io.ucas_path.name,
            "size": io.ucas_size,
            "sha256": io.ucas_sha256,
        },
        "version": io.version,
        "header_size": io.header_size,
        "flags": "0x%x" % io.flags,
        "encrypted": False,
        "compression_methods": io.methods,
        "compression_block_size": io.block_size,
        "chunk_count": io.chunk_count,
        "block_count": io.block_count,
        "block_method_counts": {
            ("None" if k == 0 else (io.methods[k - 1] if 0 < k <= len(io.methods) else "method_%d" % k)): v
            for k, v in sorted(block_methods.items())
        },
        "perfect_hash_seed_count": io.seed_count,
        "directory_count": io.directory_count,
        "directory_string_count": io.dir_string_count,
        "file_count": len(io.files),
        "file_extension_counts": dict(sorted(io_ext_counts.items())),
        "mount": io.mount,
        "chunk_type_counts": {
            CHUNK_TYPE_NAMES.get(k, "type_%d" % k): v for k, v in sorted(type_counts.items())
        },
    }
    global_utoc_path = paks_dir / "global.utoc"
    global_ucas_path = paks_dir / "global.ucas"
    global_info = {}
    if global_utoc_path.is_file():
        global_info = parse_global_utoc(global_utoc_path)
        if global_ucas_path.is_file():
            global_info["ucas_size"] = global_ucas_path.stat().st_size
            global_info["ucas_sha256"] = sha256_file(global_ucas_path)

    # ---------------------------------------------------------------- game text
    log("[3/7] extracting DA_LocalizeTextData_* from IoStore")
    text_paths = sorted(
        p for p, _ in io.files if "/Bacchus/Text/DA_LocalizeTextData_" in p and p.endswith(".uasset")
    )
    if not text_paths:
        raise SystemExit("ERROR: no DA_LocalizeTextData_* assets found in IoStore")
    lang_variants = collections.defaultdict(set)
    required_chars = collections.defaultdict(set)
    all_keys = []
    key_asset = {}
    assets_out = []
    total_values = 0
    empty_values = 0
    total_chars = 0
    hash_words = set()
    field_count_values = set()
    pre_flags_values = set()
    skipped_assets = []
    key_info = {}
    lang_set_sig = None
    for path in text_paths:
        idx = io.file_map[path]
        info = io.chunk_info(idx)
        data = io.read_chunk(idx)
        if data is None:
            skipped_assets.append(path)
            continue
        parsed = parse_game_text_chunk(data)
        name = path.rsplit("/", 1)[-1].replace("DA_LocalizeTextData_", "").replace(".uasset", "")
        langs = parsed["langs"]
        sig = [l.lower() for l in langs]
        if lang_set_sig is None:
            lang_set_sig = sig
        elif sorted(sig) != sorted(lang_set_sig):
            raise ValueError("language set mismatch in %s" % path)
        for l in langs:
            lang_variants[l.lower()].add(l)
        prefix_counts = collections.Counter()
        samples = []
        for ent in parsed["entries"]:
            key = ent["key"]
            vals = ent["values"]
            if key in key_asset:
                raise ValueError("duplicate text key %s in %s and %s" % (key, key_asset[key], path))
            key_asset[key] = path
            key_info[key] = {"asset": name, "values": vals}
            all_keys.append(key)
            parts = key.split("_")
            prefix_counts["_".join(parts[:2]) if len(parts) > 1 else parts[0]] += 1
            for l, v in vals.items():
                total_values += 1
                total_chars += len(v)
                if v == "":
                    empty_values += 1
                required_chars[l.lower()].update(ord(ch) for ch in v if not ch.isspace())
            if len(samples) < args.samples:
                samples.append(
                    {
                        "key": key,
                        "en": truncate(vals.get("en", vals.get(langs[1], "")), 80),
                        "ja": truncate(vals.get("ja", vals.get(langs[0], "")), 40),
                    }
                )
        hash_words.update(parsed["hash_words"])
        field_count_values.update(parsed["field_counts"])
        pre_flags_values.add(parsed["pre_flags"])
        assets_out.append(
            {
                "name": name,
                "asset": path,
                "chunk_index": idx,
                "chunk_type": info["type"],
                "compressed_blocks": info["compressed_blocks"],
                "stored_blocks": info["stored_blocks"],
                "decompressed_size": len(data),
                "sha256": sha256_bytes(data),
                "entries": len(parsed["entries"]),
                "language_codes": langs,
                "key_prefixes": [list(x) for x in prefix_counts.most_common(8)],
                "keys": [e["key"] for e in parsed["entries"]],
                "samples": samples,
            }
        )
        log("      %-12s entries=%4d size=%7d langs=%d" % (name, len(parsed["entries"]), len(data), len(langs)))

    shape_counts = collections.Counter(re.sub(r"\d+", "#", k) for k in all_keys)
    first_token_counts = collections.Counter(k.split("_")[0] for k in all_keys)
    lower_keys = sorted(k for k in all_keys if any("a" <= c <= "z" for c in k))
    hyphen_keys = sorted(k for k in all_keys if "-" in k)
    key_format = {
        "description": "UPPER_SNAKE_CASE identifiers; digit runs encode ids/phases; "
        "a few keys contain lowercase tokens or hyphenated name segments",
        "charset": "A-Z 0-9 _ - plus rare a-z (see lowercase_keys)",
        "length_min": min(len(k) for k in all_keys) if all_keys else 0,
        "length_max": max(len(k) for k in all_keys) if all_keys else 0,
        "first_token_counts": dict(sorted(first_token_counts.items())),
        "digit_shape_top": [
            {"shape": s, "count": c} for s, c in shape_counts.most_common(25)
        ],
        "distinct_digit_shapes": len(shape_counts),
        "lowercase_keys": lower_keys,
        "hyphen_key_count": len(hyphen_keys),
        "hyphen_keys_sample": hyphen_keys[:12],
    }
    # Canonical order is the serialized language order of the first parsed
    # asset (BarTalk): ja, en, zh-hans, zh-hant, ko, fr, de, pl, ru, pt-br,
    # es, es-419, it, tr, th. Fall back to this known order for no-Oodle runs.
    all_langs = lang_set_sig or [
        "ja", "en", "zh-hans", "zh-hant", "ko", "fr", "de", "pl", "ru",
        "pt-br", "es", "es-419", "it", "tr", "th",
    ]
    # Text-shape facts the runtime must preserve when rendering values verbatim.
    per_lang_stats = {}
    placeholder_tokens = collections.Counter()
    placeholder_keys = set()
    whitespace_keys = set()
    feature_counts = collections.Counter()
    longest_value = None
    for key, info in key_info.items():
        for lang, val in info["values"].items():
            l = lang.lower()
            s = per_lang_stats.setdefault(
                l,
                {
                    "values": 0,
                    "characters": 0,
                    "max_chars": 0,
                    "newline_values": 0,
                    "placeholder_values": 0,
                    "leading_whitespace_values": 0,
                    "trailing_whitespace_values": 0,
                },
            )
            s["values"] += 1
            s["characters"] += len(val)
            if len(val) > s["max_chars"]:
                s["max_chars"] = len(val)
            if "\n" in val:
                s["newline_values"] += 1
                feature_counts["lf_values"] += 1
            if "\r" in val:
                feature_counts["cr_values"] += 1
            if "\r\n" in val:
                feature_counts["crlf_values"] += 1
            if "\t" in val:
                feature_counts["tab_values"] += 1
            feature_counts["other_control_chars"] += sum(
                1 for ch in val if ord(ch) < 32 and ch not in "\n\r\t"
            )
            if val[:1].isspace():
                s["leading_whitespace_values"] += 1
                whitespace_keys.add(key)
                feature_counts["leading_whitespace_values"] += 1
            if val[-1:].isspace():
                s["trailing_whitespace_values"] += 1
                whitespace_keys.add(key)
                feature_counts["trailing_whitespace_values"] += 1
            toks = re.findall(r"\{[0-9A-Za-z_]+\}|%[sdif]", val)
            if toks:
                s["placeholder_values"] += 1
                for t in toks:
                    placeholder_tokens[t] += 1
                placeholder_keys.add(key)
            if re.search(r"<[^>]+>", val):
                feature_counts["angle_tag_values"] += 1
            feature_counts["non_bmp_chars"] += sum(1 for ch in val if ord(ch) > 0xFFFF)
            if longest_value is None or len(val) > longest_value["chars"]:
                longest_value = {"key": key, "language": l, "chars": len(val)}
    text_features = {
        "per_language": {l: per_lang_stats[l] for l in all_langs if l in per_lang_stats},
        "line_breaks": {
            "lf_values": feature_counts["lf_values"],
            "cr_values": feature_counts["cr_values"],
            "crlf_values": feature_counts["crlf_values"],
            "tab_values": feature_counts["tab_values"],
            "other_control_chars": feature_counts["other_control_chars"],
            "note": "Line breaks inside values are LF only; no CRLF, tabs, or other "
            "control characters were found.",
        },
        "placeholders": {
            "tokens": sorted(placeholder_tokens),
            "keys": sorted(placeholder_keys),
            "token_counts": dict(sorted(placeholder_tokens.items())),
            "note": "Only {0} format placeholders occur (3 keys x 15 languages); "
            "the runtime must substitute dynamic values at render time.",
        },
        "markup": {
            "angle_tag_values": feature_counts["angle_tag_values"],
            "note": "No rich-text/XML/HTML-style tags were found in game text values.",
        },
        "whitespace": {
            "leading_whitespace_values": feature_counts["leading_whitespace_values"],
            "trailing_whitespace_values": feature_counts["trailing_whitespace_values"],
            "keys": sorted(whitespace_keys),
            "note": "Values are stored verbatim; do not trim leading/trailing spaces "
            "or trailing newlines (Japanese DEMO/difficulty strings use them).",
        },
        "non_bmp_chars": feature_counts["non_bmp_chars"],
        "longest_value": longest_value,
    }
    game_text = {
        "asset_count": len(assets_out),
        "skipped_assets": skipped_assets,
        "entries": len(all_keys),
        "unique_keys": len(set(all_keys)),
        "duplicate_keys": len(all_keys) - len(set(all_keys)),
        "languages": all_langs,
        "language_count": len(all_langs),
        "language_code_variants": {k: sorted(v) for k, v in sorted(lang_variants.items())},
        "total_values": total_values,
        "empty_values": empty_values,
        "total_characters": total_chars,
        "entry_hash_word_values": sorted(hash_words),
        "field_count_values": sorted(field_count_values),
        "pre_field_flags_values": sorted(pre_flags_values),
        "encoding": "FString per language: positive length = UTF-8 bytes with NUL, "
        "negative length = UTF-16LE code units with NUL; ASCII text is stored as "
        "positive-length UTF-8, CJK/Cyrillic/Thai as negative-length UTF-16LE",
        "entry_layout": "u16 0x0500, u32 key_len, NUL-terminated key bytes, "
        "u32 field_count (15), then 15 FStrings in language_codes order; "
        "asset payload = u32 0, u16 0x0501, i32 lang_count, FString[lang_count], "
        "u32 entry_count, entries, u32 0, u32 0x9E2A83C1",
        "zen_package_magic": "0x9E2A83C1",
        "key_format": key_format,
        "text_features": text_features,
        "assets": assets_out,
    }

    # ---------------------------------------------------------------- locres/locmeta
    log("[4/7] parsing locres/locmeta from pak")
    locres_files = []
    locmeta_files = []
    locres_skipped = []
    locres_by_owner = collections.defaultdict(
        lambda: {"files": 0, "languages": set(), "entries": 0, "versions": set(),
                 "compression": collections.Counter(), "samples": []}
    )
    locres_langs = set()
    for path in sorted(pak.files):
        low = path.lower()
        if not (low.endswith(".locres") or low.endswith(".locmeta")):
            continue
        e = pak.entry_table[path]
        data = pak.read(path)
        if data is None:
            locres_skipped.append(path)
            continue
        sha = sha256_bytes(data)
        if low.endswith(".locmeta"):
            meta = parse_locmeta_blob(data)
            meta["path"] = path
            meta["pack_compression"] = e["method"]
            meta["uncompressed_size"] = e["usize"]
            meta["compressed_size"] = e["csize"]
            meta["sha256"] = sha
            locmeta_files.append(meta)
            continue
        parsed = parse_locres_blob(data, sample_limit=args.samples)
        parts = path.split("/")
        try:
            li = parts.index("Localization")
            owner = parts[li + 1]
            language = parts[li + 2]
        except (ValueError, IndexError):
            owner = "unknown"
            language = "unknown"
        locres_langs.add(language)
        rec = {
            "path": path,
            "owner": owner,
            "language": language,
            "version": parsed["version"],
            "pack_compression": e["method"],
            "compressed_size": e["csize"],
            "uncompressed_size": e["usize"],
            "sha256": sha,
            "entries": parsed["entries"],
            "namespaces": parsed["namespaces"],
            "string_array_count": parsed["string_array_count"],
            "samples": parsed["samples"],
        }
        locres_files.append(rec)
        od = locres_by_owner[owner]
        od["files"] += 1
        od["languages"].add(language)
        od["entries"] += parsed["entries"]
        od["versions"].add(parsed["version"])
        od["compression"][e["method"]] += 1
        for s in parsed["samples"]:
            if len(od["samples"]) < 3:
                od["samples"].append(
                    {"language": language, "namespace": s["namespace"], "key": s["key"], "value": s["value"]}
                )
    owners_out = []
    for owner in sorted(locres_by_owner):
        od = locres_by_owner[owner]
        owners_out.append(
            {
                "owner": owner,
                "files": od["files"],
                "languages": sorted(od["languages"]),
                "language_count": len(od["languages"]),
                "total_entries": od["entries"],
                "locres_versions": sorted(od["versions"]),
                "pack_compression_counts": dict(sorted(od["compression"].items())),
                "samples": od["samples"],
            }
        )
    locres_out = {
        "file_count": len(locres_files),
        "skipped_files": locres_skipped,
        "pack_compression_counts": {
            ("None" if k == "None" else k): v
            for k, v in sorted(collections.Counter(f["pack_compression"] for f in locres_files).items())
        },
        "total_entries": sum(f["entries"] for f in locres_files),
        "total_string_array_entries": sum(f["string_array_count"] for f in locres_files),
        "languages": sorted(locres_langs),
        "owners": owners_out,
        "files": locres_files,
    }
    locmeta_out = {
        "file_count": len(locmeta_files),
        "files": locmeta_files,
    }

    # ---------------------------------------------------------------- fonts
    log("[5/7] parsing fonts (pak .ufont/.ttf, composite font assets)")
    font_files = [
        p for p in sorted(pak.files)
        if p.lower().endswith(".ufont") or p.lower().endswith(".ttf")
    ]
    fonts_by_name = {}
    ufont_out = []
    ttf_out = []
    for path in font_files:
        e = pak.entry_table[path]
        data = pak.read(path)
        if data is None:
            continue
        file_name = path.rsplit("/", 1)[-1]
        base = 0
        prefix = None
        declared_size = None
        trailing_size = 0
        trailing_prefix_hex = None
        if data[:4] in SFNT_MAGICS:
            payload = data
        elif data[4:8] in SFNT_MAGICS:
            # .ufont: u32 LE sfnt byte count, then that many bytes of raw
            # TTF/OTF, then optional UObject trailing data.
            base = 4
            prefix = data[:4].hex()
            declared_size, = struct.unpack_from("<I", data, 0)
            if not (8 <= 4 + declared_size <= len(data)):
                raise ValueError("bad .ufont sfnt length prefix in " + path)
            payload = data[4 : 4 + declared_size]
            trailing_size = len(data) - 4 - declared_size
            if trailing_size:
                trailing_prefix_hex = data[4 + declared_size : 4 + declared_size + 16].hex()
        else:
            raise ValueError("font payload has no sfnt header: " + path)
        sfnt = parse_sfnt(payload, 0)
        cps = sfnt["codepoints"]
        rec = {
            "path": path,
            "file_name": file_name,
            "pack_compression": e["method"],
            "compressed_size": e["csize"],
            "uncompressed_size": e["usize"],
            "sha256": sha256_bytes(data),
            "sfnt_offset": base,
            "container_prefix_hex": prefix,
            "sfnt_declared_size": declared_size,
            "trailing_data_size": trailing_size,
            "trailing_data_prefix_hex": trailing_prefix_hex,
            "sfnt_kind": sfnt["sfnt_kind"],
            "table_count": sfnt["table_count"],
            "cmap_format": sfnt["cmap_format"],
            "num_glyphs": sfnt["num_glyphs"],
            "names": sfnt["names"],
            "codepoint_count": len(cps),
            "block_counts": font_block_counts(cps),
        }
        fonts_by_name[file_name] = cps
        if path.lower().endswith(".ufont"):
            ufont_out.append(rec)
        else:
            ttf_out.append(rec)
    log("      parsed %d .ufont and %d .ttf" % (len(ufont_out), len(ttf_out)))

    iostore_font_assets = []
    for path, idx in io.files:
        low = path.lower()
        if "font" in low and low.endswith(".uasset"):
            info = io.chunk_info(idx)
            iostore_font_assets.append(
                {"asset": path, "chunk_index": idx, "size": info["size"]}
            )

    def composite_font(asset_suffix: str) -> dict | None:
        cands = [p for p in io.file_map if p.endswith(asset_suffix)]
        if not cands:
            return None
        path = cands[0]
        idx = io.file_map[path]
        data = io.read_chunk(idx)
        if data is None:
            return {"asset": path, "skipped": "no oodle"}
        text = data
        found = []
        for m in re.finditer(rb"/Game/Bacchus/Gameplay/Font/([A-Za-z0-9_\-]+)(?:/([A-Za-z0-9_\-]+))?", text):
            seg1 = m.group(1).decode()
            seg2 = m.group(2).decode() if m.group(2) else None
            if seg1 == "Composite":
                # The asset's own package path (/Font/Composite/Font_Main).
                continue
            found.append(seg2 or seg1)
        cultures = [c for c in ("zh-Hans", "zh-Hant") if c.encode() in text]
        # Deduplicate while preserving the serialized fallback order.
        seen = set()
        order = []
        for f in found:
            if f not in seen:
                seen.add(f)
                order.append(f)
        return {
            "asset": path,
            "chunk_index": idx,
            "decompressed_size": len(data),
            "sha256": sha256_bytes(data),
            "default_typeface_order": order,
            "resolved_ufonts": [f + ".ufont" for f in order],
            "culture_keys_detected": cultures,
            "culture_override_structure": "serialized after the default typefaces; "
            "not decoded beyond detecting the culture keys and default order",
        }

    font_main = composite_font("Composite/Font_Main.uasset")
    font_heading = composite_font("Composite/Font_Heading.uasset")

    main_chain = [f + ".ufont" for f in (font_main or {}).get("default_typeface_order", []) if f + ".ufont" in fonts_by_name]
    heading_chain = [f + ".ufont" for f in (font_heading or {}).get("default_typeface_order", []) if f + ".ufont" in fonts_by_name]
    main_union = set()
    for f in main_chain:
        main_union |= fonts_by_name[f]
    heading_union = set()
    for f in heading_chain:
        heading_union |= fonts_by_name[f]
    all_fonts_union = set()
    for cps in fonts_by_name.values():
        all_fonts_union |= cps

    lang_coverage = {}
    for lang in sorted(required_chars):
        req = required_chars[lang]
        covering = []
        missing_counts = []
        for name in sorted(fonts_by_name):
            miss = len(req - fonts_by_name[name])
            if miss == 0:
                covering.append(name)
            missing_counts.append((miss, name))
        missing_counts.sort()
        best = [
            {"font": name, "missing": miss}
            for miss, name in missing_counts[:3]
            if miss > 0
        ]
        main_missing = sorted(req - main_union)
        heading_missing = sorted(req - heading_union)
        all_missing = sorted(req - all_fonts_union)
        lang_coverage[lang] = {
            "required_codepoints": len(req),
            "required_block_counts": {
                k: v for k, v in font_block_counts(req).items() if v
            },
            "fonts_full_cover": covering,
            "fonts_full_cover_count": len(covering),
            "best_fonts": best,
            "main_chain_missing_count": len(main_missing),
            "main_chain_missing_codepoints": ["U+%04X" % c for c in main_missing[:20]],
            "heading_chain_missing_count": len(heading_missing),
            "heading_chain_missing_codepoints": ["U+%04X" % c for c in heading_missing[:20]],
            "all_fonts_missing_count": len(all_missing),
            "all_fonts_missing_codepoints": ["U+%04X" % c for c in all_missing[:20]],
        }
    for rec in ufont_out + ttf_out:
        cps = fonts_by_name[rec["file_name"]]
        rec["covers_languages"] = sorted(
            lang for lang, req in required_chars.items() if req <= cps
        )
    fonts_out = {
        "inventory_counts": {
            "pak_ufont": len(ufont_out),
            "pak_ttf": len(ttf_out),
            "iostore_font_assets": len(iostore_font_assets),
        },
        "pak_ufont": ufont_out,
        "pak_ttf": ttf_out,
        "iostore_font_assets": iostore_font_assets,
        "composite_fonts": {"Font_Main": font_main, "Font_Heading": font_heading},
        "language_coverage": {
            "required_from": "characters used by each language's values in the 17 "
            "DA_LocalizeTextData assets (whitespace excluded)",
            "main_chain": main_chain,
            "heading_chain": heading_chain,
            "languages": lang_coverage,
        },
    }

    # ---------------------------------------------------------------- Steam / loose files
    log("[6/7] reading Steam settings and loose resources")
    steam_dir = game_root.parent / "Engine" / "Binaries" / "ThirdParty" / "Steamworks" / "Steamv164" / "Win64" / "steam_settings"
    steam_out = {}
    sup = steam_dir / "supported_languages.txt"
    steam_langs = []
    if sup.is_file():
        steam_langs = [l.strip() for l in sup.read_text(encoding="utf-8").splitlines() if l.strip()]
        steam_out["supported_languages_file"] = {
            "path": "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings/supported_languages.txt",
            "size": sup.stat().st_size,
            "sha256": sha256_file(sup),
            "languages": steam_langs,
            "mapped_bcp47": {l: STEAM_TO_BCP47.get(l) for l in steam_langs},
        }
    ach_path = steam_dir / "achievements.json"
    if ach_path.is_file():
        raw = ach_path.read_bytes()
        ach = json.loads(raw.decode("utf-8-sig"))
        steam_out["achievements"] = {
            "path": "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings/achievements.json",
            "size": len(raw),
            "sha256": sha256_bytes(raw),
            "count": len(ach),
            "names": [a.get("name") for a in ach],
            "empty_description_count": sum(1 for a in ach if not a.get("description")),
            "localized_fields": False,
            "note": "English-only Steam metadata; localized trophy names/descriptions "
            "are in game_text asset Trophy (keys TROPHY_01_NAME/TEXT .. TROPHY_35_NAME/TEXT)",
            "samples": [
                {
                    "name": a.get("name"),
                    "displayName": truncate(a.get("displayName", ""), 60),
                    "description": truncate(a.get("description", ""), 80),
                }
                for a in ach[:2]
            ],
        }
    stats_path = steam_dir / "stats.json"
    if stats_path.is_file():
        raw = stats_path.read_bytes()
        stats = json.loads(raw.decode("utf-8-sig"))
        steam_out["stats"] = {
            "path": "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings/stats.json",
            "size": len(raw),
            "sha256": sha256_bytes(raw),
            "count": len(stats),
            "name_samples": [s.get("name") for s in stats[:5]],
        }
    overlay_font = steam_dir / "fonts" / "Roboto-Medium.ttf"
    if overlay_font.is_file():
        raw = overlay_font.read_bytes()
        sfnt = parse_sfnt(raw, 0)
        steam_out["overlay_font"] = {
            "path": "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings/fonts/Roboto-Medium.ttf",
            "size": len(raw),
            "sha256": sha256_bytes(raw),
            "sfnt_kind": sfnt["sfnt_kind"],
            "codepoint_count": len(sfnt["codepoints"]),
            "names": sfnt["names"],
            "role": "Steam overlay/achievement popup font; not a game UI font",
        }
    steam_input_dir = game_root / "Config" / "SteamInput"
    if steam_input_dir.is_dir():
        vdfs = sorted(p for p in steam_input_dir.iterdir() if p.is_file())
        steam_out["steam_input"] = {
            "path": "PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput",
            "file_count": len(vdfs),
            "files": [p.name for p in vdfs],
            "note": "Steam Input action manifests reference Steam's own localized "
            "tokens (#Action_Up, #Set_Game, ...); they are not game text",
        }

    # ---------------------------------------------------------------- credits tables
    # The staff-roll credits are not part of DA_LocalizeTextData_* and are not
    # localized through the 15-language key table; they live in DataTables with
    # FString fields. Recover counts and small samples only (the tables include
    # thousands of backer names, so the full list is intentionally not copied).
    credits_files = []
    credits_names = ("DT_StaffRoll.uasset", "DT_StaffRoll_Ending.uasset")
    for path, idx in sorted(
        (p, i) for p, i in io.files
        if p.startswith("PUKEY_GODDESS_SHOT_TRICK/") and p.rsplit("/", 1)[-1] in credits_names
    ):
        data = io.read_chunk(idx)
        if data is None:
            continue
        runs = extract_fstring_runs(data)
        texts = [r["text"] for r in runs]
        unique = sorted(set(texts))
        non_ascii = [r["text"] for r in runs if any(ord(ch) > 127 for ch in r["text"])]
        # Small deterministic samples: first 8 runs, 6 non-ASCII runs, last 4 runs.
        samples = []
        seen = set()
        for r in runs[:8] + [x for x in runs if any(ord(ch) > 127 for ch in x["text"])][:6] + runs[-4:]:
            tag = (r["offset"], r["encoding"])
            if tag in seen:
                continue
            seen.add(tag)
            samples.append(
                {
                    "offset": r["offset"],
                    "encoding": r["encoding"],
                    "text": truncate(r["text"], 60),
                }
            )
        credits_files.append(
            {
                "path": path,
                "chunk_index": idx,
                "decompressed_size": len(data),
                "sha256": sha256_bytes(data),
                "fstring_count": len(runs),
                "utf8_count": sum(1 for r in runs if r["encoding"] == "utf-8"),
                "utf16le_count": sum(1 for r in runs if r["encoding"] == "utf-16le"),
                "unique_count": len(unique),
                "non_ascii_count": len(non_ascii),
                "min_chars": min((len(t) for t in texts), default=0),
                "max_chars": max((len(t) for t in texts), default=0),
                "total_chars": sum(len(t) for t in texts),
                "char_class_counts": script_counts(texts),
                "samples": samples,
            }
        )
    credits_out = {
        "files": credits_files,
        "method": "heuristic scan of every byte offset for int32 FString length + "
        "NUL-terminated UTF-8/UTF-16LE printable text inside the DT_StaffRoll* "
        "DataTable chunks; counts/samples only, not a full text dump",
        "note": "Staff-roll credits/backer names are not localized through the 15-"
        "language DA_LocalizeTextData_* table and are not present in LocRes. "
        "DT_StaffRoll.uasset is the full credits list (credits plus backer names); "
        "DT_StaffRoll_Ending.uasset is the shorter ending-credits table. "
        "DA_StaffRoll/DA_StaffRoll_END020/DA_StaffRoll_Ending are placeholder/template "
        "assets containing 'STAFF ROLL (TEMP)'/'スタッフロール（仮）' strings.",
        "placeholder_assets": [
            "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/StaffRoll/DA_StaffRoll.uasset",
            "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/StaffRoll/DA_StaffRoll_END020.uasset",
            "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/EventScript/StaffRoll/DA_StaffRoll_Ending.uasset",
        ],
    }

    # exe probe: check which game text keys are embedded in the Shipping exe
    exe_path = game_root / "Binaries" / "Win64" / (GAME_DIR_NAME + "-Win64-Shipping.exe")
    exe_probe = None
    if exe_path.is_file() and all_keys:
        exe_bytes = exe_path.read_bytes()
        key_set = set(all_keys)
        u16_runs = set()
        for m in re.finditer(rb"(?:[A-Za-z0-9_\-]\x00){4,}", exe_bytes):
            try:
                u16_runs.add(m.group().decode("utf-16le"))
            except UnicodeDecodeError:
                pass
        u8_runs = set(
            m.group().decode("ascii")
            for m in re.finditer(
                rb"(?<![A-Za-z0-9_\-])[A-Za-z0-9_\-]{6,40}(?![A-Za-z0-9_\-])",
                exe_bytes,
            )
        )
        found_u16 = sorted(k for k in key_set if k in u16_runs)
        found_u8 = sorted(k for k in key_set if k in u8_runs)
        embedded = sorted(set(found_u16) | set(found_u8))
        by_asset = collections.Counter(key_info[k]["asset"] for k in embedded)
        # For embedded keys only, check whether the en/ja value (>=8 chars) is
        # also present. Short strings are skipped because they collide by chance.
        value_probes = []
        values_probed = 0
        for k in embedded:
            for lang in ("en", "ja"):
                val = key_info[k]["values"].get(lang, "")
                if len(val) < 8:
                    continue
                values_probed += 1
                f8 = val.encode("utf-8") in exe_bytes
                f16 = val.encode("utf-16le") in exe_bytes
                if f8 or f16:
                    value_probes.append(
                        {
                            "key": k,
                            "asset": key_info[k]["asset"],
                            "language": lang,
                            "chars": len(val),
                            "found_utf8": f8,
                            "found_utf16le": f16,
                            "sample": truncate(val, 48),
                        }
                    )
        exe_probe = {
            "file": "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "size": len(exe_bytes),
            "sha256": sha256_bytes(exe_bytes),
            "method": "whole-token regex scan of the exe for key-shaped ASCII and "
            "UTF-16LE runs intersected with the 1447 game text keys; for embedded "
            "keys, exact UTF-8/UTF-16LE byte search for the en/ja values >=8 chars",
            "embedded_key_count": len(embedded),
            "embedded_keys_by_asset": dict(sorted(by_asset.items())),
            "embedded_keys_found_utf16le": found_u16,
            "embedded_keys_found_utf8": found_u8,
            "embedded_keys": embedded,
            "value_probe_languages": ["en", "ja"],
            "value_probe_min_chars": 8,
            "values_probed": values_probed,
            "values_found": len(value_probes),
            "value_probes": value_probes,
            "note": "The Shipping exe embeds only %d/%d game text keys (UTF-16LE "
            "FStrings, mostly Help/UI/System key names) plus some literals; it is not "
            "a complete localization table. The runtime must load the 17 "
            "DA_LocalizeTextData_* assets as the authoritative 15-language source. "
            "Value probes count exact byte matches, so common UI words may match by "
            "coincidence; non-ASCII matches such as Japanese dialog strings are real."
            % (len(embedded), len(all_keys)),
        }
        del exe_bytes

    # ---------------------------------------------------------------- runtime section
    log("[7/7] assembling catalog")
    lang_summary = {
        "steam_supported": len(steam_langs),
        "game_text_languages": len(all_langs),
        "locres_languages": len(locres_langs),
        "locmeta_compiled_cultures_engine": sorted(
            next((m.get("compiled_cultures") or [] for m in locmeta_files if m["path"].endswith("Engine/Engine.locmeta")), [])
        ),
    }
    runtime_requirements = {
        "text_source_of_truth": "17 IoStore assets PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Text/DA_LocalizeTextData_*.uasset",
        "language_codes": all_langs,
        "language_code_normalization": "Asset language codes are lowercase except System.uasset "
        "which uses zh-Hans, zh-Hant, pt-BR; normalize case for lookups. Steam "
        "supported_languages.txt names map to these codes via steam_to_bcp47.",
        "string_encoding": "UE FString: positive int32 = UTF-8 byte length incl. NUL; "
        "negative int32 = UTF-16LE code-unit count incl. NUL; empty = 0. "
        "Zero-length values do not occur in game text (0/21705).",
        "formatting": "Render values verbatim: LF-only line breaks, no markup tags, "
        "preserve leading/trailing whitespace, and substitute the {0} placeholder "
        "in the 3 SYS_05BTN_MNU_051 / SYS_05BTN_TURN_000 / SYS_05BTN_TURN_010 keys; "
        "see game_text.text_features.",
        "key_lookup": "Flat key -> 15-language value table; all 1447 keys are unique; "
        "keys are not namespaced by asset in the data, so the runtime can build one map.",
        "fallbacks": "Composite fallback chain is required: no single font covers "
        "any language's full game text because language-selector strings embed other "
        "scripts (e.g. Japanese text includes Korean/Thai/Chinese glyphs). es-419 is a "
        "separate column from es; pt-br has no pt/pt-PT counterpart.",
        "locres": "Only engine/plugin LocRes data is present (49 files, 13 languages, no "
        "zh-Hant/th/ar). Game UI/dialogue text does not come from LocRes. "
        "LocRes v3 entries are keyed by (namespace, key) with hashes and a shared string array.",
        "fonts": "Use Font_Main (body) and Font_Heading (headings) composite chains for "
        "fallback; each .ufont starts with a u32 LE sfnt byte count followed by a raw "
        "TTF (31) or OTF/CFF (1) sfnt and optional trailing data; per-language coverage "
        "is reported in fonts.language_coverage.",
        "trophies": "Steam achievements.json is English-only; localized trophy text is "
        "TROPHY_01_NAME..TROPHY_35_TEXT in game_text asset Trophy.",
        "credits": "Staff-roll credits/backer names are separate FString tables "
        "(DT_StaffRoll.uasset, DT_StaffRoll_Ending.uasset) and are not localized "
        "through the 15-language key map; see credits_tables.",
        "exe": (None if exe_probe is None else
                "The Shipping exe embeds %d/%d keys (UTF-16LE; Help/UI/System names) "
                "and some literals; it is not a complete text source, so load the DA "
                "assets." % (exe_probe["embedded_key_count"], len(all_keys))),
        "containers": "Oodle decompression is required to read the pak blocks (26 locres, "
        "32 ufont, 15 ttf, ...) and IoStore ExportBundleData chunks (all game text assets); "
        "no encryption.",
    }

    catalog = {
        "schema": SCHEMA,
        "scope": "Localization/text/font inventory of the original Windows UE5 shipping "
        "build (clean-room extraction; no iOS-port data used)",
        "source": {
            "game_dir": GAME_DIR_NAME,
            "pak_files": {
                pak_path.name: {"size": pak.size, "sha256": pak_info["sha256"]},
                io.toc_path.name: {"size": io.utoc_size, "sha256": io.utoc_sha256},
                io.ucas_path.name: {"size": io.ucas_size, "sha256": io.ucas_sha256},
                global_utoc_path.name: {"size": global_info.get("size"), "sha256": global_info.get("sha256")},
                global_ucas_path.name: {"size": global_info.get("ucas_size"), "sha256": global_info.get("ucas_sha256")},
            },
        },
        "extraction": {
            "scanner": "tools/ue5/scan_text.py",
            "oodle": oodle_info,
            "pak": "UE Pak v12 (Utf8PakDirectory), footer 221 bytes, primary index + full "
            "directory index + encoded entries; own Python parser; Oodle blocks decoded "
            "with OodleLZ_Decompress",
            "iostore": "IoStore TOC v8 (indexed, unencrypted): directory index, chunk IDs, "
            "10-byte chunk offsets, 12-byte compression blocks, block size 65536; own Python parser",
            "locres": "magic 0e147475674a03fc4a15909dc3377f1b, version byte (1 or 3), "
            "string array at header offset, namespaces/keys with hashes, string indices",
            "locmeta": "magic 4fee4ca1684855836c4c46bd70da507c, version byte (0 or 2), "
            "native culture, native locres, compiled cultures",
            "game_text": "Zen package export payload parsed directly from ExportMap entry 0",
            "fonts": "sfnt table directory + cmap format 4/6/12 parser on the raw "
            "TTF/OTF payload (for .ufont: bytes 4..4+u32_le_length); per-language "
            "coverage computed against the characters used by the game text",
            "credits_tables": "heuristic byte-offset scan for FString-shaped "
            "int32 length + NUL-terminated UTF-8/UTF-16LE printable runs in the "
            "DT_StaffRoll* DataTable chunks; counts and small samples only",
        },
        "languages": {
            "summary": lang_summary,
            "steam_supported_codes": steam_langs,
            "steam_to_bcp47": {l: STEAM_TO_BCP47.get(l) for l in steam_langs},
            "game_text_codes": all_langs,
            "game_text_code_variants": {k: sorted(v) for k, v in sorted(lang_variants.items())},
            "locres_codes": sorted(locres_langs),
            "locmeta_engine_compiled_cultures": lang_summary["locmeta_compiled_cultures_engine"],
        },
        "containers": {
            "pak": pak_info,
            "iostore": io_info,
            "global_utoc": global_info,
        },
        "game_text": game_text,
        "locres": locres_out,
        "locmeta": locmeta_out,
        "steam": steam_out,
        "credits_tables": credits_out,
        "exe_probe": exe_probe,
        "fonts": fonts_out,
        "runtime_requirements": runtime_requirements,
    }
    return catalog


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Inventory localization, text and font resources of the original Windows UE5 build.")
    ap.add_argument("--original-root", default=os.environ.get("DGPS4_ORIGINAL_ROOT", r"C:\dgps4-cache\original"),
                    help="extracted original cache root containing PUKEY_GODDESS_SHOT_TRICK/ and Engine/")
    ap.add_argument("--out", default="analysis/text/text_catalog.json", help="output JSON path")
    ap.add_argument("--oodle-dll", default=None, help="path to oodle-data-shared.dll (or set OODLE_DLL)")
    ap.add_argument("--no-oodle", action="store_true", help="do not load Oodle; skip compressed parts")
    ap.add_argument("--samples", type=int, default=2, help="max sample values per asset/file (default 2)")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    catalog = scan(args)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    out_path.write_text(text, encoding="utf-8", newline="\n")
    gt = catalog["game_text"]
    print("wrote %s (%d bytes)" % (out_path, len(text.encode("utf-8"))))
    print("game_text: %d assets, %d entries x %d languages = %d values" % (
        gt["asset_count"], gt["entries"], gt["language_count"], gt["total_values"]))
    print("locres: %d files, %d entries; locmeta: %d files" % (
        catalog["locres"]["file_count"], catalog["locres"]["total_entries"], catalog["locmeta"]["file_count"]))
    print("fonts: %d ufont, %d ttf, %d iostore font assets" % (
        catalog["fonts"]["inventory_counts"]["pak_ufont"],
        catalog["fonts"]["inventory_counts"]["pak_ttf"],
        catalog["fonts"]["inventory_counts"]["iostore_font_assets"]))
    print("oodle: %s" % ("available" if catalog["extraction"]["oodle"]["available"] else "MISSING (compressed items skipped)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
