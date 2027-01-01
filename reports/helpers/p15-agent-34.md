# p15 helper report — agent-34 — B-T29 Blueprint ending trigger static closure

## Summary

- Helper assignment: `p15` ("Replace clean-room bar rules/state machine with exact
  recovered logic"), role `B-T29-BLUEPRINT-ENDING-TRIGGER` static closure slice,
  branch `agent-34/help-p15` based on `origin/agent-20/p15` at `edf747b`.
- Result: **statically closed** as
  `blueprint_ending_abilities_unreachable_dead_assets_in_shipped_build`, high
  static confidence. `GA_MainGameState_Ending_01` and
  `GA_MainGameState_Ending_02` are dead Blueprint assets in the shipped Windows
  UE 5.8 build; no static trigger path exists from any of the 4,201 cooked
  packages, the shipping executable, the 22-state graph or any EventScript.
- Shipped endings use EventScript `BCS_ChobiCommand_AchieveEnding` /
  `ShowEnding` / `HideEnding` commands (ending IDs 1..11) backed by native
  functions in the exe, plus direct `WB_Ending_Kari_C` presentation in
  `GA_MainGameState_BustBartender` (ending IDs 5 and 6).
- Remaining limitation: runtime breakpoint confirmation (p05 next probe) was
  not performed in this static slice. Expected final check: zero loads/hits for
  `GA_MainGameState_Ending_01_C`/`_02_C`, with hits in the native ending
  commands and `WB_Ending_Kari` on gameover/clear paths.

## Findings

### Fresh probes

- StateProbe over 31 assets: requested 31, loaded 31, failed 0; schema
  `dgps4.state_probe/1`; CUE4Parse 1.2.2.202612, `GAME_UE5_8`; output sha256
  `c73b378f6928b13abe7468fc776ab9692ecf78eef485d88d5aaad5cbb4a3eb26`
  (2,540,213 bytes, kept in temp only). Assets: all 22 `GA_MainGameState_*`,
  `Ending`, `Ending_01`, `Ending_02`, `WB_Ending_Kari`, `WB_Ending`,
  `DA_LocalizeTextData_EndingCall`, `DA_LevelLook_L4`, `T_ENDING_000`,
  `DA_StaffRoll_Ending`, `DT_StaffRoll_Ending`, `DA_MainGameRule`,
  `CS_Battle_GameOver`.
- Custom P15Probe (`IoPackage.ImportMap` + `NameMap` scan of **all** cooked
  `.uasset`/`.umap`, not only `/Game/Bacchus`), pattern
  `GA_MainGameState_|WB_Ending`: 4,201 packages scanned, 0 failed, 54 import
  matches from 19 importer packages, 28 package NameMap matches; schema
  `dgps4.agent34_import_scan/1`; output sha256
  `546e0273c49f338f49c9e865e94d0962d00a9d7b147815be825a65d8bac9f300`
  (43,423 bytes, temp only; built target net10.0 with CUE4Parse
  1.2.2.202612).
- Shipping exe: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064
  bytes, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  image base `0x140000000`.

### Blueprint ending assets (fresh probe + blueprint_probe)

- `GA_MainGameState_Ending`: 3 exports (`GA_MainGameState_Ending_C`,
  `GetDisplayText`, CDO), parent `BCS_MainGameStateAbility`. One function
  `GetDisplayText` (21 expressions) formats key
  `976ECF63436FBECE0BE87BA4FB1E4DC1` source `ED:{ID}-{Name}` with args
  `Name`,`ID`. CDO `Ending ID = -1`, no `Ending Name`. No
  `NextStateAbilityClass`, no outbound links. Its class/CDO are imported only
  by `Ending_01` and `Ending_02` (inheritance).
- `GA_MainGameState_Ending_01`: 4 exports, 2 functions, 14 expressions, parent
  `GA_MainGameState_Ending_C`; CDO `Ending ID = 1`, `Ending Name = 敗北`.
  `K2_ActivateAbility` (3 expressions) calls
  `ExecuteUbergraph_GA_MainGameState_Ending_01` (11 expressions): K1 creates
  `WB_Ending_Kari_C`; K2 sets `Ending ID` from inherited `self.Ending ID` (CDO
  1); K3 carries FText key `D7C4F3C04187C6B2839848BE2A35306E` source
  `アハハハハ！　死は救い！　死は救い！\r\nまったくもって、死は救いだねえ！`;
  K4 sets `Message`; K5 `AddToPlayerScreen(0)`; K7 calls parent
  `GameplayAbility:K2_ActivateAbility`.
- `GA_MainGameState_Ending_02`: only 2 exports (class + CDO), 0 functions, 0
  expressions; parent `GA_MainGameState_Ending_C`; CDO `Ending ID = 2`,
  `Ending Name = 通常勝利`.
- `Ending_01` and `Ending_02` have **zero class/CDO importers and zero NameMap
  hits outside their own packages** across all 4,201 packages.
- `WB_Ending_Kari_C`/CDO importers are exactly `Ending_01` and
  `GA_MainGameState_BustBartender`.
- Aux assets: `WB_Ending` 26 exports/0 functions, parent `BCS_EndingWidget`;
  `DA_MainGameRule` fresh CDO has 21 properties and zero ending-named fields
  (so the p05 suggestion of `ChallengeUnlockEndingID` etc. is unsupported by
  the fresh CDO); `CS_Battle_GameOver` 20 exports; `T_ENDING_000` Texture2D;
  `DA_StaffRoll_Ending` `BCS_StaffRollDataAsset`; `DT_StaffRoll_Ending`
  DataTable.

### Complete 22-state graph

- 22 states probed from fresh CDOs; **10 carry `NextStateAbilityClass`**:
  `Start→PlayDrinkToBoard`, `PlayDrinkToBoard→ShuffleDrinksOnBoard`,
  `ShuffleDrinksOnBoard→SelectTrickCard`, `SelectTrickCard→SelectGlassPlayer`,
  `SelectedGlassBoth→DrawCard`, `DrawCard→SuggestChangeRules`,
  `SuggestChangeRules→PlayDrinkToBoard`, `ChoiseSkillItem→SuggestChangeRules`,
  `ReduceAlcohol→PlayDrinkToBoard`, `CustomDeck→1stCheers`.
- 12 states have no `NextStateAbilityClass` (including all three ending
  states). Object-constant state refs add 14 edges from 9 states:
  `1stCheers→SelectGlassBartender`; `BustBartender→ChoiseSkillItem`;
  `BustPlayer→ChoiseSkillItem,GameOver`;
  `Cheer→BustBartender,BustBoth,BustPlayer`;
  `CoinFlip→SelectGlassBartender,SelectGlassPlayer`;
  `SelectGlassBartender→SelectGlassPlayer,SelectedGlassBoth`;
  `SelectGlassPlayer→SelectGlassBartender`; `SelectedGlassBoth→Cheer`;
  `ShuffleDrinksOnBoard→SelectTrickCard`.
- Imported state targets match CDO/object-const outbound targets for all 22
  states (ending children import only parent `Ending`).
- **Ending, Ending_01 and Ending_02 have zero inbound links and zero outbound
  links.** States with no outbound links: `BustBoth`, `Ending`, `Ending_01`,
  `Ending_02`, `GameOver`. No T29 edge exists.

### Shipped ending implementation

- EventScript decoded JSON (`126` assets, `6,547` exports): 11 ending scripts
  (`Battle/CS_Battle_GameOver`, `EVENT_100`, `EVENT_END02`, `EVENT_END03`,
  `EVENT_END05`, `EVENT_END06`, `EVENT_END07_01`, `EVENT_END08`, `EVENT_END09`,
  `EVENT_END10`, `EVENT_CHALLENGE_100`), ending IDs 1..11 once each, each with
  one AchieveEnding + ShowEnding + HideEnding (11 commands of each class).
  Thumbnail `T_ENDING_{(id-1)*10:03d}`, Name key `END_{(id-1)*10:03d}`, Voice
  key suffix `_VOICE`, heading in `END_HEADING_*`, all in
  `DA_LocalizeTextData_EndingCall`.
- 11 ending commands are top-level exec ordered Achieve < Show < Hide except
  ending 3 (`Event/EVENT_END02/CS_EVENT_END02_00`), whose three commands are
  nested in `ElseCommands` of top-level `CBS_Command_If_1` (export 117,
  top-level exec pos 32) at branch indexes 107/108/112 (Achieve/Show/Hide).
- Ending conditions: `EndingReachedThisRun` 8 (EVENT_090 exp40 ID2 neg;
  EVENT_120 exp63/66 ID4 neg, 64/67 ID3 neg, 65/68/69 ID8 neg);
  `EndingAchieved` 6 (EVENT_120 exp60/61/62 ID3; Search/Painting Bar exp23,
  FamRoom exp28, Toilet exp26 ID7 neg); `OneNightEnding` 1 (EVENT_090 exp41).
- EventScript JSON contains 0 occurrences of `GA_MainGameState_Ending*`,
  `WB_Ending_Kari`, `WB_Ending`; only 4 `GA_MainGameState_` strings, all
  `GA_MainGameState_Start`.
- `DA_LocalizeTextData_EndingCall`: 26 keys × 15 languages; all script keys
  present. All 11 ending thumbnails present in IoStore.
- `WB_Ending_Kari` (17 exports, 3 functions: `Construct`,
  `ExecuteUbergraph_WB_Ending_Kari`, `To GameOver`; parent `UserWidget`;
  widgets `TextBlock_EndingID`, `TextBlock_EndingMessage`): creates
  `WB_GameOver_C`, runs `Battle/CS_Battle_GameOver`, formats key
  `A277EB524F4944BE08AEC28EB59328A1` source `Ending ID {ID}` arg `ID`, sets
  both text blocks, delays 5.0 s, calls `BCS_PlayerProgressSubsystem:AchieveEnding(Ending ID)`.
  Virtual calls in ubergraph: `RemoveFromParent`, `To GameOver`, `SetText`.
- `GA_MainGameState_BustBartender` ubergraph (334 expressions) directly creates
  `WB_Ending_Kari_C` twice: K290 create / K291 Ending ID=5 / K292
  AddToPlayerScreen; K294 create / K295 Ending ID=6 / K296 AddToPlayerScreen;
  K298 then creates `WB_Choise_C`. This bypasses `Ending_01`/`Ending_02`.

### Native exe evidence

- Zero ASCII and zero UTF-16 occurrences for all blueprint ending probes:
  `GA_MainGameState_Ending`, `GA_MainGameState_`, `Ending_01`, `Ending_02`,
  `WB_Ending_Kari`, `WB_Ending`, `EndingCall`, `MainGame/State/ED`,
  `GA_MainGameState_Start`.
- Present native strings: `AchieveEnding` ASCII `0x1478d1270`, UTF-16
  `0x147840b34`/`0x14785e5d2`; `ShowEnding` UTF-16
  `0x147867694`/`0x147881b62`/`0x1479393e8`; `HideEnding` UTF-16
  `0x14784a2c4`/`0x1478662ca`/`0x147938fa0`; `NextStateAbilityClass` ASCII
  `0x1478d3960`; `TransitionToNextState` ASCII `0x1478d2d38`; `GetDisplayText`
  ASCII `0x147579b70`/`0x147579bf8`, UTF-16 `0x147579b10`/`0x147579b80`.
  Command class strings UTF-16 only (2 each): `BCS_ChobiCommand_AchieveEnding`
  `0x147840b12`/`0x14785e5b0`; `..._ShowEnding`
  `0x147867672`/`0x147881b40`; `..._HideEnding`
  `0x14784a2a2`/`0x1478662a8`.
- Anchors/E8 callers: generic resolver `0x144d38f20` called from
  `0x144ccec85` (UFunction thunk) and `0x144e03a45` (TransitionToNextState);
  `AchieveEnding` impl `0x144e051a0` called from `0x144d1abde` (exec thunk)
  and `0x144d72391` (command wrapper); `ShowEnding` `0x144d86610` and
  `HideEnding` `0x144d7f010` have no E8 callers (virtual/data slots
  `0x147881af8` and `0x147866260`, vtable+0x2a0); `TransitionToNextState`
  `0x144e03940` has no E8 callers; resolver thunk `0x144ccea50` qref
  `0x147852228`; AchieveEnding exec thunk `0x144d1ab70` qref `0x147919318`;
  AchieveEnding command wrapper `0x144d72190` qref `0x14785e568`.
- Disassembly facts: resolver checks null `rdx` → `-1`, calls virtual
  `[vtable+0x790]`, checks result index against global `0x14891bb08` and flags
  table `0x14891bb00 & 0x10200000`, invalid → `*out=-1` at `0x144d3900e`,
  valid → call `0x1448dee70`; TransitionToNextState reads state class ptr
  `[rbx+0x490]`, loads class global `0x1476a4fb0`, calls resolver at
  `0x144e03a45` with arg5=0/arg6=-1, tail-jumps `[vtable+0x430]`; AchieveEnding
  wrapper reads EndingID `[rsi+0x98]`, scans 0x38-byte array entries requiring
  byte[+0x18]==0 and dword[+0x20]==EndingID, then calls impl at
  `0x144d72391`; AchieveEnding impl tests `edx` and jumps to `0x144e05387` if
  zero.
- `ShowEnding` has 4 RIP string refs to `0x1479393e8`;
  `HideEnding` has 2 RIP string refs to `0x147938fa0`.

## Changes

All changes are new helper-scoped files on branch `agent-34/help-p15`; no owner
files (`src/gameplay/bar_rules.*`, `main_game_session.*`, generator, owner
tests), no other agent reports and no original game files were modified or
committed.

- `tools/gameplay/p15_agent34_ending_closure.py` (116,525 bytes, sha256
  `f28c6fd21b1ec9b60fdf015b6e67fd07b42d0a68b43a634eda18e6299ac61d86`):
  deterministic `--emit` builder (StateProbe + import scan + exe PE scan/Capstone
  disassembly + committed repo inputs) and offline `--check` invariant and
  self-digest validator; optional `--check --verify-exe --exe <path>` re-scans
  original exe with pefile 2024.8.26 + capstone 5.0.7. Emits canonical JSON with
  `self_digest`.
- `analysis/gameplay/p15_agent34_ending_closure.json` (128,488 bytes, sha256
  `1870c4bcf8bb84584404da2f5fdc4fa4f434186dc4eb53ab2c38eb3ff2bed9cf`,
  `self_digest`
  `sha256:d6fdbdba3e3d554d89018107840971a2ecc85a9705d660f49ab50e74d85fe540`):
  compact derived evidence with input hashes/provenance, complete 22-state graph,
  54-import/28-NameMap package scan, blueprint ending/WB_Ending_Kari/BustBartender
  facts, 11 EventScript endings + 15 conditions + localization/crosscheck,
  IoStore inventory, exe strings/callers/qword refs/RIP refs/key disassembly
  anchors and classification/runtime-pending probe.
- `tests/gameplay/test_p15_agent34_ending_closure.py` (33,415 bytes, sha256
  `c6bd2999b0994d0a2dcda8560021029ac8043bf108c012eb516f989323cf56c9`):
  40 offline unittest invariants covering provenance, self-digest tampering,
  iostore inventory, exhaustive package scan, dead-asset zero importers, state
  graph edges, blueprint/WB/BustBartender flows, event-script script/key/order/
  condition data, localization, exe absence/anchors/disassembly facts and
  classification/runtime-pending notes.
- `docs/gameplay/p15_agent34_ending_closure.md`: human-readable evidence tables,
  findings, limitations, classification and reproduction commands.
- `reports/helpers/p15-agent-34.md`: this report.

## Verification

Environment: Windows Python 3.12.10; pefile 2024.8.26; capstone 5.0.7; dotnet
11.0.101; original files in `C:\dgps4-cache\original` (not committed). Raw
probe/scan JSONs in `%TEMP%\opencode\p15_agent34` (not committed).

Run from `C:\dgps4-a34\repo`:

1. Emit derived evidence from fresh raw probes and exe:

```text
> python -X utf8 tools/gameplay/p15_agent34_ending_closure.py --emit `
    --state-probe "C:\Users\RDP\AppData\Local\Temp\opencode\p15_agent34\state_probe.json" `
    --import-scan "C:\Users\RDP\AppData\Local\Temp\opencode\p15_agent34\import_scan_all.json" `
    --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" `
    --out analysis/gameplay/p15_agent34_ending_closure.json
[p15-a34] emitted analysis/gameplay/p15_agent34_ending_closure.json bytes=128488 self_digest=sha256:d6fdbdba3e3d554d89018107840971a2ecc85a9705d660f49ab50e74d85fe540 check=OK
```

2. Offline check (stdlib only, committed evidence + committed repo inputs):

```text
> python -X utf8 tools/gameplay/p15_agent34_ending_closure.py --check
[p15-a34] check OK self_digest=sha256:d6fdbdba3e3d554d89018107840971a2ecc85a9705d660f49ab50e74d85fe540 states=22 next_links=10 imports=54 ending_scripts=11
```

3. Deep exe re-scan check (re-scans original exe with pefile/capstone and compares
   all exe facts to evidence):

```text
> python -X utf8 tools/gameplay/p15_agent34_ending_closure.py --check --verify-exe `
    --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
[p15-a34] check OK self_digest=sha256:d6fdbdba3e3d554d89018107840971a2ecc85a9705d660f49ab50e74d85fe540 states=22 next_links=10 imports=54 ending_scripts=11 exe=verified
```

4. Test suite:

```text
> python -X utf8 tests/gameplay/test_p15_agent34_ending_closure.py -v
... (40 tests) ...
Ran 40 tests in 0.321s

OK
```

Additional verified counts from fresh probes: StateProbe 31/31/0; import scan
4,201/0 failed, 54 import matches/19 importer packages, 28 package NameMap
matches; IoStore 4,201 packages (4,179 uasset + 22 umap), 11 ending thumbnails,
16 ending-related packages; EventScript 11 ending scripts IDs 1..11, 15 ending
conditions, 26 localization keys × 15 languages; exe absent-string hits 0 for
all 9 blueprint probes.

## Handoff / Next steps

- Owner (agent-20) can consume `analysis/gameplay/p15_agent34_ending_closure.json`
  and `docs/gameplay/p15_agent34_ending_closure.md` to update p15/T29 status:
  remove the unverified `Ending trigger -> Ending_01/Ending_02` assumption from
  Blueprint state transitions and represent endings through:
  EventScript ending commands (IDs 1..11), native ending command anchors, and
  `WB_Ending_Kari_C` direct presentation in `BustBartender` IDs 5/6.
- Remaining runtime-only gate (not done here, no live debugger session):
  breakpoint `0x144e051a0`, `0x144d86610`, `0x144d7f010`, `0x144d38f20`,
  `0x144e03940` while playing GameOver (`BustPlayer -> GameOver`), normal clear
  and challenge clear. Confirm `AchieveEnding`/`ShowEnding`/`HideEnding` and
  `WB_Ending_Kari` hits during endings, and zero loads of
  `GA_MainGameState_Ending_01_C`/`_02_C`; if either ending Blueprint loads,
  capture the caller and reopen T29.
- Static residual limits: IoStore scan reads ImportMap/NameMap metadata (not
  Blueprint bytecode execution), so path construction from an unlisted runtime
  string would evade the scan; StateProbe flattens FText table keys/instanced
  Image paths (keys/thumbnails taken from committed decoded JSON and
  cross-checked); native semantics are instruction-level anchors only.
- To reproduce later without raw temp inputs, run offline `--check` and tests
  (stdlib only). Full `--emit` / `--verify-exe` need the raw StateProbe/P15Probe
  outputs or original exe from `C:\dgps4-cache\original`, both outside git by
  policy.
