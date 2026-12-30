#!/usr/bin/env python3
"""p95 helper (agent-18): slice-blocker -> upstream-evidence map + closure re-audit.

Companion to ``p95_slice_preflight_agent18.py``.  The preflight answers "which
wave-5 slice deliverables are READY vs CONFLICT/INCOMPLETE/MISSING against the
published candidate base".  This tool answers the follow-up question assigned
to agent-18: for every slice blocker recorded on candidate
``44401792`` (4 CONFLICT + 4 INCOMPLETE + 4 MISSING), what upstream evidence
exists on origin NOW, is that evidence real (hashes/bytes/report/done marker/
audit JSONs verified against the actual git tree blobs), and what remains?

It also re-audits the p85 15-blocker closure table using a refreshed preflight
JSON and maps each of the 15 release blockers to its upstream slice evidence.
Two invariants are enforced fail-closed:

1. **Upstream evidence != release closure.**  A slice being upstream-ready or
   even merged never flips a release blocker to CLOSED by itself: the gate
   closure column is taken verbatim from the refreshed preflight (derived from
   ``release_gate.py`` / fresh evidence bundle), and a truthfulness violation is
   recorded if a release blocker is CLOSED while the live gate exit is non-zero.
2. **Only a real ``release_gate.py`` exit 0 yields RELEASE_READY.**  Otherwise
   the truthful verdict is BLOCKED, regardless of how much upstream evidence is
   ready.

Exit codes:
  0  all 12 baseline slice blockers are READY_TO_MERGE and the closure /
     verdict audit is consistent and truthful (still never a release signoff)
  2  mapping gaps remain (expected while slices are unmerged / p93 PKG v2.1 /
     owner p95 candidate are unpublished)
  1  tool/usage error
  3  --selftest ok
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

SCHEMA = "dgps4.p95.upstream-evidence-map.v1"
TOOL_ID = "tools/ps4/release_gate/p95_upstream_evidence_map_agent18.py"
DEFAULT_BASE_REF = "origin/agent-4/help-p95"
DEFAULT_BASELINE = "analysis/release_gate/p95_slice_preflight_44401792_agent18.json"
DEFAULT_REFRESH = "analysis/release_gate/p95_slice_preflight_refresh_agent18.json"
DEFAULT_GITHUB_REPO = "aminegold2011-crypto/drunken-goddess-ps4"

# Pinned upstream artifact evidence (owner-published values verified below).
P28_RUNTIME_ENGINE_H_SHA256 = "2723233202051927393fcca95cb58bdb98b37b25dcb810ed6d249e05d8357f29"
P28_RUNTIME_ENGINE_CPP_SHA256 = "fa426480a5fa03e60aab9fb99cf73d04aa38ed74088a472c8126e6b2fe0b5b37"
P92_ELF_SHA256 = "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35"
P92_ELF_BYTES = 7950664
P92_SHADER_MANIFEST_SHA256 = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
P92_SHADER_SB_COUNT = 7
PKG_V21_TAG = "ps4-fake-pkg-v2.1"
# a51 v2.1 interim evidence (reports/evidence/p93/release_metadata @ a8fc9f2a, 18:34:45Z):
# PKG 2,578,644,992 B sha256 50899a05..., ELF 8,424,520 B sha256 be81fbd2...
PKG_V21_PKG_SHA256 = "50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e"
PKG_V21_ELF_SHA256 = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
PKG_V21_ELF_BYTES = 8424520

REQUIRED_HEADINGS = ("Summary", "Findings", "Changes", "Verification", "Handoff/Next steps")
HEX64_RE = re.compile(r"\b[0-9a-f]{64}\b")

# Baseline slice status on candidate 44401792 (from
# p95_slice_preflight_44401792_agent18.json).  Used when --baseline-preflight is
# not supplied or omits a slice.
EMBEDDED_BASELINE = {
    "p16": ("INCOMPLETE", ["owner report reports/tasks/p16.md missing on branch", "no done/p16 marker"]),
    "p86": ("CONFLICT", ["merge conflict with base (5 paths)"]),
    "p87": ("INCOMPLETE", ["owner report reports/tasks/p87.md missing on branch", "no done/p87 marker"]),
    "p20": ("INCOMPLETE", ["owner report reports/tasks/p20.md missing on branch", "no done/p20 marker",
                           "contract check failed: playthrough parity doc committed (docs/parity_playthrough.md)"]),
    "p88": ("MISSING", ["no owner branch agent-N/p88 on origin"]),
    "p89": ("READY_DONE", []),
    "p90": ("INCOMPLETE", ["owner report reports/tasks/p90.md missing on branch", "no done/p90 marker"]),
    "p28": ("CONFLICT", ["merge conflict with base (17 paths)"]),
    "p91": ("MISSING", ["no owner branch agent-N/p91 on origin"]),
    "p92": ("MISSING", ["no owner branch agent-N/p92 on origin"]),
    "p93": ("CONFLICT", ["merge conflict with base (1 paths)", "owner report reports/tasks/p93.md missing on branch",
                         "no done/p93 marker"]),
    "p94": ("CONFLICT", ["merge conflict with base (11 paths)"]),
    "p95": ("MISSING", ["owner branch agent-2/p95 not pushed"]),
}

SLICE_ORDER = ["p16", "p86", "p87", "p20", "p88", "p89", "p90", "p28", "p91", "p92", "p93", "p94", "p95"]
OWNER_HINTS = {
    "p16": "agent-60", "p86": "agent-5", "p87": "agent-50", "p20": "agent-44", "p88": "agent-33",
    "p89": "agent-34", "p90": "agent-12", "p28": "agent-13", "p91": "agent-23", "p92": "agent-48",
    "p93": "agent-51", "p94": "agent-35", "p95": "agent-2",
}

# Probe spec reference syntax: ref="owner" -> the slice owner branch on origin.
def _p(kind, label, gate=True, **kw):
    d = {"kind": kind, "label": label, "gate": gate}
    d.update(kw)
    return d


def slice_probes():
    """Build slice probe specs (reads pinned constants at call time)."""
    return {
    "p16": [
        _p("report", "p16 report valid", path="reports/tasks/p16.md", min_bytes=900),
        _p("done", "done/p16 marker"),
        _p("any_path", "search runtime source present", pattern="src/gameplay/search_runtime*"),
        _p("report_regex", "report documents search scope", path="reports/tasks/p16.md", regex=r"(?i)search"),
    ],
    "p86": [
        _p("report", "p86 report valid", path="reports/tasks/p86.md", min_bytes=900),
        _p("done", "done/p86 marker"),
        _p("path", "scoring.cpp present", path="src/gameplay/scoring.cpp"),
        _p("path", "scoring_recovered.cpp present", path="src/gameplay/scoring_recovered.cpp"),
        _p("any_path", "scoring UI tests present", pattern="tests/scoring_ui/*"),
        _p("report_regex", "report documents scoring scope", path="reports/tasks/p86.md", regex=r"(?i)scoring"),
    ],
    "p87": [
        _p("report", "p87 report valid", path="reports/tasks/p87.md", min_bytes=900),
        _p("done", "done/p87 marker"),
        _p("any_path", "fam skill tests present", pattern="tests/*fam*"),
        _p("report_regex", "report documents Fam scope", path="reports/tasks/p87.md", regex=r"(?i)fam"),
    ],
    "p20": [
        _p("report", "p20 report valid", path="reports/tasks/p20.md", min_bytes=900),
        _p("done", "done/p20 marker"),
        _p("path", "playthrough parity doc committed", path="docs/parity_playthrough.md"),
        _p("report_regex", "report documents deterministic trace", path="reports/tasks/p20.md", regex=r"(?i)trace"),
    ],
    "p88": [
        _p("report", "p88 report valid", path="reports/tasks/p88.md", min_bytes=900),
        _p("done", "done/p88 marker"),
        _p("path", "p88 parity evidence committed", path="analysis/ui/runtime/p88_parity.json"),
        _p("report_regex", "report documents screenshot parity", path="reports/tasks/p88.md", regex=r"(?i)(screenshot|original)"),
        _p("report_regex", "report documents 57 compared pairs", path="reports/tasks/p88.md", regex=r"57"),
        _p("p88_parity", "p88 parity json: 66 originals / 57 compared / 0 full-frame PASS",
           path="analysis/ui/runtime/p88_parity.json", expected_total=66, expected_compared=57,
           expected_full_frame_pass=0),
        _p("p88_parity", "p88 full-frame PASS > 0 (true screenshot parity closure)",
           path="analysis/ui/runtime/p88_parity.json", min_full_frame_pass=1, gate=False),
    ],
    "p89": [
        _p("report", "p89 report valid", path="reports/tasks/p89.md", min_bytes=900),
        _p("done", "done/p89 marker"),
        _p("path", "p14 parity tool merged", path="tools/parity/run_parity.py"),
        _p("json_original_goldens", "golden manifest has >=1 original entry",
           path="tools/parity/goldens/manifest.json", min_original=1),
        _p("json_original_goldens", "original goldens are gate=true (true parity closure)",
           path="tools/parity/goldens/manifest.json", min_gate_true=1, gate=False),
    ],
    "p90": [
        _p("report", "p90 report valid", path="reports/tasks/p90.md", min_bytes=900),
        _p("done", "done/p90 marker"),
        _p("report_regex", "report documents strict scan", path="reports/tasks/p90.md", regex=r"(?i)(strict|no[_-]?placeholder)"),
        _p("report_regex", "report documents before/after findings", path="reports/tasks/p90.md", regex=r"(?i)(before|after|findings)"),
    ],
    "p28": [
        _p("report", "p28 report valid", path="reports/tasks/p28.md", min_bytes=900),
        _p("done", "done/p28 marker"),
        _p("file_sha256", "runtime_engine.h pinned sha256", path="src/ps4_app/runtime_engine.h",
           expected=P28_RUNTIME_ENGINE_H_SHA256, crlf_fallback=False),
        _p("file_sha256", "runtime_engine.cpp pinned sha256", path="src/ps4_app/runtime_engine.cpp",
           expected=P28_RUNTIME_ENGINE_CPP_SHA256, crlf_fallback=False),
        _p("path", "test_runtime_real_flow.cpp present", path="tests/ps4_app/test_runtime_real_flow.cpp"),
        _p("path", "test_runtime_engine.cpp present", path="tests/ps4_app/test_runtime_engine.cpp"),
        _p("path", "tools/ps4/p28/verify_p28.py present", path="tools/ps4/p28/verify_p28.py"),
        _p("report_regex", "report documents RuntimeEngine", path="reports/tasks/p28.md", regex=r"(?i)RuntimeEngine"),
    ],
    "p91": [
        _p("report", "p91 report valid", path="reports/tasks/p91.md", min_bytes=900),
        _p("done", "done/p91 marker"),
        _p("file_sha256", "runtime_engine.h pinned sha256 (p28 core)", path="src/ps4_app/runtime_engine.h",
           expected=P28_RUNTIME_ENGINE_H_SHA256, crlf_fallback=False),
        _p("file_sha256", "runtime_engine.cpp pinned sha256 (p28 core)", path="src/ps4_app/runtime_engine.cpp",
           expected=P28_RUNTIME_ENGINE_CPP_SHA256, crlf_fallback=False),
        _p("content_regex", "ps4_entry.cpp wires RuntimeEngine", path="src/ps4_app/ps4_entry.cpp",
           regex=r"RuntimeEngine"),
        _p("path", "runtime_entry_v2.md committed", path="docs/ps4/runtime_entry_v2.md"),
        _p("path", "test_runtime_real_flow.cpp present", path="tests/ps4_app/test_runtime_real_flow.cpp"),
        _p("path", "test_entry_real_flow.cpp present", path="tests/ps4_app/test_entry_real_flow.cpp"),
        _p("report_regex", "report documents RuntimeEngine", path="reports/tasks/p91.md", regex=r"(?i)RuntimeEngine"),
    ],
    "p92": [
        _p("report", "p92 report valid", path="reports/tasks/p92.md", min_bytes=900),
        _p("done", "done/p92 marker"),
        _p("report_regex", "report records final ELF sha256", path="reports/tasks/p92.md",
           regex=re.escape(P92_ELF_SHA256)),
        _p("report_regex", "report records ELF bytes 7,950,664", path="reports/tasks/p92.md",
           regex=r"7,950,664|7950664"),
        _p("content_regex", "build-info elf_sha256", path="reports/evidence/p92/build-info.txt",
           regex=rf"^elf_sha256={re.escape(P92_ELF_SHA256)}$", multiline=True),
        _p("content_regex", "build-info elf_bytes", path="reports/evidence/p92/build-info.txt",
           regex=rf"^elf_bytes={P92_ELF_BYTES}$", multiline=True),
        _p("content_regex", "build-info GNM ON", path="reports/evidence/p92/build-info.txt",
           regex=r"^render_ps4_gnm=ON$", multiline=True),
        _p("content_regex", "build-info opengnm backend", path="reports/evidence/p92/build-info.txt",
           regex=r"^gnm_backend=opengnm$", multiline=True),
        _p("content_regex", "build-info shader manifest sha256", path="reports/evidence/p92/build-info.txt",
           regex=rf"^shader_manifest_sha256={re.escape(P92_SHADER_MANIFEST_SHA256)}$", multiline=True),
        _p("content_regex", "build-info 7 shaders", path="reports/evidence/p92/build-info.txt",
           regex=rf"^shader_sb_count={P92_SHADER_SB_COUNT}$", multiline=True),
        _p("sha256sums", "SHA256SUMS manifest verified (CRLF-aware)",
           path="reports/evidence/p92/SHA256SUMS.txt",
           require_listed=["build-info.txt", "shader-manifest.json", "cmake-build.log",
                           "drunken_goddess.readelf-header.txt"]),
        _p("shader_manifest", "shader-manifest.json 7 shaders + pinned CRLF sha",
           path="reports/evidence/p92/shader-manifest.json", expected_sha256=P92_SHADER_MANIFEST_SHA256,
           expected_count=P92_SHADER_SB_COUNT),
        _p("audit_json", "strict source audit 10/10", path="reports/evidence/p92/audit_source.json",
           expected_passed=10),
        _p("audit_json", "strict ELF audit 7/7", path="reports/evidence/p92/audit_elf.json",
           expected_passed=7),
        _p("audit_json", "strict state audit 5/5", path="reports/evidence/p92/audit_state.json",
           expected_passed=5),
        _p("audit_json", "combined verify 22/22", path="reports/evidence/p92/audit_verify.json",
           expected_passed=22),
        _p("audit_json", "p91 verifier 19/19", path="reports/evidence/p92/p91_verify.json",
           expected_passed=19),
        _p("content_regex", "host ctest 165/165", path="reports/evidence/p92/host_ctest.log",
           regex=r"100% tests passed, 0 tests failed out of 165"),
        _p("report_regex", "report documents GNM-ON", path="reports/tasks/p92.md", regex=r"(?i)gnm"),
        _p("report_regex", "report documents strict entry audit", path="reports/tasks/p92.md", regex=r"(?i)audit"),
    ],
    "p93": [
        _p("report", "p93 report valid", path="reports/tasks/p93.md", min_bytes=900),
        _p("done", "done/p93 marker"),
        _p("tag_exists", "release tag ps4-fake-pkg-v2.1 published", tag=PKG_V21_TAG),
        _p("path", "v2.1 release metadata manifest committed",
           path="reports/evidence/p93/release_metadata/release-manifest.json"),
        _p("content_regex", "v2.1 release manifest PKG sha256 50899a05...",
           path="reports/evidence/p93/release_metadata/release-manifest.json",
           regex=re.escape(PKG_V21_PKG_SHA256)),
        _p("content_regex", "v2.1 build-info GNM ON + ELF be81fbd2... 8,424,520 B",
           path="reports/evidence/p93/release_metadata/build-info.txt",
           regex=rf"^elf_bytes={PKG_V21_ELF_BYTES}$", multiline=True),
        _p("content_regex", "v2.1 build-info elf_sha256 be81fbd2...",
           path="reports/evidence/p93/release_metadata/build-info.txt",
           regex=rf"^elf_sha256={PKG_V21_ELF_SHA256}$", multiline=True),
        _p("content_regex", "v2.1 ELF equals p92 pinned d6942f9a (divergence check)",
           path="reports/evidence/p93/release_metadata/build-info.txt",
           regex=rf"^elf_sha256={re.escape(P92_ELF_SHA256)}$", multiline=True, gate=False),
        _p("report_regex", "report documents PKG v2.1", path="reports/tasks/p93.md", regex=r"(?i)v2\.1"),
        _p("report_new_sha256", "report contains a new artifact sha256 (not v2.0 pkg/p21 elf)",
           path="reports/tasks/p93.md"),
    ],
    "p94": [
        _p("report", "p94 report valid", path="reports/tasks/p94.md", min_bytes=900),
        _p("done", "done/p94 marker"),
        _p("path", "p94 blocker audit evidence committed", path="analysis/release_gate/p94_p85_blocker_audit.json"),
        _p("path", "RELEASE_GAPS.md present", path="docs/RELEASE_GAPS.md"),
        _p("path", "release_signoff.md present", path="docs/ps4/release_signoff.md"),
        _p("absent_regex", "no stale host_build_tests.json citation in project_status.md",
           path="docs/project_status.md", regex=r"host_build_tests\.json", gate=False),
        _p("absent_regex", "no stale host_build_tests.json citation in RELEASE_NOTES.md",
           path="docs/RELEASE_NOTES.md", regex=r"host_build_tests\.json", gate=False),
    ],
    "p95": [
        _p("ref_exists", "owner branch agent-2/p95 pushed", ref="refs/remotes/origin/agent-2/p95"),
        _p("report", "p95 report valid", path="reports/tasks/p95.md", min_bytes=900),
        _p("done", "done/p95 marker"),
        _p("report_regex", "report states truthful gate verdict", path="reports/tasks/p95.md",
           regex=r"(?i)(BLOCKED|RELEASE_READY|PENDING)"),
    ],
    }


SLICE_PROBES = slice_probes()

SLICE_RESOLUTION = {
    "p16": "Merge agent-60/p16 @5a820621 resolving 2 conflicts (docs/gameplay/p16_agent57_cleanroom_audit.md, tests/gameplay/test_p16_agent45_signed_number.py); report + done/p16 now present.",
    "p86": "Merge agent-5/p86 @3249452b resolving 5 conflicts (session_controller.md, main_game_session.cpp, test_main_game_session_scenario.cpp, test_p16_agent45_signed_number.py, test_scoring_ui.cpp); owner a2's local 3f8cc1ff is not on origin.",
    "p87": "Owner agent-50/p87 @4f5336df still has no reports/tasks/p87.md and no done/p87; 2 conflicts (analysis/gameplay/p87_fam_level_conformance.json, tools/gameplay/p87_fam_level_conformance.py); helper a41 @f7585ba3 verified 501/501 build + 7 host suites + 11744 vectors on 4f5336df, but wiring of p87_agent43 module into main_game_session.cpp is still absent on owner head.",
    "p20": "agent-44/p20 @a35c7023 (WIP snapshot, 1 ahead) now has docs/parity_playthrough.md but 1 conflict (CMakeLists.txt), no reports/tasks/p20.md, no done/p20; helper a49 reports docs/parity_playthrough.md is stale vs actual trace (730 rec/98170 B vs 732 rec/99117 B sha ad0fbdb6) and owner's local 6ff4cc7 (p86 merge + fixes) is not pushed.",
    "p88": "READY_DONE: owner agent-33/p88 @b9c4a242 merges clean (10 ahead, 0 conflicts), reports/tasks/p88.md + done/p88 @9aed765c; 66 originals verified, 57 compared = 4 UI_NEAR_MATCH / 53 UI_RESIDUAL / 0 full-frame PASS (no live 3D/movie background in standalone host), 124 UI tests; residual blockers U+00D7 atlas/WB_Setting overlay/disabled-title/version. Does NOT close B03/B04/B15 (p89 original goldens remain gate=false).",
    "p89": "Merged READY_DONE (clean, 0 conflicts); parity caveat: 3 original goldens are reference-only gate=false (ORIGINAL_PARITY_GAP), 66 captured-image files 37,072,338 B need policy review.",
    "p90": "agent-12/p90 @15c9459a merges clean (6 ahead) but has no reports/tasks/p90.md and no done/p90; owner follow-up on regressed UI/runtime ctest expectations pending.",
    "p28": "Do NOT merge 5b7ab1b0 wholesale: divergent from old main (17 conflicts; branch tree predates 182 base commits and lacks 677 base paths). Additive path: p91 @6d4211a already carries runtime_engine.{h,cpp} + tests on p95 base (clean); cherry-pick reports/tasks/p28.md + tools/ps4/p28/* + GNM-ON scripts as needed.",
    "p91": "READY_DONE: clean merge (3 ahead, 0 conflicts), report 10,218 B + done/p91; ps4_entry.cpp wires RuntimeEngine, runtime_entry_v2.md present, engine hashes match p28 pinned values.",
    "p92": "Do NOT merge 078516f5 wholesale: p28-chain branch divergent from old main (18 conflicts; lacks 677 base paths). ELF d6942f9a (7,950,664 B) is verified via evidence (build-info GNM ON/opengnm, SHA256SUMS CRLF-aware, 7-shader manifest, audits 10/10+7/7+5/5+verify 22/22, p91 verifier 19/19, ctest 165/165); p92 report is PENDING on PS4 hardware. Caveat: ELF was built from the p28 chain (old data/config). Integration branches: agent-54/help-p92 @b19544d5 and agent-45/help-p92 @e114d4ce both build GNM-ON ELF 931aa31a (8,424,032 B, 7 shaders); a51 integration @ef7b95f + input_flow patch builds be81fbd2 (8,424,520 B) but a54/a16 flag ef7b95f is missing 5 p28 GNM files (a16 rebuilt identical be81fbd2 after adding them). Candidate needs the full GNM tree + input-driven runtime_entry_flow + evidence, not the divergent owner chain.",
    "p93": "agent-51/p93 @a8fc9f2a: 1 conflict (tools/ci/validate_repo.py); v2.1 evidence committed (reports/evidence/p93/release_metadata: PKG 2,578,644,992 B sha256 50899a05..., ELF be81fbd2 8,424,520 B; verify_p30_release_v21_artifact.json verdict PASS with pkg_validate 28/0 + pkg_extract 108/108) but NO reports/tasks/p93.md, NO done/p93, NO ps4-fake-pkg-v2.1 tag or GitHub release; ELF be81fbd2 != p92 d6942f9a (divergence caveat); committed release_metadata/build-info.txt (2547 B) differs from the SHA256SUMS-pinned release copy (21026ceb..., 2575 B) and package-report.json + pkg parts are not committed. Final PKG v2.1 publication still required.",
    "p94": "Merge agent-35/p94 @b4b9ec56 resolving 11 docs/tools conflicts; report 24,193 B + done/p94; fix the 2 stale host_build_tests.json citations flagged by a47 (docs/project_status.md:449, docs/RELEASE_NOTES.md:311) before merge.",
    "p95": "Owner agent-2/p95 now pushed @6d4211a6 = candidate 44401792 + p91 only (3 ahead, clean merge); no reports/tasks/p95.md, no done/p95, no merged p86/p16/p90/p92/p93/p94/p88/p87/p20; candidate still carries the stale p85 evidence bundle (freshness fail) and 15 BLOCKED blockers. Push merged candidate + report and rerun preflight + this map.",
}

# 15 p85 release blockers mapped to upstream slices + readiness fact expression.
# Each row: id, component, baseline text (short), slices, fact keys required.
RELEASE_BLOCKERS = [
    {"id": "B01", "component": "release_artifacts", "slices": ["p92", "p93"],
     "requires": "v2.1 repack with final ELF/PKG artifact evidence (new pkg + elf sha256, final_runtime_packaged=true)",
     "facts": ["p92_elf_verified", "p93_pkg_published"]},
    {"id": "B02", "component": "release_artifacts", "slices": [],
     "requires": "12/12 PS4 console hardware sign-off gates PASS with verified run dir",
     "facts": ["console_12_pass"]},
    {"id": "B03", "component": "parity_original", "slices": ["p89"],
     "requires": "original golden traces / original-vs-port screenshot pairs that actually gate (not reference-only)",
     "facts": ["p89_original_gate_true"]},
    {"id": "B04", "component": "parity_original", "slices": ["p89"],
     "requires": "p14 parity tool merged into candidate AND original goldens gate=true",
     "facts": ["p89_tool_present", "p89_original_gate_true"]},
    {"id": "B05", "component": "no_placeholder", "slices": ["p90"],
     "requires": "strict wave-5 placeholder scan rc=0 (0 blockers / 0 findings) on candidate",
     "facts": ["p90_ready", "strict_live_rc_zero"]},
    {"id": "B06", "component": "p28_runtime", "slices": ["p28"],
     "requires": "reports/tasks/p28.md present on candidate",
     "facts": ["p28_report_done"]},
    {"id": "B07", "component": "p28_runtime", "slices": ["p91", "p92"],
     "requires": "ps4_entry.cpp wires RuntimeEngine + entry/p92 strict audit evidence PASS",
     "facts": ["p91_entry_wired", "p92_audit_pass"]},
    {"id": "B08", "component": "p28_runtime", "slices": ["p28", "p91"],
     "requires": "src/ps4_app/runtime_engine.{h,cpp} present on candidate (pinned hashes)",
     "facts": ["p91_entry_wired"]},
    {"id": "B09", "component": "p28_runtime", "slices": ["p28", "p91"],
     "requires": "runtime_engine.* + docs/ps4/runtime_entry_v2.md + test_runtime_real_flow.cpp on candidate",
     "facts": ["p91_entry_wired"]},
    {"id": "B10", "component": "p30_release", "slices": ["p92", "p93"],
     "requires": "v2.1 PKG repack with final p29+p28 runtime",
     "facts": ["p92_elf_verified", "p93_pkg_published"]},
    {"id": "B11", "component": "p30_release", "slices": ["p30"],
     "requires": "p30 tip 75e58829 ancestor of origin/main",
     "facts": ["p30_in_main"]},
    {"id": "B12", "component": "docs_claims", "slices": [],
     "requires": "12/12 console gates PASS with hardware evidence",
     "facts": ["console_12_pass"]},
    {"id": "B13", "component": "docs_claims", "slices": ["p95"],
     "requires": "candidate head ancestor of origin/main (p95 merged to main)",
     "facts": ["candidate_on_main"]},
    {"id": "B14", "component": "docs_claims", "slices": ["p94"],
     "requires": "p94 docs reconciliation merged on candidate (reports/tasks/p94.md + p94 audit + reconciled docs)",
     "facts": ["p94_docs_ready"]},
    {"id": "B15", "component": "docs_claims", "slices": ["p89", "p90"],
     "requires": "wave-5 parity (original gate=true) AND no-placeholder strict scan rc=0",
     "facts": ["p89_original_gate_true", "strict_live_rc_zero"]},
]


def utcnow() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def crlf_bytes(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


def run_git(repo, args, text=False, timeout=180, check=False):
    cmd = ["git", "-C", str(repo), *args]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       encoding="utf-8" if text else None,
                       errors="replace" if text else None, timeout=timeout)
    if check and p.returncode != 0:
        err = p.stderr if isinstance(p.stderr, str) else (p.stderr or b"").decode("utf-8", "replace")
        raise RuntimeError(f"git {' '.join(args)} failed ({p.returncode}): {err.strip()}")
    return p


def git_show_bytes(repo, ref, path):
    p = run_git(repo, ["show", f"{ref}:{path}"], text=False)
    if p.returncode != 0:
        return None
    return p.stdout


def git_ls_tree(repo, ref):
    p = run_git(repo, ["ls-tree", "-r", "--name-only", ref], text=True)
    if p.returncode != 0:
        return None
    return [ln for ln in p.stdout.splitlines() if ln]


def git_ref_exists(repo, ref):
    return run_git(repo, ["rev-parse", "--verify", "--quiet", ref], text=True).returncode == 0


def git_commit_message(repo, ref):
    p = run_git(repo, ["log", "-1", "--format=%B", ref], text=True)
    return p.stdout if p.returncode == 0 else ""


def parse_fleet_marker(message: str):
    for line in message.splitlines():
        if line.startswith("FLEET "):
            try:
                return json.loads(line[len("FLEET "):])
            except Exception:
                return None
    return None


def git_ls_remote(repo, *patterns, timeout=90):
    p = run_git(repo, ["ls-remote", "origin", *patterns], text=True, timeout=timeout)
    if p.returncode != 0:
        return None
    out = []
    for line in p.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 2:
            out.append((parts[0], parts[1]))
    return out


def validate_report(text: str, min_bytes: int = 900):
    """Same heading/box rules as p95_slice_preflight_agent18.validate_report."""
    data = text.encode("utf-8")
    headings = {}
    for name in ("Summary", "Findings", "Changes", "Verification"):
        headings[name] = bool(re.search(rf"(?im)^##\s+.*\b{re.escape(name)}\b", text))
    headings["Handoff/Next steps"] = bool(re.search(r"(?im)^##\s+.*(Handoff|Next\s+steps)", text))
    unchecked = len([ln for ln in text.splitlines() if re.match(r"^\s*[-*]\s+\[\s\]", ln)])
    res = {
        "present": True, "bytes": len(data), "sha256": sha256_bytes(data),
        "min_bytes": min_bytes, "size_ok": len(data) >= min_bytes,
        "headings": headings, "missing_headings": [h for h, ok in headings.items() if not ok],
        "unchecked_boxes": unchecked,
    }
    res["valid"] = res["size_ok"] and not res["missing_headings"] and unchecked == 0
    return res


def parse_sha256sums(text: str):
    entries = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if m:
            entries.append((m.group(1).lower(), m.group(2).strip()))
    return entries


def check_sha256sums(repo, ref, path):
    """Verify a committed SHA256SUMS against actual blobs in ref tree.

    Blobs are LF-normalized by git; manifests generated on Windows may pin
    CRLF working-tree bytes, so an entry is accepted when either the raw blob
    hash or the CRLF-normalized blob hash equals the listed hash (reported
    separately as ``crlf_normalized``).
    """
    raw = git_show_bytes(repo, ref, path)
    if raw is None:
        return {"present": False, "ok": False, "error": "manifest missing"}
    base_dir = path.rsplit("/", 1)[0] if "/" in path else ""
    entries = parse_sha256sums(raw.decode("utf-8", "replace"))
    exact, norm, missing, mismatch = [], [], [], []
    details = []
    for listed, name in entries:
        rel = f"{base_dir}/{name}" if base_dir and not name.startswith("/") else name
        data = git_show_bytes(repo, ref, rel)
        if data is None:
            missing.append(name)
            continue
        raw_sha = sha256_bytes(data)
        if raw_sha == listed:
            exact.append(name)
            details.append({"name": name, "status": "exact", "sha256": listed})
            continue
        crlf_sha = sha256_bytes(crlf_bytes(data))
        if crlf_sha == listed:
            norm.append(name)
            details.append({"name": name, "status": "crlf_normalized", "sha256": listed,
                            "blob_sha256": raw_sha})
            continue
        mismatch.append({"name": name, "listed": listed, "blob_sha256": raw_sha,
                         "crlf_sha256": crlf_sha})
    res = {
        "present": True, "manifest_sha256": sha256_bytes(raw), "entries_total": len(entries),
        "present_in_tree": len(exact) + len(norm), "exact": len(exact),
        "crlf_normalized": norm, "missing_not_committed": missing,
        "mismatches": mismatch, "ok": len(mismatch) == 0 and len(entries) > 0,
        "details": details,
    }
    return res


class Git:
    def __init__(self, repo: Path):
        self.repo = Path(repo)

    def __getattr__(self, name):
        raise AttributeError(name)

    def show(self, ref, path):
        return git_show_bytes(self.repo, ref, path)

    def tree(self, ref):
        return git_ls_tree(self.repo, ref)

    def run(self, *args, text=True, timeout=180):
        return run_git(self.repo, list(args), text=text, timeout=timeout)


def probe_report(git: Git, ref, spec):
    raw = git.show(ref, spec["path"])
    if raw is None:
        return {"ok": False, "detail": f"{spec['path']} missing on {ref}"}
    rep = validate_report(raw.decode("utf-8", "replace"), spec.get("min_bytes", 900))
    rep["path"] = spec["path"]
    return {"ok": bool(rep["valid"]), "detail": f"bytes={rep['bytes']} sha256={rep['sha256'][:16]} "
            f"valid={rep['valid']} missing={rep['missing_headings']} unchecked={rep['unchecked_boxes']}",
            "report": rep}


def probe_done(git: Git, spec):
    task = spec["task"]
    ref = f"refs/remotes/origin/done/{task}"
    if not git_ref_exists(git.repo, ref):
        return {"ok": False, "detail": f"{ref} absent"}
    sha = git.run("rev-parse", ref).stdout.strip()
    fleet = parse_fleet_marker(git_commit_message(git.repo, ref))
    if not fleet:
        return {"ok": False, "detail": f"{ref} @{sha[:8]} has no parseable FLEET marker", "sha": sha}
    ok = fleet.get("status") == "done" and fleet.get("task") == task
    branch = spec.get("branch")
    if ok and branch and fleet.get("branch") and fleet.get("branch") != branch:
        ok = False
    return {"ok": ok, "detail": f"{ref} @{sha[:8]} agent={fleet.get('agent')} branch={fleet.get('branch')} "
            f"status={fleet.get('status')} report={fleet.get('report')} note={str(fleet.get('note', ''))[:160]}",
            "sha": sha, "fleet": fleet}


def probe_path(git: Git, ref, spec):
    data = git.show(ref, spec["path"])
    if data is None:
        return {"ok": False, "detail": f"{spec['path']} missing"}
    return {"ok": True, "detail": f"{spec['path']} bytes={len(data)} sha256={sha256_bytes(data)[:16]}"}


def probe_any_path(git: Git, ref, spec, tree):
    import fnmatch
    matches = [p for p in tree if fnmatch.fnmatch(p, spec["pattern"])]
    return {"ok": bool(matches), "detail": f"pattern={spec['pattern']} matches={matches[:6]}"}


def probe_file_sha256(git: Git, ref, spec):
    data = git.show(ref, spec["path"])
    if data is None:
        return {"ok": False, "detail": f"{spec['path']} missing"}
    actual = sha256_bytes(data)
    if actual == spec["expected"]:
        return {"ok": True, "detail": f"{spec['path']} sha256={actual} bytes={len(data)} exact",
                "sha256": actual}
    if spec.get("crlf_fallback", True) and sha256_bytes(crlf_bytes(data)) == spec["expected"]:
        return {"ok": True, "detail": f"{spec['path']} sha256={spec['expected']} (crlf_normalized; blob={actual})",
                "sha256": spec["expected"], "crlf_normalized": True}
    return {"ok": False, "detail": f"{spec['path']} sha256={actual} expected={spec['expected']}",
            "sha256": actual}


def probe_content_regex(git: Git, ref, spec):
    data = git.show(ref, spec["path"])
    if data is None:
        return {"ok": False, "detail": f"{spec['path']} missing"}
    text = data.decode("utf-8", "replace")
    flags = re.M if spec.get("multiline") else 0
    m = re.search(spec["regex"], text, flags)
    return {"ok": bool(m), "detail": f"regex={spec['regex']!r} matched={bool(m)}"}


def probe_report_regex(git: Git, ref, spec):
    data = git.show(ref, spec["path"])
    if data is None:
        return {"ok": False, "detail": f"{spec['path']} missing"}
    text = data.decode("utf-8", "replace")
    m = re.search(spec["regex"], text)
    return {"ok": bool(m), "detail": f"regex={spec['regex']!r} matched={bool(m)}"}


def probe_absent_regex(git: Git, ref, spec):
    data = git.show(ref, spec["path"])
    if data is None:
        return {"ok": True, "detail": f"{spec['path']} absent (nothing to cite)"}
    lines = data.decode("utf-8", "replace").splitlines()
    hits = [i + 1 for i, ln in enumerate(lines) if re.search(spec["regex"], ln)]
    return {"ok": not hits, "detail": f"regex={spec['regex']!r} hits at lines={hits}"}


def probe_json_original_goldens(git: Git, ref, spec):
    raw = git.show(ref, spec["path"])
    if raw is None:
        return {"ok": False, "detail": f"{spec['path']} missing"}
    try:
        doc = json.loads(raw.decode("utf-8", "replace"))
    except Exception as exc:
        return {"ok": False, "detail": f"invalid json: {exc}"}
    entries = doc.get("entries", [])
    orig = [e for e in entries if str(e.get("source", "")).lower() == "original"]
    gate_true = [e for e in orig if e.get("gate") is True]
    if "min_gate_true" in spec:
        ok = len(gate_true) >= spec["min_gate_true"]
        return {"ok": ok, "detail": f"original_entries={len(orig)} gate_true={len(gate_true)} "
                f"ids={[e.get('id') for e in orig]} -> {'PASS' if ok else 'ORIGINAL_PARITY_GAP (reference-only, gate=false)'}"}
    ok = len(orig) >= spec.get("min_original", 1)
    return {"ok": ok, "detail": f"original_entries={len(orig)} gate_true={len(gate_true)} entries_total={len(entries)}"}


def probe_shader_manifest(git: Git, ref, spec):
    raw = git.show(ref, spec["path"])
    if raw is None:
        return {"ok": False, "detail": f"{spec['path']} missing"}
    try:
        doc = json.loads(raw.decode("utf-8", "replace"))
    except Exception as exc:
        return {"ok": False, "detail": f"invalid json: {exc}"}
    shaders = doc.get("shaders", [])
    raw_sha = sha256_bytes(raw)
    crlf_sha = sha256_bytes(crlf_bytes(raw))
    sha_ok = spec["expected_sha256"] in (raw_sha, crlf_sha)
    count_ok = len(shaders) == spec["expected_count"]
    names = [s.get("file") for s in shaders]
    return {"ok": sha_ok and count_ok,
            "detail": f"shaders={len(shaders)} names={names} raw_sha={raw_sha[:16]} crlf_sha={crlf_sha[:16]} "
            f"pinned={spec['expected_sha256'][:16]} sha_ok={sha_ok} count_ok={count_ok}"}


def probe_p88_parity(git: Git, ref, spec):
    raw = git.show(ref, spec["path"])
    if raw is None:
        return {"ok": False, "detail": f"{spec['path']} missing"}
    try:
        doc = json.loads(raw.decode("utf-8", "replace"))
    except Exception as exc:
        return {"ok": False, "detail": f"invalid json: {exc}"}
    summary = doc.get("summary") or {}
    total = summary.get("entries_total")
    compared = summary.get("entries_compared")
    pass_entries = summary.get("full_frame_pass_entries")
    if pass_entries is None:
        pass_entries = []
    n_pass = len(pass_entries)
    if "min_full_frame_pass" in spec:
        ok = n_pass >= spec["min_full_frame_pass"]
        return {"ok": ok, "detail": f"entries_total={total} compared={compared} "
                f"full_frame_pass={n_pass} -> {'PASS' if ok else 'ORIGINAL_PARITY_GAP (0 full-frame PASS; standalone host has no live 3D/movie background)'}"}
    ok = (total == spec.get("expected_total") and compared == spec.get("expected_compared")
          and n_pass == spec.get("expected_full_frame_pass", 0))
    return {"ok": ok, "detail": f"entries_total={total} compared={compared} full_frame_pass={n_pass} "
            f"near_match={summary.get('by_mapping', {}).get('aligned', {}).get('ui_near_match')} "
            f"expected_total={spec.get('expected_total')} expected_compared={spec.get('expected_compared')}"}


def probe_audit_json(git: Git, ref, spec):
    raw = git.show(ref, spec["path"])
    if raw is None:
        return {"ok": False, "detail": f"{spec['path']} missing"}
    try:
        doc = json.loads(raw.decode("utf-8", "replace"))
    except Exception as exc:
        return {"ok": False, "detail": f"invalid json: {exc}"}
    passed = doc.get("checks_passed")
    total = doc.get("checks_total")
    ok = doc.get("passed") is True and passed == spec["expected_passed"] and total == spec["expected_passed"]
    return {"ok": ok, "detail": f"passed={doc.get('passed')} checks={passed}/{total} "
            f"expected={spec['expected_passed']}/{spec['expected_passed']}"}


def probe_sha256sums(git: Git, ref, spec):
    res = check_sha256sums(git.repo, ref, spec["path"])
    if not res.get("present"):
        return {"ok": False, "detail": f"{spec['path']} missing"}
    listed_names = [d["name"] for d in res["details"]]
    required_ok = all(req in listed_names for req in spec.get("require_listed", []))
    ok = res["ok"] and required_ok
    detail = (f"entries={res['entries_total']} present_in_tree={res['present_in_tree']} "
              f"exact={res['exact']} crlf_normalized={res['crlf_normalized']} "
              f"not_committed={len(res['missing_not_committed'])} mismatches={len(res['mismatches'])} "
              f"required_listed_ok={required_ok}")
    return {"ok": ok, "detail": detail, "sums": res}


def probe_tag_exists(git: Git, spec):
    tag = spec["tag"]
    res = git_ls_remote(git.repo, f"refs/tags/{tag}")
    if res is None:
        return {"ok": False, "detail": f"ls-remote failed for tag {tag}", "tag": tag, "state": "unknown"}
    ok = len(res) > 0
    return {"ok": ok, "detail": f"tag {tag} present={ok} sha={(res[0][0][:12] if ok else '-')}",
            "tag": tag, "state": "present" if ok else "absent"}


def probe_report_new_sha256(git: Git, ref, spec):
    data = git.show(ref, spec["path"])
    if data is None:
        return {"ok": False, "detail": f"{spec['path']} missing"}
    text = data.decode("utf-8", "replace")
    hexes = set(HEX64_RE.findall(text.lower()))
    old = {
        "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866",
        "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c",
    }
    new = sorted(h for h in hexes if h not in old)
    return {"ok": len(new) > 0, "detail": f"hex64={len(hexes)} new_non_v20={len(new)} sample={new[:3]}"}


def probe_ref_exists(git: Git, spec):
    ok = git_ref_exists(git.repo, spec["ref"])
    sha = git.run("rev-parse", spec["ref"]).stdout.strip() if ok else None
    return {"ok": ok, "detail": f"{spec['ref']} exists={ok} sha={(sha or '-')[:12]}", "sha": sha}


PROBE_HANDLERS = {
    "report": probe_report,
    "done": probe_done,
    "path": probe_path,
    "file_sha256": probe_file_sha256,
    "content_regex": probe_content_regex,
    "report_regex": probe_report_regex,
    "absent_regex": probe_absent_regex,
    "json_original_goldens": probe_json_original_goldens,
    "p88_parity": probe_p88_parity,
    "shader_manifest": probe_shader_manifest,
    "audit_json": probe_audit_json,
    "sha256sums": probe_sha256sums,
    "tag_exists": probe_tag_exists,
    "report_new_sha256": probe_report_new_sha256,
    "ref_exists": probe_ref_exists,
}


def run_probe(git: Git, ref, spec, tree):
    kind = spec["kind"]
    if kind == "any_path":
        return probe_any_path(git, ref, spec, tree)
    fn = PROBE_HANDLERS.get(kind)
    if fn is None:
        return {"ok": False, "detail": f"unknown probe kind {kind}"}
    if kind in ("done", "tag_exists", "ref_exists"):
        return fn(git, spec)
    return fn(git, ref, spec)


def diff_counts(git: Git, a, b):
    p = git.run("diff", "--name-status", a, b)
    if p.returncode != 0:
        return {"ok": False, "error": p.stderr.strip()}
    counts = {"A": 0, "M": 0, "D": 0, "R": 0, "T": 0}
    deleted = []
    added = []
    for ln in p.stdout.splitlines():
        parts = ln.split("\t")
        if not parts or not parts[0]:
            continue
        code = parts[0][0]
        counts[code] = counts.get(code, 0) + 1
        if code == "D":
            deleted.append(parts[1] if len(parts) > 1 else "")
        elif code == "A":
            added.append(parts[1] if len(parts) > 1 else "")
    return {"ok": True, "counts": counts, "deleted_count": counts.get("D", 0),
            "added_count": counts.get("A", 0), "modified_count": counts.get("M", 0),
            "deleted_sample": deleted[:8], "added_sample": added[:8]}


def diff_summary(git: Git, base_sha, ref):
    """Divergence summary relative to base and to the merge-base.

    ``branch_vs_merge_base`` counts what the branch itself changed (real
    deletions show up there).  ``base_vs_branch`` counts paths present in base
    but absent from the branch tree, which is expected for branches cut from an
    older main and does NOT mean a git merge would delete them.
    """
    mb = git.run("merge-base", base_sha, ref)
    merge_base = mb.stdout.strip() if mb.returncode == 0 else ""
    ahead = git.run("rev-list", "--count", f"{base_sha}..{ref}")
    behind = git.run("rev-list", "--count", f"{ref}..{base_sha}")
    branch_vs_mb = diff_counts(git, merge_base, ref) if merge_base else {"ok": False}
    base_vs_branch = diff_counts(git, base_sha, ref)
    return {
        "ok": bool(merge_base) and base_vs_branch.get("ok", False),
        "merge_base": merge_base,
        "divergent_from_base": bool(merge_base) and merge_base != base_sha,
        "ahead_commits": int(ahead.stdout.strip()) if ahead.returncode == 0 and ahead.stdout.strip().isdigit() else None,
        "behind_commits": int(behind.stdout.strip()) if behind.returncode == 0 and behind.stdout.strip().isdigit() else None,
        "branch_vs_merge_base": branch_vs_mb,
        "branch_deletes_files": bool(branch_vs_mb.get("ok") and branch_vs_mb.get("deleted_count", 0) > 0),
        "base_vs_branch": base_vs_branch,
        "base_paths_missing_in_branch": base_vs_branch.get("deleted_count", 0) if base_vs_branch.get("ok") else None,
    }


def evaluate_slice(git: Git, slice_id, base_sha, refresh_slice, pkg_v21):
    spec = {"task": slice_id, "branch": f"{OWNER_HINTS[slice_id]}/{slice_id}"}
    if refresh_slice:
        owners = refresh_slice.get("owner_branches") or []
        if owners:
            ref = owners[0].get("ref") or f"refs/remotes/origin/{OWNER_HINTS[slice_id]}/{slice_id}"
        else:
            ref = f"refs/remotes/origin/{OWNER_HINTS[slice_id]}/{slice_id}"
    else:
        ref = f"refs/remotes/origin/{OWNER_HINTS[slice_id]}/{slice_id}"

    head = None
    if git_ref_exists(git.repo, ref):
        head = git.run("rev-parse", ref).stdout.strip()
    tree = git.tree(head) if head else []
    tree_set = set(tree) if tree else set()

    probes = []
    for pspec in slice_probes()[slice_id]:
        if head is None:
            probes.append({"kind": pspec["kind"], "label": pspec["label"], "gate": pspec["gate"],
                           "ok": False, "detail": f"owner ref {ref} absent"})
            continue
        ps = dict(pspec)
        if ps["kind"] == "done":
            ps["task"] = slice_id
            ps["branch"] = spec["branch"]
        r = run_probe(git, head, ps, tree)
        rec = {"kind": pspec["kind"], "label": pspec["label"], "gate": pspec["gate"],
               "ok": bool(r.get("ok")), "detail": r.get("detail", "")}
        for k in ("report", "sha", "fleet", "sums"):
            if k in r:
                rec[k] = r[k]
        probes.append(rec)

    gate_probes = [p for p in probes if p["gate"]]
    caveat_probes = [p for p in probes if not p["gate"]]
    failed_gate = [p["label"] for p in gate_probes if not p["ok"]]
    failed_caveat = [p["label"] for p in caveat_probes if not p["ok"]]
    upstream_ready = all(p["ok"] for p in gate_probes)

    current_status = refresh_slice.get("status") if refresh_slice else None
    issues = list(refresh_slice.get("issues", [])) if refresh_slice else []
    candidate_resolved = current_status in ("READY_DONE", "READY_CLAIMED")

    merge_info = None
    divergence = None
    if head and base_sha:
        divergence = diff_summary(git, base_sha, head)
        if refresh_slice and isinstance(refresh_slice.get("merge"), dict):
            merge_info = refresh_slice["merge"]
        else:
            p = git.run("merge-tree", "--write-tree", "--messages", base_sha, head)
            conflicts = re.findall(r"CONFLICT \([^)]*\): Merge conflict in (.+)", p.stdout)
            merge_info = {"checked": True, "clean": p.returncode == 0, "rc": p.returncode,
                          "conflicts": conflicts}

    # NOTE: READY_DONE / READY_CLAIMED in the preflight means the slice branch's
    # deliverable is complete and merges cleanly with the candidate base; it
    # does NOT mean the slice is merged into candidate 44401792 yet.
    if candidate_resolved:
        status = "READY_TO_MERGE"
    elif upstream_ready:
        status = "UPSTREAM_EVIDENCE_READY"
    else:
        status = "REMAINING"

    residual = list(failed_gate)
    if not candidate_resolved and issues:
        residual.extend([i for i in issues if i not in residual])

    divergent = bool(divergence and divergence.get("divergent_from_base"))
    conflicts_n = len((merge_info or {}).get("conflicts", []) or [])
    return {
        "id": slice_id, "owner_ref": ref, "head": head,
        "upstream_ready": upstream_ready, "candidate_resolved": candidate_resolved,
        "status": status, "current_status": current_status, "current_issues": issues,
        "merge": merge_info, "merge_conflict_count": conflicts_n,
        "divergence": divergence,
        "divergent_from_base": divergent,
        "branch_deletes_files": bool(divergence and divergence.get("branch_deletes_files")),
        "base_paths_missing_in_branch": (divergence or {}).get("base_paths_missing_in_branch"),
        "probes": probes, "failed_gate_probes": failed_gate, "failed_caveat_probes": failed_caveat,
        "residual_gaps": residual,
        "resolution": SLICE_RESOLUTION[slice_id],
    }


def github_release_state(repo_slug, tag, timeout=20):
    url = f"https://api.github.com/repos/{repo_slug}/releases/tags/{tag}"
    req = urllib.request.Request(url, headers={"User-Agent": "p95-agent18-audit", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8", "replace"))
            return {"checked": True, "http": resp.status, "state": "present", "tag": tag,
                    "name": body.get("name"), "published_at": body.get("published_at"),
                    "assets": len(body.get("assets", []))}
    except urllib.error.HTTPError as exc:
        return {"checked": True, "http": exc.code, "state": "absent" if exc.code == 404 else "unknown", "tag": tag}
    except Exception as exc:
        return {"checked": True, "http": None, "state": "unknown", "tag": tag, "error": str(exc)[:160]}


def is_ancestor(git: Git, a, b):
    p = git.run("merge-base", "--is-ancestor", a, b)
    return p.returncode == 0


def build_result(args):
    repo = Path(args.repo).resolve()
    git = Git(repo)
    base_sha = git.run("rev-parse", "--verify", f"{args.base_ref}^{{commit}}").stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", base_sha or ""):
        raise RuntimeError(f"cannot resolve base ref {args.base_ref}")

    baseline_doc = None
    if args.baseline_preflight:
        bp = Path(args.baseline_preflight)
        if bp.exists():
            baseline_doc = json.loads(bp.read_text(encoding="utf-8"))
    refresh_doc = None
    if args.refresh_preflight:
        rp = Path(args.refresh_preflight)
        if rp.exists():
            refresh_doc = json.loads(rp.read_text(encoding="utf-8"))

    refresh_slices = {s["id"]: s for s in (refresh_doc or {}).get("slices", [])}
    baseline_slices = {s["id"]: s for s in (baseline_doc or {}).get("slices", [])}

    # pkg v2.1 state (tag via ls-remote; optional GitHub release API).
    tag_probe = probe_tag_exists(git, {"tag": PKG_V21_TAG})
    pkg_v21 = {
        "tag": PKG_V21_TAG, "tag_state": tag_probe.get("state"),
        "tag_present": tag_probe.get("ok", False),
        "github_release": None,
    }
    if args.check_github_release:
        pkg_v21["github_release"] = github_release_state(args.github_repo, PKG_V21_TAG)
    gh_present = bool(pkg_v21["github_release"] and pkg_v21["github_release"].get("state") == "present")
    pkg_v21["published"] = bool(pkg_v21["tag_present"] or gh_present)

    slice_results = []
    for sid in SLICE_ORDER:
        rs = refresh_slices.get(sid)
        bs = baseline_slices.get(sid)
        b_status = bs["status"] if bs else EMBEDDED_BASELINE[sid][0]
        b_issues = list(bs.get("issues", [])) if bs else list(EMBEDDED_BASELINE[sid][1])
        rec = evaluate_slice(git, sid, base_sha, rs, pkg_v21)
        rec["title"] = (rs or bs or {}).get("title", "")
        rec["baseline_status"] = b_status
        rec["baseline_issues"] = b_issues
        rec["baseline_blocker"] = b_status not in ("READY_DONE", "READY_CLAIMED")
        if rs:
            rec["head_commit_date"] = rs.get("commit_date")
            rec["head_subject"] = rs.get("subject")
            rec["ahead_of_base"] = rs.get("ahead_of_base")
            rec["already_in_base"] = rs.get("already_in_base")
        slice_results.append(rec)
    by_id = {s["id"]: s for s in slice_results}

    baseline_blockers = [s for s in slice_results if s["baseline_blocker"]]
    mapping_summary = {
        "baseline_total": len(baseline_blockers),
        "baseline_by_status": {},
        "ready_to_merge": [s["id"] for s in baseline_blockers if s["status"] == "READY_TO_MERGE"],
        "upstream_evidence_ready": [s["id"] for s in baseline_blockers if s["status"] == "UPSTREAM_EVIDENCE_READY"],
        "remaining": [s["id"] for s in baseline_blockers if s["status"] == "REMAINING"],
        "all_slices_by_status": {},
    }
    for s in baseline_blockers:
        mapping_summary["baseline_by_status"][s["baseline_status"]] = mapping_summary["baseline_by_status"].get(s["baseline_status"], 0) + 1
    for s in slice_results:
        mapping_summary["all_slices_by_status"][s["status"]] = mapping_summary["all_slices_by_status"].get(s["status"], 0) + 1

    # --- Facts used by the 15 release blockers (all derived from real checks) ---
    def probe_ok(sid, kind, label_substr):
        for p in by_id[sid]["probes"]:
            if p["kind"] == kind and label_substr.lower() in p["label"].lower():
                return bool(p["ok"])
        return False

    strict_live = (((refresh_doc or {}).get("live_summary") or {}).get("strict") or {})
    strict_rc = strict_live.get("rc")
    gate_live = (((refresh_doc or {}).get("live_summary") or {}).get("release_gate") or {})
    gate_rc = gate_live.get("rc")
    signoff = (refresh_doc or {}).get("signoff") or {}
    console_12_pass = bool(signoff.get("console_12_pass", False))

    p30_ref = "origin/agent-4/p30"
    p30_in_main = False
    if git_ref_exists(repo, p30_ref) and git_ref_exists(repo, "origin/main"):
        p30_in_main = is_ancestor(git, p30_ref, "origin/main")
    candidate_on_main = is_ancestor(git, base_sha, "origin/main") if git_ref_exists(repo, "origin/main") else False

    facts = {
        "p92_elf_verified": all(p["ok"] for p in by_id["p92"]["probes"] if p["gate"] and any(
            k in p["label"] for k in ("build-info", "SHA256SUMS", "shader-manifest", "ELF sha256", "ELF bytes"))),
        "p92_audit_pass": all(p["ok"] for p in by_id["p92"]["probes"] if p["gate"] and any(
            k in p["label"] for k in ("audit", "verify", "ctest"))),
        "p93_pkg_published": bool(pkg_v21["published"]),
        "console_12_pass": console_12_pass,
        "p89_tool_present": probe_ok("p89", "path", "p14 parity tool"),
        "p89_original_gate_true": probe_ok("p89", "json_original_goldens", "gate=true"),
        "p90_ready": by_id["p90"]["upstream_ready"],
        "strict_live_rc_zero": strict_rc == 0,
        "p28_report_done": probe_ok("p28", "report", "p28 report") and probe_ok("p28", "done", "done/p28"),
        "p91_entry_wired": all(p["ok"] for p in by_id["p91"]["probes"] if p["gate"]),
        "p30_in_main": p30_in_main,
        "candidate_on_main": candidate_on_main,
        # B14 requires the docs reconciliation to be clean: both the gate probes
        # AND the stale-citation caveats (a47's host_build_tests.json citations).
        "p94_docs_ready": all(p["ok"] for p in by_id["p94"]["probes"]),
        "p88_full_frame_pass": any(
            p["kind"] == "p88_parity" and p["gate"] is False and p["ok"] for p in by_id["p88"]["probes"]),
    }

    closure = (refresh_doc or {}).get("closure") or {}
    closure_rows = {r["id"]: r for r in closure.get("rows", [])}
    rel_rows = []
    for spec in RELEASE_BLOCKERS:
        cr = closure_rows.get(spec["id"], {})
        gate_status = cr.get("status", "UNKNOWN")
        missing_facts = [f for f in spec["facts"] if not facts.get(f, False)]
        upstream_ready = len(missing_facts) == 0
        rel_rows.append({
            "id": spec["id"], "component": spec["component"], "upstream_slices": spec["slices"],
            "requires": spec["requires"], "facts": {f: bool(facts.get(f, False)) for f in spec["facts"]},
            "upstream_evidence_ready": upstream_ready,
            "missing_upstream_facts": missing_facts,
            "gate_closure_status": gate_status,
            "gate_closure_reasons": cr.get("reasons", ""),
            "baseline_blocker": cr.get("baseline_blocker", ""),
        })

    violations = []
    if gate_rc is not None and gate_rc != 0:
        for r in rel_rows:
            if r["gate_closure_status"] == "CLOSED":
                violations.append(f"{r['id']} marked CLOSED while live release_gate rc={gate_rc}")
    closed_from_gate = sum(1 for r in rel_rows if r["gate_closure_status"] == "CLOSED")
    if closure and closure.get("closed") is not None and closure.get("closed") != closed_from_gate:
        violations.append(f"closure.closed={closure.get('closed')} != rows CLOSED={closed_from_gate}")

    if gate_rc == 0 and closed_from_gate == len(RELEASE_BLOCKERS) and pkg_v21["published"]:
        truthful_verdict = "RELEASE_READY"
    else:
        truthful_verdict = "BLOCKED"
    if signoff.get("recommendation") and signoff.get("recommendation") != truthful_verdict:
        # A committed/preflight recommendation of RELEASE_READY without exit 0 is a violation.
        if not (gate_rc == 0 and closed_from_gate == len(RELEASE_BLOCKERS) and pkg_v21["published"]):
            violations.append(f"signoff recommendation={signoff.get('recommendation')} != truthful {truthful_verdict}")

    release_blockers = {
        "total": len(RELEASE_BLOCKERS),
        "closed": closed_from_gate,
        "remaining": len(RELEASE_BLOCKERS) - closed_from_gate,
        "upstream_evidence_ready": sum(1 for r in rel_rows if r["upstream_evidence_ready"]),
        "upstream_evidence_ready_ids": [r["id"] for r in rel_rows if r["upstream_evidence_ready"]],
        "upstream_evidence_missing_ids": [r["id"] for r in rel_rows if not r["upstream_evidence_ready"]],
        "rows": rel_rows,
    }

    closure_audit = {
        "source": "refresh_preflight.closure" if closure else "unavailable",
        "closed": closure.get("closed"),
        "remaining": closure.get("remaining"),
        "fresh_ok": ((refresh_doc or {}).get("freshness") or {}).get("evidence_fresh_ok"),
        "gate_live_rc": gate_rc,
        "gate_live_status": gate_live.get("status"),
        "gate_blockers": gate_live.get("blockers"),
        "truth_live_rc": (((refresh_doc or {}).get("live_summary") or {}).get("truth") or {}).get("rc"),
        "strict_live_rc": strict_rc,
        "strict_live_summary": strict_live.get("summary"),
        "candidate_head": base_sha,
        "candidate_head_in_refresh": (refresh_doc or {}).get("candidate_head"),
        "pkg_v21_published": pkg_v21["published"],
        "truthful_verdict": truthful_verdict,
        "release_ready_claim_valid": bool(gate_rc == 0 and closed_from_gate == len(RELEASE_BLOCKERS)
                                          and pkg_v21["published"]),
        "truthfulness_violations": violations,
        "note": "Upstream evidence readiness is informational only; closure requires fresh candidate evidence + real release_gate exit 0.",
    }

    all_ready = all(s["status"] == "READY_TO_MERGE" for s in baseline_blockers)
    map_clean = bool(all_ready and not violations and gate_rc == 0 and closed_from_gate == len(RELEASE_BLOCKERS))
    tool_exit = 0 if map_clean else 2

    result = {
        "schema": SCHEMA, "tool": TOOL_ID, "generated_utc": utcnow(),
        "repo": str(repo), "base_ref": args.base_ref, "base_sha": base_sha,
        "baseline_preflight": {
            "path": args.baseline_preflight,
            "generated_utc": (baseline_doc or {}).get("generated_utc"),
            "candidate_head": (baseline_doc or {}).get("candidate_head"),
            "slice_summary": (baseline_doc or {}).get("slice_summary"),
        },
        "refresh_preflight": {
            "path": args.refresh_preflight,
            "generated_utc": (refresh_doc or {}).get("generated_utc"),
            "candidate_head": (refresh_doc or {}).get("candidate_head"),
            "slice_summary": (refresh_doc or {}).get("slice_summary"),
        },
        "slice_map": slice_results,
        "mapping_summary": mapping_summary,
        "pkg_v21": pkg_v21,
        "facts": facts,
        "release_blockers": release_blockers,
        "closure_audit": closure_audit,
        "signoff": signoff,
        "map_clean": map_clean,
        "tool_exit_code": tool_exit,
    }
    return result


def render_markdown(result):
    L = []
    L.append("# p95 slice-blocker -> upstream-evidence map + closure re-audit (agent-18)")
    L.append("")
    L.append(f"- Generated: {result['generated_utc']}")
    L.append(f"- Tool: `{result['tool']}` (schema `{result['schema']}`)")
    L.append(f"- Base: `{result['base_ref']}` @ `{result['base_sha'][:12]}`")
    L.append(f"- Baseline preflight: `{result['baseline_preflight']['path']}` "
             f"({result['baseline_preflight']['generated_utc']})")
    L.append(f"- Refresh preflight: `{result['refresh_preflight']['path']}` "
             f"({result['refresh_preflight']['generated_utc']})")
    ms = result["mapping_summary"]
    L.append(f"- Map clean: **{result['map_clean']}** (tool exit {result['tool_exit_code']})")
    L.append("")
    L.append("## Baseline slice blockers (candidate 44401792) -> upstream evidence")
    L.append("")
    L.append(f"Baseline blockers: **{ms['baseline_total']}** "
             f"(CONFLICT/INCOMPLETE/MISSING split {ms['baseline_by_status']}). "
             f"READY_TO_MERGE: {len(ms['ready_to_merge'])} {ms['ready_to_merge']}; "
             f"UPSTREAM_EVIDENCE_READY (still needs merge/conflict resolution): "
             f"{len(ms['upstream_evidence_ready'])} {ms['upstream_evidence_ready']}; "
             f"REMAINING: {len(ms['remaining'])} {ms['remaining']}.")
    L.append("")
    L.append("Status legend: `READY_TO_MERGE` = preflight READY_DONE/READY_CLAIMED (deliverable complete, merges clean; NOT yet in candidate); "
             "`UPSTREAM_EVIDENCE_READY` = all upstream evidence probes pass but preflight status is CONFLICT/INCOMPLETE/MISSING; "
             "`REMAINING` = upstream evidence gaps.")
    L.append("")
    L.append("| slice | baseline | current | head | upstream ready | ready to merge | map status | residual gaps |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for s in result["slice_map"]:
        L.append(f"| {s['id']} | {s['baseline_status']} | {s['current_status']} | "
                 f"`{(s['head'] or '-')[:8]}` | {s['upstream_ready']} | {s['candidate_resolved']} | "
                 f"**{s['status']}** | {'; '.join(s['residual_gaps'])[:240] or '-'} |")
    L.append("")
    for s in result["slice_map"]:
        if not s["baseline_blocker"] and s["status"] == "READY_TO_MERGE":
            continue
        L.append(f"### {s['id']} — {s['status']}")
        L.append("")
        L.append(f"- Baseline ({s['baseline_status']}): {'; '.join(s['baseline_issues']) or '-'}")
        L.append(f"- Owner ref: `{s['owner_ref']}` head `{(s['head'] or '-')[:12]}`")
        m = s.get("merge") or {}
        if m:
            L.append(f"- Merge vs base: clean={m.get('clean')} conflicts={len(m.get('conflicts', []))}"
                     + (f" `{', '.join(m.get('conflicts', []))}`" if m.get("conflicts") else ""))
        dv = s.get("divergence") or {}
        if dv.get("ok"):
            bm = dv.get("branch_vs_merge_base") or {}
            L.append(f"- Divergence: merge-base `{(dv.get('merge_base') or '')[:8]}` "
                     f"divergent={dv.get('divergent_from_base')} ahead={dv.get('ahead_commits')} "
                     f"behind={dv.get('behind_commits')}; branch changes vs merge-base "
                     f"A={bm.get('added_count')} M={bm.get('modified_count')} D={bm.get('deleted_count')}; "
                     f"base paths missing in branch tree={dv.get('base_paths_missing_in_branch')}"
                     + ("; branch itself deletes files" if s.get("branch_deletes_files") else ""))
        gp = [p for p in s["probes"] if p["gate"]]
        cp = [p for p in s["probes"] if not p["gate"]]
        L.append(f"- Evidence probes: gate {sum(1 for p in gp if p['ok'])}/{len(gp)} pass, "
                 f"caveat {sum(1 for p in cp if p['ok'])}/{len(cp)} pass")
        failed = [p for p in s["probes"] if not p["ok"]]
        if failed:
            L.append("- Failing evidence probes:")
            for p in failed:
                tag = "GATE" if p["gate"] else "CAVEAT"
                L.append(f"  - [{tag}] {p['label']}: {p['detail']}")
        L.append(f"- Resolution: {s['resolution']}")
        L.append("")
    L.append("## p93 final PKG v2.1")
    L.append("")
    pv = result["pkg_v21"]
    L.append(f"- Tag `{pv['tag']}`: state **{pv['tag_state']}**")
    if pv.get("github_release"):
        gr = pv["github_release"]
        L.append(f"- GitHub release lookup: http={gr.get('http')} state={gr.get('state')}")
    L.append(f"- Final PKG v2.1 published: **{pv['published']}**")
    L.append("")
    L.append("## p85 15-blocker closure re-audit (refreshed preflight)")
    L.append("")
    ca = result["closure_audit"]
    L.append(f"- Gate closure: **{ca['closed']}/{ca['closed'] + (ca['remaining'] or 0) if ca['closed'] is not None else '?'} closed**; "
             f"fresh evidence ok={ca['fresh_ok']}; live release_gate rc={ca['gate_live_rc']} "
             f"status={ca['gate_live_status']} blockers={ca['gate_blockers']}; strict rc={ca['strict_live_rc']}")
    L.append(f"- Truthful verdict: **{ca['truthful_verdict']}**; release_ready_claim_valid={ca['release_ready_claim_valid']}; "
             f"truthfulness violations={ca['truthfulness_violations']}")
    L.append(f"- Upstream evidence readiness (informational, NOT closure): "
             f"{result['release_blockers']['upstream_evidence_ready']}/{result['release_blockers']['total']} "
             f"ready ids={result['release_blockers']['upstream_evidence_ready_ids']}")
    L.append("")
    L.append("| id | component | upstream slices | upstream evidence ready | missing facts | gate closure |")
    L.append("| --- | --- | --- | --- | --- | --- |")
    for r in result["release_blockers"]["rows"]:
        L.append(f"| {r['id']} | {r['component']} | {', '.join(r['upstream_slices']) or '-'} | "
                 f"{r['upstream_evidence_ready']} | {', '.join(r['missing_upstream_facts']) or '-'} | "
                 f"**{r['gate_closure_status']}** |")
    L.append("")
    L.append("## Facts")
    L.append("")
    for k, v in result["facts"].items():
        L.append(f"- `{k}` = {v}")
    L.append("")
    return "\n".join(L)


def selftest():
    checks = []

    def chk(name, cond):
        checks.append((name, bool(cond)))

    rep = validate_report("# t\n## Summary\n" + "x " * 600 + "\n## Findings\nf\n## Changes\nc\n"
                          "## Verification\nv\n## Handoff / Next steps\nh\n")
    chk("report_valid", rep["valid"])
    chk("report_unchecked_detected", not validate_report(rep and "# t\n## Summary\n" + "x " * 600 +
        "\n## Findings\nf\n## Changes\nc\n## Verification\nv\n## Handoff / Next steps\n- [ ] todo\n")["valid"])
    sums = parse_sha256sums("a" * 64 + " *file.bin\n" + "b" * 64 + "  other.txt\n")
    chk("sha256sums_parse", len(sums) == 2 and sums[0][1] == "file.bin" and sums[1][1] == "other.txt")
    chk("crlf_roundtrip", crlf_bytes(b"a\nb\n") == b"a\r\nb\r\n")
    chk("embedded_baseline_12_blockers",
        sum(1 for k, (st, _) in EMBEDDED_BASELINE.items() if st not in ("READY_DONE", "READY_CLAIMED")) == 12)
    chk("release_blockers_15", len(RELEASE_BLOCKERS) == 15 and
        [r["id"] for r in RELEASE_BLOCKERS] == [f"B{i:02d}" for i in range(1, 16)])
    chk("all_fact_keys_defined", all(all(f in ("p92_elf_verified", "p92_audit_pass", "p93_pkg_published",
        "console_12_pass", "p89_tool_present", "p89_original_gate_true", "p90_ready", "strict_live_rc_zero",
        "p28_report_done", "p91_entry_wired", "p30_in_main", "candidate_on_main", "p94_docs_ready")
        for f in r["facts"]) for r in RELEASE_BLOCKERS))
    # Truth table: only exit 0 + 15 closed + published PKG => RELEASE_READY
    def verdict(gate_rc, closed, published):
        return "RELEASE_READY" if (gate_rc == 0 and closed == 15 and published) else "BLOCKED"
    chk("verdict_exit2_blocked", verdict(2, 0, False) == "BLOCKED")
    chk("verdict_exit0_not_published_blocked", verdict(0, 15, False) == "BLOCKED")
    chk("verdict_exit0_incomplete_blocked", verdict(0, 14, True) == "BLOCKED")
    chk("verdict_exit0_all_ready", verdict(0, 15, True) == "RELEASE_READY")
    chk("slice_probes_cover_12", all(s in SLICE_PROBES and SLICE_PROBES[s] for s in EMBEDDED_BASELINE))
    passed = sum(1 for _, ok in checks if ok)
    for n, ok in checks:
        print(("PASS " if ok else "FAIL ") + n)
    print(f"SELFTEST {passed}/{len(checks)} PASS")
    return 0 if passed == len(checks) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="p95 agent-18 slice-blocker upstream-evidence map + closure re-audit")
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[3]))
    ap.add_argument("--base-ref", default=DEFAULT_BASE_REF)
    ap.add_argument("--baseline-preflight", default=None)
    ap.add_argument("--refresh-preflight", default=None)
    ap.add_argument("--check-github-release", action="store_true")
    ap.add_argument("--github-repo", default=DEFAULT_GITHUB_REPO)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    try:
        if args.baseline_preflight is None:
            cand = Path(args.repo) / DEFAULT_BASELINE
            args.baseline_preflight = str(cand) if cand.exists() else ""
        if args.refresh_preflight is None:
            cand = Path(args.repo) / DEFAULT_REFRESH
            args.refresh_preflight = str(cand) if cand.exists() else ""
        result = build_result(args)
    except Exception as exc:
        print(f"MAP ERROR: {exc}", file=sys.stderr)
        return 1
    md = render_markdown(result)
    if args.json_out:
        p = Path(args.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(result, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    if args.md_out:
        p = Path(args.md_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(md + "\n", encoding="utf-8")
    if not args.quiet:
        print(md)
    return result["tool_exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
