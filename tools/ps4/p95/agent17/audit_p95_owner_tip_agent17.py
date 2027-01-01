#!/usr/bin/env python3
"""Agent-17 p95 audit of owner tip 2c594d42 (agent-2/p95).

Fail-closed truth audit of the owner's committed "refreshed" release-gate
bundle vs the committed final_verdict.json, report claims, p93 final
integration state and canonical PKG evidence pins.

Only reads files in the repo; emits a JSON verdict. No placeholders.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

STALE_P85_VERDICT_SHA = "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304"
STALE_P85_TREE = "df88f5dd0d5d06f03e421d0278679261cf76d727"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def git(repo: Path, *args: str) -> tuple[int, str]:
    p = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()
    repo = Path(args.repo_root).resolve()
    bundle = repo / "analysis" / "release_gate" / "final"
    out: dict = {"schema": "dgps4.p95.agent17.owner_tip_audit.v1", "repo_root": str(repo), "checks": []}

    def check(cid: str, ok: bool, detail: str):
        out["checks"].append({"id": cid, "ok": bool(ok), "detail": detail})
        return ok

    rc, head = git(repo, "rev-parse", "HEAD")
    out["head"] = head
    rc, branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    out["branch"] = branch

    # 1. evidence manifest hashes (paths are relative to bundle dir)
    manifest_path = bundle / "evidence_manifest.json"
    manifest = load(manifest_path)
    files = manifest.get("files", [])
    mismatches, missing = [], []
    for f in files:
        p = bundle / f["path"]
        if not p.is_file():
            missing.append(f["path"])
        elif sha256(p) != f["sha256"]:
            mismatches.append(f["path"])
    check("evidence_manifest.count", len(files) == manifest.get("file_count") == 44,
          f"file_count={manifest.get('file_count')} files={len(files)}")
    check("evidence_manifest.hashes", not mismatches and not missing,
          f"mismatches={len(mismatches)} missing={len(missing)}")

    # 2. refreshed components.json
    comp = load(bundle / "components.json")
    comps = comp.get("components", [])
    blockers = sum(len(c.get("blockers", [])) for c in comps)
    status_counts: dict[str, int] = {}
    for c in comps:
        status_counts[c.get("status", "?")] = status_counts.get(c.get("status", "?"), 0) + 1
    out["components_summary"] = {
        "generated_utc": comp.get("generated_utc"),
        "tree_label": comp.get("tree_label"),
        "candidate_tree": comp.get("candidate_tree"),
        "status_counts": status_counts,
        "blockers": blockers,
        "statuses": {c["id"]: c["status"] for c in comps},
    }
    check("components.refreshed_not_p85", comp.get("generated_utc", "").startswith("2027-01-01"), str(comp.get("generated_utc")))
    check("components.candidate_head_4bf6eace",
          (comp.get("candidate_tree") or {}).get("head", "").startswith("4bf6eace"), str(comp.get("candidate_tree")))
    check("components.blockers_19", blockers == 19, f"blockers={blockers} status_counts={status_counts}")

    # 3. final_verdict.json truth
    verdict_path = repo / "analysis" / "release_gate" / "final_verdict.json"
    verdict_sha = sha256(verdict_path)
    v = load(verdict_path)
    vblock = len((v.get("verdict") or {}).get("blockers", []))
    vtree = (v.get("tree") or {}).get("head")
    out["committed_final_verdict"] = {
        "sha256": verdict_sha,
        "generated_utc": v.get("generated_utc"),
        "tree_head": vtree,
        "branch": (v.get("tree") or {}).get("branch"),
        "status": (v.get("verdict") or {}).get("status"),
        "exit_code": (v.get("verdict") or {}).get("exit_code"),
        "blockers": vblock,
        "components": {c["id"]: c["status"] for c in v.get("components", [])},
    }
    check("final_verdict.not_stale_p85_sha", verdict_sha != STALE_P85_VERDICT_SHA, verdict_sha)
    check("final_verdict.tree_not_p85", vtree != STALE_P85_TREE, f"tree={vtree}")
    check("final_verdict.matches_components_head",
          bool(vtree) and bool((comp.get("candidate_tree") or {}).get("head")) and vtree == comp["candidate_tree"]["head"],
          f"verdict_tree={vtree} components_tree={(comp.get('candidate_tree') or {}).get('head')}")
    check("final_verdict.blockers_match_components", vblock == blockers, f"verdict={vblock} components={blockers}")

    # 4. report claims
    report = (repo / "reports" / "tasks" / "p95.md").read_text(encoding="utf-8")
    has_gate_section = ("Gate results" in report or "gate-results" in report or "## Gate" in report)
    check("report.claims_refreshed_final_verdict", "final_verdict.json` refreshed" in report or "final_verdict.json refreshed" in report,
          "claims analysis/release_gate/final_verdict.json refreshed")
    check("report.gate_results_section_present", has_gate_section,
          "report says gate-results section appended below after refresh; section present=" + str(has_gate_section))

    # 5. p93 final integration absent on owner tip
    p93_present = (repo / "reports" / "tasks" / "p93.md").is_file()
    meta_present = (repo / "reports" / "evidence" / "p93" / "release_metadata" / "SHA256SUMS.txt").is_file()
    verifier = (repo / "tools" / "ps4" / "release_gate" / "verify_p30_release.py").read_text(encoding="utf-8", errors="replace")
    has_single_mode = "SINGLE_RELEASE_SCHEMA" in verifier
    out["p93_integration"] = {"p93_report_present": p93_present, "release_metadata_present": meta_present,
                              "verifier_single_file_mode": has_single_mode}
    check("p93.integrated_on_owner_tip", p93_present and meta_present and has_single_mode,
          f"p93.md={p93_present} release_metadata={meta_present} verifier_single_mode={has_single_mode}")

    # 6. owner p95_owner evidence pins (README table)
    owner = repo / "analysis" / "release_gate" / "p95_owner"
    pins = {
        "official_verify.json": "b9141771c9d494b8f66848c7e7d7b2fe6a10622fdf0548821a6ea42bb264d593",
        "bootslice_positive.json": "c455c0cf8f8d4ca2c5c305f0515d7bac7c7f947c924f7ca19e77a889a0d058ff",
        "bootslice_negative.txt": "8fdfd190e247357f77f5f56a58dbc7b5bc08812399bbc28b87861fd0fad37357",
    }
    pin_ok = {k: (owner / k).is_file() and sha256(owner / k) == v for k, v in pins.items()}
    check("p95_owner.evidence_pins", all(pin_ok.values()), json.dumps(pin_ok))

    # 7. actual final gate evidence values recorded by owner refresh
    hb = load(bundle / "host_build_ctest.json")
    out["owner_refresh_host"] = {
        "build_rc": (hb.get("build") or {}).get("rc"),
        "build_steps": (hb.get("build") or {}).get("steps"),
        "ctest_rc": (hb.get("ctest") or {}).get("rc"),
        "ctest_passed": (hb.get("ctest") or {}).get("passed"),
        "ctest_total": (hb.get("ctest") or {}).get("total"),
        "p34_python": {k: v for k, v in ((hb.get("python_tests") or {}).get("p34_python_tests") or {}).items() if k != "tail"},
        "validate_repo_quick": hb.get("validate_repo_quick"),
    }
    check("host.ctest_198", (hb.get("ctest") or {}).get("passed") == 198 and (hb.get("ctest") or {}).get("total") == 198,
          f"passed={((hb.get('ctest') or {}).get('passed'))}/{(hb.get('ctest') or {}).get('total')}")
    vul = hb.get("validate_repo_quick") or {}
    check("host.validate_repo_zero_failures", vul.get("failed") == 0, f"failed={vul.get('failed')} ids={vul.get('failed_ids')}")

    out["ok"] = all(c["ok"] for c in out["checks"])
    out["failed_checks"] = [c["id"] for c in out["checks"] if not c["ok"]]
    print(f"P95_AGENT17_OWNER_AUDIT checks={sum(1 for c in out['checks'] if c['ok'])}/{len(out['checks'])} ok={out['ok']}")
    for c in out["checks"]:
        if not c["ok"]:
            print(f"  FAIL {c['id']}: {c['detail']}")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
