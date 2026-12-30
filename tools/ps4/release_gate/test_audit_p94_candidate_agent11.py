#!/usr/bin/env python3
"""Tests for audit_p94_candidate_agent11.py (synthetic fixture, no game data)."""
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
import audit_p94_candidate_agent11 as audit  # noqa: E402

ELF_SHA = "1" * 64
EBOOT_SHA = "2" * 64
PKG_SHA = "3" * 64
FIXED_UTC = "2026-12-30T15:41:38Z"
P28_BLOCKERS = [
    "p28 runtime integration is WIP with no report",
    "ps4_entry.cpp on owner branch lacks real-flow wiring",
]
RELEASE_BLOCKER = (
    f"published PKG v2 embeds p21 GNM-ON ELF {ELF_SHA} (4,212,768 B) "
    "with no p28 runtime: v2.1 repack required"
)
PLACEHOLDER_BLOCKER = "44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total)"

CANONICAL_DOC_TEXT = """# Fixture release-status doc

Release gate verdict: BLOCKED (exit 2), 4 explicit blockers.
Hardware gates: 0 PASS / 12 PENDING / 0 FAIL (no console evidence).
Published ps4-fake-pkg-v2.0 and bundle-uniform720-v2 (v2.0) artifacts are
verified; v2.1 runtime repack is pending.
Verdict JSON: analysis/release_gate/final_verdict.json
"""

SIGNOFF_DOC_TEXT = (
    CANONICAL_DOC_TEXT
    + """
## Hardware gate table

| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |
| --- | --- | --- | --- | --- |
"""
    + "\n".join(
        f"| {n} | Hardware gate {n} | PENDING | on-console evidence | - |"
        for n in range(1, 13)
    )
    + "\n"
)

RELEASE_GAPS_ARCHIVE_TEXT = """
<!-- historical-wave4-q08-audit:start -->
Historical wave-4 archive: no v2 release exists; p30 metadata only; p85 has no
pushed owner branch; verdict JSON analysis/release_gate/final/release_gate_verdict.json;
files_scanned=999 blockers=99 warnings=98 findings=97.
<!-- historical-wave4-q08-audit:end -->
"""


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rebuild_manifest(root: Path) -> None:
    final_dir = root / "analysis" / "release_gate" / "final"
    files = []
    for p in sorted(final_dir.iterdir(), key=lambda x: x.name):
        if p.name == "evidence_manifest.json" or not p.is_file():
            continue
        data = p.read_bytes()
        files.append({"path": p.name, "bytes": len(data), "sha256": sha_bytes(data)})
    write_json(
        final_dir / "evidence_manifest.json",
        {
            "schema": "dgps4.p85.evidence-manifest.v1",
            "generated_utc": FIXED_UTC,
            "file_count": len(files),
            "files": files,
        },
    )


def core_components() -> list[dict]:
    return [
        {
            "id": "host_build_tests",
            "status": "PASS",
            "summary": "clean host build: ctest 144/144 PASSED, 0 failed",
            "blockers": [],
            "evidence": [],
            "details": {},
        },
        {
            "id": "release_artifacts",
            "status": "BLOCKED",
            "summary": "live v2.0 artifacts verified; v2.1 repack pending",
            "blockers": [RELEASE_BLOCKER],
            "evidence": [],
            "details": {},
        },
        {
            "id": "no_placeholder",
            "status": "FAIL",
            "summary": (
                "strict scan FAIL, 10/10 rules triggered, 44 blockers + 41 warnings = "
                "85 findings across 213 files scanned"
            ),
            "blockers": [PLACEHOLDER_BLOCKER],
            "evidence": [],
            "details": {},
        },
        {
            "id": "p28_runtime",
            "status": "BLOCKED",
            "summary": "p28 runtime integration is WIP",
            "blockers": list(P28_BLOCKERS),
            "evidence": [],
            "details": {},
        },
        {
            "id": "signoff_truth",
            "status": "PASS",
            "summary": "12/12 gates PENDING, 0 PASS, truth_errors=0",
            "blockers": [],
            "evidence": [],
            "details": {},
        },
        {
            "id": "docs_claims",
            "status": "PASS",
            "summary": "fixture docs consistent",
            "blockers": [],
            "evidence": [],
            "details": {},
        },
    ]


def make_fixture(root: Path) -> None:
    final_dir = root / "analysis" / "release_gate" / "final"
    comps = core_components()
    write_json(
        final_dir / "components.json",
        {
            "schema": "dgps4.p85.release-gate-components.v1",
            "generated_utc": FIXED_UTC,
            "tree_label": "fixture candidate",
            "components": comps,
            "evidence_files": [{"path": "components.json", "bytes": 0, "sha256": ""}],
        },
    )
    verdict_blockers = [f"[{c['id']}] {b}" for c in comps for b in c["blockers"]]
    v_components = [
        {
            "id": c["id"],
            "status": c["status"],
            "summary": c["summary"],
            "blockers": list(c["blockers"]),
            "evidence_paths": [],
            "details": {},
        }
        for c in comps
    ]
    v_components.append(
        {
            "id": "evidence_integrity",
            "status": "PASS",
            "summary": "evidence hashes verified",
            "blockers": [],
            "evidence_paths": ["components.json"],
            "details": {"anchored": True},
        }
    )
    rows = [{"number": n, "gate": f"Gate {n}", "key": f"g{n}", "status": "PENDING"} for n in range(1, 13)]
    console = {
        "status": "PENDING",
        "gates_pass": 0,
        "gates_pending": 12,
        "gates_fail": 0,
        "rows": rows,
        "record_complete": False,
        "truth_errors": [],
    }
    write_json(
        root / "analysis" / "release_gate" / "final_verdict.json",
        {
            "schema": "dgps4.p85.release-gate-verdict.v1",
            "generated_utc": FIXED_UTC,
            "tree": {
                "head": "fixture-tree-head",
                "branch": "fixture",
                "dirty": False,
                "error": "",
                "label": "fixture candidate",
            },
            "evidence_dir": "analysis/release_gate/final",
            "inputs": {"root": "."},
            "components": v_components,
            "console_gates": console,
            "verdict": {
                "status": "BLOCKED",
                "exit_code": 2,
                "release_ready": False,
                "host_checks_passed": False,
                "blockers": verdict_blockers,
                "console_pending": [r["key"] for r in rows],
                "advisories": [],
            },
        },
    )
    write_json(
        final_dir / "truth_gate.json",
        {
            "schema": "dg.release_truth_gate/1",
            "generated_utc": FIXED_UTC,
            "truth_errors": [],
            "verdict": {
                "status": "pending",
                "exit_code": 3,
                "release_ready": False,
                "truth_error_count": 0,
                "doc_counts": {"pass": 0, "pending": 12, "fail": 0, "unknown": 0},
                "verified_passes": 0,
                "pending_rows": 12,
            },
        },
    )
    write_json(
        final_dir / "live_release_verification_agent51.json",
        {
            "schema": "dgps4.p85.live-release-verification.v1",
            "generated_utc": FIXED_UTC,
            "pkg_release": {
                "build_info": {
                    "elf_sha256": ELF_SHA,
                    "elf_bytes": 4212768,
                    "eboot_sha256": EBOOT_SHA,
                    "pkg_sha256": PKG_SHA,
                    "pkg_bytes": 2574843904,
                }
            },
            "runtime_gap": {"published_elf_sha256": ELF_SHA},
            "verdict": {
                "status": "ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING",
                "exit_code": 3,
                "bundle_release_verified": True,
                "pkg_release_verified": True,
                "live_assets_verified": True,
                "published_pkg_contains_final_runtime": False,
                "repack_required": True,
            },
        },
    )
    write_json(
        final_dir / "bundle_release_verification_agent56.json",
        {
            "schema": "dgps4.p85.bundle-release-verification.v1",
            "verdict": {"status": "PASS", "exit_code": 0, "blockers": []},
            "summary": {
                "checks_total": 24,
                "checks_passed": 24,
                "checks_failed": 0,
                "assets_verified": 102,
            },
        },
    )
    write_json(
        final_dir / "p30_reference_verify.json",
        {
            "schema": "dg.ps4-p30-verification-result/1",
            "verdict": "PASS",
            "counts": {"passed": 37, "failed": 0, "total": 37},
        },
    )
    write_json(
        final_dir / "wave5_no_placeholders.json",
        {
            "schema": "dgps4.no-placeholder-audit/1",
            "summary": {
                "strict": True,
                "status": "FAIL",
                "rules": 10,
                "rules_triggered": 10,
                "blockers": 44,
                "warnings": 41,
                "findings": 85,
                "files_scanned": 213,
            },
            "rules": {},
            "findings": [],
        },
    )
    write_json(
        final_dir / "host_build_ctest.json",
        {
            "schema": "dgps4.p85.host-build-ctest.v1",
            "generated_utc": FIXED_UTC,
            "ctest_final": {
                "command": "ctest",
                "exit_code": 0,
                "tests_passed": 144,
                "tests_failed": 0,
                "tests_total": 144,
            },
            "host_build_note": "fixture",
        },
    )
    write_json(
        final_dir / "p28_runtime_audit.json",
        {
            "schema": "dgps4.p85.p28-runtime-audit.v1",
            "status": "BLOCKED",
            "branch": "agent-13/p28",
            "tip": "20ad5406",
            "report_present": False,
            "candidate_tree_has_p28_modules": False,
            "blockers": list(P28_BLOCKERS),
        },
    )
    write_json(
        final_dir / "doc_audit_agent8.json",
        {
            "schema": "dgps4.p85.doc-audit.agent8/1",
            "generated_utc": FIXED_UTC,
            "audited_tree": {"sha": "fixture-tree-head"},
            "summary": {"stale_claim_hits": 0},
        },
    )
    write_json(
        root / "analysis" / "release_gaps_wave5.json",
        {
            "schema": "dgps4.release-gaps-wave5/1",
            "generated_utc": FIXED_UTC,
            "counts": {
                "subsystems_total": 15,
                "remaining_items_total": 927,
                "branch_report_gaps_total": 79,
                "rejected_inflated_claims_total": 17,
                "hardware_gates_pass": 0,
                "hardware_gates_pending": 12,
                "hardware_gates_fail": 0,
            },
            "release_verdict": {"release_ready": False},
        },
    )
    rebuild_manifest(root)

    doc_map = {
        "README.md": CANONICAL_DOC_TEXT,
        "docs/project_status.md": CANONICAL_DOC_TEXT,
        "docs/RELEASE_GAPS.md": CANONICAL_DOC_TEXT + RELEASE_GAPS_ARCHIVE_TEXT,
        "docs/RELEASE_NOTES.md": CANONICAL_DOC_TEXT,
        "docs/ps4/real_port_plan.md": CANONICAL_DOC_TEXT,
        "docs/ps4/release_signoff.md": SIGNOFF_DOC_TEXT,
        "docs/ps4/packaging.md": (
            "# Packaging fixture\n\nPublished v2.0 artifacts verified; v2.1 repack pending.\n"
        ),
        "docs/ps4/device_testing.md": (
            "# Device testing fixture\n\nAll 12 hardware gates are PENDING; no console run exists.\n"
        ),
    }
    for rel, text in doc_map.items():
        write_text(root / rel, text)


def finding_ids(result: dict) -> list[str]:
    return [f["id"] for f in result["findings"]]


def check_map(result: dict) -> dict[str, dict]:
    return {c["id"]: c for c in result["checks"]}


class AuditP94CandidateTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        make_fixture(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_clean_fixture_passes_and_is_deterministic(self) -> None:
        r1 = audit.evaluate(self.root)
        r2 = audit.evaluate(self.root)
        p1 = json.dumps(r1, indent=2, sort_keys=True) + "\n"
        p2 = json.dumps(r2, indent=2, sort_keys=True) + "\n"
        self.assertEqual(p1, p2)
        self.assertEqual(r1["audit_verdict"], "DOCS_CONSISTENT_WITH_EVIDENCE")
        self.assertEqual(r1["exit_code"], 0)
        self.assertEqual(r1["summary"]["findings_total"], 0)
        self.assertEqual(r1["summary"]["checks_total"], 8)
        self.assertEqual(r1["summary"]["checks_passed"], 8)
        self.assertFalse(r1["release_evidence"]["release_ready"])
        self.assertEqual(r1["release_evidence"]["blocker_count"], 4)
        self.assertEqual(r1["release_evidence"]["console_gates"]["pending"], 12)
        self.assertNotIn(str(self.root), p1)

    def test_cli_exit_zero_and_output_sha(self) -> None:
        out = self.root.parent / (self.root.name + "_out.json")
        try:
            proc = subprocess.run(
                [
                    sys.executable,
                    str(HERE / "audit_p94_candidate_agent11.py"),
                    "--repo-root",
                    str(self.root),
                    "--out",
                    str(out),
                    "--quiet",
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = out.read_text(encoding="utf-8")
            self.assertEqual(
                payload, json.dumps(audit.evaluate(self.root), indent=2, sort_keys=True) + "\n"
            )
        finally:
            if out.exists():
                out.unlink()

    def test_archive_appendix_and_comment_markers_are_ignored(self) -> None:
        # Fixture RELEASE_GAPS already has stale claims between HTML markers.
        res = audit.evaluate(self.root)
        self.assertEqual(res["summary"]["findings_total"], 0)
        # Also verify heading-based appendix through EOF is ignored.
        write_text(
            self.root / "docs/RELEASE_GAPS.md",
            CANONICAL_DOC_TEXT
            + "\n# Appendix - historical wave-4 audit\n"
            + "no v2 release exists; p30 metadata only; p85 has no pushed owner branch.\n"
            + "44 blockers / 41 warnings / 85 findings across 211 files\n",
        )
        res2 = audit.evaluate(self.root)
        self.assertEqual(res2["summary"]["findings_total"], 0)

    def test_stale_claim_outside_archive_is_flagged(self) -> None:
        p = self.root / "README.md"
        write_text(
            p,
            p.read_text(encoding="utf-8")
            + "\nNo v2 release exists. p30 pushed metadata only (no owner report). "
            + "p85 has no pushed owner branch; no final signoff.\n",
        )
        res = audit.evaluate(self.root)
        ids = finding_ids(res)
        self.assertIn("DOC_STALE_NO_V2_RELEASE", ids)
        self.assertIn("DOC_STALE_P30_INCOMPLETE", ids)
        self.assertIn("DOC_STALE_P85_INCOMPLETE", ids)
        for f in res["findings"]:
            self.assertEqual(f["doc"], "README.md")
            self.assertIsInstance(f["line"], int)
        # Adding marker wrappers around the same stale line hides it again.
        write_text(
            p,
            CANONICAL_DOC_TEXT
            + "\n<!-- historical-wave4-q08-audit:start -->\n"
            + "No v2 release exists.\n"
            + "<!-- historical-wave4-q08-audit:end -->\n",
        )
        self.assertEqual(audit.evaluate(self.root)["summary"]["findings_total"], 0)

    def test_wrong_and_missing_verdict_path(self) -> None:
        for doc in ("docs/RELEASE_GAPS.md", "docs/ps4/release_signoff.md"):
            p = self.root / doc
            text = p.read_text(encoding="utf-8").replace(
                "analysis/release_gate/final_verdict.json",
                "analysis/release_gate/final/release_gate_verdict.json",
            )
            write_text(p, text)
        res = audit.evaluate(self.root)
        ids = finding_ids(res)
        self.assertEqual(ids.count("DOC_VERDICT_PATH_WRONG"), 2)
        self.assertEqual(ids.count("DOC_VERDICT_PATH_MISSING"), 2)
        self.assertEqual(res["audit_verdict"], "DOCS_DRIFT_DETECTED")

    def test_placeholder_count_mismatch_and_main_snapshot_skip(self) -> None:
        p = self.root / "docs/RELEASE_GAPS.md"
        text = p.read_text(encoding="utf-8")
        # main snapshot line is intentionally not compared to candidate evidence
        text += "\norigin/main b4cdd43: files_scanned=211 blockers=44 warnings=41 findings=85\n"
        # current/candidate line is compared and mismatches files_scanned 213
        text += "\nCandidate strict gate: 44 blockers / 41 warnings / 85 findings across 211 files.\n"
        write_text(p, text)
        res = audit.evaluate(self.root)
        hits = [f for f in res["findings"] if f["id"] == "DOC_PLACEHOLDER_COUNT_MISMATCH"]
        self.assertEqual(len(hits), 1)
        self.assertIn("files_scanned doc=211 evidence=213", hits[0]["message"])
        self.assertEqual(hits[0]["doc"], "docs/RELEASE_GAPS.md")

    def test_placeholder_count_exact_match_passes(self) -> None:
        p = self.root / "docs/RELEASE_GAPS.md"
        text = p.read_text(encoding="utf-8")
        text += "\nCandidate strict gate: 44 blockers / 41 warnings / 85 findings across 213 files.\n"
        text += "\nAlso: 44 blockers + 41 warnings = 85 findings, 10/10 rules, 213 files.\n"
        write_text(p, text)
        self.assertEqual(audit.evaluate(self.root)["summary"]["findings_total"], 0)
        parsed = audit.extract_placeholder_line_counts(
            "44 blockers + 41 warnings = 85 findings, 10/10 rules, 213 files"
        )
        self.assertEqual(
            parsed,
            {"blockers": 44, "warnings": 41, "findings": 85, "files_scanned": 213},
        )
        parsed_eq = audit.extract_placeholder_line_counts(
            "files_scanned=213 blockers=44 warnings=41 findings=85"
        )
        self.assertEqual(
            parsed_eq,
            {"blockers": 44, "warnings": 41, "findings": 85, "files_scanned": 213},
        )

    def test_superseded_history_line_is_not_current_claim(self) -> None:
        p = self.root / "docs/project_status.md"
        write_text(
            p,
            p.read_text(encoding="utf-8")
            + "\n| p33 | old row: 13:52Z snapshot, superseded by p94 (no v2 release) |\n",
        )
        res = audit.evaluate(self.root)
        self.assertEqual(res["summary"]["findings_total"], 0)

    def test_p28_no_report_not_misattributed_to_p85(self) -> None:
        p = self.root / "docs/RELEASE_NOTES.md"
        write_text(
            p,
            p.read_text(encoding="utf-8")
            + "\np85 candidate tree merged markers; p28 final runtime wiring is WIP "
            + "(entry audit 2/10 source symbols; p28 branch has no report).\n",
        )
        res = audit.evaluate(self.root)
        self.assertEqual(res["summary"]["findings_total"], 0)

    def test_provenance_only_wrapper_not_required_to_state_status(self) -> None:
        p = self.root / "docs/RELEASE_GAPS.md"
        write_text(
            p,
            "# Historical register\n\n"
            + "<!-- historical-wave4-q08-audit:start -->\n"
            + "no v2 release exists; p30 metadata only; p85 has no pushed owner branch.\n"
            + "<!-- historical-wave4-q08-audit:end -->\n",
        )
        res = audit.evaluate(self.root)
        self.assertEqual(res["summary"]["findings_total"], 0)
        # A short current doc without any archive markers is NOT provenance-only.
        write_text(self.root / "README.md", "# README\n\nStatus only.\n")
        res2 = audit.evaluate(self.root)
        ids = finding_ids(res2)
        self.assertIn("DOC_CANONICAL_VERDICT_STATUS_MISSING", ids)

    def test_canonical_missing_facts(self) -> None:
        write_text(self.root / "README.md", "# README\n\nStatus only.\n")
        res = audit.evaluate(self.root)
        ids = finding_ids(res)
        expected = {
            "DOC_CANONICAL_VERDICT_STATUS_MISSING",
            "DOC_CANONICAL_BLOCKER_COUNT_MISSING",
            "DOC_CANONICAL_CONSOLE_PENDING_MISSING",
            "DOC_CANONICAL_REPACK_STATUS_MISSING",
            "DOC_CANONICAL_PUBLISHED_V2_MISSING",
        }
        self.assertTrue(expected.issubset(set(ids)), ids)
        self.assertTrue(all(f["doc"] == "README.md" for f in res["findings"]))

    def test_signoff_table_mismatch(self) -> None:
        p = self.root / "docs/ps4/release_signoff.md"
        text = p.read_text(encoding="utf-8")
        text = text.replace("| 3 | Hardware gate 3 | PENDING |", "| 3 | Hardware gate 3 | PASS |")
        write_text(p, text)
        res = audit.evaluate(self.root)
        hits = [f for f in res["findings"] if f["id"] == "DOC_SIGNOFF_TABLE_MISMATCH"]
        self.assertEqual(len(hits), 1)
        self.assertIn("PASS", hits[0]["message"])

    def test_signoff_table_missing_row(self) -> None:
        p = self.root / "docs/ps4/release_signoff.md"
        lines = [
            line
            for line in p.read_text(encoding="utf-8").splitlines()
            if not line.startswith("| 12 |")
        ]
        write_text(p, "\n".join(lines) + "\n")
        res = audit.evaluate(self.root)
        self.assertIn("DOC_SIGNOFF_TABLE_MISMATCH", finding_ids(res))

    def test_manifest_tamper_detected(self) -> None:
        p = self.root / "analysis/release_gate/final/truth_gate.json"
        text = p.read_text(encoding="utf-8").replace('"pending": 12', '"pending": 12 ')
        p.write_text(text, encoding="utf-8")  # size changed, manifest not updated
        res = audit.evaluate(self.root)
        self.assertFalse(check_map(res)["evidence_manifest_integrity"]["ok"])
        self.assertEqual(res["audit_verdict"], "EVIDENCE_INCONSISTENT")
        self.assertEqual(res["exit_code"], 1)

    def test_verdict_components_mismatch(self) -> None:
        p = self.root / "analysis/release_gate/final/components.json"
        doc = read_json(p)
        doc["components"][0]["status"] = "BLOCKED"
        write_json(p, doc)
        rebuild_manifest(self.root)
        res = audit.evaluate(self.root)
        self.assertFalse(check_map(res)["verdict_components_match_components_json"]["ok"])
        self.assertEqual(res["audit_verdict"], "EVIDENCE_INCONSISTENT")

    def test_truth_gate_mismatch(self) -> None:
        p = self.root / "analysis/release_gate/final/truth_gate.json"
        doc = read_json(p)
        doc["verdict"]["doc_counts"]["pending"] = 11
        write_json(p, doc)
        rebuild_manifest(self.root)
        res = audit.evaluate(self.root)
        check = check_map(res)["truth_gate_matches_verdict"]
        self.assertFalse(check["ok"])
        self.assertTrue(any("pending" in e for e in check["errors"]))

    def test_truth_gate_unknown_rows_fail(self) -> None:
        p = self.root / "analysis/release_gate/final/truth_gate.json"
        doc = read_json(p)
        doc["verdict"]["doc_counts"]["unknown"] = 1
        write_json(p, doc)
        rebuild_manifest(self.root)
        res = audit.evaluate(self.root)
        self.assertFalse(check_map(res)["truth_gate_matches_verdict"]["ok"])

    def test_placeholder_component_summary_mismatch(self) -> None:
        p = self.root / "analysis/release_gate/final/components.json"
        doc = read_json(p)
        for comp in doc["components"]:
            if comp["id"] == "no_placeholder":
                comp["summary"] = comp["summary"].replace("44 blockers", "45 blockers")
        write_json(p, doc)
        rebuild_manifest(self.root)
        res = audit.evaluate(self.root)
        self.assertFalse(check_map(res)["placeholder_evidence_matches_component"]["ok"])
        self.assertEqual(res["audit_verdict"], "EVIDENCE_INCONSISTENT")

    def test_host_build_mismatch(self) -> None:
        p = self.root / "analysis/release_gate/final/host_build_ctest.json"
        doc = read_json(p)
        doc["ctest_final"]["tests_total"] = 183
        write_json(p, doc)
        rebuild_manifest(self.root)
        res = audit.evaluate(self.root)
        check = check_map(res)["host_build_evidence_matches_component"]
        self.assertFalse(check["ok"])
        self.assertTrue(any("183" in e for e in check["errors"]))

    def test_p28_audit_mismatch(self) -> None:
        p = self.root / "analysis/release_gate/final/p28_runtime_audit.json"
        doc = read_json(p)
        doc["blockers"].append("extra blocker not in components")
        write_json(p, doc)
        rebuild_manifest(self.root)
        res = audit.evaluate(self.root)
        self.assertFalse(check_map(res)["p28_audit_matches_component"]["ok"])

    def test_release_repack_inconsistency(self) -> None:
        p = self.root / "analysis/release_gate/final/live_release_verification_agent51.json"
        doc = read_json(p)
        doc["verdict"]["published_pkg_contains_final_runtime"] = True
        write_json(p, doc)
        rebuild_manifest(self.root)
        res = audit.evaluate(self.root)
        check = check_map(res)["release_evidence_consistent"]
        self.assertFalse(check["ok"])
        self.assertTrue(any("published_pkg_contains_final_runtime" in e for e in check["errors"]))

    def test_missing_evidence_is_harness_error_exit_2(self) -> None:
        (self.root / "analysis/release_gate/final/truth_gate.json").unlink()
        with self.assertRaises(audit.AuditHarnessError):
            audit.evaluate(self.root)
        out = self.root.parent / (self.root.name + "_err.json")
        try:
            proc = subprocess.run(
                [
                    sys.executable,
                    str(HERE / "audit_p94_candidate_agent11.py"),
                    "--repo-root",
                    str(self.root),
                    "--out",
                    str(out),
                    "--quiet",
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            self.assertEqual(proc.returncode, 2)
            err = read_json(out)
            self.assertEqual(err["audit_verdict"], "HARNESS_ERROR")
            self.assertEqual(err["exit_code"], 2)
            self.assertTrue(any("truth_gate.json" in e for e in err["errors"]))
        finally:
            if out.exists():
                out.unlink()


if __name__ == "__main__":
    unittest.main(verbosity=2)
