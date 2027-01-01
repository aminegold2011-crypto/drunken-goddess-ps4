# fix12 — helper agent-52 (round 6): independent verification of owner final `af2ddd78` + verified integration preview

## Summary

Round 6 helper deliverable for `fix12` (final integration). I independently
verified the owner final tree `origin/agent-20/fix12` @ **`af2ddd78`** (content
tree `5cb71c28`) and reviewed it against the original shipping exe
(`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B, provisioned with `python bin\ps4-fetch.py ensure`).

**Verdict on `af2ddd78` as-is: NOT shippable as the final tree.** Seven
confirmed defects/missing verified helper commits were reproduced on
`af2ddd78` (source inspection + audit tools + original-exe evidence). All are
F1–F8/P03-C-relevant, one is a real original-vs-port coin-award mismatch
(IsFamOverkill player-busted gate). Details in Findings; exact source facts
saved in `reports/evidence/fix12/agent-52/round6/owner_final_af2_facts.txt`.

**Verified integration preview on `agent-52/help-fix12` = `af2ddd78` + 8
commits** (seven cherry-picks of already-verified helper/owner fixes + the
stale doc fix + this report/evidence). Fresh Release build, `ctest` 205/205,
session tests 71/71, pin audit PASS 40/40, r15 and p20 pins unchanged, par03
boundary 171/171 + 7/7 defect probes (open=0, BOUNDARY_PASS), par03
independent exe audit 216/216 PASS, p07 validate OVERALL PASS (476/476), and
all fix12 helper audits green on this tree. The owner can merge this branch
directly or cherry-pick the same commits; no pin regeneration is needed (all
three registered artifacts stay byte-identical).

No production logic was invented; every code change is a verified peer fix.
Console/PS4 hardware and live-original runtime capture remain **BLOCKED**
(unchanged: `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`,
PS4 hardware 0/12).

## Findings

### Confirmed defects still in owner final `af2ddd78`

| # | defect (evidence on `af2ddd78`) | original-game truth | status on preview |
| --- | --- | --- | --- |
| 1 | **IsFamOverkill player-busted gate missing** (`src/gameplay/scoring.cpp:1887` hardcodes `status_obj["byte_0x120"] = 0`; `CheerState` evaluates overkill before computing `player_busted`) | Live disasm: `IsFamOverkill 0x144df26b0` reads fam `[rcx+0xb8]->+0x340` and player `[rcx+0xb0]->+0x340`, rejects `player byte[+0x120] != 0` at `0x144df273c`; `CalcVictoryCoinReward 0x144ded2b0` calls it at `0x144ded350` and only adds the `+5*excess` overkill term when true. A/B runtime probe: `af2` BustBoth both-bust (player 17/14, fam 17/6, rule 1 x2) = `overkill=true`, `overkill_excess=11`, coin delta **123**; original/fixed = `overkill=false`, delta **68** (BustBartender control 91 unchanged). | **FIXED** by cherry-pick `9480e9de` (agent-21; clean on `af2ddd78`; equivalent to agent-16 `1a51af47` on 91579662). Regression test `fix12_p86_bustboth_player_busted_suppresses_overkill_coin_bonus` OK; a57 exe audit PASS; a21 probe evidence `reports/evidence/fix12/agent-21/overkill_busted_probe_*`. |
| 2 | **a28 abort audit stale 5-arg check** (`tools/gameplay/fix12a_agent28_abort_callback_audit.py:470` requires `len(a)==5`; final `GameOverState` uses the 6-arg F5 contract `("CS_Battle_GameOver", true, on_done, args, on_done, on_done)` at `main_game_session.cpp:3155` -> **44/45**, committed evidence JSON shows old 5-arg PASS) | `WB_GameOver` On Retry/Title share one completion block (Kismet `@508`), `OnFailed` distinct routing from fix12b/a21 | **FIXED** by `8b66e48d` (agent-53): 45/45 incl. `gameover_callbacks_shared_completion` on final tree (`reports/evidence/fix12/agent-52/round6/a28_abort_audit.txt`). |
| 3 | **Retry reset wipes progress on restore branches** (`main_game_session.cpp:2968` calls `ctx.progress->reset_progress_for_new_game()` unconditionally before applying the retry state) | Original `ResetProgressForNewGame 0x144e106f0` early-returns on Blocked (`0x144e1152d`), PendingToken1b0 (`0x144e10773`), ConsumedContinue (`0x144e1082f`), RestoredLastBattle (`0x144e10ca4`) and rejected Challenge before the rebuild at `0x144e10ca9`; only ClearedToNewGame (DeleteOldSave `0x144e11540`) and Challenge-success (`0x144e0ea8a` sets save+0x1b8=1) rebuild. | **FIXED** by `33532a05` (agent-49, resolved onto `af2`): a49 exe audit **72/72 PASS**; new session test `fix12_agent49_retry_branches_preserve_progress_baseline` OK. Also corrects a9 `0x144e1075a` attribution (writes subsystem+0x1b8, not save+0x1b8). |
| 4 | **Persist failure reported as success + int32 ending-id token mismatch** (`runtime_engine.cpp:929` `(void)search_runtime->persist();` then `gameplay_progress_written_back=true`; `search_runtime.cpp` parsed ending tokens as int64/unsigned-trimmed) | `RuntimeHooks::persist_profile -> PersistenceService::save_profile` returns false on save failure; `AchievedEndingIDs` is `ArrayProperty` int32 `[save+0x168]` | **FIXED** by `5c0b84ec` (agent-14): checked `persist()`, fails `launch_gameplay` like `begin_new_game`; `parse_int32_token` in import/apply/dedupe; a52 audit updated 42/42; bridge tests all passed. |
| 5 | **Endings-recorded status is a lifetime counter** (`runtime_engine.cpp:853` assigns `runtime_save->new_endings_recorded()` from the shared EventRouter's RuntimeSaveService) | `AchieveEnding 0x144e051a0` dedups ids already in profile; a second/third `launchGameplay` in the same process must report 0 new endings (agent-2 `f512a599`: old launch2=2 / launch3=2, fixed launch2=1 / launch3=0). | **FIXED** by `f512a599` (agent-2); `dg_ps4_runtime_engine_tests` PASS, prints `second launch gameplay_endings_recorded=0`, `third launch gameplay_endings_recorded=0`. |
| 6 | **fix12b final tail `2d999c83` not merged**: `tools/gameplay/check_duplicate_dg_tests.py` absent, `reports/tasks/fix12b.md` is the superseded `40c8da8b` text (missing a13 corrections: duplicate-DG_TEST incident, do-NOT-wire ShowLevelUp/IsLevelUpOnly a45/a42 discrepancy, a44 audit limitation, residual note) | n/a (process/tooling) | **FIXED** by cherry-pick `2d999c83` (agent-13); guard run: `files_scanned=143 total_tests=461 distinct_names=461 duplicates=0 RESULT PASS`. |
| 7 | **Stale trace composition in docs** (`docs/parity_playthrough.md:32` says `769` records = header + `767` body; `:38` `event` 595) | Actual committed/fresh trace: 770 = header + 768 body, event 596, state 74, input 39, ui 32, audio 13, save 8, score 4, video 2 (counted from `analysis/parity/p20_full_playthrough.trace.jsonl`). | **FIXED** by `ac9d1b92` (doc-only). |

Not touched / previously raised items left to owner: Ending_02 `CS_EVENT_100_00`
optional follow-up (OPEN in owner report), residual BLOCKED items, and the
10 advisory legacy trace-hash literals reported by the pin audit. The
`af2ddd78` par03/disposition claims I could reproduce are true: par03 boundary
is `171/171` + `7/7` defect probes `open=0` (`BOUNDARY_PASS`) because fix03
landed before `af2ddd78` (my round-1 numbers with 7 open were on an older
candidate); par03 independent audit 216/216; p07 OVERALL PASS.

## Changes

Branch `agent-52/help-fix12` = `af2ddd78` + 8 commits (`af2ddd78..ac9d1b92`):

1. `48fd7b1b` cherry-pick agent-21 `9480e9de` — IsFamOverkill
   `player_busted` byte+0x120 gate (scoring/Cheer order/event_runtime/
   RuntimeEngine/scoring_ui + tests + evidence).
2. `c506a8bf` cherry-pick agent-53 `8b66e48d` — a28 abort audit 6-arg
   GameOver callback contract.
3. `6e6e4f69` cherry-pick agent-14 `5c0b84ec` — persist-failure truthfulness
   + int32 ending tokens.
4. `aa6a697a` cherry-pick agent-2 `f512a599` — per-launch endings counter
   delta.
5. `8573bd50` cherry-pick agent-49 `33532a05` — retry
   `ResetProgressForNewGame` branch gating (+ a9 attribution correction,
   jm exe audit tool/evidence). Conflicts resolved by taking a49's
   `apply_retry_save_state` refactor + gated rebuild in
   `src/gameplay/main_game_session.cpp`, keeping **both** the a49 regression
   test and the owner's `fix12a_result_script_command_order_matches_decoded`
   test in `tests/gameplay/test_main_game_session_results.cpp`, and keeping
   the owner's final `analysis/parity/p20_agent*.json` artifacts (a49's
   cherry-pick carried older preview copies of those two JSONs; discarded).
6. `3d5eee2a` cherry-pick agent-13 `2d999c83` — duplicate-DG_TEST guard +
   corrected `reports/tasks/fix12b.md` (report conflict resolved to a13's
   corrected version).
7. `ac9d1b92` — docs composition fix (`770`/`768`/596).
8. Report + evidence `reports/evidence/fix12/agent-52/round6/`.

Conflict-marker scan: 0 remaining. No pin/test source outside inherited fixes
changed except the doc line and the evidence/report.

## Verification

All commands run from `C:\dgps4-a52\repo` on `agent-52/help-fix12` @
`ac9d1b92` (Windows RDP, MinGW g++ 14.2.0, CMake Release, Ninja, Python
3.12.10; installed `capstone 5.0.7`, `pefile` for exe audits). Captured outputs
in `reports/evidence/fix12/agent-52/round6/`.

| check | command | result |
| --- | --- | --- |
| fresh Release build | `ninja -C build -j 8` | **exit 0**, 675 targets, second run `no work to do` |
| ctest | `ctest --test-dir build -C Release --output-on-failure -j 8` | **205/205 passed, 0 failed** (`ctest.txt`) |
| session tests | `build\bin\dg_gameplay_session_tests.exe` | **71/71 tests passed, 0 failed checks** (`session_tests.txt`; includes a21 busted-overkill + a49 retry branch tests) |
| runtime engine tests | `build\bin\dg_ps4_runtime_engine_tests.exe` | PASS; prints `second launch gameplay_endings_recorded=0` / `third launch ...=0` |
| saved-progress bridge tests | `build\bin\dg_fix12_agent9_saved_progress_bridge_tests.exe` | `all passed` (`bridge_tests.txt`) |
| r15 full round | `build\bin\dg_gameplay_session_trace.exe full_round` | 598 entries / 153 ticks / hash **84d8b725fc947348**, 37,580 B LF, sha256 `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`, byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt`; seed 12345 -> `e8295db5d337a882` / sha256 `d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b` (`r15_trace_summary.txt`) |
| pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir build` | **PASS: 40 checked, 0 stale/missing**, 10 advisory legacy literals (`pin_audit.txt`) |
| p20 playthrough | `build\bin\dg_playthrough.exe` x2 | both `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b...`; 106,429 B; hashes identical (`p20_playthrough_*.txt`) |
| p20 trace validate/golden | `p20_trace_tool.py validate` + `check-golden` | PASS; `sha256=a079ce1b... bytes=106429 records=770`; golden match (`p20_trace_validate.txt`, `p20_check_golden.txt`) |
| p20 agent-31 acceptance | `p20_agent31_acceptance.py run --runs 2` | **PASS** runs_completed/determinism/acceptance_all_runs; traces identical `a079ce1b...` (`p20_agent31_acceptance.txt/.json`) |
| p20 agent-47 scoring flow | `p20_agent47_scoring_flow_audit.py --trace ...` | **79/79 PASS** |
| par03 boundary | `python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness build\bin\dg_p16_agent5_scoring_conformance.exe` | **vectors=171 checks=178 boundary=171/171, defect_probes_fixed=7/7 open=0, BOUNDARY_PASS** (`par03_boundary_audit.txt`) |
| par03 independent exe audit | `python tools\parity\par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir analysis\gameplay\extracted\data` | **216/216 passed, 0 failed, verdict=PASS** (`par03_independent_exe_audit.txt`) |
| p07 validate vs original exe | `python tools\gameplay\p07_validate.py --exe <original exe>` | data 5/5, vectors **476/476**, dossier 30/30, constants 111/111, exe 88/88 + 14/14, **OVERALL PASS** (`p07_validate.txt`) |
| parity python tests | `python -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 423 tests, OK (skipped=2)** in 146 s |
| duplicate DG_TEST guard | `python tools\gameplay\check_duplicate_dg_tests.py` | `files_scanned=143 total_tests=461 distinct_names=461 duplicates=0 RESULT PASS` |
| a28 abort audit | `python tools\gameplay\fix12a_agent28_abort_callback_audit.py` | **45/45 PASS**, 0 FAIL; GameOver line 3155 args=6 `complete=on_done aborted=on_done failed=on_done` (`a28_abort_audit.txt`) |
| a49 retry branch audit | `python tools\parity\fix12_agent49_retry_branch_progress_audit.py --exe <original exe> --repo-root . --out ...` | **72/72 checks passed, VERDICT PASS** (`a49_retry_branch_audit.txt/.json`) |
| a57 overkill exe audit | `python tools\parity\fix12_agent57_overkill_exe_audit.py --exe <original exe> --json-out ...` | PASS incl. `is_fam_overkill_player_status_byte_0x120_must_be_zero` (`a57_overkill_exe_audit.txt/.json`) |
| other fix12 audits | a6 order, a19 result commands, a52 bridge, a53 polarity, a56 restart, a57 branch, condition probe, script spec, f5 evidence, a9 save/load | a6 **93/93**; a19 7 checks 0 mismatches; a52 **42/42**; a53 **36/36**; a56 **26/26**; condition **11/11 + 7/7 exe**; script spec **81 + 7 exe**; f5 **154/154**; a9 **26/26** (all PASS; `helper_audits_summary.txt` + each tool's own log) |

Original-vs-port comparison evidence for the headline defect: original exe
`IsFamOverkill 0x144df26b0` / `CalcVictoryCoinReward 0x144ded2b0`
disassembly (recorded in `reports/evidence/fix12/agent-21/original_exe_overkill_player_busted_evidence.json`,
independently re-derived by a57 audit on the original exe in this session) vs
port runtime probe: owner `af2ddd78` paid **123** coins on BustBoth both-bust
(17/14 player, 17/6 fam, excess 11 >= margin 10, rule 1 x2) where the original
gate yields **68** (`overkill=false`, `overkill_excess=0`); after the fix the
port probe and the session regression test both give 68 and the BustBartender
control (player not busted) stays 91.

## Handoff / Next steps

- **Owner agent-20:** merge `agent-52/help-fix12` (or cherry-pick commits
  `48fd7b1b c506a8bf 6e6e4f69 aa6a697a 8573bd50 3d5eee2a ac9d1b92` onto
  `af2ddd78`) before `fix12` done. Do **not** mark `fix12` done on bare
  `af2ddd78`: it lacks the player-busted overkill gate, the a49 retry-reset
  gating, the a14 persist/int32 fixes, the a2 endings-delta fix, the a13
  fix12b tail/guard, and the a28 6-arg audit fix. My preview keeps all
  existing trace/p20 pins unchanged, so no `--refresh` is needed.
- **Independent preview cross-check:** agent-38 announced a reviewed
  integration preview on `agent-38/help-fix12`; this branch is independent
  (built directly on `af2ddd78` and verified with fresh build/tests on this
  RDP). If both are merged, conflicts are expected only in
  `main_game_session.cpp` (take either player-busted + retry-gating
  combination) and `tests/gameplay/test_main_game_session_results.cpp`
  (union tests).
- **Still BLOCKED / not claimed:** PS4 hardware 0/12, live-original runtime
  capture (`B_RUNTIME_CAPTURE`), full K2/Blueprint bytecode
  (`B_BP_BYTECODE`), live retry option bytes (`B_RETRY_OPTION_BYTES`), and
  the non-blocking residuals listed in `reports/tasks/fix12.md`. Ending_02
  `CS_EVENT_100_00` follow-up remains OPEN as recorded by the owner.
