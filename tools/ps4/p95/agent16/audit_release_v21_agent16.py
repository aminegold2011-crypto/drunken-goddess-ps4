#!/usr/bin/env python3
"""p95 helper agent-16: fail-closed audit of the published GitHub release
``ps4-fake-pkg-v2.1`` metadata + delivery identity for the final single-file PKG.

Independent of owner tooling: reads only the downloaded release assets
(plus an optional GitHub API metadata JSON with digests), recomputes sha256 on
local bytes, cross-checks every identity field across the attached files and
fails closed on missing files / parse errors. ``--selftest`` runs negative
controls on a tampered copy.

Usage:
  python tools/ps4/p95/agent16/audit_release_v21_agent16.py \
      --dir work/p95_a16_release --out work/audit.json
  python tools/ps4/p95/agent16/audit_release_v21_agent16.py --dir DIR --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

PIN = {
    "tag": "ps4-fake-pkg-v2.1",
    "target": "35e15deebadc136b9ad76ed51be3d407c6d2afa2",
    "pkg_name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
    "pkg_sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    "pkg_md5": "2ff15c6578807a96f54cb398f18ca41a",
    "pkg_bytes": 2784952320,
    "elf_sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    "elf_bytes": 8561560,
    "eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    "eboot_bytes": 6904240,
    "oelf_sha256": "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3",
    "manifest_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "shader_manifest_sha256": "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2",
    "source_commit": "5ad3c14af19980e608cbaf7f840f82773c52d967",
    "boot_pins": {
        "analysis/gameplay/blueprint_probe.json": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
        "analysis/gameplay/extracted/event_scripts/title.json": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
        "analysis/video/video_inventory.json": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    },
    "interim_pkg_sha256": "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191",
    "interim_pkg_bytes": 2783248384,
    "bad_elf_sha256": "be81fbd2",
    "bundle_manifest_sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
    "openorbis_sha256": "3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526",
    "gofile_page": "https://gofile.io/d/mIkbc6ge",
}

ASSETS = [
    "build-info.txt",
    "final_delivery.json",
    "live_release_verification_v21.json",
    "package-report.json",
    "release-manifest.json",
    "reproduce.sh",
    "SHA256SUMS.txt",
    "verify_p30_release_v21_artifact.json",
]


class Audit:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.checks.append({"name": name, "ok": bool(ok), "detail": detail[:400]})
        return bool(ok)

    def summary(self, extra: dict | None = None) -> dict:
        failed = [c for c in self.checks if not c["ok"]]
        out = {
            "schema": "dgps4.p95.agent16.release-audit/1",
            "total": len(self.checks),
            "passed": len(self.checks) - len(failed),
            "failed": len(failed),
            "ok": not failed,
            "failed_checks": failed,
            "checks": self.checks,
        }
        if extra:
            out.update(extra)
        return out


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def parse_sums(text: str) -> tuple[dict, dict]:
    """Return (named sums, full_package header info)."""
    sums: dict[str, str] = {}
    full: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            for tok in line.lstrip("#").split():
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    full[k.strip()] = v.strip()
            continue
        parts = line.split(None, 1)
        if len(parts) == 2:
            sums[parts[1].strip()] = parts[0].strip().lower()
    return sums, full


def audit_dir(dirp: Path, meta_path: Path | None) -> dict:
    A = Audit()
    d = Path(dirp)
    present = {n: (d / n).is_file() for n in ASSETS}
    for n in ASSETS:
        A.check(f"asset.present.{n}", present[n], str(d / n))
    if not all(present.values()):
        return A.summary({"dir": str(d), "aborted": "missing assets"})

    # --- API metadata (optional but preferred) ---
    meta = load_json(meta_path) if meta_path and Path(meta_path).is_file() else None
    A.check("api.meta_available", meta is not None, str(meta_path))
    if meta is not None:
        A.check("api.tag", meta.get("tag") == PIN["tag"], str(meta.get("tag")))
        A.check("api.target", meta.get("target") == PIN["target"], str(meta.get("target")))
        A.check("api.not_draft", meta.get("draft") is False, str(meta.get("draft")))
        A.check("api.prerelease", meta.get("prerelease") is True, str(meta.get("prerelease")))
        A.check("api.published", bool(meta.get("published_at")), str(meta.get("published_at")))
        body = meta.get("body") or ""
        A.check("api.body.console_pending", "PENDING" in body and "PS4" in body, "console PENDING in body")
        bl = body.lower()
        A.check("api.body.not_release_ready_claim",
                "console/hardware execution remains pending" in bl
                and ("release_ready" not in bl or "not release_ready" in bl),
                "console PENDING + no RELEASE_READY claim")
        A.check("api.body.interim_retired", PIN["interim_pkg_sha256"] in body, "interim sha cited")
        A.check("api.body.final_sha", PIN["pkg_sha256"] in body, "final sha cited")
        A.check("api.body.elf_sha", PIN["elf_sha256"] in body, "elf sha cited")
        A.check("api.body.open264_gap", "OpenH264 OFF" in body, "honest video gap")
        m_assets = meta.get("assets") or []
        names = sorted(a.get("name") for a in m_assets)
        A.check("api.asset_names", names == sorted(ASSETS), str(names))
        for a in m_assets:
            p = d / a["name"]
            b = p.read_bytes()
            dig = "sha256:" + hashlib.sha256(b).hexdigest()
            A.check(f"asset.size.{a['name']}", len(b) == a.get("size"), f"{len(b)} vs {a.get('size')}")
            A.check(f"asset.api_digest.{a['name']}", dig == (a.get("api_digest") or a.get("digest")), dig)

    # --- SHA256SUMS.txt ---
    sums_txt = (d / "SHA256SUMS.txt").read_text(encoding="utf-8", errors="replace")
    sums, full = parse_sums(sums_txt)
    A.check("sums.full_package.sha", full.get("sha256") == PIN["pkg_sha256"], full.get("sha256", ""))
    A.check("sums.full_package.bytes", full.get("bytes") == str(PIN["pkg_bytes"]), full.get("bytes", ""))
    A.check("sums.full_package.name", full.get("full_package") == PIN["pkg_name"], full.get("full_package", ""))
    A.check("sums.single_file_note", "single-file" in sums_txt.lower(), "no split parts")
    A.check("sums.no_part_lines", ".part-" not in sums_txt, "no split entries")
    for name in ("package-report.json", "build-info.txt", "reproduce.sh", "release-manifest.json"):
        A.check(f"sums.named.{name}", sums.get(name) == sha256_file(d / name), sums.get(name, ""))
    for name in ASSETS:
        if name in sums:
            A.check(f"sums.matches_local.{name}", sums[name] == sha256_file(d / name), name)

    # --- release-manifest.json ---
    rm = load_json(d / "release-manifest.json")
    A.check("manifest.schema", rm.get("schema") == "dg.ps4-release-single/1", str(rm.get("schema")))
    pkg = rm.get("package") or {}
    A.check("manifest.pkg.name", pkg.get("name") == PIN["pkg_name"], str(pkg.get("name")))
    A.check("manifest.pkg.sha256", pkg.get("sha256") == PIN["pkg_sha256"], str(pkg.get("sha256")))
    A.check("manifest.pkg.bytes", pkg.get("bytes") == PIN["pkg_bytes"], str(pkg.get("bytes")))
    A.check("manifest.pkg.magic", pkg.get("magic") == "7f434e54", str(pkg.get("magic")))
    mfiles = {f.get("name"): f for f in rm.get("files") or []}
    A.check("manifest.files.set", sorted(mfiles) == ["build-info.txt", "package-report.json", "reproduce.sh"], str(sorted(mfiles)))
    for n, f in mfiles.items():
        p = d / n
        A.check(f"manifest.files.sha.{n}", f.get("sha256") == sha256_file(p), n)
        A.check(f"manifest.files.bytes.{n}", f.get("bytes") == p.stat().st_size, n)

    # --- package-report.json ---
    pr = load_json(d / "package-report.json")
    A.check("report.schema", pr.get("schema") == "dg.ps4-package-report/1", str(pr.get("schema")))
    A.check("report.status", pr.get("status") == "ok", str(pr.get("status")))
    A.check("report.mode_full", pr.get("mode") == "full" and pr.get("dry_run") is False, str(pr.get("mode")))
    pk = pr.get("package") or {}
    A.check("report.pkg.sha", pk.get("sha256") == PIN["pkg_sha256"], str(pk.get("sha256")))
    A.check("report.pkg.bytes", pk.get("bytes") == PIN["pkg_bytes"], str(pk.get("bytes")))
    A.check("report.pkg.magic", pk.get("magic") == "7f434e54", str(pk.get("magic")))
    A.check("report.pkg.name", pk.get("name") == PIN["pkg_name"], str(pk.get("name")))
    app = pr.get("app") or {}
    A.check("report.elf.sha", (app.get("elf") or {}).get("sha256") == PIN["elf_sha256"], str((app.get("elf") or {}).get("sha256")))
    A.check("report.elf.bytes", (app.get("elf") or {}).get("bytes") == PIN["elf_bytes"], str((app.get("elf") or {}).get("bytes")))
    A.check("report.elf.magic", (app.get("elf") or {}).get("magic") == "7f454c46", str((app.get("elf") or {}).get("magic")))
    A.check("report.eboot.sha", (app.get("eboot") or {}).get("sha256") == PIN["eboot_sha256"], str((app.get("eboot") or {}).get("sha256")))
    A.check("report.eboot.bytes", (app.get("eboot") or {}).get("bytes") == PIN["eboot_bytes"], str((app.get("eboot") or {}).get("bytes")))
    A.check("report.elf.not_bad_elf", not str((app.get("elf") or {}).get("sha256", "")).startswith(PIN["bad_elf_sha256"]), "elf not be81fbd2")
    A.check("report.extras.count", pr.get("extra_asset_file_count") == 321, str(pr.get("extra_asset_file_count")))
    A.check("report.extras.bytes", pr.get("extra_asset_total_bytes") == 191388946, str(pr.get("extra_asset_total_bytes")))
    st = pr.get("staging") or {}
    A.check("report.staging.files", st.get("file_count") == 423, str(st.get("file_count")))
    A.check("report.staging.assets", st.get("asset_file_count") == 96, str(st.get("asset_file_count")))
    val = pr.get("validation") or {}
    pv = val.get("pkg_validate") or {}
    A.check("report.validate.28_0", pv.get("ok_checks") == 28 and pv.get("fail_checks") == 0 and pv.get("exit_code") == 0, json.dumps(pv))
    pe = val.get("pkg_extract") or {}
    A.check("report.extract.421", pe.get("checked_files") == 421 and pe.get("matched_files") == 421 and not pe.get("mismatches") and pe.get("exit_code") == 0, json.dumps({k: pe.get(k) for k in ("checked_files", "matched_files", "mismatches", "exit_code")}))
    pl = val.get("pkg_listentries") or {}
    A.check("report.listentries.14", pl.get("entries") == 14 and pl.get("has_param_sfo") and pl.get("has_icon0_png"), json.dumps(pl))
    b = pr.get("bundle") or {}
    A.check("report.bundle.id", (b.get("lock") or {}).get("build_id") == "game-bundle-v2", str((b.get("lock") or {}).get("build_id")))
    A.check("report.bundle.manifest_sha", (b.get("manifest") or {}).get("sha256") == PIN["bundle_manifest_sha256"], str((b.get("manifest") or {}).get("sha256")))
    A.check("report.bundle.reference_label", (b.get("reference") or {}).get("reference_label") == "bundle-uniform720-v2", str((b.get("reference") or {}).get("reference_label")))
    counts = b.get("counts") or {}
    A.check("report.bundle.counts", counts.get("packs") == 10 and counts.get("entries") == 2681 and counts.get("loose_entries") == 85 and counts.get("packed_entries") == 2596, json.dumps(counts))
    totals = b.get("totals") or {}
    A.check("report.bundle.totals", totals.get("total_bytes") == 2563189791 and totals.get("budget_bytes") == 2684354560 and totals.get("budget_compliant") is True and totals.get("loose_bytes") == 118386369, json.dumps(totals))
    A.check("report.toolchain.root", "OpenOrbis" in str((pr.get("toolchain") or {}).get("root", "")), "toolchain root recorded")

    # --- build-info.txt ---
    bi: dict[str, str] = {}
    for line in (d / "build-info.txt").read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            bi[k.strip()] = v.strip()
    A.check("buildinfo.pkg_sha", bi.get("pkg_sha256") == PIN["pkg_sha256"], bi.get("pkg_sha256", ""))
    A.check("buildinfo.pkg_bytes", bi.get("pkg_bytes") == str(PIN["pkg_bytes"]), bi.get("pkg_bytes", ""))
    A.check("buildinfo.elf_sha", bi.get("elf_sha256") == PIN["elf_sha256"], bi.get("elf_sha256", ""))
    A.check("buildinfo.eboot_sha", bi.get("eboot_sha256") == PIN["eboot_sha256"], bi.get("eboot_sha256", ""))
    A.check("buildinfo.oelf_sha", bi.get("oelf_sha256") == PIN["oelf_sha256"], bi.get("oelf_sha256", ""))
    A.check("buildinfo.manifest_sha", bi.get("prepared_movies_manifest_sha256") == PIN["manifest_sha256"], bi.get("prepared_movies_manifest_sha256", ""))
    A.check("buildinfo.extras_321", bi.get("extra_asset_file_count") == "321" and bi.get("extra_file_count") == "321", bi.get("extra_asset_file_count", ""))
    A.check("buildinfo.single_file", bi.get("split_release") == "0" and bi.get("package_mode") == "full", bi.get("split_release", ""))
    A.check("buildinfo.gnm_on", bi.get("render_ps4_gnm") == "ON", bi.get("render_ps4_gnm", ""))
    A.check("buildinfo.openorbis_sha", bi.get("openorbis_sha256") == PIN["openorbis_sha256"], bi.get("openorbis_sha256", ""))
    A.check("buildinfo.validate", bi.get("pkg_validate_ok_checks") == "28" and bi.get("pkg_validate_fail_checks") == "0", bi.get("pkg_validate_ok_checks", ""))
    A.check("buildinfo.extract_421", bi.get("pkg_extract_checked_files") == "421" and bi.get("pkg_extract_matched_files") == "421", bi.get("pkg_extract_matched_files", ""))
    A.check("buildinfo.no_interim_sha", PIN["interim_pkg_sha256"] not in (d / "build-info.txt").read_text(encoding="utf-8", errors="replace"), "interim sha absent")
    A.check("buildinfo.elf_not_bad", not bi.get("elf_sha256", "").startswith(PIN["bad_elf_sha256"]), "elf not be81fbd2")
    # known metadata quirks: pkg_report_sha256 carries the pkg sha (not report sha); flag as warning, not identity failure
    A.check("buildinfo.pkg_report_sha.key_matches_pkg", bi.get("pkg_report_sha256") == PIN["pkg_sha256"], "known key quirk documented")

    # --- final_delivery.json ---
    fd = load_json(d / "final_delivery.json")
    A.check("delivery.schema", fd.get("schema") == "dgps4.p93.final-delivery/1", str(fd.get("schema")))
    A.check("delivery.sha", fd.get("sha256") == PIN["pkg_sha256"], str(fd.get("sha256")))
    A.check("delivery.md5", fd.get("md5") == PIN["pkg_md5"], str(fd.get("md5")))
    A.check("delivery.bytes", fd.get("size") == PIN["pkg_bytes"] and fd.get("bytes") == PIN["pkg_bytes"], str(fd.get("bytes")))
    A.check("delivery.single_file", fd.get("single_file") is True and str(fd.get("split_release")) == "0", "single file")
    A.check("delivery.tag", fd.get("release_tag") == PIN["tag"], str(fd.get("release_tag")))
    A.check("delivery.source_commit", fd.get("source_commit") == PIN["source_commit"], str(fd.get("source_commit")))
    A.check("delivery.elf_sha", fd.get("embedded_elf_sha256") == PIN["elf_sha256"], str(fd.get("embedded_elf_sha256")))
    A.check("delivery.eboot_sha", fd.get("embedded_eboot_sha256") == PIN["eboot_sha256"], str(fd.get("embedded_eboot_sha256")))
    A.check("delivery.manifest_sha", fd.get("prepared_movies_manifest_sha256") == PIN["manifest_sha256"], str(fd.get("prepared_movies_manifest_sha256")))
    A.check("delivery.shader_manifest_sha", fd.get("shader_manifest_sha256") == PIN["shader_manifest_sha256"], str(fd.get("shader_manifest_sha256")))
    A.check("delivery.extras_321", fd.get("extra_asset_file_count") == 321, str(fd.get("extra_asset_file_count")))
    A.check("delivery.gofile_page", fd.get("downloadPage") == PIN["gofile_page"] and fd.get("url") == PIN["gofile_page"], str(fd.get("downloadPage")))
    A.check("delivery.no_interim", fd.get("sha256") != PIN["interim_pkg_sha256"] and fd.get("bytes") != PIN["interim_pkg_bytes"], "not interim")
    A.check("delivery.elf_not_bad", not str(fd.get("embedded_elf_sha256", "")).startswith(PIN["bad_elf_sha256"]), "elf not be81fbd2")
    A.check("delivery.report_sha", fd.get("package_report_sha256") == sha256_file(d / "package-report.json"), str(fd.get("package_report_sha256")))
    A.check("delivery.name", fd.get("name") == PIN["pkg_name"] and fd.get("filename") == PIN["pkg_name"], str(fd.get("name")))
    mirrors = fd.get("mirrors") or []
    A.check("delivery.mirrors", len(mirrors) >= 2 and all(str(m.get("url", "")).startswith("https://gofile.io/d/") for m in mirrors), str(len(mirrors)))

    # --- verify_p30_release_v21_artifact.json ---
    vp = load_json(d / "verify_p30_release_v21_artifact.json")
    A.check("p30.schema", vp.get("schema") == "dg.ps4-p30-verification-result/1", str(vp.get("schema")))
    A.check("p30.ok", vp.get("ok") is True and vp.get("verdict") == "PASS", str(vp.get("verdict")))
    A.check("p30.mode", vp.get("mode") == "release" and vp.get("release_layout") == "single-file", f"{vp.get('mode')}/{vp.get('release_layout')}")
    cnt = vp.get("counts") or {}
    A.check("p30.counts", cnt.get("passed") == 160 and cnt.get("failed") == 0 and cnt.get("total") == 160 and not vp.get("errors"), json.dumps(cnt))
    exp = vp.get("expected") or {}
    A.check("p30.expected.sha", exp.get("sha256") == PIN["pkg_sha256"] and exp.get("bytes") == PIN["pkg_bytes"], str(exp.get("sha256")))
    A.check("p30.expected.reference", exp.get("reference_label") == "bundle-uniform720-v2", str(exp.get("reference_label")))
    A.check("p30.expected.counts", exp.get("bundle_entries") == 2681 and exp.get("bundle_loose_entries") == 85 and exp.get("bundle_packs") == 10, "bundle counts")

    # --- live_release_verification_v21.json ---
    lv = load_json(d / "live_release_verification_v21.json")
    A.check("live.schema", lv.get("schema") == "dgps4.p93.live-release-verification/1", str(lv.get("schema")))
    A.check("live.verdict", lv.get("verdict") == "PASS" and lv.get("ok") is True and lv.get("passed") is True, str(lv.get("verdict")))
    A.check("live.mode_final", lv.get("mode") == "final", str(lv.get("mode")))
    A.check("live.sha", lv.get("sha256") == PIN["pkg_sha256"] and (lv.get("observed") or {}).get("sha256") == PIN["pkg_sha256"], str(lv.get("sha256")))
    A.check("live.bytes", lv.get("bytes") == PIN["pkg_bytes"] and (lv.get("observed") or {}).get("bytes") == PIN["pkg_bytes"], str(lv.get("bytes")))
    A.check("live.checks", lv.get("checks_total") == 64 and lv.get("checks_passed") == 64 and lv.get("checks_failed") == 0, f"{lv.get('checks_passed')}/{lv.get('checks_total')}")
    A.check("live.gofile", lv.get("download_page") == PIN["gofile_page"], str(lv.get("download_page")))
    rs = lv.get("raw_download_summary") or {}
    A.check("live.raw_download", rs.get("ok") is True and rs.get("sha256") == PIN["pkg_sha256"] and rs.get("bytes") == PIN["pkg_bytes"] and rs.get("http_status") == 200, json.dumps({k: rs.get(k) for k in ("ok", "http_status", "sha256", "bytes")}))

    # --- reproduce.sh ---
    rep = (d / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    A.check("reproduce.repo_commit", "repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'" in rep, "repo_commit 5ad3c14a")
    A.check("reproduce.no_split", "export PS4_SPLIT_RELEASE='0'" in rep, "split 0")
    A.check("reproduce.observed_sha", PIN["pkg_sha256"] in rep, "observed pkg sha")
    A.check("reproduce.no_host_git_shader_cmd", "Program Files/Git/app0" not in rep, "no host shader path")

    return A.summary({"dir": str(d)})


def run_neg(base: Path, meta: Path | None, name: str, fn) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="p95a16_neg_"))
    try:
        dst = tmp / "rel"
        shutil.copytree(base, dst)
        mp = None
        if meta and meta.is_file():
            mp = tmp / "_api_meta.json"
            shutil.copy2(meta, mp)
        fn(dst, mp)
        res = audit_dir(dst, mp)
        caught = not res["ok"]
        return {"name": name, "caught": caught, "failed_count": res["failed"],
                "failed_names": [c["name"] for c in res.get("failed_checks", [])][:6]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def selftest(base: Path, meta: Path | None) -> dict:
    import re as _re

    def tamper_asset(d, m):
        p = d / "SHA256SUMS.txt"; p.write_text(p.read_text(encoding="utf-8").replace("acecfb6f", "00000000", 1), encoding="utf-8")

    def tamper_report_sha(d, m):
        p = d / "final_delivery.json"
        j = load_json(p); j["sha256"] = "0" * 64
        p.write_text(json.dumps(j, indent=2), encoding="utf-8")

    def make_interim(d, m):
        p = d / "final_delivery.json"
        j = load_json(p); j["sha256"] = PIN["interim_pkg_sha256"]; j["size"] = j["bytes"] = PIN["interim_pkg_bytes"]
        p.write_text(json.dumps(j, indent=2), encoding="utf-8")

    def bad_elf(d, m):
        p = d / "package-report.json"
        j = load_json(p); j["app"]["elf"]["sha256"] = PIN["bad_elf_sha256"] + "0" * 56
        p.write_text(json.dumps(j), encoding="utf-8")

    def missing_asset(d, m):
        (d / "verify_p30_release_v21_artifact.json").unlink()

    def split_note(d, m):
        p = d / "release-manifest.json"
        j = load_json(p); j["schema"] = "dg.ps4-release-split/1"
        p.write_text(json.dumps(j), encoding="utf-8")

    def pending_missing_body(d, m):
        if m is None or not m.is_file():
            return
        j = load_json(m); j["body"] = j.get("body", "").replace("PENDING", "DONE")
        m.write_text(json.dumps(j), encoding="utf-8")

    def prerelease_false(d, m):
        if m is None or not m.is_file():
            return
        j = load_json(m); j["prerelease"] = False
        m.write_text(json.dumps(j), encoding="utf-8")

    def live_fail(d, m):
        p = d / "live_release_verification_v21.json"
        j = load_json(p); j["checks_passed"] = 63
        p.write_text(json.dumps(j), encoding="utf-8")

    def manifest_bytes(d, m):
        p = d / "release-manifest.json"
        j = load_json(p); j["package"]["bytes"] = PIN["interim_pkg_bytes"]
        p.write_text(json.dumps(j), encoding="utf-8")

    cases = [
        ("tamper_sums_hash", tamper_asset),
        ("tamper_delivery_sha", tamper_report_sha),
        ("interim_identity", make_interim),
        ("stale_bad_elf", bad_elf),
        ("missing_p30_asset", missing_asset),
        ("split_schema", split_note),
        ("body_pending_removed", pending_missing_body),
        ("api_prerelease_false", prerelease_false),
        ("live_63_of_64", live_fail),
        ("manifest_wrong_bytes", manifest_bytes),
    ]
    out = [run_neg(base, meta, n, f) for n, f in cases]
    return {"cases": out, "caught": sum(1 for c in out if c["caught"]), "total": len(out),
            "all_caught": all(c["caught"] for c in out)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=False, help="release asset directory")
    ap.add_argument("--meta", default=None, help="GitHub API metadata JSON")
    ap.add_argument("--out", default=None, help="write JSON result")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    base = Path(a.dir)
    meta = Path(a.meta) if a.meta else (base / "_api_meta.json")
    if not meta.is_file():
        meta = None
    if a.selftest:
        st = selftest(base, meta)
        print(f"[selftest] caught {st['caught']}/{st['total']} all={st['all_caught']}")
        if a.out:
            Path(a.out).write_text(json.dumps(st, indent=1), encoding="utf-8")
        return 0 if st["all_caught"] else 1
    res = audit_dir(base, meta)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"[p95-a16-release-audit] {'PASS' if res['ok'] else 'FAIL'} checks={res['passed']}/{res['total']} failed={res['failed']}")
    for c in res.get("failed_checks", []):
        print("  FAIL", c["name"], c["detail"])
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
