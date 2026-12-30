# p07 helper (agent-4) — result-screen Kismet bytecode, EventScript flow and native click/hand anchors

## Summary

This helper slice is additive static evidence for owner task `p07`
(scoring/difficulty/rank/result-screen logic). It delivers three verified
artifacts on branch `agent-4/help-p07`:

- `analysis/rev/p07_agent4_bp_flow.json` — decoded Kismet bytecode summaries for
  16 cooked Blueprint packages (7 detailed packages / 9 summary packages, 875
  detailed statements), produced by the committed CUE4Parse dumper
  `tools/rev/p07_agent4_bpdump/` and compaction script
  `tools/rev/p07_agent4_derive.py`.
- `analysis/rev/p07_agent4_event_flow.json` — reconstructed EventScript command
  trees for 24 result-relevant scripts from the 9 committed extracted JSON files
  (127 assets, 29 tracked result classes), independently re-derived byte-for-byte
  by `tools/rev/p07_agent4_probe.py`.
- `analysis/rev/p07_agent4_native_anchors.json` — 23 code anchors, 22
  `RUNTIME_FUNCTION` ranges (including the four chained pdata records of
  `StatusCheckButton_HandleClicked`), 106 direct `E8 rel32` call sites, 50
  landmark byte checks, 4 UTF-16 literals and 2 vtables. Verified against the
  original shipping exe with a stdlib-only PE reader.

This directly addresses the static side of owner blockers `B_BP_BYTECODE`
("Cross-check K2 bytecode") and `B_BUST_BRANCH` ("Decode
`GA_MainGameState_BustPlayer` @3285..@3921") and cross-checks the hand-check
anchor labels from `scoring_recovered.md` lines 357-359. **No live runtime
capture, RandomBool outcome correlation, or console/hardware PASS is claimed.**
The executable has no symbol table for these functions; native function names
are labels attached to verified byte-level anchors (see confidence notes).

## Findings

### 1. Result-command Blueprints (`B_BP_BYTECODE`)

Originals used: shipping exe SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 bytes, image base `0x140000000`, image size 155,049,984).
`BpDump` was rebuilt from the committed source and reproduced both raw dumps
byte-for-byte against the original runs (not committed): `bpdump_all.json`
1,894,321 bytes SHA-256
`ff59c8ed173ae984b1d30e56810325f94d9946655b8e67cb089e2a9a5d9f7e50`;
`dump_wbmaingame.json` 12,333 bytes SHA-256
`ee24efdb55f10eb27d4c206baffb95da4e287a36c88a7180d35227117bd8d5ae`.

`analysis/rev/p07_agent4_bp_flow.json` has 159,189 bytes, file SHA-256
`972b59687b199afeb4753823d01749ad6aec1bc710e9527eea1c15c1d3d69344`,
canonical `bp_data_sha256`
`70139fddc607ba70d7232bc7223aca8875294de1382bce648cdcc6d6bdff7fb0`.
Detailed packages contain statement index/byte-offset/op summaries; summary
packages retain export counts, struct superclass and function bytecode hashes.

Confirmed statement flow (statement index and Kismet byte offset):

- `BP_ChobiCommand_AddCoinBattleWin_C` (18 statements; `Execute` wrapper →
  ubergraph entry `@182`): `@182 CALL CBS_Command.Execute()`, `@192` clears
  `FoundWidgets`, `@203 GetAllWidgetsOfClass(..., WB_MainGame_C, True)`,
  `@255 Array_Get[0]`, `@310 CALL Pop Coin UI()`, `@346 Delay(0.5,
  SkipOffset=26)`, `@400 PopFlow`, `@401 Return`, `@403 END`. The reward arm
  (`@15 FinishExecute`, `@25 PopFlow`) obtains `BCS_MainGameSubsystem` at `@26`,
  calls `CalcVictoryCoinReward()` at `@56`, obtains
  `BCS_PlayerProgressSubsystem` at `@106`, calls `AddCoin(ReturnValue)` at
  `@136`, then `@177 Jump @15`. This is the exact link between a victory and
  the native `CalcVictoryCoinReward` / `AddCoinHelper` anchors.
- `BP_ChobiCommand_HideCoinUI_C` (17 statements; `Execute` → `@279`):
  `@279 Jump @264`, `@264 CALL CBS_Command.Execute()`, `@274 Jump @25`,
  `@25` clears `FoundWidgets`, `@36 GetAllWidgetsOfClass(..., WB_MainGame_C,
  True)`, `@88 Array_IsNotEmpty`, `@139 JumpIfNot @249`, `@153 Array_Get[0]`,
  `@208 CALL Out Coin UI()`, `@249 CALL CBS_Command.FinishExecute()`,
  `@284 Return`, `@286 END`.
- `WB_MainGame_C` (6 functions, 12 ubergraph statements; separate dump): wrapper
  entries `Out Coin UI` `@15`, `Pop Coin UI` `@60`, `Construct` `@52`,
  `PreConstruct` `@54`, `Initialize` `@55`; `@0 PushFlow @97`, `@5
  ComputedJump(EntryPoint)`, `@15 CTX[WB_Coin]: CALL End()`, `@60
  CTX[WB_Coin]: CALL Start()`, `@97 Return`, `@99 END`.
- `GA_MainGameState_GameOver_C` (6 functions, 32 ubergraph statements;
  `K2_ActivateAbility` entry `@775`): `@108 RunScriptAsync CS_Battle_GameOver`,
  four bound delegates, `@448 Activate`, `@508 Create WB_GameOver_C`, `@561
  CALL SetupChallengeGameOver()`, `@603 bPlayFadeIn = False`, `@636
  AddToPlayerScreen(0)`, end `@780/@782`.
- `WB_GameOver_C` (15 functions, 149 ubergraph statements, 11 wrapper entries):
  superclass `BCS_GrowthScreenWidget`. `@15 Delay(0.2)`, `@70 Show Choise UI()`;
  `@846 WB_GameOver_Gauge.Start Update()`, binds `On Finish Update` `@905` and
  `On LevelUp` `@969`; `Init` calls `Gauge.Init(GetTotalXP(),
  GetPlayerLevel())`; `SkipGrowth` calls `Gauge.SkipToEnd()` then disables skip.
  Retry uses `GetRetryOpenLevelOptions()` `@1466` and
  `OpenLevelBySoftObjectPtr(/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame)`
  `@1494`; title uses `OpenLevelBySoftObjectPtr(/Game/Bacchus/Maps/Boot.Boot,
  From=Menu?)` `@1594`; `@1650 IsLevelUpOnly()`, `@1710 WB Choise.Fade Out()`,
  `@2771 Create WB_Choise_C`, title text `SYS_05BTN_END_000` `@2824`, right
  text `ResolveRetryButtonText(SYS_05BTN_TTL_000)` `@3017/@3054`, `UseMoney =
  False` `@3095`, bind Title/Retry `@3147/@3211`, `AddToPlayerScreen(0)` `@3275`.
  The `Add Status Up Item` entry (`@3323`) looks up `StatsUpWidgetMap`, calls
  `Update(Old Value, New Value)` when present, otherwise creates
  `WB_GameOver_StatusUp_C` `@3595`, sets `Category Text`/`Old Value`/`New Value`
  (`@3685/@3726/@3767`), adds it to `VerticalBox_StatusUpRoot` `@3808`, and
  caches it in `StatsUpWidgetMap` `@3896`. `Get Display Growth Name` uses
  `SYS_05BTN_MNU_020` (AddPlayerLimit) and `SYS_05BTN_MNU_022`
  (AddInitialActiveTrickCount).
- `WB_Choise_C` (34 functions, 214 ubergraph statements; superclass
  `BCS_HandChoiceWidget`): `@5050 UseMoney = False`; `GetCoin()` is checked
  against `UseMoneyCount` at `@2279`/`@2329` and against `UseMoneyCountRight`
  at `@2735`/`@2785`; no `AddCoin`, `SubCoin`, `SetCoin` or `SpendCoin` call
  exists in any `WB_Choise` function. Selection callbacks invoke
  `OnChoiceSelected__DelegateSignature` with `IntConst(1)` at `@5066` and
  `IntConst(2)` at `@5091`. This confirms the owner's "coin gating only, no
  deduction" statement in bytecode.
- Native-superclass stubs: `WB_OverkillBonus_C` superclass
  `BCS_OverkillBonusWidget` (0 BP functions), `WB_ChoiseSimple_C` superclass
  `BCS_ChoiceListWidget` (0 BP functions), `WB_MainGame_HandCheckButton_C`
  superclass `BCS_StatusCheckButton` (0 BP functions), so their behavior lives
  in the native anchors below. Summary counts: `WB_GameOver_Gauge` ubergraph 134
  expressions (not detailed), `WB_GameOver_StatusUp` 30 expressions;
  `GA_MainGameState_BustBoth` 6 functions, `GA_MainGameState_BustBartender` 29
  functions (not detailed).

### 2. Event-script result flow

`analysis/rev/p07_agent4_event_flow.json` has 303,205 bytes, file SHA-256
`c0363c18ebdacc3cc71bf29cec7bfe4a5eb365feeaa7ccb2c8b2eccd40622e35`,
canonical `event_data_sha256`
`b007ff9d3b27e6217b02c1693d4532137df67f2930beff398ff198c53aa55424`.
Sources: 9 committed files under
`analysis/gameplay/extracted/event_scripts/` (battle, comic, event, fam_anim,
menu, script_assets, search, title, trick), 127 assets, 24 detail scripts, 29
tracked result classes. Re-deriving from those 9 files reproduces the artifact
object and canonical hash exactly.

Confirmed top-level command index (0-based into `commands`):

- `CS_Battle_Win` (103): `top[25]` is a `CBS_Command_If` whose condition
  includes `BCS_ChobiCondition_FamOverkill`; its `then` sequence is
  `BCS_ChobiCommand_TiltBoard` then `BCS_ChobiCommand_ShowOverkillBonus` with
  `DA_LocalizeTextData_UI:SYS_05BTN_ING_070`. `top[26]`
  `BP_ChobiCommand_AddCoinBattleWin_C`, `top[53]`
  `BP_ChobiCommand_HideCoinUI_C`, `top[54]`
  `BCS_ChobiCommand_HideOverkillBonus`, `top[60]`
  `BCS_ChobiCommand_ShowLevelUp`. Script references include
  `CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_110_00`, `CS_EVENT_080_00`,
  `CS_EVENT_230_00`, `CS_EVENT_GoddessFragment_00`.
- `CS_Battle_Draw` (48): `top[26] BP_ChobiCommand_AddCoinBattleWin_C`,
  `top[30] BP_ChobiCommand_HideCoinUI_C`; `BCS_ChobiCommand_RestartMainGame`
  appears only in this script.
- `CS_Battle_Lose` (19): no `AddCoinBattleWin`, `HideCoinUI`,
  `ShowGrowthScreen`, `ShowGrowthScreenLeftOnly`, `ShowOverkillBonus` or
  `ShowLevelUp` command anywhere in its tree (owner's "no result commands"
  confirmed).
- `CS_Battle_GameOver` (19): `top[7] BCS_ChobiCommand_ShowEnding` with
  `Image.Path.asset = T_ENDING_000` and `Heading.key = END_HEADING_BAD`.
- `CS_EVENT_010_00` (57): `top[7]` is an `If` whose `then` contains
  `ShowOverkillBonus` (`SYS_05BTN_ING_070`); `top[8]
  BP_ChobiCommand_AddCoinBattleWin_C`, `top[20]` and `top[41]`
  `BP_ChobiCommand_HideCoinUI_C`, `top[21]`
  `BCS_ChobiCommand_HideOverkillBonus`, `top[44]
  BCS_ChobiCommand_ShowLevelUp`.
- `CS_EVENT_110_00` (79): `top[39] ShowOverkillBonus` with
  `SYS_05BTN_ING_070`, `top[40] BP_ChobiCommand_AddCoinBattleWin_C`.
- `CS_EVENT_100_00` (41): `top[40] BCS_ChobiCommand_ShowGrowthScreen` with
  `RetryText.key = SYS_05BTN_END_020`.
- `CS_EVENT_CHALLENGE_100_00` (75): `top[74]
  BCS_ChobiCommand_ShowGrowthScreenLeftOnly` (empty props);
  `CS_EVENT_END10_00` (106): `top[105]` same command.
- `CS_EVENT_END02_00` (153 top commands, 33 statements after traversal):
  references `CS_EVENT_END03_00` and contains one `ShowGrowthScreen` with
  `SYS_05BTN_END_020`.

Tracked result-command usage in the 24 detail scripts:
`BP_ChobiCommand_AddCoinBattleWin_C` 4 invocations in `CS_Battle_Draw`,
`CS_Battle_Win`, `CS_EVENT_010_00`, `CS_EVENT_110_00`;
`BP_ChobiCommand_HideCoinUI_C` 6 invocations across 5 scripts (the two in
`CS_EVENT_010_00` plus Draw, Win, `CS_Search_GetKey_Gold`,
`CS_Search_GetKey_Silver`); `ShowGrowthScreen` 8 scripts;
`ShowGrowthScreenLeftOnly` 2 scripts; `ShowLevelUp` 3 scripts.

### 3. `GA_MainGameState_BustPlayer` RandomBool / LP branch (`B_BUST_BRANCH`)

`GA_MainGameState_BustPlayer_C` has 17 functions, a 162-statement ubergraph
spanning byte offsets 0..4121, and 16 wrapper entries. Every wrapper calls
`ExecuteUbergraph_GA_MainGameState_BustPlayer(IntConst(entry))`. Key entries:
`K2_ActivateAbility=863`, `OnPressed_Event=2078`, `Start CoinFlip=3275`,
`Result=3628`, `Bust=3704`, `OnFinish_37D1A22146FBFCF2625FB7B1BE50022B=4114`.

- `K2_ActivateAbility` (`@863`): compares `LP == 0` at `@943`/`@977`. LP==0
  branch runs `CS_EVENT_020_00` (`@1089 RunScriptAsync`, `@1425 Activate`).
  LP!=0 branch creates `RemainLife=LP` (`@1462..@1579`) and runs
  `CS_Battle_Lose` (`@1615`), then `K2_EndAbility` `@1988`.
- `Start CoinFlip` (`@3275`) pushes flow `@3325`; `@3285` statement 115 calls
  `KismetMathLibrary.RandomBool()`; `@3305` statement 116 writes instance
  variable `CoinFlip Result`; statement 118 `@3325` creates
  `WB_CoinFlipResult_C`; statement 119 `@3378`
  `SetBoolPropertyByName(..., NameConst(IsFront), CoinFlip Result)`;
  `@3419 AddToPlayerScreen(0)`; `@3466 WaitDelay(2.0)`; `@3531` binds
  `OnFinish_37D1A22146FBFCF2625FB7B1BE50022B`; `@3595 ReadyForActivation`.
  `Result` (`@3628`) flows through `@3673` and `@3699 Jump @3280`.
- `Bust` (`@3704`): gets `LP` (`@3734`), computes `LP == 0` (`@3784`),
  `@3818 JumpIfNot @3837`; when LP==0 falls through to `@3832 Jump @567`;
  when LP!=0 jumps to `@3837 BCS_SearchModeSubsystem.Start(False, False)`
  (`@3867`) then `@3901 Jump @1988`.
- The RandomBool outcome consumer block is `@3906`:
  `@3906 EX_LocalVirtualFunction "Bust"` (summary `CALL Bust()`), `@3920
  PopFlow`, `@3921 EX_JumpIfNot CodeOffset=3906` whose `BooleanExpression` is
  the instance variable `CoinFlip Result` (summarized as `JumpIfNot @3906 if
  !(CoinFlip Result)`). If `CoinFlip Result` is false, control jumps to `@3906`;
  if true it falls through to `@3935` (get main-game subsystem), `@3965
  GlassPlacementHandler.Shuffle(False)`, loop counters `@4020`/`@4043`, `@4066
  Jump @2610` (glass restart loop), `@4071 RemoveFromParent()` on the created
  `WB_CoinFlipResult_C`, `@4107 Jump @3921`. `@4112/@4113 PopFlow`, `@4114
  Jump @4071`, `@4119 Return(Nothing)`, `@4121 END`.

This statically resolves the branch structure for `@3285..@3921`. It does not
yet establish which in-game event triggers `Bust` or correlate a live
RandomBool draw with the observed coin-flip/LP/search transition; that remains
a runtime probe (owner blocker `B_BUST_BRANCH` runtime half).

### 4. StatusCheckButton native anchors and vtables

`analysis/rev/p07_agent4_native_anchors.json` has 21,539 bytes, file SHA-256
`86a1e8e5a7465d0c32b08c6926b37c434eae17ffcab7f4c1a9fe2ebfa3acf1f3`.
Verified totals: 23 functions, 19 pdata-backed functions with 22 exception
ranges, 4 explicit non-pdata functions (`GrowthScreenWidget_parent_slot_2e8`
3 B, `GrowthScreenWidget_SetIsLevelUpOnly` 7 B, `IsLevelUpOnly_exec` 32 B,
`SetCoin_wrapper` 16 B), 106 direct call sites, 50 landmark byte checks, 4
UTF-16 string literals, 2 vtables, 458,625 exception directory entries. The
original exe matched SHA-256 and size above.

- `StatusCheckButton_HandleClicked` `0x144e88f00`, 167 bytes, code SHA-256
  `1a504409ed14a9b00eb9b72997ac90b41e9fe0c611f596fab3d99626b071cb6e`.
  Four `RUNTIME_FUNCTION` records: `0x144e88f00-0x144e88f21` (flags 0),
  `0x144e88f21-0x144e88f7c`, `0x144e88f7c-0x144e88fa1`,
  `0x144e88fa1-0x144e88fa7` (each flags 4 = `UNW_FLAG_CHAININFO`; all chain to
  parent `0x144e88f00..0x144e88f21`, unwind RVA `0x8175954`). Calls virtual
  slot `[rax+0x170]` at `0x144e88f0c` and `0x144e88f26`; calls `0x144dc3f20`
  once at `0x144e88f2f`; landmark at `0x144e88f3c` bytes
  `80 bb 38 03 00 00 03` (`cmp byte [rbx+0x338], 3`) loads `[rbx+0x340]` and
  branches. Phase==3 path calls `0x144e8d6a0` at `0x144e88f6c`; else path calls
  `0x144e8e1b0` at `0x144e88f97`. Conditional calls to `0x14141a2a0` are at
  `0x144e88f5f` and `0x144e88f8a`.
- `StatusCheckButton_OpenHandCheck` `0x144e8d6a0`, 273 bytes, single range,
  code SHA-256
  `3adc06db4cdcf8ab6f25d5f38530b44a51ec9fa695e01eb4d376c376b486760d`.
  Call sequence: `0x144e8a100` (`0x144e8d6b8`), `0x142f07690` (`d6dd`),
  `0x142faec90` (`d6f1`), `0x144e8bac0` (`d70f` and `d741`), `0x144e8d0c0`
  (`d729`), `0x144e8c8f0` (`d735`), `0x144e50cd0` (`d74e`), `0x144e8bbe0`
  (`d75a`), `0x14141a2a0` (`d77a`), and `0x144e8d7c0` (`d78a`). Landmark
  `0x144e8d71d` bytes `80 b8 f0 05 00 00 00` guards `byte [rax+0x5f0] == 0`;
  landmark `0x144e8d77f` bytes `41 b0 03` loads `r8b = 3` immediately before
  the call at `d78a`.
- `StatusCheckButton_OpenStatusCheck` `0x144e8e1b0`, 129 bytes, code SHA-256
  `feea5ac13fb4298c3784efc36d4d6c96d9411576dd307f7afcbdb6c0127a4ba9`.
  Calls `0x144e8a100` (`e1c8`), `0x144e8b5c0` (`e1d7`), `0x14141a2a0`
  (`e1f9`) and `0x144e8d7c0` (`e20a`); landmark `0x144e8e1d2` bytes `b2 01`
  (`mov dl,1`).
- `StatusCheckButton_IsHandCheckAvailable` `0x144e8d380`, 116 bytes, code
  SHA-256
  `711b90c170ff119e76917387d773ccca9b004784b1c1a5471aba9ada25966314`.
  Calls `0x142f07690` (`d399`), `0x142faec90` (`d3a9`), `0x144e8bac0`
  (`d3bf`), `0x144e8d0c0` (`d3d5`); landmark `0x144e8d3da` bytes `34 01`
  (`xor al,1`) immediately after the last call.
- Vtables: `BCS_GrowthScreenWidget` at `0x14788a288`, slot `+0x2e8` =
  `0x144479830` (`GrowthScreenWidget_parent_slot_2e8`, 3-byte explicit
  non-pdata anchor); `BCS_ChobiCommand_ShowGrowthScreenLeftOnly` at
  `0x14788a5c8`, slot `+0x2e8` = `0x144d872c0`
  (`ShowGrowthScreenLeftOnly_vfunc`, 38 bytes). Both vtables share the 93-slot
  prefix SHA-256
  `67a49139bd5fe1728f1b29cc8575e9e11267a9137ca0522ae8b22062bb014280`
  and slot `+0x2f0` = 0.

Confidence: byte addresses, sizes, hashes, ranges, call targets, landmark bytes
and vtable slots are **confirmed measurements** of the shipping exe. The
`StatusCheckButton_*` names are **owner-document labels** (`scoring_recovered.md`
lines 357-359), not exe symbols; their identity is supported by the call graph
(`HandleClicked` -> `OpenHandCheck`/`OpenStatusCheck`, all documented on the
same owner lines), the checked `+0x338 == 3` branch byte, and the
`WB_MainGame_HandCheckButton_C` superclass `BCS_StatusCheckButton` in cooked
data. The exact in-game meaning of each intermediate guard call remains to be
runtime-verified.

## Changes

All files are new helper-owned files on `agent-4/help-p07`; no owner, harness or
other-agent file is modified, and no original game files/raw dumps are
committed.

- `tools/rev/p07_agent4_bpdump/{BpDump.csproj,Program.cs,README.md,.gitignore}`
  — CUE4Parse 1.2.2.202612 `.NET 10` raw bytecode dumper and exact reproduction
  commands/hashes.
- `tools/rev/p07_agent4_derive.py` — deterministic compaction of raw BpDump
  output and EventScript JSON into the two flow artifacts (CLI supports
  `--raw-bp-dir`, `--event-dir`, `--out-dir`, `--event-only`).
- `tools/rev/p07_agent4_probe.py` — stdlib-only verifier: independent exact
  EventScript re-derivation, BP hash/statement assertions, optional raw dump
  hash checks, manual PE32+ parsing and exception/unwind checks for 23 native
  anchors and 2 vtables, `--skip-exe`, `--out`, `--self-test`.
- `tools/rev/.gitignore` — ignores local `__pycache__`/`*.pyc`.
- `tests/rev/test_p07_agent4.py` — 18 stdlib `unittest` tests (no pytest
  dependency), with exe/raw-dump tests skipped when local originals are absent.
- `analysis/rev/p07_agent4_bp_flow.json`,
  `analysis/rev/p07_agent4_event_flow.json`,
  `analysis/rev/p07_agent4_native_anchors.json`,
  `analysis/rev/p07_agent4_verify.json` — compact artifacts and exe-checked
  verification summary (1,553 bytes, SHA-256
  `3d9fdd60934e7253876caf51a5c2c5a92d36ce5786c5c4919dcf4d15d4cc9d07`).
- `reports/helpers/p07-agent-4.md` — this report.

## Verification

Commands run from `C:\dgps4-a4\repo` on 2026-12-30 (Python 3.12, .NET SDK
11.0.101, CUE4Parse 1.2.2.202612; `pytest` is not installed, so all tests use
stdlib `unittest`):

```powershell
dotnet run --project tools\rev\p07_agent4_bpdump -c Release -- --paks "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" --filter "GA_MainGameState_BustPlayer,GA_MainGameState_GameOver,GA_MainGameState_BustBoth,GA_MainGameState_BustBartender,BP_ChobiCommand_AddCoinBattleWin,BP_ChobiCommand_HideCoinUI,WB_GameOver,WB_Choise,WB_MainGame_HandCheckButton,WB_OverkillBonus" --out C:\dgps4-a4\work\p07\repro_bpdump_all.json
dotnet run --project tools\rev\p07_agent4_bpdump -c Release -- --filter "Art/UI/MainGame/WB_MainGame.uasset" --out C:\dgps4-a4\work\p07\repro_dump_wbmaingame.json
python tools\rev\p07_agent4_derive.py --raw-bp-dir C:\dgps4-a4\work\p07 --out-dir analysis\rev
python tools\rev\p07_agent4_probe.py --raw-dump-dir C:\dgps4-a4\work\p07 --out analysis\rev\p07_agent4_verify.json
python tests\rev\test_p07_agent4.py
```

Observed results:

- BpDump reproduction run 1: `[bpdump] keys=15 ok=15 err=0`; run 2:
  `[bpdump] keys=1 ok=1 err=0`. `Get-FileHash` for both reproduced dumps matched
  the original raw dump hashes exactly (values above), sizes 1,894,321 and
  12,333 bytes.
- Derive: `bp_flow counts={'packages': 16, 'detail_packages': 7,
  'summary_packages': 9, 'statements': 875}
  bp_data_sha256=70139fddc607ba70d7232bc7223aca8875294de1382bce648cdcc6d6bdff7fb0`;
  `event_flow counts={'source_files': 9, 'assets': 127, 'detail_scripts': 24,
  'result_classes': 29}
  event_data_sha256=b007ff9d3b27e6217b02c1693d4532137df67f2930beff398ff198c53aa55424`.
- Probe with original exe and raw dumps: `PASS event_flow_rederive ...`,
  `PASS bp_flow_artifact ...`, `PASS bp_raw_dumps ...`, `PASS native_anchors
  functions=23 pdata_functions=19 pdata_ranges=22 call_sites=106 landmarks=50
  strings=4 vtables=2 exception_entries=458625
  exe_sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`;
  `checks=4 failed=0 skipped=0 exe_checked=yes`.
- Probe with `--skip-exe`: `checks=3 failed=0 skipped=1 exe_checked=no`;
  probe `--self-test`: `SELF-TEST PASS` (canonical hash, rel32 decode,
  synthetic ScriptTree).
- Tests: `Ran 18 tests in 2.008s` — `OK`; all 18 passed on the host with the
  original exe and raw dumps present. Exe/raw-dump tests are decorated to skip
  when those local inputs are absent.
- Initial test authoring caught fixture/expectation mistakes (wrong synthetic
  `$ref` syntax in the probe self-test, exact-string expectations for two
  wrapped Kismet ops, and the no-raw-dump probe check count); all were
  corrected and the suite passed. The self-test fixture was corrected in
  `p07_agent4_probe.py`; no artifact data changed as a result.
- Committed verify artifact:
  `analysis/rev/p07_agent4_verify.json` regenerated by the exe+raw-dump probe
  command; final file 1,553 bytes, SHA-256
  `3d9fdd60934e7253876caf51a5c2c5a92d36ce5786c5c4919dcf4d15d4cc9d07`.
- No original game files or raw dumps were added to git; committed artifacts
  contain no `C:\`, `dgps4-a4`, `dgps4-cache`, `AppData`, `/tmp/` or `TEMP`
  host path strings (tested by `test_artifacts_contain_no_host_paths`).

Not run / not claimed: live UE5 breakpoint or debugger correlation of
`RandomBool` outcomes, live `WB_HandCheckButton` interaction, PS4 hardware or
console run, and any runtime validation of the result-screen flow. Those remain
owners/runtime-capture work.

## Handoff / Next steps

- The branch `agent-4/help-p07` is additive and ready for the integrator to
  merge/cherry-pick. No existing main-branch file is touched.
- For `B_BP_BYTECODE`, the owner can cite the exact statement offsets and
  canonical `bp_data_sha256` above; the static bytecode cross-check is covered
  by this slice. Raw BpDump output is intentionally not committed and can be
  regenerated with the exact commands in
  `tools/rev/p07_agent4_bpdump/README.md` when original paks are mounted.
- For `B_BUST_BRANCH`, the static `@3285..@3921` decode is delivered. Closing
  the runtime half needs a live breakpoint/hook or cooked runtime capture that
  logs `RandomBool` (`@3285`), `CoinFlip Result` (`@3305`), `IsFront` (`@3378`),
  and the branch taken at `@3921`, correlated with LP/`Start(False,False)`/
  search-mode transition. Suggested next probe: instrument or trace
  `GA_MainGameState_BustPlayer` on a live win/bust and record those five values
  per attempt.
- For hand-check behavior, the native byte anchors and branch targets are
  verified statically, but labels are owner-doc names and runtime behavior
  (phase `+0x338 == 3`, `OpenHandCheck` guards, `IsHandCheckAvailable` result)
  still needs live confirmation against `WB_MainGame_HandCheckButton_C`.
- For `B_SHOW_GROWTH_LEFT`, this slice confirms the vtable `+0x2e8` pointer at
  `0x14788a5c8` -> `0x144d872c0`; runtime execution of the left-only growth
  screen remains open owner/runtime work.
- Re-run verification after any future exe/artifact change:
  `python tools\rev\p07_agent4_probe.py --skip-exe` (artifact-only) or
  `python tools\rev\p07_agent4_probe.py` (with original exe), then
  `python tests\rev\test_p07_agent4.py`.
