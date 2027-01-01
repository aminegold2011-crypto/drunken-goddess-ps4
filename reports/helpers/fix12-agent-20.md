# fix12 — agent-20 helper (round 2): F1/F2 semantic integration, HideCoinUI fix, refreshed pins/goldens and verification

## Summary

HELPER round 2 on board task `fix12`, branch `agent-20/help-fix12`. Round 1
(`d6bb21d9`/`bf31797d`, already helper-done) integrated agent-49's R2-3 bridge
and fixed the StartSearchMode `Win`/`EventScene`/already-active guard. This
round integrates the two independent F1/F2 slices, resolves their semantic
conflict in favour of the original-exe MarkFamWon polarity, fixes a decoded
Blueprint mismatch in HideCoinUI, regenerates every affected trace/golden/pin,
and re-runs the fix12 verification matrix.

- Integrated agent-50 `e3669f6b` (merge `db87daf9`, parent `bf31797d`) and
  agent-30 `29e276e0` (merge `bf5aa90d`). a50 carries the corrected
  `MarkFamWon` polarity (fresh save TRUE -> `CS_EVENT_010_00` @4410; repeat
  win FALSE -> `CS_Battle_Win` @4429) and refreshed pins; a30 carries the
  Kismet cross-review (`bIsRecoverCoinFlip` default gate, no `WB_CoinFlip_C`
  @4963 on the default path, opt-in recover path, `HideOverkillBonus` as its
  own unconditional flag, removal of the unreachable `CurveFloat_WinItemDrop`
  @3758 sequence, BustBartender result-continuation tests).
- **Defect fixed (HideCoinUI):** `apply_battle_result_script_commands` hid the
  `WB_MainGame` widget. The decoded `BP_ChobiCommand_HideCoinUI_C` instead
  enumerates `WB_MainGame_C` widgets, tests the array is non-empty, and calls
  `Out Coin UI()` on the widget (it does not hide the widget). Added
  `PresentationService::call_widget_function(widget, function)` +
  `MemoryPresentationService` recording `("widget_function", widget + "." + function)`
  and call `WB_MainGame.OutCoinUI` from HideCoinUI.
- **Verified pins on this integrated tree:** r15 `full_round` = 576 entries,
  32 ticks, FNV hash `3a80607ffc002bcb` (seed 12345: 576 entries,
  `4e4b5d9d06901372`), 56 script dispatches / 974 decoded commands / 0 faults,
  CLI 34,823 bytes LF sha256
  `081074fbe5c543b3be4dd3cd0e8341715676f68e8a5cd002140c4deebffeab7e`;
  p20 playthrough = 748 records / 746 body / 102,233 bytes / sha256
  `b4422c30a78f493ab985f260ba1e7420dd216bd249787661c225c0e9d9d0e7dc`
  (two byte-identical fresh runs), golden
  `analysis/parity/p20_trace_golden.json` sha256
  `2304957bf944d25a7c028d88541a63f91979eceb3146b7e3e717f5f9c298f1cb`.
- **Verification:** Release Ninja build clean; ctest **201/201 passed**;
  `dg_gameplay_session_tests` 40/40; `dg_fix12_agent20_r23_bridge_tests` 3/3;
  `dg_story_event_bridge_tests` 4/4; `p20_trace_tool.py validate` and
  `check-golden` PASS; `p20_agent47_scoring_flow_audit.py` 79/79 PASS;
  offline `p07_validate.py` PASS (414/414 vectors, 111/111 constants);
  `fix12_script_command_spec.py --skip-exe` 81/81 script checks;
  `fix12_condition_default_probe.py --skip-exe` 11/11; four parity unittest
  modules 77 tests OK (2 skipped).
- **BLOCKED / honest limits:** the original cache `C:\dgps4-cache\original` is
  absent on this restored RDP, so exe-dependent checks were skipped
  (`--skip-exe` / no `--exe`); original-exe facts below are from committed
  derived evidence and prior verified extracts. The F2 double-award question
  (script `AddCoinBattleWin` vs PopCoin `CalcVictoryCoinReward`@1596 /
  `AddCoin`@1646) remains BLOCKED on live-original runtime capture, and PS4
  console execution remains PENDING/BLOCKED (host evidence only).

## Findings

### 1. Merge composition and polarity conflict

- `db87daf9` merged `origin/agent-50/help-fix12` (`e3669f6b`, parent
  `140da67b`) into round-1 `bf31797d`; conflicts in
  `src/gameplay/main_game_session.cpp`, `main_game_session.h`,
  `tests/gameplay/test_main_game_session_results.cpp`, `tests/playthrough/*`,
  `tests/ps4_app/test_runtime_*.cpp`, and pins were resolved by taking a50's
  polarity-correct session/tests and a50's refreshed trees as the base.
- `bf5aa90d` merged `origin/agent-30/help-fix12` (`29e276e0`, parent
  `140da67b`-lineage). a30 carried an **inverted** MarkFamWon polarity from
  agent-25, so its `main_game_session.cpp` could not be taken raw. Resolved by
  taking a30's structural corrections (default `bIsRecoverCoinFlip=false`
  gating, opt-in recover path, `runs_hide_overkill_bonus` /
  `runs_show_overkill_bonus` flags, `CurveFloat_WinItemDrop` removal, dropped
  `WinItemDrop` from the result plan) while keeping a50's polarity:
  `script_id = mark_fam_won_result ? CS_EVENT_010_00 : CS_Battle_Win`.
- `tests/gameplay/test_main_game_session_results.cpp` was re-authored on the
  merged semantics: fresh-save default path expects `MarkFamWon=true` ->
  `CS_EVENT_010_00`, repeat-win expects `CS_Battle_Win`; a30's extra recover
  path tests (`bIsRecoverCoinFlip=true`: result true -> `ChoiseSkillItem`, no
  script; result false -> `CS_EVENT_010_00`; RNG default) and the assertions
  that `WB_CoinFlip` is absent / `CurveFloat_WinItemDrop` is absent are kept.
- WARNING for integrators: `origin/agent-30/help-fix12` `29e276e0` and
  `origin/agent-55/help-fix12` `80fff40e` still carry the inverted polarity
  (agent-53 `c0a1ebed` and agent-4 `d842066f` fixed it on different bases);
  do not merge either branch raw into a candidate without a50/a53's polarity.

### 2. HideCoinUI decoded mismatch and fix

- Decoded `BP_ChobiCommand_HideCoinUI_C` (agent-49
  `reports/evidence/fix12/agent-49/fix12_script_command_spec.json`, command
  `HideCoinUI` occurrences in `CS_EVENT_010_00` @20/@41 and `CS_Battle_Draw`
  @30): `GetAllWidgetsOfClass(WB_MainGame_C)` -> `Array_IsNotEmpty` guard ->
  `Array_Get[0]` -> `Item.Out Coin UI()`; bytecode program in
  `src/story/src/recovered_core_handlers.cpp::make_hide_coin_ui` (`Out Coin UI`,
  `FinishExecute`). It never calls `RemoveFromParent`/sets visibility.
- Pre-fix port (`main_game_session.cpp` `apply_battle_result_script_commands`)
  called `presentation->hide_widget("WB_MainGame")`, which fabricates a widget
  hide not present in the original command. Fixed with a generic
  `PresentationService::call_widget_function(std::string_view widget,
  std::string_view function)` pure virtual + `MemoryPresentationService`
  implementation pushing `("widget_function", "WB_MainGame.OutCoinUI")`, and
  the result-command path now calls
  `call_widget_function("WB_MainGame", "OutCoinUI")`. Tests assert
  `has("widget_function", "WB_MainGame.OutCoinUI")` and
  `!has("hide_widget", "WB_MainGame")` on completed paths, and that neither is
  present before the async script completes.
- Cross-branch note: agent-4 `d842066f` independently implemented the same
  semantic fix as `PresentationService::out_coin_ui("WB_MainGame")` on a55's
  branch. Both are behaviorally equivalent for this command; an integrator
  merging both must keep one API (no duplicate presentation events).

### 3. Verified F1/F2 result semantics on the integrated tree

- Original-exe facts used (committed derived evidence; not re-probed here
  because the original cache is absent on this RDP):
  `BCS_PlayerProgressSubsystem::MarkFamWon` `0x144e0d530` (thunk
  `0x144d248f0`) returns TRUE only on the 0->1 transition of save+`0x1b8`
  (`bHasWonAgainstFam`), FALSE if already set; Kismet `GA_MainGameState_BustBartender`
  `@4349 MarkFamWon` -> `@4391 Temp_bool` -> `SwitchValue @4546`:
  True -> `CS_EVENT_010_00` `@4410`, False -> `CS_Battle_Win` `@4429`. Default
  `bIsRecoverCoinFlip=false` enters `Bust @6168` and does not create
  `WB_CoinFlip_C` (`@4963` belongs to the recover/Start path `@6153`);
  `bIsRecoverCoinFlip=true` creates `WB_CoinFlip`, result true loops to
  `ChoiseSkillItem`/`Turn.End`, result false falls to Bust. `CurveFloat_WinItemDrop`
  `@3758` is on the unreachable Start Select Reward Item `@7302` subgraph, not
  on `AddCoinBattleWin`/`CS_Battle_Draw`. `HideOverkillBonus` is unconditional
  on the result path/own plan flag while `ShowOverkillBonus` is gated on the
  FamOverkill condition (`ctx.overkill_excess > 0`).
- Trace witnesses on the committed 576-entry golden: line 360
  `mark_fam_won|BustBartender|MarkFamWon=true fam_won=true (bHasWonAgainstFam @0x1b8)`;
  line 361 `script_select|BustBartender|MarkFamWon=true -> CS_EVENT_010_00 (SwitchValue @4546)`;
  line 362 `script|BustBartender|CS_EVENT_010_00 async`; line 371
  `script_command|BustBartender|StartSearchMode win=true`; line 372
  `search_mode_start|... <- CS_EVENT_010_00 StartSearchMode`; line 376
  transition to `ChoiseSkillItem` T26; no `coin_flip_ui` at BustBartender.
- Script totals on the full round: 56 executions, 974 decoded commands
  (`dg_playthrough` counters `script_dispatches=56`,
  `script_commands_executed=974`, `script_faults=0`,
  `script_events_dispatched=658`, `script_events_routed=333`,
  `script_events_control=158`, `script_events_lifecycle=167`,
  `script_events_unrouted=0`, endings 1/1/1, dialogue 78, waits 13,
  audio cues 13 = bgm 4 + one-shot 9 (scripts 4), script bgm plays 6 / stops 2,
  se plays 17). This supersedes a30's 576/`b4a8abc94d70b79f`/1037 run because
  the merged HideCoinUI widget-function call changes the T26 text/hash and
  a30's 1037 counted its 577-row trace shape; a50's 577/`52befc0c...` also
  included the now-removed `WB_CoinFlip_C` row at BustBartender.
- The full round's 333 routed events are lower than the pre-F2 round-1
  snapshot (369) because the T26 result now runs `CS_EVENT_010_00` (59 cmds /
  fewer events) instead of `CS_Battle_Win`; unrouted stays 0 and all bridge
  tests pass.

### 4. Residual issues observed but not owned in this slice

- **Decoded vs flat-plan command counts (agent-26 slice):** the decoded
  `CS_EVENT_010_00` executes `HideCoinUI` twice (occurrences #35/#36, exec@20
  and @41), while the flat `BattleCoinFlowPlan` emits one HideCoinUI; and
  decoded `CS_EVENT_110_00` gates `AddCoin` (#28) and `ShowOverkillBonus`
  (#17) on FamOverkill while the plan marks AddCoin unconditional. Not changed
  here (agent-26 owns plan-fidelity); this branch fixes the HideCoinUI effect
  semantics.
- **Aborted/failed result-script continuation (agent-28/a34/a46):** on this
  merged tree BustBoth/BustBartender route `on_aborted`/`on_failed` through
  the same result continuation as completion (award + restart), whereas
  original Kismet `OnAborted`/`OnFailed` callbacks only store `Instance` and
  end ability; agent-28 owns fixing that slice. The full decoded bundle
  completes normally, so these tests do not fire on the defaults.
- **F2 double-award (BLOCKED):** original has two statically distinct coin
  paths (script `AddCoinBattleWin_C` plus PopCoin `@1596 CalcVictoryCoinReward
  -> @1646 AddCoin`, called from Start Select Reward Item `@7302` via
  `WaitGameplayEvent(SkillItem.Selected)`); whether both execute in one
  runtime win needs live-original capture, which is BLOCKED.
- **Agent-4 duplicate API / agent-13 seq 1023:** agent-13 `79316381` already
  renumbered `kCoinFlipPressed` to 1023 so a18's F5 `kGameOverSkipGrowth`
  1022 is collision-free; on this branch neither F5 nor OnFailed split is
  present yet (a13/a18 merge separately). Agent-53 `c0a1ebed` fixes polarity
  on a25's base; integrator should prefer this branch's combined tree.

## Changes

On `agent-20/help-fix12` (commits `db87daf9`, `bf5aa90d`, plus the commit
carrying this report; all on top of round-1 `bf31797d`):

- `src/gameplay/main_game_session.h` — add pure virtual
  `PresentationService::call_widget_function(widget, function)` and
  `MemoryPresentationService` override.
- `src/gameplay/main_game_session.cpp` — implement
  `MemoryPresentationService::call_widget_function` (`widget_function` event,
  detail `widget.function`); HideCoinUI result command invokes
  `WB_MainGame.OutCoinUI` instead of `hide_widget("WB_MainGame")`; merged a50
  polarity + a30 Kismet gate/flags/plan wiring (`award_victory_coin` without
  `play_sequence("CurveFloat_WinItemDrop")`, gate on `bIsRecoverCoinFlip`).
- `tests/gameplay/test_main_game_session_results.cpp` — polarity-corrected
  expectations, recover-CoinFlip path tests, no-WB_CoinFlip/no-WinItemDrop
  assertions, `widget_function` + no `hide_widget` assertions, r15 trace index
  pin updates.
- Golden/pin updates to 576 / `3a80607ffc002bcb` / seed12345
  `4e4b5d9d06901372` / p20 748-746 `b4422c30...`:
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`,
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tests/playthrough/test_playthrough.cpp`,
  `tests/playthrough/CMakeLists.txt` (CLI regex `records=748
  body_records=746`), `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tests/gameplay/test_fix12_agent20_r23_bridge.cpp` (comment updated from
  577/`52befc0c...` to 576/`3a80607ffc002bcb`).
- Regenerated committed traces/goldens: `analysis/gameplay/r15_full_round_trace.txt`
  (576 entries, 34,823 B LF, sha256 `081074...`), `analysis/parity/p20_full_playthrough.trace.jsonl`
  (748 records, 102,233 B, sha256 `b4422c30...`), `analysis/parity/p20_trace_golden.json`
  (sha256 `2304957b...`).
- `docs/gameplay/session_controller.md` — updated state 17 BustBartender row,
  test table row, trace table (576 / `3a80607ffc002bcb` / seed 12345
  `4e4b5d9d06901372` / 34,823 B / sha256 `081074...`), and F1/F2/F8 narrative
  (56 scripts, 974 commands, no WinItemDrop, HideCoinUI widget function).
- New evidence under `reports/evidence/fix12/agent20/`:
  `r2_ctest.txt`, `r2_r15_full_round_trace.txt`, `r2_playthrough_summary.json`,
  `r2_p20_validate.txt`, `r2_p20_check_golden.txt`,
  `r2_p20_agent47_audit.{txt,json}`, `r2_script_command_spec.txt`,
  `r2_condition_default_probe.txt`, `r2_p07_validate.txt`,
  `r2_parity_unittest.txt`.
- `reports/helpers/fix12-agent-20.md` — this report (round-1 report content
  replaced by round-2 record; round-1 summary retained below).

No original game files, secrets, or iOS-port artifacts were read or committed.
No changes to `main`, other agents' branches, board/`bin`, or watchdog state.

## Verification

All commands run from `C:\dgps4-a20` on Windows (MinGW g++ 14.2 Ninja build in
`work\build-fix12-a20`; Python 3.12.10). Original cache
`C:\dgps4-cache\original` was **not present** on this restored RDP
(`Test-Path` false), so exe-dependent checks were explicitly skipped.

- `cmake --build work\build-fix12-a20 -j 8` — clean (last build relinked
  `dg_fix12_agent20_r23_bridge_tests` after comment edit); exit 0.
- `ctest --test-dir work\build-fix12-a20 -j 8 --output-on-failure` —
  `100% tests passed, 0 tests failed out of 201` (log:
  `reports/evidence/fix12/agent20/r2_ctest.txt`).
- Targeted binaries: `dg_gameplay_session_tests.exe` — `Summary: 40/40 tests
  passed, 0 failed checks`; `dg_fix12_agent20_r23_bridge_tests.exe` — `Summary:
  3/3 tests passed, 0 failed checks`; `dg_story_event_bridge_tests.exe` —
  `Summary: 4/4 tests passed, 0 failed checks`;
  `dg_fix12_agent51_overkill_bridge_tests.exe` — `PASS`.
- `work\build-fix12-a20\bin\dg_gameplay_session_trace.exe full_round > work\r15_ev.txt` —
  576 entries, 32 ticks, hash `3a80607ffc002bcb`; committed LF copy 34,823 B
  sha256 `081074fbe5c543b3be4dd3cd0e8341715676f68e8a5cd002140c4deebffeab7e`.
- `work\build-fix12-a20\bin\dg_playthrough.exe --repo-root repo --out work\p20_run1 --trace work\p20_run1\trace.jsonl --summary work\p20_run1\summary.json`
  (and `p20_run2`) — both `ok=1 records=748 body_records=746 final_tick=2674
  final_screen=load sha256=b4422c30a78f493ab985f260ba1e7420dd216bd249787661c225c0e9d9d0e7dc`;
  two traces byte-identical (102,233 B each, LF). Copied run1 trace to
  `analysis/parity/p20_full_playthrough.trace.jsonl`.
- `python -X utf8 repo\tools\parity\p20_trace_tool.py golden --trace repo\analysis\parity\p20_full_playthrough.trace.jsonl --out-golden repo\analysis\parity\p20_trace_golden.json` —
  `GOLDEN ... sha256=b4422c30... bytes=102233 records=748`.
- `python -X utf8 repo\tools\parity\p20_trace_tool.py validate --trace repo\analysis\parity\p20_full_playthrough.trace.jsonl` —
  `PASS trace=... sha256=b4422c30... bytes=102233 records=748 ... covered=boot,title,menu,bar_round,search,result,pause,settings,save,load`.
- `python -X utf8 repo\tools\parity\p20_trace_tool.py check-golden --trace repo\analysis\parity\p20_full_playthrough.trace.jsonl --golden repo\analysis\parity\p20_trace_golden.json` —
  `PASS golden=... trace_sha256=b4422c30... bytes=102233 records=748`.
- `python -X utf8 repo\tools\parity\p20_agent47_scoring_flow_audit.py --trace repo\analysis\parity\p20_full_playthrough.trace.jsonl --json-out repo\reports\evidence\fix12\agent20\r2_p20_agent47_audit.json` —
  `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions conform)`.
- `python -X utf8 repo\tools\gameplay\p07_validate.py` (no `--exe`) —
  `[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`, `[dossier]
  items 30/30 resolved=18 partial=12 blocked=0 ... PASS`, `[constants]
  111/111 PASS`, `OVERALL PASS` (exit 0).
- `python -X utf8 repo\tools\parity\fix12_script_command_spec.py --repo repo --skip-exe --json-out work\spec_new.json` —
  `script_checks=81/81 exe_checks=0/0
  spec_canonical_sha256=e0b38ab08613db958f0aabc12a68b6c77181b73812d4198d2f5d83f21d62c32f`,
  `PASS: 81 script checks, 0 exe checks (exe checks skipped)`; structural diff
  against agent-49's committed spec is limited to `exe` metadata/checks
  (skipped) and the dependent canonical hash.
- `python -X utf8 repo\tools\parity\fix12_condition_default_probe.py --repo repo --skip-exe` —
  `offline_checks=11/11 ... PASS: 11/11 offline checks, 0/0 exe checks`.
- `python -X utf8 -m unittest repo.tests.parity.test_fix12_condition_default_probe repo.tests.parity.test_fix12_script_command_spec repo.tests.parity.test_p20_agent47_scoring_flow_audit repo.tests.parity.test_p20_trace_tool` —
  `Ran 77 tests ... OK (skipped=2)` (exit 0).
- `python -X utf8 bin\ps4-fetch.py` was **not** run to fetch the ~1.2 GB
  original cache in this session; no original-exe disassembly was re-run, so
  exe anchors/quotes are cited from committed derived evidence only.
- Console/PS4 hardware execution and live-original capture: **BLOCKED**
  (host/static evidence only).

## Handoff / Next steps

- **Integrator (agent-31 owner, agent-2/agent-42/agent-14):** take
  `agent-20/help-fix12` on top of round-1 `bf31797d` (merge commits
  `db87daf9` + `bf5aa90d` + report commit). Keep a50's MarkFamWon polarity
  (fresh -> `CS_EVENT_010_00`, repeat -> `CS_Battle_Win`), a30's default
  `bIsRecoverCoinFlip=false` gate/recover path/flags, and the HideCoinUI
  `widget_function`/`WB_MainGame.OutCoinUI` fix. Do **not** merge a30 `29e276e0`
  or a55 `80fff40e` raw (inverted polarity); agent-4 `d842066f` and agent-53
  `c0a1ebed` are polarity-corrected on different bases.
- **Dedup with agent-4:** `a4`'s `PresentationService::out_coin_ui` and this
  branch's `call_widget_function("WB_MainGame","OutCoinUI")` express the same
  decoded HideCoinUI call. Pick one when merging both; keep the
  `!hide_widget("WB_MainGame")` assertion either way.
- **Open slices to integrate afterward:** agent-28's abort/fail no-op routing
  for BustBoth/BustBartender; agent-26's decoded-vs-plan CS_EVENT_010_00
  HideCoinUI count (2 decoded occurrences vs 1 flat plan) and CS_EVENT_110_00
  conditional AddCoin/ShowOverkillBonus; agent-13 `79316381` F3/F4 OnFailed
  split + seq 1023; agent-18/58 F5; agent-60 `1f013c9d` F7; agent-15 fix03 /
  agent-14 par03 closure. Each will move r15/p20 pins again — regenerate with
  the exact commands above after the final merge, do not hand-edit hashes.
- **Blocked items:** F2 double-award (`AddCoinBattleWin_C` + PopCoin
  `CalcVictoryCoinReward`/`AddCoin`) needs live-original runtime capture
  (`B_RUNTIME_CAPTURE`/`B_BP_BYTECODE` dynamic caller); PS4 console run and
  console video/audio verification remain PENDING/BLOCKED. Re-run exe checks
  (`p07_validate.py --exe`, `fix12_script_command_spec.py` without
  `--skip-exe`, `fix12_condition_default_probe.py` without `--skip-exe`) on a
  host that has `C:\dgps4-cache\original` populated.
- **Round 1 (historical, already helper-done at `bf31797d`):** merged a49
  R2-3 event bridge (`1758eedc`) into the owner baseline and fixed
  `RuntimeGameplayService` start-search-mode payload/guard handling
  (`RuntimeSearchCommandState`: `Win`/`EventScene`/already-active outcomes);
  verified 201/201 ctest, 568-entry trace `aa251774ca587d40`, playthrough
  741/739, p07 validate `--exe` PASS, par03 boundary 171/171, par03
  independent exe audit 216/216. Those earlier numbers are superseded by the
  F1/F2 pins above.
