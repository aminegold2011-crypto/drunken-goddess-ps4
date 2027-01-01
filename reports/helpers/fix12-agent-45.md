# fix12 — independent helper verification (agent-45)

## Summary

Independent helper verification of the final owner tree
`origin/agent-20/fix12` @ `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44`
(final source tree `5cb71c2865af00360b3314452c4946ae9f127a7a`;
`af2ddd784` only adds `reports/tasks/fix12.md` on top of `5cb71c28`).
I used a detached worktree at `C:\dgps4-a45\work\fix12_a45` and a fresh
out-of-tree Release build at `work\fix12_a45\build` (not the owner's build
directory), against the original shipping exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

**Result: PASS on host/static verification**, with **two real review defects**
found in the carried-over tooling/evidence and **fixed and verified on helper
branch `agent-45/help-fix12`** (`98503b0cc`):

1. `fix12a_agent28_abort_callback_audit.py` was stale on the final tree: it
   expected a 5-arg `GameOver` `run_script` call and failed **44/45** against
   final line 3095 (`on_done` passed as the explicit 6th `on_failed` handler).
   The final code is correct (fresh original-asset Kismet probe confirms
   OnCompleted/OnAborted/OnFailed all converge at `@508`); the audit now accepts
   the legacy 5-arg shape or the 6-arg shared-`on_done` shape, rejects any
   distinct/empty OnFailed handler, passes **45/45** on the final tree, and has
   8 new regression tests (all pass).
2. `tools/gameplay/fix12_lifecycle_probe` was stale on the final merged headers
   and still asserted the pre-fix12a-a34 inverted result order. Compile-only
   shims make it build against the final API; keeping the old assertions gives
   **55/61** (6 ordering failures), while updating those 6 assertions to the
   final/original `RunScriptAsync` order gives **61/61** on `af2ddd784`. The
   owner report's cited `reports/evidence/fix12d/agent-60/probe-a23-lifecycle-v2.json`
   (61/61) was generated on the pre-a34 tree `df3e2406` and is not valid evidence
   for the final merged ordering.

No runtime/source regression was found in the final tree during review
(`SessionContext::run_script` 7th `on_executed` hook ordering,
`StoryScriptRunner` completion/abort/failure routing,
`apply_script_execution_effects`, `GameOverState` shared completion, and the
T29 `enter_ending` removal were cross-checked). I did not change any owner
`src/`, pin, trace, or report file. **Honest limit:** all checks are host/static;
no live original-game runtime capture or PS4 console hardware run was done.
The owner's `B_RUNTIME_CAPTURE`, `B_RETRY_OPTION_BYTES`, `B_BP_BYTECODE`,
`B_SHOW_GROWTH_LEFT` and PS4 hardware 0/12 remain truthfully BLOCKED/PENDING,
not claimed as passes.

## Findings

### F1. Fresh final-tree build and full host suites: PASS

- Clean detached tree `af2ddd784`: fresh CMake/Ninja Release build
  (`CMAKE_BUILD_TYPE=Release`, `CMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`,
  Ninja, 4 jobs) **exit 0**, 673 targets, 570.2 s
  (`core/build.rc` = `BUILD_EXIT=0 ELAPSED_S=570.2`).
- `ctest --test-dir build --output-on-failure -j 4`: **205/205 passed, 0 failed**
  in 26.62 s.
- `build\bin\dg_gameplay_session_tests.exe`: **69/69 tests passed, 0 failed
  checks**.
- `fix12_pin_consistency_audit.py --repo-root . --build-dir build`:
  **verdict=PASS**, 40 pins checked, 0 stale/missing, 3/3 artifacts OK
  (`r15_full_round_trace.txt`, `p20_full_playthrough.trace.jsonl`,
  `p20_trace_golden.json`). Measured pins match the owner report exactly:
  - r15 seed 20261229: 598 entries / 153 ticks / hash `84d8b725fc947348`,
    37,580 B sha256 `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`;
  - r15 seed 12345: 598 entries / 153 ticks / hash `e8295db5d337a882`,
    sha256 `d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`;
  - p20 playthrough: 770 records (768 body), 106,429 B, sha256
    `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`,
    final_tick 2795, deterministic true;
  - session counters: `session_entries=598`, `session_ticks=153`,
    `session_trace_hash=84d8b725fc947348`, `script_executions=56`,
    `script_commands_executed=974`, `script_faults=0`, `audio_cue_records=13`
    (BGM 4 / one-shot 9).
- p20/p20+ validation reproduced: `p20_trace_tool.py validate` PASS (770 recs,
  106,429 B, 12 screens), `check-golden` PASS, `run_parity.py validate` VALID,
  2 fresh `dg_playthrough.exe` runs identical (`a079ce1b...`), determinism
  PASS identical=true, agent-9 host integration PASS checks=10 gaps=[],
  agent-31 2-run acceptance PASS identical traces, agent-35 acceptance audit
  verdict PASS, agent-47 scoring flow 79/79 PASS, AV cue table `--check` OK
  (25,213 B, sha256 `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`).
- Reference flow (agent-21): 818 records, 146,463 B, sha256
  `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`,
  2 deterministic runs, 63/63 oracle checks; evidence JSON 7,960 B sha256
  `00012d1fdae07d327da79cf9060c80b3dc6c37619cb7e9d19f3761b8f4906ec5`.
- par03 boundary audit: 171/171 boundary, 178 checks, 7/7 defect probes fixed
  (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1), open=0, **BOUNDARY_PASS**.
- par03 independent exe audit: **216/216 passed, 0 failed, verdict=PASS**
  (candidate_metadata 17/17, cooked_data 93/93, defect_anchor 4/4,
  exe_identity 5/5, fresh_data_hash 24/24, instruction_anchor 32/32,
  rodata 31/31, source_of_truth 10/10).

### F2. Final tree fixes are independently confirmed by original-exe/static audits: PASS

All run on the final tree with the original exe (outputs in `static/`):

- Core Python parity suite (`python -m unittest discover -s tests\parity -p
  "test_*.py"`, `DG_P20_21_BUILD_DIR=<build>`): **Ran 423 tests in 139.882 s,
  OK (skipped=2), exit 0**. Note: the owner evidence
  `reports/evidence/fix12/agent-20/unittest_parity.txt` records **407 tests,
  OK (skipped=4)**. The final tree has 26 `tests/parity/test_*.py` files and
  loader count is 423; the 407-run is stale/partial evidence (all tests pass in
  both), not a failure, but should not be quoted as a byte-reproducible count
  for `af2ddd784`.
- Static/probe audits all PASS: a57 overkill exe 8/8; a53 MarkFamWon polarity
  exe 36/36; a52 polarity bridge 42/42; a56 restart 26/26; a49 ending fade
  22/22; a22 retry probe PASS (u16 10/10, Capstone 5.0.7 ranges thunk/impl/
  ChallengeCheck/ShippingDemoFlag); condition default 11/11 offline + 7/7 exe;
  script command spec 81/81 + 7/7 exe; f5 evidence audit **154/154**; a57 event
  ID audit 7/7; a57 overkill branch 17/17; a6 coin-flow order 93/93; a36 p16
  corpus anchors status pass; a40 retry writers offline PASS and live-exe
  CHECK PASS (named_entries 7/7, byte_anchors 115/115, call_checks 19/19,
  pdata_chunks 9/9, xrefs 10/10, writer_scan CHECKED 10/10; canonical probe
  sha256 `bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`);
  a43 cpp/exe scoring conformance `probe_summary MATCH 197`,
  `cpp_vs_exe MATCH 193/198` vectors with only 5 non-contractual
  `add_coin_helper` early-out rax residuals; a54 BustPlayer CFG witnesses 27/27
  invariants 20/20 digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`;
  a6 retry state probe 17/17 call checks, 2/2 jumps, 23/23 model cases,
  bundle_commands_ok true; a9 save/load audit 26/26; a19 result-command audit
  7 checks, 0 mismatches (trace hash `84d8b725fc947348`); a47 original Kismet
  digest 22/22 PASS; a22c retry witness ledger verdict PASS (base rows 64,
  counts new=49 continue=4 empty=11; C++ witness line checked=True).

### F3. Defect D1 (FIXED on helper branch): stale a28 GameOver audit

- Committed `tools/gameplay/fix12a_agent28_abort_callback_audit.py` on
  `af2ddd784` returns **44/45, rc=1** and fails only
  `gameover_callbacks_shared_completion`:
  `complete=on_done aborted=on_done (Kismet all callbacks -> @508)`
  (`tool_reviews/a28_orig_final_44of45.txt`).
- Cause: final `src/gameplay/main_game_session.cpp:3095` passes the explicit
  6-arg shared handler
  `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done, on_done);`
  while the audit still required `len(a)==5`. The carried owner/fix12a
  evidence `reports/evidence/fix12a/agent-25/a28_abort_audit.json` claiming
  45/45 was produced on an earlier tree and is not reproducible on the final
  tree.
- Fresh original-asset probe (`tools/gameplay/state_probe`, built with .NET
  11.0.101 / CUE4Parse, `loaded=1 failed=0` for
  `Bacchus/Gameplay/MainGame/State/GA_MainGameState_GameOver.uasset`): raw
  probe JSON 32,761 B sha256
  `a83051a00aaa78a60daba3a29ca50e59375f9e605d0715ea65e6bbf4a7bbc06f`;
  committed LF-normalized copy `static/state_probe_gameover_a45.json` 32,315 B
  sha256 `620c9ba81259ac2a9f6d799a4511eb5f360d1846fa345bda0dfa31cc6d419bb2`.
  The probe independently shows: `K2_ActivateAbility` entry 775 -> `@760` -> `@10` ->
  `@108 RunScriptAsync(CS_Battle_GameOver)`; binds OnStarted `@192`,
  OnCompleted `@256`, OnAborted `@320`, OnFailed `@384`; `@484` exits to
  `@780`; **OnFailed entry 489 falls through `@508`; OnAborted entry 688 ->
  `@707 Jump CodeOffset=508`; OnCompleted entry 712 -> `@731 Jump
  CodeOffset=508`; OnStarted entry 736 -> `@755 Jump CodeOffset=780` (no-op)**;
  `@508` creates `WB_GameOver_C`, `@561 SetupChallengeGameOver`, `@603
  bPlayFadeIn=false`, `@636 AddToPlayerScreen(0)`. Passing `on_done` for all
  three callback slots matches original Kismet.
- Fix: `gameover_callbacks_shared_completion_ok(args)` accepts 5-arg legacy
  (implicit empty OnFailed falls back to OnAborted) or 6-arg with
  `args[5] == "on_done"`, and rejects wrong arity/completion/aborted/other
  OnFailed. Result on final tree: **45/45, rc=0**. Negative controls:
  `nc1_distinct` (OnFailed=`on_script_aborted`) fails 44/45 rc=1;
  `nc2_fivearg` legacy 5-arg passes 45/45 rc=0; `nc3_emptyfailed`
  (OnFailed=`[]() {}`) fails 44/45 rc=1. New
  `tests/parity/test_fix12a_agent28_abort_callback_audit.py`: **8/8 tests
  pass** (unit test output in `tool_reviews/unittest_a28_tool.txt`).

### F4. Defect D2 (FIXED on helper branch): stale a23 lifecycle probe/evidence

- Original committed probe does not compile against `af2ddd784` headers:
  `ProgressSnapshot` has no `initial_lp` (line 348; removed by fix12c a48),
  `MainGameSession::enter_ending` removed (line 398; fix12d a60 T29 removal),
  and `RecordingPresentation` is abstract because
  `PresentationService::pop_coin_ui` is pure virtual at
  `main_game_session.h:521` (`tool_reviews/a23_original_compilefail.txt`).
- With compile-compatibility shims only and old assertions, it builds and runs
  **55/61** (`tool_reviews/a23_old_assertions_55of61.txt/.json`), failing 6
  checks that assert the **pre-a34** ordering:
  `BustBoth` `restart_after_script`, `draw_award_once_after_completion`
  (actual `script_completed_idx=11 restart_idx=9`, `victory_idx=5`), and both
  `BustBartender` scenarios' `result_award_once_after_completion` +
  `result_commands_after_script_completion` (actual `completed_idx=16/15
  addcoin_idx=7` vs old assert `addcoin_idx > completed_idx`).
- Owner report F3/F7 cites `reports/evidence/fix12d/agent-60/probe-a23-lifecycle-v2.json`
  as 61/61. That JSON has pre-a34 actuals (`script_completed_idx=4
  restart_idx=10`, `victory_idx=9 completed_idx=7`) and belongs to tree
  `df3e2406`, not the final tree. The final tree's `SessionContext::run_script`
  calls the 7th `on_executed` hook in `finish` **before** recording
  `script_completed`, and calls `on_complete` after; decoded result commands/
  awards therefore execute inside the script body before `script_completed`,
  while OnCompleted drives the Start transition/BustBartender continuation
  after `script_completed` — this matches original `RunScriptAsync` semantics
  (fix12a a34 / a46 finding C).
- Fix: added optional compile shims (`FIX12_PROBE_HAS_POP_COIN_UI`,
  `FIX12_PROBE_HAS_INITIAL_LP`, `FIX12_PROBE_HAS_ENTER_ENDING`) in `.cpp` and
  `run_probe.ps1`; updated the 6 assertions (and README) to assert decoded
  commands/award inside the script before `script_completed`, and OnCompleted
  transition/continuation after `script_completed`. Fresh run on `af2ddd784`:
  **61/61 PASS** (8/8 f5_gameover, 6/6 f7_ending_01, 11/11 BustBoth,
  18/18 BustBartender, 18/18 FamAlreadyWon), JSON 32,583 B sha256
  `7c6209c42ad2c9053c5526108db140cf9cb3e0a74e61c97b4bbdfe19d0d921e4`.
  This is a probe/evidence correction only, not a source code change.

### F5. Original 5-asset Kismet digest probe reproduced: PASS

Built `tools/gameplay/state_probe` fresh with .NET 11.0.101, ran against the
original paks for the five assets (`BustBoth`, `BustBartender`,
`CS_EVENT_010_00`, `CS_Battle_Win`, `CS_Battle_Draw`): `loaded=5 failed=0`,
raw probe output 541,462 B sha256
`8f53290c025558b668f1f49caf4f09140d47edbb3c6d33f974a725201bfb608f` (raw
541 KB probe not committed; summary in `static/state_probe_a45.txt`);
`fix12a_agent47_original_kismet_probe.py` digest **22/22 PASS** (output
`static/a47_kismet_probe_digest.json` and `.txt`). The first
attempt without `.uasset` suffix loaded 0/5 (path spelling in my invocation);
rerun with `.uasset` is the recorded result.

## Changes

All helper changes are on branch `agent-45/help-fix12` (commit `98503b0cc` for
tool fixes; report/evidence commit follows). No owner tree files were modified.
The branch's prior helper rounds (last round 4 verified owner `f6a226f7`) and
their evidence under `reports/evidence/fix12/agent-45/r4/` plus top-level files
are retained; the prior report is archived verbatim at
`reports/evidence/fix12/agent-45/prior-rounds/fix12-agent-45-r4.md`.

- `tools/gameplay/fix12a_agent28_abort_callback_audit.py` — added
  `gameover_callbacks_shared_completion_ok()` contract predicate (5-arg legacy
  or 6-arg shared `on_done`; rejects distinct/empty OnFailed), updated check
  message/docstring.
- `tests/parity/test_fix12a_agent28_abort_callback_audit.py` — new 8-test
  regression suite covering final 6-arg pass, legacy 5-arg, distinct/empty
  OnFailed rejection, wrong completion/aborted/arity, and parser shape.
- `tools/gameplay/fix12_lifecycle_probe/fix12_lifecycle_probe.cpp` — added
  compile-compatibility shims for `pop_coin_ui`/`initial_lp`/`enter_ending`;
  updated the 6 result-order checks to final-tree semantics; no probe checks
  removed (still 61).
- `tools/gameplay/fix12_lifecycle_probe/run_probe.ps1` — detects the three
  optional interface features from candidate headers, passes them as macros,
  prints signature/sink status; links only against candidate build libraries.
- `tools/gameplay/fix12_lifecycle_probe/README.md` — documents shims, final
  ordering, and final 61/61 expectation; replaces stale pre-fix paragraph.
- `reports/evidence/fix12/agent-45/` — this round's fresh evidence: `core/`
  (build, ctest, session tests, pin audit, par03, p20/reference flow, unittest),
  `tool_reviews/` (a28 before/after/negative controls/unit tests, a23 compile
  failure/old 55-of-61/fixed 61-of-61), `static/` (all static audit outputs,
  GameOver probe output/analysis and 5-asset digest results),
  `SHA256SUMS.txt` (93 files, 1.36 MB total
  with manifest). Prior rounds' top-level evidence and `r4/` are retained
  unchanged alongside these directories.
- `reports/helpers/fix12-agent-45.md` — this report.

No changes to `src/`, `analysis/`, `docs/`, or owner reports/pins.

## Verification

Commands run from `C:\dgps4-a45\work\fix12_a45` unless noted; toolchain:
Windows RDP `C:\dgps4-a45`, MinGW g++ 14.2.0 (`C:/mingw64/bin/g++.exe`), CMake
3.31.6, Ninja, Python 3.12.10 (`capstone 5.0.7`, `pefile 2024.8.26`,
`unicorn 2.1.4`), .NET SDK 11.0.101.

| Check | Command | Result |
| --- | --- | --- |
| tree under review | `git -C work\fix12_a45 rev-parse HEAD` + `git status --porcelain` | `af2ddd78458ae...` (`5cb71c28` source tree), clean |
| fresh Release build | `cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe` then `cmake --build build -- -j 4` | exit 0, 673 targets, 570.2 s |
| full ctest | `ctest --test-dir build --output-on-failure -j 4` | **205/205 passed**, 26.62 s |
| session tests | `build\bin\dg_gameplay_session_tests.exe` | **69/69 passed, 0 failed** |
| pin audit | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir build --json-out ...` | **PASS**, 40 pins, 0 stale/missing, 3/3 artifacts OK |
| par03 boundary | `python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness build\bin\dg_p16_agent5_scoring_conformance.exe --out ...` | 171/171 boundary, 178 checks, 7/7 defect, **BOUNDARY_PASS** |
| par03 exe | `python tools\parity\par03_independent_exe_audit.py --exe <orig exe> --candidate-root . --data-dir analysis\gameplay\extracted\data --out ...` | **216/216 PASS** |
| p20 validate/golden/parity/determinism | `p20_trace_tool.py validate` / `check-golden`; `run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl`; `dg_playthrough.exe` x2; `p20_trace_tool.py determinism` | PASS, sha `a079ce1b...`, 770 recs, deterministic true |
| p20 acceptance/host/scoring | `p20_agent9_host_integration_check.py`, `p20_agent31_acceptance.py run --runs 2`, `p20_agent35_acceptance_audit.py`, `p20_agent47_scoring_flow_audit.py` | PASS 10 checks, PASS identical, verdict PASS, 79/79 PASS |
| reference flow | `p20_agent21_reference_flow\run_reference_flow.py ... --runs 2` | 818 recs, 146,463 B, sha `e11f4bbe...`, 63/63, deterministic |
| AV cue table | `python tools\parity\p20_build_av_cue_table.py --check` | OK, sha `5c38fa85...`, 25,213 B |
| parity unittest | `$env:DG_P20_21_BUILD_DIR=<build>; python -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 423 tests in 139.882 s, OK (skipped=2)**, exit 0 |
| static audits | ran each `tools/parity/fix12*.py`, `tools/gameplay/fix12_f5_evidence_audit.py` and `tools/gameplay/state_probe` against the original exe/probes; outputs under `static/` | all PASS (see Finding F2 for every count/hash) |
| a28 original audit | `python tools\parity\...\fix12a_agent28_abort_callback_audit.py` on final tree copy | **44/45, rc=1** (stale contract) |
| a28 fixed audit + tests | fixed copy in final-tree harness; `python -m unittest tests.parity.test_fix12a_agent28_abort_callback_audit -v` | **45/45 rc=0**; **8/8 tests OK**; negative controls rc=1/0/1 |
| a23 original probe | `run_probe.ps1` from final-tree copy | compile error (`initial_lp`, `enter_ending`, abstract `pop_coin_ui`) |
| a23 old assertions w/ shims | same probe with compile shims only | **55/61** (6 pre-a34 ordering failures) |
| a23 fixed probe | `powershell -NoProfile -ExecutionPolicy Bypass -File C:\dgps4-a45\repo\tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir C:\dgps4-a45\work\fix12_a45\build -CandidateRoot C:\dgps4-a45\work\fix12_a45 -OutJson ...` | **61/61 PASS**, JSON sha `7c6209c4...` |
| original Kismet probes | `dotnet build tools\gameplay\state_probe\StateProbe.csproj -c Release`; `dotnet run --project tools\gameplay\state_probe -c Release --no-build -- --out ... --assets "<5 assets>.uasset"` and GameOver probe | 5/5 loaded + 22/22 digest PASS; GameOver 1/1 loaded, callbacks all `@508` / OnStarted no-op |

Reproduction notes:
- The owner tree's final verification outputs are in
  `work\fix12_a45\reports\evidence\fix12\agent-20\`; my independent outputs
  are in `repo\reports\evidence\fix12\agent-45\` with hashes in
  `SHA256SUMS.txt`.
- The `git diff --stat 7e1e29a8..af2ddd784 -- src tests tools analysis docs`
  shows only 3 analysis files changed by the final merge; `5cb71c28` is the
  source tree and `af2ddd784` adds only the owner report. My fresh tests were
  run against `af2ddd784` in a clean detached worktree.
- No original game file was committed; all probe JSONs in evidence are derived
  metadata, not raw assets.

## Handoff / Next steps

- **Owner a20 / integrator:** review and merge helper commit(s) on
  `agent-45/help-fix12` if the a28 audit and a23 probe fixes are wanted on
  `agent-20/fix12`; the final owner tree itself still has the stale a28 tool,
  stale a23 tool/evidence, and stale a60 61/61 citation until integrated.
  Before requesting `done`/merge, append this helper response to
  `reports/tasks/fix12.md` and update the owner evidence notes so F3/F7 cite
  the fresh fixed-tree 61/61 JSON
  (`reports/evidence/fix12/agent-45/tool_reviews/a23_fixed_61of61.json`) rather
  than the pre-a34 `reports/evidence/fix12d/agent-60/probe-a23-lifecycle-v2.json`.
  Also refresh/annotate `reports/evidence/fix12/agent-20/unittest_parity.txt`
  (owner 407/skipped=4 vs final-tree 423/skipped=2; exit 0).
- **Host verification closure:** all in-scope host/static checks reproduce
  green on `af2ddd784`; no source patch is required by this helper for F1-F8 /
  P03-C host behavior. The only changes needed are tooling/evidence accuracy,
  delivered here.
- **Hardware/live-capture follow-up (unchanged, BLOCKED):** live original-game
  or PS4 console runtime capture for `B_RUNTIME_CAPTURE`,
  `B_RETRY_OPTION_BYTES`, `B_BP_BYTECODE`, `B_SHOW_GROWTH_LEFT`, and PS4
  hardware 0/12 remains PENDING; do not mark console acceptance from these
  host results.
