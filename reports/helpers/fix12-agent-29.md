# fix12 — helper agent-29: independent verification of owner final `af2ddd78` + fixes on `agent-29/help-fix12`

## Summary

Helper work on board task `fix12` (final integration of fix12a–fix12e) for owner
agent-20. Round 3 independently re-built and re-verified owner final
`origin/agent-20/fix12` @ `af2ddd78` (Release MinGW/Ninja build, 673 targets,
fresh `work\a29_final_build`) and then carried concrete, independently tested
fixes on branch `agent-29/help-fix12` so the owner can merge/cherry-pick them
into the final tree.

What I found on `af2ddd78` (all reproduced with real commands, evidence under
`reports/evidence/fix12/agent-29/round3/`):

1. **a28 abort-callback audit was stale on the final tree** — the tool still
   expected the pre-a21-F5 5-arg `CS_Battle_GameOver` `run_script` call; final
   `main_game_session.cpp:3095` passes the 6-arg contract
   `(plan, true, on_done, ScriptRunArgs{}, on_done, on_done)`, so the tool
   scored 44/45. Fixed the check and re-verified **45/45 PASS**.
2. **a16 `IsFamOverkill` player-busted gating was missing from the final tree**
   — original `IsFamOverkill 0x144df26b0` checks Player status byte
   `+0x120 == 0` (`0x144df273c cmp byte ptr [rdx+0x120], 0`), so a busted player
   must not receive overkill coin. Cherry-picked agent-16's fix (`1a51af47`)
   and resolved the `test_scoring.cpp` merge conflict keeping both owner and
   a16 tests. a16 audit now **40/40 PASS** against the original exe.
3. **F7 per-launch endings counter was missing** — `RuntimeEngineStatus.
   gameplay_endings_recorded` was cumulative across launches (second/third
   `launchGameplay` reported 1/2). Cherry-picked agent-2's fix (`f512a599`):
   snapshot `new_endings_recorded` before each launch. Regression output on
   final head: second launch `0`, third launch `0`; ctest 205/205.
4. **Pin audit ref-flow check was stale after merging owner final** — my
   round-1 audit tool checked ref-flow `stages.save_tick_delta` /
   `stages.load_tick_delta` (627/629) but owner-final
   `run_reference_flow.py` never published those two integers. Added them to
   the tool's `metrics`/`stages` output and regenerated
   `analysis/parity/p20_agent21_reference_flow_evidence.json`. The regenerated
   evidence is identical to owner final except for the two added ints
   (`equal_after_ignoring_new_keys True`) and still reproduces 818 records /
   146463 bytes / sha256 `e11f4bbe...` / 63 checks.
5. **a9 saved-progress bridge/audit pins were unregistered** — added 10
   registry patterns for `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`
   and `tools/parity/fix12_agent9_save_load_f2_f7_audit.py` (r15 598 entries /
   `84d8b725fc947348`, seeded `e8295db5d337a882`, script executions 56 /
   commands 974, p20 sha256 / records 770 / body 768). Pin audit now checks
   **57 static pins + 10 ref-flow pins, 0 stale**, verdict PASS.
6. **fix12b's duplicate-test guard was absent from the final tree** (final head
   `2d999c83` was not merged) — took only
   `tools/gameplay/check_duplicate_dg_tests.py` from `2d999c83`; on final head
   it scans 143 files / 461 tests / **0 duplicates**.
7. **Lifecycle probe had API drift and pre-a34 ordering expectations** —
   applied a53's API patch (`pop_coin_ui` sink, `max_lp`, etc.) and updated the
   result ordering checks to the final a34 body-before-`script_completed`
   contract. Probe now **61/61 PASS** across all 5 scenarios.
8. **Stale comment hash** in `tests/ps4_app/test_runtime_real_flow.cpp:377`
   (`c187ff5fc44a2794` → `84d8b725fc947348`).

On the final branch head `bceb698d` (build rebuilt, ctest **205/205 passed**):
pin audit PASS (`57 checked, 0 stale`, ref pins 10/0, evidence OK), session
tests **70/70**, a9 bridge test PASS, a16 audit **40/40**, a28 audit **45/45**,
a9 audit **26/26**, duplicate guard 461 tests / 0 dups, lifecycle probe
**61/61**, par03 boundary **171/171** (+178 checks, 7/7 defect probes),
par03 independent exe audit **216/216**.

No original game binaries/media are committed; no iOS-port artifacts used.
PS4 hardware remains **0/12 console-PENDING** (no hardware evidence was
available on this RDP; nothing below claims a console PASS).

## Findings

### Owner final `af2ddd78` baseline (round 3)

- Fresh Release MinGW build `C:\dgps4-a29\work\a29_final_build` from
  `work\a29_final` (673 targets): OK.
- `ctest`: **205/205 passed**, 0 failed (`round3/ctest_final_head.txt` is the
  final-head rerun; `work\a29_evidence\ctest_final.txt` is the af2ddd78 run with
  the same 205/205 result).
- Pin audit on af2ddd78 with the merged tool: static pins 40 checked / 0 stale,
  ref-flow pins 2 stale (`ref.save_tick_delta`, `ref.load_tick_delta`) and
  evidence errors `stages.save_tick_delta/load_tick_delta missing/not int`
  (`work\a29_evidence\pin_audit_after_fixes.txt`). Root cause was the tool
  expecting fields owner-final's ref-flow tool did not emit (see Changes).
- Actual pinned outputs on af2ddd78 were already the owner-final values:
  r15 seed 20261229 = 598 entries / 153 ticks / `84d8b725fc947348` (37580 bytes,
  sha256 `4417b1ab...`), r15 seed 12345 = 598 / 153 / `e8295db5d337a882`
  (sha256 `d59f5e2c...`), p20 playthrough = 770 records / 768 body / 106429
  bytes sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`
  final_tick 2795 deterministic True; ref flow 818 records / 146463 bytes
  sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`,
  checks 63 passed, oracle_all_passed True, trace.deterministic True.
- `fix12a_agent28_abort_callback_audit.py` on af2ddd78: 44/45 FAIL —
  `gameover_callbacks_shared_completion` expected `len(a)==5`; final call at
  `src/gameplay/main_game_session.cpp:3095` has 6 args (OnFailed also routes to
  the shared @508 completion block per a21 F5).
- `fix12a_agent16_overkill_busted_audit.py` on af2ddd78: FAIL (final tree had
  no `VictoryCoinInput.player_busted`, no `evaluate_overkill(..., player_busted)`,
  no `last_player_busted` wiring in `CheerState`/session/event runtime).
- `tools/gameplay/check_duplicate_dg_tests.py` absent on af2ddd78 (present on
  fix12b final head `2d999c83`).
- `tools/gameplay/fix12_lifecycle_probe/fix12_lifecycle_probe.cpp` did not
  compile against the final tree API (missing `pop_coin_ui` override,
  `snap.initial_lp` removed, `enter_ending(int id)` signature drift), and its
  checks expected `AddCoinBattleWin`/`RestartMainGame` trace rows **after**
  `script_completed`, whereas the final a34 contract runs the decoded script
  body **before** `script_completed`.
- Copy of fix12b report inside owner final tree is older/smaller than fix12b
  head `2d999c83`; I did not overwrite it here — owner should merge fix12b
  head or note the divergence (Handoff).
- a9 saved-progress bridge test and F2/F7 audit tool contain 10 pin literals
  derived from r15/p20 that were not in the pin registry on af2ddd78.

### Peer attribution

- a16 (`1a51af47`, branch `agent-16/...`): original-exe disassembly of
  `IsFamOverkill 0x144df26b0` and `CalcVictoryCoinReward 0x144ded2b0`,
  `player_busted` wiring across scoring/session/event runtime/tests, audit tool
  `tools/gameplay/fix12a_agent16_overkill_busted_audit.py`. I reproduced the
  original-exe checks independently (40/40) before cherry-picking.
- agent-2 (`f512a599`): F7 per-launch endings delta in `runtime_engine.cpp`
  plus regression test. I re-ran the runtime engine tests and ctest after
  cherry-pick.
- agent-53 (`reports/evidence/fix12/agent-53/round3/lifecycle_probe_final_tree_api_fix.patch`):
  final-tree API patch for the lifecycle probe; I applied it and fixed the
  remaining body-before-completed ordering expectations, then ran the probe
  end-to-end.
- a28/a25: original abort-callback audit and evidence; I updated the stale
  GameOver 5-arg check and re-ran it.

## Changes

All commits are on `agent-29/help-fix12` (fast-forward on top of prior origin
`4377fd89`, which contains the round-1 tool/test work):

| Commit | Change |
| --- | --- |
| `3f26bfe6` | Merge `origin/agent-20/fix12` (`af2ddd78`) into helper branch; kept owner final for overlapping traces/pins except `tools/parity/fix12_pin_consistency_audit.py` (union: owner final pins + a29 refresh/LF enhancements) and `tests/parity/test_fix12_pin_consistency_audit.py` (a29 enhanced). |
| `2769c08f` | `tools/gameplay/fix12a_agent28_abort_callback_audit.py`: accept the 6-arg `CS_Battle_GameOver` callback contract (`on_done` for OnCompleted/OnAborted/OnFailed); report all three. |
| `9537c426` | Cherry-pick a16 `1a51af47`: `IsFamOverkill` player-busted (+0x120) gating in `scoring.{h,cpp}`, `main_game_session.cpp`, `condition_providers`, `event_router`, `scoring_ui`, `runtime_engine`, tests, audit tool/evidence; `test_scoring.cpp` conflict resolved keeping both `growth_transition_initial_level_params_old_equals_new` and `fix12a_agent16_is_fam_overkill_excludes_player_busted`. |
| `e26846ce` | Cherry-pick agent-2 `f512a599`: `RuntimeEngineStatus.gameplay_endings_recorded` becomes per-launch delta (`endings_recorded_before` snapshot) with launch2/launch3 regression test. |
| `7e55bc69` | Pin registry: 10 new patterns for a9 saved-progress bridge test + `fix12_agent9_save_load_f2_f7_audit.py`; ref-flow tool publishes `save_tick_delta`/`load_tick_delta` (627/629) in `metrics` and `stages`; regenerated `analysis/parity/p20_agent21_reference_flow_evidence.json`; new unittest `test_registry_covers_a9_saved_progress_bridge_and_audit`. |
| `31240499` | Add fix12b's `tools/gameplay/check_duplicate_dg_tests.py` from `2d999c83`; fix stale r15 hash comment in `tests/ps4_app/test_runtime_real_flow.cpp:377` to `84d8b725fc947348`. |
| `bceb698d` | `tools/gameplay/fix12_lifecycle_probe/{fix12_lifecycle_probe.cpp,run_probe.ps1}`: apply a53 final-tree API patch + align `restart_after_script` / `draw_award_once_after_completion` / `result_award_once_after_completion` / `result_commands_after_script_completion` with a34 body-before-completed ordering (check ids unchanged for comparable evidence). |

Report + evidence: `reports/helpers/fix12-agent-29.md`,
`reports/evidence/fix12/agent-29/round3/` (145586 bytes, text/JSON only; round-1
evidence files at `reports/evidence/fix12/agent-29/` are preserved unchanged).

Not changed / deliberately left untouched:
- Other agents' reports/evidence directories (reverted a temporary overwrite of
  `reports/evidence/fix12a/agent-25/a28_abort_audit.{json,txt}`; fresh run is
  under `round3/a28_abort_audit_final_head.*`).
- Seeded (12345) trace size literal `597` in
  `test_fix12_agent9_saved_progress_bridge.cpp:435`: this is the seeded
  repeat-win row count (one `HideCoinUI` instead of two), not equal to the r15
  fresh-run 598; it is asserted alongside `seeded.trace_hash != fresh.trace_hash`
  and has no derived actual in the pin source, so it is documented here rather
  than registered as a false pin.
- Round-1 historical changes remain in branch history (pin audit `--refresh`
  for ref-flow pins/evidence on MinGW, LF-safe writes, `<missing>` handling,
  build-ready checks, parity unittest); see `4377fd89` and
  `reports/evidence/fix12/agent-29/`.

## Verification

All commands run from `C:\dgps4-a29\repo` unless noted; final source is
`work\a29_final` @ `bceb698d`, build `work\a29_final_build` (MinGW g++,
Ninja Release). Evidence files are in
`reports/evidence/fix12/agent-29/round3/`.

1. **Build + ctest on final head**
   - `cmake --build C:\dgps4-a29\work\a29_final_build -j 8` → exit 0 (rebuilt
     `dg_ps4_runtime_real_flow_tests` after comment fix), `round3/build_final_head.txt`.
   - `ctest --test-dir C:\dgps4-a29\work\a29_final_build --output-on-failure -j 8`
     → `100% tests passed, 0 tests failed out of 205` (22.71 s),
     `round3/ctest_final_head.txt`.
2. **Pin consistency audit** (merged tool, final head)
   - `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a29\work\a29_final_build --json-out ...`
     → `verdict=PASS ... pins: 57 checked, 0 stale/missing`,
     `reference-flow pins (required): 10 checked, 0 stale`,
     `reference_flow_evidence.ok=True`, `pin_mismatches=0`,
     `round3/pin_audit_r3_branch.{txt,json}`.
   - r15 seed 20261229: 598 entries / 153 ticks / `84d8b725fc947348` / 37580 B
     sha256 `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`.
   - r15 seed 12345: 598 / 153 / `e8295db5d337a882` / 37580 B sha256
     `d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`.
   - p20 playthrough: 770 records / 768 body / 106429 B sha256
     `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`,
     final_tick 2795, deterministic True; counters session_entries=598,
     session_ticks=153, session_trace_hash=`84d8b725fc947348`,
     script_executions=56.
   - `python -X utf8 -m unittest tests.parity.test_fix12_pin_consistency_audit -v`
     → `Ran 16 tests ... OK`, `round3/unittest_pin_audit_r3.txt`.
   - `py_compile` clean on the merged audit tool.
3. **Reference flow** (final head)
   - `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root C:\dgps4-a29\repo --build-dir C:\dgps4-a29\work\a29_final_build --work-dir C:\dgps4-a29\work\a29_ref_work2 --output ... --evidence ... --runs 2`
     → `records=818 bytes=146463 sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219 runs=2 deterministic=true checks=63 passed`,
     `round3/ref_flow_final.txt` + `round3/ref_flow_final_evidence.json`
     (stages save_tick_delta 627, load_tick_delta 629; equal to owner final
     evidence after ignoring the two new keys).
4. **Original-exe audits**
   - a16: `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --repo C:\dgps4-a29\work\a29_final`
     → `Summary: 40/40 checks passed, 0 failed`, `round3/a16_audit_final_head.txt`.
     Original exe sha256
     `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image
     base `0x140000000`; `IsFamOverkill` player `+0x120` byte check @
     `0x144df273c` matched.
   - a28: `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...`
     from `work\a29_final` → `fix12a agent-28 abort callback audit: 45/45
     checks passed` (now includes failed=on_done in
     `gameover_callbacks_shared_completion`), `round3/a28_abort_audit_final_head.{txt,json}`.
     (`BustBothState_call_found` reports line 2934 after a16 test insertion.)
   - a9: `python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root C:\dgps4-a29\work\a29_final --build-dir C:\dgps4-a29\work\a29_final_build --work-dir C:\dgps4-a29\work\a29_a9_work_final --out ...`
     → `pass=1 checks=26/26 skipped=0 errors=0`, `round3/a9_audit_final_head.*`.
   - par03 boundary: `python tools\parity\par03_boundary_audit.py --harness C:\dgps4-a29\work\a29_final_build\bin\dg_p16_agent5_scoring_conformance.exe`
     → `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`,
     `round3/par03_boundary_final_head.txt`.
   - par03 independent exe audit: `... --exe <original exe> --candidate-root C:\dgps4-a29\work\a29_final --data-dir C:\dgps4-a29\work\a29_final\analysis\gameplay\extracted\data`
     → `checks=216 passed=216 failed=0 verdict=PASS`,
     `round3/par03_independent_exe_final_head.txt`.
5. **Unit / host tests on final head binaries**
   - `dg_gameplay_session_tests.exe` → `Summary: 70/70 tests passed, 0 failed checks`,
     `round3/session_tests_final_head.txt`.
   - `dg_fix12_agent9_saved_progress_bridge_tests.exe` → `all passed`,
     `round3/a9_bridge_final_head.txt`.
   - `dg_ps4_runtime_engine_tests.exe` → `PASS`; `second launch
     gameplay_endings_recorded=0`, `third launch gameplay_endings_recorded=0`,
     `round3/ps4_runtime_engine_final_head.txt`.
   - Fix12b duplicate guard: `python tools\gameplay\check_duplicate_dg_tests.py --repo-root C:\dgps4-a29\work\a29_final --json`
     → `{"distinct_names": 461, "duplicates": {}, "files_scanned": 143, "ok": true, "total_tests": 461}`,
     `round3/dup_guard_final_head.txt`.
6. **Lifecycle probe**
   - `pwsh -NoProfile -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir C:\dgps4-a29\work\a29_final_build -CandidateRoot C:\dgps4-a29\repo -OutJson ...\lifecycle_probe_final.json -WorkDir ...`
     → exit 0, summary `{"checks": 61, "passed": 61, "failed": 0}`; scenarios
     f5_gameover 8, f7_ending_01 6, f1_f7_bustboth_t27 11,
     f2_bustbartender_t26 18, f2_bustbartender_t26_fam_already_won 18 — all 0
     failed, `round3/lifecycle_probe_final.{txt,json}`.
7. **Earlier in round 3 (af2ddd78 baseline, kept in `work\a29_evidence\`, not
   committed because superseded by final-head reruns)**: p20 determinism 3 runs
   identical + golden match sha `a079ce1b...`; p20 agent9 host 10/10; agent47
   audit 79/79; session 69/69; a9 audit 26/26; a9 bridge all passed; par03
   boundary 171/171; par03 independent 216/216.

## Handoff / Next steps

- **Owner agent-20**: merge/cherry-pick `agent-29/help-fix12` into
  `agent-20/fix12` (or take commits `2769c08f`, `9537c426`, `e26846ce`,
  `7e55bc69`, `31240499`, `bceb698d`, with `3f26bfe6` as the owner-final merge
  base). After merge, re-run `ctest` and the pin audit on the owner tree; the
  expected results are 205/205, pin audit PASS (57 static + 10 ref pins, 0
  stale), lifecycle probe 61/61.
- **fix12b head `2d999c83` divergence**: the final tree already has the
  duplicate guard now, but the copied fix12b report in the final tree is the
  older/shorter version. Owner should merge fix12b `2d999c83` docs/report or
  reconcile the report text; I intentionally did not overwrite fix12b's report
  or copy its stale `docs/parity_playthrough.md` row.
- **Seeded 597 literal**: kept as a non-derived seeded-run assertion in
  `test_fix12_agent9_saved_progress_bridge.cpp`; if the owner wants it pinned,
  the seeded trace hash/row count need to be published from the seeded run
  (current pinned r15 run is the fresh 598-row run).
- **Console / hardware**: still **0/12 PS4 hardware verification**; all results
  above are host Windows/MinGW tests and original-exe static/disassembly
  evidence. The reported historical residuals (`B_RUNTIME_CAPTURE`,
  `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, on-device GNM/ATC/video/audio)
  remain open and require console evidence; do not mark them PASS from this
  report.
