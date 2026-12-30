#!/usr/bin/env python3
"""Agent-27 p95 helper: real-artifact negative controls for the final release gate.

Runs independent fail-closed controls on clean baseline/candidate git worktrees
created from the given repository clone:

1. positive control: clean p85 baseline worktree + fresh gate rerun + committed
   p85 report must PASS the hardened independent verifier with
   ``--require-fresh-evidence``;
2. stale-evidence control: candidate base reusing the p85 bundle without
   refresh must FAIL ``evidence_fresh_vs_current_tree``;
3. forged-tree.head bypass control: editing only ``final_verdict.json``'s
   ``tree.head`` to the candidate tip (stale p85 bundle reused) must PASS the
   pre-hardening verifier @03974a50 (real bypass reproduced) and FAIL the
   hardened verifier on ``evidence_committed_at_or_after_verdict_head``;
4. tampered evidence bytes on the baseline bundle must FAIL manifest hash and
   verdict evidence-integrity checks;
5. forged RELEASE_READY verdict + console PASS rows on the baseline bundle
   (without a verified on-disk console run dir) must FAIL status/console/signoff
   truth checks;
6. unbacked PASS row injected into the baseline sign-off table must FAIL
   sign-off truth checks.

The tool never edits the repo working tree, only disposable ``git worktree``
checkouts under ``--work-root`` (removed afterwards) and temporary copies.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "dgps4.p95.negative-controls.v1"
TOOL_ID = "tools/ps4/release_gate/p95_negative_controls_agent27.py"
DEFAULT_BASELINE = "f32138b4f01e1ce838db38ff289ba395c95d1103"  # agent-2/p85 final verdict commit
DEFAULT_CANDIDATE = "4440179280568a1768b338911d043c0b0d7c4d22"  # candidate base (a4/help-p95)
OLD_VERIFIER_COMMIT = "03974a50e07fe42ea550bbd1ee60119d69943e8d"
VERIFIER_REL = "tools/ps4/release_gate/verify_p95_bundle_agent27.py"
VERIFIER_TEST_REL = "tools/ps4/release_gate/test_verify_p95_bundle_agent27.py"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, cwd=None, timeout=600):
    proc = subprocess.run(
        [str(c) for c in cmd], cwd=str(cwd) if cwd else None,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def git(repo: Path, *args, check=True):
    rc, out, err = run(["git", "-C", str(repo), *args])
    if check and rc != 0:
        raise RuntimeError(f"git {' '.join(args)} failed ({rc}): {err.strip() or out.strip()}")
    return rc, out.strip(), err.strip()


def worktree_add(repo: Path, path: Path, commit: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    rc, out, err = run(["git", "-C", str(repo), "worktree", "add", "--detach", str(path), commit])
    if rc != 0:
        raise RuntimeError(f"worktree add {commit} failed: {err.strip() or out.strip()}")


def worktree_remove(repo: Path, path: Path):
    run(["git", "-C", str(repo), "worktree", "remove", "--force", str(path)], timeout=120)
    shutil.rmtree(path, ignore_errors=True)


def run_gate(wt: Path, out_json: Path, label: str):
    gate = wt / "tools/ps4/release_gate/release_gate.py"
    rc, out, err = run([
        sys.executable, str(gate), "--root", str(wt),
        "--evidence-dir", str(wt / "analysis/release_gate/final"),
        "--tree-label", label, "--json-out", str(out_json), "--quiet",
    ], timeout=600)
    doc = json.loads(out_json.read_text(encoding="utf-8")) if out_json.is_file() else None
    return {"exit_code": rc, "verdict_path": str(out_json),
            "verdict_sha256": sha256_file(out_json) if out_json.is_file() else None,
            "tree_head": (doc or {}).get("tree", {}).get("head"),
            "verdict_status": (doc or {}).get("verdict", {}).get("status"),
            "blockers": len((doc or {}).get("verdict", {}).get("blockers") or [])}


def run_verifier(verifier: Path, wt: Path, out_json: Path, *, expect_head=None,
                 fresh_verdict=None, require_fresh=True, report=None, observed_exit=2,
                 timeout=300):
    cmd = [sys.executable, str(verifier), "--root", str(wt),
           "--observed-exit", str(observed_exit), "--json-out", str(out_json), "--quiet"]
    if expect_head:
        cmd += ["--expect-head", expect_head]
    if fresh_verdict:
        cmd += ["--fresh-verdict", str(fresh_verdict)]
    if require_fresh:
        cmd += ["--require-fresh-evidence"]
    if report:
        cmd += ["--report", str(report)]
    rc, out, err = run(cmd, timeout=timeout)
    doc = json.loads(out_json.read_text(encoding="utf-8")) if out_json.is_file() else {}
    return {
        "exit_code": rc,
        "overall_pass": doc.get("overall_pass"),
        "passed_count": doc.get("passed_count"),
        "failed_count": doc.get("failed_count"),
        "failure_ids": sorted({f.get("id") for f in doc.get("failures", [])}),
        "failures": [{"id": f.get("id"), "detail": str(f.get("detail", ""))[:400]}
                     for f in doc.get("failures", [])],
        "fresh_ok": doc.get("summary", {}).get("evidence_freshness", {}).get("ok"),
        "disallowed_changes": len(doc.get("summary", {}).get("evidence_freshness", {}).get("disallowed_changes", [])),
        "provenance_ok": doc.get("summary", {}).get("evidence_provenance", {}).get("ok"),
        "stale_anchor_files": [e.get("path") for e in
                               doc.get("summary", {}).get("evidence_provenance", {}).get("stale_anchor_files", [])],
        "json": str(out_json),
        "stderr": err[-400:] if rc not in (0, 1) else "",
    }


def copy_bundle_subset(src: Path, dst: Path):
    """Copy only the files needed for structural verifier controls."""
    (dst / "analysis/release_gate").mkdir(parents=True, exist_ok=True)
    shutil.copytree(src / "analysis/release_gate/final", dst / "analysis/release_gate/final")
    shutil.copy2(src / "analysis/release_gate/final_verdict.json",
                 dst / "analysis/release_gate/final_verdict.json")
    (dst / "docs/ps4").mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "docs/ps4/release_signoff.md", dst / "docs/ps4/release_signoff.md")
    rp = src / "reports/tasks/p85.md"
    if rp.is_file():
        (dst / "reports/tasks").mkdir(parents=True, exist_ok=True)
        shutil.copy2(rp, dst / "reports/tasks/p85.md")


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def control_result(cid, description, expectation, observed, control_passed, extra=None):
    res = {
        "id": cid,
        "description": description,
        "expectation": expectation,
        "control_passed": bool(control_passed),
        "observed": observed,
    }
    if extra:
        res.update(extra)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="project git clone used to create temp worktrees")
    ap.add_argument("--baseline-commit", default=DEFAULT_BASELINE)
    ap.add_argument("--candidate-commit", default=DEFAULT_CANDIDATE)
    ap.add_argument("--old-verifier-commit", default=OLD_VERIFIER_COMMIT)
    ap.add_argument("--work-root", default=None,
                    help="directory for temporary worktrees (default: OS temp dir)")
    ap.add_argument("--json-out", default=None, help="write controls result JSON here")
    ap.add_argument("--keep-worktrees", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    verifier = repo / VERIFIER_REL
    if not verifier.is_file():
        print(f"missing hardened verifier: {verifier}", file=sys.stderr)
        return 2
    for commit in (args.baseline_commit, args.candidate_commit, args.old_verifier_commit):
        rc, _, _ = git(repo, "cat-file", "-e", commit + "^{commit}", check=False)
        if rc != 0:
            git(repo, "fetch", "--no-tags", "origin", commit, check=False)
            rc, _, err = git(repo, "cat-file", "-e", commit + "^{commit}", check=False)
            if rc != 0:
                print(f"missing commit {commit} in {repo}: {err}", file=sys.stderr)
                return 2

    if args.work_root:
        work_root = Path(args.work_root).resolve()
        work_root.mkdir(parents=True, exist_ok=True)
        cleanup_root = False
    else:
        work_root = Path(tempfile.mkdtemp(prefix="p95_nc_agent27_"))
        cleanup_root = True

    controls = []
    try:
        # ---- worktrees ----------------------------------------------------
        wt_base = work_root / "wt-base"
        wt_cand = work_root / "wt-cand"
        wt_forged = work_root / "wt-forged"
        for p in (wt_base, wt_cand, wt_forged):
            if p.exists():
                worktree_remove(repo, p)
        for name in ("tamper_bytes", "tamper_rewrite", "tamper_ready", "tamper_signoff_row"):
            shutil.rmtree(work_root / name, ignore_errors=True)
        worktree_add(repo, wt_base, args.baseline_commit)
        worktree_add(repo, wt_cand, args.candidate_commit)
        worktree_add(repo, wt_forged, args.candidate_commit)

        # old verifier @03974a50 extracted for the bypass comparison
        old_verifier = work_root / "verify_p95_bundle_agent27_at_03974a50.py"
        rc, out, err = run(["git", "-C", str(repo), "show",
                            f"{args.old_verifier_commit}:{VERIFIER_REL}"])
        if rc != 0:
            raise RuntimeError(f"cannot extract old verifier: {err or out}")
        old_verifier.write_text(out, encoding="utf-8", newline="\n")

        # ---- 1. positive control: clean p85 baseline ----------------------
        fresh_base = work_root / "fresh_base.json"
        gate_base = run_gate(wt_base, fresh_base, "agent-27 nc positive baseline")
        obs = run_verifier(verifier, wt_base, work_root / "verify_base.json",
                           expect_head=args.baseline_commit, fresh_verdict=fresh_base,
                           require_fresh=True, report=wt_base / "reports/tasks/p85.md")
        ok = (gate_base["exit_code"] == 2 and obs["exit_code"] == 0
              and obs["overall_pass"] is True and obs["failed_count"] == 0
              and obs["fresh_ok"] is True and obs["provenance_ok"] is True)
        controls.append(control_result(
            "positive_baseline_p85", "clean p85 baseline + fresh gate rerun + committed p85 report "
            "must PASS hardened verifier with --require-fresh-evidence",
            "gate exit 2 BLOCKED; verifier exit 0 all checks PASS; freshness+provenance ok",
            {"gate": gate_base, "verifier": obs}, ok))

        # ---- 2. stale p85 bundle reused on candidate (no forgery) ---------
        fresh_cand = work_root / "fresh_cand.json"
        gate_cand = run_gate(wt_cand, fresh_cand, "agent-27 nc candidate stale bundle")
        obs = run_verifier(verifier, wt_cand, work_root / "verify_cand_stale.json",
                           expect_head=args.candidate_commit, fresh_verdict=fresh_cand,
                           require_fresh=True)
        ok = (gate_cand["exit_code"] == 2 and obs["exit_code"] == 1
              and obs["overall_pass"] is False
              and "evidence_fresh_vs_current_tree" in obs["failure_ids"]
              and obs["disallowed_changes"] > 0)
        controls.append(control_result(
            "stale_bundle_on_candidate", "candidate base reusing the committed p85 bundle without "
            "refresh must FAIL freshness check", 
            "verifier exit 1; evidence_fresh_vs_current_tree FAIL; disallowed_changes>0",
            {"gate": gate_cand, "verifier": obs}, ok))

        # ---- 3. forged tree.head bypass (old verifier passes, new fails) --
        vp = wt_forged / "analysis/release_gate/final_verdict.json"
        vdoc = load_json(vp)
        vdoc["tree"]["head"] = args.candidate_commit
        vdoc["tree"]["branch"] = "agent-27/negative-control-forged-head"
        vdoc["tree"]["label"] = "agent-27 negative control: forged tree.head on stale p85 bundle"
        write_json(vp, vdoc)
        git(wt_forged, "-c", "user.name=agent-27 negative control",
            "-c", "user.email=agent-27@fleet.invalid", "add", "-A")
        git(wt_forged, "-c", "user.name=agent-27 negative control",
            "-c", "user.email=agent-27@fleet.invalid", "commit", "-q", "-m",
            "negative control: forge verdict tree.head only (stale p85 bundle reused)")
        _, forged_tip, _ = git(wt_forged, "rev-parse", "HEAD")
        fresh_forged = work_root / "fresh_forged.json"
        gate_forged = run_gate(wt_forged, fresh_forged, "agent-27 nc forged head rerun")
        # old verifier @03974a50: bypass expected to pass
        obs_old = run_verifier(old_verifier, wt_forged, work_root / "verify_forged_old.json",
                               expect_head=forged_tip, fresh_verdict=fresh_forged,
                               require_fresh=True)
        bypass_reproduced = (gate_forged["exit_code"] == 2 and obs_old["exit_code"] == 0
                             and obs_old["overall_pass"] is True and obs_old["fresh_ok"] is True)
        controls.append(control_result(
            "forged_head_bypass_old_verifier_03974a50",
            "negative control: forged verdict tree.head + stale p85 bundle evades the "
            "pre-hardening verifier @03974a50 freshness check",
            "old verifier exit 0 overall_pass=true (BYPASS REPRODUCED; regression control)",
            {"gate": gate_forged, "forged_tip": forged_tip, "verifier": obs_old},
            bypass_reproduced))
        # hardened verifier: bypass closed
        obs_new = run_verifier(verifier, wt_forged, work_root / "verify_forged_new.json",
                               expect_head=forged_tip, fresh_verdict=fresh_forged,
                               require_fresh=True)
        ok = (gate_forged["exit_code"] == 2 and obs_new["exit_code"] == 1
              and obs_new["overall_pass"] is False
              and "evidence_committed_at_or_after_verdict_head" in obs_new["failure_ids"]
              and "evidence_fresh_vs_current_tree" not in obs_new["failure_ids"]
              and obs_new["fresh_ok"] is True and obs_new["provenance_ok"] is False
              and sorted(obs_new["stale_anchor_files"]) == ["components.json", "evidence_manifest.json"])
        controls.append(control_result(
            "forged_head_closed_by_hardened_verifier",
            "negative control: same forged worktree must FAIL closed on commit provenance",
            "verifier exit 1; evidence_fresh_vs_current_tree PASS; "
            "evidence_committed_at_or_after_verdict_head FAIL; stale anchors components.json+evidence_manifest.json",
            {"gate": gate_forged, "forged_tip": forged_tip, "verifier": obs_new}, ok))

        # ---- 4. tampered evidence bytes on baseline bundle ----------------
        t_bytes = work_root / "tamper_bytes"
        copy_bundle_subset(wt_base, t_bytes)
        ev_file = t_bytes / "analysis/release_gate/final/host_build_ctest.json"
        ev_file.write_bytes(ev_file.read_bytes() + b" ")
        obs = run_verifier(verifier, t_bytes, work_root / "verify_tamper_bytes.json",
                           require_fresh=False)
        want = {"manifest_files_bytes_match", "manifest_files_sha256_match"}
        ok = (obs["exit_code"] == 1 and obs["overall_pass"] is False
              and want.issubset(set(obs["failure_ids"])))
        controls.append(control_result(
            "tampered_evidence_bytes", "one byte appended to host_build_ctest.json on a copy of the "
            "baseline bundle must FAIL manifest bytes/sha256 and evidence anchoring checks",
            f"verifier exit 1; failures include {sorted(want)}", {"verifier": obs}, ok))

        # ---- 4b. tampered leaf + rewritten manifest entry (verdict binding) ----
        t_rewrite = work_root / "tamper_rewrite"
        copy_bundle_subset(wt_base, t_rewrite)
        ev_file = t_rewrite / "analysis/release_gate/final/host_build_ctest.json"
        ev_file.write_bytes(ev_file.read_bytes() + b" ")
        man_path = t_rewrite / "analysis/release_gate/final/evidence_manifest.json"
        man = load_json(man_path)
        new_bytes = ev_file.stat().st_size
        new_sha = sha256_file(ev_file)
        for entry in man["files"]:
            if entry.get("path") == "host_build_ctest.json":
                entry["bytes"] = new_bytes
                entry["sha256"] = new_sha
        write_json(man_path, man)
        obs = run_verifier(verifier, t_rewrite, work_root / "verify_tamper_rewrite.json",
                           require_fresh=False)
        ok = (obs["exit_code"] == 1 and obs["overall_pass"] is False
              and "verdict_evidence_integrity_binding" in obs["failure_ids"]
              and "manifest_files_sha256_match" not in obs["failure_ids"])
        controls.append(control_result(
            "tampered_evidence_rehashed_manifest", "tampering a leaf evidence file AND rewriting its "
            "manifest entry (so manifest-vs-leaf checks pass) must FAIL the verdict's pinned "
            "manifest/components SHA-256 binding",
            "verifier exit 1; verdict_evidence_integrity_binding in failures; "
            "manifest_files_sha256_match not in failures",
            {"verifier": obs}, ok))

        # ---- 5. forged RELEASE_READY verdict on baseline bundle -----------
        t_ready = work_root / "tamper_ready"
        copy_bundle_subset(wt_base, t_ready)
        vp = t_ready / "analysis/release_gate/final_verdict.json"
        vdoc = load_json(vp)
        vroot = vdoc["verdict"]
        vroot["status"] = "RELEASE_READY"
        vroot["exit_code"] = 0
        vroot["release_ready"] = True
        vroot["host_checks_passed"] = True
        vroot["blockers"] = []
        vroot["console_pending"] = []
        for comp in vdoc["components"]:
            comp["status"] = "PASS"
            comp["blockers"] = []
            if comp.get("id") == "evidence_integrity":
                comp["details"] = dict(comp.get("details") or {}, anchored=True)
        cg = vdoc["console_gates"]
        cg["status"] = "PASS"
        cg["gates_pass"], cg["gates_pending"], cg["gates_fail"] = 12, 0, 0
        for row in cg["rows"]:
            row["status"] = "PASS"
        cg["record_complete"] = True
        cg["record_placeholder_fields"] = []
        cg["record_missing_fields"] = []
        cg["run_dir_verified"] = True
        cg["run_dir"] = {"run_dir": "C:/nonexistent-console-run", "provided": True, "ok": True,
                         "manifest_checked": 12, "manifest_sha256": "f" * 64,
                         "run_id": "forged-run", "overall": "pass",
                         "summary": {"pass": 10, "fail": 0, "pending": 0, "total": 10},
                         "record_complete": True, "errors": [], "hardening_notes": []}
        write_json(vp, vdoc)
        obs = run_verifier(verifier, t_ready, work_root / "verify_forged_ready.json",
                           require_fresh=False)
        want = {"verdict_status_exit_truthful", "verdict_pass_rows_backed",
                "verdict_console_status_consistent", "verdict_console_run_dir_verified_consistent",
                "signoff_table_matches_verdict"}
        ok = (obs["exit_code"] == 1 and obs["overall_pass"] is False
              and want.issubset(set(obs["failure_ids"])))
        controls.append(control_result(
            "forged_release_ready_verdict", "forged RELEASE_READY verdict (all components/gates "
            "flipped PASS, no real console run dir) on a copy of the baseline bundle must FAIL closed",
            f"verifier exit 1; failures include {sorted(want)}",
            {"verifier": obs}, ok))

        # ---- 6. unbacked console PASS row in baseline sign-off -----------
        t_row = work_root / "tamper_signoff_row"
        copy_bundle_subset(wt_base, t_row)
        sp = t_row / "docs/ps4/release_signoff.md"
        text = sp.read_text(encoding="utf-8")
        idx = text.find("| PENDING |")
        if idx < 0:
            raise RuntimeError("baseline signoff has no PENDING row to tamper")
        sp.write_text(text[:idx] + "| PASS |" + text[idx + len("| PENDING |"):],
                      encoding="utf-8", newline="\n")
        obs = run_verifier(verifier, t_row, work_root / "verify_signoff_row.json",
                           require_fresh=False)
        ok = (obs["exit_code"] == 1 and obs["overall_pass"] is False
              and "signoff_sha_matches_verdict_inputs" in obs["failure_ids"]
              and any(x in obs["failure_ids"] for x in
                      ("signoff_table_matches_verdict", "signoff_no_unbacked_pass",
                       "verdict_console_gate_rows")))
        controls.append(control_result(
            "injected_unbacked_signoff_pass", "injecting one console PASS row into a copy of the "
            "baseline sign-off table must FAIL sign-off hash/table/backing checks",
            "verifier exit 1; signoff_sha_matches_verdict_inputs plus sign-off/verdict row mismatch",
            {"verifier": obs}, ok))

    finally:
        if not args.keep_worktrees:
            for p in (work_root / "wt-base", work_root / "wt-cand", work_root / "wt-forged"):
                if p.exists():
                    worktree_remove(repo, p)
            if cleanup_root:
                shutil.rmtree(work_root, ignore_errors=True)

    passed = sum(1 for c in controls if c["control_passed"])
    result = {
        "schema": SCHEMA,
        "tool": TOOL_ID,
        "repo": str(repo),
        "baseline_commit": args.baseline_commit,
        "candidate_commit": args.candidate_commit,
        "old_verifier_commit": args.old_verifier_commit,
        "hardened_verifier_sha256": sha256_file(verifier),
        "hardened_verifier_tests_sha256": sha256_file(repo / VERIFIER_TEST_REL)
        if (repo / VERIFIER_TEST_REL).is_file() else None,
        "control_count": len(controls),
        "controls_passed": passed,
        "controls_failed": len(controls) - passed,
        "all_controls_passed": passed == len(controls) and len(controls) > 0,
        "controls": controls,
    }
    if args.json_out:
        write_json(Path(args.json_out), result)
    print(f"NEGATIVE CONTROLS: {passed}/{len(controls)} controls behaved as expected")
    for c in controls:
        mark = "PASS" if c["control_passed"] else "FAIL"
        print(f"  {mark} {c['id']}: exit={c['observed']['verifier']['exit_code']} "
              f"overall={c['observed']['verifier']['overall_pass']} "
              f"failures={c['observed']['verifier']['failure_ids']}")
    return 0 if result["all_controls_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
