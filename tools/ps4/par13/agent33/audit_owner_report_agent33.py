#!/usr/bin/env python3
"""par13 helper agent-33 (round 2): independent audit of the owner's
consolidated par13 report (agent-19) against git facts and the candidate tree.

Every check below asserts a *reproducible* fact rather than trusting prose:

  * git identities/timestamps for the helper branch `agent-33/help-par13`
    vs the owner branch `agent-19/par13` (refutes the owner's claim that
    agent-33's branch/report did not exist at cutoff -> finding C1);
  * ledger artifact sizes/sha256/JSON fields cited by the owner report
    (M1/M3/M4/M7/M10 must still reproduce on the audited tree);
  * p95 report claims about a refreshed verdict / appended gate-results
    section / interim ELF hash (M2/M5);
  * candidate pin ancestry (`a520f1f1` -> `ee2d4d54`, p93 `d8d0a25f`).

This tool only *reads* git objects and repository files; the owner report is
read from `--owner-report` (e.g. `git show origin/agent-19/par13:reports/tasks/par13.md`).
Exit codes: 0 all invariants held, 1 invariant failed, 2 usage/parse error.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.par13.agent33.owner-report-audit/1"
TOOL = "tools/ps4/par13/agent33/audit_owner_report_agent33.py"
VERSION = "1.0.0"

CANDIDATE = "a520f1f10b4615923f5560f90e2937974afea171"
CANDIDATE_PARENT = "ee2d4d54afdb96959d425f183f88fda7ea47d96a"
P93_HEAD = "d8d0a25f634d0058f6997891dc3a73ffde1f6945"
PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
FINVERDICT_SHA = "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304"
COMPONENTS_SHA = "4fda8ec01d2bcc67fb05ee389cc424e3697c50c413671c05198f917caacef120"
INTREE_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
SHIPPED_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
PACKAGE_REPORT_SHA = "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"
REPRODUCE_SHA = "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"
P95_SHA = "a4d20011103cec472ab4a44cbfff9e412a8016012f807944b2fc189a7cf37595"
TAG_COMMIT = "35e15deebadc136b9ad76ed51be3d407c6d2afa2"
TAG = "ps4-fake-pkg-v2.1"
DECLARED_SOURCE = "5ad3c14af19980e608cbaf7f840f82773c52d967"
INTERIM_EBOOT_SHA = "7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob_sha1(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def git(repo: Path, *args: str, binary: bool = False):
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"git {' '.join(args)} rc={proc.returncode}: {err}")
    return proc.stdout if binary else proc.stdout.decode("utf-8", "replace").strip()


def git_ok(repo: Path, *args: str) -> bool:
    return subprocess.run(["git", "-C", str(repo), *args],
                          capture_output=True).returncode == 0


def git_commit_iso(repo: Path, rev: str) -> str:
    return git(repo, "show", "-s", "--format=%cI", rev)


def parse_iso(ts: str) -> _dt.datetime:
    # git prints e.g. 2027-01-01T03:24:12Z
    return _dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))


def file_facts(root: Path, rel: str) -> dict:
    p = root / rel
    if not p.is_file():
        return {"rel": rel, "exists": False, "bytes": 0, "sha256": ""}
    data = p.read_bytes()
    return {"rel": rel, "exists": True, "bytes": len(data), "sha256": sha256_bytes(data)}


def parse_kv(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def count_token(data: bytes, token: bytes) -> int:
    n = 0
    start = 0
    while True:
        i = data.find(token, start)
        if i < 0:
            return n
        n += 1
        start = i + 1


def norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def markdown_headings(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if re.match(r"^#{1,6}\s", ln.strip())]


def audit(repo: Path, owner_report_path: Path, root: Path | None = None,
          tag: str = TAG, helper_ref: str = "origin/agent-33/help-par13",
          owner_ref: str = "origin/agent-19/par13",
          round1_evidence: Path | None = None) -> dict:
    root = root or repo
    checks: list[dict] = []
    findings: list[dict] = []

    def chk(cid: str, ok: bool, detail, finding: dict | None = None) -> bool:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        if finding:
            findings.append(finding)
        return bool(ok)

    owner_bytes = owner_report_path.read_bytes()
    owner_text = owner_bytes.decode("utf-8", "replace")
    owner_norm = norm_ws(owner_text)
    owner_headings = markdown_headings(owner_text)
    helper_report_rel = "reports/helpers/par13-agent-33.md"
    owner_report_rel = "reports/tasks/par13.md"

    # ---- O1 owner report shape ----
    need_owner = ["## Summary", "## Changes", "## Verification"]
    chk("O1_owner_report_shape",
        all(h in owner_headings for h in need_owner) and len(owner_bytes) >= 900,
        {"path": str(owner_report_path), "bytes": len(owner_bytes),
         "sha256": sha256_bytes(owner_bytes), "headings": owner_headings})

    # ---- O2 owner report ref identity ----
    o2 = {"ref": owner_ref}
    try:
        o2["commit"] = git(repo, "rev-parse", owner_ref)
        o2["commit_iso"] = git_commit_iso(repo, o2["commit"])
        blob = git(repo, "show", f"{owner_ref}:{owner_report_rel}", binary=True)
        o2["ref_report_bytes"] = len(blob)
        o2["ref_report_git_blob"] = git_blob_sha1(blob)
        o2["local_report_git_blob"] = git_blob_sha1(owner_bytes)
        o2["matches_ref"] = blob == owner_bytes
        o2["matches_expected_sha256"] = sha256_bytes(owner_bytes) == (
            "fbef9f4ba822bd129257d587e52c5dc2d0f7c8d015476c1be67b635764d5e8b5")
    except Exception as exc:  # noqa: BLE001
        o2["error"] = str(exc)
    chk("O2_owner_report_ref_identity",
        bool(o2.get("commit")) and o2.get("matches_ref") is True and o2.get("matches_expected_sha256") is True,
        o2)
    owner_commit_iso = o2.get("commit_iso", "")

    # ---- O3 helper branch/report predates owner commit ----
    o3 = {"ref": helper_ref}
    try:
        o3["commit"] = git(repo, "rev-parse", helper_ref)
        o3["commit_iso"] = git_commit_iso(repo, o3["commit"])
        o3["commit_subject"] = git(repo, "show", "-s", "--format=%s", o3["commit"])
        helper_blob = git(repo, "show", f"{helper_ref}:{helper_report_rel}", binary=True)
        helper_text = helper_blob.decode("utf-8", "replace")
        helper_headings = markdown_headings(helper_text)
        o3["report_rel"] = helper_report_rel
        o3["report_bytes"] = len(helper_blob)
        o3["report_sha256"] = sha256_bytes(helper_blob)
        o3["report_git_blob"] = git_blob_sha1(helper_blob)
        o3["report_headings"] = helper_headings
        o3["report_has_required_headings"] = all(
            h in helper_headings for h in ("## Summary", "## Changes", "## Verification"))
        o3["report_has_unchecked_boxes"] = bool(re.search(r"^\s*-\s*\[ \]", helper_text, re.M))
        o3["delta_seconds_vs_owner"] = (
            int((parse_iso(owner_commit_iso) - parse_iso(o3["commit_iso"])).total_seconds())
            if owner_commit_iso else None)
        o3["strictly_before_owner_commit"] = bool(
            owner_commit_iso and o3["commit_iso"] < owner_commit_iso)
    except Exception as exc:  # noqa: BLE001
        o3["error"] = str(exc)
    chk("O3_helper_branch_and_report_at_ref",
        bool(o3.get("commit")) and o3.get("report_has_required_headings") is True
        and o3.get("report_has_unchecked_boxes") is False,
        o3)

    # ---- C1 owner's agent-33 claim vs git fact ----
    claim_m = re.search(
        r"agent-33\s*\(P13-A\):[^\n]*no\s+`?agent-33/help-par13`?\s+branch or report was pushed at cutoff",
        owner_text)
    owner_claim = claim_m.group(0) if claim_m else None
    claim_refuted = bool(owner_claim and o3.get("commit")
                         and o3.get("strictly_before_owner_commit") is True)
    finding_c1 = {
        "id": "C1",
        "severity": "owner-report-factual-error",
        "title": "Owner report says agent-33 branch/report was not pushed at cutoff; git shows it existed before the owner commit",
        "status": "CONFIRMED",
        "owner_report_sha256": sha256_bytes(owner_bytes),
        "owner_report_line": owner_claim,
        "helper_ref": helper_ref,
        "helper_commit": o3.get("commit"),
        "helper_commit_iso": o3.get("commit_iso"),
        "helper_report_rel": helper_report_rel,
        "helper_report_bytes": o3.get("report_bytes"),
        "helper_report_sha256": o3.get("report_sha256"),
        "owner_ref": owner_ref,
        "owner_commit": o2.get("commit"),
        "owner_commit_iso": owner_commit_iso,
        "delta_seconds_helper_before_owner": o3.get("delta_seconds_vs_owner"),
        "note": "The helper report on origin/agent-33/help-par13 was committed before the owner's "
                "consolidated report commit; the owner's P13-A section duplicates coverage it says "
                "was not available. The owner's P13-A evidence itself still reproduces (see R2 eboot audit).",
    }
    chk("C1_agent33_claim_contradicted",
        claim_refuted,
        {"owner_claim_found": bool(owner_claim), "owner_claim_line": owner_claim,
         "helper_commit": o3.get("commit"), "helper_commit_iso": o3.get("commit_iso"),
         "owner_commit": o2.get("commit"), "owner_commit_iso": owner_commit_iso,
         "delta_seconds_helper_before_owner": o3.get("delta_seconds_vs_owner"),
         "helper_report_sha256": o3.get("report_sha256")},
        finding=finding_c1 if claim_refuted else None)

    # ---- L1 M1 final_verdict.json stale ----
    fv = file_facts(root, "analysis/release_gate/final_verdict.json")
    l1 = {"file": fv}
    try:
        j = json.loads((root / "analysis/release_gate/final_verdict.json").read_text(encoding="utf-8"))
        tree = j.get("tree") or {}
        verdict = j.get("verdict") or {}
        l1.update({
            "schema": j.get("schema"), "generated_utc": j.get("generated_utc"),
            "tree_head": tree.get("head"), "tree_branch": tree.get("branch"),
            "verdict_status": verdict.get("status"), "exit_code": verdict.get("exit_code"),
            "release_ready": verdict.get("release_ready"),
            "blockers": len(verdict.get("blockers") or []),
            "components": len(j.get("components") or []),
            "matches_owner_claim": (
                fv["bytes"] == 25856 and fv["sha256"] == FINVERDICT_SHA
                and j.get("schema") == "dgps4.p85.release-gate-verdict.v1"
                and j.get("generated_utc") == "2026-12-30T15:41:38Z"
                and tree.get("head") == "df88f5dd0d5d06f03e421d0278679261cf76d727"
                and verdict.get("status") == "BLOCKED" and len(verdict.get("blockers") or []) == 15),
            "tree_is_candidate": tree.get("head") == CANDIDATE,
            "stale_vs_candidate": tree.get("head") != CANDIDATE,
        })
        l1["ok"] = l1["matches_owner_claim"] and l1["stale_vs_candidate"]
    except Exception as exc:  # noqa: BLE001
        l1["error"] = str(exc)
        l1["ok"] = False
    chk("L1_final_verdict_stale_M1", l1.get("ok", False), l1,
        finding={
            "id": "M1", "severity": "ledger-mismatch-confirmed", "status": "OPEN",
            "title": "Committed final_verdict.json is the stale p85 verdict (tree df88f5dd, 15 blockers), not a candidate verdict",
            "file": fv, "tree_head": l1.get("tree_head"), "candidate": CANDIDATE,
            "generated_utc": l1.get("generated_utc"), "blockers": l1.get("blockers"),
        } if l1.get("ok") else None)

    # ---- L2 M10 components.json stale ----
    cj = file_facts(root, "analysis/release_gate/final/components.json")
    l2 = {"file": cj}
    try:
        j = json.loads((root / "analysis/release_gate/final/components.json").read_text(encoding="utf-8"))
        cand_tree = (j.get("candidate_tree") or {}).get("head")
        l2.update({
            "schema": j.get("schema"), "generated_utc": j.get("generated_utc"),
            "tree_label": j.get("tree_label"), "candidate_tree_head": cand_tree,
            "components": len(j.get("components") or []),
            "matches_owner_claim": (
                cj["bytes"] == 50792 and cj["sha256"] == COMPONENTS_SHA
                and j.get("generated_utc") == "2027-01-01T01:17:33Z"
                and len(j.get("components") or []) == 13
                and cand_tree == "4bf6eace09bed2e67c4a5e47717a58f98bb63a49"),
            "tree_is_candidate": cand_tree == CANDIDATE,
        })
        l2["ok"] = l2["matches_owner_claim"] and not l2["tree_is_candidate"]
    except Exception as exc:  # noqa: BLE001
        l2["error"] = str(exc)
        l2["ok"] = False
    chk("L2_components_bundle_stale_M10", l2.get("ok", False), l2,
        finding={
            "id": "M10", "severity": "ledger-mismatch-confirmed", "status": "OPEN",
            "title": "Committed gate bundle components.json is stale (tree 4bf6eace, 13 comps), not candidate a520f1f1",
            "file": cj, "candidate_tree_head": l2.get("candidate_tree_head"),
            "generated_utc": l2.get("generated_utc"),
        } if l2.get("ok") else None)

    # ---- L3 M3 in-tree movie manifest stale vs shipped ----
    in_tree = file_facts(root, "analysis/video/prepared_movies_manifest.json")
    l3 = {"in_tree": in_tree, "shipped": {"sha256": SHIPPED_MANIFEST_SHA, "bytes": 292017}}
    try:
        ov = json.loads((root / "analysis/release_gate/p95_owner/official_verify.json").read_text(encoding="utf-8"))
        manifests = ov["payload"]["movie_manifests"]
        l3["shipped_manifest_rows"] = [
            {"rel": m["rel"], "bytes": m["bytes"], "sha256": m["sha256"]} for m in manifests]
        l3["shipped_matches"] = all(
            m["bytes"] == 292017 and m["sha256"] == SHIPPED_MANIFEST_SHA for m in manifests)
        l3["ok"] = (in_tree["bytes"] == 165744 and in_tree["sha256"] == INTREE_MANIFEST_SHA
                    and len(manifests) == 3 and l3["shipped_matches"]
                    and in_tree["sha256"] != SHIPPED_MANIFEST_SHA)
    except Exception as exc:  # noqa: BLE001
        l3["error"] = str(exc)
        l3["ok"] = False
    chk("L3_intree_manifest_stale_M3", l3.get("ok", False), l3,
        finding={
            "id": "M3", "severity": "ledger-mismatch-confirmed", "status": "OPEN",
            "title": "In-tree analysis/video/prepared_movies_manifest.json is stale 1df0c144 (165,744 B) vs shipped uniform720 370f53cf (292,017 B)",
            "in_tree": in_tree,
        } if l3.get("ok") else None)

    # ---- L4 M4 build-info pkg_report_sha256 mislabeled ----
    bi_path = root / "reports/evidence/p93/release_metadata/build-info.txt"
    pr_path = root / "reports/evidence/p93/release_metadata/package-report.json"
    l4 = {}
    try:
        kv = parse_kv(bi_path.read_text(encoding="utf-8"))
        pr = file_facts(root, "reports/evidence/p93/release_metadata/package-report.json")
        l4 = {
            "build_info_pkg_sha256": kv.get("pkg_sha256"),
            "build_info_pkg_bytes": int(kv.get("pkg_bytes", "0")),
            "build_info_pkg_report_sha256": kv.get("pkg_report_sha256"),
            "package_report_actual": pr,
            "pkg_report_equals_pkg_sha": kv.get("pkg_report_sha256") == PKG_SHA == kv.get("pkg_sha256"),
            "package_report_sha_matches": pr["sha256"] == PACKAGE_REPORT_SHA and pr["bytes"] == 272190,
            "pkg_pin_matches_owner": kv.get("pkg_sha256") == PKG_SHA and kv.get("pkg_bytes") == "2784952320",
            "ok": (kv.get("pkg_sha256") == PKG_SHA and kv.get("pkg_bytes") == "2784952320"
                   and kv.get("pkg_report_sha256") == PKG_SHA
                   and pr["sha256"] == PACKAGE_REPORT_SHA and pr["bytes"] == 272190
                   and kv.get("pkg_report_sha256") != pr["sha256"]),
        }
    except Exception as exc:  # noqa: BLE001
        l4 = {"error": str(exc), "ok": False}
    chk("L4_build_info_mislabeled_M4", l4.get("ok", False), l4,
        finding={
            "id": "M4", "severity": "ledger-mismatch-confirmed", "status": "OPEN",
            "title": "build-info.txt pkg_report_sha256 holds the PKG sha256 c1d9a22a, not package-report.json sha256 acecfb6f",
            "build_info_pkg_report_sha256": l4.get("build_info_pkg_report_sha256"),
            "package_report_actual": l4.get("package_report_actual"),
        } if l4.get("ok") else None)

    # ---- L5/L6 M7 reproduce.sh host paths + tag/source mismatch ----
    rep_path = root / "reports/evidence/p93/release_metadata/reproduce.sh"
    l5 = {}
    try:
        rep_bytes = rep_path.read_bytes()
        rep_text = rep_bytes.decode("utf-8", "replace")
        def header_kv(name: str):
            m = re.search(rf"{re.escape(name)}='([^']*)'", rep_text)
            return m.group(1) if m else None
        l5 = {
            "bytes": len(rep_bytes), "sha256": sha256_bytes(rep_bytes),
            "dgps4_a30_occurrences": count_token(rep_bytes, b"dgps4-a30"),
            "repo_commit_at_build": header_kv("repo_commit_at_build"),
            "repo_root_at_build": header_kv("repo_root_at_build"),
            "shader_dir_at_build": header_kv("shader_dir_at_build"),
            "ok": (len(rep_bytes) == 96268 and sha256_bytes(rep_bytes) == REPRODUCE_SHA
                   and count_token(rep_bytes, b"dgps4-a30") == 636
                   and header_kv("repo_commit_at_build") == DECLARED_SOURCE),
        }
    except Exception as exc:  # noqa: BLE001
        l5 = {"error": str(exc), "ok": False}
    chk("L5_reproduce_host_paths_M7", l5.get("ok", False), l5,
        finding={
            "id": "M7", "severity": "ledger-mismatch-confirmed", "status": "OPEN",
            "title": "reproduce.sh embeds host build paths and a source commit that is not in the release tag",
            "reproduce_sha256": l5.get("sha256"),
            "dgps4_a30_occurrences": l5.get("dgps4_a30_occurrences"),
            "repo_commit_at_build": l5.get("repo_commit_at_build"),
        } if l5.get("ok") else None)

    l6 = {}
    try:
        tag_commit = git(repo, "rev-parse", f"{tag}^{{commit}}")
        src_present = git_ok(repo, "cat-file", "-e", f"{DECLARED_SOURCE}^{{commit}}")
        src_in_tag = git_ok(repo, "merge-base", "--is-ancestor", DECLARED_SOURCE, tag)
        tag_in_p93 = git_ok(repo, "merge-base", "--is-ancestor", tag_commit, P93_HEAD)
        l6 = {"tag": tag, "tag_commit": tag_commit, "tag_commit_matches": tag_commit == TAG_COMMIT,
              "declared_source": DECLARED_SOURCE, "declared_source_present": src_present,
              "declared_source_in_tag": src_in_tag, "tag_in_p93_head": tag_in_p93,
              "ok": (tag_commit == TAG_COMMIT and src_present and not src_in_tag and tag_in_p93)}
    except Exception as exc:  # noqa: BLE001
        l6 = {"error": str(exc), "ok": False}
    chk("L6_tag_excludes_declared_source_M7", l6.get("ok", False), l6)

    # ---- L7 M2 p95 report claims refreshed verdict + missing gate-results section ----
    p95 = file_facts(root, "reports/tasks/p95.md")
    l7 = {"file": p95}
    try:
        text = (root / "reports/tasks/p95.md").read_text(encoding="utf-8")
        n = norm_ws(text)
        headings = markdown_headings(text)
        l7.update({
            "final_verdict_mentions": count_token(text.encode("utf-8"), b"final_verdict"),
            "claims_refreshed_verdict": (
                "refreshed evidence bundle and final gate verdict" in n
                and "refreshed from the exact release gate run" in n),
            "claims_gate_results_section_below": (
                "gate-results section below" in n),
            "headings": headings,
            "has_gate_results_heading": any(re.search(r"gate.?results", h, re.I) for h in headings),
            "ok": (p95["bytes"] == 9759 and p95["sha256"] == P95_SHA
                   and count_token(text.encode("utf-8"), b"final_verdict") == 2
                   and "refreshed from the exact release gate run" in n
                   and "gate-results section below" in n
                   and not any(re.search(r"gate.?results", h, re.I) for h in headings)
                   and l1.get("stale_vs_candidate") is True),
        })
    except Exception as exc:  # noqa: BLE001
        l7["error"] = str(exc)
    l7["ok"] = bool(l7.get("ok"))
    chk("L7_p95_refresh_claim_M2", l7["ok"], l7,
        finding={
            "id": "M2", "severity": "report-claim-contradicted", "status": "OPEN",
            "title": "reports/tasks/p95.md claims a refreshed final_verdict.json and a gate-results section that do not exist",
            "p95": p95,
            "headings": l7.get("headings"),
            "verdict_file": fv,
        } if l7["ok"] else None)

    # ---- L8 M5 p95 interim ELF hash ----
    l8 = {"p95_mentions_be81fbd2": 0, "p95_mentions_3riuyLij": False,
          "p95_mentions_actual_7922a2a2": False, "round1_interim_eboot_sha256": None}
    try:
        text = (root / "reports/tasks/p95.md").read_text(encoding="utf-8")
        l8["p95_mentions_be81fbd2"] = count_token(text.encode("utf-8"), b"be81fbd2")
        l8["p95_mentions_3riuyLij"] = "3riUYlij" in text
        l8["p95_mentions_actual_7922a2a2"] = "7922a2a2" in text
        interim_actual = None
        if round1_evidence and Path(round1_evidence).is_file():
            r1 = json.loads(Path(round1_evidence).read_text(encoding="utf-8"))
            interim_actual = ((r1.get("interim") or {}).get("tree") or {}).get("eboot", {}).get("sha256")
        if not interim_actual:
            interim_actual = INTERIM_EBOOT_SHA
        l8["round1_interim_eboot_sha256"] = interim_actual
        l8["ok"] = (l8["p95_mentions_be81fbd2"] >= 1 and l8["p95_mentions_3riuyLij"]
                    and not l8["p95_mentions_actual_7922a2a2"]
                    and interim_actual == INTERIM_EBOOT_SHA)
    except Exception as exc:  # noqa: BLE001
        l8["error"] = str(exc)
    l8["ok"] = bool(l8.get("ok"))
    chk("L8_p95_interim_elf_claim_M5", l8["ok"], l8,
        finding={
            "id": "M5", "severity": "report-claim-contradicted", "status": "OPEN",
            "title": "p95 report cites interim ELF be81fbd2 and withdrawn upload; the official interim eboot is 7922a2a2",
            "p95_mentions_be81fbd2": l8["p95_mentions_be81fbd2"],
            "p95_mentions_3riuyLij": l8["p95_mentions_3riuyLij"],
            "round1_interim_eboot_sha256": l8["round1_interim_eboot_sha256"],
        } if l8["ok"] else None)

    # ---- P1 candidate pin / refs ----
    p1 = {}
    try:
        refs = {
            "origin/agent-2/p95": git(repo, "rev-parse", "origin/agent-2/p95"),
            "origin/agent-51/p93": git(repo, "rev-parse", "origin/agent-51/p93"),
            "candidate_parent": git(repo, "rev-parse", f"{CANDIDATE}^1"),
        }
        p1 = {
            "refs": refs,
            "p95_matches": refs["origin/agent-2/p95"] == CANDIDATE,
            "p93_matches": refs["origin/agent-51/p93"] == P93_HEAD,
            "parent_matches": refs["candidate_parent"] == CANDIDATE_PARENT,
            "p93_in_p95": git_ok(repo, "merge-base", "--is-ancestor", P93_HEAD, CANDIDATE),
            "candidate_in_audited_head": git_ok(repo, "merge-base", "--is-ancestor", CANDIDATE, "HEAD"),
            "audited_head": git(repo, "rev-parse", "HEAD"),
            "owner_report_mentions_candidate": "a520f1f1" in owner_text,
            "owner_report_mentions_pkg_sha": PKG_SHA in owner_text,
            "owner_report_mentions_pkg_bytes": "2,784,952,320" in owner_text,
        }
        p1["ok"] = all(p1[k] for k in (
            "p95_matches", "p93_matches", "parent_matches", "p93_in_p95",
            "candidate_in_audited_head", "owner_report_mentions_candidate",
            "owner_report_mentions_pkg_sha", "owner_report_mentions_pkg_bytes"))
    except Exception as exc:  # noqa: BLE001
        p1 = {"error": str(exc), "ok": False}
    chk("P1_candidate_pin_ancestry", p1.get("ok", False), p1)

    failed = [c["id"] for c in checks if not c["ok"]]
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "tool_version": VERSION,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": str(repo),
        "root": str(root),
        "owner_report": {
            "path": str(owner_report_path),
            "bytes": len(owner_bytes),
            "sha256": sha256_bytes(owner_bytes),
            "git_blob": git_blob_sha1(owner_bytes),
            "ref": owner_ref,
            "commit": o2.get("commit"),
            "commit_iso": owner_commit_iso,
        },
        "helper_report": {
            "ref": helper_ref,
            "commit": o3.get("commit"),
            "commit_iso": o3.get("commit_iso"),
            "report_rel": helper_report_rel,
            "report_bytes": o3.get("report_bytes"),
            "report_sha256": o3.get("report_sha256"),
            "report_git_blob": o3.get("report_git_blob"),
            "delta_seconds_vs_owner": o3.get("delta_seconds_vs_owner"),
        },
        "checks": checks,
        "findings": findings,
        "summary": {
            "checks_total": len(checks),
            "checks_passed": len(checks) - len(failed),
            "checks_failed": len(failed),
            "findings": len(findings),
            "contradictions": sum(1 for f in findings if f["severity"] in (
                "owner-report-factual-error", "report-claim-contradicted")),
            "mismatches_confirmed": sum(1 for f in findings if f["severity"] == "ledger-mismatch-confirmed"),
        },
        "failures": failed,
        "verdict": "PASS" if not failed else "FAIL",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="audit owner par13 report claims against git and tree artifacts")
    ap.add_argument("--repo", required=True)
    ap.add_argument("--root", default=None)
    ap.add_argument("--owner-report", required=True)
    ap.add_argument("--round1-evidence", default=None)
    ap.add_argument("--tag", default=TAG)
    ap.add_argument("--helper-ref", default="origin/agent-33/help-par13")
    ap.add_argument("--owner-ref", default="origin/agent-19/par13")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    try:
        report = audit(Path(args.repo), Path(args.owner_report),
                       Path(args.root) if args.root else None, tag=args.tag,
                       helper_ref=args.helper_ref, owner_ref=args.owner_ref,
                       round1_evidence=Path(args.round1_evidence) if args.round1_evidence else None)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"schema": SCHEMA, "tool": TOOL, "verdict": "ERROR", "error": str(exc)}))
        return 2
    text = json.dumps(report, indent=1)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    s = report["summary"]
    print(f"[owner-report-audit] {report['verdict']} checks={s['checks_total']} "
          f"passed={s['checks_passed']} failed={s['checks_failed']} findings={s['findings']} "
          f"contradictions={s['contradictions']} mismatches_confirmed={s['mismatches_confirmed']}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
