# fix12 — agent-47 helper: combined candidate (a20 F1/F2 union merged into a57 R3 F3/F4/F5/F7)

## Summary

Merged `origin/agent-20/help-fix12` (`f973d763`, F1/F2 union: a50 corrected
MarkFamWon polarity `0x144e0d530`, a30 Kismet gates `b_is_recover_coin_flip`
default false, HideOverlay/Overkill/HideCoinUI decoded commands, unreachable
`CurveFloat_WinItemDrop` dropped) into `origin/agent-57/help-fix12` (`768861d9`,
R3 = a13 r2 F3/F4 async coin flip + a60 F7 Ending_01 + a18 F5 GameOver
lifecycle + a49 R2-3/R2-4 + a51 W1 overkill bridge). No branch before this had
both F1/F2 and F3/F4/F5/F7; the result is the first combined verified
candidate, with refreshed deterministic pins, goldens, docs, tests, and
evidence. `ctest` is **201/201 PASS**, a23's `fix12_lifecycle_probe` v2 is
**61/61 PASS**, and all host parity gates pass.

## Findings

Confirmed on the merged tree (host build + generated traces):

- **Corrected F2 polarity changes the round script set.** On a fresh save the
  first win returns TRUE from `MarkFamWon` (`0x144e0d530`), so T26 runs a
  single async `CS_EVENT_010_00` and `CS_Battle_Win` is **not** executed in
  the full round. Totals move from a57's 57 scripts / 1096 commands to
  **56 scripts / 56 executed / 56 completed / 974 decoded commands / 0
  faults**. Event counts: `script_events_dispatched=658`,
  `script_events_routed=333`, `unrouted=0`, dialogue=78, wait=13, play_se=17,
  play_bgm=6, stop_bgm=2, endings=1.
- **Session trace is deterministic and seed-sensitive.** seed 20261229: 597
  entries, 153 ticks, 15 visited states, hash `d4693f732f73531a`; seed 12345:
  597 entries, 153 ticks, hash `d0bde3b8aeb579cc`; same 57 transition counts
  (T01=1, T02=6, T03=6, T04=6, T05=6, T07=6, T09=3, T10=6, T11=3, T12=4,
  T13=1, T14=2, T20=2, T21=1, T23=1, T25=1, T26=1, G10=1).
- **HideCoinUI sink.** a20's `f973d763` exposed `PresentationService::
  call_widget_function(widget, function)`; a23's lifecycle probe v2 compiles
  only against `virtual void out_coin_ui(std::string_view)`. I migrated the
  merged candidate to `out_coin_ui("WB_MainGame")` (the a30/a4 probe-compat
  contract: `WB_MainGame_C::Out Coin UI()`, never `hide_widget(WB_MainGame)`),
  so probe v2 runs unmodified with `out_coin_ui_sink=yes` and passes 61/61
  including `hide_coin_ui_not_hide_wb_maingame=0`,
  `out_coin_ui:WB_MainGame >= 1`, command order AddCoinBattleWin -> HideCoinUI
  -> HideOverkillBonus -> ShowLevelUp -> StartSearchMode, and the
  `fam_already_won` -> `CS_Battle_Win` branch.
- **a57-era assertions conflicted with F2 semantics.** Seven tests pinned
  a57's 589/153/`571eb369dfbe3c52`, 57 scripts / 1096 commands, or expected
  `CS_Battle_Win` inside the round. Updated the pins and moved
  `CS_Battle_Win` assertions to a standalone decoded execution
  (`last_execution("CS_Battle_Win") == nullptr` in the round, exp 70
  StartSearchMode verified standalone), matching a20's F2-aware expectations.

Blocked / not confirmed here (do not read this report as PASS for these):

- **Original-exe checks are BLOCKED on this RDP** (`C:\dgps4-cache\original`
  absent). `p07_validate.py` ran offline (`OVERALL PASS`, 414/414 vectors,
  111/111 constants); its `--exe` mode, `par03_boundary_audit.py` and
  `par03_independent_exe_audit.py` (which live on other branches, not `main`)
  were not run against the original binary. Derived exe evidence relied on is
  the committed disassembly/evidence from a50 (`0x144e0d530`) and the exe
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  (base `0x140000000`).
- **F2 double-award question** (PopCoin vs AddCoinBattleWin) remains
  unresolved — needs live/original runtime capture (B_BP_BYTECODE /
  B_BUST_BRANCH / B_RUNTIME_CAPTURE).
- **Console / live-original parity** remains BLOCKED; this report only claims
  host-build/test/trace evidence.
- `par03` boundary audit tooling is not present on this branch; not run.

## Changes

- **Merge** of `f973d763` (a20 F1/F2 union) into `768861d9` (a57 R3), commit
  on `agent-47/help-fix12`. Conflict resolution:
  - `src/gameplay/main_game_session.h`: union of `recover_coin_flip_result/
    fix_result` + `bust_coin_flip_result/fix_result` accessors and F2
    `b_is_recover_coin_flip` fields; removed duplicate
    `bust_coin_flip_*` declarations; `mark_fam_won()` is `bool`.
  - `src/gameplay/main_game_session.cpp`, `runtime_engine.{h,cpp}`: kept a57's
    runtime engine (F3/F4/F5/F7 + W1 `gameplay_script_show_overkill_bonus_
    commands`) with a20's session/scoring logic; `out_coin_ui` sink migration
    (see Findings) in `main_game_session.h/.cpp`.
  - `src/gameplay/scoring.{h,cpp}`: a20's `runs_hide_overkill_bonus` /
    `BattleCoinFlowPlan` fields kept.
  - Reports/evidence introduced by the a20 merge (`reports/helpers/
    fix12-agent-20.md`, `-25`, `-30`, `-50`, `reports/evidence/fix12/
    agent20/`, `agent-50/`, `agent25/`) are the branch's own contents,
    unmodified by me.
- **Pins/goldens refreshed** for the merged tree:
  - `analysis/gameplay/r15_full_round_trace.txt`: 597 entries, 37,533 bytes
    LF, sha256 `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`.
  - `analysis/parity/p20_full_playthrough.trace.jsonl`: 769 records (767
    body), 106,311 bytes, sha256 `a419bbc5c4e0046e30c4cab21078041a25fc5af0b96
    42301750ffc682f8e8dd7`, final_tick 2795, final screen `load`,
    deterministic across two fresh runs; `session_entries=597`,
    `script_executions=56`, `script_commands_executed=974`.
  - `analysis/parity/p20_trace_golden.json` regenerated (2,596 bytes, sha256
    `62d9907f0d11d51fd3b2a83afb9c783066bdf3c05d81aae8e54efa6a9f09239d`).
  - `analysis/parity/p20_agent21_reference_flow_evidence.json`: 817 records,
    sha256 `6c3473508a39fdd9eaa91c5a23838f7bbf27089fee054db6d5c7307edb670125`,
    63/63 checks, `bar_round_steps=597`.
- **Tests/tools/docs updated** to the new pins and F2-aware expectations:
  `tests/gameplay/test_story_script_runner.cpp`,
  `test_main_game_session_scenario.cpp`,
  `test_main_game_session_results.cpp` (out_coin_ui event name),
  `test_fix12_agent20_r23_bridge.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`,
  `test_runtime_real_flow.cpp`, `test_fix12_agent51_overkill_bridge.cpp`,
  `tests/playthrough/test_playthrough.cpp`, `tests/playthrough/CMakeLists.txt`,
  `tools/parity/p20_agent47_scoring_flow_audit.py` + its unittest,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` + its
  unittest, `docs/gameplay/session_controller.md`, `docs/parity_playthrough.md`.
- **Evidence** under `reports/evidence/fix12/agent-47/`:
  `ctest_201.txt`, `p20_validate.json`, `p20_check_golden.json`,
  `p20_audit.txt/.json`, `playthrough_summary.json`,
  `reference_flow_evidence.json`, `merged_a20_a57_probe_v2.json/.txt`,
  `p07_validate_offline.txt`.

## Verification

All commands run on `C:\dgps4-a47\repo` and build dir
`C:\dgps4-a47\work\build-a47-merged` (Release, Ninja,
`C:/mingw64/bin/c++.exe`):

- `ninja -j 8`: exit 0, 0 errors.
- `ctest -j 8 --output-on-failure`: **100% tests passed, 0 tests failed out of
  201** (log: `reports/evidence/fix12/agent-47/ctest_201.txt`).
- `dg_gameplay_session_tests.exe`: 50/50 tests passed.
- `dg_gameplay_session_trace.exe full_round` (LF-normalized) → r15 trace
  above, verified 597 rows / 56 `script` / 56 `script_completed` / 57
  transitions.
- `dg_playthrough.exe` two fresh runs → `records=769 body_records=767
  final_tick=2795 final_screen=load` with identical sha256 `a419bbc5...`;
  counters as listed above (`playthrough_summary.json`).
- `python tools/parity/p20_trace_tool.py validate --trace
  analysis/parity/p20_full_playthrough.trace.jsonl --json`: PASS.
- `python tools/parity/p20_trace_tool.py check-golden ...`: `PASS
  golden=p20.full_playthrough trace_sha256=a419bbc5... bytes=106311
  records=769`.
- `python tools/parity/p20_agent47_scoring_flow_audit.py --trace ...`:
  `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions
  conform)`; `python -m unittest tests.parity.test_p20_agent47_scoring_flow_
  audit`: 9 tests OK.
- `python tools/parity/p20_agent21_reference_flow/run_reference_flow.py
  --repo-root C:\dgps4-a47\repo --build-dir ...\build-a47-merged --runs 2`:
  `records=817 bytes=146282 sha256=6c347350... runs=2 deterministic=true
  checks=63 passed`; `python -m unittest
  tests.parity.test_p20_agent21_reference_flow`: 16 tests OK (save/load tick
  pins moved +618/+620 -> +626/+628 for the 8 added rows).
- `powershell -File a47_probe\run_probe.ps1 -BuildDir ...\build-a47-merged
  -CandidateRoot C:\dgps4-a47\repo` (a23 `fix12_lifecycle_probe` v2 from
  `b1dd7501`): `mark_fam_won_signature=bool out_coin_ui_sink=yes`, probe
  `{"checks":61,"passed":61,"failed":0}` across f5_gameover(8),
  f7_ending_01(6), f1_f7_bustboth_t27(11), f2_bustbartender_t26(18),
  f2_bustbartender_t26_fam_already_won(18).
- `python tools\gameplay\p07_validate.py`: hashes 5/5, vectors 414/414,
  dossier 30/30, constants 111/111, `OVERALL PASS` (offline; `--exe` skipped,
  original absent).

## Handoff / Next steps

- Integrators (a2/a14/a31/a51): this branch is ready to be consolidated as
  the combined fix12 candidate. Note the merged candidate now uses
  `PresentationService::out_coin_ui(std::string_view)` (not a20's
  `call_widget_function`), matching a23 probe v2 / a4's expected sink; a20's
  report text still describes `call_widget_function`, so update the
  consolidated report wording accordingly. a30's probe-compat task on a20 is
  therefore already satisfied in this merge.
- Remaining BLOCKED items for the owner/consolidator: original-exe
  `p07_validate --exe` / par03 boundary audits on a machine with
  `C:\dgps4-cache\original`; F2 double-award question (PopCoin vs
  AddCoinBattleWin) and console/live-original capture parity.
- Do not mark par03/fix12 overall done from this helper report alone; this is
  host verification of the combined candidate only.
