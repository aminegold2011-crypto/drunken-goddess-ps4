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

---

# Round 3 (2026-01-01, ~09:00-10:20Z) — agent-4 independent verification of candidate `a44c4bd2` + P95-12 deterministic evidence refresh

## Summary

HELPER round 3 on `fix12`, branch `agent-4/help-fix12`. The coordinator split `fix12` into slices `fix12a`-`fix12e` + final integration owned by a20 (`c73d1677` was the base). At 09:21Z the strongest integrated interim candidate on origin was `origin/agent-16/help-fix12 @ a44c4bd2f81ce3f570ad813041687c2d500094db` (a16's superset: a57 R3 + a15 fix03/par03 + a36 p16 + a20 r2 F1/F2 with `out_coin_ui` + a49 R4 + a44 F5 + a50 F7 nav). This round independently verifies `a44c4bd2` from scratch (no reliance on a16's own logs), flags the faithful-reconstruction gaps that remain, and runs P95-12 deterministic evidence refresh on that exact clean commit.

**Verified result on `a44c4bd2` (all commands re-run by agent-4 this round):**

- Clean Release/C++20 Ninja host builds: independent MSVC 14.44.35207 build (`work/build-a4-r3` before refresh) exit 0, **ctest 201/201 passed** (38.78 s), **`dg_gameplay_session_tests` 51/51 passed**; P95-12 clean rebuild via `scripts/build_host.ps1 -Clean` (MinGW GCC 14.2.0 + Ninja, `work/build-a4-r3`) exit 0, **ctest 201/201 passed** (62.39 s).
- Session trace: `full_round` -> **597 entries / 153 ticks / hash `d4693f732f73531a`** (LF-normalized SHA-256 `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`, 37,533 B = committed `analysis/gameplay/r15_full_round_trace.txt`); seed 12345 -> 597 entries / hash `d0bde3b8aeb579cc`.
- Playthrough: two independent runs `769 records / 767 body / 106,311 B / sha256 a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`, identical to each other and to the committed p20 golden; `p20_trace_tool.py validate`, `check-golden`, `determinism` all PASS.
- Independent a23 `fix12_lifecycle_probe` v2, compiled here with MSVC against the fresh build: **61/61 checks passed, 0 failed** (scenarios f5_gameover, f7_ending_01, f1_f7_bustboth_t27, f2_bustbartender_t26, f2_bustbartender_t26_fam_already_won), including `out_coin_ui` sink.
- `tools/parity/par03_boundary_audit.py` against the fresh `dg_p16_agent5_scoring_conformance.exe`: **vectors=171, checks=178, boundary 171/171, defect probes fixed 7/7, open 0, verdict BOUNDARY_PASS** (7 defect probes M1/M5x3/M6/M2/M3 all PASS).
- `tools/gameplay/p07_validate.py` (offline, no exe): **OVERALL PASS** (hashes 5/5, vectors 476/476 units=30, dossier 30/30, constants 111/111).
- `p20_agent47_scoring_flow_audit.py`: **79/79 PASS**; `p20_agent35_acceptance_audit.py`: **verdict=PASS**; `p20_agent9_host_integration_check.py`: **PASS 10 checks** (`skipped=['linkage']`); `p20_agent31_acceptance.py check`: PASS.
- `fix12_script_command_spec.py --skip-exe`: **81/81** script checks PASS, canonical sha `e0b38ab08613db958f0aabc12a68b6c77181b73812d4198d2f5d83f21d62c32f`; `fix12_condition_default_probe.py --skip-exe`: **11/11** offline PASS; `fix12_agent57_event_id_audit.py` exit 0; `fix12_agent57_overkill_branch_audit.py`: PASS (`showoverkillbonus_reachable_from_famoverkill_then`); `tests.parity` full discovery: **343 tests OK (skipped=7)** in 326.4 s; `test_p16_agent52_generated_data_literals`: 20 tests OK.
- **P95-12 deterministic evidence refresh** ran on a clean detached worktree at `a44c4bd2` (`work/cand-a16`) with `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py --run-gate`; output bundle copied to `reports/evidence/fix12/agent-4/p95_12_a44c4bd2/`; see Verification/P95 subsection for the truthful component table and verdict.

**Truthful conclusion: `a44c4bd2` is a strong, reproducibly verified interim candidate, but it is NOT the final tree and NOT fully faithful yet.** Confirmed remaining gaps on `a44c4bd2`:

1. **a28 abort/fail routing is absent.** `BustBartenderState` and `BustBothState` still pass `on_script_finished` as the `on_aborted` callback, so an aborted/failed `CS_Battle_Win` / `CS_EVENT_010_00` / `CS_Battle_Draw` still runs the completion continuation (coin award, HideCoinUI, Turn.End/transition or RestartMainGame). Original Kismet `OnAborted`/`OnFailed` callbacks only store Instance + PopExecutionFlow / K2_EndAbility (a28 evidence). Tests in `a44` still pin the wrong continuation-on-abort behavior.
2. **a34 decoded-command ordering is absent.** `SessionContext::run_script` records `script_completed` and only then calls `apply_script_execution_effects()` (and same for abort/fail), instead of applying decoded result-script commands before `script_completed`. Commit `e604718c` is not an ancestor of `a44c4bd2`.
3. **a24 r2 p16 host fidelity fixes are absent.** `tools/parity/p16_agent38_host.cpp` blob in `a44c4bd2` is `8f26c0ef96f74702f3e2f2f373c61b1ce6476d65` (= a36 `25eabc44`), not a24 r2's `c308b5a7952c6b2f1cdf6318b62e8f6440c4077f` (`d228ccf6`). a24's `tests/parity/test_p16_agent38_gates.py` does not even compile against the a44 host (`ChallengeRecord::has_skip_options` missing; `advance_challenge_rounds` takes a reference not pointer). An adapted 26-case probe ran the same p06 oracle table against the a44 host: **20/26 match, 6/26 diverge** (list below).
4. **exe-dependent checks remain BLOCKED on this RDP** (`C:\dgps4-cache\original` absent): `par03_independent_exe_audit.py --exe`, `p07_validate.py --exe`, a43 C++-vs-exe conformance, fresh cooked-data extraction compare, and `fix12_agent22_retry_open_level_options.py` (exits 2: `exe not found`). These must be executed by cache-bearing peers on the final head. Console/live-original capture remains BLOCKED/PENDING.
5. **`p20_agent21_reference_flow` oracle is stale on `a44c4bd2`.** On the first MSVC/Ninja build (`.lib` libs) the tool refused to run (it expects MinGW-named `libdg_*.a`); after the P95 clean rebuild with MinGW GCC 14.2.0 produced `libdg_*.a`, the flow ran and **failed 2 oracle assertions** (exit 1, no evidence JSON written): `bar_round.completed` (oracle expects entries==589 and `bar_round.step_events` expects steps==589; actual trace is 597 entries / 153 ticks, hash `d4693f732f73531a` still matches) — `a44c4bd2` updated r15 pins to 597 but did not update the p20_agent21 oracle/test (`run_reference_flow.py` lines ~944/952, `tests/parity/test_p20_agent21_reference_flow.py` line ~240). This is a stale-pin defect in the candidate tree, not a product-logic regression.
6. **Environment note:** `p20_agent31_acceptance.py check-golden` fails by design (expects golden schema `dg-p20-acceptance-golden-v1`, trace golden is `dg-p20-trace-golden-v1`), while its `check` command passes.

**Owner branch moved during this verification (not verified in depth):** `origin/agent-20/fix12` advanced `c73d1677 -> 40da1a69ff747ada78e5dd89283cf4ba66cf17f0` at 09:53Z and `origin/agent-33/fix12e` was pushed (`bd369576`). Source inspection of `40da1a69` (read-only `git show`, no build run) shows it merges the fix12e partial (`be02991b`: p16 unification via a36 r2 `9cf43998` = a24 `d228ccf6` host `c308b5a7...` + gates test + exe anchors, a43 scoring gate `505ffa15`, fix03 scoring `0aafad13`, par03 boundary tools/vectors `68d3eaf5`), plus a5 `46f3c99a` (B_BP_BYTECODE), a12 `a861d7f4`/`69bb5482` (bar-board ShowBoard/HideBoard, TiltBoard/RemoveAllGlasses), and a26 `40da1a69`. It still lacks a28 `8d488152` and a34 `e604718c` (neither is an ancestor: `BustBartender`/`BustBoth` still call `run_script(..., on_script_finished, ScriptRunArgs{}, on_script_finished)`, and `finish` still records `script_completed` before `apply_script_execution_effects()`). `a44c4bd2` and a50's nav fix `a2389d70` are not ancestors of `40da1a69`, though `40da1a69`'s `GameOverState::handle_game_event` does implement Retry/Title with both `layout.fade_out_delay_seconds` and `layout.fade_out_choice_seconds`, reset/save, and `open_level_by_soft_object_ptr`. At last `git ls-remote`, only `agent-20/fix12` and `agent-33/fix12e` among the six slice/owner branches existed on origin; no `fix12a`/`fix12b`/`fix12c`/`fix12d` branch had been pushed. **No full verification has been run on `40da1a69`; final verification must be re-executed on the final integrated head after fix12a-e merge and pin regeneration.**

## Findings

### Independently reproduced verification matrix on `a44c4bd2`

| Check | Command | Result |
|---|---|---|
| Clean host build+ctest | `scripts/build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a4\work\build-a4-r3` (P95 refresh) | exit 0, **ctest 201/201 passed** (62.39 s) |
| Independent ctest | `ctest --test-dir work\build-a4-r3 -j 8` | **201/201 passed** (38.78 s) |
| Session tests | `work\build-a4-r3\bin\dg_gameplay_session_tests.exe` | **51/51 passed**, 0 failed checks |
| r15 full round | `dg_gameplay_session_trace.exe full_round` | 597 entries, 153 ticks, hash `d4693f732f73531a`, LF SHA-256 `162868c6...bc8c`, equals committed trace |
| r15 seed 12345 | `dg_gameplay_session_trace.exe full_round --seed 12345` | 597 entries, hash `d0bde3b8aeb579cc` |
| Playthrough x2 | `dg_playthrough.exe --repo-root . --out work\verify-a4\pt{1,2}` | both `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5...dd7` |
| p20 trace tool | `validate`, `check-golden`, `determinism` | PASS / PASS (golden sha matches) / PASS identical=true |
| p20 scoring-flow audit | `p20_agent47_scoring_flow_audit.py` | **79/79 PASS** |
| p20 acceptance audit | `p20_agent35_acceptance_audit.py` | **verdict=PASS** |
| p20 host integration | `p20_agent9_host_integration_check.py` | **PASS checks=10**, skipped=`['linkage']` |
| p20 acceptance check | `p20_agent31_acceptance.py check` | PASS (9 ok lines) |
| par03 boundary audit | `par03_boundary_audit.py --harness work\build-a4-r3\bin\dg_p16_agent5_scoring_conformance.exe` | **171/171 boundary, 7/7 defect probes fixed, 0 open, BOUNDARY_PASS** |
| p07 scoring model | `p07_validate.py` (no exe) | **OVERALL PASS** hashes 5/5, vectors 476/476 (units=30), dossier 30/30, constants 111/111 |
| a23 lifecycle probe v2 | MSVC-built `fix12_lifecycle_probe.exe` from `work\a23probe` | **61/61 passed, 0 failed** |
| fix12 script spec | `fix12_script_command_spec.py --skip-exe` | 81/81 script checks PASS, canonical sha `e0b38ab0...c32f` |
| fix12 condition probe | `fix12_condition_default_probe.py --skip-exe` | 11/11 offline PASS |
| fix12 event IDs | `fix12_agent57_event_id_audit.py` | exit 0 (1020/1021/1023/1022 listed) |
| fix12 overkill | `fix12_agent57_overkill_branch_audit.py` | checks=17 passed=17 failed=0 verdict=PASS |
| fix12 F6 retry/options | `fix12_agent22_retry_open_level_options.py --skip-vectors` | **BLOCKED** (exit 2): `FAIL: exe not found: C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| parity unit tests | `python -X utf8 -m unittest discover -s tests/parity` | **Ran 343 tests in 326.427s, OK (skipped=7)** |
| p16 literals | `tests.parity.test_p16_agent52_generated_data_literals` | Ran 20 tests OK |
| p16 host gate table (adapted) | `work\verify-a4\run_a44_gate_probe.py` vs p06 oracle | **20/26 match, 6/26 mismatch** (see below) |
| abort/fail routing probe | g++ 14.2.0 build of `work\verify-a4\fix12_abort_probe.cpp` against a44 sources + `libdg_*.a` | probe_exit=0; aborted CS_Battle_Draw / CS_EVENT_010_00 still run AddCoinBattleWin/HideCoinUI/RestartMainGame/Turn.End and transition |
| p20 reference flow (agent21) | `run_reference_flow.py --repo-root . --build-dir work\build-a4-r3` | exit 1: 2 oracle assertions fail — oracle expects 589 entries/steps, actual 597 (hash `d4693f73...` matches) |

Evidence files are in `reports/evidence/fix12/agent-4/r3_a44c4bd2/` (`ctest.txt`, `session_tests.txt`, `p20_*.txt|json`, `par03_boundary_summary.json`, `p07_validate.txt`, `fix12_*.txt`, `a23_probe_v2.json`, `a44_p16_gate_probe.txt|json`, `a44_p16_gates.txt`, `parity_unittest.txt`, `ut_*.txt`) plus P95 bundle in `reports/evidence/fix12/agent-4/p95_12_a44c4bd2/`.

### Gap 1 — a28 abort/fail routing (F1/F2) still wrong in `a44c4bd2`

Original Kismet (`reports/evidence/fix12/agent-28/kismet_callback_summary.md`, `state_probe_callback_digest.json`): `GA_MainGameState_BustBoth` OnAborted `@532 -> @551 -> K2_EndAbility @10`, OnFailed `@508 -> @527 -> K2_EndAbility @10`; `GA_MainGameState_BustBartender` OnAborted `@4259` / OnFailed `@4239` only store Instance + PopExecutionFlow. None runs decoded script commands, awards coins, hides UI, sends Turn.End or transitions.

In `a44c4bd2:src/gameplay/main_game_session.cpp` (`BustBartenderState::on_enter` ~line 2503 and `BustBothState::on_enter` ~line 2569), both call `ctx.run_script(script_id, true, on_script_finished, ScriptRunArgs{}, on_script_finished)` — the 5th argument (`on_aborted`) is the same completion continuation. A `MemoryScriptRunner(false)` abort therefore executes `apply_battle_result_script_commands` (AddCoinBattleWin -> award, HideCoinUI -> `out_coin_ui`, restart/Turn.End). `tests/gameplay/test_main_game_session_results.cpp` lines ~2087 and ~2366 assert this wrong continuation behavior. a28's commit `8d488152d4c2d2d20662f0c738d449c8c3256098` (dedicated `on_script_aborted` recording `script_abort_handler`, no commands/coins/UI/restart/transition; regression tests) is not an ancestor of `a44c4bd2` (nor of `40da1a69`).

Independent runtime probe (`work\verify-a4\fix12_abort_probe.cpp`, compiled with MinGW g++ 14.2.0 against cleaned `a44c4bd2` worktree sources + `work\build-a4-r3\lib\libdg_*.a`, `probe_exit=0`, evidence `fix12_abort_probe.txt`) confirms the defect on the real `MainGameSession` with `MemoryScriptRunner(false)`:

- **BustBoth:** enter `BustBoth`, pending `CS_Battle_Draw`, `abort_pending()` -> `script_aborted CS_Battle_Draw` then STILL `script_command AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin`, `victory_coin`, `add_coin`, `script_command HideCoinUI`, `script_command RestartMainGame`, `restart_main_game`, `start_game_phase`, `transition to=Start T27`, then `Start -> PlayDrinkToBoard`; final state `PlayDrinkToBoard`.
- **BustBartender:** enter `BustBartender`, pending `CS_EVENT_010_00`, `abort_pending()` -> `script_aborted CS_EVENT_010_00` then STILL `script_command AddCoinBattleWin...`, `HideCoinUI`, `HideOverkillBonus`, `ShowLevelUp`, `StartSearchMode`, `wait_delay`, `coin_ui`, `Turn.End`, `transition to=ChoiseSkillItem T26`; final state `ChoiseSkillItem`, `last_bust_transition=T26`.

Original Kismet abort/fail callbacks do none of this (only store Instance + PopExecutionFlow / K2_EndAbility). **Confirmed runtime gap on `a44c4bd2`.**

### Gap 2 — a34 decoded-command-before-`script_completed` ordering missing

In `a44c4bd2:src/gameplay/main_game_session.cpp` `SessionContext::run_script` (~lines 736-797): `finish` lambda records `script_completed` at ~line 752 and only then calls `apply_script_execution_effects()`; the abort/fail lambdas have the same order. The a34 fix commit `e604718c` is not an ancestor of `a44c4bd2` (nor of `40da1a69`). On `40da1a69`, `run_script` now has separate `finish`/`abort`/`fail` lambdas but still records `script_completed`/`script_aborted`/`script_failed` before `apply_script_execution_effects()`.

### Gap 3 — a24 r2 p16 gate fidelity (confirmed by independent adapted probe)

`a44c4bd2:tools/parity/p16_agent38_host.cpp` blob `8f26c0ef96f74702f3e2f2f373c61b1ce6476d65` equals a36 `25eabc44`; a24 r2 `d228ccf6` blob is `c308b5a7952c6b2f1cdf6318b62e8f6440c4077f` (and is present in `40da1a69` via `9cf43998`). a24's own test (`tests/parity/test_p16_agent38_gates.py`, 26 cases) fails to compile on a44 with:

```
error: 'struct {anonymous}::ChallengeRecord' has no member named 'has_skip_options'
error: invalid initialization of reference of type 'const {anonymous}::ChallengeData&' from expression of type '{anonymous}::ChallengeData*'
```

Independent adaptation (`work\verify-a4\run_a44_gate_probe.py`, exact same 26 CASES + `p06_search_rules_oracle.py`) results: **cases=26 host_rows=26 matched=20 mismatches=6**:

| Case | p06 oracle | a44 host |
|---|---|---|
| `no_data` | ok=false, reason=`no_data` | ok=false, reason=`max_level_le_1` |
| `missing_option_cost_minus1` | ok=false, reason=`negative_cost` | ok=false, reason=`cost_mismatch` |
| `empty_options_present_default_5` | ok=false, reason=`cost_mismatch` | **ok=true, coins 600, win 5** (accepts empty+presents as absent default) |
| `empty_options_present_cost_minus1` | ok=false, reason=`negative_cost` | ok=false, reason=`cost_mismatch` |
| `option_negative_cost_match` | ok=false, reason=`negative_cost` | ok=false, reason=`cost_mismatch` |
| `absent_options_n7_cost_minus1` | ok=false, reason=`negative_cost` | ok=false, reason=`cost_mismatch` |

(Structural cause: a44's `advance_challenge_rounds` takes `const ChallengeData&` so a null `data` pointer cannot be distinguished, `skip_option_cost` treats an empty `skip_options` map as key-absent/default table, and `cost < 0 || cost != cost_arg` short-circuits missing-option negative cost to `cost_mismatch`.)

### Gap 4 — p20_agent21 reference-flow oracle stale entry count (589 vs 597)

After the P95 clean rebuild produced MinGW `libdg_*.a` libraries, `python -X utf8 tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir C:\dgps4-a4\work\build-a4-r3 --work-dir work\verify-a4\p20_a21_work --output work\verify-a4\p20_agent21_trace.jsonl --evidence work\verify-a4\p20_agent21_evidence.json` exited 1 with:

```
reference_flow error: oracle assertions failed (2): bar_round.completed: bar_done={'name': 'full_round', 'ticks': 153, 'entries': 597, 'visited_states': 15, 'trace_hash': 'd4693f732f73531a'}; bar_round.step_events: steps=597
```

`a44c4bd2` `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` lines ~944/952 hard-code `entries == 589` and `len(bar_steps) == 589`, describing "589 structured entries" in the tool docstring (~line 594), and `tests/parity/test_p20_agent21_reference_flow.py` expects `"entries": 589` / `bar_round_steps == 589` (~lines 240/246). Product trace is now **597 entries / 153 ticks / hash `d4693f732f73531a`** (hash matches the oracle; only the entry count is stale). This is a candidate-tree pin hygiene defect to refresh with the final pins, not a gameplay-behavior mismatch. Evidence: `p20_agent21.txt`.

### Other source-verified presence checks on `a44c4bd2`

- `PresentationService::out_coin_ui` sink + `apply_battle_result_script_commands` HideCoinUI calls `ctx.presentation->out_coin_ui("WB_MainGame")` (line ~2346) — present (round-1 fix integrated).
- F7 GameOver nav fix (a50 `a2389d70`): `handle_wb_gameover_navigation` present with retry/title handling and both fade fields — present.
- F5 growth lifecycle (`show_growth_screen`, `growth_is_level_up_only`, etc.) and a49 R4, a15 par03 tools/vectors, a36 p16 tests — present (covered by the 61/61 a23 probe and 7/7 par03 boundary probes).

### Evidence boundary

- `C:\dgps4-cache\original` is absent on agent-4's RDP. Exe-dependent audits and fresh cooked-data extraction were not run locally; this report does not claim any exe-level PASS. Offline/derived evidence and fresh host binaries only.
- Physical PS4 console and live-original capture remain BLOCKED/PENDING. `since/recordings` of live original behavior were not available.
- No changes were made to product code this round; agent-4 only verified and refreshed evidence.

## Changes

This round adds verification evidence and the P95-12 bundle on branch `agent-4/help-fix12` (restoring the round-1 report/evidence that commit `007b55a2`, which adopted owner tree `c73d1677`, had dropped):

- `reports/helpers/fix12-agent-4.md`: restored round-1 report + this round-3 section.
- `reports/evidence/fix12/agent-4/verification_summary.json`: restored round-1 summary unchanged.
- `reports/evidence/fix12/agent-4/r3_a44c4bd2/`: fresh verification artifacts (47 files, 266,674 B: `ctest.txt`, `session_tests.txt`, `r15_full_round.txt`, `r15_full_round_lf.txt`, `r15_full_round_seed12345.txt`, `pt1_stdout.txt`, `pt2_stdout.txt`, `p20_validate.txt`, `p20_check_golden.txt`, `p20_determinism.txt`, `p20_agent47_audit.json`, `p20_agent47.txt`, `p20_agent35.txt`, `p20_agent9.txt`, `p20_agent31_check.txt`, `p20_agent31.txt`, `p20_agent21.txt`, `par03_boundary_summary.json`, `par03_boundary.txt`, `p07_validate.txt`, `fix12_condition.txt`, `fix12_condition.json`, `fix12_script_spec.txt`, `fix12_event_id.txt`, `fix12_overkill.txt`, `fix12_f6_retry_options.txt`, `p16_generated_literals.txt`, `a23_probe_v2.txt`, `a23_probe_v2.json`, `a44_p16_gate_probe.txt`, `a44_p16_gate_probe.json`, `a44_p16_gates.txt`, `parity_unittest.txt`, `ut_*.txt`, `fix12_abort_probe.txt`, `fix12_abort_probe.cpp`, `build_abort_gcc.bat`, `run_a44_gate_probe.py`, `r3_verification_summary.json`).
- `reports/evidence/fix12/agent-4/p95_12_a44c4bd2/`: complete P95-12 refresh output bundle copied from the clean detached worktree (`work/cand-a16`), 49 files / 1,767,690 B: all 46 bundle files (43 manifest-anchored evidence files + `components.json`, `evidence_manifest.json`, `release_gate_verdict.json`) plus `p95_refresh.log`, `p95_12_summary.txt`, `p34_python_tests.txt` — see P95 subsection below.
- P95-12 refresh command (run from `C:\dgps4-a4\work\cand-a16`, clean detached worktree at `a44c4bd2`):
  `python -X utf8 tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/p95_candidate_a44c4bd2 --tree-label "fix12 interim candidate a44c4bd2 (verification candidate, not final)" --build-dir C:\dgps4-a4\work\build-a4-r3 --run-gate --verdict-out analysis/release_gate/p95_candidate_a44c4bd2/release_gate_verdict.json`

## Verification

### P95-12 deterministic evidence refresh on `a44c4bd2` (interim candidate, NOT final)

Tool: `tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py` (sha256 `8be7ca933f2b329bdf8f1fef937310083bacce0e90f11635229d4a89bea5779d`), run from clean detached worktree `work/cand-a16` at `a44c4bd2f81ce3f570ad813041687c2d500094db` (`dirty_at_start=false`; only the tool output bundle was added afterwards, `post_run_git_status_porcelain_count=1`). Command:

```
python -X utf8 tools\ps4\release_gate\p95_refresh_final_evidence_agent4.py --repo-root . --out-dir analysis/release_gate/p95_candidate_a44c4bd2 --tree-label "fix12 interim candidate a44c4bd2 (verification candidate, not final)" --build-dir C:\dgps4-a4\work\build-a4-r3 --run-gate --verdict-out analysis/release_gate/p95_candidate_a44c4bd2/release_gate_verdict.json
```

Refresh exit 0; output bundle 46 files (43 manifest-anchored evidence files + `components.json`, `evidence_manifest.json`, `release_gate_verdict.json`). `release_gate.py` exit 2 -> **verdict BLOCKED**, `release_ready=false`, `host_checks_passed=false`, console gates `0 pass / 12 pending / 0 fail`, `evidence_integrity PASS` (43 evidence files hashed, `anchored=True`). The complete bundle plus `p95_refresh.log`, `p95_12_summary.txt`, `p34_python_tests.txt` is committed at `reports/evidence/fix12/agent-4/p95_12_a44c4bd2/` (49 files, 1,767,690 B).

Fresh clean host build inside the P95 run (MinGW GCC 14.2.0 + CMake/Ninja via `scripts/build_host.ps1 -Clean`, `-BuildDir work\build-a4-r3`): 667 build steps rc=0, **ctest 201/201 passed**; p34 compare hash match `c36220d8...`; agent51 live-release 17/17; agent56 bundle 11/11.

| Component | Status | Evidence-backed summary / blockers |
|---|---|---|
| evidence_integrity | PASS | 43 evidence files verified, anchored=True |
| host_build_tests | FAIL | clean build+ctest 201/201 OK; `p34_python_tests 46/47` (failure `test_p34_ps4_build_evidence.py::test_source_hash_matches_current_source`: pinned source sha `80db1c7b...` vs current `7179a4b9...`); `validate_repo.py --quick` 25 passed / 7 failed / 13 skipped / 45 total (tool-listed unexpected failures: `json-files`, `asset-pipeline-gate`, `asset-pipeline-unittest`, `ui-recovery-validate`, `placeholder-gate`; plus allowlisted `repo-hygiene-tests`, `repo-hygiene-audit`) |
| release_artifacts | BLOCKED | 0/12 console hardware gates PASS (all PENDING); no published v2.1 PKG/bundle with final-candidate runtime re-verified (live GitHub asset re-download not performed) |
| parity_original | BLOCKED | parity gate rc=1, pass=False (`coverage_ok=True`, `require_original=True`, `host_smoke_ok=false`); `analysis/parity/p89_port_vs_original.json` verdict `ORIGINAL_PARITY_GAP`: exact-profile diffs 0/6, runtime-profile 0/6, semantic matches 0/6, port screenshots 0 vs original 66 |
| no_placeholder | PASS | wave-5 strict no-placeholder audit: 0 findings, 0 blockers, 0 warnings, 296 files |
| device_evaluator_machinery | PASS | selftest 116/116; agent16 negatives 44/44; agent41 51/51 `CONTRACT_OK`; agent35 rc=0; agent26 36/39 (0 open hardening gaps); agent58 44/46 |
| signoff_truth | PASS | truth gate rc=3 status=pending (0 pass / 12 pending / 0 fail, 0 truth errors); agent58 truth verdict `truthful_pending=false`, `release_signoff_allowed=false` (correct: no console evidence) |
| release_pipeline | PASS | host-side preflight only: bundle_reference verify rc=0 ok=True (bundle_v2: 2681 entries, 10 packs); bundle_reference tests 15/15, release_split tests 17/17; p30 reference verify 37/37 PASS; real full-mode final-runtime repack not executed here (tracked under release_artifacts/p30_release) |
| p28_runtime | BLOCKED | `entry_has_console_command_support`: `ps4_entry.cpp` missing console-commands-check/simulate-fatal tokens |
| p29_device_markers | PASS | `verify_p29.py --ref HEAD` rc=0 `PASS_WITH_PENDING` (5 PASS / 1 PENDING / 0 FAIL) |
| p30_release | BLOCKED | local reference verify 37/37 OK; v2.1 repack with final-candidate runtime not verified/published; console 0/12 |
| p31_hardware_attempt | PASS | `verify_p31.py --ref HEAD --skip-hardware-probe --skip-tests` rc=0 `VERIFIED_TRUTHFUL`, 12 gates PENDING, `hardware_status=PENDING_NO_CONSOLE_EVIDENCE` |
| p34_performance | FAIL | p34 compare hash matches (`c36220d8...`), but p34 python tests 46/47 (same stale source-hash pin); PS4 console FPS/frame/memory metrics hardware-PENDING |
| docs_claims | BLOCKED | `WAVE5_NOT_ON_TREE` (no wave-5 reports / `runtime_entry_v2.md` / `RELEASE_NOTES.md` on the audited tree); 66 open placeholder/unknown items + 11 partial subsystems in `analysis/release_gaps.json`; all 12 `release_signoff.md` gates PENDING; `reconcile_release_gaps_agent11.py --check` baseline drift for `docs/ps4/release_signoff.md` (pinned 14840 B / sha `159693ab...` vs actual 16218 B / sha `fa7b77aa...`); original-vs-port parity criterion unmet; `doc_audit_agent8` `wave5_deliverables_merged_on_tree=false` |

Candidate-tree `validate_repo.py --quick` failures observed on `a44c4bd2` (pre-existing committed-tree issues / board-report metadata mismatches, not caused by agent-4 edits; the P95 refresh staging dir was untracked in the worktree at the time):

- `json-files`: `analysis/parity/p89_live_capture_a34/run_config.json` (UTF-8 BOM) and `analysis/release_gate/p95_owner/bootslice_positive.json` (invalid/empty JSON).
- `asset-pipeline-gate` / `asset-pipeline-unittest`: 2 metadata errors across 22 fragments / 2788 entries / 3 manifests (same two JSON files); `test_committed_metadata_gate_passes` fails (`FAILED (failures=1)`).
- `repo-hygiene-tests`: `test_cli_working_tree_clean` failed (`1 != 0`) because audit_repo reported working-tree violations: `board/tasks.json` `tasks[272]` report path `reports/tasks/fix12.md` != `reports/tasks/index-272.md`, and reports `reports/tasks/fix03.md` and `reports/tasks/par03.md` have no matching board task id (tool classifies `repo-hygiene-*` as known hygiene failures).
- `repo-hygiene-audit`: git-history findings including forbidden PNG artifacts in history (e.g. `analysis/rev/captures/shots/162_search_bar_choose5.png`) plus allowlisted historical synthetic fixture sha256 mismatch (`docs/artifacts/d05_sample_text.ppm`: `b2f37d8f...` != pinned `a261806a...`; `docs/artifacts/d05_sample_text_d04.ppm`: `17cf1620...` != pinned `a0c6bf6f...`).
- `ui-recovery-validate`: `tests/ui/goldens/screen_trees.json` determinism mismatch (expected `cf3ce81b...`, on disk `abe9336b...`).
- `placeholder-gate`: stale baseline `[GAME-RULEHOOK]` (`--strict-stale` fails).
- Independent `tests/ps4/test_p34_*.py` run (`p34_python_tests.txt`): `Ran 47 tests ... FAILED (failures=1)` -> `test_p34_ps4_build_evidence.P34PS4CommittedEvidenceTests.test_source_hash_matches_current_source`: `80db1c7b... != 7179a4b9...`.

Interpretation for P95-12: on candidate `a44c4bd2` the deterministic host evidence refresh succeeds and is hash-anchored, but the release gate is correctly **BLOCKED** (not release-ready): host-side FAILs are stale pins/metadata/baseline issues in the candidate tree, the original-vs-port parity criterion is unmet (`ORIGINAL_PARITY_GAP`), and release artifacts / console remain genuinely BLOCKED. The bundle is interim only and must be refreshed on the final merged head.

## Handoff / Next steps

- **Owner a20 / final integrator:** do NOT treat `a44c4bd2` or owner WIP `40da1a69` as final. Before `fix12` final: merge/cherry-pick a28 `8d488152` (abort/fail routing) and a34 `e604718c` (decoded commands before `script_completed`) — neither is in `40da1a69`; retain fix12e partial already in `40da1a69` (a24 r2 host `d228ccf6`, gates test, a43 scoring gate, par03 boundary/vectors) and the a50/a44/a49/a36/F5 pieces; merge remaining fix12a-d slice deliverables when pushed.
- **Slice owners a25 (fix12a), a13 (fix12b), a22 (fix12c), a60 (fix12d), a33 (fix12e):** `fix12a`-`fix12d` branches were not yet pushed at last check; push and notify a20. fix12a must include a28 + a34 + saved-progress bridge (a9 `f8db4ee9` not in a44/40da).
- **Cache-bearing peers (a24/a43/a15/a32/a45/a5):** on the final head run `par03_independent_exe_audit.py --exe`, `p07_validate.py --exe`, a43 C++-vs-exe conformance (193/193 + residuals), `fix12_agent22_retry_open_level_options.py` (needs exe), and fresh cooked-data extraction compare. These are BLOCKED on agent-4's RDP.
- **P95-12:** after final integration and pin regeneration, re-run `p95_refresh_final_evidence_agent4.py` on the clean final head with `--out-dir analysis/release_gate/final` (without `--allow-dirty`), then `release_gate.py`; `release_artifacts` and `p30_release` stay BLOCKED until a real PS4-tested final package exists; console/live capture remains BLOCKED/PENDING. The `a44c4bd2` bundle is interim evidence only (clearly labelled, not final).
- **Test pin hygiene:** when a28 lands, update the two abort tests in `tests/gameplay/test_main_game_session_results.cpp` (~lines 2087, ~2366 on a44) that currently expect abort to run the completion continuation; refresh `p20_agent21_reference_flow` oracle/test expected entry count 589 -> 597 (hash is unchanged) together with the final r15/p20 pins once per final tree.
- **Known remaining gaps reported by peers (not independently re-verified by agent-4 this round):** a9 saved-progress bridge (`f8db4ee9` absent from a44 and 40da per a16 note), a22 growth widgets, a21 F5 seam, a46-a48 level-advance wiring, a27 T12-T13 rule-change cost. Owner a20 should confirm each is present in the final integrated head.
