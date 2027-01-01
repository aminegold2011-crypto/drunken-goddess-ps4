#!/usr/bin/env python3
"""Live-release verification for ps4-fake-pkg-v2.1 (p93, agent-51).

Re-verifies freshly re-downloaded GitHub release assets against an explicit,
fail-closed expectation manifest (``reports/evidence/p93/v21_expectation.json``)
and the published release API JSON.  Re-runs OpenOrbis v0.5.4 PkgTool
validate/listentries/extract/extractentry on the joined PKG and checks that the
embedded runtime is the final p92 GNM-ON ELF (not the v2.0 p21 ELF).

Exit codes: 0 all checks passed; 2 verification/usage failure.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import sys
import struct
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_live_release_agent51 as base  # noqa: E402

SCHEMA = "dgps4.p93.live-release-v21-verification/1"
EXPECT_SCHEMA = "dgps4.p93.v21-expectation/1"
V20_ELF = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
V20_PKG = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"
REHEARSAL_ELF = "abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d"
REHEARSAL_PKG = "d2711b859b4bb6ad3858682757f7618ead7cba9d19944aa98f3cb9856c090ebc"
BUNDLE_LABEL = "bundle-uniform720-v2"
REFERENCE_FILE_SHA256 = "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_hash(v: Any) -> bool:
    return isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) is not None


def validate_expectation(exp: Any) -> list[str]:
    """Fail-closed validation of the pinned v2.1 expectation manifest."""
    errs: list[str] = []
    if not isinstance(exp, dict):
        return ["expectation is not a JSON object"]
    if exp.get("schema") != EXPECT_SCHEMA:
        errs.append(f"schema={exp.get('schema')!r}")
    tag = exp.get("tag")
    if not isinstance(tag, str) or not tag.startswith("ps4-fake-pkg-v2.1"):
        errs.append(f"tag must be ps4-fake-pkg-v2.1*: {tag!r}")
    if not isinstance(exp.get("release_id"), int) or exp["release_id"] <= 0:
        errs.append("release_id must be a positive int")
    if not isinstance(exp.get("target_commit"), str) or not re.fullmatch(r"[0-9a-f]{40}", exp["target_commit"]):
        errs.append("target_commit must be a 40-hex commit")
    if exp.get("draft") is not False or exp.get("prerelease") is not True:
        errs.append("draft must be false and prerelease true")
    if exp.get("supersedes_tag") != "ps4-fake-pkg-v2.0":
        errs.append("supersedes_tag must be ps4-fake-pkg-v2.0")
    assets = exp.get("assets")
    if not isinstance(assets, dict) or not assets:
        errs.append("assets must be a non-empty object")
        assets = {}
    for name, rec in assets.items():
        if not isinstance(rec, dict) or not isinstance(rec.get("bytes"), int) or rec["bytes"] <= 0 or not is_hash(rec.get("sha256")):
            errs.append(f"asset {name}: bad record")
    if isinstance(exp.get("asset_count"), int) and exp["asset_count"] != len(assets):
        errs.append(f"asset_count={exp['asset_count']} != assets map {len(assets)}")
    if isinstance(exp.get("total_bytes"), int) and assets and all(isinstance(r, dict) and isinstance(r.get("bytes"), int) for r in assets.values()):
        if exp["total_bytes"] != sum(r["bytes"] for r in assets.values()):
            errs.append("total_bytes != sum(asset bytes)")
    pkg = exp.get("pkg", {})
    if not isinstance(pkg, dict) or not isinstance(pkg.get("bytes"), int) or not is_hash(pkg.get("sha256")):
        errs.append("pkg bad")
    else:
        if pkg["sha256"] == V20_PKG:
            errs.append("pkg sha equals superseded v2.0 PKG")
        if pkg["sha256"] == REHEARSAL_PKG:
            errs.append("pkg sha equals unpublishable rehearsal PKG")
        if pkg.get("magic") != "7f434e54":
            errs.append("pkg magic must be 7f434e54")
    app = exp.get("app", {})
    elf = app.get("elf", {}) if isinstance(app, dict) else {}
    eboot = app.get("eboot", {}) if isinstance(app, dict) else {}
    if not isinstance(elf, dict) or not isinstance(elf.get("bytes"), int) or not is_hash(elf.get("sha256")):
        errs.append("app.elf bad")
    else:
        if elf["sha256"] == V20_ELF:
            errs.append("final ELF equals superseded v2.0 ELF")
        if elf["sha256"] == REHEARSAL_ELF:
            errs.append("final ELF equals rehearsal baseline ELF")
        if elf.get("magic") != "7f454c46" or elf.get("sha256") != exp.get("elf_under_test"):
            errs.append("app.elf must match elf_under_test")
    if not isinstance(eboot, dict) or not isinstance(eboot.get("bytes"), int) or not is_hash(eboot.get("sha256")) or eboot.get("magic") != "4f153d1d":
        errs.append("app.eboot bad")
    parts = exp.get("parts")
    if not isinstance(parts, list) or len(parts) != 2:
        errs.append("parts must have 2 entries")
    else:
        for i, part in enumerate(parts):
            if not isinstance(part, dict) or not isinstance(part.get("name"), str) or not is_hash(part.get("sha256")) or not isinstance(part.get("bytes"), int):
                errs.append(f"part {i} bad")
    pkg_files = exp.get("pkg_files")
    if not isinstance(pkg_files, dict) or set(pkg_files) != {"release-manifest.json", "SHA256SUMS.txt", "package-report.json", "build-info.txt", "reproduce.sh"}:
        errs.append("pkg_files must pin the 5 non-part release files")
    else:
        for n, r in pkg_files.items():
            if not isinstance(r, dict) or not isinstance(r.get("bytes"), int) or not is_hash(r.get("sha256")):
                errs.append(f"pkg_files[{n}] bad")
    if isinstance(assets, dict) and isinstance(pkg_files, dict) and isinstance(parts, list):
        want = set(pkg_files) | {p.get("name") for p in parts if isinstance(p, dict)}
        if set(assets) != want:
            errs.append(f"assets names {sorted(assets)} != pkg files+parts {sorted(want)}")
    extras = exp.get("extras")
    if not isinstance(extras, list) or len(extras) != 8:
        errs.append("extras must list 7 shaders + prepared movies manifest")
    else:
        shaders = [e for e in extras if isinstance(e, dict) and e.get("kind") == "shader"]
        if len(shaders) != 7:
            errs.append(f"expected 7 shader extras, got {len(shaders)}")
        if not any(isinstance(e, dict) and e.get("path") == "assets/prepared_movies_manifest.json" for e in extras):
            errs.append("extras missing assets/prepared_movies_manifest.json")
        for e in extras:
            if not isinstance(e, dict) or not isinstance(e.get("bytes"), int) or not is_hash(e.get("sha256")):
                errs.append(f"extra bad: {e!r}")
    st = exp.get("staging", {})
    if not isinstance(st, dict) or st.get("file_count") != 110 or st.get("asset_file_count") != 96 or st.get("extra_asset_file_count") != 8:
        errs.append("staging must pin file_count=110 asset_file_count=96 extra_asset_file_count=8")
    val = exp.get("validation", {})
    if not isinstance(val, dict) or val.get("pkg_validate_ok") != 28 or val.get("pkg_validate_fail") != 0 or val.get("pkg_extract_checked") != 108 or val.get("pkg_extract_matched") != 108:
        errs.append("validation anchors must pin 28/0 validate and 108/108 extract")
    if not isinstance(exp.get("repo_commit_at_build"), str) or not re.fullmatch(r"[0-9a-f]{40}", exp["repo_commit_at_build"]):
        errs.append("repo_commit_at_build must be 40-hex")
    return errs


def parse_release_v21(raw: Any, expected_tag: str, expected_id: int, expected_target: str) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("release metadata is not a JSON object")
    errors: list[str] = []
    if raw.get("tag_name") != expected_tag:
        errors.append(f"tag_name={raw.get('tag_name')!r} != {expected_tag!r}")
    if raw.get("id") != expected_id:
        errors.append(f"id={raw.get('id')!r} != {expected_id!r}")
    if raw.get("draft") is not False:
        errors.append("draft is not false")
    if raw.get("prerelease") is not True:
        errors.append("prerelease is not true")
    if raw.get("target_commitish") != expected_target:
        errors.append(f"target_commitish={raw.get('target_commitish')!r} != {expected_target!r}")
    assets = raw.get("assets")
    if not isinstance(assets, list):
        errors.append("assets missing")
        assets = []
    parsed: list[dict[str, Any]] = []
    seen: set[str] = set()
    for asset in assets:
        if not isinstance(asset, dict):
            errors.append("non-dict asset")
            continue
        name = asset.get("name")
        size = asset.get("size")
        digest = asset.get("digest")
        state = asset.get("state")
        if not isinstance(name, str) or "/" in name or "\\" in name or name in ("", ".", ".."):
            errors.append(f"unsafe asset name {name!r}")
            continue
        if name in seen:
            errors.append(f"duplicate asset {name}")
            continue
        seen.add(name)
        if not isinstance(size, int) or size <= 0:
            errors.append(f"{name}: bad size {size!r}")
            continue
        if not isinstance(digest, str) or not digest.startswith("sha256:") or not is_hash(digest[7:]):
            errors.append(f"{name}: bad digest {digest!r}")
            continue
        if state != "uploaded":
            errors.append(f"{name}: state={state!r}")
            continue
        parsed.append({"name": name, "size": size, "sha256": digest[7:], "id": asset.get("id"),
                       "browser_download_url": asset.get("browser_download_url")})
    return {
        "tag": expected_tag, "id": raw.get("id"), "published_at": raw.get("published_at"),
        "target_commitish": raw.get("target_commitish"), "prerelease": raw.get("prerelease"),
        "draft": raw.get("draft"), "asset_count": len(assets),
        "total_bytes": sum(a["size"] for a in parsed), "assets": parsed, "errors": errors,
        "html_url": raw.get("html_url"), "name": raw.get("name"),
    }


def run_verification(args: argparse.Namespace) -> int:
    staging = Path(args.staging_dir).resolve()
    exp_path = Path(args.expect).resolve()
    work = Path(args.work_dir).resolve() if args.work_dir else staging / "work"
    checks = base.Checks()
    evidence: dict[str, Any] = {"schema": SCHEMA, "generated_utc": utc_now(),
                                "staging_dir": str(staging), "expectation": str(exp_path)}
    if not exp_path.is_file():
        print(f"missing expectation: {exp_path}", file=sys.stderr)
        return 2
    exp = json.loads(exp_path.read_text(encoding="utf-8"))
    exp_errs = validate_expectation(exp)
    checks.add("expectation.valid", not exp_errs, "; ".join(exp_errs) or "ok")
    if exp_errs:
        evidence["checks"] = {"summary": checks.summary(), "items": checks.items}
        evidence["verdict"] = {"status": "EXPECTATION_INVALID", "exit_code": 2}
        if args.out_json:
            Path(args.out_json).write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"[agent51-live-v21] expectation INVALID: {exp_errs[:5]}")
        return 2
    tag = exp["tag"]
    rel_dir = staging / "pkg"
    api_path = staging / "api" / f"{tag}.json"
    checks.add("api.file", api_path.is_file(), str(api_path))
    if not api_path.is_file():
        return 2
    raw = json.loads(api_path.read_text(encoding="utf-8"))
    try:
        meta = parse_release_v21(raw, tag, exp["release_id"], exp["target_commit"])
    except Exception as exc:  # noqa: BLE001
        checks.add("api.parse", False, str(exc))
        meta = {"assets": [], "errors": [str(exc)], "asset_count": 0, "total_bytes": 0}
    checks.add("api.identity", not meta["errors"], "; ".join(meta["errors"]) or "ok")
    checks.eq("api.asset_count", meta["asset_count"], exp["asset_count"])
    checks.eq("api.total_bytes", meta["total_bytes"], exp["total_bytes"])
    api_assets = {a["name"]: a for a in meta["assets"]}
    assets_out: list[dict[str, Any]] = []
    missing = sorted(set(exp["assets"]) - {p.name for p in rel_dir.iterdir() if p.is_file()}) if rel_dir.is_dir() else sorted(exp["assets"])
    extra = sorted({p.name for p in rel_dir.iterdir() if p.is_file()} - set(exp["assets"])) if rel_dir.is_dir() else []
    checks.add("download.name_set", not missing and not extra, f"missing={missing[:5]} extra={extra[:5]}")
    size_bad: list[str] = []
    sha_bad: list[str] = []
    api_bad: list[str] = []
    local_total = 0
    for name in sorted(exp["assets"]):
        want = exp["assets"][name]
        path = rel_dir / name
        ok_file = path.is_file()
        size = path.stat().st_size if ok_file else -1
        digest = base.sha256_file(path) if ok_file else ""
        if ok_file:
            local_total += size
        if size != want["bytes"]:
            size_bad.append(name)
        if digest != want["sha256"]:
            sha_bad.append(name)
        a = api_assets.get(name)
        if not a or a["size"] != want["bytes"] or a["sha256"] != want["sha256"]:
            api_bad.append(name)
        assets_out.append({"name": name, "bytes": size, "sha256": digest, "expected_bytes": want["bytes"],
                           "expected_sha256": want["sha256"], "api_match": a is not None and a["size"] == want["bytes"] and a["sha256"] == want["sha256"],
                           "ok": size == want["bytes"] and digest == want["sha256"]})
    checks.add("download.sizes", not size_bad, f"mismatches={size_bad[:5]}")
    checks.add("download.sha256", not sha_bad, f"mismatches={sha_bad[:5]}")
    checks.add("api.asset_digests", not api_bad, f"mismatches={api_bad[:5]}")
    checks.eq("download.total_bytes", local_total, exp["total_bytes"])
    checks.eq("api.target_commit", meta.get("target_commitish"), exp["target_commit"])
    checks.eq("api.published", (meta.get("draft"), meta.get("prerelease")), (False, True))

    # ---- pinned release files ---------------------------------------------
    for name, want in sorted(exp["pkg_files"].items()):
        path = rel_dir / name
        ok = path.is_file() and path.stat().st_size == want["bytes"] and base.sha256_file(path) == want["sha256"]
        checks.add(f"pkg.file.{name}", ok, f"bytes={path.stat().st_size if path.is_file() else None} sha={want['sha256'][:12]}")

    # Fail closed before trusting release metadata: never crash on missing,
    # tampered or malformed assets, and never proceed with a partial verification.
    try:
        rm = json.loads((rel_dir / "release-manifest.json").read_text(encoding="utf-8"))
        report = json.loads((rel_dir / "package-report.json").read_text(encoding="utf-8"))
        bi = base.parse_build_info((rel_dir / "build-info.txt").read_text(encoding="utf-8"))
        sums_text = (rel_dir / "SHA256SUMS.txt").read_text(encoding="utf-8")
        rep_text = (rel_dir / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
        checks.add("pkg.metadata.parse", isinstance(rm, dict) and isinstance(report, dict) and isinstance(bi, dict),
                   "release-manifest.json/package-report.json/build-info.txt parsed")
    except Exception as exc:  # noqa: BLE001
        checks.add("pkg.metadata.parse", False, f"{type(exc).__name__}: {exc}")
    if checks.summary()["failed"]:
        summary = checks.summary()
        verdict = {"status": "V21_LIVE_RELEASE_VERIFICATION_FAILED", "exit_code": 2,
                   "published_pkg_contains_final_elf": False, "failed": summary["failed"]}
        evidence.update({
            "tag": tag, "release": {k: meta.get(k) for k in ("id", "name", "html_url", "published_at", "target_commitish", "draft", "prerelease", "asset_count", "total_bytes")},
            "assets": assets_out, "checks": {"summary": summary, "items": checks.items}, "verdict": verdict,
        })
        if args.out_json:
            out = Path(args.out_json).resolve()
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"[agent51-live-v21] checks={summary['total']} passed={summary['passed']} failed={summary['failed']}")
        for item in checks.failures()[:20]:
            print(f"  FAIL {item['id']}: {item['detail']}")
        print(f"[agent51-live-v21] status={verdict['status']} exit={verdict['exit_code']}")
        return 2

    pkg = exp["pkg"]
    checks.eq("pkg.release_manifest.schema", rm.get("schema"), "dg.ps4-release-split/1")
    checks.eq("pkg.release_manifest.package",
              (rm.get("package", {}).get("name"), rm.get("package", {}).get("bytes"), rm.get("package", {}).get("sha256"), rm.get("package", {}).get("magic")),
              (pkg["name"], pkg["bytes"], pkg["sha256"], pkg["magic"]))
    checks.eq("pkg.release_manifest.parts",
              [(p.get("name"), p.get("bytes"), p.get("sha256")) for p in rm.get("parts", [])],
              [(p["name"], p["bytes"], p["sha256"]) for p in exp["parts"]])
    split_o = rm.get("split", {})
    checks.add("pkg.release_manifest.split",
               split_o.get("part_count") == 2 and split_o.get("chunk_bytes") == exp["chunk_bytes"]
               and all(p["bytes"] <= 2147483648 for p in exp["parts"]),
               f"part_count={split_o.get('part_count')} chunk={split_o.get('chunk_bytes')}")
    files_ok = True
    for rec in rm.get("files", []):
        n = rec.get("name", "")
        p = rel_dir / n
        want = exp["pkg_files"].get(n)
        if not want or not p.is_file() or p.stat().st_size != want["bytes"] or base.sha256_file(p) != want["sha256"]:
            files_ok = False
    checks.add("pkg.release_manifest.files", files_ok and len(rm.get("files", [])) == 3, f"count={len(rm.get('files', []))}")

    sums = base.parse_sha256sums(sums_text)
    checks.add("pkg.sha256sums.parse", not sums["errors"], "; ".join(sums["errors"]) or "ok")
    part_names = {p["name"] for p in exp["parts"]}
    expected_sum_names = part_names | {n for n in exp["pkg_files"] if n != "SHA256SUMS.txt"}
    checks.eq("pkg.sha256sums.coverage", sorted(n for _, n in sums["entries"]), sorted(expected_sum_names))
    sum_map = {n: d for d, n in sums["entries"]}
    sums_bad = [n for n, d in sum_map.items() if not (rel_dir / n).is_file() or base.sha256_file(rel_dir / n) != d]
    checks.add("pkg.sha256sums.hashes", not sums_bad, f"mismatches={sums_bad}")
    header_ok = any(re.search(rf"full_package={re.escape(pkg['name'])} bytes={pkg['bytes']} sha256={pkg['sha256']}", c) for c in sums["comments"])
    checks.add("pkg.sha256sums.full_package_header", header_ok, f"comments={len(sums['comments'])}")

    # ---- package-report anchors ------------------------------------------
    checks.eq("pkg.report.identity", (report.get("schema"), report.get("mode"), report.get("dry_run"), report.get("status")),
              ("dg.ps4-package-report/1", "full", False, "ok"))
    app_o = report.get("app", {})
    elf_o = app_o.get("elf", {})
    eboot_o = app_o.get("eboot", {})
    exp_elf = exp["app"]["elf"]
    exp_eboot = exp["app"]["eboot"]
    checks.eq("pkg.report.app.elf", (elf_o.get("bytes"), elf_o.get("sha256"), elf_o.get("magic")),
              (exp_elf["bytes"], exp_elf["sha256"], "7f454c46"))
    checks.eq("pkg.report.app.eboot", (eboot_o.get("bytes"), eboot_o.get("sha256"), eboot_o.get("magic"), app_o.get("fself")),
              (exp_eboot["bytes"], exp_eboot["sha256"], "4f153d1d", "created-from-elf"))
    rpkg = report.get("package", {})
    checks.eq("pkg.report.package", (rpkg.get("name"), rpkg.get("bytes"), rpkg.get("sha256"), rpkg.get("magic")),
              (pkg["name"], pkg["bytes"], pkg["sha256"], pkg["magic"]))
    checks.add("pkg.report.elf_is_final",
               elf_o.get("sha256") not in (V20_ELF, REHEARSAL_ELF) and elf_o.get("sha256") == exp_elf["sha256"],
               f"elf={elf_o.get('sha256')}")
    bundle_o = report.get("bundle", {})
    counts_o = bundle_o.get("counts", {})
    totals_o = bundle_o.get("totals", {})
    bt = base.BUNDLE_TOTALS
    checks.add("pkg.report.bundle.counts",
               counts_o.get("packs") == 10 and counts_o.get("entries") == 2681 and counts_o.get("loose_entries") == 85
               and counts_o.get("packed_entries") == 2596 and counts_o.get("loose_hashes_verified") == 85,
               json.dumps(counts_o, sort_keys=True))
    checks.add("pkg.report.bundle.totals",
               totals_o.get("pack_bytes") == bt["pack_bytes"] and totals_o.get("loose_bytes") == bt["loose_bytes"]
               and totals_o.get("total_bytes") == bt["total_bytes"] and totals_o.get("budget_bytes") == bt["budget_bytes"]
               and totals_o.get("budget_compliant") is True and totals_o.get("budget_headroom") == bt["headroom_bytes"],
               json.dumps(totals_o, sort_keys=True))
    ref_o = bundle_o.get("reference", {})
    ref_meta = ref_o.get("reference_meta", {}) if isinstance(ref_o.get("reference_meta"), dict) else {}
    checks.add("pkg.report.bundle.reference",
               ref_o.get("reference_verified") is True and ref_o.get("reference_kind") == "versioned-reference-json"
               and ref_o.get("reference_label") == BUNDLE_LABEL and ref_o.get("allow_nonreference") is False
               and ref_meta.get("reference_file_sha256") == REFERENCE_FILE_SHA256
               and ref_meta.get("schema") == "dg.ps4-bundle-reference/1",
               f"verified={ref_o.get('reference_verified')} label={ref_o.get('reference_label')} ref_sha={ref_meta.get('reference_file_sha256')}")
    val_o = report.get("validation", {})
    pv = rpkg.get("pkg_validate", {})
    pl = rpkg.get("pkg_listentries", {})
    ex = val_o.get("pkg_extract", {})
    checks.add("pkg.report.validation.reference", val_o.get("reference_verified") is True, str(val_o.get("reference_verified")))
    checks.add("pkg.report.validation.pkg_validate",
               pv.get("exit_code") == 0 and pv.get("ok_checks") == exp["validation"]["pkg_validate_ok"]
               and pv.get("fail_checks") == exp["validation"]["pkg_validate_fail"]
               and pv.get("ok_types") == {"Hash": 25, "Limit": 1, "Signature": 2},
               json.dumps({k: pv.get(k) for k in ("exit_code", "ok_checks", "fail_checks", "ok_types")}, sort_keys=True))
    checks.add("pkg.report.validation.listentries",
               isinstance(pl.get("entries"), int) and pl.get("entries", 0) >= 14
               and pl.get("has_param_sfo") is True and pl.get("has_icon0_png") is True,
               json.dumps({k: pl.get(k) for k in ("entries", "has_param_sfo", "has_icon0_png")}, sort_keys=True))
    checks.add("pkg.report.validation.extract",
               ex.get("exit_code") == 0 and ex.get("checked_files") == exp["validation"]["pkg_extract_checked"]
               and ex.get("matched_files") == exp["validation"]["pkg_extract_matched"]
               and ex.get("mismatches") == [] and ex.get("root") == "uroot",
               json.dumps({k: ex.get(k) for k in ("exit_code", "checked_files", "matched_files", "mismatches")}, sort_keys=True))
    bm_val = val_o.get("bundle_manifest", {})
    budget_val = val_o.get("budget", {})
    checks.add("pkg.report.validation.bundle_budget",
               bm_val.get("exit_code") == 0 and bm_val.get("verify_payloads") is True
               and budget_val.get("compliant") is True and budget_val.get("total_bytes") == bt["total_bytes"],
               f"bundle_manifest={bm_val.get('exit_code')}/{bm_val.get('verify_payloads')} budget={budget_val.get('compliant')}/{budget_val.get('total_bytes')}")
    staging = report.get("staging", {})
    staging_files = staging.get("files", [])
    checks.eq("pkg.report.staging.count", (len(staging_files), staging.get("file_count")),
              (exp["staging"]["file_count"], exp["staging"]["file_count"]))
    checks.eq("pkg.report.staging.asset_counts",
              (staging.get("asset_file_count"), staging.get("extra_asset_file_count")),
              (exp["staging"]["asset_file_count"], exp["staging"]["extra_asset_file_count"]))
    staging_map = {r.get("path"): r for r in staging_files if isinstance(r, dict)}
    checks.add("pkg.report.staging.records",
               len(staging_map) == exp["staging"]["file_count"]
               and all(is_hash(r.get("sha256")) and isinstance(r.get("bytes"), int) and isinstance(r.get("path"), str) for r in staging_files),
               f"records={len(staging_map)}")
    got_extras = sorted((e.get("kind"), e.get("path"), e.get("bytes"), e.get("sha256")) for e in staging.get("extras", []) if isinstance(e, dict))
    want_extras = sorted((e["kind"], e["path"], e["bytes"], e["sha256"]) for e in exp["extras"])
    checks.eq("pkg.report.staging.extras", got_extras, want_extras)
    anchor_bad: list[str] = []
    check_pairs = [
        ("eboot.bin", exp_eboot["sha256"]),
        ("assets/manifest.json", base.BUNDLE_META["manifest.json"][1]),
        ("sce_sys/param.sfo", rpkg.get("sfo", {}).get("sha256")),
        ("sce_sys/icon0.png", "594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e"),
        ("assets/prepared_movies_manifest.json", "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"),
    ] + [(e["path"], e["sha256"]) for e in exp["extras"]] + [("eboot.bin", exp_eboot["sha256"])]
    for path, sha in check_pairs:
        if staging_map.get(path, {}).get("sha256") != sha:
            anchor_bad.append(path)
    checks.add("pkg.report.staging.anchors", not anchor_bad, f"mismatches={sorted(set(anchor_bad))}")
    for e in exp["extras"]:
        r = staging_map.get(e["path"], {})
        checks.eq(f"pkg.staging.extra.{e['path']}", (r.get("bytes"), r.get("sha256")), (e["bytes"], e["sha256"]))

    # ---- build-info & reproduce provenance -------------------------------
    bi_expect = {
        "openorbis_version": "v0.5.4",
        "openorbis_sha256": "3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526",
        "render_ps4_gnm": "ON", "package_mode": "full", "package_dry_run": "0",
        "elf_bytes": str(exp_elf["bytes"]), "elf_sha256": exp_elf["sha256"],
        "eboot_bytes": str(exp_eboot["bytes"]), "eboot_sha256": exp_eboot["sha256"],
        "pkg_name": pkg["name"], "pkg_bytes": str(pkg["bytes"]), "pkg_sha256": pkg["sha256"], "pkg_magic": "7f434e54",
        "bundle_build_id": "game-bundle-v2", "bundle_manifest_sha256": base.BUNDLE_META["manifest.json"][1],
        "bundle_packs": "10", "bundle_entries": "2681", "bundle_loose_entries": "85",
        "bundle_pack_bytes": str(bt["pack_bytes"]), "bundle_loose_bytes": str(bt["loose_bytes"]),
        "bundle_total_bytes": str(bt["total_bytes"]), "bundle_budget_bytes": str(bt["budget_bytes"]),
        "bundle_budget_headroom": str(bt["headroom_bytes"]), "bundle_budget_compliant": "true",
        "bundle_reference_verified": "true", "bundle_reference_label": BUNDLE_LABEL,
        "pkg_validate_ok_checks": "28", "pkg_validate_fail_checks": "0",
        "pkg_extract_checked_files": str(exp["validation"]["pkg_extract_checked"]),
        "pkg_extract_matched_files": str(exp["validation"]["pkg_extract_matched"]),
        "split_release": "1", "split_chunk_bytes": str(exp["chunk_bytes"]),
        "shader_dir": exp["shader_dir"], "prepared_movies_manifest": exp["prepared_movies_manifest"],
    }
    bi_bad = [k for k, v in bi_expect.items() if bi.get(k) != v]
    checks.add("pkg.build_info.keys", not bi_bad, f"mismatches={bi_bad}")
    checks.add("pkg.build_info.final_elf", bi.get("elf_sha256") == exp_elf["sha256"] and exp_elf["sha256"] not in (V20_ELF, REHEARSAL_ELF),
               f"elf={bi.get('elf_sha256')}")
    rep_needles = [
        f"repo_commit_at_build='{exp['repo_commit_at_build']}'",
        "mode=full dry_run=0",
        f"split_release=1 split_chunk_bytes={exp['chunk_bytes']}",
        f"observed.pkg_sha256={pkg['sha256']}",
        f"observed.pkg_bytes={pkg['bytes']}",
        f"observed.eboot_sha256={exp_eboot['sha256']}",
        "observed.bundle_build_id=game-bundle-v2",
        f"observed.bundle_reference_label={BUNDLE_LABEL}",
    ]
    rep_missing = [n for n in rep_needles if n not in rep_text]
    checks.add("pkg.reproduce.provenance", not rep_missing, f"missing={rep_missing}")

    # ---- join + hash PKG parts -------------------------------------------
    joined_path = work / "joined" / pkg["name"]
    parts = [rel_dir / p["name"] for p in exp["parts"]]
    if all(p.is_file() for p in parts):
        joined = base.join_and_hash(parts, joined_path)
    else:
        joined = {"bytes": 0, "sha256": "", "magic": ""}
    checks.eq("join.bytes", joined["bytes"], pkg["bytes"])
    checks.eq("join.sha256", joined["sha256"], pkg["sha256"])
    checks.eq("join.magic", joined["magic"], pkg["magic"])
    checks.add("join.anchors",
               joined["sha256"] == rm.get("package", {}).get("sha256") == rpkg.get("sha256") == bi.get("pkg_sha256") and header_ok,
               "joined == release-manifest == package-report == build-info == SHA256SUMS header")

    # ---- PkgTool validate / listentries / extract ------------------------
    pt_out: dict[str, Any] = {"provided": bool(args.pkgtool)}
    extract_dir = work / "extract"
    entries_dir = work / "entries"
    eboot_sha = None
    matched = 0
    extracted_count = 0
    if args.pkgtool and joined["sha256"] == pkg["sha256"]:
        pkgtool = Path(args.pkgtool).resolve()
        checks.add("pkgtool.present", pkgtool.is_file(), str(pkgtool))
        pt_out["path"] = str(pkgtool)
        pt_out["sha256"] = base.sha256_file(pkgtool) if pkgtool.is_file() else None
        env = dict(os.environ)
        env.setdefault("DOTNET_ROLL_FORWARD", "Major")
        env.setdefault("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")
        logs = work / "logs"
        logs.mkdir(parents=True, exist_ok=True)

        def run_pt(vargs: list[str], name: str, timeout: int = 900) -> tuple[int, str]:
            proc = subprocess.run([str(pkgtool), *vargs], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=timeout)
            text = (proc.stdout or "") + (proc.stderr or "")
            (logs / f"{name}.log").write_text(text, encoding="utf-8")
            return proc.returncode, text

        rc, text = run_pt(["pkg_validate", str(joined_path)], "pkg_validate")
        val = base.parse_pkgtool_validate(text)
        checks.add("pkgtool.validate.exit", rc == 0, f"exit={rc}")
        checks.add("pkgtool.validate.counts", val["ok"] == 28 and val["fail"] == 0, f"ok={val['ok']} fail={val['fail']} last={val['last_line']!r}")
        checks.add("pkgtool.validate.types", val["has_hash_25"] and val["has_limit_1"] and val["has_signature_2"] and val["has_debug_rif"] and val["has_pkg_size"],
                   json.dumps(val, sort_keys=True))
        pt_out["validate"] = {"exit_code": rc, **val, "log_sha256": base.sha256_file(logs / "pkg_validate.log")}

        rc, text = run_pt(["pkg_listentries", str(joined_path)], "pkg_listentries")
        le = base.parse_pkgtool_listentries(text)
        checks.add("pkgtool.listentries", rc == 0 and le["count"] == 14 and le["has_param_sfo"] and le["has_icon0_png"] and le["has_digests"],
                   f"exit={rc} count={le['count']} names={le['names']}")
        pt_out["listentries"] = {"exit_code": rc, **le, "log_sha256": base.sha256_file(logs / "pkg_listentries.log")}

        if extract_dir.exists():
            shutil.rmtree(extract_dir)
        extract_dir.mkdir(parents=True, exist_ok=True)
        rc, text = run_pt(["pkg_extract", "--verbose", str(joined_path), str(extract_dir)], "pkg_extract")
        checks.add("pkgtool.extract.exit", rc == 0, f"exit={rc}")
        root = extract_dir / "uroot"
        extracted: dict[str, Path] = {}
        if root.is_dir():
            extracted = {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}
        extracted_count = len(extracted)
        missing_x: list[str] = []
        mismatches_x: list[str] = []
        for rel, rec in staging_map.items():
            path = extracted.get(rel)
            if path is None:
                missing_x.append(rel)
                continue
            if path.stat().st_size != rec.get("bytes") or base.sha256_file(path) != rec.get("sha256"):
                mismatches_x.append(rel)
            else:
                matched += 1
        expected_missing = sorted(k for k, v in staging_map.items() if v.get("header_entry") is True)
        checks.eq("pkgtool.extract.missing_only_header_entries", sorted(missing_x), expected_missing)
        checks.eq("pkgtool.extract.matched", matched, exp["validation"]["pkg_extract_matched"])
        checks.add("pkgtool.extract.mismatches", not mismatches_x, f"mismatches={mismatches_x[:5]}")
        expected_extracted = {k for k, v in staging_map.items() if not v.get("header_entry")} | {"sce_sys/keystone"}
        checks.eq("pkgtool.extract.file_set", sorted(extracted), sorted(expected_extracted))
        eb = extracted.get("eboot.bin")
        eboot_sha = base.sha256_file(eb) if eb else None
        eboot_magic = eb.open("rb").read(4).hex() if eb else ""
        checks.add("pkgtool.extract.eboot",
                   eb is not None and eb.stat().st_size == exp_eboot["bytes"] and eboot_sha == exp_eboot["sha256"] and eboot_magic == "4f153d1d",
                   f"bytes={eb.stat().st_size if eb else None} sha={eboot_sha} magic={eboot_magic}")
        man_ext = extracted.get("assets/manifest.json")
        checks.add("pkgtool.extract.bundle_manifest_anchor",
                   man_ext is not None and base.sha256_file(man_ext) == base.BUNDLE_META["manifest.json"][1],
                   f"sha={base.sha256_file(man_ext) if man_ext else None}")
        for e in exp["extras"]:
            if e["kind"] != "shader":
                continue
            p = extracted.get(e["path"])
            checks.add(f"pkgtool.extract.{e['path']}",
                       p is not None and p.stat().st_size == e["bytes"] and base.sha256_file(p) == e["sha256"],
                       f"bytes={p.stat().st_size if p else None}")

        entries_dir.mkdir(parents=True, exist_ok=True)
        entry_out: dict[str, Any] = {}
        out_icon = entries_dir / "icon0.png"
        if out_icon.exists():
            out_icon.unlink()
        rc_i, _ = run_pt(["pkg_extractentry", str(joined_path), "13", str(out_icon)], "pkg_extractentry_13")
        icon_sha = base.sha256_file(out_icon) if out_icon.is_file() else None
        icon_bytes = out_icon.stat().st_size if out_icon.is_file() else None
        icon_exp = staging_map.get("sce_sys/icon0.png", {})
        icon_ok = rc_i == 0 and icon_sha == icon_exp.get("sha256") and icon_bytes == icon_exp.get("bytes")
        checks.add("pkgtool.extractentry.sce_sys/icon0.png", icon_ok, f"exit={rc_i} sha={icon_sha} expected={icon_exp.get('sha256')}")
        entry_out["sce_sys/icon0.png"] = {"entry_id": 13, "name": "ICON0_PNG", "exit_code": rc_i, "bytes": icon_bytes,
                                          "sha256": icon_sha, "expected_sha256": icon_exp.get("sha256"), "match": icon_ok}
        out_sfo = entries_dir / "param.sfo"
        if out_sfo.exists():
            out_sfo.unlink()
        rc_s, _ = run_pt(["pkg_extractentry", str(joined_path), "9", str(out_sfo)], "pkg_extractentry_9")
        psf = base.parse_psf(out_sfo.read_bytes()) if out_sfo.is_file() else {"ok": False, "errors": ["missing"], "fields": {}, "count": 0, "bytes": 0, "sha256": None}
        sfo_fields = rpkg.get("sfo", {}).get("fields", {})
        meta_fields = report.get("metadata", {})
        field_bad = [k for k, v in sfo_fields.items() if psf["fields"].get(k) != v]
        meta_expect = {
            "APP_TYPE": struct.pack("<I", int(meta_fields.get("app_type", -1)) & 0xFFFFFFFF).hex(),
            "ATTRIBUTE": struct.pack("<I", int(meta_fields.get("attribute", -1)) & 0xFFFFFFFF).hex(),
            "SYSTEM_VER": struct.pack("<I", int(meta_fields.get("system_ver", -1)) & 0xFFFFFFFF).hex(),
            "DOWNLOAD_DATA_SIZE": struct.pack("<I", int(meta_fields.get("download_data_size", -1)) & 0xFFFFFFFF).hex(),
        }
        meta_bad = [k for k, v in meta_expect.items() if psf["fields"].get(k) != v]
        tool_fields_ok = all(k in psf["fields"] and psf["fields"][k] for k in ("PUBTOOLINFO", "PUBTOOLVER"))
        sfo_ok = rc_s == 0 and psf["ok"] and not field_bad and not meta_bad and tool_fields_ok and psf["count"] == 12
        checks.add("pkgtool.extractentry.sce_sys/param.sfo", sfo_ok,
                   f"exit={rc_s} bytes={psf.get('bytes')} count={psf.get('count')} field_bad={field_bad} meta_bad={meta_bad} tool_fields={tool_fields_ok}")
        entry_out["sce_sys/param.sfo"] = {"entry_id": 9, "name": "PARAM_SFO", "exit_code": rc_s, "bytes": psf.get("bytes"),
                                          "sha256": psf.get("sha256"), "count": psf.get("count"), "fields": psf["fields"],
                                          "staged_param_sfo_sha256": staging_map.get("sce_sys/param.sfo", {}).get("sha256"), "match": sfo_ok}
        pt_out["extract"] = {"exit_code": rc, "log_sha256": base.sha256_file(logs / "pkg_extract.log"),
                             "extracted_files": extracted_count, "staging_matched": matched,
                             "missing": sorted(missing_x), "mismatches": mismatches_x,
                             "eboot_sha256": eboot_sha, "eboot_bytes": eb.stat().st_size if eb else None,
                             "entries": entry_out}
    else:
        checks.add("pkgtool.provided", False, "no --pkgtool supplied or joined PKG hash mismatch")
    pt_out["eboot_sha256"] = eboot_sha
    pt_out["staging_matched"] = matched
    pt_out["extracted_files"] = extracted_count
    pt_out["joined_pkg"] = {"bytes": joined["bytes"], "sha256": joined["sha256"], "magic": joined["magic"]}

    summary = checks.summary()
    ok = summary["failed"] == 0
    verdict = {
        "status": "V21_LIVE_RELEASE_VERIFIED_FINAL_ELF" if ok else "V21_LIVE_RELEASE_VERIFICATION_FAILED",
        "exit_code": 0 if ok else 2,
        "published_pkg_contains_final_elf": bool(ok and elf_o.get("sha256") == exp_elf["sha256"]),
        "supersedes_tag": exp["supersedes_tag"],
        "superseded_pkg_sha256": V20_PKG,
        "superseded_elf_sha256": V20_ELF,
        "final_elf_sha256": exp_elf["sha256"],
        "final_elf_bytes": exp_elf["bytes"],
    }
    evidence.update({
        "tag": tag, "release": {k: meta.get(k) for k in ("id", "name", "html_url", "published_at", "target_commitish", "draft", "prerelease", "asset_count", "total_bytes")},
        "assets": assets_out, "pkg": {"name": pkg["name"], "bytes": pkg["bytes"], "sha256": pkg["sha256"], "magic": pkg["magic"], "joined": joined},
        "package_report": {"app": {"elf": elf_o, "eboot": eboot_o, "fself": app_o.get("fself")},
                           "package": {k: rpkg.get(k) for k in ("name", "bytes", "sha256", "magic", "pkg_validate", "pkg_listentries")},
                           "bundle": {"counts": counts_o, "totals": totals_o, "reference": {"reference_verified": ref_o.get("reference_verified"), "reference_label": ref_o.get("reference_label"), "reference_file_sha256": ref_meta.get("reference_file_sha256")}},
                           "staging": {"file_count": staging.get("file_count"), "asset_file_count": staging.get("asset_file_count"), "extra_asset_file_count": staging.get("extra_asset_file_count")},
                           "extras": staging.get("extras")},
        "build_info_subset": {k: bi.get(k) for k in sorted(bi_expect)},
        "pkgtool": pt_out,
        "checks": {"summary": summary, "items": checks.items},
        "verdict": verdict,
    })
    if args.out_json:
        out = Path(args.out_json).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"[agent51-live-v21] checks={summary['total']} passed={summary['passed']} failed={summary['failed']}")
    for item in checks.failures()[:20]:
        print(f"  FAIL {item['id']}: {item['detail']}")
    print(f"[agent51-live-v21] status={verdict['status']} exit={verdict['exit_code']}")
    return verdict["exit_code"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--staging-dir", required=True, help="dir with api/<tag>.json and pkg/ freshly re-downloaded assets")
    ap.add_argument("--expect", required=True, help="pinned v2.1 expectation JSON")
    ap.add_argument("--pkgtool", help="OpenOrbis v0.5.4 PkgTool.Core.exe")
    ap.add_argument("--work-dir", help="scratch dir for joined PKG / extract")
    ap.add_argument("--out-json", help="evidence JSON output")
    a = ap.parse_args(argv)
    return run_verification(a)


if __name__ == "__main__":
    raise SystemExit(main())
