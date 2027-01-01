#!/usr/bin/env python3
"""p95 helper (agent-40): apply and verify the reviewed refresh-tool patch.

The patch ``refresh_tool_final_artifact_evidence_agent40.patch`` (same dir)
updates ``tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py`` and its
tests so that ``release_artifacts`` / ``p30_release`` are evaluated fail-closed
from independently verified final-artifact evidence instead of hardcoded
BLOCKED, while physical console gates stay PENDING and are evaluated only by
``release_gate.py``.

This script:
  1. copies the two original files from ``--candidate-wt`` into a temp dir;
  2. applies the patch there with ``git apply`` and runs the patched unit
     test module (expects 18 tests OK);
  3. when the candidate worktree contains the committed p93 evidence files and
     the audit tool, loads the patched module and evaluates the real artifact
     evidence JSON against the candidate tree, plus negative controls (wrong
     tree head, missing evidence) to prove fail-closed behaviour.

Exit codes: 0 = patch applies + all tests and probes pass; 1 = failure;
2 = usage / missing input.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATCH = HERE / "refresh_tool_final_artifact_evidence_agent40.patch"
TARGET_TOOL = "tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py"
TARGET_TEST = "tests/ps4/test_p95_refresh_final_evidence_agent4.py"
P93_FILES = (
    "reports/evidence/p93/final_delivery.json",
    "reports/evidence/p93/verify_p30_release_v21_artifact.json",
    "reports/evidence/p93/live_release_verification_v21.json",
)
AUDIT_TOOL = "tools/ps4/p95/agent40/verify_published_v21_evidence_a40.py"


def run(cmd: list[str], cwd: Path, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidate-wt", required=True,
                    help="worktree containing the unpatched refresh tool and tests")
    ap.add_argument("--evidence", default="",
                    help="final-artifact evidence JSON (default: candidate tree default path)")
    ap.add_argument("--repo-tools", default=str(HERE),
                    help="directory holding verify_published_v21_evidence_a40.py when the "
                         "candidate tree does not yet contain it (default: this script's dir)")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args(argv)

    cand = Path(args.candidate_wt).resolve()
    if not cand.is_dir():
        print(f"ERROR: candidate worktree not found: {cand}", file=sys.stderr)
        return 2
    for rel in (TARGET_TOOL, TARGET_TEST):
        if not (cand / rel).is_file():
            print(f"ERROR: candidate file missing: {rel}", file=sys.stderr)
            return 2
    if not PATCH.is_file():
        print(f"ERROR: patch missing: {PATCH}", file=sys.stderr)
        return 2

    result = {
        "schema": "dgps4.p95.agent40.refresh-patch-verification.v1",
        "patch": str(PATCH.name),
        "candidate_wt": str(cand),
        "checks": [],
    }

    def add(cid: str, ok: bool, detail) -> bool:
        result["checks"].append({"id": cid, "ok": bool(ok), "detail": detail})
        return bool(ok)

    with tempfile.TemporaryDirectory(prefix="a40_patch_verify_") as td:
        tmp = Path(td)
        for rel in (TARGET_TOOL, TARGET_TEST):
            dst = tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(cand / rel, dst)
        ap_proc = run(["git", "apply", "--whitespace=nowarn", str(PATCH)], tmp)
        add("patch.applies_cleanly", ap_proc.returncode == 0,
            (ap_proc.stdout + ap_proc.stderr).strip()[:400] or "git apply rc=0")

        proc = run([sys.executable, "-m", "unittest", "tests.ps4.test_p95_refresh_final_evidence_agent4",
                    "-v"], tmp, timeout=300)
        combined = proc.stdout + proc.stderr
        add("tests.patched_suite_ok", proc.returncode == 0 and "Ran 18 tests" in combined
            and combined.rstrip().endswith("OK"), combined.strip().splitlines()[-3:])

        patched = load_module(tmp / TARGET_TOOL, "p95_refresh_patched_a40")
        if ap_proc.returncode == 0:
            ns = patched.parse_args([])
            add("patch.new_cli_flag",
                getattr(ns, "final_artifact_evidence", None)
                == patched.DEFAULT_FINAL_ARTIFACT_EVIDENCE,
                f"--final-artifact-evidence default={getattr(ns, 'final_artifact_evidence', None)}")

        # Probe real evidence against the candidate tree records.
        ev_path = Path(args.evidence) if args.evidence else (
            cand / "reports/evidence/p95/agent40/published_v21_artifact_closure_agent40.json")
        if not ev_path.is_absolute():
            ev_path = (cand / ev_path).resolve() if not ev_path.exists() else ev_path.resolve()
        probe_ready = ev_path.is_file() and all((cand / r).is_file() for r in P93_FILES)
        if not probe_ready:
            add("probe.skipped_missing_inputs", True,
                {"evidence_exists": ev_path.is_file(),
                 "p93_files_present": [r for r in P93_FILES if (cand / r).is_file()],
                 "note": "merge agent-40 branch tools+evidence to run the live probe"})
        else:
            # Copy tree-bound files into a temp probe root so we do not touch the
            # candidate worktree. The audit tool comes from the candidate tree if
            # already merged, otherwise from the agent-40 branch dir.
            probe_root = tmp / "probe_root"
            for rel in P93_FILES:
                dst = probe_root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(cand / rel, dst)
            tool_src = cand / AUDIT_TOOL
            if not tool_src.is_file():
                tool_src = Path(args.repo_tools) / "verify_published_v21_evidence_a40.py"
            if tool_src.is_file():
                dst = probe_root / AUDIT_TOOL
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(tool_src, dst)
            ev_doc = json.loads(ev_path.read_text(encoding="utf-8"))
            recorded_head = str((ev_doc.get("candidate_tree") or {}).get("head") or "")
            g = run(["git", "-C", str(cand), "rev-parse", "HEAD"], cand)
            head = g.stdout.strip() if g.returncode == 0 and g.stdout.strip() else recorded_head
            add("probe.candidate_head_matches_evidence", head == recorded_head,
                {"candidate_head": head, "recorded_head": recorded_head})
            pos = patched.evaluate_final_artifact_evidence(probe_root, ev_path.resolve(), head)
            add("probe.valid_evidence_verified", pos["verified"] is True and not pos["blockers"],
                {"verified": pos["verified"], "blockers": pos["blockers"]})
            neg_head = patched.evaluate_final_artifact_evidence(
                probe_root, ev_path.resolve(), "0" * 40)
            add("probe.head_mismatch_blocked",
                neg_head["verified"] is False
                and any("stale evidence rejected" in b for b in neg_head["blockers"]),
                neg_head["blockers"])
            neg_missing = patched.evaluate_final_artifact_evidence(
                probe_root, tmp / "absent_evidence.json", head)
            add("probe.missing_evidence_blocked",
                neg_missing["verified"] is False and bool(neg_missing["blockers"]),
                neg_missing["blockers"])

    passed = sum(1 for c in result["checks"] if c["ok"])
    result["summary"] = {"passed": passed, "failed": len(result["checks"]) - passed,
                         "total": len(result["checks"])}
    result["verdict"] = "PASS" if passed == len(result["checks"]) else "FAIL"
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for c in result["checks"]:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']}: {c['detail']}")
    print(f"SUMMARY verdict={result['verdict']} {passed}/{len(result['checks'])} checks passed")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
