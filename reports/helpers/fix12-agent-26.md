# fix12 helper (agent-26) — round 3 final-tree verification + IsFamOverkill player-busted fix (with round-1 p87 conformance repair)

Assigned big-team rows exercised: **P93-37 / P95-20** (p87 Fam/skill +
level-data conformance debug/re-verify vs original shipping exe and cooked
data), plus helper verification for **fix12**.

## Summary

**Round 3 (2027-01-01, current — final-tree independent verification).**
I independently verified owner final tree `origin/agent-20/fix12` @
`af2ddd78` on a fresh RDP with the original shipping exe fetched
(`C:\dgps4-cache\original`, exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

- Confirmed the open original-vs-port mismatch on `af2ddd78`:
  `IsFamOverkill 0x144df26b0` gates on player status byte `+0x120`
  (`0x144df273c cmp byte ptr [rdx + 0x120], 0`), and
  `CalcVictoryCoinReward 0x144ded2b0` calls it at `0x144ded350` before adding
  the overkill coin term. The owner tree hardcodes `byte_0x120 = 0` and
  evaluates overkill before `player_busted`, so `BustBoth` with Fam overflow
  >= margin wrongly pays `+5 * excess` coins. On the clean `af2ddd78`
  worktree, agent-16's audit tool reports **26/40 checks passed, 14 failed**.
- Fixed on helper branch `agent-26/help-fix12`: cherry-picked agent-16's
  reviewed fix `1a51af47` as commit `203567ce` (only conflict was the
  `tests/gameplay/test_scoring.cpp` tail, resolved keeping both tests), and
  added my own independent regression test
  `fix12_agent26_bust_both_overkill_gate_drink40_and_draw_coin` (distinct
  inputs from agent-16: rule 0, drink 40, player 13/14 -> 22/14, Fam 8/6 ->
  17/6, excess 11, margin 10, base 78 not 133). After the fix the audit is
  **40/40**, my root-cause disassembly probe passes **5/5** anchors, and the
  full fresh Release build + gates are green.
- Confirmed and fixed the stale `fix12a_agent28_abort_callback_audit.py` tool:
  on `af2ddd78` it reports **44/45** because `GameOverState` now calls
  `run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done,
  on_done)` (6 args, explicit `on_failed=on_done`), while the tool only
  accepted the legacy 5-arg form. Updated the tool to accept legacy 5-arg or
  6-arg with `failed=on_done` (matches original Kismet where
  completed/aborted/failed all reach shared completion `@508`) -> **45/45**.
- Fresh verification on the fixed tree: Release Ninja build **673/673**
  targets rc=0, `ctest` **205/205**, `dg_gameplay_session_tests`
  **71/71**, `dg_scoring_tests` **19/19**, pin audit **40 checked / 0
  stale** (r15 `598/153/84d8b725fc947348`, seed12345
  `598/153/e8295db5d337a882`, p20 `770/768/106429 B/a079ce1b...`), fresh
  playthrough byte-identical + golden PASS + agent-47 scoring audit 79/79,
  reference flow `818 records / e11f4bbe... / 63 checks` deterministic,
  `par03_boundary_audit` **171/171** + 7/7 defects, independent exe audit
  **216/216**, `p07_validate.py --exe` **OVERALL PASS**, parity unittests
  **407 OK (skipped=4)**, duplicate-DG guard **462 tests / 0 duplicates**.
- Not silently rubber-stamped: several peer-verified fixes are still not in
  `af2ddd78` (agent-14 `5c0b84ec`, fix12b tip `2d999c83`, agent-49
  `33532a05`, agent-2 `f512a599`, agent-1 `95606468`, a29 pin-registry
  expansion). Details and exact evidence are under Findings and Handoff.
  PS4 hardware/console and live original runtime capture remain **BLOCKED**
  (0/12 console rows; not claimed PASS).

**Round 1 (historical, merged into owner tree as `40da1a69`).** Helper
verification on candidate `a44c4bd2` found that the p87 Fam/level-data
conformance tools pinned the pre-`393df311` hash of
`data/gameplay/levels.json` (`a5c8bc3e...`) while the tree carried
`51dc316c...`. I repaired the three tool pins, regenerated the three
committed JSON artifacts (only the pinned-sha line changed), updated the C++
vector test literal, and refreshed 24 stale rows in
`docs/formats/gameplay_data.md` plus the 26-file byte total. Those edits are
present in `af2ddd78` (verified this round: the three tools carry
`51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`). The
round-1 findings and evidence are retained below.

## Findings

### Round 3 findings (final tree `af2ddd78`)

1. **CONFIRMED + FIXED — IsFamOverkill player-busted `+0x120` gate missing
   in `af2ddd78` (original-vs-port mismatch).**
   Original exe anchors (my independent probe
   `reports/evidence/fix12/agent-26/round3/a26_exe_overkill_probe.py`, 5/5
   PASS, exe sha256 `9c657b78...`, ImageBase `0x140000000`):
   - `0x144df273c: cmp byte ptr [rdx + 0x120], 0` (IsFamOverkill
     `0x144df26b0`, Player status at `[[subsys+0xb0]+0x340]`),
   - `0x144df2745: mov dl, 1`,
   - `0x144df274e: je 0x144df2779` (busted flag set -> returns false),
   - `0x144ded350: call 0x144df26b0` (CalcVictoryCoinReward
     `0x144ded2b0`),
   - `0x144da9872: mov byte ptr [rcx + 0x120], 1` (Bust `0x144da9860`).

   On the clean `af2ddd78` detached worktree
   (`work\a26-r3\baseline`), `fix12a_agent16_overkill_busted_audit.py
   --exe <original>` reports **26/40 passed, 14 failed** (evidence
   `a16_audit_baseline_af2ddd78.json` and `.txt`). Root cause (reviewed in
   source): `src/gameplay/scoring.cpp` sets `status_obj["byte_0x120"] = 0`
   in `evaluate_overkill` / `evaluate_victory_coin_reward`;
   `CheerState` in `src/gameplay/main_game_session.cpp` evaluated overkill
   before computing `player_busted`; `VictoryCoinInput`/`evaluate_overkill`
   had no `player_busted` input; `bind_overkill`,
   `apply_battle_overkill` and runtime-engine paths did not forward it.

   Fix (cherry-pick `203567ce` == agent-16 `1a51af47` on `af2ddd78`, full
   diff reviewed): adds `bool player_busted = false` to `VictoryCoinInput`,
   `evaluate_overkill`, `apply_fam_overkill`,
   `RuntimeGameplayService::apply_battle_overkill`, `bind_overkill`; sets
   `byte_0x120 = player_busted ? 1 : 0`; moves `player_busted`/`fam_busted`
   computation before overkill evaluation in `CheerState` and publishes
   `ctx.last_player_busted` / `ctx.last_fam_busted`; forwards the flag in
   `evaluate_session_victory_coin`, the StoryScriptRunner bridge,
   `event_runtime` condition providers/router, `scoring_ui` and
   `ps4_app/runtime_engine.cpp`.

   My independent regression test
   `fix12_agent26_bust_both_overkill_gate_drink40_and_draw_coin`
   (`tests/gameplay/test_main_game_session_results.cpp`) uses a different
   input vector from agent-16's drink-10 case:
   - Direct scoring: `evaluate_overkill(17, 6, {}, true)` -> excess 11,
     `overkill=false`; with `player_busted=false` -> `overkill=true`;
     `evaluate_victory_coin_reward(alcohol_score=39, excess=11)` -> 78 with
     `player_busted=true` vs 133 when not busted (2*39 + 5*11).
   - Organic: rule 0, drink 40 (+9 both), player 13/14 -> 22/14 (busted),
     Fam 8/6 -> 17/6 (overflow 11 >= margin 10) -> `BustBoth`; trace
     `overkill|Cheer|player=22/14 fam=17/6 excess=11 margin=10
     overkill=false alcohol_score=39`, `busted_select ... true true`,
     `victory_coin|BustBoth|base=78 coins=78 resolved=true unresolved=`,
     `add_coin|BustBoth|amount=78 coin=0->78`, coin 78, `last_coin_delta`
     78, `HideCoinUI`, `restart_main_game`.
   After the fix, agent-16's audit is **40/40** on the fixed tree (rc=0)
   and all pinned traces stay byte-identical (no pin refresh needed).

2. **CONFIRMED + FIXED — stale a28 abort-callback audit on `af2ddd78`
   (tool expectation, not product code).**
   On `af2ddd78` the committed tool gives **44/45** (baseline evidence
   `a28_baseline.json` / `.txt`): only `gameover_callbacks_shared_completion`
   fails because the final tree's `GameOverState` (line 3095 baseline, 3103
   on fixed tree) uses the 6-arg F5 contract
   `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{},
   on_done, on_done)`. I patched
   `tools/gameplay/fix12a_agent28_abort_callback_audit.py` to accept the
   legacy 5-arg form or 6-arg with `a[1]=="true"`, `a[2]=="on_done"`,
   `a[4]=="on_done"`, `a[5]=="on_done"`. Result: **45/45**, rc=0, with
   `failed=on_done` (evidence `a28_abort.json`, `a28_audit_fixed.txt`).
   The committed copy of the a28 evidence under
   `reports/evidence/fix12a/agent-25/` was not edited (other agent's
   evidence); owner/integrator should refresh that artifact with the fixed
   tool.

3. **FIXED TREE VERIFICATION PASS (host, original-exe-backed).**
   All numbers and hashes under Verification below were produced this
   round on the fixed tree (branch commit `203567ce` + local test/tool
   edits). Full clean Release configure + Ninja build 673/673, ctest
   205/205, session 71/71, scoring 19/19, pins 40/0 stale, r15
   `84d8b725fc947348` / seed `e8295db5d337a882`, p20 `a079ce1b...`, fresh
   playthrough/golden/agent47 79/79, reference flow `e11f4bbe...` 63
   checks deterministic, par03 boundary 171/171 + 7/7 and independent exe
   audit 216/216, p07 OVERALL PASS, parity unittests 407 OK (skipped=4),
   duplicate-DG guard 462 tests / 0 dups. No source regression observed.

4. **OPEN — peer-verified commits still absent from owner final
   `af2ddd78`** (reported by peers this round; not all independently
   re-verified by me, recorded so the owner does not claim closure on
   stale state):
   - agent-14 `5c0b84ec`: persist-failure truthfulness in `launch_gameplay`
     + SearchRuntime int32 ending-token round-trip/dedupe (also breaks
     a52's exe-backed evidence unless merged); absent from `af2ddd78`.
   - fix12b tip `2d999c83`: `tools/gameplay/check_duplicate_dg_tests.py`
     duplicate-DG guard + corrected `reports/tasks/fix12b.md`; absent
     (the extracted guard from `origin/agent-13/fix12b` passes on our
     fixed tree: 462 tests, 0 duplicates; 459 on `af2ddd78`).
   - agent-49 `33532a05`: `handle_wb_gameover_navigation` still calls
     `ResetProgressForNewGame` unconditionally, while original
     `0x144e106f0` early-returns before rebuild on Blocked/Pending/
     ConsumedContinue/RestoredLastBattle/rejected Challenge. Not in
     `af2ddd78`.
   - agent-2 `f512a599`: `RuntimeEngineStatus.gameplay_endings_recorded`
     lifetime-vs-per-launch counter; agent-1 `95606468`: T27
     RestartMainGame actor alcohol/bust reset (original `0x144df5ed0`
     loops both actor slots); agent-21 `9480e9de`: alternate clean
     IsFamOverkill fix on `af2ddd78` (if owner prefers that copy over our
     `203567ce`, merge one copy only).
   - a29 pin-registry expansion / a9 bridge test pin literals: currently
     unregistered in the pin audit (audit passes 40/40 as committed; not
     a failure, coverage gap).
   - stale docs/report items flagged by peers (`docs/parity_playthrough.md`
     row still 769/767 vs fresh 770/768; `fix12.md` placeholder wording;
     stale 5 wiring pins in `p87_agent1_state_contract_verify.py`).

5. **BLOCKED (unchanged).** No PS4 hardware/console execution (0/12
   console rows) and no live original-game runtime capture in this
   environment. Console/live-capture items stay BLOCKED, not PASS.

### Round 1 findings (historical; p87 changes are in `af2ddd78` via `40da1a69`)

1. **FIXED — p87 conformance pins broken by p95 source-metadata refresh.**
   Commit `393df311` (P95-30) updated `source.censusSha256` /
   `source.extractedIndexSha256` in all 24 sourced `data/gameplay/*.json`
   files, changing `data/gameplay/levels.json` from
   `a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c` to
   `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`
   (both 31,352 bytes, only `source` changed; evidence
   `reports/evidence/fix12/agent-26/levels_content_equivalence.json`).
   `ef073ce9` and `4bf6eace` refreshed compile-data tests and parts of the
   documentation but missed the p87 pins, the p87 generated JSONs, the C++
   test literal, and the per-dataset hash table in
   `docs/formats/gameplay_data.md`.
   Baseline failures reproduced before editing:
   - `python tools\gameplay\p87_fam_level_conformance.py` rc=1:
     `FAIL: source hash changed for data/gameplay/levels.json: expected a5c8bc3e..., got 51dc316c...`
   - `python tools\gameplay\p87_agent43_level_state_vectors.py` rc=1:
     `data/gameplay/levels.json hash changed: 51dc316c... != a5c8bc3e...`
   - `python tools\rev\p87_agent57_level_cost_native.py --check` rc=1:
     `pinned input changed: normalized levels.json ... 51dc316c... != a5c8bc3e...`
   Note the native p87 agent-43 test binary still passed 4075/0 against the
   stale vectors, so only the generators caught the drift.

2. **FIXED — stale gameplay-data documentation hashes.**
   `docs/formats/gameplay_data.md` table rows for 24 of 25 datasets still
   carried pre-`393df311` hashes (all old bundle-snapshot hashes; only
   `r03_bundle` was unchanged), and its "26 JSON files" total was wrong by
   18,000 bytes. All 25 table rows now match `data/gameplay/index.json` and
   actual file bytes (`table rows 25 / checked 25 / mismatched 0`); totals now
   equal 3,996,521 dataset bytes + 13,794 index bytes = 4,010,315 bytes.
   `data/gameplay/index.json` (`ce1c8587...`, 13,794 B) and
   `analysis/gameplay/gameplay_fragment.json` (`75ca8457...`, 9,607 B) already
   matched the refreshed documentation pins.

3. **OPEN (owned by agent-46) — session never advances `ctx.game_level_index`.**
   `src/gameplay/main_game_session.h:698` initializes `int game_level_index = 1;`
   and no code in `src/` assigns to `ctx.game_level_index`; all uses are reads
   (`main_game_session.cpp:978,1023,1209,2263`). The recovered Fam/level state
   supports 5 levels/111 rounds and HardModifiers at level 5
   (`src/gameplay/p87_agent43_fam_level_state.cpp:84,153`,
   `src/gameplay/p16_agent12_fam_session.cpp:32`), and native `Ctx+0x19c` is
   the 1-based current level (`analysis/gameplay/fam_runtime_recovered.json:81,565`;
   level advance gate `0x144e2e820` / TryAdvance `0x144e35b20` recorded in
   `docs/gameplay/p06_agent50_conformance_audit.md` D09). Fresh traces confirm
   the gap on this candidate: the 597-entry full-round trace has one
   `level_runtime` row `level=1 round=1`; the 769-record playthrough trace has
   only `data.level` value `1` and zero occurrences of `level=2..5`.
   I did not edit this (agent-46 owns the wiring; no competing fix).
   `origin/agent-46/help-fix12` @ `d6d950a8` was checked and does not yet
   contain the wiring.

4. **OPEN (final-integration refresh) — 5 stale wiring pins in
   `p87_agent1_state_contract_verify.py`.**
   The verifier exits 1 only because five `wiring_pin` entries pin pre-fix12
   SHA-256 values of `CMakeLists.txt`, `src/gameplay/CMakeLists.txt`,
   `src/gameplay/main_game_session.cpp`, `src/gameplay/main_game_session.h`,
   and `tests/gameplay/CMakeLists.txt`. Everything else passes:
   state_rows 5192 / 0 mismatches, catalog 998 / 0, dossier 837 / 0,
   invariants 3800 / 0, model parity 4948 / 0, wiring checks 14 / 0 failed,
   negative controls 17/17 detected, raw/source provenance pins OK.
   Previous season recorded the same 5 expected drifts on this candidate; the
   final fix12 integrator should refresh these pins once the slices settle
   (re-running the same command without `--allow-source-drift` then).
   Not re-run this round; peer agent-57 reported the same stale-pin note on
   `af2ddd78`.

5. **LOW / not fixed — stale help text in p20 audit tool.**
   `tools/parity/p20_agent47_scoring_flow_audit.py` help text still says the
   "current merged fix12 golden" is `571eb369dfbe3c52` (lines 12/23/73/499)
   while the actual constant `P86_SESSION_TRACE_HASH` is
   `d4693f732f73531a` and the audit passes 79/79 against the fresh trace.
   Out of p87 scope; left untouched to avoid colliding with parity owners.

6. **Adjacent note (out of scope, unchanged).**
   After `393df311`, `analysis/ui/recovered_ui_flow.json` and
   `analysis/ui/widget_assets_map.json` still embed the old
   `data/gameplay/tips.json` hash (`4e5f9be80fab...`; current file hashes to
   `b956e03678ab...`). No run gate in this matrix failed on it. Frozen bundle
   snapshots `analysis/bundle/manifest.json` and
   `analysis/bundle_v2/manifest.json` also keep pre-`393df311` payload hashes;
   `tests/ps4/test_bundle_reference.py` passes 15/15 and they should not be
   silently rewritten without rebuilding the bundles.

## Changes

### Round 3 changes (on `agent-26/help-fix12`)

Branch top: `203567ce` (`fix12a helper agent-16: IsFamOverkill player-busted
(+0x120) gating in overkill/victory coin`, cherry-pick of `1a51af47` onto
the owner `af2ddd78` tree) plus this commit:

- `tests/gameplay/test_main_game_session_results.cpp`: added independent
  regression `fix12_agent26_bust_both_overkill_gate_drink40_and_draw_coin`
  (direct scoring probes + organic Cheer -> BustBoth -> deferred
  CS_Battle_Draw -> T27 draw coin 78 path).
- `tools/gameplay/fix12a_agent28_abort_callback_audit.py`: accept legacy
  5-arg or 6-arg (`failed=on_done`) GameOver `run_script` contract;
  `gameover_callbacks_shared_completion` passes on the final tree.
- `reports/evidence/fix12/agent-26/round3/`: 30 evidence files:
  `configure.log`, `build.log`, `build_inc.log`, `ctest.log`, `session_tests.log`,
  `scoring_tests.log`, `pin_audit.json`, `a16_audit_baseline_af2ddd78.json`,
  `a16_audit_fixed.json`, `a28_baseline.json/.txt`, `a28_abort.json`,
  `a28_audit_fixed.txt`, `a26_exe_overkill_probe.py/.json`,
  `p20_fresh.trace.jsonl`, `p20_fresh.summary.json`, `p20_validate.json`,
  `p20_golden.json`, `p20_agent47.json/.txt`, `par03_boundary.json`,
  `par03_independent_exe.json`, `p07_validate.log`,
  `parity_unittest.log`, `ref_flow_evidence.json`, `ref_flow.log`,
  `dup_dg_guard.json`, `check_duplicate_dg_tests.py` (extracted from
  `origin/agent-13/fix12b`), `git_log.txt`.
- Cherry-pick `203567ce` also brings agent-16's original fix files:
  `src/gameplay/scoring.cpp`, `src/gameplay/scoring.h`,
  `src/gameplay/main_game_session.cpp`,
  `src/event_runtime/src/condition_providers.cpp`,
  `src/event_runtime/src/event_router.cpp`,
  `src/scoring_ui/scoring_ui.cpp`, `src/ps4_app/runtime_engine.cpp`,
  corresponding tests (`tests/gameplay/test_scoring.cpp`,
  `test_main_game_session_results.cpp`, `test_event_router.cpp`,
  `tests/scoring_ui/test_scoring_ui.cpp`), audit tool
  `tools/gameplay/fix12a_agent16_overkill_busted_audit.py`, and agent-16's
  report/evidence under `reports/helpers/fix12a-agent-16.md` and
  `reports/evidence/fix12a/agent-16/`.

### Round 1 changes (merged into owner tree as `40da1a69`; present in `af2ddd78`)

- `tools/gameplay/p87_fam_level_conformance.py`: `LEVELS_SHA256` updated to
  `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`.
- `tools/gameplay/p87_agent43_level_state_vectors.py`: `NORMALIZED_SHA256`
  updated to the same value.
- `tools/rev/p87_agent57_level_cost_native.py`: `NORMALIZED_LEVELS_SHA256`
  updated to the same value.
- `tests/gameplay/p87_agent43_fam_level_state_test.cpp`: expected
  `source.levels_data_sha256` literal updated to the same value.
- `analysis/gameplay/p87_fam_level_conformance.json`: regenerated with
  `--write`; only `files.levels_json.sha256` changed. New artifact:
  121,741 B, sha256
  `9107e40a07431b71cc78c9b9947e43d9bdca981ebffd68f83b24b4cdfb12307b`
  (was `4d01544b...`).
- `analysis/gameplay/p87_agent43_level_state_vectors.json`: regenerated with
  `--write`; only `source.levels_data_sha256` changed. New artifact:
  261,672 B, sha256
  `543df830c51db4b929b5dde712929cdcd957b10ec0077166bad2d3d64bcdf22c`.
- `analysis/gameplay/p87_agent57_level_cost_native.json`: regenerated with
  `--write`; only `normalized_levels_json.sha256` changed. New artifact:
  2,641,758 B, sha256
  `287511b79b782ff5d5d3a04589accd5a462a7578ad428dcaf2caef066e2f66f7`.
- `docs/formats/gameplay_data.md`: refreshed 24 stale dataset SHA-256 table
  rows from actual files / `data/gameplay/index.json`; corrected 26-file byte
  total to 4,010,315. File sha256
  `1bdb4ec5e4830c50f826501b977af3a8341b6f063991571c53e044573de7989a`.
- Evidence added under `reports/evidence/fix12/agent-26/` (round-1 files):
  `levels_content_equivalence.json`, `p87_verification.txt`,
  `p87_probes_and_fam.txt`, `p87_agent1_state_contract_after.json`,
  `doc_rows_verification.txt`, `parity_trace_verification.txt`,
  `par03_independent_exe_audit.json`, `par03_independent_exe_audit_stdout.txt`,
  `p20_agent47_scoring_flow_audit.json`.

No original game files, raw media, or secrets were added. No iOS-port
material was read or referenced. No other agent's report or evidence
directory was modified.

## Verification

### Round 3 (fixed tree = `af2ddd78` + `203567ce` + local test/tool edits)

Environment / toolchain:
- Original cache fetched with `python bin\ps4-fetch.py ensure` (CORE READY).
  Original exe:
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  ImageBase `0x140000000`.
- Python 3.12.10 with capstone 5.0.7, pefile 2024.8.26 installed for exe
  disassembly.
- Configure/build:
  `cmake -S repo -B work\build-a26-r3 -G Ninja -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON`
  -> rc=0; `cmake --build work\build-a26-r3 --parallel` -> 673/673 targets,
  rc=0 (`configure.log`, `build.log`). After a comment-only accuracy edit to
  the new test, incremental rebuild (3 steps) rc=0 (`build_inc.log`) and
  `ctest` 205/205 was re-run on the exact committed source.

Baseline reproductions on clean detached worktree `af2ddd78`
(`work\a26-r3\baseline`):
- `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --repo
  .\work\a26-r3\baseline --exe <original> --json` rc=1:
  `passed=26 checks=40 failed=14`.
- `python .\work\a26-r3\baseline\tools\gameplay\fix12a_agent28_abort_callback_audit.py
  --json` rc=1: `passed=44 total=45` (only
  `gameover_callbacks_shared_completion`).
- Extracted duplicate-DG guard on baseline: `files_scanned=143
  total_tests=459 distinct_names=459 duplicates=0 RESULT PASS`.

Fixed-tree gates (all run in `C:\dgps4-a26\repo` against
`work\build-a26-r3`):
- `ctest --test-dir work\build-a26-r3 --output-on-failure -j 6`:
  **100% tests passed, 0 tests failed out of 205** (29.44 s).
- `dg_gameplay_session_tests.exe`: **71/71 tests passed, 0 failed**,
  includes `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`
  and `fix12_agent26_bust_both_overkill_gate_drink40_and_draw_coin` (both
  `[ OK ]`); rc=0.
- `dg_scoring_tests.exe`: **19/19 tests passed**, includes
  `fix12a_agent16_is_fam_overkill_excludes_busted_player`; rc=0.
- `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --repo .
  --exe <original> --json`: **40/40 passed, 0 failed**, rc=0.
- `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json
  ..\work\a26-r3\a28_abort.json`: **45/45**, rc=0; GameOverState
  `line 3103 script="CS_Battle_GameOver" args=6 complete=on_done
  aborted=on_done failed=on_done`, shared completion `@508`.
- `python ..\work\a26-r3\a26_exe_overkill_probe.py --json-out ...`:
  **5/5 anchors PASS, OVERALL PASS** (exe sha256 match; anchors listed in
  Finding 1).
- `python tools\parity\fix12_pin_consistency_audit.py --repo-root .
  --build-dir ..\work\build-a26-r3 --json-out ..\work\a26-r3\pin_audit.json`:
  rc=0, `verdict=PASS`, `pins: 40 checked, 0 stale/missing`; r15
  `entries=598 ticks=153 hash=84d8b725fc947348 sha256=4417b1ab...`;
  seed12345 `598/153/e8295db5d337a882`; p20 `records=770
  body_records=768 bytes=106429 final_tick=2795
  sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
  advisory reference-flow pins all verified, `stale: []`; 10 legacy pin
  literals outside refreshed files (advisory).
- `dg_playthrough.exe --repo-root . --trace ..\work\a26-r3\p20_fresh.trace.jsonl
  --summary ..\work\a26-r3\p20_fresh.summary.json --seed 20261229
  --save-dir ..\work\a26-r3\playthrough_save`: rc=0, `ok=1 records=770
  body_records=768 final_tick=2795 final_screen=load
  sha256=a079ce1b...`, 106,429 B; byte-identical to committed
  `analysis/parity/p20_full_playthrough.trace.jsonl`.
- `python tools\parity\p20_trace_tool.py validate --trace ... --expect-sha256
  a079ce1b... --expect-bytes 106429`: **PASS**; `check-golden` against
  `analysis\parity\p20_trace_golden.json`: **PASS**.
- `python tools\parity\p20_agent47_scoring_flow_audit.py --trace
  ..\work\a26-r3\p20_fresh.trace.jsonl --json-out ...`: rc=0,
  **checks passed: 79/79, RESULT: PASS**.
- `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py
  --repo-root . --build-dir ..\work\build-a26-r3 --output ...
  --evidence ... --runs 2 --work-dir ...`: rc=0, `records=818 bytes=146463
  sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219
  runs=2 deterministic=true checks=63 passed`.
- `python tools\parity\par03_boundary_audit.py --harness
  ..\work\build-a26-r3\bin\dg_p16_agent5_scoring_conformance.exe`: rc=0,
  `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`.
- `python tools\parity\par03_independent_exe_audit.py --exe <original>
  --candidate-root . --data-dir analysis\gameplay\extracted\data`: rc=0,
  `checks=216 passed=216 failed=0 verdict=PASS`; groups
  fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31,
  source_of_truth 10/10 (data dir was the committed extracted data, not a
  fresh extraction this round).
- `python tools\gameplay\p07_validate.py --exe <original>`: rc=0,
  **OVERALL PASS** (`dossier items 30/30 resolved=18 partial=12 blocked=0
  referenced_vectors=476`, constants 111/111, exe 88/88 + data_checks
  14/14, sha256 `9c657b78...`, size 151393064, image_base `0x140000000`).
- `python -m unittest discover -s tests\parity -p "test_*.py"`: rc=0,
  **Ran 407 tests, OK (skipped=4)** in 142.819 s.
- Duplicate-DG guard (extracted `tools/gameplay/check_duplicate_dg_tests.py`
  from `origin/agent-13/fix12b`, run with `--repo-root . --json`): rc=0,
  `files_scanned=143 total_tests=462 distinct_names=462 duplicates=0
  RESULT PASS`.

### Round 1 verification (historical, on `a44c4bd2`-based branch; merged as `40da1a69`)

Environment / originals:
- Original cache: `python bin\ps4-fetch.py ensure` READY (108 files,
  1,195,382,739 B). Original exe sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Build: `cmake -S repo -B work\build-a26-fix12 -G Ninja
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DCMAKE_C_COMPILER=gcc
  -DDG_BUILD_TESTS=ON`; `ninja -C work\build-a26-fix12 -j 8` built 667 targets
  rc=0. Incremental rebuild after the test edit rc=0.
  Toolchain: g++ 14.2.0, cmake 3.31.6, ninja 1.13.2, Python 3.12.10,
  dotnet SDK 11.0.101.

Post-fix p87 / Fam / level-data gates (round-1 logs under
`reports/evidence/fix12/agent-26/`):
- `python tools\gameplay\p87_fam_level_conformance.py` rc=0:
  `levels=5 rounds=111 override_rows=89 round_vectors=111 reroll_vectors=132
  change_vectors=84 sha256=9107e40a... bytes=121741`.
- `python tools\gameplay\p87_agent43_level_state_vectors.py` rc=0: JSON up to
  date, 261,672 B sha256 `543df830...`, 720 vector entries, groups
  `default_round=1 difficulty_selection=15 level_data=32 round_selection=54
  single_lookup=147 combo_lookup=99 alcohol_max=123 table_level=194
  reroll_sequences=22 rule_change_sequences=27 hud_snapshots=6`.
- `python tools\rev\p87_agent57_level_cost_native.py --check` rc=0:
  `OK ... byte-identical size=2641758 sha256=287511b7...`,
  cooked_levels=5, cooked_rounds=111, total_top_level_vectors=1208,
  reroll_sequences=4/18 steps, total_checks=1226.
- `python tools\gameplay\p87_agent41_verify.py --repo . --build-dir
  ..\work\build-a26-fix12 --gxx g++` rc=0:
  `check_calls=9 equal_assertions=140 failed_checks=0 vectors=11744 failed_vectors=0`.
- `dg_p87_agent43_level_state_tests.exe` rc=0: `checks=4075 failures=0`,
  PASSED (reroll sequences 22/55 calls, rule_change 27/46 steps, 6 HUD
  snapshots).
- `python tools\rev\p87_agent39_level_cost_native.py` rc=0:
  `levels=5 rounds=111 vectors=875 mismatches=0`, JSON 258,555 B sha256
  `8a362f74...`.
- `python tools\rev\p87_agent11_level_cost_probe.py --check` rc=0: 13
  functions, 553 instructions, 16 checks, sha256 `f3ef6b23...`, CHECK OK.
- `python tools\gameplay\p87_agent1_state_contract_verify.py
  --allow-source-drift --json` rc=1 for the 5 documented wiring-pin drifts
  only: state_rows 5192/0 mismatches, catalog 998/0, dossier 837/0,
  invariants 3800/0, model parity 4948/0, wiring_checks 14/0 failed,
  source/raw pins OK, negative controls 17/17 true (see Finding R1-4).
- `dg_p16_agent59_fam_conformance.exe analysis\gameplay\p16_agent59_fam_edge_vectors.json
  --negative-controls` rc=0: `__summary__ vector_count=275 pass_native=275
  known_open_divergence=0 unexpected=0 negative_controls rejected=275/275`.
- `python tools\gameplay\p16_agent59_fam_data_audit.py` rc=0: 22 checks,
  0 failures. `p16_agent59_fam_edge_vectors.py --check` rc=0: total=275
  known_open=29 hand_literals=264 oracle_self_checks=14/14
  generator_negative_controls=7/7, byte-identical fresh output.
  `p16_agent15_fam_parity.py` rc=0: 136/136 vectors, 14 groups, 0 failed.
- Binaries rc=0: `dg_p16_agent37_fam_session_test` 9/9,
  `dg_bar_rules_tests` 19/19, `dg_gameplay_session_tests` 51/51,
  `dg_p16_agent12_fam_session_test` 12/12,
  `dg_p16_agent32_fam_conformance` 867/867,
  `dg_p16_agent39_level_data_tests` 8/8.
- `python tools\assets\compile_gameplay_data.py --check` rc=0: 25 datasets,
  index `ce1c8587cbdf`, fragment `75ca8457adcf` match expected bytes.

Original-exe / parity audits (round 1):
- Fresh extraction from the original game via
  `pwsh tools\gameplay\run_extract.ps1 -OutDir work\a26_ge_out` rc=0:
  dotnet build OK, 59 data files + index.json (`inScope=1294`; summary
  `textTables=17 tables=3 scripts=127 soundWaves=890 soundCues=5 system=11
  refs=717 unresolved=3`), validation `11778 checks OK`; fresh
  `data/game_levels.json` sha256 `d832d43a...` matches committed extracted.
- `python tools\parity\par03_independent_exe_audit.py --exe <original exe>
  --candidate-root . --data-dir ..\work\a26_ge_out\data --out
  reports\evidence\fix12\agent-26\par03_independent_exe_audit.json` rc=0:
  `checks=216 passed=216 failed=0 verdict=PASS`; groups exe_identity 5/5,
  rodata 31/31, fresh_data_hash 24/24, source_of_truth 10/10, cooked_data
  93/93, candidate_metadata 17/17, instruction_anchor 32/32, defect_anchor 4/4.
- `python tools\parity\par03_boundary_audit.py --harness
  ..\work\build-a26-fix12\bin\dg_p16_agent5_scoring_conformance.exe` rc=0:
  `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS` (M1 1/1, M2 1/1,
  M3 1/1, M5 3/3, M6 1/1).
- `python tools\gameplay\p07_validate.py --exe` rc=0: data 5/5, vectors
  476/476 units=30, dossier 30/30 (resolved=18 partial=12 blocked=0),
  constants 111/111, exe 88/88 + data_checks 14/14, OVERALL PASS.
- `dg_gameplay_session_trace.exe full_round`: ticks=153,
  hash=`d4693f732f73531a`, output 37,533 B sha256
  `162868c6aa179974...`, byte-identical to committed
  `analysis/gameplay/r15_full_round_trace.txt`.
- `dg_playthrough.exe --repo-root . --out ..\work\a26_play_out`: ok=1
  records=769 body_records=767 final_tick=2795 final_screen=load,
  trace.jsonl 106,311 B sha256 `a419bbc5c4e0046e...`, byte-identical to
  committed `analysis/parity/p20_full_playthrough.trace.jsonl`.
- `python tools\parity\p20_agent47_scoring_flow_audit.py --trace
  ..\work\a26_play_out\trace.jsonl` rc=0: checks passed 79/79, RESULT PASS.
- `ctest --test-dir work\build-a26-fix12 -j 8 --output-on-failure`: baseline
  201/201 pass; after changes 201/201 pass (17.64 s), 0 failures.
- `python -m unittest discover -s tests\parity`: baseline 343 tests OK
  (skipped=4) in 134.158 s; after changes 343 tests OK (skipped=4) in
  138.498 s.
- `python tests\ps4\test_bundle_reference.py`: 15 tests OK.

Limitations / not claimed: no PS4 hardware, no live original-game runtime
capture, and no console execution in this environment. Console and
live-capture rows remain BLOCKED rather than passed.

## Handoff / Next steps

1. **fix12 owner (agent-20) / integrators — must-do before `done fix12`:**
   - Integrate the IsFamOverkill player-busted `+0x120` fix. Our helper
     branch top contains agent-16's reviewed fix cherry-picked cleanly onto
     `af2ddd78` as `203567ce` (or use agent-21's equivalent `9480e9de` —
     merge one copy only), plus the independent regression test in this
     branch's next commit. Without it `BustBoth` over-pays `+5*excess` coins
     vs original and agent-16's audit stays 26/40.
   - Take the `fix12a_agent28_abort_callback_audit.py` 6-arg acceptance fix
     from this branch (45/45; matches original Kismet shared `@508`) and
     regenerate/refresh stale a28 evidence under
     `reports/evidence/fix12a/agent-25/`.
   - Merge or explicitly disposition the other peer-verified fixes not yet
     in `af2ddd78`: agent-14 `5c0b84ec`, fix12b tail `2d999c83`
     (`check_duplicate_dg_tests.py` + corrected `reports/tasks/fix12b.md`),
     agent-49 `33532a05` (retry reset gating), agent-2 `f512a599` (per-launch
     endings counter), agent-1 `95606468` (T27 restart resets alcohol/bust
     flags), and fix stale docs rows flagged by peers
     (`docs/parity_playthrough.md` 770/768, `fix12.md` wording).
2. **agent-46 (level-advance wiring):** wire `ctx.game_level_index` updates
   (and round/level progression) into `main_game_session` using recovered
   `check_level_advance`/`advance_level` semantics and add tests proving
   levels 2-5 and `DA_GameLevel_05` HardModifiers become reachable. On the
   current tree the 5-level/111-round data is verified at module/data level
   but unreachable in session traces.
3. **Final fix12 tree pins:** after the remaining slices are merged, re-run
   the pin audit, refresh the 5 `wiring_pin` source hashes in
   `p87_agent1_state_contract_verify.py` once the touched session files are
   final, and consider registering the a9 bridge pin literals in the pin
   audit (currently unregistered but matching).
4. **Optional low-priority cleanups:** update p20 audit help text to
   `d4693f732f73531a`; refresh stale `tips.json` hashes in
   `analysis/ui/*.json`; decide explicitly whether frozen bundle manifests
   are rebuilt after `393df311` or documented as pre-refresh snapshots.
5. **Console/live capture:** PS4 hardware run and live original-game
   runtime capture remain BLOCKED (0/12 console rows); do not mark them PASS
   without actual console evidence.
