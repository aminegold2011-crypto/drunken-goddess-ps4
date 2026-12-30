#!/usr/bin/env python3
"""Unit tests for verify_p95_bundle_agent27.py (agent-27 p95 helper slice)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_p95_bundle_agent27 as v  # noqa: E402


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump(path: Path, obj) -> None:
    v.write_json(path, obj)


def fail_ids(result):
    return {f["id"] for f in result["failures"]}


def git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    if proc.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {proc.stderr or proc.stdout}")
    return proc.stdout.strip()


def git_init(root: Path) -> str:
    git(root, "init", "-q")
    git(root, "config", "user.email", "p95-test@example.invalid")
    git(root, "config", "user.name", "p95 agent27 tests")
    git(root, "config", "core.autocrlf", "false")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "fixture baseline")
    return git(root, "rev-parse", "HEAD")


class VerifyP95BundleAgent27Tests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="p95_verify_test_")
        self.base = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def fixture(self, name, mode="blocked"):
        return v.make_fixture(self.base / name, mode)

    # ---- positive controls ------------------------------------------------
    def test_valid_blocked_fixture_passes(self):
        fx = self.fixture("blocked", "blocked")
        res = v.verify_root(fx["root"])
        self.assertTrue(res["overall_pass"], res["failures"])
        self.assertGreater(res["check_count"], 40)
        self.assertEqual(res["summary"]["verdict_status"], "BLOCKED")
        self.assertEqual(res["summary"]["exit_code"], 2)
        self.assertFalse(res["summary"]["release_ready"])
        self.assertEqual(res["summary"]["blockers"], 1)
        self.assertIn("parity_original", res["summary"]["non_pass_components"])
        self.assertEqual(res["summary"]["evidence_files_in_manifest"], 2)

    def test_valid_pending_console_fixture_passes(self):
        fx = self.fixture("pending", "pending_console")
        res = v.verify_root(fx["root"])
        self.assertTrue(res["overall_pass"], res["failures"])
        self.assertEqual(res["summary"]["verdict_status"], "PENDING_CONSOLE")
        self.assertEqual(res["summary"]["exit_code"], 3)
        self.assertTrue(res["summary"]["host_checks_passed"])
        self.assertFalse(res["summary"]["release_ready"])
        self.assertEqual(res["summary"]["blockers"], 0)
        self.assertEqual(res["summary"]["non_pass_components"], [])

    def test_valid_ready_fixture_passes_only_with_verified_run_dir(self):
        fx = self.fixture("ready", "release_ready")
        res = v.verify_root(fx["root"], expect_head="a" * 40)
        self.assertTrue(res["overall_pass"], res["failures"])
        self.assertEqual(res["summary"]["verdict_status"], "RELEASE_READY")
        self.assertEqual(res["summary"]["exit_code"], 0)
        self.assertTrue(res["summary"]["release_ready"])
        self.assertTrue(res["summary"]["run_dir"]["verified"])
        self.assertEqual(res["summary"]["run_dir"]["manifest_sha256"], fx["run_manifest_sha256"])

    def test_matching_fresh_verdict_passes(self):
        fx = self.fixture("fresh_ok", "blocked")
        res = v.verify_root(fx["root"], fresh_verdict_path=fx["verdict_path"],
                            expect_head="a" * 40, observed_exit_code=2)
        self.assertTrue(res["overall_pass"], res["failures"])

    def test_expected_head_mismatch_on_fresh_verdict_fails(self):
        fx = self.fixture("fresh_head", "blocked")
        res = v.verify_root(fx["root"], fresh_verdict_path=fx["verdict_path"],
                            expect_head="b" * 40)
        self.assertFalse(res["overall_pass"])
        self.assertIn("fresh_verdict_clean_tree", fail_ids(res))

    def test_signoff_rows_without_embedded_keys_use_number_fallback(self):
        fx = self.fixture("fallback", "blocked")
        sp = fx["signoff_path"]
        text = sp.read_text(encoding="utf-8")
        # rows 11 and 12 have no backticked/parenthesised key -> fallback by number
        text = text.replace("Selftest gate 11 (evidence_manifest)", "Evidence manifest")
        text = text.replace("Selftest gate 12 (workflow_evaluation)", "Workflow evaluation")
        sp.write_text(text, encoding="utf-8")
        vdoc = load(fx["verdict_path"])
        vdoc["inputs"]["signoff_sha256"] = v.sha256_file(sp)
        dump(fx["verdict_path"], vdoc)
        res = v.verify_root(fx["root"])
        self.assertTrue(res["overall_pass"], res["failures"])

    # ---- evidence bundle negative controls --------------------------------
    def test_tampered_evidence_bytes_fail(self):
        fx = self.fixture("tamper", "blocked")
        (fx["evidence_dir"] / "sample.json").write_bytes(b"tampered\n")
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        self.assertIn("manifest_files_sha256_match", ids)
        self.assertIn("manifest_files_bytes_match", ids)
        self.assertIn("components_evidence_paths_exist", ids)

    def test_extra_unlisted_file_fails(self):
        fx = self.fixture("unlisted", "blocked")
        (fx["evidence_dir"] / "extra.bin").write_bytes(b"x")
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("manifest_covers_evidence_dir", fail_ids(res))

    def test_missing_listed_evidence_file_fails(self):
        fx = self.fixture("missing_file", "blocked")
        (fx["evidence_dir"] / "sample.json").unlink()
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        self.assertIn("manifest_files_exist", ids)
        self.assertIn("components_evidence_paths_exist", ids)

    def test_manifest_path_traversal_fails(self):
        fx = self.fixture("traversal", "blocked")
        mp = fx["evidence_dir"] / "evidence_manifest.json"
        man = load(mp)
        man["files"].append({"path": "../escape.json", "bytes": 0, "sha256": "0" * 64})
        man["file_count"] = len(man["files"])
        dump(mp, man)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("manifest_entries_schema", fail_ids(res))

    def test_manifest_backslash_and_absolute_paths_rejected(self):
        for i, bad in enumerate(["..\\escape.json", "C:/abs.json", "/abs.json"]):
            fx = self.fixture(f"unsafe{i}", "blocked")
            mp = fx["evidence_dir"] / "evidence_manifest.json"
            man = load(mp)
            man["files"].append({"path": bad, "bytes": 0, "sha256": "0" * 64})
            man["file_count"] = len(man["files"])
            dump(mp, man)
            res = v.verify_root(fx["root"])
            self.assertFalse(res["overall_pass"], bad)
            self.assertIn("manifest_entries_schema", fail_ids(res), bad)

    def test_manifest_wrong_schema_fails(self):
        fx = self.fixture("bad_schema", "blocked")
        mp = fx["evidence_dir"] / "evidence_manifest.json"
        man = load(mp)
        man["schema"] = "wrong.schema/1"
        dump(mp, man)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("manifest_schema", fail_ids(res))
        self.assertIn("verdict_evidence_integrity_binding", fail_ids(res))

    def test_manifest_file_count_mismatch_fails(self):
        fx = self.fixture("bad_count", "blocked")
        mp = fx["evidence_dir"] / "evidence_manifest.json"
        man = load(mp)
        man["file_count"] = 99
        dump(mp, man)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("manifest_file_count_consistent", fail_ids(res))

    def test_components_json_tamper_breaks_evidence_integrity_binding(self):
        fx = self.fixture("comp_tamper", "blocked")
        cp = fx["evidence_dir"] / "components.json"
        comp = load(cp)
        comp["tree_label"] = "tampered"
        dump(cp, comp)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        self.assertIn("manifest_files_sha256_match", ids)
        self.assertIn("verdict_evidence_integrity_binding", ids)

    def test_ghost_component_evidence_path_fails(self):
        fx = self.fixture("ghost", "blocked")
        cp = fx["evidence_dir"] / "components.json"
        comp = load(cp)
        comp["components"][0]["evidence"] = [{"path": "ghost.json", "sha256": "0" * 64}]
        dump(cp, comp)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("components_evidence_paths_exist", fail_ids(res))

    # ---- verdict truth-table negative controls ----------------------------
    def test_component_status_mismatch_fails(self):
        fx = self.fixture("comp_mismatch", "blocked")
        vp = fx["verdict_path"]
        doc = load(vp)
        for c in doc["components"]:
            if c["id"] == "parity_original":
                c["status"] = "PASS"
                c["blockers"] = []
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_components_match_components_json", fail_ids(res))

    def test_missing_blocker_for_nonpass_component_fails(self):
        fx = self.fixture("blocker_missing", "blocked")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["verdict"]["blockers"] = []
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_blockers_cover_nonpass_components", fail_ids(res))

    def test_dirty_tree_fails(self):
        fx = self.fixture("dirty", "blocked")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["tree"]["dirty"] = True
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_tree_clean", fail_ids(res))

    def test_status_exit_mismatch_fails(self):
        fx = self.fixture("exit_mismatch", "blocked")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["verdict"]["exit_code"] = 0
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_status_exit_truthful", fail_ids(res))

    def test_forged_release_ready_fails(self):
        fx = self.fixture("forged_ready", "blocked")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["verdict"].update({"status": "RELEASE_READY", "exit_code": 0,
                               "release_ready": True, "host_checks_passed": True,
                               "blockers": [], "console_pending": []})
        for row in doc["console_gates"]["rows"]:
            row["status"] = "PASS"
        doc["console_gates"].update({"status": "PASS", "gates_pass": 12,
                                     "gates_pending": 0, "gates_fail": 0,
                                     "record_complete": True, "run_dir_verified": True})
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        for cid in ("verdict_status_exit_truthful", "verdict_pass_rows_backed",
                    "signoff_table_matches_verdict"):
            self.assertIn(cid, ids)

    def test_forged_pass_rows_without_run_dir_fails(self):
        fx = self.fixture("forged_pass", "pending_console")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["console_gates"]["rows"][0]["status"] = "PASS"
        doc["console_gates"].update({"status": "BLOCKED", "gates_pass": 1,
                                     "gates_pending": 11, "gates_fail": 0})
        doc["verdict"].update({"status": "BLOCKED", "exit_code": 2,
                               "release_ready": False, "host_checks_passed": True,
                               "blockers": ["[console] PASS row without verified run"]})
        doc["verdict"]["console_pending"] = [r["key"] for r in doc["console_gates"]["rows"]
                                             if r["status"] == "PENDING"]
        dump(vp, doc)
        sp = fx["signoff_path"]
        old = f"| 1 | {v._gate_name(1, 'boot')} | PENDING | selftest fixture only | - |"
        new = f"| 1 | {v._gate_name(1, 'boot')} | PASS | selftest fixture only | {'f' * 64} |"
        sp.write_text(sp.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        doc["inputs"]["signoff_sha256"] = v.sha256_file(sp)
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        self.assertIn("verdict_pass_rows_backed", ids)
        self.assertIn("signoff_no_unbacked_pass", ids)

    def test_pending_console_verdict_with_nonpass_component_fails(self):
        fx = self.fixture("bad_pending", "blocked")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["verdict"].update({"status": "PENDING_CONSOLE", "exit_code": 3,
                               "release_ready": False, "host_checks_passed": True,
                               "blockers": []})
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_status_exit_truthful", fail_ids(res))
        self.assertIn("verdict_host_checks_flag_consistent", fail_ids(res))

    def test_observed_exit_code_mismatch_fails(self):
        fx = self.fixture("observed_exit", "blocked")
        res = v.verify_root(fx["root"], observed_exit_code=0)
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_observed_exit_code_matches", fail_ids(res))

    def test_mismatched_fresh_verdict_fails(self):
        fx = self.fixture("fresh_a", "blocked")
        other = self.fixture("fresh_b", "pending_console")
        res = v.verify_root(fx["root"], fresh_verdict_path=other["verdict_path"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("fresh_verdict_matches_committed", fail_ids(res))

    def test_dirty_fresh_verdict_fails(self):
        fx = self.fixture("fresh_dirty", "blocked")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["tree"]["dirty"] = True
        fresh_path = self.base / "fresh_dirty.json"
        dump(fresh_path, doc)
        res = v.verify_root(fx["root"], fresh_verdict_path=fresh_path)
        self.assertFalse(res["overall_pass"])
        self.assertIn("fresh_verdict_clean_tree", fail_ids(res))

    def test_missing_verdict_file_fails_closed(self):
        fx = self.fixture("no_verdict", "blocked")
        fx["verdict_path"].unlink()
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_json_valid", fail_ids(res))

    # ---- signoff / record negative controls -------------------------------
    def test_signoff_sha_mismatch_fails(self):
        fx = self.fixture("signoff_sha", "blocked")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["inputs"]["signoff_sha256"] = "0" * 64
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("signoff_sha_matches_verdict_inputs", fail_ids(res))

    def test_missing_signoff_fails(self):
        fx = self.fixture("no_signoff", "blocked")
        fx["signoff_path"].unlink()
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("signoff_present", fail_ids(res))

    def test_premature_complete_signoff_record_fails(self):
        fx = self.fixture("premature", "blocked")
        complete_text = v._signoff_text(["PENDING"] * 12, {}, True, None)
        fx["signoff_path"].write_text(complete_text, encoding="utf-8")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["inputs"]["signoff_sha256"] = v.sha256_file(fx["signoff_path"])
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("signoff_record_not_premature", fail_ids(res))

    def test_signoff_pass_row_without_run_dir_fails_even_if_verdict_says_pending(self):
        fx = self.fixture("doc_pass_only", "pending_console")
        sp = fx["signoff_path"]
        old = f"| 1 | {v._gate_name(1, 'boot')} | PENDING | selftest fixture only | - |"
        new = f"| 1 | {v._gate_name(1, 'boot')} | PASS | selftest fixture only | {'f' * 64} |"
        sp.write_text(sp.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["inputs"]["signoff_sha256"] = v.sha256_file(sp)
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        self.assertIn("signoff_table_matches_verdict", ids)
        self.assertIn("signoff_no_unbacked_pass", ids)

    def test_ready_fixture_verified_ref_mismatch_fails(self):
        fx = self.fixture("ready_bad_ref", "release_ready")
        sp = fx["signoff_path"]
        old = (f"| 1 | {v._gate_name(1, 'boot')} | PASS | selftest fixture only | "
               f"{fx['run_manifest_sha256']} |")
        new = f"| 1 | {v._gate_name(1, 'boot')} | PASS | selftest fixture only | {'e' * 64} |"
        sp.write_text(sp.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        vp = fx["verdict_path"]
        doc = load(vp)
        doc["inputs"]["signoff_sha256"] = v.sha256_file(sp)
        dump(vp, doc)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        self.assertIn("verdict_pass_rows_backed", ids)
        self.assertIn("signoff_no_unbacked_pass", ids)

    # ---- verified run dir negative controls -------------------------------
    def test_ready_run_dir_extra_file_fails(self):
        fx = self.fixture("ready_extra", "release_ready")
        (fx["run_dir"] / "extra.log").write_bytes(b"extra")
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_console_run_dir_verified_consistent", fail_ids(res))

    def test_ready_run_record_summary_mismatch_fails(self):
        fx = self.fixture("ready_summary", "release_ready")
        rp = fx["run_dir"] / "run_record.json"
        rec = load(rp)
        rec["summary"]["total"] = 9
        dump(rp, rec)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_console_run_dir_verified_consistent", fail_ids(res))

    def test_ready_run_record_manifest_sha_mismatch_fails(self):
        fx = self.fixture("ready_manifest", "release_ready")
        rp = fx["run_dir"] / "run_record.json"
        rec = load(rp)
        rec["manifest"]["sha256"] = "0" * 64
        dump(rp, rec)
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_console_run_dir_verified_consistent", fail_ids(res))

    def test_ready_run_dir_tampered_evidence_file_fails(self):
        fx = self.fixture("ready_tamper", "release_ready")
        (fx["run_dir"] / "telemetry.log").write_bytes(b"tampered\n")
        res = v.verify_root(fx["root"])
        self.assertFalse(res["overall_pass"])
        self.assertIn("verdict_console_run_dir_verified_consistent", fail_ids(res))

    # ---- report checks -----------------------------------------------------
    def test_report_valid_passes(self):
        fx = self.fixture("report", "blocked")
        rp = self.base / "helper_report.md"
        rp.write_text("# p95 helper\n## Summary\ntext\n## Changes\ntext\n## Verification\ntext\n"
                      + ("x" * 500), encoding="utf-8")
        res = v.verify_root(fx["root"], report_path=rp, min_report_bytes=400)
        self.assertTrue(res["overall_pass"], res["failures"])
        self.assertIsNotNone(res["hashes"]["report_sha256"])

    def test_report_missing_heading_fails(self):
        fx = self.fixture("report_heading", "blocked")
        rp = self.base / "bad_report.md"
        rp.write_text("## Summary\n## Changes\n" + ("x" * 500), encoding="utf-8")
        res = v.verify_root(fx["root"], report_path=rp)
        self.assertFalse(res["overall_pass"])
        self.assertIn("report_headings", fail_ids(res))

    def test_report_unchecked_box_fails(self):
        fx = self.fixture("report_box", "blocked")
        rp = self.base / "bad_report.md"
        rp.write_text("## Summary\n## Changes\n## Verification\n- [ ] todo\n" + ("x" * 500),
                      encoding="utf-8")
        res = v.verify_root(fx["root"], report_path=rp)
        self.assertFalse(res["overall_pass"])
        self.assertIn("report_no_unchecked_boxes", fail_ids(res))

    def test_report_too_small_and_requires_findings_when_requested(self):
        fx = self.fixture("report_small", "blocked")
        rp = self.base / "small_report.md"
        rp.write_text("## Summary\n## Changes\n## Verification\nshort\n", encoding="utf-8")
        res = v.verify_root(fx["root"], report_path=rp, min_report_bytes=900,
                            require_report_findings=True)
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        self.assertIn("report_min_bytes", ids)
        self.assertIn("report_headings", ids)

    # ---- evidence freshness vs candidate tree head (negative controls) -----
    def _commit_verdict_anchored_at(self, fx, baseline_head):
        vdoc = load(fx["verdict_path"])
        vdoc["tree"]["head"] = baseline_head
        dump(fx["verdict_path"], vdoc)
        rp = fx["root"] / "reports" / "tasks" / "p95.md"
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text("## Summary\n## Changes\n## Verification\n" + ("x" * 500), encoding="utf-8")
        git(fx["root"], "add", "-A")
        git(fx["root"], "commit", "-q", "-m", "evidence and report only")
        return git(fx["root"], "rev-parse", "HEAD")

    def test_evidence_fresh_when_only_evidence_report_committed_after_verdict_head(self):
        fx = self.fixture("ev_fresh", "blocked")
        baseline = git_init(fx["root"])
        tip = self._commit_verdict_anchored_at(fx, baseline)
        res = v.verify_root(fx["root"], require_fresh_evidence=True, expect_head=tip)
        self.assertTrue(res["overall_pass"], res["failures"])
        fr = res["summary"]["evidence_freshness"]
        self.assertTrue(fr["ok"])
        self.assertTrue(fr["is_ancestor"])
        self.assertIn("analysis/release_gate/final_verdict.json", fr["allowed_changes"])
        self.assertIn("reports/tasks/p95.md", fr["allowed_changes"])
        self.assertEqual(fr["disallowed_changes"], [])
        prov = res["summary"]["evidence_provenance"]
        self.assertTrue(prov["ok"], prov["errors"])
        self.assertEqual(sorted(prov["anchors"]), ["components.json", "evidence_manifest.json"])
        self.assertEqual(prov["stale_anchor_files"], [])
        self.assertEqual(prov["untracked_files"], [])

    def test_evidence_provenance_forged_verdict_head_with_stale_anchors_fails(self):
        """Real bypass negative control: rewrite verdict tree.head to a newer
        code commit while reusing the old evidence bundle.  The ancestry/diff
        check alone passes (only verdict JSON changed after the claimed head),
        but the evidence anchors were last committed before that head."""
        fx = self.fixture("ev_forged_head", "blocked")
        baseline = git_init(fx["root"])
        src = fx["root"] / "src" / "main.cpp"
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text("int main() { return 0; }\n", encoding="utf-8")
        git(fx["root"], "add", "-A")
        git(fx["root"], "commit", "-q", "-m", "candidate code after stale p85 evidence")
        code_tip = git(fx["root"], "rev-parse", "HEAD")
        vdoc = load(fx["verdict_path"])
        vdoc["tree"]["head"] = code_tip
        vdoc["tree"]["label"] = "forged tree head on stale evidence"
        dump(fx["verdict_path"], vdoc)
        git(fx["root"], "add", "-A")
        git(fx["root"], "commit", "-q", "-m", "forge verdict tree head only")
        tip = git(fx["root"], "rev-parse", "HEAD")
        res = v.verify_root(fx["root"], require_fresh_evidence=True, expect_head=tip)
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        self.assertNotIn("evidence_fresh_vs_current_tree", ids)
        self.assertTrue(res["summary"]["evidence_freshness"]["ok"])
        self.assertIn("evidence_committed_at_or_after_verdict_head", ids)
        prov = res["summary"]["evidence_provenance"]
        self.assertFalse(prov["ok"])
        self.assertEqual(
            sorted(e["path"] for e in prov["stale_anchor_files"]),
            ["components.json", "evidence_manifest.json"],
        )
        self.assertTrue(all(e["last_commit"] == baseline for e in prov["stale_anchor_files"]))

    def test_evidence_provenance_untracked_evidence_file_fails(self):
        fx = self.fixture("ev_untracked", "blocked")
        baseline = git_init(fx["root"])
        sample = fx["evidence_dir"] / "sample.json"
        self._commit_verdict_anchored_at(fx, baseline)
        git(fx["root"], "rm", "-q", "--cached", "analysis/release_gate/final/sample.json")
        self.assertTrue(sample.is_file())
        res = v.verify_root(fx["root"], require_fresh_evidence=True)
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        self.assertIn("evidence_committed_at_or_after_verdict_head", ids)
        prov = res["summary"]["evidence_provenance"]
        self.assertIn("sample.json", prov["untracked_files"])
        self.assertEqual(prov["stale_anchor_files"], [])

    def test_evidence_provenance_anchor_older_than_verdict_head_fails(self):
        fx = self.fixture("ev_anchor_older", "blocked")
        baseline = git_init(fx["root"])
        # A later commit moves the claimed verdict head forward past the
        # evidence commit (even if the intervening commit only changes the
        # report/verdict); anchors last touched at the older baseline are then
        # stale relative to the claimed head.
        vdoc = load(fx["verdict_path"])
        vdoc["tree"]["head"] = baseline
        dump(fx["verdict_path"], vdoc)
        rp = fx["root"] / "reports" / "tasks" / "p95.md"
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text("## Summary\n## Changes\n## Verification\n" + ("y" * 500), encoding="utf-8")
        git(fx["root"], "add", "-A")
        git(fx["root"], "commit", "-q", "-m", "evidence report and verdict at baseline")
        c1 = git(fx["root"], "rev-parse", "HEAD")
        vdoc = load(fx["verdict_path"])
        vdoc["tree"]["head"] = c1
        dump(fx["verdict_path"], vdoc)
        git(fx["root"], "add", "-A")
        git(fx["root"], "commit", "-q", "-m", "claim later evidence head without touching anchors")
        res = v.verify_root(fx["root"], require_fresh_evidence=True)
        self.assertFalse(res["overall_pass"])
        ids = fail_ids(res)
        self.assertNotIn("evidence_fresh_vs_current_tree", ids)
        self.assertIn("evidence_committed_at_or_after_verdict_head", ids)
        prov = res["summary"]["evidence_provenance"]
        self.assertEqual(
            sorted(e["path"] for e in prov["stale_anchor_files"]),
            ["components.json", "evidence_manifest.json"],
        )

    def test_evidence_stale_when_source_changes_after_verdict_head_fails(self):
        fx = self.fixture("ev_stale", "blocked")
        baseline = git_init(fx["root"])
        self._commit_verdict_anchored_at(fx, baseline)
        src = fx["root"] / "src" / "main.cpp"
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text("int main() { return 0; }\n", encoding="utf-8")
        git(fx["root"], "add", "-A")
        git(fx["root"], "commit", "-q", "-m", "real candidate code after old evidence")
        res = v.verify_root(fx["root"], require_fresh_evidence=True)
        self.assertFalse(res["overall_pass"])
        self.assertIn("evidence_fresh_vs_current_tree", fail_ids(res))
        fr = res["summary"]["evidence_freshness"]
        self.assertIn("src/main.cpp", fr["disallowed_changes"])

    def test_evidence_freshness_fails_on_dirty_worktree(self):
        fx = self.fixture("ev_dirty", "blocked")
        baseline = git_init(fx["root"])
        self._commit_verdict_anchored_at(fx, baseline)
        src = fx["root"] / "src" / "main.cpp"
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text("int main() { return 1; }\n", encoding="utf-8")
        git(fx["root"], "add", "-A")
        res = v.verify_root(fx["root"], require_fresh_evidence=True)
        self.assertFalse(res["overall_pass"])
        self.assertIn("evidence_fresh_vs_current_tree", fail_ids(res))
        self.assertTrue(res["summary"]["evidence_freshness"]["worktree_dirty"])

    def test_evidence_freshness_fails_for_non_ancestor_verdict_head(self):
        fx = self.fixture("ev_divergent", "blocked")
        baseline = git_init(fx["root"])
        git(fx["root"], "checkout", "-q", "--orphan", "other")
        other_file = fx["root"] / "src" / "other.cpp"
        other_file.parent.mkdir(parents=True, exist_ok=True)
        other_file.write_text("int other() { return 2; }\n", encoding="utf-8")
        git(fx["root"], "add", "-A")
        git(fx["root"], "commit", "-q", "-m", "divergent branch commit")
        divergent = git(fx["root"], "rev-parse", "HEAD")
        git(fx["root"], "checkout", "-q", baseline)
        self._commit_verdict_anchored_at(fx, divergent)
        res = v.verify_root(fx["root"], require_fresh_evidence=True)
        self.assertFalse(res["overall_pass"])
        self.assertIn("evidence_fresh_vs_current_tree", fail_ids(res))
        self.assertFalse(res["summary"]["evidence_freshness"]["is_ancestor"])

    # ---- selftest + CLI ----------------------------------------------------
    def test_selftest_passes(self):
        self.assertEqual(v.run_selftest(verbose=False), 0)

    def test_cli_json_out_and_exit_codes(self):
        fx = self.fixture("cli", "blocked")
        out = self.base / "verify_out.json"
        argv = [
            "--root", str(fx["root"]),
            "--verdict", str(fx["verdict_path"]),
            "--evidence-dir", str(fx["evidence_dir"]),
            "--signoff", str(fx["signoff_path"]),
            "--observed-exit", "2",
            "--json-out", str(out),
            "--quiet",
        ]
        self.assertEqual(v.main(argv), 0)
        res = load(out)
        self.assertTrue(res["overall_pass"])
        self.assertEqual(res["schema"], "dgps4.p95.bundle-verification.v1")
        # now make it fail closed
        (fx["evidence_dir"] / "sample.json").write_bytes(b"tamper")
        self.assertEqual(v.main(argv), 1)
        self.assertFalse(load(out)["overall_pass"])


if __name__ == "__main__":
    unittest.main()
