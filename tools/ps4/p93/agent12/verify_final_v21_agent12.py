#!/usr/bin/env python3
"""Independent fail-closed verifier for the p93 PKG v2.1 FINAL single-file artifact.

Author: agent-12 (p93 helper, parallel cut 20:20Z).
Scope: independently verify the corrected *final* single-file v2.1 deliverable
(the one that must replace v2.0 ``9fa31ab5...`` and the interim TEST-ONLY
``6c411665...`` package):

  * ONE single full ``.pkg`` (not split parts); byte size + SHA-256 match the
    declared delivery identity; magic ``7f434e54``; final label (NOT
    ``TEST-INCOMPLETE`` / ``NOT-RELEASE`` / interim); release metadata must not
    advertise split parts.
  * ``package-report.json`` (``dg.ps4-package-report/1``): full mode, not
    dry-run, status ok, exactly 321 extras / 423 staged files / 96 asset files,
    package identity == actual file, 28/0 pkg_validate, 14 listentries,
    pkg_extract exit 0 with 421 checked/matched files, plus ``build-info.txt``
    cross-checks (``render_ps4_gnm=ON``, ELF/eboot hashes, counts).
  * OpenOrbis v0.5.4 ``PkgTool.Core`` on the actual bytes: ``pkg_validate``
    28 OK / 0 FAIL (25 Hash, 1 Limit, 2 Signature), ``pkg_listentries`` 14
    entries incl. PARAM_SFO + ICON0_PNG, fresh ``pkg_extract``; every extracted
    ``uroot/`` file hashed and compared 1:1 against the report's staged file
    list (+ ``sce_sys/keystone`` allowed; header-only entries
    ``sce_sys/param.sfo`` / ``sce_sys/icon0.png`` expected absent from uroot).
  * Independent bundle ``bundle-uniform720-v2`` anchors: reference manifest SHA
    == ``e74af7a2...``; extracted ``assets/manifest.json`` == that manifest;
    10 packs and 85 loose videos (``assets/video/movie_XX.mp4``) match the
    reference sizes/SHA-256s; extracted 85 ``movies/movie_XX.mp4`` match too.
  * Corrected runtime-complete /app0 staging (321 extras = analysis 184 +
    movies 86 + data 43 + assets 8):
      - 3 boot-required files present in report extras + extracted tree with
        pinned size/SHA-256 (blueprint_probe.json, extracted/event_scripts/
        title.json, video_inventory.json);
      - 3 identical ``prepared_movies_manifest.json`` copies (assets/, analysis/
        video/, movies/) that are NOT the stale action-policy ``1df0c144...``;
      - manifest schema/policy ``uniform720``, 85/85 passed, 0 failed, 0
        escalated; every output entry matches the bundle_v2 uniform720 payload
        (bytes/sha256/width/height 1280x720) and the extracted movie files;
      - all 85 movie files carry real MP4 ``tkhd`` dimensions 1280x720;
      - 47 font atlas pages ``analysis/fonts/atlas/font_atlas_000..046.r8``.
  * Final ELF identity: report/build-info ELF SHA-256 is the declared final
    (allowed default ``a1b86d9f...`` 8,561,560 B -- the canonical p95+p87
    (5ad3c14a) GNM-ON ELF with the clean console shader dir
    ``/app0/assets/shaders`` -- or an explicit ``--declared-elf-sha256``) and
    is NOT any forbidden identity (old p21 ``796913c1`` v2.0, interim
    ``d6942f9a``, auto-flow ``931aa31a``, the pre-fix ``be81fbd2`` whose
    compile-time shader dir is the host path ``C:/Program Files/Git/app0/assets/shaders``
    that fails GNM init on PS4, and the unreviewed ``277b75e1``).  The
    crash-fixed-but-stale ``f5f288ed`` (ef7b95f4 tree) and ``950c7ed0`` (p95
    tip without p87) are accepted only when explicitly declared via
    ``--declared-elf-sha256``.  With ``--elf PATH`` the ELF bytes must also
    contain zero Windows host-path tokens (``C:/``, ``C:\\``, ``D:/``,
    ``Program Files``, ``\\Users\\``) and the single console token
    ``/app0/assets/shaders``.
  * Extracted ``eboot.bin``: fSELF magic, hash == report/build-info, NOT v2.0
    ``b4efa12f`` / interim ``7922a2a2`` / auto-flow ``d79edd0e`` / pre-fix
    be81fbd2 eboots.  With ``--elf PATH`` the verifier also proves the embedded
    ELF is the captured one by reproducing ``eboot.bin`` byte-identically with
    ``create-fself`` using the ELF path string embedded in the shipped eboot.
  * 7 GNM ``.sb`` shaders pinned (manifest SHA ``8cfd506e...``) in report extras
    + extracted tree.
  * Forbidden identities: PKG SHA-256 must not be v2.0 ``9fa31ab5``, interim
    ``6c411665``, pre-fix 318-extra candidate ``625189d9``, or draft
    ``50899a05`` / ``e68992e0``.

Exit codes: 0 PASS (all checks), 1 FAIL (fail closed), 2 usage/setup error.

Stdlib only. PkgTool.Core/create-fself come from an OpenOrbis PS4Toolchain
(v0.5.4) passed via --pkgtool / --create-fself or defaults under
``work/PS4Toolchain/bin/windows``; ``DOTNET_ROLL_FORWARD=Major`` is set for
PkgTool.Core automatically.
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
import time
from pathlib import Path
from typing import Any, Iterable

SCHEMA = "dgps4.p93.agent12.final-v21-verification.v1"
AGENT = "agent-12"

PKG_MAGIC = "7f434e54"
FSELF_MAGIC = "4f153d1d"
ELF_MAGIC = "7f454c46"
V20_TAG = "ps4-fake-pkg-v2.0"
FINAL_TAG = "ps4-fake-pkg-v2.1"

# --- Expected final artifact shape (p93 parallel cut, corrected staging) -----
EXPECTED_EXTRAS = 321
EXPECTED_STAGING_FILES = 423
EXPECTED_ASSET_FILES = 96
EXPECTED_EXTRACT_CHECKED = 421
EXTRAS_PREFIX_COUNTS = {"analysis": 184, "movies": 86, "data": 43, "assets": 8}

# --- Allowed final ELF identities (hash -> bytes/label) ----------------------
# 2027-01-01 correction (a17/a25/a44/a45/a47/a59 + independently reconfirmed by
# agent-12 on the bytes): the old be81fbd2 ELF was compiled with the MSYS host
# path "C:/Program Files/Git/app0/assets/shaders" baked in as the default GNM
# shader dir, so Ps4GnmBackend::initialize fails before title on a real PS4.
# f5f288ed (ef7b95f4 tree) fixed the shader path but still ships the stale ef7
# source (synthetic victory_coin_reward=100 hook, lacks p86/p20/p90/p87).
# Canonical final = a1b86d9f: p95 merged tip + p87 (5ad3c14a), clean shader dir
# (0 host-path tokens, exactly one /app0/assets/shaders), 8,561,560 B, built
# byte-identically by a44/a14/a29/a46 and audit-PASS by a6. 950c7ed0 (p95 tip
# a900566a, no p87) and f5f288ed are only accepted when explicitly declared.
ALLOWED_FINAL_ELFS: dict[str, tuple[int, str]] = {
    "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7": (
        8561560,
        "a1b86d9f (canonical p95+p87 5ad3c14a GNM-ON ELF, clean /app0/assets/shaders)",
    ),
}
FORBIDDEN_ELF_PREFIXES = {
    "796913c1": "v2.0 p21 GNM-ON ELF",
    "d6942f9a": "interim TEST-ONLY d6942f9a ELF",
    "931aa31a": "rejected auto-flow ELF (a51 19:12Z rebuild)",
    "be81fbd2": "be81fbd2 pre-fix ELF (host shader dir C:/Program Files/Git/app0/assets/shaders)",
    "277b75e1": "277b75e1 unreviewed pre-fix ELF (not verified clean shader path)",
}
FORBIDDEN_EBOOT_PREFIXES = {
    "b4efa12f": "v2.0 eboot",
    "7922a2a2": "interim TEST-ONLY eboot",
    "d79edd0e": "rejected auto-flow 931aa31a eboot",
    "ccda518a": "be81fbd2 pre-fix eboot (host shader path)",
    "2f68c5f5": "be81fbd2 pre-fix eboot (a13 rebuild, host shader path)",
    "c1780dc1": "be81fbd2 pre-fix eboot (a14 final_out2, host shader path)",
}
# Strings that must never appear in a final console ELF (compile-time host
# paths), and the one console shader dir token that must appear.
HOST_PATH_TOKENS: tuple[bytes, ...] = (b"C:/", b"C:\\", b"D:/", b"D:\\", b"Program Files", b"\\Users\\")
CLEAN_SHADER_DIR_TOKEN = b"/app0/assets/shaders"
FORBIDDEN_PKG_PREFIXES = {
    "9fa31ab5": "v2.0 PKG",
    "6c411665": "interim TEST-ONLY PKG",
    "625189d9": "pre-fix 318-extra candidate PKG",
    "50899a05": "v2.1 8-extra split draft PKG",
    "e68992e0": "v2.1 auto-flow 931aa31a draft PKG",
}

# --- Pinned staging inputs (source-grounded, a13/a20 findings) ---------------
BOOT_FILES: tuple[tuple[str, int, str], ...] = (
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

SHADERS: tuple[tuple[str, int, str], ...] = (
    ("assets/shaders/clear.frag.sb", 240,
     "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    ("assets/shaders/dg_2d.frag.sb", 340,
     "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    ("assets/shaders/dg_2d.vert.sb", 228,
     "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    ("assets/shaders/dg_scene3d.frag.sb", 384,
     "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    ("assets/shaders/dg_scene3d.vert.sb", 308,
     "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    ("assets/shaders/tri_static.frag.sb", 248,
     "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    ("assets/shaders/tri_static.vert.sb", 304,
     "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
)
SHADER_MANIFEST_SHA256 = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"

MOVIE_MANIFEST_COPIES = (
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)
STALE_MOVIE_MANIFEST_SHA = (
    "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
)
MOVIE_COUNT = 85
# Independent expected pack digest for the uniform720 bundle, recomputed from
# analysis/video/extracted_manifest.json (input sha256) + bundle-uniform720-v2
# loose payloads (output sha256/bytes) with the runtime recipe
# "index\taction\tinput_sha256\toutput_sha256\toutput_bytes\n" (all transcode).
UNIFORM720_PACK_DIGEST = (
    "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
)
SOURCE_MANIFEST_SHA256 = (
    "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
)

ATLAS_PAGES = tuple(
    f"analysis/fonts/atlas/font_atlas_{i:03d}.r8" for i in range(47)
)

# --- Bundle uniform720-v2 reference anchors ----------------------------------
BUNDLE_V2_MANIFEST_SHA256 = (
    "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
)
BUNDLE_V2_LOOSE_TOTAL_BYTES = 118386369
BUNDLE_V2_PACK_COUNT = 10
BUNDLE_V2_LOOSE_COUNT = 85


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(4 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def magic_hex(path: Path, n: int = 4) -> str:
    with open(path, "rb") as fh:
        return fh.read(n).hex()


def is_forbidden(hex_value: str, table: dict[str, str]) -> str | None:
    low = hex_value.lower()
    for prefix, label in table.items():
        if low.startswith(prefix):
            return label
    return None


def norm_rel(p: str) -> str:
    return p.replace("\\", "/").lstrip("/")


class Checks:
    """Ordered fail-closed check collector."""

    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, name: str, ok: Any, detail: Any = "") -> bool:
        okb = bool(ok)
        self.items.append(
            {
                "group": group,
                "name": name,
                "ok": okb,
                "detail": str(detail)[:2400],
            }
        )
        return okb

    def eq(self, group: str, name: str, got: Any, want: Any, extra: str = "") -> bool:
        ok = got == want
        detail = f"got={got!r} want={want!r}"
        if extra:
            detail += f" {extra}"
        return self.add(group, name, ok, detail)

    def failures(self) -> list[dict[str, Any]]:
        return [c for c in self.items if not c["ok"]]

    def summary(self) -> dict[str, Any]:
        total = len(self.items)
        passed = sum(1 for c in self.items if c["ok"])
        by_group: dict[str, dict[str, int]] = {}
        for c in self.items:
            g = by_group.setdefault(c["group"], {"passed": 0, "failed": 0})
            g["passed" if c["ok"] else "failed"] += 1
        return {
            "total": total,
            "passed": passed,
            "failed": total - passed,
            "by_group": by_group,
        }


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def run_cmd(
    argv: list[str],
    *,
    timeout: int = 3600,
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
) -> dict[str, Any]:
    t0 = time.time()
    try:
        proc = subprocess.run(
            [str(a) for a in argv],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
            cwd=str(cwd) if cwd else None,
        )
        rc = proc.returncode
        out = proc.stdout or ""
        err = proc.stderr or ""
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        rc = -9
        out = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        err = f"timeout after {timeout}s"
        timed_out = True
    return {
        "argv": [str(a) for a in argv],
        "returncode": rc,
        "seconds": round(time.time() - t0, 3),
        "stdout": out,
        "stderr": err,
        "timed_out": timed_out,
    }


def pkgtool_env() -> dict[str, str]:
    env = os.environ.copy()
    env.setdefault("DOTNET_ROLL_FORWARD", "Major")
    env.setdefault("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")
    return env


# ---------------------------------------------------------------------------
# MP4 tkhd parser (independent of ffprobe/manifest)
# ---------------------------------------------------------------------------
def iter_boxes(data: bytes, start: int, end: int) -> Iterable[tuple[str, int, int]]:
    off = start
    while off + 8 <= end:
        size = struct.unpack_from(">I", data, off)[0]
        typ = data[off + 4 : off + 8].decode("latin1")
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


def parse_tkhd_dims(payload: bytes) -> tuple[int, int] | None:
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
    return int(round(w)), int(round(h))


def mp4_dimensions(path: Path) -> tuple[int, int] | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    for typ, ps, pe in iter_boxes(data, 0, len(data)):
        if typ != "moov":
            continue
        best: tuple[int, int] | None = None
        for t2, s2, e2 in iter_boxes(data, ps, pe):
            if t2 != "trak":
                continue
            for t3, s3, e3 in iter_boxes(data, s2, e2):
                if t3 != "tkhd":
                    continue
                dims = parse_tkhd_dims(data[s3:e3])
                if dims and (best is None or dims[0] * dims[1] > best[0] * best[1]):
                    best = dims
        return best
    return None


# ---------------------------------------------------------------------------
# Delivery metadata (flexible)
# ---------------------------------------------------------------------------
IDENTITY_KEYS = {
    "sha256": ("sha256", "pkg_sha256", "sha256sum", "pkgSha256"),
    "bytes": ("bytes", "size", "pkg_bytes", "pkgBytes"),
    "filename": ("filename", "fileName", "name", "pkg_name"),
    "label": ("label", "release_label", "status_label"),
    "tag": ("tag", "release_tag"),
    "url": ("url", "downloadPage", "download_url", "direct_url", "directLink", "link"),
    "md5": ("md5", "pkg_md5"),
}


def _collect_dicts(raw: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def walk(node: Any, depth: int) -> None:
        if depth > 3 or not isinstance(node, dict):
            return
        out.append(node)
        for key in ("data", "file", "package", "delivery", "result", "metadata"):
            child = node.get(key)
            if isinstance(child, dict):
                walk(child, depth + 1)
            elif isinstance(child, list):
                for item in child[:5]:
                    if isinstance(item, dict):
                        walk(item, depth + 1)

    walk(raw, 0)
    return out


def delivery_field(raw: Any, field: str) -> Any:
    for d in _collect_dicts(raw):
        for key in IDENTITY_KEYS[field]:
            if key in d and d[key] not in (None, ""):
                return d[key]
    return None


# ---------------------------------------------------------------------------
# Main verification
# ---------------------------------------------------------------------------
def verify(args: argparse.Namespace) -> dict[str, Any]:
    checks = Checks()
    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "agent": AGENT,
        "generated_utc": utc_now(),
        "host": os.environ.get("COMPUTERNAME", "unknown"),
        "inputs": {},
        "identity": {},
        "checks": checks.items,
        "pkgtool": {},
        "extracted": {},
        "runtime_staging": {},
        "final_identity": {},
    }
    inputs = evidence["inputs"]
    pkg = Path(args.pkg).expanduser().resolve()
    release_dir = Path(args.release_dir).expanduser().resolve()
    work_dir = Path(args.work_dir).expanduser().resolve()
    inputs.update(
        {
            "pkg": str(pkg),
            "release_dir": str(release_dir),
            "work_dir": str(work_dir),
            "expected_pkg_sha256": args.pkg_sha256,
            "expected_pkg_bytes": args.pkg_bytes,
            "declared_elf_sha256": args.declared_elf_sha256,
            "bundle_v2_manifest": str(Path(args.bundle_v2_manifest).resolve())
            if args.bundle_v2_manifest
            else None,
            "elf": str(Path(args.elf).resolve()) if args.elf else None,
            "delivery_json": str(Path(args.delivery_json).resolve())
            if args.delivery_json
            else None,
            "delivery_url": args.delivery_url,
            "delivery_filename": args.delivery_filename,
            "delivery_label": args.delivery_label,
            "release_tag": args.release_tag,
        }
    )

    # ----- delivery JSON / expected identity --------------------------------
    delivery_raw = None
    if args.delivery_json:
        try:
            delivery_raw = json.loads(
                Path(args.delivery_json).read_text(encoding="utf-8")
            )
        except Exception as exc:  # noqa: BLE001
            checks.add("delivery", "delivery.json.readable", False, repr(exc))
    d_sha = delivery_field(delivery_raw, "sha256") if delivery_raw is not None else None
    d_bytes = delivery_field(delivery_raw, "bytes") if delivery_raw is not None else None
    d_name = delivery_field(delivery_raw, "filename") if delivery_raw is not None else None
    d_label = delivery_field(delivery_raw, "label") if delivery_raw is not None else None
    d_tag = delivery_field(delivery_raw, "tag") if delivery_raw is not None else None
    d_url = delivery_field(delivery_raw, "url") if delivery_raw is not None else None
    evidence["delivery"] = {
        "sha256": d_sha,
        "bytes": d_bytes,
        "filename": d_name,
        "label": d_label,
        "tag": d_tag,
        "url": d_url,
        "cli_url": args.delivery_url,
        "cli_filename": args.delivery_filename,
        "cli_label": args.delivery_label,
        "cli_tag": args.release_tag,
    }

    exp_sha = (args.pkg_sha256 or d_sha or "").strip().lower()
    exp_bytes = args.pkg_bytes if args.pkg_bytes is not None else d_bytes
    try:
        exp_bytes = int(exp_bytes) if exp_bytes is not None else None
    except (TypeError, ValueError):
        exp_bytes = None
    checks.add(
        "delivery",
        "delivery.expected_sha256_provided",
        bool(re.fullmatch(r"[0-9a-f]{64}", exp_sha or "")),
        f"expected_sha256={exp_sha!r}",
    )
    checks.add(
        "delivery",
        "delivery.expected_bytes_provided",
        isinstance(exp_bytes, int) and exp_bytes > 0,
        f"expected_bytes={exp_bytes!r}",
    )
    if args.pkg_sha256 and d_sha:
        checks.eq("delivery", "delivery.sha256_cli_vs_json", d_sha.lower(), args.pkg_sha256.lower())
    if args.pkg_bytes is not None and d_bytes is not None:
        checks.eq("delivery", "delivery.bytes_cli_vs_json", int(d_bytes), int(args.pkg_bytes))
    if args.delivery_url and d_url:
        checks.add(
            "delivery",
            "delivery.url_cli_vs_json",
            str(args.delivery_url).strip() == str(d_url).strip(),
            f"cli={args.delivery_url} json={d_url}",
        )

    final_name = (
        args.delivery_filename
        or (str(d_name) if d_name else None)
        or pkg.name
    )
    final_label = args.delivery_label or (str(d_label) if d_label else None)
    final_tag = args.release_tag or (str(d_tag) if d_tag else None)
    final_url = args.delivery_url or (str(d_url) if d_url else None)
    evidence["delivery"]["final_filename"] = final_name
    evidence["delivery"]["final_label"] = final_label
    evidence["delivery"]["final_tag"] = final_tag
    evidence["delivery"]["final_url"] = final_url

    # ----- existence / set-up ------------------------------------------------
    if not pkg.is_file():
        checks.add("delivery", "delivery.pkg.exists", False, f"missing {pkg}")
        return _finalize(evidence, checks)
    if not release_dir.is_dir():
        checks.add("delivery", "delivery.release_dir.exists", False, f"missing {release_dir}")
        return _finalize(evidence, checks)

    # ----- single-file / label checks ---------------------------------------
    lname = pkg.name.lower()
    checks.add(
        "delivery",
        "delivery.single_file.not_split_part",
        not (".part-" in lname or lname.endswith((".part-aa", ".part-ab", ".part-ac"))),
        f"pkg filename={pkg.name}",
    )
    checks.add(
        "delivery",
        "delivery.single_file.pkg_extension",
        lname.endswith(".pkg"),
        f"pkg filename={pkg.name}",
    )
    part_files = []
    for pat in ("*.part-*", "*.pkg.part-*"):
        part_files.extend(str(p.name) for p in release_dir.glob(pat))
    checks.eq(
        "delivery",
        "delivery.no_split_parts_in_release_dir",
        sorted(set(part_files)),
        [],
    )
    bad_tokens = ("test-incomplete", "not-release", "interim")
    for label, value in (
        ("pkg_filename", pkg.name),
        ("delivery_filename", str(final_name)),
        ("delivery_label", str(final_label) if final_label else ""),
    ):
        lv = value.lower()
        checks.add(
            "delivery",
            f"delivery.final_label.no_{label}",
            not any(tok in lv for tok in bad_tokens),
            f"{value!r}",
        )
    checks.add(
        "delivery",
        "delivery.final_label.v21_or_canonical_name",
        bool(final_tag and "v2.1" in str(final_tag))
        or bool(final_label and "v2.1" in str(final_label))
        or "v2.1" in str(final_name).lower()
        or re.fullmatch(r"iv0000-dgod00001_00-drunkengoddess00\.pkg", str(final_name).lower()) is not None,
        f"tag={final_tag!r} label={final_label!r} filename={final_name!r}",
    )
    if final_tag:
        checks.eq("delivery", "delivery.final_tag", final_tag, FINAL_TAG)
    if final_url:
        checks.add(
            "delivery",
            "delivery.url.http",
            str(final_url).startswith(("http://", "https://")),
            f"{final_url}",
        )

    # ----- hash the actual single .pkg (streaming) ---------------------------
    t0 = time.time()
    actual_bytes = pkg.stat().st_size
    actual_sha = sha256_file(pkg)
    magic = magic_hex(pkg, 4)
    evidence["identity"] = {
        "pkg_path": str(pkg),
        "pkg_filename": pkg.name,
        "bytes": actual_bytes,
        "sha256": actual_sha,
        "magic": magic,
        "hash_seconds": round(time.time() - t0, 3),
    }
    checks.eq("delivery", "delivery.pkg.bytes", actual_bytes, exp_bytes)
    checks.eq("delivery", "delivery.pkg.sha256", actual_sha, exp_sha)
    checks.eq("delivery", "delivery.pkg.magic", magic, PKG_MAGIC)
    forb_pkg = is_forbidden(actual_sha, FORBIDDEN_PKG_PREFIXES)
    checks.add(
        "delivery",
        "delivery.pkg.not_forbidden_identity",
        forb_pkg is None,
        f"pkg sha256={actual_sha} matches forbidden {forb_pkg}" if forb_pkg else f"pkg sha256={actual_sha} (v2.0/interim/pre-fix/draft excluded)",
    )

    # ----- package-report.json ----------------------------------------------
    report_path = release_dir / "package-report.json"
    if not report_path.is_file():
        checks.add("metadata", "metadata.package_report.exists", False, str(report_path))
        return _finalize(evidence, checks)
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        checks.add("metadata", "metadata.package_report.json", False, repr(exc))
        return _finalize(evidence, checks)
    evidence["metadata"] = {
        "package_report_sha256": sha256_file(report_path),
        "package_report_bytes": report_path.stat().st_size,
    }
    checks.eq("metadata", "report.schema", report.get("schema"), "dg.ps4-package-report/1")
    checks.eq("metadata", "report.status", report.get("status"), "ok")
    checks.eq("metadata", "report.mode", report.get("mode"), "full")
    checks.eq("metadata", "report.dry_run", report.get("dry_run"), False)
    checks.eq("metadata", "report.fixture", report.get("fixture"), None)

    rpkg = report.get("package") or {}
    checks.eq("metadata", "report.package.sha256", rpkg.get("sha256"), actual_sha)
    checks.eq("metadata", "report.package.bytes", rpkg.get("bytes"), actual_bytes)
    checks.eq("metadata", "report.package.magic", rpkg.get("magic"), PKG_MAGIC)
    rname = str(rpkg.get("name") or "")
    checks.add(
        "metadata",
        "report.package.name_pkg",
        rname.lower().endswith(".pkg") and not any(t in rname.lower() for t in bad_tokens),
        f"name={rname!r}",
    )

    rapp = report.get("app") or {}
    r_elf = rapp.get("elf") or {}
    r_eboot = rapp.get("eboot") or {}
    checks.eq("metadata", "report.app.fself", rapp.get("fself"), "created-from-elf")
    checks.eq("metadata", "report.app.elf.magic", r_elf.get("magic"), ELF_MAGIC)
    checks.eq("metadata", "report.app.eboot.magic", r_eboot.get("magic"), FSELF_MAGIC)
    checks.add(
        "metadata",
        "report.app.eboot.sha256_is_hex64",
        bool(re.fullmatch(r"[0-9a-f]{64}", str(r_eboot.get("sha256") or "").lower())),
        f"sha256={r_eboot.get('sha256')!r}",
    )
    elf_sha = str(r_elf.get("sha256") or "").lower()
    elf_bytes = r_elf.get("bytes")
    eboot_sha = str(r_eboot.get("sha256") or "").lower()
    eboot_bytes = r_eboot.get("bytes")
    evidence["final_identity"].update(
        {
            "report_elf_sha256": elf_sha,
            "report_elf_bytes": elf_bytes,
            "report_eboot_sha256": eboot_sha,
            "report_eboot_bytes": eboot_bytes,
            "report_oelf_sha256": r_elf.get("oelf_sha256"),
        }
    )

    # ----- counts / staging shape -------------------------------------------
    staging = report.get("staging") or {}
    extras = staging.get("extras") or []
    files = staging.get("files") or []
    r_val = report.get("validation") or {}
    checks.eq("metadata", "report.extra_asset_file_count", report.get("extra_asset_file_count"), EXPECTED_EXTRAS)
    checks.eq("metadata", "report.staging.extras_len", len(extras), EXPECTED_EXTRAS)
    checks.eq("metadata", "report.staging.files_len", len(files), EXPECTED_STAGING_FILES)
    checks.eq("metadata", "report.staging.asset_file_count", staging.get("asset_file_count"), EXPECTED_ASSET_FILES)
    extras_bytes = sum(int(e.get("bytes") or 0) for e in extras)
    checks.eq("metadata", "report.extra_asset_total_bytes", report.get("extra_asset_total_bytes"), extras_bytes)
    checks.eq("metadata", "report.staging.extra_asset_total_bytes", staging.get("extra_asset_total_bytes"), extras_bytes)
    evidence["identity"]["extras_bytes"] = extras_bytes

    prefixes: dict[str, int] = {}
    for e in extras:
        p = norm_rel(str(e.get("path") or ""))
        top = p.split("/", 1)[0]
        prefixes[top] = prefixes.get(top, 0) + 1
    evidence["runtime_staging"]["extra_prefix_counts"] = prefixes
    checks.eq("metadata", "report.extras_prefix_counts", prefixes, EXTRAS_PREFIX_COUNTS)

    pv = rpkg.get("pkg_validate") or {}
    checks.eq("metadata", "report.pkg_validate.exit_code", pv.get("exit_code"), 0)
    checks.eq("metadata", "report.pkg_validate.ok_checks", pv.get("ok_checks"), 28)
    checks.eq("metadata", "report.pkg_validate.fail_checks", pv.get("fail_checks"), 0)
    pl = rpkg.get("pkg_listentries") or {}
    checks.eq("metadata", "report.pkg_listentries.entries", pl.get("entries"), 14)
    pe = r_val.get("pkg_extract") or {}
    checks.eq("metadata", "report.pkg_extract.exit_code", pe.get("exit_code"), 0)
    checks.eq("metadata", "report.pkg_extract.mismatches", pe.get("mismatches"), [])
    checks.eq("metadata", "report.pkg_extract.checked_files", pe.get("checked_files"), EXPECTED_EXTRACT_CHECKED)
    checks.eq("metadata", "report.pkg_extract.matched_files", pe.get("matched_files"), EXPECTED_EXTRACT_CHECKED)

    # ----- build-info.txt ----------------------------------------------------
    build_info_path = release_dir / "build-info.txt"
    if not build_info_path.is_file():
        alt = release_dir / "release-build-info.txt"
        if alt.is_file():
            build_info_path = alt
    build_info: dict[str, str] = {}
    if build_info_path.is_file():
        build_info = parse_kv(build_info_path.read_text(encoding="utf-8", errors="replace"))
        evidence["metadata"]["build_info_sha256"] = sha256_file(build_info_path)
        evidence["metadata"]["build_info"] = build_info
    checks.add("metadata", "build_info.exists", build_info_path.is_file(), str(build_info_path))
    if build_info:
        bi = build_info
        checks.eq("metadata", "build_info.pkg_sha256", str(bi.get("pkg_sha256", "")).lower(), actual_sha)
        checks.eq("metadata", "build_info.pkg_bytes", str(bi.get("pkg_bytes", "")), str(actual_bytes))
        checks.eq("metadata", "build_info.packaging", bi.get("packaging"), "ok")
        checks.eq("metadata", "build_info.report_status", bi.get("report_status"), "ok")
        checks.eq("metadata", "build_info.package_mode", bi.get("package_mode"), "full")
        checks.eq("metadata", "build_info.package_dry_run", bi.get("package_dry_run"), "0")
        checks.eq("metadata", "build_info.render_ps4_gnm", bi.get("render_ps4_gnm"), "ON")
        checks.eq("metadata", "build_info.extra_asset_file_count", bi.get("extra_asset_file_count"), str(EXPECTED_EXTRAS))
        checks.eq("metadata", "build_info.elf_sha256_vs_report", str(bi.get("elf_sha256", "")).lower(), elf_sha)
        checks.eq("metadata", "build_info.elf_bytes_vs_report", str(bi.get("elf_bytes", "")), str(elf_bytes))
        checks.eq("metadata", "build_info.eboot_sha256_vs_report", str(bi.get("eboot_sha256", "")).lower(), eboot_sha)
        checks.eq("metadata", "build_info.eboot_bytes_vs_report", str(bi.get("eboot_bytes", "")), str(eboot_bytes))
        checks.eq("metadata", "build_info.pkg_validate_ok_checks", bi.get("pkg_validate_ok_checks"), "28")
        checks.eq("metadata", "build_info.pkg_validate_fail_checks", bi.get("pkg_validate_fail_checks"), "0")
        checks.eq("metadata", "build_info.pkg_listentries_entries", bi.get("pkg_listentries_entries"), "14")
        checks.eq("metadata", "build_info.pkg_extract_checked_files", bi.get("pkg_extract_checked_files"), str(EXPECTED_EXTRACT_CHECKED))
        checks.eq("metadata", "build_info.pkg_extract_matched_files", bi.get("pkg_extract_matched_files"), str(EXPECTED_EXTRACT_CHECKED))
        checks.eq("metadata", "build_info.bundle_build_id", bi.get("bundle_build_id"), "game-bundle-v2")
        checks.eq("metadata", "build_info.bundle_manifest_sha256", str(bi.get("bundle_manifest_sha256", "")).lower(), BUNDLE_V2_MANIFEST_SHA256)
        checks.eq("metadata", "build_info.split_release", bi.get("split_release"), "0")
        checks.add(
            "metadata",
            "build_info.prepared_movies_manifest_uniform720_path",
            "prepared_movies_manifest" in str(bi.get("prepared_movies_manifest", "")),
            str(bi.get("prepared_movies_manifest")),
        )

    # ----- release-manifest / SHA256SUMS (no split parts) --------------------
    rm_path = release_dir / "release-manifest.json"
    if rm_path.is_file():
        rm_text = rm_path.read_text(encoding="utf-8", errors="replace")
        try:
            rm = json.loads(rm_text)
        except Exception as exc:  # noqa: BLE001
            rm = None
            checks.add("delivery", "delivery.release_manifest.json", False, repr(exc))
        if isinstance(rm, dict):
            evidence["metadata"]["release_manifest"] = rm
            checks.add(
                "delivery",
                "delivery.release_manifest.no_split_parts",
                ("parts" not in rm and ".part-" not in rm_text),
                f"keys={sorted(rm.keys())}",
            )
            rmpkg = rm.get("package") if isinstance(rm.get("package"), dict) else {}
            if rmpkg:
                checks.eq("delivery", "delivery.release_manifest.package.sha256", str(rmpkg.get("sha256", "")).lower(), actual_sha)
                checks.eq("delivery", "delivery.release_manifest.package.bytes", rmpkg.get("bytes"), actual_bytes)
    sums_path = release_dir / "SHA256SUMS.txt"
    if sums_path.is_file():
        sums_text = sums_path.read_text(encoding="utf-8", errors="replace")
        evidence["metadata"]["sha256sums_sha256"] = sha256_file(sums_path)
        checks.add(
            "delivery",
            "delivery.sha256sums.no_split_parts",
            ".part-" not in sums_text,
            f"sha256sums={sums_path.name}",
        )
        checks.add(
            "delivery",
            "delivery.sha256sums.contains_pkg_sha256",
            actual_sha in sums_text.lower(),
            f"pkg sha256 in {sums_path.name}",
        )
        # every listed metadata hash must match the file in release_dir
        bad_sums: list[str] = []
        for line in sums_text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) != 2 or not re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
                continue
            digest = parts[0].lower()
            name = parts[1].lstrip("*").strip()
            if ".part-" in name or name.lower().endswith(".pkg"):
                continue
            fp = release_dir / name
            if not fp.is_file():
                continue
            if sha256_file(fp) != digest:
                bad_sums.append(name)
        checks.eq("delivery", "delivery.sha256sums.metadata_hashes", bad_sums, [])

    repro_path = release_dir / "reproduce.sh"
    if repro_path.is_file():
        repro_text = repro_path.read_text(encoding="utf-8", errors="replace")
        evidence["metadata"]["reproduce_sha256"] = sha256_file(repro_path)
        m = re.search(r"repo_commit_at_build=['\"]?([0-9a-f]{40})", repro_text)
        evidence["metadata"]["reproduce_repo_commit_at_build"] = m.group(1) if m else None
        m2 = re.search(r"PS4_SPLIT_RELEASE=['\"]?(\d)", repro_text)
        evidence["metadata"]["reproduce_split_release"] = m2.group(1) if m2 else None
        m3 = re.search(r"PS4_RENDER_PS4_GNM=['\"]?(\w+)", repro_text)
        evidence["metadata"]["reproduce_render_ps4_gnm"] = m3.group(1) if m3 else None
        checks.add(
            "metadata",
            "reproduce.exists_nonempty",
            len(repro_text) > 1000,
            f"bytes={len(repro_text)} sha256={evidence['metadata']['reproduce_sha256']}",
        )
        checks.eq("metadata", "reproduce.split_release_0", evidence["metadata"]["reproduce_split_release"], "0")
        m_mode = re.search(r"PS4_PACKAGE_MODE=['\"]?(\w+)", repro_text)
        checks.eq(
            "metadata",
            "reproduce.package_mode_full",
            m_mode.group(1) if m_mode else None,
            "full",
        )
        checks.add(
            "metadata",
            "reproduce.extra_files_present",
            "PS4_EXTRA_FILES" in repro_text,
            "PS4_EXTRA_FILES set",
        )
        checks.add(
            "metadata",
            "reproduce.uniform720_manifest",
            "prepared_movies_manifest" in repro_text and "uniform720" in repro_text.lower(),
            "prepared_movies_manifest + uniform720 referenced",
        )

    # ----- label scans across metadata text ---------------------------------
    scan_texts = {"package_report": report_path.read_text(encoding="utf-8", errors="replace")}
    if build_info_path.is_file():
        scan_texts["build_info"] = build_info_path.read_text(encoding="utf-8", errors="replace")
    if rm_path.is_file():
        scan_texts["release_manifest"] = rm_path.read_text(encoding="utf-8", errors="replace")
    for key, text in scan_texts.items():
        checks.add(
            "label",
            f"label.{key}.no_TEST-INCOMPLETE",
            "TEST-INCOMPLETE" not in text.upper(),
            f"scanned {len(text)} chars",
        )
        checks.add(
            "label",
            f"label.{key}.no_NOT-RELEASE",
            "NOT-RELEASE" not in text.upper(),
            f"scanned {len(text)} chars",
        )

    # ----- PkgTool on actual bytes ------------------------------------------
    pkgtool = Path(args.pkgtool).expanduser().resolve()
    if not pkgtool.is_file():
        checks.add("pkgtool", "pkgtool.exists", False, str(pkgtool))
        return _finalize(evidence, checks)
    env = pkgtool_env()
    evidence["inputs"]["pkgtool"] = str(pkgtool)

    pt_val = run_cmd([str(pkgtool), "pkg_validate", str(pkg)], timeout=1800, env=env)
    evidence["pkgtool"]["validate"] = pt_val
    v_out = pt_val["stdout"] + "\n" + pt_val["stderr"]
    ok_lines = [ln for ln in v_out.splitlines() if ln.strip().startswith("[OK]")]
    fail_lines = [ln for ln in v_out.splitlines() if ln.strip().startswith("[FAIL]")]
    types: dict[str, int] = {}
    for ln in ok_lines:
        m = re.search(r"\((Hash|Limit|Signature)\)", ln)
        if m:
            types[m.group(1)] = types.get(m.group(1), 0) + 1
    checks.eq("pkgtool", "pkgtool.validate.exit_code", pt_val["returncode"], 0)
    checks.eq("pkgtool", "pkgtool.validate.ok_lines", len(ok_lines), 28)
    checks.eq("pkgtool", "pkgtool.validate.fail_lines", len(fail_lines), 0)
    checks.eq("pkgtool", "pkgtool.validate.ok_types", types, {"Hash": 25, "Limit": 1, "Signature": 2})

    pt_list = run_cmd([str(pkgtool), "pkg_listentries", str(pkg)], timeout=600, env=env)
    evidence["pkgtool"]["listentries"] = pt_list
    l_out = pt_list["stdout"] + "\n" + pt_list["stderr"]
    entry_lines = [ln for ln in l_out.splitlines() if ln.strip().startswith("0x")]
    checks.eq("pkgtool", "pkgtool.listentries.exit_code", pt_list["returncode"], 0)
    checks.eq("pkgtool", "pkgtool.listentries.entries", len(entry_lines), 14)
    for name in ("PARAM_SFO", "ICON0_PNG", "DIGESTS", "ENTRY_KEYS", "IMAGE_KEY", "METAS"):
        checks.add("pkgtool", f"pkgtool.listentries.has_{name}", name in l_out, name)

    extract_dir = work_dir / "extract"
    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    extract_dir.mkdir(parents=True, exist_ok=True)
    pt_ext = run_cmd([str(pkgtool), "pkg_extract", str(pkg), str(extract_dir)], timeout=3600, env=env)
    evidence["pkgtool"]["extract"] = pt_ext
    checks.eq("pkgtool", "pkgtool.extract.exit_code", pt_ext["returncode"], 0)
    uroot = extract_dir / "uroot"
    checks.add("pkgtool", "pkgtool.extract.uroot_exists", uroot.is_dir(), str(uroot))
    if not uroot.is_dir():
        return _finalize(evidence, checks)

    extracted: dict[str, dict[str, Any]] = {}
    for fp in sorted(uroot.rglob("*")):
        if not fp.is_file():
            continue
        rel = fp.relative_to(uroot).as_posix()
        extracted[rel] = {"bytes": fp.stat().st_size, "sha256": sha256_file(fp)}
    evidence["extracted"]["file_count"] = len(extracted)

    # Expected: staging.files minus header-only entries + keystone.
    staged_map = {norm_rel(str(f.get("path") or "")): f for f in files}
    header_entries = {
        p for p, f in staged_map.items() if f.get("header_entry") or f.get("kind") in ("icon", "generated-sfo")
    }
    expected_extracted = set(staged_map) - header_entries | {"sce_sys/keystone"}
    missing = sorted(expected_extracted - set(extracted))
    unexpected = sorted(set(extracted) - expected_extracted)
    checks.eq("pkgtool", "pkgtool.extract.missing_files", missing, [])
    checks.eq("pkgtool", "pkgtool.extract.unexpected_files", unexpected, [])
    checks.eq("pkgtool", "pkgtool.extract.file_count", len(extracted), EXPECTED_EXTRACT_CHECKED + 1)
    mismatch: list[str] = []
    for rel in sorted(expected_extracted & set(extracted)):
        if rel == "sce_sys/keystone":
            continue
        want = staged_map.get(rel)
        if not want:
            continue
        got = extracted[rel]
        if got["sha256"] != str(want.get("sha256") or "").lower() or got["bytes"] != want.get("bytes"):
            mismatch.append(rel)
    checks.eq("pkgtool", "pkgtool.extract.staged_hash_mismatches", mismatch, [])
    ks = extracted.get("sce_sys/keystone")
    checks.add(
        "pkgtool",
        "pkgtool.extract.keystone_96b",
        bool(ks and ks["bytes"] == 96),
        f"keystone={ks}",
    )

    # ----- reference bundle uniform720-v2 -----------------------------------
    ref_path = Path(args.bundle_v2_manifest).expanduser().resolve() if args.bundle_v2_manifest else None
    if ref_path is None:
        for cand in (
            Path(__file__).resolve().parents[4] / "analysis" / "bundle_v2" / "manifest.json",
            Path.cwd() / "analysis" / "bundle_v2" / "manifest.json",
        ):
            if cand.is_file():
                ref_path = cand
                break
    ref_ok = False
    if ref_path is None or not ref_path.is_file():
        checks.add("staging", "staging.bundle_ref.exists", False, f"bundle_v2 manifest not found: {ref_path}")
    else:
        ref_sha = sha256_file(ref_path)
        checks.eq(
            "staging",
            "staging.bundle_ref.manifest_sha256",
            ref_sha,
            BUNDLE_V2_MANIFEST_SHA256,
            extra=f"path={ref_path}",
        )
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        # The manifest has a top-level ``packs`` list (10 .dgpack archives) and
        # ``entries`` (pack-internal logical assets + loose on-demand payloads).
        ref_packs = {norm_rel(p["path"]): p for p in ref.get("packs", [])}
        ref_loose = {
            norm_rel(e["path"]): e
            for e in ref.get("entries", [])
            if e.get("storage") == "loose"
        }
        checks.eq("staging", "staging.bundle_ref.pack_count", len(ref_packs), BUNDLE_V2_PACK_COUNT)
        checks.eq("staging", "staging.bundle_ref.loose_count", len(ref_loose), BUNDLE_V2_LOOSE_COUNT)
        loose_total = sum(int(e.get("size") or 0) for e in ref_loose.values())
        checks.eq("staging", "staging.bundle_ref.loose_total_bytes", loose_total, BUNDLE_V2_LOOSE_TOTAL_BYTES)
        ref_ok = ref_sha == BUNDLE_V2_MANIFEST_SHA256

        # assets/manifest.json must be byte-identical to reference manifest
        am = extracted.get("assets/manifest.json")
        checks.add(
            "staging",
            "staging.assets_manifest.sha256",
            bool(am and am["sha256"] == BUNDLE_V2_MANIFEST_SHA256 and am["bytes"] == ref_path.stat().st_size),
            f"extracted={am} ref_bytes={ref_path.stat().st_size}",
        )
        # 10 packs at assets/packs/*.dgpack
        pack_bad: list[str] = []
        for rel, e in ref_packs.items():
            ext_rel = "assets/" + rel
            got = extracted.get(ext_rel)
            if (
                not got
                or got["sha256"] != str(e.get("sha256") or "").lower()
                or got["bytes"] != e.get("bytes")
            ):
                pack_bad.append(f"{ext_rel} got={got} want={e.get('bytes')}/{e.get('sha256')}")
        checks.eq("staging", "staging.bundle_ref.pack_payload_mismatches", pack_bad, [])
        # 85 loose videos at assets/video/movie_XX.mp4
        loose_bad: list[str] = []
        for rel, e in ref_loose.items():
            ext_rel = "assets/" + rel
            got = extracted.get(ext_rel)
            if (
                not got
                or got["sha256"] != str(e.get("sha256") or "").lower()
                or got["bytes"] != e.get("size")
            ):
                loose_bad.append(f"{ext_rel} got={got} want={e.get('size')}/{e.get('sha256')}")
        checks.eq("staging", "staging.bundle_ref.loose_payload_mismatches", loose_bad, [])

    # ----- final ELF / eboot / shaders --------------------------------------
    allowed_elfs = dict(ALLOWED_FINAL_ELFS)
    declared = (args.declared_elf_sha256 or "").strip().lower()
    if declared:
        allowed_elfs.setdefault(declared, (None, "declared final ELF (CLI --declared-elf-sha256)"))
    forb_elf = is_forbidden(elf_sha, FORBIDDEN_ELF_PREFIXES)
    checks.add("final", "final.elf.allowed_final_identity", elf_sha in allowed_elfs, f"report elf sha256={elf_sha} allowed={sorted(allowed_elfs)}")
    checks.add("final", "final.elf.not_forbidden", forb_elf is None, f"matches forbidden {forb_elf}" if forb_elf else f"{elf_sha} not in forbidden set")
    if elf_sha in allowed_elfs and allowed_elfs[elf_sha][0] is not None:
        checks.eq("final", "final.elf.bytes", elf_bytes, allowed_elfs[elf_sha][0])
    if declared:
        checks.eq("final", "final.elf.matches_declared", elf_sha, declared)
    evidence["final_identity"]["elf_label"] = allowed_elfs.get(elf_sha, (None, "unknown"))[1]

    # Host-path token invariant on the provided final ELF bytes (the --elf
    # file whose sha256 must equal report/build-info elf_sha256).
    if args.elf:
        _scan_elf_path = Path(args.elf).expanduser().resolve()
        if _scan_elf_path.is_file():
            _scan_bytes = _scan_elf_path.read_bytes()
            _host_found = sorted({t.decode("latin1") for t in HOST_PATH_TOKENS if t in _scan_bytes})
            _shader_token_count = _scan_bytes.count(CLEAN_SHADER_DIR_TOKEN)
            evidence["final_identity"]["elf_bytes_scan"] = {
                "path": str(_scan_elf_path),
                "bytes": len(_scan_bytes),
                "host_path_tokens_found": _host_found,
                "clean_shader_dir_token_count": _shader_token_count,
                "host_program_files_token_count": _scan_bytes.count(b"C:/Program Files"),
            }
            checks.eq("final", "final.elf.host_path_tokens_absent", _host_found, [])
            checks.eq("final", "final.elf.clean_shader_dir_token_once", _shader_token_count, 1)

    ext_eboot = extracted.get("eboot.bin")
    checks.add("final", "final.eboot.extracted", ext_eboot is not None, f"{ext_eboot}")
    if ext_eboot:
        checks.eq("final", "final.eboot.sha256_vs_report", ext_eboot["sha256"], eboot_sha)
        checks.eq("final", "final.eboot.bytes_vs_report", ext_eboot["bytes"], eboot_bytes)
        eboot_magic = magic_hex(uroot / "eboot.bin", 4)
        checks.eq("final", "final.eboot.magic_fself", eboot_magic, FSELF_MAGIC)
        forb_eb = is_forbidden(ext_eboot["sha256"], FORBIDDEN_EBOOT_PREFIXES)
        checks.add("final", "final.eboot.not_forbidden", forb_eb is None, f"matches forbidden {forb_eb}" if forb_eb else f"{ext_eboot['sha256']} not in forbidden set")

    # 7 pinned shaders in report extras + extracted tree
    extras_map = {norm_rel(str(e.get("path") or "")): e for e in extras}
    shader_ok = 0
    for rel, size, sha in SHADERS:
        ent = extras_map.get(rel)
        ext = extracted.get(rel)
        ok = bool(
            ent
            and ent.get("bytes") == size
            and str(ent.get("sha256") or "").lower() == sha
            and ext
            and ext["bytes"] == size
            and ext["sha256"] == sha
        )
        shader_ok += 1 if ok else 0
        checks.add(
            "final",
            f"final.shader.{Path(rel).name}",
            ok,
            f"want bytes={size} sha={sha}; report={ent}; extracted={ext}",
        )
    checks.eq("final", "final.shaders.verified_count", shader_ok, len(SHADERS))
    evidence["final_identity"]["shader_manifest_sha256"] = SHADER_MANIFEST_SHA256

    # ----- runtime staging: boot files --------------------------------------
    boot_ok = 0
    for rel, size, sha in BOOT_FILES:
        ent = extras_map.get(rel)
        ext = extracted.get(rel)
        ok_rep = bool(ent and ent.get("bytes") == size and str(ent.get("sha256") or "").lower() == sha)
        ok_ext = bool(ext and ext["bytes"] == size and ext["sha256"] == sha)
        ok = ok_rep and ok_ext
        boot_ok += 1 if ok else 0
        checks.add("staging", f"staging.boot.report.{rel}", ok_rep, f"want bytes={size} sha={sha}; report={ent}")
        checks.add("staging", f"staging.boot.extracted.{rel}", ok_ext, f"want bytes={size} sha={sha}; extracted={ext}")
    checks.eq("staging", "staging.boot.verified_count", boot_ok, len(BOOT_FILES))

    # ----- runtime staging: movie manifest copies + 85 payloads -------------
    manifest_entries = {}
    for rel in MOVIE_MANIFEST_COPIES:
        ent = extras_map.get(rel)
        ext = extracted.get(rel)
        manifest_entries[rel] = {"report": ent, "extracted": ext}
        checks.add(
            "staging",
            f"staging.movie_manifest.present.{rel}",
            bool(ent and ext and ent.get("sha256") == (ext or {}).get("sha256") and ent.get("bytes") == (ext or {}).get("bytes")),
            f"report={ent} extracted={ext}",
        )
    man_shas = sorted({(v["extracted"] or {}).get("sha256", "MISSING") for v in manifest_entries.values()})
    man_bytes = sorted({(v["extracted"] or {}).get("bytes", -1) for v in manifest_entries.values()})
    checks.eq("staging", "staging.movie_manifest.three_copies_same_sha256", len(man_shas), 1, extra=f"shas={man_shas}")
    checks.eq("staging", "staging.movie_manifest.three_copies_same_bytes", len(man_bytes), 1, extra=f"bytes={man_bytes}")
    man_sha = man_shas[0] if man_shas else "MISSING"
    checks.add(
        "staging",
        "staging.movie_manifest.not_stale_action_policy",
        man_sha != STALE_MOVIE_MANIFEST_SHA and "MISSING" not in man_sha,
        f"manifest sha256={man_sha} (stale={STALE_MOVIE_MANIFEST_SHA})",
    )
    evidence["runtime_staging"]["movie_manifest_sha256"] = man_sha
    evidence["runtime_staging"]["movie_manifest_bytes"] = man_bytes[0] if man_bytes else None

    prepared = None
    man_path = uroot / MOVIE_MANIFEST_COPIES[0]
    if man_path.is_file():
        try:
            prepared = json.loads(man_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            checks.add("staging", "staging.movie_manifest.json", False, repr(exc))
    checks.add("staging", "staging.movie_manifest.parsed", isinstance(prepared, dict), "json object")
    movie_total = 0
    if isinstance(prepared, dict):
        checks.eq("staging", "staging.movie_manifest.schema", prepared.get("schema"), "dgps4.prepared-movies.v1")
        checks.eq("staging", "staging.movie_manifest.policy", prepared.get("policy"), "uniform720")
        summary = prepared.get("summary") or {}
        checks.eq("staging", "staging.movie_manifest.summary.inputs", summary.get("inputs"), MOVIE_COUNT)
        checks.eq("staging", "staging.movie_manifest.summary.outputs", summary.get("outputs"), MOVIE_COUNT)
        checks.eq("staging", "staging.movie_manifest.summary.passed", summary.get("passed"), MOVIE_COUNT)
        checks.eq("staging", "staging.movie_manifest.summary.failed", summary.get("failed"), 0)
        checks.eq("staging", "staging.movie_manifest.summary.escalated", summary.get("escalated"), 0)
        checks.eq("staging", "staging.movie_manifest.summary.actions", summary.get("actions"), {"transcode": MOVIE_COUNT})
        checks.eq(
            "staging",
            "staging.movie_manifest.summary.output_resolutions",
            summary.get("output_resolutions"),
            {"1280x720": MOVIE_COUNT},
        )
        checks.eq(
            "staging",
            "staging.movie_manifest.summary.output_video_profiles",
            summary.get("output_video_profiles"),
            {"High@L4.0": MOVIE_COUNT},
        )
        checks_eq = summary.get("checks") or {}
        checks.eq(
            "staging",
            "staging.movie_manifest.summary.checks_all_85",
            {k: v for k, v in sorted(checks_eq.items())},
            {
                "audio_ok": 85,
                "decode_ok": 85,
                "duration_ok": 85,
                "faststart_ok": 85,
                "fps_ok": 85,
                "frames_ok": 85,
                "no_ctts_ok": 85,
                "probe_ok": 85,
            },
        )
        srcm = prepared.get("source_manifest") or {}
        checks.eq("staging", "staging.movie_manifest.source_manifest.sha256", str(srcm.get("sha256") or "").lower(), SOURCE_MANIFEST_SHA256)
        checks.eq("staging", "staging.movie_manifest.source_manifest.videos", srcm.get("videos"), MOVIE_COUNT)
        checks.eq("staging", "staging.movie_manifest.summary.pack_digest_sha256", str(summary.get("pack_digest_sha256") or "").lower(), UNIFORM720_PACK_DIGEST)
        videos = prepared.get("videos") or []
        checks.eq("staging", "staging.movie_manifest.videos_len", len(videos), MOVIE_COUNT)
        movie_total = int(summary.get("output_bytes") or 0)
        evidence["runtime_staging"]["movie_manifest_summary"] = {
            "policy": prepared.get("policy"),
            "inputs": summary.get("inputs"),
            "outputs": summary.get("outputs"),
            "passed": summary.get("passed"),
            "failed": summary.get("failed"),
            "escalated": summary.get("escalated"),
            "actions": summary.get("actions"),
            "output_bytes": summary.get("output_bytes"),
            "output_resolutions": summary.get("output_resolutions"),
            "output_video_profiles": summary.get("output_video_profiles"),
            "pack_digest_sha256": summary.get("pack_digest_sha256"),
        }
        ref_loose = {}
        if ref_path and ref_path.is_file():
            ref = json.loads(ref_path.read_text(encoding="utf-8"))
            ref_loose = {
                norm_rel(e["path"]): e
                for e in ref.get("entries", [])
                if e.get("storage") == "loose"
            }
        bad_manifest_entries: list[str] = []
        bad_movies: list[str] = []
        bad_dims: list[str] = []
        bad_assets_copy: list[str] = []
        bad_records: list[str] = []
        digest_lines: list[tuple[int, str]] = []
        indices = []
        for rec in videos:
            idx = rec.get("index")
            indices.append(idx)
            out = rec.get("output") or {}
            inp = rec.get("input") or {}
            want_rel = f"movies/movie_{int(idx):02d}.mp4" if isinstance(idx, int) else "?"
            if rec.get("output_relpath") != want_rel:
                bad_manifest_entries.append(f"idx={idx} output_relpath={rec.get('output_relpath')!r}")
                continue
            # runtime record invariants for a regenerated uniform720 manifest:
            # every clip transcoded, ok=true, no errors, all verify flags true.
            vflags = rec.get("verify") or {}
            expect_flags = ("probe", "faststart", "decode", "frames", "fps", "duration", "audio", "no_ctts")
            if (
                rec.get("action") != "transcode"
                or rec.get("ok") is not True
                or rec.get("errors") != []
                or any(vflags.get(k) is not True for k in expect_flags)
                or out.get("profile") != "High"
                or out.get("level") != 40
                or out.get("video_codec") != "h264"
                or out.get("pix_fmt") != "yuv420p"
                or out.get("faststart") is not True
                or out.get("has_ctts") is not False
            ):
                bad_records.append(
                    f"idx={idx} action={rec.get('action')} ok={rec.get('ok')} errors={rec.get('errors')} "
                    f"flags={ {k: vflags.get(k) for k in expect_flags} } out_profile={out.get('profile')}@L{out.get('level')}"
                )
            if isinstance(idx, int):
                digest_lines.append(
                    (
                        idx,
                        f"{idx}\t{rec.get('action')}\t{inp.get('sha256')}\t{out.get('sha256')}\t{out.get('bytes')}\n",
                    )
                )
            ref_entry = ref_loose.get(f"video/movie_{int(idx):02d}.mp4")
            if ref_entry is not None:
                meta = ref_entry.get("meta") or {}
                if (
                    out.get("bytes") != ref_entry.get("size")
                    or str(out.get("sha256") or "").lower() != str(ref_entry.get("sha256") or "").lower()
                    or out.get("width") != meta.get("width")
                    or out.get("height") != meta.get("height")
                ):
                    bad_manifest_entries.append(
                        f"idx={idx} out={out.get('bytes')}/{out.get('sha256')}/{out.get('width')}x{out.get('height')} "
                        f"ref={ref_entry.get('size')}/{ref_entry.get('sha256')}/{meta.get('width')}x{meta.get('height')}"
                    )
            else:
                bad_manifest_entries.append(f"idx={idx} missing ref entry")
            movie_rel = want_rel
            assets_rel = f"assets/video/movie_{int(idx):02d}.mp4"
            mv = extracted.get(movie_rel)
            av = extracted.get(assets_rel)
            exp_sha = str((ref_entry or {}).get("sha256") or out.get("sha256") or "").lower()
            exp_bytes = (ref_entry or {}).get("size") or out.get("bytes")
            if not mv or mv["sha256"] != exp_sha or mv["bytes"] != exp_bytes:
                bad_movies.append(f"{movie_rel} got={mv} want={exp_bytes}/{exp_sha}")
            if not av or av["sha256"] != exp_sha or av["bytes"] != exp_bytes:
                bad_assets_copy.append(f"{assets_rel} got={av} want={exp_bytes}/{exp_sha}")
            if mv:
                dims = mp4_dimensions(uroot / movie_rel)
                if dims != (1280, 720):
                    bad_dims.append(f"{movie_rel} tkhd={dims}")
        checks.eq("staging", "staging.movie_manifest.indices_0_84", sorted(i for i in indices if isinstance(i, int)), list(range(MOVIE_COUNT)))
        checks.eq("staging", "staging.movie_manifest.records_transcode_ok_verify", bad_records, [])
        recomputed_digest = sha256_bytes(
            "".join(line for _, line in sorted(digest_lines)).encode("utf-8")
        )
        checks.eq("staging", "staging.movie_manifest.recomputed_pack_digest", recomputed_digest, UNIFORM720_PACK_DIGEST)
        checks.eq("staging", "staging.movie_manifest.entries_vs_bundle_v2", bad_manifest_entries, [])
        checks.eq("staging", "staging.movies.payload_mismatches", bad_movies, [])
        checks.eq("staging", "staging.movies.assets_video_copy_mismatches", bad_assets_copy, [])
        checks.eq("staging", "staging.movies.tkhd_dims_1280x720", bad_dims, [])
        checks.eq("staging", "staging.movie_manifest.output_bytes", movie_total, BUNDLE_V2_LOOSE_TOTAL_BYTES)
        # report extras + staged files include the 85 movies at movies/ path
        extras_movies = sorted(
            p for p in extras_map if re.fullmatch(r"movies/movie_\d\d\.mp4", p)
        )
        checks.eq("staging", "staging.movies.extras_count", len(extras_movies), MOVIE_COUNT)
        assets_videos = sorted(
            p for p in staged_map if re.fullmatch(r"assets/video/movie_\d\d\.mp4", p)
        )
        checks.eq("staging", "staging.movies.assets_video_count", len(assets_videos), MOVIE_COUNT)

    # font atlas pages
    atlas_missing = [p for p in ATLAS_PAGES if p not in extras_map or p not in extracted]
    checks.eq("staging", "staging.font_atlas.pages_047_present", atlas_missing, [])

    # ----- optional ELF -> eboot/create-fself reproduction -------------------
    if args.elf:
        elf_path = Path(args.elf).expanduser().resolve()
        create_fself = Path(args.create_fself).expanduser().resolve() if args.create_fself else None
        if not elf_path.is_file():
            checks.add("final", "final.fself.elf_exists", False, str(elf_path))
        elif not create_fself or not create_fself.is_file():
            checks.add("final", "final.fself.create_fself_exists", False, str(create_fself))
        else:
            elf_file_sha = sha256_file(elf_path)
            checks.eq("final", "final.fself.input_elf_sha256_matches_report", elf_file_sha, elf_sha)
            eboot_path = uroot / "eboot.bin"
            eboot_data = eboot_path.read_bytes() if eboot_path.is_file() else b""
            embedded_paths = [
                tok.decode("latin1")
                for tok in re.findall(rb"[\x20-\x7e]{4,}", eboot_data)
                if tok.lower().endswith((b".elf", b".elf\x00")) or b".elf" in tok.lower()
            ]
            candidates = [p for p in embedded_paths if p.lower().endswith(".elf")]
            evidence["final_identity"]["embedded_elf_path_strings"] = candidates[:10]
            if not candidates:
                checks.add("final", "final.fself.embedded_elf_path_found", False, f"tokens={embedded_paths[:10]}")
            else:
                target_str = candidates[0]
                target_fs = Path(target_str)
                # write the captured ELF at the exact embedded path so
                # create-fself reproduces the eboot byte-for-byte
                repro_ok = False
                repro_detail = ""
                try:
                    if not target_fs.is_absolute():
                        checks.add("final", "final.fself.embedded_path_absolute", False, target_str)
                    else:
                        if target_fs.exists():
                            existing_sha = sha256_file(target_fs) if target_fs.is_file() else "DIR"
                        else:
                            existing_sha = ""
                        if existing_sha not in ("", elf_file_sha):
                            checks.add("final", "final.fself.embedded_path_no_conflict", False, f"{target_fs} exists sha={existing_sha}")
                        else:
                            target_fs.parent.mkdir(parents=True, exist_ok=True)
                            if existing_sha == "":
                                shutil.copyfile(elf_path, target_fs)
                            fself_work = work_dir / "fself"
                            fself_work.mkdir(parents=True, exist_ok=True)
                            oelf_out = fself_work / "repro.oelf"
                            eboot_out = fself_work / "repro.eboot.bin"
                            for p in (oelf_out, eboot_out):
                                if p.exists():
                                    p.unlink()
                            fenv = os.environ.copy()
                            tc_root = args.toolchain_root or str(create_fself.parent.parent.parent)
                            fenv["OO_PS4_TOOLCHAIN"] = tc_root
                            res = run_cmd(
                                [
                                    str(create_fself),
                                    f"-in={target_str}",
                                    f"-out={oelf_out}",
                                    f"-eboot={eboot_out}",
                                    "--paid",
                                    "0x3800000000000011",
                                ],
                                timeout=600,
                                env=fenv,
                            )
                            evidence["final_identity"]["create_fself"] = {
                                "argv": res["argv"],
                                "returncode": res["returncode"],
                                "stdout": res["stdout"][-1000:],
                                "stderr": res["stderr"][-1000:],
                                "embedded_in": target_str,
                            }
                            if res["returncode"] != 0 or not eboot_out.is_file() or not oelf_out.is_file():
                                repro_detail = f"create-fself failed rc={res['returncode']} stderr={res['stderr'][-400:]}"
                            else:
                                repro_eboot_sha = sha256_file(eboot_out)
                                repro_oelf_sha = sha256_file(oelf_out)
                                repro_ok = repro_eboot_sha == eboot_sha and eboot_out.read_bytes() == eboot_data
                                repro_detail = (
                                    f"input={target_str} repro_eboot_sha={repro_eboot_sha} "
                                    f"shipped_eboot_sha={eboot_sha} repro_oelf_sha={repro_oelf_sha} "
                                    f"shipped_oelf_sha={build_info.get('oelf_sha256')}"
                                )
                                evidence["final_identity"]["create_fself"].update(
                                    {
                                        "repro_eboot_sha256": repro_eboot_sha,
                                        "repro_eboot_bytes": eboot_out.stat().st_size,
                                        "repro_oelf_sha256": repro_oelf_sha,
                                        "repro_oelf_bytes": oelf_out.stat().st_size,
                                        "eboot_byte_identical": repro_ok,
                                    }
                                )
                                if build_info.get("oelf_sha256"):
                                    checks.eq(
                                        "final",
                                        "final.fself.reproduced_oelf_sha256",
                                        repro_oelf_sha,
                                        build_info.get("oelf_sha256"),
                                    )
                except Exception as exc:  # noqa: BLE001
                    repro_detail = f"exception {exc!r}"
                checks.add("final", "final.fself.eboot_byte_identical_reproduction", repro_ok, repro_detail)

    # ----- verdict -----------------------------------------------------------
    return _finalize(evidence, checks)


def _finalize(evidence: dict[str, Any], checks: Checks) -> dict[str, Any]:
    summary = checks.summary()
    evidence["checks"] = checks.items
    evidence["summary"] = summary
    evidence["verdict"] = "PASS" if summary["failed"] == 0 and summary["total"] > 0 else "FAIL"
    failures = checks.failures()
    evidence["failures"] = [
        {"group": c["group"], "name": c["name"], "detail": c["detail"]} for c in failures
    ]
    return evidence


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Independent fail-closed verifier for the p93 final PKG v2.1 single-file artifact (agent-12).",
    )
    ap.add_argument("--pkg", required=True, help="path to the single full .pkg file to verify")
    ap.add_argument("--release-dir", required=True, help="directory with package-report.json/build-info.txt/reproduce.sh")
    ap.add_argument("--work-dir", default=None, help="scratch directory for extraction (default: temp next to pkg)")
    ap.add_argument("--pkg-sha256", default=None, help="declared expected PKG SHA-256 (64 hex)")
    ap.add_argument("--pkg-bytes", type=int, default=None, help="declared expected PKG byte size")
    ap.add_argument("--delivery-json", default=None, help="optional delivery metadata JSON (host/url/sha256/bytes/filename/label)")
    ap.add_argument("--delivery-url", default=None, help="optional delivery URL (e.g. gofile download page)")
    ap.add_argument("--delivery-filename", default=None, help="optional hosted delivery filename")
    ap.add_argument("--delivery-label", default=None, help="optional delivery label (must not be TEST-INCOMPLETE)")
    ap.add_argument("--release-tag", default=None, help="optional release tag (expected ps4-fake-pkg-v2.1)")
    ap.add_argument("--declared-elf-sha256", default=None, help="optional declared final ELF sha256 beyond the default allowed set")
    ap.add_argument("--elf", default=None, help="optional final ELF file for create-fself eboot reproduction proof")
    ap.add_argument("--pkgtool", default=str(Path(__file__).resolve().parents[4] / "work" / "PS4Toolchain" / "bin" / "windows" / "PkgTool.Core.exe"))
    ap.add_argument("--create-fself", default=None, help="create-fself.exe path (default: sibling of --pkgtool)")
    ap.add_argument("--toolchain-root", default=None, help="OO_PS4_TOOLCHAIN root for create-fself (default: derived)")
    ap.add_argument("--bundle-v2-manifest", default=None, help="path to bundle-uniform720-v2 analysis/bundle_v2/manifest.json")
    ap.add_argument("--output", default=None, help="write evidence JSON to this path")
    ap.add_argument("--quiet", action="store_true", help="only print final summary line")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if not args.work_dir:
        args.work_dir = str(Path(args.pkg).expanduser().resolve().parent / "_agent12_verify_work")
    if not args.create_fself:
        args.create_fself = str(Path(args.pkgtool).expanduser().resolve().parent / "create-fself.exe")
    try:
        evidence = verify(args)
    except Exception as exc:  # noqa: BLE001
        import traceback

        print(f"agent12 verifier ERROR: {exc!r}", file=sys.stderr)
        traceback.print_exc()
        return 2
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    summary = evidence["summary"]
    print(
        f"AGENT12_FINAL_V21_{evidence['verdict']}: total={summary['total']} "
        f"passed={summary['passed']} failed={summary['failed']} "
        f"pkg_sha256={evidence.get('identity', {}).get('sha256')} "
        f"pkg_bytes={evidence.get('identity', {}).get('bytes')}"
    )
    if not args.quiet:
        for failure in evidence.get("failures", []):
            print(f"  FAIL [{failure['group']}] {failure['name']}: {failure['detail']}")
    return 0 if evidence["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
