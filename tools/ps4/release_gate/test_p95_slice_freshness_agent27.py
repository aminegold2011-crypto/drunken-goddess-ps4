#!/usr/bin/env python3
"""Unit tests for p95_slice_freshness_agent27.py (agent-27 p95 helper slice)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p95_slice_freshness_agent27 as sf  # noqa: E402


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=test", "-c", "user.email=test@example.invalid", *args],
        capture_output=True, text=True, check=True,
    )
    return proc.stdout.strip()


def write(repo: Path, rel: str, text: str) -> None:
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


class SliceFreshnessAgent27Tests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        git(self.repo, "init", "-q", "-b", "main")
        write(self.repo, "a.txt", "base-a\n")
        write(self.repo, "b.txt", "base-b\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "base")
        base = git(self.repo, "rev-parse", "HEAD")
        # slice1: modifies a.txt, adds c.txt
        git(self.repo, "checkout", "-q", "-b", "slice1", base)
        write(self.repo, "a.txt", "slice1-a\n")
        write(self.repo, "c.txt", "slice1-c\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "slice1 work")
        # slice2: adds d.txt (will be merged normally)
        git(self.repo, "checkout", "-q", "-b", "slice2", base)
        write(self.repo, "d.txt", "slice2-d\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "slice2 work")
        # slice3: adds e.txt (never integrated)
        git(self.repo, "checkout", "-q", "-b", "slice3", base)
        write(self.repo, "e.txt", "slice3-e\n")
        write(self.repo, "f.txt", "slice3-f\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "slice3 work")
        # slice4: modifies a.txt differently and adds g.txt (partial/stale)
        git(self.repo, "checkout", "-q", "-b", "slice4", base)
        write(self.repo, "a.txt", "slice4-a\n")
        write(self.repo, "g.txt", "slice4-g\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "slice4 work")
        # candidate: merge slice2, then apply slice1's content via a separate commit
        git(self.repo, "checkout", "-q", "-b", "candidate", base)
        git(self.repo, "merge", "-q", "--no-ff", "-m", "merge slice2", "slice2")
        write(self.repo, "a.txt", "slice1-a\n")
        write(self.repo, "c.txt", "slice1-c\n")
        write(self.repo, "g.txt", "other-g\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "apply equivalent changes")
        self.candidate = git(self.repo, "rev-parse", "candidate")

    def tearDown(self):
        self._tmp.cleanup()

    def test_merged_ancestor_slice_is_merged_clean(self):
        r = sf.compare_slice(self.repo, self.candidate, "slice2")
        self.assertEqual(r["status"], "MERGED_CLEAN")
        self.assertTrue(r["ancestor_of_candidate"])
        self.assertEqual(r["same"], 1)
        self.assertEqual(r["diff"], 0)
        self.assertEqual(r["missing"], 0)

    def test_content_present_via_other_commits(self):
        r = sf.compare_slice(self.repo, self.candidate, "slice1")
        self.assertEqual(r["status"], "CONTENT_PRESENT_VIA_OTHER_COMMITS")
        self.assertFalse(r["ancestor_of_candidate"])
        self.assertEqual(r["same"], 2)
        self.assertEqual(r["diff"], 0)
        self.assertEqual(r["missing"], 0)
        self.assertEqual(r["slice_commits_ahead_of_merge_base"], 1)

    def test_missing_slice_is_not_integrated(self):
        r = sf.compare_slice(self.repo, self.candidate, "slice3")
        self.assertEqual(r["status"], "NOT_INTEGRATED")
        self.assertEqual(r["missing"], 2)
        self.assertEqual(sorted(r["missing_files"]), ["e.txt", "f.txt"])

    def test_partial_slice_reports_diff_and_missing(self):
        r = sf.compare_slice(self.repo, self.candidate, "slice4")
        self.assertEqual(r["status"], "PARTIAL_OR_STALE")
        self.assertEqual(r["missing"], 0)
        self.assertEqual(r["diff"], 2)
        self.assertEqual(sorted(r["diff_files"]), ["a.txt", "g.txt"])

    def test_unresolved_ref_fails_closed(self):
        r = sf.compare_slice(self.repo, self.candidate, "does-not-exist")
        self.assertEqual(r["status"], "ERROR")
        self.assertFalse(r["resolved"])
        self.assertIsNone(r["head"])

    def test_build_report_and_markdown_and_cli(self):
        report = sf.build_report(self.repo, self.candidate, [
            ("slice2", "slice2"), ("slice3", "slice3"),
        ])
        self.assertEqual(report["schema"], sf.SCHEMA)
        self.assertEqual(report["candidate"], self.candidate)
        self.assertEqual(report["slices"]["slice2"]["status"], "MERGED_CLEAN")
        self.assertEqual(report["slices"]["slice3"]["status"], "NOT_INTEGRATED")
        md = sf.render_markdown(report)
        self.assertIn("| slice3 |", md)
        self.assertIn("## slice3 missing files (2)", md)
        with tempfile.TemporaryDirectory() as td:
            jo = Path(td) / "out.json"
            mo = Path(td) / "out.md"
            rc = sf.main(["--repo", str(self.repo), "--candidate", "candidate",
                          "--slice", "slice2=slice2", "--slice", "slice3=slice3",
                          "--json-out", str(jo), "--md-out", str(mo)])
            self.assertEqual(rc, 0)
            data = json.loads(jo.read_text(encoding="utf-8"))
            self.assertEqual(data["slices"]["slice3"]["missing"], 2)
            self.assertTrue(mo.read_text(encoding="utf-8").startswith("# p95 slice integration"))
            rc = sf.main(["--repo", str(self.repo), "--candidate", "candidate",
                          "--slice", "bad=nope"])
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
