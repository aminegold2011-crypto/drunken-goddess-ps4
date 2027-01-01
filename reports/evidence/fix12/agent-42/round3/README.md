# fix12 helper agent-42 — round 3 verification evidence

Independent verification of owner final head
`af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` plus the reviewed combined fix
preview on `agent-42/help-fix12` (report: `reports/helpers/fix12-agent-42.md`).

Environment: Windows RDP `a42`, MinGW g++ 15.2.0, CMake 4.5.0, Ninja,
Python 3.12.10, Release build in `C:\dgps4-a42\work\build_a42_preview`
(673/673 targets, exit 0; `build_summary.txt`).

Original shipping exe (never committed):
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## Files

| file | content |
| --- | --- |
| `verification_summary.json` | machine-readable summary of all checks, hashes and counts |
| `build_summary.txt` | configure/build command, toolchain, exit codes, FFmpeg environment note |
| `ctest.txt` | full ctest output (`205/205 passed`, 20.55 s) |
| `session_tests.txt` | `dg_gameplay_session_tests.exe` (`71/71 tests passed`, includes `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`, `fix12_agent49_retry_branches_preserve_progress_baseline`) |
| `pin_audit.txt/.json` | `fix12_pin_consistency_audit.py` verdict PASS, 64 pins checked, 0 stale/missing, 3 artifacts OK, 10 advisory legacy literals; r15 598/153/`84d8b725fc947348`, seed12345 598/153/`e8295db5d337a882`, p20 770/768/106429 B/`a079ce1b...` |
| `par03_boundary_audit.txt` | par03 P03-D boundary audit: 171/171 boundary + 7/7 defect probes, `BOUNDARY_PASS` |
| `par03_independent_exe_audit.txt` | par03 P03-E independent exe/data audit: 216/216 checks PASS |
| `p20_validate.txt`, `p20_check_golden.txt`, `run_parity_validate.txt` | p20 trace/golden/schema validation PASS (`a079ce1b...`, 770 records, 106429 B) |
| `p20_a47_audit.txt/.json` | agent-47 scoring/result transition audit 79/79 PASS |
| `p20_av_cue.txt` | AV cue table `--check` OK (`5c38fa85...`, 25213 B) |
| `p20_a31_run.txt/.json` | agent-31 acceptance `run` on the freshly built `dg_playthrough.exe`: 2 deterministic runs, sha256 `a079ce1b...` PASS |
| `p20_a35_audit.txt` | agent-35 acceptance audit on the fresh binary: verdict PASS with its 8 documented gap notes |
| `p20_a9_integration.txt` | agent-9 host integration/trace reproduction: 10/10 checks PASS |
| `ref_flow_evidence.json` | agent-21 reference flow: 63/63 oracle checks, 818 records deterministic, trace sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219` (146463 B), bar_round 598/153/`84d8b725fc947348` |
| `parity_unittests.txt` | `python -m unittest discover -s tests/parity -p "test_*.py"`: 407 tests OK (4 skipped) |
| `lifecycle_probe.txt/.json` | repaired a23 lifecycle probe (a45 update): 61/61 checks PASS |
| `overkill_probe.txt`, `overkill_probe_build.txt` | a21 `overkill_player_busted_probe.cpp` compiled against this build and run: 23/23 PASS, BustBoth coins 68 (base 2*34, no +5*11) vs 123 before fix; BustBartender control 91 |
| `a16_overkill_audit.json` | original-exe IsFamOverkill/CalcVictoryCoinReward audit 40/40 PASS |
| `a49_retry_audit.txt/.json`, `a49_retry_audit_before.txt` | agent-49 retry-branch progress audit: 66/69 FAIL on base `af2ddd78` (3 source checks) -> 72/72 PASS on this tree |
| `a28_audit.txt` | agent-28 abort callback audit with a33 6-arg GameOver acceptance: 45/45 PASS (line 3150, complete/aborted/failed `on_done`) |
| `a52_polarity_bridge_audit.txt`, `a53_polarity.txt` | polarity/bridge audits 42/42 and 36/36 PASS |
| `f5_evidence_audit.txt` | F5 evidence audit 154/154 PASS |
| `p07_validate.txt`, `script_command_spec.txt`, `condition_default_probe.txt` | p07 OVERALL PASS (476/476 vectors, 111/111 constants, 88/88+14/14 exe), script command spec 81/81+7/7 exe, condition defaults 11/11+7/7 exe |
| `compile_story_check.txt`, `compile_story_check_before.txt`, `compile_story_eol_test.txt` | `compile_story.py --check`: rc=1 on `af2ddd78` (LF/CRLF pin mismatch) -> rc=0 with `schema_eol_equivalent=true`, 126 scripts, 0 mismatches; `test_compile_story_eol_check.py` 4 tests OK |
| `duplicate_dg_guard.txt` | `check_duplicate_dg_tests.py`: 143 files, 462 tests, 0 duplicates |
| `dg_ps4_runtime_engine_tests.txt`, `dg_fix12_agent9_saved_progress_bridge_tests.txt`, `dg_scoring_tests.txt`, `dg_scoring_ui_tests.txt`, `dg_event_runtime_tests.txt` | targeted suites for F7 per-launch endings delta, a14 bridge/persist tests, F2 scoring (19/19), scoring UI (11/11), event runtime (98/98) all pass |
| `assets_unittests.txt` | broader `tests/assets` discover (transparency): 243 tests, 8 pre-existing failures in unrelated suites (asset-pipeline BOM/CRLF and committed config/UI outputs), 17 skipped; not caused by this branch's `tools/assets/compile_story.py` change |

Residual blockers remain truthfully open: `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`,
`B_RETRY_OPTION_BYTES`, PS4 hardware 0/12.
