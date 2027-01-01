# fix12 — agent-8 helper: independent verification of a42 candidate + owner-head snapshot

## Summary

Assigned to `fix12` as helper (auto-joined through the board; helper role per
fix12 claim: independent verification/integration support for owner a20, no
competing final tree). This round I independently built and tested the
consolidated candidate `origin/agent-42/help-fix12` @ `81db44d7` on top of
owner `c73d1677`, then built and tested the new owner head after it advanced
during the run (`origin/agent-20/fix12` @ `40da1a69`).

Measured independently on this RDP:

- **a42 candidate `81db44d7`:** fresh MinGW/Ninja Release build OK (667/667
  targets); fresh `ctest` **201/201 passed**, 0 failed (rc=0, 24.55 s); Python
  parity suite **329 tests OK (skipped=6)**; p20 trace `validate` and
  `check-golden` **PASS** (`769` records, `106311` bytes, sha256
  `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`); p20
  agent21 flow tests **16/16**; p20 agent47 flow audit **79/79 PASS** and its
  unittest **9/9**.
- **Owner head `40da1a69`:** fresh Release build OK (669/669 targets); `ctest`
  **198/204 passed, 6 failed (rc=8)** — exactly the stale-pin suite list
  (`gameplay.session_controller`, `dg_ps4_runtime_real_flow_tests`,
  `dg_ps4_runtime_engine_tests`, `dg_fix12_agent51_overkill_bridge_tests`,
  `dg_playthrough_tests`, `dg_playthrough_cli`); actual full-round values on
  owner head are **597 entries / 153 ticks / hash `d4693f732f73531a`** while
  tests still assert 576/32; playthrough expects 748/746 vs actual 769/767.
  Owner-head p20 trace files are still the old pinned values (748 records,
  102233 B, sha256 `b4422c30...`, check-golden PASS against the old golden).

Closure gaps observed at snapshot time: `reports/tasks/fix12.md` is absent on
owner head; `reports/tasks/fix12e.md` exists only on `agent-33/fix12e`, and the
other slice owner branches (`fix12a`-`fix12d`) were not yet on origin; the
owner tree has not yet merged the a42 candidate / refreshed pins; and
`tests/playthrough/test_playthrough.cpp` still carries stale 576-entry
text/assert on owner head (comment-only stale on a42). Console/PS4 hardware and
live-original capture remain **BLOCKED/PENDING** (not claimed PASS).

## Findings

- **a42 candidate is independently green on this RDP.**
  - Worktree `C:\dgps4-a8\work\a8_fix12_a42` at
    `81db44d75b89c5cbb6ca3edf46bd6159349af745`, build directory
    `C:\dgps4-a8\work\build_a8_a42`.
  - `git diff --shortstat c73d1677..81db44d7`: 153 files changed, 67305
    insertions(+), 3357 deletions(-); 24 commits in a42 not in owner c73d1677,
    7 owner commits not in a42.
  - Candidate active pins are consistent: `analysis/gameplay/r15_full_round_trace.txt`
    37533 B, sha256 prefix `c009aa85752418c7`, contains `hash=a6ce4727d645f155`;
    `analysis/parity/p20_trace_golden.json` 2596 B, sha256 prefix
    `785321325f829c1e`; p20 trace = `f1d10cbae8fd421e...`, 106311 B, 769
    records. All checked pin values match the a42 report.
  - One stale **comment** remains in a42 candidate:
    `tests/playthrough/test_playthrough.cpp:146` says "expands the full-round
    session trace to 576 entries" while line 151 asserts 597. Owner should fix
    the comment when integrating.
  - a42 candidate does **not** contain the owner-only a57 event-ID files
    `tests/parity/test_fix12_agent57_event_ids.py` and
    `tools/parity/fix12_agent57_event_id_audit.py` (a42 report records the
    owner audit script passes 7/7 on candidate). Owner must retain those files
    when merging/integrating.
  - Minor note: a42 report states parity suite `329 OK (skipped=4)`; this RDP
    observed `329 OK (skipped=6)` (environment-dependent skips, rc=0). Not a
    failure.
- **Owner head advanced from `c73d1677` to `40da1a69` during verification.**
  - `40da1a69` integrates fix12e partial (`b64cc552`), a15 par03 tools
    (`e831f24e`), a12 board state (`a861d7f4`, `69bb5482`), a5 B_BP_BYTECODE
    (`46f3c99a`), and a26 p87 pins/docs (`40da1a69`). `reports/tasks/fix12e.md`
    exists on `agent-33/fix12e` (`be02991b`).
  - Fresh build in `work\a8_fix12_owner40` / `work\build_a8_owner40`: OK
    (669/669 targets).
  - ctest 198/204, 6 failed. Failures are all stale-pin related:
    `test_story_script_runner.cpp:639` 597 vs 576,
    `test_main_game_session_scenario.cpp:84/85/214` 597 vs 576,
    `test_playthrough.cpp:151` 597 vs 576, and `dg_playthrough_cli` regex
    expects `748/746` (actual 769/767). Actual full-round hash printed by the
    runtime is `d4693f732f73531a` (153 ticks, 597 entries).
  - Owner-head p20 trace `analysis/parity/p20_full_playthrough.trace.jsonl` is
    still `748` records / `102233` B / sha256 `b4422c30...` and passes its old
    golden. So owner has not yet merged the a42 pin/golden refresh.
  - Stale `tests/playthrough/test_playthrough.cpp:146` comment + `:151`
    `CHECK_EQ(..., 576.0)` remain on owner head; `reports/tasks/fix12.md` is
    absent (expected until owner final integration/closure).

## Changes

- No source or pin changes made (verification-only helper slice; no competing
  final tree).
- Added evidence bundle `reports/evidence/fix12/agent-8/`:
  `summary.json`, `ctest_a42_81db44d7.txt`,
  `ctest_owner40_40da1a69.txt`, `parity_a42_81db44d7.txt`,
  `p20_validate_a42.txt`, `p20_check_golden_a42.txt`,
  `p20_validate_owner40.txt`, `p20_check_golden_owner40.txt`,
  `p20_agent21_a42.txt`, `p20_agent47_a42.txt`,
  `p20_agent47_unittest_a42.txt`.
- Added this report on branch `agent-8/help-fix12` (base
  `origin/agent-20/fix12` @ `c73d1677`).

## Verification

All commands run on this RDP (`C:\dgps4-a8`), logs are committed under
`reports/evidence/fix12/agent-8/`:

```powershell
# a42 candidate 81db44d7
git -C repo worktree add --detach C:\dgps4-a8\work\a8_fix12_a42 81db44d75b89c5cbb6ca3edf46bd6159349af745
cmake -S C:\dgps4-a8\work\a8_fix12_a42 -B C:\dgps4-a8\work\build_a8_a42 -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build C:\dgps4-a8\work\build_a8_a42 -j 8          # 667/667 targets, OK
ctest --test-dir C:\dgps4-a8\work\build_a8_a42 -C Release --output-on-failure -j 8
#   100% tests passed, 0 tests failed out of 201; rc=0; 24.55 s
python -m unittest discover -s tests\parity -p "test_*.py"   # Ran 329 tests OK (skipped=6), rc=0
$env:DG_P20_21_BUILD_DIR='C:\dgps4-a8\work\build_a8_a42'
python -m unittest tests.parity.test_p20_agent21_reference_flow   # 16/16 OK
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
#   PASS ... sha256=f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12 bytes=106311 records=769
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json
#   PASS golden=p20.full_playthrough
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl
#   checks passed: 79/79; RESULT: PASS

# owner head 40da1a69 snapshot
git -C repo worktree add --detach C:\dgps4-a8\work\a8_fix12_owner40 40da1a69ff747ada78e5dd89283cf4ba66cf17f0
cmake -S C:\dgps4-a8\work\a8_fix12_owner40 -B C:\dgps4-a8\work\build_a8_owner40 -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build C:\dgps4-a8\work\build_a8_owner40 -j 8        # 669/669 targets, OK
ctest --test-dir C:\dgps4-a8\work\build_a8_owner40 -C Release --output-on-failure -j 8
#   97% tests passed, 6 tests failed out of 204; rc=8
```

- `git -C repo ls-remote --heads origin agent-20/fix12` confirmed owner head
  moved to `40da1a69`; slice refs checked with `git ls-remote` (only
  `agent-33/fix12e` present at check time; `agent-25/fix12a`,
  `agent-13/fix12b`, `agent-22/fix12c`, `agent-60/fix12d` not yet on origin).
- Exact evidence JSON with hashes/counts/commands:
  `reports/evidence/fix12/agent-8/summary.json`.
- No console/live-capture verification attempted; those remain
  BLOCKED/PENDING.

## Handoff / Next steps

1. **Owner a20:** integrate `agent-42/help-fix12` @ `81db44d7` (or the same
   slices) onto current owner head `40da1a69`+, keeping all newer owner merges
   and the owner-only a57 event-ID test/audit files; then regenerate
   trace/golden/p20 pins **once** on the final tree and fix the stale
   `tests/playthrough/test_playthrough.cpp:146` comment (currently 576 vs
   actual 597) plus the remaining 576/32/748/746 assertions shown above.
2. **Slice owners a25/a13/a22/a60/a33:** push done branches and
   `reports/tasks/fix12a.md`..`fix12e.md`; at snapshot only `fix12e` branch and
   report were present.
3. **Final closure gate:** add `reports/tasks/fix12.md` with the F1-F8/P03-C
   FIXED/OPEN/BLOCKED table, evidence links, and explicit residual blockers
   (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, PS4 hardware
   0/12); attach fresh final-head build/ctest/par03/p20/trace/playthrough
   evidence; then send the final commit SHA to agent-8 for an independent
   re-audit (build, ctest 201/201, parity suite, p20 trace/golden, stale-pin
   scan, report/table consistency).
