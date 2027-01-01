#!/usr/bin/env python3
"""Agent-60 independent fail-closed verifier for the canonical p93 v2.1 single-file PKG.

Canonical artifact (built by agent-44, uploaded by agent-25):
  IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
  bytes  2,784,952,320
  sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
  md5    2ff15c6578807a96f54cb398f18ca41a

Why fail-closed
---------------
* The user-crash interim PKG (sha256 6c411665...) and the earlier bad-ELF
  PKGs (ELF be81fbd2 / d6942f9a / ...) carried a host-mangled default shader
  directory string "C:/Program Files/Git/app0/assets/shaders" instead of the
  console path "/app0/assets/shaders" (GNM shader load fails in prepareTitle).
  The interim PKG additionally lacked the three /app0 boot files
  (blueprint_probe.json, title.json, video_inventory.json -> AssetMissing
  Boot.umap).
* A plain substring count of "/app0/assets/shaders" is FOOLED by the mangled
  string, because the host prefix still contains "/app0/assets/shaders".
  This verifier therefore requires the token to be NUL-bounded on BOTH sides,
  requires plain_count == nulwrapped_count == 1, bans "Program Files" and
  bans any drive-letter path token except the exact create-fself "-in" path
  that create-fself records inside the eboot (see EBOOT_CREATE_FSELF_INPUT).
* The eboot is fSELF, not the ELF: create-fself rewrites the embedded ELF
  header/phdr area and the last PT_LOAD tail (the ELF's trailing ORBI block
  area).  Instead of trusting the eboot file hash alone, this verifier parses
  the canonical ELF's PT_LOAD segments and proves each segment is embedded
  byte-for-byte in the eboot (LOAD 0..2 full, LOAD 3 first 0x4000 bytes plus
  the shifted ORBI block at +0x4020, which is the create-fself fSELF metadata).

Exit codes: 0 = all checks PASS, 2 = at least one FAIL or runtime error.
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
import time
from pathlib import Path

SCHEMA = "dgps4.p93.agent60.canonical_v21_verification.v1"

# --------------------------------------------------------------------------
# Pinned expectations (canonical artifact built by a44 from source 5ad3c14a)
# --------------------------------------------------------------------------
PKG_FILENAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PKG_BYTES = 2784952320
PKG_SHA256 = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
PKG_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
PKG_MAGIC = "7f434e54"
PKG_DIRTY_NAME_TOKENS = ("test", "incomplete", "interim", "part", "split", "draft")

ELF_BYTES = 8561560
ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
ELF_MAGIC = "7f454c46"
ELF_E_TYPE = 3       # ET_DYN (PIE)
ELF_E_MACHINE = 62   # EM_X86_64
ELF_PT_LOAD_COUNT = 4

EBOOT_BYTES = 6904240
EBOOT_SHA256 = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_MAGIC = "4f153d1d"
# create-fself records its -in path inside the eboot; this is the ONLY
# drive-letter token allowed in the eboot (and none are allowed in the ELF).
EBOOT_CREATE_FSELF_INPUT = (
    "C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf"
)
# PT_LOAD[3] tail in the ELF starts with the trailing ORBI block; create-fself
# moves it +0x20 inside the fSELF and rewrites the remainder as fSELF metadata.
EMBED_LAST_SEG_PREFIX = 0x4000
EMBED_LAST_SEG_ORBI_SHIFT = 0x20
ORBI_BLOCK_MAGIC = bytes.fromhex("5000000000000000") + b"ORBI"

SHADER_TOKEN = b"/app0/assets/shaders"
SHADER_DIR_ENV = b"DG_PS4_SHADER_DIR"

EXTRACT_FILE_COUNT = 422
PREFIX_COUNTS = {
    "analysis": 184,
    "assets": 104,
    "data": 43,
    "eboot.bin": 1,
    "movies": 86,
    "sce_module": 2,
    "sce_sys": 2,
}

EXPECTED_PAYLOAD_TSV = "expected_payload_417.tsv"
EXPECTED_PAYLOAD_SHA256 = (
    "b31a4dd3f9e65347caec677566e46871f5be708b3731d3924cac2feb4ed33caf"
)
PAYLOAD_FILE_COUNT = 417
PAYLOAD_TOTAL_BYTES = 2755710417
EXTRAS_FILE_COUNT = 321
EXTRAS_TOTAL_BYTES = 191388946

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        119926,
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457,
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    ),
    "analysis/video/video_inventory.json": (
        491557,
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    ),
}

SUPPORT_PINS = {
    "sce_sys/keystone": (
        96,
        "d09eb8ab5f3b700164fc8ad85c54c2acbad71244e942aeedf7e3e7eb56408aac",
    ),
    "sce_sys/about/right.sprx": (
        102864,
        "e3416f9c6152276b494982baf7b65ebcd8052274ffc42f95a776318022842b64",
    ),
    "sce_module/libc.prx": (
        52800,
        "39ad53672bb0b14895f8465eb1619478ab935f5afe5dbf69c15f02cfc0a75ce6",
    ),
    "sce_module/libSceFios2.prx": (
        52816,
        "3f8236c5996cf8e9917b8d27706d9743f6603d89de3b9859eacbb9f466b19c01",
    ),
}

SHADER_PINS = {
    "clear.frag.sb": (
        240,
        "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630",
    ),
    "dg_2d.frag.sb": (
        340,
        "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192",
    ),
    "dg_2d.vert.sb": (
        228,
        "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d",
    ),
    "dg_scene3d.frag.sb": (
        384,
        "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb",
    ),
    "dg_scene3d.vert.sb": (
        308,
        "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3",
    ),
    "tri_static.frag.sb": (
        248,
        "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f",
    ),
    "tri_static.vert.sb": (
        304,
        "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c",
    ),
}

MANIFEST_SHA256 = (
    "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
)
MANIFEST_BYTES = 292017
MANIFEST_COPIES = (
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)
MANIFEST_PACK_DIGEST = (
    "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
)
MANIFEST_MOVIE_COUNT = 85

BUNDLE_MANIFEST_SHA256 = (
    "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
)
BUNDLE_MANIFEST_BYTES = 1131680
BUNDLE_PACK_COUNT = 10
BUNDLE_ENTRY_COUNT = 2681
BUNDLE_LOOSE_COUNT = 85
BUNDLE_PACK_BYTES = 2444803422
BUNDLE_LOOSE_BYTES = 118386369
BUNDLE_TOTAL_BYTES = 2563189791
BUNDLE_BUDGET_BYTES = 2684354560
BUNDLE_HEADROOM_BYTES = 121164769
BUNDLE_BUILD_ID = "game-bundle-v2"

# Fixed OpenOrbis PkgTool.Core invocation environment (same as the build).
PKGTOOL_ENV_EXTRA = {
    "DOTNET_ROLL_FORWARD": "Major",
    "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1",
}

CONTROL_NAMES = (
    "d6942f9a.elf",
    "d6942f9a.eboot.bin",
    "be81fbd2.elf",
    "be81fbd2.eboot.bin",
)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
class VerifyError(Exception):
    """Raised by unit-level helpers on a hard violation."""


class Checker:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, name: str, ok: bool, detail: object = "") -> bool:
        self.items.append({"name": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    def eq(self, name: str, got: object, want: object) -> bool:
        return self.add(name, got == want, f"got={got!r} want={want!r}")

    @property
    def passed(self) -> int:
        return sum(1 for i in self.items if i["ok"])

    @property
    def failed(self) -> int:
        return sum(1 for i in self.items if not i["ok"])

    def failures(self) -> list[dict]:
        return [i for i in self.items if not i["ok"]]


def file_digests(path: Path) -> dict:
    """Stream a file once, returning bytes/sha256/md5 and first-4-byte magic."""
    h256 = hashlib.sha256()
    h5 = hashlib.md5()
    size = 0
    magic = b""
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(8 * 1024 * 1024)
            if not chunk:
                break
            if not magic:
                magic = chunk[:4]
            size += len(chunk)
            h256.update(chunk)
            h5.update(chunk)
    return {
        "bytes": size,
        "sha256": h256.hexdigest(),
        "md5": h5.hexdigest(),
        "magic": magic.hex(),
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------
# Host-path token scan (fail-closed core)
# --------------------------------------------------------------------------
# A drive-letter path-like token: letter + ':' + slash/backslash + a path
# character.  This deliberately skips machine-code coincidences like the
# 2-byte "F:\" opcodes seen in the canonical ELF, while still catching every
# real host path (which always continues with a path character).
DRIVE_PATH_RE = re.compile(rb"[A-Za-z]:[/\\][A-Za-z0-9_.]")
MAX_DRIVE_TOKEN = 512


def extract_drive_tokens(data: bytes) -> list[dict]:
    out: list[dict] = []
    for m in DRIVE_PATH_RE.finditer(data):
        start = m.start()
        end = data.find(b"\x00", start)
        if end < 0 or end - start > MAX_DRIVE_TOKEN:
            end = min(len(data), start + 96)
        raw = data[start:end]
        out.append(
            {
                "offset": start,
                "offset_hex": hex(start),
                "text": raw.decode("ascii", "backslashreplace"),
                "bytes_hex": raw[:120].hex(),
            }
        )
    return out


def scan_binary_tokens(data: bytes, role: str) -> dict:
    """Role-aware token scan. role is 'elf' or 'eboot'."""
    shader_positions = [m.start() for m in re.finditer(re.escape(SHADER_TOKEN), data)]
    nul_bounded = []
    for pos in shader_positions:
        left_ok = pos > 0 and data[pos - 1] == 0
        end = pos + len(SHADER_TOKEN)
        right_ok = end < len(data) and data[end] == 0
        if left_ok and right_ok:
            nul_bounded.append(pos)
    return {
        "role": role,
        "bytes": len(data),
        "program_files_count": data.count(b"Program Files"),
        "git_app0_count": data.count(b"Git/app0"),
        "shader_token_plain_count": len(shader_positions),
        "shader_token_nulwrapped_count": data.count(
            b"\x00" + SHADER_TOKEN + b"\x00"
        ),
        "shader_token_nul_bounded_count": len(nul_bounded),
        "shader_token_positions": [hex(p) for p in shader_positions],
        "dg_ps4_shader_dir_env_count": data.count(SHADER_DIR_ENV),
        "drive_tokens": extract_drive_tokens(data),
    }


def token_violations(scan: dict) -> list[str]:
    """Return the list of fail-closed violations for an ELF or eboot scan."""
    role = scan["role"]
    v: list[str] = []
    if role not in ("elf", "eboot"):
        return [f"unknown role {role!r}"]
    if scan["program_files_count"] != 0:
        v.append(f"'Program Files' present {scan['program_files_count']}x")
    if scan["git_app0_count"] != 0:
        v.append(f"'Git/app0' present {scan['git_app0_count']}x")
    if scan["shader_token_plain_count"] != 1:
        v.append(
            "plain '/app0/assets/shaders' count "
            f"{scan['shader_token_plain_count']} != 1"
        )
    if scan["shader_token_nulwrapped_count"] != 1:
        v.append(
            "NUL-wrapped '/app0/assets/shaders' count "
            f"{scan['shader_token_nulwrapped_count']} != 1"
        )
    if scan["shader_token_nul_bounded_count"] != 1:
        v.append(
            "NUL-bounded '/app0/assets/shaders' count "
            f"{scan['shader_token_nul_bounded_count']} != 1"
        )
    if scan["dg_ps4_shader_dir_env_count"] < 1:
        v.append("DG_PS4_SHADER_DIR env name missing")
    drive_texts = [t["text"] for t in scan["drive_tokens"]]
    if role == "elf":
        if drive_texts:
            v.append(f"drive-letter path tokens in ELF: {drive_texts[:4]!r}")
    else:
        if drive_texts != [EBOOT_CREATE_FSELF_INPUT]:
            v.append(
                "eboot drive tokens != [create-fself -in path]: "
                f"{drive_texts[:4]!r}"
            )
    return v


# --------------------------------------------------------------------------
# ELF / eboot embedded proof
# --------------------------------------------------------------------------
def parse_elf64_loads(data: bytes) -> list[dict]:
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise VerifyError("not an ELF file")
    if data[4] != 2 or data[5] != 1:  # ELFCLASS64, ELFDATA2LSB
        raise VerifyError("not a 64-bit little-endian ELF")
    e_type = struct.unpack_from("<H", data, 0x10)[0]
    e_machine = struct.unpack_from("<H", data, 0x12)[0]
    e_phoff = struct.unpack_from("<Q", data, 0x20)[0]
    e_phentsize = struct.unpack_from("<H", data, 0x36)[0]
    e_phnum = struct.unpack_from("<H", data, 0x38)[0]
    loads: list[dict] = []
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = (
            struct.unpack_from("<IIQQQQQQ", data, off)
        )
        if p_type == 1 and p_filesz > 0:
            loads.append(
                {
                    "index": i,
                    "offset": p_offset,
                    "filesz": p_filesz,
                    "vaddr": p_vaddr,
                    "flags": p_flags,
                }
            )
    return loads


def _find_unique_probe(
    elf: bytes, eboot: bytes, seg: dict
) -> tuple[int, int, int]:
    """Locate a PT_LOAD segment in eboot via a unique 64-byte non-zero probe.

    Returns (probe_rel, probe_eboot_pos, eboot_segment_start).
    """
    off = seg["offset"]
    filesz = seg["filesz"]
    candidates = [0, 64, 256, filesz // 4, filesz // 2, filesz - 192, filesz - 64]
    for pr in candidates:
        if pr < 0 or pr + 64 > filesz:
            continue
        probe = elf[off + pr : off + pr + 64]
        if not probe.strip(b"\x00"):
            continue
        if eboot.count(probe) != 1:
            continue
        pos = eboot.find(probe)
        start = pos - pr
        if start < 0:
            continue
        return pr, pos, start
    raise VerifyError(
        f"no unique probe found in eboot for ELF PT_LOAD@{off:#x} len {filesz}"
    )


def verify_embedded_elf(elf: bytes, eboot: bytes) -> dict:
    """Prove every PT_LOAD segment of the ELF is embedded in the fSELF eboot.

    Raises VerifyError on any mismatch.  Returns a structured proof.
    """
    loads = parse_elf64_loads(elf)
    if len(loads) != ELF_PT_LOAD_COUNT:
        raise VerifyError(
            f"ELF has {len(loads)} file-backed PT_LOAD segments, "
            f"expected {ELF_PT_LOAD_COUNT}"
        )
    segments: list[dict] = []
    for idx, seg in enumerate(loads):
        off, filesz = seg["offset"], seg["filesz"]
        pr, pos, e_start = _find_unique_probe(elf, eboot, seg)
        if e_start + filesz > len(eboot):
            raise VerifyError(
                f"PT_LOAD[{idx}] at eboot {e_start:#x}+{filesz} exceeds eboot size"
            )
        seg_bytes = elf[off : off + filesz]
        eb_bytes = eboot[e_start : e_start + filesz]
        if idx < len(loads) - 1:
            if seg_bytes != eb_bytes:
                first = next(
                    k for k in range(filesz) if seg_bytes[k] != eb_bytes[k]
                )
                raise VerifyError(
                    f"PT_LOAD[{idx}] mismatch at segment offset {first:#x}"
                )
            mode = "exact"
            matched = filesz
        else:
            # Last LOAD holds the trailing ORBI block at +0x4000 in the ELF;
            # create-fself re-emits it at +0x4020 inside the fSELF and replaces
            # the rest of the tail with fSELF metadata.
            prefix = min(EMBED_LAST_SEG_PREFIX, filesz)
            if seg_bytes[:prefix] != eb_bytes[:prefix]:
                first = next(
                    k for k in range(prefix) if seg_bytes[k] != eb_bytes[k]
                )
                raise VerifyError(
                    f"PT_LOAD[{idx}] prefix mismatch at segment offset {first:#x}"
                )
            elf_orbi = seg_bytes[prefix : prefix + len(ORBI_BLOCK_MAGIC)]
            if elf_orbi != ORBI_BLOCK_MAGIC:
                raise VerifyError(
                    f"PT_LOAD[{idx}] missing trailing ORBI block at +{prefix:#x}"
                )
            eb_orbi_pos = prefix + EMBED_LAST_SEG_ORBI_SHIFT
            seg_eb_orbi = eb_bytes[
                eb_orbi_pos : eb_orbi_pos + len(ORBI_BLOCK_MAGIC)
            ]
            if seg_eb_orbi != ORBI_BLOCK_MAGIC:
                raise VerifyError(
                    f"PT_LOAD[{idx}] ORBI block not re-emitted at +{eb_orbi_pos:#x}"
                )
            mode = "prefix+ORBI(+0x20)"
            matched = prefix + len(ORBI_BLOCK_MAGIC)
        segments.append(
            {
                "load_slot": idx,
                "elf_offset": off,
                "filesz": filesz,
                "eboot_offset": e_start,
                "delta": off - e_start,
                "probe_rel": pr,
                "mode": mode,
                "matched_bytes": matched,
            }
        )
    return {
        "segments": segments,
        "matched_bytes": sum(s["matched_bytes"] for s in segments),
        "elf_pt_load_total_bytes": sum(s["filesz"] for s in segments),
    }


# --------------------------------------------------------------------------
# PkgTool.Core integration
# --------------------------------------------------------------------------
def run_pkgtool_checked(pkgtool: Path, pkg: Path, extract_dir: Path) -> dict:
    """Run validate / listentries / extract and count lines from full stdout."""
    env = dict(os.environ)
    env.update(PKGTOOL_ENV_EXTRA)
    res: dict = {"pkgtool": str(pkgtool)}

    def _run(label: str, args: list[str], timeout: float) -> dict:
        t0 = time.time()
        try:
            proc = subprocess.run(
                [str(pkgtool)] + args,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
                errors="replace",
            )
            out = (proc.stdout or "") + (proc.stderr or "")
            rc = proc.returncode
        except subprocess.TimeoutExpired as exc:
            out = f"TIMEOUT after {timeout}s: {exc}"
            rc = -99
        lines = out.splitlines()
        return {
            "label": label,
            "args": args[1:],
            "rc": rc,
            "elapsed_seconds": round(time.time() - t0, 2),
            "output_tail": "\n".join(lines[-30:]),
            "output_size": len(out),
            "_lines": lines,
        }

    ver = _run("version", ["version"], 60.0)
    res["version"] = ver["_lines"][:4]
    val = _run("pkg_validate", ["pkg_validate", str(pkg)], 300.0)
    val["ok_lines"] = sum(1 for ln in val["_lines"] if "[OK]" in ln)
    val["fail_lines"] = sum(1 for ln in val["_lines"] if "[FAIL]" in ln)
    val.pop("_lines", None)
    res["validate"] = val
    lst = _run("pkg_listentries", ["pkg_listentries", str(pkg)], 120.0)
    lst["entry_lines"] = sum(
        1 for ln in lst["_lines"] if re.match(r"^\s*0x[0-9A-Fa-f]+\s", ln)
    )
    lst.pop("_lines", None)
    res["listentries"] = lst
    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    extract_dir.mkdir(parents=True, exist_ok=True)
    ext = _run(
        "pkg_extract", ["pkg_extract", str(pkg), str(extract_dir)], 1200.0
    )
    ext.pop("_lines", None)
    res["extract"] = ext
    return res


# --------------------------------------------------------------------------
# Payload checks on the extracted uroot
# --------------------------------------------------------------------------
def walk_rel_files(root: Path) -> list[str]:
    rels: list[str] = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            full = Path(dirpath) / fn
            rels.append(full.relative_to(root).as_posix())
    rels.sort()
    return rels


def load_expected_payload(tsv: Path, chk: Checker) -> list[tuple[str, int, str]]:
    raw = tsv.read_bytes()
    chk.add(
        "expected_payload_tsv_sha256_pinned",
        hashlib.sha256(raw).hexdigest() == EXPECTED_PAYLOAD_SHA256,
        f"sha256={hashlib.sha256(raw).hexdigest()}",
    )
    rows: list[tuple[str, int, str]] = []
    for line in raw.decode("utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != 3:
            raise VerifyError(f"bad expected payload row: {line!r}")
        rows.append((parts[0], int(parts[1]), parts[2]))
    return rows


def verify_payload(uroot: Path, script_dir: Path, chk: Checker) -> dict:
    details: dict = {}
    all_rels = walk_rel_files(uroot)
    chk.eq("extract_file_count_422", len(all_rels), EXTRACT_FILE_COUNT)
    top = {}
    for rel in all_rels:
        key = rel.split("/", 1)[0]
        top[key] = top.get(key, 0) + 1
    chk.eq("extracted_prefix_counts", top, PREFIX_COUNTS)

    expected = load_expected_payload(script_dir / EXPECTED_PAYLOAD_TSV, chk)
    chk.eq("payload_417_count", len(expected), PAYLOAD_FILE_COUNT)
    payload_rels = sorted(
        r
        for r in all_rels
        if r.split("/", 1)[0] in ("analysis", "assets", "data", "movies")
    )
    exp_names = [r[0] for r in expected]
    chk.eq("payload_417_file_set_exact", payload_rels, exp_names)
    mismatch: list[str] = []
    total = 0
    for rel, want_bytes, want_sha in expected:
        fp = uroot / rel
        if not fp.is_file():
            mismatch.append(f"missing:{rel}")
            continue
        size = fp.stat().st_size
        total += size
        got = sha256_file(fp)
        if size != want_bytes or got != want_sha:
            mismatch.append(f"{rel}: bytes={size}/{want_bytes} sha={got[:12]}/{want_sha[:12]}")
    chk.add(
        "payload_417_each_bytes_sha256",
        not mismatch,
        f"mismatches={len(mismatch)}" + (f" first={mismatch[:5]}" if mismatch else ""),
    )
    chk.eq("payload_417_total_bytes", total, PAYLOAD_TOTAL_BYTES)
    details["payload_total_bytes"] = total

    # Extras set: analysis/ + data/ + movies/ + assets/shaders/ + manifest
    extras = [
        r
        for r in payload_rels
        if r.startswith(("analysis/", "data/", "movies/"))
        or r.startswith("assets/shaders/")
        or r == "assets/prepared_movies_manifest.json"
    ]
    extras_bytes = sum((uroot / r).stat().st_size for r in extras)
    chk.eq("extras_321_count", len(extras), EXTRAS_FILE_COUNT)
    chk.eq("extras_321_total_bytes", extras_bytes, EXTRAS_TOTAL_BYTES)
    lines = "".join(
        f"{rel}\t{(uroot / rel).stat().st_size}\t{sha256_file(uroot / rel)}\n"
        for rel in extras
    )
    details["extras_catalog_a60"] = {
        "format": "sha256 over sorted ASCII lines 'relpath<TAB>bytes<TAB>sha256\\n'",
        "count": len(extras),
        "bytes": extras_bytes,
        "sha256": hashlib.sha256(lines.encode()).hexdigest(),
    }

    # Critical file pins
    for rel, (want_bytes, want_sha) in BOOT_PINS.items():
        fp = uroot / rel
        ok = (
            fp.is_file()
            and fp.stat().st_size == want_bytes
            and sha256_file(fp) == want_sha
        )
        chk.add(f"boot_pin:{rel}", ok, f"bytes={want_bytes} sha={want_sha[:12]}")
    for rel, (want_bytes, want_sha) in SUPPORT_PINS.items():
        fp = uroot / rel
        ok = (
            fp.is_file()
            and fp.stat().st_size == want_bytes
            and sha256_file(fp) == want_sha
        )
        chk.add(f"support_pin:{rel}", ok, f"bytes={want_bytes} sha={want_sha[:12]}")

    # Shaders
    shader_dir = uroot / "assets" / "shaders"
    got_shaders = sorted(p.name for p in shader_dir.iterdir() if p.is_file())
    chk.eq("shaders_7_set", got_shaders, sorted(SHADER_PINS))
    bad_shaders = []
    for name, (want_bytes, want_sha) in SHADER_PINS.items():
        fp = shader_dir / name
        if not fp.is_file() or fp.stat().st_size != want_bytes or sha256_file(fp) != want_sha:
            bad_shaders.append(name)
    chk.add("shaders_7_pinned_bytes_sha256", not bad_shaders, f"bad={bad_shaders}")
    shader_lines = "".join(
        f"{name}\t{(shader_dir / name).stat().st_size}\t{sha256_file(shader_dir / name)}\n"
        for name in sorted(SHADER_PINS)
    )
    details["shader_set_a60_sha256"] = hashlib.sha256(shader_lines.encode()).hexdigest()

    details.update(verify_manifest_and_bundle(uroot, chk))
    return details


def verify_manifest_and_bundle(uroot: Path, chk: Checker) -> dict:
    out: dict = {}
    copies = {}
    for rel in MANIFEST_COPIES:
        fp = uroot / rel
        copies[rel] = {
            "exists": fp.is_file(),
            "bytes": fp.stat().st_size if fp.is_file() else -1,
            "sha256": sha256_file(fp) if fp.is_file() else "",
        }
    ok_copies = all(
        c["bytes"] == MANIFEST_BYTES and c["sha256"] == MANIFEST_SHA256
        for c in copies.values()
    )
    chk.add("manifest_3_copies_pinned", ok_copies, copies)
    raw_manifests = [uroot / rel for rel in MANIFEST_COPIES]
    identical = all(
        p.is_file() and p.read_bytes() == raw_manifests[0].read_bytes()
        for p in raw_manifests
    ) if all(p.is_file() for p in raw_manifests) else False
    chk.add("manifest_3_copies_byte_identical", identical, "")
    if not (uroot / MANIFEST_COPIES[0]).is_file():
        return out

    m = json.loads((uroot / MANIFEST_COPIES[0]).read_text(encoding="utf-8"))
    videos = m.get("videos", [])
    summary = m.get("summary", {})
    chk.add(
        "manifest_schema_policy",
        m.get("schema") == "dgps4.prepared-movies.v1"
        and m.get("policy") == "uniform720"
        and m.get("task") == "e10",
        f"schema={m.get('schema')} policy={m.get('policy')} task={m.get('task')}",
    )
    chk.add(
        "manifest_85_uniform720",
        len(videos) == MANIFEST_MOVIE_COUNT
        and summary.get("output_resolutions") == {"1280x720": MANIFEST_MOVIE_COUNT}
        and summary.get("inputs") == MANIFEST_MOVIE_COUNT
        and summary.get("outputs") == MANIFEST_MOVIE_COUNT
        and summary.get("passed") == MANIFEST_MOVIE_COUNT
        and summary.get("failed") == 0
        and summary.get("actions") == {"transcode": MANIFEST_MOVIE_COUNT},
        f"n={len(videos)} resolutions={summary.get('output_resolutions')} "
        f"summary_failed={summary.get('failed')}",
    )
    per_video_errors: list[str] = []
    digest_lines: list[str] = []
    movie_errors: list[str] = []
    for i, v in enumerate(videos):
        if v.get("index") != i:
            per_video_errors.append(f"[{i}] index={v.get('index')}")
        o = v.get("output", {})
        if o.get("width") != 1280 or o.get("height") != 720:
            per_video_errors.append(f"[{i}] dims={o.get('width')}x{o.get('height')}")
        if o.get("video_codec") != "h264" or o.get("pix_fmt") != "yuv420p":
            per_video_errors.append(f"[{i}] codec={o.get('video_codec')}/{o.get('pix_fmt')}")
        want_rel = f"movies/movie_{i:02d}.mp4"
        if v.get("output_relpath") != want_rel:
            per_video_errors.append(f"[{i}] output_relpath={v.get('output_relpath')}")
        if v.get("app0_path") != f"/app0/movies/movie_{i:02d}.mp4":
            per_video_errors.append(f"[{i}] app0_path={v.get('app0_path')}")
        if v.get("action") != "transcode":
            per_video_errors.append(f"[{i}] action={v.get('action')}")
        if v.get("ok") is not True or v.get("errors"):
            per_video_errors.append(f"[{i}] ok={v.get('ok')} errors={v.get('errors')}")
        # Verify the actual payload bytes for both /app0/movies and the
        # bundle-loose assets/video mirror.
        for rel in (want_rel, f"assets/video/movie_{i:02d}.mp4"):
            fp = uroot / rel
            if (
                not fp.is_file()
                or fp.stat().st_size != o.get("bytes")
                or sha256_file(fp) != o.get("sha256")
            ):
                movie_errors.append(rel)
        digest_lines.append(
            f"{v.get('index')}\t{v.get('action')}\t"
            f"{v.get('input', {}).get('sha256')}\t{o.get('sha256')}\t{o.get('bytes')}\n"
        )
    chk.add(
        "manifest_per_video_contract",
        not per_video_errors,
        f"errors={len(per_video_errors)} {per_video_errors[:5]}",
    )
    chk.add(
        "manifest_movies_170_payloads_bytes_sha256",
        not movie_errors,
        f"bad={movie_errors[:5]}",
    )
    digest = hashlib.sha256("".join(digest_lines).encode()).hexdigest()
    chk.add(
        "manifest_pack_digest_recomputed",
        digest == MANIFEST_PACK_DIGEST
        and summary.get("pack_digest_sha256") == MANIFEST_PACK_DIGEST,
        f"recomputed={digest}",
    )
    out["manifest_pack_digest"] = digest

    # Bundle manifest (assets/manifest.json)
    bmp = uroot / "assets" / "manifest.json"
    bm_raw = bmp.read_bytes() if bmp.is_file() else b""
    chk.add(
        "bundle_manifest_sha256_bytes_pinned",
        len(bm_raw) == BUNDLE_MANIFEST_BYTES
        and hashlib.sha256(bm_raw).hexdigest() == BUNDLE_MANIFEST_SHA256,
        f"bytes={len(bm_raw)} sha={hashlib.sha256(bm_raw).hexdigest()[:16]}",
    )
    if not bm_raw:
        return out
    bm = json.loads(bm_raw)
    packs = bm.get("packs", [])
    entries = bm.get("entries", [])
    chk.add(
        "bundle_build_id_packs_entries",
        bm.get("build_id") == BUNDLE_BUILD_ID
        and len(packs) == BUNDLE_PACK_COUNT
        and len(entries) == BUNDLE_ENTRY_COUNT,
        f"build_id={bm.get('build_id')} packs={len(packs)} entries={len(entries)}",
    )
    pack_bad: list[str] = []
    pack_bytes = 0
    for p in packs:
        fp = uroot / "assets" / p["path"]
        if not fp.is_file():
            pack_bad.append(f"missing:{p['path']}")
            continue
        size = fp.stat().st_size
        pack_bytes += size
        if size != p.get("bytes") or sha256_file(fp) != p.get("sha256"):
            pack_bad.append(p["path"])
    chk.add("bundle_10_packs_verified", not pack_bad, f"bad={pack_bad}")
    chk.eq("bundle_pack_bytes", pack_bytes, BUNDLE_PACK_BYTES)

    loose = [e for e in entries if e.get("storage") == "loose"]
    loose_bad: list[str] = []
    loose_bytes = 0
    for e in loose:
        fp = uroot / "assets" / e["path"]
        if not fp.is_file():
            loose_bad.append(f"missing:{e['path']}")
            continue
        size = fp.stat().st_size
        loose_bytes += size
        if size != e.get("size") or sha256_file(fp) != e.get("sha256"):
            loose_bad.append(e["path"])
    chk.eq("bundle_loose_85_count", len(loose), BUNDLE_LOOSE_COUNT)
    chk.add("bundle_85_loose_verified", not loose_bad, f"bad={loose_bad[:5]}")
    chk.eq("bundle_loose_bytes", loose_bytes, BUNDLE_LOOSE_BYTES)
    total = pack_bytes + loose_bytes
    chk.add(
        "bundle_total_within_budget",
        total == BUNDLE_TOTAL_BYTES
        and total <= BUNDLE_BUDGET_BYTES
        and BUNDLE_BUDGET_BYTES - total == BUNDLE_HEADROOM_BYTES,
        f"total={total} budget={BUNDLE_BUDGET_BYTES} headroom={BUNDLE_BUDGET_BYTES - total}",
    )
    out["bundle"] = {
        "packs": len(packs),
        "entries": len(entries),
        "loose": len(loose),
        "pack_bytes": pack_bytes,
        "loose_bytes": loose_bytes,
        "total_bytes": total,
        "headroom_bytes": BUNDLE_BUDGET_BYTES - total,
    }
    return out


# --------------------------------------------------------------------------
# Main verification flow
# --------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pkg", required=True, type=Path)
    ap.add_argument("--elf", required=True, type=Path)
    ap.add_argument("--pkgtool", required=True, type=Path)
    ap.add_argument("--work-dir", required=True, type=Path)
    ap.add_argument(
        "--controls-dir",
        type=Path,
        default=None,
        help="dir with d6942f9a/be81fbd2 elf+eboot negative controls",
    )
    ap.add_argument("--json-out", type=Path, required=True)
    args = ap.parse_args(argv)

    t_start = time.time()
    chk = Checker()
    report: dict = {
        "schema": SCHEMA,
        "tool": "tools/ps4/p93/agent60/verify_canonical_v21_a60.py",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "inputs": {
            "pkg": str(args.pkg),
            "elf": str(args.elf),
            "pkgtool": str(args.pkgtool),
            "work_dir": str(args.work_dir),
            "controls_dir": str(args.controls_dir) if args.controls_dir else None,
        },
    }

    try:
        # ---- 1. Package file pins -------------------------------------
        pkg = args.pkg
        chk.eq("pkg_filename_pinned", pkg.name, PKG_FILENAME)
        low = pkg.name.lower()
        dirty = [t for t in PKG_DIRTY_NAME_TOKENS if t in low]
        chk.add(
            "pkg_filename_clean",
            not dirty,
            f"dirty_tokens={dirty}",
        )
        chk.add("pkg_is_file", pkg.is_file(), str(pkg))
        if not pkg.is_file():
            raise VerifyError(f"missing pkg: {pkg}")
        pd = file_digests(pkg)
        chk.eq("pkg_bytes_pinned", pd["bytes"], PKG_BYTES)
        chk.eq("pkg_sha256_pinned", pd["sha256"], PKG_SHA256)
        chk.eq("pkg_md5_pinned", pd["md5"], PKG_MD5)
        chk.eq("pkg_magic_pinned", pd["magic"], PKG_MAGIC)
        report["pkg"] = {"file": pkg.name, **pd}

        # ---- 2. PkgTool validate / listentries / fresh extract --------
        args.work_dir.mkdir(parents=True, exist_ok=True)
        extract_dir = args.work_dir / "extract"
        pt = run_pkgtool_checked(args.pkgtool, pkg, extract_dir)
        report["pkgtool"] = pt
        chk.add("pkgtool_exists", args.pkgtool.is_file(), str(args.pkgtool))
        chk.eq("pkgtool_validate_rc0", pt["validate"]["rc"], 0)
        chk.eq("pkgtool_validate_ok28", pt["validate"]["ok_lines"], 28)
        chk.eq("pkgtool_validate_fail0", pt["validate"]["fail_lines"], 0)
        chk.eq("pkgtool_listentries_rc0", pt["listentries"]["rc"], 0)
        chk.eq("pkgtool_listentries_14", pt["listentries"]["entry_lines"], 14)
        chk.eq("pkgtool_extract_rc0", pt["extract"]["rc"], 0)

        # ---- 3. Extracted uroot ---------------------------------------
        uroot = extract_dir / "uroot"
        chk.add("uroot_exists", uroot.is_dir(), str(uroot))
        if not uroot.is_dir():
            raise VerifyError("pkg_extract produced no uroot")
        payload_details = verify_payload(uroot, Path(__file__).resolve().parent, chk)
        report["payload"] = payload_details

        # ---- 4. Extracted eboot pins + token scan ---------------------
        eboot_path = uroot / "eboot.bin"
        eboot = eboot_path.read_bytes()
        chk.eq("eboot_bytes_pinned", len(eboot), EBOOT_BYTES)
        chk.eq("eboot_magic_pinned", eboot[:4].hex(), EBOOT_MAGIC)
        eboot_sha = hashlib.sha256(eboot).hexdigest()
        chk.eq("eboot_sha256_pinned", eboot_sha, EBOOT_SHA256)
        eboot_scan = scan_binary_tokens(eboot, "eboot")
        eboot_viol = token_violations(eboot_scan)
        chk.add("eboot_token_scan_fail_closed", not eboot_viol, eboot_viol)
        report["eboot_scan"] = eboot_scan

        # ---- 5. Canonical ELF pins + token scan + embed proof ---------
        elf = args.elf.read_bytes()
        chk.eq("elf_bytes_pinned", len(elf), ELF_BYTES)
        chk.eq("elf_magic_pinned", elf[:4].hex(), ELF_MAGIC)
        elf_sha = hashlib.sha256(elf).hexdigest()
        chk.eq("elf_sha256_pinned", elf_sha, ELF_SHA256)
        e_type = struct.unpack_from("<H", elf, 0x10)[0] if len(elf) >= 64 else -1
        e_machine = struct.unpack_from("<H", elf, 0x12)[0] if len(elf) >= 64 else -1
        chk.add(
            "elf_header_type_machine",
            e_type == ELF_E_TYPE and e_machine == ELF_E_MACHINE,
            f"e_type={e_type} e_machine={e_machine}",
        )
        elf_scan = scan_binary_tokens(elf, "elf")
        elf_viol = token_violations(elf_scan)
        chk.add("elf_token_scan_fail_closed", not elf_viol, elf_viol)
        report["elf_scan"] = elf_scan

        try:
            proof = verify_embedded_elf(elf, eboot)
            chk.add(
                "eboot_embeds_canonical_elf_segments",
                True,
                f"matched={proof['matched_bytes']}/{proof['elf_pt_load_total_bytes']} "
                f"segments={[(s['eboot_offset'], s['filesz'], s['mode']) for s in proof['segments']]}",
            )
            report["embedded_elf_proof"] = proof
        except VerifyError as exc:
            chk.add("eboot_embeds_canonical_elf_segments", False, str(exc))

        # ---- 6. Negative controls: same scanner must reject bad ELFs --
        if args.controls_dir:
            controls: dict = {}
            for name in CONTROL_NAMES:
                fp = args.controls_dir / name
                if not fp.is_file():
                    chk.add(f"negative_control_present:{name}", False, str(fp))
                    continue
                data = fp.read_bytes()
                role = "eboot" if ".eboot." in name else "elf"
                scan = scan_binary_tokens(data, role)
                viol = token_violations(scan)
                # For an eboot control, its embedded -in path is a different
                # (earlier build) path; token_violations already requires the
                # canonical path text, so it rejects too.  A negative control
                # PASSES when the scanner REJECTS it.
                rejected = bool(viol)
                chk.add(
                    f"negative_control_rejected:{name}",
                    rejected,
                    {
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "bytes": len(data),
                        "violations": viol[:4],
                    },
                )
                controls[name] = {
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "bytes": len(data),
                    "violations": viol,
                }
            report["negative_controls"] = controls

    except VerifyError as exc:
        chk.add("verifier_runtime_completed", False, f"VerifyError: {exc}")
    except Exception as exc:  # noqa: BLE001 - fail closed on any error
        chk.add("verifier_runtime_completed", False, f"{type(exc).__name__}: {exc}")

    report["checks"] = chk.items
    report["summary"] = {
        "total": len(chk.items),
        "passed": chk.passed,
        "failed": chk.failed,
        "failures": chk.failures(),
    }
    report["verdict"] = "PASS" if chk.failed == 0 and chk.items else "FAIL"
    report["elapsed_seconds"] = round(time.time() - t_start, 2)

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"[a60-v21] {report['verdict']} checks={report['summary']['passed']}/"
        f"{report['summary']['total']} failed={report['summary']['failed']} "
        f"elapsed={report['elapsed_seconds']}s"
    )
    for f in report["summary"]["failures"][:20]:
        print(f"  FAIL {f['name']}: {f['detail']}")
    return 0 if report["verdict"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
