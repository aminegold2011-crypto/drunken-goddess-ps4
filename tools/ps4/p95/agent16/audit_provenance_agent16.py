#!/usr/bin/env python3
"""p95 helper agent-16: fail-closed release provenance audit (git-level).

Cross-checks the published GitHub release ``ps4-fake-pkg-v2.1`` metadata
against the git object graph: tag target vs declared ``source_commit``
ancestry, tree/file coverage, tracked movie manifest blob, release asset vs
tag blob identity (raw + JSON-semantic) and build-info key quirks.

Usage:
  python tools/ps4/p95/agent16/audit_provenance_agent16.py \
      --repo <repo> --release-dir <downloaded assets> --out <json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

PIN = {
    "tag": "ps4-fake-pkg-v2.1",
    "tag_target": "35e15deebadc136b9ad76ed51be3d407c6d2afa2",
    "source_commit": "5ad3c14af19980e608cbaf7f840f82773c52d967",
    "merge_base": "a8fc9f2a99a2a44a6eb0f12235395ec40e551abf",
    "tag_file_count": 1588,
    "source_file_count": 2821,
    "stale_manifest_sha256": "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab",
    "stale_manifest_bytes": 165744,
    "stale_manifest_git_blob": "99087cb22172597373e300e9ca11b9c0bb2d3f65",
    "embedded_manifest_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "pkg_sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    "report_sha256": "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51",
    "reproduce_sha256": "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c",
    "build_info_sha256": "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc",
    "manifest_file_sha256": "732400311ee014b32faa07e1c0f5b8e9f8665f1b0a27bd663e92b7624fd87cdf",
    "sums_sha256": "ff70bcb4a9e05008a731c495dda0beeb688d80c46061f2c70627a821096d96b3",
}

# release asset name -> (tag tree path, expected semantic class)
ASSETS = {
    "final_delivery.json": "reports/evidence/p93/final_delivery.json",
    "live_release_verification_v21.json": "reports/evidence/p93/live_release_verification_v21.json",
    "verify_p30_release_v21_artifact.json": "reports/evidence/p93/verify_p30_release_v21_artifact.json",
    "package-report.json": "reports/evidence/p93/release_metadata/package-report.json",
    "release-manifest.json": "reports/evidence/p93/release_metadata/release-manifest.json",
    "build-info.txt": "reports/evidence/p93/release_metadata/build-info.txt",
    "reproduce.sh": "reports/evidence/p93/release_metadata/reproduce.sh",
    "SHA256SUMS.txt": "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
}


def run(repo: Path, *args: str) -> tuple[int, bytes]:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    return p.returncode, p.stdout


def blob(repo: Path, spec: str) -> bytes | None:
    rc, out = run(repo, "cat-file", "blob", spec)
    return out if rc == 0 else None


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--release-dir", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    repo = Path(a.repo)
    rel = Path(a.release_dir)
    checks: list[dict] = []
    gaps: list[dict] = []

    def ck(name: str, ok: bool, detail: str = "") -> bool:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:260]})
        return bool(ok)

    def gap(name: str, detail: str) -> None:
        gaps.append({"name": name, "detail": str(detail)[:300]})

    rc, out = run(repo, "rev-parse", f"{PIN['tag']}^{{commit}}")
    tag_commit = out.decode().strip() if rc == 0 else ""
    ck("tag.resolves", rc == 0 and tag_commit == PIN["tag_target"], tag_commit)
    rc, out = run(repo, "rev-parse", f"{PIN['source_commit']}^{{commit}}")
    src_commit = out.decode().strip() if rc == 0 else ""
    ck("source_commit.exists", rc == 0 and src_commit == PIN["source_commit"], src_commit)

    fd = json.loads((rel / "final_delivery.json").read_text(encoding="utf-8-sig"))
    ck("release.declares_tag", fd.get("release_tag") == PIN["tag"], str(fd.get("release_tag")))
    ck("release.declares_source", fd.get("source_commit") == PIN["source_commit"], str(fd.get("source_commit")))

    rc_src_tag, _ = run(repo, "merge-base", "--is-ancestor", PIN["source_commit"], PIN["tag_target"])
    ck("ancestry.source_is_ancestor_of_tag_FALSE_pinned", rc_src_tag != 0, f"rc={rc_src_tag}")
    if rc_src_tag != 0:
        gap("source_commit_not_ancestor_of_tag",
            f"tag {PIN['tag']} ({PIN['tag_target'][:8]}) is not a descendant of declared source_commit "
            f"{PIN['source_commit'][:8]}; rebuilding from the tag cannot reproduce the declared source")
    rc_tag_src, _ = run(repo, "merge-base", "--is-ancestor", PIN["tag_target"], PIN["source_commit"])
    ck("ancestry.tag_is_ancestor_of_source_FALSE_pinned", rc_tag_src != 0, f"rc={rc_tag_src}")

    rc, out = run(repo, "merge-base", PIN["tag_target"], PIN["source_commit"])
    mb = out.decode().strip() if rc == 0 else ""
    ck("ancestry.merge_base_pinned", mb == PIN["merge_base"], mb)

    rc, out = run(repo, "ls-tree", "-r", "--name-only", PIN["tag_target"])
    tag_files = out.decode().splitlines() if rc == 0 else []
    rc, out = run(repo, "ls-tree", "-r", "--name-only", PIN["source_commit"])
    src_files = out.decode().splitlines() if rc == 0 else []
    ck("tree.tag_file_count", len(tag_files) == PIN["tag_file_count"], str(len(tag_files)))
    ck("tree.source_file_count", len(src_files) == PIN["source_file_count"], str(len(src_files)))
    ck("tree.files_differ", set(tag_files) != set(src_files),
       f"tag_only={len(set(tag_files)-set(src_files))} src_only={len(set(src_files)-set(tag_files))}")

    for f in ("tools/ps4/release_gate/release_gate.py", "reports/tasks/p87.md"):
        in_tag = f in tag_files
        in_src = f in src_files
        ck(f"tree.tag_lacks.{f}", (not in_tag) and in_src, f"tag={in_tag} src={in_src}")
        if in_src and not in_tag:
            gap("tag_missing_file", f"{f} exists at source_commit but not in tag tree")

    # tracked movie manifest in both trees is the stale action-policy snapshot
    for label, ref in (("tag", PIN["tag_target"]), ("source", PIN["source_commit"])):
        b = blob(repo, f"{ref}:analysis/video/prepared_movies_manifest.json")
        ck(f"manifest.{label}.tracked_is_stale", b is not None and sha(b) == PIN["stale_manifest_sha256"] and len(b) == PIN["stale_manifest_bytes"],
           f"{len(b) if b else 0}B {sha(b)[:16] if b else ''}")
        if b is not None and sha(b) != PIN["embedded_manifest_sha256"]:
            gap("tracked_manifest_stale",
                f"analysis/video/prepared_movies_manifest.json in {label} tree is {sha(b)[:16]} "
                f"({len(b)} B) != embedded uniform720 {PIN['embedded_manifest_sha256'][:16]}")
    rc, out = run(repo, "rev-parse", f"{PIN['tag_target']}:analysis/video/prepared_movies_manifest.json")
    ck("manifest.git_blob_pinned", out.decode().strip() == PIN["stale_manifest_git_blob"], out.decode().strip())

    # release assets vs tag blobs
    raw_equal = {"package-report.json": PIN["report_sha256"], "release-manifest.json": PIN["manifest_file_sha256"],
                 "build-info.txt": PIN["build_info_sha256"], "reproduce.sh": PIN["reproduce_sha256"],
                 "SHA256SUMS.txt": PIN["sums_sha256"]}
    for name, path in ASSETS.items():
        rb = (rel / name).read_bytes()
        tb = blob(repo, f"{PIN['tag_target']}:{path}")
        ck(f"asset.tag_blob_exists.{name}", tb is not None, path)
        if tb is None:
            continue
        if name in raw_equal:
            ck(f"asset.raw_matches_tag.{name}", rb == tb and sha(rb) == raw_equal[name],
               f"{len(rb)}B {sha(rb)[:16]}")
        else:
            same_raw = rb == tb
            try:
                same_sem = json.loads(rb.decode("utf-8-sig")) == json.loads(tb.decode("utf-8-sig"))
            except Exception:
                same_sem = False
            ck(f"asset.semantic_matches_tag.{name}", same_sem, f"raw_eq={same_raw} semantic_eq={same_sem}")
            if not same_raw and same_sem:
                gap("release_asset_crlf_vs_tag_blob",
                    f"{name} uploaded CRLF ({len(rb)} B {sha(rb)[:16]}) vs LF tag blob ({len(tb)} B {sha(tb)[:16]}); JSON-semantic equal")

    # reproduce.sh / build-info quirks
    rep = (rel / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    ck("reproduce.repo_commit", "repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'" in rep, "5ad3c14a")
    ext_refs = rep.count("dgps4-a30")
    ck("reproduce.external_host_refs_recorded", ext_refs > 0, f"dgps4-a30 refs={ext_refs}")
    if ext_refs:
        gap("reproduce_depends_on_external_host", f"reproduce.sh references host work path dgps4-a30 {ext_refs} time(s) (external manifest/shader inputs)")
    bi = dict(l.split("=", 1) for l in (rel / "build-info.txt").read_text(encoding="utf-8").splitlines() if "=" in l)
    bi = {k.strip(): v.strip() for k, v in bi.items()}
    ck("buildinfo.pkg_report_sha_key_equals_pkg_sha", bi.get("pkg_report_sha256") == PIN["pkg_sha256"], str(bi.get("pkg_report_sha256")))
    if bi.get("pkg_report_sha256") == PIN["pkg_sha256"] and sha((rel / "package-report.json").read_bytes()) != PIN["pkg_sha256"]:
        gap("buildinfo_key_misnomer",
            f"build-info pkg_report_sha256={bi.get('pkg_report_sha256')[:16]} equals the PKG sha256, not package-report.json sha256 ({PIN['report_sha256'][:16]})")
    ck("buildinfo.extra_file_list_mismatch_recorded",
       bi.get("extra_file_list_count") == "313" and bi.get("extra_asset_file_count") == "321",
       f"list={bi.get('extra_file_list_count')} count={bi.get('extra_asset_file_count')}")
    if bi.get("extra_file_list_count") != bi.get("extra_asset_file_count"):
        gap("buildinfo_extra_count_quirk",
            f"extra_file_list_count={bi.get('extra_file_list_count')} != extra_file_count={bi.get('extra_file_count')}/{bi.get('extra_asset_file_count')} (derived extras pass)")
    rc, out = run(repo, "status", "--porcelain", "--untracked-files=no")
    ck("repo.tracked_clean_at_audit", out.decode().strip() == "", f"dirty_tracked_lines={len(out.decode().splitlines())}")

    failed = [c for c in checks if not c["ok"]]
    res = {
        "schema": "dgps4.p95.agent16.provenance-audit/1",
        "factual_checks": len(checks),
        "factual_passed": len(checks) - len(failed),
        "factual_failed": len(failed),
        "ok": not failed,
        "failed_checks": failed,
        "gaps": gaps,
        "checks": checks,
    }
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"[p95-a16-provenance] {'PASS' if res['ok'] else 'FAIL'} checks={res['factual_passed']}/{res['factual_checks']} gaps={len(gaps)}")
    for c in failed:
        print("  FAIL", c["name"], c["detail"])
    for g in gaps:
        print("  GAP ", g["name"], "-", g["detail"][:160])
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
