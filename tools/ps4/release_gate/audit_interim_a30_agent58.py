#!/usr/bin/env python3
"""Independent fail-closed audit of agent-30's p93 interim TEST-ONLY FPKG.

This is NOT a release acceptance verifier.  It audits the interim
``TEST-INCOMPLETE-NOT-RELEASE`` FPKG assembled by agent-30 to prove the
runtime-complete packaging shape (318 staged extras: analysis/, data/, movies/,
shaders, prepared-movies manifest) that the final ``ps4-fake-pkg-v2.1`` release
must adopt, while explicitly pinning that the interim payload is NOT the final
release (its ELF is a48's p92 baseline ``d6942f9a``, not the integrated final
candidate ``be81fbd2``, and it is not published to GitHub).

Inputs are all local files:
  * split release directory (7 files: 2 parts + release-manifest.json +
    SHA256SUMS.txt + package-report.json + build-info.txt + reproduce.sh);
  * joined full PKG produced by ``scripts/ps4/release_split.py join``;
  * fresh ``PkgTool.Core pkg_extract`` tree (``<dir>/uroot``);
  * PkgTool ``pkg_validate`` / ``pkg_listentries`` logs;
  * agent-30's ``interim_runtime_staging_manifest.json``;
  * repo bundle-v2 reference ``analysis/bundle_v2/manifest.json``;
  * interim ELF file + local ``create-fself`` reproduction outputs.

Exit codes: 0 = every audit check passed (interim TEST-ONLY audit PASS),
1 = at least one check failed, 2 = usage / unreadable input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.agent58-interim-a30-audit/1"
TOOL = "tools/ps4/release_gate/audit_interim_a30_agent58.py"
SUBJECT_LABEL = "TEST-INCOMPLETE-NOT-RELEASE"

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PART_AA = PKG_NAME + ".part-aa"
PART_AB = PKG_NAME + ".part-ab"
RELEASE_FILES = {
    PART_AA,
    PART_AB,
    "release-manifest.json",
    "SHA256SUMS.txt",
    "package-report.json",
    "build-info.txt",
    "reproduce.sh",
}
CHUNK_BYTES = 1992294400
MAX_ASSET_BYTES = 2 * 1024 * 1024 * 1024
PKG_MAGIC_BYTES = b"\x7fCNT"
FSELF_MAGIC_BYTES = b"\x4f\x15\x3d\x1d"
ELF_MAGIC_BYTES = b"\x7fELF"

# Interim (agent-30 TEST-ONLY) identities.
INTERIM_PKG_SHA256 = "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191"
INTERIM_PKG_BYTES = 2783248384
INTERIM_ELF_SHA256 = "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35"
INTERIM_ELF_BYTES = 7950664
INTERIM_EBOOT_SHA256 = "7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f"
INTERIM_EBOOT_BYTES = 6372928
INTERIM_OELF_SHA256 = "8af1736d09c3d5a4cf3e6123feb78a37203aa186186d961f4bea66040d7c4607"
INTERIM_OELF_BYTES = 8180424
INTERIM_EMBEDDED_ELF_PATH = "C:/dgps4-a30/work/p93/interim_out/drunken_goddess.elf"
INTERIM_SOURCE_COMMIT = "6d4211a677f80b335d576c0be6a12a5e36df1bd3"
INTERIM_REPRO_COMMIT = "ff5790befac2ea1b86a73427115a0962c0cf34d8"

# Forbidden / distinct identities: the interim package must not be any of these.
V20_PKG_SHA256 = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"
V20_PKG_BYTES = 2574843904
V20_ELF_SHA256 = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
A51_FINAL_OUT_PKG_SHA256 = "50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e"
A51_FINAL_CAND_ELF_SHA256 = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"

# Bundle-v2 reference metadata (analysis/bundle_v2).
BUNDLE_LABEL = "bundle-uniform720-v2"
BUNDLE_BUILD_ID = "game-bundle-v2"
BUNDLE_MANIFEST_SHA256 = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
BUNDLE_LOCK_SHA256 = "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43"
BUNDLE_PACKS = 10
BUNDLE_ENTRIES = 2681
BUNDLE_LOOSE = 85
BUNDLE_PACK_BYTES = 2444803422
BUNDLE_LOOSE_BYTES = 118386369
BUNDLE_TOTAL_BYTES = 2563189791
BUDGET_BYTES = 2684354560
BUDGET_HEADROOM = 121164769
ATLAS_PAGES = 47
ATLAS_PAGE_BYTES = 1048576
ATLAS_TOTAL_BYTES = 49283072

PREPARED_MOVIES_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
PREPARED_MOVIES_BYTES = 165744
FONT_ATLAS_MANIFEST_SHA256 = "85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f"
UI_NAV_RULES_PATH = "analysis/ui/inputs/p44/ui_nav_rules.json"
UI_NAV_RULES_SHA256 = "493e71edfe2f0023e11ab3a450d67947857ae9179aba3ec418994c40a62fede5"
UI_NAV_RULES_BYTES = 34993
KEYSTONE_SHA256 = "d09eb8ab5f3b700164fc8ad85c54c2acbad71244e942aeedf7e3e7eb56408aac"
KEYSTONE_BYTES = 96

SHADERS = {
    "assets/shaders/clear.frag.sb": "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630",
    "assets/shaders/dg_2d.frag.sb": "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192",
    "assets/shaders/dg_2d.vert.sb": "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d",
    "assets/shaders/dg_scene3d.frag.sb": "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb",
    "assets/shaders/dg_scene3d.vert.sb": "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3",
    "assets/shaders/tri_static.frag.sb": "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f",
    "assets/shaders/tri_static.vert.sb": "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c",
}
SHADER_TOTAL_BYTES = 2052

BLOCKERS_NOT_RELEASE = [
    "NOT A RELEASE: interim TEST-ONLY FPKG (label TEST-INCOMPLETE-NOT-RELEASE); not uploaded to GitHub; not ps4-fake-pkg-v2.1.",
    "Embedded ELF d6942f9a... is a48's p92 baseline, NOT the final integrated candidate be81fbd2...; final v2.1 must embed be81fbd2.",
    "reproduce.sh repo_commit_at_build=ff5790be... lacks the 5 p28 GNM files; final tag target must include them so be81fbd2 is reproducible.",
    "The --extra-file-list + analysis/data staging patch exists only on agent-30's work-dir copy; it must be merged into the owner packaging branch before final v2.1.",
    "Owner a51 must replace the existing draft-release asset (422 already_exists) and publish ps4-fake-pkg-v2.1.",
]


def sha256_file(path: Path, chunk: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def safe_rel_path(value: Any) -> bool:
    if not isinstance(value, str) or not value or "\\" in value or value.startswith("/"):
        return False
    if ":" in value:
        return False
    parts = value.split("/")
    return all(part not in ("", ".", "..") for part in parts)


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, check_id: str, ok: bool, detail: str = "") -> bool:
        ok = bool(ok)
        self.items.append({"group": group, "id": check_id, "ok": ok, "detail": detail})
        return ok

    def failures(self) -> list[dict[str, Any]]:
        return [item for item in self.items if not item["ok"]]

    def summary(self) -> dict[str, Any]:
        groups: dict[str, dict[str, int]] = {}
        for item in self.items:
            bucket = groups.setdefault(item["group"], {"total": 0, "passed": 0, "failed": 0})
            bucket["total"] += 1
            bucket["passed" if item["ok"] else "failed"] += 1
        return {
            "total": len(self.items),
            "passed": sum(1 for item in self.items if item["ok"]),
            "failed": len(self.failures()),
            "groups": groups,
        }


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            out[key.strip()] = value.strip()
    return out


def parse_validate_log(text: str) -> dict[str, Any]:
    ok_types: dict[str, int] = {}
    ok = fail = 0
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[OK]"):
            ok += 1
            match = re.search(r"\(([A-Za-z]+)\)", stripped)
            if match:
                ok_types[match.group(1)] = ok_types.get(match.group(1), 0) + 1
        elif stripped.startswith("[FAIL]"):
            fail += 1
    return {"ok": ok, "fail": fail, "ok_types": ok_types}


def parse_listentries_log(text: str) -> dict[str, Any]:
    names: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("0x"):
            fields = stripped.split()
            if fields:
                names.append(fields[-1])
    return {"entries": len(names), "names": names}


def parse_sums(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) == 2 and re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            out[parts[1]] = parts[0]
    return out


def audit_release(checks: Checks, release_dir: Path, observed: dict[str, Any]) -> None:
    names = sorted(p.name for p in release_dir.iterdir() if p.is_file())
    checks.add("release", "release.exact_files", set(names) == RELEASE_FILES,
               f"files={names}")
    manifest_path = release_dir / "release-manifest.json"
    if not manifest_path.is_file():
        checks.add("release", "release.manifest_present", False, "missing release-manifest.json")
        return
    manifest_sha = sha256_file(manifest_path)
    observed["release_manifest_sha256"] = manifest_sha
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    checks.add("release", "release.manifest_schema",
               manifest.get("schema") == "dg.ps4-release-split/1",
               f"schema={manifest.get('schema')!r}")
    pkg = manifest.get("package") if isinstance(manifest.get("package"), dict) else {}
    checks.add("release", "release.manifest_package",
               pkg.get("name") == PKG_NAME
               and pkg.get("bytes") == INTERIM_PKG_BYTES
               and pkg.get("sha256") == INTERIM_PKG_SHA256
               and pkg.get("magic") == "7f434e54",
               f"package={pkg}")
    parts = manifest.get("parts") if isinstance(manifest.get("parts"), list) else []
    expected_parts = [
        (PART_AA, 1992294400),
        (PART_AB, 790953984),
    ]
    parts_ok = len(parts) == 2
    actual_parts: list[tuple[str, int, str]] = []
    for idx, part in enumerate(parts):
        if not isinstance(part, dict):
            parts_ok = False
            continue
        name = part.get("name")
        size = part.get("bytes")
        digest = part.get("sha256")
        if not isinstance(name, str) or not isinstance(digest, str):
            parts_ok = False
            continue
        path = release_dir / name
        actual_size = path.stat().st_size if path.is_file() else -1
        actual_sha = sha256_file(path) if path.is_file() else ""
        actual_parts.append((name, actual_size, actual_sha))
        if idx >= len(expected_parts) or name != expected_parts[idx][0] or size != expected_parts[idx][1]:
            parts_ok = False
        if actual_size != size or actual_sha != digest:
            parts_ok = False
    checks.add("release", "release.manifest_parts", parts_ok,
               f"parts={[(n, s, h[:12]) for n, s, h in actual_parts]}")
    observed["parts"] = [
        {"name": n, "bytes": s, "sha256": h} for n, s, h in actual_parts
    ]
    split = manifest.get("split") if isinstance(manifest.get("split"), dict) else {}
    checks.add("release", "release.manifest_split",
               split.get("part_count") == 2
               and split.get("chunk_bytes") == CHUNK_BYTES
               and split.get("max_part_bytes") == CHUNK_BYTES
               and is_int(split.get("part_size_limit_bytes"))
               and split["part_size_limit_bytes"] <= MAX_ASSET_BYTES
               and split.get("algorithm") == "concatenate parts in listed order",
               f"split={split}")
    shipped = manifest.get("files") if isinstance(manifest.get("files"), list) else []
    shipped_ok = {item.get("name") for item in shipped if isinstance(item, dict)} == {
        "package-report.json", "build-info.txt", "reproduce.sh"}
    for item in shipped:
        if not isinstance(item, dict):
            shipped_ok = False
            continue
        path = release_dir / str(item.get("name"))
        if not path.is_file():
            shipped_ok = False
            continue
        if path.stat().st_size != item.get("bytes") or sha256_file(path) != item.get("sha256"):
            shipped_ok = False
    checks.add("release", "release.manifest_files", shipped_ok,
               f"files={[(i.get('name'), i.get('bytes')) for i in shipped if isinstance(i, dict)]}")
    sums_path = release_dir / "SHA256SUMS.txt"
    sums_text = sums_path.read_text(encoding="utf-8") if sums_path.is_file() else ""
    sums = parse_sums(sums_text)
    expected_sums = {
        PART_AA: actual_parts[0][2] if actual_parts else "",
        PART_AB: actual_parts[1][2] if len(actual_parts) > 1 else "",
        "package-report.json": sha256_file(release_dir / "package-report.json"),
        "build-info.txt": sha256_file(release_dir / "build-info.txt"),
        "reproduce.sh": sha256_file(release_dir / "reproduce.sh"),
        "release-manifest.json": manifest_sha,
    }
    checks.add("release", "release.sha256sums",
               sums == expected_sums
               and f"full_package={PKG_NAME} bytes={INTERIM_PKG_BYTES} sha256={INTERIM_PKG_SHA256}" in sums_text,
               f"entries={len(sums)}")
    observed["sha256sums"] = sums


def audit_joined(checks: Checks, joined: Path, observed: dict[str, Any]) -> None:
    if not joined.is_file():
        checks.add("joined", "joined.exists", False, f"missing {joined}")
        return
    size = joined.stat().st_size
    digest = sha256_file(joined)
    with joined.open("rb") as handle:
        magic = handle.read(4)
    observed["joined"] = {"path": str(joined), "bytes": size, "sha256": digest, "magic": magic.hex()}
    checks.add("joined", "joined.bytes", size == INTERIM_PKG_BYTES, f"bytes={size}")
    checks.add("joined", "joined.sha256", digest == INTERIM_PKG_SHA256, f"sha256={digest}")
    checks.add("joined", "joined.magic", magic == PKG_MAGIC_BYTES, f"magic={magic.hex()}")
    checks.add("joined", "joined.not_v20",
               not (digest == V20_PKG_SHA256 and size == V20_PKG_BYTES),
               f"v20={V20_PKG_SHA256[:12]}")
    checks.add("joined", "joined.not_a51_final_out",
               digest != A51_FINAL_OUT_PKG_SHA256,
               f"a51_final_out={A51_FINAL_OUT_PKG_SHA256[:12]}")


def audit_pkgtool(checks: Checks, validate_log: Path, list_log: Path,
                  observed: dict[str, Any]) -> None:
    if validate_log.is_file():
        parsed = parse_validate_log(validate_log.read_text(encoding="utf-8", errors="replace"))
        observed["pkg_validate"] = parsed
        checks.add("pkgtool", "pkgtool.validate_counts",
                   parsed["ok"] == 28 and parsed["fail"] == 0,
                   f"ok={parsed['ok']} fail={parsed['fail']}")
        checks.add("pkgtool", "pkgtool.validate_types",
                   parsed["ok_types"] == {"Hash": 25, "Limit": 1, "Signature": 2},
                   f"types={parsed['ok_types']}")
    else:
        checks.add("pkgtool", "pkgtool.validate_log_present", False, f"missing {validate_log}")
    if list_log.is_file():
        parsed = parse_listentries_log(list_log.read_text(encoding="utf-8", errors="replace"))
        observed["pkg_listentries"] = parsed
        checks.add("pkgtool", "pkgtool.listentries_count", parsed["entries"] == 14,
                   f"entries={parsed['entries']}")
        checks.add("pkgtool", "pkgtool.listentries_param_icon",
                   "PARAM_SFO" in parsed["names"] and "ICON0_PNG" in parsed["names"],
                   f"names={parsed['names']}")
    else:
        checks.add("pkgtool", "pkgtool.listentries_log_present", False, f"missing {list_log}")


def audit_report(checks: Checks, report_path: Path, observed: dict[str, Any]) -> dict[str, Any]:
    if not report_path.is_file():
        checks.add("report", "report.present", False, f"missing {report_path}")
        return {}
    report = json.loads(report_path.read_text(encoding="utf-8"))
    observed["report_sha256"] = sha256_file(report_path)
    checks.add("report", "report.schema",
               report.get("schema") == "dg.ps4-package-report/1",
               f"schema={report.get('schema')!r}")
    checks.add("report", "report.status",
               report.get("mode") == "full" and report.get("status") == "ok"
               and report.get("dry_run") is False,
               f"mode={report.get('mode')!r} status={report.get('status')!r} dry_run={report.get('dry_run')!r}")
    pkg = report.get("package") if isinstance(report.get("package"), dict) else {}
    checks.add("report", "report.package",
               pkg.get("name") == PKG_NAME
               and pkg.get("bytes") == INTERIM_PKG_BYTES
               and pkg.get("sha256") == INTERIM_PKG_SHA256
               and pkg.get("magic") == "7f434e54",
               f"bytes={pkg.get('bytes')} sha256={pkg.get('sha256')}")
    app = report.get("app") if isinstance(report.get("app"), dict) else {}
    elf = app.get("elf") if isinstance(app.get("elf"), dict) else {}
    eboot = app.get("eboot") if isinstance(app.get("eboot"), dict) else {}
    checks.add("report", "report.app.elf",
               elf.get("sha256") == INTERIM_ELF_SHA256
               and elf.get("bytes") == INTERIM_ELF_BYTES
               and elf.get("magic") == "7f454c46",
               f"elf={elf.get('bytes')}/{elf.get('sha256')}")
    checks.add("report", "report.app.eboot",
               eboot.get("sha256") == INTERIM_EBOOT_SHA256
               and eboot.get("bytes") == INTERIM_EBOOT_BYTES
               and eboot.get("magic") == "4f153d1d"
               and app.get("fself") == "created-from-elf",
               f"eboot={eboot.get('bytes')}/{eboot.get('sha256')} fself={app.get('fself')!r}")
    staging = report.get("staging") if isinstance(report.get("staging"), dict) else {}
    staged = staging.get("files") if isinstance(staging.get("files"), list) else []
    assets = staging.get("assets") if isinstance(staging.get("assets"), list) else []
    extras = staging.get("extras") if isinstance(staging.get("extras"), list) else []
    asset_sum = sum(a.get("bytes", 0) for a in assets if isinstance(a, dict) and is_int(a.get("bytes")))
    extra_sum = sum(e.get("bytes", 0) for e in extras if isinstance(e, dict) and is_int(e.get("bytes")))
    file_sum = sum(f.get("bytes", 0) for f in staged if isinstance(f, dict) and is_int(f.get("bytes")))
    asset_paths = {a.get("path") for a in assets if isinstance(a, dict)}
    extra_paths = {e.get("path") for e in extras if isinstance(e, dict)}
    other_files = [
        f for f in staged if isinstance(f, dict)
        and f.get("path") not in asset_paths and f.get("path") not in extra_paths
    ]
    other_sum = sum(f.get("bytes", 0) for f in other_files if is_int(f.get("bytes")))
    observed["staging_counts"] = {
        "files": len(staged), "assets": len(assets), "extras": len(extras),
        "other": len(other_files),
        "asset_bytes": asset_sum, "extra_bytes": extra_sum,
        "other_bytes": other_sum, "file_bytes": file_sum,
    }
    checks.add("report", "report.staging.counts",
               len(staged) == 420 and staging.get("file_count") == 420
               and len(assets) == 96 and staging.get("asset_file_count") == 96
               and len(extras) == 318 and staging.get("extra_asset_file_count") == 318
               and report.get("extra_asset_file_count") == 318
               and report.get("extra_asset_total_bytes") == 190390187
               and staging.get("extra_asset_total_bytes") == 190390187
               and asset_sum == 2564321471 and staging.get("asset_total_bytes") == 2564321471
               and extra_sum == 190390187
               and len(other_files) == 6 and other_sum == 6620133
               and file_sum == 2761331791 and staging.get("total_bytes") == 2761331791
               and asset_sum + extra_sum + other_sum == file_sum,
               f"counts={observed['staging_counts']} total={staging.get('total_bytes')}")
    staged_ok = True
    seen: set[str] = set()
    for rec in staged:
        if not isinstance(rec, dict) or not safe_rel_path(rec.get("path")):
            staged_ok = False
            break
        if rec["path"] in seen:
            staged_ok = False
            break
        seen.add(rec["path"])
        if not is_int(rec.get("bytes")) or rec["bytes"] < 0 or not isinstance(rec.get("sha256"), str):
            staged_ok = False
            break
        if not re.fullmatch(r"[0-9a-f]{64}", rec["sha256"]):
            staged_ok = False
            break
    checks.add("report", "report.staging.files_shape", staged_ok, f"files={len(seen)}")
    extras_by_path = {e["path"]: e for e in extras if isinstance(e, dict) and isinstance(e.get("path"), str)}
    checks.add("report", "report.staging.extras_set",
               len(extras_by_path) == 318
               and len(staged) - 318 == 102
               and all(f["path"] in extras_by_path for f in staged
                       if isinstance(f, dict) and f.get("kind") in ("extra", "shader")),
               f"extras={len(extras_by_path)}")
    validation = report.get("validation") if isinstance(report.get("validation"), dict) else {}
    extract_val = validation.get("pkg_extract") if isinstance(validation.get("pkg_extract"), dict) else {}
    checks.add("report", "report.validation.pkg_extract",
               extract_val.get("exit_code") == 0
               and extract_val.get("checked_files") == 418
               and extract_val.get("matched_files") == 418
               and extract_val.get("mismatches") == [],
               f"checked={extract_val.get('checked_files')} matched={extract_val.get('matched_files')} mismatches={len(extract_val.get('mismatches') or [])}")
    validate_val = validation.get("pkg_validate") if isinstance(validation.get("pkg_validate"), dict) else {}
    checks.add("report", "report.validation.pkg_validate",
               validate_val.get("exit_code") == 0 and validate_val.get("ok_checks") == 28
               and validate_val.get("fail_checks") == 0
               and validate_val.get("ok_types") == {"Hash": 25, "Limit": 1, "Signature": 2},
               f"ok={validate_val.get('ok_checks')} fail={validate_val.get('fail_checks')}")
    list_val = validation.get("pkg_listentries") if isinstance(validation.get("pkg_listentries"), dict) else {}
    checks.add("report", "report.validation.pkg_listentries",
               list_val.get("entries") == 14 and list_val.get("has_icon0_png") is True
               and list_val.get("has_param_sfo") is True,
               f"entries={list_val.get('entries')}")
    bundle = report.get("bundle") if isinstance(report.get("bundle"), dict) else {}
    counts = bundle.get("counts") if isinstance(bundle.get("counts"), dict) else {}
    lock = bundle.get("lock") if isinstance(bundle.get("lock"), dict) else {}
    ref = bundle.get("reference") if isinstance(bundle.get("reference"), dict) else {}
    checks.add("report", "report.bundle.reference",
               bundle.get("mode") == "full"
               and bundle.get("bundle_dir") is not None
               and ref.get("reference_verified") is True
               and ref.get("reference_label") == BUNDLE_LABEL
               and ref.get("reference_kind") == "versioned-reference-json",
               f"reference={ref}")
    manifest_meta = bundle.get("manifest") if isinstance(bundle.get("manifest"), dict) else {}
    checks.add("report", "report.bundle.manifest",
               manifest_meta.get("sha256") == BUNDLE_MANIFEST_SHA256
               and lock.get("build_id") == BUNDLE_BUILD_ID
               and lock.get("sha256") == BUNDLE_LOCK_SHA256
               and counts.get("packs") == BUNDLE_PACKS
               and counts.get("entries") == BUNDLE_ENTRIES
               and counts.get("loose_entries") == BUNDLE_LOOSE
               and counts.get("packed_entries") == 2596
               and counts.get("loose_hashes_verified") == 85,
               f"manifest_sha={manifest_meta.get('sha256')} counts={counts}")
    totals = bundle.get("totals") if isinstance(bundle.get("totals"), dict) else {}
    observed["bundle_totals"] = totals
    checks.add("report", "report.bundle.totals",
               totals.get("pack_bytes") == BUNDLE_PACK_BYTES
               and totals.get("loose_bytes") == BUNDLE_LOOSE_BYTES
               and totals.get("total_bytes") == BUNDLE_TOTAL_BYTES
               and totals.get("budget_bytes") == BUDGET_BYTES
               and totals.get("budget_headroom") == BUDGET_HEADROOM
               and totals.get("budget_compliant") is True,
               f"totals={totals}")
    budget = validation.get("budget") if isinstance(validation.get("budget"), dict) else {}
    checks.add("report", "report.budget",
               budget.get("budget_bytes") == BUDGET_BYTES
               and budget.get("total_bytes") == BUNDLE_TOTAL_BYTES
               and budget.get("headroom_bytes") == BUDGET_HEADROOM
               and budget.get("compliant") is True,
               f"budget={budget}")
    return report


def audit_build_info(checks: Checks, build_info_path: Path, reproduce_path: Path,
                     report: dict[str, Any], observed: dict[str, Any]) -> None:
    if build_info_path.is_file():
        kv = parse_kv(build_info_path.read_text(encoding="utf-8"))
        observed["build_info"] = kv
        checks.add("build_info", "build_info.elf",
                   kv.get("elf_sha256") == INTERIM_ELF_SHA256
                   and kv.get("elf_bytes") == str(INTERIM_ELF_BYTES),
                   f"elf={kv.get('elf_bytes')}/{kv.get('elf_sha256')}")
        checks.add("build_info", "build_info.eboot_oelf",
                   kv.get("eboot_sha256") == INTERIM_EBOOT_SHA256
                   and kv.get("eboot_bytes") == str(INTERIM_EBOOT_BYTES)
                   and kv.get("oelf_sha256") == INTERIM_OELF_SHA256
                   and kv.get("oelf_bytes") == str(INTERIM_OELF_BYTES),
                   f"eboot={kv.get('eboot_sha256')} oelf={kv.get('oelf_sha256')}")
        checks.add("build_info", "build_info.pkg",
                   kv.get("pkg_sha256") == INTERIM_PKG_SHA256
                   and kv.get("pkg_bytes") == str(INTERIM_PKG_BYTES)
                   and kv.get("pkg_magic") == "7f434e54"
                   and kv.get("packaging") == "ok"
                   and kv.get("report_status") == "ok"
                   and kv.get("package_mode") == "full"
                   and kv.get("package_dry_run") == "0",
                   f"pkg={kv.get('pkg_bytes')}/{kv.get('pkg_sha256')} packaging={kv.get('packaging')}")
        checks.add("build_info", "build_info.extras",
                   kv.get("extra_asset_file_count") == "318"
                   and kv.get("extra_asset_total_bytes") == "190390187"
                   and kv.get("extra_file_list_count") == "310"
                   and kv.get("extra_file_count") == "0",
                   f"extras={kv.get('extra_asset_file_count')}/{kv.get('extra_asset_total_bytes')}")
        checks.add("build_info", "build_info.validation",
                   kv.get("pkg_validate_ok_checks") == "28"
                   and kv.get("pkg_validate_fail_checks") == "0"
                   and kv.get("pkg_listentries_entries") == "14"
                   and kv.get("pkg_extract_checked_files") == "418"
                   and kv.get("pkg_extract_matched_files") == "418",
                   f"validate={kv.get('pkg_validate_ok_checks')}/{kv.get('pkg_validate_fail_checks')} extract={kv.get('pkg_extract_matched_files')}")
        checks.add("build_info", "build_info.bundle",
                   kv.get("bundle_manifest_sha256") == BUNDLE_MANIFEST_SHA256
                   and kv.get("bundle_build_id") == BUNDLE_BUILD_ID
                   and kv.get("bundle_packs") == "10"
                   and kv.get("bundle_entries") == "2681"
                   and kv.get("bundle_loose_entries") == "85"
                   and kv.get("bundle_loose_hashes_verified") == "85"
                   and kv.get("bundle_pack_bytes") == str(BUNDLE_PACK_BYTES)
                   and kv.get("bundle_loose_bytes") == str(BUNDLE_LOOSE_BYTES)
                   and kv.get("bundle_total_bytes") == str(BUNDLE_TOTAL_BYTES)
                   and kv.get("bundle_budget_compliant") == "true"
                   and kv.get("bundle_reference_verified") == "true"
                   and kv.get("bundle_reference_label") == BUNDLE_LABEL
                   and kv.get("render_ps4_gnm") == "ON",
                   f"bundle={kv.get('bundle_manifest_sha256')} label={kv.get('bundle_reference_label')} gnm={kv.get('render_ps4_gnm')}")
        app = report.get("app") if isinstance(report.get("app"), dict) else {}
        app_eboot = app.get("eboot") if isinstance(app.get("eboot"), dict) else {}
        app_elf = app.get("elf") if isinstance(app.get("elf"), dict) else {}
        checks.add("build_info", "build_info.report_consistency",
                   kv.get("app_eboot_sha256") == app_eboot.get("sha256")
                   and kv.get("pkg_report_sha256") == report.get("package", {}).get("sha256")
                   and kv.get("bundle_manifest_sha256") == BUNDLE_MANIFEST_SHA256
                   and kv.get("pkg_bytes") == str(INTERIM_PKG_BYTES)
                   and kv.get("elf_bytes") == str(app_elf.get("bytes")),
                   "build-info matches report")
    else:
        checks.add("build_info", "build_info.present", False, f"missing {build_info_path}")
    if reproduce_path.is_file():
        text = reproduce_path.read_text(encoding="utf-8", errors="replace")
        observed["reproduce_sha256"] = sha256_file(reproduce_path)
        extra_rows = re.findall(r"# extra_file_at_build='([^']+)' -> '([^']+)'", text)
        extra_stages = {stage for _, stage in extra_rows}
        staging = report.get("staging") if isinstance(report.get("staging"), dict) else {}
        extras = staging.get("extras") if isinstance(staging.get("extras"), list) else []
        report_extras = {e.get("path") for e in extras if isinstance(e, dict)}
        auto_staged = set(SHADERS) | {"assets/prepared_movies_manifest.json"}
        observed["reproduce_extra_rows"] = len(extra_rows)
        checks.add("build_info", "reproduce.extra_file_rows",
                   len(extra_rows) == 310 and len(extra_stages) == 310
                   and extra_stages <= report_extras
                   and report_extras - extra_stages == auto_staged
                   and "PS4_EXTRA_FILES" in text,
                   f"rows={len(extra_rows)} unique_stages={len(extra_stages)} auto_staged={sorted(report_extras - extra_stages)}")
        checks.add("build_info", "reproduce.pins",
                   f"repo_commit_at_build='{INTERIM_REPRO_COMMIT}'" in text
                   and f"observed.pkg_sha256={INTERIM_PKG_SHA256}" in text
                   and f"observed.eboot_sha256={INTERIM_EBOOT_SHA256}" in text
                   and f"observed.bundle_manifest_sha256={BUNDLE_MANIFEST_SHA256}" in text
                   and BUNDLE_LABEL in text,
                   "repo_commit/observed pkg+eboot+bundle+label present")
        checks.add("build_info", "reproduce.no_v20",
                   V20_ELF_SHA256 not in text and V20_PKG_SHA256 not in text,
                   "no v2.0 ELF/PKG sha")
    else:
        checks.add("build_info", "reproduce.present", False, f"missing {reproduce_path}")


def audit_extract(checks: Checks, extract_root: Path, report: dict[str, Any],
                  observed: dict[str, Any]) -> dict[str, dict[str, Any]]:
    extracted: dict[str, dict[str, Any]] = {}
    if not extract_root.is_dir():
        checks.add("extract", "extract.root", False, f"missing {extract_root}")
        return extracted
    for path in sorted(extract_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(extract_root).as_posix()
        extracted[rel] = {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
    staging = report.get("staging") if isinstance(report.get("staging"), dict) else {}
    staged = staging.get("files") if isinstance(staging.get("files"), list) else []
    expected = [
        rec for rec in staged
        if isinstance(rec, dict) and rec.get("kind") != "icon" and rec.get("header_entry") is not True
    ]
    observed["extract"] = {
        "root": str(extract_root),
        "files": len(extracted),
        "expected_inner": len(expected),
    }
    checks.add("extract", "extract.file_count", len(extracted) == 419,
               f"files={len(extracted)}")
    checks.add("extract", "extract.expected_inner_count", len(expected) == 418,
               f"expected={len(expected)}")
    mismatches: list[str] = []
    for rec in expected:
        rel = rec.get("path")
        info = extracted.get(rel)
        if info is None:
            mismatches.append(f"missing:{rel}")
            continue
        if info["bytes"] != rec.get("bytes"):
            mismatches.append(f"size:{rel}:{info['bytes']}!={rec.get('bytes')}")
        if info["sha256"] != rec.get("sha256"):
            mismatches.append(f"sha:{rel}:{info['sha256']}!={rec.get('sha256')}")
    checks.add("extract", "extract.staged_match", not mismatches,
               f"mismatches={mismatches[:8]} (n={len(mismatches)})")
    observed["extract"]["matched"] = len(expected) - len(mismatches)
    keystone = extracted.get("sce_sys/keystone")
    checks.add("extract", "extract.keystone",
               keystone is not None and keystone["bytes"] == KEYSTONE_BYTES
               and keystone["sha256"] == KEYSTONE_SHA256,
               f"keystone={keystone}")
    expected_paths = {rec["path"] for rec in expected} | {"sce_sys/keystone"}
    unexpected = sorted(set(extracted) - expected_paths)
    checks.add("extract", "extract.no_unexpected", not unexpected,
               f"unexpected={unexpected[:8]} (n={len(unexpected)})")
    eboot = extracted.get("eboot.bin")
    checks.add("extract", "extract.eboot",
               eboot is not None and eboot["bytes"] == INTERIM_EBOOT_BYTES
               and eboot["sha256"] == INTERIM_EBOOT_SHA256,
               f"eboot={eboot}")
    return extracted


def audit_staging_manifest(checks: Checks, manifest_path: Path, report: dict[str, Any],
                           extracted: dict[str, dict[str, Any]],
                           observed: dict[str, Any]) -> None:
    if not manifest_path.is_file():
        checks.add("staging_manifest", "staging_manifest.present", False, f"missing {manifest_path}")
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    observed["staging_manifest_sha256"] = sha256_file(manifest_path)
    checks.add("staging_manifest", "staging_manifest.header",
               manifest.get("schema") == "dgps4.p93.agent30-runtime-staging/1"
               and manifest.get("label") == SUBJECT_LABEL
               and manifest.get("source_commit") == f"origin/agent-23/p91 @{INTERIM_SOURCE_COMMIT}",
               f"schema={manifest.get('schema')!r} label={manifest.get('label')!r} source={manifest.get('source_commit')!r}")
    files = manifest.get("files") if isinstance(manifest.get("files"), list) else []
    counts = manifest.get("counts") if isinstance(manifest.get("counts"), dict) else {}
    checks.add("staging_manifest", "staging_manifest.counts",
               len(files) == 318 and counts.get("total") == 318
               and counts.get("bytes_total") == 190390187,
               f"files={len(files)} counts={counts}")
    staging = report.get("staging") if isinstance(report.get("staging"), dict) else {}
    extras = staging.get("extras") if isinstance(staging.get("extras"), list) else []
    report_extras = {
        e["path"]: {"bytes": e.get("bytes"), "sha256": e.get("sha256"), "kind": e.get("kind")}
        for e in extras if isinstance(e, dict) and isinstance(e.get("path"), str)
    }
    man_files: dict[str, dict[str, Any]] = {}
    shape_ok = True
    for rec in files:
        if not isinstance(rec, dict) or not safe_rel_path(rec.get("stage_path")):
            shape_ok = False
            continue
        if not is_int(rec.get("bytes")) or not re.fullmatch(r"[0-9a-f]{64}", str(rec.get("sha256", ""))):
            shape_ok = False
            continue
        man_files[rec["stage_path"]] = {"bytes": rec["bytes"], "sha256": rec["sha256"]}
    checks.add("staging_manifest", "staging_manifest.shape",
               shape_ok and len(man_files) == 318, f"unique={len(man_files)}")
    mismatch = [p for p, info in man_files.items()
                if p not in report_extras
                or report_extras[p]["bytes"] != info["bytes"]
                or report_extras[p]["sha256"] != info["sha256"]]
    extra_only = [p for p in report_extras if p not in man_files]
    checks.add("staging_manifest", "staging_manifest.equals_report_extras",
               not mismatch and not extra_only,
               f"mismatch={mismatch[:8]} (n={len(mismatch)}) report_only={extra_only[:8]} (n={len(extra_only)})")
    categories = {
        "analysis": sum(1 for p in man_files if p.startswith("analysis/")),
        "data": sum(1 for p in man_files if p.startswith("data/")),
        "movies": sum(1 for p in man_files if p.startswith("movies/")),
        "assets": sum(1 for p in man_files if p.startswith("assets/")),
    }
    observed["staging_categories"] = categories
    checks.add("staging_manifest", "staging_manifest.categories",
               categories == {"analysis": 181, "data": 43, "movies": 86, "assets": 8},
               f"categories={categories}")
    by_category_bytes = counts.get("by_category_bytes") if isinstance(counts.get("by_category_bytes"), dict) else {}
    checks.add("staging_manifest", "staging_manifest.category_bytes",
               by_category_bytes.get("analysis") == 64304182
               and by_category_bytes.get("data") == 7366096
               and by_category_bytes.get("movies") == 118552113
               and by_category_bytes.get("shaders") == SHADER_TOTAL_BYTES
               and by_category_bytes.get("assets") == PREPARED_MOVIES_BYTES
               and sum(v for v in by_category_bytes.values() if is_int(v)) == 190390187,
               f"bytes={by_category_bytes}")
    nav = man_files.get(UI_NAV_RULES_PATH)
    checks.add("staging_manifest", "staging_manifest.ui_nav_rules",
               nav is not None and nav["bytes"] == UI_NAV_RULES_BYTES
               and nav["sha256"] == UI_NAV_RULES_SHA256
               and extracted.get(UI_NAV_RULES_PATH, {}).get("sha256") == UI_NAV_RULES_SHA256,
               f"ui_nav_rules={nav}")
    shaders_ok = True
    for path, digest in SHADERS.items():
        rec = man_files.get(path)
        if rec is None or rec["sha256"] != digest or rec["bytes"] <= 0:
            shaders_ok = False
        if extracted.get(path, {}).get("sha256") != digest:
            shaders_ok = False
    checks.add("staging_manifest", "staging_manifest.shaders_7", shaders_ok,
               f"shaders={len(SHADERS)} total_bytes={SHADER_TOTAL_BYTES}")
    prepared_paths = [
        "assets/prepared_movies_manifest.json",
        "movies/prepared_movies_manifest.json",
        "analysis/video/prepared_movies_manifest.json",
    ]
    prepared_ok = all(
        man_files.get(p) == {"bytes": PREPARED_MOVIES_BYTES, "sha256": PREPARED_MOVIES_SHA256}
        and extracted.get(p, {}).get("sha256") == PREPARED_MOVIES_SHA256
        for p in prepared_paths
    )
    checks.add("staging_manifest", "staging_manifest.prepared_movies_manifest",
               prepared_ok, f"paths={prepared_paths}")


def audit_bundle_reference(checks: Checks, bundle_manifest_path: Path,
                           report: dict[str, Any],
                           extracted: dict[str, dict[str, Any]],
                           observed: dict[str, Any]) -> None:
    if not bundle_manifest_path.is_file():
        checks.add("bundle_ref", "bundle_ref.present", False, f"missing {bundle_manifest_path}")
        return
    digest = sha256_file(bundle_manifest_path)
    observed["bundle_manifest_file_sha256"] = digest
    checks.add("bundle_ref", "bundle_ref.manifest_sha", digest == BUNDLE_MANIFEST_SHA256,
               f"sha256={digest}")
    manifest = json.loads(bundle_manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("entries") if isinstance(manifest.get("entries"), list) else []
    packs = manifest.get("packs") if isinstance(manifest.get("packs"), list) else []
    checks.add("bundle_ref", "bundle_ref.shape",
               manifest.get("build_id") == BUNDLE_BUILD_ID
               and len(entries) == BUNDLE_ENTRIES and len(packs) == BUNDLE_PACKS,
               f"build_id={manifest.get('build_id')} entries={len(entries)} packs={len(packs)}")
    entry_by_path = {e["path"]: e for e in entries if isinstance(e, dict) and isinstance(e.get("path"), str)}

    # Font atlas pages: 47 extras analysis/fonts/atlas/font_atlas_NNN.r8 vs bundle
    # pack ui entries textures/ui/font_atlas/font_atlas_NNN (raw sha256).
    atlas_extras = sorted(
        p for p in extracted if re.fullmatch(r"analysis/fonts/atlas/font_atlas_\d{3}\.r8", p))
    checks.add("bundle_ref", "bundle_ref.atlas_count",
               len(atlas_extras) == ATLAS_PAGES, f"pages={len(atlas_extras)}")
    atlas_mismatch: list[str] = []
    atlas_bytes = 0
    for rel in atlas_extras:
        stem = Path(rel).name[:-3]  # strip .r8
        bundle_entry = entry_by_path.get(f"textures/ui/font_atlas/{stem}")
        info = extracted[rel]
        atlas_bytes += info["bytes"]
        if bundle_entry is None:
            atlas_mismatch.append(f"missing:{stem}")
            continue
        if bundle_entry.get("sha256") != info["sha256"]:
            atlas_mismatch.append(f"sha:{stem}")
        if bundle_entry.get("raw_size") != info["bytes"] or info["bytes"] != ATLAS_PAGE_BYTES:
            atlas_mismatch.append(f"size:{stem}")
        if bundle_entry.get("format") != "r8" or bundle_entry.get("pack") != "ui":
            atlas_mismatch.append(f"meta:{stem}")
    checks.add("bundle_ref", "bundle_ref.atlas_bundle_match", not atlas_mismatch,
               f"mismatches={atlas_mismatch[:8]} (n={len(atlas_mismatch)})")
    checks.add("bundle_ref", "bundle_ref.atlas_total_bytes", atlas_bytes == ATLAS_TOTAL_BYTES,
               f"bytes={atlas_bytes}")
    observed["atlas_pages"] = len(atlas_extras)
    observed["atlas_bytes"] = atlas_bytes

    # Packaged font_atlas_manifest.json (inside PKG) must agree with the pages
    # and the bundle entries.
    font_manifest_rel = "analysis/fonts/font_atlas_manifest.json"
    font_manifest_info = extracted.get(font_manifest_rel)
    checks.add("bundle_ref", "bundle_ref.font_atlas_manifest_sha",
               font_manifest_info is not None
               and font_manifest_info["sha256"] == FONT_ATLAS_MANIFEST_SHA256,
               f"info={font_manifest_info}")
    if font_manifest_info is not None:
        fm_path = Path(observed["extract"]["root"]) / font_manifest_rel
        fm = json.loads(fm_path.read_text(encoding="utf-8"))
        pages = fm.get("pages") if isinstance(fm.get("pages"), list) else []
        pages_ok = (
            fm.get("schema") == "dg.font-atlas/1"
            and fm.get("page_count") == ATLAS_PAGES
            and len(pages) == ATLAS_PAGES
            and fm.get("total_page_bytes") == ATLAS_TOTAL_BYTES
            and fm.get("page_width") == 1024 and fm.get("page_height") == 1024
            and fm.get("pixel_format") == "r8"
        )
        for page in pages:
            if not isinstance(page, dict):
                pages_ok = False
                break
            stem = f"font_atlas_{page.get('index', -1):03d}" if is_int(page.get("index")) else ""
            rel = f"analysis/fonts/atlas/{stem}.r8"
            bundle_entry = entry_by_path.get(f"textures/ui/font_atlas/{stem}")
            info = extracted.get(rel)
            if (info is None or bundle_entry is None
                    or page.get("sha256") != info["sha256"]
                    or page.get("sha256") != bundle_entry.get("sha256")
                    or page.get("bytes") != info["bytes"]
                    or page.get("path") != f"textures/ui/font_atlas/{stem}"
                    or page.get("file") != f"{stem}.r8"):
                pages_ok = False
                break
        checks.add("bundle_ref", "bundle_ref.font_atlas_manifest_pages", pages_ok,
                   f"page_count={fm.get('page_count')} total_bytes={fm.get('total_page_bytes')}")

    # Movies: 85 movies/movie_XX.mp4 + 85 assets/video/movie_XX.mp4 must match the
    # 85 bundle loose video entries byte-for-byte.
    movie_extras = sorted(p for p in extracted if re.fullmatch(r"movies/movie_\d{2}\.mp4", p))
    asset_movies = sorted(p for p in extracted if re.fullmatch(r"assets/video/movie_\d{2}\.mp4", p))
    loose_entries = {
        e["path"]: e for e in entries
        if isinstance(e, dict) and isinstance(e.get("path"), str) and e.get("storage") == "loose"
    }
    checks.add("bundle_ref", "bundle_ref.movies_count",
               len(movie_extras) == 85 and len(asset_movies) == 85
               and len(loose_entries) == BUNDLE_LOOSE,
               f"movies={len(movie_extras)} assets_video={len(asset_movies)} loose={len(loose_entries)}")
    movie_mismatch: list[str] = []
    movie_bytes = 0
    for rel in movie_extras:
        name = Path(rel).name
        bundle_entry = loose_entries.get(f"video/{name}")
        info = extracted[rel]
        asset_info = extracted.get(f"assets/video/{name}")
        movie_bytes += info["bytes"]
        if bundle_entry is None or asset_info is None:
            movie_mismatch.append(f"missing:{name}")
            continue
        if (info["sha256"] != bundle_entry.get("sha256")
                or asset_info["sha256"] != bundle_entry.get("sha256")
                or info["bytes"] != bundle_entry.get("size")
                or asset_info["bytes"] != bundle_entry.get("size")):
            movie_mismatch.append(f"mismatch:{name}")
    checks.add("bundle_ref", "bundle_ref.movies_bundle_match", not movie_mismatch,
               f"mismatches={movie_mismatch[:8]} (n={len(movie_mismatch)})")
    observed["movie_bytes"] = movie_bytes
    checks.add("bundle_ref", "bundle_ref.movies_bytes",
               movie_bytes == BUNDLE_LOOSE_BYTES,
               f"bytes={movie_bytes}")

    staging = report.get("staging") if isinstance(report.get("staging"), dict) else {}
    assets = staging.get("assets") if isinstance(staging.get("assets"), list) else []
    loose_assets = [a for a in assets if isinstance(a, dict) and a.get("kind") == "loose"]
    checks.add("bundle_ref", "bundle_ref.loose_assets_staged",
               len(loose_assets) == 85
               and all(a.get("path") in extracted and extracted[a["path"]]["sha256"] == a.get("sha256")
                       for a in loose_assets),
               f"loose_assets={len(loose_assets)}")
    prepared = extracted.get("movies/prepared_movies_manifest.json")
    checks.add("bundle_ref", "bundle_ref.prepared_movies_manifest",
               prepared is not None and prepared["bytes"] == PREPARED_MOVIES_BYTES
               and prepared["sha256"] == PREPARED_MOVIES_SHA256,
               f"prepared={prepared}")


def audit_fself(checks: Checks, elf_path: Path | None, fself_dir: Path | None,
                extracted: dict[str, dict[str, Any]], observed: dict[str, Any]) -> None:
    if elf_path is not None and elf_path.is_file():
        data = elf_path.read_bytes()
        info = {"path": str(elf_path), "bytes": len(data), "sha256": sha256_bytes(data),
                "magic": data[:4].hex()}
        observed["elf"] = info
        checks.add("fself", "fself.elf_identity",
                   info["sha256"] == INTERIM_ELF_SHA256
                   and info["bytes"] == INTERIM_ELF_BYTES
                   and data[:4] == ELF_MAGIC_BYTES,
                   f"elf={info['bytes']}/{info['sha256']}")
        checks.add("fself", "fself.elf_not_final_not_v20",
                   info["sha256"] not in (V20_ELF_SHA256, A51_FINAL_CAND_ELF_SHA256),
                   f"not v20/not final_cand2")
    else:
        checks.add("fself", "fself.elf_present", False, f"missing {elf_path}")
    eboot_path = Path(observed.get("extract", {}).get("root", "")) / "eboot.bin"
    if eboot_path.is_file():
        eboot_bytes = eboot_path.read_bytes()
        embedded = f"{INTERIM_EMBEDDED_ELF_PATH}\x00".encode("ascii")
        checks.add("fself", "fself.embedded_path",
                   eboot_bytes[:4] == FSELF_MAGIC_BYTES
                   and embedded in eboot_bytes
                   and b"final_cand2" not in eboot_bytes
                   and A51_FINAL_CAND_ELF_SHA256.encode("ascii") not in eboot_bytes,
                   f"contains {INTERIM_EMBEDDED_ELF_PATH}")
    else:
        checks.add("fself", "fself.eboot_present", False, f"missing {eboot_path}")
    if fself_dir is not None:
        repro_eboot = fself_dir / "repro.eboot.bin"
        repro_oelf = fself_dir / "repro.oelf"
        if repro_eboot.is_file() and repro_oelf.is_file():
            e_info = {"bytes": repro_eboot.stat().st_size, "sha256": sha256_file(repro_eboot)}
            o_info = {"bytes": repro_oelf.stat().st_size, "sha256": sha256_file(repro_oelf)}
            observed["fself_repro"] = {"eboot": e_info, "oelf": o_info}
            checks.add("fself", "fself.repro_eboot",
                       e_info["bytes"] == INTERIM_EBOOT_BYTES
                       and e_info["sha256"] == INTERIM_EBOOT_SHA256
                       and extracted.get("eboot.bin") == e_info,
                       f"eboot={e_info['bytes']}/{e_info['sha256']}")
            checks.add("fself", "fself.repro_oelf",
                       o_info["bytes"] == INTERIM_OELF_BYTES
                       and o_info["sha256"] == INTERIM_OELF_SHA256,
                       f"oelf={o_info['bytes']}/{o_info['sha256']}")
        else:
            checks.add("fself", "fself.repro_present", False,
                       f"missing repro files in {fself_dir}")


def audit_not_release(checks: Checks, report: dict[str, Any],
                      staging_manifest_path: Path, observed: dict[str, Any]) -> None:
    checks.add("not_release", "not_release.elf_not_final",
               INTERIM_ELF_SHA256 != A51_FINAL_CAND_ELF_SHA256
               and INTERIM_ELF_SHA256 != V20_ELF_SHA256,
               f"interim={INTERIM_ELF_SHA256[:12]} final_cand2={A51_FINAL_CAND_ELF_SHA256[:12]}")
    checks.add("not_release", "not_release.pkg_distinct",
               INTERIM_PKG_SHA256 not in (V20_PKG_SHA256, A51_FINAL_OUT_PKG_SHA256),
               f"interim={INTERIM_PKG_SHA256[:12]}")
    kv = observed.get("build_info") if isinstance(observed.get("build_info"), dict) else {}
    checks.add("not_release", "not_release.repro_commit_not_final",
               kv.get("shader_dir") == "/c/dgps4-a30/work/p93/p92_final/shaders"
               and INTERIM_REPRO_COMMIT != "ef7b95f43dca79f0469ef2de3903aa1245cfa03c",
               f"shader_dir={kv.get('shader_dir')} repro_commit={INTERIM_REPRO_COMMIT[:12]}")
    checks.add("not_release", "not_release.staging_label",
               staging_manifest_path.is_file()
               and json.loads(staging_manifest_path.read_text(encoding="utf-8")).get("label") == SUBJECT_LABEL,
               f"label={SUBJECT_LABEL}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--release-dir", required=True)
    parser.add_argument("--joined-pkg", required=True)
    parser.add_argument("--extract-root", required=True,
                        help="uroot directory from a fresh PkgTool pkg_extract")
    parser.add_argument("--validate-log", required=True)
    parser.add_argument("--listentries-log", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--build-info", required=True)
    parser.add_argument("--reproduce", required=True)
    parser.add_argument("--staging-manifest", required=True)
    parser.add_argument("--bundle-manifest", required=True,
                        help="repo analysis/bundle_v2/manifest.json")
    parser.add_argument("--elf", default=None)
    parser.add_argument("--fself-dir", default=None,
                        help="dir containing local create-fself repro.eboot.bin/repro.oelf")
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    release_dir = Path(args.release_dir)
    if not release_dir.is_dir():
        print(f"error: release dir not found: {release_dir}", file=sys.stderr)
        return 2
    checks = Checks()
    observed: dict[str, Any] = {}

    audit_release(checks, release_dir, observed)
    audit_joined(checks, Path(args.joined_pkg), observed)
    audit_pkgtool(checks, Path(args.validate_log), Path(args.listentries_log), observed)
    report = audit_report(checks, Path(args.report), observed)
    audit_build_info(checks, Path(args.build_info), Path(args.reproduce), report, observed)
    extracted = audit_extract(checks, Path(args.extract_root), report, observed)
    audit_staging_manifest(checks, Path(args.staging_manifest), report, extracted, observed)
    audit_bundle_reference(checks, Path(args.bundle_manifest), report, extracted, observed)
    audit_fself(checks, Path(args.elf) if args.elf else None,
                Path(args.fself_dir) if args.fself_dir else None, extracted, observed)
    audit_not_release(checks, report, Path(args.staging_manifest), observed)

    summary = checks.summary()
    exit_code = 0 if summary["failed"] == 0 else 1
    result = {
        "schema": SCHEMA,
        "tool": TOOL,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "subject": {
            "label": SUBJECT_LABEL,
            "not_release": True,
            "not_published": True,
            "interim_elf_sha256": INTERIM_ELF_SHA256,
            "interim_pkg_sha256": INTERIM_PKG_SHA256,
            "source_commit": f"origin/agent-23/p91 @{INTERIM_SOURCE_COMMIT}",
            "reproduce_commit": INTERIM_REPRO_COMMIT,
        },
        "verdict": "INTERIM_TEST_ONLY_AUDIT_PASS" if exit_code == 0 else "INTERIM_TEST_ONLY_AUDIT_FAIL",
        "exit_code": exit_code,
        "summary": summary,
        "failures": checks.failures(),
        "checks": checks.items,
        "observed": observed,
        "blockers_not_release": BLOCKERS_NOT_RELEASE,
    }
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"verdict={result['verdict']} exit={exit_code} checks={summary['passed']}/{summary['total']} failed={summary['failed']}")
    for group, bucket in summary["groups"].items():
        print(f"  {group}: {bucket['passed']}/{bucket['total']} failed={bucket['failed']}")
    if args.verbose or exit_code != 0:
        for failure in checks.failures():
            print(f"FAIL [{failure['group']}] {failure['id']}: {failure['detail']}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
