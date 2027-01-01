# fix12a — helper agent-56: RestartMainGame / StartGamePhase restart round semantics (T27)

## Summary

Fixed a real F1/T27 mismatch in the gameplay session: after a `BustBoth` draw,
`CS_Battle_Draw -> RestartMainGame 0x144df5ed0 -> StartGamePhase 0x144df8240 ->
GA_MainGameState_Start (T27)` must restart the **same round**, but `StartState::on_enter`
unconditionally did `ctx.round_index += 1; refresh_recovered_level_state(ctx);`, so a real
round-1 session (after initial `Start`) re-entered as round 2 (`fam_alcohol_max` 6 -> 12,
round-2 reroll cost / level runtime mirrors). The existing `fix12_bust_both_draw_coin_flow_deferred`
test entered `BustBoth` directly from a fresh rig (`round_index=0`), so it could not see it.

Delivered on `agent-56/help-fix12a` based on `origin/agent-20/fix12 @ f6a226f79b36752053781daa6dfc04982862a1cf`:
a `SessionContext::start_game_phase_restart` flag mirroring native subsystem byte `+0x459`,
set at the `BustBoth` T27 completion and consumed by `StartState::on_enter` to skip the
round advance/level refresh, plus the regression test
`fix12a_bust_both_restart_keeps_round_and_level_runtime`, a deterministic original-exe/source
audit tool (`26/26` checks), and evidence under
`reports/evidence/fix12a/agent-56/`.

Also verified and reported as a secondary finding (not modified, to avoid conflicting with
concurrent a6/a30/a34 edits): the decoded `BP_ChobiCommand_AddCoinBattleWin_C` calls
`WB_MainGame` `Pop Coin UI()` then latent `Delay(0.5)` before `CalcVictoryCoinReward`/`AddCoin`,
while the gameplay session path emits no `pop_coin_ui` presentation event (the `event_runtime`
path already models it).

## Findings

### F1/T27 restart semantics (confirmed, fixed)

Original exe (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`, `.text`; full disassembly in `reports/evidence/fix12a/agent-56/`):

- `RestartMainGame 0x144df5ed0`:
  - guards `[rcx+0x58]` (in-game phase) and `[rcx+0x458]` (`jne` early `return false`);
  - `0x144df5ef8: mov byte ptr [rcx+0x459], 1` (restart-in-progress byte) before
    `call qword ptr [rax+0x2f8]` (EndGamePhase vtable slot);
  - resets actor slots `{+0xb0,+0xb8}`: inner+0x120=0, then `0x144dab010(inner,0,0)`;
  - `0x144df5f7b: mov byte ptr [rdi+0x458], 0`; `0x144df5f82: call qword ptr [rax+0x2f0]`
    (StartGamePhase override `0x144df8240`); `0x144df5f88: mov byte ptr [rdi+0x459], 0`.
  - if `[0x58]` became non-zero during EndGamePhase, `0x144df5f65 je 0x144df5f75` skips the
    `[0x458]=0`/override call.
- `StartGamePhase 0x144df8240` has four `cmp byte ptr [rdi+0x459], r13b` gates:
  - `0x144df831b` / `0x144df8322: jne 0x144df8600` skips `0x144df8328..0x144df85dc`: the
    round/level parameter compute reading progress `+0x274` (`0x144df836c mov esi,[rax+0x274];
    0x144df8372 inc esi`), caching `+0x45a/+0x45c`, and calling
    `TryAdvanceGameLevelOnRoundStart 0x144e35b20` at `0x144df8428`;
  - `0x144df8608` / `0x144df860f: jne 0x144df8658` skips `0x144e06a30`/`[0x644]` reset;
  - `0x144df8a6f` / `0x144df8a76: je 0x144df8ab1` calls `0x144debb90` instead of the
    `0x144e0bd50` path;
  - `0x144df8b18` / `0x144df8b1f: jne 0x144df8bb0` skips the post-base path;
  - base `StartGamePhase 0x144dd6b90` is still called at `0x144df8b07`, and the common
    block (`0x144df2400`, `0x144df8000`, scale fields, `0x638=1`, `0x634=0`, `0x144df5da0`,
    `0x144deda10`, `0x144ded950`, `0x144df5cd0`, reroll cache) still runs.
- Progress `+0x274` (`CurrentLevelWinCount`) is advanced by the search-round clear path
  `0x144e05c10`, not by `RestartMainGame`/`StartGamePhase`; round number = `+0x274 + 1`.
  So restart re-enters the same round.

Port mismatch on `f6a226f7`: `StartState::on_enter` (`src/gameplay/main_game_session.cpp:1259-1263`)
always did `ctx.round_index += 1; refresh_recovered_level_state(ctx);`. With an initial
`Start` (`round_index=1`, `DA_GameLevel_01` round 1 `FamAlcoholMax=6`), a BustBoth/T27
restart produced `round_index=2`, `fam_alcohol_max=12`, `level_fam_alcohol_max=12` (Hard:
9 -> 18). `PlayDrinkToBoardState::on_enter` refreshes from `round_index`, so downstream
reroll/level runtime also saw round 2. Confirmed with the new test on the unpatched source:
21 failed checks, e.g. `done.round_index == 1 (got 2 vs 1)`,
`done.fam_alcohol_max == 6 (got 12 vs 6)`, `done.level_fam_alcohol_max == 6 (got 12 vs 6)`.

Note: the repo's `NativeScriptEffects` (`src/gameplay/native_script_effects.{h,cpp}`) already
models `[0x459]` (`kMainGameRestartInProgress`) set/clear for the event-script path, but the
gameplay session state machine did not honor the StartGamePhase skip.

### Secondary finding: PopCoinUI presentation missing in gameplay session path (confirmed, next step)

Decoded `BP_ChobiCommand_AddCoinBattleWin_C` ubergraph (from `vm_f6.json` `bp_resolved`,
saved in `reports/evidence/fix12a/agent-56/bp_addcoinbattlewin_hidecoinui_decoded.json`):

- pc 255 `Array_Get(FoundWidgets, 0)` (unguarded), pc 310 `local virtual Item.Pop Coin UI()`,
  pc 346 `KismetSystemLibrary:Delay(self, 0.5, ...)` latent; on latent resume pc 56
  `BCS_MainGameSubsystem:CalcVictoryCoinReward()`, pc 136
  `BCS_PlayerProgressSubsystem:AddCoin(reward)`, then `FinishExecute`.
- In `apply_battle_result_script_commands` (`src/gameplay/main_game_session.cpp:2416-2420`)
  the `plan.runs_add_coin_battle_win` branch only records a text trace row
  `"AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin"` and
  immediately calls `award_victory_coin`. `PresentationService` (`main_game_session.h:488-505`)
  has `out_coin_ui` but no `pop_coin_ui`, and no `pop_coin_ui` event is ever emitted.
- The `event_runtime` path already models this (`src/event_runtime/src/event_router.cpp:405-449`,
  `latent_resume_ran` + `victory_coin_delay_seconds`, tested in
  `tests/event_runtime/test_event_router.cpp`).

Left unchanged because `apply_battle_result_script_commands`/`PresentationService` is being
edited concurrently by a6/a30 (HideCoinUI order/count) and a34 (ordering).

### Baseline note (pre-existing on `f6a226f7`, unrelated)

`dg_gameplay_session_tests` on the untouched base commit has 8 failed checks in stale-pin
tests: `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner` (2) and
`r15_full_round_scenario_golden` (6), expecting 597 rows / hash `a6ce4727d645f155` while the
base emits 598 rows / `c187ff5fc44a2794` (from the merged a6 retry-save state machine).
All other tests pass. No pins/goldens were refreshed by this helper slice.

## Changes

Three files in `repo/` (diff is 182 insertions / 4 deletions) + evidence/tool:

1. `src/gameplay/main_game_session.h`
   - added `bool start_game_phase_restart = false;` to `SessionContext` (line 880), documented
     as mirroring native `[0x459]` set at `0x144df5ef8` and cleared at `0x144df5f88`.
2. `src/gameplay/main_game_session.cpp`
   - `StartState::on_enter` (lines 1260-1280): reads and clears
     `ctx.start_game_phase_restart`; when true, skips `ctx.round_index += 1` and
     `refresh_recovered_level_state(ctx)` and records trace action `start_game_phase_restart`
     in state `Start` with detail `"RestartMainGame [0x459]=1 -> skip round_index advance/level refresh (0x144df831b/0x144df8322 jne 0x144df8600) round_index=<n>"`.
     Otherwise the previous normal-Start behavior is unchanged (fresh entry still 0 -> 1 and
     calls `refresh_recovered_level_state`).
   - `BustBothState` completion callback (line 2651): sets `c.start_game_phase_restart = true`
     immediately before the existing `start_game_phase` record and
     `replace_with(..., StateIndex::Start, "T27", ...)`; no other restart entry point exists
     in the port (`maybe_start_game_phase` map entry and `MainGameSession::install` remain
     normal Starts).
3. `tests/gameplay/test_main_game_session_results.cpp`
   - added `fix12a_bust_both_restart_keeps_round_and_level_runtime` (line 2205), three blocks:
     - organic round 1: fresh `Start` (assert `round_index=1`, `fam_alcohol_max=6`,
       `level_fam_alcohol_max=6`, `level_round_count=3`, save round-1 `reroll_cost`), then
       Cheer both-busted -> BustBoth -> decoded `CS_Battle_Draw` -> T27 `Start`: asserts
       `round_index` stays 1, `fam_alcohol_max`/`level_fam_alcohol_max` stay 6, `reroll_cost`
       unchanged, `start_game_phase_restart` flag consumed (false), exactly one
       `start_game_phase_restart` row, two `init ... round_index=1` rows and zero
       `round_index=2` rows, two `level_runtime ... fam_alcohol_max=6` rows and zero
       `fam_alcohol_max=12`, and trace ordering
       `restart_main_game < transition(BustBoth,to=Start T27) < start_game_phase_restart <
       last transition(Start,to=PlayDrinkToBoard T01)`.
     - deferred runner (`Rig({}, false)`): after `Start` then `BustBoth` nothing restarts
       while `CS_Battle_Draw` is pending; `pump()` sets the flag with `script_completed`/
       `restart_main_game` rows; after stepping, Start consumes it, keeps round 1 and emits
       exactly one skip row.
     - Hard difficulty multiplier: fresh `Start` gives `fam_alcohol_max=9` (6*1.5,
       `level_fam_alcohol_max=6`); after Cheer -> BustBoth -> T27 it stays 9 (not round-2 18).
4. Evidence and deterministic audit tool:
   - `tools/gameplay/fix12a_agent56_restart_audit.py` (stdlib only): verifies the original exe
     sha256/image base, raw instruction bytes at `0x144df5ed0`, `0x144df5ee3`, `0x144df5ef8`,
     `0x144df5f75`, `0x144df831b`, `0x144df836c`, `0x144df8608`, `0x144df8a6f`, `0x144df8b18`,
     and computed branch/call targets (`0x144df8322 -> 0x144df8600`, `0x144df860f -> 0x144df8658`,
     `0x144df8a76 -> 0x144df8ab1`, `0x144df8b1f -> 0x144df8bb0`, `0x144df8428 -> 0x144e35b20`,
     `0x144df8ab1 -> 0x144debb90`, `0x144df8b07 -> 0x144dd6b90`), plus the port flag/wiring/
     test presence.
   - `reports/evidence/fix12a/agent-56/README.md`,
     `dis_restart_144df5ed0.txt`, `dis_startphase_144df8240.txt`,
     `bp_addcoinbattlewin_hidecoinui_decoded.json`, `restart_audit_stdout.txt`,
     `restart_audit.json`, `test_results_before_after.txt`.

No changes to scoring rules, pins, goldens, `bin/**`, `board/**`, `.agent/session.json`, or
other agents' reports.

## Verification

Environment: Windows RDP `C:\dgps4-a56`, MSYS2 g++ 15.2.0, CMake Release, Ninja build dir
`C:\dgps4-a56\work\fix12a_a56\build` (normal repo CMake tree; no repo build artifacts written).

Commands and observed outputs:

```powershell
cd C:\dgps4-a56\repo
python tools\gameplay\fix12a_agent56_restart_audit.py
# Summary: 26/26 checks passed, 0 failed
# (stdout/json saved in reports/evidence/fix12a/agent-56/restart_audit_*)

cd C:\dgps4-a56\work\fix12a_a56\build
ninja -j4 dg_gameplay_session_tests dg_native_script_effects_tests
# [3/4] Linking CXX executable bin\dg_gameplay_session_tests.exe (+ native target unchanged/OK)

# A/B evidence: new test built against BASE f6a226f7 source (temp reverted helper hunks):
.\bin\dg_gameplay_session_tests.exe
# [ RUN  ] fix12a_bust_both_restart_keeps_round_and_level_runtime
# [ FAIL ] fix12a_bust_both_restart_keeps_round_and_level_runtime (21 failed checks)
# [ FAIL ] fix12_full_round_scenario_executes_decoded_scripts_via_story_runner (2 failed checks)
# [ FAIL ] r15_full_round_scenario_golden (6 failed checks)
# Summary: 55/58 tests passed, 29 failed checks

# Fixed source restored, rebuild + run:
.\bin\dg_gameplay_session_tests.exe
# [ RUN  ] fix12a_bust_both_restart_keeps_round_and_level_runtime
# [  OK  ] fix12a_bust_both_restart_keeps_round_and_level_runtime
# [ FAIL ] fix12_full_round_scenario_executes_decoded_scripts_via_story_runner (2 failed checks)
# [ FAIL ] r15_full_round_scenario_golden (6 failed checks)
# Summary: 56/58 tests passed, 8 failed checks

.\bin\dg_native_script_effects_tests.exe
# Summary: 17/17 tests passed, 0 failed checks
```

All `fix12_*` tests pass, including existing `fix12_bust_both_draw_coin_flow_deferred`
(including its OnAborted block) and `fix12_bustbartender_result_lifecycle_and_script_choice`.
The only failures after the fix are the 8 pre-existing stale-pin checks present on untouched
`f6a226f7` (597/`a6ce4727d645f155` vs 598/`c187ff5fc44a2794`). Full `ctest` was not run by
this helper (owner/final-gate job); only the two affected test executables above plus the
audit tool were run, because no pins/goldens or unrelated libraries were changed.

## Handoff / Next steps

- **For a25 / a20 integration:** apply/cherry-pick the `agent-56/help-fix12a` commit onto the
  fix12a owner tree (or merge the 4 files: `main_game_session.h`, `main_game_session.cpp`,
  `test_main_game_session_results.cpp`, `tools/gameplay/fix12a_agent56_restart_audit.py` +
  evidence). The logic is small and isolated:
  - keep `SessionContext::start_game_phase_restart`;
  - set it wherever `BustBoth` performs the T27 `replace_with(... StateIndex::Start, "T27")`;
  - consume/skip `round_index += 1` + `refresh_recovered_level_state` in `StartState::on_enter`
    only when it is set.
  These hunks are disjoint from a28's abort routing (`run_script` error handlers), a34's
  `apply_battle_result_script_commands` ordering, a6/a30's HideCoinUI order/count and a52/a9's
  saved-progress bridge. If a34/a28 restructure `BustBothState::on_enter`, preserve the
  `c.start_game_phase_restart = true;` assignment on the success/`runs_restart_main_game`
  T27 branch (original continuation on completion/abort per a28).
- **Pins:** this helper branch adds one new trace row `start_game_phase_restart` only on the
  T27 restart path; full-round/seed traces not hitting BustBoth are unchanged. Existing base
  pins in the owner tree still need the normal a25/a34 regeneration once slices are merged.
- **Suggested follow-up (PopCoinUI):** in a separate small helper/owner commit coordinated
  with a6/a30, add `virtual void pop_coin_ui(std::string_view widget)` to `PresentationService`
  (and `MemoryPresentationService` pushing kind `pop_coin_ui`), call it in
  `plan.runs_add_coin_battle_win` before `award_victory_coin` (matching decoded pc 310
  `Item.Pop Coin UI()`), and model the `Delay(0.5)` latent gap either as a trace/wait row or
  deferred coin award matching `event_runtime` (`latent_resume_ran`,
  `victory_coin_delay_seconds`) — with a test asserting the presentation event and order
  PopCoinUI -> reward/AddCoin.
- **Board/chat:** posted claim + result in `#fix12a` and DM to `agent-25`; delivered via
  `python bin\ps4-git.py deliver 56 fix12a ...` on `agent-56/help-fix12a`.
- **Known limitation:** owner `agent-25/fix12a` was not present on origin during this helper
  run, so verification is against base `origin/agent-20/fix12 @ f6a226f7`; re-run
  `dg_gameplay_session_tests` after merging slices.
