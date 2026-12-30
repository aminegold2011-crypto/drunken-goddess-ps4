# p95 agent-29 slice-wiring + gate truthfulness audit

- Schema: `dgps4.p95.slice-wiring-audit.agent29.v1`
- Generated: `2026-12-30T18:46:53Z`
- Candidate: `origin/agent-48/p92` @ `078516f5b2bb18b582b5f602115b110b82889f88`
- **Truthful recommendation: `BLOCKED`** (release_ready=False, blockers closed 1/15)

## Blocking reasons

- no live release_gate rerun supplied (--run-live); committed bundle is not a valid signoff
- committed verdict is not a valid RELEASE_READY (stale p85 BLOCKED bundle)
- p86 scoring slice not fully integrated (state=NOT_INTEGRATED)
- p29 device markers / frame_step hooks not preserved in candidate tree
- p28/p91 runtime engine files incomplete
- committed bundle tree.head does not match candidate head
- p85 blocker closure 1/15 (remaining: ['B01', 'B02', 'B03', 'B04', 'B05', 'B06', 'B07', 'B09', 'B10', 'B11', 'B12', 'B13', 'B14', 'B15'])

## p86 scoring slice

- State: **NOT_INTEGRATED** (slice commit `3249452b2fa56f4ab10db2e13459453a72c566f4`, 0/18 slice blobs identical)
- conformance test present: False (0 B); p86 report present: False (0 B)
- r15 trace sha256: candidate `8baf9e78cb7bc41d37952c941bef18e71cf0486fef365056543ba27476cce5aa` vs p86 `6100d6d0c920eed9bab6f8609f7510b27f18146237ee8326ca44c5e3a7d80131` (match=False, lines=551)

| semantic check | pass | reason |
| --- | --- | --- |
| p86_no_synthetic_coin_hook | False | forbidden pattern present: victory_coin_reward\s*=\s*\[ |
| p86_scoring_h_recovered_facade | False | forbidden pattern present: clean-room scoring; required token missing: scoring_recovered; required token missing: recovered scoring |
| p86_scoring_cpp_p07_addresses | False | forbidden pattern present: clean-room; required token missing: 0x144e0a7b0; required token missing: scoring_recovered.json |
| p86_scoring_ui_recovered_bindings | False | required token missing: kChoiceDefaultUseMoneyCount |

### Slice blob matrix

| path | state | candidate sha256 | p86 sha256 |
| --- | --- | --- | --- |
| analysis/gameplay/r15_full_round_trace.txt | DIFFERS | 8baf9e78cb7b | 6100d6d0c920 |
| docs/gameplay/session_controller.md | DIFFERS | 425e73d5d7cf | e1e0fe219cd7 |
| reports/helpers/p86-agent-29.md | MISSING |  | 01bf3fc2ddfb |
| reports/tasks/p86.md | MISSING |  | 80ac03a84df4 |
| src/gameplay/main_game_session.cpp | DIFFERS | be2770cec31b | 28f46f4fbf49 |
| src/gameplay/main_game_session.h | DIFFERS | 59f30923dfbf | 968563140f0d |
| src/gameplay/scoring.cpp | DIFFERS | 4857c6aec32a | 80140c59a962 |
| src/gameplay/scoring.h | DIFFERS | 5bb4f7cab5c5 | c1fb02afaf4d |
| src/scoring_ui/scoring_ui.cpp | DIFFERS | c85b18b3aa16 | c25bc12b6156 |
| src/scoring_ui/scoring_ui.h | DIFFERS | f98dd107159a | a9cff3e5bbd9 |
| tests/gameplay/test_main_game_session_results.cpp | DIFFERS | 93e794317497 | 21100387b333 |
| tests/gameplay/test_main_game_session_scenario.cpp | DIFFERS | 05effc02163b | 31f7d8d25eef |
| tests/gameplay/test_p16_agent45_signed_number.py | MISSING |  | 517d49d65bf1 |
| tests/gameplay/test_scoring.cpp | DIFFERS | 1d7f96dfe242 | b787f5dfed74 |
| tests/scoring_ui/CMakeLists.txt | DIFFERS | 8dae4fbb2c3e | 05f31a950b46 |
| tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp | MISSING |  | 24a8510af505 |
| tests/scoring_ui/test_scoring_ui.cpp | DIFFERS | 0ad6b96a667d | e4279e9d3f61 |
| tools/gameplay/p16_agent5_scoring_conformance.py | MISSING |  | d9296eece5d8 |

## p91/p92 PS4 entry + session wiring

- Runtime files present: False
- Flow mode: **INPUT_DRIVEN** (runtime_engine_wired=True, unconditional_auto_advance=False, entry_dispatches_input=True, router_just_pressed=True)
- p29 markers preserved: False (entry={'device_markers_include': False, 'console_commands_cli': False, 'simulate_fatal': False}, frame_step={'ports_header_frame_step': False, 'ports_header_stepFrame': True, 'entry_sets_frame_step': False})
- p28 modules: {'RuntimeStateTelemetry': True, 'bcs_runtime': True, 'scene3d': True, 'bcs_save': True}
- GNM scene3d files: {'src/render/ps4/gnm_scene3d.cpp': True, 'src/render/ps4/gnm_scene3d.h': True, 'src/render/ps4/gnm_scene3d_ps4.cpp': True, 'src/render/ps4/gnm_scene3d_ps4.h': True, 'src/render/ps4/shaders/dg_scene3d.vert.glsl': True, 'src/render/ps4/shaders/dg_scene3d.frag.glsl': True}
- reports present: {'p28': False, 'p91': False, 'p92': True}
- p92 ELF `d6942f9a...` anchor hits: 3 (reports/evidence/p92/SHA256SUMS.txt, reports/evidence/p92/build-info.txt, reports/tasks/p92.md)
- WARNING: candidate tree lacks p29 device_markers.*; merging a p92 branch cut from main b4cdd43c would regress p29 console-command/fatal markers

## Committed gate bundle truthfulness

- classification: **MISSING_VERDICT** (status=None, exit_code=None, blockers=0)
- verdict tree.head: `None` vs candidate `078516f5b2bb18b582b5f602115b110b82889f88` (fresh=False)
- pinned p85 evidence reuse: False []
- bundle hashes: verdict `None`; components `None`; manifest `None`
- false positive release claims in docs: 0
- p94 report present: False
- issue: missing committed final_verdict.json
- issue: verdict tree.head None != candidate head 078516f5b2bb18b582b5f602115b110b82889f88
- issue: verdict not truthful: MISSING_VERDICT
- issue: reports/tasks/p94.md absent (p94 docs/claims reconciliation not merged)

## p85 15-blocker closure table

| id | component | gate status | closure | evidence |
| --- | --- | --- | --- | --- |
| B01 | release_artifacts | UNKNOWN | PARTIAL | candidate references v2.1 / p92 ELF d6942f9a, but fresh gate release_artifacts=UNKNOWN (committed_p85_verdict(stale)); published remote tag cannot be verified offline |
| B02 | release_artifacts | UNKNOWN | REMAINING | console gates pass=None pending=None fail=None run_dir_verified=None |
| B03 | parity_original | UNKNOWN | REMAINING | no original golden manifest/frame pairs in candidate tree |
| B04 | parity_original | UNKNOWN | PARTIAL | p14 parity tool files (tools/parity/{diff,capture}.py) present, but parity_original=UNKNOWN |
| B05 | no_placeholder | UNKNOWN | REMAINING | no live strict scan; committed evidence still records 44 blocker + 41 warning findings (stale p85 bundle) |
| B06 | p28_runtime | UNKNOWN | REMAINING | reports/tasks/p28.md absent from candidate tree |
| B07 | p28_runtime | UNKNOWN | PARTIAL | ps4_entry references RuntimeEngine but host flow tests incomplete |
| B08 | p28_runtime | UNKNOWN | CLOSED | all p28 modules present: RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save |
| B09 | p28_runtime | UNKNOWN | REMAINING | missing: ['host_flow_tests'] |
| B10 | p30_release | UNKNOWN | PARTIAL | candidate has v2.1/p92 ELF evidence references; p30_release=UNKNOWN (committed_p85_verdict(stale)) |
| B11 | p30_release | UNKNOWN | REMAINING | p30 files absent from candidate/main |
| B12 | docs_claims | UNKNOWN | REMAINING | console gates pass=None/12, docs_claims=UNKNOWN |
| B13 | docs_claims | UNKNOWN | REMAINING | reports/tasks/p94.md absent; canonical docs reconciliation not merged |
| B14 | docs_claims | UNKNOWN | REMAINING | p94 reconciliation absent; 66-item dispositions not reconciled on candidate |
| B15 | docs_claims | UNKNOWN | REMAINING | parity_original=UNKNOWN, live strict rc=None findings=None |
