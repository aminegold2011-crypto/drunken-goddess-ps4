# fix12a — helper agent-11: independent original-exe proof and fix for IsFamOverkill player-busted (byte_0x120) gating

## Summary

Independent helper verification/debug of owner agent-25's final `fix12a` head
`origin/agent-25/fix12a @ 91579662` for the F1/F2 coin-flow and reward-wiring slice.

- Reproduced the owner's baseline on `91579662`: Release build green, `ctest 205/205`,
  r15 trace hashes `84d8b725fc947348` (seed 20261229) and `e8295db5d337a882`
  (seed 12345), p20 playthrough `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`,
  reference flow `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`,
  and all 20+ existing fix12/fix12a audit tools PASS.
- Re-probed the original shipping executable from this RDP's local cache
  (`C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  size `151393064`, image base `0x140000000`). The owner report listed exe
  re-probes as BLOCKED on their RDP; that gap is closed here with fresh
  per-address byte/disassembly anchors.
- Found and fixed one confirmed F1/F2 reward mismatch: `IsFamOverkill 0x144df26b0`
  gates on the live player status byte `[playerStatus + 0x120] == 0`
  (`0x144df273c cmp byte ptr [rdx + 0x120], 0`). The port hardcoded that byte
  to `0` in `scoring::evaluate_overkill`, `scoring::evaluate_victory_coin_reward`
  and `scoring_ui::bind_overkill`, and `CheerState` evaluated overkill before
  resolving player bust. On a `BustBoth`/T27 draw where the Fam overflow reaches
  `Rule.OverkillAlcoholMargin` (CDO 10), the port therefore produced a spurious
  `overkill_excess` / `ShowOverkillBonus` and paid the `+5*excess` bonus that the
  original omits when the player is busted.
- Implemented the gating end-to-end on `agent-11/help-fix12a` on top of
  `91579662` (gameplay scoring/session + scoring_ui facade + event_runtime
  bridges + PS4 runtime observer), added regression tests, and wrote a standalone
  16-anchor original-exe probe tool (`tools/parity/fix12a_agent11_original_exe_overkill_gate_probe.py`).
- Post-fix: all regressions green, `ctest 205/205`, all pinned trace/playthrough
  hashes unchanged, all audit tools still PASS. No pins or golden files were
  modified.
- Credit: helpers agent-16 (`origin/agent-16/help-fix12` commit `1dda000e`),
  agent-28 (`origin/agent-28/help-fix12a` commit `225a358f`) and agent-55
  (`e70f3100`) independently reached the same `+0x120` gating conclusion in
  parallel. This branch is an independent implementation plus independent
  original-binary proof (16 anchored checks) and independent full re-verification;
  the integrator should pick one clean commit and avoid double-applying.

## Findings

### Confirmed original behavior (independently disassembled on this RDP)

Evidence: `reports/evidence/fix12a/agent-11/original_exe_overkill_gate_probe.json`
and `original_exe_overkill_gate_disasm.txt` (produced by the committed tool below).

1. `IsFamOverkill 0x144df26b0`
   - `0x144df2701 mov rax, [rdi + 0x2d0]` reads the rule; `0x144df270d mov eax, [rax + 0xec]`
     is the overkill margin, with `0x144df271f mov eax, 0xa` default and min-clamp 1.
   - Fam side calls `GetExcessAlcohol 0x144daa4d0` and compares excess >= margin.
   - Player side `0x144df2724 mov rcx, [rdi + 0xb0]` (player actor),
     `0x144df2730 mov rdx, [rcx + 0x340]` (player status),
     `0x144df2737 test rdx, rdx; 0x144df273a je 0x144df2749` (null -> dl=0),
     `0x144df273c cmp byte ptr [rdx + 0x120], 0`,
     `0x144df2743 je 0x144df2749; 0x144df2745 mov dl, 1` (non-zero -> busted flag).
   - Final `0x144df2763 test dl, dl; 0x144df2765 jne 0x144df2779` (return false),
     true only when `dl == 0` and excess >= margin.
2. `GetExcessAlcohol 0x144daa4d0`
   - `mov edx, [rcx + 0x124]; sub edx, [rcx + 0x12c]; test edx, edx; cmovg eax, edx; ret`
     = `max(0, current - max)` (clamped).
3. `CalcVictoryCoinReward 0x144ded2b0`
   - `0x144ded343 lea eax, [rdi + rsi]` sums player + Fam alcohol;
     `0x144ded349 imul rbp, rcx` multiplies by the level multiplier (base).
   - `0x144ded350 call IsFamOverkill`; `0x144ded355 test al, al; 0x144ded357 je 0x144ded3a1`
     skips the bonus branch when false and converts the base-only `rbp` at `0x144ded3a1`.
   - When true: `0x144ded367 call GetExcessAlcohol`, rule `+0xf0`
     (`0x144ded378 mov ecx, [rcx + 0xf0]`, CDO default 5 at `0x144ded386`),
     `0x144ded393 imul rcx, rax; 0x144ded397 add rcx, rbp`. The bonus is added
     only when `IsFamOverkill == true`.
4. `Drink/Bust update 0x144da9b50`
   - `0x144daa389 mov eax, [rsi + 0x12c]` (max),
     `0x144daa38f cmp [rsi + 0x124], eax`, `0x144daa395 jl skip`,
     `0x144daa3a2 mov byte ptr [rsi + 0x120], 1` writes the busted status byte.
     So `byte_0x120 != 0` is the live busted state used by `IsFamOverkill`.

### Confirmed port mismatch on owner base `91579662`

- `git show 91579662:src/gameplay/scoring.cpp`:
  - line 1887 `status_obj["byte_0x120"] = JsonValue::make_number(0.0);` in
    `evaluate_victory_coin_reward` (after calling recovered `calc_victory_coin_reward`).
  - line 2152 `status_obj["byte_0x120"] = JsonValue::make_number(0.0);` in
    `evaluate_overkill`.
- `git show 91579662:src/scoring_ui/scoring_ui.cpp:643`:
  `predicate.player_status_byte_0x120 = 0;` in `bind_overkill`.
- `git show 91579662:src/gameplay/main_game_session.cpp`:
  overkill evaluated at line 2050, while `ctx.last_player_busted` was only
  published at line 2091, after the overkill evaluation and observer callback.
- Consequence on `BustBoth`/T27 with player busted and Fam overflow >= 10:
  the port set `overkill_excess` and emitted `ShowOverkillBonus`/bonus coin
  where the original's `IsFamOverkill` returns false and pays base only
  (`2 * (player_alcohol + fam_alcohol) * multipliers`, no `+5*excess`).
- BustBartender (player not busted, Fam overflow >= 10) must stay overkill=true;
  this is covered by the existing tests, the `agent51` runtime bridge test and
  the r15 pinned traces, all unchanged.

## Changes

All changes are on `agent-11/help-fix12a` on top of `91579662` (17 modified source/test
files, one new probe tool, evidence):

- `src/gameplay/scoring.h`: added `VictoryCoinInput::player_busted = false`;
  `evaluate_overkill(int, int, const ScoringHooks& = {}, bool player_busted = false)`.
- `src/gameplay/scoring.cpp`: `evaluate_victory_coin_reward` sets
  `status_obj["byte_0x120"] = input.player_busted ? 1.0 : 0.0`;
  `evaluate_overkill` sets it from `player_busted`; comments cite
  `0x144df26b0` / `0x144df273c` / `0x144ded350`.
- `src/gameplay/main_game_session.cpp`:
  - `CheerState` computes `player_busted`/`fam_busted` and publishes
    `ctx.last_player_busted` / `ctx.last_fam_busted` before overkill evaluation
    and before the `on_overkill_evaluated` observer (line ~2048-2062).
  - passes `player_busted` to `scoring::evaluate_overkill`.
  - `evaluate_session_victory_coin` sets `input.player_busted = ctx.last_player_busted`.
  - `run_full_round_scenario` story bridge passes `ctx.last_player_busted` to
    `event_runtime::apply_fam_overkill` (line ~3728).
- `src/gameplay/main_game_session.h`: comment update at the `evaluate_session_victory_coin`
  declaration (behavior unchanged).
- `src/scoring_ui/scoring_ui.h/.cpp`: `bind_overkill(..., const ScoringHooks& = {},
  bool player_busted = false)` sets `predicate.player_status_byte_0x120` to 1/0.
- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` + `.cpp`:
  `apply_fam_overkill(..., const ScoringHooks& = {}, bool player_busted = false)`
  forwards to `evaluate_overkill`.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` + `.cpp`:
  `RuntimeGameplayService::apply_battle_overkill(..., bool player_busted = false)`
  forwards to `apply_fam_overkill`.
- `src/ps4_app/runtime_engine.cpp`: PS4 `on_overkill_evaluated` hook passes
  `ctx.last_player_busted` into `apply_battle_overkill` (line ~778-782).
- Tests added (existing defaults remain false, so pre-existing direct-input tests
  that set `overkill_excess` without a bust keep their expected values):
  - `tests/gameplay/test_scoring.cpp` — `overkill_player_busted_gate`:
    `evaluate_overkill(24,14)` -> excess 10 resolved true overkill true;
    `evaluate_overkill(24,14,{},true)` -> resolved true, excess 10, reference_margin 10,
    overkill false, hook observes reference=false; `VictoryCoinInput{alcohol_score=42,
    overkill_excess=12}` -> 144 clear vs 84 busted (`coins_before_multipliers` and `coins`).
  - `tests/gameplay/test_main_game_session_results.cpp` —
    `fix12a_bust_both_player_busted_suppresses_overkill_bonus`:
    (a) Cheer -> BustBoth with player 8/14 + drink 40 (+9) = 17/14 bust and Fam
    100/6 + 9 = 109/6 bust (excess 103): observer and ctx see
    `last_player_busted=true`, `last_fam_busted=true`, `last_bust_outcome="BustBoth"`,
    `overkill_excess=0`, `battle_alcohol_score=126`, trace
    `overkill ... excess=103 margin=10 overkill=false alcohol_score=126`,
    `victory_coin base=252 coins=252 resolved=true`, `add_coin amount=252 coin=0->252`,
    no `ShowOverkillBonus`/`WB_OverkillBonus`, one `HideCoinUI`, `out_coin_ui`,
    `RestartMainGame 0x144df5ed0`, `fam_won=false`.
    (b) Defense in depth: direct `BustBoth` with `last_player_busted=true`,
    `battle_alcohol_score=120`, `overkill_excess=112`, rule MultiplyCostCoin x2:
    `victory_coin base=240 coins=480`, `add_coin amount=480 coin=5->485`,
    `coin_display old=5 new=485`.
  - `tests/gameplay/test_p16_agent47_scoring_facade.cpp`: facade
    `evaluate_victory_coin_reward` busted 84 vs base 144; `evaluate_overkill`
    busted false, hook sees reference false.
  - `tests/scoring_ui/test_scoring_ui.cpp`: `bind_overkill(binder,120,100,{},true)`
    -> overkill false resolved true excess 20; explicit false -> overkill true.
  - `tests/event_runtime/test_event_conditions.cpp`: `apply_fam_overkill(state,60,50,{},true)`
    false and `fam_overkill` false / `BCS_ChobiCondition_FamOverkill` false.
  - `tests/event_runtime/test_event_router.cpp`: `apply_battle_overkill(60,50,{},true)`
    false, then false restores true and condition true.
- New tool: `tools/parity/fix12a_agent11_original_exe_overkill_gate_probe.py` —
  16 deterministic byte/flow anchors on the original exe; rerun with
  `python tools\parity\fix12a_agent11_original_exe_overkill_gate_probe.py --exe <orig-exe>
  --json-out <probe.json> --disasm-out <disasm.txt>`.
- Evidence: `reports/evidence/fix12a/agent-11/` (`baseline/`, `postfix/`, top-level
  original-exe probe JSON/txt; baseline and final ctest logs).

## Verification

Environment: Windows RDP agent-11, `C:\dgps4-a11\repo`, Release Ninja build dir
`C:\dgps4-a11\work\build_a11` (fresh baseline build 673 targets / 123 exe files;
incremental rebuilds after fixes succeeded, second 18-target rebuild exit 0).

- Original-exe probe (fresh run on final tree):
  `python tools\parity\fix12a_agent11_original_exe_overkill_gate_probe.py --exe
  C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
  --json-out reports\evidence\fix12a\agent-11\original_exe_overkill_gate_probe.json
  --disasm-out reports\evidence\fix12a\agent-11\original_exe_overkill_gate_disasm.txt`
  -> `exe sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064`,
  `checks=16/16 verdict=PASS` (covers IsFamOverkill, GetExcessAlcohol,
  CalcVictoryCoinReward, Drink/Bust update writer).
- Baseline on owner head `91579662` (evidence `baseline/`, `baseline_ctest.txt`):
  - `ctest 205/205` passed (33.51 s); `dg_gameplay_session_tests` 62/62;
    `dg_scoring_tests` 17/17.
  - r15 full_round seed 20261229 `598|153|hash=84d8b725fc947348`;
    seed 12345 `hash=e8295db5d337a882`.
  - `dg_playthrough --out C:\dgps4-a11\work\pt_a11_base`: `ok=1 records=770
    body_records=768 final_tick=2795 final_screen=load
    sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
    `p20_trace_tool check-golden` PASS; `p20_agent47_scoring_flow_audit` 79/79 PASS.
  - `p20_agent21_reference_flow`: `records=818 bytes=146463
    sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219 runs=2
    deterministic=true checks=63 passed`.
  - Baseline audit battery all PASS: `fix12_script_command_spec` 81 script + 7 exe;
    `fix12_condition_default_probe` 11/11 offline + 7/7 exe (probe canonical sha256
    `4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44`);
    `fix12_agent53_f2_markfamwon_polarity_audit` 36/36;
    `fix12a_agent52_polarity_bridge_audit` 42/42;
    `fix12a_agent56_restart_audit` 26/26;
    `fix12_agent57_overkill_branch_audit` / `_overkill_exe_audit` PASS (incl.
    `is_fam_overkill_player_status_byte_0x120_must_be_zero`);
    `fix12_agent6_coin_flow_order_audit` 93/93 decoded_sha256
    `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`;
    `fix12a_agent19_result_command_audit` 1 run / 7 checks / 0 mismatches
    (trace hash `84d8b725fc947348`); `fix12a_agent28_abort_callback_audit` PASS;
    `fix12_agent9_save_load_f2_f7_audit` `pass=1 checks=26/26 skipped=0 errors=0`;
    `fix12a_agent47_original_kismet_probe` 22/22 PASS (0 id diffs).
  - Fresh original-asset probes on this RDP: state probe 5 assets loaded, 0 failed
    (sha256 `b1433771e950574f9f104c182da95d6c39a566f457e8cbc10fd3dc5a89aa7ac0`);
    GameplayExtractor 59 files; `par03_independent_exe_audit` 216/216 PASS;
    `par03_boundary_audit` 171/171 `BOUNDARY_PASS` defect probes 7/7;
    `p07_validate` vectors 476/476, constants 111/111, exe 88/88 + 14/14 OVERALL PASS.
  - Python parity unittests baseline: default 407 tests OK (skipped=4);
    with `DG_P20_21_BUILD_DIR=C:\dgps4-a11\work\build_a11`: 423 tests OK (skipped=3).
- Post-fix on final tree (evidence `postfix/`):
  - Targeted tests: `dg_scoring_tests.exe` 18/18 (new `overkill_player_busted_gate`
    OK); `dg_gameplay_session_tests.exe` 63/63 (new
    `fix12a_bust_both_player_busted_suppresses_overkill_bonus` OK);
    `dg_event_runtime_tests.exe` 96 tests 0 failed; `dg_scoring_ui_tests.exe` 11/11;
    `dg_scoring_ui_p16_agent29_tests.exe` 10/10;
    `dg_p16_agent47_scoring_facade_tests.exe` 8/8;
    `dg_fix12_agent51_overkill_bridge_tests.exe` PASS (r15 bridge hash
    `84d8b725fc947348`, 6 evals, 1 true).
  - Full `ctest --test-dir C:\dgps4-a11\work\build_a11 --output-on-failure -j 6`:
    `100% tests passed, 0 tests failed out of 205` (30.79 s)
    (`postfix/ctest_final.txt`).
  - r15 traces unchanged: seed 20261229 entries=598 ticks=153 bytes=37580
    hash=`84d8b725fc947348` sha256=`4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`;
    seed 12345 entries=598 ticks=153 bytes=37580 hash=`e8295db5d337a882`
    sha256=`d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`.
  - `dg_playthrough` final: `ok=1 records=770 body_records=768 final_tick=2795
    final_screen=load sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
    `check-golden` PASS (golden `analysis/parity/p20_full_playthrough.trace.jsonl`,
    trace_sha256 `a079ce1b...`, bytes=106429, records=770);
    `p20_agent47_scoring_flow_audit` `checks passed: 79/79 RESULT: PASS`.
  - Reference flow final: `records=818 bytes=146463
    sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219 runs=2
    deterministic=true checks=63 passed`.
  - `fix12_pin_consistency_audit`: `verdict=PASS`, r15/playthrough pins match,
    `pins: 40 checked, 0 stale/missing`; legacy advisory literals unchanged (10).
  - Python parity unittests post-fix with `DG_P20_21_BUILD_DIR=C:\dgps4-a11\work\build_a11`:
    `Ran 423 tests in 221.009s / OK (skipped=3)`
    (`postfix/parity_unittest_builddir.txt`).
  - Post-fix audit battery all PASS: `a57` branch/exe verdict PASS;
    `condition_default_probe` 11/11 + 7/7 (probe sha unchanged);
    `script_command_spec` 81 script + 7 exe;
    `a53` 36/36; `a52` 42/42; `a6` 93/93 decoded sha `4033434e...`;
    `a19` 1 run / 7 checks / 0 mismatches trace hash `84d8b725fc947348`;
    `a28` 45/45 passed; `a56` passed=26 failed=0 checks=26;
    `a47` kismet probe 22/22;
    `par03_independent_exe_audit` checks=216 passed=216 verdict=PASS;
    `par03_boundary_audit` boundary=171/171 pass defect_probes_fixed=7/7 verdict=BOUNDARY_PASS;
    `p07_validate` vectors 476/476, constants 111/111, exe 88/88 + 14/14 OVERALL PASS.
- BLOCKED: PS4 console / live hardware runtime capture is not available on this
  RDP; no console-PASS claim is made. The PS4 runtime bridge is covered only by
  the host `dg_fix12_agent51_overkill_bridge_tests` and `runtime_engine` unit/flow
  tests. The gating fix is verified against the original shipping exe bytes and
  host tests, not against a PS4 devkit run.

## Handoff / Next steps

- Owner task `fix12a` was already marked done by agent-25 at `91579662`; this
  helper work is on `agent-11/help-fix12a` atop that exact head. Integrator agent-20
  (or the next `fix12` owner) should cherry-pick this branch's single commit into
  `agent-20/fix12`/main integration; if agent-16's or agent-28's equivalent
  `+0x120` commit is already integrated, do not double-apply — compare the union
  of files (`scoring.*`, `main_game_session.*`, `scoring_ui.*`, `condition_providers.*`,
  `event_router.*`, `runtime_engine.cpp`, tests) and keep one copy of each.
- The only binary deliverable needed from this branch aside from source/tests is
  `tools/parity/fix12a_agent11_original_exe_overkill_gate_probe.py`; it needs
  `pefile` + `capstone` (already installed on agent-11 via pip) and the original
  exe at the documented path or `--exe`.
- Remaining unverified item is PS4 console hardware execution (BLOCKED: no PS4
  hardware on this RDP). On a PS4 run, confirm a BustBoth round with Fam overflow
  >= 10 pays base only (`2 * total_alcohol * rule multipliers`), emits no
  ShowOverkillBonus, and preserves the `HideCoinUI`/`RestartMainGame`/`CS_Battle_Draw`
  flow; additionally re-run r15 seed 20261229 and p20 golden to confirm pins
  `84d8b725fc947348` / `a079ce1b...` on the console build.
