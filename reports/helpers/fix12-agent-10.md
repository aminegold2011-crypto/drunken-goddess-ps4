# fix12 helper agent-10 — F2 polarity fix + merged superset integration (a57 R3 + a20 + a48 + a15 + probes)

## Summary

HELPER work on board task `fix12` ("Fix par03 session/result/script mismatches F1-F8 +
P03-C wiring gaps"), branch `agent-10/help-fix12`. Two deliverables, fast-forwarded on the
same branch (no force-push):

1. **Round 1 (`6b2d48c2`, already on origin)**: independent F1/F2 cross-review and the F2
   `MarkFamWon` branch-inversion fix. Original exe `BCS_PlayerProgressSubsystem::MarkFamWon`
   (`0x144e0d530`) returns TRUE on the first fam win (`bHasWonAgainstFam` `+0x1b8` 0->1) and
   FALSE when already set; original Kismet `SwitchValue @4546` selects `CS_EVENT_010_00` on
   true and `CS_Battle_Win` on false. `0bec5b2a` had both branches inverted. Fixed in
   `src/gameplay/main_game_session.cpp` with refreshed pins/goldens/tests/evidence.
2. **Round 3 (base commit `25d5d218` + docs/evidence follow-up)**: merged superset integration
   candidate for the owner/integrator, built on top of the round-1 tip. Merged branches:
   `agent-57/help-fix12` R3 (`07a24f6b`: a57 W1/overkill bridge + a13 r2 + a60 F7 + a18 F5 +
   a22 F6 + a51/49/54/52/20/30/31/33/50 work), `agent-20/help-fix12` R2 (a50+a30+20 F1/F2
   polarity, HideCoinUI `WB_MainGame.OutCoinUI`, `bIsRecoverCoinFlip` gate), `agent-36`,
   `agent-5`, `agent-49` (`f75d9e8f`), `agent-46`, `agent-40`, `agent-23`, `agent-17`
   (`b89b6e0e`), `agent-48` (`8a8b0344`), `agent-15` (`82528d87`). Fresh verified pins:
   r15 `full_round` **597 entries / 153 ticks / hash `a6ce4727d645f155`** (seed 12345:
   597 / 153 / `581e1b878bc2cfbb`); p20 playthrough **769 records / 767 body / 106,311 B /
   sha256 `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`**.

Host/static verification on the final tree: build rc=0, **ctest 201/201 passed**,
`r15` CLI output byte-identical to the committed LF trace, `p07_validate.py --exe`
OVERALL PASS (476/476 vectors), `par03_boundary_audit.py` **defect probes 7/7 fixed**,
`par03_independent_exe_audit.py` **216/216 PASS**, adapted agent-43 exe differential
**197/197 MATCH**, all fix12 probes PASS, p20 audits PASS (agent-47 79/79, agent-35
verdict PASS, agent-31 check pass, agent-9 10/10, agent-21 63/63), Python parity tests
150 OK (1 skipped) and fix12 tests 78 OK. PS4 console execution and live-original runtime
capture remain **BLOCKED** (host/static evidence only; never claimed PASS).

## Findings

### 1. Round-1 F2 defect (MarkFamWon polarity) — fixed

- Original exe (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):
  `MarkFamWon` name `0x1478e2c00` -> thunk `0x144d248f0` -> `0x144e0d530`; loads
  `BCS_SaveGame* [rcx+0x3d8]`, `cmp byte ptr [rbx+0x1b8],0`; nonzero -> `xor al,al; ret`
  (FALSE), zero -> set `[rbx+0x1b8]=1` + first-win delegate + `mov al,1; ret` (TRUE).
- Original Kismet `GA_MainGameState_BustBartender`: `@4349 MarkFamWon` ->
  `@4391 Temp_bool_Variable` -> `@4546 RunScriptAsync(SwitchValue: true -> CS_EVENT_010_00
  @4410, false -> CS_Battle_Win @4429))` — exactly one script.
- Fix: `const bool mark_fam_won_result = ctx.progress->mark_fam_won();` then
  `script_id = mark_fam_won_result ? "CS_EVENT_010_00" : "CS_Battle_Win"` with the trace
  line `MarkFamWon=<result> -> <script> (SwitchValue @4546)`. `tests/gameplay/test_main_game_session_results.cpp`
  covers both fresh-save (true -> `CS_EVENT_010_00`) and repeat-win (false -> `CS_Battle_Win`)
  paths. Round-1 artifacts are preserved at commit `6b2d48c2` under
  `reports/evidence/fix12/agent10/` (exe disasm, Kismet dump, trace diff, ctest tail).

### 2. Superset merge resolutions (a48, a15) — manual, verified by build/tests

- Merge of `agent-48/help-fix12` (`8a8b0344`): unioned
  `RuntimePresentationState` fields in `src/event_runtime/include/dg/event_runtime/condition_providers.hpp`
  (a57 overkill/level_up/select_glass_guide + a55/a48 victory_coin_* and
  `widget_actions_skipped`); unified `src/event_runtime/src/event_router.cpp` presentation
  handlers (kept `show_overkill_bonus`/`hide_overkill_bonus`/`show_level_up` and a5
  `coin_ui_pops`/`coin_ui_outs` + a48/a55 `coin_ui_hides`); took `src/ps4_app/runtime_engine.h`
  with both a57 `gameplay_script_show_overkill_bonus_commands` and a55/a48 fields; rebuilt
  `tests/gameplay/test_story_event_bridge.cpp` with both branches' tests.
- Merge of `agent-15/help-fix12` (`82528d87`): conflicts were pins/docs/tests/tools only,
  resolved `--ours` (a57+a20 tree already had the newer superset pins); a15's functional
  content (fix03 scoring model 476 vectors, par03 boundary/independent audit tools + vectors,
  p07 tooling, `reports/tasks/par03.md`) merged via auto-merge / already-present main ancestry
  (`f8a5d236`); `src/gameplay/scoring_recovered.*` and `scoring_vector_runner.*` match main.
- `agent-48`/`agent-55` decoded result-UI and LP-residual changes are in the tree: `lp=0`
  after `reset_progress_for_new_game` (not lp=3), result rows `wb_gameover_create`,
  `skip_button`, `gauge_init`, `status_up_item`, `xp`, `gauge_update`, `finish_update`,
  `choice_ui` appear in the fresh trace.

### 3. Actual fresh pins on this tree

- `dg_gameplay_session_trace full_round`: **597 entries / 153 ticks / hash
  `a6ce4727d645f155`**, 37,533 B LF, sha256
  `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`; last line
  `597|153|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?`.
  Seed 12345: 597 entries / 153 ticks / hash `581e1b878bc2cfbb`, CLI sha256
  `befad2421247dd0b355a3fcfed26dca86a03928780b3efcf2cf937c2e21bc9d2`.
- `dg_playthrough` (two byte-identical fresh runs): **769 records / 767 body /
  final_tick 2795 / final_screen load / sha256 `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`**
  (106,311 B); counters: `session_entries 597`, `session_ticks 153`,
  `session_trace_hash a6ce4727d645f155`, `script_dispatches 56`, `script_executions 56`,
  `script_commands_executed 974`, `script_faults 0`, `script_events_routed 333`,
  `script_events_unrouted 0`, `audio_cue_records 13` (bgm 4 / one-shot 9),
  `audio_cue_scripts 4`, `result_bound 37`, `result_status_rows 4`. 16 distinct EventScripts
  dispatched (56 `script`/`script_completed` pairs).
- p20 golden `analysis/parity/p20_trace_golden.json` sha256
  `734a32b10917646555c58264f38dff470428b826bfcc93d9fa1b2fc94f206437` (2,624 B).
- Updated C++ pins: `tests/gameplay/test_main_game_session_scenario.cpp` (597/153/a6ce...,
  last line, lp=0, seed12345 581e...), `test_story_script_runner.cpp`, `test_story_event_bridge.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`, `test_runtime_engine.cpp`,
  `test_fix12_agent51_overkill_bridge.cpp`, `tests/playthrough/CMakeLists.txt` regex
  (`ok=1 records=769 body_records=767 .* final_screen=load`), `tests/playthrough/test_playthrough.cpp`
  (`session_entries 597`). Python pins updated in `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`, and
  `tests/parity/test_p20_agent47_scoring_flow_audit.py` / `test_p20_agent21_reference_flow.py`
  (reference-flow driver advances one output tick per session row, so save/load tick offset
  shifts +8: 618/620 -> 626/628).

### 4. F1-F8 and P03-C status on the superset (full detail in `reports/tasks/par03.md` addendum)

- F1 BustBoth/T27 `CS_Battle_Draw` coin flow: FIXED (`BustBothState` runs decoded
  `plan_battle_coin_flow` + `apply_battle_result_script_commands` before `RestartMainGame` ->
  `Start`; tests at `test_main_game_session_results.cpp:482,2086-2122`).
- F2 BustBartender/T26 order + polarity + `HideCoinUI` (`WB_MainGame.OutCoinUI`): FIXED
  host/static; agent-17 probe `single_award=CONFIRMED_STATIC polarity=CONFIRMED`; original
  runtime double-award multiplicity remains BLOCKED.
- F3 BustPlayer/T23 async gating: FIXED (a13 r2; `CS_EVENT_020_00` completion awaited before
  GameOver; async rows/tick growth in trace).
- F4 BustPlayer T24/T25 args + async coin flip: FIXED (`WaitDelay(2.0)` = 120 ticks, tick
  26 -> 147; `CS_Battle_Lose` `RemainLife=GetLP()` through decoded args bridge;
  `restart_glass`/`K2_EndAbility` rows).
- F5 GameOver lifecycle: FIXED (a18; gated on `RunScriptAsync(CS_Battle_GameOver)` completion;
  13 lifecycle rows including WB_GameOver create/skip/gauge/status/xp/choice).
- F6 retry-options: FIXED for traced/default path (a22 policy returns `From=NewGame?`, final
  trace line shows options `From=NewGame?`); untraced extra branch bytes remain PARTIAL /
  BLOCKED (`B_RETRY_OPTION_BYTES`).
- F7 endings/T29/legacy hooks: FIXED (a60 F7 `Ending_01` + legacy hook de-dup; parity
  harness rows and session tests pass).
- F8 `MemoryScriptRunner` decoded commands/args: FIXED (a49 R2-3 bridge + a20 review;
  `script_commands_executed=974`, `script_executions=56`, `script_faults=0`,
  `script_events_routed=333`, `unrouted=0`).
- P03-C: overkill bridge wired (6 `overkill` rows, `victory_coin` base=800 coins=1600
  resolved=true), LP residual reset `lp=0`, result UI rows, refreshed p20 trace/golden/audits.

### 5. `be83b8a3` (`MemoryProgressService::add_battle_xp`) — documented, no cherry-pick needed

Commit `be83b8a3b18e98bee1709951229f46a75081a735` (agent-22) is functionally equivalent to
what this tree already contains at `src/gameplay/main_game_session.cpp:403`:
`MemoryProgressService::add_battle_xp(int)` delegates to the recovered
`rec::add_battle_xp` semantics (comments cite recovered `0x144e05570`, H3 U03 vectors:
RunAlcoholConsumed read/zeroed first, amount < 0 clamps to 0, early-out <= 0, saturating
total_xp = min(INT_MAX, total+amount), effective XP with difficulty and 20-row level table,
no lower clamp). It is exercised by the 197-case exe differential (add_battle_xp 19/19 MATCH)
and `p07_validate --exe` (476/476 vectors); `a15` also merged the fix03 scoring model.
No separate cherry-pick was required. Residual LP default/current_game_level notes from
agent-22 remain documented by the owner report.

### 6. BLOCKED / honest limits

- PS4 console/PKG execution and a live-original runtime capture are unavailable on this
  host: runtime Blueprint/VM semantics, F2 double-award multiplicity and F6 untraced
  retry-option bytes remain **BLOCKED**, not PASS.
- Historical peer evidence/reports (`reports/evidence/fix12/agent*`, `reports/helpers/fix12-agent-*.md`,
  `reports/tasks/p86.md`) were intentionally not rewritten; only current pins/tests/tools/
  docs/analysis and my own report/evidence were refreshed.
- a13/a60/a18/a22/a51 F3/F4/F5/F6/F7/W1 fixes were delivered by their owners and merged here
  through `agent-57/help-fix12` R3; this helper verified them on the combined tree rather than
  re-authoring them.

## Changes

- **Round-1 commit `6b2d48c2`**: F2 polarity fix in `src/gameplay/main_game_session.cpp`,
  updated `tests/gameplay/test_main_game_session_results.cpp`,
  `test_main_game_session_scenario.cpp`, `test_story_script_runner.cpp`,
  `tests/ps4_app/test_runtime_*.cpp`, `tests/playthrough/*`, p20 tool/test pins, r15/p20
  trace/golden refresh, evidence under `reports/evidence/fix12/agent10/` (kept in history;
  superseded on the branch tip by the superset evidence).
- **Round-3 local merge commits**: `8b818980` (a57 R3), `07a24f6b` (a20), `92bea06f` (a36),
  `cb36a0a9` (a5), `f75d9e8f` (a49), `5530a79b` (a46), `ec9148c4` (a40), `3c57adc4` (a23),
  `b89b6e0e` (a17), `8a8b0344` (a48), `82528d87` (a15), `23e831c5` (keep both test helpers),
  `9fd96ebd` (drop stale round-1 evidence), `25d5d218` (superset pin refresh + verification).
- **Pin refresh commit `25d5d218`**: 8 test files updated (see Findings 3);
  `analysis/gameplay/r15_full_round_trace.txt`, `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`, `analysis/parity/p20_agent21_reference_flow_evidence.json`,
  `p20_agent31_full_run_acceptance.json`, `p20_agent35_acceptance_audit.json`,
  `p20_agent35_verification.json`, `p20_agent9_host_integration.json`,
  `p20_agent47_p86_scoring_flow_evidence.json`; p20 tools/tests pins; evidence under
  `reports/evidence/fix12/agent-10/`.
- **Follow-up docs/evidence commit**: `docs/gameplay/session_controller.md` and
  `docs/parity_playthrough.md` refreshed to the 597/153/a6ce... and 769/f1d10cba... pins;
  `reports/tasks/par03.md` superset addendum; `reports/helpers/fix12-agent-10.md`;
  `reports/evidence/fix12/agent-10/` adds `ctest_final_201.txt`, `fix12_condition_default_probe.json`,
  `fix12_script_command_spec.json`, `fix12_agent17_f2_award_reach.json`,
  `fix12_agent36_p16_corpus_anchors.json`, `fix12_agent57_event_id_audit.json`,
  `fix12_python_tests.txt`, refreshed `p20_agent47_scoring_flow_audit.json`.
- No original game binaries/media committed; no changes to `main`, `bin/**`, `.agent/**`,
  board files, or other agents' reports.

## Verification

All commands run on this RDP (`C:\dgps4-a10`) on 2027-01-01, original exe at
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b78...`, 151,393,064 B), build tree `C:\dgps4-a10\work\build_repo`:

- `cmake --build work\build_repo -j 4` -> rc=0 after every merge and pin edit.
- `ctest --test-dir work\build_repo --output-on-failure -j 4` ->
  **100% tests passed, 0 tests failed out of 201** (21.97 s;
  `reports/evidence/fix12/agent-10/ctest_final_201.txt`).
- `work\build_repo\bin\dg_gameplay_session_trace.exe full_round` ->
  597 entries / 153 ticks / hash `a6ce4727d645f155`, 37,533 B, sha256
  `c009aa85752418c7c8854ecd2d9c2d5b400b57ae0952af46edef0dcdd255f606`, byte-identical to
  committed `analysis/gameplay/r15_full_round_trace.txt` (LF); `--seed 12345` -> 597 / 153 /
  `581e1b878bc2cfbb` sha256 `befad2421247dd0b355a3fcfed26dca86a03928780b3efcf2cf937c2e21bc9d2`.
- `dg_playthrough` -> `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load
  sha256=f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12` (two fresh runs
  byte-identical).
- `python tools\gameplay\p07_validate.py --exe` -> data hashes 5/5, vectors 476/476
  (units=30), dossier 30/30 (resolved=18 partial=12 blocked=0), constants 111/111, exe
  fingerprints 88/88 + data_checks 14/14, **OVERALL PASS**
  (`reports/evidence/fix12/agent-10/p07_validate_exe.txt`).
- `python tools\parity\par03_boundary_audit.py --harness work\build_repo\bin\dg_p16_agent5_scoring_conformance.exe --vectors analysis\parity\par03_boundary_vectors.json --out ...`
  -> `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0
  verdict=BOUNDARY_PASS` rc=0 (`par03_boundary_audit.{json,txt}`).
- `python tools\parity\par03_independent_exe_audit.py --exe <original> --candidate-root repo --data-dir analysis\gameplay\extracted\data --out ...`
  -> `checks=216 passed=216 failed=0 verdict=PASS` rc=0
  (`par03_independent_exe_audit.{json,txt}`; required `capstone`/`pefile`/`unicorn` pip
  packages installed on this fresh RDP).
- `python -X utf8 reports\evidence\fix03\par03_probe43_fix03b.py` (Unicorn, original exe vs
  `tools/gameplay/p07_scoring_model.py`) -> `MATCH 197 / MISMATCH 0` rc=0
  (`adapted_probe_results_197.json`, `agent43_adapted_probe_stdout.txt`; 5 informational
  void-return RAX notes unchanged from fix03 baseline).
- `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --json-out ...`
  -> `checks passed: 79/79 RESULT: PASS` (`p20_agent47_scoring_flow_audit.json`).
- `python tools\parity\fix12_condition_default_probe.py --exe <original>` -> 11/11 offline,
  7/7 exe checks PASS, constructors 6/6, exe sha match (`fix12_condition_default_probe.json`).
- `python tools\parity\fix12_script_command_spec.py --exe <original>` -> 81/81 script
  checks, 7/7 exe checks, anchors 23/23, classes 57/57 (`fix12_script_command_spec.json`).
- `python tools\parity\fix12_agent57_event_id_audit.py --json --out ...` -> 7/7 checks PASS
  (`fix12_agent57_event_id_audit.json`); `fix12_agent36_p16_corpus_anchors.py --exe <original>`
  -> status pass (`fix12_agent36_p16_corpus_anchors.json`); `fix12_agent17_f2_award_reach.py`
  -> `single_award=CONFIRMED_STATIC polarity=CONFIRMED` (`fix12_agent17_f2_award_reach.json`).
- `python -X utf8 -m unittest discover -s tests/parity -p "test_fix12*.py"` -> 78 tests OK
  (`fix12_python_tests.txt`); `test_p20*.py` (with `DG_P20_21_BUILD_DIR=work\build_repo`) ->
  150 tests OK (1 skipped).
- p20 refresh: `p20_agent47_p86_scoring_flow_evidence.json` regenerated; `p20_agent31_acceptance.py check`
  pass (all checks ok); `p20_agent35_acceptance_audit.py --work-dir work\p20_agent35_work` ->
  verdict PASS (8 low/medium informational gaps), 769 records sha `f1d10cba...`;
  `p20_agent9_host_integration_check.py` -> PASS checks=10 failed=[] gaps=[],
  records=769, trace_sha256 `f1d10cba...`; `p20_agent35_verify.py` (dg_runtime host trace)
  wrote verification JSON; `p20_trace_tool.py golden/check-golden` PASS (`734a32b1...`);
  agent-21 `run_reference_flow.py` -> `records=817 deterministic=true checks=63 passed`,
  sha256 `f0c5b60007553506c10d9625bdb341284e18518f20c3feade9fabca0cb0fdcb5`.

## Handoff / Next steps

1. **Owner a20 / integrator:** `agent-10/help-fix12` tip is a verified merged superset of
   a57 R3 + a20 R2 + a36/a5/a49/a46/a40/a23/a17/a48/a15 help branches (fast-forward over the
   already-pushed round-1 `6b2d48c2`; no force-push). Integrate or cherry-pick the pin-refresh
   and merge-resolution commits into the final fix12 integration tree; avoid building a
   competing duplicate final tree.
2. **Console verification (still BLOCKED):** PS4 hardware/PKG execution and live-original
   runtime capture are required to close runtime Blueprint/VM semantics, F2 double-award
   multiplicity (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_BUST_BRANCH`) and F6 untraced
   retry-option bytes (`B_RETRY_OPTION_BYTES`). Do not mark these PASS without console evidence.
3. **Re-run recipe for reviewers:**
   `cmake --build work\build_repo -j 4`; `ctest --test-dir work\build_repo --output-on-failure -j 4`;
   `python tools\parity\par03_boundary_audit.py --harness work\build_repo\bin\dg_p16_agent5_scoring_conformance.exe --out ...`;
   `python tools\parity\par03_independent_exe_audit.py --exe <original> --candidate-root . --out ...`;
   `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl`;
   `python tools\gameplay\p07_validate.py --exe`.
4. **Evidence locations:** `reports/evidence/fix12/agent-10/` (this delivery),
   `reports/tasks/par03.md` (superset addendum), `reports/evidence/fix12/agent15/` (a15
   verification), `reports/helpers/fix12-agent-57.md` and `fix12-agent-20.md` (merged slices).
