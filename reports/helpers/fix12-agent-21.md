# fix12 — helper agent-21: independent final-tree verification + IsFamOverkill player-busted (+0x120) parity fix

Branch: `agent-21/help-fix12` (based on owner final head
`af2ddd78458ae5eb3d7feb75f4518c10e05eeb44`, `origin/agent-20/fix12`,
2027-01-01 11:18:05Z). No competing final tree is created; this branch adds one
reviewed surgical original-vs-port fix, regression tests and evidence on top of
the owner's final integration head. Evidence directory:
`reports/evidence/fix12/agent-21/` (README + logs + probe + original-exe
disassembly JSON).

## Summary

- Independently re-built and re-verified owner final head `af2ddd78` on a clean
  MinGW/Ninja Release build (`work\owner-fix12` -> `work\build-owner`): ctest
  205/205, pin-consistency audit PASS (40 pins, 0 stale/missing, 3 artifacts OK),
  p07 OVERALL PASS, script command spec PASS (81+7), condition default probe
  PASS (11+7), par03 boundary audit BOUNDARY_PASS (171/171 + 7/7 defect probes,
  open=0).
- Independently reproduced a **confirmed original-vs-port mismatch** on the
  owner final head: the original `IsFamOverkill` (`0x144df26b0`) returns false
  when the live player DrinkerStatus `byte[+0x120]` is set, but the port
  hardcoded `status_obj["byte_0x120"] = 0` in `evaluate_overkill` and
  `evaluate_victory_coin_reward` and evaluated Cheer overkill before computing
  `player_busted`. A BustBoth round (player busted, Fam excess >= margin) was
  therefore paid the `+OverkillCoinPerAlcohol(5) * excess` bonus the original
  does not pay (`base=123 coins=123` instead of `68`).
- Fixed the mismatch on `agent-21/help-fix12` with an additive, reviewed change:
  `VictoryCoinInput::player_busted`, `evaluate_overkill(..., bool player_busted)`,
  Cheer ordering that publishes `ctx.last_player_busted` before overkill,
  threading through `evaluate_session_victory_coin`, the P03-C bridge,
  `apply_fam_overkill`/`apply_battle_overkill`, `RuntimeEngine`, and
  `bind_overkill`; plus regression tests in six test files and a deterministic
  original-exe evidence extractor and probe.
- After the fix: ctest 205/205, probe 23/23 PASS, all pins and audits unchanged
  and green. Residual blockers from the owner report remain truthfully
  BLOCKED/PENDING and are not claimed as passes.

## Findings

### F1 (confirmed mismatch, FIXED): player-busted gate missing in overkill/coin path

Original executable evidence (`reports/evidence/fix12/agent-21/extract_overkill_exe_evidence.py`,
sha256 pinned `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 bytes, image base `0x140000000`; output
`original_exe_overkill_player_busted_evidence.json`, 13/13 checks PASS):

- `IsFamOverkill` `0x144df26b0`:
  - `0x144df26bf` fam `[rcx+0xb8]` -> `0x144df26d7` status `[rbx+0x340]`
  - `0x144df26f5` `call 0x144daa4d0` (`GetExcessAlcohol`)
  - `0x144df2701..0x144df271f` margin = rule `[+0x2d0]` ? `max(1, [rule+0xec])` : `10`
  - `0x144df2724` player `[rdi+0xb0]` -> `0x144df2730` status `[rcx+0x340]`
  - `0x144df273c` `cmp byte ptr [rdx + 0x120], 0`; `0x144df2743` `je`;
    `0x144df2745` `mov dl, 1`; `0x144df2749` `xor dl, dl`
  - `0x144df275f` `cmp esi, eax`; `0x144df2763` `test dl, dl`;
    `0x144df2765` `jne 0x144df2779` (return false); `0x144df2767` `mov al, 1`
- `CalcVictoryCoinReward` `0x144ded2b0`:
  - `base = level_multiplier (rule[+0x54] default 2) * (player_alcohol + fam_alcohol)`
  - `0x144ded350` `call 0x144df26b0` (`IsFamOverkill`)
  - `0x144ded355` `test al, al`; `0x144ded357` `je 0x144ded3a1` (skip bonus)
  - `0x144ded367` `call 0x144daa4d0`; `0x144ded386` default coin-per-alcohol `5`
    (rule `[+0xf0]` clamped >= 0); `0x144ded393..0x144ded397` `reward = base + per * excess`
- Direct `E8` callers of `0x144df26b0`: `0x144d2398e`, `0x144d9156e`,
  `0x144ded350` (`CalcVictoryCoinReward`), `0x144df7f66`.

Port state before the fix (owner final head `af2ddd78`):

- `src/gameplay/scoring.cpp:1887` and `:2152` hardcoded `byte_0x120 = 0`.
- `CheerState` in `src/gameplay/main_game_session.cpp` computed
  `player_busted`/`fam_busted` only *after* the overkill evaluation and
  `busted_select` record, and `evaluate_session_victory_coin` never passed the
  live busted flag.
- The event-runtime bridge `apply_fam_overkill`/`apply_battle_overkill` and
  `RuntimeEngine` had no player-busted parameter, and `bind_overkill`
  hardcoded `predicate.player_status_byte_0x120 = 0`.

Reproduction on the unmodified owner tree (`work\a21\overkill_bust_probe.exe`
linked against baseline `build-owner` libs; output saved in
`overkill_bust_probe_before_fix_output.txt`):

```
top=PlayDrinkToBoard
player=17/14 fam=17/6 last_bust_outcome=BustBoth
ctx.overkill_excess=11 battle_alcohol_score=34 last_coin_delta=123 progress_coin=123
TRACE t=1 overkill|Cheer|player=17/14 fam=17/6 excess=11 margin=10 overkill=true alcohol_score=34
TRACE t=1 busted_select|Cheer|isBustedPlayer=true isBustedBartender=true
TRACE t=1 victory_coin|BustBoth|base=123 coins=123 resolved=true unresolved=
TRACE t=1 add_coin|BustBoth|amount=123 coin=0->123
evaluate_overkill(20,10): excess=10 margin=10 overkill=1
rec calc byte0x120=0: overkill=1 reward=92 base=92
rec calc byte0x120=1: overkill=0 reward=42 base=42
```

The recovered exe model itself behaved per original bytes (status byte 1 ->
overkill=0, reward=42 = base only); only the shipped scoring wrapper/session
plumbing fed it a constant 0.

### F2 (cross-review, no action needed beyond adoption): agent-16 independent fix

`origin/agent-16/help-fix12a` @ `1a51af47` (11:23:37Z, based on fix12a slice
head `91579662`, 5 commits behind owner `af2ddd78`) implements the same
semantics: `VictoryCoinInput::player_busted`, status byte from the flag,
`evaluate_overkill(..., bool player_busted)`, Cheer order, event-runtime /
RuntimeEngine / `bind_overkill` propagation, plus its own tests and evidence.
Its `bind_overkill` parameter and router test were adopted into this branch;
its evidence remains on the older base. This branch carries the fix directly
on the owner final integration head so the owner can fast-forward/merge one
reviewed commit without rebasing slices.

### F3: owner final-head consistency observations

- `reports/tasks/fix12.md` records verified tree `628b8e40` / source `5cb71c28`
  while `origin/agent-20/fix12` head is `af2ddd78` ("fix12: final integration
  report..."), which contains `91579662` (fix12a slice) plus the report/pins.
  Host verification artifacts on `af2ddd78` reproduce the reported pins
  exactly (r15 598/153/`84d8b725fc947348`, p20 770 records/106429 B/sha256
  `a079ce1b...`), so the pins and claims hold on the actual head.
- Pin audit reports 10 advisory `LEGACY` literal matches in docs/tests/tool
  outside refreshed files (3a80607ffc002bcb, 571eb369dfbe3c52,
  4e4b5d9d06901372, 0d71289b94f44938, b4422c30...); they are non-blocking
  narrative/tool references and were unchanged by this fix.
- Owner fix12 had no `done/fix12` ref and `origin/agent-20/fix12` was still
  `af2ddd78` at the 11:32Z check before delivery; the helper branch is additive
  on that exact commit.

### F4: residuals truthfully still BLOCKED (from `reports/tasks/fix12.md`)

`B_RUNTIME_CAPTURE` (no live original/PS4 runtime capture), `B_BP_BYTECODE`
(full remaining K2/Blueprint bytecode cross-check), `B_RETRY_OPTION_BYTES`
(writer `+0x3f0` execution/capture), `B_SHOW_GROWTH_LEFT` (slot-84 thunk
undecoded), optional `Ending_02` `CS_EVENT_100_00` follow-up, and PS4
hardware/console verification 0/12 remain blocked/pending. None is claimed as
passed here; the fix is verified at host/static/recovered-exe level only.

## Changes

All changes are on `agent-21/help-fix12` on top of `af2ddd78`:

- `src/gameplay/scoring.h`: `VictoryCoinInput::player_busted = false`;
  `evaluate_overkill(..., const ScoringHooks& = ScoringHooks{}, bool player_busted = false)`.
- `src/gameplay/scoring.cpp`: both `status_obj["byte_0x120"]` assignments now
  use `input.player_busted` / `player_busted` (`1.0` if busted else `0.0`),
  with original-exe anchors in comments.
- `src/gameplay/main_game_session.cpp`: `CheerState` computes
  `player_busted`/`fam_busted` from `is_bust_outcome` before overkill, sets
  `ctx.last_player_busted`/`ctx.last_fam_busted` before evaluation, passes
  `player_busted` to `evaluate_overkill`, records `busted_select` with the same
  flags after `cheer_count` as before; `evaluate_session_victory_coin` sets
  `input.player_busted = ctx.last_player_busted`; P03-C bridge passes
  `ctx.last_player_busted` to `apply_fam_overkill`.
- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` +
  `src/event_runtime/src/condition_providers.cpp`: `apply_fam_overkill(...,
  const ScoringHooks& hooks = {}, bool player_busted = false)` forwards to
  `evaluate_overkill`.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` +
  `src/event_runtime/src/event_router.cpp`: `RuntimeGameplayService::apply_battle_overkill(...,
  const ScoringHooks& hooks = {}, bool player_busted = false)` forwards to
  `apply_fam_overkill`.
- `src/ps4_app/runtime_engine.cpp`: `on_overkill_evaluated` passes
  `ctx.last_player_busted` to `apply_battle_overkill`.
- `src/scoring_ui/scoring_ui.h` + `src/scoring_ui/scoring_ui.cpp`:
  `bind_overkill(..., const ScoringHooks& hooks = {}, bool player_busted = false)`
  sets `predicate.player_status_byte_0x120 = player_busted ? 1 : 0`.
- Regression tests:
  - `tests/gameplay/test_scoring.cpp`: `evaluate_overkill(24,14,{},true)` ->
    excess 10, overkill false, resolved; B45 shape `(20,10)` false busted /
    true safe; `VictoryCoinInput` 42/excess 12 -> 84 coins busted (not 144).
  - `tests/gameplay/test_main_game_session_results.cpp`: new
    `fix12_p86_bustboth_player_busted_suppresses_overkill_coin_bonus` drives
    organic BustBoth (player 8/14 + drink 40 -> 17/14, Fam 8/6 + drink 40 ->
    17/6, excess 11 >= margin 10): `overkill=false`, `overkill_excess=0`,
    `victory_coin base=68 coins=68`, `add_coin amount=68 coin=5->73`, coin 73,
    `last_coin_delta=68`; control BustBartender (player 1/14 safe, Fam 17/6)
    keeps `overkill=true`, `base=91 coins=91`, coin 5->96.
  - `tests/event_runtime/test_event_conditions.cpp`:
    `apply_fam_overkill(state,60,50,{},true)` false and condition false; false
    flag restores true.
  - `tests/event_runtime/test_event_router.cpp`:
    `apply_battle_overkill(60,50,{},true)` false, `(60,50,{},false)` true.
  - `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`:
    `apply_fam_overkill(runner.condition_state(),118,6,hooks,true)` false and
    `battle.fam_overkill=false`; default/false true.
  - `tests/scoring_ui/test_scoring_ui.cpp`: `bind_overkill(binder,120,100,{},true)`
    overkill false (excess 20).
- Evidence `reports/evidence/fix12/agent-21/`:
  `README.md`, `extract_overkill_exe_evidence.py`,
  `original_exe_overkill_player_busted_evidence.json`,
  `overkill_player_busted_probe.cpp`,
  `overkill_bust_probe_before_fix_output.txt`,
  `overkill_player_busted_probe_after_fix_output.txt`,
  `ctest_fixed_tree.txt`, `pin_consistency_after_fix.txt`,
  `p07_validate_after_fix.txt`, `script_command_spec_after_fix.txt`,
  `condition_default_probe_after_fix.txt`, `par03_boundary_after_fix.txt`.

## Verification

Environment: Windows x64 RDP `dgps4-a21`, MinGW64 `C:\mingw64\bin\c++.exe`,
CMake/Ninja Release, 4 logical CPUs, original exe at
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

Baseline owner final head `af2ddd78` (fresh incremental build of
`work\owner-fix12`, 91 steps):

- `ctest --output-on-failure -j 4` in `work\build-owner`: **205/205 passed**
  (21.55 s) before any helper edits.
- `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir
  C:\dgps4-a21\work\build-owner`: exit 0, `verdict=PASS`, `pins: 40 checked, 0
  stale/missing`, 3 artifacts OK, 10 advisory LEGACY literals; r15
  (20261229) 598 entries/153 ticks/`84d8b725fc947348`/sha256 `4417b1ab...ec2`;
  r15 (12345) 598/153/`e8295db5d337a882`/sha256 `d59f5e2c...a9b`; p20 770
  records/768 body/106429 B/sha256 `a079ce1b...f77`/final_tick 2795;
  counters session_entries=598, script_executions=56,
  script_commands_executed=974, audio_cue_records=13.
- `python tools\gameplay\p07_validate.py --exe`: OVERALL PASS (hashes 5/5,
  476/476 vectors, dossier 30/30, constants 111/111, exe 88/88 + 14/14).
- `python tools\parity\fix12_script_command_spec.py --repo . --exe <orig>`:
  PASS 81 script + 7 exe checks.
- `python tools\parity\fix12_condition_default_probe.py --repo . --exe <orig>`:
  exit 0 (propertyless 10; constructors 6/6; offline 11/11 + exe 7/7).
- `python tools\parity\par03_boundary_audit.py --harness
  build-owner\bin\dg_p16_agent5_scoring_conformance.exe`:
  `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`.

After the helper patch (sources copied into `work\owner-fix12`, incremental
build 56 steps + final 16-step rebuild):

- `ctest --output-on-failure -j 4` in `work\build-owner`: **205/205 passed**
  (21.70 s; full log `reports/evidence/fix12/agent-21/ctest_fixed_tree.txt`).
  Spot suites: `dg_gameplay_session_tests` 70/70, `dg_scoring_tests` 18/18,
  `dg_event_runtime_tests` 98 tests 0 failed, `dg_scoring_ui_tests` 11/11,
  `dg_fix12_agent51_overkill_bridge_tests` PASS. (First intermediate run had
  1 failure, `gameplay.session_controller`, because the new control
  expectation initially assumed player 2/14; corrected to the actual 1/14
  (+drink 10 from 0), base 91, and re-ran green.)
- Independent probe built with `g++ -O2 -std=c++20` against all
  `build-owner\lib\*.a` (`-Wl,--start-group ... -Wl,--end-group`):
  `overkill_player_busted_probe: 23/23 PASS, 0 FAIL`
  (`overkill_player_busted_probe_after_fix_output.txt`):
  - BustBoth: `player=17/14 fam=17/6 outcome=BustBoth excess=0 score=34
    coins=68 coin=73`; trace `overkill|Cheer|player=17/14 fam=17/6 excess=11
    margin=10 overkill=false alcohol_score=34`; `victory_coin|BustBoth|base=68
    coins=68 resolved=true`; `add_coin|BustBoth|amount=68 coin=5->73`.
  - Control BustBartender: `player=1/14 fam=17/6 excess=11 score=18 coins=91
    coin=96`; `overkill=true`; `victory_coin base=91 coins=91`.
  - `evaluate_overkill(20,10)` safe overkill=1 / busted overkill=0 with
    excess=10 margin=10; `VictoryCoinInput` 42/excess 12 safe=144 busted=84;
    recovered model score 21/excess 10 byte0x120=0 overkill=1 reward=94 /
    byte0x120=1 overkill=0 reward=44; bridge `apply_fam_overkill(118,6,...)`
    busted false / safe true.
- `extract_overkill_exe_evidence.py`: `verdict=PASS 13/13 checks, callers=4
  [0x144d2398e, 0x144d9156e, 0x144ded350, 0x144df7f66]`; JSON sha256
  `9ae78ac12f2062fa6666076b43befc59a0f2920db73284d2893ad3d0bbac13f7`.
- `fix12_pin_consistency_audit.py --repo-root . --build-dir ...`: exit 0,
  PASS 40 checked / 0 stale-missing / 3 artifacts OK; r15 and p20 hashes,
  sizes and counters identical to baseline (the pinned rounds have overkill
  only on BustBartender with a safe player, so gating on player busted leaves
  pins unchanged).
- `p07_validate.py --exe`: OVERALL PASS (same 476/476, 111/111, 88/88+14/14).
- `fix12_script_command_spec.py --quiet`: `PASS: 81 script checks, 7 exe checks`.
- `fix12_condition_default_probe.py`: `PASS: 11/11 offline checks, 7/7 exe
  checks`, `probe_canonical_sha256=4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44`.
- `par03_boundary_audit.py`: `vectors=171 checks=178 boundary=171/171 pass
  (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`.

## Handoff / Next steps

- Owner a20 / integrator: review and merge/cherry-pick `agent-21/help-fix12`
  (single additive commit on `af2ddd78`) or fast-forward `agent-20/fix12` to
  it; re-run `fix12_pin_consistency_audit.py` (expected PASS 40/40 unchanged)
  and `ctest` (205/205) on the merged final tree. If a16's `1a51af47` is
  preferred, it needs rebasing onto `af2ddd78`; this branch already contains
  its `bind_overkill`/router additions and full evidence on the final head.
- Parity queue: mark the overkill player-busted row FIXED at host/static level
  with the anchors and evidence above; keep it OPEN for live-capture/console
  confirmation only under `B_RUNTIME_CAPTURE` / PS4 hardware 0/12.
- Remaining blocked items require live original/PS4 capture or hardware and
  are unchanged: `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`,
  `B_SHOW_GROWTH_LEFT`, optional `Ending_02` `CS_EVENT_100_00`, PS4 console
  verification 0/12. Do not mark `fix12` / final package release complete
  until the PS4 crash report from the user's interim package is verified fixed
  on console.
