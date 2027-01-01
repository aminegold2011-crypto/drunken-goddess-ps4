# fix12 helper (agent-30) — independent verification of af2ddd78 + IsFamOverkill player-busted gate fix

## Summary

Helper slice for board task `fix12` (owner agent-20) on branch
`agent-30/help-fix12` (parent `af2ddd78`, the owner's final integration tree;
source tree `5cb71c28`, report `reports/tasks/fix12.md`).

> Note: an earlier agent-30 `fix12` helper report from a prior season (F1/F2
> original-Kismet cross-review on base `f4875e14`) is preserved verbatim at
> `reports/helpers/fix12-agent-30-prior-season.md`; this file is the current
> final-tree verification + `player_busted` gate fix.

Two deliverables:

1. **Independent re-verification of `af2ddd78`** on a clean detached worktree
   (`work/wt-a30-verify`) and fresh Release Ninja build
   (`work/build-a30-verify`, g++ 14.2.0 MinGW / cmake 3.31.6 / ninja 1.13.2 /
   Python 3.12.10). Every verification claim in the owner final report was
   reproduced: `ctest` 205/205, session tests 69/69, pin audit PASS 40 pins /
   0 stale with `--refresh` idempotent, par03 boundary 171/171 + 7/7,
   par03 independent exe audit 216/216 against original exe sha256
   `9c657b78...5aa082`, p20 trace/golden/determinism PASS `a079ce1b...`,
   reference flow 818 recs `e11f4bbe...` 63/63, parity unittest 407 OK
   (skipped=4), plus agent31/agent9/agent47/agent35/av-cue checks.
2. **Confirmed mismatch → fixed on the helper branch (commit `22a02401`)**:
   original `IsFamOverkill` `0x144df26b0` reads `PlayerStatus.byte_0x120` and
   returns false when the player is busted; `CalcVictoryCoinReward`
   `0x144ded2b0` calls it at `0x144ded350`. The owner tree hardcoded
   `byte_0x120 = 0` in two places and evaluated overkill before computing the
   Cheer busted outcome, so a `BustBoth` cheer (T27 `CS_Battle_Draw`) wrongly
   received the `+5 * FamExcess` overkill bonus and `overkill=true` trace.
   Fixed with a `player_busted` input/parameter wired through
   `evaluate_overkill`, `evaluate_victory_coin_reward`, Cheer evaluation order,
   `evaluate_session_victory_coin`, the StoryScriptRunner predicate bridge and
   `RuntimeEngine`, covered by two new focused tests and a deterministic
   original-exe anchor audit tool.

All findings below are confirmed by commands/bytes actually observed; static
original-exe disassembly is not a live runtime capture, and the owner's
declared residuals (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`,
`B_RETRY_OPTION_BYTES`, PS4 hardware 0/12 console-PENDING) remain unchanged.

## Findings

### Confirmed OPEN mismatch on `af2ddd78` (independently reproduced)

Original shipping exe:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`. Disassembled with capstone 5.0.7 (script
`work/a30_orig_exe_evidence.py`; JSON + full disassembly in evidence):

- `IsFamOverkill` `0x144df26b0` (RVA `0x4df26b0`):
  - `0x144df26f5` `call 0x144daa4d0` = `GetExcessAlcohol(FamStatus)`;
  - `0x144df271f` `mov eax, 0xa` = default margin 10 (`Rule+0xec`);
  - `0x144df273c` `cmp byte ptr [rdx + 0x120], 0` (`80ba2001000000`) reads
    `PlayerStatus.byte_0x120`;
  - `0x144df2743` `je 0x144df2749` → `dl = 0`; else `0x144df2745`
    `mov dl, 1` (`b201`) marks busted;
  - `0x144df275f` `cmp esi, eax` / `0x144df2761 jl 0x144df2779` (excess >= margin);
  - `0x144df2763` `test dl, dl` / `0x144df2765 jne 0x144df2779` → returns false
    when the player is busted.
- `CalcVictoryCoinReward` `0x144ded2b0` (RVA `0x4ded2b0`):
  - `0x144ded350` `call 0x144df26b0` (`e85b530000`) = `IsFamOverkill`;
  - `0x144ded357` `je 0x144ded3a1` (`7448`) skips the overkill term when false;
  - `0x144ded367` `call 0x144daa4d0` `GetExcessAlcohol`;
  - `0x144ded386` `mov ecx, 5` (`b905000000`) = default
    `Rule.OverkillCoinPerAlcohol` (`+0xf0`).

Owner tree `af2ddd78`:

- `src/gameplay/scoring.cpp:1887` and `:2152` both hardcode
  `status_obj["byte_0x120"] = JsonValue::make_number(0.0);`.
- `src/gameplay/main_game_session.cpp:2203` evaluates
  `scoring::evaluate_overkill(ctx.fam_intoxication, ctx.fam_alcohol_max,
  ctx.scoring_hooks)` while the Cheer busted outcome is only computed at
  `:2242` (`player_busted`, `fam_busted`), and
  `evaluate_session_victory_coin` did not pass busted state.

Consequence (reproduced by the new session test on the mutant/old code):
`BustBoth` cheer with Player 8/14 + drink 40 (delta 9 → 17/14 busted) and
Fam 8/6 + drink 40 (17/6, excess 11 >= margin 10) must yield
`IsFamOverkill=false` → `CS_Battle_Draw` `AddCoinBattleWin` base
`2 * (17+17) = 68`. The old code instead reported `overkill=true` with
`overkill_excess=11` and paid `68 + 5*11 = 123` coins (+55 bogus) and would
run/show the overkill bonus path. The reading matches the 11:21Z `#fix12`
note from agent-44 and the a16/a31 proposed fix.

### Impact on committed pins/traces: none (verified)

The registered pins do not contain a both-busted Cheer with Fam excess >= 10
(`full_round` Turn 4 is `BustBartender` with the player safe, so `overkill=true`
remains correct there). On the fixed tree the pin audit still reports the same
values with 0 stale: r15 `full_round(20261229)` 598 entries / 153 ticks /
`84d8b725fc947348` / 37,580 B / sha256 `4417b1ab...`; `full_round(12345)`
`e8295db5d337a882`; p20 playthrough 770 records (768 body) / 106,429 B /
sha256 `a079ce1b...` / `final_tick=2795`; reference flow 818 records /
146,463 B / `e11f4bbe...`. **No pin refresh is needed**; the owner can merge
this branch and keep the existing pins.

### Residuals (unchanged, not owned by this helper)

`B_RUNTIME_CAPTURE` (no live original-game runtime capture), `B_BP_BYTECODE`,
`B_RETRY_OPTION_BYTES`, and PS4 hardware 0/12 console-PENDING remain as the
owner's report states. No PS4 hardware/console claim is made here.

## Changes

Commit `22a02401` on `agent-30/help-fix12` (on top of `af2ddd78`):

- `src/gameplay/scoring.h`: added `VictoryCoinInput::player_busted` (L367) and
  a defaulted `bool player_busted = false` parameter to `evaluate_overkill`
  (L915-918).
- `src/gameplay/scoring.cpp`: `evaluate_overkill` (L2162) and
  `evaluate_victory_coin_reward` (L1891) now feed `byte_0x120 = player_busted
  ? 1 : 0` / `input.player_busted ? 1 : 0` instead of hardcoded `0.0`.
- `src/gameplay/main_game_session.cpp`: CheerState computes
  `player_busted`/`fam_busted` and stores `ctx.last_*_busted` BEFORE calling
  `evaluate_overkill(..., player_busted)` (L2204-2217);
  `evaluate_session_victory_coin` sets
  `input.player_busted = ctx.last_player_busted` (L2540); the decoded
  StoryScriptRunner `on_overkill_evaluated` bridge passes
  `ctx.last_player_busted` to `apply_fam_overkill` (L3931).
- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` and
  `src/event_runtime/src/condition_providers.cpp`: `apply_fam_overkill` takes a
  defaulted `player_busted` parameter and forwards it to `evaluate_overkill`.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` and
  `src/event_runtime/src/event_router.cpp`: `apply_battle_overkill` forwards
  `player_busted`.
- `src/ps4_app/runtime_engine.cpp`: the Cheer `on_overkill_evaluated` handler
  passes `ctx.last_player_busted` to `apply_battle_overkill`.
- `tests/gameplay/test_main_game_session_results.cpp`: two new tests —
  `fix12_agent30_overkill_player_busted_gate_unit` (L3390: excess 10 safe vs
  busted predicate, hook reference, `VictoryCoinInput` 144 vs 84, multipliers
  336) and `fix12_agent30_overkill_player_busted_gate_session_bustboth`
  (L3441: BustBoth pays 68 not 123, trace `overkill=false`; safe-player
  `BustBartender` fam excess 11 control keeps `overkill=true` and pays 91).
- `tools/parity/fix12_agent30_overkill_gate_audit.py`: stdlib-only audit that
  checks the original exe sha256 + 10 byte anchors in both functions, 9
  candidate source wiring checks, and optionally runs
  `dg_gameplay_session_tests.exe` for the two tests.
- Evidence bundle `reports/evidence/fix12/agent-30/` (see below).

## Verification

Toolchain: Windows agent-30, g++ 14.2.0 (MinGW), cmake 3.31.6, ninja 1.13.2,
Python 3.12.10, capstone 5.0.7.

### A. Owner tree `af2ddd78` (fresh detached worktree/build)

Commands (all from `work/wt-a30-verify`, build dir
`work/build-a30-verify`, evidence `work/a30_verify_evidence`, copied under
`reports/evidence/fix12/agent-30/`):

- `cmake -S ... -B ... -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++`
  then `ninja -j 8` → 673/673 targets, 124 test binaries. (FFmpeg dev files not
  found → software FFmpeg hook not compiled, same as owner.)
- `ctest --test-dir ... -j 8` → **205/205 passed, 0 failed** (26.77 s).
- `dg_gameplay_session_tests.exe` → **Summary: 69/69 tests passed, 0 failed checks**.
- `python tools/parity/fix12_pin_consistency_audit.py --repo-root . --build-dir ...`
  → **PASS, pins: 40 checked, 0 stale/missing**, 10 advisory legacy literals
  (unchanged baseline). `--refresh` in a second clean worktree
  (`work/wt-a30-refresh`) → **idempotent, `git status` empty**.
- `python tools/parity/par03_boundary_audit.py --vectors analysis/parity/par03_boundary_vectors.json --harness .../dg_p16_agent5_scoring_conformance.exe`
  → `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`.
- `python tools/parity/par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir analysis/gameplay/extracted/data`
  → `checks=216 passed=216 failed=0 verdict=PASS` (exe_identity 5/5,
  fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31,
  source_of_truth 10/10).
- `python tools/parity/p20_trace_tool.py validate/check-golden` → PASS trace
  sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`,
  106,429 bytes, 770 records; `determinism` on committed + two fresh
  `dg_playthrough.exe` runs → `runs=3 identical=true`.
  `dg_playthrough` summary: body_records=768, session_entries=598,
  session_ticks=153, script_executions=56, script_commands_executed=974,
  script_faults=0, audio_cue_records=13, final_tick=2795, final_screen=load.
- `p20_agent31_acceptance.py run --runner-cmd ... --runs 2` → PASS, 2 runs
  identical, sha `a079ce1b...` ×2 (106,429 B).
- `p20_agent9_host_integration_check.py` → PASS checks=10 failed=[].
- `p20_agent47_scoring_flow_audit.py` → 79/79 checks PASS.
- `p20_agent35_acceptance_audit.py` → PASS.
- `p20_build_av_cue_table.py --check` → OK sha256
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`.
- `p20_agent21_reference_flow/run_reference_flow.py` → 818 records, 146,463 B,
  sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`,
  runs=2 deterministic, checks=63 passed.
- `python -m unittest discover -s tests/parity -p "test_*.py"` → **Ran 407
  tests in 802.886s, OK (skipped=4)**.

Result: owner's verification claims on `af2ddd78` are reproduced.

### B. Fixed helper tree (`repo` + `work/build-a30-fix`)

- Fresh Release Ninja build → 673 targets / 124 exes (warning-only build).
- `ctest --test-dir work/build-a30-fix -j 8` → **205/205 passed, 0 failed**
  (22.01 s); `dg_fix12_agent51_overkill_bridge_tests` included and passing.
- `dg_gameplay_session_tests.exe` → **71/71 passed, 0 failed checks**; both new
  tests `[ OK ]` (69 prior + 2 new).
- `python tools/parity/fix12_pin_consistency_audit.py --repo-root . --build-dir work/build-a30-fix`
  → **PASS, 40 pins, 0 stale**, trace pins byte-identical to `af2ddd78` (no
  `--refresh` needed).
- Mutation negative control (single file `scoring.cpp` reverted to hardcoded
  `byte_0x120 = 0`, new tests kept, rebuilt session target): exit code 1,
  **69/71 tests passed, 13 failed checks** — including
  `busted_reward.coins_before_multipliers == 84 (got 144 vs 84)`,
  `ctx.overkill_excess == 0 (got 11 vs 0)`,
  `rig.progress->coin() == 68 (got 123 vs 68)`, and the missing
  `overkill=false`/`base=68` trace lines. Restored `scoring.cpp` (sha256
  `D04E21CE1956E8E15718C8B1145972D9ABF698823FBBE7AADA536AAB2C6A70C8`),
  rebuilt → **71/71 passed, 0 failed checks**.
- `python tools/parity/fix12_agent30_overkill_gate_audit.py --repo-root . --session-tests work/build-a30-fix/bin/dg_gameplay_session_tests.exe`
  → `exe_sha256=9c657b78...5aa082`, original anchors 10/10 OK,
  `candidate_checks=9/9 pass`, `session_tests rc=0 71/71`, **verdict=PASS**.
  Same tool on `af2ddd78` (`--skip-exe`, negative control) → **FAIL, 1/9
  checks pass** with 8 expected errors (hardcoded status byte present, Cheer
  order, no `input.player_busted`, no tests).

### Evidence index — `reports/evidence/fix12/agent-30/`

- `orig_exe_is_fam_overkill.json`, `orig_exe_is_fam_overkill_disasm.txt` —
  original exe sha256, anchors/bytes, 59-instruction `IsFamOverkill` and
  80-instruction `CalcVictoryCoinReward` disassembly.
- `af2ddd78_*` — independent verification logs on the owner tree
  (`ctest_tail`, `session_tests`, `pin_audit(.json)`,
  `pin_refresh_idempotent`, `par03_boundary`, `par03_independent_exe_audit`,
  `p20_trace_validate`, `p20_check_golden`, `p20_determinism(.json)`,
  `agent31_acceptance`, `agent9_host_integration`,
  `agent47_scoring_flow(.json)`, `agent35_acceptance_tail`,
  `av_cue_table`, `reference_flow`, `ref_flow_evidence.json`,
  `run_parity_validate`, `unittest_parity_tail`, `playthrough_summary.json`).
- `fix_session_tests.txt`, `fix_ctest_tail.txt`, `fix_pin_audit.txt`,
  `fix_gate_audit.json`, `fix_mutation_negative_control.txt`, `fix.patch`,
  `gate_audit_on_af2ddd78_negative.txt`,
  `gate_audit_on_af2ddd78_negative.json`.

## Handoff / Next steps

- Owner agent-20: merge/cherry-pick `agent-30/help-fix12` (fix commit
  `22a02401`, report/evidence commit on top; branch parent `af2ddd78`) into
  `origin/agent-20/fix12`, then re-run `ctest` and
  `tools/parity/fix12_pin_consistency_audit.py` (expected PASS, 40 pins, 0
  stale; no pin refresh required) and finish `fix12` with `done`.
- If the owner prefers to leave the tests/tool out of the integration branch,
  the minimal production fix is the diff in
  `reports/evidence/fix12/agent-30/fix.patch` (scoring.h/.cpp,
  main_game_session.cpp, event_runtime condition providers/router,
  runtime_engine.cpp).
- Optional follow-up for any parity helper: add a `BustBoth` + Fam
  excess >= 10 row to the r15 scenario corpus so the committed trace pins
  exercise the player-busted suppression path end-to-end (currently only the
  focused session test covers it; the existing pins are unchanged and still
  valid).
- Residual blockers from `reports/tasks/fix12.md` remain open as documented;
  this helper branch makes no live-runtime or PS4 hardware claim.
