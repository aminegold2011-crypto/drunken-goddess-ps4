#!/usr/bin/env python3
"""p93 helper agent-56 independent release/artifact/original-game audit.

This tool re-runs, from public/live inputs and the local git clone, the audit
that backs reports/helpers/p93-agent-56.md (task p93, big-team split row P93
follow-up / rotated from P95-08):

  1. Live GitHub release ps4-fake-pkg-v2.1: API metadata + fresh downloads of
     all 8 published assets vs tag blobs (byte/CRLF-normalized alignment).
  2. Canonical PKG identity (stream sha256/md5/magic/bytes) on a local copy.
  3. p30 artifact verifier reproduction: run the tag-committed
     tools/ps4/release_gate/verify_p30_release.py in single-file mode against
     a release dir assembled from downloaded release assets + canonical PKG,
     with the tag-tree analysis/bundle_v2 reference; compare every check name
     and pass/fail status with the owner-committed artifact JSON.
  4. 14 negative controls (positive + 13 mutations + literal 8-asset release
     set) proving the verifier fails closed.
  5. Reproducibility provenance: release tag 35e15dee vs declared build commit
     5ad3c14a (ancestry, diff, missing sources), 321 packaged extras vs tag /
     build / main git trees, uniform720 manifest location, reproduce.sh
     external paths, build-info metadata inconsistencies.
  6. Live evidence chain: live_release_verification_v21.json raw evidence hash
     vs tag blob, final_delivery.json vs measured PKG, SHA256SUMS entries.
  7. Original-game comparison against C:/dgps4-cache/original: original exe and
     pak sha256, 85 original movie payloads read from the original .pak at
     video_inventory.json's declared offsets vs video_inventory + uniform720
     manifest inputs, manifest outputs vs packaged extras, pack_digest
     recomputation, 3 boot pins, 7 shader binaries.

Inputs are prepared by tools/ps4/p93/agent56/README.md commands:
  work dir  : fresh_assets/ (8 downloaded release assets), release json,
              manifest_370f53cf.json, video_inventory_a706f8b9.json,
              blueprint_probe.json, title.json, pkg/<canonical>.pkg (optional
              for verifier step).

Outputs: one JSON per section plus audit_summary_agent56.json in --out-dir.
Exit code 0 only if all executed sections pass (skipped PKG sections are
reported as skipped, not pass).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TAG_NAME = "ps4-fake-pkg-v2.1"
TAG = "35e15deebadc136b9ad76ed51be3d407c6d2afa2"
BUILD = "5ad3c14af19980e608cbaf7f840f82773c52d967"
PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
EXPECTED_PKG = {
    "sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    "md5": "2ff15c6578807a96f54cb398f18ca41a",
    "bytes": 2784952320,
    "magic": "7f434e54",
}
EXPECTED_VERIFIER_SHA = "0a05092b8b6745d5fbffe71b948b253aefa6240669938638e5e4867a5dc9dbe6"
MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_BLOB = "origin/agent-12/help-p93:reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json"
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "analysis/gameplay/extracted/event_scripts/title.json": "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    "analysis/video/video_inventory.json": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
}
ASSET_TAG_PATHS = {
    "build-info.txt": "reports/evidence/p93/release_metadata/build-info.txt",
    "final_delivery.json": "reports/evidence/p93/final_delivery.json",
    "live_release_verification_v21.json": "reports/evidence/p93/live_release_verification_v21.json",
    "package-report.json": "reports/evidence/p93/release_metadata/package-report.json",
    "release-manifest.json": "reports/evidence/p93/release_metadata/release-manifest.json",
    "reproduce.sh": "reports/evidence/p93/release_metadata/reproduce.sh",
    "SHA256SUMS.txt": "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
    "verify_p30_release_v21_artifact.json": "reports/evidence/p93/verify_p30_release_v21_artifact.json",
}
RELEASE_META_FILES = ["build-info.txt", "package-report.json", "release-manifest.json", "reproduce.sh", "SHA256SUMS.txt"]
VERIFIER_CLI = [
    "--expected-sha256", EXPECTED_PKG["sha256"],
    "--expected-bytes", str(EXPECTED_PKG["bytes"]),
    "--expected-label", "bundle-uniform720-v2",
    "--expected-bundle-packs", "10",
    "--expected-bundle-entries", "2681",
    "--expected-bundle-loose", "85",
    "--expected-bundle-pack-bytes", "2444803422",
    "--expected-bundle-loose-bytes", "118386369",
    "--expected-bundle-total-bytes", "2563189791",
]
NEG_DESC = {
    "positive": "unmodified 5 release metadata assets + canonical PKG + tag-tree bundle_v2 reference",
    "m1_manifest_split_schema": "release-manifest schema changed to dg.ps4-release-split/1 (dispatches split verifier; missing split parts)",
    "m2_manifest_with_split_parts": "single schema but manifest.split part_count=2/parts_detail added",
    "m3_extra_file": "extra.txt added to release dir",
    "m4_extra_part_file": "stray IV0000-...pkg.part-aa added",
    "m5_manifest_pkg_sha_tamper": "release-manifest package.sha256 replaced by 0*64",
    "m6_sums_tamper": "SHA256SUMS package-report entry replaced by 0*64",
    "m7_build_info_split": "build-info.txt split_release=0 -> 1 (file hash + semantic)",
    "m8_reproduce_split": "reproduce.sh PS4_SPLIT_RELEASE=0 -> 1 (file hash + semantic)",
    "m9_missing_reproduce": "reproduce.sh deleted",
    "m10_literal_github_8_assets": "literal published GitHub release asset set (8 assets) + PKG; 3 evidence JSONs are extra vs exact-contents rule",
    "m11_manifest_missing_build_info_record": "build-info.txt record removed from release-manifest.files",
    "m12_wrong_cli_expected_sha": "positive dir but --expected-sha256 0*64",
    "m13_reference_tamper": "reference dir label bundle-uniform720-v2 -> bundle-uniform720-vX",
    "m14_truncated_pkg": "4-byte magic-only PKG substituted",
}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class Ctx:
    def __init__(self, repo: Path, work: Path, out: Path, assets: Path, release_json: Path, pkg: Path | None, original: Path):
        self.repo = repo
        self.work = work
        self.out = out
        self.assets = assets
        self.release_json = release_json
        self.pkg = pkg
        self.original = original
        self.verifier = work / "verify_tag_0a05092b.py"
        self.refdir = work / "refdir" / "analysis" / "bundle_v2"
        self.results: dict[str, object] = {}

    def git(self, *args: str, binary: bool = False):
        r = subprocess.run(["git", "-C", str(self.repo)] + list(args), capture_output=True)
        if binary:
            return r.stdout
        return r.stdout.decode("utf-8", "replace")

    def git_rc(self, *args: str) -> int:
        return subprocess.run(["git", "-C", str(self.repo)] + list(args), capture_output=True).returncode

    def blob(self, ref: str, path: str) -> bytes:
        r = subprocess.run(["git", "-C", str(self.repo), "cat-file", "blob", f"{ref}:{path}"], capture_output=True)
        if r.returncode != 0:
            raise FileNotFoundError(f"git blob missing: {ref}:{path}")
        return r.stdout

    def jwrite(self, name: str, obj: object) -> None:
        self.out.mkdir(parents=True, exist_ok=True)
        p = self.out / name
        with p.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(obj, f, indent=2, sort_keys=True)
            f.write("\n")
        print(f"[agent56] wrote {p} ({p.stat().st_size} B)")


def prepare_inputs(ctx: Ctx) -> None:
    """Extract git blobs needed by the audit into the work dir (idempotent)."""
    ctx.work.mkdir(parents=True, exist_ok=True)
    ctx.verifier.write_bytes(ctx.blob(TAG, "tools/ps4/release_gate/verify_p30_release.py"))
    if sha(ctx.verifier.read_bytes()) != EXPECTED_VERIFIER_SHA:
        raise SystemExit("verifier blob sha mismatch")
    (ctx.work / "manifest_370f53cf.json").write_bytes(ctx.blob(MANIFEST_BLOB.split(":", 1)[0], MANIFEST_BLOB.split(":", 1)[1]))
    (ctx.work / "video_inventory_a706f8b9.json").write_bytes(ctx.blob(TAG, "analysis/video/video_inventory.json"))
    (ctx.work / "blueprint_probe.json").write_bytes(ctx.blob(TAG, "analysis/gameplay/blueprint_probe.json"))
    (ctx.work / "title.json").write_bytes(ctx.blob(TAG, "analysis/gameplay/extracted/event_scripts/title.json"))
    if ctx.refdir.exists():
        shutil.rmtree(ctx.refdir)
    ctx.refdir.mkdir(parents=True)
    for path in ctx.git("ls-tree", "-r", "--name-only", TAG, "analysis/bundle_v2").splitlines():
        if not path.strip():
            continue
        rel = path[len("analysis/bundle_v2/"):]
        dest = ctx.refdir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(ctx.blob(TAG, path.strip()))


def section_release_alignment(ctx: Ctx) -> bool:
    rel = json.loads(ctx.release_json.read_text(encoding="utf-8-sig"))
    assets = {a["name"]: a for a in rel["assets"]}
    rows = []
    for name, path in ASSET_TAG_PATHS.items():
        a = (ctx.assets / name).read_bytes()
        b = ctx.blob(TAG, path)
        api = assets.get(name, {})
        rows.append({
            "asset_name": name, "tag_blob_path": path,
            "asset_bytes": len(a), "tag_blob_bytes": len(b),
            "asset_sha256": sha(a), "tag_blob_sha256": sha(b),
            "byte_identical": a == b,
            "asset_crlf_pairs": a.count(b"\r\n"), "tag_blob_crlf_pairs": b.count(b"\r\n"),
            "asset_lf": a.count(b"\n"), "tag_blob_lf": b.count(b"\n"),
            "normalized_lf_equal": a.replace(b"\r\n", b"\n") == b.replace(b"\r\n", b"\n"),
            "github_asset_api_size": api.get("size"),
            "github_asset_api_digest": api.get("digest"),
            "github_asset_sha256_matches_download": (api.get("digest") or "").replace("sha256:", "") == sha(a) if api.get("digest") else None,
            "api_size_matches_download": api.get("size") == len(a),
        })
    all_ok = (
        rel.get("tag_name") == TAG_NAME and rel.get("target_commitish") == TAG
        and rel.get("draft") is False and rel.get("prerelease") is True
        and len(rows) == 8 and set(assets) == set(ASSET_TAG_PATHS)
        and all(r["normalized_lf_equal"] and r["github_asset_sha256_matches_download"] and r["api_size_matches_download"] for r in rows)
    )
    ctx.jwrite("release_asset_alignment_agent56.json", {
        "schema": "dgps4.p93.agent56.release-asset-alignment/1",
        "repo": "aminegold2011-crypto/drunken-goddess-ps4",
        "tag": TAG_NAME, "tag_commit": TAG,
        "tag_is_lightweight": ctx.git("cat-file", "-t", TAG_NAME).strip() == "commit",
        "release": {
            "id": rel.get("id"), "name": rel.get("name"), "tag_name": rel.get("tag_name"),
            "target_commitish": rel.get("target_commitish"), "draft": rel.get("draft"),
            "prerelease": rel.get("prerelease"), "created_at": rel.get("created_at"),
            "published_at": rel.get("published_at"), "html_url": rel.get("html_url"),
            "asset_count": len(assets), "asset_names": sorted(assets),
        },
        "summary": {
            "assets_total": len(rows),
            "byte_identical_to_tag_blob": sum(r["byte_identical"] for r in rows),
            "crlf_only_differences": [r["asset_name"] for r in rows if not r["byte_identical"]],
            "all_aligned": all_ok,
        },
        "assets": rows,
    })
    ctx.results["release_alignment"] = {"ok": all_ok, "assets": len(rows)}
    return all_ok


def section_pkg_identity(ctx: Ctx) -> bool | None:
    if not ctx.pkg or not ctx.pkg.is_file():
        ctx.results["pkg_identity"] = {"ok": None, "skipped": "no local canonical PKG supplied"}
        return None
    h256 = hashlib.sha256()
    hmd5 = hashlib.md5()
    magic = None
    with ctx.pkg.open("rb") as f:
        while True:
            b = f.read(8 * 1024 * 1024)
            if not b:
                break
            if magic is None:
                magic = b[:4]
            h256.update(b)
            hmd5.update(b)
    measured = {"name": ctx.pkg.name, "bytes": ctx.pkg.stat().st_size, "sha256": h256.hexdigest(), "md5": hmd5.hexdigest(), "magic_hex": magic.hex()}
    ok = (measured["sha256"] == EXPECTED_PKG["sha256"] and measured["bytes"] == EXPECTED_PKG["bytes"]
          and measured["md5"] == EXPECTED_PKG["md5"] and measured["magic_hex"] == EXPECTED_PKG["magic"])
    ctx.jwrite("pkg_identity_agent56.json", {
        "schema": "dgps4.p93.agent56.pkg-identity/1",
        "source": "local copy of canonical release_stage_single PKG (hash streamed locally)",
        "expected": EXPECTED_PKG, "measured": measured, "matches_expected": ok,
    })
    ctx.results["pkg_identity"] = {"ok": ok}
    return ok


def _materialize_release_dir(ctx: Ctx, dest: Path, with_pkg: bool = True, extra_assets: bool = False) -> Path:
    dest.mkdir(parents=True, exist_ok=False)
    for f in RELEASE_META_FILES:
        shutil.copyfile(ctx.assets / f, dest / f)
    if with_pkg and ctx.pkg:
        try:
            os.link(ctx.pkg, dest / PKG_NAME)
        except OSError:
            shutil.copyfile(ctx.pkg, dest / PKG_NAME)
    if extra_assets:
        for f in ["final_delivery.json", "live_release_verification_v21.json", "verify_p30_release_v21_artifact.json"]:
            shutil.copyfile(ctx.assets / f, dest / f)
    return dest


def _run_verifier(ctx: Ctx, release_dir: Path, ref_dir: Path, out_json: Path, cli: list[str]) -> tuple[int, dict]:
    cmd = [sys.executable, str(ctx.verifier), "--release-dir", str(release_dir), "--reference-dir", str(ref_dir),
           "--json-out", str(out_json), "--verbose"] + cli
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    try:
        j = json.loads(out_json.read_text(encoding="utf-8"))
    except Exception as e:  # pragma: no cover
        j = {"verdict": "ERROR", "ok": False, "error": str(e), "counts": {"total": 0, "passed": 0, "failed": 0}, "checks": []}
    return p.returncode, j


def section_verifier(ctx: Ctx) -> bool | None:
    if not ctx.pkg or not ctx.pkg.is_file():
        ctx.results["verifier_reproduction"] = {"ok": None, "skipped": "no local canonical PKG supplied"}
        return None
    rdir = ctx.work / "release_dir_agent56"
    if rdir.exists():
        shutil.rmtree(rdir)
    _materialize_release_dir(ctx, rdir)
    fresh_json = ctx.work / "fresh_verify_agent56.json"
    rc, fresh = _run_verifier(ctx, rdir, ctx.refdir, fresh_json, VERIFIER_CLI)
    owner_blob = ctx.blob(TAG, "reports/evidence/p93/verify_p30_release_v21_artifact.json")
    owner = json.loads(owner_blob.decode("utf-8"))
    fm = {c["name"]: bool(c["ok"]) for c in fresh.get("checks", [])}
    om = {c["name"]: bool(c["ok"]) for c in owner.get("checks", [])}
    ok = (rc == 0 and fresh.get("verdict") == "PASS" and fresh["counts"]["failed"] == 0
          and set(fm) == set(om) and fm == om)
    ctx.jwrite("verifier_reproduction_agent56.json", {
        "schema": "dgps4.p93.agent56.verifier-reproduction/1",
        "verifier": {"path_in_tag": "tools/ps4/release_gate/verify_p30_release.py", "sha256": sha(ctx.verifier.read_bytes()),
                     "bytes": ctx.verifier.stat().st_size, "source_tag": TAG},
        "release_dir_built_from": "5 GitHub release metadata assets (build-info.txt, package-report.json, release-manifest.json, reproduce.sh, SHA256SUMS.txt) + canonical PKG hardlink = verifier exact-contents layout",
        "reference_dir": f"git archive {TAG[:8]} analysis/bundle_v2 extracted locally (5 files)",
        "expected_pkg": EXPECTED_PKG,
        "fresh_run": {"rc": rc, "verdict": fresh.get("verdict"), "ok": fresh.get("ok"),
                      "release_layout": fresh.get("release_layout"), "counts": fresh.get("counts"),
                      "errors": fresh.get("errors"), "warnings": fresh.get("warnings")},
        "owner_committed_artifact": {"verdict": owner.get("verdict"), "ok": owner.get("ok"),
                                     "release_layout": owner.get("release_layout"), "counts": owner.get("counts"),
                                     "release_dir": owner.get("release_dir"), "generated_utc": owner.get("generated_utc"),
                                     "tag_blob_sha256": sha(owner_blob)},
        "comparison": {"same_check_names": set(fm) == set(om), "same_pass_status_all_checks": fm == om,
                       "fresh_failed": [k for k, v in fm.items() if not v],
                       "owner_failed": [k for k, v in om.items() if not v]},
        "scope_note": "verify_p30_release.py verifies release metadata, file hashes, build-info/reproduce parsing, bundle reference metadata and the PKG byte hash/magic. It does not extract or inspect PKG payload contents.",
    })
    ctx.results["verifier_reproduction"] = {"ok": ok, "rc": rc, "fresh": fresh.get("counts"), "verdict": fresh.get("verdict")}
    return ok


def _edit(path: Path, old: str, new: str) -> None:
    t = path.read_text(encoding="utf-8")
    if old not in t:
        raise ValueError(f"mutation anchor not found in {path.name}: {old[:40]!r}")
    path.write_text(t.replace(old, new, 1), encoding="utf-8", newline="")


def section_negctl(ctx: Ctx) -> bool | None:
    if not ctx.pkg or not ctx.pkg.is_file():
        ctx.results["negative_controls"] = {"ok": None, "skipped": "no local canonical PKG supplied"}
        return None
    base = ctx.work / "negctl"
    if base.exists():
        shutil.rmtree(base)
    base.mkdir(parents=True)
    refcopy = base / "ref_tamper"
    shutil.copytree(ctx.refdir, refcopy)
    rp = refcopy / "reference.json"
    rp.write_bytes(rp.read_bytes().replace(b"bundle-uniform720-v2", b"bundle-uniform720-vX", 1))
    cases: dict[str, tuple[Path, bool, bool]] = {}
    d = _materialize_release_dir(ctx, base / "positive", extra_assets=False); cases["positive"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m1_manifest_split_schema", extra_assets=False)
    _edit(d / "release-manifest.json", '"schema": "dg.ps4-release-single/1"', '"schema": "dg.ps4-release-split/1"'); cases["m1_manifest_split_schema"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m2_manifest_with_split_parts", extra_assets=False)
    _edit(d / "release-manifest.json", '"schema": "dg.ps4-release-single/1"', '"schema": "dg.ps4-release-single/1",\n  "split": {"part_count": 2, "parts_detail": [{"name": "x.part-aa"}]}'); cases["m2_manifest_with_split_parts"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m3_extra_file", extra_assets=False); (d / "extra.txt").write_text("x"); cases["m3_extra_file"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m4_extra_part_file", extra_assets=False); (d / (PKG_NAME + ".part-aa")).write_bytes(b"x"); cases["m4_extra_part_file"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m5_manifest_pkg_sha_tamper", extra_assets=False)
    _edit(d / "release-manifest.json", EXPECTED_PKG["sha256"], "0" * 64); cases["m5_manifest_pkg_sha_tamper"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m6_sums_tamper", extra_assets=False)
    _edit(d / "SHA256SUMS.txt", "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51  package-report.json", "0" * 64 + "  package-report.json"); cases["m6_sums_tamper"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m7_build_info_split", extra_assets=False)
    _edit(d / "build-info.txt", "split_release=0", "split_release=1"); cases["m7_build_info_split"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m8_reproduce_split", extra_assets=False)
    _edit(d / "reproduce.sh", "PS4_SPLIT_RELEASE='0'", "PS4_SPLIT_RELEASE='1'"); cases["m8_reproduce_split"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m9_missing_reproduce", extra_assets=False); (d / "reproduce.sh").unlink(); cases["m9_missing_reproduce"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m10_literal_github_8_assets", extra_assets=True); cases["m10_literal_github_8_assets"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m11_manifest_missing_build_info_record", extra_assets=False)
    m = json.loads((d / "release-manifest.json").read_text(encoding="utf-8"))
    m["files"] = [f for f in m["files"] if f["name"] != "build-info.txt"]
    (d / "release-manifest.json").write_text(json.dumps(m, indent=2, sort_keys=True), encoding="utf-8"); cases["m11_manifest_missing_build_info_record"] = (d, False, False)
    d = _materialize_release_dir(ctx, base / "m12_wrong_cli_expected_sha", extra_assets=False); cases["m12_wrong_cli_expected_sha"] = (d, True, False)
    d = _materialize_release_dir(ctx, base / "m13_reference_tamper", extra_assets=False); cases["m13_reference_tamper"] = (d, False, True)
    d = base / "m14_truncated_pkg"; d.mkdir()
    for f in RELEASE_META_FILES:
        shutil.copyfile(ctx.assets / f, d / f)
    (d / PKG_NAME).write_bytes(bytes.fromhex("7f434e54")); cases["m14_truncated_pkg"] = (d, False, False)

    results: dict[str, dict] = {}
    for name, (d, alter_cli, use_tamper_ref) in cases.items():
        outjson = base / f"{name}.json"
        cli = list(VERIFIER_CLI)
        if alter_cli:
            cli = ["0" * 64 if c == EXPECTED_PKG["sha256"] else c for c in cli]
        rc, j = _run_verifier(ctx, d, refcopy if use_tamper_ref else ctx.refdir, outjson, cli)
        failed = [c["name"] for c in j.get("checks", []) if not c["ok"]]
        got = {"rc": rc, "verdict": j.get("verdict"), "counts": j.get("counts"), "failed_checks": failed[:12], "failed_n": len(failed)}
        got["mutation"] = NEG_DESC.get(name, "")
        if name == "positive":
            got["expected"] = "PASS"
        elif name == "m10_literal_github_8_assets":
            got["expected"] = "FAIL (shows verifier exact-contents rejects the literal published 8-asset release set)"
        else:
            got["expected"] = "FAIL"
        results[name] = got
        print(f"[negctl] {name}: rc={rc} verdict={got['verdict']} counts={got['counts']} failed={failed[:4]}")
    pos_ok = results["positive"]["rc"] == 0 and results["positive"]["verdict"] == "PASS"
    rejects = all(v["rc"] != 0 and v["verdict"] == "FAIL" and v["failed_n"] > 0 for k, v in results.items() if k != "positive")
    ok = pos_ok and rejects
    ctx.jwrite("verifier_negative_controls_agent56.json", {
        "schema": "dgps4.p93.agent56.verifier-negctl/1",
        "verifier_sha256": sha(ctx.verifier.read_bytes()),
        "controls_expected_all_reject_except_positive": True,
        "all_controls_as_expected": ok,
        "controls": results,
    })
    ctx.results["negative_controls"] = {"ok": ok, "positive_rc": results["positive"]["rc"],
                                         "mutations_rejected": sum(1 for k, v in results.items() if k != "positive" and v["rc"] != 0),
                                         "mutations_total": len(results) - 1}
    return ok


def section_provenance(ctx: Ctx) -> bool:
    report = json.loads((ctx.assets / "package-report.json").read_text(encoding="utf-8"))
    ex = report["staging"]["extras"]
    build_info = (ctx.assets / "build-info.txt").read_text(encoding="utf-8")

    def tree(ref: str) -> dict[str, str]:
        d = {}
        for line in ctx.git("ls-tree", "-r", ref).splitlines():
            meta, path = line.split("\t", 1)
            d[path] = meta.split()[2]
        return d

    def hashes(oids):
        oids = sorted(set(oids))
        o = subprocess.run(["git", "-C", str(ctx.repo), "cat-file", "--batch"], input=("\n".join(oids) + "\n").encode(), capture_output=True).stdout
        pos, bh = 0, {}
        for oid in oids:
            nl = o.index(b"\n", pos)
            size = int(o[pos:nl].decode().split()[2])
            pos = nl + 1
            bh[oid] = sha(o[pos:pos + size])
            pos += size + 1
        return bh

    def extra_stats(ref: str) -> dict:
        t = tree(ref)
        ex_paths = {e["path"] for e in ex}
        blobs = {p: t[p] for p in t if p in ex_paths}
        bh = hashes(blobs.values())
        pres = [e for e in ex if e["path"] in blobs]
        eq = [e for e in pres if bh[blobs[e["path"]]] == e["sha256"]]
        dif = [{"path": e["path"], "shipped_sha256": e["sha256"], "ref_sha256": bh[blobs[e["path"]]]}
               for e in pres if bh[blobs[e["path"]]] != e["sha256"]]
        return {"extras_total": len(ex), "present_in_ref": len(pres), "sha256_equal": len(eq),
                "sha256_diff": len(dif), "missing_from_ref": len(ex) - len(pres), "diff": dif}

    tag_tree = tree(TAG)
    build_tree = tree(BUILD)
    missing = [e for e in ex if e["path"] not in tag_tree]
    cats: dict[str, int] = {}
    for e in missing:
        p = e["path"]
        if p.startswith("movies/movie_"):
            c = "movies/movie_XX.mp4 (bundle-uniform720-v2 loose videos; published as GitHub release assets, not in git)"
        elif p.startswith("analysis/fonts/atlas/"):
            c = "analysis/fonts/atlas/font_atlas_*.r8 (47 font atlas pages)"
        elif p.startswith("assets/shaders/"):
            c = "assets/shaders/*.sb (7 compiled shader binaries; not tracked in any git ref)"
        elif "prepared_movies_manifest" in p:
            c = "uniform720 prepared_movies_manifest copies (assets/, movies/)"
        else:
            c = "other: " + p
        cats[c] = cats.get(c, 0) + 1
    missing_other = sorted(e["path"] for e in missing
                           if not e["path"].startswith(("movies/movie_", "analysis/fonts/atlas/", "assets/shaders/"))
                           and "prepared_movies_manifest" not in e["path"])

    rs = ctx.blob(TAG, "reports/evidence/p93/release_metadata/reproduce.sh").decode("utf-8", "replace")
    epairs = re.findall(r"# extra_file_at_build='([^']+)' -> '([^']+)'", rs)
    drives = sorted(set(re.findall(r"[A-Za-z]:/[^\s'\"]+", rs)))
    dest_tag = {d for _, d in epairs if d in tag_tree}
    dest_missing = [d for _, d in epairs if d not in tag_tree]

    def ancestor(a: str, b: str) -> bool:
        return ctx.git_rc("merge-base", "--is-ancestor", a, b) == 0

    diffstat = ctx.git("diff", "--shortstat", BUILD, TAG).strip()
    srcstat = ctx.git("diff", "--shortstat", BUILD, TAG, "--", "src", "scripts", "cmake", "CMakeLists.txt").strip()
    branches = [l.strip() for l in ctx.git("branch", "-r", "--contains", BUILD).splitlines() if l.strip()]
    glsl_tag = sorted(p for p in tag_tree if p.startswith("src/render/ps4/shaders/") and p.endswith(".glsl"))
    glsl_build = sorted(p for p in build_tree if p.startswith("src/render/ps4/shaders/") and p.endswith(".glsl"))
    shipped_shaders = sorted(e["path"] for e in ex if e["path"].startswith("assets/shaders/"))
    merge_base = ctx.git("merge-base", TAG, BUILD).strip()

    # build-info metadata consistency
    bi = {}
    for line in build_info.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            bi[k.strip()] = v.strip()
    report_sha = sha((ctx.assets / "package-report.json").read_bytes())
    manifest_sha = sha((ctx.assets / "prepared_movies_manifest.json").read_bytes()) if (ctx.assets / "prepared_movies_manifest.json").exists() else None
    pkg_sha = EXPECTED_PKG["sha256"]
    extra_paths = {e["path"] for e in ex}
    shader_set = {e["path"] for e in ex if e["path"].startswith("assets/shaders/")}
    tsv_dests = {d for _, d in epairs}
    tsv_not_in_extras = sorted(tsv_dests - extra_paths)
    extras_not_tsv_shader = sorted(extra_paths - tsv_dests - shader_set)

    man_tag = ctx.blob(TAG, "analysis/video/prepared_movies_manifest.json")
    man_main = ctx.blob("origin/main", "analysis/video/prepared_movies_manifest.json")
    man_prov = {
        "in_release_tag_tree": False,
        "stale_tag_path": "analysis/video/prepared_movies_manifest.json",
        "stale_tag_sha256": sha(man_tag), "stale_tag_bytes": len(man_tag),
        "stale_main_sha256": sha(man_main), "stale_main_bytes": len(man_main),
        "blob_location_found": MANIFEST_BLOB.split(":")[0] + ":" + MANIFEST_BLOB.split(":", 1)[1],
        "blob_sha256": sha(ctx.blob(MANIFEST_BLOB.split(":")[0], MANIFEST_BLOB.split(":", 1)[1])),
        "blob_bytes": len(ctx.blob(MANIFEST_BLOB.split(":")[0], MANIFEST_BLOB.split(":", 1)[1])),
        "sha256_matches_shipped": sha(ctx.blob(MANIFEST_BLOB.split(":")[0], MANIFEST_BLOB.split(":", 1)[1])) == MANIFEST_SHA,
    }
    owner_tip = ctx.git("rev-parse", "origin/agent-51/p93").strip()
    owner_tip_stat = ctx.git("show", "--stat", "--format=%s", owner_tip).strip()
    main_head = ctx.git("rev-parse", "origin/main").strip()

    prov = {
        "schema": "dgps4.p93.agent56.reproducibility-provenance/1",
        "release_tag": {"name": TAG_NAME, "commit": TAG, "tree": ctx.git("rev-parse", TAG + "^{tree}").strip(),
                        "is_ancestor_of_origin_main": ancestor(TAG, "origin/main")},
        "origin_main_head": main_head,
        "declared_build_commit": {"commit": BUILD, "subject": ctx.git("log", "-1", "--format=%s", BUILD).strip(),
                                   "is_ancestor_of_origin_main": ancestor(BUILD, "origin/main"),
                                   "remote_branches_containing": branches},
        "tag_vs_build_commit": {
            "merge_base": merge_base,
            "is_same_commit": TAG == BUILD,
            "is_build_commit_ancestor_of_tag": ancestor(BUILD, TAG),
            "is_tag_ancestor_of_build_commit": ancestor(TAG, BUILD),
            "diff_shortstat_build_to_tag": diffstat,
            "diff_shortstat_src_scripts_cmake": srcstat,
            "examples": {
                "tag_lacks_glsl_sources_present_in_build": [g for g in glsl_build if g not in glsl_tag],
                "tag_glsl_count": len(glsl_tag), "build_glsl_count": len(glsl_build),
                "shipped_shader_sb_names": shipped_shaders,
                "release_tag_ps4_app_cmake_has_runtime_engine": "runtime_engine.cpp" in ctx.blob(TAG, "src/ps4_app/CMakeLists.txt").decode("utf-8", "replace"),
                "build_commit_ps4_app_cmake_has_runtime_engine": "runtime_engine.cpp" in ctx.blob(BUILD, "src/ps4_app/CMakeLists.txt").decode("utf-8", "replace"),
                "tag_has_src_boot_harness": "src/boot_harness/harness_main.cpp" in tag_tree,
                "build_has_src_boot_harness": "src/boot_harness/harness_main.cpp" in build_tree,
            },
        },
        "staged_extras_vs_git": {
            "release_tag_tree": extra_stats(TAG), "build_commit": extra_stats(BUILD), "origin_main": extra_stats("origin/main"),
            "missing_from_tag_categories": cats, "missing_from_tag_other_files": missing_other,
        },
        "uniform720_manifest": man_prov,
        "reproduce_script": {
            "sha256": sha(rs.encode("utf-8")), "bytes": len(rs.encode("utf-8")),
            "extra_file_at_build_entries": len(epairs),
            "extra_dest_in_tag_tree": len(dest_tag), "extra_dest_missing_in_tag_tree": len(dest_missing),
            "sample_missing_dests": dest_missing[:12],
            "distinct_drive_paths": len(drives),
            "external_defaults": {
                "DG_REPO_ROOT_default": "C:/dgps4-a30/work/p93_a44_final_p95p87/tree",
                "OO_PS4_TOOLCHAIN_default": "C:/dgps4-a30/work/p93/openorbis/OpenOrbis/PS4Toolchain",
                "PYTHON_default": "C:/hostedtoolcache/windows/Python/3.12.10/x64/python",
                "PS4_SHADER_DIR_default": "C:/dgps4-a30/work/p93_a48/shaders",
                "PS4_PREPARED_MOVIES_MANIFEST_default": "C:/dgps4-a30/work/p93/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json",
                "PS4_REFERENCE_DIR_default": "C:/dgps4-a30/work/p93_a44_final_p95p87/tree/analysis/bundle_v2",
                "PS4_BUNDLE_DIR": "required env (no default)",
            },
        },
        "metadata_consistency": {
            "build_info_pkg_report_sha256_field": bi.get("pkg_report_sha256"),
            "actual_package_report_sha256": report_sha,
            "pkg_report_sha256_equals_pkg_sha": bi.get("pkg_report_sha256") == pkg_sha,
            "pkg_report_sha256_equals_report_sha": bi.get("pkg_report_sha256") == report_sha,
            "build_info_extra_file_count": bi.get("extra_file_count"),
            "build_info_extra_file_list_count": bi.get("extra_file_list_count"),
            "staging_extras_total": len(ex),
            "tsv_entries": len(epairs),
            "tsv_entries_not_in_extras": tsv_not_in_extras,
            "extras_not_in_tsv_nor_shaders": extras_not_tsv_shader,
            "short_sha256_in_sums_comment": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755" in (ctx.assets / "SHA256SUMS.txt").read_text(encoding="utf-8"),
        },
        "owner_branch_tip": {"branch": "origin/agent-51/p93", "commit": owner_tip, "note": owner_tip_stat},
        "findings": [
            "release tag 35e15dee is not the declared build source commit 5ad3c14a and neither contains the other; merge-base is " + merge_base[:12],
            "tag tree lacks src/boot_harness, the 2 dg_scene3d GLSL sources, runtime_engine.cpp wiring and 145 of the 321 packaged extras (incl all 85 shipped movies, 47 atlas pages, 7 shaders)",
            "in-tree prepared_movies_manifest.json is stale 1df0c144 in tag, build commit and origin/main; the packaged uniform720 manifest 370f53cf only exists on " + MANIFEST_BLOB.split(":")[0],
            "reproduce.sh embeds 313 extra_file_at_build source paths on C:/dgps4-a30 and external a30 defaults; 137 of 313 extra destinations do not exist in the tag tree",
            "build-info.txt pkg_report_sha256 field holds the PKG sha256, not package-report.json sha256",
        ],
    }
    ctx.jwrite("reproducibility_provenance_agent56.json", prov)
    ok = (prov["tag_vs_build_commit"]["is_build_commit_ancestor_of_tag"] is False
          and extra_stats(BUILD)["sha256_diff"] == 1 and extra_stats(TAG)["sha256_diff"] == 1
          and man_prov["stale_tag_sha256"].startswith("1df0c144") and man_prov["blob_sha256"] == MANIFEST_SHA)
    ctx.results["provenance"] = {"ok": ok, "tag_vs_build_merge_base": merge_base[:12],
                                 "extras_present_in_tag": extra_stats(TAG)["present_in_ref"],
                                 "extras_missing_in_tag": extra_stats(TAG)["missing_from_ref"],
                                 "extras_present_in_build": extra_stats(BUILD)["present_in_ref"],
                                 "extras_missing_in_build": extra_stats(BUILD)["missing_from_ref"],
                                 "manifest_in_tag": "1df0c144", "manifest_shipped": MANIFEST_SHA[:8]}
    return ok


def section_live_chain(ctx: Ctx) -> bool:
    live = json.loads((ctx.assets / "live_release_verification_v21.json").read_text(encoding="utf-8"))
    fd = json.loads((ctx.assets / "final_delivery.json").read_text(encoding="utf-8"))
    raw = ctx.blob(TAG, live["raw_evidence_path"])
    sums = ctx.blob(TAG, "reports/evidence/p93/release_metadata/SHA256SUMS.txt").decode("utf-8")
    measured = None
    if ctx.pkg and ctx.pkg.is_file():
        measured = json.loads((ctx.out / "pkg_identity_agent56.json").read_text(encoding="utf-8"))["measured"]
    matches = None
    if measured:
        matches = {"sha256": fd["sha256"] == measured["sha256"], "bytes": fd["bytes"] == measured["bytes"],
                   "md5": fd["md5"] == measured["md5"], "magic": fd["magic"] == measured["magic_hex"]}
    checks = live.get("checks", [])
    all_checks_ok = all(c.get("ok", True) for c in checks)
    ok = (live.get("ok") is True and live.get("verdict") == "PASS" and all_checks_ok
          and live.get("checks_failed") == 0 and len(checks) == (live.get("checks_total") or len(checks))
          and sha(raw) == live.get("raw_evidence_sha256")
          and (matches is None or all(matches.values())))
    obj = {
        "schema": "dgps4.p93.agent56.live-evidence-chain/1",
        "live": {"verdict": live.get("verdict"), "ok": live.get("ok"), "mode": live.get("mode"),
                 "checks_total": live.get("checks_total"), "checks_passed": live.get("checks_passed"),
                 "checks_failed": live.get("checks_failed"), "all_checks_ok": all_checks_ok,
                 "observed": live.get("observed"), "raw_evidence_path": live.get("raw_evidence_path"),
                 "raw_evidence_sha256_field": live.get("raw_evidence_sha256")},
        "raw_evidence_in_tag": {"path": live.get("raw_evidence_path"), "bytes": len(raw), "sha256": sha(raw),
                                "matches_live_field": sha(raw) == live.get("raw_evidence_sha256")},
        "final_delivery": {k: fd.get(k) for k in ["filename", "bytes", "sha256", "md5", "magic", "downloadPage",
                                                   "release_tag", "source_commit", "embedded_elf_sha256", "embedded_elf_bytes",
                                                   "embedded_eboot_sha256", "embedded_oelf_sha256", "prepared_movies_manifest_sha256",
                                                   "shader_manifest_sha256", "package_report_sha256", "bundle_reference_label",
                                                   "bundle_manifest_sha256", "bundle_reference_file_sha256", "openorbis_sha256",
                                                   "extra_asset_file_count", "single_file", "split_release"]},
        "measured_pkg": measured,
        "final_delivery_matches_measured": matches,
        "release_metadata_SHA256SUMS": {"text": sums, "entries": [l for l in sums.splitlines() if l and not l.startswith("#")]},
        "crlf_note": "final_delivery.json / live_release_verification_v21.json / verify_p30_release_v21_artifact.json published GitHub assets are CRLF copies; tag blobs are LF; JSON content is identical modulo CRLF.",
    }
    ctx.jwrite("live_evidence_chain_agent56.json", obj)
    ctx.results["live_chain"] = {"ok": ok, "live_checks": live.get("checks_total"), "raw_matches": sha(raw) == live.get("raw_evidence_sha256")}
    return ok


def section_original_game(ctx: Ctx) -> bool:
    orig = ctx.original
    exe = orig / "PUKEY_GODDESS_SHOT_TRICK" / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    pak = orig / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    manifest = json.loads((ctx.work / "manifest_370f53cf.json").read_text(encoding="utf-8"))
    inventory = json.loads((ctx.work / "video_inventory_a706f8b9.json").read_text(encoding="utf-8"))
    report = json.loads((ctx.assets / "package-report.json").read_text(encoding="utf-8"))
    ex = report["staging"]["extras"]
    by_path = {e["path"]: e for e in ex}

    def sha_file(p: Path) -> str:
        h = hashlib.sha256()
        with p.open("rb") as f:
            for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
                h.update(b)
        return h.hexdigest()

    exe_sha = sha_file(exe)
    pak_sha = sha_file(pak)
    inv_pak = inventory["source"]["pak"]
    vmovies = {m["pak_path_relative_to_mount"]: m for m in inventory["movies"]}
    mfilms = manifest["videos"]
    mf_by_src = {v["source_relpath"]: v for v in mfilms}
    ok_payload = 0
    mism = []
    total = 0
    with pak.open("rb") as f:
        for src, v in sorted(vmovies.items(), key=lambda kv: kv[1]["name"]):
            mv = mf_by_src.get(src)
            if mv is None:
                mism.append({"src": src, "why": "not_in_manifest"})
                continue
            f.seek(v["data_offset"])
            h = hashlib.sha256()
            left = v["data_size"]
            while left > 0:
                b = f.read(min(4 * 1024 * 1024, left))
                if not b:
                    break
                h.update(b)
                left -= len(b)
            got = h.hexdigest()
            total += v["data_size"]
            if left == 0 and got == v["sha256"] == mv["input"]["sha256"] and v["data_size"] == mv["input"]["bytes"]:
                ok_payload += 1
            else:
                mism.append({"src": src, "got": got[:16], "inv": v["sha256"][:16], "man": mv["input"]["sha256"][:16]})
    rep_movies = {p: e for p, e in by_path.items() if p.startswith("movies/movie_")}
    out_ok = 0
    out_mis = []
    for i, mv in enumerate(mfilms):
        p = f"movies/movie_{i:02d}.mp4"
        e = rep_movies.get(p)
        if e and e["sha256"] == mv["output"]["sha256"] and e["bytes"] == mv["output"]["bytes"] and mv["index"] == i:
            out_ok += 1
        else:
            out_mis.append(p)
    lines = [f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n" for v in mfilms]
    pack_digest = sha("".join(lines).encode("ascii"))
    pins = {}
    for p, h in BOOT_PINS.items():
        e = by_path.get(p)
        pins[p] = {"expected_sha256": h, "in_pkg_extras": e is not None,
                   "sha256_matches": bool(e and e["sha256"] == h), "bytes": e and e["bytes"]}
    man_bytes = (ctx.work / "manifest_370f53cf.json").read_bytes()
    man_copies = {}
    for p in ["assets/prepared_movies_manifest.json", "analysis/video/prepared_movies_manifest.json", "movies/prepared_movies_manifest.json"]:
        e = by_path.get(p)
        man_copies[p] = {"sha256_matches": bool(e and e["sha256"] == sha(man_bytes)), "bytes": e and e["bytes"]}
    bp = json.loads((ctx.work / "blueprint_probe.json").read_text(encoding="utf-8"))
    tj = json.loads((ctx.work / "title.json").read_text(encoding="utf-8"))
    title_assets = sorted(a.get("name") or a.get("path") or str(a) for a in tj.get("assets", []))
    shaders = {p: by_path[p]["sha256"] for p in sorted(by_path) if p.startswith("assets/shaders/")}
    ok = (exe_sha.startswith("9c657b78") and pak_sha.startswith("5ce71aed")
          and inv_pak["sha256"] == pak_sha and inv_pak["size_bytes"] == pak.stat().st_size
          and ok_payload == 85 and total == 484012981 and not mism
          and out_ok == 85 and not out_mis and sum(v["output"]["bytes"] for v in mfilms) == 118386369
          and pack_digest == manifest["summary"]["pack_digest_sha256"] == "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
          and all(p["sha256_matches"] for p in pins.values()) and all(c["sha256_matches"] for c in man_copies.values())
          and len(shaders) == 7 and bp.get("packages_ok") == 4201 and "CS_Title_NewGame" in title_assets)
    ctx.jwrite("original_game_comparison_agent56.json", {
        "schema": "dgps4.p93.agent56.original-game-comparison/1",
        "original_exe": {"path": str(exe), "bytes": exe.stat().st_size, "sha256": exe_sha, "matches_original_pin_9c657b78": exe_sha.startswith("9c657b78")},
        "original_pak": {"path": str(pak), "bytes": pak.stat().st_size, "sha256": pak_sha, "matches_original_pin_5ce71aed": pak_sha.startswith("5ce71aed")},
        "video_inventory": {"sha256": sha((ctx.work / "video_inventory_a706f8b9.json").read_bytes()),
                            "source_pak_sha256_matches_original": inv_pak["sha256"] == pak_sha,
                            "source_pak_size_matches_original": inv_pak["size_bytes"] == pak.stat().st_size,
                            "movies": len(inventory["movies"])},
        "original_pak_movie_payloads": {"verified": ok_payload, "total": len(vmovies), "bytes": total,
                                        "matches_inventory_and_uniform720_manifest_inputs": ok_payload == 85 and not mism,
                                        "mismatches": mism[:5]},
        "uniform720_manifest": {"sha256": sha(man_bytes), "videos": len(mfilms),
                                "input_bytes": sum(v["input"]["bytes"] for v in mfilms),
                                "output_bytes": sum(v["output"]["bytes"] for v in mfilms),
                                "uniform_1280x720_outputs": sum(1 for v in mfilms if v["output"]["width"] == 1280 and v["output"]["height"] == 720),
                                "pack_digest_recomputed": pack_digest,
                                "pack_digest_matches_summary": pack_digest == manifest["summary"]["pack_digest_sha256"],
                                "pack_digest_expected": "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
                                "outputs_matching_pkg_report_extras": out_ok, "output_mismatches": out_mis[:5],
                                "payload_committed": manifest["output"].get("payload_committed")},
        "boot_pins_vs_pkg_extras": pins,
        "manifest_copies_vs_pkg_extras": man_copies,
        "original_blueprint_probe": {"packages_scanned": bp.get("packages_scanned"), "packages_ok": bp.get("packages_ok"),
                                     "packages_failed": bp.get("packages_failed"), "blueprint_classes": bp.get("blueprint_classes"),
                                     "widget_classes": bp.get("widget_classes"), "non_widget_classes": bp.get("non_widget_classes")},
        "original_title_event_script": {"assetCount": tj.get("assetCount"), "assets": title_assets},
        "shader_binaries_in_pkg_extras": {"count": len(shaders), "sha256": shaders},
        "ok": ok,
    })
    ctx.results["original_game"] = {"ok": ok, "movies_verified": ok_payload, "movies_total": len(vmovies),
                                    "output_bytes": sum(v["output"]["bytes"] for v in mfilms),
                                    "pack_digest_ok": pack_digest == "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"}
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[4]))
    ap.add_argument("--work-dir", default=r"C:\dgps4-a56\work\p93_agent56")
    ap.add_argument("--out-dir", default=None, help="evidence output dir (default <repo>/reports/evidence/p93/agent56)")
    ap.add_argument("--assets-dir", default=None, help="dir with fresh downloaded GitHub release assets (default <work>/fresh_assets)")
    ap.add_argument("--release-json", default=None, help="GitHub API release JSON capture (default <work>/release_live_0150.json)")
    ap.add_argument("--pkg", default=None, help="local canonical PKG copy (default <work>/pkg/<PKG_NAME> if present)")
    ap.add_argument("--original-root", default=r"C:\dgps4-cache\original")
    ap.add_argument("--skip-original", action="store_true")
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    work = Path(args.work_dir)
    out = Path(args.out_dir) if args.out_dir else repo / "reports" / "evidence" / "p93" / "agent56"
    assets = Path(args.assets_dir) if args.assets_dir else work / "fresh_assets"
    reljson = Path(args.release_json) if args.release_json else work / "release_live_0150.json"
    pkg = Path(args.pkg) if args.pkg else (work / "pkg" / PKG_NAME)
    if not pkg.is_file():
        pkg = None
    ctx = Ctx(repo, work, out, assets, reljson, pkg, Path(args.original_root))
    prepare_inputs(ctx)
    section_release_alignment(ctx)
    section_pkg_identity(ctx)
    section_verifier(ctx)
    section_negctl(ctx)
    section_provenance(ctx)
    section_live_chain(ctx)
    if not args.skip_original and (ctx.original / "PUKEY_GODDESS_SHOT_TRICK").is_dir():
        section_original_game(ctx)
    else:
        ctx.results["original_game"] = {"ok": None, "skipped": "original cache absent or --skip-original"}
    hard_fail = [k for k, v in ctx.results.items() if isinstance(v, dict) and v.get("ok") is False]
    skipped = [k for k, v in ctx.results.items() if isinstance(v, dict) and v.get("ok") is None]
    ctx.jwrite("audit_summary_agent56.json", {
        "schema": "dgps4.p93.agent56.audit-summary/1",
        "tool": "tools/ps4/p93/agent56/audit_p93_agent56.py",
        "tag": TAG_NAME, "tag_commit": TAG, "declared_build_commit": BUILD,
        "expected_pkg": EXPECTED_PKG,
        "sections": ctx.results,
        "hard_fail_sections": hard_fail,
        "skipped_sections": skipped,
        "verdict": "PASS" if not hard_fail and not skipped else ("PASS_WITH_SKIP" if not hard_fail else "FAIL"),
    })
    print(f"[agent56] sections: {json.dumps(ctx.results)}")
    return 0 if not hard_fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
