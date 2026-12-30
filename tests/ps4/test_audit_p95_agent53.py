#!/usr/bin/env python3
"""Unit tests for agent-53 p95 helper auditor tools (stdlib unittest, offline)."""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SEMANTIC_PATH = REPO_ROOT / "tools/ps4/release_gate/audit_p95_refresh_agent53.py"
INTEGRATION_PATH = REPO_ROOT / "tools/ps4/release_gate/audit_p90_p94_integration_agent53.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


sem = _load("audit_p95_refresh_agent53", SEMANTIC_PATH)
integ = _load("audit_p90_p94_integration_agent53", INTEGRATION_PATH)


class SemanticAuditorTests(unittest.TestCase):
    def test_bundle_fixture_verifies_and_detects_tamper(self):
        root, ev, vpath, tmp = sem._selftest_fixture()
        try:
            self.assertTrue(sem.verify_bundle(ev)["ok"])
            target = ev / "truth_gate.json"
            target.write_bytes(target.read_bytes() + b"\n")
            res = sem.verify_bundle(ev)
            self.assertFalse(res["ok"])
            self.assertTrue(any("sha256 mismatch" in e for e in res["errors"]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_unlisted_and_missing_manifest_entries_detected(self):
        root, ev, vpath, tmp = sem._selftest_fixture()
        try:
            (ev / "unlisted.txt").write_text("extra", encoding="utf-8")
            res = sem.verify_bundle(ev)
            self.assertFalse(res["ok"])
            self.assertTrue(any("unlisted extra" in e for e in res["errors"]))
            (ev / "unlisted.txt").unlink()
            (ev / "truth_gate.json").unlink()
            res2 = sem.verify_bundle(ev)
            self.assertFalse(res2["ok"])
            self.assertTrue(any("missing on disk" in e for e in res2["errors"]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_signoff_parser_pending_and_placeholder_pass(self):
        root, ev, vpath, tmp = sem._selftest_fixture()
        try:
            info = sem.parse_signoff(root / "docs/ps4/release_signoff.md")
            self.assertEqual(info["gates_pending"], 12)
            self.assertEqual(info["gates_pass"], 0)
            self.assertFalse(info["record_complete"])
            # PASS with placeholder verified ref must be flagged
            p = root / "docs/ps4/release_signoff.md"
            txt = p.read_text(encoding="utf-8").replace("| 1 | Gate boot (boot) | PENDING | offline only | - |",
                                                        "| 1 | Gate boot (boot) | PASS | offline only | - |")
            p.write_text(txt, encoding="utf-8")
            info2 = sem.parse_signoff(p)
            self.assertEqual(info2["gates_pass"], 1)
            self.assertTrue(any("PASS with placeholder verified ref" in e for e in info2["errors"]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_forged_release_ready_detected_and_truthful_blocked_accepted(self):
        root, ev, vpath, tmp = sem._selftest_fixture()
        try:
            override = {"head": "0" * 40, "branch": "selftest", "dirty": False, "dirty_paths": []}
            res = sem.audit(root, ev, vpath, live=False, tree_info_override=override)
            self.assertEqual(res["verdict"]["declared"]["status"], "BLOCKED")
            self.assertFalse(res["verdict"]["declared"]["release_ready"])
            self.assertEqual(res["verdict"]["expected"]["status"], "BLOCKED")
            # Forge RELEASE_READY; re-derivation must catch it.
            vdata = json.loads(vpath.read_text(encoding="utf-8"))
            vdata["verdict"].update({"status": "RELEASE_READY", "exit_code": 0, "release_ready": True, "blockers": []})
            vpath.write_text(json.dumps(vdata), encoding="utf-8")
            res2 = sem.audit(root, ev, vpath, live=False, tree_info_override=override)
            self.assertFalse(res2["summary"]["consistency_ok"])
            self.assertTrue(any("FORGED RELEASE_READY" in e for e in res2["errors"]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_component_backing_detects_stale_host_ctest(self):
        root, ev, vpath, tmp = sem._selftest_fixture()
        try:
            # Anchor a host_build_ctest.json byte-identical to the stale p85 file.
            stale = {
                "schema": "dgps4.p85.host-build-ctest.v1",
                "clean_build": {"exit_code": 0, "tests_registered": 1},
                "ctest_final": {"exit_code": 0, "tests_total": 1, "tests_passed": 1, "tests_failed": 0,
                                "log": "host_ctest_final.txt"},
            }
            (ev / "host_build_ctest.json").write_text(json.dumps(stale), encoding="utf-8")
            (ev / "host_ctest_final.txt").write_text("100% tests passed, 0 tests failed out of 1\n", encoding="utf-8")
            # Build a minimal components.json with host_build_tests PASS using that evidence.
            comps = json.loads((ev / "components.json").read_text(encoding="utf-8"))
            import hashlib as h
            ents = []
            for name in ("host_build_ctest.json", "host_ctest_final.txt"):
                data = (ev / name).read_bytes()
                ent = {"path": name, "bytes": len(data), "sha256": h.sha256(data).hexdigest()}
                comps["evidence_files"].append(ent)
                ents.append(ent)
            for c in comps["components"]:
                if c["id"] == "host_build_tests":
                    c["status"] = "PASS"
                    c["blockers"] = []
                    c["evidence"] = ents
            (ev / "components.json").write_text(json.dumps(comps), encoding="utf-8")
            # Test the handler directly: it requires details ctest_total vs evidence.
            ctx = {
                "root": root,
                "evidence_dir": ev,
                "candidate_head": "1" * 40,
                "verdict_tree_head": "",
                "tree_info": {"head": "1" * 40, "dirty": False, "dirty_paths": []},
                "live": {"enabled": False},
                "signoff": sem.parse_signoff(root / "docs/ps4/release_signoff.md"),
                "bundle": {"verified_files": {}},
            }
            comp = next(c for c in comps["components"] if c["id"] == "host_build_tests")
            comp["details"] = {"ctest_total": 1, "ctest_passed": 1, "ctest_failed": 0}
            import hashlib
            synthetic_sha = hashlib.sha256((ev / "host_build_ctest.json").read_bytes()).hexdigest()
            original_pin = sem.P85_KEY_EVIDENCE_SHA["host_build_ctest.json"]
            try:
                # Without a candidate head binding and with a non-p85 file, the handler accepts it (advisory).
                res = sem.h_host_build_tests(comp, ctx)
                self.assertTrue(res["local_ok"], res["reasons"])
                # Pinning that exact sha as the stale p85 file must make the handler reject it.
                sem.P85_KEY_EVIDENCE_SHA["host_build_ctest.json"] = synthetic_sha
                res_stale = sem.h_host_build_tests(comp, ctx)
                self.assertFalse(res_stale["local_ok"])
                self.assertTrue(any("stale p85 file" in r for r in res_stale["reasons"]), res_stale["reasons"])
            finally:
                sem.P85_KEY_EVIDENCE_SHA["host_build_ctest.json"] = original_pin
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class IntegrationAuditorTests(unittest.TestCase):
    def _fixture(self, tmp: Path, **kw):
        return integ._fixture(tmp, **kw)

    def test_claims_negative_controls(self):
        tmp = Path(tempfile.mkdtemp(prefix="a53-int-"))
        try:
            root = self._fixture(tmp / "forged")
            with (root / "docs/RELEASE_NOTES.md").open("a", encoding="utf-8") as fh:
                fh.write("\nWave 5 is released. release_ready: true\n")
            claims = integ.scan_claims(root)
            self.assertEqual(len(claims["release_claims"]), 1)
            root2 = self._fixture(tmp / "cond")
            with (root2 / "docs/project_status.md").open("a", encoding="utf-8") as fh:
                fh.write("\nRELEASE_READY is only reported when release_gate exits 0.\n")
            self.assertEqual(integ.scan_claims(root2)["release_claims"], [])
            root3 = self._fixture(tmp / "gate")
            with (root3 / "docs/project_status.md").open("a", encoding="utf-8") as fh:
                fh.write("\nConsole gates: 12/12 PASS.\n")
            self.assertEqual(len(integ.scan_claims(root3)["gate_pass_claims"]), 1)
            root4 = self._fixture(tmp / "stale", stale_doc=True)
            self.assertEqual(len(integ.scan_claims(root4)["stale_citations"]), 1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_p90_partial_invalid_and_p94_truth(self):
        tmp = Path(tempfile.mkdtemp(prefix="a53-int-"))
        try:
            root = self._fixture(tmp / "p90", p90=True)
            res = integ.audit(root, p90_ref="", p94_ref="", live=False)
            self.assertEqual(res["p90"]["verdict"], "P90_PARTIAL")
            (root / "src/ui").mkdir(parents=True, exist_ok=True)
            (root / "src/ui/bitmap_fallback_font.cpp").write_text("// fallback\n", encoding="utf-8")
            res2 = integ.audit(root, p90_ref="", p94_ref="", live=False)
            self.assertEqual(res2["p90"]["verdict"], "P90_INVALID")
            self.assertTrue(res2["truth_errors"])

            root3 = self._fixture(tmp / "p94", p94_report=True)
            res3 = integ.audit(root3, p90_ref="", p94_ref="", live=False)
            self.assertEqual(res3["p94"]["verdict"], "P94_COMPLETE")
            with (root3 / "docs/RELEASE_NOTES.md").open("a", encoding="utf-8") as fh:
                fh.write("\nsee host_build_tests.json\n")
            res4 = integ.audit(root3, p90_ref="", p94_ref="", live=False)
            self.assertEqual(res4["p94"]["verdict"], "P94_PARTIAL")
            self.assertEqual(res4["verdict"]["status"], "FALSE_CLAIMS")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_merge_sim_parses_conflicts_without_informational_lines(self):
        if shutil.which("git") is None:
            self.skipTest("git not available")
        tmp = Path(tempfile.mkdtemp(prefix="a53-git-"))
        try:
            repo = tmp / "repo"
            repo.mkdir()

            def run(*args):
                return subprocess.run(["git", "-C", str(repo)] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")

            run("init", "-q")
            run("config", "user.email", "a53@example.invalid")
            run("config", "user.name", "agent-53")
            (repo / "README.md").write_text("base\n", encoding="utf-8")
            (repo / "analysis/release_gate/final").mkdir(parents=True)
            (repo / "analysis/release_gate/final/components.json").write_text('{"v":1}\n', encoding="utf-8")
            run("add", ".")
            run("commit", "-q", "-m", "base")
            base_branch = run("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
            run("checkout", "-q", "-b", "slice")
            (repo / "README.md").write_text("slice\n", encoding="utf-8")
            (repo / "analysis/release_gate/final/components.json").write_text('{"v":2}\n', encoding="utf-8")
            (repo / "slice_only.txt").write_text("x\n", encoding="utf-8")
            run("add", ".")
            run("commit", "-q", "-m", "slice")
            run("checkout", "-q", base_branch)
            (repo / "README.md").write_text("candidate\n", encoding="utf-8")
            run("add", ".")
            run("commit", "-q", "-m", "candidate")
            info = integ.tree_info(repo)
            ms = integ.merge_sim(repo, info, "slice")
            self.assertTrue(ms["checked"])
            self.assertTrue(ms["would_conflict"])
            self.assertIn("README.md", ms["conflicts"])
            self.assertFalse(any(c.startswith("Auto-merging") or c.startswith("CONFLICT") for c in ms["conflicts"]))
            self.assertIn("analysis/release_gate/final/components.json", ms["incoming_evidence_paths"])
            # Fully integrate the slice (resolve the fixture conflicts) and confirm ancestry detection.
            merged = run("merge", "-q", "--no-edit", "-X", "theirs", "slice")
            self.assertEqual(merged.returncode, 0, merged.stderr)
            info2 = integ.tree_info(repo)
            ms2 = integ.merge_sim(repo, info2, "slice")
            self.assertTrue(ms2["integrated"])
            self.assertFalse(ms2["would_conflict"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_selftest_runs(self):
        self.assertEqual(integ.selftest(), 0)
        self.assertEqual(sem.selftest(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
