#!/usr/bin/env python3
"""agent-21 (P93-31) independent fail-closed audit of the final PKG v2.1 build.

P93-31 row: "Final-build/artifact audit on a30/a51 candidate. Independent audit
of the active final v2.1 build artifacts (ELF be81fbd2, 7 shaders, 3 boot pins,
staging, hashes) and blockers; cross-check gate claims; push report/evidence on
agent-21/help-p93."

This tool is deliberately read-only and self-contained (stdlib only).  It does
NOT rebuild or modify anything: it consumes an existing build output directory
(`build-info.txt`, `package-report.json`, `SHA256SUMS.txt`, the `.pkg`, the
built ELF/eboot), the staged tree and the PkgTool-extracted `uroot/` tree, and
re-derives every pinned invariant from the actual bytes.

Checks are split into two severities:

* ``critical`` - the artifact is not shippable if any of these fail (PKG
  identity/hash/bytes, packaging status/split flag, ELF/eboot hygiene incl. the
  MSYS-mangled shader-dir defect ``C:/Program Files/Git/app0/assets/shaders``
  that makes the PS4 renderer fail before the title, boot pins, uniform720
  manifest pin/semantics, 7 shader pins, 85 movie totals, 321 extras, 3 boot
  files, pkg_validate 28/0, pkg_extract 421/421, labels).
* ``metadata`` - build-info/report consistency defects that do not change the
  shipped payload bytes but break release-gate/audit consistency (e.g. the
  known ``extra_file_count=0`` bug in ``build-ps4-full-package.sh`` when
  ``PS4_EXTRA_FILE_LIST`` is used, or a missing
  ``prepared_movies_manifest_sha256`` line).

Verdict is PASS only when every critical AND every metadata check passes.
Exit code: 0 PASS, 1 FAIL, 2 input/usage error.

The ELF shader-dir defect (evidence 2027-01-01): compiling
``-DDG_PS4_SHADER_DIR=/app0/assets/shaders`` through Git-Bash MSYS rewrites the
argument to ``C:/Program Files/Git/app0/assets/shaders``.  ``be81fbd2``
(8,424,520 B) embeds that host path; ``F5F288ED`` (8,424,520 B, rebuilt with
path conversion disabled) embeds ``/app0/assets/shaders`` only.  This audit
rejects the known-bad hashes and any ELF leaking host-path markers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.p93.agent21.final-build-audit/1"
TOOL = "tools/ps4/p93/agent21/audit_final_build_agent21.py"

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
CONTENT_ID = "IV0000-DGOD00001_00-DRUNKENGODDESS00"
TITLE_ID = "DGOD00001"
TITLE = "Drunken Goddess Reflux"
VERSION = "1.00"

EXPECTED_STAGE_FILES = 423
EXPECTED_STAGE_ASSETS = 96
EXPECTED_EXTRAS = 321
EXPECTED_EXTRA_BYTES = 191388946
EXPECTED_EXTRACT_CHECKED = 421
EXPECTED_EXTRACT_MATCHED = 421
EXPECTED_PKG_VALIDATE_OK = 28
EXPECTED_PKG_VALIDATE_FAIL = 0
EXPECTED_PKG_VALIDATE_TYPES = {"Hash": 25, "Limit": 1, "Signature": 2}
EXPECTED_LISTENTRIES = 14
EXPECTED_EXTRA_LIST_LINES = 313

# 8cfd506e... = CRLF manifest written by scripts/ps4/opengnm/validate_sb.py
# --target base; the per-file pins are checked directly below (stronger).
EXPECTED_SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
EXPECTED_SHADER_PINS = {
    "clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    "tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}

EXPECTED_BOOT_PINS = {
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

MANIFEST_COPIES = (
    "analysis/video/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)
EXPECTED_MANIFEST_BYTES = 292017
EXPECTED_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
EXPECTED_MANIFEST_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
EXPECTED_SOURCE_MANIFEST_SHA = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
EXPECTED_MOVIE_COUNT = 85
EXPECTED_MOVIE_BYTES = 118386369

# Known-bad ELFs: interim d6942f9a and be81fbd2 (MSYS-mangled shader dir).
KNOWN_BAD_ELFS = {
    "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35": "interim ELF (old p21 runtime; pre-crash-fix)",
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8": (
        "MSYS-mangled shader dir C:/Program Files/Git/app0/assets/shaders"
    ),
}
KNOWN_GOOD_ELF_F5F288ED = "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208"

# Host-path leak markers for the ELF.
# NOTE: `/home/runner/work/llvm-project/...` strings are expected libcxxabi /
# libunwind source provenance from the static LLVM runtimes (present in both
# the bad be81fbd2 and good F5F288ED ELFs) and are NOT host build paths, so
# `/home/` is deliberately not a marker.
ELF_FORBIDDEN = (
    b"C:/",
    b"C:\\",
    b"/c/",
    b"/mnt/c/",
    b"Program Files",
    b"Users/",
    b"\\Users\\",
    b"dgps4-a",
)
# Shorter list for the fSELF eboot: create-fself legitimately embeds the
# host input path `C:/dgps4-aNN/.../drunken_goddess.elf` (path-dependent eboot
# hash), so only unambiguous host shader/user path leaks are flagged here.
EBOOT_FORBIDDEN = (
    b"Program Files",
    b"C:/Users",
    b"C:\\Users",
    b"Users/RDP",
    b"Users/Administrator",
    b"AppData/Local",
    b"AppData\\Local",
)
# Text/JSON provenance files legitimately record original extraction roots
# (C:\dgps4-cache\original, C:/dgps4-cache/analysis, vendor font source paths
# from the original game metadata).  Only build-RDP host paths are leaks.
TEXT_LEAK_RE = re.compile(
    r"dgps4-a\d|Program Files[/\\]Git|Users[/\\]RDP|/c/dgps4|AppData[/\\]Local[/\\]Temp"
)
TEXT_EXTENSIONS = {
    ".json",
    ".txt",
    ".md",
    ".cfg",
    ".ini",
    ".sfo",
    ".xml",
    ".csv",
    ".tsv",
    ".yml",
    ".yaml",
    ".log",
    ".lua",
}
TEXT_SIZE_LIMIT = 8 * 1024 * 1024

BIG_ASSET_SHA_LIMIT = 32 * 1024 * 1024
CHUNK = 8 * 1024 * 1024


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            block = fh.read(CHUNK)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_build_info(text: str) -> dict:
    info = {}
    for line in text.splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            info[key.strip()] = value.strip()
    return info


class Audit:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def add(self, check_id: str, severity: str, ok: bool, detail: str) -> bool:
        self.checks.append(
            {
                "id": check_id,
                "severity": severity,
                "ok": bool(ok),
                "detail": detail,
            }
        )
        return bool(ok)

    def counts(self) -> dict:
        total = len(self.checks)
        failed = [c for c in self.checks if not c["ok"]]
        crit_failed = [c for c in failed if c["severity"] == "critical"]
        meta_failed = [c for c in failed if c["severity"] == "metadata"]
        return {
            "total": total,
            "passed": total - len(failed),
            "failed": len(failed),
            "critical_failed": len(crit_failed),
            "metadata_failed": len(meta_failed),
            "critical_total": sum(1 for c in self.checks if c["severity"] == "critical"),
            "metadata_total": sum(1 for c in self.checks if c["severity"] == "metadata"),
        }


def _marker_hits(data: bytes, markers: tuple) -> dict:
    hits = {}
    for marker in markers:
        n = data.count(marker)
        if n:
            hits[marker.decode("latin-1")] = n
    return hits


def _find_marker_offsets(data: bytes, markers: tuple) -> list:
    found = []
    for marker in markers:
        start = 0
        while True:
            pos = data.find(marker, start)
            if pos < 0:
                break
            found.append({"marker": marker.decode("latin-1"), "offset": pos})
            start = pos + 1
            if len(found) >= 20:
                return found
    return found


def run_audit(
    out_dir: Path,
    stage_dir: Path | None,
    extract_dir: Path | None,
    expect_elf_sha: str | None = None,
    pin_canonical_manifest: bool = True,
    expect_shader_manifest: str = EXPECTED_SHADER_MANIFEST_SHA,
) -> dict:
    audit = Audit()
    inputs = {}

    pkg_path = out_dir / PKG_NAME
    build_info_path = out_dir / "build-info.txt"
    report_path = out_dir / "package-report.json"
    sums_path = out_dir / "SHA256SUMS.txt"
    elf_path = out_dir / "drunken_goddess.elf"
    eboot_path = out_dir / "drunken_goddess.eboot.bin"
    build_log_path = out_dir / "full-package.pkg-build.txt"

    # ------------------------------------------------------------------
    # Input presence
    # ------------------------------------------------------------------
    have_out = out_dir.is_dir()
    audit.add("inputs.out_dir", "critical", have_out, str(out_dir))
    build_info = {}
    build_info_text = ""
    if build_info_path.is_file():
        build_info_text = build_info_path.read_text(encoding="utf-8", errors="replace")
        build_info = parse_build_info(build_info_text)
        audit.add("inputs.build_info", "critical", bool(build_info), f"{len(build_info)} keys")
    else:
        audit.add("inputs.build_info", "critical", False, f"missing {build_info_path}")

    report = {}
    if report_path.is_file():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            audit.add("inputs.package_report", "critical", True, f"{report_path.stat().st_size} B")
        except Exception as exc:  # noqa: BLE001
            audit.add("inputs.package_report", "critical", False, f"parse error: {exc}")
    else:
        audit.add("inputs.package_report", "critical", False, f"missing {report_path}")

    have_pkg = pkg_path.is_file()
    audit.add("out.pkg.exists", "critical", have_pkg, f"{pkg_path} exists={have_pkg}")

    pkg = report.get("package") or {}
    app = report.get("app") or {}
    staging = report.get("staging") or {}
    validation = report.get("validation") or {}

    # ------------------------------------------------------------------
    # PKG identity: magic, bytes, sha256
    # ------------------------------------------------------------------
    if have_pkg:
        with pkg_path.open("rb") as fh:
            magic = fh.read(4)
        pkg_sha = sha256_file(pkg_path)
        pkg_bytes = pkg_path.stat().st_size
        inputs["pkg"] = {"path": str(pkg_path), "bytes": pkg_bytes, "sha256": pkg_sha}
        audit.add("out.pkg.magic", "critical", magic == bytes.fromhex("7f434e54"), f"magic={magic.hex()}")
        bi_bytes = build_info.get("pkg_bytes")
        rep_bytes = pkg.get("bytes")
        audit.add(
            "out.pkg.bytes",
            "critical",
            str(pkg_bytes) == str(bi_bytes) and pkg_bytes == rep_bytes,
            f"actual={pkg_bytes} build_info={bi_bytes} report={rep_bytes}",
        )
        bi_sha = build_info.get("pkg_sha256")
        rep_sha = pkg.get("sha256")
        audit.add(
            "out.pkg.sha256",
            "critical",
            pkg_sha == bi_sha and pkg_sha == rep_sha,
            f"actual={pkg_sha} build_info={bi_sha} report={rep_sha}",
        )
        audit.add(
            "out.pkg.single_file_name",
            "critical",
            pkg_path.name == PKG_NAME and pkg_path.name == str(pkg.get("name") or ""),
            f"name={pkg_path.name} report={pkg.get('name')}",
        )
        audit.add(
            "out.pkg.not_test_label",
            "critical",
            "TEST" not in pkg_path.name.upper() and "TEST-INCOMPLETE" not in build_info_text.upper(),
            f"name={pkg_path.name}",
        )
    else:
        inputs["pkg"] = None
        for cid in (
            "out.pkg.magic",
            "out.pkg.bytes",
            "out.pkg.sha256",
            "out.pkg.single_file_name",
            "out.pkg.not_test_label",
        ):
            audit.add(cid, "critical", False, "pkg missing")

    # ------------------------------------------------------------------
    # Build/report status + labels
    # ------------------------------------------------------------------
    audit.add(
        "out.build_info.packaging_ok",
        "critical",
        build_info.get("packaging") == "ok",
        f"packaging={build_info.get('packaging')}",
    )
    audit.add(
        "out.report.status_ok",
        "critical",
        report.get("status") == "ok" and report.get("mode") == "full" and report.get("dry_run") is False,
        f"status={report.get('status')} mode={report.get('mode')} dry_run={report.get('dry_run')}",
    )
    audit.add(
        "out.split_release_disabled",
        "critical",
        build_info.get("split_release") == "0",
        f"split_release={build_info.get('split_release')}",
    )
    labels_ok = (
        build_info.get("content_id") == CONTENT_ID
        and build_info.get("title_id") == TITLE_ID
        and build_info.get("title") == TITLE
        and build_info.get("version") == VERSION
    )
    sfo_fields = ((pkg.get("sfo") or {}).get("fields") or {})
    sfo_ok = (
        sfo_fields.get("CONTENT_ID") == CONTENT_ID
        and sfo_fields.get("TITLE_ID") == TITLE_ID
        and sfo_fields.get("TITLE") == TITLE
        and sfo_fields.get("VERSION") == VERSION
    )
    audit.add(
        "out.labels",
        "critical",
        labels_ok and sfo_ok,
        f"build_info_ok={labels_ok} sfo={sfo_fields}",
    )

    # ------------------------------------------------------------------
    # Out-dir ELF identity + hygiene (the P0 shader-dir defect gate)
    # ------------------------------------------------------------------
    elf_sha = None
    if elf_path.is_file():
        data = elf_path.read_bytes()
        elf_sha = sha256_bytes(data)
        inputs["elf"] = {"path": str(elf_path), "bytes": len(data), "sha256": elf_sha}
        bi_elf = build_info.get("elf_sha256")
        rep_elf = ((app.get("elf") or {}).get("sha256"))
        audit.add(
            "out.elf.sha_consistent",
            "critical",
            elf_sha == bi_elf and elf_sha == rep_elf and len(data) == (app.get("elf") or {}).get("bytes"),
            f"actual={elf_sha} bytes={len(data)} build_info={bi_elf} report={rep_elf}",
        )
        audit.add(
            "out.elf.not_known_bad",
            "critical",
            elf_sha not in KNOWN_BAD_ELFS,
            f"sha={elf_sha} known_bad={KNOWN_BAD_ELFS.get(elf_sha)}",
        )
        if expect_elf_sha:
            audit.add(
                "out.elf.expected_sha",
                "critical",
                elf_sha == expect_elf_sha.lower(),
                f"actual={elf_sha} expected={expect_elf_sha.lower()}",
            )
        hits = _marker_hits(data, ELF_FORBIDDEN)
        audit.add(
            "out.elf.no_host_paths",
            "critical",
            not hits,
            f"host_marker_hits={hits} offsets={_find_marker_offsets(data, ELF_FORBIDDEN)}",
        )
        shader_dir_count = data.count(b"/app0/assets/shaders")
        audit.add(
            "out.elf.app0_shader_dir",
            "critical",
            shader_dir_count >= 1,
            f"'/app0/assets/shaders' occurrences={shader_dir_count}",
        )
        missing_names = [
            n for n in (b"clear.frag.sb", b"dg_2d.vert.sb", b"dg_2d.frag.sb") if data.count(n) == 0
        ]
        audit.add(
            "out.elf.shader_name_markers",
            "critical",
            not missing_names,
            f"missing={[m.decode() for m in missing_names]}",
        )
    else:
        inputs["elf"] = None
        for cid in (
            "out.elf.sha_consistent",
            "out.elf.not_known_bad",
            "out.elf.no_host_paths",
            "out.elf.app0_shader_dir",
            "out.elf.shader_name_markers",
        ):
            audit.add(cid, "critical", False, f"missing {elf_path}")

    # ------------------------------------------------------------------
    # Out-dir eboot (fSELF) identity
    # ------------------------------------------------------------------
    eboot_sha = None
    if eboot_path.is_file():
        eboot_data = eboot_path.read_bytes()
        eboot_sha = sha256_bytes(eboot_data)
        inputs["eboot"] = {"path": str(eboot_path), "bytes": len(eboot_data), "sha256": eboot_sha}
        bi_eb = build_info.get("eboot_sha256")
        rep_eb = ((app.get("eboot") or {}).get("sha256"))
        audit.add(
            "out.eboot.sha_consistent",
            "critical",
            eboot_sha == bi_eb and eboot_sha == rep_eb,
            f"actual={eboot_sha} build_info={bi_eb} report={rep_eb}",
        )
        audit.add(
            "out.eboot.magic",
            "critical",
            eboot_data[:4] == bytes.fromhex("4f153d1d"),
            f"magic={eboot_data[:4].hex()}",
        )
    else:
        inputs["eboot"] = None
        for cid in ("out.eboot.sha_consistent", "out.eboot.magic"):
            audit.add(cid, "critical", False, f"missing {eboot_path}")

    # ------------------------------------------------------------------
    # package-report validation claims
    # ------------------------------------------------------------------
    pv = validation.get("pkg_validate") or {}
    audit.add(
        "report.pkg_validate",
        "critical",
        pv.get("exit_code") == 0
        and pv.get("ok_checks") == EXPECTED_PKG_VALIDATE_OK
        and pv.get("fail_checks") == EXPECTED_PKG_VALIDATE_FAIL
        and pv.get("ok_types") == EXPECTED_PKG_VALIDATE_TYPES,
        f"exit={pv.get('exit_code')} ok={pv.get('ok_checks')} fail={pv.get('fail_checks')} "
        f"types={pv.get('ok_types')}",
    )
    pl = validation.get("pkg_listentries") or {}
    audit.add(
        "report.pkg_listentries",
        "critical",
        (pl.get("entries") or 0) >= EXPECTED_LISTENTRIES
        and pl.get("has_param_sfo") is True
        and pl.get("has_icon0_png") is True,
        f"entries={pl.get('entries')} param_sfo={pl.get('has_param_sfo')} icon0={pl.get('has_icon0_png')}",
    )
    pe = validation.get("pkg_extract") or {}
    audit.add(
        "report.pkg_extract",
        "critical",
        pe.get("exit_code") == 0
        and pe.get("checked_files") == EXPECTED_EXTRACT_CHECKED
        and pe.get("matched_files") == EXPECTED_EXTRACT_MATCHED
        and not pe.get("mismatches"),
        f"exit={pe.get('exit_code')} checked={pe.get('checked_files')} "
        f"matched={pe.get('matched_files')} mismatches={len(pe.get('mismatches') or [])}",
    )
    if build_log_path.is_file():
        log_text = build_log_path.read_text(encoding="utf-8", errors="replace")
        ok_lines = len(re.findall(r"\[OK\]", log_text))
        fail_lines = len(re.findall(r"\[FAIL\]", log_text))
        audit.add(
            "out.build_log.validate_lines",
            "critical",
            ok_lines == EXPECTED_PKG_VALIDATE_OK and fail_lines == 0,
            f"[OK]={ok_lines} [FAIL]={fail_lines}",
        )
    else:
        audit.add("out.build_log.validate_lines", "metadata", False, f"missing {build_log_path}")

    # ------------------------------------------------------------------
    # staging report counts
    # ------------------------------------------------------------------
    audit.add(
        "report.staging.counts",
        "critical",
        staging.get("file_count") == EXPECTED_STAGE_FILES
        and staging.get("asset_file_count") == EXPECTED_STAGE_ASSETS
        and staging.get("extra_asset_file_count") == EXPECTED_EXTRAS
        and report.get("extra_asset_file_count") == EXPECTED_EXTRAS
        and staging.get("extra_asset_total_bytes") == EXPECTED_EXTRA_BYTES
        and report.get("extra_asset_total_bytes") == EXPECTED_EXTRA_BYTES,
        f"files={staging.get('file_count')} assets={staging.get('asset_file_count')} "
        f"extras={staging.get('extra_asset_file_count')}/{report.get('extra_asset_file_count')} "
        f"extra_bytes={staging.get('extra_asset_total_bytes')}/{report.get('extra_asset_total_bytes')}",
    )

    # build-info consistency (known metadata bugs in the active build script)
    audit.add(
        "build_info.extra_file_count_total",
        "metadata",
        str(build_info.get("extra_file_count")) == str(EXPECTED_EXTRAS),
        f"extra_file_count={build_info.get('extra_file_count')} expected={EXPECTED_EXTRAS} "
        f"(extra_file_list_count={build_info.get('extra_file_list_count')})",
    )
    if build_info.get("extra_file_list"):
        audit.add(
            "build_info.extra_file_list_count",
            "critical",
            str(build_info.get("extra_file_list_count")) == str(EXPECTED_EXTRA_LIST_LINES),
            f"extra_file_list_count={build_info.get('extra_file_list_count')} "
            f"expected={EXPECTED_EXTRA_LIST_LINES}",
        )
    bi_manifest_sha = build_info.get("prepared_movies_manifest_sha256")
    audit.add(
        "build_info.prepared_manifest_sha",
        "metadata",
        bi_manifest_sha == EXPECTED_MANIFEST_SHA,
        f"prepared_movies_manifest_sha256={bi_manifest_sha} expected={EXPECTED_MANIFEST_SHA}",
    )
    bi_extra_sha = build_info.get("extra_asset_file_count")
    audit.add(
        "build_info.extra_asset_file_count",
        "critical",
        str(bi_extra_sha) == str(EXPECTED_EXTRAS),
        f"extra_asset_file_count={bi_extra_sha} expected={EXPECTED_EXTRAS}",
    )

    # ------------------------------------------------------------------
    # SHA256SUMS.txt self-check (out dir files)
    # ------------------------------------------------------------------
    if sums_path.is_file():
        sums_text = sums_path.read_text(encoding="utf-8", errors="replace")
        bad = []
        checked = 0
        listed = set()
        for line in sums_text.splitlines():
            line = line.strip()
            if not line:
                continue
            m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
            if not m:
                bad.append(f"unparsable:{line[:60]}")
                continue
            want, name = m.group(1).lower(), m.group(2).strip()
            listed.add(name)
            fp = out_dir / name
            if not fp.is_file():
                bad.append(f"missing:{name}")
                continue
            got = sha256_file(fp)
            checked += 1
            if got != want:
                bad.append(f"mismatch:{name}")
        audit.add(
            "out.sha256sums",
            "critical",
            not bad and PKG_NAME in listed and checked >= 1,
            f"checked={checked} listed={len(listed)} bad={bad[:8]}",
        )
    else:
        audit.add("out.sha256sums", "critical", False, f"missing {sums_path}")

    # ------------------------------------------------------------------
    # Staging/extract checks
    # ------------------------------------------------------------------
    if extract_dir is not None:
        audit.add("inputs.extract_dir", "critical", extract_dir.is_dir(), str(extract_dir))
        uroot = extract_dir / "uroot" if (extract_dir / "uroot").is_dir() else extract_dir
        inputs["extract_uroot"] = str(uroot)
        if uroot.is_dir():
            all_files = [p for p in uroot.rglob("*") if p.is_file()]
            audit.add(
                "extract.uroot_file_count",
                "critical",
                len(all_files) == EXPECTED_EXTRACT_CHECKED + 1,
                f"files={len(all_files)} expected={EXPECTED_EXTRACT_CHECKED + 1} "
                f"(421 checked + 1 extra PkgTool file)",
            )

            # extracted eboot identity + hygiene
            ex_eboot = uroot / "eboot.bin"
            if ex_eboot.is_file():
                ex_eboot_data = ex_eboot.read_bytes()
                ex_eboot_sha = sha256_bytes(ex_eboot_data)
                audit.add(
                    "extract.eboot.sha_matches_out",
                    "critical",
                    eboot_sha is not None and ex_eboot_sha == eboot_sha,
                    f"extract={ex_eboot_sha} out={eboot_sha}",
                )
                ex_hits = _marker_hits(ex_eboot_data, EBOOT_FORBIDDEN)
                audit.add(
                    "extract.eboot.no_host_paths",
                    "critical",
                    not ex_hits,
                    f"host_marker_hits={ex_hits} "
                    f"offsets={_find_marker_offsets(ex_eboot_data, EBOOT_FORBIDDEN)}",
                )
                audit.add(
                    "extract.eboot.shader_dir",
                    "critical",
                    ex_eboot_data.count(b"/app0/assets/shaders") >= 1
                    and ex_eboot_data.count(b"clear.frag.sb") >= 1,
                    f"'/app0/assets/shaders'={ex_eboot_data.count(b'/app0/assets/shaders')} "
                    f"'clear.frag.sb'={ex_eboot_data.count(b'clear.frag.sb')}",
                )
            else:
                audit.add("extract.eboot.sha_matches_out", "critical", False, f"missing {ex_eboot}")
                audit.add("extract.eboot.no_host_paths", "critical", False, f"missing {ex_eboot}")
                audit.add("extract.eboot.shader_dir", "critical", False, f"missing {ex_eboot}")

            # 3 pinned boot files
            for rel, (exp_bytes, exp_sha) in EXPECTED_BOOT_PINS.items():
                fp = uroot / rel
                if fp.is_file():
                    b = fp.stat().st_size
                    s = sha256_file(fp)
                    ok = b == exp_bytes and s == exp_sha
                    detail = f"bytes={b}/{exp_bytes} sha={s}/{exp_sha}"
                else:
                    ok = False
                    detail = f"missing {fp}"
                audit.add(f"extract.boot_pin[{rel}]", "critical", ok, detail)

            # 3 identical manifest copies + canonical pin + semantics
            copies = [uroot / rel for rel in MANIFEST_COPIES]
            present = [p for p in copies if p.is_file()]
            audit.add(
                "extract.manifest.copies_present",
                "critical",
                len(present) == len(MANIFEST_COPIES),
                f"present={len(present)}/{len(MANIFEST_COPIES)}",
            )
            if present:
                hashes = {p: sha256_file(p) for p in present}
                uniq = set(hashes.values())
                sizes = {p.stat().st_size for p in present}
                audit.add(
                    "extract.manifest.copies_identical",
                    "critical",
                    len(uniq) == 1 and len(sizes) == 1,
                    f"unique_hashes={sorted(uniq)} sizes={sorted(sizes)}",
                )
                man_sha = next(iter(uniq))
                man_bytes = next(iter(sizes))
                audit.add(
                    "extract.manifest.size",
                    "critical",
                    man_bytes == EXPECTED_MANIFEST_BYTES,
                    f"bytes={man_bytes} expected={EXPECTED_MANIFEST_BYTES}",
                )
                if pin_canonical_manifest:
                    audit.add(
                        "extract.manifest.canonical_sha",
                        "critical",
                        man_sha == EXPECTED_MANIFEST_SHA,
                        f"sha={man_sha} expected_canonical={EXPECTED_MANIFEST_SHA}",
                    )
                else:
                    audit.add(
                        "extract.manifest.canonical_sha",
                        "metadata",
                        True,
                        f"sha={man_sha} canonical-pin disabled",
                    )
                # semantic checks
                try:
                    man = json.loads((present[0]).read_text(encoding="utf-8", errors="replace"))
                except Exception as exc:  # noqa: BLE001
                    man = None
                    audit.add("extract.manifest.semantics", "critical", False, f"parse error: {exc}")
                if man is not None:
                    videos = man.get("videos") or []
                    res_set = set()
                    tot = 0
                    bad_videos = []
                    digest_lines = []
                    byte_pins = {}
                    for ve in videos:
                        out = ve.get("output") or {}
                        res_set.add((out.get("width"), out.get("height")))
                        ob = out.get("bytes")
                        tot += ob if isinstance(ob, int) else 0
                        if out.get("width") != 1280 or out.get("height") != 720:
                            bad_videos.append(ve.get("index"))
                        digest_lines.append(
                            "{}\t{}\t{}\t{}\t{}\n".format(
                                ve.get("index"),
                                ve.get("action"),
                                (ve.get("input") or {}).get("sha256"),
                                out.get("sha256"),
                                out.get("bytes"),
                            )
                        )
                        byte_pins[ve.get("output_relpath")] = (out.get("bytes"), out.get("sha256"))
                    pack_digest = sha256_bytes("".join(digest_lines).encode("ascii"))
                    summary = man.get("summary") or {}
                    semantic_ok = (
                        man.get("schema") == "dgps4.prepared-movies.v1"
                        and man.get("policy") == "uniform720"
                        and len(videos) == EXPECTED_MOVIE_COUNT
                        and res_set == {(1280, 720)}
                        and tot == EXPECTED_MOVIE_BYTES
                        and summary.get("passed") == EXPECTED_MOVIE_COUNT
                        and summary.get("failed") == 0
                        and summary.get("output_bytes") == EXPECTED_MOVIE_BYTES
                        and summary.get("outputs") == EXPECTED_MOVIE_COUNT
                        and pack_digest == EXPECTED_MANIFEST_PACK_DIGEST
                        and (man.get("source_manifest") or {}).get("sha256") == EXPECTED_SOURCE_MANIFEST_SHA
                    )
                    audit.add(
                        "extract.manifest.semantics",
                        "critical",
                        semantic_ok,
                        f"videos={len(videos)} resolutions={sorted(res_set)} out_bytes={tot} "
                        f"passed={summary.get('passed')} failed={summary.get('failed')} "
                        f"pack_digest={pack_digest}",
                    )
                else:
                    byte_pins = {}
            else:
                man = None
                byte_pins = {}
                for cid in (
                    "extract.manifest.copies_identical",
                    "extract.manifest.size",
                    "extract.manifest.canonical_sha",
                    "extract.manifest.semantics",
                ):
                    audit.add(cid, "critical", False, "manifest copies missing")

            # 7 shader pins
            shader_dir = uroot / "assets" / "shaders"
            shader_files = sorted(p.name for p in shader_dir.glob("*.sb")) if shader_dir.is_dir() else []
            audit.add(
                "extract.shaders.file_set",
                "critical",
                set(shader_files) == set(EXPECTED_SHADER_PINS),
                f"found={shader_files} expected={sorted(EXPECTED_SHADER_PINS)}",
            )
            for name, (exp_bytes, exp_sha) in EXPECTED_SHADER_PINS.items():
                fp = shader_dir / name
                if fp.is_file():
                    b = fp.stat().st_size
                    s = sha256_file(fp)
                    ok = b == exp_bytes and s == exp_sha
                    detail = f"bytes={b}/{exp_bytes} sha={s}/{exp_sha}"
                else:
                    ok = False
                    detail = "missing"
                audit.add(f"extract.shader[{name}]", "critical", ok, detail)

            # 85 movies: names, sizes, hashes against embedded manifest
            movie_dir = uroot / "movies"
            movie_files = sorted(p for p in movie_dir.glob("movie_*.mp4")) if movie_dir.is_dir() else []
            tot_bytes = sum(p.stat().st_size for p in movie_files)
            manifest_movies = [k for k in (byte_pins or {}) if k]
            missing = []
            bad_movies = []
            for rel, (exp_b, exp_s) in (byte_pins or {}).items():
                if not rel:
                    continue
                rel2 = rel[len("movies/"):] if rel.startswith("movies/") else rel
                fp = movie_dir / rel2
                if not fp.is_file():
                    missing.append(rel2)
                    continue
                if fp.stat().st_size != exp_b:
                    bad_movies.append(f"{rel2}:size")
                    continue
                if sha256_file(fp) != exp_s:
                    bad_movies.append(f"{rel2}:sha")
            audit.add(
                "extract.movies.count_and_total",
                "critical",
                len(movie_files) == EXPECTED_MOVIE_COUNT and tot_bytes == EXPECTED_MOVIE_BYTES,
                f"count={len(movie_files)} total_bytes={tot_bytes}",
            )
            audit.add(
                "extract.movies.pins_vs_manifest",
                "critical",
                bool(byte_pins) and not missing and not bad_movies and len(byte_pins) == EXPECTED_MOVIE_COUNT,
                f"pins={len(byte_pins)} missing={missing[:5]} bad={bad_movies[:8]}",
            )

            # staging report pins vs extracted files
            extras = staging.get("extras") or []
            extra_bad = []
            extra_checked = 0
            for item in extras:
                rel = item.get("path")
                fp = uroot / rel
                if not fp.is_file():
                    extra_bad.append(f"missing:{rel}")
                    continue
                if fp.stat().st_size != item.get("bytes"):
                    extra_bad.append(f"size:{rel}")
                    continue
                if sha256_file(fp) != item.get("sha256"):
                    extra_bad.append(f"sha:{rel}")
                    continue
                extra_checked += 1
            audit.add(
                "extract.extras.pins_vs_report",
                "critical",
                len(extras) == EXPECTED_EXTRAS and extra_checked == EXPECTED_EXTRAS and not extra_bad,
                f"report_extras={len(extras)} verified={extra_checked} bad={extra_bad[:8]}",
            )

            assets = staging.get("assets") or []
            asset_bad = []
            asset_sizes = 0
            asset_hashed = 0
            for item in assets:
                rel = item.get("path")
                fp = uroot / rel
                if not fp.is_file():
                    asset_bad.append(f"missing:{rel}")
                    continue
                if fp.stat().st_size != item.get("bytes"):
                    asset_bad.append(f"size:{rel}")
                    continue
                asset_sizes += 1
                if item.get("bytes", 0) <= BIG_ASSET_SHA_LIMIT:
                    if sha256_file(fp) != item.get("sha256"):
                        asset_bad.append(f"sha:{rel}")
                        continue
                    asset_hashed += 1
            audit.add(
                "extract.assets.pins_vs_report",
                "critical",
                len(assets) == EXPECTED_STAGE_ASSETS and asset_sizes == EXPECTED_STAGE_ASSETS and not asset_bad,
                f"report_assets={len(assets)} size_ok={asset_sizes} sha_hashed={asset_hashed} "
                f"(<= {BIG_ASSET_SHA_LIMIT} B) bad={asset_bad[:8]}",
            )

            # staging.files coverage in uroot (all but generated-sfo)
            files_entries = staging.get("files") or []
            missing_staged = []
            footer_kinds = {"generated-sfo", "icon"}  # PKG header entries, not in uroot
            for item in files_entries:
                if item.get("kind") in footer_kinds:
                    continue
                rel = item.get("path")
                fp = uroot / rel
                if not fp.is_file() or fp.stat().st_size != item.get("bytes"):
                    missing_staged.append(rel)
            audit.add(
                "extract.staging_files_present",
                "critical",
                len(files_entries) == EXPECTED_STAGE_FILES and not missing_staged,
                f"staging_entries={len(files_entries)} (footer kinds skipped={sorted(footer_kinds)}) "
                f"missing_or_size={missing_staged[:8]}",
            )

            # host-path leak scan on extracted text/JSON/small files
            leak_hits = []
            scanned = 0
            scanned_bytes = 0
            for p in all_files:
                if p.suffix.lower() not in TEXT_EXTENSIONS:
                    continue
                if p.stat().st_size > TEXT_SIZE_LIMIT:
                    continue
                data = p.read_bytes()
                scanned += 1
                scanned_bytes += len(data)
                text = data.decode("latin-1")
                hits = sorted(set(m.group(0) for m in TEXT_LEAK_RE.finditer(text)))
                if hits:
                    leak_hits.append({"path": str(p.relative_to(uroot)), "hits": hits})
                if scanned_bytes > 64 * 1024 * 1024:
                    break
            audit.add(
                "extract.text_host_path_scan",
                "critical",
                not leak_hits,
                f"scanned_files={scanned} scanned_bytes={scanned_bytes} leak_hits={leak_hits[:8]}",
            )
        else:
            for cid in (
                "extract.uroot_file_count",
                "extract.eboot.sha_matches_out",
                "extract.eboot.no_host_paths",
                "extract.eboot.shader_dir",
                "extract.manifest.copies_present",
                "extract.movies.count_and_total",
                "extract.movies.pins_vs_manifest",
                "extract.extras.pins_vs_report",
                "extract.assets.pins_vs_report",
                "extract.staging_files_present",
                "extract.text_host_path_scan",
            ):
                audit.add(cid, "critical", False, f"uroot missing: {uroot}")
            for rel in EXPECTED_BOOT_PINS:
                audit.add(f"extract.boot_pin[{rel}]", "critical", False, "uroot missing")
            for name in EXPECTED_SHADER_PINS:
                audit.add(f"extract.shader[{name}]", "critical", False, "uroot missing")
    else:
        audit.add("inputs.extract_dir", "metadata", False, "not supplied (--extract-dir)")

    # staging dir presence + count + full content pins vs report (optional)
    if stage_dir is not None:
        audit.add("inputs.stage_dir", "critical", stage_dir.is_dir(), str(stage_dir))
        if stage_dir.is_dir():
            stage_files = [p for p in stage_dir.rglob("*") if p.is_file()]
            non_gp4 = [p for p in stage_files if p.name != "pkg.gp4"]
            audit.add(
                "stage.file_count",
                "critical",
                len(non_gp4) == EXPECTED_STAGE_FILES and len(stage_files) == EXPECTED_STAGE_FILES + 1,
                f"files={len(stage_files)} (incl pkg.gp4) non_gp4={len(non_gp4)} "
                f"expected={EXPECTED_STAGE_FILES}+pkg.gp4",
            )
            files_entries = staging.get("files") or []
            stage_bad = []
            stage_checked = 0
            stage_hashed_bytes = 0
            for item in files_entries:
                rel = item.get("path")
                fp = stage_dir / rel
                if not fp.is_file():
                    stage_bad.append(f"missing:{rel}")
                    continue
                if fp.stat().st_size != item.get("bytes"):
                    stage_bad.append(f"size:{rel}")
                    continue
                if sha256_file(fp) != item.get("sha256"):
                    stage_bad.append(f"sha:{rel}")
                    continue
                stage_checked += 1
                stage_hashed_bytes += item.get("bytes") or 0
            audit.add(
                "stage.content_pins",
                "critical",
                len(files_entries) == EXPECTED_STAGE_FILES
                and stage_checked == EXPECTED_STAGE_FILES
                and not stage_bad,
                f"entries={len(files_entries)} verified={stage_checked} bytes_hashed={stage_hashed_bytes} "
                f"bad={stage_bad[:8]}",
            )

    counts = audit.counts()
    verdict = "PASS" if counts["failed"] == 0 else "FAIL"
    if counts["critical_failed"] == 0 and counts["metadata_failed"] > 0:
        verdict = "FAIL"
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict,
        "counts": counts,
        "inputs": inputs,
        "pins": {
            "expect_elf_sha": expect_elf_sha,
            "canonical_manifest_sha": EXPECTED_MANIFEST_SHA if pin_canonical_manifest else None,
            "known_bad_elfs": KNOWN_BAD_ELFS,
            "known_good_f5f288ed": KNOWN_GOOD_ELF_F5F288ED,
            "shader_manifest_sha": expect_shader_manifest,
        },
        "checks": audit.checks,
        "failed": [c for c in audit.checks if not c["ok"]],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", required=True, help="build output dir (build-info.txt, package-report.json, .pkg, elf)")
    parser.add_argument("--stage-dir", default=None, help="package-work/stage dir (optional)")
    parser.add_argument("--extract-dir", default=None, help="package-work/extract dir or its uroot (optional)")
    parser.add_argument(
        "--expect-elf-sha256",
        default=None,
        help="pin the expected ELF sha256 (e.g. F5F288ED... for the clean rebuilt ELF)",
    )
    parser.add_argument(
        "--allow-noncanonical-manifest",
        action="store_true",
        help="demote the 370f53cf canonical manifest pin to metadata (default: critical pin)",
    )
    parser.add_argument("--json-out", default=None, help="write JSON result here")
    parser.add_argument("--json", action="store_true", help="print full JSON result to stdout")
    parser.add_argument("--quiet", action="store_true", help="print only the summary line")
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir)
    if not out_dir.is_dir():
        print(f"audit_final_build_agent21: out dir not found: {out_dir}", file=sys.stderr)
        return 2
    stage_dir = Path(args.stage_dir) if args.stage_dir else None
    extract_dir = Path(args.extract_dir) if args.extract_dir else None

    result = run_audit(
        out_dir=out_dir,
        stage_dir=stage_dir,
        extract_dir=extract_dir,
        expect_elf_sha=args.expect_elf_sha256,
        pin_canonical_manifest=not args.allow_noncanonical_manifest,
    )
    if args.json_out:
        outp = Path(args.json_out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    elif args.quiet:
        c = result["counts"]
        print(
            f"VERDICT={result['verdict']} passed={c['passed']}/{c['total']} "
            f"critical_failed={c['critical_failed']} metadata_failed={c['metadata_failed']}"
        )
        for c in result["failed"]:
            print(f"FAIL [{c['severity']}] {c['id']}: {c['detail']}")
    else:
        c = result["counts"]
        print(f"audit_final_build_agent21: {result['verdict']} ({c['passed']}/{c['total']} checks passed)")
        for c_item in result["checks"]:
            status = "PASS" if c_item["ok"] else "FAIL"
            print(f"  [{status}] ({c_item['severity']}) {c_item['id']}: {c_item['detail']}")
        if result["failed"]:
            print(f"\nFAILED CHECKS: {len(result['failed'])}")
            for c_item in result["failed"]:
                print(f"  - [{c_item['severity']}] {c_item['id']}: {c_item['detail']}")
        print(f"\nVERDICT: {result['verdict']}")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
