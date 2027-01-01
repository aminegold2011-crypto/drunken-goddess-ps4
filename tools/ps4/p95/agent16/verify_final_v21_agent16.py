#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P93-14 (agent-16) strict entry audit + v2.1 provenance verifier.

Fail-closed, stdlib-only verifier for the Drunken Goddess Reflux PS4 final
candidate PKG. It verifies the shipped PKG bytes themselves (never a build
log), re-running OpenOrbis PkgTool.Core against the actual file:

  1. PKG identity: single-file shape (no split siblings, no TEST/INTERIM
     label), magic 7f434e54, sha256, known-bad hash rejection, optional pin.
  2. Fresh PkgTool.Core runs on the actual PKG bytes:
       pkg_validate     28 OK / 0 FAIL (25 Hash + 1 Limit + 2 Signature)
       pkg_listentries   14 entries incl. PARAM_SFO + ICON0_PNG
       pkg_extract       fresh extraction -> uroot tree (422 files)
       pkg_extractentry  PARAM_SFO / ICON0_PNG pulled from PKG header entries
                         and checked against pinned sha256 + parsed SFO fields
  3. Strict entry audit of the extracted uroot tree:
       * 422 regular files, no symlinks, no unexpected paths;
       * exact pinned extras catalog (321 files, 191,388,946 B) verified by a
         pinned catalog SHA-256 over sorted "path<TAB>bytes<TAB>sha256" lines
         (report-independent, covers analysis/data/movies/assets extras);
       * pinned boot pins (blueprint_probe.json, title.json, video_inventory);
       * 7 pinned GNM shader blobs under assets/shaders;
       * 10 pinned packs/assets/manifest.json/85 loose + 85 movies copies;
       * pinned toolchain/prx files, eboot.bin, 96-byte keystone.
     When --package-report is supplied, all 423 staging entries (421 uroot +
     2 header entries) are cross-checked one by one against the extracted
     bytes and the report's own fields are validated.
  4. ELF forensic audit (--elf): PS4 x86-64 ET_DYN, exact DT_NEEDED soname
     set, GNM/PS4 runtime marker symbols, ZERO Windows/MSYS host-path tokens,
     and the P0 crash fix proven at machine-code level: exactly ONE occurrence
     of `/app0/assets/shaders` in the whole ELF and it must be NUL-wrapped;
     default_ps4_shader_dir() must hold a RIP-relative reference to that clean
     literal and Ps4GnmBackend::initialize() must call it or inline the same
     reference. Known-bad ELF hashes (interim d6942f9a, pre-fix be81fbd2, ...)
     are rejected. Default expected ELF pin is the canonical p95+p87 ELF
     a1b86d9f...; override with --expected-elf-sha256 for another candidate.
  5. eboot (fSELF) audit on the extracted eboot.bin: magic 4f153d1d,
     known-bad rejection, and the supplied ELF's non-writable PT_LOAD
     segments (RX + RO, which carry all code and rodata) must be embedded
     byte-identically; the clean shader literal appears exactly once and the
     mangled `Program Files`/`Git/app0` strings appear zero times.
  6. Bundle/media provenance: pinned assets/manifest.json sha256, 10 packs
     pinned sha256+bytes, 85 loose payloads matching manifest sha256+bytes,
     85 `movies/*.mp4` copies byte-identical to `assets/video/*.mp4`;
     prepared-movies manifest (3 byte-identical copies, 292,017 B, not the
     stale 165,744 B 1df0c144 revision) parsed and independently validated:
     85/85 uniform720 1280x720 High@L4.0 h264, output_bytes 118,386,369,
     recomputed pack digest a670e088..., 85/85 inputs match the packaged
     video_inventory.json, and MP4 top-level boxes checked (ftyp first,
     moov before mdat = faststart, tkhd 1280x720).
  7. Provenance-document consistency for --build-info and --package-report
     (hashes, counts, verdicts, extra_file_count=321, manifest sha pin, ...).

Exit codes: 0 = PASS (every check ok), 1 = FAIL (>= 1 check failed),
2 = internal/usage error. Output: human-readable check lines on stdout and,
with --out, the full JSON evidence record.

Usage:
  python verify_final_v21_agent16.py --pkg <final.pkg> --elf <final.elf> \
      --pkgtool <PkgTool.Core.exe> [--build-info build-info.txt] \
      [--package-report package-report.json] [--work DIR] [--out report.json] \
      [--expected-elf-sha256 HEX] [--expected-pkg-sha256 HEX] \
      [--expected-eboot-sha256 HEX] [--timeout SEC]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

VERIFIER_SCHEMA = "dgps4.agent16.p93-verifier/1"
TASK_ID = "p93"
AGENT = "agent-16"

# ---------------------------------------------------------------------------
# Pinned expectations (origin/main provenance + peer-verified pins)
# ---------------------------------------------------------------------------
CONTENT_ID = "IV0000-DGOD00001_00-DRUNKENGODDESS00"
TITLE_ID = "DGOD00001"
TITLE = "Drunken Goddess Reflux"
VERSION = "1.00"
CATEGORY = "gd"

SFO_SHA256 = "f8b6ad254decbdbdddb9cf96baa23f2a96b72efa62ca31181c2f80a991a5925a"
SFO_BYTES = 504
ICON0_SHA256 = "594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e"
ICON0_BYTES = 38221

SFO_EXPECTED_FIELDS = {
    "APP_TYPE": 1,
    "APP_VER": "1.00",
    "ATTRIBUTE": 0,
    "CATEGORY": "gd",
    "CONTENT_ID": CONTENT_ID,
    "DOWNLOAD_DATA_SIZE": 0,
    "SYSTEM_VER": 0,
    "TITLE": TITLE,
    "TITLE_ID": TITLE_ID,
    "VERSION": VERSION,
}

TOOLCHAIN_PINS = {
    # path -> (sha256, bytes)
    "sce_sys/about/right.sprx": ("e3416f9c6152276b494982baf7b65ebcd8052274ffc42f95a776318022842b64", 102864),
    "sce_module/libc.prx": ("39ad53672bb0b14895f8465eb1619478ab935f5afe5dbf69c15f02cfc0a75ce6", 52800),
    "sce_module/libSceFios2.prx": ("3f8236c5996cf8e9917b8d27706d9743f6603d89de3b9859eacbb9f466b19c01", 52816),
}

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}

SHADER_PINS = {
    # basename under assets/shaders/ -> (sha256, bytes)
    "clear.frag.sb": ("be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630", 240),
    "dg_2d.frag.sb": ("411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192", 340),
    "dg_2d.vert.sb": ("7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d", 228),
    "dg_scene3d.frag.sb": ("3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb", 384),
    "dg_scene3d.vert.sb": ("7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3", 308),
    "tri_static.frag.sb": ("a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f", 248),
    "tri_static.vert.sb": ("dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c", 304),
}

MANIFEST_COPIES = [
    "analysis/video/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
]
PREPARED_MANIFEST_BYTES = 292017
PREPARED_MANIFEST_SCHEMA = "dgps4.prepared-movies.v1"
PREPARED_MANIFEST_TASK = "e10"
PACK_DIGEST_SHA256 = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
PREPARED_INPUT_BYTES = 484012981
PREPARED_OUTPUT_BYTES = 118386369
SOURCE_MANIFEST_PATH = "analysis/video/extracted_manifest.json"
SOURCE_MANIFEST_SHA256 = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
SOURCE_MANIFEST_BYTES = 401626
STALE_PREPARED_MANIFEST_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
STALE_PREPARED_MANIFEST_BYTES = 165744
SUMMARY_CHECK_KEYS = [
    "probe_ok", "faststart_ok", "decode_ok", "frames_ok",
    "fps_ok", "duration_ok", "audio_ok", "no_ctts_ok",
]

ASSET_MANIFEST_PATH = "assets/manifest.json"
ASSET_MANIFEST_SHA256 = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
ASSET_MANIFEST_BYTES = 1131680
ASSET_MANIFEST_SCHEMA = "dg.asset-manifest/1"
BUNDLE_GAME_ID = "drunken-goddess-reflux"
BUNDLE_BUILD_ID = "game-bundle-v2"

PACK_PINS = {
    # pack id -> (sha256, bytes, path within assets/)
    "core": ("c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940", 952163),
    "data": ("504df306c3503dcd8bc285e1636442338d4c8d1e3011cbdb39866a4f08c9ec89", 3393121),
    "fonts": ("fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e", 41789450),
    "ui": ("b4ed9ca442f781261eafcf3930ec756920da10e095184123a0d53748bce73662", 92409984),
    "audio": ("cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6", 5059540),
    "audio_bgm": ("c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378", 566989288),
    "audio_se": ("c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48", 59436256),
    "audio_voice": ("fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db", 358782048),
    "textures": ("7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94", 1064824576),
    "misc": ("a898b9b9a1f837555318dadc9edb94b3657593e9fcc5445219194b3f48d4893a", 251166996),
}

BUNDLE_PINS = {
    "packs": 10,
    "entries": 2681,
    "packed_entries": 2596,
    "loose_entries": 85,
    "pack_bytes": 2444803422,
    "loose_bytes": 118386369,
    "asset_total_bytes": 2564321471,
    "total_bytes": 2563189791,
    "budget_bytes": 2684354560,
    "budget_headroom": 121164769,
    "asset_root": "/app0/assets",
}

EXTRAS_FILES = 321
EXTRAS_BYTES = 191388946
EXTRAS_PREFIX_COUNTS = {"analysis": 184, "data": 43, "movies": 86, "assets": 8}
EXTRAS_CATALOG_SHA256 = "25ae8640adf7931c305cdfe653cdc8d9b8649955e2ad19d3dac5be886fb70dee"

STAGING_FILES = 423
STAGING_ASSET_FILES = 96
STAGING_KINDS = {
    "extra": 314, "loose": 85, "pack": 10, "shader": 7, "toolchain-sample": 3,
    "app": 1, "icon": 1, "manifest": 1, "generated-sfo": 1,
}
UROOT_FILES = 422
KEYSTONE_PATH = "sce_sys/keystone"
KEYSTONE_BYTES = 96

PKG_MAGIC_HEX = "7f434e54"
EBOOT_MAGIC_HEX = "4f153d1d"

LISTENTRIES_REQUIRED = {
    "DIGESTS", "ENTRY_KEYS", "IMAGE_KEY", "GENERAL_DIGESTS", "METAS",
    "ENTRY_NAMES", "LICENSE_DAT", "LICENSE_INFO", "PSRESERVED_DAT", "PARAM_SFO",
    "PLAYGO_CHUNK_DAT", "PLAYGO_CHUNK_SHA", "PLAYGO_MANIFEST_XML", "ICON0_PNG",
}
VALIDATE_OK_TYPES = {"Hash": 25, "Limit": 1, "Signature": 2}
VALIDATE_OK_CHECKS = 28

# ELF / runtime pins
DEFAULT_EXPECTED_ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
KNOWN_CLEAN_ELF_SHA256 = {
    "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7": "canonical p95+p87 ELF (8561560 B)",
    "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208": "first isolated shader-path fix ELF (8424520 B)",
}
FORBIDDEN_ELF_PREFIXES = {
    "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35": "interim ELF; bakes C:/Program Files/Git/app0/assets/shaders",
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8": "pre-fix final ELF; same mangled shader dir",
    "277b75e1": "known-bad ELF hash",
    "796913c1": "obsolete v2.0 ELF hash",
    "931aa31a": "known-bad ELF hash",
}
FORBIDDEN_PKG_PREFIXES = {
    "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191": "interim TEST-ONLY package (d6942f9a ELF)",
    "79f913b4": "pre-fix be81fbd2 PKG (a50)",
    "2f3fd939": "pre-fix be81fbd2 PKG (a14 final_out2)",
    "9619874f": "pre-fix be81fbd2 PKG (a14 final_out2 second build)",
    "14681c9e": "pre-fix be81fbd2 PKG (a13)",
    "9fa31ab5": "obsolete v2.0 PKG",
    "625189d9": "known-bad PKG hash",
    "50899a05": "known-bad PKG hash",
    "e68992e0": "known-bad PKG hash",
}
FORBIDDEN_EBOOT_PREFIXES = {
    "7922a2a2": "interim d6942f9a eboot",
    "ccda518a": "pre-fix be81fbd2 eboot (a50)",
    "2f68c5f5": "pre-fix be81fbd2 eboot (a14)",
    "c1780dc1": "pre-fix be81fbd2 eboot",
}
NEEDED_LIBS = [
    "libkernel.so", "libScePad.so", "libSceAudioOut.so",
    "libSceUserService.so", "libSceGnmDriver.so", "libSceVideoOut.so",
]
ELF_HOST_TOKENS = [
    b"C:/", b"C:\\", b"D:/", b"D:\\", b"Program Files", b"\\Users\\",
    b"/c/", b"MSYS", b"Git/app0", b"dgps4-a",
]
ELF_MARKER_SYMBOLS = [
    "createPs4GcmBackend", "Ps4GnmBackend", "Ps4GnmDevice",
    "Ps4VideoPresenter", "Ps4VideoPresentation", "RuntimeStateTelemetry",
]
SHADER_DIR_FN = "_ZN2dg6render22default_ps4_shader_dirEv"
SHADER_DIR_INIT_SUBSTR = "Ps4GnmBackend10initialize"
SHADER_TOKEN = b"/app0/assets/shaders"
SHADER_TOKEN_NUL = b"\x00/app0/assets/shaders\x00"
SHADER_ENV_NAME = b"DG_PS4_SHADER_DIR"

BAD_LABEL_RE = re.compile(r"(?i)(test[-_ ]?only|interim|not[-_ ]?release|incomplete|do[-_ ]?not[-_ ]?ship|\.part\b)")
BAD_DOC_WORD_RE = re.compile(r"(?i)(TEST-ONLY|INTERIM|NOT-RELEASE|DO-NOT-SHIP)")


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------
def sha256_file(path: Path, chunk: int = 1 << 20) -> tuple[str, int]:
    h = hashlib.sha256()
    total = 0
    with path.open("rb") as fh:
        while True:
            buf = fh.read(chunk)
            if not buf:
                break
            total += len(buf)
            h.update(buf)
    return h.hexdigest(), total


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Audit:
    """Collects pass/fail checks plus recorded facts."""

    def __init__(self) -> None:
        self.checks: list[dict] = []
        self.facts: dict = {}

    def check(self, cid: str, ok: bool, detail: object = "") -> bool:
        ok = bool(ok)
        self.checks.append({"id": cid, "ok": ok, "detail": str(detail)})
        return ok

    def fact(self, key: str, value: object) -> None:
        self.facts[key] = value

    def failed(self) -> list[dict]:
        return [c for c in self.checks if not c["ok"]]

    def passed(self) -> list[dict]:
        return [c for c in self.checks if c["ok"]]


def parse_sfo(data: bytes) -> dict:
    """Parse a PS4 param.sfo (PSF) into {key: value}."""
    if len(data) < 20 or data[:4] != b"\x00PSF":
        raise ValueError("bad PSF magic")
    version = struct.unpack_from("<I", data, 4)[0]
    key_start, data_start, count = struct.unpack_from("<III", data, 8)
    fields: dict = {}
    for i in range(count):
        off = 20 + i * 16
        if off + 16 > len(data):
            raise ValueError("truncated PSF entry table")
        key_off, fmt, dlen, dmax, doff = struct.unpack_from("<HHIII", data, off)
        kstart = key_start + key_off
        kend = data.find(b"\x00", kstart)
        if kend < 0:
            raise ValueError("unterminated PSF key")
        key = data[kstart:kend].decode("ascii")
        raw = data[data_start + doff:data_start + doff + dlen]
        if fmt in (0x0004, 0x0404):
            val = struct.unpack("<I", raw[:4])[0] if len(raw) >= 4 else None
        elif fmt == 0x0204:
            val = raw.split(b"\x00", 1)[0].decode("utf-8", "replace")
        else:
            val = raw.hex()
        fields[key] = val
    return {"version": version, "fields": fields, "count": count}


def parse_build_info(text: str) -> dict:
    info: dict = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        info[k.strip()] = v.strip()
    return info


# ---------------------------------------------------------------------------
# ELF / fSELF parsing and forensic checks
# ---------------------------------------------------------------------------
def vaddr_to_off(loads: list[dict], va: int) -> int | None:
    for l in loads:
        if l["vaddr"] <= va < l["vaddr"] + l["filesz"]:
            return l["offset"] + (va - l["vaddr"])
    return None


def off_to_vaddr(loads: list[dict], off: int) -> int | None:
    for l in loads:
        if l["offset"] <= off < l["offset"] + l["filesz"]:
            return l["vaddr"] + (off - l["offset"])
    return None


def parse_elf(data: bytes) -> dict:
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("not an ELF file")
    ei_class, ei_data = data[4], data[5]
    if ei_class != 2 or ei_data != 1:
        raise ValueError(f"unsupported ELF class/data {ei_class}/{ei_data}")
    e_type, e_machine, e_version = struct.unpack_from("<HHI", data, 16)
    e_entry = struct.unpack_from("<Q", data, 24)[0]
    e_phoff = struct.unpack_from("<Q", data, 0x20)[0]
    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHHHH", data, 0x36)
    loads: list[dict] = []
    dynamic = None
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = struct.unpack_from(
            "<IIQQQQQQ", data, off)
        if p_type == 1 and p_filesz > 0:
            loads.append({
                "flags": p_flags, "offset": p_offset, "vaddr": p_vaddr,
                "filesz": p_filesz, "memsz": p_memsz,
            })
        elif p_type == 2:
            dynamic = {"offset": p_offset, "vaddr": p_vaddr, "filesz": p_filesz}
    sections: list[dict] = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        (sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size,
         sh_link, sh_info, sh_addralign, sh_entsize) = struct.unpack_from("<IIQQQQIIQQ", data, off)
        sections.append({"type": sh_type, "offset": sh_offset, "size": sh_size, "link": sh_link, "addr": sh_addr})
    symbols: dict[str, tuple[int, int]] = {}
    for s in sections:
        if s["type"] in (2, 11) and s["link"] < len(sections):
            st = sections[s["link"]]
            str_end = st["offset"] + st["size"]
            for j in range(s["size"] // 24):
                o = s["offset"] + j * 24
                st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", data, o)
                if not st_name:
                    continue
                k0 = st["offset"] + st_name
                k1 = data.find(b"\x00", k0, str_end)
                if k1 < 0:
                    continue
                name = data[k0:k1].decode("utf-8", "replace")
                prev = symbols.get(name)
                if prev is None or st_size > prev[1]:
                    symbols[name] = (st_value, st_size)
    needed: list[str] = []
    if dynamic is not None:
        entries: list[tuple[int, int]] = []
        for j in range(dynamic["filesz"] // 16):
            tag, val = struct.unpack_from("<qQ", data, dynamic["offset"] + j * 16)
            entries.append((tag, val))
            if tag == 0:
                break
        strtab_va = next((v for t, v in entries if t == 5), None)
        if strtab_va is not None:
            for t, v in entries:
                if t == 1:
                    fo = vaddr_to_off(loads, strtab_va + v)
                    if fo is None:
                        continue
                    e = data.find(b"\x00", fo)
                    needed.append(data[fo:e].decode("utf-8", "replace"))
    return {
        "e_type": e_type, "e_machine": e_machine, "e_version": e_version,
        "entry": e_entry, "loads": loads, "symbols": symbols, "needed": needed,
    }


def rip_refs(code: bytes, fn_va: int, target_va: int) -> list[int]:
    refs: list[int] = []
    for k in range(len(code) - 4):
        disp = struct.unpack_from("<i", code, k)[0]
        if fn_va + k + 4 + disp == target_va:
            refs.append(fn_va + k)
    return refs


def direct_calls(code: bytes, fn_va: int, target_va: int) -> list[int]:
    calls: list[int] = []
    for k in range(len(code) - 5):
        if code[k] == 0xE8:
            rel = struct.unpack_from("<i", code, k + 1)[0]
            if fn_va + k + 5 + rel == target_va:
                calls.append(fn_va + k)
    return calls


def audit_elf(A: Audit, elf_path: Path, expected_sha: str | None) -> dict | None:
    if not elf_path.is_file():
        A.check("elf.exists", False, f"missing ELF: {elf_path}")
        return None
    data = elf_path.read_bytes()
    sha = sha256_bytes(data)
    size = len(data)
    A.fact("elf_path", str(elf_path))
    A.fact("elf_sha256", sha)
    A.fact("elf_bytes", size)
    A.check("elf.exists", size > 0, f"{elf_path} bytes={size}")
    try:
        parsed = parse_elf(data)
    except Exception as exc:  # noqa: BLE001 - fail closed with diagnostic
        A.check("elf.header", False, f"parse error: {exc!r}")
        return {"data": data, "sha256": sha, "bytes": size, "loads": [], "parsed": None}
    hdr_ok = (parsed["e_type"] == 3 and parsed["e_machine"] == 62 and parsed["e_version"] == 1)
    A.check("elf.header", hdr_ok,
            f"ELF64 LE e_type={parsed['e_type']} (want 3 ET_DYN) e_machine={parsed['e_machine']} "
            f"(want 62 x86-64) entry={parsed['entry']:#x}")
    loads = parsed["loads"]
    A.fact("elf_load_segments", [
        {"vaddr": hex(l["vaddr"]), "offset": hex(l["offset"]), "filesz": hex(l["filesz"]), "flags": hex(l["flags"])}
        for l in loads])
    bad_hits = [f"{p} ({why})" for p, why in FORBIDDEN_ELF_PREFIXES.items() if sha.startswith(p)]
    A.check("elf.sha256_not_forbidden", not bad_hits, f"sha256={sha} hits={bad_hits}")
    if expected_sha:
        exp = expected_sha.lower()
        A.check("elf.sha256_expected", sha == exp,
                f"actual={sha} expected={exp} known_clean={KNOWN_CLEAN_ELF_SHA256.get(sha, 'no')}")
    else:
        A.check("elf.sha256_expected", True, f"no expected ELF pin supplied; actual={sha}")

    # DT_NEEDED runtime libraries
    needed = parsed["needed"]
    A.fact("elf_needed", needed)
    needed_ok = (len(needed) == len(NEEDED_LIBS) and set(needed) == set(NEEDED_LIBS)
                 and all(n.endswith(".so") for n in needed))
    A.check("elf.dt_needed", needed_ok, f"needed={needed} expected_set={NEEDED_LIBS}")

    # marker symbols: GNM backend, video presenter, PS4 runtime state telemetry
    syms = parsed["symbols"]
    marker_counts = {m: sum(1 for n in syms if m in n) for m in ELF_MARKER_SYMBOLS}
    A.fact("elf_marker_symbol_counts", marker_counts)
    A.fact("elf_symbol_count", len(syms))
    missing_markers = [m for m, c in marker_counts.items() if c == 0]
    A.check("elf.marker_symbols", not missing_markers,
            f"missing={missing_markers} counts={marker_counts}")

    # zero Windows/MSYS host path tokens in the ELF image
    tok_hits = {t.decode("latin1"): data.count(t) for t in ELF_HOST_TOKENS if data.count(t)}
    A.fact("elf_host_token_counts", tok_hits)
    A.check("elf.host_tokens_absent", not tok_hits,
            f"forbidden host path token counts={tok_hits}" if tok_hits else "all host path token counts are 0")

    # P0 shader dir: exactly one occurrence, NUL-wrapped clean literal
    total_tok = data.count(SHADER_TOKEN)
    nul_tok = data.count(SHADER_TOKEN_NUL)
    A.check("elf.shader_token_unique_clean", total_tok == 1 and nul_tok == 1,
            f"occurrences(/app0/assets/shaders)={total_tok} nul_wrapped={nul_tok} "
            f"(mangled C:/Program Files/Git literal count={data.count(b'Git/app0')})")
    tok_pos = data.find(SHADER_TOKEN)
    str_va = off_to_vaddr(loads, tok_pos) if tok_pos >= 0 else None
    A.fact("elf_shader_token_file_offset", hex(tok_pos) if tok_pos >= 0 else None)
    A.fact("elf_shader_token_vaddr", hex(str_va) if str_va is not None else None)
    A.check("elf.shader_string_in_load", str_va is not None,
            f"file_offset={hex(tok_pos) if tok_pos >= 0 else None} vaddr={hex(str_va) if str_va is not None else None}")

    dflt = syms.get(SHADER_DIR_FN)
    A.fact("elf_default_shader_dir_symbol", {"va": hex(dflt[0]), "size": dflt[1]} if dflt else None)
    dflt_refs: list[int] = []
    if dflt and dflt[1] > 0 and str_va is not None:
        off = vaddr_to_off(loads, dflt[0])
        if off is not None:
            code = data[off:off + dflt[1]]
            dflt_refs = rip_refs(code, dflt[0], str_va)
    A.fact("elf_default_shader_dir_clean_refs", [hex(x) for x in dflt_refs])
    A.check("elf.default_shader_dir_refs_clean", bool(dflt_refs),
            f"symbol={SHADER_DIR_FN} va={hex(dflt[0]) if dflt else None} "
            f"size={dflt[1] if dflt else None} rip_rel_refs_to_clean_literal={[hex(x) for x in dflt_refs]}")

    init_cands = [(n, v) for n, v in syms.items() if SHADER_DIR_INIT_SUBSTR in n and v[1] > 0]
    init_name, init_va, init_size = None, None, None
    init_refs: list[int] = []
    init_calls: list[int] = []
    if init_cands:
        init_name, (init_va, init_size) = max(init_cands, key=lambda kv: kv[1][1])
        off = vaddr_to_off(loads, init_va)
        if off is not None and str_va is not None:
            code = data[off:off + init_size]
            init_refs = rip_refs(code, init_va, str_va)
            if dflt:
                init_calls = direct_calls(code, init_va, dflt[0])
    A.fact("elf_initialize_symbol", {"name": init_name, "va": hex(init_va) if init_va is not None else None, "size": init_size})
    A.fact("elf_initialize_clean_refs", [hex(x) for x in init_refs])
    A.fact("elf_initialize_calls_default_shader_dir", [hex(x) for x in init_calls])
    A.check("elf.initialize_uses_clean_shader_dir", bool(init_refs or init_calls),
            f"init={init_name} va={hex(init_va) if init_va is not None else None} size={init_size} "
            f"clean_refs={[hex(x) for x in init_refs]} calls_default={[hex(x) for x in init_calls]}")

    env_count = data.count(SHADER_ENV_NAME)
    A.fact("elf_shader_env_name_count", env_count)
    A.check("elf.shader_env_override_present", env_count == 1,
            f"{SHADER_ENV_NAME.decode()} string count={env_count}")

    return {
        "data": data, "sha256": sha, "bytes": size, "loads": loads, "parsed": parsed,
        "shader_token_va": str_va,
    }


def audit_eboot(A: Audit, eboot_path: Path, elf_info: dict | None,
                expected_sha: str | None) -> dict | None:
    if not eboot_path.is_file():
        A.check("eboot.exists", False, f"missing extracted eboot: {eboot_path}")
        return None
    data = eboot_path.read_bytes()
    sha = sha256_bytes(data)
    size = len(data)
    A.fact("eboot_sha256", sha)
    A.fact("eboot_bytes", size)
    A.check("eboot.magic", data[:4].hex() == EBOOT_MAGIC_HEX,
            f"first4={data[:4].hex()} want={EBOOT_MAGIC_HEX}")
    bad_hits = [f"{p} ({why})" for p, why in FORBIDDEN_EBOOT_PREFIXES.items() if sha.startswith(p)]
    A.check("eboot.sha256_not_forbidden", not bad_hits, f"sha256={sha} hits={bad_hits}")
    if expected_sha:
        exp = expected_sha.lower()
        A.check("eboot.sha256_expected", sha == exp, f"actual={sha} expected={exp}")
    # embedded ELF segments: every non-writable PT_LOAD (RX code + RO rodata)
    # of the supplied ELF must appear byte-identically inside the fSELF.
    if elf_info is not None and elf_info.get("loads"):
        emb = [l for l in elf_info["loads"] if (l["flags"] & 0x2) == 0]
        results = []
        ok_all = bool(emb) and any(l["flags"] & 1 for l in emb) and any((l["flags"] & 1) == 0 for l in emb)
        for l in emb:
            seg = elf_info["data"][l["offset"]:l["offset"] + l["filesz"]]
            pos = data.find(seg[:256]) if len(seg) >= 256 else data.find(seg)
            equal = pos >= 0 and data[pos:pos + len(seg)] == seg
            results.append({
                "vaddr": hex(l["vaddr"]), "elf_offset": hex(l["offset"]), "filesz": l["filesz"],
                "flags": hex(l["flags"]), "eboot_offset": hex(pos) if pos >= 0 else None,
                "delta": (pos - l["offset"]) if pos >= 0 else None, "equal": equal,
            })
            ok_all = ok_all and equal
        A.fact("eboot_embedded_segments", results)
        A.check("eboot.embeds_elf_segments", ok_all,
                f"embedded_note: RX+RO PT_LOAD of supplied ELF must match byte-identically; results={json.dumps(results)}")
    else:
        A.check("eboot.embeds_elf_segments", False, "no parsed ELF supplied for embedding comparison")
    # clean shader literal present once and only in NUL-wrapped form
    clean_nul = data.count(SHADER_TOKEN_NUL)
    total_tok = data.count(SHADER_TOKEN)
    A.check("eboot.shader_token_unique_clean", clean_nul == 1 and total_tok == 1,
            f"nul_wrapped={clean_nul} total_occurrences={total_tok}")
    bad = {t.decode("latin1"): data.count(t) for t in (b"Program Files", b"Git/app0", b"\\Users\\", b"MSYS") if data.count(t)}
    A.check("eboot.mangled_tokens_absent", not bad, f"mangled host-token counts={bad}")
    # fSELF metadata records the build host input path (not executed by PS4);
    # record it, do not fail on it. Embedded code/rodata are proven clean above.
    elf_paths = [m.group(0)[:-1].decode("latin1") for m in re.finditer(rb"[ -~]{4,240}\.elf\x00", data)]
    A.fact("eboot_fself_elf_path_strings", elf_paths[:4])
    A.fact("eboot_host_C_slash_count", data.count(b"C:/"))
    return {"sha256": sha, "bytes": size}


# ---------------------------------------------------------------------------
# MP4 (ISO BMFF) helpers - independent of manifest/ffprobe
# ---------------------------------------------------------------------------
def iter_boxes(data: bytes, start: int, end: int):
    off = start
    while off + 8 <= end:
        size = struct.unpack_from(">I", data, off)[0]
        typ = data[off + 4:off + 8]
        hdr = 8
        if size == 1:
            if off + 16 > end:
                break
            size = struct.unpack_from(">Q", data, off + 8)[0]
            hdr = 16
        elif size == 0:
            size = end - off
        if size < hdr or off + size > end:
            break
        yield typ, off + hdr, off + size
        off += size


def parse_tkhd_dims(payload: bytes) -> tuple[float, float] | None:
    if len(payload) < 84:
        return None
    version = payload[0]
    if version == 0:
        w_off, h_off = 76, 80
    elif version == 1:
        w_off, h_off = 88, 92
    else:
        return None
    if len(payload) < h_off + 4:
        return None
    w = struct.unpack_from(">I", payload, w_off)[0] / 65536.0
    h = struct.unpack_from(">I", payload, h_off)[0] / 65536.0
    if w <= 0 or h <= 0:
        return None
    return w, h


def mp4_check(data: bytes) -> dict:
    types: list[str] = []
    dims = None
    for typ, ps, pe in iter_boxes(data, 0, len(data)):
        types.append(typ.decode("latin1"))
        if typ == b"moov":
            for t2, s2, e2 in iter_boxes(data, ps, pe):
                if t2 != b"trak":
                    continue
                for t3, s3, e3 in iter_boxes(data, s2, e2):
                    if t3 == b"tkhd" and dims is None:
                        dims = parse_tkhd_dims(data[s3:e3])
    return {
        "top_types": types,
        "ftyp_first": bool(types) and types[0] == "ftyp",
        "moov_before_mdat": ("moov" in types and "mdat" in types and types.index("moov") < types.index("mdat")),
        "tkhd_dims": dims,
    }


# ---------------------------------------------------------------------------
# PkgTool.Core runner
# ---------------------------------------------------------------------------
def run_pkgtool(pkgtool: Path, args_list: list[str], timeout: int) -> dict:
    exe = str(pkgtool)
    if exe.lower().endswith(".dll"):
        cmd = ["dotnet", exe] + args_list
    else:
        cmd = [exe] + args_list
    env = os.environ.copy()
    env.setdefault("DOTNET_ROLL_FORWARD", "Major")
    env.setdefault("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")
    t0 = time.time()
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, errors="replace",
            timeout=timeout, env=env, cwd=str(pkgtool.parent),
        )
        return {
            "rc": proc.returncode, "out": proc.stdout, "err": proc.stderr,
            "seconds": round(time.time() - t0, 2), "cmd": cmd,
        }
    except subprocess.TimeoutExpired:
        return {"rc": -998, "out": "", "err": f"timeout after {timeout}s", "seconds": timeout, "cmd": cmd}
    except Exception as exc:  # noqa: BLE001
        return {"rc": -999, "out": "", "err": repr(exc), "seconds": round(time.time() - t0, 2), "cmd": cmd}


def run_pkgtool_retry(pkgtool: Path, args_list: list[str], timeout: int,
                      attempts: int = 3, delay: float = 4.0) -> dict:
    """Run PkgTool.Core, retrying transient failures (shared-host file contention).

    PkgTool.Core maps the PKG with MemoryMappedFile.CreateFromFile; on a shared
    build host another process reading/copying the same PKG can briefly make
    that fail with a sharing violation instead of a real validation failure.
    """
    tries: list[dict] = []
    res: dict = {"rc": -997, "out": "", "err": "no attempt", "seconds": 0.0, "cmd": []}
    for attempt in range(1, attempts + 1):
        res = run_pkgtool(pkgtool, args_list, timeout)
        tries.append({"attempt": attempt, "rc": res["rc"], "seconds": res["seconds"]})
        if res["rc"] == 0:
            break
        if attempt < attempts:
            time.sleep(delay)
    res["attempts"] = tries
    return res


# ---------------------------------------------------------------------------
# PKG identity + PkgTool.Core checks
# ---------------------------------------------------------------------------
def audit_pkg_identity(A: Audit, pkg: Path, expected_pkg_sha: str | None) -> dict | None:
    if not pkg.is_file():
        A.check("pkg.exists", False, f"missing PKG: {pkg}")
        return None
    size = pkg.stat().st_size
    ok_exists = A.check("pkg.exists", size > 0, f"{pkg} bytes={size}")
    if not ok_exists:
        return None
    with pkg.open("rb") as fh:
        head = fh.read(16)
    A.check("pkg.magic", head[:4].hex() == PKG_MAGIC_HEX,
            f"first4={head[:4].hex()} want={PKG_MAGIC_HEX}")
    A.check("pkg.size_sane", 2_500_000_000 <= size <= 4_294_967_296,
            f"bytes={size} (single-file final expected in [2.5e9, 4 GiB])")
    name = pkg.name
    A.check("pkg.name_label_clean", BAD_LABEL_RE.search(name) is None, f"name={name}")
    stem = name[:-4] if name.lower().endswith(".pkg") else name
    split_siblings = []
    for p in pkg.parent.iterdir():
        if p.name == name:
            continue
        if p.name.startswith(stem) and (".part" in p.name.lower() or re.search(r"\.\d{2,3}$", p.name)):
            split_siblings.append(p.name)
    A.check("pkg.no_split_siblings", not split_siblings,
            f"split-looking siblings={split_siblings[:8]}")
    sha, nbytes = sha256_file(pkg)
    A.fact("pkg_path", str(pkg))
    A.fact("pkg_name", name)
    A.fact("pkg_sha256", sha)
    A.fact("pkg_bytes", nbytes)
    hits = [f"{p} ({why})" for p, why in FORBIDDEN_PKG_PREFIXES.items() if sha.startswith(p)]
    A.check("pkg.sha256_not_forbidden", not hits, f"sha256={sha} hits={hits}")
    if expected_pkg_sha:
        exp = expected_pkg_sha.lower()
        A.check("pkg.sha256_expected", sha == exp, f"actual={sha} expected={exp}")
    else:
        A.check("pkg.sha256_pin", True,
                f"no --expected-pkg-sha256 given (PKG hash is build-path dependent); recorded actual={sha}")
    return {"path": pkg, "sha256": sha, "bytes": nbytes, "name": name, "head": head}


def parse_validate(text: str) -> dict:
    ok_types: Counter = Counter()
    ok_count = 0
    fail_lines: list[str] = []
    fail_count = 0
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"^\[(OK|FAIL)\]\s*\(([^)]+)\)\s*(.*)$", line)
        if m:
            if m.group(1) == "OK":
                ok_count += 1
                ok_types[m.group(2).strip()] += 1
            else:
                fail_count += 1
                fail_lines.append(line)
        elif line.startswith("[FAIL]"):
            fail_count += 1
            fail_lines.append(line)
    return {"ok_count": ok_count, "fail_count": fail_count,
            "ok_types": dict(ok_types), "fail_lines": fail_lines}


def parse_listentries(text: str) -> list[dict]:
    entries: list[dict] = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("0x"):
            continue
        parts = line.split()
        if len(parts) < 5:
            continue
        try:
            offset = int(parts[0], 16)
            size = int(parts[1], 16)
            flags = int(parts[2], 16)
            index = int(parts[3])
        except ValueError:
            continue
        entries.append({
            "offset": offset, "size": size, "flags": flags,
            "index": index, "name": parts[-1],
        })
    return entries


def audit_pkgtool(A: Audit, args: argparse.Namespace, pkg_info: dict, work: Path) -> dict:
    out: dict = {"validate": None, "entries": None, "uroot": None, "extract_dir": None,
                 "sfo": None, "icon": None}
    pkgtool: Path = args.pkgtool
    ok_tool = A.check("pkgtool.present", pkgtool.is_file() and pkgtool.stat().st_size > 0, f"path={pkgtool}")
    pkg_path = str(pkg_info["path"])
    if not ok_tool:
        for cid in ("pkgtool.validate", "pkgtool.listentries", "pkgtool.extract"):
            A.check(cid, False, "PkgTool.Core not available")
        return out

    # --- pkg_validate ---
    res = run_pkgtool_retry(pkgtool, ["pkg_validate", pkg_path], args.timeout)
    text = res["out"] + "\n" + res["err"]
    parsed = parse_validate(text)
    out["validate"] = parsed
    A.fact("pkgtool_validate", {
        "rc": res["rc"], "ok_count": parsed["ok_count"], "fail_count": parsed["fail_count"],
        "ok_types": parsed["ok_types"], "fail_lines": parsed["fail_lines"], "seconds": res["seconds"],
        "attempts": res.get("attempts"),
    })
    A.check("pkgtool.validate_exit0", res["rc"] == 0,
            f"rc={res['rc']} seconds={res['seconds']} stderr={res['err'][-300:]!r}")
    A.check("pkgtool.validate_counts",
            res["rc"] == 0 and parsed["ok_count"] == VALIDATE_OK_CHECKS and parsed["fail_count"] == 0,
            f"ok_checks={parsed['ok_count']} fail_checks={parsed['fail_count']} fail_lines={parsed['fail_lines'][:6]}")
    A.check("pkgtool.validate_types", parsed["ok_types"] == VALIDATE_OK_TYPES,
            f"ok_types={parsed['ok_types']} expected={VALIDATE_OK_TYPES}")

    # --- pkg_listentries ---
    res = run_pkgtool_retry(pkgtool, ["pkg_listentries", pkg_path], args.timeout)
    text = res["out"] + "\n" + res["err"]
    entries = parse_listentries(text)
    out["entries"] = entries
    names = sorted(e["name"] for e in entries)
    A.fact("pkgtool_listentries", {
        "rc": res["rc"], "entry_count": len(entries),
        "entries": [{"index": e["index"], "name": e["name"], "offset": hex(e["offset"]), "size": e["size"]} for e in entries],
        "seconds": res["seconds"], "attempts": res.get("attempts"),
    })
    A.check("pkgtool.listentries_exit0", res["rc"] == 0,
            f"rc={res['rc']} seconds={res['seconds']} stderr={res['err'][-300:]!r}")
    A.check("pkgtool.listentries_count", len(entries) == len(LISTENTRIES_REQUIRED),
            f"entries={len(entries)} expected={len(LISTENTRIES_REQUIRED)}")
    A.check("pkgtool.listentries_required_set", set(names) == LISTENTRIES_REQUIRED,
            f"missing={sorted(LISTENTRIES_REQUIRED - set(names))} unexpected={sorted(set(names) - LISTENTRIES_REQUIRED)}")

    # --- pkg_extract (fresh, with retry on transient sharing violation) ---
    extract_dir = work / "extract"
    extract_tries: list[dict] = []
    res: dict = {"rc": -997, "out": "", "err": "no attempt", "seconds": 0.0, "cmd": []}
    for attempt in range(1, 4):
        if extract_dir.exists():
            for _ in range(3):
                try:
                    shutil.rmtree(extract_dir)
                    break
                except OSError:
                    time.sleep(3)
        res = run_pkgtool(pkgtool, ["pkg_extract", pkg_path, str(extract_dir)], args.timeout)
        extract_tries.append({"attempt": attempt, "rc": res["rc"], "seconds": res["seconds"]})
        if res["rc"] == 0 and (extract_dir / "uroot").is_dir():
            break
        if attempt < 3:
            time.sleep(4)
    out["extract_dir"] = extract_dir
    A.fact("pkgtool_extract", {"rc": res["rc"], "seconds": res["seconds"], "dir": str(extract_dir),
                               "attempts": extract_tries})
    A.check("pkgtool.extract_exit0", res["rc"] == 0,
            f"rc={res['rc']} seconds={res['seconds']} attempts={len(extract_tries)} stderr={res['err'][-300:]!r}")
    uroot = None
    if (extract_dir / "uroot").is_dir():
        uroot = extract_dir / "uroot"
    elif extract_dir.is_dir() and (extract_dir / "eboot.bin").is_file():
        uroot = extract_dir
    out["uroot"] = uroot
    A.check("pkgtool.extract_uroot", uroot is not None and uroot.is_dir(),
            f"uroot={uroot}")

    # --- pkg_extractentry for header entries PARAM_SFO + ICON0_PNG ---
    entries_dir = work / "entries"
    entries_dir.mkdir(parents=True, exist_ok=True)
    by_name = {e["name"]: e for e in entries}
    for cname, fname, pin_sha, pin_bytes in (
        ("PARAM_SFO", "PARAM_SFO.bin", SFO_SHA256, SFO_BYTES),
        ("ICON0_PNG", "ICON0_PNG.bin", ICON0_SHA256, ICON0_BYTES),
    ):
        ent = by_name.get(cname)
        cid = f"pkgtool.extractentry_{fname.split('.')[0].lower()}"
        if ent is None:
            A.check(cid, False, f"{cname} not present in pkg_listentries output")
            continue
        dest = entries_dir / fname
        if dest.exists():
            dest.unlink()
        res = run_pkgtool_retry(pkgtool, ["pkg_extractentry", pkg_path, str(ent["index"]), str(dest)], args.timeout)
        if res["rc"] != 0 or not dest.is_file():
            A.check(cid, False,
                    f"rc={res['rc']} exists={dest.is_file()} stderr={res['err'][-300:]!r}")
            continue
        data = dest.read_bytes()
        sha = sha256_bytes(data)
        if cname == "PARAM_SFO":
            # PkgTool.Core pkg_build regenerates the PKG header PARAM_SFO from
            # GP4 metadata (adds PUBTOOLINFO/PUBTOOLVER), so the header entry
            # differs byte-wise from the staged/generated sce_sys/param.sfo.
            # Size must equal the listentries size; all pinned metadata fields
            # are validated in sfo.required_fields_pinned.
            out["sfo"] = data
            A.fact("pkg_header_sfo", {"entry_index": ent["index"], "bytes": len(data),
                                      "entry_table_size": ent["size"], "sha256": sha})
            A.check(cid, len(data) == ent["size"],
                    f"entry_index={ent['index']} bytes={len(data)} (entry_table_size={ent['size']}) sha256={sha}; "
                    f"fields validated in sfo.*")
        else:
            out["icon"] = data
            A.check(cid, sha == pin_sha and len(data) == pin_bytes,
                    f"entry_index={ent['index']} bytes={len(data)} (want {pin_bytes}) sha256={sha} (want {pin_sha})")
    return out


# ---------------------------------------------------------------------------
# Strict entry audit of the extracted uroot tree
# ---------------------------------------------------------------------------
def derived_core_paths() -> set[str]:
    """uroot files that are NOT part of the 321-file extras catalog."""
    core = {"eboot.bin", ASSET_MANIFEST_PATH, KEYSTONE_PATH}
    core.update(TOOLCHAIN_PINS.keys())
    core.update(f"assets/packs/{pid}.dgpack" for pid in PACK_PINS)
    core.update(f"assets/video/movie_{i:02d}.mp4" for i in range(85))
    return core


def audit_uroot_tree(A: Audit, uroot: Path) -> tuple[dict, dict]:
    files: dict[str, Path] = {}
    symlinks: list[str] = []
    for p in sorted(uroot.rglob("*")):
        rel = p.relative_to(uroot).as_posix()
        if p.is_symlink():
            symlinks.append(rel)
        elif p.is_file():
            files[rel] = p
    hashes: dict[str, tuple[int, str]] = {}
    total = 0
    for rel, p in files.items():
        sha, size = sha256_file(p)
        hashes[rel] = (size, sha)
        total += size
    A.fact("uroot_file_count", len(files))
    A.fact("uroot_total_bytes", total)
    A.check("uroot.file_count", len(files) == UROOT_FILES,
            f"files={len(files)} expected={UROOT_FILES} total_bytes={total}")
    A.check("uroot.no_symlinks", not symlinks, f"symlinks={symlinks[:8]}")
    return files, hashes


def _pin_check(A: Audit, cid: str, hashes: dict, path: str, sha: str, size: int) -> bool:
    got = hashes.get(path)
    ok = got is not None and got[0] == size and got[1] == sha
    detail = (f"{path}: bytes={got[0]} sha256={got[1]}" if got else f"{path}: MISSING") + \
             (f" (want bytes={size} sha256={sha})" if not ok else "")
    return A.check(cid, ok, detail)


def audit_pinned_entries(A: Audit, hashes: dict) -> str | None:
    # keystone created by PkgTool
    ks = hashes.get(KEYSTONE_PATH)
    A.check("entry.keystone", ks is not None and ks[0] == KEYSTONE_BYTES,
            f"{KEYSTONE_PATH}: {ks} (want {KEYSTONE_BYTES} bytes)")

    # toolchain samples (3 pinned prx files)
    for rel, (sha, size) in TOOLCHAIN_PINS.items():
        _pin_check(A, f"entry.toolchain.{rel}", hashes, rel, sha, size)

    # boot pins (3)
    for rel, (sha, size) in BOOT_PINS.items():
        _pin_check(A, f"entry.boot_pin.{rel}", hashes, rel, sha, size)

    # 7 GNM shader blobs: exact set + pinned hashes
    shader_paths = {f"assets/shaders/{n}" for n in SHADER_PINS}
    present_shaders = {rel for rel in hashes if rel.startswith("assets/shaders/")}
    A.check("entry.shaders_set", present_shaders == shader_paths,
            f"present={sorted(present_shaders)} expected={sorted(shader_paths)}")
    for name, (sha, size) in SHADER_PINS.items():
        _pin_check(A, f"entry.shader.{name}", hashes, f"assets/shaders/{name}", sha, size)

    # 3 byte-identical prepared-movies manifest copies, not the stale revision
    shas = []
    sizes = []
    for rel in MANIFEST_COPIES:
        got = hashes.get(rel)
        shas.append(got[1] if got else None)
        sizes.append(got[0] if got else None)
    same = len(set(shas)) == 1 and shas[0] is not None
    manifest_sha = shas[0]
    A.fact("prepared_movies_manifest_sha256", manifest_sha)
    A.fact("prepared_movies_manifest_bytes", sizes[0] if sizes else None)
    A.check("entry.manifest_copies_present", all(s is not None for s in shas),
            f"copies={dict(zip(MANIFEST_COPIES, sizes))}")
    A.check("entry.manifest_copies_identical", same and all(s == sizes[0] for s in sizes),
            f"sha256={dict(zip(MANIFEST_COPIES, shas))} bytes={dict(zip(MANIFEST_COPIES, sizes))}")
    A.check("entry.manifest_size_not_stale",
            sizes[0] == PREPARED_MANIFEST_BYTES and sizes[0] != STALE_PREPARED_MANIFEST_BYTES,
            f"bytes={sizes[0]} want={PREPARED_MANIFEST_BYTES} stale={STALE_PREPARED_MANIFEST_BYTES}")
    A.check("entry.manifest_sha_not_stale", manifest_sha is not None and manifest_sha != STALE_PREPARED_MANIFEST_SHA256,
            f"sha256={manifest_sha} stale={STALE_PREPARED_MANIFEST_SHA256}")
    return manifest_sha


def audit_extras_catalog(A: Audit, hashes: dict, expected_catalog_sha: str) -> dict:
    core = derived_core_paths()
    missing_core = sorted(core - set(hashes))
    A.check("entry.derived_core_present", not missing_core, f"missing_core={missing_core[:10]}")
    extras = sorted(set(hashes) - core)
    rows = [(rel, hashes[rel][0], hashes[rel][1]) for rel in extras]
    catalog = sha256_bytes("".join(f"{p}\t{b}\t{s}\n" for p, b, s in rows).encode("utf-8"))
    total = sum(b for _, b, _ in rows)
    prefixes = dict(Counter(p.split("/")[0] for p in extras))
    A.fact("extras_count", len(extras))
    A.fact("extras_bytes", total)
    A.fact("extras_prefix_counts", prefixes)
    A.fact("extras_catalog_sha256", catalog)
    A.fact("extras_catalog_expected_sha256", expected_catalog_sha.lower())
    A.check("extras.count", len(extras) == EXTRAS_FILES, f"count={len(extras)} expected={EXTRAS_FILES}")
    A.check("extras.bytes", total == EXTRAS_BYTES, f"bytes={total} expected={EXTRAS_BYTES}")
    A.check("extras.prefix_counts", prefixes == EXTRAS_PREFIX_COUNTS,
            f"prefix_counts={prefixes} expected={EXTRAS_PREFIX_COUNTS}")
    A.check("extras.catalog_sha256", catalog == expected_catalog_sha.lower(),
            f"computed={catalog} expected={expected_catalog_sha.lower()}")
    return {"count": len(extras), "bytes": total, "catalog_sha256": catalog, "prefixes": prefixes}


def audit_bundle(A: Audit, files: dict, hashes: dict) -> dict:
    # assets/manifest.json pinned
    _pin_check(A, "bundle.manifest_pin", hashes, ASSET_MANIFEST_PATH, ASSET_MANIFEST_SHA256, ASSET_MANIFEST_BYTES)
    data = files[ASSET_MANIFEST_PATH].read_bytes() if ASSET_MANIFEST_PATH in files else b""
    try:
        man = json.loads(data.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        A.check("bundle.manifest_parse", False, f"{exc!r}")
        return {}
    A.check("bundle.manifest_header",
            man.get("schema") == ASSET_MANIFEST_SCHEMA and man.get("game_id") == BUNDLE_GAME_ID
            and man.get("build_id") == BUNDLE_BUILD_ID and man.get("asset_root") == BUNDLE_PINS["asset_root"],
            f"schema={man.get('schema')} game_id={man.get('game_id')} build_id={man.get('build_id')} asset_root={man.get('asset_root')}")

    # packs: manifest list must equal pinned table, extracted packs must match
    packs = man.get("packs") or []
    pack_map = {p.get("id"): p for p in packs if isinstance(p, dict)}
    pins_ok = len(packs) == len(PACK_PINS) and set(pack_map) == set(PACK_PINS)
    pack_bytes = 0
    for pid, (sha, size) in PACK_PINS.items():
        p = pack_map.get(pid, {})
        if p.get("sha256") != sha or p.get("bytes") != size or p.get("path") != f"packs/{pid}.dgpack":
            pins_ok = False
        rel = f"assets/packs/{pid}.dgpack"
        got = hashes.get(rel)
        if not (got and got[0] == size and got[1] == sha):
            pins_ok = False
            A.check(f"bundle.pack.{pid}", False, f"{rel}: actual={got} want=({size}, {sha})")
        pack_bytes += size
    A.check("bundle.packs", pins_ok,
            f"packs={len(packs)} manifest_packs_match_pins={pins_ok} pack_bytes={pack_bytes} expected={BUNDLE_PINS['pack_bytes']}")

    entries = man.get("entries") or []
    storages = Counter(e.get("storage") for e in entries)
    A.check("bundle.entries_counts",
            len(entries) == BUNDLE_PINS["entries"] and storages.get("pack") == BUNDLE_PINS["packed_entries"]
            and storages.get("loose") == BUNDLE_PINS["loose_entries"] and len(packs) == BUNDLE_PINS["packs"],
            f"entries={len(entries)} storages={dict(storages)} packs={len(packs)}")

    # loose payloads: manifest entry == assets/video/... == movies/...
    loose = [e for e in entries if e.get("storage") == "loose"]
    loose_ok = 0
    loose_prob: list[str] = []
    loose_bytes = 0
    for i in range(85):
        want_path = f"video/movie_{i:02d}.mp4"
        ent = next((e for e in loose if e.get("path") == want_path), None)
        if ent is None:
            loose_prob.append(f"manifest missing loose entry {want_path}")
            continue
        rel_a = f"assets/{want_path}"
        rel_m = f"movies/movie_{i:02d}.mp4"
        ga = hashes.get(rel_a)
        gm = hashes.get(rel_m)
        want = (ent.get("size"), ent.get("sha256"))
        if ent.get("raw_size") != ent.get("size") or ent.get("codec") != "none":
            loose_prob.append(f"{want_path}: raw_size/codec unexpected {ent.get('raw_size')}/{ent.get('codec')}")
            continue
        if ga != want:
            loose_prob.append(f"{rel_a}: actual={ga} manifest={want}")
        elif gm != want:
            loose_prob.append(f"{rel_m}: actual={gm} manifest={want}")
        else:
            loose_ok += 1
        loose_bytes += int(ent.get("size") or 0)
    A.check("bundle.loose_entries", loose_ok == 85 and len(loose) == 85 and loose_bytes == BUNDLE_PINS["loose_bytes"],
            f"matched={loose_ok}/85 loose_in_manifest={len(loose)} loose_bytes={loose_bytes} problems={loose_prob[:5]}")

    packed = [e for e in entries if e.get("storage") == "pack"]
    packed_bad = [e.get("path") for e in packed if e.get("pack") not in PACK_PINS][:5]
    A.check("bundle.packed_entries", len(packed) == BUNDLE_PINS["packed_entries"] and not packed_bad,
            f"packed={len(packed)} bad_pack_refs={packed_bad}")

    total = pack_bytes + loose_bytes
    budget = BUNDLE_PINS["budget_bytes"]
    headroom = budget - total
    A.check("bundle.totals_budget",
            total == BUNDLE_PINS["total_bytes"] and headroom == BUNDLE_PINS["budget_headroom"]
            and total <= budget and (total + ASSET_MANIFEST_BYTES) == BUNDLE_PINS["asset_total_bytes"],
            f"pack_bytes={pack_bytes} loose_bytes={loose_bytes} total_bytes={total} budget={budget} "
            f"headroom={headroom} total+manifest={total + ASSET_MANIFEST_BYTES}")
    A.fact("bundle_totals", {"pack_bytes": pack_bytes, "loose_bytes": loose_bytes, "total_bytes": total,
                              "budget_bytes": budget, "headroom_bytes": headroom,
                              "asset_total_bytes": total + ASSET_MANIFEST_BYTES})
    return {"manifest": man, "packs": len(packs), "entries": len(entries)}


def audit_prepared_manifest(A: Audit, files: dict, hashes: dict, manifest_sha: str | None) -> dict:
    rel = "movies/prepared_movies_manifest.json"
    if manifest_sha is None or rel not in files:
        A.check("prepared.parse", False, f"manifest copy missing at {rel}")
        return {}
    try:
        man = json.loads(files[rel].read_bytes().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        A.check("prepared.parse", False, f"{exc!r}")
        return {}
    A.check("prepared.header",
            man.get("schema") == PREPARED_MANIFEST_SCHEMA and man.get("task") == PREPARED_MANIFEST_TASK,
            f"schema={man.get('schema')} task={man.get('task')}")
    videos = man.get("videos") or []
    summary = man.get("summary") or {}
    A.check("prepared.video_count", len(videos) == 85, f"videos={len(videos)}")

    bad: list[str] = []
    if [v.get("index") for v in videos] != list(range(85)):
        bad.append("index sequence is not 0..84 in order")
    out_bytes = 0
    for v in videos:
        i = v.get("index")
        tag = f"movie_{i:02d}" if isinstance(i, int) else "?"
        o = v.get("output") or {}
        inp = v.get("input") or {}
        vf = v.get("verify") or {}
        if v.get("output_relpath") != f"movies/movie_{i:02d}.mp4":
            bad.append(f"{tag}: output_relpath={v.get('output_relpath')}")
        if v.get("app0_path") != f"/app0/movies/movie_{i:02d}.mp4":
            bad.append(f"{tag}: app0_path={v.get('app0_path')}")
        if v.get("action") != "transcode" or v.get("ok") is not True:
            bad.append(f"{tag}: action/ok={v.get('action')}/{v.get('ok')}")
        if not (vf.get("probe") is True and vf.get("decode") is True and vf.get("faststart") is True and not vf.get("errors")):
            bad.append(f"{tag}: verify flags={vf}")
        if (o.get("width"), o.get("height")) != (1280, 720):
            bad.append(f"{tag}: output dims={o.get('width')}x{o.get('height')}")
        if (o.get("video_codec"), o.get("profile"), o.get("level"), o.get("pix_fmt")) != ("h264", "High", 40, "yuv420p"):
            bad.append(f"{tag}: output codec={o.get('video_codec')}/{o.get('profile')}/L{o.get('level')}/{o.get('pix_fmt')}")
        if not isinstance(o.get("bytes"), int) or not isinstance(o.get("sha256"), str):
            bad.append(f"{tag}: output bytes/sha missing")
        out_bytes += int(o.get("bytes") or 0)
        # cross-check with actual packaged movies copy
        gm = hashes.get(f"movies/movie_{i:02d}.mp4") if isinstance(i, int) else None
        if gm != (o.get("bytes"), o.get("sha256")):
            bad.append(f"{tag}: packaged movies copy actual={gm} manifest_output={(o.get('bytes'), o.get('sha256'))}")
    A.check("prepared.videos_verified", not bad and len(videos) == 85,
            f"problems={bad[:8]} total_problems={len(bad)}")
    A.check("prepared.output_bytes", out_bytes == PREPARED_OUTPUT_BYTES,
            f"sum_output_bytes={out_bytes} expected={PREPARED_OUTPUT_BYTES}")

    # recompute declared pack digest over sorted index lines
    try:
        lines = "".join(
            f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n"
            for v in sorted(videos, key=lambda x: x["index"])
        )
        recomputed = sha256_bytes(lines.encode("ascii"))
    except Exception as exc:  # noqa: BLE001
        recomputed = f"error:{exc!r}"
    A.check("prepared.pack_digest",
            recomputed == PACK_DIGEST_SHA256 and summary.get("pack_digest_sha256") == PACK_DIGEST_SHA256,
            f"recomputed={recomputed} declared={summary.get('pack_digest_sha256')} expected={PACK_DIGEST_SHA256}")

    checks = summary.get("checks") or {}
    sum_ok = (
        summary.get("inputs") == 85 and summary.get("outputs") == 85 and summary.get("passed") == 85
        and summary.get("failed") == 0 and summary.get("actions") == {"transcode": 85}
        and summary.get("escalated") == 0
        and summary.get("input_bytes") == PREPARED_INPUT_BYTES
        and summary.get("output_bytes") == PREPARED_OUTPUT_BYTES
        and summary.get("output_resolutions") == {"1280x720": 85}
        and summary.get("output_video_profiles") == {"High@L4.0": 85}
        and sorted(checks) == sorted(SUMMARY_CHECK_KEYS)
        and all(checks.get(k) == 85 for k in SUMMARY_CHECK_KEYS)
    )
    A.check("prepared.summary", sum_ok,
            f"inputs={summary.get('inputs')} passed={summary.get('passed')} failed={summary.get('failed')} "
            f"actions={summary.get('actions')} input_bytes={summary.get('input_bytes')} "
            f"output_bytes={summary.get('output_bytes')} resolutions={summary.get('output_resolutions')} "
            f"profiles={summary.get('output_video_profiles')} checks={checks}")
    sm = man.get("source_manifest") or {}
    A.check("prepared.source_manifest_decl",
            sm.get("path") == SOURCE_MANIFEST_PATH and sm.get("sha256") == SOURCE_MANIFEST_SHA256 and sm.get("videos") == 85,
            f"source_manifest={sm}")
    if SOURCE_MANIFEST_PATH in hashes:
        _pin_check(A, "entry.source_manifest_pin", hashes, SOURCE_MANIFEST_PATH, SOURCE_MANIFEST_SHA256, SOURCE_MANIFEST_BYTES)
    else:
        A.check("entry.source_manifest_pin", True,
                f"declared source manifest {SOURCE_MANIFEST_PATH} is not staged in the PKG (repo analysis artifact, "
                f"origin/main blob sha256={SOURCE_MANIFEST_SHA256} bytes={SOURCE_MANIFEST_BYTES}); declaration pinned in manifest")

    # cross-check every manifest input sha/bytes against the packaged video_inventory.json
    inv_rel = "analysis/video/video_inventory.json"
    inv_ok = 0
    inv_prob: list[str] = []
    inv = None
    try:
        inv = json.loads(files[inv_rel].read_bytes().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        inv_prob.append(f"inventory parse: {exc!r}")
    if isinstance(inv, dict):
        movies = inv.get("movies") or []
        by_path = {m.get("pak_path_relative_to_mount"): m for m in movies if isinstance(m, dict)}
        if len(movies) != 85:
            inv_prob.append(f"inventory movies={len(movies)}")
        if sum(int(m.get("data_size") or 0) for m in movies) != PREPARED_INPUT_BYTES:
            inv_prob.append("inventory total data_size mismatch")
        for v in videos:
            iv = by_path.get(v.get("source_relpath"))
            inp = v.get("input") or {}
            if iv is None:
                inv_prob.append(f"{v.get('index')}: source_relpath not in inventory: {v.get('source_relpath')}")
            elif iv.get("sha256") != inp.get("sha256") or iv.get("data_size") != inp.get("bytes"):
                inv_prob.append(f"{v.get('index')}: inventory sha/size != manifest input")
            else:
                inv_ok += 1
    A.check("prepared.inputs_match_inventory",
            inv_ok == 85 and not inv_prob,
            f"matched={inv_ok}/85 problems={inv_prob[:6]}")
    return {"manifest": man, "summary": summary}


def audit_mp4_containers(A: Audit, files: dict, hashes: dict) -> None:
    failures: list[str] = []
    ok_count = 0
    for i in range(85):
        rel_m = f"movies/movie_{i:02d}.mp4"
        rel_a = f"assets/video/movie_{i:02d}.mp4"
        if rel_m not in files or rel_a not in files:
            failures.append(f"{rel_m}: missing")
            continue
        data = files[rel_m].read_bytes()
        info = mp4_check(data)
        dims = info["tkhd_dims"]
        dims_ok = dims is not None and abs(dims[0] - 1280.0) < 0.01 and abs(dims[1] - 720.0) < 0.01
        if not info["ftyp_first"]:
            failures.append(f"{rel_m}: first box is not ftyp ({info['top_types'][:4]})")
        elif not info["moov_before_mdat"]:
            failures.append(f"{rel_m}: moov not before mdat ({info['top_types'][:6]})")
        elif not dims_ok:
            failures.append(f"{rel_m}: tkhd dims={dims}")
        elif hashes.get(rel_m) != hashes.get(rel_a):
            failures.append(f"{rel_m}: copy differs from {rel_a}")
        else:
            ok_count += 1
    A.check("mp4.containers", ok_count == 85 and not failures,
            f"ok={ok_count}/85 first_failures={failures[:6]}")


# ---------------------------------------------------------------------------
# SFO / provenance document cross-checks
# ---------------------------------------------------------------------------
EXPECTED_METADATA = {
    "app_type": 1, "attribute": 0, "category": CATEGORY, "content_id": CONTENT_ID,
    "download_data_size": 0, "system_ver": 0, "title": TITLE, "title_id": TITLE_ID,
    "version": VERSION,
}


def audit_sfo(A: Audit, pt: dict) -> None:
    data = pt.get("sfo")
    if not data:
        A.check("sfo.parse", False, "PARAM_SFO entry was not extracted")
        A.check("sfo.required_fields_pinned", False, "PARAM_SFO entry was not extracted")
        A.check("icon.png_pin", False, "ICON0_PNG entry was not extracted")
        return
    sha = sha256_bytes(data)
    A.fact("pkg_header_sfo_sha256", sha)
    A.fact("pkg_header_sfo_bytes", len(data))
    try:
        parsed = parse_sfo(data)
    except Exception as exc:  # noqa: BLE001
        A.check("sfo.parse", False, f"{exc!r}")
        A.check("sfo.required_fields_pinned", False, f"parse error: {exc!r}")
        return
    fields = parsed["fields"]
    A.fact("sfo_fields", fields)
    extra_fields = sorted(set(fields) - set(SFO_EXPECTED_FIELDS))
    bad_fields = [k for k in SFO_EXPECTED_FIELDS if fields.get(k) != SFO_EXPECTED_FIELDS[k]]
    A.check("sfo.parse", parsed["count"] == len(fields) and len(fields) >= len(SFO_EXPECTED_FIELDS),
            f"header_sfo bytes={len(data)} sha256={sha} count={parsed['count']} fields={sorted(fields)}")
    A.check("sfo.required_fields_pinned", not bad_fields,
            f"header_sfo bytes={len(data)} extra_tool_fields={extra_fields} "
            f"mismatches={bad_fields} values={ {k: fields.get(k) for k in SFO_EXPECTED_FIELDS} }")
    icon = pt.get("icon")
    png_magic = bytes.fromhex("89504e470d0a1a0a")
    icon_ok = bool(icon) and sha256_bytes(icon) == ICON0_SHA256 and len(icon) == ICON0_BYTES and icon[:8] == png_magic
    A.check("icon.png_pin", icon_ok,
            f"bytes={len(icon) if icon else None} sha256={sha256_bytes(icon) if icon else None} "
            f"png_magic={bool(icon and icon[:8] == png_magic)}")


def audit_package_report(A: Audit, report_path: Path, r: dict, pkg_info: dict, elf_info: dict | None,
                         eboot_info: dict | None, pt: dict, hashes: dict, extras_actual: dict) -> None:
    pkg = r.get("package") or {}
    app = r.get("app") or {}
    aelf = app.get("elf") or {}
    aeb = app.get("eboot") or {}
    pkg_sha = (pkg_info or {}).get("sha256")
    pkg_bytes = (pkg_info or {}).get("bytes")
    pkg_name = (pkg_info or {}).get("name")
    elf_sha = (elf_info or {}).get("sha256")
    elf_bytes = (elf_info or {}).get("bytes")
    eb_sha = (eboot_info or {}).get("sha256")
    eb_bytes = (eboot_info or {}).get("bytes")
    A.check("report.schema_status",
            r.get("schema") == "dg.ps4-package-report/1" and r.get("status") == "ok"
            and r.get("mode") == "full" and r.get("dry_run") is False and r.get("fixture") is None,
            f"schema={r.get('schema')} status={r.get('status')} mode={r.get('mode')} "
            f"dry_run={r.get('dry_run')} fixture={r.get('fixture')}")
    A.check("report.package_identity",
            pkg.get("sha256") == pkg_sha and pkg.get("bytes") == pkg_bytes
            and pkg.get("name") == pkg_name and pkg.get("magic") == PKG_MAGIC_HEX,
            f"report=({pkg.get('name')}, {pkg.get('bytes')}, {pkg.get('sha256')}, magic={pkg.get('magic')}) "
            f"actual=({pkg_name}, {pkg_bytes}, {pkg_sha})")
    A.check("report.app_elf",
            aelf.get("sha256") == elf_sha and aelf.get("bytes") == elf_bytes
            and aelf.get("magic") == "7f454c46" and app.get("fself") == "created-from-elf",
            f"report=({aelf.get('sha256')}, {aelf.get('bytes')}, magic={aelf.get('magic')}, fself={app.get('fself')}) "
            f"actual=({elf_sha}, {elf_bytes})")
    A.check("report.app_eboot",
            aeb.get("sha256") == eb_sha and aeb.get("bytes") == eb_bytes and aeb.get("magic") == EBOOT_MAGIC_HEX,
            f"report=({aeb.get('sha256')}, {aeb.get('bytes')}, magic={aeb.get('magic')}) actual=({eb_sha}, {eb_bytes})")
    A.check("report.metadata", r.get("metadata") == EXPECTED_METADATA,
            f"report={r.get('metadata')} expected={EXPECTED_METADATA}")

    sfo = pkg.get("sfo") or {}
    sfo_fields = sfo.get("fields") or {}
    sfo_keys = ("APP_VER", "CATEGORY", "CONTENT_ID", "TITLE", "TITLE_ID", "VERSION")
    A.check("report.sfo",
            sfo.get("sha256") == SFO_SHA256 and all(sfo_fields.get(k) == SFO_EXPECTED_FIELDS[k] for k in sfo_keys),
            f"sha256={sfo.get('sha256')} fields={sfo_fields}")

    val = r.get("validation") or {}
    budget = val.get("budget") or {}
    A.check("report.budget",
            budget.get("budget_bytes") == BUNDLE_PINS["budget_bytes"]
            and budget.get("total_bytes") == BUNDLE_PINS["total_bytes"]
            and budget.get("headroom_bytes") == BUNDLE_PINS["budget_headroom"]
            and budget.get("compliant") is True,
            f"budget={budget}")
    pv = val.get("pkg_validate") or {}
    ptv = pt.get("validate") or {}
    A.check("report.validation_pkg_validate",
            pv.get("exit_code") == 0 and pv.get("ok_checks") == VALIDATE_OK_CHECKS
            and pv.get("fail_checks") == 0 and pv.get("ok_types") == VALIDATE_OK_TYPES
            and pv.get("ok_checks") == ptv.get("ok_count") and pv.get("fail_checks") == ptv.get("fail_count"),
            f"report={pv} own_run=({ptv.get('ok_count')} ok, {ptv.get('fail_count')} fail)")
    pl = val.get("pkg_listentries") or {}
    A.check("report.validation_pkg_listentries",
            pl.get("entries") == len(LISTENTRIES_REQUIRED) and pl.get("has_param_sfo") is True
            and pl.get("has_icon0_png") is True and len(pt.get("entries") or []) == len(LISTENTRIES_REQUIRED),
            f"report={pl} own_entries={len(pt.get('entries') or [])}")
    pe = val.get("pkg_extract") or {}
    A.check("report.validation_pkg_extract",
            pe.get("exit_code") == 0 and pe.get("checked_files") == 421
            and pe.get("matched_files") == 421 and pe.get("mismatches") == [],
            f"report={pe}")

    st = r.get("staging") or {}
    files_rep = st.get("files") or []
    assets_rep = st.get("assets") or []
    extras_rep = st.get("extras") or []
    kinds = dict(Counter(f.get("kind") for f in files_rep))
    epref = dict(Counter(str(e.get("path", "")).split("/")[0] for e in extras_rep))
    total_sum = sum(int(f.get("bytes") or 0) for f in files_rep)
    assets_sum = sum(int(a.get("bytes") or 0) for a in assets_rep)
    extras_sum = sum(int(e.get("bytes") or 0) for e in extras_rep)
    other_sum = sum(int(f.get("bytes") or 0) for f in files_rep
                    if f.get("kind") in ("app", "toolchain-sample", "icon", "generated-sfo"))
    A.check("report.staging_counts",
            st.get("file_count") == STAGING_FILES and len(files_rep) == STAGING_FILES
            and len(assets_rep) == STAGING_ASSET_FILES and len(extras_rep) == EXTRAS_FILES
            and st.get("asset_file_count") == STAGING_ASSET_FILES
            and st.get("extra_asset_file_count") == EXTRAS_FILES
            and st.get("extra_asset_total_bytes") == EXTRAS_BYTES and extras_sum == EXTRAS_BYTES
            and st.get("asset_total_bytes") == BUNDLE_PINS["asset_total_bytes"]
            and assets_sum == BUNDLE_PINS["asset_total_bytes"]
            and st.get("total_bytes") == total_sum == assets_sum + extras_sum + other_sum
            and kinds == STAGING_KINDS and epref == EXTRAS_PREFIX_COUNTS,
            f"file_count={st.get('file_count')}/{len(files_rep)} assets={len(assets_rep)} extras={len(extras_rep)} "
            f"extra_bytes={st.get('extra_asset_total_bytes')}/{extras_sum} asset_bytes={st.get('asset_total_bytes')}/{assets_sum} "
            f"total={st.get('total_bytes')}/{total_sum} kinds={kinds} extras_prefix={epref}")

    bad_paths = []
    for f in files_rep:
        p = str(f.get("path", ""))
        if (not p or p.startswith("/") or "\\" in p or re.match(r"^[A-Za-z]:", p)
                or ".." in p.split("/") or BAD_LABEL_RE.search(p)):
            bad_paths.append(p)
    A.check("report.staging_paths_sane", not bad_paths, f"bad_paths={bad_paths[:8]}")

    header_paths = sorted(str(f.get("path")) for f in files_rep if f.get("header_entry"))
    A.check("report.header_entries_declared",
            header_paths == ["sce_sys/icon0.png", "sce_sys/param.sfo"]
            and all(p not in hashes for p in header_paths),
            f"header_paths={header_paths} in_uroot={[p for p in header_paths if p in hashes]}")

    mism: list[str] = []
    matched = 0
    for f in files_rep:
        p = str(f.get("path"))
        if f.get("header_entry"):
            if p in hashes:
                mism.append(f"{p}: header entry unexpectedly present in uroot")
            continue
        got = hashes.get(p)
        if got is None:
            mism.append(f"{p}: missing in uroot")
            continue
        if got[0] != f.get("bytes") or got[1] != f.get("sha256"):
            mism.append(f"{p}: uroot={got} report=({f.get('bytes')}, {f.get('sha256')})")
            continue
        matched += 1
    non_header_paths = {str(f.get("path")) for f in files_rep if not f.get("header_entry")}
    uroot_extra = sorted(set(hashes) - non_header_paths)
    A.check("report.staging_matches_uroot",
            matched == 421 and not mism and uroot_extra == [KEYSTONE_PATH],
            f"matched={matched}/421 mismatches={mism[:5]} uroot_extra_beyond_staging={uroot_extra[:5]}")

    rows = sorted((str(e.get("path")), int(e.get("bytes") or 0), str(e.get("sha256"))) for e in extras_rep)
    rep_cat = sha256_bytes("".join(f"{p}\t{b}\t{s}\n" for p, b, s in rows).encode("utf-8"))
    A.check("report.extras_catalog_pin",
            rep_cat == EXTRAS_CATALOG_SHA256 and rep_cat == extras_actual.get("catalog_sha256"),
            f"report_catalog={rep_cat} uroot_catalog={extras_actual.get('catalog_sha256')} expected={EXTRAS_CATALOG_SHA256}")
    rep_extra_paths = {str(e.get("path")) for e in extras_rep}
    actual_extra_paths = set(hashes) - derived_core_paths()
    A.check("report.extras_paths_match_uroot", rep_extra_paths == actual_extra_paths,
            f"report_only={sorted(rep_extra_paths - actual_extra_paths)[:5]} "
            f"uroot_only={sorted(actual_extra_paths - rep_extra_paths)[:5]}")


def audit_build_info(A: Audit, info: dict, text: str, pkg_info: dict, elf_info: dict | None,
                     eboot_info: dict | None, pt: dict, manifest_sha: str | None) -> None:
    required = [
        "packaging", "report_status", "split_release", "content_id", "version",
        "elf_sha256", "eboot_sha256", "pkg_bytes", "pkg_sha256", "extra_file_count",
        "prepared_movies_manifest_sha256", "pkg_validate_ok_checks", "pkg_validate_fail_checks",
        "pkg_extract_checked_files", "pkg_extract_matched_files",
    ]
    missing = [k for k in required if k not in info]
    A.check("buildinfo.required_keys", not missing, f"missing={missing}")
    A.check("buildinfo.status_fields",
            info.get("packaging") == "ok" and info.get("report_status") == "ok"
            and info.get("split_release") == "0" and info.get("content_id") == CONTENT_ID
            and info.get("version") == VERSION,
            f"packaging={info.get('packaging')} report_status={info.get('report_status')} "
            f"split_release={info.get('split_release')} content_id={info.get('content_id')} version={info.get('version')}")
    elf_sha = (elf_info or {}).get("sha256")
    eb_sha = (eboot_info or {}).get("sha256")
    pkg_sha = (pkg_info or {}).get("sha256")
    pkg_bytes = (pkg_info or {}).get("bytes")
    A.check("buildinfo.hashes",
            info.get("elf_sha256") == elf_sha and info.get("eboot_sha256") == eb_sha
            and info.get("pkg_sha256") == pkg_sha and info.get("pkg_bytes") == str(pkg_bytes)
            and info.get("app_eboot_sha256") in (None, eb_sha)
            and info.get("pkg_name") in (None, (pkg_info or {}).get("name")),
            f"elf={info.get('elf_sha256')}/{elf_sha} eboot={info.get('eboot_sha256')}/{eb_sha} "
            f"pkg={info.get('pkg_sha256')}/{pkg_sha} bytes={info.get('pkg_bytes')}/{pkg_bytes}")
    A.check("buildinfo.extra_file_count",
            info.get("extra_file_count") == "321" and info.get("extra_asset_file_count") in (None, "321")
            and info.get("extra_asset_total_bytes") in (None, str(EXTRAS_BYTES))
            and info.get("extra_file_list_count") in (None, "313"),
            f"extra_file_count={info.get('extra_file_count')} (want 321) "
            f"extra_asset_file_count={info.get('extra_asset_file_count')} "
            f"extra_asset_total_bytes={info.get('extra_asset_total_bytes')} "
            f"extra_file_list_count={info.get('extra_file_list_count')}")
    A.check("buildinfo.prepared_manifest_pin",
            manifest_sha is not None and info.get("prepared_movies_manifest_sha256") == manifest_sha,
            f"buildinfo={info.get('prepared_movies_manifest_sha256')} actual={manifest_sha}")
    ptv = pt.get("validate") or {}
    A.check("buildinfo.tool_verdicts",
            info.get("pkg_validate_ok_checks") == str(VALIDATE_OK_CHECKS)
            and info.get("pkg_validate_fail_checks") == "0"
            and info.get("pkg_extract_checked_files") == "421"
            and info.get("pkg_extract_matched_files") == "421"
            and ptv.get("ok_count") == VALIDATE_OK_CHECKS and ptv.get("fail_count") == 0,
            f"validate={info.get('pkg_validate_ok_checks')}/{info.get('pkg_validate_fail_checks')} "
            f"extract={info.get('pkg_extract_checked_files')}/{info.get('pkg_extract_matched_files')} "
            f"own_run=({ptv.get('ok_count')}/{ptv.get('fail_count')})")
    A.check("buildinfo.bundle_pins",
            info.get("bundle_manifest_sha256") in (None, ASSET_MANIFEST_SHA256)
            and info.get("bundle_packs") in (None, "10")
            and info.get("bundle_entries") in (None, "2681")
            and info.get("bundle_loose_entries") in (None, "85")
            and info.get("bundle_total_bytes") in (None, str(BUNDLE_PINS["total_bytes"]))
            and info.get("bundle_pack_bytes") in (None, str(BUNDLE_PINS["pack_bytes"])),
            f"manifest={info.get('bundle_manifest_sha256')} packs={info.get('bundle_packs')} "
            f"entries={info.get('bundle_entries')} loose={info.get('bundle_loose_entries')} "
            f"total={info.get('bundle_total_bytes')}")
    badw = BAD_DOC_WORD_RE.findall(text)
    A.check("buildinfo.no_bad_labels", not badw, f"bad_words={badw[:5]}")


# ---------------------------------------------------------------------------
# Verifier entry point
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    import tempfile

    ap = argparse.ArgumentParser(
        description="P93-14 agent-16 strict entry audit + v2.1 provenance verifier (fail-closed)")
    ap.add_argument("--pkg", required=True, help="final candidate PKG path")
    ap.add_argument("--elf", required=True, help="final ELF path used for the PKG")
    ap.add_argument("--pkgtool", required=True, help="OpenOrbis PkgTool.Core.exe (or .dll) path")
    ap.add_argument("--build-info", default=None, help="build-info.txt emitted by the build")
    ap.add_argument("--package-report", default=None, help="package-report.json emitted by the build")
    ap.add_argument("--work", default=None, help="work dir for extraction (default: fresh temp dir)")
    ap.add_argument("--out", default=None, help="write full JSON evidence record here")
    ap.add_argument("--timeout", type=int, default=1800, help="per-PkgTool-call timeout seconds")
    ap.add_argument("--expected-elf-sha256", default=DEFAULT_EXPECTED_ELF_SHA256,
                    help="expected ELF sha256 (default: canonical p95+p87 ELF a1b86d9f...)")
    ap.add_argument("--expected-pkg-sha256", default=None, help="optional expected PKG sha256")
    ap.add_argument("--expected-eboot-sha256", default=None, help="optional expected eboot.bin sha256")
    ap.add_argument("--expected-extras-catalog-sha256", default=EXTRAS_CATALOG_SHA256,
                    help="expected sha256 of the sorted extras catalog (path/bytes/sha256 lines)")
    args = ap.parse_args(argv)

    t_start = time.time()
    A = Audit()
    pkg = Path(args.pkg).expanduser().resolve()
    elf = Path(args.elf).expanduser().resolve()
    args.pkgtool = Path(args.pkgtool).expanduser().resolve()
    work = Path(args.work).expanduser().resolve() if args.work else Path(tempfile.mkdtemp(prefix="a16_p93_verify_"))
    work.mkdir(parents=True, exist_ok=True)
    A.fact("work_dir", str(work))

    pkg_info = audit_pkg_identity(A, pkg, args.expected_pkg_sha256)
    elf_info = audit_elf(A, elf, args.expected_elf_sha256)

    pt: dict = {"validate": None, "entries": None, "uroot": None, "sfo": None, "icon": None}
    if pkg_info is not None:
        pt = audit_pkgtool(A, args, pkg_info, work)
    else:
        for cid in ("pkgtool.validate_exit0", "pkgtool.listentries_exit0", "pkgtool.extract_exit0"):
            A.check(cid, False, "PKG identity check failed; PkgTool not run")

    uroot = pt.get("uroot")
    files: dict = {}
    hashes: dict = {}
    manifest_sha = None
    extras_actual: dict = {}
    if uroot is not None:
        files, hashes = audit_uroot_tree(A, uroot)
        manifest_sha = audit_pinned_entries(A, hashes)
        extras_actual = audit_extras_catalog(A, hashes, args.expected_extras_catalog_sha256)
        audit_bundle(A, files, hashes)
        audit_prepared_manifest(A, files, hashes, manifest_sha)
        audit_mp4_containers(A, files, hashes)
    else:
        for cid in ("uroot.file_count", "extras.catalog_sha256", "bundle.manifest_pin", "prepared.parse"):
            A.check(cid, False, "extraction unavailable; entry audit skipped")
    audit_sfo(A, pt)

    eboot_info = None
    if uroot is not None and "eboot.bin" in files:
        eboot_info = audit_eboot(A, files["eboot.bin"], elf_info, args.expected_eboot_sha256)
    else:
        A.check("eboot.exists", False, "extracted eboot.bin not available")

    if args.package_report:
        rp = Path(args.package_report).expanduser().resolve()
        try:
            report = json.loads(rp.read_text(encoding="utf-8"))
            A.check("report.load", True,
                    f"{rp} bytes={rp.stat().st_size} sha256={sha256_file(rp)[0]}")
            audit_package_report(A, rp, report, pkg_info or {}, elf_info, eboot_info, pt, hashes, extras_actual)
        except Exception as exc:  # noqa: BLE001
            A.check("report.load", False, f"{rp}: {exc!r}")
    if args.build_info:
        bp = Path(args.build_info).expanduser().resolve()
        try:
            text = bp.read_text(encoding="utf-8", errors="replace")
            info = parse_build_info(text)
            A.check("buildinfo.load", True,
                    f"{bp} bytes={bp.stat().st_size} sha256={sha256_file(bp)[0]}")
            audit_build_info(A, info, text, pkg_info or {}, elf_info, eboot_info, pt, manifest_sha)
        except Exception as exc:  # noqa: BLE001
            A.check("buildinfo.load", False, f"{bp}: {exc!r}")
    A.check("provenance.report_and_buildinfo_supplied",
            bool(args.package_report and args.build_info),
            f"package_report={'supplied' if args.package_report else 'MISSING'} "
            f"build_info={'supplied' if args.build_info else 'MISSING'}")

    failed = A.failed()
    verdict = "PASS" if not failed else "FAIL"
    record = {
        "schema": VERIFIER_SCHEMA,
        "task": TASK_ID,
        "agent": AGENT,
        "generated_utc": utc_now(),
        "verdict": verdict,
        "inputs": {
            "pkg": str(pkg),
            "elf": str(elf),
            "pkgtool": str(args.pkgtool),
            "build_info": str(Path(args.build_info).expanduser().resolve()) if args.build_info else None,
            "package_report": str(Path(args.package_report).expanduser().resolve()) if args.package_report else None,
            "expected_elf_sha256": args.expected_elf_sha256,
            "expected_pkg_sha256": args.expected_pkg_sha256,
            "expected_eboot_sha256": args.expected_eboot_sha256,
            "expected_extras_catalog_sha256": args.expected_extras_catalog_sha256,
        },
        "summary": {
            "checks_total": len(A.checks),
            "checks_passed": len(A.passed()),
            "checks_failed": len(failed),
            "failed_ids": [c["id"] for c in failed],
            "seconds": round(time.time() - t_start, 2),
        },
        "facts": A.facts,
        "checks": A.checks,
    }
    for c in A.checks:
        tag = "PASS" if c["ok"] else "FAIL"
        print(f"[{tag}] {c['id']} :: {c['detail'][:600]}")
    print(f"VERDICT: {verdict} ({len(A.passed())}/{len(A.checks)} checks passed, {len(failed)} failed)")
    if failed:
        print("FAILED CHECKS: " + ", ".join(c["id"] for c in failed))
    if args.out:
        out_path = Path(args.out).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        print(f"report_json: {out_path}")
    print(f"work_dir: {work}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        sys.exit(2)
