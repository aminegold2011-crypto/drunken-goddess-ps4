# fix12a helper agent-6 — baseline (f6a226f7) vs HideCoinUI placement fix

Toolchain: g++ (MinGW-Builds x86_64-posix-seh-rev2) 14.2.0, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10.
Build dir: `C:\dgps4-a6\work\build_fix12a_a6` (Ninja, Release, `-DDG_BUILD_TESTS=ON`).
Base: `origin/agent-20/fix12` = `f6a226f7` ("owner a20 WIP: merge a6 retry-save state machine (6b9596ee ...)"),
which includes `bab0a457` (agent-44 r3 HideCoinUI occurrence count x2, cherry-picked from `44df03a8`) and
`944774aa` (merge fix12c / fresh pins on that tree).

## Commands

```
cmake -S work\wt_fix12a_a6 -B work\build_fix12a_a6 -G Ninja -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
cmake --build work\build_fix12a_a6 -j 12
ctest --test-dir work\build_fix12a_a6 --output-on-failure -j 8
work\build_fix12a_a6\bin\dg_gameplay_session_trace.exe full_round [--seed 12345]
work\build_fix12a_a6\bin\dg_playthrough.exe --repo-root work\wt_fix12a_a6 --out <dir> --trace <dir>\trace.jsonl
python tools\parity\fix12_agent6_coin_flow_order_audit.py
python tests\parity\test_fix12_agent6_coin_flow_order_audit.py -v
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a6\work\build_fix12a_a6
```

## Baseline `f6a226f7` (unmodified, derived from log C:\dgps4-a6\work\a6_ctest_base_f6.log)

| quantity | committed pin | baseline actual |
|---|---|---|
| r15 full_round entries (seed 20261229) | 597 | 598 |
| r15 full_round ticks | 153 | 153 |
| r15 full_round hash (seed 20261229) | a6ce4727d645f155 | c187ff5fc44a2794 |
| r15 full_round hash (seed 12345) | 581e1b878bc2cfbb | 607f895985e17c6e |
| playthrough records / body_records | 769 / 767 | 770 / 768 |
| playthrough sha256 | f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12 | bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2 |

Baseline failures: ctest 97% (198/204 passed), 6 tests failed, all stale pins:
`139 gameplay.session_controller`, `188 dg_ps4_runtime_real_flow_tests`, `189 dg_ps4_runtime_engine_tests`,
`193 dg_fix12_agent51_overkill_bridge_tests`, `202 dg_playthrough_tests`, `203 dg_playthrough_cli`.
`dg_gameplay_session_tests.exe`: 55/57 tests passed, 8 failed checks (the 2 stale-pin tests only).
`fix12_agent51_overkill_bridge` and `playthrough.compose_full_flow` also report `session_entries 598 != 597`.

## With HideCoinUI placement fix (this branch, derived from logs a6_ctest_fix_f6_full.log / a6_session_tests_f6.log)

| quantity | value |
|---|---|
| build | exit 0 (74 targets) |
| ctest | 97% (198/204 passed), same 6 stale-pin failures, no new failures |
| dg_gameplay_session_tests | 55/57 tests passed, 8 failed checks (same 2 stale-pin tests) |
| r15 full_round entries / ticks / hash (seed 20261229) | 598 / 153 / 4ad6ae2c8637439e |
| r15 full_round bytes / sha256 | 37580 / 2441e617c33e110ca04386a78644bbc7308aa0bc92c2a05779a11e9913404c76 |
| r15 full_round seed 12345 entries / hash / bytes / sha256 | 598 / 9f16b80cca8bae20 / 37580 / c705f13c985511169482a89699e42c1a471d551ba9ef3bd5b446a741b78bb1ef |
| playthrough seed 20261229 | ok=1 records=770 body_records=768 final_tick=2795 final_screen=load |
| playthrough trace bytes / sha256 | 106429 / 8b0c30bc5918de250e8db4fa2647f05c4481e1f5693f5adf81215bb712bccb14 |

Only the trace hashes (and dependent sha256s) change vs baseline: the same 598 rows/153 ticks are emitted, but the
second `HideCoinUI` row moves after `HideOverkillBonus`.

### BustBartender (CS_EVENT_010_00) command rows in r15 full_round trace

Baseline `f6a226f7` (a44 count fix, loop before HideOverkillBonus):

```
364|20|script_command|BustBartender|ShowOverkillBonus
365|20|script_command|BustBartender|AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin
368|20|script_command|BustBartender|HideCoinUI
369|20|script_command|BustBartender|HideCoinUI
370|20|script_command|BustBartender|HideOverkillBonus
371|20|script_command|BustBartender|ShowLevelUp
372|20|script_command|BustBartender|StartSearchMode win=true
```

With this branch (decoded order `HideCoinUI@20 -> HideOverkillBonus@21 -> HideCoinUI@41`):

```
364|20|script_command|BustBartender|ShowOverkillBonus
365|20|script_command|BustBartender|AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin
368|20|script_command|BustBartender|HideCoinUI
369|20|script_command|BustBartender|HideOverkillBonus
370|20|script_command|BustBartender|HideCoinUI
371|20|script_command|BustBartender|ShowLevelUp
372|20|script_command|BustBartender|StartSearchMode win=true
```

Playthrough JSONL (`trace.jsonl`, tick 2590) shows the same order at seq 368/369/370 with
`data.state=BustBartender` (`playthrough_bustbartender_rows.jsonl`).

## Pin consistency audit (check mode only; pins NOT refreshed)

`python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a6\work\build_fix12a_a6`
-> exit 1, verdict FAIL: 39 pins checked, 22 stale/missing; 3 artifacts stale
(`analysis/gameplay/r15_full_round_trace.txt`, `analysis/parity/p20_full_playthrough.trace.jsonl`,
`analysis/parity/p20_trace_golden.json`); 5 advisory reference-flow pins stale; 10 legacy literals.
Derived expected values match this branch: entries 598, ticks 153, hash 4ad6ae2c8637439e, seed12345 hash
9f16b80cca8bae20, playthrough 770/768 sha256 8b0c30bc...; counters `session_entries=598`, `session_ticks=153`,
`session_trace_hash=4ad6ae2c8637439e`, `script_executions=56`, `script_commands_executed=974`.
Full JSON: `pin_consistency_audit_check.json`, text: `pin_consistency_audit_check.txt`.

Per owner a20's note, pins/goldens are regenerated ONCE on the merged final head (after all helper merges:
a28 abort routing, a34 command-before-`script_completed`, a9 saved-progress bridge, plus this placement fix);
this branch intentionally leaves all pin literals and committed traces untouched.

## Decoded original evidence (source of truth)

`analysis/gameplay/event_scripts_decoded.json` sha256
`4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` (decoded UE exports of the six result/session
scripts; no original exe execution was needed for this audit):

- CS_EVENT_010_00: ShowOverkillBonus (nested If_1 @7) -> AddCoinBattleWin @8 -> HideCoinUI export 35 @20 ->
  HideOverkillBonus @21 -> HideCoinUI export 36 @41 -> ShowLevelUp @44 -> StartSearchMode @46.
- CS_Battle_Win: ShowOverkillBonus (nested If_9 @25) -> AddCoinBattleWin @26 -> HideCoinUI export 126 @53 ->
  HideOverkillBonus @54 -> ShowLevelUp @60 -> StartSearchMode @66/@79/@92.
- CS_Battle_Draw: AddCoinBattleWin @26 -> HideCoinUI export 27 @30 -> RestartMainGame @45.
- CS_Search_GetKey_Gold: HideCoinUI export 32 @10; CS_Search_GetKey_Silver: HideCoinUI export 29 @10.
- CS_Battle_Lose: StartSearchMode @18 only; no HideCoinUI, no AddCoinBattleWin.

Audit tool result: `PASS: 93/93 checks decoded_sha256=4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`
(`coin_flow_order_audit.txt` / `.json`); unittest `tests/parity/test_fix12_agent6_coin_flow_order_audit.py`:
Ran 4 tests, OK (`coin_flow_order_audit_unittest.txt`), including negative mutations (count 2->1 and placement
before HideOverkillBonus both detected).
