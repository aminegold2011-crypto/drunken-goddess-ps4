# Original Kismet callback summary — BustBoth / BustBartender (fix12 helper agent-28)

All offsets below are bytecode offsets in the original shipping uasset
ubergraphs, read with the repo's `tools/gameplay/state_probe` (CUE4Parse
`1.2.2.202612`) against the local original cache. Only derived metadata is
recorded here; no original asset bytes are committed.

- Original executable:
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  - size `151393064` B
  - sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Assets probed (`a28_state_assets.txt`):
  - `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset`
  - `Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.uasset`
- Command:
  `dotnet run --project tools\gameplay\state_probe -c Release --no-build -- --out "$env:TEMP\opencode\a28_bust_probe.json" --assets "@$env:TEMP\opencode\a28_state_assets.txt"`
  - loaded 2 / requested 2, failed 0
  - probe JSON sha256 `8754a7e9012fe6b40cf592df92e971afd7b9c71e38cdd2e40416954d4e58935c` (267722 B)
- Machine-readable excerpt: `state_probe_callback_digest.json` in this folder.

## GA_MainGameState_BustBoth (8 exports, 6 functions, 28 ubergraph statements)

### Callback wiring (each callback is a stub)

| Callback | Function export | Function entry | Ubergraph statements | Effective action |
|---|---:|---:|---|---|
| `OnStarted_01403D9A…` | 6 | `@580` | `@580 EX_LetObj` store `Instance`; `@599 EX_Jump CodeOffset=609` | Store + jump to return `@609`; no continuation |
| `OnCompleted_01403D9A…` | 4 | `@556` | `@556 EX_LetObj`; `@575 EX_Jump CodeOffset=10` | Store + `K2_EndAbility @10` |
| `OnAborted_01403D9A…` | 3 | `@532` | `@532 EX_LetObj`; `@551 EX_Jump CodeOffset=10` | Store + `K2_EndAbility @10` |
| `OnFailed_01403D9A…` | 5 | `@508` | `@508 EX_LetObj`; `@527 EX_Jump CodeOffset=10` | Store + `K2_EndAbility @10` |

### Activation and script flow

- `K2_ActivateAbility @604` executes `EX_Jump CodeOffset=29` to `@29`.
- `@127 EX_LetObj Assignment=EX_CallMath(..., CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw', ..., RunScriptAsync)`
- `@168 IsValid` -> `@197 EX_JumpIfNot CodeOffset=609`.
- Delegate binds + `AddMulticastDelegate`: `OnStarted @211`, then completion/abort/fail wiring through `@426` (`OnFailed` add), `@467 Activate`, `@503` jump.
- `@10 EX_VirtualFunction K2_EndAbility`; `@609 EX_Return`; `@611 EX_EndOfScript`.

### Port consequence

The decoded `CS_Battle_Draw` commands (`AddCoinBattleWin` -> `HideCoinUI` ->
`RestartMainGame`) execute inside the `CBS_ScriptAsset` while the script runs.
The `OnAborted`/`OnFailed` Kismet callbacks contain no script commands, no
coin award, no HideCoinUI and no restart/transition. Therefore a script that
is aborted or fails must not run those effects. This also matches the
BustBoth flow digest agent-46 communicated in the `#fix12` thread (reviewed
during the slice; that digest is not present on base `e3669f6b`).

## GA_MainGameState_BustBartender (31 exports, 29 functions, 334 ubergraph statements)

### Callback wiring (identical no-op stubs)

| Callback | Function export | Function entry | Ubergraph statements | Effective action |
|---|---:|---:|---|---|
| `OnFailed_9DDB310C…` | 13 | `@4239` | `@4239 EX_LetObj` store `Instance`; `@4258 EX_PopExecutionFlow` | Store + pop; no continuation |
| `OnAborted_9DDB310C…` | 11 | `@4259` | `@4259 EX_LetObj`; `@4278 EX_PopExecutionFlow` | Store + pop; no continuation |
| `OnCompleted_9DDB310C…` | 12 | `@4279` | `@4279 EX_LetObj`; `@4298 EX_PopExecutionFlow` | Store + pop; no continuation |
| `OnStarted_9DDB310C…` | 20 | `@4299` | `@4299 EX_LetObj`; `@4318 EX_PopExecutionFlow` | Store + pop; no continuation |

Each callback function body is only:
`EX_LetValueOnPersistentFrame Instance -> K2Node_CustomEvent_Instance_*`,
`EX_LocalFinalFunction ExecuteUbergraph(<entry offset>)`, `EX_Return Nothing`,
`EX_EndOfScript`.

### Activation and script flow

- `K2_ActivateAbility` entry `@6087`:
  - `@6117 JumpIfNot bIsRecoverCoinFlip`
  - `@6153 Start CoinFlip` (recover path) / `@6168 Bust` (normal path)
- `Bust` entry `@6909` jumps via `@6183` into the main flow at `@4319`:
  - `@4319 GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem)`
  - `@4349 MarkFamWon` (return bool stored `@4391`)
  - `@4410` store `CS_EVENT_010_00`; `@4429` store `CS_Battle_Win`
  - `@4546 SwitchValue` selects the script asset and calls `RunScriptAsync`
  - `@4631 IsValid` / `@4660 PopExecutionFlowIfNot`
  - binds: `OnStarted @4670`, `OnCompleted @4734`, `OnAborted @4798`,
    `OnFailed @4862`; `Activate @4926`; `PopExecutionFlow @4962` -> return `@8573`
- Start CoinFlip (`@7297` -> `@7160` push `@7170`): `@4963` create
  `WB_CoinFlip`, `@5035 AddToViewport(0)`, pop `@5072`.
- Later coin/UI continuation addresses (not in any RunScriptAsync callback):
  `CalcVictoryCoinReward @1596`, `AddCoin @1646`, `Delay(3.0) @1687`,
  `Out Coin UI @1485`, `OnPressedAccept @1521`, `Turn.End @875`.

### Port consequence

The four callbacks are identical stub wiring. None of them awards a coin,
hides the coin UI, waits/delays, sends `Turn.End` or transitions to
`ChoiseSkillItem` (T26). Those effects follow script/widget flow, so an
aborted/faulted result script must only run the abort handler and leave the
state active. (Note: the unconditional `WB_CoinFlip` show and the other
residuals in this state belong to other fix12 slices and were not changed
here.)

## StoryScriptRunner failure routing (port side)

`src/gameplay/story_script_runner.cpp` lines 200-229:
`succeeded = found && finished && !faulted`; any missing, faulted or unfinished
script is appended to `aborted()` and invokes `on_aborted` (never `done`).
Therefore the new distinct abort handlers also cover the missing/faulted
script path exercised by the new integration test. `MemoryScriptRunner` and
`StoryScriptRunner` both invoke `on_aborted` from `abort_pending()`.

## Scope and limits

- Static original Kismet evidence only; no live-original runtime capture was
  performed in this slice (BLOCKED / console-PENDING, not claimed PASS).
- Full asset bytes and the raw probe JSON are not committed; only the compact
  derived digest above is committed.
