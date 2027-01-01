#!/usr/bin/env python3
"""P02-D (par02, agent-29): verify PS4 PKG ELF/eboot + GNM shader embedding.

Checks a canonical p93 single-file fake-PKG extraction against the declared
build pins from origin/agent-51/p93 @ d8d0a25f (final_delivery.json,
release_metadata/build-info.txt, release_metadata/package-report.json) and
the source shader manifest (origin/agent-2/p95 @ 2c594d42,
reports/evidence/p92/shader-manifest.json, LF sha256 456d857f...; Windows
CRLF serialization sha256 8cfd506e...).

Bytes verified:
  * PKG archive sha256/md5/bytes/magic and extracted uroot file count.
  * eboot.bin (FSElf) pin + structure: entry table, embedded SCE ELF header
    and program headers == oelf header/phdrs, payload entries covering every
    PT_LOAD byte range of the linker ELF, appended oelf metadata tail, and the
    embedded oelf sha256 field.
  * oelf pin and derivation delta from the linker ELF (SCE header/phdr edits,
    4-byte .data.sce_process_param patch, 8 section-header bytes, appended
    SCE metadata).
  * linker ELF pin, shader default path token (/app0/assets/shaders,
    NUL-wrapped, exactly once), and absence of host path tokens.
  * 7 GNM .sb blobs: pins, PSSL/GNM/OrbShdr structure, PS4 CRC32, and every
    metadata field from the pinned shader manifest.
  * shader manifest canonical LF/CRLF digests and entries.
  * prepared_movies_manifest (3 copies) and assets/manifest.json anchors.
  * optional git source pins: 11 GLSL source blob/sha256 pins at 5ad3c14a and
    blob identity at the p95 candidate head.

Exit code 0 when every check passes, 1 otherwise.  A mismatch reports FAIL;
there is no silent skip for supplied inputs (missing --shader-manifest fails
the manifest.provided check).

Usage:
  python tools/parity/agent29/verify_p02d_embedding.py \
      --pkg D:/par02_a29/canonical_c1d9a22a.pkg \
      --uroot D:/par02_a29/extract_c1d9a22a/uroot \
      --elf  C:/dgps4-a29/work/p93_a29/elf/drunken_goddess_5ad3c14a.elf \
      --oelf D:/par02_a29/drunken_goddess_a1b86d9f.oelf \
      --shader-manifest D:/par02_a29/shader_manifest_pin_8cfd506e.json \
      --repo C:/dgps4-a29/repo \
      --json-out reports/evidence/par02/agent29/verify_p02d_canonical.json
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.par02.agent29.p02d-embedding-audit/1"

# ---------------------------------------------------------------------------
# Declared pins (origin/agent-51/p93 @ d8d0a25f, source commit 5ad3c14a)
# ---------------------------------------------------------------------------
PINS = {
    "declared_by": {
        "final_delivery": "origin/agent-51/p93@d8d0a25f:reports/evidence/p93/final_delivery.json",
        "build_info": "origin/agent-51/p93@d8d0a25f:reports/evidence/p93/release_metadata/build-info.txt",
        "package_report": "origin/agent-51/p93@d8d0a25f:reports/evidence/p93/release_metadata/package-report.json",
        "shader_manifest_lf": "5ad3c14a:reports/evidence/p92/shader-manifest.json",
        "source_commit": "5ad3c14af19980e608cbaf7f840f82773c52d967",
        "release_tag": "ps4-fake-pkg-v2.1",
        "candidate_p95_head": "2c594d427ecd8ce812937b0572227aa940326d69",
    },
    "pkg": {
        "name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
        "bytes": 2784952320,
        "sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
        "md5": "2ff15c6578807a96f54cb398f18ca41a",
        "magic": "7f434e54",
    },
    "eboot": {
        "bytes": 6904240,
        "sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
        "magic": "4f153d1d",
    },
    "oelf": {
        "bytes": 8797320,
        "sha256": "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3",
    },
    "elf": {
        "bytes": 8561560,
        "sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    },
    "shader_manifest": {
        "sha256_crlf": "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2",
        "bytes_crlf": 3059,
        "sha256_lf": "456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073",
        "bytes_lf": 2954,
        "lf_git_blob": "aa35beeebebe04d46a52792973b3bd05d1489f1f",
        "schema": 1,
        "target": "base",
        "gnm_target_mode": 1,
    },
    "prepared_movies_manifest": {
        "bytes": 292017,
        "sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
        "paths": [
            "assets/prepared_movies_manifest.json",
            "analysis/video/prepared_movies_manifest.json",
            "movies/prepared_movies_manifest.json",
        ],
    },
    "bundle_manifest": {
        "path": "assets/manifest.json",
        "bytes": 1131680,
        "sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
    },
    "uroot_expected_file_count": 422,
}

# Manifest entries (reports/evidence/p92/shader-manifest.json).
SHADER_PINS = [
    {
        "file": "clear.frag.sb", "size": 240,
        "sha256": "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630",
        "pssl_version": "0.4", "pssl_codesize": 176, "gnm_type": 2, "gnm_target": 1,
        "gcn_code_size": 68, "orbshdr_offset": 184, "num_input_usage_slots": 1,
        "shader_hash": "16e03e8c383d5214", "crc32": "0xeb175efc",
    },
    {
        "file": "dg_2d.frag.sb", "size": 340,
        "sha256": "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192",
        "pssl_version": "0.4", "pssl_codesize": 276, "gnm_type": 2, "gnm_target": 1,
        "gcn_code_size": 164, "orbshdr_offset": 284, "num_input_usage_slots": 1,
        "shader_hash": "8bf38db5495caf35", "crc32": "0x1fd77411",
    },
    {
        "file": "dg_2d.vert.sb", "size": 228,
        "sha256": "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d",
        "pssl_version": "0.4", "pssl_codesize": 164, "gnm_type": 1, "gnm_target": 1,
        "gcn_code_size": 60, "orbshdr_offset": 172, "num_input_usage_slots": 1,
        "shader_hash": "0653987e8a64f2ac", "crc32": "0xe5383e57",
    },
    {
        "file": "dg_scene3d.frag.sb", "size": 384,
        "sha256": "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb",
        "pssl_version": "0.4", "pssl_codesize": 320, "gnm_type": 2, "gnm_target": 1,
        "gcn_code_size": 208, "orbshdr_offset": 328, "num_input_usage_slots": 1,
        "shader_hash": "748066a31dcc64d2", "crc32": "0x169ca031",
    },
    {
        "file": "dg_scene3d.vert.sb", "size": 308,
        "sha256": "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3",
        "pssl_version": "0.4", "pssl_codesize": 244, "gnm_type": 1, "gnm_target": 1,
        "gcn_code_size": 116, "orbshdr_offset": 252, "num_input_usage_slots": 2,
        "shader_hash": "5adff09a4e03aae2", "crc32": "0x6fd7c30e",
    },
    {
        "file": "tri_static.frag.sb", "size": 248,
        "sha256": "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f",
        "pssl_version": "0.4", "pssl_codesize": 184, "gnm_type": 2, "gnm_target": 1,
        "gcn_code_size": 76, "orbshdr_offset": 192, "num_input_usage_slots": 0,
        "shader_hash": "c9073741bde58f9b", "crc32": "0x05ed0bb7",
    },
    {
        "file": "tri_static.vert.sb", "size": 304,
        "sha256": "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c",
        "pssl_version": "0.4", "pssl_codesize": 240, "gnm_type": 1, "gnm_target": 1,
        "gcn_code_size": 152, "orbshdr_offset": 248, "num_input_usage_slots": 0,
        "shader_hash": "5cad813525cc96d8", "crc32": "0x95bb75e0",
    },
]
SHADER_FIELDS = [
    "size", "sha256", "pssl_version", "pssl_codesize", "gnm_type", "gnm_target",
    "gcn_code_size", "orbshdr_offset", "num_input_usage_slots", "shader_hash", "crc32",
]
SHADER_STAGE_BY_NAME = {
    "clear.frag.sb": 2, "dg_2d.frag.sb": 2, "dg_2d.vert.sb": 1,
    "dg_scene3d.frag.sb": 2, "dg_scene3d.vert.sb": 1,
    "tri_static.frag.sb": 2, "tri_static.vert.sb": 1,
}

# Source GLSL pins at 5ad3c14a (blob sha1 + content sha256 + bytes).
GLSL_PINS = [
    {"file": "clear.frag.glsl", "blob": "588174487703d1dec382c50b08dd85869d0c4f14", "bytes": 430, "sha256": "21318695330b5be840d8c48c210bd877220857bd79eacf1664134ef4173c5791"},
    {"file": "dg_2d.frag.glsl", "blob": "dc8803ed2dae49df5b76a48e6b01d4256f620336", "bytes": 615, "sha256": "79e1135d7c657cac4a9824df34bcedaba9a6fcefef1951a0cac2db0cb33d63e4"},
    {"file": "dg_2d.vert.glsl", "blob": "cdaaa032e1eceb0c59284e5068d8ef555ddae058", "bytes": 1092, "sha256": "fe2a40fd20e6a204af387342cf9b294f917e73a26cb11f6cf93e350b620a1c01"},
    {"file": "dg_scene3d.frag.glsl", "blob": "316c4a45c11239f3c5762499cfd4258f9e05c0eb", "bytes": 1496, "sha256": "92c9523e377cfe80bdd9f2fb7ff6ba9f581abf0c98308157e276354bf95c9b8e"},
    {"file": "dg_scene3d.vert.glsl", "blob": "6a29538dd82327db1f8d8782e35b33e6b90d7565", "bytes": 2478, "sha256": "7c6532a6d5a034496b8df61abc2ded567a318a121ead64db935f4f53d4c6b50c"},
    {"file": "tri_static.frag.glsl", "blob": "0bef703fbf76ee3b3e39805d301f3af1aca8e269", "bytes": 262, "sha256": "8f9c2464aa5da4270e5dd228b87f030cd5ba769f49321532a5f316962951d3f0"},
    {"file": "tri_static.vert.glsl", "blob": "c324f5c599e63fff4476b12b25b69601054e8707", "bytes": 712, "sha256": "540a38e574f6a728dd76feab6a5b5d1ff60cebf9c9bd1bdf28505b2e4c1a58bd"},
    {"file": "triangle.frag.glsl", "blob": "384046bcb9087ace0346ec1567f104afa74f26cc", "bytes": 287, "sha256": "f97b7f82b7c6158f948b848548facc1520132d91e9e6f8d4eb4a66739d44971d"},
    {"file": "triangle.vert.glsl", "blob": "b94624121875a1cc8c816641be72abf9710aacc3", "bytes": 462, "sha256": "4d3630cc2d8bae4659f1778901d3fdc920aa02e6497b6fa8d65dac2ff9f98b25"},
    {"file": "ui.frag.glsl", "blob": "3bf30dfc5e06c70b5cd92bcc7e5caaf75184aa0a", "bytes": 380, "sha256": "5e73ba11874be1709c5f03f14b2d5e6fa7060ddd5bf49a59e24af2f8c0166ad5"},
    {"file": "ui.vert.glsl", "blob": "8ceba6f106f9fe90c94b720e1d65593e279932cc", "bytes": 903, "sha256": "5d7aebd79eec0f8818357252d0ffdda0752621fd12569159be1ad5199ed47c91"},
]
GLSL_DIR = "src/render/ps4/shaders"

SHADER_TOKEN = b"/app0/assets/shaders"
FORBIDDEN_ELF_TOKENS = [
    b"C:/Program Files", b"C:\\Program Files", b"Program Files/Git",
    b"C:/", b"C:\\", b"dgps4-a", b"dgps4-cache",
]

# GNM constants (matching scripts/ps4/opengnm/validate_sb.py).
GNM_SHADER_FILE_HEADER_ID = 0x72646853  # "Shdr"
GNM_SHADER_BINARY_INFO_MAGIC = b"OrbShdr"
PSSL_HEADER_SIZE = 0x24
GNM_FILE_HEADER_SIZE = 0x10
GNM_BINARY_INFO_SIZE = 0x1C
GNM_TARGET_BASE = 1

CRC32_TABLE = []
for _index in range(256):
    _crc = _index
    for _bit in range(8):
        _crc = (_crc >> 1) ^ (0xEDB88320 if (_crc & 1) else 0)
    CRC32_TABLE.append(_crc)


def ps4_crc32(data: bytes, start_crc: int = 0xFFFFFFFF) -> int:
    crc = start_crc
    for byte in data:
        index = (byte ^ crc) & 0xFF
        if index < 0xE0:
            index = index + ((((index - index // 7) >> 1) + index // 7) >> 2) * -6
        else:
            index = 0
        crc = CRC32_TABLE[index] ^ (crc >> 8)
    return (~crc) & 0xFFFFFFFF


class Audit:
    def __init__(self):
        self.checks = []

    def add(self, cid, title, ok, expected=None, actual=None, detail=""):
        self.checks.append({
            "id": cid,
            "title": title,
            "ok": bool(ok),
            "expected": expected,
            "actual": actual,
            "detail": detail,
        })
        return bool(ok)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob_sha1(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def hash_file_sha256_md5(path: Path):
    h_sha = hashlib.sha256()
    h_md5 = hashlib.md5()
    total = 0
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h_sha.update(chunk)
            h_md5.update(chunk)
            total += len(chunk)
    return total, h_sha.hexdigest(), h_md5.hexdigest()


def parse_elf64(data: bytes, label: str):
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError(f"{label}: bad ELF magic")
    if data[4] != 2 or data[5] != 1:
        raise ValueError(f"{label}: not ELF64 little-endian")
    e_type, e_machine, e_version = struct.unpack_from("<HHI", data, 0x10)
    e_entry, e_phoff, e_shoff = struct.unpack_from("<QQQ", data, 0x18)
    e_flags, e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx = \
        struct.unpack_from("<IHHHHHH", data, 0x30)
    phdrs = []
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        if off + 56 > len(data):
            raise ValueError(f"{label}: truncated program header {i}")
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = \
            struct.unpack_from("<IIQQQQQQ", data, off)
        phdrs.append({
            "index": i, "p_type": p_type, "p_flags": p_flags,
            "p_offset": p_offset, "p_vaddr": p_vaddr, "p_filesz": p_filesz,
            "p_memsz": p_memsz, "p_align": p_align,
        })
    return {
        "e_ident_osabi": data[7],
        "e_type": e_type, "e_machine": e_machine, "e_version": e_version,
        "e_entry": e_entry, "e_phoff": e_phoff, "e_shoff": e_shoff,
        "e_ehsize": e_ehsize, "e_phentsize": e_phentsize, "e_phnum": e_phnum,
        "e_shentsize": e_shentsize, "e_shnum": e_shnum, "e_shstrndx": e_shstrndx,
        "phdrs": phdrs,
    }


def parse_fself(eboot: bytes):
    if len(eboot) < 0x120 or eboot[:4] != bytes.fromhex(PINS["eboot"]["magic"]):
        raise ValueError("bad FSElf magic/length")
    file_size_field = struct.unpack_from("<Q", eboot, 0x10)[0]
    entry_count = struct.unpack_from("<H", eboot, 0x18)[0]
    entries = []
    for i in range(entry_count):
        off = 0x20 + i * 0x20
        raw0, offset, size1, size2 = struct.unpack_from("<QQQQ", eboot, off)
        entries.append({
            "index": i, "raw0": f"0x{raw0:016x}", "offset": offset,
            "size": size1, "size2": size2,
        })
    return {
        "file_size_field": file_size_field,
        "entry_count": entry_count,
        "entries": entries,
        "oelf_sha_field": eboot[0x380:0x3a0].hex(),
        "embedded_ehdr": eboot[0x120:0x160],
        "embedded_phdrs": eboot[0x160:0x358],
    }


def parse_shader_bytes(name: str, data: bytes, expected_type: int, expected_target: int):
    size = len(data)
    if size < PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE + GNM_BINARY_INFO_SIZE:
        raise ValueError(f"{name}: too small ({size} bytes)")
    vermajor, verminor = data[0], data[1]
    pssl_codesize = struct.unpack_from("<I", data, 16)[0]
    if verminor != 4:
        raise ValueError(f"{name}: PSSL version minor {verminor} != 4")
    if data[13] != 1:
        raise ValueError(f"{name}: PSSL code type {data[13]} != 1 (ISA)")
    gnm_off = PSSL_HEADER_SIZE
    magic = struct.unpack_from("<I", data, gnm_off)[0]
    if magic != GNM_SHADER_FILE_HEADER_ID:
        raise ValueError(f"{name}: GNM magic 0x{magic:08x} != 0x{GNM_SHADER_FILE_HEADER_ID:08x}")
    gnm_type = data[gnm_off + 8]
    if gnm_type != expected_type:
        raise ValueError(f"{name}: GNM stage {gnm_type} != expected {expected_type}")
    target = data[gnm_off + 11]
    if target != expected_target:
        raise ValueError(f"{name}: GNM target {target} != expected {expected_target}")
    orbshdr_off = data.find(GNM_SHADER_BINARY_INFO_MAGIC)
    if orbshdr_off < 0:
        raise ValueError(f"{name}: 'OrbShdr' not found")
    if orbshdr_off < PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE:
        raise ValueError(f"{name}: 'OrbShdr' overlaps shader headers")
    if orbshdr_off + GNM_BINARY_INFO_SIZE > size:
        raise ValueError(f"{name}: truncated GnmShaderBinaryInfo")
    length_field = struct.unpack_from("<I", data, orbshdr_off + 8)[0]
    gcn_code_size = (length_field >> 8) & 0xFFFFFF
    chunk_off = data[orbshdr_off + 12]
    num_slots = data[orbshdr_off + 13]
    hash0, hash1, stored_crc = struct.unpack_from("<III", data, orbshdr_off + 16)
    if hash0 == 0 and hash1 == 0:
        raise ValueError(f"{name}: shader hash is zero")
    if gcn_code_size == 0:
        raise ValueError(f"{name}: GCN code size is zero")
    if gcn_code_size > orbshdr_off - (PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE):
        raise ValueError(f"{name}: GCN code size does not fit before OrbShdr")
    if num_slots > 0:
        if chunk_off == 0:
            raise ValueError(f"{name}: slots={num_slots} but chunk offset is 0")
        slot_off = orbshdr_off - chunk_off * 4
        if slot_off < PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE:
            raise ValueError(f"{name}: input usage slots precede shader headers")
    code_start = orbshdr_off - gcn_code_size
    pad_len = (-gcn_code_size) & 0x7
    crc_region = data[code_start:orbshdr_off] + bytes(pad_len) + data[orbshdr_off:orbshdr_off + 24]
    computed_crc = ps4_crc32(crc_region)
    if computed_crc != stored_crc:
        raise ValueError(
            f"{name}: PS4 CRC32 mismatch (stored 0x{stored_crc:08x}, computed 0x{computed_crc:08x})"
        )
    return {
        "size": size,
        "sha256": sha256_bytes(data),
        "pssl_version": f"{vermajor}.{verminor}",
        "pssl_codesize": pssl_codesize,
        "gnm_type": gnm_type,
        "gnm_target": target,
        "gcn_code_size": gcn_code_size,
        "orbshdr_offset": orbshdr_off,
        "num_input_usage_slots": num_slots,
        "shader_hash": f"{hash1:08x}{hash0:08x}",
        "crc32": f"0x{stored_crc:08x}",
    }


def verify(args) -> dict:
    audit = Audit()
    pins = PINS
    pkg_path = Path(args.pkg)
    uroot = Path(args.uroot)
    elf_path = Path(args.elf)
    oelf_path = Path(args.oelf)

    # ---- PKG archive ----
    if not pkg_path.is_file():
        audit.add("pkg.exists", "PKG exists", False, expected=str(pkg_path), actual="missing")
        pkg_bytes, pkg_sha, pkg_md5 = 0, "", ""
    else:
        pkg_bytes, pkg_sha, pkg_md5 = hash_file_sha256_md5(pkg_path)
        audit.add("pkg.exists", "PKG exists", True, actual=str(pkg_path))
    with pkg_path.open("rb") as fh:
        pkg_magic = fh.read(4).hex()
    audit.add("pkg.bytes", "PKG byte size", pkg_bytes == pins["pkg"]["bytes"],
              pins["pkg"]["bytes"], pkg_bytes)
    audit.add("pkg.sha256", "PKG sha256", pkg_sha == pins["pkg"]["sha256"],
              pins["pkg"]["sha256"], pkg_sha)
    audit.add("pkg.md5", "PKG md5", pkg_md5 == pins["pkg"]["md5"],
              pins["pkg"]["md5"], pkg_md5)
    audit.add("pkg.magic", "PKG magic", pkg_magic == pins["pkg"]["magic"],
              pins["pkg"]["magic"], pkg_magic)

    # ---- Extracted uroot ----
    uroot_files = sorted(
        p.relative_to(uroot).as_posix() for p in uroot.rglob("*") if p.is_file()
    ) if uroot.is_dir() else []
    audit.add("uroot.file_count", "Extracted uroot file count",
              len(uroot_files) == pins["uroot_expected_file_count"],
              pins["uroot_expected_file_count"], len(uroot_files))

    def read_uroot(rel):
        p = uroot / rel
        return p.read_bytes() if p.is_file() else None

    # ---- eboot.bin ----
    eboot = read_uroot("eboot.bin")
    if eboot is None:
        audit.add("eboot.present", "eboot.bin extracted", False, actual="missing")
        eboot = b""
    else:
        audit.add("eboot.present", "eboot.bin extracted", True, actual="eboot.bin")
    eboot_sha = sha256_bytes(eboot) if eboot else ""
    audit.add("eboot.bytes", "eboot.bin byte size", len(eboot) == pins["eboot"]["bytes"],
              pins["eboot"]["bytes"], len(eboot))
    audit.add("eboot.sha256", "eboot.bin sha256", eboot_sha == pins["eboot"]["sha256"],
              pins["eboot"]["sha256"], eboot_sha)
    audit.add("eboot.magic", "eboot.bin FSElf magic", eboot[:4].hex() == pins["eboot"]["magic"],
              pins["eboot"]["magic"], eboot[:4].hex())

    # ---- linker ELF input ----
    elf = elf_path.read_bytes() if elf_path.is_file() else b""
    elf_sha = sha256_bytes(elf) if elf else ""
    audit.add("elf.present", "linker ELF artifact present", bool(elf),
              str(elf_path), str(elf_path) if elf else "missing")
    audit.add("elf.bytes", "linker ELF byte size", len(elf) == pins["elf"]["bytes"],
              pins["elf"]["bytes"], len(elf))
    audit.add("elf.sha256", "linker ELF sha256", elf_sha == pins["elf"]["sha256"],
              pins["elf"]["sha256"], elf_sha)
    elf_info = None
    try:
        elf_info = parse_elf64(elf, "elf")
        audit.add(
            "elf.header",
            "ELF header (ELF64 LE x86-64 ET_DYN, 9 phdrs)",
            elf_info["e_machine"] == 62 and elf_info["e_type"] == 3 and elf_info["e_phnum"] == 9,
            {"e_machine": 62, "e_type": 3, "e_phnum": 9},
            {k: elf_info[k] for k in ("e_ident_osabi", "e_type", "e_machine", "e_entry", "e_phnum")},
        )
    except ValueError as exc:
        audit.add("elf.header", "ELF header parse", False, detail=str(exc))
    if elf:
        token_count = elf.count(SHADER_TOKEN)
        hits = []
        start = 0
        while True:
            i = elf.find(SHADER_TOKEN, start)
            if i < 0:
                break
            before = elf[i - 1] if i > 0 else None
            after = elf[i + len(SHADER_TOKEN)] if i + len(SHADER_TOKEN) < len(elf) else None
            hits.append({"offset": i, "before": before, "after": after})
            start = i + 1
        nul_wrapped = bool(hits) and all(h["before"] == 0 and h["after"] == 0 for h in hits)
        audit.add(
            "elf.shader_default_token",
            "ELF shader default token /app0/assets/shaders is unique and NUL-wrapped",
            token_count == 1 and nul_wrapped,
            {"count": 1, "nul_wrapped": True},
            {"count": token_count, "nul_wrapped": nul_wrapped, "hits": hits},
        )
        forbidden_counts = {t.decode("latin1"): elf.count(t) for t in FORBIDDEN_ELF_TOKENS}
        audit.add(
            "elf.host_tokens",
            "ELF has zero forbidden host path tokens",
            all(v == 0 for v in forbidden_counts.values()),
            {t.decode("latin1"): 0 for t in FORBIDDEN_ELF_TOKENS},
            forbidden_counts,
        )
    else:
        audit.add("elf.shader_default_token", "ELF shader default token", False, actual="ELF missing")
        audit.add("elf.host_tokens", "ELF host path token scan", False, actual="ELF missing")

    # ---- oelf ----
    oelf = oelf_path.read_bytes() if oelf_path.is_file() else b""
    oelf_sha = sha256_bytes(oelf) if oelf else ""
    audit.add("oelf.present", "oelf artifact present", bool(oelf),
              str(oelf_path), str(oelf_path) if oelf else "missing")
    audit.add("oelf.bytes", "oelf byte size", len(oelf) == pins["oelf"]["bytes"],
              pins["oelf"]["bytes"], len(oelf))
    audit.add("oelf.sha256", "oelf sha256", oelf_sha == pins["oelf"]["sha256"],
              pins["oelf"]["sha256"], oelf_sha)
    oelf_info = None
    try:
        oelf_info = parse_elf64(oelf, "oelf")
        audit.add(
            "oelf.sce_header",
            "oelf has SCE Orbis ELF identity (OSABI=9, e_type=0xfe10, 9 phdrs)",
            oelf_info["e_ident_osabi"] == 9 and oelf_info["e_type"] == 0xFE10
            and oelf_info["e_phnum"] == 9,
            {"osabi": 9, "e_type": "0xfe10", "phnum": 9},
            {"osabi": oelf_info["e_ident_osabi"], "e_type": hex(oelf_info["e_type"]),
             "phnum": oelf_info["e_phnum"]},
        )
    except ValueError as exc:
        audit.add("oelf.sce_header", "oelf SCE header", False, detail=str(exc))

    # ---- FSElf <-> oelf/ELF embedding ----
    # Fixed layout of create-fself output for this ELF (verified structurally).
    fself = None
    try:
        fself = parse_fself(eboot)
    except ValueError as exc:
        audit.add("eboot.fself_parse", "FSElf header parse", False, detail=str(exc))
    if fself is not None:
        audit.add(
            "eboot.fself_file_size",
            "FSElf header file_size field equals actual eboot size",
            fself["file_size_field"] == len(eboot),
            len(eboot), fself["file_size_field"],
        )
        entries = fself["entries"]
        audit.add(
            "eboot.fself_entry_count",
            "FSElf has 8 segment entries",
            fself["entry_count"] == 8,
            8, fself["entry_count"],
        )
        audit.add(
            "eboot.fself_entries_contiguous",
            "FSElf entries lie in-bounds, contiguous from 0x7a0, covering file except zero 8-byte pad",
            len(entries) == 8 and entries[0]["offset"] == 0x7A0 and all(
                e["size"] == e["size2"] and e["offset"] + e["size"] <= len(eboot)
                for e in entries
            ) and all(
                entries[i]["offset"] + entries[i]["size"] == entries[i + 1]["offset"]
                for i in range(5)
            ) and entries[6]["offset"] == entries[5]["offset"] + entries[5]["size"] + 8
            and entries[7]["offset"] == entries[6]["offset"] + entries[6]["size"]
            and entries[7]["offset"] + entries[7]["size"] == len(eboot),
            {"first_offset": "0x7a0", "entry_count": 8},
            [{k: (hex(v) if isinstance(v, int) and k in ("offset", "size") else v)
              for k, v in e.items()} for e in entries],
        )
        zero_entries = [0, 2, 4, 6]
        zeros_ok = all(
            eboot[entries[i]["offset"]:entries[i]["offset"] + entries[i]["size"]] ==
            bytes(entries[i]["size"]) for i in zero_entries
        )
        pad_zero = eboot[entries[5]["offset"] + entries[5]["size"]:entries[6]["offset"]] == bytes(8)
        audit.add(
            "eboot.fself_zero_blocks",
            "FSElf entries 0/2/4/6 and 8-byte pad are all-zero blocks",
            zeros_ok and pad_zero,
            True, {"zero_entries": zeros_ok, "pad8_zero": pad_zero},
        )
        # Embedded SCE ELF header + phdrs == oelf header/phdrs.
        e0, e1, e2, e3, e4, e5, e6, e7 = entries
        p1 = eboot[e1["offset"]:e1["offset"] + e1["size"]]
        p3 = eboot[e3["offset"]:e3["offset"] + e3["size"]]
        p5 = eboot[e5["offset"]:e5["offset"] + e5["size"]]
        p7 = eboot[e7["offset"]:e7["offset"] + e7["size"]]
        audit.add(
            "eboot.fself_ehdr_phdrs_match_oelf",
            "FSElf embedded ELF header + 9 program headers byte-equal oelf[0:0x238]",
            bool(oelf) and fself["embedded_ehdr"] == oelf[:64]
            and fself["embedded_phdrs"] == oelf[64:0x238],
            True,
            {"ehdr_equal": fself["embedded_ehdr"] == oelf[:64],
             "phdrs_equal": fself["embedded_phdrs"] == oelf[64:0x238]},
        )
        if elf_info is not None and elf:
            diff_pos = [i for i in range(64) if fself["embedded_ehdr"][i] != elf[i]]
            audit.add(
                "eboot.fself_ehdr_sce_transform",
                "Embedded ELF header equals linker ELF header except OSABI 0->9 and e_type 3->0xfe10",
                diff_pos == [7, 0x10, 0x11]
                and fself["embedded_ehdr"][7] == 9
                and fself["embedded_ehdr"][0x10] == 0x10
                and fself["embedded_ehdr"][0x11] == 0xFE,
                {"diff_positions": [7, 0x10, 0x11], "osabi": 9, "e_type": "0xfe10"},
                {"diff_positions": diff_pos,
                 "values": [[fself["embedded_ehdr"][i], elf[i]] for i in diff_pos]},
            )
        else:
            audit.add("eboot.fself_ehdr_sce_transform", "Embedded ELF header SCE transform",
                      False, detail="ELF unavailable")
        # Payload entries vs oelf / ELF.
        audit.add(
            "eboot.entry1_matches_elf_text",
            "FSElf entry1 (0x634000 B @ 0x3940) == ELF[0x4000:0x638000] == oelf slice",
            bool(elf) and bool(oelf) and len(elf) >= 0x638000 and len(oelf) >= 0x638000
            and p1 == elf[0x4000:0x638000] and p1 == oelf[0x4000:0x638000],
            "ELF[0x4000:0x638000]", {"sha256": sha256_bytes(p1), "bytes": len(p1)},
        )
        audit.add(
            "eboot.entry3_matches_elf_relro",
            "FSElf entry3 (0x24000 B @ 0x637a60) == ELF[0x638000:0x65c000] == oelf slice",
            bool(elf) and bool(oelf) and len(elf) >= 0x65c000 and len(oelf) >= 0x65c000
            and p3 == elf[0x638000:0x65c000] and p3 == oelf[0x638000:0x65c000],
            "ELF[0x638000:0x65c000]", {"sha256": sha256_bytes(p3), "bytes": len(p3)},
        )
        patch_expected = oelf[0x65c000:0x65c458] if len(oelf) >= 0x65c458 else b""
        audit.add(
            "eboot.entry5_matches_oelf_process_param",
            "FSElf entry5 (0x458 B @ 0x65ba80) == oelf[0x65c000:0x65c458]",
            bool(patch_expected) and p5 == patch_expected,
            "oelf[0x65c000:0x65c458]", {"sha256": sha256_bytes(p5), "bytes": len(p5)},
        )
        if elf and len(elf) >= 0x65c458:
            slice_diff = [i for i in range(0x458) if p5[i] != elf[0x65c000 + i]]
            elf_patch_expected = (
                p5 == oelf[0x65c000:0x65c458]
                and slice_diff == [0x10, 0x11, 0x12, 0x13]
                and p5[0x10:0x14] == bytes.fromhex("51000001")
                and elf[0x65c010:0x65c014] == bytes.fromhex("01815004")
            )
        else:
            slice_diff, elf_patch_expected = [], False
        audit.add(
            "eboot.entry5_vs_elf_delta",
            "FSElf entry5 differs from ELF slice only in the 4-byte .data.sce_process_param patch",
            elf_patch_expected,
            {"diff_offsets_in_slice": ["0x10", "0x11", "0x12", "0x13"]},
            {"diff_offsets_in_slice": [hex(x) for x in slice_diff]},
        )
        tail_expected = oelf[0x82A398:] if len(oelf) >= 0x82A398 else b""
        audit.add(
            "eboot.entry7_matches_oelf_tail",
            "FSElf entry7 (0x398f0 B @ 0x65c0c0) == oelf appended SCE metadata [0x82a398:]",
            bool(tail_expected) and len(tail_expected) == 0x398F0 and p7 == tail_expected,
            {"offset": "0x82a398", "bytes": 0x398F0},
            {"bytes": len(tail_expected), "sha256": sha256_bytes(p7)},
        )
        audit.add(
            "eboot.oelf_sha_field",
            "FSElf header field @0x380 equals oelf sha256 pin",
            fself["oelf_sha_field"] == pins["oelf"]["sha256"] == oelf_sha != "",
            pins["oelf"]["sha256"], fself["oelf_sha_field"],
        )
        # PT_LOAD coverage: every loadable file byte of ELF must be represented by
        # entries 1/3/5 (with only the 4-byte SCE patch).
        if elf_info is not None and elf:
            loads = [p for p in elf_info["phdrs"] if p["p_type"] == 1 and p["p_filesz"] > 0]
            maps = [
                (0x4000, 0x634000, e1["offset"]),
                (0x638000, 0x24000, e3["offset"]),
                (0x65C000, 0x458, e5["offset"]),
            ]
            def get_embedded(elf_off):
                for base, length, eb_off in maps:
                    if base <= elf_off < base + length:
                        return eboot[eb_off + (elf_off - base)]
                return None
            uncovered = 0
            mismatches = []
            for p in loads:
                for off in range(p["p_offset"], p["p_offset"] + p["p_filesz"]):
                    b = get_embedded(off)
                    if b is None:
                        uncovered += 1
                    elif b != elf[off]:
                        mismatches.append(off)
            audit.add(
                "eboot.pt_load_coverage",
                "All ELF PT_LOAD file bytes are embedded; only 4 patched bytes differ (expanded to oelf)",
                len(loads) == 4 and uncovered == 0
                and mismatches == [0x65C010, 0x65C011, 0x65C012, 0x65C013],
                {"pt_load_segments": 4, "uncovered_bytes": 0,
                 "differing_offsets": ["0x65c010", "0x65c011", "0x65c012", "0x65c013"]},
                {"pt_load_segments": len(loads), "uncovered_bytes": uncovered,
                 "differing_offsets": [hex(x) for x in mismatches[:16]],
                 "differing_count": len(mismatches)},
            )
        else:
            audit.add("eboot.pt_load_coverage", "PT_LOAD coverage", False, detail="ELF unavailable")

    # ---- oelf derivation delta from linker ELF ----
    if elf and oelf and elf_info is not None and oelf_info is not None:
        suffix_len = len(oelf) - len(elf)
        expected_suffix = 0x398F0
        if suffix_len == expected_suffix:
            diff_positions = [i for i in range(len(elf)) if oelf[i] != elf[i]]
            shdr_start = elf_info["e_shoff"]
            shdr_end = shdr_start + elf_info["e_shnum"] * elf_info["e_shentsize"]
            header_phdr = [i for i in diff_positions if i < 0x238]
            process_param = [i for i in diff_positions if 0x65C010 <= i < 0x65C014]
            shdr = [i for i in diff_positions if shdr_start <= i < shdr_end]
            other = [i for i in diff_positions
                     if i not in set(header_phdr) | set(process_param) | set(shdr)]
            ok = (
                len(header_phdr) == 110 and len(process_param) == 4 and len(shdr) == 8
                and not other and len(oelf[0x82A398:]) == expected_suffix
            )
            audit.add(
                "oelf.derivation_delta",
                "oelf == ELF with 110 SCE header/phdr edits + 4-byte process-param patch "
                "+ 8 section-header bytes + 0x398f0 B appended SCE metadata",
                ok,
                {"header_phdr_diffs": 110, "process_param_diffs": 4, "shdr_diffs": 8,
                 "other_diffs": 0, "appended_bytes": expected_suffix},
                {"total_prefix_diffs": len(diff_positions), "header_phdr_diffs": len(header_phdr),
                 "process_param_diffs": len(process_param), "shdr_diffs": len(shdr),
                 "other_diffs": len(other), "suffix_bytes": suffix_len},
            )
        else:
            audit.add(
                "oelf.derivation_delta",
                "oelf == ELF + 0x398f0 appended SCE metadata",
                False, {"suffix_bytes": expected_suffix}, {"suffix_bytes": suffix_len},
            )
    else:
        audit.add("oelf.derivation_delta", "oelf derivation delta", False,
                  detail="ELF or oelf unavailable")

    # ---- shader manifest (input file) ----
    manifest_raw = None
    manifest_entries = {}
    if args.shader_manifest:
        mp = Path(args.shader_manifest)
        audit.add("manifest.present", "Shader manifest file present", mp.is_file(),
                  str(mp), str(mp) if mp.is_file() else "missing")
        if mp.is_file():
            manifest_raw = mp.read_bytes()
            lf = manifest_raw.replace(b"\r\n", b"\n")
            crlf = lf.replace(b"\n", b"\r\n")
            digests = {
                "raw_bytes": len(manifest_raw),
                "raw_sha256": sha256_bytes(manifest_raw),
                "lf_bytes": len(lf),
                "lf_sha256": sha256_bytes(lf),
                "lf_git_blob": git_blob_sha1(lf),
                "crlf_bytes": len(crlf),
                "crlf_sha256": sha256_bytes(crlf),
            }
            mpin = pins["shader_manifest"]
            audit.add(
                "manifest.digests",
                "Shader manifest LF/CRLF canonical digests match declared pins (8cfd506e / 456d857f)",
                digests["crlf_sha256"] == mpin["sha256_crlf"]
                and digests["crlf_bytes"] == mpin["bytes_crlf"]
                and digests["lf_sha256"] == mpin["sha256_lf"]
                and digests["lf_bytes"] == mpin["bytes_lf"]
                and digests["lf_git_blob"] == mpin["lf_git_blob"],
                {"sha256_crlf": mpin["sha256_crlf"], "bytes_crlf": mpin["bytes_crlf"],
                 "sha256_lf": mpin["sha256_lf"], "bytes_lf": mpin["bytes_lf"],
                 "lf_git_blob": mpin["lf_git_blob"]},
                digests,
            )
            try:
                manifest_obj = json.loads(manifest_raw.decode("utf-8"))
                top_ok = (
                    manifest_obj.get("schema") == mpin["schema"]
                    and manifest_obj.get("target") == mpin["target"]
                    and manifest_obj.get("gnm_target_mode") == mpin["gnm_target_mode"]
                )
                for entry in manifest_obj.get("shaders", []):
                    manifest_entries[entry.get("file")] = entry
                expected_names = [s["file"] for s in SHADER_PINS]
                manifest_ok = top_ok and sorted(manifest_entries) == sorted(expected_names)
                field_mismatches = {}
                for sp in SHADER_PINS:
                    got = manifest_entries.get(sp["file"], {})
                    bad = {k: {"expected": sp[k], "actual": got.get(k)}
                           for k in SHADER_FIELDS + ["file"] if got.get(k) != sp[k]}
                    if bad:
                        field_mismatches[sp["file"]] = bad
                audit.add(
                    "manifest.entries",
                    "Shader manifest entries exactly match declared per-shader pins",
                    manifest_ok and not field_mismatches,
                    {"shader_count": 7, "schema": 1, "target": "base", "gnm_target_mode": 1},
                    {"shader_count": len(manifest_entries), "top_ok": top_ok,
                     "field_mismatches": field_mismatches},
                )
            except (ValueError, UnicodeDecodeError) as exc:
                audit.add("manifest.entries", "Shader manifest JSON parse", False, detail=str(exc))
    else:
        audit.add("manifest.present", "Shader manifest supplied", False,
                  "--shader-manifest PATH", "not supplied")

    # ---- 7 shader blobs in extracted uroot ----
    shader_dir = Path(args.shader_dir) if args.shader_dir else (uroot / "assets" / "shaders")
    dir_files = sorted(p.name for p in shader_dir.iterdir() if p.is_file()) \
        if shader_dir.is_dir() else []
    expected_names = sorted(s["file"] for s in SHADER_PINS)
    audit.add(
        "shaders.file_set",
        "Extracted assets/shaders contains exactly the 7 pinned .sb files",
        dir_files == expected_names,
        expected_names, dir_files,
    )
    for sp in SHADER_PINS:
        name = sp["file"]
        p = shader_dir / name
        if not p.is_file():
            audit.add(f"shader.{name}", f"{name} pin + GNM/CRC validation", False,
                      {"sha256": sp["sha256"], "size": sp["size"]}, "missing")
            continue
        data = p.read_bytes()
        actual = {"size": len(data), "sha256": sha256_bytes(data)}
        struct_error = None
        try:
            meta = parse_shader_bytes(name, data, SHADER_STAGE_BY_NAME[name], GNM_TARGET_BASE)
            actual.update(meta)
            mismatches = {}
            for k in SHADER_FIELDS:
                if meta.get(k) != sp[k]:
                    mismatches[k] = {"expected": sp[k], "actual": meta.get(k)}
        except ValueError as exc:
            struct_error = str(exc)
            mismatches = {"structure": struct_error}
        manifest_bad = {}
        if manifest_entries:
            got = manifest_entries.get(name, {})
            for k in SHADER_FIELDS + ["file"]:
                if got.get(k) != sp[k]:
                    manifest_bad[k] = {"expected": sp[k], "actual": got.get(k)}
        ok = (
            actual["size"] == sp["size"] and actual["sha256"] == sp["sha256"]
            and not mismatches and not manifest_bad
        )
        audit.add(
            f"shader.{name}",
            f"{name} size/sha256 + PSSL/GNM/OrbShdr/CRC + manifest metadata",
            ok,
            {"size": sp["size"], "sha256": sp["sha256"], "gnm_type": sp["gnm_type"],
             "gnm_target": sp["gnm_target"], "crc32": sp["crc32"],
             "manifest_entry": {k: sp[k] for k in SHADER_FIELDS}},
            {"actual": actual, "field_mismatches": mismatches,
             "manifest_mismatches": manifest_bad},
        )

    # ---- bundle / prepared movies anchors ----
    pmm_pin = pins["prepared_movies_manifest"]
    pmm_results = {}
    for rel in pmm_pin["paths"]:
        b = read_uroot(rel)
        pmm_results[rel] = None if b is None else {
            "bytes": len(b), "sha256": sha256_bytes(b),
            "ok": len(b) == pmm_pin["bytes"] and sha256_bytes(b) == pmm_pin["sha256"],
        }
    audit.add(
        "bundle.prepared_movies_manifest",
        "3 copies of prepared_movies_manifest.json match 370f53cf pin",
        all(v is not None and v["ok"] for v in pmm_results.values()),
        {"bytes": pmm_pin["bytes"], "sha256": pmm_pin["sha256"],
         "copies": pmm_pin["paths"]},
        pmm_results,
    )
    bm_pin = pins["bundle_manifest"]
    bm = read_uroot(bm_pin["path"])
    bm_actual = None if bm is None else {"bytes": len(bm), "sha256": sha256_bytes(bm)}
    audit.add(
        "bundle.manifest_json",
        "assets/manifest.json matches e74af7a2 bundle manifest pin",
        bm is not None and bm_actual["bytes"] == bm_pin["bytes"]
        and bm_actual["sha256"] == bm_pin["sha256"],
        {"bytes": bm_pin["bytes"], "sha256": bm_pin["sha256"]}, bm_actual,
    )

    # ---- optional git source pins ----
    source_block = None
    if args.repo:
        repo = Path(args.repo)
        src_commit = pins["declared_by"]["source_commit"]

        def git(*cmd):
            return subprocess.run(["git", "-C", str(repo), *cmd],
                                  capture_output=True, text=True)

        resolved = git("rev-parse", "--verify", f"{src_commit}^{{commit}}")
        src_commit_ok = resolved.returncode == 0 and resolved.stdout.strip() == src_commit
        audit.add(
            "source.commit_resolves",
            "Declared source commit 5ad3c14a resolves to pinned full sha",
            src_commit_ok, src_commit,
            resolved.stdout.strip() if resolved.returncode == 0 else resolved.stderr.strip(),
        )
        glsl_results = {}
        glsl_all_ok = True
        for gp in GLSL_PINS:
            r = subprocess.run(
                ["git", "-C", str(repo), "show", f"{src_commit}:{GLSL_DIR}/{gp['file']}"],
                capture_output=True)
            if r.returncode != 0:
                glsl_results[gp["file"]] = {"ok": False,
                                            "error": r.stderr.decode("latin1").strip()}
                glsl_all_ok = False
                continue
            data = r.stdout
            ok = (len(data) == gp["bytes"] and sha256_bytes(data) == gp["sha256"]
                  and git_blob_sha1(data) == gp["blob"])
            glsl_results[gp["file"]] = {
                "ok": ok, "bytes": len(data), "sha256": sha256_bytes(data),
                "blob": git_blob_sha1(data),
            }
            glsl_all_ok = glsl_all_ok and ok
        audit.add(
            "source.glsl_pins",
            "All 11 GLSL sources at 5ad3c14a match pinned blob/sha256/bytes",
            glsl_all_ok, {"files": len(GLSL_PINS), "dir": GLSL_DIR}, glsl_results,
        )
        # Manifest LF blob at source commit.
        rm = subprocess.run(
            ["git", "-C", str(repo), "show", f"{src_commit}:reports/evidence/p92/shader-manifest.json"],
            capture_output=True)
        mdata = rm.stdout if rm.returncode == 0 else b""
        audit.add(
            "source.manifest_blob",
            "shader-manifest.json LF at 5ad3c14a matches pinned blob/sha256/bytes",
            rm.returncode == 0 and len(mdata) == pins["shader_manifest"]["bytes_lf"]
            and sha256_bytes(mdata) == pins["shader_manifest"]["sha256_lf"]
            and git_blob_sha1(mdata) == pins["shader_manifest"]["lf_git_blob"],
            {"bytes": pins["shader_manifest"]["bytes_lf"],
             "sha256": pins["shader_manifest"]["sha256_lf"],
             "blob": pins["shader_manifest"]["lf_git_blob"]},
            {"bytes": len(mdata), "sha256": sha256_bytes(mdata),
             "blob": git_blob_sha1(mdata) if mdata else None},
        )
        # Candidate p95 head: same 11 GLSL blobs (shaders still current).
        cand_ref = args.candidate_ref
        rc = git("rev-parse", "--verify", f"{cand_ref}^{{commit}}")
        cand_head = rc.stdout.strip() if rc.returncode == 0 else None
        cand_blobs = {}
        cand_ok = rc.returncode == 0
        if cand_ok:
            for gp in GLSL_PINS:
                rb = subprocess.run(
                    ["git", "-C", str(repo), "show", f"{cand_head}:{GLSL_DIR}/{gp['file']}"],
                    capture_output=True)
                data = rb.stdout if rb.returncode == 0 else b""
                ok = rb.returncode == 0 and git_blob_sha1(data) == gp["blob"]
                cand_blobs[gp["file"]] = {"ok": ok, "blob": git_blob_sha1(data) if data else None}
                cand_ok = cand_ok and ok
        audit.add(
            "source.candidate_shader_blobs_current",
            f"{cand_ref} head has byte-identical GLSL blobs to 5ad3c14a",
            cand_ok,
            {"candidate_ref": cand_ref, "expected_head": pins["declared_by"]["candidate_p95_head"],
             "files": len(GLSL_PINS)},
            {"resolved_head": cand_head, "files": cand_blobs if cand_blobs else None},
        )
        source_block = {
            "source_commit": src_commit,
            "glsl_pins": glsl_results,
            "candidate_ref": cand_ref,
            "candidate_head": cand_head,
            "candidate_glsl_blobs": cand_blobs,
        }

    passed = sum(1 for c in audit.checks if c["ok"])
    failed = len(audit.checks) - passed
    result = {
        "schema": SCHEMA,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tool": "tools/parity/agent29/verify_p02d_embedding.py",
        "verdict": "PASS" if failed == 0 else "FAIL",
        "summary": {"total": len(audit.checks), "passed": passed, "failed": failed},
        "failed_checks": [c["id"] for c in audit.checks if not c["ok"]],
        "inputs": {
            "pkg": str(pkg_path), "pkg_bytes": pkg_bytes, "pkg_sha256": pkg_sha,
            "uroot": str(uroot),
            "elf": str(elf_path), "elf_bytes": len(elf), "elf_sha256": elf_sha,
            "oelf": str(oelf_path), "oelf_bytes": len(oelf), "oelf_sha256": oelf_sha,
            "shader_manifest": str(args.shader_manifest) if args.shader_manifest else None,
            "shader_dir": str(shader_dir),
        },
        "declared_pins": pins,
        "source_pins": source_block,
        "checks": audit.checks,
    }
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pkg", required=True, help="Path to extracted-source PKG")
    parser.add_argument("--uroot", required=True, help="PkgTool pkg_extract uroot directory")
    parser.add_argument("--elf", required=True, help="Declared linker ELF build artifact")
    parser.add_argument("--oelf", required=True, help="Declared oelf build artifact")
    parser.add_argument("--shader-manifest", default=None,
                        help="Pinned shader-manifest.json (LF or CRLF serialization)")
    parser.add_argument("--shader-dir", default=None,
                        help="Override shader directory (default <uroot>/assets/shaders)")
    parser.add_argument("--repo", default=None, help="Git repo for optional source-pin checks")
    parser.add_argument("--candidate-ref", default="origin/agent-2/p95",
                        help="Candidate head ref for GLSL blob identity check")
    parser.add_argument("--json-out", default=None, help="Write full evidence JSON here")
    args = parser.parse_args(argv)
    result = verify(args)
    text = json.dumps(result, indent=2, sort_keys=False) + "\n"
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    s = result["summary"]
    print(f"P02-D embedding audit: {result['verdict']} "
          f"({s['passed']}/{s['total']} checks passed, {s['failed']} failed)")
    if result["failed_checks"]:
        for c in result["checks"]:
            if not c["ok"]:
                print(f"  FAIL {c['id']}: {c['detail'] or c['actual']}")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
