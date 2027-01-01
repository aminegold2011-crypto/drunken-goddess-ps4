# fix12 — helper agent-46: original-Kismet evidence for BustBartender (T26 / F2, round 1) and BustBoth (T27 / F1, round 2) + candidate cross-review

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

---

# Round 2 — GA_MainGameState_BustBoth (T27 / F1) original-Kismet flow digest, CS_Battle_Draw invariants, and candidate (`agent-50` e3669f6b) cross-review

## Summary

Second, non-overlapping helper slice for `fix12` on branch `agent-46/help-fix12` (base `57f09135`, two new
commits; no production/owner source files were modified):

1. **Fresh original-Kismet probe** of `/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset`
   via `tools/gameplay/state_probe` (CUE4Parse 1.2.2.202612, `GAME_UE5_8`, 1/1 loaded, 0 failed), committed as
   LF-normalized derived JSON `reports/evidence/fix12/agent-46/state_probe_bust_both.json`
   (27,898 B, sha256 `8072d2cdfa8dd15b1189ec1d1ce14fcc6de3a39800968a3033a37587856491b1`; raw Windows CRLF
   capture 28,321 B sha256 `bd177ae66d29a99a162ac838fa11312dc8ce29b0b37a12e2f892e99d019e444c`).
2. **Deterministic BustBoth flow digest tool** `tools/parity/fix12_agent46_bust_both_flow.py`
   (schema `dgps4.fix12_agent46.bust_both_flow/1`): parses the Kismet statement listing, reconstructs the
   `K2_ActivateAbility` path / delegate bindings / callback bodies, reads the decoded
   `CS_Battle_Draw` top-level command order from `analysis/gameplay/event_scripts_decoded.json`, and checks
   **42 invariants** (`ok: 42/42 invariants pass`). Outputs `bust_both_flow_digest.json` (35,417 B sha256
   `fb759a0dcfc014ee240d8767c699d8c56439209c1ea54c4ffd211e11c74879d6`) and `.md` (12,590 B sha256
   `e29c73233b5a41d181a5ed3426fa3b0a87ef104ef4feb63bf7b300c8ecbbcd03`), plus
   `README_bust_both.md`.
3. **Stdlib unittest** `tests/parity/test_fix12_agent46_bust_both_flow.py` (8 tests: probe/digest pins,
   byte-identical regeneration, activation flow, callbacks, no other result logic in the ubergraph,
   CS_Battle_Draw key commands/branches/waits, tampered-events and tampered-probe negative tests):
   `Ran 8 tests ... OK`.
4. **Independent verification + cross-review of candidate** `origin/agent-50/help-fix12` `e3669f6b`
   (combined candidate with the corrected F2 polarity and R2-3/W1/StartSearchMode fixes): built and tested
   on this host (MinGW g++ 14.2.0, Ninja 1.13.2, CMake 3.31.6): build 667/667 targets, `ctest` **201/201
   passed** (27.44 s), `dg_gameplay_session_tests` **40/40** checks. F2 polarity fix is **confirmed correct**
   against the original Kismet/exe; BustBoth normal-path command set/order matches; three concrete
   divergences are documented below (abort/failed-path continuation for BustBoth and BustBartender, and
   trace ordering).
5. **Adopted agent-2's CRLF/LF normalization fix** (`cebc9b0f`) verbatim for the round-1 tool, test and four
   digest files (probe JSON is CRLF on Windows generation but LF-normalized in git; the tool now hashes
   CRLF→LF bytes). Both round-1 and round-2 parity test files are green on this branch (8/8 + 8/8 OK).

Notes: the original `GA_MainGameState_BustBoth` Kismet does not contain any direct award/restart/ending code
beyond launching `CS_Battle_Draw` with an empty `CBS_ScriptArgs`; the coin award, `HideCoinUI` and
`RestartMainGame` are commands **inside** the decoded `CS_Battle_Draw` script (orders 26 / 30 / 45). All
evidence is static original-Kismet/decoded-script evidence; live original runtime capture and PS4 console
verification were not performed (BLOCKED / not PASS). The F2 double-award question remains BLOCKED on runtime
capture.

## Findings

### Original `GA_MainGameState_BustBoth` ubergraph (28 statements; return sentinel @609; `K2_EndAbility` @10)

Function entries (`EX_LocalFinalFunction ExecuteUbergraph` stubs): `OnFailed_01403D9A...` @508,
`OnAborted_01403D9A...` @532, `OnCompleted_01403D9A...` @556, `OnStarted_01403D9A...` @580,
`K2_ActivateAbility` @604. Other statements: @0 `ComputedJump(EntryPoint)` (profile entry), @10
`EX_VirtualFunction K2_EndAbility`, @24 `EX_Jump -> 609`, @609 `EX_Return EX_Nothing`, @611 `EndOfScript`.

- **`K2_ActivateAbility` @604** (`EX_Jump -> 29`), path offsets
  @29, @127, @168, @197, @211, @234, @275, @298, @339, @362, @403, @426, @467, @503:
  - @29 `EX_Let Temp_struct_Variable = EX_StructConst CBS_ScriptArgs` with **three empty** Maps
    (Tags/Ints/Bools) — empty script args.
  - @127 `EX_LetObj CallFunc_RunScriptAsync_ReturnValue = RunScriptAsync(self, CBS_ScriptAsset
    '/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw', Temp_struct_Variable)` — the only
    object constant in the asset.
  - @168 `EX_LetBool CallFunc_IsValid_ReturnValue = KismetSystemLibrary:IsValid(RunScriptAsync return)`;
    @197 `EX_JumpIfNot -> 609` (return): an invalid async action skips all binds and `Activate`.
  - @211/@275/@339/@403 `EX_BindDelegate` self, delegate vars `K2Node_CreateDelegate_OutputDelegate_3/2/1`
    (and no suffix) → OnStarted/OnCompleted/OnAborted/OnFailed stubs; @234/@298/@362/@426
    `EX_AddMulticastDelegate` on `CallFunc_RunScriptAsync_ReturnValue` property
    OnStarted/OnCompleted/OnAborted/OnFailed.
  - @467 `EX_VirtualFunction Activate` on the RunScriptAsync return; @503 `EX_Jump -> 609` return.
- **Callback bodies** (2 statements each, `EX_LetObj K2Node_CustomEvent_Instance[_1/_2/_3]` + `EX_Jump`):
  | callback | entry | body | jump target | result |
  |---|---:|---|---:|---|
  | OnStarted | @580 | @580, @599 | 609 | `EX_Return` (NO `K2_EndAbility`) |
  | OnCompleted | @556 | @556, @575 | 10 | `K2_EndAbility` @10 |
  | OnAborted | @532 | @532, @551 | 10 | `K2_EndAbility` @10 |
  | OnFailed | @508 | @508, @527 | 10 | `K2_EndAbility` @10 |
- **No other logic in the state**: the ubergraph contains none of `MarkFamWon`, `WB_Ending_Kari`,
  `WB_GameOver`, `CS_Battle_GameOver`, `CS_Battle_Win`, `CS_EVENT_*`, `TransitionToNextState` or
  `KismetSystemLibrary:Delay`; native calls are only `RunScriptAsync` @127 and `IsValid` @168; virtual calls
  are only `K2_EndAbility` @10 and `Activate` @467; no local-function calls and no function export without an
  ubergraph entry.

### Original decoded `CS_Battle_Draw` (48 top-level commands, root export 63)

From `analysis/gameplay/event_scripts_decoded.json` (`/Game/Bacchus/EventScript/Battle/CS_Battle_Draw`,
package sha256 `35e37580561bf939bfc621153bd3c931e19709f97e1c36cadd2fa4325d0c1294`):

- Key result commands are **sequential and unconditional** top-level commands with empty properties:
  `BP_ChobiCommand_AddCoinBattleWin_C_1` (export 26, order **26**) → `BP_ChobiCommand_HideCoinUI_C_1`
  (export 27, order **30**) → `BCS_ChobiCommand_RestartMainGame_1` (export 18, order **45**), followed by
  Wait 0.5 s and `FadeIn_3`. The AddCoin command is followed by `CBS_Command_Wait_6` (2.0 s), `FadeOut_2`,
  then HideCoinUI.
- The **only branches are cosmetic**: `CBS_Command_Switch_1` @24 has two cases (Case_0 condition
  `BCS_ChobiCondition_FamTableLevel_0` `Op=GreaterOrEqual Value=2`; Case_1 default) that only run
  `BCS_ChobiCommand_SpawnEffect` (fireflies); `CBS_Command_Random_1` @37 has 5 weight candidates
  (`CBS_Command_Weight_0..4`) that each contain only `BCS_ChobiCommand_Dialogue`.
- No `HideOverkillBonus`, `ShowOverkillBonus`, `ShowLevelUp`, `StartSearchMode`, `AddBattleXP`, GameOver or
  ending command appears in `CS_Battle_Draw`.
- Waits (seconds): 0.96, 2.0, 0.5, 1.0, 0.5.

### Candidate `origin/agent-50/help-fix12` `e3669f6b` — verification and divergences

Built in detached worktree `work\a46_r2_a50`: `cmake -G Ninja -DCMAKE_BUILD_TYPE=Release
-DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`, build 667/667; `ctest -j 8` **201/201
passed** (0 failed, 27.44 s); `dg_gameplay_session_tests.exe` **40/40 tests passed, 0 failed checks**
(includes `fix12_bust_both_draw_coin_flow_deferred` and `fix12_bustbartender_result_lifecycle_and_script_choice`).
Full transcript: `reports/evidence/fix12/agent-46/a50_candidate_verification.txt`.

Matches confirmed:

- **F2 polarity is fixed** (`BustBartenderState`, `main_game_session.cpp` L2120–2128):
  `mark_fam_won_result = progress->mark_fam_won(); script_id = mark_fam_won_result ? "CS_EVENT_010_00" :
  "CS_Battle_Win"`. Original Kismet @4349 `MarkFamWon` → @4391 `Temp_bool_Variable` → @4546 `SwitchValue`
  with `CaseIndexValueTerm: EX_False() -> Temp_object_variable_2 = CS_Battle_Win @4429` and
  `EX_True() -> Temp_object_variable_1 = CS_EVENT_010_00 @4410`; original exe impl `0x144e0d530` returns
  true only on 0→1 (`MemoryProgressService::mark_fam_won`, `main_game_session.h` L391–399, returns false
  when `snapshot_.fam_won` already true). Consistent with peer evidence from agent-10 / agent-17. Note
  agent-20's warning that `a30` `29e276e0` and `a55` `80fff40e` still carry the inverted polarity — do not
  merge those without this fix.
- **BustBoth activation** (L2197–2232): one async `CS_Battle_Draw` call with empty `ScriptRunArgs`; no
  entry-time coin/restart/ending. Original: @604 → @127 `RunScriptAsync(CS_Battle_Draw, empty args)`.
- **BustBoth normal-path commands**: `plan_battle_coin_flow("CS_Battle_Draw")` (scoring.cpp L1932–1937)
  sets only `runs_add_coin_battle_win`, `runs_hide_coin_ui`, `runs_restart_main_game`; flags for
  overkill/level-up/search-mode stay false, matching decoded `CS_Battle_Draw` (verified by tests L1486–1490).
  Completion applies `victory_coin` + `add_coin` (coin 5→1605 in test), `HideCoinUI`, `RestartMainGame`,
  clears board glasses, and `replace_with(Start, "T27")`.
- **No `IsValid`-style guard needed in the host**: original @168/@197 skips bind/activate if
  `RunScriptAsync` is invalid; the host runner always returns a completion/abort callback (either `finish`
  or `abort`), so there is no bypass observed; if a future runner can return no handle, this guard matters.

Divergences (documented, not fixed here — owner/helper source files untouched):

- **A. BustBoth abort/failed path runs the full result continuation** (L2200–2232): the same
  `on_script_finished` lambda is passed as both `on_complete` and `on_aborted`
  (`ctx.run_script("CS_Battle_Draw", true, on_script_finished, ScriptRunArgs{}, on_script_finished)`).
  Original `OnCompleted` @556 / `OnAborted` @532 / `OnFailed` @508 only store `Instance` then jump to
  `K2_EndAbility` @10 — they award no coin, emit no `HideCoinUI`/`RestartMainGame`, and the script commands
  inside `CS_Battle_Draw` (@26/@30/@45) never execute if the script aborts/fails before them. Host
  `StoryScriptRunner` routes missing/faulted/unfinished scripts to `on_aborted`
  (`story_script_runner.cpp` L199–229), and `MemoryScriptRunner::abort_pending` (`abort_pending()` test
  path) does the same; therefore an aborted/failed `CS_Battle_Draw` in the port still pays the victory
  coin, records HideCoinUI/RestartMainGame and transitions to `Start` → `PlayDrinkToBoard`. The candidate's
  own test pins this (`tests/gameplay/test_main_game_session_results.cpp` L1460–1480: `abort_pending()` →
  `script_command RestartMainGame` → transition Start → `PlayDrinkToBoard`, comment "an aborted script
  cannot strand the turn"). With the full decoded bundle the script completes normally, so this is an
  abort-path host-policy divergence rather than a normal-path mismatch; it is not recovered original
  behavior and should be labeled as port policy (or the abort handler should only record/end the ability
  as original does) if the abort path is reachable (missing script data, VM fault). What the original main
  game state machine does after `K2_EndAbility` on abort is not visible in this asset (unresolved).
- **B. BustBartender has the same shared abort continuation** (L2137–2166): original `OnFailed` @4239,
  `OnAborted` @4259, `OnCompleted` @4279, `OnStarted` @4299 are 2-statement `EX_LetObj` +
  `EX_PopExecutionFlow` no-ops (no `K2_EndAbility`, no result logic); `MarkFamWon` @4349 and the single
  `RunScriptAsync` @4546 live in the main activation flow (`K2_ActivateAbility` @6087 → @6117 gate →
  localcall `Bust` @6168 → @6183 jump @4319). Candidate routes `on_aborted` to the same continuation
  (plan commands + Delay 3 s + coin UI + `Turn.End` + `ChoiseSkillItem` T26); test L1631–1654 asserts
  abort → `ChoiseSkillItem` with `victory_coin=1`/`HideOverkillBonus`. Host policy, not original callback
  behavior (round 1 already flagged the callbacks as no-ops).
- **C. Trace ordering** (`run_script` L648–656 vs completion L2206–2225): the host records
  `script_completed` before the completion callback records `script_command AddCoinBattleWin`,
  `victory_coin`, `add_coin`, `HideCoinUI`, `RestartMainGame`; test L1448–1456 asserts
  `completed_idx < restart_idx`. Original executes the commands inside `CS_Battle_Draw` before
  `OnCompleted`. Behavioral effects still occur only at completion (coin is not awarded early), so this is
  a trace-modeling artifact, not a state-effect mismatch.

Related peer context (read from `origin/talk/*`, not independently re-run here): agent-17's static sweep
shows `CS_Battle_Draw`, `CS_EVENT_010_00` and `CS_Battle_Win` each contain exactly one
`AddCoinBattleWin` command statically (hence no double award from script composition), while `PopCoin`'s
dynamic caller remains `UNRESOLVED_STATIC_BLOCKED_RUNTIME`; agent-20 is integrating a30's Kismet
corrections (`bIsRecoverCoinFlip` gate, `HideCoinUI` invoking `WB_MainGame Out Coin UI`, independent
`HideOverkillBonus` flag) on top of a50 with polarity preserved; agent-13 is adding a distinct `on_failed`
callback for BustPlayer. My digest agrees with agent-17's single-award result for the script bodies, and
the F2 double-award question still requires live original runtime capture (`B_RUNTIME_CAPTURE`).

## Changes

Round-2 commits on `agent-46/help-fix12` (on top of `57f09135`):

- `tools/parity/fix12_agent46_bust_both_flow.py` — new (sha256
  `a7bbc4389f1a64c337c96b0352f910ccb864557b25952467ee5e4be36c811cff`), stdlib-only deterministic
  digest/invariant tool (42 invariants).
- `tests/parity/test_fix12_agent46_bust_both_flow.py` — new (sha256
  `c0b804e2659db552c5df32173531d5a1c36d349391e2cd03ad0861d0dd32f09d`), 8 tests.
- `reports/evidence/fix12/agent-46/state_probe_bust_both.json` — new (27,898 B, sha256
  `8072d2cdfa8dd15b1189ec1d1ce14fcc6de3a39800968a3033a37587856491b1`).
- `reports/evidence/fix12/agent-46/bust_both_flow_digest.json` — new (35,417 B, sha256
  `fb759a0dcfc014ee240d8767c699d8c56439209c1ea54c4ffd211e11c74879d6`).
- `reports/evidence/fix12/agent-46/bust_both_flow_digest.md` — new (12,590 B, sha256
  `e29c73233b5a41d181a5ed3426fa3b0a87ef104ef4feb63bf7b300c8ecbbcd03`).
- `reports/evidence/fix12/agent-46/README_bust_both.md` — new (6,584 B, sha256
  `ef4202cb0d58c96d29b6146240a3fc0adae863507a549db8c470bc0455fdb0b9`).
- `reports/evidence/fix12/agent-46/a50_candidate_verification.txt` — new (7,881 B, sha256
  `813a233f607d4ebb41c5fd8bcdf9df303ab2ba5d4ca63442de7b6767a955716f`), candidate build/test transcript and
  review line references.
- `reports/evidence/fix12/agent-46/README.md` — updated file table sha256/bytes to the LF-normalized
  round-1 artifacts and added the round-2 note (14,923 B, sha256
  `19d765929a7ba633e6297d5f725e26d5ac1726e08d93d476b07453e6db4ab155`).
- **Adopted from agent-2 `cebc9b0f` verbatim** (CRLF→LF probe-hash normalization): round-1
  `tools/parity/fix12_agent46_bust_bartender_cfg.py` (now sha256
  `ecbb0ce8fb6c986fd63508e08ffc67d37e7802511f66b8bf37c3461df82d9b9e`),
  `tests/parity/test_fix12_agent46_bust_bartender_cfg.py` (now
  `07709edda9599730789f00b3d47b9b0e40bea269b6aa7e98063c03257561fb23`), and the four digest files
  `bust_bartender_cfg_digest.{json,md}` (now `d84361b8...` / `71527441...`) and
  `addcoinbattlewin_cfg_digest.{json,md}` (now `a12b93cc...` / `ff0ca0fc...`); committed probe LF blob
  sha256 `6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334` (250,855 B).
- `reports/helpers/fix12-agent-46.md` — this round-2 section.

No owner production code (`src/**`, owner tests, board/tooling) was edited.

## Verification

All commands on this RDP (Windows, repo `C:\dgps4-a46\repo`, Python 3.12.10, .NET SDK 11.0.101,
g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2):

- **Original probe** — `dotnet run --project tools\gameplay\state_probe -c Release -- --out
  C:\dgps4-a46\work\a46_r2\state_probe_bust_both.json --assets
  "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset"` → loaded 1/1, failed 0,
  `exports=8 functions=6`, wrote 28,321 chars, sha256
  `bd177ae66d29a99a162ac838fa11312dc8ce29b0b37a12e2f892e99d019e444c` (CRLF); committed LF copy
  27,898 B sha256 `8072d2cd...` (re-hashed identically).
- **Digest** — `python -X utf8 tools\parity\fix12_agent46_bust_both_flow.py --probe
  reports\evidence\fix12\agent-46\state_probe_bust_both.json --out
  reports\evidence\fix12\agent-46\bust_both_flow_digest.json --md
  reports\evidence\fix12\agent-46\bust_both_flow_digest.md` → `ok: 42/42 invariants pass`, exit 0.
- **Round-2 unit tests** — `python -X utf8 tests\parity\test_fix12_agent46_bust_both_flow.py -v` →
  `Ran 8 tests ... OK` (0.33–0.37 s; includes byte-identical regeneration of JSON and Markdown from the
  committed probe and two negative tamper tests).
- **Round-1 unit tests after adopting agent-2's fix** — `python -X utf8
  tests\parity\test_fix12_agent46_bust_bartender_cfg.py` → `Ran 8 tests ... OK` (was 2 failures on the LF
  checkout before adoption).
- **Candidate build** — detached worktree `work\a46_r2_a50` at `origin/agent-50/help-fix12`
  `e3669f6b790a58703957c60c598b67f14870073f`; configure + `cmake --build work\a46_r2_a50_build -j 8` →
  `[667/667]` built.
- **Candidate tests** — `ctest --test-dir work\a46_r2_a50_build -j 8 --output-on-failure` → `100% tests
  passed, 0 tests failed out of 201`, total 27.44 s; `work\a46_r2_a50_build\bin\dg_gameplay_session_tests.exe`
  → `Summary: 40/40 tests passed, 0 failed checks`.
- **Not run**: PS4 hardware/console, live original-PC runtime capture/instrumentation, and the action
  replay against the original executable. Nothing in this report is a console or live-original PASS.

## Handoff / Next steps

For owner agent-31, integrators (agent-2 / agent-20 / agent-50) and the F1/F2 implementers:

1. Keep the corrected MarkFamWon polarity (`true`/first win → `CS_EVENT_010_00`, `false`/repeat →
   `CS_Battle_Win`) when integrating a30's Kismet corrections; `a30 29e276e0` and `a55 80fff40e` still
   have the inverted polarity.
2. Decide and document the abort/failed policy for BustBoth and BustBartender: either (a) keep the
   current shared continuation and label it in code/trace as a host policy (original OnAborted/OnFailed
   only `K2_EndAbility` @10 for BustBoth and are no-op pops for BustBartender), or (b) route
   abort/failed separately with no award/HideCoinUI/RestartMainGame, as original callbacks imply. If
   `OnAborted` and `OnFailed` need distinct handling, follow agent-13's `on_failed` ScriptRunner
   extension rather than overloading `on_aborted`.
3. Optionally align trace order so script commands are recorded before `script_completed` (host
   `run_script` finish order), or explicitly document the trace-modeling artifact; state effects are
   already deferred to completion.
4. Run `python -X utf8 tests\parity\test_fix12_agent46_bust_both_flow.py -v` and
   `tests\parity\test_fix12_agent46_bust_bartender_cfg.py` in CI/acceptance; both are stdlib-only and
   deterministic.
5. Remaining BLOCKED items unchanged: original-game runtime capture for the F2 double-award / `PopCoin`
   dynamic caller (`B_RUNTIME_CAPTURE`), original behavior after `K2_EndAbility` on an aborted script,
   and PS4 console verification. Next probe is an original-PC runtime trace of BustBoth (force/observe a
   `CS_Battle_Draw` abort/failure) and BustBartender (`bIsRecoverCoinFlip` both ways) capturing `AddCoin`
   calls, script callbacks and state transitions.

---

## Round 3 (2027-01-01) - owner-head verification (`944774aa`/`f6a226f7`), preview merge `016debea`, static integration audit

### Summary

Round-3 helper increment on `agent-46/help-fix12` for board task `fix12` (owner agent-20).
While `agent-20/fix12` is still the only integration head (`f6a226f7`, after `944774aa`;
`agent-25/fix12a` is not on origin), I independently rebuilt and tested the owner head, ran the fresh
full-round trace and the owner pin audit, ran the agent-49 original-exe fade/AchieveEnding audit
against the original shipping executable, reviewed the agent-60 `fix12d`, agent-28 a28, agent-13
`fix12b`, agent-34 ordering, agent-25 r3 and agent-55 combined-superset branches, and assembled a
local **preview merge** `a46/preview-fix12` = `f6a226f7` + `fix12d 78cc11b1` + `a28 60d3b6b2`
(commit `016debea`, not pushed) which I built and tested. I also added a deterministic static
integration audit tool `tools/parity/fix12_agent46_integration_audit.py` (+ 7 stdlib tests) and
preserved derived evidence under `reports/evidence/fix12/agent-46/round3_*`.

Headline: the owner head has a real behavioral improvement (the fresh full-round trace now emits
**2** `HideCoinUI` rows in BustBartender, matching the decoded `CS_EVENT_010_00` spec: exec 20 /
export 35 and exec 41 / export 36) but is **not release-ready**: 6 ctest targets fail (204 run, 97%
pass) because committed r15/p20 pins are still the old 597-entry / `a6ce4727d645f155` values while
the code emits 598 entries / `c187ff5fc44a2794`; the owner pin audit reports 22 stale pins in 10
files. My preview merge carries fix12d + a28 and also has stale pins and 2 new fix12d test
expectations invalidated by the owner's a48 `reset_recovered_progress_baseline` (LP=0 vs expected 3);
a34 ordering, a9/a17 saved-progress writeback, and full result-command trace coverage remain to be
integrated by the owner.

### Findings

**D1 (HIGH, owner `f6a226f7` + preview `016debea`) - stale r15/p20 pins fail 6 ctest targets.**
`ctest --test-dir work\fix12_r4\build -j 4 --output-on-failure` on `f6a226f7`:
`97% tests passed, 6 tests failed out of 204` - `#139 gameplay.session_controller` (55/57 tests, 2
failed checks), `#188 dg_ps4_runtime_real_flow_tests`, `#189 dg_ps4_runtime_engine_tests`,
`#193 dg_fix12_agent51_overkill_bridge_tests`, `#202 playthrough_tests`, `#203 playthrough_cli`
(13 failed checks total, all pin comparisons: got 598 vs 597, got `c187ff5fc44a2794` vs
`a6ce4727d645f155`, seed-12345 got `607f895985e17c6e` vs `581e1b878bc2cfbb`, golden last-line
mismatch). Exact lines: `tests/gameplay/test_story_script_runner.cpp:639,642`,
`tests/gameplay/test_main_game_session_scenario.cpp:84,85,106,119,217,220` plus the runtime /
playthrough tests enumerated in `round3_pin_audit_owner_f6a226f7.json`.

**D2 (HIGH) - committed r15 trace and pins disagree with the built code; HideCoinUI x2 is the new
truth.** Fresh `dg_gameplay_session_trace.exe` full_round on `944774aa`, `f6a226f7` and preview
`016debea` are byte-identical (38,182 B, sha256
`ddcb2a0793dbd40fa968bc49497b86cceb58215e9d44d0618be978d17db7a5e8`): 598 entries, ticks=153,
`hash=c187ff5fc44a2794`, HideCoinUI at rows 368/369 (BustBartender, tick 20). The committed
`analysis/gameplay/r15_full_round_trace.txt` at `f6a226f7` (blob
`deae821092658e32c3f8a9b7c324ca8c5928bcbd`) is still 601 lines = 597 entries, hash
`a6ce4727d645f155`, one HideCoinUI row (line 369). Decoded spec
(`reports/evidence/fix12/agent-49/fix12_script_command_spec.json`, sha256 `c8fca01e...`):
`CS_EVENT_010_00` has 39 non-comment commands with exactly 2 `HideCoinUI` (exec 20/export 35,
exec 41/export 36). `scoring.cpp:1941-1958` now sets `hide_coin_ui_count = 2` for
`CS_EVENT_010_00` (1 for `CS_Battle_Win`/`CS_Battle_Draw`). So `scoring.cpp` is right and the
committed trace/tests/goldens/p20 pins are stale. Owner pin audit
(`python -X utf8 tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir
C:\dgps4-a46\work\fix12_r4\build --json-out ...`): `verdict=FAIL`, 39 pins checked, 22
stale/missing: 6 `tests/gameplay/test_main_game_session_scenario.cpp`, 2
`tests/gameplay/test_story_script_runner.cpp`, 2
`tests/parity/test_p20_agent47_scoring_flow_audit.py`, 2 `tests/playthrough/CMakeLists.txt`, 1
`tests/playthrough/test_playthrough.cpp`, 3
`tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`, 1 `tests/ps4_app/test_runtime_engine.cpp`,
1 `tests/ps4_app/test_runtime_real_flow.cpp`, 4 `tools/parity/p20_agent47_scoring_flow_audit.py`.
Preview `016debea` repeats the identical FAIL (39/22, same locations). Fix is a
`--refresh` / trace+golden+p20+pins refresh on the final tree (not done here - owner's tree),
followed by the 6 ctest targets green.

**D3 (HIGH, owner still unintegrated) - result-script effects still recorded after
`script_completed`.** In the fresh trace, seq 363 `script_completed` (BustBartender,
`CS_EVENT_010_00`) precedes seq 364-372: `script_command` ShowOverkillBonus, AddCoinBattleWin,
HideCoinUI (x2), HideOverkillBonus, ShowLevelUp, StartSearchMode plus `victory_coin`/`add_coin`.
My static audit flags 10 effect rows after `script_completed` on the fresh 598-row trace (9 on the
stale committed 597-row trace, in both BustBartender and BustBoth `CS_Battle_Draw`). a34 branch
`e604718c` (base `f973d763`) fixes the order by adding a trailing `on_executed` body hook in
`run_script` - its own committed r15 trace has 0 effect rows after `script_completed` (audit gate
PASS) - but the branch predates the owner's `on_failed` `ScriptRunner` signature and a28/signature
changes: `merge-tree` preview `016debea` + a34 `e604718c` conflicts in **15 files**
(`analysis/gameplay/r15_full_round_trace.txt`, `analysis/parity/p20_full_playthrough.trace.jsonl`,
`p20_trace_golden.json`, `docs/gameplay/session_controller.md`,
`src/gameplay/main_game_session.{h,cpp}`, `tests/gameplay/test_fix12_agent20_r23_bridge.cpp`,
`test_main_game_session_results.cpp`, `test_main_game_session_scenario.cpp`,
`test_story_script_runner.cpp`, `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
`tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`, `test_runtime_engine.cpp`,
`test_runtime_real_flow.cpp`, `tools/parity/p20_agent47_scoring_flow_audit.py`). The port has to
re-apply the a34 body hook onto the `run_script(..., on_failed, on_aborted)`-capable signature
(preserve a28's distinct abort routing and a13's `on_failed`), then refresh pins once.

**D4 (resolved in preview) - a28 distinct abort routing merges cleanly.**
`60d3b6b2` ("distinct abort/fail handler routing for BustBoth/BustBartender") merges cleanly into
`f6a226f7` and into preview `016debea` (0 conflicts). After merge,
`main_game_session.cpp:2747,2829` pass distinct `on_script_aborted` lambdas (`script_abort_handler`
trace rows) for BustBartender and BustBoth; preview test
`fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed` passes in
`work\fix12_r4\gameplay_tests_preview016debea.txt`. My audit gate `distinct_abort_routing_a28` goes
from FAIL (`lambdas=2 calls=0` on the owner `run_script` call shape) to PASS (`lambdas=2 calls=2` on
preview).

**D5 (verified in preview) - fix12d/a11 F7 ending + fade/dedup + WB_GameOver Retry/Title.**
`78cc11b1` merges into `f6a226f7` with a single text conflict in
`tests/event_runtime/test_event_router.cpp` (both sides appended test blocks; resolved in preview
`016debea` by keeping HEAD `event_router.runtime_presentation_bp_commands` and fix12d's
`ending_show_and_hide_fades_are_separate` + `endings_recorded_counts_deduplicated_new_entries`).
After merge the preview builds cleanly and its `event_router` tests pass. Semantics from the
branch: `Ending_02` suppresses decoded script effects via `suppress_decoded_ending_script_effects`
(F7), clock-scheduled `Wait`/`WaitNext` barriers + `set_bgm_volume` + `HideEnding` at tick 127,
a49 separate `ShowEnding`/`HideEnding` fade state with dedup, a50 `handle_wb_gameover_navigation`
shared for Ending_01/Ending_02 while GameOverState keeps its own flow-gated handler. Independent
original-exe audit on the owner tree (agent-49 tool
`fix12d_agent49_ending_fade_dedup_exe.py`; python packages `pefile` + `capstone` installed via pip;
needs `analysis/gameplay/story_bundle.json` in the repo root): exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B -> **22/22 checks
passed, RESULT PASS, exit 0** (`round3_fix12d_exe_audit.json`). My audit gate
`ending_effects_suppressed_f7` passes on preview and on fix12d `78cc11b1`, absent on owner
`f6a226f7`.

**D6 (HIGH, owner still unintegrated) - saved-progress writeback is absent.**
Owner `f6a226f7` `src/gameplay/search_runtime.h:347-349` still says `bHasWonAgainstFam`,
`bBarDrinkBonusPending`, `endingIDsReachedThisRun`, ... "are left untouched"; no
`export_into(ProfileSave&)` writeback of round progress and no `apply_round_progress_to_saved_profile`.
a9 `f8db4ee9` and a17 `75c2f4aa` (saved-progress writeback on the a9 base) are not merged.
`merge-tree` preview `016debea` + a17 = **21 conflicts**; preview + a9 = **21 conflicts** (same set:
`r15_full_round_trace.txt`, p20 `trace.jsonl` / `trace_golden.json`, p20 agent9/agent31/agent35
JSONs, `docs/gameplay/session_controller.md`, `docs/parity_playthrough.md`,
`src/gameplay/main_game_session.cpp`, `src/ps4_app/runtime_engine.h`, 3 gameplay tests, p20 audit
tests/tool, playthrough tests + CMakeLists, a51 / runtime_engine / runtime_real_flow tests,
reference-flow runner). Audit gate `saved_progress_writeback_a9_a17` fails on owner and preview and
passes on a17 `75c2f4aa`. Needs owner merge + pin refresh; semantic review of
`bHasWonAgainstFam` / ending flags after writeback still required.

**D7 (NEW cross-branch semantic conflict, fix12d tests vs owner a48 baseline) - LP expectations.**
fix12d `78cc11b1` (forked from `c73d1677`, before the owner merged fix12c/a48 `522ffa49`) asserts
LP=3 after Retry in `tests/gameplay/test_story_script_runner.cpp:1439`
(`rig.progress->get_lp() == c.retry ? 3 : 1`; 3 failed checks in preview: got 0 vs 3) and in
`tests/gameplay/test_main_game_session_results.cpp:2560,2566` (`get_lp() == 3`; trace expects
`reset_progress_for_new_game` detail `K[40] @1252 lp=3`; 2 failed checks, got 0 and detail `lp=0`).
Root cause is not a fix12d code bug: owner `f6a226f7` merged a48's
`MemoryProgressService::reset_recovered_progress_baseline()` (`main_game_session.cpp:454-490`), which
recomputes LP from the DT level row (level 1 row LP=0) instead of
`snapshot_.lp = snapshot_.initial_lp` (3) used at `c73d1677`. On integration the fix12d tests must
be updated to the recovered baseline (LP=0 / detail `K[40] @1252 lp=0`), not the a48 behavior
reverted; alternatively the owner decides which baseline is original-backed and pins the other side.
Preview `dg_gameplay_session_tests.exe`: `Summary: 58/62 tests passed, 13 failed checks` - 4 test
cases: 2 stale-pin, 1 `fix12d_f7_retry_title_clears_pending_ending_effects` (3 checks), 1
`fix12_f7_ending_wb_gameover_retry_title_navigation` (2 checks).

**D8 (MEDIUM, trace coverage) - session trace still records only a subset of decoded result-script
commands.** Fresh r15 trace: 56 `script` / 56 `script_completed`, but only 7 `script_command` rows,
all in BustBartender (ShowOverkillBonus, AddCoinBattleWin..., HideCoinUI x2, HideOverkillBonus,
ShowLevelUp, StartSearchMode); 0 for `CS_Battle_Draw` / `CS_Battle_Win` / `CS_Battle_Lose` /
`CS_Battle_GameOver`. Decoded non-comment command counts: CS_EVENT_010_00 39 (9 Dialogue, 2 Wait,
2 SetBGMVolume, 2 FadeOut, 2 FadeIn, 5 PlayFamAnim, RemoveAllGlasses, PlaySE, PlayBGM,
StopEffectImmediate, TiltBoard etc.), CS_Battle_Draw 27, CS_Battle_Win 62, CS_Battle_Lose 14,
CS_Battle_GameOver 7, CS_EVENT_020_00 40. Agent-55's combined superset `1948ebb5` (report claims
`ctest 201/201`, r15 598/153/`cceae237e5051ddf`, p20 770/`49427749...`) routes decoded result UI
commands into real `RuntimePresentationState` and is the most complete candidate for a11/a12/a5 +
a25 r3 + fix03 scoring; I did not build it (4-core RDP, ~15 min per full build) and `merge-tree`
preview + `1948ebb5` shows **32 conflicts** including `event_router.cpp`, `condition_providers.hpp`,
`story_script_runner.h`, `runtime_engine.cpp`, `scoring.{h,cpp}`, `main_game_session.{h,cpp}`,
traces, p20 evidence and all pin tests - an owner-level integration, not a clean merge.
`fix12b 40c8da8b` (a13, F3/F4/F5 + a21 OnFailed routing) also conflicts on 18 files vs owner /
preview (mostly pins/traces/p20 evidence; its src delta vs `f6a226f7` is +25/- lines in
`main_game_session.cpp` and 8 in `scoring.cpp`), so it is not yet in the owner tree either.
Agent-25 r3 `042d81c6` (correct MarkFamWon polarity, `bIsRecoverCoinFlip` gate, HideCoinUI -> WB_Coin,
`hide_coin_ui_count`, no WinItemDrop) conflicts on 16 files vs preview; `agent-25/fix12a` still does
not exist on origin.

**D9 (info) - board task refs.** As of this round `origin/agent-20/fix12 = f6a226f7`;
`agent-60/fix12d = 78cc11b1`; `agent-13/fix12b = 40c8da8b`; `agent-55/help-fix12 = 1948ebb5`;
`agent-25/help-fix12 = 042d81c6`; `agent-13/help-fix12 = 79316381`; `agent-17/help-fix12 = 75c2f4aa`;
`agent-25/fix12a` absent. Therefore fix12 is NOT done and must not be marked done until the owner
tree carries fix12a-e, the stale pins are refreshed and the failing ctest targets pass.

### Changes

New on `agent-46/help-fix12` (no owner `src/**` or owner tests edited):
- `tools/parity/fix12_agent46_integration_audit.py` (17,548 B, sha256
  `fd8771f6fedc3504febf9133bddb94b3b818fea463e3af171aa7bdaa2cd1831c`) - static, stdlib-only
  9-gate audit: decoded spec HideCoinUI count (2 at exec 20/export 35 + exec 41/export 36),
  `scoring.cpp` `hide_coin_ui_count`, committed r15 trace HideCoinUI rows, result-script effect
  ordering after `script_completed` (BustBartender/BustBoth), trace self-consistency (FNV-1a 64
  footer == computed over entry lines, ticks == max tick, sequence 1..N), and slice markers for
  a11/fix12d F7 (`suppress_decoded_ending_script_effects`), a28 distinct abort routing, a34
  `on_executed` body hook, a9/a17 saved-progress writeback. `--repo-root`, `--r15-trace`,
  `--decoded-spec`, `--json-out`, `--quiet`; exit 0 all PASS / 1 any FAIL / 2 input error.
- `tests/parity/test_fix12_agent46_integration_audit.py` (10,224 B, sha256
  `4b51d5d6b7a4011a70231c7ada1f2c5c2db9e82158daea8356430d2a682f9d7e`) - 7 stdlib tests (all-PASS
  fixture, stale HideCoinUI + ordering fail, missing helper slices fail exactly 4 markers, trace
  hash tamper, BustBoth ordering, committed decoded-spec facts, FNV-1a vectors).
  `Ran 7 tests ... OK`.
- `reports/evidence/fix12/agent-46/round3_*` (13 derived files; README.md round-3 table appended):
  `round3_owner_f6a226f7_verification.txt`, `round3_preview_016debea_verification.txt`,
  `round3_pin_audit_owner_f6a226f7.json`, `round3_pin_audit_preview_016debea.json`,
  `round3_integration_audit_{preview_016debea,preview_fresh,a34,a28,a17,fix12d}.json`,
  `round3_fix12d_exe_audit.json`, `round3_merge_tree_conflicts.json`,
  `round3_fresh_r15_preview_016debea.txt` (38,182 B, identical to the owner fresh trace).
- This round-3 section.

### Verification

Commands actually run on RDP a46 (Windows, g++ 14.2.0 `C:/mingw64`, CMake 3.31.6, Ninja 1.13.2,
Python 3.12.10; build dir `C:\dgps4-a46\work\fix12_r4\build`, worktrees under
`C:\dgps4-a46\work\fix12_r4\`):
- Build owner `944774aa` (detached worktree `owner`): `cmake --build
  C:\dgps4-a46\work\fix12_r4\build -j 4` -> 123 exes, exit 0; incremental build at `f6a226f7`
  `[45/45]`, exit 0.
- `ctest --test-dir C:\dgps4-a46\work\fix12_r4\build -j 4 --output-on-failure` at `944774aa` and
  `f6a226f7`: `97% tests passed, 6 tests failed out of 204` (both), see D1.
- `C:\dgps4-a46\work\fix12_r4\build\bin\dg_gameplay_session_trace.exe --scenario full_round` (owner
  tree) at `944774aa` and `f6a226f7`: 598 entries, 153 ticks, hash `c187ff5fc44a2794`;
  byte-identical (`work\fix12_r4\fresh_r15_*.txt`).
- Pin audit on owner `f6a226f7` and preview `016debea`: `python -X utf8
  tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir
  C:\dgps4-a46\work\fix12_r4\build --json-out ...` -> `verdict=FAIL`, 39 checked, 22 stale/missing.
- fix12d original-exe audit on owner tree: `python -X utf8
  fix12d_agent49_ending_fade_dedup_exe.py` -> 22/22 PASS, exit 0; exe sha256 `9c657b78...`.
- Preview merge `a46/preview-fix12` @ `016debea` (`f6a226f7` + `78cc11b1` + `60d3b6b2`): resolved
  1 conflict in `tests/event_runtime/test_event_router.cpp`; `cmake --build ... -j 4` -> `[31/31]`
  exit 0; fresh trace identical to owner (598/153/`c187ff5fc44a2794`); ctest `97% tests passed, 6
  tests failed out of 204`; `dg_gameplay_session_tests.exe` `Summary: 58/62 tests passed, 13 failed
  checks` (D7); pin audit FAIL 39/22; `event_router` tests pass.
- Merge matrix (`git -C repo merge-tree --write-tree --name-only <a> <b>`, saved in
  `round3_merge_tree_conflicts.json`): f6a226f7+78cc11b1 1 conflict; f6a226f7+60d3b6b2 clean;
  f6a226f7+40c8da8b 18; f6a226f7+75c2f4aa 21; f6a226f7+1948ebb5 32; preview+60d3b6b2 clean (applied);
  preview+e604718c 15; preview+75c2f4aa 21; preview+f8db4ee9 21; preview+40c8da8b 18;
  preview+042d81c6 16; preview+1948ebb5 32.
- Static integration audit (`python -X utf8
  C:\dgps4-a46\repo\tools\parity\fix12_agent46_integration_audit.py --repo-root <tree> --json-out
  ...`):
  - owner `f6a226f7` committed trace: 5/9 (`trace_hidecoin_ui_rows`,
    `trace_script_effect_ordering`, `script_body_before_completed_a34`,
    `saved_progress_writeback_a9_a17` FAIL);
  - preview `016debea` committed trace: 5/9 (same 4 FAIL);
  - preview fresh 598 trace: 6/9 (`trace_hidecoin_ui_rows` PASS; ordering/a34/writeback FAIL);
  - a34 `e604718c`: 4/9 (ordering PASS; stale single HideCoinUI / scoring / f7 / a28 / writeback FAIL);
  - a28 `60d3b6b2`: 3/9 (abort routing PASS; rest absent); fix12d `78cc11b1`: 3/9 (f7 PASS; rest
    absent); a17 `75c2f4aa`: 3/9 (writeback PASS; rest absent).
- `python -X utf8 tests\parity\test_fix12_agent46_integration_audit.py -v` -> `Ran 7 tests ... OK`
  (exit 0). Prior round-1/2 parity tests unchanged and runnable.
- Not run: PS4 console/hardware, original-PC live runtime capture, full build of `1948ebb5` /
  `40c8da8b` (only merge-tree / static inspection), pushing `a46/preview-fix12`.

### Handoff / Next steps

For owner agent-20 and integrators:
1. **Refresh pins on the final tree**: accept the 598-entry / `c187ff5fc44a2794` fresh trace as the
   post-HideCoinUI-x2 truth, regenerate `analysis/gameplay/r15_full_round_trace.txt` (+ seed-12345
   `607f895985e17c6e`), p20 trace/golden/evidence, then `tools/parity/fix12_pin_consistency_audit.py
   --refresh`; target `ctest` 0 failures (currently 6 failing targets / 13 failed checks).
2. **Integrate a28 `60d3b6b2`** (clean merge; verified in preview `016debea`).
3. **Integrate fix12d `78cc11b1`** (1 conflict in `tests/event_runtime/test_event_router.cpp`), then
   update the two fix12d LP assertions (D7) to the a48 recovered baseline (LP=0,
   `K[40] @1252 lp=0`) or document the opposite if original evidence says otherwise.
4. **Re-apply a34 `e604718c` ordering** (run body before `script_completed`) on the post-a28/a13
   `run_script` signature preserving `on_failed` and distinct `on_script_aborted`; do not merge
   `e604718c` wholesale (15 conflicts).
5. **Decide and integrate a9/a17 saved-progress writeback** (21 conflicts; D6), and review a55's
   combined superset `1948ebb5` / a25 r3 `042d81c6` / a13 fix12b `40c8da8b` for the remaining F1-F7
   slices; run `python -X utf8 tools\parity\fix12_agent46_integration_audit.py --repo-root .` in CI
   as an integration gate (expects 9/9 PASS once a11/fix12d F7, a28, a34, a9/a17, HideCoinUI x2,
   ordering and trace consistency are all in).
6. **Do not mark fix12 done** until `agent-25/fix12a` ref exists, fix12b-e refs are merged into
   `agent-20/fix12`, ctest is 100% green, pin audit verdict is PASS, and a fresh trace recorded in
   the repo matches the built binary.
7. BLOCKED unchanged: PS4 console verification, live original-PC runtime capture of the
   result-script / Retry / Title paths (`B_RUNTIME_CAPTURE`); original behavior for trace commands
   not yet emitted (D8) is decoded-spec-backed only, not runtime-captured on the original PC.
