# fix12 - FINAL INTEGRATION + single pin regeneration + full verification & closure

## Summary

OWNER delivery for board task `fix12` (agent-20), branch `agent-20/fix12`.
Final source tree **`168120a5f6b9ec46497091e4d248b481722fbfdc`** (source content
at `508a1489`; final verification evidence refreshed at `3df1cfee` on that
tree, report-only commit after it). All five slice deliverables are merged into
one tree and all five slice `done/` refs exist on origin:

| slice | owner | merged slice head | done ref on origin | report |
| --- | --- | --- | --- | --- |
| fix12a (F1/F2 coin flow, order, abort/fail) | a25 | `91579662` (via `6ed3fe0f`, `5226584c`, `c3eaa84a`) | `done/fix12a` = `128fa456` | `reports/tasks/fix12a.md` |
| fix12b (F3/F4/F5 battle lifecycle) | a13 | `40c8da8b` (`2d999c83` corrected report + dup guard taken) | `done/fix12b` = `63a887ec` | `reports/tasks/fix12b.md` |
| fix12c (F6 retry options/LP/add_battle_xp) | a22 | `04cb1fcf` | `done/fix12c` = `20d0c7a9` | `reports/tasks/fix12c.md` |
| fix12d (F7 endings/fades/counters/T29) | a60 | `df3e2406` (`43b87803` clean preview merged via a2 fix) | `done/fix12d` = `30df6cfc` | `reports/tasks/fix12d.md` |
| fix12e (P03-C wiring & parity gates) | a33 | `bd369576` | `done/fix12e` = `093390eb` | `reports/tasks/fix12e.md` |

**Post-`af2ddd78` integration round.** Independent post-delivery helper review
found real remaining defects on `af2ddd78` (player-busted `IsFamOverkill` gate,
per-launch endings counter, retry branch progress reset, persist-failure
write-back truthfulness, stale a28 audit expectation, stale lifecycle probe,
pin-registry gap, missing growth-widget consumer). All are now fixed and
re-verified on `168120a5` in 8 commits on top of `af2ddd78` (listed under
Changes). The previous owner report remains in git history at `af2ddd78`.

**Single pin refresh.** `tools/parity/fix12_pin_consistency_audit.py --refresh`
was run ONCE on the earlier merged tree `183a0646`; no trace-affecting change
happened after it (every helper fix added in this round is trace-neutral:
a49 branch gating is not reached by the pinned r15/p20 scenarios; a37 growth
wiring emits no trace rows; a16 overkill gate was already represented in the
pins; a2/a14 affect runtime engine status/persistence only). Final tree audit:
**54 pins checked, 0 stale/missing, 3 artifacts OK** (the pin set grew from 40
to 54 because a28's registry update registered the a9/a19 pins that previously
were not refreshed).

**Final pins (re-measured on final tree, unchanged):**

- r15 full round, seed 20261229: **598 entries / 153 ticks / hash
  `84d8b725fc947348`**, 37,580 bytes, sha256
  `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`.
- r15 seed 12345: 598 entries / 153 ticks / hash `e8295db5d337a882`,
  37,580 bytes, sha256
  `d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`.
- p20 host playthrough: **770 records (768 body), 106,429 bytes, sha256
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`**,
  final_tick 2795, final_screen `load`, deterministic true.
- p20 golden `analysis/parity/p20_trace_golden.json`: 2,624 bytes, sha256
  `7e396fa501613d6c7bd70723d2026c204c309f67a7c47ab559c87c05d5f3e107`.
- reference flow: 818 records, 146,463 bytes, sha256
  `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`,
  63/63 oracle checks, 2 deterministic runs; evidence
  `analysis/parity/p20_agent21_reference_flow_evidence.json` 7,960 bytes.
- session counters in the final playthrough summary: `session_entries=598`,
  `session_ticks=153`, `session_trace_hash=84d8b725fc947348`,
  `script_executions=56`, `script_commands_executed=974`, `script_faults=0`,
  `audio_cue_records=13`.

Host verification is complete and green; console/live-capture/byte residuals
remain truthfully BLOCKED (see Findings). No fake passes are claimed.

## Findings

### Per-finding disposition (F1-F8 + P03-C)

| id | scope | disposition | evidence |
| --- | --- | --- | --- |
| **F1** | T27 `BustBoth` `CS_Battle_Draw` coin flow (decoded `AddCoinBattleWin@26` -> PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin, `HideCoinUI@30`, `RestartMainGame@45` -> `StartGamePhase` keeping round/level runtime; abort/fail are `K2_EndAbility` no-ops; decoded commands execute before `script_completed`) | **FIXED** (host) | `reports/tasks/fix12a.md`; `reports/evidence/fix12a/agent-25/a6_coin_flow_order.json`, `a19_result_command_audit.json`, `a28_abort_audit.json`, `a56_restart_audit.json`; final-tree evidence `a16/a19/a28/a56/a6` audits under `reports/evidence/fix12/agent-20/`; `p20_agent47_scoring_flow_audit.json` (79/79) |
| **F2** | T26 `BustBartender` `MarkFamWon` polarity (`0x144e0d530` true iff `+0x1b8` 0->1, cleared by `0x144e106f0`), `HideCoinUI` -> `OutCoinUI`, two `HideCoinUI` with `HideOverkillBonus` between, `PopCoinUI` and `CS_EVENT_110_00` FamOverkill AddCoin gate, **`IsFamOverkill` player-busted (`+0x120`) gate** | **FIXED** (host) | `a53_polarity_skip_exe.json`, `a57_overkill_branch.json` (17/17), `a57_overkill_exe_audit` (8/8, checks `player_status_byte_0x120_must_be_zero`), `a19` 7/7, **`a16_overkill_busted_audit.txt` 40/40**, `tests/event_runtime/test_event_router.cpp` + `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`; reports `fix12a.md` |
| **F3** | `GA_MainGameState_BustPlayer` async coin flip (CFG 162 stmts: `Start CoinFlip@3275` -> `OnPressed` -> `Result`/`RandomBool@3285` + `WaitDelay(2.0)` -> `OnFinished`), host model in `BustPlayerState` (`Start CoinFlip`/`kCoinFlipPressed`/`WaitDelay(2.0)@3466`/`OnFinish@4114`) | **FIXED** (host, recovered CFG; a54 CFG 27/27 witnesses + 20/20 invariants, parity 9 tests OK); RandomBool stream/seed equivalence and external `Start CoinFlip` trigger **BLOCKED** (`B_RUNTIME_CAPTURE`) | `reports/tasks/fix12b.md` lines 53-86; `tools/parity/fix12_agent54_bust_player_cfg.py`; `reports/evidence/fix12/agent-54/`; `reports/evidence/fix12/agent-20/lifecycle_probe_final.json` (61/61) |
| **F4** | `BustPlayer` T24/T25 lose args (`CS_Battle_Lose async RemainLife=<LP>`), `OnFailed` -> `K2_EndAbility` routing, `Shuffle(false)`/`Restart@2504` | **FIXED** (host); a54 D2/D4/D5/D6 residuals documented (Shuffle/Restart trace-only, invalid-script-handle/cast skip paths unmodeled, post-`K2_EndAbility@368` input lifetime unverified) | `reports/tasks/fix12b.md`; `tests/gameplay/test_main_game_session_results.cpp`; `reports/evidence/fix12/agent-20/session_tests.txt` (71/71) |
| **F5** | `GameOver` enter / `WB_GameOver` gating, shared completion + `OnFailed` (a21), `AddBattleXP`/status/gauge, a44 initial status rows `old==new`, pause seam anchor | **FIXED** (host) | `reports/tasks/fix12b.md`; `reports/evidence/fix12/agent-20/ctest.txt` (206/206); a58 independent F5 audit 154/154 on helper VM |
| **F6** | `GetRetryOpenLevelOptions` (`0x144e65a70`/thunk `0x144d208e0`) truth table + `ChallengeCheck` + `current_game_level`, LP residual (LP=0 reset row), `add_battle_xp`, **retry branch progress-reset gating (a49)**, **int32 ending-token parse/dedupe + persist-failure write-back truthfulness (a14)** | **FIXED** (static original-exe evidence + host witness ledger) | `reports/tasks/fix12c.md`; `a49_retry_branch_progress_audit.txt` 72/72; `a52_polarity_bridge_audit.txt` 42/42; `a9_save_load_f2_f7_audit.txt` 26/26; `a6_retry_state_probe.txt` (17/17 + 2/2 + 23/23); helper a48 live exe probe 65/65 + a40 writer CHECK PASS; `B_RETRY_OPTION_BYTES` **BLOCKED** |
| **F7** | `Ending_01`/`WB_Ending_Kari` flow, shared `WB_GameOver` Retry (G10)/Title (G11) navigation with queued-effect clear and F2 polarity, `ShowEnding`/`HideEnding` fades, `AchieveEnding` dedup counters **+ per-launch `RuntimeEngineStatus.gameplay_endings_recorded` delta (a2)**, **retry branch reset gating (a49)**, T29 legacy hook removed | **FIXED** (host); Ending_02 `CS_EVENT_100_00` optional follow-up **OPEN** | `reports/tasks/fix12d.md`; `reports/evidence/fix12/agent-20/lifecycle_probe_final.json` (61/61); `tests/ps4_app/test_runtime_engine.cpp` launch2/launch3 regression + `tests/gameplay/test_main_game_session_results.cpp` a49 tests; `unittest_parity.txt` 410 tests OK; a36/a35/a41 cross-reviews |
| **F8** | decoded EventScript executor `StoryScriptRunner`/`dg::story::ScriptVm` over `analysis/gameplay/story_bundle.json` with `CBS_ScriptArgs`, wired into trace CLI, playthrough and `runtime_engine` | **FIXED** (host) | `reports/helpers/fix12-agent-16.md`; final counters 56 script executions / 974 commands / 0 faults; `tests/gameplay/test_story_script_runner.cpp`; `reports/evidence/fix12/agent-20/session_tests.txt` |
| **P03-C** | wiring & parity gates: FamOverkill bridge **+ player-busted gate**, StoryScriptRunner completion/abort routing, `StartSearchMode` guard, R2-3 decoded bridge, **decoded growth-widget command consumer (`ShowGrowthScreen`/`ShowGrowthScreenLeftOnly`/`ShowLevelUp` -> `GrowthWidgetState`, a37)**, p16 parity unification + scoring conformance, par03 audits | **FIXED** (host/static); par03 boundary 171/171 + 7/7 defect probes (open=0, BOUNDARY_PASS), independent exe audit 216/216 PASS, p07 OVERALL PASS (476/476 vectors), p16 conformance 193/193 MATCH (5 non-contractual early-out `rax` residuals), a37 audit 59/59 | `reports/tasks/fix12e.md`; `reports/helpers/fix12-agent-37.md`; `reports/evidence/fix12/agent-20/par03_boundary_audit.json`, `par03_independent_exe_audit.json`, `p07_validate.txt`, `p16_a43_conformance.txt`, `a37_growth_widget_audit.json` |

### Helper-surfaced defects fixed in this round

| # | defect found on `af2ddd78` | found by | fix commit(s) | final-tree verification |
| --- | --- | --- | --- | --- |
| 1 | `IsFamOverkill 0x144df26b0` also requires Player status byte `+0x120 == 0` (`0x144df273c cmp byte ptr [rdx+0x120],0`; `0x144df2763 test dl,dl; jne false`); port paid the overkill bonus in `BustBoth` when the player was already busted (example mismatch: port 123 vs original 68; both-bust original 266/532) | a16 (reported by a28/a21/a31) | `d899995c` + evidence `afa03d89` | a16 audit **40/40** (`a16_overkill_busted_audit.txt`); a57 exe audit 8/8; event_router + session regression tests in `ctest.txt`; helper a21/a31 probe 266/532 evidence on their branches |
| 2 | committed a28 abort-callback audit stale on merged 6-arg `GameOverState` `run_script(... on_done, ..., on_done)` (expected 5 args, `failed=[]`) -> 44/45 | a6 round 2 | `f836e251` | a28 audit **45/45**; `reports/evidence/fix12a/agent-25/a28_abort_audit.json` refreshed on final tree (6-arg `on_done` on all three callbacks, line numbers updated) |
| 3 | `launch_gameplay` ignored `search_runtime->persist()` failure and set `gameplay_progress_written_back` hopefully; `SearchRuntime` ending-token parse rejected/did not dedupe int32 tokens | a14 | `09c15c50` + report `f10484ec` | a52 audit **42/42**; persist-failure test + int32 token round-trip/dedupe tests in bridge suite (`ctest.txt` 206/206); a9 audit 26/26 |
| 4 | `ResetProgressForNewGame 0x144e106f0` was invoked unconditionally on all retry branches, wiping progress baseline/fam_won; early-return branches (Blocked / PendingToken1b0 / ConsumedContinue / RestoredLastBattle, rejected Challenge guard `+0x419`) must preserve progress; Challenge tail `0x144e0ea8a` marks fam_won=1 | a49 (flagged by a53/a38) | `74d26195` (conflicts resolved against final tree) | a49 audit **72/72**; `fix12_agent49_retry_branches_preserve_progress_baseline` etc. in session tests 71/71; pins unchanged |
| 5 | `RuntimeEngineStatus.gameplay_endings_recorded` was the shared EventRouter lifetime counter, reporting cumulative 1/2 on 2nd/3rd `launchGameplay` (original `AchieveEnding 0x144e051a0` dedups ids already in profile) | a2 round 4 (flagged by a38) | `6044f36c` | per-launch delta of `RuntimeSaveService::new_endings_recorded`; launch2/launch3 regression test in `test_runtime_engine.cpp` (`ctest.txt` 206/206) |
| 6 | fix12b report had stale/incorrect `IsLevelUpOnly` guidance and no duplicate `DG_TEST` guard | a13 (+a45/a42 exe evidence) | `06e596df` (files taken from `2d999c83`: `reports/tasks/fix12b.md`, `tools/gameplay/check_duplicate_dg_tests.py`; stale docs from that branch NOT taken) | `duplicate_dg_tests.txt`: 144 files / 466 tests / 0 duplicates PASS; report includes corrected "do NOT wire `ShowLevelUp` into `ctx.growth_is_level_up_only`" evidence |
| 7 | 11 pin-like literals in a9/a19 tests/tools missing from pin audit registry; stale docs rows (769/767/event 595 -> 770/768/596) and stale `a6ce4727d645f155` test comment | a33/a50/a28 | `7b226b2d` (a28 tool delta from `225a358f` applied) | pin audit **54 checked / 0 stale** (was 40); docs `docs/parity_playthrough.md` corrected; `test_runtime_real_flow.cpp` comment updated; 10 advisory historical literals remain (non-blocking) |
| 8 | `tools/gameplay/fix12_lifecycle_probe` did not compile on final tree (`RecordingPresentation` abstract: missing `pop_coin_ui`; `ProgressSnapshot::initial_lp` removed; `MainGameSession::enter_ending` removed); after API fix 6 assertions expected commands after `script_completed`, opposite to recovered order | a53 (API patch), a19/a6 evidence | `7b226b2d` (a53 API patch) + `bcf7e3ac` (assertions updated: commands run inside script body before `script_completed`, matching `main_game_session.cpp` `run_script` and a19 postfix `commands_before_script_completed=True`) | lifecycle probe **61/61** on final tree (`lifecycle_probe_final.json/.txt`) |
| 9 | decoded growth-widget commands `ShowGrowthScreen` (8 scripts) / `ShowGrowthScreenLeftOnly` (2 scripts) / `ShowLevelUp` (3 scripts) were routed/counted but had no runtime consumer | a37 (flagged by a33/a53) | `508a1489` + evidence/report `168120a5` (conflicts resolved: keep a14 `payload_bool`/`auto_advance_seconds` + queued `set_bgm_volume`, union header comments) | fresh `WB_GameOver_C` state in `GrowthWidgetState` exposed via `RuntimeEngineStatus`; no trace rows so pins unchanged; `dg_gameplay_session_tests` 71/71; ctest 206/206 (+`gameplay.fix12_agent37_growth_widget`); a37 audit **59/59** (final-tree base had 60 on old base; source token count differs) |
| 10 | a54 BustPlayer CFG tool/test/evidence present in tree needed CRLF fixture pin on clean checkout | a57 R2 (`c378932c`) | already in tree | a54 parity tests **9 OK**; a54 tool 27/27 witnesses + 20/20 invariants, digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c` |

### a54 BustPlayer CFG divergence list disposition

`reports/helpers/fix12-agent-54.md` (lines 213-262) lists six divergences
between the CFG witness model and the owner WIP `BustPlayerState::on_enter`
at `e2019bb3` (pre-fix12b). The final tree already addresses items 1-4 and 6
through the fix12b async state (`src/gameplay/main_game_session.cpp:2340-2557`,
merged via `40c8da8b`/`2d999c83` and preserved through a49/a37):

- (1) sync coin flip vs CFG: `BustPlayerState` now runs `Phase::WaitingPress`
  (`kCoinFlipPressed` = 1023 -> `on_coin_pressed`, `WaitDelay(2.0)@3466` ->
  `update` at `finish_elapsed_` -> `on_finish@4114`; T25 true / `bust()` false).
- (2) false branch LP re-check + Bust DoOnce: `bust()` re-reads
  `get_lp()` (`Bust@3734`), DoOnce `bust_done_` grants GameOver once (`@633`),
  otherwise `SearchMode::start(false,false)@3867` T24; true branch records
  `K2_EndAbility@3260` plus `Shuffle(false)@3965` and the per-glass
  `Restart@2504` loop.
- (3) comments/attribution updated to the decoded `Start CoinFlip` /
  `OnPressed_Event` / `Result` / `OnFinish_37D1` entries.
- (4) LP==0 `CS_EVENT_020_00` `OnFailed_8DE` is a no-op callback
  (`run_script(..., on_script_finished, ScriptRunArgs{}, on_script_finished,
  []() {})`).
- (6) `result_done_` (Result DoOnce @3628) and `bust_done_` (Bust DoOnce
  @567..@837) guard a fresh state instance per activation.

Item 5 and the static limits remain truthfully **BLOCKED/deferred** (not
applied as a redesign): `RandomBool@3285` RNG-bit equivalence with
`(ctx.rng.next_u64() & 1)` is unproven (a54 D1), external `Start CoinFlip`
trigger / `kCoinFlipPressed` timing is unverified (a54 D3), all are tied to
`B_RUNTIME_CAPTURE`; a54 D2/D4/D5/D6 (`Shuffle(false)`/`Restart@2504`
trace-only, invalid-handle/cast skip paths, post-`K2_EndAbility@368` input
lifetime) remain documented residuals in `reports/tasks/fix12b.md:182-190`.

### Corrected `growth_is_level_up_only` / `ShowLevelUp` statement

The previous report (L94/L209) and an earlier fix12b draft implied wiring
`ShowGrowthScreen`/`ShowLevelUp` into `ctx.growth_is_level_up_only`. That is
**not** what the recovered exe evidence supports: `SetLevelUpOnly 0x144e65f50`
writes `bLevelUpOnly` (`+0x328`) on a fresh `WB_GameOver_C` created by the
command (`a37` uint8 evidence; `a45`/`a42` disassemblies agree on the effect,
differ on whether helper `0x144d61c90` allocates or looks up), while
`GA_MainGameState_GameOver @508` creates its own fresh `WB_GameOver_C` whose
`+0x328` is the CDO default `false` (a42: decoded `CS_Battle_GameOver` has no
`ShowGrowthScreen`/`ShowLevelUp`). Final state:

- a37 wires the three commands into separate `GrowthWidgetState`
  (`show_growth_screen_commands`, `..._left_only_commands`,
  `show_level_up_commands`, `is_level_up_only`, `retry_override_key`,
  `retry_hidden`, resolved retry text key) and exposes them via
  `RuntimeEngineStatus.gameplay_growth_widget_*`; it never writes
  `ctx.growth_is_level_up_only` (asserted by the a37 regression test).
- `ctx.growth_is_level_up_only` remains false in the shipping GameOver flow;
  the `@1650` true branch (`NotifyGrowthFinished@1684`) is reachable only by
  test/external mutation. Do not wire `ShowLevelUp` into it.
- `fix12b.md` lines 221-229 ("ShowGrowthScreen ... not applied as host widget
  effects") reflect the pre-a37 tree; a37 now supplies that consumer without
  changing any trace pin.

### Truthfully BLOCKED residuals (not claimed as passes)

- **B_RUNTIME_CAPTURE** - no live original-game or PS4 console runtime capture
  was performed. All behavior evidence is static original-exe (sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151,393,064 B) + deterministic host traces. This covers the a54 D1
  `RandomBool@3285` stream/seed equivalence, a54 D3 external `Start CoinFlip`
  trigger, and F2 T26 double-award `PopCoin` localcall `@5828` sync-vs-Delay
  timing (a42).
- **B_BP_BYTECODE** - full cross-check of remaining K2/Blueprint bytecode
  details (H10/U14 coin/result helpers, gauge audio ordering, live
  presentation/audio forwarding of F8 `OutputEvent`s beyond the trace, a54
  D2/D4/D5/D6 `Shuffle(false)`/`Restart@2504`/invalid-handle/ability-end
  lifetime) is pending; decoded scripts/bytecode fragments already recovered
  are used in `src/gameplay` and tested.
- **B_RETRY_OPTION_BYTES** - static writer sites (`+0x3f0` writer
  `0x144e134b7`, reset/prepare/delete writers, 16-case post-reset outcome
  table) are pinned, but live per-result byte state at
  `GetRetryOpenLevelOptions` time was not captured from the original runtime.
- **PS4 hardware 0/12** - zero console/hardware acceptance rows; PS4
  execution/capture remains PENDING, host-only PASS statements above.
- Additional non-blocking residuals documented in slice reports:
  `B_SHOW_GROWTH_LEFT` (slot-84 thunk undecoded), WB_Ending_Kari `Delay(5.0)`
  collapsed to tick 1 and `WaitNext` uses the host 0.1 s step, Ending_02
  suppression vs original `CS_EVENT_100_00` (optional a17 slice),
  HideEnding/SetBGMVolume durations not modeled.

### Integration findings (this task)

- Merged fix12b, fix12d, fix12a (`6ed3fe0f`, `5226584c`, `c3eaa84a`,
  `91579662`) in that order onto the base that already carried fix12c
  (`04cb1fcf`) and fix12e (`bd369576`). Conflict resolutions preserved the
  a21 F5 tests, a60 F7 tests, a25 fix12a result-order tests, and the a6
  `retry_state` projection inside the shared `handle_wb_gameover_navigation`
  helper.
- fix12d F7 Retry LP test expectations were aligned to the fix12c LP residual
  (`ResetProgressForNewGame` recomputes the level-1 row LP=0; Title keeps
  lp=1).
- fix12a final (`91579662`) made the 6th `run_script` argument explicit
  `ScriptDone{}` on the `on_script_aborted` paths in `BustBothState` and
  `BustBartenderState` (a28 audit expects explicit `ScriptDone{}`); this was
  integrated in `7e1e29a8` and does not change trace pins.
- Stale prose pins in `docs/gameplay/session_controller.md` and
  `docs/parity_playthrough.md`, the agent-47 tool docstring, and the a19
  postfix evidence/test pin (`84d8b725fc947348`) were refreshed to the final
  measured values. The pin audit flags 10 advisory legacy literals in
  historical narrative/fixtures only (non-blocking).
- In this post-`af2ddd78` round: a37's wiring conflicted with final-tree
  changes only in `main_game_session.cpp` (union of a14 `payload_bool` /
  `auto_advance_seconds` with a37 `payload_text_key`; queued `set_bgm_volume`
  kept and growth branches appended) and `main_game_session.h` (union of
  comments). a49's cherry-pick conflicted in `main_game_session.cpp`
  (replaced inline a6 retry reset with a49's `apply_retry_save_state` helper
  as intended) and `test_main_game_session_results.cpp` (kept both a49 tests
  and HEAD result-script-order tests, retained fix12c LP=0 comment). Both
  resolved with no test/audit regressions.

## Changes

Commits on `agent-20/fix12` after the previous owner delivery `af2ddd78`
(final source tree `168120a5`, evidence refresh `3df1cfee`, then report commit):

- `d899995c` + `afa03d89` - a16 IsFamOverkill player-busted (`+0x120`) gate in
  overkill/victory coin + tests/evidence/report.
- `09c15c50` + `f10484ec` - a14 runtime_engine persist-failure truthfulness +
  SearchRuntime int32 ending token round-trip/dedupe + a52 audit update +
  report/evidence.
- `f836e251` - a6 round 2: a28 abort-callback audit updated for merged 6-arg
  `on_failed` (45/45) + 3 parity tests + evidence + report addendum.
- `06e596df` - a13 `2d999c83` corrected `reports/tasks/fix12b.md` +
  `tools/gameplay/check_duplicate_dg_tests.py`.
- `6044f36c` - a2 per-launch `gameplay_endings_recorded` delta + regression
  test.
- `74d26195` - a49 retry branch progress reset gating + exe audit tool/evidence
  (integration).
- `7b226b2d` - a28 pin registry (a9/a19 pins) + a53 lifecycle probe final-tree
  API patch + a50 docs count refresh + stale r15 hash comment.
- `bcf7e3ac` - lifecycle probe command-before-completion assertions (61/61) +
  refreshed a28 abort audit evidence (45/45).
- `508a1489` + `168120a5` - a37 growth-widget command wiring
  (`GrowthWidgetState`, session/event-runtime/runtime-engine, test, audit tool)
  + evidence/report (integration).
- `3df1cfee` - refreshed final-tree verification evidence under
  `reports/evidence/fix12/agent-20/` + refreshed `analysis/parity` p20 JSONs
  (agent31/agent35/agent9, new head/binary hashes) + refreshed
  `reports/evidence/fix12a/agent-25/a28_abort_audit.json`.
- Final report commit: this file + `reports/evidence/fix12/agent-20/head_sha.txt`.

Final-tree source/doc changes inherited from slices: `src/gameplay/`
(`main_game_session.{h,cpp}`, `scoring.cpp`, `saved_progress_bridge.h`,
`story_script_runner.*`, `growth_widget_state.h`), `src/event_runtime/`,
`src/ps4_app/runtime_engine.*`, `src/search_runtime.*`,
`src/playthrough/playthrough.cpp`, `tests/gameplay/*`, `tests/event_runtime/*`,
`tests/ps4_app/*`, `tests/playthrough/*`, `tests/parity/*`, `tools/parity/*`,
`analysis/parity/*`, `docs/gameplay/session_controller.md`,
`docs/parity_playthrough.md`, and the slice reports/evidence.

## Verification

All commands run on the final integration tree (`168120a5`; evidence committed
at `3df1cfee`) on Windows RDP `C:\dgps4-a20`, MinGW g++ 14.2.0, CMake 3.31.6,
Ninja, Python 3.12.10, Release build dir `work\build-a20-final`. Captured
outputs: `reports/evidence/fix12/agent-20/`.

| check | command | result |
| --- | --- | --- |
| fresh Release build | `ninja -j 8` in `work\build-a20-final` (after all source commits) | **exit 0**, `ninja: no work to do` on re-run |
| full ctest | `ctest --test-dir work\build-a20-final --output-on-failure -j 8` | **206/206 passed** (0 failed; +`gameplay.fix12_agent37_growth_widget`) - `ctest.txt` |
| session tests | `work\build-a20-final\bin\dg_gameplay_session_tests.exe` | **71/71 tests passed, 0 failed checks** (+a49 retry branches, +a16 both-bust overkill) - `session_tests.txt` |
| pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build-a20-final` | **verdict=PASS**, **54 pins checked**, 0 stale/missing, 3 artifacts OK - `pin_audit_verify.txt` |
| par03 boundary | `python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness work\build-a20-final\bin\dg_p16_agent5_scoring_conformance.exe --out ...` | **171/171 boundary, 178 checks, 7/7 defect probes fixed** (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1), open=0, **BOUNDARY_PASS** - `par03_boundary_audit.{json,txt}` |
| par03 independent exe audit | `python tools\parity\par03_independent_exe_audit.py --exe C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --candidate-root . --data-dir analysis\gameplay\extracted\data --out ...` | **216/216 passed, 0 failed, verdict=PASS** (all 8 groups) - `par03_independent_exe_audit.{json,txt}` |
| p07 scoring validate | `python tools\gameplay\p07_validate.py --exe <orig>` | **OVERALL PASS**: data 5/5, vectors **476/476** (units=30), dossier 30/30, constants 111/111, exe 88/88 + data_checks 14/14 - `p07_validate.txt` |
| p16/a43 C++ vs exe conformance | `python tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness ... --out ... --vectors-out ...` | `probe_summary {'MATCH': 197}`, `cpp_vs_exe_summary {'MATCH': 193}` vectors 198, 5 documented `register_residuals` (`add_coin_helper` early-out rax), `MISMATCHES:` empty - `p16_a43_conformance.txt` |
| p20 trace validate / golden | `python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl` + `check-golden` | PASS sha256 `a079ce1b...`, 770 records, 106,429 B - `p20_trace_validate.txt`, `p20_check_golden.txt` |
| p20 runner validation | `python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl` | VALID, 770 records, all 12 screens - `p20_validate.txt` |
| dg_playthrough x2 + determinism | `dg_playthrough.exe --repo-root . --out ... --trace ... --summary ...` twice; `p20_trace_tool.py determinism` across 3 files | both `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b...`; **PASS determinism runs=3 identical=true** - `p20_determinism.txt` |
| agent-31 acceptance | `python tools\parity\p20_agent31_acceptance.py run --runner-cmd '[dg_playthrough ...]' --runs 2 --out analysis\parity\p20_agent31_full_run_acceptance.json` | **PASS** runs_completed/determinism/acceptance_all_runs, identical traces `a079ce1b...` - `p20_agent31_acceptance.txt` |
| agent-9 host integration | `python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe ... --boot-harness-exe ... --out analysis\parity\p20_agent9_host_integration.json` | **PASS checks=10 failed=[] skipped=[] gaps=[]** sha256 `a079ce1b...`, 770 records - `p20_agent9_host_integration.txt` |
| agent-47 scoring flow | `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --json-out ...` | **79/79 checks passed, RESULT: PASS** - `p20_agent47_scoring_flow_audit.{txt,json}` |
| agent-35 acceptance audit | `python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary ...dg_playthrough.exe --out analysis\parity\p20_agent35_acceptance_audit.json --json` | **verdict PASS** - `p20_agent35_acceptance_audit.txt` |
| reference flow | `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir work\build-a20-final --output ... --evidence analysis\parity\p20_agent21_reference_flow_evidence.json` | 818 records, 146,463 B, sha256 `e11f4bbe...`, runs=2 deterministic=true, **63/63 oracle checks passed** - `p20_agent21_reference_flow.txt` |
| AV cue table | `python tools\parity\p20_build_av_cue_table.py --repo . --check` | OK sha256 `5c38fa85...`, 25,213 B - `p20_av_cue_table_check.txt` |
| parity python tests | `python -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 410 tests, OK (skipped=4)**, exit 0, 214.9 s - `unittest_parity.txt` (pytest not installed on this host) |
| helper audits (final tree) | a16 audit, a28 audit, a52, a53, a56, a57 (event/branch/exe), a6 (coin/retry), a49, a9, a19, a37, a54 | **a16 40/40; a28 45/45; a52 42/42; a53 36/36; a56 26/26; a57 7/7 + 17/17 + 8/8; a6 93/93 + retry byte 100/100, call 17/17, jmp 2/2, model 23/23 PASS; a49 72/72; a9 26/26; a19 7/7; a37 59/59; a54 27/27 witnesses + 20/20 invariants + digest 791a876c... + parity 9 OK** - individual `*.txt` files |
| lifecycle probe | `tool/gameplay/fix12_lifecycle_probe/run_probe.ps1 -BuildDir work\build-a20-final -CandidateRoot . -OutJson ...` | **61/61 checks passed, 0 failed** (F5 8/8, F7 6/6, F1/F7 BustBoth 11/11, F2 T26 18/18 x2) - `lifecycle_probe_final.json/.txt` |
| duplicate DG tests | `python tools\gameplay\check_duplicate_dg_tests.py` | `files_scanned=144 total_tests=466 distinct_names=466 duplicates=0` **RESULT PASS** - `duplicate_dg_tests.txt` |

Failures observed honestly during integration (all resolved or recorded):

- agent31 acceptance first failed under PowerShell `--runner-cmd` JSON quoting
  (`Expecting value: line 1 column 2`); re-run through a Python argv wrapper
  with the identical command list -> PASS.
- cherry-picking a54 `e3ca61d8` conflicted on
  `reports/evidence/fix12/agent-54/a54_bustplayer_stateprobe.json` because
  a54's files (with a57 R2 CRLF fixture pin `c378932c`) were already in the
  tree; cherry-pick aborted, existing tree verified (a54 9 parity tests OK,
  tool 27/27 + 20/20).
- a37's wiring conflicted in two source files (union of a14 + a37 payload
  helpers; header comments); resolved and rebuilt, ctest 206/206.
- lifecycle probe initially failed 6/61 on the final tree: API drift (fixed
  with a53's patch) plus 6 stale ordering assertions that expected
  `AddCoinBattleWin`/`RestartMainGame`/`victory_coin` after `script_completed`;
  recovered original decoding and `main_game_session.cpp` execute the decoded
  commands inside the script body before `script_completed` (a19 postfix audit
  `commands_before_script_completed=True`), assertions corrected to the
  recovered order -> 61/61.
- a37 audit reports 59 checks on the final tree (a37's old-base evidence said
  60); all 59 pass, difference is source-token count on the merged tree.

## Handoff / Next steps

- **Final state:** `origin/agent-20/fix12` contains the merged tree with all
  five slice deliverables, all post-delivery helper fixes, refreshed
  pins/goldens/traces, final evidence under
  `reports/evidence/fix12/agent-20/`, and all slice reports including
  `reports/tasks/fix12a.md` and the corrected `reports/tasks/fix12b.md`.
- **Integration to main:** integrator can merge `agent-20/fix12` (no further
  pin refresh needed; re-run `fix12_pin_consistency_audit.py` on the merged
  tree to confirm).
- **Blocked residuals for follow-up when hardware/capture exists:** run a live
  original-game capture and PS4 console run for B_RUNTIME_CAPTURE,
  B_RETRY_OPTION_BYTES, B_SHOW_GROWTH_LEFT, a54 D2/D4/D5/D6, and PS4 hardware
  0/12; finish B_BP_BYTECODE cross-checks; optional a17 Ending_02
  `CS_EVENT_100_00` slice; model ending `Delay(5.0)` and `WaitNext` durations;
  `ShowGrowthScreen`/`ShowGrowthScreenLeftOnly`/`ShowLevelUp` are now consumed
  via `GrowthWidgetState` (do not wire `ctx.growth_is_level_up_only`).
- **Board closure:** `fleet-board.py validate fix12 --agent 20` then
  `fleet-board.py done fix12 --agent 20` after this report is pushed.

### Independent helper re-verification

Final tree `168120a5` was re-verified against every helper audit/tool
(owner-run commands and outputs in `reports/evidence/fix12/agent-20/`, table
above). Helper findings and their dispositions:

- **a16 (round 2)** independently verified `af2ddd78` (own baseline ctest
  205/205) and found the confirmed `IsFamOverkill` player-busted mismatch with
  original exe disassembly; fix `d899995c` integrated, a16 audit 40/40, a57 exe
  audit 8/8 on player byte `+0x120`, both-bust probe 266/532 recorded on
  a21/a31 helper evidence.
- **a6 (round 2)** independently verified `af2ddd78` and found the stale 5-arg
  a28 ablation audit; fixed in `f836e251` (45/45), evidence refreshed on final
  tree; a6 coin-flow audit 93/93 and retry state probe PASS.
- **a14** fixed persist-failure writeback truthfulness and int32 ending-token
  handling; a52 audit 42/42 and a9 bridge audit 26/26 on final tree.
- **a2 (round 4)** found and fixed the cumulative endings counter;
  launch2/launch3 regression passes in ctest 206/206.
- **a49 (round 5)** found and fixed retry branch progress-reset gating;
  72/72 audit passes and pins are unchanged.
- **a13** supplied corrected fix12b report + duplicate-DG guard (466/0).
- **a28 (r4)** supplied pin-registry update (54 checked/0 stale) and 6-arg audit
  readiness; refreshed evidence 45/45.
- **a53** found lifecycle-probe API drift and stale probe metric; API patch
  applied, assertions corrected with a19/a6 evidence, probe 61/61; a53 F2
  polarity audit 36/36.
- **a37** supplied decoded growth-widget wiring + tests/audit; integrated,
  audit 59/59, ctest 206/206, traces byte-identical.
- **a54 + a57 R2** supplied BustPlayer CFG witnesses (27/27 + 20/20, 9 parity
  tests OK) and CRLF fixture pin; D1/D3 remain BLOCKED on runtime capture,
  D2/D4/D5/D6 documented in `fix12b.md`.
- **a45/a42** supplied `IsLevelUpOnly` evidence; guidance applied (never wire
  `ShowLevelUp` into `ctx.growth_is_level_up_only`), fix12b corrected.
- **a33/a50/a24** pin-coverage and docs-staleness findings addressed by a28
  registry update, docs refresh (`770/768/596`) and stale hash comment fix;
  10 historical advisory literals remain documented in `pin_audit_verify.txt`.
