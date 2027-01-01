#!/usr/bin/env python3
"""par13 P13-C: claims / docs / hash-ledger audit against real artifacts.

Reads committed docs/evidence at <repo>@<rev> and a directory of release assets
downloaded from the GitHub v2.1 release, and records facts + mismatches for:
  * committed release-gate evidence staleness (final_verdict.json vs bundle vs HEAD)
  * in-tree prepared movie manifest vs shipped manifest
  * committed p93 evidence JSON copies vs release asset copies (CRLF-normalized)
  * build-info.txt fields (pkg_report_sha256) vs actual package-report.json / PKG hashes
  * SHA256SUMS.txt verification against release assets
  * git provenance: release tag, p93/p95 heads, declared source commit 5ad3c14a
  * claims in reports/tasks/p95.md and reports/tasks/p93.md (refreshed verdict,
    interim ELF be81fbd2, fresh-download check counts)

Usage:
  python tools/ps4/par13/ledger_audit.py --repo <worktree> --rev HEAD \
      --release-dir <gh release assets dir> --out out.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


_LAST_ERR = b""


def git(repo: str, *args: str) -> tuple[int, bytes]:
    global _LAST_ERR
    r = subprocess.run(["git", *args], capture_output=True, cwd=repo)
    _LAST_ERR = r.stderr
    return r.returncode, r.stdout


def show(repo: str, rev: str, path: str) -> bytes | None:
    last = b""
    for _ in range(3):
        rc, out = git(repo, "show", f"{rev}:{path}")
        if rc == 0:
            return out
        last = _LAST_ERR
        time.sleep(0.5)
    # Optional worktree fallback for HEAD when git object access glitches
    if rev in ("HEAD", "head"):
        wt = Path(repo) / path
        if wt.is_file():
            return wt.read_bytes()
    sys.stderr.write(f"[ledger] git show failed for {rev}:{path}: {last!r}\n")
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--rev", default="HEAD")
    ap.add_argument("--release-dir", required=True)
    ap.add_argument("--pkg", help="path to the downloaded single-file PKG (for SHA256SUMS pkg line)")
    ap.add_argument("--out")
    args = ap.parse_args()
    repo = args.repo
    rel = Path(args.release_dir)

    out: dict = {
        "schema": "dgps4.par13.ledger-audit/1",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "repo_rev": args.rev,
        "mismatches": [],
    }
    rc, b = git(repo, "rev-parse", args.rev)
    out["head"] = b.decode().strip()
    rc, b = git(repo, "log", "-1", "--format=%ci %s", args.rev)
    out["head_commit"] = b.decode().strip()

    # --- committed gate evidence ---
    ev = {}
    for name in ["final_verdict.json", "components.json", "refresh_run_agent4.json",
                 "p29_verify.json", "evidence_manifest.json", "truth_gate.json",
                 "wave5_no_placeholders.json", "host_build_ctest.json"]:
        p = ("analysis/release_gate/final_verdict.json" if name == "final_verdict.json"
             else f"analysis/release_gate/final/{name}")
        b = show(repo, args.rev, p)
        if b is None:
            ev[name] = {"present": False}
            continue
        rec = {"present": True, "bytes": len(b), "sha256": sha256_bytes(b)}
        try:
            d = json.loads(b)
            rec["generated_utc"] = d.get("generated_utc") or d.get("generated")
            rec["tree_head"] = (d.get("tree") or {}).get("head") if isinstance(d.get("tree"), dict) else None
            rec["schema"] = d.get("schema")
            if name == "final_verdict.json":
                rec["verdict"] = (d.get("verdict") or {}).get("status")
                rec["blockers"] = len((d.get("verdict") or {}).get("blockers") or [])
                rec["components"] = len(d.get("components") or [])
            if name == "components.json":
                rec["components"] = len(d.get("components") or [])
                rec["blockers"] = len(d.get("blockers") or [])
            if name == "p29_verify.json":
                rec["overall"] = d.get("overall")
                rec["exit_code"] = d.get("exit_code")
                rec["summary"] = d.get("summary")
        except Exception as e:  # noqa: BLE001
            rec["parse_error"] = str(e)
        ev[name] = rec
    out["committed_gate_evidence"] = ev
    fv = ev.get("final_verdict.json", {})
    if fv.get("present") and fv.get("tree_head") and fv.get("tree_head") != out["head"]:
        out["mismatches"].append({
            "id": "M1-stale-final-verdict",
            "detail": f"analysis/release_gate/final_verdict.json at {args.rev} is stale: sha256 {fv.get('sha256')} "
                      f"schema {fv.get('schema')} generated {fv.get('generated_utc')} tree {fv.get('tree_head')} "
                      f"({fv.get('components')} components, {fv.get('blockers')} blockers) != HEAD {out['head']}",
            "status": "OPEN"})

    # --- p95 claims in report ---
    p95 = (show(repo, args.rev, "reports/tasks/p95.md") or b"").decode("utf-8", "replace")
    p93 = (show(repo, args.rev, "reports/tasks/p93.md") or b"").decode("utf-8", "replace")
    def has(text, pat):
        return bool(re.search(pat, text, re.S | re.I))
    claims = {
        "p95_claims_refreshed_final_gate_verdict": has(p95, r"refreshed evidence bundle\s+and final gate verdict"),
        "p95_claims_final_verdict_refreshed_from_exact_release_gate_run":
            has(p95, r"final_verdict\.json`?\s+refreshed from the exact release gate run"),
        "p95_mentions_interim_elf_be81fbd2": "be81fbd2" in p95,
        "p95_mentions_interim_eboot_7922a2a2": "7922a2a2" in p95,
        "p95_fresh_download_63_63": "checks=63/63" in p95,
        "p95_mentions_76_76": "76/76" in p95,
        "p95_mentions_stale_repo_manifest_1df0c144": "1df0c144" in p95,
        "p93_mentions_elf_a1b86d9f": "a1b86d9f" in p93,
        "p93_mentions_elf_be81fbd2": "be81fbd2" in p93,
    }
    out["claims"] = claims
    if claims["p95_claims_refreshed_final_gate_verdict"] and fv.get("tree_head") != out["head"]:
        out["mismatches"].append({
            "id": "M2-p95-report-claims-refreshed-verdict",
            "detail": "reports/tasks/p95.md states the refreshed evidence bundle and final gate verdict are in "
                      "analysis/release_gate/final_verdict.json, but that file is the stale p85 verdict "
                      f"({fv.get('sha256', '')[:12]}, tree {str(fv.get('tree_head'))[:8]}, generated {fv.get('generated_utc')})",
            "status": "OPEN"})

    # --- in-tree manifest vs shipped ---
    b = show(repo, args.rev, "analysis/video/prepared_movies_manifest.json")
    in_tree = {"present": b is not None, "bytes": len(b) if b else 0, "sha256": sha256_bytes(b) if b else None}
    out["in_tree_prepared_movies_manifest"] = in_tree
    shipped_manifest_file = None
    pr_path = rel / "package-report.json"
    if pr_path.is_file():
        pr = json.loads(pr_path.read_text(encoding="utf-8-sig"))
    else:
        pr = {}
    m = re.search(r"prepared_movies_manifest_sha256=([0-9a-f]{64})",
                  (rel / "build-info.txt").read_text(encoding="utf-8-sig") if (rel / "build-info.txt").is_file() else "")
    shipped_manifest_sha = m.group(1) if m else None
    out["declared_prepared_movies_manifest_sha256"] = shipped_manifest_sha
    if in_tree["present"] and shipped_manifest_sha and in_tree["sha256"] != shipped_manifest_sha:
        out["mismatches"].append({
            "id": "M3-stale-in-tree-movie-manifest",
            "detail": f"analysis/video/prepared_movies_manifest.json at {args.rev} is {in_tree['sha256']} "
                      f"({in_tree['bytes']} B) but shipped manifest is {shipped_manifest_sha}",
            "status": "OPEN(fix09)"})

    # --- release assets ---
    assets = {}
    for p in sorted(rel.iterdir()):
        if p.is_file():
            assets[p.name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    out["release_assets"] = assets

    # --- committed p93 evidence copies vs release asset copies ---
    copies = {}
    for name in ["final_delivery.json", "live_release_verification_v21.json",
                 "verify_p30_release_v21_artifact.json"]:
        b = show(repo, args.rev, f"reports/evidence/p93/{name}")
        g = (rel / name).read_bytes() if (rel / name).is_file() else None
        rec = {"committed_present": b is not None, "asset_present": g is not None}
        if b is not None and g is not None:
            rec.update({
                "committed_bytes": len(b), "committed_sha256": sha256_bytes(b),
                "asset_bytes": len(g), "asset_sha256": sha256_bytes(g),
                "identical_raw": b == g,
                "identical_crlf_normalized": b.replace(b"\r\n", b"\n") == g.replace(b"\r\n", b"\n"),
            })
        copies[name] = rec
    out["p93_committed_vs_release_asset"] = copies

    # --- build-info / SHA256SUMS / package-report consistency ---
    pkg_name = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
    pkg_sha = assets.get(pkg_name, {}).get("sha256")
    if pkg_sha is None and args.pkg and Path(args.pkg).is_file():
        pkg_sha = sha256_file(Path(args.pkg))
        assets[pkg_name] = {"bytes": Path(args.pkg).stat().st_size, "sha256": pkg_sha, "external_pkg": True}
    pr_sha = assets.get("package-report.json", {}).get("sha256")
    bi_sha = assets.get("build-info.txt", {}).get("sha256")
    bi = {}
    if (rel / "build-info.txt").is_file():
        for line in (rel / "build-info.txt").read_text(encoding="utf-8-sig").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                bi[k.strip()] = v.strip()
    out["build_info"] = {k: bi.get(k) for k in (
        "elf_sha256", "elf_bytes", "eboot_sha256", "eboot_bytes", "oelf_sha256", "oelf_bytes",
        "pkg_sha256", "pkg_bytes", "pkg_report_sha256", "prepared_movies_manifest_sha256",
        "extra_file_count", "extra_file_list_count", "app_fself", "render_ps4_gnm",
        "pkg_extract_checked_files", "pkg_extract_matched_files")}
    birec = {
        "pkg_report_sha256_field": bi.get("pkg_report_sha256"),
        "actual_package_report_sha256": pr_sha,
        "pkg_sha256": pkg_sha,
        "pkg_report_field_equals_package_sha": bi.get("pkg_report_sha256") == pkg_sha,
        "pkg_report_field_equals_package_report_sha": bi.get("pkg_report_sha256") == pr_sha,
    }
    out["build_info_checks"] = birec
    if birec["pkg_report_field_equals_package_sha"] and not birec["pkg_report_field_equals_package_report_sha"]:
        out["mismatches"].append({
            "id": "M4-build-info-pkg_report_sha256-mislabel",
            "detail": f"build-info.txt pkg_report_sha256={bi.get('pkg_report_sha256')} equals the PKG sha256, "
                      f"not the package-report.json sha256 {pr_sha} (mislabeled field)",
            "status": "OPEN"})

    sums = {}
    sp = rel / "SHA256SUMS.txt"
    if sp.is_file():
        for line in sp.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) == 2:
                want, name = parts[0], parts[1].lstrip("*")
                got = assets.get(name, {}).get("sha256")
                sums[name] = {"listed": want, "actual": got, "ok": want == got}
    out["sha256sums_check"] = sums
    if sums and not all(v["ok"] for v in sums.values()):
        out["mismatches"].append({
            "id": "M5-sha256sums-mismatch",
            "detail": "SHA256SUMS.txt does not match release assets: " +
                      ", ".join(k for k, v in sums.items() if not v["ok"]),
            "status": "OPEN"})

    # release manifest listing vs actual release assets
    rm = {}
    rmp = rel / "release-manifest.json"
    if rmp.is_file():
        d = json.loads(rmp.read_text(encoding="utf-8-sig"))
        expected = {f.get("name") for f in d.get("files", [])}
        pkg_obj = d.get("package") or {}
        if pkg_obj.get("name"):
            expected.add(pkg_obj["name"])
        rm = {"listed_files": {f.get("name"): f.get("sha256") for f in d.get("files", [])},
              "listed_package": {k: pkg_obj.get(k) for k in ("name", "bytes", "sha256")},
              "schema": d.get("schema"),
              "extra_assets_not_in_manifest": sorted(k for k in assets if k not in expected),
              "missing_from_release": sorted(n for n in expected if n not in assets)}
    out["release_manifest_check"] = rm
    if rm.get("extra_assets_not_in_manifest"):
        out["mismatches"].append({
            "id": "M6-release-assets-extras-not-in-manifest",
            "detail": f"GitHub v2.1 release has {len(assets)} assets; release-manifest.json lists package + "
                      f"{len(rm.get('listed_files', {}))} metadata files; release assets not listed in manifest: "
                      f"{rm.get('extra_assets_not_in_manifest')}. verify_p30_release artifact mode on the as-downloaded "
                      f"release dir fails release.dir.contents extras (159/160) while curated 5-metadata+PKG passes 160/160",
            "status": "OPEN"})

    # package-report facts
    if pr:
        out["package_report"] = {
            "package_sha256": (pr.get("package") or {}).get("sha256"),
            "package_bytes": (pr.get("package") or {}).get("bytes"),
            "elf_sha256": (pr.get("app") or {}).get("elf", {}).get("sha256"),
            "elf_bytes": (pr.get("app") or {}).get("elf", {}).get("bytes"),
            "eboot_sha256": (pr.get("app") or {}).get("eboot", {}).get("sha256"),
            "eboot_bytes": (pr.get("app") or {}).get("eboot", {}).get("bytes"),
            "fself": (pr.get("app") or {}).get("fself"),
            "oelf": (pr.get("app") or {}).get("oelf"),
            "sfo_sha256": ((pr.get("package") or {}).get("sfo") or {}).get("sha256"),
            "staging_file_count": (pr.get("staging") or {}).get("file_count"),
            "staging_total_bytes": (pr.get("staging") or {}).get("total_bytes"),
            "asset_file_count": (pr.get("staging") or {}).get("asset_file_count"),
            "extra_asset_file_count": (pr.get("staging") or {}).get("extra_asset_file_count"),
            "generated_utc": pr.get("generated_utc"),
        }

    # reproduce.sh
    rp = rel / "reproduce.sh"
    if rp.is_file():
        txt = rp.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"repo_commit_at_build=['\"]?([0-9a-fA-F]+)", txt)
        out["reproduce_sh"] = {
            "bytes": rp.stat().st_size, "sha256": sha256_file(rp),
            "dpgs4_a30_mentions": txt.count("dgps4-a30"),
            "repo_commit_at_build": m.group(1) if m else None,
            "declared_source_commit_5ad3c14a_mentions": txt.count("5ad3c14a"),
        }

    # --- git provenance ---
    prov = {}
    def rev(ref):
        rc, o = git(repo, "rev-parse", "--verify", ref)
        return o.decode().strip() if rc == 0 else None
    def is_anc(a, b):
        if not a or not b:
            return None
        return git(repo, "merge-base", "--is-ancestor", a, b)[0] == 0
    tag = rev("refs/tags/ps4-fake-pkg-v2.1^{commit}") or rev("ps4-fake-pkg-v2.1^{commit}")
    heads = {}
    for name in ["refs/remotes/origin/agent-2/p95", "refs/remotes/origin/agent-51/p93",
                 "refs/remotes/origin/main"]:
        heads[name.split("/")[-1] if name.endswith("main") else "/".join(name.split("/")[-2:])] = rev(name)
    src = "5ad3c14a"
    prov = {
        "tag_ps4_fake_pkg_v2_1": tag,
        "declared_source_commit": rev(src) or src,
        "heads": heads,
        "src_in_tag": is_anc(src, tag),
        "tag_in_p93_head": is_anc(tag, heads.get("agent-51/p93")),
        "src_in_p93_head": is_anc(src, heads.get("agent-51/p93")),
        "src_in_p95_head": is_anc(src, heads.get("agent-2/p95")),
        "tag_equals_p93_artifact_commit": tag == rev("35e15dee") if tag else None,
        "p93_head_is_d8d0a25f": (heads.get("agent-51/p93") or "").startswith("d8d0a25f"),
        "p95_head_is_a520f1f1": (heads.get("agent-2/p95") or "").startswith("a520f1f1"),
    }
    out["provenance"] = prov
    if prov["src_in_tag"] is False:
        out["mismatches"].append({
            "id": "M7-tag-provenance",
            "detail": f"release tag ps4-fake-pkg-v2.1={tag} does not contain declared build source commit 5ad3c14a "
                      f"(and p93 final head d8d0a25f is a descendant of tag, source_in_p93_head={prov['src_in_p93_head']}); "
                      f"packaging was run from p95 candidate worktree with external inputs - recorded by fix11",
            "status": "OPEN(fix11)"})

    out["verdict"] = "PASS" if not out["mismatches"] else "MISMATCH"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"[par13-ledger] {out['verdict']} head={out['head'][:8]} mismatches={len(out['mismatches'])}")
    for m in out["mismatches"]:
        print(f"  - {m['id']} [{m['status']}] {m['detail'][:220]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
