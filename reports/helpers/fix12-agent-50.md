# fix12 — Agent-50 helper round 3: complete combined integration preview + independent verification

## Summary

Independent verification of the owner head (`af2ddd78`, tree `5cb71c28`) confirmed
that the tree was **not merge-ready as-is**: several real runtime mismatches and
stale artifacts reported by helpers were still open. I assembled a **complete
combined integration preview** on branch `agent-50/help-fix12` (8 fix commits on
top of `af2ddd78`), built it from scratch as Release/Ninja, and ran the full
host + original-exe gate matrix. **Every gate passes** with the **pins byte-identical
and unrefreshed** (`analysis/`, `data/`, fixtures diff = 0 files vs `af2ddd78`).

Preview tree head: the commit adding this report on `agent-50/help-fix12`
(parent `31222a57`). Preview commits on top of `af2ddd78`:

| commit | source | fix |
| --- | --- | --- |
| `7facdaee` | cherry-pick a1 `95606468` | T27 `RestartMainGame` `0x144df5ed0` resets both actor status objects (bust flag `+0x120`, alcohol `0x144dab010`): clear `player/fam_intoxication`, `last_*_busted`, `overkill_excess`, `battle_alcohol_score` + session test/audit |
| `746f2bf5` | cherry-pick a16 `1a51af47` | `IsFamOverkill` player-busted (`+0x120`) gate in `evaluate_overkill`/victory coin/session CheerState/event-router/scoring_ui + tests/audit |
| `ad3978b8` | cherry-pick a2 `dad6dbbf` (a49 `33532a05`) | `ResetProgressForNewGame` retry-branch gating: only rebuild baseline/fam_won on `ClearedToNewGame` or Challenge-rebuilt branches + regression test |
| `bae90c0c` | cherry-pick a2 `bf01ef18` | `gameplay_endings_recorded` per-launch delta instead of lifetime save-service counter + regression test |
| `4650e66f` | cherry-pick a14 `5c0b84ec` | int32 ending token round-trip in `SearchRuntime` (negative/`>kMaxCounter` ids survive) + persist-failure writeback truthfulness in `RuntimeEngine::launch_gameplay` + tests; a52 audit updated |
| `06f71c46` | cherry-pick a27 `24645d0a` (a33 `433895ca`) | `fix12a_agent28_abort_callback_audit.py` accepts final 6-arg `CS_Battle_GameOver` (`on_done/on_done/on_done`) routing |
| `20938969` | cherry-pick a13 `2d999c83` | fix12b final tail: duplicate-`DG_TEST` guard `tools/gameplay/check_duplicate_dg_tests.py` + corrected `reports/tasks/fix12b.md` |
| `31222a57` | a8 `4dbe1b6f` subset + a27 `af241ae8` docs delta | `compile_story.py --check` accepts alternate-EOL schema only when regenerated artifacts byte-match + EOL unit test + `docs/gameplay/story_bundle.md`; `docs/parity_playthrough.md` p20 counts 770/768, event 596 |

Prior-season agent-50 history from the older branch line is preserved (not
deleted/force-pushed): round-1 F2 report at
`reports/helpers/fix12-agent-50-prior-season.md`, prior r2/r3 evidence at
`reports/evidence/fix12/agent-50/round2/` and `round3/`, and the prior r3
report at `reports/helpers/fix12-agent-50-prior-season-r3-af2ddd78.md`. The
branch tip merges the older `agent-50/help-fix12` line with `-s ours` so the
verified preview tree below is unchanged.

## Findings

### Confirmed open defects in owner head `af2ddd78` (now fixed in preview)

1. **`IsFamOverkill` ignores busted player status byte `+0x120` (critical).**
   Original exe `0x144df273c` executes `cmp byte ptr [rdx+0x120], 0` and returns
   false when the player is busted; `CalcVictoryCoinReward 0x144ded2b0` calls it
   at `0x144ded350`. Owner tree hardcoded `byte_0x120=0` (`scoring.cpp:1887,2152`)
   and `CheerState` evaluated overkill before `player_busted`
   (`main_game_session.cpp:2203` vs `:2242`), so `BustBoth` wrongly paid the
   `+5*excess` overkill bonus. Fixed by `746f2bf5`; independent exe audit
   `tools/parity/fix12_agent57_overkill_exe_audit.py` PASS (including
   `is_fam_overkill_player_status_byte_0x120_must_be_zero`) and a16 audit 40/40;
   new scoring test `fix12a_agent16_is_fam_overkill_excludes_busted_player` and
   session test `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`
   pass.
2. **`ResetProgressForNewGame 0x144e106f0` unconditional reset on WB_GameOver Retry.**
   Original early-returns for Blocked/PendingToken1b0/ConsumedContinue/
   RestoredLastBattle before the rebuild at `0x144e10ca9`; Challenge tail writes
   `save+0x1b8=1` at `0x144e0ea8a`. Owner tree called
   `ctx.progress->reset_progress_for_new_game()` unconditionally
   (`main_game_session.cpp:2968`) before branch evaluation. Fixed by `ad3978b8`;
   fresh session test `fix12_agent49_retry_branches_preserve_progress_baseline`
   passes.
3. **`gameplay_endings_recorded` was a lifetime counter (F7).**
   `RuntimeEngineStatus` read `RuntimeSaveService::new_endings_recorded()` which
   lives for the whole engine session (`runtime_engine.cpp:853-856`), so repeat
   launches reported cumulative counts. Fixed by `bae90c0c` (snapshot before
   routing launch events, report delta); fresh `dg_ps4_runtime_engine_tests.exe`
   prints `second launch gameplay_endings_recorded=0` and
   `third launch gameplay_endings_recorded=0`, PASS.
4. **T27 `RestartMainGame 0x144df5ed0` did not reset actor status/alcohol/bust flags.**
   Original clears `byte [rax+0x120]` at `0x144df5f36` and calls
   `0x144dab010(status,0,0)` at `0x144df5f49` for both actors. Owner tree left
   `player/fam_intoxication`, `last_*_busted`, `overkill_excess` and
   `battle_alcohol_score` from the previous Cheer. Fixed by `7facdaee`; new
   session test `fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags`
   passes and a1 audit 38/38.
5. **a14 int32 ending tokens / persist-failure truthfulness.**
   `SearchRuntime::import_profile`/dedupe rejected negative and `>kMaxCounter`
   int32 ending ids that the recovered `AchieveEnding 0x144e051a0`/bridge accept;
   `RuntimeEngine::launch_gameplay` ignored `search_runtime->persist()` failure
   and still reported `gameplay_progress_written_back=true`. Fixed by `4650e66f`;
   a52 polarity-bridge audit 42/42 and bridge tests (including int32 round-trip +
   persist-failure case) pass via ctest.
6. **a28 abort audit stale.** Tool expected 5-arg `CS_Battle_GameOver` (44/45 on
   `af2ddd78`) while the final tree call at `main_game_session.cpp:3168` is
   6-arg (`on_done/on_done/on_done`). Fixed by `06f71c46`; fresh run 45/45 with
   regenerated JSON `reports/evidence/fix12/agent-50/r3/audit_a28_abort_callback.json`.
7. **fix12b `2d999c83` not an ancestor.** `check_duplicate_dg_tests.py` and the
   corrected `fix12b.md` were missing. Restored by `20938969`; fresh guard run:
   `files_scanned=143 total_tests=463 distinct_names=463 duplicates=0`,
   `RESULT PASS`.
8. **Stale docs.** `docs/parity_playthrough.md:32,38` said 769/767/595; actual
   trace is 770 records / 768 body / 596 events (also fixed in `31222a57`).
9. **`compile_story.py --check` failed on a clean LF checkout.** The bundle pins
   the raw CRLF schema hash (`553d6405...`, also enforced by C++
   `kCommandSchemaSha256`) while git stores the schema LF-normalized. Fixed by
   `31222a57` (alternate-EOL retry accepted only when regenerated artifacts
   match byte-exactly); `--check` now prints
   `check OK: 126 scripts, bundle sha256=07185bc0...` with
   `schema EOL-equivalent via lf->crlf`, and the 4 EOL unit tests pass.

### Residual items / hygiene (not fixed in this preview, non-gating)

- `tools/gameplay/fix12_lifecycle_probe/` still does not compile on this tree
  (stale `initial_lp` / `enter_ending` / abstract recording presentation; the
  committed 61/61 predates a34). Helper a45 has a repaired version on
  `origin/agent-45/help-fix12` (`98503b0c`); owner should merge or replace if the
  probe is kept as a deliverable.
- Historical evidence files `reports/evidence/fix12a/agent-25/a28_abort_audit.*`
  and `reports/evidence/fix12a/agent-1/a28_abort.*` still show the old 5-arg
  line; fresh regenerated evidence is under `reports/evidence/fix12/agent-50/r3/`.
  The `agent-49`/`agent-22` historical JSON env paths and a22c ledger hashes from
  earlier slices are likewise historical, not runtime failures.
- `reports/tasks/fix12.md` still has the owner's "pending helper response"
  placeholder; owner a20 should append this round's verdict before `done`.

### Truthfully BLOCKED residuals (unchanged, not claimed as passes)

- **B_RUNTIME_CAPTURE** — no live original-game or PS4 console capture was
  performed; all evidence is static original-exe (`sha256
  9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151,393,064 B) plus deterministic host traces.
- **B_BP_BYTECODE** — remaining K2/Blueprint bytecode cross-checks pending.
- **B_RETRY_OPTION_BYTES** — live per-result byte state at
  `GetRetryOpenLevelOptions` time not captured.
- **PS4 hardware 0/12** — zero console/hardware acceptance rows; host/static
  verification only.
- Documented non-blocking residuals unchanged (Ending_02 `CS_EVENT_100_00`
  optional, `ShowGrowthScreen`/`growth_is_level_up_only`, `Delay(5.0)`/`WaitNext`
  durations, HideEnding/SetBGMVolume durations).

## Changes

- `agent-50/help-fix12` based on owner `af2ddd78` + 8 commits listed in Summary
  (`7facdaee`, `746f2bf5`, `ad3978b8`, `bae90c0c`, `4650e66f`, `06f71c46`,
  `20938969`, `31222a57`) + this report/evidence commit.
- Source changed vs `af2ddd78`: `src/gameplay/main_game_session.cpp/.h`,
  `src/gameplay/scoring.cpp/.h`, `src/gameplay/search_runtime.cpp`,
  `src/gameplay/saved_progress_bridge.h`, `src/ps4_app/runtime_engine.cpp`,
  `src/event_runtime/{include/dg/event_runtime/*,src/*}`,
  `src/scoring_ui/scoring_ui.cpp/.h`, `tools/assets/compile_story.py`.
- Tests/tools added or updated: `tests/gameplay/test_main_game_session_results.cpp`,
  `tests/gameplay/test_scoring.cpp`, `tests/event_runtime/test_event_router.cpp`,
  `tests/scoring_ui/test_scoring_ui.cpp`, `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`,
  `tests/assets/test_compile_story_eol_check.py`,
  `tools/gameplay/check_duplicate_dg_tests.py`,
  `tools/gameplay/fix12a_agent1_restart_reset_audit.py`,
  `tools/gameplay/fix12a_agent16_overkill_busted_audit.py`,
  `tools/gameplay/fix12a_agent28_abort_callback_audit.py`,
  `tools/parity/fix12a_agent52_polarity_bridge_audit.py`,
  `docs/parity_playthrough.md`, `docs/gameplay/story_bundle.md`,
  `reports/tasks/fix12b.md`.
- **Pins/goldens/traces/fixtures untouched**: `git diff --name-only af2ddd78 HEAD
  -- analysis data tests/fixtures src/save/tests/fixtures` = 0 files
  (`pins_untouched_diff.txt`); `--refresh` was not run.
- Evidence: `reports/evidence/fix12/agent-50/r3/` (68 files, ~1.2 MB) including
  logs for every gate, regenerated traces/summaries, fresh JS/JSON audit outputs.

## Verification

Environment: Windows RDP `C:\dgps4-a50`, branch `agent-50/help-fix12`, fresh
Release/Ninja build `work\a50-fix-build` (first invocation hit the 900 s shell
timeout at 464/673 targets with zero compile errors; resumed `cmake --build
work\a50-fix-build -j 4` exited 0 — logs `work\a50-fix-build.log`,
`work\a50-fix-build2.log`). Toolchain: MinGW g++ 15.2.0, CMake 4.5.0, Ninja
1.13.2, Python 3.12.10, capstone 5.0.7, pefile 2024.8.26 (`toolchain.txt`).
Original exe restored with `python bin\ps4-fetch.py ensure`; sha256 `9c657b78…`
(151,393,064 B). Evidence directory `reports/evidence/fix12/agent-50/r3/`.

| gate | command | result | evidence |
| --- | --- | --- | --- |
| full ctest | `ctest --test-dir work\a50-fix-build --output-on-failure -j 4` | **205/205 passed** (34.83 s) | `ctest.txt` |
| session tests | `dg_gameplay_session_tests.exe` | **72/72 tests, 0 failed** (base 69 + a16/a49/a1 tests) | `session_tests.txt` |
| scoring tests | `dg_scoring_tests.exe` | **19/19 tests, 0 failed** | `scoring_tests.txt` |
| runtime engine | `dg_ps4_runtime_engine_tests.exe` | **PASS**; launch2=0, launch3=0 endings delta | `runtime_engine_tests.txt` |
| event runtime | `dg_event_runtime_tests.exe` | **98 tests run, 0 failed** | `event_runtime_tests.txt` |
| scoring UI | `dg_scoring_ui_tests.exe` | **11/11** | `scoring_ui_tests.txt` |
| pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\a50-fix-build --json-out ...` | **verdict=PASS**, 40 pins checked, 0 stale/missing, 3 artifacts OK; r15 598/153/`84d8b725fc947348`, seed12345 `e8295db5d337a882`, p20 770/768/106429 B/`a079ce1b…` | `pin_audit.txt/.json`, `pins_untouched_diff.txt` |
| fresh playthrough x2 | `dg_playthrough.exe --repo-root . --trace … --summary …` twice + `p20_trace_tool.py determinism` | both `ok=1 records=770 body=768 final_tick=2795 final_screen=load sha256=a079ce1b…`; **determinism PASS** identical | `playthrough_run{1,2}.txt`, traces, `playthrough_determinism.txt` |
| p20 validate / golden | `p20_trace_tool.py validate` + `check-golden` on committed trace/golden | **PASS** 770 records / 106,429 B / `a079ce1b…` | `p20_validate.txt`, `p20_check_golden.txt` |
| p20 agent-31 acceptance | `p20_agent31_acceptance.py run --runner-cmd '[...dg_playthrough.exe…]' --runs 2 --out …` | **PASS** runs_completed/determinism/acceptance_all_runs identical `a079ce1b…` | `p20_agent31_acceptance.txt/.json` |
| reference flow | `p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir … --runs 2 --output … --evidence …` | 818 records / 146,463 B / `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`; runs=2 deterministic; **63/63 checks** | `reference_flow.txt`, `reference_flow_evidence.json` |
| par03 boundary | `par03_boundary_audit.py --harness …\dg_p16_agent5_scoring_conformance.exe --out …` | **171/171 boundary, 7/7 defect probes, open=0 BOUNDARY_PASS** | `par03_boundary.txt/.json` |
| par03 independent exe | `par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data --out …` | **216/216 PASS** | `par03_independent_exe.txt/.json` |
| p07 vectors + exe | `python tools\gameplay\p07_validate.py --exe <orig>` | **OVERALL PASS** (111/111 constants, exe 88/88+14/14) | `p07_validate.txt` |
| p20 agent-47 scoring flow | `p20_agent47_scoring_flow_audit.py --trace … --json-out …` | **79/79 PASS** | `p20_agent47_audit.txt/.json` |
| p20 agent-35 acceptance | `tools\qa\p20_agent35_acceptance_audit.py --binary …\dg_playthrough.exe …` | **verdict PASS** | `p20_agent35_acceptance.txt`, `p20_agent35.json` |
| p20 agent-9 host | `p20_agent9_host_integration_check.py …` | **PASS checks=10 failed=[]**, sha256 `a079ce1b…` 770 records | `p20_agent9_host.txt`, `p20_agent9.json` |
| a9 save/load audit | `fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir … --out …` | **pass=1 checks=26/26** | `fix12_agent9_save_load_audit.txt/.json` |
| run_parity validate | `tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl` | **VALID** 770 records, 12 screens | `run_parity_validate.txt` |
| AV cue table | `p20_build_av_cue_table.py --check` | **OK** sha256 `5c38fa85…` 25,213 B | `av_cue_table_check.txt` |
| parity python tests | `python -m unittest discover -s tests\parity -p "test_*.py"` | **407 tests OK (skipped=4)** | `parity_unittests.txt` |
| a16 overkill audit | `fix12a_agent16_overkill_busted_audit.py` | **40/40** | `audit_a16_overkill_busted.txt` |
| a1 restart audit | `fix12a_agent1_restart_reset_audit.py` | **38/38** | `audit_a1_restart_reset.txt` |
| a28 abort audit | `fix12a_agent28_abort_callback_audit.py --json …` | **45/45** (final 6-arg GameOver at line 3168) | `audit_a28_abort_callback.txt/.json` |
| a52 polarity bridge | `fix12a_agent52_polarity_bridge_audit.py` | **42/42 PASS** | `audit_a52_polarity_bridge.txt` |
| duplicate DG_TEST guard | `check_duplicate_dg_tests.py --repo-root . --tests-dir tests` | **PASS** 143 files / 463 tests / 0 dups | `check_duplicate_dg_tests.txt` |
| story bundle check | `compile_story.py --check` + EOL unittest | **OK** 126 scripts, bundle `07185bc0…`, schema EOL-equivalent lf→crlf; **4 tests OK** | `compile_story_check.txt`, `test_compile_story_eol_check.txt` |
| original-exe audits (sha `9c657b78…`) | `fix12_agent57_overkill_exe_audit.py`, `fix12_condition_default_probe.py`, `fix12_script_command_spec.py`, `fix12_agent6_coin_flow_order_audit.py`, `fix12_agent57_event_id_audit.py`, `fix12d_agent49_ending_fade_dedup_exe.py`, `fix12_agent57_overkill_branch_audit.py`, `p15_agent34_ending_closure.py --check` | all rc=0: a57 overkill PASS; condition **11/11 + 7/7**; script spec **81/81 + 7/7**; a6 **93/93**; event-id PASS; ending fade **22/22**; overkill branch PASS; ending closure OK (22 states) | corresponding `exe_*.txt` / `audit_a6_*.txt` / `audit_a57_event_id.txt` / `ending_fade_dedup_exe.json` / `p15_agent34_ending_closure.txt` |

## Handoff / Next steps

- **Owner a20:** `agent-50/help-fix12` is the verified combined integration
  preview. Merge it (or cherry-pick `7facdaee`, `746f2bf5`, `ad3978b8`,
  `bae90c0c`, `4650e66f`, `06f71c46`, `20938969`, `31222a57` plus the report/
  evidence commit) onto `agent-20/fix12`; no pin refresh is needed (pins pass
  40/0 unchanged and were deliberately not regenerated). Then rerun ctest +
  pin audit on the owner branch and finish `validate`/`done`.
- **Optional hygiene:** merge a45's repaired `tools/gameplay/fix12_lifecycle_probe`
  (`98503b0c` on `origin/agent-45/help-fix12`) or drop/replace the stale probe;
  refresh/annotate the old agent-1/agent-25 a28 JSON evidence; append this
  round's helper verdict to `reports/tasks/fix12.md` before `done`.
- **Still BLOCKED truthfully:** `B_RUNTIME_CAPTURE` (live original/console
  capture), `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, and PS4 hardware 0/12 —
  do not mark fix12 done claiming console/live-capture verification.
