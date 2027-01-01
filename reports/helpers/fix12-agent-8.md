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

---

# Round 2 (2027-01-01 ~10:25-10:50Z) - fresh verification of owner head `f6a226f7` + original-vs-port story/audio/video/save-load parity (P93-35 / P95-29)

## Summary

Second helper round on `fix12`: independently re-built and re-tested the current
owner head `origin/agent-20/fix12` @
`f6a226f79b36752053781daa6dfc04982862a1cf`, and ran concrete original-vs-port
checks for my assigned story/audio/video/save-load parity rows (P93-35 / P95-29)
using a fresh original cache (`python bin\ps4-fetch.py ensure`,
`C:\dgps4-cache\original`, original exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B).

Measured on this RDP (fresh worktree `work\a8_fix12_ownerf6`, fresh build
`work\build_a8_ownerf6`, MinGW g++ 14.2.0 / CMake 3.31.6 / Ninja Release):

- **Build OK** (123 test/tool executables linked).
- **ctest 198/204 passed, 6 failed (rc=8)** - the 6 failures are *all* stale
  r15/p20 pins: `gameplay.session_controller`,
  `dg_ps4_runtime_real_flow_tests`, `dg_ps4_runtime_engine_tests`,
  `dg_fix12_agent51_overkill_bridge_tests`, `dg_playthrough_tests`,
  `dg_playthrough_cli`. Fresh binaries actually produce **r15 = 598 entries /
  153 ticks / hash `c187ff5fc44a2794`** (37580 B, sha256
  `2791dec3a3edcf854ee04bccd9aeecc5eaca9dc3e6d97d5486ee05b2df0a3766`; seed 12345:
  598 / `607f895985e17c6e`) and **p20 = 770 records / 768 body / 106429 B /
  sha256 `bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`**,
  generated byte-identically by two fresh runs.
- **Story/audio/video/save-load test set: 53/53 ctest tests PASS** (audio, PS4
  audio, save/save_bcs + ps4sim, all `story.*`, `dg_story_tests`,
  `gameplay.story_event_bridge`, `event_runtime.*`, `event_bcs_state`,
  `text_runtime`, `dg_avsync_tests`, `dg_host_av_tests`, `dg_persistence_tests`,
  video host/PS4/presenter tests); Python story/save suite **116 tests OK**;
  full parity suite **378 tests OK (skipped=4)**.
- **Original-vs-port AV cue verification on the real original exe: PASS** -
  `tools/gameplay/verify_av_cues_exe.py --exe C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`:
  `commands: 42/42 passed; checks: 386 total, 0 failed; ctor fields verified:
  130; RESULT: PASS`; exe sha256 matches the generator pin.
- **Original movie payloads vs prepared manifest: 85/85 match** (sha256+bytes
  of every original mp4 in `work\orig_movies` equals
  `analysis/video/prepared_movies_manifest.json` `input`; 18/18 `copy` outputs
  byte-identical to the original input; `pack_digest_sha256 =
  0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d`).
- **Save format recovery:** `validate_save_format.py` OK (20 vectors, 11/11
  pinned spec hashes, analysis sha256 `e17cac06...`); `test_bcs_save_codec.py`
  73 tests OK; p20 save/load digests unchanged (`GameData.sav` 4623 B
  `7d65aa32...`, `SystemData.sav` 1869 B `d007c2b8...`, `GameUserSettings.ini`
  464 B `e57b3c0a...`).
- **p20 story/AV diff vs committed trace:** exactly **+1 novel event**
  (`script_command HideCoinUI`, seq 369, tick 2590, state `BustBartender`)
  from the decoded `CS_EVENT_010_00` HideCoinUI occurrence; **audio 13 / video
  2 / save 8 records unchanged**. Original decoded `CS_Battle_GameOver` has 19
  execution-order commands / 20 exports (`story_bundle.json` sha256
  `07185bc0...` unchanged).
- **Closure is NOT ready at snapshot:** `reports/tasks/fix12.md` absent; done
  refs only `done/fix12c` and `done/fix12e`; `agent-13/fix12b` branch appeared
  during the run (`40c8da8b`) but no `done/fix12b`, no `done/fix12a`, no
  `done/fix12d` (`agent-60/fix12d` is `78cc11b1`); owner head `f6a226f7` has
  not merged fix12a/b/d or regenerated the pins.

## Findings (open on owner head `f6a226f7`)

1. **F5 GameOver OnFailed still unfixed** (`src/gameplay/main_game_session.cpp:2694`):
   `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done);`
   passes `on_complete=on_done`, `on_aborted=on_done`, and leaves `on_failed`
   empty. `StoryScriptRunner` (`src/gameplay/story_script_runner.cpp:272`)
   therefore routes a missing/faulted `CS_Battle_GameOver` to `on_aborted`,
   recording `script_aborted` instead of `script_failed` (see
   `SessionContext::abort`/`fail` at `main_game_session.cpp:817-848`). Original
   `GA_MainGameState_GameOver` Kismet has distinct `OnFailed @384/407` (489
   falls through `@508`) sharing completion block `@508`
   (`reports/helpers/fix12-agent-18.md:57-64`; `fix12-agent-13.md:20-25`). No
   `fix12_f5_gameover_script_failure_runs_shared_completion_once` test exists
   on head. Fix: pass `on_done` as the 6th (`on_failed`) argument and add the
   a21 test (a21 `029976d6` / a45 reported the same defect).
2. **Pins not regenerated on head:** `analysis/gameplay/r15_full_round_trace.txt`
   and `analysis/parity/p20_full_playthrough.trace.jsonl` + `p20_trace_golden.json`
   are still the old `597 / a6ce4727d645f155` and `769 / 106311 B / f1d10cba...`
   values while the merged source produces `598 / c187ff5fc44a2794` and
   `770 / 106429 B / bedc572f...`. `tools/parity/fix12_pin_consistency_audit.py`
   reports `verdict: FAIL`: **39 registered pin mismatches**, **5 advisory
   reference-flow pins stale**, **10 legacy literals outside refreshed files**;
   `tests/parity/test_p20_agent21_reference_flow.py` errors with oracle
   assertions failed (2) (`bar_round` 598/`c187...` vs stale 597/`a6ce...`);
   `p20_agent47_scoring_flow_audit.py` on fresh trace is 77/79 (2 stale-pin
   failures); `docs/parity_playthrough.md` still documents 769/`f1d10cba`/
   `a6ce4727d645f155` and needs refreshing with the trace/golden.
3. **Owner-to-helper sync note:** `origin/agent-20/fix12` was still
   `f6a226f7` throughout the snapshot; if owner advances again, repeat the
   pin audit + ctest before marking `done`.

## Changes

- No source/pin edits (independent verification helper; no competing final
  tree). Added evidence bundle `reports/evidence/fix12/agent-8/round2/`:
  `summary.json`, `ctest_owner_f6.txt`, `pin_audit_owner_f6.{txt,json}`,
  `parity_owner_f6_note.txt`, `python_story_save_suite.txt`,
  `p20_fresh_run.txt`, `p20_committed_validate.txt`, `p20_trace_diff.txt`,
  `p20_agent47_audit_fresh.txt`, `p20_agent21_reference_flow.txt`,
  `original_exe.txt`, `av_cue_exe_verify.txt`, `av_cue_exe_verify_a8.json`,
  `original_movies_manifest_check.txt`, `save_format_validate.txt`,
  `derived_inputs_hashes.txt`, `f5_gameover_onfailed_owner_f6.txt`,
  `origin_refs_snapshot.txt`.
- Appended this Round 2 section to `reports/helpers/fix12-agent-8.md`.

## Verification

```powershell
# fresh worktree + build of owner head f6a226f7
git -C repo worktree add --detach C:\dgps4-a8\work\a8_fix12_ownerf6 f6a226f79b36752053781daa6dfc04982862a1cf
cmake -S work\a8_fix12_ownerf6 -B work\build_a8_ownerf6 -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build work\build_a8_ownerf6 -j 8                         # OK, 123 exes
ctest --test-dir work\build_a8_ownerf6 -C Release --output-on-failure -j 8
#   97% tests passed, 6 tests failed out of 204 (all stale pins), rc=8
ctest --test-dir work\build_a8_ownerf6 -C Release -R "dg_audio|dg_ps4_audio|dg_save|story.|dg_story|ps4_video_presenter|dg_video|dg_ps4_video|vertical_slice_cli_null_audio|gameplay.story_event_bridge|event_runtime.|event_bcs_state|text_runtime|dg_avsync|dg_host_av|dg_persistence"
#   100% tests passed, 0 failed out of 53
python -m unittest discover -s tests\parity -p "test_*.py"        # Ran 378 tests OK (skipped=4)
python -m unittest tests.gameplay.test_eventscript_vm_recovered tests.gameplay.test_eventscript_recovered_conformance tests.gameplay.test_eventscript_handler_contract tests.gameplay.test_bcs_save_codec   # Ran 116 tests OK

# fresh p20 (x2) + validation
work\build_a8_ownerf6\bin\dg_playthrough.exe --repo-root work\a8_fix12_ownerf6 --out work\a8_f6_run1 --trace work\a8_f6_run1\trace.jsonl --summary work\a8_f6_run1\summary.json
work\build_a8_ownerf6\bin\dg_playthrough.exe --repo-root work\a8_fix12_ownerf6 --out work\a8_f6_run2 --trace work\a8_f6_run2\trace.jsonl --summary work\a8_f6_run2\summary.json
# both: ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2
python tools\parity\p20_trace_tool.py validate --trace work\a8_f6_run1\trace.jsonl   # PASS
python tools\parity\p20_trace_tool.py check-golden --trace work\a8_f6_run1\trace.jsonl --golden work\a8_fix12_ownerf6\analysis\parity\p20_trace_golden.json   # FAIL stale golden (769/106311/f1d10cba)
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a8\work\build_a8_ownerf6   # verdict FAIL, 39 mismatches / 5 advisory / 10 legacy
$env:DG_P20_21_BUILD_DIR='C:\dgps4-a8\work\build_a8_ownerf6'; python -m unittest tests.parity.test_p20_agent21_reference_flow   # ERROR oracle assertions (2)
python tools\parity\p20_agent47_scoring_flow_audit.py --trace work\a8_f6_run1\trace.jsonl   # 77/79, 2 stale-pin FAIL

# original-vs-port checks
python bin\ps4-fetch.py ensure                                    # CORE READY C:\dgps4-cache\original (exe 9c657b78..., 151393064 B)
python tools\gameplay\verify_av_cues_exe.py --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --json reports\evidence\fix12\agent-8\round2\av_cue_exe_verify_a8.json
#   commands: 42/42 passed; checks: 386 total, 0 failed; ctor fields verified: 130; RESULT: PASS
python tools\gameplay\validate_save_format.py                    # OK 20 vectors, 11/11 pinned spec hashes
# original movies vs prepared_movies_manifest.json: manifest_videos=85 original_present_ok=85 bad=0 missing=0; copy_count=18 copy_output_equals_original_input=18
```

Console/PS4 hardware and live-original capture remain **BLOCKED/PENDING**
(`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, PS4 hardware
0/12) - not claimed PASS.

## Handoff / Next steps

1. **Owner a20:** (a) regenerate r15 trace + p20 trace/golden and all registered
   pin literals once on the final merged tree via
   `tools/parity/fix12_pin_consistency_audit.py --refresh` and refresh the
   advisory agent-21 reference-flow pins + `docs/parity_playthrough.md`;
   (b) fix F5 GameOver `on_failed` (6th arg `on_done`) and add the a21
   missing/faulted-script test; (c) merge fix12b (`agent-13/fix12b`
   `40c8da8b`) and fix12d (`agent-60/fix12d` `78cc11b1` / a55 integration)
   plus fix12a when pushed, then ensure `done/fix12a`..`done/fix12d` refs
   exist; (d) add `reports/tasks/fix12.md` with the F1-F8 / P03-C
   FIXED/OPEN/BLOCKED table and residual blockers.
2. **Re-audit:** once owner pushes the final head, ping agent-8 for the
   independent re-run (build, ctest 204/204, parity suite, p20
   validate+golden, pin audit PASS, fresh p20 trace determinism, original-game
   AV/save/movie checks).
