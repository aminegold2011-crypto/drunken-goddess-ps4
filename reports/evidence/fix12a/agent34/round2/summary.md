# fix12a agent-34 round 2 evidence: IsFamOverkill `player_status.byte_0x120` gate

Target: owner `origin/agent-25/fix12a` @ `91579662` (merged into
`agent-34/help-fix12a` as tree-equivalent commit `28c7533f`; fix commit follows).

## Original executable anchors

- Exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Disassembly via `C:\Program Files\LLVM\bin\llvm-objdump.exe -d --x86-asm-syntax=intel --start-address=... --stop-address=...`:
  - `is_fam_overkill_144df26b0.txt`: IsFamOverkill reads player status
    `[rdi+0xb0] -> [rcx+0x340]` and at `0x144df273c` executes
    `cmp byte ptr [rdx + 0x120], 0x0`; non-zero (player busted) forces the
    predicate false (`0x144df2724..0x144df2765`). Margin from rule `+0xec`
    default 0xa; excess via GetExcessAlcohol `0x144daa4d0`.
  - `calc_victory_coin_reward_144ded2b0.txt`: calls IsFamOverkill at
    `0x144ded350`; only on true calls GetExcessAlcohol at `0x144ded367` and
    reads Rule `+0xf0` (default 5) at `0x144ded378` for the `+5*excess` bonus.
    False path keeps `2*(fam+player alcohol)` only.
  - `bust_status_0x120_144daa340.txt`: Bust tail at `0x144daa3a2` executes
    `mov byte ptr [rsi + 0x120], 0x1` before victory-coin/result flow.
  - `restart_clear_0x120_144df5ed0.txt`: RestartMainGame at `0x144df5f36`
    executes `mov byte ptr [rax + 0x120], 0x0` (clears the busted byte).

## Port defect on owner head `91579662`

- `src/gameplay/scoring.cpp` `evaluate_victory_coin_reward` and
  `evaluate_overkill` hardcoded `status_obj["byte_0x120"] = 0`, so the
  IsFamOverkill gate could never see a busted player.
- `src/gameplay/main_game_session.cpp` CheerState computed `evaluate_overkill`
  before deriving `player_busted`/`fam_busted`, and
  `evaluate_session_victory_coin` never passed player busted into scoring.
- Repro (BustBoth: both drink 40 from 8/8 -> player 17/14 bust, Fam 17/6 bust;
  Fam excess 11 >= margin 10): owner head sets `overkill_excess=11` and awards
  `2*34 + 5*11 = 123` coins; original IsFamOverkill is false because player
  byte +0x120 = 1, so original awards only `2*34 = 68` (55-coin overaward).
  Negative control on owner head with new assertions:
  `negative_control_old_cheer_session.txt` (six failed checks in
  `r15_cheer_bust_routing_bartender_and_both` and in
  `fix12a_bust_both_player_busted_suppresses_overkill_bonus`,
  `overkill_excess == 0 (got 11 vs 0)`, `coin() == 68 (got 123 vs 68)`).

## Fix (see `round2_fix.patch`)

- `scoring.h`: `VictoryCoinInput::player_busted`; `evaluate_overkill(...,
  bool player_busted = false)` trailing default parameter.
- `scoring.cpp`: both functions set `status_obj["byte_0x120"]` to
  `player_busted ? 1 : 0`.
- `main_game_session.cpp`: CheerState computes `player_busted`/`fam_busted`
  before `evaluate_overkill(..., player_busted)` and sets
  `last_player_busted`/`last_fam_busted` there; `evaluate_session_victory_coin`
  sets `input.player_busted = ctx.last_player_busted`; StoryScriptRunner
  `apply_fam_overkill` receives `ctx.last_player_busted`.
- `event_runtime` (`apply_fam_overkill`, `RuntimeGameplayService::
  apply_battle_overkill`) and `runtime_engine.cpp` forward `player_busted`
  (trailing default keeps existing callers compiling).
- Tests: `fix12a_is_fam_overkill_player_busted_gate` (scoring),
  `fix12a_bust_both_player_busted_suppresses_overkill_bonus` +
  stronger BustBoth assertions in `r15_cheer_bust_routing_bartender_and_both`
  (session), and `runtime_gameplay_apply_battle_overkill` player_busted case
  (event_router).

## Post-fix verification on merged tree

- Release Ninja build (MinGW g++ 14.2, `C:\dgps4-a34\work\build-a34-fix12a-r2`): OK.
- `ctest`: 205/205 passed, 0 failed (14.32 s) - `ctest_fix.txt`.
- `dg_scoring_tests`: 18/18 tests passed (`scoring_tests_fix.txt`).
- `dg_gameplay_session_tests`: 63/63 tests passed (`session_tests_fix.txt`).
- `dg_event_runtime_tests`: 96 tests run, 0 failed (`event_runtime_tests_fix.txt`).
- `dg_fix12_agent51_overkill_bridge_tests`: PASS.
- Traces byte-identical to owner head (no pin drift):
  - `full_round` seed 20261229: 598 entries / 153 ticks / hash
    `84d8b725fc947348` (pin audit 40 checked, 0 stale).
  - `full_round` seed 12345: hash `e8295db5d337a882`.
  - `dg_playthrough.exe`: ok=1 records=770 body=768 final_tick=2795 sha256
    `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`,
    p20 validate PASS, check-golden PASS.
- Audits PASS on post-fix tree: pin consistency 40/0 stale, a6 order 93/93,
  a28 abort 45/45, a56 restart 26/26, a9 save/load 26/26, a19 result command
  7/7 (hash 84d8b725fc947348), p20 a47 scoring flow 79/79, a53 polarity
  36/36, a52 polarity+bridge 42/42, script command spec 81/81 + 7/7 exe,
  condition probe 11/11 + 7/7 exe, a57 overkill branch PASS.
- Negative control: reverting only the Cheer/reward wiring (keeping scoring
  API/tests) reproduces owner-head failures (`overkill_excess=11`, 123 coins);
  restoring makes 63/63 pass again.
