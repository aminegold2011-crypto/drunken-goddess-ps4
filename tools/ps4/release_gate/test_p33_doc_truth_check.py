#!/usr/bin/env python3
"""Unit tests for p33_doc_truth_check.py (stdlib unittest, offline)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "p33_doc_truth_check.py"
_spec = importlib.util.spec_from_file_location("p33_doc_truth_check", TOOL)
assert _spec and _spec.loader
checker = importlib.util.module_from_spec(_spec)
sys.modules["p33_doc_truth_check"] = checker
_spec.loader.exec_module(checker)  # type: ignore[attr-defined]

VALID_SIGNOFF_ROWS = [
    ("1", "Boot / startup milestones (`boot`)"),
    ("2", "GNM first-light (`gnm_firstlight`)"),
    ("3", "2D UI first render (`ui_2d`)"),
    ("4", "Audio output (`audio`)"),
    ("5", "Video playback (`video`)"),
    ("6", "DualShock 4 input (`pad`)"),
    ("7", "Saves (`saves`)"),
    ("8", "Telemetry and fatal path (`telemetry_fatal`)"),
    ("9", "On-console CLI commands (`console_commands`)"),
    ("10", "Console and workstation cleanup (`cleanup`)"),
    ("11", "Evidence manifest"),
    ("12", "Workflow evaluation"),
]


def make_signoff(statuses=None) -> str:
    statuses = statuses or {str(i): "PENDING" for i in range(1, 13)}
    rows = "\n".join(
        f"| {n} | {label} | {statuses[n]} | evidence | - |" for n, label in VALID_SIGNOFF_ROWS
    )
    return f"""# PS4 hardware release sign-off

This table is the release gate for on-console PS4 validation of Drunken Goddess Reflux
(wave-5 reverse-engineered PS4 port). It is filled from a verified `device_run.py` run.

## Current status (as of 2026-12-30, waves 5 p29/p31/p33/p85)

**No physical PS4 hardware run has been executed yet.** All 12 gates are PENDING;
none may be signed off from offline tests alone.

| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |
| --- | --- | --- | --- | --- |
{rows}

## Hardware release sign-off record (fill on completion)

| Field | Value |
| --- | --- |
| Run ID | `<run-id>` |
| Date (UTC) | `<YYYY-MM-DDTHH:MM:SSZ>` |
| Console model / firmware | `<CUH-xxxx / exact FW>` |
| GoldHEN build / exploit entry | `<version / entry>` |
| Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256 | `<64 hex>` |
| Artifact `drunken_goddess.elf` SHA-256 (if used) | `<64 hex>` |
| Evidence manifest SHA-256 | `<64 hex>` |
| Startup profile | `skeleton` / `full-startup` |
| `device_run.py evaluate` overall | `<PASS>` (exit 0) |
| `device_run.py signoff --strict` | `<exit 0>` |
| Open risks / follow-ups | `<list>` |
| Signed off by | `<operator / integrator>` |

## Change log

| Date | Task | Change |
| --- | --- | --- |
| 2026-12-29 | `q06` | Created release sign-off table; all 12 hardware gates PENDING. |
| 2026-12-30 | `p31`/`p33` | Wave-5 reconciliation: p31 blocked attempt (0 PASS / 12 PENDING, manifest 8dc8e561…); no console evidence. |
"""


def make_notes(manifest_hash: str) -> str:
    return f"""# Drunken Goddess Reflux PS4 — wave-5 release notes (draft)

## Status

Release status: **not released / in progress**. The wave-5 port is not release-ready:
all 12 hardware release sign-off gates are **PENDING** (0 PASS / 0 FAIL / 12 PENDING)
because no PS4 console run has executed yet. `ps4-fake-pkg-v2.0` is NOT published.

## What works (verified on host / offline only)

- Host C++ build and CTest suites pass on the Windows/Linux developer hosts.
- Offline device helpers selftest 90/90; p31 attempt manifest verifies (attempt only).
- Documentation truth checker `tools/ps4/release_gate/p33_doc_truth_check.py` passes.

## PENDING / not verified

- All 12 hardware sign-off gates: boot, GNM first-light, 2D UI, audio, video, pad,
  saves, telemetry_fatal, console_commands, cleanup, manifest, evaluation.
- Final v2 bundle and full-mode fake PKG v2 (p30): NOT PUBLISHED; blocked on the
  wave-5 runtime ELF (p28/p29) and console validation (p31).
- Historical pre-wave5 artifacts (`ps4-fake-pkg-v1.0`, `bundle-uniform720-v1`) are
  not the final deliverable.

## Artifacts

- Reference bundle manifest (historical v1, not final): `analysis/bundle/manifest.json`
  sha256 `{manifest_hash}` (verified in-repo file hash).
- p31 attempt evidence manifest (host-only blocked attempt, external run dir):
  sha256 `8dc8e561a61d7d87c1ccfa9709f1d0fcc7f388d08e2c8cc8929d9af535b10776` (external
  attempt run dir; not console evidence).
- Final v2 bundle / PKG / split SHA256SUMS: NOT PUBLISHED (p30 pending).

## Reproduce

```powershell
python tools\\ci\\validate_repo.py --quick
python tools\\ps4\\release_gate\\p33_doc_truth_check.py --root .
python scripts\\ps4\\device\\selftest.py
python scripts\\ps4\\device\\device_run.py evaluate <run-dir> --full-startup --strict-frames --require-manifest --json
```
"""


def make_tree(root: Path) -> Path:
    (root / "docs" / "ps4").mkdir(parents=True)
    (root / "analysis" / "bundle").mkdir(parents=True)
    manifest = root / "analysis" / "bundle" / "manifest.json"
    manifest.write_text('{"schema": "fixture"}\n', encoding="utf-8")
    manifest_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()

    (root / "README.md").write_text(
        """# Drunken Goddess Reflux — wave-5 reverse-engineered PS4 port

Wave 5 supersedes the wave 1–4 clean-room prototype. See
[docs/ps4/real_port_plan.md](docs/ps4/real_port_plan.md) and
[docs/project_status.md](docs/project_status.md).

Status: wave 5 is **in progress** and **not release-ready**; 12 hardware gates are
**PENDING** because no PS4 console run exists. Wave 1–4 reached 141/141 board tasks
done, which did not imply a playable game.

- [Release notes](RELEASE_NOTES.md)
- [Hardware sign-off](docs/ps4/release_signoff.md)
""",
        encoding="utf-8",
    )
    (root / "docs" / "project_status.md").write_text(
        """# Project status — wave 5

Snapshot 2026-12-30. Wave 5 replaces the clean-room guesswork with recovered logic
and original assets. Hardware gates: 12 PENDING, 0 PASS. p31 attempted validation
and found no console reachable (blocked).

## What works (host verified)

Host tests and offline helpers pass; see [plan](ps4/real_port_plan.md) and
[sign-off](ps4/release_signoff.md).

## Reproduce

```powershell
python tools\\ci\\validate_repo.py --quick
python tools\\ps4\\release_gate\\p33_doc_truth_check.py --root .
```
""",
        encoding="utf-8",
    )
    (root / "docs" / "ps4" / "real_port_plan.md").write_text(
        """# Wave-5 real port plan

Status update 2026-12-30: wave 5 spans p01-p85 including the p85 final release gate.
All 12 hardware gates remain PENDING; see [sign-off](release_signoff.md).
""",
        encoding="utf-8",
    )
    (root / "docs" / "RELEASE_GAPS.md").write_text(
        """# Wave-5 release gap register (p32)

Audit date 2026-12-30, wave-5 p32 audit. Base tree: abc1234 wave-5 audit.
All 12 hardware gates PENDING. Historical c8edad6 is the superseded wave-4 baseline.
""",
        encoding="utf-8",
    )
    (root / "docs" / "ps4" / "release_signoff.md").write_text(make_signoff(), encoding="utf-8")
    (root / "RELEASE_NOTES.md").write_text(make_notes(manifest_hash), encoding="utf-8")
    return root


class P33DocTruthCheckTests(unittest.TestCase):
    def run_tool(self, root: Path, console_run_dir: Path | None = None):
        return checker.run_check(root, console_run_dir)

    def test_valid_fixture_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            report = self.run_tool(root)
            self.assertEqual(report["verdict"], "PASS", json.dumps(report["violations"], indent=1))
            self.assertEqual(report["violation_counts"]["total"], 0)
            self.assertEqual(report["signoff"]["counts"]["PENDING"], 12)
            self.assertTrue(report["signoff"]["all_pending"])
            self.assertFalse(report["console_evidence"]["valid_console_evidence"])

    def test_pass_row_without_console_evidence_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            statuses = {str(i): "PENDING" for i in range(1, 13)}
            statuses["1"] = "PASS"
            (root / "docs" / "ps4" / "release_signoff.md").write_text(make_signoff(statuses), encoding="utf-8")
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("false_pass_without_console_evidence", codes)
            self.assertIn("signoff_not_truthfully_pending", codes)

    def test_fabricated_record_sha_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            path = root / "docs" / "ps4" / "release_signoff.md"
            text = path.read_text(encoding="utf-8").replace("`<64 hex>`", "`" + "a" * 64 + "`", 1)
            path.write_text(text, encoding="utf-8")
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("signoff_record_fabricated_value", codes)

    def test_cleanroom_readme_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            path = root / "README.md"
            path.write_text("Clean-room PS4 port of Drunken Goddess Reflux\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("cleanroom_current_wording", codes)

    def test_stale_project_status_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            path = root / "docs" / "project_status.md"
            path.write_text(path.read_text(encoding="utf-8") + "\n28 task reports are present at commit 5409753.\n", encoding="utf-8")
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("project_status_stale_statement", codes)

    def test_missing_release_notes_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            (root / "RELEASE_NOTES.md").unlink()
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("missing_release_notes", codes)

    def test_v2_publication_claim_without_manifest_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            path = root / "RELEASE_NOTES.md"
            path.write_text(path.read_text(encoding="utf-8") + "\nps4-fake-pkg-v2.0 is published and available now.\n", encoding="utf-8")
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("release_notes_v2_unsubstantiated", codes)

    def test_negated_v2_publication_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            text = (root / "RELEASE_NOTES.md").read_text(encoding="utf-8")
            self.assertIn("NOT published", text)
            report = self.run_tool(root)
            self.assertEqual(report["verdict"], "PASS", json.dumps(report["violations"], indent=1))

    def test_missing_markdown_link_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            path = root / "README.md"
            path.write_text(path.read_text(encoding="utf-8") + "\nSee [missing](docs/nope.md).\n", encoding="utf-8")
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("markdown_link_missing", codes)

    def test_board_done_claim_without_caveat_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            path = root / "README.md"
            path.write_text(path.read_text(encoding="utf-8") + "\nBoard status: 141/141 done.\n", encoding="utf-8")
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("board_done_implies_playable", codes)

    def test_console_run_dir_allows_pass_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = make_tree(tmp_path / "repo")
            run = tmp_path / "run"
            (run / "logs").mkdir(parents=True)
            (run / "captures").mkdir(parents=True)
            (run / "logs" / "telemetry.log").write_text("[telemetry] process_start\n", encoding="utf-8")
            (run / "captures" / "ui_2d.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (run / "captures" / "gnm_firstlight.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (run / "evidence_manifest.json").write_text(json.dumps({"files": [{"path": "logs/telemetry.log"}]}), encoding="utf-8")
            statuses = {str(i): "PASS" for i in range(1, 13)}
            (root / "docs" / "ps4" / "release_signoff.md").write_text(make_signoff(statuses), encoding="utf-8")
            report = self.run_tool(root, run)
            self.assertTrue(report["console_evidence"]["valid_console_evidence"])
            self.assertEqual(report["verdict"], "PASS", json.dumps(report["violations"], indent=1))

    def test_json_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            first = json.dumps(self.run_tool(root), sort_keys=True)
            second = json.dumps(self.run_tool(root), sort_keys=True)
            self.assertEqual(first, second)

    def test_usage_error_missing_root(self) -> None:
        self.assertEqual(checker.main(["--root", "Z:\\no\\such\\dir\\for\\p33"]), 2)

    def test_unresolved_hash_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            path = root / "RELEASE_NOTES.md"
            path.write_text(
                path.read_text(encoding="utf-8") + "\n- random unlabelled digest `" + "ab" * 32 + "`\n",
                encoding="utf-8",
            )
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("release_notes_unresolved_hash", codes)

    def test_evidence_recorded_hash_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            digest = "ab" * 32
            release_dir = root / "analysis" / "release"
            release_dir.mkdir(parents=True)
            (release_dir / "release_snapshot.json").write_text(
                json.dumps({"schema": "fixture.release.v1", "generated_utc": "2026-12-30T00:00:00Z", "sha256": digest}),
                encoding="utf-8",
            )
            path = root / "RELEASE_NOTES.md"
            path.write_text(
                path.read_text(encoding="utf-8") + f"\n- payload file `x.bin` sha256 `{digest}`\n",
                encoding="utf-8",
            )
            report = self.run_tool(root)
            self.assertEqual(report["verdict"], "PASS", json.dumps(report["violations"], indent=1))
            self.assertEqual(report["release_notes"]["hashes"]["evidence_matched"], 1)

    def test_evidence_json_without_schema_not_trusted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            digest = "cd" * 32
            release_dir = root / "analysis" / "release"
            release_dir.mkdir(parents=True)
            (release_dir / "release_snapshot.json").write_text(json.dumps({"sha256": digest}), encoding="utf-8")
            path = root / "RELEASE_NOTES.md"
            path.write_text(
                path.read_text(encoding="utf-8") + f"\n- payload file `x.bin` sha256 `{digest}`\n",
                encoding="utf-8",
            )
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("release_notes_unresolved_hash", codes)

    def test_branch_context_hash_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            digest = "ef" * 32
            path = root / "RELEASE_NOTES.md"
            path.write_text(
                path.read_text(encoding="utf-8")
                + "\nVerified on branch `agent-46/p84` at pin `1234567` (not merged to `main`):\n"
                + f"plan JSON SHA-256 `{digest}`\n",
                encoding="utf-8",
            )
            report = self.run_tool(root)
            self.assertEqual(report["verdict"], "PASS", json.dumps(report["violations"], indent=1))
            self.assertGreaterEqual(report["release_notes"]["hashes"]["context_labelled"], 1)
            self.assertEqual(report["release_notes"]["hashes"]["unresolved"], 0)

    def test_labelled_historical_gaps_base_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            (root / "docs" / "RELEASE_GAPS.md").write_text(
                "# Release gaps\n\n"
                "> **HISTORICAL WAVE-4 AUDIT**, retained for provenance. Not a wave-5 audit.\n"
                "> **Base tree:** `origin/main` @ `c8edad6d8d31fed35eca24fefcb8597af090f761`\n",
                encoding="utf-8",
            )
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertNotIn("release_gaps_stale_base", codes)
            self.assertNotIn("release_gaps_stale_wave4", codes)

    def test_unlabelled_gaps_base_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            (root / "docs" / "RELEASE_GAPS.md").write_text(
                "# Release gaps\n\nWave 5 notes pending.\n\nBase tree c8edad6 (current).\n",
                encoding="utf-8",
            )
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("release_gaps_stale_base", codes)

    def test_plan_reconciliation_snapshot_wording_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            (root / "docs" / "ps4" / "real_port_plan.md").write_text(
                "# Wave-5 plan\n\nDate: 2026-12-29; reconciled 2026-12-30T13:52Z.\n"
                "## 0. Reconciliation snapshot (2026-12-30T13:52Z)\n\np01-p85; all 12 gates PENDING.\n",
                encoding="utf-8",
            )
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertNotIn("plan_missing_status_update", codes)

    def test_old_artifact_historical_context_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            path = root / "RELEASE_NOTES.md"
            path.write_text(
                path.read_text(encoding="utf-8")
                + "\nThe published game artifacts are historical wave-4 artifacts:\n\n"
                + "- `ps4-fake-pkg-v1.0` packages the old prototype service shell.\n",
                encoding="utf-8",
            )
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertNotIn("release_notes_old_artifact_unlabelled", codes)

    def test_old_artifact_unlabelled_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(Path(tmp))
            path = root / "RELEASE_NOTES.md"
            path.write_text(
                path.read_text(encoding="utf-8") + "\nFeature highlight: `bundle-uniform720-v1` is our deliverable.\n",
                encoding="utf-8",
            )
            report = self.run_tool(root)
            codes = {v["code"] for v in report["violations"]}
            self.assertIn("release_notes_old_artifact_unlabelled", codes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
