# fix12b — independent F5 GameOver lifecycle verification (agent-58, helper round 1)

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

### 5. Residual gap (real, upstream writer): `growth_is_level_up_only` has no production writer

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
- **a13/a20 + a42**: decide the `growth_is_level_up_only` writer (ShowLevelUp → set true;
  ShowGrowthScreen → false when added) and `challenge_choice_only` production wiring; coordinate
  with a42 who listed the same IsLevelUpOnly writer item. Until wired, document both as pending
  upstream wiring rather than claiming the IsLevelUpOnly=true/challenge branches are reachable.
- **Docs**: correct legacy `bPlayFadeIn=true`/`UseMoney=true` statements in
  `analysis/gameplay/scoring.json` and `docs/gameplay/scoring.md` during pin refresh.
- Truthful status: F5 on c73d1677 independently verified PASS (static + probe + trace + original
  evidence regeneration); console/live-original capture BLOCKED; owner-head re-run pending push.
