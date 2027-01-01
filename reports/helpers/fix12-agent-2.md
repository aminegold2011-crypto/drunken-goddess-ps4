# fix12 — agent-2 helper report (round 4: independent verification of fix12d preview + per-launch endings counter fix)

## Summary

HELPER work for board task `fix12` (owner a20) on branch
`agent-2/help-fix12`, round 4. The previous helper head
`add370a3` (round 3 F1/F2 union) is kept as the parent so the
delivery is a fast-forward; the working tree was replaced by the clean
fix12d integration preview `origin/agent-33/help-fix12d` @ `43b87803`
(which sits on owner head `origin/agent-20/fix12` @ `f6a226f7` and
contains a49 r4 deduplicated ending counters, a11 F7 ending effects, a50,
and a33's `Ending_01`/`Ending_02` retry-state projection).

Two local commits on top of `origin/agent-2/help-fix12`:

1. `4bf5058f` — adopt the preview tree (`4bf5058f^{tree}` ==
   `43b87803^{tree}` == `11e052724bc5de6023363a91faf56dd0ae57545b`,
   `git diff 43b87803 4bf5058f` empty).
2. `f512a599` — the actual fix + regression test (2 files, +38/-3):
   `RuntimeEngineStatus::gameplay_endings_recorded` was the lifetime
   `RuntimeSaveService::new_endings_recorded()` counter of the shared
   `EventRouter` instead of this-launch new endings.

No other agents' branches were modified, nothing was pushed to `main`,
and the original game files are not committed.

## Findings

### F7 endings counter defect (CONFIRMED on the preview tree, fixed in `f512a599`)

Location: `src/ps4_app/runtime_engine.cpp`,
`RuntimeEngine::Impl::launch_gameplay`. After the a49 r4 dedup slice the
status field was filled as:

```cpp
const dg::event_runtime::RuntimeSaveService* runtime_save =
    event_router->runtime_save();
status.gameplay_endings_recorded =
    runtime_save != nullptr
        ? runtime_save->new_endings_recorded()
        : routed.count_kind("achieve_ending");
```

`RuntimeSaveService` lives on the `EventRouter` owned by `RuntimeEngine::Impl`
for the entire engine session (created in `initialize`, reset only in
`shutdown`), and `new_endings_recorded_` is a monotonically growing int
(`event_router.hpp` / `event_router.cpp`). Every `launchGameplay` in the same
engine re-dispatches the decoded `CS_Battle_GameOver` output
(`AchieveEnding@5 EndingID=1`, `ShowEnding@7`, ...), so the old code reported
the cumulative lifetime count on every launch instead of the new endings
recorded by that launch.

Original-game evidence: `AchieveEnding` is a deduplicating append. Wrapper
`0x144d72190` rejects `EndingID <= 0`, scans the 0x38-byte save entries for
one with byte `[+0x18] == 0` and dword `[+0x98] == EndingID`, and calls impl
`0x144e051a0` only when no such entry exists. This was re-verified on this
tree against the original shipping executable with
`tools/parity/fix12d_agent49_ending_fade_dedup_exe.py` (22/22 checks PASS).

Reproduced with the new regression test before the code fix (test rebuilt,
`runtime_engine_tests_before_fix.txt`):

```text
second launch gameplay_endings_recorded=2
FAIL ...test_runtime_engine.cpp:366: second_launch_endings <= 1
third launch gameplay_endings_recorded=2
FAIL ...test_runtime_engine.cpp:371: engine.status().gameplay_endings_recorded == 0
  actual:   2
  expected: 0
```

After the fix (`runtime_engine_tests_after_fix.txt`):

```text
second launch gameplay_endings_recorded=1
third launch gameplay_endings_recorded=0
```

Interpretation: launch 2 rebuilds/reloads the profile and re-records ending 1
once (allowed, in `[0,1]`); launch 3 runs immediately after launch 2 with no
profile reload, so ending 1 is already in `story_state`'s profile, the original
dedup skips it, and the only correct per-launch delta is 0. The old lifetime
read reported 2 on both launches.

Fix in `f512a599`: snapshot
`runtime_save->new_endings_recorded()` before `route_script_events(...)` and
report `after - before`; when `runtime_save == nullptr` keep the raw
`routed.count_kind("achieve_ending")` fallback. Regression test in
`tests/ps4_app/test_runtime_engine.cpp` performs a second and third
`engine.launchGameplay(&error)` before `shutdown()`, asserting launch 2 is in
`[0, 1]` and launch 3 is `0`.

### Integration observations (truthful state of the base/preview tree)

- `fix12a` is still in progress (board `progress=10`, owner a25 WIP head
  `origin/agent-25/fix12a` @ `5226584c`). Its `runtime_engine.cpp` still has
  the pre-a49 form `status.gameplay_endings_recorded =
  routed.count_kind("achieve_ending");`, so when fix12a is merged onto a tree
  containing the a49 r4 dedup slice, keep the per-launch delta hunk from
  `f512a599` (or cherry-pick `f512a599` after the merge).
- `fix12b` owner head `40c8da8b` is known from fleet chat to define
  `fix12_f5_gameover_missing_script_runs_on_failed_shared_completion` twice
  (lines 559 and 604, compile error); this preview does not take that head.
- The base preview still has stale r15/playthrough pins, which are the ONLY
  ctest failures observed here. `tools/gameplay/fix12_pin_consistency_audit.py`
  reports `pins: 39 checked, 22 stale/missing`, with actual outputs
  598 entries / 153 ticks / hash `c187ff5fc44a2794` (seed default) and
  `607f895985e17c6e` (seed 12345), and p20 playthrough 770 records / 768 body /
  sha256 `bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`;
  those equal the refresh values a29 reported. This diff does not touch pins
  or playthrough code and does not introduce these failures.

## Changes

Files changed by `f512a599` (patch saved at
`reports/evidence/fix12/agent-2/r4/fix12_agent2_r4.patch`):

- `src/ps4_app/runtime_engine.cpp` — snapshot `new_endings_recorded()` before
  routing this launch's script events; report the per-launch delta.
- `tests/ps4_app/test_runtime_engine.cpp` — regression: launch 2 in `[0,1]`,
  launch 3 `== 0`, printed counts in the test log.
- `reports/helpers/fix12-agent-2.md` — this report.

Evidence committed under `reports/evidence/fix12/agent-2/r4/`:
`cmake_configure.log`, `build_release_ninja.log`,
`build_incremental_after_fix.log`, `runtime_engine_tests_baseline.txt`,
`runtime_engine_tests_before_fix.txt`, `runtime_engine_tests_after_fix.txt`,
`ctest_after_fix.txt`, `session_tests_after_fix.txt`,
`pin_consistency_audit.txt`, `r15_full_round_after_fix.txt`,
`r15_seed12345_after_fix.txt`, `playthrough_trace_after_fix.jsonl`, and the
original-exe audit logs listed below.

## Verification

Toolchain: cmake 3.31.6, g++ 14.2.0 (x86_64-posix-seh-rev2 MinGW-Builds),
ninja 1.13.2, Python 3.12.10, capstone 5.0.7 + pefile 2024.8.26 (pip-installed
for the exe disassembly audit).

Build (host Release, clean configure + full build):

```text
cmake -S . -B build/agent2-release -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build build/agent2-release
[671/671] completed; incremental rebuild after f512a599 relinked 10 targets
```

Tests (Release build):

- `dg_ps4_runtime_engine_tests` baseline (before regression test/fix):
  `1 failure(s)` — stale pin `test_runtime_engine.cpp:204` expected
  `a6ce4727d645f155`, actual `c187ff5fc44a2794`.
- `dg_ps4_runtime_engine_tests` with regression test, before code fix:
  `3 failure(s)` — the stale pin above plus `second_launch_endings <= 1`
  (2) and third launch `== 0` (actual 2).
- `dg_ps4_runtime_engine_tests` after `f512a599`: `1 failure(s)` — only the
  pre-existing stale pin at line 204; second launch `=1`, third launch `=0`.
- `ctest --test-dir build/agent2-release --output-on-failure -j 4`:
  `97% tests passed, 6 tests failed out of 204` (198 passed), failures:
  `gameplay.session_controller` (rt15 pins 597/`a6ce4727...` vs actual
  598/`c187ff5fc44a2794`, seed pin `581e1b...` vs `607f895985e17c6e`),
  `dg_ps4_runtime_real_flow_tests` (trace.size 597 vs 598),
  `dg_ps4_runtime_engine_tests` (stale hash pin line 204),
  `dg_fix12_agent51_overkill_bridge_tests` (597/`a6ce...` vs
  598/`c187ff5fc44a2794`), `dg_playthrough_tests` (session_entries 597 vs
  598, hash pin), `dg_playthrough_cli` (regex expects `records=769
  body_records=767`; actual `records=770 body_records=768
  sha256=bedc572f...`). All are the single stale-pin family documented above.
- `dg_gameplay_session_tests.exe`: `Summary: 62 tests, 60/62 tests passed,
  8 failed checks` (all trace pin checks above).
- `dg_playthrough.exe --repo-root . ...`: `ok=1 records=770 body_records=768
  final_tick=2795 final_screen=load
  sha256=bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`,
  rc=0.

Original-game comparisons (original cache `C:\dgps4-cache\original`,
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
size 151,393,064, image_base `0x140000000`):

- `tools/parity/fix12_script_command_spec.py --exe <orig>`:
  `script_checks=81/81 exe_checks=7/7`, `anchors_ok=23/23`, `classes_ok=57/57`,
  `exe sha256=... match=True`.
- `tools/gameplay/p07_validate.py --exe <orig>`: `OVERALL PASS`
  (hashes 5/5, vectors 476/476, dossier 30/30, constants 111/111,
  exe 88/88 + data_checks 14/14).
- `tools/parity/fix12d_agent49_ending_fade_dedup_exe.py --exe <orig>`:
  `checks: 22/22 passed, 0 failed`, `RESULT: PASS`.
- `tools/parity/par03_independent_exe_audit.py --exe <orig>
  --candidate-root . --data-dir analysis\gameplay\extracted\data`:
  `checks=216 passed=216 failed=0 verdict=PASS`.
- `tools/gameplay/p15_agent34_ending_closure.py --check --exe <orig>
  --verify-exe`: `check OK`, `exe=verified` (states=22, next_links=10,
  imports=54, ending_scripts=11).
- `tools/parity/fix12_condition_default_probe.py --exe <orig>`:
  `exe sha256=... match=True constructors_ok=6/6`, `offline_checks=11/11
  exe_checks=7/7`.
- `tools/parity/par03_boundary_audit.py --harness
  build\agent2-release\bin\dg_p16_agent5_scoring_conformance.exe`:
  `boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0
  verdict=BOUNDARY_PASS`.
- `tools/parity/fix12_agent6_retry_state_probe.py --exe <orig>`:
  `byte_checks: 100/100`, `call_checks: 17/17`, `jmp_checks: 2/2`,
  `model_cases: 23/23`, `VERDICT: PASS` (its rewritten evidence JSON under
  `reports/evidence/fix12/agent6/` was reverted, not committed by this
  helper).

Evidence logs: `reports/evidence/fix12/agent-2/r4/` (git-tracked with this
branch). Branch commits: `4bf5058f` (preview tree) and `f512a599` (fix).

## Handoff / Next steps

- Owner a20 / integrator: cherry-pick `f512a599` onto the final fix12
  integration tree (it applies on any tree carrying the a49 r4
  `runtime_save->new_endings_recorded()` line; if fix12a's older
  `count_kind("achieve_ending")` hunk is merged first, resolve in favour of
  the per-launch delta in `f512a599`).
- Refresh the stale r15/playthrough pins (expected 598 entries / 153 ticks /
  `c187ff5fc44a2794`; seed 12345 `607f895985e17c6e`; p20 770 records / 768
  body / sha256 `bedc572f...`) — a29 reported exactly these values; after
  refreshing, the 6 ctest failures observed here should clear.
- fix12a (a25 @ `5226584c`) is still WIP and fix12b owner head `40c8da8b` has
  the duplicate DG_TEST symbol; final integration should use the clean
  preview (`f6a226f7` + fix12d preview) and re-run `ctest` + the exe audits
  above after all slices land.
