# fix12 — helper agent-46: GA_MainGameState_BustBartender (T26 / F2) original-Kismet CFG digest + owner/peer cross-review

## Summary

Non-overlapping helper slice for `fix12` (F2 / T26, original-game evidence and cross-review), based on
owner WIP `origin/agent-31/fix12` @ `e2019bb3` (branch `agent-46/help-fix12`). No production/owner files
were modified; all new work is evidence, a deterministic digest tool, a test, and this report.

Delivered:

1. **Fresh original-Kismet probe** of `GA_MainGameState_BustBartender.uasset` and
   `BP_ChobiCommand_AddCoinBattleWin.uasset` via `tools/gameplay/state_probe` (CUE4Parse 1.2.2.202612,
   `GAME_UE5_8`, 2/2 assets loaded, 0 failed), committed as derived JSON (no raw package bytes):
   `reports/evidence/fix12/agent-46/state_probe_bust_bartender.json`
   (253,265 B, sha256 `d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6`).
2. **Deterministic CFG digest tool** `tools/parity/fix12_agent46_bust_bartender_cfg.py` (schema
   `dgps4.fix12_agent46.bust_bartender_cfg/2`): models jump/jump-if-not edges, `PushExecutionFlow` /
   `PopExecutionFlow`, nested local Blueprint call frames with the ExecuteUbergraph return sentinel `@8573`,
   latent `Delay` SkipOffset continuations as fresh resumes, delegate-bound handler entry points, and
   computes shortest witness chains per milestone from all 26 ubergraph entry points. Output:
   `bust_bartender_cfg_digest.json` (125,875 B, 26 roots, 334 statements) + `.md` (40,923 B), plus
   `addcoinbattlewin_cfg_digest.{json,md}` for `BP_ChobiCommand_AddCoinBattleWin_C:Execute`.
3. **Reference scan** across all 3,672 cooked `Bacchus` packages (`--scan-refs "Start Select Reward Item|Wait Item Select"`):
   0 failed, 1 matching package (only `GA_MainGameState_BustBartender.uasset` itself; `matched_imports: []`), plus a raw
   original-exe byte search for the related FName strings (`exe_string_search.json`).
4. **Stdlib unittest** `tests/parity/test_fix12_agent46_bust_bartender_cfg.py` (8 tests): pins the probe sha256,
   re-derives both digests byte-identically from the committed probe JSON, and asserts the F2 flow invariants.
5. **Cross-review of owner WIP `e2019bb3`** (`BustBartenderState`, `src/gameplay/main_game_session.cpp` lines
   1983–2028): every F2 mismatch is listed below with the original bytecode offset; F2 is still unimplemented at
   the owner tip.
6. **Cross-review of peer agent-23's F2 evidence** (`agent-23/help-fix12` report): two flow-detail errors found
   and corrected with raw bytecode — `WB_CoinFlip_C @4963` is **not** on the Bust fall-through path (a
   `PopExecutionFlow @4962` ends Bust), and the `RunScriptAsync` callbacks are 2-statement no-ops (the original
   does not wait for a script callback before continuing).

Boundaries: static Blueprint control-flow evidence, not an original runtime trace. The F2 double-award question
remains **BLOCKED** (`B_RUNTIME_CAPTURE`), reward-selection reachability is **unresolved** (no static caller
found), and console/live-original capture was not performed — nothing here is a PASS.

## Findings

### F2 original Kismet control flow (confirmed by `state_probe`; offsets in `ExecuteUbergraph_GA_MainGameState_BustBartender`)

Digest model caveat: branches are explored on both edges (conditions are not evaluated), latent resumes are fresh
roots, and a witness is a *possible* path. Full witness chains are in `bust_bartender_cfg_digest.{json,md}` and
`reports/evidence/fix12/agent-46/README.md`.

- **Activation gate** — `K2_ActivateAbility @6087` → `@6117 JumpIfNot bIsRecoverCoinFlip → 6168`.
  `bIsRecoverCoinFlip == true` falls through to `@6153 localcall Start CoinFlip` (then `@6167 PopExecutionFlow`);
  `bIsRecoverCoinFlip == false` takes `@6168 localcall Bust` (then `@6182 PopExecutionFlow`).
- **Start CoinFlip** (`@7297` → `@7160`) — `@7160 push 7170`, `@7165 jump 4963` → `@4963 Create WB_CoinFlip_C`
  → `@5016 store WB CoinFlip` → `@5035 AddToViewport(0)` → `@5072 pop` → `@7170 bind OnPressed_Event`
  → `@7193 AddMulticastDelegate OnPressed` → `@7234 pop`. `WB_CoinFlip_C` is reachable only on this branch.
- **Bust** (`@6909` → `@6183 jump 4319`) — `@4319 GetGameInstanceSubsystem BCS_PlayerProgressSubsystem`
  → `@4349 MarkFamWon()` (return bool → `@4391 Temp_bool_Variable`) → `@4410 Temp_object_Variable_1 = CS_EVENT_010_00`,
  `@4429 Temp_object_Variable_2 = CS_Battle_Win`, `@4448 Temp_struct_variable_2 = empty CBS_ScriptArgs` (Tags/Ints/Bools
  all empty) → `@4546 RunScriptAsync(EX_SwitchValue(false→Temp_object_Variable_2 = CS_Battle_Win,
  true→Temp_object_Variable_1 = CS_EVENT_010_00), args)` (single call; no second script) → `@4631 IsValid`
  → binds OnStarted/OnCompleted/OnAborted/OnFailed at `@4670/@4734/@4798/@4862` → `@4926 vcall Activate` → `@4962 PopExecutionFlow`.
  The four callbacks are non-ubergraph stubs jumping to 2-statement blocks (`@4239/@4259/@4279/@4299`: store payload local,
  then `PopExecutionFlow`) — no continuation logic.
  **`@4962 PopExecutionFlow` ends the Bust invocation; `@4963` is not executed after Bust.** `AddSpecialItems` / other
  non-ubergraph functions: `Add SpecialItems` body is `EX_Return` only (2 statements); `AddRewardByRandom` (4 statements,
  `Array_Random(RewardSkillItemOptions)` → `Array_Add RewardSkillItemDatas`) is never called from the ubergraph.
- **Coin flip result** — `OnPressed_Event @7235`: `WB_CoinFlip.RemoveFromParent`, `WB CoinFlip = None`, `localcall Result @7282`,
  `@7296 pop`. `Result @7155 → @6914 push 6959` → `@6919 RandomBool` → `@6939 set CoinFlip Result` → `@6958 pop`
  → `@6959 Create WB_CoinFlipResult_C` → `@7012 SetBoolPropertyByName IsFront=<CoinFlip Result>` → `@7053 AddToPlayerScreen`
  → `@7100 Delay(2 s) resume@15` (pop `@7154`). Resume `@15`: `RemoveFromParent(WB_CoinFlipResult)` → `@51 JumpIfNot CoinFlip Result → 830`.
  - `CoinFlip Result == false` → `@830 localcall Bust` (MarkFamWon + selected script, item above) → `@844 PopExecutionFlow`.
  - `CoinFlip Result == true` → `@65 GetWorldSubsystem BCS_MainGameSubsystem` → `@95 Shuffle(false)` → loop header `@150`
    (`Array_Length @226`, `Less_IntInt @329`, exit `@367 ifnot -> 845`; `@408 push 1293`; cast `BP_Glass @718`;
    `@793 objcall Restart`; `@829 pop`; `@1293` increment/loop) → `@845 GetWorldSubsystem BCS_GlobalAbilitySystem`
    → `@875 SendGameplayEventToAll Bacchus.Event.Turn.End` → `@1068 GetAbilitySystemComponentFromActorInfo`
    → `@1088 GiveAbilityAndActivateOnceWithEventData GA_MainGameState_ChoiseSkillItem_C` → `@1278 vcall K2_EndAbility`.
- **Reward selection subgraph (external entry points)** — `Start Select Reward Item @7302` and `Wait Item Select @8344`
  have no internal caller; the 3,672-package NameMap/ImportMap/Export scan found only the defining package
  (`matched_imports: []`), and both names are absent from the original exe (ascii and utf-16le). `Start Select Reward Item @7302`
  pushes `5574`, `7322`, `7332` and jumps `6375`; `@6375 push 6395` → `@6380 vcall Add SpecialItems` (same-class empty-body
  function) → `@6395` compute `Item Location` → `@6648 jump 3179` → `@3328 BeginDeferredActorSpawnFromClass BP_SkillItem_C`
  → `@3372 SetBoolPropertyByName IsReady=true` → `@3405 Array_Get RewardSkillItemDatas[0]` → `@3460 SetObjectPropertyByName SkillItemData`
  → `@3650 FinishSpawningActor` → `@3690 Array_Add Reward Skill Item Actors` → `@3758 TimelineFloat(CurveFloat_WinItemDrop)`
  → bind `OnTimelineUpdate @3827` / `OnTimelineFinished @3891` (bodies `@4207`/`@3988` call `K2_SetActorLocation`)
  → `@3955 ReadyForActivation` → `@3987 pop`. Waits: `SkillItem.Selected @7332` (binds `EventReceived_344672E54150CD98197E418DAF8970EC @5625`),
  `SkillItem.Hovered @6188` (binds `EventReceived_334C80334531415DF37D4E8B059837AB @2621`; creates
  `WB_MainGame_SelectSkillItem_Hover_C @2438`), `SkillItem.UnHovered @2840`; `Wait Item Select @8344` jumps into `@7332`;
  `Wait Check Unhover @8349`, `Restart Check Unhover @8354`, `After Reject @8359` are local helpers.
  Selection handler `@5625`: cast payload → `BP_SkillItem_C`, set `Selected SkillItem`, `@5755 JumpIfNot bIsSpecial → 5828`:
  true → `@5813 localcall Choise Get Special Item` (`WB_Choise_C @7795`, SetText ×2, SetBoolPropertyByName, AddToPlayerScreen,
  binds `OnPressedRight_Event @8172` / `OnPressedLeft_Event @8247`, localcall `Wait Check Unhover @8157`);
  false → `@5828 localcall PopCoin`. `OnSelectGoOutBar @7519` / `OnSelectDrinkCoutinue @7657` create `WB_Ending_Kari_C`.
- **PopCoin victory-coin chain** (`PopCoin @8364`) — `@8375 GetAllWidgetsOfClass WB_MainGame_C` loop → `@8482 objcall Pop Coin UI`
  → `@8518 Delay(0.5 s) resume@1536` → `@1536 GetGameInstanceSubsystem BCS_PlayerProgressSubsystem` + `GetWorldSubsystem BCS_MainGameSubsystem`
  → `@1596 CalcVictoryCoinReward` → `@1646 AddCoin` → `@1687 Delay(3 s) resume@1367` (pop `@1741`) → resume `@1367` loop
  `WB_MainGame_C` → `@1485 objcall Out Coin UI` → `@1521 localcall OnPressedAccept`. `OnPressedAccept @6828`: `push 6077`
  → IsValid/RemoveFromParent → pop → `@6077 push 5843` / jump `6062` → `@5895 StartCameraFade` → `@5982 Delay(2 s) resume@1742`
  → resume `@1742` destroys `Reward Skill Item Actors` (loop `@1793–@2093`, `K2_DestroyActor @2093`) → `@2272 StartCameraFade`
  → `@2359/@2389 BCS_SearchModeSubsystem::Start(true,false)` → `@2423 vcall K2_EndAbility`.
- **`BP_ChobiCommand_AddCoinBattleWin_C:Execute`** (`@182`) — `@203 WB_MainGame_C` → `@310 objcall Pop Coin UI`
  → `@346 Delay(0.5 s) resume@26` → `@56 CalcVictoryCoinReward` → `@136 AddCoin` (agrees with agent-49's decoded
  `CS_Battle_Win` order position 26 and `CS_EVENT_010_00` position 8; `CS_Battle_Win` also contains HideCoinUI @53,
  HideOverkillBonus @54, ShowLevelUp @60, StartSearchMode @66/79/92 per agent-49 evidence).
- **Correction to par03 / TASK brief F2 wording**: the linear order "CalcVictoryCoinReward → AddCoin → Delay 3s →
  TimelineFloat(CurveFloat_WinItemDrop) → MarkFamWon → RunScript(CS_Battle_Win)" is not supported by the bytecode CFG.
  `MarkFamWon()` runs first (`@4349`), and one script is selected by its return value (`true → CS_EVENT_010_00`,
  `false → CS_Battle_Win`). `CalcVictoryCoinReward`/`AddCoin`/`Delay(3 s)` live in the `PopCoin` continuation
  (`@1536–@1741`), and `TimelineFloat(CurveFloat_WinItemDrop)` is part of the `Start Select Reward Item` spawn block
  (`@3758`), neither reachable from `@6087→@4319` by static CFG. `CS_Battle_Win` is not always the script.

### Owner cross-review — `src/gameplay/main_game_session.cpp` @ `e2019bb3` (`BustBartenderState`, lines 1983–2028)

F2 is still the pre-fix port code; concrete mismatches vs the original flow:

- **Lines 1988–1989** call `ctx.run_script("CS_EVENT_010_00", true)` and then `ctx.run_script("CS_Battle_Win", false)`
  (both scripts, second synchronous). Original: `MarkFamWon()` first (`@4349`), then exactly one
  `RunScriptAsync` (`@4546`) with `EX_SwitchValue` `false → CS_Battle_Win`, `true → CS_EVENT_010_00`, empty ScriptArgs
  (`@4448`). The async action's completion callbacks are no-ops (`@4239–@4318`).
- **Line 2023** `ctx.progress->mark_fam_won()` runs after the coin award and script calls; original calls it before
  script selection/award (`@4349`).
- **Lines 1991–2022** compute `evaluate_victory_coin_reward`, `add_coin`, `update_coin_display` and
  `play_sequence("CurveFloat_WinItemDrop")` immediately in `on_enter`. Original places coin calc/AddCoin in the
  `PopCoin` continuation (`@1596/@1646`, after a 0.5 s delay) and the `CurveFloat_WinItemDrop` timeline on a spawned
  `BP_SkillItem_C` actor (`@3758`). In addition, the selected script itself contains `AddCoinBattleWin` (which also
  calls `Pop Coin UI` → Delay 0.5 s → `CalcVictoryCoinReward` → `AddCoin`), so whether the original awards coin once
  or twice is **not** decided by this evidence (`B_RUNTIME_CAPTURE`; do not declare PASS).
- **Missing original flow** in the owner state: the `bIsRecoverCoinFlip` gate (`@6117`); `WB_CoinFlip_C` creation/bind
  (`@4963/@5035/@7170`); `WB_CoinFlipResult_C` with `IsFront = RandomBool()` and `Delay(2 s)` (`@6919/@6939/@6959/@7012/@7100`);
  the `CoinFlip Result` branch (`@51`: false → `Bust`, true → `Shuffle(false)` @95, glass `Restart` loop @150–@1293,
  `Turn.End` @875, `GiveAbilityAndActivateOnceWithEventData GA_MainGameState_ChoiseSkillItem_C` @1088, `K2_EndAbility` @1278).
- **Lines 2025–2027** broadcast `Turn.End` and synchronously `replace_with(..., ChoiseSkillItem, "T26")`. Original reaches
  `Turn.End` + `GA_MainGameState_ChoiseSkillItem_C` + `K2_EndAbility` only on the `CoinFlip Result == true` branch; on
  `false` it calls `Bust` (MarkFamWon + script) and pops.
- **Tests pinning the old F2 behavior** will need updating with the owner F2 implementation:
  `tests/gameplay/test_main_game_session_results.cpp` lines 303–325 and 1057–1190 (assert `CS_EVENT_010_00 async`,
  `CS_Battle_Win sync`, `victory_coin`, `add_coin`, `mark_fam_won`, `send_event Turn.End`, `to=BustBartender T26`),
  `tests/gameplay/test_main_game_session_scenario.cpp` lines 171–176, and `tests/gameplay/p16_agent12_fam_session_test.cpp`
  lines 600–634. Agent-23 additionally reported stale owner full-round pins (562→568 rows, hash
  `0518e3a233655d38`→`aa251774ca587d40`, `victory_coin base=800 coins=1600`, `add_coin amount=1600 coin=0->1600`,
  second seed `11582cb9482299e1`); those are peer-reported test results, not re-run by me.

### Cross-review of agent-23's F2 evidence (peer report `reports/helpers/fix12-agent-23.md`)

Agreement: agent-23's par03 corrections for F2 match this digest — MarkFamWon first; single `RunScriptAsync` selected
by `MarkFamWon()`; coin calc/AddCoin/Delay(3 s) in the `@1367–@1741` block; linear par03 order unsupported;
double-award unresolved. Their lifecycle probe results (36 checks, 14 pass / 22 fail, byte-identical on a49
`d0f86b3d` and owner `e2019bb3`) are consistent with F2 code being unchanged between those commits.

Two flow-detail errors to avoid in the F2 implementation (evidence: raw statements in the committed probe/digest):

1. Agent-23 records the entry path as `... @4926 Activate -> @4963 Create WB_CoinFlip_C -> @5016 store -> @5035 AddToViewport(0)`
   and recommends "show `WB_CoinFlip` after Activate". Raw `@4962` is `EX_PopExecutionFlow`; the `Bust` invocation returns
   at `@4962` and never falls through to `@4963`. `@4963` is reached only from `Start CoinFlip` (`@7297 → @7160 push 7170,
   @7165 jump 4963`), i.e. only when `bIsRecoverCoinFlip == true`. Showing `WB_CoinFlip` unconditionally on every
   `BustBartender` entry would be a new mismatch (`K2_ActivateAbility` witness to `@4963` passes through
   `localcall Start CoinFlip` and `jump->4963`; the `Bust` root reaches no `WB_CoinFlip_C`).
2. Agent-23's handoff says "call `RunScriptAsync` and wait for its callback before transitioning to `ChoiseSkillItem`".
   The delegate callbacks bound at `@4670/@4734/@4798/@4862` are 2-statement no-ops (`@4239/@4259/@4279/@4299`), and the
   transition to `GA_MainGameState_ChoiseSkillItem_C` is on the `CoinFlip Result == true` branch via
   `GiveAbilityAndActivateOnceWithEventData @1088` → `K2_EndAbility @1278`, not a script callback. Waiting in the port
   may be an acceptable design choice, but it is not recovered original behavior.

### Unresolved / BLOCKED

- **F2 coin award multiplicity** (script `AddCoinBattleWin` vs `PopCoin` `CalcVictoryCoinReward`/`AddCoin`; one vs two
  awards): **BLOCKED** on original-game runtime capture (`B_RUNTIME_CAPTURE`).
- **Reward-selection subgraph reachability**: `Start Select Reward Item @7302` / `Wait Item Select @8344` have no static
  caller in 3,672 scanned packages (`matched_imports: []`) and their names are absent from the exe; whether they are
  invoked dynamically at runtime is **unresolved** (do not claim the reward spawn / `CurveFloat_WinItemDrop` timeline /
  `PopCoin` chain as confirmed runtime behavior, and do not delete the evidence either).
- Static CFG model does not evaluate variable conditions/persistent frame state or restore latent stacks; witness paths
  are possible paths, not runtime traces. No PS4 console or live original capture was available — console/live-original
  parity remains **BLOCKED / PENDING**, not PASS.
- Agent-25 and agent-20 announced F1/F2 implementations on their helper branches; at the time of writing
  `origin/agent-25/help-fix12` was still at `a5269a8d` (pre-F2) and `origin/agent-20/help-fix12` was not pushed, so
  their F2 code was not reviewed here.

## Changes

All files are new on `agent-46/help-fix12` (base `origin/agent-31/fix12` @ `e2019bb3`); no existing file was modified.

- `tools/parity/fix12_agent46_bust_bartender_cfg.py` (sha256 `4102b36f1947aa4ffd7733b0dab57de5f2050e2314d5c9b2bb1f663dca082555`) —
  deterministic Kismet CFG digest generator (`state_probe` JSON → digest JSON/Markdown); models call frames, flow
  stack, latent Delay resumes; emits function entries, non-ubergraph functions, local callers,
  never-called-internally list, object constants, events, delays, and per-root milestone witness chains.
- `tests/parity/test_fix12_agent46_bust_bartender_cfg.py` (sha256 `a0ba6cc170a3e4e8554845e9fab79d01b869579ba7373fd170bae8752fe41b8f`) —
  8 stdlib tests pinning probe sha256, byte-identical digest regeneration, and the F2 CFG invariants (including the
  `@4962 PopExecutionFlow` / `Start CoinFlip` gate and the reward-selection / PopCoin / AddCoinBattleWin chains).
- `reports/evidence/fix12/agent-46/`:
  - `state_probe_bust_bartender.json` — 253,265 B, sha256 `d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6`
  - `bust_bartender_cfg_digest.json` — 125,875 B, sha256 `78ea9829d49f16313df5822e83dc9102d7711b182437d265063ae72b9f5e1591`
  - `bust_bartender_cfg_digest.md` — 40,923 B, sha256 `4f5ecbeca040964f5b52a758cfbff5746249929647dc006e3825d3a85a8b47be`
  - `addcoinbattlewin_cfg_digest.json` — 7,972 B, sha256 `1e3614e904e253143bedb3e514a1bb946f931b945e40e0a8b3dc918f7e8d2c9f`
  - `addcoinbattlewin_cfg_digest.md` — 1,995 B, sha256 `810a75a25eadefe42943226abc08b6dcea429d9ab71283deccd1405a77b2e7ed`
  - `scan_reward_item_refs.json` — 551 B, sha256 `c65a13c2ca7168d74bcfdaa701b2082629c150a53a0dc52e30791da8c2e6d0e5`
  - `exe_string_search.json` — 1,755 B, sha256 `8a4100d478346ec653cd42be91917ad56c893d20d50c30c4b14f8a8016d6a905`
  - `README.md` — 14,177 B, sha256 `859f9e60bca16f58b338301bcd6d6aeea02710f3ef243ecca63c2e3832a25bc4`
- `reports/helpers/fix12-agent-46.md` — this report.

## Verification

All commands run on this RDP (`C:\dgps4-a46\repo`, Windows, Python 3.12.10, .NET SDK 11.0.101, CUE4Parse
1.2.2.202612, release build of `tools/gameplay/state_probe`; original cache verified/canonical):

- **Original cache + exe pin** — `python bin\ps4-fetch.py ensure` (from workspace): original tree present; exe
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- **State probe** — `dotnet run --project tools\gameplay\state_probe -c Release -- --out <tmp>\state_probe_bb.json --assets "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset;Bacchus/EventScript/Command/BP_ChobiCommand_AddCoinBattleWin.uasset"`
  → `[state-probe] ... exports=31 functions=29 widgets=0 ... exports=4 functions=2 ... loaded=2 failed=0 wrote ... (253261 chars, sha256=d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6)`.
  Committed copy re-hashed: sha256 `d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6` (identical).
- **Digest generation** — `python -X utf8 tools\parity\fix12_agent46_bust_bartender_cfg.py --probe reports\evidence\fix12\agent-46\state_probe_bust_bartender.json --out reports\evidence\fix12\agent-46\bust_bartender_cfg_digest.json --md reports\evidence\fix12\agent-46\bust_bartender_cfg_digest.md`
  → `asset=/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset stmts=334 functions=26 roots=26`;
  `--asset BP_ChobiCommand_AddCoinBattleWin --roots Execute` → `stmts=18 functions=1 roots=1`;
  digest JSON `functions_without_ubergraph_entry = {Add SpecialItems: 2 statements, AddRewardByRandom: 4 statements}`;
  delays = `1687(3 s)→1367`, `5982(2 s)→1742`, `7100(2 s)→15`, `8518(0.5 s)→1536`; 26 entry points.
- **Reference scan** — `dotnet run --project tools\gameplay\state_probe -c Release -- --scan-refs "Start Select Reward Item|Wait Item Select" --out <tmp>\scan_reward_item_refs.json`
  → `[scan-refs] done: scanned=3672 failed=0 matching=1`; match `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset`
  with `matched_names = matched_exports = ["Start Select Reward Item", "Wait Item Select"]`, `matched_imports = []`.
- **Original exe byte search** — raw `bytes.count(term.encode('ascii'))` / `utf-16le` over the exe above:
  `bIsRecoverCoinFlip`, `CalcVictoryCoinReward`, `bIsSpecial`, `MarkFamWon` ascii=1; `BCS_PlayerProgressSubsystem` utf16le=2;
  `WB_Choise` utf16le=1; `Start Select Reward Item`, `Wait Item Select`, `PopCoin`, `AddCoinBattleWin`, `Pop Coin UI`,
  `Out Coin UI`, `CoinFlip Result`, `CS_Battle_Win`, `CS_EVENT_010_00`, `CurveFloat_WinItemDrop`,
  `GA_MainGameState_BustBartender`, `GA_MainGameState_ChoiseSkillItem` ascii=0 utf16le=0.
- **Unit tests** — `python -X utf8 tests\parity\test_fix12_agent46_bust_bartender_cfg.py -v` and
  `python -X utf8 -m unittest tests.parity.test_fix12_agent46_bust_bartender_cfg`: `Ran 8 tests ... OK` (0.16 s;
  includes byte-identical re-derivation of both digests and Markdown from the committed probe JSON).
- **Adjacent regression** — `python -X utf8 -m unittest tests.parity.test_fix12_script_command_spec tests.parity.test_fix12_condition_default_probe`:
  `Ran 11 tests in 5.399s ... OK` (agent-49 evidence/tool untouched; exe-anchored path ran on this host).
- **Not run in this slice**: C++ build/ctest and lifecycle probe (no C++/owner files changed); agent-23's recorded
  owner build/test results are quoted as peer evidence only. No PS4 console/live-original capture exists.

## Handoff / Next steps

For owner agent-31 and F2 implementers (agent-25 / agent-20):

1. Implement F2 against the original flow above: call `MarkFamWon()` first and capture its bool; invoke exactly one
   script via the async path (`false → CS_Battle_Win`, `true → CS_EVENT_010_00`; empty ScriptArgs), not both.
2. Gate the coin-flip UI on `bIsRecoverCoinFlip` (`@6117`): only `true` creates/shows `WB_CoinFlip_C` (`@4963/@5035`),
   binds `OnPressed_Event @7170`; `false` goes straight to `Bust` (`@6168`) with no coin flip widget.
3. Model `WB_CoinFlipResult_C` with `IsFront = RandomBool()` (`@6919/@6939/@7012`), `AddToPlayerScreen @7053`,
   `Delay(2 s) @7100`, then the `CoinFlip Result @51` split: `false → Bust` (script); `true → Shuffle(false) @95`,
   glass `Restart` loop (`@150–@1293`, `Restart @793`), `Turn.End @875`, `GiveAbilityAndActivateOnceWithEventData
   GA_MainGameState_ChoiseSkillItem_C @1088`, `K2_EndAbility @1278`.
4. Do not keep the owner's entry-time `victory_coin`/`add_coin`/`mark_fam_won`/`CurveFloat_WinItemDrop`/`Turn.End`/
   `ChoiseSkillItem` ordering; move coin calc/AddCoin to the `PopCoin` continuation (`CalcVictoryCoinReward`,
   `AddCoin` after the 0.5 s delay, `Delay 3 s`, `Out Coin UI` loop, `OnPressedAccept`) or document the port's chosen
   approximation explicitly. Keep the F2 double-award question **BLOCKED** (`B_RUNTIME_CAPTURE`) — do not claim PASS.
5. Note in the F2 code/trace comments that `Start Select Reward Item`/`Wait Item Select` and `CurveFloat_WinItemDrop`
   have no static caller found (3,672 packages + exe); if the port keeps reward selection/timeline behavior, label it
   as conditional on that unresolved reachability rather than recovered runtime order.
6. Update the F2 tests/pins listed under Owner cross-review in the same commit as the implementation (including
   agent-23's stale full-round pins), then re-run `dg_gameplay_session_tests`, `ctest`, `dg_playthrough`,
   `dg_gameplay_session_trace full_round`, par03 audits, agent-23's lifecycle probe (`run_probe.ps1`), and
   `python -X utf8 tests\parity\test_fix12_agent46_bust_bartender_cfg.py`.
7. Reconcile with agent-23's F2 handoff: do **not** show `WB_CoinFlip` unconditionally after `Activate @4926` (the
   `@4962 PopExecutionFlow` / `Start CoinFlip @7297→@7160` evidence), and do not describe waiting for
   `RunScriptAsync` callbacks as original behavior (those handlers are 2-statement no-ops).
8. Live original-game runtime capture (win-coin multiplicity, reward-selection invocation, `Start Select Reward Item`
   dynamic caller) and PS4 console verification remain **BLOCKED / PENDING**; the next probe is an original-PC runtime
   trace of `GA_MainGameState_BustBartender` activation with `bIsRecoverCoinFlip` both ways, capturing `AddCoin`
   calls and `BP_SkillItem` spawn / event dispatch.
