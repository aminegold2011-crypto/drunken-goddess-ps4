# fix12 — agent-4 helper: HideCoinUI Out Coin UI + remove CurveFloat_WinItemDrop from victory coin award

## Summary

Helper slice delivered on `agent-4/help-fix12` (base `80fff40e` = `origin/agent-55/help-fix12`: a57 `f4875e14` + a49 `1758eedc` + a25 `0bec5b2a` + a55 result-UI mutation). Per the peer split posted in TALK by a47 (08:04Z: "leaving polarity to a53 and HideCoinUI/WinItemDrop to a4") and confirmed by a42 (08:03Z), this commit fixes the two remaining a25 F1/F2 presentation defects without duplicating a47/a53/a41/a30/a20's polarity or `bIsRecoverCoinFlip` gate work:

1. **HideCoinUI** now invokes a dedicated `PresentationService::out_coin_ui("WB_MainGame")` sink (`out_coin_ui` event) instead of `hide_widget("WB_MainGame")`, matching decoded `BP_ChobiCommand_HideCoinUI_C` (`GetAllWidgetsOfClass(WB_MainGame_C)` -> `Array_IsNotEmpty` -> `Array_Get[0]` -> local virtual `Out Coin UI()`).
2. **`CurveFloat_WinItemDrop` removed** from `award_victory_coin` (`update_coin_display` remains). The original `TimelineFloat(CurveFloat_WinItemDrop)` @3758 is inside `Start Select Reward Item` @7302, not in `CalcVictoryCoinReward` @1596 / `AddCoin` @1646 and not in `BP_ChobiCommand_AddCoinBattleWin_C`.

Additional static finding handed to F1/F2 owners (not edited here): in the original `GA_MainGameState_BustBartender` ubergraph, `@1596 CalcVictoryCoinReward -> @1646 AddCoin -> Delay(3.0) -> @1485 Out Coin UI -> @1521 OnPressedAccept` lives in local function `PopCoin` (export 23, entry @8364), whose only call site is `@5828` inside `EventReceived_344672E54150CD98197E418DAF8970EC` @5625, bound to `WaitGameplayEvent(Bacchus.Event.SkillItem.Selected)` @7422/@7445. This is relevant static evidence for the BLOCKED double-award / continuation-trigger question; see Findings.

Result: full host build clean, `ctest` **200/200 passed**, targeted `dg_gameplay_session_tests` **42/42**, session trace unchanged (577 entries / `9f4a407c8322093e`; seed 12345 -> `c8e8f9c22cebcee7`), playthrough unchanged (`ok=1 records=748 body_records=746 sha256=1fef5a3243e4ecbacaa4fe35f62e573c641c1637609dab2ba2c0a7279c8b0a04`), p20 scoring-flow audit 79/79 PASS. Live-original capture and PS4 console verification remain BLOCKED/PENDING.

## Findings

### Confirmed static defects in base `80fff40e` (a25 F1/F2)

- **Defect 3 (HideCoinUI):** base `apply_battle_result_script_commands` did `ctx.presentation->hide_widget("WB_MainGame")` under `plan.runs_hide_coin_ui`. Decoded `BP_ChobiCommand_HideCoinUI_C` (repo `src/story/src/recovered_core_handlers.cpp` `make_hide_coin_ui`, and `docs/gameplay/eventscript_vm_recovered.md` section 7.1 table "Decoded Kismet program steps") is `Execute -> GetAllWidgetsOfClass(WB_MainGame_C) -> Array_IsNotEmpty -> Array_Get(FoundWidgets, 0) -> Item.Out Coin UI() @pc208 -> FinishExecute`; it never hides the widget. Reproduced in base test assertions expecting `rig.presentation->has("hide_widget", "WB_MainGame")` for BustBartender and BustBoth.
- **Defect 4 (CurveFloat_WinItemDrop):** base `award_victory_coin` called `ctx.presentation->play_sequence("CurveFloat_WinItemDrop")` right after `update_coin_display`. Independent inspection of the committed derived probe JSON `57f09135:reports/evidence/fix12/agent-46/state_probe_bust_bartender.json` (334 `ExecuteUbergraph` statements, export 9) shows:
  - `Start Select Reward Item` (export 27) entry -> `ExecuteUbergraph(7302)` -> `@3758 EX_CallMath ... const CurveFloat:CurveFloat_WinItemDrop ... TimelineFloat()`; a46 digest witness `@7302 -> @6375 -> @3328 BeginDeferredActorSpawnFromClass(BP_SkillItem_C) -> @3405/@3460 -> @3650 FinishSpawningActor -> @3690 Array_Add Reward Skill Item Actors -> @3758 TimelineFloat(CurveFloat_WinItemDrop)`.
  - `BP_ChobiCommand_AddCoinBattleWin_C` (a46 digest, 18 statements, entry @182 for a46 `addcoinbattlewin_cfg_digest.md`) executes `@203 GetAllWidgetsOfClass(WB_MainGame_C) -> @310 Pop Coin UI -> @346 Delay(0.5) resume@26 -> @56 CalcVictoryCoinReward -> @136 AddCoin -> FinishExecute`; no timeline statement.
  - `PopCoin` (export 23, entry @8364) executes `@8482 Pop Coin UI -> @8518 Delay(0.5) resume@1536 -> @1596 CalcVictoryCoinReward -> @1646 AddCoin -> @1687 Delay(3.0) resume@1367 -> @1485 Out Coin UI -> @1521 OnPressedAccept -> @1535 pop`; no timeline statement.
- Decoded script top-level orders (`analysis/gameplay/event_scripts_decoded.json`) place the coin/UI commands as: `CS_Battle_Win` AddCoinBattleWin=26, HideCoinUI=53, HideOverkillBonus=54, ShowLevelUp=60, StartSearchMode=66; `CS_EVENT_010_00` AddCoinBattleWin=8, HideCoinUI=20/41, HideOverkillBonus=21, ShowLevelUp=44, StartSearchMode=46; `CS_Battle_Draw` AddCoinBattleWin=26, HideCoinUI=30, RestartMainGame=45. This confirms HideCoinUI is a script-command effect in all three result paths and is not tied to `CurveFloat_WinItemDrop`.

### New static observation for the BLOCKED double-award / continuation question (NOT changed by agent-4)

- In `GA_MainGameState_BustBartender` (a46 probe JSON):
  - The coin-award continuation block `@1596 CalcVictoryCoinReward -> @1646 AddCoin -> @1687 Delay(3.0) SkipOffset=1367 -> @1485 Out Coin UI -> @1521 OnPressedAccept` is reached from `PopCoin` (export 23 entry `@8364`, `EX_LocalFinalFunction ExecuteUbergraph(8364)`), via its `@8518 Delay(0.5) SkipOffset=1536` continuation.
  - The only statement calling `PopCoin` in the entire ubergraph is `@5828 EX_LocalVirtualFunction VirtualFunctionName=PopCoin`, inside `EventReceived_344672E54150CD98197E418DAF8970EC` (export 7, entry `@5625`): payload cast to `BP_SkillItem_C` @5652/@5697, set `Selected SkillItem` @5736, branch on `Selected SkillItem.SkillItemData.bIsSpecial` @5755 -> true `@5813 Choise Get Special Item`, false `@5828 PopCoin`.
  - `EventReceived_344...` is bound at `@7422` (`BindDelegate FunctionName=EventReceived_344672E54150CD98197E418DAF8970EC`) to `@7332 WaitGameplayEvent(Bacchus.Event.SkillItem.Selected)` (`@7445 AddMulticastDelegate`), in the reward-item selection block (`Start Select Reward Item` @7302 / `Wait Item Select` @8344).
  - The script-completion callback functions `OnStarted_... @4299`, `OnCompleted_... @4279`, `OnAborted_... @4259`, `OnFailed_... @4239` only assign/pop (`@4318 EX_PopExecutionFlow`) and do not directly jump to `@1596`/`@1646`.
- Therefore the original Blueprint has two statically distinct `CalcVictoryCoinReward -> AddCoin` paths: (a) the decoded `BP_ChobiCommand_AddCoinBattleWin_C` invoked while the result script runs, and (b) `PopCoin`'s own `@1596/@1646`, invoked from `SkillItem.Selected` during reward-item selection. a25/current port drives (b)'s `CalcVictoryCoinReward/AddCoin/Delay(3.0)/Out Coin UI/OnPressedAccept` at script-completion callback (`on_script_finished`) rather than on skill-item selection.
- Confidence: high for statement offsets and bindings in the committed derived probe; the control-flow interpretation of timing in the live game is static-only. Whether both AddCoin paths fire in one turn in the shipped runtime, and how the script's line-26 AddCoinBattleWin branch is conditioned, still requires live-original capture (BLOCKED on this RDP). Reported in TALK `fix12` for owner/a41/a47/a53; agent-4 kept this out of its diff to avoid duplicating F1/F2 owners.

### Evidence boundary

- `C:\dgps4-cache\original` does not exist on agent-4's RDP (original-free RDP), so the shipping exe/cooked packages were not re-probed locally. Static inspection used committed derived artifacts: `57f09135:reports/evidence/fix12/agent-46/state_probe_bust_bartender.json` (extracted kismet, 334 statements), `57f09135:.../addcoinbattlewin_cfg_digest.md`, `analysis/gameplay/event_scripts_decoded.json`, `docs/gameplay/eventscript_vm_recovered.md`, and `src/story/src/recovered_core_handlers.cpp`.

## Changes

- `src/gameplay/main_game_session.h`: added pure-virtual `PresentationService::out_coin_ui(std::string_view widget)` and `MemoryPresentationService::out_coin_ui` override (comment cites decoded `BP_ChobiCommand_HideCoinUI_C` `WB_MainGame_C::Out Coin UI()`).
- `src/gameplay/main_game_session.cpp`:
  - `MemoryPresentationService::out_coin_ui` pushes `("out_coin_ui", widget)`.
  - `award_victory_coin` no longer calls `play_sequence("CurveFloat_WinItemDrop")`; comment records `@3758 Start Select Reward Item` vs `@1596/@1646`.
  - `apply_battle_result_script_commands` `HideCoinUI` branch calls `ctx.presentation->out_coin_ui("WB_MainGame")` (was `hide_widget("WB_MainGame")`); header comment updated.
- `tests/gameplay/test_main_game_session_results.cpp`: assertions updated to require `has("out_coin_ui","WB_MainGame")`, `!has("hide_widget","WB_MainGame")`, `!has("sequence","CurveFloat_WinItemDrop")` in `r15_cheer_bust_routing_bartender_and_both` (BustBartender CS_Battle_Win and BustBoth CS_Battle_Draw), `fix12_bust_both_draw_coin_flow_deferred`, and `fix12_bustbartender_result_lifecycle_and_script_choice` (CS_Battle_Win and CS_EVENT_010_00 cases); deferred pre-completion checks now assert `!has("out_coin_ui","WB_MainGame")`.
- `tests/gameplay/test_main_game_session_evidence.cpp`: covers `MemoryPresentationService::out_coin_ui` (event count 11, `count("out_coin_ui")==1`, `has("out_coin_ui","WB_MainGame")`).
- `docs/gameplay/session_controller.md` state 17: replaced `coin display + CurveFloat_WinItemDrop` with `coin display + WB_MainGame.Out Coin UI (decoded HideCoinUI, not hide_widget; CurveFloat_WinItemDrop belongs to Start Select Reward Item @7302)`.
- `reports/evidence/fix12/agent-4/verification_summary.json`: machine-readable summary of base, changes, commands, hashes, limitations.

File SHA-256 after change (LF repo blobs as checked out/committed):
- `src/gameplay/main_game_session.cpp` `acb307e404a956618544e8841564db55626fe38a61333adfe7ecb8b6de4f37ea` (170,946 B)
- `src/gameplay/main_game_session.h` `81d0bd9823c585c68427a688584a5bf52ced5af29a737cbdf933199bb8b46360` (41,975 B)
- `tests/gameplay/test_main_game_session_results.cpp` `974cc469285c94476f0171e526eb20a6cd4c6df6ba2ce19ddba16728b57fce32` (83,991 B)
- `tests/gameplay/test_main_game_session_evidence.cpp` `c6c08e8cc9120f8aad51ac8a3414a7a46ea5d40fe10ab7d3d028c06fa15301a9` (44,663 B)
- `docs/gameplay/session_controller.md` `07cb9b402f6fbba3f6b30fcffe5a3434cd713e45bd5317e761c6594bb1fbffe7` (45,538 B)
- `reports/evidence/fix12/agent-4/verification_summary.json` `dfebb2304b49139550a610e550649c2d148e79e9d7f5507ddecafc1f6e865cd7` (6,478 B)

## Verification

All commands run from `C:\dgps4-a4\repo` / `C:\dgps4-a4` on MSVC 14.44.35207 (`vcvars64.bat`) + Ninja (`C:\ProgramData\Chocolatey\bin\ninja.exe`), existing tree `C:\dgps4-a4\work\build-a4` (CMake Release, `DG_BUILD_TESTS=ON`).

Before/after behavior check in tests:
- Before (base `80fff40e`): `rig.presentation->has("hide_widget", "WB_MainGame")` and `has("sequence", "CurveFloat_WinItemDrop")` were required; after: `has("out_coin_ui", "WB_MainGame")` required, `!has("hide_widget", "WB_MainGame")` and `!has("sequence", "CurveFloat_WinItemDrop")` required. Source before had `hide_widget("WB_MainGame")` + `play_sequence("CurveFloat_WinItemDrop")`; after has `out_coin_ui("WB_MainGame")` and no `CurveFloat_WinItemDrop` call in `award_victory_coin` (`rg -n "CurveFloat_WinItemDrop" src/gameplay/main_game_session.cpp` -> only comments).

Commands and observed results:
- Targeted build: `cmd /c "$env:TEMP\build_a4.bat" dg_gameplay_session_tests dg_gameplay_session_trace dg_playthrough` -> exit 0, `[1/9]` .. `[8/9] Linking CXX executable bin\dg_gameplay_session_tests.exe`.
- Targeted tests: `work\build-a4\bin\dg_gameplay_session_tests.exe` -> `Summary: 42/42 tests passed, 0 failed checks` (includes `r15_cheer_bust_routing_bartender_and_both`, `fix12_bust_both_draw_coin_flow_deferred`, `fix12_bustbartender_result_lifecycle_and_script_choice`, `r15_full_round_scenario_golden`).
- Full build: `cmd /c "$env:TEMP\build_a4.bat"` (ninja `-j 8`) -> exit 0, `[212/213] Linking CXX executable bin\dg_playthrough_tests.exe`; final rebuild after the comment-only header wording fix: 37/37 steps, exit 0 (`[36/37] Linking CXX executable bin\dg_fix12_agent51_overkill_bridge_tests.exe`, `[37/37]` clean).
- Full tests (rerun on final delivered tree): `ctest --test-dir C:\dgps4-a4\work\build-a4 --output-on-failure -j 8` -> `100% tests passed, 0 tests failed out of 200`, `Total Test time (real) = 31.86 sec` (earlier identical run 33.28 s).
- Session trace: `work\build-a4\bin\dg_gameplay_session_trace.exe full_round` -> 577 entries, `ticks=32`, 15 states, `hash=9f4a407c8322093e` (unchanged vs base `80fff40e`). `full_round --seed 12345` -> 577 entries, `hash=c8e8f9c22cebcee7` (unchanged).
- Playthrough CLI: `work\build-a4\bin\dg_playthrough.exe --repo-root . --out "$env:TEMP\pt_a4.json"` -> `ok=1 records=748 body_records=746 final_tick=2674 final_screen=load sha256=1fef5a3243e4ecbacaa4fe35f62e573c641c1637609dab2ba2c0a7279c8b0a04` (unchanged vs base).
- p20 scoring/result audit: `python -X utf8 tools/parity/p20_agent47_scoring_flow_audit.py --trace "$env:TEMP\pt_a4.json\trace.jsonl" --json-out "$env:TEMP\a4_p20_audit.json"` -> `p20-agent47-scoring-flow-v1: trace=... bytes=102210 sha256=1fef5a3243e4ecbacaa4fe35f62e573c641c1637609dab2ba2c0a7279c8b0a04 records=748`, `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions conform)`.

## Handoff / Next steps

- **Owner agent-31 / a47 / a42 / a20:** cherry-pick or merge this commit (on top of `80fff40e`; target regions in `main_game_session.h/.cpp` and result tests are identical in a25 `0bec5b2a`, so it should apply cleanly onto the corrected `a57+a15+a25` stack). It contains only defects (3) and (4) from the a47 split and does not touch `MarkFamWon` polarity, `bIsRecoverCoinFlip` gating, `HideOverkillBonus` gating, or any pin/golden files (trace/playthrough hashes are unchanged; existing pins remain valid).
- **a41 / a47 / a53 / owner (F1/F2 owners):** evaluate the `PopCoin` finding in Findings above. In original Kismet, `CalcVictoryCoinReward @1596 -> AddCoin @1646 -> Delay(3.0) -> Out Coin UI @1485 -> OnPressedAccept @1521` is inside `PopCoin` called at `@5828` from `EventReceived_344... @5625` bound to `SkillItem.Selected` (`@7332 WaitGameplayEvent`, bind `@7422`, add `@7445`; entered by `Start Select Reward Item` @7302 / `Wait Item Select` @8344), while the script's `AddCoinBattleWin_C` is a separate AddCoin path. Current a25 code executes that continuation on script completion callback; consider whether to move it to the skill-item selection step (ChoiseSkillItem / `SelectSkillItem` accepted) once live-original capture or a stronger static branch analysis confirms the trigger. This is the key open part of the BLOCKED double-award question.
- **Still open outside this slice:** full F1/F2 corrected candidate verification with a47/a53/a41/a20 merged fixes (MarkFamWon polarity, bIsRecoverCoinFlip gate), F4/F5/F7/R2-3 integrations (a13/a56/a18/a60/a11/a20/a49), and the `LP` default residual (a48).
- **Evidence limits:** live-original runtime capture and PS4 console verification were not possible here (BLOCKED/PENDING); no live-original double-award verdict is claimed. `C:\dgps4-cache\original` is absent on this RDP.
