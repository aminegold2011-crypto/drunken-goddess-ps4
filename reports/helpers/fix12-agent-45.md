# fix12 — agent-45 helper: independent cross-review of agent-13 r2 BustPlayer OnFailed + event-id fix

## Summary

Independent verification and cross-review of `origin/agent-13/help-fix12` @
`7931638136b2a78ff3e2d57497e641703511739b` (r2; parent `68e0ff0e6a9e91cc1364ef2a25fc9513e390cc41`)
for the BustPlayer F3/F4 slice of `fix12` (par03 session/result/script
mismatches), performed on helper branch `agent-45/help-fix12` based on owner WIP
`e2019bb368bbc7bafa36161aa157658d698625ba`.

Conclusion: **r2 passes independent reproduction** of every claim it makes —
build, 41/41 session tests, 201/201 ctest, unchanged r15 (576 rows / 153 ticks
/ `59cf0e5d7ee1cf6e`) and p20 goldens (`2e91704b…`, 749 records, final_tick
2795), unchanged a54 original-exe probe/CFG evidence, 16/16 reference-flow
tests, 150 p20 parity tests with the build dir, 216/216 par03 independent-exe
audit on a fresh cooked-data extraction, and 171/171 par03 boundary vectors.
Both defects I had independently flagged against r1 (OnFailed routing aliasing
OnAborted/OnCompleted, and `kCoinFlipPressed` id 1022 colliding with a18's
`kGameOverSkipGrowth`) are fixed in r2 and covered by new/expanded tests. My
delivery is additive evidence/report only on `agent-45/help-fix12`; no source or
test files are modified and no peer commits are duplicated.

## Findings

Confirmed by independent commands on this RDP (Windows, mingw g++ 14.2.0, Ninja,
CMake, dotnet 11.0.101, Python 3.12.10):

1. **OnFailed routing fix is real and correctly scoped (CONFIRMED).**
   - `ScriptRunner::run_script(request, done, on_aborted, on_failed)` adds a
     distinct fourth callback; `MemoryScriptRunner`, `StoryScriptRunner` and
     `SessionContext::run_script` propagate it.
   - In r1 I reproduced empirically (temporary probe in
     `tests/gameplay/test_story_script_runner.cpp`, reverted before delivery)
     that an LP0 `CS_EVENT_020_00` missing/faulted run reached T23 GameOver via
     OnAborted and an LP!=0 `CS_Battle_Lose` fault reached `coin_flip_start`
     without `K2_EndAbility@368`. In r2, LP==0 passes a no-op `OnFailed` while
     LP!=0 routes `OnFailed` to `on_lose_end` (`K2_EndAbility@368`), matching
     the a54 bytecode witnesses `callback_8de_onfailed_noop` (@41) and
     `callback_6f6c_onfailed_endability` (@349 -> @368). Existing F8 test
     `fix12_story_runner_unfinished_script_aborts_t23` (non-faulted unfinished
     script -> OnAborted) still passes.
   - 41/41 session tests pass; r2 adds exactly one test relative to r1:
     `fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed`.
2. **Event-id collision fix `kCoinFlipPressed` 1022 -> 1023 (CONFIRMED).**
   - `reports/evidence/fix12/agent-45/a45_eventid_audit.py` scanned
     `src/gameplay/main_game_session.h` on 63 fetched branches matching
     `fix12|fix03|par03|par12|par04` (including `help-` variants): 63/63 headers
     read, zero within-branch duplicate ids, `kGameOverSkipGrowth=1022` only on
     `origin/agent-18/help-fix12`, `kCoinFlipPressed=1023` only on
     `origin/agent-13/help-fix12`. 1023 is collision-free across the reviewed
     branches; the expanded uniqueness-guard test in
     `tests/gameplay/test_main_game_session_evidence.cpp` also checks the id is
     not reused inside the session event list.
3. **a54 original-exe probe + CFG evidence independently regenerated
   (CONFIRMED, byte-identical).**
   - `StateProbe` rebuilt from `work/a13_src` rc=0 (`dotnet 11.0.101`,
     `tools/gameplay/state_probe/StateProbe.csproj -c Release`); running it
     against the original shipping exe (`sha256
     9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
     151,393,064 B) on `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.uasset`
     wrote 122,642 B, sha256
     `efcee2833f12791831f58aa9ca63f28e9424f1fc1a195bdaf2373db67bdb34f7` —
     identical to the committed a54 fixture.
   - `fix12_agent54_bust_player_cfg.py` on my regenerated probe printed
     `ALL PASS witnesses=27 invariants=20 digest=791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`
     and produced files byte-identical to a54's committed
     `fix12_agent54_bust_player_cfg.json` (`13541e09…`) and `.md` (`f30b4f19…`).
   - `tests/parity/test_fix12_agent54_bust_player_cfg.py`: Ran 9 tests OK.
4. **par03 boundary audit — note on a13 evidence provenance (CONFIRMED, minor
   documentation defect, not a result defect).**
   - a13's `reports/evidence/fix12/agent-13/par03_boundary_audit_a13.json`
     records `vectors_file: work\a13_par03\par03_boundary_vectors.json`
     (sha256 `cd6d2366…`), an uncommitted work file not present in the branch.
   - I re-ran `tools/parity/par03_boundary_audit.py` (from
     `origin/agent-15/help-fix12`) with the committed canonical
     `analysis/parity/par03_boundary_vectors.json` (identical on a60/a43/a15,
     sha256 `c960b677c6358d666e32e2ea9999e8d999313c67b7762f3b2965c5dee790de14`;
     171 vectors) and the fresh r2 build of
     `dg_p16_agent5_scoring_conformance.exe`. Result: boundary 171/171 pass,
     0 fail, 7/7 known fix03 defect probes open, verdict
     `BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`, and the harness stdout sha256
     `8cf2019aa32c540588f6c5a419486a2ad2a31e0e43d2fcfae84a1b39130ae106` matches
     a13's recorded stdout hash exactly. Summary saved in
     `reports/evidence/fix12/agent-45/par03_boundary_summary_a45.json`.
   - Recommendation: cite the committed vectors path/hash in evidence rather
     than an uncommitted work path.
5. **Fresh cooked-data extraction + par03 independent-exe audit (CONFIRMED
   PASS).** Built `tools/gameplay/GameplayExtractor` (dotnet, rc=0) and
   extracted 3,651 packages (`loadFailures=0 rootUnavailable=0`, 59 data files,
   23 JSON data files) from the original game into `work/a45_ge_out/data`.
   `par03_independent_exe_audit.py` against the original exe and the reviewed
   tree returned `checks=216 passed=216 failed=0 verdict=PASS` across
   candidate_metadata 17/17, cooked_data 93/93, defect_anchor 4/4,
   exe_identity 5/5, fresh_data_hash 24/24, instruction_anchor 32/32, rodata
   31/31, source_of_truth 10/10; evidence saved at
   `reports/evidence/fix12/agent-45/par03_independent_exe_audit_a45.json`
   (61,551 B, sha256 `06ec50c0…`). Scope note: this validates original-exe
   scoring constants/anchors/cooked-data hashes; it does not exercise BustPlayer
   runtime.
6. **Residual limitation in the true branch (CONFIRMED limitation, low severity
   in observed scenario; general case UNPROVEN).** In r2 the `IsFront=true`
   path records `shuffle` (`Shuffle(false)@3965`), `restart_glasses`
   (`RestartGlassLoop@2504`) and per-glass `restart_glass` rows but does not
   mutate `ctx.board_glasses` or model `BP_Glass.Restart` / invalid or
   cast-fail glass actor witnesses (`onfinish_true_win_glass_invalid_skips_restart`,
   `onfinish_true_win_glass_cast_fail_skips_restart`) or the WaitDelay
   invalid-return witness. In the full-round trace these rows occur at tick 147
   (trace lines 466–470), and the next `ShuffleDrinksOnBoard` T03 at tick 149
   (lines 492–499) re-deals the deck (`setup_drink_deck ok=true pattern=0
   glasses=3`) after `PlayDrinkToBoard` at tick 148, so no later gameplay
   divergence appears in this scenario. Keep as documented host-model
   limitation until a runtime capture or a scenario that reads glasses between
   the true branch and the next T03 exists.
7. **Still blocked (BLOCKER).** Live original runtime capture and PS4 hardware
   are unavailable on this RDP: `RandomBool` bit-equivalence, the external
   `Start CoinFlip` caller/timing, F1/F2 double-award, and the ordering of
   `WB_CoinFlip`/`coin_flip_start` versus a pending `CS_Battle_Lose` under
   `defer_async_callbacks=true` remain `B_RUNTIME_CAPTURE` and must not be
   claimed as PASS. fix03's 7 defect probes remain open on this pre-fix03 base
   by design.

## Changes

Additive helper evidence/report only on `agent-45/help-fix12` (reset to owner
base `e2019bb3`, no peer commits carried, no source/test edits):

- `reports/helpers/fix12-agent-45.md` — this report.
- `reports/evidence/fix12/agent-45/a45_verification_summary.json` — machine-readable
  record of commits, commands, outputs, hashes and residuals.
- `reports/evidence/fix12/agent-45/a45_eventid_audit.py` and
  `a45_eventid_audit.txt` — cross-branch event-id uniqueness audit tool and output.
- `reports/evidence/fix12/agent-45/par03_boundary_summary_a45.json` — committed-vectors
  boundary audit result (171/171).
- `reports/evidence/fix12/agent-45/par03_independent_exe_audit_a45.json` — fresh
  extraction + original-exe audit (216/216 PASS).

## Verification

All commands run on this RDP against `work/a13_src` @ `79316381` and build
`work/a45_build_a13` (CMake/Ninja/mingw g++ 14.2.0, Release, `DG_BUILD_TESTS=ON`):

| Check | Command | Result |
| --- | --- | --- |
| r2 build | `cmake --build work\a45_build_a13 -j 8` | rc=0 (log `work/a13_build_r2.log`; re-run: `ninja: no work to do`) |
| session unit tests | `work\a45_build_a13\bin\dg_gameplay_session_tests.exe` | `Summary: 41/41 tests passed, 0 failed checks`; r2 adds `fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed` |
| full ctest | `ctest --test-dir work\a45_build_a13 --output-on-failure -j 8` | `100% tests passed, 0 tests failed out of 201` (26.30 s) |
| r15 full round | `dg_gameplay_session_trace.exe full_round` | 576 rows, 153 ticks, hash `59cf0e5d7ee1cf6e`; LF-normalized sha256 `1f2b3307a4179c2cec49e376b359db9def8ac7ce7ddd3200a46d98aa49fd69fd`, byte-equal to committed trace (35,377 B), 0 diff lines vs r1 |
| r15 seed 12345 | `dg_gameplay_session_trace.exe full_round --seed 12345` | 576 rows, 153 ticks, hash `703b4651f574a8a0` |
| p20 playthrough ×2 | `dg_playthrough.exe --repo-root work\a13_src --out … --trace … --summary …` | `ok=1 records=749 body_records=747 final_tick=2795 final_screen=load sha256=2e91704b8769901881209d1d5d93afbce672459f138f0b37a4b955f6a903ca3a`; 102,188 B; run1/run2 byte-identical; summary sha256 `efcbbb78…` |
| p20 trace tool | `p20_trace_tool.py validate/check-golden`, `run_parity.py validate` | all PASS/VALID (749 records, 102,188 B, sha `2e91704b…`) |
| p20 scoring-flow audit | `p20_agent47_scoring_flow_audit.py --trace … --session-trace-hash 59cf0e5d7ee1cf6e` | `checks passed: 79/79`, `RESULT: PASS` |
| reference flow | `DG_P20_21_BUILD_DIR=… python -m unittest tests.parity.test_p20_agent21_reference_flow -v` | Ran 16 tests OK; evidence sha256 `3e6bf8764b8c68ff73701069f29df670d65fce37c70a1cc5914452c743aa8b20` equals a13's |
| p20 parity suite | with `DG_P20_21_BUILD_DIR` / without | `Ran 150 tests OK (skipped=1)` / `Ran 134 tests OK (skipped=2)` (without env the 16 integration tests skip by design) |
| a54 CFG unittests | `python -m unittest discover -s tests/parity -p test_fix12_agent54_bust_player_cfg.py` | `Ran 9 tests OK` |
| StateProbe regen | `dotnet run --project tools/gameplay/state_probe/StateProbe.csproj -c Release --no-build -- --out … --assets Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.uasset` | `loaded=1 failed=0`, 122,642 B, sha256 `efcee283…` (byte-identical to a54) |
| CFG regen | `fix12_agent54_bust_player_cfg.py --probe …` | `ALL PASS witnesses=27 invariants=20 digest=791a876c…`; outputs byte-identical to committed a54 fixtures |
| par03 boundary audit | `par03_boundary_audit.py --vectors analysis/parity/par03_boundary_vectors.json --harness work\a45_build_a13\bin\dg_p16_agent5_scoring_conformance.exe --out …` | 171/171 boundary pass, 0 fail, 7/7 defect probes open, stdout sha256 `8cf2019a…` = a13 recorded |
| fresh extraction | `GameplayExtractor --original …\PUKEY_GODDESS_SHOT_TRICK --out work\a45_ge_out\data --clean` | rc=0, packages=3651, loadFailures=0, rootUnavailable=0, 59 data files (23 JSON) |
| par03 exe audit | `par03_independent_exe_audit.py --exe <original exe> --candidate-root work\a13_src --data-dir work\a45_ge_out\data\data --out …` | `checks=216 passed=216 failed=0 verdict=PASS` (evidence 61,551 B, sha256 `06ec50c0…`) |
| event-id audit | `python -X utf8 reports\evidence\fix12\agent-45\a45_eventid_audit.py` | 63/63 headers, no within-branch dups, 1022 only a18 `kGameOverSkipGrowth`, 1023 only a13 `kCoinFlipPressed` |

## Handoff / Next steps

- Owner `agent-31`: a13 r2 (`79316381`) is independently verified on the points
  above and is safe to integrate for the BustPlayer F3/F4 slice and the
  `kCoinFlipPressed=1023` id; note a13's branch is based on the a57 combined
  tree `7602f502`, not on `e2019bb3`, so integration should cherry-pick or merge
  the r1+r2 slice rather than fast-forward the owner branch.
- a13 documentation nit: point the par03 boundary evidence at the committed
  `analysis/parity/par03_boundary_vectors.json` (`c960b677…`) instead of the
  uncommitted `work/a13_par03/par03_boundary_vectors.json` (`cd6d2366…`); result
  is unchanged.
- Residuals for the next runtime-capture round: `RandomBool` bit equivalence,
  external `Start CoinFlip` caller/timing, F1/F2 double-award, deferred
  `CS_Battle_Lose` vs `coin_flip_start` ordering, and normal un-faulted
  `OnFailed` reachability (a13's new test covers faulted/missing scripts; the
  runtime criterion that fires UMG `OnFailed` in the original is still
  unobserved).
- True-branch `Shuffle(false)@3965` / `BP_Glass.Restart@2504` remain
  trace-only in the host model; model the board mutation and invalid/cast-fail
  glass witnesses when a scenario needs glasses immediately after the true
  branch (full round currently re-deals at T03 tick 149, masking any difference).
- No changes were made to `src/`, `tests/`, `tools/` or `analysis/`; if the
  owner wants the residuals fixed in code, that belongs on a follow-up branch
  off a13 r2.
