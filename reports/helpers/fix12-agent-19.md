# fix12 helper agent-19 — independent exe-dependent verification of agent-16 superset a44c4bd2 + remaining-slice gap list

## Summary

Independent verification of the integrated candidate `agent-16/help-fix12`
at `a44c4bd2f81ce3f570ad813041687c2d500094db` (a16 could not run original-exe
checks; this host has the original cache `C:\dgps4-cache\original`, exe
151,393,064 B sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

All checks pass on a44c4bd2 with a fresh detached worktree and fresh Release
build, including the full exe-dependent audit set: **ctest 201/201**,
**p07_validate --exe OVERALL PASS**, **par03 boundary 171/171 + 7/7 defects
fixed**, **par03 independent exe audit 216/216 PASS against a fresh cooked-data
extraction**, **a23 lifecycle probe v2 61/61**, **r15 full_round golden
byte-identical (597/153/`d4693f732f73531a`)**, **p20 playthrough 769/767/
`a419bbc5...` x2 deterministic + audit 79/79 + golden PASS + agent-35 audit
PASS**, **p95 crossreview 14 PASS / 2 WARN / 0 FAIL**, parity unittest
**343 OK (4 skipped)**.

a44c4bd2 is a green, exe-verified tree and is the correct base for owner a20
instead of the older `c73d1677` (which has 6 red ctest suites from stale pins
and lacks fix03 scoring).  However a44c4bd2 is still missing several helper
slices; each remaining gap is reproduced concretely in
`reports/evidence/fix12/agent-19/gaps_on_a44c4bd2.md` (summary in Handoff).

This branch (`agent-19/help-fix12`, based on owner head `c73d1677`) adds only
verification evidence and this report; it does not touch source, tests, pins,
or traces.  Level-advance wiring is owned by a46 and T13 rule-change cost by
a48 (both WARNs remain on a44c4bd2); no duplicate slice was attempted here.

## Findings

### Verified PASS on a44c4bd2 (fresh worktree `C:/dgps4-a19/work/wt-a19-fix12-verify`, build `C:/dgps4-a19/work/build-a19-fix12-verify`)

Environment: Windows, MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2,
Python 3.12.10, dotnet 11.0.101.  Configure:
`cmake -S work/wt-a19-fix12-verify -B work/build-a19-fix12-verify -G Ninja
-DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
-DG_BUILD_TESTS=ON`; build exit 0 (149/149 link/build steps on rerun).

- `ctest --output-on-failure -j 8` -> **100% tests passed, 0 tests failed out
  of 201** (26.07 s). `bin\dg_gameplay_session_tests.exe` -> 51/51 tests, 0
  failed checks.
- `python -X utf8 tools\gameplay\p07_validate.py --exe <original exe>` ->
  data hashes 5/5 PASS, vectors 476/476 PASS units=30, dossier 30/30
  resolved=18 partial=12 blocked=0, constants 111/111 PASS, exe
  sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS,
  **OVERALL PASS**, exit 0.
- `python -X utf8 tools\parity\par03_boundary_audit.py --harness
  work\build-a19-fix12-verify\bin\dg_p16_agent5_scoring_conformance.exe` ->
  `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`; M1 1/1, M2 1/1,
  M3 1/1, M5 3/3, M6 1/1, exit 0.
- Fresh original cooked-data extraction:
  `pwsh -NoProfile -File tools\gameplay\run_extract.ps1 -OriginalDir
  C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK -OutDir
  C:\dgps4-a19\work\a19_ge_out -SkipValidate` -> dotnet build ok, `[scan]
  packages=3651 loadFailures=0 rootUnavailable=0 warningsPackages=368
  elapsed=12.9s`, `[write] 59 data files + index.json; inScope=1294`,
  `[summary] textTables=17 tables=3 scripts=127 soundWaves=890 soundCues=5
  system=11 refs=717 unresolved=3`, exit 0.
- `python -X utf8 tools\parity\par03_independent_exe_audit.py --exe <original
  exe> --candidate-root . --data-dir C:\dgps4-a19\work\a19_ge_out\data` ->
  `checks=216 passed=216 failed=0 verdict=PASS`; candidate_metadata 17/17,
  cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5, fresh_data_hash
  24/24 (all 23 data files + index identical to the fresh extraction),
  instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10.
- `bin\dg_gameplay_session_trace.exe full_round` -> 597 entries, 153 ticks,
  hash `d4693f732f73531a`, 37,533 B, sha256
  `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`,
  **byte-identical to committed `analysis/gameplay/r15_full_round_trace.txt`**.
  `--seed 12345` -> 597/153 hash `d0bde3b8aeb579cc`.
- `bin\dg_playthrough.exe --repo-root <wt> --out <dir> --summary <json>` (x2)
  -> `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load
  sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`,
  106,311 B. `p20_trace_tool.py validate` PASS, `check-golden` PASS against
  `analysis/parity/p20_trace_golden.json`, `determinism` PASS
  (`runs=2 identical=true`), `p20_agent47_scoring_flow_audit.py` **79/79
  PASS**, `p20_agent35_acceptance_audit.py` **verdict PASS**.
- a23 independent lifecycle probe v2: extracted unmodified from
  `origin/agent-23/help-fix12` (`fix12_lifecycle_probe.cpp` 53,819 B +
  `run_probe.ps1` 4,743 B) and run against this build dir ->
  `fix12_lifecycle_probe checks=61 passed=61 failed=0` (f5_gameover,
  f7_ending_01, f1_f7_bustboth_t27, f2_bustbartender_t26,
  f2_bustbartender_t26_fam_already_won); out_coin_ui sink present.
- `tools\parity\fix12_script_command_spec.py --exe <original>` -> PASS 81
  script checks, 7 exe checks. `tools\parity\fix12_condition_default_probe.py
  --exe <original>` -> PASS 11/11 offline, 7/7 exe checks.
- `tools\gameplay\p95_agent1_original_crossreview.py --root . --exe
  <original> --json-out ...` -> `SUMMARY verdict=PASS pass=14 warn=2 fail=0
  total=16`; both WARNs are the not-yet-merged wiring slices (a46 level
  advance, a48 T13 rule cost; detail below).
- `python -m unittest discover -s tests/parity` -> Ran 343 tests, OK
  (skipped=4).

### Concrete gaps reproduced on a44c4bd2 (full detail + file:line refs in `reports/evidence/fix12/agent-19/gaps_on_a44c4bd2.md`)

1. **a34 `e604718c` result-script ordering (F8/F3):** golden trace record 363
   `script_completed|BustBartender|CS_EVENT_010_00` is recorded **before**
   records 364..372 `script_command`/`victory_coin`/`add_coin`/
   `search_mode_start`; original `RunScriptAsync` executes decoded commands
   before `OnCompleted`. a44c4bd2 applies commands in the OnCompleted callback
   (`main_game_session.cpp:2486,2550`), after `run_script` logs completion
   (line 752). Not fixed in a44c4bd2.
2. **a44 `58f739ca` HideCoinUI occurrence count:** decoded CS_EVENT_010_00 has
   `HideCoinUI@20` and `HideCoinUI@41` (2 occurrences; `fix12_script_command_spec`
   shows `HideCoinUI@20` ... `HideCoinUI@41`); golden trace has a single
   `script_command|BustBartender|HideCoinUI` row (record 368). `hide_coin_ui_count`
   absent. Not fixed in a44c4bd2.
3. **a28 `8d488152` abort/fail routing:** `main_game_session.cpp:2506-2507`
   (BustBartender) and `:2572-2573` (BustBoth) pass the same
   `on_script_finished` as both OnCompleted and OnAborted; aborted/faulted
   result scripts therefore apply decoded commands/coin/UI/Turn.End/restart/
   transition, while original OnAborted/OnFailed are no-op pops. Not fixed in
   a44c4bd2.
4. **a11 `853bae1e` F7 residuals:** `run_ending_family` line 3151
   unconditionally runs `CS_Battle_GameOver` for Ending_02 too (decoded
   `AchieveEnding(1)`/`ShowEnding(END_HEADING_BAD)` applied on top of ending 2;
   a11 recovers `achieved=[2]`, no overlay); `apply_script_execution_effects`
   lines 650-733 flattens all decoded events on the completion tick and has no
   `set_bgm_volume`/Wait-Next timeline (HideEnding/ShowEnding timing). Not
   fixed in a44c4bd2.
5. **a24 `d228ccf6` p16_agent38 unified host:** a44c4bd2 carries a36
   `25eabc44`; a24's new `test_p16_agent38_gates.py` fails to compile against
   a44's `tools/parity/p16_agent38_host.cpp` (no `ChallengeRecord::has_skip_options`;
   `advance_challenge_rounds` takes `const ChallengeData&` vs a24's pointer
   call). a24's old-shape `test_p16_agent38_host.py`+`_parity.py` run 18 tests
   OK, but the 26-case gate-table drift fixes (empty-but-present skip_options
   -> `cost_mismatch`; missing option + `cost_arg == -1` -> `negative_cost`)
   are absent. Not fixed in a44c4bd2.
6. **a12 `2a717fb4` board state:** no `TiltBoard`/`RemoveAllGlasses`/
   `ShowBoard`/`HideBoard` in `runtime_engine.cpp`, `event_router.cpp`,
   `condition_providers.hpp`. `git merge-tree --write-tree a44c4bd2 92ee66dc`
   is conflict-free.
7. **a46/a48 wiring WARNs:** p95 crossreview counts on a44c4bd2:
   `ctx_game_level_index_writes_in_session=0` (reads 4),
   `check_level_advance=0`, `evaluate_advance_condition=0`,
   `apply_level_start_key_items=0`, `get_fam_rule_change_cost=0`,
   `pay_fam_rule_change_cost=0`, `preview_rule_change_cost=0`; and
   `code.reroll_cost_rule_multiplier_layer` (price_scale still 1.0f; reroll
   stacks `fam_session_spend_cost` after native GetRerollCost).

Already present in a44c4bd2: a33 `30310232` (is-ancestor), a50 r2
`a2389d70` (WB_GameOver Retry/Title in Ending_01/02), a49 r4 `cb8ca540`,
a15 `68d3eaf5` (fix03 scoring), a57 R3 `768861d9`, a36 `25eabc44`, a20 r2
`f973d763`.

## Changes

- Added `reports/evidence/fix12/agent-19/verify_summary.json` (machine-readable
  commands/results above), `gaps_on_a44c4bd2.md`, and compact command-output
  evidence files (`p07_validate_exe.txt`, `par03_boundary_audit.txt`,
  `par03_independent_exe_audit.txt`, `ctest_summary.txt`,
  `parity_unittest_summary.txt`, `playthrough_summary.json`,
  `full_round_seed12345_head.txt`, `a23_probe_v2_summary.txt`,
  `p95_crossreview.txt`, `a24_gates_test_compile_on_a44.txt`).
- Added this report.
- No source/test/pin/trace/doc changes; branch is owner head `c73d1677` +
  additive evidence/report only, so it merges cleanly.

## Verification

Covered in Findings above.  All logs were produced by the exact commands
shown; the evidence files under `reports/evidence/fix12/agent-19/` are
trimmed copies/derivations of those observed outputs (no original game files
committed).  The golden trace comparison was a SHA-256 equality check of the
fresh CLI output against `analysis/gameplay/r15_full_round_trace.txt`
(`162868c6...` both).

## Handoff / Next steps

- **Owner a20 / a57:** use `a44c4bd2f81ce3f570ad813041687c2d500094db` as the
  final integration base (green exe-verified tree) instead of `c73d1677`;
  c73d1677 remains 6-red ctest stale pins + no fix03.  Then merge/cherry-pick
  the outstanding slices: a34 `e604718c` (ordering), a44 `58f739ca`
  (HideCoinUI count), a28 `8d488152` (abort/fail routing; conflicts with
  current F1/F2 code in `main_game_session.cpp`, resolve both), a11 `853bae1e`
  (F7 residuals, clean merge-tree onto a44c4bd2), a24 `d228ccf6` (take a24's
  p16 host/emit/tests wholesale over a36; conflicts only
  `tools/parity/p16_agent38_host.cpp`), a12 `2a717fb4` (clean merge-tree onto
  a44c4bd2), a22/a37 growth-widget slice when delivered, and a46+a48 wiring.
  After merging anything, regenerate r15/p20 pins/traces/goldens once on the
  final tree and re-run the full matrix (a23 probe, p07 --exe, par03 boundary +
  independent exe audit, p95 crossreview, ctest).
- **Verifiers:** the same command list in `verify_summary.json` is the
  reproducible matrix for the final head; a44c4bd2's values above are the
  expected baseline before new slices shift traces.
- **Blocked (not claimed):** PS4 console hardware verification; live original
  runtime capture; Unicorn dynamic probe re-run was not repeated here (original
  exe static audits + fresh extraction were run directly).  a46/a48 WARNs
  close only when their wiring lands and the crossreview is re-run.
