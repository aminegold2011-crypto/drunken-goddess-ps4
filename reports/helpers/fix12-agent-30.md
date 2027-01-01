# fix12 — agent-30 helper: HideCoinUI integration-compatible sink fix on a20 F1/F2 integration + independent original-Kismet cross-review

## Summary

Round 3 (current branch head): fast-forwarded `agent-30/help-fix12` onto the
newest F1/F2 integration `origin/agent-20/help-fix12 @ f973d763` (which already
contains my round-1 commit `29e276e0`, agent-50's MarkFamWon polarity fix and
the a30 Kismet gates), then fixed the one concrete defect found in review of
`f973d763`: its `PresentationService::call_widget_function(widget, function)`
sink is incompatible with the decoded original `BP_ChobiCommand_HideCoinUI_C`
bytecode contract and with agent-23's independent lifecycle probe v2, which
expects a dedicated `out_coin_ui(widget)` presentation sink (`out_coin_ui_sink`).
The sink was replaced with `PresentationService::out_coin_ui(std::string_view
widget)` (`MemoryPresentationService` records `("out_coin_ui", widget)`),
HideCoinUI now calls `ctx.presentation->out_coin_ui("WB_MainGame")`, tests and
docs were updated, and the full verification matrix was re-run on this tree.

Final observed state on this branch: build exit 0 (667 targets), ctest
**201/201 passed**, r15 full round **576 entries, 32 ticks, hash
`3a80607ffc002bcb`** (34,823 B, sha256 `081074fb…`, byte-identical to the
committed pin), p20 playthrough **748 records / 746 body**, 102,233 B, sha256
`b4422c30…` (byte-identical to the committed pin; `validate` PASS,
`check-golden` PASS, `p20_agent47_scoring_flow_audit` **79/79 PASS**), `p07_validate.py --exe`
**OVERALL PASS** (5/5 data, 414/414 vectors, 30/30 dossier, 111/111 constants,
88/88 exe fingerprints + 14/14 data checks), fix12 script-command spec 81/81,
condition-default probe 11/11, parity unittests 77 OK, par03 boundary audit
171/171 PASS (known-defect probes 0/7 fixed, expected — fix03 not in this
branch), agent-23 lifecycle probe v2 **55/61** with runner shims
`mark_fam_won_signature=bool out_coin_ui_sink=yes` and **all in-slice F1/F2
checks passing** (BustBoth/T27 11/11, BustBartender/T26 18/18, T26 fam already
won 18/18); the only 6 probe failures are out-of-slice F5 (2, needs a18
`growth_is_level_up_only` writer) and F7 (4, needs a60/a35 GameOver-scope fix).

Branch lineage: `origin/agent-30/help-fix12` round 1 = `29e276e0` (cross-review
of a25 F1/F2 against original Kismet; fixed `bIsRecoverCoinFlip` gate, separate
`HideOverkillBonus` flag, dropped bogus victory `WinItemDrop` sequence), now an
ancestor of `origin/agent-20/help-fix12 @ f973d763`; round 3 commits sit on top
of `f973d763` on `agent-30/help-fix12`.

Evidence files: `reports/evidence/fix12/agent30/r3_verification_summary.json`,
`r3_lifecycle_probe_v2.json` (sha256 `f123c9c9…`), `r3_p20_agent47_audit.json`
(sha256 `7a43b717…`).

## Findings

1. **Decoded original `BP_ChobiCommand_HideCoinUI_C` calls `WB_MainGame.Out Coin
   UI` (confirmed from original exe/assets).** Agent-23's exe-derived ubergraph
   blueprint evidence (`origin/agent-23/help-fix12`,
   `reports/evidence/fix12/agent-23/original_f1_f2_command_blueprints.json`,
   verified locally against `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
   sha256 `9C657B7870BDF0CB08D55B69C1507CF6ADCF12938B225BD1109D7616CC5AA082`):
   `Execute @279` jumps to ubergraph `@264`; `GetAllWidgetsOfClass(WB_MainGame_C)`
   at `@25`; `Array_IsNotEmpty` guard `@139`; `Array_Get(0)` at `@153`;
   `EX_Context` with `EX_LocalVirtualFunction VirtualFunctionName="Out Coin UI"`
   at `@208`; non-empty branch `FinishExecute @10`; empty branch
   `FinishExecute @249`; facts: `virtual_calls_in_ubergraph=["Out Coin UI"]`,
   `calls_wb_maingame_out_coin_ui=true`, `remove_from_parent_or_visibility_refs=[]`,
   `hides_wb_maingame_widget_directly=false`. `WB_MainGame.Out Coin UI` entry
   `@15` calls `WB_Coin.End` (`Pop Coin UI` entry `@60` calls `WB_Coin.Start`).
2. **Defect in `f973d763`: a new pure virtual `call_widget_function(widget,
   function)` sink.** `f973d763` changed `PresentationService` (src/gameplay)
   by adding `virtual void call_widget_function(std::string_view, std::string_view) = 0`
   and recording `("widget_function", "WB_MainGame.OutCoinUI")`. This is not a
   decoded sink name: it breaks the `out_coin_ui` sink contract used by
   `fix12_lifecycle_probe` (agent-23) and by agent-4's `d842066f` evidence
   (`out_coin_ui_sink=no` in the runner shim means HideCoinUI sink checks fail
   x3–x6 on any candidate). The widget does not have a Blueprint function
   literally named `OutCoinUI`; the UFunction is `"Out Coin UI"`, and the host
   contract is a dedicated `out_coin_ui(widget)` call meaning "invoke
   `WB_MainGame_C.Out Coin UI()` (-> `WB_Coin.End`), not hide the widget".
3. **Fix:** replaced `call_widget_function` with
   `virtual void out_coin_ui(std::string_view widget) = 0` in
   `src/gameplay/main_game_session.h`; `MemoryPresentationService::out_coin_ui`
   records `push("out_coin_ui", std::string(widget))`; HideCoinUI effect in
   `apply_battle_result_script_commands` (`src/gameplay/main_game_session.cpp`)
   now calls `ctx.presentation->out_coin_ui("WB_MainGame")`. Tests assert
   `presentation->has("out_coin_ui", "WB_MainGame")` and still assert no
   `hide_widget:WB_MainGame`; `docs/gameplay/session_controller.md` updated.
   No other implementers of gameplay `PresentationService` exist in the tree
   (build clean); no `call_widget_function`/`widget_function` references remain
   (`grep -rn` over `src tests tools docs` = empty).
4. **Round-1 findings retained (original Kismet cross-review of a25 F1/F2).**
   Default `bIsRecoverCoinFlip=false` path creates no `WB_CoinFlip`; recover
   coin-flip is opt-in; `HideOverkillBonus` is an independent plan flag
   (present in `CS_Battle_Win #54` / `CS_EVENT_010_00 #21`, absent from
   `CS_EVENT_110_00`); `CurveFloat_WinItemDrop` belongs only to Start Select
   Reward Item (`@7302 -> @3758`) and was dropped from victory coin award.
   These are all preserved in `f973d763` and confirmed passing by probe v2
   (`result_no_win_itemdrop_sequence`, HideOverkill tests, bIsRecoverCoinFlip
   gate checks).
5. **Out-of-slice residuals confirmed by probe v2 on this tree (not
   regressions):**
   - F5 `f5_gameover` 6/8: `wb_gameover_absent_before_completion` (actual
     `show_widget WB_GameOver count=1`) and `growth_absent_before_completion`
     (actual `xp=1 dialog=1 save=1`). The F5 `growth_is_level_up_only`
     producer/GameOver script-completion-timing rewrite owned by agent-18/57
     is not in this base. `grep -rn growth_is_level_up_only src tests` on this
     tree returns no matches (verified): the F5 fix lives on `agent-18` and
     `agent-57` R3 trees, not on `f973d763`.
   - F7 `f7_ending_01` 2/6: duplicate `CS_Battle_GameOver` async dispatch during
     ending (`calls=2`, `sync=1 async=1`, `WB_GameOver count=2`, unexpected
     `to=GameOver` transition). Owned by agent-60/35/57 F7 slice; minimal fix
     exists on `origin/agent-35/help-fix12 @ 7ac841c0`.

## Changes

- `src/gameplay/main_game_session.h`: replaced pure virtual
  `call_widget_function(widget, function)` with `out_coin_ui(widget)` on
  `PresentationService`; replaced `MemoryPresentationService::call_widget_function`
  override with `out_coin_ui`.
- `src/gameplay/main_game_session.cpp`:
  `MemoryPresentationService::out_coin_ui` pushes `("out_coin_ui", widget)`;
  HideCoinUI decoded command effect calls `ctx.presentation->out_coin_ui("WB_MainGame")`;
  comment documents the original BP offset `@208` and `WB_MainGame.Out Coin UI
  @15 -> WB_Coin.End`.
- `tests/gameplay/test_main_game_session_results.cpp`: 5 positive assertions
  changed from `has("widget_function", "WB_MainGame.OutCoinUI")` to
  `has("out_coin_ui", "WB_MainGame")`, 3 negative assertions changed to
  `!has("out_coin_ui", "WB_MainGame")`; comments updated.
- `tests/gameplay/test_main_game_session_evidence.cpp`: `r15_memory_services`
  calls `pres.out_coin_ui("WB_MainGame")`, event count 10 -> 11, checks
  `count("out_coin_ui") == 1` and `has("out_coin_ui", "WB_MainGame")`.
- `docs/gameplay/session_controller.md`: HideCoinUI wording updated to the
  `out_coin_ui("WB_MainGame")` sink (= `WB_MainGame_C.Out Coin UI()`).
- `reports/evidence/fix12/agent30/r3_lifecycle_probe_v2.json` (sha256
  `f123c9c943e31cc41ae5cc6011a42f6a340c4b1903aa8b8a9537fc7b0ede91ac`, 30,252 B),
  `r3_p20_agent47_audit.json` (sha256
  `7a43b717482d507028eae11f23dc2ecf34fd5b6cd3210b21f5eb5a0bd29a516f`, 10,773 B),
  `r3_verification_summary.json`, this report.
- No trace/golden/pin files changed: all fresh outputs are byte-identical to the
  pins inherited from `f973d763`.

## Verification

All commands run on 2027-01-01 from `C:\dgps4-a30` on branch
`agent-30/help-fix12` (base `f973d763` + the changes above).

- Branch ancestry check: `git merge --ff-only f973d763` succeeded on
  `agent-30/help-fix12` (round-1 `29e276e0` is an ancestor of `f973d763`).
- Configure/build:
  `cmake -S C:\dgps4-a30\repo -B C:\dgps4-a30\work\build-a30-fix12 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`
  then `cmake --build C:\dgps4-a30\work\build-a30-fix12 -j 8` — exit 0, 667
  targets linked (final lines: `[667/667]`, release binaries built).
- ctest: `ctest --test-dir work\build-a30-fix12 -j 8 --output-on-failure` —
  `100% tests passed, 0 tests failed out of 201` (Total Test time ~20.3 s).
- r15 full round: `work\build-a30-fix12\bin\dg_gameplay_session_trace.exe full_round`
  (run via PowerShell `>` giving CRLF; normalized CRLF->LF) —
  `entries=576, ticks=32, hash=3a80607ffc002bcb`, 34,823 B, sha256
  `081074fbe5c543b3be4dd3cd0e8341715676f68e8a5cd002140c4deebffeab7e`, byte-identical
  to `repo/analysis/gameplay/r15_full_round_trace.txt` (`normalized match: True`).
- p20 playthrough: `work\build-a30-fix12\bin\dg_playthrough.exe --repo-root repo --out work\p20_r3 --trace work\p20_r3\trace.jsonl --summary work\p20_r3\summary.json` —
  `ok=1 records=748 body_records=746 final_tick=2674 final_screen=load sha256=b4422c30a78f493ab985f260ba1e7420dd216bd249787661c225c0e9d9d0e7dc trace=work\p20_r3\trace.jsonl`,
  102,233 B, byte-identical to `repo/analysis/parity/p20_full_playthrough.trace.jsonl`.
  `python -X utf8 repo\tools\parity\p20_trace_tool.py validate --trace ...` —
  `PASS ... covered=boot,title,menu,bar_round,search,result,pause,settings,save,load`.
  `... check-golden --trace ... --golden repo\analysis\parity\p20_trace_golden.json`
  — `PASS golden=... trace_sha256=b4422c30... bytes=102233 records=748`.
  `python -X utf8 repo\tools\parity\p20_agent47_scoring_flow_audit.py --trace repo\analysis\parity\p20_full_playthrough.trace.jsonl --json-out work\ev_r3\p20_agent47_audit.json`
  — `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions conform)`.
- `python -X utf8 repo\tools\gameplay\p07_validate.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"`
  — `[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`, `[dossier]
  items 30/30 resolved=18 partial=12 blocked=0`, `[constants] 111/111 PASS`,
  `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS`,
  `OVERALL PASS` (exe sha256 `9c657b78...` verified locally, 151,393,064 B,
  image base `0x140000000`).
- `python -X utf8 repo\tools\parity\fix12_script_command_spec.py --repo repo --skip-exe --json-out work\ev_r3\script_spec.json`
  — `script_checks=81/81 exe_checks=0/0` (exe checks skipped; original-exe facts
  cited from committed derived evidence and local `p07_validate.py --exe` /
  probe above), `spec_canonical_sha256=e0b38ab0...`.
- `python -X utf8 repo\tools\parity\fix12_condition_default_probe.py --repo repo --skip-exe`
  — `offline_checks=11/11 exe_checks=0/0`, `PASS`.
- `python -X utf8 -m unittest repo.tests.parity.test_fix12_condition_default_probe repo.tests.parity.test_fix12_script_command_spec repo.tests.parity.test_p20_agent47_scoring_flow_audit repo.tests.parity.test_p20_trace_tool`
  — `Ran 77 tests ... OK (skipped=2)`.
- par03 boundary audit (agent-15's corrected script extracted to
  `work/par03_tools` from `origin/agent-15/help-fix12`, boundary vectors
  extracted to `work/par03_tools`, run against this build's harness):
  `python -X utf8 work\par03_tools\par03_boundary_audit.py --vectors work\par03_tools\par03_boundary_vectors.json --harness work\build-a30-fix12\bin\dg_p16_agent5_scoring_conformance.exe --out work\ev_r3\par03_boundary_audit.json`
  — `checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=0/7 open=7
  verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN` (known M1/M2/M3/M5/M6 defects are
  fixed only by agent-15's fix03 branch, not present in this tree; boundary
  invariants all pass).
- Agent-23 lifecycle probe v2 (extracted from
  `origin/agent-23/help-fix12:tools/gameplay/fix12_lifecycle_probe` to
  `%TEMP%\opencode\fix12_probe_r3`):
  `powershell -NoProfile -ExecutionPolicy Bypass -File ...\run_probe.ps1 -BuildDir C:\dgps4-a30\work\build-a30-fix12 -CandidateRoot C:\dgps4-a30\repo -OutJson C:\dgps4-a30\work\probe_r3.json -WorkDir ...`
  — runner shims printed `mark_fam_won_signature=bool out_coin_ui_sink=yes`;
  `fix12_lifecycle_probe checks=61 passed=55 failed=6`; per scenario:
  `f1_f7_bustboth_t27 11/11`, `f2_bustbartender_t26 18/18`,
  `f2_bustbartender_t26_fam_already_won 18/18`, `f5_gameover 6/8`,
  `f7_ending_01 2/6`. Key passes: `hide_coin_ui_out_coin_ui_sink` (both T26
  and fam-already-won) and `draw_hide_coin_ui_out_coin_ui_sink` (`actual=
  out_coin_ui_count=1 ideal_sink_present=yes`), polarity both ways
  (`initial fam_won=false -> CS_EVENT_010_00`; `fam_won=true -> CS_Battle_Win`),
  MarkFamWon before script, no extra script call, award once after completion,
  no `WinItemDrop` sequence, `hide_widget:WB_MainGame` count 0. The 6 failures
  are only the out-of-slice F5/F7 items listed in Findings #5 (identical on
  every candidate in agent-23's matrix that lacks a18 F5 / a60 F7 fixes).

## Handoff / Next steps

- **Integration:** this branch (`agent-30/help-fix12`) is ready to merge/follow
  on `agent-20/help-fix12 @ f973d763` into the a14 consolidated candidate. It
  is self-contained (gameplay session header/cpp + tests + docs + evidence);
  no pin regeneration is needed because fresh r15/playthrough/golden outputs are
  byte-identical to the inherited pins. If a14's consolidated tree merges the
  a18 F5 and a60/a35 F7 fixes, re-run the a23 probe there (expect 61/61 once
  F5/F7 land) and re-derive pins on the combined tree; do not copy hashes
  across merges.
- **Compatibility note for other branches:** `agent-4` (`d842066f`) and
  `agent-23` probe v2 use the `out_coin_ui(widget)` sink; any branch carrying
  `f973d763`'s `call_widget_function` API should switch to `out_coin_ui` (this
  commit) when merging. `event_runtime` has a separate `PresentationService`
  class unaffected by this change (build clean, 201/201 ctest).
- **Residual blockers (unchanged, truthful):**
  - F2 double-award multiplicity: **BLOCKED** on a live-original runtime capture
    (no live capture available; static exe/Blueprint evidence supports single
    `AddCoinBattleWin` award, but multiplicity cannot be closed without
    original runtime trace).
  - PS4 console hardware verification: **PENDING** (host/static evidence only).
  - F5 `growth_is_level_up_only` writer and F7 GameOver-scope: owned by
    a18/a57 and a60/a35; both are present on their branches (`agent-57` R3
    `768861d9`, `agent-35` `7ac841c0`) and must be merged into the consolidated
    candidate; not touched here to avoid cross-slice conflicts.
  - `par03` known-defect probes M1/M2/M3/M5/M6 (`defect_probes_fixed=0/7`) are
    fixed on `agent-15/help-fix12` (fix03) and need that branch merged.
