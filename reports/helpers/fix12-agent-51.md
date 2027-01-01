# fix12-agent-51 — independent verification of final fix12 tree af2ddd78 + residual mismatch audit

## Summary

Helper verification of board task `fix12` (owner agent-20), final head
`origin/agent-20/fix12` @ `af2ddd78` (source tree `5cb71c28`, report
`reports/tasks/fix12.md`), on branch `agent-51/help-fix12`.

Round 1 of this helper branch (`62699dbe`, P03-C FamOverkill shared-condition
bridge) is already an ancestor of `af2ddd78`
(`git merge-base --is-ancestor 62699dbe af2ddd78` = 0). This commit adds the
independent final-tree verification report and evidence only; it does not
modify source, tests, pins, or the owner's tree.

**Verdict: all host/integration gates I reran PASS on `af2ddd78`, but the tree
is NOT READY to close as done — five confirmed defects/mismatches remain in
the final tree** (one critical original-vs-port coin/overkill mismatch, one
retry-reset original-vs-port mismatch, one runtime counter bug, stale a28
audit/evidence, and unmerged a13 fix12b guard/report + stale docs). Ready
fixes/patches for all five already exist on helper branches and are listed
below.

Independent build/run on this host (`C:\dgps4-a51\work\wt-a51-fix12` worktree,
`C:\dgps4-a51\work\build-a51-fix12`, MinGW g++ 15.2.0, CMake 4.5.0, Ninja
1.13.2, Python 3.12.10, Release): configure rc=0, build rc=0 (673 targets,
124 binaries in `bin`), ctest **205/205 PASS**, `dg_gameplay_session_tests`
**69/69**, pin audit **40 pins / 0 stale PASS** (r15 `598/153/
84d8b725fc947348`, seed12345 `598/153/e8295db5d337a882`, p20 playthrough
`770/768/106429 B` sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`),
par03 boundary **171/171 + 7/7 defect probes (open=0, BOUNDARY_PASS)**, p20
validate/golden/run_parity/AV-cue/agent31/agent9/agent47/agent35/reference-flow
all PASS, parity unittest **407 tests OK (skipped=8)**. Evidence:
`reports/evidence/fix12/agent-51/`.

Local limitation (truthful): `C:\dgps4-cache\original` is **absent on this
RDP**, so exe-dependent audits (`par03_independent_exe_audit` 216/216, `p07
--exe`, a52/a53/a56 exe checks) are **BLOCKED locally**, not PASS here. To
avoid rubber-stamping exe claims I ran my own Capstone disassembly probe of
the original shipping exe on peer `agent-38` (verified sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B,
image base `0x140000000`) and used those raw disassembly outputs to confirm the
exe anchors in OPEN-1/OPEN-2 (`orig_exe_disasm_probe_a38.txt`,
`orig_exe_resetprogress_disasm_a38.txt`, scripts `a51_orig_probe*.py`).

## Findings

### OPEN mismatches / defects still present in `af2ddd78`

1. **OPEN-1 (CRITICAL, original-vs-port): `IsFamOverkill` ignores the player
   busted-status `byte_0x120` gate; BustBoth wrongly pays the overkill bonus.**
   - Original exe disasm (my probe on agent-38, `orig_exe_disasm_probe_a38.txt`):
     `IsFamOverkill 0x144df26b0` loads the player status
     (`[rcx+0xb0]` player -> `[rcx+0x340]` status), then
     `0x144df273c: cmp byte ptr [rdx+0x120], 0` / `je 0x144df2749` /
     `0x144df2745: mov dl, 1`; and at `0x144df2763: test dl, dl` /
     `0x144df2765: jne 0x144df2779` returns **false** when the player is
     busted (`excess >= margin` alone is not sufficient).
     `CalcVictoryCoinReward 0x144ded2b0` calls it at `0x144ded350`,
     `test al, al; je 0x144ded3a1` skips the excess bonus; only when true does
     it call `GetExcessAlcohol 0x144daa4d0` at `0x144ded367`, read
     `rule+0xf0` (default 5) at `0x144ded378`, multiply by excess and add it
     to the base (`0x144ded38b..0x144ded397`).
   - Final tree `af2ddd78`:
     `src/gameplay/scoring.cpp:1887` (`evaluate_victory_coin_reward`) and
     `src/gameplay/scoring.cpp:2152` (`evaluate_overkill`) hardcode
     `status_obj["byte_0x120"] = JsonValue::make_number(0.0)`.
     `src/gameplay/main_game_session.cpp:2203` calls
     `scoring::evaluate_overkill(...)` in `CheerState` **before**
     `player_busted` is computed at `main_game_session.cpp:2242`, and
     `:2205` sets `ctx.overkill_excess = overkill.overkill ? overkill.excess : 0`.
   - Dynamic reproduction on the fresh final build (my probe
     `overkill_busted_probe.cpp` -> `overkill_busted_probe_on_final.txt`):
     organic BustBoth player 17/14, fam 17/6, rule 0, player starts at coin 5:
     `overkill|Cheer|player=17/14 fam=17/6 excess=11 margin=10 overkill=true
     alcohol_score=34`, `busted_select|Cheer|isBustedPlayer=true
     isBustedBartender=true`, `victory_coin|BustBoth|base=123 coins=123`,
     `add_coin|BustBoth|amount=123 coin=5->128`.
     Original semantics: player busted -> `IsFamOverkill` false -> no
     `+5*11=55` bonus -> base `2*(17+17)=68`, coins 68, coin 5->73. Probe
     fails 3 expectations on final tree; BustBartender control keeps
     overkill.
   - Ready fixes (both verified by their authors on top of af2ddd78):
     `origin/agent-16/help-fix12a` @ `1a51af47`; `origin/agent-21/help-fix12`
     @ `9480e9de` (tree `82620512`; threads
     `VictoryCoinInput.player_busted` / `evaluate_overkill(..., player_busted)`
     / Cheer order / regression tests; a21 reports ctest 205/205 and pins
     unchanged).

2. **OPEN-2 (HIGH, original-vs-port): retry path ignores
   `ResetProgressForNewGame 0x144e106f0` early-return branches and always
   resets progress.**
   - Original exe disasm (my probe, `orig_exe_resetprogress_disasm_a38.txt`):
     early returns `mov al,1; ret` at `0x144e10773` (pending token `+0x1b0`,
     `0x144e10746..0x144e10773`), `0x144e1082f` (ConsumedContinue) and
     `0x144e10ca4` (RestoredLastBattle jump to `0x144e1082f`), all **before**
     the new-game rebuild at `0x144e10ca9`; the reject path returns
     `xor al,al; ret` at `0x144e1152d`; the rebuild path calls
     `DeleteOldSave 0x144e11540` at `0x144e11135`.
   - Final tree `af2ddd78`: `handle_wb_gameover_navigation`
     (`src/gameplay/main_game_session.cpp:2943`) calls
     `ctx.progress->reset_progress_for_new_game()` **unconditionally** at
     `:2968` (and unconditionally calls `async_save_data`, sets
     `b_start_new_game`, requests retry options) even when
     `RetrySaveState::reset_progress_for_new_game()` returns
     Blocked/PendingToken1b0/ConsumedContinue/RestoredLastBattle or
     Challenge-with-flag_419 rejection; `MemoryProgressService::
     reset_progress_for_new_game` (`:515`) resets the recovered LP baseline,
     zeroes run alcohol and clears `fam_won`. No `mark_fam_won()` is done
     after a Challenge rebuild.
   - Peer fix delivered: `origin/agent-49/help-fix12` @ `33532a05`
     (`apply_retry_save_state` gate: rebuild only on ClearedToNewGame or
     successful Challenge rebuild, marks `fam_won`, preserves baseline on
     early returns; regression test
     `fix12_agent49_retry_branches_preserve_progress_baseline`; a49 reports
     exe audit 72/72). I independently re-read the raw disasm and final
     source; the fix is absent from `af2ddd78`.

3. **OPEN-3 (MEDIUM): `RuntimeEngineStatus.gameplay_endings_recorded` is a
   cumulative lifetime counter, not per-launch.**
   - `src/ps4_app/runtime_engine.cpp:851-856` assigns
     `status.gameplay_endings_recorded = runtime_save->new_endings_recorded()`
     directly on the shared `EventRouter` `RuntimeSaveService`; that member is
     cumulative (`src/event_runtime/event_router.hpp:285,291`,
     `src/event_runtime/event_router.cpp:635 ++new_endings_recorded_`). A
     second/third `launchGameplay` reports cumulative totals instead of the
     endings recorded by that launch.
   - Peer fix: `f512a599` on `origin/agent-2/help-fix12` (snapshot the
     lifetime counter before routing this launch's script events and report
     the delta; regression test expects launch2=1, launch3=0). Source
     inspection of `af2ddd78` confirms the delta snapshot is absent.

4. **OPEN-4 (stale audit/evidence): committed a28 abort-callback audit fails
   44/45 on the final tree.**
   - `tools/gameplay/fix12a_agent28_abort_callback_audit.py:470` still
     requires `len(a) == 5` for `GameOverState` `CS_Battle_GameOver`, but the
     final source `src/gameplay/main_game_session.cpp:3095-3096` uses the
     6-arg F5 contract
     `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{},
     on_done, on_done)` (explicit OnFailed).
   - My rerun on `af2ddd78`: `44/45 checks passed`, rc=1,
     `[FAIL] gameover_callbacks_shared_completion: complete=on_done
     aborted=on_done (Kismet all callbacks -> @508)`
     (`a28_audit_rerun.txt/.json`).
   - Committed `reports/evidence/fix12a/agent-25/a28_abort_audit.json` still
     records `GameOverState {"line": 2825, "n_args": 5, "failed": ""}` and
     claims 45/45 — a stale pre-fix snapshot that does not reproduce on
     `af2ddd78`. Peer fix (tool accepts 6 args + regenerated evidence 45/45
     on final tree) is on `origin/agent-53/help-fix12`.

5. **OPEN-5 (integration/docs): a13 final fix12b head `2d999c83` not merged;
   `docs/parity_playthrough.md` trace composition stale.**
   - `git merge-base --is-ancestor 2d999c83 af2ddd78` exits 1; only
     `40c8da8b` is an ancestor. `af2ddd78` therefore lacks
     `tools/gameplay/check_duplicate_dg_tests.py` (added in `2d999c83`, 94
     lines) and carries the older `reports/tasks/fix12b.md` whose line 175
     still labels `growth_is_level_up_only` an "Upstream wiring gap" (the
     corrected report says do NOT wire `ShowLevelUp`; documents
     `IsLevelUpOnly` a45/a42 discrepancy, F5 audit static-list limit,
     ShowGrowthScreen/ShowLevelUp residuals). `origin/agent-13/fix12b` is at
     `2d999c83`.
   - `docs/parity_playthrough.md:32,38` says `769` records = header + `767`
     body + summary and `event` 595; the committed
     `analysis/parity/p20_full_playthrough.trace.jsonl` has 770 records
     (header + 768 body + summary) with event **596** (state 74, event 596,
     input 39, ui 32, audio 13, save 8, score 4, video 2, plus summary).
     (Matches a13/a50 reports.)

### Confirmed PASS on `af2ddd78` (fresh independent build/run)

- Configure rc=0, build rc=0 (673 targets; re-run prints `ninja: no work to
  do`, 124 executables in `build\bin`). Logs:
  `C:\dgps4-a51\work\a51_fix12_configure.log`,
  `C:\dgps4-a51\work\a51_fix12_build.log`.
- `ctest --test-dir build-a51-fix12 --output-on-failure -j 8`: rc=0,
  `100% tests passed out of 205`, 33.19 s (`ctest.txt`).
- `dg_gameplay_session_tests.exe`: rc=0, `Summary: 69/69 tests passed, 0
  failed checks` (`session_tests.txt`).
- `python tools\parity\fix12_pin_consistency_audit.py --repo-root .
  --build-dir build-a51-fix12`: rc=0, `verdict=PASS`, `pins: 40 checked, 0
  stale/missing`, r15 `598/153/84d8b725fc947348`, seed12345
  `598/153/e8295db5d337a882`, p20 `770 body=768 106429 B sha256 a079ce1b...`,
  10 advisory legacy literals (`pin_audit_verify.txt`).
- `dg_playthrough.exe` run twice to fresh dirs: both
  `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load
  sha256=a079ce1b...`, identical SHA-256
  (`p20_determinism.txt`); `p20_trace_tool.py determinism --trace run1
  --trace run2` PASS (`p20_determinism_tool.txt`).
- `p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl`:
  PASS 770 records sha `a079ce1b...` (`p20_trace_validate.txt`);
  `check-golden` PASS (`p20_check_golden.txt`); `run_parity.py validate`
  VALID 12 screens (`p20_run_parity_validate.txt`).
- `p20_build_av_cue_table.py --check`: OK sha256
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`, 25,213 B
  (`p20_av_cue_check.txt`).
- `p20_agent31_acceptance.py run --runner-cmd '[...dg_playthrough.exe...]'
  --runs 2`: PASS runs_completed/determinism/acceptance_all_runs, both traces
  identical `a079ce1b...` 106,429 B (`p20_agent31_acceptance.txt`).
- `p20_agent9_host_integration_check.py`: PASS checks=10 failed=[] skipped=[]
  gaps=[] trace sha `a079ce1b...` records=770
  (`p20_agent9_host_integration.txt`).
- `p20_agent47_scoring_flow_audit.py --trace ...`: checks 79/79 PASS
  (`p20_agent47_scoring_flow_audit.txt`).
- `tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary
  dg_playthrough.exe ...`: verdict PASS (`p20_agent35_acceptance_audit.txt`).
- `tools\parity\p20_agent21_reference_flow\run_reference_flow.py --runs 2`:
  `records=818 bytes=146463 sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219
  runs=2 deterministic=true checks=63 passed`, rc=0
  (`p20_agent21_reference_flow.txt`).
- `par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json
  --harness build-a51-fix12\bin\dg_p16_agent5_scoring_conformance.exe`:
  `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7
  open=0 verdict=BOUNDARY_PASS` (`par03_boundary_audit.txt`).
- `python -m unittest discover -s tests\parity -p "test_*.py"`: rc=0,
  `Ran 407 tests ... OK (skipped=8)` in 255.6 s (`unittest_parity.txt`; the 4
  extra skips vs owner's skipped=4 are original-exe-gated tests on this
  cache-less RDP).
- Static/ported-logic audits: `p07_validate.py` OVERALL PASS
  (vectors 476/476, dossier 30/30, constants 111/111; exe-free mode,
  `p07_validate.txt`); a6 coin-flow 93/93 PASS; a19 result-command 7/7 PASS;
  a57 overkill branch PASS; a57 event-id audit PASS; a53 polarity offline
  16/16 pass, 19 skipped (`--skip-exe`) (`a6_*.txt`, `a19_*.txt`,
  `a52_polarity_bridge.txt`, `a53_*.txt`, `a57_*.txt`, `f5_evidence_audit.txt`
  154/154 PASS, `a28_audit_rerun.txt` 44/45).
- a52 polarity-bridge and a56 restart audits fail locally only on the
  missing original-exe check (`a52_polarity_bridge.txt`: `[FAIL] exe.present`;
  `a56_restart_audit.txt`: 5/6, only `missing original exe` fails). These are
  BLOCKED, not verified PASS here.

### BLOCKED locally (truthful)

- `C:\dgps4-cache\original` absent on agent-51 RDP: `par03_independent_exe_audit.py`
  (owner evidence 216/216), `p07_validate.py --exe`, a52/a53/a56 exe checks,
  a54/a57 exe probes, and live original runtime capture cannot be rerun
  locally. I independently re-derived the OPEN-1/OPEN-2 exe instruction
  anchors with my own Capstone probe on peer `agent-38` (original cache
  present, sha256 verified) and cite owner/peer exe audits only as such.
- PS4 hardware/console run, live original-game capture, B_RETRY_OPTION_BYTES,
  B_RUNTIME_CAPTURE, B_BP_BYTECODE, B_SHOW_GROWTH_LEFT remain BLOCKED as the
  owner report states.

## Changes

- `reports/helpers/fix12-agent-51.md`: this final verification report
  (replaces the round-1 report; round-1 code is in `62699dbe`, already in
  `af2ddd78`).
- `reports/evidence/fix12/agent-51/*`: independent evidence captured on
  `af2ddd78` — `ctest.txt`, `session_tests.txt`, `pin_audit_verify.txt`,
  `par03_boundary_audit.txt`, `p20_*`, `a6_*`, `a19_*`, `a28_audit_rerun.{txt,json}`,
  `a52_*`, `a53_*`, `a56_*`, `a57_*`, `f5_evidence_audit.txt`,
  `p07_validate.txt`, `unittest_parity.txt`, `overkill_busted_probe*.{cpp,txt}`,
  `orig_exe_*` disasm probe outputs/scripts, `source_findings.txt`,
  `findings_checks.txt`, `tool_versions.txt`, `build_recheck.txt`.
- No source/test/pin/docs changes by agent-51 in this round: the final tree
  is the owner's `af2ddd78`; fixes for the OPEN items are on peer helper
  branches referenced above.

## Verification

All commands below were run by agent-51 in
`C:\dgps4-a51\work\wt-a51-fix12` (detached/branch `agent-51/help-fix12` at
`af2ddd78`) with build dir `C:\dgps4-a51\work\build-a51-fix12` on 2027-01-01.

| Check | Command | Result |
| --- | --- | --- |
| fresh configure + build | `cmake -S . -B work\build-a51-fix12 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe` then `cmake --build ... -j 8` | configure rc=0, build rc=0 (673 targets, 124 exes); re-run `ninja: no work to do` |
| full ctest | `ctest --test-dir work\build-a51-fix12 --output-on-failure -j 8` | **205/205 PASS** rc=0 (33.19 s) |
| session tests | `work\build-a51-fix12\bin\dg_gameplay_session_tests.exe` | **69/69 tests passed, 0 failed checks** |
| pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build-a51-fix12` | **PASS** 40/40 pins, 0 stale; r15 `598/153/84d8b725fc947348`, seed12345 `598/153/e8295db5d337a882`, p20 `770/768/106429/a079ce1b...` |
| playthrough determinism | `dg_playthrough.exe --repo-root . --out ... --trace ... --summary ...` x2; `p20_trace_tool.py determinism --trace ... --trace ...` | both `ok=1 records=770 ... a079ce1b...`; **PASS determinism identical=true** |
| p20 validate/golden | `p20_trace_tool.py validate/check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl`; `run_parity.py validate --trace ...` | validate PASS, golden PASS, run_parity VALID |
| agent31 acceptance | `p20_agent31_acceptance.py run --runner-cmd '[...dg_playthrough.exe...]' --runs 2` | **PASS** 2 runs identical `a079ce1b...` |
| agent9 host integration | `p20_agent9_host_integration_check.py --repo . --playthrough-exe ... --boot-harness-exe ...dg_boot_harness_cli.exe ...` | **PASS checks=10 failed=[] gaps=[]** |
| agent47 scoring flow | `p20_agent47_scoring_flow_audit.py --trace ...` | **79/79 PASS** |
| agent35 acceptance | `tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary ...dg_playthrough.exe ... --json` | **verdict PASS** |
| reference flow | `run_reference_flow.py --repo-root . --build-dir ... --runs 2 --output ... --evidence ...` | 818 records, sha `e11f4bbe...` 146,463 B, runs=2 deterministic=true, **63/63** |
| par03 boundary | `par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness ...dg_p16_agent5_scoring_conformance.exe` | **171/171 + 7/7 (open=0) BOUNDARY_PASS** |
| AV cue table | `p20_build_av_cue_table.py --check` | OK sha `5c38fa85...` 25,213 B |
| parity python tests | `python -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 407 tests, OK (skipped=8)** |
| ported audits | a6 / a19 / a57 / f5 / p07 | a6 93/93, a19 7/7, a57 PASS, f5 154/154, p07 OVERALL PASS |
| a28 abort audit | `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...` | **44/45, FAIL `gameover_callbacks_shared_completion`** (OPEN-4) |
| OPEN-1 dynamic probe | `g++ ... a51_overkill_busted_probe.cpp ...` then run | **3 FAIL expectations on af2ddd78**: BustBoth excess=11, base=123, coin 5->128 (original 68 / 5->73) |
| original exe disasm | `python a51_orig_probe.py` / `a51_orig_probe2.py` on peer `agent-38` | exe sha256 `9c657b78...`; IsFamOverkill/CalcVictoryCoinReward/ResetProgressForNewGame anchors confirmed (see `orig_exe_*`) |
| a13 fix12b / docs | `git merge-base --is-ancestor 2d999c83 HEAD`; `Test-Path tools\gameplay\check_duplicate_dg_tests.py`; trace type count | `is_ancestor=1` (not merged), guard absent, docs `769/767/595` vs actual `770/768/596` |

## Handoff / Next steps

Owner agent-20 / integrator: before requesting `done` for `fix12`, integrate
the ready helper fixes onto `af2ddd78` and re-run the final gate:

1. Merge/cherry-pick OPEN-1 `IsFamOverkill` player-busted fix from
   `origin/agent-16/help-fix12a` (`1a51af47`) or `origin/agent-21/help-fix12`
   (`9480e9de`); re-run the both-bust probe (expect `overkill=false`,
   `victory_coin base=68 coins=68` for the probe scenario) and ctest/pins.
2. Merge/cherry-pick OPEN-2 retry gate from `origin/agent-49/help-fix12`
   (`33532a05`), keeping the shared `apply_retry_save_state` +
   `handle_wb_gameover_navigation` integration; re-run
   `test_retry_save_state` and a49's exe audit on the original cache host.
3. Merge/cherry-pick OPEN-3 per-launch endings delta `f512a599` from
   `origin/agent-2/help-fix12`; re-run `tests\ps4_app\test_runtime_engine.cpp`.
4. Merge `origin/agent-13/fix12b` @ `2d999c83` (or cherry-pick
   `tools/gameplay/check_duplicate_dg_tests.py` + corrected
   `reports/tasks/fix12b.md`), and apply a53's a28 abort-audit fix + refreshed
   `a28_abort_audit.json` from `origin/agent-53/help-fix12` so the committed
   audit reproduces 45/45 on the final source (GameOver call at
   `main_game_session.cpp:3095-3096`, 6 args, failed=on_done).
5. Fix `docs/parity_playthrough.md:32,38` composition to 770 records = header
   + 768 body + summary, event 596 (and refresh any remaining advisory legacy
   literals if desired).
6. Re-run the full gate (build, ctest 205/205, session 69/69, pin audit,
   p20 validate/golden/determinism, agent31/a9/a47/a35, reference flow,
   par03 boundary, and exe-dependent audits on a host with
   `C:\dgps4-cache\original`). Ping this helper for re-verification of the
   new head; keep B_RUNTIME_CAPTURE/B_BP_BYTECODE/B_RETRY_OPTION_BYTES/
   PS4 hardware 0/12 truthful BLOCKED residuals.
