# p86 — Scoring, result & session-controller conformance (agent-29 helper: scoring_ui slice)

## Summary

Helper slice on `agent-29/help-p86` (base `origin/agent-60/p16` @ `b6fd9a2`, pushed `216258fa`):
replaced the remaining guessed/clean-room behavior in the result-screen UI adapter
(`src/scoring_ui/scoring_ui.{h,cpp}`), folded the three stale pins in
`tests/scoring_ui/test_scoring_ui.cpp` that were broken by agent-47's recovered
scoring facade rebind, and added an additive conformance/parity suite
(`tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp`, registered as
`dg_scoring_ui_p16_agent29_tests` / ctest `gameplay.scoring_ui_p16_agent29`).

No files outside `src/scoring_ui/*`, `tests/scoring_ui/*` and this report were
touched. `src/gameplay/scoring.{h,cpp}`, `scoring_recovered.*`,
`main_game_session.*`, search, Fam, `tools/**` and `analysis/**` were not modified.

## Findings

1. **`ScoringUiBinder::resolve_key` had a guessed-English second argument.**
   `resolve_key(key, fallback_en)` fell back to a caller-supplied English literal
   (e.g. `"Difficulty"`, `"Confirm"`, `"Back"`, `"Skip"`, `"Overkill Bonus"`) and
   in `bind_game_over`/`bind_status_rows` fell back to the raw key string as text.
   All 22 UI keys and all ending `name_key` / `heading_key` / `*_VOICE` keys used
   by the adapter resolve from the real extracted tables
   (`analysis/gameplay/extracted/text/DA_LocalizeTextData_{UI,System,EndingCall}.json`
   plus `scoring::localized_text` from `scoring_data.inc`).
   `ScoringUiBinder::resolve_key(std::string_view key)` now has a single argument:
   lookup order UI -> System -> EndingCall -> `scoring::localized_text(key)` ->
   empty string. Missing keys render blank (visible failure) instead of invented
   English. Verified in test: every UI key + all 11 ending name/heading/voice keys
   resolve non-empty in `en`; `SYS_SELECT_DIFFICULTY`=`Difficulty`,
   `SYS_05BTN_SET_051`=`Confirm`, `SYS_05BTN_SET_052`=`Back`,
   `SYS_05BTN_EVT_000`=`Skip`, `SYS_05BTN_TTL_000`=`New Game`,
   `SYS_05BTN_END_010`=`Retry`, `SYS_05BTN_END_020`=`Continue`,
   `SYS_05BTN_ING_070`=`Overkill Bonus`; `ja` resolves from the same tables
   (`難易度`, `決定`, `END_000_VOICE` = `「これで永遠に一緒だね？」`).
   Unknown keys (`SYS_DOES_NOT_EXIST_AGENT29`, `"Difficulty"`, `"LP"`, `""`)
   return empty.
2. **Status rows mix localization keys and raw g02 parameter identities.**
   `bind_status_rows` now resolves `item.category` through `resolve_key`; when
   empty it renders the raw `item.category` identity verbatim (`LP`,
   `TrickCount`, `SoulCapacity`, `SoulVariety` are g02 parameter names, not
   English guesses). Merged agent-47 descriptors emit localized keys
   (`SYS_05BTN_MNU_020..023`) for the 4 changed stat rows; base scoring still
   emits 6 rows incl. raw identities. Conformance test covers both kinds
   (`LP`, `SYS_05BTN_MNU_020` -> `Max Intoxication`, `TrickCount`,
   `SYS_05BTN_MNU_021` -> `Lives (number of candles)`).
3. **SFINAE compatibility shim was dead on the p86 base.**
   `src/gameplay/scoring.h` already exposes `ChoiceDialogModel::hide_retry_button`
   and `GrowthTransitionInput::hide_retry_button`; removed `HasHideRetryButton` /
   `hide_retry_flag` and `<type_traits>`. `bind_choice_dialog` and
   `bind_game_over` read the field directly.
4. **`bind_game_over` retry text resolution.**
   The recovered contract (p07 U16 `ResolveRetryButtonText`, `scoring.h`):
   `use_money=false` for the WB_GameOver-created choice, hide byte -> empty
   right label, non-empty override key -> override, else default
   `SYS_05BTN_TTL_000`. The adapter now always writes the resolved
   `right_text_key` and `right_text_en` (empty when hidden, real table text
   otherwise) and sets `retry_text_resolved=true`. `resolve_retry_text` hook keys
   are still cleared when hidden; tested for default, hook + override, and
   hidden+hook.
5. **`bind_overkill` used unresolved default semantics.**
   Base `scoring::evaluate_overkill` leaves `resolved=false` and does not clamp
   excess, so the adapter keeps its recovered direct computation (recovered
   `get_excess_alcohol` clamp, `recovered::is_fam_overkill`, margin 10) and now
   sets `evaluation.resolved=true` in both default and `hooks.overkill_predicate`
   paths. Differential checks against `dg::gameplay::scoring::recovered`
   (`get_excess_alcohol`, `is_fam_overkill` with `Rule` default margin 10 and
   `player_status.byte_0x120=0`) pass for 120/100, 110/100, 109/100, 100/100,
   90/100, 0/0, -5/10 and INT_MAX/INT_MIN.
6. **`bind_board_score` left `play_rate_resolved=false`.**
   When the facade leaves the U13 play rate unresolved, the adapter fills
   `recovered::board_count_up_play_rate(length, 1.0, 0.0)` and now also sets
   `plan.play_rate_resolved=true` (as agent-47's facade does by default). Tested
   for default, timed overload (`CountUpLength * EndTime / Duration`, float32:
   50*2/4 = 25.0; Duration 0 or negative -> recovered 1.0 fallback) and
   `hooks.board_play_rate` override.
7. **`bind_deck_bonus` / `bind_coin_change` recovered defaults are consistent.**
   Deck bonus: recovered aggregate formula parity with
   `recovered::calc_drink_deck_bonus` and `scoring::recovered::calc_drink_deck_bonus`
   (component-list vs aggregate forms, same-alcohol scaling 2 -> 1.5x, 3 -> 2x,
   negative sum -> 0, int32 wrap case, `g02.deck.challenge` /
   `g02.number_format` events emitted exactly once, hooks
   `deck_bonus_result`/`format_signed_number` keep precedence). Coin:
   `plan.step == recovered::wb_coin_step` (diff 50 -> 2, diff 70 -> 3,
   0 -> 1, 26 -> 2), label = recovered grouped signed text, 0.02s timer,
   gain/lose SE flags, hidden widget collapses root and label, hook label
   override; `CoinAnimator` stepping agrees with the recovered fixed step for
   all tested pairs incl. 1e9 -> -1e9.
8. **Comment/evidence hygiene.** Removed the stale `reports/tasks/r17.md`
   "unknowns" pointer, `U-choice-cost` comment and the mislabeled CDO `"+28"`
   placeholder wording; documented the recovered U16 choice/gating contract
   (no disabled state exists in the extracted `WB_Choise` layout, so
   `gating.right_button_disabled` from `recovered::evaluate_choice_gating` is
   computed but not bound) and the recovered `B_BOARD_DURATION` duration blocker.
9. **Result event-script plans.** `recovered::plan_result_script` covers
   `CS_Battle_Win`, `CS_Battle_Draw`, `CS_Battle_Lose`, `CS_EVENT_010_00`,
   `CS_EVENT_110_00`, `CS_EVENT_100_00`, `CS_EVENT_CHALLENGE_100_00`,
   `CS_EVENT_END10_00`, the combined END03/05/06/07/08/09 literal and each
   individual END script (`END03_00` exec 77, `END05_00` 41, `END06_00` 57,
   `END07_01` 86, `END08_00` 76, `END09_00` 87), unknown script -> `found=false`,
   and the 6-entry `AddCoinBattleWin` bytecode list. Added explicit tests; the
   individual END branches are live code, not dead.
10. **Pre-existing base failures (not in this slice).**
    - `tests/gameplay/test_p16_agent45_signed_number.cpp` fails `18 != 16` on
      both standalone base and merged tree (agent-5/agent-47 report it as
      pre-existing; owner scope).
    - `python tools/gameplay/p16_agent5_scoring_conformance.py` fails vector
      canonical pins: computes `canonical_bytes=164377`,
      `sha256=41d5367e1d377d84856471f3e3e852f343ca1a84544c23cb2328dba36b3bdd36`
      vs script constants `164370` / `f167e6e9...`. Reproduced on
      `e7fc42ca` and `b6fd9a2` vector blobs (the script pins were not refreshed
      after `e7fc42ca`/`b6fd9a2` changed `analysis/gameplay/scoring_vectors.json`);
      untouched, owner/agent-5 follow-up.
    - `p16_agent56` matrix known gaps and the evidence-table confidence metadata
      follow-up reported by agent-47 remain outside this slice.

## Changes

- `src/scoring_ui/scoring_ui.h`: updated design/evidence comments to recovered
  p86 sources; `resolve_key(std::string_view key)` single-arg declaration;
  choice/ending/deck/board/overkill comments aligned with recovered U16/U09/U13/
  U10 behavior (removed `UI-FALLBACK-EN-H`, `UI-HDR-R17`, `UI-CHOICE-COST`).
- `src/scoring_ui/scoring_ui.cpp`:
  - removed `<type_traits>`, `HasHideRetryButton`, `hide_retry_flag`;
  - `resolve_key` single-arg with 4 real table sources and empty result;
  - all call sites updated (difficulty, gauge, status rows, choice, game over,
    ending, deck bonus, overkill);
  - `bind_status_rows` raw-identity verbatim fallback only when key unresolved;
  - `bind_choice_dialog` / `bind_game_over` direct `hide_retry_button`;
    `bind_game_over` always records resolved `right_text_key`/`right_text_en`;
  - `bind_overkill` recovered default/hook both `resolved=true`, no English
    literal fallback;
  - `bind_board_score` sets `plan.play_rate_resolved=true` after recovered fill.
- `tests/scoring_ui/test_scoring_ui.cpp`: folded pins
  L456 `res.status_rows == 4`, L496 `bound_hash == 0xD5309DC9D32046ABULL`,
  L942 `up.plan.play_rate_resolved == true`; L479-482 updated to single-arg
  `resolve_key` with raw-identity fallback.
- `tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp` (new, 10
  `DG_TEST`s, embedded deterministic vectors + live table/recovered differential
  checks): resolve-key real tables & missing-key fail-visible; difficulty/ending
  bindings over real tables (all 11 endings); status rows keys vs raw identity;
  choice hide-retry/use-money/gating & hook; overkill recovered predicate &
  resolved; deck bonus recovered aggregate/hooks/events; recovered vs
  `gameplay::scoring::recovered` differential parity (signed numbers incl.
  INT_MIN, WB_Coin step/tick, retry text, level-up flags, deck bonus); coin
  widget plan + animator stepping; board score play-rate/default/timed/hook;
  result script plans incl. individual END scripts.
- `tests/scoring_ui/CMakeLists.txt`: added `dg_scoring_ui_p16_agent29_tests`
  target and `gameplay.scoring_ui_p16_agent29` ctest (guarded
  `if(NOT DG_TARGET_PS4)`).

## Verification

Environment: Windows agent-29 VM, g++ 14.2.0 (MinGW), CMake 3.31.6, Ninja,
Release build dir `C:\Users\RDP\AppData\Local\Temp\opencode\a29_p86_build`.
Original exe fetched with `python bin\ps4-fetch.py ensure` (zip SHA-256 verified),
exe `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (151,393,064 bytes).

1. **Standalone `agent-29/help-p86` @ `216258fa`** (rebuild after edits):
   - `cmake --build . --target dg_scoring_ui_p16_agent29_tests dg_scoring_ui_tests` OK.
   - `.\bin\dg_scoring_ui_p16_agent29_tests.exe` -> 10/10 tests passed, 0 failed checks.
   - `.\bin\dg_scoring_ui_tests.exe` -> 10/11 tests passed, 2 failed checks, both
     the expected merged-only pins: L456 `res.status_rows == 4` (got 6 vs 4) and
     L499 `bound_hash == 0xD5309DC9D32046ABULL` (got `0x2308A3EE73879E13`).
   - `ctest -j 8`: 158/160 passed; failures only #127
     `gameplay.p16_agent45_signed_number` (pre-existing) and #132
     `gameplay.scoring_ui` (the 2 merged-only pins above).
2. **Temporary local unpushed merge with `origin/agent-47/help-p86` @ `2e3b7054`**
   (local branch `agent-29/tmp-merge-p86`, merge commit `513dc61e`, never pushed;
   source tree restored to `agent-29/help-p86` afterwards):
   - `cmake .` + `cmake --build .` OK (161 tests configured).
   - `.\bin\dg_scoring_ui_tests.exe` -> 11/11 tests passed, 0 failed checks;
     `WB_GameOver level-up` hash `0xD5309DC9D32046AB`.
   - `.\bin\dg_scoring_ui_p16_agent29_tests.exe` -> 10/10 tests passed.
   - `ctest -R "scoring_ui|scoring$"`: 5/5 passed (`gameplay.scoring`,
     `gameplay.scoring_ui`, `gameplay.scoring_ui_recovered`,
     `gameplay.scoring_ui_p16_agent7_crosscheck`,
     `gameplay.scoring_ui_p16_agent29`).
   - `ctest -j 8`: 160/161 passed; only #128
     `gameplay.p16_agent45_signed_number` fails (pre-existing, owner scope).
3. **p07 validation** on `agent-29/help-p86`:
   `python tools\gameplay\p07_validate.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"`
   -> data hashes 5/5 PASS, vectors 414/414 PASS (units=30), dossier 30/30 PASS
   (resolved=18 partial=12 blocked=0), constants 111/111 PASS, exe sha256/size +
   image_base + fingerprints 88/88 + data_checks 14/14 PASS -> `OVERALL PASS`.
4. **Cleanroom audit** `python tools\gameplay\p16_agent57_cleanroom_audit.py --diff`:
   `findings baseline=231 current=231; anchors removed/resolved=38; moved=108; new=0`.
   Previously resolved=34 with `UI-FALLBACK-EN-CPP`, `UI-FALLBACK-EN-H`,
   `UI-HDR-R17`, `UI-CHOICE-COST` still present; all four are now in
   REMOVED/RESOLVED and no new generic markers were introduced.
5. **Pre-existing conformance pin failure**: `python tools\gameplay\p16_agent5_scoring_conformance.py`
   fails the vector canonical-byte/sha pins (`164377 != 164370`,
   `41d5367e... != f167e6e9...`) on `e7fc42ca`, `b6fd9a2` and merged HEAD; not
   caused by this slice and not modified (owner scope).

## Handoff / Next steps

- Owner agent-5: merge `agent-29/help-p86` @ `216258fa` (or the later report
  commit) together with `agent-47/help-p86` @ `2e3b7054`. The three folded pins
  in `tests/scoring_ui/test_scoring_ui.cpp` (`status_rows=4`,
  `WB_GameOver level-up hash 0xD5309DC9D32046AB`, `play_rate_resolved=true`)
  require the agent-47 facade rebind to be present; in a merged tree the full
  ctest is expected to be 160/161 with only the pre-existing
  `p16_agent45_signed_number` failure, which is owner scope.
- Refresh the vector canonical pins in
  `tools/gameplay/p16_agent5_scoring_conformance.py` (`EXPECTED_CANONICAL_BYTES=164377`,
  `EXPECTED_CANONICAL_SHA256=41d5367e1d377d84856471f3e3e852f343ca1a84544c23cb2328dba36b3bdd36`)
  in the owner slice if `b6fd9a2`'s `scoring_vectors.json` is final; verify
  `--self-reference`/oracle output at the same time.
- `ScoringUiBinder::resolve_key` signature changed from two arguments to one;
  `git grep resolve_key` shows no callers outside `src/scoring_ui` and
  `tests/scoring_ui` at this base. Downstream adapter callers that pass a
  fallback English string must switch to the single-arg API.
- Remaining documented non-blocking gaps: `B_BOARD_DURATION` source for board
  CountUp duration (callers use `bind_board_score_timed`); `WB_Choise` has no
  extracted disabled-button widget so `gating.right_button_disabled` is not
  bound; agent-47's evidence-table confidence metadata follow-up left untouched
  to avoid event-hash churn.
