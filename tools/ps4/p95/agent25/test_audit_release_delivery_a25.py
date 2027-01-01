#!/usr/bin/env python3
"""Tests for audit_release_delivery_a25.py (p95 helper agent-25).

Run:  python -m unittest tools/ps4/p95/agent25/test_audit_release_delivery_a25.py -v
      (from the repository root)

The real-release tests are skipped when the downloaded release assets are not
available locally; set A25_RELEASE_DIR / A25_RELEASE_JSON to point at them.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
TOOL = HERE / "audit_release_delivery_a25.py"
DEFAULT_REL_DIR = Path(r"C:\dgps4-a25\work\rel_v21_a25")
DEFAULT_REL_JSON = Path(r"C:\dgps4-a25\work\rel_v21_a25_release.json")

P95_TIP = "4bf6eace09bed2e67c4a5e47717a58f98bb63a49"
P93_TIP = "d8d0a25f634d0058f6997891dc3a73ffde1f6945"


def run_audit(release_dir: Path, release_json: Path | None, out: Path,
              repo: Path = REPO, extra: list[str] | None = None):
    cmd = [sys.executable, str(TOOL), "--release-dir", str(release_dir),
           "--repo", str(repo), "--p95-tip", P95_TIP, "--p93-tip", P93_TIP,
           "--main-ref", "origin/main", "--out", str(out)]
    if release_json is not None:
        cmd += ["--release-json", str(release_json)]
    if extra:
        cmd += extra
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    report = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else None
    return proc, report


class TestAuditFailClosed(unittest.TestCase):
    def test_empty_release_dir_fails_closed(self):
        """No release assets => INCONSISTENT_OR_FALSE (exit 3), never PASS."""
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.json"
            proc, rep = run_audit(Path(td) / "no_such_dir", None, out)
            self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
            self.assertIsNotNone(rep)
            v = rep["verdict"]
            self.assertEqual(v["status"], "BLOCKED")
            self.assertEqual(v["release_truth"], "INCONSISTENT_OR_FALSE")
            self.assertFalse(v["metadata_groups_consistent"])
            failed = {c["id"] for c in rep["checks"] if not c["ok"]}
            for cid in ("a05_pinned_release_assets", "b00_package_report_present",
                        "release_metadata_integrity", "package_payload_crash_fix"):
                if cid in ("release_metadata_integrity", "package_payload_crash_fix"):
                    continue
                self.assertIn(cid, failed)

    def test_non_git_repo_fails_provenance(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.json"
            proc, rep = run_audit(Path(td) / "rel", None, out, repo=Path(td) / "norepo")
            self.assertEqual(proc.returncode, 3)
            failed = {c["id"] for c in rep["checks"] if not c["ok"]}
            self.assertIn("c00_git_repo", failed)


class TestAuditRealRelease(unittest.TestCase):
    rel_dir = Path(os.environ.get("A25_RELEASE_DIR", str(DEFAULT_REL_DIR)))
    rel_json = Path(os.environ.get("A25_RELEASE_JSON", str(DEFAULT_REL_JSON)))

    def setUp(self):
        if not (self.rel_dir / "package-report.json").is_file():
            self.skipTest("real release assets not downloaded locally")

    def test_real_release_is_truthful_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.json"
            proc, rep = run_audit(self.rel_dir, self.rel_json, out)
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            v = rep["verdict"]
            self.assertEqual(v["status"], "BLOCKED")
            self.assertEqual(v["release_truth"], "TRUTHFUL_BLOCKED")
            self.assertEqual(v["groups"]["release_metadata_integrity"]["status"], "PASS_WITH_WARN")
            self.assertEqual(v["groups"]["package_payload_crash_fix"]["status"], "PASS")
            self.assertEqual(v["groups"]["package_payload_crash_fix"]["passed"], 10)
            self.assertEqual(v["groups"]["release_notes_truth"]["status"], "PASS")
            self.assertEqual(v["groups"]["original_game_pins"]["status"], "PASS")
            self.assertEqual(v["groups"]["provenance_tag_vs_source"]["status"], "BLOCKED")
            self.assertEqual(v["groups"]["console_verification"]["status"], "BLOCKED")
            blockers = " | ".join(v["blockers"])
            for cid in ("c03_declared_source_is_ancestor_of_tag",
                        "c04_tag_src_tree_equals_declared_source",
                        "c06_tag_tree_has_wave5_gate_and_p87_p95_files",
                        "c07_declared_source_has_p93_single_file_verifier_and_delivery",
                        "c08_tag_tree_self_contained_rebuild_inputs",
                        "c09_tag_is_ancestor_of_p95_tip",
                        "c12_main_contains_release_or_source",
                        "f02_ps4_console_evidence_run_present"):
                self.assertIn(cid, blockers)
            self.assertEqual(v["blocker_failures"], 8)
            self.assertEqual(v["warn_failures"], 1)
            self.assertEqual(v["warn_failures_list"][0]["id"], "a14_build_info_pkg_report_sha_key")

    def test_tampered_build_info_detected(self):
        with tempfile.TemporaryDirectory() as td:
            tam = Path(td) / "rel"
            tam.mkdir()
            for name in ("build-info.txt", "package-report.json", "release-manifest.json",
                         "SHA256SUMS.txt", "final_delivery.json", "reproduce.sh",
                         "live_release_verification_v21.json",
                         "verify_p30_release_v21_artifact.json"):
                src = self.rel_dir / name
                if src.is_file():
                    shutil.copy2(src, tam / name)
            bi = tam / "build-info.txt"
            bi.write_bytes(bi.read_bytes().replace(b"split_release=0", b"split_release=1"))
            out = Path(td) / "out.json"
            proc, rep = run_audit(tam, self.rel_json, out)
            self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
            self.assertEqual(rep["verdict"]["release_truth"], "INCONSISTENT_OR_FALSE")
            failed = {c["id"] for c in rep["checks"] if not c["ok"] and c["severity"] == "blocker"}
            self.assertIn("a03_release_assets_sha_match_github_digest", failed)
            self.assertIn("a05_pinned_release_assets", failed)
            self.assertIn("a13_build_info_identity", failed)

    def test_tampered_package_report_payload_detected(self):
        with tempfile.TemporaryDirectory() as td:
            tam = Path(td) / "rel"
            tam.mkdir()
            for p in self.rel_dir.iterdir():
                if p.is_file():
                    shutil.copy2(p, tam / p.name)
            p = tam / "package-report.json"
            txt = p.read_text(encoding="utf-8")
            self.assertIn("370f53cf", txt)
            txt = txt.replace("370f53cf", "1df0c144", 1)
            p.write_text(txt, encoding="utf-8")
            out = Path(td) / "out.json"
            proc, rep = run_audit(tam, self.rel_json, out)
            self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
            failed = {c["id"] for c in rep["checks"] if not c["ok"] and c["severity"] == "blocker"}
            self.assertIn("b09_stale_action_policy_manifest_absent", failed)
            self.assertIn("b08_uniform720_manifest_3paths", failed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
