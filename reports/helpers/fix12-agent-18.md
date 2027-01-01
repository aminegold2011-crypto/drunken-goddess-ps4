# fix12 - F5 GameOver enter / WB_GameOver lifecycle (agent-18 helper)

## Round 3 - independent original-exe audits via peer original cache (interim candidate a56; owner head pending)

### Round 3 Summary

Round 3 covers the original-exe-dependent verification leg that is BLOCKED on
agent-18's RDP (`C:\dgps4-cache\original` absent). Via SSH to peer **agent-15**
(original cache READY; shipping exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B)
an independent snapshot of the refreshed fix12 candidate
`origin/agent-56/help-fix12` @ `a9db40f0eea015403808bcf837bdcbab339e418a`
(F1/F2+F3/F4+F5+F7 merged tree; `git archive` 3,038 files / 245,053,440 B tar,
extracted to `C:\dgps4-a15\work\a18_verify\cand56`) was audited against the
original shipping artifacts and a **fresh cooked-data extraction** from the
original paks (`tools/gameplay/GameplayExtractor` from the candidate snapshot,
dotnet 11.0.101): `packages=3651 loadFailures=0 rootUnavailable=0`, `59 data
files + index.json`, `inScope=1294`, fresh `index.json` sha256
`6d350becf6a20e71068dd5af0510c194a49f8438e65943dbca5d38da901e0bad`.

Result on `a9db40f0` (interim candidate; owner agent-20 is integrating
`agent-20/fix12` and this section will be extended with the owner head):

| Audit | Command (peer agent-15, cwd = candidate snapshot) | Result |
|---|---|---|
| `par03_independent_exe_audit.py` (script from agent-15 @ `68d3eaf5`, sha256 `5dc44a07...0fec`) | `python par03_independent_exe_audit.py --exe <orig exe> --candidate-root cand56 --data-dir fresh\data\data --out out_par03_exe_audit_cand56.json` | **rc 0, PASS 216/216** (exe_identity 5/5, rodata 31/31, fresh_data_hash 24/24, source_of_truth 10/10, cooked_data 93/93, candidate_metadata 17/17, instruction_anchor 32/32, defect_anchor 4/4); fresh extraction vs candidate data: 0 mismatches on 23 checked data files |
| `tools/gameplay/p07_validate.py --exe` | `python tools\gameplay\p07_validate.py --exe <orig exe>` | **rc 0, OVERALL PASS**: data hashes 5/5, vectors 414/414 (units=30), dossier 30/30 (resolved=18 partial=12 blocked=0), constants 111/111, exe fingerprints 88/88 + data checks 14/14 |
| `tools/gameplay/p95_agent1_original_crossreview.py` | `python tools\gameplay\p95_agent1_original_crossreview.py --root cand56 --json-out out_p95_crossreview.json` | **rc 0, PASS 14 pass / 2 warn / 0 fail** of 16 |

Machine-readable evidence and raw artifacts:
`reports/evidence/fix12/agent18/r3/r3_exe_audits_cand56.json` plus
`par03_exe_audit_cand56.json` (sha256 `2930cb8f...3eff`),
`p07_validate_exe_cand56.log` (`6d9e4ae4...6364`),
`p95_crossreview_cand56.json` (`11c9fa0b...3ab`), and their logs.

### Round 3 Findings

- **Confirmed:** the refreshed fix12 candidate `a9db40f0` reproduces the
  original exe's scoring constants/rodata/instruction anchors against a fresh
  extraction of the original shipping paks (216/216 independent checks; 23/23
  fresh-vs-committed data file hashes equal) and the p07 model/dossier/vectors
  (414/414 vectors, 111/111 constants, 88/88 exe fingerprints, 14/14 data
  checks) — all read from the original exe by the audits themselves, not from
  committed pins.
- **Two confirmed static wiring gaps remain on `a9db40f0` (p95 cross-review
  WARNs, 0 FAIL):**
  1. `code.level_advance_and_rule_change_cost_wiring`: the recovered p87/U15
     level-advance and rule-change-cost APIs exist but are not called by
     `main_game_session.cpp`/`src/ps4_app`/`src/playthrough`. `ctx.game_level_index`
     has 0 writes in the session (stays 1), so levels 2-5 (reroll bases 20-50,
     per-level Fam tables, final-level hard modifiers) are never reached on the
     default session path; T13 rule-change accept never calls
     `pay_fam_rule_change_cost`; `search::check_level_advance` is only wired in
     the separate `event_runtime` condition provider. This is a p87/U15
     integration residual, not an F1-F8 regression. `agent-27` announced
     T12/T13 SuggestChangeRules recovery (covers the pay path); main-game
     `game_level_index` advance wiring is unclaimed and should become a follow-up
     board/task item unless the owner includes it.
  2. `code.reroll_cost_rule_multiplier_layer`: `handle_reroll` stacks
     `fam_session_spend_cost(MultiplyCostCoin x2/x3)` after native
     `GetRerollCost`, while `SessionContext::price_scale` is never written from
     `active_fam_rule_id` (stays 1.0f). Localized original text
     `SYS_01RUL_01_01/02_01` supports x2/x3 spend, but the native writer of
     `priceScale(+0x39c)` is unproven and other callers of
     `get_reroll_cost`/`get_fam_rule_change_cost` see unscaled costs. Same
     T12/T13/p87 integration area; report to owner rather than hiding.
- **Not claimed:** live original runtime capture and PS4 console verification
  remain **BLOCKED** (no hardware; static/host evidence only). `a9db40f0` is not
  the owner's final integration head; no claim is made about `agent-20/fix12`
  until it is pushed and audited.

### Round 3 Changes

- Additive evidence only (no source/behavior edits in this round):
  `reports/evidence/fix12/agent18/r3/` (summary JSON + raw audit JSON/log
  artifacts + fresh extraction log) and this Round 3 report section.

### Round 3 Verification

- Candidate: `origin/agent-56/help-fix12` @
  `a9db40f0eea015403808bcf837bdcbab339e418a`; snapshot 3,038 files;
  original exe on peer agent-15 sha256 `9c657b78...a082`, 151,393,064 B.
- Fresh extraction: `[scan] packages=3651 loadFailures=0 rootUnavailable=0
  warningsPackages=368 elapsed=9.6s`; `[write] ... 59 data files + index.json;
  inScope=1294`; `[summary] textTables=17 tables=3 scripts=127 soundWaves=890
  soundCues=5 system=11 refs=717 unresolved=3`.
- `par03_independent_exe_audit`: `checks=216 passed=216 failed=0 verdict=PASS`
  (rc 0); `fresh_vs_candidate_data_mismatch: 0`.
- `p07_validate --exe`: `OVERALL PASS` (rc 0).
- `p95_agent1_original_crossreview`: `SUMMARY verdict=PASS pass=14 warn=2
  fail=0 total=16` (rc 0), json sha256 `11c9fa0b...3ab`.
- Note: the first independent-audit invocation failed rc 2 because the
  extractor writes `<out>/data/tables/...` and `--data-dir` must point at
  `<out>/data/data`; corrected and re-run (rc 0). `capstone 5.0.7` was pip
  installed on agent-15 for the audit script.

### Round 3 Handoff / Next steps

- Owner **agent-20**: audit results above are for `a9db40f0` only. Push
  `agent-20/fix12` and agent-18 will re-run the same three exe audits plus the
  fresh-extraction hash compare on that head via agent-15.
- Owner/integrator: treat the two cross-review WARNs as confirmed residuals
  (do not claim p87 level progression/T13 cost wiring complete). `agent-27`
  covers T13 pay; assign/merge main-game `game_level_index` advance wiring
  separately (needs `TryAdvanceGameLevelOnRoundStart`/`SetCurrentGameLevel`
  semantics into `main_game_session` + refreshed r15/p20 pins).
- Console/live-original capture: **BLOCKED** (unchanged).

## Round 2 - verified merge of a13 r2 (F3/F4 + OnFailed + event-id fix) with F5

### Round 2 Summary

Round 1 delivered F5 on owner base `e2019bb3` (`8898db4e`). After delivery,
agent-57 found a real cross-branch integration defect: a13's
`kCoinFlipPressed = 1022` collided with F5's `kGameOverSkipGrowth = 1022`, so a
merged tree would silently alias a BustPlayer coin-flip press with GameOver
SkipGrowth. Round 2 resolves that on `agent-18/help-fix12`:

- Merged a13 round-2 `79316381` (a57 `7602f502` base + F3/F4 BustPlayer async
  coin flip + distinct `OnFailed` routing 8DE@41 no-op / 6F6C@349 ->
  `K2_EndAbility@368` + `kCoinFlipPressed` renumbered `1022 -> 1023`) into the
  F5 branch at merge commit `f2a9178b`; the only three conflicts were
  keep-both (`kGameOverSkipGrowth = 1022` next to `kCoinFlipPressed = 1023`,
  F5 `growth_is_level_up_only`/`growth_pause_after_start` next to F6
  `retry_*` fields, and both `event_type_name` cases).
- Extended the session event-id uniqueness guard in
  `tests/gameplay/test_main_game_session_evidence.cpp` to enumerate
  `kGameOverSkipGrowth` (==1022) and `kCoinFlipPressed` (==1023), assert
  `kGameOverSkipGrowth != kCoinFlipPressed`, and keep the pairwise uniqueness
  sweep over every session/core event id (`dg_gameplay_session_tests` 47/47).
- Refreshed every dependent golden/pin on the merged tree (`22005e89`,
  `35e1c532`): r15 589 entries / 153 ticks / `571eb369dfbe3c52` (seed12345
  589 / `0d71289b94f44938`; file 36,773 B LF sha256
  `3bc04f8a811676f9653ed9a57244f4aee46f5ec88af384b786862986a5e5818e`, last
  line `589|153|transition|GameOver|to=LV_Sandbox_MainGame G10
  options=From=NewGame?`); p20 playthrough 762 records / 760 body / 105,076 B
  / final_tick 2795 / sha256
  `1f0bf01b7fbc39bfd44ece7d404c380e2380e86ae2c3cc48d3d27862476c3db6`
  (two fresh runs byte-identical); p20 golden 2,596 B sha256
  `35958d2fdbd807754f7b78e4d763648b2273438145124ae4ad661305b2a84852`;
  agent-21 reference flow 809 records / 144,453 B / sha256
  `ead743e4a8991f67e4e6796df5e48c7768afee540620d615dfbbe38cde712d3c`
  (63/63 checks, runs=2 deterministic, save/load local ticks +13 -> 618/620);
  agent-47 scoring-flow audit pins `571eb369dfbe3c52`/589 and
  `0d71289b94f44938`/589 (79/79 PASS); `docs/gameplay/session_controller.md`
  and `docs/parity_playthrough.md` updated to the same pins.
- Machine-readable record:
  `reports/evidence/fix12/agent18/f5_r2_integration_evidence.json`.

### Round 2 Findings

- **Collision confirmed + fixed:** a13 r2 already moved `kCoinFlipPressed` to
  1023 and left 1022 for F5; the merge keeps both constants distinct and the
  extended guard now rejects any future alias covering both new IDs. Event
  names verified in tests: `kGameOverSkipGrowth` -> `GameOver.SkipGrowth`
  (WB_GameOver SkipButton OnSkipRequested @4460 -> SkipGrowth), and
  `kCoinFlipPressed` -> `BustPlayer.CoinFlip.Pressed` (GA_MainGameState_BustPlayer
  OnPressed @2078 -> Result @3628). No source logic of either slice changed by
  the merge beyond the three keep-both resolutions.
- **Guard against silent regressions:** the merge is a real integration proof,
  not a branch-tip claim: the merged library compiles clean, all 201 ctest
  targets pass, and both slices' behavior is exercised together (F5 8/8 on the
  a23 lifecycle probe; a13 F3/F4/OnFailed tests in `dg_gameplay_session_tests`
  47/47).
- **Trace delta explained:** F5 contributes +13 rows vs a13's 576-row golden
  (589 total; ticks stay 153 because the new GameOver lifecycle rows occur
  inside the existing completion tick), and p20 grows 749 -> 762 records
  (+13) / 102,188 -> 105,076 B while final tick stays 2795.
- **Pre-existing, not caused by this merge:** `tests/parity/test_p16_agent38_parity.py`
  fails 4 tests on this tree exactly as on base a13 `68e0ff0e` (search_flow
  producer `KeyError: 'coins'` from p06 oracle rejection of a 2nd skip;
  fam_flow golden stale after p87 D1 reroll cache no-store). agent-36/agent-24
  own the p16_agent38 corpus refresh; all other 341 parity tests pass
  (`Ran 345 tests, failures=4, skipped=5`).
- **Boundary audit unchanged:** par03 boundary audit (a60 `d99f2317` tool +
  `analysis/parity/par03_boundary_vectors.json`, 171 vectors) on the merged
  harness: `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=0/7 open=7 verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`
  (M1 1, M2 1, M3 1, M5 3, M6 1 open) - identical to base a13 r2 because
  fix03 (a15 `68d3eaf5`) is not part of this a57-derived tree.
- **Independent exe audit BLOCKED on this RDP:** `C:\dgps4-cache\original`
  is absent (`Test-Path` False), so `par03_independent_exe_audit.py` and any
  fresh original-exe byte extraction cannot run here; committed original
  extractions/Kismet evidence were used. Console/live-original capture remains
  BLOCKED and is never claimed PASS.

### Round 2 Changes

- Merge `f2a9178b` of `79316381` into `agent-18/help-fix12`
  (`src/gameplay/main_game_session.h/.cpp` conflicts resolved keep-both).
- `35e1c532`: `tests/gameplay/test_main_game_session_evidence.cpp` guard
  extended (`kGameOverSkipGrowth == 1022`, `kGameFlipPressed == 1023`,
  pairwise sweep includes both); `docs/gameplay/session_controller.md` and
  `docs/parity_playthrough.md` pin refresh.
- `22005e89`: refreshed pins/artifacts - `analysis/gameplay/r15_full_round_trace.txt`
  (589 rows), `analysis/parity/p20_full_playthrough.trace.jsonl` (762 records),
  `analysis/parity/p20_trace_golden.json` (2596 B), `analysis/parity/p20_agent21_reference_flow_evidence.json`
  (809 records), `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`
  oracle, `tools/parity/p20_agent47_scoring_flow_audit.py`, and tests
  `test_main_game_session_scenario.cpp` (589/571eb369dfbe3c52/seed
  0d71289b94f44938/last line 589), `test_story_script_runner.cpp`,
  `test_runtime_engine.cpp`, `test_runtime_real_flow.cpp`,
  `test_fix12_agent51_overkill_bridge.cpp`, `tests/playthrough/CMakeLists.txt`
  (records=762 body_records=760), `test_p20_agent21_reference_flow.py`
  (entries 589, hash, bar_round_steps 589, save/load ticks 618/620),
  `test_p20_agent47_scoring_flow_audit.py`.
- `reports/evidence/fix12/agent18/f5_r2_integration_evidence.json` (this
  round's verification record) and this report section.

### Round 2 Verification

Commands run on this RDP (`C:\dgps4-a18`, build `work\a18_build`, GCC 14.2.0
Release Ninja):

```
python bin\ps4-git.py start-task 18 fix12 --helper   (then reset to origin/agent-18/help-fix12 8898db4e)
git merge 79316381                                    -> 3 keep-both conflicts resolved, merge f2a9178b
cmake --build work\a18_build -j 8                     -> rc=0 (669 targets)
ctest --test-dir work\a18_build -j 8                  -> 100% tests passed, 0 failed out of 201
work\a18_build\bin\dg_gameplay_session_tests.exe      -> Summary: 47/47 tests passed, 0 failed checks
work\a18_build\bin\dg_gameplay_session_trace.exe full_round -> 589 rows, ticks=153, hash=571eb369dfbe3c52
  file 36,773 B, sha256 3BC04F8A811676F9653ED9A57244F4AEE46F5EC88AF384B786862986A5E5818E
  --seed 12345 -> hash=0d71289b94f44938
work\a18_build\bin\dg_playthrough.exe --repo-root repo --out work\a18_p20_run1 --trace ... --summary ...
  run1 == run2: ok=1 records=762 body_records=760 final_tick=2795 final_screen=load
  sha256=1f0bf01b7fbc39bfd44ece7d404c380e2380e86ae2c3cc48d3d27862476c3db6 bytes=105076
python tools\parity\p20_trace_tool.py validate       -> PASS records=762 sha256=1f0bf01b... bytes=105076
python tools\parity\p20_trace_tool.py check-golden   -> PASS golden=p20.full_playthrough trace_sha256=1f0bf01b...
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl
  -> 79/79 checks passed, RESULT: PASS
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --build-dir work\a18_build --runs 2
  -> records=809 bytes=144453 sha256=ead743e4... deterministic=true checks=63 passed
python -m unittest tests.parity.test_p20_agent21_reference_flow tests.parity.test_p20_agent47_scoring_flow_audit
  -> 25 tests OK (after save/load local tick +13 refresh 618/620)
python -m unittest discover -s tests/parity -p "test_*.py"
  -> Ran 345 tests, failures=4 (all test_p16_agent38_parity.py, pre-existing), skipped=5
work\a18_par03\par03_boundary_audit.py --harness work\a18_build\bin\dg_p16_agent5_scoring_conformance.exe ...
  -> boundary=171/171 pass (0 fail), defect_probes_fixed=0/7 open=7, BOUNDARY_PASS_KNOWN_DEFECTS_OPEN
work\a18_probe\run_probe.ps1 (a23)                    -> 36 checks 17 pass/19 fail; f5_gameover 8/8 PASS
python tools\parity\par03_independent_exe_audit.py    -> BLOCKED: C:\dgps4-cache\original absent on this RDP
```

### Round 2 Handoff / Next steps

- Owner a31 / integrators (a2/a20/a42/a47): `agent-18/help-fix12` is now a
  verified merge-ready candidate for the F3/F4 + F5 pair (base a57
  `7602f502` + a13 r2 `79316381` + F5 `8898db4e`), pins
  **589 / 153 / `571eb369dfbe3c52`**, p20 **762 / 105,076 B /
  `1f0bf01b...`**; merge or cherry-pick the three commits
  `f2a9178b`+`22005e89`+`35e1c532` onto the final combined tree and refresh
  pins once more after adding F1/F2/F7/F8.
- a13's `kCoinFlipPressed` must stay 1023 when merging; F5 keeps 1022. The
  guard in `test_main_game_session_evidence.cpp` enforces both values and
  pairwise uniqueness.
- Still open elsewhere (not this slice): F1/F2 (T27/T26 corrected semantics),
  F7 (Ending_01, a60), F8/F3/F4 cross-review (a16), fix03 M1/M2/M3/M5/M6
  defects, p16_agent38 corpus drift (a36/a24), original-exe/console capture
  BLOCKED.

## Summary

F5 is implemented on `agent-18/help-fix12` on top of owner branch
`origin/agent-31/fix12` @ `e2019bb368bbc7bafa36161aa157658d698625ba`.

Base port behaviour: `GameOverState::on_enter` immediately called
`show_widget("WB_GameOver")`, ran the growth simulation, showed the choice
dialog, saved and recorded `growth_layout` in the same synchronous tick as
`RunScriptAsync(CS_Battle_GameOver)` — no wait for the script callback, no
gauge/status-up/skip/reset lifecycle, no `IsLevelUpOnly` branch, no
`challenge_choice_only` collapse branch, and no `SkipGrowth` path.

Delivered behaviour:

- `WB_GameOver_C` and the whole growth flow are now driven only from the
  one-shot completion callback of `RunScriptAsync(CS_Battle_GameOver)`
  (`OnCompleted` / `OnAborted` / `OnFailed` all share Kismet block `@508`;
  `OnStarted` remains a no-op). A deferred `MemoryScriptRunner` produces no
  widget, XP, save or choice dialog until `pump()`/`abort_pending()`.
- Normal flow implements the shipped `WB_GameOver` bytecode order:
  `Construct @2338 SkipButton.SetSkipAvailable(false)` → `Init` →
  `Gauge.Init(GetTotalXP(), GetPlayerLevel()) L2466-2471` → `Delay(0.2) @2660`
  → main entry 85 `@131 GetLevelParams → @611 Add Status Up Item` →
  `growth_transition` → `@760 AddBattleXP` → `@846 Start Update` + bind
  `OnFinishUpdate @882/905` / `OnLevelUp @946/969` → `@1040 AsyncSaveData`
  → `@1082 ResetSkip` + `@1114 SetSkipAvailable(true)` → `OnLevelUp @4455/L2101`
  `GetLevelUpParamDiff` diff rows → `OnFinishUpdate @4367 SetSkipAvailable(false)`
  → `Delay(0.2) @4400` → entry 1650 `IsLevelUpOnly`: true → `@1684
  NotifyGrowthFinished` (no `WB_Choise`/choice UI); false → `@1695 ShowChoiseUI @2771`.
- `challenge_choice_only` (`bChallengeChoiceOnly=true` at `@2371`) takes the
  true branch: collapse `VerticalBox_67 @2385` + `SkipButton @2423`, `Delay(0.2)`
  L15 → L70 `ShowChoiseUI`; gauge init/update, `GetLevelParams`, `AddBattleXP`,
  `AsyncSaveData` and `ResetSkip` are bypassed.
- `SkipGrowth` (`session_events::kGameOverSkipGrowth = 1022`) performs
  `WB_GameOver_Gauge.SkipToEnd()` + `SkipButton.SetSkipAvailable(false)` and
  finishes through `OnFinishUpdate`/choice once; ignored before flow completion
  or when skip is unavailable/already finished.
- Retry/Title now consume/use both fade phases (0.5 s choice `FadeOut` +
  0.6 s `Delay`, recorded as `fade_out_choice=0.500000` alongside the existing
  `fade_out_delay=0.600000` prefix) and are only handled after `WB_Choise_C`
  exists (`flow->choice_shown`).
- Six new `DG_TEST` cases in `test_main_game_session_results.cpp`;
  `dg_gameplay_session_tests.exe` 42/44 tests pass (10 failed checks, all in
  the inherited stale trace-golden tests); the a23 independent lifecycle probe
  F5 scenario is 8/8 PASS (base `e2019bb3`: 6/8).

## Findings

### Original game evidence used

1. **GA_MainGameState_GameOver Kismet** — direct CUE4Parse extraction of the
   shipping uasset on `origin/agent-23/help-fix12`
   (`reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json`),
   matches a22 review (`gameover_lifecycle_review.md`):
   - `K2_ActivateAbility` entry 775 → 760 → 770 → `@108 RunScriptAsync(CS_Battle_GameOver)`;
     bind `OnStarted @192/215`, `OnCompleted @256/279`, `OnAborted @320/343`,
     `OnFailed @384/407`; `Activate @448`; invalid-return `@178` jumps `@780`.
   - `OnStarted` entry 736 → `@755` jump `@780` (no-op, no widget).
   - `OnCompleted` 712 → `@731` jump `@508`; `OnAborted` 688 → `@707` jump `@508`;
     `OnFailed` 489 falls through `@508`.
   - Shared completion `@508`: Create `WB_GameOver_C` → `SetupChallengeGameOver @561`
     → `WB_GameOver.bPlayFadeIn = false` (`@603 EX_False`) → `AddToPlayerScreen(0) @636`.
   - `SetupChallengeGameOver` native `0x144e65fd0` (p07): when the
     GI/subsystem/ChallengeCheck is true sets widget byte `+0x341 = 1` and
     invokes post actions; port mirrors `ctx.challenge_choice_only`.
2. **WB_GameOver UMG bytecode lift** (`analysis/ui/umg_bytecode_lift.json`,
   package `WB_GameOver`, extracted to `work\wb_gameover_pseudo.txt`):
   - Construct entry `2338`: `SkipButton->SetSkipAvailable(false)`; `@2371
     EX_JumpIfNot bChallengeChoiceOnly CodeOffset=2466`: false → `Init()`
     (`Gauge.Init(GetTotalXP(), GetPlayerLevel())` L2466-2471) → `bPlayFadeIn`
     branch (skipped because `@603` false) → L2660 `Delay(self, 0.2)` → entry 85.
     True → `@2385 VerticalBox_67.SetVisibility(1)`, `@2423
     SkipButton.SetVisibility(1)`, goto L15 `Delay(self, 0.2, skip(70))` →
     L70 `Show Choise UI()`.
   - Main entry 85: loop `@131 GetLevelParams(GetPlayerLevel())` → `@611 Add
     Status Up Item(DisplayName, OldValue, NewValue)` **before** `@680`/`@710
     GetRunAlcoholConsumed()` → `@760 AddBattleXP(...)` → `@819 Status Up Param`
     → `@846 WB_GameOver_Gauge.Start Update()` → bind `OnFinishUpdate @882/905`
     → bind `OnLevelUp @946/969` → `@1010/1040 AsyncSaveData()` → `@1082
     SkipButton->ResetSkip()` → `@1114 SkipButton->SetSkipAvailable(true)`.
   - `Add Status Up Item @3323`: map dedupe by category text; existing widget
     `Update(OldValue, NewValue)`; new → Create `WB_GameOver_StatusUp_C`, set
     Category/Text Old Value/New Value, `AddChildToVerticalBox(VerticalBox_StatusUpRoot)`;
     arrow/new and StatUp SE only when old != new.
   - `OnLevelUp` entry 4455 → goto L2715 → L2101 loop
     `GetLevelUpParamDiff(Old_Level, New_Level)` → `Add Status Up Item @1963`.
   - `SkipButton OnSkipRequested` entry 4460 → `SkipGrowth()`:
     `WB_GameOver_Gauge.SkipToEnd()` + `SkipButton->SetSkipAvailable(false)`.
   - `OnFinishUpdate` entry 4367: `SkipButton->SetSkipAvailable(false)` →
     `@4400 Delay(self, 0.2)` → entry 1650 `IsLevelUpOnly()`: true → `@1684
     NotifyGrowthFinished()` (NO choice UI); false → `@1695 Show Choise UI()`.
   - `ShowChoiseUI @2771`: Create `WB_Choise_C`; `Text_Left` =
     `SYS_05BTN_END_000`; `Text_Right` = `ResolveRetryButtonText(MakeLiteralText("SYS_05BTN_TTL_000"))`;
     `UseMoney=false @3095`; bind `OnPressedLeftFast → On Title`,
     `OnPressedRightFast → On Retry`; `AddToPlayerScreen(0) @3275`.
   - `On Retry` entry 3956: `NewPlayAnimationProxyObject(..., FadeOut, 0, 1, 0, 0.5)`
     → finished entry 4276 `WB_Choise.Fade Out()` → `@4312 Delay(0.6)` → entry
     1222 `ResetProgressForNewGame() @1252` → `AsyncSaveData() @1324` →
     `bStartNewGame = Not(bChallengeChoiceOnly) @1396/1425` →
     `GetRetryOpenLevelOptions() @1466` → `OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame", true, options) @1494`.
   - `On Title` entry 4116: same 0.5 s FadeOut → entry 1710 `WB_Choise.Fade Out()`
     → `Delay(0.6) @1746` → entry 1594 `OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Boot.Boot", true, "From=Menu?")`;
     no reset/save.
3. **Recovered level-param natives** (`docs/gameplay/scoring_recovered.md`
   H4/U04; `analysis/gameplay/scoring_recovered.json` L331/L736):
   `MakeLevelParamsFromRow 0x144e03bd0` (flag 0) emits all 4 descriptors with
   **old == new**; `MakeLevelUpParamDiff 0x144e03bf0/0x144e03c10` (flag 1) emits
   only changed descriptors. Therefore the initial `GetLevelParams` rows at
   `@611` are created with old==new (no arrow/SE); only `OnLevelUp` rows carry
   old→new diffs. The GameOver trace records this native semantics. Note:
   `scoring::simulate_growth_transition` still seeds its internal
   `GrowthStatusList` with `add_or_update(category, 0, row.value)` (old=0);
   that pre-existing scoring helper discrepancy was left untouched to avoid an
   out-of-slice collision, and is flagged for the scoring/fix03 owner.
4. **Legacy documentation conflicts (superseded, listed honestly)**:
   - `analysis/gameplay/scoring.json` L1806 `bPlayFadeIn: true`, L1816
     `UseMoney=true`, L1982 "OnFailed only" + `bPlayFadeIn=true`.
   - `docs/gameplay/scoring.md` lines 100-117: same stale `bPlayFadeIn=true` /
     `UseMoney=true` / OnFailed-only claims, and says Construct hides controls
     while still calling `Init` (contradicts `@2371` branch).
   - `kResultFlowJson` `game_over_choice.is_level_up_only` says "When
     IsLevelUpOnly is true NotifyGrowthFinished is skipped" (contradicts
     bytecode `@1650`: true → `NotifyGrowthFinished`, no choice UI).
   - Direct shipping uasset Kismet `@603 EX_False` and bytecode `@1650`/`@3095`
     supersede all of the above.
   - `scoring::result_screen_layout` keeps `b_play_fade_in = true` because
     `tests/gameplay/test_scoring.cpp` L917/931 assert it (cross-agent
     contract); GameOver records `b_play_fade_in=false bPlayFadeIn_source=K@603_EX_False`
     in its own trace.

### a22 F5 review checklist mapping

- F5-1 widget gating on async completion → one-shot `on_done` passed as both
  `on_complete` and `on_aborted`; `OnStarted` emits nothing.
- F5-2 gauge init/StartUpdate, OnLevelUp diff rows, 0.2 s finish delay → traced
  and ordered in `run_completion` / `finish_growth`.
- F5-3 IsLevelUpOnly → `notify_growth_finished` trace, no `choice_dialog` /
  `show_choice_dialog`, retry/title pass through.
- F5-4 skip button → Construct disable, `ResetSkip` before enable, OnFinishUpdate
  disable; `kGameOverSkipGrowth` runs `SkipToEnd` + skip disable and finishes once.
- F5-5 AsyncSaveData before finish/choice → `K[32] AsyncSaveData` emitted right
  after gauge bind and before skip enable / finish / choice.
- F5-6 GetLevelParams rows before AddBattleXP + level-up diffs → initial rows
  emitted before `growth_transition`/`add_battle_xp`; OnLevelUp diffs after.
- F5-7/F5-8 retry/title two-phase fade → 0.5 s choice fade + 0.6 s delay fields
  recorded in `gameover_retry` / `gameover_title` and `growth_layout`.
- F5-9 challenge_choice_only → collapse trace, no growth/save, skip unavailable,
  `bStartNewGame=false` + policy retry options preserved.

## Changes

- `src/gameplay/main_game_session.h`
  - `session_events::kGameOverSkipGrowth = 1022`.
  - `SessionContext::growth_is_level_up_only = false` (native `IsLevelUpOnly`
    byte `+0x328` low byte; entry 1650 branch).
  - `SessionContext::growth_pause_after_start = false` — **host test seam**
    (default off, not an original field): the port's growth simulation is
    synchronous, so the original SkipButton-available window
    (`ResetSkip @1082`/`SetSkipAvailable(true) @1114` → `OnFinishUpdate @4367`)
    would have zero length. When true, `GameOverState` pauses after
    start-update/bind/AsyncSaveData/skip enable and runs `OnFinishUpdate` on the
    next state update tick, or immediately on `kGameOverSkipGrowth`.
- `src/gameplay/main_game_session.cpp`
  - `event_type_name`: `GameOver.SkipGrowth` (1022).
  - `GameOverState` rewritten: `Flow` shared state, `on_enter` binds one-shot
    completion/abort callback, `update` honors the pause seam,
    `handle_game_event` gates skip/retry/title on completion/growth state and
    implements `kGameOverSkipGrowth`, `run_completion` implements shared
    completion `@508` + Construct + challenge/normal lifecycle, `emit_choice_ui`
    records ShowChoiseUI and calls `show_choice_dialog`, `finish_growth`
    implements OnLevelUp/OnFinishUpdate/Delay/IsLevelUpOnly/choice,
    `record_growth_layout` keeps existing prefix and appends both fade phases,
    init delay and layout flags.
- `tests/gameplay/test_main_game_session_results.cpp`
  - New tests:
    `fix12_f5_gameover_waits_for_script_completion` (deferred completion +
    `OnAborted` path + ignored pre-completion retry + no replay),
    `fix12_f5_gameover_growth_lifecycle_order_and_level_up` (full trace ordering,
    initial old==new rows, `OnLevelUp` 1→2 diffs, layout fields, side effects),
    `fix12_f5_gameover_level_up_only_notifies_without_choice`,
    `fix12_f5_gameover_challenge_choice_only_lifecycle`,
    `fix12_f5_gameover_skip_growth_event` (SkipGrowth, duplicate-skip ignore,
    held-tick finish, multi-level SkipToEnd diff), and
    `fix12_f5_gameover_retry_title_use_both_fade_fields`.
- `reports/evidence/fix12/agent18/f5_evidence.json` — recorded trace/probe/pin
  deltas.
- No edits to `story_script_runner.*`, `runtime_engine.cpp`, scenario/story
  golden tests, runtime pins or CMake test regexes (avoided a32/a52/owner pin
  conflicts and other slices).

## Verification

Toolchain: CMake 3.31.6, Ninja, MinGW-w64 `C:\mingw64\bin\c++.exe`
(x86_64-posix-seh-rev2, GCC 14.2.0), `CMAKE_BUILD_TYPE=Release`.

```powershell
cmake --build C:\dgps4-a18\work\a18_build -j 8
# exit 0, 662 targets built/linked

C:\dgps4-a18\work\a18_build\bin\dg_gameplay_session_tests.exe
# Summary: 42/44 tests passed, 10 failed checks
# PASS: r15_game_over_growth_and_navigation, r15_progress_add_battle_xp_recovered_semantics,
#       r15_ending_family_flows, all 6 fix12_f5_* tests
# FAIL: fix12_full_round_scenario_executes_decoded_scripts_via_story_runner (2 stale checks)
#       r15_full_round_scenario_golden (8 stale checks: 6 golden/count/hash/last_line + 2 pre-existing victory_coin/add_coin)

C:\dgps4-a18\work\a18_build\bin\dg_gameplay_session_trace.exe full_round
# 581 trace rows, ticks=32, hash=090192b9b954a3d9
# last line: 581|32|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?
# second seed (test): 581 rows, hash=dcf65f02bf92e7c2

cd C:\dgps4-a18\work\a18_build; ctest --output-on-failure -j 8
# 194/198 passed (98%), 4 failed:
#   137 gameplay.session_controller          (stale golden: 581/090192b9b954a3d9 vs 562/0518e3a233655d38)
#   183 dg_ps4_runtime_real_flow_tests       (expects round.trace.size()==562, got 581)
#   184 dg_ps4_runtime_engine_tests          (expects gameplay_trace_hash 0518e3a233655d38, actual 090192b9b954a3d9)
#   197 dg_playthrough_cli                   (regex expects records=735 body_records=733; actual records=754 body_records=752
#                                             final_tick=2674 final_screen=load
#                                             sha256=8b838760789c137226580c33f219e041cfb3454af87d4ce0afe811e5c5285258)
# dg_playthrough_tests, dg_scoring_tests and all other suites PASS.
```

F5 delta explanation for the 4 ctest failures: all 4 tests were already failing
on base owner `e2019bb3` against stale committed pins (a49/a20/a15 recorded
base actual `568` rows / `aa251774ca587d40` / playthrough `741` records vs
expected `562` / `0518e3a233655d38` / `735`). F5 adds exactly 13 GameOver trace
rows in `full_round`: `wb_gameover_create`, `skip_button@2338`, `gauge_init`,
`delay@2660`, four initial `status_up_item` rows, `gauge_update`,
`skip_button` enable, `finish_update`, `delay@4400`, `choice_ui`. The existing
rows/substrings (`script|GameOver|CS_Battle_GameOver async`,
`growth_transition`, `add_battle_xp`, `choice_dialog`, `growth_layout`,
`async_save_data`, retry/title/transition rows) are preserved. Expected refresh
values for the owner/a32/a52 final pin pass:

- `tests/gameplay/test_story_script_runner.cpp:514-515`: `581` /
  `090192b9b954a3d9`.
- `tests/gameplay/test_main_game_session_scenario.cpp:84,85,101,112,199,203`:
  `581` / `090192b9b954a3d9` / last line sequence `581|32|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?`
  / seed 12345 `581` / `dcf65f02bf92e7c2`. (Lines 172/174 `victory_coin`/`add_coin`
  failures are pre-existing on base and unrelated to F5.)
- `tests/ps4_app/test_runtime_real_flow.cpp:380`: `581`.
- `tests/ps4_app/test_runtime_engine.cpp:195`: `090192b9b954a3d9`.
- Playthrough CLI ctest regex: `ok=1 records=754 body_records=752 ... final_screen=load`.

Independent a23 lifecycle probe (`origin/agent-23/help-fix12:tools/gameplay/fix12_lifecycle_probe`,
built against `work\a18_build` without editing the tree):

```powershell
& run_probe.ps1 -BuildDir C:\dgps4-a18\work\a18_build -CandidateRoot C:\dgps4-a18\repo
# summary: 36 checks, 17 passed, 19 failed (base e2019bb3 evidence: 14 passed, 22 failed)
# f5_gameover 8/8 PASS:
#   PASS gameover_script_called_once_async      calls=1 async=1 sync=0
#   PASS pending_async_after_enter              pending=true
#   PASS wb_gameover_absent_before_completion   count=0
#   PASS growth_absent_before_completion        xp=0 dialog=0 save=0
#   PASS wb_gameover_shown_after_completion     count=1
#   PASS wb_gameover_shown_once                 count=1
#   PASS growth_after_completion                xp=1 dialog=1 save=1
#   PASS gameover_no_extra_script_call          total=1
# post-pump event log: script:CS_Battle_GameOver:async -> script_complete -> presentation.show_widget:WB_GameOver
#   -> progress.add_battle_xp:0 -> progress.async_save_data -> presentation.show_choice_dialog
```

Note: the probe's F7 ending scenario check `ending_wb_gameover_shown_once`
incidentally flipped PASS (`count=1`) because the deferred GameOver no longer
creates a duplicate `WB_GameOver` before script completion; F7 itself remains
open (`ending_script_sync` sync=1 async=1, `ending_no_gameover_state_transition`
still transition=yes) and is owned by agent-60.

## Handoff / Next steps

- **Owner agent-31**: integrate `agent-18/help-fix12` (base `e2019bb3`,
  self-contained in `src/gameplay/main_game_session.cpp/.h` + new tests +
  report + evidence). When merging with F1/F2 (a25/a4), F7 (a60), R2-3
  (a20/a49), W1 (a51/a57), fix03 (a15): keep the `GameOverState` RunScriptAsync
  callback contract (both `on_complete` and `on_aborted` must invoke the shared
  flow); if R2-3/a60 modify `SessionContext::run_script` or
  `StoryScriptRunner` callbacks/effects, re-run the deferred/abort tests and
  the a23 probe so `CS_Battle_GameOver` decoded effects are consumed without
  double-running our flow.
- **a32/a52/owner pin refresh**: refresh scenario/story-runner/runtime/playthrough
  pins once on the final integrated tree using the values in Verification /
  `reports/evidence/fix12/agent18/f5_evidence.json`; do not merge intermediate
  pin commits from F5 branches.
- **a11/a21/a60 cross-review**: verify F5 on this branch with the a23 probe and
  the new `fix12_f5_*` tests; a21 should not duplicate F5 unless review finds a
  gap.
- **Remaining residuals / blockers**:
  - PS4 console / live-original runtime capture remains **BLOCKED** (never PASS):
    the F5 verification is static shipping-uasset Kismet + bytecode lift +
    recovered native evidence + host probe/tests, not a console capture.
  - `C:\dgps4-cache\original` is absent on this RDP, so no fresh local asset
    extraction was performed; evidence relies on committed original extractions.
  - Legacy `scoring.json` / `scoring.md` / `kResultFlowJson` claims listed in
    Findings are stale and should be corrected by the docs owner or noted in the
    fix12 final report.
  - `scoring::simulate_growth_transition` initial status-row old=0 vs recovered
    `MakeLevelParamsFromRow` old==new discrepancy is out of F5 scope; GameOver
    trace follows native old==new. `scoring::result_screen_layout`
    `b_play_fade_in=true` kept for existing scoring tests; GameOver override
    recorded explicitly.
  - `growth_pause_after_start` is a default-off host test seam for the
    synchronous simulation; production/default GameOver behaviour is unchanged
    (finish runs immediately on completion as before, now in the correct order).
