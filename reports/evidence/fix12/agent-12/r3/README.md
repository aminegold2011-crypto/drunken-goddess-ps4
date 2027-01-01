# fix12 agent-12 round 3 — independent verification of owner final `af2ddd78`

Target: `origin/agent-20/fix12 @ af2ddd78458ae5eb3d7feb75f4518c10e05eeb43`
(tree `5cb71c28`). Fresh RDP, fresh detached worktree
`work\wt-fix12-a12-verify`, fresh Release build dir, original game cache fetched
with `python bin\ps4-fetch.py ensure`.

Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

Toolchain: MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, GNU objdump 2.44,
Python 3 + `capstone 5.0.7`, `pefile 2024.8.26`.

All outputs below were produced on the unmodified `af2ddd78` source tree
(owner final). Probe tests were appended temporarily to a scratch copy of
`tests/gameplay/test_main_game_session_results.cpp` and reverted afterwards
(`worktree` is clean at `af2ddd78`); preview-build outputs are labelled.

## Files

| file | what |
| --- | --- |
| `verification_final.txt` | consolidated fresh verification results (build, ctest, session, pins, r15, p20, par03, p07, audits, parity unittest) |
| `ctest_final_tail.txt`, `session_tests_final_tail.txt`, `a12_board_state_final.txt` | fresh ctest 205/205, session 69/69, agent-12 board-state 6/6 |
| `pin_audit_final.txt` | `fix12_pin_consistency_audit.py`: PASS, 40 pins, 0 stale/missing |
| `r15_full_round_final_tail.txt` | fresh `dg_gameplay_session_trace full_round` both seeds |
| `p20_*.txt` | fresh p20 trace/validate/golden/determinism/agent47/agent31/agent9/agent21/agent35/av-cue results |
| `par03_boundary_final.txt`, `par03_independent_exe_final.txt` | par03 boundary 171/171 + 7/7, independent exe 216/216 |
| `p07_validate_exe_final.txt`, `script_spec_final.txt`, `condition_probe_final.txt`, `a57_overkill_exe_final.txt`, `a9_audit_final.txt`, `unittest_parity_final.txt` | original-exe/parity audits and parity unittest |
| `a28_abort_audit_final.json` | fresh run of `tools/gameplay/fix12a_agent28_abort_callback_audit.py` on af2: **FAIL 44/45** |
| `player_busted_overkill_probe_final.txt` | runtime probe on af2 build: BustBoth overkill over-award (123 coins vs original 68) |
| `player_busted_overkill_probe_preview_fix.txt` | preview merge of agent-16 `1a51af47` + agent-14 `5c0b84ec` on af2: BustBoth 68 coins, FAM_ONLY 105 unchanged |
| `retry_reset_probe_final.txt` | runtime probe on af2 build: Retry progress reset happens on every ResetProgressForNewGame branch |
| `original_exe_overkill_retry_disasm.txt` | own objdump excerpts: `IsFamOverkill 0x144df26b0`, `CalcVictoryCoinReward 0x144ded2b0` call, `ResetProgressForNewGame 0x144e106f0` branches / `0x144e0e970` / `0x144e0eaa0` / `0x144e10ca9` / `0x144e1152d` |
| `original_exe_sha256.txt` | re-measured original exe identity |
