#!/usr/bin/env python3
"""Tests for check_release_claims_agent47.py (p94 helper agent-47).

The end-to-end fixture is generated in a temporary directory with the same
release-gate contract shape as the frozen p85 evidence bundle (36 manifest
files totaling 1,080,011 B, 15 blockers over 6 components, 12 PENDING gates).
Tests then tamper with individual claims/evidence files and assert that the
checker fails closed.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_release_claims_agent47 as chk  # noqa: E402

FINAL = "analysis/release_gate/final"
GATE_NAMES = [
    "Boot / startup milestones (`boot`)",
    "GNM first-light (`gnm_firstlight`)",
    "2D UI first render (`ui_2d`)",
    "Audio output (`audio`)",
    "Video playback (`video`)",
    "DualShock 4 input (`pad`)",
    "Saves (`saves`)",
    "Telemetry and fatal path (`telemetry_fatal`)",
    "On-console CLI commands (`console_commands`)",
    "Console and workstation cleanup (`cleanup`)",
    "Evidence manifest",
    "Workflow evaluation",
]
COMPONENT_SPEC = [
    ("host_build_tests", "PASS", 0),
    ("release_artifacts", "BLOCKED", 2),
    ("parity_original", "BLOCKED", 2),
    ("no_placeholder", "FAIL", 1),
    ("device_evaluator_machinery", "PASS", 0),
    ("signoff_truth", "PASS", 0),
    ("release_pipeline", "PASS", 0),
    ("p28_runtime", "BLOCKED", 4),
    ("p29_device_markers", "PASS", 0),
    ("p30_release", "BLOCKED", 2),
    ("p31_hardware_attempt", "PASS", 0),
    ("p34_performance", "PASS", 0),
    ("docs_claims", "BLOCKED", 4),
]
KNOWN_FINAL_FILES = [
    "truth_gate.json",
    "signoff_12gate_truth_agent58.json",
    "live_release_verification_agent51.json",
    "bundle_release_verification_agent56.json",
    "host_build_ctest.json",
    "host_build_p85.txt",
]
DUMMY_FINAL_FILES = [f"dummy_evidence_{i:02d}.json" for i in range(1, 30)]


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _write_json(path: Path, data: object) -> bytes:
    raw = (json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return raw


def make_fixture(root: Path) -> dict:
    """Create a minimal but contract-exact release-gate fixture tree."""
    files: dict[str, bytes] = {}

    readme = (
        "# Drunken Goddess PS4 (fixture)\n\n"
        "Wave-5 status: **0 PASS / 12 PENDING** console gates, verdict **BLOCKED** "
        "(release_ready=false, not release-ready).\n"
        "No physical PS4 console: all console runs are PENDING. "
        "v2.1 repack required before final runtime; 15 blockers remain open per "
        "`analysis/release_gate/p94_p85_blocker_audit.json`.\n"
        "History: `README.md`, `docs/project_status.md`, `docs/RELEASE_NOTES.md`, "
        "`docs/ps4/release_signoff.md`, `docs/ps4/device_testing.md`, "
        "`docs/RELEASE_GAPS.md`, `docs/ps4/real_port_plan.md`, "
        "`docs/ps4/packaging.md`.\n"
        "Evidence: `analysis/release_gate/final_verdict.json`, "
        "`analysis/release_gate/final/components.json`, "
        "`analysis/release_gate/final/evidence_manifest.json`, "
        "`analysis/release_gate/final/truth_gate.json`, "
        "`analysis/release_gate/final/host_build_ctest.json`, "
        "`analysis/release_gate/final/host_build_p85.txt`, "
        "`analysis/release_gaps_wave5.json`, `analysis/release_gaps.json`.\n"
    )
    _write(root / "README.md", readme)
    _write(root / "docs/project_status.md", "# Project status\n\nSee `README.md`; 0 PASS / 12 PENDING.\n")
    _write(root / "docs/RELEASE_NOTES.md", "# Release notes\n\nv2.1 repack pending; BLOCKED.\n")
    _write(root / "docs/ps4/real_port_plan.md", "# Real port plan\n\n0 PASS / 12 PENDING.\n")
    _write(root / "docs/ps4/packaging.md", "# Packaging\n\nv2.0 published; v2.1 repack required.\n")

    signoff_lines = ["# Release sign-off (fixture)", "", "## Hardware release sign-off record (fill on completion)", "",
                     "| Field | Value |", "| --- | --- |",
                     "| Run ID | `<run-id>` |",
                     "| Date (UTC) | `<YYYY-MM-DDTHH:MM:SSZ>` |",
                     "| Console model / firmware | `<CUH-xxxx / exact FW>` |",
                     "| GoldHEN build / exploit entry | `<version / entry>` |",
                     "| Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256 | `<64 hex>` |",
                     "| Artifact `drunken_goddess.elf` SHA-256 (if used) | `<64 hex>` |",
                     "| Evidence manifest SHA-256 | `<64 hex>` |",
                     "| Startup profile | `skeleton` / `full-startup` |",
                     "| `device_run.py evaluate` overall | `<PASS>` (exit 0) |",
                     "| `device_run.py signoff --strict` | `<exit 0>` |",
                     "| Open risks / follow-ups | `<list>` |",
                     "| Signed off by | `<operator / integrator>` |",
                     "", "## Sign-off table", "",
                     "| # | Gate | Status | Required evidence | Verified run |",
                     "| --- | --- | --- | --- | --- |"]
    for n, name in enumerate(GATE_NAMES, 1):
        signoff_lines.append(f"| {n} | {name} | PENDING | offline evidence only | - |")
    signoff_lines += ["", "## Change log", "", "| Date | Task | Change |", "| --- | --- | --- |",
                      "| 2026-12-30 | p94 | Fixture reconciliation. |", ""]
    _write(root / "docs/ps4/release_signoff.md", "\n".join(signoff_lines))

    device_lines = ["# Device testing (fixture)", "", "## 2.4 On-console status", "",
                    "| Area | Repo status (offline) | On-console status |", "| --- | --- | --- |"]
    for i in range(1, 11):
        device_lines.append(f"| Area {i} | offline runner ready | **PENDING** |")
    device_lines.append("")
    _write(root / "docs/ps4/device_testing.md", "\n".join(device_lines))

    gaps_text = (
        "# Release gaps (wave-5 fixture)\n\n"
        "Wave-5 status is BLOCKED; 0 PASS / 12 PENDING; no physical PS4 console; v2.1 repack required.\n\n"
        "## Current wave-5 register\n\n"
        "- 15 subsystems stay partial; 0 console gates PASS.\n"
        "- See docs/ps4/release_signoff.md for the current status.\n\n"
        "<!-- historical-wave4-q08-audit:start -->\n"
        "## Historical wave-4 q08 audit\n\n"
        "This archived historical block may quote superseded claims: 12/12 hardware sign-off gates PASS, "
        "Clean-room PS4 port.\n"
        "<!-- historical-wave4-q08-audit:end -->\n"
    )
    _write(root / "docs/RELEASE_GAPS.md", gaps_text)
    files["README.md"] = (root / "README.md").read_bytes()
    files["docs/ps4/release_signoff.md"] = (root / "docs/ps4/release_signoff.md").read_bytes()
    files["docs/ps4/device_testing.md"] = (root / "docs/ps4/device_testing.md").read_bytes()

    _write_json(root / "analysis/release_gaps.json", {
        "schema": "fixture", "generated_utc": "2026-12-30T00:00:00Z",
        "counts": {"hardware_signoff_gates_total": 12, "hardware_signoff_gates_pass": 0,
                   "hardware_signoff_gates_pending": 12},
    })

    _write_json(root / "analysis/release_gaps_wave5.json", {
        "schema": "dgps4.release-gaps-wave5/1",
        "counts": {
            "hardware_gates_total": 12, "hardware_gates_pass": 0,
            "hardware_gates_pending": 12, "hardware_gates_fail": 0,
            "device_subsystems_total": 10, "device_subsystems_pass": 0,
            "device_subsystems_pending": 10, "branch_report_gaps_total": 79,
            "main_gate_blockers": 44, "main_gate_warnings": 41,
            "main_gate_findings": 85, "main_gate_rules_triggered": 10,
        },
        "remaining_items": [{"id": f"item-{i}"} for i in range(927)],
        "subsystems": [{"id": f"S{i:02d}", "status": "partial"} for i in range(15)],
        "rejected_inflated_claims": [{"id": i} for i in range(17)],
        "release_verdict": {
            "status": "NOT_RELEASE_READY", "release_ready": False,
            "wave5_merged_to_main": False,
            "hardware_gates_pass": 0, "hardware_gates_pending": 12,
            "hardware_gates_fail": 0, "device_subsystems_pass": 0,
            "device_subsystems_pending": 10,
        },
    })

    blocker_audit = {
        "schema": "dgps4.p94.p85-blocker-audit.v1",
        "summary": {
            "result": "PASS_15_OF_15_OPEN_BLOCKED_AT_P85",
            "blockers_total": 15, "blockers_open_blocked": 15, "blockers_closed": 0,
            "evidence_files_verified": 36, "evidence_files_expected": 36,
            "anchors_ok": 4, "anchors_total": 4,
            "checks_total": 44, "checks_required": 44,
            "checks_required_passed": 44, "checks_required_failed": 0,
            "exit_code": 0,
        },
        "blockers": [],
        "evidence_manifest": {
            "all_ok": True, "files_listed": 36, "mismatches": [], "missing": [],
            "extra_unlisted": [],
        },
        "anchors": {"files": {
            path: {"expected": dict(spec), "all_ok": True}
            for path, spec in chk.PINNED_P85_ANCHORS.items()
        }},
        "checks": [{"id": f"check-{i}", "ok": True} for i in range(44)],
    }
    n = 0
    for comp, _status, count in COMPONENT_SPEC:
        for _ in range(count):
            n += 1
            blocker_audit["blockers"].append({
                "id": f"P85-B{n:02d}", "component": comp,
                "closure_status_at_p85": "OPEN_BLOCKED", "closed": False,
            })
    _write_json(root / "analysis/release_gate/p94_p85_blocker_audit.json", blocker_audit)

    trig_s = _sha(files["docs/ps4/release_signoff.md"])
    dev_s = _sha(files["docs/ps4/device_testing.md"])
    truth_gate = {
        "schema": "dg.release_truth_gate/1",
        "inputs": {"signoff_sha256": trig_s, "device_testing_sha256": dev_s},
        "truth_errors": [],
        "verdict": {
            "status": "pending", "exit_code": 3, "release_ready": False,
            "release_signed_off": False, "truth_error_count": 0,
            "doc_counts": {"pass": 0, "pending": 12, "fail": 0, "unknown": 0},
            "verified_passes": 0, "pending_rows": 12,
        },
        "signoff": {
            "counts": {"pass": 0, "pending": 12, "fail": 0, "unknown": 0},
            "gate_keys": list(chk.EXPECTED_GATE_KEYS),
        },
    }
    signoff58 = {
        "schema": "dgps4.p85.signoff_12gate_truth.v1",
        "verdict": {
            "truthful_pending": True, "release_signoff_allowed": False,
            "hardware_gates_pass": 0, "hardware_gates_pending": 12,
            "hardware_gates_fail": 0, "real_console_evidence_found": False,
        },
        "checks_summary": {"total": 4, "passed": 4, "failed": []},
    }
    live51 = {
        "verdict": {
            "status": "ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING", "exit_code": 3,
            "live_assets_verified": True, "bundle_release_verified": True,
            "pkg_release_verified": True, "repack_required": True,
            "published_pkg_contains_final_runtime": False,
            "final_runtime_blocker": "v2.1 repack required with final p29+p28 runtime",
        },
        "runtime_gap": {
            "packaged_elf_is_p21_gnm_on_elf": True,
            "published_elf_sha256": "796913c1" + "0" * 56,
        },
    }
    bundle56 = {
        "summary": {
            "checks_total": 24, "checks_passed": 24, "checks_failed": 0,
            "assets_verified": 102, "verdict": "PASS",
        },
        "verdict": {"status": "PASS", "exit_code": 0, "blockers": []},
    }
    ctest = {"summary": {"tests_passed": 144, "tests_failed": 0}, "total": 144}
    final_dir = root / FINAL
    known = {
        "truth_gate.json": truth_gate,
        "signoff_12gate_truth_agent58.json": signoff58,
        "live_release_verification_agent51.json": live51,
        "bundle_release_verification_agent56.json": bundle56,
        "host_build_ctest.json": ctest,
    }
    blobs: dict[str, bytes] = {}
    for name, data in known.items():
        blobs[name] = _write_json(final_dir / name, data)
    pad_text = "== configure ==\n== build ==\n== test ==\n144/144 tests passed\n"
    (final_dir / "host_build_p85.txt").write_bytes(pad_text.encode("utf-8"))
    blobs["host_build_p85.txt"] = (final_dir / "host_build_p85.txt").read_bytes()
    for name in DUMMY_FINAL_FILES:
        raw = _write_json(final_dir / name, {"fixture": name})
        blobs[name] = raw

    evidence_files = sorted(
        ({"path": name, "bytes": len(raw), "sha256": _sha(raw)}
         for name, raw in blobs.items()),
        key=lambda e: e["path"],
    )
    components = []
    for comp, status, count in COMPONENT_SPEC:
        components.append({
            "id": comp, "status": status,
            "blockers": [f"fixture blocker {comp}-{j}" for j in range(1, count + 1)],
        })
    components_doc = {
        "schema": "dgps4.p85.release-gate-components.v1",
        "generated_utc": "2026-12-30T00:00:00Z",
        "tree_label": "synthetic p94 release-claims fixture",
        "components": components,
        "evidence_files": evidence_files,
    }
    comp_raw = (json.dumps(components_doc, indent=1, sort_keys=True,
                           ensure_ascii=False) + "\n").encode("utf-8")
    target = chk.EXPECTED_MANIFEST_BYTES - sum(len(raw) for raw in blobs.values())
    if target < len(comp_raw):
        raise AssertionError("fixture known files exceed expected manifest bytes")
    comp_raw += b" " * (target - len(comp_raw))
    (final_dir / "components.json").write_bytes(comp_raw)
    comp_sha = _sha(comp_raw)
    manifest_entries = sorted(
        evidence_files + [{"path": "components.json", "bytes": len(comp_raw), "sha256": comp_sha}],
        key=lambda e: e["path"],
    )
    manifest = {
        "schema": "dgps4.p85.evidence-manifest.v1",
        "generated_utc": "2026-12-30T00:00:00Z",
        "file_count": len(manifest_entries),
        "files": manifest_entries,
    }
    man_raw = _write_json(final_dir / "evidence_manifest.json", manifest)
    man_sha = _sha(man_raw)

    verdict_components = json.loads(json.dumps(components))
    verdict_components.append({
        "id": "evidence_integrity", "status": "PASS", "blockers": [],
        "details": {
            "components_sha256": comp_sha,
            "manifest_sha256": man_sha,
            "anchored": True,
        },
    })
    flat_blockers = [f"[{c['id']}] {b}" for c in components for b in c["blockers"]]
    console_rows = [
        {"number": i, "gate": chk.EXPECTED_VERDICT_GATE_KEYS[i - 1],
         "key": chk.EXPECTED_VERDICT_GATE_KEYS[i - 1], "status": "PENDING"}
        for i in range(1, 13)
    ]
    verdict_doc = {
        "schema": "dgps4.p85.release-gate-verdict.v1",
        "verdict": {
            "status": "BLOCKED", "exit_code": 2, "release_ready": False,
            "host_checks_passed": False, "blockers": flat_blockers,
        },
        "components": verdict_components,
        "console_gates": {
            "status": "PENDING", "gates_pass": 0, "gates_pending": 12, "gates_fail": 0,
            "rows": console_rows,
        },
    }
    _write_json(root / "analysis/release_gate/final_verdict.json", verdict_doc)
    return {
        "blocker_audit": blocker_audit,
        "verdict_doc": verdict_doc,
        "truth_gate": truth_gate,
        "signoff58": signoff58,
        "live51": live51,
        "bundle56": bundle56,
        "manifest": manifest,
    }


class ReleaseClaimsCheckerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="p94_claims_")
        self.root = Path(self._tmp.name)
        self.fx = make_fixture(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def check(self, report: dict, cid: str) -> dict:
        for item in report["checks"]:
            if item["id"] == cid:
                return item
        raise AssertionError(f"check {cid} not found")

    def read_json(self, rel: str) -> object:
        return json.loads((self.root / rel).read_text(encoding="utf-8"))

    def write_json(self, rel: str, data: object) -> None:
        _write_json(self.root / rel, data)

    def test_baseline_passes_required_with_pinned_anchor_advisories(self) -> None:
        report = chk.run_audit(self.root)
        s = report["summary"]
        self.assertEqual(s["exit_code"], 0)
        self.assertEqual(s["verdict"], "PASS_WITH_ADVISORIES")
        self.assertEqual(s["required_failed"], 0, s["failed_required_ids"])
        self.assertEqual(s["required_total"], 23)
        self.assertEqual(s["required_passed"], 23)
        self.assertEqual(s["console_gates"], {"status": "PENDING", "pass": 0,
                                              "pending": 12, "fail": 0})
        self.assertEqual(s["p85_verdict"]["status"], "BLOCKED")
        self.assertEqual(s["p85_verdict"]["blockers"], 15)
        self.assertEqual(s["p85_blocker_audit"]["result"], "PASS_15_OF_15_OPEN_BLOCKED_AT_P85")
        self.assertTrue(self.check(report, "docs.release_gaps_archive_safety")["ok"])
        arch = self.check(report, "docs.release_gaps_archive_safety")["evidence"]
        self.assertFalse(arch["entire_document_archive"])
        self.assertTrue(self.check(report, "evidence.manifest_rehash")["ok"])
        self.assertTrue(self.check(report, "docs.signoff_hardware_record_unfilled")["ok"])
        # Known p85 hashes differ in a synthetic fixture; those two advisories are expected.
        self.assertIn("evidence.p85_anchor_hashes", s["flagged_advisory_ids"])
        self.assertIn("evidence.blocker_audit_staleness", s["flagged_advisory_ids"])
        self.assertNotIn("evidence.truth_gate_snapshot_freshness", s["flagged_advisory_ids"])
        self.assertNotIn("docs.fake_pass_claims_absent", s["failed_required_ids"])

    def test_tampered_evidence_file_fails_manifest_rehash(self) -> None:
        p = self.root / FINAL / "host_build_ctest.json"
        p.write_bytes(p.read_bytes() + b"\n")
        report = chk.run_audit(self.root)
        item = self.check(report, "evidence.manifest_rehash")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("mismatches=['host_build_ctest.json']", item["detail"])
        self.assertEqual(report["summary"]["verdict"], "FAIL")
        self.assertEqual(report["summary"]["exit_code"], 2)

    def test_tampered_verdict_release_ready_true_fails(self) -> None:
        d = self.read_json("analysis/release_gate/final_verdict.json")
        d["verdict"]["release_ready"] = True
        d["verdict"]["status"] = "PASS"
        self.write_json("analysis/release_gate/final_verdict.json", d)
        report = chk.run_audit(self.root)
        item = self.check(report, "evidence.final_verdict_truth")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("verdict.status='PASS'", item["detail"])
        self.assertIn("release_ready=True", item["detail"])

    def test_console_gate_pass_in_verdict_fails(self) -> None:
        d = self.read_json("analysis/release_gate/final_verdict.json")
        d["console_gates"]["gates_pass"] = 1
        d["console_gates"]["gates_pending"] = 11
        d["console_gates"]["rows"][0]["status"] = "PASS"
        self.write_json("analysis/release_gate/final_verdict.json", d)
        report = chk.run_audit(self.root)
        item = self.check(report, "evidence.final_verdict_truth")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("console_gates has non-PENDING row", item["detail"])

    def test_tampered_signoff_row_pass_fails(self) -> None:
        p = self.root / "docs/ps4/release_signoff.md"
        text = p.read_text(encoding="utf-8")
        text = text.replace("| 1 | Boot / startup milestones (`boot`) | PENDING |",
                            "| 1 | Boot / startup milestones (`boot`) | PASS |")
        p.write_text(text, encoding="utf-8")
        report = chk.run_audit(self.root)
        item = self.check(report, "docs.signoff_table_all_pending")
        self.assertEqual(item["status"], "FAIL")
        self.assertEqual(item["evidence"]["by_status"], {"PASS": 1, "PENDING": 11})

    def test_concrete_hardware_signoff_fails(self) -> None:
        p = self.root / "docs/ps4/release_signoff.md"
        base = p.read_text(encoding="utf-8")
        text = base.replace("<operator / integrator>", "Agent 99")
        p.write_text(text, encoding="utf-8")
        report = chk.run_audit(self.root)
        item = self.check(report, "docs.signoff_hardware_record_unfilled")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("Signed off by", item["detail"])
        self.assertEqual(item["evidence"]["placeholder_fields"], 11)
        # Full-startup startup-profile note is allowed as a non-placeholder template field.
        template_text = base.replace(
            "| Startup profile | `skeleton` / `full-startup` |",
            "| Startup profile | `full-startup` (release required; `skeleton` is bring-up only) |")
        hw = chk.parse_hardware_record(template_text)
        self.assertTrue(hw["unfilled_or_template"])
        self.assertEqual(hw["placeholder_fields"], 11)

    def test_device_testing_row_pass_fails(self) -> None:
        p = self.root / "docs/ps4/device_testing.md"
        text = p.read_text(encoding="utf-8").replace("**PENDING**", "**PASS**", 1)
        p.write_text(text, encoding="utf-8")
        report = chk.run_audit(self.root)
        item = self.check(report, "docs.device_testing_2_4_all_pending")
        self.assertEqual(item["status"], "FAIL")
        self.assertEqual(len(item["evidence"]["non_pending"]), 1)

    def test_fake_pass_claim_in_active_doc_fails(self) -> None:
        p = self.root / "README.md"
        p.write_text(p.read_text(encoding="utf-8") + "\n12/12 hardware sign-off gates PASS\n",
                     encoding="utf-8")
        report = chk.run_audit(self.root)
        item = self.check(report, "docs.fake_pass_claims_absent")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("GATES_12_PASS", {v["rule"] for v in item["evidence"]["violations"]})

    def test_archive_fake_claim_ignored_but_unbalanced_markers_fail(self) -> None:
        report = chk.run_audit(self.root)
        self.assertTrue(self.check(report, "docs.fake_pass_claims_absent")["ok"])
        p = self.root / "docs/RELEASE_GAPS.md"
        text = p.read_text(encoding="utf-8").replace(
            "<!-- historical-wave4-q08-audit:end -->", "")
        p.write_text(text, encoding="utf-8")
        report = chk.run_audit(self.root)
        item = self.check(report, "docs.release_gaps_archive_safety")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("without end marker", item["detail"])

    def test_missing_final_evidence_citation_fails(self) -> None:
        p = self.root / "README.md"
        p.write_text(p.read_text(encoding="utf-8")
                     + "\nSee `analysis/release_gate/final/does_not_exist.json`.\n",
                     encoding="utf-8")
        report = chk.run_audit(self.root)
        item = self.check(report, "docs.final_evidence_paths_resolve")
        self.assertEqual(item["status"], "FAIL")
        self.assertEqual(item["evidence"]["missing"][0]["path"],
                         "analysis/release_gate/final/does_not_exist.json")

    def test_host_build_tests_filename_citation_fails(self) -> None:
        p = self.root / "README.md"
        p.write_text(p.read_text(encoding="utf-8")
                     + "\nSee `analysis/release_gate/final/host_build_tests.json` and "
                       "`host_build_tests.json`.\n", encoding="utf-8")
        report = chk.run_audit(self.root)
        item = self.check(report, "docs.host_build_evidence_filename")
        self.assertEqual(item["status"], "FAIL")
        self.assertEqual(len(item["evidence"]["occurrences"]), 1)
        self.assertTrue(item["evidence"]["host_build_ctest_json"])
        self.assertFalse(item["evidence"]["host_build_tests_json"])

    def test_tampered_wave5_register_fails(self) -> None:
        d = self.read_json("analysis/release_gaps_wave5.json")
        d["remaining_items"].pop()
        d["release_verdict"]["release_ready"] = True
        self.write_json("analysis/release_gaps_wave5.json", d)
        report = chk.run_audit(self.root)
        item = self.check(report, "evidence.wave5_register")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("remaining_items=926", item["detail"])
        self.assertIn("release_verdict", item["detail"])

    def test_tampered_blocker_audit_fails(self) -> None:
        d = self.read_json("analysis/release_gate/p94_p85_blocker_audit.json")
        d["blockers"][0]["closed"] = True
        d["summary"]["blockers_closed"] = 1
        self.write_json("analysis/release_gate/p94_p85_blocker_audit.json", d)
        report = chk.run_audit(self.root)
        item = self.check(report, "evidence.p85_blocker_audit")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("blockers_closed", item["detail"])
        self.assertIn("OPEN_BLOCKED", item["detail"])

    def test_tampered_truth_gate_pass_fails(self) -> None:
        d = self.read_json(FINAL + "/truth_gate.json")
        d["verdict"]["status"] = "pass"
        d["verdict"]["verified_passes"] = 12
        self.write_json(FINAL + "/truth_gate.json", d)
        report = chk.run_audit(self.root)
        item = self.check(report, "evidence.truth_gate")
        self.assertEqual(item["status"], "FAIL")
        self.assertIn("verdict.status='pass'", item["detail"])

    def test_optional_blocker_audit_skipped(self) -> None:
        (self.root / "analysis/release_gate/p94_p85_blocker_audit.json").unlink()
        report = chk.run_audit(self.root)
        item = self.check(report, "evidence.p85_blocker_audit")
        self.assertEqual(item["status"], "SKIPPED")
        self.assertIn("evidence.p85_blocker_audit", report["summary"]["skipped_checks"])
        self.assertIsNone(report["summary"]["p85_blocker_audit"])
        self.assertEqual(report["summary"]["required_failed"], 0)
        self.assertEqual(report["summary"]["required_total"], 21)

    def test_parse_helpers_and_gate_alias(self) -> None:
        table = chk.parse_signoff_table(
            (self.root / "docs/ps4/release_signoff.md").read_text(encoding="utf-8"))
        self.assertTrue(table["numbers_1_to_12"])
        self.assertTrue(table["keys_match"])
        self.assertTrue(table["rows"][11]["key_inferred"])
        self.assertEqual(table["rows"][11]["key"], "evaluation")
        self.assertIn("workflow_evaluation", chk.EXPECTED_VERDICT_GATE_KEYS)
        self.assertNotIn("workflow_evaluation", chk.EXPECTED_GATE_KEYS)
        dev = chk.parse_device_testing_2_4(
            (self.root / "docs/ps4/device_testing.md").read_text(encoding="utf-8"))
        self.assertEqual(dev["rows"], 10)
        self.assertTrue(dev["all_pending"])
        arch = chk.detect_historical_archive(
            (self.root / "docs/RELEASE_GAPS.md").read_text(encoding="utf-8"))
        self.assertTrue(arch["detected"])
        self.assertEqual(arch["end_line"], arch["end_comment_line"])
        self.assertTrue(chk.in_archive(arch, arch["start_line"]))
        self.assertFalse(chk.in_archive(arch, 1))

    def test_deterministic_render_and_cli_exit_codes(self) -> None:
        r1 = chk.run_audit(self.root)
        r2 = chk.run_audit(self.root)
        self.assertEqual(chk.render(r1), chk.render(r2))
        self.assertEqual(r1["schema"], chk.SCHEMA)
        out = self.root / "audit_out.json"
        with contextlib.redirect_stdout(io.StringIO()):
            rc = chk.main(["--repo-root", str(self.root), "--out", str(out)])
        self.assertEqual(rc, 0)
        self.assertTrue(out.is_file())
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["schema"], chk.SCHEMA)
        with contextlib.redirect_stdout(io.StringIO()):
            rc_strict = chk.main(["--repo-root", str(self.root), "--strict"])
        self.assertEqual(rc_strict, 2)
        (self.root / "README.md").write_text(
            (self.root / "README.md").read_text(encoding="utf-8")
            + "\n12/12 hardware sign-off gates PASS\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rc_fail = chk.main(["--repo-root", str(self.root)])
        self.assertEqual(rc_fail, 2)


if __name__ == "__main__":
    unittest.main()
