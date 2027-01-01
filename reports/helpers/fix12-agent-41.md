# fix12 — independent helper verification of the final integrated tree (agent-41)

## Summary

Independent helper round on board task `fix12`, verifying the owner's final
integrated tree at source commit
`168120a5f6b9ec46497091e4d248b481722fbfdc` (`origin/agent-20/fix12` tip
`e4803e4d575538a8bf11ecc4c0193ae2850bd9c5`, owner report `reports/tasks/fix12.md`).
All work was done on helper branch `agent-41/help-fix12`, based on the owner tip;
this round adds only this report and evidence under
`reports/evidence/fix12/agent-41/` (no source, test, tool or owner-artifact edits).

Result: **PASS — no new blocking defect found on the final tree.** A clean
detached worktree at `168120a5` was built from scratch (0 stale artifacts), the
full ctest suite passed 206/206, the gameplay session tests passed 71/71, all 54
final-tree pins are consistent, and every final-round helper audit, parity gate,
trace/golden and original-exe check reproduced the owner's claimed numbers.

Independent value added in this round:

1. Re-derived the key original-executable anchors myself with
   `pefile` + `capstone` 5.0.7 (not by trusting repo audit tools), including the
   player-busted `IsFamOverkill` gate, the `ResetProgressForNewGame` branch
   layout and Challenge `fam_won` write, `AchieveEnding` dedupe, and the three
   growth-widget commands plus `ResolveRetryButtonText`.
2. Reviewed every source-touching commit in `af2ddd78..168120a5` (a16, a6/a28,
   a14, a2, a49, a37, probe updates) for logic defects and weakened checks.
3. Found two low-severity, non-blocking observations (dormant negative
   `EndingID` filter in `RuntimeSaveService`; session-cumulative growth-widget
   status counters) plus documentation/evidence notes, listed under Findings.
4. Re-ran the a19 result-command audit on a **fresh** final-tree r15 trace
   (`84d8b725fc947348`) after confirming the older committed a28 trace
   (`d4693f732f73531a`) is a stale pre-a6 baseline that fails by design.

Residual blockers truthfully remain BLOCKED and are not claimed as passes: PS4
hardware 0/12, live original runtime capture (`B_RUNTIME_CAPTURE`),
`B_RETRY_OPTION_BYTES`, `B_BP_BYTECODE`; Ending_02 `CS_EVENT_100_00` optional
follow-up OPEN; growth-widget command `OnGrowthFinished -> WB_LevelUpOk` popup
not modeled (agent-37 documented optional follow-up).

## Changes

- Added `reports/helpers/fix12-agent-41.md` (this report).
- Added 72 files (1,100,220 B) under `reports/evidence/fix12/agent-41/` with
  fresh command outputs, audit JSON/text, the fresh r15 trace, the fresh p20
  trace run and the reproducible original-exe anchor probe
  (`original_exe_anchor_probe.py` -> `original_exe_anchors.txt`,
  `original_exe_anchor_review.txt`, `anchor_isfamoverkill.txt`,
  `anchor_probe2.txt`, `anchor_probe3.txt`, `anchor_probe4.txt`,
  `build_and_env.txt`). The directory at branch tip has 87 files (1,409,504 B)
  because it also preserves the 15 evidence files from the earlier agent-41
  fix12 helper round (F7 slice verification on base `b8ea82f7`); that earlier
  round's report is preserved in branch history (`f4673c43`, `d80c2ea4`) and
  its evidence files remain available (`*_a41.txt`, `event100_probe.cpp`,
  `decoded_ending_timelines.json`). The earlier branch head was merged into
  this final-tree round (merge commit `d68f178d`); the final tree `168120a5`
  stays authoritative for source/tests/tools/analysis/docs (verified empty
  diff against owner tip `e4803e4d`).
- No source/test/tool/CMake/docs files were modified by this helper round; the
  branch is `e4803e4d` + this report/evidence commit only.
- No original game files, raw media, secrets or iOS-port material are included.

## Verification

Environment (recorded in `reports/evidence/fix12/agent-41/build_and_env.txt`):
owner final source `168120a5`; owner tip `e4803e4d`; clean detached worktree
`C:\dgps4-a41\work\wt_a41_fix12`; fresh Release build
`C:\dgps4-a41\work\build_a41_fix12`; MinGW g++ 14.2.0, CMake 3.31.6, Ninja
1.13.2, Python 3.12.10; original exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`).

### Fresh build and test suites

- Clean configure + Release build (`-DDG_BUILD_TESTS=ON`, Ninja): exit 0, 675
  targets; second build invocation reports `ninja: no work to do`.
- `ctest --test-dir C:\dgps4-a41\work\build_a41_fix12 -j 8`: **206/206 passed**
  in 25.19 s (`ctest.txt`).
- `dg_gameplay_session_tests.exe`: **71/71 tests passed, 0 failed checks**
  (`session_tests.txt`), including the fix12c F6 retry witness table
  (`base_rows=64 raw_rows=210 counts new=49 continue=4 empty=11`).
- `dg_ps4_runtime_engine_tests.exe`: **PASS** (`ps4_runtime_engine_tests.txt`);
  prints `runtime engine growth widget: commands=1 growth_screen=0 left_only=0
  show_level_up=1 last=ShowLevelUp level_up_only=1 override='' hidden=0
  resolved='SYS_05BTN_TTL_000'`, `second launch gameplay_endings_recorded=0`,
  `third launch gameplay_endings_recorded=0`.
- `python tools\gameplay\check_duplicate_dg_tests.py`: `files_scanned=144
  total_tests=466 distinct_names=466 duplicates=0 RESULT PASS`
  (`duplicate_dg_tests.txt`).
- `python -m unittest discover -s tests\parity -p "test_*.py"`: **Ran 410
  tests in 176.744s — OK (skipped=4)** (`unittest_parity.txt`).
- `python tools\parity\fix12_agent54_bust_player_cfg.py --probe
  reports\evidence\fix12\agent-54\a54_bustplayer_stateprobe.json`: witnesses
  27/27, invariants 20/20, digest
  `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`,
  `ALL PASS`; `python -m unittest tests.parity.test_fix12_agent54_bust_player_cfg
  -v`: **Ran 9 tests — OK** (`a54_bust_player_cfg.{json,md}`,
  `a54_parity_unittest.txt`).

### Pin consistency and trace/golden verification (fresh runs)

- `python tools\parity\fix12_pin_consistency_audit.py --repo-root .
  --build-dir C:\dgps4-a41\work\build_a41_fix12`: **PASS**, 54 pins checked,
  0 stale/missing, 3 artifacts OK, 0 stale reference-flow pins, 10 advisory
  LEGACY literals (`pin_audit.txt`):
  - r15 full_round(20261229): entries=598 ticks=153 hash=`84d8b725fc947348`
    bytes=37580 sha256=`4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`.
  - r15 full_round(12345): entries=598 ticks=153 hash=`e8295db5d337a882`.
  - p20 playthrough: records=770 body=768 bytes=106429 sha256=`a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`
    final_tick=2795 deterministic=True; counters session_entries=598,
    session_ticks=153, script_executions=56, script_commands_executed=974,
    faults=0, audio_cue_records=13 (bgm=4, one_shot=9, scripts=4).
- Fresh `dg_gameplay_session_trace.exe full_round --seed 20261229
  --story-bundle analysis\gameplay\story_bundle.json`:
  `r15_full_round_trace_final.txt`, hash `84d8b725fc947348`, 598 entries, 153
  ticks, sha256 `4417b1ab...` — exact match to the pin.
- Fresh `dg_playthrough.exe` runs 1 and 2: identical trace sha256
  `a079ce1b...` and summary sha256
  `f0293a908c8eba45df047c39f98ea5368625c1c2dcb7a7598ff2105bac783c5f`
  (`playthrough_runs.txt`, `p20_playthrough_run1.trace.jsonl`,
  `p20_playthrough_run1.summary.json`).
- `p20_trace_tool.py determinism --trace <run1> --trace <run2>`: `PASS
  determinism runs=2 identical=true sha256=a079ce1b... bytes=106429 records=770`.
- `p20_agent31_acceptance.py validate`: VALID ... records=770 source=port
  scenario=p20.full_playthrough sha256=`a079ce1b...` (`p20_validate.txt`);
  `check-golden`: `PASS golden=analysis/parity/p20_full_playthrough.trace.jsonl
  trace_sha256=a079ce1b... bytes=106429 records=770` (`p20_check_golden.txt`).
- `p20_build_av_cue_table.py --repo . --check`: OK
  `analysis/parity/p20_av_cue_table.json sha256=5c38fa85... bytes=25213`.
- `p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl`:
  **79/79 checks passed, PASS** (`p20_agent47_scoring_flow_audit.{txt,json}`).
- `tools\qa\p20_agent35_acceptance_audit.py --binary ...\dg_playthrough.exe`:
  verdict **PASS** (`p20_agent35_acceptance_audit.{txt,json}`).
- `tools\parity\p20_agent9_host_integration_check.py ...`: **PASS
  checks=10 failed=[] skipped=[] gaps=[] trace_sha256=a079ce1b... records=770**
  (`p20_agent9_host_integration.{txt,json}`).
- `tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root .
  --build-dir <fresh build> --output ...`: `reference_flow
  scenario=p20_agent21_full_playthrough records=818 bytes=146463
  sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219
  runs=2 deterministic=true checks=63 passed`
  (`p20_agent21_reference_flow.txt`, `p20_agent21_reference_flow_evidence.json`).
- Independent p20 trace composition check: 770 rows = header 1 + body 768 +
  summary 1; types event 596, state 74, input 39, ui 32, audio 13, save 8,
  score 4, video 2 — matches `docs/parity_playthrough.md` after 7b226b2d.

### Parity / scoring / exe gates

- `tools\gameplay\p07_validate.py --exe <orig>`: data 5/5, vectors 476/476
  (units=30), dossier 30/30, constants 111/111, exe 88/88 + data_checks 14/14,
  **OVERALL PASS** (`p07_validate.txt`).
- `par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json
  --harness ...\dg_p16_agent5_scoring_conformance.exe`: `vectors=171 checks=178
  boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0
  verdict=BOUNDARY_PASS` (`par03_boundary_audit.{txt,json}`).
- `par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir
  analysis\gameplay\extracted\data`: `checks=216 passed=216 failed=0
  verdict=PASS` (`par03_independent_exe_audit.{txt,json}`).
- `fix12_agent43_cpp_exe_scoring_conformance.py --probe-results
  reports\evidence\fix12\agent43\cpp_probe43_results.json --harness
  ...\dg_p16_agent5_scoring_conformance.exe`: `probe_summary {'MATCH': 197}`,
  `cpp_vs_exe_summary {'MATCH': 193} vectors 198`, 5 documented `add_coin_helper`
  register residuals, `MISMATCHES:` empty (`a43_conformance.{txt,json}`).
- `fix12_agent36_p16_corpus_anchors.py --exe <orig>`: `"status": "pass"`
  (`a36_p16_corpus_anchors.{txt,json}`).

### Final-round helper audits reproduced on the final tree

Every tool was run fresh from the detached worktree against the fresh build and
the original exe (outputs under `reports/evidence/fix12/agent-41/`):

| tool | result |
| --- | --- |
| `fix12a_agent16_overkill_busted_audit.py --exe <orig> --repo .` | **40/40 checks passed** |
| `fix12a_agent28_abort_callback_audit.py --json ...` | **45/45 checks passed** (observed current GameOver call: `args=6 complete=on_done aborted=on_done failed=on_done`) |
| `fix12_agent37_growth_widget_audit.py --exe <orig> --harness ...\dg_fix12_agent37_growth_widget_tests.exe` | **60/60 checks passed** (59 static/bundle/exe + harness 4/4 tests); owner report's 59/59 is the same run without `--harness` |
| `fix12_agent49_retry_branch_progress_audit.py --exe <orig> --repo-root .` | **72/72 checks passed, VERDICT PASS** |
| `fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original` | **42/42 passed, PASS** |
| `fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <orig>` | **36/36 passed, 0 failed -> PASS** |
| `fix12_agent6_coin_flow_order_audit.py --repo .` | **93/93 checks, decoded_sha256=4033434e...** |
| `fix12_agent6_retry_state_probe.py --exe <orig>` | pins OK, **byte_checks 100/100, call_checks 17/17, jmp_checks 2/2, model_cases 23/23, bundle_commands_ok=True, VERDICT PASS** |
| `fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir <fresh build>` | **pass=1 checks=26/26 skipped=0 errors=0** |
| `fix12_agent57_event_id_audit.py` | **7/7 PASS** (24 session event IDs unique, 28 tags unique) |
| `fix12_agent57_overkill_branch_audit.py` | **17/17 PASS** |
| `fix12_agent57_overkill_exe_audit.py --exe <orig>` | **8/8 PASS** |
| `fix12a_agent19_result_command_audit.py --repo . --trace <fresh r15 trace>` | **PASS: 1 run, 7 checks, 0 mismatches (trace hash 84d8b725fc947348)**, commands_before_script_completed=True |
| `tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir <fresh build> -CandidateRoot .` | **61/61 checks passed, 0 failed** (`lifecycle_probe_final.{txt,json}`) |

## Findings

### Independent original-exe disassembly (capstone 5.0.7 + pefile)

Reproduce with
`python reports\evidence\fix12\agent-41\original_exe_anchor_probe.py --exe <orig>`;
raw output in `original_exe_anchors.txt` / `original_exe_anchor_review.txt`.
All addresses below were decoded directly from the original `.text` bytes:

1. **`IsFamOverkill` `0x144df26b0`** (called from `CalcVictoryCoinReward` at
   `0x144ded350: e85b530000 call 0x144df26b0`):
   - excess from Fam status `[rdi+0xb8]->+0x340` via `0x144daa4d0` (`esi`);
   - margin `mov eax,[rax+0xec]`, `max(eax,1)` at `0x144df270d..0x144df271d`,
     default `0xa` at `0x144df271f`;
   - player status `[rdi+0xb0]->+0x340` in `rdx`; `0x144df273c: 80 ba 20 01 00
     00 00 cmp byte ptr [rdx+0x120],0`; `0x144df2745: b2 01 mov dl,1` when
     non-zero (player busted), else `xor dl,dl`;
   - final result only true when fam/player status present, `cmp esi,eax` not
     below margin (`0x144df275f`), and `test dl,dl` is zero (`0x144df2763`),
     then `mov al,1` (`0x144df2767`).
   - Confirms the retired a16 gate (`d899995c`) is required by the original.
2. **`ResetProgressForNewGame` `0x144e106f0`** branch structure:
   - `0x144e10708 call 0x144480680` (ShippingDemoFlag); when false and
     `cmp byte [rdi+0x3f0],1` equal -> `0x144e10727 jmp 0x144e0e970`
     (Challenge tail); no `+0x418` guard on this path (only `+0x419` at
     `0x144e0e99f`).
   - normal path guards `cmp byte [rdi+0x418],sil` (`0x144e1072c`) and
     `[rdi+0x419]` (`0x144e10739`) jump to `0x144e1152d` (`xor al,al; ret`,
     blocked/false).
   - `0x144e10746` `mov edx,[rdi+0x1b0]`; non-zero -> clears `1b6/1b8/1c8/1b0`,
     calls `0x144e0e090`, `mov al,1; ret` at `0x144e10773` (does not reach the
     new-game rebuild).
   - Restored-last-battle tail `0x144e10c95..0x144e10ca4` sets `+0x41c=1`,
     calls `0x144e0d290`, then `jmp 0x144e1082f` (returns true) **before** the
     new-game rebuild entry at `0x144e10ca9`.
   - Challenge tail `0x144e0ea58: b9 01 00 00 00 mov ecx,1`; with
     `rax = [rbx+0x3d8]` (save) loaded at `0x144e0ea78`,
     `0x144e0ea8a: 88 88 b8 01 00 00 mov byte ptr [rax+0x1b8],cl` writes
     `bHasWonAgainstFam = 1`. Confirms a49's gating and the
     Challenge `mark_fam_won` placement.
3. **`AchieveEnding` `0x144e051a0`**: entry `85 d2 test edx,edx; je
   0x144e05387` (returns for EndingID 0 only); `mov edi,edx`; dedupe loop at
   `0x144e05280: cmp dword ptr [rcx],edi; je 0x144e052ee`; append at
   `0x144e052a4..0x144e052b0` with no sign/range check. Confirms dedupe and
   int32 list contract.
4. **Growth widget commands**:
   - `0x144e65f50: 88 91 28 03 00 00 c3 mov byte ptr [rcx+0x328],dl; ret`
     (`SetLevelUpOnly` leaf).
   - `ShowGrowthScreen` calls it at `0x144d870f7` after `0x144d870eb xor
     edx,edx` (false), then `0x144d87106 call 0x144e65f60` (`SetRetryText` from
     command `+0x98`), then `0x144d87114 call [rax+0x2e8]`.
   - `ShowGrowthScreenLeftOnly` slot `0x144d872c0`: `call 0x1411ffe80`
     (`FText::GetEmpty`) -> `0x144d872d4 call 0x144e65f60` -> `0x144d872d9
     mov byte ptr [rbx+0x340],1`.
   - `ShowLevelUp`: `0x144d89288 mov dl,1`; `0x144d89294 call 0x144e65f50`.
   - `ResolveRetryButtonText` `0x144e65ec0`: `0x144e65ecf cmp byte
     [rcx+0x340],0` -> `0x144e65ede call 0x1411ffe80` (empty); else
     `lea rdi,[rcx+0x330]`, `call 0x141205d30` (`FText::IsEmpty`),
     `0x144e65f18 cmovne rdi,rsi` (default) -> hide > override > default.
   - Matches `src/gameplay/growth_widget_state.h` and `event_router.cpp`
     wiring; decoded payload key path confirmed against
     `analysis/gameplay/story_bundle.json` (8 `ShowGrowthScreen` exports all
     carry `RetryText` `SYS_05BTN_END_020`; 2 `LeftOnly` and 3 `ShowLevelUp`
     exports have no properties) and `vm.cpp` `FieldNormalization::Text`
     emitting `retry_text` + `retry_text_key`.

### Final-round code review

- `d899995c` (a16 player-busted overkill gate): matches exe; fresh audit 40/40.
- `09c15c50` (a14 int32 ending tokens + persist truthfulness):
  `parse_int32_token` accepts the full int32 range; `runtime_engine.cpp`
  `persist()` failure now sets `gameplay_progress_written_back=false` and
  returns `fail(...)` with the persistence error instead of reporting success;
  `fail()` self-assignment via the conditional temporary is safe. Fresh a9 26/26
  and a52 42/42.
- `74d26195` (a49 retry branch gating): `handle_wb_gameover_navigation` rebuilds
  progress only for `ClearedToNewGame` or `Challenge && returned_true`, calls
  `mark_fam_won()` only on the Challenge rebuild before `async_save_data()`, and
  preserves baseline/fam_won on Blocked/PendingToken1b0/ConsumedContinue/
  RestoredLastBattle — consistent with the exe branch returns above. Fresh a49
  72/72.
- `6044f36c` (a2 per-launch ending count): `endings_recorded_before` snapshot is
  taken after the round and before `route_script_events`; fresh runtime-engine
  test shows launch 2 = 0 and launch 3 = 0; `RuntimeSaveService` increments
  `new_endings_recorded_` only for ids not already present.
- `508a1489`/`168120a5` (a37 growth widget): both `MainGameSession` and
  `EventRouter` consume the three decoded commands; every command resets the
  fresh-widget fields; runtime-engine test prints ShowLevelUp with
  `is_level_up_only=1` and default retry key. Fresh audit 60/60.
- Probe updates (`bcf7e3ac`, `7b226b2d`) align expectations with the recovered
  command-before-`script_completed` ordering; this matches a19's fresh PASS and
  is not a weakened check. `06e596df` duplicate-`DG_TEST` guard is a real
  compile-regression guard (144 files / 466 names / 0 duplicates).

### Observations (non-blocking, no decoded-flow mismatch)

- **O1 `RuntimeSaveService` EndingID filter vs original edge.** Decoded scripts'
  `BCS_ChobiCommand_AchieveEnding` exports carry EndingID 1..11 (11 exports), so
  no decoded script is affected. However, original `AchieveEnding` only returns
  early for `EndingID == 0` (`test edx,edx; je`), while
  `src/event_runtime/src/event_router.cpp` guards `if (ending_id > 0)` and would
  drop a synthetic negative int32 EndingID. Suggested optional follow-up: align
  the guard to `ending_id != 0` (or no range check) if synthetic negative IDs
  are ever modeled.
- **O2 growth-widget status counters are session-cumulative.**
  `RuntimeEngineStatus.gameplay_growth_widget_commands` /
  `gameplay_growth_screen_commands` / `gameplay_show_level_up_commands` are read
  from `story_state->presentation.growth_widget`, which lives on the shared
  `RuntimeState` created once per engine (`runtime_engine.cpp` initialize) and
  is not reset per `launchGameplay`; unlike `gameplay_script_executions` and the
  a2 per-launch ending delta, repeated launches in one engine accumulate these
  counters (the fresh-widget flags `is_level_up_only`/override/hidden remain
  correct for the latest command). This is a host diagnostic status only, not an
  original-game behavior mismatch; `tests/ps4_app/test_runtime_engine.cpp`
  asserts `>= 1`. Optional follow-up: snapshot the counters per launch like a2
  if per-launch semantics are intended.
- **O3 advisory legacy pin literals.** Pin audit lists 10 advisory literals:
  `docs/parity_playthrough.md:26` mentions pre-final hashes
  (`571eb369dfbe3c52`, etc.) explicitly as historical narrative, and
  `tests/gameplay/test_fix12_agent20_r23_bridge.cpp` /
  `tests/parity/test_fix12_pin_consistency_audit.py` /
  `tools/parity/fix12_pin_consistency_audit.py` carry baseline literal lists.
  No stale current pin was found (54/54 OK; 0 stale reference-flow pins).
- **O4 a37 count wording.** `reports/tasks/fix12.md` cites a37 `59/59` while the
  agent-37 report cites `60/60`; this helper reproduced **60/60 with
  `--harness`** (the harness check adds 1 to 59 static/bundle/exe checks), so
  both numbers are consistent once the flag is stated.
- **O5 stale historical r15 trace.** Running
  `fix12a_agent19_result_command_audit.py` against
  `reports/evidence/fix12a/agent-28/r15_full_round_trace_seed20261229.txt`
  (hash `d4693f732f73531a`, 540 rows, pre-a6) fails with the expected missing
  second `HideCoinUI` order mismatch; the fresh final-tree r15 trace
  (598 rows, `84d8b725fc947348`) passes 7/7. Readers should use the final-tree
  trace/pin (`analysis/gameplay/r15_full_round_trace.txt`) for order audits.

### Truthfully BLOCKED / OPEN residuals (unchanged, not failures of this task)

- PS4 hardware execution: 0/12 (no console run; host/static evidence only).
- `B_RUNTIME_CAPTURE`: live original-game runtime capture unavailable.
- `B_RETRY_OPTION_BYTES`: `GetRetryOpenLevelOptions` live option bytes unproven in
  runtime; static exe evidence + witness ledger only.
- `B_BP_BYTECODE`: remaining blueprint bytecode gaps (Ending_02
  `CS_EVENT_100_00` optional follow-up OPEN; growth-widget command
  `OnGrowthFinished -> WB_LevelUpOk` popup not modeled).

## Handoff / Next steps

- Owner final tree `168120a5` / `e4803e4d` is consistent and verified by this
  independent helper round; no blocking defect found, so no source fix was
  required from agent-41.
- Optional non-blocking follow-ups if a later round touches these files: align
  O1 (`ending_id > 0` vs original `!= 0` edge) and O2 (per-launch growth-widget
  status counters, matching the a2 endings delta pattern).
- Keep the four residual blockers and Ending_02 / `WB_LevelUpOk` items labeled
  BLOCKED/OPEN until real console or runtime-capture evidence exists; do not
  claim PS4 hardware PASS from this host verification.
- Deterministic re-run commands and raw outputs are in
  `reports/evidence/fix12/agent-41/` (`build_and_env.txt` lists the exact
  worktree/build/toolchain; `original_exe_anchor_probe.py` re-derives the exe
  anchors without repo tools).
