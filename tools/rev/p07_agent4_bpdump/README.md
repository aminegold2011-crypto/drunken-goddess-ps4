# p07 agent-4 Blueprint bytecode dump tool

Small CUE4Parse `.NET 10` tool used once by helper agent-4 (task `p07`) to read
cooked `UFunction.ScriptBytecode` for the result-screen Blueprint packages. It is
the raw-dump producer behind `analysis/rev/p07_agent4_bp_flow.json`; the compacted
committed artifact is produced by `tools/rev/p07_agent4_derive.py` and verified by
`tools/rev/p07_agent4_probe.py`.

Raw dumps are **not** committed (they contain serialized game objects, ~1.9 MB).
Only the derived compact flow/hash artifact is committed.

## Requirements

- Windows + .NET SDK 10 or newer (built and run with SDK 11.0.101, target `net10.0`).
- NuGet `CUE4Parse` `1.2.2.202612` (restored automatically).
- Original game cache populated by `python bin\ps4-fetch.py ensure`.
- `%TEMP%\dgps4_a07_mappings.usmap` is generated from the shipping exe on first run
  (`UsmapGenerator.Generate`, `EUsmapCompressionMethod.None`) and reused afterwards.
- `provider.ReadScriptData = true` with `EGame.GAME_UE5_8`; script bytecode is read
  through `.usmap` mappings, not hard-coded offsets.

## Commands used (2026-12-30)

From the repo root, raw dump 1 (15 packages; 10 filters match 15 assets because
`WB_GameOver` also matches `WB_GameOver_Gauge`/`WB_GameOver_StatusUp`, `WB_Choise`
matches `WB_ChoiseHandItem_Right`/`WB_ChoiseSimple`/`WB_ChoiseSimpleButton`, and
`WB_OverkillBonus` is exact):

```powershell
dotnet run --project tools\rev\p07_agent4_bpdump -c Release -- `
  --paks "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" `
  --filter "GA_MainGameState_BustPlayer,GA_MainGameState_GameOver,GA_MainGameState_BustBoth,GA_MainGameState_BustBartender,BP_ChobiCommand_AddCoinBattleWin,BP_ChobiCommand_HideCoinUI,WB_GameOver,WB_Choise,WB_MainGame_HandCheckButton,WB_OverkillBonus" `
  --out "C:\dgps4-a4\work\p07\bpdump_all.json"
```

Raw dump 2 (`WB_MainGame.uasset` was too broad to include in dump 1; the full
asset path selects only that package, 1 package / 6 functions):

```powershell
dotnet run --project tools\rev\p07_agent4_bpdump -c Release -- `
  --paks "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks" `
  --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" `
  --filter "Art/UI/MainGame/WB_MainGame.uasset" `
  --out "C:\dgps4-a4\work\p07\dump_wbmaingame.json"
```

Exact raw dump sizes/hashes recorded in `analysis/rev/p07_agent4_bp_flow.json`
(`source.raw_dump_sources`):

- `bpdump_all.json`: 1,894,321 bytes, SHA-256 `ff59c8ed173ae984b1d30e56810325f94d9946655b8e67cb089e2a9a5d9f7e50`
- `dump_wbmaingame.json`: 12,333 bytes, SHA-256 `ee24efdb55f10eb27d4c206baffb95da4e287a36c88a7180d35227117bd8d5ae`

Original exe used: SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 bytes.

## Output schema

`dgps4.p07_agent4_bpdump/1`:

- `filters`: filter strings
- `matched_keys`: number of matching `.uasset` keys
- `packages`: map `package key` → `{ exports, functions, structs }`
  - `functions[fn]`: `{ class, outer, script_expression_count, statement_offsets, script_bytecode }`
  - `structs[]`: `{ name, class, outer, super, script_expression_count }`
- `errors`: map package key → error string (empty for the two runs above)

## Compact derived output

```powershell
python tools\rev\p07_agent4_derive.py `
  --raw-bp-dir "C:\dgps4-a4\work\p07" `
  --out-dir analysis\rev
```

writes `analysis/rev/p07_agent4_bp_flow.json` and
`analysis/rev/p07_agent4_event_flow.json`. The event-flow half needs only the
committed `analysis/gameplay/extracted/event_scripts/*.json` files and is
re-derived independently by `tools/rev/p07_agent4_probe.py`.

## Verification

```powershell
python tools\rev\p07_agent4_probe.py --skip-exe
python tools\rev\p07_agent4_probe.py --out analysis\rev\p07_agent4_verify.json
python tests\rev\test_p07_agent4.py
```

`p07_agent4_probe.py` re-derives the event flow exactly from the committed
extracted JSON, checks the BP flow canonical hash/statements, and (unless
`--skip-exe` or `--exe` is changed) parses the original shipping exe with a
stdlib PE reader to verify the 23 native anchors, chained pdata unwind records,
call targets, UTF-16 literals, and vtable slots. `p07_agent4_verify.json` is the
compact output of the exe-checked run; it contains no host paths or timestamps.
