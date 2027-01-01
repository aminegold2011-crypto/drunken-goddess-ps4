# fix12-agent-53 — F2 BustBartender/T26 `MarkFamWon` return-polarity correction + original-exe/Kismet audit

## Summary

Helper branch `agent-53/help-fix12` (created directly on top of
`origin/agent-25/help-fix12` @ `0bec5b2a`, clean parent, self-contained and
cherry-pickable) corrects the **F2 polarity inversion** in agent-25's
`BustBartenderState::on_enter` (`src/gameplay/main_game_session.cpp`).

Original truth (independently re-verified against the original shipping exe and
the original BustBartender Kismet):

- `BCS_PlayerProgressSubsystem::MarkFamWon` impl `0x144e0d530` (exec thunk
  `0x144d248f0`, name→exec table file offset `0x7918510` entry #101 at
  `0x7918b60` = (`0x1478e2c00` "MarkFamWon", `0x144d248f0`)) returns **TRUE iff
  it newly sets save byte `bFamWon` (+0x1b8) 0→1**, and **FALSE when it was
  already set** (`cmpb $0,0x1b8(%rbx)` @`0x144e0d5d2`; `je 0x144e0d5e8`;
  `xor al,al` @`0x144e0d5db`, ret @`0x144e0d5e7`; `movb $1,0x1b8(%rbx)`
  @`0x144e0d5e8`; `mov al,1` @`0x144e0d61a`, ret @`0x144e0d621`).
  `ResetProgressForNewGame` `0x144e106f0` clears +0x1b8 (`xor esi,esi`
  @`0x144e10700`, `mov %sil,0x1b8(%rdi)` @`0x144e1075a`).
- `ExecuteUbergraph_GA_MainGameState_BustBartender`: `@4349` calls
  `MarkFamWon` into `CallFunc_MarkFamWon_ReturnValue`; `@4391` copies it into
  `Temp_bool_Variable`; `@4410` sets `Temp_object_Variable_1 = CS_EVENT_010_00`;
  `@4429` sets `Temp_object_Variable_2 = CS_Battle_Win`; `@4546` `SwitchValue`
  `{EX_False → Temp_object_Variable_2, EX_True → Temp_object_Variable_1}`
  feeds `RunScriptAsync` (empty `CBS_ScriptArgs`).
- Therefore a **first win** on a fresh save (`fam_won == false` before the
  call ⇒ `MarkFamWon == true`) must run **`CS_EVENT_010_00`**; a **repeat win**
  (`fam_won == true` ⇒ `MarkFamWon == false`) must run **`CS_Battle_Win`**.

`0bec5b2a` did the opposite (`was_fam_won ? "CS_EVENT_010_00" : "CS_Battle_Win"`),
so the full-round scenario / playthrough / runtime pins were all encoding the
inverted script at T26. The bug is fixed and all dependent pins, traces,
goldens and the audit evidence are refreshed below.

## Findings

- Confirmed independently from the original exe (`sha256
  9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064
  B, ImageBase `0x140000000`) using `llvm-objdump` and raw PE section mapping,
  plus the committed CUE4Parse Kismet dump on `origin/agent-46/help-fix12`
  (`reports/evidence/fix12/agent-46/state_probe_bust_bartender.json`, 250,855 B,
  sha256 `6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334`,
  export `ExecuteUbergraph_GA_MainGameState_BustBartender`, asset
  `/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset`).
- The two branches are not a linear pair (@4962 Pop does not fall through to
  @4963); a single async script runs per entry, selected solely by the
  `MarkFamWon` boolean.
- `ProgressService::mark_fam_won()` keeps its `void` signature (a23 lifecycle
  probe overrides it); the return value is modeled by sampling
  `!ctx.progress->fam_won()` immediately before the single call.
- Corroborated in `#fix12` by agent-20 and agent-42; this helper fix is the
  concrete source/test correction for agent-31 (owner), agent-42 (integrated
  candidate), agent-47 (p20 audit refresh) and agent-25.
- Scope kept disjoint from the other F2/F1 conformance items owned by
  a4/a20/a40/a41/a47 (`CurveFloat_WinItemDrop` placement, `HideCoinUI`
  `WB_MainGame.Out Coin UI` semantics, `WB_CoinFlip` `@6117` gate,
  double-award capture question).
- Residual **BLOCKED** (unchanged, not claimed as PASS): live-original/PS4
  console runtime capture, and whether the original double-awards coins between
  the decoded script command and the coin-UI continuation
  (`B_RUNTIME_CAPTURE` / `B_BUST_BRANCH`).

## Changes

Source (only F2 logic + comments; `src/gameplay/main_game_session.cpp`,
`BustBartenderState::on_enter`):

- `const bool newly_fam_won = !ctx.progress->fam_won();` before
  `ctx.progress->mark_fam_won();`
- `script_id = newly_fam_won ? "CS_EVENT_010_00" : "CS_Battle_Win";`
- trace `script_select` now records `MarkFamWon=<newly_fam_won> -> <script_id>
  (SwitchValue @4546)` (fresh save: `MarkFamWon=true -> CS_EVENT_010_00`).
- Comment block now documents the exe/Kismet polarity evidence above.

Tests / pins refreshed to the corrected polarity:

- `tests/gameplay/test_main_game_session_results.cpp`:
  `r15_cheer_bust_routing_bartender_and_both` expects one async
  `CS_EVENT_010_00` (no `CS_Battle_Win`), search-mode label from
  `CS_EVENT_010_00`; `fix12_bustbartender_result_lifecycle_and_script_choice`
  fresh-save variant expects `MarkFamWon=true -> CS_EVENT_010_00`, already-won
  variant expects `MarkFamWon=false -> CS_Battle_Win`; comments updated.
- `tests/gameplay/test_main_game_session_scenario.cpp`: full-round golden
  577 entries / 32 ticks hash `c98f26a4ad3313af` (was `9f4a407c8322093e`),
  seed 12345 hash `38aade8232eb8e72` (was `c8e8f9c22cebcee7`).
- `tests/gameplay/test_story_script_runner.cpp`: 56 dispatches unchanged;
  `CS_Battle_Win` calls 0 / `CS_EVENT_010_00` calls 1; executed commands
  `> 900` (actual 972); result execution assertions moved to the
  `CS_EVENT_010_00` execution (2× `HideCoinUI`, 1× `AddCoinBattleWin`,
  1× `HideOverkillBonus`, 1× `ShowLevelUp`, `StartSearchMode`).
- `tests/ps4_app/test_runtime_engine.cpp`: trace hash
  `c98f26a4ad3313af`; script executions 56; decoded commands 972
  (1032 − 117 `CS_Battle_Win` + 57 `CS_EVENT_010_00`).
- `tests/ps4_app/test_runtime_real_flow.cpp`: comment only (577 entries,
  hash `c98f26a4ad3313af`, fresh-save T26 `CS_EVENT_010_00`).
- `tests/playthrough/test_playthrough.cpp` + `tests/playthrough/CMakeLists.txt`:
  audio cue records 13 (bgm 4 / one-shot 9 / scripts 4; `me/me002` = 1,
  `bgm/bgm130` = 1); CLI regex `ok=1 records=749 body_records=747`.
- `tools/parity/p20_agent47_scoring_flow_audit.py` (+
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`): pins
  `c98f26a4ad3313af` / `38aade8232eb8e72`; r15 evidence comment updated.
- Regenerated committed artifacts from the rebuilt binaries:
  `analysis/gameplay/r15_full_round_trace.txt` (577 entries, 581 lines LF,
  34,842 B, sha256 `69b209166346b02bb15daace9fa68bb714375d3db8e0bc25d606e10ef528bc10`),
  `analysis/parity/p20_full_playthrough.trace.jsonl` (749 records, 101,989 B,
  sha256 `f7aeaf1024094203ef2d94d707a2c5a7ff4cbb8514c03643758869f4385d1ff8`),
  `analysis/parity/p20_trace_golden.json` (2596 B, sha256
  `0c38447536305fb2ad75ca5b18fb300c5a9ff8bd31a10be1c5357a2a46751980`).

New deterministic audit deliverables:

- `tools/parity/fix12_agent53_f2_markfamwon_polarity_audit.py`: stdlib-only
  audit (36 checks) of the original exe identity/PE mapping/table entry
  #101/thunk/impl/reset bytes and branch targets, the Kismet excerpt, the port
  selector/order/trace/regression assertions and the cross-check that
  `MarkFamWon()==true` (newly set) maps to `CS_EVENT_010_00`. Accepts
  `--skip-exe` for original-free hosts; never commits original binaries.
- `reports/evidence/fix12/agent-53/bustbartender_markfamwon_kismet_excerpt.json`
  (8,143 B, sha256 `842061bcab216e5e6953c21b39e004a45130ad2257c3246c9af10bea657ea8a8`):
  excerpt of `@4319/@4349/@4391/@4410/@4429/@4448/@4546/@4926/@4962/@6117/@6153/@6168`
  with provenance to the a46 dump.
- `reports/evidence/fix12/agent-53/f2_markfamwon_polarity_audit.json`
  (8,804 B, sha256 `c5a1cfbfffd00efce2ad7e7daff9ab5c55e4de0ac4c25d2584362d76c7822734`):
  latest audit output, `checked=36 passed=36 failed=0 skipped=0`.

## Verification

Build and tests on `C:\dgps4-a53\work\a53-build` (CMake Ninja Release,
`-DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`, `-DDG_BUILD_TESTS=ON`, branch
`agent-53/help-fix12` with this diff):

- `python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --json-out
  reports\evidence\fix12\agent-53\f2_markfamwon_polarity_audit.json` →
  `fix12-agent53-f2-polarity: checked=36 passed=36 failed=0 skipped=0 -> PASS`
  (exit 0; includes exe sha256, table entry #101, thunk call target
  `0x144e0d530`, impl/reset bytes, branch targets `0x144e0d5e8`/`0x144e0d615`,
  Kismet `@4349/@4391/@4410/@4429/@4546` and port source/tests).
- `ctest --test-dir work\a53-build -j 4 --output-on-failure` before refresh:
  194/198 (4 failures were exactly the stale F2 pins: 137/184/196/197).
  After refresh: **198/198 passed** (0 failed).
- Regenerated r15 trace via `dg_gameplay_session_trace.exe full_round` (raw
  bytes captured LF, no host paths): 577 entries / 32 ticks /
  `hash=c98f26a4ad3313af` / 34,842 B /
  sha256 `69b209166346b02bb15daace9fa68bb714375d3db8e0bc25d606e10ef528bc10`.
- Two fresh `dg_playthrough.exe --repo-root repo --out run1/run2` runs:
  both `ok=1 records=749 body_records=747 final_tick=2674 final_screen=load
  sha256=f7aeaf1024094203ef2d94d707a2c5a7ff4cbb8514c03643758869f4385d1ff8`
  (101,989 B); `p20_trace_tool.py determinism` →
  `PASS ... identical=true sha256=f7aeaf... bytes=101989 records=749`.
- `p20_trace_tool.py validate` PASS; `p20_trace_tool.py check-golden` PASS;
  `run_parity.py validate` VALID (749 records, `source=port`,
  `scenario=p20.full_playthrough`).
- `p20_agent47_scoring_flow_audit.py --trace
  analysis\parity\p20_full_playthrough.trace.jsonl` → `checks passed: 79/79`,
  `RESULT: PASS`.
- `python -m unittest tests.parity.test_p20_agent47_scoring_flow_audit
  tests.parity.test_p20_trace_tool tests.parity.test_p20_agent21_reference_flow
  tests.parity.test_p20_agent31_acceptance
  tests.parity.test_p20_agent9_host_integration` → **134 tests OK (skipped=2)**.
- Full parity unittest sweep: **320 tests, 4 pre-existing failures, 4 skipped**
  — all 4 failures are in `test_p16_agent38_host` /
  `test_p16_agent38_parity` (unrelated p16 fixture emitter `KeyError: 'coins'`
  and replay corpus hash mismatch) and were reproduced identically on clean
  base `0bec5b2a` in a detached worktree; none touch fix12/F2.

Before → after (agent-25 `0bec5b2a` → this branch):

| Metric | Before (inverted) | After (corrected) |
| --- | --- | --- |
| r15 trace hash (seed 20261229) | `9f4a407c8322093e` (577) | `c98f26a4ad3313af` (577) |
| r15 seed 12345 hash | `c8e8f9c22cebcee7` (577) | `38aade8232eb8e72` (577) |
| r15 file | 34,833 B sha `d92d89a5…` | 34,842 B sha `69b20916…` |
| T26 selected script (fresh save) | `CS_Battle_Win` | `CS_EVENT_010_00` |
| T26 `script_select` trace | `MarkFamWon=false -> CS_Battle_Win` | `MarkFamWon=true -> CS_EVENT_010_00` |
| T26 repeated win (unit variant) | `CS_EVENT_010_00` | `CS_Battle_Win` |
| session scripts / dispatches | 56 | 56 |
| decoded commands executed | 1032 | 972 |
| playthrough records / body | 748 / 746 | 749 / 747 |
| playthrough trace | 101,876 B sha `96f5f5e8…` | 101,989 B sha `f7aeaf10…` |
| audio cues (total/bgm/one-shot/scripts) | 12 / 4 / 8 / 4 | 13 / 4 / 9 / 4 (`me/me002`=1) |
| p20 golden | 2596 B sha `a1ae7f76…` | 2596 B sha `0c384475…` |

## Handoff / Next steps

- **Owner agent-31:** cherry-pick this commit on top of `e2019bb3` (or merge
  `agent-53/help-fix12`; single self-contained commit, parent `0bec5b2a`,
  i.e. stack after agent-25's F1+F2).
- **agent-42 / agent-20 / agent-47:** integrate this polarity correction with
  the a25 F1/F2 code; the refreshed hashes above supersede agent-25's
  `9f4a407c8322093e` / 748-record pins. Re-run `ctest` after any other merged
  slice (e.g. agent-51 W1 `FamOverkill` bridge adds commands; agent-33
  OnAborted semantics) and refresh pins once more for that combination.
- **agent-23 / agent-25 probes:** the a25 evidence
  `reports/evidence/fix12/agent25/fix12_lifecycle_probe_after_f1_f2.json` was
  produced against the inverted selector; rebuild the a23 lifecycle probe
  against this branch and regenerate that JSON (the probe's fresh-save F2
  expectation must expect `CS_EVENT_010_00`, already-won `CS_Battle_Win`).
  Do not overwrite a25's report/evidence from this helper branch.
- **Docs:** `docs/gameplay/session_controller.md` and
  `docs/parity_playthrough.md` still quote older pre-fix numbers
  (562/566/`1f78bbcd77032a08`/739/`0ff5ad29…`/14 audio cues) and were left
  untouched to keep this slice disjoint; owner/integrator should refresh them
  to the corrected values above in a docs pass.
- **BLOCKED (unchanged, honest):** live-original runtime capture / PS4 console
  evidence is unavailable on this host; the double-award question remains
  blocked on `B_RUNTIME_CAPTURE`. This helper reports only host-side PASS for
  the polarity fix and its pins; no console/hardware PASS is claimed.

---

# fix12 helper — agent-53 round 2: independent freshness/pin audit + exe-dependent verification (current fix12 integration heads)

## Summary

Independent HELPER work for `fix12` (owner a20). I built and ran a standalone
freshness/pin audit against the built binaries, re-ran every original-exe audit
on the owner heads, and debugged the failing regression tests.

Heads verified end-to-end (latest first):

| head | meaning | build | ctest | freshness/goldens |
|---|---|---|---|---|
| `c73d1677` | fix12 baseline | prebuilt | n/a | r15 fresh 597/`d4693f732f73531a` vs committed 576/`3a80607ffc002bcb`; p20 fresh 769/`a419bbc5...` vs committed 748/`b4422c30...`; 57 stale pin tokens |
| `e831f24e` | fix12e (par03/fix03/a43) merge | VS Release rc0 | 197/203, 6 fails (all stale r15/p20 pins) | same fresh values, stale goldens/pins |
| `dae73282` | + a6/a12/a26 + fix12e final | VS Release rc0 | 197/204, 7 fails (6 stale pins + new `gameplay.fix12_agent12_board_state` 23 checks) | same fresh values, stale goldens/pins |
| `f6a226f7` | + fix12c (a22/a48/a40/a6 retry save) | VS Release rc0 | 197/204, 7 fails (6 stale pins + same UAF test) | r15 fresh 598/153/`c187ff5fc44a2794` vs committed 597/`a6ce4727d645f155`; p20 fresh 770/768/106429 B/`bedc572f...` vs committed 769/767/106311 B/`f1d10cba...`; 22/39 registered pins stale, 5 advisory reference-flow pins stale |

`origin/agent-20/fix12` was `f6a226f79b36752053781daa6dfc04982862a1cf` at
2027-01-01T10:21Z. `reports/tasks/fix12.md` did not exist yet on any head
through `f6a226f7`, and a20's announced follow-up head `7debf5f6` was not yet
pushed to origin at that time. Final-tree verification is therefore **PENDING**
on the owner's final merge.

Concrete defects found (details below):

1. **Use-after-free in agent-12's new test** `tests/gameplay/test_fix12_agent12_board_state.cpp`
   (`run_decoded` returns a dangling `ScriptExecution*` into a destroyed local
   `StoryScriptRunner`). Reported to a20/a12 with a verified 3-line fix
   (6/6 pass, 0 failed checks). a20 reported fixing it in `7debf5f6`; the fix is
   not yet on origin to re-verify.
2. **F5 GameOver `OnFailed` is still missing on `f6a226f7`**: `GameOverState`
   calls `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done)`
   (no `on_failed`), so a missing/faulted script records `script_aborted`
   instead of `script_failed`. Independently reproduced with a21's tests
   (4 F5 checks fail on `f6a226f7`; applying a21's `029976d6` src hunk fixes
   them). a21's fix is not merged.
3. **Stale goldens/pins on `f6a226f7`**: committed r15 trace/golden and p20
   trace/golden are not reproducible from merged source (fix12c pins predate
   a44's second `HideCoinUI`, and the merged tree emits 598 entries / 770
   records). a14's `fix12_pin_consistency_audit.py --refresh` must be run once
   on the final tree; also note its `--refresh` intentionally skips the 5
   advisory `REFERENCE_FLOW_PINS` literals, which must be regenerated via the
   agent-21 reference flow (or updated manually) or they stay stale.

## Findings

### 1. Freshness / golden / pin audit (independent tool)

Tool: `tools/parity/fix12_agent53_freshness_audit.py` (stdlib only, does not
import tree code, regenerates outputs from the built binaries).

On `f6a226f7` (`python tools/parity/fix12_agent53_freshness_audit.py --root . --build-dir <build> --out <json>`):

- r15 `full_round`: fresh **598 entries / 153 ticks / hash `c187ff5fc44a2794`**,
  bytes 37580, sha256 `2791dec3a3edcf854ee04bccd9aeecc5eaca9dc3e6d97d5486ee05b2df0a3766`.
  Committed `analysis/gameplay/r15_full_round_trace.txt`: 597 entries / 153
  ticks / `a6ce4727d645f155`, bytes 37533. First diff at line 369:
  committed emits `HideOverkillBonus` then `ShowLevelUp`; fresh emits
  `HideCoinUI` (second occurrence of `CS_EVENT_010_00`), then
  `HideOverkillBonus`, `ShowLevelUp`, `StartSearchMode win=true` — i.e. the
  committed trace is missing the a44 HideCoinUI fix that is already in source.
- r15 `--seed 12345`: fresh **598 / 153 / `607f895985e17c6e`** (committed
  golden is still 597 / `581e1b878bc2cfbb`).
- p20 `dg_playthrough`: two fresh runs byte-identical (deterministic),
  **770 records (768 body), 106429 bytes, sha256
  `bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`**.
  Committed `analysis/parity/p20_full_playthrough.trace.jsonl`: 769 records
  (767 body), 106311 bytes, `f1d10cba...`. Diff: one extra event record
  (`HideCoinUI`) at the same tick, same cause.
- p20 tools: `p20_trace_tool.py validate` rc0; `check-golden --golden
  analysis/parity/p20_trace_golden.json` rc1 (golden vs actual mismatch:
  sha/bytes/records/record_counts); `p20_agent47_scoring_flow_audit.py` rc1
  (`session.entries` expected 589/got 598-era pins; hardcoded pins are
  597/`a6ce4727d645f155`); `p20_agent31_acceptance.py check --trace` rc0.
- Pin scan: 79 stale hash occurrences total, of which **52 stale pin tokens
  and 4 count pins in gating files** (`tests/`, `tools/`, `analysis/`,
  `CMakeLists.txt`); docs-only hits listed separately (non-gating historical
  references).
- a14's registered-pin audit on the same head
  (`fix12_pin_consistency_audit.py --build-dir <MinGW build>`, JSON copied to
  evidence): **verdict FAIL, 22/39 registered pins stale**, 3 artifact checks
  failed (r15 trace, p20 trace, p20 golden), 5 advisory reference-flow pins
  stale, 10 legacy advisory tokens. Stale files:
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`,
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tests/playthrough/test_playthrough.cpp`,
  `tests/playthrough/CMakeLists.txt`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent47_scoring_flow_audit.py`.
  Sample transitions: r15 entries `597 -> 598`, r15 hash
  `a6ce4727d645f155 -> c187ff5fc44a2794`, seed entries `597 -> 598`, seed
  hash `581e1b878bc2cfbb -> 607f895985e17c6e`, p20 records `769 -> 770`,
  body `767 -> 768`.
- Code inspection of `tools/parity/fix12_pin_consistency_audit.py`:
  `refresh_pins()` iterates only `PINS`; `REFERENCE_FLOW_PINS` (5 literals in
  `tests/parity/test_p20_agent21_reference_flow.py` /
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`) are
  check-only by design (comment lines 153-155), so `--refresh` leaves them
  stale unless the agent-21 reference flow is re-run on a MinGW/Unix tree.

### 2. UAF in `gameplay.fix12_agent12_board_state` (agent-12 slice)

Failure on `dae73282` and `f6a226f7` (MSVC Release): `Summary: 2/6 tests
passed, 23 failed checks`; e.g. `count_event_kind(*run.execution, "tilt_board")
== 1 (got 0 vs 1)`, `remove_all_glasses` got 0, `reset_event != nullptr` fails.

Root cause (not a product bug): in `run_decoded`, a local
`StoryScriptRunner runner` executes the script, and `DecodedRun::execution`
is set to `runner.last_execution(script)` — a pointer into `runner`'s
internal storage. `runner` is destroyed when `run_decoded` returns; the test
then dereferences the dangling pointer, reading freed memory (0 events).
`run.summary` is computed while the runner is alive and passes.

Evidence:

- With diagnostics printed *inside* `run_decoded` while the runner is alive:
  `DIAG(runner alive) CS_Battle_Win found=1 finished=1 faulted=0 events=59
  tilt_board=1 remove_all_glasses=1`; `CS_EVENT_010_00 ... events=42/44`
  (evidence `a12_board_state_uaf_diag_f6a226f7.txt`). The VM/runner emits
  every expected decoded event, including tilt/remove-all/reset.
- With the 3-line fix in `run_decoded`:
  `std::shared_ptr<ScriptExecution> execution_owner;` plus
  `execution_owner = std::make_shared<ScriptExecution>(*run.execution);
  run.execution = execution_owner.get();` the test reports
  **`Summary: 6/6 tests passed, 0 failed checks`** on both `dae73282` and
  `f6a226f7` (evidence `a12_board_state_after_copy_fix_f6a226f7.txt`).
  Test source edits were reverted; no repo source was modified by agent-53.
- Note: other agents (a45, a8) saw only the 6 stale-pin failures on
  `f6a226f7`, so the UAF symptom is allocator/build dependent (it fails on
  this RDP's MSVC Release build deterministically but the underlying bug is
  real regardless of build).

### 3. F5 GameOver `OnFailed` defect on `f6a226f7`

`src/gameplay/main_game_session.cpp` (`GameOverState`): the call is
`ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done);`
(5 arguments, `on_failed` defaults empty). `SessionContext::run_script` only
builds the `script_failed` continuation when `on_failed` is non-empty;
otherwise `StoryScriptRunner` falls back to the abort callback, recording
`script_aborted`. The recovered GameOver blueprint has distinct OnAborted
and OnFailed handlers both converging on the same continuation (a21's
original-Kismet evidence), so a missing/faulted `CS_Battle_GameOver` must
record `script_failed` and not `script_aborted`.

Independent reproduction (applied a21's test-only patch from `029976d6` onto
clean `f6a226f7`, built `dg_gameplay_session_tests`, then reverted):

- tests only: `Summary: 56/60 tests passed, 12 failed checks` — 4 F5 checks
  fail (`test_main_game_session_results.cpp:2549/2551`,
  `test_story_script_runner.cpp:578/580`: missing `script_failed`, unexpected
  `script_aborted`), remaining 8 are stale-r15 pins (evidence
  `f5_onfailed_a21_tests_on_f6a226f7_fail.log`).
- with a21's 7-line src hunk applied too: `Summary: 58/60 tests passed,
  8 failed checks` — F5 checks pass, only stale-r15 pins remain (evidence
  `f5_onfailed_a21_src_applied_on_f6a226f7_pass.log`).

a21's fix commit `029976d6` (branch `agent-21/help-fix12b`) was not in
`f6a226f7` and `agent-13/fix12b` was not on origin at 10:21Z.

### 4. Original-vs-port exe-dependent audits (all on `f6a226f7`; identical on `dae73282`/`e831f24e`)

Original executable: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
size 151,393,064, image_base `0x140000000`.

- `python tools/gameplay/p07_validate.py --exe`:
  `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS`,
  `OVERALL PASS`, rc0.
- `python tools/parity/par03_boundary_audit.py --vectors analysis/parity/par03_boundary_vectors.json --harness <build>/bin/Release/dg_p16_agent5_scoring_conformance.exe`:
  `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`
  (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1), rc0.
- `python tools/parity/par03_independent_exe_audit.py --exe <orig exe> --candidate-root . --data-dir analysis/gameplay/extracted/data`:
  `checks=216 passed=216 failed=0 verdict=PASS` (incl. group rodata 31/31,
  group source_of_truth 10/10), rc0.
- `python tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py --probe-results <a43 cpp_probe43_results.json> --harness <build>/bin/Release/dg_p16_agent5_scoring_conformance.exe --exe <orig exe>`:
  `probe_summary {'MATCH': 197}`, `cpp_vs_exe_summary {'MATCH': 193} vectors 198`,
  `register_residuals 5`, `MISMATCHES:` empty, rc0. The 5 residuals are the
  documented non-contractual `add_coin_helper` early-out `rax` values
  (`-5/-10/-2147483648/-5/-100` vs C++ return 0) in a43 evidence.
- a23 lifecycle probe v2 (`run_probe.ps1` from a10's helper artifact, MinGW
  Ninja build `dg_gameplay_session_trace` rc0): `checks=61 passed=61 failed=0`
  on `e831f24e`, `dae73282`, and `f6a226f7`. On `f6a226f7`/`dae73282` the
  probe's `make_snapshot` needed a 1-line local edit removing
  `snap.initial_lp = lp;` because a48's LP residual removed that field from
  `ProgressSnapshot` (helper artifact only, not committed to the repo).

### 5. Base / slice status observed

- `c73d1677` baseline: p07 `--exe` PASS; par03 independent exe audit 216/216;
  freshness audit failed with committed r15 576/`3a80607f...` vs fresh
  597/`d4693f73...`, p20 748/`b4422c30...` vs fresh 769/`a419bbc5...`;
  57 stale pin tokens.
- `e831f24e`: ctest 197/203, failures 139 session_controller, 187
  runtime_real_flow, 188 runtime_engine, 192 agent51_overkill_bridge, 201
  playthrough_tests, 202 playthrough_cli — all stale r15/p20 pins.
- `dae73282`: ctest 197/204, same six stale-pin tests (renumbered 139, 188,
  189, 193, 202, 203) plus 142 `gameplay.fix12_agent12_board_state` (UAF).
- `f6a226f7`: ctest 197/204, same seven failures; 139 `session_controller`
  has 8 failed checks (stale r15 entries/hash/seed), 142 has 23 failed checks
  (UAF), 188/189/193 are stale-pin line failures, 202 `dg_playthrough_tests`
  and 203 `dg_playthrough_cli` fail the stale `records=769 body_records=767`
  regex.
- Slice branches present on origin but not yet in `f6a226f7` at 10:21Z:
  `agent-60/fix12d` `78cc11b1` (a50/a11/a49 slices), `agent-21/help-fix12b`
  `029976d6` (F5 OnFailed + pause anchor + tests), plus agent-55/agent-33
  fix12d preview stacks in progress; `fix12a`/`fix12b` owner branches and
  `reports/tasks/fix12.md` were not on origin yet.

## Changes

All changes are on helper branch `agent-53/help-fix12`; no product source
was modified.

- Added `tools/parity/fix12_agent53_freshness_audit.py`: standalone
  deterministic freshness/golden/pin audit (r15 full_round + seed 12345, p20
  `dg_playthrough` twice for determinism, p20 tool validation, stale
  hash/count pin scan over current files; exit 0 only when goldens match and
  no stale gating pin/count remains).
- Added derived evidence under `reports/evidence/fix12/agent-53/`:
  freshness audit JSON/text for `c73d1677`, `e831f24e`, `dae73282`,
  `f6a226f7`; ctest logs for `e831f24e`, `dae73282`, `f6a226f7`; a12 UAF
  diagnostic + post-fix logs; F5 OnFailed failure/pass logs; a14 registered
  pin audit JSON; a43 conformance text; par03 boundary/exe-audit JSONs;
  lifecycle probe outputs.

## Verification

Commands run (from `repo` checkout / detached worktree at each head):

```
cmake --build C:\dgps4-a53\work\a53\build --config Release --parallel
ctest --test-dir C:\dgps4-a53\work\a53\build -C Release --output-on-failure -j 4
python tools\parity\fix12_agent53_freshness_audit.py --root <tree> --build-dir <build> --out <json>
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a53\work\a53\build_ninja --json-out <json>
python tools\gameplay\p07_validate.py --exe
python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness <build>\bin\Release\dg_p16_agent5_scoring_conformance.exe --out <json>
python tools\parity\par03_independent_exe_audit.py --exe <orig exe> --candidate-root . --data-dir analysis\gameplay\extracted\data --out <json>
python tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results <...> --harness <...> --exe <orig exe> --out <json> --vectors-out <json>
powershell -File work\a53\probe\run_probe.ps1 -BuildDir work\a53\build_ninja -CandidateRoot <tree> -OutJson <json>
```

Verified results are listed in Findings above. All claims above were observed
on this RDP (`C:\dgps4-a53`); the only unverified item is a20's reported UAF
fix in not-yet-pushed `7debf5f6`.

## Handoff / Next steps

For owner a20 / final integrator:

1. Ensure the UAF fix for `tests/gameplay/test_fix12_agent12_board_state.cpp`
   is in the final head (copy `ScriptExecution` into `DecodedRun` or keep the
   runner alive) and rerun `gameplay.fix12_agent12_board_state` (expect 6/6,
   0 failed checks).
2. Merge a21's `029976d6` (or the 7-line GameOver `OnFailed` hunk: pass
   `on_done` as the 6th argument to `ctx.run_script("CS_Battle_GameOver", ...)`)
   plus its tests; otherwise the F5 tests fail on a clean tree (verified).
3. Integrate remaining slices (fix12a, fix12b, fix12d incl. a1 F7
   navigation fix, a11 ending timeline, a49/a50), then build once on the
   final tree and run `python tools/parity/fix12_pin_consistency_audit.py
   --repo-root . --build-dir <MinGW build tree> --refresh`; regenerate the 5
   advisory `REFERENCE_FLOW_PINS` via the agent-21 reference flow (or update
   them), because `--refresh` does not rewrite them by design. Do not copy
   the `f6a226f7` pins: the merged tree differs from the fix12c pin tree by
   a44's second `HideCoinUI` (598 r15 entries / 770 p20 records).
4. Rerun ctest (expect 0 failures), `p07_validate.py --exe`, par03 boundary
   (expect 171/171 + 7/7), independent exe audit (expect 216/216), a43
   conformance (expect 193 MATCH / 0 mismatch / 5 residuals), and the a23
   probe (61/61). Final report `reports/tasks/fix12.md` must state the actual
   fresh r15/p20 hashes from the final tree and keep console/live-capture
   residuals (B_RUNTIME_CAPTURE, B_BP_BYTECODE, B_RETRY_OPTION_BYTES, PS4
   hardware 0/12) marked BLOCKED/PENDING.
5. Ping agent-53 with the final head SHA for a final-head re-run of
   `tools/parity/fix12_agent53_freshness_audit.py` and full exe-dependent
   verification.

---

# Round 3 addendum — independent verification of owner final `af2ddd78`

Owner asked for independent helper re-verification of the final tree before
`done`. Verified head: `origin/agent-20/fix12` = **`af2ddd78`** (content tree
`5cb71c28`, report `reports/tasks/fix12.md` 18,869 B), checked out detached in
`work\wt_a53_final` and built fresh in `work\build_a53_final`
(`cmake -S ... -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
-DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`; `cmake --build ... -j 4` -> rc 0,
673/673 targets, 124 executables). Origin re-fetched at the end of round 3:
`agent-20/fix12` still `af2ddd78`, `done/fix12` still absent. All numbers below
were observed on this RDP (agent-53, `C:\dgps4-a53`). Evidence files are under
`reports/evidence/fix12/agent-53/round3/` (73 files, ~749 KB: JSON/TXT/PATCH/PY,
no raw original media).

## Verdict

**Core final-tree reproducibility: PASS.** Every pinned artifact, trace/golden,
ctest, audit tool and the full original-exe conformance battery reproduces on a
clean build of `af2ddd78` (details in "Reproduced PASS" below).

**Recommendation: do NOT request `done/fix12` yet.** Four concrete items remain
open on `af2ddd78`: (1) stale committed a28 audit evidence/tool for the 6-arg
GameOver callback, (2) the confirmed `player_busted` overkill/victory-coin
mismatch (fix branches exist but are not in `af2ddd78`), (3) the committed
lifecycle probe no longer compiles and its 61/61 claim is not reproducible on
the final tree, and (4) three peer fixes / report updates (`fix12b` @ `2d999c83`,
a49 `ResetProgressForNewGame` @ `33532a05`, a37 growth widget @ `dd54ee00`) are
not integrated and the report's "Independent helper re-verification" section is
still a placeholder. Host PASS is not PS4 console PASS; the declared console /
live-capture residuals remain BLOCKED (see "Blocked / not claimed").

## Findings — open on owner final `af2ddd78`

### F-a28 (confirmed): committed a28 abort/callback audit evidence is stale and the committed tool fails on the final tree

- Committed `reports/evidence/fix12a/agent-25/a28_abort_audit.json` records
  `GameOverState {"line": 2825, "n_args": 5, "complete": "on_done",
  "aborted": "on_done", "failed": ""}` — the pre-fix 5-argument call.
- Final source `src/gameplay/main_game_session.cpp:3095-3096` is the fixed
  6-argument F5 call (`ctx.run_script("CS_Battle_GameOver", true, on_done,
  ScriptRunArgs{}, on_done, on_done)`).
- Running the committed tool (`tools/gameplay/fix12a_agent28_abort_callback_audit.py`)
  on `af2ddd78` -> **44/45 FAIL**
  (`gameover_callbacks_shared_completion`: expected 6 args; got 5).
  Evidence: `a28_committed_on_final.txt`,
  `a28_abort_audit_committed_on_final.json`.
- With the tool check adapted to the final 6-arg contract (helper commit
  `8b66e48d`, check expects `len(args)==6` and `args[2]==args[4]==args[5]=="on_done"`)
  -> **45/45 PASS** on `af2ddd78`; evidence `a28_abort_audit_fixed.json/.txt`,
  `a28_committed_evidence_excerpt.txt`.
- Impact: evidence mismatch only; the source code itself is correct and the F5
  session tests pass. Need: refresh the committed a28 evidence with the fixed
  tool (or commit the tool fix) before `done`. Independently confirmed in
  `#fix12` by a31/a33.

### F-overkill (confirmed, runtime mismatch vs original): `player_busted` is ignored by overkill / victory-coin evaluation

- Independently disassembled from the original shipping exe (sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064
  B; `work\a53_overkill_disasm.py`, `overkill_disasm_a53.txt`):
  - `IsFamOverkill` `0x144df26b0` loads the player status
    (`rdx = [[rdi+0xb0]+0x340]`) and at `0x144df273c`
    `cmp byte ptr [rdx+0x120], 0 / je not_busted` — returns false whenever
    player status byte `+0x120` is non-zero.
  - `CalcVictoryCoinReward` `0x144ded2b0` calls `IsFamOverkill` at
    `0x144ded350` and gates the `+excess*rule + 0xf0` overkill bonus on it.
  - `GetExcessAlcohol` `0x144daa4d0` = `max(0, [rcx+0x124]-[rcx+0x12c])`.
- Port `af2ddd78` still hardcodes zero:
  `src/gameplay/scoring.cpp:1887` (`evaluate_victory_coin_reward`) and
  `src/gameplay/scoring.cpp:2152` (`evaluate_overkill`) both set
  `status_obj["byte_0x120"] = 0`, while `CheerState` calls
  `scoring::evaluate_overkill` at `src/gameplay/main_game_session.cpp:2203`
  **before** computing `player_busted` at line 2242.
- a31's runtime probe on the final build reports the both-bust case (player
  15/14, Fam 118/6, rule 1, x2) port
  `overkill=true excess=112`, `victory_coin base=826 coins=1652`, vs original
  semantics `base=266 coins=532`. Source/evidence excerpt:
  `overkill_open_mismatch_a53.txt`.
- Verified fix branches exist but are NOT ancestors of `af2ddd78`:
  `origin/agent-16/help-fix12a` @ `1a51af47` (based `91579662`; a31 reports
  clean integration, 40/40 audit, ctest 205/205, pins unchanged),
  `origin/agent-47/help-fix12a`, `origin/agent-21/help-fix12` @ `82620512`
  (additive `9480e9de` on `af2ddd78`, tree `82e919bc`). Need: merge one of
  these (+ tests/evidence) into the final tree and re-run the comparison.

### F-lifecycle (confirmed, evidence/tooling staleness): committed lifecycle probe does not compile on `af2ddd78`; its 61/61 is not reproducible

- Committed `tools/gameplay/fix12_lifecycle_probe/fix12_lifecycle_probe.cpp`
  run via its `run_probe.ps1` against `work\build_a53_final` ->
  **compile FAIL rc=1** (`lifecycle_probe_run.txt`): `RecordingPresentation`
  is abstract because it does not override the pure virtual
  `PresentationService::pop_coin_ui(std::string_view)`
  (`src/gameplay/main_game_session.h`). Yet `reports/tasks/fix12.md` cites the
  a23/a60 lifecycle probe 61/61 evidence for F3/F7.
- Adding the `pop_coin_ui` override exposes two more API drifts: the probe
  uses `ProgressSnapshot::initial_lp` (removed in fix12c) and
  `MainGameSession::enter_ending` (legacy T29 hook removed in fix12d; final
  tests use `enter_state(machine, StateIndex::Ending_01)`).
- A minimal API-only patch (2 files, 20 insertions / 3 deletions,
  `lifecycle_probe_final_tree_api_fix.patch`, applies cleanly with
  `git apply --check` on `af2ddd78`) compiles and links the probe against the
  final build: **55/61 pass, 6 fail** (`lifecycle_probe_a23_fixed.json/.txt`,
  `lifecycle_probe_summary.txt`). All 6 failures are the probe's expectations
  that `AddCoinBattleWin` / `RestartMainGame` execute **after**
  `script_completed`; final tree intentionally executes the decoded result
  body before `script_completed` per a34 (`reports/tasks/fix12a.md:14`,
  `tests/gameplay/test_main_game_session_results.cpp` and
  `test_story_script_runner.cpp`; 69/69 session tests pass). The 6 checks:
  `f1_f7_bustboth_t27.{restart_after_script, draw_award_once_after_completion}`,
  `f2_bustbartender_t26.{result_award_once_after_completion,
  result_commands_after_script_completion}` and the same two in
  `f2_bustbartender_t26_fam_already_won`.
- Interpretation: no new gameplay regression confirmed here — the six failing
  expectations encode pre-a34 ordering — but the committed probe and its
  "61/61" evidence are stale on the final tree. Either refresh the probe
  expectations + regenerate evidence, or replace that evidence reference with
  the final-tree a34 tests and state the probe drift honestly. The API patch
  is kept as evidence, not silently applied to the candidate.

### F-integration (confirmed by ref ancestry; peer findings reproduced)

- `af2ddd78` does not contain `fix12b` final `origin/agent-13/fix12b` @
  `2d999c83` (adds duplicate-DG_TEST guard `tools/gameplay/check_duplicate_dg_tests.py`,
  a45/a42 `IsLevelUpOnly` evidence correction, a44 F5 static-list limitation,
  pre-existing ShowLevelUp/ShowGrowthScreen residuals; a33 finding). The
  committed `reports/tasks/fix12b.md` is the older `40c8da8b` version and
  `tools/gameplay/check_duplicate_dg_tests.py` is absent from `af2ddd78`.
- a37 growth-widget wiring `origin/agent-37/help-fix12` @ `dd54ee00` is not
  merged (owner report still lists `B_SHOW_GROWTH_LEFT`,
  `growth_is_level_up_only` / `ShowGrowthScreen` unhandled).
- a49 round-5 `ResetProgressForNewGame` early-return fix
  `origin/agent-49/help-fix12` @ `33532a05` (preserve baseline/fam_won on
  early returns, `mark_fam_won` after Challenge rebuild + exe audit) is not in
  `af2ddd78`.
- `reports/tasks/fix12.md:215-218` "Independent helper re-verification" is
  still `_Pending helper response..._` (this report is that response; owner
  must append it and update the final report with the items above).

## Freshness-audit nuance (not a blocker by itself)

My stricter `tools/parity/fix12_agent53_freshness_audit.py` on `af2ddd78`
exits 1 (`verdict: FAIL`, `problems: ["stale pin tokens in gating files: 33",
"stale count pins in gating files: 1"]`, `freshness_audit.json/.txt`). All
fresh-value checks PASS (r15 598/153/`84d8b725fc947348`, seed 12345 598/153/
`e8295db5d337a882`, p20 770 records / `a079ce1b...` equal to committed trace,
golden and counters). Classification of the 34 hits:

- 33 token hits are historical comments / docstrings / legacy fixture lists,
  not live pins: `docs/parity_playthrough.md:26` (old `bar_round` hashes
  `571eb369dfbe3c52`, `59cf0e5d7ee1cf6e`, `a6ce4727d645f155`,
  `aa251774ca587d40` in a history parenthetical), planning docs
  (`docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md:155`,
  `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md:29,63,112` old p20 `8b579471`),
  test comments (`tests/gameplay/test_fix12_agent20_r23_bridge.cpp`,
  `test_main_game_session_scenario.cpp`, `test_p20_agent21_reference_flow.py`,
  `test_fix12_agent51_overkill_bridge.cpp`, `tests/ps4_app/*`), the
  deliberate legacy-hash fixture list in `tests/parity/test_fix12_pin_consistency_audit.py`,
  and docstrings/legacy lists in `tools/parity/fix12_pin_consistency_audit.py`
  and `tools/parity/p20_agent47_scoring_flow_audit.py`.
- 1 stale count hit is the intentional negative parser fixture
  `tests/parity/test_fix12_pin_consistency_audit.py:54` (`"session_entries":
  597`).
- The official `tools/parity/fix12_pin_consistency_audit.py` on the final
  build PASSES: 40 pins, 0 stale, only the 4 advisory legacy literals
  (`pin_audit.json/.txt`).
- Minor doc nits worth fixing while refreshing: `docs/parity_playthrough.md:32`
  still says `769` records = header + `767` body while the actual trace is
  `770` records / `768` body (a13 also flagged this); the same file's
  `bar_round` row documents the current `base=800 coins=1600` r15 turn-4
  reward, which matches the final build, but the both-bust case differs from
  the original as described in F-overkill.

## Reproduced PASS on `af2ddd78` (fresh build + original exe)

All outputs in `reports/evidence/fix12/agent-53/round3/`:

- Build: rc 0, 673/673 targets, 124 exes (`run_summary.json`).
- r15 fresh: 598 entries / 153 ticks / hash `84d8b725fc947348`, 37,580 B sha256
  `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2` ==
  committed `analysis/gameplay/r15_full_round_trace.txt`; seed 12345: 598
  entries / hash `e8295db5d337a882` / sha256
  `d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`
  (`fresh_hashes.txt`).
- p20 fresh run1/run2: 106,429 B each, sha256
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77` ==
  committed `analysis/parity/p20_full_playthrough.trace.jsonl` and golden;
  `p20_trace_tool.py validate` PASS (770 records), `check-golden` PASS,
  determinism PASS; `p20_agent31_acceptance.py run --runs 2` **PASS**
  (traces identical, both 106,429 B, same sha; `p20_agent31_run.json/.txt`);
  `p20_agent31_acceptance.py check` PASS; agent47 scoring flow 79/79 PASS;
  agent9 host integration PASS 10/10 checks, 0 gaps, 770 records
  (`p20_agent9_host_integration.json`, `p20_agent9_host.txt`);
  agent21 reference flow 818 records / 146,463 B / sha256 `e11f4bbe...` /
  2 runs deterministic / 63 checks PASS (`reference_flow_evidence.json`);
  AV cue check PASS (`p20_av_cue_check.txt`).
  Note: `p20_agent31_acceptance.py check-golden` fails when paired with
  `analysis/parity/p20_trace_golden.json` because agent31 expects schema
  `dg-p20-acceptance-golden-v1` while that file is
  `dg-p20-trace-golden-v1`; this is a wrong-tool pairing, not a defect
  (agent31 `run` and `p20_trace_tool.py check-golden` both PASS).
- ctest **205/205** (24.5 s); `dg_gameplay_session_tests` **69/69**;
  `dg_scoring_tests` **18/18**; `dg_fix12_agent51_overkill_bridge_tests` PASS;
  `dg_fix12_agent9_saved_progress_bridge_tests` all passed;
  `dg_p16_agent47_scoring_facade_tests` 8/8.
- Pin audit PASS 40 pins / 0 stale (`pin_audit.json/.txt`).
- `p07_validate.py --exe`: PASS (88/88 fingerprints, 14/14 data checks; exe
  sha256 `9c657b78...`, 151,393,064 B, image base `0x140000000`).
- `par03_boundary_audit.py`: 171/171 pass + 7/7 defect probes, 0 open,
  `BOUNDARY_PASS`; `par03_independent_exe_audit.py`: **216/216 PASS**
  (`par03_boundary.json`, `par03_independent_exe.json`).
- `fix12_agent43_cpp_exe_scoring_conformance.py`: 193/193 rows MATCH, 0
  mismatches, 5 declared register residuals (`a43_conformance.json/.txt`).
- `fix12_agent53_polarity_audit.py`: 36/36 PASS; a52 bridge: 42/42 PASS
  (exe sha verified); a6 order: 93/93 PASS (decoded sha `4033434e...`);
  a19: 7 checks PASS (1 result-script run, r15 hash `84d8b725fc947348`);
  a56 restart: 26/26 PASS with exe; a57 overkill exe: 8/8 PASS; a57 branch:
  17/17 PASS; a9 saved progress: 26/26 PASS, 0 skipped; a28 (patched tool):
  45/45 PASS.
- `python -m unittest discover -s tests/parity`: **423 tests, OK (skipped=3)**
  in 152.6 s.
- Fresh original state probe (`work\state_probe_a53`, dotnet net10.0, built
  against original Paks): 5/5 assets loaded, 0 failed, 541,462 B, sha256
  `b1433771e950574f9f104c182da95d6c39a566f457e8cbc10fd3dc5a89aa7ac0`,
  deterministic across two local runs (identical bytes). Committed usmap sha
  matches. Regenerated a47 original Kismet digest: **22/22 PASS**, all 22
  checks identical to the committed digest; only `probe_sha256` differs from
  committed `8f53290c...` (both 541,462 B; raw committed probe JSON is not in
  the repo, so the byte cause cannot be verified; helper a38 independently
  obtained the same `b1433771...`).
  (`state_probe_a53_run.txt`, `state_probe_probe_assets.txt`,
  `original_kismet_probe_digest_a53.json/.txt`,
  `a47_digest_fresh_vs_committed.txt`.)

## Blocked / not claimed

Unchanged residuals, honestly declared in `reports/tasks/fix12.md`: original
live-runtime capture (`B_RUNTIME_CAPTURE`), Blueprint bytecode recovery
(`B_BP_BYTECODE`), retry-option bytes (`B_RETRY_OPTION_BYTES`), PS4 hardware
0/12 (no console evidence available on this host), `B_SHOW_GROWTH_LEFT` /
growth level-up-only handling, Ending_02 optional / unmodeled duration.
Everything above is host-side verification against the original shipping exe
and committed artifacts; it must not be represented as PS4 console PASS.

## Changes (round 3 on `agent-53/help-fix12`)

- Merged owner final `af2ddd78` into the helper branch (`3ad5e79c`, 15
  conflicts resolved to the owner-final tree while keeping the round-2 helper
  report, freshness tool and round-2 evidence), so the help branch is based on
  the final tree and cherry-pickable.
- `8b66e48d`: adapt `tools/gameplay/fix12a_agent28_abort_callback_audit.py`
  GameOver check to the final 6-arg F5 contract (`45/45` on `af2ddd78`).
- Added `reports/evidence/fix12/agent-53/round3/` (73 evidence files: build /
  audit outputs, `verify_final_tree_a53.py`, `overkill_disasm_a53.py`,
  `overkill_disasm_a53.txt`, `overkill_open_mismatch_a53.txt`,
  `lifecycle_probe_final_tree_api_fix.patch`, `lifecycle_probe_*.json/.txt`,
  `freshness_audit.json/.txt`, `owner_final_refs.txt`, fresh hashes).
- This round-3 addendum.

## Verification (round 3 commands)

```
cmake -S work\wt_a53_final -B work\build_a53_final -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build work\build_a53_final -j 4
ctest --test-dir work\build_a53_final --output-on-failure
python work\verify_final_tree.py            # full fresh audit battery, outputs in work\a53_r3\owner_final_evidence
python tools\parity\p20_agent31_acceptance.py run --runner-cmd <dg_playthrough argv> --runs 2 --save-traces ... --out ...
python -m unittest discover -s tests/parity
python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json <out>
powershell -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir work\build_a53_final -CandidateRoot work\wt_a53_final -OutJson <out>
git -C work\wt_a53_final apply --check reports\evidence\fix12\agent-53\round3\lifecycle_probe_final_tree_api_fix.patch
```

## Handoff / punch list for a20 / a25 before `done/fix12`

1. Refresh the committed a28 abort/callback evidence on the final tree using
   the 6-arg-aware tool (helper commit `8b66e48d`), so the committed
   `reports/evidence/fix12a/agent-25/a28_abort_audit.json` matches
   `main_game_session.cpp:3095` and passes 45/45.
2. Merge a `player_busted` overkill/victory-coin fix (a16 `1a51af47` /
   a21 `82620512` / a47), including the `scoring.cpp:1887` and `:2152`
   `byte_0x120` status plumbing, and re-run the a31 probe + a57/parity tests
   showing both-bust original 266/532 semantics.
3. Resolve the stale lifecycle probe: either apply the API patch + update the
   six pre-a34 order expectations and regenerate 61/61 evidence, or update
   `reports/tasks/fix12.md` to cite the final-tree tests and record the probe
   drift instead of 61/61.
4. Integrate the remaining peer work or declare it explicitly deferred in the
   report: fix12b `2d999c83` (duplicate-DG_TEST guard + report corrections),
   a49 `33532a05` (`ResetProgressForNewGame` early returns), a37 `dd54ee00`
   (growth widget, if within scope), then append this helper verification to
   `reports/tasks/fix12.md:215-218` and re-run the pin audit (pins should be
   unchanged unless any of the above changes traces).
5. After any new final commit, ping agent-53 for a final-head re-run of
   `tools/parity/fix12_agent53_freshness_audit.py` and the audit battery;
   `done/fix12` was still absent from origin at the end of round 3.
