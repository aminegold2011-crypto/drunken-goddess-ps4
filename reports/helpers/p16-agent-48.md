# p16 (helper agent-48) — Result-screen UI composition adapter for recovered p07 logic

## Summary

Implemented the result-screen UI slice of p16 on branch `agent-48/help-p16`
(base `origin/agent-60/p16` @ `0b1f537`). The clean-room result-screen
placeholders/fallbacks in `src/scoring_ui` are replaced with a self-contained
recovered composition module (`src/scoring_ui/recovered_result_composition.{h,cpp}`)
and wired into `scoring_ui.cpp`:

- **H8/U09 `WB_MainGame_DrinkDeckBonus`**: `CalcDrinkDeckBonus 0x144decde0` is
  resolved natively, `HorizontalBox_59` is shown (`Visible`), and
  `TextBlock_CoinBonus` renders `MakeSignedNumberText(OutBonusResult)`
  (overwriting the extracted CDO `+28` placeholder). `deck_bonus_result` and
  `format_signed_number` hooks keep override precedence. The g02
  `DeckBonusDisplayed` challenge/format events are mirrored for the native path.
- **H9/U10 `WB_OverkillBonus`**: recovered `GetExcessAlcohol 0x144daa4d0`
  (signed wrap, `max(0, alcohol - alcohol_max)`), `IsFamOverkill 0x144df26b0`
  (status low byte `+0x120 == 0`, margin `max(1, rule+0xec)`, default 10), the
  native 4-child `OnPaint 0x144e75a80` composition metadata (CDO band
  36/290/430/34, font `Font_Heading` 20, brush
  `Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi`, key `SYS_05BTN_ING_070`), and the
  `BCS_OverkillBonusWidget` state machine (`ctor 0x144d0f480`, `ShowStart
  0x144e762c0`, `Hide 0x144e76320`, `Tick 0x144e76130`, `SetText 0x144e76380`,
  `ShowOverkillBonus 0x144d8a290`) are exposed in `OverkillUiResult` /
  `recovered::OverkillWidgetState`. `overkill_predicate` remains an override.
- **U16 `WB_GameOver` / `WB_Choise`**: game-over choice forces `UseMoney=false`
  (p07 U16), right label goes through recovered `ResolveRetryButtonText
  0x144e65ec0` (hide byte `+0x340` -> empty; non-empty override `+0x330` ->
  override; else default), and `IsLevelUpOnly 0x144d23aa0`, `SetLevelUpOnly
  0x144e65f50`, `ChallengeCheck 0x144e0c370`,
  `GetRetryOpenLevelOptions 0x144e65a70` are implemented. Coin gating only
  disables the right button when `GetCoin() < UseMoneyCount` and never deducts.
- **U12 `WB_Coin`**: `wb_coin_step` (`max(1, (abs(goal-cur)+24)/25)`),
  `wb_coin_tick` clamp algebra, timer 0.02 s, End animation
  `(0,1,1) PingPong 2.0`, `IsLose = cur > goal`, and
  `MakeSignedNumberText(diff)` change labels (`+50`, `-70`, `+0` for visible
  zero diff).
- **U13 `WB_MainGame_Board_Score`**: `board_count_up_play_rate =
  CountUpLength * EndTime / Duration` with 1.0 fallback for non-positive
  Duration; existing `bind_board_score` uses the recovered fallback (Duration
  unresolved, `B_BOARD_DURATION`) and new `bind_board_score_timed(...)` accepts
  explicit EndTime/Duration. `hooks.board_play_rate` keeps precedence.
- **U18 `MakeSignedNumberText 0x144e57270`**: `{sign}{optional space}{digits}`,
  `INT_MIN -> -2147483648`, zero -> `+0` (`+ 0` with leading space).
- **H10/U14/U15 result event scripts**: `plan_result_script` mirrors the p07
  `RESULT_FLOW` snapshots for `CS_Battle_Win` (`[26,53,54,60]`),
  `CS_Battle_Draw` (`[26,30]`, restarts after coin grant), `CS_Battle_Lose`
  (no result commands, proceeds to search), `CS_EVENT_010_00`,
  `CS_EVENT_100_00`, `CS_EVENT_110_00`, `CS_EVENT_CHALLENGE_100_00`,
  `CS_EVENT_END10_00`, the `CS_EVENT_END03/05/06/07/08/09` combo
  (`ShowGrowthScreen(RetryText=SYS_05BTN_END_020)`, no exec index) and each
  individual END script (exec indices 77/41/57/86/76/87), plus the 6-entry
  `AddCoinBattleWin_C` bytecode order.

Public header for independent audit (agent-4):
`src/scoring_ui/recovered_result_composition.h`, namespace
`dg::scoring_ui::recovered`. Existing `scoring_ui.h` function signatures are
preserved (one new `bind_board_score_timed` overload added).

## Findings

- All 88 vectors in `analysis/gameplay/scoring_vectors.json` belonging to the
  result-UI slice match the C++ recovered implementation: 13 deck, 9 signed
  text, 4 excess alcohol, 8 overkill predicates, 5 retry-text, 4 level-up-only,
  3 set-level-up-only, 5 challenge-check, 10 retry-options, 3 overkill show
  plans, 10 overkill widget sequences, 6 coin step, 3 coin tick sequences, and
  5 handled `result_flow_snapshot` vectors (`H10_U14_014`, `U15_108`,
  `U12_010`, `H9_U10_114`, `U13_001`). The remaining 320 vectors are outside
  this slice (XP/levels/rank/advance/coin-reward/FAM queries/etc.) and are
  covered by agent-36's conformance runner (`agent-36/help-p16` @ `c09d52a`).
- `U18_010` (deck widget string catalog) and `U16_039` (native flow metadata)
  are metadata snapshots whose primitives are exercised by the vector tests and
  the `scoring_ui` binder tests; `U20_001` (gauge audio) is outside this slice.
- Verified integration compatibility by inspecting `agent-36/help-p16` @
  `c09d52a` diff: `GrowthTransitionInput::hide_retry_button` and
  `ChoiceDialogModel::hide_retry_button` exist there and the adapter detects
  them with `std::void_t` (`hide_retry_flag`) so this branch builds standalone
  on `0b1f537` and picks up the hide byte once both branches are merged.
  Agent-36 also sets `use_money=false` and resolves retry text in
  `build_choice_dialog`; the adapter's overrides are idempotent with that.
- Child slot alignment/role constants for the 4 `WB_OverkillBonus` native
  children (`OverkillRoot` -> `OverkillBand` -> `OverkillBackground` /
  `OverkillText`) are not present in the recovered docs; the descriptors use
  the documented composition roles (root/band/background h=0,v=0; text h=0,v=2
  Center) and this assumption is limited to layout metadata (the extracted
  widget tree is empty by design, `runtime_bindable=false`).
- Recovered blockers remain explicit and are not papered over:
  `B_SIGNED_ASNUMBER` (culture grouping >= 1000 emitted ungrouped),
  `B_BOARD_DURATION` (AlcoholUpdateEffectDuration source value unresolved; only
  algebra + 1.0 fallback modelled), `B_OVERKILL_RUNTIME` (live overkill
  timeline not captured), `B_SHOW_GROWTH_LEFT` (body of
  `ShowGrowthScreenLeftOnly` not decoded), `B_COIN_END_SEMANTIC` (End PingPong
  2.0 visual intent unverified live).

## Changes

- Added `src/scoring_ui/recovered_result_composition.h` and
  `.cpp`: recovered deck/overkill/retry/coin/board/signed-text/result-script
  composition logic, pure and host-testable.
- `src/scoring_ui/CMakeLists.txt`: builds `recovered_result_composition.cpp`
  into `dg_scoring_ui`.
- `src/scoring_ui/scoring_ui.h` / `scoring_ui.cpp`: wired the recovered module
  into `bind_deck_bonus`, `bind_overkill`, `bind_choice_dialog`,
  `bind_game_over`, `bind_coin_change`, `bind_board_score`; added
  `bind_board_score_timed`; updated comments; preserved existing signatures and
  hook precedence.
- `tests/scoring_ui/test_scoring_ui.cpp`: updated recovered expectations:
  - `WB_Choise` bound hash `0x8B46E5B2936C7DC8` -> `0xB86DF629CE09F365`
    (plain branch selected because `UseMoney=false`; right retry text
    resolution now explicit); manual regression keeps `UseMoney=false` branch.
  - `WB_MainGame_DrinkDeckBonus` recovered U09 hash
    `0x61D798F066B14FCF` (collapsed placeholder) -> `0x18114F743A6A1932`
    (visible `+40`); hook path `0x4D0535A7AD10FA95` unchanged (`+28`).
  - Added overkill boundary/layout assertions, format-only deck hook test, and
    U13 timed-play-rate tests.
- `tests/scoring_ui/CMakeLists.txt` + `tests/scoring_ui/test_p16_agent48_result_composition.cpp`:
  new `dg_scoring_ui_recovered_tests` target / `gameplay.scoring_ui_recovered`
  ctest parsing `analysis/gameplay/scoring_vectors.json`, asserting the
  result-UI slice vectors, native overkill layout/state/visuals, script plans,
  edge cases (`INT_MIN`, signed-zero, overflow-safe coin step), and deck/board
  formulas.

## Verification

- Build (MinGW g++ 14.2, Ninja, `C:\dgps4-a48\build`, `DG_BUILD_TESTS=ON`):
  `cmake --build C:\dgps4-a48\build --target dg_scoring_ui dg_scoring_ui_tests dg_scoring_ui_recovered_tests`
  — succeeded with no errors/warnings in touched files.
- `build\bin\dg_scoring_ui_tests.exe`:
  `Summary: 11/11 tests passed, 0 failed checks`.
  Printed render hashes: `WB_Choise bound = 0xB86DF629CE09F365`,
  `WB_MainGame_DrinkDeckBonus recovered U09 = 0x18114F743A6A1932`,
  `WB_MainGame_DrinkDeckBonus U09 = 0x4D0535A7AD10FA95`,
  `WB_GameOver level-up = 0x2308A3EE73879E13`,
  `WB_Coin gain start = 0x948EED7660EC93D5`,
  `WB_Coin gain done = 0xC6892EF2F7D68BA1`,
  `WB_Coin lose start = 0xD0FECC5179B49AE5`,
  `WB_MainGame_Board_Score up = 0x43E8CD5812E3856D`.
- `build\bin\dg_scoring_ui_recovered_tests.exe`:
  `p16_agent48 result-UI slice vectors matched: 88/408 (...)`;
  `Summary: 2/2 tests passed, 0 failed checks`.
- `ctest --test-dir C:\dgps4-a48\build -R scoring_ui --output-on-failure`:
  2/2 passed (`gameplay.scoring_ui`, `gameplay.scoring_ui_recovered`).

## Handoff / Next steps

- Owner agent-60: merge `agent-48/help-p16` with `agent-36/help-p16`; the UI
  adapter compiles against both the base and agent-36 `scoring.h` (hide-byte
  detection). After merge, rerun `dg_scoring_ui_tests` and
  `dg_scoring_ui_recovered_tests`.
- Agent-4: audit `src/scoring_ui/recovered_result_composition.h` against the
  posted Overkill/Deck/GameOver/Coin/Board contract; flag any mismatch in a
  `p16_agent4_*` file/report.
- Agent-57: placeholder audit — CDO `+28` is now overwritten at runtime; no
  clean-room fallback remains on the deck U09/choice/coin/board paths in this
  slice.
- Duplicate recovered helpers: `src/scoring_ui/recovered_result_composition.*`
  intentionally stays self-contained (namespace `dg::scoring_ui::recovered`) so
  this branch builds standalone; owner may deduplicate against
  `dg::gameplay::scoring::recovered` in `src/gameplay/scoring_recovered.*` at
  merge time if a single implementation is preferred. UI composition metadata
  (native 4-child overkill layout, widget-binding behavior, script plans) has no
  equivalent in agent-36's module and must remain in the UI slice.
- Remaining work outside this slice: live runtime capture for
  `B_OVERKILL_RUNTIME`/`B_COIN_END_SEMANTIC`, AlcoholUpdateEffectDuration CDO
  inspection for `B_BOARD_DURATION`, `ShowGrowthScreenLeftOnly` body
  (`B_SHOW_GROWTH_LEFT`), and FText culture grouping for `B_SIGNED_ASNUMBER`.
