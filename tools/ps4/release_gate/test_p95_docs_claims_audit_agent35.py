#!/usr/bin/env python3
"""Tests for p95_docs_claims_audit_agent35.py (agent-35 p95 helper).

Run: python -X utf8 tools/ps4/release_gate/test_p95_docs_claims_audit_agent35.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import p95_docs_claims_audit_agent35 as tool  # noqa: E402

SIGNOFF_PENDING = """# signoff

## Current status (reconciled 2026-12-30T17:15Z, task `p94`)

### Gates

| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |
| --- | --- | --- | --- | --- |
""" + "\n".join(
    f"| {i} | Gate {i} (`g{i}`) | PENDING | evidence | - |" for i in range(1, 13)
) + "\n\n| Signed off by | `<operator / integrator>` |\n"

SIGNOFF_ALL_PASS = """# signoff

## Current status (reconciled 2026-12-30T17:15Z, task `p94`)

| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |
| --- | --- | --- | --- | --- |
""" + "\n".join(
    f"| {i} | Gate {i} (`g{i}`) | PASS | evidence | {'a' * 64} |" for i in range(1, 13)
) + "\n"


def git(cwd: Path, *args: str) -> str:
    res = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return res.stdout.strip()


def init_repo(path: Path) -> str:
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q")
    git(path, "config", "user.name", "test")
    git(path, "config", "user.email", "test@example.invalid")
    return path


def commit_all(path: Path, msg: str = "fixture") -> str:
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", msg)
    return git(path, "rev-parse", "HEAD")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def blocked_verdict(head: str, components: dict | None = None) -> dict:
    comps = components or {
        "evidence_integrity": "PASS", "host_build_tests": "PASS", "no_placeholder": "FAIL",
        "parity_original": "BLOCKED", "p28_runtime": "BLOCKED", "release_artifacts": "BLOCKED",
        "p30_release": "BLOCKED", "docs_claims": "BLOCKED",
    }
    return {
        "schema": "dgps4.p85.release-gate-verdict.v1",
        "generated_utc": "2026-12-30T18:40:00Z",
        "tree": {"head": head, "branch": "test", "dirty": False},
        "components": [{"id": k, "status": v} for k, v in comps.items()],
        "console_gates": {"status": "PENDING", "gates_pass": 0, "gates_pending": 12, "gates_fail": 0},
        "verdict": {"status": "BLOCKED", "exit_code": 2, "release_ready": False,
                    "host_checks_passed": False, "blockers": ["[no_placeholder] findings"]},
    }


def injected_live(blockers: int = 44, verified_passes: int = 0, truth_errors: int = 0,
                  stale_medium: int = 0) -> dict:
    return {
        "placeholder": {
            "available": True, "rc": 0 if blockers == 0 else 1, "script_sha256": "0" * 64,
            "summary": {"strict": True, "status": "PASS" if blockers == 0 else "FAIL", "rules": 10,
                        "rules_triggered": 0 if blockers == 0 else 9, "blockers": blockers,
                        "warnings": 0 if blockers == 0 else 36,
                        "findings": blockers if blockers else 0, "files_scanned": 10},
            "by_rule": {},
        },
        "truth": {
            "available": True, "rc": 0 if verified_passes == 12 else 3, "script_sha256": "0" * 64,
            "verdict": {"status": "pass" if verified_passes == 12 else "pending",
                        "verified_passes": verified_passes,
                        "pending_rows": 12 - verified_passes,
                        "truth_error_count": truth_errors,
                        "doc_counts": {"pass": verified_passes, "pending": 12 - verified_passes,
                                       "fail": 0, "unknown": 0}},
            "gates_count": 12, "truth_errors": ["err"] if truth_errors else [],
        },
        "doc_audit": {
            "available": True, "rc": 0, "script_sha256": "0" * 64, "summary": {"verdict": "BLOCKED_NOT_RELEASE_READY"},
            "stale_hits": [], "stale_by_severity": {"high": 0, "medium": stale_medium, "low": 0},
            "checks": {}, "blockers": [],
        },
    }


def base_docs(root: Path, signoff: str = SIGNOFF_PENDING) -> None:
    write(root / "README.md", "# Drunken Goddess Reflux PS4\n\nStatus: **BLOCKED** (exit 2), not release-ready.\n")
    write(root / "docs/ps4/release_signoff.md", signoff)


def minimal_blocked_fixture(root: Path) -> str:
    init_repo(root)
    base_docs(root)
    # an unrelated tracked file first so we can create HEAD then verdict anchored to it
    write(root / "docs/status.md", "# status\n\nVerdict: BLOCKED (exit 2, 15 blockers); 0/12 console gates PENDING.\n")
    head = commit_all(root, "docs")
    write(root / "analysis/release_gate/final_verdict.json",
          json.dumps(blocked_verdict(head), indent=2) + "\n")
    commit_all(root, "verdict")
    return git(root, "rev-parse", "HEAD")


def release_ready_fixture(root: Path) -> str:
    """A fully-closed synthetic tree: only used to prove the release-ready branch can be reached."""
    init_repo(root)
    base_docs(root, SIGNOFF_ALL_PASS)
    # main branch with p30 + reconciled docs (for B11 and B13)
    write(root / "tools/ps4/release_gate/verify_p30_release.py", "# p30 tool\n")
    write(root / "docs/ps4/release_signoff.md", SIGNOFF_ALL_PASS)
    main_head = commit_all(root, "main baseline")
    git(root, "update-ref", "refs/remotes/origin/main", main_head)
    # p28/p91/p92 files
    write(root / "src/ps4_app/runtime_engine.h", "// engine\n")
    write(root / "src/ps4_app/runtime_engine.cpp", "// engine\n")
    write(root / "src/ps4_app/runtime_state_telemetry.h", "// telemetry\n")
    write(root / "src/ps4_app/runtime_state_telemetry.cpp", "// telemetry\n")
    write(root / "src/runtime/bcs_runtime.cpp", "// bcs\n")
    write(root / "src/save/src/bcs_save.cpp", "// save\n")
    write(root / "src/render/scene3d.cpp", "// scene3d\n")
    write(root / "src/ps4_app/runtime_entry_flow.cpp", "// flow\n")
    write(root / "src/ps4_app/ps4_entry.cpp",
          "// entry\n#include \"runtime_entry_flow.hpp\"\nRuntimeEngine engine;\nselectEntryFlowCommand();\n")
    write(root / "reports/tasks/p28.md", "# p28\n")
    write(root / "reports/tasks/p92.md", "# p92\n")
    write(root / "reports/tasks/p94.md", "# p94\n")
    write(root / "docs/ps4/runtime_entry_v2.md", "# runtime entry v2\n")
    # parity: 3 original goldens + passing port-vs-original report
    write(root / "tools/parity/goldens.py", "# parity\n")
    write(root / "tests/parity/test_parity.py", "# tests\n")
    write(root / "tools/parity/goldens/manifest.json", json.dumps({
        "entries": [{"id": "o1", "source": "original"}, {"id": "o2", "source": "original"},
                    {"id": "o3", "source": "original"}, {"id": "s1", "source": "synthetic"}]
    }))
    write(root / "analysis/parity/p89_port_vs_original.json", json.dumps({
        "schema": "dgps4.p89_port_vs_original/1", "verdict": "PARITY_MATCH",
        "semantic_comparison": {"semantic_matches": 6, "total_pairs": 6},
        "diffs_exact": {"passed": 6, "total": 6}, "diffs_runtime": {"passed": 6, "total": 6},
        "coverage_gaps": {"port_screenshot_records": 66, "original_screenshot_records": 66},
    }))
    # v2.1 artifact evidence anchored to the final ELF
    write(root / "analysis/release_gate/v21_build_info.json", json.dumps({
        "release": "ps4-fake-pkg-v2.1", "elf_sha256": tool.FINAL_ELF_SHA256,
        "elf_bytes": tool.FINAL_ELF_BYTES, "pkg_validate": "OK",
    }))
    # reconciliation register fully resolved
    write(root / "analysis/release_gate/release_gaps_wave5_agent11.json", json.dumps({
        "summary": {"items_total": 66, "items_by_disposition": {
            "still_open": 0, "partially_addressed_on_branch": 0, "resolved_on_branch": 59,
            "hardware_pending": 0, "verified_documented_limitation": 7}},
    }))
    head = commit_all(root, "release ready fixture")
    comps = {k: "PASS" for k in ("evidence_integrity", "host_build_tests", "no_placeholder",
                                 "parity_original", "p28_runtime", "release_artifacts",
                                 "p30_release", "docs_claims")}
    verdict = {
        "schema": "dgps4.p85.release-gate-verdict.v1",
        "generated_utc": "2026-12-30T18:50:00Z",
        "tree": {"head": head, "branch": "test", "dirty": False},
        "components": [{"id": k, "status": v} for k, v in comps.items()],
        "console_gates": {"status": "PASS", "gates_pass": 12, "gates_pending": 0, "gates_fail": 0,
                          "record_complete": True, "run_dir_verified": True},
        "verdict": {"status": "RELEASE_READY", "exit_code": 0, "release_ready": True,
                    "host_checks_passed": True, "blockers": []},
    }
    write(root / "analysis/release_gate/final_verdict.json", json.dumps(verdict, indent=2) + "\n")
    return commit_all(root, "verdict")


class ClaimScannerTests(unittest.TestCase):
    def test_affirmative_claims_flagged(self):
        cases = [
            ("Status: RELEASE_READY (exit 0)", "release_ready_claim"),
            ("The wave-5 port is release-ready.", "release_ready_claim"),
            ("Parity is demonstrated against the original.", "parity_demonstrated_claim"),
            ("All 12 hardware gates PASS on console.", "all_12_gates_pass_claim"),
            ("Console gates PASS on the jailbroken console.", "console_gates_pass_claim"),
            ("The release is signed off for release.", "release_signed_off_claim"),
            ("This tree is placeholder-free.", "placeholder_free_claim"),
            ("Zero remaining placeholders in the port.", "placeholder_free_claim"),
        ]
        for line, rule in cases:
            hits = tool.scan_claim_line(line)
            self.assertTrue(any(h["rule"] == rule for h in hits), f"{line!r} -> {hits}")

    def test_negated_or_conditional_lines_ignored(self):
        lines = [
            "Status: NOT_RELEASE_READY (release_ready=false).",
            "Verdict: BLOCKED (exit 2), not release-ready.",
            "RELEASE_READY is only valid on exit 0.",
            "0/12 hardware gates PASS, 12/12 PENDING.",
            "Never claim parity is demonstrated without goldens.",
            "Nothing may be signed off from offline evidence.",
            "After all 12 gates pass and preconditions are closed, fill the record.",
            "0 placeholder quads and zero unresolved brushes on host.",
            "| `W5-REJECT-01` | Wave-5 real port is merged to main and release-ready. | origin/main has no merge |",
            "| p34 | `agent-5/p34` | Software rasterizer fast paths + parity; p85 verified 78/78 files identical |",
        ]
        for line in lines:
            self.assertEqual(tool.scan_claim_line(line), [], f"false positive: {line!r}")


class DocsAndSignoffTests(unittest.TestCase):
    def test_archive_block_and_requirement_list_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write(root / "README.md", "# real\n\nVerdict BLOCKED, not release-ready.\n")
            write(root / "docs/plan.md",
                  "Definition of done:\n\n1. Parity is demonstrated against the original.\n"
                  "   continuation line\n2. Release is signed off.\n\n"
                  "## Blocking findings\n\n- All 12 gates PASS now\n\n"
                  "<!-- historical-q08:start -->\nThis old doc says release-ready.\n<!-- historical-q08:end -->\n")
            res = tool.scan_docs_claims(root)
            self.assertEqual(res["forbidden_claim_count"], 0, res["forbidden_claims"])
            write(root / "docs/bad.md", "Status: RELEASE_READY (exit 0).\n")
            res = tool.scan_docs_claims(root)
            self.assertEqual(res["forbidden_claim_count"], 1)
            self.assertEqual(res["forbidden_claims"][0]["path"], "docs/bad.md")

    def test_signoff_parse(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write(root / "docs/ps4/release_signoff.md", SIGNOFF_PENDING)
            s = tool.parse_signoff_doc(root)
            self.assertEqual(s["row_count"], 12)
            self.assertEqual(s["by_status"], {"PENDING": 12})
            self.assertEqual(s["unverified_pass_rows"], [])
            write(root / "docs/ps4/release_signoff.md", SIGNOFF_ALL_PASS)
            s = tool.parse_signoff_doc(root)
            self.assertEqual(s["by_status"], {"PASS": 12})
            self.assertEqual(len(s["unverified_pass_rows"]), 12)


class AuditTests(unittest.TestCase):
    def test_truthful_blocked_candidate(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "cand"
            head = minimal_blocked_fixture(root)
            res = tool.audit(root, p94_ref=None, injected=injected_live())
            self.assertEqual(res["tree"]["head"], head)
            self.assertEqual(res["gate_verdict"]["status"], "BLOCKED")
            self.assertTrue(res["gate_verdict"]["fresh_for_tree"])
            self.assertEqual(res["summary"]["overall"], "BLOCKED")
            self.assertFalse(res["summary"]["release_ready_claim_allowed"])
            self.assertEqual(res["truth_violations"], [])
            by = {r["id"]: r for r in res["blockers"]}
            self.assertEqual(len(by), 15)
            self.assertEqual(by["P85-B05"]["status"], "OPEN")
            self.assertEqual(by["P85-B02"]["status"], "OPEN")
            self.assertEqual(by["P85-B03"]["status"], "OPEN")
            self.assertEqual(res["summary"]["closed"], 0)

    def test_doc_release_claim_while_blocked_is_violation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "cand"
            minimal_blocked_fixture(root)
            write(root / "docs/status.md", "# status\n\nStatus: RELEASE_READY (exit 0).\n")
            out = Path(td) / "audit.json"
            rc = tool.main(["--repo-root", str(root), "--p94-ref", "", "--out", str(out), "--quiet"])
            self.assertEqual(rc, 1)
            res = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(res["summary"]["forbidden_doc_claims"], 1)
            self.assertTrue(any("affirmative release/PASS claim" in v["issue"] for v in res["truth_violations"]))

    def test_unsupported_component_pass_is_violation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "cand"
            minimal_blocked_fixture(root)
            head = git(root, "rev-parse", "HEAD")
            comps = {"no_placeholder": "PASS", "parity_original": "PASS", "p28_runtime": "PASS",
                     "release_artifacts": "PASS", "signoff_truth": "PASS"}
            data = blocked_verdict(head, comps)
            data["verdict"].update({"status": "PENDING_CONSOLE", "exit_code": 3,
                                    "host_checks_passed": True, "blockers": []})
            data["console_gates"].update({"status": "PENDING"})
            write(root / "analysis/release_gate/final_verdict.json", json.dumps(data, indent=2) + "\n")
            res = tool.audit(root, p94_ref=None, injected=injected_live(blockers=44))
            ids = [v.get("component") for v in res["truth_violations"]]
            self.assertIn("no_placeholder", ids)
            self.assertIn("parity_original", ids)
            self.assertIn("p28_runtime", ids)
            self.assertIn("release_artifacts", ids)
            self.assertNotEqual(res["summary"]["overall"], "RELEASE_READY")

    def test_release_ready_fixture_passes_then_fails_on_placeholder(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "cand"
            release_ready_fixture(root)
            res = tool.audit(root, p94_ref=None,
                             injected=injected_live(blockers=0, verified_passes=12))
            by = {r["id"]: r["status"] for r in res["blockers"]}
            self.assertEqual(by, {bid: "CLOSED" for bid in tool.BLOCKER_IDS}, by)
            self.assertEqual(res["truth_violations"], [])
            self.assertEqual(res["summary"]["overall"], "RELEASE_READY")
            self.assertTrue(res["summary"]["release_ready_claim_allowed"])
            inj_ok = Path(td) / "live_ok.json"
            inj_ok.write_text(json.dumps(injected_live(blockers=0, verified_passes=12)), encoding="utf-8")
            rc = tool.main(["--repo-root", str(root), "--p94-ref", "", "--quiet",
                            "--inject-live-json", str(inj_ok)])
            self.assertEqual(rc, 0)
            # any live placeholder blocker invalidates release-ready and the PASS component
            res2 = tool.audit(root, p94_ref=None,
                              injected=injected_live(blockers=1, verified_passes=12))
            self.assertEqual(res2["summary"]["overall"], "BLOCKED")
            self.assertFalse(res2["summary"]["release_ready_claim_allowed"])
            self.assertTrue(any(v.get("component") == "no_placeholder" for v in res2["truth_violations"]))
            inj_bad = Path(td) / "live_bad.json"
            inj_bad.write_text(json.dumps(injected_live(blockers=1, verified_passes=12)), encoding="utf-8")
            rc2 = tool.main(["--repo-root", str(root), "--p94-ref", "", "--quiet", "--strict",
                             "--inject-live-json", str(inj_bad)])
            self.assertEqual(rc2, 1)

    def test_strict_exit_code_on_truthful_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "cand"
            minimal_blocked_fixture(root)
            inj = Path(td) / "live.json"
            inj.write_text(json.dumps(injected_live(blockers=44)), encoding="utf-8")
            rc = tool.main(["--repo-root", str(root), "--p94-ref", "", "--quiet", "--strict",
                            "--inject-live-json", str(inj)])
            self.assertEqual(rc, 2)

    def test_release_ready_verdict_with_zero_exit_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "cand"
            minimal_blocked_fixture(root)
            head = git(root, "rev-parse", "HEAD")
            data = blocked_verdict(head)
            data["verdict"].update({"status": "RELEASE_READY", "exit_code": 1})
            write(root / "analysis/release_gate/final_verdict.json", json.dumps(data, indent=2) + "\n")
            res = tool.audit(root, p94_ref=None, injected=injected_live())
            self.assertTrue(res["gate_verdict"]["violations"])
            self.assertNotEqual(res["summary"]["overall"], "RELEASE_READY")

    def test_p28_auto_flow_partial_vs_input_driven_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "cand"
            minimal_blocked_fixture(root)
            write(root / "src/ps4_app/runtime_engine.h", "// e\n")
            write(root / "src/ps4_app/runtime_engine.cpp", "// e\n")
            write(root / "src/ps4_app/ps4_entry.cpp", "RuntimeEngine engine; class RecoveredFlowDriver{};\n")
            write(root / "docs/ps4/runtime_entry_v2.md", "# doc\n")
            res = tool.audit(root, p94_ref=None, injected=injected_live())
            by = {r["id"]: r["status"] for r in res["blockers"]}
            self.assertEqual(by["P85-B07"], "PARTIAL")
            self.assertEqual(by["P85-B09"], "CLOSED")
            self.assertEqual(by["P85-B06"], "PARTIAL")  # runtime present, p28 report missing
            write(root / "src/ps4_app/runtime_entry_flow.cpp", "// flow\n")
            write(root / "src/ps4_app/ps4_entry.cpp", "RuntimeEngine engine; selectEntryFlowCommand();\n")
            write(root / "reports/tasks/p28.md", "# p28\n")
            res2 = tool.audit(root, p94_ref=None, injected=injected_live())
            by2 = {r["id"]: r["status"] for r in res2["blockers"]}
            self.assertEqual(by2["P85-B07"], "CLOSED")
            self.assertEqual(by2["P85-B06"], "CLOSED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
