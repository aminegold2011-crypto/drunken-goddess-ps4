#!/usr/bin/env python3
"""p93 helper agent-36: fail-closed release-delivery truth gate for v2.1.

Independent, stdlib-only verifier for the *delivery* of the canonical
single-file PS4 fake PKG v2.1 (p95+p87 tree 5ad3c14a / clean ELF a1b86d9f).
It complements (does not call) the ELF/SELF/payload verifiers: it audits the
release metadata bundle, the SHA-256 ledger, the build-provenance script, the
declared host delivery (single .pkg, no split parts / TEST labels), the live
GitHub release, and the owner report claims.

Canonical artifact (a44 build on agent-30, verified by fleet):
  PKG    IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg
         2,784,952,320 B
         sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755
         md5    2ff15c6578807a96f54cb398f18ca41a  magic 7f434e54
  ELF    a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7
         8,561,560 B
  eboot  38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70
         6,904,240 B
  tree   repo_commit_at_build=5ad3c14af19980e608cbaf7f840f82773c52d967
  321 extra files / 423 staged / 96 assets / manifest 370f53cf (292,017 B)
  7 shaders (set 8cfd506e) / 3 boot pins / pkg_validate 28 OK 0 FAIL
  pkg_extract 421/421

Exit codes: 0 PASS, 1 FAIL, 5 PENDING (final delivery not yet published /
required live evidence missing). Nothing in this tool downloads or uploads.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TOOL = "verify_release_delivery_agent36"
SCHEMA = "dg.ps4-p93.agent36.release-delivery-audit/1"

CANON_PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
CANON_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
CANON_PKG_BYTES = 2784952320
CANON_PKG_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
CANON_PKG_MAGIC = "7f434e54"
CANON_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANON_ELF_BYTES = 8561560
CANON_EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
CANON_EBOOT_BYTES = 6904240
CANON_TREE_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
CANON_BUILD_INFO_SHA = "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc"
CANON_BUILD_INFO_BYTES = 2776
CANON_REPORT_SHA = "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"
CANON_REPORT_BYTES = 272190
CANON_REPRODUCE_SHA = "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"
CANON_REPRODUCE_BYTES = 96268
CANON_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
CANON_MANIFEST_BYTES = 292017
CANON_SHADER_SET_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
CANON_BUNDLE_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
CANON_SFO_SHA = "f8b6ad254decbdbdddb9cf96baa23f2a96b72efa62ca31181c2f80a991a5925a"
CANON_EXTRA_COUNT = 321
CANON_STAGED_FILES = 423
CANON_ASSET_FILES = 96
CANON_EXTRA_BYTES = 191388946
CANON_VALIDATE_OK = 28
CANON_EXTRACT_FILES = 421
CANON_LISTENTRIES = 14
CANON_RELEASE_TAG = "ps4-fake-pkg-v2.1"
CANON_REPO = "aminegold2011-crypto/drunken-goddess-ps4"

# SHA-256 prefix denylist of withdrawn / stale / bad-ELF artifacts.
FORBIDDEN_SHA_PREFIXES = {
    "9fa31ab5": "ps4-fake-pkg-v2.0 (superseded)",
    "6c411665": "interim TEST-INCOMPLETE gofile package (crash report)",
    "50899a05": "stale p93 split candidate (2-part, 8-extra)",
    "14681c9e": "withdrawn bad-ELF a13c gofile 3riUYlij",
    "625189d9": "pre-fix 318-extra draft (missing 3 boot pins)",
    "e68992e0": "stale draft pkg",
    "85696293": "F5F288ED stale-source candidate",
    "6a334b32": "F5F288ED stale-source candidate",
    "be81fbd2": "bad-ELF (mangled C:/Program Files/Git/app0 shader dir)",
    "d6942f9a": "bad-ELF (mangled shader dir, interim)",
    "277b75e1": "bad-ELF rejected",
    "f5f288ed": "stale ef7 source + synthetic victory_coin_reward hook",
}
FORBIDDEN_LABEL_TOKENS = [
    "test-incomplete", "test-only", "not-release", "interim", "incomplete-",
    "-test", "test_only", "notrelease",
]
FORBIDDEN_URL_CODES = {
    "3riuyliJ".lower(): "withdrawn bad-ELF gofile (a50)",
    "bvweg0pt": "withdrawn bad-ELF gofile (a50)",
    "izfkeh6a": "interim TEST-INCOMPLETE gofile (user crash report)",
}

# Byte-level pins verified from the canonical package-report.json (agent-30 a44).
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json":
        ("f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json":
        ("f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json":
        ("a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
MANIFEST_PATHS = [
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
]
SHADER_PINS = {
    "assets/shaders/clear.frag.sb": ("be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630", 240),
    "assets/shaders/dg_2d.frag.sb": ("411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192", 340),
    "assets/shaders/dg_2d.vert.sb": ("7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d", 228),
    "assets/shaders/dg_scene3d.frag.sb": ("3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb", 384),
    "assets/shaders/dg_scene3d.vert.sb": ("7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3", 308),
    "assets/shaders/tri_static.frag.sb": ("a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f", 248),
    "assets/shaders/tri_static.vert.sb": ("dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c", 304),
}
SFO_FIELDS = {
    "APP_VER": "1.00",
    "CATEGORY": "gd",
    "CONTENT_ID": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
    "TITLE": "Drunken Goddess Reflux",
    "TITLE_ID": "DGOD00001",
    "VERSION": "1.00",
}
STALE_MANIFEST_PREFIX = "1df0c144"


class Checker:
    def __init__(self) -> None:
        self.checks: list[dict[str, str]] = []
        self.facts: dict[str, Any] = {}

    def add(self, status: str, cid: str, ok: bool, detail: str) -> bool:
        st = status if ok else ("FAIL" if status in ("PASS", "WARN") else status)
        self.checks.append({"id": cid, "status": st, "detail": str(detail)})
        return bool(ok)

    def check(self, cid: str, ok: bool, detail: str) -> bool:
        return self.add("PASS", cid, ok, detail)

    def fail(self, cid: str, detail: str) -> None:
        self.checks.append({"id": cid, "status": "FAIL", "detail": str(detail)})

    def warn(self, cid: str, ok: bool, detail: str) -> None:
        if ok:
            self.checks.append({"id": cid, "status": "PASS", "detail": str(detail)})
        else:
            self.checks.append({"id": cid, "status": "WARN", "detail": str(detail)})

    def pending(self, cid: str, detail: str) -> None:
        self.checks.append({"id": cid, "status": "PENDING", "detail": str(detail)})

    def counts(self) -> dict[str, int]:
        out = {"PASS": 0, "FAIL": 0, "WARN": 0, "PENDING": 0}
        for c in self.checks:
            out[c["status"]] = out.get(c["status"], 0) + 1
        return out


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            if k and re.fullmatch(r"[A-Za-z0-9_.-]+", k):
                out[k] = v.strip()
    return out


def parse_sha256sums(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-fA-F]{64})\s+[* ]?(.+)$", line)
        if not m:
            out.append(("!MALFORMED!", line))
            continue
        out.append((m.group(1).lower(), m.group(2).strip()))
    return out


def forbidden_reason(value: str) -> str | None:
    low = value.lower()
    for prefix, why in FORBIDDEN_SHA_PREFIXES.items():
        if low.startswith(prefix):
            return f"{prefix}... = {why}"
    return None


def label_problem(text: str) -> str | None:
    low = text.lower()
    for tok in FORBIDDEN_LABEL_TOKENS:
        if tok in low:
            return f"forbidden label token {tok!r}"
    return None


def url_problem(url: str) -> str | None:
    low = url.lower()
    for code, why in FORBIDDEN_URL_CODES.items():
        if re.search(r"/d/" + re.escape(code) + r"(?:[^a-z0-9]|$)", low):
            return f"forbidden delivery link {code} = {why}"
    return None


def has_null_wrapped_token(data: bytes, token: bytes) -> bool:
    """Count occurrences of token that are NUL wrapped on both sides."""
    needle = b"\x00" + token + b"\x00"
    return data.count(needle)


def scan_elf_bytes(data: bytes) -> dict[str, Any]:
    host_tokens = {
        "C:/": data.count(b"C:/"),
        "C:\\": data.count(b"C:\\"),
        "Program Files": data.count(b"Program Files"),
        "dgps4-a": data.count(b"dgps4-a"),
        "/Users/": data.count(b"/Users/"),
    }
    shader = b"/app0/assets/shaders"
    return {
        "bytes": len(data),
        "magic": data[:4].hex(),
        "host_tokens": host_tokens,
        "shader_token_total": data.count(shader),
        "shader_token_nul_wrapped": has_null_wrapped_token(data, shader),
    }


def scan_eboot_bytes(data: bytes) -> dict[str, Any]:
    shader = b"/app0/assets/shaders"
    return {
        "bytes": len(data),
        "magic": data[:4].hex(),
        "program_files": data.count(b"Program Files"),
        "c_program_files": data.count(b"C:/Program Files"),
        "shader_token_total": data.count(shader),
        "shader_token_nul_wrapped": has_null_wrapped_token(data, shader),
        "c_drive_total": data.count(b"C:/"),
    }


# ---------------------------------------------------------------------------
# Metadata bundle audit
# ---------------------------------------------------------------------------
def audit_metadata_dir(c: Checker, mdir: Path, pkg_path: Path | None,
                       elf_path: Path | None, eboot_path: Path | None) -> None:
    facts = c.facts
    facts["metadata_dir"] = str(mdir)
    if not mdir.is_dir():
        c.fail("metadata.dir.exists", f"not a directory: {mdir}")
        return

    required = ["package-report.json", "build-info.txt", "reproduce.sh", "SHA256SUMS.txt"]
    for name in required:
        p = mdir / name
        c.check(f"metadata.file.{name}.present", p.is_file(), str(p))
    if not all((mdir / n).is_file() for n in required):
        return

    # --- actual file hashes -------------------------------------------------
    file_hashes: dict[str, str] = {}
    for name in required + ["drunken_goddess.elf", "drunken_goddess.eboot.bin"]:
        p = mdir / name
        if p.is_file():
            file_hashes[name] = sha256_file(p)
    facts["metadata_files"] = {
        n: {"bytes": (mdir / n).stat().st_size, "sha256": h}
        for n, h in file_hashes.items()
    }

    c.check("file.package_report.sha256",
            file_hashes.get("package-report.json") == CANON_REPORT_SHA,
            f"{file_hashes.get('package-report.json')} expected {CANON_REPORT_SHA}")
    c.check("file.package_report.bytes",
            (mdir / "package-report.json").stat().st_size == CANON_REPORT_BYTES,
            f"{(mdir / 'package-report.json').stat().st_size} expected {CANON_REPORT_BYTES}")
    c.check("file.build_info.sha256",
            file_hashes.get("build-info.txt") == CANON_BUILD_INFO_SHA,
            f"{file_hashes.get('build-info.txt')} expected {CANON_BUILD_INFO_SHA}")
    c.check("file.build_info.bytes",
            (mdir / "build-info.txt").stat().st_size == CANON_BUILD_INFO_BYTES,
            f"{(mdir / 'build-info.txt').stat().st_size} expected {CANON_BUILD_INFO_BYTES}")
    c.check("file.reproduce.sha256",
            file_hashes.get("reproduce.sh") == CANON_REPRODUCE_SHA,
            f"{file_hashes.get('reproduce.sh')} expected {CANON_REPRODUCE_SHA}")
    c.check("file.reproduce.bytes",
            (mdir / "reproduce.sh").stat().st_size == CANON_REPRODUCE_BYTES,
            f"{(mdir / 'reproduce.sh').stat().st_size} expected {CANON_REPRODUCE_BYTES}")
    sums_sha = file_hashes.get("SHA256SUMS.txt", "")
    facts["sha256sums_sha256"] = sums_sha
    facts["sha256sums_bytes"] = (mdir / "SHA256SUMS.txt").stat().st_size

    # --- package-report.json ------------------------------------------------
    try:
        rep = json.loads((mdir / "package-report.json").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        c.fail("report.json_parse", f"{exc}")
        rep = {}
    if isinstance(rep, dict):
        c.check("report.schema", rep.get("schema") == "dg.ps4-package-report/1",
                f"schema={rep.get('schema')!r}")
        c.check("report.status_ok", rep.get("status") == "ok", f"status={rep.get('status')!r}")
        c.check("report.mode_full", rep.get("mode") == "full", f"mode={rep.get('mode')!r}")
        c.check("report.dry_run_false", rep.get("dry_run") is False, f"dry_run={rep.get('dry_run')!r}")
        c.check("report.fixture_null", rep.get("fixture") is None, f"fixture={rep.get('fixture')!r}")
        c.check("report.generated_utc_present",
                bool(re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$", str(rep.get("generated_utc", "")))),
                f"generated_utc={rep.get('generated_utc')!r}")

        pkg = rep.get("package") if isinstance(rep.get("package"), dict) else {}
        c.check("report.pkg.name", pkg.get("name") == CANON_PKG_NAME, f"name={pkg.get('name')!r}")
        c.check("report.pkg.bytes", pkg.get("bytes") == CANON_PKG_BYTES,
                f"bytes={pkg.get('bytes')!r} expected {CANON_PKG_BYTES}")
        c.check("report.pkg.sha256", pkg.get("sha256") == CANON_PKG_SHA,
                f"sha256={pkg.get('sha256')!r}")
        c.check("report.pkg.magic", str(pkg.get("magic", "")).lower() == CANON_PKG_MAGIC,
                f"magic={pkg.get('magic')!r}")
        why = forbidden_reason(str(pkg.get("sha256", "")))
        c.check("report.pkg.not_forbidden", why is None, why or "not in denylist")

        app = rep.get("app") if isinstance(rep.get("app"), dict) else {}
        elf = app.get("elf") if isinstance(app.get("elf"), dict) else {}
        eboot = app.get("eboot") if isinstance(app.get("eboot"), dict) else {}
        c.check("report.elf.sha256", elf.get("sha256") == CANON_ELF_SHA,
                f"sha256={elf.get('sha256')!r}")
        c.check("report.elf.bytes", elf.get("bytes") == CANON_ELF_BYTES,
                f"bytes={elf.get('bytes')!r}")
        c.check("report.elf.magic", str(elf.get("magic", "")).lower() == "7f454c46",
                f"magic={elf.get('magic')!r}")
        why = forbidden_reason(str(elf.get("sha256", "")))
        c.check("report.elf.not_forbidden", why is None, why or "not in denylist")
        c.check("report.eboot.sha256", eboot.get("sha256") == CANON_EBOOT_SHA,
                f"sha256={eboot.get('sha256')!r}")
        c.check("report.eboot.bytes", eboot.get("bytes") == CANON_EBOOT_BYTES,
                f"bytes={eboot.get('bytes')!r}")

        sfo = (pkg.get("sfo") if isinstance(pkg.get("sfo"), dict) else {})
        fields = sfo.get("fields") if isinstance(sfo.get("fields"), dict) else {}
        c.check("report.sfo.fields", fields == SFO_FIELDS, f"fields={fields!r}")
        c.check("report.sfo.sha256", sfo.get("sha256") == CANON_SFO_SHA,
                f"sfo sha256={sfo.get('sha256')!r}")

        pv = pkg.get("pkg_validate") if isinstance(pkg.get("pkg_validate"), dict) else {}
        c.check("report.pkg_validate.exit0", pv.get("exit_code") == 0, f"exit={pv.get('exit_code')!r}")
        c.check("report.pkg_validate.ok28", pv.get("ok_checks") == CANON_VALIDATE_OK,
                f"ok_checks={pv.get('ok_checks')!r}")
        c.check("report.pkg_validate.fail0", pv.get("fail_checks") == 0,
                f"fail_checks={pv.get('fail_checks')!r}")
        pl = pkg.get("pkg_listentries") if isinstance(pkg.get("pkg_listentries"), dict) else {}
        c.check("report.listentries.14", pl.get("entries") == CANON_LISTENTRIES,
                f"entries={pl.get('entries')!r}")
        c.check("report.listentries.sfo_icon",
                pl.get("has_param_sfo") is True and pl.get("has_icon0_png") is True,
                f"sfo={pl.get('has_param_sfo')!r} icon={pl.get('has_icon0_png')!r}")

        staging = rep.get("staging") if isinstance(rep.get("staging"), dict) else {}
        c.check("report.staging.file_count", staging.get("file_count") == CANON_STAGED_FILES,
                f"file_count={staging.get('file_count')!r}")
        c.check("report.staging.asset_file_count", staging.get("asset_file_count") == CANON_ASSET_FILES,
                f"asset_file_count={staging.get('asset_file_count')!r}")
        c.check("report.staging.extra_count",
                staging.get("extra_asset_file_count") == CANON_EXTRA_COUNT
                and rep.get("extra_asset_file_count") == CANON_EXTRA_COUNT,
                f"staging={staging.get('extra_asset_file_count')!r} top={rep.get('extra_asset_file_count')!r}")
        c.check("report.staging.extra_bytes",
                staging.get("extra_asset_total_bytes") == CANON_EXTRA_BYTES
                and rep.get("extra_asset_total_bytes") == CANON_EXTRA_BYTES,
                f"staging={staging.get('extra_asset_total_bytes')!r} top={rep.get('extra_asset_total_bytes')!r}")
        c.check("report.staging.planned", staging.get("planned") is True, f"planned={staging.get('planned')!r}")

        extras = staging.get("extras") if isinstance(staging.get("extras"), list) else []
        c.check("report.extras.length", len(extras) == CANON_EXTRA_COUNT, f"len={len(extras)}")
        ext_map: dict[str, tuple[str, int, str]] = {}
        dup = False
        for e in extras:
            if not isinstance(e, dict):
                continue
            p = str(e.get("path", ""))
            if p in ext_map:
                dup = True
            ext_map[p] = (str(e.get("kind", "")), int(e.get("bytes", -1)), str(e.get("sha256", "")))
        c.check("report.extras.unique_paths", not dup and len(ext_map) == len(extras),
                f"unique={len(ext_map)} total={len(extras)}")
        c.check("report.extras.bytes_sum",
                sum(v[1] for v in ext_map.values()) == CANON_EXTRA_BYTES,
                f"sum={sum(v[1] for v in ext_map.values())} expected {CANON_EXTRA_BYTES}")
        for path, (want_sha, want_bytes) in BOOT_PINS.items():
            got = ext_map.get(path)
            c.check(f"report.boot_pin.{path}",
                    got is not None and got[2] == want_sha and got[1] == want_bytes,
                    f"got={got!r} want sha={want_sha[:12]} bytes={want_bytes}")
        for path in MANIFEST_PATHS:
            got = ext_map.get(path)
            c.check(f"report.manifest_copy.{path}",
                    got is not None and got[2] == CANON_MANIFEST_SHA and got[1] == CANON_MANIFEST_BYTES,
                    f"got={got!r}")
        shader_paths = sorted(p for p in ext_map if p.startswith("assets/shaders/"))
        c.check("report.shader_count", len(shader_paths) == len(SHADER_PINS),
                f"count={len(shader_paths)} paths={shader_paths}")
        for path, (want_sha, want_bytes) in SHADER_PINS.items():
            got = ext_map.get(path)
            c.check(f"report.shader.{path.rsplit('/', 1)[-1]}",
                    got is not None and got[2] == want_sha and got[1] == want_bytes
                    and got[0] == "shader",
                    f"got={got!r}")
        c.check("report.stale_manifest_absent",
                all(v[2] != STALE_MANIFEST_PREFIX and not v[2].startswith(STALE_MANIFEST_PREFIX)
                    for v in ext_map.values())
                and STALE_MANIFEST_PREFIX not in json.dumps(rep),
                "stale action-policy manifest 1df0c144 must not appear anywhere in report")
        facts["extras_kinds"] = {
            k: sum(1 for v in ext_map.values() if v[0] == k)
            for k in sorted({v[0] for v in ext_map.values()})
        }

        val = rep.get("validation") if isinstance(rep.get("validation"), dict) else {}
        pe = val.get("pkg_extract") if isinstance(val.get("pkg_extract"), dict) else {}
        c.check("report.pkg_extract.exit0", pe.get("exit_code") == 0, f"exit={pe.get('exit_code')!r}")
        c.check("report.pkg_extract.checked421", pe.get("checked_files") == CANON_EXTRACT_FILES,
                f"checked={pe.get('checked_files')!r}")
        c.check("report.pkg_extract.matched421", pe.get("matched_files") == CANON_EXTRACT_FILES,
                f"matched={pe.get('matched_files')!r}")
        c.check("report.pkg_extract.no_mismatches", pe.get("mismatches") in ([], None),
                f"mismatches={pe.get('mismatches')!r}")
        vv = val.get("pkg_validate") if isinstance(val.get("pkg_validate"), dict) else {}
        c.check("report.validation.pkg_validate",
                vv.get("ok_checks") == CANON_VALIDATE_OK and vv.get("fail_checks") == 0,
                f"ok={vv.get('ok_checks')!r} fail={vv.get('fail_checks')!r}")
        c.check("report.reference_verified", val.get("reference_verified") is True,
                f"reference_verified={val.get('reference_verified')!r}")
        bman = val.get("bundle_manifest") if isinstance(val.get("bundle_manifest"), dict) else {}
        c.check("report.bundle_manifest.exit0", bman.get("exit_code") == 0,
                f"exit={bman.get('exit_code')!r}")
        bundle = rep.get("bundle") if isinstance(rep.get("bundle"), dict) else {}
        ref = bundle.get("reference") if isinstance(bundle.get("reference"), dict) else {}
        c.check("report.bundle.mode_full", bundle.get("mode") == "full", f"mode={bundle.get('mode')!r}")
        c.check("report.bundle.reference_kind",
                ref.get("reference_kind") == "versioned-reference-json"
                and ref.get("reference_label") == "bundle-uniform720-v2",
                f"kind={ref.get('reference_kind')!r} label={ref.get('reference_label')!r}")
        c.check("report.bundle.reference_verified", ref.get("reference_verified") is True,
                f"reference_verified={ref.get('reference_verified')!r}")
        c.check("report.bundle.allow_nonreference_false",
                ref.get("allow_nonreference") is False,
                f"allow_nonreference={ref.get('allow_nonreference')!r}")
        exp_hashes = ref.get("expected_hashes") if isinstance(ref.get("expected_hashes"), dict) else {}
        c.check("report.bundle.expected_manifest_hash",
                exp_hashes.get("manifest.json") == CANON_BUNDLE_MANIFEST_SHA,
                f"expected manifest.json={exp_hashes.get('manifest.json')!r}")
        meta = ref.get("reference_meta") if isinstance(ref.get("reference_meta"), dict) else {}
        c.check("report.bundle.reference_meta",
                meta.get("build_id") == "game-bundle-v2"
                and meta.get("expected_counts") == {"entries": 2681, "loose_entries": 85, "packs": 10}
                and meta.get("expected_totals") == {"loose_bytes": 118386369,
                                                    "pack_bytes": 2444803422,
                                                    "total_bytes": 2563189791},
                f"reference_meta={meta!r}")
        facts["report_bundle_reference"] = {
            k: ref.get(k) for k in ("is_reference_bundle", "reference_kind", "reference_label",
                                    "reference_verified", "allow_nonreference") if k in ref
        }

    # --- build-info.txt -----------------------------------------------------
    bi_text = (mdir / "build-info.txt").read_text(encoding="utf-8", errors="replace")
    bi = parse_kv(bi_text)
    facts["build_info_labels"] = {
        k: bi.get(k) for k in ("bundle_reference_label", "bundle_reference_kind",
                               "packaging", "split_release", "extra_file_count",
                               "prepared_movies_manifest_sha256", "repo_commit_at_build")
        if k in bi
    }
    expected_bi = {
        "pkg_name": CANON_PKG_NAME,
        "pkg_bytes": str(CANON_PKG_BYTES),
        "pkg_sha256": CANON_PKG_SHA,
        "pkg_magic": CANON_PKG_MAGIC,
        "elf_sha256": CANON_ELF_SHA,
        "elf_bytes": str(CANON_ELF_BYTES),
        "eboot_sha256": CANON_EBOOT_SHA,
        "eboot_bytes": str(CANON_EBOOT_BYTES),
        "packaging": "ok",
        "package_mode": "full",
        "package_dry_run": "0",
        "split_release": "0",
        "render_ps4_gnm": "ON",
        "prepared_movies_manifest_sha256": CANON_MANIFEST_SHA,
        "extra_file_count": str(CANON_EXTRA_COUNT),
        "pkg_report_sha256": CANON_PKG_SHA,
        "report_status": "ok",
        "bundle_manifest_sha256": CANON_BUNDLE_MANIFEST_SHA,
        "bundle_build_id": "game-bundle-v2",
        "bundle_packs": "10",
        "bundle_reference_label": "bundle-uniform720-v2",
        "pkg_validate_ok_checks": str(CANON_VALIDATE_OK),
        "pkg_validate_fail_checks": "0",
        "pkg_extract_checked_files": str(CANON_EXTRACT_FILES),
        "pkg_extract_matched_files": str(CANON_EXTRACT_FILES),
        "pkg_listentries_entries": str(CANON_LISTENTRIES),
        "extra_asset_file_count": str(CANON_EXTRA_COUNT),
        "extra_asset_total_bytes": str(CANON_EXTRA_BYTES),
        "content_id": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
        "title_id": "DGOD00001",
        "version": "1.00",
        "oelf_sha256": "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3",
        "repo_commit_at_build": CANON_TREE_COMMIT,
    }
    for key, want in expected_bi.items():
        got = bi.get(key)
        if key == "repo_commit_at_build" and got is None:
            continue  # optional in build-info; reproduce.sh carries it
        c.check(f"build_info.{key}", got == want, f"got={got!r} want={want!r}")
    c.check("build_info.prepared_manifest_name",
            "uniform720" in bi.get("prepared_movies_manifest", "")
            or "370f53cf" in bi.get("prepared_movies_manifest", ""),
            f"prepared_movies_manifest={bi.get('prepared_movies_manifest')!r}")
    c.check("build_info.shader_dir_clean",
            bool(bi.get("shader_dir")) and "Program Files" not in bi.get("shader_dir", "")
            and "C:/Program Files" not in bi.get("shader_dir", ""),
            f"shader_dir={bi.get('shader_dir')!r}")
    c.check("build_info.no_stale_manifest",
            STALE_MANIFEST_PREFIX not in bi_text,
            "stale 1df0c144 must not appear in build-info")
    why = forbidden_reason(str(bi.get("pkg_sha256", ""))) or forbidden_reason(str(bi.get("elf_sha256", "")))
    c.check("build_info.not_forbidden", why is None, why or "not in denylist")
    facts["build_info_extra_file_list_count"] = bi.get("extra_file_list_count")

    # --- reproduce.sh -------------------------------------------------------
    rp_text = (mdir / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    facts["reproduce_generated_utc"] = (re.search(r"^# generated_utc=([^\s]+)$", rp_text, re.M) or [None, None])[1]
    m = re.search(r"^#\s*repo_commit_at_build='([^']*)'$", rp_text, re.M)
    commit = m.group(1) if m else None
    facts["reproduce_repo_commit_at_build"] = commit
    c.check("reproduce.commit_canonical",
            commit == CANON_TREE_COMMIT,
            f"repo_commit_at_build={commit!r} expected {CANON_TREE_COMMIT}")
    c.check("reproduce.commit_not_unknown", bool(commit) and commit.lower() != "unknown",
            f"repo_commit_at_build={commit!r}")
    c.check("reproduce.mode_full", bool(re.search(r"^# mode=full dry_run=0$", rp_text, re.M))
            and "export PS4_PACKAGE_MODE='full'" in rp_text,
            "need '# mode=full dry_run=0' and PS4_PACKAGE_MODE='full'")
    c.check("reproduce.split_disabled",
            bool(re.search(r"^# split_release=0\b", rp_text, re.M))
            and "export PS4_SPLIT_RELEASE='0'" in rp_text
            and "export PS4_SPLIT_RELEASE='1'" not in rp_text,
            "single-file reproduce must pin split_release=0 / PS4_SPLIT_RELEASE='0'")
    obs_expected = {
        "observed.report_status": "ok",
        "observed.report_dry_run": "False",
        "observed.bundle_build_id": "game-bundle-v2",
        "observed.bundle_manifest_sha256": CANON_BUNDLE_MANIFEST_SHA,
        "observed.eboot_sha256": CANON_EBOOT_SHA,
        "observed.pkg_name": CANON_PKG_NAME,
        "observed.pkg_bytes": str(CANON_PKG_BYTES),
        "observed.pkg_sha256": CANON_PKG_SHA,
        "observed.extra_asset_file_count": str(CANON_EXTRA_COUNT),
        "observed.extra_asset_total_bytes": str(CANON_EXTRA_BYTES),
        "observed.bundle_reference_label": "bundle-uniform720-v2",
        "observed.bundle_reference_verified": "True",
    }
    for key, want in obs_expected.items():
        got = (re.search(r"^#\s*" + re.escape(key) + r"=(.*)$", rp_text, re.M) or [None, None])[1]
        c.check(f"reproduce.{key}", str(got) == want, f"got={got!r} want={want!r}")
    varm = re.search(r'PS4_PREPARED_MOVIES_MANIFEST="\$\{PS4_PREPARED_MOVIES_MANIFEST:-([^"}]*)\}"', rp_text)
    manifest_path = varm.group(1) if varm else ""
    c.check("reproduce.prepared_manifest_uniform720",
            bool(manifest_path) and ("uniform720" in manifest_path.lower() or "370f53cf" in manifest_path.lower()),
            f"PS4_PREPARED_MOVIES_MANIFEST default={manifest_path!r}")
    c.check("reproduce.prepared_manifest_not_stale",
            STALE_MANIFEST_PREFIX not in rp_text
            and not re.search(r"PS4_PREPARED_MOVIES_MANIFEST:-[^\"}]*analysis/video/prepared_movies_manifest\.json", rp_text),
            "reproduce must not replay stale action-policy manifest 1df0c144")
    shm = re.search(r'PS4_SHADER_DIR="\$\{PS4_SHADER_DIR:-([^"}]*)\}"', rp_text)
    shader_default = shm.group(1) if shm else ""
    c.check("reproduce.shader_dir_clean",
            bool(shader_default) and "Program Files" not in shader_default and "dgps4-a30" in shader_default,
            f"PS4_SHADER_DIR default={shader_default!r}")
    extra_lines = re.findall(r"^# extra_file_at_build='([^']*)' -> '([^']*)'$", rp_text, re.M)
    facts["reproduce_extra_file_lines"] = len(extra_lines)
    c.check("reproduce.extra_file_lines_313", len(extra_lines) == 313, f"lines={len(extra_lines)}")
    if isinstance(rep, dict):
        extras_list = rep.get("staging", {}).get("extras", []) if isinstance(rep.get("staging"), dict) else []
        extra_paths = {str(e.get("path", "")) for e in extras_list if isinstance(e, dict)}
        staged_from_lines = {dst for _, dst in extra_lines}
        covered_elsewhere = set(SHADER_PINS) | {"assets/prepared_movies_manifest.json"}
        expected_lines = extra_paths - covered_elsewhere
        c.check("reproduce.extra_lines_match_staging",
                staged_from_lines == expected_lines,
                f"lines_paths={len(staged_from_lines)} expected={len(expected_lines)} "
                f"missing={sorted(expected_lines - staged_from_lines)[:5]} "
                f"extra={sorted(staged_from_lines - expected_lines)[:5]}")
        c.check("reproduce.extra_paths_unique",
                len(staged_from_lines) == len(extra_lines),
                f"unique={len(staged_from_lines)} total={len(extra_lines)}")
    c.check("reproduce.no_forbidden_hash",
            not any(pref in rp_text.lower() for pref in
                    ("9fa31ab5", "6c411665", "50899a05", "14681c9e", "be81fbd2", "d6942f9a")),
            "no withdrawn/forbidden artifact hash referenced in reproduce.sh")
    c.check("reproduce.observed_pkg_not_forbidden",
            forbidden_reason(str((re.search(r"^# observed\.pkg_sha256=(\S+)", rp_text, re.M) or [None, ""])[1])) is None,
            "observed.pkg_sha256 not in denylist")

    # --- SHA256SUMS.txt -----------------------------------------------------
    sums_text = (mdir / "SHA256SUMS.txt").read_text(encoding="utf-8", errors="replace")
    entries = parse_sha256sums(sums_text)
    malformed = [n for h, n in entries if h == "!MALFORMED!"]
    listed: dict[str, str] = {}
    dup_names: list[str] = []
    for h, n in entries:
        if h == "!MALFORMED!":
            continue
        if n in listed:
            dup_names.append(n)
        listed[n] = h
    facts["sha256sums_entries"] = len(listed)
    c.check("sums.format_ok", not malformed, f"malformed={malformed[:5]}")
    c.check("sums.no_duplicates", not dup_names, f"duplicates={dup_names[:5]}")
    for req in [CANON_PKG_NAME, "build-info.txt", "package-report.json", "reproduce.sh",
                "drunken_goddess.elf", "drunken_goddess.eboot.bin"]:
        c.check(f"sums.requires.{req}", req in listed, f"{req} listed={req in listed}")
    pin_expected = {
        CANON_PKG_NAME: CANON_PKG_SHA,
        "build-info.txt": CANON_BUILD_INFO_SHA,
        "package-report.json": CANON_REPORT_SHA,
        "reproduce.sh": CANON_REPRODUCE_SHA,
        "drunken_goddess.elf": CANON_ELF_SHA,
        "drunken_goddess.eboot.bin": CANON_EBOOT_SHA,
    }
    for name, want in pin_expected.items():
        if name in listed:
            c.check(f"sums.pin.{name}", listed[name] == want,
                    f"listed={listed[name]} want={want}")
    mismatches: list[str] = []
    checked_present = 0
    for name, want in listed.items():
        p = mdir / name
        if p.is_file():
            checked_present += 1
            got = sha256_file(p)
            if got != want:
                mismatches.append(f"{name}: listed={want[:12]} actual={got[:12]}")
    facts["sha256sums_checked_present_files"] = checked_present
    c.check("sums.listed_files_match", not mismatches, f"checked={checked_present} mismatches={mismatches[:5]}")
    # coverage: files present in the out dir that the ledger does not cover,
    # and ledger entries absent from this (possibly partial) metadata snapshot
    dir_files = sorted(p.name for p in mdir.iterdir()
                       if p.is_file() and p.name not in ("SHA256SUMS.txt",))
    unlisted = [n for n in dir_files if n not in listed]
    absent = [n for n in listed if not (mdir / n).is_file()]
    facts["unlisted_files_in_metadata_dir"] = unlisted
    facts["listed_files_absent_from_snapshot"] = absent
    c.warn("sums.unlisted_files", not unlisted,
           f"unlisted={unlisted}" if unlisted else "all metadata-dir files covered")
    c.warn("sums.listed_files_absent", not absent,
           f"absent={absent[:8]}{'...' if len(absent) > 8 else ''} ({len(absent)} listed entries not in snapshot)"
           if absent else "all ledger files present and verified")

    # --- optional ELF / eboot byte scans ------------------------------------
    elf_file = elf_path or (mdir / "drunken_goddess.elf")
    if elf_file and Path(elf_file).is_file():
        data = Path(elf_file).read_bytes()
        scan = scan_elf_bytes(data)
        h = sha256_bytes(data)
        facts["elf_scan"] = {**scan, "sha256": h, "path": str(elf_file)}
        c.check("elf.file_sha256", h == CANON_ELF_SHA, f"sha256={h}")
        c.check("elf.file_bytes", len(data) == CANON_ELF_BYTES, f"bytes={len(data)}")
        c.check("elf.magic", scan["magic"] == "7f454c46", f"magic={scan['magic']}")
        c.check("elf.no_host_tokens", all(v == 0 for v in scan["host_tokens"].values()),
                f"host_tokens={scan['host_tokens']}")
        c.check("elf.single_clean_shader_token",
                scan["shader_token_total"] == 1 and scan["shader_token_nul_wrapped"] == 1,
                f"total={scan['shader_token_total']} nul_wrapped={scan['shader_token_nul_wrapped']}")
    eb_file = eboot_path or (mdir / "drunken_goddess.eboot.bin")
    if eb_file and Path(eb_file).is_file():
        data = Path(eb_file).read_bytes()
        scan = scan_eboot_bytes(data)
        h = sha256_bytes(data)
        facts["eboot_scan"] = {**scan, "sha256": h, "path": str(eb_file)}
        c.check("eboot.file_sha256", h == CANON_EBOOT_SHA, f"sha256={h}")
        c.check("eboot.file_bytes", len(data) == CANON_EBOOT_BYTES, f"bytes={len(data)}")
        c.check("eboot.magic", scan["magic"] == "4f153d1d", f"magic={scan['magic']}")
        c.check("eboot.no_host_shader_path",
                scan["program_files"] == 0 and scan["c_program_files"] == 0,
                f"program_files={scan['program_files']} c_program_files={scan['c_program_files']}")
        c.check("eboot.single_clean_shader_token",
                scan["shader_token_total"] == 1 and scan["shader_token_nul_wrapped"] == 1,
                f"total={scan['shader_token_total']} nul_wrapped={scan['shader_token_nul_wrapped']}")

    # --- optional PKG bytes -------------------------------------------------
    if pkg_path is not None:
        p = Path(pkg_path)
        if not p.is_file():
            c.fail("pkg.exists", f"not a file: {p}")
        else:
            with p.open("rb") as f:
                magic = f.read(4).hex()
            size = p.stat().st_size
            h = sha256_file(p)
            facts["pkg_file"] = {"path": str(p), "bytes": size, "sha256": h, "magic": magic}
            c.check("pkg.bytes", size == CANON_PKG_BYTES, f"bytes={size} expected {CANON_PKG_BYTES}")
            c.check("pkg.sha256", h == CANON_PKG_SHA, f"sha256={h}")
            c.check("pkg.magic", magic == CANON_PKG_MAGIC, f"magic={magic}")
            why = forbidden_reason(h)
            c.check("pkg.not_forbidden", why is None, why or "not in denylist")
            if isinstance(rep, dict):
                rpkg = rep.get("package", {}) if isinstance(rep.get("package"), dict) else {}
                c.check("pkg.matches_report",
                        rpkg.get("sha256") == h and rpkg.get("bytes") == size,
                        f"report={(rpkg.get('sha256'), rpkg.get('bytes'))} actual={(h, size)}")
            c.check("pkg.matches_sums", listed.get(CANON_PKG_NAME) == h,
                    f"sums={listed.get(CANON_PKG_NAME)} actual={h}")


# ---------------------------------------------------------------------------
# final_delivery.json audit
# ---------------------------------------------------------------------------
def _find_first(obj: Any, keys: tuple[str, ...]) -> Any:
    if isinstance(obj, dict):
        for k in keys:
            if k in obj and obj[k] not in (None, ""):
                return obj[k]
        for v in obj.values():
            got = _find_first(v, keys)
            if got is not None:
                return got
    elif isinstance(obj, list):
        for v in obj:
            got = _find_first(v, keys)
            if got is not None:
                return got
    return None


def audit_delivery_json(c: Checker, path: Path) -> None:
    if not path.is_file():
        c.fail("delivery.json.exists", f"not a file: {path}")
        return
    try:
        raw = path.read_text(encoding="utf-8")
        obj = json.loads(raw)
    except Exception as exc:  # noqa: BLE001
        c.fail("delivery.json.parse", f"{exc}")
        return
    c.check("delivery.json.object", isinstance(obj, dict), f"type={type(obj).__name__}")
    if not isinstance(obj, dict):
        return
    c.facts["delivery_json"] = {"path": str(path), "sha256": sha256_bytes(raw.encode("utf-8")),
                                "schema": obj.get("schema")}
    schema = obj.get("schema")
    if schema is not None:
        c.check("delivery.schema", schema == "dgps4.p93.final-delivery/1", f"schema={schema!r}")
    name = _find_first(obj, ("name", "filename", "fileName", "pkg_name"))
    size = _find_first(obj, ("size", "bytes", "pkg_bytes", "pkgBytes"))
    se = _find_first(obj, ("sha256", "pkg_sha256", "sha256sum", "pkgSha256"))
    page = _find_first(obj, ("downloadPage", "url", "download_url", "direct_url", "link"))
    md5 = _find_first(obj, ("md5", "pkg_md5"))
    label = _find_first(obj, ("label", "release_label", "status_label"))
    elfsha = _find_first(obj, ("embedded_elf_sha256", "elf_sha256"))
    mansha = _find_first(obj, ("prepared_movies_manifest_sha256",))

    c.check("delivery.name", name == CANON_PKG_NAME, f"name={name!r}")
    c.check("delivery.single_pkg_file",
            isinstance(name, str) and name.endswith(".pkg") and ".part-" not in name
            and "part-aa" not in name,
            f"filename must be the single full .pkg, got {name!r}")
    c.check("delivery.bytes", size == CANON_PKG_BYTES, f"bytes={size!r} expected {CANON_PKG_BYTES}")
    se_s = str(se or "").lower()
    c.check("delivery.sha256", se_s == CANON_PKG_SHA, f"sha256={se!r}")
    why = forbidden_reason(se_s)
    c.check("delivery.sha256_not_forbidden", why is None, why or "not in denylist")
    if md5 is not None:
        c.check("delivery.md5", str(md5).lower() == CANON_PKG_MD5, f"md5={md5!r}")
    c.check("delivery.download_page_present",
            isinstance(page, str) and page.startswith("https://"),
            f"downloadPage={page!r}")
    if isinstance(page, str):
        c.check("delivery.download_page_allowed", url_problem(page) is None,
                url_problem(page) or page)
    if label is not None:
        lp = label_problem(str(label))
        c.check("delivery.label_clean", lp is None, lp or f"label={label!r}")
    if name is not None:
        c.check("delivery.filename_clean", label_problem(str(name)) is None,
                label_problem(str(name)) or f"name={name!r}")
    if elfsha is not None:
        c.check("delivery.embedded_elf_sha256", str(elfsha).lower() == CANON_ELF_SHA,
                f"embedded_elf_sha256={elfsha!r}")
        c.check("delivery.embedded_elf_not_forbidden",
                forbidden_reason(str(elfsha)) is None,
                forbidden_reason(str(elfsha)) or "not in denylist")
    if mansha is not None:
        c.check("delivery.prepared_manifest_sha256", str(mansha).lower() == CANON_MANIFEST_SHA,
                f"prepared_movies_manifest_sha256={mansha!r}")
        c.check("delivery.prepared_manifest_not_stale",
                str(mansha).lower() != STALE_MANIFEST_PREFIX, "stale 1df0c144 manifest")
    # every URL in the delivery JSON must be clean (mirrors etc.)
    urls = re.findall(r"https?://[^\s\"'<>]+", raw)
    bad_urls = sorted({u for u in urls if url_problem(u)})
    c.check("delivery.no_forbidden_links", not bad_urls,
            f"bad={bad_urls}" if bad_urls else f"{len(urls)} url(s) clean")
    # every 64-hex declared hash must not be a forbidden artifact identity
    hashes = {h.lower() for h in re.findall(r"\b[0-9a-fA-F]{64}\b", raw)}
    bad_hashes = sorted(h for h in hashes if forbidden_reason(h))
    c.check("delivery.no_forbidden_hashes", not bad_hashes,
            f"bad={[h[:12] + '...' for h in bad_hashes]}" if bad_hashes else f"{len(hashes)} hash(es) clean")
    # mirrors: if present, each must agree on size/sha256
    mirrors = obj.get("mirrors") if isinstance(obj.get("mirrors"), list) else []
    mirror_problems: list[str] = []
    for i, m in enumerate(mirrors):
        if not isinstance(m, dict):
            mirror_problems.append(f"mirror[{i}] not object")
            continue
        ms = m.get("sha256") or m.get("pkg_sha256")
        mb = m.get("size") if "size" in m else m.get("bytes")
        mu = m.get("downloadPage") or m.get("url") or m.get("link")
        if ms is not None and str(ms).lower() != CANON_PKG_SHA:
            mirror_problems.append(f"mirror[{i}] sha256={str(ms)[:12]}... != canonical")
        if mb is not None and mb != CANON_PKG_BYTES:
            mirror_problems.append(f"mirror[{i}] bytes={mb} != {CANON_PKG_BYTES}")
        if mu is not None and not str(mu).startswith("https://"):
            mirror_problems.append(f"mirror[{i}] non-https url")
        if isinstance(mu, str) and url_problem(mu):
            mirror_problems.append(f"mirror[{i}] {url_problem(mu)}")
        ml = m.get("label")
        if ml is not None and label_problem(str(ml)):
            mirror_problems.append(f"mirror[{i}] {label_problem(str(ml))}")
    c.check("delivery.mirrors_consistent", not mirror_problems,
            f"problems={mirror_problems}" if mirror_problems else f"mirrors={len(mirrors)}")
    c.facts["delivery_urls"] = urls


# ---------------------------------------------------------------------------
# owner report audit
# ---------------------------------------------------------------------------
def audit_report(c: Checker, path: Path) -> None:
    if not path.is_file():
        c.pending("report.exists", f"final report not found: {path}")
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    low = text.lower()
    c.facts["report"] = {"path": str(path), "bytes": len(text.encode("utf-8")),
                         "sha256": sha256_bytes(text.encode("utf-8"))}
    c.check("report_claims.pkg_sha", CANON_PKG_SHA in low,
            "owner p93 report must state canonical PKG sha256 c1d9a22a... in full")
    c.check("report_claims.elf_sha", CANON_ELF_SHA in low,
            "owner p93 report must state canonical ELF sha256 a1b86d9f... in full")
    c.check("report_claims.pkg_bytes",
            ("2,784,952,320" in text) or (str(CANON_PKG_BYTES) in text),
            "owner p93 report must state PKG size 2,784,952,320")
    c.check("report_claims.manifest_sha",
            "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f" in low
            or "370f53cf" in low,
            "owner p93 report must state uniform720 manifest 370f53cf")
    c.check("report_claims.tree_commit", CANON_TREE_COMMIT in low,
            "owner p93 report must state source tree commit 5ad3c14a...")
    c.check("report_claims.no_test_label_as_final",
            "test-incomplete-not-release-interim" not in low,
            "final report must not cite the interim TEST-INCOMPLETE package as final")
    bad = [p for p in ("14681c9e", "3riuyliJ", "bvweg0pt") if p in low]
    c.check("report_claims.no_bad_artifact", not bad,
            f"forbidden withdrawn artifact referenced as final: {bad}" if bad else "no withdrawn bad artifact")
    stale = [p for p in ("50899a05", "9fa31ab5") if p in low]
    if stale:
        c.warn("report_claims.stale_only_as_superseded",
               ("supersed" in low or "replac" in low),
               f"mentions old artifact {stale}; must be clearly marked superseded")
    c.check("report_claims.openh264_gap_documented",
            ("openh264" in low or "open h264" in low or "video decode" in low or "movie playback" in low)
            and ("pending" in low or "off" in low or "not functional" in low or "gap" in low),
            "known movie-decode (OPENH264=OFF) gap must be documented, not hidden")
    c.check("report_claims.console_pending_documented",
            "console" in low and ("pending" in low or "not tested" in low or "unverified" in low),
            "PS4 hardware/console test status must be explicit (PENDING/not tested)")
    c.check("report_claims.no_unchecked_boxes", "- [ ]" not in text,
            "report has no unchecked checkbox items")


# ---------------------------------------------------------------------------
# live GitHub release audit
# ---------------------------------------------------------------------------
def http_get_json(url: str, timeout: int = 25) -> tuple[int, Any, str]:
    req = urllib.request.Request(url, headers={
        "User-Agent": "dgps4-agent36-release-delivery-audit/1",
        "Accept": "application/vnd.github+json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", "replace")), ""
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:300]
        return exc.code, None, body
    except Exception as exc:  # noqa: BLE001
        return 0, None, str(exc)


def audit_github_release(c: Checker, repo: str, tag: str) -> None:
    url = f"https://api.github.com/repos/{repo}/releases/tags/{tag}"
    code, obj, err = http_get_json(url)
    facts = c.facts.setdefault("github_release", {})
    facts.update({"url": url, "http_status": code})
    if code == 0:
        c.pending("github.reachable", f"GitHub API unreachable: {err}")
        return
    if code == 404:
        c.pending("github.release_published", f"release tag {tag!r} not published (404)")
        return
    if code != 200 or not isinstance(obj, dict):
        c.pending("github.release_published", f"GET {url} -> HTTP {code} {err}")
        return
    facts["release"] = {
        "id": obj.get("id"), "tag_name": obj.get("tag_name"),
        "draft": obj.get("draft"), "prerelease": obj.get("prerelease"),
        "published_at": obj.get("published_at"), "target_commitish": obj.get("target_commitish"),
        "html_url": obj.get("html_url"),
        "assets": [{"name": a.get("name"), "size": a.get("size"), "digest": a.get("digest"),
                    "state": a.get("state")} for a in obj.get("assets", [])],
    }
    c.check("github.not_draft", obj.get("draft") is not True, f"draft={obj.get('draft')!r}")
    c.check("github.tag_matches", obj.get("tag_name") == tag, f"tag={obj.get('tag_name')!r}")
    body = obj.get("body") or ""
    low = body.lower()
    c.check("github.body_has_canonical_sha", CANON_PKG_SHA in low,
            "release body must cite canonical PKG sha256 c1d9a22a...")
    c.check("github.body_has_canonical_elf", CANON_ELF_SHA in low,
            "release body must cite canonical ELF a1b86d9f...")
    bad_body = [t for t in ("14681c9e", "3riuyliJ", "bvweg0pt", "6c411665", "izfkeh6a") if t in low]
    c.check("github.body_no_withdrawn_hashes", not bad_body,
            f"release body references withdrawn/interim artifacts: {bad_body}" if bad_body
            else "no withdrawn/interim artifacts in release body")
    lp = label_problem(body)
    # body may legitimately say "supersedes v2.0"; only flag TEST-INCOMPLETE/NOT-RELEASE/interim tokens
    hard_tokens = [t for t in ("test-incomplete", "not-release-interim", "test-only") if t in low]
    c.check("github.body_no_test_label", not hard_tokens,
            f"release body has TEST/interim labeling: {hard_tokens}" if hard_tokens else "no test labels")
    c.check("github.body_documents_gaps",
            ("openh264" in low or "open h264" in low or "video decode" in low or "movie" in low)
            and ("console" in low)
            and ("pending" in low or "not tested" in low or "unverified" in low),
            "release body must state the movie-decode gap and console PENDING status")
    assets = obj.get("assets") if isinstance(obj.get("assets"), list) else []
    names = [str(a.get("name", "")) for a in assets]
    parts = [n for n in names if ".part-" in n or re.search(r"part-[a-z]{2}$", n)]
    c.check("github.no_split_parts", not parts, f"split part assets present: {parts}" if parts else "no split parts")
    pkg_assets = [a for a in assets if str(a.get("name", "")).endswith(".pkg")]
    if pkg_assets:
        for a in pkg_assets:
            nm = str(a.get("name"))
            sz = a.get("size")
            dg = str(a.get("digest") or "").lower()
            c.check(f"github.pkg_asset.{nm}.bytes", sz == CANON_PKG_BYTES,
                    f"size={sz} expected {CANON_PKG_BYTES}")
            c.check(f"github.pkg_asset.{nm}.digest",
                    dg == "sha256:" + CANON_PKG_SHA,
                    f"digest={dg or 'absent'} expected sha256:{CANON_PKG_SHA}")
        c.check("github.pkg_asset_single", len(pkg_assets) == 1,
                f"full pkg asset count={len(pkg_assets)}")
    else:
        c.warn("github.pkg_asset_absent_ok",
               True,
               "no full .pkg release asset (hosted on large-file host; single-file delivery must be verified live)")
    # metadata assets, when present, must have canonical sizes
    size_pins = {"build-info.txt": CANON_BUILD_INFO_BYTES, "package-report.json": CANON_REPORT_BYTES,
                 "reproduce.sh": CANON_REPRODUCE_BYTES}
    for a in assets:
        nm = str(a.get("name", ""))
        if nm in size_pins:
            c.check(f"github.asset_size.{nm}", a.get("size") == size_pins[nm],
                    f"size={a.get('size')} expected {size_pins[nm]}")
    facts["asset_names"] = names


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def run(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    c = Checker()
    audit_metadata_dir(c, Path(args.metadata_dir), Path(args.pkg) if args.pkg else None,
                       Path(args.elf) if args.elf else None, Path(args.eboot) if args.eboot else None)

    delivery_required = args.mode in ("delivery", "final")
    if args.delivery_json:
        audit_delivery_json(c, Path(args.delivery_json))
    elif delivery_required:
        c.pending("delivery.json.provided", f"--mode {args.mode} requires --delivery-json")

    if args.report:
        audit_report(c, Path(args.report))
    elif args.mode == "final":
        c.pending("report.provided", "--mode final requires --report")

    if args.check_github_release:
        audit_github_release(c, args.repo, args.tag)
    elif args.mode == "final":
        c.pending("github.check_requested", "--mode final requires --check-github-release")

    counts = c.counts()
    if counts["FAIL"]:
        verdict, rc = "FAIL", 1
    elif counts["PENDING"]:
        verdict, rc = ("PENDING_FINAL" if args.mode == "final" else "PENDING"), 5
    else:
        verdict, rc = "PASS", 0
    result = {
        "tool": TOOL,
        "schema": SCHEMA,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": args.mode,
        "verdict": verdict,
        "exit_code": rc,
        "counts": counts,
        "checks": c.checks,
        "facts": c.facts,
    }
    return rc, result


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--metadata-dir", required=True,
                    help="release metadata dir (package-report.json, build-info.txt, reproduce.sh, SHA256SUMS.txt)")
    ap.add_argument("--pkg", default=None, help="optional local full .pkg for streaming sha256/bytes/magic")
    ap.add_argument("--elf", default=None, help="optional ELF path (default: <metadata-dir>/drunken_goddess.elf)")
    ap.add_argument("--eboot", default=None, help="optional eboot path (default: <metadata-dir>/drunken_goddess.eboot.bin)")
    ap.add_argument("--delivery-json", default=None, help="final_delivery.json (dgps4.p93.final-delivery/1)")
    ap.add_argument("--report", default=None, help="owner final report (repo/reports/tasks/p93.md)")
    ap.add_argument("--check-github-release", action="store_true",
                    help="query the public GitHub API for the v2.1 release")
    ap.add_argument("--repo", default=CANON_REPO)
    ap.add_argument("--tag", default=CANON_RELEASE_TAG)
    ap.add_argument("--mode", choices=("artifact", "delivery", "final"), default="artifact")
    ap.add_argument("--out-json", default=None)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    rc, result = run(args)
    print(f"{result['verdict']} rc={rc} mode={result['mode']} "
          f"PASS={result['counts']['PASS']} FAIL={result['counts']['FAIL']} "
          f"WARN={result['counts']['WARN']} PENDING={result['counts']['PENDING']}")
    for chk in result["checks"]:
        if chk["status"] != "PASS":
            print(f"  [{chk['status']}] {chk['id']}: {chk['detail']}")
    if args.out_json:
        out = Path(args.out_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n", encoding="utf-8")
        print(f"json={out}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
