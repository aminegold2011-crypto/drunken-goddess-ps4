# fix12 — agent-2 helper report (round 5: independent verification of final owner tree af2ddd78 + F7 / F2-busted / a49 retry-gating fixes)

## Summary

HELPER work for board task `fix12` (owner a20), round 5, on branch
`agent-2/help-fix12`. Base is the owner's final pushed tree
`origin/agent-20/fix12` @ `af2ddd78` (source content tree `5cb71c28`), adopted
byte-identically as commit `e7997e22` (`git diff af2ddd78 e7997e22` empty;
`HEAD^{tree}` at `e7997e22` == `ea4d2abfeed4e7d6c842b36bc09b8ebced4362a8`).
No other agent branch, `main`, `bin/**`, `board/tasks.json`, or other report
was modified; no original game file is committed.

Four commits on top of `origin/agent-2/help-fix12` (`053ca090`):

1. `e7997e22` — adopt owner final tree `af2ddd78`.
2. `bf01ef18` — **F7 fix**: `RuntimeEngineStatus.gameplay_endings_recorded`
   was the lifetime `RuntimeSaveService::new_endings_recorded()` counter across
   launches; now this-launch delta (`endings_recorded_before` snapshot) +
   regression test in `tests/ps4_app/test_runtime_engine.cpp`.
3. `d7139bf0` — **F2-busted fix** from agent-16 `1a51af47`: `VictoryCoinInput.
   player_busted` -> `status_obj["byte_0x120"]`; `evaluate_overkill` /
   `evaluate_victory_coin_reward` / event-runtime / scoring_ui / RuntimeEngine
   forward the live player busted byte; `CheerState` resolves bust flags before
   overkill. `test_scoring.cpp` tail adapted manually (a16 branch base differs);
   a16 audit tool added.
4. `dad6dbbf` — **a49 retry-reset gating fix** from `33532a05`: added
   `RetryStateApplication apply_retry_save_state(SessionContext&)` and gate
   `reset_progress_for_new_game()` on `rebuild_progress` (unengaged,
   ClearedToNewGame, successful Challenge only), `mark_fam_won()` after
   Challenge rebuild; regression test
   `fix12_agent49_retry_branches_preserve_progress_baseline` (172 lines,
   adapted manually to the final tree) + header comment corrections.

Aggregate diff vs `af2ddd78`: 18 files, +795/-56 (see `## Changes`).

Original-exe reference used for every exe audit here:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## Findings

### 1. Owner final tree `af2ddd78` independently verified (with F7 delta applied)

Fresh Release Ninja build in `repo\build\agent2-r5` (cmake 3.31.6, MinGW
g++ 14.2.0, Ninja, `-j 4`): configure rc=0, build rc=0 (673 targets) on the
exact owner tree + F7 edit. Every owner a20 claim reproduced:

| Check | Result |
|---|---|
| `ctest --test-dir build/agent2-r5 --output-on-failure -j 4` | **205/205 PASS** (29.32 s, rc=0) |
| `dg_gameplay_session_tests` on af2ddd78+F7 | **69/69 PASS** |
| `dg_ps4_runtime_engine_tests` (F7) | second launch `gameplay_endings_recorded=0`, third `=0`, **PASS** |
| `fix12_pin_consistency_audit.py --repo-root . --build-dir build/agent2-r5` | **PASS, 40 pins, 0 stale/missing**; r15 fresh 598/153/`84d8b725fc947348`, seed12345 598/`e8295db5d337a882`; p20 770/768/106429 bytes sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`, final_tick 2795 |
| `par03_boundary_audit.py --vectors analysis/parity/par03_boundary_vectors.json --harness build/agent2-r5/bin/dg_p16_agent5_scoring_conformance.exe` | 171/171 vectors, **7/7 defect probes fixed, 0 open, BOUNDARY_PASS** |
| `p20_trace_tool.py validate` / `check-golden` | PASS / PASS (`a079ce1b...`, 770 records) |
| `p20_trace_tool.py determinism` (committed trace + 2 fresh `dg_playthrough.exe` runs) | **PASS runs=3 identical=true** `a079ce1b...` 106429 B 770 rec |
| `p20_agent31_acceptance.py run --runs 2` (own golden recorded from committed trace) | **PASS** runs_completed/determinism/acceptance_all_runs/golden |
| `p20_agent9_host_integration_check.py ... --build-dir build/agent2-r5` | **PASS checks=10 failed=[] skipped=[] gaps=[]** |
| `p20_agent47_scoring_flow_audit.py` | **79/79 PASS** (p86 scoring/result transitions conform) |
| `p20_agent35_acceptance_audit.py --repo-root . --binary ... --work-dir ...` | **verdict PASS, rc=0** (8 documented gaps unchanged) |
| `p20_agent21_reference_flow/run_reference_flow.py --runs 2` | 818 records, 146463 B, sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`, deterministic, **63/63 checks** |
| `python -m unittest discover -s tests\parity -p "test_*.py"` | **407 tests OK (skipped=4)** in 177.7 s |
| `tools/gameplay/check_duplicate_dg_tests.py --repo-root .` (copied from `2d999c83`) | 143 files, 459 tests, **0 duplicates, PASS** |

Original-exe audits re-run on `af2ddd78` sources (all PASS, logs in
`reports/evidence/fix12/agent-2/r5/` or `C:\dgps4-a2\work\r5\`):
`fix12d_agent49_ending_fade_dedup_exe.py` 22/22;
`par03_independent_exe_audit.py` 216/216; `p07_validate.py --exe` OVERALL PASS
(vectors 476/476, exe 88/88+14/14); `fix12_script_command_spec.py` 81/81+7/7;
`fix12_condition_default_probe.py` 11/11+7/7;
`p15_agent34_ending_closure.py --check --verify-exe` exe=verified;
`fix12_agent6_retry_state_probe.py` PASS; `fix12_agent6_coin_flow_order_audit.py`
93/93; agent53 polarity 36/36; agent57 overkill branch/exe PASS; agent19
result order 7 checks (trace hash `84d8b725fc947348`); agent52 polarity
bridge 42/42; agent22 retry options PASS; agent40 retry writers PASS
(named_entries 7/7, byte_anchors 115/115, call 19/19, pdata 9/9, xrefs 10/10).

### 2. F7 `gameplay_endings_recorded` was still the lifetime counter in `af2ddd78` (CONFIRMED, fixed in `bf01ef18`)

`src/ps4_app/runtime_engine.cpp` lines ~851-856 on `af2ddd78` still set
`status.gameplay_endings_recorded = runtime_save->new_endings_recorded()`
(monotonic counter on the engine-owned `EventRouter`/`RuntimeSaveService`,
reset only in `shutdown()`), and the owner test only checked launch 1 == 1
(`tests/ps4_app/test_runtime_engine.cpp:228`). On round 4 the unfixed code
reported launch2=2, launch3=2; with `bf01ef18` it reports launch2=0, launch3=0
(no new endings in those launches; one ending in launch 1) and the new test
asserts launch2 in [0,1], launch3 == 0 before `engine.shutdown()`. Original
`AchieveEnding` dedup was re-verified on the original exe
(`fix12d_agent49_ending_fade_dedup_exe.py` 22/22 PASS).

### 3. F2 `IsFamOverkill` ignored the player busted byte (CONFIRMED OPEN in `af2ddd78`, fixed in `d7139bf0`)

Independent disassembly of the original exe
(`reports/evidence/fix12/agent-2/r5/overkill_original_exe_disasm.txt`,
capstone 5.0.7 + pefile 2024.8.26):

```text
IsFamOverkill 0x144df26b0:
  0x144df273c: cmp byte ptr [rdx + 0x120], 0   ; Player status +0x120 (busted)
  0x144df2745: mov dl, 1                       ; dl = (busted != 0)
  0x144df2763: test dl, dl
  0x144df2765: jne  false                      ; busted player -> overkill false
CalcVictoryCoinReward 0x144ded2b0:
  0x144ded350: call 0x144df26b0
  0x144ded357: je 0x144ded3a1                  ; false -> skip +rule+0xf0*excess
```

In `af2ddd78`, `src/gameplay/scoring.cpp:1887` and `:2152` hardcode
`status_obj["byte_0x120"] = 0.0`, and `src/gameplay/main_game_session.cpp`
(`CheerState`) calls `evaluate_overkill` at :2203 before computing
`player_busted` at :2242. So on BustBoth/T27 with Fam overflow >= margin=10
the port awards +5*excess overkill coins (112 instead of base 62 in the
regression scenario). `fix12a_agent16_overkill_busted_audit.py` on `af2ddd78`
gives **26/40 (14 source/test checks FAIL)**. With `d7139bf0`: **40/40 PASS**,
scoring 19/19, session 70/70, ctest 205/205, pins unchanged at that stage.

### 4. a49 `ResetProgressForNewGame` retry-branch reset was still unconditional in `af2ddd78` (CONFIRMED OPEN, fixed in `dad6dbbf`)

`tools/parity/fix12_agent49_retry_branch_progress_audit.py --exe <orig exe>
--repo-root .` on `af2ddd78`: **66/69, VERDICT FAIL** (`apply_helper_present`,
`rebuild_gate_found`, `header_comment_corrected`; all exe checks pass —
original `0x144e106f0` early-returns on Blocked / PendingToken1b0 /
ConsumedContinue / RestoredLastBattle before the new-game rebuild at
`0x144e10ca9`, rejected Challenge guard `+0x419` skips rebuild, Challenge
success sets `save+0x1b8=1` at `0x144e0ea8a`). `af2ddd78`'s
`handle_wb_gameover_navigation` calls `ctx.progress->reset_progress_for_new_game()`
unconditionally, wiping `fam_won`, `run_alcohol_consumed`, and baseline on
those branches and on Challenge. `dad6dbbf` restructures it with
`apply_retry_save_state()` + `rebuild_progress` gate (exact shape expected by
the audit tool): **72/72 PASS**, session **71/71**, ctest **205/205**.

### 5. `a28` abort-callback audit/evidence is stale on `af2ddd78` (CONFIRMED, not fixed on this branch)

`tools/gameplay/fix12a_agent28_abort_callback_audit.py` on `af2ddd78` exits 1
with **44/45**: `gameover_callbacks_shared_completion` expects 5 args, but the
final source (`src/gameplay/main_game_session.cpp:3132`) is the 6-arg F5
contract `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{},
on_done, on_done)`. The committed
`reports/evidence/fix12a/agent-25/a28_abort_audit.json` therefore does not
reproduce on the final source. Fix exists on peer branches (a53/a33: accept
6-arg `a[2]==a[4]==a[5]=="on_done"` and regenerate). Not duplicated here.

### 6. Stale docs/report/guard on `af2ddd78` (CONFIRMED)

- `origin/agent-13/fix12b` final head `2d999c83` is **not** an ancestor of
  `af2ddd78`: the final tree carries the old `reports/tasks/fix12b.md` from
  `40c8da8b` (calls `growth_is_level_up_only` a wiring gap; corrected report
  says do NOT wire ShowLevelUp and documents the a45/a42 IsLevelUpOnly
  discrepancy and a44 audit limitation) and lacks
  `tools/gameplay/check_duplicate_dg_tests.py`. The guard copied from
  `2d999c83` runs PASS (143 files/459 tests/0 duplicates).
- `docs/parity_playthrough.md:32` still says `769 records = header + 767 body`;
  actual fresh/committed p20 trace is **770 records = header + 768 body**.
- a49 also reports the a9 tool's `reset_clear_0x1b8_va=0x144e1075a` is
  `subsystem+0x1b8`, not `save+0x1b8`; the exe checks in the a49 audit tool
  reproduce this on the original exe.

### 7. Flaky unrelated platform test (observed, not a port defect)

`dg_test_thread` (`tests/platform/test_thread.cpp:77`, `elapsed >= 15 ms`)
failed once during a `ctest -j 4` run under parallel load, passed alone and
in an immediate full rerun (**205/205 PASS**). Sleep-timing flake, unrelated
to fix12 changes; recorded in `reports/evidence/fix12/agent-2/r5/`.

## Changes

Commits on `agent-2/help-fix12` (all pushed by `ps4-git.py deliver 2 fix12`):

- `e7997e22` adopt `origin/agent-20/fix12` @ `af2ddd78` (tree == `5cb71c28`).
- `bf01ef18` F7 per-launch endings delta
  (`src/ps4_app/runtime_engine.cpp`, `tests/ps4_app/test_runtime_engine.cpp`,
  +38/-3).
- `d7139bf0` a16 F2-busted fix (`src/gameplay/scoring.{h,cpp}`,
  `src/gameplay/main_game_session.cpp`, `src/event_runtime/...`,
  `src/ps4_app/runtime_engine.cpp`, `src/scoring_ui/scoring_ui.{h,cpp}`,
  4 test files, `tools/gameplay/fix12a_agent16_overkill_busted_audit.py`;
  cherry-picked from `1a51af47`).
- `dad6dbbf` a49 retry-reset gating
  (`src/gameplay/main_game_session.{h,cpp}`,
  `src/gameplay/saved_progress_bridge.h`,
  `tests/gameplay/test_main_game_session_results.cpp`; adapted from
  `33532a05` to the final tree).
- `reports/helpers/fix12-agent-2.md` (this report) and
  `reports/evidence/fix12/agent-2/r5/` (29 evidence files, ~130 KB).

## Verification

Commands (run from `C:\dgps4-a2\repo`; toolchain cmake 3.31.6, MinGW g++ 14.2.0,
Ninja, Python 3.12.10, capstone 5.0.7, pefile 2024.8.26):

```powershell
cmake -S . -B build/agent2-r5 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build build/agent2-r5 -j 4
ctest --test-dir build/agent2-r5 --output-on-failure -j 4
.\build\agent2-r5\bin\dg_gameplay_session_tests.exe
.\build\agent2-r5\bin\dg_ps4_runtime_engine_tests.exe
.\build\agent2-r5\bin\dg_scoring_tests.exe
.\build\agent2-r5\bin\dg_playthrough.exe --repo-root . --out <dir> --trace <dir>\trace.jsonl
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir build\agent2-r5
python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness build\agent2-r5\bin\dg_p16_agent5_scoring_conformance.exe
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json
python tools\parity\p20_trace_tool.py determinism --trace analysis\parity\p20_full_playthrough.trace.jsonl --trace <det1>\trace.jsonl --trace <det2>\trace.jsonl
python tools\parity\p20_agent31_acceptance.py golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --out work\r5\a31_golden.json
python tools\parity\p20_agent31_acceptance.py run --runner-cmd '["build/agent2-r5/bin/dg_playthrough.exe","--repo-root","{repo}","--out","{out}","--trace","{out}/trace.jsonl"]' --runs 2 --golden work\r5\a31_golden.json
python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe build\agent2-r5\bin\dg_playthrough.exe --boot-harness-exe build\agent2-r5\bin\dg_boot_harness_cli.exe --work-dir work\r5\a9_work --build-dir build\agent2-r5
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary build\agent2-r5\bin\dg_playthrough.exe --work-dir work\r5\a35_work2
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir build\agent2-r5 --runs 2 --output work\r5\refflow_trace.jsonl --evidence work\r5\refflow_evidence.json
python -m unittest discover -s tests\parity -p "test_*.py"
python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --exe <orig exe> --repo . --json
python tools\parity\fix12_agent49_retry_branch_progress_audit.py --exe <orig exe> --repo-root . --out <json>
python tools\gameplay\fix12a_agent28_abort_callback_audit.py
python tools\gameplay\check_duplicate_dg_tests.py --repo-root .
```

Key outcomes (full logs in `reports/evidence/fix12/agent-2/r5/`):

- **Owner tree `af2ddd78` + F7 (`bf01ef18`)**: build rc=0; ctest **205/205**;
  session **69/69**; pin audit **40/40**; boundary **171/171 + 7/7
  BOUNDARY_PASS**; p20 validate/golden/determinism **PASS** (a079ce1b..., 3
  identical runs); a31 acceptance **PASS**; a9 **10/10**; a47 **79/79**; a35
  **PASS**; ref flow **63/63** (818/e11f4bbe...); parity unittests **407 OK
  (skipped=4)**.
- **Final branch head `dad6dbbf` (F7 + a16 + a49)**: build rc=0; ctest
  **205/205** (rerun; one flaky `dg_test_thread` sleep failure earlier);
  session **71/71**; scoring **19/19**; runtime_engine **PASS**; pin audit
  **40/40 PASS** (pins unchanged by all three fixes); boundary **171/171 +
  7/7**; p20 validate/golden **PASS**; a47 **79/79**; a16 audit **40/40**
  (was 26/40); a49 audit **72/72** (was 66/69); a28 audit **44/45** (stale
  tool, see finding 5); duplicate-test guard **PASS**.
- **Before-fix evidence on `af2ddd78`**: a16 audit 26/40; a49 audit 66/69;
  a28 audit 44/45; F7 counter launch2=2/launch3=2 on r4 tree (now 0/0).

Residuals (truthful): `dg_test_thread` sleep-timing flake; a28 audit/evidence
stale; fix12b `2d999c83` report+guard not merged; `docs/parity_playthrough.md`
769/767 stale; PS4 hardware 0/12 and the owner's B_RUNTIME_CAPTURE /
B_BP_BYTECODE / B_RETRY_OPTION_BYTES remain BLOCKED (not claimed PASS here).

## Handoff / Next steps

For owner a20: the branch `agent-2/help-fix12` @ `dad6dbbf` contains three
ready, independently verified fix commits on top of `af2ddd78`:

1. `bf01ef18` F7 per-launch endings delta (+ regression test) — cherry-pick
   alone is safe; owner `af2ddd78` still has the lifetime counter.
2. `d7139bf0` F2 IsFamOverkill player-busted gating (a16 `1a51af47` adapted) —
   or cherry-pick a16's own `1a51af47`; fixes BustBoth/T27 awarding 112 instead
   of 62 and the ShowOverkillBonus path for a busted player.
3. `dad6dbbf` a49 ResetProgressForNewGame retry-branch gating (from `33532a05`)
   — fixes unconditional wipe of progress/fam_won on early-return retry
   branches and Challenge.

Also before calling fix12 done: merge `2d999c83`'s fix12b report + duplicate-test
guard (report/guard only, no src); update the a28 audit check to the 6-arg
GameOver contract and regenerate its evidence (a53/a33 patch); correct
`docs/parity_playthrough.md` 769/767 -> 770/768; optionally register the a9
bridge test/tool pins and test_playthrough session_ticks in
`fix12_pin_consistency_audit.py` (a50/a57/a29 gap lists — current 40-pin run
passes but these literals are outside the registry). After any further merge,
run the full gate once more on the merged tree; keep PS4 console residuals
BLOCKED until real hardware evidence exists.
