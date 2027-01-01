#!/usr/bin/env python3
"""Independent fail-closed verifier for the p30 wave-5 PS4 release handoff.

This tool does not build anything. It independently audits the artifacts that
p30 (and its p66/p84 prerequisites) must deliver:

* release directory, auto-detected from ``release-manifest.json``:
  - split release (``dg.ps4-release-split/1``): parts strictly below 2 GiB
    with contiguous names/sizes/hashes, concatenated PKG SHA-256/size/magic;
  - single-file release (``dg.ps4-release-single/1``): ONE full ``.pkg`` in
    the release directory (no split parts), verified by streaming SHA-256,
    byte size and PKG magic;
  shipped metadata file hashes, exact directory contents, ``SHA256SUMS.txt``
  coverage;
* ``package-report.json`` (``dg.ps4-package-report/1``): full mode, not a
  dry-run, status=ok, real ELF/fSELF app inputs, budget-compliant bundle,
  versioned ``dg.ps4-bundle-reference/1`` reference, ``pkg_validate`` with
  zero failures and at least 28 OK checks, 100% ``pkg_extract`` parity;
* ``build-info.txt`` consistency with the manifest/report/package;
* ``reproduce.sh`` provenance (full mode; split enabled + matching chunk size
  for split releases, ``PS4_SPLIT_RELEASE=0`` + recorded 40-hex repo commit
  for single-file releases);
* optionally a committed ``analysis/bundle_v2`` reference metadata directory:
  reference.json plus copied manifest/lock/index/SHA256SUMS self-consistency,
  expected wave-5 anchors, and cross-check against the package report.

All expectations are checked explicitly; missing, malformed, or mismatched
fields fail closed. Exit codes: 0 = PASS, 1 = verification FAIL, 2 = CLI usage.
No original game payload is read or committed by this tool.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

RELEASE_SCHEMA = "dg.ps4-release-split/1"
SINGLE_RELEASE_SCHEMA = "dg.ps4-release-single/1"
REPORT_SCHEMA = "dg.ps4-package-report/1"
REFERENCE_SCHEMA = "dg.ps4-bundle-reference/1"
MANIFEST_SCHEMA = "dg.asset-manifest/1"
LOCK_SCHEMA = "dg.game-bundle-lock/1"
RESULT_SCHEMA = "dg.ps4-p30-verification-result/1"

PKG_MAGIC_HEX = "7f434e54"
PKG_MAGIC_BYTES = b"\x7fCNT"
ELF_MAGIC_HEX = "7f454c46"
FSELF_MAGIC_HEX = "4f153d1d"

MAX_ASSET_BYTES = 2 * 1024 * 1024 * 1024  # 2,147,483,648 bytes
DEFAULT_CHUNK_BYTES = 1900 * 1024 * 1024  # 1,992,294,400 bytes (1,900 MiB)
DEFAULT_LABEL = "bundle-uniform720-v2"
MIN_PKG_VALIDATE_OK = 28
MIN_PKG_LISTENTRIES = 14
READ_BLOCK = 8 * 1024 * 1024

MANIFEST_NAME = "release-manifest.json"
SUMS_NAME = "SHA256SUMS.txt"
REQUIRED_REPORT_FILES = ("package-report.json", "build-info.txt")
REPRODUCE_NAME = "reproduce.sh"
REFERENCE_FILES = (
    "manifest.json",
    "bundle_lock.json",
    "sha256_index.json",
    "SHA256SUMS",
)

SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
FULL_PACKAGE_COMMENT_RE = re.compile(
    r"full_package=(?P<name>\S+)\s+bytes=(?P<bytes>\d+)\s+sha256=(?P<sha>[0-9a-fA-F]{64})"
)


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path, chunk_size: int = READ_BLOCK) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(chunk_size)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_hash(value: Any) -> bool:
    return isinstance(value, str) and bool(HASH_RE.fullmatch(value))


def _is_safe_name(value: Any) -> bool:
    return (
        isinstance(value, str)
        and bool(SAFE_NAME_RE.fullmatch(value))
        and value not in (".", "..")
    )


def _is_safe_rel_path(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    if value.startswith("/") or value.startswith("\\"):
        return False
    parts = re.split(r"[/\\]", value)
    return all(part and part not in (".", "..") for part in parts)


def part_suffix(index: int) -> str:
    """Excel-style bijective base-26 suffix: 0->aa, 25->az, 26->ba, 675->zz, 676->aaa."""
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


class Verifier:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []
        self.errors: list[dict[str, str]] = []
        self.warnings: list[dict[str, str]] = []

    def check(self, name: str, condition: Any, detail: str = "") -> bool:
        ok = bool(condition)
        self.checks.append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            self.errors.append({"check": name, "detail": detail})
        return ok

    def warn(self, name: str, detail: str) -> None:
        self.warnings.append({"check": name, "detail": detail})

    @property
    def ok(self) -> bool:
        return not self.errors

    def counts(self) -> dict[str, int]:
        passed = sum(1 for item in self.checks if item["ok"])
        return {
            "total": len(self.checks),
            "passed": passed,
            "failed": len(self.checks) - passed,
        }


def _load_json(v: Verifier, path: Path, label: str) -> dict[str, Any] | None:
    if not path.is_file():
        v.check(f"{label}.exists", False, f"missing file: {path}")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        v.check(f"{label}.parse", False, f"{path}: {exc}")
        return None
    if not isinstance(data, dict):
        v.check(f"{label}.parse", False, f"{path}: root must be a JSON object")
        return None
    v.check(f"{label}.parse", True, str(path))
    return data


def _parse_release_sums(
    v: Verifier, path: Path, label: str
) -> tuple[dict[str, str] | None, str | None]:
    if not path.is_file():
        v.check(f"{label}.exists", False, f"missing file: {path}")
        return None, None
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        v.check(f"{label}.read", False, str(exc))
        return None, None
    entries: dict[str, str] = {}
    comment: str | None = None
    ok = True
    for lineno, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            if comment is None and "full_package=" in line:
                comment = line
            continue
        pieces = line.split(None, 1)
        if len(pieces) != 2:
            v.check(
                f"{label}.line-{lineno}",
                False,
                "malformed line (expected '<sha256>  <name>')",
            )
            ok = False
            continue
        digest, name = pieces[0].lower(), pieces[1].strip()
        if name.startswith("*"):
            name = name[1:]
        if not _is_hash(digest):
            v.check(f"{label}.line-{lineno}.sha256", False, f"invalid sha256 {pieces[0]!r}")
            ok = False
            continue
        if not _is_safe_name(name):
            v.check(f"{label}.line-{lineno}.name", False, f"unsafe name {name!r}")
            ok = False
            continue
        if name in entries:
            v.check(f"{label}.line-{lineno}.duplicate", False, f"duplicate name {name!r}")
            ok = False
            continue
        entries[name] = digest
    if ok:
        v.check(f"{label}.parse", True, f"{len(entries)} entries")
    return entries, comment


def _parse_reference_sums(
    v: Verifier, path: Path, label: str
) -> dict[str, str] | None:
    if not path.is_file():
        v.check(f"{label}.exists", False, f"missing file: {path}")
        return None
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        v.check(f"{label}.read", False, str(exc))
        return None
    entries: dict[str, str] = {}
    ok = True
    for lineno, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        pieces = line.split(None, 1)
        if len(pieces) != 2:
            v.check(f"{label}.line-{lineno}", False, "malformed line")
            ok = False
            continue
        digest, name = pieces[0].lower(), pieces[1].strip()
        if name.startswith("*"):
            name = name[1:]
        if not _is_hash(digest):
            v.check(f"{label}.line-{lineno}.sha256", False, f"invalid sha256 {pieces[0]!r}")
            ok = False
            continue
        if not _is_safe_rel_path(name):
            v.check(f"{label}.line-{lineno}.path", False, f"unsafe relative path {name!r}")
            ok = False
            continue
        if name in entries:
            v.check(f"{label}.line-{lineno}.duplicate", False, f"duplicate path {name!r}")
            ok = False
            continue
        entries[name] = digest
    if ok:
        v.check(f"{label}.parse", True, f"{len(entries)} entries")
    return entries


def _validate_package_report(
    v: Verifier,
    report: dict[str, Any],
    package: dict[str, Any],
    *,
    expected_label: str,
    expected_bundle_packs: int | None,
    expected_bundle_entries: int | None,
    expected_bundle_loose: int | None,
    expected_bundle_pack_bytes: int | None,
    expected_bundle_loose_bytes: int | None,
    expected_bundle_total_bytes: int | None,
    expected_pkg_validate_ok_min: int,
) -> dict[str, Any]:
    """Validate the full-mode package report and return a compact summary."""
    out: dict[str, Any] = {}
    v.check("report.schema", report.get("schema") == REPORT_SCHEMA,
            f"got {report.get('schema')!r}, expected {REPORT_SCHEMA!r}")
    v.check("report.mode", report.get("mode") == "full",
            f"got {report.get('mode')!r}, expected 'full'")
    v.check("report.dry_run", report.get("dry_run") is False,
            f"got {report.get('dry_run')!r}, expected false")
    v.check("report.status", report.get("status") == "ok",
            f"got {report.get('status')!r}, expected 'ok'")

    # App inputs: a real ELF (and its fSELF eboot) must be recorded.
    app = report.get("app") if isinstance(report.get("app"), dict) else {}
    elf = app.get("elf") if isinstance(app.get("elf"), dict) else {}
    eboot = app.get("eboot") if isinstance(app.get("eboot"), dict) else {}
    fself = app.get("fself")
    v.check("report.app.elf", bool(elf) and _is_int(elf.get("bytes")) and elf.get("bytes", 0) > 0
            and _is_hash(elf.get("sha256")) and elf.get("magic") == ELF_MAGIC_HEX,
            f"elf={elf!r}")
    v.check("report.app.eboot", bool(eboot) and _is_int(eboot.get("bytes")) and eboot.get("bytes", 0) > 0
            and _is_hash(eboot.get("sha256")) and eboot.get("magic") == FSELF_MAGIC_HEX,
            f"eboot={eboot!r}")
    v.check("report.app.fself", fself in ("created-from-elf", "provided-eboot"),
            f"got {fself!r}")
    out["app"] = {
        "elf_bytes": elf.get("bytes"),
        "elf_sha256": elf.get("sha256"),
        "eboot_bytes": eboot.get("bytes"),
        "eboot_sha256": eboot.get("sha256"),
        "fself": fself,
    }

    # Bundle metadata.
    bundle = report.get("bundle") if isinstance(report.get("bundle"), dict) else {}
    bmanifest = bundle.get("manifest") if isinstance(bundle.get("manifest"), dict) else {}
    counts = bundle.get("counts") if isinstance(bundle.get("counts"), dict) else {}
    totals = bundle.get("totals") if isinstance(bundle.get("totals"), dict) else {}
    ref = bundle.get("reference") if isinstance(bundle.get("reference"), dict) else {}
    bvalidator = bundle.get("validator") if isinstance(bundle.get("validator"), dict) else {}
    lock = bundle.get("lock") if isinstance(bundle.get("lock"), dict) else {}

    v.check("report.bundle.manifest.schema", bmanifest.get("schema") == MANIFEST_SCHEMA,
            f"got {bmanifest.get('schema')!r}")
    v.check("report.bundle.manifest.build_id",
            isinstance(bmanifest.get("build_id"), str) and bool(bmanifest.get("build_id")),
            f"build_id={bmanifest.get('build_id')!r}")
    v.check("report.bundle.manifest.sha256",
            _is_hash(bmanifest.get("sha256")) and _is_int(bmanifest.get("bytes"))
            and bmanifest.get("bytes", 0) > 0,
            f"bytes={bmanifest.get('bytes')!r} sha256={bmanifest.get('sha256')!r}")
    v.check("report.bundle.lock.complete", lock.get("complete") is True,
            f"lock={lock!r}")

    packs = counts.get("packs")
    entries = counts.get("entries")
    loose_entries = counts.get("loose_entries")
    packed_entries = counts.get("packed_entries")
    v.check("report.bundle.counts",
            _is_int(packs) and packs > 0 and _is_int(entries) and entries > 0
            and _is_int(loose_entries) and loose_entries >= 0
            and _is_int(packed_entries) and packed_entries == entries - loose_entries
            and loose_entries <= entries,
            f"counts={counts!r}")
    pack_bytes = totals.get("pack_bytes")
    loose_bytes = totals.get("loose_bytes")
    total_bytes = totals.get("total_bytes")
    budget_bytes = totals.get("budget_bytes")
    headroom = totals.get("budget_headroom")
    v.check("report.bundle.totals",
            _is_int(pack_bytes) and pack_bytes >= 0
            and _is_int(loose_bytes) and loose_bytes >= 0
            and _is_int(total_bytes) and total_bytes > 0
            and pack_bytes + loose_bytes == total_bytes
            and totals.get("budget_compliant") is True
            and (not _is_int(budget_bytes) or total_bytes <= budget_bytes)
            and (not _is_int(headroom) or headroom == budget_bytes - total_bytes),
            f"totals={totals!r}")

    v.check("report.bundle.validator",
            bvalidator.get("exit_code") == 0 and bvalidator.get("verify_payloads") is True,
            f"validator={bvalidator!r}")

    ref_meta = ref.get("reference_meta") if isinstance(ref.get("reference_meta"), dict) else {}
    v.check("report.bundle.reference.verified", ref.get("reference_verified") is True,
            f"reference_verified={ref.get('reference_verified')!r}")
    v.check("report.bundle.reference.kind",
            ref.get("reference_kind") == "versioned-reference-json",
            f"reference_kind={ref.get('reference_kind')!r}")
    v.check("report.bundle.reference.label", ref.get("reference_label") == expected_label,
            f"got {ref.get('reference_label')!r}, expected {expected_label!r}")
    v.check("report.bundle.reference.allow_nonreference",
            ref.get("allow_nonreference") is False,
            f"got {ref.get('allow_nonreference')!r}, expected false")
    v.check("report.bundle.reference.meta",
            ref_meta.get("schema") == REFERENCE_SCHEMA
            and ref_meta.get("label") == ref.get("reference_label")
            and ref_meta.get("build_id") == bmanifest.get("build_id")
            and _is_hash(ref_meta.get("reference_file_sha256")),
            f"reference_meta={ref_meta!r}")

    exp_counts = ref_meta.get("expected_counts") if isinstance(ref_meta.get("expected_counts"), dict) else {}
    exp_totals = ref_meta.get("expected_totals") if isinstance(ref_meta.get("expected_totals"), dict) else {}
    v.check("report.bundle.reference.meta_counts",
            _is_int(exp_counts.get("packs")) and _is_int(exp_counts.get("entries"))
            and _is_int(exp_counts.get("loose_entries"))
            and exp_counts.get("packs") == packs
            and exp_counts.get("entries") == entries
            and exp_counts.get("loose_entries") == loose_entries,
            f"expected_counts={exp_counts!r} counts={counts!r}")
    v.check("report.bundle.reference.meta_totals",
            _is_int(exp_totals.get("pack_bytes")) and _is_int(exp_totals.get("loose_bytes"))
            and _is_int(exp_totals.get("total_bytes"))
            and exp_totals.get("pack_bytes") == pack_bytes
            and exp_totals.get("loose_bytes") == loose_bytes
            and exp_totals.get("total_bytes") == total_bytes,
            f"expected_totals={exp_totals!r} totals={totals!r}")

    if expected_bundle_packs is not None:
        v.check("report.bundle.expected.packs", packs == expected_bundle_packs,
                f"got {packs!r}, expected {expected_bundle_packs}")
    if expected_bundle_entries is not None:
        v.check("report.bundle.expected.entries", entries == expected_bundle_entries,
                f"got {entries!r}, expected {expected_bundle_entries}")
    if expected_bundle_loose is not None:
        v.check("report.bundle.expected.loose_entries", loose_entries == expected_bundle_loose,
                f"got {loose_entries!r}, expected {expected_bundle_loose}")
    if expected_bundle_pack_bytes is not None:
        v.check("report.bundle.expected.pack_bytes", pack_bytes == expected_bundle_pack_bytes,
                f"got {pack_bytes!r}, expected {expected_bundle_pack_bytes}")
    if expected_bundle_loose_bytes is not None:
        v.check("report.bundle.expected.loose_bytes", loose_bytes == expected_bundle_loose_bytes,
                f"got {loose_bytes!r}, expected {expected_bundle_loose_bytes}")
    if expected_bundle_total_bytes is not None:
        v.check("report.bundle.expected.total_bytes", total_bytes == expected_bundle_total_bytes,
                f"got {total_bytes!r}, expected {expected_bundle_total_bytes}")

    out["bundle"] = {
        "build_id": bmanifest.get("build_id"),
        "manifest_bytes": bmanifest.get("bytes"),
        "manifest_sha256": bmanifest.get("sha256"),
        "counts": {
            "packs": packs,
            "entries": entries,
            "loose_entries": loose_entries,
            "packed_entries": packed_entries,
        },
        "totals": {
            "pack_bytes": pack_bytes,
            "loose_bytes": loose_bytes,
            "total_bytes": total_bytes,
            "budget_bytes": budget_bytes,
            "budget_headroom": headroom,
            "budget_compliant": totals.get("budget_compliant"),
        },
        "reference": {
            "reference_verified": ref.get("reference_verified"),
            "reference_kind": ref.get("reference_kind"),
            "reference_label": ref.get("reference_label"),
            "reference_file_sha256": ref_meta.get("reference_file_sha256"),
            "allow_nonreference": ref.get("allow_nonreference"),
        },
    }

    # Staging/extraction accounting.
    staging = report.get("staging") if isinstance(report.get("staging"), dict) else {}
    staged_files = staging.get("files") if isinstance(staging.get("files"), list) else []
    stage_count = staging.get("file_count")
    stage_total = staging.get("total_bytes")
    stage_sum = 0
    staged_ok = True
    for idx, rec in enumerate(staged_files):
        if not isinstance(rec, dict) or not _is_safe_rel_path(rec.get("path")):
            staged_ok = False
            break
        if not _is_int(rec.get("bytes")) or rec["bytes"] < 0 or not _is_hash(rec.get("sha256")):
            staged_ok = False
            break
        stage_sum += rec["bytes"]
    v.check("report.staging.files",
            staged_ok and bool(staged_files) and stage_count == len(staged_files)
            and stage_total == stage_sum,
            f"files={len(staged_files)} file_count={stage_count!r} total={stage_total!r} sum={stage_sum}")
    assets = staging.get("assets") if isinstance(staging.get("assets"), list) else []
    extras = staging.get("extras") if isinstance(staging.get("extras"), list) else []
    asset_sum = sum(rec.get("bytes", 0) for rec in assets if isinstance(rec, dict) and _is_int(rec.get("bytes")))
    extra_sum = sum(rec.get("bytes", 0) for rec in extras if isinstance(rec, dict) and _is_int(rec.get("bytes")))
    v.check("report.staging.assets",
            staging.get("asset_file_count") == len(assets)
            and staging.get("asset_total_bytes") == asset_sum,
            f"assets={len(assets)} count={staging.get('asset_file_count')!r} sum={asset_sum} total={staging.get('asset_total_bytes')!r}")
    v.check("report.staging.extras",
            staging.get("extra_asset_file_count") == len(extras)
            and staging.get("extra_asset_total_bytes") == extra_sum
            and report.get("extra_asset_file_count") == len(extras)
            and report.get("extra_asset_total_bytes") == extra_sum,
            f"extras={len(extras)} count={staging.get('extra_asset_file_count')!r} sum={extra_sum} total={staging.get('extra_asset_total_bytes')!r}")

    # Package section and validation counters.
    report_pkg = report.get("package") if isinstance(report.get("package"), dict) else {}
    v.check("report.package.identity",
            report_pkg.get("name") == package.get("name")
            and report_pkg.get("bytes") == package.get("bytes")
            and report_pkg.get("sha256") == package.get("sha256")
            and report_pkg.get("magic") == PKG_MAGIC_HEX,
            f"report_package={ {k: report_pkg.get(k) for k in ('name','bytes','sha256','magic')} }")
    validation = report.get("validation") if isinstance(report.get("validation"), dict) else {}
    v.check("report.validation.reference_verified",
            validation.get("reference_verified") is True,
            f"got {validation.get('reference_verified')!r}")
    vbundle_manifest = validation.get("bundle_manifest") if isinstance(validation.get("bundle_manifest"), dict) else {}
    v.check("report.validation.bundle_manifest",
            vbundle_manifest.get("exit_code") == 0
            and vbundle_manifest.get("verify_payloads") is True,
            f"bundle_manifest={vbundle_manifest!r}")
    vbudget = validation.get("budget") if isinstance(validation.get("budget"), dict) else {}
    v.check("report.validation.budget",
            vbudget.get("compliant") is True
            and vbudget.get("total_bytes") == total_bytes
            and (not _is_int(vbudget.get("budget_bytes")) or vbudget.get("budget_bytes") == budget_bytes),
            f"budget={vbudget!r}")

    pkg_validate = report_pkg.get("pkg_validate") if isinstance(report_pkg.get("pkg_validate"), dict) else {}
    val_pkg_validate = validation.get("pkg_validate") if isinstance(validation.get("pkg_validate"), dict) else {}
    if not pkg_validate and val_pkg_validate:
        pkg_validate = val_pkg_validate
    if not val_pkg_validate and pkg_validate:
        val_pkg_validate = pkg_validate
    v.check("report.pkg_validate",
            pkg_validate.get("exit_code") == 0
            and pkg_validate.get("fail_checks") == 0
            and _is_int(pkg_validate.get("ok_checks"))
            and pkg_validate.get("ok_checks") >= expected_pkg_validate_ok_min,
            f"pkg_validate={pkg_validate!r}, need ok>={expected_pkg_validate_ok_min} fail=0")
    v.check("report.pkg_validate.consistent",
            pkg_validate == val_pkg_validate,
            "package.pkg_validate and validation.pkg_validate differ")

    pkg_list = report_pkg.get("pkg_listentries") if isinstance(report_pkg.get("pkg_listentries"), dict) else {}
    v.check("report.pkg_listentries",
            _is_int(pkg_list.get("entries")) and pkg_list.get("entries") >= MIN_PKG_LISTENTRIES
            and pkg_list.get("has_param_sfo") is True
            and pkg_list.get("has_icon0_png") is True,
            f"pkg_listentries={pkg_list!r}")

    extract = validation.get("pkg_extract") if isinstance(validation.get("pkg_extract"), dict) else {}
    v.check("report.pkg_extract",
            extract.get("exit_code") == 0
            and _is_int(extract.get("checked_files")) and extract.get("checked_files") > 0
            and extract.get("matched_files") == extract.get("checked_files")
            and extract.get("mismatches") in ([], None),
            f"pkg_extract={extract!r}")
    checked = extract.get("checked_files")
    if _is_int(checked) and staged_files:
        v.check("report.pkg_extract.checked_le_staged", checked <= len(staged_files),
                f"checked={checked} staged={len(staged_files)}")

    out["package"] = {
        "name": report_pkg.get("name"),
        "bytes": report_pkg.get("bytes"),
        "sha256": report_pkg.get("sha256"),
        "magic": report_pkg.get("magic"),
    }
    out["pkg_validate"] = {
        "ok_checks": pkg_validate.get("ok_checks"),
        "fail_checks": pkg_validate.get("fail_checks"),
        "exit_code": pkg_validate.get("exit_code"),
    }
    out["pkg_listentries"] = {"entries": pkg_list.get("entries")}
    out["pkg_extract"] = {
        "checked_files": checked,
        "matched_files": extract.get("matched_files"),
        "mismatches": extract.get("mismatches"),
    }
    return out


def _parse_kv(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values.setdefault(key.strip(), value.strip())
    return values


def _validate_build_info(
    v: Verifier,
    text: str,
    *,
    package: dict[str, Any],
    manifest: dict[str, Any],
    report_summary: dict[str, Any],
    expected_label: str,
    single_file: bool = False,
    report_sha256: str | None = None,
) -> dict[str, str]:
    values = _parse_kv(text)
    pkg_name = package.get("name")
    pkg_bytes = package.get("bytes")
    pkg_sha = package.get("sha256")
    expected = {
        "pkg_name": pkg_name,
        "pkg_bytes": str(pkg_bytes) if _is_int(pkg_bytes) else None,
        "pkg_sha256": pkg_sha,
        "packaging": "ok",
        "package_mode": "full",
        "report_status": "ok",
        "bundle_reference_verified": "true",
        "bundle_reference_kind": "versioned-reference-json",
        "bundle_reference_label": expected_label,
        "pkg_magic": PKG_MAGIC_HEX,
        "split_release": "0" if single_file else "1",
    }
    for key, want in expected.items():
        v.check(f"build_info.{key}", values.get(key) == want,
                f"got {values.get(key)!r}, expected {want!r}")
    v.check("build_info.package_dry_run",
            values.get("package_dry_run") in ("0", "false", "False"),
            f"got {values.get('package_dry_run')!r}, expected 0/false")

    bundle_summary = report_summary.get("bundle", {})
    bundle_counts = bundle_summary.get("counts", {})
    bundle_totals = bundle_summary.get("totals", {})
    report_ref = bundle_summary.get("reference", {})
    report_pkg = report_summary.get("package", {})
    report_app = report_summary.get("app", {})
    report_pv = report_summary.get("pkg_validate", {})
    report_extract = report_summary.get("pkg_extract", {})
    split = manifest.get("split") if isinstance(manifest.get("split"), dict) else {}

    checks = [
        ("bundle_build_id", bundle_summary.get("build_id")),
        ("bundle_manifest_sha256", bundle_summary.get("manifest_sha256")),
        ("bundle_packs", bundle_counts.get("packs")),
        ("bundle_entries", bundle_counts.get("entries")),
        ("bundle_loose_entries", bundle_counts.get("loose_entries")),
        ("bundle_total_bytes", bundle_totals.get("total_bytes")),
        ("pkg_validate_ok_checks", report_pv.get("ok_checks")),
        ("pkg_validate_fail_checks", report_pv.get("fail_checks")),
        ("pkg_extract_checked_files", report_extract.get("checked_files")),
        ("pkg_extract_matched_files", report_extract.get("matched_files")),
        ("app_eboot_sha256", report_app.get("eboot_sha256")),
    ]
    if not single_file:
        checks.append(("split_chunk_bytes", split.get("chunk_bytes")))
    for key, report_value in checks:
        want = None if report_value is None else str(report_value)
        v.check(f"build_info.{key}.match", values.get(key) == want,
                f"got {values.get(key)!r}, report {want!r}")
    if "elf_sha256" in values:
        want = report_app.get("elf_sha256")
        v.check("build_info.elf_sha256.match", values.get("elf_sha256") == want,
                f"got {values.get('elf_sha256')!r}, report {want!r}")
    if "app_fself" in values:
        v.check("build_info.app_fself.match",
                values.get("app_fself") == report_app.get("fself"),
                f"got {values.get('app_fself')!r}, report {report_app.get('fself')!r}")
    if "pkg_report_sha256" in values:
        # pkg_report_sha256 is the SHA-256 of package-report.json bytes, NOT
        # the PKG hash (the pre-fix canonical build-info wrongly stored the PKG
        # sha256 here; see fix11 / par02 P02-E M2).
        v.check("build_info.pkg_report_sha256.match",
                report_sha256 is not None and values.get("pkg_report_sha256") == report_sha256,
                f"got {values.get('pkg_report_sha256')!r}, package-report.json sha256 {report_sha256!r}")
    if "repo_commit_at_build" in values:
        rc = values.get("repo_commit_at_build") or ""
        v.check("build_info.repo_commit_at_build", bool(re.match(r"^[0-9a-f]{40}$", rc)),
                f"got {rc!r}, expected 40-hex declared commit")
    if "repo_tree_dirty" in values:
        v.check("build_info.repo_tree_dirty",
                values.get("repo_tree_dirty") in ("0", "false", "False"),
                f"got {values.get('repo_tree_dirty')!r}, expected 0/false")
    if "packaging_lock_sha256" in values:
        lock_sha = values.get("packaging_lock_sha256") or ""
        v.check("build_info.packaging_lock_sha256",
                bool(re.match(r"^[0-9a-f]{64}$", lock_sha)),
                f"got {lock_sha!r}, expected 64-hex lock digest")
        if "packaging_inputs_verified" in values:
            v.check("build_info.packaging_inputs_verified",
                    values.get("packaging_inputs_verified") == "true",
                    f"got {values.get('packaging_inputs_verified')!r}, expected 'true'")
    if "bundle_reference_verified" in report_ref:
        v.check("build_info.bundle_reference_label.match_ref",
                values.get("bundle_reference_label") == report_ref.get("reference_label"),
                f"got {values.get('bundle_reference_label')!r}, report {report_ref.get('reference_label')!r}")
    return values


def _validate_reproduce(
    v: Verifier,
    text: str,
    *,
    chunk_bytes: int | None,
    single_file: bool = False,
) -> dict[str, Any]:
    v.check("reproduce.shebang", text.startswith("#!"), "missing shell shebang")
    v.check("reproduce.nonempty", len(text.encode("utf-8", errors="replace")) >= 64,
            f"bytes={len(text.encode('utf-8', errors='replace'))}")
    v.check("reproduce.reference_script",
            bool(re.search(r"build-ps4-full-package\.sh|package_full\.py", text)),
            "does not reference build-ps4-full-package.sh/package_full.py")
    active_lines = [
        line for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    host_lines = [
        line for line in active_lines
        if re.search(r"(?<![A-Za-z0-9_])[A-Za-z]:[\\/]", line)
    ]
    v.check("reproduce.no_build_host_paths", not host_lines,
            f"active lines embed drive-letter build-host paths: {host_lines[:3]!r}")
    commit_comment = re.search(r"^#\s*repo_commit_at_build='([^']*)'$", text, re.M)
    v.check("reproduce.full_mode",
            bool(re.search(r"export\s+PS4_PACKAGE_MODE=['\"]?full['\"]?", text)),
            "missing PS4_PACKAGE_MODE=full")
    v.check("reproduce.not_dry_run",
            not bool(re.search(r"export\s+PS4_PACKAGE_DRY_RUN=['\"]?1['\"]?", text)),
            "script sets PS4_PACKAGE_DRY_RUN=1")
    if single_file:
        v.check("reproduce.split_disabled",
                bool(re.search(r"export\s+PS4_SPLIT_RELEASE=['\"]?0['\"]?", text))
                and not bool(re.search(r"export\s+PS4_SPLIT_RELEASE=['\"]?1['\"]?", text)),
                "single-file reproduce.sh must pin PS4_SPLIT_RELEASE=0 (not 1)")
        repo_commit = re.search(r"^#\s*repo_commit_at_build='([0-9a-f]{40})'$", text, re.M)
        v.check("reproduce.repo_commit_recorded", bool(repo_commit),
                "single-file reproduce.sh must record 40-hex repo_commit_at_build")
        match = re.search(r"export\s+PS4_SPLIT_CHUNK_BYTES=['\"]?(\d+)['\"]?", text)
        if chunk_bytes is not None:
            v.check("reproduce.chunk_matches_manifest",
                    bool(match) and int(match.group(1)) == chunk_bytes,
                    f"script chunk={match.group(1) if match else None!r}, manifest chunk={chunk_bytes}")
        return {
            "bytes": len(text.encode("utf-8", errors="replace")),
            "chunk": int(match.group(1)) if match else None,
            "repo_commit": repo_commit.group(1) if repo_commit else None,
            "single_file": True,
        }
    v.check("reproduce.split_enabled",
            bool(re.search(r"export\s+PS4_SPLIT_RELEASE=['\"]?1['\"]?", text)),
            "missing PS4_SPLIT_RELEASE=1")
    match = re.search(r"export\s+PS4_SPLIT_CHUNK_BYTES=['\"]?(\d+)['\"]?", text)
    v.check("reproduce.chunk_matches_manifest",
            bool(match) and int(match.group(1)) == chunk_bytes,
            f"script chunk={match.group(1) if match else None!r}, manifest chunk={chunk_bytes}")
    return {
        "bytes": len(text.encode("utf-8", errors="replace")),
        "chunk": int(match.group(1)) if match else None,
        "repo_commit": commit_comment.group(1) if commit_comment else None,
    }


def _validate_provenance(
    v: Verifier,
    build_info: dict[str, str],
    reproduce_text: str,
    reproduce_summary: dict[str, Any],
) -> None:
    """Cross-check declared source/input provenance between build-info and reproduce.sh."""
    if not build_info or not reproduce_text:
        return
    bi_commit = build_info.get("repo_commit_at_build")
    rep_commit = reproduce_summary.get("repo_commit")
    if bi_commit:
        v.check("provenance.reproduce_repo_commit",
                bool(rep_commit and re.match(r"^[0-9a-f]{40}$", rep_commit)),
                "reproduce.sh must record 40-hex '# repo_commit_at_build=<commit>' matching build-info")
    if bi_commit and rep_commit:
        v.check("provenance.repo_commit_match", bi_commit == rep_commit,
                f"build-info repo_commit_at_build={bi_commit!r}, reproduce.sh={rep_commit!r}")
    lock_path = build_info.get("packaging_lock")
    if lock_path:
        lock_ok = bool(re.search(
            r"export\s+PS4_PACKAGING_LOCK=['\"]?" + re.escape(lock_path) + r"['\"]?",
            reproduce_text,
        ))
        v.check("provenance.reproduce_packaging_lock", lock_ok,
                f"reproduce.sh does not export PS4_PACKAGING_LOCK={lock_path!r}")
    inputs = build_info.get("packaging_input_origin_inputs")
    if inputs and inputs.isdigit() and int(inputs) > 0:
        uses_inputs = bool(re.search(r"PS4_INPUTS_ROOT[:=?]", reproduce_text))
        v.check("provenance.reproduce_inputs_root", uses_inputs,
                "build-info declares external inputs but reproduce.sh does not require PS4_INPUTS_ROOT")
    gnm = build_info.get("render_ps4_gnm")
    if gnm == "ON":
        gnm_ok = bool(re.search(r"export\s+PS4_RENDER_PS4_GNM=['\"]?ON['\"]?", reproduce_text))
        v.check("provenance.reproduce_render_gnm", gnm_ok,
                "build-info render_ps4_gnm=ON but reproduce.sh does not export PS4_RENDER_PS4_GNM=ON")
    openh264 = build_info.get("video_enable_openh264")
    if openh264 == "ON":
        oh_ok = bool(re.search(r"export\s+PS4_VIDEO_ENABLE_OPENH264=['\"]?ON['\"]?", reproduce_text))
        v.check("provenance.reproduce_openh264", oh_ok,
                "build-info video_enable_openh264=ON but reproduce.sh does not export PS4_VIDEO_ENABLE_OPENH264=ON")


def verify_reference_dir(
    v: Verifier,
    reference_dir: Path,
    *,
    expected_label: str,
    expected_bundle_packs: int | None,
    expected_bundle_entries: int | None,
    expected_bundle_loose: int | None,
    expected_bundle_pack_bytes: int | None,
    expected_bundle_loose_bytes: int | None,
    expected_bundle_total_bytes: int | None,
    report_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Independently verify a versioned bundle-v2 reference metadata directory."""
    out: dict[str, Any] = {}
    if not reference_dir.is_dir():
        v.check("reference.dir.exists", False, f"not a directory: {reference_dir}")
        return out
    ref_path = reference_dir / "reference.json"
    ref = _load_json(v, ref_path, "reference")
    if ref is None:
        return out
    out["reference_dir"] = str(reference_dir)
    out["reference_file_sha256"] = sha256_file(ref_path)
    v.check("reference.schema", ref.get("schema") == REFERENCE_SCHEMA,
            f"got {ref.get('schema')!r}")
    v.check("reference.label", ref.get("label") == expected_label,
            f"got {ref.get('label')!r}, expected {expected_label!r}")
    build_id = ref.get("build_id")
    v.check("reference.build_id", isinstance(build_id, str) and bool(build_id),
            f"got {build_id!r}")
    files = ref.get("files") if isinstance(ref.get("files"), dict) else {}
    v.check("reference.files.keys", set(files) == set(REFERENCE_FILES),
            f"got {sorted(files)}, expected {sorted(REFERENCE_FILES)}")
    computed_hashes: dict[str, str] = {}
    computed_sizes: dict[str, int] = {}
    for name in REFERENCE_FILES:
        rec = files.get(name) if isinstance(files.get(name), dict) else {}
        size = rec.get("bytes")
        digest = rec.get("sha256")
        path = reference_dir / name
        valid = _is_int(size) and size > 0 and _is_hash(digest) and path.is_file()
        if path.is_file():
            actual_size = path.stat().st_size
            actual_hash = sha256_file(path)
            computed_sizes[name] = actual_size
            computed_hashes[name] = actual_hash
            valid = valid and actual_size == size and actual_hash == digest
        v.check(f"reference.files.{name}", valid,
                f"declared bytes={size!r} sha256={digest!r}, actual bytes={computed_sizes.get(name)!r} sha256={computed_hashes.get(name)!r}")
    actual_names = {entry.name for entry in reference_dir.iterdir()}
    expected_names = set(REFERENCE_FILES) | {"reference.json"}
    extras = sorted(actual_names - expected_names)
    missing = sorted(expected_names - actual_names)
    subdirs = [entry.name for entry in reference_dir.iterdir() if entry.is_dir()]
    v.check("reference.dir.contents", not extras and not missing and not subdirs,
            f"extras={extras} missing={missing} subdirs={subdirs}")

    counts = ref.get("counts") if isinstance(ref.get("counts"), dict) else {}
    totals = ref.get("totals") if isinstance(ref.get("totals"), dict) else {}
    ref_counts: dict[str, int] = {}
    for key in ("packs", "entries", "loose_entries"):
        value = counts.get(key)
        if not _is_int(value) or value < 0:
            v.check(f"reference.counts.{key}", False, f"invalid {value!r}")
            ref_counts[key] = -1
        else:
            ref_counts[key] = value
    v.check("reference.counts.relation",
            ref_counts["loose_entries"] >= 0 and ref_counts["entries"] >= ref_counts["loose_entries"],
            f"counts={ref_counts}")
    ref_totals: dict[str, int] = {}
    for key in ("pack_bytes", "loose_bytes", "total_bytes"):
        value = totals.get(key)
        if not _is_int(value) or value < 0:
            v.check(f"reference.totals.{key}", False, f"invalid {value!r}")
            ref_totals[key] = -1
        else:
            ref_totals[key] = value
    v.check("reference.totals.relation",
            ref_totals["pack_bytes"] >= 0 and ref_totals["loose_bytes"] >= 0
            and ref_totals["pack_bytes"] + ref_totals["loose_bytes"] == ref_totals["total_bytes"],
            f"totals={ref_totals}")
    for name, actual, expected in (
        ("packs", ref_counts["packs"], expected_bundle_packs),
        ("entries", ref_counts["entries"], expected_bundle_entries),
        ("loose_entries", ref_counts["loose_entries"], expected_bundle_loose),
        ("pack_bytes", ref_totals["pack_bytes"], expected_bundle_pack_bytes),
        ("loose_bytes", ref_totals["loose_bytes"], expected_bundle_loose_bytes),
        ("total_bytes", ref_totals["total_bytes"], expected_bundle_total_bytes),
    ):
        if expected is not None:
            v.check(f"reference.expected.{name}", actual == expected,
                    f"got {actual}, expected {expected}")

    # Manifest cross-check.
    manifest_path = reference_dir / "manifest.json"
    manifest = _load_json(v, manifest_path, "reference.manifest")
    pack_map: dict[str, tuple[int, str]] = {}
    loose_map: dict[str, tuple[int, str]] = {}
    if isinstance(manifest, dict):
        v.check("reference.manifest.schema", manifest.get("schema") == MANIFEST_SCHEMA,
                f"got {manifest.get('schema')!r}")
        v.check("reference.manifest.asset_root", manifest.get("asset_root") == "/app0/assets",
                f"got {manifest.get('asset_root')!r}")
        v.check("reference.manifest.build_id", manifest.get("build_id") == build_id,
                f"got {manifest.get('build_id')!r}, reference {build_id!r}")
        packs = manifest.get("packs") if isinstance(manifest.get("packs"), list) else []
        entries = manifest.get("entries") if isinstance(manifest.get("entries"), list) else []
        pack_ids: set[str] = set()
        packs_ok = True
        pack_bytes_calc = 0
        for idx, pack in enumerate(packs):
            if not isinstance(pack, dict):
                packs_ok = False
                continue
            pid = pack.get("id")
            rel = pack.get("path")
            size = pack.get("bytes")
            digest = pack.get("sha256")
            if (
                not isinstance(pid, str) or not pid or pid in pack_ids
                or not _is_safe_rel_path(rel) or not _is_int(size) or size < 0
                or not _is_hash(digest)
            ):
                v.check(f"reference.manifest.pack-{idx}", False, f"invalid pack {pack!r}")
                packs_ok = False
                continue
            pack_ids.add(pid)
            pack_map[rel] = (size, digest)
            pack_bytes_calc += size
        v.check("reference.manifest.packs", packs_ok and bool(packs) and len(pack_map) == len(packs),
                f"packs={len(packs)} valid={len(pack_map)}")
        entries_ok = True
        loose_count = 0
        loose_bytes_calc = 0
        seen_paths: set[str] = set()
        for idx, entry in enumerate(entries):
            if not isinstance(entry, dict):
                v.check(f"reference.manifest.entry-{idx}", False, f"invalid entry {entry!r}")
                entries_ok = False
                continue
            rel = entry.get("path")
            storage = entry.get("storage")
            if not _is_safe_rel_path(rel) or rel in seen_paths:
                v.check(f"reference.manifest.entry-{idx}", False, f"invalid/duplicate path {rel!r}")
                entries_ok = False
                continue
            seen_paths.add(rel)
            if storage == "pack":
                if entry.get("pack") not in pack_ids:
                    v.check(f"reference.manifest.entry-{idx}", False,
                            f"entry {rel!r} references unknown pack {entry.get('pack')!r}")
                    entries_ok = False
            elif storage == "loose":
                size = entry.get("size")
                digest = entry.get("sha256")
                if not _is_int(size) or size < 0 or not _is_hash(digest):
                    v.check(f"reference.manifest.entry-{idx}", False,
                            f"loose entry {rel!r} invalid size/sha")
                    entries_ok = False
                    continue
                loose_count += 1
                loose_bytes_calc += size
                loose_map[rel] = (size, digest)
            else:
                v.check(f"reference.manifest.entry-{idx}", False,
                        f"entry {rel!r} unsupported storage {storage!r}")
                entries_ok = False
        v.check("reference.manifest.entries",
                entries_ok and bool(entries) and len(seen_paths) == len(entries),
                f"entries={len(entries)} valid_paths={len(seen_paths)}")
        v.check("reference.manifest.counts",
                len(packs) == ref_counts["packs"] and len(entries) == ref_counts["entries"]
                and loose_count == ref_counts["loose_entries"],
                f"manifest packs={len(packs)} entries={len(entries)} loose={loose_count}; "
                f"reference={ref_counts}")
        v.check("reference.manifest.totals",
                pack_bytes_calc == ref_totals["pack_bytes"]
                and loose_bytes_calc == ref_totals["loose_bytes"]
                and pack_bytes_calc + loose_bytes_calc == ref_totals["total_bytes"],
                f"manifest pack={pack_bytes_calc} loose={loose_bytes_calc}; reference={ref_totals}")

    # SHA256SUMS cross-check.
    sums = _parse_reference_sums(v, reference_dir / "SHA256SUMS", "reference.SHA256SUMS")
    expected_payload: dict[str, str] = {}
    expected_payload_sizes: dict[str, int] = {}
    if pack_map or loose_map:
        expected_payload["manifest.json"] = computed_hashes.get("manifest.json", "")
        expected_payload_sizes["manifest.json"] = computed_sizes.get("manifest.json", 0)
        for path, (size, digest) in {**pack_map, **loose_map}.items():
            expected_payload[path] = digest
            expected_payload_sizes[path] = size
    if sums is not None:
        v.check("reference.SHA256SUMS.coverage", set(sums) == set(expected_payload),
                f"extra={sorted(set(sums) - set(expected_payload))[:5]} missing={sorted(set(expected_payload) - set(sums))[:5]}")
        mismatched = [name for name, digest in expected_payload.items() if sums.get(name) != digest]
        v.check("reference.SHA256SUMS.hashes", not mismatched,
                f"mismatched entries: {mismatched[:5]}")

    # sha256_index.json cross-check.
    index = _load_json(v, reference_dir / "sha256_index.json", "reference.index")
    if isinstance(index, dict):
        v.check("reference.index.algorithm", index.get("algorithm") == "sha256",
                f"got {index.get('algorithm')!r}")
        index_files = index.get("files") if isinstance(index.get("files"), list) else []
        index_map: dict[str, tuple[int, str]] = {}
        index_ok = True
        for idx, rec in enumerate(index_files):
            if not isinstance(rec, dict):
                index_ok = False
                continue
            path = rec.get("path")
            size = rec.get("bytes")
            digest = rec.get("sha256")
            if not _is_safe_rel_path(path) or not _is_int(size) or size < 0 or not _is_hash(digest):
                v.check(f"reference.index.file-{idx}", False, f"invalid record {rec!r}")
                index_ok = False
                continue
            if path in index_map:
                v.check(f"reference.index.file-{idx}", False, f"duplicate path {path!r}")
                index_ok = False
                continue
            index_map[path] = (size, digest)
        v.check("reference.index.files", index_ok and set(index_map) == set(expected_payload),
                f"entries={len(index_map)} expected={len(expected_payload)}")
        mismatch = [
            path for path, digest in expected_payload.items()
            if index_map.get(path) != (expected_payload_sizes.get(path), digest)
        ]
        v.check("reference.index.values", not mismatch, f"mismatched: {mismatch[:5]}")

    # bundle_lock.json cross-check.
    lock = _load_json(v, reference_dir / "bundle_lock.json", "reference.lock")
    if isinstance(lock, dict):
        v.check("reference.lock.schema", lock.get("schema") == LOCK_SCHEMA,
                f"got {lock.get('schema')!r}")
        v.check("reference.lock.build_id", lock.get("build_id") == build_id,
                f"got {lock.get('build_id')!r}")
        v.check("reference.lock.complete", lock.get("complete") is True,
                f"got {lock.get('complete')!r}")
        gaps = lock.get("gaps") if isinstance(lock.get("gaps"), dict) else {}
        v.check("reference.lock.gaps", not gaps.get("missing_fragments"),
                f"gaps={gaps!r}")
        for key, meta_file in (
            ("manifest", "manifest.json"),
            ("sha256_index", "sha256_index.json"),
            ("sha256sums", "SHA256SUMS"),
        ):
            rec = lock.get(key) if isinstance(lock.get(key), dict) else {}
            v.check(f"reference.lock.{key}.sha256",
                    rec.get("sha256") == computed_hashes.get(meta_file)
                    and rec.get("bytes") == computed_sizes.get(meta_file),
                    f"lock={rec!r} actual bytes={computed_sizes.get(meta_file)!r} sha={computed_hashes.get(meta_file)!r}")
        lock_totals = lock.get("totals") if isinstance(lock.get("totals"), dict) else {}
        expected_lock_totals = {
            "packs": ref_counts["packs"],
            "entries_total": ref_counts["entries"],
            "entries_loose": ref_counts["loose_entries"],
            "entries_packed": ref_counts["entries"] - ref_counts["loose_entries"],
            "pack_bytes": ref_totals["pack_bytes"],
            "loose_bytes": ref_totals["loose_bytes"],
            "total_bytes": ref_totals["total_bytes"],
        }
        bad = {k: (lock_totals.get(k), v) for k, v in expected_lock_totals.items() if lock_totals.get(k) != v}
        v.check("reference.lock.totals", not bad, f"mismatches={bad}")
        v.check("reference.lock.budget", lock_totals.get("budget_compliant") is True,
                f"budget_compliant={lock_totals.get('budget_compliant')!r}")
        if "verification_passed" in lock:
            v.check("reference.lock.verification_passed", lock.get("verification_passed") is True,
                    f"got {lock.get('verification_passed')!r}")

    # Cross-check against the package report when both are supplied.
    if report_summary:
        rbundle = report_summary.get("bundle", {})
        rcounts = rbundle.get("counts", {})
        rtotals = rbundle.get("totals", {})
        rref = rbundle.get("reference", {})
        v.check("reference.cross.label", rref.get("reference_label") == ref.get("label"),
                f"report={rref.get('reference_label')!r} reference={ref.get('label')!r}")
        v.check("reference.cross.build_id", rbundle.get("build_id") == build_id,
                f"report={rbundle.get('build_id')!r} reference={build_id!r}")
        v.check("reference.cross.manifest_sha256",
                rbundle.get("manifest_sha256") == computed_hashes.get("manifest.json"),
                f"report={rbundle.get('manifest_sha256')!r} actual={computed_hashes.get('manifest.json')!r}")
        v.check("reference.cross.counts",
                rcounts.get("packs") == ref_counts["packs"]
                and rcounts.get("entries") == ref_counts["entries"]
                and rcounts.get("loose_entries") == ref_counts["loose_entries"],
                f"report={rcounts!r} reference={ref_counts!r}")
        v.check("reference.cross.totals",
                rtotals.get("pack_bytes") == ref_totals["pack_bytes"]
                and rtotals.get("loose_bytes") == ref_totals["loose_bytes"]
                and rtotals.get("total_bytes") == ref_totals["total_bytes"],
                f"report={rtotals!r} reference={ref_totals!r}")
        v.check("reference.cross.reference_file_sha256",
                rref.get("reference_file_sha256") == out["reference_file_sha256"],
                f"report={rref.get('reference_file_sha256')!r} actual={out['reference_file_sha256']!r}")

    out.update({
        "label": ref.get("label"),
        "build_id": build_id,
        "counts": ref_counts,
        "totals": ref_totals,
        "files": {
            name: {"bytes": computed_sizes.get(name), "sha256": computed_hashes.get(name)}
            for name in REFERENCE_FILES
        },
    })
    return out


def verify_release_single(
    release_dir: Path,
    *,
    expected_sha256: str | None = None,
    expected_bytes: int | None = None,
    expected_label: str = DEFAULT_LABEL,
    expected_bundle_packs: int | None = None,
    expected_bundle_entries: int | None = None,
    expected_bundle_loose: int | None = None,
    expected_bundle_pack_bytes: int | None = None,
    expected_bundle_loose_bytes: int | None = None,
    expected_bundle_total_bytes: int | None = None,
    expected_pkg_validate_ok_min: int = MIN_PKG_VALIDATE_OK,
    full_pkg: Path | None = None,
    reference_dir: Path | None = None,
    require_reproduce: bool = True,
) -> dict[str, Any]:
    """Verify a single-file release directory (ONE full .pkg, no split parts)."""
    v = Verifier()
    result: dict[str, Any] = {
        "schema": RESULT_SCHEMA,
        "generated_utc": utc_now(),
        "mode": "release",
        "tool": "tools/ps4/release_gate/verify_p30_release.py",
        "release_layout": "single-file",
        "release_dir": str(release_dir),
        "reference_dir": str(reference_dir) if reference_dir else None,
        "full_pkg": str(full_pkg) if full_pkg else None,
        "expected": {
            "sha256": expected_sha256,
            "bytes": expected_bytes,
            "reference_label": expected_label,
            "bundle_packs": expected_bundle_packs,
            "bundle_entries": expected_bundle_entries,
            "bundle_loose_entries": expected_bundle_loose,
            "bundle_pack_bytes": expected_bundle_pack_bytes,
            "bundle_loose_bytes": expected_bundle_loose_bytes,
            "bundle_total_bytes": expected_bundle_total_bytes,
            "pkg_validate_ok_min": expected_pkg_validate_ok_min,
        },
    }

    if not release_dir.is_dir():
        v.check("release.dir.exists", False, f"not a directory: {release_dir}")
        return _finish(result, v)

    manifest_path = release_dir / MANIFEST_NAME
    manifest = _load_json(v, manifest_path, "manifest")
    if manifest is None:
        return _finish(result, v)
    v.check("manifest.schema", manifest.get("schema") == SINGLE_RELEASE_SCHEMA,
            f"got {manifest.get('schema')!r}, expected {SINGLE_RELEASE_SCHEMA!r}")
    split_meta = manifest.get("split") if isinstance(manifest.get("split"), dict) else {}
    parts_meta = manifest.get("parts")
    v.check("manifest.single.no_split_parts",
            parts_meta in (None, [])
            and not split_meta.get("part_count")
            and not split_meta.get("parts_detail"),
            f"parts={parts_meta!r} split={split_meta!r} (single-file manifest must not describe split parts)")

    package = manifest.get("package") if isinstance(manifest.get("package"), dict) else {}
    pkg_name = package.get("name")
    pkg_bytes = package.get("bytes")
    pkg_sha = package.get("sha256")
    pkg_magic = package.get("magic")
    name_ok = _is_safe_name(pkg_name) and isinstance(pkg_name, str) and pkg_name.endswith(".pkg")
    v.check("manifest.package.name", name_ok, f"got {pkg_name!r}")
    v.check("manifest.package.bytes", _is_int(pkg_bytes) and pkg_bytes > 0, f"got {pkg_bytes!r}")
    v.check("manifest.package.sha256", _is_hash(pkg_sha), f"got {pkg_sha!r}")
    v.check("manifest.package.magic", pkg_magic == PKG_MAGIC_HEX,
            f"got {pkg_magic!r}, expected {PKG_MAGIC_HEX!r}")
    if expected_sha256 is not None:
        v.check("manifest.expected.sha256", pkg_sha == expected_sha256,
                f"got {pkg_sha!r}, expected {expected_sha256!r}")
    if expected_bytes is not None:
        v.check("manifest.expected.bytes", pkg_bytes == expected_bytes,
                f"got {pkg_bytes!r}, expected {expected_bytes!r}")

    # Shipped metadata files.
    files = manifest.get("files") if isinstance(manifest.get("files"), list) else []
    file_records: list[dict[str, Any]] = []
    seen_files: set[str] = set()
    files_valid = True
    for idx, rec in enumerate(files):
        if not isinstance(rec, dict):
            v.check(f"manifest.file-{idx}", False, f"not an object: {rec!r}")
            files_valid = False
            continue
        fname = rec.get("name")
        fbytes = rec.get("bytes")
        fsha = rec.get("sha256")
        valid = (
            _is_safe_name(fname)
            and fname not in seen_files
            and fname not in (MANIFEST_NAME, SUMS_NAME)
            and not fname.endswith(".pkg")
            and ".part-" not in fname
            and _is_int(fbytes) and fbytes >= 0
            and _is_hash(fsha)
        )
        v.check(f"manifest.file-{idx}", valid,
                f"name={fname!r} bytes={fbytes!r} sha256={fsha!r}")
        if isinstance(fname, str):
            seen_files.add(fname)
        if valid:
            file_records.append({"name": fname, "bytes": fbytes, "sha256": fsha})
        else:
            files_valid = False
    required_files = list(REQUIRED_REPORT_FILES) + ([REPRODUCE_NAME] if require_reproduce else [])
    for req in required_files:
        v.check(f"manifest.required_file.{req}", req in seen_files,
                f"required shipped file missing from manifest.files: {req}")
    v.check("manifest.files.valid", files_valid, f"valid={len(file_records)} listed={len(files)}")

    # Exact directory contents: one .pkg + metadata + sums + manifest, nothing else.
    expected_names = {MANIFEST_NAME, SUMS_NAME}
    if name_ok:
        expected_names.add(pkg_name)
    expected_names.update(rec["name"] for rec in file_records)
    actual_entries = list(release_dir.iterdir())
    subdirs = sorted(entry.name for entry in actual_entries if entry.is_dir())
    actual_files = {entry.name for entry in actual_entries if entry.is_file()}
    extras = sorted(actual_files - expected_names)
    missing = sorted(expected_names - actual_files)
    other = sorted(entry.name for entry in actual_entries if not entry.is_file() and not entry.is_dir())
    v.check("release.dir.contents", not extras and not missing and not subdirs and not other,
            f"extras={extras} missing={missing} subdirs={subdirs} other={other}")

    # Stream-hash the single full PKG.
    pkg_path = release_dir / pkg_name if name_ok else None
    actual_total = 0
    actual_hash: str | None = None
    magic_ok = False
    if pkg_path is not None and pkg_path.is_file():
        digest = hashlib.sha256()
        actual_total = pkg_path.stat().st_size
        with pkg_path.open("rb") as handle:
            first = handle.read(4)
            digest.update(first)
            magic_ok = first == PKG_MAGIC_BYTES
            while True:
                block = handle.read(READ_BLOCK)
                if not block:
                    break
                digest.update(block)
        actual_hash = digest.hexdigest()
        v.check("package.exists", True, str(pkg_path))
    else:
        v.check("package.exists", False, f"missing single package file: {pkg_path}")
    v.check("package.bytes", actual_total == pkg_bytes,
            f"actual={actual_total}, manifest={pkg_bytes!r}")
    v.check("package.sha256", actual_hash == pkg_sha,
            f"actual={actual_hash!r}, manifest={pkg_sha!r}")
    v.check("package.magic", magic_ok,
            f"got={'7f434e54' if magic_ok else 'other'}, expected {PKG_MAGIC_HEX}")
    joined_sha = actual_hash
    if expected_sha256 is not None:
        v.check("package.expected.sha256", actual_hash == expected_sha256,
                f"actual={actual_hash!r}, expected={expected_sha256!r}")
    if expected_bytes is not None:
        v.check("package.expected.bytes", actual_total == expected_bytes,
                f"actual={actual_total}, expected={expected_bytes}")

    # Shipped metadata file hashes.
    file_actual: dict[str, dict[str, Any]] = {}
    for rec in file_records:
        path = release_dir / rec["name"]
        if not path.is_file():
            v.check(f"file.{rec['name']}.exists", False, f"missing file: {path}")
            continue
        actual_size = path.stat().st_size
        actual_file_hash = sha256_file(path)
        file_actual[rec["name"]] = {"bytes": actual_size, "sha256": actual_file_hash}
        v.check(f"file.{rec['name']}.size", actual_size == rec["bytes"],
                f"actual={actual_size}, manifest={rec['bytes']}")
        v.check(f"file.{rec['name']}.sha256", actual_file_hash == rec["sha256"],
                f"actual={actual_file_hash}, manifest={rec['sha256']}")

    # SHA256SUMS.txt coverage + hashes.
    sums_entries, full_pkg_comment = _parse_release_sums(v, release_dir / SUMS_NAME, "sums")
    manifest_actual_sha = sha256_file(manifest_path) if manifest_path.is_file() else None
    if sums_entries is not None:
        expected_sums: dict[str, str] = {}
        if name_ok and _is_hash(pkg_sha):
            expected_sums[pkg_name] = pkg_sha
        for rec in file_records:
            expected_sums[rec["name"]] = rec["sha256"]
        if manifest_actual_sha is not None:
            expected_sums[MANIFEST_NAME] = manifest_actual_sha
        v.check("sums.coverage", set(sums_entries) == set(expected_sums),
                f"extra={sorted(set(sums_entries) - set(expected_sums))} "
                f"missing={sorted(set(expected_sums) - set(sums_entries))}")
        actual_hashes: dict[str, str] = {}
        if name_ok and actual_hash is not None:
            actual_hashes[pkg_name] = actual_hash
        for rec in file_records:
            if rec["name"] in file_actual:
                actual_hashes[rec["name"]] = file_actual[rec["name"]]["sha256"]
        if manifest_actual_sha is not None:
            actual_hashes[MANIFEST_NAME] = manifest_actual_sha
        wrong = {
            name: {"sums": digest, "actual": actual_hashes.get(name)}
            for name, digest in sums_entries.items()
            if name in expected_sums and digest != actual_hashes.get(name)
        }
        v.check("sums.hashes", not wrong, f"mismatches={wrong}")
        v.check("sums.comment.full_package_present", full_pkg_comment is not None,
                "single-file SHA256SUMS.txt must record the full_package comment")
        if full_pkg_comment is not None:
            match = FULL_PACKAGE_COMMENT_RE.search(full_pkg_comment)
            if match:
                v.check("sums.comment.full_package",
                        match.group("name") == pkg_name
                        and _is_int(pkg_bytes) and int(match.group("bytes")) == pkg_bytes
                        and match.group("sha").lower() == pkg_sha,
                        f"comment={full_pkg_comment!r}, manifest package={pkg_name} {pkg_bytes} {pkg_sha}")
            else:
                v.check("sums.comment.full_package", False,
                        f"malformed full_package comment: {full_pkg_comment!r}")

    # Required metadata parsing and validation.
    report_summary: dict[str, Any] = {}
    report_path = release_dir / "package-report.json"
    report = _load_json(v, report_path, "report") if report_path.is_file() else None
    if isinstance(report, dict):
        report_summary = _validate_package_report(
            v,
            report,
            package,
            expected_label=expected_label,
            expected_bundle_packs=expected_bundle_packs,
            expected_bundle_entries=expected_bundle_entries,
            expected_bundle_loose=expected_bundle_loose,
            expected_bundle_pack_bytes=expected_bundle_pack_bytes,
            expected_bundle_loose_bytes=expected_bundle_loose_bytes,
            expected_bundle_total_bytes=expected_bundle_total_bytes,
            expected_pkg_validate_ok_min=expected_pkg_validate_ok_min,
        )
    else:
        v.check("report.present", False, f"package-report.json missing or invalid: {report_path}")

    build_info_text = ""
    build_info_path = release_dir / "build-info.txt"
    if build_info_path.is_file():
        try:
            build_info_text = build_info_path.read_text(encoding="utf-8", errors="replace")
            v.check("build_info.nonempty", bool(build_info_text.strip()), str(build_info_path))
        except OSError as exc:
            v.check("build_info.read", False, str(exc))
    else:
        v.check("build_info.exists", False, f"missing file: {build_info_path}")
    build_info_values: dict[str, str] = {}
    report_file_sha = sha256_file(report_path) if report_path.is_file() else None
    if build_info_text and report_summary:
        build_info_values = _validate_build_info(
            v,
            build_info_text,
            package=package,
            manifest=manifest,
            report_summary=report_summary,
            expected_label=expected_label,
            single_file=True,
            report_sha256=report_file_sha,
        )

    reproduce_summary: dict[str, Any] = {}
    reproduce_text = ""
    reproduce_path = release_dir / REPRODUCE_NAME
    if require_reproduce:
        if reproduce_path.is_file():
            try:
                reproduce_text = reproduce_path.read_text(encoding="utf-8", errors="replace")
                reproduce_summary = _validate_reproduce(
                    v, reproduce_text, chunk_bytes=None, single_file=True)
            except OSError as exc:
                v.check("reproduce.read", False, str(exc))
        else:
            v.check("reproduce.exists", False, f"missing file: {reproduce_path}")
    _validate_provenance(v, build_info_values, reproduce_text, reproduce_summary)

    # Full PKG path: the single package itself unless caller points elsewhere.
    full_pkg_effective = full_pkg if full_pkg is not None else pkg_path
    if full_pkg_effective is not None:
        result["full_pkg"] = str(full_pkg_effective)
        if not full_pkg_effective.is_file():
            v.check("full_pkg.exists", False, f"missing file: {full_pkg_effective}")
        else:
            fp_size = full_pkg_effective.stat().st_size
            fp_hash = sha256_file(full_pkg_effective)
            with full_pkg_effective.open("rb") as handle:
                fp_magic = handle.read(4)
            v.check("full_pkg.bytes", fp_size == pkg_bytes,
                    f"actual={fp_size}, manifest={pkg_bytes!r}")
            v.check("full_pkg.sha256", fp_hash == pkg_sha,
                    f"actual={fp_hash}, manifest={pkg_sha!r}")
            v.check("full_pkg.magic", fp_magic == PKG_MAGIC_BYTES,
                    f"got {fp_magic.hex()!r}, expected {PKG_MAGIC_HEX!r}")

    # Optional reference metadata verification/cross-check.
    reference_summary: dict[str, Any] = {}
    if reference_dir is not None:
        reference_summary = verify_reference_dir(
            v,
            reference_dir,
            expected_label=expected_label,
            expected_bundle_packs=expected_bundle_packs,
            expected_bundle_entries=expected_bundle_entries,
            expected_bundle_loose=expected_bundle_loose,
            expected_bundle_pack_bytes=expected_bundle_pack_bytes,
            expected_bundle_loose_bytes=expected_bundle_loose_bytes,
            expected_bundle_total_bytes=expected_bundle_total_bytes,
            report_summary=report_summary,
        )

    result["summary"] = {
        "package": {
            "name": pkg_name,
            "bytes": pkg_bytes,
            "sha256": pkg_sha,
            "magic": pkg_magic,
        },
        "single_file": True,
        "split": {
            "mode": "single",
            "parts": 0,
            "part_count": 0,
            "chunk_bytes": None,
            "joined_bytes": actual_total,
            "joined_sha256": joined_sha,
            "parts_detail": [],
            "files": {
                rec["name"]: {
                    "manifest_bytes": rec["bytes"],
                    "actual_bytes": file_actual.get(rec["name"], {}).get("bytes"),
                    "manifest_sha256": rec["sha256"],
                    "actual_sha256": file_actual.get(rec["name"], {}).get("sha256"),
                }
                for rec in file_records
            },
            "manifest_sha256": manifest_actual_sha,
            "sums_entries": len(sums_entries) if sums_entries is not None else None,
        },
        "report": report_summary,
        "build_info": build_info_values,
        "reproduce": reproduce_summary,
        "reference": reference_summary,
    }
    return _finish(result, v)


def verify_release(
    release_dir: Path,
    *,
    expected_sha256: str | None = None,
    expected_bytes: int | None = None,
    expected_label: str = DEFAULT_LABEL,
    expected_bundle_packs: int | None = None,
    expected_bundle_entries: int | None = None,
    expected_bundle_loose: int | None = None,
    expected_bundle_pack_bytes: int | None = None,
    expected_bundle_loose_bytes: int | None = None,
    expected_bundle_total_bytes: int | None = None,
    expected_pkg_validate_ok_min: int = MIN_PKG_VALIDATE_OK,
    full_pkg: Path | None = None,
    reference_dir: Path | None = None,
    require_reproduce: bool = True,
) -> dict[str, Any]:
    manifest_probe = release_dir / MANIFEST_NAME
    if manifest_probe.is_file():
        try:
            peek = json.loads(manifest_probe.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            peek = None
        if isinstance(peek, dict) and peek.get("schema") == SINGLE_RELEASE_SCHEMA:
            return verify_release_single(
                release_dir,
                expected_sha256=expected_sha256,
                expected_bytes=expected_bytes,
                expected_label=expected_label,
                expected_bundle_packs=expected_bundle_packs,
                expected_bundle_entries=expected_bundle_entries,
                expected_bundle_loose=expected_bundle_loose,
                expected_bundle_pack_bytes=expected_bundle_pack_bytes,
                expected_bundle_loose_bytes=expected_bundle_loose_bytes,
                expected_bundle_total_bytes=expected_bundle_total_bytes,
                expected_pkg_validate_ok_min=expected_pkg_validate_ok_min,
                full_pkg=full_pkg,
                reference_dir=reference_dir,
                require_reproduce=require_reproduce,
            )
    v = Verifier()
    result: dict[str, Any] = {
        "schema": RESULT_SCHEMA,
        "generated_utc": utc_now(),
        "mode": "release",
        "tool": "tools/ps4/release_gate/verify_p30_release.py",
        "release_dir": str(release_dir),
        "reference_dir": str(reference_dir) if reference_dir else None,
        "full_pkg": str(full_pkg) if full_pkg else None,
        "expected": {
            "sha256": expected_sha256,
            "bytes": expected_bytes,
            "reference_label": expected_label,
            "bundle_packs": expected_bundle_packs,
            "bundle_entries": expected_bundle_entries,
            "bundle_loose_entries": expected_bundle_loose,
            "bundle_pack_bytes": expected_bundle_pack_bytes,
            "bundle_loose_bytes": expected_bundle_loose_bytes,
            "bundle_total_bytes": expected_bundle_total_bytes,
            "pkg_validate_ok_min": expected_pkg_validate_ok_min,
        },
    }

    if not release_dir.is_dir():
        v.check("release.dir.exists", False, f"not a directory: {release_dir}")
        return _finish(result, v)

    manifest_path = release_dir / MANIFEST_NAME
    manifest = _load_json(v, manifest_path, "manifest")
    if manifest is None:
        return _finish(result, v)
    v.check("manifest.schema", manifest.get("schema") == RELEASE_SCHEMA,
            f"got {manifest.get('schema')!r}, expected {RELEASE_SCHEMA!r}")

    package = manifest.get("package") if isinstance(manifest.get("package"), dict) else {}
    pkg_name = package.get("name")
    pkg_bytes = package.get("bytes")
    pkg_sha = package.get("sha256")
    pkg_magic = package.get("magic")
    name_ok = _is_safe_name(pkg_name) and isinstance(pkg_name, str) and pkg_name.endswith(".pkg")
    v.check("manifest.package.name", name_ok, f"got {pkg_name!r}")
    v.check("manifest.package.bytes", _is_int(pkg_bytes) and pkg_bytes > 0, f"got {pkg_bytes!r}")
    v.check("manifest.package.sha256", _is_hash(pkg_sha), f"got {pkg_sha!r}")
    v.check("manifest.package.magic", pkg_magic == PKG_MAGIC_HEX,
            f"got {pkg_magic!r}, expected {PKG_MAGIC_HEX!r}")
    if expected_sha256 is not None:
        v.check("manifest.expected.sha256", pkg_sha == expected_sha256,
                f"got {pkg_sha!r}, expected {expected_sha256!r}")
    if expected_bytes is not None:
        v.check("manifest.expected.bytes", pkg_bytes == expected_bytes,
                f"got {pkg_bytes!r}, expected {expected_bytes!r}")

    split = manifest.get("split") if isinstance(manifest.get("split"), dict) else {}
    chunk_bytes = split.get("chunk_bytes")
    chunk_ok = _is_int(chunk_bytes) and 0 < chunk_bytes < MAX_ASSET_BYTES
    v.check("manifest.split.chunk_bytes", chunk_ok,
            f"got {chunk_bytes!r}, must be 0 < chunk < {MAX_ASSET_BYTES}")
    if "part_size_limit_bytes" in split:
        v.check("manifest.split.part_size_limit_bytes",
                split.get("part_size_limit_bytes") == MAX_ASSET_BYTES,
                f"got {split.get('part_size_limit_bytes')!r}")
    else:
        v.warn("manifest.split.part_size_limit_bytes", "field absent; verifier still enforces 2 GiB limit")

    parts = manifest.get("parts") if isinstance(manifest.get("parts"), list) else []
    v.check("manifest.parts.list", bool(parts), f"parts={len(parts)}")
    part_count = split.get("part_count")
    v.check("manifest.split.part_count", _is_int(part_count) and part_count == len(parts),
            f"part_count={part_count!r} parts={len(parts)}")

    # Normalize/check expected parts table.
    can_derive_parts = name_ok and _is_int(pkg_bytes) and pkg_bytes > 0 and chunk_ok
    expected_part_count = None
    if can_derive_parts:
        expected_part_count = (pkg_bytes + chunk_bytes - 1) // chunk_bytes
        v.check("manifest.split.part_count.formula", part_count == expected_part_count,
                f"part_count={part_count!r}, expected {expected_part_count} from bytes/chunk")
    part_records: list[dict[str, Any]] = []
    part_total = 0
    seen_parts: set[str] = set()
    parts_struct_ok = bool(parts)
    for idx, rec in enumerate(parts):
        if not isinstance(rec, dict):
            v.check(f"manifest.part-{idx}", False, f"not an object: {rec!r}")
            parts_struct_ok = False
            continue
        pname = rec.get("name")
        pbytes = rec.get("bytes")
        psha = rec.get("sha256")
        expected_name = expected_part_name(pkg_name, idx) if name_ok else None
        expected_size = None
        if can_derive_parts:
            remaining = pkg_bytes - idx * chunk_bytes
            expected_size = min(chunk_bytes, remaining)
            if expected_size <= 0:
                expected_size = None
        ok_name = _is_safe_name(pname) and pname not in seen_parts and (expected_name is None or pname == expected_name)
        ok_size = (
            _is_int(pbytes) and pbytes > 0 and pbytes <= chunk_bytes and pbytes < MAX_ASSET_BYTES
            and (expected_size is None or pbytes == expected_size)
        )
        ok_hash = _is_hash(psha)
        v.check(f"manifest.part-{idx}.record", ok_name and ok_size and ok_hash,
                f"name={pname!r} (expected {expected_name!r}) bytes={pbytes!r} "
                f"(expected {expected_size!r}, chunk={chunk_bytes!r}) sha256={psha!r}")
        if isinstance(pname, str):
            seen_parts.add(pname)
        if ok_name and ok_size and ok_hash:
            part_records.append({"name": pname, "bytes": pbytes, "sha256": psha})
            part_total += pbytes
        else:
            parts_struct_ok = False
            if _is_int(pbytes):
                part_total += pbytes
    v.check("manifest.parts.total_bytes", can_derive_parts and part_total == pkg_bytes,
            f"part total={part_total}, package.bytes={pkg_bytes!r}")
    if parts_struct_ok and part_records:
        max_part = max(rec["bytes"] for rec in part_records)
        if "max_part_bytes" in split:
            v.check("manifest.split.max_part_bytes", split.get("max_part_bytes") == max_part,
                    f"got {split.get('max_part_bytes')!r}, expected {max_part}")
        else:
            v.warn("manifest.split.max_part_bytes", "field absent")

    # Shipped metadata files.
    files = manifest.get("files") if isinstance(manifest.get("files"), list) else []
    file_records: list[dict[str, Any]] = []
    seen_files: set[str] = set()
    files_valid = True
    for idx, rec in enumerate(files):
        if not isinstance(rec, dict):
            v.check(f"manifest.file-{idx}", False, f"not an object: {rec!r}")
            files_valid = False
            continue
        fname = rec.get("name")
        fbytes = rec.get("bytes")
        fsha = rec.get("sha256")
        valid = (
            _is_safe_name(fname)
            and fname not in seen_files
            and fname not in (MANIFEST_NAME, SUMS_NAME)
            and not fname.endswith(".pkg")
            and ".part-" not in fname
            and _is_int(fbytes) and fbytes >= 0
            and _is_hash(fsha)
        )
        v.check(f"manifest.file-{idx}", valid,
                f"name={fname!r} bytes={fbytes!r} sha256={fsha!r}")
        if isinstance(fname, str):
            seen_files.add(fname)
        if valid:
            file_records.append({"name": fname, "bytes": fbytes, "sha256": fsha})
        else:
            files_valid = False
    required_files = list(REQUIRED_REPORT_FILES) + ([REPRODUCE_NAME] if require_reproduce else [])
    for req in required_files:
        v.check(f"manifest.required_file.{req}", req in seen_files,
                f"required shipped file missing from manifest.files: {req}")
    v.check("manifest.files.valid", files_valid, f"valid={len(file_records)} listed={len(files)}")

    # Exact directory contents.
    expected_names = {MANIFEST_NAME, SUMS_NAME}
    expected_names.update(rec["name"] for rec in part_records)
    expected_names.update(rec["name"] for rec in file_records)
    actual_entries = list(release_dir.iterdir())
    subdirs = sorted(entry.name for entry in actual_entries if entry.is_dir())
    actual_files = {entry.name for entry in actual_entries if entry.is_file()}
    extras = sorted(actual_files - expected_names)
    missing = sorted(expected_names - actual_files)
    other = sorted(entry.name for entry in actual_entries if not entry.is_file() and not entry.is_dir())
    v.check("release.dir.contents", not extras and not missing and not subdirs and not other,
            f"extras={extras} missing={missing} subdirs={subdirs} other={other}")

    # Stream-hash parts and concatenated PKG.
    combined = hashlib.sha256()
    actual_total = 0
    part_actual: dict[str, dict[str, Any]] = {}
    for idx, rec in enumerate(part_records):
        path = release_dir / rec["name"]
        if not path.is_file():
            v.check(f"part-{idx}.exists", False, f"missing part: {path}")
            continue
        actual_size = path.stat().st_size
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            while True:
                block = handle.read(READ_BLOCK)
                if not block:
                    break
                digest.update(block)
                combined.update(block)
        actual_hash = digest.hexdigest()
        actual_total += actual_size
        part_actual[rec["name"]] = {"bytes": actual_size, "sha256": actual_hash}
        v.check(f"part-{idx}.size", actual_size == rec["bytes"],
                f"{rec['name']}: actual={actual_size}, manifest={rec['bytes']}")
        v.check(f"part-{idx}.sha256", actual_hash == rec["sha256"],
                f"{rec['name']}: actual={actual_hash}, manifest={rec['sha256']}")
        v.check(f"part-{idx}.limit",
                actual_size > 0 and actual_size <= chunk_bytes and actual_size < MAX_ASSET_BYTES,
                f"{rec['name']}: size={actual_size}, chunk={chunk_bytes}, limit={MAX_ASSET_BYTES}")
        if idx == 0:
            with path.open("rb") as handle:
                magic = handle.read(4)
            v.check("part-0.pkg_magic", magic == PKG_MAGIC_BYTES,
                    f"got {magic.hex()!r}, expected {PKG_MAGIC_HEX!r}")
    joined_sha = combined.hexdigest() if part_actual else None
    v.check("joined.bytes", actual_total == pkg_bytes,
            f"joined={actual_total}, manifest={pkg_bytes!r}")
    v.check("joined.sha256", joined_sha == pkg_sha,
            f"joined={joined_sha!r}, manifest={pkg_sha!r}")
    if expected_sha256 is not None:
        v.check("joined.expected.sha256", joined_sha == expected_sha256,
                f"joined={joined_sha!r}, expected={expected_sha256!r}")
    if expected_bytes is not None:
        v.check("joined.expected.bytes", actual_total == expected_bytes,
                f"joined={actual_total}, expected={expected_bytes}")

    # Shipped metadata file hashes.
    file_actual: dict[str, dict[str, Any]] = {}
    for rec in file_records:
        path = release_dir / rec["name"]
        if not path.is_file():
            v.check(f"file.{rec['name']}.exists", False, f"missing file: {path}")
            continue
        actual_size = path.stat().st_size
        actual_hash = sha256_file(path)
        file_actual[rec["name"]] = {"bytes": actual_size, "sha256": actual_hash}
        v.check(f"file.{rec['name']}.size", actual_size == rec["bytes"],
                f"actual={actual_size}, manifest={rec['bytes']}")
        v.check(f"file.{rec['name']}.sha256", actual_hash == rec["sha256"],
                f"actual={actual_hash}, manifest={rec['sha256']}")

    # SHA256SUMS.txt coverage + hashes.
    sums_entries, full_pkg_comment = _parse_release_sums(v, release_dir / SUMS_NAME, "sums")
    manifest_actual_sha = sha256_file(manifest_path) if manifest_path.is_file() else None
    if sums_entries is not None:
        expected_sums: dict[str, str] = {}
        for rec in part_records:
            expected_sums[rec["name"]] = rec["sha256"]
        for rec in file_records:
            expected_sums[rec["name"]] = rec["sha256"]
        if manifest_actual_sha is not None:
            expected_sums[MANIFEST_NAME] = manifest_actual_sha
        v.check("sums.coverage", set(sums_entries) == set(expected_sums),
                f"extra={sorted(set(sums_entries) - set(expected_sums))} "
                f"missing={sorted(set(expected_sums) - set(sums_entries))}")
        actual_hashes: dict[str, str] = {}
        for rec in part_records:
            if rec["name"] in part_actual:
                actual_hashes[rec["name"]] = part_actual[rec["name"]]["sha256"]
        for rec in file_records:
            if rec["name"] in file_actual:
                actual_hashes[rec["name"]] = file_actual[rec["name"]]["sha256"]
        if manifest_actual_sha is not None:
            actual_hashes[MANIFEST_NAME] = manifest_actual_sha
        wrong = {
            name: {"sums": digest, "actual": actual_hashes.get(name)}
            for name, digest in sums_entries.items()
            if name in expected_sums and digest != actual_hashes.get(name)
        }
        v.check("sums.hashes", not wrong, f"mismatches={wrong}")
        if full_pkg_comment is not None:
            match = FULL_PACKAGE_COMMENT_RE.search(full_pkg_comment)
            if match:
                v.check("sums.comment.full_package",
                        match.group("name") == pkg_name
                        and _is_int(pkg_bytes) and int(match.group("bytes")) == pkg_bytes
                        and match.group("sha").lower() == pkg_sha,
                        f"comment={full_pkg_comment!r}, manifest package={pkg_name} {pkg_bytes} {pkg_sha}")
            else:
                v.check("sums.comment.full_package", False,
                        f"malformed full_package comment: {full_pkg_comment!r}")

    # Required metadata parsing and validation.
    report_summary: dict[str, Any] = {}
    report_path = release_dir / "package-report.json"
    report = _load_json(v, report_path, "report") if report_path.is_file() else None
    if isinstance(report, dict):
        report_summary = _validate_package_report(
            v,
            report,
            package,
            expected_label=expected_label,
            expected_bundle_packs=expected_bundle_packs,
            expected_bundle_entries=expected_bundle_entries,
            expected_bundle_loose=expected_bundle_loose,
            expected_bundle_pack_bytes=expected_bundle_pack_bytes,
            expected_bundle_loose_bytes=expected_bundle_loose_bytes,
            expected_bundle_total_bytes=expected_bundle_total_bytes,
            expected_pkg_validate_ok_min=expected_pkg_validate_ok_min,
        )
    else:
        v.check("report.present", False, f"package-report.json missing or invalid: {report_path}")

    build_info_text = ""
    build_info_path = release_dir / "build-info.txt"
    if build_info_path.is_file():
        try:
            build_info_text = build_info_path.read_text(encoding="utf-8", errors="replace")
            v.check("build_info.nonempty", bool(build_info_text.strip()), str(build_info_path))
        except OSError as exc:
            v.check("build_info.read", False, str(exc))
    else:
        v.check("build_info.exists", False, f"missing file: {build_info_path}")
    build_info_values: dict[str, str] = {}
    report_file_sha = sha256_file(report_path) if report_path.is_file() else None
    if build_info_text and report_summary and chunk_ok:
        build_info_values = _validate_build_info(
            v,
            build_info_text,
            package=package,
            manifest=manifest,
            report_summary=report_summary,
            expected_label=expected_label,
            report_sha256=report_file_sha,
        )

    reproduce_summary: dict[str, Any] = {}
    reproduce_text = ""
    reproduce_path = release_dir / REPRODUCE_NAME
    if require_reproduce:
        if reproduce_path.is_file():
            try:
                reproduce_text = reproduce_path.read_text(encoding="utf-8", errors="replace")
                if chunk_ok:
                    reproduce_summary = _validate_reproduce(v, reproduce_text, chunk_bytes=chunk_bytes)
                else:
                    v.check("reproduce.chunk_matches_manifest", False, "manifest chunk invalid")
            except OSError as exc:
                v.check("reproduce.read", False, str(exc))
        else:
            v.check("reproduce.exists", False, f"missing file: {reproduce_path}")
    _validate_provenance(v, build_info_values, reproduce_text, reproduce_summary)

    # Optional joined full PKG verification.
    if full_pkg is not None:
        if not full_pkg.is_file():
            v.check("full_pkg.exists", False, f"missing file: {full_pkg}")
        else:
            fp_size = full_pkg.stat().st_size
            fp_hash = sha256_file(full_pkg)
            with full_pkg.open("rb") as handle:
                fp_magic = handle.read(4)
            v.check("full_pkg.bytes", fp_size == pkg_bytes,
                    f"actual={fp_size}, manifest={pkg_bytes!r}")
            v.check("full_pkg.sha256", fp_hash == pkg_sha,
                    f"actual={fp_hash}, manifest={pkg_sha!r}")
            v.check("full_pkg.magic", fp_magic == PKG_MAGIC_BYTES,
                    f"got {fp_magic.hex()!r}, expected {PKG_MAGIC_HEX!r}")

    # Optional reference metadata verification/cross-check.
    reference_summary: dict[str, Any] = {}
    if reference_dir is not None:
        reference_summary = verify_reference_dir(
            v,
            reference_dir,
            expected_label=expected_label,
            expected_bundle_packs=expected_bundle_packs,
            expected_bundle_entries=expected_bundle_entries,
            expected_bundle_loose=expected_bundle_loose,
            expected_bundle_pack_bytes=expected_bundle_pack_bytes,
            expected_bundle_loose_bytes=expected_bundle_loose_bytes,
            expected_bundle_total_bytes=expected_bundle_total_bytes,
            report_summary=report_summary,
        )

    result["summary"] = {
        "package": {
            "name": pkg_name,
            "bytes": pkg_bytes,
            "sha256": pkg_sha,
            "magic": pkg_magic,
        },
        "split": {
            "parts": len(part_records),
            "part_count": part_count,
            "chunk_bytes": chunk_bytes,
            "joined_bytes": actual_total,
            "joined_sha256": joined_sha,
            "parts_detail": [
                {
                    "name": rec["name"],
                    "manifest_bytes": rec["bytes"],
                    "actual_bytes": part_actual.get(rec["name"], {}).get("bytes"),
                    "manifest_sha256": rec["sha256"],
                    "actual_sha256": part_actual.get(rec["name"], {}).get("sha256"),
                }
                for rec in part_records
            ],
            "files": {
                rec["name"]: {
                    "manifest_bytes": rec["bytes"],
                    "actual_bytes": file_actual.get(rec["name"], {}).get("bytes"),
                    "manifest_sha256": rec["sha256"],
                    "actual_sha256": file_actual.get(rec["name"], {}).get("sha256"),
                }
                for rec in file_records
            },
            "manifest_sha256": manifest_actual_sha,
            "sums_entries": len(sums_entries) if sums_entries is not None else None,
        },
        "report": report_summary,
        "build_info": build_info_values,
        "reproduce": reproduce_summary,
        "reference": reference_summary,
    }
    return _finish(result, v)


def verify_reference_only(
    reference_dir: Path,
    *,
    expected_label: str = DEFAULT_LABEL,
    expected_bundle_packs: int | None = None,
    expected_bundle_entries: int | None = None,
    expected_bundle_loose: int | None = None,
    expected_bundle_pack_bytes: int | None = None,
    expected_bundle_loose_bytes: int | None = None,
    expected_bundle_total_bytes: int | None = None,
) -> dict[str, Any]:
    v = Verifier()
    result: dict[str, Any] = {
        "schema": RESULT_SCHEMA,
        "generated_utc": utc_now(),
        "mode": "reference",
        "tool": "tools/ps4/release_gate/verify_p30_release.py",
        "release_dir": None,
        "reference_dir": str(reference_dir),
        "expected": {
            "reference_label": expected_label,
            "bundle_packs": expected_bundle_packs,
            "bundle_entries": expected_bundle_entries,
            "bundle_loose_entries": expected_bundle_loose,
            "bundle_pack_bytes": expected_bundle_pack_bytes,
            "bundle_loose_bytes": expected_bundle_loose_bytes,
            "bundle_total_bytes": expected_bundle_total_bytes,
        },
    }
    summary = verify_reference_dir(
        v,
        reference_dir,
        expected_label=expected_label,
        expected_bundle_packs=expected_bundle_packs,
        expected_bundle_entries=expected_bundle_entries,
        expected_bundle_loose=expected_bundle_loose,
        expected_bundle_pack_bytes=expected_bundle_pack_bytes,
        expected_bundle_loose_bytes=expected_bundle_loose_bytes,
        expected_bundle_total_bytes=expected_bundle_total_bytes,
        report_summary=None,
    )
    result["summary"] = {"reference": summary}
    return _finish(result, v)


def _finish(result: dict[str, Any], v: Verifier) -> dict[str, Any]:
    counts = v.counts()
    result.update({
        "ok": v.ok,
        "verdict": "PASS" if v.ok else "FAIL",
        "counts": counts,
        "errors": v.errors,
        "warnings": v.warnings,
        "checks": v.checks,
    })
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Independent fail-closed verifier for p30 wave-5 PS4 release artifacts "
            "(split release + package-report + build-info + reproduce.sh, and/or "
            "versioned bundle-v2 reference metadata)."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--release-dir", default=None, help="split release directory to verify")
    parser.add_argument("--reference-dir", default=None, help="optional bundle-v2 reference metadata directory")
    parser.add_argument("--full-pkg", default=None, help="optional joined full PKG path to verify against release")
    parser.add_argument("--expected-sha256", default=None, help="expected full PKG SHA-256 (e.g. recorded in p30 report)")
    parser.add_argument("--expected-bytes", type=int, default=None, help="expected full PKG byte size")
    parser.add_argument("--expected-label", default=DEFAULT_LABEL, help="expected versioned reference label")
    parser.add_argument("--expected-bundle-packs", type=int, default=None)
    parser.add_argument("--expected-bundle-entries", type=int, default=None)
    parser.add_argument("--expected-bundle-loose", type=int, default=None)
    parser.add_argument("--expected-bundle-pack-bytes", type=int, default=None)
    parser.add_argument("--expected-bundle-loose-bytes", type=int, default=None)
    parser.add_argument("--expected-bundle-total-bytes", type=int, default=None)
    parser.add_argument("--min-pkg-validate-ok", type=int, default=MIN_PKG_VALIDATE_OK)
    parser.add_argument("--no-require-reproduce", action="store_true",
                        help="do not require reproduce.sh in the split release (default: required)")
    parser.add_argument("--json-out", default=None, help="write machine-readable result JSON to this path")
    parser.add_argument("--json", action="store_true", help="print result JSON to stdout")
    parser.add_argument("--verbose", action="store_true", help="print failed check details")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.release_dir and not args.reference_dir:
        parser.error("at least one of --release-dir or --reference-dir is required")
    if args.full_pkg and not args.release_dir:
        parser.error("--full-pkg requires --release-dir")

    kwargs = dict(
        expected_label=args.expected_label,
        expected_bundle_packs=args.expected_bundle_packs,
        expected_bundle_entries=args.expected_bundle_entries,
        expected_bundle_loose=args.expected_bundle_loose,
        expected_bundle_pack_bytes=args.expected_bundle_pack_bytes,
        expected_bundle_loose_bytes=args.expected_bundle_loose_bytes,
        expected_bundle_total_bytes=args.expected_bundle_total_bytes,
    )
    if args.release_dir:
        result = verify_release(
            Path(args.release_dir),
            expected_sha256=args.expected_sha256,
            expected_bytes=args.expected_bytes,
            expected_pkg_validate_ok_min=args.min_pkg_validate_ok,
            full_pkg=Path(args.full_pkg) if args.full_pkg else None,
            reference_dir=Path(args.reference_dir) if args.reference_dir else None,
            require_reproduce=not args.no_require_reproduce,
            **kwargs,
        )
    else:
        result = verify_reference_only(Path(args.reference_dir), **kwargs)

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        counts = result["counts"]
        print(
            f"[p30-verify] {result['verdict']} mode={result['mode']} "
            f"checks={counts['passed']}/{counts['total']} failed={counts['failed']} "
            f"errors={len(result['errors'])} warnings={len(result['warnings'])}"
        )
        if args.verbose or not result["ok"]:
            for err in result["errors"]:
                print(f"[p30-verify] FAIL {err['check']}: {err['detail']}", file=sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
