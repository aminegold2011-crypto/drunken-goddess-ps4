#!/usr/bin/env python3
"""Unit/negative tests for reconcile_release_gaps_agent11.py (p85 S4, agent-11)."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "reconcile_release_gaps_agent11.py"
REPO_ROOT = HERE.parents[2]

FILES_TO_COPY = (
    "analysis/release_gaps.json",
    "docs/RELEASE_GAPS.md",
    "docs/ps4/release_signoff.md",
    "tools/ci/check_release_gaps.py",
    "analysis/release_gate/release_gaps_wave5_evidence_agent11.json",
)
OUTPUTS = (
    "analysis/release_gate/release_gaps_wave5_agent11.json",
    "analysis/release_gate/docs_claims_agent11.json",
    "docs/ps4/release_gaps_wave5_reconciliation.md",
)
EVIDENCE_REL = "analysis/release_gate/release_gaps_wave5_evidence_agent11.json"


def run_tool(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(TOOL), "--root", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


class FixtureBase(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory(prefix="p85_s4_recon_")
        self.root = Path(self._td.name)
        for rel in FILES_TO_COPY:
            src = REPO_ROOT / rel
            dst = self.root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)

    def tearDown(self) -> None:
        self._td.cleanup()

    def evidence_path(self) -> Path:
        return self.root / EVIDENCE_REL

    def load_evidence(self) -> dict:
        return json.loads(self.evidence_path().read_text(encoding="utf-8"))

    def save_evidence(self, data: dict) -> None:
        self.evidence_path().write_text(
            json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    def items(self, data: dict) -> dict:
        return {it["id"]: it for s in data["subsystems"] for it in s["items"]}


class PositiveTests(FixtureBase):
    def test_repo_outputs_current(self) -> None:
        r = run_tool(REPO_ROOT, "--check")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("reconcile_release_gaps_agent11: OK snapshot=", r.stdout)
        self.assertIn("items=66 blockers=8", r.stdout)
        self.assertIn("gates=0 PASS / 12 PENDING / 0 FAIL", r.stdout)

    def test_write_is_deterministic_and_matches_committed_outputs(self) -> None:
        r1 = run_tool(self.root, "--write")
        self.assertEqual(r1.returncode, 0, r1.stderr)
        first = {rel: (self.root / rel).read_bytes() for rel in OUTPUTS}
        r2 = run_tool(self.root, "--write")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        second = {rel: (self.root / rel).read_bytes() for rel in OUTPUTS}
        self.assertEqual(first, second)
        rc = run_tool(self.root, "--check")
        self.assertEqual(rc.returncode, 0, rc.stderr)
        for rel in OUTPUTS:
            self.assertEqual(first[rel], (REPO_ROOT / rel).read_bytes(), f"committed output differs: {rel}")

    def test_reconciliation_coverage_counts_and_component_truth(self) -> None:
        self.assertEqual(run_tool(self.root, "--write").returncode, 0)
        recon = json.loads((self.root / OUTPUTS[0]).read_text(encoding="utf-8"))
        comp = json.loads((self.root / OUTPUTS[1]).read_text(encoding="utf-8"))
        register = json.loads((self.root / "analysis/release_gaps.json").read_text(encoding="utf-8"))
        reg_ids = [it["id"] for s in register["subsystems"] for it in s["placeholders_unknowns"]]
        recon_ids = [it["id"] for s in recon["subsystems"] for it in s["items"]]
        self.assertEqual(recon_ids, reg_ids)
        self.assertEqual(len(recon_ids), 66)
        self.assertEqual(len(recon["subsystems"]), 15)
        self.assertEqual(len(recon["top_blockers"]), 8)
        self.assertEqual(recon["coverage"]["items_reconciled"], 66)
        counts = recon["summary"]["items_by_disposition"]
        self.assertEqual(sum(counts.values()), 66)
        self.assertEqual(counts, {
            "resolved_on_branch": 9,
            "partially_addressed_on_branch": 37,
            "verified_documented_limitation": 7,
            "hardware_pending": 6,
            "still_open": 7,
        })
        self.assertEqual(recon["summary"]["blockers_by_disposition"], {
            "resolved_on_branch": 0,
            "partially_addressed_on_branch": 6,
            "verified_documented_limitation": 0,
            "hardware_pending": 1,
            "still_open": 1,
        })
        self.assertFalse(recon["verdict_inputs"]["release_ready"])
        self.assertFalse(recon["verdict_inputs"]["hardware_signed_off"])
        self.assertEqual(recon["verdict_inputs"]["docs_claims_component_status"], "BLOCKED")
        self.assertEqual(recon["verdict_inputs"]["expected_release_gate_exit_code_if_assembled_truthfully"], 2)
        self.assertEqual(comp["id"], "docs_claims")
        self.assertEqual(comp["status"], "BLOCKED")
        self.assertFalse(comp["details"]["release_ready"])
        self.assertFalse(comp["details"]["hardware_claims"])
        self.assertTrue(comp["blockers"])
        # component evidence hashes must match the emitted files
        for e in comp["evidence"]:
            p = self.root / "analysis/release_gate" / e["path"]
            self.assertTrue(p.is_file(), e["path"])
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), e["sha256"])
        # every component evidence file is in the evidence dir basename set
        self.assertEqual({e["path"] for e in comp["evidence"]},
                         {"release_gaps_wave5_evidence_agent11.json", "release_gaps_wave5_agent11.json"})

    def test_component_shape_matches_release_gate_contract(self) -> None:
        self.assertEqual(run_tool(self.root, "--write").returncode, 0)
        comp = json.loads((self.root / OUTPUTS[1]).read_text(encoding="utf-8"))
        for key in ("id", "status", "summary", "blockers", "evidence", "details"):
            self.assertIn(key, comp)
        self.assertEqual(comp["id"], "docs_claims")
        self.assertIn(comp["status"], ("PASS", "FAIL", "BLOCKED", "PENDING", "MISSING"))
        self.assertEqual(comp["status"], "BLOCKED")
        self.assertIsInstance(comp["summary"], str)
        self.assertTrue(comp["summary"])
        self.assertIsInstance(comp["blockers"], list)
        self.assertTrue(all(isinstance(b, str) and b for b in comp["blockers"]))
        self.assertIsInstance(comp["evidence"], list)
        self.assertTrue(comp["evidence"])
        for e in comp["evidence"]:
            self.assertEqual(set(e.keys()), {"path", "sha256"})
            self.assertFalse(Path(e["path"]).is_absolute())
            self.assertNotIn("..", Path(e["path"]).parts)
            self.assertRegex(e["sha256"], r"^[0-9a-f]{64}$")
            p = self.root / "analysis/release_gate" / e["path"]
            self.assertTrue(p.is_file())
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), e["sha256"])
        self.assertIsInstance(comp["details"], dict)

    def test_human_doc_mentions_all_ids_and_truth(self) -> None:
        self.assertEqual(run_tool(self.root, "--write").returncode, 0)
        doc = (self.root / OUTPUTS[2]).read_text(encoding="utf-8")
        register = json.loads((self.root / "analysis/release_gaps.json").read_text(encoding="utf-8"))
        for s in register["subsystems"]:
            self.assertIn(f"`{s['id']}`", doc)
            for it in s["placeholders_unknowns"]:
                self.assertIn(f"`{it['id']}`", doc)
        for b in register["top_blockers"]:
            self.assertIn(f"`{b['id']}`", doc)
        self.assertIn("0 PASS / 12 PENDING / 0 FAIL", doc)
        self.assertIn("`BLOCKED`", doc)
        self.assertIn("release_ready=false", doc)


class NegativeTests(FixtureBase):
    def assert_fails(self, r: subprocess.CompletedProcess, needle: str) -> None:
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(needle, r.stderr)

    def test_missing_register_item_fails_validation_and_writes_nothing(self) -> None:
        data = self.load_evidence()
        data["subsystems"][0]["items"].pop(0)
        self.save_evidence(data)
        r = run_tool(self.root, "--write")
        self.assert_fails(r, "item ids/order must match register")
        for rel in OUTPUTS:
            self.assertFalse((self.root / rel).exists(), rel)

    def test_extra_unknown_item_fails(self) -> None:
        data = self.load_evidence()
        data["subsystems"][0]["items"].append({
            "id": "BOOT-99", "disposition": "still_open",
            "rationale": "x" * 50, "evidence_tasks": ["p31"],
        })
        self.save_evidence(data)
        self.assert_fails(run_tool(self.root, "--check"), "item ids/order must match register")

    def test_invalid_disposition_fails(self) -> None:
        data = self.load_evidence()
        self.items(data)["LOC-04"]["disposition"] = "PASS"
        self.save_evidence(data)
        self.assert_fails(run_tool(self.root), "invalid disposition 'PASS'")

    def test_unknown_evidence_task_fails(self) -> None:
        data = self.load_evidence()
        self.items(data)["LOC-04"]["evidence_tasks"] = ["p35", "p99"]
        self.save_evidence(data)
        self.assert_fails(run_tool(self.root), "unknown evidence task 'p99'")

    def test_duplicate_evidence_task_fails(self) -> None:
        data = self.load_evidence()
        self.items(data)["LOC-04"]["evidence_tasks"] = ["p35", "p35"]
        self.save_evidence(data)
        self.assert_fails(run_tool(self.root), "duplicate evidence task 'p35'")

    def test_baseline_pin_drift_fails(self) -> None:
        p = self.root / "docs/RELEASE_GAPS.md"
        p.write_bytes(p.read_bytes() + b"\n")
        self.assert_fails(run_tool(self.root), "sha256 drift")

    def test_missing_baseline_pin_fails(self) -> None:
        data = self.load_evidence()
        del data["baseline_pins"]["docs/RELEASE_GAPS.md"]
        self.save_evidence(data)
        self.assert_fails(run_tool(self.root), "baseline_pins keys must be exactly")

    def test_optimistic_hardware_claim_fails(self) -> None:
        data = self.load_evidence()
        data["hardware"]["signoff_gates_pass"] = 1
        data["hardware"]["signoff_gates_pending"] = 11
        self.save_evidence(data)
        r = run_tool(self.root)
        self.assert_fails(r, "signoff_gates_pass must be 0")
        self.assertIn("disagrees with docs/ps4/release_signoff.md", r.stderr)

    def test_signoff_doc_pass_row_fails(self) -> None:
        p = self.root / "docs/ps4/release_signoff.md"
        txt = p.read_text(encoding="utf-8")
        txt2 = txt.replace("| 1 | Boot / startup milestones (`boot`) | PENDING |",
                           "| 1 | Boot / startup milestones (`boot`) | PASS |", 1)
        self.assertNotEqual(txt, txt2)
        p.write_text(txt2, encoding="utf-8", newline="\n")
        r = run_tool(self.root)
        self.assert_fails(r, "1 PASS rows found")
        self.assertIn("expected 12 PENDING gates", r.stderr)

    def test_bundle_arithmetic_mismatch_fails(self) -> None:
        data = self.load_evidence()
        bundle = next(x for x in data["release_snapshot"]["v2_releases"] if x["tag"] == "bundle-uniform720-v2")
        bundle["assets_uploaded_observed"] = 101
        self.save_evidence(data)
        r = run_tool(self.root)
        self.assert_fails(r, "bundle listing must be listed + missing = 102")
        data = self.load_evidence()
        bundle = next(x for x in data["release_snapshot"]["v2_releases"] if x["tag"] == "bundle-uniform720-v2")
        bundle["total_bytes_listed_observed"] -= 1
        self.save_evidence(data)
        self.assert_fails(run_tool(self.root), "bundle bytes arithmetic fails")

    def test_bundle_remote_hash_overclaim_fails(self) -> None:
        data = self.load_evidence()
        bundle = next(x for x in data["release_snapshot"]["v2_releases"] if x["tag"] == "bundle-uniform720-v2")
        bundle["remote_hashes_verified_by_agent11"] = True
        self.save_evidence(data)
        self.assert_fails(run_tool(self.root), "must not claim agent-11 verified remote bundle hashes")

    def test_report_hash_shape_and_size_fail(self) -> None:
        data = self.load_evidence()
        data["tasks"]["p01"]["report_sha256"] = "not-a-sha256"
        data["tasks"]["p02"]["report_bytes"] = 10
        self.save_evidence(data)
        r = run_tool(self.root)
        self.assert_fails(r, "report_sha256 must be 64 lowercase hex")
        self.assertIn("report_bytes must be an int >= 900", r.stderr)

    def test_p30_part_sum_mismatch_fails(self) -> None:
        data = self.load_evidence()
        data["release_snapshot"]["p30_local_final_artifacts_reported"]["parts"][0]["bytes"] -= 1
        self.save_evidence(data)
        self.assert_fails(run_tool(self.root), "p30 parts sum")

    def test_tampered_output_detected_by_check(self) -> None:
        self.assertEqual(run_tool(self.root, "--write").returncode, 0)
        doc = self.root / OUTPUTS[2]
        doc.write_bytes(doc.read_bytes() + b"tamper\n")
        r = run_tool(self.root, "--check")
        self.assert_fails(r, "output drift: docs/ps4/release_gaps_wave5_reconciliation.md")

    def test_missing_output_detected_by_check(self) -> None:
        r = run_tool(self.root, "--check")
        self.assert_fails(r, "output missing: analysis/release_gate/release_gaps_wave5_agent11.json")

    def test_snapshot_timestamp_required(self) -> None:
        data = self.load_evidence()
        data["snapshot_utc"] = "2026-12-30 14:49:29"
        self.save_evidence(data)
        self.assert_fails(run_tool(self.root), "snapshot_utc must be UTC YYYY-MM-DDTHH:MM:SSZ")


if __name__ == "__main__":
    unittest.main(verbosity=2)
