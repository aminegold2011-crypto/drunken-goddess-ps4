# fix12a helper agent-6 — HideCoinUI occurrence placement in the decoded result-script order

Task: `fix12a` (F1/F2 coin flow & reward wiring), helper of owner agent-25. Branch `agent-6/help-fix12a`,
based on `origin/agent-20/fix12` = `f6a226f7` (fetched 2027-01-01T10:28Z, which already contains
`bab0a457` = agent-44 r3 HideCoinUI occurrence-count fix from `44df03a8`, plus `944774aa` fix12c merge).

## Summary

Confirmed from the original decoded script bytecode (`analysis/gameplay/event_scripts_decoded.json`,
sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`) that `CS_EVENT_010_00` runs
`BP_ChobiCommand_HideCoinUI_C` twice with `HideOverkillBonus` **between** the two occurrences:
`HideCoinUI @20 -> HideOverkillBonus @21 -> HideCoinUI @41`. On base `f6a226f7` (and on agent-44's
r3 branch it descends from) both HideCoinUI emissions were looped back-to-back *before*
`HideOverkillBonus` (`368 HideCoinUI, 369 HideCoinUI, 370 HideOverkillBonus`), so the multiplicity was
fixed but the ordering was not. This branch adds `BattleCoinFlowPlan::hide_coin_ui_after_overkill_count`
(1 for `CS_EVENT_010_00`, 0 for all other scripts) and splits the session emission so the first
occurrence runs before `HideOverkillBonus` and the remaining decoded occurrence(s) run after it (before
`ShowLevelUp`/`StartSearchMode`). Result on `f6a226f7` full-round trace:
`364 ShowOverkillBonus -> 365 AddCoinBattleWin -> 368 HideCoinUI -> 369 HideOverkillBonus -> 370 HideCoinUI
-> 371 ShowLevelUp -> 372 StartSearchMode win=true` (exactly decoded order; presentation sink emits
`out_coin_ui(WB_MainGame)` twice around `hide_widget(WB_OverkillBonus)`, never `hide_widget(WB_MainGame)`).
Added ordering regression tests, an independent original-decoded-JSON vs port-source audit tool (93 checks,
4 unittests incl. negative mutations) and evidence. No pin literals or committed goldens were touched;
per a20's rule owner refreshes pins ONCE on the merged final head (see Handoff).

## Findings

- **Original script facts (confirmed, decoded JSON sha256 `4033434e...`):**
  - `CS_EVENT_010_00`: ShowOverkillBonus (nested under If_1 @7) -> AddCoinBattleWin @8 -> HideCoinUI
    export 35 @20 -> HideOverkillBonus @21 -> HideCoinUI export 36 @41 -> ShowLevelUp @44 ->
    StartSearchMode @46. HideCoinUI runs **twice**, 2nd occurrence **after** HideOverkillBonus.
  - `CS_Battle_Win`: ShowOverkillBonus (nested If_9 @25) -> AddCoinBattleWin @26 -> HideCoinUI
    export 126 @53 -> HideOverkillBonus @54 -> ShowLevelUp @60 -> StartSearchMode @66/@79/@92.
    Single HideCoinUI **before** HideOverkillBonus.
  - `CS_Battle_Draw`: AddCoinBattleWin @26 -> HideCoinUI export 27 @30 -> RestartMainGame @45.
    No HideOverkillBonus.
  - `CS_Search_GetKey_Gold` (export 32 @10) / `CS_Search_GetKey_Silver` (export 29 @10): single
    HideCoinUI. `CS_Battle_Lose`: StartSearchMode @18 only; no HideCoinUI, no AddCoinBattleWin.
- **Port mismatch on base `f6a226f7` (confirmed by source read and trace):**
  `src/gameplay/main_game_session.cpp` `apply_battle_result_script_commands` looped all
  `hide_coin_ui_count` occurrences before `HideOverkillBonus`; r15 full_round trace emitted
  `368 HideCoinUI, 369 HideCoinUI, 370 HideOverkillBonus` (agent-44's evidence JSON has the same
  consecutive rows 368/369). That contradicts decoded `@20 HideCoinUI, @21 HideOverkillBonus, @41 HideCoinUI`.
- **Base state note (confirmed, not introduced by this branch):** unmodified `f6a226f7` already fails 6
  ctest entries / 2 session tests (8 failed checks) purely on stale pin literals: pins expect
  `597 entries / a6ce4727d645f155` (seed 2026-12-29), `581e1b878bc2cfbb` (seed 12345),
  playthrough `769/767` sha `f1d10cba...`; base actually produces `598 entries / c187ff5fc44a2794`,
  `607f895985e17c6e`, playthrough `770/768` sha `bedc572f...`. Same 6 tests fail before and after this
  change; only hashes shift (598/153 unchanged). `tools/parity/fix12_pin_consistency_audit.py` (check mode)
  reports 22/39 pins stale plus 3 stale artifacts on this branch and the derived values below.
- **Peer interplay (confirmed from branch tips):** `origin/agent-34/help-fix12a` (`782f954f`) moves decoded
  command execution before `script_completed` (a46 finding C); `origin/agent-28/help-fix12a` (`60d3b6b2`)
  splits abort/fail callbacks. Both edit the same `main_game_session.cpp` result blocks and tests; neither is
  merged into `f6a226f7` yet, and `origin/agent-25/fix12a` was not pushed at fetch time. The new ordering
  assertions only compare relative order of `script_command` rows and presentation events (plus
  `RestartMainGame` before continuation), so they remain valid when a34 lands.

## Changes

- `src/gameplay/scoring.h`: new `BattleCoinFlowPlan::hide_coin_ui_after_overkill_count` (decoded count of
  HideCoinUI occurrences executed after HideOverkillBonus; legacy `runs_hide_coin_ui`/`hide_coin_ui_count`
  kept).
- `src/gameplay/scoring.cpp`: `plan_battle_coin_flow("CS_EVENT_010_00")` sets
  `hide_coin_ui_after_overkill_count = 1` (1 of 2 occurrences after HideOverkillBonus @21; Win/Draw/Gold/
  Silver/Lose keep 0).
- `src/gameplay/main_game_session.cpp` (`apply_battle_result_script_commands`): computes
  `hide_coin_ui_total` from `hide_coin_ui_count` (fallback `runs_hide_coin_ui`), `hide_coin_ui_after` clamped
  to `[0,total]`, runs `total-after` occurrences before `HideOverkillBonus` and `after` occurrences after it
  (still before `ShowLevelUp` / `StartSearchMode`). Each occurrence records `script_command ... HideCoinUI`
  and calls `out_coin_ui("WB_MainGame")` (BP_ChobiCommand_HideCoinUI_C -> OutCoinUI; never hides the widget).
- `tests/gameplay/test_main_game_session_results.cpp`: added `trace_indices` / `presentation_indices`;
  ordering assertions for BustBoth `CS_Battle_Draw` (`AddCoinBattleWin < HideCoinUI < RestartMainGame <
  restart_main_game`), BustBartender `CS_EVENT_010_00` trace and presentation order
  (`ShowOverkillBonus < AddCoinBattleWin < HideCoinUI#1 < HideOverkillBonus < HideCoinUI#2 < ShowLevelUp <
  StartSearchMode`; `out_coin_ui#1 < hide_widget WB_OverkillBonus < out_coin_ui#2 < show_widget
  WB_LevelUpOk`), and BustBartender `CS_Battle_Win` order (`AddCoinBattleWin < HideCoinUI <
  HideOverkillBonus < ShowLevelUp < StartSearchMode`).
- `tests/gameplay/test_scoring.cpp`: asserts `hide_coin_ui_after_overkill_count` = 1 for `CS_EVENT_010_00`
  and 0 for Win/Draw/Gold/Silver/Lose.
- `tools/parity/fix12_agent6_coin_flow_order_audit.py` (new): stdlib-only deterministic audit reading the
  original decoded JSON (`analysis/gameplay/event_scripts_decoded.json`) and the port sources; 93 checks
  covering decoded occurrence indices/exports/order, `BattleCoinFlowPlan` flags/counts per script, and the
  emission order in `apply_battle_result_script_commands`. Exit 0 only if all pass.
- `tests/parity/test_fix12_agent6_coin_flow_order_audit.py` (new): 4 unittests (repo pass + pinned decoded
  facts, deterministic JSON, negative mutations: count 2->1 and placing the 2nd occurrence before
  HideOverkillBonus are both detected).
- `reports/evidence/fix12a/agent-6/`: `coin_flow_order_audit.json/.txt`,
  `coin_flow_order_audit_unittest.txt`, `baseline_vs_fix_summary.md`,
  `r15_full_round_bustbartender_rows.txt`, `playthrough_bustbartender_rows.jsonl`,
  `session_tests_fix12a_rows.txt`, `pin_consistency_audit_check.json/.txt`.

## Verification

Environment: Windows x64, g++ (MinGW-Builds x86_64-posix-seh-rev2) 14.2.0, CMake 3.31.6, Ninja 1.13.2,
Python 3.12.10. Build dir `C:\dgps4-a6\work\build_fix12a_a6` configured with
`cmake -S work\wt_fix12a_a6 -B work\build_fix12a_a6 -G Ninja -DCMAKE_BUILD_TYPE=Release
-DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON`.

- **Build:** `cmake --build work\build_fix12a_a6 -j 12` -> exit 0 on base `f6a226f7` (79 targets) and after
  this change (74 targets).
- **Baseline ctest on unmodified `f6a226f7`:** `ctest --test-dir work\build_fix12a_a6 --output-on-failure -j 8`
  -> `97% tests passed, 6 tests failed out of 204`: 139 `gameplay.session_controller`,
  188 `dg_ps4_runtime_real_flow_tests`, 189 `dg_ps4_runtime_engine_tests`,
  193 `dg_fix12_agent51_overkill_bridge_tests`, 202 `dg_playthrough_tests`, 203 `dg_playthrough_cli`.
  All six are inherited stale pin literals (expected 597 entries / hash `a6ce4727d645f155`, seed 12345
  `581e1b878bc2cfbb`, playthrough 769/767; actual 598 / `c187ff5fc44a2794`, `607f895985e17c6e`,
  `bedc572f...`). `dg_gameplay_session_tests.exe`: `Summary: 55/57 tests passed, 8 failed checks` (only the
  2 stale-pin tests `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner` 2 checks and
  `r15_full_round_scenario_golden` 6 checks).
- **ctest with this change:** same command -> `97% tests passed, 6 tests failed out of 204` with the exact
  same six test IDs (no new failures); `gameplay.scoring`, `gameplay.scoring_recovered`,
  `gameplay.fix12_agent20_r23_bridge`, `gameplay.fix12_agent12_board_state`, `gameplay.scoring_ui*` pass.
  `dg_gameplay_session_tests.exe`: `Summary: 55/57 tests passed, 8 failed checks` (same 2 stale-pin tests);
  `[ OK ] fix12_bust_both_draw_coin_flow_deferred`, `[ OK ] fix12_bustbartender_result_lifecycle_and_script_choice`,
  `[ OK ] fix12_bust_player_*` (see `session_tests_fix12a_rows.txt`).
- **Trace actuals with this change** (`dg_gameplay_session_trace.exe full_round`):
  seed 20261229: 598 entries, 153 ticks, hash `4ad6ae2c8637439e`, bytes 37580, sha256
  `2441e617c33e110ca04386a78644bbc7308aa0bc92c2a05779a11e9913404c76`; rows 364 ShowOverkillBonus,
  365 AddCoinBattleWin, 368 HideCoinUI, 369 HideOverkillBonus, 370 HideCoinUI, 371 ShowLevelUp,
  372 StartSearchMode win=true. seed 12345: 598 entries, 153 ticks, hash `9f16b80cca8bae20`, bytes 37580,
  sha256 `c705f13c985511169482a89699e42c1a471d551ba9ef3bd5b446a741b78bb1ef`. (Baseline hashes were
  `c187ff5fc44a2794` / `607f895985e17c6e`; counts unchanged.)
- **Playthrough with this change** (`dg_playthrough.exe --repo-root work\wt_fix12a_a6 --out <dir> --trace
  <dir>\trace.jsonl`): `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load
  sha256=8b0c30bc5918de250e8db4fa2647f05c4481e1f5693f5adf81215bb712bccb14` (baseline sha
  `bedc572f...`, still 770/768); rows at tick 2590: seq 368 HideCoinUI, seq 369 HideOverkillBonus,
  seq 370 HideCoinUI (`playthrough_bustbartender_rows.jsonl`).
- **Original-decoded audit tool:** `python tools\parity\fix12_agent6_coin_flow_order_audit.py` ->
  `PASS: 93/93 checks decoded_sha256=4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`.
  `python tests\parity\test_fix12_agent6_coin_flow_order_audit.py -v` -> Ran 4 tests, OK.
- **Pin consistency audit (check mode, no edits):** `python tools\parity\fix12_pin_consistency_audit.py
  --repo-root . --build-dir C:\dgps4-a6\work\build_fix12a_a6` -> exit 1 verdict FAIL: 39 pins checked,
  22 stale/missing, 3 stale artifacts, 5 advisory reference-flow pins, 10 legacy literals. Derived values:
  entries 598 / ticks 153 / hash `4ad6ae2c8637439e`, seed 12345 `9f16b80cca8bae20`, playthrough 770/768 sha
  `8b0c30bc...`; counters `script_executions=56`, `script_commands_executed=974`.
- **No placeholder/recorded-only change:** the presentation sink call `out_coin_ui("WB_MainGame")` already
  existed and is executed per decoded occurrence; the audit tool asserts `hide_widget("WB_MainGame")` is
  never used in the result script path.

## Handoff / Next steps

- Owner a25 / a20: merge or cherry-pick branch `agent-6/help-fix12a` (single commit on top of `f6a226f7`).
  If a34 (`782f954f`) or a28 (`60d3b6b2`) landed first, the only expected conflicts are in the
  BustBartender/BustBoth test functions (assertions are additive) and the
  `apply_battle_result_script_commands` function body (change is local to the HideCoinUI/HideOverkillBonus
  block and independent of a34's `script_completed` placement: the relative order among
  ShowOverkillBonus/AddCoinBattleWin/HideCoinUI/HideOverkillBonus/HideCoinUI/ShowLevelUp/StartSearchMode is
  unchanged, and no assertion depends on `script_completed` vs command order).
- Owner a20: after ALL fix12a helper slices are merged on the final head, run
  `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir <final build> --refresh`
  once (the same tool reports 22 stale pins + 3 stale artifacts on this branch alone, and a34/a28 will
  change hashes/counts again). This branch intentionally keeps every committed pin and golden unchanged.
- Residual / scope limits: no PS4 hardware involved; no original shipping exe run was required or performed
  for this slice (facts derived from committed decoded UE bytecode JSON with pinned sha256). PS4 console
  verification remains out of scope (console-PENDING).
