#!/usr/bin/env python3
"""Independent fail-closed verifier for the p93 PKG v2.1 release (agent-58).

Task p93 replaces the p30 ``ps4-fake-pkg-v2.0`` release (which embedded the
earlier p21 GNM-ON runtime ELF ``796913c1...``) with ``ps4-fake-pkg-v2.1`` built
from the final p28+p29+p91 runtime ELF produced by p92.

This tool is deliberately independent from the owner's verifier
(``verify_p30_release.py``) and from agent-51's v2.0 live verifier: it pins the
v2.0 identities as *forbidden* values and requires an explicit expected final
ELF identity, then proves every link in the chain:

* GitHub release metadata (tag, not draft, 7 uploaded assets, safe names, sizes,
  digests, download URLs);
* full re-download of every asset from ``/releases/assets/<id>`` and streaming
  SHA-256 vs GitHub ``size`` + ``digest`` and vs ``release-manifest.json`` /
  ``SHA256SUMS.txt``;
* split-release manifest: schema, contiguous part names, part size ceiling,
  joined PKG bytes/SHA-256/magic, shipped metadata hashes, exact file set;
* ``package-report.json`` (``dg.ps4-package-report/1``): full mode, not dry-run,
  status ok, real ELF + fSELF app inputs, new ELF identity == expected final
  p92 ELF (and != old p21 ``796913c1...``), GNM-ON bundle-v2 reference anchors,
  28/0 ``pkg_validate``, 100% ``pkg_extract``, 5 GNM ``.sb`` shader extras,
  prepared-movies manifest, package name/magic/hash;
* ``build-info.txt`` and ``reproduce.sh`` consistency with the report/package;
* joined PKG repeated through OpenOrbis v0.5.4 PkgTool.Core
  ``pkg_validate`` / ``pkg_listentries`` / ``pkg_extract``; every extracted
  ``uroot/`` file hashed against the report, the bundle-v2 manifest (10 packs +
  85 loose videos + assets manifest) and the staged extras (5 shaders +
  prepared-movies manifest); extracted ``eboot.bin`` must be a new fSELF that
  differs from v2.0's ``b4efa12f...``;
* optionally (``--elf-path``) re-runs OpenOrbis ``create-fself`` on the final
  p92 ELF twice from equal-length staging paths and normalizes the embedded
  ``-in`` path string (create-fself embeds it; see docs/ps4/packaging.md), then
  requires the normalized eboot/OELF SHA-256s to match what was extracted from
  the PKG and recorded in the report/build-info (direct ELF -> eboot proof);
* explicitly verifies v2.0 supersession: new PKG SHA-256 != v2.0
  ``9fa31ab5...``, new ELF != ``796913c1...``, new eboot != ``b4efa12f...``,
  and (live) the v2.1 release id differs from v2.0's ``504042956``;
* optionally runs ``verify_p30_release.py`` (artifact mode) and requires PASS.

Post-directive (19:02Z/19:35Z) single full-file delivery mode
------------------------------------------------------------
``--full-pkg PATH`` verifies a single full ``.pkg`` downloaded from a >3 GiB
host (e.g. gofile) instead of split parts:

* requires the metadata directory (``--local-release-dir``) to contain the
  shipped metadata (package-report.json, build-info.txt, reproduce.sh, optional
  release-manifest.json / SHA256SUMS.txt) and forbids split-part files;
* hashes the full ``.pkg`` once (sha256 + md5 + bytes + magic), checks it
  against ``--expected-pkg-sha256/--expected-pkg-bytes`` when given and against
  the manifest/report package identity, and validates ``--delivery-json``
  metadata (host URL, name, size, digests, label);
* runs PkgTool validate/listentries/extract, the extracted-tree checks and the
  create-fself proof directly on the full ``.pkg``.

Runtime-complete staging
------------------------
``--staging-mode auto`` (default) treats reports with >16 extras as the
runtime-complete /app0 shape (interim 318-extra + 3 boot-file fix = 321 extras;
final v2.1 likewise).  In that mode the verifier requires the 3 pinned
boot-required files (`analysis/gameplay/blueprint_probe.json`,
`analysis/gameplay/extracted/event_scripts/title.json`,
`analysis/video/video_inventory.json`) in report extras and extracted tree,
three identical `prepared_movies_manifest.json` copies that are NOT the stale
action-policy ``1df0c144...`` manifest, and 85/85 staged movie payloads matching
the manifest entries' bytes/sha256/dimensions and uniform 1280x720 MP4 tkhd
dimensions.  ``--staging-mode minimal`` keeps the old 8-extra rehearsal shape;
``--staging-mode runtime-complete`` forces the runtime checks.

Exit codes:
  0  PASS - every check passed; the release embeds the expected final ELF.
  3  OLD_RUNTIME - every structural/artifact check passed (including tag/id/pkg
     differing from v2.0), but the final-ELF identity checks failed (e.g. a
     v2.1-tagged repack that still embeds the old v2.0/p21 ELF
     ``796913c1...`` or eboot ``b4efa12f...``). A failure confined to the
     create-fself reproduction proof itself returns 1, not 3.
  1  FAIL - verification failure (fail closed). Note: verifying the actual
     ps4-fake-pkg-v2.0 release fails with exit 1 because its tag/id/PKG hash
     match the forbidden v2.0 identities as well as failing the final-ELF
     checks.
  2  CLI usage error.

No game payload is committed; the joined PKG and extraction tree live only in
``--work-dir``. Requires Python 3.8+ and stdlib only for the metadata/download
phases; live verification uses ``--toolchain`` (OpenOrbis PS4Toolchain) for
PkgTool.Core and optionally ``curl``/urllib for downloads.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import platform as _platform
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Iterator

SCHEMA = "dgps4.p93.v21-release-verification.v1"

DEFAULT_REPO_SLUG = "aminegold2011-crypto/drunken-goddess-ps4"
DEFAULT_TAG = "ps4-fake-pkg-v2.1"
DEFAULT_REFERENCE_DIR = "analysis/bundle_v2"

# ---------------------------------------------------------------------------
# Forbidden v2.0 identities (ps4-fake-pkg-v2.0 / p30 @ 744040a, p21 runtime).
# A valid v2.1 release must differ from all of these.
# ---------------------------------------------------------------------------
V20_TAG = "ps4-fake-pkg-v2.0"
V20_RELEASE_ID = 504042956
V20_PKG_SHA256 = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"
V20_PKG_BYTES = 2574843904
V20_ELF_SHA256 = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
V20_ELF_BYTES = 4212768
V20_EBOOT_SHA256 = "b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f"
V20_EBOOT_BYTES = 3142016
V20_OELF_SHA256 = "400ca114bf729ead21a70004052092bd959f4ae7161658d75a9fa987d392f161"
V20_PART_AA = ("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa", 1992294400,
               "56a2f7d0763aee9d23638ea67e7a0f578b08d30b49daef9b38709e74d1685a74")
V20_PART_AB = ("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-ab", 582549504,
               "350c8e502de3b97ac7fa7afdcfa03963dc60fd993e03d5a49d05733a715f1aa7")

# ---------------------------------------------------------------------------
# Known stale / defective final-runtime identities (never acceptable as the
# final v2.1 runtime, even if the caller passes one of them as expected pin).
# ---------------------------------------------------------------------------
FORBIDDEN_ELF_SHA256: dict[str, str] = {
    "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c":
        "v2.0/p21 runtime ELF (forbidden)",
    "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35":
        "interim p92-baseline ELF (old p28 chain, not final integrated)",
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8":
        "pre-fix ELF with MSYS host-mangled shader dir C:/Program Files/Git/app0/assets/shaders",
    "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208":
        "pre-p95+p87 clean build ELF (superseded by canonical p95+p87 a1b86d9f)",
}
FORBIDDEN_EBOOT_SHA256: dict[str, str] = {
    "b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f":
        "v2.0/p21 eboot (forbidden)",
    "2f68c5f5cb12a0d495fb630d84c19f2b60619ee4b5a2712a954d6a803b98f126":
        "pre-fix bad-ELF eboot (host-mangled shader dir)",
}
FORBIDDEN_PKG_SHA256: dict[str, str] = {
    "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866":
        "v2.0 pkg (forbidden)",
    "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191":
        "interim TEST-ONLY pkg (missing 3 boot files + stale movie manifest)",
    "14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82":
        "retracted a13 pkg embedding bad ELF be81fbd2",
}
HOST_TOKEN_PATTERNS: tuple[bytes, ...] = (
    b"c:/program files",
    b"c:\\program files",
    b"program files/git",
    b"program files\\git",
    b"git/app0",
    b"git\\app0",
)
SHADER_LITERAL = b"/app0/assets/shaders"


def scan_elf_tokens(data: bytes) -> dict[str, Any]:
    """Scan an ELF/eboot image for Windows host-path leaks and shader literal.

    Bad pre-fix builds embed ``C:/Program Files/Git/app0/assets/shaders`` (MSYS
    path mangling); a clean build has zero host path tokens and a single
    NUL-wrapped ``/app0/assets/shaders`` literal.
    """
    lowered = data.lower()
    tokens = {pat.decode("latin-1"): lowered.count(pat)
              for pat in HOST_TOKEN_PATTERNS if lowered.count(pat)}
    shader_count = data.count(SHADER_LITERAL)
    nul_count = data.count(b"\x00" + SHADER_LITERAL + b"\x00")
    return {
        "bytes": len(data),
        "forbidden_host_tokens": tokens,
        "shader_literal_count": shader_count,
        "shader_literal_nul_wrapped_count": nul_count,
        "shader_literal_ok": shader_count == 1 and nul_count == 1 and not tokens,
    }

# ---------------------------------------------------------------------------
# Fixed wave-5 bundle-v2 / toolchain anchors (unchanged by the v2.1 repack).
# ---------------------------------------------------------------------------
PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PKG_MAGIC = "7f434e54"
PKG_MAGIC_BYTES = b"\x7fCNT"
ELF_MAGIC = "7f454c46"
FSELF_MAGIC = "4f153d1d"
FSELF_MAGIC_BYTES = b"\x4f\x15\x3d\x1d"
CONTENT_ID = "IV0000-DGOD00001_00-DRUNKENGODDESS00"
TITLE_ID = "DGOD00001"
TITLE = "Drunken Goddess Reflux"
DEFAULT_CHUNK_BYTES = 1900 * 1024 * 1024  # 1,992,294,400
MAX_ASSET_BYTES = 2 * 1024 * 1024 * 1024  # GitHub 2 GiB asset ceiling

OPENORBIS_VERSION = "v0.5.4"
OPENORBIS_SHA256 = "3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"

BUNDLE_LABEL = "bundle-uniform720-v2"
BUNDLE_BUILD_ID = "game-bundle-v2"
BUNDLE_REFERENCE_FILE_SHA256 = "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"
BUNDLE_MANIFEST_SHA256 = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
BUNDLE_LOCK_SHA256 = "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43"
BUNDLE_INDEX_SHA256 = "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6"
BUNDLE_SUMS_SHA256 = "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8"
PREPARED_MOVIES_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
PREPARED_MOVIES_BYTES = 165744

# ---------------------------------------------------------------------------
# Runtime-complete /app0 staging (321-extra rebuild/final shape; a13/a20/a58).
# ---------------------------------------------------------------------------
RUNTIME_BOOT_FILES: tuple[tuple[str, int, str], ...] = (
    (
        "analysis/gameplay/blueprint_probe.json",
        119926,
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    ),
    (
        "analysis/gameplay/extracted/event_scripts/title.json",
        8457,
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    ),
    (
        "analysis/video/video_inventory.json",
        491557,
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    ),
)
RUNTIME_MANIFEST_RELPATHS: tuple[str, ...] = (
    "movies/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
)
RUNTIME_MIN_EXTRAS = 321
RUNTIME_MOVIE_COUNT = 85
UNIFORM_DIMS: tuple[int, int] = (1280, 720)
SPLIT_PART_RE = re.compile(r"\.part-[a-z]{2,}$")
MD5_RE = re.compile(r"^[0-9a-f]{32}$")
BUNDLE_TOTALS = {
    "packs": 10,
    "entries": 2681,
    "packed_entries": 2596,
    "loose_entries": 85,
    "pack_bytes": 2444803422,
    "loose_bytes": 118386369,
    "total_bytes": 2563189791,
    "budget_bytes": 2684354560,
    "budget_headroom": 121164769,
}
V20_SHADERS = {
    "clear.frag.sb": "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630",
    "dg_2d.frag.sb": "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192",
    "dg_2d.vert.sb": "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d",
    "tri_static.frag.sb": "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f",
    "tri_static.vert.sb": "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c",
}
# The five shaders v2.0 shipped (REQUIRED_SHADERS in scripts/ps4/opengnm/validate_sb.py).
# The final p28/p92 runtime may add extra GNM shaders (e.g. dg_scene3d.{frag,vert}.sb);
# those must be pinned dynamically from the p92 shader-manifest.json / --shader-dir.
SHADER_NAMES = tuple(V20_SHADERS.keys())
SHADER_FILE_RE = re.compile(r"^[a-z0-9_]+\.(?:frag|vert|geom|comp|tesc)\.sb$")

RELEASE_SCHEMA = "dg.ps4-release-split/1"
RELEASE_SCHEMA_SINGLE = "dg.ps4-release-single/1"
REPORT_SCHEMA = "dg.ps4-package-report/1"
REFERENCE_SCHEMA = "dg.ps4-bundle-reference/1"
MANIFEST_SCHEMA = "dg.asset-manifest/1"
LOCK_SCHEMA = "dg.game-bundle-lock/1"

MANIFEST_NAME = "release-manifest.json"
SUMS_NAME = "SHA256SUMS.txt"
REPORT_NAME = "package-report.json"
BUILD_INFO_NAME = "build-info.txt"
REPRODUCE_NAME = "reproduce.sh"
META_FILES = (REPORT_NAME, BUILD_INFO_NAME, REPRODUCE_NAME)
EXTRACTED_MARKER = "eboot.bin"

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
PKG_OK_RE = re.compile(r"^\[OK\]\s+\((\w+)\)", re.MULTILINE)
PKG_FAIL_RE = re.compile(r"^\[FAIL\]", re.MULTILINE)
LISTENTRY_RE = re.compile(r"^0x[0-9A-Fa-f]+\s+", re.MULTILINE)
READ_BLOCK = 8 * 1024 * 1024


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(READ_BLOCK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_info_digests(path: Path) -> dict[str, Any]:
    """Stream one file once: bytes + sha256 + md5 + leading magic hex."""
    sha = hashlib.sha256()
    md5 = hashlib.md5()
    total = 0
    with path.open("rb") as handle:
        magic = handle.read(4)
        handle.seek(0)
        while True:
            block = handle.read(READ_BLOCK)
            if not block:
                break
            total += len(block)
            sha.update(block)
            md5.update(block)
    return {"bytes": total, "sha256": sha.hexdigest(), "md5": md5.hexdigest(),
            "magic": magic.hex()}


def _find_mp4_box(data: bytes, target: bytes) -> tuple[int, int] | None:
    i = 0
    end = len(data)
    while i + 8 <= end:
        size, typ = struct.unpack(">I4s", data[i:i + 8])
        hdr = 8
        if size == 1:
            if i + 16 > end:
                return None
            size = struct.unpack(">Q", data[i + 8:i + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - i
        if size < hdr or i + size > end:
            return None
        if typ == target:
            return i + hdr, i + size
        i += size
    return None


def _iter_mp4_boxes(data: bytes, start: int, end: int):
    i = start
    while i + 8 <= end:
        size, typ = struct.unpack(">I4s", data[i:i + 8])
        hdr = 8
        if size == 1:
            if i + 16 > end:
                return
            size = struct.unpack(">Q", data[i + 8:i + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - i
        if size < hdr or i + size > end:
            return
        yield typ, i + hdr, i + size
        i += size


def mp4_tkhd_dimensions(data: bytes) -> tuple[float, float] | None:
    """Parse the first trak tkhd width/height (16.16 fixed point)."""
    moov = _find_mp4_box(data, b"moov")
    if moov is None:
        return None
    for typ, s, e in _iter_mp4_boxes(data, moov[0], moov[1]):
        if typ != b"trak":
            continue
        for t2, s2, e2 in _iter_mp4_boxes(data, s, e):
            if t2 == b"tkhd" and e2 - s2 >= 84:
                w, h = struct.unpack(">II", data[e2 - 8:e2])
                return w / 65536.0, h / 65536.0
    return None


def resolve_repo_relative(raw: str) -> Path:
    """Resolve a CLI path: absolute as-is, relative against the repo root or CWD.

    Works both when the script lives in ``<repo>/tools/ps4/release_gate`` and when
    an independent verifier copy is run from a standalone directory.
    """
    candidate = Path(raw).expanduser()
    if candidate.is_absolute():
        return candidate
    here = Path(__file__).resolve()
    roots = list(here.parents)[:5] + [Path.cwd()]
    for root in roots:
        probe = root / candidate
        if probe.exists():
            return probe
    for root in list(here.parents)[:5]:
        if (root / ".git").exists():
            return root / candidate
    return Path.cwd() / candidate


def parse_shader_manifest(data: Any) -> dict[str, str]:
    """Parse a p92 ``shader-manifest.json`` into {file: sha256}.

    Schema produced by ``scripts/ps4/opengnm/validate_sb.py``: schema=1, target
    "base", gnm_target_mode=1 (PS4 base GFX7 GNM), shaders[] with file/size/
    sha256. The five v2.0 baseline shaders are mandatory; additional shaders
    (e.g. dg_scene3d.*) are allowed as long as their names are safe .sb files.
    """
    if not isinstance(data, dict):
        raise ValueError("shader manifest is not a JSON object")
    if data.get("schema") != 1:
        raise ValueError(f"shader manifest schema={data.get('schema')!r} != 1")
    if data.get("gnm_target_mode") != 1:
        raise ValueError("shader manifest gnm_target_mode must be 1 (PS4 base GNM)")
    shaders = data.get("shaders")
    if not isinstance(shaders, list) or not shaders:
        raise ValueError("shader manifest has no shaders list")
    out: dict[str, str] = {}
    for idx, item in enumerate(shaders):
        if not isinstance(item, dict):
            raise ValueError(f"shader manifest shaders[{idx}] is not an object")
        name = item.get("file")
        if not isinstance(name, str) or not SHADER_FILE_RE.fullmatch(name):
            raise ValueError(f"shader manifest shaders[{idx}] unsafe file {name!r}")
        digest = item.get("sha256")
        size = item.get("size")
        if not is_hash(digest):
            raise ValueError(f"shader manifest {name} invalid sha256")
        if not is_int(size) or size <= 0:
            raise ValueError(f"shader manifest {name} invalid size {size!r}")
        if name in out:
            raise ValueError(f"shader manifest duplicate shader {name!r}")
        out[name] = digest
    missing = sorted(set(SHADER_NAMES) - set(out))
    if missing:
        raise ValueError(f"shader manifest missing baseline shaders {missing}")
    return out


def normalize_expected_shader_hashes(raw: Any) -> dict[str, str]:
    """Accept either a flat {name: sha256} map or a p92 shader-manifest object."""
    if isinstance(raw, dict) and "shaders" in raw:
        return parse_shader_manifest(raw)
    if not isinstance(raw, dict) or not raw:
        raise ValueError("expected shader hashes must be a non-empty object")
    out: dict[str, str] = {}
    for name, digest in raw.items():
        if not isinstance(name, str) or not SHADER_FILE_RE.fullmatch(name):
            raise ValueError(f"unsafe shader name {name!r}")
        if not is_hash(digest):
            raise ValueError(f"invalid sha256 for shader {name!r}")
        out[name] = digest
    missing = sorted(set(SHADER_NAMES) - set(out))
    if missing:
        raise ValueError(f"expected shader hashes missing baseline shaders {missing}")
    return out


def inner_staged_files(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Return package-report staging.files records expected inside PKG uroot/.

    Header-only entries (``header_entry: true``: icon0.png / param.sfo) are
    excluded because PkgTool stores them in the PKG header, not the inner PFS
    payload. Everything else staged is checked by the package-report's
    ``pkg_extract.checked_files``/``matched_files`` counters (106 for bundle v2).
    """
    staging = report.get("staging") if isinstance(report.get("staging"), dict) else {}
    raw = staging.get("files") if isinstance(staging.get("files"), list) else []
    out: list[dict[str, Any]] = []
    for rec in raw:
        if not isinstance(rec, dict):
            continue
        if rec.get("header_entry") is True:
            continue
        if rec.get("kind") in ("icon", "generated-sfo"):
            continue
        if isinstance(rec.get("path"), str):
            out.append(rec)
    return out


def file_info(path: Path) -> dict[str, Any]:
    return {"bytes": path.stat().st_size, "sha256": sha256_file(path)}


def magic_of(path: Path, count: int = 4) -> str:
    with path.open("rb") as handle:
        return handle.read(count).hex()


def is_hash(value: Any) -> bool:
    return isinstance(value, str) and bool(SHA256_RE.fullmatch(value))


def is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_safe_name(value: Any) -> bool:
    return isinstance(value, str) and bool(SAFE_NAME_RE.fullmatch(value)) and value not in (".", "..")


def part_suffix(index: int) -> str:
    """Excel-style bijective base-26 suffix: 0->aa, 25->az, 26->ba, 675->zz."""
    if index < 0:
        raise ValueError("part index must be >= 0")
    value = index + 27
    chars: list[str] = []
    while value > 0:
        value, rem = divmod(value - 1, 26)
        chars.append(chr(ord("a") + rem))
    suffix = "".join(reversed(chars))
    if len(suffix) < 2:
        suffix = "a" + suffix
    return suffix


def expected_part_name(pkg_name: str, index: int) -> str:
    return f"{pkg_name}.part-{part_suffix(index)}"


class Checks:
    """Ordered check log; each entry carries a group used for verdict triage."""

    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, cid: str, ok: Any, detail: str = "") -> bool:
        ok = bool(ok)
        self.items.append({"group": group, "id": cid, "ok": ok, "detail": str(detail)[:2000]})
        return ok

    def eq(self, group: str, cid: str, actual: Any, expected: Any, detail: str = "") -> bool:
        ok = actual == expected
        text = f"actual={actual!r} expected={expected!r}"
        if detail and not ok:
            text = f"{detail}; {text}"
        return self.add(group, cid, ok, text)

    def failures(self) -> list[dict[str, Any]]:
        return [item for item in self.items if not item["ok"]]

    def summary(self) -> dict[str, Any]:
        passed = sum(1 for item in self.items if item["ok"])
        groups: dict[str, dict[str, int]] = {}
        for item in self.items:
            g = groups.setdefault(item["group"], {"total": 0, "passed": 0, "failed": 0})
            g["total"] += 1
            g["passed" if item["ok"] else "failed"] += 1
        return {"total": len(self.items), "passed": passed,
                "failed": len(self.items) - passed, "groups": groups}


# ---------------------------------------------------------------------------
# Pure parsers
# ---------------------------------------------------------------------------

def parse_build_info(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key:
            values[key] = value.strip()
    return values


def parse_sha256sums(text: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Return ([(sha256, name)], errors) for a sha256sum-compatible file."""
    entries: list[tuple[str, str]] = []
    errors: list[str] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\r\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(\S.*)", line)
        if not match:
            errors.append(f"line {lineno}: malformed {line[:100]!r}")
            continue
        digest, name = match.group(1).lower(), match.group(2).strip()
        if name.startswith("./"):
            name = name[2:]
        if not is_safe_name(name):
            errors.append(f"line {lineno}: unsafe name {name!r}")
            continue
        entries.append((digest, name))
    return entries, errors


def parse_release_manifest(data: Any, allow_full_file: bool = False) -> dict[str, Any]:
    """Validate/normalise release-manifest.json; raises ValueError if unusable.

    With ``allow_full_file=True`` (post-directive single full-file delivery), a
    manifest without split parts (no ``split`` object, or ``part_count == 0``)
    or with one part equal to the full package (``bytes``/``sha256`` ==
    ``package``) is accepted.  In that mode no split chunk ceiling applies.
    The single-file stage schema ``dg.ps4-release-single/1`` (package + files,
    no split/parts) is accepted only when ``allow_full_file=True``.
    """
    if not isinstance(data, dict):
        raise ValueError("manifest is not a JSON object")
    schema = data.get("schema")
    single_file_schema = schema == RELEASE_SCHEMA_SINGLE
    if schema == RELEASE_SCHEMA:
        pass
    elif single_file_schema:
        if not allow_full_file:
            raise ValueError(f"schema={schema!r} is only accepted for full-file delivery "
                             f"(--full-pkg); split release requires {RELEASE_SCHEMA!r}")
    else:
        raise ValueError(f"schema={schema!r} != {RELEASE_SCHEMA!r} (or {RELEASE_SCHEMA_SINGLE!r} "
                         f"in full-file mode)")
    package = data.get("package")
    if not isinstance(package, dict):
        raise ValueError("missing package object")
    pkg_name = package.get("name")
    if not is_safe_name(pkg_name):
        raise ValueError(f"unsafe package name {pkg_name!r}")
    pkg_sha = package.get("sha256")
    pkg_bytes = package.get("bytes")
    if not is_hash(pkg_sha) or not is_int(pkg_bytes) or pkg_bytes <= 0:
        raise ValueError("invalid package sha256/bytes")
    if package.get("magic") != PKG_MAGIC:
        raise ValueError(f"package.magic={package.get('magic')!r}")
    split = data.get("split")
    parts_raw = data.get("parts")
    parts: list[dict[str, Any]] = []
    full_file_shape = False
    if single_file_schema:
        if split is not None:
            raise ValueError("single-file release manifest must not contain a split object")
        if parts_raw not in (None, []):
            count = len(parts_raw) if isinstance(parts_raw, list) else type(parts_raw).__name__
            raise ValueError(f"single-file release manifest must not list split parts "
                             f"(parts={count!r})")
        chunk = limit = 0
        part_count = 0
        full_file_shape = True
    elif allow_full_file and isinstance(split, dict) and split.get("part_count") not in (0, 1, None):
        raise ValueError(f"full-file delivery forbids split parts "
                         f"(split.part_count={split.get('part_count')!r})")
    if not single_file_schema and allow_full_file and (
            split is None or (isinstance(split, dict)
                              and split.get("part_count") in (0, 1))):
        if split is None:
            chunk = limit = 0
            part_count = 0
        else:
            chunk = split.get("chunk_bytes", 0)
            limit = split.get("part_size_limit_bytes", 0)
            part_count = split.get("part_count")
            if not is_int(chunk) or chunk <= 0:
                raise ValueError(f"invalid split.chunk_bytes={chunk!r}")
            if not is_int(limit) or limit <= 0:
                raise ValueError(f"invalid split.part_size_limit_bytes={limit!r}")
            if not is_int(part_count) or part_count not in (0, 1):
                raise ValueError(f"invalid full-file split.part_count={part_count!r}")
        if parts_raw is None:
            parts_raw = []
        if not isinstance(parts_raw, list) or len(parts_raw) != part_count:
            raise ValueError(f"split.part_count={part_count!r} != len(parts)="
                             f"{len(parts_raw) if isinstance(parts_raw, list) else '?'}")
        if part_count == 1:
            part = parts_raw[0]
            if not isinstance(part, dict):
                raise ValueError("part[0] is not an object")
            name = part.get("name")
            sha = part.get("sha256")
            size = part.get("bytes")
            if name not in (pkg_name, expected_part_name(pkg_name, 0)):
                raise ValueError(f"full-file part[0].name={name!r} invalid")
            if sha != pkg_sha or size != pkg_bytes:
                raise ValueError("full-file single part must equal package sha256/bytes")
            parts.append({"index": 0, "name": name, "bytes": size, "sha256": sha})
        full_file_shape = True
    elif not single_file_schema:
        if not isinstance(split, dict):
            raise ValueError("missing split object")
        chunk = split.get("chunk_bytes")
        limit = split.get("part_size_limit_bytes")
        part_count = split.get("part_count")
        if not is_int(chunk) or chunk <= 0 or chunk >= MAX_ASSET_BYTES:
            raise ValueError(f"invalid split.chunk_bytes={chunk!r}")
        if not is_int(limit) or limit > MAX_ASSET_BYTES or limit < chunk:
            raise ValueError(f"invalid split.part_size_limit_bytes={limit!r}")
        if not isinstance(parts_raw, list) or not parts_raw:
            raise ValueError("missing parts list")
        if not is_int(part_count) or part_count != len(parts_raw):
            raise ValueError(f"split.part_count={part_count!r} != len(parts)={len(parts_raw)}")
        total = 0
        for index, part in enumerate(parts_raw):
            if not isinstance(part, dict):
                raise ValueError(f"part[{index}] is not an object")
            name = part.get("name")
            want = expected_part_name(pkg_name, index)
            if name != want:
                raise ValueError(f"part[{index}].name={name!r} expected {want!r}")
            sha = part.get("sha256")
            size = part.get("bytes")
            if not is_hash(sha) or not is_int(size) or size <= 0:
                raise ValueError(f"part[{index}] invalid sha256/bytes")
            if size > chunk or size > limit or size > MAX_ASSET_BYTES:
                raise ValueError(f"part[{index}] bytes={size} exceeds chunk/limit")
            if index < len(parts_raw) - 1 and size != chunk:
                raise ValueError(f"part[{index}] bytes={size} != chunk {chunk} (non-final part)")
            total += size
            parts.append({"index": index, "name": name, "bytes": size, "sha256": sha})
        if total != pkg_bytes:
            raise ValueError(f"sum(parts.bytes)={total} != package.bytes={pkg_bytes}")
    files_raw = data.get("files")
    if not isinstance(files_raw, list) or not files_raw:
        raise ValueError("missing files list")
    files: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, item in enumerate(files_raw):
        if not isinstance(item, dict):
            raise ValueError(f"files[{index}] is not an object")
        name = item.get("name")
        sha = item.get("sha256")
        size = item.get("bytes")
        if not is_safe_name(name) or name in (MANIFEST_NAME, SUMS_NAME, pkg_name):
            raise ValueError(f"files[{index}].name invalid {name!r}")
        if name in seen:
            raise ValueError(f"duplicate files name {name!r}")
        if not is_hash(sha) or not is_int(size) or size < 0:
            raise ValueError(f"files[{index}] invalid sha256/bytes")
        seen.add(name)
        files.append({"name": name, "bytes": size, "sha256": sha})
    for required in META_FILES:
        if required not in seen:
            raise ValueError(f"manifest.files missing required {required!r}")
    return {
        "schema": schema,
        "single_file": single_file_schema,
        "package": {"name": pkg_name, "bytes": pkg_bytes, "sha256": pkg_sha, "magic": PKG_MAGIC},
        "split": {"chunk_bytes": chunk, "part_limit_bytes": limit,
                  "part_count": part_count, "full_file": full_file_shape},
        "parts": parts,
        "files": files,
        "generated_utc": data.get("generated_utc"),
    }


def parse_release_api(raw: Any, tag: str) -> dict[str, Any]:
    """Validate a GitHub release JSON payload; raises ValueError if unusable."""
    if not isinstance(raw, dict):
        raise ValueError("release metadata is not a JSON object")
    if raw.get("tag_name") != tag:
        raise ValueError(f"tag_name={raw.get('tag_name')!r} expected {tag!r}")
    rel_id = raw.get("id")
    if not is_int(rel_id):
        raise ValueError("release id missing")
    if raw.get("draft") is not False:
        raise ValueError("release is draft or draft flag missing")
    assets_raw = raw.get("assets")
    if not isinstance(assets_raw, list) or not assets_raw:
        raise ValueError("release has no assets")
    assets: dict[str, dict[str, Any]] = {}
    for entry in assets_raw:
        if not isinstance(entry, dict):
            raise ValueError("asset entry is not an object")
        name = entry.get("name")
        if not is_safe_name(name):
            raise ValueError(f"unsafe asset name {name!r}")
        if name in assets:
            raise ValueError(f"duplicate asset name {name!r}")
        size = entry.get("size")
        if not is_int(size) or size <= 0:
            raise ValueError(f"asset {name} invalid size {size!r}")
        if size > MAX_ASSET_BYTES:
            raise ValueError(f"asset {name} size {size} exceeds 2 GiB limit")
        if entry.get("state") != "uploaded":
            raise ValueError(f"asset {name} state={entry.get('state')!r}")
        asset_id = entry.get("id")
        if not is_int(asset_id):
            raise ValueError(f"asset {name} id invalid")
        url = entry.get("browser_download_url")
        if not isinstance(url, str) or not url.startswith("https://github.com/"):
            raise ValueError(f"asset {name} browser_download_url invalid")
        digest = entry.get("digest")
        if digest is not None:
            if not isinstance(digest, str) or not digest.startswith("sha256:") \
                    or not is_hash(digest[len("sha256:"):]):
                raise ValueError(f"asset {name} digest malformed: {digest!r}")
        assets[name] = {
            "id": asset_id,
            "name": name,
            "size": size,
            "digest": digest,
            "state": entry.get("state"),
            "url": url,
            "content_type": entry.get("content_type"),
            "created_at": entry.get("created_at"),
            "updated_at": entry.get("updated_at"),
        }
    return {
        "id": rel_id,
        "tag_name": tag,
        "draft": False,
        "prerelease": bool(raw.get("prerelease")),
        "name": raw.get("name"),
        "html_url": raw.get("html_url"),
        "created_at": raw.get("created_at"),
        "published_at": raw.get("published_at"),
        "target_commitish": raw.get("target_commitish"),
        "assets": assets,
        "body": raw.get("body") or "",
    }


# ---------------------------------------------------------------------------
# GitHub API + streaming download (never logs the token)
# ---------------------------------------------------------------------------

class GitHubError(RuntimeError):
    pass


class GitHub:
    def __init__(self, slug: str, token: str | None, timeout: int = 120) -> None:
        self.slug = slug
        self.token = token or ""
        self.timeout = timeout

    def _headers(self, accept: str, with_auth: bool = True) -> dict[str, str]:
        headers = {
            "User-Agent": "dgps4-agent58-v21-verifier",
            "Accept": accept,
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if with_auth and self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def get_json(self, path_or_url: str) -> Any:
        url = path_or_url if path_or_url.startswith("https://") else \
            f"https://api.github.com/repos/{self.slug}{path_or_url}"
        req = urllib.request.Request(url, headers=self._headers("application/vnd.github+json"))
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read(300).decode("utf-8", "replace")
            raise GitHubError(f"GitHub API {exc.code} for {url.split('?')[0]}: {body[:200]}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise GitHubError(f"GitHub API request failed for {url.split('?')[0]}: {exc}") from exc

    def release_by_tag(self, tag: str) -> Any:
        return self.get_json(f"/releases/tags/{urllib.parse.quote(tag, safe='')}")

    def download_asset(self, asset: dict[str, Any], dest: Path,
                       progress: bool = False) -> dict[str, Any]:
        """Stream one release asset to ``dest``; returns bytes + sha256."""
        url = f"https://api.github.com/repos/{self.slug}/releases/assets/{asset['id']}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        if part.exists():
            part.unlink()
        digest = hashlib.sha256()
        total = 0
        started = time.time()
        last = started
        headers = self._headers("application/octet-stream")
        current = url
        hops = 0
        try:
            while True:
                req = urllib.request.Request(current, headers=headers)
                try:
                    resp = urllib.request.urlopen(req, timeout=self.timeout)
                    break
                except urllib.error.HTTPError as exc:
                    if exc.code in (301, 302, 303, 307, 308) and exc.headers.get("Location"):
                        hops += 1
                        if hops > 8:
                            raise GitHubError("too many redirects downloading asset")
                        current = urllib.parse.urljoin(current, exc.headers["Location"])
                        headers = self._headers("application/octet-stream", with_auth=False)
                        continue
                    body = exc.read(300).decode("utf-8", "replace")
                    raise GitHubError(
                        f"download HTTP {exc.code} for asset {asset['name']}: {body[:160]}")
            with resp, part.open("wb") as out:
                while True:
                    block = resp.read(READ_BLOCK)
                    if not block:
                        break
                    out.write(block)
                    digest.update(block)
                    total += len(block)
                    now = time.time()
                    if progress and now - last > 10:
                        mbps = total / 1e6 / max(0.1, now - started)
                        print(f"  [download] {asset['name']}: {total/1e6:.0f}/"
                              f"{asset['size']/1e6:.0f} MB ({mbps:.1f} MB/s)", flush=True)
                        last = now
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if part.exists():
                part.unlink()
            raise GitHubError(f"download failed for asset {asset['name']}: {exc}") from exc
        if total != asset["size"]:
            part.unlink(missing_ok=True)
            raise GitHubError(
                f"downloaded {asset['name']} bytes={total} != API size={asset['size']}")
        part.replace(dest)
        return {
            "name": asset["name"],
            "id": asset["id"],
            "url": asset["url"],
            "bytes": total,
            "sha256": digest.hexdigest(),
            "seconds": round(time.time() - started, 2),
        }


# ---------------------------------------------------------------------------
# OpenOrbis / PkgTool.Core invocations
# ---------------------------------------------------------------------------

def find_toolchain(explicit: str | None) -> Path | None:
    raw = explicit or os.environ.get("OO_PS4_TOOLCHAIN") or os.environ.get("OPENORBIS_ROOT")
    if not raw:
        return None
    root = Path(raw).expanduser().resolve()
    return root if root.is_dir() else None


def platform_bin_dir(toolchain: Path) -> tuple[Path, str]:
    if sys.platform.startswith("win"):
        return toolchain / "bin" / "windows", ".exe"
    if sys.platform == "darwin":
        return toolchain / "bin" / "macos", ""
    return toolchain / "bin" / "linux", ""


def tool_env(toolchain: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["OO_PS4_TOOLCHAIN"] = str(toolchain)
    env["DOTNET_ROLL_FORWARD"] = env.get("DOTNET_ROLL_FORWARD", "Major")
    env["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = env.get("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")
    return env


def run_tool(cmd: list[str], cwd: Path, env: dict[str, str], log_path: Path | None,
             timeout: int = 1800) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout)
        output = proc.stdout or ""
        rc = proc.returncode
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        output += f"\n[timeout after {timeout}s]"
        rc = 124
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(output, encoding="utf-8", newline="\n")
    return rc, output


EMBEDDED_ELF_PATH_RE = re.compile(rb"[A-Za-z]:[/\\][ -~]{1,240}\.elf\x00")
SAFE_ELF_BASENAME_RE = re.compile(r"^[A-Za-z0-9_.-]{1,96}\.elf$")


def embedded_elf_path_candidates(eboot_bytes: bytes, report_elf_path: str | None) -> list[str]:
    """Find the ``-in=`` path string create-fself embedded into an fSELF eboot.

    create-fself embeds its input path argument verbatim (docs/ps4/packaging.md
    section 8.6). Prefer slash variants of the report's ELF path; if none is
    present, scan for absolute ``*.elf`` NUL-terminated ASCII strings.
    """
    out: list[str] = []
    if report_elf_path:
        variants = [report_elf_path,
                    report_elf_path.replace("\\", "/"),
                    report_elf_path.replace("/", "\\")]
        for variant in variants:
            raw = variant.encode("utf-8", "ignore")
            if variant and raw + b"\x00" in eboot_bytes and variant not in out:
                out.append(variant)
    if out:
        return out
    for match in EMBEDDED_ELF_PATH_RE.finditer(eboot_bytes):
        value = match.group(0)[:-1].decode("ascii", "replace")
        if value not in out:
            out.append(value)
    return out


def normalize_embedded_fself(o1: bytes, e1: bytes, o2: bytes, e2: bytes,
                             q1: str, q2: str, embedded_in: str) -> dict[str, Any]:
    """Prove create-fself only depends on the input path via the literal string.

    ``o1``/``e1`` come from create-fself on an ELF at staging path ``q1`` and
    ``o2``/``e2`` from the same ELF at ``q2``; ``q1``/``q2`` have the same
    length as the release's embedded ``embedded_in`` path. Substituting the
    paths back yields the release's expected OELF/eboot bytes, so its SHA-256s
    can be compared byte-for-byte with the artifacts extracted from the PKG.
    """
    q1b, q2b, pb = q1.encode(), q2.encode(), embedded_in.encode()
    if len(q1b) != len(q2b) or len(q1b) != len(pb):
        raise ValueError("staging paths must have the embedded path length")
    if not embedded_in.endswith((".elf", ".ELF")):
        raise ValueError(f"embedded path is not an ELF path: {embedded_in!r}")
    if o1.count(q1b) != 1 or o2.count(q2b) != 1:
        raise ValueError("input path must occur exactly once in each oelf")
    if e1.count(q1b) != 1 or e2.count(q2b) != 1:
        raise ValueError("input path must occur exactly once in each eboot")
    o_mask = b"\x00" * len(pb)
    if o1.replace(q1b, o_mask) != o2.replace(q2b, o_mask):
        raise ValueError("oelf depends on more than the literal input path")
    d1 = hashlib.sha256(o1).digest()
    d2 = hashlib.sha256(o2).digest()
    if e1.count(d1) != 1 or e2.count(d2) != 1:
        raise ValueError("eboot must contain each oelf SHA-256 exactly once")
    d_mask = b"\xff" * 32
    if e1.replace(q1b, o_mask).replace(d1, d_mask) != \
            e2.replace(q2b, o_mask).replace(d2, d_mask):
        raise ValueError("eboot depends on more than input path + oelf SHA-256")
    o_candidate = o1.replace(q1b, pb)
    d_candidate = hashlib.sha256(o_candidate).digest()
    e_candidate = e1.replace(q1b, pb).replace(d1, d_candidate)
    return {"oelf_sha256": hashlib.sha256(o_candidate).hexdigest(),
            "oelf_bytes": len(o_candidate),
            "eboot_sha256": hashlib.sha256(e_candidate).hexdigest(),
            "eboot_bytes": len(e_candidate),
            "input_path": embedded_in}


def reproduce_create_fself(create_fself: Path, elf_path: Path, embedded_in: str,
                           work_dir: Path, env: dict[str, str],
                           logs: Path) -> dict[str, Any]:
    """Run create-fself twice from equal-length staging paths and normalize."""
    basename = embedded_in.replace("\\", "/").rsplit("/", 1)[-1]
    if not SAFE_ELF_BASENAME_RE.fullmatch(basename):
        raise ValueError(f"unsafe embedded ELF basename: {basename!r}")
    anchor = Path(work_dir).resolve().anchor or "C:\\"
    drive = Path(anchor)
    stage_base: Path | None = None
    padlen = -1
    for short in ("d58" + os.urandom(1).hex(), "d" + os.urandom(1).hex()):
        candidate = drive / short
        # Q = <base>/<pad>/<basename>: two separator slashes around <pad>.
        prefix_len = len(candidate.as_posix()) + 2
        candidate_pad = len(embedded_in) - prefix_len - len(basename)
        if candidate_pad >= 1:
            stage_base = candidate
            padlen = candidate_pad
            break
    if stage_base is None:
        raise ValueError(f"embedded path too short to stage a length-matched copy: {embedded_in!r}")
    cwd = work_dir / "create_fself"
    if cwd.exists():
        shutil.rmtree(cwd)
    cwd.mkdir(parents=True, exist_ok=True)
    try:
        q1dir = stage_base / ("a" * padlen)
        q2dir = stage_base / ("b" * padlen)
        q1dir.mkdir(parents=True)
        q2dir.mkdir(parents=True)
        q1 = q1dir / basename
        q2 = q2dir / basename
        shutil.copyfile(elf_path, q1)
        shutil.copyfile(elf_path, q2)
        q1s, q2s = q1.as_posix(), q2.as_posix()
        if len(q1s) != len(embedded_in) or len(q2s) != len(embedded_in):
            raise ValueError(f"staged path length mismatch: {len(q1s)} != {len(embedded_in)}")
        outputs: list[tuple[bytes, bytes, int, str]] = []
        for idx, qs in enumerate((q1s, q2s), start=1):
            oelf = cwd / f"candidate{idx}.oelf"
            eboot = cwd / f"candidate{idx}.eboot.bin"
            rc, output = run_tool(
                [str(create_fself), f"-in={qs}", f"-out={oelf}", f"-eboot={eboot}",
                 "--paid", "0x3800000000000011"],
                cwd, env, logs / f"create_fself_{idx}.txt")
            if rc != 0 or not oelf.is_file() or not eboot.is_file():
                raise ValueError(f"create-fself staging run {idx} failed (rc={rc}): "
                                 f"{output.strip()[:300]}")
            outputs.append((oelf.read_bytes(), eboot.read_bytes(), rc, qs))
        (o1, e1, rc1, q1s), (o2, e2, rc2, q2s) = outputs
        proof = normalize_embedded_fself(o1, e1, o2, e2, q1s, q2s, embedded_in)
        proof["exit_codes"] = [rc1, rc2]
        proof["staging_path_length"] = len(q1s)
        return proof
    finally:
        shutil.rmtree(stage_base, ignore_errors=True)


def join_parts(parts: list[dict[str, Any]], files: dict[str, Path], out_path: Path) -> dict[str, Any]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    total = 0
    with out_path.open("wb") as out:
        for part in parts:
            src = files[part["name"]]
            with src.open("rb") as handle:
                while True:
                    block = handle.read(READ_BLOCK)
                    if not block:
                        break
                    out.write(block)
                    digest.update(block)
                    total += len(block)
    return {"bytes": total, "sha256": digest.hexdigest()}


def verify_runtime_staging(checks: Checks, extracted: dict[str, dict[str, Any]],
                           report: dict[str, Any],
                           expected_manifest_sha256: str | None = None,
                           expected_manifest_bytes: int | None = None) -> dict[str, Any]:
    """Fail-closed checks for the runtime-complete /app0 staging shape (321 extras).

    Recomputes from the extracted tree: the 3 boot-required files pinned in
    RUNTIME_BOOT_FILES, three identical prepared-movies manifest copies (not
    the stale action-policy 1df0c144 manifest), and 85/85 movie payloads whose
    bytes/sha256/MP4 tkhd dimensions agree with the manifest entries and are
    uniformly 1280x720.  When supplied, every manifest copy must also equal the
    canonical regenerated uniform720 manifest sha256/bytes pin (370f53cf... /
    292017 for the final v2.1 rebuild).
    """
    out: dict[str, Any] = {"boot": {}, "manifest_copies": {}, "movies": {}}
    extras = (report.get("staging") or {}).get("extras") or []
    extras_by_path = {e.get("path"): e for e in extras if isinstance(e, dict)}

    # 3 boot-required files (report extras + extracted tree, pinned hash/bytes).
    boot_ok = 0
    for rel, want_bytes, want_sha in RUNTIME_BOOT_FILES:
        rec = extras_by_path.get(rel)
        got = extracted.get(rel)
        in_report = (isinstance(rec, dict) and rec.get("bytes") == want_bytes
                     and rec.get("sha256") == want_sha)
        checks.add("runtime", f"runtime.boot.report.{rel}", in_report,
                   f"report_extra={rec}")
        in_tree = (got is not None and got["bytes"] == want_bytes
                   and got["sha256"] == want_sha)
        checks.add("runtime", f"runtime.boot.extract.{rel}", in_tree,
                   f"extracted={got} expected=({want_bytes}, {want_sha})")
        if in_report and in_tree:
            boot_ok += 1
        out["boot"][rel] = {"report": in_report, "extracted": in_tree}
    checks.eq("runtime", "runtime.boot.verified", boot_ok, len(RUNTIME_BOOT_FILES))

    # Three prepared-movies manifest copies, identical, regenerated (not stale).
    copies: dict[str, dict[str, Any]] = {}
    for rel in RUNTIME_MANIFEST_RELPATHS:
        rec = extras_by_path.get(rel)
        got = extracted.get(rel)
        ok_extras = (isinstance(rec, dict) and got is not None
                     and rec.get("sha256") == got["sha256"]
                     and rec.get("bytes") == got["bytes"])
        checks.add("runtime", f"runtime.manifest.report.{rel}", ok_extras,
                   f"report_extra={rec} extracted={got}")
        if got is not None:
            copies[rel] = got
        else:
            checks.add("runtime", f"runtime.manifest.present.{rel}", False, "missing")
    unique_hashes = sorted({c["sha256"] for c in copies.values()})
    checks.add("runtime", "runtime.manifest.copies_identical",
               len(copies) == len(RUNTIME_MANIFEST_RELPATHS) and len(unique_hashes) == 1,
               f"hashes={unique_hashes}")
    if copies:
        first = next(iter(copies.values()))
        checks.add("runtime", "runtime.manifest.not_stale_action_policy",
                   first["sha256"] != PREPARED_MOVIES_SHA256,
                   f"sha256={first['sha256']} must differ from stale action-policy "
                   f"{PREPARED_MOVIES_SHA256}")
    out["manifest_copies"] = {"copies": copies, "unique_hashes": unique_hashes}
    if expected_manifest_sha256 is not None:
        got_hashes = [copies[r]["sha256"] for r in sorted(copies)]
        checks.add("runtime", "runtime.manifest.expected_sha256",
                   len(copies) == len(RUNTIME_MANIFEST_RELPATHS)
                   and all(c["sha256"] == expected_manifest_sha256 for c in copies.values()),
                   f"actual={got_hashes} expected={expected_manifest_sha256}")
        if expected_manifest_bytes is not None:
            got_bytes = [copies[r]["bytes"] for r in sorted(copies)]
            checks.add("runtime", "runtime.manifest.expected_bytes",
                       len(copies) == len(RUNTIME_MANIFEST_RELPATHS)
                       and all(c["bytes"] == expected_manifest_bytes for c in copies.values()),
                       f"actual={got_bytes} expected={expected_manifest_bytes}")
    return out


def verify_runtime_movies(checks: Checks, root: Path,
                          extracted: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Parse the extracted uniform720 prepared manifest and check 85 payloads."""
    manifest_path = root / RUNTIME_MANIFEST_RELPATHS[0]
    out: dict[str, Any] = {
        "manifest_present": manifest_path.is_file(),
        "manifest_output_bytes": None,
        "actual_movie_bytes": 0,
        "entry_count": 0,
        "mismatch_indices": [],
        "missing_indices": [],
        "dims_histogram": {},
        "non_uniform_dims_indices": [],
    }
    if not manifest_path.is_file():
        checks.add("runtime", "runtime.movies.manifest_present", False, str(manifest_path))
        return out
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        checks.add("runtime", "runtime.movies.manifest_parse", False, str(exc))
        return out
    checks.add("runtime", "runtime.movies.manifest_parse", True, "ok")
    videos = manifest.get("videos") if isinstance(manifest, dict) else None
    if not isinstance(videos, list) or not videos:
        checks.add("runtime", "runtime.movies.manifest_videos", False, "missing/empty videos")
        return out
    checks.eq("runtime", "runtime.movies.entry_count", len(videos), RUNTIME_MOVIE_COUNT)
    summary = manifest.get("summary") if isinstance(manifest.get("summary"), dict) else {}
    out["entry_count"] = len(videos)
    out["manifest_output_bytes"] = summary.get("output_bytes")
    mismatch_indices: list[int] = []
    missing_indices: list[int] = []
    dims_hist: dict[str, int] = {}
    non_uniform: list[int] = []
    actual_total = 0
    for pos, entry in enumerate(videos):
        if not isinstance(entry, dict):
            mismatch_indices.append(pos)
            continue
        idx = entry.get("index", pos)
        rel = entry.get("output_relpath")
        claimed = entry.get("output") if isinstance(entry.get("output"), dict) else {}
        if not isinstance(rel, str) or not isinstance(idx, int):
            mismatch_indices.append(pos)
            continue
        got = extracted.get(rel)
        if got is None:
            missing_indices.append(idx)
            mismatch_indices.append(idx)
            continue
        path = root / rel
        size = got["bytes"]
        sha = got["sha256"]
        actual_total += size
        try:
            dims = mp4_tkhd_dimensions(path.read_bytes())
        except OSError:
            dims = None
        dim_key = "unknown" if dims is None else f"{int(round(dims[0]))}x{int(round(dims[1]))}"
        dims_hist[dim_key] = dims_hist.get(dim_key, 0) + 1
        if dims is None or (int(round(dims[0])), int(round(dims[1]))) != UNIFORM_DIMS:
            non_uniform.append(idx)
        bytes_ok = size == claimed.get("bytes")
        sha_ok = sha == claimed.get("sha256")
        dims_ok = dims is not None and (
            int(round(dims[0])) == claimed.get("width")
            and int(round(dims[1])) == claimed.get("height"))
        if not (bytes_ok and sha_ok and dims_ok):
            mismatch_indices.append(idx)
    checks.eq("runtime", "runtime.movies.missing_indices", missing_indices, [])
    checks.eq("runtime", "runtime.movies.mismatch_indices", mismatch_indices, [])
    checks.add("runtime", "runtime.movies.all_uniform_1280x720", non_uniform == [],
               f"non_uniform={non_uniform[:10]} histogram={dims_hist}")
    checks.add("runtime", "runtime.movies.dims_histogram_uniform_only",
               sorted(dims_hist.keys()) == [f"{UNIFORM_DIMS[0]}x{UNIFORM_DIMS[1]}"],
               f"histogram={dims_hist}")
    checks.eq("runtime", "runtime.movies.actual_total_bytes",
              actual_total, BUNDLE_TOTALS["loose_bytes"])
    checks.eq("runtime", "runtime.movies.manifest_output_bytes",
              summary.get("output_bytes"), actual_total)
    out.update({
        "actual_movie_bytes": actual_total,
        "mismatch_indices": mismatch_indices,
        "missing_indices": missing_indices,
        "dims_histogram": dims_hist,
        "non_uniform_dims_indices": non_uniform,
    })
    return out


def verify_extracted_tree(checks: Checks, root: Path, report: dict[str, Any],
                          reference_dir: Path | None,
                          expected_shader_hashes: dict[str, str] | None,
                          expected_eboot: dict[str, Any],
                          runtime_staging: bool = False,
                          expected_manifest_sha256: str | None = None,
                          expected_manifest_bytes: int | None = None) -> dict[str, Any]:
    """Hash every extracted uroot file and cross-check report/reference/extras."""
    extracted: dict[str, dict[str, Any]] = {}
    if not root.is_dir():
        checks.add("pkg", "pkg.extract.root", False, f"missing extract root {root}")
        return {"files": 0, "mismatches": ["missing root"]}
    mismatches: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        info = file_info(path)
        extracted[rel] = info
    checks.add("pkg", "pkg.extract.file_count",
               len(extracted) >= 100, f"extracted {len(extracted)} files under uroot")
    validation = report.get("validation") if isinstance(report.get("validation"), dict) else {}
    ext = validation.get("pkg_extract") if isinstance(validation.get("pkg_extract"), dict) else {}

    # Every inner-PFS staged file recorded in package-report.json (staging.files
    # minus PKG header entries such as icon0.png/param.sfo) must be extracted
    # under uroot/ with identical bytes and SHA-256. PkgTool additionally emits
    # the generated ``sce_sys/keystone`` file under uroot/ (not a staged input).
    inner_staged = inner_staged_files(report)
    inner_ok = 0
    for rec in inner_staged:
        rel = rec.get("path")
        got = extracted.get(rel)
        if got is None:
            mismatches.append(f"missing inner staged file {rel}")
            checks.add("pkg", f"pkg.extract.inner.{rel}", False, "missing from pkg_extract")
            continue
        if got["sha256"] == rec.get("sha256") and got["bytes"] == rec.get("bytes"):
            inner_ok += 1
        else:
            mismatches.append(f"inner staged mismatch {rel}")
            checks.add("pkg", f"pkg.extract.inner.{rel}", False,
                       f"actual={got} expected={rec}")
    checks.eq("pkg", "pkg.extract.inner.verified", inner_ok, len(inner_staged))
    checks.eq("pkg", "pkg.extract.report_checked", ext.get("checked_files"), len(inner_staged))
    checks.eq("pkg", "pkg.extract.report_matched", ext.get("matched_files"), len(inner_staged))
    expected_set = {rec["path"] for rec in inner_staged} | {"sce_sys/keystone"}
    unexpected = sorted(set(extracted) - expected_set)
    checks.eq("pkg", "pkg.extract.unexpected_files", unexpected, [])
    checks.add("pkg", "pkg.extract.keystone", "sce_sys/keystone" in extracted,
               f"keystone present={extracted.get('sce_sys/keystone')}")
    checks.add("pkg", "pkg.extract.mismatches", not mismatches, "; ".join(mismatches[:10]))

    # eboot.bin inside PKG.
    eboot_rel = "eboot.bin"
    eb = extracted.get(eboot_rel)
    eboot_scan: dict[str, Any] = {}
    if eb:
        checks.eq("final", "pkg.eboot.sha256_report", eb["sha256"],
                  report.get("app", {}).get("eboot", {}).get("sha256"))
        checks.eq("final", "pkg.eboot.bytes_report", eb["bytes"],
                  report.get("app", {}).get("eboot", {}).get("bytes"))
        checks.eq("final", "pkg.eboot.magic", magic_of(root / eboot_rel), FSELF_MAGIC)
        checks.add("final", "pkg.eboot.not_v20", eb["sha256"] != V20_EBOOT_SHA256,
                   f"extracted eboot sha256={eb['sha256']} must differ from v2.0 {V20_EBOOT_SHA256}")
        checks.add("final", "pkg.eboot.not_forbidden",
                   eb["sha256"] not in FORBIDDEN_EBOOT_SHA256,
                   f"extracted eboot sha256={eb['sha256']} "
                   f"reason={FORBIDDEN_EBOOT_SHA256.get(eb['sha256'], 'ok')}")
        eboot_bytes = (root / eboot_rel).read_bytes()
        eboot_scan = scan_elf_tokens(eboot_bytes)
        checks.add("elfscan", "pkg.eboot.no_forbidden_host_tokens",
                   not eboot_scan["forbidden_host_tokens"],
                   f"tokens={eboot_scan['forbidden_host_tokens']}")
        checks.add("elfscan", "pkg.eboot.shader_literal_nul_wrapped",
                   eboot_scan["shader_literal_count"] == 1
                   and eboot_scan["shader_literal_nul_wrapped_count"] == 1,
                   f"shader_literal={eboot_scan['shader_literal_count']} "
                   f"nul_wrapped={eboot_scan['shader_literal_nul_wrapped_count']}")
        if expected_eboot:
            checks.eq("final", "pkg.eboot.expected", eb["sha256"], expected_eboot.get("sha256"))
    else:
        checks.add("final", "pkg.eboot.present", False, "eboot.bin missing from pkg_extract")

    # Bundle manifest + packs + loose videos against report/reference.
    manifest_rel = "assets/manifest.json"
    mf = extracted.get(manifest_rel)
    checks.add("bundle", "pkg.assets.manifest.present", mf is not None, manifest_rel)
    if mf:
        checks.eq("bundle", "pkg.assets.manifest.sha256", mf["sha256"], BUNDLE_MANIFEST_SHA256)
        checks.eq("bundle", "pkg.assets.manifest.bytes", mf["bytes"], 1131680)
    prepared_rel = "assets/prepared_movies_manifest.json"
    pm = extracted.get(prepared_rel)
    checks.add("bundle", "pkg.prepared_movies.present", pm is not None, prepared_rel)
    if pm and not runtime_staging:
        checks.eq("bundle", "pkg.prepared_movies.sha256", pm["sha256"], PREPARED_MOVIES_SHA256)
        checks.eq("bundle", "pkg.prepared_movies.bytes", pm["bytes"], PREPARED_MOVIES_BYTES)

    # Extras recorded in the report (5 shaders + prepared manifest) must match.
    extras = report.get("staging", {}).get("extras", [])
    if isinstance(extras, list):
        for item in extras:
            if not isinstance(item, dict):
                continue
            rel = item.get("path")
            if not isinstance(rel, str) or not rel.startswith("assets/"):
                continue
            got = extracted.get(rel)
            if got is None:
                mismatches.append(f"missing staged extra {rel}")
                checks.add("extras", f"pkg.extra.{rel}", False, "missing from pkg_extract")
                continue
            ok = got["sha256"] == item.get("sha256") and got["bytes"] == item.get("bytes")
            checks.add("extras", f"pkg.extra.{rel}", ok,
                       f"extracted={got} report bytes={item.get('bytes')} sha={item.get('sha256')}")
    shader_names = sorted(expected_shader_hashes) if expected_shader_hashes else sorted(SHADER_NAMES)
    shader_rels = sorted(rel for rel in extracted if rel.startswith("assets/shaders/"))
    shader_expect = sorted(f"assets/shaders/{name}" for name in shader_names)
    checks.add("extras", "pkg.shaders.all_present",
               all(rel in extracted for rel in shader_expect),
               f"found={shader_rels} expected>={shader_expect}")
    checks.add("extras", "pkg.shaders.count", len(shader_rels) == len(shader_names),
               f"found {len(shader_rels)} shader files: {shader_rels} expected={len(shader_names)}")
    checks.eq("extras", "pkg.shaders.names",
              {rel.rsplit("/", 1)[-1] for rel in shader_rels}, set(shader_names))
    for name in shader_names:
        rel = f"assets/shaders/{name}"
        got = extracted.get(rel)
        if expected_shader_hashes and name in expected_shader_hashes:
            checks.add("extras", f"pkg.shader.present.{name}", got is not None, rel)
            checks.eq("extras", f"pkg.shader.expected.{name}",
                      got["sha256"] if got else None, expected_shader_hashes[name])

    runtime_info: dict[str, Any] = {}
    if runtime_staging:
        runtime_info = verify_runtime_staging(
            checks, extracted, report,
            expected_manifest_sha256=expected_manifest_sha256,
            expected_manifest_bytes=expected_manifest_bytes)
        movies_info = verify_runtime_movies(checks, root, extracted)
        runtime_info["movies"] = movies_info

    # Full bundle v2 payload check when the committed reference manifest is present.
    if reference_dir is not None and (reference_dir / "manifest.json").is_file():
        try:
            ref_manifest = json.loads((reference_dir / "manifest.json").read_text(encoding="utf-8"))
            checks.eq("bundle", "reference.manifest.schema", ref_manifest.get("schema"), MANIFEST_SCHEMA)
            checks.eq("bundle", "reference.manifest.build_id", ref_manifest.get("build_id"), BUNDLE_BUILD_ID)
            packs = ref_manifest.get("packs") or []
            entries = ref_manifest.get("entries") or []
            checks.eq("bundle", "reference.manifest.packs", len(packs), BUNDLE_TOTALS["packs"])
            checks.eq("bundle", "reference.manifest.entries", len(entries), BUNDLE_TOTALS["entries"])
            pack_ok = 0
            for pack in packs:
                rel = "assets/" + str(pack.get("path"))
                got = extracted.get(rel)
                if got and got["sha256"] == pack.get("sha256") and got["bytes"] == pack.get("bytes"):
                    pack_ok += 1
                else:
                    mismatches.append(f"pack mismatch {rel}")
            checks.eq("bundle", "pkg.packs.verified", pack_ok, len(packs))
            loose_total = 0
            loose_ok = 0
            for entry in entries:
                if entry.get("storage") != "loose":
                    continue
                loose_total += 1
                rel = "assets/" + str(entry.get("path"))
                got = extracted.get(rel)
                if got and got["sha256"] == entry.get("sha256") and got["bytes"] == entry.get("size"):
                    loose_ok += 1
                else:
                    mismatches.append(f"loose mismatch {rel}")
            checks.eq("bundle", "pkg.loose.verified", loose_ok, BUNDLE_TOTALS["loose_entries"])
            checks.eq("bundle", "pkg.loose.total", loose_total, BUNDLE_TOTALS["loose_entries"])
        except (OSError, ValueError, TypeError) as exc:
            checks.add("bundle", "reference.manifest.parse", False, str(exc))
    else:
        checks.add("bundle", "reference.manifest.available", False,
                   f"reference manifest not provided/readable under {reference_dir}")

    # App support files expected from the OpenOrbis toolchain.
    for rel in ("sce_sys/about/right.sprx", "sce_module/libc.prx", "sce_module/libSceFios2.prx"):
        checks.add("pkg", f"pkg.appfile.{rel}", rel in extracted, rel)

    return {"files": len(extracted), "mismatches": mismatches,
            "eboot": extracted.get(eboot_rel), "eboot_scan": eboot_scan,
            "runtime": runtime_info,
            "shaders": {name: extracted.get(f"assets/shaders/{name}")
                        for name in shader_names}}


# ---------------------------------------------------------------------------
# Core verification
# ---------------------------------------------------------------------------

def verify_local_release(
    *,
    files: dict[str, Path],
    checks: Checks,
    expected_elf_sha256: str,
    expected_elf_bytes: int | None,
    release_api: dict[str, Any] | None,
    tag: str,
    reference_dir: Path | None,
    toolchain: Path | None,
    work_dir: Path,
    expected_shader_hashes: dict[str, str] | None,
    elf_path: Path | None,
    skip_pkgtool: bool,
    p30_verifier: Path | None,
    p30_reference_dir: Path | None,
    offline: bool = False,
    sha256sums_text: str | None = None,
    full_pkg_path: Path | None = None,
    delivery_meta: dict[str, Any] | None = None,
    staging_mode: str = "minimal",
    expected_pkg_sha256: str | None = None,
    expected_pkg_bytes: int | None = None,
    expected_manifest_sha256: str | None = None,
    expected_manifest_bytes: int | None = None,
) -> dict[str, Any]:
    """Verify a local release directory / downloaded asset set. Mutates checks."""
    full_file_mode = full_pkg_path is not None
    out: dict[str, Any] = {"files": {}, "api": release_api, "pkgtool": {}, "extract": {},
                           "report": {}, "build_info": {}, "reproduce": {},
                           "elf_proof": {}, "p30_verifier": {}, "full_pkg": {},
                           "delivery": {}, "runtime": {}}

    # -- presence & hashes of the shipped files -----------------------------
    file_info_map: dict[str, dict[str, Any]] = {}
    for name, path in sorted(files.items()):
        if not path.is_file():
            checks.add("files", f"file.exists.{name}", False, f"missing {path}")
            continue
        info = file_info(path)
        file_info_map[name] = info
    out["files"] = file_info_map

    # -- full-file delivery (single .pkg from a >3 GiB host) -----------------
    full_info: dict[str, Any] | None = None
    if full_file_mode:
        assert full_pkg_path is not None
        if not full_pkg_path.is_file():
            checks.add("delivery", "full_file.exists", False, f"missing {full_pkg_path}")
        else:
            full_info = file_info_digests(full_pkg_path)
            full_info["path"] = str(full_pkg_path)
            out["full_pkg"] = full_info
            checks.add("delivery", "full_file.exists", True, str(full_pkg_path))
            checks.add("delivery", "full_file.single_file",
                       full_pkg_path.suffix.lower() == ".pkg", f"name={full_pkg_path.name}")
            checks.add("delivery", "full_file.not_split_part",
                       not bool(SPLIT_PART_RE.search(full_pkg_path.name)),
                       f"name={full_pkg_path.name}")
            checks.add("delivery", "full_file.not_test_label",
                       "TEST-INCOMPLETE-NOT-RELEASE" not in full_pkg_path.name,
                       f"name={full_pkg_path.name}")
            checks.add("delivery", "full_file.magic", full_info["magic"] == PKG_MAGIC,
                       full_info["magic"])
            checks.add("delivery", "full_file.not_v20",
                       full_info["sha256"] != V20_PKG_SHA256,
                       f"sha256={full_info['sha256']} must differ from v2.0")
            if expected_pkg_sha256:
                checks.eq("delivery", "full_file.expected_sha256",
                          full_info["sha256"], expected_pkg_sha256)
            if expected_pkg_bytes is not None:
                checks.eq("delivery", "full_file.expected_bytes",
                          full_info["bytes"], expected_pkg_bytes)
        part_like = sorted(n for n in file_info_map if SPLIT_PART_RE.search(n))
        checks.eq("delivery", "delivery.no_split_part_files", part_like, [])
        if delivery_meta is not None:
            meta = delivery_meta
            page = meta.get("downloadPage") or meta.get("url")
            checks.add("delivery", "delivery.host_url",
                       isinstance(page, str) and page.startswith("https://"),
                       f"url={page!r}")
            checks.add("delivery", "delivery.not_interim_label",
                       "TEST-INCOMPLETE-NOT-RELEASE" not in str(meta.get("label", ""))
                       and "TEST-INCOMPLETE-NOT-RELEASE" not in str(meta.get("name", "")),
                       f"label={meta.get('label')!r} name={meta.get('name')!r}")
            if full_info is not None:
                if "size" in meta:
                    checks.eq("delivery", "delivery.size", meta.get("size"), full_info["bytes"])
                if "sha256" in meta:
                    checks.eq("delivery", "delivery.sha256", meta.get("sha256"),
                              full_info["sha256"])
                if "md5" in meta:
                    checks.eq("delivery", "delivery.md5", meta.get("md5"), full_info["md5"])
                if isinstance(meta.get("name"), str):
                    checks.add("delivery", "delivery.name",
                               meta["name"] == full_pkg_path.name
                               or meta["name"].endswith(".pkg"),
                               f"name={meta.get('name')!r} file={full_pkg_path.name}")
            out["delivery"] = {"metadata": meta}

    # -- API (live) checks ---------------------------------------------------
    api_assets: dict[str, dict[str, Any]] = {}
    if release_api is not None:
        assets = release_api["assets"]
        api_assets = assets
        checks.eq("api", "api.tag", release_api["tag_name"], tag)
        checks.add("api", "api.release_id_distinct_v20",
                   release_api["id"] != V20_RELEASE_ID,
                   f"release id={release_api['id']} must differ from v2.0 id {V20_RELEASE_ID}")
        checks.add("api", "api.tag_distinct_v20", tag != V20_TAG, f"tag={tag}")
        checks.add("api", "api.not_draft", release_api["draft"] is False, "draft=false")
        expected_names = {n for n in file_info_map}
        # Parts/metadata are validated fully below; here exact set must match.
        checks.add("api", "api.asset_names",
                   set(assets) == set(files),
                   f"api={sorted(assets)} local={sorted(files)}")
        for name, asset in assets.items():
            local = file_info_map.get(name)
            if local is None:
                continue
            checks.eq("api", f"api.size.{name}", asset["size"], local["bytes"])
            digest = asset.get("digest")
            if isinstance(digest, str) and digest.startswith("sha256:"):
                checks.eq("api", f"api.digest.{name}", digest[len("sha256:"):], local["sha256"])
            else:
                checks.add("api", f"api.digest.{name}", False,
                           "GitHub asset digest absent (fail closed)")
        out["api_assets"] = {n: {"id": a["id"], "size": a["size"], "digest": a["digest"],
                                 "url": a["url"]} for n, a in assets.items()}
    elif offline:
        checks.add("api", "api.metadata", True,
                   "skipped: local offline artifact verification (no GitHub metadata)")
    elif full_file_mode:
        checks.add("api", "api.metadata", True,
                   "skipped: single full-file host delivery (no GitHub release metadata)")
    else:
        checks.add("api", "api.metadata", False, "no live GitHub release metadata supplied")

    # -- release-manifest.json ----------------------------------------------
    manifest: dict[str, Any] | None = None
    mf_path = files.get(MANIFEST_NAME)
    if mf_path and mf_path.is_file():
        try:
            manifest = parse_release_manifest(json.loads(mf_path.read_text(encoding="utf-8")),
                                              allow_full_file=full_file_mode)
            checks.add("split", "manifest.parse", True,
                       f"schema={manifest['schema']} single_file={manifest.get('single_file', False)}")
            checks.add("split", "manifest.schema",
                       manifest["schema"] in (RELEASE_SCHEMA, RELEASE_SCHEMA_SINGLE)
                       and (manifest["schema"] != RELEASE_SCHEMA_SINGLE or full_file_mode),
                       manifest["schema"])
        except (OSError, ValueError) as exc:
            checks.add("split", "manifest.parse", False, str(exc))
    elif full_file_mode:
        checks.add("split", "manifest.optional_full_file", True,
                   "release-manifest.json absent; full-file delivery uses full .pkg identity")
    else:
        checks.add("split", "manifest.exists", False, f"{MANIFEST_NAME} missing")
    pkg_bytes = pkg_sha = None
    chunk_bytes = None
    parts: list[dict[str, Any]] = []
    hash_map: dict[str, dict[str, Any]] = dict(file_info_map)
    if full_info is not None:
        hash_map[PKG_NAME] = {"bytes": full_info["bytes"], "sha256": full_info["sha256"]}
    if manifest:
        pkg = manifest["package"]
        pkg_bytes, pkg_sha = pkg["bytes"], pkg["sha256"]
        chunk_bytes = manifest["split"]["chunk_bytes"] or None
        parts = manifest["parts"]
        checks.eq("split", "manifest.package.name", pkg["name"], PKG_NAME)
        checks.add("split", "manifest.package.not_v20", pkg_sha != V20_PKG_SHA256,
                   f"pkg sha256={pkg_sha} must differ from v2.0 {V20_PKG_SHA256}")
        if full_file_mode:
            if full_info is not None:
                checks.eq("delivery", "delivery.manifest_pkg_sha256",
                          pkg_sha, full_info["sha256"])
                checks.eq("delivery", "delivery.manifest_pkg_bytes",
                          pkg_bytes, full_info["bytes"])
            non_full_parts = [p["name"] for p in parts if p["name"] != PKG_NAME]
            checks.add("delivery", "delivery.manifest_no_split_parts",
                       not non_full_parts and len(parts) <= 1,
                       f"parts={[p['name'] for p in parts]}")
            if manifest.get("single_file"):
                checks.add("delivery", "delivery.manifest_single_file",
                           manifest["schema"] == RELEASE_SCHEMA_SINGLE and not parts,
                           f"schema={manifest['schema']} parts={len(parts)}")
        out["report"]["manifest"] = manifest
        # Shipped metadata file hashes vs manifest.files.
        listed = {item["name"]: item for item in manifest["files"]}
        for item in manifest["files"]:
            local = file_info_map.get(item["name"])
            checks.add("split", f"manifest.file.{item['name']}.present", local is not None,
                       item["name"])
            if local is None:
                continue
            checks.eq("split", f"manifest.file.{item['name']}.sha256", local["sha256"], item["sha256"])
            checks.eq("split", f"manifest.file.{item['name']}.bytes", local["bytes"], item["bytes"])
        # Parts: present, hashes/sizes match manifest, each < ceil, exactly chunked.
        for part in parts:
            name = part["name"]
            local = hash_map.get(name)
            checks.add("split", f"part.{name}.present", local is not None, name)
            if local is None:
                continue
            checks.eq("split", f"part.{name}.sha256", local["sha256"], part["sha256"])
            checks.eq("split", f"part.{name}.bytes", local["bytes"], part["bytes"])
            if not full_file_mode:
                checks.add("split", f"part.{name}.under_2gib", local["bytes"] <= MAX_ASSET_BYTES,
                           f"bytes={local['bytes']}")
            checks.add("split", f"part.{name}.not_v20_part",
                       not any(local["sha256"] == v[2] for v in (V20_PART_AA, V20_PART_AB)),
                       f"sha256={local['sha256']} must differ from v2.0 parts")
        # Exact file set = parts + manifest + sums + manifest.files.
        expected_set = ({p["name"] for p in parts if p["name"] != PKG_NAME}
                        | {MANIFEST_NAME, SUMS_NAME} | set(listed))
        if full_file_mode and manifest.get("single_file") and PKG_NAME in file_info_map:
            expected_set |= {PKG_NAME}
        checks.eq("split", "split.file_set_exact", set(file_info_map), expected_set,
                  f"extra={sorted(set(file_info_map) - expected_set)} "
                  f"missing={sorted(expected_set - set(file_info_map))}")
    elif full_file_mode and full_info is not None:
        pkg_bytes, pkg_sha = full_info["bytes"], full_info["sha256"]
        checks.add("delivery", "delivery.pkg_identity_from_full_file", True,
                   f"bytes={pkg_bytes} sha256={pkg_sha}")

    # -- SHA256SUMS.txt -------------------------------------------------------
    sums_path = files.get(SUMS_NAME)
    sums_entries: dict[str, str] = {}
    if sums_path and sums_path.is_file():
        text = sha256sums_text if sha256sums_text is not None else \
            sums_path.read_text(encoding="utf-8", errors="replace")
        entries, errors = parse_sha256sums(text)
        checks.add("split", "sums.parse", not errors, "; ".join(errors[:5]))
        for digest, name in entries:
            if name in sums_entries:
                checks.add("split", f"sums.unique.{name}", False, "duplicate entry")
            sums_entries[name] = digest
        for name, digest in sums_entries.items():
            local = hash_map.get(name)
            checks.add("split", f"sums.cover.{name}", local is not None, "not a shipped file")
            if local is not None:
                checks.eq("split", f"sums.hash.{name}", local["sha256"], digest)
        if full_file_mode and full_info is not None:
            m = re.search(r"^#\s*full_package=\S+\s+bytes=(\d+)\s+sha256=([0-9a-f]{64})\s*$",
                          text, re.MULTILINE)
            if m:
                checks.eq("delivery", "delivery.sums_full_pkg_sha256",
                          m.group(2), full_info["sha256"])
                checks.eq("delivery", "delivery.sums_full_pkg_bytes",
                          int(m.group(1)), full_info["bytes"])
        if full_file_mode:
            if manifest and manifest.get("single_file"):
                required_sums = {PKG_NAME, REPORT_NAME, BUILD_INFO_NAME,
                                 REPRODUCE_NAME, MANIFEST_NAME}
            else:
                required_sums = ({p["name"] for p in parts if p["name"] != PKG_NAME}
                                 | {REPORT_NAME, BUILD_INFO_NAME, REPRODUCE_NAME,
                                    MANIFEST_NAME}) if manifest else set()
        else:
            required_sums = ({p["name"] for p in parts}
                             | {REPORT_NAME, BUILD_INFO_NAME, REPRODUCE_NAME,
                                MANIFEST_NAME}) if manifest else set()
        if required_sums:
            checks.eq("split", "sums.coverage_set", set(sums_entries), required_sums)
        out["report"]["sums_entries"] = len(sums_entries)
    else:
        checks.add("split", "sums.exists", False, f"{SUMS_NAME} missing")

    # -- package-report.json --------------------------------------------------
    runtime_staging = False
    report: dict[str, Any] = {}
    report_path = files.get(REPORT_NAME)
    if report_path and report_path.is_file():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            checks.add("report", "report.parse", isinstance(report, dict), "ok")
        except (OSError, ValueError) as exc:
            checks.add("report", "report.parse", False, str(exc))
            report = {}
    else:
        checks.add("report", "report.exists", False, f"{REPORT_NAME} missing")
    if isinstance(report, dict) and report:
        staging_extras_raw = (report.get("staging") or {}).get("extras")
        if staging_mode == "runtime-complete":
            runtime_staging = True
        elif staging_mode == "minimal":
            runtime_staging = False
        else:  # auto: >16 extras means the runtime-complete /app0 staging shape
            runtime_staging = isinstance(staging_extras_raw, list) and len(staging_extras_raw) > 16
        out["runtime"]["staging_mode_requested"] = staging_mode
        out["runtime"]["runtime_staging"] = runtime_staging
        checks.eq("report", "report.schema", report.get("schema"), REPORT_SCHEMA)
        checks.eq("report", "report.status", report.get("status"), "ok")
        checks.eq("report", "report.mode", report.get("mode"), "full")
        checks.eq("report", "report.dry_run", report.get("dry_run"), False)
        app = report.get("app") or {}
        elf = app.get("elf") or {}
        eboot = app.get("eboot") or {}
        checks.eq("report", "report.app.elf.magic", elf.get("magic"), ELF_MAGIC)
        checks.eq("report", "report.app.eboot.magic", eboot.get("magic"), FSELF_MAGIC)
        checks.eq("report", "report.app.fself", app.get("fself"), "created-from-elf")
        # Final-ELF identity group (exit 3 if only these fail).
        checks.eq("final", "elf.report_sha256_expected", elf.get("sha256"), expected_elf_sha256,
                  "package-report app.elf.sha256 must equal the expected final p92 ELF")
        checks.add("final", "elf.report_not_v20", elf.get("sha256") != V20_ELF_SHA256,
                   f"report ELF sha256={elf.get('sha256')} must differ from v2.0 {V20_ELF_SHA256}")
        checks.add("final", "elf.report_not_forbidden",
                   elf.get("sha256") not in FORBIDDEN_ELF_SHA256,
                   f"report ELF sha256={elf.get('sha256')} "
                   f"reason={FORBIDDEN_ELF_SHA256.get(str(elf.get('sha256')), 'ok')}")
        if expected_elf_bytes is not None:
            checks.eq("final", "elf.report_bytes_expected", elf.get("bytes"), expected_elf_bytes)
        checks.add("final", "eboot.report_not_v20", eboot.get("sha256") != V20_EBOOT_SHA256,
                   f"report eboot sha256={eboot.get('sha256')} must differ from v2.0")
        checks.add("final", "eboot.report_not_forbidden",
                   eboot.get("sha256") not in FORBIDDEN_EBOOT_SHA256,
                   f"report eboot sha256={eboot.get('sha256')} "
                   f"reason={FORBIDDEN_EBOOT_SHA256.get(str(eboot.get('sha256')), 'ok')}")
        checks.add("report", "report.elf.bytes_positive",
                   is_int(elf.get("bytes")) and elf.get("bytes", 0) > 0, f"elf bytes={elf.get('bytes')}")
        checks.add("report", "report.eboot.bytes_positive",
                   is_int(eboot.get("bytes")) and eboot.get("bytes", 0) > 0, f"eboot bytes={eboot.get('bytes')}")

        bundle = report.get("bundle") or {}
        checks.eq("report", "report.bundle.mode", bundle.get("mode"), "full")
        # package-report.json records build_id under bundle.lock and bundle.manifest.
        checks.eq("report", "report.bundle.build_id",
                  (bundle.get("lock") or {}).get("build_id"), BUNDLE_BUILD_ID)
        checks.eq("report", "report.bundle.manifest.build_id",
                  (bundle.get("manifest") or {}).get("build_id"), BUNDLE_BUILD_ID)
        ref = bundle.get("reference") or {}
        checks.eq("report", "report.ref.kind", ref.get("reference_kind"), "versioned-reference-json")
        checks.eq("report", "report.ref.label", ref.get("reference_label"), BUNDLE_LABEL)
        checks.eq("report", "report.ref.verified", ref.get("reference_verified"), True)
        meta = ref.get("reference_meta") or {}
        checks.eq("report", "report.ref.meta.schema", meta.get("schema"), REFERENCE_SCHEMA)
        checks.eq("report", "report.ref.meta.file_sha256", meta.get("reference_file_sha256"),
                  BUNDLE_REFERENCE_FILE_SHA256)
        counts = bundle.get("counts") or {}
        checks.eq("report", "report.bundle.counts", counts,
                  {k: BUNDLE_TOTALS[k] for k in ("entries", "packs", "loose_entries")} |
                  {"packed_entries": BUNDLE_TOTALS["packed_entries"], "loose_hashes_verified": 85})
        bm = bundle.get("manifest") or {}
        checks.eq("report", "report.bundle.manifest.sha256", bm.get("sha256"), BUNDLE_MANIFEST_SHA256)
        checks.eq("report", "report.bundle.manifest.bytes", bm.get("bytes"), 1131680)
        checks.eq("report", "report.bundle.lock.sha256", (bundle.get("lock") or {}).get("sha256"),
                  BUNDLE_LOCK_SHA256)
        aux = bundle.get("aux") or {}
        checks.eq("report", "report.bundle.aux.index",
                  (aux.get("sha256_index.json") or {}).get("sha256"), BUNDLE_INDEX_SHA256)
        checks.eq("report", "report.bundle.aux.sums",
                  (aux.get("SHA256SUMS") or {}).get("sha256"), BUNDLE_SUMS_SHA256)
        totals = bundle.get("totals") or {}
        for key in ("pack_bytes", "loose_bytes", "total_bytes", "budget_bytes", "budget_headroom"):
            checks.eq("report", f"report.bundle.total.{key}", totals.get(key), BUNDLE_TOTALS[key])
        checks.eq("report", "report.bundle.budget_compliant", totals.get("budget_compliant"), True)
        checks.eq("report", "report.bundle.loose_verified",
                  counts.get("loose_hashes_verified"), BUNDLE_TOTALS["loose_entries"])

        validation = report.get("validation") or {}
        pv = validation.get("pkg_validate") or {}
        checks.eq("report", "report.validate.exit", pv.get("exit_code"), 0)
        checks.eq("report", "report.validate.ok", pv.get("ok_checks"), 28)
        checks.eq("report", "report.validate.fail", pv.get("fail_checks"), 0)
        checks.eq("report", "report.validate.types", pv.get("ok_types"),
                  {"Limit": 1, "Hash": 25, "Signature": 2})
        pe = validation.get("pkg_extract") or {}
        checks.eq("report", "report.extract.exit", pe.get("exit_code"), 0)
        checks.add("report", "report.extract.matched",
                   is_int(pe.get("checked_files")) and pe.get("checked_files", 0) >= 100
                   and pe.get("matched_files") == pe.get("checked_files"),
                   f"checked={pe.get('checked_files')} matched={pe.get('matched_files')}")
        checks.eq("report", "report.extract.mismatches", pe.get("mismatches"), [])
        checks.eq("report", "report.extract.root", pe.get("root"), "uroot")
        pl = validation.get("pkg_listentries") or {}
        checks.add("report", "report.listentries.count",
                   is_int(pl.get("entries")) and pl.get("entries", 0) >= 14, f"entries={pl.get('entries')}")
        checks.eq("report", "report.listentries.sfo", pl.get("has_param_sfo"), True)
        checks.eq("report", "report.listentries.icon", pl.get("has_icon0_png"), True)
        checks.eq("report", "report.reference_verified", validation.get("reference_verified"), True)
        budget = validation.get("budget") or {}
        checks.eq("report", "report.budget.compliant", budget.get("compliant"), True)
        checks.eq("report", "report.bundle_manifest.exit",
                  (validation.get("bundle_manifest") or {}).get("exit_code"), 0)

        # Extras: expected GNM .sb shaders (baseline 5 or dynamic p92 set) + prepared movies manifest.
        shader_names = sorted(expected_shader_hashes) if expected_shader_hashes else sorted(SHADER_NAMES)
        extras = (report.get("staging") or {}).get("extras") or []
        shaders = [e for e in extras if isinstance(e, dict) and e.get("kind") == "shader"]
        shader_by_base = {Path(str(e.get("path", ""))).name: e for e in shaders}
        checks.eq("extras", "report.extras.shader_count", len(shaders), len(shader_names))
        checks.eq("extras", "report.extras.shader_names", set(shader_by_base), set(shader_names))
        for name in shader_names:
            e = shader_by_base.get(name)
            ok = (isinstance(e, dict) and e.get("path") == f"assets/shaders/{name}"
                  and is_hash(e.get("sha256")) and is_int(e.get("bytes"))
                  and e.get("bytes", 0) > 0)
            checks.add("extras", f"report.shader.{name}", ok, f"{e}")
            if expected_shader_hashes and isinstance(e, dict):
                checks.eq("extras", f"report.shader.expected.{name}",
                          e.get("sha256"), expected_shader_hashes[name])
        prepared = [e for e in extras if isinstance(e, dict)
                    and e.get("path") == "assets/prepared_movies_manifest.json"]
        if runtime_staging:
            checks.add("extras", "report.extras.runtime_mode", True,
                       "runtime-complete staging: prepared manifest/movies/boot files checked "
                       "by runtime.* group")
            checks.eq("extras", "report.extras.count_runtime", len(extras), RUNTIME_MIN_EXTRAS)
            checks.eq("extras", "report.extras.runtime.unique_paths",
                      len({e.get("path") for e in extras if isinstance(e, dict) and isinstance(e.get("path"), str)}),
                      len(extras))
            checks.add("extras", "report.extras.runtime.prepared_copies",
                       len(prepared) >= 1, f"prepared_manifest_extras={len(prepared)}")
        else:
            checks.add("extras", "report.extras.prepared_movies",
                       len(prepared) == 1 and prepared[0].get("sha256") == PREPARED_MOVIES_SHA256
                       and prepared[0].get("bytes") == PREPARED_MOVIES_BYTES,
                       f"{prepared}")
            checks.eq("extras", "report.extras.count", len(extras), len(shader_names) + 1)
        checks.eq("extras", "report.extra_asset_file_count",
                  report.get("extra_asset_file_count"), len(extras))

        pkg = report.get("package") or {}
        checks.eq("report", "report.package.name", pkg.get("name"), PKG_NAME)
        checks.eq("report", "report.package.magic", pkg.get("magic"), PKG_MAGIC)
        if pkg_sha is not None:
            checks.eq("report", "report.package.sha256_manifest", pkg.get("sha256"), pkg_sha)
            checks.eq("report", "report.package.bytes_manifest", pkg.get("bytes"), pkg_bytes)
        checks.add("final", "pkg.report_not_v20", pkg.get("sha256") != V20_PKG_SHA256,
                   f"report pkg sha256={pkg.get('sha256')} must differ from v2.0 {V20_PKG_SHA256}")
        md = report.get("metadata") or {}
        checks.eq("report", "report.metadata.content_id", md.get("content_id"), CONTENT_ID)
        checks.eq("report", "report.metadata.title_id", md.get("title_id"), TITLE_ID)
        out["report"]["parsed"] = {
            "elf": elf, "eboot": eboot, "package": pkg, "counts": counts,
            "totals": totals, "extras": extras, "generated_utc": report.get("generated_utc"),
        }
        out["expected_eboot"] = {"sha256": eboot.get("sha256"), "bytes": eboot.get("bytes")}

    # -- build-info.txt -------------------------------------------------------
    bi: dict[str, str] = {}
    bi_path = files.get(BUILD_INFO_NAME)
    if bi_path and bi_path.is_file():
        bi = parse_build_info(bi_path.read_text(encoding="utf-8", errors="replace"))
        checks.add("build_info", "build_info.nonempty", len(bi) >= 20, f"{len(bi)} keys")
        exact = {
            "openorbis_version": OPENORBIS_VERSION,
            "openorbis_sha256": OPENORBIS_SHA256,
            "package_mode": "full",
            "package_dry_run": "0",
            "render_ps4_gnm": "ON",
            "report_status": "ok",
            "package_dry_run": "0",
            "bundle_build_id": BUNDLE_BUILD_ID,
            "bundle_manifest_sha256": BUNDLE_MANIFEST_SHA256,
            "bundle_reference_verified": "true",
            "bundle_reference_label": BUNDLE_LABEL,
            "bundle_reference_kind": "versioned-reference-json",
            "bundle_packs": "10",
            "bundle_entries": "2681",
            "bundle_loose_entries": "85",
            "bundle_total_bytes": "2563189791",
            "bundle_budget_compliant": "true",
            "pkg_validate_ok_checks": "28",
            "pkg_validate_fail_checks": "0",
            "pkg_magic": PKG_MAGIC,
            "content_id": CONTENT_ID,
            "title_id": TITLE_ID,
            "app_fself": "created-from-elf",
        }
        for key, want in exact.items():
            checks.eq("build_info", f"build_info.{key}", bi.get(key), want)
        if full_file_mode:
            checks.add("build_info", "build_info.split_release",
                       bi.get("split_release") in ("0", "1"),
                       f"split_release={bi.get('split_release')!r} (full-file mode accepts 0/1)")
        else:
            checks.eq("build_info", "build_info.split_release", bi.get("split_release"), "1")
        # Final-ELF identity assertions live in the ``final`` group so a v2.1-tagged
        # repack that still carries the v2.0/p21 runtime returns 3 (OLD_RUNTIME).
        checks.eq("final", "build_info.elf_sha256_expected",
                  bi.get("elf_sha256"), expected_elf_sha256)
        checks.add("final", "build_info.elf_not_v20", bi.get("elf_sha256") != V20_ELF_SHA256,
                   f"build-info elf_sha256={bi.get('elf_sha256')} must differ from v2.0")
        checks.add("final", "build_info.elf_not_forbidden",
                   bi.get("elf_sha256") not in FORBIDDEN_ELF_SHA256,
                   f"build-info elf_sha256={bi.get('elf_sha256')} "
                   f"reason={FORBIDDEN_ELF_SHA256.get(str(bi.get('elf_sha256')), 'ok')}")
        if expected_elf_bytes is not None:
            checks.eq("final", "build_info.elf_bytes_expected",
                      bi.get("elf_bytes"), str(expected_elf_bytes))
        checks.add("final", "build_info.eboot_not_v20", bi.get("eboot_sha256") != V20_EBOOT_SHA256,
                   f"build-info eboot_sha256={bi.get('eboot_sha256')} must differ from v2.0")
        checks.add("final", "build_info.eboot_not_forbidden",
                   bi.get("eboot_sha256") not in FORBIDDEN_EBOOT_SHA256,
                   f"build-info eboot_sha256={bi.get('eboot_sha256')} "
                   f"reason={FORBIDDEN_EBOOT_SHA256.get(str(bi.get('eboot_sha256')), 'ok')}")
        checks.eq("build_info", "build_info.eboot_matches_report",
                  bi.get("eboot_sha256"), out.get("expected_eboot", {}).get("sha256"))
        checks.eq("build_info", "build_info.eboot_bytes_matches_report",
                  bi.get("eboot_bytes"), str(out.get("expected_eboot", {}).get("bytes")))
        checks.eq("build_info", "build_info.pkg_sha_matches_manifest",
                  bi.get("pkg_sha256"), pkg_sha)
        checks.eq("build_info", "build_info.pkg_bytes_matches_manifest",
                  bi.get("pkg_bytes"), str(pkg_bytes) if pkg_bytes is not None else None)
        checks.eq("build_info", "build_info.pkg_name", bi.get("pkg_name"), PKG_NAME)
        checks.eq("build_info", "build_info.pkg_report_sha",
                  bi.get("pkg_report_sha256"), pkg_sha)
        if chunk_bytes is not None:
            checks.eq("build_info", "build_info.split_chunk",
                      bi.get("split_chunk_bytes"), str(chunk_bytes))
        checks.add("build_info", "build_info.shader_dir",
                   bool(bi.get("shader_dir")), f"shader_dir={bi.get('shader_dir')!r}")
        checks.add("build_info", "build_info.prepared_manifest",
                   bool(bi.get("prepared_movies_manifest")),
                   f"prepared={bi.get('prepared_movies_manifest')!r}")
        try:
            shader_names = sorted(expected_shader_hashes) if expected_shader_hashes else sorted(SHADER_NAMES)
            want_extra_assets = RUNTIME_MIN_EXTRAS if runtime_staging else len(shader_names) + 1
            checks.add("build_info", "build_info.extra_assets",
                       int(bi.get("extra_asset_file_count", "0")) == want_extra_assets,
                       f"extra_asset_file_count={bi.get('extra_asset_file_count')} "
                       f"expected={want_extra_assets}")
            checks.eq("build_info", "build_info.extract_equal",
                      bi.get("pkg_extract_matched_files"), bi.get("pkg_extract_checked_files"))
            checks.add("build_info", "build_info.extract_positive",
                       int(bi.get("pkg_extract_checked_files", "0")) >= 100,
                       f"checked={bi.get('pkg_extract_checked_files')}")
        except ValueError:
            checks.add("build_info", "build_info.numeric_fields", False, "non-integer counters")
        out["build_info"] = bi
    else:
        checks.add("build_info", "build_info.exists", False, f"{BUILD_INFO_NAME} missing")

    # -- reproduce.sh ---------------------------------------------------------
    rep_path = files.get(REPRODUCE_NAME)
    if rep_path and rep_path.is_file():
        rep_text = rep_path.read_text(encoding="utf-8", errors="replace")
        checks.add("reproduce", "reproduce.shebang", rep_text.startswith("#!"), "shell shebang")
        checks.add("reproduce", "reproduce.full_mode",
                   bool(re.search(r"export\s+PS4_PACKAGE_MODE=['\"]?full['\"]?", rep_text)),
                   "PS4_PACKAGE_MODE=full")
        checks.add("reproduce", "reproduce.not_dry_run",
                   not bool(re.search(r"export\s+PS4_PACKAGE_DRY_RUN=['\"]?1['\"]?", rep_text)),
                   "must not set dry-run")
        if full_file_mode:
            checks.add("reproduce", "reproduce.split_enabled",
                       bool(re.search(r"export\s+PS4_SPLIT_RELEASE=['\"]?[01]['\"]?", rep_text)),
                       "PS4_SPLIT_RELEASE export (full-file mode accepts 0/1)")
        else:
            checks.add("reproduce", "reproduce.split_enabled",
                       bool(re.search(r"export\s+PS4_SPLIT_RELEASE=['\"]?1['\"]?", rep_text)),
                       "PS4_SPLIT_RELEASE=1")
        checks.add("reproduce", "reproduce.shader_dir",
                   bool(re.search(r"export\s+PS4_SHADER_DIR=", rep_text)), "PS4_SHADER_DIR export")
        match = re.search(r"export\s+PS4_SPLIT_CHUNK_BYTES=['\"]?(\d+)['\"]?", rep_text)
        if chunk_bytes is not None:
            checks.add("reproduce", "reproduce.chunk",
                       bool(match) and int(match.group(1)) == chunk_bytes,
                       f"script={match.group(1) if match else None} manifest={chunk_bytes}")
        if pkg_sha:
            checks.add("reproduce", "reproduce.observed_pkg_sha",
                       f"observed.pkg_sha256={pkg_sha}" in rep_text
                       or f"replay-compare pkg_sha256: {pkg_sha}" in rep_text,
                       f"observed.pkg_sha256={pkg_sha}")
        if bi.get("eboot_sha256"):
            checks.add("reproduce", "reproduce.observed_eboot_sha",
                       f"observed.eboot_sha256={bi['eboot_sha256']}" in rep_text,
                       f"observed.eboot_sha256={bi['eboot_sha256']}")
        checks.add("reproduce", "reproduce.bundle_label",
                   f"observed.bundle_reference_label={BUNDLE_LABEL}" in rep_text
                   or f"replay-compare bundle_reference_label: {BUNDLE_LABEL}" in rep_text
                   or BUNDLE_LABEL in rep_text,
                   f"label={BUNDLE_LABEL}")
        m = re.search(r"repo_commit_at_build='([0-9a-f]{40})'", rep_text)
        checks.add("reproduce", "reproduce.commit", bool(m),
                   f"repo_commit_at_build={m.group(1) if m else None}")
        checks.add("reproduce", "reproduce.no_v20_elf",
                   V20_ELF_SHA256 not in rep_text,
                   "reproduce.sh must not record the old v2.0/p21 ELF sha256")
        out["reproduce"] = {"bytes": len(rep_text.encode("utf-8")),
                            "repo_commit": m.group(1) if m else None}
    else:
        checks.add("reproduce", "reproduce.exists", False, f"{REPRODUCE_NAME} missing")

    # -- join parts + PKG bytes (or single full-file delivery) ----------------
    joined_info: dict[str, Any] = {}
    joined_path = work_dir / "joined" / PKG_NAME
    have_all_parts = bool(parts) and all(p["name"] in files and files[p["name"]].is_file()
                                         for p in parts)
    pkg_path: Path | None = None
    have_pkg = False
    if full_file_mode:
        assert full_pkg_path is not None
        have_pkg = full_info is not None and full_pkg_path.is_file()
        pkg_path = full_pkg_path
        if full_info is not None:
            checks.eq("pkg", "pkg.full_file.bytes", full_info["bytes"], pkg_bytes)
            checks.eq("pkg", "pkg.full_file.sha256", full_info["sha256"], pkg_sha)
            checks.eq("pkg", "pkg.full_file.magic", full_info["magic"], PKG_MAGIC)
            checks.add("pkg", "pkg.full_file.not_v20", full_info["sha256"] != V20_PKG_SHA256,
                       "full pkg sha256 must differ from v2.0 PKG")
            checks.add("pkg", "pkg.full_file.not_forbidden",
                       full_info["sha256"] not in FORBIDDEN_PKG_SHA256,
                       f"full pkg sha256={full_info['sha256']} "
                       f"reason={FORBIDDEN_PKG_SHA256.get(full_info['sha256'], 'ok')}")
            checks.add("pkg", "pkg.full_file.not_interim",
                       "TEST-INCOMPLETE-NOT-RELEASE" not in full_pkg_path.name
                       and (delivery_meta is None or "TEST-INCOMPLETE-NOT-RELEASE"
                            not in str(delivery_meta.get("label", ""))),
                       f"name={full_pkg_path.name} label="
                       f"{None if delivery_meta is None else delivery_meta.get('label')!r}")
            joined_info = {"full_file": True, "path": str(full_pkg_path),
                           "bytes": full_info["bytes"], "sha256": full_info["sha256"],
                           "magic": full_info["magic"]}
            if expected_elf_sha256:
                checks.add("final", "elf.expected_not_v20", expected_elf_sha256 != V20_ELF_SHA256,
                           "expected final ELF must differ from the old p21 ELF")
                checks.add("final", "elf.expected_not_forbidden",
                           expected_elf_sha256 not in FORBIDDEN_ELF_SHA256,
                           f"expected ELF sha256={expected_elf_sha256} "
                           f"reason={FORBIDDEN_ELF_SHA256.get(expected_elf_sha256, 'ok')}")
        else:
            checks.add("pkg", "pkg.full_file", False, f"missing full package {full_pkg_path}")
    elif have_all_parts:
        joined = join_parts(parts, files, joined_path)
        joined_info = {"path": str(joined_path), **joined}
        pkg_path = joined_path
        have_pkg = True
        checks.eq("pkg", "pkg.joined.bytes", joined["bytes"], pkg_bytes)
        checks.eq("pkg", "pkg.joined.sha256", joined["sha256"], pkg_sha)
        checks.eq("pkg", "pkg.joined.magic", magic_of(joined_path), PKG_MAGIC)
        checks.add("pkg", "pkg.joined.not_v20", joined["sha256"] != V20_PKG_SHA256,
                   "joined sha256 must differ from v2.0 PKG")
        checks.add("pkg", "pkg.joined.not_forbidden",
                   joined["sha256"] not in FORBIDDEN_PKG_SHA256,
                   f"joined sha256={joined['sha256']} "
                   f"reason={FORBIDDEN_PKG_SHA256.get(joined['sha256'], 'ok')}")
        if expected_elf_sha256:
            checks.add("final", "elf.expected_not_v20", expected_elf_sha256 != V20_ELF_SHA256,
                       "expected final ELF must differ from the old p21 ELF")
            checks.add("final", "elf.expected_not_forbidden",
                       expected_elf_sha256 not in FORBIDDEN_ELF_SHA256,
                       f"expected ELF sha256={expected_elf_sha256} "
                       f"reason={FORBIDDEN_ELF_SHA256.get(expected_elf_sha256, 'ok')}")
    else:
        checks.add("pkg", "pkg.joined", False, "not all split parts available to join")
    out["joined"] = joined_info

    # -- PkgTool.Core on joined/full PKG + extract tree -----------------------
    if have_pkg and pkg_path is not None and not skip_pkgtool and toolchain is not None:
        bindir, ext = platform_bin_dir(toolchain)
        pkgtool = bindir / ("PkgTool.Core" + ext)
        create_fself = bindir / ("create-fself" + ext)
        env = tool_env(toolchain)
        checks.add("pkgtool", "pkgtool.present", pkgtool.is_file(), str(pkgtool))
        logs = work_dir / "logs"
        if pkgtool.is_file():
            rc, output = run_tool([str(pkgtool), "pkg_validate", str(pkg_path)],
                                  work_dir, env, logs / "pkg_validate.txt")
            ok_lines = PKG_OK_RE.findall(output)
            ok_types: dict[str, int] = {}
            for kind in ok_lines:
                ok_types[kind] = ok_types.get(kind, 0) + 1
            fail_count = len(PKG_FAIL_RE.findall(output))
            checks.eq("pkgtool", "pkgtool.validate.exit", rc, 0)
            checks.eq("pkgtool", "pkgtool.validate.ok", len(ok_lines), 28)
            checks.eq("pkgtool", "pkgtool.validate.fail", fail_count, 0)
            checks.eq("pkgtool", "pkgtool.validate.types", ok_types,
                      {"Limit": 1, "Hash": 25, "Signature": 2})
            out["pkgtool"]["validate"] = {"exit": rc, "ok": len(ok_lines),
                                          "fail": fail_count, "types": ok_types}

            rc, output = run_tool([str(pkgtool), "pkg_listentries", str(pkg_path)],
                                  work_dir, env, logs / "pkg_listentries.txt")
            n_entries = len(LISTENTRY_RE.findall(output))
            checks.eq("pkgtool", "pkgtool.listentries.exit", rc, 0)
            checks.add("pkgtool", "pkgtool.listentries.count", n_entries >= 14,
                       f"entries={n_entries}")
            checks.add("pkgtool", "pkgtool.listentries.sfo", "PARAM_SFO" in output,
                       "PARAM_SFO present")
            checks.add("pkgtool", "pkgtool.listentries.icon", "ICON0_PNG" in output,
                       "ICON0_PNG present")
            out["pkgtool"]["listentries"] = {"exit": rc, "entries": n_entries}

            extract_dir = work_dir / "extract"
            if extract_dir.exists():
                shutil.rmtree(extract_dir)
            extract_dir.mkdir(parents=True, exist_ok=True)
            rc, output = run_tool([str(pkgtool), "pkg_extract", "--verbose",
                                   str(pkg_path), str(extract_dir)],
                                  work_dir, env, logs / "pkg_extract.txt", timeout=3600)
            checks.eq("pkgtool", "pkgtool.extract.exit", rc, 0)
            out["pkgtool"]["extract"] = {"exit": rc, "log_bytes": len(output)}
            extracted = verify_extracted_tree(
                checks, extract_dir / "uroot", report, reference_dir,
                expected_shader_hashes, out.get("expected_eboot", {}),
                runtime_staging=runtime_staging,
                expected_manifest_sha256=expected_manifest_sha256,
                expected_manifest_bytes=expected_manifest_bytes)
            out["extract"] = {k: v for k, v in extracted.items() if k != "shaders"}
            out["extract"]["shaders"] = {
                name: (info["sha256"] if info else None)
                for name, info in (extracted.get("shaders") or {}).items()
            }
            # Direct create-fself proof when the final ELF file is supplied.
            # create-fself embeds its -in path verbatim (docs/ps4/packaging.md
            # 8.6), so reproduce twice from equal-length staging paths and
            # normalize the embedded path before comparing hashes.
            if elf_path is not None and create_fself.is_file():
                if elf_path.is_file():
                    info = file_info(elf_path)
                    checks.eq("final", "elf.file.sha256", info["sha256"], expected_elf_sha256)
                    checks.add("final", "elf.file.not_forbidden",
                               info["sha256"] not in FORBIDDEN_ELF_SHA256,
                               f"elf file sha256={info['sha256']} "
                               f"reason={FORBIDDEN_ELF_SHA256.get(info['sha256'], 'ok')}")
                    if expected_elf_bytes is not None:
                        checks.eq("final", "elf.file.bytes", info["bytes"], expected_elf_bytes)
                    elf_scan = scan_elf_tokens(elf_path.read_bytes())
                    out["elf_scan"] = elf_scan
                    checks.add("elfscan", "elf.file.no_forbidden_host_tokens",
                               not elf_scan["forbidden_host_tokens"],
                               f"tokens={elf_scan['forbidden_host_tokens']}")
                    checks.add("elfscan", "elf.file.shader_literal_nul_wrapped",
                               elf_scan["shader_literal_count"] == 1
                               and elf_scan["shader_literal_nul_wrapped_count"] == 1,
                               f"shader_literal={elf_scan['shader_literal_count']} "
                               f"nul_wrapped={elf_scan['shader_literal_nul_wrapped_count']}")
                    eboot_file = extract_dir / "uroot" / "eboot.bin"
                    eboot_bytes = eboot_file.read_bytes() if eboot_file.is_file() else b""
                    report_elf = (((report.get("app") or {}).get("elf") or {}).get("path")
                                  if isinstance(report, dict) else None)
                    candidates = embedded_elf_path_candidates(
                        eboot_bytes, report_elf if isinstance(report_elf, str) else None)
                    matching = [c for c in candidates
                                if c.replace("\\", "/").rsplit("/", 1)[-1] == elf_path.name]
                    checks.add("final", "elf.create_fself.embedded_path_found",
                               len(matching) == 1,
                               f"matching={matching} candidates={candidates} "
                               f"elf_basename={elf_path.name}")
                    if len(matching) == 1:
                        try:
                            proof = reproduce_create_fself(
                                create_fself, elf_path, matching[0], work_dir, env, logs)
                            out["elf_proof"] = proof
                            ext_eb = extracted.get("eboot")
                            checks.add("final", "elf.create_fself.path_normalized", True,
                                       f"embedded_path={proof['input_path']} "
                                       f"len={proof['staging_path_length']}")
                            checks.eq("final", "elf.create_fself.eboot_matches_pkg",
                                      proof["eboot_sha256"], (ext_eb or {}).get("sha256"),
                                      "path-normalized create-fself(final ELF) eboot must equal "
                                      "extracted PKG eboot")
                            checks.eq("final", "elf.create_fself.eboot_bytes",
                                      proof["eboot_bytes"], (ext_eb or {}).get("bytes"))
                            if bi.get("oelf_sha256"):
                                checks.eq("final", "elf.create_fself.oelf_matches_build_info",
                                          proof["oelf_sha256"], bi.get("oelf_sha256"))
                            else:
                                checks.add("final", "elf.create_fself.oelf_matches_build_info", False,
                                           "build-info.txt missing oelf_sha256")
                        except (OSError, ValueError) as exc:
                            checks.add("final", "elf.create_fself.reproduced", False, str(exc))
                else:
                    checks.add("final", "elf.file.exists", False, f"{elf_path} not found")
            elif elf_path is not None:
                checks.add("final", "elf.create_fself.present", False,
                           f"create-fself not found: {create_fself}")
    elif skip_pkgtool:
        checks.add("pkgtool", "pkgtool.skipped", True, "--skip-pkgtool set")
    else:
        checks.add("pkgtool", "pkgtool.toolchain", False,
                   "no --toolchain/OO_PS4_TOOLCHAIN for PkgTool.Core verification")

    # -- optional verify_p30_release.py artifact-mode invocation --------------
    if p30_verifier is not None and pkg_path is not None and pkg_path.is_file():
        release_dir_for_p30 = (files[REPORT_NAME].parent if REPORT_NAME in files
                               else pkg_path.parent)
        cmd = [sys.executable, str(p30_verifier), "--release-dir", str(release_dir_for_p30),
               "--full-pkg", str(pkg_path)]
        if pkg_sha:
            cmd += ["--expected-sha256", pkg_sha]
        if pkg_bytes is not None:
            cmd += ["--expected-bytes", str(pkg_bytes)]
        if p30_reference_dir is not None:
            cmd += ["--reference-dir", str(p30_reference_dir)]
        cmd += ["--json-out", str(work_dir / "p30_verifier_result.json")]
        env = os.environ.copy()
        rc, output = run_tool(cmd, work_dir, env, work_dir / "logs" / "p30_verifier.txt", timeout=600)
        tail = output.strip().splitlines()[-1] if output.strip() else ""
        checks.eq("p30_verifier", "p30_verifier.exit", rc, 0)
        checks.add("p30_verifier", "p30_verifier.pass", "PASS" in output,
                   tail[:300])
        out["p30_verifier"] = {"exit": rc, "tail": tail[:300]}

    return out


# ---------------------------------------------------------------------------
# Live release discovery/download/verify
# ---------------------------------------------------------------------------

def load_expected_elf(args: argparse.Namespace) -> tuple[str, int | None, str]:
    sha = args.expected_elf_sha256
    size = args.expected_elf_bytes
    source = "cli"
    if args.p92_evidence:
        path = Path(args.p92_evidence)
        raw = json.loads(path.read_text(encoding="utf-8"))
        found_sha = _find_key(raw, ("elf_sha256", "final_elf_sha256"))
        found_size = _find_int_key(raw, ("elf_bytes", "final_elf_bytes"))
        if sha is None and found_sha:
            sha = found_sha
        if size is None and found_size:
            size = found_size
        source = f"p92_evidence:{path}"
    if sha is None:
        raise SystemExit("error: --expected-elf-sha256 (or --p92-evidence with elf_sha256) is required")
    sha = sha.strip().lower()
    if not is_hash(sha):
        raise SystemExit(f"error: expected ELF sha256 is not a 64-hex string: {sha!r}")
    if size is not None and size <= 0:
        raise SystemExit("error: --expected-elf-bytes must be positive")
    if sha == V20_ELF_SHA256:
        raise SystemExit("error: expected final ELF sha256 equals the forbidden v2.0/p21 ELF "
                         f"{V20_ELF_SHA256}; refusing to verify a v2.0 release as v2.1")
    return sha, size, source


def _find_key(obj: Any, keys: tuple[str, ...]) -> Any:
    if isinstance(obj, dict):
        for key in keys:
            value = obj.get(key)
            if isinstance(value, str) and is_hash(value.lower()):
                return value.lower()
        for value in obj.values():
            got = _find_key(value, keys)
            if got is not None:
                return got
    elif isinstance(obj, list):
        for value in obj:
            got = _find_key(value, keys)
            if got is not None:
                return got
    return None


def _find_int_key(obj: Any, keys: tuple[str, ...]) -> int | None:
    if isinstance(obj, dict):
        for key in keys:
            value = obj.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and value > 0:
                return value
        for value in obj.values():
            got = _find_int_key(value, keys)
            if got is not None:
                return got
    elif isinstance(obj, list):
        for value in obj:
            got = _find_int_key(value, keys)
            if got is not None:
                return got
    return None


def _verdict(checks: Checks) -> tuple[str, int, bool]:
    failures = checks.failures()
    if not failures:
        return "PASS", 0, True
    final_only = all(item["group"] == "final" for item in failures)
    proof_only = all(item["id"].startswith("elf.create_fself.") for item in failures)
    if final_only and not proof_only:
        return "OLD_RUNTIME", 3, False
    return "FAIL", 1, False


def cmd_verify(args: argparse.Namespace) -> int:
    started = time.time()
    expected_sha, expected_bytes, elf_source = load_expected_elf(args)
    tag = args.tag
    work_dir = Path(args.work_dir).expanduser().resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    checks = Checks()
    token = os.environ.get("PROJECT_TOKEN", "").strip()
    gh = GitHub(args.repo_slug, token or None)

    release_api: dict[str, Any] | None = None
    files: dict[str, Path] = {}
    download_events: dict[str, Any] = {}
    api_error = None
    full_pkg_path: Path | None = Path(args.full_pkg).expanduser().resolve() \
        if getattr(args, "full_pkg", None) else None
    delivery_meta: dict[str, Any] | None = None
    if getattr(args, "delivery_json", None):
        try:
            raw_meta = json.loads(Path(args.delivery_json).read_text(encoding="utf-8"))
            if isinstance(raw_meta, dict):
                delivery_meta = raw_meta
                # Accept an upload-API response wrapper ({"data": {...}}) too.
                if isinstance(raw_meta.get("data"), dict) and "downloadPage" not in raw_meta:
                    delivery_meta = raw_meta["data"]
                checks.add("delivery", "delivery.metadata.parse", True,
                           f"{args.delivery_json}: page={delivery_meta.get('downloadPage')!r} "
                           f"name={delivery_meta.get('name')!r}")
            else:
                checks.add("delivery", "delivery.metadata.parse", False,
                           "delivery JSON is not an object")
        except (OSError, ValueError) as exc:
            checks.add("delivery", "delivery.metadata.parse", False, str(exc))
    if full_pkg_path is not None and not args.local_release_dir:
        args.local_release_dir = str(full_pkg_path.parent)

    if args.local_release_dir:
        release_dir = Path(args.local_release_dir).expanduser().resolve()
        if args.api_json:
            raw = json.loads(Path(args.api_json).read_text(encoding="utf-8"))
            try:
                release_api = parse_release_api(raw, tag)
            except ValueError as exc:
                checks.add("api", "api.parse", False, str(exc))
        elif not args.offline and full_pkg_path is None:
            try:
                release_api = parse_release_api(gh.release_by_tag(tag), tag)
            except (GitHubError, ValueError) as exc:
                api_error = str(exc)
                checks.add("api", "api.fetch", False, api_error)
        if release_dir.is_dir():
            for path in sorted(release_dir.iterdir()):
                if path.is_file():
                    files[path.name] = path
            checks.add("files", "files.local_dir", True, f"{release_dir} ({len(files)} files)")
        else:
            checks.add("files", "files.local_dir", False, f"{release_dir} is not a directory")
    else:
        # Live mode: fetch release metadata, then re-download every asset.
        try:
            raw = gh.release_by_tag(tag)
            release_api = parse_release_api(raw, tag)
            checks.add("api", "api.fetch", True, f"release id={release_api['id']}")
        except (GitHubError, ValueError) as exc:
            checks.add("api", "api.fetch", False, str(exc))
            release_api = None
        if release_api is not None:
            download_dir = work_dir / "live" / "assets"
            download_dir.mkdir(parents=True, exist_ok=True)
            if not args.reuse_downloaded:
                for existing in download_dir.iterdir():
                    if existing.is_file():
                        existing.unlink()
            for name in sorted(release_api["assets"]):
                asset = release_api["assets"][name]
                dest = download_dir / name
                if args.reuse_downloaded and dest.is_file() and dest.stat().st_size == asset["size"]:
                    info = file_info(dest)
                    download_events[name] = {"name": name, "id": asset["id"], "url": asset["url"],
                                             "bytes": info["bytes"], "sha256": info["sha256"],
                                             "reused": True}
                    files[name] = dest
                    continue
                try:
                    info = gh.download_asset(asset, dest, progress=not args.quiet)
                    download_events[name] = {**info, "reused": False}
                    files[name] = dest
                except GitHubError as exc:
                    checks.add("download", f"download.{name}", False, str(exc))
            if download_events:
                checks.add("download", "download.all_assets",
                           len(download_events) == len(release_api["assets"]),
                           f"downloaded {len(download_events)}/{len(release_api['assets'])} assets")
                for name, ev in sorted(download_events.items()):
                    asset = release_api["assets"].get(name, {})
                    checks.eq("download", f"download.size.{name}", ev["bytes"], asset.get("size"))
                    digest = asset.get("digest")
                    if isinstance(digest, str) and digest.startswith("sha256:"):
                        checks.eq("download", f"download.sha.{name}", ev["sha256"],
                                  digest[len("sha256:"):])

    # If manifest exists locally, enforce exact expected asset name set early.
    reference_dir: Path | None = None
    if args.reference_dir:
        reference_dir = resolve_repo_relative(args.reference_dir)

    toolchain = find_toolchain(args.toolchain)
    shader_hashes: dict[str, str] | None = None
    shader_source = "baseline-v20-5-shaders (no --shader-manifest/--shader-dir/--expected-shader-hashes)"
    if args.expected_shader_hashes:
        try:
            raw = json.loads(Path(args.expected_shader_hashes).read_text(encoding="utf-8"))
            shader_hashes = normalize_expected_shader_hashes(raw)
            shader_source = f"expected-shader-hashes:{args.expected_shader_hashes}"
            checks.add("extras", "shader_manifest.expected_hashes.ok", True,
                       f"{len(shader_hashes)} shaders from {args.expected_shader_hashes}")
        except (OSError, ValueError) as exc:
            checks.add("extras", "shader_manifest.expected_hashes.ok", False, str(exc))
    if args.shader_manifest:
        try:
            mpath = Path(args.shader_manifest)
            raw = json.loads(mpath.read_text(encoding="utf-8"))
            manifest_hashes = parse_shader_manifest(raw)
            if shader_hashes is not None and shader_hashes != manifest_hashes:
                checks.add("extras", "shader_manifest.consistent", False,
                           "--expected-shader-hashes differs from --shader-manifest")
            else:
                checks.add("extras", "shader_manifest.consistent", True,
                           f"{len(manifest_hashes)} shaders agree")
            shader_hashes = manifest_hashes
            shader_source = f"shader-manifest:{mpath}"
            checks.add("extras", "shader_manifest.ok", True,
                       f"{len(manifest_hashes)} shaders: {sorted(manifest_hashes)}")
        except (OSError, ValueError) as exc:
            checks.add("extras", "shader_manifest.ok", False, str(exc))
    if args.shader_dir:
        sdir = Path(args.shader_dir)
        if sdir.is_dir():
            dir_hashes: dict[str, str] = {}
            for p in sorted(sdir.glob("*.sb")):
                if not SHADER_FILE_RE.fullmatch(p.name):
                    checks.add("extras", f"shader_dir.name.{p.name}", False,
                               "unsafe shader filename")
                    continue
                dir_hashes[p.name] = sha256_file(p)
            missing = sorted(set(SHADER_NAMES) - set(dir_hashes))
            checks.add("extras", "shader_dir.required_present", not missing,
                       f"missing baseline shaders={missing}")
            if shader_hashes is not None:
                checks.eq("extras", "shader_dir.manifest_names",
                          set(dir_hashes), set(shader_hashes))
                for name, digest in sorted(shader_hashes.items()):
                    if name in dir_hashes:
                        checks.eq("extras", f"shader_dir.sha.{name}",
                                  dir_hashes[name], digest)
            else:
                shader_hashes = dir_hashes or None
                shader_source = f"shader-dir:{sdir} ({len(dir_hashes)} .sb files)"
        else:
            checks.add("extras", "shader_dir.exists", False, f"{sdir} is not a directory")

    expected_pkg_sha = getattr(args, "expected_pkg_sha256", None)
    if expected_pkg_sha is not None:
        expected_pkg_sha = expected_pkg_sha.strip().lower()
        if not is_hash(expected_pkg_sha):
            raise SystemExit(f"error: --expected-pkg-sha256 is not a 64-hex sha256: {expected_pkg_sha!r}")
    expected_pkg_bytes = getattr(args, "expected_pkg_bytes", None)
    if expected_pkg_bytes is not None and expected_pkg_bytes <= 0:
        raise SystemExit("error: --expected-pkg-bytes must be positive")
    expected_manifest_sha = getattr(args, "expected_runtime_manifest_sha256", None)
    if expected_manifest_sha is not None:
        expected_manifest_sha = expected_manifest_sha.strip().lower()
        if not is_hash(expected_manifest_sha):
            raise SystemExit("error: --expected-runtime-manifest-sha256 is not a 64-hex sha256: "
                             f"{expected_manifest_sha!r}")
    expected_manifest_bytes = getattr(args, "expected_runtime_manifest_bytes", None)
    if expected_manifest_bytes is not None and expected_manifest_bytes <= 0:
        raise SystemExit("error: --expected-runtime-manifest-bytes must be positive")
    staging_mode = getattr(args, "staging_mode", "auto") or "auto"

    out = verify_local_release(
        files=files,
        checks=checks,
        expected_elf_sha256=expected_sha,
        expected_elf_bytes=expected_bytes,
        release_api=release_api,
        tag=tag,
        reference_dir=reference_dir,
        toolchain=toolchain,
        work_dir=work_dir,
        expected_shader_hashes=shader_hashes,
        elf_path=Path(args.elf_path) if args.elf_path else None,
        skip_pkgtool=args.skip_pkgtool,
        p30_verifier=Path(args.p30_verifier) if args.p30_verifier else None,
        p30_reference_dir=Path(args.p30_reference_dir) if args.p30_reference_dir else reference_dir,
        offline=bool(args.offline),
        full_pkg_path=full_pkg_path,
        delivery_meta=delivery_meta,
        staging_mode=staging_mode,
        expected_pkg_sha256=expected_pkg_sha,
        expected_pkg_bytes=expected_pkg_bytes,
        expected_manifest_sha256=expected_manifest_sha,
        expected_manifest_bytes=expected_manifest_bytes,
    )

    verdict, exit_code, final_ok = _verdict(checks)
    summary = checks.summary()
    mode = "local" if args.local_release_dir else "live"
    if full_pkg_path is not None:
        mode = "full-file-offline" if args.offline or not args.api_json else "full-file"
    elif args.local_release_dir and args.offline:
        mode = "local-offline"
    result = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "tool": "tools/ps4/release_gate/verify_v21_release_agent58.py",
        "tag": tag,
        "repo_slug": args.repo_slug,
        "mode": mode,
        "verdict": verdict,
        "exit_code": exit_code,
        "final_elf_embedded": final_ok,
        "expected_final_elf": {"sha256": expected_sha, "bytes": expected_bytes,
                               "source": elf_source},
        "expected_shaders": {
            "source": shader_source,
            "count": len(shader_hashes) if shader_hashes else len(SHADER_NAMES),
            "hashes": shader_hashes if shader_hashes else V20_SHADERS,
            "pinned_from_manifest": shader_hashes is not None,
        },
        "forbidden_v20": {"tag": V20_TAG, "release_id": V20_RELEASE_ID,
                          "pkg_sha256": V20_PKG_SHA256, "elf_sha256": V20_ELF_SHA256,
                          "eboot_sha256": V20_EBOOT_SHA256},
        "forbidden_identities": {"elf": FORBIDDEN_ELF_SHA256,
                                 "eboot": FORBIDDEN_EBOOT_SHA256,
                                 "pkg": FORBIDDEN_PKG_SHA256},
        "release_api": release_api,
        "downloads": download_events,
        "files": out.get("files", {}),
        "joined": out.get("joined", {}),
        "full_pkg": out.get("full_pkg", {}),
        "delivery": out.get("delivery", {}),
        "runtime": out.get("runtime", {}),
        "staging_mode": staging_mode,
        "expected_pkg": {"sha256": expected_pkg_sha, "bytes": expected_pkg_bytes},
        "expected_runtime_manifest": {"sha256": expected_manifest_sha,
                                      "bytes": expected_manifest_bytes},
        "pkgtool": out.get("pkgtool", {}),
        "extract": out.get("extract", {}),
        "report": out.get("report", {}),
        "build_info": out.get("build_info", {}),
        "reproduce": out.get("reproduce", {}),
        "elf_proof": out.get("elf_proof", {}),
        "elf_scan": out.get("elf_scan", {}),
        "p30_verifier": out.get("p30_verifier", {}),
        "summary": summary,
        "checks": checks.items,
        "failures": checks.failures(),
        "elapsed_seconds": round(time.time() - started, 2),
    }
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        path = Path(args.json_out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    if args.json:
        print(text)
    else:
        print(f"[agent58-v21] {verdict} mode={result['mode']} tag={tag} "
              f"staging={staging_mode} checks={summary['passed']}/{summary['total']} "
              f"failed={summary['failed']} "
              f"expected_elf={expected_sha[:12]}.. final_elf_embedded={final_ok}")
        if args.verbose or exit_code != 0:
            for item in checks.failures()[:40]:
                print(f"  FAIL [{item['group']}] {item['id']}: {item['detail']}")
            if len(checks.failures()) > 40:
                print(f"  ... {len(checks.failures()) - 40} more failures")
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Independent fail-closed verifier for the p93 ps4-fake-pkg-v2.1 "
                    "release (agent-58). Live mode re-downloads every asset and "
                    "verifies the joined PKG/extracted eboot/ELF identity.")
    parser.add_argument("--tag", default=DEFAULT_TAG, help="GitHub release tag to verify")
    parser.add_argument("--repo-slug", default=DEFAULT_REPO_SLUG)
    parser.add_argument("--expected-elf-sha256", default=None,
                        help="expected final p92 runtime ELF SHA-256 (required unless --p92-evidence)")
    parser.add_argument("--expected-elf-bytes", type=int, default=None)
    parser.add_argument("--p92-evidence", default=None,
                        help="JSON evidence file carrying elf_sha256/elf_bytes")
    parser.add_argument("--elf-path", default=None,
                        help="optional path to the final ELF for direct create-fself -> eboot proof")
    parser.add_argument("--local-release-dir", default=None,
                        help="verify an already local release dir instead of live downloading")
    parser.add_argument("--full-pkg", default=None,
                        help="path to a single full .pkg downloaded from a >3 GiB host "
                             "(post-19:35Z single-file delivery; default release dir = its parent)")
    parser.add_argument("--delivery-json", default=None,
                        help="JSON metadata of the single-file upload (downloadPage/url, name, "
                             "size, sha256, md5, label); TEST-INCOMPLETE-NOT-RELEASE labels fail")
    parser.add_argument("--staging-mode", choices=("auto", "minimal", "runtime-complete"),
                        default="auto",
                        help="auto (default): >16 report extras => runtime-complete /app0 checks "
                             "(321 extras, 3 pinned boot files, uniform720 manifest/movies); "
                             "minimal: old 8-extra rehearsal shape; runtime-complete: force checks")
    parser.add_argument("--expected-pkg-sha256", default=None,
                        help="expected sha256 of the single full .pkg")
    parser.add_argument("--expected-pkg-bytes", type=int, default=None,
                        help="expected byte size of the single full .pkg")
    parser.add_argument("--expected-runtime-manifest-sha256", default=None,
                        help="runtime-complete final: expected sha256 of the regenerated "
                             "uniform720 prepared_movies_manifest.json (all 3 copies)")
    parser.add_argument("--expected-runtime-manifest-bytes", type=int, default=None,
                        help="runtime-complete final: expected byte size of each prepared "
                             "movies manifest copy")
    parser.add_argument("--api-json", default=None,
                        help="saved GitHub release JSON (with --local-release-dir)")
    parser.add_argument("--offline", action="store_true",
                        help="with --local-release-dir, skip GitHub API checks")
    parser.add_argument("--work-dir", default=None,
                        help="working dir for downloads/join/extract (default: ./p93_verify_agent58)")
    parser.add_argument("--toolchain", default=None,
                        help="OpenOrbis PS4Toolchain dir for PkgTool.Core "
                             "(default: OO_PS4_TOOLCHAIN/OPENORBIS_ROOT env)")
    parser.add_argument("--reference-dir", default=DEFAULT_REFERENCE_DIR,
                        help="committed bundle-v2 reference metadata dir (default analysis/bundle_v2)")
    parser.add_argument("--shader-manifest", default=None,
                        help="p92 shader-manifest.json (schema=1, gnm_target_mode=1) pinning the "
                             "baseline 5 GNM shaders + any extra final shaders (e.g. dg_scene3d)")
    parser.add_argument("--shader-dir", default=None,
                        help="p92 shader output dir (*.sb); hashed and cross-checked against "
                             "--shader-manifest when both are given")
    parser.add_argument("--expected-shader-hashes", default=None,
                        help="JSON flat mapping <sb-name> -> sha256 or a p92 shader-manifest.json")
    parser.add_argument("--p30-verifier", default=None,
                        help="optional path to tools/ps4/release_gate/verify_p30_release.py")
    parser.add_argument("--p30-reference-dir", default=None)
    parser.add_argument("--skip-pkgtool", action="store_true",
                        help="unit-test only: skip PkgTool validate/extract (never PASS for release)")
    parser.add_argument("--reuse-downloaded", action="store_true",
                        help="live mode: reuse already-downloaded assets of matching size")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    if args.work_dir is None:
        args.work_dir = str(Path.cwd() / "p93_verify_agent58")
    return cmd_verify(args)


if __name__ == "__main__":
    sys.exit(main())
