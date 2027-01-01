# fix12 — agent-54 final independent verification of owner head `af2ddd78`

## Summary

Independent helper verification of owner agent-20's final `fix12` integration
tree `origin/agent-20/fix12` @ `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44`
(source content `5cb71c28`), requested in `#fix12` at 11:18Z. This report is
based on a **fresh checkout and fresh Release build** of `af2ddd78` (not the
owner's build dir), a full host test/audit replay, and my own runtime witness
plus original-shipping-exe disassembly for the previously reported
`IsFamOverkill` corruption gate.

Verdict: **the owner's published build/test/pin/par03 numbers are all
independently reproducible on `af2ddd78`**, but the tree is **not yet ready
for `done` / integration to main**: two critical original-vs-port behavior
mismatches remain unfixed in `af2ddd78` (both already have helper fix branches
that are not ancestors of `af2ddd78`), one medium telemetry mismatch remains,
and two pieces of committed helper tooling/evidence are stale on the final
tree. Nothing here is a rubber stamp: exact commands, outputs and hashes are
listed below and stored in
`reports/evidence/fix12/agent-54/final/` (39 files, 242,283 B).

Original reference used throughout:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B, ImageBase `0x140000000`.

Environment: Windows RDP `C:\dgps4-a54`, MinGW g++ 15.2.0
(`x86_64-posix-seh-rev1`), CMake 4.5.0, Ninja 1.13.2, Python 3.12.10, git
2.56.1. Worktree `C:\dgps4-a54\work\wt-a54final` (detached `af2ddd78`), fresh
build dir `C:\dgps4-a54\work\build-a54final` (Release, `DG_BUILD_TESTS=ON`).
Second worktree `C:\dgps4-a54\work\wt-a54fix21` at a21's fix commit
`9480e9de` with build `C:\dgps4-a54\work\build-a54fix21` (Release, tests OFF)
was used only for the before/after runtime witness.

## Findings

### OPEN critical #1 (behavioral parity) — `IsFamOverkill` ignores the player-busted `status+0x120` gate; port over-awards coins on BustBoth

Original exe disassembly (my independent Capstone dump,
`final/original_exe_disasm_agent54_final.txt`):

```
IsFamOverkill 0x144df26b0:
  0x144df2724: mov rcx, qword ptr [rdi + 0xb0]      ; player object
  0x144df2730: mov rdx, qword ptr [rcx + 0x340]     ; DrinkerStatus
  0x144df273c: cmp byte ptr [rdx + 0x120], 0        ; player busted flag
  0x144df2743: je  0x144df2749
  0x144df2745: mov dl, 1
  0x144df2747: jmp 0x144df274b
  0x144df2749: xor dl, dl
  ...
  0x144df275f: cmp esi, eax                         ; excess vs margin
  0x144df2761: jl  0x144df2779
  0x144df2763: test dl, dl
  0x144df2765: jne 0x144df2779                      ; player busted -> return false
  0x144df2767: mov al, 1
  0x144df2779: xor al, al
CalcVictoryCoinReward 0x144ded2b0:
  0x144ded350: call 0x144df26b0
  0x144ded355: test al, al
  0x144ded357: je  0x144ded3a1                      ; no overkill bonus when false
  0x144ded359: ... GetExcessAlcohol(Fam) * Rule.OverkillCoinPerAlcohol(+0xf0, CDO 5)
```

So the original returns **false** from `IsFamOverkill` whenever the player's
live `DrinkerStatus.byte[+0x120]` is non-zero (player busted in this Cheer),
even when Fam excess `>= Rule.OverkillAlcoholMargin (+0xec, CDO 10)`, and
`CalcVictoryCoinReward` then skips the `+5 * excess` overkill term at
`0x144ded357`.

Port `af2ddd78` still hardcodes the gate open and evaluates overkill before
computing the bust flags:

- `src/gameplay/scoring.cpp:1886-1887`
  (`status_obj["byte_0x120"] = 0` before `rec::calc_victory_coin_reward`) and
  `src/gameplay/scoring.cpp:2151-2152` (`status_obj["byte_0x120"] = 0` before
  `rec::is_fam_overkill` in `evaluate_overkill`).
- `src/gameplay/main_game_session.cpp:2203` calls `evaluate_overkill(...)`
  before `player_busted = is_bust_outcome(player_app.outcome)` at `:2242`;
  `OverkillEvaluation`/`VictoryCoinInput` carry no player-busted input.

Independent runtime witness (`final/overkill_probe_agent54.cpp` +
`final/run_overkill_probe_agent54.ps1`, linked against the fresh candidate
build's real `dg_gameplay_session` library via `tests/gameplay/session_test_helpers.h`):

| scenario | final `af2ddd78` | a21 fix tree `9480e9de` | original exe requirement |
|---|---|---|---|
| BustBoth, player busted (15/14), Fam 16/6, excess 10, margin 10 | `overkill=true`, excess 10, `victory_coin base=112 coins=112` | `overkill=false`, excess 0, `base=62 coins=62` | player byte +0x120 != 0 -> `IsFamOverkill=false`, no +5*10 -> base 62, coins 62 |
| control: BustBartender, player alive 11/14, Fam 16/6 excess 10 | `overkill=true` excess 10, `base=104 coins=104` | identical | overkill allowed (player not busted) |

Evidence: `final/overkill_player_busted_probe_final.json` (4,217 B, sha256
`b7c44526d1aee08e323e0592ad3abd7a0a14186a43aad1de75058885ad2384b8`) and
`final/overkill_player_busted_probe_fix21.json` (4,211 B, sha256
`5276ac2ac2b6e5fbe4298e4f0abc586d8053b725fc2a29c86d248aabc7d35134`), with
probe source `final/overkill_probe_agent54.cpp` (7,614 B, sha256
`0a8ac965d0e2ad223bd9ca91ba10113eb2e4707ffdfbbfbc6547ef6435c19105`) and
runner `final/run_overkill_probe_agent54.ps1` (3,059 B).
On the `af2ddd78` vector the port awards 112 coins where the original awards
62 (over-award 50 coins = 5 * 10); any other vector where a busted player
coincides with Fam excess >= 10 is over-awarded by
`VictoryCoinMultiplier * 5 * excess` (e.g. the 826 vs 266 base / 1,652 vs 532
coins case from a31's larger scenario, a 1,120-coin over-award).

Unmerged fixes that close this finding: a21 `9480e9de`, a16 `1a51af47`,
a47 `fc513d31` (all add the player-busted flag through
`OverkillEvaluation`/`VictoryCoinInput` and a regression test such as
`fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`). None is an
ancestor of `af2ddd78`.

### OPEN critical #2 (behavioral parity) — WB_GameOver Retry calls `reset_progress_for_new_game()` unconditionally before the retry-save transition

Original `ResetProgressForNewGame 0x144e106f0` (my Capstone dump,
`final/original_exe_disasm_agent54_final.txt`) early-returns for the
retry-restore branches **before** the new-game rebuild at `0x144e10ca9`:

```
0x144e106f0: push rbp ...
0x144e1071a: mov rcx, rdi        ; Challenge tail -> 0x144e0e970
0x144e10727: jmp 0x144e0e970
0x144e10733: jne 0x144e1152d     ; Blocked -> xor al,al; ret
0x144e10740: jne 0x144e1152d
0x144e10773: mov al, 1           ; PendingToken1b0 -> return true
0x144e1082f: mov al, 1           ; ConsumedContinue / RestoredLastBattle -> return true
0x144e10ca4: jmp 0x144e1082f
0x144e10859: je  0x144e10ca9     ; only ClearedToNewGame reaches rebuild
0x144e10ca9: mov qword ptr [rdi + 0x1c8], rsi   ; fresh save rebuild
```

`bHasWonAgainstFam` (save `+0x1b8`) is only cleared by the rebuild path; the
Challenge tail explicitly sets it to 1 (`0x144e0ea8a`).

Port `af2ddd78` `src/gameplay/main_game_session.cpp:2968` calls
`ctx.progress->reset_progress_for_new_game()` unconditionally, then applies
`RetrySaveState::reset_progress_for_new_game()` afterwards at `:2980-2981`.
That resets LP/coins/`fam_won` on retry-restore branches
(PendingToken1b0/ConsumedContinue/RestoredLastBattle/Blocked) where the
original preserves the saved progress.

Independent re-run of agent-49's audit tool (extracted read-only from
`33532a05:tools/parity/fix12_agent49_retry_branch_progress_audit.py`) against
`af2ddd78`: **66/69, verdict FAIL** — failing checks
`source.apply_helper_present`, `source.rebuild_gate_found`,
`source.header_comment_corrected` (`final/a49_retry_branch_final.{txt,json}`).
Unmerged fix: a49 `33532a05` (gates the reset on `RetryResetBranch::
ClearedToNewGame` or the Challenge-success rebuild and marks Fam won after the
Challenge rebuild). Not an ancestor of `af2ddd78`.

### OPEN medium #3 (telemetry parity) — `gameplay_endings_recorded` is a lifetime counter, not a per-launch delta

`src/ps4_app/runtime_engine.cpp` (launch_gameplay) sets
`status.gameplay_endings_recorded = runtime_save != nullptr ?
runtime_save->new_endings_recorded() : routed.count_kind("achieve_ending")`
after routing this launch's script events, while `RuntimeSaveService` lives
on the shared `EventRouter` for the whole engine session. On a second
launch/retry in the same process the raw lifetime count is reported again
even though the original `AchieveEnding` impl `0x144e051a0` dedup-skips
already-recorded endings (0 new endings that launch). Unmerged fix: a2
`f512a599` snapshots `new_endings_recorded()` before routing and reports the
delta; not in `af2ddd78` (confirmed by reading the final source and a2's
diff).

### OPEN tooling/evidence hygiene #4 — a28 abort audit and its committed evidence are stale on the final tree

`python tools\gameplay\fix12a_agent28_abort_callback_audit.py` on `af2ddd78`
returns **44/45, rc=1**, failing `gameover_callbacks_shared_completion`
(`final/a28_fresh.{txt,json}`): the audit still expects a 5-argument
`CS_Battle_GameOver` call, but the final tree's `GameOverState`
(`src/gameplay/main_game_session.cpp:3095-3096`) passes the F5 6-argument form
`ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done, on_done)`
(async=true, complete/abort/failed all `on_done`), matching the original Kismet
shared `@508` completion block. The committed
`reports/evidence/fix12a/agent-25/a28_abort_audit.json` still records 45/45
with line 2825/5 args from an older tree. The behavioral final source is
correct here; the audit + committed evidence must be refreshed. a53's
adaptation (`8b66e48d`, extracted read-only and run on `af2ddd78`) reports
**45/45 PASS** (`final/a28_patched_check_final.{txt,json}`). Patch also on
a33 `433895ca`.

### OPEN tooling hygiene #5 — `tools/gameplay/fix12_lifecycle_probe` no longer compiles against the final tree

Compiling `tools/gameplay/fix12_lifecycle_probe/fix12_lifecycle_probe.cpp`
against `af2ddd78` fails with 3 distinct errors
(`final/lifecycle_probe_compile_errors_final.txt`):
`ProgressSnapshot` has no member `initial_lp` (line 348),
`MainGameSession` has no member `enter_ending` (line 398), and
`RecordingPresentation` is abstract (missing the new pure-virtual
`PresentationService` member). Its "61 checks / 61 pass" expectation
therefore cannot be reproduced on the final tree; it is a stale helper
artifact in the tree and should be updated or removed.

### OPEN tooling hygiene #6 — unmerged helper corrections/tools

`git merge-base --is-ancestor 2d999c83 af2ddd78` = false: a13's corrected
fix12b report (`growth_is_level_up_only` do-not-wire) and
`tools/gameplay/check_duplicate_dg_tests.py` are not in the final tree. My
own independent scan of `tests/**/*.cpp` on `af2ddd78` found 143 files, 459
`DG_TEST(...)` definitions, 459 distinct names, 0 duplicates, so no duplicate
test remains; only the tool/correction commit is missing. a16's
`fix12a_agent16_overkill_busted_audit.py` is likewise absent (covered by
finding #1 if a16's fix is merged).

### Helper artifacts re-verified on `af2ddd78` (CLOSED/verified)

- a53 F2 `MarkFamWon` polarity audit: **36/36 PASS** (`final/a53_polarity.json`).
- a52 polarity bridge audit: **42/42 PASS** (`final/a52_bridge.json`).
- a57 overkill exe audit: **8/8 PASS** (`final/a57_overkill_exe.json`,
  includes `is_fam_overkill_player_status_byte_0x120_must_be_zero`).
- My `B_BUST_BRANCH` CFG work (`tools/parity/fix12_agent54_bust_player_cfg.py`,
  `tests/parity/test_fix12_agent54_bust_player_cfg.py`, evidence under
  `reports/evidence/fix12/agent-54/`) is present in `af2ddd78` via merged
  prior helper commit `e3ca61d8` (a57 `c378932c` pinned the probe JSON as a
  byte-exact CRLF fixture); unit tests pass **9/9 OK** here
  (`final/agent54_cfg_tests_final.txt`).

### Owner claims reproduced (all PASS)

Fresh build, ctest 205/205, session 69/69, pins 40/0, r15 598/153 with both
hashes, p20 770/768/106,429 B / `a079ce1b...`, par03 boundary 171/171 + 7/7,
par03 independent exe audit 216/216, pin audit PASS, parity unittest 407 OK
(skipped=4). Details in Verification below.

### BLOCKED (unchanged, host-only verification)

Live original-game runtime capture (`B_RUNTIME_CAPTURE`), `B_BP_BYTECODE`
cross-checks, `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, and PS4 console
hardware runs (0/12) remain blocked: this RDP has no console/capture
harness. No hardware PASS is claimed. The external `Start CoinFlip` trigger
residual from my earlier CFG report remains blocked on the same capture.

## Changes

No game source change by a54 in this round. Added on helper branch
`agent-54/help-fix12` on top of `af2ddd78`:

- `reports/helpers/fix12-final-agent-54.md` (this report).
- A pointer section appended to `reports/helpers/fix12-agent-54.md`.
- `reports/evidence/fix12/agent-54/final/`: independent fresh-build/audit
  outputs, my overkill runtime probe source + scripts + before/after JSONs,
  my original-exe disassembly dump, `final_verification_summary.json`, and
  re-runs of the existing helper audits listed above.

Fix branches to merge before `fix12` `done` (already existing, unmerged):
a21 `9480e9de` (or a16 `1a51af47` / a47 `fc513d31`) for finding #1; a49
`33532a05` for finding #2; a2 `f512a599` for finding #3; a53 `8b66e48d` (or
a33 `433895ca`) for the stale a28 audit; a13 `2d999c83` for the fix12b
correction + duplicate-test checker. Refresh `load`/`session` pins only if
the merged fixes change them (run
`python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir <fresh>
--refresh` only if stale).

## Verification

All commands run on freshly checked-out `af2ddd78` in
`C:\dgps4-a54\work\wt-a54final` with fresh build
`C:\dgps4-a54\work\build-a54final` unless noted. Raw outputs are in
`reports/evidence/fix12/agent-54/final/`.

| check | command | result |
|---|---|---|
| fresh configure + Release build | `cmake -S . -B C:\dgps4-a54\work\build-a54final -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DCMAKE_MAKE_PROGRAM=C:/ProgramData/chocolatey/bin/ninja.exe -DDG_BUILD_TESTS=ON` then `ninja -C ... -j 4` | **rc=0** (log ends `[672/673] Linking CXX executable bin\dg_p20_edge_flows_tests.exe`, no errors) |
| full ctest | `ctest --test-dir C:\dgps4-a54\work\build-a54final --output-on-failure -j 4` | **100% tests passed out of 205** (0 failed), 54.41 s — `ctest_final.txt` |
| session tests | `C:\dgps4-a54\work\build-a54final\bin\dg_gameplay_session_tests.exe` | **Summary: 69/69 tests passed, 0 failed checks** — `session_tests_final.txt` |
| parity python suite | `python -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 407 tests in 149.044s, OK (skipped=4)** — `unittest_parity_final.txt` (the captured stderr shows the Windows-only capture helper skips: window listing / window capture / desktop capture) |
| pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a54\work\build-a54final --json-out ...` | **rc=0, verdict PASS, pins: 40 checked, 0 stale/missing**, 10 advisory legacy literals — `pin_consistency_final.{txt,json}` |
| r15 full_round seed 20261229 | `bin\dg_gameplay_session_trace.exe full_round --seed 20261229` | **598 entries, 153 ticks, hash `84d8b725fc947348`**, sha256 `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`, 37,580 B — `r15_full_round_summary_final.txt` |
| r15 full_round seed 12345 | `bin\dg_gameplay_session_trace.exe full_round --seed 12345` | **598 entries, 153 ticks, hash `e8295db5d337a882`**, sha256 `d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`, 37,580 B — `r15_full_round_seed12345_summary_final.txt` |
| p20 fresh playthrough x2 (+3rd determinism) | `bin\dg_playthrough.exe --repo-root . --out <dir> --trace <dir>\trace.jsonl --summary <dir>\summary.json` twice + `p20_trace_tool.py determinism` over 3 files | both `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`, 106,429 B; **determinism identical=true** — `p20_determinism_fresh.txt` |
| p20 trace validate / golden / run_parity | `p20_trace_tool.py validate --expect-sha256 a079... --expect-bytes 106429`; `check-golden`; `run_parity.py validate` | all **PASS/VALID**, 770 records, all 12 screens — `p20_*_final.txt` |
| p20 agent-31 acceptance | `python tools\parity\p20_agent31_acceptance.py run --runner-cmd '["...dg_playthrough.exe","--repo-root","{repo}","--out","{out}"]' --runs 2` | **PASS** (runs_completed, determinism, acceptance_all_runs; identical `a079ce1b...`, 106,429 B) — `p20_agent31_acceptance_final.{txt,json}` |
| p20 agent-9 host integration | `python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe ... --boot-harness-exe ... --build-dir ... --work-dir ... --out ...` | **PASS checks=10 failed=[] skipped=[] gaps=[]** sha256 `a079ce1b...`, 770 records — `p20_agent9_final.txt` |
| p20 agent-35 acceptance audit | `python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary ...\dg_playthrough.exe --out ... --json` | **verdict PASS** — `p20_agent35_audit_final.txt` |
| p20 agent-47 scoring flow | `python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl` | **79/79 PASS** — `p20_agent47_final.txt` |
| p20 agent-21 reference flow | `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --build-dir ... --output ... --evidence ...` | 818 records, 146,463 B, sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`, runs=2 deterministic=true, **63/63 checks passed** — `p20_reference_flow_final.txt` |
| AV cue table | `python tools\parity\p20_build_av_cue_table.py --check` | **OK** sha256 `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`, 25,213 B — `p20_av_cue_check_final.txt` |
| par03 boundary audit | `python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness C:\dgps4-a54\work\build-a54final\bin\dg_p16_agent5_scoring_conformance.exe --out ...` | **vectors=171 checks=178 boundary=171/171 pass, defect_probes_fixed=7/7, open=0, verdict=BOUNDARY_PASS** — `par03_boundary_final.txt` |
| par03 independent exe audit | `python tools\parity\par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data --out ...` | **checks=216 passed=216 failed=0 verdict=PASS** — `par03_independent_exe_audit_final.txt` |
| p07 scoring validation | `python tools\gameplay\p07_validate.py --exe <orig>` | vectors 476/476, constants 111/111, exe 88/88 + data_checks 14/14, **OVERALL PASS** — `p07_validate_final.txt` |
| script command spec | `python tools\parity\fix12_script_command_spec.py --repo . --exe <orig> --quiet` | **PASS: 81 script checks, 7 exe checks** — `script_command_spec_final.txt` |
| my BustPlayer CFG tests | `python tests\parity\test_fix12_agent54_bust_player_cfg.py -v` | **Ran 9 tests, OK** (0.17 s, includes byte-deterministic tool rerun) — `agent54_cfg_tests_final.txt` |
| helper audits rerun | a53 polarity / a52 bridge / a57 overkill exe | 36/36 PASS, 42/42 PASS, 8/8 PASS — JSONs in evidence |
| a28 abort audit (as committed in tree) | `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...` | **44/45 rc=1** — FAIL `gameover_callbacks_shared_completion` (`complete=on_done aborted=on_done`) — `a28_fresh.{txt,json}` |
| a28 abort audit (a53 8b66e48d patch, read-only copy) | run against `af2ddd78` | **45/45 PASS** — `a28_patched_check_final.{txt,json}` |
| a49 retry-branch audit (tool from `33532a05`, read-only) | run against `af2ddd78` | **66/69 FAIL** — `a49_retry_branch_final.{txt,json}` |
| lifecycle probe (as committed in tree) | `tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir ... -CandidateRoot ...` | **compile failed rc=1** (3 error sites: `initial_lp`, `enter_ending`, abstract `RecordingPresentation`) — `lifecycle_probe_compile_errors_final.txt` |
| my overkill runtime witness | `powershell -File final\run_overkill_probe_agent54.ps1 -BuildDir ... -CandidateRoot ... -OutJson ...` (final tree and a21 fix tree, fresh builds) | final: BustBoth player-busted `overkill=true base=112 coins=112`; a21 `9480e9de`: `overkill=false base=62 coins=62`; player-alive control unchanged (104/104) — `overkill_player_busted_probe_{final,fix21}.json` |
| original exe disassembly | Capstone dump of `0x144df26b0`, `0x144ded2b0`, `0x144e106f0` | `original_exe_disasm_agent54_final.txt` |
| duplicate DG_TEST scan | Python regex scan of `tests/**/*.cpp` | 143 files, 459 tests, 459 distinct, **0 duplicates** |

Owner-claim delta: the owner's table cites the same numbers; my parity
unittest run reports 407 tests OK (skipped=4) in 149.0 s, identical outcome.

## Handoff / Next steps

1. **Owner agent-20 / integrator:** do not record `fix12` `done` or merge
   `af2ddd78` to main while OPEN critical #1 (`IsFamOverkill` player-busted
   gate) and #2 (unconditional `ResetProgressForNewGame` on Retry) remain.
   Merge the existing helper fix branches (or equivalent):
   - #1: a21 `9480e9de` / a16 `1a51af47` / a47 `fc513d31`; re-run my probe —
     on BustBoth player-busted excess 10 it must print
     `overkill=false ... base=62 coins=62` and the player-alive control must
     stay `overkill=true ... 104/104`.
   - #2: a49 `33532a05`; re-run a49 audit — it must reach 69/69 and the
     `handle_wb_gameover_navigation` baseline reset must only run on
     `ClearedToNewGame` / Challenge-success rebuild.
   - #3: a2 `f512a599` (`gameplay_endings_recorded` per-launch delta).
   - #4: refresh the a28 audit + committed evidence (patch on a53 `8b66e48d`
     or a33 `433895ca`) so `fix12a_agent28_abort_callback_audit.py` reports
     45/45 on the final tree.
   - #5: fix or delete the stale `tools/gameplay/fix12_lifecycle_probe/` so
     every tool committed to the tree builds; #6: merge a13 `2d999c83`
     (corrected fix12b report + `check_duplicate_dg_tests.py`).
2. **Re-verification after fixes:** fresh checkout + fresh Release build,
   full `ctest`, session tests, `fix12_pin_consistency_audit.py` (refresh
   only if stale), my overkill probe, a49 audit, a28 audit, p20 golden. None
   of #1-#3 changes the current r15/p20 pins (the full round has the player
   alive at BustBartender and the p20 Retry fires once on a new game), but
   confirm with the pin audit rather than assuming.
3. **BLOCKED residuals (unchanged):** live original runtime capture
   (`B_RUNTIME_CAPTURE`), `B_BP_BYTECODE` cross-checks,
   `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, PS4 console hardware 0/12.
   Host-side verification only; no console/hardware claim is made.
