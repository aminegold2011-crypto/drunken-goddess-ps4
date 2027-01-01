# fix12 / agent-46 (round 2) - original-Kismet flow for GA_MainGameState_BustBoth (T27 / F1)

Derived evidence only. No original game files (`.exe`, `.uasset`, `.pak`, `.ucas/.utoc`,
raw media) are committed. Everything here is produced by `tools/gameplay/state_probe`
(CUE4Parse 1.2.2.202612, `GAME_UE5_8`, mappings generated from the shipping executable)
and the deterministic digest script `tools/parity/fix12_agent46_bust_both_flow.py`.

## Provenance

- Original shipping executable (read-only cache
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`),
  151,393,064 bytes, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Original cooked packages read from
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks`
  (provider default of `tools/gameplay/state_probe`;
  `PUKEY_GODDESS_SHOT_TRICK-Windows.{pak,ucas,utoc}`, `global.{ucas,utoc}`).
- `state_probe_bust_both.json` schema `dgps4.state_probe/1`; requested/loaded/failed = 1/1/0;
  `mappings.source=generated_from_shipping_executable`,
  `usmap_sha256=d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`.
  Asset: `/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset`
  (39 names, 24 imports, 8 exports, 6 functions, 0 widgets); committed probe is the
  LF-normalized copy (27,898 B, sha256 `8072d2cdfa8dd15b1189ec1d1ce14fcc6de3a39800968a3033a37587856491b1`).
- `cs_battle_draw` section: read from the committed decoded script inventory
  `analysis/gameplay/event_scripts_decoded.json` (`/Game/Bacchus/EventScript/Battle/CS_Battle_Draw`,
  root export 63, package size 10,589 B, package sha256
  `35e37580561bf939bfc621153bd3c931e19709f97e1c36cadd2fa4325d0c1294`):
  48 top-level commands, export 26 `BP_ChobiCommand_AddCoinBattleWin_C_1` at order 26,
  export 27 `BP_ChobiCommand_HideCoinUI_C_1` at order 30, export 18
  `BCS_ChobiCommand_RestartMainGame_1` at order 45.
- Reproduce:

```powershell
# from the repo root:
dotnet run --project tools\gameplay\state_probe -c Release -- `
  --out C:\dgps4-a46\work\a46_r2\state_probe_bust_both_raw.json `
  --assets "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset"
# the Windows CRLF output was LF-normalized into
# reports\evidence\fix12\agent-46\state_probe_bust_both.json (27,898 B)
python tools\parity\fix12_agent46_bust_both_flow.py `
  --probe reports\evidence\fix12\agent-46\state_probe_bust_both.json `
  --out C:\dgps4-a46\work\a46_r2\bust_both_flow_digest.json `
  --md C:\dgps4-a46\work\a46_r2\bust_both_flow_digest.md
```

The tool hashes the probe after CRLF->LF normalization (`probe_sha256`) and also
records the raw byte hash (`probe_sha256_raw`); for the committed LF probe both are
`8072d2cdfa8dd15b1189ec1d1ce14fcc6de3a39800968a3033a37587856491b1`.

## Result (`bust_both_flow_digest.json` / `.md`, 42/42 invariants pass)

`ExecuteUbergraph_GA_MainGameState_BustBoth` has 28 statements, return sentinel @609,
`K2_EndAbility` @10. Function entries: OnFailed @508, OnAborted @532, OnCompleted @556,
OnStarted @580, K2_ActivateAbility @604.

`K2_ActivateAbility` @604 jumps to @29 and runs:

1. @29 `EX_Let` `Temp_struct_Variable` = `CBS_ScriptArgs` with three empty maps
   (Tags/Ints/Bools) - empty script args.
2. @127 `EX_LetObj` `CallFunc_RunScriptAsync_ReturnValue` =
   `RunScriptAsync(self, CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw', Temp_struct_Variable)`
   (the only object constant in the whole asset).
3. @168 `IsValid` on the RunScriptAsync return; @197 `JumpIfNot` -> @609 (return)
   when invalid, so bindings/Activate only happen for a valid async action.
4. Bind/add delegate pairs (all on the RunScriptAsync return value):
   - bind @211 -> OnStarted @234;
   - bind @275 -> OnCompleted @298;
   - bind @339 -> OnAborted @362;
   - bind @403 -> OnFailed @426.
5. @467 `Activate` on the RunScriptAsync return; @503 `Jump` -> @609 return.

Callback bodies (entry -> jump target):

| callback | entry | body | jump | target |
|---|---:|---|---:|---|
| OnStarted | @580 | @580 `LetObj`, @599 `Jump` | 609 | `EX_Return` (no `K2_EndAbility`) |
| OnCompleted | @556 | @556 `LetObj`, @575 `Jump` | 10 | `K2_EndAbility` @10 |
| OnAborted | @532 | @532 `LetObj`, @551 `Jump` | 10 | `K2_EndAbility` @10 |
| OnFailed | @508 | @508 `LetObj`, @527 `Jump` | 10 | `K2_EndAbility` @10 |

The ubergraph references no `MarkFamWon`, `WB_Ending_Kari`, `WB_GameOver`,
`CS_Battle_GameOver`, `CS_Battle_Win`, `CS_EVENT_*`, `TransitionToNextState` or
`KismetSystemLibrary:Delay`; native calls are only `RunScriptAsync` @127 and
`IsValid` @168; virtual calls are only `K2_EndAbility` @10 and `Activate` @467.

## CS_Battle_Draw (decoded top-level command sequence)

The result commands are unconditional sequential commands (the only branches are
cosmetic: `CBS_Command_Switch_1` @24 has two cases on
`BCS_ChobiCondition_FamTableLevel_0` (`Op=GreaterOrEqual`, `Value=2`) that only spawn
`BCS_ChobiCommand_SpawnEffect_0` fireflies, and `CBS_Command_Random_1` @37 selects one
of five `CBS_Command_Weight_*` that each hold only `BCS_ChobiCommand_Dialogue_0`):

| order | command | export | properties |
|---:|---|---:|---|
| 26 | `BP_ChobiCommand_AddCoinBattleWin_C_1` (`BP_ChobiCommand_AddCoinBattleWin_C`) | 26 | `[]` |
| 30 | `BP_ChobiCommand_HideCoinUI_C_1` (`BP_ChobiCommand_HideCoinUI_C`) | 27 | `[]` |
| 45 | `BCS_ChobiCommand_RestartMainGame_1` (`BCS_ChobiCommand_RestartMainGame`) | 18 | `[]` |

Order: AddCoinBattleWin -> Wait 2.0 s -> FadeOut_2 -> HideCoinUI -> ... ->
RestartMainGame -> Wait 0.5 s -> FadeIn_3. `CS_Battle_Draw` contains no
`HideOverkillBonus`, `ShowOverkillBonus`, `ShowLevelUp`, `StartSearchMode`,
`AddBattleXP`, GameOver or ending command.

## Conformance notes for the session port (fix12 F1)

- The original state only starts `CS_Battle_Draw` asynchronously, stores its four
  callbacks and ends the ability through `K2_EndAbility` on
  Completed/Aborted/Failed; the coin award and restart are commands *inside*
  `CS_Battle_Draw` (orders 26/30/45), not callback code.
- OnAborted/OnFailed only call `K2_EndAbility`: they must not run the remaining
  script commands. Routing an aborted/failed script to the full award + HideCoinUI +
  RestartMainGame + T27->Start continuation (current `agent-30`/`agent-50` host
  policy) is a divergence from the original callbacks; see the round-2 report.
- OnStarted stores `Instance` and returns without `K2_EndAbility`.
- `K2_ActivateAbility` returns early (@609) when `IsValid(RunScriptAsync)` is false.
