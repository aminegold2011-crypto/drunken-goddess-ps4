#!/usr/bin/env python3
"""Positive + negative tests for audit_p85_blockers_agent25.py (p94 helper agent-25).

The positive test builds a minimal fixture tree from the committed p85 evidence
bundle and expects the deterministic PASS result (15/15 blockers OPEN_BLOCKED at
p85 f32138b4, 36/36 manifest files verified, 4/4 anchors, 44/44 required checks
with --require-p85-tree).  The negative tests tamper with copies of that fixture
(anchors, evidence bytes, extras, missing files, verdict text, tree context) and
assert the audit fails closed (exit_code 1) with the expected failed checks.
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
REPO_ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))

import audit_p85_blockers_agent25 as audit  # noqa: E402

SNAPSHOT_ROOT_REL = "analysis/release_gate/p94_p85_snapshot"
# p85 snapshot files copied to their p85 tree paths inside the fixture.
SNAPSHOT_FILES = [
    "docs/ps4/release_signoff.md",
    "reports/tasks/p30.md",
    "reports/tasks/p85.md",
    "src/ps4_app/device_markers.cpp",
    "analysis/release_gaps_wave5.json",
    "docs/ps4/release_gaps_wave5_reconciliation.md",
]
# Other files/dirs copied into each temporary fixture tree.
COPY_FILES = [
    "analysis/release_gate/final_verdict.json",
    "docs/ps4/device_testing.md",
    "docs/RELEASE_GAPS.md",
    "docs/project_status.md",
    "docs/ps4/real_port_plan.md",
    "docs/ps4/packaging.md",
    "README.md",
]
COPY_DIRS = ["analysis/release_gate/final", SNAPSHOT_ROOT_REL]
ANCHOR_FILES = [
    "analysis/release_gate/final_verdict.json",
    "analysis/release_gate/final/components.json",
    "analysis/release_gate/final/evidence_manifest.json",
    "docs/ps4/release_signoff.md",
]


def make_fixture(dst: Path) -> None:
    for rel in SNAPSHOT_FILES:
        src = REPO_ROOT / SNAPSHOT_ROOT_REL / rel
        if not src.is_file():
            src = REPO_ROOT / rel
        if src.is_file():
            target = dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
    for rel in COPY_FILES:
        src = REPO_ROOT / rel
        if src.is_file():
            target = dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
    for rel in COPY_DIRS:
        src = REPO_ROOT / rel
        if src.is_dir():
            shutil.copytree(src, dst / rel, dirs_exist_ok=True)


def failed_ids(audit_doc: dict) -> list[str]:
    return audit_doc["summary"]["failed_check_ids"]


class AuditPositiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="p94_audit_fixture_")
        self.root = Path(self._tmp.name)
        make_fixture(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_fixture_positive_all_checks_pass(self) -> None:
        doc = audit.build_audit(self.root, require_p85_tree=True)
        s = doc["summary"]
        self.assertEqual(s["result"], "PASS_15_OF_15_OPEN_BLOCKED_AT_P85", s["failed_check_ids"])
        self.assertEqual(s["exit_code"], 0, s["failed_check_ids"])
        self.assertEqual(s["blockers_total"], 15)
        self.assertEqual(s["blockers_open_blocked"], 15)
        self.assertEqual(s["blockers_closed"], 0)
        self.assertEqual(s["evidence_files_verified"], 36)
        self.assertEqual(s["evidence_bytes_verified"], 1080011)
        self.assertEqual(s["anchors_ok"], 4)
        self.assertEqual(s["checks_required"], 44)
        self.assertEqual(s["checks_required_failed"], 0)
        self.assertEqual(doc["tree_context"]["matched"], doc["tree_context"]["total"])
        self.assertTrue(doc["tree_context"]["asserted_required"])
        self.assertEqual(
            s["blockers_by_component"],
            {
                "release_artifacts": 2,
                "parity_original": 2,
                "no_placeholder": 1,
                "p28_runtime": 4,
                "p30_release": 2,
                "docs_claims": 4,
            },
        )
        self.assertEqual(doc["evidence_manifest"]["files_on_disk"], 37)
        self.assertEqual(doc["evidence_manifest"]["files_listed"], 36)
        self.assertEqual(doc["evidence_manifest"]["total_verified_bytes"], 1080011)
        self.assertTrue(doc["evidence_manifest"]["all_ok"])
        self.assertTrue(doc["components"]["all_ok"])
        self.assertEqual(doc["components"]["declared_count"], 13)
        self.assertEqual(doc["components"]["verdict_component_count"], 14)
        for b in doc["blockers"]:
            self.assertEqual(b["closure_status_at_p85"], audit.CLOSURE_OPEN, b["id"])
            self.assertIs(b["closed"], False)
            self.assertTrue(b["facts_ok"], b["id"])
            self.assertTrue(b["evidence_ok"], b["id"])
            self.assertTrue(b["evidence"], b["id"])

    def test_render_is_deterministic_and_path_free(self) -> None:
        a = audit.build_audit(self.root, require_p85_tree=True)
        b = audit.build_audit(self.root, require_p85_tree=True)
        ta = audit.render_json(a)
        tb = audit.render_json(b)
        self.assertEqual(ta, tb)
        self.assertNotIn(str(self.root), ta)
        self.assertNotIn(str(REPO_ROOT), ta)
        # JSON parses and ends with a single LF.
        self.assertTrue(ta.endswith("\n"))
        json.loads(ta)

    def test_optional_tree_check_does_not_fail_without_flag(self) -> None:
        (self.root / "reports/tasks/p85.md").unlink()
        doc = audit.build_audit(self.root, require_p85_tree=False)
        self.assertEqual(doc["summary"]["exit_code"], 0)
        self.assertFalse(doc["tree_context"]["all_match_p85"])
        self.assertFalse(doc["tree_context"]["asserted_required"])
        tree_check = [c for c in doc["checks"] if c["id"] == "tree:p85_context_observations"][0]
        self.assertFalse(tree_check["ok"])
        self.assertFalse(tree_check["required"])

    def test_cli_positive_in_repo_tree(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(HERE / "audit_p85_blockers_agent25.py"),
                "--p85-snapshot-root",
                SNAPSHOT_ROOT_REL,
                "--require-p85-tree",
                "--quiet",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS_15_OF_15_OPEN_BLOCKED_AT_P85", proc.stdout)
        self.assertIn("blockers=15 open_blocked=15 closed=0 evidence=36/36", proc.stdout)
        self.assertIn("checks=44/44", proc.stdout)

    def test_cli_signoff_snapshot_anchor_on_reconciled_tree(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(HERE / "audit_p85_blockers_agent25.py"),
                "--signoff-snapshot",
                f"{SNAPSHOT_ROOT_REL}/docs/ps4/release_signoff.md",
                "--quiet",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS_15_OF_15_OPEN_BLOCKED_AT_P85", proc.stdout)
        self.assertIn("evidence=36/36", proc.stdout)

    def test_snapshot_root_overlay_on_reconciled_tree(self) -> None:
        # Simulate p94: reconciled root docs/reports plus p85-only files absent.
        (self.root / "docs/ps4/release_signoff.md").write_text(
            "# reconciled signoff (not p85 bytes)\n", encoding="utf-8"
        )
        for rel in SNAPSHOT_FILES:
            if rel == "docs/ps4/release_signoff.md":
                continue
            (self.root / rel).unlink()
        snapshot_root = self.root / SNAPSHOT_ROOT_REL
        self.assertTrue((snapshot_root / "docs/ps4/release_signoff.md").is_file())
        doc = audit.build_audit(
            self.root, require_p85_tree=True, snapshot_root=snapshot_root
        )
        s = doc["summary"]
        self.assertEqual(s["result"], "PASS_15_OF_15_OPEN_BLOCKED_AT_P85", s["failed_check_ids"])
        self.assertEqual(s["exit_code"], 0)
        self.assertEqual(s["anchors_ok"], 4)
        self.assertTrue(doc["tree_context"]["all_match_p85"])
        self.assertEqual(doc["tree_context"]["matched"], doc["tree_context"]["total"])
        self.assertEqual(doc["tree_context"]["snapshot_root"], SNAPSHOT_ROOT_REL)
        # signoff-snapshot override fixes only the anchor (tree context stays informational).
        doc2 = audit.build_audit(
            self.root,
            require_p85_tree=False,
            signoff_snapshot=snapshot_root / "docs/ps4/release_signoff.md",
        )
        self.assertEqual(doc2["summary"]["exit_code"], 0, doc2["summary"]["failed_check_ids"])
        self.assertEqual(doc2["summary"]["anchors_ok"], 4)
        self.assertEqual(doc2["tree_context"]["signoff_snapshot"], f"{SNAPSHOT_ROOT_REL}/docs/ps4/release_signoff.md")


class AuditNegativeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="p94_audit_tamper_")
        self.root = Path(self._tmp.name)
        make_fixture(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _expect_fail(self, expected_check: str) -> dict:
        doc = audit.build_audit(self.root, require_p85_tree=False)
        self.assertEqual(doc["summary"]["exit_code"], 1)
        self.assertEqual(doc["summary"]["result"], "FAIL_AUDIT_CHECKS")
        self.assertIn(expected_check, failed_ids(doc))
        return doc

    def test_tamper_evidence_bytes_fails_manifest(self) -> None:
        target = self.root / "analysis/release_gate/final/p30_reference_verify.json"
        with open(target, "ab") as fh:
            fh.write(b"\n")
        doc = self._expect_fail("manifest:all_files_hash_verified")
        self.assertEqual(doc["evidence_manifest"]["verified_files"], 35)
        self.assertEqual(len(doc["evidence_manifest"]["mismatches"]), 1)
        self.assertEqual(doc["evidence_manifest"]["mismatches"][0]["path"], "p30_reference_verify.json")

    def test_tamper_verdict_anchor_fails(self) -> None:
        target = self.root / "analysis/release_gate/final_verdict.json"
        with open(target, "ab") as fh:
            fh.write(b"\n")
        doc = self._expect_fail("anchor:analysis/release_gate/final_verdict.json")
        self.assertEqual(doc["summary"]["anchors_ok"], 3)

    def test_tamper_components_anchor_fails(self) -> None:
        target = self.root / "analysis/release_gate/final/components.json"
        with open(target, "ab") as fh:
            fh.write(b"\n")
        doc = self._expect_fail("anchor:analysis/release_gate/final/components.json")
        self.assertIn("verdict:evidence_integrity_component", failed_ids(doc))
        self.assertIn("manifest:all_files_hash_verified", failed_ids(doc))
        self.assertEqual(doc["summary"]["anchors_ok"], 3)

    def test_tamper_manifest_anchor_fails(self) -> None:
        target = self.root / "analysis/release_gate/final/evidence_manifest.json"
        with open(target, "ab") as fh:
            fh.write(b"\n")
        doc = self._expect_fail("anchor:analysis/release_gate/final/evidence_manifest.json")
        self.assertEqual(doc["summary"]["anchors_ok"], 3)

    def test_tamper_signoff_anchor_fails(self) -> None:
        target = self.root / "docs/ps4/release_signoff.md"
        with open(target, "ab") as fh:
            fh.write(b"\n")
        doc = self._expect_fail("anchor:docs/ps4/release_signoff.md")
        self.assertIn("verdict:header_status_and_tree", failed_ids(doc))

    def test_tamper_snapshot_signoff_fails(self) -> None:
        snap = self.root / SNAPSHOT_ROOT_REL / "docs/ps4/release_signoff.md"
        with open(snap, "ab") as fh:
            fh.write(b"\n")
        doc = audit.build_audit(
            self.root, require_p85_tree=False, snapshot_root=self.root / SNAPSHOT_ROOT_REL
        )
        self.assertEqual(doc["summary"]["exit_code"], 1)
        self.assertIn("anchor:docs/ps4/release_signoff.md", failed_ids(doc))
        self.assertEqual(doc["summary"]["anchors_ok"], 3)

    def test_extra_unlisted_file_fails(self) -> None:
        (self.root / "analysis/release_gate/final/rogue_extra.json").write_text("{}\n", encoding="utf-8")
        doc = self._expect_fail("manifest:no_extra_unlisted_files")
        self.assertEqual(doc["evidence_manifest"]["extra_unlisted"], ["rogue_extra.json"])

    def test_missing_listed_file_fails(self) -> None:
        (self.root / "analysis/release_gate/final/p30_reference_verify.json").unlink()
        doc = self._expect_fail("manifest:all_files_hash_verified")
        self.assertEqual(doc["evidence_manifest"]["missing"], ["p30_reference_verify.json"])
        b01 = [b for b in doc["blockers"] if b["id"] == "P85-B01"][0]
        self.assertFalse(b01["facts_ok"])
        self.assertEqual(b01["closure_status_at_p85"], audit.CLOSURE_CONTRADICTED)

    def test_mutated_blocker_text_fails(self) -> None:
        target = self.root / "analysis/release_gate/final_verdict.json"
        doc_json = json.loads(target.read_text(encoding="utf-8"))
        old = doc_json["verdict"]["blockers"][0]
        doc_json["verdict"]["blockers"][0] = old.replace("v2.1 repack required", "TAMPERED")
        target.write_text(json.dumps(doc_json, indent=2) + "\n", encoding="utf-8")
        doc = self._expect_fail("anchor:analysis/release_gate/final_verdict.json")
        self.assertIn("blockers:verdict_list_matches_policy_exactly_in_order", failed_ids(doc))
        self.assertIn("anchor:analysis/release_gate/final_verdict.json", failed_ids(doc))

    def test_tree_context_required_fails_when_file_missing(self) -> None:
        (self.root / "reports/tasks/p85.md").unlink()
        doc = audit.build_audit(self.root, require_p85_tree=True)
        self.assertEqual(doc["summary"]["exit_code"], 1)
        self.assertIn("tree:p85_context_observations", failed_ids(doc))
        self.assertTrue(doc["tree_context"]["asserted_required"])
        self.assertFalse(doc["tree_context"]["all_match_p85"])

    def test_missing_evidence_dir_fails_closed(self) -> None:
        doc = audit.build_audit(self.root / "does_not_exist", require_p85_tree=False)
        self.assertEqual(doc["summary"]["exit_code"], 1)
        self.assertIn("anchor:analysis/release_gate/final_verdict.json", failed_ids(doc))
        self.assertIn("manifest:structure", failed_ids(doc))


if __name__ == "__main__":
    unittest.main(verbosity=2)
