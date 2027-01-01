# Independent review of fix12 owner head `origin/agent-20/fix12` = c73d1677

Reviewed 2027-01-01 by helper agent-42 in worktree `C:\dgps4-a42\work\owner_c73`
(`git worktree add ... c73d1677`), build dir `C:\dgps4-a42\work\build_owner_c73`
(`cmake -S . -B ... -G Ninja -DCMAKE_BUILD_TYPE=Release`; build OK, 667 targets).

## Owner build + test results (observed, not inferred)

- `ctest --test-dir work/build_owner_c73 -C Release --output-on-failure -j 8`:
  **195/201 passed, 6 failed** (exit code 8). Failing ctests:
  `gameplay.session_controller`, `dg_ps4_runtime_real_flow_tests`,
  `dg_ps4_runtime_engine_tests`, `dg_fix12_agent51_overkill_bridge_tests`,
  `dg_playthrough_tests`, `dg_playthrough_cli`.
- `dg_gameplay_session_tests.exe` on owner build: `Summary: 48/50 tests passed,
  12 failed checks` — the scenario golden pins in
  `tests/gameplay/test_main_game_session_scenario.cpp` still expect 576
  entries / 32 ticks / hash `3a80607ffc002bcb`, while the owner runtime emits
  **597 entries / 153 ticks / hash `d4693f732f73531a`**.
- `dg_playthrough.exe` on owner tree: `ok=1 records=769 body_records=767
  final_tick=2795 final_screen=load sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`
  (106311 bytes). Summary counters match our candidate (session_entries=597,
  session_ticks=153, script_commands_executed=974, script_executions=56).
- a23 probe v2 (`b1dd7501` original probe, compiled against owner build):
  **61/61 checks pass** (`a23_lifecycle_probe_v2_owner_c73.json`).

## Concrete owner-vs-candidate differences

| Item | Owner c73d1677 | agent-42 candidate (HEAD) |
| --- | --- | --- |
| `reset_progress_for_new_game` trace row (tick 2723) | `lp=3` (LP residual not fixed; GameOver reset row uses stale LP) | `lp=0` (a48 slice: ctor LP=MaxLP=0 + ResetOrTransitionCore 0x144e106f0 -> CalcLevelForXP -> ApplyLevelRow LP=0) |
| r15 full-round trace hash | `d4693f732f73531a` | `a6ce4727d645f155` |
| r15 committed trace / test pins | tests still pinned to 576/32/`3a80607ffc002bcb` -> 6 ctest failures | pins/trace refreshed to 597/153/`a6ce4727d645f155` -> 201/201 ctest |
| p20 full playthrough sha256 | `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7` (differs only in the lp=3/0 trace row + summary trace hash/header) | `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12` |
| Missing peer slices on owner | a15 fix03 scoring corrections + par03 boundary/independent-exe audit tools; a44 F5 scoring initial growth rows old==new; a55 `B_BP_BYTECODE` presentation/BP host context slice; a4 HideCoinUI sink/tests; a24 p16_agent38 parity gate repair; a18 F5 slice (owner has `48/50` session tests vs candidate `50/50`) | all merged and verified |

Owner head does contain a57 R3 event-ID fix (`kGameOverSkipGrowth=1022`,
`kCoinFlipPressed=1023`, `test_fix12_agent57_event_ids.py` + audit) and a20/a30
F1/F2 polarity/gates; our candidate has the same event-ID constants (audited
7/7 PASS with owner's `fix12_agent57_event_id_audit.py`) but does not carry
the owner-only event-ID test/audit files — recommendation for owner
integration: merge/supersede with this candidate (or cherry-pick the a48,
a44, a55, a4, a15, a24 slices and refreshed pins) to turn owner ctest red ->
green.

## Artifacts

- `a23_lifecycle_probe_v2_owner_c73.json` (owner probe result, 61/61)
- `owner_c73_ctest.txt` (full ctest output excerpt not committed; raw log kept in
  `C:\dgps4-a42\work\owner_c73_ctest.txt` on this RDP)
- Original probe sources extracted at `C:\dgps4-a42\work\probe_a23_orig` from
  `origin/agent-23/help-fix12` b1dd7501.
