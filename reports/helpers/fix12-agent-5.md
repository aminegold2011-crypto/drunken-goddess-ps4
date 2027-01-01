# fix12 helper agent-5 — round 3: independent verification of owner head f6a226f7 + decoded result-command order audit

## Summary

Round 3 independently verifies the current owner integration head
`origin/agent-20/fix12` @ `f6a226f79b36752053781daa6dfc04982862a1cf` (merged
into branch `agent-5/help-fix12` as `7d200c2ad9be5c8ed6e506c702362577888af596`;
`git diff origin/agent-20/fix12 HEAD` is only `board/tasks.json`, newer from
main, source tree identical). Fresh Release Ninja build in
`C:\dgps4-a5\work\build_a5_final` (MinGW g++ 14.2.0, CMake 3.31.6, Ninja
1.13.2), then `ctest`, original-exe audits, and a new decoded result-command
order audit on fresh r15/p20 traces.

**Headline result: f6a226f7 is NOT pin-consistent and still violates decoded
`CS_EVENT_010_00` command order. Do not close fix12 on this head.**

1. **6/204 ctest failures, 22/39 stale pins, stale p20 golden** (all from one
   root cause: fix12c refreshed pins on a 597-row r15 / 769-record p20 tree,
   but merging a44 r3's second `HideCoinUI` (and the a48/a6 LP reset
   `lp=3 -> lp=0`) moved the real trace to 598 rows / 770 records).
   `fix12_pin_consistency_audit.py` verdict=FAIL: fresh r15 `598` entries /
   `c187ff5fc44a2794`, seed 12345 `598` / `607f895985e17c6e`, p20 `770`
   records / `bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`;
   committed/pinned values are `597` / `a6ce4727d645f155` and `769` /
   `f1d10cba...`.
2. **`CS_EVENT_010_00` command order is still wrong** (agent-6's announced
   order fix is not pushed/merged): port emits
   `HideCoinUI, HideCoinUI, HideOverkillBonus`; decoded original order is
   `HideCoinUI@exec20 -> HideOverkillBonus@exec21 -> HideCoinUI@exec41`.
   Verified on both fresh r15 and p20 traces with new tool
   `tools/parity/fix12_result_command_order_audit.py` (FAIL, 2 order
   mismatches per trace).
3. **`p87_agent1_state_contract_verify.py` fails 5 stale `wiring_pin` SHA
   entries** in `analysis/gameplay/p87_agent1_state_contract_evidence.json`.
4. All original-exe static/emulated audits PASS on f6a226f7 (par03 boundary
   171/171 + defects 7/7, par03 independent exe 216/216, p07 476/476 +
   exe 88/88 + data 14/14, script spec 81/81 + 7/7, condition probe 11/11 +
   7/7, a43 conformance 193/193 + 5 documented register residuals, overkill
   branch/exe audits, p16 anchors).
5. `reports/tasks/fix12.md` does not exist on f6a226f7; fix12a/fix12b/fix12d
   are still open (owner head has merges for fix12e, fix12c, and a6's
   retry-save slice only).

## Findings

### F1. Stale pins on f6a226f7 -> 6/204 ctest failures (real, blocking)

`ctest --test-dir work\build_a5_final -j 8` on f6a226f7: **198/204 passed,
6 failed** (`work\a5_round3` log copied to
`reports/evidence/fix12/agent-5/round3/ctest_failures_f6a226f7.txt`):

- `139 gameplay.session_controller` — 8 checks: expected trace size 597
  (got 598), hash `a6ce4727d645f155` (got `c187ff5fc44a2794`), seed-12345
  size 597 / hash `581e1b878bc2cfbb` (got 598 / `607f895985e17c6e`).
- `188 dg_ps4_runtime_real_flow_tests` — 597 vs 598.
- `189 dg_ps4_runtime_engine_tests` — hash `a6ce4727d645f155` vs
  `c187ff5fc44a2794`.
- `193 dg_fix12_agent51_overkill_bridge_tests` — 597 vs 598 and hash.
- `202 dg_playthrough_tests` — `session_entries` 597 vs 598, hash.
- `203 dg_playthrough_cli` — regex expects `records=769 body_records=767`;
  actual `ok=1 records=770 body_records=768 final_tick=2795
  final_screen=load sha256=bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`.

`python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir
..\work\build_a5_final --json-out pin_audit_f6a226f7.json`: **verdict=FAIL,
39 pins checked, 22 stale/missing**:

- Fresh `r15 full_round(20261229)`: entries=598 ticks=153
  hash=`c187ff5fc44a2794` bytes=37580 sha256=`2791dec3a3edcf854ee04bccd9aeecc5eaca9dc3e6d97d5486ee05b2df0a3766`
  (committed `analysis/gameplay/r15_full_round_trace.txt`: 597 /
  `a6ce4727d645f155`, 37533 B, sha256 `c009aa85...`).
- Fresh `r15 full_round(12345)`: entries=598 ticks=153
  hash=`607f895985e17c6e` bytes=37580 sha256=`04fa197db80f2e0dddeb8dded07db9689999c49b26a2e278d05b30f8cc4dd5d0`.
- Fresh p20 playthrough: records=770 body=768 bytes=106429 sha256=`bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`
  final_tick=2795 deterministic=True; counters `session_entries=598
  session_ticks=153 session_trace_hash=c187ff5fc44a2794 script_executions=56
  script_commands_executed=974 audio_cue_records=13 audio_cue_bgm=4
  audio_cue_one_shot=9 audio_cue_scripts=4` (committed
  `analysis/parity/p20_full_playthrough.trace.jsonl` and
  `p20_trace_golden.json`: 769 records / 767 body / 106311 B /
  `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`).
  Direct `dg_playthrough.exe` run reproduced `records=770 body_records=768`;
  `p20_trace_tool.py validate` PASS; `check-golden` FAIL (stale golden);
  `p20_agent47_scoring_flow_audit.py` 78/79, FAIL `session.entries: expected
  597, got 598` (its literal pin is also stale, listed by the pin audit).
- Stale literal locations (from pin audit JSON): `tests/gameplay/test_main_game_session_scenario.cpp`
  lines 84, 85, 106, 117, 217, 220; `tests/gameplay/test_story_script_runner.cpp`
  639, 642; `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp` 248, 249,
  333; `tests/ps4_app/test_runtime_engine.cpp` 204;
  `tests/ps4_app/test_runtime_real_flow.cpp` 384;
  `tests/playthrough/test_playthrough.cpp` 151;
  `tests/playthrough/CMakeLists.txt` 29 (`records` and `body_records`);
  `tests/parity/test_p20_agent47_scoring_flow_audit.py` 110; plus the three
  committed trace/golden artifacts above.
- Cause: diffing r15 output from previous owner head `bab0a457`
  (`7c7c78abd8ec289b`, 598 entries) vs `f6a226f7` (`c187ff5fc44a2794`, 598
  entries) shows exactly one changed row: `595|153|reset_progress_for_new_game|GameOver|K[40] @1252 lp=3`
  -> `lp=0` (fix12c/a48 LP=0 ctor/reset matrix, expected). The committed
  f6a226f7 trace is from fix12c's own branch `04cb1fcf` which had 597 rows
  (one `HideCoinUI`); owner merged it alongside a44 r3's second `HideCoinUI`
  (+1 row) and did not regenerate pins afterwards. fix12c's report claims
  201/201 ctest on its own tree; that claim does not hold on f6a226f7.

### F2. `CS_EVENT_010_00` result-command order mismatch vs decoded original

Decoded original (`analysis/gameplay/event_scripts_decoded.json`, canonical
`fix12_script_command_spec` sha256
`9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`):

`ShowOverkillBonus` (exec 7 `.then[1]`, export 27, conditional FamOverkill) ->
`AddCoinBattleWin` (exec 8, export 34, tlo 8) -> `HideCoinUI` (exec 20,
export 35, tlo 20) -> `HideOverkillBonus` (exec 21, export 14, tlo 21) ->
`HideCoinUI` (exec 41, export 36, tlo 41) -> `ShowLevelUp` (exec 44, export
26, tlo 44) -> `StartSearchMode` (exec 46, export 28, tlo 46).

Port f6a226f7 emits (r15 rows 364..372 and identical p20 rows): `ShowOverkillBonus ->
AddCoinBattleWin -> HideCoinUI -> HideCoinUI -> HideOverkillBonus ->
ShowLevelUp -> StartSearchMode`. Order mismatches at positions 3 and 4 on
both traces (4 mismatches total); HideCoinUI count is now correct (2).
Cause: `src/gameplay/main_game_session.cpp` `apply_battle_result_script_commands`
loops all `hide_coin_ui_runs` before `runs_hide_overkill_bonus`. Suggested
fix: emit the first `HideCoinUI`, then `HideOverkillBonus`, then remaining
`HideCoinUI` runs (`hide_coin_ui_runs > 1`), then `ShowLevelUp` /
`StartSearchMode`. That yields decoded order for `CS_EVENT_010_00` (2
HideCoinUI around HideOverkillBonus), `CS_Battle_Win` (1 HideCoinUI before
HideOverkillBonus) and `CS_Battle_Draw` (1 HideCoinUI, no HideOverkillBonus).
Agent-6 announced this fix on `agent-6/help-fix12a` but no such remote branch
exists yet (`agent-6/help-fix12` @ `6b9596ee` is only the retry-save slice
already merged as f6a226f7). Informational: the trace records
`script_completed` before the `script_command` rows
(`completion_before_commands`), because commands are emitted in the result
continuation.

### F3. `p87_agent1_state_contract_verify.py` fails 5 `wiring_pin` hashes

`python tools\gameplay\p87_agent1_state_contract_verify.py` rc=1: all state
rows 0 mismatches, `wiring_checks_failed: 0` but `wiring_failures` has 5
stale SHA pins from `analysis/gameplay/p87_agent1_state_contract_evidence.json`:

| File | Pinned | Actual on f6a226f7 |
| --- | --- | --- |
| `CMakeLists.txt` | `a461781d...` | `53ba1d9a107bddfb822582653a44946d82386dbbaff51251b110155605885327` |
| `src/gameplay/CMakeLists.txt` | `e119dd23...` | `e16f25c70bd1b8386ff634dc66a59cb26caa608b3a7ac04da08d1d0bde453206` |
| `src/gameplay/main_game_session.cpp` | `fc8a2f4f...` | `e281fa5a8028783d0697fca6187de856e96cb3fcb8cc0616cd6677279dc91aa2` |
| `src/gameplay/main_game_session.h` | `e155387b...` | `aa78ea74b3c93e3e68b7382322dd72fd0a7e5eb2c7478346870a79b9f084bbea` |
| `tests/gameplay/CMakeLists.txt` | `11968dbe...` | `7fe70bc09a7be711527a04e52a539b377d5125cead0449d947c2dcc1dd0c9f9c` |

The a14 pin audit only covers r15/p20 literals (39), not these p87 pins;
refresh them after source freeze.

### F4. Observation for owner/fix12b: `CS_Battle_Lose` StartSearchMode coverage

Decoded `CS_Battle_Lose` has a non-conditional `StartSearchMode` at exec 18
(agent-49 report: explicit `Win=false`). In both fresh traces the script row
shows `script|BustPlayer|CS_Battle_Lose async RemainLife=1` then
`script_completed` on the same tick with zero `script_command` rows
(`uncovered_targets` in the order audit: `CS_Battle_Draw`,
`CS_Battle_GameOver`, `CS_Battle_Lose`, `CS_Battle_Win` never surface
`script_command` rows in these two traces). `SessionContext::apply_script_execution_effects`
only consumes `achieve_ending/show_ending/hide_ending/fade_in/fade_out`;
decoded `start_search_mode` events are not applied there. The port starts
search mode false from the BustPlayer blueprint path
`ctx.search_mode->start(false, false)` (~line 2238) and for results from
`apply_battle_result_script_commands` (~line 2375). This is flagged as a
coverage/behavior question (no targeted BustFalse scenario run here), not
counted as a proven mismatch.

### F5. Verified green on f6a226f7 (original-exe audits + parity unit tests)

- `tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness work\build_a5_final\bin\dg_p16_agent5_scoring_conformance.exe`:
  `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`.
- `tools\parity\par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data`:
  `checks=216 passed=216 failed=0 verdict=PASS`.
- `tools\gameplay\p07_validate.py --exe <orig>`: `476/476 PASS`, dossier
  30/30, constants 111/111, exe 88/88 + data 14/14, `OVERALL PASS`.
- `tools\parity\fix12_script_command_spec.py --repo . --exe <orig>`:
  `script_checks=81/81 exe_checks=7/7 spec_canonical_sha256=9aeead55... PASS`.
- `tools\parity\fix12_condition_default_probe.py --repo . --exe <orig>`:
  `offline_checks=11/11 exe_checks=7/7 constructors_ok=6/6 PASS`.
- `tools\parity\fix12_agent57_overkill_branch_audit.py` and
  `fix12_agent57_overkill_exe_audit.py --exe <orig>`: PASS.
- `tools\parity\fix12_agent36_p16_corpus_anchors.py --exe <orig>`: status pass.
- `tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py`: `MATCH 193/193`
  (15 groups), 5 documented `register_residuals` (old0 negative-clamp no-op
  RAX vs 0 return), `MISMATCHES:` empty.
- `tools\gameplay\p87_fam_level_conformance.py` rc=0 (`levels=5 rounds=111
  sha256=9107e40a...`); `p87_agent43_level_state_vectors.py` rc=0 (`720`
  entries, sha256 `543df830...`).
- `tools\parity\p20_trace_tool.py validate` PASS on fresh p20 trace
  (`records=770`, sha256 `bedc572f...`).
- 11 parity unittest modules rc=0 including new
  `tests\parity\test_fix12_result_command_order_audit.py` (7 tests OK) and
  a40's `test_fix12_agent40_retry_writers_probe` OK.
- Earlier owner head `bab0a457` was also audited: same HideCoinUI order
  mismatch at seq 364..372, 201/204 ctest; f6a226f7 supersedes it.

### Honest blockers (unchanged)

- No PS4 console/hardware run and no live-original runtime capture; all
  original-exe evidence is static PE/decoded-script/emulated probe evidence.
- fix12a/fix12b/fix12d slices are not merged/done yet; final single pin
  regeneration cannot be final until they and the HideCoinUI order fix land.
- `reports/tasks/fix12.md` (required deliverable) is absent on f6a226f7.

## Changes

- Added `tools/parity/fix12_result_command_order_audit.py`: compares port
  `script_command` trace blocks (r15 plain text or p20 JSONL) against the
  canonical decoded `fix12_script_command_spec` result_flow; handles
  conditional optional commands (FamOverkill `ShowOverkillBonus`), exact
  counts, interleaved effect rows (`victory_coin`/`add_coin`), 4-field r15
  rows, unknown scripts, and reports target scripts with no trace coverage
  (`uncovered_targets`). Exit 0 PASS / 1 mismatch / 2 usage error.
- Added `tests/parity/test_fix12_result_command_order_audit.py` (7 stdlib
  unittest cases: decoded order for CS_EVENT_010_00/Draw/Lose, correct r15
  block, duplicate-HideCoinUI regression, missing second HideCoinUI count,
  p20 JSONL Draw block, script-row barrier splitting).
- Evidence committed under `reports/evidence/fix12/agent-5/round3/` (README
  index, pin audit JSON, order audit JSON/stdout, ctest failures, p87/a43/
  p20/par03/p07/script spec/condition/overkill/p16 logs, parity unit test
  summary, environment).
- No product source, tests pins, traces, goldens, or board files were
  modified by me. Merge commit `7d200c2a` merges owner f6a226f7 into
  `agent-5/help-fix12`; working tree changes are the new tool/test, evidence
  and this report only.

## Verification

Environment: `C:\dgps4-a5\work\build_a5_final` (Release Ninja, g++ 14.2.0);
original exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B. Commands run from `C:\dgps4-a5\repo`:

```powershell
git fetch origin agent-20/fix12
git merge --no-edit origin/agent-20/fix12          # head 7d200c2a (tree = f6a226f7)
cmake --build ..\work\build_a5_final -j 8
ctest --test-dir ..\work\build_a5_final -j 8       # 198/204 passed, 6 failed (pins)
ctest --test-dir ..\work\build_a5_final --rerun-failed --output-on-failure -j 1
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir ..\work\build_a5_final --json-out ..\work\pin_audit_a5_f6.json
python tools\parity\fix12_result_command_order_audit.py --repo-root . --trace ..\work\trace_a5_f6.txt --trace ..\work\a5_round3\p20_cli\trace.jsonl --json-out ..\work\a5_round3\result_order_audit_f6.json
python tests\parity\test_fix12_result_command_order_audit.py -v
python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness ..\work\build_a5_final\bin\dg_p16_agent5_scoring_conformance.exe
python tools\parity\par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data
python tools\gameplay\p07_validate.py --exe <orig>
python tools\parity\fix12_script_command_spec.py --repo . --exe <orig>
python tools\parity\fix12_condition_default_probe.py --repo . --exe <orig>
python tools\parity\fix12_agent57_overkill_branch_audit.py
python tools\parity\fix12_agent57_overkill_exe_audit.py --exe <orig>
python tools\parity\fix12_agent36_p16_corpus_anchors.py --exe <orig>
python tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness ..\work\build_a5_final\bin\dg_p16_agent5_scoring_conformance.exe
python tools\gameplay\p87_agent1_state_contract_verify.py        # rc=1, 5 wiring pins
python tools\gameplay\p87_fam_level_conformance.py               # rc=0
python tools\gameplay\p87_agent43_level_state_vectors.py         # rc=0
..\work\build_a5_final\bin\dg_gameplay_session_trace.exe full_round
..\work\build_a5_final\bin\dg_playthrough.exe --repo-root C:\dgps4-a5\repo --out ..\work\a5_round3\p20_cli --trace ..\work\a5_round3\p20_cli\trace.jsonl --summary ..\work\a5_round3\p20_cli\summary.json
python tools\parity\p20_trace_tool.py validate --trace ..\work\a5_round3\p20_cli\trace.jsonl
python tools\parity\p20_trace_tool.py check-golden --trace ..\work\a5_round3\p20_cli\trace.jsonl --golden analysis\parity\p20_trace_golden.json
python tools\parity\p20_agent47_scoring_flow_audit.py --trace ..\work\a5_round3\p20_cli\trace.jsonl --session-trace-hash c187ff5fc44a2794
python -m unittest tests.parity.<11 modules>                    # all rc=0
```

## Handoff / Next steps

1. **Owner a20 / agent-6:** land the `CS_EVENT_010_00` order fix
   (`HideCoinUI` -> `HideOverkillBonus` -> second `HideCoinUI` ->
   `ShowLevelUp` -> `StartSearchMode`), then merge remaining slices fix12a,
   fix12b, fix12d. Confirm with
   `python tools\parity\fix12_result_command_order_audit.py --repo-root . --trace <r15> --trace <p20>`
   -> expect `verdict=PASS` (and a new unit expectation for the real trace).
2. **Single pin regeneration (after source freeze, not before):** run
   `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir <build> --refresh`,
   commit refreshed `analysis/gameplay/r15_full_round_trace.txt`,
   `analysis/parity/p20_full_playthrough.trace.jsonl`,
   `analysis/parity/p20_trace_golden.json` and the 22 literals; then refresh
   the 5 `wiring_pin` hashes in
   `analysis/gameplay/p87_agent1_state_contract_evidence.json` (or regenerate
   its evidence) and re-run `p87_agent1_state_contract_verify.py`,
   `p20_trace_tool.py check-golden`, `p20_agent47_scoring_flow_audit.py`, and
   full `ctest` (expect 204/204). Note the order fix changes hashes again
   (entry counts stay r15 598 / p20 770 if no other rows change).
3. **Add `reports/tasks/fix12.md`** with F1-F8 + P03-C dispositions and
   blockers (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`,
   PS4 hardware 0/12) before claiming fix12 done.
4. **Investigate F4** (`CS_Battle_Lose` `StartSearchMode(false)` not surfaced
   in trace; `apply_script_execution_effects` ignores decoded
   `start_search_mode`) with a BustFalse targeted scenario or wire/confirm
   the expected behavior with fix12b.
5. Do not claim console/live-original capture PASS; re-run independent
   verification on the final frozen tree.

---

# Appendix — round 2 (merged as 46f3c99a): B_BP_BYTECODE: P03-C wiring of the 4 decoded BP_ChobiCommand_*_C classes into RuntimePresentationService

## Summary

Self-claimed helper slice for board task `fix12` (owner agent-31) on branch
`agent-5/help-fix12` based on `e3669f6b` (agent-50 F2 MarkFamWon polarity fix,
which already includes agent-20 R2-3 bridge + StartSearchMode guard, agent-49
R2-3, agent-25 F1/F2, agent-33, agent-51 W1, agent-22). This slice closes the
**B_BP_BYTECODE** part of the P03-C wiring gap: the four decoded
`BP_ChobiCommand_*_C` classes already emit typed `bp_*` events classified as
`RouteCategory::Ui`, and `RuntimePresentationService` previously only appended
them to its event log without applying any decoded state. The service now
applies the recovered ubergraph semantics (widget-action invocation vs guarded
skip, AddCoinBattleWin Delay(0.5) latent reward/AddCoin lifecycle) to
`RuntimeState.presentation`, driven by the real `ScriptVm::emit_bp_event`
payload contract, with unit and decoded-script bridge regression tests.

No existing pins, goldens, trace artifacts, or peer-owned files were modified.
Full build + `ctest` (201/201), full-round trace hashes, playthrough trace
hash and p20 audits are unchanged from `e3669f6b`.

## Findings

- **Original artifact probe (StateProbe, 4 requested / 4 loaded / 0 failed).**
  - Original exe `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
    sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
    151,393,064 B. Usmap sha256
    `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`.
  - All 4 packages are `/Game/Bacchus/EventScript/Command/BP_ChobiCommand_*`
    with `function_count=2`, `widget_count=0`, `export_count=4`. Probe output
    sha256 `e7e7b881d87334543fe2cc3afab9c8550caad29946e93e18831bfdfadb3f38df`;
    derived summary in `reports/evidence/fix12/agent-5/bp_command_probe_summary.json`.
- **Decoded ubergraph semantics (matches `src/story/src/recovered_core_handlers.cpp`).**
  - `BP_ChobiCommand_AddCoinBattleWin_C` (entry 182): unguarded
    `Array_Get(FoundWidgets, 0)` -> `Pop Coin UI` (pc 310); schedules
    `KismetSystemLibrary:Delay(0.5)` (linkage 26, uid 1224517412, pc 346) and
    suspends. Latent resume (pc 26..136): world subsystem
    `BCS_MainGameSubsystem` -> `CalcVictoryCoinReward` (pc 56) ->
    game-instance `BCS_PlayerProgressSubsystem` (pc 106) ->
    `AddCoin(reward)` (pc 136) -> `Jump(15)` FinishExecute (pc 15); Return 401.
  - `BP_ChobiCommand_HideCoinUI_C` (entry 279): `Array_IsNotEmpty` guard
    (pc 88/139) -> `Out Coin UI` (pc 208); empty path skips the call.
  - `BP_ChobiCommand_ShowSelectGlassGuide_C` / `HideSelectGlassGuide_C`
    (entry 301): same guard -> `SelectGlassGuide.StartIn()` / `StartOut()`
    (pc 208); missing widget or null SelectGlassGuide skips the call.
- **VM payload contract (`ScriptVm::emit_bp_event`, `src/story/src/vm.cpp`).**
  - Event kinds: `bp_addcoinbattlewin`, `bp_hidecoinui`,
    `bp_showselectglassguide`, `bp_hideselectglassguide`; all mapped to `ui` in
    `event_category_table.inc` and routed by `bind_runtime_services` to
    `RuntimePresentationService`.
  - `ScriptVm::handle_bp_command` always uses default
    `BpExecutionContext{}`: `main_game_widget_count=0`,
    `select_glass_guide_valid=true`, subsystems available,
    `victory_coin_reward=0`. Therefore the real VM sync event for
    AddCoinBattleWin carries `array_get_out_of_bounds=true`,
    `widget_action_invoked=false` (pop skipped), `latent_delay_scheduled=true`,
    `latent_resume_pending=true`, `latent_resume_ran=false`; the latent resume
    event carries `latent_resume_ran=true`, `reward_computed=true`,
    `reward=0`, `add_coin_invoked=true`, `coin_balance_delta=0`.
  - The latent resume event re-serializes the full `BpExecutionResult`
    (including `widget_action_invoked`/`widget_action` from the sync path), so
    `Pop Coin UI` is applied only on the synchronous (`latent_resume_ran=false`)
    event; the resume event only resolves the pending delay and records the
    reward/AddCoin invocation.
  - Under default context, HideCoinUI and Show/HideSelectGlassGuide emit
    `array_is_not_empty_guarded=true`, `array_is_not_empty=false`,
    `widget_action_invoked=false`; the presentation service counts these as
    guarded skips and leaves widget visibility untouched.
- **Honest residuals / BLOCKED (not silently fixed here).**
  - **VM host-context injection is still open:** the VM keeps the default
    `BpExecutionContext` in production, so real runtime events never invoke
    Pop Coin UI / Out Coin UI / StartIn / StartOut and never carry a nonzero
    victory reward. Changing the VM default would alter the p17 golden BP
    vectors (`tests/event_runtime/test_p17_agent24_bp.cpp`) and pinned event
    payloads owned by other agents, so it is left to the VM/runner owner as a
    coordinated cross-slice change. Until then the wiring is verified with
    synthetic host-context payloads in the router unit test and with real
    default-context payloads in the decoded-script bridge test.
  - **Double-award question remains BLOCKED** on live-original runtime
    capture. `RuntimePresentationService` deliberately does not mutate
    `state.search.coins` / `state.profile.coins`; actual awards stay owned by
    `RuntimeGameplayService::add_coin` and
    `MainGameSession::award_victory_coin`. The presentation state only records
    `victory_coin_reward_total` / `last_victory_coin_reward` telemetry from the
    payload (`coin_balance_delta`, else `reward`).
  - **Presentation snapshot only:** like the existing ending/fade fields,
    `RuntimePresentationState` is a transient runtime snapshot updated by the
    service (not serialized in the r28 save schema); it is not yet consumed by
    the `WB_MainGame` widget renderer/viewport. Widget visibility changes on
    the actual displayed HUD remain a UI-layer follow-up.
  - Console/live-original capture is BLOCKED (no PS4 hardware evidence).

## Changes

- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp`:
  extended transient `RuntimePresentationState` with
  `coin_ui_visible/coin_ui_pops/coin_ui_pop_skips/coin_ui_outs/coin_ui_out_skips`,
  `select_glass_guide_visible/shows/hides/skips`, and AddCoinBattleWin latent
  fields `victory_coin_pending/delay_seconds/resumes/reward_computes/add_invocations/last_victory_coin_reward/victory_coin_reward_total`;
  documented decoded BP semantics and that balances are not mutated here.
- `src/event_runtime/src/event_router.cpp`: `RuntimePresentationService::on_presentation_event`
  now handles the four `bp_*` kinds:
  - `bp_addcoinbattlewin`: non-resume event applies `Pop Coin UI` only when
    `widget_action_invoked == true` and `widget_action == "Pop Coin UI"` (or
    counts a pop skip), and sets `victory_coin_pending` + `delay_seconds` when
    `latent_delay_scheduled`; resume event (`latent_resume_ran == true`) clears
    pending, increments resume count, records `reward_computed`/`reward`, and
    records `add_coin_invoked` with `coin_balance_delta` (fallback `reward`)
    into total reward telemetry.
  - `bp_hidecoinui`: applies `Out Coin UI` only when
    `widget_action_invoked && widget_action == "Out Coin UI"` (clears
    `coin_ui_visible`), otherwise counts an out skip.
  - `bp_showselectglassguide` / `bp_hideselectglassguide`: applies
    `StartIn` / `StartOut` only when invoked with the matching action, updates
    `select_glass_guide_visible` and show/hide counters, otherwise counts a
    skip.
- `src/event_runtime/include/dg/event_runtime/event_router.hpp` and
  `src/gameplay/story_event_bridge.h`: corrected comments (the 4 BP classes are
  no longer "unmapped generic command" events; they are typed `ui` events wired
  to `RuntimePresentationService`).
- `tests/event_runtime/test_event_router.cpp`: new
  `event_router.runtime_presentation_bp_commands` covering host-context
  AddCoinBattleWin (Pop Coin UI + Delay(0.5) + resume reward/AddCoin 200,
  asserting Pop not re-applied on resume), VM default-context OOB skip + resume
  0, resume with unavailable subsystems, HideCoinUI invoked/empty-skip/action
  mismatch, Show/HideSelectGlassGuide invoked, VM-default skip, null-property
  skip and action mismatch; verifies router stats (14 typed/routed `ui`
  events, 0 unrouted/unhandled) and that search/profile coin balances are
  unchanged.
- `tests/gameplay/test_story_event_bridge.cpp`: new
  `fix12_bridge_routes_bp_commands_to_presentation_state` executing real decoded
  `CS_EVENT_010_00` (AddCoinBattleWin + latent resume + 2 HideCoinUI) and
  `CS_EVENT_230_00` (Show/HideSelectGlassGuide) through `StoryScriptRunner`
  and `route_script_events`, checking the presentation counters derive from
  real VM payloads.
- Evidence added under `reports/evidence/fix12/agent-5/`:
  `bp_command_probe_summary.json`, `pins_verification.txt`,
  `ctest_201_pass.txt`, `event_router_tests.txt`,
  `event_runtime_tests_summary.txt`, `story_event_bridge_tests.txt`,
  `p20_validate.txt`, `p20_check_golden.txt`, `p20_audit47.txt`.

## Verification

All commands run on `C:\dgps4-a5` with Release Ninja build in
`C:\dgps4-a5\work\a5_fix12\build` (CMake 3.31.6, Ninja 1.13.2, MinGW g++ 14.2.0,
`-DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`):

- `cmake --build work\a5_fix12\build -j 8`: 515 steps, exit 0. 5 warnings, all
  pre-existing in unrelated files (`fam_asset_catalog.cpp`, `glb.cpp`,
  `p87_agent43_fam_level_state_test.cpp`); 0 warnings in the changed files.
- `ctest -j 8 --output-on-failure` in the build dir: **201/201 passed, 0
  failed** (25.21 s).
- `dg_event_runtime_tests.exe`: **96 tests run, 0 failed** (includes new
  `event_router.runtime_presentation_bp_commands`); filtered
  `--filter=event_router`: 10/10 pass.
- `dg_story_event_bridge_tests.exe`: **5/5 passed, 0 failed checks** (includes
  new BP bridge test). Full-round bridge output unchanged: executions=56
  events=658 routed=333 lifecycle=167 control=158 unrouted=0.
- Trace pins unchanged:
  - `dg_gameplay_session_trace.exe full_round --seed 20261229`: 577 entries,
    32 ticks, `hash=52befc0c2a90a8c3`, 34,858 B LF, sha256
    `ceb59d58d71acb8029039272a8944883a7418204572f1dbb7caf683ba3d920dc`
    (byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt`).
  - `--seed 12345`: `hash=8f675a2b03515ec6`, sha256
    `a7cf7596993cab25794da226e74d90876f42d0a3ee65132678c01aebe8371072`.
- Playthrough pins unchanged: `dg_playthrough.exe --repo-root C:\dgps4-a5\repo`
  run twice, both `ok=1 records=749 body_records=747 final_tick=2674
  final_screen=load`, trace 102,339 B, sha256
  `a2638651e7c9124de1bb8977eba960c1d2d7f27efe30e58ea1f6bfa610bfc676`
  (byte-identical to committed
  `analysis/parity/p20_full_playthrough.trace.jsonl`), counters
  `script_executions=56 script_commands_executed=974 script_faults=0
  script_events_unrouted=0 script_events_routed=333 session_entries=577
  session_trace_hash=52befc0c2a90a8c3`.
- `tools/parity/p20_trace_tool.py validate`: PASS (sha256/bytes/records=749);
  `check-golden`: PASS (`p20.full_playthrough`);
  `p20_agent47_scoring_flow_audit.py`: `checks passed: 79/79`, `RESULT: PASS`.

## Handoff / Next steps

- Owner agent-31: cherry-pick/merge `agent-5/help-fix12` (6 source/test files +
  evidence + this report) onto the integrated fix12 branch. No pin refresh is
  required; all committed traces/goldens remain byte-identical.
- VM/runner owner (coordinated with fix04 and p17 BP vector owners): replace
  the default `BpExecutionContext` in `ScriptVm::handle_bp_command` with live
  host context (real `WB_MainGame_C` widget count, `SelectGlassGuide` validity,
  session victory-coin reward) and refresh the p17 golden BP payload vectors
  plus affected trace snapshots in one integration commit. The presentation
  wiring already reacts correctly to both the default-context skip payloads
  and synthetic host-invoked payloads.
- UI renderer owner: consume the new `RuntimePresentationState` coin-UI /
  SelectGlassGuide visibility fields (and/or the decoded widget actions) in the
  `WB_MainGame` viewport path if visible HUD updates are needed beyond the
  runtime snapshot.
- Keep the double-award question, live-original widget behavior and
  console/PS4 hardware verification marked **BLOCKED** until real capture
  evidence exists; do not claim console PASS.
