# Bar-loop state machine — recovered from shipping UE 5.8 build (p05)

Wave-5 recovered state machine for the Bacchus bar / main-game loop, with every
main-game transition `T01`–`T29`, global flow `G01`–`G13`, open question
`Q1`–`Q8`, blocker, native anchor and deterministic trace vector captured in
`analysis/gameplay/bar_state_machine_recovered.json`.

> **Implementation status (p15):** `analysis/gameplay/bar_state_machine_recovered.json`
> is the recovered p05 contract, amended by the agent-23 helper fold of the
> agent-36 T12/T13 Kismet decode (sha256
> `4af0f78ee1744ea497a1eee52b5f17585e185e0e33da9d7818a4d37648f98faa`, 341,299
> bytes; the legacy `states[]` array is byte-for-byte unchanged). The runtime
> implementation lives in `src/gameplay/main_game_session.{h,cpp}` (22 states,
> 42 transitions; see `docs/gameplay/session_controller.md`). The tables below
> record the p05 artifact status with T12/T13 now `confirmed`; post-p05 work by
> agent-52 resolved the static external-caller scan (`B-Q3-EXTERNAL-CALLERS`) and
> decoded `BCS_ChobiCommand_StartSearchMode 0x144d74b00` (`cmd+0x98 Win -> arg1`,
> `cmd+0x99 EventScene -> arg2`, defaults `Win=true, EventScene=false`),
> implemented in `src/gameplay/native_script_effects.*`. The JSON intentionally
> retains the original blocker slots; remaining open items are runtime activation
> of the four orphan state abilities, the inbound Blueprint ending trigger
> (`B-T29-BLUEPRINT-ENDING-TRIGGER`), and helper symbol names
> (`B-HELPER-SYMBOLS`), plus two documented advisory policy seams in the session
> controller (G10 retry options and U16 retry text override; T12/T13 are recovered
> with no host seam).

## Result at a glance

| Item | Value |
| --- | --- |
| State assets (`states`) | 22 (IDs identical to legacy b16 `analysis/gameplay/state_machine.json`) |
| Main-game transitions | 29 (`T01`–`T29`) |
| Global/UI transitions | 13 (`G01`–`G13`) |
| Status | 40 `confirmed` (incl. `T12`/`T13`), 1 `confirmed_dev_path` (`G13`), 1 `blocked_reclassified` (`T29`) |
| Questions | `Q1`,`Q2`,`Q4`,`Q5`,`Q6`,`Q7`,`Q8` resolved; `Q3` partially resolved (external entry callers open) |
| Native anchors | 30 functions verified against the shipping exe (32-byte prefix SHA-256 + first 16 bytes) |
| Kismet citations | 153 citations independently re-derived from a fresh 41-asset probe |
| Trace vectors | 46 deterministic vectors covering all 42 transitions, `Twice.Fam` loop, normal Boot path, dev-key one-shot, guard failures and T29 blocker |
| Event-script digest | 29 scripts / 774 command steps from `analysis/gameplay/event_scripts_decoded.json` (126 assets / 6547 exports) |
| Explicit blockers | 4 (`B-Q3-EXTERNAL-CALLERS`, `B-T29-BLUEPRINT-ENDING-TRIGGER`, `B-UFS-STARTSEARCHMODE-COMMAND`, `B-HELPER-SYMBOLS`) |

The legacy b16 file `analysis/gameplay/state_machine.json` is left unchanged
because `tests/gameplay/test_main_game_session_evidence.cpp` pins its schema and
legacy confidence distribution (31 `confirmed`, 5 `mixed`, 6 `hypothesized`).
The recovered artifact is additive and records how each b16 transition was
resolved in `b16_alignment.resolutions`.

## Evidence and provenance

- Shipping executable:
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  — size `151393064`, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Fresh `StateProbe` run (`cue4parse 1.2.2.202612`, `GAME_UE5_8`, mappings
  generated from the shipping exe): 41 requested / 41 loaded / 0 failed. All
  153 Kismet citations in the recovered JSON were matched against this fresh
  probe (full expression prefix match at the cited asset/function/offset).
- Fresh full-cook scan (`--scan-refs`, pattern
  `GA_MainGameState_(Ending|CoinFlip|CustomDeck|1stCheers|ReduceAlcohol)`):
  3672 packages scanned, 0 failed, 8 matching packages — 7 self packages plus
  `Bacchus/Art/PostProcess/LevelLook/DA_LevelLook_L4.uasset`.
- Native anchors were re-read directly from the shipping exe with `pefile` +
  `capstone 5.0.7` (imagebase-relative read); all 30 prefix32 hashes and
  first-16-byte values match `native_functions` in the JSON.
- Event-script digest comes from the committed decoded table
  `analysis/gameplay/event_scripts_decoded.json` (SHA-256 recorded in
  `provenance.event_scripts_decoded`). Key ending commands are extracted from
  all decoded exports, including nested commands outside the top-level
  execution order (`EVENT_END02` `AchieveEnding` EndingID=3 export 0, nested in
  `CBS_Command_If` export 117).
- Prior peer work on `origin/agent-16/p40` (commit `28f0cb1`) was used as a
  cross-check only; its 153 Kismet citations and 30 native anchors were
  independently re-verified here, and p05 adds its own artifact, corrections,
  simulator and CI checks.

## Recovered transitions

Full guards, ordered actions, citations and vectors are in the JSON; the table
below is the compact index.

| ID | Status | From → To | Guard kind | Vectors |
| --- | --- | --- | --- | --- |
| T01 | confirmed | Start → PlayDrinkToBoard | sequence | V-T01 |
| T02 | confirmed | PlayDrinkToBoard → ShuffleDrinksOnBoard | event | V-T02 |
| T03 | confirmed | ShuffleDrinksOnBoard → SelectTrickCard | sequence | V-T03 |
| T04 | confirmed | SelectTrickCard → SelectGlassPlayer | sequence | V-T04 |
| T05 | confirmed | SelectGlassPlayer → SelectGlassBartender | tag_or_wait | V-T05, V-T05b |
| T06 | confirmed | SelectGlassPlayer → SelectGlassPlayer (self, Level=1) | tag_and_branch | V-T06 |
| T07 | confirmed | SelectGlassBartender → SelectedGlassBoth | switch | V-T07, V-T07b |
| T08 | confirmed | SelectGlassBartender → SelectGlassPlayer | switch | V-T08 |
| T09 | confirmed | SelectedGlassBoth → DrawCard | ordered_after | V-T09 |
| T10 | confirmed | SelectedGlassBoth → Cheer | unconditional_entry | V-T10 |
| T11 | confirmed | DrawCard → SuggestChangeRules | sequence | V-T11 |
| T12 | confirmed | SuggestChangeRules → PlayDrinkToBoard | branch_guard (BooleanOR TRUE) | V-T12 |
| T13 | confirmed | SuggestChangeRules → PlayDrinkToBoard | branch_guard (BooleanOR FALSE) | V-T13 |
| T14 | confirmed | ChoiseSkillItem → SuggestChangeRules | sequence | V-T14 |
| T15 | confirmed | ReduceAlcohol → PlayDrinkToBoard | entry | V-T15 |
| T16 | confirmed | CustomDeck → 1stCheers | entry | V-T16 |
| T17 | confirmed | 1stCheers → SelectGlassBartender | sequence | V-T17 |
| T18 | confirmed | CoinFlip → SelectGlassPlayer | threshold_switch | V-T18 |
| T19 | confirmed | CoinFlip → SelectGlassBartender | threshold_switch | V-T19 |
| T20 | confirmed | Cheer → BustPlayer | judge_selector | V-T20 |
| T21 | confirmed | Cheer → BustBartender | judge_selector | V-T21 |
| T22 | confirmed | Cheer → BustBoth | judge_selector | V-T22 |
| T23 | confirmed | BustPlayer → GameOver | branch_eq | V-T23 |
| T24 | confirmed | BustPlayer → SearchMode (subsystem sub-loop) | branch_ne | V-T24 |
| T25 | confirmed | BustPlayer → ChoiseSkillItem | branch_ne_coinflip_true | V-T25 |
| T26 | confirmed | BustBartender → ChoiseSkillItem | sequence | V-T26 |
| T27 | confirmed | BustBoth → Terminal (CS_Battle_Draw) → resume Start | terminal_resume | V-T27 |
| T28 | confirmed | Ending_01 → WB_GameOver (UI) | ui_sequence | V-T28 |
| T29 | blocked_reclassified | Ending trigger (unobserved) → Ending_01 / Ending_02 | blocked_unobserved | V-T29 |
| G01 | confirmed | Boot.umap → Title (WB_Title) | level_flow | V-G01 |
| G02 | confirmed | Title (WB_Title) → LV_Sandbox_MainGame (New Game) | ui_flow | V-G02 |
| G03 | confirmed | Title (WB_Title) → LV_Sandbox_MainGame (Continue) | ui_flow | V-G03 |
| G04 | confirmed | Title (WB_Title) → LV_Sandbox_MainGame (Challenge) | ui_flow | V-G04 |
| G05 | confirmed | Title (WB_Title) → Quit | ui_flow | V-G05 |
| G06 | confirmed | LV_Sandbox_MainGame → CS_EVENT_000_00 (From=NewGame) | map_option | V-G06 |
| G07 | confirmed | LV_Sandbox_MainGame → CS_Search_Continue (From=Continue) | map_option | V-G07 |
| G08 | confirmed | LV_Sandbox_MainGame → BCS_MainGameSubsystem:StartGamePhase (other/absent From) | map_option | V-G08 |
| G09 | confirmed | StartGamePhase → GA_MainGameState_Start (native broadcast → BP_Drinker_Player) | native_broadcast | V-G09 |
| G10 | confirmed | WB_GameOver → LV_Sandbox_MainGame (Retry) | ui_flow | V-G10 |
| G11 | confirmed | WB_GameOver → Boot.umap (Title) | ui_flow | V-G11 |
| G12 | confirmed | WB_Title New Game → WB_DifficultySelect / WB_Confirm | ui_flow | V-G12 |
| G13 | confirmed_dev_path | Boot.umap → LV_Sandbox_MainGame (dev Two key only) | dev_gate_flow | V-G13, V-G13-NORMAL |

### Recovered branch mechanics

- **Glass selection (`T05`–`T08`)**: `SelectGlassPlayer` grants
  `SelectGlassBartender_C` via the `Skip.Player` fast path or the wait/select
  completion path unless `Twice.Player` is present. With `Twice.Player` present
  it self-re-enters `SelectGlassPlayer_C` with `Level=1`
  (`OnHasTag @1753`). `SelectGlassBartender` has a `Twice.Fam`-present re-entry
  branch that grants `GA_Fam_SelectGlass_C` and does not change state; otherwise
  `Skip.Player` or `IsSelectedByPlayerAndBartender()==true` selects
  `SelectedGlassBoth_C` (`T07`), while `false` selects `SelectGlassPlayer_C`
  (`T08`, dynamic switch target `K[53] @1722` resolved).
- **Cheer-before-DrawCard (`T10`/`T09`)**: `SelectedGlassBoth` entry grants
  `Cheer_C` unconditionally after `WaitDelay(0.2)` (`K[103] @2961`). `DrawCard_C`
  requires `WaitAbilityEnd(Cheer)` + glass-return timeline `After Cheer → ToEnd
  @3031` + `Turn.End` (`K[27] @729`). The simulator therefore arms `T10` on
  entry and requires `Cheer_activated_and_ended`, `Turn.End_received` and
  `glass_return_timeline_finished` for `T09`.
- **SuggestChangeRules (`T12`/`T13`)**: both branches return to
  `PlayDrinkToBoard_C`. The recovered guard is
  `BooleanOR(BCS_MainGameSubsystem::IsFamRuleGaugeFull(), this.ForceSuggest)`
  evaluated at `@5703`/`@5745` and branched by `@5783 EX_JumpIfNot
  CodeOffset=2641`. Native `IsFamRuleGaugeFull 0x144df2790` reads rule
  `[rcx+0x2d0]`, max = rule ? `[rule+0x1f8]` (`FamRuleGaugeMax`) : 3, clamps
  `max = max(max,1)`, and returns `[rcx+0x630] (FamRuleGauge) >= max`. A
  `ForceSuggest` scan of 3672 packages found only the
  `GA_MainGameState_SuggestChangeRules` NameMap (0 failures, no native writer).
  `T12` (TRUE) runs the full suggestion/accept flow: `@5797`
  `BeginFamTrickSuggestGlow` → `@3002` `SelectRandomFamSkillItem` → `@3093`
  `MarkFamRuleSuggestSeen` → `@3354` `RunScript(CS_Battle_FamRule_Suggest)` →
  `@2321` `PlayFamAnimaiton(Suggest)` → `@5478` `WB_MainGame_SuggestFamRule` /
  `@5638` `ShowSuggestPartnerDialog(244.0)` → `@3954` `WB_Choise`; the
  accept/right branch `@5298`→`@1340` plays `Suggest.Yes` `@940`,
  `ApplyFamSkill` `@1287`, `PlayFamTrickActivateGlow` `@1328`,
  `RunScriptAsync(CS_Battle_FamRule_CutIn)` `@1740`, `WaitDelay(0.9)` `@477`,
  `ResetFamRuleGauge` `@234`, `TransitionToNextState` `@266`, then
  `OnEndAbility` `@4941` `AddCurrentTurn(1)`, `@5008` `CoolOff.Finish`,
  `@5201` `EndFamTrickSuggestGlow`. The `WB_Choise` Change branch
  (`@5293`→`@3395`) pays the re-roll cost and re-rolls in state. `T13` (FALSE)
  is the Idle skip: `@2641` `PlayFamAnimaiton(Idle)` → `@2961`
  `TransitionToNextState` → `OnEndAbility` (`AddCurrentTurn(1)`,
  `CoolOff.Finish`, `EndFamTrickSuggestGlow`) with no glow, UI, scripts,
  activation or gauge reset.
- **CoinFlip (`T18`/`T19`)**: `RandResult<4` selects `SelectGlassBartender_C`;
  `RandResult>=4` or `FixResult.Front` selects `SelectGlassPlayer_C`.
- **Cheer judge selector (`T20`–`T22`)**: `Busted(IsBustedPlayer,
  IsBustedBartender)` maps `(true,false)→BustPlayer`,
  `(false,true)→BustBartender`, `(true,true)→BustBoth`; `(false,false)` has no
  transition.
- **BustPlayer (`T23`–`T25`)**: LP==0 → `CS_EVENT_020_00` → `GameOver_C`; LP!=0
  runs the lose flow and then `CoinFlip=true` → shuffle/glass restart →
  `Turn.End` → `ChoiseSkillItem_C`, while `CoinFlip=false` → SearchMode
  subsystem `Start(false,false) @3867`.
- **BustBoth restart (`T27`)**: `CS_Battle_Draw` export 18
  `RestartMainGame_1` → `CmdRestartMainGame 0x144d735c0` → `RestartMainGame
  0x144df5ed0` → `EndGamePhase` → slot reset → `StartGamePhase` override
  `0x144df8240` → base `0x144dd6b90` broadcast → `GA_MainGameState_Start`.
- **Endings (`T28`/`T29`)**: `WB_Ending_Kari` → `WB_GameOver` UI choreography is
  confirmed. No transition into `GA_MainGameState_Ending*` was observed: 0
  references in 3672 packages, no exe string; shipped endings are event-script
  `AchieveEnding` + native `ShowEnding 0x144d86610` / `HideEnding 0x144d7f010`
  for EndingID 1..11 (`0x144e051a0` native `AchieveEnding`). `T29` is explicitly
  blocked, not claimed as ported.
- **StartGamePhase (`G09`/Q1)**: base `0x144dd6b90` guards `this[0x58]==0`, sets
  `[0x58]=1`, ends peer phase subsystems and broadcasts `OnStartGamePhase(+0x38)`;
  `BP_Drinker_Player` handler `@1209` calls
  `K2_GiveAbilityAndActivateOnce(GA_MainGameState_Start_C,
  Level=FinishedOpening?1:0, InputID=-1)`. MainGame override is `0x144df8240`.
- **Boot normal vs dev path (`G13`/Q7 correction)**: normal `Boot.umap` startup
  executes `BindDelegate @193` + `LoadAsset(LV_Sandbox_MainGame) @216` async
  preload (`OnLoaded @1114` logs `Loaded MainGame Level`), then the boot/language
  select/logo flow to `WB_Title`. `OpenLevelBySoftObjectPtr @379` is reached
  only from the `InpActEvt_Two` developer key: `DevelopmentBuild() @1659/@1679`
  → `PushExecutionFlow(353) @1319` → one-shot `Temp_bool_IsClosed` check
  `@353` (`@368` sets it true; `@472` also sets it true). `One @1624` and
  `F @1694` are also `DevelopmentBuild()`-gated; `Default__Boot_C IsDevel=true`.
  `F` runs `r.SetRes 1920x1080f`. Normal startup does **not** execute
  `OpenLevel @379`.

## Open questions Q1–Q8

| ID | Status | Key evidence / remaining unknown |
| --- | --- | --- |
| Q1 | resolved | Native `StartGamePhase` vtable `0x7905520 +0x2f0` → `0x144dd6b90`, MainGame override `0x144df8240`, `BP_Drinker_Player @1209` grant; helper symbol names unresolved (`B-HELPER-SYMBOLS`) |
| Q2 | resolved | Endings are event-script `AchieveEnding` + native `ShowEnding`/`HideEnding`, IDs 1..11; Blueprint `Ending*` assets exist (`Ending_ID` 1/2) but trigger unobserved (`B-T29-BLUEPRINT-ENDING-TRIGGER`) |
| Q3 | partially resolved | `SelectedGlassBoth` Cheer→DrawCard ordering and `BustBoth` resume chain resolved; no static activation caller for CoinFlip/CustomDeck/1stCheers/ReduceAlcohol (`B-Q3-EXTERNAL-CALLERS`); `DA_LevelLook_L4` reference is data-only |
| Q4 | resolved | `RestartMainGame` native chain (`0x144d735c0`/`0x144df5ed0`/`0x144df8240`) and SearchMode `0x144e200f0` arguments; `BCS_ChobiCommand_StartSearchMode` wrapper not disassembled (`B-UFS-STARTSEARCHMODE-COMMAND`) |
| Q5 | resolved | SearchMode / game-over return paths from `WB_GameOver` (`G10`/`G11`) and map option flows (`G06`–`G08`) |
| Q6 | resolved | `WB_GameMenu` quit/title confirmation uses `SYS_05BTN_END_000` localization (ja タイトル / en `Title Screen`); helper widget symbol `0x144484390` unnamed |
| Q7 | resolved (p05 correction) | Normal Boot uses `LoadAsset @216`; `OpenLevel @379` is DevelopmentBuild-gated `Two` key one-shot only |
| Q8 | resolved | 29 scripts / 774 commands; literal `%d` placeholders from the prior dossier replaced with real counts; nested ending command (`EVENT_END02` EndingID=3) included |

## Blockers and next probes

| Blocker | Scope | Next probe |
| --- | --- | --- |
| `B-Q3-EXTERNAL-CALLERS` | No static activation caller for `CoinFlip`, `CustomDeck`, `1stCheers`, `ReduceAlcohol` | Runtime activation trace in a live WARP capture, or scan soft-class strings / command tables beyond cooked import tables. Note: `DA_LevelLook_L4.MosaicOffStates` only stores soft-class data paths for `1stCheers`/`Cheer`/`BustPlayer`/`BustBartender`/`BustBoth`, not an activation edge. |
| `B-T29-BLUEPRINT-ENDING-TRIGGER` | No inbound reference to `GA_MainGameState_Ending`/`Ending_01`/`Ending_02` in 3672 packages | Runtime trace of legacy ending actors or prove dead/superseded Blueprint assets; shipped ending flow is already covered by event-script `AchieveEnding` + `ShowEnding`/`HideEnding`. |
| `B-UFS-STARTSEARCHMODE-COMMAND` | `BCS_ChobiCommand_StartSearchMode` UFunction wrapper not disassembled | Locate UFunction registration/exec thunk in the exe and match its `Win`/`EventScene` argument handling against decoded script commands. |
| `B-HELPER-SYMBOLS` | Engine helper addresses `0x144cec630`, `0x142892ed0`, `0x142978a40`, `0x144df2400`/`0x144df8000`, `0x144484390` lack names | Match RIP-relative strings/imports or UE source headers; behavior is already documented from observed calls/strings. |

## Corrections and legacy b16 alignment

b16 resolutions (11 entries in `b16_alignment.resolutions`): `T06`, `T08`,
`T10`, `T19`, `T23`, `T24`, `T25`, `T27`, `T29`, `G09`, `G13`. Each carries the
legacy b16 confidence, recovered status and vector IDs. `T12` is now
`confirmed` via the agent-36 Kismet decode + native `IsFamRuleGaugeFull`
body (its legacy b16 fields remain embedded under `b16_resolution` for the
pinned b16 parity tests); `G13` is split into dev (`V-G13`) and normal
startup (`V-G13-NORMAL`) vectors.

p05 corrections to prior work (`b16_alignment.p05_corrections_to_prior_work`):

1. **Boot.umap `G13`/Q7**: prior dossier claimed normal startup always executed
   `OpenLevelBySoftObjectPtr @379` alongside `LoadAsset @216`. Fresh control-flow
   decode of `ExecuteUbergraph_Boot` shows normal stack returns after
   `BindDelegate/LoadAsset`; `@379` is only reached from the
   `DevelopmentBuild()`-gated `InpActEvt_Two` push `@1319`.
2. **`1stCheers` external reference / Q3**: prior text said `1stCheers` had zero
   external references. The fresh 3672-package scan finds
   `DA_LevelLook_L4.uasset` (`BCS_LevelLookDataAsset.MosaicOffStates`, count 5)
   references `GA_MainGameState_1stCheers_C`, `Cheer_C`, `BustPlayer_C`,
   `BustBartender_C`, `BustBoth_C`. This is a post-process look-data soft-class
   reference, not an activation edge; external activation callers remain
   blocked.

## Deterministic simulator, tests and CI

| File | Purpose |
| --- | --- |
| `analysis/gameplay/bar_state_machine_recovered.json` | Recovered artifact (schema `dgps4.gameplay.bar_state_machine_recovered/1`) |
| `tools/gameplay/bar_state_machine/bar_state_machine_model.py` | Pure standard-library simulator (`RecoveredMachine.step` / `run_all_vectors` / `simulate_sequence`) |
| `tools/gameplay/bar_state_machine/validate_bar_state_machine.py` | Offline schema/coverage/b16/simulator validator; optional `--probe` and `--exe` re-derivation |
| `tests/gameplay/test_bar_state_machine.py` | 33 unittest cases: artifact invariants, b16 alignment, all 46 vectors, multi-step scenarios, guards (incl. T12/T13 BooleanOR + Idle skip), blocker detection |
| `tools/ci/validate_repo.py` | Adds `bar-state-machine-validate` and `bar-state-machine-unittest` checks |

Commands and observed outputs:

```text
python tools\gameplay\bar_state_machine\bar_state_machine_model.py
bar-state-machine simulator: vectors=46 failures=0

python tools\gameplay\bar_state_machine\validate_bar_state_machine.py
bar-state-machine validate: checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774
PASS

python tests\gameplay\test_bar_state_machine.py -v
Ran 33 tests in 0.067s
OK
```

Optional source re-verification (needs original cache; not committed):

```text
python tools\gameplay\bar_state_machine\validate_bar_state_machine.py ^
  --probe <tmp>\p05_state_probe.json ^
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
bar-state-machine validate: checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774
external[probe]: checked=153 ok=153 failures=0
external[exe]: checked=30 ok=30 failures=0
PASS
```

## Handoff

- Runtime/gameplay implementers should consume
  `analysis/gameplay/bar_state_machine_recovered.json` as the authoritative
  recovered contract; do not invent replacements for `T29` or the four orphan
  entry callers (`Q3`).
- Keep `analysis/gameplay/state_machine.json` unchanged unless the legacy C++
  evidence tests are deliberately migrated; the recovered JSON references its
  SHA-256 and records all differences.
- PS4 console verification remains pending; this work is host-side recovered
  logic and deterministic trace verification only. No original game files were
  committed and no iOS-port material was used.
