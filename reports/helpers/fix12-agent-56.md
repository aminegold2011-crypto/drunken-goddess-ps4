# fix12 — helper agent-56: merge the fix12 slices onto the a50 base, resolve conflicts, re-pin and re-verify the merged tree

## Summary

Integrated the four parallel fix12 slices onto the a50 fix12 base (`e3669f6b`,
which already carries a50 F1/F2 polarity + W1 + R2-3 + fix03/par03 + F6) and
made the merged tree compile, pass the full host suite and produce consistent
trace/docs/evidence pins:

- a13 F3/F4 r1 (`2168c596`) + r2 (`89a32039`): BustPlayer async coin flip
  (`Start CoinFlip -> kCoinFlipPressed -> Result/RandomBool + WaitDelay(2.0 s)
  -> OnFinish`) and distinct OnFailed routing (`K2_EndAbility@368` on 6F6C).
- a18 F5 (`9a103f3e`): GameOver `WB_GameOver` lifecycle, `kGameOverSkipGrowth`
  (1022), growth fields, `RunScriptAsync(CS_Battle_GameOver)` gating.
- a60 F7 (`9ecc27b3`): `Ending_01`/`WB_Ending_Kari` flow, sync
  `CS_Battle_GameOver` execution once, ending command effects hook, direct
  `WB_GameOver`, no GameOver transition; F7 trace-equality preserved.
- Merge fixups `98a87441`, `0ea9f372`, `a9db40f0`; final pin/evidence refresh
  in the commit after `a9db40f0` (branch `agent-56/help-fix12`).

The merged tree runs the full round through the recovered EventScript VM:
56 script dispatches, 974 commands, 0 faults, 333 routed script events; the
full playthrough trace is 770 records (768 body), 106,417 bytes, sha256
`615a75f6faae2b2e7d7bfc4665e1ccc0679673d75dfb2134f1e911a2c31794b1`, with the
r15 golden at 598 entries / 153 ticks / `9d50ee33e2d3fa67`.

## Findings

1. **Cherry-pick dropped test coverage.** The a50 base lineage had dropped the
   agent-33 runner tests/F2 expectations. Restored in `a9db40f0` in
   `tests/gameplay/test_story_script_runner.cpp` (56 scripts / 974 commands,
   `CS_EVENT_010_00` 59 commands, `HideCoinUI` 2, `last_execution("CS_Battle_Win")==nullptr`)
   and `tests/gameplay/test_main_game_session_scenario.cpp` (598/153/
   `9d50ee33e2d3fa67`, seed 12345 598/153/`0eda12d270a1dbc5`, F3/F4/F5 rows,
   final trace line `598|153|transition|GameOver|to=LV_Sandbox_MainGame G10
   options=From=NewGame?`).
2. **Cross-branch event-id collision (confirmed, fixed).** a13 used
   `kCoinFlipPressed=1022`, colliding with a18 F5 `kGameOverSkipGrowth=1022`
   (`GameOver.SkipGrowth`). Resolution: `kGameOverSkipGrowth=1022` stays (F5
   semantics), `kCoinFlipPressed=1023`; added a cross-branch event-id
   uniqueness guard in `tests/gameplay/test_main_game_session_evidence.cpp:537`.
3. **F5 header context lost in cherry-pick.** Restored `kGameOverSkipGrowth`,
   growth fields and `event_type_name()` in `src/gameplay/main_game_session.h`
   (`98a87441`); F5/F7 fixups (trace `find_trace` helper,
   `apply_script_execution_effects` declaration) in `0ea9f372`.
4. **Reference-flow driver link failure (confirmed, fixed).**
   `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`
   `DRIVER_LIBS` lacked the static libs required by the merged
   `main_game_session`: added `libdg_story.a`, `libdg_event_runtime.a`,
   `libdg_gameplay_rules.a`; oracle 63/63 PASS, 818 records / 146,449 bytes.
5. **Stale pins in tests/tools/docs/artifacts.** All refreshed to the merged
   golden: r15 598 entries / 153 ticks / `9d50ee33e2d3fa67` (37,568 B LF,
   sha256 `d80cde7b222157c78d5a3cf6473fb52511beaafc549118f754682e4061637986`,
   57 transitions; seed 12345 `0eda12d270a1dbc5`, 37,568 B, sha256
   `9fced2cf13e94757f4899f887d46c7a059cb7b3b5fcbc670f140bdd730db3c22`);
   playthrough 770/768/106,417/`615a75f6...`; golden 2,624 B sha
   `9fc635d4c39e29a8f366fd2606e808da7bdf4d4c9c3386e6060287b86839e959`.
   Updated `tests/playthrough/test_playthrough.cpp`,
   `tests/playthrough/CMakeLists.txt`, `tests/ps4_app/test_runtime_engine.cpp`,
   `tests/ps4_app/test_runtime_real_flow.cpp`,
   `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
   `tests/gameplay/test_fix12_agent20_r23_bridge.cpp`,
   `tools/parity/p20_agent47_scoring_flow_audit.py` (+ docstring),
   `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`, and their
   unit tests.
6. **Docs had stale and factually wrong limitations.** `docs/gameplay/session_controller.md`
   still listed 562/32/`0518e3a233655d38`/57 scripts/1089 commands and lacked
   the 1022/1023 event ids; `docs/parity_playthrough.md` still said the
   EventScript VM was not linked and used fixed 2610/2630/2650/2670 stage
   bases. Both updated (section 9/10, event-id table, §1/§2/§5/§6/§7
   limitations 3 & 4; post-title bases now derived from bar_round end tick:
   search 2731-2733, result 2751-2753, save 2771-2774, load 2791-2795,
   `save_load_verified` 2795; audio projection 13 records: 4 BGM + 9 one-shot,
   4 cue scripts, 16 distinct dispatched scripts).
7. **Pre-existing parity failures, not caused by this merge (confirmed by
   isolation).** The full parity suite has 4 failing tests, all in
   `test_p16_agent38_host` / `test_p16_agent38_parity`:
   `test_fam_binding_when_recovered_runtime_is_merged`,
   `test_replays_execute_byte_identically_to_goldens`,
   `test_separate_manifest_gate_passes_with_documented_coverage_gaps`,
   `test_write_corpus_regenerates_committed_files_byte_for_byte`
   (`KeyError: 'coins'` at `p16_agent38_emit.py:812` in `build_search_flow`).
   Zero p16_agent38 files are changed by this branch
   (`git diff --name-only e3669f6b..HEAD -- 'tools/parity/p16_agent38*'
   'tests/parity/test_p16_agent38*' 'analysis/parity/p16_agent38*'` -> 0).
8. **Original-vs-port evidence retained/checked.** `p07_validate.py --exe`
   still verifies the original shipping exe hash
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
   (151,393,064 B, image base 0x140000000) and all 414 vectors. par03
   boundary audit on the merged tree: 171/171 boundary checks pass, 7 known
   fix03 defect probes still on the 7 open classes (M1/M2/M3/M5/M6) — those
   are open fix03/adapter items, not regressions from this merge.

## Changes

- `src/gameplay/main_game_session.h` / `.cpp`: merged F3/F4, F5, F7 logic;
  `kGameOverSkipGrowth=1022`, `kCoinFlipPressed=1023`; F5 header context
  restored; event `event_type_name()` entries.
- `tests/gameplay/test_story_script_runner.cpp`,
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_main_game_session_evidence.cpp` (event-id uniqueness
  guard), `tests/gameplay/test_main_game_session_results.cpp` (F5),
  `tests/gameplay/test_fix12_agent20_r23_bridge.cpp`,
  `tests/playthrough/test_playthrough.cpp`, `tests/playthrough/CMakeLists.txt`,
  `tests/ps4_app/test_runtime_engine.cpp`, `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`: merged golden/F3/F4/
  F5/F7 coverage with merged pins.
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`:
  `DRIVER_LIBS` + `598`/`153`/`9d50ee33e2d3fa67` pins;
  `tests/parity/test_p20_agent21_reference_flow.py` (16 tests).
- `tools/parity/p20_agent47_scoring_flow_audit.py` (pins 598/153/
  `9d50ee33e2d3fa67`, seed 12345 `0eda12d270a1dbc5`, docstring) +
  `tests/parity/test_p20_agent47_scoring_flow_audit.py` (9 tests).
- Artifacts regenerated: `analysis/gameplay/r15_full_round_trace.txt`,
  `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`,
  `analysis/parity/p20_agent21_reference_flow_evidence.json`,
  `analysis/parity/p20_agent9_host_integration.json`,
  `analysis/parity/p20_agent31_full_run_acceptance.json`,
  `analysis/parity/p20_agent35_acceptance_audit.json`,
  `analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` (added
  `fix12_merged_refresh` and updated `fix12_p03c_refresh`, historical blocks
  kept).
- Docs: `docs/gameplay/session_controller.md`, `docs/parity_playthrough.md`.

## Verification

Build: `cmake --build C:\dgps4-a56\work\a56_build_fix12` (merged tree) —
succeeded; binaries at `work\a56_build_fix12\bin\`.

- `ctest --test-dir C:\dgps4-a56\work\a56_build_fix12 -j 4` -> **100% tests
  passed, 201/201** (21.43 s).
- `work\a56_build_fix12\bin\dg_gameplay_session_tests.exe` -> `Summary: 49/49
  tests passed, 0 failed checks`.
- r15 full round (seed 20261229): 598 entries, 153 ticks, hash
  `9d50ee33e2d3fa67`, 57 transitions (T01=1, T02=6, T03=6, T04=6, T05=6,
  T07=6, T09=3, T10=6, T11=3, T12=4, T13=1, T14=2, T20=2, T21=1, T23=1,
  T25=1, T26=1, G10=1), 37,568 B LF, sha256 `d80cde7b222157c78d5a3cf6473fb52511beaafc549118f754682e4061637986`;
  seed 12345: 598/153/`0eda12d270a1dbc5`, 37,568 B, sha256
  `9fced2cf13e94757f4899f887d46c7a059cb7b3b5fcbc670f140bdd730db3c22`.
- `dg_playthrough` (full playthrough): `ok=1 records=770 body_records=768
  final_tick=2795 final_screen=load sha256=615a75f6faae2b2e7d7bfc4665e1ccc0679673d75dfb2134f1e911a2c31794b1`;
  summary counters `script_executions 56`, `script_commands_executed 974`,
  `script_faults 0`, `script_events_dispatched 658`, `script_events_routed
  333`, `script_events_unrouted 0`, `audio_cue_records 13` (bgm 4, one_shot
  9, scripts 4), `session_entries 598`, `session_ticks 153`,
  `session_trace_hash 9d50ee33e2d3fa67`, `result_bound 37`,
  `result_status_rows 4`, `menu_bound 27`, `search_coins 50`.
- `python -X utf8 tools\parity\run_parity.py validate --trace
  analysis\parity\p20_full_playthrough.trace.jsonl` -> `VALID ... records=770
  ... sha256=615a75f6...`.
- `python -X utf8 tools\parity\p20_trace_tool.py determinism --trace ... --trace
  ...` -> `PASS determinism runs=2 identical=true sha256=615a75f6... bytes=106417 records=770`.
- `python -X utf8 tools\parity\p20_build_av_cue_table.py --check` -> `OK ...
  sha256=5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052
  bytes=25213`.
- `python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace
  analysis\parity\p20_full_playthrough.trace.jsonl` -> **checks passed: 79/79,
  RESULT: PASS**; `python -X utf8 -m unittest
  tests.parity.test_p20_agent47_scoring_flow_audit` -> Ran 9 tests OK.
- `DG_P20_21_BUILD_DIR=C:\dgps4-a56\work\a56_build_fix12 python -X utf8 -m
  unittest tests.parity.test_p20_agent21_reference_flow` -> Ran 16 tests OK;
  evidence: oracle 63/63, 818 records, 146,449 B, sha256
  `85a3558603ca33970f120a69c5c7a31abe9deab9c11a99d8ecfbe6e88cd6ac94`,
  bar_round 598/153/`9d50ee33e2d3fa67`, driver 632 local ticks / 701 records.
- `python -X utf8 tools\parity\p20_agent9_host_integration_check.py --repo ...
  --playthrough-exe ... --boot-harness-exe ... --work-dir ... --out ... --build-dir ...`
  -> `PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=615a75f6...
  records=770`.
- `python -X utf8 tools\parity\p20_agent31_acceptance.py run --runner-cmd
  "...\dg_playthrough.exe --repo-root {repo} --out {out} --trace
  {out}/trace.jsonl --summary {out}/summary.json" --runs 2 --out
  analysis\parity\p20_agent31_full_run_acceptance.json` -> `PASS (p20
  acceptance run, 2 runs)`, determinism ok, both trace sha256 `615a75f6...`,
  106,417 B. Note: passing `--golden analysis\parity\p20_trace_golden.json`
  to agent-31 makes it FAIL the golden check because agent-31 expects its own
  acceptance-baseline golden schema (not the p20 trace-tool golden); the p20
  trace golden itself is validated by the trace tool/tests and agent-9/35.
- `python -X utf8 tools\qa\p20_agent35_acceptance_audit.py --repo-root ...
  --binary ... --out analysis\parity\p20_agent35_acceptance_audit.json
  --work-dir ...` -> verdict PASS; 13 audio cues resolve, audio projection
  matches table, canonical trace, save/load digest pairs at ticks 2772/2792,
  4 status rows, 37 bindings. It reports 8 gaps; 2 gap messages are stale on
  the merged tree (`eventscript_vm_not_linked`,
  `hand_authored_stage_transitions` fixed tick bases), 6 reflect the real
  documented §7 limitations.
- Parity suite: `python -X utf8 -m unittest discover -s tests\parity -p
  "test_*.py"` -> Ran 320 tests, 147.5 s, failures=4 skipped=4; all 4 failures
  are the untouched pre-existing p16_agent38 tests listed in Findings #7.
  `python -X utf8 -m unittest discover -s tests\parity -p "test_p20*.py"` ->
  Ran 150 tests, OK (skipped=1).
- `python -X utf8 tools\gameplay\p07_validate.py --exe` -> data hashes 5/5,
  vectors 414/414, dossier 30/30 (resolved 18, partial 12), constants 111/111,
  exe sha/size/image_base + fingerprints 88/88 + data_checks 14/14 PASS,
  OVERALL PASS.
- `par03_boundary_audit.py --harness ...\dg_p16_agent5_scoring_conformance.exe --vectors ...`
  (tool/vectors taken from `68d3eaf5` since the file is not on this branch) ->
  `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=0/7
  open=7 verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`.
- par03 independent exe audit was not rerun by me on this merged branch (it is
  not on this branch; a50/a13 verification on their own lineages reported it
  PASS). Console/live-original capture: BLOCKED (no PS4 hardware). Double-award
  question: BLOCKED (`B_BP_BYTECODE`/`B_BUST_BRANCH`/`B_RUNTIME_CAPTURE`).

## Handoff / Next steps

1. Owner/integrator: merge `agent-56/help-fix12` (or cherry-pick its commits)
   with the a50 lineage; the merged tree is at
   `agent-56/help-fix12` HEAD and passes ctest 201/201.
2. Residual pre-existing failures owned by p16_agent38:
   `tests/parity/test_p16_agent38_parity.py` (3 tests) and
   `test_p16_agent38_host.py` (1 test); `KeyError: 'coins'` in
   `tools/parity/p16_agent38_emit.py:812` (`build_search_flow`). Not touched
   or fixed here.
3. Open fix03 defect probes (M1/M2/M3/M5/M6, 7 probes) remain for the
   fix03/scoring adapter owner; par03 boundary checks are 171/171 pass.
4. `p20_agent35_acceptance_audit.py` still hard-codes two stale gap messages
   (`eventscript_vm_not_linked`, fixed tick bases); update the tool if a clean
   gap list is desired.
5. `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` now needs
   the three extra static libs; if CMake target names change, update
   `DRIVER_LIBS`.
6. Remaining blockers unchanged: console/live-original capture (no PS4
   hardware) and the double-award branch question. Never report these PASS
   without console/original runtime evidence.
