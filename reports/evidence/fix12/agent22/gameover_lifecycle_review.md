# fix12 / agent-22 — GameOver & ending lifecycle review (F5 / F7)

Review only (no GameOver / Ending implementation edits in `main_game_session.cpp`
by agent-22; owner agent-31 + F5/F7 helpers own those blocks).

## Sources (all committed repo artifacts, no iOS port)

- `analysis/ui/umg_bytecode_lift.json` packages `WB_GameOver` and
  `WB_Ending_Kari` (ubergraph entry points + pseudocode with line labels).
- `analysis/gameplay/event_scripts_decoded.json` asset `CS_Battle_GameOver`
  (execution order + export properties).
- `docs/gameplay/p15_agent34_ending_closure.md` (WB_Ending_Kari flow).
- Port: `src/gameplay/main_game_session.cpp` `GameOverState` (~L2076-2196),
  `run_ending_family` (~L2217-2254), `scoring::result_screen_layout`.
- Fresh full-round trace: `reports/evidence/fix12/agent22/full_round_trace.txt`
  (entries 548-561, combined a16+a25 behavior on base `e2019bb3`).

## 1. Original `WB_GameOver` (UMG bytecode lift)

Function entry points (`ubergraph_entries` -> label in
`ExecuteUbergraph_WB_GameOver`):

| Function | Entry |
| --- | --- |
| `Construct` | 2338 |
| main growth flow | 85 |
| `On Finish Update` | 4367 |
| `On Level Up` | 4455 |
| `On Retry` | 3956 |
| `On Title` | 4116 |
| `Show Choise UI` | 2771 |
| `Finished_3688DF84445D0B92C70D4382005C1FFA` | 1710 |
| `Finished_831C0AB5426E5F91AFD42098EAB7C41C` | 4276 |
| `Finished_EB44AD7C4675731EB8EEC4BF1E679843` | 2766 |
| `SkipGrowth` (direct) | gauge SkipToEnd + SetSkipAvailable(false) |
| Skip button `OnSkipRequested` | 4460 -> `SkipGrowth()` |

Recovered order:

1. **Construct (2338)**: `SkipButton.SetSkipAvailable(false)`.
   A widget-default branch (`L2371 if (!?) goto L2466`) either runs the
   no-gauge path (`VerticalBox_67`/`SkipButton` visible -> `goto L15` ->
   `Delay(0.2)` -> `Show Choise UI`) or `L2466`: `Init()` ->
   `Gauge.Init(GetTotalXP(), GetPlayerLevel())` -> if `bPlayFadeIn` play the
   `FadeIn` animation (`Finished_EB44...` -> entry 2766 -> `Delay(0.2)`) else
   `Delay(0.2)` -> entry 85.
2. **Main growth flow (85)**:
   - loop `GetLevelParams(GetPlayerLevel())` -> `Add Status Up Item(DisplayName,
     OldValue, NewValue)`;
   - `AddBattleXP(GetRunAlcoholConsumed())` -> `Status Up Param`;
   - `WG_GameOver_Gauge.Start Update()`;
   - bind `Gauge.OnFinishUpdate` -> entry 4367 (`On Finish Update`);
   - bind `Gauge.OnLevelUp` -> entry 4455 (`On Level Up`);
   - `BCS_PlayerProgressSubsystem.AsyncSaveData()`;
   - `SkipButton.ResetSkip()`;
   - `SkipButton.SetSkipAvailable(true)`.
3. **On Level Up (4455 -> L2715/L2101)**: loop
   `GetLevelUpParamDiff(OldLevel, NewLevel)` -> `Add Status Up Item`.
4. **SkipGrowth**: `Gauge.SkipToEnd()` + `SetSkipAvailable(false)`.
5. **On Finish Update (4367)**: `SkipButton.SetSkipAvailable(false)` ->
   `Delay(0.2)` -> entry 1650: if `IsLevelUpOnly()` ->
   `NotifyGrowthFinished()` (NO choice UI); else -> `Show Choise UI` (2771):
   - `WidgetBlueprintLibrary.Create(WB_Choise_C)`;
   - left text = key `SYS_05BTN_END_000`;
   - right text = `ResolveRetryButtonText(MakeLiteralText("SYS_05BTN_TTL_000"))`;
   - `UseMoney = false`;
   - bind `OnPressedLeftFast` -> `On Title`, `OnPressedRightFast` -> `On Retry`;
   - `AddToPlayerScreen(0)`.
6. **On Retry (3956)**: play `FadeOut` anim (0.5 s) ->
   `Finished_831C0AB5...` (4276): `WB Choise.Fade Out()` -> `Delay(0.6)` ->
   entry 1222: `ResetProgressForNewGame()` -> `AsyncSaveData()` ->
   `bStartNewGame = Not(bChallengeChoiceOnly)` -> `GetRetryOpenLevelOptions()` ->
   `OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame", true, options)`.
7. **On Title (4116)**: play `FadeOut` anim (0.5 s) ->
   `Finished_3688DF84...` (1710): `WB Choise.Fade Out()` -> `Delay(0.6)` ->
   entry 1593: `OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Boot.Boot", true, "From=Menu?")`.

## 2. Original `CS_Battle_GameOver` (decoded EventScript)

Execution order (export props):

1. `BCS_ChobiCommand_AchieveEnding` — `EndingID = 1`
2. `BCS_ChobiCommand_ShowEnding` — `Image=T_ENDING_000`, `Heading=END_HEADING_BAD`,
   `Name=END_000`, `Voice=END_000_VOICE`, `FadeSeconds=0.3`
3. `BCS_ChobiCommand_FadeIn` — `Duration=0.5`
4. `BCS_ChobiCommand_SetBGMVolume` — `Volume=0.3`, `Duration=0.3`
5. `CBS_Command_Wait` — `Seconds=2.0`
6. `BCS_ChobiCommand_WaitNext`
7. `BCS_ChobiCommand_HideEnding` — `FadeSeconds=0.3`, `KeepBackSeconds=0.2`

(The 11 `CBS_Command_Comment_*` exports are non-executing comments.)

## 3. Original `WB_Ending_Kari` (UMG bytecode lift)

- `Construct` (146): `Create WB_GameOver_C` is NOT first — order in ubergraph:
  `CBS_ScriptLibrary.RunScript(CS_Battle_GameOver)` (sync, empty ScriptArgs) ->
  format `Ending ID {ID}` (key `A277EB524F4944BE08AEC28EB59328A1`) with widget
  `Ending ID` -> `SetText(TextBlock_EndingID)` -> `SetText(TextBlock_EndingMessage,
  Message)` -> `Delay(5.0)` -> `AchieveEnding(Ending ID)` -> `L45`:
  `Create WB_GameOver_C` + `AddToPlayerScreen(0)`.
- `To GameOver` (885): `goto L799` -> `AchieveEnding(Ending ID)` -> `L45`
  (`Create WB_GameOver_C` + `AddToPlayerScreen`).
- Therefore an ending appearance invokes `AchieveEnding` **twice** in the
  original by design: once inside `CS_Battle_GameOver` (`EndingID = 1`) and once
  directly from `WB_Ending_Kari` with the widget's `Ending ID` (after the 5 s
  delay, or immediately via `To GameOver`). For `Ending ID == 1` both calls
  carry id 1; `AchieveEnding` (`0x144e051a0`) is expected to tolerate repeats
  (`NativeScriptEffects::achieve_ending` models `RecordedDuplicate`).

## 4. Port current behavior (base `e2019bb3` + agent-22 branch)

`GameOverState::on_enter` (~L2081):
- `run_script("CS_Battle_GameOver", async=true)` then
  `show_widget("WB_GameOver")`;
- synchronously in the same tick: `simulate_growth_transition` ->
  `add_battle_xp` -> `show_choice_dialog` -> `growth_layout` ->
  `async_save_data`;
- trace (full_round seq 548-561): `enter GameOver`, `script CS_Battle_GameOver
  async`, `script_completed`, `growth_transition xp_granted=0 ... ticks=1
  finished=true`, `add_battle_xp`, `choice_dialog left=SYS_05BTN_END_000
  right=SYS_05BTN_TTL_000 use_money=false retry_text_resolved=true`,
  `growth_layout ... fade_out_delay=0.600000`, `async_save_data K[32]`.

`GameOverState::handle_game_event`:
- Retry: `start_camera_fade(0.6)`, record `gameover_retry`, record
  `reset_progress_for_new_game`, record `async_save_data K[42]`,
  `set_b_start_new_game(!challenge_choice_only)`, evaluate
  `retry_open_level_options` (now F6-recovered precedence), record `transition
  G10 options=...`, `open_level_by_soft_object_ptr`. Order after the fade delay
  matches the original; `0.6` is used where the original animates 0.5 s
  (`FadeOut`) then delays `0.6` (total ~1.1 s before reset/navigation).
- Title: record `gameover_title`, record `transition to=Boot options=From=Menu?`,
  navigate. No reset/save — matches original aside from the 0.5 s animation
  being collapsed into the single `0.6` value.

`run_ending_family` (~L2217):
- `show_widget("WB_Ending_Kari")` -> `set_text(Message)` -> record
  `ending_message` -> resolve/record `ending_presentation` -> `run_script(
  "CS_Battle_GameOver", sync=false)` -> `show_widget("WB_GameOver")` -> record
  `delay` -> `progress->achieve_ending(ending_id)` -> record `achieve_ending` ->
  record `transition to=GameOver T28` -> `request_replace(GameOver)`.
- `CS_Battle_GameOver` currently executes through `StoryScriptRunner` but its
  `ScriptExecution.events` are not consumed by progress/services yet (R2-3
  open), so the script's `AchieveEnding(1)` has no side effect today; only the
  direct `achieve_ending(ending_id)` call is executed.

## 5. Mismatch list

### F5 — GameOver lifecycle order

| ID | Original | Port | Severity / fix |
| --- | --- | --- | --- |
| F5-1 | `CS_Battle_GameOver` runs async from the GameOver ability (callsite `RunScriptAsync`, ported comment `K[2] @108`); its decoded commands (`AchieveEnding(1)`, `ShowEnding`, `FadeIn`, `SetBGMVolume`, `Wait 2.0`, `WaitNext`, `HideEnding`) drive an ending overlay. Helper a60 reports the GameOver ability's `WB_GameOver` creation is on the `RunScriptAsync` completion/OnFailed handler (GA_MainGameState_GameOver lift; not independently re-verified by agent-22 — see a60 evidence) | `WB_GameOver` shown immediately after `run_script`; script events not consumed (R2-3) | Open; check a60's `GA_MainGameState_GameOver` blueprint finding for widget-display gating, and consume script events via R2-3 bridge |
| F5-2 | Gauge `Init(GetTotalXP(), GetPlayerLevel())` + `Gauge.StartUpdate()`, events `OnLevelUp`/`OnFinishUpdate`; `Delay(0.2)` after finish before choice UI | No gauge phase; growth simulated synchronously (`ticks=1`) in the State-entry tick | Add gauge state (`GrowthGauge`/model) + OnLevelUp status-up diff rows (`GetLevelUpParamDiff`) and 0.2 s finish delay before choice dialog |
| F5-3 | `IsLevelUpOnly()` -> `NotifyGrowthFinished()` and **no** choice UI; otherwise `ShowChoiseUI()` | Always `show_choice_dialog` + `choice_dialog` record (even when level-up-only / challenge rules) | Gate choice dialog on `!is_level_up_only`; record `notify_growth_finished` in that branch |
| F5-4 | Skip button: `SkipGrowth()` -> `Gauge.SkipToEnd()` + `SetSkipAvailable(false)`; Skip available after AsyncSaveData, unavailable during growth; `ResetSkip()` before enabling | No skip handling in `GameOverState` / no `growth_skip` event handling | Add skip event (`kGameOverSkipGrowth` or equivalent) that ends growth via skip path and disables skip |
| F5-5 | `AsyncSaveData` runs right after binding gauge callbacks, BEFORE `OnFinishUpdate` / choice UI | `async_save_data` recorded after `choice_dialog` (still same tick) | Move `async_save_data` before finish/choice phase (or after AddBattleXP as original) |
| F5-6 | `GetLevelParams(GetPlayerLevel())` status-up rows emitted before `AddBattleXP`; level-up diffs via `GetLevelUpParamDiff` | `growth_transition` + `add_battle_xp` records only; no status-up rows / level-up diffs | Emit status-up item records from the recovered level tables |
| F5-7 | `On Retry` plays 0.5 s `FadeOut` anim -> `WB Choise.Fade Out()` -> `Delay(0.6)` -> reset/save/start-new-game/options/open | Single `start_camera_fade(0.6)`; reset/navigate immediately on event tick | Model two-phase latency (0.5 + 0.6 s) or at least use `fade_out_choice_seconds=0.5` + `fade_out_delay_seconds=0.6` from `result_screen_layout` (both fields already exist) |
| F5-8 | `On Title` plays 0.5 s FadeOut -> `WB Choise.Fade Out()` -> `Delay(0.6)` -> OpenLevel Boot `From=Menu?` | Single 0.6 value; navigation immediate | Same as F5-7; title path has no save/reset in both |
| F5-9 | `bChallengeChoiceOnly` drives growth-control visibility and `bStartNewGame = !bChallengeChoiceOnly`; `result_screen_layout.growth_controls_hidden` already models it | `growth_controls_hidden` unused by `GameOverState` | Use layout flags when wiring gauge/choice/skip |

### F7 — endings / `CS_Battle_GameOver` duplicate hooks

| ID | Finding | Evidence | Fix guidance |
| --- | --- | --- | --- |
| F7-1 | `AchieveEnding` twice is original behavior, not a duplicate bug: `CS_Battle_GameOver` command #1 is `AchieveEnding(EndingID=1)` and `WB_Ending_Kari` calls `AchieveEnding(widget Ending ID)` after `Delay(5)` / via `To GameOver` | decoded `CS_Battle_GameOver` order; `WB_Ending_Kari` lift L799/L885 | Do not drop either call; keep both when wiring script events (R2-3). Deduplicate only idempotently per `AchieveEnding` semantics (ending_id==0 ignored; repeated id recorded as duplicate) |
| F7-2 | Port `run_ending_family` calls `achieve_ending(ending_id)` immediately (records `delay` but no timer); original waits 5.0 s after text set before `AchieveEnding(Ending ID)` | `WB_Ending_Kari` `KismetSystemLibrary.Delay(self, 5, ...)` before L799 | Model 5 s delay phase before direct `achieve_ending`, or record explicit delayed action state |
| F7-3 | Port shows `WB_GameOver` right after script and before delay/achieve; original creates `WB_GameOver_C` + AddToPlayerScreen AFTER `AchieveEnding(widget Ending ID)` (L45); script is started at Construct entry before text formatting | `WB_Ending_Kari` L146 -> L799 -> L45 | Reorder: show `WB_Ending_Kari` -> run script -> format/set text -> delay -> AchieveEnding -> create/show `WB_GameOver` -> T28 to GameOver |
| F7-4 | Port `run_ending_family` enters `Ending_01` and immediately transitions to `GameOver`; original `WB_Ending_Kari` waits 5 s before the `To GameOver` path (and creates `WB_GameOver` inside the ending widget, with the GameOver ability/state next) | lift Construct L744-798/L799-870, `To GameOver` L885 | Keep T28 timing explicit (delayed transition) once the ending state machine is advanced |
| F7-5 | Port does not execute `ShowEnding` image `T_ENDING_000` / heading `END_HEADING_BAD` / name `END_000` / voice `END_000_VOICE` / `FadeIn(0.5)` / `SetBGMVolume(0.3,0.3)` / `WaitNext` / `HideEnding(0.3,0.2)` as effects today | decoded `CS_Battle_GameOver` props; R2-3 open | Feed `ScriptExecution.events` into `NativeScriptEffects` / presentation+audio services (same R2-3 bridge) |

## 6. Suggested acceptance checks for the F5/F7 owners

- GameOver entry with `run_alcohol_consumed` large enough to level up: gauge
  init/start, `OnLevelUp` diff rows, `OnFinishUpdate` after 0.2 s, choice dialog
  only when `!IsLevelUpOnly`, `AsyncSaveData` before finish.
- Level-up-only case: `NotifyGrowthFinished` recorded, no `choice_dialog`.
- Skip path: `SkipGrowth` calls gauge SkipToEnd, disables skip, then normal
  finish path.
- Retry with `bChallengeChoiceOnly` true: `bStartNewGame=false` and retry
  options empty (`GetRetryOpenLevelOptions` challenge branch, F6).
- Ending path: `CS_Battle_GameOver` `AchieveEnding(1)` consumed once via R2-3,
  widget `AchieveEnding(ending_id)` after 5 s; for ending_id=1 the second call
  is an idempotent duplicate; `WB_GameOver` shown after widget AchieveEnding;
  `ShowEnding`/`FadeIn`/`SetBGMVolume`/`HideEnding` events recorded.
