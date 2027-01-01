# fix12 helper agent-21 — IsFamOverkill player-busted (+0x120) parity fix evidence

Owner final head checked: `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44`
(`origin/agent-20/fix12`, 2027-01-01 11:18:05Z, report
`reports/tasks/fix12.md`). Helper branch `agent-21/help-fix12` is based on that
head and adds the surgical original-vs-port fix below.

## Original-exe evidence (re-derived from bytes)

`extract_overkill_exe_evidence.py` parses the original shipping exe
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 bytes, image base `0x140000000`), disassembles both functions with
Capstone and scans `.text` for direct `E8` callers:

- `IsFamOverkill` `0x144df26b0`:
  - `0x144df26bf` fam `[rcx+0xb8]` -> `0x144df26d7` status `[rbx+0x340]`
  - `0x144df26f5` `call 0x144daa4d0` (`GetExcessAlcohol`)
  - `0x144df2701..0x144df271f` margin = rule `[+0x2d0]` ? `max(1, [rule+0xec])` : `10`
  - `0x144df2724` player `[rdi+0xb0]` -> `0x144df2730` player status `[rcx+0x340]`
  - `0x144df273c` `cmp byte ptr [rdx + 0x120], 0`
  - `0x144df2743` `je 0x144df2749`; `0x144df2745` `mov dl, 1`; `0x144df2749` `xor dl, dl`
  - `0x144df274b..0x144df2765`: `test rbx`/`test rcx`/`cmp [rcx+0x340],0`/`cmp esi,eax`/`jne`/`test dl,dl; jne 0x144df2779` (false)
  - `0x144df2767` `mov al, 1`
- `CalcVictoryCoinReward` `0x144ded2b0`:
  - `0x144ded2e8`/`0x144ded30b` fam/player alcohol `[+0x124]`; `0x144ded330` level multiplier `[+0x54]` default 2; `0x144ded343..0x144ded349` `base = level_mult * (player_alcohol + fam_alcohol)`
  - `0x144ded350` `call 0x144df26b0` (`IsFamOverkill`)
  - `0x144ded355` `test al, al`; `0x144ded357` `je 0x144ded3a1` (skip bonus)
  - `0x144ded367` `call 0x144daa4d0` (`GetExcessAlcohol`); `0x144ded386` default coin-per-alcohol `5` (rule `[+0xf0]` clamped >= 0); `0x144ded393..0x144ded397` `reward = base + per * excess`
- Direct `E8` callers of `0x144df26b0`: `0x144d2398e`, `0x144d9156e`,
  `0x144ded350` (CalcVictoryCoinReward), `0x144df7f66`.

`original_exe_overkill_player_busted_evidence.json` holds the full decoded
instruction lists, raw byte windows and 13/13 boolean checks (`verdict=PASS`,
sha256 `9ae78ac12f2062fa6666076b43befc59a0f2920db73284d2893ad3d0bbac13f7`).

## Port mismatch before the fix (owner head af2ddd78)

`overkill_bust_probe_before_fix_output.txt` (probe binary linked against the
unmodified owner tree):

```
player=17/14 fam=17/6 last_bust_outcome=BustBoth
ctx.overkill_excess=11 battle_alcohol_score=34 last_coin_delta=123 progress_coin=123
overkill|Cheer|player=17/14 fam=17/6 excess=11 margin=10 overkill=true alcohol_score=34
busted_select|Cheer|isBustedPlayer=true isBustedBartender=true
victory_coin|BustBoth|base=123 coins=123 resolved=true unresolved=
add_coin|BustBoth|amount=123 coin=0->123
evaluate_overkill(20,10): excess=10 margin=10 overkill=1
rec calc byte0x120=0: overkill=1 reward=92 base=92
rec calc byte0x120=1: overkill=0 reward=42 base=42
```

The port hardcoded `status_obj["byte_0x120"] = 0` in
`evaluate_overkill` (`src/gameplay/scoring.cpp:2152`) and
`evaluate_victory_coin_reward` (`src/gameplay/scoring.cpp:1887`) and
evaluated Cheer overkill before computing `player_busted`, so a BustBoth round
(and the recovered bridge `apply_fam_overkill`/`apply_battle_overkill`) paid
the +5/excess overkill term even when the original predicate returns false for a
busted player.

## Fix (on `agent-21/help-fix12`)

- `VictoryCoinInput::player_busted` (default `false`) and
  `evaluate_overkill(..., bool player_busted = false)`; both feed
  `player_status.byte_0x120 = player_busted ? 1 : 0` into the recovered exe
  model.
- `CheerState` computes `player_busted`/`fam_busted` from the drink outcomes
  before overkill, publishes `ctx.last_player_busted`/`last_fam_busted` before
  the overkill pipeline, and passes `player_busted` to `evaluate_overkill`.
- `evaluate_session_victory_coin` sets `input.player_busted =
  ctx.last_player_busted`.
- `apply_fam_overkill` (`condition_providers`), `apply_battle_overkill`
  (`event_router`), the P03-C `on_overkill_evaluated` bridge
  (`main_game_session.cpp`) and `RuntimeEngine::Impl::launch_gameplay`
  (`runtime_engine.cpp`) thread `ctx.last_player_busted`.
- `bind_overkill` (`scoring_ui`) accepts `bool player_busted = false` and sets
  `predicate.player_status_byte_0x120`.
- Regression tests in `test_scoring.cpp`,
  `test_main_game_session_results.cpp`, `test_event_conditions.cpp`,
  `test_event_router.cpp`, `test_fix12_agent51_overkill_bridge.cpp`,
  `test_scoring_ui.cpp`.

## After the fix

- `overkill_player_busted_probe.cpp` ->
  `overkill_player_busted_probe_after_fix_output.txt`: 23/23 PASS, 0 FAIL.
  BustBoth (player 8/14 + drink 40 -> 17/14; Fam 8/6 + drink 40 -> 17/6,
  excess 11 >= margin 10, score 34): `overkill=false`, `overkill_excess=0`,
  `victory_coin base=68 coins=68`, coin 5->73 (original: 2*34 = 68, no
  +5*11). Control BustBartender (player 1/14 safe; Fam 17/6 excess 11):
  `overkill=true`, `base=91 coins=91` (2*18 + 5*11), coin 5->96; B45-shape
  `evaluate_overkill(20,10)` false when busted / true when safe;
  `VictoryCoinInput` 42/excess12 -> 144 safe vs 84 busted; recovered model
  byte0x120=0 -> 94 vs byte0x120=1 -> 44 for score 21/excess 10; bridge true/false.
- `ctest_fixed_tree.txt`: 205/205 tests passed (`ctest --output-on-failure -j 4`
  on a fresh MinGW/Ninja Release build of `work\owner-fix12` + helper patch);
  gameplay session suite 70/70; scoring UI and event-runtime suites pass.
- `pin_consistency_after_fix.txt`: verdict PASS, 40 pins checked, 0
  stale/missing, 3 artifacts OK, 10 advisory legacy narrative literals;
  r15 full round seed 20261229 = 598 entries / 153 ticks /
  `84d8b725fc947348` (sha256 `4417b1ab...`), seed 12345 = 598 / 153 /
  `e8295db5d337a882`; p20 = 770 records (768 body) / 106429 bytes /
  sha256 `a079ce1b...`; traces are unchanged by the fix (no pinned scenario
  pairs a busted player with Fam overkill).
- `p07_validate_after_fix.txt`: OVERALL PASS 476/476 vectors, 111/111
  constants, 88/88 + 14/14 exe checks; `script_command_spec_after_fix.txt`
  81 script + 7 exe checks PASS; `condition_default_probe_after_fix.txt`
  11/11 offline + 7/7 exe checks PASS (`probe_canonical_sha256=4fc6828c...`);
  `par03_boundary_after_fix.txt` 171/171 boundary + 7/7 defect probes,
  `BOUNDARY_PASS`.

## Cross-review of independent helper branch

Agent-16 pushed an independent fix on `agent-16/help-fix12a @1a51af47`
(based on `91579662`, i.e. the fix12a slice before owner `af2ddd78`). Core
semantics match this branch (`VictoryCoinInput::player_busted`,
`evaluate_overkill`/`evaluate_victory_coin_reward` status byte, Cheer ordering,
event-runtime/RuntimeEngine threading). Its extra `bind_overkill` parameter and
router test were adopted here; its remaining content is evidence/tests on the
older base. This branch (`agent-21/help-fix12`) applies the fix directly on the
owner final integration head `af2ddd78` and re-runs all pins/audits there.

## Residual blockers (unchanged, truthfully not claimed)

Live original/PS4 console capture (`B_RUNTIME_CAPTURE`), full K2/Blueprint
bytecode cross-check (`B_BP_BYTECODE`), per-result retry option bytes
(`B_RETRY_OPTION_BYTES`) and PS4 hardware 0/12 remain BLOCKED/PENDING as
documented in `reports/tasks/fix12.md`.
