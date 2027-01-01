#!/usr/bin/env python3
"""Unit + end-to-end tests for p95 helper agent-4 final gate rerun harness."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
TOOL = ROOT / "tools" / "ps4" / "release_gate" / "p95_final_gate_rerun_agent4.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("p95_rerun_agent4", str(TOOL))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = load_tool()

TREE = {"git": True, "head": "a" * 40, "branch": "candidate", "dirty": False, "status_lines": [], "status_count": 0, "error": ""}
EV_OK = {"errors": [], "checked_files": 1, "verified_files": 1}
P30_OK = {"returncode": 0, "json": {"ok": True, "mode": "reference"}}
PH_FAIL = {"returncode": 1, "json": {"summary": {"strict": True, "status": "FAIL", "blockers": 44, "warnings": 41, "findings": 85}}}
PH_PASS = {"returncode": 0, "json": {"summary": {"strict": True, "status": "PASS", "blockers": 0, "warnings": 0, "findings": 0}}}
TR_PENDING = {"returncode": 3, "json": {"verdict": {"status": "pending", "exit_code": 3, "truth_error_count": 0, "release_ready": False}, "truth_errors": []}}
TR_PASS = {"returncode": 0, "json": {"verdict": {"status": "pass", "exit_code": 0, "truth_error_count": 0, "release_ready": True, "verified_passes": 12, "pending_rows": 0, "doc_counts": {"pass": 12}}, "truth_errors": []}}
CT_PASS = {"returncode": 0, "parsed_failed": 0, "parsed_total": 144}
EMPTY_CLOSURE = {"checks": {}}


class PureLogicTests(unittest.TestCase):
    def test_selftest_subprocess(self):
        proc = subprocess.run([sys.executable, str(TOOL), "--selftest"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        out = proc.stdout.decode("utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, out + proc.stderr.decode("utf-8", errors="replace"))
        self.assertIn("SELFTEST 22/22 checks passed", out)

    def test_artifact_scan_ignores_noise_and_fixture_runs(self):
        corpus = [
            {"path": "device_evaluator_evidence.json", "json": {"selftest": {"stdout_sha256": "1" * 64}}, "text": ""},
            {"path": "release_pipeline_preflight.json", "json": {"runs": {"fixture_mode": {"pkg": {"sha256": "2" * 64}, "app": {"elf": {"sha256": "3" * 64}}}}}, "text": ""},
            {"path": "live_release_verification_agent51.json", "json": {"pkg_release": {"build_info": {"pkg_sha256": M.OLD_PKG_SHA256, "elf_sha256": M.OLD_ELF_SHA256, "eboot_sha256": "4" * 64}}}, "text": ""},
            {"path": "components.json", "json": {"pkg": {"sha256": "5" * 64}, "elf": {"sha256": "6" * 64}}, "text": ""},
        ]
        res = M.scan_artifact_evidence(corpus)
        self.assertEqual(res["new_artifact_sha_candidates"], [])
        self.assertEqual(len(res["old_artifact_sha_mentions"]), 2)
        real = [{"path": "live_release_verification_v21.json", "json": {"pkg_release": {"build_info": {"pkg_sha256": "a" * 64, "elf_sha256": "b" * 64}}}, "text": ""}]
        res2 = M.scan_artifact_evidence(real)
        self.assertEqual(len(res2["new_artifact_sha_candidates"]), 1)
        self.assertEqual(res2["new_artifact_sha_candidates"][0]["pkg_sha256"], "a" * 64)
        self.assertEqual(res2["new_artifact_sha_candidates"][0]["elf_sha256"], "b" * 64)

    def test_entry_audit_scan_requires_scope_and_score(self):
        corpus = [
            {"path": "components.json", "json": {"status": "PASS", "source_score": "10/10"}, "text": "entry_audit PASS 10/10"},
            {"path": "unrelated.json", "json": {"status": "PASS", "score": "10/10"}, "text": "status PASS score 10/10"},
            {"path": "entry_wiring_audit.json", "json": {"status": "PASS", "real_flow_symbols": "10/10"}, "text": "entry wiring PASS 10/10"},
            {"path": "entry_audit_partial.json", "json": {"status": "PENDING", "real_flow_symbols": "10/10"}, "text": "entry audit pending 10/10"},
        ]
        res = M.scan_entry_audit_evidence(corpus)
        self.assertEqual([p["path"] for p in res["passed"]], ["entry_wiring_audit.json"])
        self.assertEqual(len(res["candidates"]), 2)

    def test_canonical_blockers_and_rules(self):
        self.assertEqual(len(M.P85_BLOCKERS), 15)
        self.assertEqual(len(M.CLOSURE_RULES), 15)
        for i, (bid, comp, checks) in enumerate(M.CLOSURE_RULES):
            self.assertEqual(bid, f"B{i + 1:02d}")
            self.assertTrue(M.P85_BLOCKERS[i].startswith(f"[{comp}]"), (i, comp, M.P85_BLOCKERS[i][:40]))
            self.assertTrue(checks)

    def test_blocked_truthful(self):
        gj = M._selftest_gate("BLOCKED", 2)
        ov, errs, adv = M.evaluate_overall(2, gj, TREE, TREE, truth=TR_PENDING, p30_ref=P30_OK, placeholder=PH_FAIL, evidence_audit=EV_OK, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "BLOCKED")
        self.assertEqual(errs, [])
        self.assertFalse(ov["release_ready"])

    def test_forged_release_ready_with_rc2_rejected(self):
        gj = M._selftest_gate("BLOCKED", 2)
        gj["verdict"].update({"status": "RELEASE_READY", "release_ready": True})
        ov, errs, _ = M.evaluate_overall(2, gj, TREE, TREE, truth=TR_PENDING, placeholder=PH_FAIL, evidence_audit=EV_OK, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "INCONSISTENT")
        self.assertTrue(any("inconsistent with returncode" in e for e in errs), errs)

    def test_release_ready_requires_all_components(self):
        gj = M._selftest_gate("RELEASE_READY", 0)
        for c in gj["components"]:
            if c["id"] == "no_placeholder":
                c["status"] = "FAIL"
        ov, errs, _ = M.evaluate_overall(0, gj, TREE, TREE, truth=TR_PASS, p30_ref=P30_OK, placeholder=PH_PASS, ctest=CT_PASS, evidence_audit=EV_OK, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "INCONSISTENT")
        self.assertTrue(any("no_placeholder" in e for e in errs), errs)

    def test_release_ready_requires_console_verified(self):
        gj = M._selftest_gate("RELEASE_READY", 0)
        gj["console_gates"].update({"status": "PENDING", "gates_pass": 0, "gates_pending": 12, "run_dir_verified": False, "record_complete": False})
        ov, errs, _ = M.evaluate_overall(0, gj, TREE, TREE, truth=TR_PASS, p30_ref=P30_OK, placeholder=PH_PASS, ctest=CT_PASS, evidence_audit=EV_OK, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "INCONSISTENT")
        self.assertTrue(any("console_gates" in e for e in errs), errs)

    def test_release_ready_consistent(self):
        gj = M._selftest_gate("RELEASE_READY", 0)
        ov, errs, _ = M.evaluate_overall(0, gj, TREE, TREE, truth=TR_PASS, p30_ref=P30_OK, placeholder=PH_PASS, ctest=CT_PASS, evidence_audit=EV_OK, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "RELEASE_READY", errs)
        self.assertTrue(ov["release_ready"])
        self.assertEqual(errs, [])

    def test_dirty_tree_flagged(self):
        gj = M._selftest_gate("BLOCKED", 2)
        dirty = dict(TREE, dirty=True, status_lines=[" M x.cpp"], status_count=1)
        ov, errs, _ = M.evaluate_overall(2, gj, dirty, TREE, truth=TR_PENDING, placeholder=PH_FAIL, evidence_audit=EV_OK, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "INCONSISTENT")
        self.assertTrue(any("dirty" in e for e in errs), errs)

    def test_placeholder_fake_pass_flagged(self):
        gj = M._selftest_gate("PENDING_CONSOLE", 3, comps_status={"no_placeholder": "PASS"})
        ov, errs, _ = M.evaluate_overall(3, gj, TREE, TREE, truth=TR_PENDING, placeholder=PH_FAIL, evidence_audit=EV_OK, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "INCONSISTENT")
        self.assertTrue(any("no_placeholder claims PASS" in e for e in errs), errs)

    def test_ctest_failure_contradicts_pass(self):
        gj = M._selftest_gate("PENDING_CONSOLE", 3)
        ct = {"returncode": 8, "parsed_failed": 1, "parsed_total": 144}
        ov, errs, _ = M.evaluate_overall(3, gj, TREE, TREE, truth=TR_PENDING, placeholder=PH_FAIL, ctest=ct, evidence_audit=EV_OK, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "INCONSISTENT")
        self.assertTrue(any("host_build_tests claims PASS" in e for e in errs), errs)

    def test_stale_host_build_evidence_flagged(self):
        gj = M._selftest_gate("BLOCKED", 2, comps_status={"host_build_tests": "PASS"})
        for c in gj["components"]:
            if c["id"] == "host_build_tests":
                c["details"] = {"ctest_total": 144, "ctest_passed": 144}
        ct = {"returncode": 0, "parsed_failed": 0, "parsed_total": 183}
        hb_ev = {"ctest_final": {"tests_total": 144, "tests_passed": 144}}
        ov, errs, _ = M.evaluate_overall(2, gj, TREE, TREE, truth=TR_PENDING, placeholder=PH_FAIL, ctest=ct, evidence_audit=EV_OK, closure=EMPTY_CLOSURE, host_build_ev=hb_ev)
        self.assertEqual(ov["status"], "INCONSISTENT")
        self.assertTrue(any("STALE host_build_tests evidence" in e for e in errs), errs)
        self.assertTrue(any("STALE evidence file host_build_ctest.json" in e for e in errs), errs)

    def test_host_build_evidence_aligned_ok(self):
        gj = M._selftest_gate("BLOCKED", 2, comps_status={"host_build_tests": "PASS"})
        for c in gj["components"]:
            if c["id"] == "host_build_tests":
                c["details"] = {"ctest_total": 183, "ctest_passed": 183}
        ct = {"returncode": 0, "parsed_failed": 0, "parsed_total": 183}
        hb_ev = {"ctest_final": {"tests_total": 183, "tests_passed": 183}}
        ov, errs, _ = M.evaluate_overall(2, gj, TREE, TREE, truth=TR_PENDING, placeholder=PH_FAIL, ctest=ct, evidence_audit=EV_OK, closure=EMPTY_CLOSURE, host_build_ev=hb_ev)
        self.assertEqual(ov["status"], "BLOCKED", errs)
        self.assertFalse(any("STALE" in e for e in errs), errs)

    def test_signoff_truth_contradiction_flagged(self):
        gj = M._selftest_gate("PENDING_CONSOLE", 3)
        tr = {"returncode": 1, "json": {"verdict": {"status": "fail", "exit_code": 1, "truth_error_count": 1, "release_ready": False}, "truth_errors": ["stale claim"]}}
        ov, errs, _ = M.evaluate_overall(3, gj, TREE, TREE, truth=tr, placeholder=PH_FAIL, evidence_audit=EV_OK, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "INCONSISTENT")
        self.assertTrue(any("signoff_truth claims PASS" in e for e in errs), errs)

    def test_truth_errors_flagged(self):
        gj = M._selftest_gate("BLOCKED", 2)
        tr = {"returncode": 1, "json": {"verdict": {"status": "fail", "exit_code": 1, "truth_error_count": 2, "release_ready": False}, "truth_errors": ["x", "y"]}}
        ov, errs, _ = M.evaluate_overall(2, gj, TREE, TREE, truth=tr, placeholder=PH_FAIL, evidence_audit=EV_OK, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "INCONSISTENT")
        self.assertTrue(any("truth error" in e for e in errs), errs)

    def test_evidence_audit_contradiction(self):
        gj = M._selftest_gate("BLOCKED", 2)
        ev = {"errors": ["manifest sha256 mismatch x"]}
        ov, errs, _ = M.evaluate_overall(2, gj, TREE, TREE, truth=TR_PENDING, placeholder=PH_FAIL, evidence_audit=ev, closure=EMPTY_CLOSURE)
        self.assertEqual(ov["status"], "INCONSISTENT")
        self.assertTrue(any("evidence_integrity claims PASS" in e for e in errs), errs)

    def test_parse_ctest(self):
        self.assertEqual(M.parse_ctest_text("100% tests passed, 0 tests failed out of 144"), {"parsed_percent": 100, "parsed_failed": 0, "parsed_total": 144})
        self.assertEqual(M.parse_ctest_text("no summary"), {"parsed_failed": 0, "parsed_total": 0})

    def test_closure_fail_closed_without_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            empty = Path(td) / "empty"
            empty.mkdir()
            gj = M._selftest_gate("RELEASE_READY", 0)
            git_none = {"available": False, "details": ["no refs"], "p30_in_main": None, "candidate_in_main": None}
            cl = M.build_closure(empty, gj, None, None, [], git_none, M.scan_p28_tree(empty), {"new_artifact_sha_candidates": [], "old_artifact_sha_mentions": []}, {"positive_count": 0}, {"candidates": [], "passed": []}, {})
            self.assertEqual(cl["closed"], 0)
            self.assertGreater(cl["unverified"], 0)

    def test_closure_all_closed_fixture_and_strictness(self):
        with tempfile.TemporaryDirectory() as td:
            root = M._selftest_closure_fixture(Path(td))
            corpus = [
                {"path": "v21_release.json", "bytes": 10, "json": {"release": {"tag": "pkg-v2.1", "pkg": {"sha256": "c" * 64}, "elf": {"sha256": "d" * 64}}}, "text": "v2.1"},
                {"path": "parity_originals.json", "bytes": 10, "json": {"original_goldens": 12}, "text": "original_goldens: 12"},
                {"path": "entry_audit_p92.json", "bytes": 10, "json": {"status": "PASS", "source_score": "10/10"}, "text": "entry audit PASS 10/10"},
                {"path": "docs_claims_agent94.json", "bytes": 10, "json": {"still_open": 0}, "text": "docs"},
            ]
            p28 = M.scan_p28_tree(root)
            art = M.scan_artifact_evidence(corpus)
            orig = M.scan_original_goldens(corpus)
            ent = M.scan_entry_audit_evidence(corpus)
            git_ok = {"available": True, "main_ref": "origin/main", "main_sha": "e" * 40, "p30_sha": M.P30_TIP_FULL, "p30_in_main": True, "candidate_in_main": True, "candidate_head": "e" * 40, "details": []}
            gj = M._selftest_gate("RELEASE_READY", 0)
            for c in gj["components"]:
                if c["id"] == "docs_claims":
                    c["details"] = {"still_open": 0, "partially_addressed_on_branch": 0, "hardware_pending": 0, "resolved_on_branch": 0, "items_total": 66}
            cl = M.build_closure(root, gj, PH_PASS, TR_PASS, corpus, git_ok, p28, art, orig, ent, {})
            self.assertEqual(cl["closed"], 15, [(r["id"], r["status"]) for r in cl["rows"] if r["status"] != "CLOSED"])
            # removing one required file keeps exactly its dependent row open
            (root / "docs/ps4/runtime_entry_v2.md").unlink()
            p28b = M.scan_p28_tree(root)
            cl_b = M.build_closure(root, gj, PH_PASS, TR_PASS, corpus, git_ok, p28b, art, orig, ent, {})
            b09 = [r for r in cl_b["rows"] if r["id"] == "B09"][0]
            self.assertEqual(b09["status"], "REMAINING")
            self.assertEqual(cl_b["closed"], 14)
            # old-only artifact evidence must not close B01/B10 and contradicts PASS
            old_corpus = [{"path": "live_release_verification_agent51.json", "bytes": 10, "json": {"pkg": {"sha256": M.OLD_PKG_SHA256}, "elf": {"sha256": M.OLD_ELF_SHA256}}, "text": "old"}]
            art_old = M.scan_artifact_evidence(old_corpus)
            self.assertEqual(art_old["new_artifact_sha_candidates"], [])
            cl_old = M.build_closure(root, gj, PH_PASS, TR_PASS, old_corpus + corpus[1:], git_ok, p28, art_old, orig, ent, {})
            for bid in ("B01", "B10"):
                row = [r for r in cl_old["rows"] if r["id"] == bid][0]
                self.assertEqual(row["status"], "REMAINING", row)
            ov, errs, _ = M.evaluate_overall(0, gj, TREE, TREE, truth=TR_PASS, p30_ref=P30_OK, placeholder=PH_PASS, ctest=CT_PASS, evidence_audit=EV_OK, closure=cl_old)
            self.assertEqual(ov["status"], "INCONSISTENT")
            self.assertTrue(any("old p21 PKG/ELF" in e for e in errs), errs)


STUB_GATE = r'''
import argparse, json, os, subprocess, sys
p = argparse.ArgumentParser()
for a in ("--root", "--evidence-dir", "--json-out", "--artifact-dir", "--bundle-dir", "--run-dir", "--tree-label"):
    p.add_argument(a, default=None if a != "--root" else ".")
p.add_argument("--quiet", action="store_true")
a = p.parse_args()
ev = json.load(open(os.path.join(a.root, a.evidence_dir, "components.json")))
comps = [{"id": c["id"], "status": c["status"], "summary": "", "blockers": c.get("blockers", []), "details": c.get("details", {})} for c in ev["components"]]
comps.append({"id": "evidence_integrity", "status": "PASS", "summary": "", "blockers": [], "details": {}})
head = subprocess.check_output(["git", "-C", a.root, "rev-parse", "HEAD"]).decode().strip()
dirty = bool(subprocess.check_output(["git", "-C", a.root, "status", "--porcelain"]).decode().strip())
forge = os.environ.get("P95_TEST_FORGE") == "1"
if forge:
    verd = {"status": "RELEASE_READY", "exit_code": 2, "release_ready": True, "host_checks_passed": True, "blockers": []}
else:
    bl = []
    for c in comps:
        if c["status"] != "PASS":
            for b in c["blockers"]:
                bl.append("[" + c["id"] + "] " + b)
    verd = {"status": "BLOCKED", "exit_code": 2, "release_ready": False, "host_checks_passed": False, "blockers": bl or ["[x] blocked"]}
out = {"schema": "dgps4.p85.release-gate-verdict.v1", "generated_utc": "2026-01-01T00:00:00Z",
       "tree": {"head": head, "branch": "main", "dirty": dirty}, "evidence_dir": a.evidence_dir,
       "components": comps,
       "console_gates": {"status": "PENDING", "gates_pass": 0, "gates_pending": 12, "gates_fail": 0,
                         "run_dir_verified": False, "record_complete": False, "run_dir": "", "truth_errors": []},
       "verdict": verd}
json.dump(out, open(a.json_out, "w"), indent=2)
sys.exit(2)
'''

STUB_TRUTH = r'''
import argparse, json, sys
p = argparse.ArgumentParser()
for a in ("--root", "--tree-label", "--out"):
    p.add_argument(a)
p.add_argument("--with-device-selftest", action="store_true")
p.add_argument("--json", action="store_true")
a, _ = p.parse_known_args()
out = {"verdict": {"status": "pending", "exit_code": 3, "truth_error_count": 0, "release_ready": False, "verified_passes": 0, "pending_rows": 12, "doc_counts": {"pass": 0, "pending": 12}}, "truth_errors": []}
json.dump(out, open(a.out, "w"), indent=2)
sys.exit(3)
'''

STUB_P30 = r'''
import argparse, json, sys
p = argparse.ArgumentParser()
for a in ("--reference-dir", "--release-dir", "--full-pkg", "--json-out"):
    p.add_argument(a)
a, _ = p.parse_known_args()
json.dump({"ok": True, "mode": "reference", "checks": [], "counts": {"checks": 37, "failed": 0}}, open(a.json_out, "w"), indent=2)
sys.exit(0)
'''

STUB_W5 = r'''
import argparse, json, sys
p = argparse.ArgumentParser()
for a in ("--root", "--json-out"):
    p.add_argument(a)
p.add_argument("--strict", action="store_true")
a, _ = p.parse_known_args()
json.dump({"summary": {"strict": True, "status": "FAIL", "blockers": 1, "warnings": 0, "findings": 1}}, open(a.json_out, "w"), indent=2)
sys.exit(1)
'''


def make_stub_repo(base: Path) -> Path:
    repo = base / "stub_repo"
    (repo / "tools" / "ps4" / "release_gate").mkdir(parents=True)
    (repo / "tools" / "ci").mkdir(parents=True)
    (repo / "analysis" / "release_gate" / "final").mkdir(parents=True)
    (repo / "tools" / "ps4" / "release_gate" / "release_gate.py").write_text(STUB_GATE, encoding="utf-8")
    (repo / "tools" / "ci" / "release_truth_gate.py").write_text(STUB_TRUTH, encoding="utf-8")
    (repo / "tools" / "ps4" / "release_gate" / "verify_p30_release.py").write_text(STUB_P30, encoding="utf-8")
    (repo / "tools" / "ci" / "check_wave5_no_placeholders.py").write_text(STUB_W5, encoding="utf-8")
    evdir = repo / "analysis" / "release_gate" / "final"
    note = evdir / "note.json"
    note.write_text('{"note": "stub evidence"}\n', encoding="utf-8")
    import hashlib
    nb = note.read_bytes()
    h = hashlib.sha256(nb).hexdigest()
    comps = []
    for cid in M.REQUIRED_COMPONENTS:
        st = "FAIL" if cid == "no_placeholder" else "BLOCKED"
        comps.append({"id": cid, "status": st, "summary": "stub", "blockers": [f"{cid} stub blocker"], "evidence": [{"path": "note.json", "sha256": h}], "details": {}})
    comp_doc = {"schema": "dgps4.p85.release-gate-components.v1", "generated_utc": "2026-01-01T00:00:00Z", "components": comps, "evidence_files": [{"path": "note.json", "bytes": len(nb), "sha256": h}]}
    (evdir / "components.json").write_text(json.dumps(comp_doc, indent=2), encoding="utf-8")
    man = {"schema": "dgps4.p85.evidence-manifest.v1", "generated_utc": "2026-01-01T00:00:00Z", "files": [{"path": "note.json", "bytes": len(nb), "sha256": h}]}
    (evdir / "evidence_manifest.json").write_text(json.dumps(man, indent=2), encoding="utf-8")
    (repo / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["git", "add", "."], cwd=repo, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["git", "commit", "-q", "-m", "stub"], cwd=repo, check=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return repo


class EndToEndTests(unittest.TestCase):
    def test_run_final_truthful_blocked_stub(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            repo = make_stub_repo(base)
            out = base / "out"
            proc = subprocess.run([sys.executable, str(TOOL), "--repo-root", str(repo), "--out-dir", str(out), "--skip-ctest"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
            so = proc.stdout.decode("utf-8", errors="replace")
            self.assertEqual(proc.returncode, 0, so + proc.stderr.decode("utf-8", errors="replace"))
            summary = json.loads((out / "p95_rerun_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["schema"], M.SCHEMA)
            self.assertEqual(summary["gate"]["returncode"], 2)
            self.assertEqual(summary["gate"]["verdict_status"], "BLOCKED")
            self.assertEqual(summary["overall"]["status"], "BLOCKED")
            self.assertEqual(summary["overall"]["truthfulness_errors"], [])
            self.assertTrue(summary["tree_before"]["dirty"] is False)
            self.assertEqual(summary["tree_after"]["dirty"], False)
            self.assertEqual(len(summary["commands"]), 4)
            self.assertTrue((out / "final_verdict.json").is_file())
            self.assertTrue((out / "summary.md").is_file())
            self.assertEqual(summary["blocker_closure"]["closed"], 0)
            self.assertEqual(summary["blocker_closure"]["prior_blockers_total"], 15)
            self.assertEqual(summary["evidence_bundle"]["errors"], [])
            self.assertEqual(summary["evidence_bundle"]["verified_files"], 1)
            self.assertEqual(summary["baseline_placeholder"] if "baseline_placeholder" in summary else None, None)
            for c in summary["commands"]:
                self.assertTrue((out / c["stdout"]["path"]).is_file())
                self.assertTrue((out / c["stderr"]["path"]).is_file())

    def test_run_final_forged_ready_exits_1(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            repo = make_stub_repo(base)
            out = base / "out"
            env = dict(os.environ, P95_TEST_FORGE="1")
            proc = subprocess.run([sys.executable, str(TOOL), "--repo-root", str(repo), "--out-dir", str(out), "--skip-ctest"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300, env=env)
            so = proc.stdout.decode("utf-8", errors="replace")
            self.assertEqual(proc.returncode, 1, so + proc.stderr.decode("utf-8", errors="replace"))
            summary = json.loads((out / "p95_rerun_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["overall"]["status"], "INCONSISTENT")
            self.assertFalse(summary["overall"]["release_ready"])
            self.assertTrue(any("inconsistent with returncode" in e for e in summary["overall"]["truthfulness_errors"]))

    def test_run_final_dirty_tree_exits_1(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            repo = make_stub_repo(base)
            (repo / "untracked.txt").write_text("dirty\n", encoding="utf-8")
            out = base / "out"
            proc = subprocess.run([sys.executable, str(TOOL), "--repo-root", str(repo), "--out-dir", str(out), "--skip-ctest"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
            so = proc.stdout.decode("utf-8", errors="replace")
            self.assertEqual(proc.returncode, 1, so + proc.stderr.decode("utf-8", errors="replace"))
            summary = json.loads((out / "p95_rerun_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["overall"]["status"], "INCONSISTENT")
            self.assertTrue(any("dirty" in e for e in summary["overall"]["truthfulness_errors"]))


if __name__ == "__main__":
    unittest.main()
