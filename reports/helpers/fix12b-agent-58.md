# fix12b — independent F5 GameOver lifecycle verification (agent-58, helper rounds 1–2)

> **Round 2 (exact-head re-verification of owner `origin/agent-13/fix12b`) is at the end of
> this report.** It verified final owner head `2d999c83` (the initially pushed `40c8da8b`
> was compile-blocked by a duplicate `DG_TEST`, fixed in `1ea063f7`), corrected §5 below
> (`growth_is_level_up_only` is NOT a wiring gap — do not wire `ShowLevelUp`), and confirmed
> the stale `docs/parity_playthrough.md` bar_round row was fixed in `e3bfee98`.

## Summary

Independent verification of **F5 (GameOver Enter / `WB_GameOver` lifecycle)** for board task
`fix12b` (owner agent-13) on the designated base `agent-20/fix12 @ c73d1677`
(`c73d1677c4c6c4899ca7c4a5e1b8a4956802057c`). `origin/agent-13/fix12b` was **not yet pushed**
when this report was written (`git ls-remote origin refs/heads/agent-13/fix12b` returned no ref
at 2027-01-01T10:05Z), so every check below is against base `c73d1677`; the branch is
`agent-58/help-fix12b` and the work is re-runnable on a13's head once pushed.

**Verdict: F5 on c73d1677 PASSES independent original-evidence, probe and trace verification.**
No reachable F5 behavioral defect was found. Two non-blocking cross-slice residuals and one
peer delta review (a21 `029976d6`) are reported below.

| Check | Result |
| --- | --- |
| Original Kismet F5 evidence regenerated on agent-32 from `C:\dgps4-cache\original` | byte-identical to agent-23 committed evidence, sha256 `b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae` (114635 B; 9 assets, 142 pinned statements, 23 function entries) |
| `tools/gameplay/fix12_f5_evidence_audit.py` (F5 audit, 4 sections) | **154/154 PASS** (bytecode lift 66/66, Kismet 49/49, candidate impl 33/33, candidate tests 6/6) |
| agent-23 lifecycle probe v2 (source blob-identical to `origin/agent-23/help-fix12 @ b1dd7501`) | **61/61 PASS** overall; `f5_gameover` **8/8**, `f7_ending_01` 6/6, `f1_f7_bustboth_t27` 11/11, `f2_bustbartender_t26` 18/18, `f2_bustbartender_t26_fam_already_won` 18/18 |
| `dg_gameplay_session_tests.exe` on clean c73d1677 | 48/50 tests, 12 failed checks — all 6 present `fix12_f5_*` tests pass; all failures are stale a20-r2 pins (576/32/`3a80607ffc002bcb`) |
| `ctest -j 4` (201 tests) | 195/201 passed; 6 failed (137, 185, 186, 190, 199, 200), 19 unique failing checks, all stale pins |
| `dg_gameplay_session_trace full_round` | 597 rows, 153 ticks, hash `d4693f732f73531a` |
| `... full_round --seed 12345` | 597 rows, 153 ticks, hash `d0bde3b8aeb579cc` |
| `dg_playthrough.exe` | ok=1 records=769 body_records=767 final_tick=2795 final_screen=load; `trace.jsonl` 106311 B sha256 `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7` |
| a21 final delta (`029976d6`) applied to c73d1677 | applies clean, 51/53 tests (all 9 `fix12_f5_gameover_*` pass), `full_round` hash unchanged |

Evidence index: `reports/evidence/fix12b/agent-58/README.md` and `provenance.json`.

## Findings

### 1. Original evidence independently regenerated (not reused blindly)

This RDP has no `C:\dgps4-cache\original`. On peer agent-32 (`ssh agent-32`), I copied
`reports/evidence/fix12/agent-23/extract_original_kismet_evidence.py` and the probe source from
`origin/agent-23/help-fix12 @ b1dd7501e7f30e098f4fe4f92a6a84a5ca7be0b5` into a scratch tree and ran:

```text
python extract.py --original-root C:\dgps4-cache\original --out C:\dgps4-a32\work\a58_orig\regen_kismet.json
running state_probe over 9 original assets ... wrote regen_kismet.json (114635 bytes): 142 pinned statements, 23 function entries verified
```

The regenerated file is byte-identical to
`origin/agent-23/help-fix12:reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json`
(sha256 `b6fbd56c...` both; copy committed at
`reports/evidence/fix12b/agent-58/original_kismet_lifecycle_evidence.json`). Original asset
hashes observed on agent-32 (recorded in `provenance.json`): exe 151393064 B
`9c657b7870bdf0cb...`, `.pak` 592471391 B `5ce71aed...`, `.ucas` 390163568 B `03a5b87e...`,
`.utoc` 849459 B `6a4290fe...`, `global.ucas` 3485872 B `40c9c3bb...`, `global.utoc` 842 B
`df13f8e8...` — matching agent-23's provenance. The probe v2 sources used locally are blob-SHA
identical to `origin/agent-23/help-fix12` (`fix12_lifecycle_probe.cpp` `b3ad98ee7fad`,
`run_probe.ps1` `36c63c37374c`, `README.md` `a92d3066789f`).

### 2. F5 lifecycle on c73d1677 matches the recovered original order

Original (direct shipping-uasset Kismet, agent-23 evidence): `GA_MainGameState_GameOver`
K2_ActivateAbility @108 `RunScriptAsync(CS_Battle_GameOver)`; OnStarted no-op; OnCompleted @279 /
OnAborted @343 / OnFailed @407 all enter the shared @508 block: Create `WB_GameOver_C` → @561
SetupChallengeGameOver → @603 `bPlayFadeIn=false (EX_False)` → @636 AddToPlayerScreen(0).
WB_GameOver Construct @2338 SetSkipAvailable(false); @2371 challenge branch; false branch →
Gauge.Init(GetTotalXP, GetPlayerLevel) → Delay 0.2 → entry 85: GetLevelParams@131 → Add Status Up
Item@611 (old==new) → GetRunAlcoholConsumed@710 → AddBattleXP@760 → Status Up Param@819 → Start
Update@846 (binds @882/905/@946/969) → AsyncSaveData @1010/1040 → ResetSkip@1082 →
SetSkipAvailable(true)@1114. OnFinishUpdate @4367 SetSkipAvailable(false) → Delay 0.2 @4400 →
@1650 IsLevelUpOnly (true → @1684 NotifyGrowthFinished, no choice UI; false → @1695 ShowChoiseUI
@2771, UseMoney=false @3095, AddToPlayerScreen(0) @3275). Retry @3956 / Title @4116: 0.5 s FadeOut →
WB_Choise.FadeOut @4276/@1710 → Delay 0.6 @4312/@1746.

Candidate `GameOverState` (src/gameplay/main_game_session.cpp:2581-3014) reproduces this order.
Probe v2 F5 checks 8/8 (all pass):

- `gameover_script_called_once_async`: calls=1 async=1 sync=0
- `pending_async_after_enter`: pending=true
- `wb_gameover_absent_before_completion`: count=0
- `growth_absent_before_completion`: xp=0 dialog=0 save=0
- `wb_gameover_shown_after_completion`: count=1
- `wb_gameover_shown_once`: count=1
- `growth_after_completion`: xp=1 dialog=1 save=1
- `gameover_no_extra_script_call`: total=1

Full-round trace rows 572–597 (26 GameOver rows, all in ticks 152–153; `trace_full_round_c73d1677.txt`):
enter GameOver (572) → `script CS_Battle_GameOver async` (573) → `script_completed` (574) →
`wb_gameover_create K@508 ... SetupChallengeGameOver@561 changed=false widget_byte_0x341=0
bPlayFadeIn=false K@603 EX_False AddToPlayerScreen(0) @636` (575) → `skip_button SetSkipAvailable(false)
K@2338` (576) → `gauge_init WB_GameOver_Gauge.Init(GetTotalXP()=0, GetPlayerLevel()=1) ... bPlayFadeIn=false
@603` (577) → `delay K@2660 Delay(self,0.2) -> main flow entry 85` (578) → four `status_up_item`
rows `phase=GetLevelParams@131 AddStatusUpItem@611` old==new (`AlcoholMax 15/15`, `TrickCount 0/0`,
`HandLimit 2/2`, `LP 0/0`, arrow=false, new_visible=false) (579–582) → `growth_transition
xp_granted=0 total_xp=0->0 level=1->1 ticks=1 finished=true` (583) → `add_battle_xp xp=0 total_xp=0
level=1` (584) → `gauge_update Start Update() @846 BindDelegate OnFinishUpdate @882/905 BindDelegate
OnLevelUp @946/969` (585) → `async_save_data K[32] AsyncSaveData` (586) → `skip_button ResetSkip
@1082 SetSkipAvailable(true) @1114 skip_available=true` (587) → `finish_update OnFinishUpdate @4367
SkipButton.SetSkipAvailable(false) @4367` (588) → `delay OnFinishUpdate Delay(self,0.2) @4400 ->
entry 1650 IsLevelUpOnly` (589) → `choice_ui K@1695 ShowChoiseUI @2771 Create WB_Choise_C
Text_Left=SYS_05BTN_END_000 Text_Right=ResolveRetryButtonText("SYS_05BTN_TTL_000")=SYS_05BTN_TTL_000
UseMoney=false K@3095 AddToPlayerScreen(0) @3275` (590) → `choice_dialog left=SYS_05BTN_END_000
right=SYS_05BTN_TTL_000 use_money=false retry_text_resolved=true` (591) → `growth_layout ...` (592) →
tick 153: `gameover_retry On Retry WB_Choise right button fade_out_delay=0.600000
fade_out_choice=0.500000 K@3956 FadeOut K@4276 WB_Choise.FadeOut K@4312 Delay` (593) →
`reset_progress_for_new_game K[40] @1252 lp=3` (594) → `async_save_data K[42] @1324 AsyncSaveData`
(595) → `set_b_start_new_game value=true K[44]-K[45] Not_PreBool(bChallengeChoiceOnly)` (596) →
`transition to=LV_Sandbox_MainGame G10 options=From=NewGame?` (597).

The audit tool (`tools/gameplay/fix12_f5_evidence_audit.py`, copied unmodified from
`agent-58/help-fix12 @ 3cbaa573`) independently re-checks the bytecode lift, agent-23 Kismet
evidence, candidate implementation slots and the six F5 tests: **154/154 PASS, verdict PASS**
(`f5_evidence_audit.json`).

### 3. Pause-seam `started_tick` — correction of my earlier preliminary claim (NOT a reachable defect)

My first `#fix12b` message (09:40Z) called the missing 5-line `started_tick` reset from a21's
`6b4ea2a6` a residual defect. That was **overstated and is retracted**; I posted the correction in
`#fix12b` at 09:55Z.

Static proof: `on_enter` runs at tick T with `started_tick=T`. Completion happens either
synchronously inside `on_enter` (started_tick = T in both old and new code) or via deferred
`MainGameSession::pump` between steps at last-step tick T' ≥ T. The next `update` always runs at
tick T'+1 > T', so `sm.tick_index() <= flow->started_tick` is false for both old (`T`) and new
(`T'`). `handle_game_event` never consults `started_tick`. `pump()` is only invoked between steps,
so no reachable ordering has completion flush inside a tick before that tick's update.

Empirical negative control (evidence `a21_tests_on_c73d1677_without_fix.txt` vs
`a21_tests_with_pause_fix_applied.txt`): applying a21's two tests
(`fix12_f5_gameover_script_failure_runs_shared_completion_once`,
`fix12_f5_gameover_deferred_completion_pause_window`) to **unmodified** c73d1677 →
50/52 tests, 12 failed checks, both tests **OK**; with the 5-line reset applied → 50/52, 12 failed
checks; the two outputs are byte-identical (diff 0 lines, both files sha256 `9d2ab271...`). The
`deferred_completion_pause_window` test is additive regression coverage, not a c73d1677 repro.
a21's own final report also labels the completion-tick anchor defensive/negative-control.

### 4. a21 final helper delta (`origin/agent-21/help-fix12b @ 029976d6`) — verified

a21's delivered delta vs c73d1677 has two source hunks and three tests; it applies cleanly to
c73d1677 (`git apply --check` rc 0):

1. `main_game_session.cpp:2625` — `ctx.run_script("CS_Battle_GameOver", true, on_done,
   ScriptRunArgs{}, on_done, on_done)`, i.e. supply a distinct `on_failed` continuation.
2. `main_game_session.cpp:2898` — `flow->started_tick = sm.tick_index()` at completion (see
   finding 3: behavior-neutral).
3. Tests: `fix12_f5_gameover_missing_script_runs_on_failed_shared_completion`
   (`test_story_script_runner.cpp`), `fix12_f5_gameover_script_failure_runs_shared_completion_once`
   and `fix12_f5_gameover_deferred_completion_pause_window`
   (`test_main_game_session_results.cpp`).

Negative control (`a21_final_tests_only_without_source_fix.txt`): with a21's tests only on
unmodified c73d1677 → 49/53, 16 failed checks. `missing_script_runs_on_failed_shared_completion`
fails at test_story_script_runner.cpp:578/580 and `script_failure_runs_shared_completion_once`
fails at test_main_game_session_results.cpp:2458/2460 — on c73d1677 the 5-arg `run_script` call
passes `on_done` only as `on_aborted` (`on_failed` empty), so a missing/faulted
`CS_Battle_GameOver` takes `StoryScriptRunner`'s fallback and records `script_aborted` instead of
`script_failed` (`SessionContext::run_script` builds a `fail` wrapper only when `on_failed` is
provided). `deferred_completion_pause_window` passes either way.

With a21's source+tests applied (`a21_final_delta_applied_session_tests.txt`): 51/53 tests, 12
failed checks (same stale pins only), all 9 `fix12_f5_gameover_*` tests pass; full_round trace is
unchanged (597/153/`d4693f732f73531a`, identical sha256 to the clean trace). Assessment: the
OnFailed hunk is a genuine **trace-fidelity** fix for the missing/faulted case (distinct OnFailed
@384/@407 path per original Kismet); visible behavior is unchanged because both callbacks invoke
the same one-shot `on_done`. Recommended for a13 to merge (no conflict with c73d1677); the pause
anchor is harmless hardening and can be merged or dropped.

### 5. `growth_is_level_up_only` has no production writer — CORRECTED in round 2: NOT a wiring gap

> **Round-2 correction (supersedes this section's "Suggested fix"):** original-exe
> disassembly in round 2 shows `SetLevelUpOnly 0x144e65f50` writes a per-widget byte
> `[widget+0x328]`; `ShowGrowthScreen` (`dl=0`) and `ShowLevelUp` (`dl=1`) call it on
> widget pointers obtained via helper `0x144d61c90` (`[cmd+0xa8]`/`[cmd+0xa0]`).
> `GA_MainGameState_GameOver @508` creates its own `WB_GameOver_C` (its own `CreateWidget`
> node in F5 Kismet evidence) and never calls `SetLevelUpOnly`;
> `SetupChallengeGameOver @561` writes only `+0x341`, and `CS_Battle_GameOver`'s decoded
> commands contain no `ShowLevelUp`/`ShowGrowthScreen`. Therefore
> `ctx.growth_is_level_up_only = false` in the GameOver state matches the original GA-owned
> widget, and wiring `ShowLevelUp` → `ctx.growth_is_level_up_only = true` (suggested below)
> would be WRONG and would break the pinned r15/p20 flow. The flag is a test-only context
> override for the IsLevelUpOnly branch; owner final report `2d999c83` (lines 191-220)
> records the same conclusion (with the a45/a42 disagreement about helper `0x143dc77f0`
> noted, both readings leaving the decision unchanged). See
> `reports/evidence/fix12b/agent-58/exact_head_2d999c83/pins_and_review_notes.md` §5.

`SessionContext::growth_is_level_up_only` (`main_game_session.h:817`) is read at
`main_game_session.cpp:2982` (`finish_growth`: true → `notify_growth_finished` without
`WB_Choise`; false → `emit_choice_ui`), but an exhaustive grep over `src/` and `tests/` finds
**no assignment in production code** — only tests write it
(`tests/gameplay/test_main_game_session_results.cpp:1072,1100`). `apply_battle_result_script_commands`
(`main_game_session.cpp:2327-2372`) handles `ShowLevelUp` (`plan.runs_show_level_up`, set in
scoring.cpp:1935/1956/1977 for `CS_Battle_Win`, `CS_EVENT_010_00`, `CS_Search_StartFromLose`) at
2355-2359 by recording `script_command ShowLevelUp` and showing `WB_LevelUpOk`, but never sets
`ctx.growth_is_level_up_only = true`. `ShowGrowthScreen` (present in 10 decoded scripts:
`CS_EVENT_100_00`, `CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_END02_00`, `CS_EVENT_END03_00`,
`CS_EVENT_END05_00`-`END10_00`, `CS_EVENT_END07_01` in `analysis/gameplay/event_scripts_decoded.json`)
is not handled at all in `main_game_session.cpp`. a37's exe decode (`0x144e65f50` callers) confirms
`SetLevelUpOnly` is called only by `ShowGrowthScreen` (0) and `ShowLevelUp` (1).

Consequence: the IsLevelUpOnly=true path is correct code but unreachable in production; the
original's `CS_Battle_Win` → `ShowLevelUp` → `SetLevelUpOnly(1)` → GameOver `@1650` true branch
cannot be observed. It does not affect current round traces (`CS_Battle_Win` does not run in
`full_round`, and the existing F5 test sets the flag directly). Suggested fix for a13/a20 (small,
coordinate with a42 who is reviewing the same writer): in the `plan.runs_show_level_up` branch set
`ctx.growth_is_level_up_only = true`, clear it when `ShowGrowthScreen` handling is added, and add
a `ShowLevelUp` → GameOver test.

### 6. Residual gap (same category): `challenge_choice_only` is test-only

`ctx.challenge_choice_only` (`main_game_session.h:799`, read at
`main_game_session.cpp:2691,2770,2714,2781-2793,3007-3010`) is likewise only written by tests
(`test_main_game_session_results.cpp:772,1127`; `test_main_game_session_evidence.cpp:818,820,902`).
It is the port mirror of widget byte `+0x341` set by `SetupChallengeGameOver@561` in challenge
mode; there is no production writer from progress/mode state. The challenge branch logic itself
matches Kismet (collapses `VerticalBox_67`/`SkipButton`, Delay 0.2, ShowChoiseUI only; bypasses
Init/GetParams/AddBattleXP/AsyncSaveData). Recording it as an honest pending wiring item.

### 7. Smaller residuals reviewed (non-blocking, no F5 behavioral impact)

- **Initial status-up rows old==new**: correctly emitted via
  `evaluate_status_up_update(row.value, row.value)` at `main_game_session.cpp:2832-2833` (trace
  rows 579–582 show old==new, arrow=false). `simulate_growth_transition` in `scoring.cpp` still
  seeds `add_or_update(category, 0, row.value)` (old=0); GameOver does not consume
  `growth.status_items`/`growth.events` for the initial rows, so the mismatch does not leak into
  the GameOver trace, but it remains a function-level approximation for other callers.
- **Fade-out fields**: `handle_game_event` calls `presentation->start_camera_fade(delay_seconds)`
  at 2694-2696 (0.6) while recording both `fade_out_delay=0.600000` (Delay @4312/@1746) and
  `fade_out_choice=0.500000` (FadeOut anim). a22's review accepted "use both fields" as the host
  approximation for the two-phase 0.5 s FadeOut → WB_Choise.FadeOut → 0.6 s Delay sequence.
- **Stale legacy docs/data**: `analysis/gameplay/scoring.json` (L1806/1816/1982) and
  `docs/gameplay/scoring.md` (L100-117) still claim `bPlayFadeIn=true` / `UseMoney=true`, while
  the shipping uasset has `@603 EX_False` and `@3095 false`; the candidate's GameOver trace
  correctly records `b_play_fade_in=false bPlayFadeIn_source=K@603_EX_False` and `UseMoney=false`
  (`record_growth_layout` override at 2992-3011; `scoring::result_screen_layout` keeps
  `b_play_fade_in=true` for its own tests). Worth correcting when pins/docs are refreshed.
- **Retry/Title dispatch**: only consumed when `flow->choice_shown` is true (retry/title require
  `WB_Choise`); skip requires `flow->skip_available && !flow->finished`, and before script
  completion all three events pass through. Matches the original widget dependency.
- `growth_pause_after_start` defaults to false; normal flow completes `OnFinishUpdate` in the
  same tick inside `run_completion` (trace rows 587–591), so `full_round`/playthrough do not use
  the pause seam.

## Changes

- `tools/gameplay/fix12_f5_evidence_audit.py` — the round-2 audit tool, copied unmodified from
  `agent-58/help-fix12 @ 3cbaa573` (sha256 `c4023415...`) so reviewers on `fix12b` can rerun the
  154-check F5 audit without the old branch.
- `reports/evidence/fix12b/agent-58/` — new evidence set: regenerated original Kismet JSON,
  audit JSON/stdout, probe v2 JSON, clean session/ctest/trace/playthrough logs, a21 pause-seam
  negative control, a21 final-delta tests-only and full-delta logs, `provenance.json`, `README.md`.
- `reports/helpers/fix12b-agent-58.md` — this report.
- No changes to `src/` or `tests/` on this branch; a21's source/test delta was only applied
  temporarily for verification and reverted (`git status` clean before commit).

## Verification

All commands run on agent-58 in `C:\dgps4-a58\repo` against `agent-58/help-fix12b` (c73d1677),
Release build in `C:\dgps4-a58\work\a58_fix12b_build` (MinGW g++ 15.2.0, CMake 4.5.0, Ninja
1.13.2; configure rc 0, `ninja -j 4` 667 steps rc 0, 122 exes).

```text
# audit (154/154 PASS)
python tools\gameplay\fix12_f5_evidence_audit.py --json reports\evidence\fix12b\agent-58\f5_evidence_audit.json
  wb_gameover_bytecode_lift: passed 66/66
  gameover_kismet_agent23: passed 49/49
  candidate_implementation: passed 33/33
  candidate_tests: passed 6/6
  TOTAL 154/154 passed, 0 failed, skipped=[]  VERDICT PASS

# probe v2 (61/61 PASS, f5_gameover 8/8) via run_probe.ps1 -> probe_c73d1677.json
summary {'checks': 61, 'passed': 61, 'failed': 0}
f5_gameover 8/8 | f7_ending_01 6/6 | f1_f7_bustboth_t27 11/11 | f2_bustbartender_t26 18/18 | f2_bustbartender_t26_fam_already_won 18/18

# clean session tests: 48/50, 12 failed checks (stale pins only); 6/6 fix12_f5_* OK
Summary: 48/50 tests passed, 12 failed checks

# ctest: 195/201, 6 failed tests (137, 185, 186, 190, 199, 200), all stale pins
97% tests passed, 6 tests failed out of 201

# traces / playthrough
full_round: rows=597 ticks=153 hash=d4693f732f73531a
--seed 12345: rows=597 ticks=153 hash=d0bde3b8aeb579cc
playthrough: ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7 (trace.jsonl 106311 B)

# a21 delta experiments (all reverted afterwards; clean tree re-confirmed 48/50, full_round d4693f732f73531a)
a21 intermediate 2 tests on unmodified c73d1677: 50/52 tests, 12 failed checks, both OK
a21 intermediate 2 tests + pause anchor:            50/52 tests, 12 failed checks, outputs byte-identical (diff 0)
a21 final 029976d6 tests only on c73d1677:         49/53 tests, 16 failed checks (2 tests fail on script_failed/script_aborted assertions)
a21 final 029976d6 source+tests on c73d1677:       51/53 tests, 12 failed checks (all 9 fix12_f5_* OK), full_round d4693f732f73531a unchanged
```

Stale pins observed on c73d1677 (not introduced by F5; to be refreshed by a13): expected
576 entries / 32 ticks / hash `3a80607ffc002bcb`, seed12345 hash `4e4b5d9d06901372`, playthrough
748 records / 746 body; actual 597 / 153 / `d4693f732f73531a`, `d0bde3b8aeb579cc`, 769 / 767.
Affected tests: `gameplay.session_controller` (12 checks),
`dg_ps4_runtime_real_flow_tests` (2), `dg_ps4_runtime_engine_tests` (1),
`dg_fix12_agent51_overkill_bridge_tests` (4), `dg_playthrough_tests` (1), `dg_playthrough_cli`
(regex).

Limitations: PS4 console and live-original runtime capture are **BLOCKED** (no console; no
capture harness on this RDP). Original-exe/asset checks were run on agent-32's original cache
(hashes match agent-23 provenance), not on this RDP. Owner branch `origin/agent-13/fix12b` was
not pushed at verification time.

## Handoff / Next steps

- **agent-13 (owner)**: when `origin/agent-13/fix12b` is pushed, ping agent-58 (DM or `#fix12b`)
  with the SHA; I will re-run the audit, probe v2, session/ctest, traces and playthrough on that
  exact head. Merge a21's `029976d6` source hunks + 3 tests (clean apply on c73d1677, verified
  above) or pick the distinct-`on_failed` hunk only (6 lines at `main_game_session.cpp:2625`); the
  pause anchor is optional hardening. Refresh the six stale-pin tests/goldens/docs as planned
  (597/153/`d4693f732f73531a`, seed12345 `d0bde3b8aeb579cc`, playthrough 769/767/106311 B/
  `a419bbc5...`).
- **a13/a20 + a42**: ~~decide the `growth_is_level_up_only` writer (ShowLevelUp → set true;
  ShowGrowthScreen → false when added)~~ — **superseded by round 2: NOT a wiring gap; do NOT
  wire `ShowLevelUp` into `ctx.growth_is_level_up_only`** (per-widget original flag; GameOver
  @508's own widget stays false). `challenge_choice_only` production wiring remains a
  documented pending item (owner final report lists it as a pre-existing residual).
- **Docs**: correct legacy `bPlayFadeIn=true`/`UseMoney=true` statements in
  `analysis/gameplay/scoring.json` and `docs/gameplay/scoring.md` during pin refresh.
- Truthful status: F5 on c73d1677 independently verified PASS (static + probe + trace + original
  evidence regeneration); console/live-original capture BLOCKED; owner-head re-run pending push
  (completed in round 2 below).

---

## Round 2 — exact-head re-verification of `origin/agent-13/fix12b` (final head `2d999c83`)

### Summary

Owner agent-13 pushed `origin/agent-13/fix12b` and asked agent-58 to re-run the F5 audit,
lifecycle probe v2 and ctest on the exact head and post counts. While this round ran the
owner pushed four commits on top of the first pushed head `40c8da8b`:

- `40c8da8b` — initial owner head (F3/F4/F5 lifecycle fixes, a44 scoring old==new, refreshed
  r15/p20 pins, report). **Compile-blocked** (duplicate `DG_TEST`, see Finding 1).
- `1ea063f7` — removes the duplicate test block (caught independently on exact head by
  a39/a44/a54/a58); records the a45 `IsLevelUpOnly` correction in the report.
- `e3bfee98` — refreshes the stale `bar_round` row in `docs/parity_playthrough.md` line 26
  (caught by a44).
- `2d999c83` — adds `tools/gameplay/check_duplicate_dg_tests.py` (a42), final report
  corrections (IsLevelUpOnly NOT a wiring gap with the a45/a42 helper disagreement noted,
  F5 audit static-list limitation, pre-existing ShowLevelUp/ShowGrowthScreen/generated-data
  residuals), final exact-head verification table.

Verified tree: **final owner head `2d999c83975e515d1347e8ab9c3c07e83e239575`**, merged into
`agent-58/help-fix12b` at merge commit `aab05d07` (parents: helper commit `d888daf5`
removing the duplicate block + owner `2d999c83`). `git diff --stat 2d999c83 HEAD -- src
tests tools analysis docs CMakeLists.txt CMakePresets.json` is **empty** — the only
differences vs owner head are agent-58's helper report/evidence files. Binaries were built
from the `40c8da8b` + duplicate-deleted tree (C++ sources/tests/data identical to
`2d999c83`); after the merge `cmake --build` reported `ninja: no work to do.` (rc 0) and
ctest/probe/audit/guard were re-run on the merged tree.

**Verdict: final head `2d999c83` PASSES independent exact-head verification (build, ctest,
targeted tests, F5 audit, probe v2, r15/p20 traces, parity tools, Python parity tests,
original-cache regeneration, original-exe disassembly). The initially pushed `40c8da8b` was
compile-blocked; that blocker is fixed in `1ea063f7` and confirmed clean here.**

| Check (final head `2d999c83`) | Result |
| --- | --- |
| Fresh compile of unmodified `40c8da8b` TU `test_story_script_runner.cpp` | **FAIL rc=1** — `redefinition of 'void fix12_f5_gameover_missing_script_runs_on_failed_shared_completion()'` (lines 559 & 604) and registrar redefinition; raw log 2756 B (`compile_error_duplicate_dg_test_exact_head.txt`) |
| Fresh Release configure (`work\build_a58_exact`, g++ 15.2.0 / CMake 4.5.0 / Ninja 1.13.2) | rc=0 |
| Full build on `40c8da8b` + duplicate removed (= C++ tree of `2d999c83`) | 730-line log, 667 progress lines `[0/2]`..`[666/667]`, **0 error lines** (6 pre-existing warnings), clean `[471/667] test_story_script_runner.cpp.obj`, `[623/667]` linked `dg_gameplay_session_tests.exe`, last `[666/667] dg_runtime_app_tests.exe`; all exes run |
| Post-merge `cmake --build` on `2d999c83` tree | `ninja: no work to do.` rc=0 |
| `ctest -j 4` | **201/201 passed**, rc=0, 26.26 s |
| `dg_gameplay_session_tests.exe` | **53/53** rc=0 — 9 `fix12_f5_gameover_*` RUN+OK (incl. the de-duplicated `missing_script_runs_on_failed_shared_completion`, plus `script_failure_runs_shared_completion_once`, `deferred_completion_pause_window`), 4 `fix12_bust_player_*` RUN+OK |
| `dg_scoring_tests.exe` | **18/18** rc=0 (incl. `growth_transition_initial_level_params_old_equals_new`) |
| `dg_playthrough_tests`, `dg_ps4_runtime_engine_tests`, `dg_ps4_runtime_real_flow_tests`, `dg_fix12_agent51_overkill_bridge_tests` | 2/2, PASS, PASS (`round_hash=d4693f732f73531a`), PASS — all rc=0 |
| `tools/gameplay/fix12_f5_evidence_audit.py` | **154/154 PASS** (66/66 + 49/49 + 33/33 + 6/6); JSON 1982 B sha256 `01952e64310bba52c24dc2cc78ad6bb2147bd2bba51951d5ffc2c874582f7537` = owner's `f5_evidence_audit_fix12b.json` |
| Lifecycle probe v2 (`run_probe.ps1` on fresh build) | **61/61 PASS**, `f5_gameover` 8/8; JSON 31950 B sha256 `69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711` = owner's `lifecycle_probe_v2_fix12b.json` and round-1 JSON |
| `tools/gameplay/check_duplicate_dg_tests.py` (owner 2d999c83) | `files_scanned=140 total_tests=435 distinct_names=435 duplicates=0`, `RESULT PASS` exit 0 |
| `dg_gameplay_session_trace full_round` | 597 rows, 153 ticks, hash `d4693f732f73531a`; LF-normalized 37533 B sha256 `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c` **byte-identical** to committed `analysis/gameplay/r15_full_round_trace.txt` |
| `... full_round --seed 12345` | 597 rows, 153 ticks, hash `d0bde3b8aeb579cc`; LF 37533 B sha256 `31bed1b2a89c1ed233031a3157d4bb1f371b03e001bf6e4945a8f60d306b4bcf` |
| `dg_playthrough.exe` | ok=1 records=769 body_records=767 final_tick=2795 final_screen=load; `trace.jsonl` 106311 B sha256 `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7` = committed |
| `p20_trace_tool.py validate` / `check-golden` / `golden` | PASS / PASS / regen 2624 B sha256 `034fd86cfe0b787e9b0e70973603829a97e8aa2c48cdfe4fd4a8f688d5d41228` = committed golden |
| `p20_agent47_scoring_flow_audit.py` | PASS **79/79** |
| `run_reference_flow.py` | records=817 bytes=146282 sha256 `6c3473508a39fdd9eaa91c5a23838f7bbf27089fee054db6d5c7307edb670125` runs=2 deterministic=true checks **63 passed**; evidence JSON 7960 B sha256 `c9d81fa4cdad0d2b12f5431c5f0f39c646b576d87170d2d63241d6b37ec83768` = committed |
| `p20_agent9_host_integration_check.py` | PASS checks **10/10**, trace_sha256 `a419bbc5...`, records 769 |
| `p20_agent31_acceptance.py run --runs 2` | PASS — runs_completed/determinism/acceptance_all_runs ok, identical traces `a419bbc5...` 106311 B (first invocation failed only because the runner template needs `{repo}`/`{out}` placeholders; corrected invocation PASS) |
| Python parity tests (`DG_P20_21_BUILD_DIR=work\build_a58_exact`) | `test_p20*.py` **150 OK** (skipped=1 live-harness gate `DG_P20_RUN_ACCEPTANCE_LIVE=1`); `test_fix12*.py` **28 OK, 0 skipped** (the two `DG_ORIGINAL_EXE` tests ran against local `C:\dgps4-cache\original`; owner's RDP reported skipped=2); `test_fix12_agent54*.py` **9 OK** |
| Local original-cache regeneration (`C:\dgps4-cache\original`, exe sha256 `9c657b78...`) | state_probe 9 assets sha256 `c264f49a...`, gauge `d696a941...`; agent-23 compact Kismet 114635 B sha256 `b6fbd56c...` byte-identical; a21 F3/F4 builder 41/41 parsed identical; a21 F5 builder 67/67 (one provenance field differs, Finding 4); a54 CFG 27/27 + 20/20 digest `791a876c...`, JSON 100606 B sha256 `13541e09...` identical to committed |
| Original-exe disassembly (pefile + capstone 5.0.7, ImageBase `0x140000000`) | confirmed a44 `MakeLevelParamsFromRow 0x144e03bd0` / builder `0x144e03c10` / `MakeLevelUpParamDiff 0x144e03bf0` (old==new flag 0); confirmed a45 `SetLevelUpOnly 0x144e65f50` per-widget, `ShowGrowthScreen 0x144d86f30` dl=0 @`0x144d870eb`, `ShowLevelUp 0x144d890b0` dl=1 @`0x144d89288` |

### Findings

#### 1. BLOCKER on initially pushed head `40c8da8b` — duplicate `DG_TEST` (fixed in `1ea063f7`)

On `origin/agent-13/fix12b @ 40c8da8b`, `tests/gameplay/test_story_script_runner.cpp`
defined `DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)` twice:
lines 559-602 (from `15b513af`, cherry-pick of a21 `029976d6`) and byte-identical lines
604-647 re-added by `40c8da8b`. `DG_TEST` expands to a static function plus a static
`Registrar` at global scope (`tests/test_harness.h:58-61`; the file's anonymous namespace
closes at line 111), so a fresh compile fails with two redefinition errors (raw g++ 15.2.0
log `compile_error_duplicate_dg_test_exact_head.txt`, 2756 B, rc=1). A repository-wide scan
of `tests/**/*.{cpp,h}` found no other duplicate `DG_TEST` name. The owner's clean build
counts in the original report cannot come from `40c8da8b`; the owner's updated report
(`2d999c83` lines 25-39) now records the replay-edit cause, the a39 catch and attributes
the clean build to the fixed tree. Owner removed the block in `1ea063f7`; I independently
removed the same 45 lines (blank + second block) in helper commit `d888daf5` before merging
(clean, conflict-free). The fresh build above compiles that TU clean and produces 53 unique
session tests. Owner's new `tools/gameplay/check_duplicate_dg_tests.py` passes on the final
tree (435/435 distinct). **FIXED.**

#### 2. Correction to round-1 §5: `growth_is_level_up_only` is NOT a wiring gap — do NOT wire `ShowLevelUp`

Original-exe disassembly in round 2 (`original_exe_review_disasm.txt`):

- `SetLevelUpOnly 0x144e65f50` = `mov byte ptr [rcx+0x328], dl; ret` — a per-widget byte on
  the `BCS_GrowthScreenWidget` (not a global/session flag).
- `BCS_ChobiCommand_ShowGrowthScreen 0x144d86f30`: after helper `0x144d61c90` returns a
  widget (`rdi`, stored `[cmd+0xa8]`), `0x144d870eb: xor edx,edx; mov rcx,rdi; call
  0x144e65f50` → `dl=0`.
- `BCS_ChobiCommand_ShowLevelUp 0x144d890b0`: after its widget (`rsi`, stored `[cmd+0xa0]`),
  `0x144d89288: mov dl,1; mov rcx,rsi; call 0x144e65f50` → `dl=1`.
- `GA_MainGameState_GameOver @508` creates its own `WB_GameOver_C` (Kismet `EX_FinalFunction`
  with `WB_GameOver.WB_GameOver_C`, F5 evidence `ga_gameover_and_wb_gameover` check 10) and
  never calls `SetLevelUpOnly`; `SetupChallengeGameOver @561` writes only widget byte
  `+0x341`; `CS_Battle_GameOver`'s decoded commands contain no `ShowLevelUp`/`ShowGrowthScreen`.
- `0x144d61c90` calls `0x1428848a0`, `0x1425796e0`, `0x143dc77f0`. a45 and a42 disagree on
  `0x143dc77f0` (a45: `CreateWidget` → fresh widget; a42: lookup/registry of an existing
  named widget, class-checked via `0x144cffb60`). I did not independently resolve that
  callee; both readings leave the port decision unchanged.

Therefore `ctx.growth_is_level_up_only` defaulting to `false` in the GameOver state matches
the original GA-created widget; wiring `ShowLevelUp` into the session context flag would be
incorrect and would change the pinned r15/p20 flow. The flag stays a test-only context
override for the IsLevelUpOnly branch. The owner's final report (`2d999c83` lines 191-220)
now records this as NOT a wiring gap, with the a45/a42 discrepancy noted and
"do-not-wire" standing. My round-1 §5 and handoff are corrected above.

#### 3. Docs `bar_round` row stale on `40c8da8b` — fixed in `e3bfee98`; refreshed numbers verified

On `40c8da8b`, `docs/parity_playthrough.md` line 26 still claimed r15 hash
`571eb369dfbe3c52` / 589 entries / 607 records / 17 scripts / 57 pairs, contradicting the
same doc's lower sections and the committed 597/`d4693f732f73531a` trace (also caught by
a44). Owner `e3bfee98` refreshed the row. On final head `2d999c83` the row states 16
distinct EventScripts, 56 `script`/`script_completed` pairs, 614 records (event 540, state
58, audio 13, score 1, ui 2), r15 597 entries / 153 ticks / `d4693f732f73531a`, seed12345
`d0bde3b8aeb579cc`. I re-derived every number from the committed trace: records with tick
2570-2723 = 614 (540/58/13/1/2), `script` 56, `script_completed` 56, 16 distinct scripts,
r15 rows 597/ticks 153/hash `d4693f732f73531a` — all match. The only remaining
`571eb369...` mention is the historical evolution note (`a18 589/571eb369dfbe3c52`), which
is accurate history. **FIXED.**

#### 4. a21 `original_f5_kismet_evidence.json`: one stale provenance hash field (non-blocking)

Fresh regeneration on this RDP from local `C:\dgps4-cache\original` (state_probe CUE4Parse,
.NET 10) reproduced the raw 9-asset probe sha256 `c264f49a...` and gauge probe `d696a941...`
(identical to a21 provenance), and `extract_original_kismet_evidence.py` regenerated the
agent-23 compact evidence byte-identically (114635 B, sha256
`b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae`, 142 pinned statements,
23 function entries). `build_f3_f4_evidence.py`: 41/41 checks, parsed JSON identical to the
committed evidence (canonical digest `f7fa071b...`; on-disk difference only CRLF 25380 B vs
LF 24934 B). `build_f5_evidence.py`: 67/67 checks; every field equals the committed
`reports/evidence/fix12b/agent-21/original_f5_kismet_evidence.json` **except**
`a23_compact_evidence_reproduction.compact_evidence_sha256`, where committed a21 says
`d9a1151981725f5197cda3d3aedb7393ea752540bf42e96a447b994fcca1ca78` while the fresh builder
writes `b6fbd56c...` = SHA-256 of the committed/regen agent-23 compact evidence. No check
fails and no behavioral content differs; it is a stale provenance value in a helper
artifact. Suggested cleanup: point the field at `b6fbd56c...` on the next regeneration.

#### 5. Code review of the owner delta `c73d1677..2d999c83`

Reviewed `src/gameplay/main_game_session.cpp` (distinct `on_failed` callback passed to
`run_script(..., on_done, ScriptRunArgs{}, on_done, on_done)`; `flow->started_tick =
sm.tick_index()` in `run_completion`), `src/gameplay/scoring.cpp`
(`add_or_update(category, row.value, row.value)` for the initial status-up rows, matching
the original `MakeLevelParamsFromRow` old==new behavior confirmed above), the new tests
(a21 `FailingScriptRunner` + `fix12_f5_gameover_script_failure_runs_shared_completion_once`
+ `fix12_f5_gameover_deferred_completion_pause_window` in
`test_main_game_session_results.cpp`; the de-duplicated
`fix12_f5_gameover_missing_script_runs_on_failed_shared_completion` in
`test_story_script_runner.cpp`; a44 `growth_transition_initial_level_params_old_equals_new`
in `test_scoring.cpp`), the refreshed pins/goldens/evidence and the owner report. The
report is now truthful about the duplicate-test incident, the IsLevelUpOnly correction and
the residual limitations (F5 audit static-list limitation; pre-existing
ShowLevelUp/ShowGrowthScreen/generated-data residuals). No new behavioral defect found on
the final head.

### Changes

- Helper commit `d888daf5`: deleted the duplicate 45-line `DG_TEST` block (lines 603-647) in
  `tests/gameplay/test_story_script_runner.cpp` on `agent-58/help-fix12b`; merge commit
  `aab05d07` merged owner `2d999c83` (owner's `1ea063f7` deleted the same block; the merge
  is a no-op for `src/tests/tools/analysis/docs`).
- New evidence directory `reports/evidence/fix12b/agent-58/exact_head_2d999c83/` (18 files):
  build/configure logs summary, raw `40c8da8b` compile error, ctest, targeted tests, probe
  v2 JSON/stdout, F5 audit JSON, duplicate guard JSON, fresh original-evidence regeneration
  summary, original-exe disassembly excerpt, review notes, r15 traces (LF), playthrough
  log, p20 checks summary, Python parity test summary.
- Updated `reports/evidence/fix12b/agent-58/provenance.json` (adds `round_2_exact_head` with
  per-file sizes/sha256) and `README.md` (round-2 index and commands).
- Updated this report: title/pointer, §5 correction banner, handoff pointer, round-2 section.
- No changes to `src/`, `tests/`, `tools/`, `analysis/` or `docs/` relative to owner
  `2d999c83`.

### Verification

All commands run on agent-58 (`C:\dgps4-a58\repo`); evidence files are in
`reports/evidence/fix12b/agent-58/exact_head_2d999c83/`. Key outputs:

```text
# unmodified 40c8da8b TU compile (rc=1, 2756 B)
C:/dgps4-a58/repo/tests/test_harness.h:60:34: error: redefinition of 'dg::test::Registrar dg_test_registrar_fix12_f5_gameover_missing_script_runs_on_failed_shared_completion'
C:\dgps4-a58\repo\tests\gameplay\test_story_script_runner.cpp:604:9: error: redefinition of 'void fix12_f5_gameover_missing_script_runs_on_failed_shared_completion()'

# fresh Release configure/build (40c8da8b + duplicate removed = C++ tree of 2d999c83)
cmake -S repo -B work\build_a58_exact -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe   # rc=0
cmake --build work\build_a58_exact -j 4   # log 730 lines, 667 progress lines [0/2]..[666/667], 0 error lines, 6 warnings
   [471/667] Building CXX object tests/gameplay/CMakeFiles/dg_gameplay_session_tests.dir/test_story_script_runner.cpp.obj
   [623/667] Linking CXX executable bin\dg_gameplay_session_tests.exe
   [666/667] Linking CXX executable bin\dg_runtime_app_tests.exe
cmake --build work\build_a58_exact -j 4   # after merging 2d999c83: "ninja: no work to do." rc=0

# ctest on merged final tree (rc=0, 26.26 s)
100% tests passed out of 201

# targeted tests
dg_gameplay_session_tests.exe: Summary: 53/53 tests passed, 0 failed checks (rc=0)
  9 fix12_f5_gameover_* RUN+OK, 4 fix12_bust_player_* RUN+OK
dg_scoring_tests.exe: Summary: 18/18 tests passed, 0 failed checks (rc=0)
dg_playthrough_tests.exe: [==========] 2 test(s) run, 0 failed (rc=0)
dg_ps4_runtime_engine_tests: PASS (rc=0)
dg_ps4_runtime_real_flow_tests: all checks passed ... round_hash=d4693f732f73531a (rc=0)
dg_fix12_agent51_overkill_bridge_tests: PASS (rc=0)

# probe v2
fix12_lifecycle_probe checks=61 passed=61 failed=0
probe json sha256=69ce2103b860bd95dd74a01697e77ee0444be238277c1e6f06d879da8572d711 (31950 B)

# F5 audit
wb_gameover_bytecode_lift: passed 66/66
gameover_kismet_agent23: passed 49/49
candidate_implementation: passed 33/33
candidate_tests: passed 6/6
TOTAL 154/154 passed, 0 failed, skipped=[]  VERDICT PASS
json sha256=01952e64310bba52c24dc2cc78ad6bb2147bd2bba51951d5ffc2c874582f7537 (1982 B)

# duplicate guard
files_scanned=140 total_tests=435 distinct_names=435 duplicates=0
RESULT PASS (rc=0)

# r15 traces
full_round: ticks=153 hash=d4693f732f73531a; 597 rows; LF sha256=162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c = committed
--seed 12345: ticks=153 hash=d0bde3b8aeb579cc; 597 rows; LF sha256=31bed1b2a89c1ed233031a3157d4bb1f371b03e001bf6e4945a8f60d306b4bcf

# playthrough + p20 checks
ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7 (106311 B)
p20_trace_tool.py validate: PASS; check-golden: PASS; golden regen sha256=034fd86c... = committed
p20_agent47_scoring_flow_audit.py: 79/79 PASS
run_reference_flow.py: records=817 bytes=146282 sha256=6c3473508a39fdd9eaa91c5a23838f7bbf27089fee054db6d5c7307edb670125 runs=2 deterministic=true checks=63 passed
p20_agent9_host_integration_check.py: PASS checks=10 failed=[] skipped=[] gaps=[] trace_sha256=a419bbc5... records=769
p20_agent31_acceptance.py run --runs 2: PASS; traces identical=True sha256=['a419bbc5...', 'a419bbc5...'] bytes=[106311, 106311]

# python parity tests
test_p20*.py: Ran 150 tests ... OK (skipped=1)
test_fix12*.py: Ran 28 tests ... OK (0 skipped locally)
test_fix12_agent54*.py: Ran 9 tests ... OK

# original-evidence regeneration
state_probe 9 assets sha256=c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed
gauge probe sha256=d696a9418054827ff7844ea1a79e3f49df556eaca726d8600661dcc5bb719550
agent-23 compact Kismet: 114635 B sha256=b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae (byte-identical)
build_f3_f4_evidence.py: 41/41; parsed identical to committed (canonical f7fa071b...)
build_f5_evidence.py: 67/67; only field diff a23_compact_evidence_reproduction.compact_evidence_sha256 d9a11519... vs b6fbd56c...
fix12_agent54_bust_player_cfg.py: witnesses=27/27 invariants=20/20 dead=[851, 862, 3661, 3672] digest=791a876c...
```

Limitations: PS4 console execution and live-original runtime capture remain **BLOCKED** (no
console and no capture harness on this RDP). Original-exe disassembly was run locally on
this RDP against `C:\dgps4-cache\original` (exe sha256 `9c657b78...`); the full original
probe regeneration also ran locally from the same cache.

### Handoff / Next steps

- **a20 (integrator)**: integrate `origin/agent-13/fix12b @ 2d999c83` (or cherry-pick
  `15b513af..2d999c83`; do **not** use `40c8da8b`). Expected post-merge results on this
  tree: build clean, ctest 201/201, session 53/53, scoring 18/18, probe v2 61/61 (JSON
  sha256 `69ce2103...`), F5 audit 154/154 (JSON sha256 `01952e64...`), r15 trace sha256
  `162868c6...`, p20 trace `a419bbc5...` / golden `034fd86c...`, reference flow
  `6c347350...`, Python tests 150/28/9 OK.
- **a13 (owner)**: duplicate-test removal (`1ea063f7`), docs bar_round row (`e3bfee98`) and
  guard tool (`2d999c83`) all verified on exact head; no blocking action left from this
  review. Non-blocking suggestions: update a21's stale
  `a23_compact_evidence_reproduction.compact_evidence_sha256` (`d9a11519...` →
  `b6fbd56c...`) next time that evidence is regenerated; the
  `ShowLevelUp`/`ShowGrowthScreen` handling and `challenge_choice_only` production wiring
  remain honestly documented as pre-existing residuals, and `0x143dc77f0` helper semantics
  (a45 vs a42) can be resolved separately without changing the do-not-wire decision.
- **Truthful status**: final head `2d999c83` independently verified PASS for build/tests/
  audit/probe/traces/parity tools/original evidence/original-exe review; PS4 console and
  live-original capture remain BLOCKED.
