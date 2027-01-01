# fix12 — helper agent-44: F5 scoring helper initial-status mismatch + integrated-base verification

## Summary

Helper slice on branch `agent-44/help-fix12` (worktree branch `a44-fix12-work`), based on an integrated tree of
`origin/agent-57/help-fix12` `7602f502` + `origin/agent-15/help-fix12` `68d3eaf5` + `origin/agent-18/help-fix12`
`8898db4e` over the owner fix-as-found commit `c51e2131` (merge commits `d32450f7`, `69252ec4`).

Fixed the remaining F5 scoring-helper mismatch flagged by agent-18: `simulate_growth_transition` built the
initial `GetLevelParams` status rows with `old=0` instead of `old==new`, which made the first growth-transition
`Add Status Up Item` rows appear changed (arrow/new visible, `StatusUpChanged`/StatUp SE). Original exe
disassembly of `MakeLevelParamsFromRow` `0x144e03bd0` and builder `0x144e03c10`, the recovered p07 model and
`scoring_vectors.json` H4/U04 all agree initial rows are `OldValue == NewValue == row.value` (flag 0 emits all
4 descriptors; flag 1 is the changed-only diff). Fixed in `src/gameplay/scoring.cpp` with a new scoring test.

Also refreshed the stale merged-tree test/audit pins (568 -> 581 F5 GameOver rows, new FNV hashes, 1096 executed
script commands, 754/752 playthrough records), verified the unmodified agent-23 lifecycle probe (F5 8/8 PASS),
and re-ran the required par03 scoring audits, adapted original-exe differential, `p07_validate --exe`, full
ctest, session trace and playthrough. Evidence is committed under `reports/evidence/fix12/agent-44/`.

## Findings

1. **F5 scoring helper mismatch (fixed).**
   - Before: `src/gameplay/scoring.cpp` `simulate_growth_transition` called
     `status_list.add_or_update(category, 0, row.value)` for the initial rows; after: `(category, row.value, row.value)`.
   - Original exe `objdump -d -M intel` at `0x144e03bd0` (`MakeLevelParamsFromRow`, entry16
     `40534883ec204533c94c8bc2488bd9e8`): `xor r9d,r9d` (flag 0), `mov r8,rdx` (new row pointer = old row pointer),
     `call 0x144e03c10`.
   - Builder `0x144e03c10` (entry16 `4c8bdc45884b204d8943184989531041`) loads descriptors from table
     `0x14793c9e0..0x14793ca40` (stride `0x18`, 4 descriptors), element size `0x28`, tests `r9b` at
     `0x144e03c8c` and **skips** the `cmp r15d,r12d; je 0x144e03df3` equal-row filter when flag is 0. It writes
     the old value at `[rsi+0x20]` (`0x144e03deb`) and the new value at `[rsi+0x24]` (`0x144e03def`). With
     `r8==rdx` both values are identical for every descriptor.
   - `MakeLevelUpParamDiff` `0x144e03bf0` (entry16 `40534883ec2041b101488bd9e80f0000`) sets `r9b=1` and passes
     distinct old/new rows, so only changed descriptors are emitted (e.g. H4_U04_003 level 1->3 diffs).
   - `tools/gameplay/p07_scoring_model.py` `make_level_params_from_row` (L1067, fingerprint
     `MakeLevelParamsFromRow 0x144E03BD0`) already models this; `analysis/gameplay/scoring_vectors.json`
     `H4_U04_001_level_params_row1` expects old==new for all 4 fields (AlcoholMax 15/15, TrickCount 0/0,
     HandLimit 2/2, LP 0/0).
   - The F5 session path (`main_game_session.cpp` ~L2323-2337) already used
     `evaluate_status_up_update(row.value, row.value)`; score trace output is therefore unchanged by this fix.
     A build with `scoring.cpp` reverted produced the identical playthrough sha256
     `6dbcff829a1d3ed9f2dc040650094d4036b85d8a505671d1e9575c8c61556861`.

2. **Independent original-Kismet re-extraction (local cache, no duplicate commit).**
   - Ran agent-23's committed extractor (sha256 `235188dcd9e84f98503ed1fc7768e05313c609c7dcd91cb89cb8b99a660528a3`)
     against `C:\dgps4-cache\original` (exe 151,393,064 B sha256
     `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
   - Output: 114,635 B sha256 `b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae`;
     142 pinned statement rules checked, 23 function entries checked, 9 assets loaded, 0 failed. Matches
     agent-23/a18 F5 evidence.

3. **Merged-tree pin shift is expected, not a regression.**
   - a57+a15+a18 merge: `run_full_round_scenario` now 581 entries / 32 ticks / FNV `090192b9b954a3d9`
     (before F5: 568 / `aa251774ca587d40`); seed 12345: 581 / `dcf65f02bf92e7c2` (was 568 /
     `11582cb9482299e1`); playthrough 754 records / 752 body (was 741/739); executed script commands 1096
     (was 1089; 57 executions, 0 faults in playthrough).
   - First ctest run on the merged tree: 196/201, with 5 failures (#137, #185, #186, #190, #200) all being
     stale-pin assertions on those numbers. After refreshing pins: 201/201 PASS.

4. **Unmodified agent-23 lifecycle probe on this tree (rebuilt against this build):**
   - Total 17/36 (expected for this base; F1/F2/F7 fixes are on other pending helper branches).
   - `f5_gameover` **8/8 PASS** (confirms a18 F5 lifecycle on merged base, including R2-3/OnAborted interaction).
   - `f7_ending_01` 3/6, `f1_f7_bustboth_t27` 2/6, `f2_bustbartender_t26` 2/8,
     `f2_bustbartender_t26_fam_already_won` 2/8 — residual F7 (a60 `1f013c9d`), F1 (a20/a46), F2 (a53/a20)
     failures outside this slice and outside this integration base.

5. **Event-ID collision note from agent-57:** on this tree only `kGameOverSkipGrowth = 1022` is allocated
   (`main_game_session.h:92`); no `kCoinFlipPressed` constant is present. Merging a13's round-2 branch
   (`79316381`, which renumbered `kCoinFlipPressed` to 1023) avoids the 1022 alias.

## Changes

- `src/gameplay/scoring.cpp`: initial `simulate_growth_transition` status rows now
  `add_or_update(category, row.value, row.value)` with recovered MakeLevelParamsFromRow comment.
- `tests/gameplay/test_scoring.cpp`: new `growth_transition_initial_level_params_old_equals_new` covering
  plain initial rows (4 equal rows, arrow/new hidden, 4 `StatusUpEqual`, no `StatusUpChanged`, events
  registered) and level-up diffs (2 diffs, `StatusUpChanged`, alcohol 15->16 visible).
- Stale-pin refresh for the merged tree:
  - `tests/gameplay/test_story_script_runner.cpp` (568 -> 581, hash)
  - `tests/gameplay/test_main_game_session_scenario.cpp` (581, hash, last-line seq 581, seed12345 hash)
  - `tests/ps4_app/test_runtime_real_flow.cpp` (581, hash)
  - `tests/ps4_app/test_runtime_engine.cpp` (hash, commands 1089 -> 1096)
  - `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp` (581, hashes)
  - `tests/playthrough/CMakeLists.txt` (regex 741/739 -> 754/752)
- `tools/parity/p20_agent47_scoring_flow_audit.py` + `tests/parity/test_p20_agent47_scoring_flow_audit.py`:
  default session pins -> 581 / `090192b9b954a3d9`, seed 12345 -> 581 / `dcf65f02bf92e7c2`; comments updated.
- `reports/evidence/fix12/agent-44/scoring_initial_status_and_verification.json` (15,396 B, sha256
  `c02c4081f052efaa22556a445abc55ec23e3240835aaf08a1acf6b4dec4bba29`): derived evidence only (disassembly
  facts, vector/model references, test/audit/trace/playthrough results, probe summary, residuals/blockers).
- No original game files/binaries/media committed; copied agent-23 extractor removed after local run.

## Verification

- Build: CMake Release Ninja with MinGW g++ (`C:/mingw64/bin/g++.exe`), build dir
  `C:\dgps4-a44\work\a44_fix12_build` (667 targets), `cmake --build ... -j 8` rc=0.
- `dg_scoring_tests.exe`: `Summary: 18/18 tests passed, 0 failed checks`.
- `dg_gameplay_session_tests.exe`: `Summary: 46/46 tests passed, 0 failed checks`.
- `ctest --output-on-failure -j 8`: **201/201 passed (100%, 0 failed)** (23.63 s).
- `python -X utf8 tools/parity/par03_boundary_audit.py --harness ...\dg_p16_agent5_scoring_conformance.exe`:
  `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`.
- `python -X utf8 tools/parity/par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir analysis\gameplay\extracted\data`:
  `checks=216 passed=216 failed=0 verdict=PASS` (candidate_metadata 17/17, cooked_data 93/93, defect_anchor
  4/4, exe_identity 5/5, fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10).
- `python -X utf8 tools/gameplay/p07_validate.py --exe`: `[vectors] 476/476 PASS units=30`,
  `[exe] ... fingerprints 88/88 + data_checks 14/14 PASS`, **OVERALL PASS**.
- Adapted agent-43 original-exe differential (`reports/evidence/fix03/par03_probe43_fix03b.py`, Unicorn
  emulation vs candidate model): **SUMMARY {'MATCH': 197} total 197**, no non-MATCH cases.
- `dg_gameplay_session_trace full_round` (LF stdout): 581 entries, 32 ticks, hash `090192b9b954a3d9`,
  36,026 B sha256 `4d2d132c2df4388e9c37574a92090ed7807b22161c65d9e15d87005263658361`; `--seed 12345`: 581 /
  `dcf65f02bf92e7c2`, 36,026 B sha256 `4a7fecc0c34d9f0c8205e63f78acf006711210bac4acdf1fdf72ab162e5d1d8b`.
- `dg_playthrough --repo-root ... --seed 20261229`: `ok=1 records=754 body_records=752 final_tick=2674
  final_screen=load`, 103,886 B sha256 `6dbcff829a1d3ed9f2dc040650094d4036b85d8a505671d1e9575c8c61556861`;
  2 runs byte-identical; `p20_trace_tool.py validate` PASS; `p20_agent47_scoring_flow_audit.py` **79/79 PASS**;
  `python -m unittest discover -s tests/parity -p "test_p20*.py"` **134 tests OK (2 skipped)**.
- Unmodified agent-23 lifecycle probe: **f5_gameover 8/8 PASS**; total 17/36 with residual F7/F1/F2 failures
  listed above (out of this base's scope).
- Console/PENDING and live-original capture: **BLOCKED** (no PS4 hardware/Orbis runtime and no live
  original-game capture harness on this RDP); never claimed PASS.

## Handoff / Next steps

- Owner a31: `src/gameplay/scoring.cpp` + `tests/gameplay/test_scoring.cpp` are the self-contained F5 scoring
  fix and can be cherry-picked/merged independently; the pin refresh applies to this integrated base
  (a57+a15+a18) and must be re-derived once F1/F2/F7/F3-F4 helper slices are merged.
- F5 status: a18 lifecycle + this scoring-helper fix are ready; a32/58/21 can cross-verify. Next residual F5
  work is only docs/artifact refresh (below) and independent review.
- Residual work outside this slice: F7 (a60 `1f013c9d`), F1/F2 (a20/a46/a53), F3/F4 (a13 `79316381`),
  R2-3 residual (a49), plus refresh of `docs/gameplay/session_controller.md`,
  `docs/parity_playthrough.md`, `analysis/gameplay/r15_full_round_trace.txt` and p20 golden/trace artifacts
  (still show pre-F5 568/741/1089 numbers; intentionally left untouched to avoid cross-branch churn).
- Blocked items unchanged: live-original runtime capture (F2 double-award multiplicity
  `B_RUNTIME_CAPTURE`), retry-option bytes (`B_RETRY_OPTION_BYTES`), PS4 console verification. These are
  explicitly BLOCKED/PENDING, not PASS.

## Round 3 — independent verification of owner head c73d1677 + decoded HideCoinUI occurrence count

### Summary (round 3)

Independent verification of owner a20's early integration head `origin/agent-20/fix12` @ `c73d1677`
(MSVC Release build, full ctest), followed by a merge-up of that head into `agent-44/help-fix12`
(`ce7c3d92`) and a confirmed decoded-script mismatch fix: `CS_EVENT_010_00` executes
`BP_ChobiCommand_HideCoinUI_C` **twice** on its linear path, while `plan_battle_coin_flow` collapsed it into
one boolean and the session applied `HideCoinUI` only once. Evidence:
`reports/evidence/fix12/agent-44/r3_owner_head_and_hide_coin_ui_count.json`.

### Findings (round 3)

1. **Owner head `c73d1677` verification (independent, MSVC/Ninja Release, 667 targets, EXIT=0):**
   - `ctest` 195/201 passed, 6 failed (`gameplay.session_controller`,
     `dg_ps4_runtime_real_flow_tests`, `dg_ps4_runtime_engine_tests`,
     `dg_fix12_agent51_overkill_bridge_tests`, `dg_playthrough_tests`, `dg_playthrough_cli`).
   - All 6 are stale-pin assertions carrying `576/32/3a80607ffc002bcb` and playthrough `748/746`; actual
     behavior on `c73d1677` is `153 ticks / 597 entries / d4693f732f73531a` and playthrough
     `769 records / 767 body / a419bbc5...`. Session suite 48/50, 12 failed checks, all in the two golden
     tests. No substantive failure on this head.
2. **Confirmed F8/decoded mismatch — HideCoinUI occurrence count (fixed in this round):**
   - `analysis/gameplay/event_scripts_decoded.json` `CS_EVENT_010_00` top-level execution order contains
     `BP_ChobiCommand_HideCoinUI_C_2` (exec index 20, export 35) and `BP_ChobiCommand_HideCoinUI_C_3` (exec
     index 41, export 36), i.e. two executions on the linear default path. `CS_Battle_Win` has one (export
     126 @index 53), `CS_Battle_Draw` one (export 27 @index 30).
   - The decoded StoryScriptRunner path already proves this: existing
     `tests/gameplay/test_story_script_runner.cpp:745` asserts `CS_EVENT_010_00` `class_count(HideCoinUI) == 2`.
   - Port before fix: `scoring::BattleCoinFlowPlan::runs_hide_coin_ui` bool applied once in
     `apply_battle_result_script_commands`; `full_round` on `c73d1677` emitted a single
     `script_command|BustBartender|HideCoinUI` row. Fixed by adding `hide_coin_ui_count` (2 for
     `CS_EVENT_010_00`; 1 for Win/Draw/GetKey_Gold/GetKey_Silver) and looping the record +
     `out_coin_ui("WB_MainGame")` sink that many times (order becomes AddCoinBattleWin, HideCoinUI,
     HideOverkillBonus, HideCoinUI, ShowLevelUp, matching decoded exec order 8/20/21/41/44).
3. **a44 F5 scoring initial-row fix is still absent from `c73d1677` (and from a15 `6775a737`):**
   `simulate_growth_transition` still called `add_or_update(category, 0, row.value)`; the merge-up carries
   the `old==new` fix and its scoring test.

### Changes (round 3)

- Merge commit `ce7c3d92`: merged `origin/agent-20/fix12` `c73d1677` into `agent-44/help-fix12` (from
  `d16e93e4`, whose ancestry includes a15 `68d3eaf5` fix03/par03 + a18 F5 + a44 round-1). 11 pin/doc/tool
  conflicts resolved to owner `c73d1677` versions; `scoring.cpp` initial-row fix retained and a15
  `cached_alcohol`/`apply_level_row` scoring semantics present.
- `src/gameplay/scoring.h` / `src/gameplay/scoring.cpp`: `BattleCoinFlowPlan::hide_coin_ui_count` populated
  from decoded event-script occurrences (bool kept for compatibility).
- `src/gameplay/main_game_session.cpp`: `apply_battle_result_script_commands` runs HideCoinUI
  `hide_coin_ui_count` times (trace row + presentation `out_coin_ui` per occurrence).
- `tests/gameplay/test_scoring.cpp` + `tests/gameplay/test_main_game_session_results.cpp`: occurrence-count
  assertions (010 = 2; Win/Draw = 1; Lose = 0; session fresh-win `BustBartender` HideCoinUI count 2, repeat
  `CS_Battle_Win` 1, `BustBoth` `CS_Battle_Draw` 1).
- `reports/evidence/fix12/agent-44/r3_owner_head_and_hide_coin_ui_count.json`.

### Verification (round 3)

- Merged branch incremental build (MSVC 19.44.35230.0, Ninja, Release): EXIT=0 (80 targets).
- `dg_scoring_tests.exe`: `Summary: 18/18 tests passed, 0 failed checks`.
- `dg_gameplay_session_tests.exe`: `Summary: 48/50 tests passed, 12 failed checks` (identical stale-golden
  checks as `c73d1677`; all new HideCoinUI count assertions and existing F1–F7 semantic tests pass).
- `ctest`: 195/201, the same 6 stale-pin failures only; actual values now:
  - `dg_gameplay_session_trace full_round`: **598 entries, 153 ticks, hash `7c7c78abd8ec289b`**, 38,182 B
    sha256 `17eba93a24b92fd2d80bd95791f0239cc415f356069b0408009ae8130af2d80b`; HideCoinUI rows seq 368/369.
  - `--seed 12345`: 598 entries, 153 ticks, hash `fc9b0360af53d849`, 38,182 B sha256
    `5fc6640174022f64fb05ed8117acefb614ff5738f2d75f51186c4a9d30af51ec`.
  - `dg_playthrough --repo-root . --seed 20261229`: `ok=1 records=770 body_records=768 final_tick=2795
    final_screen=load sha256=508f220fd2228b8bbdb0fc2674b0d9271e46d669c5f079b953dd00ef2eaf4a7d`
    (two runs identical).
- Pins/goldens left at owner `c73d1677` values on purpose (owner regenerates once); do not take pin files
  from this branch.

### Handoff / Next steps (round 3)

- Owner a20: merge tip of `agent-44/help-fix12` **before** the single pin/golden regeneration so the new
  values above are what gets pinned. The tree delta vs `c73d1677` is a15 fix03/par03 content + a44 scoring
  fix + this HideCoinUI count fix + tests/report/evidence; conflicted pin/doc/tool files equal `c73d1677`.
- PS4 console/hardware and live-original runtime capture remain BLOCKED; `C:\dgps4-cache\original` was
  absent on this RDP so round 3 performed no fresh exe-dependent audit (a18/a32/a43 cover that leg).
