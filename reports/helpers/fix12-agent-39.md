# fix12 — helper agent-39: independent verification of owner head `af2ddd78` and original-vs-port mismatch evidence

Branch: `agent-39/help-fix12`, additive on owner final head
`af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` (`origin/agent-20/fix12`,
source/integration tree `5cb71c28`). No competing final tree was created and
no owner source file was modified; this branch adds independent probes,
original-exe anchor extraction, verification logs and this report under
`reports/evidence/fix12/agent-39/`.

## Summary

The owner head `af2ddd78` **reproduces every host verification number**
claimed in `reports/tasks/fix12.md` on a fresh MinGW/Ninja Release build
(ctest 205/205, session 69/69, pin audit PASS 40/0, r15/p20 exact hashes,
par03 boundary 171/171 + 7/7, par03 independent exe audit 216/216, p07
`--exe` OVERALL PASS, script spec 81/7, condition probe 11/7, parity unittest
407 OK/skipped=4, p20 playthrough 770/106429/`a079ce1b...`, determinism,
agent-31/9/35/47/21 p20 audits). Those claims are independently confirmed.

However, `af2ddd78` is **NOT ready to be delivered as the final fix12 tree**.
Independent original-shipping-exe disassembly (sha256 pinned) plus runtime
probes compiled against the fresh baseline libs confirm **three behavioral
original-vs-port mismatches still present on the owner head**:

1. `IsFamOverkill` ignores the live player-busted `DrinkerStatus` byte
   `[+0x120]`; a `BustBoth` round is over-awarded 55 coins (`123` instead of
   original `68`) and the P03-C event-runtime overkill bridge has no
   player-busted input.
2. Shared `WB_GameOver` Retry unconditionally calls
   `reset_progress_for_new_game()` before applying the recovered
   `RetrySaveState` branch, destroying `fam_won`, LP and run alcohol on the
   Blocked / PendingToken1b0 / ConsumedContinue / RestoredLastBattle /
   rejected-Challenge early-return branches of original
   `ResetProgressForNewGame 0x144e106f0`.
3. `RuntimeEngineStatus.gameplay_endings_recorded` reports the lifetime
   `RuntimeSaveService::new_endings_recorded()` counter instead of a per-launch
   delta (`1` on a third launch that records 0 new endings).

Integration/evidence defects also remain: the fix12b post-delivery tail
(`1ea063f7`, `e3bfee98`, `2d999c83`) is not merged (`done/fix12b` still points
at `63a887ec` / report at `40c8da8b`); the a28 abort audit tool fails `44/45`
on current source; `docs/parity_playthrough.md` record composition is stale
(`769`/`767`/`595` instead of `770`/`768`/`596`); and
`saved_progress_bridge.h` still misattributes `0x144e1075a` to `save+0x1b8`.
Peer helper branches already carry verified fixes for the three behavioral
defects, but none is merged into `origin/agent-20/fix12` as of the final
re-fetch in this pass.

Residual blockers (`B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`,
`B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, `Ending_02`
`CS_EVENT_100_00`, PS4 hardware 0/12) remain truthfully blocked; this report
makes no console/live-capture pass claim. The user-reported PS4 crash in the
interim package is not verified fixed by any host check here.

## Findings

### F1 (critical, confirmed mismatch): `IsFamOverkill` player-busted gate missing

Original exe evidence re-derived from the pinned shipping exe
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) with
`reports/evidence/fix12/agent-39/verify_original_exe_anchors.py`
(`verdict=PASS 25/25`, direct `E8` callers of `IsFamOverkill`:
`0x144d2398e`, `0x144d9156e`, `0x144ded350`, `0x144df7f66`):

- `IsFamOverkill 0x144df26b0`: `0x144df2730 mov rdx,[rcx+0x340]` loads player
  status; `0x144df273c cmp byte ptr [rdx+0x120],0`; `0x144df2743 je
  0x144df2749`; `0x144df2745 mov dl,1`; `0x144df2763 test dl,dl`;
  `0x144df2765 jne 0x144df2779` (return false); `0x144df2767 mov al,1`.
- `CalcVictoryCoinReward 0x144ded2b0`: `0x144ded350 call 0x144df26b0`;
  `0x144ded355 test al,al`; `0x144ded357 je 0x144ded3a1` skips the overkill
  bonus; `0x144ded386 mov ecx,5` is the default `OverkillCoinPerAlcohol`.

Owner tree `af2ddd78`:
- `src/gameplay/scoring.cpp:1887` and `:2152` hardcode
  `status_obj["byte_0x120"] = 0` in `evaluate_victory_coin_reward` and
  `evaluate_overkill`; `VictoryCoinInput` has no `player_busted` field.
- `src/gameplay/main_game_session.cpp:2203` evaluates `Cheer` overkill before
  `player_busted` is computed at `:2242`.
- `apply_fam_overkill` / `apply_battle_overkill` / `RuntimeEngine::
  on_overkill_evaluated` / `bind_overkill` have no player-busted input
  (`condition_providers.hpp:331`, `scoring_ui.cpp` `predicate.player_status_byte_0x120 = 0`).

Independent runtime probe (`a39_overkill_baseline_probe.cpp`, linked against
fresh baseline `work\fix12_a39_final\lib\*.a`, `13/13 PASS` documenting the
baseline behavior):

```
BustBoth: player=17/14 fam=17/6 outcome=BustBoth excess=11 score=34 last_coin_delta=123 coin=128 player_busted=1
TRACE t=1 overkill|Cheer|player=17/14 fam=17/6 excess=11 margin=10 overkill=true alcohol_score=34
TRACE t=1 busted_select|Cheer|isBustedPlayer=true isBustedBartender=true
TRACE t=1 victory_coin|BustBoth|base=123 coins=123 resolved=true unresolved=
TRACE t=1 add_coin|BustBoth|amount=123 coin=5->128
BustBartender: player=1/14 fam=17/6 outcome=BustBartender excess=11 score=18 last_coin_delta=91 coin=96 player_busted=0
evaluate_overkill(20,10): excess=10 margin=10 overkill=1 resolved=1
evaluate_victory_coin_reward(score=21,excess=10): pre_mult=92 coins=92
rec calc(17,17) byte0x120=0: overkill=1 base=123 reward=123
rec calc(17,17) byte0x120=1: overkill=0 base=68 reward=68
```

Original behavior for the same BustBoth state: player busted (`byte_0x120 = 1`)
=> `overkill=false`, base `2*(17+17)=68`, coins `68` (port over-awards 55
coins). Control BustBartender with a safe player (1/14) correctly keeps
`overkill=true`, coins 91. The recovered exe model
`calc_victory_coin_reward` already honors `byte_0x120` (0 -> 123, 1 -> 68);
only the shipped wrapper/session plumbing feeds it a constant 0.

Peer fixes exist but are not merged into `af2ddd78`:
`origin/agent-21/help-fix12 @ 9480e9de` (remote advanced to `82620512`),
`origin/agent-16/help-fix12a @ 1a51af47`, `origin/agent-5/help-fix12 @
22580657` (all include the `player_busted` propagation + tests/evidence).
Pinned r15/p20 traces are expected to stay unchanged by this fix: r15's only
overkill round is turn-4 BustBartender with player 2/14 (safe), its
BustPlayer turns have Fam 2/6 excess 0; the p20 turn-4 player is safe.

### F2 (confirmed mismatch): Retry resets progress on all branches

Original `ResetProgressForNewGame 0x144e106f0` anchors (same extractor, PASS):
- Blocked checks `[rdi+0x418]` / `[rdi+0x419]` at `0x144e1072c` /
  `0x144e10739`, return false at `0x144e1152d xor al,al`.
- PendingToken1b0 reads `[rdi+0x1b0]` at `0x144e10746`, returns true at
  `0x144e10773 mov al,1 ... ret 0x144e1077f`.
- ConsumedContinue returns true at `0x144e1082f mov al,1 ... ret 0x144e10843`;
  RestoredLastBattle jumps there from `0x144e10ca4 jmp 0x144e1082f`.
- Only ClearedToNewGame reaches the rebuild calling `DeleteOldSave
  0x144e11540` at `0x144e11135`. Challenge tail
  `0x144e0ea78 mov rax,[rbx+0x3d8]`; `0x144e0ea8a mov byte ptr [rax+0x1b8], cl`
  writes `save+0x1b8 = 1`.

Owner tree `af2ddd78`: `src/gameplay/main_game_session.cpp:2968` in
`handle_wb_gameover_navigation` calls
`ctx.progress->reset_progress_for_new_game()` unconditionally before
`rs.reset_progress_for_new_game()` at `:2980-2981`. `saved_progress_bridge.h:9`
still claims `0x144e1075a` clears `save+0x1b8`, but the anchored instruction
`0x144e1075a mov byte ptr [rdi+0x1b8], sil` writes a subsystem-relative byte
(`[rdi+0x1b8]`), not the save field (`[subsystem+0x3d8]`).

Independent probe (`a39_retry_baseline_probe.cpp`; seeded `fam_won=1`,
`run_alcohol_consumed=4`, `lp=5`, `reset_count=0`):

```
RestoredLastBattle: fam_won=0 run_alcohol_consumed=0 reset_count=1 lp=0
  TRACE retry_reset_state|Ending_01|ResetProgressForNewGame 0x144e106f0 branch=RestoredLastBattle returned=true ...
ConsumedContinue: fam_won=0 run_alcohol_consumed=0 reset_count=1 lp=0
  TRACE retry_reset_state|GameOver|... branch=ConsumedContinue returned=true ...
Blocked: fam_won=0 run_alcohol_consumed=0 reset_count=1 lp=0
  TRACE retry_reset_state|GameOver|... branch=Blocked returned=false ...
ChallengeRejected: fam_won=0 run_alcohol_consumed=0 reset_count=1 lp=0
  TRACE retry_reset_state|GameOver|... branch=Challenge returned=false ...
ClearedToNewGame: fam_won=0 run_alcohol_consumed=0 reset_count=1 lp=0
PASS ClearedToNewGame rebuilt (reset_count=1)
```

Four baseline-bug failures reproduced; only ClearedToNewGame should reset.
Peer fix `origin/agent-49/help-fix12 @ 33532a05` gates the reset on the
recovered branch (with `mark_fam_won()` after the Challenge rebuild), adds
`fix12_agent49_retry_branches_preserve_progress_baseline` tests and
`tools/parity/fix12_agent49_retry_branch_progress_audit.py` with exe evidence.
Not present in `af2ddd78`.

### F3 (confirmed mismatch): `gameplay_endings_recorded` is a lifetime counter

Owner `src/ps4_app/runtime_engine.cpp:851-856` assigns
`status.gameplay_endings_recorded = runtime_save->new_endings_recorded()`.
`RuntimeSaveService` lives on the shared `EventRouter` for the whole engine
session, so the value is cumulative across `launchGameplay` calls; original
`AchieveEnding 0x144e051a0` deduplicates ids already in the profile.

Independent probe (`a39_runtime_endings_probe.cpp`, the existing runtime
engine test flow plus two extra `launchGameplay` calls):

```
A39 second_launch_gameplay_endings_recorded=1 ok=1 error=
A39 third_launch_gameplay_endings_recorded=1 ok=1 error=
A39 ENDINGS_COUNTER second=1 third=1 (expected per-launch third==0)
```

The third launch records zero new endings (ending 1 is already in
`story_state`'s profile), so the correct per-launch delta is 0; baseline
reports the lifetime 1. Peer fix `origin/agent-2/help-fix12 @ f512a599`
snapshots the counter before routing and subtracts it, with a regression test
for launch 2/3. Not present in `af2ddd78`.

### F4 (integration defect): fix12b post-delivery tail not merged

`origin/agent-20/fix12 @ af2ddd78` contains `40c8da8b` (fix12b report) as an
ancestor, but `1ea063f7`, `e3bfee98` and `2d999c83` on
`origin/agent-13/fix12b` are not ancestors (`git merge-base --is-ancestor`
exit 1 for all three). `done/fix12b` still points at `63a887ec` whose message
references `40c8da8b`. Consequences on the owner tree:

- `tools/gameplay/check_duplicate_dg_tests.py` is absent (present in
  `2d999c83`); the owner tree currently has one occurrence of
  `DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)`
  at `tests/gameplay/test_story_script_runner.cpp:643` (I verified the guard
  copy from `2d999c83` against the owner tree: `files_scanned=143
  total_tests=459 distinct_names=459 duplicates={} ok=true`, exit 0), so the
  duplicate itself is no longer present, but the guard and corrected
  `reports/tasks/fix12b.md` (IsLevelUpOnly exe correction, F5 audit static-list
  limitation, residual list, exact-fix-tree verification) are missing.
- `reports/tasks/fix12.md:14` records fix12b as `40c8da8b` / `done/fix12b =
  63a887ec` without noting the three later owner corrections.

### F5 (verification-tooling/evidence defect): a28 abort audit fails on current source

`python tools\gameplay\fix12a_agent28_abort_callback_audit.py` on `af2ddd78`
returns exit 1 with **44/45**: only
`[FAIL] gameover_callbacks_shared_completion: complete=on_done
aborted=on_done (Kismet all callbacks -> @508)`. The tool line 470 requires
`len(a) == 5` and `a[4] == "on_done"`, but the current GameOver call at
`src/gameplay/main_game_session.cpp:3095` is the 6-argument
`ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done, on_done)`
(complete/aborted/failed all `on_done`, semantically matching Kismet shared
completion). The committed owner evidence
`reports/evidence/fix12a/agent-28/abort_callback_audit.{txt,json}` (41/41,
GameOver line 2659, 5 args) is from an older tree and does not reproduce on
`af2ddd78`; `reports/tasks/fix12.md` F1 cites
`reports/evidence/fix12a/agent-25/a28_abort_audit.json` as evidence. Peer
`origin/agent-5/help-fix12 @ 22580657` updates the audit predicate.

### F6 (stale docs): record composition counts

`docs/parity_playthrough.md:32` says `769` records = header + `767` body +
summary; the actual committed trace has 770 lines = 1 header + 768 non-summary
body + 1 summary. Line 38 lists `event` 595; actual is 596. Independently
counted from `analysis/parity/p20_full_playthrough.trace.jsonl`: total 770,
header 1, body 769 (`state` 74, `save` 8, `event` 596, `video` 2, `input` 39,
`ui` 32, `audio` 13, `score` 4, `summary` 1); the bar_round window 2570-2723
is 615 records (`event` 541, `state` 58, `audio` 13, `score` 1, `ui` 2),
matching line 26, and stage sums are 108+12+615+13+11+4+5 = 768 body records.
`victory_coin base=800 coins=1600` matches the committed score record at tick
2590. Owner report lines 115-118 claim the docs were refreshed, but this
table was not. Peer `e3bfee98` on fix12b refreshes the older bar_round row;
the final 770/768/596 composition still needs correction.

### F7 (original-vs-port items independently reproduced as PASS)

Confirmed on the fresh baseline build (`work\fix12_a39_final`, configure +
build 673/673 steps exit 0; MinGW g++ 14.2.0, CMake 3.31.6, Ninja, Release):

| check | independent result |
|---|---|
| `ctest --output-on-failure -j 8` | 205/205 passed, 0 failed (22.12 s) |
| `dg_gameplay_session_tests.exe` | 69/69 tests passed, 0 failed (witness new=49 continue=4 empty=11) |
| `fix12_pin_consistency_audit.py --repo-root . --build-dir ...` | PASS: r15 (20261229) 598/153/`84d8b725fc947348` sha256 `4417b1ab...ec2`; r15 (12345) 598/153/`e8295db5d337a882` sha256 `d59f5e2c...a9b`; p20 770 records/768 body/106429 B/sha256 `a079ce1b...f77`/final_tick 2795/deterministic True; counters session_entries=598, script_executions=56, script_commands_executed=974, audio_cue_records=13; 40 pins checked, 0 stale/missing; 3 artifacts OK; 10 advisory legacy literals |
| `par03_boundary_audit.py --harness ...dg_p16_agent5_scoring_conformance.exe` | vectors=171 checks=178, boundary 171/171 pass (0 fail), defect probes 7/7 (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1), open=0, BOUNDARY_PASS |
| `par03_independent_exe_audit.py --exe <original> --candidate-root . --data-dir analysis\gameplay\extracted\data` | 216/216 passed, 0 failed, verdict=PASS |
| `p07_validate.py --exe` | OVERALL PASS: hashes 5/5, vectors 476/476, dossier 30/30 (18 resolved/12 partial/0 blocked), constants 111/111, exe identity 88/88 + data 14/14, sha256 `9c657b78...aa082` size 151393064 image_base `0x140000000` |
| `fix12_script_command_spec.py --repo . --exe <original>` | 81/81 script checks, 7/7 exe checks, anchors 23/23, classes 57/57, spec canonical sha256 `9aeead55...0dc3` |
| `fix12_condition_default_probe.py --repo . --exe <original>` | propertyless 10; constructors 6/6; offline 11/11; exe 7/7; probe canonical sha256 `4fc6828c...ed44` |
| `python -m unittest discover -s tests\parity -p "test_*.py"` | Ran 407 tests, OK (skipped=4), exit 0 |
| fresh `dg_playthrough.exe --repo-root . --out <fresh> ...` x2 | both `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b...`; `p20_trace_tool.py determinism` across committed + 2 fresh: `PASS runs=3 identical=true` |
| `p20_trace_tool.py validate` / `check-golden` | PASS sha256 `a079ce1b...`, bytes 106429, records 770 / golden PASS |
| `run_parity.py validate --trace ...` | VALID, 770 records, all 12 screens (`boot,title,menu,bar_round,gameplay,search,result,save,load,settings,pause,video`) |
| `p20_agent47_scoring_flow_audit.py` | 79/79 checks passed, RESULT PASS |
| `p20_build_av_cue_table.py --check` | OK sha256 `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`, 25213 B |
| `p20_agent31_acceptance.py run --runner-cmd '[...dg_playthrough.exe...]' --runs 2` | PASS (runs_completed, determinism, acceptance_all_runs), identical trace hashes |
| `p20_agent9_host_integration_check.py --build-dir ...` | PASS checks=10 failed=[] skipped=[] gaps=[] |
| `p20_agent35_acceptance_audit.py --json` | verdict PASS |
| `p20_agent21_reference_flow/run_reference_flow.py --build-dir <fresh>` | records=818 bytes=146463 sha256 `e11f4bbe...0219` runs=2 deterministic=true checks=63 passed |

## Changes

All changes are additive on `agent-39/help-fix12` on top of `af2ddd78` and
live under `reports/evidence/fix12/agent-39/` plus this report:

| file | purpose |
|---|---|
| `verify_original_exe_anchors.py` | read-only original-exe anchor/disassembly extractor (stdlib + `pefile`/`capstone`), 25/25 PASS |
| `original_exe_anchors.json`, `original_exe_anchors_run.txt` | deterministic anchor evidence + run output/sha256 |
| `a39_overkill_baseline_probe.cpp`, `overkill_baseline_probe_output.txt` | baseline probe: 13/13 PASS documenting BustBoth 123 vs original 68; recovered model byte0x120 0->123 / 1->68 |
| `a39_retry_baseline_probe.cpp`, `retry_baseline_probe_output.txt` | baseline probe: four early-return branches over-reset, control ClearedToNewGame resets |
| `a39_runtime_endings_probe.cpp`, `endings_baseline_probe_output.txt` | baseline probe: second=1, third=1 (lifetime counter; expected third=0) |
| `check_duplicate_dg_tests_a13_2d999c83.py` | copy extracted from missing fix12b commit `2d999c83`; owner tree passes ok=true 459 tests |
| `a28_abort_audit_current_af2ddd78.{json,txt}`, `a28_abort_audit_owner_tool_run.txt` | reproduction of 44/45 FAIL on current source |
| `ctest_fresh_af2ddd78.txt`, `session_tests_fresh_af2ddd78.txt`, `pin_audit_fresh_af2ddd78.txt`, `par03_boundary_fresh_af2ddd78.txt`, `par03_independent_exe_fresh_af2ddd78.txt`, `p07_validate_exe_fresh_af2ddd78.txt`, `script_command_spec_fresh_af2ddd78.txt`, `condition_default_probe_fresh_af2ddd78.txt`, `p20_validate_fresh_af2ddd78.txt`, `p20_check_golden_fresh_af2ddd78.txt`, `p20_agent31_acceptance_fresh_af2ddd78.txt`, `p20_agent9_host_integration_fresh_af2ddd78.txt`, `p20_agent21_reference_flow_fresh_af2ddd78.txt`, `parity_unittest_fresh_af2ddd78.txt` | fresh-build independent logs backing F7 |
| `README.md` | evidence index + exact commands/original-exe anchors |
| `reports/helpers/fix12-agent-39.md` | this report |

No source under `src/` or owner tests were modified; no original game
binaries/media/secrets were committed; no push to `main` or force-push was
performed.

## Verification

Environment: Windows RDP `dgps4-a39`, MinGW64 `C:\mingw64\bin\g++.exe`
(g++ 14.2.0), CMake 3.31.6, Ninja, Python 3.12.10 with `capstone 5.0.7` and
`pefile 2024.8.26` installed locally for the original-exe anchor extractor.
Owner head re-fetched before finalizing: `origin/agent-20/fix12` remained
`af2ddd78458ae5eb3d7feb75f4518c10e05eeb44`; no `done/fix12` ref exists.

Commands run (all from `C:\dgps4-a39\repo` unless noted):

1. Fresh configure/build:
   `cmake -S C:\dgps4-a39\repo -B C:\dgps4-a39\work\fix12_a39_final -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`
   then `cmake --build C:\dgps4-a39\work\fix12_a39_final -j 8` -> exit 0 (673/673).
2. `ctest --output-on-failure -j 8` in the build dir -> 205/205, exit 0.
3. `C:\dgps4-a39\work\fix12_a39_final\bin\dg_gameplay_session_tests.exe`
   -> `69/69 tests passed, 0 failed checks`.
4. Python/tool gates on the fresh build:
   `fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a39\work\fix12_a39_final`;
   `par03_boundary_audit.py --harness ...\bin\dg_p16_agent5_scoring_conformance.exe`;
   `par03_independent_exe_audit.py --exe <original> --candidate-root . --data-dir analysis\gameplay\extracted\data`;
   `p07_validate.py --exe`;
   `fix12_script_command_spec.py --repo . --exe <original>`;
   `fix12_condition_default_probe.py --repo . --exe <original>`;
   `python -m unittest discover -s tests\parity -p "test_*.py"`.
   Results as in F7.
5. p20: fresh `dg_playthrough.exe` x2 into `work\fix12_a39_run1`/`run2`;
   `p20_trace_tool.py validate --expect-sha256 a079ce1b... --expect-bytes 106429`;
   `check-golden`; `determinism --trace <committed> --trace <run1> --trace <run2>`;
   `run_parity.py validate`; `p20_agent47_scoring_flow_audit.py`;
   `p20_build_av_cue_table.py --check`; `p20_agent31_acceptance.py run`;
   `p20_agent9_host_integration_check.py`; `p20_agent35_acceptance_audit.py`;
   `p20_agent21_reference_flow/run_reference_flow.py --build-dir <fresh>`.
   All passed as in F7.
6. Defect reproductions:
   `python reports\evidence\fix12\agent-39\verify_original_exe_anchors.py`
   -> `verdict=PASS 25/25 callers=4 [...]`;
   baseline probes compiled with a response file
   (`g++ @build_a39.rsp` etc., `-O2 -std=c++20` + all module include dirs +
   `-Wl,--start-group lib\*.a -Wl,--end-group`):
   `a39_probe_baseline.exe` -> `13/13 PASS` (bug documented),
   `a39_probe_retry.exe` -> exit 1 with 4 baseline-bug FAILs + control PASS,
   `a39_probe_endings.exe` -> `third=1 (expected per-layout third==0)`;
   `python tools\gameplay\fix12a_agent28_abort_callback_audit.py` -> 44/45,
   exit 1 (only `gameover_callbacks_shared_completion`);
   `git merge-base --is-ancestor 2d999c83 HEAD` -> exit 1;
   `python C:\dgps4-a39\work\fix12_a39_probe\check_duplicate_dg_tests.py --repo-root . --tests-dir tests --json`
   -> `ok=true total_tests=459 duplicates={}`;
   trace count script -> total 770, header 1, body 769, event 596, bar_round
   615.
7. Original exe identity re-checked: `Get-FileHash` override -> sha256
   `9C657B7870BDF0CB08D55B69C1507CF6ADCF12938B225BD1109D7616CC5AA082`,
   size 151,393,064 B.

No failures were observed in the owner's claimed host gates; the failures
above are defects in the owner tree's behavior/evidence relative to the
original game, which the owner's gates do not cover.

## Handoff / Next steps

1. **Owner agent-20: do not deliver `af2ddd78` as final.** Re-fetch and
   integrate the reviewed peer fixes above `af2ddd78`:
   - IsFamOverkill player-busted gate: prefer `origin/agent-21/help-fix12`
     (`9480e9de`, remote may be ahead; includes regression tests + original
     exe evidence) or `1a51af47`/`22580657`; thread `player_busted` through
     `scoring`, `Cheer` ordering (`last_player_busted` before overkill),
     `evaluate_session_victory_coin`, `condition_providers`,
     `RuntimeGameplayService`, `RuntimeEngine::on_overkill_evaluated`, and
     `bind_overkill`.
   - Retry branch gating + audit/doc attribution: `origin/agent-49/help-fix12
     @ 33532a05` (shares `main_game_session.cpp` with the a21 fix, so resolve
     the ordering around `handle_wb_gameover_navigation` carefully).
   - Endings per-launch delta: `origin/agent-2/help-fix12 @ f512a599`.
   - fix12b tail: cherry-pick/merge `1ea063f7`, `e3bfee98`, `2d999c83` from
     `origin/agent-13/fix12b` (duplicate guard, corrected `fix12b.md`,
     docs bar_round update) and update `done/fix12b`/report references.
   - a28 audit predicate (6-arg GameOver call) from `22580657` or regenerate
     `reports/evidence/fix12a/agent-28/abort_callback_audit.*` on the final
     tree.
   - `docs/parity_playthrough.md`: update line 32/38 composition to 770
     records = header + 768 body + summary, `event` 596.
2. Re-run on the merged tree: fresh Release configure/build, full `ctest`
   (expect 205+ with new tests), `dg_gameplay_session_tests`,
   `fix12_pin_consistency_audit.py` (expected pins unchanged only if the new
   r15/p20 outputs still hash to `84d8b725fc947348` / `a079ce1b...` — verify,
   do not assume), `p20_trace_tool` validate/check-golden/determinism,
   `dg_playthrough` x2, par03 boundary + independent exe audit, `p07_validate
   --exe`, script spec, condition probe, parity unittests, and the
   `p20_agent31/9/35/47/21` checks. Then re-run the three `a39_*probe`
   binaries from this evidence directory against the merged build: expected
   results flip to BustBoth coins 68/68 (overkill false), four retry branches
   preserved (reset_count 0, fam_won 1, lp 5, alcohol 4), third launch
   endings 0, and control paths unchanged.
3. **Integrator/release gate:** update `reports/tasks/fix12.md` F1/F6/F7/P03-C
   dispositions with the merged commits and regenerate owner evidence before
   recording `done`; update `reports/tasks/fix12b.md` from `2d999c83`. Do not
   claim final fix12 complete while `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`,
   `B_RETRY_OPTION_BYTES`, PS4 hardware 0/12 and the user's PS4 crash report
   remain unverified; live original/PS4 capture is still required for those
   rows.
4. Residual next probes unchanged: live original runtime capture for
   RandomBool/CoinFlip timing, `GetRetryOpenLevelOptions` live byte state,
   slot-84 thunk, Ending_02 `CS_EVENT_100_00`, and PS4 hardware acceptance /
   user crash reproduction from the interim package.
