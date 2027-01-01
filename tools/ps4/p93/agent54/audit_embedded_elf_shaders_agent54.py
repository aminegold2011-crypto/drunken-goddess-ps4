#!/usr/bin/env python3
"""P93-19 (agent-54) independent embedded ELF / GNM shader consistency audit.

Fail-closed audit for a Drunken Goddess Reflux PS4 v2.1 single-file PKG (or an
extracted / staged ``uroot`` tree) covering:

* PKG container: 7f434e54 magic, single file, PkgTool.Core ``pkg_validate``
  28 OK / 0 FAIL, ``pkg_listentries`` 14 entries with PARAM_SFO + ICON0_PNG,
  ``pkg_extract`` file count, label bytes from ``param.sfo`` + ``icon0.png``
  (no TEST/INCOMPLETE/NOT-RELEASE labels).
* Embedded ``eboot.bin`` fSELF: magic 4f153d1d, header/entry bounds, GNM
  shader-dir token scan (exactly one NUL-wrapped ``/app0/assets/shaders``,
  zero MSYS-mangled ``C:/Program Files/Git/...`` tokens), embedded input path
  string, the ONLY Windows drive path in the SELF must be that ``-in`` path.
* Embedded ELF identity (proved from the SELF, not just build metadata):
  - SELF data-entry blobs are matched byte-for-byte against the candidate ELF
    (RX image blob == ELF[phdr0.offset : +0x61c000], RW blob ==
    ELF[0x620000 : +0x20000], covering all PT_LOAD bytes except the small
    create-fself-patched tail), and SELF embedded e_entry == ELF e_entry.
  - The SELF's embedded ``-in=...elf`` path is read back and, when a
    ``create-fself`` tool is supplied, the shipped eboot is reproduced
    byte-identically from the candidate ELF (with the original ``-in`` path)
    and the resulting oelf is recorded.
* ELF hygiene: ELF64/ET_EXEC/EM_X86_64, sha256 declared/allowlisted, not a
  forbidden identity (be81fbd2 / d6942f9a / 796913c1 / 931aa31a / ...), zero
  Windows host paths, exactly one standalone ``/app0/assets/shaders``, and
  machine-code-level proof that ``default_ps4_shader_dir()`` references the
  clean token (RIP-relative load) and not a host-mangled token.
* 7 GNM .sb shaders at ``assets/shaders``: exact set, per-file pins, on-board
  PSSL/GNM header + PS4 CRC32 validation, and a deterministic regeneration of
  ``shader-manifest.json`` (3,059 B, sha256 8cfd506e...).
* 3 runtime boot inputs (pins f65d1295 / f393fbe3 / a706f8b9), 3 byte-identical
  uniform720 ``prepared_movies_manifest.json`` copies (semantic invariants +
  canonical sha 370f53cf / known regenerated variants, never stale 1df0c144),
  321 extras accounting, 423 staged / 421+keystone extracted files, and
  build-info / package-report cross-checks when supplied.

Exit codes: 0 = PASS (no failed error-severity check), 1 = FAIL, 2 = usage.

Stdlib only (no third-party Python packages).  PkgTool.Core / create-fself are
external OpenOrbis v0.5.4 tools supplied via --pkgtool / --create-fself.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "dgps4.p93.agent54.embedded-elf-shader-audit.v1"
AGENT = "agent-54"
TASK = "p93"

# --- pinned identities --------------------------------------------------------

PKG_MAGIC = bytes.fromhex("7f434e54")
FSELF_MAGIC = bytes.fromhex("4f153d1d")
ELF_MAGIC = b"\x7fELF"

# Bad / stale ELF identities: never allowed to ship.
FORBIDDEN_ELF_PREFIXES = {
    "be81fbd2": "p92 final ELF with MSYS-mangled shader dir C:/Program Files/Git/app0/assets/shaders",
    "d6942f9a": "interim TEST-ONLY ELF (also MSYS-mangled shader dir)",
    "796913c1": "v2.0 p21 GNM-ON ELF",
    "931aa31a": "rejected auto-flow ELF",
    "277b75e1": "pre-fix input-driven ELF rejected by owner verifier",
}
FORBIDDEN_EBOOT_PREFIXES = {
    "b4efa12f": "v2.0 eboot",
    "7922a2a2": "interim TEST-ONLY eboot",
    "d79edd0e": "rejected auto-flow eboot",
    "ccda518a": "a50 eboot built from bad be81fbd2",
    "2f68c5f5": "a13c eboot built from bad be81fbd2",
    "c1780dc1": "a14 eboot built from bad be81fbd2",
}
FORBIDDEN_PKG_PREFIXES = {
    "9fa31ab5": "v2.0 PKG",
    "6c411665": "interim TEST-ONLY PKG",
    "625189d9": "pre-fix 318-extra candidate PKG",
    "50899a05": "v2.1 8-extra split draft PKG",
    "e68992e0": "v2.1 auto-flow draft PKG",
    "79f913b4": "a50 PKG embedding bad be81fbd2",
    "2f3fd939": "a14 PKG embedding bad be81fbd2",
    "14681c9e": "a13c PKG embedding bad be81fbd2",
    "9619874f": "a14 PKG#2 embedding bad be81fbd2",
}
# Fixed shader-dir ELF identities known-good at time of writing.  A new
# canonical ELF (e.g. p95-tip rebuild) must be passed explicitly with
# --expect-elf-sha256 / --allow-elf-sha256 and still passes the byte/machine-code
# shader-dir checks below.
KNOWN_GOOD_ELFS = {
    "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7": (
        8561560,
        "A1B86D9F canonical p95+p87 clean-shader-dir ELF (repo 5ad3c14a; "
        "independently rebuilt byte-identical by agent-45/agent-29)",
    ),
}
# F5F288ED (early fixed ELF from ef7b95f4 source + p28) is shader-clean but
# superseded by the canonical p95+p87 tree; pass --allow-elf-sha256
# f5f288ed... explicitly only when auditing that historical fixed candidate.
SUPERSEDED_CLEAN_ELFS = {
    "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208": 8424520,
}

EXPECTED_EXTRAS = 321
EXPECTED_STAGE_FILES = 423
EXPECTED_UROOT_FILES = 422  # 421 required + PkgTool-added sce_sys/keystone
EXTRAS_PREFIX_COUNTS = {"analysis": 184, "movies": 86, "data": 43, "assets": 8}
EXPECTED_ASSET_FILES = 96
EXPECTED_ASSETS_TOTAL_FILES = 104  # 96 base assets + 8 extras

# 7 GNM .sb shaders (pins from the validated 8cfd506e shader-manifest.json).
SHADER_NAMES = (
    "clear.frag.sb",
    "dg_2d.frag.sb",
    "dg_2d.vert.sb",
    "dg_scene3d.frag.sb",
    "dg_scene3d.vert.sb",
    "tri_static.frag.sb",
    "tri_static.vert.sb",
)
SHADER_FILES = {
    "clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    "tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}
SHADER_MANIFEST_SHA256 = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
SHADER_MANIFEST_BYTES = 3059

# Runtime boot inputs missing from the crashed interim 6c411665 package.
BOOT_FILES = (
    ("analysis/gameplay/blueprint_probe.json", 119926,
     "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"),
    ("analysis/gameplay/extracted/event_scripts/title.json", 8457,
     "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"),
    ("analysis/video/video_inventory.json", 491557,
     "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
)

MOVIE_MANIFEST_COPIES = (
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
)
CANONICAL_MOVIE_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
# Byte hash of a uniform720 manifest is run-volatile (generated_utc / tools
# hashes), so the canonical committed pin plus the recorded a30 regeneration
# are accepted by default; any other hash must be declared explicitly with
# --expect-movie-manifest-sha256 and still passes every semantic invariant.
KNOWN_VALID_MOVIE_MANIFEST_SHAS = {
    CANONICAL_MOVIE_MANIFEST_SHA: "canonical committed uniform720 manifest (agent-12)",
    "1251bc9d2c718f0ff4e4684568d8d506799031661c1c7e9576852391f98925e9": "valid uniform720 regeneration (a30 run)",
}
STALE_MOVIE_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
MOVIE_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
MOVIE_SOURCE_MANIFEST_PREFIX = "5a3c8e2b"
MOVIE_OUTPUT_BYTES = 118386369
MOVIE_COUNT = 85

PARAM_SFO_STAGED_BYTES = 504
PARAM_SFO_STAGED_SHA = "f8b6ad254decbdbdddb9cf96baa23f2a96b72efa62ca31181c2f80a991a5925a"
# PkgTool embeds an extended 1076-byte PARAM_SFO (adds PUBTOOLINFO/PUBTOOLVER
# and re-bases the key/data tables); its payload fields must equal the staged
# SFO's.
PARAM_SFO_PKG_BYTES = 1076
PARAM_SFO_PKG_SHA = "f2d9feb375ac29d17de815b426f2325c1c28d2ffdd0c861a5259d4a6e703af2a"
ICON0_PNG_BYTES = 38221
ICON0_PNG_SHA = "594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e"
EXPECTED_METADATA = {
    "APP_TYPE": 1,
    "APP_VER": "1.00",
    "CONTENT_ID": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
    "TITLE": "Drunken Goddess Reflux",
    "TITLE_ID": "DGOD00001",
}


# --- small helpers -------------------------------------------------------------

def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def rel_files(root: Path) -> list[str]:
    out = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            full = Path(dirpath) / name
            out.append(full.relative_to(root).as_posix())
    return sorted(out)


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, group: str, name: str, ok: bool, detail="", severity: str = "error") -> bool:
        ok = bool(ok)
        self.items.append({
            "group": group,
            "name": name,
            "ok": ok,
            "severity": severity,
            "detail": str(detail),
        })
        return ok

    def warn(self, group: str, name: str, ok: bool, detail="") -> bool:
        return self.add(group, name, ok, detail, severity="warn")

    def failed(self) -> list[dict]:
        return [c for c in self.items if not c["ok"] and c["severity"] == "error"]

    def passed(self) -> list[dict]:
        return [c for c in self.items if c["ok"]]


# --- token / string scanning ---------------------------------------------------

SHADER_CLEAN_TOKEN = b"/app0/assets/shaders"


def scan_shader_tokens(data: bytes) -> dict:
    """Scan a blob for clean vs host-mangled shader-dir tokens."""
    raw_offsets = []
    clean_offsets = []
    start = 0
    while True:
        i = data.find(SHADER_CLEAN_TOKEN, start)
        if i < 0:
            break
        raw_offsets.append(i)
        end = i + len(SHADER_CLEAN_TOKEN)
        if (i == 0 or data[i - 1] == 0) and (end == len(data) or data[end] == 0):
            clean_offsets.append(i)
        start = i + 1
    host_pf = [m.start() for m in re.finditer(rb"Program Files", data)]
    host_git = [m.start() for m in re.finditer(rb"(?i)git/app0/assets/shaders", data)]
    host_mangled = sorted(set(host_pf) | set(host_git))
    # Windows drive paths are only meaningful inside printable strings; raw
    # code bytes can contain e.g. 46 3a 5c ("F:\\") by chance.
    drive_offsets = []
    for m in re.finditer(rb"[ -~]{4,}", data):
        s = m.group()
        for dm in re.finditer(rb"[A-Za-z]:[\\/]", s):
            drive_offsets.append(m.start() + dm.start())
    return {
        "raw_token_offsets": raw_offsets,
        "clean_token_offsets": clean_offsets,
        "host_program_files_offsets": host_pf,
        "host_git_app0_offsets": host_git,
        "host_mangled_offsets": host_mangled,
        "drive_path_offsets": drive_offsets,
    }


def find_ascii_elf_strings(data: bytes) -> list[dict]:
    out = []
    for m in re.finditer(rb"[ -~]{6,}\.elf", data):
        start = m.start()
        end = m.end()
        if end < len(data) and data[end] != 0:
            continue
        if start > 0 and data[start - 1] != 0:
            # allow printable prefix boundaries only at NUL
            prev = data[start - 1]
            if 32 <= prev < 127:
                continue
        out.append({"offset": start, "end": end, "value": data[start:end].decode("ascii", "replace")})
    return out


# --- ELF parsing / machine-code RIP-relative reference scan --------------------

def parse_elf(data: bytes) -> dict:
    if len(data) < 64 or data[:4] != ELF_MAGIC:
        raise ValueError("not an ELF file")
    ei_class, ei_data, ei_version = data[4], data[5], data[6]
    if ei_class != 2 or ei_data != 1:
        raise ValueError(f"expected ELF64 little-endian; got class={ei_class} data={ei_data}")
    e_type, e_machine = struct.unpack_from("<HH", data, 16)
    e_version = struct.unpack_from("<I", data, 20)[0]
    e_entry = struct.unpack_from("<Q", data, 24)[0]
    e_phoff = struct.unpack_from("<Q", data, 32)[0]
    e_shoff = struct.unpack_from("<Q", data, 40)[0]
    e_flags = struct.unpack_from("<I", data, 48)[0]
    e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx = struct.unpack_from(
        "<6H", data, 52
    )
    phdrs = []
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        if off + 56 > len(data) or e_phentsize < 56:
            raise ValueError("truncated ELF program headers")
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = struct.unpack_from(
            "<2I6Q", data, off
        )
        phdrs.append({
            "index": i, "type": p_type, "flags": p_flags, "offset": p_offset,
            "vaddr": p_vaddr, "paddr": p_paddr, "filesz": p_filesz,
            "memsz": p_memsz, "align": p_align,
        })
    sections = []
    symbols: dict[str, dict] = {}
    if e_shoff and e_shnum and e_shentsize >= 64:
        for i in range(e_shnum):
            off = e_shoff + i * e_shentsize
            if off + 64 > len(data):
                break
            fields = struct.unpack_from("<IIQQQQIIQQ", data, off)
            sections.append({
                "index": i, "name": fields[0], "type": fields[1], "flags": fields[2],
                "addr": fields[3], "offset": fields[4], "size": fields[5],
                "link": fields[6], "info": fields[7], "addralign": fields[8],
                "entsize": fields[9],
            })
        for sec in sections:
            if sec["type"] != 2 or sec["entsize"] < 24:
                continue
            if sec["link"] >= len(sections):
                continue
            strsec = sections[sec["link"]]
            stroff, strsize = strsec["offset"], strsec["size"]
            count = sec["size"] // sec["entsize"]
            for j in range(count):
                so = sec["offset"] + j * sec["entsize"]
                if so + 24 > len(data):
                    break
                st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from(
                    "<IBBHQQ", data, so
                )
                if not st_name or not st_size or st_shndx == 0:
                    continue
                if st_name >= strsize:
                    continue
                end = data.find(b"\0", stroff + st_name)
                if end < 0:
                    continue
                try:
                    name = data[stroff + st_name:end].decode("utf-8")
                except UnicodeDecodeError:
                    continue
                symbols.setdefault(name, {
                    "value": st_value, "size": st_size, "info": st_info, "shndx": st_shndx,
                })
    return {
        "e_type": e_type, "e_machine": e_machine, "e_version": e_version,
        "e_entry": e_entry, "e_phoff": e_phoff, "e_shoff": e_shoff, "e_flags": e_flags,
        "e_ehsize": e_ehsize, "e_phentsize": e_phentsize, "e_phnum": e_phnum,
        "e_shentsize": e_shentsize, "e_shnum": e_shnum, "e_shstrndx": e_shstrndx,
        "phdrs": phdrs, "sections": sections, "symbols": symbols,
    }


def vaddr_to_offset(phdrs: list[dict], vaddr: int) -> int | None:
    for p in phdrs:
        if p["type"] == 1 and p["vaddr"] <= vaddr < p["vaddr"] + p["filesz"]:
            return p["offset"] + (vaddr - p["vaddr"])
    return None


def offset_to_vaddr(phdrs: list[dict], offset: int) -> int | None:
    for p in phdrs:
        if p["type"] == 1 and p["offset"] <= offset < p["offset"] + p["filesz"]:
            return p["vaddr"] + (offset - p["offset"])
    return None


def rip_relative_refs(code: bytes, base_vaddr: int) -> list[dict]:
    """Find x86-64 RIP-relative memory operands (mod=00 rm=101) in code.

    Not a full disassembler: recognises the encodings emitted by clang for
    shader-dir loads/stores (LEA, MOV r/m, MOVUPS/MOVAPS/MOVDQU, MOVQ stores)
    by scanning every byte offset; a target equal to a specific rodata vaddr
    is unambiguous.
    """
    refs = []
    n = len(code)
    for i in range(n):
        j = i
        # legacy prefixes
        while j < n and code[j] in (0x66, 0x67, 0xF2, 0xF3, 0x2E, 0x3E, 0x64, 0x65):
            j += 1
        rex = 0
        if j < n and 0x40 <= code[j] <= 0x4F:
            rex = code[j]
            j += 1
        if j >= n:
            continue
        op = code[j]
        if op in (0x8D, 0x8B, 0x89, 0x3B) and j + 1 < n:
            modrm = code[j + 1]
            if (modrm & 0xC7) == 0x05:
                if j + 6 <= n:
                    disp = struct.unpack_from("<i", code, j + 2)[0]
                    length = (j + 6) - i
                    target = base_vaddr + i + length + disp
                    refs.append({"offset": i, "length": length, "target_vaddr": target,
                                 "kind": f"op{op:02x}"})
        elif op == 0x0F and j + 2 < n and code[j + 1] in (0x10, 0x11, 0x28, 0x29, 0x6F, 0x7F):
            modrm = code[j + 2]
            if (modrm & 0xC7) == 0x05 and j + 7 <= n:
                disp = struct.unpack_from("<i", code, j + 3)[0]
                length = (j + 7) - i
                target = base_vaddr + i + length + disp
                refs.append({"offset": i, "length": length, "target_vaddr": target,
                             "kind": f"0f{code[j + 1]:02x}"})
    return refs


def audit_elf_bytes(checks: Checks, data: bytes, sha: str, expect_shas: set[str],
                    allowed_extra: set[str], allow_missing_symbol: bool = False) -> dict:
    """Audit ELF bytes (the declared final ELF)."""
    info: dict = {"bytes": len(data), "sha256": sha}
    try:
        elf = parse_elf(data)
    except ValueError as exc:
        checks.add("elf", "elf.parse", False, str(exc))
        return info
    checks.add("elf", "elf.magic_elf64_le", True,
               f"ELF64 little-endian class={data[4]} data={data[5]}")
    checks.add("elf", "elf.type_exec", elf["e_type"] == 3,
               f"e_type=0x{elf['e_type']:x} (want 3 ET_EXEC)")
    checks.add("elf", "elf.machine_x86_64", elf["e_machine"] == 62,
               f"e_machine={elf['e_machine']} (want 62)")
    info.update({"e_type": elf["e_type"], "e_machine": elf["e_machine"],
                 "e_entry": elf["e_entry"], "e_phnum": elf["e_phnum"]})

    # identity gates
    prefix = sha[:8]
    checks.add("elf", "elf.not_forbidden", prefix not in FORBIDDEN_ELF_PREFIXES,
               f"sha={sha} prefix={prefix} reason={FORBIDDEN_ELF_PREFIXES.get(prefix, 'ok')}")
    declared_reasons = []
    if sha in KNOWN_GOOD_ELFS:
        declared_reasons.append("known-good allowlist: " + KNOWN_GOOD_ELFS[sha][1])
    if sha in allowed_extra:
        declared_reasons.append("explicit --allow-elf-sha256")
    if sha in expect_shas:
        declared_reasons.append("matches --expect-elf-sha256")
    if expect_shas:
        declared_ok = sha in expect_shas or sha in allowed_extra
        detail = f"sha={sha} expected={sorted(expect_shas)}"
    else:
        declared_ok = sha in KNOWN_GOOD_ELFS or sha in allowed_extra
        detail = f"sha={sha} allowlist={sorted(KNOWN_GOOD_ELFS)}"
    checks.add("elf", "elf.declared_identity", declared_ok, detail)
    info["declared"] = declared_reasons or ["UNDECLARED"]

    # shader-dir token scan
    toks = scan_shader_tokens(data)
    info["shader_tokens"] = {
        k: (len(v) if isinstance(v, list) else v) for k, v in toks.items()
    }
    info["clean_token_offsets"] = [hex(x) for x in toks["clean_token_offsets"]]
    info["host_mangled_offsets"] = [hex(x) for x in toks["host_mangled_offsets"]]
    checks.add("elf", "elf.shader_token.clean_exactly_one",
               len(toks["clean_token_offsets"]) == 1,
               f"clean={[hex(x) for x in toks['clean_token_offsets']]} raw={[hex(x) for x in toks['raw_token_offsets']]}")
    checks.add("elf", "elf.shader_token.no_host_mangled",
               len(toks["host_mangled_offsets"]) == 0,
               f"Program Files={toks['host_program_files_offsets']} git_app0={toks['host_git_app0_offsets']}")
    checks.add("elf", "elf.shader_token.raw_occurrences_one",
               len(toks["raw_token_offsets"]) == 1,
               f"raw offsets={[hex(x) for x in toks['raw_token_offsets']]}")
    checks.add("elf", "elf.no_windows_drive_paths",
               len(toks["drive_path_offsets"]) == 0,
               f"drive offsets={[hex(x) for x in toks['drive_path_offsets']]}")

    # required runtime tokens
    req_tokens = [
        b"clear.frag.sb", b"DG_PS4_SHADER_DIR", b"blueprint_probe.json",
        b"title.json", b"video_inventory.json", b"prepared_movies_manifest",
    ]
    missing_req = [t.decode() for t in req_tokens if t not in data]
    checks.add("elf", "elf.runtime_tokens_present", not missing_req,
               f"missing={missing_req}")
    bad_marker = [t.decode() for t in (b"TEST-INCOMPLETE", b"NOT-RELEASE") if t in data]
    checks.add("elf", "elf.no_test_label_marker", not bad_marker, f"found={bad_marker}")
    app0_count = len(re.findall(re.escape(b"/app0"), data))
    info["app0_token_occurrences"] = app0_count
    checks.add("elf", "elf.app0_tokens", app0_count >= 5, f"/app0 occurrences={app0_count}")

    # machine-code proof that default_ps4_shader_dir() loads the clean token
    sym_name = next((n for n in elf["symbols"] if "default_ps4_shader_dir" in n), None)
    info["default_ps4_shader_dir_symbol"] = sym_name
    if sym_name is None:
        checks.add("elf", "elf.machine_code.shader_dir_symbol", allow_missing_symbol,
                   "symbol containing default_ps4_shader_dir not found" +
                   (" (allowed by --allow-missing-symbol)" if allow_missing_symbol else ""))
    else:
        sym = elf["symbols"][sym_name]
        func_va, func_sz = sym["value"], sym["size"]
        fo = vaddr_to_offset(elf["phdrs"], func_va)
        info["default_ps4_shader_dir"] = {
            "symbol": sym_name, "vaddr": hex(func_va), "size": func_sz,
            "file_offset": hex(fo) if fo is not None else None,
        }
        if fo is None:
            checks.add("elf", "elf.machine_code.shader_dir_symbol_mapped", False,
                       f"vaddr 0x{func_va:x} not in PT_LOAD")
        else:
            code = data[fo:fo + func_sz]
            refs = rip_relative_refs(code, func_va)
            clean_va = offset_to_vaddr(elf["phdrs"], toks["clean_token_offsets"][0]) \
                if toks["clean_token_offsets"] else None
            clean_refs = [r for r in refs if clean_va is not None and r["target_vaddr"] == clean_va]
            bad_vas = set()
            for ho in toks["host_mangled_offsets"]:
                hv = offset_to_vaddr(elf["phdrs"], ho)
                if hv is not None:
                    bad_vas.add(hv)
            bad_refs = [
                r for r in refs
                if any(r["target_vaddr"] <= hv < r["target_vaddr"] + 64 for hv in bad_vas)
            ]
            info["default_ps4_shader_dir"].update({
                "clean_token_vaddr": hex(clean_va) if clean_va is not None else None,
                "clean_refs": [{"offset": r["offset"], "kind": r["kind"],
                                "target_vaddr": hex(r["target_vaddr"])} for r in clean_refs],
                "host_mangled_refs": [{"offset": r["offset"], "kind": r["kind"],
                                       "target_vaddr": hex(r["target_vaddr"])} for r in bad_refs],
            })
            checks.add("elf", "elf.machine_code.refs_clean_shader_token",
                       len(clean_refs) >= 1,
                       f"func@0x{func_va:x} size={func_sz} clean_va={hex(clean_va) if clean_va is not None else None} refs={[hex(r['offset']) for r in clean_refs]}")
            checks.add("elf", "elf.machine_code.no_refs_to_host_token",
                       len(bad_refs) == 0,
                       f"host refs={[hex(r['offset']) for r in bad_refs]}")

    # PT_LOAD summary for SELF cross-check
    loads = [p for p in elf["phdrs"] if p["type"] == 1 and p["filesz"] > 0]
    info["pt_load"] = [
        {"index": p["index"], "offset": hex(p["offset"]), "vaddr": hex(p["vaddr"]),
         "filesz": p["filesz"], "memsz": p["memsz"], "flags": p["flags"]}
        for p in elf["phdrs"]
    ]
    info["pt_load_total_filesz"] = sum(p["filesz"] for p in loads)
    return {"info": info, "elf": elf, "tokens": toks}


# --- fSELF parsing / audit -----------------------------------------------------

def parse_fself(data: bytes) -> dict:
    if len(data) < 64 or data[:4] != FSELF_MAGIC:
        raise ValueError("not an fSELF (magic != 4f153d1d)")
    version, mode, endian, attribs = data[4], data[5], data[6], data[7]
    if endian != 1:
        raise ValueError(f"unexpected SELF endian {endian}")
    key_type, header_size, meta_size, file_size, num_entries, flags = struct.unpack_from(
        "<I2HQ2H", data, 8
    )
    entries = []
    if num_entries == 0 or num_entries > 64:
        raise ValueError(f"implausible SELF entry count {num_entries}")
    for i in range(num_entries):
        off = 32 + i * 32
        if off + 32 > len(data):
            raise ValueError("truncated SELF entry table")
        props, offset, filesz, memsz = struct.unpack_from("<4Q", data, off)
        entries.append({
            "index": i, "props": props, "offset": offset, "filesz": filesz, "memsz": memsz,
            "segment_index": (props >> 20) & 0xFFFF,
            "encrypted": bool((props >> 1) & 1),
            "signed": bool((props >> 2) & 1),
            "compressed": bool((props >> 3) & 1),
            "has_blocks": bool((props >> 11) & 1),
            "has_digests": bool((props >> 16) & 1),
        })
    ehdr_off = 32 + num_entries * 32
    if ehdr_off + 64 > len(data):
        raise ValueError("truncated embedded ELF header in SELF")
    e_type, e_machine = struct.unpack_from("<HH", data, ehdr_off + 16)
    e_entry = struct.unpack_from("<Q", data, ehdr_off + 24)[0]
    e_phoff = struct.unpack_from("<Q", data, ehdr_off + 32)[0]
    e_phentsize, e_phnum = struct.unpack_from("<2H", data, ehdr_off + 54)
    headers_in_bounds = bool(
        64 <= header_size <= len(data)
        and 64 <= meta_size <= len(data)
        and ehdr_off + 64 + 56 * e_phnum <= len(data)
        and e_phentsize >= 56
        and e_phoff + e_phnum * e_phentsize <= len(data)
    )
    return {
        "version": version, "mode": mode, "endian": endian, "attribs": attribs,
        "key_type": key_type, "header_size": header_size, "meta_size": meta_size,
        "file_size": file_size, "num_entries": num_entries, "flags": flags,
        "entries": entries, "embedded_ehdr_offset": ehdr_off,
        "embedded_e_type": e_type, "embedded_e_machine": e_machine,
        "embedded_e_entry": e_entry, "embedded_e_phnum": e_phnum,
        "headers_in_bounds": headers_in_bounds,
    }


def audit_eboot_bytes(checks: Checks, data: bytes, sha: str, elf_data: bytes | None,
                      elf_parsed: dict | None, create_fself: Path | None = None,
                      repro_mirror: bool = False) -> dict:
    info: dict = {"bytes": len(data), "sha256": sha}
    prefix = sha[:8]
    checks.add("eboot", "eboot.not_forbidden", prefix not in FORBIDDEN_EBOOT_PREFIXES,
               f"sha={sha} reason={FORBIDDEN_EBOOT_PREFIXES.get(prefix, 'ok')}")
    try:
        self_info = parse_fself(data)
    except ValueError as exc:
        checks.add("eboot", "eboot.fself_parse", False, str(exc))
        return info
    info.update({
        "num_entries": self_info["num_entries"],
        "file_size_field": self_info["file_size"],
        "header_size": self_info["header_size"],
        "meta_size": self_info["meta_size"],
        "flags": hex(self_info["flags"]),
        "embedded_e_type": hex(self_info["embedded_e_type"]),
        "embedded_e_entry": hex(self_info["embedded_e_entry"]),
    })
    checks.add("eboot", "eboot.fself_magic", True, "magic=4f153d1d")
    checks.add("eboot", "eboot.fself_file_size_matches",
               self_info["file_size"] == len(data),
               f"field={self_info['file_size']} actual={len(data)}")
    checks.add("eboot", "eboot.fself_entries_sane",
               2 <= self_info["num_entries"] <= 16 and self_info["headers_in_bounds"],
               f"entries={self_info['num_entries']} ehdr_off=0x{self_info['embedded_ehdr_offset']:x} "
               f"header_size={self_info['header_size']} meta_size={self_info['meta_size']}")
    binfo = self_info["embedded_e_entry"]

    # tokens in SELF
    toks = scan_shader_tokens(data)
    info["shader_tokens"] = {k: (len(v) if isinstance(v, list) else v) for k, v in toks.items()}
    info["clean_token_offsets"] = [hex(x) for x in toks["clean_token_offsets"]]
    info["host_mangled_offsets"] = [hex(x) for x in toks["host_mangled_offsets"]]
    checks.add("eboot", "eboot.shader_token.clean_exactly_one",
               len(toks["clean_token_offsets"]) == 1,
               f"clean={[hex(x) for x in toks['clean_token_offsets']]} raw={[hex(x) for x in toks['raw_token_offsets']]}")
    checks.add("eboot", "eboot.shader_token.no_host_mangled",
               len(toks["host_mangled_offsets"]) == 0,
               f"Program Files={toks['host_program_files_offsets']} git_app0={toks['host_git_app0_offsets']}")
    checks.add("eboot", "eboot.shader_token.raw_occurrences_one",
               len(toks["raw_token_offsets"]) == 1,
               f"raw={[hex(x) for x in toks['raw_token_offsets']]}")
    missing_req = [t.decode() for t in (b"clear.frag.sb", b"blueprint_probe.json",
                                        b"title.json", b"video_inventory.json",
                                        b"prepared_movies_manifest") if t not in data]
    checks.add("eboot", "eboot.runtime_tokens_present", not missing_req, f"missing={missing_req}")
    bad_marker = [t.decode() for t in (b"TEST-INCOMPLETE", b"NOT-RELEASE") if t in data]
    checks.add("eboot", "eboot.no_test_label_marker", not bad_marker, f"found={bad_marker}")
    raw = [re.sub(r"[^ -~]", "?", s.decode("ascii", "replace"))
           for s in re.findall(rb"[ -~]{4,}", data)]
    test_names = [s for s in raw if "TEST-INCOMPLETE" in s or "NOT-RELEASE" in s]
    checks.add("eboot", "eboot.no_test_label_strings", not test_names, f"found={test_names}")

    # embedded -in path
    elf_paths = find_ascii_elf_strings(data)
    info["embedded_input_paths"] = [{"offset": hex(p["offset"]), "value": p["value"]}
                                    for p in elf_paths]
    checks.add("eboot", "eboot.embedded_input_path_exactly_one", len(elf_paths) == 1,
               f"paths={[p['value'] for p in elf_paths]}")
    embedded_path = elf_paths[0]["value"] if len(elf_paths) == 1 else None
    # every Windows drive path in the SELF must be inside the -in path string
    outside = []
    if elf_paths:
        span = (elf_paths[0]["offset"], elf_paths[0]["end"])
        outside = [x for x in toks["drive_path_offsets"] if not (span[0] <= x < span[1])]
    else:
        outside = list(toks["drive_path_offsets"])
    checks.add("eboot", "eboot.windows_paths_only_in_input_path", not outside,
               f"drive offsets outside -in path={[hex(x) for x in outside]} "
               f"path_span={[(hex(p['offset']), hex(p['end'])) for p in elf_paths]}")
    info["input_path_is_windows_abs"] = bool(
        embedded_path and re.match(r"^[A-Za-z]:[\\/]", embedded_path)
    )

    # embedded ELF segments vs candidate ELF
    if elf_data is None or elf_parsed is None:
        checks.add("eboot", "eboot.embedded_elf_available", False,
                   "no candidate ELF supplied (--elf) for embedded segment comparison")
        return info
    blob_records = []
    exact_ranges = []
    matched_total = 0
    cand_offsets = sorted({0} | {p["offset"] for p in elf_parsed["phdrs"] if p["offset"] < len(elf_data)})
    for ent in self_info["entries"]:
        if not ent["has_blocks"] or ent["encrypted"] or ent["compressed"]:
            continue
        off, fsz = ent["offset"], ent["filesz"]
        if off + fsz > len(data):
            blob_records.append({"entry": ent["index"], "offset": hex(off), "filesz": fsz,
                                 "status": "out_of_bounds"})
            continue
        blob = data[off:off + fsz]
        rec = {"entry": ent["index"], "offset": hex(off), "filesz": fsz,
               "sha256": sha256_bytes(blob), "status": "unmatched"}
        # Exact slice matches win over near matches across ALL candidate
        # offsets (a small near-match at an earlier segment must not shadow an
        # exact match in a later segment).
        for co in cand_offsets:
            if co + fsz <= len(elf_data) and elf_data[co:co + fsz] == blob:
                rec.update({"status": "exact_elf_slice", "elf_offset": hex(co)})
                exact_ranges.append((co, co + fsz))
                matched_total += fsz
                break
        if rec["status"] == "unmatched":
            best = None
            for co in cand_offsets:
                if co + fsz > len(elf_data):
                    continue
                diffs = sum(1 for a, b in zip(blob, elf_data[co:co + fsz]) if a != b)
                if fsz >= 0x100 and diffs <= 16 and (best is None or diffs < best[1]):
                    best = (co, diffs)
            if best is not None:
                rec.update({"status": "patched_elf_slice", "elf_offset": hex(best[0]),
                            "diffs": best[1]})
        blob_records.append(rec)
    info["data_blobs"] = blob_records
    info["matched_exact_bytes"] = matched_total
    exact_blob_count = sum(1 for b in blob_records if b["status"] == "exact_elf_slice")
    largest = max((b for b in blob_records if b["status"] in ("exact_elf_slice", "patched_elf_slice")),
                  key=lambda b: b["filesz"], default=None)
    checks.add("eboot", "eboot.embedded_elf.main_blobs_exact",
               exact_blob_count >= 2 and largest is not None and largest["status"] == "exact_elf_slice",
               f"exact_blobs={exact_blob_count} matched_bytes={matched_total} "
               f"largest={largest['filesz'] if largest else None} ({largest['status'] if largest else None})")
    # PT_LOAD coverage by exact+patched slices
    all_ranges = list(exact_ranges)
    for b in blob_records:
        if b["status"] == "patched_elf_slice":
            co = int(b["elf_offset"], 16)
            all_ranges.append((co, co + b["filesz"]))
    covered = 0
    load_ranges = []
    for p in elf_parsed["phdrs"]:
        if p["type"] != 1 or p["filesz"] == 0:
            continue
        lo, hi = p["offset"], p["offset"] + p["filesz"]
        segcov = 0
        # merge coverage within this segment
        pieces = sorted((max(lo, a), min(hi, b)) for a, b in all_ranges if b > lo and a < hi)
        cur = None
        for a, b in pieces:
            if cur is None:
                cur = [a, b]
            elif a <= cur[1]:
                cur[1] = max(cur[1], b)
            else:
                segcov += cur[1] - cur[0]
                cur = [a, b]
        if cur:
            segcov += cur[1] - cur[0]
        covered += segcov
        load_ranges.append({"index": p["index"], "filesz": p["filesz"], "covered": segcov})
    load_total = sum(p["filesz"] for p in elf_parsed["phdrs"] if p["type"] == 1 and p["filesz"] > 0)
    uncovered = load_total - covered
    # Fail-closed coverage: every PT_LOAD except the final metadata/dynamic
    # segment must be covered exactly; the final segment may have at most the
    # small create-fself-patched tail uncovered (a1b86d9f: 1,112 bytes).
    for lr in load_ranges:
        lr["uncovered"] = lr["filesz"] - lr["covered"]
    non_last_uncovered = sum(lr["uncovered"] for lr in load_ranges[:-1])
    last_uncovered = load_ranges[-1]["uncovered"] if load_ranges else 0
    info["pt_load_coverage"] = {"total": load_total, "covered": covered,
                                "uncovered": uncovered, "segments": load_ranges,
                                "non_last_uncovered": non_last_uncovered,
                                "last_uncovered": last_uncovered}
    checks.add("eboot", "eboot.embedded_elf.all_pt_load_covered",
               non_last_uncovered == 0 and last_uncovered <= 4096,
               f"PT_LOAD total={load_total} covered={covered} uncovered={uncovered} "
               f"non_last_uncovered={non_last_uncovered} last_uncovered={last_uncovered} "
               f"(<=4096 tolerated only in the final segment for the create-fself-patched metadata tail)")
    checks.add("eboot", "eboot.embedded_elf.entry_matches",
               binfo == elf_parsed["e_entry"],
               f"self e_entry=0x{binfo:x} elf e_entry=0x{elf_parsed['e_entry']:x}")
    checks.add("eboot", "eboot.embedded_elf.machine_x86_64",
               self_info["embedded_e_machine"] == 62,
               f"SELF embedded e_machine={self_info['embedded_e_machine']}")

    # optional create-fself byte-identical reproduction
    if create_fself is not None:
        if not embedded_path:
            checks.add("eboot", "eboot.create_fself_repro", False,
                       "no embedded -in path found for reproduction")
        elif not re.match(r"^[A-Za-z]:[\\/]", embedded_path):
            checks.warn("eboot", "eboot.create_fself_repro", False,
                        f"embedded -in path {embedded_path!r} is not a Windows absolute path; "
                        "cannot mirror locally, skipped (intrinsic segment equality already checked)")
        else:
            repro = reproduce_eboot_with_create_fself(
                create_fself, embedded_path, elf_data, data, sha, repro_mirror,
                expected_oelf_sha=info.get("expected_oelf_sha256"),
            )
            info["create_fself_repro"] = repro
            checks.add("eboot", "eboot.create_fself_repro", repro.get("ok", False),
                       json.dumps({k: v for k, v in repro.items() if k != "log"}))
    return info


def reproduce_eboot_with_create_fself(create_fself: Path, embedded_in: str, elf_data: bytes,
                                      shipped_eboot: bytes, shipped_sha: str,
                                      allow_mirror: bool,
                                      expected_oelf_sha: str | None = None) -> dict:
    res: dict = {"create_fself": str(create_fself), "embedded_in": embedded_in, "ok": False}
    dest = Path(embedded_in)
    if not allow_mirror:
        res["skipped"] = "pass --repro-mirror to allow materialising the embedded -in path"
        return res
    toolchain_root = create_fself.parent.parent
    env = os.environ.copy()
    env["OO_PS4_TOOLCHAIN"] = str(toolchain_root)
    tmp = Path(tempfile.mkdtemp(prefix="dg54_fself_"))
    created_dest = False
    created_dirs: list[Path] = []
    try:
        if dest.exists():
            if sha256_file(dest) != sha256_bytes(elf_data):
                res["error"] = f"embedded -in path already exists with different content: {dest}"
                return res
        else:
            parent = dest.parent
            missing = []
            p = parent
            while not p.exists():
                missing.append(p)
                if p.parent == p:
                    break
                p = p.parent
            parent.mkdir(parents=True, exist_ok=True)
            created_dirs = missing
            dest.write_bytes(elf_data)
            created_dest = True
        out_oelf = tmp / "app.oelf"
        out_eboot = tmp / "eboot.bin"
        cmd = [
            str(create_fself), f"-in={embedded_in}", f"-out={out_oelf}",
            f"-eboot={out_eboot}", "--paid", "0x3800000000000011",
        ]
        cp = subprocess.run(cmd, cwd=str(tmp), env=env, capture_output=True, text=True,
                            timeout=120)
        res["exit_code"] = cp.returncode
        res["log"] = (cp.stdout + cp.stderr)[-800:]
        if cp.returncode != 0 or not out_eboot.is_file() or not out_oelf.is_file():
            res["error"] = "create-fself failed"
            return res
        got_eboot = out_eboot.read_bytes()
        got_oelf = out_oelf.read_bytes()
        res["reproduced_eboot_sha256"] = sha256_bytes(got_eboot)
        res["reproduced_eboot_bytes"] = len(got_eboot)
        res["reproduced_oelf_sha256"] = sha256_bytes(got_oelf)
        res["reproduced_oelf_bytes"] = len(got_oelf)
        res["eboot_byte_identical"] = got_eboot == shipped_eboot
        res["eboot_sha_matches"] = sha256_bytes(got_eboot) == shipped_sha
        if expected_oelf_sha:
            res["oelf_sha_matches"] = res["reproduced_oelf_sha256"] == expected_oelf_sha
        res["ok"] = bool(res["eboot_byte_identical"])
        return res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if created_dest:
            try:
                dest.unlink()
            except OSError:
                pass
            for d in sorted(created_dirs, key=lambda x: len(str(x)), reverse=True):
                try:
                    d.rmdir()
                except OSError:
                    break


# --- GNM shader validation + manifest regeneration -----------------------------

GNM_SHADER_FILE_HEADER_ID = 0x72646853  # "Shdr"
GNM_SHADER_BINARY_INFO_MAGIC = b"OrbShdr"
GNM_SHADER_VERTEX = 0x1
GNM_SHADER_PIXEL = 0x2
PSSL_HEADER_SIZE = 0x24
GNM_FILE_HEADER_SIZE = 0x10
GNM_BINARY_INFO_SIZE = 0x1C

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


def validate_shader_bytes(name: str, data: bytes, target: int = 1) -> dict:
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
    expected_type = GNM_SHADER_VERTEX if name.endswith(".vert.sb") else GNM_SHADER_PIXEL
    if gnm_type != expected_type:
        raise ValueError(f"{name}: GNM stage type {gnm_type} != expected {expected_type}")
    got_target = data[gnm_off + 11]
    if got_target != target:
        raise ValueError(f"{name}: GNM target GPU mode {got_target} != expected {target}")
    orbshdr_off = data.find(GNM_SHADER_BINARY_INFO_MAGIC)
    if orbshdr_off < 0:
        raise ValueError(f"{name}: 'OrbShdr' binary info signature not found")
    if orbshdr_off < PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE:
        raise ValueError(f"{name}: 'OrbShdr' overlaps shader headers")
    if orbshdr_off + GNM_BINARY_INFO_SIZE > size:
        raise ValueError(f"{name}: truncated GnmShaderBinaryInfo at 0x{orbshdr_off:x}")
    length_field = struct.unpack_from("<I", data, orbshdr_off + 8)[0]
    gcn_code_size = (length_field >> 8) & 0xFFFFFF
    num_slots = data[orbshdr_off + 13]
    chunk_off = data[orbshdr_off + 12]
    hash0 = struct.unpack_from("<I", data, orbshdr_off + 16)[0]
    hash1 = struct.unpack_from("<I", data, orbshdr_off + 20)[0]
    stored_crc = struct.unpack_from("<I", data, orbshdr_off + 24)[0]
    if hash0 == 0 and hash1 == 0:
        raise ValueError(f"{name}: shader hash is zero")
    if gcn_code_size == 0:
        raise ValueError(f"{name}: GCN code size is zero")
    if gcn_code_size > orbshdr_off - (PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE):
        raise ValueError(f"{name}: GCN code size {gcn_code_size} does not fit before OrbShdr")
    if num_slots > 0:
        if chunk_off == 0:
            raise ValueError(f"{name}: numinputusageslots={num_slots} but chunk offset is 0")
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
        "file": name,
        "size": size,
        "sha256": sha256_bytes(data),
        "pssl_version": f"{vermajor}.{verminor}",
        "pssl_codesize": pssl_codesize,
        "gnm_type": gnm_type,
        "gnm_target": got_target,
        "gcn_code_size": gcn_code_size,
        "orbshdr_offset": orbshdr_off,
        "num_input_usage_slots": num_slots,
        "shader_hash": f"{hash1:08x}{hash0:08x}",
        "crc32": f"0x{stored_crc:08x}",
    }


def regenerate_shader_manifest(shader_dir: Path, target: str = "base") -> tuple[bytes, list[dict], list[str]]:
    entries = []
    errors = []
    for name in SHADER_NAMES:
        path = shader_dir / name
        if not path.is_file():
            errors.append(f"missing shader {name}")
            continue
        try:
            entries.append(validate_shader_bytes(name, path.read_bytes(), 1 if target == "base" else 2))
        except ValueError as exc:
            errors.append(str(exc))
    manifest = {
        "schema": 1,
        "target": target,
        "gnm_target_mode": 1 if target == "base" else 2,
        "shaders": sorted(entries, key=lambda e: e["file"]),
    }
    # validate_sb.py writes the manifest with Path.write_text() on Windows,
    # which emits CRLF; the pinned 3,059-byte sha256 8cfd506e manifest is CRLF.
    text = json.dumps(manifest, indent=2) + "\n"
    return text.replace("\n", "\r\n").encode("utf-8"), entries, errors


def audit_shaders_tree(checks: Checks, tree: Path) -> dict:
    shader_dir = tree / "assets" / "shaders"
    info: dict = {"dir": str(shader_dir)}
    if not shader_dir.is_dir():
        checks.add("shaders", "shaders.dir_exists", False, f"missing {shader_dir}")
        return info
    present = sorted(p.name for p in shader_dir.iterdir() if p.is_file())
    info["files"] = present
    checks.add("shaders", "shaders.exact_set", tuple(present) == tuple(sorted(SHADER_NAMES)),
               f"present={present} expected={sorted(SHADER_NAMES)}")
    per_file = {}
    for name in SHADER_NAMES:
        path = shader_dir / name
        if not path.is_file():
            per_file[name] = None
            continue
        data = path.read_bytes()
        sha = sha256_bytes(data)
        want_size, want_sha = SHADER_FILES[name]
        per_file[name] = {"bytes": len(data), "sha256": sha}
        checks.add("shaders", f"shaders.pin.{name}",
                   len(data) == want_size and sha == want_sha,
                   f"bytes={len(data)} (want {want_size}) sha={sha} (want {want_sha})")
    info["per_file"] = per_file
    manifest_bytes, entries, errors = regenerate_shader_manifest(shader_dir)
    msha = sha256_bytes(manifest_bytes)
    info["regenerated_manifest"] = {
        "bytes": len(manifest_bytes), "sha256": msha,
        "shaders": len(entries), "errors": errors,
    }
    checks.add("shaders", "shaders.validate_sb_7_of_7", len(entries) == 7 and not errors,
               f"valid={len(entries)}/7 errors={errors}")
    checks.add("shaders", "shaders.manifest_sha_8cfd506e",
               len(manifest_bytes) == SHADER_MANIFEST_BYTES and msha == SHADER_MANIFEST_SHA256,
               f"bytes={len(manifest_bytes)} (want {SHADER_MANIFEST_BYTES}) sha={msha} (want {SHADER_MANIFEST_SHA256})")
    return info


# --- uniform720 movie manifest audit ------------------------------------------

def audit_movie_manifest(checks: Checks, tree: Path, expect_manifest_shas: set[str]) -> dict:
    info: dict = {"copies": {}}
    datas = {}
    for rel in MOVIE_MANIFEST_COPIES:
        p = tree / rel
        if not p.is_file():
            checks.add("movies", f"movies.manifest.exists.{rel}", False, f"missing {rel}")
            continue
        b = p.read_bytes()
        datas[rel] = b
        info["copies"][rel] = {"bytes": len(b), "sha256": sha256_bytes(b)}
    shas = {rel: sha256_bytes(b) for rel, b in datas.items()}
    same = len(datas) == 3 and len(set(shas.values())) == 1
    checks.add("movies", "movies.manifest.three_identical_copies", same,
               f"shas={shas}")
    if not datas:
        return info
    main_rel = MOVIE_MANIFEST_COPIES[0]
    b = datas.get(main_rel) or next(iter(datas.values()))
    sha = sha256_bytes(b)
    info["staged_sha256"] = sha
    info["staged_bytes"] = len(b)
    checks.add("movies", "movies.manifest.not_stale_action_1df0c144",
               sha != STALE_MOVIE_MANIFEST_SHA,
               f"sha={sha}")
    accepted = set(KNOWN_VALID_MOVIE_MANIFEST_SHAS) | set(expect_manifest_shas)
    checks.add("movies", "movies.manifest.sha_valid_variant", sha in accepted,
               f"sha={sha} accepted={sorted(accepted)}")
    try:
        m = json.loads(b.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        checks.add("movies", "movies.manifest.parse_json", False, str(exc))
        return info
    checks.add("movies", "movies.manifest.schema",
               m.get("schema") == "dgps4.prepared-movies.v1", f"schema={m.get('schema')!r}")
    checks.add("movies", "movies.manifest.policy_uniform720",
               m.get("policy") == "uniform720", f"policy={m.get('policy')!r}")
    src = m.get("source_manifest") or {}
    checks.add("movies", "movies.manifest.source_manifest_pin",
               str(src.get("sha256", "")).startswith(MOVIE_SOURCE_MANIFEST_PREFIX)
               and src.get("videos") == MOVIE_COUNT,
               f"source_manifest sha={src.get('sha256')} videos={src.get('videos')}")
    summary = m.get("summary") or {}
    checks.add("movies", "movies.manifest.summary_85_85",
               summary.get("inputs") == MOVIE_COUNT and summary.get("outputs") == MOVIE_COUNT
               and summary.get("passed") == MOVIE_COUNT and summary.get("failed") == 0
               and summary.get("escalated") == 0,
               f"inputs={summary.get('inputs')} outputs={summary.get('outputs')} "
               f"passed={summary.get('passed')} failed={summary.get('failed')} "
               f"escalated={summary.get('escalated')}")
    checks.add("movies", "movies.manifest.actions_transcode_85",
               summary.get("actions") == {"transcode": MOVIE_COUNT},
               f"actions={summary.get('actions')}")
    checks.add("movies", "movies.manifest.output_bytes",
               summary.get("output_bytes") == MOVIE_OUTPUT_BYTES,
               f"output_bytes={summary.get('output_bytes')} want={MOVIE_OUTPUT_BYTES}")
    checks.add("movies", "movies.manifest.resolutions_1280x720",
               summary.get("output_resolutions") == {"1280x720": MOVIE_COUNT},
               f"output_resolutions={summary.get('output_resolutions')}")
    checks.add("movies", "movies.manifest.pack_digest_a670e088",
               summary.get("pack_digest_sha256") == MOVIE_PACK_DIGEST,
               f"pack_digest_sha256={summary.get('pack_digest_sha256')}")
    videos = m.get("videos") or []
    bad_videos = 0
    for v in videos:
        out = v.get("output") or {}
        if not (v.get("ok") is True and v.get("action") == "transcode"
                and out.get("width") == 1280 and out.get("height") == 720):
            bad_videos += 1
    checks.add("movies", "movies.manifest.videos_85_transcoded_1280x720",
               len(videos) == MOVIE_COUNT and bad_videos == 0,
               f"videos={len(videos)} bad={bad_videos}")
    info["summary"] = {
        "passed": summary.get("passed"), "failed": summary.get("failed"),
        "output_bytes": summary.get("output_bytes"),
        "pack_digest_sha256": summary.get("pack_digest_sha256"),
        "policy": m.get("policy"),
    }
    # Per-movie payload verification: movies/movie_XX.mp4 and the bundle copy
    # assets/video/movie_XX.mp4 must both exist with the manifest bytes+sha256,
    # and the manifest's app0_path must be /app0/movies/... .
    bad_payload = []
    bad_bundle = []
    bad_paths = []
    verified_movies = 0
    verified_bundle = 0
    for v in videos:
        out = v.get("output") or {}
        rel = v.get("output_relpath") or ""
        want_bytes = out.get("bytes")
        want_sha = out.get("sha256")
        if not rel.startswith("movies/") or v.get("app0_path") != "/app0/" + rel:
            bad_paths.append((v.get("index"), rel, v.get("app0_path")))
        p = tree / rel
        if p.is_file() and p.stat().st_size == want_bytes and sha256_file(p) == want_sha:
            verified_movies += 1
        else:
            bad_payload.append({
                "index": v.get("index"), "rel": rel,
                "exists": p.is_file(),
                "bytes": p.stat().st_size if p.is_file() else None,
                "want_bytes": want_bytes,
            })
        bundle_rel = "assets/video/" + p.name
        bp = tree / bundle_rel
        if bp.is_file() and bp.stat().st_size == want_bytes and sha256_file(bp) == want_sha:
            verified_bundle += 1
        else:
            bad_bundle.append({
                "index": v.get("index"), "rel": bundle_rel,
                "exists": bp.is_file(),
                "bytes": bp.stat().st_size if bp.is_file() else None,
                "want_bytes": want_bytes,
            })
    total_out_bytes = sum((v.get("output") or {}).get("bytes") or 0 for v in videos)
    info["payload"] = {
        "movies_verified": verified_movies, "movies_bad": len(bad_payload),
        "bundle_verified": verified_bundle, "bundle_bad": len(bad_bundle),
        "total_output_bytes": total_out_bytes,
        "bad_paths": bad_paths[:10],
    }
    checks.add("movies", "movies.payload.85_bytes_sha", verified_movies == MOVIE_COUNT and not bad_payload,
               f"verified={verified_movies}/{MOVIE_COUNT} bad={bad_payload[:3]}")
    checks.add("movies", "movies.payload.bundle_85_bytes_sha", verified_bundle == MOVIE_COUNT and not bad_bundle,
               f"verified={verified_bundle}/{MOVIE_COUNT} bad={bad_bundle[:3]}")
    checks.add("movies", "movies.payload.app0_paths", not bad_paths,
               f"bad={bad_paths[:3]}")
    checks.add("movies", "movies.payload.total_bytes_118386369",
               total_out_bytes == MOVIE_OUTPUT_BYTES,
               f"total={total_out_bytes} want={MOVIE_OUTPUT_BYTES}")
    return info


# --- param.sfo / icon0.png audit ------------------------------------------------

def parse_param_sfo(data: bytes) -> dict:
    if len(data) < 20 or data[:4] != b"\x00PSF":
        raise ValueError("not a PSF param.sfo (magic != \\0PSF)")
    # PSF header: magic(4) version(4) key_table_off(4) data_table_off(4)
    # entry_count(4); the 16-byte index entries start at offset 20.
    version, key_table_off, data_table_off, entry_count = struct.unpack_from("<4I", data, 4)
    if key_table_off > len(data) or data_table_off > len(data):
        raise ValueError("PSF table offsets out of bounds")
    if entry_count == 0 or entry_count > 64:
        raise ValueError(f"implausible PSF entry count {entry_count}")
    entries = {}
    for i in range(entry_count):
        off = 20 + i * 16
        if off + 16 > len(data):
            raise ValueError("truncated PSF index table")
        key_off, fmt, used, max_len, data_off = struct.unpack_from("<HHIII", data, off)
        name_start = key_table_off + key_off
        name_end = data.find(b"\0", name_start)
        if name_end < 0:
            raise ValueError("unterminated PSF key")
        key = data[name_start:name_end].decode("utf-8", "replace")
        raw = data[data_table_off + data_off:data_table_off + data_off + used]
        if len(raw) != used:
            raise ValueError(f"truncated PSF value for {key}")
        if fmt == 0x204:
            value = raw.rstrip(b"\0").decode("utf-8", "replace")
        elif fmt == 0x404:
            value = struct.unpack("<I", raw.ljust(4, b"\0")[:4])[0]
        else:
            value = raw.hex()
        entries[key] = {"format": fmt, "max_len": max_len, "used": used, "value": value}
    return {"version": version, "entry_count": entry_count, "entries": entries}


def audit_labels(checks: Checks, sfo_data: bytes | None, icon_data: bytes | None) -> dict:
    info: dict = {}
    if sfo_data is None:
        checks.add("labels", "labels.param_sfo_available", False, "param.sfo not available")
    else:
        info["param_sfo"] = {"bytes": len(sfo_data), "sha256": sha256_bytes(sfo_data)}
        try:
            sfo = parse_param_sfo(sfo_data)
            flat = {k: v["value"] for k, v in sfo["entries"].items()}
            info["param_sfo"]["entries"] = {k: flat[k] for k in sorted(flat)}
            checks.add("labels", "labels.param_sfo_parse", True,
                       f"entries={len(flat)} keys={sorted(flat)}")
            sfo_sha = sha256_bytes(sfo_data)
            staged_ok = len(sfo_data) == PARAM_SFO_STAGED_BYTES and sfo_sha == PARAM_SFO_STAGED_SHA
            pkg_ok = len(sfo_data) == PARAM_SFO_PKG_BYTES and sfo_sha == PARAM_SFO_PKG_SHA
            info["param_sfo"]["representation"] = (
                "staged" if staged_ok else ("pkg-embedded" if pkg_ok else "unpinned"))
            checks.add("labels", "labels.param_sfo_pin", staged_ok or pkg_ok,
                       f"bytes={len(sfo_data)} sha={sfo_sha} "
                       f"(want staged {PARAM_SFO_STAGED_BYTES}/{PARAM_SFO_STAGED_SHA} or "
                       f"pkg {PARAM_SFO_PKG_BYTES}/{PARAM_SFO_PKG_SHA})")
            for key, want in EXPECTED_METADATA.items():
                got = flat.get(key)
                ok = (str(got).strip("\0") == str(want)) if key in ("APP_VER",) else (got == want)
                checks.add("labels", f"labels.param_sfo.{key}", ok, f"got={got!r} want={want!r}")
            label_txt = " ".join(str(v) for v in flat.values()).upper()
            bad = [w for w in ("TEST-INCOMPLETE", "NOT-RELEASE", "TEST_ONLY", "DO NOT RELEASE")
                   if w in label_txt]
            checks.add("labels", "labels.param_sfo.no_test_markers", not bad, f"found={bad}")
        except ValueError as exc:
            checks.add("labels", "labels.param_sfo_parse", False, str(exc))
    if icon_data is None:
        checks.add("labels", "labels.icon0_available", False, "icon0.png not available")
    else:
        info["icon0_png"] = {"bytes": len(icon_data), "sha256": sha256_bytes(icon_data)}
        checks.add("labels", "labels.icon0_png_magic", icon_data[:8] == b"\x89PNG\r\n\x1a\n",
                   f"magic={icon_data[:8].hex()}")
        if icon_data[:8] == b"\x89PNG\r\n\x1a\n" and len(icon_data) >= 26:
            w, h = struct.unpack(">II", icon_data[16:24])
            bit_depth, color_type = icon_data[24], icon_data[25]
            info["icon0_png"].update({"width": w, "height": h,
                                      "bit_depth": bit_depth, "color_type": color_type})
            checks.add("labels", "labels.icon0_512x512_rgb",
                       (w, h, bit_depth, color_type) == (512, 512, 8, 2),
                       f"{w}x{h} depth={bit_depth} color_type={color_type}")
        checks.add("labels", "labels.icon0_pin",
                   len(icon_data) == ICON0_PNG_BYTES and sha256_bytes(icon_data) == ICON0_PNG_SHA,
                   f"bytes={len(icon_data)} sha={sha256_bytes(icon_data)}")
    return info


# --- tree audit (extracted uroot or staging dir) --------------------------------

def find_tree_root(path: Path) -> Path:
    if (path / "uroot").is_dir():
        return path / "uroot"
    return path


def audit_tree(checks: Checks, root: Path, mode: str, expect_elf_shas: set[str],
               allow_elf_shas: set[str], expect_movie_shas: set[str],
               create_fself: Path | None, repro_mirror: bool,
               sfo_path: Path | None, icon_path: Path | None,
               allow_missing_symbol: bool, elf_path: Path | None = None) -> dict:
    """Audit a staged or extracted uroot tree.  Returns collected info including
    the parsed ELF/SELF bytes for reuse by PKG mode."""
    info: dict = {"root": str(root), "mode": mode}
    tree = find_tree_root(root)
    files = rel_files(tree)
    info["file_count_total"] = len(files)
    staged_required = [f for f in files if f != "pkg.gp4" and f != "sce_sys/keystone"]
    info["file_count_required"] = len(staged_required)
    info["has_keystone"] = "sce_sys/keystone" in files
    info["has_param_sfo_in_tree"] = "sce_sys/param.sfo" in files
    info["has_icon0_in_tree"] = "sce_sys/icon0.png" in files

    if mode == "extract":
        checks.add("tree", "tree.file_count_uroot", len(files) == EXPECTED_UROOT_FILES,
                   f"uroot files={len(files)} want={EXPECTED_UROOT_FILES} (421 required + keystone)")
        checks.add("tree", "tree.required_count_421", len(staged_required) == EXPECTED_STAGE_FILES - 2,
                   f"required={len(staged_required)} want=421 (423 staged - param.sfo - icon0.png)")
    else:
        checks.add("tree", "tree.file_count_staged", len(staged_required) == EXPECTED_STAGE_FILES,
                   f"staged required={len(staged_required)} want={EXPECTED_STAGE_FILES} "
                   f"(ignoring pkg.gp4={('pkg.gp4' in files)})")

    # extras accounting
    assets_files = [f for f in staged_required if f.startswith("assets/")]
    shader_files = [f for f in staged_required if f.startswith("assets/shaders/")]
    extras = [f for f in staged_required if (
        f.startswith("analysis/") or f.startswith("movies/") or f.startswith("data/")
        or f.startswith("assets/shaders/")
        or f == "assets/prepared_movies_manifest.json"
    )]
    bucket = {
        "analysis": sum(1 for f in extras if f.startswith("analysis/")),
        "movies": sum(1 for f in extras if f.startswith("movies/")),
        "data": sum(1 for f in extras if f.startswith("data/")),
        "assets": sum(1 for f in extras if f.startswith("assets/")),
    }
    info["extras"] = {"count": len(extras), "buckets": bucket}
    info["assets"] = {"total": len(assets_files), "base": len(assets_files) - bucket["assets"]}
    checks.add("tree", "tree.extras_count_321", len(extras) == EXPECTED_EXTRAS,
               f"extras={len(extras)} want={EXPECTED_EXTRAS} buckets={bucket}")
    checks.add("tree", "tree.extras_buckets", bucket == EXTRAS_PREFIX_COUNTS,
               f"buckets={bucket} want={EXTRAS_PREFIX_COUNTS}")
    checks.add("tree", "tree.assets_total_104_base_96",
               len(assets_files) == EXPECTED_ASSETS_TOTAL_FILES
               and (len(assets_files) - bucket["assets"]) == EXPECTED_ASSET_FILES,
               f"assets={len(assets_files)} base={len(assets_files) - bucket['assets']} "
               f"want 104/96")
    checks.add("tree", "tree.shaders_7_in_extras", len(shader_files) == 7,
               f"shader files={len(shader_files)}")
    info["base_top_level"] = sorted(f for f in staged_required if f not in set(extras))

    # boot files
    boot_info = {}
    for rel, size, sha in BOOT_FILES:
        p = tree / rel
        if not p.is_file():
            boot_info[rel] = None
            checks.add("boot", f"boot.pin.{rel}", False, f"missing {rel}")
            continue
        data = p.read_bytes()
        got = sha256_bytes(data)
        boot_info[rel] = {"bytes": len(data), "sha256": got}
        checks.add("boot", f"boot.pin.{rel}", len(data) == size and got == sha,
                   f"bytes={len(data)} (want {size}) sha={got} (want {sha})")
    info["boot_files"] = boot_info
    # movie loose payload count (85 mp4 files under movies/)
    mp4s = [f for f in files if f.startswith("movies/") and f.endswith(".mp4")]
    info["movies_mp4_count"] = len(mp4s)
    checks.add("movies", "movies.loose_mp4_85", len(mp4s) == MOVIE_COUNT,
               f"movies/*.mp4 count={len(mp4s)} want={MOVIE_COUNT}")
    # base assets presence
    for need in ("assets/manifest.json", "eboot.bin", "sce_module/libc.prx",
                 "sce_module/libSceFios2.prx"):
        checks.add("tree", f"tree.required_base.{need}", (tree / need).is_file(),
                   f"present={(tree / need).is_file()}")

    info["shaders"] = audit_shaders_tree(checks, tree)
    info["movie_manifest"] = audit_movie_manifest(checks, tree, expect_movie_shas)

    # embedded eboot + ELF
    eboot_path = tree / "eboot.bin"
    if not eboot_path.is_file():
        checks.add("eboot", "eboot.present", False, f"missing {eboot_path}")
        eboot_data = None
        eboot_sha = None
    else:
        eboot_data = eboot_path.read_bytes()
        eboot_sha = sha256_bytes(eboot_data)
    info["eboot"] = None
    info["elf"] = None
    info["_eboot_bytes"] = eboot_data
    info["_eboot_sha256"] = eboot_sha
    # candidate ELF: explicit --elf, else bundled elf next to tree if present
    candidate_elf_data = None
    candidate_elf_source = None
    if elf_path is not None and Path(elf_path).is_file():
        candidate_elf_data = Path(elf_path).read_bytes()
        candidate_elf_source = str(elf_path)
    if candidate_elf_data is None:
        for probe in (tree.parent / "drunken_goddess.elf", tree / "drunken_goddess.elf"):
            if probe.is_file():
                candidate_elf_data = probe.read_bytes()
                candidate_elf_source = str(probe)
                break
    info["candidate_elf_source"] = candidate_elf_source
    elf_audit = None
    if candidate_elf_data is None:
        checks.add("elf", "elf.supplied", False,
                   "no candidate ELF supplied (--elf or sibling drunken_goddess.elf); "
                   "embedded-ELF identity cannot be proven")
    else:
        elf_sha = sha256_bytes(candidate_elf_data)
        elf_audit = audit_elf_bytes(checks, candidate_elf_data, elf_sha,
                                    expect_elf_shas, allow_elf_shas, allow_missing_symbol)
        info["elf"] = elf_audit["info"] if elf_audit else None
    if eboot_data is not None:
        if elf_audit and elf_audit.get("elf"):
            e_info = audit_eboot_bytes(checks, eboot_data, eboot_sha,
                                       candidate_elf_data, elf_audit["elf"],
                                       create_fself, repro_mirror)
        else:
            e_info = audit_eboot_bytes(checks, eboot_data, eboot_sha, None, None,
                                       None, False)
        info["eboot"] = e_info
        info["_elf_parsed"] = elf_audit["elf"] if elf_audit else None

    # labels: prefer explicit/embedded files, else caller (PKG mode) fills later
    sfo_data = None
    icon_data = None
    if sfo_path and Path(sfo_path).is_file():
        sfo_data = Path(sfo_path).read_bytes()
    elif (tree / "sce_sys" / "param.sfo").is_file():
        sfo_data = (tree / "sce_sys" / "param.sfo").read_bytes()
    if icon_path and Path(icon_path).is_file():
        icon_data = Path(icon_path).read_bytes()
    elif (tree / "sce_sys" / "icon0.png").is_file():
        icon_data = (tree / "sce_sys" / "icon0.png").read_bytes()
    info["labels"] = audit_labels(checks, sfo_data, icon_data)
    info["_sfo_bytes"] = sfo_data
    info["_icon_bytes"] = icon_data

    info["_candidate_elf_bytes"] = candidate_elf_data
    info["_candidate_elf_sha256"] = sha256_bytes(candidate_elf_data) if candidate_elf_data else None
    return info


# --- PKG container audit --------------------------------------------------------

def pkgtool_env() -> dict:
    env = os.environ.copy()
    env["DOTNET_ROLL_FORWARD"] = "Major"
    env.setdefault("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")
    return env


def run_capture(cmd: list[str], env: dict | None = None, timeout: int = 300) -> tuple[int, str]:
    try:
        cp = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout,
                            encoding="utf-8", errors="replace")
        return cp.returncode, (cp.stdout or "") + (cp.stderr or "")
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or "") + (exc.stderr or "")
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        return 124, out + "\nTIMEOUT"


def parse_listentries(text: str) -> list[dict]:
    entries = []
    for line in text.splitlines():
        m = re.match(r"^0x([0-9A-Fa-f]+)\s+0x([0-9A-Fa-f]+)\s+([0-9A-Fa-f]+)\s+(\d+)\s+(\d+)?\s*([A-Z0-9_]+)\s*$", line)
        if m:
            entries.append({
                "offset": int(m.group(1), 16), "size": int(m.group(2), 16),
                "flags": m.group(3), "index": int(m.group(4)),
                "encrypted": bool(m.group(5)), "name": m.group(6),
            })
        else:
            m2 = re.match(r"^0x([0-9A-Fa-f]+)\s+0x([0-9A-Fa-f]+)\s+([0-9A-Fa-f]+)\s+(\d+)\s+([A-Z0-9_]+)\s*$", line)
            if m2:
                entries.append({
                    "offset": int(m2.group(1), 16), "size": int(m2.group(2), 16),
                    "flags": m2.group(3), "index": int(m2.group(4)),
                    "encrypted": False, "name": m2.group(5),
                })
    return entries


def audit_pkg_container(checks: Checks, pkg_path: Path, pkgtool: Path,
                        expect_pkg_sha: set[str], expect_pkg_bytes: int | None,
                        extract_dir: Path | None) -> dict:
    info: dict = {"path": str(pkg_path)}
    if not pkg_path.is_file():
        checks.add("pkg", "pkg.exists", False, f"missing {pkg_path}")
        return info
    size = pkg_path.stat().st_size
    name = pkg_path.name
    info["bytes"] = size
    info["name"] = name
    with pkg_path.open("rb") as fh:
        magic = fh.read(4)
    info["magic"] = magic.hex()
    checks.add("pkg", "pkg.magic_7f434e54", magic == PKG_MAGIC, f"magic={magic.hex()}")
    checks.add("pkg", "pkg.single_file_name",
               not re.search(r"\.part[-_]?[a-z]+$", name, re.I)
               and "TEST" not in name.upper() and "INTERIM" not in name.upper(),
               f"name={name}")
    sha = sha256_file(pkg_path)
    info["sha256"] = sha
    prefix = sha[:8]
    checks.add("pkg", "pkg.not_forbidden", prefix not in FORBIDDEN_PKG_PREFIXES,
               f"sha={sha} reason={FORBIDDEN_PKG_PREFIXES.get(prefix, 'ok')}")
    if expect_pkg_sha:
        checks.add("pkg", "pkg.expected_sha256", sha in expect_pkg_sha,
                   f"sha={sha} expected={sorted(expect_pkg_sha)}")
    if expect_pkg_bytes is not None:
        checks.add("pkg", "pkg.expected_bytes", size == expect_pkg_bytes,
                   f"bytes={size} expected={expect_pkg_bytes}")
    # also check for split sibling parts
    split_siblings = [p.name for p in pkg_path.parent.glob(pkg_path.name + ".part-*")]
    checks.add("pkg", "pkg.no_split_parts", not split_siblings,
               f"sibling parts={split_siblings}")

    env = pkgtool_env()
    rc, out = run_capture([str(pkgtool), "pkg_validate", str(pkg_path)], env=env, timeout=300)
    ok_n = len(re.findall(r"^\[OK\]", out, re.M))
    fail_n = len(re.findall(r"^\[FAIL\]", out, re.M))
    info["pkg_validate"] = {"exit_code": rc, "ok": ok_n, "fail": fail_n,
                            "tail": out[-500:]}
    checks.add("pkg", "pkg.pkgtool_validate_exit0", rc == 0, f"exit={rc}")
    checks.add("pkg", "pkg.pkgtool_validate_28_ok_0_fail", ok_n == 28 and fail_n == 0,
               f"[OK]={ok_n} [FAIL]={fail_n} (want 28/0)")
    rc2, out2 = run_capture([str(pkgtool), "pkg_listentries", str(pkg_path)], env=env, timeout=120)
    entries = parse_listentries(out2)
    names = [e["name"] for e in entries]
    info["pkg_listentries"] = {"exit_code": rc2, "entries": len(entries), "names": names}
    checks.add("pkg", "pkg.pkgtool_listentries_exit0", rc2 == 0, f"exit={rc2}")
    checks.add("pkg", "pkg.pkgtool_listentries_14", len(entries) == 14,
               f"entries={len(entries)} names={names}")
    checks.add("pkg", "pkg.pkgtool_listentries_param_icon",
               "PARAM_SFO" in names and "ICON0_PNG" in names, f"names={names}")
    # extraction
    if extract_dir is not None:
        extract_dir.mkdir(parents=True, exist_ok=True)
        rc3, out3 = run_capture(
            [str(pkgtool), "pkg_extract", str(pkg_path), str(extract_dir)],
            env=env, timeout=600,
        )
        info["pkg_extract"] = {"exit_code": rc3, "log_tail": out3[-400:]}
        checks.add("pkg", "pkg.pkgtool_extract_exit0", rc3 == 0, f"exit={rc3}")
        ur = extract_dir / "uroot"
        if not ur.is_dir():
            files = list(extract_dir.rglob("*"))
            info["pkg_extract"]["root_listing"] = [str(p.relative_to(extract_dir)) for p in files[:30]]
            checks.add("pkg", "pkg.pkgtool_extract_uroot_present", False,
                       f"no uroot under {extract_dir}")
        else:
            info["pkg_extract"]["uroot"] = str(ur)
        # extract PARAM_SFO + ICON0_PNG entries
        by_name = {e["name"]: e for e in entries}
        extracted_meta = {}
        for ename, outname in (("PARAM_SFO", "param.sfo"), ("ICON0_PNG", "icon0.png")):
            ent = by_name.get(ename)
            if not ent:
                continue
            dest = extract_dir / ("__entry_" + outname)
            rce, oute = run_capture(
                [str(pkgtool), "pkg_extractentry", str(pkg_path), str(ent["index"]), str(dest)],
                env=env, timeout=120,
            )
            extracted_meta[ename] = {
                "index": ent["index"], "exit_code": rce, "exists": dest.is_file(),
                "bytes": dest.stat().st_size if dest.is_file() else None,
                "sha256": sha256_file(dest) if dest.is_file() else None,
            }
            if rce != 0 or not dest.is_file():
                checks.add("pkg", f"pkg.extract_entry.{ename}", False,
                           f"extractentry index={ent['index']} exit={rce} out={oute[-200:]}")
            else:
                checks.add("pkg", f"pkg.extract_entry.{ename}", True,
                           f"index={ent['index']} bytes={extracted_meta[ename]['bytes']} "
                           f"sha={extracted_meta[ename]['sha256']}")
            # verify extracted entry bytes match entry size/hash from PKG header? record
        info["pkg_extract"]["entries"] = extracted_meta
    return info


# --- build-info / package-report cross-checks -----------------------------------

def parse_kv_file(path: Path) -> dict:
    out = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def audit_build_metadata(checks: Checks, build_info: Path | None, report: Path | None,
                         pkg_info: dict, tree_info: dict) -> dict:
    out: dict = {}
    elf_info = tree_info.get("elf") or {}
    eboot_info = tree_info.get("eboot") or {}
    movie_info = tree_info.get("movie_manifest") or {}
    actual_elf_sha = (tree_info.get("_candidate_elf_sha256") or "")
    actual_eboot_sha = (tree_info.get("_eboot_sha256") or "")
    if build_info is not None:
        if not build_info.is_file():
            checks.add("metadata", "metadata.build_info_exists", False, f"missing {build_info}")
        else:
            kv = parse_kv_file(build_info)
            out["build_info"] = {k: kv.get(k) for k in (
                "elf_bytes", "elf_sha256", "eboot_bytes", "eboot_sha256", "oelf_sha256",
                "pkg_bytes", "pkg_sha256", "packaging", "split_release", "shader_dir",
                "prepared_movies_manifest", "prepared_movies_manifest_sha256",
                "extra_file_count", "extra_file_list_count", "extra_asset_file_count",
                "staging_file_count", "asset_file_count")}
            checks.add("metadata", "metadata.build_info.elf_sha_matches_embedded",
                       kv.get("elf_sha256") == actual_elf_sha,
                       f"build-info={kv.get('elf_sha256')} actual={actual_elf_sha}")
            checks.add("metadata", "metadata.build_info.eboot_sha_matches_embedded",
                       kv.get("eboot_sha256") == actual_eboot_sha,
                       f"build-info={kv.get('eboot_sha256')} actual={actual_eboot_sha}")
            if pkg_info.get("sha256"):
                checks.add("metadata", "metadata.build_info.pkg_sha_matches",
                           kv.get("pkg_sha256") == pkg_info.get("sha256"),
                           f"build-info={kv.get('pkg_sha256')} actual={pkg_info.get('sha256')}")
                checks.add("metadata", "metadata.build_info.pkg_bytes_matches",
                           str(kv.get("pkg_bytes")) == str(pkg_info.get("bytes")),
                           f"build-info={kv.get('pkg_bytes')} actual={pkg_info.get('bytes')}")
            checks.add("metadata", "metadata.build_info.packaging_ok",
                       str(kv.get("packaging")) == "ok", f"packaging={kv.get('packaging')}")
            checks.add("metadata", "metadata.build_info.split_release_0",
                       str(kv.get("split_release")) == "0", f"split_release={kv.get('split_release')}")
            extra_count = kv.get("extra_file_count")
            checks.add("metadata", "metadata.build_info.extra_file_count_321",
                       str(extra_count) == "321",
                       f"extra_file_count={extra_count} extra_file_list_count="
                       f"{kv.get('extra_file_list_count')} extra_asset_file_count={kv.get('extra_asset_file_count')}")
            prep_sha = kv.get("prepared_movies_manifest_sha256")
            checks.add("metadata", "metadata.build_info.manifest_sha_matches_staged",
                       prep_sha == movie_info.get("staged_sha256"),
                       f"build-info={prep_sha} staged={movie_info.get('staged_sha256')}")
    if report is not None:
        if not report.is_file():
            checks.add("metadata", "metadata.package_report_exists", False, f"missing {report}")
        else:
            try:
                r = json.loads(report.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                checks.add("metadata", "metadata.package_report_parse", False, str(exc))
                r = None
            if r is not None:
                app = r.get("app") or {}
                st = r.get("staging") or {}
                val = r.get("validation") or {}
                out["package_report"] = {
                    "status": r.get("status"), "mode": r.get("mode"),
                    "extra_asset_file_count": r.get("extra_asset_file_count"),
                    "staging_file_count": st.get("file_count"),
                    "asset_file_count": st.get("asset_file_count"),
                    "app.elf.sha256": (app.get("elf") or {}).get("sha256"),
                    "app.eboot.sha256": (app.get("eboot") or {}).get("sha256"),
                }
                checks.add("metadata", "metadata.report.status_ok_mode_full",
                           r.get("status") == "ok" and r.get("mode") == "full",
                           f"status={r.get('status')} mode={r.get('mode')}")
                checks.add("metadata", "metadata.report.elf_sha_matches_embedded",
                           (app.get("elf") or {}).get("sha256") == actual_elf_sha,
                           f"report={(app.get('elf') or {}).get('sha256')} actual={actual_elf_sha}")
                checks.add("metadata", "metadata.report.eboot_sha_matches_embedded",
                           (app.get("eboot") or {}).get("sha256") == actual_eboot_sha,
                           f"report={(app.get('eboot') or {}).get('sha256')} actual={actual_eboot_sha}")
                checks.add("metadata", "metadata.report.staging_423_assets_96_extras_321",
                           st.get("file_count") == 423 and st.get("asset_file_count") == 96
                           and st.get("extra_asset_file_count") == 321
                           and st.get("extra_asset_total_bytes") == 191388946,
                           f"files={st.get('file_count')} assets={st.get('asset_file_count')} "
                           f"extras={st.get('extra_asset_file_count')} "
                           f"extra_bytes={st.get('extra_asset_total_bytes')}")
                pv = val.get("pkg_validate") or {}
                pe = val.get("pkg_extract") or {}
                pl = val.get("pkg_listentries") or {}
                checks.add("metadata", "metadata.report.validation_ok",
                           pv.get("exit_code") == 0 and pv.get("ok_checks") == 28
                           and pv.get("fail_checks") == 0 and pe.get("exit_code") == 0
                           and pe.get("checked_files") == 421 and pe.get("matched_files") == 421
                           and not pe.get("mismatches") and pl.get("entries") == 14,
                           f"validate={pv.get('ok_checks')}/{pv.get('fail_checks')} "
                           f"extract={pe.get('matched_files')}/{pe.get('checked_files')} "
                           f"listentries={pl.get('entries')}")
                metadata = r.get("metadata") or {}
                checks.add("metadata", "metadata.report.metadata_matches",
                           metadata.get("content_id") == EXPECTED_METADATA["CONTENT_ID"]
                           and metadata.get("title_id") == EXPECTED_METADATA["TITLE_ID"]
                           and metadata.get("title") == EXPECTED_METADATA["TITLE"]
                           and metadata.get("version") == "1.00",
                           f"metadata={metadata}")
    return out


# --- CLI -------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--pkg", help="single-file final PKG to validate/extract/audit")
    src.add_argument("--tree", help="extracted uroot or staging directory to audit")
    p.add_argument("--pkgtool", help="path to PkgTool.Core.exe (required with --pkg)")
    p.add_argument("--create-fself", help="path to OpenOrbis create-fself executable")
    p.add_argument("--elf", help="candidate final ELF file (for SELF embedded-ELF proof)")
    p.add_argument("--build-info", help="build-info.txt from the build output dir")
    p.add_argument("--package-report", help="package-report.json from the build output dir")
    p.add_argument("--param-sfo", help="param.sfo path (tree mode without it in tree)")
    p.add_argument("--icon0", help="icon0.png path (tree mode without it in tree)")
    p.add_argument("--expect-pkg-sha256", action="append", default=[],
                   help="required PKG sha256 (repeatable)")
    p.add_argument("--expect-pkg-bytes", type=int, help="required PKG byte size")
    p.add_argument("--expect-elf-sha256", action="append", default=[],
                   help="declared canonical final ELF sha256 (repeatable)")
    p.add_argument("--allow-elf-sha256", action="append", default=[],
                   help="additional allowed ELF sha256 (repeatable)")
    p.add_argument("--expect-movie-manifest-sha256", action="append", default=[],
                   help="additional allowed uniform720 manifest sha256 (repeatable)")
    p.add_argument("--extract-dir", help="directory for PkgTool pkg_extract (kept; default temp)")
    p.add_argument("--repro-mirror", action="store_true",
                   help="allow create-fself reproduction to materialise the embedded -in path "
                        "temporarily (removed afterwards)")
    p.add_argument("--allow-missing-symbol", action="store_true",
                   help="do not fail if default_ps4_shader_dir symbol is absent (stripped ELF)")
    p.add_argument("--json", help="write JSON evidence to this path")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    checks = Checks()
    evidence: dict = {
        "schema": SCHEMA, "task": TASK, "agent": AGENT, "generated_utc": utc_now(),
        "command": " ".join(sys.argv), "mode": "pkg" if args.pkg else "tree",
    }
    expect_elf_shas = set(args.expect_elf_sha256 or [])
    allow_elf_shas = set(args.allow_elf_sha256 or [])
    expect_movie_shas = set(args.expect_movie_manifest_sha256 or [])
    create_fself = Path(args.create_fself) if args.create_fself else None
    elf_path = Path(args.elf) if args.elf else None
    temp_extract = None
    try:
        if args.pkg:
            if not args.pkgtool:
                print("error: --pkgtool is required with --pkg", file=sys.stderr)
                return 2
            pkg_path = Path(args.pkg)
            extract_dir = Path(args.extract_dir) if args.extract_dir else Path(
                tempfile.mkdtemp(prefix="dg54_pkg_extract_"))
            if not args.extract_dir:
                temp_extract = extract_dir
            pkg_info = audit_pkg_container(
                checks, pkg_path, Path(args.pkgtool),
                set(args.expect_pkg_sha256 or []), args.expect_pkg_bytes, extract_dir,
            )
            evidence["pkg"] = pkg_info
            uroot = extract_dir / "uroot"
            if not uroot.is_dir():
                checks.add("tree", "tree.uroot_present_after_extract", False,
                           f"expected {uroot}")
                tree_info = {}
            else:
                tree_info = audit_tree(
                    checks, uroot, "extract", expect_elf_shas, allow_elf_shas,
                    expect_movie_shas, create_fself, args.repro_mirror,
                    args.param_sfo, args.icon0, args.allow_missing_symbol,
                    elf_path,
                )
                # override/extract param.sfo + icon0 from PKG entries if not
                # supplied by the extracted uroot (sce_sys/param.sfo and
                # sce_sys/icon0.png are PKG header entries, not files in uroot)
                meta = (pkg_info.get("pkg_extract") or {}).get("entries") or {}
                sfo_data = tree_info.get("_sfo_bytes")
                icon_data = tree_info.get("_icon_bytes")
                if sfo_data is None and meta.get("PARAM_SFO", {}).get("exists"):
                    sfo_data = (extract_dir / "__entry_param.sfo").read_bytes()
                if icon_data is None and meta.get("ICON0_PNG", {}).get("exists"):
                    icon_data = (extract_dir / "__entry_icon0.png").read_bytes()
                if sfo_data is not tree_info.get("_sfo_bytes") or icon_data is not tree_info.get("_icon_bytes"):
                    # replace placeholder label checks with the real evaluation
                    checks.items = [c for c in checks.items if c["group"] != "labels"]
                    tree_info["labels"] = audit_labels(checks, sfo_data, icon_data)
                    tree_info["_sfo_bytes"] = sfo_data
                    tree_info["_icon_bytes"] = icon_data
                evidence["tree"] = {k: v for k, v in tree_info.items() if not k.startswith("_")}
                evidence["tree"]["rel_files_count"] = len(rel_files(uroot))
        else:
            tree_info = audit_tree(
                checks, Path(args.tree), "tree", expect_elf_shas, allow_elf_shas,
                expect_movie_shas, create_fself, args.repro_mirror,
                args.param_sfo, args.icon0, args.allow_missing_symbol,
                elf_path,
            )
            pkg_info = {}
            evidence["tree"] = {k: v for k, v in tree_info.items() if not k.startswith("_")}
        if args.build_info or args.package_report:
            evidence["metadata_checks"] = audit_build_metadata(
                checks,
                Path(args.build_info) if args.build_info else None,
                Path(args.package_report) if args.package_report else None,
                pkg_info, tree_info,
            )
    finally:
        if temp_extract is not None:
            shutil.rmtree(temp_extract, ignore_errors=True)

    failed = checks.failed()
    evidence["checks"] = checks.items
    evidence["summary"] = {
        "passed": len(checks.passed()),
        "failed": len(failed),
        "warnings": len([c for c in checks.items if not c["ok"] and c["severity"] == "warn"]),
        "verdict": "PASS" if not failed else "FAIL",
    }
    evidence["failed_checks"] = [c for c in failed]

    # console summary (ASCII)
    print(f"agent-54 P93-19 embedded ELF/shader audit: {evidence['summary']['verdict']} "
          f"({evidence['summary']['passed']} pass, {evidence['summary']['failed']} fail, "
          f"{evidence['summary']['warnings']} warn)")
    for group in ("pkg", "elf", "eboot", "shaders", "movies", "boot", "labels",
                  "tree", "metadata"):
        g_items = [c for c in checks.items if c["group"] == group]
        if not g_items:
            continue
        gf = [c for c in g_items if not c["ok"] and c["severity"] == "error"]
        gw = [c for c in g_items if not c["ok"] and c["severity"] == "warn"]
        print(f"  [{group}] {len(g_items) - len(gf) - len(gw)}/{len(g_items)} ok"
              f"{' FAIL=' + str(len(gf)) if gf else ''}{' WARN=' + str(len(gw)) if gw else ''}")
        for c in gf + gw:
            print(f"    FAIL[{c['name']}]: {c['detail']}")
    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
