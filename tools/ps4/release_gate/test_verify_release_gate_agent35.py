#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/verify_release_gate_agent35.py (p85 helper agent-35).

Run: python -m pytest -q tools/ps4/release_gate/test_verify_release_gate_agent35.py
 or: python -m unittest discover -s tools/ps4/release_gate -p "test_verify_release_gate_agent35.py"
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_release_gate_agent35 as vrg  # noqa: E402

REPO = HERE.parents[2]


def _extract_owner_gate(target_dir: Path) -> Path | None:
    local = REPO / vrg.GATE_REPO_PATH
    if local.is_file():
        return local
    for ref in ("origin/agent-2/p85", "origin/main", "HEAD"):
        proc = subprocess.run(
            ["git", "-C", str(REPO), "show", f"{ref}:{vrg.GATE_REPO_PATH}"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        if proc.returncode == 0 and proc.stdout:
            out = target_dir / "owner_release_gate.py"
            out.write_bytes(proc.stdout)
            return out
    return None


class FixtureBuilderTests(unittest.TestCase):
    def test_signoff_modes(self):
        for mode, expected_rows in (
            ("pending", 12), ("pass", 12), ("partial", 12), ("fail", 12),
            ("invalid_status", 12), ("missing_row", 11),
        ):
            text = vrg.build_signoff_text(status_mode=mode)
            gate_rows = [
                line for line in text.splitlines()
                if line.startswith("| ") and line.split("|")[1].strip().isdigit()
            ]
            self.assertEqual(len(gate_rows), expected_rows, mode)
        self.assertNotIn("FAIL", vrg.build_signoff_text(status_mode="pass"))
        self.assertIn("| SKIPPED |", vrg.build_signoff_text(status_mode="invalid_status"))

    def test_signoff_record_modes(self):
        complete = vrg.build_signoff_text(record_mode="complete")
        for field in vrg.RECORD_FIELDS_DOCUMENTED:
            self.assertIn(field, complete)
        self.assertNotIn("<placeholder>", complete)
        placeholder = vrg.build_signoff_text(record_mode="placeholder")
        self.assertEqual(placeholder.count("<placeholder>"), 12)
        gate_required = vrg.build_signoff_text(record_mode="gate_required_only")
        for field in vrg.RECORD_FIELDS_GATE_REQUIRED:
            self.assertIn(field, gate_required)
        for field in vrg.RECORD_FIELDS_OMITTED_BY_GATE:
            self.assertNotIn(field, gate_required)
        self.assertEqual(len(vrg.RECORD_FIELDS_GATE_REQUIRED), 8)
        self.assertEqual(len(vrg.RECORD_FIELDS_DOCUMENTED), 12)

    def test_all_record_values_non_placeholder(self):
        for field, value in vrg.RECORD_FILLED_VALUES.items():
            self.assertTrue(value)
            self.assertFalse(value.startswith("<"), field)
            self.assertNotIn("<...>", value, field)

    def test_bundle_builder_anchors_and_hashes(self):
        with tempfile.TemporaryDirectory() as td:
            ev = Path(td) / "ev"
            vrg.build_bundle(ev, anchor="both")
            doc = json.loads((ev / "components.json").read_text(encoding="utf-8"))
            self.assertEqual(doc["schema"], vrg.COMPONENTS_SCHEMA)
            self.assertEqual(len(doc["components"]), len(vrg.REQUIRED_COMPONENTS))
            self.assertEqual([c["id"] for c in doc["components"]], vrg.REQUIRED_COMPONENTS)
            self.assertEqual(len(doc["evidence_files"]), len(vrg.REQUIRED_COMPONENTS))
            manifest = json.loads((ev / "evidence_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema"], vrg.EVIDENCE_MANIFEST_SCHEMA)
            self.assertEqual(manifest["file_count"], len(vrg.REQUIRED_COMPONENTS))
            for entry in manifest["files"]:
                path = ev / entry["path"]
                self.assertTrue(path.is_file())
                self.assertEqual(path.stat().st_size, entry["bytes"])
                self.assertEqual(
                    hashlib.sha256(path.read_bytes()).hexdigest(), entry["sha256"])

        with tempfile.TemporaryDirectory() as td:
            ev = Path(td) / "ev"
            vrg.build_bundle(ev, anchor="empty_list", evidence_mode="plain")
            doc = json.loads((ev / "components.json").read_text(encoding="utf-8"))
            self.assertEqual(doc["evidence_files"], [])
            self.assertFalse((ev / "evidence_manifest.json").exists())

        with tempfile.TemporaryDirectory() as td:
            ev = Path(td) / "ev"
            vrg.build_bundle(ev, anchor="none", evidence_mode="plain")
            doc = json.loads((ev / "components.json").read_text(encoding="utf-8"))
            self.assertNotIn("evidence_files", doc)
            self.assertFalse((ev / "evidence_manifest.json").exists())

        with tempfile.TemporaryDirectory() as td:
            ev = Path(td) / "ev"
            vrg.build_bundle(ev, anchor="both", omit_ids=("docs_claims",),
                             dup_ids=("release_artifacts",))
            doc = json.loads((ev / "components.json").read_text(encoding="utf-8"))
            ids = [c["id"] for c in doc["components"]]
            self.assertNotIn("docs_claims", ids)
            self.assertEqual(ids.count("release_artifacts"), 2)

    def test_run_dir_builder(self):
        with tempfile.TemporaryDirectory() as td:
            rd = vrg.make_run_dir(Path(td) / "run")
            manifest = json.loads((rd / "evidence_manifest.json").read_text(encoding="utf-8"))
            record = json.loads((rd / "run_record.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema"], vrg.DEVICE_MANIFEST_SCHEMA)
            self.assertEqual(manifest["file_count"], 1)
            self.assertEqual(record["schema"], vrg.RUN_SCHEMA)
            self.assertEqual(record["summary"]["pass"], 10)
            self.assertEqual(len(record["subsystems"]), 10)
            self.assertEqual(
                record["manifest"]["sha256"],
                hashlib.sha256((rd / "evidence_manifest.json").read_bytes()).hexdigest(),
            )

        with tempfile.TemporaryDirectory() as td:
            rd = vrg.make_run_dir(Path(td) / "run", telemetry=False)
            manifest = json.loads((rd / "evidence_manifest.json").read_text(encoding="utf-8"))
            record = json.loads((rd / "run_record.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["files"], [])
            self.assertEqual(manifest["file_count"], 0)
            self.assertEqual(manifest["total_bytes"], 0)
            self.assertEqual(record["overall"], "pass")
            self.assertTrue(record["full_startup"])
            self.assertEqual(
                record["manifest"]["sha256"],
                hashlib.sha256((rd / "evidence_manifest.json").read_bytes()).hexdigest(),
            )

    def test_decide_exit_code_matrix(self):
        self.assertEqual(vrg.decide_exit_code(controls_ok=True, gaps_open=0, allow_open_gaps=False), 0)
        self.assertEqual(vrg.decide_exit_code(controls_ok=True, gaps_open=0, allow_open_gaps=True), 0)
        self.assertEqual(vrg.decide_exit_code(controls_ok=True, gaps_open=3, allow_open_gaps=False), 1)
        self.assertEqual(vrg.decide_exit_code(controls_ok=True, gaps_open=3, allow_open_gaps=True), 0)
        self.assertEqual(vrg.decide_exit_code(controls_ok=False, gaps_open=0, allow_open_gaps=True), 1)
        self.assertEqual(vrg.decide_exit_code(controls_ok=False, gaps_open=3, allow_open_gaps=True), 1)


class OwnerGateVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = Path(tempfile.mkdtemp(prefix="p85_test_agent35_"))
        cls.gate_path = _extract_owner_gate(cls._tmp)
        if cls.gate_path is None:
            raise unittest.SkipTest("owner release_gate.py not available in worktree or git refs")
        cls.gate_sha = hashlib.sha256(cls.gate_path.read_bytes()).hexdigest()
        cls.out_json = cls._tmp / "verify.json"
        cls.exit_code = vrg.main([
            "--repo", str(REPO),
            "--gate-file", str(cls.gate_path),
            "--json-out", str(cls.out_json),
            "--allow-open-hardening-gaps",
            "--quiet",
        ])
        cls.evidence = json.loads(cls.out_json.read_text(encoding="utf-8"))
        cls.serialized = json.dumps(cls.evidence)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls._tmp, ignore_errors=True)

    def test_controls_all_pass_and_exit_zero_with_allow_flag(self):
        ev = self.evidence
        self.assertEqual(self.exit_code, 0)
        self.assertEqual(ev["schema"], vrg.SCHEMA)
        summary = ev["summary"]
        self.assertTrue(summary["controls_ok"])
        self.assertEqual(summary["controls_failed"], 0)
        self.assertEqual(summary["controls_total"], 31)
        self.assertEqual(summary["controls_passed"], 31)
        self.assertTrue(summary["baseline_ok"])
        self.assertIn(ev["verdict"]["status"], ("CONTROLS_PASS_GAPS_OPEN", "PASS"))
        self.assertEqual(ev["verdict"]["allow_open_gaps_exit_code"], 0)
        self.assertFalse(ev["verdict"]["release_ready"])
        for check in ev["checks"]:
            if check["kind"] == "control":
                self.assertTrue(check["ok"], f"{check['id']}: {check['assertion_failures']}")

    def test_gate_metadata_matches_owner_source(self):
        meta = self.evidence["gate"]
        self.assertEqual(meta["sha256"], self.gate_sha)
        self.assertEqual(meta["bytes"], self.gate_path.stat().st_size)
        st = meta["builtin_selftest"]
        self.assertTrue(st["ok"])
        self.assertEqual(st["exit_code"], 0)
        self.assertGreaterEqual(st["total"], 14)
        self.assertEqual(st["passed"], st["total"])
        self.assertEqual(st["fail_lines"], 0)

    def test_known_baseline_sha_records_five_open_gaps(self):
        ev = self.evidence
        if self.gate_sha != vrg.BASELINE_GATE_SHA256:
            self.skipTest("owner gate changed from pinned baseline sha; gap assertions are structural")
        self.assertTrue(ev["gate"]["matches_baseline_sha256_21941ba"])
        if ev["gate"]["source"] == "git":
            self.assertEqual(ev["gate"]["commit"], vrg.BASELINE_GATE_COMMIT)
        summary = ev["summary"]
        self.assertEqual(summary["hardening_gaps_total"], 5)
        self.assertEqual(summary["hardening_gaps_open"], 5)
        self.assertEqual(summary["hardening_gaps_closed"], 0)
        self.assertEqual(summary["hardening_probes_total"], 9)
        self.assertEqual(summary["hardening_probes_fail_closed"], 0)
        self.assertEqual(ev["verdict"]["status"], "CONTROLS_PASS_GAPS_OPEN")
        self.assertEqual(ev["verdict"]["strict_exit_code"], 1)
        open_ids = {g["id"] for g in ev["hardening_gaps"] if g["status"] == "OPEN"}
        self.assertEqual(open_ids, {g["id"] for g in vrg.HARDENING_GAPS})
        gap_map = {g["id"]: g for g in ev["hardening_gaps"]}
        self.assertEqual(
            {p["observed"]["status"] for p in gap_map["G1_EMPTY_HASH_ANCHOR"]["probes"]},
            {"PENDING_CONSOLE"},
        )
        self.assertEqual(
            {p["observed"]["status"] for p in gap_map["G2_ZERO_FILE_DEVICE_RUN"]["probes"]},
            {"RELEASE_READY"},
        )
        self.assertEqual(
            gap_map["G5_RECORD_COMPLETENESS_OMITS_DOCUMENTED_FIELDS"]["probes"][0]["observed"]["status"],
            "RELEASE_READY",
        )

    def test_gap_status_matches_probe_results(self):
        ev = self.evidence
        checks = {c["id"]: c for c in ev["checks"]}
        for gap in ev["hardening_gaps"]:
            self.assertIn(gap["status"], ("OPEN", "CLOSED"))
            self.assertTrue(gap["probes"])
            any_open = any(not p["fail_closed"] for p in gap["probes"])
            self.assertEqual(gap["status"], "OPEN" if any_open else "CLOSED", gap["id"])
            for probe in gap["probes"]:
                check = checks[probe["id"]]
                self.assertEqual(check["kind"], "hardening_probe")
                self.assertEqual(probe["fail_closed"], check["ok"])

    def test_real_tree_baseline_blocks_truthfully(self):
        base = self.evidence["real_tree_baseline"]
        self.assertTrue(base["ok"])
        self.assertTrue(base["signoff_sha256"])
        obs = base["observed"]
        self.assertEqual(obs["process_exit"], 2)
        self.assertEqual(obs["status"], "BLOCKED")
        self.assertFalse(obs["release_ready"])
        self.assertFalse(obs["host_checks_passed"])
        self.assertEqual(obs["gates_pass"], 0)
        self.assertEqual(obs["gates_pending"], 12)
        self.assertEqual(obs["gates_fail"], 0)

    def test_documented_trust_observation(self):
        obs = self.evidence["observations"]
        self.assertEqual(len(obs), 1)
        self.assertEqual(obs[0]["id"], "obs_forged_run_record_one_file")
        self.assertEqual(obs[0]["observed"]["status"], "RELEASE_READY")
        self.assertEqual(obs[0]["observed"]["exit_code"], 0)

    def test_evidence_json_clean_and_deterministic_shape(self):
        ev = self.evidence
        self.assertRegex(ev["generated_utc"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        for needle in ("AppData", "p85_test_agent35_", "p85_agent35_", str(self._tmp)):
            self.assertNotIn(needle, self.serialized)
        self.assertIn("<WORK>", self.serialized)
        self.assertEqual(ev["tool"]["path"], "tools/ps4/release_gate/verify_release_gate_agent35.py")
        tool_path = HERE / "verify_release_gate_agent35.py"
        self.assertEqual(
            ev["tool"]["sha256"], hashlib.sha256(tool_path.read_bytes()).hexdigest())
        for gap in ev["hardening_gaps"]:
            self.assertTrue(gap["recommendation"])
            self.assertTrue(gap["affected"])
            self.assertIn(gap["severity"], ("high", "medium", "low"))

    def test_missing_gate_file_returns_setup_error(self):
        code = vrg.main([
            "--repo", str(REPO),
            "--gate-file", str(self._tmp / "does_not_exist.py"),
            "--quiet",
        ])
        self.assertEqual(code, 2)


class HarnessNegativeSelfCheck(unittest.TestCase):
    """The verifier must reject a bogus gate that always claims RELEASE_READY."""

    def test_bogus_gate_fails_controls_and_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            fake_gate = tmp / "fake_gate.py"
            fake_gate.write_text(
                "import json, sys\n"
                "if '--selftest' in sys.argv:\n"
                "    print('SELFTEST 14/14 checks passed')\n"
                "    sys.exit(0)\n"
                "out = sys.argv[sys.argv.index('--json-out') + 1]\n"
                "data = {\n"
                "  'components': [{'id': 'evidence_integrity', 'status': 'PASS',\n"
                "                  'details': {'anchored': True, 'verified_files': {}}}],\n"
                "  'console_gates': {'gates_pass': 12, 'gates_pending': 0, 'gates_fail': 0,\n"
                "                     'status': 'PASS', 'record_complete': True,\n"
                "                     'run_dir_verified': True, 'run_dir': {'manifest_checked': 1}},\n"
                "  'verdict': {'status': 'RELEASE_READY', 'exit_code': 0, 'release_ready': True,\n"
                "              'host_checks_passed': True, 'blockers': [], 'advisories': []},\n"
                "}\n"
                "open(out, 'w', encoding='utf-8').write(json.dumps(data))\n"
                "sys.exit(0)\n",
                encoding="utf-8",
            )
            out_json = tmp / "fake_verify.json"
            code = vrg.main([
                "--repo", str(REPO), "--gate-file", str(fake_gate),
                "--json-out", str(out_json), "--allow-open-hardening-gaps", "--quiet",
            ])
            self.assertEqual(code, 1)
            ev = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(ev["verdict"]["status"], "CONTROLS_FAILED")
            self.assertGreater(ev["summary"]["controls_failed"], 20)
            self.assertFalse(ev["summary"]["baseline_ok"])
            self.assertEqual(ev["real_tree_baseline"]["observed"]["status"], "RELEASE_READY")
            self.assertFalse(ev["real_tree_baseline"]["ok"])


if __name__ == "__main__":
    unittest.main()
