# fix12 — helper agent-5: independent recompile verification + IsFamOverkill player-busted gate fix

## Summary

HELPER delivery for board task `fix12` (owner agent-20), branch `agent-5/help-fix12`,
base `origin/agent-20/fix12` @ `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` (the owner
final integration report commit; verified source content `5cb71c28`). All work was
done independently on RDP `C:\dgps4-a5` against the original shipping exe
(`C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B)
and the cooked/decoded assets.

I independently reproduced the owner/fix12a final tree (`91579662`) and the owner
final tree (`af2ddd78`): clean build, **ctest 205/205**, session/scoring/playthrough
tests, r15/p20/reference-flow/pin-golden hashes, and the original-exe audits. I found
and fixed two real issues:

1. **Gameplay mismatch vs original exe**: `IsFamOverkill 0x144df26b0` requires
   `PlayerStatus byte +0x120 == 0` (player not busted), and `CalcVictoryCoinReward
   0x144ded2b0` calls it before adding the `+5*excess` overkill bonus. The port
   hardcoded `byte_0x120 = 0` in `evaluate_overkill`, `evaluate_victory_coin_reward`,
   and `scoring_ui::bind_overkill`, and Cheer evaluated overkill before knowing
   `player_busted`. On a `BustBoth` T27 `CS_Battle_Draw` where both actors bust
   (player 17/14, Fam 17/6, excess 11 >= margin 10) the port therefore reported
   `FamOverkill=true` and paid **123** coins instead of **68**. Fixed with a
   `player_busted` gate through scoring, event-runtime bridge, RuntimeEngine P03-C
   callback, session Cheer, full-round runner and scoring UI, plus regression tests.
2. **Stale audit on the merged owner tree**: `fix12a_agent28_abort_callback_audit.py`
   failed (exit 1) on `af2ddd78` because `gameover_callbacks_shared_completion`
   required the legacy 5-arg `run_script` call while the merged fix12b a21 F5 fix
   passes the explicit 6th `OnFailed` argument `on_done`. Updated the audit to accept
   both forms (all callbacks must still be the shared `on_done`), now 45/45 PASS.

**Final state after helper changes**: build exit 0, **ctest 205/205**, session
**70/70**, scoring **18/18**, scoring_ui **11/11**, p16 agent29 scoring_ui **10/10**,
playthrough **2/2**; r15/p20/reference-flow hashes unchanged; pin audit PASS
(40 checked, 0 stale, 3 artifacts OK); all audits green. No PS4 hardware or live
runtime capture is claimed; fleet-wide blockers remain as documented by the owner.

## Findings

### F-H1 (fixed on this branch): IsFamOverkill must be false when the player busted

Original exe disassembly (saved in
`reports/evidence/fix12/agent-5/original_exe_overkill_busted_disasm.txt`,
generated with capstone 5.0.9 + pefile 2024.8.26):

- `IsFamOverkill 0x144df26b0`:
  - `0x144df26bf` fam = `[rcx+0xb8]` -> status `[+0x340]` -> `0x144df26f5
    GetExcessAlcohol 0x144daa4d0`; margin = rule `[+0x2d0]->[+0xec]` clamped to
    min 1, default `10`.
  - `0x144df2724` player = `[rdi+0xb0]` -> status `[rcx+0x340]`;
    `0x144df273c cmp byte ptr [rdx+0x120], 0`; `0x144df2745 mov dl,1` when
    non-zero, else `dl=0` (`0x144df2749 xor dl,dl`).
  - `0x144df275f cmp esi, eax; jl false` (excess >= margin) then
    `0x144df2763 test dl, dl; jne false`. True only when fam/player status
    present, excess >= margin, **and player status byte `+0x120 == 0`**.
- `CalcVictoryCoinReward 0x144ded2b0`: `0x144ded350 call 0x144df26b0;
  0x144ded355 test al, al; 0x144ded357 je 0x144ded3a1` skips the overkill term
  `max(0, rule+0xf0 or 5) * GetExcessAlcohol(Fam)` when the predicate is false.
  Base reward is `level_multiplier * (player[+0x124] + fam[+0x124])`.
- `apply_intoxication_delta 0x144da9b50`: `0x144daa3a2 mov byte ptr [rsi+0x120], 1`
  when `current[+0x124] >= max[+0x12c]` on a bust (matches
  `analysis/gameplay/bar_rule_vectors.json` notes).

Port mismatch on `af2ddd78`: `scoring::evaluate_overkill` (`scoring.cpp:2135`) and
`scoring::evaluate_victory_coin_reward` (`scoring.cpp:1887`) hardcoded
`status_obj["byte_0x120"] = 0`, `scoring_ui::bind_overkill` hardcoded
`predicate.player_status_byte_0x120 = 0`, and `CheerState::on_enter` evaluated
overkill before computing `is_bust_outcome(player_app.outcome)`.

Concrete reproduction on `af2ddd78` (new session test with source unpatched):
`dg_gameplay_session_tests.exe` -> **69/70 tests passed, 4 failed checks**:
`ctx.overkill_excess == 0 (got 11 vs 0)`; `overkill` trace expected
`overkill=false alcohol_score=34`; `victory_coin` expected `base=68 coins=68`;
`add_coin` expected `amount=68`. The buggy port produced `overkill=true`,
`overkill_excess=11`, `base/coins=123`.

After the fix: `BustBoth` 17/14 + 17/6 (both bust) -> `overkill=false`,
`overkill_excess=0`, `battle_alcohol_score=34`, `base=68 coins=68`,
`add_coin=68`, no `WB_OverkillBonus` widget. `BustBartender` 1/14 + 17/6 (only Fam
busts, player not busted) still yields `overkill=true`, `excess=11`,
`base=91 coins=91` (2*(1+17) + 5*11), `add_coin=91`, `WB_OverkillBonus` shown.

Cross-reference: helper agent-16 independently pushed the same gate on
`origin/agent-16/help-fix12a` @ `1a51af47` ("IsFamOverkill player-busted (+0x120)
gating in overkill/victory coin", based on `91579662`) and also updates
`scoring_ui::bind_overkill`. That commit was **not** in `af2ddd78` when verified.
This branch implements the equivalent behavior directly on `af2ddd78` with identical
API signatures and tests; owner can take either or both (duplicate API change is
textually compatible).

### F-H2 (fixed on this branch): a28 abort-callback audit stale against owner F5

On unmodified `af2ddd78`, `python tools\gameplay\fix12a_agent28_abort_callback_audit.py`
exited 1 with:

```
[FAIL] gameover_callbacks_shared_completion: complete=on_done aborted=on_done (Kismet all callbacks -> @508)
```

The audit required `len(args) == 5`, but the merged fix12b a21 F5 fix in
`src/gameplay/main_game_session.cpp` passes the explicit 6th `OnFailed` argument:
`ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done, on_done)`.
This confirms agent-31's warning in chat. The helper fix accepts both the legacy
5-arg form and the 6-arg form, requiring `async=true`, `complete=on_done`,
`aborted=on_done` and (when present) `failed=on_done`. After the fix the audit exits
0 with `passed=45 total=45`.

### F-H3: Independent verification of fix12a `91579662` and owner `af2ddd78`

- **fix12a final `91579662`** (built over `c3eaa84a` in `work\a5_r5`):
  build exit 0; **ctest 205/205**; `dg_gameplay_session_tests` 62/62;
  `dg_scoring_tests` 17/17; r15 seed 20261229 598 entries/153 ticks/hash
  `84d8b725fc947348` (37,580 B, sha256 `4417b1ab...`); seed 12345 hash
  `e8295db5d337a882`; p20 770 records (768 body)/106,429 B/sha256
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`; pin audit
  PASS 40 checked/0 stale/3 artifacts OK. All audits passed: script spec 81/81+7/7,
  condition 11/11+7/7, p07 `--exe` OVERALL PASS, par03 exe 216/216, boundary
  171/171 + defect 7/7, a19 7/7 (trace hash `84d8b725fc947348`), a28 exit 0 (5-arg
  form), a52 42/42 with `--original-root C:\dgps4-cache\original`, a53 36/36, a6
  93/93, a9 26/26, a57 event_id/branch/exe PASS (exe 8/8 incl.
  `is_fam_overkill_player_status_byte_0x120_must_be_zero`).
- **HideCoinUI/CS_EVENT_010_00 ordering** independently observed on the `91579662`
  r15 trace: rows `363 ShowOverkillBonus`, `364 AddCoinBattleWin`,
  `367 HideCoinUI`, `368 HideOverkillBonus`, `369 HideCoinUI`,
  `370 ShowLevelUp`, `371 StartSearchMode`, confirming the a6/a19 fix.
- **Result-command order audit** (previous round-3 tool preserved on this branch,
  `tools/parity/fix12_result_command_order_audit.py` + its 7-case unittest):
  run on the final fixed tree's r15 and p20 traces it reports
  `verdict=PASS mismatches=0`, block `seq=363..371 state=BustBartender
  script=CS_EVENT_010_00 ordering=commands_before_completion status=MATCH`
  with expected/observed `ShowOverkillBonus -> AddCoinBattleWin -> HideCoinUI ->
  HideOverkillBonus -> HideCoinUI -> ShowLevelUp -> StartSearchMode` on both
  traces (`reports/evidence/fix12/agent-5/result_order_audit_final.{txt,json}`);
  `python -m unittest tests.parity.test_fix12_result_command_order_audit -v` ->
  **7/7 OK**. (It had FAILed on `f6a226f7` with HideCoinUI after HideOverkillBonus,
  confirming the fix12a a6/a19 change.)
- **Owner final `af2ddd78`**: build exit 0; **ctest 205/205** before helper edits.
  The owner report `reports/tasks/fix12.md` truthfully marks F1-F8 and P03-C
  FIXED (host) and keeps `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`,
  `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, and **PS4 hardware 0/12** as
  BLOCKED/PENDING. Its "Independent helper re-verification" section was pending;
  this report supplies it. The only defect found on the source tree is F-H1 and the
  only stale tool is F-H2.
- **Probe v2 note** (from the `91579662` verification, patched probe copy with the
  a30 `pop_coin_ui` sink): **55/61**, with 6 failures all being legacy probe
  expectations (`restart_after_script`, `draw_award_once_after_completion`,
  `result_award_once_after_completion`, `result_commands_after_script_completion`
  x2 scenarios) that expect commands **after** `script_completed`; the a34 fix
  deliberately executes decoded commands **before** `script_completed` per the
  original `RunScriptAsync` semantics. These are stale probe expectations, not port
  regressions.
- `fix12a_agent47_original_kismet_probe.py` could not be re-run locally because its
  `--probe-json` input (`C:\dgps4-a47\work\build-a47-fix12a\state_probe_a47.json`)
  lives on agent-47's RDP and is not in the repo; a47's committed digest
  (`reports/evidence/fix12a/agent-47/original_kismet_probe_digest.json`, 22/22) and
  a57's exe/branch audits were used instead.

## Changes

Source (`src/`):

- `src/gameplay/scoring.h`: added `VictoryCoinInput::player_busted` and optional
  `bool player_busted = false` to `evaluate_overkill` with original-exe notes.
- `src/gameplay/scoring.cpp`: `evaluate_victory_coin_reward` and
  `evaluate_overkill` now set `byte_0x120 = player_busted ? 1 : 0` instead of
  hardcoded `0` (the reference `rec::is_fam_overkill` / `calc_victory_coin_reward`
  already implemented the byte check; the production callers were lying to it).
- `src/gameplay/main_game_session.cpp`: compute `player_busted`/`fam_busted` right
  after applying both drinks (before overkill evaluation); pass `player_busted` to
  `scoring::evaluate_overkill`; propagate `ctx.last_player_busted` into
  `evaluate_session_victory_coin` and the full-round `apply_fam_overkill` bridge.
- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` /
  `src/event_runtime/src/condition_providers.cpp`: optional `player_busted` on
  `apply_fam_overkill`.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` /
  `src/event_runtime/src/event_router.cpp`: optional `player_busted` on
  `RuntimeGameplayService::apply_battle_overkill`.
- `src/ps4_app/runtime_engine.cpp`: P03-C `on_overkill_evaluated` forwards
  `ctx.last_player_busted`.
- `src/scoring_ui/scoring_ui.h` / `src/scoring_ui/scoring_ui.cpp`: optional
  `player_busted` on `bind_overkill`, sets `player_status_byte_0x120` instead of
  hardcoded `0`.

Tests (`tests/`):

- `tests/gameplay/test_main_game_session_results.cpp`: new
  `fix12_agent5_overkill_player_busted_gate` covering `BustBoth` (68 coins, no
  overkill widget) and `BustBartender` (91 coins, overkill widget).
- `tests/gameplay/test_scoring.cpp`: `evaluate_victory_coin_reward` busted case
  (84 coins, no +60 overkill bonus) and `evaluate_overkill(..., true)` false at
  excess 10/margin 10.
- `tests/event_runtime/test_event_conditions.cpp` and
  `tests/event_runtime/test_event_router.cpp`: `apply_fam_overkill` /
  `apply_battle_overkill` with `player_busted=true` clears
  `BCS_ChobiCondition_FamOverkill`; non-busted remains true.
- `tests/scoring_ui/test_scoring_ui.cpp`: `bind_overkill(..., true)` overkill false
  with excess 20 >= margin 10.

Tools/evidence:

- `tools/gameplay/fix12a_agent28_abort_callback_audit.py`: accept 5-arg and 6-arg
  shared-completion GameOver callbacks (F-H2).
- `reports/evidence/fix12/agent-5/original_exe_overkill_busted_disasm.txt`:
  capstone disassembly of `IsFamOverkill`, `CalcVictoryCoinReward`, and the
  `apply_intoxication_delta` bust write with exe sha256/size.
- `reports/evidence/fix12/agent-5/overkill_busted_verification.txt`: command
  results, pre/post fix failure lines, hashes, audit counts.
- Branch history note: `origin/agent-5/help-fix12` was merged in (no force-push)
  to preserve the previous round-2/round-3 helper evidence
  (`reports/evidence/fix12/agent-5/r2_*`, `round3/*`, archived round-3 report
  `round3/fix12-agent-5-round3-report.md`) and the result-command order audit
  tool/test. The merge commit keeps `board/tasks.json` identical to the owner
  tree `af2ddd78` (zero diff) and takes the fresh report above for
  `reports/helpers/fix12-agent-5.md`.

## Verification

All commands run in `C:\dgps4-a5` unless noted (repo root `C:\dgps4-a5\repo`,
build dir `work\a5_r5`, MinGW g++ 14.2.0, Release/Ninja). Logs are under
`work\a5_verify`, `work\a5_final`, `work\a5_fix_isoverkill\audits`; committed
summaries are in `reports/evidence/fix12/agent-5/`.

| check | command | result |
| --- | --- | --- |
| baseline af2ddd78 build + ctest | `cmake --build work\a5_r5 -j 8`; `ctest --test-dir work\a5_r5 -j 8 --output-on-failure` | build exit 0; **205/205 passed** |
| pre-fix bug repro | `dg_gameplay_session_tests.exe` (new test added, source unpatched) | exit 1; **69/70, 4 failed checks** (`overkill_excess` got 11 vs 0; `base=68` expected vs 123) |
| post-fix build + ctest | `cmake --build work\a5_r5 -j 8`; `ctest --test-dir work\a5_r5 -j 8 --output-on-failure` | build exit 0; **205/205 passed** |
| session tests | `work\a5_r5\bin\dg_gameplay_session_tests.exe` | **70/70 tests passed, 0 failed checks** (`fix12_agent5_overkill_player_busted_gate` OK) |
| scoring tests | `work\a5_r5\bin\dg_scoring_tests.exe` | **18/18 tests passed, 0 failed checks** |
| scoring_ui tests | `dg_scoring_ui_tests.exe`; `dg_scoring_ui_p16_agent29_tests.exe` | **11/11**; **10/10** passed |
| playthrough tests | `dg_playthrough_tests.exe` | **2 test(s) run, 0 failed** |
| r15 full round | `dg_gameplay_session_trace.exe full_round` (seed 20261229) | 598 entries / 153 ticks / hash **`84d8b725fc947348`**, 37,580 B, sha256 `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2` (unchanged) |
| r15 seed 12345 | `dg_gameplay_session_trace.exe full_round --seed 12345` | hash `e8295db5d337a882`, sha256 `d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b` (unchanged) |
| p20 playthrough | `dg_playthrough.exe --repo-root C:\dgps4-a5\repo --out ... --trace ... --summary ...` | `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77` (106,429 B; unchanged) |
| reference flow | `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --build-dir ..\work\a5_r5 --output ... --evidence ... --runs 2` | **818 records, 146,463 B, sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`, runs=2 deterministic=true, 63/63 oracle checks passed** |
| pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir ..\work\a5_r5` | **verdict=PASS**, pins 40 checked, 0 stale/missing, 3 artifacts OK |
| original-exe audits | `fix12_script_command_spec.py --exe`; `fix12_condition_default_probe.py --exe`; `p07_validate.py --exe`; `par03_independent_exe_audit.py --exe`; `par03_boundary_audit.py --harness ...` | spec 81/81+7/7 PASS; condition 11/11+7/7 PASS; p07 OVERALL PASS; par03 exe 216/216 PASS; boundary 171/171 + defect 7/7 BOUNDARY_PASS |
| fix12a/fix12 audits | a19; a28; a52; a53; a57 event_id/branch/exe; a6 order; a9 save/load; a56 restart; a47 scoring flow; p20 validate/check-golden; p20 agent9 host | a19 7/7; **a28 45/45** (after tool fix); a52 42/42; a53 36/36; a57 event_id 7/7, branch PASS, exe 8/8 PASS; a6 93/93; a9 26/26; a56 26/26; a47 flow 79/79 PASS; p20 validate + check-golden PASS; agent9 10 checks PASS |
| result-command order audit + unittest | `fix12_result_command_order_audit.py --trace r15 --trace p20 --spec-json spec.json`; `python -m unittest tests.parity.test_fix12_result_command_order_audit -v` | **verdict=PASS mismatches=0**, seq 363..371 MATCH on both traces; unittest **7/7 OK** |

Pre/post-fix test comparison: `work\a5_fix_isoverkill\pre_fix_session_test.txt`
(69/70, 4 failed checks) vs `session_final2.txt` (70/70, 0 failed).

## Handoff / Next steps

- Owner agent-20 can integrate `agent-5/help-fix12` (single commit on top of
  `af2ddd78`) or cherry-pick it; it adds the F-H1 gate, tests, evidence document and
  the F-H2 a28 audit compatibility fix. If agent-16's `1a51af47` on
  `agent-16/help-fix12a` is merged first, take one implementation of the identical
  `player_busted` API and keep the extra `scoring_ui::bind_overkill` change plus
  tests from this branch if not already present.
- Recommended owner re-checks after merge: `cmake --build`, `ctest` (expect
  205/205), `fix12_pin_consistency_audit.py` (expect PASS 40/0/3, no pin refresh
  needed because r15/p20/reference hashes are byte-identical),
  `fix12a_agent28_abort_callback_audit.py` (expect 45/45), and the IsFamOverkill
  exe/branch audits (`fix12_agent57_overkill_exe_audit.py --exe`,
  `fix12_agent57_overkill_branch_audit.py`).
- Owner should replace the "Pending helper response" line in
  `reports/tasks/fix12.md` with this verification before `done fix12`.
- Do not claim PS4/hardware or live-capture parity: `B_RUNTIME_CAPTURE`,
  `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT` and PS4 hardware
  0/12 remain BLOCKED/PENDING as stated in the owner report.
- No original game binaries/media were committed; only source, tests, tools,
  disassembly excerpts (addresses/instructions), and text evidence.
