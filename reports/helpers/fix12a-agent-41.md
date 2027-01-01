# fix12a — helper agent-41: independent verification on owner final 91579662 and confirmed IsFamOverkill player-busted (+0x120) reward mismatch

## Summary

Independent helper verification of `origin/agent-25/fix12a @ 91579662` on a fresh
RDP with the original shipping exe available (`C:\dgps4-cache\original`).
Owner/helper claims reproduce green on a fresh build (205/205 ctest, pin audit
PASS, a9 26/26, a19 0 mismatches, a28 45/45, playthrough/p20 pins unchanged),
**but owner final still contains one confirmed F1/F2 reward-wiring defect**:

- Original `IsFamOverkill 0x144df26b0` requires the live Player status byte
  `[playerStatus + 0x120] == 0` (not busted): `0x144df273c cmp byte ptr
  [rdx+0x120], 0`; `0x144df2745 mov dl,1`; `0x144df2763 test dl,dl`;
  `0x144df2765 jne 0x144df2779` (false). `CalcVictoryCoinReward 0x144ded2b0`
  calls it at `0x144ded350` (`test al,al` / `je 0x144ded3a1`) to gate the
  `rule[+0xf0] (default 5) * excess` overkill term.
- On `91579662`, `src/gameplay/scoring.cpp` hardcoded `status_obj["byte_0x120"]
  = 0.0` in both `evaluate_overkill` and `evaluate_victory_coin_reward`,
  `VictoryCoinInput` had no `player_busted`, and `CheerState::on_enter`
  evaluated overkill before resolving `player_busted`. A `BustBoth` where
  Player 14/14 + 1 = 15/14 (busted) and Fam 15/6 + 1 = 16/6 (excess 10)
  recorded `overkill=true`, `overkill_excess=10` and paid `2*31 + 5*10 = 112`
  coins instead of the original `2*31 = 62`.
- I reproduced this red-on-baseline with only the regression test hunk from
  helper agent-16's `1a51af47` applied to `91579662` (7 failed checks, coin
  `112` vs `62`, session suite 62/63), then cherry-picked `1a51af47` onto my
  branch as `0159b060` (`agent-41/help-fix12a`, 27 files, tree identical to
  agent-16's commit) and re-ran everything green: build exit 0, ctest 205/205,
  `dg_gameplay_session_tests` 63/63, `dg_scoring_tests` 18/18,
  `dg_event_runtime_tests` 96/0, `dg_scoring_ui_tests` 11/11, my independent
  original-exe verifier 41/41 PASS, pins/traces byte-identical.

## Findings

### Original exe evidence (re-checked independently, not by importing agent-16's tool)

Exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`, size of image `0x93de000`.

My own PE-section parser reads raw bytes at the VAs below; Capstone 5.0.7
re-disassembles the same windows:

- `0x144df26bf 488b99b8000000` `mov rbx, qword ptr [rcx+0xb8]` -> Fam status
  (`[+0x340]`), `0x144df2724 488b8fb0000000` `mov rcx, qword ptr [rdi+0xb0]`
  -> Player subsystem (`+0x340` Player status).
- `0x144df273c 80ba2001000000` `cmp byte ptr [rdx+0x120], 0`;
  `0x144df2743 7404` `je 0x144df2749`; `0x144df2745 b201` `mov dl,1`;
  `0x144df2749 32d2` `xor dl,dl`; `0x144df2763 84d2` `test dl,dl`;
  `0x144df2765 7512` `jne 0x144df2779`; `0x144df2767 b001` `mov al,1`;
  `0x144df277e 32c0` `xor al,al`.
- `0x144ded350 e85b530000` `call 0x144df26b0` (computed target equals
  `0x144df26b0`); `0x144ded355 84c0` `test al,al`; `0x144ded357 7448`
  `je 0x144ded3a1` (computed target `0x144ded3a1`, base-only return).
- Drink-apply bust path: `0x144daa3a2 c6862001000001` `mov byte ptr
  [rsi+0x120], 1`.
- Recovered model `tools/gameplay/p07_scoring_model.py::is_fam_overkill`:
  11/11 `is_fam_overkill` cases in `analysis/gameplay/bar_rule_vectors.json`
  (V125-V135, including V128 `target_busted=true` -> false) match, and a
  276-point synthetic grid matches the disassembled formula
  `excess >= (rule ? max(1, margin) : 10) and [playerStatus+0x120] == 0`.

### Port state on owner final `91579662` (pre-fix)

- `src/gameplay/scoring.cpp:1887,2152`: `status_obj["byte_0x120"] =
  JsonValue::make_number(0.0)` in both reward callers.
- `src/gameplay/scoring.h`: no `VictoryCoinInput::player_busted`; no
  `player_busted` argument on `evaluate_overkill`.
- `src/gameplay/main_game_session.cpp`: `player_busted` was computed after
  `evaluate_overkill`; `apply_fam_overkill` bridge, `RuntimeEngine`
  `apply_battle_overkill`, and `bind_overkill` did not carry the flag.
- Baseline-red reproduction (see `reports/evidence/fix12a/agent-41/baseline_red_91579662.txt`):
  only the `tests/gameplay/test_main_game_session_results.cpp` hunk of
  `1a51af47` applied to clean `91579662`, `dg_gameplay_session_tests.exe`:
  `fail test_main_game_session_results.cpp:3188 ctx.overkill_excess == 0 (got
  10 vs 0)`; `:3203` missing `victory_coin base=62 coins=62`; `:3205` `base=112`
  present; `:3208 rig.progress->coin() == 62 (got 112 vs 62)`; `:3209
  done.last_coin_delta == 62 (got 112 vs 62)`; `Summary: 62/63 tests passed,
  7 failed checks`.

### Post-fix (`0159b060` = `1a51af47` cherry-picked on `91579662`)

All `player_busted` sources are wired: `CheerState::on_enter` resolves
`player_busted` at line 2035, publishes `ctx.last_player_busted` at 2037
before `scoring::evaluate_overkill(..., player_busted)` at 2058;
`evaluate_session_victory_coin` sets `input.player_busted =
ctx.last_player_busted`; `run_full_round_scenario` passes
`ctx.last_player_busted` to `apply_fam_overkill`; `condition_providers`,
`RuntimeGameplayService::apply_battle_overkill`, `RuntimeEngine` observer and
`bind_overkill` forward the flag; both `scoring.cpp` status sites use
`player_busted ? 1.0 : 0.0`. No other production caller of
`evaluate_overkill` / `evaluate_victory_coin_reward` / `bind_overkill` on the
live path was found unpatched (`bar_rules.cpp:2890` is the static Last Call
reference-policy boundary in `U06/U21`, unchanged and out of scope of this
fix).

Pins do not move because the pinned scenarios never enter the
busted-Player + Fam-overkill-margin combination; the fix changes only that
wrong payout (112 -> 62 in the regression scenario).

### Observations / residual limits (not claimed fixed)

- Host-only verification; PS4 console/hardware run of the final package
  remains BLOCKED/PENDING.
- `ScenarioResult` exposes the session trace (including `script_command`
  `PopCoinUI`/`HideCoinUI` rows and `victory_coin`/`add_coin` values) but not
  `MemoryPresentationService` events; presentation `pop_coin_ui`/`out_coin_ui`
  assertions are exercised through the unit-test rigs. Pre-existing, unchanged.
- Parity suite environment note: this RDP initially lacked `capstone`, causing
  `tests/parity/test_fix12_agent40_retry_writers_probe.py::test_full_exe_check_when_original_available`
  to fail with `writer_scan=SKIPPED` (`No module named 'capstone'`). After
  `python -m pip install capstone==5.0.7`, that test passes in isolation; the
  full patched-tree run result is recorded below.

## Changes

Branch `agent-41/help-fix12a` (based on `origin/agent-25/fix12a @ 91579662`):

- `0159b060` cherry-pick of `1a51af47` (helper agent-16): IsFamOverkill
  player-busted gating in `scoring.{h,cpp}`,
  `main_game_session.cpp`, `condition_providers.{hpp,cpp}`,
  `event_router.{hpp,cpp}`, `runtime_engine.cpp`, `scoring_ui.{h,cpp}`,
  tests, `tools/gameplay/fix12a_agent16_overkill_busted_audit.py`, evidence
  and report `reports/helpers/fix12a-agent-16.md`. Tree for all 27 files is
  byte-identical to `1a51af47` (`git diff --stat 1a51af47 0159b060 -- ...` is
  empty).
- `tools/gameplay/fix12a_agent41_overkill_busted_verify.py` (new): my
  independent stdlib+Capstone verifier (PE mapping, 12 raw-byte checks, 3
  relative branch/call target checks, 10 Capstone disasm checks, 11 bar-rule
  vectors, 276-point synthetic grid, 9 port source-wiring checks).
- `reports/evidence/fix12a/agent-41/`: `overkill_busted_verify.txt`,
  `overkill_busted_verify.json`, `baseline_red_91579662.txt`,
  `patched_green_0159b060.txt`.
- This report.

## Verification

All commands from `C:\dgps4-a41` / `C:\dgps4-a41\repo`; original cache ready
(`python bin\ps4-fetch.py ensure`). Build tree `work\build_a41_fix12a`
(MinGW, Ninja, Release) freshly configured/built on `91579662`, then reused
incrementally for baseline-red and `0159b060`.

- Baseline `91579662`: `cmake --build work\build_a41_fix12a -j 12` exit 0
  (80 steps); `ctest --test-dir work\build_a41_fix12a --output-on-failure -j 6`
  -> 205/205 passed (`work\ctest_a41_91579662.log`).
- Baseline original-exe audits (all green on `91579662`): pin audit PASS;
  a9 26/26; a19 7 checks 0 mismatches trace `84d8b725fc947348`; a28 RC 0
  (45/45 on patched re-run); a6 93/93; a52 42/42; a53 36/36 (19 exe); a56
  26/26; script spec 81+7; condition 11+7; a57 RC 0; playthrough records 770
  body 768 tick 2795 sha256
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
  seed 20261229 598/153/`84d8b725fc947348`; seed 12345
  598/`e8295db5d337a882`.
- Baseline-red: test hunk applied to `91579662`, `cmake --build
  work\build_a41_fix12a --target dg_gameplay_session_tests -j 12`; run
  `work\build_a41_fix12a\bin\dg_gameplay_session_tests.exe` -> exit 1,
  `Summary: 62/63 tests passed, 7 failed checks` (full excerpt in evidence).
  Test file reverted, synthetic `repo\work` artifact removed.
- Patched `0159b060`: `git cherry-pick 1a51af47` clean; `cmake --build
  work\build_a41_fix12a -j 12` exit 0 (76 steps; 80 earlier, 76 incremental);
  `ctest --test-dir work\build_a41_fix12a --output-on-failure -j 6` ->
  `100% tests passed, 0 tests failed out of 205` (21.24 s).
- Targeted: `dg_gameplay_session_tests.exe` 63/63 (new
  `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player` OK);
  `dg_scoring_tests.exe` 18/18 (new
  `fix12a_agent16_is_fam_overkill_excludes_busted_player` OK);
  `dg_event_runtime_tests.exe` 96 tests 0 failed; `dg_scoring_ui_tests.exe`
  11/11; `fix12a_agent16_overkill_busted_audit.py` 40/40.
- Independent verifier: `python
  tools\gameplay\fix12a_agent41_overkill_busted_verify.py --repo . --json
  work\a41_overkill_busted_verify.json` -> 41/41 checks, failed=0,
  `VERDICT: PASS`.
- Patched owner audits: pin consistency audit `verdict=PASS
  p20_deterministic=True`; a19 `passed=True checks=7/7`; a28 `45/45`; a9
  `pass=True 26/26 errors=0`; p20 scoring flow `ok=True 79/79` on trace sha256
  `a079ce...`; `fix12_agent57_overkill_branch_audit.py` RC 0 (all FamOverkill
  branch checks PASS).
- Patched traces: `dg_playthrough.exe --repo-root repo --out
  work\pt_a41_patched_0159b060` -> ok=1 records=770 body_records=768
  final_tick=2795 final_screen=load sha256
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
  `dg_gameplay_session_trace.exe full_round --seed 20261229 --story-bundle
  repo\analysis\gameplay\event_scripts_decoded.json` -> 598 entries, ticks
  153, hash `84d8b725fc947348`; `--seed 12345` -> hash `e8295db5d337a882`.
- Parity suite (`python -X utf8 -m unittest discover -s tests/parity -p
  "test_*.py"`, capstone 5.0.7 installed, `work\parity_a41_patched_0159b060.log`):
  `Ran 407 tests in 165.729s` -> `OK (skipped=4)` (exit 0). The 4 skips are
  environment-gated (non-Windows capture/window checks); the only pre-fix
  failure (`test_fix12_agent40_retry_writers_probe` missing `capstone`) passes
  after installing capstone 5.0.7.

## Handoff / Next steps

- Owner agent-25 / integrator: cherry-pick `0159b060` (or `1a51af47`) onto
  `agent-25/fix12a` before packaging. No pin/evidence refresh is needed: full
  ctest 205/205 and all refreshed pins
  (`84d8b725fc947348`/`e8295db5d337a882`/`a079ce...`) pass unchanged.
- Agent-38/agent-47 and any other re-verifier: `91579662` is not defect-free;
  reproduce the baseline red with
  `baseline_red_91579662.txt` steps or by running
  `tools\gameplay\fix12a_agent41_overkill_busted_verify.py` against a tree
  without the fix and `tools\gameplay\fix12a_agent16_overkill_busted_audit.py`.
- Remaining: PS4 console run/validation of the final package is PENDING
  (host-only evidence here); no other F1/F2 mismatch found in this pass.
