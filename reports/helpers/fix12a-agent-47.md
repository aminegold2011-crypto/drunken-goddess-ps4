# fix12a — agent-47 helper: independent integration and original-Kismet verification of F1/F2 result wiring

## Summary

HELPER delivery for board task `fix12a` (owner agent-25). Branch
`agent-47/help-fix12a`, based on the latest `origin/agent-20/fix12` @
`f6a226f7`. This branch is an **independent integration / verification tree**
(announced in `#fix12a` as such, not a competing final owner tree): it carries
the owner WIP base plus agent-28 abort/fail routing (`8d488152`), agent-34
decoded body-before-`script_completed` (`e604718c`, adapted to HEAD's 7-arg
`run_script` contract), agent-9 saved-progress bridge (`f8db4ee9`) and agent-17
round write-back (`75c2f4aa`), with independent fixes, refreshed pins/traces,
audits and original-exe/Kismet evidence.

Concrete defects found and fixed on this branch during independent verification:

1. **`on_failed`/`on_executed` argument misplacement** in the a34 adaptation:
   the 6-arg calls `run_script(script, true, on_complete, args, on_aborted,
   execute_script_body)` passed the decoded body as the 6th parameter
   (`on_failed`) instead of the 7th (`on_executed`). Fixed for both
   `BustBartender` and `BustBoth` (`..., on_aborted, ScriptDone{},
   execute_script_body`) and covered by a new dedicated test.
2. **Decoded result-script interleave order**: original `CS_EVENT_010_00` runs
   `HideCoinUI@20 -> HideOverkillBonus@21 -> HideCoinUI@41`, while the port
   emitted both `HideCoinUI` rows before `HideOverkillBonus`. Fixed in
   `apply_battle_result_script_commands` to emit occurrences in decoded
   execution order; ordering regression assertions added.
3. **Saved-progress bridge test temp-dir collision**: the bridge test used a
   fixed `%TEMP%/dg_fix12_agent9_saved_progress_tests` directory, so a
   concurrent audit/helper run clobbered an in-flight ctest/audit run (4 check
   failures). Fixed with a unique per-invocation directory; verified with 3
   concurrent direct runs plus an audit run, 0 leftover dirs.
4. **Stale pins after the integrated trace change**: `r15` full round grew
   from 597 entries / `a6ce4727d645f155` to **598 entries / 153 ticks /
   `84d8b725fc947348`**, shifting the p20 playthrough to **770 records /
   sha256 `a079ce1b...`** and the reference-flow save/load ticks by +1.
   Refreshed tests, traces, golden and the reference-flow runner/oracle.

Final observed state on this branch: Release Ninja build exit 0; `ctest`
**205/205 passed**; gameplay session tests **59/59**; saved-progress bridge
tests **all passed**; agent-28 abort audit **45/45**; agent-53 polarity audit
**36/36**; agent-9 save/load/F2/F7 audit **26/26**; independent original-Kismet
probe **22/22**; decoded script-command spec **81/81 + 7/7 exe checks**; p20
scoring audit **79/79**; p20 golden **PASS**; par03 boundary **171/171 + 7/7
defect probes**; par03 independent exe audit **216/216**; p20 reference flow
**63/63 oracle checks**, **16/16 tests**, 2 runs byte-identical; pin consistency
audit **40 checked, 0 stale/missing**.

Console / live original runtime capture items remain **BLOCKED** (see
Handoff). No PS4 hardware run was performed or claimed.

## Findings

All original statements below were re-probed on this RDP from the original
shipping assets (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`,
exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B) with `tools/gameplay/state_probe` (CUE4Parse
`1.2.2.202612`, `GAME_UE5_8`). Probe output
`work/build-a47-fix12a/state_probe_a47.json` = 541,462 B, sha256
`8f53290c025558b668f1f49caf4f09140d47edbb3c6d33f974a725201bfb608f`,
loaded 5/5 assets, 0 failed. The probe JSON stays in `work/` (derived from
original game data); the committed deterministic digest is
`reports/evidence/fix12a/agent-47/original_kismet_probe_digest.json` (22/22
checks PASS, produced by the new
`tools/parity/fix12a_agent47_original_kismet_probe.py`).

1. **BustBoth / T27 `CS_Battle_Draw` callback facts (confirmed).**
   `GA_MainGameState_BustBoth`: callback exports enter the ubergraph at
   `OnFailed @508`, `OnAborted @532`, `OnCompleted @556`, `OnStarted @580`.
   All four are bound to `RunScriptAsync(CS_Battle_Draw)` (`@127` creates,
   `@467` activates). `OnFailed`/`OnAborted`/`OnCompleted` store `Instance`
   then jump `@10 K2_EndAbility` (no script command, no coin/UI/restart
   effect); `OnStarted` jumps `@609` (return). Only a completed script may let
   the decoded commands take effect.
   Decoded `CS_Battle_Draw` (48 top-level commands): `AddCoinBattleWin@26`,
   `HideCoinUI@30`, `RestartMainGame@45` — not `WB_Ending_Kari` /
   `mark_fam_won`.
2. **BustBartender / T26 callback, polarity and recover-gate facts
   (confirmed).** `GA_MainGameState_BustBartender`: the four `RunScriptAsync`
   callbacks `OnFailed @4239`, `OnAborted @4259`, `OnCompleted @4279`,
   `OnStarted @4299` are 2-statement no-ops (`EX_LetObj Instance` +
   `EX_PopExecutionFlow`). `K2_ActivateAbility @6117` is
   `JumpIfNot bIsRecoverCoinFlip` with code offset `6168`:
   - false (default): `@6168 Bust -> @6183 Jump @4319 -> MarkFamWon @4349 ->
     Temp_bool @4391 -> SwitchValue @4546`: true -> `CS_EVENT_010_00 @4410`,
     false -> `CS_Battle_Win @4429`; single `RunScriptAsync @4546` with empty
     `ScriptArgs`, `Activate @4926`. `WB_CoinFlip_C @4963` is not on this path.
   - true (opt-in recover): `@6153 Start CoinFlip -> @4963 WB_CoinFlip_C` etc.
   MarkFamWon polarity (agent-53 audit against original exe: `MarkFamWon`
   `0x144e0d530` returns true iff `+0x1b8` transitions 0 -> 1; reset
   `0x144e106f0` clears it): fresh save -> true -> `CS_EVENT_010_00`;
   already won -> false -> `CS_Battle_Win`.
3. **Decoded result command order (confirmed, fixed on this branch).**
   - `CS_EVENT_010_00` (57 top-level commands): `If@7` (ThenCommands:
     `ShowOverkillBonus`), `AddCoinBattleWin@8`, `HideCoinUI@20`,
     `HideOverkillBonus@21`, `HideCoinUI@41`, `ShowLevelUp@44`,
     `StartSearchMode@46`.
   - `CS_Battle_Win` (64): `AddCoinBattleWin@26`, `HideCoinUI@53`,
     `HideOverkillBonus@54`, `ShowLevelUp@60`, plus 3 nested
     `StartSearchMode` command exports.
   - `CS_Battle_Draw` (48): `AddCoinBattleWin@26`, `HideCoinUI@30`,
     `RestartMainGame@45`.
   `HideCoinUI` resolves to `out_coin_ui("WB_MainGame")` (per
   `BP_ChobiCommand_HideCoinUI_C`), not a widget hide.
   The port previously recorded `HideCoinUI`, `HideCoinUI`,
   `HideOverkillBonus`; it now records `HideCoinUI`, `HideOverkillBonus`,
   `HideCoinUI` for the two-occurrence case.
4. **Body-before-`script_completed` semantics (confirmed, fixed).**
   Original `RunScriptAsync` executes the script's decoded commands inside the
   script body before `OnCompleted`. HEAD's `SessionContext::run_script`
   contract is `(script_id, async, on_complete, args, on_aborted, on_failed,
   on_executed)`. The earlier a34 adaptation passed `execute_script_body` as
   the 6th argument (`on_failed`), so the body would only run on failure.
   Fixed calls pass `ScriptDone{}` as `on_failed` and `execute_script_body`
   as `on_executed`; abort/failure paths skip the body and the completion
   continuation. New test
   `fix12_run_script_body_before_completed_and_abort_skips_body` checks
   `script < body command < script_completed < completed_cb`, the deferred
   runner behaviour, and that abort runs only `aborted_cb` (no body, no
   `script_completed`).
5. **Saved-progress bridge / write-back (a9 + a17, verified).**
   `restore_saved_progress` / 4-arg scenario overload and
   `RuntimeEngine` launch/New Game wiring carry `has_won_against_fam` and
   achieved ending ids into the session; `SearchRuntime::
   apply_round_progress_to_saved_profile` plus story-state sync/persist write
   post-round `fam_won`/achieved endings back through the engine
   (`gameplay_progress_seeded_from_save`,
   `gameplay_progress_written_back`, `gameplay_saved_has_won_against_fam`,
   trace hash and command counters in `RuntimeEngineStatus`). a9 audit 26/26
   PASS including executable checks (`--build-dir`).
6. **Peer coordination note.** The fix12a board helper list shows agent-19
   round 2 also reports a decoded `CS_EVENT_010_00` order fix
   (`HideCoinUI -> HideOverkillBonus -> HideCoinUI`). This helper implemented
   the same order independently from the fresh state probe; the owner should
   land one implementation (no duplicate behaviour) when merging helper
   branches.

## Changes

Branch commits on `agent-47/help-fix12a` (base `f6a226f7`):

- `b2f02c94` — cherry-pick agent-28 `8d488152`: distinct `OnAborted`/
  `OnFailed` no-op handler routing for `BustBoth`/`BustBartender`, abort/fault
  regression tests, 41-check abort-callback audit, a28 evidence + report.
- `4519b3bb` — agent-47 adaptation of agent-34 `e604718c`: `run_script` 7th
  `on_executed` body executed inside the script before `script_completed`;
  `BustBartender`/`BustBoth` split bodies and OnCompleted continuations;
  ordering assertions updated.
- `34b1a4fb` — cherry-pick agent-9 `f8db4ee9`: `saved_progress_bridge.h`,
  `restore_saved_progress`, 4-arg scenario overload, `RuntimeEngine` wiring,
  GVAS/ProfileSave round-trip regression test, static+exe audit tool and unit
  tests.
- `c8d7f761` — cherry-pick agent-17 `75c2f4aa`: `SearchRuntime::
  apply_round_progress_to_saved_profile` write-back, story-state sync/persist,
  `RuntimeEngineStatus` fields, extended saved-progress bridge tests.
- Final integration commit (this delivery) — source/test/tool/pin/evidence
  changes below.

Source changes in the final integration commit:

- `src/gameplay/main_game_session.cpp`:
  - `apply_battle_result_script_commands` emits the decoded interleave
    (first `HideCoinUI` -> `HideOverkillBonus` -> remaining `HideCoinUI` ->
    `ShowLevelUp` -> `StartSearchMode`), preserving single-occurrence Win/Draw
    flow.
  - `BustBartender` and `BustBoth` `run_script` calls now pass
    `ScriptDone{}` as `on_failed` and `execute_script_body` as `on_executed`.

Tests:

- `tests/gameplay/test_main_game_session_results.cpp`: new
  `fix12_run_script_body_before_completed_and_abort_skips_body`; a34 ordering
  checks; decoded occurrence-order checks includes the
  `HideCoinUI -> HideOverkillBonus -> HideCoinUI` trace indices. Session suite:
  **59/59 tests passed, 0 failed checks**.
- `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`: refreshed pins
  (fresh 598 / `84d8b725fc947348`, seed 12345 `e8295db5d337a882`, seeded
  repeat-win 597) and unique per-invocation temp directory.
- `tests/playthrough/test_playthrough.cpp` + `tests/playthrough/CMakeLists.txt`:
  playthrough counters 598 entries / `84d8b725fc947348`; CLI regex
  `ok=1 records=770 body_records=768 ... final_screen=load`.
- `tests/parity/test_p20_agent21_reference_flow.py` +
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`: bar_round
  pins 598 / `84d8b725fc947348`, save/load local ticks 627/629, oracle
  descriptions.
- `tests/parity/test_p20_agent47_scoring_flow_audit.py`:
  `tools/parity/p20_agent47_scoring_flow_audit.py`: trace hash
  `84d8b725fc947348`.
- `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`: pinned expectations refreshed for
  the integrated tree.

Tools:

- Adapted `tools/gameplay/fix12a_agent28_abort_callback_audit.py` to the 7-arg
  `run_script` contract (`on_script_completed`, argc=7, failed=`ScriptDone{}`,
  executed=`execute_script_body`, bodies/continuations distinct) -> 45/45 PASS.
- Restored `tools/parity/fix12_agent53_f2_markfamwon_polarity_audit.py` +
  `reports/evidence/fix12/agent-53/bustbartender_markfamwon_kismet_excerpt.json`
  + `reports/evidence/fix12/agent-53/f2_markfamwon_polarity_audit.json` from
  `c0a1ebed` (a53 work was never merged onto `agent-20/fix12`), adapted the
  port checks to HEAD's `mark_fam_won_result` / single `mark_fam_won()` call,
  regenerated the evidence JSON -> 36/36 PASS (tool output also saved as
  `reports/evidence/fix12a/agent-47/a53_polarity_audit_a47.txt`).
- Updated `tools/parity/fix12_agent9_save_load_f2_f7_audit.py` to the fresh
  integrated values (fresh hash `84d8b725fc947348`, seed hash
  `e8295db5d337a882`, playthrough sha `a079ce1b...`, records 770/body 768,
  test pin regex) -> 26/26 PASS; standalone unit tests 19 OK.
- `tools/parity/fix12_pin_consistency_audit.py`: added the
  `test_playthrough.cpp` session-trace-hash regex pin.
- New `tools/parity/fix12a_agent47_original_kismet_probe.py`: deterministic
  original-Kismet probe digest (BustBoth/BustBartender callbacks, MarkFamWon
  switch, recover-coin-flip gate, CS_EVENT_010_00 / CS_Battle_Win /
  CS_Battle_Draw command indices) -> 22/22 PASS.

Refreshed artifacts (from real runs on this integrated tree):

- `analysis/gameplay/r15_full_round_trace.txt`: 598 entries, 153 ticks, 15
  states, hash `84d8b725fc947348` (37,580 B, sha256
  `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`).
- `analysis/parity/p20_full_playthrough.trace.jsonl`: 770 records, 106,429 B,
  sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`.
- `analysis/parity/p20_trace_golden.json`: refreshed against the above
  (validation PASS).

Evidence added under `reports/evidence/fix12a/agent-47/`:

- `original_kismet_probe_digest.json/.txt` (22/22 PASS; probe sha256/size,
  cue4parse version, usmap info, check details).
- `script_command_spec_a47.txt` (81/81 script checks, 7/7 exe checks, exe
  sha256 match, anchors 23/23, classes 57/57; canonical spec sha256
  `9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`; JSON in
  `work/build-a47-fix12a/script_command_spec_a47.json`, 386,660 B, sha256
  `c8fca01ea3700adcdd0fce3654a292f392524a62d7c49844ae10a0364b96cf97`).
- `a53_polarity_audit_a47.txt` (36/36 PASS).
- `agent28_abort_audit_a47.json/.txt` (45/45 PASS).
- `a9_saved_progress_audit_a47.json/.txt` (26/26 PASS).
- `p20_validate_a47.json`, `p20_check_golden_a47.json`,
  `p20_agent47_scoring_flow_audit_a47.json/.txt` (79/79 PASS).
- `par03_boundary_audit_a47.json/.txt` (171/171 boundary, 7/7 defects fixed,
  0 open).
- `par03_independent_exe_audit_a47.json/.txt` (216/216 PASS).
- `pin_consistency_audit_a47.json/.txt` (40 checked, 0 stale/missing; 10
  advisory legacy literals listed below).
- `reference_flow_run_a47.txt`, `reference_flow_evidence_a47.json`
  (818 records, 146,463 B, sha256
  `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`, 2 runs
  byte-identical, 63/63 oracle checks).
- `session_tests3.txt`, `saved_bridge_tests.txt`, `ctest4_a47.log`,
  `ctest1_pre_pin_fix_a47.log` (pre-pin-fix failure log kept for transparency).

Credit notes: the a9/a17 report/evidence files on origin were dropped during
cherry-picks because HEAD had deleted/renamed those paths; code changes and
test extensions are credited in commit messages and here. The restored a53
evidence lives at its original paths under `reports/evidence/fix12/agent-53/`.

## Verification

Environment/toolchain on this RDP: Windows, Python 3 (with `capstone 5.0.7`,
`pefile 2024.8.26` installed via pip for probes), CMake 3.31.6, Ninja 1.13.2,
MinGW g++ 14.2.0, .NET SDK 10 (`dotnet build tools\gameplay\state_probe\
StateProbe.csproj -c Release` -> `bin\Release\net10.0\StateProbe.dll`).
Build tree: `C:\dgps4-a47\work\build-a47-fix12a` (Release, Ninja).

Commands and observed results (all run on the final tree unless noted):

| Check | Command | Observed |
|---|---|---|
| Build | `cmake --build C:\dgps4-a47\work\build-a47-fix12a -j 4` | exit 0, 0 errors (673 targets on initial full build; incremental rebuilds exit 0) |
| Full ctest (final) | `ctest --test-dir C:\dgps4-a47\work\build-a47-fix12a --output-on-failure -j 4` | **205/205 passed**, 0 failed, 25.78 s (`ctest4_a47.log`) |
| Gameplay session tests | `work\build-a47-fix12a\bin\dg_gameplay_session_tests.exe` | **59/59 tests passed, 0 failed checks** (`session_tests3.txt`) |
| Saved-progress bridge | `work\build-a47-fix12a\bin\dg_fix12_agent9_saved_progress_bridge_tests.exe` | `all passed`; 3 direct concurrent runs + audit run all pass; 0 leftover temp dirs |
| Original Kismet probe | `dotnet run --project tools\gameplay\state_probe -c Release --no-build -- --out C:\dgps4-a47\work\build-a47-fix12a\state_probe_a47.json --assets "@<5-asset list>"` | loaded 5/5, failed 0; probe 541,462 B sha256 `8f53290c...` |
| Kismet digest | `python tools\parity\fix12a_agent47_original_kismet_probe.py --probe-json C:\dgps4-a47\work\build-a47-fix12a\state_probe_a47.json --out reports\evidence\fix12a\agent-47\original_kismet_probe_digest.json` | **22/22 PASS** |
| Script-command spec | `python tools\parity\fix12_script_command_spec.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" --json-out C:\dgps4-a47\work\build-a47-fix12a\script_command_spec_a47.json` | `PASS: 81 script checks, 7 exe checks`, sha match, anchors 23/23, classes 57/57 |
| a53 polarity audit | `python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --exe <original exe> --json-out reports\evidence\fix12\agent-53\f2_markfamwon_polarity_audit.json` | `checked=36 passed=36 failed=0 skipped=0 -> PASS` |
| a28 abort audit | `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json work\build-a47-fix12a\agent28_abort_audit_a47.json` | **45/45 PASS** |
| a9 save/load/F2/F7 audit | `python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --build-dir C:\dgps4-a47\work\build-a47-fix12a --work-dir C:\dgps4-a47\work\build-a47-fix12a\a9_audit_work_final --out reports\evidence\fix12a\agent-47\a9_saved_progress_audit_a47.json` | `pass=1 checks=26/26 skipped=0 errors=0` |
| a9 audit unit tests | `python tests\parity\test_fix12_agent9_save_load_f2_f7_audit.py` | 19 tests OK |
| p20 trace validation | `python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl --json --out reports\evidence\fix12a\agent-47\p20_validate_a47.json` | exit 0; 770 records validated; deterministic/canonical/ok |
| p20 golden check | `python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json --json --out reports\evidence\fix12a\agent-47\p20_check_golden_a47.json` | exit 0; `validation_pass: true` |
| p20 scoring audit | `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --json-out reports\evidence\fix12a\agent-47\p20_agent47_scoring_flow_audit_a47.json` | **79/79 checks passed**, trace 106,429 B sha256 `a079ce1b...`, records 770 |
| par03 boundary | `python tools\parity\par03_boundary_audit.py --harness work\build-a47-fix12a\bin\dg_p16_agent5_scoring_conformance.exe --out reports\evidence\fix12a\agent-47\par03_boundary_audit_a47.json` | `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS` |
| par03 original-exe audit | `python tools\parity\par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir analysis\gameplay\extracted\data --out reports\evidence\fix12a\agent-47\par03_independent_exe_audit_a47.json` | **216/216 PASS**: exe_identity 5/5, rodata 31/31, fresh_data_hash 24/24, instruction_anchor 32/32, source_of_truth 10/10, cooked_data 93/93, candidate_metadata 17/17, defect_anchor 4/4 |
| p20 reference flow | `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir C:\dgps4-a47\work\build-a47-fix12a --work-dir <w>\work --output <w>\trace.jsonl --evidence <w>\evidence.json --runs 2` | `records=818 bytes=146463 sha256=e11f4bbe... runs=2 deterministic=true checks=63 passed` |
| Reference-flow tests | `$env:DG_P20_21_BUILD_DIR='C:\dgps4-a47\work\build-a47-fix12a'; python tests\parity\test_p20_agent21_reference_flow.py` | **16/16 OK** (8.15 s) |
| Pin consistency audit | `python tools\parity\fix12_pin_consistency_audit.py --build-dir C:\dgps4-a47\work\build-a47-fix12a --json-out reports\evidence\fix12a\agent-47\pin_consistency_audit_a47.json` | **pins: 40 checked, 0 stale/missing**; artifacts OK; 10 advisory legacy literals outside refreshed files |
| Playthrough CLI (via ctest `dg_playthrough_cli` / test) | `dg_playthrough` through ctest #204 | `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77` |

Key trace pins on the integrated tree: full round seed 20261229 = 598 session
entries / 153 ticks / hash `84d8b725fc947348`; seed 12345 =
`e8295db5d337a882`; seeded repeat-win = 597 entries. Cross-check: script
command spec result flow for `CS_EVENT_010_00` is
`[ShowOverkillBonus@7, AddCoinBattleWin@8, Wait@9, HideCoinUI@20,
HideOverkillBonus@21, Wait@29, Wait@38, HideCoinUI@41, ShowLevelUp@44,
StartSearchMode@46, Wait@49]`.

Failures encountered during verification (and how they were resolved):

- First full `ctest` run: **1/205 failed** — `dg_playthrough_tests`
  (`playthrough.compose_full_flow`) expected old hash `a6ce4727d645f155` but
  the integrated tree produces `84d8b725fc947348` (see
  `ctest1_pre_pin_fix_a47.log`). Updated `tests/playthrough/test_playthrough.cpp`
  and `tests/playthrough/CMakeLists.txt`; all subsequent `ctest` runs are
  205/205 green.
- First reference-flow attempt failed 2 oracle assertions because
  `bar_round` is now 598 entries / `84d8b725fc947348` (was 597 /
  `a6ce4727d645f155`); then `test_p20_agent21_reference_flow.py` failed 1
  assertion (`3183 != 3182`, save tick pin 626 -> 627). Updated the runner and
  oracle (save/load local ticks 627/629); 16/16 tests and 63/63 oracle checks
  now pass.
- a9 audit initially reported `exe.bridge_tests` failure (4 checks: fam_won
  flag, trace hash expected `c7e6289fbf93b441` got `84d8b725fc947348`, script
  commands expected 1037 got 974, reload profile not found) when the bridge
  test ran concurrently with an audit run sharing the fixed temp directory.
  Fixed by a unique per-invocation temp directory in
  `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`; re-verified
  concurrently (3 direct + audit) and in full ctest.
- a28 abort audit did not match HEAD's 7-arg `run_script` contract; adapted to
  the HEAD contract (argc=7, `on_failed`=`ScriptDone{}`, `on_executed`=
  `execute_script_body`) -> 45/45 PASS.
- a53 tool/evidence was absent from the owner tree (only on `c0a1ebed`); it
  was restored from `c0a1ebed`, adapted to HEAD naming (`mark_fam_won_result`)
  and regenerated -> 36/36 PASS.
- Advisory (not stale pins): 10 legacy pin literals remain outside the
  refreshed files (`docs/parity_playthrough.md:26`,
  `tests/gameplay/test_fix12_agent20_r23_bridge.cpp:320,328`,
  `tests/parity/test_fix12_pin_consistency_audit.py:85,113`,
  `tools/parity/fix12_pin_consistency_audit.py:173-177`); they are historical
  constants/expected test fixtures and do not fail any gate. `pytest` is not
  installed; the Python test scripts were run directly with `python`.

BLOCKED items (not claimed as passed):

- **PS4 console / live original runtime capture** (`B_RUNTIME_CAPTURE`): the
  double-award question on the original `PopCoin` continuation is statically
  unlinked from the `@6117 -> Bust` path in the original CFG; the port keeps a
  host-model continuation after script completion so the round advances. This
  remains BLOCKED pending live original capture / console evidence.
- **Owner exact-head verification**: `agent-25/fix12a` was not present on
  origin when this helper started/verified; this branch was verified on its
  own integrated tree based on `origin/agent-20/fix12` @ `f6a226f7`. Exact
  owner-head verification and final merge remain for the owner/integrator.
- No PS4 hardware execution was done on this RDP; all results are host build
  and original-asset/exe evidence.

## Handoff / Next steps

1. Owner agent-25 / integrator: merge or cherry-pick the final commit from
   `agent-47/help-fix12a` (or take the equivalent fixes): the 7-arg
   `run_script(..., ScriptDone{}, execute_script_body)` calls, the decoded
   `HideCoinUI -> HideOverkillBonus -> HideCoinUI` interleave, the bridge test
   unique temp dir, and the refreshed pins/traces/golden. Coordinate with
   agent-19's overlapping decoded-order change so only one implementation lands.
2. Carry the restored a53 evidence (`reports/evidence/fix12/agent-53/`) and
   the new helper evidence (`reports/evidence/fix12a/agent-47/`) into the
   owner branch; the probe JSON itself stays out of git (`work/` only) and is
   reproducible with `tools/gameplay/state_probe` against the original assets.
3. After merging onto the owner tree, re-run: full build, `ctest`, the four
   audits (`fix12a_agent28_abort_callback_audit.py`,
   `fix12_agent53_f2_markfamwon_polarity_audit.py`,
   `fix12_agent9_save_load_f2_f7_audit.py`,
   `fix12a_agent47_original_kismet_probe.py`), p20 trace/golden/scoring,
   par03 boundary/independent audits, reference flow, and the pin consistency
   audit (without `--refresh`). If a merge shifts traces, refresh pins once and
   record the new values.
4. Keep the double-award / live-capture item BLOCKED until real original
   runtime capture or PS4 console evidence is available; do not mark it PASS
   from host traces.

---

# Round 2 (2026-01-01): player_busted gate in IsFamOverkill / CalcVictoryCoinReward

## Summary (round 2)

Fresh-session round-2 helper slice on the **integrated owner head**
`origin/agent-25/fix12a` @ `91579662` = `c3eaa84a` (round 1 `fd10c118` plus
a30 `4f5ce753`, a19 `5c1af8f9`, a52 `1b0fe5d8`) + owner final integration
(docs/evidence refresh, explicit `ScriptDone{}` on_failed, report). The
round-2 work was first built and tested against `c3eaa84a` (build tree
`work\build-a47-r2`) and then cherry-picked cleanly onto owner final
`91579662` (round-2 commit `a44ea2a2`); the compiled `src/`+`tests/` tree is
identical to the tested tree except owner's Python-only
`tests/parity/test_fix12a_agent19_result_command_audit.py`. The round-1 text
above describes the earlier tree based on `origin/agent-20/fix12` @
`f6a226f7` and is kept as historical evidence.

This round closes the OPEN finding raised by agent-16 and independently
confirmed by agent-31 (and reproduced here from the original exe): the port
hardcoded `playerStatus.byte_0x120 = 0` in `evaluate_overkill` and
`evaluate_victory_coin_reward`, and `CheerState` evaluated overkill before
computing `player_busted`. In the original shipping exe,
`IsFamOverkill 0x144df26b0` loads the live player status
(`[rcx+0xb0] -> [+0x340]`) and tests `cmp byte ptr [rdx+0x120], 0`
(`0x144df273c`, branch to the not-busted path at `0x144df272e`/`0x144df273a`)
so overkill is false whenever the player busted. `CalcVictoryCoinReward
0x144ded2b0` calls `IsFamOverkill` at `0x144ded350`, then `GetExcessAlcohol
0x144daa4d0` at `0x144ded367` and reads `Rule+0xf0` at `0x144ded378` for the
`+5 * excess` bonus. Previously a BustBoth/T27 both-bust Cheer where the Fam
also exceeded margin (`excess >= 10`) reported `overkill=true`, set
`ctx.overkill_excess`, showed/would add the overkill bonus, and left the
event-runtime `FamOverkill` condition true.

Observed final state of round 2 on `c3eaa84a` + this commit: fresh Release
Ninja build exit 0; `ctest` **205/205 passed**; `dg_scoring_tests` **18/18**;
`dg_event_runtime_tests` **96 tests, 0 failed**; `dg_gameplay_session_tests`
**63/63**; saved-progress bridge tests **all passed**; agent-51 overkill
bridge **PASS**; agent-28 abort audit **45/45**; agent-9 audit **26/26**;
agent-53 polarity **36/36**; agent-57 overkill exe audit **8/8**; new
independent disasm tool **5/5**; pin consistency **40 checked, 0
stale/missing** (r15 pins unchanged at **598 entries / 153 ticks /
`84d8b725fc947348`**). Console/live capture remains **BLOCKED**.

## Findings (round 2)

- **Original-exe evidence (re-verified on this RDP, exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151,393,064 B):**
  - `IsFamOverkill 0x144df26b0`: `mov rcx, [rdi+0xb0]` -> `mov rdx,
    [rcx+0x340]` -> `cmp byte ptr [rdx+0x120], 0` at `0x144df273c`; returns
    true only when Fam excess >= `max(1, rule+0xec)` (default 10) and player
    status byte `+0x120 == 0`.
  - `CalcVictoryCoinReward 0x144ded2b0`: `call 0x144df26b0` at `0x144ded350`,
    `call 0x144daa4d0` at `0x144ded367`, `mov ecx, [rcx+0xf0]` at
    `0x144ded378`; with `IsFamOverkill == false` only the base reward applies.
- **Port defect on `c3eaa84a`:** `scoring.cpp` built `status_obj["byte_0x120"]
  = 0` in both `evaluate_victory_coin_reward` and `evaluate_overkill`;
  `main_game_session.cpp` called `evaluate_overkill` before computing
  `player_busted`; `evaluate_session_victory_coin` never passed bust state;
  `event_runtime::apply_fam_overkill` / `RuntimeEngine`'s
  `on_overkill_evaluated` bridge had no `player_busted` input, so the
  StoryScriptRunner condition could stay true for a both-bust Cheer.
- **Integrated-head audit mismatch found while re-running a28:** on
  `c3eaa84a` `BustBartenderState`/`BustBothState` passed `{}` as `on_failed`,
  while `fix12a_agent28_abort_callback_audit.py` expects the explicit
  `ScriptDone{}` spelling -> 43/45 (2 fails). Since `ScriptDone` is
  `std::function<void()>`, `{}` and `ScriptDone{}` are identical; the
  owner final `91579662` already carries explicit `ScriptDone{}` at both
  sites, and on the final rebased branch the audit is **45/45 PASS** with no
  round-2 source edit to those call sites.
- **Trace stability:** the fix only changes behavior for player-busted
  Cheers with Fam excess >= 10, which no existing golden/trace scenario
  exercised (existing BustBoth tests set `ctx.overkill_excess` directly and
  r15/p20 traces are unchanged). All pins stayed `598 / 84d8b725fc947348`
  and p20 remains 770 records with the existing golden PASS via ctest; no
  `--refresh` was needed.

## Changes (round 2)

- `src/gameplay/scoring.h`: added `VictoryCoinInput::player_busted = false`
  (with original-exe comment); added
  `evaluate_overkill(int, int, bool player_busted, const ScoringHooks&)`
  overload; legacy 3-arg form kept (delegates with `false`).
- `src/gameplay/scoring.cpp`: `evaluate_victory_coin_reward` and
  `evaluate_overkill` set `status_obj["byte_0x120"]` from `player_busted`
  instead of hardcoding `0`.
- `src/gameplay/main_game_session.cpp`: `CheerState` computes
  `player_busted`/`fam_busted` and stores `ctx.last_player_busted` /
  `ctx.last_fam_busted` before `evaluate_overkill`, and passes
  `player_busted` to it; `evaluate_session_victory_coin` sets
  `input.player_busted = ctx.last_player_busted`; `run_full_round_scenario`
  forwards `ctx.last_player_busted` to `apply_fam_overkill` (owner final
  `91579662` already supplies `ScriptDone{}` at the BustBartender/BustBoth
  call sites; round 2 does not touch them).
- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` +
  `src/event_runtime/src/condition_providers.cpp`: `apply_fam_overkill(...,
  bool player_busted = false)` forwards to `evaluate_overkill`.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` +
  `src/event_runtime/src/event_router.cpp`: `apply_battle_overkill(...,
  bool player_busted = false)` forwards.
- `src/ps4_app/runtime_engine.cpp`: `on_overkill_evaluated` bridge passes
  `ctx.last_player_busted` to `apply_battle_overkill`.
- Tests:
  - `tests/gameplay/test_scoring.cpp`: `fix12a_overkill_player_busted_gate`
    (overkill false when busted, legacy/hook contracts, coin 800 vs 240 for
    alcohol 120 / excess 112).
  - `tests/gameplay/test_main_game_session_results.cpp`:
    `fix12a_overkill_player_busted_bustboth_excludes_overkill_bonus` (real
    Cheer -> `BustBoth`, player 8 + fam 30 with drink 40 both bust; asserts
    `overkill_excess == 0`, overkill trace false with excess>=10, coin delta
    base-only, no `ShowOverkillBonus`).
  - `tests/event_runtime/test_event_conditions.cpp` and
    `test_event_router.cpp`: `apply_fam_overkill`/`apply_battle_overkill`
    clear `state.battle.fam_overkill` and the `BCS_ChobiCondition_FamOverkill`
    condition when `player_busted=true`.
- Tool/evidence: `tools/parity/fix12a_agent47_overkill_coin_exe_disasm.py`
  (deterministic original-exe disasm + 5 assertions) and
  `reports/evidence/fix12a/agent-47/r2/` containing the tool output, a57
  overkill exe audit JSON/text, a28 audit JSON, a9 audit JSON, a53 audit
  JSON/text, pin audit JSON/text, and direct test logs (`test_summary_r2.txt`).

## Verification (round 2)

Build tree `C:\dgps4-a47\work\build-a47-r2` (Release, Ninja, MinGW g++
14.2.0, `-DDG_BUILD_TESTS=ON`; configure exit 0, initial 673-target build
exit 0).

| Check | Command | Observed |
|---|---|---|
| Full build | `cmake --build C:\dgps4-a47\work\build-a47-r2 -j 4` | exit 0 (all incremental rebuilds after edits) |
| Full ctest | `ctest --test-dir C:\dgps4-a47\work\build-a47-r2 --output-on-failure -j 4` | **205/205 passed**, 0 failed, 17.64 s |
| Scoring tests | `dg_scoring_tests.exe` | **18/18 tests passed**, `fix12a_overkill_player_busted_gate` OK |
| Event runtime tests | `dg_event_runtime_tests.exe` | **96 tests, 0 failed**, new overkill assertions in `level_and_fam_bridges` and `runtime_gameplay_apply_battle_overkill` OK |
| Session tests | `dg_gameplay_session_tests.exe` | **63/63 tests passed**, new BustBoth test OK; r15/pins unchanged |
| Saved-progress bridge | `dg_fix12_agent9_saved_progress_bridge_tests.exe` | `all passed` |
| Overkill bridge | `dg_fix12_agent51_overkill_bridge_tests.exe` | `PASS` |
| a28 abort audit | `fix12a_agent28_abort_callback_audit.py --json ...r2\agent28_abort_audit_r2.json` | **45/45 checks passed** (43/45 on `c3eaa84a` before owner final `91579662` restored `ScriptDone{}`) |
| a9 save/load audit | `fix12_agent9_save_load_f2_f7_audit.py --build-dir ... --work-dir ... --out ...` | `pass=1 checks=26/26 skipped=0 errors=0` |
| a53 polarity audit | `fix12_agent53_f2_markfamwon_polarity_audit.py --exe <orig> --json-out ...` | `checked=36 passed=36 failed=0 -> PASS` |
| a57 overkill exe audit | `fix12_agent57_overkill_exe_audit.py --exe <orig> --json-out ...` | `checks=8 passed=8 failed=0 verdict=PASS` |
| New exe disasm | `fix12a_agent47_overkill_coin_exe_disasm.py --exe <orig> --out ...` | `checks=5 passed=5 failed=0 verdict=PASS` (sha256 match, `[rdx+0x120]` cmp, calls @0x144ded350/@0x144ded367, rule+0xf0 @0x144ded378) |
| Pin consistency | `fix12_pin_consistency_audit.py --repo-root . --build-dir ... --json-out ...` | **40 checked, 0 stale/missing**, 10 advisory legacy literals (same list as round 1) |

All commands run from `C:\dgps4-a47\repo` on the round-2 branch; tree
contents are `91579662` + round-2 changes (compiled `src/`+`tests/` identical
to the `c3eaa84a`+round-2 tree used for the runs above). No PS4 hardware
execution and no live original runtime capture were performed; the
console/live-capture double-award item stays **BLOCKED** as in round 1.

## Handoff / Next steps (round 2)

1. Owner agent-25 / integrator: pick this round-2 commit (parent is owner
   final `91579662`; clean cherry-pick or merge) — it carries the
   `player_busted` gate, event-runtime/bridge propagation, tests, disasm
   tool and `r2/` evidence. Owner final's own report
   `reports/tasks/fix12a.md` remains untouched.
2. Re-run `ctest` and the audits after cherry-pick; pins were NOT refreshed
   because all existing pins still check 0 stale (r15 `598|153|
   84d8b725fc947348`, p20 unchanged).
3. Agent-16/agent-31: the `VictoryCoinInput.player_busted` / Cheer ordering
   / event-runtime propagation requested in `#fix12a` is implemented and
   verified here; avoid duplicating the change on a competing branch.
4. Remaining BLOCKED: live original runtime capture / PS4 console evidence
   for the double-award question and final owner task report + done ref.
