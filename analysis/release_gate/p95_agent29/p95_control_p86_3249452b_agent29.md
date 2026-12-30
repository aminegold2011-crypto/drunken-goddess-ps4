# p95 agent-29 slice-wiring + gate truthfulness audit

- Schema: `dgps4.p95.slice-wiring-audit.agent29.v1`
- Generated: `2026-12-30T18:46:50Z`
- Candidate: `origin/agent-5/p86` @ `3249452b2fa56f4ab10db2e13459453a72c566f4`
- **Truthful recommendation: `BLOCKED`** (release_ready=False, blockers closed 0/15)

## Blocking reasons

- no live release_gate rerun supplied (--run-live); committed bundle is not a valid signoff
- committed verdict is not a valid RELEASE_READY (stale p85 BLOCKED bundle)
- ps4 entry flow mode=UNWIRED (must be INPUT_DRIVEN)
- p29 device markers / frame_step hooks not preserved in candidate tree
- p28/p91 runtime engine files incomplete
- committed bundle tree.head does not match candidate head
- p85 blocker closure 0/15 (remaining: ['B01', 'B02', 'B03', 'B04', 'B05', 'B06', 'B07', 'B08', 'B09', 'B10', 'B11', 'B12', 'B13', 'B14', 'B15'])

## p86 scoring slice

- State: **INTEGRATED** (slice commit `3249452b2fa56f4ab10db2e13459453a72c566f4`, 18/18 slice blobs identical)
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
| docs/gameplay/session_controller.md | IDENTICAL_TO_P86 | e1e0fe219cd7 | e1e0fe219cd7 |
| reports/helpers/p86-agent-29.md | IDENTICAL_TO_P86 | 01bf3fc2ddfb | 01bf3fc2ddfb |
| reports/tasks/p86.md | IDENTICAL_TO_P86 | 80ac03a84df4 | 80ac03a84df4 |
| src/gameplay/main_game_session.cpp | IDENTICAL_TO_P86 | 28f46f4fbf49 | 28f46f4fbf49 |
| src/gameplay/main_game_session.h | IDENTICAL_TO_P86 | 968563140f0d | 968563140f0d |
| src/gameplay/scoring.cpp | IDENTICAL_TO_P86 | 80140c59a962 | 80140c59a962 |
| src/gameplay/scoring.h | IDENTICAL_TO_P86 | c1fb02afaf4d | c1fb02afaf4d |
| src/scoring_ui/scoring_ui.cpp | IDENTICAL_TO_P86 | c25bc12b6156 | c25bc12b6156 |
| src/scoring_ui/scoring_ui.h | IDENTICAL_TO_P86 | a9cff3e5bbd9 | a9cff3e5bbd9 |
| tests/gameplay/test_main_game_session_results.cpp | IDENTICAL_TO_P86 | 21100387b333 | 21100387b333 |
| tests/gameplay/test_main_game_session_scenario.cpp | IDENTICAL_TO_P86 | 31f7d8d25eef | 31f7d8d25eef |
| tests/gameplay/test_p16_agent45_signed_number.py | IDENTICAL_TO_P86 | 517d49d65bf1 | 517d49d65bf1 |
| tests/gameplay/test_scoring.cpp | IDENTICAL_TO_P86 | b787f5dfed74 | b787f5dfed74 |
| tests/scoring_ui/CMakeLists.txt | IDENTICAL_TO_P86 | 05f31a950b46 | 05f31a950b46 |
| tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp | IDENTICAL_TO_P86 | 24a8510af505 | 24a8510af505 |
| tests/scoring_ui/test_scoring_ui.cpp | IDENTICAL_TO_P86 | e4279e9d3f61 | e4279e9d3f61 |
| tools/gameplay/p16_agent5_scoring_conformance.py | IDENTICAL_TO_P86 | d9296eece5d8 | d9296eece5d8 |

## p91/p92 PS4 entry + session wiring

- Runtime files present: False
- Flow mode: **UNWIRED** (runtime_engine_wired=False, unconditional_auto_advance=False, entry_dispatches_input=False, router_just_pressed=False)
- p29 markers preserved: False (entry={'device_markers_include': False, 'console_commands_cli': False, 'simulate_fatal': False}, frame_step={'ports_header_frame_step': False, 'ports_header_stepFrame': True, 'entry_sets_frame_step': False})
- p28 modules: {'RuntimeStateTelemetry': False, 'bcs_runtime': False, 'scene3d': False, 'bcs_save': False}
- GNM scene3d files: {'src/render/ps4/gnm_scene3d.cpp': False, 'src/render/ps4/gnm_scene3d.h': False, 'src/render/ps4/gnm_scene3d_ps4.cpp': False, 'src/render/ps4/gnm_scene3d_ps4.h': False, 'src/render/ps4/shaders/dg_scene3d.vert.glsl': False, 'src/render/ps4/shaders/dg_scene3d.frag.glsl': False}
- reports present: {'p28': False, 'p91': False, 'p92': False}
- p92 ELF `d6942f9a...` anchor hits: 0 ()
- WARNING: candidate tree lacks p29 device_markers.*; merging a p92 branch cut from main b4cdd43c would regress p29 console-command/fatal markers
- WARNING: GNM 3D scene module (gnm_scene3d*) absent from candidate tree

## Committed gate bundle truthfulness

- classification: **MISSING_VERDICT** (status=None, exit_code=None, blockers=0)
- verdict tree.head: `None` vs candidate `3249452b2fa56f4ab10db2e13459453a72c566f4` (fresh=False)
- pinned p85 evidence reuse: False []
- bundle hashes: verdict `None`; components `None`; manifest `None`
- false positive release claims in docs: 0
- p94 report present: False
- issue: missing committed final_verdict.json
- issue: verdict tree.head None != candidate head 3249452b2fa56f4ab10db2e13459453a72c566f4
- issue: verdict not truthful: MISSING_VERDICT
- issue: reports/tasks/p94.md absent (p94 docs/claims reconciliation not merged)

## p85 15-blocker closure table

| id | component | gate status | closure | evidence |
| --- | --- | --- | --- | --- |
| B01 | release_artifacts | UNKNOWN | REMAINING | no v2.1 repack evidence in candidate tree; release_artifacts=UNKNOWN |
| B02 | release_artifacts | UNKNOWN | REMAINING | console gates pass=None pending=None fail=None run_dir_verified=None |
| B03 | parity_original | UNKNOWN | REMAINING | no original golden manifest/frame pairs in candidate tree |
| B04 | parity_original | UNKNOWN | REMAINING | tools/parity/{diff,capture}.py absent from candidate tree |
| B05 | no_placeholder | UNKNOWN | REMAINING | no live strict scan; committed evidence still records 44 blocker + 41 warning findings (stale p85 bundle) |
| B06 | p28_runtime | UNKNOWN | REMAINING | reports/tasks/p28.md absent from candidate tree |
| B07 | p28_runtime | UNKNOWN | REMAINING | ps4_entry does not wire RuntimeEngine |
| B08 | p28_runtime | UNKNOWN | REMAINING | no p28 runtime modules in candidate tree |
| B09 | p28_runtime | UNKNOWN | REMAINING | missing: ['runtime_engine.cpp', 'runtime_entry_v2.md', 'host_flow_tests'] |
| B10 | p30_release | UNKNOWN | REMAINING | no v2.1 repack evidence; p30_release=UNKNOWN |
| B11 | p30_release | UNKNOWN | REMAINING | p30 files absent from candidate/main |
| B12 | docs_claims | UNKNOWN | REMAINING | console gates pass=None/12, docs_claims=UNKNOWN |
| B13 | docs_claims | UNKNOWN | REMAINING | reports/tasks/p94.md absent; canonical docs reconciliation not merged |
| B14 | docs_claims | UNKNOWN | REMAINING | p94 reconciliation absent; 66-item dispositions not reconciled on candidate |
| B15 | docs_claims | UNKNOWN | REMAINING | parity_original=UNKNOWN, live strict rc=None findings=None |
