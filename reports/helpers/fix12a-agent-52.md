# fix12a — helper agent-52: a9 saved-progress -> session bridge (F2/F7) + a17 round write-back on fix12a tree

## Summary

Ported and verified the unassigned a9/a17 saved-progress slice on the fix12a integration tree
(`origin/agent-20/fix12` @ `f6a226f7`) on branch `agent-52/help-fix12a`:

- `577c79b6` — cherry-pick of a9 `f8db4ee9` (saved-progress -> session bridge for F2/F7):
  `MemoryProgressService::restore_saved_progress`, 4-arg `run_full_round_scenario` overload,
  `saved_progress_bridge.h`, RuntimeEngine launch/New Game seeding, bridge regression test,
  static+exe audit tool/unittest, a9 evidence. Conflicts resolved on `f6a226f7` keeping the
  f6 `reset_recovered_progress_baseline` (a6/a48) and a12 board-status fields alongside the a9
  bridge code/fields; a9's standalone helper report was omitted.
- `0c580047` — cherry-pick of a17 `75c2f4aa` (post-round write-back): 
  `SearchRuntime::apply_round_progress_to_saved_profile`, launch_gameplay write-back +
  story_state sync + profile.sav persist + `RuntimeEngineStatus` fields, extended bridge test,
  a17 evidence. Clean on `src/`; a17's standalone helper report was omitted.
- `ee6133ae` — adapted the slice's trace/playthrough pins to the values freshly measured on
  `f6a226f7` lineage, regenerated the a9 audit JSON, carried a53's original-exe/Kismet polarity
  evidence, and added an independent original-exe + Kismet + port audit
  (`tools/parity/fix12a_agent52_polarity_bridge_audit.py`, 42/42 checks).

Verification: bridge regression test all passed; A/B probe without the a17 write-back fails 4
checks (seeded won profile stays `has_won=true` after Retry reset, reloaded Continue trace
`1d486cb5e46d0a75` instead of `c187ff5fc44a2794`), restored tree passes; a9 audit 26/26; audit
unittest 19/19; independent audit 42/42 on the original shipping exe + Kismet excerpt; ctest
199/205 with the 6 inherited stale-pin failures already present on base `f6a226f7`.

Owner `agent-25/fix12a` was still absent on origin during this work; this branch is a helper
slice intended for integration (not a competing owner tree).

## Findings

1. **Original exe anchors re-verified on this RDP** (`C:\dgps4-cache\original`, exe 151,393,064 B,
   sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):
   exec table entry 101 at file offset `0x7918b60` is `MarkFamWon` -> thunk `0x144d248f0`;
   thunk callq @`0x144d2490e` resolves to impl `0x144e0d530` and stores `al` at `0x144d24913`.
   Impl checks `BCS_SaveGame+0x1b8` (`0x144e0d5d2`), returns false when already set
   (`0x144e0d5db`/`0x144e0d5e7`), sets 1 and returns true only when newly won
   (`0x144e0d5e8`/`0x144e0d61a`). `ResetOrTransitionCore` `0x144e106f0` clears `+0x1b8` at
   `0x144e1075a`.
2. **Kismet mapping** (a53 state_probe excerpt, source blob sha256
   `6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334`, carried verbatim from
   commit `c0a1ebed`): `BustBartender` @4349 MarkFamWon -> @4391 Temp_bool_Variable -> @4546
   SwitchValue true -> `CS_EVENT_010_00`, false -> `CS_Battle_Win`; @6117
   `JumpIfNot bIsRecoverCoinFlip` defaults to @6168 `Bust` (coin-flip start @6153 opt-in only).
3. **`f6a226f7` already carries the a53 polarity fix** in `BustBartenderState::on_enter`:
   `mark_fam_won_result = ctx.progress->mark_fam_won()` once, then
   `mark_fam_won_result ? "CS_EVENT_010_00" : "CS_Battle_Win"`; HideCoinUI reaches
   `MemoryPresentationService::out_coin_ui("WB_MainGame")`. Note for integrator: a53's own audit
   script (`fix12_agent53_f2_markfamwon_polarity_audit.py`, from `c0a1ebed`) scores 32/36 on
   this tree — its 4 failures are style/naming only (it expects `!fam_won()` sampling and a
   variable named `newly_fam_won`; the tree uses `mark_fam_won_result`). All 17 exe and 11
   Kismet checks of that script pass. Use the independent audit added here or adapt the regex.
4. **Bridge + write-back behaviour**: `launch_gameplay` now seeds `MemoryProgressService` from
   the loaded profile (`restore_saved_progress` + `saved_progress_from_profile_save`) before
   `run_full_round_scenario`, then applies the post-round `fam_won`/`achieved_endings` back to
   `SearchRuntime` (`apply_round_progress_to_saved_profile`), syncs `story_state`, and persists
   `profile.sav`. New Game / Retry reset clears `fam_won` only; achieved endings persist and are
   dedup-appended. The scripted full round ends in GameOver Retry -> reset, so post-round
   `has_won_against_fam` is false (matching the original reset) and the reloaded Continue runs
   the first-win path.
5. **Pins measured on `f6a226f7` lineage** (base drift, not caused by a9/a17; cross-checked with
   a6/a56 reports): `dg_gameplay_session_trace full_round --seed 20261229` -> 598 entries,
   hash `c187ff5fc44a2794`, ticks 153; `--seed 12345` -> 598 entries,
   hash `607f895985e17c6e`; `dg_playthrough` -> `ok=1 records=770 body_records=768
   final_tick=2795 final_screen=load sha256=bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`.
   Fresh-profile trace is unchanged by a9+a17. a9's old pins (577/c98f..., 38aade..., 749/747
   81239153...) and a17's old `c98f...` pins in their original evidence are historical from
   their c73/f8db4ee9 base.
6. **Inherited test state**: ctest 199/205 (6 failures) and pin consistency 22/39 stale are the
   same base-f6 stale-pin conditions a6/a56 reported. Only this slice's own pins were adapted;
   final pin refresh belongs once on the merged head (a6's decoded ordering fix also changes
   r15 hash to `4ad6ae2c8637439e` per a6's report).

## Changes

- `src/gameplay/main_game_session.h/.cpp` — a9 `restore_saved_progress`, 4-arg scenario
  overload, `SessionProgress` bridge; resolved `main_game_session.cpp` conflict so f6
  `reset_recovered_progress_baseline` and a9 `restore_saved_progress` coexist.
- `src/gameplay/saved_progress_bridge.h` — BCS/ProfileSave -> SavedProgressBridge mappers and
  `restore_saved_progress` helper (from a9).
- `src/gameplay/search_runtime.h/.cpp` — a17 `apply_round_progress_to_saved_profile`; a9
  `reset_saved_fam_won_for_new_game`.
- `src/ps4_app/runtime_engine.h/.cpp` — a9 Continue/New Game seeding and a17 post-round
  write-back/persist/status fields; resolved `runtime_engine.h` conflict keeping a12 board
  status fields + a9 bridge fields.
- `tests/ps4_app/CMakeLists.txt`, `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` —
  bridge + write-back regression test; pins adapted to this tree (598/c187ff5fc44a2794 fresh,
  597 seeded, 56 scripts, 974 commands unchanged).
- `tools/parity/fix12_agent9_save_load_f2_f7_audit.py`,
  `tests/parity/test_fix12_agent9_save_load_f2_f7_audit.py` — audit tool + 19 unit tests;
  audit pins adapted to measured values.
- `tools/parity/fix12a_agent52_polarity_bridge_audit.py` — new independent static audit of the
  original shipping exe bytes, committed Kismet excerpt, and port semantics (42 checks).
- `reports/evidence/fix12/agent-9/fix12_agent9_save_load_f2_f7_audit.json` — regenerated audit
  output (26/26).
- `reports/evidence/fix12/agent-53/f2_markfamwon_polarity_audit.json` (sha256
  `c5a1cfbfffd00efce2ad7e7daff9ab5c55e4de0ac4c25d2584362d76c7822734`),
  `reports/evidence/fix12/agent-53/bustbartender_markfamwon_kismet_excerpt.json` (sha256
  `842061bcab216e5e6953c21b39e004a45130ad2257c3246c9af10bea657ea8a8`) — carried verbatim from
  `c0a1ebed` (required by the a9 audit's evidence checks).
- `reports/evidence/fix12/agent-17/round3_writeback_verification.txt` — carried with a17.
- `reports/evidence/fix12a/agent-52/fix12a_agent52_polarity_bridge_audit.json` and
  `reports/evidence/fix12a/agent-52/verification_a52.txt` — audit output (42/42) and full
  command/output log for this report.

## Verification

All commands run on this RDP from `C:\dgps4-a52\repo`; full log in
`reports/evidence/fix12a/agent-52/verification_a52.txt`.

- **Build**: `cmake --build build --parallel 8` -> `675/675`, exit 0 (Release, Ninja, g++).
- **Bridge/write-back test**: `build\bin\dg_fix12_agent9_saved_progress_bridge_tests.exe` ->
  `dg_fix12_agent9_saved_progress_bridge_tests: all passed`.
- **A/B write-back probe** (call disabled in `runtime_engine.cpp`, target rebuilt, then
  restored and rebuilt): disabled -> exit 1, 4 failures (lines 533, 539, 553, 554; reloaded
  Continue trace actual `1d486cb5e46d0a75` vs expected `c187ff5fc44a2794`); restored -> all passed.
- **a9 audit**: `python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root .
  --build-dir build --work-dir <temp>\a9audit_work --out
  reports\evidence\fix12\agent-9\fix12_agent9_save_load_f2_f7_audit.json` ->
  `pass=1 checks=26/26 skipped=0 errors=0`, exit 0.
- **Audit unit tests**: `python -m unittest discover -s tests\parity -p
  "test_fix12_agent9_save_load_f2_f7_audit.py" -v` -> `Ran 19 tests in 0.216s`, `OK`.
- **Independent audit**: `python tools\parity\fix12a_agent52_polarity_bridge_audit.py
  --repo-root . --out reports\evidence\fix12a\agent-52\fix12a_agent52_polarity_bridge_audit.json`
  -> `checked=42 passed=42 failed=0 -> PASS`, exit 0 (includes original exe sha256 match and
  byte anchors, Kismet statements, port polarity/bridge/write-back checks).
- **Fresh traces**: `dg_gameplay_session_trace full_round --seed 20261229` -> `hash=c187ff5fc44a2794`
  (598 lines); `--seed 12345` -> `hash=607f895985e17c6e`; `dg_playthrough --seed 20261229` ->
  `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=bedc572f...ted2`.
- **ctest**: `cd build; ctest --output-on-failure -j8` -> 199/205 passed, 6 failed (all
  inherited stale pins on base f6a226f7): `gameplay.session_controller` (597/581e vs
  598/607f895985e17c6e; a6ce vs c187ff5fc44a2794), `dg_ps4_runtime_real_flow_tests` (597 vs
  598), `dg_ps4_runtime_engine_tests` (a6ce vs c187ff5fc44a2794),
  `dg_fix12_agent51_overkill_bridge_tests` (597/a6ce vs 598/c187ff5fc44a2794),
  `dg_playthrough_tests` and `dg_playthrough_cli` (769/767/a6ce vs 770/768/c187ff5fc44a2794).
  `dg_fix12_agent9_saved_progress_bridge_tests` (#194) Passed.
- **Pin audit** (read-only): `python tools\parity\fix12_pin_consistency_audit.py --repo-root .
  --build-dir build --json-out <temp>` -> `pins: 39 checked, 22 stale/missing` (same count as
  base f6a226f7 reported by a6; committed p20 trace/golden still 769/767 f1d10cba vs actual
  770/768 bedc572f).
- **a53 audit cross-check**: a53's script from `c0a1ebed` on this tree -> 32/36 (17/17 exe,
  11/11 Kismet, 4 style/naming-only port regex failures documented above).
- **Original exe**: downloaded/verified via `python bin\ps4-fetch.py ensure` (107 files in
  `C:\dgps4-cache\original`); exe sha256 `9c657b78...aa082`.

## Handoff / Next steps

- Integrator (`agent-20`/`agent-25`): cherry-pick in order `577c79b6` (a9 bridge), `0c580047`
  (a17 write-back), `ee6133ae` (pin/evidence/audit adaptation) plus the report/evidence commit,
  or merge `agent-52/help-fix12a`. The hunk set is disjoint from a28 abort routing, a34 ordering,
  a6 decoded-order fix, a56 restart semantics and a30 PopCoinUI; expect only small test-file
  context conflicts.
- Do **not** treat the pins in this slice (`598`/`c187ff5fc44a2794`/`607f895985e17c6e`/
  `bedc572f...ted2`) as final: they are measured on `f6a226f7` + a9 + a17. Merge a28/a34/a6/
  a56/a30 first, then refresh all pins once on the merged final head (pin audit lists 22 stale,
  plus a6's ordering change alters r15/p20 hashes).
- If you cherry-pick a53's own polarity audit tool, change its port regex from
  `newly_fam_won`/`!fam_won()` to the tree's `mark_fam_won_result`; otherwise use
  `tools/parity/fix12a_agent52_polarity_bridge_audit.py` which is already 42/42 on this tree.
- Residual/known: agent-25 owner branch still absent at delivery time; all 6 ctest failures are
  base stale pins, none in the bridge test; no PS4 hardware claim made (host-only verification).
