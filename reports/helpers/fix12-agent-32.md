# fix12 helper agent-32 — independent verification of af2ddd78 + original-exe F2 proof + reviewed preview integration

## Summary

Independent HELPER review of owner `agent-20/fix12` head `af2ddd78` (the final
report commit on source tree `5cb71c28` / `7e1e29a8`), performed against a fresh
Release build (`work\a32-fix12-base`) and a fresh extraction of the original
shipping exe (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 bytes, image base `0x140000000`).

Original baseline `af2ddd78` reproduces green on the host suite: fresh build exit
0, ctest **205/205**, `dg_gameplay_session_tests` **69/69**, pin audit **PASS
(40 pins, 0 stale)**, par03 boundary **171/171 + 7/7**, par03 independent exe
**216/216**, p07 **OVERALL PASS**, p20 traces/golden/determinism PASS
(`a079ce1b...`, 770 records, 106,429 B), a31 acceptance PASS, a9 host 10/10, a47
79/79, a35 PASS, reference flow 818 records / `e11f4bbe...` / 63 checks, parity
unittests **407 OK (skipped=4)**.

However, baseline `af2ddd78` has **confirmed defects** that helpers found and
fixed only on helper branches (not merged by the owner yet):

- **F2 `IsFamOverkill` player-busted gate is still wrong on `af2ddd78`.** I
  independently disassembled the original exe and built my own session probe:
  `BustBoth` pays **123 coins** on `af2ddd78` (overkill bonus applied while the
  player is busted); original semantics pay **68**. With helper a21's fix
  (`9480e9de`) the preview pays **68**, `BustBartender` stays **91**, and Safe
  stays 0.
- a28 abort-callback audit is **44/45 FAIL** on `af2ddd78` (stale 5-arg
  `CS_Battle_GameOver` expectation vs merged fix12b 6-arg routing).
- a49 retry `ResetProgressForNewGame` branch gating is absent on `af2ddd78`
  (source-level audit **66/69 FAIL**).

I built a reviewed integration preview on branch `agent-32/help-fix12` =
`af2ddd78` + six cherry-picked helper commits (a21, a14, a2, a33, a13, a49) and
re-ran the full suite from a fresh Release build (`work\a32-fix12-preview`):
**ctest 205/205, session 71/71, pins unchanged (40/0 stale, r15 598 entries/153
ticks/`84d8b725fc947348`, p20 `a079ce1b...`), all original-exe audits PASS,
a28 45/45, a49 audit 72/72, duplicate-DG_TEST guard 461 tests / 0 duplicates,
parity unittests 407 OK (skipped=4).** PS4 console / live-capture verification
remains truthfully BLOCKED/PENDING; only host/static original-exe checks were
performed.

## Findings

### 1. F2 `IsFamOverkill` player-busted (`+0x120`) gate — real defect on `af2ddd78`

Independent disassembly by agent-32 (`original_exe/disasm_original_isfamoverkill.py`;
capstone 5.0.7 + pefile 2024.8.26):

- `IsFamOverkill 0x144df26b0`:
  - `0x144df273c cmp byte ptr [rdx + 0x120], 0` (player DrinkerStatus byte)
  - `0x144df2743 je 0x144df2749`; `0x144df2745 mov dl, 1`; `0x144df2749 xor dl, dl`
  - `0x144df2763 test dl, dl`; `0x144df2765 jne 0x144df2779` (false when the
    player-busted byte `+0x120` is non-zero)
- `CalcVictoryCoinReward 0x144ded2b0`:
  - `0x144ded349 imul rbp, rcx` (base = multiplier * (player + Fam alcohol))
  - `0x144ded350 call 0x144df26b0`; `0x144ded355 test al, al`;
    `0x144ded357 je 0x144ded3a1`
  - overkill bonus only when true: `0x144ded367 call 0x144daa4d0`
    (GetExcessAlcohol) + `0x144ded393 imul rcx, rax` (rule `+0xf0` * excess)

On `af2ddd78`, `src/gameplay/scoring.cpp` hardcoded the port's player status
byte `+0x120` to `0`, and `CheerState::on_enter` evaluated overkill before
computing `player_busted`, so `BustBoth` (player 17/14, Fam 17/6, excess 11,
score 34) received `2*34 + 5*11 = 123` instead of `68`.

Agent-32 probe (`probe/a32_bustboth_overkill_probe.cpp`, compiled from the
`dg_gameplay_session_tests` Ninja flags against each build):

| case | baseline `af2ddd78` | preview (a21 fix) | original-exe logic |
| --- | --- | --- | --- |
| BustBoth (17/14, 17/6) | `overkill=true excess=11 base=123 coins=123` | `overkill=false excess=0 base=68 coins=68` | 68 (no bonus, player busted) |
| BustBartender (1/14, 17/6) | `base=91 coins=91` | `base=91 coins=91` | 91 (2*18 + 5*11) |
| Safe (1/14, 1/6) | 0 coins | 0 coins | 0 |

The fix (`9480e9de`) threads `player_busted` through `evaluate_overkill` /
`VictoryCoinInput` / `apply_fam_overkill` / `apply_battle_overkill` /
`runtime_engine` and adds regression test
`fix12_p86_bustboth_player_busted_suppresses_overkill_coin_bonus`. Pins did not
move because no committed trace hits BustBoth with overkill margin (verified:
pin audit 40/0 stale on preview; p20 sha256 `a079ce1b...`; a19 result-command
audit trace hash `84d8b725fc947348`).

### 2. `a28` abort-callback audit stale on `af2ddd78` (44/45)

`python tools\gameplay\fix12a_agent28_abort_callback_audit.py` on `af2ddd78`:
`44/45 checks passed`, failing
`[FAIL] gameover_callbacks_shared_completion: complete=on_done aborted=on_done`
(the tool expected the pre-merge 5-arg `CS_Battle_GameOver` call; merged fix12b
routes the 6th `on_failed=on_done` argument). Helper a33's commit `433895ca`
updates the audit to accept the final 6-arg routing; on the preview it reports
**45/45 PASS**.

### 3. `a49` retry `ResetProgressForNewGame` branch gating absent on `af2ddd78`

Running `fix12_agent49_retry_branch_progress_audit.py --exe <orig> --repo-root
<af2ddd78 worktree>` gives **66/69, VERDICT FAIL** (missing apply helper, missing
rebuild gate, uncorrected header comment). Per the a49 original-exe audit,
`ResetProgressForNewGame 0x144e106f0` only rebuilds the save on
`ClearedToNewGame`, and the `Challenge` tail writes `save+0x1b8=1`
(`0x144e0ea8a`); `Blocked` / `PendingToken1b0` / `ConsumedContinue` /
`RestoredLastBattle` early-return before the rebuild and must preserve the
progress baseline / `fam_won`. On the preview (commit `33532a05`), the audit is
**72/72 PASS** and the new session test
`fix12_agent49_retry_branches_preserve_progress_baseline` passes (session suite
69 -> 71 tests). Conflict resolution notes are in Changes below.

### 4. Unmerged helper fixes now included and verified on preview

- a14 `5c0b84ec`: `parse_int32_token` for `AchievedEndingIDs` tokens in
  `search_runtime.cpp` and persist-failure truthfulness in
  `RuntimeEngine::Impl::launch_gameplay` (fails launch when
  `search_runtime->persist()` fails instead of reporting
  `gameplay_progress_written_back=true`). `dg_fix12_agent9_saved_progress_bridge_tests`
  passed in ctest (205/205); a9 saved-progress audit 26/26 PASS.
- a2 `f512a599`: `gameplay_endings_recorded` is now a per-launch delta of
  `RuntimeSaveService::new_endings_recorded()`; runtime engine tests pass;
  original `AchieveEnding` dedup semantics unchanged.
- a13 `2d999c83`: `tools/gameplay/check_duplicate_dg_tests.py` (143 files, 461
  tests, 461 distinct names, 0 duplicates PASS) and corrected
  `reports/tasks/fix12b.md` (documents the corrected `IsLevelUpOnly` evidence:
  do NOT wire `ShowLevelUp`).
- a21/a33/a49 as above.

### 5. Documentation / tooling residuals still on owner head `af2ddd78`

- `reports/tasks/fix12.md:209` (Handoff) still says "wire `ShowGrowthScreen` /
  `growth_is_level_up_only`", which contradicts the corrected fix12b evidence
  (`ShowLevelUp`/`ShowGrowthScreen` are not referenced by the result scripts and
  wiring `ShowLevelUp` into `growth_is_level_up_only` would break pinned result
  flow). Owner should reconcile this line before merge.
- `reports/tasks/fix12.md:215-217` still contains the placeholder
  "Independent helper re-verification — _Pending helper response on final tree
  `5cb71c28`_"; it must be replaced with the actual helper evidence before
  `done`.
- `python bin\fleet-board.py show fix12` crashes with
  `AttributeError: 'list' object has no attribute 'strip'` (the `brief` field
  is a list in `board/tasks.json`); `list --json` works. Harness tooling issue,
  not a game-tree defect.
- `tools/parity/fix12_agent22c_retry_witness_ledger.py` invoked without
  `--ctest-output` prints `PROBLEM: C++ witness line not observed`; with the
  session-test log (`--ctest-output ...session_tests.txt`, as in the committed
  agent22c evidence) it reports PASS. Operational, not a tree defect.
- `fix12_agent40_retry_writers_probe.py --check-offline` implies `--skip-exe`;
  for the original-exe check run `--check` only (preview: CHECK PASS, named
  7/7, byte anchors 115/115, call checks 19/19, pdata 9/9, xrefs 10/10,
  writer_scan 10/10).
- a43 conformance on preview: probe summary 197 MATCH; C++ vs exe 193 MATCH, 0
  mismatches, 5 documented non-contractual `register_residual` early-out rax
  cases (same as owner report).

### 6. Blocks unchanged

B_RUNTIME_CAPTURE (live original/console capture, RandomBool stream/seed
equivalence, external Start CoinFlip trigger, T26 PopCoin timing),
B_RETRY_OPTION_BYTES, B_BP_BYTECODE, B_SHOW_GROWTH_LEFT, Ending_02
`CS_EVENT_100_00`, and **PS4 hardware 0/12** remain BLOCKED/PENDING. Nothing in
this report claims console or live-capture verification.

## Changes

Branch `agent-32/help-fix12` (pushed with `python bin\ps4-git.py deliver 32
fix12 ...`): `af2ddd78` + six commits:

1. `01c67e5d` cherry-pick `9480e9de` (a21 F2 player-busted overkill gate fix,
   tests + evidence).
2. `beea36e4` cherry-pick `5c0b84ec` (a14 int32 ending token round-trip +
   persist-failure writeback truthfulness, a52 audit update).
3. `5f8ab45b` cherry-pick `f512a599` (a2 per-launch endings delta).
4. `99a67528` cherry-pick `433895ca` (a33 a28 abort audit accepts 6-arg
   GameOver routing).
5. `2ebe2d18` cherry-pick `2d999c83` (a13 duplicate-DG_TEST guard +
   corrected fix12b report; conflict in `reports/tasks/fix12b.md` resolved to
   a13's corrected version).
6. `f84f6f09` cherry-pick `33532a05` (a49 retry reset gating + exe audit tool
   and evidence). Conflicts resolved by agent-32:
   - `src/gameplay/main_game_session.cpp`: kept a49's
     `RetryStateApplication apply_retry_save_state()` helper and gated
     `handle_wb_gameover_navigation` retry block; removed the duplicate HEAD
     inline `RetrySaveState` reset/record block.
   - `tests/gameplay/test_main_game_session_results.cpp`: restored HEAD
     (kept a21's `fix12a_result_script_command_order_matches_decoded` tests)
     and appended a49's `fix12_agent49_retry_branches_preserve_progress_baseline`
     test at the end of the file.
   - `tests/gameplay/test_story_script_runner.cpp`: took corrected comment
     text (598 entries / `84d8b725fc947348`).
   - `analysis/parity/p20_agent31_full_run_acceptance.json` and
     `analysis/parity/p20_agent9_host_integration.json`: kept owner `af2ddd78`
     pins; both re-verified byte-identical on the preview.

New evidence committed under `reports/evidence/fix12/agent-32/` (94 files,
~915 KB, see its `README.md`): independent original-exe disassembly script +
JSON + text, probe source/build script + baseline/preview outputs, baseline and
preview verification logs, static audit logs, and `commits.txt`. No original
game binaries or media are committed.

## Verification

Toolchain: MinGW g++ 14.2.0, CMake 3.31.6, Ninja, Python 3.12.10, capstone
5.0.7, pefile 2024.8.26. Fresh build dirs `work\a32-fix12-base` (baseline) and
`work\a32-fix12-preview` (preview); both configure + `ninja -j 8` exit 0.

| check | baseline `af2ddd78` | preview `agent-32/help-fix12` |
| --- | --- | --- |
| ctest | 205/205 passed (18.3 s) | 205/205 passed (17.2 s) |
| `dg_gameplay_session_tests.exe` | 69/69 | **71/71** |
| pin consistency audit | PASS, 40 checked, 0 stale | PASS, 40 checked, 0 stale |
| r15 full round (via pins/session) | 598 / 153 / `84d8b725fc947348` | unchanged |
| par03 boundary | 171/171 + 7/7, BOUNDARY_PASS | unchanged |
| par03 independent exe | 216/216 PASS | unchanged |
| p07 validate --exe | OVERALL PASS | OVERALL PASS |
| p20 trace validate / golden / determinism | PASS, `a079ce1b...`, 770 / 106,429 B | unchanged; fresh x2 identical |
| p20 agent31 acceptance | PASS, 2 runs identical | PASS, 2 runs identical |
| p20 agent9 host integration | 10/10 checks | 10/10 checks |
| p20 agent47 scoring flow | 79/79 PASS | 79/79 PASS |
| p20 agent35 acceptance | PASS | PASS |
| reference flow | 818 / 146,463 B / `e11f4bbe...` / 63 checks | unchanged |
| parity unittest | 407 OK (skipped=4) | 407 OK (skipped=4) |
| a28 abort callback audit | 44/45 FAIL | **45/45 PASS** |
| a52 polarity/bridge audit | 42/42 PASS | 42/42 PASS |
| a49 retry branch audit (exe+source) | 66/69 FAIL | **72/72 PASS** |
| BustBoth overkill coin probe | 123 coins (wrong) | **68 coins** (orig logic) |
| duplicate DG_TEST guard | (tool absent) | 461 tests, 0 duplicates PASS |

Preview-only static/original-exe audits: a57 overkill exe 8/8, a57 overkill
branch 17/17, a57 event id PASS, a6 coin flow 93/93, a19 result commands 7
checks 0 mismatches, a56 restart 8/8, a53 polarity 36/36, a49 ending fade
22/22, a22 retry options VERDICT PASS, a40 full exe check PASS, f5 evidence
154/154, cond_default 11/11 offline + 7/7 exe, script_command_spec 81/81 + 7/7,
a43 193 MATCH / 0 mismatches (5 documented register residuals), a9 saved
progress 26/26, av cue table OK, a22c witness ledger PASS (run with
`--ctest-output reports/evidence/fix12/agent-32/preview/session_tests.txt`).

## Handoff / Next steps

- **Owner a20:** merge the six commits of `agent-32/help-fix12` into
  `agent-20/fix12` (they apply on top of `af2ddd78` cleanly as cherry-picks or
  `git merge agent-32/help-fix12`), fix the `reports/tasks/fix12.md:209`
  `ShowGrowthScreen`/`growth_is_level_up_only` wording, and replace the
  `Independent helper re-verification` placeholder with the evidence above.
  After merging, re-run `fix12_pin_consistency_audit.py`, ctest, session tests
  and p20 checks; pins are expected to stay unchanged (measured on preview:
  40 checked, 0 stale; p20 sha256 `a079ce1b...`).
- Minimum code-fix subset if a smaller merge is preferred: `9480e9de` (a21 F2),
  `5c0b84ec` (a14), `f512a599` (a2), `433895ca` (a33), `33532a05` (a49);
  `2d999c83` brings the duplicate-test guard and corrected fix12b report.
- **PS4 console / live capture residuals remain BLOCKED** (B_RUNTIME_CAPTURE,
  B_RETRY_OPTION_BYTES, B_BP_BYTECODE, B_SHOW_GROWTH_LEFT, PS4 hardware 0/12);
  do not mark hardware parity done from host evidence.
- After fix12 closes, agent-32 continues with assigned big-team rows
  (`P93-41` / `P95-24`) and the parity queue.
