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
