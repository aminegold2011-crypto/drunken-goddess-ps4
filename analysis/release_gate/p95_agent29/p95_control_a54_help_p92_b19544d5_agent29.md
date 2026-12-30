# p95 agent-29 slice-wiring + gate truthfulness audit

- Schema: `dgps4.p95.slice-wiring-audit.agent29.v1`
- Generated: `2026-12-30T18:47:01Z`
- Candidate: `origin/agent-54/help-p92` @ `b19544d57bb2d16c6a4139027da0525b5e164188`
- **Truthful recommendation: `BLOCKED`** (release_ready=False, blockers closed 3/15)

## Blocking reasons

- no live release_gate rerun supplied (--run-live); committed bundle is not a valid signoff
- committed verdict is not a valid RELEASE_READY (stale p85 BLOCKED bundle)
- p86 scoring slice not fully integrated (state=NOT_INTEGRATED)
- ps4 entry flow mode=AUTO_FLOW (must be INPUT_DRIVEN)
- committed bundle tree.head does not match candidate head
- committed bundle reuses pinned p85 evidence
- p85 blocker closure 3/15 (remaining: ['B01', 'B02', 'B03', 'B04', 'B05', 'B06', 'B10', 'B11', 'B12', 'B13', 'B14', 'B15'])

## p86 scoring slice

- State: **NOT_INTEGRATED** (slice commit `3249452b2fa56f4ab10db2e13459453a72c566f4`, 0/18 slice blobs identical)
- conformance test present: False (0 B); p86 report present: False (0 B)
- r15 trace sha256: candidate `a35f11a6c4eda1093f29caec92ab865bfd34279c0674796f35cc01bec5715adb` vs p86 `6100d6d0c920eed9bab6f8609f7510b27f18146237ee8326ca44c5e3a7d80131` (match=False, lines=551)

| semantic check | pass | reason |
| --- | --- | --- |
| p86_no_synthetic_coin_hook | False | forbidden pattern present: victory_coin_reward\s*=\s*\[ |
| p86_scoring_h_recovered_facade | False | forbidden pattern present: clean-room scoring; required token missing: recovered scoring |
| p86_scoring_cpp_p07_addresses | False | forbidden pattern present: clean-room; required token missing: 0x144e0a7b0 |
| p86_scoring_ui_recovered_bindings | False | required token missing: kChoiceDefaultUseMoneyCount |

### Slice blob matrix

| path | state | candidate sha256 | p86 sha256 |
| --- | --- | --- | --- |
| analysis/gameplay/r15_full_round_trace.txt | PRE_P86_BASE | a35f11a6c4ed | 6100d6d0c920 |
| docs/gameplay/session_controller.md | DIFFERS | b2cd25bc2725 | e1e0fe219cd7 |
| reports/helpers/p86-agent-29.md | MISSING |  | 01bf3fc2ddfb |
| reports/tasks/p86.md | MISSING |  | 80ac03a84df4 |
| src/gameplay/main_game_session.cpp | DIFFERS | 716351f080b9 | 28f46f4fbf49 |
| src/gameplay/main_game_session.h | DIFFERS | e1f92301ddcc | 968563140f0d |
| src/gameplay/scoring.cpp | PRE_P86_BASE | 4be5debbdea4 | 80140c59a962 |
| src/gameplay/scoring.h | PRE_P86_BASE | e261737f3047 | c1fb02afaf4d |
| src/scoring_ui/scoring_ui.cpp | PRE_P86_BASE | 74b0f7d42990 | c25bc12b6156 |
| src/scoring_ui/scoring_ui.h | PRE_P86_BASE | 76293fac490b | a9cff3e5bbd9 |
| tests/gameplay/test_main_game_session_results.cpp | DIFFERS | 08682ea36468 | 21100387b333 |
| tests/gameplay/test_main_game_session_scenario.cpp | DIFFERS | b90be8081eca | 31f7d8d25eef |
| tests/gameplay/test_p16_agent45_signed_number.py | DIFFERS | 8f0a7236261c | 517d49d65bf1 |
| tests/gameplay/test_scoring.cpp | PRE_P86_BASE | 40d06bd89b32 | b787f5dfed74 |
| tests/scoring_ui/CMakeLists.txt | PRE_P86_BASE | e896461b85c9 | 05f31a950b46 |
| tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp | MISSING |  | 24a8510af505 |
| tests/scoring_ui/test_scoring_ui.cpp | DIFFERS | 401ea77ce21d | e4279e9d3f61 |
| tools/gameplay/p16_agent5_scoring_conformance.py | PRE_P86_BASE | 568465510c73 | d9296eece5d8 |

## p91/p92 PS4 entry + session wiring

- Runtime files present: True
- Flow mode: **AUTO_FLOW** (runtime_engine_wired=True, unconditional_auto_advance=True, entry_dispatches_input=False, router_just_pressed=False)
- p29 markers preserved: True (entry={'device_markers_include': True, 'console_commands_cli': True, 'simulate_fatal': True}, frame_step={'ports_header_frame_step': True, 'ports_header_stepFrame': True, 'entry_sets_frame_step': True})
- p28 modules: {'RuntimeStateTelemetry': True, 'bcs_runtime': True, 'scene3d': True, 'bcs_save': True}
- GNM scene3d files: {'src/render/ps4/gnm_scene3d.cpp': True, 'src/render/ps4/gnm_scene3d.h': True, 'src/render/ps4/gnm_scene3d_ps4.cpp': True, 'src/render/ps4/gnm_scene3d_ps4.h': True, 'src/render/ps4/shaders/dg_scene3d.vert.glsl': True, 'src/render/ps4/shaders/dg_scene3d.frag.glsl': True}
- reports present: {'p28': False, 'p91': True, 'p92': False}
- p92 ELF `d6942f9a...` anchor hits: 0 ()
- WARNING: ps4_entry uses automatic per-frame flow advancement with no input edge (p91 RecoveredFlowDriver); a59/a92 flag this as not player-controlled flow

## Committed gate bundle truthfulness

- classification: **TRUTHFUL_BLOCKED** (status=BLOCKED, exit_code=2, blockers=15)
- verdict tree.head: `df88f5dd0d5d06f03e421d0278679261cf76d727` vs candidate `b19544d57bb2d16c6a4139027da0525b5e164188` (fresh=False)
- pinned p85 evidence reuse: True ['final_verdict.json', 'final/components.json', 'final/evidence_manifest.json']
- bundle hashes: verdict `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`; components `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`; manifest `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`
- false positive release claims in docs: 0
- p94 report present: False
- issue: committed bundle reuses pinned p85 evidence: ['final_verdict.json', 'final/components.json', 'final/evidence_manifest.json']
- issue: verdict tree.head df88f5dd0d5d06f03e421d0278679261cf76d727 != candidate head b19544d57bb2d16c6a4139027da0525b5e164188
- issue: reports/tasks/p94.md absent (p94 docs/claims reconciliation not merged)

## p85 15-blocker closure table

| id | component | gate status | closure | evidence |
| --- | --- | --- | --- | --- |
| B01 | release_artifacts | BLOCKED | REMAINING | no v2.1 repack evidence in candidate tree; release_artifacts=BLOCKED |
| B02 | release_artifacts | BLOCKED | REMAINING | console gates pass=0 pending=12 fail=0 run_dir_verified=False |
| B03 | parity_original | BLOCKED | REMAINING | no original golden manifest/frame pairs in candidate tree |
| B04 | parity_original | BLOCKED | PARTIAL | p14 parity tool files (tools/parity/{diff,capture}.py) present, but parity_original=BLOCKED |
| B05 | no_placeholder | FAIL | REMAINING | no live strict scan; committed evidence still records 44 blocker + 41 warning findings (stale p85 bundle) |
| B06 | p28_runtime | BLOCKED | REMAINING | reports/tasks/p28.md absent from candidate tree |
| B07 | p28_runtime | BLOCKED | CLOSED | ps4_entry wires RuntimeEngine + host flow tests present; caveat: flow mode=AUTO_FLOW (auto-advance without input edge - p92 input router required for real player-controlled flow before signoff) |
| B08 | p28_runtime | BLOCKED | CLOSED | all p28 modules present: RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save |
| B09 | p28_runtime | BLOCKED | CLOSED | runtime_engine.{h,cpp}, docs/ps4/runtime_entry_v2.md and host real-flow tests present |
| B10 | p30_release | BLOCKED | REMAINING | no v2.1 repack evidence; p30_release=BLOCKED |
| B11 | p30_release | BLOCKED | PARTIAL | p30 report/scripts present on candidate branch, but unmerged into origin/main and p30_release=BLOCKED |
| B12 | docs_claims | BLOCKED | REMAINING | console gates pass=0/12, docs_claims=BLOCKED |
| B13 | docs_claims | BLOCKED | REMAINING | reports/tasks/p94.md absent; canonical docs reconciliation not merged |
| B14 | docs_claims | BLOCKED | REMAINING | p94 reconciliation absent; 66-item dispositions not reconciled on candidate |
| B15 | docs_claims | BLOCKED | REMAINING | parity_original=BLOCKED, live strict rc=None findings=None |
