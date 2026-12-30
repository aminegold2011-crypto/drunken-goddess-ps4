#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/verify_p31.py (p85 S6 helper agent-29).

Run: python -m pytest -q tools/ps4/release_gate/test_verify_p31.py
 or: python -m unittest discover -s tools/ps4/release_gate -p "test_verify_p31.py"
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_p31  # noqa: E402

SAMPLE_TABLE = """
## Verification

| # | Gate | Status | Evidence |
| --- | --- | --- | --- |
| 1 | Boot / startup milestones (`boot`) | PENDING | no console run; `logs/telemetry.log` absent |
| 2 | GNM first-light (`gnm_firstlight`) | PENDING | `first-light: RESULT PASS` not observed on console |
| 3 | 2D UI first render (`ui_2d`) | PENDING | no capture |
| 4 | Audio output (`audio`) | PENDING | `deviceErrors=0` not observed |
| 5 | Video playback (`video`) | PENDING | `video: RESULT PASS` not observed |
| 6 | DualShock 4 input (`pad`) | PENDING | no console |
| 7 | Saves (`saves`) | PENDING | no console |
| 8 | Telemetry and fatal path (`telemetry_fatal`) | PENDING | no console |
| 9 | On-console CLI commands (`console_commands`) | PENDING | no console |
| 10 | Console and workstation cleanup (`cleanup`) | PENDING | no console |
| 11 | Evidence manifest | PENDING | no hardware run directory |
| 12 | Workflow evaluation | PENDING | no hardware run directory |
"""


def make_report(gate_overrides: dict[str, str] | None = None, extra: str = "") -> str:
    text = SAMPLE_TABLE
    for gate, status in (gate_overrides or {}).items():
        lines = []
        for line in text.splitlines():
            if gate in line.lower():
                parts = line.split("|")
                # cells: ['', ' # ', ' gate ', ' status ', ' evidence ', '']
                if len(parts) >= 5:
                    parts[3] = f" {status} "
                    line = "|".join(parts)
            lines.append(line)
        text = "\n".join(lines)
    return (
        "# p31 - PS4 hardware validation run (12-gate evidence)\n\n"
        "## Summary\n\n"
        "No physical PS4 console is reachable from the fleet, so no hardware gate PASS is claimed. "
        "All 12 gates are documented PENDING with the exact runbook commands the user must execute.\n\n"
        "## Findings\n\n"
        "The offline device tooling selftest passed 90/90 checks; expected sha256 "
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 is recorded as an empty-file reference.\n\n"
        "## Changes\n\n"
        "No runtime code changed; report and verifier evidence only.\n\n"
        + text
        + "\n## Handoff / Next steps\n\n"
        "Run on the user workstation:\n\n"
        "```\n"
        "python scripts/ps4/device/device_run.py plan 192.0.2.10 --run-id run1 --json\n"
        "python scripts/ps4/device/selftest.py\n"
        "```\n\n"
        + extra
        + "\n" + ("Additional context line for the 900 byte minimum.\n" * 8)
    )


def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return r.stdout.strip()


class ParseReportGatesTests(unittest.TestCase):
    def test_parses_all_twelve_pending(self) -> None:
        parsed = verify_p31.parse_report_gates(make_report())
        self.assertEqual(len(parsed), 12)
        for gate in verify_p31.GATE_IDS:
            self.assertEqual(parsed[gate]["status"], "PENDING", gate)
            self.assertFalse(parsed[gate]["ambiguous"], gate)

    def test_status_overrides(self) -> None:
        parsed = verify_p31.parse_report_gates(make_report({"gnm_firstlight": "PENDING", "saves": "FAIL"}))
        self.assertEqual(parsed["gnm_firstlight"]["status"], "PENDING")
        self.assertEqual(parsed["saves"]["status"], "FAIL")

    def test_evidence_cell_reset_pass_not_status(self) -> None:
        # "first-light: RESULT PASS" in an evidence cell must not be read as a
        # gate PASS status when the status cell says PENDING.
        parsed = verify_p31.parse_report_gates(make_report())
        self.assertEqual(parsed["gnm_firstlight"]["status"], "PENDING")
        self.assertEqual(parsed["ui_2d"]["status"], "PENDING")


class EndToEndTests(unittest.TestCase):
    def _repo(self, report_text: str | None, push_branch: bool = True) -> tuple[tempfile.TemporaryDirectory, Path, str]:
        td = tempfile.TemporaryDirectory(prefix="p31_verify_test_")
        repo = Path(td.name) / "repo"
        repo.mkdir()
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.email", "test@example.invalid")
        git(repo, "config", "user.name", "test")
        (repo / "README.md").write_text("base\n", encoding="utf-8")
        git(repo, "add", "README.md")
        git(repo, "commit", "-q", "-m", "base")
        base_sha = git(repo, "rev-parse", "HEAD")
        git(repo, "update-ref", "refs/remotes/origin/main", base_sha)
        if report_text is not None:
            git(repo, "checkout", "-q", "-b", "agent-7/p31")
            rep = repo / "reports" / "tasks" / "p31.md"
            rep.parent.mkdir(parents=True)
            rep.write_text(report_text, encoding="utf-8", newline="\n")
            git(repo, "add", "reports/tasks/p31.md")
            git(repo, "commit", "-q", "-m", "p31 report")
            sha = git(repo, "rev-parse", "HEAD")
            if push_branch:
                git(repo, "update-ref", "refs/remotes/origin/agent-7/p31", sha)
            git(repo, "checkout", "-q", "main")
        return td, repo, base_sha

    def test_truthful_all_pending_passes(self) -> None:
        td, repo, _ = self._repo(make_report())
        try:
            out = repo / "analysis" / "release_gate" / "p31_verify.json"
            rc = verify_p31.main(
                ["--repo", str(repo), "--out", str(out), "--skip-hardware-probe", "--skip-tests",
                 "--generated-utc", "2026-01-01T00:00:00Z"]
            )
            self.assertEqual(rc, 0)
            ev = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(ev["verdict"], "VERIFIED_TRUTHFUL")
            self.assertEqual(ev["gates_found_in_report"], 12)
            self.assertEqual(ev["gate_counts"], {"PENDING": 12})
            self.assertTrue(ev["gates_all_pending"])
            self.assertEqual(ev["hardware_status"], "PENDING_NO_CONSOLE_EVIDENCE")
            self.assertEqual(len(ev["pass_without_verified_evidence"]), 0)
        finally:
            td.cleanup()

    def test_pass_without_evidence_fails(self) -> None:
        td, repo, _ = self._repo(make_report({"boot": "PASS"}))
        try:
            out = repo / "p31_verify.json"
            rc = verify_p31.main(["--repo", str(repo), "--out", str(out), "--skip-hardware-probe", "--skip-tests"])
            self.assertEqual(rc, 2)
            ev = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(ev["verdict"], "FAILED")
            self.assertIn("boot", ev["pass_without_verified_evidence"])
        finally:
            td.cleanup()

    def test_missing_gate_fails(self) -> None:
        text = make_report().replace("| 7 | Saves (`saves`) | PENDING | no console |\n", "")
        td, repo, _ = self._repo(text)
        try:
            out = repo / "p31_verify.json"
            rc = verify_p31.main(["--repo", str(repo), "--out", str(out), "--skip-hardware-probe", "--skip-tests"])
            self.assertEqual(rc, 2)
            ev = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(ev["gates_missing_from_report"], ["saves"])
        finally:
            td.cleanup()

    def test_unchecked_box_fails(self) -> None:
        td, repo, _ = self._repo(make_report(extra="- [ ] operator must still run console gates\n"))
        try:
            out = repo / "p31_verify.json"
            rc = verify_p31.main(["--repo", str(repo), "--out", str(out), "--skip-hardware-probe", "--skip-tests"])
            self.assertEqual(rc, 2)
            ev = json.loads(out.read_text(encoding="utf-8"))
            self.assertIn("report_no_unchecked_boxes", [c["id"] for c in ev["checks"] if not c["ok"]])
        finally:
            td.cleanup()

    def test_committed_control_copy_with_crlf_normalized_manifest_hash(self) -> None:
        # Reproduces the p31 shape: raw run dir kept outside git (CRLF JSON),
        # committed copy LF-normalized by .gitattributes.  The manifest hash
        # must still be recognised as matching via line-ending normalisation.
        import hashlib
        with tempfile.TemporaryDirectory(prefix="p31_verify_copy_") as td:
            wt = Path(td)
            d = wt / "analysis" / "ps4" / "p31"
            d.mkdir(parents=True)
            raw_crlf = (
                '{\n  "schema": "x",\n  "hosts_scanned": 1,\n  "console_reachable": false\n}\n'
            ).replace("\n", "\r\n").encode()
            (d / "console_reachability.json").write_bytes(raw_crlf.replace(b"\r\n", b"\n"))
            manifest = {
                "schema": "dgps4.evidence.v1",
                "files": [
                    {
                        "path": "console_reachability.json",
                        "bytes": len(raw_crlf),
                        "sha256": hashlib.sha256(raw_crlf).hexdigest(),
                    },
                    {"path": "console_plan.json", "bytes": 10, "sha256": "0" * 64},
                ],
            }
            (d / "evidence_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            rel_files = [
                "analysis/ps4/p31/console_reachability.json",
                "analysis/ps4/p31/evidence_manifest.json",
            ]
            runs = verify_p31.evaluate_evidence_dirs(wt, "ref", wt, rel_files)
            self.assertEqual(len(runs), 1)
            r = runs[0]
            self.assertTrue(r["committed_control_copy"])
            self.assertFalse(r["console_pass_eligible"])
            self.assertEqual(r["manifest_listed_not_in_commit"], ["console_plan.json"])
            self.assertEqual(len(r["manifest_file_checks"]), 1)
            fc = r["manifest_file_checks"][0]
            self.assertTrue(fc["match"])
            self.assertEqual(fc["match_kind"], "line_ending_normalized_crlf")

    def test_missing_branch_returns_blocked(self) -> None:
        td, repo, _ = self._repo(None)
        try:
            out = repo / "p31_verify.json"
            rc = verify_p31.main(["--repo", str(repo), "--out", str(out), "--skip-hardware-probe", "--skip-tests"])
            self.assertEqual(rc, 3)
            ev = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(ev["verdict"], "BLOCKED_BRANCH_NOT_PUSHED")
            self.assertFalse(ev["branch_present"])
        finally:
            td.cleanup()


if __name__ == "__main__":
    unittest.main()
