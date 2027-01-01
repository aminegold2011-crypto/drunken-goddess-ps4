# fix12 helper agent-39 — independent verification evidence on `af2ddd78`

Owner tree verified: `origin/agent-20/fix12 @ af2ddd78458ae5eb3d7feb75f4518c10e05eeb44`
(source tree `5cb71c28`), 2027-01-01. Original shipping exe (read-only, not
committed): `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

All probes were compiled against the fresh baseline Release build
(`C:\dgps4-a39\work\fix12_a39_final`, MinGW g++ 14.2.0, CMake 3.31.6, Ninja)
with `-O2 -std=c++20` and linked against `build\lib\*.a` via
`-Wl,--start-group ... -Wl,--end-group`. They use only public owner-head
(`af2ddd78`) APIs and are not part of the repo build.

## Original-exe evidence

| file | what it shows |
|---|---|
| `verify_original_exe_anchors.py` | stdlib + `pefile`/`capstone` read-only extractor; verifies 25 instruction/byte anchors and direct `E8` callers of `IsFamOverkill`; exit 0 |
| `original_exe_anchors.json` | deterministic output: `verdict=PASS 25/25`, callers `["0x144d2398e","0x144d9156e","0x144ded350","0x144df7f66"]` |
| `original_exe_anchors_run.txt` | console output/sha256 of the JSON |

Key anchors:
- `IsFamOverkill 0x144df26b0`: `0x144df2730 mov rdx,[rcx+0x340]` (player status),
  `0x144df273c cmp byte ptr [rdx+0x120],0`, `0x144df2743 je 0x144df2749`,
  `0x144df2745 mov dl,1`, `0x144df2763 test dl,dl`, `0x144df2765 jne 0x144df2779`
  (return false), `0x144df2767 mov al,1`.
- `CalcVictoryCoinReward 0x144ded2b0`: `0x144ded350 call 0x144df26b0`,
  `0x144ded355 test al,al`, `0x144ded357 je 0x144ded3a1` (skip bonus),
  `0x144ded386 mov ecx,5` (default `OverkillCoinPerAlcohol`).
- `ResetProgressForNewGame 0x144e106f0`: Blocked checks `0x144e1072c` /
  `0x144e10739` (`[rdi+0x418]`/`[rdi+0x419]`) -> `0x144e1152d xor al,al`;
  PendingToken1b0 `0x144e10746 mov edx,[rdi+0x1b0]` -> `0x144e10773 mov al,1`
  ... `0x144e1077f ret`; ConsumedContinue `0x144e1082f mov al,1` ...
  `0x144e10843 ret`; RestoredLastBattle `0x144e10ca4 jmp 0x144e1082f`;
  only the new-game rebuild calls `DeleteOldSave 0x144e11540` at
  `0x144e11135`. `0x144e1075a mov byte ptr [rdi+0x1b8], sil` is
  subsystem-relative (not `save+0x1b8`); the Challenge tail writes
  `0x144e0ea8a mov byte ptr [rax+0x1b8], cl` after
  `0x144e0ea78 mov rax,[rbx+0x3d8]` (with `cl=1`).

## Baseline behavioral probes (owner head `af2ddd78`)

| file | command / result |
|---|---|
| `a39_overkill_baseline_probe.cpp`, `overkill_baseline_probe_output.txt` | `13/13 PASS` documenting the bug: organic `BustBoth` (player 17/14, Fam 17/6, excess 11) logs `overkill|Cheer|...overkill=true`, `victory_coin|BustBoth|base=123 coins=123`; original expects `overkill=false`, base `2*(17+17)=68`, coins `68` (+55 over-award). Control `BustBartender` (player 1/14 safe) overkill=true coins=91. `evaluate_overkill(20,10)` -> true; `evaluate_victory_coin_reward(score=21,excess=10)` -> 92 (`2*21+5*10`). Recovered `calc_victory_coin_reward`: byte0x120=0 -> overkill true reward 123; byte0x120=1 -> overkill false reward 68. |
| `a39_retry_baseline_probe.cpp`, `retry_baseline_probe_output.txt` | 4 baseline-bug FAILs + 1 control PASS: seeded `fam_won=1`, `alcohol=4`, `lp=5`, `reset_count=0`; `RestoredLastBattle`, `ConsumedContinue`, `Blocked`, `ChallengeRejected` all become `fam_won=0 run_alcohol_consumed=0 reset_count=1 lp=0` because `main_game_session.cpp:2968` resets unconditionally; control `ClearedToNewGame` resets (`reset_count=1`) as expected. |
| `a39_runtime_endings_probe.cpp`, `endings_baseline_probe_output.txt` | copied `tests/ps4_app/test_runtime_engine.cpp` + 3-launch check; baseline prints `A39 second_launch_gameplay_endings_recorded=1`, `A39 third_launch_gameplay_endings_recorded=1`; third launch records 0 new endings (ending 1 already in profile, AchieveEnding dedup) so per-launch delta must be 0, lifetime counter reports 1. |
| `check_duplicate_dg_tests_a13_2d999c83.py` | exact copy extracted from fix12b commit `2d999c83` (upstream fix not in owner tree); run against owner `tests`: `files_scanned=143 total_tests=459 distinct_names=459 duplicates={} ok=true` exit 0 (owner tree has a single `fix12_f5_gameover_missing_script_runs_on_failed_shared_completion` at line 643). |
| `a28_abort_audit_current_af2ddd78.{json,txt}`, `a28_abort_audit_owner_tool_run.txt` | `python tools\gameplay\fix12a_agent28_abort_callback_audit.py` -> `44/45`, exit 1; only FAIL `gameover_callbacks_shared_completion` because tool requires 5 args but current GameOver call at line 3095 has 6 (`on_done` complete/aborted/failed all shared). |

## Fresh-build verification logs (`af2ddd78`)

| file | result |
|---|---|
| `ctest_fresh_af2ddd78.txt` | `100% tests passed, 0 tests failed out of 205` (22.12 s) |
| `session_tests_fresh_af2ddd78.txt` | `Summary: 69/69 tests passed, 0 failed checks` |
| `pin_audit_fresh_af2ddd78.txt` | `verdict=PASS`, r15 598/153/`84d8b725fc947348` and 598/153/`e8295db5d337a882`; p20 770/768/106429/`a079ce1b...`; 40 pins 0 stale/missing; 3 artifacts OK; 10 advisory legacy literals |
| `par03_boundary_fresh_af2ddd78.txt` | `boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS` |
| `par03_independent_exe_fresh_af2ddd78.txt` | `checks=216 passed=216 failed=0 verdict=PASS` |
| `p07_validate_exe_fresh_af2ddd78.txt` | `OVERALL PASS` (hashes 5/5, vectors 476/476, dossier 30/30, constants 111/111, exe 88/88 + 14/14) |
| `script_command_spec_fresh_af2ddd78.txt` | `script_checks=81/81 exe_checks=7/7`, anchors 23/23, classes 57/57 |
| `condition_default_probe_fresh_af2ddd78.txt` | `PASS: 11/11 offline checks, 7/7 exe checks`, propertyless 10, constructors 6/6 |
| `parity_unittest_fresh_af2ddd78.txt` | `Ran 407 tests ... OK (skipped=4)` |
| `p20_validate_fresh_af2ddd78.txt` | `PASS ... sha256=a079ce1b... bytes=106429 records=770` |
| `p20_check_golden_fresh_af2ddd78.txt` | `PASS golden=... trace_sha256=a079ce1b...` |
| `p20_agent31_acceptance_fresh_af2ddd78.txt` | `PASS (p20 acceptance run, 2 runs)` identical traces |
| `p20_agent9_host_integration_fresh_af2ddd78.txt` | `PASS checks=10 failed=[] skipped=[] gaps=[]` |
| `p20_agent21_reference_flow_fresh_af2ddd78.txt` | `reference_flow scenario=p20_agent21_full_playthrough records=818 bytes=146463 sha256=e11f4bbe... runs=2 deterministic=true checks=63 passed` |

Not saved as files here but observed in the same run: fresh `dg_playthrough.exe`
x2 (work dirs `fix12_a39_run1`/`run2`) both emitted
`ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b...`;
`p20_trace_tool.py determinism` across committed + 2 fresh traces:
`PASS determinism runs=3 identical=true`; `run_parity.py validate`: `VALID ...
records=770 ... screens=boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video`;
`p20_agent47_scoring_flow_audit.py`: `79/79 PASS`; `p20_build_av_cue_table.py --check`:
`OK sha256=5c38fa85... bytes=25213`; `p20_agent35_acceptance_audit.py --json`:
`"verdict": "PASS"`.
