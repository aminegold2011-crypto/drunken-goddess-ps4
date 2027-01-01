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

---

## Round 3 - final integration verification on owner `af2ddd78` + confirmed original-vs-port fixes applied

### Summary

Independently verified the final owner integration head `origin/agent-20/fix12`
at `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` (tree
`ea4d2abfeed4e7d6c842b36bc09b8ebced4362a8`) on a fresh detached worktree +
fresh MinGW/Ninja Release build, then reproduced the confirmed remaining
original-vs-port mismatch and applied the reviewed fixes on this helper branch
`agent-19/help-fix12` (source tree before evidence commit `17f21cb2`, tree
`8b11d9de4598186320f360bb108634eff1410a2e`). Original exe:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

Owner `af2ddd78` is green for the existing matrix and fixes all Round-1 gaps
on `a44c4bd2` (result-script commands execute before `script_completed`:
p20 seq 363-372 before 373; two `HideCoinUI` with `HideOverkillBonus` between;
abort/fail routing no-op with explicit 6th arg `ScriptDone{}`). It still has
one **confirmed behavioral original-vs-port defect** (plus one smaller
integrity pair and two stale tools):

1. **IsFamOverkill player-busted (`+0x120`) gate missing (behavioral, FIXED):**
   original `IsFamOverkill 0x144df26b0` executes `cmp byte ptr [rdx+0x120],0`
   at `0x144df273c`; nonzero sets `dl=1` and `0x144df2763 test dl,dl; jne`
   returns false. `CalcVictoryCoinReward 0x144ded2b0` calls it at
   `0x144ded350`; `test al,al; je` skips the `+OverkillCoinPerAlcohol(+0xf0,
   default 5) * excess` term. On `af2ddd78` `src/gameplay/scoring.cpp:1887,
   2152` hardcode `byte_0x120 = 0` and `CheerState` (`main_game_session.cpp`
   ~2203) evaluates overkill before computing `player_busted` (~2242). My
   independent A/B probe (`reports/evidence/fix12/agent-19/final/ab_probe_*`)
   on `af2ddd78` shows BustBoth (player 17/14, Fam 17/6, excess 11 >= margin
   10): `overkill=true excess=11`, `victory_coin base=123 coins=123`, coin
   5->128, while the original pays `2*34 = 68` coins (no +5*11). The agent-16
   original-exe audit on `af2ddd78` reports **26/40 passed, 14 failed**.
2. **a14 persist-failure truthfulness + int32 ending-token round-trip (FIXED):**
   `launch_gameplay` cast `(void)search_runtime->persist()` and still set
   `gameplay_progress_written_back=true` on failure; `SearchRuntime` ended
   tokens dropped negative/>1e9 int32 ids that the bridge/ArrayProperty int32
   accepts and did not dedupe. Applied agent-14 `5c0b84ec` (source + bridge
   regressions + a52 audit update).
3. **Stale `fix12a_agent28_abort_callback_audit.py` (FIXED):** 44/45 on
   `af2ddd78` because it still expected the 5-arg `CS_Battle_GameOver` call;
   merged fix12b F5 uses 6 args with explicit `failed=on_done` (matches Kismet
   all callbacks -> shared `@508`). Accepts legacy 5-arg or 6-arg
   `failed==on_done` now (from agent-6 `6c9f9af7`) -> 45/45 + 3 parity tests.
4. **Stale lifecycle probe v2 (FIXED):** did not compile on the final tree
   (`ProgressSnapshot::initial_lp` removed, `enter_ending` removed, new pure
   virtual `PresentationService::pop_coin_ui`), and 6 ordering checks still
   expected the old post-`script_completed` result-command order. Adapted to
   final tree (`enter_state`, `pop_coin_ui` sink) and corrected expectations
   to the verified final ordering (decoded result-script commands before
   `script_completed`), and added the `a16`-named regression tests +
   `tools/parity/fix12a_agent16_overkill_busted_audit.py` -> probe **61/61**,
   audit **40/40**.

### Changes

Branch `agent-19/help-fix12` commits on top of merged owner `af2ddd78`
(`12d6192b` merge, only Round-1 helper evidence/report files differ from
owner tree):

- `2ba03a0e` - cherry-pick of agent-21 `9480e9de` **source+tests only**
  (excluded agent-21 report/evidence paths): `VictoryCoinInput::player_busted`,
  `evaluate_overkill(..., bool player_busted=false)`, `evaluate_victory_coin_
  reward` feeding `player_status.byte_0x120`, `CheerState` computing
  `player_busted`/`fam_busted` before overkill and passing it,
  `evaluate_session_victory_coin` forwarding `ctx.last_player_busted`,
  `apply_fam_overkill`/`apply_battle_overkill`/P03-C bridge/`RuntimeEngine`/
  `scoring_ui::bind_overkill` threading, plus regressions in `test_scoring.cpp`,
  `test_main_game_session_results.cpp`, `test_event_conditions.cpp`,
  `test_event_router.cpp`, `test_fix12_agent51_overkill_bridge.cpp`,
  `test_scoring_ui.cpp`.
- `6b8fc620` - cherry-pick of agent-14 `5c0b84ec`:
  `src/gameplay/search_runtime.cpp` int32 ending-token parse/dedupe,
  `src/ps4_app/runtime_engine.cpp` checked persist result in `launch_gameplay`,
  `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` A/B regressions,
  `tools/parity/fix12a_agent52_polarity_bridge_audit.py` updated to require
  checked persist.
- `cee124c2` - from agent-6 `6c9f9af7`: `tools/gameplay/fix12a_agent28_abort_
  callback_audit.py` accepts merged 6-arg GameOver `failed=on_done` (still
  accepts legacy 5-arg) + `tests/parity/test_fix12a_agent28_abort_callback_
  audit_final.py` (3 tests).
- `80684e91` - adapt `tools/gameplay/fix12_lifecycle_probe/fix12_lifecycle_
  probe.cpp` + `run_probe.ps1` to final tree (`ProgressSnapshot.initial_lp`
  removed, `enter_ending` -> `enter_state`, `pop_coin_ui` virtual sink).
- `17f21cb2` - add agent-16-named regressions
  (`fix12a_agent16_is_fam_overkill_excludes_busted_player`,
  `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`),
  `tools/parity/fix12a_agent16_overkill_busted_audit.py` (from agent-16
  `bc878e70`), and correct lifecycle-probe stale result ordering checks to the
  final verified commands-before-`script_completed` semantics (probe 61/61).
- Evidence under `reports/evidence/fix12/agent-19/baseline/` (owner
  `af2ddd78` baseline logs), `reports/evidence/fix12/agent-19/final/` (fixed
  tree logs including exact commands/results), and
  `reports/evidence/fix12/agent-19/final_summary.json`.

### Verification

Fresh Release configure/build (`cmake -S . -B ... -G Ninja
-DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
-DG_BUILD_TESTS=ON`; build exit 0).

| Check | Baseline `af2ddd78` | Fixed helper tree `17f21cb2` |
|---|---|---|
| ctest | 205/205 passed | **205/205 passed** |
| `dg_gameplay_session_tests` | 69/69 | **71/71** |
| `dg_scoring_tests` | 18/18 | **19/19** |
| `dg_event_runtime_tests` | - | **98/0 failed** |
| `dg_scoring_ui_tests` | - | **11/11** |
| a9 bridge / a51 bridge tests | - | **all passed / PASS** |
| agent-16 overkill-busted exe audit | 26/40 (14 FAIL) | **40/40 PASS** |
| a28 abort callback audit | 44/45 (stale 5-arg) | **45/45 PASS** |
| pin consistency audit | PASS 40/0, r15 `84d8b725fc947348`, seed12345 `e8295db5d337a882`, p20 `a079ce1b...` | **PASS 40/0, identical pins/traces (no refresh)** |
| r15 committed artifact | hash `84d8b725fc947348`, sha256 `4417b1ab...`, 37,580 B | **OK unchanged** |
| p20 playthrough | 770/768/106,429 B/`a079ce1b...` | **x2 deterministic, validate/golden/determinism PASS** |
| p20 a47 / a35 / a31 / a9 host | 79/79 / PASS / PASS / PASS(10) | **79/79 / PASS / PASS(2 identical) / PASS(10, skip linkage)** |
| p07_validate --exe | OVERALL PASS (476/476, 111/111, 88+14) | **OVERALL PASS** |
| par03 boundary / exe audit | 171/171+7/7 / 216/216 | **171/171+7/7 / 216/216** |
| script spec / condition probe | 81+7 / 11+7 | **81+7 / 11+7** |
| a53 / a49 / a57o / a57e | 36/36 / 22/22 / 8/8 / PASS | **36/36 / 22/22 / 8/8 / PASS** |
| a6r / a22 / a40 / a19 / a6c / a52 / a56 / a9 | PASS / PASS / PASS / 7/7 / 93/93 / 42/42 / 26/26 / 26/26 | **PASS / PASS / PASS / 7/7 / 93/93 / 42/42 / 26/26 / 26/26** |
| p95 crossreview | PASS 14/2W/0F | **PASS 14/2W/0F** |
| parity unittest | 407 OK (skip 4) | **410 OK (skip 4)** |
| reference flow | 818 rec / 146,463 B / `e11f4bbe...` / 63 checks | **same 63/63 deterministic** |
| AV cue table | OK `5c38fa85...` | **OK unchanged** |
| lifecycle probe v2 | not compilable (stale) | **61/61 PASS** |
| A/B probe BustBoth | overkill=true excess=11 **base/coins=123**, coin 5->128 | **overkill=false excess=0, base/coins=68**, coin 5->73 |
| A/B probe BustBartender control | overkill=true excess=11 base/coins=91, coin 5->96 | **overkill=true excess=11 base/coins=91, coin 5->96** |

All command outputs are copied compactly under
`reports/evidence/fix12/agent-19/baseline/` and `.../final/`; full
machine-readable summary in `.../final_summary.json`. No original game
files or large traces were committed.

### Handoff / Next steps

- **Owner a20 / integrator:** on `af2ddd78`, cherry-pick/merge the
  player-busted gate fix (`2ba03a0e`, equivalent to agent-21 `9480e9de` or
  agent-16 `1a51af47`), the a14 integrity fix (`6b8fc620` = `5c0b84ec`), and
  the a28 audit fix (`cee124c2`), plus the lifecycle-probe adaptation if tools
  should run on the final tree. Pins/traces do not change (traces are
  byte-identical across the fix). The one confirmed open behavioral mismatch
  on `af2ddd78` is closed on this helper branch.
- **Templates for final evidence:** run the matrix in
  `final_summary.json` on the new final head after merging; keep
  `analysis/parity/p20_trace_golden.json`, `analysis/gameplay/r15_full_round_
  trace.txt` and `analysis/parity/p20_full_playthrough.trace.jsonl` unchanged.
- **Still OPEN residuals from owner report (not regressed, not claimed fixed):**
  Ending_02 `CS_EVENT_100_00` suppression vs optional follow-up,
  `WB_Ending_Kari Delay(5.0)` collapsed to tick 1, `WaitNext` 0.1 s step,
  `ShowGrowthScreen`/`growth_is_level_up_only`, `HideEnding`/`SetBGMVolume`
  durations, `B_SHOW_GROWTH_LEFT`.
- **Blocked (never claimed):** PS4 console/hardware verification 0/12, live
  original runtime capture `B_RUNTIME_CAPTURE`, full K2 bytecode cross-check
  `B_BP_BYTECODE`, per-result retry option bytes `B_RETRY_OPTION_BYTES`.
