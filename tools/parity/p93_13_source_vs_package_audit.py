#!/usr/bin/env python3
"""P93-13 source tree vs package content audit (fix12 helper agent-52).

Compares the released PS4 single-file package metadata (``ps4-fake-pkg-v2.1``)
against the canonical ``bundle-uniform720-v2`` metadata, the package source
commit tree and the current candidate tree, and (when an extracted
``/app0``/``uroot`` directory is supplied) performs a byte-level diff of the
extracted package payload.

What is verified (all stdlib-only, deterministic, host-path free output):

A. ``artifact_identity`` - the self-describing release artifacts
   (``reports/evidence/p93/final_delivery.json``,
   ``reports/evidence/p93/release_metadata/release-manifest.json``,
   ``package-report.json``, ``build-info.txt``) agree on package
   name/bytes/sha256, embedded ELF/EBOOT/OELF hashes, bundle manifest hash,
   prepared-movies manifest hash, staging counts and recorded validation claims.
B. ``bundle_metadata`` - the committed ``analysis/bundle_v2`` metadata blobs
   are byte-identical at the package source commit, the
   ``bundle-uniform720-v2`` reference tag and the ``ps4-fake-pkg-v2.1`` release
   tag; ``SHA256SUMS`` / ``sha256_index.json`` / ``bundle_lock.json`` /
   ``manifest.json`` / ``reference.json`` are mutually consistent (packs,
   loose videos, totals, entry counts, fragment pins); the package-report
   bundle block equals those blobs.
C. ``source_vs_bundle`` - every bundle entry whose payload is sourced from the
   repository (data/config, data/gameplay, data/story, data/localization,
   data/ui) is checked against the source tree at the package source commit and
   at the current candidate commit (size, sha256 for codec=none entries, and
   the fragment raw sha256 pins for compressed entries).  The ``bundle_lock``
   fragment records are checked against committed fragment blobs at both
   revisions.
D. ``package_content`` - the staged package file list is checked against the
   canonical bundle (manifest + packs + loose videos), against the canonical
   loose list (``movies/*.mp4`` extras) and against the repository tree: every
   staged repo-path extra is compared with its blob at the package source
   commit and at the current candidate tree; the documented regenerated
   prepared-movies manifest override is recorded separately; p16/p20 runtime
   outputs are classified current / stale / not-in-package as observations.
E. ``extracted_app0`` - byte-level diff of an extracted package root against
   the staged file manifest.  Without an extracted artifact this section is
   reported BLOCKED (never PASS) together with the package-report's own
   pkg_extract claim.

Exit codes: 0 = every executed check passed (blocked sections allowed unless
``--require-app0``); 2 = at least one executed check failed; 1 = usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93_13.source-vs-package-audit/1"
GENERATOR = "tools/parity/p93_13_source_vs_package_audit.py/1.1"

PACKAGE_REV_DEFAULT = "ps4-fake-pkg-v2.1"
BUNDLE_REV_DEFAULT = "bundle-uniform720-v2"
PACKAGE_REPORT_DIR = "reports/evidence/p93/release_metadata"
PACKAGE_REPORT_PATH = PACKAGE_REPORT_DIR + "/package-report.json"
RELEASE_MANIFEST_PATH = PACKAGE_REPORT_DIR + "/release-manifest.json"
BUILD_INFO_PATH = PACKAGE_REPORT_DIR + "/build-info.txt"
REPRODUCE_PATH = PACKAGE_REPORT_DIR + "/reproduce.sh"
FINAL_DELIVERY_PATH = "reports/evidence/p93/final_delivery.json"
BUNDLE_META_DIR = "analysis/bundle_v2"
BUNDLE_META_FILES = (
    "manifest.json",
    "SHA256SUMS",
    "bundle_lock.json",
    "sha256_index.json",
    "reference.json",
)
RELEASE_FILES = ("package-report.json", "build-info.txt", "reproduce.sh")

# Repository-sourced bundle entry path -> repo file (package source of truth).
STORY_MAP = {
    "data/story/scripts": "analysis/gameplay/story_bundle.json",
    "data/story/index": "analysis/gameplay/story_index.json",
}
SINGLETON_MAP = {
    "data/localization/strings": "data/localization/localization.json",
    "data/ui/layouts": "analysis/ui/runtime/ui_layouts_bundle.json",
}
FRAGMENT_FILES = {
    "gameplay": "analysis/gameplay/gameplay_fragment.json",
    "config": "analysis/config/config_fragment.json",
    "localization": "analysis/localization/localization_fragment.json",
    "ui": "analysis/ui/ui_fragment.json",
    "story": "analysis/gameplay/story_fragment.json",
}
P16_P20_PREFIXES = (
    "analysis/parity/p20",
    "analysis/parity/p16",
    "analysis/gameplay/r15_full_round_trace.txt",
    "analysis/gameplay/p16",
    "analysis/gameplay/p20",
)
PREPARED_MANIFEST_OVERRIDE_PATH = "analysis/video/prepared_movies_manifest.json"
PREPARED_MANIFEST_COPY_PATHS = (
    "movies/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    PREPARED_MANIFEST_OVERRIDE_PATH,
)
ALLOWED_EXTRACTED_EXTRA_PREFIXES = ("sce_sys/keystone", "sce_sys/about/right.sprx")
# Recorded p93 evidence committed at the release tag (summarized, never re-executed here).
LIVE_VERIFY_PATH = "reports/evidence/p93/live_release_verification_v21.json"
LOCAL_EXTRACT_VERIFY_PATH = "reports/evidence/p93/agent59/a59_local_extract_verify.json"
LIVE_VERIFY_FIELDS = (
    "verdict",
    "ok",
    "passed",
    "sha256",
    "bytes",
    "md5",
    "magic",
    "checks_total",
    "checks_passed",
    "checks_failed",
    "generated_utc",
)
LOCAL_EXTRACT_FIELDS = (
    "all_ok",
    "file_count",
    "total_bytes",
    "expected_count",
    "missing",
    "mismatch",
    "extra",
    "shader_count",
    "boot_pins",
    "eboot_bytes",
    "eboot_sha256",
    "movies_mp4",
    "assets_video_mp4",
    "app_files_present",
    "unexpected_extra",
)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def blob_sha1_of(data: bytes) -> str:
    """git blob object id for in-memory repositories used by unit tests."""
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


class GitRepo:
    """Minimal git object reader (no working-tree dependency)."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self._ls_cache: dict[str, dict[str, str]] = {}

    def _git(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-C", str(self.root), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

    def resolve(self, rev: str) -> str | None:
        r = self._git("rev-parse", "--verify", f"{rev}^{{commit}}")
        if r.returncode != 0:
            return None
        return r.stdout.decode("ascii", "replace").strip()

    def blob(self, rev: str, path: str) -> bytes | None:
        r = self._git("show", f"{rev}:{path}")
        if r.returncode != 0:
            return None
        return r.stdout

    def blob_sha(self, rev: str, path: str) -> str | None:
        r = self._git("rev-parse", "--verify", f"{rev}:{path}")
        if r.returncode != 0:
            return None
        return r.stdout.decode("ascii", "replace").strip()

    def files(self, rev: str) -> dict[str, str]:
        """Return {path: blob_sha} for every blob in the commit tree."""
        key = self.resolve(rev) or rev
        if key in self._ls_cache:
            return self._ls_cache[key]
        r = self._git("ls-tree", "-r", rev)
        out: dict[str, str] = {}
        if r.returncode == 0:
            for line in r.stdout.decode("utf-8", "replace").splitlines():
                if "\t" not in line:
                    continue
                meta, path = line.split("\t", 1)
                parts = meta.split()
                if len(parts) >= 3 and parts[1] == "blob":
                    out[path] = parts[2]
        self._ls_cache[key] = out
        return out


class MemoryRepo:
    """In-memory repo fixture implementing the GitRepo interface for tests."""

    def __init__(self, revs: dict[str, dict[str, bytes]]):
        self.revs = {rev: dict(files) for rev, files in revs.items()}

    def resolve(self, rev: str) -> str | None:
        return rev if rev in self.revs else None

    def blob(self, rev: str, path: str) -> bytes | None:
        return self.revs.get(rev, {}).get(path)

    def blob_sha(self, rev: str, path: str) -> str | None:
        data = self.blob(rev, path)
        return None if data is None else blob_sha1_of(data)

    def files(self, rev: str) -> dict[str, str]:
        return {p: blob_sha1_of(b) for p, b in self.revs.get(rev, {}).items()}


def check(cid: str, ok: bool, detail: str, **extra: Any) -> dict[str, Any]:
    item: dict[str, Any] = {"id": cid, "status": "PASS" if ok else "FAIL", "detail": detail}
    item.update(extra)
    return item


def summarize(checks: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "pass": sum(1 for c in checks if c["status"] == "PASS"),
        "fail": sum(1 for c in checks if c["status"] == "FAIL"),
    }


def _parse_build_info(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _parse_sha256sums(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^([0-9a-f]{64})\s+\*?(.+)$", line)
        if m:
            out[m.group(2).strip()] = m.group(1)
    return out


def _repo_source_for_entry(path: str) -> str | None:
    if path in STORY_MAP:
        return STORY_MAP[path]
    if path in SINGLETON_MAP:
        return SINGLETON_MAP[path]
    if path.startswith("data/config/"):
        return path + ".json"
    if path.startswith("gameplay/"):
        return "data/" + path + ".json"
    return None


def _fragment_pins(repo: Any, rev: str) -> dict[str, dict[str, Any]]:
    """Raw sha256/size pins for repo-sourced payloads from fragment metadata."""
    pins: dict[str, dict[str, Any]] = {}
    for _key, path in FRAGMENT_FILES.items():
        data = repo.blob(rev, path)
        if data is None:
            continue
        try:
            frag = json.loads(data.decode("utf-8"))
        except ValueError:
            continue
        for e in frag.get("entries", []):
            target = e.get("path")
            if not target or "sha256" not in e:
                continue
            pins.setdefault(target, {"sha256": e["sha256"], "raw_size": e.get("raw_size")})
    return pins


def _extra_index(extras: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {a.get("path", ""): a for a in extras}


def audit_artifact_identity(
    package_report: dict[str, Any],
    final_delivery: dict[str, Any],
    build_info: dict[str, str],
    release_manifest: dict[str, Any] | None,
    committed_release_files: dict[str, tuple[int, str]],
    *,
    package_report_sha256: str | None,
    reference_blob: bytes | None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    pkg = package_report.get("package", {})
    app = package_report.get("app", {})
    bundle = package_report.get("bundle", {})
    staging = package_report.get("staging", {})
    files = staging.get("files", [])
    assets = staging.get("assets", [])
    extras = staging.get("extras", [])
    staged_by_path = {f.get("path"): f for f in files}

    rm_pkg = (release_manifest or {}).get("package") or {}
    checks.append(
        check(
            "package.name_bytes_sha256",
            final_delivery.get("name") == pkg.get("name")
            and final_delivery.get("bytes") == pkg.get("bytes")
            and final_delivery.get("sha256") == pkg.get("sha256")
            and pkg.get("name") == rm_pkg.get("name")
            and pkg.get("bytes") == rm_pkg.get("bytes")
            and pkg.get("sha256") == rm_pkg.get("sha256")
            and final_delivery.get("magic") == pkg.get("magic") == rm_pkg.get("magic"),
            "final_delivery, package-report.package and release-manifest package identity agree",
            expected=pkg.get("sha256"),
            actual=final_delivery.get("sha256"),
        )
    )
    checks.append(
        check(
            "build_info.pkg_matches_report",
            build_info.get("pkg_name") == pkg.get("name")
            and build_info.get("pkg_bytes") == str(pkg.get("bytes"))
            and build_info.get("pkg_sha256") == pkg.get("sha256"),
            "build-info.txt pkg fields equal package-report package block",
        )
    )
    checks.append(
        check(
            "openorbis_sha",
            bool(final_delivery.get("openorbis_sha256"))
            and final_delivery.get("openorbis_sha256") == build_info.get("openorbis_sha256"),
            "final_delivery openorbis sha equals build-info openorbis sha",
            expected=build_info.get("openorbis_sha256"),
            actual=final_delivery.get("openorbis_sha256"),
        )
    )
    elf = app.get("elf") or {}
    eboot = app.get("eboot") or {}
    checks.append(
        check(
            "embedded_elf",
            final_delivery.get("embedded_elf_sha256") == elf.get("sha256")
            and final_delivery.get("embedded_elf_bytes") == elf.get("bytes")
            and build_info.get("elf_sha256") == elf.get("sha256")
            and build_info.get("elf_bytes") == str(elf.get("bytes")),
            "final_delivery + build-info ELF hash/size equal package-report app.elf",
            expected=elf.get("sha256"),
            actual=final_delivery.get("embedded_elf_sha256"),
        )
    )
    eboot_staged = staged_by_path.get("eboot.bin") or {}
    checks.append(
        check(
            "embedded_eboot",
            final_delivery.get("embedded_eboot_sha256") == eboot.get("sha256")
            and build_info.get("eboot_sha256") == eboot.get("sha256")
            and eboot_staged.get("sha256") == eboot.get("sha256")
            and eboot_staged.get("bytes") == eboot.get("bytes")
            and build_info.get("eboot_bytes") == str(eboot.get("bytes")),
            "final_delivery + build-info + staged eboot.bin match package-report app.eboot "
            "(final_delivery carries no eboot bytes field)",
            expected=eboot.get("sha256"),
            actual=final_delivery.get("embedded_eboot_sha256"),
        )
    )
    checks.append(
        check(
            "embedded_oelf",
            bool(build_info.get("oelf_sha256"))
            and final_delivery.get("embedded_oelf_sha256") == build_info.get("oelf_sha256")
            and str(app.get("oelf")) == "None",
            "final_delivery oelf sha equals build-info oelf sha (package-report app.oelf is null; "
            "oelf bytes recorded only in build-info)",
            expected=build_info.get("oelf_sha256"),
            actual=final_delivery.get("embedded_oelf_sha256"),
            build_info_oelf_bytes=build_info.get("oelf_bytes"),
        )
    )
    icon = staged_by_path.get("sce_sys/icon0.png") or {}
    sfo = staged_by_path.get("sce_sys/param.sfo") or {}
    pkg_sfo = pkg.get("sfo") or {}
    checks.append(
        check(
            "staging.icon_and_sfo",
            bool(icon.get("sha256"))
            and icon.get("bytes", 0) > 0
            and sfo.get("sha256") == pkg_sfo.get("sha256")
            and bool(pkg_sfo.get("fields", {}).get("CONTENT_ID")),
            "staged icon0.png and param.sfo match package-report sfo pins",
            expected=pkg_sfo.get("sha256"),
            actual=sfo.get("sha256"),
        )
    )
    toolchain = sorted(
        f.get("path", "") for f in files if f.get("kind") == "toolchain-sample"
    )
    checks.append(
        check(
            "staging.toolchain_samples",
            toolchain == ["sce_module/libSceFios2.prx", "sce_module/libc.prx", "sce_sys/about/right.sprx"],
            "three OpenOrbis toolchain sample modules staged (libc, libSceFios2, about/right.sprx)",
            actual=toolchain,
        )
    )
    rm_files = {f.get("name"): f for f in (release_manifest or {}).get("files", [])}
    rm_bad = []
    for name in RELEASE_FILES:
        entry = rm_files.get(name)
        actual = committed_release_files.get(name)
        if entry is None or actual is None:
            rm_bad.append({"name": name, "expected": entry, "actual": actual})
        elif entry.get("bytes") != actual[0] or entry.get("sha256") != actual[1]:
            rm_bad.append({"name": name, "expected": (entry.get("bytes"), entry.get("sha256")), "actual": actual})
    checks.append(
        check(
            "release_manifest.files",
            not rm_bad and sorted(rm_files) == sorted(RELEASE_FILES),
            "release-manifest.json files (package-report.json, build-info.txt, reproduce.sh) match committed blobs",
            actual=rm_bad[:5],
        )
    )
    checks.append(
        check(
            "release_manifest.schema",
            (release_manifest or {}).get("schema") == "dg.ps4-release-single/1"
            and (release_manifest or {}).get("package", {}).get("name") == pkg.get("name"),
            "release-manifest schema is dg.ps4-release-single/1 and names the package",
        )
    )

    manifest_info = bundle.get("manifest") or {}
    ref_files: dict[str, Any] = {}
    ref_blob_sha = None
    if reference_blob is not None:
        ref_blob_sha = sha256_hex(reference_blob)
        try:
            ref_files = json.loads(reference_blob.decode("utf-8")).get("files", {})
        except ValueError:
            ref_files = {}
    checks.append(
        check(
            "bundle_manifest_hash_chain",
            final_delivery.get("bundle_manifest_sha256") == manifest_info.get("sha256")
            and manifest_info.get("sha256") == (ref_files.get("manifest.json") or {}).get("sha256")
            and manifest_info.get("bytes") == (ref_files.get("manifest.json") or {}).get("bytes"),
            "final_delivery bundle manifest sha == package-report manifest == bundle reference manifest pin",
            expected=(ref_files.get("manifest.json") or {}).get("sha256"),
            actual=final_delivery.get("bundle_manifest_sha256"),
        )
    )
    checks.append(
        check(
            "bundle_reference_file_sha",
            final_delivery.get("bundle_reference_file_sha256") == ref_blob_sha
            and final_delivery.get("bundle_reference_label") == (bundle.get("reference") or {}).get("reference_label"),
            "final_delivery bundle reference file sha/label equal committed reference.json",
            expected=ref_blob_sha,
            actual=final_delivery.get("bundle_reference_file_sha256"),
        )
    )
    extras_by_path = _extra_index(extras)
    prep_sha = final_delivery.get("prepared_movies_manifest_sha256")
    prep_entries = [extras_by_path.get(p) for p in PREPARED_MANIFEST_COPY_PATHS]
    prep_ok = (
        bool(prep_sha)
        and build_info.get("prepared_movies_manifest_sha256") == prep_sha
        and all(e is not None and e.get("sha256") == prep_sha for e in prep_entries)
        and len({e.get("bytes") for e in prep_entries if e is not None}) == 1
    )
    checks.append(
        check(
            "prepared_movies_manifest",
            prep_ok,
            "prepared_movies_manifest sha equals final_delivery + build-info + all 3 staged copies",
            expected=prep_sha,
            copies={p: (e.get("bytes"), e.get("sha256")) if e else None for p, e in zip(PREPARED_MANIFEST_COPY_PATHS, prep_entries)},
        )
    )
    checks.append(
        check(
            "extra_asset_counts",
            final_delivery.get("extra_asset_file_count")
            == package_report.get("extra_asset_file_count")
            == staging.get("extra_asset_file_count")
            == len(extras),
            "extra asset count identical across delivery/package/staging list",
            expected=len(extras),
            actual=final_delivery.get("extra_asset_file_count"),
        )
    )
    staging_aux = [f for f in files if f.get("kind") in ("app", "icon", "toolchain-sample", "generated-sfo")]
    checks.append(
        check(
            "staging_counts",
            staging.get("asset_file_count") == len(assets)
            and staging.get("file_count") == len(files)
            and len(assets) + len(extras) + len(staging_aux) == len(files),
            "staging counts: bundle assets + extras + app/icon/toolchain/sfo files equal file_count",
            expected={"assets": len(assets), "extras": len(extras), "aux": len(staging_aux), "files": len(files)},
            actual={
                "assets": staging.get("asset_file_count"),
                "extras": staging.get("extra_asset_file_count"),
                "files": staging.get("file_count"),
            },
        )
    )
    checks.append(
        check(
            "package_report_file_sha",
            final_delivery.get("package_report_sha256") == package_report_sha256,
            "final_delivery package_report_sha256 equals committed package-report blob sha",
            expected=final_delivery.get("package_report_sha256"),
            actual=package_report_sha256,
        )
    )
    validation = package_report.get("validation", {})
    pkg_extract = validation.get("pkg_extract") or {}
    claims = {
        "pkg_validate_ok_checks": (validation.get("pkg_validate") or {}).get("ok_checks"),
        "pkg_validate_fail_checks": (validation.get("pkg_validate") or {}).get("fail_checks"),
        "pkg_validate_exit_code": (validation.get("pkg_validate") or {}).get("exit_code"),
        "pkg_listentries_entries": (validation.get("pkg_listentries") or {}).get("entries"),
        "pkg_extract_checked_files": pkg_extract.get("checked_files"),
        "pkg_extract_matched_files": pkg_extract.get("matched_files"),
        "pkg_extract_mismatches": len(pkg_extract.get("mismatches") or []),
        "bundle_manifest_verifier_exit": (validation.get("bundle_manifest") or {}).get("exit_code"),
        "reference_verified": validation.get("reference_verified"),
        "gp4_sha256": (pkg.get("gp4") or {}).get("sha256"),
    }
    checks.append(
        check(
            "recorded_validation_claims_clean",
            claims["pkg_validate_fail_checks"] == 0
            and claims["pkg_validate_exit_code"] == 0
            and claims["pkg_listentries_entries"] == 14
            and claims["pkg_extract_checked_files"] == claims["pkg_extract_matched_files"]
            and claims["pkg_extract_mismatches"] == 0
            and claims["bundle_manifest_verifier_exit"] == 0
            and claims["reference_verified"] is True,
            "package-report recorded validation claims are clean (pkg_validate 0 fail, pkg_extract all matched, "
            "listentries 14, manifest verifier exit 0, reference verified)",
            details=claims,
        )
    )
    return checks, claims


def audit_bundle_metadata(
    repo: Any,
    bundle_rev: str,
    package_rev: str,
    source_commit: str,
    package_report: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    ctx: dict[str, Any] = {"blob_sha256": {}, "manifest": None, "lock": None, "reference": None}
    revs = {"bundle_rev": bundle_rev, "package_rev": package_rev, "source_commit": source_commit}
    blobs: dict[str, bytes] = {}
    for fname in BUNDLE_META_FILES:
        per_rev: dict[str, bytes | None] = {}
        for label, rev in revs.items():
            per_rev[label] = repo.blob(rev, f"{BUNDLE_META_DIR}/{fname}")
        present = [revs[k] for k, v in per_rev.items() if v is not None]
        ctx["blob_sha256"][fname] = {k: (sha256_hex(v) if v is not None else None) for k, v in per_rev.items()}
        checks.append(
            check(
                f"bundle_meta.{fname}.present",
                all(v is not None for v in per_rev.values()),
                f"{BUNDLE_META_DIR}/{fname} present at all three revisions",
                present_at=present,
            )
        )
        if not all(v is not None for v in per_rev.values()):
            continue
        values = [v for v in per_rev.values() if v is not None]
        canonical = per_rev["bundle_rev"]
        assert canonical is not None
        checks.append(
            check(
                f"bundle_meta.{fname}.identical",
                len({sha256_hex(v) for v in values}) == 1,
                f"{fname} byte-identical at bundle tag, package tag and source commit",
                sha256=sha256_hex(canonical),
            )
        )
        blobs[fname] = canonical
    sha_of = {name: sha256_hex(data) for name, data in blobs.items()}
    ctx["sha_of"] = sha_of
    if "manifest.json" not in blobs:
        return checks, ctx

    manifest = json.loads(blobs["manifest.json"].decode("utf-8"))
    reference = json.loads(blobs["reference.json"].decode("utf-8"))
    lock = json.loads(blobs["bundle_lock.json"].decode("utf-8"))
    index = json.loads(blobs["sha256_index.json"].decode("utf-8"))
    sums = _parse_sha256sums(blobs["SHA256SUMS"].decode("utf-8"))
    ctx["manifest"] = manifest
    ctx["lock"] = lock
    ctx["reference"] = reference

    entries = manifest.get("entries", [])
    packs = manifest.get("packs", [])
    loose = [e for e in entries if e.get("storage") != "pack"]
    packed = [e for e in entries if e.get("storage") == "pack"]
    pack_bytes = sum(int(p.get("bytes", 0)) for p in packs)
    loose_bytes = sum(int(e.get("size", 0)) for e in loose)
    reference_counts = reference.get("counts", {})
    reference_totals = reference.get("totals", {})
    lock_totals = lock.get("totals", {})

    checks.append(
        check(
            "manifest.counts",
            len(entries) == reference_counts.get("entries")
            and len(loose) == reference_counts.get("loose_entries")
            and len(packs) == reference_counts.get("packs"),
            "manifest entry/loose/pack counts equal reference counts",
            expected=reference_counts,
            actual={"entries": len(entries), "loose_entries": len(loose), "packs": len(packs)},
        )
    )
    checks.append(
        check(
            "manifest.totals",
            pack_bytes == reference_totals.get("pack_bytes")
            and loose_bytes == reference_totals.get("loose_bytes")
            and pack_bytes + loose_bytes == reference_totals.get("total_bytes")
            and lock_totals.get("pack_bytes") == pack_bytes
            and lock_totals.get("loose_bytes") == loose_bytes
            and lock_totals.get("total_bytes") == pack_bytes + loose_bytes
            and lock_totals.get("entries_total") == len(entries)
            and lock_totals.get("entries_packed") == len(packed)
            and lock_totals.get("entries_loose") == len(loose),
            "pack/loose/total bytes and entry counts consistent across manifest, lock and reference",
            expected=reference_totals,
            actual={"pack_bytes": pack_bytes, "loose_bytes": loose_bytes, "total_bytes": pack_bytes + loose_bytes},
        )
    )
    pack_ids = {x["id"] for x in packs}
    checks.append(
        check(
            "manifest.pack_entries_consistent",
            all(
                sum(1 for e in entries if e.get("pack") == p["id"]) >= 1 for p in packs
            )
            and all(e.get("pack") in pack_ids for e in entries if e.get("storage") == "pack")
            and all(e.get("pack") is None for e in loose),
            "every packed entry references a declared pack, every pack is populated, loose entries carry no pack",
        )
    )
    bad_entries = []
    for e in entries:
        sha = e.get("sha256", "")
        if not e.get("path") or not isinstance(e.get("raw_size"), int) or not re.fullmatch(r"[0-9a-f]{64}", str(sha)):
            bad_entries.append(e.get("path"))
        if e.get("storage") == "pack" and (not isinstance(e.get("size"), int) or e.get("codec") not in ("none", "zlib")):
            bad_entries.append(e.get("path"))
    checks.append(
        check(
            "manifest.entries_well_formed",
            not bad_entries and len(entries) > 0,
            "every manifest entry has path, raw_size, 64-hex sha256 and valid storage/codec fields",
            bad=bad_entries[:10],
        )
    )
    checks.append(
        check(
            "lock.matches_manifest",
            lock.get("build_id") == manifest.get("build_id") == reference.get("build_id")
            and (lock.get("manifest") or {}).get("sha256") == sha256_hex(blobs["manifest.json"])
            and (lock.get("manifest") or {}).get("bytes") == len(blobs["manifest.json"])
            and (lock.get("sha256_index") or {}).get("sha256") == sha256_hex(blobs["sha256_index.json"])
            and (lock.get("sha256sums") or {}).get("sha256") == sha256_hex(blobs["SHA256SUMS"])
            and [(p.get("id"), p.get("bytes"), p.get("sha256")) for p in lock.get("packs", [])]
            == [(p.get("id"), p.get("bytes"), p.get("sha256")) for p in packs]
            and sorted((x.get("path"), x.get("bytes"), x.get("sha256")) for x in lock.get("loose", []))
            == sorted((e.get("path"), e.get("size"), e.get("sha256")) for e in loose),
            "bundle_lock build id, aux hashes, packs and loose list equal manifest/reference",
        )
    )
    frag_records = lock.get("fragments", [])
    frag_matched = []
    frag_mismatch = []
    frag_missing = []
    for rec in frag_records:
        fpath = rec.get("fragment", "")
        data = repo.blob(bundle_rev, fpath)
        if data is None:
            frag_missing.append(fpath)
            continue
        sha = sha256_hex(data)
        if sha == rec.get("sha256") and len(data) == rec.get("bytes"):
            frag_matched.append(fpath)
        else:
            frag_mismatch.append(
                {
                    "fragment": fpath,
                    "id": rec.get("id"),
                    "lock_bytes": rec.get("bytes"),
                    "lock_sha256": rec.get("sha256"),
                    "committed_bytes": len(data),
                    "committed_sha256": sha,
                }
            )
    ctx["lock_fragments"] = {
        "total": len(frag_records),
        "matched": len(frag_matched),
        "missing": frag_missing,
        "mismatches": frag_mismatch,
    }
    checks.append(
        check(
            "lock.fragment_records_match_tree",
            bool(frag_records) and not frag_missing and not frag_mismatch,
            f"bundle_lock fragment records match committed fragment blobs at {bundle_rev}",
            total=len(frag_records),
            matched=len(frag_matched),
            missing=frag_missing,
            mismatches=frag_mismatch,
        )
    )
    checks.append(
        check(
            "reference.files_pins",
            all(
                (reference.get("files", {}).get(name) or {}).get("sha256") == sha_of[name]
                and (reference.get("files", {}).get(name) or {}).get("bytes")
                == len(blobs[name])
                for name in ("manifest.json", "SHA256SUMS", "bundle_lock.json", "sha256_index.json")
            ),
            "reference.json files pins equal committed metadata blob bytes/sha256",
        )
    )
    expected_sums: dict[str, str] = {"manifest.json": sha256_hex(blobs["manifest.json"])}
    for p in packs:
        expected_sums[p["path"]] = p["sha256"]
    for e in loose:
        expected_sums[e["path"]] = e["sha256"]
    checks.append(
        check(
            "sha256sums.contents",
            sums == expected_sums,
            "SHA256SUMS lists manifest + packs + loose videos with canonical hashes",
            expected=len(expected_sums),
            actual=len(sums),
        )
    )
    idx_files = {f["path"]: (f["bytes"], f["sha256"]) for f in index.get("files", [])}
    expected_idx: dict[str, tuple[int, str]] = {
        "manifest.json": (len(blobs["manifest.json"]), sha256_hex(blobs["manifest.json"]))
    }
    for p in packs:
        expected_idx[p["path"]] = (p["bytes"], p["sha256"])
    for e in loose:
        expected_idx[e["path"]] = (e["size"], e["sha256"])
    checks.append(
        check(
            "sha256_index.contents",
            idx_files == expected_idx,
            "sha256_index.json lists manifest + packs + loose videos with canonical bytes/sha256",
            expected=len(expected_idx),
            actual=len(idx_files),
        )
    )

    # package-report bundle block must equal the committed canonical metadata.
    pr_bundle = package_report.get("bundle") or {}
    pr_counts = pr_bundle.get("counts") or {}
    checks.append(
        check(
            "package_report.bundle_counts",
            pr_counts.get("entries") == len(entries)
            and pr_counts.get("loose_entries") == len(loose)
            and pr_counts.get("packs") == len(packs)
            and pr_counts.get("packed_entries") == len(packed),
            "package-report bundle.counts equal manifest entry/loose/pack counts",
            expected={"entries": len(entries), "loose_entries": len(loose), "packs": len(packs), "packed_entries": len(packed)},
            actual=pr_counts,
        )
    )
    pr_aux = pr_bundle.get("aux") or {}
    aux_ok = all(
        (pr_aux.get(name) or {}).get("sha256") == sha_of[name]
        and (pr_aux.get(name) or {}).get("bytes") == len(blobs[name])
        for name in ("SHA256SUMS", "bundle_lock.json", "sha256_index.json")
    )
    pr_ref = pr_bundle.get("reference") or {}
    pr_manifest = pr_bundle.get("manifest") or {}
    checks.append(
        check(
            "package_report.bundle_aux",
            aux_ok
            and (pr_bundle.get("lock") or {}).get("sha256") == sha_of["bundle_lock.json"]
            and (pr_bundle.get("lock") or {}).get("build_id") == lock.get("build_id")
            and (pr_bundle.get("lock") or {}).get("complete") is True
            and (pr_bundle.get("lock") or {}).get("fragment_count") == len(frag_records)
            and pr_manifest.get("sha256") == sha_of["manifest.json"]
            and pr_manifest.get("bytes") == len(blobs["manifest.json"])
            and pr_manifest.get("schema") == manifest.get("schema")
            and (pr_ref.get("expected_hashes") or {}).get("bundle_lock.json") == sha_of["bundle_lock.json"]
            and (pr_ref.get("expected_hashes") or {}).get("manifest.json") == sha_of["manifest.json"]
            and pr_ref.get("reference_label") == reference.get("label")
            and (pr_ref.get("reference_meta") or {}).get("reference_file_sha256") == sha_of["reference.json"]
            and pr_ref.get("reference_verified") is True,
            "package-report bundle aux/lock/manifest/reference equal committed bundle_v2 metadata",
        )
    )
    pr_packs = [(p.get("id"), p.get("path"), p.get("bytes"), p.get("sha256")) for p in pr_bundle.get("packs", [])]
    manifest_packs = [(p.get("id"), p.get("path"), p.get("bytes"), p.get("sha256")) for p in packs]
    pr_loose = sorted((x.get("path"), x.get("bytes"), x.get("sha256")) for x in pr_bundle.get("loose", []))
    manifest_loose = sorted((e.get("path"), e.get("size"), e.get("sha256")) for e in loose)
    checks.append(
        check(
            "package_report.bundle_packs_loose",
            pr_packs == manifest_packs and pr_loose == manifest_loose,
            "package-report bundle packs/loose list equal committed manifest",
            packs=len(pr_packs),
            loose=len(pr_loose),
        )
    )
    return checks, ctx


def audit_source_vs_bundle(
    repo: Any,
    manifest: dict[str, Any] | None,
    lock: dict[str, Any] | None,
    source_commit: str,
    candidate_rev: str,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "entries_mapped": 0,
        "source_commit": {},
        "candidate": {},
        "drift": [],
        "samples": [],
        "fragment_pins": {},
    }
    if manifest is None:
        result["status"] = "BLOCKED"
        result["detail"] = "bundle manifest unavailable"
        return result
    pins_src = _fragment_pins(repo, source_commit)
    pins_cand = _fragment_pins(repo, candidate_rev)
    mapped = []
    for e in manifest.get("entries", []):
        src_path = _repo_source_for_entry(e.get("path", ""))
        if src_path is not None:
            mapped.append((e, src_path))
    result["entries_mapped"] = len(mapped)
    cand_files = repo.files(candidate_rev)
    src_files = repo.files(source_commit)

    def evaluate(rev: str, tree: dict[str, str], pins: dict[str, dict[str, Any]]) -> dict[str, Any]:
        stats: dict[str, Any] = {
            "checked": 0,
            "missing": [],
            "size_mismatch": [],
            "sha_mismatch": [],
            "pin_mismatch": [],
            "pin_checked": 0,
            "pin_missing": [],
        }
        for e, src_path in mapped:
            stats["checked"] += 1
            if src_path not in tree:
                stats["missing"].append({"bundle_path": e["path"], "source": src_path})
                continue
            data = repo.blob(rev, src_path)
            if data is None:
                stats["missing"].append({"bundle_path": e["path"], "source": src_path})
                continue
            if len(data) != e.get("raw_size"):
                stats["size_mismatch"].append(
                    {"bundle_path": e["path"], "source": src_path, "source_bytes": len(data), "raw_size": e.get("raw_size")}
                )
            if e.get("codec") == "none" and sha256_hex(data) != e.get("sha256"):
                stats["sha_mismatch"].append(
                    {
                        "bundle_path": e["path"],
                        "source": src_path,
                        "source_sha256": sha256_hex(data),
                        "manifest_sha256": e.get("sha256"),
                    }
                )
            pin = pins.get(e["path"])
            if pin is None:
                stats["pin_missing"].append(e["path"])
                continue
            stats["pin_checked"] += 1
            if pin["sha256"] != sha256_hex(data) or (
                pin.get("raw_size") is not None and pin["raw_size"] != len(data)
            ):
                stats["pin_mismatch"].append(
                    {
                        "bundle_path": e["path"],
                        "source": src_path,
                        "source_sha256": sha256_hex(data),
                        "pin_sha256": pin["sha256"],
                    }
                )
        return stats

    src_stats = evaluate(source_commit, src_files, pins_src)
    cand_stats = evaluate(candidate_rev, cand_files, pins_cand)
    result["source_commit"] = src_stats
    result["candidate"] = cand_stats
    for e, src_path in mapped:
        a = src_files.get(src_path)
        b = cand_files.get(src_path)
        if a != b:
            result["drift"].append(
                {"bundle_path": e["path"], "source": src_path, "source_commit_sha": a, "candidate_sha": b}
            )
    for e, src_path in mapped[:3]:
        result["samples"].append(
            {"bundle_path": e["path"], "source": src_path, "codec": e.get("codec"), "raw_size": e.get("raw_size")}
        )

    # bundle_lock fragment pins at both revisions (x05 gameplay_fragment etc.).
    frag_pins: dict[str, Any] = {}
    for rec in (lock or {}).get("fragments", []):
        fpath = rec.get("fragment", "")
        per: dict[str, str] = {}
        for label, rev in (("source_commit", source_commit), ("candidate", candidate_rev)):
            data = repo.blob(rev, fpath)
            if data is None:
                per[label] = "missing"
            elif sha256_hex(data) == rec.get("sha256") and len(data) == rec.get("bytes"):
                per[label] = "match"
            else:
                per[label] = "diff"
        frag_pins[fpath] = per
    result["fragment_pins"] = frag_pins

    src_ok = not (
        src_stats["missing"] or src_stats["size_mismatch"] or src_stats["sha_mismatch"] or src_stats["pin_mismatch"]
    )
    cand_ok = not (
        cand_stats["missing"] or cand_stats["size_mismatch"] or cand_stats["sha_mismatch"] or cand_stats["pin_mismatch"]
    )
    frag_cand_ok = all(v.get("candidate") == "match" for v in frag_pins.values()) if frag_pins else True
    frag_src_ok = all(v.get("source_commit") == "match" for v in frag_pins.values()) if frag_pins else True
    if mapped and src_ok:
        result["status"] = "PASS"
        result["detail"] = (
            f"{len(mapped)} repo-sourced bundle entries match source tree at package source commit "
            f"(sizes, codec=none sha256, {src_stats['pin_checked']} fragment sha pins)"
        )
    elif not mapped:
        result["status"] = "BLOCKED"
        result["detail"] = "no bundle entries mapped to repository sources"
    else:
        result["status"] = "FAIL"
        result["detail"] = "bundle entries diverge from package source tree"
    result["fragment_pins_source_ok"] = frag_src_ok
    result["candidate_status"] = "PASS" if (cand_ok and frag_cand_ok) else "CHANGED"
    problems = (
        len(cand_stats["missing"])
        + len(cand_stats["size_mismatch"])
        + len(cand_stats["sha_mismatch"])
        + len(cand_stats["pin_mismatch"])
    )
    frag_diff = sum(1 for v in frag_pins.values() if v.get("candidate") != "match")
    result["candidate_detail"] = (
        f"{len(mapped)} repo-sourced bundle entries match candidate tree; {frag_diff} fragment records still match"
        if result["candidate_status"] == "PASS"
        else f"candidate tree drift: {problems} entry checks, {len(result['drift'])} repo source files, "
        f"{frag_diff} lock fragment records differ"
    )
    return result


def audit_package_content(
    package_report: dict[str, Any],
    final_delivery: dict[str, Any],
    repo: Any,
    manifest: dict[str, Any] | None,
    source_commit: str,
    candidate_rev: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    ctx: dict[str, Any] = {"external": []}
    staging = package_report.get("staging", {})
    files = staging.get("files", [])
    assets = staging.get("assets", [])
    extras = staging.get("extras", [])
    by_path = {f["path"]: f for f in files}
    ctx["staged_files"] = len(files)
    ctx["staged_assets"] = len(assets)
    ctx["staged_extras"] = len(extras)

    packs = manifest.get("packs", []) if manifest else []
    entries = manifest.get("entries", []) if manifest else []
    loose = [e for e in entries if e.get("storage") != "pack"] if manifest else []

    # --- bundle part of staging.files: manifest + packs + loose videos ---
    bundle_expected: dict[str, tuple[int, str]] = {}
    if manifest:
        man_info = (package_report.get("bundle") or {}).get("manifest") or {}
        bundle_expected["assets/manifest.json"] = (man_info.get("bytes"), man_info.get("sha256"))
        for p in packs:
            bundle_expected[f"assets/{p['path']}"] = (p["bytes"], p["sha256"])
        for e in loose:
            bundle_expected[f"assets/{e['path']}"] = (e["size"], e["sha256"])
    bundle_missing = []
    bundle_mismatch = []
    for path, (nbytes, sha) in sorted(bundle_expected.items()):
        got = by_path.get(path)
        if got is None:
            bundle_missing.append(path)
        elif got.get("bytes") != nbytes or got.get("sha256") != sha:
            bundle_mismatch.append(
                {
                    "path": path,
                    "expected_bytes": nbytes,
                    "actual_bytes": got.get("bytes"),
                    "expected_sha256": sha,
                    "actual_sha256": got.get("sha256"),
                }
            )
    bundle_staged = [f for f in files if f.get("kind") in ("manifest", "pack", "loose")]
    checks.append(
        check(
            "package.bundle_files",
            bool(bundle_expected)
            and not bundle_missing
            and not bundle_mismatch
            and len(bundle_staged) == len(bundle_expected) == 1 + len(packs) + len(loose),
            "staged manifest + packs + loose videos equal canonical bundle hashes/bytes",
            expected=len(bundle_expected),
            actual=len(bundle_staged),
            missing=bundle_missing[:10],
            mismatches=bundle_mismatch[:10],
        )
    )

    # --- extras classification ---
    src_tree = repo.files(source_commit)
    cand_tree = repo.files(candidate_rev)
    src_blob_cache: dict[str, bytes] = {}
    cand_blob_cache: dict[str, bytes] = {}
    movies_expected = {f"assets/{e['path']}": (e["size"], e["sha256"]) for e in loose}
    movie_bad = []
    movie_count = 0
    prepared_copies: list[dict[str, Any]] = []
    shader_count = 0
    atlas_page_count = 0
    repo_extra: list[dict[str, Any]] = []
    override_entries: list[dict[str, Any]] = []
    external: list[dict[str, Any]] = []
    unknown: list[str] = []
    prep_sha = final_delivery.get("prepared_movies_manifest_sha256")

    for a in extras:
        p = a.get("path", "")
        e: dict[str, Any] = {"path": p, "bytes": a.get("bytes"), "sha256": a.get("sha256")}
        if p.startswith("movies/") and p.endswith(".mp4"):
            movie_count += 1
            target = p.replace("movies/", "assets/video/", 1)
            exp = movies_expected.get(target)
            if exp is None or exp != (a.get("bytes"), a.get("sha256")):
                movie_bad.append({"path": p, "expected": exp, "actual": (a.get("bytes"), a.get("sha256"))})
            continue
        if p in PREPARED_MANIFEST_COPY_PATHS and p != PREPARED_MANIFEST_OVERRIDE_PATH:
            e["class"] = "prepared_manifest_copy"
            prepared_copies.append(e)
            continue
        if p.startswith("assets/shaders/"):
            shader_count += 1
            e["class"] = "shader_binary"
            external.append(e)
            continue
        if p.startswith("analysis/fonts/atlas/") and p.endswith(".r8"):
            atlas_page_count += 1
            e["class"] = "font_atlas_page"
            external.append(e)
            continue
        in_src = p in src_tree
        in_cand = p in cand_tree
        if not in_src and not in_cand:
            e["class"] = "external_untracked"
            e["known"] = False
            external.append(e)
            unknown.append(p)
            continue
        in_src_data = False
        if in_src:
            data = src_blob_cache.get(p)
            if data is None:
                data = repo.blob(source_commit, p)
                if data is not None:
                    src_blob_cache[p] = data
            if data is not None:
                in_src_data = True
                match = len(data) == a.get("bytes") and sha256_hex(data) == a.get("sha256")
                if not match and p == PREPARED_MANIFEST_OVERRIDE_PATH and a.get("sha256") == prep_sha:
                    # Documented regenerated uniform720 manifest override (agent12 regeneration).
                    item = dict(e)
                    item["class"] = "regenerated_override"
                    item["source_commit"] = "override"
                    item["source_commit_bytes"] = len(data)
                    item["source_commit_sha256"] = sha256_hex(data)
                    item["source_commit_blob_sha"] = src_tree.get(p)
                    if in_cand:
                        cdata = cand_blob_cache.get(p)
                        if cdata is None:
                            cdata = repo.blob(candidate_rev, p)
                            if cdata is not None:
                                cand_blob_cache[p] = cdata
                        item["candidate"] = (
                            "same" if cand_tree.get(p) == src_tree.get(p) else "changed"
                        )
                        item["candidate_bytes"] = len(cdata) if cdata is not None else None
                        item["candidate_sha256"] = sha256_hex(cdata) if cdata is not None else None
                    else:
                        item["candidate"] = "absent"
                    override_entries.append(item)
                    continue
                e["source_commit"] = "match" if match else "mismatch"
                e["source_commit_blob_sha"] = src_tree.get(p)
                e["source_commit_bytes"] = len(data)
                if not match:
                    e["source_commit_src_sha256"] = sha256_hex(data)
            else:
                e["source_commit"] = "absent"
        else:
            e["source_commit"] = "absent"
        e["class"] = "repo"
        if in_cand:
            e["candidate"] = "same" if cand_tree.get(p) == src_tree.get(p) else "changed"
        else:
            e["candidate"] = "absent"
        repo_extra.append(e)

    repo_match = [e for e in repo_extra if e.get("source_commit") == "match"]
    repo_mismatch = [e for e in repo_extra if e.get("source_commit") == "mismatch"]
    repo_absent = [e for e in repo_extra if e.get("source_commit") == "absent"]
    changed_since = [e for e in repo_extra if e.get("candidate") == "changed"]
    absent_candidate = [e for e in repo_extra if e.get("candidate") == "absent"]

    ctx["extras_breakdown"] = {
        "movies": movie_count,
        "prepared_manifest_copies": len(prepared_copies),
        "prepared_manifest_override": len(override_entries),
        "shader_binaries": shader_count,
        "font_atlas_pages": atlas_page_count,
        "repo_files": len(repo_extra),
        "external_untracked": len(unknown),
        "total": len(extras),
    }
    ctx["movie_extras_match_loose"] = {"ok": not movie_bad, "bad": movie_bad[:10]}
    ctx["prepared_manifest_copies"] = prepared_copies
    ctx["prepared_manifest_override"] = override_entries
    ctx["repo_extras"] = {
        "total": len(repo_extra),
        "source_commit_match": len(repo_match),
        "source_commit_mismatch": repo_mismatch[:20],
        "source_commit_absent": repo_absent[:20],
        "changed_in_candidate": changed_since[:40],
        "changed_in_candidate_count": len(changed_since),
        "absent_in_candidate": absent_candidate[:20],
    }
    ctx["external"] = external
    ctx["unknown_external"] = unknown[:20]
    override_sha_ok = all(e.get("sha256") == prep_sha for e in override_entries) and len(override_entries) <= 1

    checks.append(
        check(
            "package.movie_extras_match_loose",
            movie_count == len(loose) and not movie_bad,
            "movies/*.mp4 extras are byte-identical to the canonical loose video list",
            expected=len(loose),
            actual=movie_count,
            bad=movie_bad[:5],
        )
    )
    checks.append(
        check(
            "package.prepared_manifest_copies",
            len(prepared_copies) == 2
            and all(e.get("sha256") == prep_sha for e in prepared_copies)
            and override_sha_ok,
            "prepared_movies_manifest copies (movies/, assets/, analysis/video override) match final_delivery sha",
            copies=[(e["path"], e["bytes"], e["sha256"]) for e in prepared_copies],
            override=[(e["path"], e["bytes"], e["sha256"], e.get("source_commit_sha256")) for e in override_entries],
        )
    )
    checks.append(
        check(
            "package.repo_extras_at_source_commit",
            len(repo_extra) > 0 and not repo_mismatch and not repo_absent,
            "every staged repo-path extra (excluding documented regenerated manifest override) matches its blob at the package source commit",
            total=len(repo_extra),
            matched=len(repo_match),
            mismatched=len(repo_mismatch),
            absent=len(repo_absent),
            regenerated_overrides=len(override_entries),
            mismatches=repo_mismatch[:5],
        )
    )
    known_external = len(unknown) == 0
    classified_total = (
        movie_count
        + len(prepared_copies)
        + len(override_entries)
        + shader_count
        + atlas_page_count
        + len(repo_extra)
        + len(unknown)
    )
    checks.append(
        check(
            "package.extras_classified",
            known_external and classified_total == len(extras),
            "every staged extra is classified: movies, prepared manifest copies/override, shader binaries, font atlas pages, repo-path files",
            total=len(extras),
            classified=classified_total,
            unknown=unknown[:10],
            breakdown=ctx["extras_breakdown"],
        )
    )
    checks.append(
        check(
            "package.staging_sets_agree",
            {f["path"] for f in files}
            == {a["path"] for a in assets}
            | {a["path"] for a in extras}
            | {f["path"] for f in files if f.get("kind") in ("app", "icon", "toolchain-sample", "generated-sfo")},
            "staging.files equals staging.assets + staging.extras + app/icon/toolchain/sfo entries",
        )
    )

    # --- p16/p20 runtime outputs: observations (not a package requirement) ---
    cand_p16_p20 = sorted(p for p in cand_tree if any(p.startswith(pref) for pref in P16_P20_PREFIXES))
    extras_by_path = {a["path"]: a for a in extras}
    p16_p20_report = []
    for p in cand_p16_p20:
        ex = extras_by_path.get(p)
        c_sha = cand_tree.get(p)
        s_sha = src_tree.get(p)
        if ex is None:
            state = "not_in_package"
        else:
            data = repo.blob(candidate_rev, p)
            state = "current" if data is not None and sha256_hex(data) == ex.get("sha256") else "stale_in_package"
        p16_p20_report.append(
            {
                "path": p,
                "candidate_blob_sha": c_sha,
                "source_commit_blob_sha": s_sha,
                "changed_since_package": c_sha != s_sha,
                "in_package": ex is not None,
                "package_sha256": ex.get("sha256") if ex else None,
                "state": state,
            }
        )
    ctx["p16_p20_outputs"] = {
        "candidate_files": len(p16_p20_report),
        "shipped_in_package": sum(1 for r in p16_p20_report if r["in_package"]),
        "current_in_package": sum(1 for r in p16_p20_report if r["state"] == "current"),
        "stale_in_package": sum(1 for r in p16_p20_report if r["state"] == "stale_in_package"),
        "not_in_package": sum(1 for r in p16_p20_report if r["state"] == "not_in_package"),
        "changed_since_package": sum(1 for r in p16_p20_report if r["changed_since_package"]),
        "note": "p16/p20 files are host verification evidence; they are observations, not a staged-package requirement",
        "entries": p16_p20_report,
    }
    return checks, ctx


def _recorded_p93_evidence(repo: Any, rev: str) -> dict[str, Any]:
    """Summarize p93 verification evidence committed at the release tag."""
    out: dict[str, Any] = {}
    lv_raw = repo.blob(rev, LIVE_VERIFY_PATH)
    if lv_raw is not None:
        try:
            obj = json.loads(lv_raw.decode("utf-8"))
        except ValueError:
            obj = None
        if isinstance(obj, dict):
            out["live_release_verification"] = {f: obj.get(f) for f in LIVE_VERIFY_FIELDS if f in obj}
            out["live_release_verification"]["path"] = LIVE_VERIFY_PATH
    le_raw = repo.blob(rev, LOCAL_EXTRACT_VERIFY_PATH)
    if le_raw is not None:
        try:
            obj = json.loads(le_raw.decode("utf-8"))
        except ValueError:
            obj = None
        if isinstance(obj, dict):
            summary = {f: obj.get(f) for f in LOCAL_EXTRACT_FIELDS if f in obj}
            manifests = obj.get("manifests")
            if isinstance(manifests, dict):
                summary["manifests"] = {
                    p: {k: v.get(k) for k in ("ok", "sha256", "bytes")}
                    for p, v in manifests.items()
                    if isinstance(v, dict)
                }
            summary["path"] = LOCAL_EXTRACT_VERIFY_PATH
            out["local_extract_verify"] = summary
    return out


def audit_extracted_app0(
    app0_root: Path | None,
    package_report: dict[str, Any],
) -> dict[str, Any]:
    validation = package_report.get("validation", {})
    claimed = validation.get("pkg_extract") or {}
    result: dict[str, Any] = {
        "status": "BLOCKED",
        "detail": "no extracted /app0 (uroot) directory available on host; byte-level extracted diff not executed",
        "claimed_by_package_report": {
            "checked_files": claimed.get("checked_files"),
            "matched_files": claimed.get("matched_files"),
            "mismatches": len(claimed.get("mismatches") or []),
        },
    }
    if app0_root is None:
        return result
    if not app0_root.is_dir():
        result["detail"] = "provided --app0-root does not exist or is not a directory"
        return result

    staging = package_report.get("staging", {})
    expected: dict[str, tuple[int, str]] = {}
    for f in staging.get("files", []):
        if f.get("bytes") is not None and f.get("sha256"):
            expected[f["path"]] = (int(f["bytes"]), f["sha256"])

    found: dict[str, tuple[int, str]] = {}
    for p in sorted(app0_root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(app0_root).as_posix()
        for prefix in ("uroot/", "app0/", "extract/uroot/"):
            if rel.startswith(prefix):
                rel = rel[len(prefix):]
                break
        data = p.read_bytes()
        found[rel] = (len(data), sha256_hex(data))

    matched = 0
    mismatches = []
    missing = []
    extra = []
    for path, (nbytes, sha) in sorted(expected.items()):
        got = found.get(path)
        if got is None:
            missing.append(path)
        elif got != (nbytes, sha):
            mismatches.append(
                {
                    "path": path,
                    "expected_bytes": nbytes,
                    "actual_bytes": got[0],
                    "expected_sha256": sha,
                    "actual_sha256": got[1],
                }
            )
        else:
            matched += 1
    for path in sorted(found):
        if path not in expected:
            extra.append(path)
    unexpected_extra = [
        p for p in extra if not any(p.startswith(pref) for pref in ALLOWED_EXTRACTED_EXTRA_PREFIXES)
    ]
    ok = not missing and not mismatches and not unexpected_extra
    result.update(
        {
            "status": "PASS" if ok else "FAIL",
            "detail": "extracted package tree diffed byte-for-byte against staged manifest",
            "expected_files": len(expected),
            "found_files": len(found),
            "matched": matched,
            "missing": missing[:20],
            "missing_count": len(missing),
            "mismatches": mismatches[:20],
            "mismatch_count": len(mismatches),
            "extra": extra[:20],
            "extra_count": len(extra),
            "unexpected_extra": unexpected_extra[:20],
            "unexpected_extra_count": len(unexpected_extra),
        }
    )
    return result


def run_audit(
    repo: Any,
    *,
    package_rev: str = PACKAGE_REV_DEFAULT,
    bundle_rev: str = BUNDLE_REV_DEFAULT,
    candidate_rev: str = "HEAD",
    source_commit: str | None = None,
    app0_root: Path | None = None,
) -> dict[str, Any]:
    resolved = {
        "package_rev": repo.resolve(package_rev),
        "bundle_rev": repo.resolve(bundle_rev),
        "candidate_commit": repo.resolve(candidate_rev),
    }
    package_report_raw = repo.blob(package_rev, PACKAGE_REPORT_PATH)
    final_delivery_raw = repo.blob(package_rev, FINAL_DELIVERY_PATH)
    build_info_raw = repo.blob(package_rev, BUILD_INFO_PATH)
    if package_report_raw is None or final_delivery_raw is None or build_info_raw is None:
        raise SystemExit(
            "cannot read package report/final delivery/build-info at rev %r (needs tag %s)"
            % (package_rev, package_rev)
        )
    release_manifest_raw = repo.blob(package_rev, RELEASE_MANIFEST_PATH)
    release_manifest = (
        json.loads(release_manifest_raw.decode("utf-8")) if release_manifest_raw is not None else None
    )
    committed_release_files: dict[str, tuple[int, str]] = {}
    for name in RELEASE_FILES:
        raw = repo.blob(package_rev, f"{PACKAGE_REPORT_DIR}/{name}")
        if raw is not None:
            committed_release_files[name] = (len(raw), sha256_hex(raw))
    package_report = json.loads(package_report_raw.decode("utf-8"))
    final_delivery = json.loads(final_delivery_raw.decode("utf-8"))
    build_info = _parse_build_info(build_info_raw.decode("utf-8"))
    if source_commit is None:
        source_commit = final_delivery.get("source_commit", "")
    reference_blob = repo.blob(bundle_rev, f"{BUNDLE_META_DIR}/reference.json")
    resolved["source_commit"] = repo.resolve(source_commit) if source_commit else None
    if resolved["source_commit"] is None:
        raise SystemExit("source commit %r not present in repository" % (source_commit,))

    identity_checks, claims = audit_artifact_identity(
        package_report,
        final_delivery,
        build_info,
        release_manifest,
        committed_release_files,
        package_report_sha256=sha256_hex(package_report_raw),
        reference_blob=reference_blob,
    )
    bundle_checks, bundle_ctx = audit_bundle_metadata(
        repo, bundle_rev, package_rev, source_commit, package_report
    )
    source_vs_bundle = audit_source_vs_bundle(
        repo,
        bundle_ctx.get("manifest"),
        bundle_ctx.get("lock"),
        source_commit,
        candidate_rev,
    )
    content_checks, content_ctx = audit_package_content(
        package_report,
        final_delivery,
        repo,
        bundle_ctx.get("manifest"),
        source_commit,
        candidate_rev,
    )
    app0 = audit_extracted_app0(app0_root, package_report)
    recorded = _recorded_p93_evidence(repo, package_rev)
    if recorded:
        app0["recorded_evidence"] = recorded

    all_checks = identity_checks + bundle_checks + content_checks
    failed = [c for c in all_checks if c["status"] == "FAIL"]
    source_vs_bundle_failed = source_vs_bundle.get("status") == "FAIL"
    app0_failed = app0.get("status") == "FAIL"

    findings: list[str] = []
    if not failed and not source_vs_bundle_failed:
        findings.append(
            "artifact identity, bundle metadata consistency, source-vs-bundle and staged package content checks all pass "
            f"({len(all_checks)} executed checks)"
        )
    else:
        findings.append(
            "%d executed checks failed: %s"
            % (
                len(failed) + (1 if source_vs_bundle_failed else 0),
                ", ".join([c["id"] for c in failed] + (["source_vs_bundle"] if source_vs_bundle_failed else [])),
            )
        )
    frag_ctx = bundle_ctx.get("lock_fragments") or {}
    if frag_ctx.get("mismatches"):
        for m in frag_ctx["mismatches"]:
            findings.append(
                "bundle_lock fragment record mismatch: %s (%s) lock bytes=%s sha=%s vs committed bytes=%s sha=%s"
                % (
                    m.get("id"),
                    m.get("fragment"),
                    m.get("lock_bytes"),
                    m.get("lock_sha256"),
                    m.get("committed_bytes"),
                    m.get("committed_sha256"),
                )
            )
    for ov in content_ctx.get("prepared_manifest_override", []):
        findings.append(
            "staged package overrides repo-tracked %s with regenerated manifest %s (%s B, sha %s); "
            "committed blob at package source commit is %s B sha %s (candidate: %s)"
            % (
                ov.get("path"),
                ov.get("path"),
                ov.get("bytes"),
                ov.get("sha256"),
                ov.get("source_commit_bytes"),
                ov.get("source_commit_sha256"),
                ov.get("candidate"),
            )
        )
    if source_vs_bundle.get("status") == "PASS":
        findings.append(
            "source vs bundle at package source commit: %d/%d repo-sourced entries match (%d fragment pins verified)"
            % (
                source_vs_bundle.get("entries_mapped", 0),
                source_vs_bundle.get("entries_mapped", 0),
                (source_vs_bundle.get("source_commit") or {}).get("pin_checked", 0),
            )
        )
    if source_vs_bundle.get("candidate_status") != "PASS":
        cand = source_vs_bundle.get("candidate") or {}
        findings.append(
            "candidate tree has moved past bundle_v2/package source: %d repo-sourced bundle source files changed, "
            "%d codec=none sha mismatches, %d size mismatches, %d pin mismatches"
            % (
                len(source_vs_bundle.get("drift") or []),
                len(cand.get("sha_mismatch") or []),
                len(cand.get("size_mismatch") or []),
                len(cand.get("pin_mismatch") or []),
            )
        )
    frag_bad_cand = [
        f for f, v in (source_vs_bundle.get("fragment_pins") or {}).items() if v.get("candidate") != "match"
    ]
    if frag_bad_cand:
        findings.append(
            "bundle_lock fragment records not matching candidate tree: %s" % ", ".join(frag_bad_cand)
        )
    repo_extras = content_ctx.get("repo_extras", {})
    if repo_extras.get("changed_in_candidate"):
        findings.append(
            "%d of %d staged repo extras changed in the candidate tree since the package source commit "
            "(staged extras are stale relative to candidate): %s%s"
            % (
                len(repo_extras["changed_in_candidate"]),
                repo_extras.get("total", 0),
                ", ".join(e["path"] for e in repo_extras["changed_in_candidate"][:8]),
                " ..." if len(repo_extras["changed_in_candidate"]) > 8 else "",
            )
        )
    if repo_extras.get("absent_in_candidate"):
        findings.append(
            "%d staged extras exist at the package source commit but were removed/renamed in the candidate tree"
            % len(repo_extras["absent_in_candidate"])
        )
    p16p20 = content_ctx.get("p16_p20_outputs", {})
    if p16p20:
        findings.append(
            "p16/p20 runtime outputs observation: %d candidate files; %d shipped current, %d stale in package, "
            "%d not shipped; %d changed since package source commit"
            % (
                p16p20.get("candidate_files", 0),
                p16p20.get("current_in_package", 0),
                p16p20.get("stale_in_package", 0),
                p16p20.get("not_in_package", 0),
                p16p20.get("changed_since_package", 0),
            )
        )
    findings.append(
        "extracted /app0 byte-level diff: %s (%s; package-report claims %s/%s matched)"
        % (
            app0.get("status"),
            app0.get("detail"),
            claims.get("pkg_extract_matched_files"),
            claims.get("pkg_extract_checked_files"),
        )
    )
    rec = app0.get("recorded_evidence") or {}
    lv = rec.get("live_release_verification")
    le = rec.get("local_extract_verify")
    if lv or le:
        parts: list[str] = []
        if lv:
            parts.append(
                "live download verify %s (%s/%s checks, sha %s, %s bytes)"
                % (lv.get("verdict"), lv.get("checks_passed"), lv.get("checks_total"), lv.get("sha256"), lv.get("bytes"))
            )
        if le:
            parts.append(
                "local extract verify all_ok=%s files=%s expected=%s missing=%d mismatch=%d extra=%d shaders=%s"
                % (
                    le.get("all_ok"),
                    le.get("file_count"),
                    le.get("expected_count"),
                    len(le.get("missing") or []),
                    len(le.get("mismatch") or []),
                    len(le.get("extra") or []),
                    le.get("shader_count"),
                )
            )
        findings.append("recorded p93 evidence (not re-executed here): " + "; ".join(parts))
    findings.append(
        "live PS4 console execution remains BLOCKED/not verified here; this audit is static metadata + host file evidence only"
    )

    overall = "MISMATCH" if (failed or source_vs_bundle_failed or app0_failed) else "PASS"

    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "inputs": {
            "package_rev": package_rev,
            "package_commit": resolved["package_rev"],
            "bundle_rev": bundle_rev,
            "bundle_commit": resolved["bundle_rev"],
            "source_commit": source_commit,
            "candidate_rev": candidate_rev,
            "candidate_commit": resolved["candidate_commit"],
            "app0_root": "<provided>" if app0_root is not None else None,
        },
        "artifact_identity": {
            "checks": identity_checks,
            "summary": summarize(identity_checks),
            "recorded_claims": claims,
        },
        "bundle_metadata": {
            "checks": bundle_checks,
            "summary": summarize(bundle_checks),
            "blob_sha256": bundle_ctx.get("blob_sha256"),
            "lock_fragments": bundle_ctx.get("lock_fragments"),
            "counts": {
                "entries": len((bundle_ctx.get("manifest") or {}).get("entries", [])),
                "packs": len((bundle_ctx.get("manifest") or {}).get("packs", [])),
                "loose": sum(
                    1
                    for e in (bundle_ctx.get("manifest") or {}).get("entries", [])
                    if e.get("storage") != "pack"
                ),
            },
        },
        "source_vs_bundle": source_vs_bundle,
        "package_content": {
            "checks": content_checks,
            "summary": summarize(content_checks),
            "details": content_ctx,
        },
        "extracted_app0": app0,
        "findings": findings,
        "verdict": {
            "overall": overall,
            "executed_checks_pass": sum(1 for c in all_checks if c["status"] == "PASS"),
            "executed_checks_fail": len(failed),
            "failed_check_ids": [c["id"] for c in failed],
            "blocked": [] if app0.get("status") != "BLOCKED" else ["extracted_app0_byte_diff"],
            "note": "static/tree-level audit only; extracted /app0 byte diff requires the package artifact; "
            "PS4 console execution not verified",
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="git repository root (default: .)")
    ap.add_argument("--package-rev", default=PACKAGE_REV_DEFAULT)
    ap.add_argument("--bundle-rev", default=BUNDLE_REV_DEFAULT)
    ap.add_argument("--candidate-rev", default="HEAD")
    ap.add_argument("--source-commit", default=None, help="package source commit (default: final_delivery.source_commit)")
    ap.add_argument("--app0-root", default=None, help="extracted /app0 or uroot directory for byte-level diff")
    ap.add_argument("--out", default=None, help="write deterministic JSON audit to this path")
    ap.add_argument("--json", action="store_true", help="print the JSON audit to stdout")
    ap.add_argument("--require-app0", action="store_true", help="treat a BLOCKED extracted_app0 section as failure")
    args = ap.parse_args(argv)

    repo = GitRepo(Path(args.repo))
    app0 = Path(args.app0_root) if args.app0_root else None
    audit = run_audit(
        repo,
        package_rev=args.package_rev,
        bundle_rev=args.bundle_rev,
        candidate_rev=args.candidate_rev,
        source_commit=args.source_commit,
        app0_root=app0,
    )
    text = json.dumps(audit, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(text.encode("utf-8"))
    if args.json:
        sys.stdout.write(text)
    else:
        v = audit["verdict"]
        print("P93-13 source tree vs package content audit")
        print("  package_rev    : %s (%s)" % (audit["inputs"]["package_rev"], audit["inputs"]["package_commit"]))
        print("  source_commit  : %s" % audit["inputs"]["source_commit"])
        print("  candidate      : %s (%s)" % (audit["inputs"]["candidate_rev"], audit["inputs"]["candidate_commit"]))
        print("  executed checks: %d pass / %d fail" % (v["executed_checks_pass"], v["executed_checks_fail"]))
        svb = audit["source_vs_bundle"]
        print("  source_vs_bundle: %s - %s" % (svb.get("status"), svb.get("detail")))
        print("  candidate      : %s - %s" % (svb.get("candidate_status"), svb.get("candidate_detail")))
        a0 = audit["extracted_app0"]
        print("  extracted_app0 : %s - %s" % (a0.get("status"), a0.get("detail")))
        for f in audit["findings"]:
            print("  - " + f)
        print("  overall        : %s" % v["overall"])
    if audit["verdict"]["executed_checks_fail"] or audit["verdict"]["overall"] == "MISMATCH":
        return 2
    if args.require_app0 and audit["extracted_app0"].get("status") != "PASS":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
