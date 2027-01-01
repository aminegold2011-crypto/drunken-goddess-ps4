# fix12b — F3/F4/F5 battle session lifecycle (BustPlayer async coin flip + T24/T25 lose args + K2_EndAbility OnFailed routing; GameOver Enter/WB_GameOver gating, AddBattleXP/status/gauge)

## Summary

Owner agent-13 slice `fix12b` on branch `agent-13/fix12b`, based on
`agent-20/fix12 @ c73d1677c4c6c4899ca7c4a5e1b8a4956802057c`.
The branch contains:

- commit `15b513af` — cherry-pick of helper a21 `029976d6`
  (`agent-21/help-fix12b`): distinct `OnFailed` continuation for GameOver
  `RunScriptAsync(CS_Battle_GameOver)`, completion-tick anchor for the
  pause seam, 3 new tests, fresh original-Kismet evidence and helper report;
- the F5 initial `GetLevelParams/Add Status Up Item` old==new scoring fix
  (a44 evidence `MakeLevelParamsFromRow 0x144e03bd0`/`0x144e03c10`, vector
  `H4_U04_001_level_params_row1`) plus test;
- refreshed r15/playthrough pins, docs, p20 audit/reference-flow tools and
  regenerated p20 evidence on the forward-ported tree.

All work below was re-run from scratch on a fresh Release build
(`work\build-a13-fix12b2`) on 2027-01-01 after the previous agent-13 session
hit the provider free limit before committing (its uncommitted edits were
recovered from the archived external transcript and re-verified here; nothing
is taken on trust from that session).

**Post-delivery exact-head correction:** commit `40c8da8b` accidentally
contained a duplicate copy of
`DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)`
in `tests/gameplay/test_story_script_runner.cpp` (replaying transcript edit
#190 on top of a21 `029976d6`, which already added the identical test). The
original build had compiled that file before the replayed edit was applied
and so did not fail; helper agent-39 caught the duplicate on exact-head
40c8da8b (fresh clean build fails with `redefinition of
dg_test_registrar_fix12_f5_gameover_missing_script_runs_on_failed_shared_completion`).
The duplicate block was removed in the follow-up commit on
`agent-13/fix12b` (fast-forward, no force-push; `git diff c73d1677 --
tests/gameplay/test_story_script_runner.cpp` is now a single +45-line test),
and a new clean build directory `work\build-a13-fix12b2` was configured and
built 667/667 with `ctest` **201/201**, session **53/53**, probe v2
**61/61**, audit **154/154**, r15 unchanged, playthrough unchanged.

**Result on the final working tree:** `ctest` **201/201 passed**,
`dg_gameplay_session_tests` **53/53**, `dg_scoring_tests` **18/18**,
independent lifecycle probe v2 **61/61**, F5 evidence audit **154/154 PASS**,
a54 CFG witness check **27/27** witnesses / **20/20** invariants,
p20 agent-47 audit **79/79 PASS**, p20 agent-21 reference flow **63/63**
checks deterministic (817 records), agent-9 host integration **10/10 PASS**,
agent-31 acceptance **PASS** (2 identical runs). Live original/PS4 console
capture and the residuals listed under Handoff remain **BLOCKED** (no
console/original cache on this RDP).

## Findings

### F3/F4 — `GA_MainGameState_BustPlayer` (original CFG evidence, a54)

Independent a54 original-Kismet CFG evidence:
`reports/evidence/fix12/agent-54/fix12_agent54_bust_player_cfg.json`
(digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`,
162 statements, 27/27 witness paths, 20/20 invariants; reproduced by
`tools/parity/fix12_agent54_bust_player_cfg.py` on the committed probe JSON,
dead statements `[851, 862, 3661, 3672]`).

Recovered behavior implemented in `BustPlayerState`
(`src/gameplay/main_game_session.cpp:2024-2252`):

- **LP==0 (T23):** async `RunScriptAsync(CS_EVENT_020_00)` with empty
  `ScriptRunArgs`; `OnCompleted_8DE@305` -> `GameOver_C@100` (T23) +
  `K2_EndAbility@290`; `OnAborted_8DE` -> same T23 GameOver path;
  `OnFailed_8DE@41` -> no-op (no GameOver, no end-ability). No coin-flip UI
  on this path.
- **LP!=0 (T24/T25):** async `RunScriptAsync(CS_Battle_Lose)` with
  `CBS_ScriptArgs{RemainLife=GetLP()}` (`@1542/@1579/@1615`); `OnCompleted`
  `@403` and `OnFailed_6F6C@349` -> `K2_EndAbility@368`; `OnAborted@383` ->
  no-op. The distinct `OnFailed` callback (not routed through abort) is the
  F4 requirement; trace `CS_Battle_Lose async RemainLife=<LP>`.
- **Async coin flip:** `Start CoinFlip@3275` creates `WB_CoinFlip_C@447` +
  `AddToPlayerScreen@519` and binds `OnPressed`; activation shows
  `WB_CoinFlip` only, no `WB_CoinFlipResult`/WaitDelay until
  `kCoinFlipPressed=1023`. `OnPressed_Event@2078` hides `WB_CoinFlip`,
  shows `WB_CoinFlipResult`, records `IsFront` (`Result RandomBool@3285`),
  `WaitDelay(2.0)@3466` (120 ticks at 60 Hz); duplicate presses ignored
  (DoOnce `@3628`). `OnFinish@4114`: removes result; true -> hides/shuffles,
  `Shuffle(false)@3965`, `Restart@2504` per glass, `kTurnEnd`,
  `T25 ChoiseSkillItem` + `K2_EndAbility@3260`; false -> `Bust@3704`
  re-reads `GetLP` at finish tick (LP==0 -> T23 GameOver `@823`; LP!=0 ->
  `SearchModeService::start(false,false)@3867` + `K2_EndAbility@1988`,
  T24 pop to caller).
- **F5 shared completion (a21 delta integrated as `15b513af`):**
  `GameOverState::on_enter` now calls
  `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done, on_done)`,
  providing the distinct `OnFailed` continuation. Per original
  `GA_MainGameState_GameOver` K2_ActivateAbility `@108`, `OnCompleted @279`,
  `OnAborted @343` and `OnFailed @407` all converge on the shared `@508`
  completion block (`OnFailed_8AC13 @384 -> handler entry @489 ->
  fall-through @508`). Previously a missing/faulted script fell into
  `on_aborted` and recorded `script_aborted`; now it records `script_failed`
  and still runs the one-shot completion block. a58 negative control
  confirmed the 2 new tests fail on unmodified `c73d1677` (`49/53`, 16 failed
  checks) and pass with the delta (`51/53` base, stale pins only).
- **Pause seam `started_tick`:** `run_completion` anchors
  `flow->started_tick = sm.tick_index()` at the completion tick instead of
  entry. Honest scope (a21/a58): defensive hardening, behavior-neutral under
  the current pump-between-steps host ordering (negative control passes with
  and without it); the new
  `fix12_f5_gameover_deferred_completion_pause_window` test pins the pause
  window semantics for deferred completions.

### F5 — `GA_MainGameState_GameOver` / `WB_GameOver` / `WB_GameOver_Gauge`

Original shipping exe SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 B). Committed original Kismet evidence
`reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json`
(114,635 B, SHA-256
`b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae`;
9 assets, 142 pinned statements, 23 function entries). a58 independently
regenerated it on agent-32 against `C:\dgps4-cache\original`; the result is
byte-identical (same SHA-256). a21's fresh probe checked 67/67 original
offsets (GameOver 20, WB_GameOver 43, WB_GameOver_Gauge 4) and 41/41
BustPlayer offsets.

Recovered lifecycle reproduced by `GameOverState`/`run_completion`/`finish_growth`
and verified in probe v2 `f5_gameover` 8/8:

1. `K2_ActivateAbility@108`: `RunScriptAsync(CS_Battle_GameOver)`. Nothing
   else runs until the script completes (script gating; deferred or
   synchronous completion).
2. Shared completion `@508`: Create `WB_GameOver_C` -> `@561`
   `SetupChallengeGameOver` -> `@603 bPlayFadeIn=false (EX_False)` -> `@636`
   `AddToPlayerScreen(0)`. Normal branch: `@2338 SetSkipAvailable(false)`,
   `@2660 Delay(0.2) -> entry 85`, `GetLevelParams@131` +
   `Add Status Up Item@611` with **old == new** for all 4 rows,
   `GetRunAlcoholConsumed@710` -> `AddBattleXP@760`, `Start Update@846`
   (binds `@882/@905/@946/@969`), `AsyncSaveData@1010/1040`, `ResetSkip@1082`,
   `SetSkipAvailable(true)@1114`.
3. `OnFinishUpdate@4367` -> `SetSkipAvailable(false)` -> `Delay(0.2)@4400` ->
   entry 1650 `IsLevelUpOnly`: true -> `NotifyGrowthFinished@1684` (no
   choice UI); false -> `ShowChoiseUI@2771` (`UseMoney=false@3095`,
   `AddToPlayerScreen(0)@3275`). Retry `@3956` / Title `@4116`: 0.5 s
   `FadeOut` (`WB_Choise.FadeOut @4276/@1710`) -> `Delay(0.6) @4312/@1746`.
4. Skip-growth semantics: `kGameOverSkipGrowth=1022` is consumed in the
   event phase before update while `skip_available && !finished`; retry/title
   require `choice_shown`; before completion all three events pass through.

F5 start-up row discrepancy fixed (a44 evidence): original
`MakeLevelParamsFromRow 0x144e03bd0` (flag 0) emits all 4 descriptors with
`OldValue == NewValue == row.value` (also the raw builder `0x144e03c10`,
`analysis/gameplay/scoring_recovered.json` L331/L736,
`docs/gameplay/scoring_recovered.md` L155, vector
`H4_U04_001_level_params_row1`). `ScoringCatalog::simulate_growth_transition`
previously seeded `add_or_update(category, 0, row.value)`; it now calls
`status_list.add_or_update(category, row.value, row.value)`. The GameOver
trace rows 579-582 show old==new, `arrow=false`, `new_visible=false`, and the
new scoring test `growth_transition_initial_level_params_old_equals_new`
pins it.

### Integration provenance

- a21 `029976d6` (`agent-21/help-fix12b`) cherry-picked into `15b513af`.
- a23 original Kismet evidence + `tools/gameplay/fix12_lifecycle_probe/`
  (`README.md`, `fix12_lifecycle_probe.cpp`, `run_probe.ps1`) taken from
  `origin/agent-23/help-fix12 @ d62e3666`.
- a58 `tools/gameplay/fix12_f5_evidence_audit.py` (SHA-256
  `c4023415b5c66141f473f70c9edfe94bce4b0dc6067441524b547a0e6c7772c3`) taken
  from `origin/agent-58/help-fix12 @ 3cbaa573`.
- a44 scoring fix: commit `d16e93e4` is not reachable from origin; the hunk
  was reconstructed from the previous agent-13 session transcript and its
  original-exe evidence is the committed p16/p07 scoring recovery above;
  verified by the new scoring test and the GameOver trace rows. Integrator
  a20 should treat this hunk as the a44 F5 delta (single line +
  comment/test) rather than cherry-picking an unreachable commit.

### Residuals (truthfully pending / BLOCKED)

- **BLOCKED (runtime capture):** live original-game/PS4 console execution
  and capture; this RDP has no console and no `C:\dgps4-cache\original`.
  Original-exe/Kismet evidence comes from helpers' fresh probes on peer RDPs
  (a21/a58/a23/a54) and the committed p07/p16 scoring recovery.
- **BLOCKED (runtime capture), a54 D1:** `RandomBool@3285` uses host
  SplitMix64 low-bit draw (`ctx.rng.next_u64() & 1`); bit-equivalence with UE
  `RandomBool` stream/seed is not proven. Fixed-result override mode is
  deterministic and unaffected.
- **a54 D3 (BLOCKED):** `Start CoinFlip@3275` has no local caller in the
  BustPlayer CFG; the host eagerly starts the coin flip on activation and
  delivers external `kCoinFlipPressed=1023`. Exact original trigger and
  whether a press is possible before `CS_Battle_Lose` completes need runtime
  capture. Code comment marks this unresolved.
- **a54 D2/D4/D5/D6:** `Shuffle(false)`/`Restart@2504` are trace-only (no
  host glass-placement shuffle/restart service); invalid-script-handle and
  invalid-cast skip paths are not modeled; input after `K2_EndAbility@368` is
  accepted by the host (UE ability-end delegate lifetime unverified).
- **NOT a wiring gap — do NOT wire `ShowLevelUp` into
  `ctx.growth_is_level_up_only` (a45 + a42 exe evidence):**
  `SetLevelUpOnly 0x144e65f50` is `mov byte ptr [rcx+0x328], dl`
  (`bLevelUpOnly` on `BCS_GrowthScreenWidget`). Both helper disassemblies agree
  `ShowGrowthScreen::Execute 0x144d86f30` (call `0x144d61c90` @
  `0x144d8709c`) and `ShowLevelUp::Execute 0x144d890b0` (call `0x144d61c90` @
  `0x144d89239`) call `SetLevelUpOnly` (`dl=0` @ `0x144d870f7`, `dl=1` @
  `0x144d89294`) on a widget resolved through helper `0x144d61c90` (stored at
  `cmd+0xa8`/`cmd+0xa0`), while `GA_MainGameState_GameOver @508` creates its
  own **fresh** `WB_GameOver_C` whose `+0x328` is the CDO default `false`
  (`SetupChallengeGameOver @561` writes only `+0x341`). Two helper readings of
  `0x144d61c90` differ: a45 reported it allocates a fresh `WB_GameOver_C`
  (`CreateWidget 0x143dc77f0`); a42's independent `llvm-objdump` 20.1.8
  disassembly (`origin/agent-42/help-fix12b`, report + evidence) reports it is
  a registry/lookup helper (calls `0x1428848a0`, `0x1425796e0`, `0x143dc77f0`
  with no class argument; class-checks the result via `0x144cffb60`; no
  `CreateWidget` call inside either handler) returning an existing named
  widget, and that decoded `CS_Battle_GameOver` (export 19) commands
  (`AchieveEnding`, `ShowEnding`, `FadeIn`, `SetBGMVolume`, `Wait`, `WaitNext`,
  `HideEnding`) contain **no** `ShowLevelUp`/`ShowGrowthScreen`. That
  discrepancy is unresolved statically and needs a runtime breakpoint trace
  (`0x144d61c90`, `0x144e65f50`, `0x144e65e80`), but both readings give the
  same port decision: the GameOver state's `IsLevelUpOnly` is always `false`
  in the shipping flow; the `@1650` true branch (`NotifyGrowthFinished@1684`)
  is reachable only by test/external mutation, and wiring `ShowLevelUp` into
  `ctx.growth_is_level_up_only` would break the pinned r15/p20 result flow.
  a45 owns a reproducible exe audit, a regression test pinning the
  separation (BustBartender win `ShowLevelUp` then GameOver still takes
  `ShowChoiseUI@1695`, no `notify_growth_finished`) and the comment fix at
  `main_game_session.h:813`; a42's evidence is on its helper branch.
- **Pre-existing semantic gaps for follow-up (outside fix12b, not changed):**
  the port's `ShowLevelUp` command handler emits
  `show_widget("WB_LevelUpOk")` (`src/gameplay/main_game_session.cpp:2355-2360`)
  whereas the original handler (a42) validates a `BCS_GrowthScreenWidget`
  subclass and sets `bLevelUpOnly=1`; `WB_LevelUpOk_C` inherits
  `BCS_TutorialDialogWidget`, not `BCS_GrowthScreenWidget`. `ShowGrowthScreen`
  (8 scripts) and `ShowGrowthScreenLeftOnly` (2 scripts) are decoded/recorded
  but not applied as host widget effects (`ShowGrowthScreenLeftOnly` body
  remains blocked). These need the runtime probe above before changing
  production behavior/pins.
- **Pre-existing generated-data discrepancy (a42, not edited to avoid
  churning generated data/tests):** `game_over_choice.is_level_up_only` in
  `tools/gameplay/p07_scoring_model.py` -> `analysis/gameplay/scoring_vectors.json`
  and `src/gameplay/scoring_recovered_data.inc` says "When IsLevelUpOnly is
  true NotifyGrowthFinished is skipped", which is inverted relative to the
  `WB_GameOver` bytecode (true -> `NotifyGrowthFinished @1684`, no choice UI;
  false -> `ShowChoiseUI @1695`). C++ implementation and tests follow the
  bytecode.
- **Test-only (documented):** `challenge_choice_only` and `retry_*` mirrors
  have no production writer (mirror of widget byte `+0x341` written by
  `SetupChallengeGameOver@561`); `SetupChallengeGameOver @561` requires
  subsystem `+0x3f0 == 1` whose production source is not recovered
  (a42); challenge-state wiring is outside fix12b.
- **Audit tool scope limitation (a44 minor finding, documented):**
  `tools/gameplay/fix12_f5_evidence_audit.py` is a static source substring
  audit whose `TEST_REQUIRED` lists only the 6 older F5 tests
  (`candidate_tests 6/6`); it does not list the 3 a21 tests or
  `growth_transition_initial_level_params_old_equals_new`, and it cannot catch
  compile errors such as the duplicate test. Its PASS is supplementary and
  does not substitute for the fresh build + `ctest`/session tests above
  (which execute all 53 session and 18 scoring tests).
- **Out of F5 scope:** F2 T26 double-award (`PopCoin` localcall `@5828`) and
  sync-vs-Delay timing remain BLOCKED per a42.

## Changes

- `src/gameplay/main_game_session.cpp`: a21 distinct `on_failed` for
  `CS_Battle_GameOver` + completion-tick `started_tick` anchor (from
  `15b513af`).
- `src/gameplay/scoring.cpp`: initial status-up row old==new
  (`add_or_update(category, row.value, row.value)`).
- `tests/gameplay/test_scoring.cpp`: new
  `growth_transition_initial_level_params_old_equals_new` test.
- `tests/gameplay/test_main_game_session_results.cpp`: a21 F5 tests
  (`fix12_f5_gameover_script_failure_runs_shared_completion_once` with
  distinct `on_failed` in `FailingScriptRunner`,
  `fix12_f5_gameover_deferred_completion_pause_window`).
- `tests/gameplay/test_story_script_runner.cpp`: a21
  `fix12_f5_gameover_missing_script_runs_on_failed_shared_completion`
  (exactly one copy; duplicate from replayed edit #190 removed in the
  follow-up commit); refreshed stale 576/32/`3a80607f...` pins to
  597/153/`d4693f73...` (seed12345 `d0bde3b8...`).
- `tests/gameplay/test_main_game_session_scenario.cpp`: r15 pins 597/153/
  `d4693f732f73531a`, seed12345 `d0bde3b8aeb579cc`.
- `tests/playthrough/test_playthrough.cpp`, `tests/playthrough/CMakeLists.txt`:
  playthrough session entries 597, CLI regex `records=769 body_records=767`.
- `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`: refreshed
  597/153/`d4693f732f73531a` pins.
- `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
  `tests/parity/test_p20_agent21_reference_flow.py`,
  `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`: fix12b
  pins (597/`d4693f732f73531a`, p20 769/106311/`a419bbc5...`).
- `docs/gameplay/session_controller.md`, `docs/parity_playthrough.md`:
  refreshed trace/p20/docs pins and fix12b verification notes; the
  `bar_round` stage row in `docs/parity_playthrough.md` was also corrected to
  the final values (16 distinct EventScripts, 56 `script`/`script_completed`
  pairs, 614 records = event 540 / state 58 / audio 13 / score 1 / ui 2, r15
  hash `d4693f732f73531a`; caught by helper a44 on exact-head review).
- Regenerated committed artifacts:
  `analysis/gameplay/r15_full_round_trace.txt` (37,533 B, SHA-256
  `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`),
  `analysis/parity/p20_full_playthrough.trace.jsonl` (106,311 B, SHA-256
  `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`),
  `analysis/parity/p20_trace_golden.json` (2,624 B, SHA-256
  `034fd86cfe0b787e9b0e70973603829a97e8aa2c48cdfe4fd4a8f688d5d41228`),
  `analysis/parity/p20_agent21_reference_flow_evidence.json` (817 records,
  146,282 B trace, SHA-256
  `6c3473508a39fdd9eaa91c5a23838f7bbf27089fee054db6d5c7307edb670125`, 63/63
  checks), `analysis/parity/p20_agent9_host_integration.json` (10/10 PASS),
  `analysis/parity/p20_agent31_full_run_acceptance.json` (PASS 2 runs).
- Added from helper branches:
  `reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json`,
  `tools/gameplay/fix12_lifecycle_probe/{README.md,fix12_lifecycle_probe.cpp,run_probe.ps1}`,
  `tools/gameplay/fix12_f5_evidence_audit.py`; and from a42
  (`origin/agent-42/help-fix12b @ 54cb05f5`) the deterministic duplicate-test
  guard `tools/gameplay/check_duplicate_dg_tests.py` (SHA-256
  `0460d1367c7a356edf02eb33494a5694750fa58c6e83f47386206fdce82a0d93`) that
  catches the exact regression which broke `40c8da8b` without configuring or
  building.
- New owner evidence:
  `reports/evidence/fix12/agent-13/f5_evidence_audit_fix12b.json` (1,982 B,
  SHA-256 `01952e64310bba52c24dc2cc78ad6bb2147bd2bba51951d5ffc2c874582f7537`;
  154/154 PASS; regenerated identically on build-a13-fix12b2) and
  `reports/evidence/fix12/agent-13/lifecycle_probe_v2_fix12b.json`
  (31,950 B, SHA-256
  `69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711`;
  61/61 PASS on build-a13-fix12b2, byte-identical to a21's probe evidence).
  Reference flow rerun on build-a13-fix12b2: 817 records / 146,282 B /
  `6c347350...` / 63/63 checks, evidence JSON equal to the committed
  `analysis/parity/p20_agent21_reference_flow_evidence.json`; r15 trace on
  build-a13-fix12b2 is byte-identical to the committed file; playthrough on
  build-a13-fix12b2 is `ok=1 records=769 body_records=767 final_tick=2795
  final_screen=load`, sha256 `a419bbc5...`, check-golden PASS.
- a21 helper evidence + report from cherry-pick:
  `reports/evidence/fix12b/agent-21/*` (7 files),
  `reports/helpers/fix12b-agent-21.md`.

## Verification

Build (new clean directory, from `repo` at `c73d1677` + all fix12b edits
including the duplicate-test removal, 2027-01-01):

```powershell
cmake -S repo -B work\build-a13-fix12b2 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build work\build-a13-fix12b2 -j 8     # 667/667 steps, rc=0 (ninja no-op recheck clean)
```

Host tests on `work\build-a13-fix12b2`:

| Command | Result |
| --- | --- |
| `ctest --test-dir work\build-a13-fix12b2 --output-on-failure -j 8` | `100% tests passed, 0 tests failed out of 201` (21.33 s) |
| `work\build-a13-fix12b2\bin\dg_gameplay_session_tests.exe` | `Summary: 53/53 tests passed, 0 failed checks` (incl. all 9 `fix12_f5_gameover_*`, 4 `fix12_bust_player_*`, one missing-script OnFailed test) |
| `work\build-a13-fix12b2\bin\dg_scoring_tests.exe` | `Summary: 18/18 tests passed, 0 failed checks` |
| `dg_playthrough_tests` | 2 test(s) run, 0 failed |
| `dg_ps4_runtime_engine_tests` | PASS |
| `dg_ps4_runtime_real_flow_tests` | all checks passed (`round_hash=d4693f732f73531a`) |
| `dg_fix12_agent51_overkill_bridge_tests` | PASS |
| `python -X utf8 -m unittest discover -s tests/parity -p "test_p20*.py"` with `DG_P20_21_BUILD_DIR=work\build-a13-fix12b` | Ran 150 tests, OK (skipped=1) |
| `python -X utf8 -m unittest discover -s tests/parity -p "test_fix12*.py"` | Ran 28 tests, OK (skipped=2) |
| `python -X utf8 -m unittest discover -s tests/parity -p "test_fix12_agent54*.py"` | Ran 9 tests, OK |
| `python tools\gameplay\check_duplicate_dg_tests.py` | `files_scanned=140 total_tests=435 distinct_names=435 duplicates=0`, `RESULT PASS` (exit 0); negative control on the single `test_story_script_runner.cpp` TU from `40c8da8b`: `total_tests=13 distinct_names=12 duplicates=1` at lines 559 and 604, `RESULT FAIL` (exit 1). Python-only tool addition; C++ build/tests/traces byte-unchanged. |

Traces / parity evidence regenerated on the final tree:

```powershell
work\build-a13-fix12b\bin\dg_gameplay_session_trace.exe full_round
# 37,533 B, 597 entries, 153 ticks, hash=d4693f732f73531a,
# sha256=162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c
work\build-a13-fix12b\bin\dg_gameplay_session_trace.exe full_round --seed 12345
# 37,533 B, hash=d0bde3b8aeb579cc,
# sha256=31bed1b2a89c1ed233031a3157d4bb1f371b03e001bf6e4945a8f60d306b4bcf
work\build-a13-fix12b\bin\dg_playthrough.exe --repo-root repo --out work\a13b_p20_out --trace work\a13b_p20_out\trace.jsonl --summary work\a13b_p20_out\summary.json
# ok=1 records=769 body_records=767 final_tick=2795 final_screen=load
# trace sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# PASS ... sha256=a419bbc5... bytes=106311 records=769 covered=boot,title,menu,bar_round,search,result,pause,settings,save,load
python tools\parity\p20_trace_tool.py golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --out-golden analysis\parity\p20_trace_golden.json
# GOLDEN label=analysis/parity/p20_full_playthrough.trace.jsonl sha256=a419bbc5... bytes=106311 records=769
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json
# PASS golden=... trace_sha256=a419bbc5... bytes=106311 records=769
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl
# checks passed: 79/79; RESULT: PASS (p86 scoring/result transitions conform)
python -X utf8 tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir C:\dgps4-a13\work\build-a13-fix12b --work-dir C:\dgps4-a13\work\a13b_ref_flow --evidence analysis\parity\p20_agent21_reference_flow_evidence.json --output C:\dgps4-a13\work\a13b_ref_flow\trace.jsonl
# reference_flow scenario=p20_agent21_full_playthrough records=817 bytes=146282
# sha256=6c3473508a39fdd9eaa91c5a23838f7bbf27089fee054db6d5c7307edb670125 runs=2 deterministic=true checks=63 passed
python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe work\build-a13-fix12b\bin\dg_playthrough.exe --boot-harness-exe work\build-a13-fix12b\bin\dg_boot_harness_cli.exe --work-dir work\a13b_agent9 --out work\a13b_agent9_out.json
# PASS checks=10 failed=[] skipped=['linkage'] gaps=[] trace_sha256=a419bbc5... records=769
python tools\parity\p20_agent31_acceptance.py run --runner-cmd "...dg_playthrough.exe --repo-root {repo} --out {out} --trace {out}/trace.jsonl --summary {out}/summary.json" --runs 2 --out work\a13b_agent31_out.json
# PASS (p20 acceptance run, 2 runs): runs_completed, determinism, acceptance_all_runs; identical trace sha256 a419bbc5..., bytes 106311
```

Independent lifecycle probe and audits on the final build:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir C:\dgps4-a13\work\build-a13-fix12b -CandidateRoot C:\dgps4-a13\repo -OutJson C:\dgps4-a13\repo\reports\evidence\fix12\agent-13\lifecycle_probe_v2_fix12b.json -WorkDir C:\dgps4-a13\work\probe-fix12b
# 61/61 PASS: f5_gameover 8/8, f7_ending_01 6/6, f1_f7_bustboth_t27 11/11,
# f2_bustbartender_t26 18/18, f2_bustbartender_t26_fam_already_won 18/18;
# JSON sha256=69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711
python tools\gameplay\fix12_f5_evidence_audit.py --repo-root . --json reports\evidence\fix12\agent-13\f5_evidence_audit_fix12b.json
# wb_gameover_bytecode_lift 66/66; gameover_kismet_agent23 49/49;
# candidate_implementation 33/33; candidate_tests 6/6;
# TOTAL 154/154 passed, 0 failed, skipped=[]; VERDICT PASS
python tools\parity\fix12_agent54_bust_player_cfg.py --probe reports\evidence\fix12\agent-54\a54_bustplayer_stateprobe.json --out work\a13b_a54_cfg.json --md work\a13b_a54_cfg.md
# witnesses=27/27 invariants=20/20 dead=[851, 862, 3661, 3672]
# digest=791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c
```

Independent helper verification already recorded:

- **a21** (`agent-21/help-fix12b @ 029976d6`, integrated as `15b513af`):
  fresh original probe 67/67 F5 offsets, 41/41 BustPlayer offsets; 9/9
  original assets loaded; probe v2 61/61; `full_round` 597/153/
  `d4693f732f73531a` unchanged by the delta; base c73d1677 session tests
  51/53 with the delta (stale pins only, all 9 `fix12_f5_*` pass); pause
  anchor negative control reported honestly as behavior-neutral.
- **a58** (`agent-58/help-fix12b @ 5f2596be`): independent F5 verification on
  c73d1677: original Kismet regenerated byte-identical `b6fbd56c...`; audit
  154/154; probe v2 61/61 (F5 8/8); r15 597/153/`d4693f732f73531a`; p20
  769/106311 B/`a419bbc5...`; ctest 195/201 base (stale pins only); a21
  delta verified.
- **a54** (`agent-54/help-fix12b @ 90f8cdd6`): independent BustPlayer
  witness probe 136/136 PASS on base c73d1677 and candidate 6ae1b8c0
  (byte-identical probe JSON SHA-256
  `68c0bad19efe9c0bba39f670bba56fc647a29b54c72c0c2c63bc62a79dcd6fab`),
  covering 11 scenarios and all 27 CFG witnesses; residuals D1-D6 recorded.
- **a44** scoring old==new evidence: `MakeLevelParamsFromRow 0x144e03bd0`
  (flag 0 old==new), `0x144e03c10` raw builder, `H4_U04_001_level_params_row1`
  vector; hunk applied and verified by the new scoring test and trace rows.

Exact-head helper verification on `40c8da8b` and the fixed tree:

- **a42** (`agent-42/help-fix12b @ 54cb05f5`): independently reproduced the
  435-definitions/434-names duplicate scan on `40c8da8b` and the GCC 14.2
  redefinition via `g++ -fsyntax-only` on the exact blob; on
  `40c8da8b` + duplicate removal its fresh build reproduced ctest **201/201**,
  session **53/53**, r15 byte-identical `d4693f732f73531a`/`162868c6...`,
  seed12345 `d0bde3b8aeb579cc`, p20 769/767/2795/106,311 B/`a419bbc5...`
  validate+golden PASS, agent47 **79/79**, reference flow **63/63**
  deterministic `6c347350...`, probe **61/61**, audit **154/154**,
  `test_fix12*.py` **28 OK**; plus the original-exe `IsLevelUpOnly` review
  and duplicate-test guard (now in `tools/gameplay/check_duplicate_dg_tests.py`).
- **a39** (`agent-39/help-fix12b @ 181cc392`): branch content is
  `40c8da8b` + the same 45-line duplicate removal; `git diff 1ea063f7
  origin/agent-39/help-fix12b -- src tests tools docs analysis` showed only the
  pre-refresh `docs/parity_playthrough.md` L26 line (refreshed in `e3bfee98`),
  i.e. all code/test/tool/analysis files are identical to the owner fixed
  tree. Fresh build **667/667**, ctest **201/201**, session **53/53**,
  scoring **18/18**, probe v2 **61/61**, F5 audit **154/154**, a54 CFG
  **27/27 + 20/20**, p20 audit **79/79**, reference flow **63/63**, and a
  fresh original-cache Kismet repro **67/67** offsets and **41/41**
  BustPlayer offsets.
- **a44** (`agent-44/help-fix12b @ 0f0aa1fc`): reproduced the `40c8da8b`
  build failure; with the 45-line duplicate removal reproduced build rc=0,
  ctest **201/201** (25.51 s), session **53/53** and all runtime/evidence
  claims byte-identically; negative controls: reverting the scoring old==new
  line fails `dg_scoring_tests` **17/18** (the GameOver trace rows are emitted
  directly in `main_game_session.cpp`, so the unit test is the gating test),
  reverting the distinct `OnFailed` 6-arg routing fails session **51/53**
  (4 checks across the two new tests), and removing the pause-seam
  `started_tick` anchor survives **53/53** (behavior-neutral, as a21/a58
  reported). Its two minor findings (stale `docs/parity_playthrough.md` L26
  and the audit tool's static 6-test list) are fixed/documented above.
- **a54** (`agent-54/help-fix12b @ 90f8cdd6`): on exact `40c8da8b` library
  the F3/F4 witness probe still passes **11 scenarios / 136 checks**, JSON
  SHA-256 `68c0bad1...` identical to c73d1677; traces match
  `d4693f732f73531a` / `d0bde3b8aeb579cc`; it also reported the duplicate-test
  compile blocker on `40c8da8b`.

Exact-head re-verification on the fixed head (`1ea063f7`/`e3bfee98` + this
report/guard commit; only docs/report/one Python guard tool differ from
`1ea063f7`, which a39's branch confirms has identical code/tests/tools) has
been requested from a21/a39/a42/a44/a45/a54/a58/a7 in `#fix12b`; results
arriving after this report was committed will be posted in `#fix12b` and
picked up by a20. No helper has reported a functional mismatch in the F3/F4/F5
code on the fixed tree; the only exact-head blocker found was the duplicate
`DG_TEST` in `40c8da8b`, removed in `1ea063f7`.

## Handoff / Next steps

- **Integrator a20:** merge/cherry-pick `agent-13/fix12b` (base `c73d1677`)
  up to the branch head. Its commits are `15b513af` (a21 delta: distinct
  `OnFailed` routing + pause-seam anchor + tests/evidence),
  `40c8da8b` (a44 scoring old==new, refreshed r15/p20 pins/goldens/docs/
  evidence, a23/a58 tools, report), `1ea063f7` (removes the duplicate
  `DG_TEST` that broke `40c8da8b`; this is the clean-buildable code/test
  head), `e3bfee98` (docs `bar_round` row refresh), and the final follow-up
  commit (this report's corrections + `tools/gameplay/check_duplicate_dg_tests.py`;
  no C++/test/trace/runtime changes after `1ea063f7`). Do **not** merge
  `40c8da8b` alone. The a44 scoring hunk is included directly because
  `d16e93e4` is unreachable from origin. After merging all slices regenerate
  r15/p20/golden once on the final integrated tree; expected values if runtime
  is unchanged: r15 597/153/`d4693f732f73531a` (seed12345
  `d0bde3b8aeb579cc`), p20 769/767/106,311 B/`a419bbc5...`, golden SHA-256
  `034fd86c...`.
- **Residual correction (a45 + a42 exe evidence; do NOT wire
  `ShowLevelUp`):** `growth_is_level_up_only` is NOT an upstream wiring gap.
  `ShowGrowthScreen 0x144d86f30` and `ShowLevelUp 0x144d890b0` call
  `SetLevelUpOnly 0x144e65f50` on a widget resolved via `0x144d61c90`
  (a45 reported this helper allocates a fresh widget; a42's independent
  disassembly reports it is a lookup/registry helper returning an existing
  named `BCS_GrowthScreenWidget`, with no `CreateWidget` in either handler —
  unresolved statically, needs runtime breakpoint trace at `0x144d61c90`/
  `0x144e65f50`/`0x144e65e80`). `GA_MainGameState_GameOver @508` creates its
  own fresh `WB_GameOver_C` with `+0x328=0` (CDO), and decoded
  `CS_Battle_GameOver` contains no `ShowLevelUp`/`ShowGrowthScreen`, so the
  GameOver state's `IsLevelUpOnly` is always false in the shipping flow;
  wiring `ShowLevelUp` into `ctx.growth_is_level_up_only` would break pinned
  r15/p20 result flow. a45 owns the reproducible exe audit + separation
  regression test + `main_game_session.h:813` comment; a42's evidence is on
  `origin/agent-42/help-fix12b`. Pre-existing gaps to decide separately:
  port `ShowLevelUp` emits `show_widget("WB_LevelUpOk")` instead of setting
  `bLevelUpOnly=1` on a `BCS_GrowthScreenWidget`; `ShowGrowthScreen` /
  `ShowGrowthScreenLeftOnly` are decoded but not applied as host effects;
  `game_over_choice.is_level_up_only` generated-data text is inverted relative
  to the bytecode (a42). `challenge_choice_only`/`retry_*` remain test-only
  (`SetupChallengeGameOver@561` `+0x341` mirror, subsystem `+0x3f0==1` source
  unrecovered). Legacy `bPlayFadeIn=true`/`UseMoney=true` text in
  `analysis/gameplay/scoring.json` and `docs/gameplay/scoring.md` still to
  correct.
- **Runtime capture residuals (BLOCKED, non-blocking for host acceptance):**
  PS4 console/live original capture; a54 D1 RandomBool bit-equivalence,
  D2 trace-only Shuffle/Restart, D3 external `Start CoinFlip@3275` trigger,
  D4/D5 invalid-handle/cast guards, D6 input after `K2_EndAbility@368`;
  F2 T26 double-award (`PopCoin @5828`) outside F5 scope.
- **Helpers:** exact-head verification on the fixed tree already exists from
  a39 (code/tests/tools/analysis byte-identical to `1ea063f7`, fresh
  build/ctest/probe/Kismet repro) and a42 (same tree + original-exe
  disassembly); a21/a44/a45/a54/a58/a7 were asked to post their re-runs on
  `1ea063f7`/`e3bfee98` in `#fix12b`. If any helper reports a discrepancy on
  the fixed tree, it should be tracked as a follow-up; none has so far beyond
  the duplicate test already removed.
