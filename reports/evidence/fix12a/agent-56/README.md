# fix12a helper agent-56 — T27 RestartMainGame / StartGamePhase restart semantics evidence

Base: `origin/agent-20/fix12 @ f6a226f79b36752053781daa6dfc04982862a1cf`
(owner `agent-25/fix12a` was not on origin when this helper branch was cut).
Helper branch: `agent-56/help-fix12a`.

Original executable:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`, `.text`.

## Files

| File | Contents |
| --- | --- |
| `dis_restart_144df5ed0.txt` | Capstone disassembly of `BCS_MainGameSubsystem::RestartMainGame` `0x144df5ed0..0x144df5f9c`. |
| `dis_startphase_144df8240.txt` | Capstone disassembly of MainGame `StartGamePhase` override `0x144df8240..` (44 KB). |
| `bp_addcoinbattlewin_hidecoinui_decoded.json` | Decoded Kismet `bp_resolved` steps for `BP_ChobiCommand_AddCoinBattleWin_C` and `BP_ChobiCommand_HideCoinUI_C` (from the original event-script decode). |
| `restart_audit_stdout.txt` / `restart_audit.json` | Output of `python tools/gameplay/fix12a_agent56_restart_audit.py` (26/26 checks). |
| `test_results_before_after.txt` | `dg_gameplay_session_tests` before/after + `dg_native_script_effects_tests` + build lines. |

## Original behavior proven

1. `RestartMainGame 0x144df5ed0`:
   - guards `[rcx+0x58]` (in-game phase) and `[rcx+0x458]` (`cmp byte [rcx+0x458],0; jne return false`);
   - `0x144df5ef8: mov byte ptr [rcx+0x459], 1` — sets the restart-in-progress byte BEFORE
     calling `call qword ptr [rax+0x2f8]` (EndGamePhase vtable slot);
   - resets actor slots `{+0xb0,+0xb8}`: inner+0x120=0 then `0x144dab010(inner,0,0)`;
   - `0x144df5f7b: mov byte ptr [rdi+0x458], 0`, `0x144df5f82: call qword ptr [rax+0x2f0]`
     (StartGamePhase override `0x144df8240`), `0x144df5f88: mov byte ptr [rdi+0x459], 0`.
   - Jump targets at `0x144df5f65` (`je 0x144df5f75`) skip the `[0x458]=0`/StartGamePhase
     override call when `[0x58]` became non-zero during EndGamePhase/teardown.

2. `StartGamePhase 0x144df8240` checks `[rdi+0x459]`:
   - `0x144df831b: cmp byte ptr [rdi+0x459], r13b` (r13b = 0),
     `0x144df8322: jne 0x144df8600` — skips `0x144df8328..0x144df85dc`:
     round/level parameter compute, `0x144df836c mov esi,[rax+0x274]; inc esi` (round =
     `CurrentLevelWinCount+1`), caches `+0x45a/+0x45c`, `0x144df8428 call 0x144e35b20`
     (`TryAdvanceGameLevelOnRoundStart`).
   - `0x144df8608` same check, `0x144df860f: jne 0x144df8658` — skips
     `0x144e06a30`/`[0x644]` reset.
   - `0x144df8a6f` same check, `0x144df8a76: je 0x144df8ab1` — calls `0x144debb90`
     instead of the `0x144e0bd50` path.
   - `0x144df8b18` same check, `0x144df8b1f: jne 0x144df8bb0` — skips the post-base path.
   - `0x144df8b07 call 0x144dd6b90` (base `StartGamePhase`) runs in both cases.

3. Progress `+0x274` (`CurrentLevelWinCount`) is advanced by the search-round clear path
   `0x144e05c10`, not by `RestartMainGame`/`StartGamePhase`; so a BustBoth draw through
   `CS_Battle_Draw -> RestartMainGame -> StartGamePhase -> Start (T27)` restarts the SAME
   round number (round = `+0x274 + 1`), not round+1.

## Port gap before fix

`StartState::on_enter` (base `f6a226f7`, `src/gameplay/main_game_session.cpp:1259-1263`)
unconditionally did `ctx.round_index += 1; refresh_recovered_level_state(ctx);`.
The old `fix12_bust_both_draw_coin_flow_deferred` test entered `BustBoth` directly from a
fresh rig (`round_index=0`), so it could not observe the bug; a real session that entered
`Start` first (`round_index=1`, `fam_alcohol_max=6`) and then hit BustBoth/T27 re-entered
`Start` as `round_index=2`, `fam_alcohol_max=12`, `level_fam_alcohol_max=12`.

## Port fix

- `SessionContext::start_game_phase_restart` (`main_game_session.h:880`) mirrors native
  `[0x459]`.
- `BustBothState` completion sets it before `replace_with(..., StateIndex::Start, "T27")`
  (`main_game_session.cpp:2651`).
- `StartState::on_enter` consumes it; when set, skips `round_index += 1` /
  `refresh_recovered_level_state` and records a `start_game_phase_restart` trace row
  (`main_game_session.cpp:1268-1280`). Normal Start entry still advances 0 -> 1.
- Regression test `fix12a_bust_both_restart_keeps_round_and_level_runtime`
  (`tests/gameplay/test_main_game_session_results.cpp:2205`): initial Start -> organic
  Cheer T22 -> BustBoth -> T27 Start checks round stays 1 with unchanged runtime
  params/reroll cost, trace ordering, flag consumed, coin awarded once; deferred runner
  control; Hard difficulty multiplier (6 -> 9 stays 9).

## Secondary finding (not fixed here — coordinated with a25/a6/a30)

`BP_ChobiCommand_AddCoinBattleWin_C` decoded bytecode
(`bp_addcoinbattlewin_hidecoinui_decoded.json`) calls `WB_MainGame` widget function
`Pop Coin UI()` (pc 310) then `Delay(0.5)` (latent; pc 346), and only on latent resume
`CalcVictoryCoinReward()` (pc 56) + `AddCoin(reward)` (pc 136).
In the gameplay session path (`apply_battle_result_script_commands`), the
`plan.runs_add_coin_battle_win` branch only records the text row
`"AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin"` and
immediately calls `award_victory_coin`; `PresentationService` has no `pop_coin_ui` method
(only `out_coin_ui`) and no presentation event is emitted for PopCoinUI. The
`event_runtime` path (`src/event_runtime/src/event_router.cpp:405-449`) already models
PopCoinUI + latent Delay(0.5) (`latent_resume_ran`, `victory_coin_delay_seconds`).
Not changed here because `apply_battle_result_script_commands` / `PresentationService` is
under concurrent helper edits (a6/a30 HideCoinUI order/count, a34 ordering).

## Reproduction

```powershell
cd C:\dgps4-a56\repo
python tools\gameplay\fix12a_agent56_restart_audit.py
# 26/26 checks passed

cd C:\dgps4-a56\work\fix12a_a56\build
ninja -j4 dg_gameplay_session_tests dg_native_script_effects_tests
.\bin\dg_gameplay_session_tests.exe
.\bin\dg_native_script_effects_tests.exe
```

Observed on this RDP (MSYS2/g++ 15.2.0, CMake Release, Ninja):

- pre-fix source (test present): `Summary: 55/58 tests passed, 29 failed checks`
  (`fix12a_bust_both_restart_keeps_round_and_level_runtime`: 21 failed checks; plus 8
  pre-existing base failures in `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`
  and `r15_full_round_scenario_golden`, which expect 597 rows / `a6ce4727d645f155` while
  base `f6a226f7` emits 598 rows / `c187ff5fc44a2794`).
- post-fix source: `Summary: 56/58 tests passed, 8 failed checks` — the same 8 pre-existing
  stale-pin checks only; new test OK; `fix12_bust_both_draw_coin_flow_deferred` and
  `fix12_bustbartender_result_lifecycle_and_script_choice` still OK.
- `dg_native_script_effects_tests`: `17/17 tests passed, 0 failed checks`.
