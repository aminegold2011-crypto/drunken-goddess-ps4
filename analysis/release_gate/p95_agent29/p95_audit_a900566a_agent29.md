# p95 agent-29 slice-wiring + gate truthfulness audit

- Schema: `dgps4.p95.slice-wiring-audit.agent29.v1`
- Generated: `2027-01-01T00:04:18Z`
- Candidate: `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b`
- **Truthful recommendation: `BLOCKED`** (release_ready=False, blockers closed 5/15)

## Blocking reasons

- live release_gate exit=2 (must be 0)
- live release_gate verdict=TRUTHFUL_BLOCKED
- committed bundle tree.head does not match candidate head
- committed bundle reuses pinned p85 evidence
- p85 blocker closure 5/15 (remaining: ['B01', 'B02', 'B03', 'B04', 'B10', 'B11', 'B12', 'B13', 'B14', 'B15'])

## p86 scoring slice

- State: **INTEGRATED** (slice commit `3249452b2fa56f4ab10db2e13459453a72c566f4`, 12/18 slice blobs identical)
- conformance test present: True (41451 B); p86 report present: True (9967 B)
- r15 trace sha256: candidate `6100d6d0c920eed9bab6f8609f7510b27f18146237ee8326ca44c5e3a7d80131` vs p86 `6100d6d0c920eed9bab6f8609f7510b27f18146237ee8326ca44c5e3a7d80131` (match=True, lines=551)

| semantic check | pass | reason |
| --- | --- | --- |
| p86_no_synthetic_coin_hook | True | ok |
| p86_scoring_h_recovered_facade | True | ok |
| p86_scoring_cpp_p07_addresses | True | ok |
| p86_scoring_ui_recovered_bindings | True | ok |

### Slice blob matrix

| path | state | candidate sha256 | p86 sha256 |
| --- | --- | --- | --- |
| analysis/gameplay/r15_full_round_trace.txt | IDENTICAL_TO_P86 | 6100d6d0c920 | 6100d6d0c920 |
| docs/gameplay/session_controller.md | DIFFERS | cbe131522777 | e1e0fe219cd7 |
| reports/helpers/p86-agent-29.md | IDENTICAL_TO_P86 | 01bf3fc2ddfb | 01bf3fc2ddfb |
| reports/tasks/p86.md | IDENTICAL_TO_P86 | 80ac03a84df4 | 80ac03a84df4 |
| src/gameplay/main_game_session.cpp | DIFFERS | 78f879967010 | 28f46f4fbf49 |
| src/gameplay/main_game_session.h | DIFFERS | 39841838ab5f | 968563140f0d |
| src/gameplay/scoring.cpp | IDENTICAL_TO_P86 | 80140c59a962 | 80140c59a962 |
| src/gameplay/scoring.h | IDENTICAL_TO_P86 | c1fb02afaf4d | c1fb02afaf4d |
| src/scoring_ui/scoring_ui.cpp | IDENTICAL_TO_P86 | c25bc12b6156 | c25bc12b6156 |
| src/scoring_ui/scoring_ui.h | IDENTICAL_TO_P86 | a9cff3e5bbd9 | a9cff3e5bbd9 |
| tests/gameplay/test_main_game_session_results.cpp | DIFFERS | 757df01839b3 | 21100387b333 |
| tests/gameplay/test_main_game_session_scenario.cpp | DIFFERS | 435f374ed90a | 31f7d8d25eef |
| tests/gameplay/test_p16_agent45_signed_number.py | IDENTICAL_TO_P86 | 517d49d65bf1 | 517d49d65bf1 |
| tests/gameplay/test_scoring.cpp | IDENTICAL_TO_P86 | b787f5dfed74 | b787f5dfed74 |
| tests/scoring_ui/CMakeLists.txt | IDENTICAL_TO_P86 | 05f31a950b46 | 05f31a950b46 |
| tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp | IDENTICAL_TO_P86 | 24a8510af505 | 24a8510af505 |
| tests/scoring_ui/test_scoring_ui.cpp | DIFFERS | a6dcb14c71a9 | e4279e9d3f61 |
| tools/gameplay/p16_agent5_scoring_conformance.py | IDENTICAL_TO_P86 | d9296eece5d8 | d9296eece5d8 |

## p91/p92 PS4 entry + session wiring

- Runtime files present: True
- Flow mode: **INPUT_DRIVEN** (runtime_engine_wired=True, unconditional_auto_advance=False, entry_dispatches_input=True, router_just_pressed=True)
- p29 markers preserved: True (entry={'device_markers_include': True, 'console_commands_cli': True, 'simulate_fatal': True}, frame_step={'ports_header_frame_step': True, 'ports_header_stepFrame': True, 'entry_sets_frame_step': True})
- p28 modules: {'RuntimeStateTelemetry': True, 'bcs_runtime': True, 'scene3d': True, 'bcs_save': True}
- GNM scene3d files: {'src/render/ps4/gnm_scene3d.cpp': True, 'src/render/ps4/gnm_scene3d.h': True, 'src/render/ps4/gnm_scene3d_ps4.cpp': True, 'src/render/ps4/gnm_scene3d_ps4.h': True, 'src/render/ps4/shaders/dg_scene3d.vert.glsl': True, 'src/render/ps4/shaders/dg_scene3d.frag.glsl': True}
- reports present: {'p28': True, 'p91': True, 'p92': True}
- p92 ELF `d6942f9a...` anchor hits: 3 (reports/evidence/p92/SHA256SUMS.txt, reports/evidence/p92/build-info.txt, reports/tasks/p92.md)

## Committed gate bundle truthfulness

- classification: **TRUTHFUL_BLOCKED** (status=BLOCKED, exit_code=2, blockers=15)
- verdict tree.head: `df88f5dd0d5d06f03e421d0278679261cf76d727` vs candidate `a900566a502579624460917ada274978ec62195b` (fresh=False)
- pinned p85 evidence reuse: True ['final_verdict.json', 'final/components.json', 'final/evidence_manifest.json']
- bundle hashes: verdict `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`; components `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`; manifest `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`
- false positive release claims in docs: 0
- p94 report present: True
- issue: committed bundle reuses pinned p85 evidence: ['final_verdict.json', 'final/components.json', 'final/evidence_manifest.json']
- issue: verdict tree.head df88f5dd0d5d06f03e421d0278679261cf76d727 != candidate head a900566a502579624460917ada274978ec62195b

## Live gate reruns (candidate worktree)

- release_gate.py: rc=2 status=BLOCKED exit_code=2 blockers=15 classification=TRUTHFUL_BLOCKED tree.head=a900566a502579624460917ada274978ec62195b
  - [release_artifacts] published PKG v2 embeds p21 GNM-ON ELF 796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c (4,212,768 B) with zero p29 device-marker emitters and no p28 runtime: v2.1 repack required
  - [release_artifacts] 0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run)
  - [parity_original] 0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass
  - [parity_original] p14 parity tool not merged into candidate tree; original game cache not present on this host
  - [no_placeholder] 44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules triggered)
  - [p28_runtime] origin/agent-13/p28 @ 20ad5406c6 is WIP with no reports/tasks/p28.md
  - [p28_runtime] ps4_entry.cpp on owner branch does not wire RuntimeEngine / real-flow host driver; entry audit remains 2/10 source (boot/gameplay/ui/story_event real-flow symbols missing)
  - [p28_runtime] p28 recovered runtime modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) are on owner branch only and absent from the p85 candidate tree
  - [p28_runtime] no runtime_engine.* or docs/ps4/runtime_entry_v2.md on owner branch; agent-9 host test exists only on agent-9/help-p28 and is not integrated
  - [p30_release] v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF 796913c1)
  - [p30_release] agent-4/p30 @75e5882 unmerged into main 4d32e97
  - [docs_claims] 0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence
  - [docs_claims] canonical docs/register reconciliation is branch-local; origin/main 4d32e97 (b4cdd43c + 2 fleet doc commits) retains stale wave-4 claims
  - [docs_claims] 66-items dispositions: 37 partially addressed, 7 still open, 9 resolved on branch only, 6 hardware pending
  - [docs_claims] wave-5 parity vs original and no-placeholder criteria unmet
- check_wave5_no_placeholders.py --strict: rc=0 summary={'strict': True, 'status': 'PASS', 'rules': 10, 'rules_triggered': 0, 'blockers': 0, 'warnings': 0, 'findings': 0, 'files_scanned': 290}
- release_truth_gate.py: rc=3 headline=RELEASE_TRUTH_GATE PENDING exit=3 PENDING: 12 gate(s) documented PENDING, 0 verified PASS; truthful, not release-signed-off
- verify_p30_release.py --reference-dir analysis/bundle_v2: rc=0 [p30-verify] PASS mode=reference checks=37/37 failed=0 errors=0 warnings=0
- worktree: `C:\Users\RDP\AppData\Local\Temp\opencode\p95cand_a900566a`

## p85 15-blocker closure table

| id | component | gate status | closure | evidence |
| --- | --- | --- | --- | --- |
| B01 | release_artifacts | BLOCKED | PARTIAL | candidate references v2.1 / p92 ELF d6942f9a, but fresh gate release_artifacts=BLOCKED (live_release_gate); published remote tag cannot be verified offline |
| B02 | release_artifacts | BLOCKED | REMAINING | console gates pass=0 pending=12 fail=0 run_dir_verified=False |
| B03 | parity_original | BLOCKED | PARTIAL | original goldens manifest present in tree, but parity_original=BLOCKED: port-vs-original diffs 0/12 per p89 audits |
| B04 | parity_original | BLOCKED | PARTIAL | p14 parity tool files (tools/parity/{diff,capture}.py) present, but parity_original=BLOCKED |
| B05 | no_placeholder | FAIL | CLOSED | live strict scan rc=0 findings=0 files=290 |
| B06 | p28_runtime | BLOCKED | CLOSED | reports/tasks/p28.md present in candidate tree |
| B07 | p28_runtime | BLOCKED | CLOSED | ps4_entry wires RuntimeEngine with input-driven runtime_entry_flow (just_pressed dispatch) and host flow tests present |
| B08 | p28_runtime | BLOCKED | CLOSED | all p28 modules present: RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save |
| B09 | p28_runtime | BLOCKED | CLOSED | runtime_engine.{h,cpp}, docs/ps4/runtime_entry_v2.md and host real-flow tests present |
| B10 | p30_release | BLOCKED | PARTIAL | candidate has v2.1/p92 ELF evidence references; p30_release=BLOCKED (live_release_gate) |
| B11 | p30_release | BLOCKED | PARTIAL | p30 report/scripts present on candidate branch, but unmerged into origin/main and p30_release=BLOCKED |
| B12 | docs_claims | BLOCKED | REMAINING | console gates pass=0/12, docs_claims=BLOCKED |
| B13 | docs_claims | BLOCKED | PARTIAL | reports/tasks/p94.md present on candidate tree, but docs_claims=BLOCKED (live_release_gate) |
| B14 | docs_claims | BLOCKED | PARTIAL | p94 docs reconciliation present; docs_claims=BLOCKED (live_release_gate) |
| B15 | docs_claims | BLOCKED | REMAINING | parity_original=BLOCKED, live strict rc=0 findings=0 |
