# fix12e — P03-C wiring & parity gates

## Summary

Owner slice for `fix12e` (agent-33) on base `agent-20/fix12 @ c73d1677c4c6c4899ca7c4a5e1b8a4956802057c`.
Branch `agent-33/fix12e`, final head `fd60e2ce` (pushed to origin). Scope was the six P03-C
items: (1) W1 FamOverkill condition bridge + ShowOverkillBonus, (2) StoryScriptRunner
`found && finished && !faulted` + OnAborted routing, (3) StartSearchMode Win/EventScene
already-active guard, (4) R2-3 decoded EventScript bridge, (5) p16_agent38 parity unification
+ shipped-C++ scoring conformance, (6) P03-C stale p20 pin refresh plan for integrator a20.

What was found and done:

- Items (1)–(4) were already present in the `c73d1677` base (merged through a51 `62699dbe`,
  a57 `f4875e14`, a33 `30310232`, a20 `d6bb21d9`/`bf31797d`, a49 `1758eedc`, merge
  `accfae15`). They were re-verified on a fresh Release build of this branch rather than
  reimplemented, and all checks pass (see Verification).
- Item (5) was NOT on `c73d1677`: the p16 unify (a36 `9cf43998`, including a24 `d228ccf6`)
  and the a43 scoring conformance gate (`1406a37c`) were merged, but the conformance gate
  also needs fix03 (`0aafad13`), which was missing from `c73d1677` (a43 independent helper
  measurement on c73: 148 MATCH / 45 MISMATCH of 198, par03 defect probes 0/7, ctest 195/201).
  fix03 was merged (`be02991b`, one doc conflict resolved keeping both notes), restoring
  direct C++ vs original-exe conformance to **193/193 MATCH with 5 documented `add_coin`
  early-out rax register residuals**, par03 boundary audit **171/171 + 7/7 defect probes
  fixed**, and independent exe audit **216/216**.
- a43's independent helper report (`a03d4824`) and the par03 audits (`par03_boundary_audit.py`
  with refreshed M3 `cached_alcohol` expectation, `par03_independent_exe_audit.py`,
  `analysis/parity/par03_boundary_vectors.json`) are included so the final tree can rerun
  both P03-C audits as a20 requested.
- Item (6) is documented below as an exact refresh plan (not performed on fix12e, so the
  integrator regenerates pins once on the single final tree). Actuals on this head: r15
  full_round 597 entries / 153 ticks / hash `d4693f732f73531a` (seed 12345
  `d0bde3b8aeb579cc`), p20 `records=769 body_records=767`, 106,311 bytes, sha256
  `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`.
- The 6 failing ctests on this head (197/203 passed) are ALL inherited stale pins in test
  assertions/comments for the new 597/153/769 actuals; no behavioral check fails.

## Findings

1. **W1 FamOverkill bridge / ShowOverkillBonus (present on base, verified).**
   - `src/ps4_app/runtime_engine.cpp` keeps a shared `story_state` (~123-128), routes the
     overkill evaluation (`on_overkill_evaluated`, ~750-790) and sets
     `runner_options.condition_state = story_state` so decoded scripts see `FamOverkill`
     from runtime state.
   - `src/gameplay/main_game_session.cpp:2330` gates `ShowOverkillBonus` on
     `plan.runs_show_overkill_bonus && ctx.overkill_excess > 0`; `:3478` exposes
     `condition_state()`; `src/gameplay/scoring.h:823` scoring interface.
   - `dg_fix12_agent51_overkill_bridge_tests.exe`: all behavioral checks pass
     (executions=56, commands=974, faults=0, overkill_evaluations=6, overkill_true_count=1,
     `!fam_overkill` path covered). Its 4 failed checks are ONLY stale trace pins
     (`test_fix12_agent51_overkill_bridge.cpp:246-248,332`, describing 576/32/`3a80607f`
     instead of 597/153/`d4693f73`).
   - `tools/parity/fix12_agent57_overkill_branch_audit.py`: **17/17 PASS** (decoded
     `BCS_ChobiCondition_FamOverkill_0` instances and ShowOverkillBonus call sites pinned to
     `scripts.json` sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`).
     `fix12_agent57_overkill_exe_audit.py`: **8/8 PASS** against original exe sha256
     `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (151,393,064 B,
     image base `0x140000000`).
2. **StoryScriptRunner success semantics (present on base, verified).**
   - `src/gameplay/story_script_runner.cpp:203-242`: `succeeded = found && finished &&
     !faulted`; on failure pushes to `aborted_`, calls `on_failed` when a script is
     missing/faulted, otherwise `on_aborted`, else `done`; `pump`/`abort_pending` route
     accordingly.
   - Fresh `dg_gameplay_session_tests` output: `fix12_story_runner_faulted_script_uses_on_aborted`,
     `fix12_story_runner_unfinished_script_aborts_t23`,
     `fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed`,
     `fix12_story_runner_evaluates_conditions_from_runtime_state` all pass
     (48/50 tests pass; 12 failed checks are stale pins at
     `test_story_runner.cpp:638-640` and `test_main_game_session_scenario.cpp:84-103,116,213-217`).
3. **StartSearchMode Win/EventScene/already-active guard (present on base, verified).**
   - `src/event_runtime/src/event_router.cpp:422-450`: if `search_active` ->
     `rejected_already_active`; if `event_scene` -> `rejected_event_scene`; else started,
     retaining `last_win`/`last_event_scene`/`last_outcome`.
   - `dg_fix12_agent20_r23_bridge_tests.exe`: **3/3 tests passed, 0 failed checks**
     (covers Win arg retained, EventScene rejection, already-active rejection).
   - `fix12_agent57_event_id_audit.py`: PASS, 24 unique decoded event IDs,
     `kCoinFlipPressed=1023`, `kGameOverSkipGrowth=1022` (collision fixed on base).
4. **R2-3 decoded EventScript event bridge (present on base, verified).**
   - `src/ps4_app/runtime_engine.cpp:804-823` routes decoded events via
     `route_script_events` into RuntimeDialogue/Audio/Present.
   - `dg_gameplay_session_trace.exe full_round` bridge line:
     `executions=56 events=658 routed=333 lifecycle=167 control=158 typed=333 unrouted=0
     endings=1 ending_shows=1 ending_hides=1 bgm_plays=6 bgm_stops=2 se_plays=17 dialogue=78 wait=13`.
   - `dg_story_event_bridge_tests.exe`: **4/4 tests passed, 0 failed checks**.
   - Static script spec on original exe: `fix12_script_command_spec.py --repo . --exe <orig>`
     -> `script_checks=81/81 exe_checks=7/7 anchors_ok=23/23 classes_ok=57/57
     spec_canonical_sha256=9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3 PASS`.
     `fix12_condition_default_probe.py --repo . --exe <orig>` -> `offline_checks=11/11
     exe_checks=7/7 constructors_ok=6/6 propertyless_total=10
     probe_canonical_sha256=4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44 PASS`.
5. **p16_agent38 parity unification + shipped-C++ conformance (added on this branch).**
   - Merged a36 `9cf43998` (corpus fix `25eabc44` + a24 `d228ccf6` host fidelity + gates
     test + exe anchors) in `c0162f7b`. `fix12_agent36_p16_corpus_anchors.py --exe <orig>`
     -> `"status": "pass"` (corpus sha256s: fam_flow 11,299 B/77 records/`159be268...`,
     scoring_flow 19,664 B/169 records/`2db2e45e...`, exe anchors and model checks pass).
   - Merged a43 `1406a37c` conformance tool in `505ffa15`, then fix03 `0aafad13` in
     `be02991b`. Fresh run on this head's harness
     `fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports/evidence/fix12/agent43/cpp_probe43_results.json
     --harness work\build_fix12e\bin\dg_p16_agent5_scoring_conformance.exe ...`:
     `probe_summary {'MATCH': 197}`, `cpp_vs_exe_summary {'MATCH': 193} vectors 198`,
     all 15 function groups MATCH, `MISMATCHES:` empty, `register_residuals 5` (all
     `add_coin_helper` early-out `rax` values -5/-10/-2147483648/-5/-100 vs C++ return 0;
     non-contractual, documented as residuals).
   - ctest entries #136/#137 (`parity.fix12_agent43_cpp_exe_scoring_conformance` 0.13 s,
     `parity.fix12_agent43_cpp_exe_scoring_e2e` 0.23 s) pass.
6. **P03-C par03/g07 gates on this branch.**
   - `par03_boundary_audit.py --vectors analysis/parity/par03_boundary_vectors.json
     --harness work\build_fix12e\bin\dg_p16_agent5_scoring_conformance.exe`:
     `boundary 171/171 pass, defect_probes 7/7 fixed (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1),
     open=0, checks_total=178, verdict=BOUNDARY_PASS`. The in-tree tool expectation for M3
     was refreshed to fix03's `cached_alcohol` broadcast (`fd60e2ce`, matching a15 `68d3eaf5`).
   - `par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir
     analysis\gameplay\extracted\data`: `checks=216 passed=216 failed=0 verdict=PASS`
     (exe_identity 5/5, rodata 31/31, fresh_data_hash 24/24, source_of_truth 10/10,
     cooked_data 93/93, candidate_metadata 17/17, instruction_anchor 32/32, defect_anchor 4/4).
   - `tools/gameplay/p07_validate.py --exe <orig>`: data 5/5, vectors **476/476** units=30,
     dossier 30/30 (resolved 18 partial 12 blocked 0), constants 111/111, exe 88/88 +
     data_checks 14/14 -> **OVERALL PASS**.
7. **Helper verification.** a43 helper delivered `reports/helpers/fix12e-agent-43.md`
   (`a03d4824`, cherry-picked as `489ba691`) with independent original-exe evidence:
   `MarkFamWon 0x144e0d530` disassembly confirming polarity (first win true -> `CS_EVENT_010_00`,
   repeat false -> `CS_Battle_Win`), c73 vs fixed-tree conformance numbers, and the list of
   remaining non-P03-C residuals for final integration (a34 trace ordering, a26 HideCoinUI
   duplicate/`CS_EVENT_110_00` branch placement, a33 BustPlayer T25 board mutation, a12
   TiltBoard, a37 ShowGrowthScreen/ShowLevelUp, a50 `fd87de64` Retry/Title + Ending_02
   `CS_EVENT_100_00`/growth, a53/a41/a11, a44 F5 initial status rows).
   Helpers a24/a36/a51/a57 have no work pushed on `origin/agent-N/help-fix12e` yet (their
   board claims are still active; their prior fix12 commits are already ancestors of c73d1677).
8. **Honest blockers (unchanged, never marked PASS):** PS4 console/hardware evidence,
   live-original runtime capture, BustBartender double-award bytecode/runtime question.

## Changes

Branch `agent-33/fix12e` commits on top of `c73d1677` (85 files changed, +61,348/-348):

- `c0162f7b` merge p16_agent38 parity corpus/gate unification (a36 `9cf43998` incl. a24
  `d228ccf6` host fidelity + gates test + exe anchors; `tests/parity/test_p16_agent38_gates.py`,
  `tools/parity/fix12_agent36_p16_corpus_anchors.py`, p16 goldens/emit/host/manifest).
- `505ffa15` integrate a43 scoring conformance gate (`1406a37c`:
  `tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py`, 11-test parity test, evidence,
  ctest wiring) — 193/193 MATCH, 5 register residuals.
- `be02991b` merge fix03 `0aafad13` (scoring fixes in `src/gameplay/scoring_recovered.{cpp,h}`,
  `scoring_vector_runner.{cpp,h}`, refreshed 476 vectors in `analysis/gameplay/scoring_vectors.json`
  + `p07_scoring_model.py`/`p07_vectors.py`, `docs/gameplay/scoring_recovered.md`,
  `tests/scoring_ui/test_p16_agent48_result_composition.cpp`; one doc conflict resolved keeping
  both notes). Required for cached_alcohol scoring fields and par03 7/7 defect probes.
- `489ba691` cherry-pick a43 helper report `a03d4824` (`reports/helpers/fix12e-agent-43.md`).
- `1af1f734` cherry-pick `d99f2317` par03 consolidation
  (`tools/parity/par03_boundary_audit.py`, `par03_independent_exe_audit.py`,
  `analysis/parity/par03_boundary_vectors.json`, `reports/tasks/par03.md`).
- `fd60e2ce` refresh `tools/parity/par03_boundary_audit.py` M3 `cached_alcohol` expectation
  from a15 `68d3eaf5`.

No base fix12e item (1)–(4) code was rewritten by this slice; confirmations were by fresh
build/tests/audits on the final head. Traces/goldens/pins under `analysis/gameplay/r15_*`,
`analysis/parity/p20_*` and `docs/` were deliberately left unchanged (refresh plan below).

## Verification

Environment: Windows agent-33 VM, Python 3.12.10, CMake 3.31.6, Ninja 1.13.2,
`C:\mingw64\bin\g++.exe` (MinGW-Builds 14.2.0, x86_64-posix-seh-rev2), 4 cores, Release.
Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`).

Commands and observed outputs:

```powershell
cmake --build work\build_fix12e -j 4
# 667 edges, 122 executables in work\build_fix12e\bin; ninja: no work to do on rebuild

ctest --test-dir work\build_fix12e --output-on-failure -j 4
# 97% tests passed, 6 tests failed out of 203
#   139 gameplay.session_controller         48/50 tests, 12 failed checks (stale pins)
#   187 dg_ps4_runtime_real_flow_tests      2 fails (test_runtime_real_flow.cpp:373 ticks 32 vs 153, :383 trace.size 576 vs 597)
#   188 dg_ps4_runtime_engine_tests         1 fail  (test_runtime_engine.cpp:203 hash expected 3a80607ffc002bcb)
#   192 dg_fix12_agent51_overkill_bridge_tests  4 failed checks, ONLY stale pins (:246-248, :332)
#   201 dg_playthrough_tests                1/2 fail (test_playthrough.cpp:151 session_entries 576 vs 597)
#   202 dg_playthrough_cli                 regex expects records=748 body_records=746 (actual 769/767)

python -m unittest discover -s tests/parity -p "test_*.py"
# Ran 359 tests in 167.593s — OK (skipped=4; environment-gated capture/build-tree skips)

python -X utf8 tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness work\build_fix12e\bin\dg_p16_agent5_scoring_conformance.exe --out work\cpp_vs_exe_conformance_fix12e.json --vectors-out work\cpp_vs_exe_vectors_fix12e.json
# probe_summary {'MATCH': 197}; cpp_vs_exe_summary {'MATCH': 193} vectors 198; register_residuals 5; MISMATCHES: (none)

python -X utf8 tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness work\build_fix12e\bin\dg_p16_agent5_scoring_conformance.exe --out work\par03_boundary_audit_intree.json
# boundary 171/171 pass; defect_probes_fixed 7/7; open 0; checks_total 178; verdict BOUNDARY_PASS

python -X utf8 tools\parity\par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data --out work\par03_independent_exe_audit_intree.json
# checks=216 passed=216 failed=0 verdict=PASS

python -X utf8 tools\gameplay\p07_validate.py --exe <orig>
# data 5/5; vectors 476/476 PASS units=30; dossier 30/30 resolved=18 partial=12 blocked=0; constants 111/111; exe 88/88 + data_checks 14/14; OVERALL PASS

python -X utf8 tools\parity\fix12_script_command_spec.py --repo . --exe <orig>
# script_checks=81/81 exe_checks=7/7 anchors_ok=23/23 classes_ok=57/57 spec_canonical_sha256=9aeead55... PASS
python -X utf8 tools\parity\fix12_condition_default_probe.py --repo . --exe <orig>
# offline_checks=11/11 exe_checks=7/7 constructors_ok=6/6 probe_canonical_sha256=4fc6828c... PASS
python -X utf8 tools\parity\fix12_agent57_overkill_branch_audit.py    # 17/17 PASS
python -X utf8 tools\parity\fix12_agent57_overkill_exe_audit.py --exe <orig>   # 8/8 PASS
python -X utf8 tools\parity\fix12_agent57_event_id_audit.py            # PASS (24 unique IDs)
python -X utf8 tools\parity\fix12_agent36_p16_corpus_anchors.py --exe <orig> --out work\p16_anchors_fix12e.json
# status pass (corpus + exe anchors + model checks); file sha256 0cd31ee8a409fa68a145f682ddc53451a02f1398b98d38172527bd242e1efb6d

work\build_fix12e\bin\dg_fix12_agent20_r23_bridge_tests.exe   # 3/3 tests passed, 0 failed checks
work\build_fix12e\bin\dg_story_event_bridge_tests.exe         # 4/4 tests passed, 0 failed checks

# r15 full_round (raw stdout captured in Python binary mode -> canonical LF):
work\build_fix12e\bin\dg_gameplay_session_trace.exe full_round
# 37,533 bytes, 601 lines, 597 entries, ticks=153, hash=d4693f732f73531a, sha256 162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c
work\build_fix12e\bin\dg_gameplay_session_trace.exe full_round --seed 12345
# 37,533 bytes, 601 lines, 597 entries, ticks=153, hash=d0bde3b8aeb579cc, sha256 31bed1b2a89c1ed233031a3157d4bb1f371b03e001bf6e4945a8f60d306b4bcf

# p20 playthrough (2 runs byte-identical):
work\build_fix12e\bin\dg_playthrough.exe --repo-root . --out work\p20_out1 --trace work\p20_trace_fix12e_1.jsonl --summary work\p20_summary_fix12e_1.json
# ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7 (106,311 bytes)
python -X utf8 tools\parity\p20_trace_tool.py validate --trace work\p20_trace_fix12e_1.jsonl   # PASS
python -X utf8 tools\parity\p20_trace_tool.py golden --trace work\p20_trace_fix12e_1.jsonl --out-golden work\p20_golden_fix12e.json ...
# records 748->769, event 574->595, trace_bytes 102233->106311, trace_sha256 b4422c30...->a419bbc5...
python -X utf8 tools\parity\p20_trace_tool.py check-golden --trace work\p20_trace_fix12e_1.jsonl --golden work\p20_golden_fix12e.json   # PASS
```

Old committed artifacts on this tree (for contrast, not updated): `analysis/gameplay/r15_full_round_trace.txt`
= 34,823 B LF, 580 lines (576 entries), sha256 `081074fbe5c543b3...`; committed p20 trace
= 748 records/102,233 B/sha256 `b4422c30...` (event 574).

## Handoff / Next steps

**Integrator a20 — P03-C stale p20/r15 pin refresh plan (perform ONCE on the single final tree):**

1. Merge `origin/agent-33/fix12e @ fd60e2ce` (includes fix03 `0aafad13` and par03 tools
   `par03_boundary_audit.py`, `par03_independent_exe_audit.py`, `par03_boundary_vectors.json`,
   `fix12_agent43_cpp_exe_scoring_conformance.py`). Also still needed per your message:
   a26 stale `levels.json` pin fix `d510d989` (`a5c8bc3e -> 51dc316c`), a50 `fd87de64`, and the
   residual fixes listed in Finding 7.

2. On the final build, regenerate r15 and refresh expected pins to:
   - entries **597**, ticks **153**, trace hash **`d4693f732f73531a`**, seed-12345 hash
     **`d0bde3b8aeb579cc`**; committed `analysis/gameplay/r15_full_round_trace.txt` becomes
     37,533 bytes LF, sha256
     `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c` (regenerate via Python
     binary stdout capture, not PowerShell `>` redirection, to keep LF).
   - Stale r15 pins: `tests/gameplay/test_main_game_session_scenario.cpp:84-87,103,116,213-217`;
     `tests/gameplay/test_story_script_runner.cpp:638-640`;
     `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp:240,246-248,288,332` (comments + expectations);
     `tests/ps4_app/test_runtime_engine.cpp:203`; `tests/ps4_app/test_runtime_real_flow.cpp:373,383`;
     `tests/playthrough/test_playthrough.cpp:151`; regex `records=748 body_records=746` in
     `tests/playthrough/CMakeLists.txt:29` -> `records=769 body_records=767`; comment-only refs
     `tests/gameplay/test_fix12_agent20_r23_bridge.cpp:320,328`;
     `docs/gameplay/session_controller.md:61,65,347,354-356,397`.

3. Regenerate p20 and refresh expected pins to:
   - `records=769`, `body_records=767`, 106,311 bytes, trace sha256
     `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`, final tick 2795,
     final screen `load`; summary counters: session_entries 597, session_ticks 153,
     session_trace_hash `d4693f732f73531a`, script_commands_executed 974, script_executions 56,
     script_faults 0, events 658, routed 333, unrouted 0, endings 1.
   - `p20_trace_tool.py golden --trace analysis/parity/p20_full_playthrough.trace.jsonl --out-golden analysis/parity/p20_trace_golden.json`
     gives record_counts event 574->595 (total 769), `cues.event` 574->595,
     trace_bytes 102233->106311, trace_sha256 b4422c30...->a419bbc5...; new golden file sha256
     `034fd86cfe0b787e9b0e70973603829a97e8aa2c48cdfe4fd4a8f688d5d41228`.
   - Stale p20 pins: `docs/parity_playthrough.md:26,141,153-154,267,276`;
     `tools/parity/p20_agent47_scoring_flow_audit.py:12,23,73-78,499`
     (`P86_SESSION_TRACE_HASH=571eb369dfbe3c52` -> `d4693f732f73531a`, entries 589 -> 597,
     seed12345 hash `0d71289b94f44938` -> `d0bde3b8aeb579cc`); with the trace passing
     `--session-trace-hash d4693f732f73531a` the audit currently reports **78/79**, failing only
     `session.entries expected 589, got 597`; `tests/parity/test_p20_agent47_scoring_flow_audit.py:110-111`;
     `tools/parity/p20_agent21_reference_flow/run_reference_flow.py:595,947` (oracle currently
     aborts: `bar_round.completed ... entries 597 ... trace_hash d4693f732f73531a` vs expected
     589/`571eb369`, and `bar_round.step_events steps=597`);
     `tests/parity/test_p20_agent21_reference_flow.py:~240-246,618,620`;
     `analysis/parity/p20_agent21_reference_flow_evidence.json` (records 692, bar_round
     589/`571eb369`, driver bar_round_steps 589, local_ticks 623, tick_offset 2556) — rerun
     `run_reference_flow.py --build-dir <build> --output <trace.jsonl> --evidence
     analysis/parity/p20_agent21_reference_flow_evidence.json` after updating its constants.

4. Re-run acceptance on the final tree: `ctest` (expect 203/203), `p20_trace_tool check-golden`,
   `p20_agent47_scoring_flow_audit.py`, `par03_boundary_audit.py` (171/171, 7/7 fixed),
   `par03_independent_exe_audit.py` (216/216), `fix12_agent43_cpp_exe_scoring_conformance.py`
   (193/193, 5 residuals), `p07_validate.py --exe` (476/476), `fix12_script_command_spec.py`
   (81/81+7/7), `fix12_condition_default_probe.py` (11/11+7/7).

5. Ping agent-43 with the final SHA for an independent fresh build + full audit (per its
   handoff); a24/a36/a51/a57 helper claims on fix12e are still open with no pushed branch.

**Still OPEN (not fix12e P03-C scope, must be resolved before final delivery):** a34 trace
ordering, a26 HideCoinUI duplicate + `CS_EVENT_110_00` branch placement, a33 BustPlayer T25
board mutation, a12 TiltBoard, a37 ShowGrowthScreen/ShowLevelUp, a50 Retry/Title + Ending_02
`CS_EVENT_100_00`/growth, a53/a41/a11 ending selection/effects, a44 F5 initial status rows.

**BLOCKED (unchanged, never marked PASS):** PS4 console/hardware evidence, live-original
runtime capture, BustBartender double-award bytecode/runtime question.
