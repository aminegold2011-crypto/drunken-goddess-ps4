#!/usr/bin/env python3
"""Tests for tools/ps4/release_gate/agent15_candidate_dryrun.py (task p85 helper agent-15)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "tools" / "ps4" / "release_gate" / "agent15_candidate_dryrun.py"

ENV = {
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
    "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
    "GIT_TERMINAL_PROMPT": "0",
}


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git"] + list(args),
        cwd=str(repo),
        env={**__import__("os").environ, **ENV},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {proc.stderr}")
    return proc.stdout.strip()


def make_repo(tmp: Path) -> dict:
    repo = tmp / "r"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    (repo / "a.txt").write_text("base\n", encoding="utf-8")
    (repo / "b.txt").write_text("base b\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")

    def branch(name: str, files: dict[str, str]) -> str:
        git(repo, "checkout", "-q", "-b", name, base)
        for rel, text in files.items():
            (repo / rel).write_text(text, encoding="utf-8")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", name)
        return git(repo, "rev-parse", "HEAD")

    clean = branch("clean", {"c.txt": "clean\n"})
    conflict = branch("conflict", {"a.txt": "conflict\n"})
    left = branch("left", {"b.txt": "left\n"})
    right = branch("right", {"b.txt": "right\n"})
    # Advance main after the feature branches diverged so merges are real
    # two-sided merges (fast-forwards never conflict).
    git(repo, "checkout", "-q", "main")
    (repo / "a.txt").write_text("main advance\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "main advance")
    base_adv = git(repo, "rev-parse", "HEAD")
    return {
        "repo": repo,
        "base": base_adv,
        "base_commit": base,
        "clean": clean,
        "conflict": conflict,
        "left": left,
        "right": right,
    }


def run_script(repo: Path, base: str, branches: list[str], out: Path) -> tuple[int, dict]:
    cmd = [sys.executable, str(SCRIPT), "--repo", str(repo), "--base", base, "--out", str(out)]
    for b in branches:
        cmd += ["--branch", b]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    data = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    return proc.returncode, data


class CandidateDryrunTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.fx = make_repo(self.tmp)
        self.out = self.tmp / "out.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_clean_chain_exit0_and_schema(self) -> None:
        rc, data = run_script(self.fx["repo"], self.fx["base"], ["clean"], self.out)
        self.assertEqual(rc, 0)
        self.assertEqual(data["schema"], "dgps4.p85.agent15-candidate-dryrun.v1")
        self.assertEqual(data["base"]["sha"], self.fx["base"])
        self.assertEqual(data["summary"]["branches_clean_onto_base"], ["clean"])
        self.assertEqual(data["summary"]["chain_conflict_branches"], [])
        self.assertTrue(data["summary"]["chain_all_clean"])
        self.assertEqual(data["sequential"]["steps"][0]["status"], "MERGED_CLEAN")
        self.assertEqual(len(data["sequential"]["final_commit"]), 40)

    def test_conflict_onto_base_exit3(self) -> None:
        rc, data = run_script(self.fx["repo"], self.fx["base"], ["conflict"], self.out)
        self.assertEqual(rc, 3)
        step = data["sequential"]["steps"][0]
        self.assertEqual(step["status"], "CONFLICT")
        self.assertIn("a.txt", step["conflicts"])
        self.assertEqual(data["summary"]["branches_conflicting_onto_base"], ["conflict"])

    def test_chain_stops_after_conflict(self) -> None:
        rc, data = run_script(self.fx["repo"], self.fx["base"], ["clean", "conflict", "left"], self.out)
        self.assertEqual(rc, 3)
        statuses = [s["status"] for s in data["sequential"]["steps"]]
        self.assertEqual(statuses, ["MERGED_CLEAN", "CONFLICT", "NOT_ATTEMPTED_AFTER_CONFLICT"])
        self.assertEqual(data["summary"]["chain_conflict_branches"], ["conflict"])

    def test_pairwise_conflict_detected(self) -> None:
        rc, data = run_script(self.fx["repo"], self.fx["base"], ["left", "right"], self.out)
        self.assertEqual(rc, 3)
        # both merge cleanly onto base individually
        self.assertEqual(sorted(data["summary"]["branches_clean_onto_base"]), ["left", "right"])
        self.assertIn("left+right", data["summary"]["pairwise_conflicts"])
        pair = [p for p in data["pairwise"] if p["first"] == "left" and p["second"] == "right"][0]
        self.assertFalse(pair["clean"])
        self.assertIn("b.txt", pair["conflicts"])

    def test_bad_ref_exit2(self) -> None:
        rc, data = run_script(self.fx["repo"], self.fx["base"], ["does-not-exist"], self.out)
        self.assertEqual(rc, 2)
        self.assertEqual(data, {})

    def test_shortstat_counts(self) -> None:
        rc, data = run_script(self.fx["repo"], self.fx["base"], ["clean"], self.out)
        self.assertEqual(rc, 0)
        st = data["branches"][0]["shortstat_vs_base"]
        self.assertEqual(st["files_changed"], 1)
        self.assertEqual(st["insertions"], 1)

    def test_read_only_no_worktree_change(self) -> None:
        before = git(self.fx["repo"], "status", "--porcelain")
        head_before = git(self.fx["repo"], "rev-parse", "HEAD")
        rc, _ = run_script(self.fx["repo"], self.fx["base"], ["clean", "left"], self.out)
        self.assertEqual(rc, 0)
        self.assertEqual(git(self.fx["repo"], "status", "--porcelain"), before)
        self.assertEqual(git(self.fx["repo"], "rev-parse", "HEAD"), head_before)
        self.assertEqual(git(self.fx["repo"], "rev-parse", "--abbrev-ref", "HEAD"), "main")


if __name__ == "__main__":
    unittest.main(verbosity=2)
