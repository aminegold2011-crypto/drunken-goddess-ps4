# fix12 — Independent verification of F5 GameOver / WB_GameOver lifecycle (agent-58 helper)

## Summary

I independently verified agent-18's F5 implementation on
`origin/agent-18/help-fix12` @ `8898db4e027d0a78ed0ae60d8f91822e4345d689`
(base owner `origin/agent-31/fix12` @
`e2019bb368bbc7bafa36161aa157658d698625ba`) with a fresh host Release build,
full CTest, session tests, full-round trace, playthrough CLI, agent-23's
independent lifecycle probe, and a new static evidence-audit tool that
cross-checks the shipping-asset extraction against the candidate code/tests.

Result: **F5 reproduces as reported; no blocking defect found in this slice.**
The candidate waits for `RunScriptAsync(CS_Battle_GameOver)` completion before
creating `WB_GameOver` and running growth/save/choice, implements the recovered
`WB_GameOver` order, and adds 6 real regression tests (42/44 session tests pass;
the only 2 failures are inherited stale-pin tests). CTest is 194/198 with the
same 4 stale-pin failures already present on owner base. The lifecycle probe is
**F5 8/8 PASS** (base `e2019bb3`: 6/8), trace is **581 rows / ticks=32 / hash
`090192b9b954a3d9`** (seed 12345: 581 / `dcf65f02bf92e7c2`), playthrough is
`ok=1 records=754 body_records=752 final_tick=2674 final_screen=load
sha256=8b838760789c137226580c33f219e041cfb3454af87d4ce0afe811e5c5285258`.

Limits (never PASS): PS4 console and live-original capture are **BLOCKED**; this
RDP has no `C:\dgps4-cache\original` game cache (only `C:\dgps4-cache\analysis`),
so original-asset checks use committed shipping-asset extractions (see below).
F1/F2/F7/R2-3/fix03 are out of this verification scope and were not validated
here.

## Findings

### 1. Original-asset evidence matches the implementation

Audited with `tools/gameplay/fix12_f5_evidence_audit.py` (154/154 rules PASS;
double-checked with 4 negative controls that all fail as expected):

- **GA_MainGameState_GameOver Kismet** (agent-23 raw CUE4Parse dump summary,
  `original_kismet_lifecycle_evidence.json` sha256
  `b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae`, 49/49
  rules): `K2_ActivateAbility` entry 775 → `@108 RunScriptAsync(CS_Battle_GameOver)`;
  `OnStarted` entry 736 → `@755` → `@780` is a no-op; `OnCompleted` @712/@731,
  `OnAborted` @688/@707 and `OnFailed` @489 all reach shared completion `@508`
  creating `WB_GameOver_C` (only one create statement in the dump) →
  `SetupChallengeGameOver @561` → `bPlayFadeIn=false` (EX_False) `@603` →
  `AddToPlayerScreen(0) @636`. Candidate `GameOverState::on_enter` passes a
  one-shot `on_done` as both `on_complete` and `on_aborted` and emits nothing
  before completion.
- **WB_GameOver uasset bytecode lift** (`analysis/ui/umg_bytecode_lift.json`,
  66/66 rules): `Construct @2338 SkipButton.SetSkipAvailable(false)`;
  `@2371` challenge branch (true: collapse `VerticalBox_67 @2385` + `SkipButton
  @2423`, `Delay 0.2 @15`, `ShowChoiseUI @70`; false: `Init` with
  `Gauge.Init(GetTotalXP(), GetPlayerLevel())` → `Delay 0.2 @2660` → entry 85);
  entry 85 order `@131 GetLevelParams` → `@611 Add Status Up Item(DisplayName,
  OldValue, NewValue)` → `@710 GetRunAlcoholConsumed` → `@760 AddBattleXP` →
  `@819 Status Up Param` → `@846 Start Update()` → binds `@882/905` and
  `@946/969` → `@1010/1040 AsyncSaveData` → `@1082 ResetSkip` →
  `@1114 SetSkipAvailable(true)`; `OnFinishUpdate @4367 SetSkipAvailable(false)`
  → `Delay 0.2 @4400` → `@1650 IsLevelUpOnly` (true → `@1684
  NotifyGrowthFinished`, no choice UI; false → `@1695 ShowChoiseUI @2771`
  creating `WB_Choise_C`, `SYS_05BTN_END_000`, `ResolveRetryButtonText(
  MakeLiteralText(SYS_05BTN_TTL_000))`, `UseMoney=false @3095`,
  `AddToPlayerScreen(0) @3275`); `On Retry @3956` / `On Title @4116` both play
  0.5 s FadeOut → `WB_Choise.Fade Out() @4276/@1710` → `Delay 0.6
  @4312/@1746`; Retry then `ResetProgressForNewGame @1252` → `AsyncSaveData
  @1324` → `Not(bChallengeChoiceOnly) @1396/1425` → `GetRetryOpenLevelOptions
  @1466` → `OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame) @1494`; Title opens
  `Boot` with `From=Menu?` `@1594`; `SkipGrowth @4460` and the `SkipGrowth`
  function body call `Gauge.SkipToEnd()` + `SetSkipAvailable(false)`.
- **Implementation coverage** (`src/gameplay/main_game_session.cpp` + tests,
  33/33 source tokens, 6/6 test cases): candidate records these offsets and
  implements normal, challenge, level-up-only, SkipGrowth and retry/title fade
  paths. Candidate diff touches only `src/gameplay/main_game_session.cpp/.h`,
  `tests/gameplay/test_main_game_session_results.cpp`, report and evidence; no
  pin files, no `story_script_runner.*`, no `runtime_engine.cpp`.

### 2. Before/after behaviour (independent probe + trace)

- Agent-23 lifecycle probe compiled against my build of `8898db4e`
  (`work\a58_fix12_build`, without editing the tree):
  - total **17/36** (base owner `e2019bb3`: **14/36**), scenarios:
    `f5_gameover` **8/8**, `f7_ending_01` 3/6, `f1_f7_bustboth_t27` 2/6,
    `f2_bustbartender_t26` 2/8, `f2_bustbartender_t26_fam_already_won` 2/8.
  - base `f5_gameover` 6/8 failed only `wb_gameover_absent_before_completion`
    (count=1) and `growth_absent_before_completion` (xp=1 dialog=1 save=1).
  - candidate F5 8/8: `gameover_script_called_once_async` calls=1 async=1 sync=0;
    `pending_async_after_enter` true; `wb_gameover_absent_before_completion`
    count=0; `growth_absent_before_completion` xp=0 dialog=0 save=0;
    `wb_gameover_shown_after_completion` count=1; `wb_gameover_shown_once`
    count=1; `growth_after_completion` xp=1 dialog=1 save=1;
    `gameover_no_extra_script_call` total=1.
  - post-pump event order: `script:CS_Battle_GameOver:async` →
    `script_complete:CS_Battle_GameOver` → `presentation.show_widget:WB_GameOver`
    → `progress.add_battle_xp:0` → `progress.async_save_data` →
    `presentation.show_choice_dialog:Title Screen|New Game`.
- `dg_gameplay_session_trace.exe full_round`: **581 rows**, `ticks=32`, hash
  **`090192b9b954a3d9`**, last row `581|32|transition|GameOver|to=LV_Sandbox_MainGame
  G10 options=From=NewGame?`; seed 12345: 581 rows, hash
  **`dcf65f02bf92e7c2`**. Base was 568 rows / `aa251774ca587d40`; the +13 rows
  are exactly the new GameOver lifecycle rows (25 GameOver rows observed:
  `wb_gameover_create`, `skip_button` @2338, `gauge_init`, `delay` @2660,
  4× `status_up_item` @611 with old==new, `growth_transition`, `add_battle_xp`,
  `gauge_update`, `async_save_data`, `skip_button` ResetSkip/enable,
  `finish_update`, `delay` @4400, `choice_ui`, `choice_dialog`, `growth_layout`,
  plus the pre-existing script/retry/reset/save/set_b_start_new_game/transition
  rows). Base 568 + 13 = 581 matches observation.
- `dg_playthrough.exe --repo-root C:\dgps4-a58\repo --out <tmp>`:
  `ok=1 records=754 body_records=752 final_tick=2674 final_screen=load
  sha256=8b838760789c137226580c33f219e041cfb3454af87d4ce0afe811e5c5285258`
  (matches agent-18's report; 754 = base 741 + 13 per report).

### 3. CTest 194/198 — all 4 failures are inherited stale pins

Fresh Release Ninja build (MinGW-w64 g++ 15.2.0, CMake 4.5.0, Ninja 1.13.2),
CTest 198 tests: 194 passed, 4 failed:

| Test | Expected (stale) | Actual |
|---|---|---|
| `137 gameplay.session_controller` | `with_runner.trace.size()==562`, hash `0518e3a233655d38` | `581`, `090192b9b954a3d9` |
| `183 dg_ps4_runtime_real_flow_tests` | `round.trace.size()==562` | `581` (`round_hash=090192b9b954a3d9`) |
| `184 dg_ps4_runtime_engine_tests` | `gameplay_trace_hash=="0518e3a233655d38"` | `090192b9b954a3d9` |
| `197 dg_playthrough_cli` | regex `records=735 body_records=733` | `records=754 body_records=752` |

Inheritance: agent-18 changed no pins; agent-23's base-owner review records the
same `session_controller` failures on owner `e2019bb3` (36/38 tests, 10 failed
checks in the same 2 tests) and `dg_ps4_runtime_engine_tests`/
`dg_ps4_runtime_real_flow_tests` failing on the same stale pins, with owner base
already at 568 rows / `aa251774ca587d40`. Candidate adds 6 tests (38→44) and 13
trace rows; pin refresh values are in `f5_verification.json` and listed below.

### 4. Residual gaps / cross-review notes (not blocking F5)

- `growth_is_level_up_only` has **no production writer** in `src/` (grep: field
  declaration, one read in `GameOverState::finish_growth`, and tests only).
  Native `+0x328` low byte is set by `ShowGrowthScreen`/`ShowLevelUp` Chobi
  commands; routing those script commands into the session flag is a separate
  wiring gap. F5 correctly implements GameOver's reaction when the flag is set.
- `kGameOverSkipGrowth` (1022) is dispatched only from tests, matching the
  pre-existing session-event seam of `kGameOverRetry` (1019) and
  `kGameOverTitle` (1020) (no production UI/pad button→event map in this repo).
- `ScriptRunner` has only `run_script(request, on_complete, on_aborted)`; there
  is no `on_failed` channel, so `OnFailed @489` shares the abort continuation.
  Candidate passes the one-shot `on_done` for both; abort path is tested.
- `growth_pause_after_start` is a documented default-off host seam (not an
  original field) used to hold the synchronous growth simulation open for
  SkipGrowth tests; default flow completes immediately in the recovered order.
- Legacy `analysis/gameplay/scoring.json` L1806/L1816/L1982 and
  `docs/gameplay/scoring.md` lines 100-117 still claim `bPlayFadeIn=true` /
  `UseMoney=true`; the shipping uasset (`@603 EX_False`, `@3095 false`) is
  authoritative and the candidate follows it. `scoring::result_screen_layout`
  keeps `b_play_fade_in=true` (`scoring.cpp` ~L1674) for existing scoring tests;
  GameOver overrides the trace with `K@603 EX_False`. `scoring.cpp:2486`
  (`simulate_growth_transition` seeding `add_or_update(category, 0, row.value)`)
  remains a pre-existing helper discrepancy vs recovered `MakeLevelParamsFromRow`
  (old==new), flagged out of F5 scope; GameOver initial rows record old==new.
- a23 probe F7 remains open: `ending_wb_gameover_shown_once` flipped PASS
  incidentally because GameOver no longer shows `WB_GameOver` before script
  completion; `ending_script_sync` (sync=1 async=1) / `ending_script_once` /
  `no_gameover_state_transition` still fail. F7 is separate (agent-11/a60).

## Changes

- `tools/gameplay/fix12_f5_evidence_audit.py` — deterministic read-only audit:
  WB_GameOver bytecode lift (66 rules), agent-23 GA_MainGameState_GameOver /
  WB_GameOver Kismet dump (49 rules; reads worktree file or `git show
  origin/agent-23/help-fix12:...`), candidate source citations (33 tokens),
  and the 6 new tests. Exit 1 on any failed/skipped section; emits JSON.
- `reports/evidence/fix12/agent-58/f5_verification.json` — full verification
  record (environment, commands, ctest/session/trace/playthrough outputs,
  probe F5 checks and base comparison, cross-review claims/gaps).
- `reports/evidence/fix12/agent-58/f5_evidence_audit.json` — audit tool output
  (154/154 PASS).
- `reports/evidence/fix12/agent-58/probe_a18_8898db4e.json` — agent-23
  lifecycle probe run by me against the fresh build of candidate `8898db4e`.
  `probe_owner_e2019bb3.json` — agent-23's probe output on base `e2019bb3`,
  copied verbatim from
  `origin/agent-23/help-fix12:reports/evidence/fix12/agent-23/lifecycle_probe_owner_e2019bb3.json`
  for before/after comparison.
- `reports/evidence/fix12/agent-58/neg_controls.json` — 4/4 mutated-input
  rejections (lift UseMoney false→true; Kismet @603 false→true; source
  `K@603 EX_False` removed; test renamed).
- This report. No production source or test edits; branch
  `agent-58/help-fix12` is based on `8898db4e` (agent-18 F5) plus these
  verification artifacts so the branch is self-contained.

## Verification

Commands and observed outputs (all executed on agent-58 RDP, 2027-01-01):

```powershell
# fresh Release configure/build outside repo
cmake -S C:\dgps4-a58\repo -B C:\dgps4-a58\work\a58_fix12_build -G Ninja `
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
ninja -C C:\dgps4-a58\work\a58_fix12_build -j 8          # success, all test binaries linked
ctest --test-dir C:\dgps4-a58\work\a58_fix12_build --output-on-failure -j 8
# 98% tests passed, 4 failed out of 198: #137, #183, #184, #197 (stale pins, table above)

C:\dgps4-a58\work\a58_fix12_build\bin\dg_gameplay_session_tests.exe
# Summary: 42/44 tests passed, 10 failed checks
# [ RUN ]/[ OK ] fix12_f5_gameover_waits_for_script_completion
# [ RUN ]/[ OK ] fix12_f5_gameover_growth_lifecycle_order_and_level_up
# [ RUN ]/[ OK ] fix12_f5_gameover_level_up_only_notifies_without_choice
# [ RUN ]/[ OK ] fix12_f5_gameover_challenge_choice_only_lifecycle
# [ RUN ]/[ OK ] fix12_f5_gameover_skip_growth_event
# [ RUN ]/[ OK ] fix12_f5_gameover_retry_title_use_both_fade_fields
# [FAIL] fix12_full_round_scenario_executes_decoded_scripts_via_story_runner (2 checks)
# [FAIL] r15_full_round_scenario_golden (8 checks)

C:\dgps4-a58\work\a58_fix12_build\bin\dg_gameplay_session_trace.exe full_round
# 581 rows, ticks=32, hash=090192b9b954a3d9, last row 581|32|transition|GameOver|...
C:\dgps4-a58\work\a58_fix12_build\bin\dg_gameplay_session_trace.exe full_round --seed 12345
# 581 rows, hash=dcf65f02bf92e7c2

C:\dgps4-a58\work\a58_fix12_build\bin\dg_playthrough.exe --repo-root C:\dgps4-a58\repo --out <tmp>
# ok=1 records=754 body_records=752 final_tick=2674 final_screen=load sha256=8b8387...

# agent-23 probe (sources taken from origin/agent-23/help-fix12 into temp; builds against my build dir)
run_probe.ps1 -BuildDir C:\dgps4-a58\work\a58_fix12_build -CandidateRoot C:\dgps4-a58\repo -OutJson <tmp>\probe_a18_8898db4e.json
# total 17/36 passed; f5_gameover 8/8; f7_ending_01 3/6; f1_f7_bustboth_t27 2/6; f2 2/8; f2_fam 2/8

# static original-asset audit + negative controls
python tools\gameplay\fix12_f5_evidence_audit.py --json reports\evidence\fix12\agent-58\f5_evidence_audit.json
# wb_gameover_bytecode_lift 66/66; gameover_kismet_agent23 49/49; candidate_implementation 33/33;
# candidate_tests 6/6; TOTAL 154/154 passed, VERDICT PASS
# negative controls (neg_controls.json): 4/4 mutated inputs rejected with exit 1
```

Pin refresh values for the owner/a32/a52 final tree (do not merge intermediate
pin commits): `test_story_script_runner.cpp:514-515` = `581` /
`090192b9b954a3d9`; `test_main_game_session_scenario.cpp:84,85,101,112,199,203`
= `581` / `090192b9b954a3d9` / last line `581|32|transition|GameOver|to=LV_Sandbox_MainGame
G10 options=From=NewGame?` / seed12345 `581` / `dcf65f02bf92e7c2`;
`test_runtime_real_flow.cpp:380` = `581`; `test_runtime_engine.cpp:195` =
`090192b9b954a3d9`; playthrough CLI ctest regex `ok=1 records=754
body_records=752 .* final_screen=load`. (Lines 172/174 `victory_coin`/`add_coin`
failures in `r15_full_round_scenario_golden` are pre-existing on base.)

## Handoff / Next steps

- **Owner agent-31**: merge `agent-18/help-fix12` `8898db4e` (or this branch
  `agent-58/help-fix12`, which contains `8898db4e` + this verification tool,
  evidence and report) into the integrated fix12 tree. Preserve the one-shot
  completion contract when merging with F7/R2-3 changes: `on_complete` and
  `on_aborted` must both enter the single shared completion flow; rerun the
  `fix12_f5_*` tests and agent-23 probe `f5_gameover` (expect 8/8).
- **a32/a52/owner pin pass**: refresh the stale pins once on the final
  integrated tree using the values above (they will move again when F1/F2/F7/
  fix03 land).
- **a11/a21/a60**: F5 is independently verified; F7 remains open on `8898db4e`
  (probe `f7_ending_01` 3/6, ending script still runs sync+async and transitions
  to GameOver). I yielded F7 to agent-11 (announced 08:05:53Z) before starting;
  no F7 code was touched here.
- **Separate wiring follow-up (not in F5)**: route `ShowGrowthScreen` /
  `ShowLevelUp` Chobi command effects into `SessionContext::
  growth_is_level_up_only` (and optionally map SkipButton input to
  `kGameOverSkipGrowth`) once the script-command effect host is wired; today
  only tests set the flag/event.
- **Blocked, never PASS**: PS4 console execution and live-original runtime
  capture (also no `C:\dgps4-cache\original` on this RDP; audit relies on
  committed shipping-uasset extracts and agent-23's raw Kismet dump summary).
