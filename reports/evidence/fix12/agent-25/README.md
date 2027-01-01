# fix12 helper agent-25 — closure verification evidence

- Branch: `agent-25/help-fix12`, code commit @ `8c854b641c3e3c52cb91d1ac5baef25ca3729456`
  (branch tip adds this evidence/report commit on top)
- Owner base verified: `origin/agent-20/fix12 @ af2ddd78458ae5eb3d7feb75f4518c10e05eeb44`
- Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  - sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size `151,393,064`, image base `0x140000000`
- Host: Windows RDP a25, CMake/Ninja Release build tree `C:\dgps4-a25\work\build_fix12_final_a25`
  built from a detached worktree of the same commit.
- Tooling installed on this RDP: `capstone 5.0.7`, `pefile 2024.8.26`, `pytest 9.2.0`
  (needed by `fix12_agent57_overkill_exe_audit.py` and related exe audits).
- All checks below are **host-only** static/original-exe-anchored or host-runtime
  checks. PS4 console/hardware acceptance remains 0/12 PENDING.

## Baseline on untouched owner head `af2ddd78` (fresh Release build 673/673)

| check | result |
| --- | --- |
| build (`ninja -j 8`) | exit 0, 673/673 |
| `ctest` | 205/205 PASS |
| session tests | 69/69 PASS |
| pin audit | PASS, 40 checked, 0 stale/missing, 3 artifacts OK |
| a16 IsFamOverkill player-busted audit | **26/40, 14 FAIL** (original-exe anchors 21/21 PASS; missing client gate) |
| a28 abort-callback audit | **44/45 FAIL** (`gameover_callbacks_shared_completion`, stale 5-arg expectation) |
| a49 retry progress audit | **66/69 FAIL** (3 source checks: helper absent, rebuild gate missing, header comment stale) |
| fix12b tail `2d999c83` | absent (`tools/gameplay/check_duplicate_dg_tests.py` missing, older fix12b.md) |
| a9/a19 trace pins | 11 literals not in pin registry (values matched at that moment) |
| p07 `--exe` | PASS 476/476 vectors, 111/111 constants, 88/88 + 14/14 exe |
| par03 boundary / independent exe | 171/171 + 7/7 BOUNDARY_PASS; 216/216 PASS |
| a52 / a53 / a56 | 42/42; 36/36; 26/26 PASS |
| p20 trace validate / golden / a47 | PASS; PASS; 79/79 PASS |
| parity unittests | 407 OK (skipped=4) |

Baseline artifacts in this directory:
`baseline_pins.txt`, `baseline_a16_overkill_audit.txt`,
`baseline_a28_abort_audit.txt`, `baseline_a49_retry_audit.txt`.

## Post-fix on `8c854b64` (incremental Ninja rebuild exit 0, 82 steps)

| check | result | evidence file |
| --- | --- | --- |
| `ctest` | 205/205 PASS | `post_ctest.txt` |
| gameplay session tests | 72/72 PASS (was 69) | `post_session_tests.txt` |
| scoring tests | 19/19 PASS (was 18) | `post_scoring_tests.txt` |
| event_runtime tests | 98/98 PASS | `post_event_runtime_tests.txt` |
| scoring_ui tests | 11/11 PASS | `post_scoring_ui_tests.txt` |
| ps4 runtime_engine tests (F7 per-launch delta) | PASS (`second/third launch gameplay_endings_recorded=0`) | `post_runtime_engine_tests.txt` |
| a9 bridge tests / a51 overkill bridge | all passed; PASS | `post_bridge_tests.txt`, `post_agent51_bridge_tests.txt` |
| duplicate `DG_TEST` guard | 143 files, 463 tests, 463 names, 0 duplicates PASS | `post_dup_dg_guard.txt` |
| pin audit | PASS, **54 checked, 0 stale/missing**, 3 artifacts OK, p20 deterministic=True | `post_pins.txt`, `baseline_pins.txt` |
| pin `--refresh` idempotence | exit 0, `git status`/`git diff` empty | `refresh_idempotent.txt` |
| a16 player-busted audit | **40/40 PASS** (was 26/40) | `post_a16_overkill_audit.txt` |
| a28 abort audit | **45/45 PASS** (was 44/45) | `post_a28_abort_audit.txt` |
| a49 retry progress audit | **72/72 PASS** (was 66/69) | `post_a49_retry_audit.txt` |
| a1 RestartMainGame T27 reset audit | 38/38 PASS | `post_a1_restart_reset_audit.txt` |
| a52 polarity bridge audit | 42/42 PASS (with original root) | `post_a52_polarity_bridge_audit.txt` |
| a53 F2 polarity audit | 36/36 PASS skipped=0 (with exe) | `post_a53_polarity_audit.txt` |
| a56 restart audit | 26/26 PASS (with exe) | `post_a56_restart_audit.txt` |
| a57 event ids / overkill branch / overkill exe | PASS; 17/17 PASS; 8/8 PASS | `post_a57_event_ids.txt`, `post_a57_overkill_branch.txt`, `post_a57_overkill_exe.txt` |
| a36 p16 corpus anchors | PASS | `post_a36_p16_anchors.txt` |
| a19 result command audit | 7 checks, 0 mismatches (trace hash `84d8b725fc947348`) | `post_a19_result_command.txt` |
| a6 coin flow order | 93/93 PASS | `post_a6_coin_flow.txt` |
| a9 save/load audit | 26/26 PASS | `post_a9_save_load.txt` |
| a40 retry writers probe `--check` (with exe) | CHECK PASS (canonical `bf93827b...`) | `post_a40_retry_writers_check.txt` |
| a49 ending fade dedup exe | 22/22 PASS | `post_a49_ending_fade.txt` |
| a22 retry open-level options / a6 retry state probe | PASS; PASS | `post_a22_retry_open_level.txt`, `post_a6_retry_state_probe.txt` |
| a22c witness ledger | PASS | `post_a22c_witness_ledger.txt` |
| p07 `--exe` | OVERALL PASS (476/476, 111/111, 88/88+14/14) | `post_p07_validate.txt` |
| par03 boundary / independent exe | 171/171 + 7/7 BOUNDARY_PASS; 216/216 PASS | `post_par03_boundary.txt`, `post_par03_independent_exe.txt` |
| script command spec / condition probe (with exe) | 81/81 + 7/7 PASS; 11/11 + 7/7 PASS | `post_spec.txt`, `post_condition_default_probe.txt` |
| p20 trace validate / check-golden | PASS (9 checks, 770 records); PASS identical bytes/sha | `post_p20_validate.json`, `post_p20_golden.json` |
| p20 a47 scoring flow audit | 79/79 PASS | `post_p20_a47_scoring.txt` |
| parity unittests (default) | 410 OK (skipped=4, includes ref-flow integration skip when build dir env unset) | `post_parity_unittest.txt` |
| reference flow integration (`DG_P20_21_BUILD_DIR` set) | 16/16 OK | `post_reference_flow_test.txt` |

Key derived pins (unchanged from `af2ddd78`):
- r15 `full_round(20261229)`: 598 entries / 153 ticks / hash `84d8b725fc947348`,
  37,580 B sha256 `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`
- r15 `full_round(12345)`: 598 / 153 / `e8295db5d337a882`
- p20 playthrough: 770 records / 768 body / 106,429 B /
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`, final tick 2795,
  deterministic=True, committed artifact byte-identical.

Disassembly excerpts saved in `disasm_is_fam_overkill_0x144df26b0.txt` and
`disasm_calc_victory_coin_reward_0x144ded2b0.txt` show the original gate:
`0x144df273c cmp byte ptr [rdx+0x120], 0` and `0x144ded350 call IsFamOverkill;
0x144ded357 je ...` skipping `+OverkillCoinPerAlcohol*excess` for a busted player.

See `owner_report_truth_notes.md` for stale report wording and handoffs that
were intentionally not edited in other agents' reports.
