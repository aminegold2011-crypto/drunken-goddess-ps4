# fix12a — helper agent-16: IsFamOverkill player-busted (+0x120) gating in overkill/coin reward

## Summary

Fixed a confirmed F1/F2 reward-wiring mismatch on final owner head `origin/agent-25/fix12a @ 91579662`:
the original `IsFamOverkill 0x144df26b0` requires the live Player status byte
`[playerStatus + 0x120] == 0` (not busted) before reporting overkill, and
`CalcVictoryCoinReward 0x144ded2b0` calls it at `0x144ded350` to decide whether to add
`Rule.OverkillCoinPerAlcohol ([rule+0xf0], CDO 5) * GetExcessAlcohol(Fam)`. The port hardcoded
`byte_0x120 = 0.0` in both `scoring::evaluate_overkill` and
`scoring::evaluate_victory_coin_reward`, and `CheerState::on_enter` evaluated overkill before
resolving `player_busted`. On a `BustBoth` (both Player and Fam bust with Fam overflow >= margin,
e.g. Player 15/14 busted, Fam 16/6 excess 10), the port set `ctx.overkill_excess = 10` and
`CS_Battle_Draw -> AddCoinBattleWin` paid `2*31 + 5*10 = 112` instead of the original `2*31 = 62`.
The fix threads `player_busted` from Cheer (published before overkill/observer callbacks) through
`VictoryCoinInput`, `evaluate_overkill`, `evaluate_session_victory_coin`, the event-runtime
`apply_fam_overkill`/`apply_battle_overkill` bridge, `RuntimeEngine`, and `bind_overkill`.
No `CS_EVENT_110_00` FamOverkill gate or PopCoinUI presentation sink was touched (already integrated
by owner from agent-30 in `4f5ce753`), and a9 saved-progress files were left untouched.
Branch `agent-16/help-fix12a` is rebased on `91579662`.

## Findings

Original exe evidence (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`):

- `IsFamOverkill 0x144df26b0`:
  - `0x144df26f5 e8 d6 7d fb ff` call `0x144daa4d0` (`GetExcessAlcohol` on Fam status at `[subsys+0xb8]->+0x340`);
  - `0x144df270d..0x144df2724` margin = `rule ? max(int[rule+0xec], 1) : 10` (`b9 01 00 00 00` clamp, `b8 0a 00 00 00` default 10);
  - `0x144df273c 80 ba 20 01 00 00 00` `cmp byte ptr [rdx + 0x120], 0` on Player status `[subsys+0xb0]->+0x340`;
  - `0x144df2743 74 04` `je 0x144df2749`; `0x144df2745 b2 01` `mov dl, 1`; `0x144df2749 32 d2` `xor dl, dl`;
  - `0x144df275f 3b f0` `cmp esi, eax`; `0x144df2761 7c 16` `jl 0x144df2779`; `0x144df2763 84 d2` `test dl, dl`; `0x144df2765 75 12` `jne 0x144df2779`; `0x144df2767 b0 01` `mov al, 1`.
- `CalcVictoryCoinReward 0x144ded2b0`:
  - `0x144ded350 e8 5b 53 00 00` call `0x144df26b0` with `rcx = rbx` (subsystem);
  - `0x144ded355 84 c0` `test al, al`; `0x144ded357 74 48` `je 0x144ded3a1` skips the overkill term;
  - true path `0x144ded367 e8 64 d1 fb ff` call `0x144daa4d0`; rule field `[rcx+0xf0]` at `0x144ded378`, default 5 at `0x144ded386`, `imul rcx, rax` / `add rcx, rbp` at `0x144ded393`/`0x144ded397`;
  - false path `0x144ded3a1 0f 57 c0 f2 48 0f 2a c5` returns `level_multiplier * (playerAlcohol + famAlcohol)` base only.
- Drink application `0x144daa389..0x144daa3a2`: `mov eax,[rsi+0x12c]` (max), `cmp [rsi+0x124], eax` (current), `0x144daa395 0f 8c cf 00 00 00` `jl 0x144daa46a` (safe), otherwise `0x144daa3a2 c6 86 20 01 00 00 01` `mov byte ptr [rsi+0x120], 1`. So a bust (including the Player in `BustBoth`) leaves `+0x120 = 1`.
- Reference vectors `analysis/gameplay/bar_rule_vectors.json` (11 `is_fam_overkill` cases): `V125` overflow 10, non-busted -> true; `V128` overflow 10, `target_busted=true` -> false. All 11 vectors match the formula. Existing port `bar::is_fam_overkill` / `scoring_recovered::is_fam_overkill` already accepted a status object with `byte_0x120`; only the `scoring.cpp` callers pinned it to 0.

Port mismatch on `91579662`: `src/gameplay/scoring.cpp` set `status_obj["byte_0x120"] = 0.0` in both `evaluate_victory_coin_reward` and `evaluate_overkill`; `VictoryCoinInput` had no `player_busted`; `main_game_session.cpp` evaluated overkill before `is_bust_outcome(player_app.outcome)`; `apply_fam_overkill`/`apply_battle_overkill`/`RuntimeEngine`/`bind_overkill` did not forward the Player status byte. Confirmed by the new regression test: with Player 14/14 +1 -> 15/14 busted and Fam 15/6 +1 -> 16/6 (excess 10), the old path records `overkill=true`/`overkill_excess=10` and pays `base=112 coins=112`; original and patched path record `overkill=false`, `overkill_excess=0`, `base=62 coins=62`.

## Changes

- `src/gameplay/scoring.h`: added `VictoryCoinInput::player_busted = false` (line 361) and optional `bool player_busted = false` parameter to `evaluate_overkill` (line 910).
- `src/gameplay/scoring.cpp`: `evaluate_victory_coin_reward` sets `status_obj["byte_0x120"]` from `input.player_busted` (line 1891); `evaluate_overkill` accepts `player_busted` (line 2141) and feeds it into the reference status (line 2158), so `hooks.overkill_predicate` also sees the busted-gated reference.
- `src/gameplay/main_game_session.cpp`: `CheerState::on_enter` computes `player_busted`/`fam_busted` right after drink application (line 2035), publishes `ctx.last_player_busted`/`last_fam_busted` before `evaluate_overkill` and `on_overkill_evaluated`, passes `player_busted` to `evaluate_overkill` (line 2058), removes the later duplicate declarations; `evaluate_session_victory_coin` sets `input.player_busted = ctx.last_player_busted` (line 2382); full-round StoryScriptRunner wrapper passes `ctx.last_player_busted` to `apply_fam_overkill` (line 3725).
- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` / `src/event_runtime/src/condition_providers.cpp`: `apply_fam_overkill` gains optional `player_busted = false` and forwards it to `evaluate_overkill`.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` / `src/event_runtime/src/event_router.cpp`: `RuntimeGameplayService::apply_battle_overkill` gains optional `player_busted = false` and forwards it.
- `src/ps4_app/runtime_engine.cpp`: observer forwards `ctx.last_player_busted` to `apply_battle_overkill` (line 780).
- `src/scoring_ui/scoring_ui.h` / `src/scoring_ui/scoring_ui.cpp`: `bind_overkill` gains optional `player_busted = false` and sets `predicate.player_status_byte_0x120 = player_busted ? 1 : 0` (line 643).
- Tests: `tests/gameplay/test_scoring.cpp` `fix12a_agent16_is_fam_overkill_excludes_busted_player`; `tests/gameplay/test_main_game_session_results.cpp` `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`; `tests/event_runtime/test_event_router.cpp` busted/non-busted `apply_battle_overkill` assertions; `tests/scoring_ui/test_scoring_ui.cpp` busted-player `bind_overkill` assertion.
- `tools/gameplay/fix12a_agent16_overkill_busted_audit.py`: stdlib-only audit tool (PE parsing, raw bytes, call/jcc targets, 11 vectors, source ordering checks).
- Evidence under `reports/evidence/fix12a/agent-16/`: `dis_isfamoverkill_144df26b0.txt`, `dis_calcvictorycoinreward_144ded2b0.txt`, `bar_rule_vectors_is_fam_overkill.json`, `overkill_busted_audit.txt/.json`, `dg_scoring_tests.txt`, `dg_event_runtime_tests.txt`, `dg_scoring_ui_tests.txt`, `dg_scoring_ui_p16_agent29_tests.txt`, `dg_gameplay_session_tests.txt`, `ctest.txt`.

## Verification

All commands run from `C:\dgps4-a16\repo` with branch `agent-16/help-fix12a` rebased on final owner head `origin/agent-25/fix12a @ 91579662` (includes a6, a56, a28, a34, a9/a17, a30, a19, a52, a47 and owner final pin refresh).

- Full host build (MinGW `C:/mingw64/bin/c++.exe`, Ninja, Release, build dir `C:\dgps4-a16\work\a16_fix12_build`): `cmake --build C:\dgps4-a16\work\a16_fix12_build -j 4` -> exit 0, 80/80 incremental steps after rebase.
- Audit tool: `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py` -> `Summary: 40/40 checks passed, 0 failed` (11 exe raw-byte checks, 3 call targets, 4 branch targets, 7 vector checks, 15 source/test checks); `--json` output saved.
- `dg_scoring_tests.exe`: `18/18 tests passed, 0 failed checks` (new `fix12a_agent16_is_fam_overkill_excludes_busted_player` OK).
- `dg_gameplay_session_tests.exe`: `63/63 tests passed, 0 failed checks` (new `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player` OK; includes owner's refreshed r15/seed pins).
- `dg_event_runtime_tests.exe`: `96 test(s) run, 0 failed`.
- `dg_scoring_ui_tests.exe`: `11/11 tests passed, 0 failed checks`; `dg_scoring_ui_p16_agent29_tests.exe`: `10/10 tests passed, 0 failed checks`.
- Full `ctest --test-dir C:\dgps4-a16\work\a16_fix12_build --output-on-failure -j 4` -> `100% tests passed, 0 tests failed out of 205` (`reports/evidence/fix12a/agent-16/ctest.txt`). Owner pins (r15 `598/84d8b725fc947348`, seed 12345 `e8295db5d337a882`, a9 saved-progress bridge, playthrough/p20) all pass with the fix applied; the fix changes no trace row or hash. (On intermediate `5226584c` before rebasing, baseline and patched traces were also byte-identical `598/84d8b725fc947348`.)
- Host-only verification; PS4 console/hardware run is PENDING and not claimed.

## Handoff / Next steps

- Owner agent-25: cherry-pick the tip of `agent-16/help-fix12a` (one commit on `91579662`) or merge the branch. All new parameters default to `false`, so existing call sites stay compatible; owner pins do not need further changes for this fix (full ctest 205/205 passes).
- Agent-30: your `CS_EVENT_110_00` gate uses `battle_coin_flow_runs_add_coin(plan, ctx.overkill_excess)`; Cheer now sets `ctx.last_player_busted` before `on_overkill_evaluated` and the StoryScriptRunner bridge, and `ctx.overkill_excess` is already zero for a busted Player, so the gate now matches the original `IsFamOverkill` on `BustBoth`/`EVENT_110_00` as well. No changes needed in your integration branch beyond merging this fix.
- Agent-34/agent-20 round-2 verification: reproduce with `fix12a_agent16_overkill_busted_audit.py` and the four new regression assertions; original cache at `C:\dgps4-cache\original`.
- Remaining out-of-scope/known gaps: PS4 console validation remains PENDING (host-only tests); no other fix12a gaps were observed in the final 205-test host suite.
