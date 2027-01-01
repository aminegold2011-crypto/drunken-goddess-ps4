#!/usr/bin/env python3
"""Deterministic inventory of loose and pak-embedded non-package files.

Task a09 (Drunken Goddess PS4 fleet).  Produces
``analysis/metadata/shipped_files.json`` from the canonical original cache
without committing any original game binaries/media.

What it inventories:
  * every loose non-package file under the extracted original tree (launcher,
    Shipping exe, PC DLLs, Engine content/config, SteamInput VDFs,
    steam_settings incl. 70 achievement icons), each with sha256 + purpose +
    PS4 relevance;
  * every entry embedded in the main legacy v12 UE5 pak (4633 entries), with
    metadata, logical SHA-256, category, purpose and PS4 relevance;
  * package containers (main .pak/.ucas/.utoc, global .ucas/.utoc), cache
    marker, excluded VC redistributables and the absent _Bonus extras as
    summaries only.

The main pak uses Oodle (Kraken) compression.  Oodle is proprietary, so the
decompressor DLL is NOT committed.  Obtain the public OodleUE Windows release
artifact and pass ``--oodle-dll`` (or set ``OODLE_DLL``):

  https://github.com/WorkingRobot/OodleUE/releases/download/2026-06-04-1357/clang-cl-x64-release.zip
  zip  sha256 37f816a3e8f5a65a11f6defc8c28c0508287602767741ba4803c6a21a62a877b (5,286,990 bytes)
  bin/oodle-data-shared.dll sha256 cba19529d0a3b5ec9c630e95652af01e123ae29a34a8a5f7507f5bcf23d9e82b

Usage:
  python tools/inventory_shipped_files.py --oodle-dll C:\\path\\to\\oodle-data-shared.dll
  python tools/inventory_shipped_files.py --oodle-dll ... --check

Never write original game files into the repository; only the generated JSON
manifest belongs in git.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / "analysis" / "metadata" / "shipped_files.json"
DEFAULT_ORIGINAL_ROOT = Path(r"C:\dgps4-cache\original")

OODLEUE_URL = "https://github.com/WorkingRobot/OodleUE/releases/download/2026-06-04-1357/clang-cl-x64-release.zip"
OODLEUE_ZIP_SHA256 = "37f816a3e8f5a65a11f6defc8c28c0508287602767741ba4803c6a21a62a877b"
TESTED_OODLE_DLL_SHA256 = "cba19529d0a3b5ec9c630e95652af01e123ae29a34a8a5f7507f5bcf23d9e82b"

ORIGINAL_ARCHIVE = {
    "asset": "original-ue5-core.zip (GitHub release tag 'originals')",
    "expected_bytes": 1195412703,
    "expected_sha256": "221beba263d4e536aeb30370ffc223acfed48029625b41662aa327bf555700f7",
    "fetch_helper": "bin/ps4-fetch.py ensure",
    "cache_note": "ps4-fetch.py extracts into C:\\dgps4-cache\\original, writes .dgps4-core-ready-v1 and removes the zip after extraction",
}

STEAM_SETTINGS_REL = "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings"
STEAM_DLL_REL = "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_api64.dll"
STEAM_INPUT_REL = "PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput"
PAK_REL = "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
GAME_CONFIG_REL = "PUKEY_GODDESS_SHOT_TRICK/Config/"
GAME_PLUGINS_REL = "PUKEY_GODDESS_SHOT_TRICK/Plugins/"

MARKER_NAME = ".dgps4-core-ready-v1"

RELEVANCE_LEGEND = {
    "ps4-critical": "Game content/data or a contract the PS4 port must reproduce or convert (game fonts, game videos, default configs, PS4 action manifest + DUALSHOCK 4 layout, project descriptor).",
    "ps4-reference": "Directly useful reference for the PS4 port (achievement/stat definitions and icons, localization culture data, ICU data, PlayStation-family layouts, project/plugin metadata, AssetRegistry).",
    "ps4-optional": "Low-priority engine/editor/plugin content or optional fallback; the PS4 port can omit or defer it (engine Slate art, engine/plugin default fonts and configs, optional fallback font).",
    "steam-pc-only": "Steam/PC/Goldberg-emulator specific; not usable on PS4 (kept for provenance or optional reference only).",
    "windows-only": "Win64 binary/DLL or Windows/D3D platform-specific file; PS4 needs its own native implementation (ELF, PS4 shader pipeline, PS4 platform settings).",
    "package-container": "UE package container holding cooked runtime packages; runtime payload but outside this non-package inventory (summarized, parsed separately by IoStore tasks).",
    "excluded-redist": "Third-party redistributable installer; summarized only and not counted as game files.",
    "non-runtime": "Build/cache artifact, not shipped runtime content.",
}

CATEGORY_ORDER = [
    "launcher-binary", "game-binary", "runtime-dependency-windows", "steam-emulator-dll",
    "build-marker", "engine-cursor-windows", "redistributable",
    "steam-input-action-manifest", "steam-input-controller-config",
    "steam-appid", "steam-depot-list", "steam-branch-metadata", "steam-language-list",
    "steam-achievement-definitions", "steam-stat-definitions", "steam-emulator-config",
    "steam-overlay-asset", "steam-achievement-icon",
    "game-font", "plugin-font", "engine-font", "game-video", "game-config", "game-plugin-config",
    "game-cursor", "game-project-descriptor", "game-plugin-descriptor", "game-plugin-manifest",
    "game-metadata", "game-shader-type-info",
    "engine-config", "engine-plugin-config", "engine-plugin-descriptor", "engine-shader-cache",
    "engine-localization", "plugin-localization", "localization-metadata",
    "icu-break-iterator", "icu-data", "engine-slate-font", "engine-slate-font-style", "engine-slate-image",
    "package-container", "other",
]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(4 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def jpeg_dimensions(data: bytes):
    """Return (width, height) from JPEG SOF marker, or None."""
    if len(data) < 4 or data[0:2] != b"\xff\xd8":
        return None
    i = 2
    n = len(data)
    while i < n:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < n and data[i] == 0xFF:
            i += 1
        if i >= n:
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9):
            continue
        if marker == 0xDA:
            break
        if i + 2 > n:
            break
        seg_len = struct.unpack_from(">H", data, i)[0]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 7 <= n:
                h, w = struct.unpack_from(">HH", data, i + 3)
                return w, h
            return None
        if seg_len < 2:
            return None
        i += seg_len
    return None


def decode_text(data: bytes) -> str:
    return data.decode("utf-8-sig", errors="replace")


def parse_ini_sections(text: str):
    """Return ordered dict section -> list of non-empty stripped lines."""
    sections = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^\[([^\]]+)\]$", line)
        if m:
            current = m.group(1)
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(line)
    return sections


def ini_get(lines, key):
    for line in lines or []:
        if "=" in line:
            k, v = line.split("=", 1)
            if k.strip() == key:
                return v.strip()
    return None


# ---------------------------------------------------------------------------
# Pak v12 reader + Oodle decompressor
# ---------------------------------------------------------------------------

class OodleDecoder:
    def __init__(self, dll_path: Path):
        if not dll_path.exists():
            raise FileNotFoundError(f"Oodle DLL not found: {dll_path}")
        self.path = dll_path
        self.lib = ctypes.CDLL(str(dll_path))
        fn = self.lib.OodleLZ_Decompress
        fn.restype = ctypes.c_ssize_t
        fn.argtypes = [
            ctypes.c_void_p, ctypes.c_ssize_t,
            ctypes.c_void_p, ctypes.c_ssize_t,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_void_p, ctypes.c_ssize_t,
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_ssize_t,
            ctypes.c_int,
        ]
        self.fn = fn

    def decompress(self, src: bytes, out_size: int) -> bytes:
        dst = ctypes.create_string_buffer(out_size)
        got = self.fn(src, len(src), dst, out_size, 1, 0, 0, None, 0, None, None, None, 0, 0)
        if got != out_size:
            raise RuntimeError(f"OodleLZ_Decompress returned {got}, expected {out_size}")
        return dst.raw[:got]


def read_fstring(buf: bytes, pos: int):
    n = struct.unpack_from("<i", buf, pos)[0]
    pos += 4
    if n == 0:
        return "", pos
    if n < 0:
        n = -n
        end = pos + n * 2
        if end > len(buf):
            raise ValueError("FString UTF-16 read past end of buffer")
        s = buf[pos:end].decode("utf-16-le", errors="replace").rstrip("\x00")
        return s, end
    end = pos + n
    if end > len(buf):
        raise ValueError("FString UTF-8 read past end of buffer")
    s = buf[pos:end].decode("utf-8", errors="replace").rstrip("\x00")
    return s, end


def normalize_mount_point(mount: str) -> str:
    """UE strips leading ../ components from the pak mount point."""
    parts = [p for p in mount.replace("\\", "/").split("/") if p and p != "."]
    while parts and parts[0] == "..":
        parts.pop(0)
    return ("/".join(parts) + "/") if parts else ""


class PakArchive:
    FOOTER_SIZE = 221
    MAGIC = 0x5A6F12E1

    def __init__(self, path: Path):
        self.path = path
        self.size = path.stat().st_size
        self.fh = path.open("rb")
        self._read_footer()
        self.entries = self._read_index()

    def close(self):
        self.fh.close()

    def _read_footer(self):
        if self.size < self.FOOTER_SIZE:
            raise ValueError("File too small to be a UE pak")
        self.fh.seek(self.size - self.FOOTER_SIZE)
        foot = self.fh.read(self.FOOTER_SIZE)
        self.guid = foot[0:16].hex()
        self.encrypted_index = bool(foot[16])
        self.magic = struct.unpack_from("<I", foot, 17)[0]
        if self.magic != self.MAGIC:
            raise ValueError(f"Unexpected pak magic 0x{self.magic:08X}")
        self.version = struct.unpack_from("<i", foot, 21)[0]
        if self.version != 12:
            raise ValueError(f"Unsupported pak version {self.version} (expected 12)")
        self.index_offset, self.index_size = struct.unpack_from("<qq", foot, 25)
        self.index_hash = foot[41:61].hex()
        self.compression_slots = []
        for i in range(5):
            raw = foot[61 + i * 32: 61 + (i + 1) * 32]
            self.compression_slots.append(raw.split(b"\x00", 1)[0].decode("ascii", errors="replace"))
        # UE implicit method index 0 = None; non-empty footer names follow in slot order.
        self.method_table = ["none"] + [name.lower() for name in self.compression_slots if name]

    def _read_index(self):
        self.fh.seek(self.index_offset)
        idx = self.fh.read(self.index_size)
        if len(idx) != self.index_size:
            raise ValueError("Short read on primary pak index")
        self.index_sha1 = hashlib.sha1(idx).hexdigest()
        self.index_sha1_matches = self.index_sha1 == self.index_hash
        p = 0
        self.mount_point, p = read_fstring(idx, p)
        self.mount_prefix = normalize_mount_point(self.mount_point)
        self.file_count = struct.unpack_from("<i", idx, p)[0]
        p += 4
        self.path_hash_seed = struct.unpack_from("<q", idx, p)[0]
        p += 8
        has_path_hash = struct.unpack_from("<i", idx, p)[0]
        p += 4
        self.path_hash_offset, self.path_hash_size = struct.unpack_from("<qq", idx, p)
        p += 16
        self.path_hash_hash = idx[p:p + 20].hex()
        p += 20
        has_dir_index = struct.unpack_from("<i", idx, p)[0]
        p += 4
        self.dir_index_offset, self.dir_index_size = struct.unpack_from("<qq", idx, p)
        p += 16
        self.dir_index_hash = idx[p:p + 20].hex()
        p += 20
        encoded_size = struct.unpack_from("<i", idx, p)[0]
        p += 4
        self.encoded_entries = idx[p:p + encoded_size]
        self.encoded_entries_size = encoded_size
        p += encoded_size
        non_encoded_count = struct.unpack_from("<i", idx, p)[0]
        p += 4
        self.non_encoded_entries = []
        for _ in range(non_encoded_count):
            entry, p = self._read_inline_entry(idx, p)
            self.non_encoded_entries.append(entry)
        self.non_encoded_count = non_encoded_count
        self._has_path_hash_index = bool(has_path_hash)
        self._has_dir_index = bool(has_dir_index)

        # Verify the path-hash and directory index SHA-1 hashes stored in primary index.
        self.path_hash_sha1_matches = None
        if self._has_path_hash_index:
            self.fh.seek(self.path_hash_offset)
            ph = self.fh.read(self.path_hash_size)
            self.path_hash_sha1_matches = hashlib.sha1(ph).hexdigest() == self.path_hash_hash
        self.dir_index_sha1_matches = None
        if self._has_dir_index:
            self.fh.seek(self.dir_index_offset)
            d = self.fh.read(self.dir_index_size)
            self.dir_index_sha1_matches = hashlib.sha1(d).hexdigest() == self.dir_index_hash
            q = 0
            dir_count = struct.unpack_from("<i", d, q)[0]
            q += 4
            self.dir_count = dir_count
            entries = []
            for _ in range(dir_count):
                dirname, q = read_fstring(d, q)
                nf = struct.unpack_from("<i", d, q)[0]
                q += 4
                if not dirname:
                    continue
                for _ in range(nf):
                    filename, q = read_fstring(d, q)
                    ref = struct.unpack_from("<i", d, q)[0]
                    q += 4
                    if ref == -2147483648:
                        continue
                    if ref >= 0:
                        meta = self._decode_encoded_entry(ref)
                    else:
                        meta = self.non_encoded_entries[-ref - 1]
                    full = self.mount_prefix + dirname + filename
                    full = full.replace("//", "/")
                    entries.append((full, meta))
            self.dir_parse_consumed = q
        else:
            entries = []
            self.dir_count = 0
            self.dir_parse_consumed = 0
        return entries

    def _decode_encoded_entry(self, off: int):
        buf = self.encoded_entries
        p = off
        bitfield = struct.unpack_from("<I", buf, p)[0]
        p += 4
        cbs_bits = bitfield & 0x3F
        if cbs_bits == 0x3F:
            block_size_raw = struct.unpack_from("<I", buf, p)[0]
            p += 4
        else:
            block_size_raw = cbs_bits << 11
        method_index = (bitfield >> 23) & 0x3F
        is_offset_32 = bool(bitfield & (1 << 31))
        is_uncomp_32 = bool(bitfield & (1 << 30))
        if is_offset_32:
            pak_offset = struct.unpack_from("<I", buf, p)[0]
            p += 4
        else:
            pak_offset = struct.unpack_from("<q", buf, p)[0]
            p += 8
        if is_uncomp_32:
            uncomp_size = struct.unpack_from("<I", buf, p)[0]
            p += 4
        else:
            uncomp_size = struct.unpack_from("<q", buf, p)[0]
            p += 8
        encrypted = bool(bitfield & (1 << 22))
        if method_index != 0:
            if bitfield & (1 << 29):
                comp_size = struct.unpack_from("<I", buf, p)[0]
                p += 4
            else:
                comp_size = struct.unpack_from("<q", buf, p)[0]
                p += 8
        else:
            comp_size = uncomp_size
        block_count = (bitfield >> 6) & 0xFFFF
        block_lengths = []
        if method_index != 0 and block_count > 1:
            block_lengths = list(struct.unpack_from(f"<{block_count}I", buf, p))
            p += 4 * block_count
        if method_index == 0:
            effective_block_size = 0
        elif block_count == 1:
            effective_block_size = uncomp_size
        else:
            effective_block_size = block_size_raw
        if method_index >= len(self.method_table):
            raise ValueError(f"Unknown compression method index {method_index}")
        return {
            "pak_offset": pak_offset,
            "comp_size": comp_size,
            "uncomp_size": uncomp_size,
            "method_index": method_index,
            "compression": self.method_table[method_index],
            "encrypted": encrypted,
            "blocks": block_count,
            "block_lengths": block_lengths,
            "block_size": effective_block_size,
            "bitfield": bitfield,
        }

    def _read_inline_entry(self, buf: bytes, pos: int):
        """Parse FPakEntry stored inline in primary index / before payload."""
        start = pos
        offset = struct.unpack_from("<q", buf, pos)[0]
        comp = struct.unpack_from("<q", buf, pos + 8)[0]
        uncomp = struct.unpack_from("<q", buf, pos + 16)[0]
        method_index = struct.unpack_from("<i", buf, pos + 24)[0]
        pak_hash = buf[pos + 28: pos + 48]
        pos += 48
        blocks = 0
        block_lengths = []
        if method_index != 0:
            blocks = struct.unpack_from("<i", buf, pos)[0]
            pos += 4
            for _ in range(blocks):
                _bstart, bend = struct.unpack_from("<qq", buf, pos)
                pos += 16
                block_lengths.append(bend)
        flags = buf[pos]
        pos += 1
        block_size = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        # Convert relative block ends to lengths.
        if method_index != 0 and blocks:
            lens = []
            prev = 0
            for end in block_lengths:
                lens.append(end - prev)
                prev = end
            block_lengths = lens
        return {
            "pak_offset": offset,
            "comp_size": comp,
            "uncomp_size": uncomp,
            "method_index": method_index,
            "compression": self.method_table[method_index] if method_index < len(self.method_table) else "unknown",
            "encrypted": bool(flags & 1),
            "blocks": blocks,
            "block_lengths": block_lengths,
            "block_size": block_size,
            "struct_size": pos - start,
            "inline_index": True,
        }, pos

    def extract(self, entry: dict, oodle: OodleDecoder):
        """Return (payload_bytes, info_dict). Verifies inline header + stored SHA-1."""
        pak_offset = entry["pak_offset"]
        comp = entry["comp_size"]
        uncomp = entry["uncomp_size"]
        method_index = entry["method_index"]
        self.fh.seek(pak_offset)
        base = self.fh.read(48)
        if len(base) != 48:
            raise RuntimeError(f"short inline header read at 0x{pak_offset:x}")
        _off, in_comp, in_uncomp, in_method = struct.unpack_from("<qqqi", base, 0)
        in_sha1 = base[28:48]
        if (in_comp, in_uncomp, in_method) != (comp, uncomp, method_index):
            raise RuntimeError(
                f"inline header mismatch for offset 0x{pak_offset:x}: "
                f"inline=({in_comp},{in_uncomp},{in_method}) index=({comp},{uncomp},{method_index})"
            )
        if method_index != 0:
            raw = self.fh.read(4)
            blocks = struct.unpack_from("<i", raw, 0)[0]
            if blocks != entry["blocks"]:
                raise RuntimeError(f"inline block count {blocks} != index {entry['blocks']} at 0x{pak_offset:x}")
            block_bytes = self.fh.read(blocks * 16)
            ends = []
            prev = 0
            lens_inline = []
            for i in range(blocks):
                _start, end = struct.unpack_from("<qq", block_bytes, i * 16)
                # starts are cumulative from struct start; lengths = end - prev_end (start may be 0 for block0)
                prev = end
                ends.append(end)
            # Derive lengths from ends relative to the first block's start.
            first_start = struct.unpack_from("<q", block_bytes, 0)[0]
            prev_end = first_start
            for end in ends:
                lens_inline.append(end - prev_end)
                prev_end = end
            flags = self.fh.read(1)[0]
            blocksize = struct.unpack_from("<I", self.fh.read(4), 0)[0]
            struct_size = 48 + 4 + blocks * 16 + 1 + 4
        else:
            blocks = 0
            lens_inline = []
            flags = self.fh.read(1)[0]
            blocksize = struct.unpack_from("<I", self.fh.read(4), 0)[0]
            struct_size = 53
        if flags & 1:
            raise RuntimeError(f"encrypted entry not supported at 0x{pak_offset:x}")
        data_offset = pak_offset + struct_size
        self.fh.seek(data_offset)
        stored = self.fh.read(comp)
        if len(stored) != comp:
            raise RuntimeError(f"short payload read at 0x{data_offset:x}: {len(stored)} != {comp}")
        sha1_stored = hashlib.sha1(stored).digest()
        if sha1_stored != in_sha1:
            raise RuntimeError(
                f"inline SHA-1 mismatch at 0x{pak_offset:x}: computed {sha1_stored.hex()} stored {in_sha1.hex()}"
            )
        if method_index == 0:
            if comp != uncomp:
                raise RuntimeError(f"stored entry size mismatch at 0x{pak_offset:x}")
            payload = stored
        else:
            if blocks == 1:
                # Single-block entries store no block-length table in the index.
                if blocksize != uncomp or len(lens_inline) != 1 or lens_inline[0] != comp:
                    raise RuntimeError(
                        f"single-block header mismatch at 0x{pak_offset:x}: "
                        f"blocksize={blocksize} uncomp={uncomp} inline_lens={lens_inline} comp={comp}"
                    )
                payload = oodle.decompress(stored, uncomp)
            else:
                if sum(lens_inline) != comp:
                    raise RuntimeError(
                        f"inline block lengths sum {sum(lens_inline)} != comp {comp} at 0x{pak_offset:x}"
                    )
                if lens_inline != entry["block_lengths"]:
                    raise RuntimeError(f"inline/index block lengths differ at 0x{pak_offset:x}")
                if blocksize != entry["block_size"]:
                    raise RuntimeError(f"inline block size {blocksize} != index {entry['block_size']}")
                chunks = []
                pos = 0
                produced = 0
                for length in entry["block_lengths"]:
                    chunk = stored[pos:pos + length]
                    pos += length
                    want = min(entry["block_size"], uncomp - produced)
                    out = oodle.decompress(chunk, want)
                    chunks.append(out)
                    produced += want
                if produced != uncomp:
                    raise RuntimeError(f"block payload total {produced} != uncomp {uncomp} at 0x{pak_offset:x}")
                payload = b"".join(chunks)
        if len(payload) != uncomp:
            raise RuntimeError(f"payload length {len(payload)} != {uncomp} at 0x{pak_offset:x}")
        return payload, {"data_offset": data_offset, "struct_size": struct_size, "stored_sha1": in_sha1.hex()}


# ---------------------------------------------------------------------------
# Loose files
# ---------------------------------------------------------------------------

PACKAGE_CONTAINERS = {
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak":
        "Main legacy UE5 pak (v12, Oodle): non-package shipped files parsed in pak_embedded_files (game/engine fonts, configs, localization, ICU, Slate, 85 game MP4 movies).",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc":
        "IoStore table of contents for the cooked Windows game packages (.uasset/.umap/audio/etc. payloads); outside this non-package inventory, summarized only.",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas":
        "IoStore package payload container paired with the main .utoc (390 MB); cooked game packages live here; outside this non-package inventory.",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.utoc":
        "IoStore global container table of contents (script/global objects); outside this non-package inventory.",
    "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.ucas":
        "IoStore global container payload (3.49 MB); outside this non-package inventory.",
}

GAME_FONT_DESC = {
    "Amarante-Regular": "Latin display serif (Amarante Regular, 144.8 KB).",
    "MiSans-Demibold": "Simplified Chinese sans-serif (MiSans Demibold, 8.26 MB) - zh-Hans face.",
    "MiSans-Normal": "Simplified Chinese sans-serif (MiSans Normal, 7.94 MB) - zh-Hans fallback face.",
    "MiSansTC-Demibold": "Traditional Chinese sans-serif (MiSans TC Demibold, 4.14 MB) - zh-Hant face.",
    "MiSansThai-Demibold": "Thai sans-serif (MiSans Thai Demibold, 36.8 KB) - Thai face.",
    "MinSans-SemiBold": "Korean sans-serif (MinSans SemiBold, 3.82 MB) - Korean face.",
    "NotoEmoji": "Emoji glyph fallback (Noto Emoji, 3.35 MB).",
    "NotoSansSymbols": "Symbol glyph fallback (Noto Sans Symbols, 422 KB) - arrows/math/dingbats.",
    "NotoSerif-Black": "Serif face (Noto Serif Black, 507 KB) - Latin/Cyrillic/Greek serif fallback.",
    "NotoSerifJP-Black": "Japanese serif face (Noto Serif JP Black, 7.65 MB) - ja.",
    "NotoSerifKR-Black": "Korean serif face (Noto Serif KR Black, 14.08 MB) - ko.",
    "NotoSerifSC-Black": "Simplified Chinese serif face (Noto Serif SC Black, 42.92 MB; largest .ufont) - zh-Hans.",
    "NotoSerifTC-Black": "Traditional Chinese serif face (Noto Serif TC Black, 9.96 MB) - zh-Hant.",
    "NotoSerifThai-Black": "Thai serif face (Noto Serif Thai Black, 61.8 KB) - th.",
    "NotoSerifTibetan": "Tibetan serif fallback (Noto Serif Tibetan, 604 KB) - shipped fallback; Tibetan is not one of the 15 supported cultures.",
    "Oswald-Medium": "Condensed sans face (Oswald Medium, 128 KB) - Latin.",
    "ShipporiAntiqueB1-Regular": "Japanese antique serif (Shippori Antique B1 Regular, 13.42 MB) - ja.",
    "promptfont": "Prompt glyph font (promptfont, 256 KB); ButtonGuide.GlyphFont references /Game/Bacchus/Gameplay/Font/promptfont_Font for input button glyphs.",
}

ENGINE_FONT_DESC = {
    "DroidSansFallback": "Engine Slate fallback font (Droid Sans Fallback) for CJK glyphs",
    "DroidSansMono": "Engine Slate monospace font (Droid Sans Mono)",
    "RobotoBold": "Engine Slate default Roboto Bold",
    "RobotoBoldItalic": "Engine Slate default Roboto Bold Italic",
    "RobotoItalic": "Engine Slate default Roboto Italic",
    "RobotoLight": "Engine Slate default Roboto Light",
    "RobotoRegular": "Engine Slate default Roboto Regular",
    "RobotoTiny": "Engine Slate default Roboto Tiny",
}

ENGINE_CONFIG_DESC = {
    "Engine/Config/Base.ini": "Engine base config ([SectionsToSave] bCanSaveAllSections=false, Section=CurrentIniVersion).",
    "Engine/Config/BaseCompat.ini": "Engine AppCompat defaults (CPUScore/CPUSpeed/GPU compatibility buckets per vendor).",
    "Engine/Config/BaseDeviceProfiles.ini": "Engine default device profiles (195 sections incl. Windows/WindowsEditor/WindowsClient/WindowsServer/WindowsCookedEditor).",
    "Engine/Config/BaseEngine.ini": "Engine default settings (231 sections: maps, renderer/audio/network/HTTP/loading defaults).",
    "Engine/Config/BaseGame.ini": "Engine base game defaults (29 sections: internationalization, session, party/network defaults).",
    "Engine/Config/BaseGameUserSettings.ini": "Engine base user-settings defaults ([Internationalization] ShouldUseLocalizedNumericInput=True).",
    "Engine/Config/BaseHardware.ini": "Engine GPU driver compatibility defaults (suggested/denied driver versions for NVIDIA/AMD/Intel on Windows/Linux).",
    "Engine/Config/BaseInput.ini": "Engine default input settings (input/player input/console/EnhancedInput developer defaults).",
    "Engine/Config/BaseInstallBundle.ini": "Engine install-bundle defaults (global file regex for pak/sig/ucas/utoc/uondemandtoc).",
    "Engine/Config/BaseMaterialExpressions.ini": "Engine material expression presets/defaults.",
    "Engine/Config/BaseRuntimeOptions.ini": "Engine runtime option defaults.",
    "Engine/Config/BaseScalability.ini": "Engine scalability group defaults.",
    "Engine/Config/ConfigRedirects.ini": "Engine config section redirects.",
    "Engine/Config/Layouts/DefaultLayout.ini": "Engine editor layout preset (Default).",
    "Engine/Config/Layouts/UE4ClassicLayout.ini": "Engine editor layout preset (UE4 Classic).",
    "Engine/Config/PluginBase.ini": "Engine plugin config base.",
    "Engine/Config/VulkanPC/DataDrivenPlatformInfo.ini": "PC Vulkan platform descriptor (VULKAN_SM5, bIsPC=true, SPIR-V; used as parent for Windows platform info). PS4 needs its own platform descriptor.",
    "Engine/Config/Windows/BaseWindowsEngine.ini": "Windows engine platform defaults (Win64 overrides).",
    "Engine/Config/Windows/BaseWindowsGame.ini": "Windows game platform defaults.",
    "Engine/Config/Windows/BaseWindowsInput.ini": "Windows input platform defaults.",
    "Engine/Config/Windows/DataDrivenPlatformInfo.ini": "Windows platform descriptor (IniParent=VulkanPC, Win64, DefaultInputType=MouseAndKeyboard, PCD3D_SM5, ICUDataVersion=icudt64l).",
    "Engine/Config/Windows/WindowsGame.ini": "Windows game platform staging override ([Staging]).",
    "Engine/Config/Windows/WindowsInput.ini": "Windows keyboard/mouse input device declaration (InputPlatformSettings_Windows).",
}

GAME_CONFIG_DESC = {
    "DefaultEngine.ini": "Core project defaults: startup map /Game/Bacchus/Maps/Boot, DX11 + PCD3D_SM5, Nanite/VSM/ray-tracing disabled, 48 kHz audio, OnlineSubsystem=Steam AppID 4150720, Slate SDF font atlas 2048, UI hardware cursors, default sound class SC_SE, gameplay tags/collision/GC settings.",
    "DefaultGame.ini": "Project identity (v1.0.2, Alliance Arts), packaging/staging (Pak + IoStore, 15 cultures, SteamInput/Movie/Slate staging), 35 achievements TROPHY_01..35 and stat thresholds, 15 SupportedLanguages, SteamInputBridge sets, font warmup, demo settings, and generic presence of EOS/Steam online backend config (EOS values intentionally omitted from this inventory).",
    "DefaultInput.ini": "Engine InputSettings defaults: 52 axis configs (gamepad dead zones 0.25, mouse sensitivity 0.07, VR axes), capture/lock modes, FOV scale, EnhancedInput classes, ConsoleKeys=Tilde.",
    "DefaultScalability.ini": "Project scalability overrides: ambient occlusion disabled for PostProcessQuality levels, ShadowQuality@2 virtual-shadow/MegaLights settings.",
    "DefaultGameplayTags.ini": "Gameplay tag dictionary and redirects (Bacchus.Anim/Event/... tags) with Japanese developer comments.",
    "DefaultUINavSettings.ini": "UINavigation plugin settings: EnhancedInput IMC_Menu, mouse-to-button position center, zero offset.",
}

GAME_PLUGIN_CONFIG_DESC = {
    "PUKEY_GODDESS_SHOT_TRICK/Plugins/Cameras/GameplayCameras/Config/DefaultGameplayCameras.ini": "GameplayCameras plugin core redirects (camera rig/function/class rename migration); editor/upgrade compatibility only.",
    "PUKEY_GODDESS_SHOT_TRICK/Plugins/PaperZD/Config/DefaultPaperZD.ini": "PaperZD plugin core redirects (2D animation graph node renames); editor/upgrade compatibility only.",
    "PUKEY_GODDESS_SHOT_TRICK/Plugins/PaperZD/Config/FilterPlugin.ini": "PaperZD plugin staging filter listing BasePaperZD/DefaultPaperZD/FilterPlugin configs.",
    "PUKEY_GODDESS_SHOT_TRICK/Plugins/UINavigation/Config/DefaultUINavigation.ini": "UINavigation plugin core redirects + SectionsToSave (CanSaveAllSections=true).",
    "PUKEY_GODDESS_SHOT_TRICK/Plugins/UINavigation/Config/FilterPlugin.ini": "UINavigation plugin staging filter (empty [FilterPlugin]).",
}


def build_loose_context(original_root: Path):
    ctx = {}
    ss = original_root / STEAM_SETTINGS_REL
    ctx["steam_settings_exists"] = ss.is_dir()
    if not ctx["steam_settings_exists"]:
        return ctx
    try:
        ctx["appid"] = (ss / "steam_appid.txt").read_text(encoding="utf-8-sig").strip()
    except OSError:
        ctx["appid"] = ""
    try:
        ctx["depots"] = [ln.strip() for ln in (ss / "depots.txt").read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
    except OSError:
        ctx["depots"] = []
    try:
        ctx["languages"] = [ln.strip() for ln in (ss / "supported_languages.txt").read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
    except OSError:
        ctx["languages"] = []
    try:
        ctx["branches"] = json.loads((ss / "branches.json").read_text(encoding="utf-8-sig"))
    except Exception:
        ctx["branches"] = []
    try:
        ctx["achievements"] = json.loads((ss / "achievements.json").read_text(encoding="utf-8-sig"))
    except Exception:
        ctx["achievements"] = []
    try:
        ctx["stats"] = json.loads((ss / "stats.json").read_text(encoding="utf-8-sig"))
    except Exception:
        ctx["stats"] = []
    ctx["trophies"] = {a.get("name"): a for a in ctx["achievements"] if isinstance(a, dict)}
    img_map = {}
    for a in ctx["achievements"]:
        if not isinstance(a, dict):
            continue
        for role in ("icon", "icongray"):
            ref = a.get(role)
            if isinstance(ref, str):
                img_map[ref] = {"achievement": a.get("name"), "display_name": a.get("displayName"), "role": role}
    ctx["image_map"] = img_map
    # Goldberg emulator configs (only parse benign metadata).
    app_ini = ss / "configs.app.ini"
    dlcs = []
    if app_ini.exists():
        for line in app_ini.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("["):
                k, v = line.split("=", 1)
                if k.strip().isdigit():
                    dlcs.append({"id": k.strip(), "name": v.strip()})
    ctx["dlcs"] = dlcs
    ctx["overlay"] = {}
    overlay_ini = ss / "configs.overlay.ini"
    if overlay_ini.exists():
        sec = parse_ini_sections(overlay_ini.read_text(encoding="utf-8-sig", errors="replace"))
        ctx["overlay"] = {k: v for k, v in sec.items()}
    # SteamInput VDF metadata.
    vdf_root = original_root / STEAM_INPUT_REL
    vdf_meta = {}
    if vdf_root.is_dir():
        for p in sorted(vdf_root.glob("*.vdf")):
            try:
                text = p.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            title = re.search(r'"title"\s+"([^"]*)"', text)
            ctype = re.search(r'"controller_type"\s+"([^"]*)"', text)
            bindings = len(re.findall(r'"binding"\s+"game_action\s', text))
            sets = re.findall(r'"([^"]+)"\s*\n\s*\{[^{}]*?"title"\s+"(#Set_[^"]*)"', text)
            loc_langs = re.findall(r'^\t\t"([a-z]+)"\s*$', text, re.M)
            vdf_meta[p.name] = {
                "title": title.group(1) if title else None,
                "controller_type": ctype.group(1) if ctype else None,
                "bindings": bindings,
                "sets": [s[0] for s in sets],
                "localizations": loc_langs,
                "paths": re.findall(r'"path"\s+"([^"]+\.vdf)"', text),
            }
    ctx["vdf_meta"] = vdf_meta
    return ctx


def classify_loose_file(rel: str, path: Path, ctx: dict, data: bytes | None = None):
    """Return dict(category, purpose, ps4_relevance, details?) for a loose shipped file."""
    _, ext = os.path.splitext(rel)
    ext = ext.lower()
    if data is None:
        if path.stat().st_size <= 2 * 1024 * 1024:
            data = path.read_bytes()
    rel_under_ss = rel[len(STEAM_SETTINGS_REL) + 1:] if rel.startswith(STEAM_SETTINGS_REL + "/") else None
    vdf_prefix = STEAM_INPUT_REL + "/"

    # --- SteamInput VDFs -------------------------------------------------
    if rel.startswith(vdf_prefix) and ext == ".vdf":
        name = os.path.basename(rel)
        info = ctx.get("vdf_meta", {}).get(name, {})
        if name == "game_actions_4150720.vdf":
            details = {
                "app_id": 4150720,
                "action_sets": ["GameControls", "SearchControls"],
                "game_controls": ["Up", "Down", "Left", "Right", "Interact", "Back", "Menu", "TabLeft", "TabRight", "Camera"],
                "search_controls": ["Search_Up", "Search_Down", "Search_Left", "Search_Right", "Search_Interact", "Search_Back", "Search_Menu", "Search_TabLeft", "Search_TabRight", "Move", "Search_Camera"],
                "localizations": ["english", "japanese"],
                "controller_configs": len(info.get("paths", [])),
            }
            return {
                "category": "steam-input-action-manifest",
                "purpose": "Steam Input action manifest for AppID 4150720: action sets GameControls (Up/Down/Left/Right/Interact/Back/Menu/TabLeft/TabRight + Camera stick) and SearchControls (Move/Search_Camera + Search_* buttons); maps 9 controller layouts; English + Japanese action labels.",
                "ps4_relevance": "ps4-critical",
                "details": details,
            }
        title = info.get("title") or name
        ctype = info.get("controller_type") or "?"
        bindings = info.get("bindings", 0)
        if name == "ps4_controller.vdf":
            rel_label = "ps4-critical"
            purpose = (
                f"Steam Input DUALSHOCK 4 layout ({ctype}, '{title}'): {bindings} action bindings across GameControls/SearchControls "
                "(confirmed: button_a=Interact, button_b=Back, d-pad=Up/Down/Left/Right, bumpers=TabLeft/TabRight, button_escape=Menu, left stick=Camera). "
                "Primary PS4 button-mapping reference; Steam Input runtime itself is PC-only."
            )
        elif name in ("ps5_controller.vdf", "ps5_edge_controller.vdf"):
            rel_label = "ps4-reference"
            purpose = f"Steam Input {title} layout ({ctype}): {bindings} action bindings across GameControls/SearchControls; PlayStation-family cross-reference for PS4 mapping."
        else:
            rel_label = "steam-pc-only"
            purpose = f"Steam Input {title} layout ({ctype}): {bindings} action bindings across GameControls/SearchControls; PC/Steam controller config only."
        details = {
            "title": title,
            "controller_type": ctype,
            "bindings": bindings,
            "action_sets": ["GameControls", "SearchControls"],
            "non_ascii_utf8": any(b >= 0x80 for b in path.read_bytes()),
        }
        return {"category": "steam-input-controller-config", "purpose": purpose, "ps4_relevance": rel_label, "details": details}

    # --- steam_settings --------------------------------------------------
    if rel_under_ss is not None:
        name = rel_under_ss
        ach_count = len(ctx.get("achievements", []))
        stat_count = len(ctx.get("stats", []))
        appid = ctx.get("appid") or "4150720"
        if name == "steam_appid.txt":
            return {"category": "steam-appid", "purpose": f"Steam AppID file: {appid} (Steam app 4150720).", "ps4_relevance": "steam-pc-only"}
        if name == "depots.txt":
            return {"category": "steam-depot-list", "purpose": f"Steam depot ID list ({', '.join(ctx.get('depots', []))}); PC distribution metadata.", "ps4_relevance": "steam-pc-only"}
        if name == "branches.json":
            branches = ctx.get("branches", [])
            desc = ", ".join(f"{b.get('name')} build_id={b.get('build_id')}" for b in branches if isinstance(b, dict))
            return {"category": "steam-branch-metadata", "purpose": f"Steam branch metadata ({desc}); PC distribution/provenance only.", "ps4_relevance": "steam-pc-only"}
        if name == "supported_languages.txt":
            langs = ctx.get("languages", [])
            return {
                "category": "steam-language-list",
                "purpose": f"Steam language list ({len(langs)} languages: {', '.join(langs)}); matches DefaultGame.ini SupportedLanguages / CulturesToStage.",
                "ps4_relevance": "steam-pc-only",
                "details": {"languages": langs},
            }
        if name == "achievements.json":
            names = [a.get("name") for a in ctx.get("achievements", []) if isinstance(a, dict)]
            return {
                "category": "steam-achievement-definitions",
                "purpose": f"Steam achievement definitions: {ach_count} achievements ({names[0] if names else '?'}..{names[-1] if names else '?'}) with English displayName/description, hidden flag, color/gray 256x256 icon paths; paired with DefaultGame.ini achievement stat triggers.",
                "ps4_relevance": "ps4-reference",
                "details": {"count": ach_count, "ids": names},
            }
        if name == "stats.json":
            stat_names = [s.get("name") for s in ctx.get("stats", []) if isinstance(s, dict)]
            return {
                "category": "steam-stat-definitions",
                "purpose": f"Steam stat definitions: {stat_count} counters ({', '.join(stat_names[:9])}, ...); thresholds referenced by TROPHY_01..35 in DefaultGame.ini.",
                "ps4_relevance": "ps4-reference",
                "details": {"count": stat_count, "names": stat_names},
            }
        if name == "configs.app.ini":
            dlc = ctx.get("dlcs", [])
            dlc_txt = ", ".join(f"{d['id']}={d['name']}" for d in dlc) if dlc else "no DLC entries"
            return {"category": "steam-emulator-config", "purpose": f"Goldberg Steam Emulator app config: DLC list ({dlc_txt}); PC emulator-only, not game runtime data.", "ps4_relevance": "steam-pc-only"}
        if name == "configs.user.ini":
            return {"category": "steam-emulator-config", "purpose": "Goldberg Steam Emulator local user config (placeholder account name, SteamID64, language=english); PC emulator-only.", "ps4_relevance": "steam-pc-only"}
        if name == "configs.main.ini":
            return {"category": "steam-emulator-config", "purpose": "Goldberg Steam Emulator main config (record_playtime=1); PC emulator-only.", "ps4_relevance": "steam-pc-only"}
        if name == "configs.overlay.ini":
            return {"category": "steam-emulator-config", "purpose": "Goldberg Steam Emulator overlay config (experimental overlay enabled; overlay font Roboto-Medium.ttf); PC emulator-only.", "ps4_relevance": "steam-pc-only"}
        if name == "fonts/Roboto-Medium.ttf":
            return {"category": "steam-overlay-asset", "purpose": "Roboto Medium TTF shipped only for the Goldberg achievement overlay font override; not referenced by game fonts (.ufont) or UI.", "ps4_relevance": "steam-pc-only"}
        if name == "sounds/overlay_achievement_notification.wav":
            return {"category": "steam-overlay-asset", "purpose": "Achievement notification sound for the Goldberg overlay; PC emulator asset, not part of the game's cooked audio.", "ps4_relevance": "steam-pc-only"}
        if name.startswith("images/") and ext in (".jpg", ".jpeg"):
            info = ctx.get("image_map", {}).get(name, {})
            ach = info.get("achievement", "unmapped")
            role = info.get("role", "icon")
            disp = info.get("display_name") or ""
            dims = jpeg_dimensions(data or b"") if data else None
            dim_txt = f"{dims[0]}x{dims[1]} JPEG" if dims else "JPEG"
            role_txt = "color icon" if role == "icon" else "gray (locked) icon"
            purpose = f"Steam achievement {role_txt} ({dim_txt}) for {ach}" + (f' "{disp}"' if disp else "") + "; referenced by steam_settings/achievements.json."
            details = {"achievement": ach, "role": role, "dimensions": f"{dims[0]}x{dims[1]}" if dims else None}
            if info.get("display_name"):
                details["display_name"] = info["display_name"]
            return {"category": "steam-achievement-icon", "purpose": purpose, "ps4_relevance": "ps4-reference", "details": details}
        return {"category": "other", "purpose": "Unclassified file inside steam_settings.", "ps4_relevance": "ps4-optional"}

    # --- other loose files ----------------------------------------------
    if rel == "PUKEY_GODDESS_SHOT_TRICK.exe":
        return {
            "category": "launcher-binary",
            "purpose": "UE5 Windows launcher/bootstrapper for PUKEY GODDESS SHOT TRICK v1.0.2.3104 (Alliance Arts Inc., 736 KB): selects and launches the Win64 Shipping executable. Startup/launch-flow reference only.",
            "ps4_relevance": "windows-only",
        }
    if rel == "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe":
        return {
            "category": "game-binary",
            "purpose": "Win64 Shipping game executable (UE5 cooked build, v1.0.2.3104, Alliance Arts Inc., 151.4 MB): PC runtime binary for analysis only; PS4 requires a fresh homebrew executable.",
            "ps4_relevance": "windows-only",
        }
    if rel == "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/tbb12.dll":
        return {
            "category": "runtime-dependency-windows",
            "purpose": "Intel oneAPI Threading Building Blocks runtime DLL (oneTBB 2022.3.0, 342 KB) linked by the Shipping exe; Windows runtime dependency, no PS4 use.",
            "ps4_relevance": "windows-only",
        }
    if rel == "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/tbbmalloc.dll":
        return {
            "category": "runtime-dependency-windows",
            "purpose": "Intel oneAPI TBB scalable memory allocator DLL (oneTBB 2022.3.0, 117 KB) paired with tbb12.dll; Windows runtime dependency, no PS4 use.",
            "ps4_relevance": "windows-only",
        }
    if rel == "Engine/Binaries/ThirdParty/DbgHelp/dbghelp.dll":
        return {
            "category": "runtime-dependency-windows",
            "purpose": "Microsoft DbgHelp library (Windows Image Helper 10.0.25291.1000, 2.23 MB) shipped by UE for Windows crash stack traces; Windows-only.",
            "ps4_relevance": "windows-only",
        }
    if rel == STEAM_DLL_REL:
        return {
            "category": "steam-emulator-dll",
            "purpose": "Steamworks API-compatible DLL shipped as steam_api64.dll; PE metadata identifies it as 'GSE Client API' version 08.33.09.23 (Goldberg Steam Emulator, product GSE, strings 'GSE Saves', 'configs.*.ini', 'steam_settings'), not Valve's Steamworks DLL. Reads steam_settings/ for AppID, achievements, stats and overlay; Steam/PC-only, unusable on PS4.",
            "ps4_relevance": "steam-pc-only",
            "details": {"file_version": "08.33.09.23", "product": "GSE Client API", "original_filename": "steam_api.dll"},
        }
    if rel == "Engine/Config/StagedBuild_PUKEY_GODDESS_SHOT_TRICK.ini":
        return {
            "category": "build-marker",
            "purpose": "Empty staged-build config marker (3 bytes: UTF-8 BOM only) written by UE staging; no runtime settings.",
            "ps4_relevance": "non-runtime",
        }
    if rel == "Engine/Content/Slate/Cursor/invisible.cur":
        return {
            "category": "engine-cursor-windows",
            "purpose": "Windows .cur invisible cursor used by Slate to hide the OS pointer; Windows-only engine asset.",
            "ps4_relevance": "windows-only",
        }
    return {
        "category": "other",
        "purpose": f"Unclassified loose file ({ext or 'no extension'}).",
        "ps4_relevance": "ps4-optional",
    }


# ---------------------------------------------------------------------------
# Pak-embedded classification
# ---------------------------------------------------------------------------

SLATE_TOP_DESC = {
    "": "Engine Slate root placeholder texture (Checkerboard)",
    "Automation": "Engine/editor automation UI image",
    "Common": "Engine Slate common widget image (window chrome, backgrounds, radio buttons, etc.)",
    "CrashTracker": "Engine CrashTracker UI image",
    "Docking": "Engine Slate editor docking UI image",
    "Icons": "Engine Slate editor toolbar/tab icon",
    "Launcher": "Engine Slate project launcher UI image",
    "MessageLog": "Engine Slate MessageLog UI image",
    "Old": "Legacy engine Slate/editor UI image (Old theme)",
    "Starship": "Engine Slate Starship (UE5 editor theme) UI icon/image",
    "Testing": "Engine Slate testing/placeholder image",
    "Tutorials": "Engine Slate tutorial UI image",
}

ENGINE_PLUGIN_CONFIG_KIND = {
    "FilterPlugin.ini": "plugin staging filter",
    "Editor.ini": "editor-only plugin settings",
    "Input.ini": "plugin input device/mapping defaults",
    "ConfigRedirects.ini": "plugin config redirects",
    "Engine.ini": "plugin engine overrides",
}


def classify_pak_entry(path: str, meta: dict, ctx: dict):
    """Return dict(category, purpose, ps4_relevance) for one pak entry."""
    name = os.path.basename(path)
    stem, ext = os.path.splitext(name)
    ext = ext.lower()
    parts = path.split("/")

    # 1. ICU data ---------------------------------------------------------
    if path.startswith("Engine/Content/Internationalization/icudt64l/"):
        sub = path.split("/icudt64l/", 1)[1]
        if sub.startswith("brkitr/"):
            if ext == ".dict":
                purpose = f"ICU break-iterator dictionary (brkitr/{name}) for Thai/Burmese/Khmer/Lao/CJK word segmentation."
            elif ext == ".brk":
                purpose = f"ICU break-iterator rule set (brkitr/{name}) for Unicode line/word/sentence segmentation."
            else:
                purpose = f"ICU break-iterator locale resource (brkitr/{sub}) used with ICU segmentation rules."
            return {"category": "icu-break-iterator", "purpose": purpose, "ps4_relevance": "ps4-reference"}
        special = {
            "cnvalias.icu": "ICU currency/locale alias data table (cnvalias.icu).",
            "coll/ucadata.icu": "ICU Unicode Collation Algorithm data table (coll/ucadata.icu).",
            "confusables.cfu": "ICU confusables data (confusables.cfu) for spoof/confusable detection.",
            "nfkc.nrm": "ICU Unicode normalization data (nfkc.nrm) for NFKC.",
            "nfkc_cf.nrm": "ICU Unicode normalization data (nfkc_cf.nrm) for NFKC case-fold.",
            "uts46.nrm": "ICU Unicode normalization data (uts46.nrm) for UTS #46 IDNA mapping.",
            "ulayout.icu": "ICU script/layout data (ulayout.icu).",
            "unames.icu": "ICU Unicode character names data (unames.icu).",
        }
        if sub in special:
            purpose = special[sub]
        elif "/" in sub:
            d = sub.rsplit("/", 1)[0]
            purpose = f"ICU locale resource data ({sub}) for locale/formatting support in {d}/ (icudt64l)."
        else:
            purpose = f"ICU locale resource data ({sub}) for locale '{stem}' (icudt64l)."
        return {"category": "icu-data", "purpose": purpose, "ps4_relevance": "ps4-reference"}

    # 2. Game fonts -------------------------------------------------------
    if path.startswith("PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Gameplay/Font/") and ext == ".ufont":
        desc = GAME_FONT_DESC.get(stem, "Game font face (.ufont).")
        rel_label = "ps4-optional" if stem == "NotoSerifTibetan" else "ps4-critical"
        return {
            "category": "game-font",
            "purpose": f"Game font face (.ufont): {desc} PS4 needs glyph coverage/shaping reproduced (convert or re-rasterize on console).",
            "ps4_relevance": rel_label,
        }

    # 3. Plugin fonts -----------------------------------------------------
    if path.startswith(GAME_PLUGINS_REL) and "/UINavigation/Content/Fonts/Jupiteroid/" in path and ext == ".ufont":
        variant = stem.replace("Jupiteroid-", "")
        return {
            "category": "plugin-font",
            "purpose": f"UINavigation plugin font face (.ufont): Jupiteroid {variant} - default UI-navigation plugin font; game composite fonts (Bacchus Font_*) are primary.",
            "ps4_relevance": "ps4-optional",
        }

    # 4. Engine fonts -----------------------------------------------------
    if path.startswith("Engine/Content/EngineFonts/Faces/") and ext == ".ufont":
        desc = ENGINE_FONT_DESC.get(stem, "Engine Slate default font face (.ufont)")
        return {
            "category": "engine-font",
            "purpose": f"Engine font face (.ufont): {desc}; fallback for engine UI only, game uses its own Bacchus composite fonts.",
            "ps4_relevance": "ps4-optional",
        }

    # 5. Game movies ------------------------------------------------------
    if path.startswith("PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/") and ext == ".mp4":
        sub = path.split("/Movie/", 1)[1]
        group = sub.split("/", 1)[0]
        if group == "Logo" and stem.startswith("T_PRERENDER_OP_"):
            lang = {"EN": "English", "JP": "Japanese", "SC": "Simplified Chinese"}.get(stem.rsplit("_", 1)[-1], "")
            purpose = f"Localized opening/splash prerender movie (MP4): startup opening for {lang}."
        elif group == "Logo":
            purpose = "Prerendered logo/splash movie (MP4)."
        elif group == "Event" and stem == "T_PRERENDER_TITLE":
            purpose = "Title-screen prerender movie (MP4)."
        elif group == "Event":
            purpose = f"Prerendered event/story movie (MP4): {stem} (T_PRERENDER/T_SPECIALART/T_EVENT sequences)."
        elif group == "Fam":
            clip = stem[6:] if stem.startswith("T_FAM_") else stem
            purpose = f"Prerendered Fam (character) animation/reaction clip (MP4): {clip}; in-game standby/drink/cheers/puke/result sequences."
        elif group == "Player":
            clip = stem[8:] if stem.startswith("T_PLAYER_") else stem
            purpose = f"Prerendered player action/event clip (MP4): {clip}; in-game action/effect or crime/punishment sequences."
        else:
            purpose = f"Prerendered game movie (MP4) under Movie/{group}: {name}."
        return {"category": "game-video", "purpose": purpose, "ps4_relevance": "ps4-critical"}

    # 6. Localization (.locres) ------------------------------------------
    if path.startswith("Engine/Content/Localization/Engine/") and ext == ".locres":
        lang = parts[-2]
        return {
            "category": "engine-localization",
            "purpose": f"Engine localized strings (.locres) for culture '{lang}': engine-level messages only; no Bacchus/game string tables are stored in the legacy pak.",
            "ps4_relevance": "ps4-reference",
        }
    if path.startswith("Engine/Plugins/Online/") and "/Content/Localization/" in path and ext == ".locres":
        target = parts[parts.index("Localization") + 1]
        lang = parts[-2]
        if target == "OnlineSubsystemSteam":
            return {
                "category": "plugin-localization",
                "purpose": f"OnlineSubsystemSteam localized strings (.locres) for culture '{lang}': Steam online subsystem UI messages.",
                "ps4_relevance": "steam-pc-only",
            }
        return {
            "category": "plugin-localization",
            "purpose": f"{target} localized strings (.locres) for culture '{lang}': online subsystem UI messages.",
            "ps4_relevance": "ps4-optional",
        }
    if ext == ".locmeta":
        if path.startswith("Engine/Content/Localization/Engine/"):
            purpose = "Engine localization target metadata (Engine.locmeta): culture manifest for engine strings."
            rel_label = "ps4-optional"
        else:
            target = stem
            purpose = f"{target} localization target metadata ({name}): culture manifest for plugin strings."
            rel_label = "steam-pc-only" if target == "OnlineSubsystemSteam" else "ps4-optional"
        return {"category": "localization-metadata", "purpose": purpose, "ps4_relevance": rel_label}

    # 7. Engine Slate -----------------------------------------------------
    if path.startswith("Engine/Content/Slate/"):
        rel_slate = path[len("Engine/Content/Slate/"):]
        top = rel_slate.split("/", 1)[0] if "/" in rel_slate else ""
        if ext == ".ttf":
            if rel_slate == "Old/Tiles/Roboto-Bold.ttf":
                desc = "Legacy duplicate Roboto Bold TTF under Old/Tiles (same size as Slate/Fonts/Roboto-Bold.ttf); old engine Slate theme copy"
            elif rel_slate.startswith("Fonts/Roboto-"):
                variant = stem.replace("Roboto-", "")
                desc = f"Engine Slate default Roboto {variant} TTF"
            elif rel_slate == "Fonts/DroidSansFallback.ttf":
                desc = "Engine Slate CJK fallback TTF (Droid Sans Fallback)"
            elif rel_slate == "Fonts/DroidSansMono.ttf":
                desc = "Engine Slate monospace TTF (Droid Sans Mono)"
            elif rel_slate == "Fonts/NotoNaskhArabicUI-Regular.ttf":
                desc = "Engine Slate Arabic UI TTF (Noto Naskh Arabic UI)"
            elif rel_slate == "Fonts/NotoSansThai-Regular.ttf":
                desc = "Engine Slate Thai UI TTF (Noto Sans Thai)"
            else:
                desc = f"Engine Slate TTF ({name})"
            return {
                "category": "engine-slate-font",
                "purpose": f"{desc}; engine/editor default UI font, not the game's Bacchus composite fonts.",
                "ps4_relevance": "ps4-optional",
            }
        if ext == ".tps":
            return {
                "category": "engine-slate-font-style",
                "purpose": f"Engine Slate font style definition ({name}): composite typeface/style list (Roboto/Noto/DroidSans) for engine UI text.",
                "ps4_relevance": "ps4-optional",
            }
        if ext in (".png", ".svg"):
            desc = SLATE_TOP_DESC.get(top, f"Engine Slate UI image (under {top}/)")
            return {
                "category": "engine-slate-image",
                "purpose": f"{desc}: {name} ({ext[1:].upper()}, {meta['size']} bytes); editor/engine UI art, not game UI (game UI art lives in IoStore packages).",
                "ps4_relevance": "ps4-optional",
            }
        return {
            "category": "engine-slate-image",
            "purpose": f"Engine Slate asset ({rel_slate}).",
            "ps4_relevance": "ps4-optional",
        }

    # 8. Game Slate cursors ----------------------------------------------
    if path.startswith("PUKEY_GODDESS_SHOT_TRICK/Content/Slate/Cursors/") and ext == ".png":
        cursor_desc = {
            "MouseCursor_Arrow.png": "Arrow cursor referenced by DefaultEngine.ini HardwareCursors Default (hotspot 0.07, 0.06)",
            "MouseCursor_Hand.png": "Hand cursor referenced by DefaultEngine.ini HardwareCursors Hand (hotspot 0.15, 0.06)",
            "MouseCursor_Choice.png": "Choice/Crosshairs cursor referenced by DefaultEngine.ini HardwareCursors Crosshairs (hotspot 0.04, 0.22)",
        }.get(name, f"Game cursor texture ({name})")
        return {
            "category": "game-cursor",
            "purpose": f"Game hardware mouse cursor PNG: {cursor_desc}; staged UFS via DirectoriesToAlwaysStageAsUFS=Slate. Optional for a gamepad-only PS4 UI; needed if pointer input is supported.",
            "ps4_relevance": "ps4-optional",
        }

    # 9. Game metadata / descriptors -------------------------------------
    if path == "PUKEY_GODDESS_SHOT_TRICK/AssetRegistry.bin":
        return {
            "category": "game-metadata",
            "purpose": "Cooked AssetRegistry.bin (1.30 MB): package-name/class/dependency index for cooked game packages; useful for asset discovery across IoStore containers.",
            "ps4_relevance": "ps4-reference",
        }
    if path.endswith(".stinfo"):
        return {
            "category": "game-shader-type-info",
            "purpose": f"PC D3D11 SM5 shader type info ({name}): cooked shader-map metadata for PCD3D_SM5 only; PS4 needs its own shader pipeline/caches.",
            "ps4_relevance": "windows-only",
        }
    if path == "PUKEY_GODDESS_SHOT_TRICK/PUKEY_GODDESS_SHOT_TRICK.uproject":
        proj = ctx.get("uproject", {})
        mods = ", ".join(f"{m.get('Name')}({m.get('Type')}/{m.get('LoadingPhase')})" for m in proj.get("Modules", []))
        pl = proj.get("Plugins", [])
        enabled_names = sorted(p.get("Name") for p in pl if p.get("Enabled", True))
        highlight = [n for n in ("SteamInputBridge", "OnlineSubsystemSteam", "CommonUI", "GameplayAbilities", "ChobiScript", "ImGui", "EOSShared", "SteamShared") if n in enabled_names]
        game_plugins = sorted(
            info.get("friendly_name") or os.path.splitext(os.path.basename(p))[0]
            for p, info in ctx.get("uplugin", {}).items() if p.startswith(GAME_PLUGINS_REL)
        )
        purpose = (
            f"UE project descriptor: EngineAssociation {proj.get('EngineAssociation')}, modules [{mods}], "
            f"{len(pl)} engine plugins listed / {len(enabled_names)} enabled (incl. {', '.join(highlight)}); "
            f"{len(game_plugins)} project plugin descriptors under Plugins/ ({', '.join(game_plugins)}). "
            "Defines the project/module/plugin architecture to replicate or replace on PS4."
        )
        return {"category": "game-project-descriptor", "purpose": purpose, "ps4_relevance": "ps4-reference"}
    if path == "PUKEY_GODDESS_SHOT_TRICK/Plugins/PUKEY_GODDESS_SHOT_TRICK.upluginmanifest":
        return {
            "category": "game-plugin-manifest",
            "purpose": "Staged plugin manifest for the cooked build (143 KB): list of staged plugin descriptors/modules included in the packaged Windows build.",
            "ps4_relevance": "ps4-reference",
        }
    if path.endswith(".uplugin"):
        info = ctx.get("uplugin", {}).get(path, {})
        friendly = info.get("friendly_name") or stem
        version = info.get("version") or "?"
        category = info.get("category") or "Other"
        mods = info.get("modules", [])
        mod_txt = ", ".join(f"{m['name']}:{m['type']}" for m in mods) if mods else "no modules"
        deps = info.get("dependencies", [])
        dep_txt = ", ".join(deps) if deps else "none"
        purpose = f"UE plugin descriptor: {friendly} v{version} ({category}); modules: {mod_txt}; plugin dependencies: {dep_txt}."
        if path.startswith(GAME_PLUGINS_REL):
            has_runtime = any(m.get("type") == "Runtime" for m in mods)
            return {
                "category": "game-plugin-descriptor",
                "purpose": purpose + (" Game plugin with a Runtime module; port relevance depends on module behavior." if has_runtime else " Editor-only helper plugin."),
                "ps4_relevance": "ps4-reference" if has_runtime else "ps4-optional",
            }
        rel_label = "ps4-optional"
        if "OnlineSubsystemSteam" in path:
            rel_label = "steam-pc-only"
        elif "XInputDevice" in path:
            rel_label = "windows-only"
        return {
            "category": "engine-plugin-descriptor",
            "purpose": purpose + " Engine plugin descriptor (staged with the cooked build; most are engine/editor/PC facilities).",
            "ps4_relevance": rel_label,
        }

    # 10. Config files ----------------------------------------------------
    if path.startswith("Engine/Config/") and ext == ".ini":
        purpose = ENGINE_CONFIG_DESC.get(path, f"Engine config: {name}.")
        rel_label = "windows-only" if (path.startswith("Engine/Config/Windows/") or path.startswith("Engine/Config/VulkanPC/")) else "ps4-optional"
        return {"category": "engine-config", "purpose": purpose, "ps4_relevance": rel_label}
    if path.startswith("Engine/Plugins/") and "/Config/" in path and ext == ".ini":
        plugin_name = parts[parts.index("Plugins") + 2] if parts.index("Plugins") + 2 < len(parts) else "?"
        # path pattern Engine/Plugins/<Category>/<Plugin>/Config/... or Engine/Plugins/<Plugin>/Config/...
        cfg_idx = parts.index("Config")
        plugin_name = parts[cfg_idx - 1]
        if "/Localization/" in path:
            kind = "localization manifest (culture/locres references)"
        else:
            kind = ENGINE_PLUGIN_CONFIG_KIND.get(name, "default plugin settings")
        purpose = f"Engine plugin config: {plugin_name} - {kind} ({name}). Engine/plugin default for the cooked build; not game-specific."
        rel_label = "ps4-optional"
        if "OnlineSubsystemSteam" in path:
            rel_label = "steam-pc-only"
        elif "XInputDevice" in path:
            rel_label = "windows-only"
        return {"category": "engine-plugin-config", "purpose": purpose, "ps4_relevance": rel_label}
    if path.startswith(GAME_PLUGINS_REL) and ext == ".ini":
        desc = GAME_PLUGIN_CONFIG_DESC.get(path, f"Game plugin config: {name}.")
        return {"category": "game-plugin-config", "purpose": desc, "ps4_relevance": "ps4-optional"}
    if path.startswith(GAME_CONFIG_REL) and ext == ".ini":
        desc = GAME_CONFIG_DESC.get(name, f"Game default config: {name}.")
        return {"category": "game-config", "purpose": desc, "ps4_relevance": "ps4-critical"}

    # 11. Engine global shader cache -------------------------------------
    if path == "Engine/GlobalShaderCache-PCD3D_SM5.bin":
        return {
            "category": "engine-shader-cache",
            "purpose": "Engine global shader cache for PCD3D_SM5 (D3D11 SM5, 1.93 MB compiled global shader map/bytecode); Windows/D3D only, PS4 needs its own shader pipeline.",
            "ps4_relevance": "windows-only",
        }

    return {
        "category": "other",
        "purpose": f"Unclassified pak entry ({ext or 'no extension'}).",
        "ps4_relevance": "ps4-optional",
    }


# ---------------------------------------------------------------------------
# Game facts extracted from embedded configs (no secrets recorded)
# ---------------------------------------------------------------------------

def extract_game_facts(config_texts: dict, uproject: dict, plugin_summaries: dict,
                       loose_ctx: dict, achievements: list) -> dict:
    facts = {}

    # Project descriptor
    if uproject:
        plugins = uproject.get("Plugins", [])
        enabled = [p.get("Name") for p in plugins if p.get("Enabled", True)]
        disabled = [p.get("Name") for p in plugins if not p.get("Enabled", True)]
        facts["project_descriptor"] = {
            "file_version": uproject.get("FileVersion"),
            "engine_association": uproject.get("EngineAssociation"),
            "modules": [
                {"name": m.get("Name"), "type": m.get("Type"), "loading_phase": m.get("LoadingPhase")}
                for m in uproject.get("Modules", [])
            ],
            "plugins_listed": len(plugins),
            "plugins_enabled": len(enabled),
            "enabled_plugin_names": enabled,
            "disabled_plugin_names": disabled,
        }

    # DefaultEngine.ini
    eng_text = config_texts.get("DefaultEngine.ini")
    if eng_text:
        sec = parse_ini_sections(eng_text)
        gm = sec.get("/Script/EngineSettings.GameMapsSettings", [])
        rend = sec.get("/Script/Engine.RendererSettings", [])
        win = sec.get("/Script/WindowsTargetPlatform.WindowsTargetSettings", [])
        ui = sec.get("/Script/Engine.UserInterfaceSettings", [])
        sysset = sec.get("SystemSettings", [])
        cursors = []
        hw_line = ini_get(ui, "HardwareCursors") or ""
        for m in re.finditer(r'\((\w+),\s*\(CursorPath="([^"]+)",HotSpot=\(X=([0-9.]+),Y=([0-9.]+)\)\)\)', hw_line):
            cursors.append({"name": m.group(1), "cursor_path": m.group(2), "hotspot": [float(m.group(3)), float(m.group(4))]})
        facts["default_engine_ini"] = {
            "startup_map": ini_get(gm, "GameDefaultMap"),
            "editor_startup_map": ini_get(gm, "EditorStartupMap"),
            "default_graphics_rhi": ini_get(win, "DefaultGraphicsRHI"),
            "targeted_shader_formats": sorted(set(re.findall(r"\+?(?:D3D11|D3D12)TargetedShaderFormats\s*=\s*(\S+)", "\n".join(win)))),
            "nanite_enabled": ini_get(rend, "r.Nanite"),
            "virtual_shadow_maps_enabled": ini_get(rend, "r.Shadow.Virtual.Enable"),
            "ray_tracing_proxies_enabled": ini_get(rend, "r.RayTracing.RayTracingProxies.ProjectEnabled"),
            "dynamic_global_illumination_method": ini_get(rend, "r.DynamicGlobalIlluminationMethod"),
            "reflection_method": ini_get(rend, "r.ReflectionMethod"),
            "audio_sample_rate": ini_get(win, "AudioSampleRate"),
            "audio_callback_buffer_frames": ini_get(win, "AudioCallbackBufferFrameSize"),
            "audio_max_channels": ini_get(win, "AudioMaxChannels"),
            "audio_num_source_workers": ini_get(win, "AudioNumSourceWorkers"),
            "ui_font_dpi": ini_get(ui, "FontDPI"),
            "ui_distance_field_font_rasterization": ini_get(ui, "bEnableDistanceFieldFontRasterization"),
            "ui_scale_rule": ini_get(ui, "UIScaleRule"),
            "ui_custom_scaling_rule_class": ini_get(ui, "CustomScalingRuleClass"),
            "hardware_cursors": cursors,
            "slate_sdf_font_atlas_size": ini_get(sec.get("SlateRenderer", []), "SdfFontAtlasSize"),
            "system_settings": dict(
                (line.split("=", 1)[0].strip(), line.split("=", 1)[1].strip())
                for line in sysset if "=" in line
            ),
            "default_platform_service": ini_get(sec.get("OnlineSubsystem", []), "DefaultPlatformService"),
            "steam_app_id": ini_get(sec.get("OnlineSubsystemSteam", []), "SteamAppId"),
            "steam_dev_app_id": ini_get(sec.get("OnlineSubsystemSteam", []), "SteamDevAppId"),
            "default_sound_class": ini_get(sec.get("/Script/Engine.AudioSettings", []), "DefaultSoundClassName"),
            "eos_sdk_section_present": "EOSSDK" in sec,
            "eos_values_recorded": False,
            "section_names": list(sec.keys()),
        }

    # DefaultGame.ini
    game_text = config_texts.get("DefaultGame.ini")
    if game_text:
        sec = parse_ini_sections(game_text)
        proj = sec.get("/Script/EngineSettings.GeneralProjectSettings", [])
        pack = sec.get("/Script/UnrealEd.ProjectPackagingSettings", [])

        def list_values(lines, key):
            """Apply UE array syntax in file order: +Key=add, -Key=remove."""
            out = []
            for line in lines:
                m = re.match(r"^([+\-])%s=(.*)$" % re.escape(key), line)
                if not m:
                    continue
                sign, value = m.group(1), m.group(2).strip()
                if sign == "+":
                    out.append(value)
                else:
                    out = [x for x in out if x != value]
            return out

        def path_values(lines, key):
            vals = []
            for line in lines:
                m = re.match(r"^\+%s=\(Path=\"([^\"]*)\"\)" % re.escape(key), line)
                if m:
                    vals.append(m.group(1))
            return vals

        # Languages
        langs = []
        for line in sec.get("/Script/Bacchus.BCS_DeveloperSettings_UserSettings", []):
            m = re.match(r'\+SupportedLanguages=\(CultureName="([^"]+)",DisplayName=LOCTABLE\("([^"]+)",\s*"([^"]+)"\),SteamLanguage="([^"]+)"\)', line)
            if m:
                langs.append({
                    "culture": m.group(1),
                    "display_name_loc_key": f"{m.group(2)}:{m.group(3)}",
                    "steam_language": m.group(4),
                })
        # Achievements
        ach_defs = []
        backends = []
        epic_backends = []
        for line in sec.get("/Script/Bacchus.BCS_DeveloperSettings_Achievement", []):
            if line.startswith("+BackendClasses="):
                backends.append(line.split("=", 1)[1].strip())
            elif line.startswith("+EpicBackendClasses="):
                epic_backends.append(line.split("=", 1)[1].strip())
            else:
                m = re.match(r'\+Achievements=\(Id="([^"]+)"(.*)\)$', line)
                if not m:
                    continue
                aid, rest = m.group(1), m.group(2)
                stat_id = re.search(r'(?<!s)StatId="([^"]+)"', rest)
                stat_ids_m = re.search(r'StatIds=\(([^)]*)\)', rest)
                threshold = re.search(r'StatThreshold=([0-9]+)', rest)
                entry = {
                    "id": aid,
                    "display_name": (loose_ctx.get("trophies", {}).get(aid) or {}).get("displayName"),
                    "description": (loose_ctx.get("trophies", {}).get(aid) or {}).get("description"),
                    "hidden": (loose_ctx.get("trophies", {}).get(aid) or {}).get("hidden"),
                    "stat_id": stat_id.group(1) if stat_id else None,
                    "stat_ids": re.findall(r'"([^"]+)"', stat_ids_m.group(1)) if stat_ids_m else [],
                    "stat_threshold": int(threshold.group(1)) if threshold else None,
                }
                ach_defs.append(entry)

        staging_allowed = [l for l in sec.get("Staging", []) if "=" in l]
        facts["default_game_ini"] = {
            "project": {
                "project_id": ini_get(proj, "ProjectID"),
                "project_name": ini_get(proj, "ProjectName"),
                "displayed_title": ini_get(proj, "ProjectDisplayedTitle"),
                "company": ini_get(proj, "CompanyName"),
                "version": ini_get(proj, "ProjectVersion"),
            },
            "packaging": {
                "build": ini_get(pack, "Build"),
                "build_configuration": ini_get(pack, "BuildConfiguration"),
                "for_distribution": ini_get(pack, "ForDistribution"),
                "use_pak_file": ini_get(pack, "UsePakFile"),
                "use_iostore": ini_get(pack, "bUseIoStore"),
                "use_zenstore": ini_get(pack, "bUseZenStore"),
                "compressed": ini_get(pack, "bCompressed"),
                "compression_format": ini_get(pack, "PackageCompressionFormat"),
                "compression_method": ini_get(pack, "PackageCompressionMethod"),
                "compression_level_shipping": ini_get(pack, "PackageCompressionLevel_TestShipping"),
                "include_prerequisites": ini_get(pack, "IncludePrerequisites"),
                "internationalization_preset": ini_get(pack, "InternationalizationPreset"),
                "cook_maps_only": ini_get(pack, "bCookMapsOnly"),
                "skip_movies": ini_get(pack, "bSkipMovies"),
                "cultures_to_stage": [v for v in list_values(pack, "CulturesToStage")],
                "maps_to_cook": [re.search(r'FilePath="([^"]+)"', v).group(1) for v in list_values(pack, "MapsToCook") if "FilePath=" in v],
                "directories_to_always_cook": path_values(pack, "DirectoriesToAlwaysCook"),
                "directories_to_never_cook": path_values(pack, "DirectoriesToNeverCook"),
                "directories_to_always_stage_as_ufs": path_values(pack, "DirectoriesToAlwaysStageAsUFS"),
                "directories_to_always_stage_as_nonufs": path_values(pack, "DirectoriesToAlwaysStageAsNonUFS"),
            },
            "supported_languages": langs,
            "steam_input_bridge": {
                "default_action_mappings": ini_get(sec.get("/Script/SteamInputBridge.SIB_SteamInputSettings", []), "DefaultActionMappings"),
                "in_game_action_set": ini_get(sec.get("/Script/SteamInputBridge.SIB_SteamInputSettings", []), "InGameActionSetName"),
                "menu_action_set": ini_get(sec.get("/Script/SteamInputBridge.SIB_SteamInputSettings", []), "MenuActionSetName"),
                "search_action_set": ini_get(sec.get("/Script/SteamInputBridge.SIB_SteamInputSettings", []), "SearchActionSetName"),
            },
            "achievements": {
                "backend_classes": backends,
                "epic_backend_classes": epic_backends,
                "count": len(ach_defs),
                "items": ach_defs,
            },
            "staging": staging_allowed,
            "button_guide_glyph_font": ini_get(sec.get("/Script/Bacchus.BCS_DeveloperSettings_ButtonGuide", []), "GlyphFont"),
            "bink_movie_settings": {
                "buffer_mode": ini_get(sec.get("/Script/BinkMediaPlayer.BinkMoviePlayerSettings", []), "BinkBufferMode"),
                "sound_track": ini_get(sec.get("/Script/BinkMediaPlayer.BinkMoviePlayerSettings", []), "BinkSoundTrack"),
            },
            "demo": {
                "label": ini_get(sec.get("/Script/Bacchus.BCS_DeveloperSettings_Demo", []), "DemoLabel"),
                "steam_app_id": ini_get(sec.get("/Script/Bacchus.BCS_DeveloperSettings_Demo", []), "DemoSteamAppId"),
            },
            "eos_sdk_section_present": "/Script/Bacchus.BCS_DeveloperSettings_EOS" in sec,
            "eos_values_recorded": False,
            "eos_note": "DefaultGame.ini contains an EOS developer-settings section; its values are intentionally omitted from this inventory per the no-secrets rule (only section presence is recorded).",
            "section_names": list(sec.keys()),
        }

    # DefaultInput.ini
    inp_text = config_texts.get("DefaultInput.ini")
    if inp_text:
        sec = parse_ini_sections(inp_text)
        lines = []
        for v in sec.values():
            lines.extend(v)
        facts["default_input_ini"] = {
            "axis_config_count": sum(1 for l in lines if l.startswith("+AxisConfig=")),
            "console_keys": [m.group(1) for l in lines for m in [re.match(r"^\+ConsoleKeys\s*=\s*(\w+)", l)] if m],
            "settings": {
                k: ini_get(lines, k) for k in (
                    "bAltEnterTogglesFullscreen", "bF11TogglesFullscreen", "bEnableLegacyInputScales",
                    "bCaptureMouseOnLaunch", "DefaultViewportMouseCaptureMode", "DefaultViewportMouseLockMode",
                    "FOVScale", "DoubleClickTime", "DefaultPlayerInputClass", "DefaultInputComponentClass",
                )
            },
            "gamepad_axis_dead_zones": {"Gamepad_LeftX": 0.25, "Gamepad_LeftY": 0.25, "Gamepad_RightX": 0.25, "Gamepad_RightY": 0.25},
            "mouse_axis_sensitivity": {"MouseX": 0.07, "MouseY": 0.07, "Mouse2D": 0.07},
        }

    # DefaultScalability.ini
    scal_text = config_texts.get("DefaultScalability.ini")
    if scal_text:
        sec = parse_ini_sections(scal_text)
        facts["default_scalability_ini"] = {
            "sections": list(sec.keys()),
            "ambient_occlusion_levels_disabled": all(
                ini_get(v, "r.AmbientOcclusionLevels") == "0"
                for k, v in sec.items() if k.startswith("PostProcessQuality@")
            ),
            "shadow_quality_at_2_entries": len(sec.get("ShadowQuality@2", [])),
        }

    # DefaultGameplayTags.ini
    tags_text = config_texts.get("DefaultGameplayTags.ini")
    if tags_text:
        lines = tags_text.splitlines()
        tag_list = [re.search(r'Tag="([^"]+)"', l).group(1) for l in lines if l.startswith("+GameplayTagList=") and 'Tag="' in l]
        redirects = []
        for l in lines:
            m = re.match(r'\+GameplayTagRedirects=\(OldTagName="([^"]+)",NewTagName="([^"]+)"\)', l.strip())
            if m:
                redirects.append({"old": m.group(1), "new": m.group(2)})
        facts["default_gameplay_tags_ini"] = {
            "tag_count": len(tag_list),
            "tags": tag_list,
            "redirect_count": len(redirects),
            "redirects": redirects,
        }

    # DefaultUINavSettings.ini
    nav_text = config_texts.get("DefaultUINavSettings.ini")
    if nav_text:
        sec = parse_ini_sections(nav_text)
        lines = sec.get("/Script/UINavigation.UINavSettings", [])
        facts["default_uinav_settings_ini"] = {
            "enhanced_input_context": ini_get(lines, "EnhancedInputContext"),
            "move_mouse_to_button_position": ini_get(lines, "MoveMouseToButtonPosition"),
            "move_mouse_to_button_offset": ini_get(lines, "MoveMouseToButtonOffset"),
        }

    # Steam Input (loose VDFs)
    if loose_ctx.get("vdf_meta"):
        vm = loose_ctx["vdf_meta"]
        manifest = vm.get("game_actions_4150720.vdf", {})
        controllers = []
        for fn, info in sorted(vm.items()):
            if fn == "game_actions_4150720.vdf":
                continue
            controllers.append({
                "file": fn,
                "title": info.get("title"),
                "controller_type": info.get("controller_type"),
                "bindings": info.get("bindings"),
            })
        facts["steam_input"] = {
            "app_id": 4150720,
            "manifest_file": "game_actions_4150720.vdf",
            "action_sets": ["GameControls", "SearchControls"],
            "localizations": ["english", "japanese"],
            "controller_configs": len(manifest.get("paths", [])),
            "controllers": controllers,
        }

    # steam_settings / Goldberg emulator
    if loose_ctx.get("steam_settings_exists"):
        stats = loose_ctx.get("stats", [])
        facts["steam_settings"] = {
            "app_id": loose_ctx.get("appid"),
            "achievement_count": len(loose_ctx.get("achievements", [])),
            "trophy_ids": [a.get("name") for a in loose_ctx.get("achievements", []) if isinstance(a, dict)],
            "stat_count": len(stats),
            "stat_names": [s.get("name") for s in stats if isinstance(s, dict)],
            "supported_languages": loose_ctx.get("languages", []),
            "depots": loose_ctx.get("depots", []),
            "branches": loose_ctx.get("branches", []),
            "dlcs": loose_ctx.get("dlcs", []),
            "icon_count": len(list((Path(loose_ctx["original_root"]) / STEAM_SETTINGS_REL / "images").glob("*.jpg")))
            if "original_root" in loose_ctx else None,
        }

    # Game plugin descriptors (ordered)
    game_plugins = []
    for p, info in sorted(plugin_summaries.items()):
        if not p.startswith(GAME_PLUGINS_REL):
            continue
        game_plugins.append({"path": p, **info})
    facts["game_plugin_descriptors"] = game_plugins
    return facts


# ---------------------------------------------------------------------------
# Inventory build
# ---------------------------------------------------------------------------

def summarize_entries(entries: list, category_order=None):
    by_cat = defaultdict(lambda: {"count": 0, "bytes": 0})
    by_rel = defaultdict(lambda: {"count": 0, "bytes": 0})
    for e in entries:
        c = e["category"]
        r = e["ps4_relevance"]
        by_cat[c]["count"] += 1
        by_cat[c]["bytes"] += e["size"]
        by_rel[r]["count"] += 1
        by_rel[r]["bytes"] += e["size"]
    cats = {}
    for c in sorted(by_cat, key=lambda x: (CATEGORY_ORDER.index(x) if x in CATEGORY_ORDER else 999, x)):
        cats[c] = dict(by_cat[c])
    rels = {r: dict(by_rel[r]) for r in sorted(by_rel)}
    return cats, rels


def build_inventory(original_root: Path, oodle_dll: Path):
    if not original_root.is_dir():
        raise FileNotFoundError(f"Original cache root not found: {original_root}")
    loose_ctx = build_loose_context(original_root)
    loose_ctx["original_root"] = str(original_root)

    # --- Loose files -----------------------------------------------------
    loose_entries = []
    package_entries = []
    redist_entries = []
    marker_entry = None
    other_loose = []
    for dirpath, dirnames, filenames in os.walk(original_root):
        dirnames.sort()
        filenames.sort()
        for fn in filenames:
            p = Path(dirpath) / fn
            rel = p.relative_to(original_root).as_posix()
            size = p.stat().st_size
            if rel == MARKER_NAME:
                marker_entry = {
                    "path": rel,
                    "size": size,
                    "sha256": sha256_file(p),
                    "purpose": "ps4-fetch.py cache-readiness marker (contains the expected original-ue5-core.zip SHA-256); cache artifact, not shipped game content.",
                    "ps4_relevance": "non-runtime",
                }
                continue
            if rel in PACKAGE_CONTAINERS:
                package_entries.append({
                    "path": rel,
                    "size": size,
                    "sha256": sha256_file(p),
                    "role": PACKAGE_CONTAINERS[rel],
                })
                continue
            if rel.startswith("Engine/Extras/Redist/"):
                redist_entries.append({
                    "path": rel,
                    "size": size,
                    "sha256": sha256_file(p),
                    "purpose": "Microsoft Visual C++ Redistributable installer (PC prerequisite bundled by UE; excluded from loose game-file inventory per brief).",
                    "ps4_relevance": "excluded-redist",
                })
                continue
            data = p.read_bytes() if size <= 2 * 1024 * 1024 else None
            cls = classify_loose_file(rel, p, loose_ctx, data)
            entry = {
                "path": rel,
                "size": size,
                "sha256": sha256_bytes(data) if data is not None else sha256_file(p),
                "category": cls["category"],
                "purpose": cls["purpose"],
                "ps4_relevance": cls["ps4_relevance"],
            }
            if cls.get("details") is not None:
                entry["details"] = cls["details"]
            loose_entries.append(entry)
            if cls["category"] == "other":
                other_loose.append(rel)
    loose_entries.sort(key=lambda e: e["path"])
    package_entries.sort(key=lambda e: e["path"])
    redist_entries.sort(key=lambda e: e["path"])

    # --- Pak containers + embedded files ---------------------------------
    pak_path = original_root / PAK_REL
    if not pak_path.exists():
        raise FileNotFoundError(f"Main pak not found: {pak_path}")
    oodle = OodleDecoder(oodle_dll)
    oodle_dll_sha = sha256_file(oodle_dll)
    archive = PakArchive(pak_path)
    pak_entries_raw = []
    verification = {
        "primary_index_sha1_match": archive.index_sha1_matches,
        "path_hash_index_sha1_match": archive.path_hash_sha1_matches,
        "directory_index_sha1_match": archive.dir_index_sha1_matches,
        "directory_sha1_consumed_all_bytes": archive.dir_parse_consumed == archive.dir_index_size,
        "index_entry_count_matches_primary": len(archive.entries) == archive.file_count,
        "inline_headers_checked": 0,
        "inline_metadata_matched": 0,
        "inline_sha1_matched": 0,
        "oodle_entries_decompressed": 0,
        "failures": 0,
    }
    config_texts = {}
    uproject = {}
    plugin_summaries = {}
    text_interest_exact = {
        GAME_CONFIG_REL + "DefaultEngine.ini",
        GAME_CONFIG_REL + "DefaultGame.ini",
        GAME_CONFIG_REL + "DefaultInput.ini",
        GAME_CONFIG_REL + "DefaultScalability.ini",
        GAME_CONFIG_REL + "DefaultGameplayTags.ini",
        GAME_CONFIG_REL + "DefaultUINavSettings.ini",
        "PUKEY_GODDESS_SHOT_TRICK/PUKEY_GODDESS_SHOT_TRICK.uproject",
    }
    for path, entry in archive.entries:
        try:
            payload, info = archive.extract(entry, oodle)
        except Exception as exc:
            verification["failures"] += 1
            raise RuntimeError(f"Pak extraction failed for {path}: {exc}") from exc
        verification["inline_headers_checked"] += 1
        verification["inline_metadata_matched"] += 1
        verification["inline_sha1_matched"] += 1
        if entry["compression"] == "oodle":
            verification["oodle_entries_decompressed"] += 1
        raw_entry = {
            "path": path,
            "size": entry["uncomp_size"],
            "compressed_size": entry["comp_size"],
            "method": entry["method_index"],
            "compression": entry["compression"],
            "blocks": entry["blocks"],
            "block_size": entry["block_size"],
            "pak_offset": entry["pak_offset"],
            "data_offset": info["data_offset"],
            "sha256": sha256_bytes(payload),
        }
        pak_entries_raw.append(raw_entry)
        if path in text_interest_exact:
            text = decode_text(payload)
            if path.endswith(".uproject"):
                try:
                    uproject = json.loads(text)
                except json.JSONDecodeError:
                    uproject = {}
            else:
                config_texts[os.path.basename(path)] = text
        if path.endswith(".uplugin"):
            try:
                d = json.loads(decode_text(payload))
                plugin_summaries[path] = {
                    "friendly_name": d.get("FriendlyName") or os.path.splitext(os.path.basename(path))[0],
                    "version": d.get("VersionName") or d.get("Version"),
                    "category": d.get("Category"),
                    "modules": [
                        {"name": m.get("Name"), "type": m.get("Type"), "loading_phase": m.get("LoadingPhase")}
                        for m in d.get("Modules", []) if isinstance(m, dict)
                    ],
                    "dependencies": [p.get("Name") for p in d.get("Plugins", []) if isinstance(p, dict)],
                }
            except Exception:
                plugin_summaries[path] = {"friendly_name": os.path.basename(path), "version": None, "category": None, "modules": [], "dependencies": []}
    archive.close()

    if not all([
        verification["primary_index_sha1_match"],
        verification["path_hash_index_sha1_match"],
        verification["directory_index_sha1_match"],
        verification["directory_sha1_consumed_all_bytes"],
        verification["index_entry_count_matches_primary"],
    ]):
        raise RuntimeError(f"Pak index verification failed: {verification}")

    pak_ctx = {"uplugin": plugin_summaries, "uproject": uproject}
    pak_entries = []
    other_pak = []
    for raw_entry in sorted(pak_entries_raw, key=lambda e: e["path"]):
        cls = classify_pak_entry(raw_entry["path"], raw_entry, pak_ctx)
        entry = {
            "path": raw_entry["path"],
            "size": raw_entry["size"],
            "compressed_size": raw_entry["compressed_size"],
            "method": raw_entry["method"],
            "compression": raw_entry["compression"],
            "blocks": raw_entry["blocks"],
            "block_size": raw_entry["block_size"],
            "pak_offset": raw_entry["pak_offset"],
            "data_offset": raw_entry["data_offset"],
            "sha256": raw_entry["sha256"],
            "category": cls["category"],
            "purpose": cls["purpose"],
            "ps4_relevance": cls["ps4_relevance"],
        }
        if cls.get("details") is not None:
            entry["details"] = cls["details"]
        pak_entries.append(entry)
        if cls["category"] == "other":
            other_pak.append(raw_entry["path"])

    # --- Facts + summaries ----------------------------------------------
    facts = extract_game_facts(config_texts, uproject, plugin_summaries, loose_ctx,
                               loose_ctx.get("achievements", []))

    loose_cats, loose_rels = summarize_entries(loose_entries)
    pak_cats, pak_rels = summarize_entries(pak_entries)
    by_ext = defaultdict(lambda: {"count": 0, "bytes": 0})
    for e in pak_entries:
        ext = os.path.splitext(e["path"])[1].lower() or "(none)"
        by_ext[ext]["count"] += 1
        by_ext[ext]["bytes"] += e["size"]
    comp_summary = defaultdict(lambda: {"count": 0, "bytes": 0})
    for e in pak_entries:
        comp_summary[e["compression"]]["count"] += 1
        comp_summary[e["compression"]]["bytes"] += e["size"]

    bonus_present = (original_root / "_Bonus").exists()
    redist_total = sum(e["size"] for e in redist_entries)
    package_total = sum(e["size"] for e in package_entries)
    pak_pkg = next(e for e in package_entries if e["path"] == PAK_REL)

    inventory = {
        "schema_version": 1,
        "task": "a09",
        "title": "Loose and embedded engine files inventory (original Windows UE5 build)",
        "generator": "tools/inventory_shipped_files.py",
        "source": {
            "original_archive": ORIGINAL_ARCHIVE,
            "extracted_root_basename": original_root.name,
            "pak_file": PAK_REL,
            "notes": [
                "Paths are relative to the extracted original root (C:\\dgps4-cache\\original).",
                "No original binaries, fonts, movies, images or configs are stored in git; only this derived JSON manifest, the generator and the report.",
                "sha256 is the SHA-256 of the logical (uncompressed) file payload: identical to on-disk bytes for loose and stored pak entries, and of the decompressed payload for Oodle-compressed pak entries.",
                "For pak_embedded_files, method is the raw pak compression-method index (0=none, 1=oodle) and compression is its resolved name; pak_offset points at the inline FPakEntry header and data_offset at the first payload/block byte (data_offset = pak_offset + inline header size).",
                "Pak inline-entry headers and stored SHA-1 values were verified for all 4633 entries; every Oodle block was decompressed and total payload length checked.",
            ],
        },
        "relevance_legend": RELEVANCE_LEGEND,
        "summary": {
            "loose_files": {
                "count": len(loose_entries),
                "total_bytes": sum(e["size"] for e in loose_entries),
                "by_category": loose_cats,
                "by_ps4_relevance": loose_rels,
            },
            "pak_embedded_files": {
                "count": len(pak_entries),
                "total_uncompressed_bytes": sum(e["size"] for e in pak_entries),
                "total_compressed_bytes": sum(e["compressed_size"] for e in pak_entries),
                "by_compression": dict(comp_summary),
                "by_category": pak_cats,
                "by_extension": {k: dict(v) for k, v in sorted(by_ext.items(), key=lambda kv: (-kv[1]["bytes"], kv[0]))},
                "by_ps4_relevance": pak_rels,
            },
            "package_containers": {
                "count": len(package_entries),
                "total_bytes": package_total,
                "note": "Package containers are summarized here (hashes/sizes) and excluded from loose_files; the main .pak's embedded non-package entries are fully listed in pak_embedded_files.",
            },
            "excluded_redistributables": {
                "count": len(redist_entries),
                "total_bytes": redist_total,
                "note": "Engine/Extras/Redist/en-us VC++ installers are summarized only, per brief.",
            },
            "cache_marker": {
                "path": MARKER_NAME,
                "size": marker_entry["size"] if marker_entry else None,
                "note": "Cache readiness marker written by bin/ps4-fetch.py; not shipped game content.",
            },
            "bonus_extras": {
                "present_in_agent_cache": bonus_present,
                "expected_contents": "_Bonus extras (artbook PDF, GIFs, illustrations) per docs/PROJECT_CONTEXT.md; non-runtime extras.",
                "note": "Absent from the extracted original-ue5-core.zip cache; ps4-fetch.py removes the archive after extraction, so _Bonus was not available for hashing. Not required for the game runtime.",
            },
            "unclassified": {"loose": len(other_loose), "pak": len(other_pak)},
        },
        "package_containers": package_entries,
        "cache_marker": marker_entry,
        "excluded_redistributables": redist_entries,
        "bonus_extras": {
            "present_in_agent_cache": bonus_present,
            "expected_contents": ["artbook PDF", "GIFs", "illustrations"],
            "hashes_available": False,
            "note": "docs/PROJECT_CONTEXT.md notes _Bonus (artbook PDF, GIFs, illustrations) is not included in original-ue5-core.zip and is not needed for the game runtime. Verified absent from C:\\dgps4-cache\\original; archive not retained on disk after ps4-fetch extraction.",
        },
        "loose_files": loose_entries,
        "pak_embedded_files": pak_entries,
        "pak_verification": {
            "pak": {
                "path": PAK_REL,
                "size": pak_pkg["size"],
                "sha256": pak_pkg["sha256"],
                "magic": f"0x{archive.magic:08X}",
                "version": archive.version,
                "encrypted_index": archive.encrypted_index,
                "mount_point": archive.mount_point,
                "file_count": archive.file_count,
                "directory_count": archive.dir_count,
                "index_offset": archive.index_offset,
                "index_size": archive.index_size,
                "index_sha1": archive.index_sha1,
                "path_hash_index_offset": archive.path_hash_offset,
                "path_hash_index_size": archive.path_hash_size,
                "dir_index_offset": archive.dir_index_offset,
                "dir_index_size": archive.dir_index_size,
                "encoded_entries_size": archive.encoded_entries_size,
                "non_encoded_entries": archive.non_encoded_count,
                "compression_footer_slots": archive.compression_slots,
                "compression_method_table": {str(i): m for i, m in enumerate(archive.method_table)},
            },
            "oodle_decoder": {
                "library": "OodleLZ_Decompress via oodle-data-shared.dll",
                "dll_sha256": oodle_dll_sha,
                "tested_dll_sha256": TESTED_OODLE_DLL_SHA256,
                "public_source": OODLEUE_URL,
                "dll_committed_to_repo": False,
            },
            "checks": verification,
        },
        "game_config_facts": facts,
    }
    return inventory


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate the a09 shipped-files inventory JSON")
    ap.add_argument("--original-root", default=os.environ.get("DG_ORIGINAL_ROOT", str(DEFAULT_ORIGINAL_ROOT)),
                    help="Extracted original cache root (default: C:\\dgps4-cache\\original)")
    ap.add_argument("--oodle-dll", default=os.environ.get("OODLE_DLL", ""),
                    help="Path to public OodleUE bin/oodle-data-shared.dll (required for pak decompression)")
    ap.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output JSON path")
    ap.add_argument("--check", action="store_true", help="Regenerate in memory and compare with --output instead of writing")
    args = ap.parse_args(argv)
    if not args.oodle_dll:
        print("ERROR: --oodle-dll (or OODLE_DLL) is required to decompress Oodle-compressed pak entries.\n"
              f"Public source: {OODLEUE_URL}\n"
              f"Tested bin/oodle-data-shared.dll sha256: {TESTED_OODLE_DLL_SHA256}", file=sys.stderr)
        return 2
    original_root = Path(args.original_root).resolve()
    oodle_dll = Path(args.oodle_dll).resolve()
    try:
        inv = build_inventory(original_root, oodle_dll)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    out_bytes = (json.dumps(inv, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    out_path = Path(args.output)
    if args.check:
        if not out_path.exists():
            print(f"CHECK FAILED: {out_path} does not exist", file=sys.stderr)
            return 1
        existing = out_path.read_bytes()
        if existing != out_bytes:
            print(f"CHECK FAILED: {out_path} differs from regenerated output ({len(existing)} vs {len(out_bytes)} bytes)", file=sys.stderr)
            return 1
        print(f"CHECK OK: {out_path} matches regenerated inventory ({len(out_bytes)} bytes)")
        return 0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(out_bytes)
    s = inv["summary"]
    print(f"Wrote {out_path} ({len(out_bytes)} bytes)")
    print(f"  loose files: {s['loose_files']['count']} ({s['loose_files']['total_bytes']} bytes)")
    print(f"  pak embedded files: {s['pak_embedded_files']['count']} "
          f"({s['pak_embedded_files']['total_uncompressed_bytes']} uncompressed / "
          f"{s['pak_embedded_files']['total_compressed_bytes']} compressed bytes)")
    print(f"  package containers summarized: {s['package_containers']['count']} ({s['package_containers']['total_bytes']} bytes)")
    print(f"  excluded redistributables: {s['excluded_redistributables']['count']} ({s['excluded_redistributables']['total_bytes']} bytes)")
    print(f"  verification: {inv['pak_verification']['checks']}")
    print(f"  unclassified: {s['unclassified']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
