# p95 slice-blocker -> upstream-evidence map + closure re-audit (agent-18)

- Generated: 2026-12-30T18:50:34Z
- Tool: `tools/ps4/release_gate/p95_upstream_evidence_map_agent18.py` (schema `dgps4.p95.upstream-evidence-map.v1`)
- Base: `origin/agent-4/help-p95` @ `44a4132a0c68`
- Baseline preflight: `analysis/release_gate/p95_slice_preflight_44401792_agent18.json` (2026-12-30T18:15:33Z)
- Refresh preflight: `analysis/release_gate/p95_slice_preflight_refresh_agent18.json` (2026-12-30T18:50:21Z)
- Map clean: **False** (tool exit 2)

## Baseline slice blockers (candidate 44401792) -> upstream evidence

Baseline blockers: **12** (CONFLICT/INCOMPLETE/MISSING split {'INCOMPLETE': 4, 'CONFLICT': 4, 'MISSING': 4}). READY_TO_MERGE: 2 ['p88', 'p91']; UPSTREAM_EVIDENCE_READY (still needs merge/conflict resolution): 5 ['p16', 'p86', 'p28', 'p92', 'p94']; REMAINING: 5 ['p87', 'p20', 'p90', 'p93', 'p95'].

Status legend: `READY_TO_MERGE` = preflight READY_DONE/READY_CLAIMED (deliverable complete, merges clean; NOT yet in candidate); `UPSTREAM_EVIDENCE_READY` = all upstream evidence probes pass but preflight status is CONFLICT/INCOMPLETE/MISSING; `REMAINING` = upstream evidence gaps.

| slice | baseline | current | head | upstream ready | ready to merge | map status | residual gaps |
| --- | --- | --- | --- | --- | --- | --- | --- |
| p16 | INCOMPLETE | CONFLICT | `5a820621` | True | False | **UPSTREAM_EVIDENCE_READY** | merge conflict with base (2 paths) |
| p86 | CONFLICT | CONFLICT | `3249452b` | True | False | **UPSTREAM_EVIDENCE_READY** | merge conflict with base (5 paths) |
| p87 | INCOMPLETE | CONFLICT | `4f5336df` | False | False | **REMAINING** | p87 report valid; done/p87 marker; report documents Fam scope; merge conflict with base (2 paths); owner report reports/tasks/p87.md missing on branch; contract check failed: report documents Fam scope (regex='(?i)fam') |
| p20 | INCOMPLETE | CONFLICT | `a35c7023` | False | False | **REMAINING** | p20 report valid; done/p20 marker; report documents deterministic trace; merge conflict with base (1 paths); owner report reports/tasks/p20.md missing on branch; contract check failed: report documents deterministic trace (regex='(?i)trace' |
| p88 | MISSING | READY_DONE | `b9c4a242` | True | True | **READY_TO_MERGE** | - |
| p89 | READY_DONE | READY_DONE | `890d7b8b` | True | True | **READY_TO_MERGE** | - |
| p90 | INCOMPLETE | INCOMPLETE | `15c9459a` | False | False | **REMAINING** | p90 report valid; done/p90 marker; report documents strict scan; report documents before/after findings; owner report reports/tasks/p90.md missing on branch; contract check failed: report documents strict scan (regex='(?i)(strict|no[_-]?pla |
| p28 | CONFLICT | CONFLICT | `5b7ab1b0` | True | False | **UPSTREAM_EVIDENCE_READY** | merge conflict with base (17 paths) |
| p91 | MISSING | READY_DONE | `6d4211a6` | True | True | **READY_TO_MERGE** | - |
| p92 | MISSING | CONFLICT | `078516f5` | True | False | **UPSTREAM_EVIDENCE_READY** | merge conflict with base (18 paths) |
| p93 | CONFLICT | CONFLICT | `a8fc9f2a` | False | False | **REMAINING** | p93 report valid; done/p93 marker; release tag ps4-fake-pkg-v2.1 published; report documents PKG v2.1; report contains a new artifact sha256 (not v2.0 pkg/p21 elf); merge conflict with base (1 paths); owner report reports/tasks/p93.md missi |
| p94 | CONFLICT | CONFLICT | `b4b9ec56` | True | False | **UPSTREAM_EVIDENCE_READY** | merge conflict with base (11 paths) |
| p95 | MISSING | INCOMPLETE | `6d4211a6` | False | False | **REMAINING** | p95 report valid; done/p95 marker; report states truthful gate verdict; owner report reports/tasks/p95.md missing on branch; contract check failed: report states truthful gate verdict (regex='(?i)(BLOCKED|RELEASE_READY|PENDING)') |

### p16 — UPSTREAM_EVIDENCE_READY

- Baseline (INCOMPLETE): owner report reports/tasks/p16.md missing on branch; contract check failed: report documents search scope (regex='(?i)search')
- Owner ref: `refs/remotes/origin/agent-60/p16` head `5a820621175c`
- Merge vs base: clean=False conflicts=2 `docs/gameplay/p16_agent57_cleanroom_audit.md, tests/gameplay/test_p16_agent45_signed_number.py`
- Divergence: merge-base `b6fd9a2f` divergent=True ahead=13 behind=106; branch changes vs merge-base A=12 M=30 D=0; base paths missing in branch tree=843
- Evidence probes: gate 4/4 pass, caveat 0/0 pass
- Resolution: Merge agent-60/p16 @5a820621 resolving 2 conflicts (docs/gameplay/p16_agent57_cleanroom_audit.md, tests/gameplay/test_p16_agent45_signed_number.py); report + done/p16 now present.

### p86 — UPSTREAM_EVIDENCE_READY

- Baseline (CONFLICT): merge conflict with base (5 paths)
- Owner ref: `refs/remotes/origin/agent-5/p86` head `3249452b2fa5`
- Merge vs base: clean=False conflicts=5 `docs/gameplay/session_controller.md, src/gameplay/main_game_session.cpp, tests/gameplay/test_main_game_session_scenario.cpp, tests/gameplay/test_p16_agent45_signed_number.py, tests/scoring_ui/test_scoring_ui.cpp`
- Divergence: merge-base `2e3b7054` divergent=True ahead=6 behind=105; branch changes vs merge-base A=3 M=15 D=0; base paths missing in branch tree=841
- Evidence probes: gate 6/6 pass, caveat 0/0 pass
- Resolution: Merge agent-5/p86 @3249452b resolving 5 conflicts (session_controller.md, main_game_session.cpp, test_main_game_session_scenario.cpp, test_p16_agent45_signed_number.py, test_scoring_ui.cpp); owner a2's local 3f8cc1ff is not on origin.

### p87 — REMAINING

- Baseline (INCOMPLETE): owner report reports/tasks/p87.md missing on branch; contract check failed: report documents Fam scope (regex='(?i)fam')
- Owner ref: `refs/remotes/origin/agent-50/p87` head `4f5336df57f5`
- Merge vs base: clean=False conflicts=2 `analysis/gameplay/p87_fam_level_conformance.json, tools/gameplay/p87_fam_level_conformance.py`
- Divergence: merge-base `c108c543` divergent=True ahead=4 behind=105; branch changes vs merge-base A=7 M=20 D=0; base paths missing in branch tree=837
- Evidence probes: gate 1/4 pass, caveat 0/0 pass
- Failing evidence probes:
  - [GATE] p87 report valid: reports/tasks/p87.md missing on 4f5336df57f5e4889df6f811ba21dad248d8487c
  - [GATE] done/p87 marker: refs/remotes/origin/done/p87 absent
  - [GATE] report documents Fam scope: reports/tasks/p87.md missing
- Resolution: Owner agent-50/p87 @4f5336df still has no reports/tasks/p87.md and no done/p87; 2 conflicts (analysis/gameplay/p87_fam_level_conformance.json, tools/gameplay/p87_fam_level_conformance.py); helper a41 @f7585ba3 verified 501/501 build + 7 host suites + 11744 vectors on 4f5336df, but wiring of p87_agent43 module into main_game_session.cpp is still absent on owner head.

### p20 — REMAINING

- Baseline (INCOMPLETE): owner report reports/tasks/p20.md missing on branch; contract check failed: playthrough parity doc committed (docs/parity_playthrough.md); contract check failed: report documents deterministic trace (regex='(?i)trace')
- Owner ref: `refs/remotes/origin/agent-44/p20` head `a35c7023701a`
- Merge vs base: clean=False conflicts=1 `CMakeLists.txt`
- Divergence: merge-base `486a7c44` divergent=True ahead=1 behind=49; branch changes vs merge-base A=28 M=1 D=0; base paths missing in branch tree=239
- Evidence probes: gate 1/4 pass, caveat 0/0 pass
- Failing evidence probes:
  - [GATE] p20 report valid: reports/tasks/p20.md missing on a35c7023701aaa897cc45cf5ca6028448c33b73b
  - [GATE] done/p20 marker: refs/remotes/origin/done/p20 absent
  - [GATE] report documents deterministic trace: reports/tasks/p20.md missing
- Resolution: agent-44/p20 @a35c7023 (WIP snapshot, 1 ahead) now has docs/parity_playthrough.md but 1 conflict (CMakeLists.txt), no reports/tasks/p20.md, no done/p20; helper a49 reports docs/parity_playthrough.md is stale vs actual trace (730 rec/98170 B vs 732 rec/99117 B sha ad0fbdb6) and owner's local 6ff4cc7 (p86 merge + fixes) is not pushed.

### p88 — READY_TO_MERGE

- Baseline (MISSING): no owner branch agent-N/p88 on origin
- Owner ref: `refs/remotes/origin/agent-33/p88` head `b9c4a2427139`
- Merge vs base: clean=True conflicts=0
- Divergence: merge-base `486a7c44` divergent=True ahead=10 behind=49; branch changes vs merge-base A=18 M=17 D=0; base paths missing in branch tree=239
- Evidence probes: gate 6/6 pass, caveat 0/1 pass
- Failing evidence probes:
  - [CAVEAT] p88 full-frame PASS > 0 (true screenshot parity closure): entries_total=66 compared=57 full_frame_pass=0 -> ORIGINAL_PARITY_GAP (0 full-frame PASS; standalone host has no live 3D/movie background)
- Resolution: READY_DONE: owner agent-33/p88 @b9c4a242 merges clean (10 ahead, 0 conflicts), reports/tasks/p88.md + done/p88 @9aed765c; 66 originals verified, 57 compared = 4 UI_NEAR_MATCH / 53 UI_RESIDUAL / 0 full-frame PASS (no live 3D/movie background in standalone host), 124 UI tests; residual blockers U+00D7 atlas/WB_Setting overlay/disabled-title/version. Does NOT close B03/B04/B15 (p89 original goldens remain gate=false).

### p90 — REMAINING

- Baseline (INCOMPLETE): owner report reports/tasks/p90.md missing on branch; contract check failed: report documents strict scan (regex='(?i)(strict|no[_-]?placeholder)'); contract check failed: report documents before/after findings (regex='(?i)(before|after|findings)')
- Owner ref: `refs/remotes/origin/agent-12/p90` head `15c9459ad55e`
- Merge vs base: clean=True conflicts=0
- Divergence: merge-base `44401792` divergent=True ahead=6 behind=2; branch changes vs merge-base A=14 M=87 D=4; base paths missing in branch tree=7; branch itself deletes files
- Evidence probes: gate 0/4 pass, caveat 0/0 pass
- Failing evidence probes:
  - [GATE] p90 report valid: reports/tasks/p90.md missing on 15c9459ad55e170e7e3a9649c23bbb14205fed41
  - [GATE] done/p90 marker: refs/remotes/origin/done/p90 absent
  - [GATE] report documents strict scan: reports/tasks/p90.md missing
  - [GATE] report documents before/after findings: reports/tasks/p90.md missing
- Resolution: agent-12/p90 @15c9459a merges clean (6 ahead) but has no reports/tasks/p90.md and no done/p90; owner follow-up on regressed UI/runtime ctest expectations pending.

### p28 — UPSTREAM_EVIDENCE_READY

- Baseline (CONFLICT): merge conflict with base (17 paths)
- Owner ref: `refs/remotes/origin/agent-13/p28` head `5b7ab1b07b5f`
- Merge vs base: clean=False conflicts=17 `docs/parity.md, docs/ps4/device_run_checklist.md, docs/ps4/device_testing.md, docs/ps4/packaging.md, docs/ps4/runtime_entry.md, scripts/ps4/ci/build-ps4-full-package.sh, scripts/ps4/ci/build-ps4-gnm.sh, scripts/ps4/package_full.py, src/core/cli.cpp, src/ps4_app/CMakeLists.txt, src/ps4_app/ps4_runtime_ports.cpp, src/render/ps4/ps4_video_smoke_main.cpp, src/runtime/runtime_app.cpp, tests/render/CMakeLists.txt, tools/ci/host_test_inventory.py, tools/ci/validate_repo.py, tools/rev/capture/run_in_session.ps1`
- Divergence: merge-base `b4cdd43c` divergent=True ahead=3 behind=184; branch changes vs merge-base A=435 M=116 D=0; base paths missing in branch tree=680
- Evidence probes: gate 8/8 pass, caveat 0/0 pass
- Resolution: Do NOT merge 5b7ab1b0 wholesale: divergent from old main (17 conflicts; branch tree predates 182 base commits and lacks 677 base paths). Additive path: p91 @6d4211a already carries runtime_engine.{h,cpp} + tests on p95 base (clean); cherry-pick reports/tasks/p28.md + tools/ps4/p28/* + GNM-ON scripts as needed.

### p91 — READY_TO_MERGE

- Baseline (MISSING): no owner branch agent-N/p91 on origin
- Owner ref: `refs/remotes/origin/agent-23/p91` head `6d4211a677f8`
- Merge vs base: clean=True conflicts=0
- Divergence: merge-base `44401792` divergent=True ahead=3 behind=2; branch changes vs merge-base A=13 M=5 D=0; base paths missing in branch tree=3
- Evidence probes: gate 9/9 pass, caveat 0/0 pass
- Resolution: READY_DONE: clean merge (3 ahead, 0 conflicts), report 10,218 B + done/p91; ps4_entry.cpp wires RuntimeEngine, runtime_entry_v2.md present, engine hashes match p28 pinned values.

### p92 — UPSTREAM_EVIDENCE_READY

- Baseline (MISSING): no owner branch agent-N/p92 on origin
- Owner ref: `refs/remotes/origin/agent-48/p92` head `078516f5b2bb`
- Merge vs base: clean=False conflicts=18 `docs/parity.md, docs/ps4/device_run_checklist.md, docs/ps4/device_testing.md, docs/ps4/packaging.md, docs/ps4/runtime_entry.md, scripts/ps4/ci/build-ps4-full-package.sh, scripts/ps4/ci/build-ps4-gnm.sh, scripts/ps4/package_full.py, src/core/cli.cpp, src/ps4_app/CMakeLists.txt, src/ps4_app/ps4_entry.cpp, src/ps4_app/ps4_runtime_ports.cpp, src/render/ps4/ps4_video_smoke_main.cpp, src/runtime/runtime_app.cpp, tests/render/CMakeLists.txt, tools/ci/host_test_inventory.py, tools/ci/validate_repo.py, tools/rev/capture/run_in_session.ps1`
- Divergence: merge-base `b4cdd43c` divergent=True ahead=6 behind=184; branch changes vs merge-base A=463 M=116 D=0; base paths missing in branch tree=680
- Evidence probes: gate 20/20 pass, caveat 0/0 pass
- Resolution: Do NOT merge 078516f5 wholesale: p28-chain branch divergent from old main (18 conflicts; lacks 677 base paths). ELF d6942f9a (7,950,664 B) is verified via evidence (build-info GNM ON/opengnm, SHA256SUMS CRLF-aware, 7-shader manifest, audits 10/10+7/7+5/5+verify 22/22, p91 verifier 19/19, ctest 165/165); p92 report is PENDING on PS4 hardware. Caveat: ELF was built from the p28 chain (old data/config). Integration branches: agent-54/help-p92 @b19544d5 and agent-45/help-p92 @e114d4ce both build GNM-ON ELF 931aa31a (8,424,032 B, 7 shaders); a51 integration @ef7b95f + input_flow patch builds be81fbd2 (8,424,520 B) but a54/a16 flag ef7b95f is missing 5 p28 GNM files (a16 rebuilt identical be81fbd2 after adding them). Candidate needs the full GNM tree + input-driven runtime_entry_flow + evidence, not the divergent owner chain.

### p93 — REMAINING

- Baseline (CONFLICT): merge conflict with base (1 paths); owner report reports/tasks/p93.md missing on branch; contract check failed: report documents PKG v2.1 (regex='(?i)v2\\.1'); contract check failed: report contains a new artifact sha256 (not v2.0 pkg/p21 elf) (new_sha256_found=0)
- Owner ref: `refs/remotes/origin/agent-51/p93` head `a8fc9f2a99a2`
- Merge vs base: clean=False conflicts=1 `tools/ci/validate_repo.py`
- Divergence: merge-base `1297c60f` divergent=True ahead=3 behind=180; branch changes vs merge-base A=38 M=7 D=0; base paths missing in branch tree=1006
- Evidence probes: gate 4/9 pass, caveat 0/1 pass
- Failing evidence probes:
  - [GATE] p93 report valid: reports/tasks/p93.md missing on a8fc9f2a99a2a44a6eb0f12235395ec40e551abf
  - [GATE] done/p93 marker: refs/remotes/origin/done/p93 absent
  - [GATE] release tag ps4-fake-pkg-v2.1 published: tag ps4-fake-pkg-v2.1 present=False sha=-
  - [CAVEAT] v2.1 ELF equals p92 pinned d6942f9a (divergence check): regex='^elf_sha256=d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35$' matched=False
  - [GATE] report documents PKG v2.1: reports/tasks/p93.md missing
  - [GATE] report contains a new artifact sha256 (not v2.0 pkg/p21 elf): reports/tasks/p93.md missing
- Resolution: agent-51/p93 @a8fc9f2a: 1 conflict (tools/ci/validate_repo.py); v2.1 evidence committed (reports/evidence/p93/release_metadata: PKG 2,578,644,992 B sha256 50899a05..., ELF be81fbd2 8,424,520 B; verify_p30_release_v21_artifact.json verdict PASS with pkg_validate 28/0 + pkg_extract 108/108) but NO reports/tasks/p93.md, NO done/p93, NO ps4-fake-pkg-v2.1 tag or GitHub release; ELF be81fbd2 != p92 d6942f9a (divergence caveat); committed release_metadata/build-info.txt (2547 B) differs from the SHA256SUMS-pinned release copy (21026ceb..., 2575 B) and package-report.json + pkg parts are not committed. Final PKG v2.1 publication still required.

### p94 — UPSTREAM_EVIDENCE_READY

- Baseline (CONFLICT): merge conflict with base (11 paths)
- Owner ref: `refs/remotes/origin/agent-35/p94` head `b4b9ec562438`
- Merge vs base: clean=False conflicts=11 `README.md, docs/RELEASE_GAPS.md, docs/RELEASE_NOTES.md, docs/project_status.md, docs/ps4/packaging.md, docs/ps4/real_port_plan.md, docs/ps4/release_signoff.md, docs/ps4/runtime_constraints.md, tools/ci/test_audit_repo.py, tools/ps4/release_gate/audit_p85_blockers_agent25.py, tools/ps4/release_gate/test_audit_p85_blockers_agent25.py`
- Divergence: merge-base `1297c60f` divergent=True ahead=3 behind=180; branch changes vs merge-base A=61 M=17 D=0; base paths missing in branch tree=975
- Evidence probes: gate 5/5 pass, caveat 0/2 pass
- Failing evidence probes:
  - [CAVEAT] no stale host_build_tests.json citation in project_status.md: regex='host_build_tests\\.json' hits at lines=[449]
  - [CAVEAT] no stale host_build_tests.json citation in RELEASE_NOTES.md: regex='host_build_tests\\.json' hits at lines=[311]
- Resolution: Merge agent-35/p94 @b4b9ec56 resolving 11 docs/tools conflicts; report 24,193 B + done/p94; fix the 2 stale host_build_tests.json citations flagged by a47 (docs/project_status.md:449, docs/RELEASE_NOTES.md:311) before merge.

### p95 — REMAINING

- Baseline (MISSING): no owner branch agent-N/p95 on origin
- Owner ref: `refs/remotes/origin/agent-2/p95` head `6d4211a677f8`
- Merge vs base: clean=True conflicts=0
- Divergence: merge-base `44401792` divergent=True ahead=3 behind=2; branch changes vs merge-base A=13 M=5 D=0; base paths missing in branch tree=3
- Evidence probes: gate 1/4 pass, caveat 0/0 pass
- Failing evidence probes:
  - [GATE] p95 report valid: reports/tasks/p95.md missing on 6d4211a677f80b335d576c0be6a12a5e36df1bd3
  - [GATE] done/p95 marker: refs/remotes/origin/done/p95 absent
  - [GATE] report states truthful gate verdict: reports/tasks/p95.md missing
- Resolution: Owner agent-2/p95 now pushed @6d4211a6 = candidate 44401792 + p91 only (3 ahead, clean merge); no reports/tasks/p95.md, no done/p95, no merged p86/p16/p90/p92/p93/p94/p88/p87/p20; candidate still carries the stale p85 evidence bundle (freshness fail) and 15 BLOCKED blockers. Push merged candidate + report and rerun preflight + this map.

## p93 final PKG v2.1

- Tag `ps4-fake-pkg-v2.1`: state **absent**
- GitHub release lookup: http=404 state=absent
- Final PKG v2.1 published: **False**

## p85 15-blocker closure re-audit (refreshed preflight)

- Gate closure: **0/15 closed**; fresh evidence ok=False; live release_gate rc=2 status=BLOCKED blockers=15; strict rc=1
- Truthful verdict: **BLOCKED**; release_ready_claim_valid=False; truthfulness violations=[]
- Upstream evidence readiness (informational, NOT closure): 4/15 ready ids=['B06', 'B07', 'B08', 'B09']

| id | component | upstream slices | upstream evidence ready | missing facts | gate closure |
| --- | --- | --- | --- | --- | --- |
| B01 | release_artifacts | p92, p93 | False | p93_pkg_published | **REMAINING** |
| B02 | release_artifacts | - | False | console_12_pass | **REMAINING** |
| B03 | parity_original | p89 | False | p89_original_gate_true | **REMAINING** |
| B04 | parity_original | p89 | False | p89_original_gate_true | **REMAINING** |
| B05 | no_placeholder | p90 | False | p90_ready, strict_live_rc_zero | **REMAINING** |
| B06 | p28_runtime | p28 | True | - | **REMAINING** |
| B07 | p28_runtime | p91, p92 | True | - | **REMAINING** |
| B08 | p28_runtime | p28, p91 | True | - | **REMAINING** |
| B09 | p28_runtime | p28, p91 | True | - | **REMAINING** |
| B10 | p30_release | p92, p93 | False | p93_pkg_published | **REMAINING** |
| B11 | p30_release | p30 | False | p30_in_main | **REMAINING** |
| B12 | docs_claims | - | False | console_12_pass | **REMAINING** |
| B13 | docs_claims | p95 | False | candidate_on_main | **REMAINING** |
| B14 | docs_claims | p94 | False | p94_docs_ready | **REMAINING** |
| B15 | docs_claims | p89, p90 | False | p89_original_gate_true, strict_live_rc_zero | **REMAINING** |

## Facts

- `p92_elf_verified` = True
- `p92_audit_pass` = True
- `p93_pkg_published` = False
- `console_12_pass` = False
- `p89_tool_present` = True
- `p89_original_gate_true` = False
- `p90_ready` = False
- `strict_live_rc_zero` = False
- `p28_report_done` = True
- `p91_entry_wired` = True
- `p30_in_main` = False
- `candidate_on_main` = False
- `p94_docs_ready` = False
- `p88_full_frame_pass` = False

