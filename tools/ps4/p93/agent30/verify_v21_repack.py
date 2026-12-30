#!/usr/bin/env python3
"""p93 agent-30 helper: independent PKG v2.1 repack verification (fail-closed).

This tool is the deterministic evidence checker for the p93 helper slice
"independent verification of PKG v2.1 build (reproducible commands/hashes/
verifier results)".  It does not build the PKG itself; the build commands are
recorded in ``reports/helpers/p93-agent-30.md`` and the resulting artifact trees
are passed in explicitly.  Every expectation below is pinned from observed
v2.0 / p28 / p92 anchors; missing, malformed or mismatching inputs fail a check.

Subcommands
-----------
``v20-control``
    Verify the published v2.0 release as the pipeline control: 7 downloaded
    release assets, split manifest/SHA256SUMS, joined PKG hash/size, OpenOrbis
    PkgTool ``pkg_validate`` (28 OK / 0 FAIL) and ``pkg_listentries``, full
    ``pkg_extract`` parity (106 staged files + generated keystone), 6 extras
    (5 baseline shaders + prepared_movies_manifest.json), versioned bundle-v2
    reference anchors, and the v2.0 ELF/eboot anchors that v2.1 must replace.

``v21-verify``
    Verify an independent rebuild of PKG v2.1 from the final p92 runtime ELF
    and shaders and cross-check it against the published v2.1 release assets:
    final ELF identity, 7-shader manifest (5 baseline + dg_scene3d pair),
    bundle-v2 reference/payload integrity, independent rebuild report/logs and
    split release, owner downloaded assets (GitHub digests + release manifest +
    SHA256SUMS), owner joined PKG (PkgTool validate/listentries/extract parity
    108 staged files + keystone), owner package-report/build-info/reproduce.sh
    consistency, deterministic anchor equality between independent rebuild and
    owner build (ELF, eboot, extras, staged file hash set, bundle anchors,
    pkg_validate 28/0, extract 108/108), and the p30 release verifier.

Exit codes: 0 = every check PASS, 2 = at least one check FAIL, 1 = usage/IO.
No original game payload is written by this tool; it only reads work dirs and
writes the small JSON evidence document.

Schema: ``dgps4.p93.agent30-repack-verification/1``.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.agent30-repack-verification/1"
CONTROL_SCHEMA = "dgps4.p93.agent30-v20-control/1"

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PKG_MAGIC = "7f434e54"
ELF_MAGIC = "7f454c46"

# ---- Published v2.0 anchors (pipeline control) -----------------------------
V20_TAG = "ps4-fake-pkg-v2.0"
V20_ASSET_COUNT = 7
V20_ASSET_BYTES = 2574936406
V20_PKG_BYTES = 2574843904
V20_PKG_SHA256 = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"
V20_ELF_BYTES = 4212768
V20_ELF_SHA256 = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
V20_EBOOT_BYTES = 3142016
V20_EBOOT_SHA256 = "b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f"
V20_EXTRACT_CHECKED = 106
V20_EXTRAS = 6
V20_STAGE_FILE_COUNT = 108

# ---- Versioned bundle reference bundle-uniform720-v2 (unchanged in v2.1) ---
BUNDLE_LABEL = "bundle-uniform720-v2"
BUNDLE_BUILD_ID = "game-bundle-v2"
BUNDLE_PACKS = 10
BUNDLE_ENTRIES = 2681
BUNDLE_PACKED_ENTRIES = 2596
BUNDLE_LOOSE_ENTRIES = 85
BUNDLE_PACK_BYTES = 2444803422
BUNDLE_LOOSE_BYTES = 118386369
BUNDLE_TOTAL_BYTES = 2563189791
BUNDLE_BUDGET_BYTES = 2684354560
BUNDLE_HEADROOM_BYTES = 121164769
BUNDLE_LOCK_BUILD_ID = "game-bundle-v2"
BUNDLE_EXPECTED_HASHES = {
    "SHA256SUMS": "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8",
    "bundle_lock.json": "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43",
    "manifest.json": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
    "sha256_index.json": "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6",
}
REFERENCE_JSON_SHA256 = "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"
PREPARED_MANIFEST_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
PREPARED_MANIFEST_BYTES = 165744

# ---- GNM shader binaries ----------------------------------------------------
BASELINE_SHADERS: dict[str, tuple[int, str]] = {
    "clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}
SCENE3D_SHADERS: dict[str, tuple[int, str]] = {
    "dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
}
EXPECTED_SHADERS_V21: dict[str, tuple[int, str]] = {**BASELINE_SHADERS, **SCENE3D_SHADERS}


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, cid: str, passed: bool, detail: str, **data: Any) -> bool:
        item: dict[str, Any] = {
            "id": cid,
            "status": "PASS" if passed else "FAIL",
            "detail": detail,
        }
        if data:
            item["data"] = data
        self.items.append(item)
        return bool(passed)

    @property
    def failed(self) -> list[dict[str, Any]]:
        return [i for i in self.items if i["status"] != "PASS"]

    def summary(self) -> dict[str, Any]:
        total = len(self.items)
        passed = total - len(self.failed)
        return {
            "total": total,
            "passed": passed,
            "failed": len(self.failed),
            "ok": len(self.failed) == 0 and total > 0,
        }


def sha256_file(path: Path, block: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(block), b""):
            h.update(chunk)
    return h.hexdigest()


def file_record(path: Path) -> dict[str, Any]:
    return {"name": path.name, "bytes": path.stat().st_size, "sha256": sha256_file(path)}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def parse_pkg_validate_log(text: str) -> tuple[int, int]:
    ok = len(re.findall(r"^\[OK\]", text, re.M))
    fail = len(re.findall(r"^\[FAIL\]", text, re.M))
    return ok, fail


def parse_pkg_listentries(text: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for line in text.splitlines():
        m = re.match(r"^\s*0x[0-9A-Fa-f]+\s+0x[0-9A-Fa-f]+\s+[0-9A-Fa-f]{8}\s+\d+\s+(?:\d+\s+)?(\S+)\s*$", line)
        if m:
            entries.append({"raw": line.strip(), "name": m.group(1)})
    return entries


def parse_sha256sums_text(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if not m:
            continue
        out[m.group(2).strip()] = m.group(1).lower()
    return out


def parse_sha256sums_file(path: Path) -> dict[str, str]:
    return parse_sha256sums_text(path.read_text(encoding="utf-8", errors="replace"))


def run_cmd(cmd: list[str], *, env: dict[str, str] | None = None, timeout: int = 1800) -> dict[str, Any]:
    merged = os.environ.copy()
    if env:
        merged.update(env)
    proc = subprocess.run(cmd, capture_output=True, text=True, env=merged, timeout=timeout)
    return {"cmd": cmd, "returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}


def magic_of(path: Path) -> str:
    with path.open("rb") as fh:
        return fh.read(4).hex()


def run_pkgtool(pkgtool: Path, args: list[str], timeout: int = 600) -> dict[str, Any]:
    env = {"DOTNET_ROLL_FORWARD": "Major", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"}
    res = run_cmd([str(pkgtool), *args], env=env, timeout=timeout)
    return res


def check_pkgtool_validate(checks: Checks, cid: str, pkgtool: Path, pkg: Path) -> None:
    res = run_pkgtool(pkgtool, ["pkg_validate", str(pkg)], timeout=300)
    text = res["stdout"] + "\n" + res["stderr"]
    ok, fail = parse_pkg_validate_log(text)
    checks.add(
        f"{cid}.exit",
        res["returncode"] == 0,
        f"pkg_validate exit={res['returncode']}",
    )
    checks.add(
        f"{cid}.checks",
        ok == 28 and fail == 0,
        f"pkg_validate OK={ok} FAIL={fail} (expected 28 OK / 0 FAIL)",
        ok=ok,
        fail=fail,
    )


def check_pkgtool_listentries(checks: Checks, cid: str, pkgtool: Path, pkg: Path) -> None:
    res = run_pkgtool(pkgtool, ["pkg_listentries", str(pkg)], timeout=300)
    text = res["stdout"] + "\n" + res["stderr"]
    entries = parse_pkg_listentries(text)
    names = {e["name"] for e in entries}
    checks.add(
        f"{cid}.exit",
        res["returncode"] == 0 and len(entries) >= 14,
        f"pkg_listentries exit={res['returncode']} entries={len(entries)}",
    )
    checks.add(
        f"{cid}.param_icon",
        "PARAM_SFO" in names and "ICON0_PNG" in names,
        f"PARAM_SFO={'PARAM_SFO' in names} ICON0_PNG={'ICON0_PNG' in names}",
    )


def verify_reference_dir(checks: Checks, cid: str, reference_dir: Path) -> bool:
    files = ["manifest.json", "bundle_lock.json", "sha256_index.json", "SHA256SUMS", "reference.json"]
    missing = [f for f in files if not (reference_dir / f).is_file()]
    if not checks.add(f"{cid}.files", not missing, f"missing={missing}"):
        return False
    for name, expected in BUNDLE_EXPECTED_HASHES.items():
        got = sha256_file(reference_dir / name)
        checks.add(f"{cid}.{name}", got == expected, f"{name} sha256={got}")
    ref = load_json(reference_dir / "reference.json")
    ref_sha = sha256_file(reference_dir / "reference.json")
    checks.add(
        f"{cid}.reference_json",
        ref_sha == REFERENCE_JSON_SHA256,
        f"reference.json sha256={ref_sha}",
    )
    checks.add(
        f"{cid}.reference_label",
        ref.get("label") == BUNDLE_LABEL and ref.get("schema") == "dg.ps4-bundle-reference/1",
        f"label={ref.get('label')} schema={ref.get('schema')}",
    )
    expected_counts = ref.get("counts") or {}
    expected_totals = ref.get("totals") or {}
    counts_ok = (
        ref.get("build_id") == BUNDLE_BUILD_ID
        and ref.get("budget_bytes") == BUNDLE_BUDGET_BYTES
        and expected_counts.get("packs") == BUNDLE_PACKS
        and expected_counts.get("entries") == BUNDLE_ENTRIES
        and expected_counts.get("loose_entries") == BUNDLE_LOOSE_ENTRIES
    )
    totals_ok = (
        expected_totals.get("pack_bytes") == BUNDLE_PACK_BYTES
        and expected_totals.get("loose_bytes") == BUNDLE_LOOSE_BYTES
        and expected_totals.get("total_bytes") == BUNDLE_TOTAL_BYTES
    )
    ref_files = ref.get("files") or {}
    files_ok = all(
        (ref_files.get(name) or {}).get("sha256") == expected
        for name, expected in BUNDLE_EXPECTED_HASHES.items()
    )
    checks.add(f"{cid}.counts", counts_ok, f"build_id={ref.get('build_id')} counts={expected_counts}")
    checks.add(f"{cid}.totals", totals_ok, f"totals={expected_totals}")
    checks.add(f"{cid}.files_map", files_ok, f"files={sorted(ref_files)}")
    return not checks.failed


def verify_bundle_payload(checks: Checks, cid: str, bundle_dir: Path) -> None:
    init = [f for f in ("manifest.json", "bundle_lock.json", "sha256_index.json", "SHA256SUMS") if not (bundle_dir / f).is_file()]
    if not checks.add(f"{cid}.files", not init, f"missing={init}"):
        return
    for name, expected in BUNDLE_EXPECTED_HASHES.items():
        got = sha256_file(bundle_dir / name)
        checks.add(f"{cid}.{name}", got == expected, f"{name} sha256={got}")
    sums = parse_sha256sums_file(bundle_dir / "SHA256SUMS")
    # SHA256SUMS covers the 96 payload files (10 packs + 85 movies + manifest? v2.0=96 lines).
    packs = sorted(p for p in bundle_dir.glob("packs/*.dgpack"))
    videos = sorted((bundle_dir / "video").glob("*.mp4"))
    checks.add(
        f"{cid}.layout",
        len(packs) == BUNDLE_PACKS and len(videos) == BUNDLE_LOOSE_ENTRIES and len(sums) == 96,
        f"packs={len(packs)} videos={len(videos)} sums_entries={len(sums)}",
    )
    mismatches: list[str] = []
    checked = 0
    for rel in ["manifest.json", *[str(p.relative_to(bundle_dir)).replace("\\", "/") for p in packs],
                *[str(p.relative_to(bundle_dir)).replace("\\", "/") for p in videos]]:
        expected = sums.get(rel)
        path = bundle_dir / rel
        if expected is None or not path.is_file():
            mismatches.append(f"missing {rel}")
            continue
        checked += 1
        if sha256_file(path) != expected:
            mismatches.append(f"hash {rel}")
    checks.add(
        f"{cid}.payloads",
        not mismatches and checked == 96,
        f"checked={checked} mismatches={mismatches[:10]}",
    )


def expected_extras_v21() -> list[dict[str, Any]]:
    out = [
        {"path": f"assets/shaders/{name}", "bytes": size, "sha256": sha, "kind": "shader"}
        for name, (size, sha) in sorted(EXPECTED_SHADERS_V21.items())
    ]
    out.append({
        "path": "assets/prepared_movies_manifest.json",
        "bytes": PREPARED_MANIFEST_BYTES,
        "sha256": PREPARED_MANIFEST_SHA256,
        "kind": "extra",
    })
    return sorted(out, key=lambda e: e["path"])


def expected_extras_v20() -> list[dict[str, Any]]:
    out = [
        {"path": f"assets/shaders/{name}", "bytes": size, "sha256": sha, "kind": "shader"}
        for name, (size, sha) in sorted(BASELINE_SHADERS.items())
    ]
    out.append({
        "path": "assets/prepared_movies_manifest.json",
        "bytes": PREPARED_MANIFEST_BYTES,
        "sha256": PREPARED_MANIFEST_SHA256,
        "kind": "extra",
    })
    return sorted(out, key=lambda e: e["path"])


def verify_shader_manifest(checks: Checks, cid: str, manifest_path: Path, shader_dir: Path) -> dict[str, tuple[int, str]]:
    if not checks.add(f"{cid}.exists", manifest_path.is_file() and shader_dir.is_dir(), f"{manifest_path} | {shader_dir}"):
        return {}
    manifest = load_json(manifest_path)
    shaders = manifest.get("shaders")
    if not checks.add(f"{cid}.parse", isinstance(shaders, list) and len(shaders) == 7, f"schema={manifest.get('schema')} shader_entries={len(shaders) if isinstance(shaders, list) else None}"):
        return {}
    entries: dict[str, tuple[int, str]] = {}
    for e in shaders:
        name = e.get("file")
        if isinstance(name, str):
            entries[name] = (int(e.get("size", -1)), str(e.get("sha256", "")))
    checks.add(
        f"{cid}.set",
        set(entries) == set(EXPECTED_SHADERS_V21),
        f"names={sorted(entries)}",
    )
    for name, (exp_size, exp_sha) in sorted(EXPECTED_SHADERS_V21.items()):
        got = entries.get(name)
        checks.add(
            f"{cid}.{name}",
            got == (exp_size, exp_sha),
            f"manifest={got} expected=({exp_size}, {exp_sha})",
        )
        fp = shader_dir / name
        if not fp.is_file():
            checks.add(f"{cid}.{name}.file", False, f"missing {fp}")
            continue
        rec = file_record(fp)
        checks.add(
            f"{cid}.{name}.file",
            rec["bytes"] == exp_size and rec["sha256"] == exp_sha,
            f"bytes={rec['bytes']} sha256={rec['sha256']}",
        )
    return entries


def verify_extras(checks: Checks, cid: str, report: dict[str, Any], expected: list[dict[str, Any]], expected_count: int) -> None:
    staging = report.get("staging") or {}
    extras = staging.get("extras") or []
    checks.add(
        f"{cid}.count",
        staging.get("extra_asset_file_count") == expected_count
        and report.get("extra_asset_file_count") == expected_count
        and len(extras) == expected_count,
        f"staging={staging.get('extra_asset_file_count')} report={report.get('extra_asset_file_count')} list={len(extras)} expected={expected_count}",
    )
    by_path = {e.get("path"): e for e in extras}
    mism: list[str] = []
    for want in expected:
        got = by_path.get(want["path"])
        if not got or got.get("bytes") != want["bytes"] or got.get("sha256") != want["sha256"]:
            mism.append(want["path"])
    checks.add(
        f"{cid}.set",
        not mism and set(by_path) == {e["path"] for e in expected},
        f"mismatched_or_missing={mism} extra_paths={sorted(by_path)}",
    )
    exp_total = sum(e["bytes"] for e in expected)
    checks.add(
        f"{cid}.bytes",
        staging.get("extra_asset_total_bytes") == exp_total,
        f"extra_asset_total_bytes={staging.get('extra_asset_total_bytes')} expected={exp_total}",
    )


def verify_bundle_fields(checks: Checks, cid: str, report: dict[str, Any]) -> None:
    bundle = report.get("bundle") or {}
    counts = bundle.get("counts") or {}
    totals = bundle.get("totals") or {}
    manifest = bundle.get("manifest") or {}
    ref = bundle.get("reference") or {}
    checks.add(
        f"{cid}.manifest",
        manifest.get("schema") == "dg.asset-manifest/1"
        and manifest.get("build_id") == BUNDLE_BUILD_ID
        and manifest.get("sha256") == BUNDLE_EXPECTED_HASHES["manifest.json"]
        and manifest.get("bytes") == 1131680,
        f"build_id={manifest.get('build_id')} sha256={manifest.get('sha256')} bytes={manifest.get('bytes')}",
    )
    checks.add(
        f"{cid}.counts",
        counts.get("packs") == BUNDLE_PACKS
        and counts.get("entries") == BUNDLE_ENTRIES
        and counts.get("packed_entries") == BUNDLE_PACKED_ENTRIES
        and counts.get("loose_entries") == BUNDLE_LOOSE_ENTRIES
        and counts.get("loose_hashes_verified") == BUNDLE_LOOSE_ENTRIES,
        f"counts={counts}",
    )
    checks.add(
        f"{cid}.totals",
        totals.get("pack_bytes") == BUNDLE_PACK_BYTES
        and totals.get("loose_bytes") == BUNDLE_LOOSE_BYTES
        and totals.get("total_bytes") == BUNDLE_TOTAL_BYTES
        and totals.get("budget_bytes") == BUNDLE_BUDGET_BYTES
        and totals.get("budget_compliant") is True
        and totals.get("budget_headroom") == BUNDLE_HEADROOM_BYTES,
        f"totals={totals}",
    )
    checks.add(
        f"{cid}.reference",
        ref.get("reference_verified") is True
        and ref.get("reference_kind") == "versioned-reference-json"
        and ref.get("reference_label") == BUNDLE_LABEL
        and ref.get("is_reference_bundle") is False
        and (ref.get("expected_hashes") or {}) == BUNDLE_EXPECTED_HASHES,
        f"verified={ref.get('reference_verified')} kind={ref.get('reference_kind')} label={ref.get('reference_label')}",
    )
    aux = bundle.get("aux") or {}
    for name, expected in BUNDLE_EXPECTED_HASHES.items():
        if name == "manifest.json":
            continue
        got = (aux.get(name) or {}).get("sha256")
        checks.add(f"{cid}.aux.{name}", got == expected, f"aux={got}")


def verify_staged_tree(
    checks: Checks,
    cid: str,
    report: dict[str, Any],
    extract_root: Path,
    expected_extract_count: int,
) -> None:
    staging = report.get("staging") or {}
    files = staging.get("files") or []
    validation = report.get("validation") or {}
    ext = validation.get("pkg_extract") or {}
    checks.add(
        f"{cid}.report_counts",
        ext.get("checked_files") == expected_extract_count
        and ext.get("matched_files") == expected_extract_count
        and not ext.get("mismatches")
        and ext.get("exit_code") == 0,
        f"checked={ext.get('checked_files')} matched={ext.get('matched_files')} mismatches={ext.get('mismatches')} exit={ext.get('exit_code')}",
    )
    checks.add(
        f"{cid}.staging_count",
        len(files) == expected_extract_count + 2 and staging.get("file_count") == expected_extract_count + 2,
        f"files_list={len(files)} file_count={staging.get('file_count')} expected={expected_extract_count + 2}",
    )
    if extract_root.is_dir() and (extract_root / "uroot").is_dir() and not (extract_root / "eboot.bin").is_file():
        extract_root = extract_root / "uroot"
    if not checks.add(f"{cid}.root", extract_root.is_dir(), f"extract_root={extract_root}"):
        return
    header_entries = {"sce_sys/icon0.png", "sce_sys/param.sfo"}
    staged_disk_paths = {f["path"] for f in files if f["path"] not in header_entries}
    mism: list[dict[str, Any]] = []
    checked = 0
    for f in files:
        rel = f["path"]
        if rel in header_entries:
            continue
        p = extract_root / rel
        if not p.is_file():
            mism.append({"path": rel, "error": "missing"})
            continue
        checked += 1
        h = sha256_file(p)
        if p.stat().st_size != f["bytes"] or h != f["sha256"]:
            mism.append({"path": rel, "expected": f["sha256"], "got": h, "bytes": p.stat().st_size, "expected_bytes": f["bytes"]})
    extracted = sorted(str(p.relative_to(extract_root)).replace("\\", "/") for p in extract_root.rglob("*") if p.is_file())
    extra = sorted(set(extracted) - staged_disk_paths)
    missing = sorted(staged_disk_paths - set(extracted))
    checks.add(
        f"{cid}.disk",
        not mism and not missing and checked == expected_extract_count,
        f"checked={checked} mismatches={mism[:5]} missing={missing[:5]}",
    )
    checks.add(
        f"{cid}.extra_files",
        extra == ["sce_sys/keystone"],
        f"extracted={len(extracted)} expected_staged={expected_extract_count} extra={extra}",
    )


def verify_report_common(
    checks: Checks,
    cid: str,
    report: dict[str, Any],
    *,
    expected_extract_count: int,
    expected_elf_sha: str | None,
    expected_elf_bytes: int | None,
) -> None:
    checks.add(
        f"{cid}.status",
        report.get("schema") == "dg.ps4-package-report/1"
        and report.get("status") == "ok"
        and report.get("mode") == "full"
        and report.get("dry_run") is False,
        f"schema={report.get('schema')} status={report.get('status')} mode={report.get('mode')} dry_run={report.get('dry_run')}",
    )
    app = report.get("app") or {}
    elf = app.get("elf") or {}
    eboot = app.get("eboot") or {}
    checks.add(
        f"{cid}.app",
        app.get("fself") == "created-from-elf"
        and elf.get("magic") == ELF_MAGIC
        and elf.get("bytes", -1) > 0
        and len(elf.get("sha256", "")) == 64
        and eboot.get("magic") == "4f153d1d"
        and eboot.get("bytes", -1) > 0,
        f"fself={app.get('fself')} elf=({elf.get('bytes')},{elf.get('sha256')}) eboot=({eboot.get('bytes')},{eboot.get('sha256')})",
    )
    if expected_elf_sha is not None:
        checks.add(
            f"{cid}.elf_anchor",
            elf.get("sha256") == expected_elf_sha and elf.get("bytes") == expected_elf_bytes,
            f"report=({elf.get('bytes')},{elf.get('sha256')}) expected=({expected_elf_bytes},{expected_elf_sha})",
        )
    validation = report.get("validation") or {}
    pv = validation.get("pkg_validate") or {}
    package_pv = (report.get("package") or {}).get("pkg_validate") or {}
    checks.add(
        f"{cid}.pkg_validate",
        pv.get("exit_code") == 0
        and pv.get("ok_checks") == 28
        and pv.get("fail_checks") == 0
        and package_pv.get("ok_checks") == 28
        and package_pv.get("fail_checks") == 0,
        f"validation=({pv.get('ok_checks')},{pv.get('fail_checks')}) package=({package_pv.get('ok_checks')},{package_pv.get('fail_checks')})",
    )
    pl = validation.get("pkg_listentries") or {}
    checks.add(
        f"{cid}.pkg_listentries",
        pl.get("entries") == 14 and pl.get("has_param_sfo") is True and pl.get("has_icon0_png") is True,
        f"entries={pl.get('entries')} has_param_sfo={pl.get('has_param_sfo')} has_icon0_png={pl.get('has_icon0_png')}",
    )
    extract = validation.get("pkg_extract") or {}
    checks.add(
        f"{cid}.extract_report",
        extract.get("checked_files") == expected_extract_count
        and extract.get("matched_files") == expected_extract_count
        and extract.get("mismatches") == []
        and extract.get("exit_code") == 0,
        f"checked={extract.get('checked_files')} matched={extract.get('matched_files')} mismatches={extract.get('mismatches')}",
    )
    package = report.get("package") or {}
    checks.add(
        f"{cid}.package",
        package.get("name") == PKG_NAME
        and package.get("magic") == PKG_MAGIC
        and isinstance(package.get("bytes"), int)
        and len(package.get("sha256", "")) == 64,
        f"name={package.get('name')} magic={package.get('magic')} bytes={package.get('bytes')} sha256={package.get('sha256')}",
    )
    metadata = report.get("metadata") or {}
    checks.add(
        f"{cid}.metadata",
        metadata.get("content_id") == "IV0000-DGOD00001_00-DRUNKENGODDESS00"
        and metadata.get("title_id") == "DGOD00001"
        and metadata.get("category") == "gd",
        f"content_id={metadata.get('content_id')} title_id={metadata.get('title_id')} category={metadata.get('category')}",
    )


def verify_reproduce(checks: Checks, cid: str, text: str, report: dict[str, Any], tag_label: str) -> None:
    kv = {}
    for line in text.splitlines():
        m = re.match(r"^# observed\.([A-Za-z0-9_]+)=(.*)$", line.strip())
        if m:
            kv[m.group(1)] = m.group(2).strip()
    package = report.get("package") or {}
    app = report.get("app") or {}
    staging = report.get("staging") or {}
    checks.add(
        f"{cid}.mode",
        "export PS4_PACKAGE_MODE='full'" in text and "export PS4_SPLIT_RELEASE='1'" in text
        and "export PS4_SPLIT_CHUNK_BYTES='1992294400'" in text,
        f"mode/split markers present ({tag_label})",
    )
    checks.add(
        f"{cid}.observed",
        kv.get("report_status") == "ok"
        and kv.get("bundle_build_id") == BUNDLE_BUILD_ID
        and kv.get("bundle_total_bytes") == str(BUNDLE_TOTAL_BYTES)
        and kv.get("bundle_reference_label") == BUNDLE_LABEL
        and kv.get("bundle_reference_verified") == "True"
        and kv.get("app_fself") == "created-from-elf"
        and kv.get("pkg_name") == PKG_NAME
        and kv.get("pkg_sha256") == package.get("sha256")
        and kv.get("pkg_bytes") == str(package.get("bytes"))
        and kv.get("eboot_sha256") == (app.get("eboot") or {}).get("sha256")
        and kv.get("bundle_manifest_sha256") == BUNDLE_EXPECTED_HASHES["manifest.json"]
        and kv.get("extra_asset_file_count") == str(staging.get("extra_asset_file_count")),
        f"observed_keys={len(kv)} pkg_sha={kv.get('pkg_sha256')} extras={kv.get('extra_asset_file_count')}",
    )


# ---------------------------------------------------------------------------
# v2.0 control
# ---------------------------------------------------------------------------
V20_ASSET_NAMES = {
    f"{PKG_NAME}.part-aa",
    f"{PKG_NAME}.part-ab",
    "release-manifest.json",
    "SHA256SUMS.txt",
    "package-report.json",
    "build-info.txt",
    "reproduce.sh",
}


def run_v20_control(args: argparse.Namespace) -> int:
    assets = Path(args.assets_dir).resolve()
    joined = Path(args.joined_pkg).resolve()
    extract_root = Path(args.extract_dir).resolve()
    reference_dir = Path(args.reference_dir).resolve()
    pkgtool = Path(args.pkgtool).resolve()
    p30 = Path(args.p30_verifier).resolve()
    checks = Checks()

    present = sorted(p.name for p in assets.iterdir() if p.is_file())
    checks.add("v20.assets.set", set(present) == V20_ASSET_NAMES, f"present={present}")
    checks.add(
        "v20.assets.total_bytes",
        sum(p.stat().st_size for p in assets.iterdir() if p.is_file()) == V20_ASSET_BYTES,
        f"bytes={sum(p.stat().st_size for p in assets.iterdir() if p.is_file())} expected={V20_ASSET_BYTES}",
    )
    sums_path = assets / "SHA256SUMS.txt"
    if checks.add("v20.sums.exists", sums_path.is_file(), str(sums_path)):
        sums = parse_sha256sums_file(sums_path)
        bad = []
        for name, digest in sums.items():
            p = assets / name
            if not p.is_file() or sha256_file(p) != digest:
                bad.append(name)
        checks.add("v20.sums.cover", set(sums) == (V20_ASSET_NAMES - {"SHA256SUMS.txt"}), f"entries={sorted(sums)}")
        checks.add("v20.sums.hashes", not bad, f"bad={bad}")

    manifest_path = assets / "release-manifest.json"
    report_path = assets / "package-report.json"
    if checks.add("v20.meta.exists", manifest_path.is_file() and report_path.is_file(), "release-manifest/package-report"):
        manifest = load_json(manifest_path)
        report = load_json(report_path)
        pkg = manifest.get("package") or {}
        checks.add(
            "v20.manifest.package",
            manifest.get("schema") == "dg.ps4-release-split/1"
            and pkg.get("name") == PKG_NAME
            and pkg.get("bytes") == V20_PKG_BYTES
            and pkg.get("sha256") == V20_PKG_SHA256
            and pkg.get("magic") == PKG_MAGIC,
            f"package={pkg}",
        )
        parts = manifest.get("parts") or []
        checks.add(
            "v20.manifest.parts",
            len(parts) == 2 and all(int(p.get("bytes", 0)) < 2**31 for p in parts)
            and sum(int(p.get("bytes", 0)) for p in parts) == V20_PKG_BYTES,
            f"parts={[(p.get('name'), p.get('bytes')) for p in parts]}",
        )
        verify_reference_dir(checks, "v20.reference", reference_dir)
        verify_report_common(
            checks, "v20.report", report,
            expected_extract_count=V20_EXTRACT_CHECKED,
            expected_elf_sha=V20_ELF_SHA256,
            expected_elf_bytes=V20_ELF_BYTES,
        )
        app = report.get("app") or {}
        eboot = app.get("eboot") or {}
        checks.add(
            "v20.eboot.anchor",
            eboot.get("sha256") == V20_EBOOT_SHA256 and eboot.get("bytes") == V20_EBOOT_BYTES,
            f"report=({eboot.get('bytes')},{eboot.get('sha256')})",
        )
        verify_extras(checks, "v20.extras", report, expected_extras_v20(), V20_EXTRAS)
        verify_bundle_fields(checks, "v20.bundle", report)
        repro_path = assets / "reproduce.sh"
        if repro_path.is_file():
            verify_reproduce(checks, "v20.reproduce", repro_path.read_text(encoding="utf-8", errors="replace"), report, "v2.0")
        verify_staged_tree(checks, "v20.extract", report, extract_root, V20_EXTRACT_CHECKED)
        build_info = parse_kv((assets / "build-info.txt").read_text(encoding="utf-8", errors="replace"))
        checks.add(
            "v20.build_info",
            build_info.get("package_mode") == "full"
            and build_info.get("package_dry_run") == "0"
            and build_info.get("elf_sha256") == V20_ELF_SHA256
            and build_info.get("pkg_sha256") == V20_PKG_SHA256
            and build_info.get("pkg_bytes") == str(V20_PKG_BYTES)
            and build_info.get("extra_asset_file_count") == str(V20_EXTRAS)
            and build_info.get("pkg_extract_checked_files") == str(V20_EXTRACT_CHECKED)
            and build_info.get("pkg_validate_ok_checks") == "28"
            and build_info.get("pkg_validate_fail_checks") == "0"
            and build_info.get("bundle_reference_label") == BUNDLE_LABEL,
            f"elf_sha={build_info.get('elf_sha256')} pkg_sha={build_info.get('pkg_sha256')} extras={build_info.get('extra_asset_file_count')}",
        )

    if checks.add("v20.joined.exists", joined.is_file(), str(joined)):
        rec = file_record(joined)
        checks.add(
            "v20.joined.anchor",
            rec["bytes"] == V20_PKG_BYTES and rec["sha256"] == V20_PKG_SHA256 and magic_of(joined) == PKG_MAGIC,
            f"bytes={rec['bytes']} sha256={rec['sha256']} magic={magic_of(joined)}",
        )
        check_pkgtool_validate(checks, "v20.pkgtool_validate", pkgtool, joined)
        check_pkgtool_listentries(checks, "v20.pkgtool_listentries", pkgtool, joined)

    if checks.add("v20.p30.exists", p30.is_file(), str(p30)):
        res = run_cmd([sys.executable, str(p30), "--release-dir", str(assets), "--reference-dir", str(reference_dir), "--full-pkg", str(joined)])
        out = (res["stdout"] + "\n" + res["stderr"]).strip().splitlines()
        last = out[-2] if len(out) >= 2 else (out[-1] if out else "")
        summary_line = next((l for l in reversed(out) if "PASS mode=" in l or "FAIL mode=" in l), last)
        m = re.search(r"(PASS|FAIL) mode=release checks=(\d+)/(\d+) failed=(\d+)", summary_line)
        checks.add(
            "v20.p30_verifier",
            res["returncode"] == 0 and bool(m) and m.group(1) == "PASS" and m.group(4) == "0" and m.group(2) == m.group(3),
            f"exit={res['returncode']} summary={summary_line}",
        )

    summary = checks.summary()
    payload = {
        "schema": CONTROL_SCHEMA,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "control": "published v2.0 release pipeline control (known old p21 ELF; replaced by v2.1)",
        "anchors": {
            "pkg_sha256": V20_PKG_SHA256,
            "pkg_bytes": V20_PKG_BYTES,
            "elf_sha256": V20_ELF_SHA256,
            "elf_bytes": V20_ELF_BYTES,
            "eboot_sha256": V20_EBOOT_SHA256,
            "eboot_bytes": V20_EBOOT_BYTES,
            "extract_checked_files": V20_EXTRACT_CHECKED,
            "extras": V20_EXTRAS,
            "bundle_label": BUNDLE_LABEL,
        },
        "summary": summary,
        "checks": checks.items,
    }
    for item in checks.items:
        print(f"[{item['status']}] {item['id']}: {item['detail']}")
    print(f"SUMMARY {summary['passed']}/{summary['total']} passed, {summary['failed']} failed")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return 0 if summary["ok"] else 2


# ---------------------------------------------------------------------------
# v2.1 verification
# ---------------------------------------------------------------------------
def read_elf_identity(path: Path) -> dict[str, Any]:
    data = path.read_bytes()[:64]
    if len(data) < 20:
        raise ValueError("ELF too short")
    e_ident = data[:16]
    e_type = int.from_bytes(data[16:18], "little")
    e_machine = int.from_bytes(data[18:20], "little")
    return {
        "magic": e_ident[:4].hex(),
        "class": e_ident[4],
        "data_encoding": e_ident[5],
        "e_type": e_type,
        "e_machine": e_machine,
        "elf64": e_ident[4] == 2,
        "x86_64": e_machine == 62,
        "dyn": e_type == 3,
    }


def run_v21_verify(args: argparse.Namespace) -> int:
    checks = Checks()
    final_elf = Path(args.elf).resolve()
    shader_manifest_path = Path(args.shader_manifest).resolve()
    shader_dir = Path(args.shader_dir).resolve()
    reference_dir = Path(args.reference_dir).resolve()
    bundle_dir = Path(args.bundle_dir).resolve()
    indep_out = Path(args.independent_out).resolve()
    indep_extract = Path(args.independent_extract).resolve()
    owner_assets = Path(args.owner_assets_dir).resolve()
    owner_joined = Path(args.owner_joined_pkg).resolve()
    owner_extract = Path(args.owner_extract).resolve()
    pkgtool = Path(args.pkgtool).resolve()
    p30 = Path(args.p30_verifier).resolve()
    gh_release_path = Path(args.owner_release_json).resolve()
    expected_elf_sha = args.expected_elf_sha256.lower()
    expected_elf_bytes = int(args.expected_elf_bytes)

    # ---- A. final ELF identity + replacement proof -------------------------
    if checks.add("elf.exists", final_elf.is_file(), str(final_elf)):
        rec = file_record(final_elf)
        ident = read_elf_identity(final_elf)
        checks.add(
            "elf.anchor",
            rec["bytes"] == expected_elf_bytes and rec["sha256"] == expected_elf_sha,
            f"bytes={rec['bytes']} sha256={rec['sha256']} expected=({expected_elf_bytes},{expected_elf_sha})",
        )
        checks.add(
            "elf.header",
            ident["magic"] == ELF_MAGIC and ident["elf64"] and ident["x86_64"] and ident["dyn"] and ident["data_encoding"] == 1,
            f"ident={ident}",
        )
        checks.add(
            "elf.replaces_v20",
            rec["sha256"] != V20_ELF_SHA256 and rec["bytes"] != V20_ELF_BYTES,
            f"final=({rec['bytes']},{rec['sha256']}) v20=({V20_ELF_BYTES},{V20_ELF_SHA256})",
        )

    # ---- B. shader manifest + dir -----------------------------------------
    verify_shader_manifest(checks, "shader", shader_manifest_path, shader_dir)
    checks.add(
        "shader.v21_extension",
        set(BASELINE_SHADERS) <= set(EXPECTED_SHADERS_V21)
        and set(EXPECTED_SHADERS_V21) - set(BASELINE_SHADERS) == {"dg_scene3d.frag.sb", "dg_scene3d.vert.sb"},
        f"v21={sorted(EXPECTED_SHADERS_V21)} baseline={sorted(BASELINE_SHADERS)}",
    )

    # ---- C. bundle reference + payloads ------------------------------------
    verify_reference_dir(checks, "reference", reference_dir)
    verify_bundle_payload(checks, "bundle", bundle_dir)

    # ---- D. independent rebuild outputs ------------------------------------
    indep_report_path = indep_out / "package-report.json"
    indep_build_info_path = indep_out / "build-info.txt"
    indep_repro_path = indep_out / "reproduce.sh"
    indep_pkg = indep_out / PKG_NAME
    indep_release = indep_out / "release"
    if checks.add(
        "indep.out.exists",
        indep_report_path.is_file() and indep_build_info_path.is_file() and indep_pkg.is_file() and indep_release.is_dir(),
        f"out={indep_out}",
    ):
        indep_report = load_json(indep_report_path)
        verify_report_common(
            checks, "indep.report", indep_report,
            expected_extract_count=108,
            expected_elf_sha=expected_elf_sha,
            expected_elf_bytes=expected_elf_bytes,
        )
        verify_extras(checks, "indep.extras", indep_report, expected_extras_v21(), 8)
        verify_bundle_fields(checks, "indep.bundle", indep_report)
        indep_stage = indep_report.get("staging") or {}
        checks.add(
            "indep.staging",
            indep_stage.get("file_count") == 110
            and indep_stage.get("asset_file_count") == 96
            and indep_stage.get("extra_asset_file_count") == 8
            and len(indep_stage.get("files") or []) == 110,
            f"file_count={indep_stage.get('file_count')} asset_file_count={indep_stage.get('asset_file_count')} extras={indep_stage.get('extra_asset_file_count')}",
        )
        verify_staged_tree(checks, "indep.extract", indep_report, indep_extract, 108)
        eboot = (indep_report.get("app") or {}).get("eboot") or {}
        checks.add(
            "indep.eboot.replaces_v20",
            eboot.get("sha256") != V20_EBOOT_SHA256 and eboot.get("bytes") != V20_EBOOT_BYTES,
            f"v21_eboot=({eboot.get('bytes')},{eboot.get('sha256')}) v20=({V20_EBOOT_BYTES},{V20_EBOOT_SHA256})",
        )
        if indep_build_info_path.is_file():
            bi = parse_kv(indep_build_info_path.read_text(encoding="utf-8", errors="replace"))
            checks.add(
                "indep.build_info",
                bi.get("package_mode") == "full"
                and bi.get("package_dry_run") == "0"
                and bi.get("render_ps4_gnm") == "ON"
                and bi.get("elf_sha256") == expected_elf_sha
                and bi.get("elf_bytes") == str(expected_elf_bytes)
                and bi.get("eboot_sha256") == eboot.get("sha256")
                and bi.get("pkg_sha256") == (indep_report.get("package") or {}).get("sha256")
                and bi.get("pkg_validate_ok_checks") == "28"
                and bi.get("pkg_validate_fail_checks") == "0"
                and bi.get("pkg_extract_checked_files") == "108"
                and bi.get("pkg_extract_matched_files") == "108"
                and bi.get("extra_asset_file_count") == "8"
                and bi.get("bundle_reference_label") == BUNDLE_LABEL,
                f"elf_sha={bi.get('elf_sha256')} eboot_sha={bi.get('eboot_sha256')} pkg_sha={bi.get('pkg_sha256')} extras={bi.get('extra_asset_file_count')} extract={bi.get('pkg_extract_checked_files')}",
            )
        else:
            checks.add("indep.build_info", False, "missing build-info.txt")
        if indep_repro_path.is_file():
            verify_reproduce(checks, "indep.reproduce", indep_repro_path.read_text(encoding="utf-8", errors="replace"), indep_report, "v2.1 independent")
        if checks.add("indep.pkg.exists", indep_pkg.is_file(), str(indep_pkg)):
            rec = file_record(indep_pkg)
            checks.add(
                "indep.pkg.anchor",
                rec["sha256"] == (indep_report.get("package") or {}).get("sha256")
                and rec["bytes"] == (indep_report.get("package") or {}).get("bytes")
                and magic_of(indep_pkg) == PKG_MAGIC,
                f"bytes={rec['bytes']} sha256={rec['sha256']} magic={magic_of(indep_pkg)}",
            )
            check_pkgtool_validate(checks, "indep.pkgtool_validate", pkgtool, indep_pkg)
            check_pkgtool_listentries(checks, "indep.pkgtool_listentries", pkgtool, indep_pkg)
        res = run_cmd([
            sys.executable, str(p30), "--release-dir", str(indep_release),
            "--reference-dir", str(reference_dir), "--full-pkg", str(indep_pkg),
        ])
        lines = (res["stdout"] + "\n" + res["stderr"]).strip().splitlines()
        summary_line = next((l for l in reversed(lines) if "PASS mode=release" in l or "FAIL mode=release" in l), lines[-1] if lines else "")
        m = re.search(r"(PASS|FAIL) mode=release checks=(\d+)/(\d+) failed=(\d+)", summary_line)
        checks.add(
            "indep.p30_verifier",
            res["returncode"] == 0 and bool(m) and m.group(1) == "PASS" and m.group(4) == "0" and m.group(2) == m.group(3),
            f"exit={res['returncode']} summary={summary_line}",
        )

    # ---- E. published owner v2.1 release assets ----------------------------
    gh = load_json(gh_release_path) if checks.add("owner.gh.exists", gh_release_path.is_file(), str(gh_release_path)) else {}
    gh_ok_shape = isinstance(gh, dict) and isinstance(gh.get("assets"), list)
    checks.add("owner.gh.parse", gh_ok_shape, f"keys={sorted(gh) if isinstance(gh, dict) else type(gh).__name__}")
    owner_manifest_path = owner_assets / "release-manifest.json"
    owner_report_path = owner_assets / "package-report.json"
    owner_build_info_path = owner_assets / "build-info.txt"
    owner_repro_path = owner_assets / "reproduce.sh"
    owner_sums_path = owner_assets / "SHA256SUMS.txt"
    if checks.add(
        "owner.assets.exists",
        owner_manifest_path.is_file() and owner_report_path.is_file() and owner_build_info_path.is_file()
        and owner_repro_path.is_file() and owner_sums_path.is_file() and owner_joined.is_file(),
        f"assets={owner_assets} joined={owner_joined}",
    ):
        owner_manifest = load_json(owner_manifest_path)
        owner_report = load_json(owner_report_path)
        gh_assets = gh.get("assets") if gh_ok_shape else []
        gh_by_name = {a.get("name"): a for a in gh_assets}
        expected_asset_names = {
            f"{PKG_NAME}.part-aa", f"{PKG_NAME}.part-ab",
            "release-manifest.json", "SHA256SUMS.txt", "package-report.json", "build-info.txt", "reproduce.sh",
        }
        checks.add(
            "owner.gh.tag",
            gh.get("tag_name") == "ps4-fake-pkg-v2.1"
            and gh.get("draft") is False
            and gh.get("prerelease") is True
            and (args.owner_tree_commit is None or gh.get("target_commitish") == args.owner_tree_commit),
            f"tag={gh.get('tag_name')} draft={gh.get('draft')} prerelease={gh.get('prerelease')} target={gh.get('target_commitish')}",
        )
        checks.add(
            "owner.gh.assets",
            len(gh_assets) == 7 and set(gh_by_name) == expected_asset_names
            and sum(int(a.get("size", -1)) for a in gh_assets) > 0,
            f"count={len(gh_assets)} names={sorted(gh_by_name)} total_bytes={sum(int(a.get('size', 0)) for a in gh_assets)}",
        )
        bad_dl: list[str] = []
        for name in sorted(expected_asset_names):
            p = owner_assets / name
            a = gh_by_name.get(name) or {}
            digest = (a.get("digest") or "")
            expected_digest = digest[7:].lower() if digest.startswith("sha256:") else ""
            if not p.is_file() or p.stat().st_size != a.get("size") or (expected_digest and sha256_file(p) != expected_digest):
                bad_dl.append(name)
        checks.add("owner.assets.digests", not bad_dl, f"mismatched={bad_dl}")
        # release manifest + SHA256SUMS self consistency
        osums = parse_sha256sums_file(owner_sums_path)
        files_in_dir = sorted(p.name for p in owner_assets.iterdir() if p.is_file())
        checks.add(
            "owner.assets.dir_set",
            set(files_in_dir) == expected_asset_names,
            f"files={files_in_dir}",
        )
        bad_sums = [
            name for name, digest in osums.items()
            if name not in expected_asset_names or not (owner_assets / name).is_file() or sha256_file(owner_assets / name) != digest
        ]
        checks.add(
            "owner.sums",
            set(osums) == expected_asset_names - {"SHA256SUMS.txt"},
            f"entries={len(osums)} expected={len(expected_asset_names) - 1} bad={bad_sums}",
        )
        opkg = owner_manifest.get("package") or {}
        checks.add(
            "owner.manifest.package",
            owner_manifest.get("schema") == "dg.ps4-release-split/1"
            and opkg.get("name") == PKG_NAME and opkg.get("magic") == PKG_MAGIC
            and opkg.get("sha256") == sha256_file(owner_joined)
            and opkg.get("bytes") == owner_joined.stat().st_size,
            f"manifest={opkg} joined=({owner_joined.stat().st_size},{sha256_file(owner_joined)})",
        )
        oparts = owner_manifest.get("parts") or []
        checks.add(
            "owner.manifest.parts",
            len(oparts) == 2
            and all(int(p.get("bytes", 0)) < 2**31 for p in oparts)
            and sum(int(p.get("bytes", 0)) for p in oparts) == opkg.get("bytes")
            and all((owner_assets / p.get("name", "")) .is_file() and sha256_file(owner_assets / p["name"]) == p.get("sha256") for p in oparts),
            f"parts={[(p.get('name'), p.get('bytes'), p.get('sha256')) for p in oparts]}",
        )
        # report/build-info/reproduce
        verify_report_common(
            checks, "owner.report", owner_report,
            expected_extract_count=108,
            expected_elf_sha=expected_elf_sha,
            expected_elf_bytes=expected_elf_bytes,
        )
        verify_extras(checks, "owner.extras", owner_report, expected_extras_v21(), 8)
        verify_bundle_fields(checks, "owner.bundle", owner_report)
        ostage = owner_report.get("staging") or {}
        checks.add(
            "owner.staging",
            ostage.get("file_count") == 110 and ostage.get("asset_file_count") == 96
            and ostage.get("extra_asset_file_count") == 8 and len(ostage.get("files") or []) == 110,
            f"file_count={ostage.get('file_count')} asset_file_count={ostage.get('asset_file_count')} extras={ostage.get('extra_asset_file_count')}",
        )
        verify_staged_tree(checks, "owner.extract", owner_report, owner_extract, 108)
        obi = parse_kv(owner_build_info_path.read_text(encoding="utf-8", errors="replace"))
        oeboot = (owner_report.get("app") or {}).get("eboot") or {}
        checks.add(
            "owner.build_info",
            obi.get("package_mode") == "full" and obi.get("package_dry_run") == "0"
            and obi.get("render_ps4_gnm") == "ON"
            and obi.get("elf_sha256") == expected_elf_sha and obi.get("elf_bytes") == str(expected_elf_bytes)
            and obi.get("eboot_sha256") == oeboot.get("sha256")
            and obi.get("pkg_sha256") == opkg.get("sha256") and obi.get("pkg_bytes") == str(opkg.get("bytes"))
            and obi.get("pkg_validate_ok_checks") == "28" and obi.get("pkg_validate_fail_checks") == "0"
            and obi.get("pkg_extract_checked_files") == "108" and obi.get("pkg_extract_matched_files") == "108"
            and obi.get("extra_asset_file_count") == "8"
            and obi.get("bundle_reference_label") == BUNDLE_LABEL,
            f"elf={obi.get('elf_sha256')} eboot={obi.get('eboot_sha256')} pkg={obi.get('pkg_sha256')} extras={obi.get('extra_asset_file_count')} extract={obi.get('pkg_extract_checked_files')}",
        )
        verify_reproduce(checks, "owner.reproduce", owner_repro_path.read_text(encoding="utf-8", errors="replace"), owner_report, "v2.1 owner")
        if args.owner_tree_commit:
            repro_text = owner_repro_path.read_text(encoding="utf-8", errors="replace")
            checks.add(
                "owner.reproduce.tree",
                f"repo_commit_at_build='{args.owner_tree_commit}'" in repro_text,
                f"expected repo_commit_at_build='{args.owner_tree_commit}'",
            )
        # owner joined PKG + pkgtool validate/listentries + p30 verifier
        orec = file_record(owner_joined)
        checks.add(
            "owner.joined.anchor",
            orec["bytes"] == opkg.get("bytes") and orec["sha256"] == opkg.get("sha256")
            and magic_of(owner_joined) == PKG_MAGIC,
            f"bytes={orec['bytes']} sha256={orec['sha256']} magic={magic_of(owner_joined)}",
        )
        check_pkgtool_validate(checks, "owner.pkgtool_validate", pkgtool, owner_joined)
        check_pkgtool_listentries(checks, "owner.pkgtool_listentries", pkgtool, owner_joined)
        res = run_cmd([
            sys.executable, str(p30), "--release-dir", str(owner_assets),
            "--reference-dir", str(reference_dir), "--full-pkg", str(owner_joined),
        ])
        lines = (res["stdout"] + "\n" + res["stderr"]).strip().splitlines()
        summary_line = next((l for l in reversed(lines) if "PASS mode=release" in l or "FAIL mode=release" in l), lines[-1] if lines else "")
        m = re.search(r"(PASS|FAIL) mode=release checks=(\d+)/(\d+) failed=(\d+)", summary_line)
        checks.add(
            "owner.p30_verifier",
            res["returncode"] == 0 and bool(m) and m.group(1) == "PASS" and m.group(4) == "0" and m.group(2) == m.group(3),
            f"exit={res['returncode']} summary={summary_line}",
        )
        # ---- F. deterministic cross-check independent vs owner ------------
        if indep_report_path.is_file():
            indent = indep_report.get("app") or {}
            ownent = owner_report.get("app") or {}
            checks.add(
                "cross.elf_eboot",
                (indent.get("elf") or {}).get("sha256") == (ownent.get("elf") or {}).get("sha256") == expected_elf_sha
                and (indent.get("elf") or {}).get("bytes") == (ownent.get("elf") or {}).get("bytes") == expected_elf_bytes
                and (indent.get("eboot") or {}).get("sha256") == (ownent.get("eboot") or {}).get("sha256")
                and (indent.get("eboot") or {}).get("bytes") == (ownent.get("eboot") or {}).get("bytes"),
                f"indep=({(indent.get('eboot') or {}).get('sha256')}) owner=({(ownent.get('eboot') or {}).get('sha256')})",
            )
            indep_extras = (indep_report.get("staging") or {}).get("extras") or []
            owner_extras = ostage.get("extras") or []
            checks.add(
                "cross.extras",
                sorted(indep_extras, key=lambda e: e.get("path", ""))
                == sorted(owner_extras, key=lambda e: e.get("path", ""))
                and len(indep_extras) == 8,
                f"indep={len(indep_extras)} owner={len(owner_extras)}",
            )
            indep_files = {f["path"]: (f["sha256"], f["bytes"]) for f in ((indep_report.get("staging") or {}).get("files") or [])}
            owner_files = {f["path"]: (f["sha256"], f["bytes"]) for f in ((owner_report.get("staging") or {}).get("files") or [])}
            common = set(indep_files) & set(owner_files)
            diff = sorted(k for k in common if indep_files[k] != owner_files[k])
            checks.add(
                "cross.staged_files",
                len(indep_files) == 110 and len(owner_files) == 110
                and set(indep_files) == set(owner_files) and not diff,
                f"indep={len(indep_files)} owner={len(owner_files)} differing={diff[:10]}",
            )
            checks.add(
                "cross.bundle",
                (indep_report.get("bundle") or {}).get("manifest", {}).get("sha256") == (owner_report.get("bundle") or {}).get("manifest", {}).get("sha256")
                and (indep_report.get("bundle") or {}).get("counts") == (owner_report.get("bundle") or {}).get("counts")
                and (indep_report.get("bundle") or {}).get("totals") == (owner_report.get("bundle") or {}).get("totals"),
                "bundle manifest sha/counts/totals identical",
            )
            indep_pkg_sha = (indep_report.get("package") or {}).get("sha256")
            checks.add(
                "cross.pkg_sha_note",
                True,
                f"independent pkg sha256={indep_pkg_sha} owner pkg sha256={opkg.get('sha256')} same={indep_pkg_sha == opkg.get('sha256')} (PKG bytes depend on embedded timestamps; deterministic anchors checked above)",
            )

    # ---- G. optional independent live verifier JSON ------------------------
    if args.live_verifier_json:
        lv_path = Path(args.live_verifier_json).resolve()
        if checks.add("live.json.exists", lv_path.is_file(), str(lv_path)):
            lv = load_json(lv_path)
            lv_summary = lv.get("summary") if isinstance(lv, dict) else None
            lv_ok = False
            detail = ""
            if isinstance(lv_summary, dict):
                lv_ok = lv_summary.get("ok") is True or (lv_summary.get("failed") == 0 and lv_summary.get("passed", 0) > 0)
                detail = f"exit={lv.get('exit_code', lv.get('exit'))} summary={lv_summary}"
            elif isinstance(lv, dict):
                lv_ok = lv.get("ok") is True or lv.get("failed") == 0
                detail = f"keys={sorted(lv)[:12]}"
            checks.add("live.verifier", lv_ok, detail)

    summary = checks.summary()
    payload = {
        "schema": SCHEMA,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "slice": "p93 agent-30 helper independent PKG v2.1 repack verification",
        "inputs": {
            "expected_elf_sha256": expected_elf_sha,
            "expected_elf_bytes": expected_elf_bytes,
            "shader_manifest": str(shader_manifest_path),
            "shader_manifest_sha256": sha256_file(shader_manifest_path) if shader_manifest_path.is_file() else None,
            "owner_tree_commit": args.owner_tree_commit,
            "pkgtool_sha256": sha256_file(pkgtool) if pkgtool.is_file() else None,
            "p30_verifier_sha256": sha256_file(p30) if p30.is_file() else None,
        },
        "anchors": {
            "v21_elf_sha256": expected_elf_sha,
            "v21_elf_bytes": expected_elf_bytes,
            "v20_elf_sha256": V20_ELF_SHA256,
            "v20_eboot_sha256": V20_EBOOT_SHA256,
            "bundle_label": BUNDLE_LABEL,
            "bundle_manifest_sha256": BUNDLE_EXPECTED_HASHES["manifest.json"],
            "shaders": sorted(EXPECTED_SHADERS_V21),
            "extract_checked_files": 108,
            "extras": 8,
        },
        "summary": summary,
        "checks": checks.items,
    }
    for item in checks.items:
        print(f"[{item['status']}] {item['id']}: {item['detail']}")
    print(f"SUMMARY {summary['passed']}/{summary['total']} passed, {summary['failed']} failed")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return 0 if summary["ok"] else 2


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="p93 agent-30 independent PKG repack verification (fail-closed)")
    sub = ap.add_subparsers(dest="command", required=True)

    c = sub.add_parser("v20-control", help="verify published v2.0 release pipeline control")
    c.add_argument("--assets-dir", required=True)
    c.add_argument("--joined-pkg", required=True)
    c.add_argument("--extract-dir", required=True, help="pkg_extract root containing uroot/")
    c.add_argument("--reference-dir", required=True)
    c.add_argument("--pkgtool", required=True)
    c.add_argument("--p30-verifier", required=True)
    c.add_argument("--json-out")
    c.set_defaults(func=run_v20_control)

    v = sub.add_parser("v21-verify", help="verify independent v2.1 rebuild + published v2.1 release")
    v.add_argument("--elf", required=True)
    v.add_argument("--expected-elf-sha256", required=True)
    v.add_argument("--expected-elf-bytes", required=True, type=int)
    v.add_argument("--shader-manifest", required=True)
    v.add_argument("--shader-dir", required=True)
    v.add_argument("--reference-dir", required=True)
    v.add_argument("--bundle-dir", required=True)
    v.add_argument("--independent-out", required=True)
    v.add_argument("--independent-extract", required=True, help="pkg_extract root containing uroot/")
    v.add_argument("--owner-assets-dir", required=True)
    v.add_argument("--owner-joined-pkg", required=True)
    v.add_argument("--owner-extract", required=True, help="pkg_extract root containing uroot/")
    v.add_argument("--owner-release-json", required=True, help="GitHub API release JSON for ps4-fake-pkg-v2.1")
    v.add_argument("--owner-tree-commit", default=None)
    v.add_argument("--pkgtool", required=True)
    v.add_argument("--p30-verifier", required=True)
    v.add_argument("--live-verifier-json", default=None)
    v.add_argument("--json-out")
    v.set_defaults(func=run_v21_verify)
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"p93_agent30_repack_verify: missing input file: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # pragma: no cover - defensive usage error
        print(f"p93_agent30_repack_verify: error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

