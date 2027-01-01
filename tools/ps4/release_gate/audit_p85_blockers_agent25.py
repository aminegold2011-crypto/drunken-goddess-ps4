#!/usr/bin/env python3
"""Independent p85 15-blocker evidence audit (p94 helper slice, agent-25).

Read-only audit of the p85 final release-gate snapshot on branch
``agent-2/p85`` @ ``f32138b4f01e1ce838db38ff289ba395c95d1103`` (verdict tree
``df88f5dd0d5d06f03e421d0278679261cf76d727``).  The audit is deterministic:
running it twice on the same tree produces byte-identical JSON (no wall clock
is written; the snapshot timestamp is read from the committed verdict).

What is verified
----------------
1. Pinned anchors: ``analysis/release_gate/final_verdict.json``,
   ``analysis/release_gate/final/components.json``,
   ``analysis/release_gate/final/evidence_manifest.json`` and
   ``docs/ps4/release_signoff.md`` are hashed (sha256 + bytes) and compared
   against the p85 report/hand-off anchors.
2. Evidence manifest: all 36 listed files (35 evidence files +
   ``components.json``) exist under ``analysis/release_gate/final/`` with the
   declared byte size and sha256; no listed file is missing; the only unlisted
   file allowed on disk is ``evidence_manifest.json`` itself (the manifest does
   not self-hash).
3. Components: ``components.json`` (13 declared components + 35 evidence file
   entries) is consistent with ``final_verdict.json`` (14 components: the 13
   declared plus the ``evidence_integrity`` meta component), every referenced
   evidence file matches the manifest hash, and verdict statuses/counts,
   12-gate console status (12 PENDING / 0 PASS / 0 FAIL) and tree metadata are
   consistent with the pinned snapshot.
4. Blockers: every one of the 15 p85 blockers (6 blocking/FAIL components:
   release_artifacts 2, parity_original 2, no_placeholder 1, p28_runtime 4,
   p30_release 2, docs_claims 4) is mapped verbatim to its component, exact
   evidence path(s) with manifest sha256/bytes, and machine-checked supporting
   facts extracted from those evidence files.  Closure status is derived from
   the facts: with the p85 evidence intact all 15 are OPEN_BLOCKED (none
   closed).  Any tamper or drift fails closed (exit 1).
5. Optional ``--require-p85-tree``: assert the p85 candidate tree context in
   which the verdict was produced (p14/p28 runtime files absent, p30 report
   present, etc.).  Without the flag the tree observations are still recorded
   as informational.
6. Optional ``--p85-snapshot-root DIR`` / ``--signoff-snapshot FILE``: audit a
   reconciled tree (for example p94) against the frozen p85 snapshot stored at
   ``analysis/release_gate/p94_p85_snapshot``.  The snapshot supplies the p85
   ``docs/ps4/release_signoff.md`` bytes for the anchor and the p85-only files
   for the tree context without reverting the reconciled documents.  The full
   p85 evidence bundle still lives at the canonical ``analysis/release_gate/``
   paths and is hash-verified there.

Exit codes: 0 = all required checks passed (15/15 OPEN_BLOCKED at p85 snapshot),
1 = verification failure (anchor/manifest/component/blocker mismatch or
tampering), 2 = usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p94.p85-blocker-audit.v1"
TASK = "p94"
HELPER = "agent-25"
SLICE = (
    "independent p85 15-blocker evidence audit (docs/claims reconciliation & "
    "release evidence audit, p28 split 5/6)"
)
SNAPSHOT_BRANCH = "agent-2/p85"
SNAPSHOT_TIP = "f32138b4f01e1ce838db38ff289ba395c95d1103"
VERDICT_TREE_HEAD = "df88f5dd0d5d06f03e421d0278679261cf76d727"
EVIDENCE_DIR_REL = "analysis/release_gate/final"
VERDICT_REL = "analysis/release_gate/final_verdict.json"
MANIFEST_NAME = "evidence_manifest.json"

# Pinned anchors for the p85 final snapshot (bytes + sha256).
ANCHORS = {
    "analysis/release_gate/final_verdict.json": {
        "bytes": 25856,
        "sha256": "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304",
    },
    "analysis/release_gate/final/components.json": {
        "bytes": 26192,
        "sha256": "274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937",
    },
    "analysis/release_gate/final/evidence_manifest.json": {
        "bytes": 5933,
        "sha256": "e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2",
    },
    "docs/ps4/release_signoff.md": {
        "bytes": 16466,
        "sha256": "636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b",
    },
}

EXPECTED_MANIFEST_FILE_COUNT = 36
EXPECTED_EVIDENCE_DISK_COUNT = 37  # 36 manifest-listed files + evidence_manifest.json
EXPECTED_COMPONENTS_DECLARED = 13
EXPECTED_COMPONENTS_VERDICT = 14
EXPECTED_DECLARED_STATUS = {"PASS": 7, "BLOCKED": 5, "FAIL": 1}
EXPECTED_VERDICT_STATUS = {"PASS": 8, "BLOCKED": 5, "FAIL": 1}
EXPECTED_BLOCKERS_TOTAL = 15
EXPECTED_GATE_KEYS = [
    "boot",
    "gnm_firstlight",
    "ui_2d",
    "audio",
    "video",
    "pad",
    "saves",
    "telemetry_fatal",
    "console_commands",
    "cleanup",
    "evidence_manifest",
    "workflow_evaluation",
]
EXPECTED_BLOCKERS_BY_COMPONENT = {
    "release_artifacts": 2,
    "parity_original": 2,
    "no_placeholder": 1,
    "p28_runtime": 4,
    "p30_release": 2,
    "docs_claims": 4,
}
CLOSURE_OPEN = "OPEN_BLOCKED"
CLOSURE_CONTRADICTED = "EVIDENCE_CONTRADICTS_BLOCKER"

# Candidate-tree context as observed at p85 f32138b4 (informational unless
# --require-p85-tree is passed).
TREE_OBSERVATIONS = [
    ("tools/parity/run_parity.py", False, "p14 parity tool not merged into p85 candidate tree"),
    ("tools/parity/goldens/manifest.json", False, "p14 golden manifest not in p85 candidate tree"),
    ("reports/tasks/p14.md", False, "no p14 report in p85 candidate tree"),
    ("reports/tasks/p28.md", False, "no p28 report in p85 candidate tree"),
    ("reports/tasks/p30.md", True, "p30 report merged into p85 candidate tree (p30 branch itself not on main)"),
    ("docs/ps4/runtime_entry_v2.md", False, "no p28 runtime_entry_v2 doc on p85 candidate tree"),
    ("src/ps4_app/runtime_engine.h", False, "no runtime_engine.h on p85 candidate tree"),
    ("src/ps4_app/runtime_engine.cpp", False, "no runtime_engine.cpp on p85 candidate tree"),
    ("src/ps4_app/runtime_state_telemetry.cpp", False, "p28 RuntimeStateTelemetry absent from p85 candidate tree"),
    ("src/ps4_app/bcs_runtime.cpp", False, "p28 bcs_runtime absent from p85 candidate tree"),
    ("src/ps4_app/scene3d.cpp", False, "p28 scene3d absent from p85 candidate tree"),
    ("src/ps4_app/bcs_save.cpp", False, "p28 bcs_save absent from p85 candidate tree"),
    ("tests/ps4_app/test_runtime_real_flow.cpp", False, "agent-9 host real-flow test not integrated in p85 candidate tree"),
    ("src/ps4_app/device_markers.cpp", True, "p29 device markers present in p85 candidate tree"),
    ("analysis/release_gaps_wave5.json", True, "wave-5 register rewrite present in p85 candidate tree"),
    ("docs/ps4/release_gaps_wave5_reconciliation.md", True, "agent-11 reconciliation doc present in p85 candidate tree"),
    ("reports/tasks/p85.md", True, "p85 report present in p85 candidate tree"),
    ("analysis/release_gate/final_verdict.json", True, "p85 final verdict present"),
    ("analysis/release_gate/final/evidence_manifest.json", True, "p85 evidence manifest present"),
]

# ---------------------------------------------------------------------------
# Blocker policy: 15 blockers in verdict order.
# Each entry: id, component, verbatim message (without the "[component] "
# prefix), evidence paths (subset of the component evidence, manifest-listed),
# primary evidence paths, anchor refs, tree-context refs, closure basis, and
# fact tuples (evidence file, JSON key path, operator, expected value).
# ---------------------------------------------------------------------------
B = "live_release_verification_agent51.json"
BH = "branch_heads.json"
P30R = "p30_reference_verify.json"
B56 = "bundle_release_verification_agent56.json"
PAR = "parity_placeholder_evidence.json"
W5J = "wave5_no_placeholders.json"
W5T = "wave5_no_placeholders.txt"
P28 = "p28_runtime_audit.json"
TG = "truth_gate.json"
S58 = "signoff_12gate_truth_agent58.json"
DOC8 = "doc_audit_agent8.json"
DC11 = "docs_claims_agent11.json"
RG11 = "release_gaps_wave5_agent11.json"
RGE11 = "release_gaps_wave5_evidence_agent11.json"

BLOCKERS: list[dict[str, Any]] = [
    {
        "id": "P85-B01",
        "component": "release_artifacts",
        "text": (
            "published PKG v2 embeds p21 GNM-ON ELF "
            "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c "
            "(4,212,768 B) with zero p29 device-marker emitters and no p28 runtime: "
            "v2.1 repack required"
        ),
        "evidence": [B, BH, P30R, B56],
        "primary": [B],
        "anchors": [],
        "tree_refs": [],
        "basis": (
            "agent-51 live verification confirms the published ps4-fake-pkg-v2.0 embeds the p21 "
            "GNM-ON ELF 796913c1... (4,212,768 B) with no p29 marker emitters and no p28 runtime, "
            "exit 3 ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING, repack_required=true; bundle v2 "
            "verification (agent-56 24/24 PASS) and p30 reference verify (37/37 PASS) do not close "
            "the PKG runtime repack. OPEN until a v2.1 PKG with the final runtime is published and "
            "re-verified."
        ),
        "facts": [
            (B, ["runtime_gap", "packaged_elf_is_p21_gnm_on_elf"], "eq", True),
            (B, ["runtime_gap", "published_elf_sha256"], "eq", "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"),
            (B, ["runtime_gap", "published_elf_bytes"], "eq", 4212768),
            (B, ["runtime_gap", "published_eboot_sha256"], "eq", "b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f"),
            (B, ["runtime_gap", "packaged_tree_has_p29_marker_emitters"], "eq", False),
            (B, ["runtime_gap", "published_pkg_contains_final_p29_p28_runtime"], "eq", False),
            (B, ["runtime_gap", "refs", "p21", "commit"], "eq", "b86008d68224a806292880d153fd77a9ef7798f4"),
            (B, ["runtime_gap", "refs", "p21", "device_markers_cpp"], "eq", False),
            (B, ["runtime_gap", "refs", "p29", "device_markers_cpp"], "eq", True),
            (B, ["verdict", "status"], "eq", "ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING"),
            (B, ["verdict", "exit_code"], "eq", 3),
            (B, ["verdict", "live_assets_verified"], "eq", True),
            (B, ["verdict", "repack_required"], "eq", True),
            (B, ["verdict", "published_pkg_contains_final_runtime"], "eq", False),
            (P30R, ["mode"], "eq", "reference"),
            (P30R, ["ok"], "eq", True),
            (P30R, ["counts", "passed"], "eq", 37),
            (P30R, ["counts", "total"], "eq", 37),
            (B56, ["summary", "verdict"], "eq", "PASS"),
            (B56, ["summary", "assets_verified"], "eq", 102),
            (B56, ["summary", "checks_passed"], "eq", 24),
        ],
    },
    {
        "id": "P85-B02",
        "component": "release_artifacts",
        "text": "0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run)",
        "evidence": [TG, S58],
        "primary": [TG],
        "anchors": ["docs/ps4/release_signoff.md"],
        "tree_refs": [],
        "basis": (
            "truth_gate.json on the final signoff revision (sha 636bcce1...) reports 12 PENDING / "
            "0 PASS / 0 FAIL, verified_passes=0, release_signed_off=false; agent-58 audit confirms "
            "0 hardware gates PASS and real_console_evidence_found=false. OPEN until a real PS4 "
            "console run directory verifies all 12 gates."
        ),
        "facts": [
            (TG, ["verdict", "status"], "eq", "pending"),
            (TG, ["verdict", "exit_code"], "eq", 3),
            (TG, ["verdict", "release_signed_off"], "eq", False),
            (TG, ["verdict", "doc_counts", "pass"], "eq", 0),
            (TG, ["verdict", "doc_counts", "pending"], "eq", 12),
            (TG, ["verdict", "doc_counts", "fail"], "eq", 0),
            (TG, ["verdict", "verified_passes"], "eq", 0),
            (TG, ["verdict", "pending_rows"], "eq", 12),
            (S58, ["verdict", "hardware_gates_pass"], "eq", 0),
            (S58, ["verdict", "hardware_gates_pending"], "eq", 12),
            (S58, ["verdict", "hardware_gates_fail"], "eq", 0),
            (S58, ["verdict", "real_console_evidence_found"], "eq", False),
            (S58, ["verdict", "release_signoff_allowed"], "eq", False),
        ],
    },
    {
        "id": "P85-B03",
        "component": "parity_original",
        "text": "0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass",
        "evidence": [PAR],
        "primary": [PAR],
        "anchors": [],
        "tree_refs": [],
        "basis": (
            "parity_placeholder_evidence.json: p14 golden manifest has 0 original / 6 synthetic "
            "entries and the --require-original negative control exits 1; p52 screenshot comparator "
            "reports no real original-vs-port frame pairs (synthetic 1280x720 fixtures only); "
            "truth_verdict.parity_vs_original is NOT_DEMONSTRATED. OPEN until real original goldens "
            "and real original-vs-port captures are ingested and pass."
        ),
        "facts": [
            (PAR, ["p14_golden_trace_parity", "golden_manifest", "entries"], "eq", 6),
            (PAR, ["p14_golden_trace_parity", "golden_manifest", "sources", "original"], "eq", 0),
            (PAR, ["p14_golden_trace_parity", "golden_manifest", "sources", "synthetic"], "eq", 6),
            (PAR, ["p14_golden_trace_parity", "gate_with_host_smoke", "sources", "original"], "eq", 0),
            (PAR, ["p14_golden_trace_parity", "require_original_negative_control", "exit_code"], "eq", 1),
            (PAR, ["p52_screenshot_diff", "truth"], "contains", "no real original-vs-port frame pairs exist"),
            (PAR, ["truth_verdict", "parity_vs_original"], "contains", "NOT_DEMONSTRATED"),
            (PAR, ["truth_verdict", "blockers", 0], "contains", "BLK-P85-PARITY-01"),
            (PAR, ["truth_verdict", "blockers", 1], "contains", "BLK-P85-SCREEN-01"),
        ],
    },
    {
        "id": "P85-B04",
        "component": "parity_original",
        "text": "p14 parity tool not merged into candidate tree; original game cache not present on this host",
        "evidence": [PAR, BH],
        "primary": [PAR],
        "anchors": [],
        "tree_refs": ["tools/parity/run_parity.py", "reports/tasks/p14.md"],
        "basis": (
            "parity_placeholder_evidence.json audits p14 only on branch agent-17/p14 @ 99ff3779... "
            "(tools/parity/run_parity.py); branch_heads.json lists no agent-17/p14 entry and the p85 "
            "candidate tree has no tools/parity/run_parity.py or reports/tasks/p14.md. The "
            "'original game cache not present on this host' clause is a host observation by the "
            "auditing agents (not a committed evidence field); the reproducible part is that the "
            "p14 corpus has 0 original goldens (require-original exit 1). OPEN until p14 and its "
            "real original goldens are integrated and pass."
        ),
        "facts": [
            (PAR, ["p14_golden_trace_parity", "branch"], "eq", "agent-17/p14"),
            (PAR, ["p14_golden_trace_parity", "commit"], "eq", "99ff3779f67166f948140ed3be3b3d2b92ff76f5"),
            (PAR, ["p14_golden_trace_parity", "tool_path"], "eq", "tools/parity/run_parity.py"),
            (PAR, ["p14_golden_trace_parity", "truth"], "contains", "original=0"),
            (BH, ["heads", "agent-17/p14"], "missing_key", True),
            (BH, ["heads", "agent-13/p28"], "eq", "20ad5406c69a530dd7d48cb55086854796d623eb"),
        ],
    },
    {
        "id": "P85-B05",
        "component": "no_placeholder",
        "text": "44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules triggered)",
        "evidence": [W5J, W5T],
        "primary": [W5J],
        "anchors": [],
        "tree_refs": [],
        "basis": (
            "wave5_no_placeholders.json strict scan on the p85 candidate: status FAIL, 10/10 rules "
            "triggered, 44 blockers + 41 warnings = 85 findings across 213 files scanned; the .txt "
            "report starts with [FAIL]. OPEN until a fresh strict scan exits 0 with zero findings."
        ),
        "facts": [
            (W5J, ["summary", "strict"], "eq", True),
            (W5J, ["summary", "status"], "eq", "FAIL"),
            (W5J, ["summary", "rules"], "eq", 10),
            (W5J, ["summary", "rules_triggered"], "eq", 10),
            (W5J, ["summary", "blockers"], "eq", 44),
            (W5J, ["summary", "warnings"], "eq", 41),
            (W5J, ["summary", "findings"], "eq", 85),
            (W5J, ["summary", "files_scanned"], "eq", 213),
            (W5T, ["__text__"], "contains", "[FAIL] W5-UI-PLACEHOLDER-BLOCKS"),
        ],
    },
    {
        "id": "P85-B06",
        "component": "p28_runtime",
        "text": "origin/agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md",
        "evidence": [P28, BH],
        "primary": [P28],
        "anchors": [],
        "tree_refs": ["reports/tasks/p28.md"],
        "basis": (
            "p28_runtime_audit.json: branch agent-13/p28 @ 20ad5406c69a530dd7d48cb55086854796d623eb, "
            "report_present=false for reports/tasks/p28.md, status BLOCKED; branch_heads confirms "
            "agent-13/p28=20ad5406c6...; the p85 candidate tree has no reports/tasks/p28.md. OPEN "
            "until p28 owner delivers RuntimeEngine/wiring and reports/tasks/p28.md."
        ),
        "facts": [
            (P28, ["branch"], "eq", "agent-13/p28"),
            (P28, ["tip"], "eq", "20ad5406c69a530dd7d48cb55086854796d623eb"),
            (P28, ["report_present"], "eq", False),
            (P28, ["report_path"], "eq", "reports/tasks/p28.md"),
            (P28, ["status"], "eq", "BLOCKED"),
            (BH, ["heads", "agent-13/p28"], "eq", "20ad5406c69a530dd7d48cb55086854796d623eb"),
        ],
    },
    {
        "id": "P85-B07",
        "component": "p28_runtime",
        "text": (
            "ps4_entry.cpp on owner branch does not wire RuntimeEngine / real-flow host driver; "
            "entry audit remains 2/10 source (boot/gameplay/ui/story_event real-flow symbols missing)"
        ),
        "evidence": [P28],
        "primary": [P28],
        "anchors": [],
        "tree_refs": ["src/ps4_app/runtime_engine.h", "src/ps4_app/runtime_engine.cpp"],
        "basis": (
            "p28_runtime_audit.json records agent-16/help-p28 strict entry audit against 20ad5406: "
            "source 2/10 with host_flow_tests, real_flow_symbols gaps remain "
            "(boot/gameplay/ui/story_event), and runtime_engine absent on owner branch. OPEN until "
            "ps4_entry.cpp is wired to RuntimeEngine and the strict entry audit passes."
        ),
        "facts": [
            (P28, ["helper_branches", "agent-16/help-p28", "tip"], "eq", "109ad3208990fac652e245f381b79364b5c9dd22"),
            (P28, ["helper_branches", "agent-16/help-p28", "delivered"], "contains", "source 2/10"),
            (P28, ["helper_branches", "agent-16/help-p28", "delivered"], "contains", "boot/gameplay/ui/story_event"),
            (P28, ["owner_branch_modules", "runtime_engine"], "eq", "absent on owner branch"),
            (P28, ["status"], "eq", "BLOCKED"),
        ],
    },
    {
        "id": "P85-B08",
        "component": "p28_runtime",
        "text": (
            "p28 recovered runtime modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) "
            "are on owner branch only and absent from the p85 candidate tree"
        ),
        "evidence": [P28],
        "primary": [P28],
        "anchors": [],
        "tree_refs": [
            "src/ps4_app/runtime_state_telemetry.cpp",
            "src/ps4_app/bcs_runtime.cpp",
            "src/ps4_app/scene3d.cpp",
            "src/ps4_app/bcs_save.cpp",
        ],
        "basis": (
            "p28_runtime_audit.json: candidate_tree_has_p28_modules=false while runtime_state_telemetry, "
            "bcs_runtime, scene3d and bcs_save are present only on agent-13/p28 @ 20ad5406; the p85 "
            "candidate tree has none of the four source files. OPEN until the recovered modules are "
            "merged into the integrated candidate."
        ),
        "facts": [
            (P28, ["candidate_tree_has_p28_modules"], "eq", False),
            (P28, ["owner_branch_modules", "RuntimeStateTelemetry"], "contains", "present on agent-13/p28"),
            (P28, ["owner_branch_modules", "bcs_runtime"], "contains", "present on agent-13/p28"),
            (P28, ["owner_branch_modules", "scene3d"], "contains", "present on agent-13/p28"),
            (P28, ["owner_branch_modules", "bcs_save"], "contains", "present on agent-13/p28"),
        ],
    },
    {
        "id": "P85-B09",
        "component": "p28_runtime",
        "text": (
            "no runtime_engine.* or docs/ps4/runtime_entry_v2.md on owner branch; agent-9 host test "
            "exists only on agent-9/help-p28 and is not integrated"
        ),
        "evidence": [P28, BH],
        "primary": [P28],
        "anchors": [],
        "tree_refs": [
            "docs/ps4/runtime_entry_v2.md",
            "tests/ps4_app/test_runtime_real_flow.cpp",
        ],
        "basis": (
            "p28_runtime_audit.json: runtime_engine and docs/ps4/runtime_entry_v2.md are absent on "
            "agent-13/p28 @ 20ad5406; agent-9/help-p28 @ de2a7564 (163/163 CTest on helper host) is "
            "'not merged by owner'; the p85 candidate tree has neither runtime_entry_v2.md nor "
            "test_runtime_real_flow.cpp. OPEN until both exist in the integrated candidate and pass."
        ),
        "facts": [
            (P28, ["owner_branch_modules", "runtime_engine"], "eq", "absent on owner branch"),
            (P28, ["owner_branch_modules", "docs/ps4/runtime_entry_v2.md"], "eq", "absent on owner branch"),
            (P28, ["helper_branches", "agent-9/help-p28", "tip"], "eq", "de2a75649c5a2c797839926925e92ab33556d68a"),
            (P28, ["helper_branches", "agent-9/help-p28", "delivered"], "contains", "not merged by owner"),
            (P28, ["helper_branches", "agent-9/help-p28", "delivered"], "contains", "163/163 ctest"),
            (BH, ["heads", "agent-9/help-p28"], "eq", "de2a75649c5a2c797839926925e92ab33556d68a"),
        ],
    },
    {
        "id": "P85-B10",
        "component": "p30_release",
        "text": "v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF 796913c1)",
        "evidence": [B, P28, P30R],
        "primary": [B],
        "anchors": [],
        "tree_refs": [],
        "basis": (
            "live_release_verification_agent51.json: repack_required=true, final_runtime_blocker "
            "requires building the p29+p28(+p21 GNM-ON) runtime ELF and republishing as a new tag; "
            "p28_runtime_audit.json shows p28 is WIP with report_present=false. Bundle reference "
            "metadata (37/37 PASS) does not close the PKG runtime blocker. OPEN until a v2.1 PKG "
            "carrying the final runtime is published and verified."
        ),
        "facts": [
            (B, ["verdict", "repack_required"], "eq", True),
            (B, ["verdict", "final_runtime_blocker"], "contains", "v2.1 repack"),
            (B, ["verdict", "final_runtime_blocker"], "contains", "p29+p28"),
            (B, ["runtime_gap", "published_pkg_contains_final_p29_p28_runtime"], "eq", False),
            (B, ["runtime_gap", "p28_status"], "eq", "WIP_no_report"),
            (B, ["runtime_gap", "p28_report_present"], "eq", False),
            (P28, ["report_present"], "eq", False),
            (P28, ["status"], "eq", "BLOCKED"),
            (P30R, ["ok"], "eq", True),
        ],
    },
    {
        "id": "P85-B11",
        "component": "p30_release",
        "text": "agent-4/p30 @75e5882 unmerged into main 4d32e97",
        "evidence": [BH, RG11, RGE11],
        "primary": [BH],
        "anchors": [],
        "tree_refs": ["reports/tasks/p30.md"],
        "basis": (
            "branch_heads.json: agent-4/p30=75e58829e1b0ba9230b0bef297bdadaef59a6fe2 and "
            "main=4d32e9703c3182ae4f9304cbfef9c13782014385; agent-11 snapshot records "
            "wave5_branches_merged_to_main=false and wave5_reports_merged=0 on main (b4cdd43c). "
            "p30 artifacts are integrated in the p85 candidate (reports/tasks/p30.md present) but "
            "main 4d32e97 has not merged the wave-5 branch. OPEN until the integrator merges to main."
        ),
        "facts": [
            (BH, ["heads", "agent-4/p30"], "eq", "75e58829e1b0ba9230b0bef297bdadaef59a6fe2"),
            (BH, ["heads", "main"], "eq", "4d32e9703c3182ae4f9304cbfef9c13782014385"),
            (RG11, ["source_tree", "wave5_branches_merged_to_main"], "eq", False),
            (RG11, ["origin_main", "head_sha"], "eq", "b4cdd43c996259a14821763893b747446bc8d85f"),
            (RG11, ["origin_main", "wave5_merges_on_main"], "eq", False),
            (RG11, ["origin_main", "wave5_reports_merged"], "eq", 0),
            (RGE11, ["origin_main", "head_sha"], "eq", "b4cdd43c996259a14821763893b747446bc8d85f"),
            (RGE11, ["origin_main", "wave5_merges_on_main"], "eq", False),
            (RGE11, ["origin_main", "wave5_reports_merged"], "eq", 0),
        ],
    },
    {
        "id": "P85-B12",
        "component": "docs_claims",
        "text": "0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence",
        "evidence": [TG, S58],
        "primary": [TG],
        "anchors": ["docs/ps4/release_signoff.md"],
        "tree_refs": [],
        "basis": (
            "truth_gate.json (on the final release_signoff.md sha 636bcce1...): 0 PASS / 12 PENDING / "
            "0 FAIL, truth_errors=0, verified_passes=0; agent-58 audit: hardware_gates_pass=0, "
            "real_console_evidence_found=false. OPEN until real console evidence verifies gates."
        ),
        "facts": [
            (TG, ["verdict", "doc_counts", "pass"], "eq", 0),
            (TG, ["verdict", "doc_counts", "pending"], "eq", 12),
            (TG, ["verdict", "doc_counts", "fail"], "eq", 0),
            (TG, ["verdict", "truth_error_count"], "eq", 0),
            (TG, ["verdict", "verified_passes"], "eq", 0),
            (S58, ["verdict", "hardware_gates_pass"], "eq", 0),
            (S58, ["verdict", "hardware_gates_pending"], "eq", 12),
            (S58, ["verdict", "real_console_evidence_found"], "eq", False),
        ],
    },
    {
        "id": "P85-B13",
        "component": "docs_claims",
        "text": (
            "canonical docs/register reconciliation is branch-local; origin/main 4d32e97 "
            "(b4cdd43c + 2 fleet doc commits) retains stale wave-4 claims"
        ),
        "evidence": [DOC8, RG11, RGE11, DC11, BH],
        "primary": [DOC8],
        "anchors": [],
        "tree_refs": ["analysis/release_gaps_wave5.json", "docs/ps4/release_gaps_wave5_reconciliation.md"],
        "basis": (
            "doc_audit_agent8.json (audited tree 9de56b1): wave5_deliverables_merged_on_tree=false, "
            "stale high-severity claims remain, WAVE5_NOT_ON_TREE blocker; agent-11 snapshots record "
            "origin/main b4cdd43 with 0 wave-5 merges/reports and canonical updates only on "
            "branch-local work; branch_heads main=4d32e97. Also see evidence_recency: doc_audit_agent8 "
            "predates the final candidate docs (docs/RELEASE_GAPS.md and docs/ps4/release_signoff.md "
            "changed after the audit), so re-audit on the merged candidate is required. OPEN until "
            "canonical docs are reconciled and merged to main with a fresh doc audit."
        ),
        "facts": [
            (DOC8, ["summary", "checks", "wave5_deliverables_merged_on_tree"], "eq", False),
            (DOC8, ["stale_claims", "by_severity", "high"], "eq", 4),
            (DOC8, ["stale_claims", "total_hits"], "eq", 9),
            (DOC8, ["audited_tree", "sha"], "eq", "9de56b1db128fccc2e9b2020662b859221da45b5"),
            (DOC8, ["summary", "blockers", 0], "contains", "WAVE5_NOT_ON_TREE"),
            (RG11, ["source_tree", "wave5_branches_merged_to_main"], "eq", False),
            (RG11, ["origin_main", "head_sha"], "eq", "b4cdd43c996259a14821763893b747446bc8d85f"),
            (RG11, ["origin_main", "wave5_reports_merged"], "eq", 0),
            (RGE11, ["origin_main", "wave5_merges_on_main"], "eq", False),
            (DC11, ["status"], "eq", "BLOCKED"),
            (DC11, ["details", "hardware_claims"], "eq", False),
            (BH, ["heads", "main"], "eq", "4d32e9703c3182ae4f9304cbfef9c13782014385"),
        ],
    },
    {
        "id": "P85-B14",
        "component": "docs_claims",
        "text": (
            "66-items dispositions: 37 partially addressed, 7 still open, 9 resolved on branch only, "
            "6 hardware pending"
        ),
        "evidence": [RG11, DC11],
        "primary": [RG11],
        "anchors": [],
        "tree_refs": [],
        "basis": (
            "release_gaps_wave5_agent11.json and docs_claims_agent11.json both report the identical "
            "66-item disposition split: 37 partially_addressed_on_branch, 7 still_open, 9 "
            "resolved_on_branch, 6 hardware_pending, 7 verified_documented_limitation (the blocker "
            "text cites the first four totals, 37+7+9+6=59, plus 7 documented limitations = 66). "
            "OPEN while open/partial dispositions remain and console gates are PENDING."
        ),
        "facts": [
            (
                RG11,
                ["summary", "items_by_disposition"],
                "eq",
                {
                    "hardware_pending": 6,
                    "partially_addressed_on_branch": 37,
                    "resolved_on_branch": 9,
                    "still_open": 7,
                    "verified_documented_limitation": 7,
                },
            ),
            (RG11, ["summary", "items_by_disposition"], "sum_eq", 66),
            (RG11, ["summary", "items_by_disposition_ids", "still_open"], "len_eq", 7),
            (RG11, ["summary", "items_total"], "eq", 66),
            (RG11, ["summary", "subsystems_total"], "eq", 15),
            (RG11, ["coverage", "items_expected"], "eq", 66),
            (RG11, ["coverage", "items_reconciled"], "eq", 66),
            (RG11, ["coverage", "subsystems_expected"], "eq", 15),
            (RG11, ["coverage", "subsystems_reconciled"], "eq", 15),
            (RG11, ["coverage", "blockers_expected"], "eq", 8),
            (RG11, ["coverage", "blockers_reconciled"], "eq", 8),
            (DC11, ["details", "items_total"], "eq", 66),
            (
                DC11,
                ["details", "items_by_disposition"],
                "eq",
                {
                    "hardware_pending": 6,
                    "partially_addressed_on_branch": 37,
                    "resolved_on_branch": 9,
                    "still_open": 7,
                    "verified_documented_limitation": 7,
                },
            ),
            (DC11, ["details", "console_gates"], "eq", {"fail": 0, "pass": 0, "pending": 12, "total": 12}),
        ],
    },
    {
        "id": "P85-B15",
        "component": "docs_claims",
        "text": "wave-5 parity vs original and no-placeholder criteria unmet",
        "evidence": [PAR, W5J, W5T],
        "primary": [PAR, W5J],
        "anchors": [],
        "tree_refs": [],
        "basis": (
            "parity_placeholder_evidence.json truth_verdict.parity_vs_original is NOT_DEMONSTRATED "
            "(0 original goldens) and wave5_no_placeholders.json strict scan is FAIL with 85 "
            "findings; both criteria are unmet on p85 f32138b4. OPEN until real original parity "
            "passes and the strict no-placeholder scan exits 0."
        ),
        "facts": [
            (PAR, ["truth_verdict", "parity_vs_original"], "contains", "NOT_DEMONSTRATED"),
            (PAR, ["truth_verdict", "no_placeholder_wave5"], "contains", "NOT_MET"),
            (PAR, ["truth_verdict", "blockers", 2], "contains", "BLK-P85-PLACEHOLDER-01"),
            (W5J, ["summary", "status"], "eq", "FAIL"),
            (W5J, ["summary", "findings"], "eq", 85),
            (W5T, ["__text__"], "contains", "[FAIL] W5-UI-PLACEHOLDER-BLOCKS"),
        ],
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_path(data: Any, segments: list[Any]) -> Any:
    cur = data
    for seg in segments:
        if isinstance(cur, list):
            cur = cur[int(seg)]
        elif isinstance(cur, dict):
            cur = cur[seg]
        else:
            raise KeyError(f"cannot descend into {type(cur).__name__} at {seg!r}")
    return cur


def eval_fact(data: Any, segments: list[Any], op: str, expected: Any) -> tuple[bool, Any]:
    if op == "missing_key":
        try:
            resolve_path(data, segments)
        except (KeyError, IndexError, TypeError, ValueError):
            return bool(expected) is True, "absent"
        return bool(expected) is False, "present"
    try:
        actual = resolve_path(data, segments)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        return False, f"<missing:{exc}>"
    if op == "eq":
        return actual == expected, actual
    if op == "ne":
        return actual != expected, actual
    if op == "contains":
        ok = isinstance(actual, str) and isinstance(expected, str) and expected in actual
        return ok, actual
    if op == "len_eq":
        ok = hasattr(actual, "__len__") and len(actual) == expected
        return ok, len(actual) if hasattr(actual, "__len__") else actual
    if op == "sum_eq":
        ok = isinstance(actual, dict) and all(isinstance(v, (int, float)) for v in actual.values()) and sum(actual.values()) == expected
        return ok, sum(actual.values()) if isinstance(actual, dict) else actual
    raise ValueError(f"unknown fact operator: {op}")


def build_audit(
    root: Path,
    require_p85_tree: bool = False,
    signoff_snapshot: Path | None = None,
    snapshot_root: Path | None = None,
) -> dict[str, Any]:
    root = root.resolve()
    if signoff_snapshot is not None:
        signoff_snapshot = signoff_snapshot.resolve()
    if snapshot_root is not None:
        snapshot_root = snapshot_root.resolve()
    evidence_dir = root / EVIDENCE_DIR_REL
    checks: list[dict[str, Any]] = []

    def add_check(cid: str, ok: bool, detail: str, *, required: bool = True) -> None:
        checks.append({"id": cid, "ok": bool(ok), "required": bool(required), "detail": detail})

    # ------------------------------------------------------------------
    # 1. Anchors
    # ------------------------------------------------------------------
    anchors_actual: dict[str, Any] = {}
    for rel, exp in ANCHORS.items():
        p = root / rel
        if rel == "docs/ps4/release_signoff.md":
            if signoff_snapshot is not None:
                p = signoff_snapshot
            elif snapshot_root is not None and (snapshot_root / rel).is_file():
                p = snapshot_root / rel
        if p.is_file():
            b = p.read_bytes()
            actual = {"exists": True, "bytes": len(b), "sha256": sha256_bytes(b)}
            ok = actual["bytes"] == exp["bytes"] and actual["sha256"] == exp["sha256"]
            add_check(
                f"anchor:{rel}",
                ok,
                f"bytes={actual['bytes']} (expected {exp['bytes']}), sha256={actual['sha256']} "
                f"(expected {exp['sha256']})",
            )
        else:
            actual = {"exists": False, "bytes": None, "sha256": None}
            add_check(f"anchor:{rel}", False, "file missing")
        anchors_actual[rel] = {"expected": exp, **actual}

    anchors_all_ok = all(c["ok"] for c in checks if c["id"].startswith("anchor:"))

    # Load verdict / components / manifest defensively.
    verdict: Any = None
    components_doc: Any = None
    manifest: Any = None
    try:
        verdict = read_json(root / VERDICT_REL)
    except Exception as exc:  # noqa: BLE001
        add_check("verdict:load", False, f"cannot load {VERDICT_REL}: {exc}")
    try:
        components_doc = read_json(evidence_dir / "components.json")
    except Exception as exc:  # noqa: BLE001
        add_check("components:load", False, f"cannot load components.json: {exc}")
    try:
        manifest = read_json(evidence_dir / MANIFEST_NAME)
    except Exception as exc:  # noqa: BLE001
        add_check("manifest:load", False, f"cannot load {MANIFEST_NAME}: {exc}")

    # ------------------------------------------------------------------
    # 2. Evidence manifest verification
    # ------------------------------------------------------------------
    manifest_out: dict[str, Any] = {
        "schema": None,
        "generated_utc": None,
        "file_count_declared": None,
        "files_listed": 0,
        "verified_files": 0,
        "total_declared_bytes": 0,
        "total_verified_bytes": 0,
        "mismatches": [],
        "missing": [],
        "extra_unlisted": [],
        "duplicates": [],
        "all_ok": False,
    }
    manifest_map: dict[str, dict[str, Any]] = {}
    if isinstance(manifest, dict) and isinstance(manifest.get("files"), list):
        manifest_out["schema"] = manifest.get("schema")
        manifest_out["generated_utc"] = manifest.get("generated_utc")
        manifest_out["file_count_declared"] = manifest.get("file_count")
        add_check(
            "manifest:schema",
            manifest.get("schema") == "dgps4.p85.evidence-manifest.v1",
            f"schema={manifest.get('schema')!r}",
        )
        add_check(
            "manifest:file_count",
            manifest.get("file_count") == EXPECTED_MANIFEST_FILE_COUNT
            and len(manifest["files"]) == EXPECTED_MANIFEST_FILE_COUNT,
            f"declared={manifest.get('file_count')} entries={len(manifest['files'])} expected={EXPECTED_MANIFEST_FILE_COUNT}",
        )
        entries_valid = True
        for entry in manifest["files"]:
            if not (
                isinstance(entry, dict)
                and isinstance(entry.get("path"), str)
                and entry["path"]
                and "/" not in entry["path"]
                and "\\" not in entry["path"]
                and entry["path"] not in (".", "..")
                and isinstance(entry.get("bytes"), int)
                and entry["bytes"] >= 0
                and isinstance(entry.get("sha256"), str)
                and len(entry["sha256"]) == 64
                and all(c in "0123456789abcdef" for c in entry["sha256"])
            ):
                entries_valid = False
                manifest_out["mismatches"].append({"path": str(entry)[:120], "error": "malformed manifest entry"})
                continue
            path = entry["path"]
            if path in manifest_map:
                manifest_out["duplicates"].append(path)
                continue
            manifest_map[path] = entry
        add_check("manifest:entries_valid", entries_valid, "all entries have path/bytes/sha256")
        add_check("manifest:no_duplicates", not manifest_out["duplicates"], f"duplicates={manifest_out['duplicates']}")
        manifest_out["files_listed"] = len(manifest_map)
        manifest_out["total_declared_bytes"] = sum(e["bytes"] for e in manifest_map.values())
        disk_files = sorted(p.name for p in evidence_dir.iterdir() if p.is_file()) if evidence_dir.is_dir() else []
        manifest_out["files_on_disk"] = len(disk_files)
        listed = set(manifest_map)
        disk_set = set(disk_files)
        manifest_out["missing"] = sorted(listed - disk_set)
        manifest_out["extra_unlisted"] = sorted(disk_set - listed - {MANIFEST_NAME})
        for path in sorted(listed):
            entry = manifest_map[path]
            p = evidence_dir / path
            if not p.is_file():
                continue
            b = p.read_bytes()
            actual_sha = sha256_bytes(b)
            if len(b) != entry["bytes"] or actual_sha != entry["sha256"]:
                manifest_out["mismatches"].append(
                    {
                        "path": path,
                        "declared_bytes": entry["bytes"],
                        "actual_bytes": len(b),
                        "declared_sha256": entry["sha256"],
                        "actual_sha256": actual_sha,
                    }
                )
            else:
                manifest_out["verified_files"] += 1
                manifest_out["total_verified_bytes"] += len(b)
        add_check(
            "manifest:all_files_hash_verified",
            manifest_out["verified_files"] == EXPECTED_MANIFEST_FILE_COUNT
            and not manifest_out["mismatches"]
            and manifest_out["files_listed"] == EXPECTED_MANIFEST_FILE_COUNT,
            f"verified={manifest_out['verified_files']}/{manifest_out['files_listed']} mismatches={len(manifest_out['mismatches'])}",
        )
        add_check("manifest:no_missing_files", not manifest_out["missing"], f"missing={manifest_out['missing']}")
        add_check(
            "manifest:no_extra_unlisted_files",
            not manifest_out["extra_unlisted"] and len(disk_files) == EXPECTED_EVIDENCE_DISK_COUNT,
            f"disk={len(disk_files)} extra_unlisted={manifest_out['extra_unlisted']} "
            f"(only {MANIFEST_NAME} may be unlisted)",
        )
        add_check(
            "manifest:byte_total",
            manifest_out["total_verified_bytes"] == manifest_out["total_declared_bytes"] == 1080011,
            f"verified_bytes={manifest_out['total_verified_bytes']} declared_bytes={manifest_out['total_declared_bytes']}",
        )
        manifest_out["all_ok"] = all(
            c["ok"]
            for c in checks
            if c["id"].startswith("manifest:") and c["id"] != "manifest:load"
        )
    else:
        add_check("manifest:structure", False, "manifest is not a dict with a files list")
        manifest_out["all_ok"] = False

    # ------------------------------------------------------------------
    # 3. Components / verdict consistency
    # ------------------------------------------------------------------
    components_out: dict[str, Any] = {
        "schema": None,
        "generated_utc": None,
        "declared_count": 0,
        "verdict_component_count": 0,
        "meta_components": [],
        "declared_status_counts": {},
        "verdict_status_counts": {},
        "evidence_files_in_components": 0,
        "blocking_components": [],
        "blockers_by_component": {},
        "mismatches": [],
        "all_ok": False,
    }
    verdict_components: dict[str, dict[str, Any]] = {}
    declared_components: dict[str, dict[str, Any]] = {}
    if isinstance(components_doc, dict) and isinstance(components_doc.get("components"), list):
        components_out["schema"] = components_doc.get("schema")
        components_out["generated_utc"] = components_doc.get("generated_utc")
        add_check(
            "components:schema",
            components_doc.get("schema") == "dgps4.p85.release-gate-components.v1",
            f"schema={components_doc.get('schema')!r}",
        )
        for comp in components_doc["components"]:
            declared_components[comp["id"]] = comp
        components_out["declared_count"] = len(declared_components)
        add_check(
            "components:declared_count",
            len(declared_components) == EXPECTED_COMPONENTS_DECLARED,
            f"declared={len(declared_components)} expected={EXPECTED_COMPONENTS_DECLARED}",
        )
        comp_evidence_files = components_doc.get("evidence_files", [])
        components_out["evidence_files_in_components"] = len(comp_evidence_files)
        comp_ev_map = {e["path"]: e for e in comp_evidence_files if isinstance(e, dict) and "path" in e}
        expected_ev_paths = set(manifest_map) - {"components.json"}
        add_check(
            "components:evidence_files_equal_manifest_minus_components_json",
            set(comp_ev_map) == expected_ev_paths and len(comp_evidence_files) == len(comp_ev_map) == 35,
            f"components_evidence_files={len(comp_ev_map)} manifest_minus_components={len(expected_ev_paths)}",
        )
        ev_hash_bad = [
            path
            for path, e in comp_ev_map.items()
            if path not in manifest_map
            or e.get("sha256") != manifest_map[path]["sha256"]
            or e.get("bytes") != manifest_map[path]["bytes"]
        ]
        add_check(
            "components:evidence_files_match_manifest_hashes",
            not ev_hash_bad,
            f"mismatches={ev_hash_bad}",
        )
        decl_status: dict[str, int] = {}
        for comp in declared_components.values():
            st = comp.get("status")
            decl_status[st] = decl_status.get(st, 0) + 1
            for ev in comp.get("evidence", []):
                maybe = ev.get("path")
                if maybe not in manifest_map or ev.get("sha256") != manifest_map[maybe]["sha256"] or (
                    "bytes" in ev and ev.get("bytes") != manifest_map[maybe]["bytes"]
                ):
                    components_out["mismatches"].append(f"declared evidence mismatch: {comp['id']}:{maybe}")
        components_out["declared_status_counts"] = decl_status
        add_check(
            "components:declared_status_counts",
            decl_status == EXPECTED_DECLARED_STATUS,
            f"declared_status_counts={decl_status} expected={EXPECTED_DECLARED_STATUS}",
        )

    if isinstance(verdict, dict) and isinstance(verdict.get("components"), list):
        for comp in verdict["components"]:
            verdict_components[comp["id"]] = comp
        components_out["verdict_component_count"] = len(verdict_components)
        components_out["meta_components"] = sorted(set(verdict_components) - set(declared_components))
        add_check(
            "verdict:component_count_and_ids",
            len(verdict_components) == EXPECTED_COMPONENTS_VERDICT
            and components_out["meta_components"] == ["evidence_integrity"]
            and set(declared_components) <= set(verdict_components),
            f"verdict_components={len(verdict_components)} meta={components_out['meta_components']}",
        )
        verd_status: dict[str, int] = {}
        for cid, comp in verdict_components.items():
            st = comp.get("status")
            verd_status[st] = verd_status.get(st, 0) + 1
            if cid in declared_components:
                dcomp = declared_components[cid]
                if comp.get("status") != dcomp.get("status"):
                    components_out["mismatches"].append(f"status {cid}: {comp.get('status')} != {dcomp.get('status')}")
                if comp.get("blockers") != dcomp.get("blockers"):
                    components_out["mismatches"].append(f"blockers differ: {cid}")
                dpaths = [e.get("path") for e in dcomp.get("evidence", [])]
                if comp.get("evidence_paths") != dpaths:
                    components_out["mismatches"].append(f"evidence_paths differ: {cid}")
            if comp.get("status") in ("BLOCKED", "FAIL") and comp.get("blockers"):
                components_out["blocking_components"].append(cid)
                components_out["blockers_by_component"][cid] = len(comp["blockers"])
        components_out["verdict_status_counts"] = verd_status
        add_check(
            "verdict:declared_component_parity",
            not components_out["mismatches"],
            f"mismatches={components_out['mismatches']}",
        )
        add_check(
            "verdict:status_counts",
            verd_status == EXPECTED_VERDICT_STATUS,
            f"verdict_status_counts={verd_status} expected={EXPECTED_VERDICT_STATUS}",
        )
        add_check(
            "verdict:blockers_by_component",
            components_out["blockers_by_component"] == EXPECTED_BLOCKERS_BY_COMPONENT,
            f"blockers_by_component={components_out['blockers_by_component']} expected={EXPECTED_BLOCKERS_BY_COMPONENT}",
        )

        ei = verdict_components.get("evidence_integrity", {})
        ei_details = ei.get("details", {}) if isinstance(ei, dict) else {}
        manifest_sha_actual = anchors_actual["analysis/release_gate/final/evidence_manifest.json"]["sha256"]
        components_sha_actual = anchors_actual["analysis/release_gate/final/components.json"]["sha256"]
        manifest_sha_map = {e["path"]: e["sha256"] for e in manifest_map.values()}
        add_check(
            "verdict:evidence_integrity_component",
            ei.get("status") == "PASS"
            and ei.get("blockers") == []
            and ei_details.get("anchored") is True
            and ei_details.get("components_sha256") == components_sha_actual
            and ei_details.get("manifest_sha256") == manifest_sha_actual
            and ei_details.get("verified_files") == manifest_sha_map,
            f"status={ei.get('status')} anchored={ei_details.get('anchored')} "
            f"components_sha_match={ei_details.get('components_sha256') == components_sha_actual} "
            f"manifest_sha_match={ei_details.get('manifest_sha256') == manifest_sha_actual} "
            f"verified_files_count={len(ei_details.get('verified_files', {}))}",
        )

        vv = verdict.get("verdict", {})
        console = verdict.get("console_gates", {})
        rows = console.get("rows", []) if isinstance(console, dict) else []
        gate_keys = [r.get("key") for r in rows if isinstance(r, dict)]
        gate_statuses = sorted({r.get("status") for r in rows if isinstance(r, dict)})
        add_check(
            "verdict:blockers_total",
            len(vv.get("blockers", [])) == EXPECTED_BLOCKERS_TOTAL,
            f"verdict.blockers={len(vv.get('blockers', []))} expected={EXPECTED_BLOCKERS_TOTAL}",
        )
        add_check(
            "verdict:console_gates_12_pending",
            console.get("status") == "PENDING"
            and console.get("gates_pass") == 0
            and console.get("gates_pending") == 12
            and console.get("gates_fail") == 0
            and len(rows) == 12
            and gate_keys == EXPECTED_GATE_KEYS
            and gate_statuses == ["PENDING"]
            and vv.get("console_pending") == EXPECTED_GATE_KEYS,
            f"status={console.get('status')} pass={console.get('gates_pass')} pending={console.get('gates_pending')} "
            f"fail={console.get('gates_fail')} rows={len(rows)} statuses={gate_statuses}",
        )
        tree = verdict.get("tree", {})
        inputs = verdict.get("inputs", {})
        signoff_sha = anchors_actual["docs/ps4/release_signoff.md"]["sha256"]
        add_check(
            "verdict:header_status_and_tree",
            vv.get("status") == "BLOCKED"
            and vv.get("exit_code") == 2
            and vv.get("release_ready") is False
            and vv.get("host_checks_passed") is False
            and tree.get("branch") == SNAPSHOT_BRANCH
            and tree.get("head") == VERDICT_TREE_HEAD
            and tree.get("dirty") is False
            and tree.get("error") == ""
            and inputs.get("signoff_sha256") == signoff_sha
            and inputs.get("evidence_dir") in (EVIDENCE_DIR_REL, EVIDENCE_DIR_REL.replace("/", "\\")),
            f"status={vv.get('status')} exit={vv.get('exit_code')} release_ready={vv.get('release_ready')} "
            f"tree={tree.get('branch')}@{tree.get('head')} dirty={tree.get('dirty')} "
            f"signoff_sha_match={inputs.get('signoff_sha256') == signoff_sha}",
        )
        components_out["all_ok"] = all(
            c["ok"]
            for c in checks
            if (c["id"].startswith("components:") or c["id"].startswith("verdict:"))
            and c["id"] not in ("components:load",)
        )

    # ------------------------------------------------------------------
    # 4. 15-blocker mapping + facts + closure status
    # ------------------------------------------------------------------
    evidence_json_cache: dict[str, Any] = {}
    evidence_text_cache: dict[str, str] = {}

    def load_evidence_data(name: str) -> Any:
        if name not in evidence_json_cache:
            if name.endswith(".txt"):
                evidence_text_cache[name] = (evidence_dir / name).read_text(encoding="utf-8", errors="replace")
                evidence_json_cache[name] = {"__text__": evidence_text_cache[name]}
            else:
                evidence_json_cache[name] = read_json(evidence_dir / name)
        return evidence_json_cache[name]

    blockers_out: list[dict[str, Any]] = []
    mapped_full_texts: list[str] = []
    policy_by_component: dict[str, list[dict[str, Any]]] = {}
    for policy in BLOCKERS:
        policy_by_component.setdefault(policy["component"], []).append(policy)

    expected_full_in_order = [f"[{p['component']}] {p['text']}" for p in BLOCKERS]
    verdict_blocker_list = []
    if isinstance(verdict, dict):
        verdict_blocker_list = verdict.get("verdict", {}).get("blockers", [])

    add_check(
        "blockers:verdict_list_matches_policy_exactly_in_order",
        verdict_blocker_list == expected_full_in_order,
        f"verdict_blockers={len(verdict_blocker_list)} policy_blockers={len(expected_full_in_order)} "
        f"exact_match={verdict_blocker_list == expected_full_in_order}",
    )

    # Per-component blocker lists in the verdict carry the bare blocker text
    # (the "[component] " prefix is only added in verdict.blockers).
    expected_by_component_full: dict[str, list[str]] = {}
    for policy in BLOCKERS:
        expected_by_component_full.setdefault(policy["component"], []).append(policy["text"])

    comp_lists_ok = True
    comp_lists_detail = []
    for cid, expected_list in expected_by_component_full.items():
        actual_list = verdict_components.get(cid, {}).get("blockers", [])
        ok = actual_list == expected_list
        comp_lists_ok = comp_lists_ok and ok
        comp_lists_detail.append(f"{cid}:{len(actual_list)}/{len(expected_list)}{'' if ok else ' MISMATCH'}")
    add_check(
        "blockers:component_lists_match_policy",
        comp_lists_ok,
        "; ".join(comp_lists_detail),
    )

    for policy in BLOCKERS:
        pid = policy["id"]
        cid = policy["component"]
        full_text = f"[{cid}] {policy['text']}"
        mapped_full_texts.append(full_text)
        comp = verdict_components.get(cid, {})
        blocker_index = None
        if isinstance(comp.get("blockers"), list) and policy["text"] in comp["blockers"]:
            blocker_index = comp["blockers"].index(policy["text"]) + 1
        ev_entries = []
        ev_problems = []
        comp_paths = [e.get("path") for e in declared_components.get(cid, {}).get("evidence", [])]
        for name in policy["evidence"]:
            if name not in manifest_map:
                ev_problems.append(f"{name} not in manifest")
                continue
            declared_by = sorted(
                ocid
                for ocid, ocomp in declared_components.items()
                if name in [e.get("path") for e in ocomp.get("evidence", [])]
            )
            entry = manifest_map[name]
            ev_entries.append(
                {
                    "path": f"{EVIDENCE_DIR_REL}/{name}",
                    "file": name,
                    "bytes": entry["bytes"],
                    "sha256": entry["sha256"],
                    "role": "primary" if name in policy.get("primary", []) else "supporting",
                    "declared_by_component": name in comp_paths,
                    "declared_by_components": declared_by,
                }
            )
        if not any(name in policy.get("primary", []) for name in policy["evidence"]):
            ev_problems.append("primary evidence not a subset of mapped evidence")
        anchor_entries = []
        for rel in policy.get("anchors", []):
            a = anchors_actual.get(rel, {})
            anchor_entries.append(
                {"path": rel, "bytes": a.get("bytes"), "sha256": a.get("sha256"), "role": "anchor"}
            )
        facts_out = []
        facts_ok = True
        for name, segments, op, expected in policy["facts"]:
            try:
                data = load_evidence_data(name)
            except Exception as exc:  # noqa: BLE001
                facts_out.append(
                    {
                        "evidence": f"{EVIDENCE_DIR_REL}/{name}",
                        "path": ".".join(str(s) for s in segments),
                        "op": op,
                        "expected": expected,
                        "actual": f"<load error: {exc}>",
                        "ok": False,
                    }
                )
                facts_ok = False
                continue
            ok, actual = eval_fact(data, segments, op, expected)
            if op == "contains" and isinstance(actual, str) and len(actual) > 240:
                actual_show = actual[:240] + "...<truncated>"
            else:
                actual_show = actual
            facts_out.append(
                {
                    "evidence": f"{EVIDENCE_DIR_REL}/{name}",
                    "path": ".".join(str(s) for s in segments),
                    "op": op,
                    "expected": expected,
                    "actual": actual_show,
                    "ok": bool(ok),
                }
            )
            facts_ok = facts_ok and bool(ok)
        comp_status = comp.get("status")
        closure_status = CLOSURE_OPEN if facts_ok else CLOSURE_CONTRADICTED
        blockers_out.append(
            {
                "id": pid,
                "component": cid,
                "component_status": comp_status,
                "index_in_component": blocker_index,
                "blocker_text": full_text,
                "blocker_text_sha256": sha256_bytes(full_text.encode("utf-8")),
                "closure_status_at_p85": closure_status,
                "closed": False if closure_status == CLOSURE_OPEN else None,
                "closure_basis": policy["basis"],
                "evidence": ev_entries,
                "anchors": anchor_entries,
                "tree_context_refs": policy.get("tree_refs", []),
                "supporting_facts": facts_out,
                "evidence_ok": not ev_problems,
                "facts_ok": facts_ok,
            }
        )
        add_check(
            f"blocker:{pid}:mapped_with_evidence_and_open_facts",
            blocker_index is not None
            and comp_status in ("BLOCKED", "FAIL")
            and not ev_problems
            and bool(ev_entries)
            and facts_ok
            and closure_status == CLOSURE_OPEN,
            f"component={cid} status={comp_status} index={blocker_index} evidence={len(ev_entries)} "
            f"problems={ev_problems} facts={sum(1 for f in facts_out if f['ok'])}/{len(facts_out)} "
            f"closure={closure_status}",
        )

    add_check(
        "blockers:all_15_open_blocked_at_p85",
        len(blockers_out) == EXPECTED_BLOCKERS_TOTAL
        and all(b["closure_status_at_p85"] == CLOSURE_OPEN for b in blockers_out)
        and all(b["closed"] is False for b in blockers_out),
        f"total={len(blockers_out)} open_blocked={sum(1 for b in blockers_out if b['closure_status_at_p85'] == CLOSURE_OPEN)}",
    )

    # ------------------------------------------------------------------
    # 5. Candidate-tree observations (p85 snapshot context)
    # ------------------------------------------------------------------
    tree_observations = []
    for rel, expected_exists, note in TREE_OBSERVATIONS:
        if snapshot_root is not None and (snapshot_root / rel).is_file():
            exists = True
        else:
            exists = (root / rel).exists()
        tree_observations.append(
            {
                "path": rel,
                "expected_exists_at_p85": expected_exists,
                "actual_exists": exists,
                "matches_p85": exists == expected_exists,
                "note": note,
            }
        )
    tree_all_ok = all(o["matches_p85"] for o in tree_observations)
    add_check(
        "tree:p85_context_observations",
        tree_all_ok,
        f"matched={sum(1 for o in tree_observations if o['matches_p85'])}/{len(tree_observations)}",
        required=require_p85_tree,
    )

    # ------------------------------------------------------------------
    # 6. Evidence recency / provenance observations (informational)
    # ------------------------------------------------------------------
    recency: dict[str, Any] = {"notes": []}
    try:
        doc8 = load_evidence_data(DOC8)
        doc8_obs = []
        for rel, meta in doc8.get("audited_docs", {}).items():
            p = root / rel
            actual = None
            if p.is_file():
                raw = p.read_bytes()
                actual = {"bytes": len(raw), "sha256": sha256_bytes(raw)}
            doc8_obs.append(
                {
                    "doc": rel,
                    "audited_bytes": meta.get("bytes"),
                    "audited_sha256": meta.get("sha256"),
                    "current_bytes": actual["bytes"] if actual else None,
                    "current_sha256": actual["sha256"] if actual else None,
                    "matches_current_tree": bool(
                        actual and actual["bytes"] == meta.get("bytes") and actual["sha256"] == meta.get("sha256")
                    ),
                }
            )
        recency["doc_audit_agent8_vs_current_docs"] = {
            "audited_tree": doc8.get("audited_tree", {}).get("sha"),
            "verdict_tree_head": VERDICT_TREE_HEAD,
            "audited_tree_is_verdict_tree": doc8.get("audited_tree", {}).get("sha") == VERDICT_TREE_HEAD,
            "docs": doc8_obs,
        }
    except Exception as exc:  # noqa: BLE001
        recency["doc_audit_agent8_vs_current_docs"] = {"error": str(exc)}
    try:
        tg = load_evidence_data(TG)
        s58 = load_evidence_data(S58)
        actual_signoff = anchors_actual["docs/ps4/release_signoff.md"]
        p_dt = root / "docs/ps4/device_testing.md"
        dt_sha = sha256_bytes(p_dt.read_bytes()) if p_dt.is_file() else None
        recency["truth_gate_and_signoff_audit"] = {
            "truth_gate_tree": tg.get("tree"),
            "truth_gate_inputs_signoff_sha256": tg.get("inputs", {}).get("signoff_sha256"),
            "truth_gate_inputs_signoff_matches_current": tg.get("inputs", {}).get("signoff_sha256") == actual_signoff["sha256"],
            "truth_gate_inputs_device_testing_matches_current": tg.get("inputs", {}).get("device_testing_sha256") == dt_sha,
            "signoff58_source_signoff_sha256": s58.get("source_docs_sha256", {}).get("docs/ps4/release_signoff.md"),
            "signoff58_source_signoff_matches_current": s58.get("source_docs_sha256", {}).get("docs/ps4/release_signoff.md") == actual_signoff["sha256"],
            "signoff58_source_device_testing_matches_current": s58.get("source_docs_sha256", {}).get("docs/ps4/device_testing.md") == dt_sha,
            "signoff58_run_tree": s58.get("git_head_at_run"),
            "signoff58_base_head": s58.get("base_head"),
        }
    except Exception as exc:  # noqa: BLE001
        recency["truth_gate_and_signoff_audit"] = {"error": str(exc)}
    try:
        bh = load_evidence_data(BH)
        rg = load_evidence_data(RG11)
        recency["origin_main_snapshots"] = {
            "branch_heads_main": bh.get("heads", {}).get("main"),
            "agent11_snapshot_origin_main": rg.get("origin_main", {}).get("head_sha"),
            "agent11_snapshot_utc": rg.get("snapshot_utc"),
            "wave5_merges_on_main_at_snapshot": rg.get("origin_main", {}).get("wave5_merges_on_main"),
            "note": (
                "branch_heads.json records main=4d32e970... while agent-11 snapshots were taken on "
                "main=b4cdd43c...; the p85 report describes 4d32e97 as b4cdd43c + 2 fleet doc commits. "
                "No wave-5 port branch is merged to main at the p85 snapshot."
            ),
        }
    except Exception as exc:  # noqa: BLE001
        recency["origin_main_snapshots"] = {"error": str(exc)}
    recency["notes"] = [
        "doc_audit_agent8.json was generated on audited tree 9de56b1db128fccc2e9b2020662b859221da45b5 (2026-12-30T14:37:37Z), which predates the p85 final verdict tree df88f5dd...; docs/RELEASE_GAPS.md (84592 B -> 150047 B) and docs/ps4/release_signoff.md (11628 B -> 16466 B) changed after that audit. The doc_audit evidence supports the wave-4 stale-claims blocker at its snapshot but must be re-run for p94 doc reconciliation closure.",
        "truth_gate.json was generated at 2026-12-30T15:29:13Z on tree 21941ba2... with dirty=true (WIP candidate), inputs.signoff_sha256=636bcce1... (same as final anchor) and 12/12 gates PENDING; final_verdict.json was generated at 2026-12-30T15:41:38Z on clean tree df88f5dd... . A fresh truth-gate rerun on the merged candidate is still required for p95.",
        "signoff_12gate_truth_agent58.json audited earlier revisions of docs/ps4/release_signoff.md (9af12513...) and docs/ps4/device_testing.md (40ae062f...); current candidate docs are 636bcce1... and a3afd99f... respectively. Both the earlier audit and final truth_gate agree on 0 PASS / 12 PENDING, so the hardware truth is unchanged.",
        "parity_placeholder_evidence.json was generated at 2026-12-30T13:55:00Z against main b4cdd43c and P85 candidate work; p85 final verdict carries its 0-original-goldens finding forward. No new original goldens or real original-vs-port captures are in the p85 evidence bundle.",
        "wave5_no_placeholders.json has no timestamp field; its summary (FAIL, 85 findings, 44 blockers, 41 warnings, 10/10 rules, 213 files) matches the p85 final report and verdict blocker verbatim.",
    ]

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    required_checks = [c for c in checks if c.get("required", True)]
    failed_required = [c for c in required_checks if not c["ok"]]
    all_ok = not failed_required
    summary = {
        "result": "PASS_15_OF_15_OPEN_BLOCKED_AT_P85" if all_ok else "FAIL_AUDIT_CHECKS",
        "blockers_total": len(blockers_out),
        "blockers_open_blocked": sum(1 for b in blockers_out if b["closure_status_at_p85"] == CLOSURE_OPEN),
        "blockers_closed": 0,
        "blockers_by_component": {
            cid: sum(1 for b in blockers_out if b["component"] == cid)
            for cid in ("release_artifacts", "parity_original", "no_placeholder", "p28_runtime", "p30_release", "docs_claims")
        },
        "blocking_components": sorted({b["component"] for b in blockers_out}),
        "evidence_files_verified": manifest_out.get("verified_files", 0),
        "evidence_files_expected": EXPECTED_MANIFEST_FILE_COUNT,
        "evidence_bytes_verified": manifest_out.get("total_verified_bytes", 0),
        "anchors_ok": sum(1 for c in checks if c["id"].startswith("anchor:") and c["ok"]),
        "anchors_total": len(ANCHORS),
        "checks_total": len(checks),
        "checks_required": len(required_checks),
        "checks_required_passed": len(required_checks) - len(failed_required),
        "checks_required_failed": len(failed_required),
        "failed_check_ids": [c["id"] for c in failed_required],
        "exit_code": 0 if all_ok else 1,
    }

    verdict_summary = {}
    if isinstance(verdict, dict):
        vv = verdict.get("verdict", {})
        console = verdict.get("console_gates", {})
        verdict_summary = {
            "status": vv.get("status"),
            "exit_code": vv.get("exit_code"),
            "release_ready": vv.get("release_ready"),
            "host_checks_passed": vv.get("host_checks_passed"),
            "blocker_count": len(vv.get("blockers", [])),
            "console_gates": {
                "status": console.get("status"),
                "pass": console.get("gates_pass"),
                "pending": console.get("gates_pending"),
                "fail": console.get("gates_fail"),
            },
        }

    tree_context: dict[str, Any] = {
        "asserted_required": bool(require_p85_tree),
        "all_match_p85": tree_all_ok,
        "matched": sum(1 for o in tree_observations if o["matches_p85"]),
        "total": len(tree_observations),
        "observations": tree_observations,
    }

    def _display_path(p: Path) -> str:
        try:
            return p.relative_to(root).as_posix()
        except ValueError:
            return f"external:{p.name}"

    if snapshot_root is not None:
        tree_context["snapshot_root"] = _display_path(snapshot_root)
    if signoff_snapshot is not None:
        tree_context["signoff_snapshot"] = _display_path(signoff_snapshot)

    audit = {
        "schema": SCHEMA,
        "task": TASK,
        "helper": HELPER,
        "slice": SLICE,
        "snapshot": {
            "branch": SNAPSHOT_BRANCH,
            "branch_tip": SNAPSHOT_TIP,
            "verdict_tree_head": VERDICT_TREE_HEAD,
            "gate_generated_utc": verdict.get("generated_utc") if isinstance(verdict, dict) else None,
            "verdict": verdict_summary,
        },
        "anchors": {"all_ok": anchors_all_ok, "files": anchors_actual},
        "evidence_manifest": manifest_out,
        "components": components_out,
        "blockers": blockers_out,
        "tree_context": tree_context,
        "evidence_recency": recency,
        "checks": checks,
        "summary": summary,
    }
    return audit


def render_json(audit: dict[str, Any]) -> str:
    return json.dumps(audit, indent=2, ensure_ascii=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Independent p85 15-blocker evidence audit (agent-25, p94 helper)")
    parser.add_argument(
        "--repo-root",
        default=str(Path(__file__).resolve().parents[3]),
        help="Repository root containing analysis/release_gate/final (default: repo root of this script)",
    )
    parser.add_argument("--out", default="", help="Write deterministic JSON audit to this path (LF newlines)")
    parser.add_argument(
        "--require-p85-tree",
        action="store_true",
        help="Make the p85 candidate-tree context observations a required check (run on p85 f32138b4)",
    )
    parser.add_argument(
        "--signoff-snapshot",
        default="",
        help=(
            "Frozen p85 docs/ps4/release_signoff.md to hash for the signoff anchor "
            "(relative paths resolve against --repo-root)"
        ),
    )
    parser.add_argument(
        "--p85-snapshot-root",
        default="",
        help=(
            "Frozen p85 tree overlay directory (e.g. analysis/release_gate/p94_p85_snapshot); "
            "supplies p85 signoff + p85-only tree-context files on a reconciled tree "
            "(relative paths resolve against --repo-root)"
        ),
    )
    parser.add_argument("--quiet", action="store_true", help="Only print the one-line summary")
    args = parser.parse_args(argv)

    root = Path(args.repo_root)
    if not root.is_dir():
        print(f"ERROR: repo root not found: {root}", file=sys.stderr)
        return 2
    signoff_snapshot = None
    if args.signoff_snapshot:
        signoff_snapshot = Path(args.signoff_snapshot)
        if not signoff_snapshot.is_absolute():
            signoff_snapshot = root / signoff_snapshot
    snapshot_root = None
    if args.p85_snapshot_root:
        snapshot_root = Path(args.p85_snapshot_root)
        if not snapshot_root.is_absolute():
            snapshot_root = root / snapshot_root
    try:
        audit = build_audit(
            root,
            require_p85_tree=args.require_p85_tree,
            signoff_snapshot=signoff_snapshot,
            snapshot_root=snapshot_root,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: audit failed unexpectedly: {exc}", file=sys.stderr)
        return 2

    text = render_json(audit)
    if args.out:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = root / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    s = audit["summary"]
    if args.quiet:
        print(
            f"{s['result']} blockers={s['blockers_total']} open_blocked={s['blockers_open_blocked']} "
            f"closed={s['blockers_closed']} evidence={s['evidence_files_verified']}/{s['evidence_files_expected']} "
            f"checks={s['checks_required_passed']}/{s['checks_required']} exit={s['exit_code']}"
        )
    else:
        print(f"p85 15-blocker evidence audit (agent-25, p94 helper) root={root}")
        for c in audit.get("checks", []):
            print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']}: {c['detail']}")
        print(
            f"SUMMARY {s['result']}: blockers={s['blockers_total']} (open_blocked={s['blockers_open_blocked']}, "
            f"closed={s['blockers_closed']}); evidence={s['evidence_files_verified']}/{s['evidence_files_expected']} "
            f"files ({s['evidence_bytes_verified']} B); anchors={s['anchors_ok']}/{s['anchors_total']}; "
            f"required checks={s['checks_required_passed']}/{s['checks_required']}; exit={s['exit_code']}"
        )
    return int(s["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
