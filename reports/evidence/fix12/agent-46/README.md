# fix12 / agent-46 — original-Kismet CFG evidence for GA_MainGameState_BustBartender (T26 / F2)

Derived evidence only. No original game files (`.exe`, `.uasset`, `.pak`, `.ucas/.utoc`,
raw media) are committed. Everything here is produced by `tools/gameplay/state_probe`
(CUE4Parse 1.2.2.202612, `GAME_UE5_8`, mappings generated from the shipping executable)
and the deterministic digest script `tools/parity/fix12_agent46_bust_bartender_cfg.py`.

## Provenance

- Original shipping executable (read-only cache `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`), 151,393,064 bytes,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Original cooked packages read from `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks`
  (provider default of `tools/gameplay/state_probe`; `PUKEY_GODDESS_SHOT_TRICK-Windows.{pak,ucas,utoc}`, `global.{ucas,utoc}`).
- `state_probe_bust_bartender.json` schema `dgps4.state_probe/1`; requested/loaded/failed = 2/2/0;
  `mappings.source=generated_from_shipping_executable`, `usmap_sha256=d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`.
- Assets: `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset` (31 exports, 26 functions with
  ExecuteUbergraph entries + 2 non-ubergraph function bodies, 334 ubergraph statements, return sentinel `@8573`)
  and `Bacchus/EventScript/Command/BP_ChobiCommand_AddCoinBattleWin.uasset` (4 exports, 18 ubergraph statements).

## Files (sha256)

| file | bytes | sha256 |
|---|---:|---|
| `state_probe_bust_bartender.json` | 250855 | `6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334` |
| `bust_bartender_cfg_digest.json` | 122418 | `d84361b8243d14619fa391a479dbc297c1934da99b4a7279c642d6a774868c12` |
| `bust_bartender_cfg_digest.md` | 40582 | `7152744188dadc9fd882eb1377579304df1738172128d87f34295f8556957b6a` |
| `addcoinbattlewin_cfg_digest.json` | 7780 | `a12b93cce5a5563ba3e23d7456345b001d1612ea8ac846864d8d6fb3a18633c5` |
| `addcoinbattlewin_cfg_digest.md` | 1954 | `ff0ca0fc399e7508bb82675c78e0307b3145c2f0d8e7846b559c1ef6450681ef` |
| `scan_reward_item_refs.json` | 551 | `c65a13c2ca7168d74bcfdaa701b2082629c150a53a0dc52e30791da8c2e6d0e5` |
| `exe_string_search.json` | 1755 | `8a4100d478346ec653cd42be91917ad56c893d20d50c30c4b14f8a8016d6a905` |

Tool and test (on the helper branch, not in this folder):
`tools/parity/fix12_agent46_bust_bartender_cfg.py` sha256 `ecbb0ce8fb6c986fd63508e08ffc67d37e7802511f66b8bf37c3461df82d9b9e`;
`tests/parity/test_fix12_agent46_bust_bartender_cfg.py` sha256 `07709edda9599730789f00b3d47b9b0e40bea269b6aa7e98063c03257561fb23`.

**Round 2 note (agent-2 CRLF/LF normalization adopted, 2027-01-01):** the probe JSON
is a CRLF artifact on Windows (253,265 B raw, sha256 `d61d3ba2...`) but git stores
it LF-normalized (250,855 B, sha256 `6b3509...`). Agent-2's fix `cebc9b0f` was
adopted verbatim on `agent-46/help-fix12` for the tool, test and the four digest
files: the tool now hashes CRLF->LF-normalized probe bytes and writes LF output,
so the committed digests regenerate byte-identically on Windows and Linux checkouts
(`python -X utf8 tests\parity\test_fix12_agent46_bust_bartender_cfg.py` -> 8/8 OK).
Round-2 BustBoth evidence lives in `README_bust_both.md`.

## Reproduction commands

From `repo\` (build of the probe already present in `tools/gameplay/state_probe`; .NET SDK 11.0.101):

```powershell
dotnet run --project tools\gameplay\state_probe -c Release -- --out <tmp>\state_probe_bust_bartender.json --assets "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset;Bacchus/EventScript/Command/BP_ChobiCommand_AddCoinBattleWin.uasset"
# -> [state-probe] loaded=2 failed=0 wrote ... (253265 bytes CRLF, sha256=d61d3ba252085f37d2e95c53051c7c10e744280d72d75e002aad8613bd2255c6; LF-normalized blob 250855 bytes sha256=6b35090c188cdc9fd710a17f5c18d64da2eddaa8b84c303f75cf03074de32334)
# (run twice on this host: byte-identical)

python -X utf8 tools\parity\fix12_agent46_bust_bartender_cfg.py --probe reports\evidence\fix12\agent-46\state_probe_bust_bartender.json --out reports\evidence\fix12\agent-46\bust_bartender_cfg_digest.json --md reports\evidence\fix12\agent-46\bust_bartender_cfg_digest.md
# -> asset=/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset stmts=334 functions=26 roots=26

python -X utf8 tools\parity\fix12_agent46_bust_bartender_cfg.py --probe reports\evidence\fix12\agent-46\state_probe_bust_bartender.json --asset BP_ChobiCommand_AddCoinBattleWin --roots Execute --out reports\evidence\fix12\agent-46\addcoinbattlewin_cfg_digest.json --md reports\evidence\fix12\agent-46\addcoinbattlewin_cfg_digest.md
# -> ... stmts=18 functions=1 roots=1

dotnet run --project tools\gameplay\state_probe -c Release -- --scan-refs "Start Select Reward Item|Wait Item Select" --out <tmp>\scan_reward_item_refs.json
# -> [scan-refs] done: scanned=3672 failed=0 matching=1
# (only GA_MainGameState_BustBartender.uasset; matched_names/exports = both names, matched_imports = [])

python -X utf8 tests\parity\test_fix12_agent46_bust_bartender_cfg.py -v
# -> Ran 8 tests ... OK (re-derives both digests byte-identically from the committed probe JSON)
```

`exe_string_search.json` was produced by raw byte counting over the original exe above:
`data.count(term.encode('ascii'))` and `data.count(term.encode('utf-16le'))` for each term (no PE section filtering).
Result: `bIsRecoverCoinFlip`, `CalcVictoryCoinReward`, `bIsSpecial`, `MarkFamWon` ascii=1; `BCS_PlayerProgressSubsystem`
utf16le=2; `WB_Choise` utf16le=1; `Start Select Reward Item`, `Wait Item Select`, `PopCoin`, `AddCoinBattleWin`,
`Pop Coin UI`, `Out Coin UI`, `CoinFlip Result`, `CS_Battle_Win`, `CS_EVENT_010_00`, `CurveFloat_WinItemDrop`,
`GA_MainGameState_BustBartender`, `GA_MainGameState_ChoiseSkillItem` 0 ascii / 0 utf16le.

## Digest model (what the JSON means)

`bust_bartender_cfg_digest.json` schema `dgps4.fix12_agent46.bust_bartender_cfg/2`:
`function_entries` maps each UFunction export's entry point in `ExecuteUbergraph` (stub `EX_IntConst(Value=entry)`).
The flow walker is a BFS over `(pc, flow_stack, call_stack)`:
- `EX_Jump` / `EX_JumpIfNot`: both edges followed (conditions are **not** evaluated; variable values are unknown,
  so a witness is a *possible* path, not a runtime trace);
- `EX_PushExecutionFlow` pushes `PushingAddress`, `EX_PopExecutionFlow` pops; an empty pop terminates;
  `EX_PopExecutionFlowIfNot(False)` pops; `EX_ComputedJump` is not followed;
- top-level `EX_LocalVirtualFunction` naming a function of this Blueprint is a nested call frame
  (callee runs with its own sentinel `@8573`, `EX_Return` unwinds the call stack); a name without an
  ubergraph entry (e.g. `Add SpecialItems`) is reported as `vcall`;
- `KismetSystemLibrary:Delay` suspends the frame; its `SkipOffset` (latent resume) is explored as a fresh
  root (latent action continuation), up to depth 6, recorded in `latent_resumes` with `via`;
- `milestones` records the first statement (per root) matching each named landmark and the shortest witness
  token chain; `key_statement_raw` keeps the capped raw Kismet statements at milestone offsets.

Boundaries: static Blueprint control flow only. It does not execute the script assets, does not model
Blueprint variable values / persistent frame state / latent stack restoration, and is not an original-runtime capture.

## Key results (Kismet offsets in `ExecuteUbergraph_GA_MainGameState_BustBartender`)

1. **Entry gate** — `K2_ActivateAbility @6087` → `@6117 JumpIfNot bIsRecoverCoinFlip → 6168`.
   - `bIsRecoverCoinFlip == true` (fall-through): `@6153 localcall Start CoinFlip` → `@6167 PopExecutionFlow`.
     `Start CoinFlip @7297` → `@7160 push 7170` → `@7165 jump 4963` → `@4963 Create WB_CoinFlip_C`
     → `@5016 store WB CoinFlip` → `@5035 AddToViewport(0)` → `@5072 pop` → `@7170 bind OnPressed_Event`
     → `@7193 AddMulticastDelegate OnPressed` → `@7234 pop` (returns).
   - `bIsRecoverCoinFlip == false`: `@6168 localcall Bust` → `@6182 PopExecutionFlow`.
2. **Bust** (`Bust @6909` → `@6183 jump 4319`): `@4319 GetGameInstanceSubsystem BCS_PlayerProgressSubsystem`
   → `@4349 MarkFamWon()` (return bool → `@4391 Temp_bool_Variable`) → `@4410 Temp_object_Variable_1 = CS_EVENT_010_00`,
   `@4429 Temp_object_Variable_2 = CS_Battle_Win`, `@4448 Temp_struct_variable_2 = empty CBS_ScriptArgs`
   (Tags/Ints/Bools maps all empty) → `@4546 RunScriptAsync(EX_SwitchValue(false→CS_Battle_Win, true→CS_EVENT_010_00), args)`
   → `@4631 IsValid` → binds `OnStarted/OnCompleted/OnAborted/OnFailed` (`@4670/@4734/@4798/@4862`, handlers are
   2-statement no-ops (store payload local then `PopExecutionFlow`) at `@4239/@4259/@4279/@4299`) → `@4926 Activate` → `@4962 PopExecutionFlow`.
   `@4962` ends the Bust call: **`@4963` is not a fall-through of Bust**; `WB_CoinFlip` is reached only through
   `Start CoinFlip` (`push 7170` / `jump 4963`).
3. **Coin flip widget/result** — `OnPressed_Event @7235`: `WB_CoinFlip.RemoveFromParent`, set `WB CoinFlip=None`,
   `localcall Result @7282`, pop `@7296`. `Result @7155` → `@6914 push 6959` → `@6919 RandomBool`
   → `@6939 set CoinFlip Result` → `@6958 pop` → `@6959 Create WB_CoinFlipResult_C` → `@7012 SetBoolPropertyByName IsFront=<CoinFlip Result>`
   → `@7053 AddToPlayerScreen` → `@7100 Delay(2 s) resume@15` (pop `@7154`).
   Resume `@15`: `@15 RemoveFromParent(WB_CoinFlipResult)` → `@51 JumpIfNot CoinFlip Result → 830`.
   - `CoinFlip Result == false` → `@830 localcall Bust` (item 2) → `@844 PopExecutionFlow`.
   - `CoinFlip Result == true` → `@65 GetWorldSubsystem BCS_MainGameSubsystem` → `@95 Shuffle(false)`
     → `@150` loop header (`Array_Length @226`, `Less_IntInt @329`, exit `@367 ifnot -> 845`) → `@408 push 1293`
     → cast `BP_Glass @718` → `@793 objcall Restart` → `@829 pop` → `@1293` increment / loop back `@150`
     → `@845 GetWorldSubsystem BCS_GlobalAbilitySystem`
     → `@875 SendGameplayEventToAll Bacchus.Event.Turn.End` → `@1068 GetAbilitySystemComponentFromActorInfo`
     → `@1088 GiveAbilityAndActivateOnceWithEventData GA_MainGameState_ChoiseSkillItem_C` → `@1278 vcall K2_EndAbility`.
4. **Reward selection subgraph (external entry points)** — `Start Select Reward Item @7302` and `Wait Item Select @8344`
   have **no internal caller** (`local_functions_never_called_internally`) and no external package reference was found by
   the 3672-package NameMap/ImportMap/Export scan (only BustBartender itself matched); the names are also absent from the exe.
   `Start Select Reward Item @7302` pushes `5574`, `7322`, `7332`, jumps `6375`; `@6375 push 6395` → `@6380 vcall Add SpecialItems`
   (same-class non-ubergraph stub: body is `EX_Return` only) → `@6395 Item Location = ...` → `@6648 jump 3179`:
   `@3328 BeginDeferredActorSpawnFromClass BP_SkillItem_C` → `@3372 SetBoolPropertyByName IsReady=true`
   → `@3405 Array_Get RewardSkillItemDatas[0]` → `@3460 SetObjectPropertyByName SkillItemData`
   → `@3650 FinishSpawningActor` → `@3690 Array_Add Reward Skill Item Actors` → `@3758 BCS_AbilityTask_TimelineFloat:TimelineFloat(CurveFloat_WinItemDrop)`
   → `@3827/@3891 bind OnTimelineUpdate/OnTimelineFinished` (bodies `@4207`/`@3988`: `K2_SetActorLocation`)
   → `@3955 ReadyForActivation` → `@3987 pop`. Waits: `WaitGameplayEvent SkillItem.Selected @7332`
   (binds `EventReceived_344672E54150CD98197E418DAF8970EC @5625`), `SkillItem.Hovered @6188`
   (binds `EventReceived_334C80334531415DF37D4E8B059837AB @2621`, creates `WB_MainGame_SelectSkillItem_Hover_C @2438`),
   `SkillItem.UnHovered @2840`; `Wait Item Select @8344` jumps into `@7332`; `Wait Check Unhover @8349`,
   `Restart Check Unhover @8354`, `After Reject @8359` (jumps `@6077`) are local helpers.
   `EventReceived_344… @5625`: cast payload to `BP_SkillItem_C` → set `Selected SkillItem` → `@5755 JumpIfNot bIsSpecial → 5828`.
   - `bIsSpecial == true` → `@5813 localcall Choise Get Special Item` → `WB_Choise_C @7795` (SetText ×2, `SetBoolPropertyByName`,
     AddToPlayerScreen, binds `OnPressedRight_Event @8172` / `OnPressedLeft_Event @8247`, localcall `Wait Check Unhover @8157`).
   - `bIsSpecial == false` → `@5828 localcall PopCoin`.
5. **PopCoin coin award chain** (`PopCoin @8364`) — `@8375 GetAllWidgetsOfClass WB_MainGame_C` loop → `@8482 objcall Pop Coin UI`
   → `@8518 Delay(0.5 s) resume@1536` → `@1536 GetGameInstanceSubsystem BCS_PlayerProgressSubsystem` + `GetWorldSubsystem BCS_MainGameSubsystem`
   → `@1596 CalcVictoryCoinReward` → `@1646 AddCoin` → `@1687 Delay(3 s) resume@1367` (pop `@1741`)
   → resume `@1367` loop `GetAllWidgetsOfClass WB_MainGame_C` → `@1485 objcall Out Coin UI` → `@1521 localcall OnPressedAccept`.
   `OnPressedAccept @6828`: `push 6077` → `IsValid(WB Select)` / `RemoveFromParent` → pop → `@6077 push 5843` / jump `6062`
   → `@5895 StartCameraFade` → `@5982 Delay(2 s) resume@1742` → resume `@1742` loop `@1793-@2093` destroy
   `Reward Skill Item Actors` → `@2272 StartCameraFade` → `@2359/2389 BCS_SearchModeSubsystem::Start(true,false)`
   → `@2423 vcall K2_EndAbility`.
6. **Other entry points** — `Choise Get Special Item @7795`, `OnPressedRight_Event @8172`, `OnPressedLeft_Event @8247`,
   `After Reject @8359`, `OnPressedAccept @6828`, `OnSelectGoOutBar @7519` / `OnSelectDrinkCoutinue @7657`
   (create `WB_Ending_Kari_C`, `SetIntPropertyByName`, AddToPlayerScreen), `EventReceived_D20F… @6796`.
   `AddRewardByRandom` is a 4-statement non-ubergraph function (`Array_Random(RewardSkillItemOptions)` → `Array_Add RewardSkillItemDatas`),
   not called from the ubergraph.
7. **BP_ChobiCommand_AddCoinBattleWin** (`Execute @182`): `@203 WB_MainGame_C` → `@310 objcall Pop Coin UI`
   → `@346 Delay(0.5 s) resume@26` → `@56 CalcVictoryCoinReward` → `@136 AddCoin` (matches agent-49's decoded
   `CS_Battle_Win` order position 26 / `CS_EVENT_010_00` position 8).

## Unresolved / BLOCKED (not PASS)

- Whether the original awards victory coin once or twice (script `AddCoinBattleWin` inside `CS_Battle_Win`/`CS_EVENT_010_00`
  plus the `PopCoin` `CalcVictoryCoinReward`→`AddCoin` continuation) is **not** decided by this static CFG; it needs an
  original-game runtime capture (`B_RUNTIME_CAPTURE` / double-award question remains BLOCKED).
- Whether `Start Select Reward Item` / `Wait Item Select` (and thus the `WB_SkillItem` spawn / `CurveFloat_WinItemDrop`
  timeline / `PopCoin` chain) are invoked at runtime by a mechanism not visible in package NameMaps or the exe
  (e.g. a dynamic/native dispatch outside these artifacts) is **unresolved**; no static caller was found.
- No PS4 hardware or live original-game capture was used. Nothing here is a console PASS.

## Round 3 (2027-01-01) - owner-head verification (`944774aa`/`f6a226f7`), preview merge `016debea`, static integration audit

Derived verification artifacts only (no original game bytes). Host: Windows RDP a46, g++ 14.2.0 (C:/mingw64),
CMake + Ninja Release, `DG_BUILD_TESTS=ON`. Owner head `agent-20/fix12` `f6a226f7` (merged a6 retry-save state
machine on top of `944774aa` fix12c merge). Preview branch `a46/preview-fix12` `016debea` = `f6a226f7` +
`78cc11b1` (fix12d) + `60d3b6b2` (a28), resolving the single `tests/event_runtime/test_event_router.cpp`
conflict by keeping both test blocks. See the round-3 section of `reports/helpers/fix12-agent-46.md` for
defects D1-D7, the merge matrix and BLOCKED items.

| file | bytes | sha256 |
|---|---:|---|
| `round3_fix12d_exe_audit.json` | 14404 | `7340231d32b21ea9c679fb7884c82fd0bcd25a3bdf9563e6a01c3b78caad85aa` |
| `round3_fresh_r15_preview_016debea.txt` | 38182 | `ddcb2a0793dbd40fa968bc49497b86cceb58215e9d44d0618be978d17db7a5e8` |
| `round3_integration_audit_a17.json` | 6580 | `6f8967845eb5659d0a756c5a9f919453568ea472fb796236eaba0c4732703eab` |
| `round3_integration_audit_a28.json` | 6579 | `edca40f6a2f5076ccf48602dc65a5f9367a352a0b61ea075b7ac8b32d6744898` |
| `round3_integration_audit_a34.json` | 6183 | `8e2c19ba934b798ff033f6813d9435355129e69a9c28b41021ebfb05c6d769d8` |
| `round3_integration_audit_fix12d.json` | 6589 | `59a60333fc55bead0c2adc91707473b76da9f8c0c236d19f1adc072eb181057c` |
| `round3_integration_audit_preview_016debea.json` | 6545 | `6ec0cc938fc5b7ae4dcd0aca46d49573e76c3d8563c80f5b956baf695a9abd92` |
| `round3_integration_audit_preview_fresh.json` | 6540 | `cd159019c8a3c6e1f19e725cfadaf3570a7774b5d27964544f55e5e1a3eaff9b` |
| `round3_merge_tree_conflicts.json` | 12963 | `de1fcd1432657e59cf11195021cfde86e0a17f381bd2b980137c3f327a56252c` |
| `round3_owner_f6a226f7_verification.txt` | 10279 | `f69f22e21637da149be1e8601850253d17c5585556b42c4448b759c8bd1d5f68` |
| `round3_pin_audit_owner_f6a226f7.json` | 20561 | `3fde8a99d099c3fef317ac54c3c572e59bc9a4c048406e2c0fbbcf28a4caad8d` |
| `round3_pin_audit_preview_016debea.json` | 20561 | `b914f7bb38f2336aeeb15e0a1adfeda92b8e0fd8a2b5af2e1d523488c89e7d5d` |
| `round3_preview_016debea_verification.txt` | 9694 | `4f700f15fb13cb9d9342afc069c1af897065c8ee4f16c406e03af8d723e3dd71` |

Tool and test (on `agent-46/help-fix12`):
- `tools/parity/fix12_agent46_integration_audit.py` 17548 B sha256 `fd8771f6fedc3504febf9133bddb94b3b818fea463e3af171aa7bdaa2cd1831c`
- `tests/parity/test_fix12_agent46_integration_audit.py` 10224 B sha256 `4b51d5d6b7a4011a70231c7ada1f2c5c2db9e82158daea8356430d2a682f9d7e`
