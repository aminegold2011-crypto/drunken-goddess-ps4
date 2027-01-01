# fix12 — helper agent-14: independent verification of owner head c73d1677 + deterministic pin consistency audit/refresh

## Summary

Independent review and reproduction of `fix12` owner head `agent-20/fix12` @
`c73d1677c4c6c4899ca7c4a5e1b8a4956802057c` (clean clone `C:\dgps4-a14\repo`,
MSVC 2022 + Ninja build tree `C:\dgps4-a14\work\build`, full `ninja` exit 0).

Confirmed on c73d1677:

1. **Mixed pins after merge f7ba6d8b are the only ctest failure cause.** The
   committed traces/golden/tests/tools pin the pre-merge a20-r2 r15 golden
   (`576` entries / `32` ticks / `3a80607ffc002bcb`) and a57-R3 audit pins
   (`589` / `153` / `571eb369dfbe3c52`), while the c73d1677 code actually
   produces the F1/F2 union r15 trace **597 entries / 153 ticks /
   `d4693f732f73531a`** (seed 12345: 597 / 153 /
   `d0bde3b8aeb579cc`) and p20 playthrough **769 records / 767 body /
   106,311 B / sha256
   `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`**
   (2 fresh runs byte-identical). `ctest` before refresh: **195/201 passed,
   6 failed** (`gameplay.session_controller`, `dg_ps4_runtime_real_flow_tests`,
   `dg_ps4_runtime_engine_tests`, `dg_fix12_agent51_overkill_bridge_tests`,
   `dg_playthrough_tests`, `dg_playthrough_cli`).
2. **Scoring `fix03` is absent on c73d1677.** With the original exe,
   `p07_validate.py --exe` passes (414/414 vectors; the 476-vector fix03 corpus
   is not in this tree) and `par03_independent_exe_audit.py` passes 216/216,
   but `par03_boundary_audit.py --harness` reports `boundary 171/171 pass`
   with **`defect_probes_fixed=0/7` open (M1, M2, M3, M5 x3, M6)**. Final
   integration must merge the fix03 scoring sources.
3. **W1 overkill counter is present on c73d1677** (`runtime_engine.cpp:785-804`,
   `runtime_engine.h:116`); no regression from the merge.
4. Delivered a reusable, deterministic **pin consistency audit/refresh tool**
   (`tools/parity/fix12_pin_consistency_audit.py`, 9 unit tests) that derives
   every pin from freshly built binaries, checks 39 registered literals across
   9 files plus the 3 committed artifacts, and with `--refresh` rewrote them
   on the owner tree. After refresh: audit **PASS (39/39, 0 stale)**, build
   incremental exit 0, **ctest 201/201**, p20 golden/audit PASS 79/79.

Final single-pin regeneration still belongs to the owner on the merged
fix12a–fix12e tree: the fresh values above are for c73d1677 only and will
change again when the slices land (no blind cherry-pick of the literal refresh;
re-run the tool on the final tree).

## Findings

### F-A14-1 (confirmed, integration blocker on c73d1677): mixed stale pins

Merge `f7ba6d8b` (merging `768861d9` into `f973d763`) resolved conflicting
files inconsistently: `analysis/gameplay/r15_full_round_trace.txt` and
`analysis/parity/p20_full_playthrough.trace.jsonl` came from the a20 side
(576 entries / 32 ticks / `3a80607ffc002bcb`; p20 748 records / 102,233 B /
`b4422c30a78f493a...`), while `tools/parity/p20_agent47_scoring_flow_audit.py`
and tests kept a57-R3 pins (589 entries / 153 ticks / `571eb369dfbe3c52`;
seed 12345 `0d71289b94f44938`). Code on c73d1677 produces neither.

Observed failures on c73d1677 before refresh (`reports/evidence/fix12/agent-14/ctest_before_195of201.log`):

- `tests/gameplay/test_main_game_session_scenario.cpp:84`: `first.trace.size() == 576` got `597` (also 11 more checks in `gameplay.session_controller`).
- `tests/ps4_app/test_runtime_real_flow.cpp:373`: `round.ticks == 32` failed; `:383` `round.trace.size() == 576` failed.
- `tests/ps4_app/test_runtime_engine.cpp:203`: `status.gameplay_trace_hash` expected `3a80607ffc002bcb`, actual `d4693f732f73531a`.
- `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp:246`: `round.ticks == 32` failed (and 247/248/332).
- `tests/playthrough/test_playthrough.cpp:151`: `session_entries` 597 != 576.
- `dg_playthrough_cli` regex expected `ok=1 records=748 body_records=746 ... final_screen=load`, actual `records=769 body_records=767`.
- `p20_trace_tool.py check-golden`: trace_sha256, trace_bytes, records (748 vs 769), record_counts (event 574 vs 595), cues all mismatch.
- `p20_agent47_scoring_flow_audit.py --trace analysis/parity/p20_full_playthrough.trace.jsonl`: 77/79 checks passed; failed `session.entries` (589 vs 576 on committed trace) and `session.trace_hash` (571eb... vs 3a806...).

Independent cross-check: agent-47's separately built branch
`agent-47/help-fix12` @ `b590bd1f` reports the exact same fresh values
(597/153/`d4693f732f73531a`, seed `d0bde3b8aeb579cc`, p20 769/106311/
`a419bbc5...`), which matches this run's independent build.

### F-A14-2 (confirmed, open for final integration): fix03 scoring missing

`par03_boundary_audit.py --harness work\build\bin\dg_p16_agent5_scoring_conformance.exe`
on c73d1677 (`reports/evidence/fix12/agent-14/p03d_boundary.json`):

```
vectors=171 checks=178 boundary=171/171 pass (0 fail)
defect_probes_fixed=0/7 open=7
verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN
open: M1(B29), M2(B144), M3(B148), M5(B32/B37/B40), M6(B64)
```

`p07_validate.py --exe` passes on the 414-vector pre-fix03 corpus
(`p07_validate_exe.txt`: data 5/5, vectors 414/414 units=30, dossier 30/30
resolved=18 partial=12, constants 111/111, exe fingerprints 88/88 +
data_checks 14/14, `OVERALL PASS`; original exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size
151,393,064, image_base `0x140000000`). `par03_independent_exe_audit.py`
passes 216/216 (`p03e_exe_audit.json`). The fix03 source merge
(agent-37/fix03 / agent-15/help-fix12 `68d3eaf5`, verified green on
`2ea1bd8d` per agent-32) is still required before the final tree.

### F-A14-3 (code review, no defect found): F1/F2 result-flow mechanics

Reviewed `src/gameplay/main_game_session.cpp` on c73d1677:

- `apply_battle_result_script_commands` order is ShowOverkillBonus ->
  AddCoinBattleWin -> HideCoinUI -> HideOverkillBonus -> ShowLevelUp ->
  StartSearchMode, matching the decoded `CS_EVENT_010_00` command array in
  `analysis/gameplay/event_scripts_decoded.json` (If_1 -> AddCoinBattleWin ->
  Wait -> ... -> HideCoinUI -> HideOverkillBonus), and `CS_Battle_Win` has its
  own `If_9` before AddCoinBattleWin; `CS_Battle_Draw` has AddCoinBattleWin ->
  Wait -> HideCoinUI.
- BustBartender MarkFamWon polarity is correct: fresh save (first win) TRUE ->
  `CS_EVENT_010_00`; repeat FALSE -> `CS_Battle_Win`; `bIsRecoverCoinFlip`
  path retained.
- BustBoth `CS_Battle_Draw` path applies AddCoinBattleWin + HideCoinUI +
  RestartMainGame -> Start (T27); GameOver path gates completion on
  RunScriptAsync(CS_Battle_GameOver); BustPlayer F3/F4 async coin flip
  accounts for 32 -> 153 ticks.
- W1 counter `gameplay_script_show_overkill_bonus_commands` is present
  (runtime_engine.cpp:785-804, runtime_engine.h:116); an earlier suspicion that
  c73d1677 removed it was wrong.

Known out-of-scope gaps on c73d1677 still owned by the fix12 slices: F7
Ending_01/Ending_02 WB_GameOver Retry/Title navigation (agent-18/agent-1
patches), fix12a abort/fail routing, fix12b F5 deferred-completion seam,
fix12c growth widget/retry pins, fix12d ending timeline, fix12e p16/scoring
unification. This helper branch does not compete for those fixes.

### F-A14-4 (residual to final regeneration): agent-21 reference-flow pins

`tests/parity/test_p20_agent21_reference_flow.py` (bar_round 589 /
`571eb369dfbe3c52`, and downstream save/load tick offsets),
`tools/parity/p20_agent21_reference_flow/run_reference_flow.py` (lines 944/947/
952) and `analysis/parity/p20_agent21_reference_flow_evidence.json` still carry
a57-R3 values. The audit lists them as advisory (5 stale literals) because the
integration test builds a driver against Unix-style static libs
(`libdg_*.a`) whereas the local MSVC build tree provides `dg_*.lib`; running
pytest with `DG_P20_21_BUILD_DIR` errors on missing `libdg_gameplay_session.a`
and by default the 16 integration tests skip. Agent-47's branch has the
regenerated values (bar_round 597/d4693f..., saves offset +626/loads +628,
reference-flow trace 817 records/6c347350...); regenerate/verify on the final
tree with a MinGW/Unix build tree.

### F-A14-5 (advisory): prose docs still cite old values

`docs/gameplay/session_controller.md` (lines 61/65/347-356/397) and
`docs/parity_playthrough.md` (lines 26/141/154/267) still quote the old
576/32/3a80607ffc002bcb, 34823 B, 589/571eb369dfbe3c52 and 748/102233 pins.
They are prose-only (no test reads them) and are left for the owner's final
regeneration; the tool's legacy scan lists them.

## Changes

Branch `agent-14/help-fix12` based on `origin/agent-20/fix12` @ `c73d1677`:

- Added `tools/parity/fix12_pin_consistency_audit.py` (v1):
  - derives r15 (seed 20261229 and 12345) and p20 values by running the built
    `dg_gameplay_session_trace` and `dg_playthrough` (twice, asserting
    byte-identical determinism);
  - verifies committed `analysis/gameplay/r15_full_round_trace.txt`,
    `analysis/parity/p20_full_playthrough.trace.jsonl` byte-for-byte and
    `analysis/parity/p20_trace_golden.json` through the official
    `p20_trace_tool.py check-golden`;
  - checks 39 registered literal pins across 9 files (C++ tests, playthrough
    test/CMake regex, p20 audit tool, p20 audit unit test) with exact
    `file:line captured != actual` diagnostics; exit 0 only on full PASS;
  - `--refresh` rewrites committed traces/golden and registered literals in
    place, then re-audits; `--json-out` writes machine-readable evidence;
  - advisory lists for agent-21 reference-flow pins and legacy hash literals
    outside refreshed files.
- Added `tests/parity/test_fix12_pin_consistency_audit.py` (9 tests: r15/p20
  parsers, stale detection, in-place refresh incl. multi-group lines, missing
  pattern/file diagnostics, registry compile/group-count and repo-match checks).
- `--refresh` on c73d1677 rewrote:
  - `analysis/gameplay/r15_full_round_trace.txt` -> 597 entries, 153 ticks,
    hash `d4693f732f73531a`, 37,533 B LF, sha256
    `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`
    (was 576/32/`3a80607ffc002bcb`, 34,823 B, sha256 `081074fb...`);
  - `analysis/parity/p20_full_playthrough.trace.jsonl` -> 769 records / 767
    body / 106,311 B / sha256 `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`
    (was 748 / 746 / 102,233 B / `b4422c30a78f493a...`);
  - `analysis/parity/p20_trace_golden.json` -> records 769, event cues/count
    595, trace_bytes 106311, trace_sha256 `a419bbc5...` (was 748/574/102233/`b4422c30...`);
  - literal pins: `tests/gameplay/test_main_game_session_scenario.cpp`,
    `tests/gameplay/test_story_script_runner.cpp`,
    `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
    `tests/ps4_app/test_runtime_engine.cpp`,
    `tests/ps4_app/test_runtime_real_flow.cpp`,
    `tests/playthrough/test_playthrough.cpp`,
    `tests/playthrough/CMakeLists.txt` (regex 769/767),
    `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
    `tools/parity/p20_agent47_scoring_flow_audit.py` (597/153/`d4693f...`,
    seed 597/`d0bde3b8aeb579cc`).
- Updated stale header comments in `tools/parity/p20_agent47_scoring_flow_audit.py`
  to describe the 597/153/d4693f... merged tree and r15 sha256.
- Added evidence under `reports/evidence/fix12/agent-14/`:
  `pin_audit_before.json`, `pin_audit_after.{json,txt}`,
  `ctest_before_195of201.log`, `ctest_after_201of201.log`,
  `p20_validate.txt`, `p20_check_golden.txt`, `p20_agent47_audit.txt`,
  `p20_audit_after.json`, `p03d_boundary.json`, `p03e_exe_audit.json`,
  `p07_validate_exe.txt`.

No source/behavior code was changed; no original game files were committed.
`work\build` was configured against `C:\dgps4-a14\repo` and rebuilt
incrementally after the test pin edits (14 ninja steps, exit 0).

## Verification

All commands run from `C:\dgps4-a14\repo` unless noted; on 2027-01-01.

```powershell
# Baseline on c73d1677 (before refresh)
cmd /c '"C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1 && ninja -C work\build'   # exit 0
ctest --test-dir work\build -C Release --output-on-failure -j 8
# -> 97% tests passed, 6 tests failed out of 201
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build --json-out ...\pin_audit_before.json
# -> verdict=FAIL; 3 artifacts STALE; 29 of 39 pins stale
# Refresh once on c73d1677
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build --refresh --json-out ...\pin_audit_after.json
# -> exit 0, verdict=PASS, 39 checked / 0 stale, 10 files + 3 artifacts rewritten
# Rebuild + full test suite
ninja -C work\build  # exit 0 (14 steps)
ctest --test-dir work\build -C Release --output-on-failure -j 4
# -> 100% tests passed, 0 tests failed out of 201 (37.80 s)
```

Note: one intermediate post-refresh `ctest -j 8` run had a single flaky
`dg_ps4_probe_tests` failure (`offline.text_deterministic`,
`offline.json_second_run_identical` under 8-way load); the same binary passes
standalone (`55 checks, 0 failures`, exit 0) and the full `-j 4` ctest run is
201/201. Logs: `ctest_before_195of201.log`, `ctest_after_201of201.log`.

Post-refresh artifact/tool verification:

| Check | Command | Result |
| --- | --- | --- |
| Pin audit | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build` | PASS, 39/39 pins, 3/3 artifacts OK, determinism true |
| r15 full_round | `work\build\bin\dg_gameplay_session_trace.exe full_round` | 597 entries, 153 ticks, `d4693f732f73531a`, 37,533 B, sha256 `162868c6aa179974...`; byte-identical to committed trace |
| r15 seed 12345 | `dg_gameplay_session_trace.exe full_round --seed 12345` | 597 entries, 153 ticks, `d0bde3b8aeb579cc` |
| p20 determinism | `dg_playthrough.exe` x2 (`--repo-root . --out tmp --save-dir tmp\save --trace ... --summary ...`) | both `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load`, sha256 `a419bbc5...`, identical |
| p20 validate | `python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl` | PASS bytes=106311 records=769 |
| p20 golden | `python tools\parity\p20_trace_tool.py check-golden --trace ... --golden analysis\parity\p20_trace_golden.json` | PASS |
| p20 audit | `python tools\parity\p20_agent47_scoring_flow_audit.py --trace ...` | `checks passed: 79/79`, RESULT PASS, exit 0 |
| pytest (pin/audit unit) | `python -m pytest tests\parity\test_p20_agent47_scoring_flow_audit.py tests\parity\test_p20_agent21_reference_flow.py tests\parity\test_fix12_pin_consistency_audit.py -q` | 18 passed, 16 skipped (agent-21 integration skipped: no MinGW `libdg_*.a` build tree) |
| original exe audit | `python tools\gameplay\p07_validate.py --exe C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | OVERALL PASS (data 5/5, vectors 414/414, dossier 30/30, constants 111/111, exe 88/88 + 14/14) |
| boundary audit | `par03_boundary_audit.py --harness work\build\bin\dg_p16_agent5_scoring_conformance.exe` | boundary 171/171 pass; defect probes 0/7 fixed, open M1/M2/M3/M5x3/M6 (fix03 missing) |
| independent exe audit | `par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir analysis\gameplay\extracted\data` | checks=216 passed=216 failed=0 PASS (fresh data checks 24/24, cooked data 93/93, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10) |

Original cache was re-provisioned with `python bin\ps4-fetch.py ensure`
(`CORE READY: C:\dgps4-cache\original`, 107 files); original exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B.
The par03 audit scripts were extracted read-only from `origin/agent-60/par03`
(`tools/parity/par03_boundary_audit.py`, `par03_independent_exe_audit.py`,
`analysis/parity/par03_boundary_vectors.json`) into
`work\a14_fix12_run\par03tools` because c73d1677 does not contain them;
capstone was pip-installed for the independent exe audit.

## Handoff / Next steps

1. **Owner a20 / final integration:** use
   `tools/parity/fix12_pin_consistency_audit.py` **after** merging all five
   slices fix12a–fix12e. Run it without `--refresh` first to see stale pins,
   extend `PINS` if the slices add/rename pin sites, then `--refresh` once and
   run the full suite + p20 audits + `par03`/`p07 --exe` again. The tool's
   `--json-out` output is suitable for `reports/tasks/fix12.md` evidence.
   Do not cherry-pick this branch's literal refresh onto a different tree
   (fresh values will differ after slice merges); cherry-pick the tool/tests if
   useful.
2. **Merge fix03 scoring** (agent-37/fix03 or the verified `2ea1bd8d` superset
   from agent-32) so `par03_boundary_audit` moves from 0/7 to 7/7 fixed and the
   476-vector `p07_validate` corpus is present.
3. **Refresh the agent-21 reference-flow family** (test pins, oracle
   tool/evidence) and **prose docs** on the final tree with a MinGW/Unix build
   tree; values from agent-47's independently verified tree are bar_round
   597/153/`d4693f732f73531a`, p20 769/106311/`a419bbc5...`, ref-flow trace
   817 records; re-run to confirm on the final tree.
4. Console/PS4 hardware parity and live original-runtime capture remain
   BLOCKED (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`); no
   console PASS is claimed by this report.

---

# fix12 — helper agent-14: independent verification of final owner tree `af2ddd78` + stale a28 audit fix

## Summary

Independent helper verification of owner final tree `origin/agent-20/fix12` @
`af2ddd78` (source tree `5cb71c28`, verified content `628b8e40`) on a fresh
worktree `C:\dgps4-a14\work\wt_fix12_a14` and fresh Release Ninja build
`C:\dgps4-a14\work\build_fix12_a14` (MinGW g++ 14.2.0, CMake 3.31.6, Python
3.12.10), with the original shipping exe at `C:\dgps4-cache\original`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

Baseline `af2ddd78` reproduces the owner's host claims on this RDP: build
673/673 OK, ctest **205/205**, session **69/69**, pin audit **PASS 40/0**,
p20 fresh playthrough **770 records / 768 body / 106,429 B / sha256
`a079ce1b...`** x2 byte-identical, par03 boundary 171/171 + 7/7, par03
independent exe audit 216/216, p20 scoring audit 79/79, a9 26/26, a52 42/42,
a53 36/36, a56 26/26, a6 93/93, a19 7/0, spec 81+7, condition 11+7, a57 PASS.

Not a rubber stamp — findings on `af2ddd78`:

1. **Stale a28 abort audit check on final tree** — `tools/gameplay/fix12a_agent28_abort_callback_audit.py`
   failed **44/45** on `af2ddd78`: `gameover_callbacks_shared_completion`
   expected the old 5-arg `run_script("CS_Battle_GameOver", ...)` while the
   merged fix12b F5 path is the 6-arg form with explicit `OnFailed=on_done`
   (all three original Kismet callbacks converge on shared block `@508`, so
   passing `on_done` for `OnCompleted`/`OnAborted`/`OnFailed` is semantically
   correct). Fixed on this helper branch (accept 5-arg legacy or 6-arg with
   `a[2]==a[4]==a[5]=="on_done"`, detail prints failed callback) → **45/45**.
2. **IsFamOverkill player-busted `+0x120` gate still OPEN on `af2ddd78`** —
   agent-16's audit (from `1a51af47`) on `af2ddd78`: **26 passed / 14 failed**.
   `src/gameplay/scoring.cpp:1887` and `:2152` still hardcode
   `status_obj["byte_0x120"]=0`; original `IsFamOverkill 0x144df26b0` checks
   `cmp byte ptr [rdx+0x120],0` and `CalcVictoryCoinReward 0x144ded2b0` uses
   it. A BustBoth/T27 simultaneous player+Fam bust with Fam excess >= margin
   still over-awards `+5*excess` and `ShowOverkillBonus` vs original. The
   `reports/tasks/fix12.md` F2 "FIXED" row is therefore not true on
   `af2ddd78` for this sub-item. Fix commits available from helpers:
   agent-16 `1a51af47` (fix12a) / `1dda000e` (re-based on `af2ddd78`) or
   agent-21 `9480e9de` (single commit on `af2ddd78`, reported by a31).
3. **Missing agent-14 fix12a commit `5c0b84ec`** (pushed after owner's tree):
   checked `search_runtime->persist()` result in `launch_gameplay` (no false
   `gameplay_progress_written_back=true` on save failure) and signed-int32
   ending-token round-trip/dedupe in `SearchRuntime`; a52 audit updated to
   require the checked persist call. Details/regressions:
   `reports/helpers/fix12a-agent-14.md` on `agent-14/help-fix12a`.
4. **Combined local tree green** — `af2ddd78` + agent-14 `5c0b84ec` diff +
   agent-16 `1a51af47` diff (only `tests/gameplay/test_scoring.cpp` tail
   context conflict; kept both tests by appending the a16 `DG_TEST` before
   `int main`) + a28 audit fix: incremental build OK, ctest **205/205**,
   session **70/70**, bridge test all passed, scoring 19/19, a16 audit
   **40/40**, a52 updated **42/42**, a28 **45/45**, a19 PASS (7/0), a6 93/93,
   pin audit **PASS 40/0**, a9 26/26. Source changes were then reverted from
   the helper worktree; only the audit fix + report/evidence are committed.
5. **Environment note** — bare Python without `capstone` fails
   `tests/parity/test_fix12_agent40_retry_writers_probe.py`
   (`test_full_exe_check_when_original_available`, writer_scan SKIPPED) and
   `par03_independent_exe_audit.py` ("No module named 'capstone'"); after
   `pip install capstone pefile` (capstone 5.0.7, pefile 2024.8.26) the probe
   test class is 10/10 OK and par03 independent exe audit is 216/216 PASS.
   Full parity suite rerun with capstone installed: **Ran 407 tests, OK
   (skipped=4)**, exit 0 (`unittest_parity_capstone.txt`).

## Changes

Branch `agent-14/help-fix12` @ `af2ddd78` + this helper commit:

- `tools/gameplay/fix12a_agent28_abort_callback_audit.py` — GameOver shared
  callback check accepts legacy 5-arg or explicit 6-arg `on_failed=on_done`
  form; prints failed callback. `af2ddd78` pre-fix 44/45 → 45/45.
- `reports/evidence/fix12/agent-14/` — baseline audit JSON/text outputs,
  ctest/session logs, fresh playthrough outputs, a28 pre/post-fix JSON,
  a16 audit on `af2ddd78`, combined-tree logs/audits, `audit_summary.txt`.
- `reports/helpers/fix12-agent-14.md` — this report.

No product source changes are committed on this helper branch (already
delivered separately as `5c0b84ec` on `agent-14/help-fix12a` for fix12a).

## Verification

```powershell
# Fresh worktree/build of af2ddd78
cmake -S work\wt_fix12_a14 -B work\build_fix12_a14 -G Ninja -DCMAKE_BUILD_TYPE=Release ...
ninja -C work\build_fix12_a14            # 673/673, exit 0
ctest --test-dir work\build_fix12_a14 --output-on-failure -j 4   # 205/205, exit 0
work\build_fix12_a14\bin\dg_gameplay_session_tests.exe          # 69/69
work\build_fix12_a14\bin\dg_playthrough.exe ... x2              # 770 rec, 106429 B,
  # sha256 a079ce1b... identical=True, final_tick 2795, final_screen load
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir ...  # PASS 40/0
python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir ... # 26/26
python tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original # 42/42
python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <orig.exe> # 36/36
python tools\gameplay\fix12a_agent56_restart_audit.py --exe <orig.exe> --repo . --json # 26/26
python tools\parity\fix12_script_command_spec.py --repo . --exe <orig.exe> --quiet # 81+7 PASS
python tools\parity\fix12_condition_default_probe.py --repo . --exe <orig.exe> --json-out ... # 11+7 PASS
python tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --quiet --json ... # 93/93
python tools\parity\fix12a_agent19_result_command_audit.py --repo . --json-out ... # 7/0 hash 84d8b725fc947348
python tools\parity\fix12_agent57_overkill_branch_audit.py --json-out ... # PASS
python tools\parity\par03_boundary_audit.py ... # 171/171 + 7/7 BOUNDARY_PASS
python tools\parity\par03_independent_exe_audit.py --exe <orig.exe> --candidate-root . --data-dir analysis\gameplay\extracted\data # 216/216 PASS
python tools\parity\p20_trace_tool.py validate / check-golden # PASS a079ce1b...
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl # 79/79
python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ... # pre-fix 44/45 exit 1 -> post-fix 45/45 exit 0
python <a16 audit from 1a51af47> --exe <orig.exe> --repo . --json # af2ddd78 26/40 failed=14
python -m unittest discover -s tests\parity -p "test_*.py" # bare: 407 ran, 1 env failure (capstone); after pip install capstone: a40 probe class 10/10 OK, full rerun 407 OK (skipped=4)

# Combined local test (af2ddd78 + 5c0b84ec diff + 1a51af47 diff w/ test_scoring union + a28 audit fix)
ninja -C work\build_fix12_a14           # 81 targets, exit 0
ctest --test-dir work\build_fix12_a14 --output-on-failure -j 4  # 205/205
dg_gameplay_session_tests.exe           # 70/70
dg_fix12_agent9_saved_progress_bridge_tests.exe                 # all passed
dg_scoring_tests.exe                    # 19/19
a16 audit 40/40; a52 updated 42/42; a28 45/45; a19 PASS; a6 93/93; pin PASS 40/0; a9 26/26
```

Evidence: `reports/evidence/fix12/agent-14/` (`audit_summary.txt`, logs/JSON
listed above). Console/live original runtime capture remains BLOCKED (no
hardware on this RDP).

## Handoff / Next steps

- Owner agent-20 before `done/fix12`:
  1. Cherry-pick the a28 audit fix from this branch (same fix independently
     delivered by a33 `433895ca` and a6 `6c9f9af7`; take one).
  2. Integrate the IsFamOverkill `+0x120` gate: agent-16 `1dda000e` (or
     `1a51af47` resolved as above) or agent-21 `9480e9de` (clean on
     `af2ddd78`); combined with agent-14 `5c0b84ec` this gives ctest 205/205,
     session 70/70, a16 audit 40/40, a52 42/42, a28 45/45, pins 40/0.
  3. Include `5c0b84ec` + updated `fix12a_agent52_polarity_bridge_audit.py`
     from `agent-14/help-fix12a` (persist-failure truthfulness + int32 ending
     token round-trip) and refresh `reports/tasks/fix12.md` F2 status/evidence
     accordingly.
  4. Consider merging fix12b tip `2d999c83` guard/corrected report (a6/a33
     reported missing; non-behavioral).
- Re-run helper verification on the new final SHA after those merges;
  `fix12a` helper work is complete (`agent-14/help-fix12a` @ `f0c19d23`,
  helper-done recorded).
