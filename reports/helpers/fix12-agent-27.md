# fix12 — independent helper verification (agent-27)

## Summary

Independent verification of owner agent-20 final tree
`origin/agent-20/fix12 @ af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` on a fresh
Release build (`work\build-a27-final`, MinGW g++ 14.2.0, CMake 3.31.6, Ninja
1.13.2, Python 3.12.10). Original game exe:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

**Helper verdict: host gates are green after the fixes on helper branch
`agent-27/help-fix12` (base `af2ddd78` + fixes `e38a2aaf`, `160d9d32`,
`24645d0a`, `af241ae8`), but the unmodified owner head `af2ddd78` is not
merge-ready as-is.** Four concrete defects were reproduced on `af2ddd78`:
a lifetime-vs-per-launch F7 endings counter, the original-exe
`IsFamOverkill` player-busted (`byte_0x120`) parity gap, a stale a28 abort
audit (44/45 on final source, stale 5-arg evidence), and a missing fix12b
final-head deliverable (`2d999c83` duplicate-test guard). Helper also corrected
stale p20 trace counts in `docs/parity_playthrough.md`. The owner should merge
`agent-27/help-fix12` (or equivalent fixes) and rerun the pin audit before
`done/fix12`; no pin refresh was performed by the helper and pins remained
unchanged (`verdict=PASS`, 40 pins checked, 0 stale/missing).

The documented residual blockers are unchanged and were not rubber-stamped:
`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, PS4 hardware
0/12. No console/live-runtime pass is claimed.

## Findings

1. **F7 `RuntimeEngineStatus.gameplay_endings_recorded` was a lifetime counter
   on `af2ddd78` (confirmed defect, fixed `e38a2aaf`).**
   `src/ps4_app/runtime_engine.cpp` read
   `event_router->runtime_save()->new_endings_recorded()` from the shared
   `EventRouter` save service (created once per engine, reset only at
   `resetGameplay`), so repeated `launchGameplay()` calls re-reported the
   cumulative lifetime count. Original `AchieveEnding` (`0x144e051a0`)
   deduplicates ending ids already in the profile. Reproducer added to
   `tests/ps4_app/test_runtime_engine.cpp`: launch 2 must be in `[0, 1]`,
   launch 3 (immediately after launch 2, no reload) must be `0`.
   - Before fix (`reports/evidence/fix12/agent-27/f7_before_fix.txt`):
     `second launch gameplay_endings_recorded=1`,
     `third launch gameplay_endings_recorded=1`,
     `FAIL ... third_launch_endings == 0`, exit 1.
   - After fix (`reports/evidence/fix12/agent-27/f7_after_fix.txt` and
     `f7_combined.txt`): `second launch ...=0`, `third launch ...=0`,
     `dg_ps4_runtime_engine_tests: PASS`, exit 0.
   The helper fix snapshots `new_endings_recorded()` before routing each
   launch's script events and reports the per-launch delta (equivalent in
   effect to a2's `f512a599`, which was not in `af2ddd78`).

2. **`IsFamOverkill` player-busted (`player_status.byte_0x120`) mismatch on
   `af2ddd78` (confirmed defect, fixed via cherry-pick of a21 `9480e9de` as
   `160d9d32`).**
   Original exe `IsFamOverkill` `0x144df26b0`:
   `0x144df273c cmp byte ptr [rdx+0x120], 0` / `0x144df2743 je` /
   `0x144df2745 mov dl, 1` / `0x144df2749 xor dl, dl`; a busted player returns
   false. Verified independently with
   `tools/parity/fix12_agent57_overkill_exe_audit.py --exe <original exe>`
   (`8/8 PASS`, including
   `is_fam_overkill_player_status_byte_0x120_must_be_zero`). On `af2ddd78`,
   `src/gameplay/scoring.cpp` hardcoded `status_obj["byte_0x120"] = 0` in
   `evaluate_overkill` and `evaluate_victory_coin_reward`, and
   `main_game_session.cpp` `CheerState` evaluated overkill before computing
   `player_busted`; a21's witness shows `BustBoth` awarding 123 coins instead
   of the original 68. The a21 fix plumbs `player_busted` through
   `VictoryCoinInput`, `evaluate_overkill`, `CheerState`, session victory
   coin, event-router/condition-provider bridges, runtime engine and
   `scoring_ui` bindings, with regression tests and evidence under
   `reports/evidence/fix12/agent-21/` and `reports/helpers/fix12-agent-21.md`.
   On the combined tree `dg_scoring_tests` is 18/18, session tests 70/70, and
   the a57 branch/exe and a53 polarity-exe audits pass.

3. **a28 abort audit tool was stale on the final 6-arg `GameOver` contract
   (confirmed defect, fixed via cherry-pick of a33 `433895ca` as `24645d0a`).**
   On `af2ddd78`, `tools/gameplay/fix12a_agent28_abort_callback_audit.py`
   returned `44/45` because `gameover_callbacks_shared_completion` expected
   `len(args) == 5` while final `main_game_session.cpp` calls
   `CS_Battle_GameOver` with 6 args. The committed evidence
   `reports/evidence/fix12a/agent-25/a28_abort_audit.{json,txt}` (and the
   agent-47 copy) still records the old slice line `[2825]` / `args=5`.
   After the fix, the combined tree passes `45/45` and reports
   `line 3108 GameOverState: script="CS_Battle_GameOver" args=6
   complete=on_done aborted=on_done failed=on_done`. Fresh evidence is saved at
   `reports/evidence/fix12/agent-27/a28_abort_audit_combined.{json,txt}`; the
   owner/agent-25 and agent-47 historical copies were not overwritten and
   should be regenerated from the fixed tool.

4. **Missing fix12b final head `2d999c83` on `af2ddd78` (integration gap,
   duplicate-test guard restored as `af241ae8`).**
   `git merge-base --is-ancestor 2d999c83 af2ddd78` is false;
   `origin/agent-13/fix12b` is `2d999c83975e515d1347e8ab9c3c07e83e239575`.
   `tools/gameplay/check_duplicate_dg_tests.py` and the updated
   `reports/tasks/fix12b.md` from `2d999c83` are absent from `af2ddd78`.
   Helper restored only the standalone guard
   (`tools/gameplay/check_duplicate_dg_tests.py` from `2d999c83`) and ran it
   on the combined tree: `files_scanned=143 total_tests=460 distinct_names=460
   duplicates=0`, `RESULT PASS`. The fix12b report delta remains an owner
   integration decision.

5. **Stale p20 trace counts in `docs/parity_playthrough.md` (confirmed doc
   drift, fixed `af241ae8`).**
   The doc said (`769` records = header + `767` body + summary) and
   `event 595`. The combined-tree trace is 770 records = header 1 + body 768 +
   summary 1, with body type counts `state 74, event 596, input 39, ui 32,
   audio 13, save 8, score 4, video 2`. Helper corrected the doc to
   `770`/`768` and `event 596`. The historical narrative token
   `571eb369dfbe3c52` at `docs/parity_playthrough.md` remains in the pin
   audit's advisory legacy list (10 advisory literals, 0 stale/missing pins).

6. **Pins/policy:** No pin artifact was modified by helper; single refresh was
   not repeated. `tools/parity/fix12_pin_consistency_audit.py` on the combined
   tree (after all helper commits): `verdict=PASS`, 40 pins checked, 0
   stale/missing, 3 artifacts OK, r15 seed 20261229 = 598 entries / 153 ticks /
   `84d8b725fc947348`, seed 12345 = 598 / 153 / `e8295db5d337a882`, p20 =
   770 records (768 body) / 106,429 B / sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`,
   final_tick 2795.

## Changes

All work is on `agent-27/help-fix12` on top of owner head `af2ddd78`:

- `e38a2aaf` — `src/ps4_app/runtime_engine.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`: per-launch delta for
  `gameplay_endings_recorded` + launch2/launch3 regression test.
- `160d9d32` — cherry-pick of a21 `9480e9de`: `IsFamOverkill`
  player-busted (`byte_0x120`) parity fix across gameplay, event runtime,
  runtime engine, scoring UI, tests, and a21 evidence/report.
- `24645d0a` — cherry-pick of a33 `433895ca`: accept final 6-arg
  `CS_Battle_GameOver` callback routing in the a28 abort audit.
- `af241ae8` — correct p20 trace record counts in
  `docs/parity_playthrough.md`; add missing
  `tools/gameplay/check_duplicate_dg_tests.py` from fix12b `2d999c83`.
- Final evidence/report commit — `reports/helpers/fix12-agent-27.md` and
  `reports/evidence/fix12/agent-27/` (fresh ctest/session/scoring outputs,
  F7 before/after, F6 witness ledger, a28 audit, par03/p07/p20/acceptance
  outputs, reference-flow evidence, pin audit).

No changes were made to `main`, `analysis/` pins/goldens, or another agent's
report/evidence files. `reports/evidence/fix12/agent6/retry_save_state_probe.json`
was restored after an audit run rewrote its embedded absolute path.

## Verification

All commands run from `C:\dgps4-a27\repo` unless noted; outputs referenced under
`reports/evidence/fix12/agent-27/` unless noted. Build dir
`C:\dgps4-a27\work\build-a27-final`.

- Fresh Release build on owner tree then incremental combined build after
  helper commits: `cmake --build ... -j 4` exit 0 (76 incremental targets on
  combined tree); `ctest --test-dir ... --output-on-failure -j 4`:
  **205/205 passed** (`ctest_combined.txt`), 25.02 s.
- `dg_gameplay_session_tests.exe`: **70/70 tests, 0 failed checks** (a21 adds
  one test; session_tests_combined.txt). `dg_scoring_tests.exe`: **18/18**.
  `dg_ps4_runtime_engine_tests.exe`: **PASS** with launch2=0, launch3=0.
- Pin consistency: **PASS**, 40 pins, 0 stale/missing, 3 artifacts OK
  (`pin_audit_final.txt`; `pin_audit_combined.txt` identical before docs
  edit).
- Fresh `dg_playthrough.exe` twice after combined build
  (`work\a27_c1.trace.jsonl`, `a27_c2.trace.jsonl`): both `ok=1 records=770
  body_records=768 final_tick=2795 final_screen=load`, identical sha256
  `a079ce1b...`, 106,429 B; `p20_trace_tool.py validate` PASS and
  `check-golden` PASS (`p20_fresh_validate.txt`, `p20_fresh_golden.txt`).
- `p20_agent31_acceptance.py run --runner-cmd '[...dg_playthrough.exe...]'
  --runs 2`: **PASS** (`runs_completed`, `determinism`,
  `acceptance_all_runs`; identical trace hashes `a079ce1b...`).
- `p20_agent9_host_integration_check.py --repo ... --playthrough-exe ...
  --boot-harness-exe ... --build-dir ...`: **PASS checks=10 failed=[] skipped=[]
  gaps=[]**, trace sha256 `a079ce1b...`, records 770.
- `p20_agent35_acceptance_audit.py --trace <fresh combined trace>`:
  **verdict PASS** (18 hard checks, 8 documented gaps; gaps are limitation
  notes, not failures; `p20_a35_acceptance_combined.txt`).
- `p20_agent21_reference_flow/run_reference_flow.py --build-dir ... --runs 1`:
  **oracle_all_passed=true, 63/63 checks**, 818 records, 146,463 B, sha256
  `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`
  (`reference_flow_evidence.json`), matching owner pin.
- `p20_agent47_scoring_flow_audit.py`: **79/79 PASS** (run on owner-tree
  trace; post-combined trace is byte-identical); `p20_build_av_cue_table.py
  --check`: **OK** sha256 `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`,
  25,213 B.
- `tools/parity/par03_boundary_audit.py --harness ...dg_p16_agent5_scoring_conformance.exe`:
  **171/171 boundary, 7/7 defect probes fixed, open=0, BOUNDARY_PASS**;
  `tools/parity/par03_independent_exe_audit.py --exe <original> --candidate-root .
  --data-dir analysis\gameplay\extracted\data`: **216/216 PASS**.
- `tools/gameplay/p07_validate.py --exe <original>`: **OVERALL PASS**
  (476/476 vectors, 30/30 dossier items, 111/111 constants, 88/88 exe
  fingerprints + 14/14 data checks).
- `tools/gameplay/fix12a_agent28_abort_callback_audit.py`: **45/45 PASS**
  after fix (line 3108, args=6).
- Original-exe / parity audits rerun on combined tree:
  `fix12_agent57_overkill_exe_audit.py --exe <original>` **8/8 PASS**;
  `fix12_agent53_f2_markfamwon_polarity_audit.py --exe <original>`
  **36/36 PASS**; `fix12_agent57_overkill_branch_audit.py` all PASS;
  `fix12_agent57_event_id_audit.py` **7/7 PASS**;
  `fix12_condition_default_probe.py` **11/11 offline + 7/7 exe PASS**;
  `fix12_script_command_spec.py` **81 script + 7 exe checks PASS**;
  `fix12_agent36_p16_corpus_anchors.py` status pass;
  `fix12_agent6_coin_flow_order_audit.py`
  **93/93 PASS**; `fix12_agent6_retry_state_probe.py` **VERDICT PASS**;
  a49 ending/fade **22/22 PASS**; a56 restart **26/26 PASS**; a9 save/load
  f2/f7 **26/26 PASS**; a52 polarity bridge **42/42 PASS**;
  a54 BustPlayer CFG **27 witnesses + 20 invariants, digest
  `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`**,
  identical to committed `fix12_agent54_bust_player_cfg.json` (sha256
  `13541e091ff4e42e1f68ca0094dcfa889d954a5476984890ada04b52e8e723fb`);
  a22 retry options + a40 retry writers earlier reproduced with all checks
  passing on owner tree.
- `tools/parity/fix12_f5_evidence_audit.py`: **154/154 PASS**;
  F6 witness ledger (`fix12_agent22c_retry_witness_ledger.py
  --ctest-output reports/evidence/fix12/agent-27/ctest_session_combined.txt`):
  **PASS**, base rows 64 counts `new=49 continue=4 empty=11`, a22 probe 32+13,
  a40 outcome rows 16, C++ witness observed.
- `python -m unittest discover -s tests\parity -p "test_*.py"`: **Ran 407
  tests in 180.075 s, OK (skipped=4)** (matches owner's 407-test claim;
  no pytest used).
- `python tools\gameplay\check_duplicate_dg_tests.py --repo-root . --tests-dir
  tests`: **143 files / 460 tests / 460 distinct / 0 duplicates, PASS**.
- Helper-side `git status` clean after evidence/report commit; helper diff
  vs `af2ddd78` is 31+ files (mostly a21 evidence/tests) with no pin changes.

## Handoff / Next steps

- **Owner agent-20 / integrator:** merge
  `agent-27/help-fix12` (or cherry-pick `e38a2aaf` + a21 `9480e9de` +
  a33 `433895ca` + `af241ae8`) before requesting `done/fix12`; rerun
  `fix12_pin_consistency_audit.py` and the build/ctest/session/p20 gates on the
  merged owner head. No `--refresh` is needed for these fixes: pins stayed
  byte-identical and verified PASS.
- **Evidence refresh:** regenerate
  `reports/evidence/fix12a/agent-25/a28_abort_audit.{json,txt}` and the
  agent-47 copy from the patched audit tool so committed evidence reflects the
  final 6-arg `GameOver` call at line 3108; fresh combined output already
  exists at `reports/evidence/fix12/agent-27/`.
- **Fix12b integration:** decide whether to merge the remaining `2d999c83`
  report delta (`reports/tasks/fix12b.md`); the duplicate-test guard tool from
  it is included and passes on the combined tree.
- **Residual blockers (not helper failures):** `B_RUNTIME_CAPTURE`,
  `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, PS4 hardware 0/12 remain blocked
  and are truthfully recorded in `reports/tasks/fix12.md`; this helper
  verification is host/static only.
