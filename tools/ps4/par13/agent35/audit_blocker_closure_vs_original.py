#!/usr/bin/env python3
"""P13-D audit: are prior blocker closures backed by real original-vs-port
comparison evidence (not packaging/gate-only)?

Auditor: agent-35 helper, par13 row P13-D.

Inputs
------
* ``--evidence-dir``: directory holding the fresh rerun evidence committed on
  the helper branch (reports/evidence/par13/agent35/) plus the
  ``candidate_facts_snapshot.json`` produced by ``--candidate-root``.
* ``--candidate-root`` (optional): candidate git worktree (default verified pin
  origin/agent-2/p95 @ 2c594d42).  When given, live facts are extracted from the
  tree and written back to ``candidate_facts_snapshot.json`` so the audit can be
  re-run later without a candidate checkout.
* ``--original-exe`` (optional): original shipping exe for a live identity hash
  (C:\\dgps4-cache\\original\\...-Win64-Shipping.exe).

Outputs
-------
* ``blocker_closure_vs_original_matrix.json``: structured closure matrix,
  checks, evidence inventory, mismatches and fixes.
* optional Markdown tables with ``--md-out``.

The tool never claims hardware/console PASS and never mutates the candidate
tree.  Exit code 0 when the audit completes (verdict is recorded in JSON);
exit 2 with ``--fail-on-blocked`` when the truthful verdict is BLOCKED.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

SCHEMA = "dgps4.par13.agent35.blocker-closure-vs-original/1"
SNAPSHOT_SCHEMA = "dgps4.par13.agent35.candidate-facts/1"
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
ORIGINAL_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ORIGINAL_EXE_BYTES = 151393064
CANONICAL_UNIFORM720_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
STALE_MANIFEST_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"

# Prior p85 blockers, verbatim from analysis/release_gate/p94_p85_blocker_audit.json.
P85_BLOCKERS = [
    ("P85-B01", "release_artifacts",
     "published PKG v2 embeds p21 GNM-ON ELF 796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c (4,212,768 B) with zero p29 device-marker emitters and no p28 runtime: v2.1 repack required"),
    ("P85-B02", "release_artifacts",
     "0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run)"),
    ("P85-B03", "parity_original",
     "0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass"),
    ("P85-B04", "parity_original",
     "p14 parity tool not merged into candidate tree; original game cache not present on this host"),
    ("P85-B05", "no_placeholder",
     "44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules triggered)"),
    ("P85-B06", "p28_runtime",
     "origin/agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md"),
    ("P85-B07", "p28_runtime",
     "ps4_entry.cpp on owner branch does not wire RuntimeEngine / real-flow host driver; entry audit remains 2/10 source (boot/gameplay/ui/story_event real-flow symbols missing)"),
    ("P85-B08", "p28_runtime",
     "p28 recovered runtime modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) are on owner branch only and absent from the p85 candidate tree"),
    ("P85-B09", "p28_runtime",
     "no runtime_engine.* or docs/ps4/runtime_entry_v2.md on owner branch; agent-9 host test exists only on agent-9/help-p28 and is not integrated"),
    ("P85-B10", "p30_release",
     "v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF 796913c1)"),
    ("P85-B11", "p30_release",
     "agent-4/p30 @75e5882 unmerged into main 4d32e97"),
    ("P85-B12", "docs_claims",
     "0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence"),
    ("P85-B13", "docs_claims",
     "canonical docs/register reconciliation is branch-local; origin/main 4d32e97 (b4cdd43c + 2 fleet doc commits) retains stale wave-4 claims"),
    ("P85-B14", "docs_claims",
     "66-items dispositions: 37 partially addressed, 7 still open, 9 resolved on branch only, 6 hardware pending"),
    ("P85-B15", "docs_claims",
     "wave-5 parity vs original and no-placeholder criteria unmet"),
]

# Independent closure classification (agent-35).  agent17_claim is the prior
# helper claim (origin/agent-17/help-p95 blocker_closure_p85_15_agent17.json).
CLOSURE = {
    "P85-B01": dict(
        status="PARTIAL", agent17_claim="CLOSED",
        closure_type="packaging/artifact",
        basis="Canonical single-file v2.1 PKG c1d9a22a (ELF a1b86d9f, eboot 38ff5b9e) is verified in p93 final evidence (agent-17/agent-12/agent-27); p95 owner tip 2c594d42 still carries stale p93 metadata (be81fbd2/50899a05) and the live gate still BLOCKS release_artifacts/p30_release (no published final-runtime PKG re-verified in refresh; 0/12 console).",
        original_backing="PARTIAL_MEDIA_PROVENANCE_ONLY",
        original_evidence="Agent-17 original compare (rerun 21/21 PASS) proves 85/85 original movie inputs (484,012,981 B) match the uniform720 manifest and 3 boot pins are byte-exact; it does not compare the new ELF's runtime behavior or rendered frames against the original game. Tag provenance gap remains (35e15dee not descendant of declared source 5ad3c14a).",
        remaining_gap="Owner tip inconsistent with canonical artifact evidence; publication/console verification absent; tag does not reproduce artifact; no original-vs-port runtime/frame comparison of the repacked ELF.",
        severity="HIGH",
        fix="Merge p93 final d8d0a25f into the owner candidate (or rebuild on it), re-run release_gate on that exact tree, attach canonical PKG to the release, move tag to a descendant of the declared source, and add original-vs-port capture comparison for the new ELF.",
    ),
    "P85-B02": dict(
        status="OPEN", agent17_claim="OPEN",
        closure_type="hardware-evidence",
        basis="No PS4 console exists in the fleet; release_truth_gate rerun rc=3 with 0 PASS / 12 PENDING / 0 FAIL and 0 real console evidence; release_gate 0/12 console gates.",
        original_backing="NONE",
        original_evidence="Console evidence cannot be produced by any original-vs-port host comparison.",
        remaining_gap="0/12 console hardware sign-off gates PASS.",
        severity="BLOCKER",
        fix="Run canonical c1d9a22a on physical PS4 hardware, capture boot/render/audio/saves/pad/console_command/fatal/cleanup/evidence/evaluation evidence and evaluate with device_run.py.",
    ),
    "P85-B03": dict(
        status="PARTIAL", agent17_claim="PARTIAL",
        closure_type="parity-evidence-attempt",
        basis="3 source=original golden traces are now committed (p02.full_flow 178 rec/32 shots, p49.boot_title 32 rec/13 shots, p49.late_flow 106 rec/21 shots; import_original_capture.py check rc=0) but all three are gate=false reference-only transcriptions. The only passing gate entries are 6 synthetic harness vectors. p89 port compare rerun: ORIGINAL_PARITY_GAP, exact 0/6, runtime 0/6, semantic 0/6, 0 port screenshots vs 66 original curated shots, port replays reach only boot/title/gameplay with render_backend=null.",
        original_backing="PARTIAL_ORIGINAL_CAPTURE_CORPUS_NO_PORT_MATCH",
        original_evidence="Original corpus exists and is real (WARP capture transcriptions, 66 curated original shots), and port replays are compared against it; every comparison fails and port emits 0 screenshots and 0 of the 8 non-boot/title/gameplay screens.",
        remaining_gap="No passing original-vs-port trace or screenshot comparison; port parity emitter/screenshot path missing; replay tick cap truncates p02 (300,000 ms vs 3,532,767 ms capture).",
        severity="BLOCKER",
        fix="Implement a dg_runtime parity trace/screenshot emitter with real render/audio backend; raise/remove replay tick cap for p02; reach menu/bar_round/search/result/load/settings/pause/cutscene states; diff state+screenshots vs original goldens until gateable entries pass.",
    ),
    "P85-B04": dict(
        status="CLOSED", agent17_claim="CLOSED",
        closure_type="tooling/enabler",
        basis="tools/parity/run_parity.py and tools/parity/goldens/manifest.json are present on 2c594d42 (9 entries: 3 original loaded-only + 6 synthetic); parity gate runs with coverage_ok=True; original cache is present on this RDP and the original exe hash matches.",
        original_backing="NONE",
        original_evidence="Tooling availability is not comparison evidence; the gate passes only because 6 synthetic fixtures pass while 3 originals are loaded-only.",
        remaining_gap="",
        severity="INFO",
        fix="None for tooling; use the tooling to close B03/B15.",
    ),
    "P85-B05": dict(
        status="CLOSED", agent17_claim="CLOSED",
        closure_type="scan/gate",
        basis="check_wave5_no_placeholders.py --strict rerun rc=0 PASS: 0 blockers, 0 warnings, 0 findings, 0/10 rules triggered, 292 files scanned; matches owner refresh and release_gate no_placeholder PASS.",
        original_backing="NONE",
        original_evidence="Static scan only. The W5-VIDEO-DECODE-STUB-FALLBACK rule matches only 3 literal stub identifiers (ps4-decode-hook-stub, Ps4DecodeHookStub, ps4-decode-hook-unavailable) and therefore misses the real DG_VIDEO_ENABLE_OPENH264=OFF null decode hook in canonical ELF a1b86d9f (see p93 GAP-1).",
        remaining_gap="Scan-green but runtime-incomplete: final ELF ships with movie decode hook unavailable (OPENH264=OFF); no original-vs-port video frame/playback parity.",
        severity="HIGH",
        fix="Extend the scanner to flag DG_VIDEO_ENABLE_OPENH264=OFF for release builds and runtime null decode hook availability; ship an OPENH264=ON ELF only after fresh verification or document/disable video on PS4 explicitly.",
    ),
    "P85-B06": dict(
        status="CLOSED", agent17_claim="CLOSED",
        closure_type="administrative/report+tree",
        basis="reports/tasks/p28.md is present on 2c594d42; p28 runtime audit generated 2027-01-01T01:48:26Z and live gate p28_runtime shows 5/6 checks ok (only console entry token check fails, tracked in B07).",
        original_backing="NONE",
        original_evidence="Completion of a report/WIP task is not original comparison evidence.",
        remaining_gap="",
        severity="INFO",
        fix="None for report presence.",
    ),
    "P85-B07": dict(
        status="PARTIAL", agent17_claim="PARTIAL",
        closure_type="source-wiring/gate",
        basis="Live release_gate rerun rc=2: p28_runtime BLOCKED because ps4_entry.cpp is missing console-commands-check / simulate-fatal tokens; owner p28_runtime_audit.json status=BLOCKED, agent16 entry audit absent.",
        original_backing="NONE",
        original_evidence="No original-vs-port runtime entry compare exists; this blocker is an entry-wiring token check.",
        remaining_gap="Entry console command support still blocked in gate.",
        severity="MEDIUM",
        fix="Wire real console-commands-check/simulate-fatal paths in src/ps4_app/ps4_entry.cpp and re-run p28 audit + release_gate.",
    ),
    "P85-B08": dict(
        status="CLOSED", agent17_claim="CLOSED",
        closure_type="tree-presence",
        basis="p28 recovered runtime module sources (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) are present in candidate tree 2c594d42; no longer branch-only.",
        original_backing="NONE",
        original_evidence="Tree presence only; no comparison of module behavior against original exe was performed for this closure.",
        remaining_gap="",
        severity="INFO",
        fix="None for presence; behavioral parity is covered by parity tracks (currently ORIGINAL_PARITY_GAP).",
    ),
    "P85-B09": dict(
        status="CLOSED", agent17_claim="CLOSED",
        closure_type="tree-presence+host-tests",
        basis="src/ps4_app/runtime_engine.h/.cpp and docs/ps4/runtime_entry_v2.md are present; fresh clean host build rc=0 (658 steps) and CTest 198/198 PASS on 2c594d42 (independent rerun).",
        original_backing="NONE",
        original_evidence="Host build/self-tests prove compilation/wiring, not behavior parity with the original game.",
        remaining_gap="",
        severity="INFO",
        fix="None for integration; parity remains separately blocked.",
    ),
    "P85-B10": dict(
        status="PARTIAL", agent17_claim="PARTIAL",
        closure_type="packaging/artifact",
        basis="Canonical v2.1 PKG c1d9a22a exists (p93 final d8d0a25f; p30 release verifier 160/160 in committed evidence; live download 64/64 in agent-59 evidence cited by p93 report) but the live gate on 2c594d42 still BLOCKS release_artifacts and p30_release; owner tip carries stale p93 metadata; p95 refresh did not re-verify a published final-runtime PKG; repo default manifest on both p95 and p93 tips is stale 1df0c144; ELF a1b86d9f is OPENH264=OFF; p16 delta 7fbce423 absent; tag provenance gap.",
        original_backing="PARTIAL_MEDIA_PROVENANCE_ONLY",
        original_evidence="Original movie inputs 85/85 and boot pins match (agent-17 rerun 21/21); no original-vs-port runtime, gameplay, video-decode or frame comparison of the packaged ELF.",
        remaining_gap="0/12 console; canonical artifact not on p95 owner tip; stale tracked manifest; OPENH264=OFF; missing p16 delta; tag not descending from declared source; refresh did not verify PKG.",
        severity="BLOCKER",
        fix="Build/package from the exact evidenced tip with the uniform720 manifest 370f53cf committed as default, OPENH264=ON (or explicit video-disabled scope), p16 delta merged, correct tag provenance, published PKG re-verification and console testing.",
    ),
    "P85-B11": dict(
        status="PARTIAL", agent17_claim="PARTIAL",
        closure_type="tooling/packaging",
        basis="p30 tooling/verifier is present and works on candidate/p93 branch (reference verify 37/37 in refresh; single-file release verifier 160/160 cited on p93 final); still not merged to main and p95 refresh reports p30_release BLOCKED.",
        original_backing="NONE",
        original_evidence="Packaging tooling only.",
        remaining_gap="Unmerged into main; final artifact not re-verified in refresh.",
        severity="MEDIUM",
        fix="Merge the p30 single-file verifier/metadata to the canonical integration branch/main and re-run on the exact shipped artifact.",
    ),
    "P85-B12": dict(
        status="OPEN", agent17_claim="OPEN",
        closure_type="hardware-evidence",
        basis="Same as B02: truth gate rerun rc=3, 0 PASS / 12 PENDING / 0 FAIL; release_gate docs_claims blocker HARDWARE_PENDING and 0/12 console gates.",
        original_backing="NONE",
        original_evidence="No console hardware evidence exists in the fleet.",
        remaining_gap="0/12 console gates PASS.",
        severity="BLOCKER",
        fix="Same as B02: real PS4 hardware run and device_run.py evaluation.",
    ),
    "P85-B13": dict(
        status="PARTIAL", agent17_claim="PARTIAL",
        closure_type="docs-reconciliation",
        basis="Live gate docs_claims BLOCKED with 6 blockers (0/12 console; WAVE5_NOT_ON_TREE on audited 4bf6eac; OPEN_GAPS_ON_MAIN 66 items/11 partial; HARDWARE_PENDING; parity criterion unmet; doc_audit wave5_deliverables_merged_on_tree=false); verify_p29 rerun rc=1 FAIL (3 stale doc lines at release_signoff.md:57/78, runtime_constraints.md:10, STALE-16 pending).",
        original_backing="NONE",
        original_evidence="Documentation reconciliation only.",
        remaining_gap="Wave-5 docs/register not merged to main; p29 stale doc text.",
        severity="MEDIUM",
        fix="Land wave-5 docs/register on main, fix stale p29 text, re-run verify_p29 and release_gate docs_claims.",
    ),
    "P85-B14": dict(
        status="PARTIAL", agent17_claim="PARTIAL",
        closure_type="docs-reconciliation",
        basis="analysis/release_gaps.json still registers 66 placeholder/unknown items and 11 partial subsystems (live gate OPEN_GAPS_ON_MAIN); no reduction to hardware-PENDING-only remainder.",
        original_backing="NONE",
        original_evidence="Register reconciliation only.",
        remaining_gap="66 open/partial gap register items remain.",
        severity="MEDIUM",
        fix="Close or reclassify the 66 register items with real evidence; keep only hardware-PENDING items after console runs.",
    ),
    "P85-B15": dict(
        status="PARTIAL", agent17_claim="PARTIAL",
        closure_type="parity-evidence-attempt",
        basis="No-placeholder half is scan-PASS (0 findings/292 files) but misses OPENH264=OFF; parity half is BLOCKED: release_gate parity_original BLOCKED, p89 rerun ORIGINAL_PARITY_GAP (0/6 exact, 0/6 runtime, 0/6 semantic, 0 port screenshots vs 66 original; 8 screens absent; render_backend=null; audio_missing_assets=2).",
        original_backing="FAILED_ORIGINAL_PARITY_DEMONSTRATED",
        original_evidence="This is the one component where real original-vs-port comparison is attempted every gate run, and it fails.",
        remaining_gap="Original-vs-port parity not demonstrated; only 6 synthetic gate vectors pass.",
        severity="BLOCKER",
        fix="Close the p89 parity gaps (B03) and make no-placeholder scan cover the OPENH264=OFF runtime gap; re-run release_gate until parity_original and no_placeholder are truthfully PASS.",
    ),
}

P93_RESIDUAL_GAPS = [
    dict(
        id="GAP-1", status="OPEN",
        title="Final ELF a1b86d9f built with DG_VIDEO_ENABLE_OPENH264=OFF (null decode hook)",
        evidence="p93 report Residual gap #1 and closure ledger GAP-1 (agent-27): openh264_off_marker present, WelsCreateDecoder tokens=0, null decode hook error present; source src/video/CMakeLists.txt option default OFF, src/video/ps4_decode_hook.cpp renders off/unavailable, src/runtime/video_service.cpp reports 'PS4 decode hook factory returned null'. ON variant 8A3B199B (9,092,056 B) not embedded.",
        original_comparison="NONE: no decoded video frame/playback comparison vs original; 85/85 movie provenance only checks input hashes/transcode invariants.",
        fix="Ship OPENH264=ON ELF (or explicitly scope video out) after fresh artifact verification; add decoded-frame parity checks vs original movies.",
    ),
    dict(
        id="GAP-2", status="OPEN",
        title="p16 post-closure delta 7fbce423 absent from canonical source 5ad3c14a",
        evidence="closure ledger GAP-2: search_native_rules.{h,cpp} absent from canonical source; search_collection blob differs from agent-28/help-p16 b713d4ef (p16 delta commit 7fbce423 exists in repo, merges U10 overflow fix per exe 0x144e08170 and U11/U18/U19 search rules).",
        original_comparison="NONE: original-exe-derived search rule fixes exist on the p16 branch but are not in the shipped ELF's source tree.",
        fix="Rebuild from a source tree containing 7fbce423 / b713d4ef and re-run p16 original parity checks (agent-6 1284-check evidence).",
    ),
    dict(
        id="CR-4 / console gates", status="OPEN",
        title="Physical PS4 console boot/crash verification pending; 0/12 gates",
        evidence="p93 closure ledger CR-4 OPEN with console_evidence=[]; release_truth_gate rerun rc=3 12/12 PENDING; release_gate 0/12 PASS.",
        original_comparison="NONE (hardware evidence).",
        fix="Run canonical or successor PKG on physical PS4 and record 12 gate evidence artifacts.",
    ),
    dict(
        id="GAP-4", status="OPEN",
        title="Repo default movie manifest stale (1df0c144) on p95 and p93 tips",
        evidence="analysis/video/prepared_movies_manifest.json on origin/agent-2/p95 and origin/agent-51/p93 is 165,744 B sha 1df0c144 (action policy); shipped canonical manifest 370f53cf (292,017 B, uniform720) exists only in package payload and on helper branch origin/agent-12/help-p93 (extracted and hashed for the original-compare rerun).",
        original_comparison="PARTIAL: the canonical uniform720 manifest matches 85/85 original inputs (rerun 21/21), but a rebuild from either tip would embed the stale action-policy manifest.",
        fix="Commit 370f53cf uniform720 manifest as the tracked default on the release branch/tag and add a build-time pin check.",
    ),
    dict(
        id="PROV-1", status="OPEN",
        title="Artifact/tag provenance gap and stale p93 metadata on p95 owner tip",
        evidence="Declared ELF source 5ad3c14a; tag ps4-fake-pkg-v2.1 = 35e15dee is not a descendant (merge-base a8fc9f2a; 1,512 paths differ; tag tree lacks tools/ps4/release_gate) per agent-12/agent-17/closure ledger. On origin/agent-2/p95 @ 2c594d42, reports/evidence/p93/{verify_p30_release_v21_artifact.json,final_elf_build_info.json,release_metadata/*} still pin withdrawn split artifact 50899a05 / bad ELF be81fbd2, not canonical c1d9a22a/a1b86d9f; canonical evidence is on origin/agent-51/p93 @ d8d0a25f.",
        original_comparison="NONE (provenance).",
        fix="Re-cut or move the release tag to a descendant of the declared source, merge p93 final evidence into the owner candidate, and re-publish canonical artifact metadata/PKG.",
    ),
    dict(
        id="HOST-ONLY", status="NOTE",
        title="p93 host runtime closure (50/50) and boot slice are host asset-load checks, not original-vs-port comparison",
        evidence="agent-13 closure_a44.json: 50/50 checks PASS on extracted package uroot (18 UI screens, 126 story scripts, 85 movies, boot reaches title ticks=2482); negative control minus 3 boot pins fails 14/20 with AssetMissing Boot.umap. p95 owner boot-slice positive/negative similarly host-level. These verify crash-fix asset/pin structure in extracted package (cited evidence; not independently re-extracted by P13-D).",
        original_comparison="NONE: rendered frames are self-rendered hashes (fnv1a64) with no comparison against original game captures.",
        fix="Keep as crash-closure evidence only; do not count as parity. Pair with original capture comparison and console test.",
    ),
]

# Component -> whether its PASS/status is backed by original-vs-port comparison.
COMPONENT_ORIGINAL_BACKING = {
    "evidence_integrity": "NONE (hash integrity only)",
    "host_build_tests": "NONE (build/pytest/validate_repo engineering gate)",
    "release_artifacts": "NONE (artifact/console gate; media provenance is not runtime parity)",
    "parity_original": "ATTEMPTED_AND_BLOCKED (real original comparison fails with ORIGINAL_PARITY_GAP)",
    "no_placeholder": "NONE (static scan; misses OPENH264=OFF null decode hook)",
    "device_evaluator_machinery": "NONE (evaluator selftests/machinery)",
    "signoff_truth": "NONE (truthfulness/pending-state check)",
    "release_pipeline": "NONE (host packaging preflight)",
    "p28_runtime": "NONE (console entry token/source audit)",
    "p29_device_markers": "NONE (doc/marker hygiene)",
    "p30_release": "NONE (release artifact/console gate)",
    "p31_hardware_attempt": "NONE (added-test timeout; console PENDING)",
    "p34_performance": "NONE (p34 evidence source-hash mismatch; console metrics PENDING)",
    "docs_claims": "NONE (docs reconciliation + parity-criterion blocker)",
}

MISMATCHES = [
    dict(
        id="M1", severity="HIGH",
        title="p95 refresh ran parity gate with the test binary dg_runtime_app_tests.exe instead of dg_runtime.exe",
        evidence="refresh_run_agent4.json parity_gate step argv --host-binary ...\\p95_build_a2\\bin\\dg_runtime_app_tests.exe rc=1; parity_gate_agent4.json host_smoke={'error':'dg_runtime did not write the requested trace file','ticks':24}. Negative-control rerun with build-host\\bin\\dg_runtime_app_tests.exe reproduces exact error/rc=1. With freshly built dg_runtime.exe (sha256 42d75e571851d35ee5203bd1ee1348d4ecfb721d98ebe19c34dbf7041dfbf42a) the gate exits 0 PASS twice: host-smoke PASS ticks=24 records=41 sha256=dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d deterministic=True.",
        fix="Refresh command must pass the dg_runtime executable (not the test executable); release_gate parity_original remains BLOCKED by the second blocker (ORIGINAL_PARITY_GAP).",
    ),
    dict(
        id="M2", severity="HIGH",
        title="Top-level analysis/release_gate/final_verdict.json on p95 tip is stale p85 verdict; p95 report claims it was refreshed and promises an absent gate-results section",
        evidence="final_verdict.json sha256 8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304, schema dgps4.p85.release-gate-verdict.v1, generated 2026-12-30T15:41:38Z, tree head df88f5dd/branch agent-2/p85, 15 blockers; refreshed components.json generated 2027-01-01T01:17:33Z on tree 4bf6eace/agent-2/p95 has 13 components and 19 blockers; live gate rerun on 2c594d42 gives BLOCKED 19 blockers (14 components: 5 PASS/4 FAIL/5 BLOCKED). reports/tasks/p95.md has headings Summary/Findings/Changes/Verification/Handoff/Next steps only and no gate-results section.",
        fix="Replace final_verdict.json with the live rerun output for the actual tip (my rerun evidence sha256 recorded in evidence/rerun_release_gate.json), append exact commands/exit codes/19-blocker table to p95.md, update release_signoff links.",
    ),
    dict(
        id="M3", severity="HIGH",
        title="p95 owner tip carries stale p93 artifact evidence (withdrawn ELF be81fbd2 / split 50899a05) while canonical evidence lives only on p93 final",
        evidence="origin/agent-2/p95 @ 2c594d42: reports/evidence/p93/verify_p30_release_v21_artifact.json sha256 727998171806058635907e0085917931d0a7a7d551c8050ab786e44fa77b403b (contains be81fbd2 x5, 50899a05 x22, no c1d9a22a/a1b86d9f); final_elf_build_info.json pins ELF be81fbd2 (8,424,520 B); release_metadata/build-info.txt & release-manifest.json & SHA256SUMS.txt pin 50899a05/be81fbd2. origin/agent-51/p93 @ d8d0a25f: verify_p30_release_v21_artifact.json sha256 624cb67f8d2c..., counts 160/160 PASS, canonical c1d9a22a/a1b86d9f; release_metadata/build-info.txt sha256 2f973fc0...; reports/tasks/p93.md present.",
        fix="Merge p93 final d8d0a25f (or re-commit canonical metadata) on the owner candidate before claiming a final candidate; re-run release_gate and artifact verification on that merged tree.",
    ),
    dict(
        id="M4", severity="HIGH",
        title="Strict no-placeholder PASS misses the real OPENH264=OFF null decode hook in the canonical ELF",
        evidence="check_wave5_no_placeholders.py --strict rc=0 PASS (0 findings, 292 files) and W5-VIDEO-DECODE-STUB-FALLBACK patterns are only ps4-decode-hook-stub / Ps4DecodeHookStub / ps4-decode-hook-unavailable; source src/video/CMakeLists.txt defines option DG_VIDEO_ENABLE_OPENH264 default OFF; src/video/ps4_decode_hook.cpp returns 'DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not compiled in'; src/runtime/video_service.cpp error 'video preload failed: PS4 decode hook factory returned null'; p93 GAP-1 documents ELF a1b86d9f has WelsCreateDecoder tokens=0 and null hook error; p93 report states movie playback is not functional in the package (ON variant 8A3B199B not adopted).",
        fix="Extend no-placeholder/readiness gate to check release CMake options and linked decode hook availability; either adopt a verified OPENH264=ON ELF or explicitly scope out PS4 video playback and record it as an open gap rather than scan-green.",
    ),
    dict(
        id="M5", severity="HIGH",
        title="Two original-logic WARNs in p95_agent1 crossreview are real original-vs-port wiring gaps not tracked as gate blockers",
        evidence="Rerun of tools/gameplay/p95_agent1_original_crossreview.py rc=0 verdict PASS 14 PASS/2 WARN/0 FAIL. WARN code.level_advance_and_rule_change_cost_wiring: ctx.game_level_index writes in main_game_session.cpp=0 (stays 1; levels 2-5 reroll bases/skill tables/alcohol caps/level-5 modifiers unreachable; PayFamRuleChangeCost never called; counts check_level_advance=0, pay_fam_rule_change_cost=0). WARN code.reroll_cost_rule_multiplier_layer: handle_reroll stacks fam_session_spend_cost (MultiplyCostCoin) after native GetRerollCost; ctx.price_scale never written from active_fam_rule_id (stays 1.0), native writer of +0x39c not proven, nonexistent scale composition differs by intermediate floor.",
        fix="Wire recovered level-advance and rule-change-cost APIs into main_game_session/playthrough per p87/scoring recovered call sites; prove native priceScale (+0x39c) composition from original exe or replace the layered multiply with the exact original order; add differential checks against original exe probes.",
    ),
    dict(
        id="M6", severity="BLOCKER",
        title="Original-vs-port parity remains an explicit gap: 0/6 exact, 0/6 runtime, 0/6 semantic, 0 port screenshots vs 66 original shots",
        evidence="p89_port_compare.py rerun rc=0 output verdict ORIGINAL_PARITY_GAP, summary matches committed file: 2 port replays (60 records each), 3 source=original goldens (gate=false loaded-only), exact-profile diffs 0/6, runtime-profile 0/6, semantic 0/6, port screenshots 0 vs original 66 curated shots; port replays only screens boot/title/gameplay; summary render_backend='null', assets_status='none', audio_missing_assets=2; 8 original screens absent (bar_round, cutscene, load, menu, pause, result, search, settings); replay tick cap 1,000,000 truncates p02 (300,000 ms probe vs 3,532,767 ms original capture).",
        fix="Add parity emitter/screenshot capture to dg_runtime using real render/audio backend, remove replay cap for p02, reach all original screens, and iterate diffs against original goldens; gate must treat originals as gateable references once emitter exists.",
    ),
    dict(
        id="M7", severity="MEDIUM",
        title="Media provenance 85/85 is real but is not gameplay/video playback parity; canonical manifest is not on either release tip",
        evidence="compare_original_game.py (agent-17) rerun rc=0 AGENT17_ORIGINAL_COMPARE_PASS checks=21/21 originals=85 bytes=484012981 uniform720 in=85/85 out=85/85 pack_digest=a670e0887376326a; manifest used is origin/agent-12/help-p93 reports/evidence/p93/agent12/prepared_movies_manifest.uniform720.json (292,017 B sha256 370f53cf...). Both origin/agent-2/p95 and origin/agent-51/p93 track analysis/video/prepared_movies_manifest.json = 165,744 B sha256 1df0c144... (action policy). Outputs only checked for transcode invariants (1280x720 High@L4.0, frames/duration, pack digest), not decoded frames/audio vs original.",
        fix="Commit 370f53cf as the tracked default manifest + build pin; add frame/audio decode parity checks (or console playback evidence) against original movies; keep input-provenance as a separate evidence line from parity.",
    ),
    dict(
        id="M8", severity="MEDIUM",
        title="Fresh-build gate reruns differ from p95 refresh on two engineering checks (p28/p29/p34/p31 still failing truthfully)",
        evidence="Independent reruns on 2c594d42: clean Release build rc=0 658 steps, CTest 198/198 PASS; p34 Python suite 46/47 (FAIL test_source_hash_matches_current_source 80db1c7b vs 7179a4b9 in software_backend.cpp); verify_p29 rc=1 FAIL (PASS 5/FAIL 1: 3 stale doc lines release_signoff.md:57/78, runtime_constraints.md:10 + STALE-16 pending); parity gate with correct binary PASS; truth gate rc=3 12/12 PENDING 0 errors; strict placeholders PASS 0/292.",
        fix="Fix stale p34 evidence source hash, stale p29 doc lines, p31 added-tests timeout, and validate_repo --quick failures; never report gate PASS without re-running on the exact tree and correct binaries.",
    ),
]

ORIGINAL_EVIDENCE_INVENTORY = [
    dict(
        name="original_exe_live_hash",
        command="Get-FileHash PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe -Algorithm SHA256",
        result=f"{ORIGINAL_EXE_SHA} {ORIGINAL_EXE_BYTES} B (original cache present on RDP; also re-hashed by p95_agent1 crossreview exe.identity)",
        proves="Original shipping exe identity only (not behavior parity).",
    ),
    dict(
        name="p95_agent1_original_crossreview_rerun",
        command="python tools/gameplay/p95_agent1_original_crossreview.py --root . --exe C:\\dgps4-cache\\original\\...exe --json-out <out>",
        result="rc=0 verdict=PASS 14 PASS / 2 WARN / 0 FAIL / 16 checks; matches committed analysis/release_gate/p95_agent1/original_crossreview.json counts. Real exe reads: identity 9c657b78..., 8/8 real-body sha256 pins, 5/5 entry16 pins, CDO default reroll base VA 0x144de68a8 bytes c743500a000000. Cooked/dossier comparisons read candidate extracted data + candidate dossier/runtime (pinned index 1163b513..., census bd61f6a7..., fresh compile semantics 0 diffs); 8/8 recovered session call sites present.",
        proves="Recovered data/runtime mostly matches pinned extracted-original datasets; two real WARN wiring gaps remain (M5). Not a full gameplay parity pass.",
    ),
    dict(
        name="original_golden_corpus_check",
        command="python tools/parity/import_original_capture.py check",
        result="rc=0 RESULT PASS; 3 originals byte-exact: p02.full_flow 178 rec sha 703e8191... (32 shots), p49.boot_title 32 rec sha 9a75b14c... (13 shots), p49.late_flow 106 rec sha 48f97e1d... (21 shots); total 66 curated original shots; manifest sha accc66b5... with 9 entries (3 original gate=false + 6 synthetic).",
        proves="Reference original capture corpus exists and is reproducible from committed transcriptions; it is loaded-only and not yet compared successfully against the port.",
    ),
    dict(
        name="p89_port_compare_rerun",
        command="python tools/parity_audit/p89_port_compare.py --repo-root . --host-binary <fresh dg_runtime.exe> --replays-dir <work> --traces-dir <work> --out <out>",
        result="rc=0 verdict ORIGINAL_PARITY_GAP: 0/6 exact, 0/6 runtime, 0/6 semantic, 0 port screenshots vs 66 original; port screens boot/title/gameplay only; 8 screens missing; render_backend=null; audio_missing_assets=2; p02 truncated 300,000 ms vs 3,532,767 ms capture.",
        proves="Actual original-vs-port comparison is attempted and fails (real mismatch evidence, not packaging).",
    ),
    dict(
        name="original_media_provenance_rerun",
        command="python compare_original_game.py --repo-root <candidate> --original-hashes <agent-22 table> --uniform720-manifest <374...> --boot-config <candidate data/config/boot_config.json> --out <out>",
        result="rc=0 AGENT17_ORIGINAL_COMPARE_PASS checks=21/21 originals=85 bytes=484012981 uniform720 in=85/85 out=85/85 pack_digest=a670e0887376326a; boot pins f65d1295/f393fbe3/a706f8b9 verified; boot_config logos mapped to original logo inputs.",
        proves="Original movie inputs and pins are real and match (source provenance); outputs checked for transcode invariants only, not playback/frame parity. Manifest came from helper branch agent-12/help-p93 because both tips track stale 1df0c144.",
    ),
    dict(
        name="p93_host_runtime_closure_cited",
        command="cited: reports/evidence/p93/agent13/closure_a44.json + closure_negctl_missing3.json + staging_boot_cases.json (origin/agent-51/p93 @ d8d0a25f; not independently re-extracted by P13-D)",
        result="closure_a44 50/50 checks PASS on extracted package uroot (18 UI screens, 126 scripts, 85 movies, boot reaches title ticks=2482); negative control minus 3 boot pins 14/20 with AssetMissing Boot.umap; staging cases show missing-pin failures. Host asset-load closure only; no comparison against original captures.",
        proves="Crash-fix asset/pin structure on extracted package (host); not original-vs-port parity. Console run still PENDING.",
    ),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def file_fact(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {"present": False}
    return {"present": True, "bytes": path.stat().st_size, "sha256": sha256_file(path)}


def collect_candidate_facts(root: Path, original_exe: Path, candidate_ref: str) -> Dict[str, Any]:
    facts: Dict[str, Any] = {"schema": SNAPSHOT_SCHEMA, "candidate_root": str(root), "candidate_ref": candidate_ref}

    fv_path = root / "analysis/release_gate/final_verdict.json"
    fv = file_fact(fv_path)
    if fv["present"]:
        v = load_json(fv_path)
        fv.update({
            "schema_field": v.get("schema"),
            "generated_utc": v.get("generated_utc"),
            "tree": v.get("tree"),
            "status": (v.get("verdict") or {}).get("status"),
            "blockers_count": len((v.get("verdict") or {}).get("blockers") or []),
            "components_count": len(v.get("components") or []),
        })
    facts["final_verdict"] = fv

    cp_path = root / "analysis/release_gate/final/components.json"
    cp = file_fact(cp_path)
    if cp["present"]:
        c = load_json(cp_path)
        comps = c.get("components") or []
        cp.update({
            "schema_field": c.get("schema"),
            "generated_utc": c.get("generated_utc"),
            "tree_label": c.get("tree_label"),
            "candidate_tree": c.get("candidate_tree"),
            "components_count": len(comps),
            "blockers": [
                {"component": x.get("id"), "status": x.get("status"), "blockers": list(x.get("blockers") or [])}
                for x in comps
            ],
            "blockers_total": sum(len(x.get("blockers") or []) for x in comps),
            "statuses": {x.get("id"): x.get("status") for x in comps},
        })
    facts["components"] = cp

    rep_path = root / "reports/tasks/p95.md"
    rep = file_fact(rep_path)
    if rep["present"]:
        text = read_text(rep_path)
        headings = [ln.strip() for ln in text.splitlines() if re.match(r"^#{1,6}\s+", ln.strip())]
        rep.update({
            "headings": headings,
            "lines": len(text.splitlines()),
            "mentions_gate_results_section": "gate-results section" in text.lower(),
            "has_gate_results_heading": any("gate-result" in h.lower() or "gate results" in h.lower() for h in headings),
            "claims_final_verdict_refreshed": "final_verdict.json` refreshed from the exact release gate run" in text or "final_verdict.json refreshed" in text,
        })
    facts["p95_report"] = rep

    p89_path = root / "analysis/parity/p89_port_vs_original.json"
    p89 = file_fact(p89_path)
    if p89["present"]:
        v = load_json(p89_path)
        p89.update({
            "verdict": v.get("verdict"),
            "summary": v.get("summary"),
            "exact_passed": v["diffs_exact"]["passed"],
            "exact_failed": v["diffs_exact"]["failed"],
            "runtime_passed": v["diffs_runtime"]["passed"],
            "runtime_failed": v["diffs_runtime"]["failed"],
            "semantic_matches": sum(1 for x in v["semantic_comparison"]["pairs"] if x.get("semantic_match")),
            "semantic_pairs": len(v["semantic_comparison"]["pairs"]),
            "originals": [
                {"id": o.get("id"), "gate": o.get("gate"), "records": o.get("records"),
                 "screenshot_records": o.get("screenshot_records")} for o in v.get("originals", [])
            ],
            "port_replays": [
                {"id": r.get("id"), "records": r.get("records"), "screenshot_records": r.get("screenshot_records"),
                 "state_screens_observed": r.get("state_screens_observed"), "summary": r.get("summary"),
                 "ticks_requested": r.get("ticks_requested")} for r in v.get("port_replays", [])
            ],
            "coverage_gaps": v.get("coverage_gaps"),
        })
    facts["p89_committed"] = p89

    p89g_path = root / "analysis/parity/p89_gate_report.json"
    p89g = file_fact(p89g_path)
    if p89g["present"]:
        v = load_json(p89g_path)
        p89g.update({
            "pass": v.get("pass"), "host_smoke_ok": v.get("host_smoke_ok"),
            "host_smoke": v.get("host_smoke"),
            "entries_total": v.get("entries_total"), "gate_entries_passed": v.get("gate_entries_passed"),
            "gate_entries_failed": v.get("gate_entries_failed"), "loaded_only": v.get("loaded_only"),
            "loaded_by_source": v.get("loaded_by_source"), "manifest_sha256": v.get("manifest_sha256"),
        })
    facts["p89_gate_report_committed"] = p89g

    pg_path = root / "analysis/release_gate/final/parity_gate_agent4.json"
    pg = file_fact(pg_path)
    if pg["present"]:
        v = load_json(pg_path)
        pg.update({
            "pass": v.get("pass"), "host_smoke_ok": v.get("host_smoke_ok"),
            "host_smoke": v.get("host_smoke"),
            "entries_total": v.get("entries_total"), "gate_entries_passed": v.get("gate_entries_passed"),
            "gate_entries_failed": v.get("gate_entries_failed"), "loaded_only": v.get("loaded_only"),
            "loaded_by_source": v.get("loaded_by_source"), "manifest_sha256": v.get("manifest_sha256"),
        })
    facts["parity_gate_agent4"] = pg

    rr_path = root / "analysis/release_gate/final/refresh_run_agent4.json"
    rr = file_fact(rr_path)
    if rr["present"]:
        v = load_json(rr_path)
        steps = v.get("steps") or []
        rr.update({"steps_count": len(steps), "tree": v.get("tree")})
        for st in steps:
            name = st.get("step", "")
            if name == "parity_gate":
                argv = st.get("argv") or []
                hb = next((a for a in argv if isinstance(a, str) and ("dg_runtime" in a)), None)
                rr["parity_gate_step"] = {
                    "rc": st.get("rc"),
                    "host_binary": hb,
                    "host_binary_basename": Path(hb).name if hb else None,
                    "stdout_tail": st.get("stdout_tail"),
                }
            if name == "release_gate":
                rr["release_gate_step_rc"] = st.get("rc")
            if name in ("host_build", "host_build_ctest"):
                rr[name] = {"rc": st.get("rc"), "stdout_tail": st.get("stdout_tail")}
    facts["refresh_run"] = rr

    cr_path = root / "analysis/release_gate/p95_agent1/original_crossreview.json"
    cr = file_fact(cr_path)
    if cr["present"]:
        v = load_json(cr_path)
        cr.update({"verdict": v.get("verdict"), "counts": v.get("counts")})
    facts["original_crossreview_committed"] = cr

    p93_files = [
        "reports/evidence/p93/verify_p30_release_v21_artifact.json",
        "reports/evidence/p93/final_elf_build_info.json",
        "reports/evidence/p93/release_metadata/build-info.txt",
        "reports/evidence/p93/release_metadata/release-manifest.json",
        "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
    ]
    p93 = {}
    for rel in p93_files:
        p = root / rel
        item = file_fact(p)
        if item["present"]:
            t = read_text(p)
            item["tokens"] = {tok: t.count(tok) for tok in
                              ("c1d9a22a", "a1b86d9f", "be81fbd2", "50899a05", "d6942f9a")}
        p93[rel] = item
    p93["reports/tasks/p93.md"] = file_fact(root / "reports/tasks/p93.md")
    facts["p93_evidence_on_tip"] = p93

    dm_path = root / "analysis/video/prepared_movies_manifest.json"
    dm = file_fact(dm_path)
    if dm["present"]:
        v = load_json(dm_path)
        dm["policy"] = v.get("policy")
        dm["summary_keys"] = sorted((v.get("summary") or {}).keys())[:12]
    facts["default_movie_manifest"] = dm
    facts["video_inventory"] = file_fact(root / "analysis/video/video_inventory.json")

    cmake = read_text(root / "src/video/CMakeLists.txt") if (root / "src/video/CMakeLists.txt").is_file() else ""
    m = re.search(r"option\s*\(\s*DG_VIDEO_ENABLE_OPENH264\b(.*?)\)", cmake, re.S)
    opt_block = m.group(1) if m else ""
    facts["openh264"] = {
        "option_default": "OFF" if re.search(r"\bOFF\s*$", opt_block.strip()) else (
            "ON" if re.search(r"\bON\s*$", opt_block.strip()) else None),
        "option_text": re.sub(r"\s+", " ", opt_block).strip()[:200],
        "decode_hook_has_off_message": "DG_VIDEO_ENABLE_OPENH264=OFF" in (
            read_text(root / "src/video/ps4_decode_hook.cpp") if (root / "src/video/ps4_decode_hook.cpp").is_file() else ""),
        "video_service_null_hook_error": "PS4 decode hook factory returned null" in (
            read_text(root / "src/runtime/video_service.cpp") if (root / "src/runtime/video_service.cpp").is_file() else ""),
        "openh264_hook_exists": (root / "src/video/ps4_openh264_hook.cpp").is_file(),
        "openh264_hook_wels_token": "WelsCreateDecoder" in (
            read_text(root / "src/video/ps4_openh264_hook.cpp") if (root / "src/video/ps4_openh264_hook.cpp").is_file() else ""),
    }

    scanner_path = root / "tools/ci/check_wave5_no_placeholders.py"
    scanner_text = read_text(scanner_path) if scanner_path.is_file() else ""
    idx = scanner_text.find("W5-VIDEO-DECODE-STUB-FALLBACK")
    block = scanner_text[idx - 200: idx + 1400] if idx >= 0 else ""
    facts["placeholder_scanner"] = {
        "sha256": sha256_file(scanner_path) if scanner_path.is_file() else None,
        "video_rule_patterns": re.findall(r'r"([^"]+)"', block),
        "video_rule_mentions_openh264": "DG_VIDEO_ENABLE_OPENH264" in block,
        "video_rule_mentions_decode_hook_factory": "PS4 decode hook factory returned null" in block,
    }

    session_path = root / "src/gameplay/main_game_session.cpp"
    session = read_text(session_path) if session_path.is_file() else ""
    facts["session_wiring"] = {
        "sha256": sha256_file(session_path) if session_path.is_file() else None,
        "game_level_index_occurrences": len(re.findall(r"game_level_index", session)),
        # Copies such as ``st.game_level_index = ctx.game_level_index`` are
        # read-throughs; the parity WARN is that ctx.game_level_index is never
        # mutated (stays 1) so levels 2-5 are unreachable.
        "game_level_index_field_writes": len(re.findall(r"(?:st|input)\.game_level_index\s*=(?!=)", session)),
        "ctx_game_level_index_writes": len(re.findall(r"ctx\.game_level_index\s*(?:\+=|-=|\+\+|--|=(?!=))", session)),
        "ctx_price_scale_writes": len(re.findall(r"ctx\.price_scale\s*=(?!=)", session)),
        "price_scale_occurrences": len(re.findall(r"price_scale", session)),
        "check_level_advance_calls": len(re.findall(r"\bcheck_level_advance\s*\(", session)),
        "pay_fam_rule_change_cost_calls": len(re.findall(r"\bpay_fam_rule_change_cost\s*\(", session)),
        "pay_fam_rule_change_cost_text_mentions": session.count("PayFamRuleChangeCost"),
        "fam_session_spend_cost_calls": len(re.findall(r"fam_session_spend_cost\s*\(", session)),
    }

    entry_path = root / "src/ps4_app/ps4_entry.cpp"
    entry = read_text(entry_path) if entry_path.is_file() else ""
    facts["p28_entry"] = {
        "present": entry_path.is_file(),
        "sha256": sha256_file(entry_path) if entry_path.is_file() else None,
        "has_console_commands_check": "console-commands-check" in entry,
        "has_simulate_fatal": "simulate-fatal" in entry,
    }

    facts["encoder_parity_evidence"] = {
        "analysis_parity_dir_exists": (root / "analysis/parity").is_dir(),
        "p20_original_goldens": file_fact(root / "analysis/parity/p20_original_goldens.json"),
    }

    ox = file_fact(original_exe)
    if ox["present"]:
        ox["expected_bytes"] = ORIGINAL_EXE_BYTES
        ox["expected_sha256"] = ORIGINAL_EXE_SHA
        ox["identity_ok"] = ox["bytes"] == ORIGINAL_EXE_BYTES and ox["sha256"] == ORIGINAL_EXE_SHA
    facts["original_exe_live"] = ox
    return facts


def check(cid: str, ok: bool, detail: str) -> Dict[str, Any]:
    return {"id": cid, "ok": bool(ok), "detail": detail}


def run_checks(facts: Dict[str, Any], ev: Dict[str, Any]) -> List[Dict[str, Any]]:
    checks: List[Dict[str, Any]] = []
    cr = ev["original_crossreview"]
    cr_chk = {c["id"]: c for c in cr.get("checks", [])}
    cr_identity_ok = cr.get("verdict") == "PASS" and cr.get("counts") == {"fail": 0, "pass": 14, "total": 16, "warn": 2}
    checks.append(check("original_crossreview_rerun", cr_identity_ok,
                        f"verdict={cr.get('verdict')} counts={json.dumps(cr.get('counts'), sort_keys=True)}"))
    exe_detail = (cr_chk.get("exe.identity") or {}).get("detail", "")
    checks.append(check("original_exe_identity_in_crossreview", ORIGINAL_EXE_SHA in exe_detail and str(ORIGINAL_EXE_BYTES) in exe_detail,
                        exe_detail))
    committed_cr = facts.get("original_crossreview_committed") or {}
    checks.append(check("original_crossreview_matches_committed_counts",
                        committed_cr.get("present") and committed_cr.get("verdict") == cr.get("verdict")
                        and committed_cr.get("counts") == cr.get("counts"),
                        f"committed={committed_cr.get('verdict')}/{json.dumps(committed_cr.get('counts'), sort_keys=True)} "
                        f"rerun={cr.get('verdict')}/{json.dumps(cr.get('counts'), sort_keys=True)}"))
    checks.append(check("original_crossreview_two_warns_present",
                        sum(1 for c in cr.get("checks", []) if c.get("status") == "WARN") == 2
                        and "game_level_index writes in session=0" in (cr_chk.get("code.level_advance_and_rule_change_cost_wiring") or {}).get("detail", "")
                        and "price_scale" in (cr_chk.get("code.reroll_cost_rule_multiplier_layer") or {}).get("detail", ""),
                        "WARN ids: code.level_advance_and_rule_change_cost_wiring, code.reroll_cost_rule_multiplier_layer"))

    oc = ev["original_compare"]
    checks.append(check("original_compare_rerun_21_21",
                        oc.get("verdict") == "PASS" and oc.get("passed") == 21 and oc.get("total") == 21 and oc.get("bad") == [],
                        f"verdict={oc.get('verdict')} passed={oc.get('passed')}/{oc.get('total')} bad={oc.get('bad')}"))
    oc_checks = {c["name"]: c for c in oc.get("checks", [])}
    checks.append(check("original_compare_85_originals_bytes",
                        oc_checks.get("original.count_85", {}).get("detail") == 85
                        and oc_checks.get("original.bytes_484012981", {}).get("detail") == 484012981,
                        f"count={oc_checks.get('original.count_85', {}).get('detail')} bytes={oc_checks.get('original.bytes_484012981', {}).get('detail')}"))
    checks.append(check("original_compare_uniform720_pin",
                        oc_checks.get("uniform720.file_sha_370f53cf", {}).get("ok") is True
                        and "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f" in json.dumps(oc_checks.get("uniform720.file_sha_370f53cf", {})),
                        "uniform720 manifest sha256 370f53cf... (292017 B) confirmed by rerun"))
    checks.append(check("original_compare_inputs_outputs_85",
                        oc_checks.get("uniform720.inputs_vs_originals_85", {}).get("ok") is True
                        and oc_checks.get("uniform720.outputs_transcode_invariants_85", {}).get("ok") is True
                        and oc_checks.get("uniform720.pack_digest", {}).get("detail", "").startswith("a670e0887376326a"),
                        f"pack_digest={oc_checks.get('uniform720.pack_digest', {}).get('detail')}"))

    p89 = ev["p89"]
    p89_summary = p89.get("summary", "")
    p89_ok = (p89.get("verdict") == "ORIGINAL_PARITY_GAP"
              and p89["diffs_exact"]["passed"] == 0 and p89["diffs_exact"]["failed"] == 6
              and p89["diffs_runtime"]["passed"] == 0 and p89["diffs_runtime"]["failed"] == 6
              and p89.get("coverage_gaps", {}).get("port_screenshot_records") == 0
              and p89.get("coverage_gaps", {}).get("original_screenshot_records") == 66)
    checks.append(check("p89_rerun_original_parity_gap", p89_ok, p89_summary))
    replays = p89.get("port_replays", [])
    checks.append(check("p89_rerun_port_replays_null_backend_no_shots",
                        len(replays) == 2
                        and all(r.get("screenshot_records") == 0 for r in replays)
                        and all((r.get("summary") or {}).get("render_backend") == "null" for r in replays)
                        and all((r.get("summary") or {}).get("audio_missing_assets") == 2 for r in replays)
                        and all(set(r.get("state_screens_observed") or []) <= {"boot", "title", "gameplay"} for r in replays),
                        "2 replay traces 60 records each; screens boot/title/gameplay; render_backend=null; audio_missing_assets=2"))
    missing = p89.get("coverage_gaps", {}).get("missing_port_screens") or []
    checks.append(check("p89_rerun_missing_8_screens",
                        missing == ["bar_round", "cutscene", "load", "menu", "pause", "result", "search", "settings"],
                        f"missing_port_screens={missing}"))
    committed_p89 = facts.get("p89_committed") or {}
    checks.append(check("p89_rerun_matches_committed_verdict_summary",
                        committed_p89.get("verdict") == p89.get("verdict") and committed_p89.get("summary") == p89.get("summary"),
                        "rerun summary/verdict identical to committed analysis/parity/p89_port_vs_original.json"))
    checks.append(check("p89_rerun_two_ticks_truncated",
                        any("1000000" in b or "1,000,000" in b for b in p89.get("blockers_and_next_steps", [])),
                        next((b for b in p89.get("blockers_and_next_steps", []) if "tick cap" in b.lower()), "")))

    pg = ev["parity_gate"]
    pg_smoke = pg.get("host_smoke") or {}
    checks.append(check("parity_gate_clean_build_pass",
                        pg.get("pass") is True and pg.get("host_smoke_ok") is True
                        and pg_smoke.get("records") == 41 and pg_smoke.get("deterministic") is True
                        and pg_smoke.get("sha256") == "dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d"
                        and pg.get("entries_total") == 9 and pg.get("gate_entries_passed") == 6
                        and pg.get("loaded_only") == 3 and pg.get("loaded_by_source") == {"original": 3, "synthetic": 6},
                        f"pass={pg.get('pass')} host_smoke={json.dumps(pg_smoke)[:200]} entries=9 gate_passed=6 loaded_only=3"))
    originals_entries = [e for e in pg.get("entries", []) if e.get("source") == "original"]
    checks.append(check("parity_gate_originals_loaded_only_gate_false",
                        len(originals_entries) == 3 and all(e.get("gate") is False and e.get("status") == "loaded" for e in originals_entries),
                        "3 source=original entries are gate=false status=loaded (not replayed/compared)"))
    wb = ev["parity_gate_wrongbin"]
    wb_smoke = wb.get("host_smoke") or {}
    owner_pg = facts.get("parity_gate_agent4") or {}
    owner_smoke = owner_pg.get("host_smoke") or {}
    rr = facts.get("refresh_run") or {}
    step = rr.get("parity_gate_step") or {}
    checks.append(check("wrong_binary_reproduces_owner_parity_failure",
                        wb.get("pass") is False and wb_smoke.get("ticks") == 24
                        and wb_smoke.get("error") == "dg_runtime did not write the requested trace file"
                        and owner_pg.get("pass") is False and owner_smoke.get("error") == wb_smoke.get("error")
                        and owner_smoke.get("ticks") == wb_smoke.get("ticks")
                        and step.get("host_binary_basename") == "dg_runtime_app_tests.exe" and step.get("rc") == 1,
                        f"owner refresh used host-binary={step.get('host_binary_basename')} rc={step.get('rc')}; "
                        f"wrong-bin rerun rc={wb.get('pass')} error={wb_smoke.get('error')}"))

    rg = ev["release_gate"]
    verdict = rg.get("verdict") or {}
    live_comps = rg.get("components") or []
    statuses = {c.get("id"): c.get("status") for c in live_comps}
    n_pass = sum(1 for s in statuses.values() if s == "PASS")
    n_fail = sum(1 for s in statuses.values() if s == "FAIL")
    n_block = sum(1 for s in statuses.values() if s == "BLOCKED")
    checks.append(check("release_gate_rerun_blocked_19_blockers",
                        verdict.get("status") == "BLOCKED" and verdict.get("exit_code") == 2
                        and len(verdict.get("blockers") or []) == 19
                        and len(live_comps) == 14 and (n_pass, n_fail, n_block) == (5, 4, 5),
                        f"status={verdict.get('status')} exit={verdict.get('exit_code')} blockers={len(verdict.get('blockers') or [])} "
                        f"components={len(live_comps)} PASS={n_pass} FAIL={n_fail} BLOCKED={n_block}"))
    cg = rg.get("console_gates") or {}
    checks.append(check("release_gate_rerun_console_0_of_12",
                        cg.get("status") == "PENDING" and cg.get("gates_pass") == 0
                        and cg.get("gates_pending") == 12 and cg.get("gates_fail") == 0,
                        f"console_gates status={cg.get('status')} pass={cg.get('gates_pass')} "
                        f"pending={cg.get('gates_pending')} fail={cg.get('gates_fail')}"))
    committed_blockers: List[str] = []
    for comp in (facts.get("components") or {}).get("blockers", []):
        for b in comp.get("blockers", []):
            committed_blockers.append(f"[{comp.get('component')}] {b}")
    rerun_blockers = list(verdict.get("blockers") or [])
    checks.append(check("release_gate_rerun_blockers_match_committed_components",
                        sorted(rerun_blockers) == sorted(committed_blockers),
                        f"rerun={len(rerun_blockers)} committed={len(committed_blockers)} multiset_equal={sorted(rerun_blockers) == sorted(committed_blockers)}"))
    checks.append(check("parity_original_component_blocked",
                        statuses.get("parity_original") == "BLOCKED",
                        f"parity_original status={statuses.get('parity_original')}"))

    tg = ev["truth_gate"]
    tg_verdict = tg.get("verdict") or {}
    tg_doc = tg_verdict.get("doc_counts") or {}
    checks.append(check("truth_gate_rerun_pending_12_12",
                        tg_verdict.get("status") == "pending" and tg_verdict.get("exit_code") == 3
                        and tg_verdict.get("release_ready") is False and tg_verdict.get("release_signed_off") is False
                        and tg_doc.get("pass") == 0 and tg_doc.get("pending") == 12
                        and tg_verdict.get("verified_passes") == 0 and tg_verdict.get("truth_error_count") == 0,
                        f"status={tg_verdict.get('status')} exit={tg_verdict.get('exit_code')} "
                        f"doc_counts={json.dumps(tg_doc)} verified_passes={tg_verdict.get('verified_passes')} "
                        f"truth_errors={tg_verdict.get('truth_error_count')}"))

    ph = ev["placeholders"]
    ph_summary = ph.get("summary") or {}
    checks.append(check("placeholders_rerun_pass_zero_findings",
                        ph_summary.get("status") == "PASS" and ph_summary.get("strict") is True
                        and ph_summary.get("findings") == 0 and ph_summary.get("blockers") == 0
                        and ph_summary.get("warnings") == 0 and ph_summary.get("files_scanned") == 292
                        and ph_summary.get("rules_triggered") == 0,
                        f"summary={json.dumps(ph_summary)}"))
    ps = facts.get("placeholder_scanner") or {}
    checks.append(check("placeholder_scanner_blind_to_openh264_off",
                        ps.get("video_rule_mentions_openh264") is False
                        and ps.get("video_rule_mentions_decode_hook_factory") is False
                        and "ps4-decode-hook-stub" in (ps.get("video_rule_patterns") or []),
                        f"patterns={ps.get('video_rule_patterns')} mentions_openh264={ps.get('video_rule_mentions_openh264')}"))

    fv = facts.get("final_verdict") or {}
    cp = facts.get("components") or {}
    checks.append(check("stale_final_verdict_vs_refreshed_components",
                        fv.get("present") and fv.get("sha256") == "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304"
                        and fv.get("schema_field") == "dgps4.p85.release-gate-verdict.v1"
                        and (fv.get("tree") or {}).get("branch") == "agent-2/p85"
                        and (fv.get("tree") or {}).get("head", "").startswith("df88f5dd")
                        and fv.get("blockers_count") == 15
                        and cp.get("present") and cp.get("components_count") == 13 and cp.get("blockers_total") == 19
                        and (cp.get("candidate_tree") or {}).get("head", "").startswith("4bf6eace"),
                        f"final_verdict: {fv.get('schema_field')} head={((fv.get('tree') or {}).get('head') or '')[:8]} "
                        f"branch={(fv.get('tree') or {}).get('branch')} blockers={fv.get('blockers_count')}; "
                        f"components: {cp.get('components_count')} components {cp.get('blockers_total')} blockers head={((cp.get('candidate_tree') or {}).get('head') or '')[:8]}"))
    rep = facts.get("p95_report") or {}
    checks.append(check("p95_report_missing_gate_results_section",
                        rep.get("present") and rep.get("mentions_gate_results_section") is True
                        and rep.get("has_gate_results_heading") is False,
                        f"mentions_section={rep.get('mentions_gate_results_section')} has_heading={rep.get('has_gate_results_heading')} "
                        f"headings={rep.get('headings')}"))

    p93 = facts.get("p93_evidence_on_tip") or {}
    stale_v = p93.get("reports/evidence/p93/verify_p30_release_v21_artifact.json") or {}
    stale_t = stale_v.get("tokens") or {}
    fbi = p93.get("reports/evidence/p93/final_elf_build_info.json") or {}
    fbi_t = fbi.get("tokens") or {}
    checks.append(check("p95_tip_p93_evidence_stale",
                        stale_v.get("present") and stale_t.get("be81fbd2", 0) > 0 and stale_t.get("50899a05", 0) > 0
                        and stale_t.get("c1d9a22a", 0) == 0 and stale_t.get("a1b86d9f", 0) == 0
                        and fbi.get("present") and fbi_t.get("be81fbd2", 0) > 0 and fbi_t.get("a1b86d9f", 0) == 0
                        and (p93.get("reports/tasks/p93.md") or {}).get("present") is False,
                        f"verify_p30 tokens={stale_t} final_elf_build_info tokens={fbi_t} p93_report_present={(p93.get('reports/tasks/p93.md') or {}).get('present')}"))

    dm = facts.get("default_movie_manifest") or {}
    checks.append(check("default_manifest_stale_vs_canonical",
                        dm.get("present") and dm.get("sha256") == STALE_MANIFEST_SHA and dm.get("bytes") == 165744
                        and dm.get("policy") == "action",
                        f"tracked manifest={dm.get('bytes')} B sha={dm.get('sha256')} policy={dm.get('policy')} vs canonical uniform720 370f53cf 292017 B"))

    oh = facts.get("openh264") or {}
    checks.append(check("openh264_off_null_decode_hook",
                        oh.get("option_default") == "OFF" and oh.get("decode_hook_has_off_message") is True
                        and oh.get("video_service_null_hook_error") is True and oh.get("openh264_hook_exists") is True
                        and oh.get("openh264_hook_wels_token") is True,
                        f"option_default={oh.get('option_default')} off_message={oh.get('decode_hook_has_off_message')} "
                        f"null_hook_error={oh.get('video_service_null_hook_error')}"))

    sw = facts.get("session_wiring") or {}
    checks.append(check("session_level_and_rule_cost_wiring_gaps",
                        sw.get("ctx_game_level_index_writes") == 0 and sw.get("ctx_price_scale_writes") == 0
                        and sw.get("check_level_advance_calls") == 0 and sw.get("pay_fam_rule_change_cost_calls") == 0,
                        f"game_level_index occ={sw.get('game_level_index_occurrences')} "
                        f"ctx_writes={sw.get('ctx_game_level_index_writes')} "
                        f"field_copies={sw.get('game_level_index_field_writes')} "
                        f"ctx_price_scale_writes={sw.get('ctx_price_scale_writes')} check_level_advance={sw.get('check_level_advance_calls')} "
                        f"pay_fam_rule_change_cost={sw.get('pay_fam_rule_change_cost_calls')}"))

    oe = facts.get("original_exe_live") or {}
    checks.append(check("original_exe_live_identity_if_present",
                        (not oe.get("present")) or oe.get("identity_ok") is True,
                        f"present={oe.get('present')} bytes={oe.get('bytes')} sha256={oe.get('sha256')}"))
    return checks


def build_p95_components(ev: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for c in ev["release_gate"].get("components") or []:
        cid = c.get("id")
        out.append({
            "id": cid,
            "status": c.get("status"),
            "blockers": c.get("blockers") or [],
            "summary": c.get("summary", ""),
            "original_vs_port_comparison_backed": COMPONENT_ORIGINAL_BACKING.get(cid, "UNCLASSIFIED"),
            "backed_by_original_comparison": False,
        })
    return out


def build_matrix(facts: Dict[str, Any], ev: Dict[str, Any], checks: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows = []
    for bid, comp, text in P85_BLOCKERS:
        c = CLOSURE[bid]
        rows.append({
            "id": bid,
            "component": comp,
            "prior_blocker": text,
            "status_at_candidate": c["status"],
            "agent17_prior_claim": c["agent17_claim"],
            "closure_type": c["closure_type"],
            "closure_basis": c["basis"],
            "original_vs_port_comparison_backed": c["original_backing"],
            "original_evidence": c["original_evidence"],
            "remaining_gap": c["remaining_gap"],
            "severity": c["severity"],
            "fix": c["fix"],
        })
    counts = {"CLOSED": 0, "PARTIAL": 0, "OPEN": 0}
    for r in rows:
        counts[r["status_at_candidate"]] += 1
    closed_original_backed = sum(
        1 for r in rows if r["status_at_candidate"] == "CLOSED"
        and r["original_vs_port_comparison_backed"] in ("YES", "PARTIAL", "PARTIAL_MEDIA_PROVENANCE_ONLY",
                                                         "PARTIAL_ORIGINAL_CAPTURE_CORPUS_NO_PORT_MATCH"))
    passing_original_backed_closures = sum(
        1 for r in rows if r["status_at_candidate"] == "CLOSED" and r["original_vs_port_comparison_backed"] == "YES")
    p95_components = build_p95_components(ev)
    rg = ev["release_gate"]
    verdict_obj = rg.get("verdict") or {}
    blocked_checks = [c["id"] for c in checks if not c["ok"]]
    p89 = ev["p89"]
    cross = ev["original_crossreview"]
    result = {
        "schema": SCHEMA,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "auditor": "agent-35 helper par13 row P13-D (blocker closure vs original)",
        "candidate_pins": {
            "p95_owner_tip": "origin/agent-2/p95 @ 2c594d427ecd8ce812937b0572227aa940326d69",
            "p95_refresh_components_tree": ((facts.get("components") or {}).get("candidate_tree") or {}).get("head"),
            "p93_final": "origin/agent-51/p93 @ d8d0a25f634d0058f6997891dc3a73ffde1f6945",
            "canonical_pkg": {"filename": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg", "bytes": 2784952320,
                              "sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
                              "elf_sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
                              "eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"},
            "original_exe": {"path": DEFAULT_EXE, "bytes": ORIGINAL_EXE_BYTES, "sha256": ORIGINAL_EXE_SHA},
        },
        "verdict": {
            "release_posture": "BLOCKED / NOT RELEASE_READY",
            "closure_vs_original": "NOT_BACKED_BY_ORIGINAL_COMPARISON",
            "original_parity_status": p89.get("verdict"),
            "original_parity_summary": p89.get("summary"),
            "summary": (
                "0 of 15 prior p85 blocker closures are backed by a passing original-vs-port comparison. "
                "Media input provenance is real (85/85 originals, 21/21 checks) and the original exe/data cross-review "
                "passes 14 checks but carries 2 real gameplay-logic WARNs; the actual port-vs-original parity comparison "
                "is ORIGINAL_PARITY_GAP (0/6 exact, 0/6 runtime, 0/6 semantic, 0 port screenshots vs 66 original). "
                "Remaining closures are packaging, tooling, tree-presence, scan-only or documentation reconciliations; "
                "0/12 console gates PASS and the refreshed release gate is BLOCKED with 19 blockers."
            ),
            "p85_closures": {
                "total": len(rows),
                **counts,
                "closed_claims_original_backed": closed_original_backed,
                "closed_claims_passing_original_comparison": passing_original_backed_closures,
            },
            "p95_refreshed_gate": {
                "status": verdict_obj.get("status"),
                "exit_code": verdict_obj.get("exit_code"),
                "blockers": len(verdict_obj.get("blockers") or []),
                "components_total": len(p95_components),
                "components_status_counts": {
                    s: sum(1 for c in p95_components if c["status"] == s) for s in ("PASS", "FAIL", "BLOCKED")
                },
                "components_backed_by_original_comparison": sum(1 for c in p95_components if c["backed_by_original_comparison"]),
            },
            "checks_total": len(checks),
            "checks_passed": sum(1 for c in checks if c["ok"]),
            "checks_failed": blocked_checks,
        },
        "original_comparison_inventory": ORIGINAL_EVIDENCE_INVENTORY,
        "prior_p85_blocker_closure_matrix": rows,
        "p95_refreshed_release_gate_components": p95_components,
        "p95_refreshed_gate_blockers": verdict_obj.get("blockers") or [],
        "p93_residual_gaps": P93_RESIDUAL_GAPS,
        "mismatches_bugs": MISMATCHES,
        "checks": checks,
        "rerun_evidence_hashes": {
            "sha256": {name: sha256_file(p) for name, p in ev["_paths"].items()},
            "original_exe_live": facts.get("original_exe_live"),
            "candidate_facts_snapshot_sha256": None,
        },
    }
    return result


def render_md(matrix: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("# P13-D blocker closure vs original - audit matrix")
    lines.append("")
    lines.append(f"Generated: {matrix['generated_utc']}")
    lines.append("")
    v = matrix["verdict"]
    lines.append(f"- Release posture: **{v['release_posture']}**")
    lines.append(f"- Closure vs original: **{v['closure_vs_original']}**")
    lines.append(f"- Original parity: **{v['original_parity_status']}** - {v['original_parity_summary']}")
    lines.append(f"- Checks: {v['checks_passed']}/{v['checks_total']} passed; failed={v['checks_failed']}")
    lines.append("")
    lines.append("## Prior p85 blockers (B01-B15)")
    lines.append("")
    lines.append("| ID | Component | Status at candidate | agent-17 claim | Original comparison backed | Closure type |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for r in matrix["prior_p85_blocker_closure_matrix"]:
        lines.append(f"| {r['id']} | {r['component']} | {r['status_at_candidate']} | {r['agent17_prior_claim']} | {r['original_vs_port_comparison_backed']} | {r['closure_type']} |")
    lines.append("")
    lines.append("## p95 refreshed release gate components")
    lines.append("")
    lines.append("| Component | Status | Original comparison backed | Blockers |")
    lines.append("| --- | --- | --- | --- |")
    for c in matrix["p95_refreshed_release_gate_components"]:
        lines.append(f"| {c['id']} | {c['status']} | {c['original_vs_port_comparison_backed']} | {len(c['blockers'])} |")
    lines.append("")
    lines.append("## Mismatches / bugs")
    lines.append("")
    for m in matrix["mismatches_bugs"]:
        lines.append(f"- **{m['id']} ({m['severity']}) {m['title']}**")
        lines.append(f"  - Evidence: {m['evidence']}")
        lines.append(f"  - Fix: {m['fix']}")
    lines.append("")
    lines.append("## p93 residual gaps")
    lines.append("")
    for g in matrix["p93_residual_gaps"]:
        lines.append(f"- **{g['id']} ({g['status']}) {g['title']}** - {g['evidence']}")
    lines.append("")
    lines.append("## Audit checks")
    lines.append("")
    for c in matrix["checks"]:
        lines.append(f"- [{'PASS' if c['ok'] else 'FAIL'}] `{c['id']}`: {c['detail']}")
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--evidence-dir", required=True, help="evidence dir with rerun JSONs (+ snapshot)")
    ap.add_argument("--candidate-root", default=None, help="candidate worktree to extract live facts from")
    ap.add_argument("--candidate-ref", default="origin/agent-2/p95 @ 2c594d42 (pin)")
    ap.add_argument("--original-exe", default=DEFAULT_EXE)
    ap.add_argument("--out", default=None, help="output matrix JSON")
    ap.add_argument("--md-out", default=None, help="output matrix Markdown")
    ap.add_argument("--fail-on-blocked", action="store_true")
    args = ap.parse_args(argv)

    ev_dir = Path(args.evidence_dir).resolve()
    if not ev_dir.is_dir():
        print(f"evidence dir not found: {ev_dir}", file=sys.stderr)
        return 1
    snap_path = ev_dir / "candidate_facts_snapshot.json"
    if args.candidate_root:
        root = Path(args.candidate_root).resolve()
        if not (root / "analysis").is_dir():
            print(f"candidate root does not look like repo: {root}", file=sys.stderr)
            return 1
        facts = collect_candidate_facts(root, Path(args.original_exe), args.candidate_ref)
        snap_path.write_text(json.dumps(facts, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {snap_path}")
    else:
        if not snap_path.is_file():
            print(f"missing snapshot {snap_path}; pass --candidate-root once", file=sys.stderr)
            return 1
        facts = load_json(snap_path)

    files = {
        "original_crossreview": "rerun_original_crossreview_agent1.json",
        "original_compare": "rerun_original_compare_agent17.json",
        "p89": "rerun_p89_port_compare.json",
        "parity_gate": "rerun_parity_gate.json",
        "parity_gate_wrongbin": "rerun_parity_gate_wrongbin_negative_control.json",
        "release_gate": "rerun_release_gate.json",
        "truth_gate": "rerun_truth_gate.json",
        "placeholders": "rerun_placeholders.json",
    }
    ev: Dict[str, Any] = {}
    ev["_paths"] = {}
    for key, name in files.items():
        p = ev_dir / name
        if not p.is_file():
            print(f"missing evidence file: {p}", file=sys.stderr)
            return 1
        ev[key] = load_json(p)
        ev["_paths"][key] = p

    checks = run_checks(facts, ev)
    matrix = build_matrix(facts, ev, checks)
    matrix["rerun_evidence_hashes"]["candidate_facts_snapshot_sha256"] = sha256_file(snap_path)

    out_path = Path(args.out) if args.out else (ev_dir / "blocker_closure_vs_original_matrix.json")
    out_path.write_text(json.dumps(matrix, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n")
    if args.md_out:
        Path(args.md_out).write_text(render_md(matrix), encoding="utf-8", newline="\n")

    v = matrix["verdict"]
    print(f"P13-D audit: {v['release_posture']} | {v['closure_vs_original']} | "
          f"p85={v['p85_closures']} | checks {v['checks_passed']}/{v['checks_total']} passed")
    failed = [c["id"] for c in checks if not c["ok"]]
    if failed:
        print("FAILED CHECKS: " + ", ".join(failed))
    if args.fail_on_blocked and v["release_posture"].startswith("BLOCKED"):
        return 2
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
