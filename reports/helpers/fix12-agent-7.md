# fix12 helper agent-7 — independent verification of final integrated tree `e4803e4d`

## Summary

- **Verdict: PASS — no blocking defect found; recommend integrator merge of
  `origin/agent-20/fix12` @ `e4803e4d575538a8bf11ecc4c0193ae2850bd9c5`.** Verified
  independently on a fresh detached worktree (`work\wt_a7_fix12`) and fresh
  Release Ninja build (`work\build_a7_fix12`, 675 targets, `BUILD_RC=0`) against
  the original shipping executable
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  (151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
- All post-`af2ddd78` fixes previously flagged by helper review are present in
  the final source and independently reproduce on `e4803e4d`: a16 player-busted
  `IsFamOverkill` gate, a2 per-launch endings delta, a14 persist-failure
  truthfulness + int32 ending tokens, a49 retry branch gating, a28 6-arg abort
  audit, a37 decoded growth-widget consumer, pin registry 54 pins, docs count
  refresh (770/768/596), duplicate-test guard, corrected `fix12b` report.
- Source content is unchanged since `168120a5`: `git diff --name-only 168120a5
  e4803e4d` touches only `analysis/parity/p20_agent31_full_run_acceptance.json`,
  `analysis/parity/p20_agent35_acceptance_audit.json`,
  `analysis/parity/p20_agent9_host_integration.json`,
  `reports/evidence/fix12/agent-20/*` and `reports/tasks/fix12.md` — no
  `src/`, `tests/`, `tools/` or `docs/` changes.
- **One pre-existing cross-branch residual flagged (not introduced by fix12;
  also fails on `origin/main` @ `19ab3e97`):** `python
  tools/assets/compile_story.py --check` exits `1` because the committed
  `story_bundle.json` pins the CRLF sha256 (`553d6405...`) of
  `event_command_schema.json`, while git materializes that schema as LF
  (`d53eb1ef...`). The EOL-tolerant fix exists at `origin/agent-8/help-p93` @
  `4dbe1b6f` (not merged into `fix12` or `main`). Recommend integrating it (or
  regenerating the bundle/index/schema pins consistently) before any packaging
  claim that `compile_story.py --check` is clean. Runtime bundle loading is
  unaffected (ctest/story tests pass; `src/story/src/bundle.cpp` enforces the
  embedded `553d6405` value).
- Residual original-runtime blockers remain truthfully BLOCKED as the owner
  states: `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, PS4
  hardware verification 0/12. No hardware PASS is claimed.
- Minor report nit: the owner report says a37 audit `59/59`; on the final tree
  the audit reports **60/60** when `--harness` is passed (it was 59 without the
  harness check). Our independent run with `--harness` returned 60/60 PASS.

## Findings

1. **a16 — `IsFamOverkill` player-busted gate (FIXED, verified).**
   `src/gameplay/scoring.cpp` now feeds
   `status_obj["byte_0x120"] = input.player_busted ? 1 : 0` into recovered
   `is_fam_overkill` (and into `evaluate_overkill`); `main_game_session.cpp`
   resolves `player_busted = is_bust_outcome(player_app.outcome)` before
   `evaluate_overkill` and publishes `ctx.last_player_busted`;
   `evaluate_session_victory_coin` propagates `ctx.last_player_busted` into
   `VictoryCoinInput::player_busted`; `apply_fam_overkill` and
   `RuntimeGameplayService::apply_battle_overkill` take `player_busted`.
   Independent Capstone 5.0.7 disassembly of the original exe confirms
   `IsFamOverkill 0x144df26b0` loads `[rdx+0x120]` and compares it against `0`
   (`0x144df273c`/`0x144df2763`), and `CalcVictoryCoinReward 0x144ded2b0` calls
   `0x144df26b0` at `0x144ded350`. Independent audit: **40/40 PASS**.
2. **a49 — retry branch progress gating (FIXED, verified).**
   `RetrySaveState::reset_progress_for_new_game` models the Challenge tail,
   Blocked guard and PendingToken1b0 / ConsumedContinue / RestoredLastBattle
   early returns; `apply_retry_save_state` + `handle_wb_gameover_navigation`
   only rebuild progress (`MemoryProgressService::reset_progress_for_new_game`)
   on `ClearedToNewGame` or successful `Challenge`, and the Challenge tail calls
   `mark_fam_won()` matching the original `0x144e0ea8a`
   `mov byte ptr [rax+0x1b8], 1`. Independent disassembly confirms
   `0x144e10711 cmp byte [rdi+0x3f0],1`, tail-jump `0x144e10727 -> 0x144e0e970`,
   guard checks at `0x144e1072c`/`0x144e10739`, pending-token block at
   `0x144e10746`, rebuild block `0x144e10ca9` referenced from `0x144e10859`, and
   `GetRetryOpenLevelOptions 0x144e65a70` reading `+0x1b5/+0x1b7/+0x1d4`.
   Independent audit: **72/72 PASS**.
3. **a2 — per-launch endings delta (FIXED, verified).**
   `runtime_engine.cpp` snapshots `event_router->runtime_save()->new_endings_recorded()`
   before routing the launch's script events and reports
   `new_endings_recorded() - endings_recorded_before` as
   `status.gameplay_endings_recorded` (fallback raw routed count only when no
   runtime save is bound). This prevents a lifetime counter leak across
   retry/new-round launches in the same process.
4. **a14 — persist failure truthfulness + int32 ending tokens (FIXED, verified).**
   A failed `search_runtime->persist()` now sets
   `status.gameplay_progress_written_back = false` and fails `launch_gameplay`
   with the save error (`profile persist failed`); only a successful save
   publishes `gameplay_persisted_*`. `parse_int32_token` in
   `search_runtime.cpp` accepts the full int32 range (`-2147483648..2147483647`)
   for `AchievedEndingIDs` import/export/dedupe, consistent with the saved
   progress bridge; independent disassembly confirms `AchieveEnding
   0x144e051a0` operates on the `+0x168` int32 array. Test
   `test_fix12_agent9_saved_progress_bridge` persist-fail branch passes in
   ctest (206/206).
5. **a37 — decoded growth-widget command consumer (FIXED, verified).**
   New `src/gameplay/growth_widget_state.h` models a fresh `WB_GameOver_C` per
   decoded command: `ShowGrowthScreen` (`is_level_up_only=0`,
   override=`retry_text_key`/`SYS_05BTN_END_020`, hidden=0),
   `ShowGrowthScreenLeftOnly` (`is_level_up_only=0`, empty override, hidden=1),
   `ShowLevelUp` (`is_level_up_only=1`, empty override, hidden=0); retry text
   resolution delegates to recovered `ResolveRetryButtonText`
   (hidden -> empty, non-empty override -> override, else
   `SYS_05BTN_TTL_000`). Wired into both `RuntimePresentationService`
   (`event_router.cpp`) and `SessionContext::apply_script_execution_effects`
   (`main_game_session.cpp`), exposed on `RuntimeEngineStatus`
   (`gameplay_growth_*`), and `ctx.growth_is_level_up_only` is intentionally not
   written. Tests execute the real decoded bundle: 8 `ShowGrowthScreen`, 2
   `ShowGrowthScreenLeftOnly`, 3 `ShowLevelUp` scripts, all 8 growth-screen
   payloads carry `retry_text_key=SYS_05BTN_END_020`. Independent Capstone
   disassembly confirms every cited address in the original exe:
   `ShowGrowthScreen 0x144d86f30` calls `SetLevelUpOnly 0x144e65f50` (edx=0)
   and `SetRetryText 0x144e65f60`; LeftOnly slot `0x144d872c0` writes the hide
   byte `[reg+0x340]`; `ShowLevelUp 0x144d890b0` sets `dl=1` at `0x144d89288`
   then calls `SetLevelUpOnly` at `0x144d89294`; `ResolveRetryButtonText
   0x144e65ec0` does `cmp byte [rcx+0x340],0` -> `FText::GetEmpty`,
   `lea rdi,[rcx+0x330]` -> `FText::IsEmpty` -> `cmovne` override/default.
   Audit **60/60 PASS** (harness `4/4` tests); growth harness `4/4` PASS.
6. **Pins / docs / duplicate guard (verified).** Pin consistency: **54 pins
   checked, 0 stale/missing, 3 artifacts OK, verdict PASS**. Duplicate guard:
   `files_scanned=144 total_tests=466 distinct_names=466 duplicates=0 RESULT
   PASS`. `docs/parity_playthrough.md` values 770 records / 768 body / 596
   events match an independent count of the committed trace (1 header + 1
   summary + 768 body; `event` kind = 596).
7. **Cross-branch residual — `compile_story.py --check` rc=1 (pre-existing).**
   On `e4803e4d` and on `origin/main` @ `19ab3e97`, check reports
   `story_bundle.json` expected `1292aaaa...` got `07185bc0...` (same 3,475,630
   B) and `story_index.json` expected `b90cff5c...` got `b587603b...` (same
   262,850 B). Regenerating the bundle from the tree differs from the committed
   bundle at exactly one JSON path: `/source/command_schema_sha256`
   (committed `553d6405...`, regenerated `d53eb1ef...`). `event_command_schema.json`
   in the worktree is LF (689,679 B, sha256 `d53eb1ef...`); its CRLF re-encoding
   hashes to `553d6405...`, which is what the committed bundle and
   `src/story/src/bundle.cpp kCommandSchemaSha256` pin. This is a known
   main-branch EOL/pin inconsistency, not a fix12 regression. The fix exists on
   `origin/agent-8/help-p93` @ `4dbe1b6f` (accepts an EOL-equivalent schema only
   when regenerated artifacts byte-match committed files) but is not in the
   fix12 branch.
8. **No product defects found in the new code paths** beyond item 7. Reviewed
   the full `af2ddd78..e4803e4d` source diff (main_game_session, scoring,
   search_runtime, saved_progress_bridge, scoring_ui, runtime_engine,
   event_runtime, growth_widget_state) and confirmed the `168120a5..e4803e4d`
   diff is evidence/report-only.

## Changes

- No product source, test, tool or doc changes were made by agent-7; the tree
  content of the final verification target is exactly `e4803e4d`.
- Added this report (`reports/helpers/fix12-agent-7.md`) and 47 independent
  evidence files under `reports/evidence/fix12/agent-7/` (~379 KB): build
  summary, ctest, session tests, pin audit, par03 boundary + independent exe
  audit, p07 validate, a16/a28/a37/a49/a52/a53/a56/a57/a6/a9/a19/a43/a54 audits,
  lifecycle probe, p20 validate/golden/run1/run2/determinism/a47/a9-host,
  reference flow, AV cue table, parity unittest summary, `compile_story.py`
  check + root-cause analysis, and independent Capstone original-exe probes.
- The previous agent-7 helper artifacts from `9ead433e` (stale report/evidence/
  tool on an older head) are superseded by this report; they remain reachable
  in history as the first parent of the helper merge, and are removed from the
  final tree so no stale evidence is presented as current.

## Verification

Fresh environment: detached worktree `C:\dgps4-a7\work\wt_a7_fix12` @
`e4803e4d`, build `C:\dgps4-a7\work\build_a7_fix12`; toolchain g++ 14.2.0
(MinGW x86_64-posix-seh-rev2), CMake 3.31.6, Ninja 1.13.2, Python 3.12.10;
Capstone 5.0.7 and pefile 2024.8.26 installed for independent exe probes.

| check | command (from worktree unless noted) | independent result |
| --- | --- | --- |
| fresh configure/build | `cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe` then `cmake --build ... -j 8` | **BUILD_RC=0**, 675 targets, Release `bin\` populated |
| full ctest | `ctest --test-dir C:\dgps4-a7\work\build_a7_fix12 --output-on-failure -j 8` | **206/206 passed, 0 failed** (`100% tests passed`), 19.04 s |
| session tests | `build_a7_fix12\bin\dg_gameplay_session_tests.exe` | **71/71 tests passed, 0 failed checks**, exit 0 |
| pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a7\work\build_a7_fix12 --json-out ...` | **PASS, 54 pins checked, 0 stale/missing** |
| duplicate DG tests | `python tools\gameplay\check_duplicate_dg_tests.py --repo-root .` | `files_scanned=144 total_tests=466 distinct_names=466 duplicates=0 RESULT PASS` |
| par03 boundary | `python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness build_a7_fix12\bin\dg_p16_agent5_scoring_conformance.exe --out ...` | **171/171 boundary, 178 checks, 7/7 defect probes fixed, open=0, BOUNDARY_PASS** |
| par03 independent exe | `python tools\parity\par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data --out ...` | **216/216 passed, 0 failed, verdict=PASS** (fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10) |
| p07 scoring validate | `python tools\gameplay\p07_validate.py --exe <orig>` | **OVERALL PASS**: data 5/5, vectors 476/476 (units=30), dossier 30/30, constants 111/111, exe 88/88 + data_checks 14/14 |
| a16 overkill audit | `python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --exe <orig> --repo . --json` | **40/40 checks passed, 0 failed** |
| a28 abort callback audit | `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...` | **45/45 checks passed** |
| a37 growth audit | `python tools\parity\fix12_agent37_growth_widget_audit.py --repo-root . --exe <orig> --harness build_a7_fix12\bin\dg_fix12_agent37_growth_widget_tests.exe --out ...` | **60/60 checks passed, 0 failed** (harness `4/4 tests passed`; 59 checks without `--harness`, explaining owner's 59/59 evidence) |
| a49 retry audit | `python tools\parity\fix12_agent49_retry_branch_progress_audit.py --exe <orig> --repo-root .` | **72/72 checks passed, VERDICT: PASS** |
| a52 polarity bridge | `python tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original --out ...` | **checked=42 passed=42 failed=0 -> PASS** |
| a53 F2 polarity | `python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <orig> --json-out ...` | **checked=36 passed=36 failed=0 -> PASS** |
| a56 restart audit | `python tools\gameplay\fix12a_agent56_restart_audit.py --exe <orig> --repo . --json` | **26/26 checks passed** |
| a57 audits | overkill exe / overkill branch / event id | **8/8 PASS**, **17/17 PASS**, **7/7 PASS** |
| a6 coin flow | `python tools\parity\fix12_agent6_coin_flow_order_audit.py --repo .` | **93/93 checks PASS**, decoded_sha256 `4033434e...` |
| a6 retry probe | `python tools\parity\fix12_agent6_retry_state_probe.py --exe <orig> --out ...` | byte_checks 100/100, call_checks 17/17, jmp_checks 2/2, model_cases 23/23, bundle ok, **VERDICT PASS** |
| a9 save/load bridge | `python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir build_a7_fix12 --work-dir ... --out ...` | **pass=1 checks=26/26 skipped=0 errors=0** |
| a19 result commands | `python tools\parity\fix12a_agent19_result_command_audit.py` | **PASS: 1 run, 7 checks, 0 mismatches** (trace hash `84d8b725fc947348`) |
| a43 C++ vs exe | `python tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness ... --out ... --vectors-out ...` | probe_summary `{'MATCH': 197}`, cpp_vs_exe `{'MATCH': 193}`, 5 documented `register_residuals`, `MISMATCHES:` empty |
| a54 bust player CFG | `python tools\parity\fix12_agent54_bust_player_cfg.py --probe reports\evidence\fix12\agent-54\a54_bustplayer_stateprobe.json --out ... --md ...` | **witnesses=27/27 invariants=20/20 ALL PASS**, digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c` |
| a54 parity tests | `python -m unittest tests.parity.test_fix12_agent54_bust_player_cfg -v` | **Ran 9 tests, OK** |
| p20 trace validate/golden | `python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl`; `check-golden ...` | **PASS**, sha256 `a079ce1b...`, 106,429 B, 770 records; golden sha256 `a079ce1b...` |
| p20 playthrough x2 | `build_a7_fix12\bin\dg_playthrough.exe --repo-root . --out ... --trace <runN> --summary ...` twice | both **ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77**; both match committed trace sha256 |
| p20 determinism | `python tools\parity\p20_trace_tool.py determinism --trace run1 --trace run2 --trace analysis\parity\p20_full_playthrough.trace.jsonl` | **PASS runs=3 identical=true sha256=a079ce1b... bytes=106429 records=770** |
| p20 a47 scoring flow | `python tools\parity\p20_agent47_scoring_flow_audit.py --trace <run1> --json-out ...` | **79/79 checks passed, RESULT: PASS** |
| p20 a9 host integration | `python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe ... --boot-harness-exe ... --work-dir ... --build-dir build_a7_fix12 --out ...` | **PASS checks=10 failed=[] skipped=[] gaps=[]**, trace sha256 `a079ce1b...`, 770 records |
| reference flow | `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir build_a7_fix12 --work-dir ... --output ... --evidence ...` | **records=818 bytes=146463 sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219 runs=2 deterministic=true checks=63 passed** |
| AV cue table | `python tools\parity\p20_build_av_cue_table.py --repo . --check` | **OK** `analysis\parity\p20_av_cue_table.json` sha256 `5c38fa85...` 25,213 B |
| lifecycle probe | `powershell -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir build_a7_fix12 -CandidateRoot . -OutJson ...` | compiles from final tree; **checks=61 passed=61 failed=0** |
| parity python tests | `python -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 410 tests in 110.317s, OK (skipped=4), exit 0** |
| original exe anchors (Capstone) | independent `work\a7_orig_probe.py` + `work\a7_orig_growth_probe.py` on `<orig>` | **6/6 anchor checks + 15/15 growth-widget exe checks PASS** (details in Findings) |
| story compile check | `python tools\assets\compile_story.py --check` | **rc=1 — pre-existing LF/CRLF schema pin mismatch (Finding 7); fails identically on `origin/main` 19ab3e97** |

Evidence bundle: `reports/evidence/fix12/agent-7/` (47 files). Nothing original
or binary was committed; the original exe remains only in
`C:\dgps4-cache\original`.

## Handoff / Next steps

- Integrator can merge `origin/agent-20/fix12` @ `e4803e4d`; independent
  verification found no blocking product defect on this tree. This helper
  branch (`agent-7/help-fix12`) adds only the report + evidence on top of that
  tree (merge commit preserves the superseded `9ead433e` history as first
  parent).
- Before packaging/final release, resolve the pre-existing story EOL pin
  mismatch: merge a8's `4dbe1b6f` from `origin/agent-8/help-p93` (or
  regenerate `story_bundle.json`/`story_index.json`/`schema` pins together and
  update `src/story/src/bundle.cpp kCommandSchemaSha256` consistently) so
  `python tools\assets\compile_story.py --check` exits 0 on a fresh LF clone.
- Residuals remain BLOCKED and must not be reported as passed:
  `B_RUNTIME_CAPTURE` (no original runtime capture on this host),
  `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, and PS4 hardware verification (0/12).
- No owner rework requested for fix12 on `e4803e4d`.
