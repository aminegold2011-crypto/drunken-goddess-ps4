# p40 — Bar state machine function dossier (T01–T29, Q1–Q8)

Generated deterministically from `analysis/rev/bar_state_machine_functions.json` by
`tools/rev/render_bar_dossier_md.py`. All addresses are shipping-exe VAs; all Kismet
citations are expression offsets (`@N`) in the named cooked package (fresh 41-package
probe, loaded 41 / failed 0). No original game files are committed.

## Provenance

- Task: **p40** — RE squad: bar state machine (T01-T29, Q1-Q8) function dossier
- Generated: 2026-12-30
- Shipping exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151393064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`)
- State probe: `p40_state_probe.json` schema `dgps4.state_probe/1` tool `tools/gameplay/state_probe` cue4parse `1.2.2.202612`, requested/loaded/failed = 41/41/0
- Extra UINav probe: requested/loaded/failed = 6/5/1 (WB_UINavButton_Text, WB_UINavButton_NoImage, WB_Title, WB_GameMenu_OpenButton, WB_GameMenu_SoulButton loaded; WB_SettingMenu not found)
- Event scripts: `analysis/gameplay/event_scripts_decoded.json` sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` (126 assets, 6547 exports)
- State machine JSON: `analysis/gameplay/state_machine.json` (22 states, 42 transitions)
- Tools: Python 3.12.10, pefile 2024.8.26, capstone 5.0.9, state_probe tools/gameplay/state_probe
- `ios_port_used`: false; original game files committed: false

Cooked Blueprint Kismet expressions were extracted with the repo state_probe tool into p40_state_probe.json / p40_uinav_probe.json (not committed; regenerated from originals). Native handlers were disassembled from the shipping exe using pefile+capstone at the listed VAs and pseudocoded. Event scripts were summarized from analysis/gameplay/event_scripts_decoded.json. Deterministic vectors encode each transition predicate. Tools/rev scripts re-verify citations, anchors, scripts and invariants against the originals.

## Summary of results

- Transitions in dossier: **42** (main game T01–T29: 29, global G01–G13: 13)
- p40 confirmed/resolved transitions: T01, T02, T03, T04, T05, T06, T07, T08, T09, T10, T11, T12, T13, T14, T15, T16, T17, T18, T19, T20, T21, T22, T23, T24, T25, T26, T27, T28, G01, G02, G03, G04, G05, G06, G07, G08, G09, G10, G11, G12, G13
- p40 partial/blocker transitions: (none)
- p40 hypothesized/unobserved: T29
- Questions resolved: Q1, Q2, Q4, Q5, Q6, Q7, Q8; partial: Q3
- Native function anchors (sha256-verified prefixes): **30**; deterministic vectors: **45**; event scripts digested: **29**; blockers: **4**
- Legacy `state_machine.json` confidence distribution preserved (31 confirmed / 5 mixed / 6 hypothesized) because `tests/gameplay/test_main_game_session_evidence.cpp` pins those fields; p40 corrections live in `p40_*`/`p40_validation` keys and this dossier.

## Native functions (shipping exe)

| # | Symbol (recovered) | VA | Confidence |
|---|---|---|---|
| 1 | BCS_MainGameStateAbility::TransitionToNextState (UFunction impl) | `0x144E03940` | high (disassembled) |
| 2 | BCS_MainGameSubsystem::RestartMainGame | `0x144DF5ED0` | high (disassembled) |
| 3 | BCS_MainGameSubsystem::StartMainGame | `0x144DF81F0` | high (disassembled) |
| 4 | BCS_ChobiCommand::StartMainGame (UFunction exec impl) | `0x144D74A90` | high (disassembled) |
| 5 | BCS_ChobiCommand::RestartMainGame (UFunction exec impl) | `0x144D735C0` | high (disassembled) |
| 6 | BCS_GamePhaseSubsystem::StartGamePhase (base) | `0x144DD6B90` | high (disassembled) |
| 7 | BCS_GamePhaseSubsystem::EndGamePhase (base) | `0x144DD6B60` | high (disassembled) |
| 8 | BCS_MainGameSubsystem::StartGamePhase (override, vtable +0x2f0) | `0x144DF8240` | high (disassembled, long body summarized) |
| 9 | BCS_SearchModeSubsystem::Start (UFunction impl) | `0x144E200F0` | medium-high (disassembled entry/guards; long delegate init summarized) |
| 10 | BCS_PlayerProgressSubsystem::AchieveEnding | `0x144E051A0` | high (disassembled) |
| 11 | ShowEnding (native UI helper, rcx=controller/owner, rdx=ending data ptr) | `0x144D86610` | medium (disassembled; UI helper symbols partially inferred) |
| 12 | HideEnding (native UI helper) | `0x144D7F010` | medium (disassembled) |
| 13 | BCS_GameMenuWidget (WB_GameMenu native base) constructor | `0x144E5E450` | high (disassembled) |
| 14 | WB_GameMenu::OnWidgetInitialized / button delegate binding (+0x340 virtual) | `0x144E60760` | high (disassembled) |
| 15 | WB_GameMenu::OpenTrickList | `0x144E60D70` | high (disassembled) |
| 16 | WB_GameMenu::SettingButton handler | `0x144E60CE0` | medium-high (disassembled) |
| 17 | WB_GameMenu::TitleButton handler | `0x144E617D0` | high (disassembled) |
| 18 | WB_GameMenu::QuitButton handler | `0x144E617B0` | high (disassembled) |
| 19 | WB_GameMenu::OpenConfirmDialog | `0x144E60B70` | high (disassembled) |
| 20 | WB_GameMenu::OnConfirmDialogResult callback | `0x144E60190` | high (disassembled) |
| 21 | WB_GameMenu::DeferredConfirmExecute | `0x144E5E7E0` | high (disassembled) |
| 22 | WB_GameMenu::HandleOutAnimationFinished impl | `0x144E60320` | high (disassembled) |
| 23 | WB_GameMenu::BackButton handler | `0x144E5FC80` | high (disassembled) |
| 24 | WB_GameMenu (+0x350 virtual override) | `0x144E604A0` | medium-high (disassembled) |
| 25 | WB_GameMenu (+0x358 virtual override / likely NativeDestruct) | `0x144E606A0` | medium-high (disassembled) |
| 26 | WB_GameMenu::OpenGameMenu impl | `0x144E5DCD0` | high (disassembled) |
| 27 | WB_GameMenu soul-button binding helper | `0x144E5F640` | medium (disassembled) |
| 28 | WB_GameMenu label/counter init helper | `0x144E60F20` | medium (disassembled) |
| 29 | StartMainGame event-scene hook registration | `0x144DF2400` | medium (disassembled) |
| 30 | StartMainGame event-scene world setup helper | `0x144DF8000` | low-medium (disassembled head only) |

### Pseudocode and evidence

#### 1. `0x144E03940` — `BCS_MainGameStateAbility::TransitionToNextState (UFunction impl)`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `cb2ad41c91a64b86bdf7efa323a8c0a7682d02cdb15bfaa2e655de5ca86be254`, first16 `48895c241848897c242055488d6c24a9`
- Callers/trigger: Called by every GA_MainGameState_* Blueprint ExecuteUbergraph through UFunction exec thunk 0x144d2a980 (table entry), direct K2 call in Start/PlayDrinkToBoard/SelectTrickCard/SelectedGlassBoth/DrawCard/SuggestChangeRules/ChoiseSkillItem/ReduceAlcohol/CustomDeck; also CoinFlip/Bust* descendant states via the same base helper.
- References: 0x144e03940 disassembly (pefile+capstone); 0x144d38f20 called with constructed actor-info/params; 0x1476a4fb0 class pointer; UFunction exec thunk 0x144d2a980

```text
rcx = ability instance; rbx = rcx
world = 0x14487bef0(rcx)  // owner/world resolver
if !world: goto epilogue
sys = 0x141504aa0(world+0x10) or 0x141504aa0(world+0x8); if !sys: goto epilogue
mgr = 0x1424009c0(sys); if !mgr: goto epilogue
if (mgr[0x18d] & 8) != 0: goto epilogue  // suppress-transition flag
build FGameplayAbilityActorInfo-like struct at [rbp-0x59]: Class ptr=0x1476a4fb0(kind), zeroed fields, [rbp+0x6f]=[rbx+0x490] (owner actor ref)
0x144d38f20(actorInfo=0x14487b540(rbx), r8=&params, r9=&struct, 0, -1, inputId=0?)
epilogue: rax=[rbx]; rcx=rbx; jmp [rax+0x430]  // base ability EndAbility/finish virtual
```

Note: TransitionToNextState itself only resolves the world/subsystem, early-outs on manager flag [0x18d]&8, and invokes 0x144d38f20; the actual next-state ability class comes from each state CDO NextStateAbilityClass consumed by the resolver (0x144d38f20) and activation path, which is native engine/ability plumbing. BP assets store NextStateAbilityClass; K2 TransitionToNextState call site offsets are the authoritative transition edges.

#### 2. `0x144DF5ED0` — `BCS_MainGameSubsystem::RestartMainGame`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `88cc8a91333b45069e10070cf15c538a04ee76ef1683a13ccb7fad57e3bd0b4c`, first16 `40574883ec3080795800488bf90f84b2`
- Callers/trigger: BCS_ChobiCommand_RestartMainGame exec 0x144d735c0 (CS_Battle_Draw BCS_ChobiCommand_RestartMainGame_1); StartMainGame 0x144df81f0 when bEventScene=0 tail-jumps vtable+0x2f0
- References: 0x144df5ed0; vtable slots +0x2f0/+0x2f8; 0x144dab010 per-slot reset helper

```text
if this[0x58] == 0: return false          // not in game phase
if this[0x458] != 0: return false         // start/restart already pending
this[0x459] = 1                          // restart in progress
call vtable[0x2f8](this)                  // EndGamePhase (override/main gameplay teardown)
for obj in {this[0xb0], this[0xb8]}:     // two controller/actor slots
    inner = obj ? obj[0x340] : 0
    if inner: inner[0x120] = 0; 0x144dab010(inner, 0, 0)
if this[0x58] != 0:                       // re-entered during teardown
    this[0x459] = 0; return false
this[0x458] = 0
vtable[0x2f0](this)                       // StartGamePhase
this[0x459] = 0; return StartGamePhase result
```

Note: Resolves Q3 resume mechanism after BustBoth: CS_Battle_Draw -> RestartMainGame -> EndGamePhase -> reset two slots -> StartGamePhase; StartGamePhase override restarts the main game loop at Start state.

#### 3. `0x144DF81F0` — `BCS_MainGameSubsystem::StartMainGame`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `ee6bf192378858b6d0c0b7d5dbd2a14d3e96b25cae6f5694f945518de9ff68df`, first16 `40534883ec2080795800488bd9740832`
- Callers/trigger: BCS_ChobiCommand_StartMainGame exec 0x144d74a90 (CS_EVENT_000_01 StartMainGame EventScene=True); StartMainGame() no-arg path in CS_EVENT_000_01; StartSearchMode commands handled separately
- References: 0x144df81f0; 0x144df2400; 0x144df8000

```text
if this[0x58] != 0: return false
this[0x458] = dl                      // bEventScene / start flag
if dl == 0: tail-jmp vtable[0x2f0](this)   // StartGamePhase override 0x144df8240
0x144df2400(this)                     // register OnCoinChangedForTrickCondition hook on subsystem object stored at this+0x660
0x144df8000(this)                     // world-level setup/teardown helper
tail-jmp 0x144dd6b90(this)            // base StartGamePhase (no MainGame override init)
```

Note: Event-scene path (dl!=0) calls base StartGamePhase 0x144dd6b90 directly after event hooks; normal path tail-calls the MainGame override 0x144df8240. Observed command property CS_EVENT_000_01 K[3] BCS_ChobiCommand_StartMainGame(EventScene=True) and a default call.

#### 4. `0x144D74A90` — `BCS_ChobiCommand::StartMainGame (UFunction exec impl)`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `70a9414b120283a16b22ebe9429b1e4d493101d82b289c27ea786e45e3e78d23`, first16 `40534883ec20488bd9e8a21cfeff4885`
- Callers/trigger: Command object emitted by CS_EVENT_000_01 (K[3], K~)
- References: 0x144d74a90; 0x144d56740; 0x144d56ca0

```text
cmd = rcx; [rbx+0x98] = EventScene bool property
world = 0x144d56740(cmd)  // outer/world resolver
sub = 0x144d56ca0(world)  // get BCS_MainGameSubsystem
if sub: 0x144df81f0(sub, cmd[0x98])
return false (al=0)
```

Note: Command wrapper for StartMainGame.

#### 5. `0x144D735C0` — `BCS_ChobiCommand::RestartMainGame (UFunction exec impl)`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `67c8141d36b75e31f92dca9266b91d5e4867f29af0ba35e33f360df57b13ed8e`, first16 `40534883ec20488bd9e87231feff4885`
- Callers/trigger: CS_Battle_Draw export 18 BCS_ChobiCommand_RestartMainGame_1 (execution order index 19)
- References: 0x144d735c0; 0x144d56740; 0x144d56ca0

```text
world = 0x144d56740(cmd); sub = world ? 0x144d56ca0(world) : 0
if sub: 0x144df5ed0(sub)
return false (al=0)
```

Note: Command wrapper for RestartMainGame; proves CS_Battle_Draw drives the native restart.

#### 6. `0x144DD6B90` — `BCS_GamePhaseSubsystem::StartGamePhase (base)`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `7a6e0fbfe99a22ab1ce5b64b0ea463b48f6d31d20cc32772667e3addb9e019e0`, first16 `40564883ec5080795800488bf1740832`
- Callers/trigger: BCS_MainGameSubsystem override 0x144df8240 (calls base at 0x144df8b07); StartMainGame event path tail-jmp 0x144dd6b90; LV_Sandbox_MainGame K[13]/K[14] @322; BP_PlayerController_MainGame K[3]@45, K[104]@2409; BP_Drinker_Player OnStartGamePhase handler
- References: 0x144dd6b90; vtable 0x7905520 +0x2f0; 0x142302eb0 multicast broadcast

```text
if this[0x58] != 0: return false
this[0x58] = 1                         // bIsGamePhase = true
world = 0x142f07690(); list = world ? world+0x9e8 : 0; filter class via 0x144cfb830/0x144cee190
iterate matching subsystem/actor list; for each entry != this: call vtable[0x2f8](entry)  // EndGamePhase on peers
broadcast delegate at this+0x38 via 0x142302eb0 (OnStartGamePhase)
return true
```

Note: Confirms Q1/G09: native StartGamePhase does not grant GA_MainGameState_Start; it broadcasts OnStartGamePhase, and BP_Drinker_Player handler grants/activates Start with Level=FinishedOpening?1:0.

#### 7. `0x144DD6B60` — `BCS_GamePhaseSubsystem::EndGamePhase (base)`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `599e62dfe77389d99eaa4a7d4aea6520b4755eb39ef85a0fc8f0f5ce902dbab6`, first16 `4883ec2880795800750732c04883c428`
- Callers/trigger: RestartMainGame 0x144df5ed0 calls vtable[0x2f8]
- References: 0x144dd6b60; vtable 0x7905520 +0x2f8

```text
if this[0x58] == 0: return false
this[0x58] = 0
broadcast delegate at this+0x48 via 0x142302eb0 (OnEndGamePhase)
return true
```

#### 8. `0x144DF8240` — `BCS_MainGameSubsystem::StartGamePhase (override, vtable +0x2f0)`

- Confidence: high (disassembled, long body summarized)
- Anchor: prefix32 sha256 `f521c2cd564dc4d20bd440ecbca4afabd2c46c1af111dd632b26bbcc35009de4`, first16 `48895c2410488974241848897c242055`
- Callers/trigger: vtable 0x790b678 +0x2f0; StartMainGame normal path tail-jmp vtable+0x2f0; G08 map fall-through / BP_PlayerController_MainGame
- References: 0x144df8240; 0x144dd6b90 call site 0x144df8b07; 0x144df17e0/0x144df1a10 round helpers

```text
if this[0x58] != 0: return false
if this[0x5d0] != 0: return false      // initialization/guard flag
obj = 0x141504aa0(this+0x5c8); if obj && obj[0x110] != 4: return false
reset gameplay state: this[0x66b]=0; this[0x2d8]=0; clear TArray at +0x2e0; this[0x2f0]=-1; reset +0x328; this[0x45a]=0; this[0x45c]=-1
if this[0x459]==0: compute round/level parameters via 0x144df1a10 / 0x144df17e0 / 0x144e0a880 / 0x144de6b00 (round index clamp; default 12)
call 0x144e35b20 / 0x144e2e9b0 (level/event lookups); if 0x144e03a70 returns object with +0x138 non-null, validate class and set this[0x5d0]=1, register weak ptr at this+0x5c8, broadcast +0xb0/+0xd0 delegates
reset counters/flags: this[0x45a], [0x45c], [0x644], [0x378]=0, scale +0x398..0x3a0=1.0, clear arrays +0x3e0.., +0x634=0, [0x638]=r15d (1), [0x63c]=0, [0x460]=0
init runtime helpers 0x144dea530, 0x144df5da0, 0x144deda10, 0x144ded950 ...
finally calls base StartGamePhase 0x144dd6b90 at 0x144df8b07; returns base result (r14b)
```

Note: Long subsystem initializer; exact semantic names of helper calls 0x144df1a10/0x144de6b00 not recovered. Q1 only needed the StartGamePhase -> delegate path, confirmed.

#### 9. `0x144E200F0` — `BCS_SearchModeSubsystem::Start (UFunction impl)`

- Confidence: medium-high (disassembled entry/guards; long delegate init summarized)
- Anchor: prefix32 sha256 `09b2e9e13178f1584e619ee4e7a45de36921ba85e6237993a9aa0e3082b57677`, first16 `4053565741574883ec3880b9f1010000`
- Callers/trigger: BustPlayer @3867 Start(false,false); BustBartender @2389 Start(true,false); BP_PlayerController_MainGame @2344 Start(true,false) / @3253 Start(false,false)
- References: 0x144e200f0; UFunction exec thunk 0x144d2a550; kismet EX_Context calls with Parameters=[EX_True(),EX_False()] / [EX_False(),EX_False()]; strings 0x14793ce00 "OnUpdateAlcohol"

```text
rcx=this; dl=arg1 (bool); r8b=arg2 (bool)
if this[0x1f1] != 0: return
this[0x1f0] = 0
if r8b != 0: return
sys = 0x144e1a2a0(); if !sys: return
sys[0x41c] = r8b; this[0xc8] = r8b
if this[0x1f1] != 0: return
register/bind delegates (0x141304350 with "OnUpdateAlcohol" @0x14793ce00 and other names at 0x14793cec8/0x14793cee8)
initialize search-mode runtime state fields; store delegate handles; return
arg2 (r8b) is mirrored into subsystem+0x41c and this+0xc8; arg1 (dl) selects branch at 0x144e2019a/0x144e2019f
```

Note: Parameter names not present in exe metadata; arg order in serialized Kismet Parameters arrays is listed as-is. Win/EventScene property names come from BCS_ChobiCommand_StartSearchMode script properties; native command wrapper for StartSearchMode was not disassembled (next probe).

#### 10. `0x144E051A0` — `BCS_PlayerProgressSubsystem::AchieveEnding`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `5cb85668e5441aaccde90fbc1694a671e02d35dd8fde6a20294164072107e33f`, first16 `85d20f84df01000053574883ec284889`
- Callers/trigger: CS_Battle_GameOver K[0] AchieveEnding(1); CS_EVENT_100_00 AchieveEnding(2); CS_EVENT_END02/03/05..10/CHALLENGE_100 AchieveEnding(3..11)
- References: 0x144e051a0; 0x144e09c70; array dedup at [0x3d8]+0x168; 0x14211c740

```text
rcx=this, edx=EndingID
if EndingID == 0: return
prog = 0x144e09c70(this)
if this[0x3d8] == 0: this[0x3d8] = resolve subsystem via 0x144d0b220 + 0x14287b1f0 (class-checked)
if prog: iterate prog+0x158 TArray (flags/ending state); if applicable mark byte prog[0x41a]=1 and broadcast prog+0xb0 delegate(true) and prog+0xd0 delegate(EndingID)
dedup-append EndingID to uint array at [this+0x3d8]+0x168 (0x14113f360 grow if full, 0x14115d...); if byte prog[0x41a]==0 set 1 and broadcast prog+0xb0
0x14211c740(this+0xe0, EndingID)  // record/save ending id
```

Note: Confirms ending IDs 1..11 are persisted/deduplicated by native AchieveEnding; exact progress-record field semantics via helper 0x14211c740 not fully symbolized.

#### 11. `0x144D86610` — `ShowEnding (native UI helper, rcx=controller/owner, rdx=ending data ptr)`

- Confidence: medium (disassembled; UI helper symbols partially inferred)
- Anchor: prefix32 sha256 `25b5b2dd94e2747636df3ff00e4f1ebcf3cbff6b05cf70323d8e1705fc5f0d34`, first16 `405553574156488d6c24c14881ecb800`
- Callers/trigger: Event script command BCS_ChobiCommand_ShowEnding (CS_Battle_GameOver, CS_EVENT_100_00, END02..10, CHALLENGE_100)
- References: 0x144d86610; callback 0x144d86940; 0x144d61f60/0x144d61d40/0x144d61c90 stringtable helpers; 0x144cee190 singleton

```text
release pending refs this[0xf0]/this[0xf8] via 0x141176cc0(this[0xf0]+0x380, this[0xf8])
validate this, resolve world/controller via 0x142f1e400() + 0x144484390(this+0x98, this, ...)
resolve global UI/audio singleton 0x144cee190(); lazily init singleton+0x118 via 0x1413ee610
apply localized ending fields (heading/name/voice) through stringtable helpers 0x144b64f60 / 0x144d61f60(..., stringtable 0x1479393e8) / 0x144d61d40 / 0x144d61c90; track globals at 0x1489189c0
schedule cleanup/timer callback 0x144d86940 (releases [rbx+0xf0]/[rbx+0xf8] then 0x144d56700)
return
```

Note: UI widget construction details inside helper 0x144484390 were not fully symbol-resolved; behavior is bounded by script arguments (Thumbnail Image, Heading, Voice, Name, FadeSeconds) and WB_Ending_Kari.

#### 12. `0x144D7F010` — `HideEnding (native UI helper)`

- Confidence: medium (disassembled)
- Anchor: prefix32 sha256 `c54e75f58c85a928f3591796132d663d0a93b3c1bd71216e6da22132fc7d48d7`, first16 `48895c2420574883ec20488bd9488b89`
- Callers/trigger: BCS_ChobiCommand_HideEnding in CS_Battle_GameOver (K[6], FadeSeconds=0.3 KeepBackSeconds=0.2)
- References: 0x144d7f010; 0x144d61f60; 0x143dbe0a0

```text
release this[0xa8]/this[0xb0] ref via 0x141176cc0(this[0xa8]+0x380, this[0xb0]); zero both
resolve singleton 0x144cee190(); lazily init +0x118
look up ending widget/component via 0x144d61f60(fields at singleton[0x118]+0x388, name 0x147938fa0), class-check via 0x143dbe0a0
hide/remove widget via virtual call at end of function
```

#### 13. `0x144E5E450` — `BCS_GameMenuWidget (WB_GameMenu native base) constructor`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `11923ab1fdf0f97f8cf9dbcdb21e0ed859d960eab2a3857a5f0e9bcbbdc81155`, first16 `48895c241048896c2418565741544156`
- Callers/trigger: UObject construction of native parent class BCS_GameMenuWidget for /Game/Bacchus/Art/UI/GameMenu/WB_GameMenu
- References: 0x144e5e450; vtable 0x147903f68; registration 0x144d0a580, class slot 0x148afd710, record file offset 0x78ccc30

```text
vtable = 0x147903f68; this[0x28]=0x147904558; this[0x178]=0x147904598
zero fields +0x560..+0x6e8; initialize FText members +0x668/+0x678/+0x688/+0x698/+0x6a8 via 0x1411e5940
+0x6b8/+0x6c0 = 0; word +0x6c8 = 0; byte +0x6ca = 0; qwords +0x6d0..+0x6e8 = 0
call super ctor 0x144d0e39e -> base 0x144d113a0 (BCS_MenuRootWidget -> UINavWidget)
```

Note: Field map derived from ctor + handlers: +0x610..+0x630 five UINav buttons, +0x648 TrickListWidgetClass, +0x650 ConfirmDialogClass, +0x658 FName-checked pointer (quit prep guard), +0x660 quit transition widget class, +0x698/+0x6a8 confirm FTexts, +0x6c8 confirm mode (1 title / 2 quit), +0x6c9 action in progress, +0x6ca out-anim in progress, +0x6e0 weak ptr active dialog.

#### 14. `0x144E60760` — `WB_GameMenu::OnWidgetInitialized / button delegate binding (+0x340 virtual)`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `9e3200bd30b40b719f73cce71daf0a7cc78b830a13db86db4aaaddb3ca08e5ea`, first16 `40555356488bec4883ec40488bd9e83d`
- Callers/trigger: Native registration slot +0x340 in child vtable 0x147903f68
- References: 0x144e60760; slots +0x610/+0x618/+0x620/+0x628/+0x630; handler VAs 0x144e60d70/0x144e60ce0/0x144e617d0/0x144e617b0/0x144e5fc80

```text
call parent 0x144e3adb0
bind NavComponent delegates at comp+0x358: +0x610 -> 0x144e60d70 (OpenTrickList), +0x618 -> 0x144e60ce0 (Setting), +0x620 -> 0x144e617d0 (Title), +0x628 -> 0x144e617b0 (Quit), +0x630 -> 0x144e5fc80 (Back)
if [this+0x568] (exit animation) non-null: resolve FName "HandleOutAnimationFinished" and bind 0x143dc5470 -> 0x144e60320
```

Note: Button-to-handler mapping is inferred from the order of bindings at +0x610..+0x630 matching the widget tree order in WB_GameMenu.json (TrickListButton, SettingButton, TitleButton, QuitButton, BackButton) and matching handler semantics; label confidence high but not runtime-observed.

#### 15. `0x144E60D70` — `WB_GameMenu::OpenTrickList`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `c0bcc94ef957682ea5743958f9fe2368aa650fdc6323bd96938cfd8646c9757a`, first16 `40574883ec3080b9ca06000000488bf9`
- Callers/trigger: +0x610 button handler (TrickListButton); UFunction OpenTrickList 0x79045d0 -> thunk 0x144d260e0
- References: 0x144e60d70; 0x143dc77f0 CreateWidget

```text
if guard: uses [this+0x648] TrickListWidgetClass
CreateWidget 0x143dc77f0(player, [this+0x648]) ; class check 0x144d2ec50 ; 0x144cb7410(this, widget, 0, 0, 0x5f)
```

#### 16. `0x144E60CE0` — `WB_GameMenu::SettingButton handler`

- Confidence: medium-high (disassembled)
- Anchor: prefix32 sha256 `026ca2525b8bdd8d6cccea0b86cddccfba1af26cd919415e3920ff0aedbd8597`, first16 `40534883ec2080b9ca06000000488bd9`
- Callers/trigger: +0x618 button handler (SettingButton)
- References: 0x144e60ce0

```text
if [this+0x6ca]==0: 0x144dbdc30; vcall [vtable+0x2c8]; 0x144dc0e80; 0x143d9e310(this, 0)
build string/name at +0x6d0 via 0x1411fe200/0x1411c7b60/0x14115f950 (menu navigation / open settings)
```

Note: Exact navigation target label built at +0x6d0 not string-resolved; handler identity from +0x618 binding.

#### 17. `0x144E617D0` — `WB_GameMenu::TitleButton handler`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `4963430ff3d7c8740ed61e8de1f4b80c331f15b3800174df45d91e0640a64853`, first16 `80b9ca06000000750e4c8d8198060000`
- Callers/trigger: +0x620 button handler (TitleButton)
- References: 0x144e617d0; OpenConfirmDialog 0x144e60b70

```text
if [this+0x6ca]==0: call OpenConfirmDialog(this, mode=1, msg=&this[0x698])  // ConfirmTitleMessage
```

#### 18. `0x144E617B0` — `WB_GameMenu::QuitButton handler`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `60bc2ff92eb0d2a4e35881a787bf59ae0df8cf3c6ad4b9036dd36a98d00cc3ab`, first16 `80b9ca06000000750e4c8d81a8060000`
- Callers/trigger: +0x628 button handler (QuitButton)
- References: 0x144e617b0; OpenConfirmDialog 0x144e60b70

```text
if [this+0x6ca]==0: call OpenConfirmDialog(this, mode=2, msg=&this[0x6a8])  // ConfirmQuitMessage
```

#### 19. `0x144E60B70` — `WB_GameMenu::OpenConfirmDialog`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `738548604ab0f5bb5b46f8666b035c89f1e85ece1471657d6255647bb3ee6714`, first16 `40555741564883ec4080b9ca06000000`
- Callers/trigger: TitleButton 0x144e617d0 mode=1; QuitButton 0x144e617b0 mode=2
- References: 0x144e60b70; 0x144e7b100; 0x144cb7410

```text
if this[0x6ca] != 0 or this[0x6c9] != 0: return
resolve dialog class TSubclassOf [this+0x650] (0x144d93580)
player = vcall [vtable+0x2c8]; dialog = CreateWidget 0x143dc77f0(player, class); class check 0x144d0ce60
this[0x6c8] = mode (1 title, 2 quit)
0x144e7b100(dialog, msg FText*)  // set message text
bind dialog+0x560 delegate -> 0x144e60190 (weak this); 0x144cb7410(this, dialog, 0,0, 0x78)  // add Z=120
```

#### 20. `0x144E60190` — `WB_GameMenu::OnConfirmDialogResult callback`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `f5c1e47146375f027c78ae91b318abeebbcdc24c3606394dbd8c3c0c88dfbfcf`, first16 `40534883ec60488bd984d2750c8891c8`
- Callers/trigger: Dialog delegate bound in OpenConfirmDialog 0x144e60b70
- References: 0x144e60190; callback vtable 0x14793e680; 0x141161720; target 0x144e5e7e0

```text
rcx=this, dl=confirmed
if !confirmed: this[0x6c8]=0; return
if this[0x6c9]!=0: return; if this[0x6c8]==0: return
this[0x6c9]=1
create weak ptr to this (0x141502df0, unique id 0x1411688d0/0x141168230)
allocate 0x28-byte callback (vtable 0x14793e680) holding weakptr + uniqueid + mode byte
schedule deferred callback 0x141161720 with fire time 0.0; target 0x144e5e7e0
```

#### 21. `0x144E5E7E0` — `WB_GameMenu::DeferredConfirmExecute`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `a1f19158b6882e130f0a5f484142b4411c088c7027fa55af1feaf4ce7bd12b96`, first16 `48895c2410488974241848897c242055`
- Callers/trigger: OnConfirmDialogResult 0x14460190 schedules this deferred callback
- References: 0x144e5e7e0; 0x142978a40 (quit console command); 0x142892ed0 (level travel with options); string 0x147938b48 "From=Menu?"; 0x143dc77f0 CreateWidget

```text
resolve weak ptr via 0x141504aa0 -> rdi = WB_GameMenu; r14 = [rdi vtable+0x170]; r12 = [rdi vtable+0x2c8] (owner player)
mode = byte [callback+8]
if mode == 2 (Quit):
    if [rdi+0x658] is a valid FName-like entry: 0x144e3bee0(rdi,1); 0x144dbdc30(rdi); 0x144dbc940(ctrl,"Q");
        if [rdi+0x660] widget class valid: w=CreateWidget(0x143dc77f0, player, class, 0); w vtable[0x2b0](w, 3)  // show transition widget Z=3
    @0x144e5ecfc common: vcall [rdi vtable+0x5c8](rdi, 1, 0); if r14 && [r14+0x228]: 0x144d76130 -> 0x144e2cd30
    @0x144e5f579: 0x142978a40(r14, r12, 0, 0)  // console-exec "quit" (variant selects "quit background"/"quit force"/"quit")
if mode == 1 (Title):
    singleton = 0x144cec630(0); name = singleton->[0x118] FString (+0x268/+0x270, copied 0x144c88440)
    if name non-empty: append options FString "From=Menu?" (0x147938b48 via 0x14115eb50)
    0x142892ed0(r14, &{qword, FString}, b=1, options)  // OpenLevelBySoftObjectPtr/level travel to title map (helper calls 0x142892cf0 -> 0x14304a500/0x14304a4b0)
    epilogue
```

Note: Helper symbol names 0x144cec630 (level-name provider), 0x142892ed0 (travel helper) and 0x142978a40 (console exec) are inferred from observable behavior/strings, not symbol metadata. Mode-2 common path closes menu from player and executes quit; mode-1 travels to title with option From=Menu?.

#### 22. `0x144E60320` — `WB_GameMenu::HandleOutAnimationFinished impl`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `6db7c547af804b6faf060540f7bdbd961a60319c3b70bd52b163cff51de7a57a`, first16 `80b9ca06000000740f488b014533c033`
- Callers/trigger: UFunction HandleOutAnimationFinished 0x79045c0 -> thunk 0x144d22710
- References: 0x144e60320

```text
if [this+0x6ca] != 0: vcall [vtable+0x5c8](this, 0, 0)  // close from player after out-anim
```

#### 23. `0x144E5FC80` — `WB_GameMenu::BackButton handler`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `7cb471110ecbfd07c5600641f49fb629f1a3cf453438cec69449a962f00eb9e7`, first16 `40534883ec50488bd9e8a2dff5ff4885`
- Callers/trigger: +0x630 button handler (BackButton)
- References: 0x144e5fc80; 0x143dd7730; vtable slot +0x5c8

```text
0x144dbdc30(this); 0x144dbc940(ctrl, "C")
if [this+0x6c9]!=0 or [this+0x6ca]!=0: return
if [this+0x568] (exit anim) == 0: vcall [vtable+0x5c8](this, 0, 0); return
this[0x6ca] = 1; 0x144e3bee0(this, ...);
if [this+0x560] entry anim is playing (0x143dce9f0): stop it (0x143ddd820)
play [this+0x568] via 0x143dd7730(anim, 1, 0, 0, xmm3=0, 0, bool 0)
if [this+0x6ca]!=0 && 0x1422d17b0(): reset [0x6ca]=0; vcall [vtable+0x5c8](this,0,0)
```

#### 24. `0x144E604A0` — `WB_GameMenu (+0x350 virtual override)`

- Confidence: medium-high (disassembled)
- Anchor: prefix32 sha256 `04d23e9dc12886c59274475c354cce6d782dafca86dc210110dc7cd5f91054c0`, first16 `40534883ec504889742468488bd94889`
- Callers/trigger: child vtable 0x147903f68 slot +0x350
- References: 0x144e604a0; 0x144e5f640; 0x144e60f20

```text
0x143d87310; 0x144d76130
manage weak ptr [this+0x6e0] active dialog: unbind old dialog; 0x144e5f640(this) bind soul buttons; set [this+0x5f8] widget vtable[0x2b0](1)
0x144e3ab60; zero [0x6c9]/[0x6c8]; 0x144e60f20(this) init labels/counters
handle [this+0x638] widget; play [this+0x560] entry animation via 0x143dd7730
```

Note: Likely OnOpen/Refresh handler; exact virtual name not in exe metadata.

#### 25. `0x144E606A0` — `WB_GameMenu (+0x358 virtual override / likely NativeDestruct)`

- Confidence: medium-high (disassembled)
- Anchor: prefix32 sha256 `77fdc40c7a861ca374cf2c195f8bd6053533a1b43bb68455c652147c7662d5de`, first16 `48895c2408488974241048897c241841`
- Callers/trigger: child vtable 0x147903f68 slot +0x358
- References: 0x144e606a0

```text
this[0x6ca]=0; unbind weak [this+0x6e0] dialog; clear [this+0x6b8] array; 0x144dbdc30; 0x144dc0790; jmp 0x144e3ab90 (parent destruct)
```

Note: Likely NativeDestruct; exact virtual name not in exe metadata.

#### 26. `0x144E5DCD0` — `WB_GameMenu::OpenGameMenu impl`

- Confidence: high (disassembled)
- Anchor: prefix32 sha256 `de908c6dad1765a73f9ffc86cc91b2e64f406b121b039e7057488a89b336606e`, first16 `48895c2408574883ec20488bd9e84eff`
- Callers/trigger: UFunction OpenGameMenu 0x7903f28 -> thunk 0x144d226f0; also HandleOpenButtonClicked 0x7903f18 -> same thunk/impl
- References: 0x144e5dcd0; thunk 0x144d226f0

```text
0x144dbdc30(this); player = vcall [vtable+0x2c8]; if both non-null: 0x144dc0aa0(...)
```

#### 27. `0x144E5F640` — `WB_GameMenu soul-button binding helper`

- Confidence: medium (disassembled)
- Anchor: prefix32 sha256 `d63556dba811e7ed836077ef744ee8e171832ebd7195c535896e4cee2327fc5d`, first16 `40555741544155488d6c24c14881ecd8`
- Callers/trigger: called from +0x350 handler 0x144e604a0
- References: 0x144e5f640; callbacks 0x144e60340/0x144e60430

```text
iterate SoulButtonClasses [this+0x640]; create soul buttons; bind callbacks 0x144e60340 / 0x144e60430; append to [this+0x6b8] TArray; call virtual at +0x5f0 (0x143d78320)
```

#### 28. `0x144E60F20` — `WB_GameMenu label/counter init helper`

- Confidence: medium (disassembled)
- Anchor: prefix32 sha256 `787bf3b8997e48daf1945b8acadfbd88a6c4ae9e6ac51774f88fae9315a5182e`, first16 `405541544157488d6c24f04881ec1001`
- Callers/trigger: called from +0x350 handler 0x144e604a0
- References: 0x144e60f20

```text
initializes menu button/trick counters and labels referenced by WB_GameMenu layout
```

Note: Body not line-by-line transcribed in this task; not needed for Q6 quit-to-title flow.

#### 29. `0x144DF2400` — `StartMainGame event-scene hook registration`

- Confidence: medium (disassembled)
- Anchor: prefix32 sha256 `e0af385ec4a6ffb58dba79ae5ee16b350adc3eb7cf307455e55aed0ac0af6722`, first16 `48895c2408574883ec20488bf9e8cef3`
- Callers/trigger: StartMainGame 0x144df81f0 event-scene path
- References: 0x144df2400; string 0x14793bd80 "OnCoinChangedForTrickCondition"

```text
target = 0x144df17e0(this) (gameplay/event object); if null return
if target[0x3d8]==0: 0x144e09390(target)
0x144e0a880(target); bind FName "OnCoinChangedForTrickCondition" (0x14793bd80) via 0x141304350 + 0x144c97f10
store weak ref target into this+0x660 (0x141502df0)
```

#### 30. `0x144DF8000` — `StartMainGame event-scene world setup helper`

- Confidence: low-medium (disassembled head only)
- Anchor: prefix32 sha256 `93e2e05efb67f3e3fb1b3cc9db4b4a41f03b4b7cf314b9b8f972ea13a21b8785`, first16 `48895c2418574881ecc0000000488b05`
- Callers/trigger: StartMainGame 0x144df81f0 event-scene path
- References: 0x144df8000

```text
resolves world 0x142f07690, checks 0x142fb5530; gets player/controller via 0x142fb1980; class-check 0x144d2fd90; calls 0x144d88630 on [..+0x4d8]; continues with formatting/fade setup
```

Note: Only the entry sequence was inspected; helper behavior is event-scene presentation/setup. Not needed for transition proof.

## Transition dossiers (T01–T29, G01–G13)

Every entry carries: legacy trigger/condition/evidence (unchanged in state_machine.json),
p40 status, deterministic Kismet citations at expression offsets, native VA references, and
input→next-state vectors. `p40_status` supersedes the legacy confidence label without
mutating the pinned legacy field.

| ID | From | To | Mechanism | Legacy conf | p40 status | Cites | Native refs | Vectors |
|---|---|---|---|---|---|---|---|---|
| T01 | Start | PlayDrinkToBoard | BCS_MainGameStateAbility:TransitionToNextState | confirmed | confirmed | 2 | 2 | 1 |
| T02 | PlayDrinkToBoard | ShuffleDrinksOnBoard | BCS_MainGameStateAbility:TransitionToNextState | confirmed | confirmed | 4 | 1 | 1 |
| T03 | ShuffleDrinksOnBoard | SelectTrickCard | BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceOnDirector | confirmed | confirmed | 3 | 1 | 1 |
| T04 | SelectTrickCard | SelectGlassPlayer | BCS_MainGameStateAbility:TransitionToNextState | confirmed | confirmed | 3 | 1 | 1 |
| T05 | SelectGlassPlayer | SelectGlassBartender | BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed | confirmed | 4 | 1 | 2 |
| T06 | SelectGlassPlayer | SelectGlassPlayer | BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | hypothesized | confirmed | 3 | 1 | 1 |
| T07 | SelectGlassBartender | SelectedGlassBoth | BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed | confirmed | 5 | 1 | 2 |
| T08 | SelectGlassBartender | SelectGlassPlayer | BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData (dynamic class variable) | hypothesized | confirmed | 5 | 1 | 1 |
| T09 | SelectedGlassBoth | DrawCard | BCS_MainGameStateAbility:TransitionToNextState | confirmed | confirmed | 2 | 1 | 1 |
| T10 | SelectedGlassBoth | Cheer | BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed (call) / hypothesized (condition) | confirmed | 4 | 1 | 1 |
| T11 | DrawCard | SuggestChangeRules | BCS_MainGameStateAbility:TransitionToNextState | confirmed | confirmed | 3 | 1 | 1 |
| T12 | SuggestChangeRules | PlayDrinkToBoard | BCS_MainGameStateAbility:TransitionToNextState | confirmed | confirmed | 2 | 1 | 1 |
| T13 | SuggestChangeRules | PlayDrinkToBoard | BCS_MainGameStateAbility:TransitionToNextState | confirmed | confirmed | 4 | 1 | 1 |
| T14 | ChoiseSkillItem | SuggestChangeRules | BCS_MainGameStateAbility:TransitionToNextState | confirmed | confirmed | 3 | 1 | 1 |
| T15 | ReduceAlcohol | PlayDrinkToBoard | BCS_MainGameStateAbility:TransitionToNextState | confirmed | confirmed | 3 | 1 | 1 |
| T16 | CustomDeck | 1stCheers | BCS_MainGameStateAbility:TransitionToNextState | confirmed | confirmed | 2 | 1 | 1 |
| T17 | 1stCheers | SelectGlassBartender | BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed | confirmed | 2 | 1 | 1 |
| T18 | CoinFlip | SelectGlassPlayer | BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed | confirmed | 4 | 1 | 1 |
| T19 | CoinFlip | SelectGlassBartender | BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData (Temp_class_Variable) | hypothesized | confirmed | 8 | 1 | 1 |
| T20 | Cheer | BustPlayer | K2Node_Select of bust ability class + BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed | confirmed | 5 | 1 | 1 |
| T21 | Cheer | BustBartender | K2Node_Select of bust ability class + BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed | confirmed | 4 | 1 | 1 |
| T22 | Cheer | BustBoth | K2Node_Select of bust ability class + BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed | confirmed | 3 | 1 | 1 |
| T23 | BustPlayer | GameOver | BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed (activation) / hypothesized (LP==0 predicate) | confirmed | 4 | 1 | 1 |
| T24 | BustPlayer | SearchMode (subsystem sub-loop) | BCS_SearchModeSubsystem:Start then K2_EndAbility | confirmed (call) / hypothesized (condition) | confirmed | 5 | 2 | 1 |
| T25 | BustPlayer | ChoiseSkillItem | BCS_GlobalAbilitySystem:SendGameplayEventToAll(Turn.End) then BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed (activation) / hypothesized (entry condition and ordering) | confirmed | 6 | 1 | 1 |
| T26 | BustBartender | ChoiseSkillItem | BCS_GlobalAbilitySystem:SendGameplayEventToAll(Turn.End) then BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData | confirmed | confirmed | 4 | 1 | 1 |
| T27 | BustBoth | Terminal (CS_Battle_Draw) | CBS_AsyncAction_RunScript:RunScriptAsync(CS_Battle_Draw) + K2_EndAbility | confirmed (observed terminal behavior) / hypothesized (resume mechanism after draw) | confirmed | 2 | 3 | 1 |
| T28 | Ending_01 | WB_GameOver (UI) | WB_Ending_Kari creates WB_GameOver_C, calls BCS_PlayerProgressSubsystem:AchieveEnding and vcall To GameOver | confirmed | confirmed | 4 | 3 | 1 |
| T29 | Ending trigger (unobserved) | Ending_01 / Ending_02 | Unobserved in probed assets; likely selected by ending logic/script using Ending ID (BCS_MainGameRuleDataAsset has OneNightEndingCount, TripDeathEndingID, ChallengeUnlockEndingID) | hypothesized | reclassified: assets confirmed, trigger unobserved and superseded | 2 | 3 | 1 |
| G01 | Boot.umap (BP_GameMode_Boot / BP_PlayerController_Boot) | Title (WB_Title) | LevelScript creates WB_Boot, WB_Title, calls ShowFirstLanguageSelectIfNeeded(WB_LanguageSelect,10000), WB_Boot.Play LogoMovie, Show Title; WB_Boot.OnFinishFadeOut delegate -> Show Title | confirmed | confirmed | 6 | 1 | 1 |
| G02 | Title (WB_Title) | LV_Sandbox_MainGame | Title button -> DoesSaveDataExist ? OpenConfirmDialog(WB_Setting_Confirm_C, request NewGame) : OpenDifficultySelect(WB_DifficultySelect_C); OnDifficultySelected -> BCS_PlayerProgressSubsystem:StartNewGameWithDifficulty -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "From=NewGame?") | confirmed | confirmed | 5 | 1 | 1 |
| G03 | Title (WB_Title) | LV_Sandbox_MainGame | BCS_PlayerProgressSubsystem:PrepareNormalContinueFromTitle (or PrepareChallengeContinueFromTitle / challenge choice) then OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "From=Continue?") | confirmed | confirmed | 3 | 1 | 1 |
| G04 | Title (WB_Title) | LV_Sandbox_MainGame | BCS_PlayerProgressSubsystem:StartChallengeFromTitle -> GetChallengeStartMapOptions -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options) | confirmed | confirmed | 4 | 1 | 1 |
| G05 | Title (WB_Title) | Quit | OpenConfirmDialog(WB_Setting_Confirm_C, Exit) -> KismetSystemLibrary:QuitGame | confirmed | confirmed | 4 | 1 | 1 |
| G06 | LV_Sandbox_MainGame (LevelScriptActor) | CS_EVENT_000_00 (NewGame intro) | ParseOption("From") -> NotEqual_StriStri(From, "NewGame") K[9] -> JumpIfNot @225 target 369 -> K[16] CS_ScriptArgs -> K[17] RunScriptAsync(CS_EVENT_000_00); binds OnStarted/OnCompleted/OnAborted/OnFailed delegates and calls Activate (K[28]); OnCompleted (entry @1019) clears bStartNewGame | confirmed | confirmed | 3 | 1 | 1 |
| G07 | LV_Sandbox_MainGame (LevelScriptActor) | CS_Search_Continue (continue script) | ParseOption("From") -> NotEqual_StriStri(From, "Continue") K[11] -> JumpIfNot @278 target 840 -> K[30] CS_ScriptArgs -> K[31] RunScript(CS_Search_Continue) | confirmed | confirmed | 3 | 1 | 1 |
| G08 | LV_Sandbox_MainGame (LevelScriptActor) | BCS_MainGameSubsystem:StartGamePhase | Fall-through path (From != NewGame and From != Continue): K[13] LetObj GetWorldSubsystem(BCS_MainGameSubsystem); K[14] LetBool Context(vcall StartGamePhase, return value stored in CallFunc_StartGamePhase_ReturnValue); K[15] PopExecutionFlow | confirmed | confirmed | 2 | 2 | 1 |
| G09 | BCS_MainGameSubsystem:StartGamePhase | GA_MainGameState_Start | Native BCS_MainGameSubsystem::StartGamePhase -> director ASC grants/activates GA_MainGameState_Start_C (native C++ body not present in cooked assets) | hypothesized | confirmed | 2 | 2 | 1 |
| G10 | WB_GameOver | LV_Sandbox_MainGame (Retry) | On Retry (WB_Choise right, bound to On Retry K[106]) -> widget animation K[126] -> Finished_831C0AB5 (entry @4276) -> WB_Choise Fade Out K[138] + Delay 0.6 K[139] (SkipOffset 1222) -> ResetProgressForNewGame K[40], AsyncSaveData K[42], GetRetryOpenLevelOptions K[46], OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, options) K[47] | confirmed | confirmed | 4 | 1 | 1 |
| G11 | WB_GameOver | Boot.umap (Title) | On Title (WB_Choise left, bound to On Title K[104]) -> widget animation K[132] -> Finished_3688DF84 (entry @1710) -> WB_Choise Fade Out K[57] + Delay 0.6 K[58] (SkipOffset 1594) -> OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Boot.Boot", true, "From=Menu?") K[49] | confirmed | confirmed | 2 | 1 | 1 |
| G12 | WB_Title button | WB_DifficultySelect / WB_Confirm | DoesSaveDataExist ? OpenConfirmDialog(WB_Setting_Confirm_C, request NewGame) : OpenDifficultySelect(WB_DifficultySelect_C) | confirmed | confirmed | 3 | 1 | 1 |
| G13 | Boot.umap | LV_Sandbox_MainGame | LoadAsset(LV_Sandbox_MainGame) + OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "") | hypothesized | confirmed | 7 | 2 | 1 |

### T01 — Start → PlayDrinkToBoard

- Mechanism: BCS_MainGameStateAbility:TransitionToNextState
- Trigger: Start ability init/run completes (CS_Battle_Start run)
- Condition: NextStateAbilityClass default = GA_MainGameState_PlayDrinkToBoard_C
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_Start ExecuteUbergraph K[62] @1752 RunScript(CS_Battle_Start); K[64] @1793 TransitionToNextState; CDO NextStateAbilityClass
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_Start.uasset | ExecuteUbergraph_GA_MainGameState_Start | @1793 | Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'`
  - `GA_MainGameState_Start.uasset | ExecuteUbergraph_GA_MainGameState_Start | @1483 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_LocalVariable(Variable={New:{Path:[CallFunc_RunScript_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Start.GA_MainGameState_Start_C:ExecuteUbergraph_GA_MainGameState_Start'}}), EX_FloatConst(Value=600)] StackNode=Class'/Script/Bacchus.BC`
- Native refs: 0x144e03940 TransitionToNextState; 0x144dd6b90 StartGamePhase (broadcast OnStartGamePhase -> BP_Drinker_Player grants GA_MainGameState_Start via ASC K2_GiveAbilityAndActivateOnce)
- Vectors:
  - `V-T01` state=Start inputs={"ability_started": true, "run_script_completed": true} → expected=PlayDrinkToBoard (unconditional K[64] TransitionToNextState (CDO NextStateAbilityClass=PlayDrinkToBoard_C))

### T02 — PlayDrinkToBoard → ShuffleDrinksOnBoard

- Mechanism: BCS_MainGameStateAbility:TransitionToNextState
- Trigger: Drink placement/selection accepted
- Condition: NextStateAbilityClass default = GA_MainGameState_ShuffleDrinksOnBoard_C
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_PlayDrinkToBoard ExecuteUbergraph K[203] @5991 TransitionToNextState; K[106] @3263 RunScript(CS_Battle_Bottle_Wait_Select); K[58]/K[61] Cancel/Confirm scripts; CDO NextStateAbilityClass
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_PlayDrinkToBoard.uasset | ExecuteUbergraph_GA_MainGameState_PlayDrinkToBoard | @5991 | Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'`
  - `GA_MainGameState_PlayDrinkToBoard.uasset | ExecuteUbergraph_GA_MainGameState_PlayDrinkToBoard | @3263 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Bottle_Wait_Select.CS_Battle_Bottle_Wait_Select'), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable_2] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameStat`
  - `GA_MainGameState_PlayDrinkToBoard.uasset | ExecuteUbergraph_GA_MainGameState_PlayDrinkToBoard | @1964 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Bottle_Confirm.CS_Battle_Bottle_Confirm'), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_PlayDr`
  - `GA_MainGameState_PlayDrinkToBoard.uasset | ExecuteUbergraph_GA_MainGameState_PlayDrinkToBoard | @1825 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Bottle_Cancel.CS_Battle_Bottle_Cancel'), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_PlayDrinkT`
- Native refs: 0x144e03940 TransitionToNextState
- Vectors:
  - `V-T02` state=PlayDrinkToBoard inputs={"drink_placement_or_selection_accepted": true} → expected=ShuffleDrinksOnBoard (K[203] TransitionToNextState)

### T03 — ShuffleDrinksOnBoard → SelectTrickCard

- Mechanism: BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceOnDirector
- Trigger: Board shuffle animation/events finish
- Condition: Unconditional at end of shuffle flow
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_ShuffleDrinksOnBoard ExecuteUbergraph K[27] @1093 GiveAbilityAndActivateOnceOnDirector(GA_MainGameState_SelectTrickCard_C); K[22] @1004 K2_EndAbility; K[5]/K[76] SendGameplayEventToAll
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_ShuffleDrinksOnBoard.uasset | ExecuteUbergraph_GA_MainGameState_ShuffleDrinksOnBoard | @1093 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectTrickCard.GA_MainGameState_SelectTrickCard_C'), EX_StructConst(Properties=[EX_StructConst(Properties=[EX_NameConst(Value=None)] Struct=Class'/Script/GameplayTags.GameplayTag' Str`
  - `GA_MainGameState_ShuffleDrinksOnBoard.uasset | ExecuteUbergraph_GA_MainGameState_ShuffleDrinksOnBoard | @1004 | Parameters=[] VirtualFunctionName=K2_EndAbility`
  - `GA_MainGameState_ShuffleDrinksOnBoard.uasset | ExecuteUbergraph_GA_MainGameState_ShuffleDrinksOnBoard | @130 | ContextExpression=EX_FinalFunction(Parameters=[EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.Shuffle.End)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_StructConst(Properties=[EX_StructConst(Properties=[EX_NameConst(Value=None)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_`
- Native refs: BCS_AbilitySystemFunctionLibrary give/activate helper (cooked Kismet call site)
- Vectors:
  - `V-T03` state=ShuffleDrinksOnBoard inputs={"shuffle_complete": true} → expected=SelectTrickCard (K[27] GiveAbilityAndActivateOnceOnDirector(SelectTrickCard_C))

### T04 — SelectTrickCard → SelectGlassPlayer

- Mechanism: BCS_MainGameStateAbility:TransitionToNextState
- Trigger: Trick card selection phase ends
- Condition: NextStateAbilityClass default = GA_MainGameState_SelectGlassPlayer_C
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_SelectTrickCard ExecuteUbergraph K[155] @4002 TransitionToNextState; K[88]/K[91] RunScript(CS_Battle_Trick_Select_End); K[73] RunScript(CS_Battle_Trick_Wait_Select); CDO NextStateAbilityClass
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_SelectTrickCard.uasset | ExecuteUbergraph_GA_MainGameState_SelectTrickCard | @4002 | Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'`
  - `GA_MainGameState_SelectTrickCard.uasset | ExecuteUbergraph_GA_MainGameState_SelectTrickCard | @2610 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Trick_Select_End.CS_Battle_Trick_Select_End'), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Se`
  - `GA_MainGameState_SelectTrickCard.uasset | ExecuteUbergraph_GA_MainGameState_SelectTrickCard | @2144 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Trick_Wait_Select.CS_Battle_Trick_Wait_Select'), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Se`
- Native refs: 0x144e03940 TransitionToNextState
- Vectors:
  - `V-T04` state=SelectTrickCard inputs={"trick_card_phase_done": true} → expected=SelectGlassPlayer (K[155] TransitionToNextState)

### T05 — SelectGlassPlayer → SelectGlassBartender

- Mechanism: BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Player glass selection resolved
- Condition: Standard player-select branch (alternative is self re-entry T06)
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Kismet predicate fully decoded in p40: Skip.Player tag fast-path or wait/select completion path both grant SelectGlassBartender_C and EndAbility.
- Legacy evidence:
  - GA_MainGameState_SelectGlassPlayer ExecuteUbergraph K[44] @1548 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectGlassBartender_C); K[45] @1738 K2_EndAbility; K[61] @2256 SendGameplayEventToAll(Bacchus.Event.Glass.Selected)
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_SelectGlassPlayer.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassPlayer | @4564 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.SkillEffect.Drink.Skip.Player)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12)] StackNode=Class'/Script/Bacchus.BCS_AbilityTask_HasGameplayTag:HasGameplayTag') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc`
  - `GA_MainGameState_SelectGlassPlayer.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassPlayer | @1548 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassPlayer.GA_MainGameState_SelectGlassPlayer_C:ExecuteUbergraph_GA_MainGameState_SelectGlassPlayer'}}), EX_O`
  - `GA_MainGameState_SelectGlassPlayer.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassPlayer | @1738 | Parameters=[] VirtualFunctionName=K2_EndAbility`
  - `GA_MainGameState_SelectGlassPlayer.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassPlayer | @2256 | ContextExpression=EX_FinalFunction(Parameters=[EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.Glass.Selected)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_StructConst(Properties=[EX_StructConst(Properties=[EX_NameConst(Value=None)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), `
- Native refs: 0x144e03940 (shared base of state abilities)
- Vectors:
  - `V-T05` state=SelectGlassPlayer inputs={"Skip.Player": true} → expected=SelectGlassBartender (K2 @5059 -> K[43..45] grant SelectGlassBartender_C + EndAbility (K[132]@1528) at tag OnHasTag @1528)
  - `V-T05b` state=SelectGlassPlayer inputs={"Skip.Player": false, "glass_selected": true, "Twice.Player": false} → expected=SelectGlassBartender (OnDoesNotHaveTag wait/select flow finishes -> @1528 -> K[43..45])

### T06 — SelectGlassPlayer → SelectGlassPlayer

- Mechanism: BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Repeated/alternate player glass selection
- Condition: Branch alternative to T05 (e.g. reverse glass select / second pick); exact predicate not decoded
- Legacy confidence (pinned): `hypothesized`
- **p40 status**: confirmed — Predicate decoded in p40: second HasGameplayTag(Twice.Player) OnHasTag @1753 -> grant SelectGlassPlayer_C Level=1 + EndAbility. Self re-entry.
- Legacy evidence:
  - GA_MainGameState_SelectGlassPlayer ExecuteUbergraph K[48] @1773 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectGlassPlayer_C); K[49] @1963 K2_EndAbility
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_SelectGlassPlayer.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassPlayer | @622 | Assignment=EX_Context(ContextExpression=EX_VirtualFunction(Parameters=[EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.SkillEffect.Drink.Twice.Player)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12)] VirtualFunctionName=HasMatchingGameplayTag) ObjectExpression=EX_InterfaceContext(InterfaceValue=EX_LocalVaria`
  - `GA_MainGameState_SelectGlassPlayer.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassPlayer | @5 | CodeOffsetExpression=EX_LocalVariable(Variable={New:{Path:[EntryPoint] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassPlayer.GA_MainGameState_SelectGlassPlayer_C:ExecuteUbergraph_GA_MainGameState_SelectGlassPlayer'}})`
  - `GA_MainGameState_SelectGlassPlayer.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassPlayer | @1738 | Parameters=[] VirtualFunctionName=K2_EndAbility`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T06` state=SelectGlassPlayer inputs={"Skip.Player": false, "glass_selected": true, "Twice.Player": true} → expected=SelectGlassPlayer (second HasGameplayTag(Twice.Player) OnHasTag @1753 -> K[47..49] grant SelectGlassPlayer_C Level=1 -> EndAbility)

### T07 — SelectGlassBartender → SelectedGlassBoth

- Mechanism: BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Both player and bartender have selected
- Condition: IsSelectedByPlayerAndBartender (helper call observed in function flow)
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Predicate decoded in p40: Twice.Fam absent AND (Skip.Player present OR IsSelectedByPlayerAndBartender()==true) -> SelectedGlassBoth_C.
- Legacy evidence:
  - GA_MainGameState_SelectGlassBartender ExecuteUbergraph K[57] @1995 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectedGlassBoth_C); K[37] @1076 GA_Fam_SelectGlass_C; K[28] @711 SendGameplayEventToAll(Bacchus.Event.Glass.Selected.Fam)
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_SelectGlassBartender.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassBartender | @199 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.SkillEffect.Drink.Twice.Fam)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12)] StackNode=Class'/Script/Bacchus.BCS_AbilityTask_HasGameplayTag:HasGameplayTag') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc_H`
  - `GA_MainGameState_SelectGlassBartender.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassBartender | @455 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.SkillEffect.Drink.Skip.Player)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12)] StackNode=Class'/Script/Bacchus.BCS_AbilityTask_HasGameplayTag:HasGameplayTag') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc`
  - `GA_MainGameState_SelectGlassBartender.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassBartender | @1571 | Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectedGlassBoth.GA_MainGameState_SelectedGlassBoth_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassBarte`
  - `GA_MainGameState_SelectGlassBartender.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassBartender | @711 | Parameters=[EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.Glass.Selected.Fam)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_StructConst(Properties=[EX_StructConst(Properties=[EX_NameConst(Value=None)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_NoObject(), EX_NoObject(), E`
  - `GA_MainGameState_SelectGlassBartender.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassBartender | @10 | Parameters=[] VirtualFunctionName=K2_EndAbility`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T07` state=SelectGlassBartender inputs={"Twice.Fam": false, "Skip.Player": true} → expected=SelectedGlassBoth (K[19..27] HasGameplayTag(Skip.Player) OnHasTag @1975 -> K[56..58] grant SelectedGlassBoth_C + K[1] EndAbility)
  - `V-T07b` state=SelectGlassBartender inputs={"Twice.Fam": false, "Skip.Player": false, "IsSelectedByPlayerAndBartender": true} → expected=SelectedGlassBoth (K[47..55] switch true -> SelectedGlassBoth_C)

### T08 — SelectGlassBartender → SelectGlassPlayer

- Mechanism: BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData (dynamic class variable)
- Trigger: Only one side selected / re-open player selection
- Condition: Target class read from Temp_class_Variable; SelectGlassPlayer_C is the only other state class constant in function scope besides SelectedGlassBoth_C
- Legacy confidence (pinned): `hypothesized`
- **p40 status**: confirmed — Predicate decoded in p40: Twice.Fam absent AND Skip.Player absent AND IsSelectedByPlayerAndBartender()==false -> SelectGlassPlayer_C (K[53] dynamic switch false target).
- Legacy evidence:
  - GA_MainGameState_SelectGlassBartender ExecuteUbergraph K[53] @1722 GiveAbilityAndActivateOnceWithEventData (no direct class const on line); class constants at K[37] GA_Fam_SelectGlass_C, K[48]/K[57] SelectedGlassBoth_C, K[51] SelectGlassPlayer_C; K[54] @1956 K2_EndAbility
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_SelectGlassBartender.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassBartender | @1620 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_GlassPlacementHandler:IsSelectedByPlayerAndBartender') ObjectExpression=EX_Context(ContextExpression=EX_InstanceVariable(Variable={New:{Path:[GlassPlacementHandler] ResolvedOwner:Class'/Script/Bacchus.BCS_MainGameSubsystem'`
  - `GA_MainGameState_SelectGlassBartender.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassBartender | @1684 | Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassPlayer.GA_MainGameState_SelectGlassPlayer_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassBar`
  - `GA_MainGameState_SelectGlassBartender.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassBartender | @1571 | Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectedGlassBoth.GA_MainGameState_SelectedGlassBoth_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassBarte`
  - `GA_MainGameState_SelectGlassBartender.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassBartender | @1722 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassBartender.GA_MainGameState_SelectGlassBartender_C:ExecuteUbergraph_GA_MainGameState_SelectGlassBartender'}}`
  - `GA_MainGameState_SelectGlassBartender.uasset | ExecuteUbergraph_GA_MainGameState_SelectGlassBartender | @1076 | Assignment=EX_CallMath(Parameters=[EX_Context(ContextExpression=EX_InstanceVariable(Variable={New:{Path:[AbilitySystem] ResolvedOwner:Class'/Script/Bacchus.BCS_Drinker'}}) ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetDrinkerBartender_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T08` state=SelectGlassBartender inputs={"Twice.Fam": false, "Skip.Player": false, "IsSelectedByPlayerAndBartender": false} → expected=SelectGlassPlayer (K[47..55] switch false -> SelectGlassPlayer_C)

### T09 — SelectedGlassBoth → DrawCard

- Mechanism: BCS_MainGameStateAbility:TransitionToNextState
- Trigger: Bacchus.Event.Turn.End handled after post-selection choreography
- Condition: NextStateAbilityClass default = GA_MainGameState_DrawCard_C; WaitGameplayEvent Turn.End then re-Send Turn.End
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_SelectedGlassBoth ExecuteUbergraph K[12] @219 WaitGameplayEvent(Bacchus.Event.Turn.End); K[26] @536 SendGameplayEventToAll(Bacchus.Event.Turn.End); K[27] @729 TransitionToNextState; CDO NextStateAbilityClass
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_SelectedGlassBoth.uasset | ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth | @729 | Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'`
  - `GA_MainGameState_SelectedGlassBoth.uasset | ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth | @219 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.Turn.End)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_NoObject(), EX_True(), EX_True()] StackNode=Class'/Script/GameplayAbilities.AbilityTask_WaitGameplayEvent:WaitGameplayEvent') Variable=EX_LocalVari`
- Native refs: 0x144e03940 TransitionToNextState
- Vectors:
  - `V-T09` state=SelectedGlassBoth inputs={"Cheer_activated_and_ended": true, "Turn.End_received": true, "glass_return_timeline_finished": true} → expected=DrawCard (Cheer first K[103]@2961; WaitAbilityEnd(Cheer) @2335 -> WaitGameplayEvent(Turn.End) @219; After Cheer loops Curves -> ToEnd @3031 -> K[26]@536 SendGameplayEventToAll(Turn.End) -> K[27]@729 TransitionToNextState)

### T10 — SelectedGlassBoth → Cheer

- Mechanism: BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Glass return/cheer choreography point (After Cheer / Start Return Glass to Center / timeline callbacks)
- Condition: Exact branch condition not decoded; Cheer activation call is present in ubergraph
- Legacy confidence (pinned): `confirmed (call) / hypothesized (condition)`
- **p40 status**: confirmed — p40 decoded unconditional K2_ActivateAbility 3208 -> WaitDelay 0.2 -> OnFinish_1A2F @3213 -> K[103]@2961 GiveAbilityAndActivateOnceWithEventData(Cheer_C); vector V-T10.
- Legacy evidence:
  - GA_MainGameState_SelectedGlassBoth ExecuteUbergraph K[103] @2961 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_Cheer_C); entry points After Cheer @2315, Start Return Glass to Center @3041, ToEnd @3031, timeline callbacks @1558/@1975
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_SelectedGlassBoth.uasset | ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth | @2961 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectedGlassBoth.GA_MainGameState_SelectedGlassBoth_C:ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth'}}), EX_O`
  - `GA_MainGameState_SelectedGlassBoth.uasset | ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth | @2407 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameplayAbilityFromSpecHandle_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectedGlassBoth.GA_MainGameState_SelectedGlassBoth_C:ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth'}})] S`
  - `GA_MainGameState_SelectedGlassBoth.uasset | ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth | @219 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.Turn.End)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_NoObject(), EX_True(), EX_True()] StackNode=Class'/Script/GameplayAbilities.AbilityTask_WaitGameplayEvent:WaitGameplayEvent') Variable=EX_LocalVari`
  - `GA_MainGameState_SelectedGlassBoth.uasset | ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth | @770 | ContextExpression=EX_FinalFunction(Parameters=[EX_Context(ContextExpression=EX_InstanceVariable(Variable={New:{Path:[GlassesOnBoard] ResolvedOwner:Class'/Script/Bacchus.BCS_GlassPlacementHandler'}}) ObjectExpression=EX_Context(ContextExpression=EX_InstanceVariable(Variable={New:{Path:[GlassPlacementHandler] ResolvedOwner:Class'/`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T10` state=SelectedGlassBoth inputs={"entry": true} → expected=Cheer (K2_ActivateAbility 3208 -> WaitDelay 0.2 -> OnFinish_1A2F @3213 -> K[103]@2961 GiveAbilityAndActivateOnceWithEventData(Cheer_C) unconditional)

### T11 — DrawCard → SuggestChangeRules

- Mechanism: BCS_MainGameStateAbility:TransitionToNextState
- Trigger: Card draw/discard finished and skill-item loop drained
- Condition: NextStateAbilityClass default = GA_MainGameState_SuggestChangeRules_C; bBlocksGameMenu=true, bEndsFamSkillOnBegin=true during DrawCard
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_DrawCard ExecuteUbergraph K[140] @4074 TransitionToNextState; K[134] @3988 Array_IsNotEmpty(Skill Item Datas); K[137] @4058 Finish; K[142] @4085 HideHandCards; CDO NextStateAbilityClass
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_DrawCard.uasset | ExecuteUbergraph_GA_MainGameState_DrawCard | @4074 | Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'`
  - `GA_MainGameState_DrawCard.uasset | ExecuteUbergraph_GA_MainGameState_DrawCard | @756 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[EX_InstanceVariable(Variable={New:{Path:[Skill Item Datas] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_DrawCard.GA_MainGameState_DrawCard_C'}}), EX_LocalVariable(Variable={New:{Path:[CallFunc_MakeSkillItemInstanc`
  - `GA_MainGameState_DrawCard.uasset | ExecuteUbergraph_GA_MainGameState_DrawCard | @4085 | Parameters=[EX_InstanceVariable(Variable={New:{Path:[WB Cards] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_DrawCard.GA_MainGameState_DrawCard_C'}})] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:HideHandCards'`
- Native refs: 0x144e03940 TransitionToNextState
- Vectors:
  - `V-T11` state=DrawCard inputs={"draw_or_discard_finished": true} → expected=SuggestChangeRules (K[140]@4074 TransitionToNextState)

### T12 — SuggestChangeRules → PlayDrinkToBoard

- Mechanism: BCS_MainGameStateAbility:TransitionToNextState
- Trigger: Fast path: no rule suggestion needed / gauge reset path
- Condition: Path containing ResetFamRuleGauge at K[9]; predicate not fully decoded
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_SuggestChangeRules ExecuteUbergraph K[9] @234 ResetFamRuleGauge; K[10] @266 TransitionToNextState; CDO NextStateAbilityClass=GA_MainGameState_PlayDrinkToBoard_C
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_SuggestChangeRules.uasset | ExecuteUbergraph_GA_MainGameState_SuggestChangeRules | @234 | ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameSubsystem:ResetFamRuleGauge') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetWorldSubsystem_ReturnValue_2] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SuggestChangeRules.GA_MainGameSt`
  - `GA_MainGameState_SuggestChangeRules.uasset | ExecuteUbergraph_GA_MainGameState_SuggestChangeRules | @266 | Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'`
- Native refs: 0x144e03940 TransitionToNextState
- Vectors:
  - `V-T12` state=SuggestChangeRules inputs={"fast_path": true} → expected=PlayDrinkToBoard (K[9] ResetFamRuleGauge -> K[10]@266 TransitionToNextState)

### T13 — SuggestChangeRules → PlayDrinkToBoard

- Mechanism: BCS_MainGameStateAbility:TransitionToNextState
- Trigger: Fam rule proposal flow completes (cut-in / suggest / idle animation)
- Condition: Main path containing PlayFamAnimaiton Idle, CS_Battle_FamRule_CutIn, CS_Battle_FamRule_Suggest, SendGameplayEventToAll(CoolOff.Finish)
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_SuggestChangeRules ExecuteUbergraph K[103] @2641 PlayFamAnimaiton(Idle); K[113] @2961 TransitionToNextState; K[64] @1740 RunScriptAsync(CS_Battle_FamRule_CutIn); K[125] @3354 RunScript(CS_Battle_FamRule_Suggest); K[178] @5008 SendGameplayEventToAll(CoolOff.Finish)
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_SuggestChangeRules.uasset | ExecuteUbergraph_GA_MainGameState_SuggestChangeRules | @1740 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_CutIn.CS_Battle_FamRule_CutIn'), EX_NoObject(), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameS`
  - `GA_MainGameState_SuggestChangeRules.uasset | ExecuteUbergraph_GA_MainGameState_SuggestChangeRules | @3354 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_Suggest.CS_Battle_FamRule_Suggest'), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[K2Node_MakeStruct_CBS_ScriptArgs] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGame`
  - `GA_MainGameState_SuggestChangeRules.uasset | ExecuteUbergraph_GA_MainGameState_SuggestChangeRules | @5008 | ContextExpression=EX_FinalFunction(Parameters=[EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.CoolOff.Finish)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_StructConst(Properties=[EX_StructConst(Properties=[EX_NameConst(Value=None)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), `
  - `GA_MainGameState_SuggestChangeRules.uasset | ExecuteUbergraph_GA_MainGameState_SuggestChangeRules | @266 | Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'`
- Native refs: 0x144e03940 TransitionToNextState
- Vectors:
  - `V-T13` state=SuggestChangeRules inputs={"proposal_flow_completed": true} → expected=PlayDrinkToBoard (K[113]@2961 TransitionToNextState after cut-in/suggest/idle)

### T14 — ChoiseSkillItem → SuggestChangeRules

- Mechanism: BCS_MainGameStateAbility:TransitionToNextState
- Trigger: Reward/skill item selection finished (or wait-delay/loop exit)
- Condition: Three call sites: after WaitDelay (K[94]), after skill-card loop (K[124]), break path (K[129]); NextStateAbilityClass = SuggestChangeRules
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_ChoiseSkillItem ExecuteUbergraph K[94] @2441, K[124] @3284, K[129] @3316 TransitionToNextState; K[80]/K[81] TotalTP==0 check; K[122]/K[123] ActiveSkills; CDO NextStateAbilityClass
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_ChoiseSkillItem.uasset | ExecuteUbergraph_GA_MainGameState_ChoiseSkillItem | @2441 | Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'`
  - `GA_MainGameState_ChoiseSkillItem.uasset | ExecuteUbergraph_GA_MainGameState_ChoiseSkillItem | @2088 | Assignment=EX_CallMath(Parameters=[EX_Context(ContextExpression=EX_InstanceVariable(Variable={New:{Path:[TotalTP] ResolvedOwner:Class'/Script/Bacchus.BCS_DrinkerStatusComponent'}}) ObjectExpression=EX_Context(ContextExpression=EX_InstanceVariable(Variable={New:{Path:[DrinkerStatus] ResolvedOwner:Class'/Script/Bacchus.BCS_Drinker`
  - `GA_MainGameState_ChoiseSkillItem.uasset | ExecuteUbergraph_GA_MainGameState_ChoiseSkillItem | @3209 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAvatarActorFromActorInfo_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_ChoiseSkillItem.GA_MainGameState_ChoiseSkillItem_C:ExecuteUbergraph_GA_MainGameState_ChoiseSkil`
- Native refs: 0x144e03940 TransitionToNextState
- Vectors:
  - `V-T14` state=ChoiseSkillItem inputs={"selection_done_or_skip": true} → expected=SuggestChangeRules (K[94]/K[124]/K[129] TransitionToNextState)

### T15 — ReduceAlcohol → PlayDrinkToBoard

- Mechanism: BCS_MainGameStateAbility:TransitionToNextState
- Trigger: State entry
- Condition: Immediate call at entry; secondary flow sends CoolOff.Finish when bIsFinished1stCheer
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_ReduceAlcohol ExecuteUbergraph K[1] @10 TransitionToNextState; K[15] @302 AddCurrentTurn; K[17] @369 SendGameplayEventToAll(Bacchus.Event.CoolOff.Finish); CDO NextStateAbilityClass
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_ReduceAlcohol.uasset | ExecuteUbergraph_GA_MainGameState_ReduceAlcohol | @10 | Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'`
  - `GA_MainGameState_ReduceAlcohol.uasset | ExecuteUbergraph_GA_MainGameState_ReduceAlcohol | @302 | ContextExpression=EX_FinalFunction(Parameters=[EX_IntConst(Value=1)] StackNode=Class'/Script/Bacchus.BCS_MainGameSubsystem:AddCurrentTurn') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetWorldSubsystem_ReturnValue_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_ReduceAlcohol.G`
  - `GA_MainGameState_ReduceAlcohol.uasset | ExecuteUbergraph_GA_MainGameState_ReduceAlcohol | @369 | ContextExpression=EX_FinalFunction(Parameters=[EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.CoolOff.Finish)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_StructConst(Properties=[EX_StructConst(Properties=[EX_NameConst(Value=None)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), `
- Native refs: 0x144e03940 TransitionToNextState
- Vectors:
  - `V-T15` state=ReduceAlcohol inputs={"state_entered": true} → expected=PlayDrinkToBoard (K[1]@10 TransitionToNextState; K[15] AddCurrentTurn; K[17] CoolOff.Finish)

### T16 — CustomDeck → 1stCheers

- Mechanism: BCS_MainGameStateAbility:TransitionToNextState
- Trigger: State entry / deck setup
- Condition: SetupDrinkDeck on BCS_MainGameSubsystem immediately before transition; only 6 bytecode statements in ubergraph
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_CustomDeck ExecuteUbergraph K[2] @40 SetupDrinkDeck; K[3] @72 TransitionToNextState; CDO NextStateAbilityClass=GA_MainGameState_1stCheers_C
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_CustomDeck.uasset | ExecuteUbergraph_GA_MainGameState_CustomDeck | @40 | ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameSubsystem:SetupDrinkDeck') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetWorldSubsystem_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.GA_MainGameState_CustomDec`
  - `GA_MainGameState_CustomDeck.uasset | ExecuteUbergraph_GA_MainGameState_CustomDeck | @72 | Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'`
- Native refs: 0x144e03940 TransitionToNextState
- Vectors:
  - `V-T16` state=CustomDeck inputs={"state_entered": true} → expected=1stCheers (K[2] SetupDrinkDeck -> K[3]@72 TransitionToNextState)

### T17 — 1stCheers → SelectGlassBartender

- Mechanism: BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: First-cheers glass selection made
- Condition: Unconditional in the observed select branch; CurrentIndex=-1 field on CDO
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_1stCheers ExecuteUbergraph K[84] @2400 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectGlassBartender_C); K[85] @2590 K2_EndAbility; K[88] @2610 K2_OnEndAbility
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_1stCheers.uasset | ExecuteUbergraph_GA_MainGameState_1stCheers | @2400 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers.GA_MainGameState_1stCheers_C:ExecuteUbergraph_GA_MainGameState_1stCheers'}}), EX_ObjectConst(Value=Blueprint`
  - `GA_MainGameState_1stCheers.uasset | ExecuteUbergraph_GA_MainGameState_1stCheers | @2590 | Parameters=[] VirtualFunctionName=K2_EndAbility`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T17` state=1stCheers inputs={"first_cheers_selection_done": true} → expected=SelectGlassBartender (K[84]@2400 GiveAbilityAndActivateOnceWithEventData(SelectGlassBartender_C) -> K[85]@2590 EndAbility)

### T18 — CoinFlip → SelectGlassPlayer

- Mechanism: BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Coin flip finished (Bacchus.Event.CoinFlip.Finish sent)
- Condition: Flow following CoinFlip.Finish K[69]
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_CoinFlip ExecuteUbergraph K[69] @2182 SendGameplayEventToAll(Bacchus.Event.CoinFlip.Finish); K[76] @2336 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectGlassPlayer_C); K[77] @2526 K2_EndAbility
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @2182 | ContextExpression=EX_FinalFunction(Parameters=[EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.CoinFlip.Finish)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_LocalVariable(Variable={New:{Path:[K2Node_MakeStruct_GameplayEventData] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_Mai`
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @96 | Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassPlayer.GA_MainGameState_SelectGlassPlayer_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.GA_Ma`
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @422 | Parameters=[] VirtualFunctionName=K2_EndAbility`
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @188 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.GA_MainGameState_CoinFlip_C:ExecuteUbergraph_GA_MainGameState_CoinFlip'}}), EX_SwitchValue(Cases=[{CaseIndexV`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T18` state=CoinFlip inputs={"coinflip_result": "RandResult>=4 or FixResult.Front"} → expected=SelectGlassPlayer (K[11]@188 switch true -> SelectGlassPlayer_C; K[75]@2336 direct SelectGlassPlayer_C)

### T19 — CoinFlip → SelectGlassBartender

- Mechanism: BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData (Temp_class_Variable)
- Trigger: Dynamic coin-result branch at state start / result
- Condition: Class selected at runtime; constants nearby include SelectGlassPlayer_C and SelectGlassBartender_C; exact result mapping not decoded
- Legacy confidence (pinned): `hypothesized`
- **p40 status**: confirmed — Dynamic target decoded in p40: RandResult<4 -> SelectGlassBartender_C; RandResult>=4 -> SelectGlassPlayer_C.
- Legacy evidence:
  - GA_MainGameState_CoinFlip ExecuteUbergraph K[11] @188 GiveAbilityAndActivateOnceWithEventData (no direct class const on line); K[12] @422 K2_EndAbility; WB_CoinFlip/WB_CoinFlipResult object constants in package
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @135 | Assignment=EX_CallMath(Parameters=[EX_InstanceVariable(Variable={New:{Path:[RandResult] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.GA_MainGameState_CoinFlip_C'}}), EX_IntConst(Value=4)] StackNode=Class'/Script/Engine.KismetMathLibrary:GreaterEqual_IntInt') Variable=EX_Lo`
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @169 | Assignment=EX_LocalVariable(Variable={New:{Path:[CallFunc_GreaterEqual_IntInt_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.GA_MainGameState_CoinFlip_C:ExecuteUbergraph_GA_MainGameState_CoinFlip'}}) Variable=EX_LocalVariable(Variable={New:{Path:[Temp_bool_Variable] ResolvedOw`
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @188 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.GA_MainGameState_CoinFlip_C:ExecuteUbergraph_GA_MainGameState_CoinFlip'}}), EX_SwitchValue(Cases=[{CaseIndexV`
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @77 | Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassBartender.GA_MainGameState_SelectGlassBartender_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.G`
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @96 | Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassPlayer.GA_MainGameState_SelectGlassPlayer_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.GA_Ma`
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @2336 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.GA_MainGameState_CoinFlip_C:ExecuteUbergraph_GA_MainGameState_CoinFlip'}}), EX_ObjectConst(Value=BlueprintG`
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @1122 | Assignment=EX_Context(ContextExpression=EX_VirtualFunction(Parameters=[EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.SkillEffect.CoinFlip.FixResult.Front)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12)] VirtualFunctionName=HasMatchingGameplayTag) ObjectExpression=EX_InterfaceContext(InterfaceValue=EX_Cont`
  - `GA_MainGameState_CoinFlip.uasset | ExecuteUbergraph_GA_MainGameState_CoinFlip | @437 | Assignment=EX_CallMath(Parameters=[EX_InstanceVariable(Variable={New:{Path:[RandResult] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_CoinFlip.GA_MainGameState_CoinFlip_C'}}), EX_IntConst(Value=4)] StackNode=Class'/Script/Engine.KismetMathLibrary:GreaterEqual_IntInt') Variable=EX_Lo`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T19` state=CoinFlip inputs={"coinflip_result": "RandResult<4"} → expected=SelectGlassBartender (K[11]@188 switch false -> SelectGlassBartender_C)

### T20 — Cheer → BustPlayer

- Mechanism: K2Node_Select of bust ability class + BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Judge result: only player busted (IsBustedPlayer true, IsBustedBartender false)
- Condition: Busted function selector; PlayScript(Judge_Start) drives the verdict
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_Cheer Busted K[12] @201 GiveAbilityAndActivateOnceWithEventData; K2Node_Select among GA_MainGameState_BustBoth_C / BustPlayer_C / BustBartender_C using IsBustedPlayer / IsBustedBartender; ExecuteUbergraph K[103] @3082 vcall Busted; K[337] @10199 RunScript(CS_Battle_Judge_Start)
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_Cheer.uasset | ExecuteUbergraph_GA_MainGameState_Cheer | @3082 | Parameters=[] VirtualFunctionName=Busted`
  - `GA_MainGameState_Cheer.uasset | Busted | @105 | Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.GA_MainGameState_BustPlayer_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Cheer.GA_MainGameState_Cheer`
  - `GA_MainGameState_Cheer.uasset | ExecuteUbergraph_GA_MainGameState_Cheer | @13651 | Assignment=EX_CallMath(Parameters=[EX_InstanceVariable(Variable={New:{Path:[IsBustedPlayer] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Cheer.GA_MainGameState_Cheer_C'}}), EX_InstanceVariable(Variable={New:{Path:[IsBustedBartender] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacch`
  - `GA_MainGameState_Cheer.uasset | ExecuteUbergraph_GA_MainGameState_Cheer | @350 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_SwitchValue(Cases=[{CaseIndexValueTerm:EX_False() CaseTerm:EX_SwitchValue(Cases=[{CaseIndexValueTerm:... CaseTerm:... NextOffset:421}, {CaseIndexValueTerm:... CaseTerm:... NextOffset:435}] DefaultTerm=EX_LocalVariable(Variable={New:{Path:[...] ResolvedOwner:Function'/Game/Bacchus/`
  - `GA_MainGameState_Cheer.uasset | ExecuteUbergraph_GA_MainGameState_Cheer | @10199 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Judge_Start.CS_Battle_Judge_Start'), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Cheer.GA_Mai`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T20` state=Cheer inputs={"IsBustedPlayer": true, "IsBustedBartender": false} → expected=BustPlayer (Busted K[12]@201 K2Node_Select -> BustPlayer_C)

### T21 — Cheer → BustBartender

- Mechanism: K2Node_Select of bust ability class + BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Judge result: only bartender busted (IsBustedBartender true, IsBustedPlayer false)
- Condition: Busted function selector
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - Same Busted selector evidence as T20 (GA_MainGameState_Cheer Busted K[12] @201)
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_Cheer.uasset | Busted | @124 | Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.GA_MainGameState_BustBartender_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable_2] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Cheer.GA_MainGameState`
  - `GA_MainGameState_Cheer.uasset | ExecuteUbergraph_GA_MainGameState_Cheer | @13651 | Assignment=EX_CallMath(Parameters=[EX_InstanceVariable(Variable={New:{Path:[IsBustedPlayer] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Cheer.GA_MainGameState_Cheer_C'}}), EX_InstanceVariable(Variable={New:{Path:[IsBustedBartender] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacch`
  - `GA_MainGameState_Cheer.uasset | ExecuteUbergraph_GA_MainGameState_Cheer | @350 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_SwitchValue(Cases=[{CaseIndexValueTerm:EX_False() CaseTerm:EX_SwitchValue(Cases=[{CaseIndexValueTerm:... CaseTerm:... NextOffset:421}, {CaseIndexValueTerm:... CaseTerm:... NextOffset:435}] DefaultTerm=EX_LocalVariable(Variable={New:{Path:[...] ResolvedOwner:Function'/Game/Bacchus/`
  - `GA_MainGameState_Cheer.uasset | ExecuteUbergraph_GA_MainGameState_Cheer | @3082 | Parameters=[] VirtualFunctionName=Busted`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T21` state=Cheer inputs={"IsBustedPlayer": false, "IsBustedBartender": true} → expected=BustBartender (Busted K[12]@201 K2Node_Select -> BustBartender_C)

### T22 — Cheer → BustBoth

- Mechanism: K2Node_Select of bust ability class + BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Judge result: both player and bartender busted
- Condition: Busted function selector
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - Same Busted selector evidence as T20 (GA_MainGameState_Cheer Busted K[12] @201)
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_Cheer.uasset | Busted | @86 | Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.GA_MainGameState_BustBoth_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_Cheer.GA_MainGameState_Cheer_C:Bus`
  - `GA_MainGameState_Cheer.uasset | ExecuteUbergraph_GA_MainGameState_Cheer | @350 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_SwitchValue(Cases=[{CaseIndexValueTerm:EX_False() CaseTerm:EX_SwitchValue(Cases=[{CaseIndexValueTerm:... CaseTerm:... NextOffset:421}, {CaseIndexValueTerm:... CaseTerm:... NextOffset:435}] DefaultTerm=EX_LocalVariable(Variable={New:{Path:[...] ResolvedOwner:Function'/Game/Bacchus/`
  - `GA_MainGameState_Cheer.uasset | ExecuteUbergraph_GA_MainGameState_Cheer | @3082 | Parameters=[] VirtualFunctionName=Busted`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T22` state=Cheer inputs={"IsBustedPlayer": true, "IsBustedBartender": true} → expected=BustBoth (Busted K[12]@201 K2Node_Select -> BustBoth_C)

### T23 — BustPlayer → GameOver

- Mechanism: BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Player has no remaining LP on bust
- Condition: Bust entry reads BCS_PlayerProgressSubsystem:GetLP then EqualEqual_IntInt and branches; GameOver call is at K[36] @633 (also K[9] @100 in callback entry). Compared constant assumed 0.
- Legacy confidence (pinned): `confirmed (activation) / hypothesized (LP==0 predicate)`
- **p40 status**: confirmed — Q4 predicate decoded: EqualEqual_IntInt(GetLP,0) true -> RunScriptAsync(CS_EVENT_020_00) -> GameOver_C; Bust entry LP==0 -> K[36]@633 GameOver_C; vector V-T23.
- Legacy evidence:
  - GA_MainGameState_BustPlayer ExecuteUbergraph K[139] @3704 GetLP -> K[141] EqualEqual_IntInt -> K[142] JumpIfNot -> K[143] Jump @567; K[36] @633 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_GameOver_C); K[9] @100 same call in script-callback path; b05_bust_entries.txt
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @893 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:GetLP') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameInstanceSubsystem_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @943 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetLP_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.GA_MainGameState_BustPlayer_C:ExecuteUbergraph_GA_MainGameState_BustPlayer'}}), EX_IntConst(Value=0)] StackNode=Class'/Script/Engine.KismetM`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @1089 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Event/EVENT_020/CS_EVENT_020_00.CS_EVENT_020_00'), EX_Self(), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPl`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @100 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue_2] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.GA_MainGameState_BustPlayer_C:ExecuteUbergraph_GA_MainGameState_BustPlayer'}}), EX_ObjectConst(Value=Blue`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T23` state=BustPlayer inputs={"LP": 0} → expected=GameOver (EqualEqual_IntInt(GetLP,0) true -> RunScriptAsync(CS_EVENT_020_00) -> GameOver_C; Bust entry also LP==0 -> K[36]@633 GameOver_C)

### T24 — BustPlayer → SearchMode (subsystem sub-loop)

- Mechanism: BCS_SearchModeSubsystem:Start then K2_EndAbility
- Trigger: Player bust with LP remaining / search-mode branch
- Condition: Other side of the LP equality branch in Bust entry (K[145] @3867 Start; K[146] Jump @1988 K2_EndAbility); player controller also calls SearchModeSubsystem:Start(true,false) before StartGamePhase and Start(false,false) separately
- Legacy confidence (pinned): `confirmed (call) / hypothesized (condition)`
- **p40 status**: confirmed — Predicate LP!=0 proven by EqualEqual_IntInt(GetLP,0) JumpIfNot @3832 -> 3837; Start(false,false) @3867 -> EndAbility @1988. Native Start 0x144e200f0 decoded.
- Legacy evidence:
  - GA_MainGameState_BustPlayer ExecuteUbergraph K[144] @3837 GetWorldSubsystem; K[145] @3867 BCS_SearchModeSubsystem:Start; K[146] @3901 Jump 1988; K[78] @1988 K2_EndAbility; BP_PlayerController_MainGame K[101] @2344 / K[166] @3253 SearchModeSubsystem:Start
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @893 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:GetLP') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameInstanceSubsystem_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @2124 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=Class'/Script/Bacchus.BCS_MainGameSubsystem')] StackNode=Class'/Script/Engine.SubsystemBlueprintLibrary:GetWorldSubsystem') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetWorldSubsystem_ReturnValue_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/Main`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @3837 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=Class'/Script/Bacchus.BCS_SearchModeSubsystem')] StackNode=Class'/Script/Engine.SubsystemBlueprintLibrary:GetWorldSubsystem') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetWorldSubsystem_ReturnValue_2] ResolvedOwner:Function'/Game/Bacchus/Gameplay/Ma`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @290 | Parameters=[] VirtualFunctionName=K2_EndAbility`
  - `BP_PlayerController_MainGame.uasset | ExecuteUbergraph_BP_PlayerController_MainGame | @2344 | ContextExpression=EX_FinalFunction(Parameters=[EX_True(), EX_False()] StackNode=Class'/Script/Bacchus.BCS_SearchModeSubsystem:Start') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetWorldSubsystem_ReturnValue_3] ResolvedOwner:Function'/Game/Bacchus/Gameplay/System/BP_PlayerController_MainGame.BP_PlayerControll`
- Native refs: 0x144e200f0 BCS_SearchModeSubsystem::Start; 0x144e03940 (shared base)
- Vectors:
  - `V-T24` state=BustPlayer inputs={"LP": 5, "entry": "Bust", "CoinFlip_result_false": true} → expected=SearchMode (subsystem sub-loop) (LP!=0 -> Jump 3837 -> GetWorldSubsystem(BCS_SearchModeSubsystem) -> Start(false,false) @3867 -> EndAbility)

### T25 — BustPlayer → ChoiseSkillItem

- Mechanism: BCS_GlobalAbilitySystem:SendGameplayEventToAll(Turn.End) then BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Player bust result flow reaches reward selection (after Turn.End)
- Condition: Observed in ubergraph after glass restart loop: K[108] Turn.End, K[110] ChoiseSkillItem, K[111] K2_EndAbility. Relationship to the Bust-entry LP branch/T24 is not fully traced.
- Legacy confidence (pinned): `confirmed (activation) / hypothesized (entry condition and ordering)`
- **p40 status**: confirmed — Entry condition/order decoded: BustPlayer LP!=0 -> CS_Battle_Lose -> CoinFlip UI; OnFinish_37D1 true -> Shuffle(false)+glass Restart -> Turn.End -> ChoiseSkillItem_C -> EndAbility; false -> Bust branch (GameOver/SearchMode).
- Legacy evidence:
  - GA_MainGameState_BustPlayer ExecuteUbergraph K[65] @1615 RunScriptAsync(CS_Battle_Lose); K[108] @2857 SendGameplayEventToAll(Bacchus.Event.Turn.End); K[110] @3070 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_ChoiseSkillItem_C); K[111] @3260 K2_EndAbility
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @1615 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Lose.CS_Battle_Lose'), EX_Self(), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[K2Node_MakeStruct_CBS_ScriptArgs] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustP`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @2857 | ContextExpression=EX_FinalFunction(Parameters=[EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.Turn.End)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_StructConst(Properties=[EX_StructConst(Properties=[EX_NameConst(Value=None)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_NoO`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @3070 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.GA_MainGameState_BustPlayer_C:ExecuteUbergraph_GA_MainGameState_BustPlayer'}}), EX_ObjectConst(Value=Bluepr`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @290 | Parameters=[] VirtualFunctionName=K2_EndAbility`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @3965 | ContextExpression=EX_FinalFunction(Parameters=[EX_False()] StackNode=Class'/Script/Bacchus.BCS_GlassPlacementHandler:Shuffle') ObjectExpression=EX_Context(ContextExpression=EX_InstanceVariable(Variable={New:{Path:[GlassPlacementHandler] ResolvedOwner:Class'/Script/Bacchus.BCS_MainGameSubsystem'}}) ObjectExpression=EX_LocalVariab`
  - `GA_MainGameState_BustPlayer.uasset | ExecuteUbergraph_GA_MainGameState_BustPlayer | @2504 | ContextExpression=EX_LocalVirtualFunction(Parameters=[] VirtualFunctionName=Restart) ObjectExpression=EX_LocalVariable(Variable={New:{Path:[K2Node_DynamicCast_AsBP_Glass] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.GA_MainGameState_BustPlayer_C:ExecuteUbergraph_GA_MainGameState_BustPl`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T25` state=BustPlayer inputs={"LP": 5, "CoinFlip_result_true": true} → expected=ChoiseSkillItem (OnFinish_37D1 true -> Shuffle(false) + glass Restart loop -> Turn.End @2857 -> ChoiseSkillItem_C @3070 -> EndAbility)

### T26 — BustBartender → ChoiseSkillItem

- Mechanism: BCS_GlobalAbilitySystem:SendGameplayEventToAll(Turn.End) then BCS_AbilitySystemFunctionLibrary:GiveAbilityAndActivateOnceWithEventData
- Trigger: Bartender-bust (win) result flow
- Condition: Unconditional in observed ubergraph block; reward UI/coin handling also runs in this package
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - GA_MainGameState_BustBartender ExecuteUbergraph K[28] @875 SendGameplayEventToAll(Bacchus.Event.Turn.End); K[30] @1088 GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_ChoiseSkillItem_C); K[31] @1278 K2_EndAbility; K[155] @4546 RunScriptAsync
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_BustBartender.uasset | ExecuteUbergraph_GA_MainGameState_BustBartender | @875 | ContextExpression=EX_FinalFunction(Parameters=[EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.Turn.End)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_StructConst(Properties=[EX_StructConst(Properties=[EX_NameConst(Value=None)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_NoO`
  - `GA_MainGameState_BustBartender.uasset | ExecuteUbergraph_GA_MainGameState_BustBartender | @1088 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.GA_MainGameState_BustBartender_C:ExecuteUbergraph_GA_MainGameState_BustBartender'}}), EX_ObjectConst(Val`
  - `GA_MainGameState_BustBartender.uasset | ExecuteUbergraph_GA_MainGameState_BustBartender | @1278 | Parameters=[] VirtualFunctionName=K2_EndAbility`
  - `GA_MainGameState_BustBartender.uasset | ExecuteUbergraph_GA_MainGameState_BustBartender | @4429 | Assignment=EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Win.CS_Battle_Win') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_object_Variable_2] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.GA_MainGameState_BustBartender_C:ExecuteUbergraph_GA_Mai`
- Native refs: 0x144e03940 (shared base)
- Vectors:
  - `V-T26` state=BustBartender inputs={"bartender_busted": true} → expected=ChoiseSkillItem (K[28]@875 Turn.End -> K[30]@1088 ChoiseSkillItem_C -> K[31]@1278 EndAbility)

### T27 — BustBoth → Terminal (CS_Battle_Draw)

- Mechanism: CBS_AsyncAction_RunScript:RunScriptAsync(CS_Battle_Draw) + K2_EndAbility
- Trigger: Double bust result
- Condition: No successor state activation or TransitionToNextState observed in package
- Legacy confidence (pinned): `confirmed (observed terminal behavior) / hypothesized (resume mechanism after draw)`
- **p40 status**: confirmed — Resume path confirmed with native evidence: CS_Battle_Draw export 18 RestartMainGame_1 -> 0x144d735c0 -> 0x144df5ed0 EndGamePhase/StartGamePhase -> MainGame override 0x144df8240 -> Start.
- Legacy evidence:
  - GA_MainGameState_BustBoth ExecuteUbergraph K[4] @127 RunScriptAsync(CS_Battle_Draw); K[1] @10 K2_EndAbility
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_BustBoth.uasset | ExecuteUbergraph_GA_MainGameState_BustBoth | @127 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_Draw.CS_Battle_Draw'), EX_NoObject(), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBoth.GA_M`
  - `GA_MainGameState_BustBoth.uasset | ExecuteUbergraph_GA_MainGameState_BustBoth | @10 | Parameters=[] VirtualFunctionName=K2_EndAbility`
- Native refs: 0x144df5ed0 RestartMainGame; 0x144d735c0 CmdRestartMainGame; 0x144df81f0 StartMainGame (resume via StartGamePhase)
- Vectors:
  - `V-T27` state=BustBoth inputs={"both_busted": true} → expected=Terminal (CS_Battle_Draw) -> RestartMainGame -> StartGamePhase -> Start (K[4]@127 RunScriptAsync(CS_Battle_Draw); CS_Battle_Draw export 18 RestartMainGame_1 -> native RestartMainGame 0x144df5ed0 -> End/StartGamePhase)

### T28 — Ending_01 → WB_GameOver (UI)

- Mechanism: WB_Ending_Kari creates WB_GameOver_C, calls BCS_PlayerProgressSubsystem:AchieveEnding and vcall To GameOver
- Trigger: Ending screen choreography complete (after AchieveEnding)
- Condition: Ending ID formatted into Message text; Delay before AchieveEnding/To GameOver; WB_Ending_Kari also runs CS_Battle_GameOver
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - WB_Ending_Kari (33 exprs): Create WB_GameOver_C + AddToPlayerScreen; RunScript(CS_Battle_GameOver); KismetTextLibrary:Format stringtable A277EB524F4944BE08AEC28EB59328A1; BCS_PlayerProgressSubsystem:AchieveEnding; vcall To GameOver
  - GA_MainGameState_Ending_01 K2_ActivateAbility -> ubergraph: Create(WB_Ending_Kari_C), SetIntPropertyByName Ending ID, SetTextPropertyByName Message, AddToPlayerScreen
- Kismet citations (asset | function | offset | expression):
  - `WB_Ending_Kari.uasset | ExecuteUbergraph_WB_Ending_Kari | @30 | Parameters=[] VirtualFunctionName=To GameOver`
  - `WB_Ending_Kari.uasset | ExecuteUbergraph_WB_Ending_Kari | @829 | ContextExpression=EX_FinalFunction(Parameters=[EX_InstanceVariable(Variable={New:{Path:[Ending ID] ResolvedOwner:WidgetBlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.WB_Ending_Kari_C'}})] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:AchieveEnding') ObjectExpression=EX_LocalVariable`
  - `WB_Ending_Kari.uasset | ExecuteUbergraph_WB_Ending_Kari | @244 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Battle/CS_Battle_GameOver.CS_Battle_GameOver'), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/ED/WB_Ending_Kari.WB_Ending_Kari_C:Ex`
  - `GA_MainGameState_Ending_01.uasset | ExecuteUbergraph_GA_MainGameState_Ending_01 | @0 | CodeOffsetExpression=EX_LocalVariable(Variable={New:{Path:[EntryPoint] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_01.GA_MainGameState_Ending_01_C:ExecuteUbergraph_GA_MainGameState_Ending_01'}})`
- Native refs: 0x144e051a0 AchieveEnding; 0x144d86610 ShowEnding; 0x144d7f010 HideEnding
- Vectors:
  - `V-T28` state=Ending_01 inputs={"ending_screen_choreography_done": true} → expected=WB_GameOver (UI) (WB_Ending_Kari -> Create WB_GameOver_C + RunScript(CS_Battle_GameOver) + PlayerProgressSubsystem:AchieveEnding)

### T29 — Ending trigger (unobserved) → Ending_01 / Ending_02

- Mechanism: Unobserved in probed assets; likely selected by ending logic/script using Ending ID (BCS_MainGameRuleDataAsset has OneNightEndingCount, TripDeathEndingID, ChallengeUnlockEndingID)
- Trigger: Reaching an ending (Ending ID 1 = 敗北/Defeat, Ending ID 2 = 通常勝利/Normal victory)
- Condition: No BlueprintGeneratedClass reference to GA_MainGameState_Ending_01_C / Ending_02_C was found in the 32 state/system packages or 5 flow-probe packages
- Legacy confidence (pinned): `hypothesized`
- **p40 status**: reclassified: assets confirmed, trigger unobserved and superseded — BLOCKER: Blueprint Ending/Ending_01/Ending_02 unreachable (0 external refs / 3672 pkgs); shipped endpoints use script AchieveEnding+ShowEnding -> 0x144e051a0/0x144d86610.
- **Blocker**: T29: Blueprint Ending trigger unobserved (superseded by script-driven endings)
- Legacy evidence:
  - GA_MainGameState_Ending_01 CDO Ending ID=1 Ending Name=敗北
  - GA_MainGameState_Ending_02 CDO Ending ID=2 Ending Name=通常勝利 (no functions)
  - Cross-package class reference scan over b05_state_probe_k.json + b05_flow_probe_k.json
- Kismet citations (asset | function | offset | expression):
  - `GA_MainGameState_Ending_01.uasset | ExecuteUbergraph_GA_MainGameState_Ending_01 | @0 | CodeOffsetExpression=EX_LocalVariable(Variable={New:{Path:[EntryPoint] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending_01.GA_MainGameState_Ending_01_C:ExecuteUbergraph_GA_MainGameState_Ending_01'}})`
  - `GA_MainGameState_Ending.uasset | GetDisplayText | @0 | Assignment=EX_CallMath(Parameters=[EX_InstanceVariable(Variable={New:{Path:[Ending Name] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/ED/GA_MainGameState_Ending.GA_MainGameState_Ending_C'}})] StackNode=Class'/Script/Engine.KismetTextLibrary:Conv_NameToText') Property={New:{Path:[CallFunc_Conv_NameT`
- Native refs: 0x144e051a0 AchieveEnding; 0x144d86610 ShowEnding; 0x144d7f010 HideEnding
- Vectors:
  - `V-T29` state=(none - Blueprint Ending states unreachable) inputs={"AchieveEnding(EndingID in 1..11)": true} → expected=(no transition to GA_MainGameState_Ending*) (BLOCKER: all ending flows are event-script + native ShowEnding/AchieveEnding; no Blueprint reference to Ending states in 3672 packages)

### G01 — Boot.umap (BP_GameMode_Boot / BP_PlayerController_Boot) → Title (WB_Title)

- Mechanism: LevelScript creates WB_Boot, WB_Title, calls ShowFirstLanguageSelectIfNeeded(WB_LanguageSelect,10000), WB_Boot.Play LogoMovie, Show Title; WB_Boot.OnFinishFadeOut delegate -> Show Title
- Trigger: Boot level BeginPlay; language select finished; logo movie finished / WB_Boot.OnFinishFadeOut
- Condition: Game default map Boot.umap (127 ubergraph exprs)
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - Boot.umap ExecuteUbergraph: Create WB_Boot/WB_Title + AddToPlayerScreen; BCS_AsyncAction_FirstLanguageSelect:ShowFirstLanguageSelectIfNeeded(WB_LanguageSelect, 10000) K[27]; WB_Boot.Play LogoMovie K[40]; Show Title K[88]; WB_Boot.OnFinishFadeOut delegate
- Kismet citations (asset | function | offset | expression):
  - `Boot.umap | ExecuteUbergraph_Boot | @575 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Boot/WB_LanguageSelect.WB_LanguageSelect_C'), EX_IntConst(Value=10000)] StackNode=Class'/Script/Bacchus.BCS_AsyncAction_FirstLanguageSelect:ShowFirstLanguageSelectIfNeeded') Variable=EX_LocalVariable(Variable={Ne`
  - `Boot.umap | ExecuteUbergraph_Boot | @790 | ContextExpression=EX_LocalVirtualFunction(Parameters=[] VirtualFunctionName=Play LogoMovie) ObjectExpression=EX_InstanceVariable(Variable={New:{Path:[WB Boot] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacchus/Maps/Boot.Boot_C'}}) Offset=14 RValuePointer={New:{Path:[]}}`
  - `Boot.umap | ExecuteUbergraph_Boot | @1269 | Parameters=[] VirtualFunctionName=Show Title`
  - `Boot.umap | ExecuteUbergraph_Boot | @1535 | Delegate=EX_Context(ContextExpression=EX_InstanceVariable(Variable={New:{Path:[OnFinishFadeOut] ResolvedOwner:WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Boot/WB_Boot.WB_Boot_C'}}) ObjectExpression=EX_InstanceVariable(Variable={New:{Path:[WB Boot] ResolvedOwner:BlueprintGeneratedClass'/Game/Bacchus/Maps/Boot.Boot_C'}}) Of`
  - `Boot.umap | ExecuteUbergraph_Boot | @216 | Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame")), EX_LocalVariable(Variable={New:{Path:[K2Node_CreateDelegate_OutputDelegate_2] ResolvedOwner:Function'/Game/Bacchus/Maps/Boot.Boot_C:ExecuteUbergraph_Boot'}}), EX_StructConst(Proper  [LoadAsset LV_Sandbox_MainGame]`
  - `Boot.umap | ExecuteUbergraph_Boot | @379 | Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame")), EX_True(), EX_StringConst(Value="")] StackNode=Class'/Script/Engine.GameplayStatics:OpenLevelBySoftObjectPtr'  [OpenLevelBySoftObjectPtr LV_Sandbox_MainGame]`
- Native refs: Boot.umap Kismet flow (cooked); no native body
- Vectors:
  - `V-G01` state=Boot.umap inputs={"BeginPlay": true, "language_select_done": true, "logo_finished_or_skipped": true} → expected=Title (WB_Title) (Create WB_Boot + ShowFirstLanguageSelectIfNeeded -> Play LogoMovie -> Show Title)

### G02 — Title (WB_Title) → LV_Sandbox_MainGame

- Mechanism: Title button -> DoesSaveDataExist ? OpenConfirmDialog(WB_Setting_Confirm_C, request NewGame) : OpenDifficultySelect(WB_DifficultySelect_C); OnDifficultySelected -> BCS_PlayerProgressSubsystem:StartNewGameWithDifficulty -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "From=NewGame?")
- Trigger: New Game confirmed and difficulty selected
- Condition: NewGame flow; existing save triggers overwrite confirm first
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - WB_Title ExecuteUbergraph K[84] @2372 DoesSaveDataExist; K[85]/K[86] @2428 OpenConfirmDialog(WB_Setting_Confirm_C, NewGame); K[88] @2475 OpenDifficultySelect(WB_DifficultySelect_C); K[297]/K[299] confirm request NewGame -> OpenDifficultySelect; K[311] @8215 StartNewGameWithDifficulty; K[61] @1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, "From=NewGame?")
- Kismet citations (asset | function | offset | expression):
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @2372 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:DoesSaveDataExist') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameInstanceSubsystem_ReturnValue_2] ResolvedOwner:Function'/Game/Bacchus/Art/UI/Title/WB_Title.WB_Title_C:Execu`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @2428 | Parameters=[EX_ObjectConst(Value=WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Setting/WB_Setting_Confirm.WB_Setting_Confirm_C'), EX_InstanceVariable(Variable={New:{Path:[NewGameConfirmMessage] ResolvedOwner:WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Title/WB_Title.WB_Title_C'}}), EX_NameConst(Value=NewGame), EX_Int`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @2475 | Parameters=[EX_ObjectConst(Value=WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Title/WB_DifficultySelect.WB_DifficultySelect_C'), EX_IntConst(Value=120)] StackNode=Class'/Script/Bacchus.BCS_MenuRootWidget:OpenDifficultySelect'`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @8215 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[EX_LocalVariable(Variable={New:{Path:[K2Node_Event_Difficulty] ResolvedOwner:Function'/Game/Bacchus/Art/UI/Title/WB_Title.WB_Title_C:ExecuteUbergraph_WB_Title'}})] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:StartNewGameWithDifficulty') ObjectEx`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @1935 | Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame")), EX_True(), EX_StringConst(Value="From=NewGame?")] StackNode=Class'/Script/Engine.GameplayStatics:OpenLevelBySoftObjectPtr'`
- Native refs: Title Kismet + 0x142892ed0 travel helper (observed at WB_GameMenu deferred confirm; Level travel pattern)
- Vectors:
  - `V-G02` state=WB_Title inputs={"NewGame": true, "difficulty_selected": true} → expected=LV_Sandbox_MainGame (OpenDifficultySelect -> StartNewGameWithDifficulty -> OpenLevelBySoftObjectPtr(..., "From=NewGame?"))

### G03 — Title (WB_Title) → LV_Sandbox_MainGame

- Mechanism: BCS_PlayerProgressSubsystem:PrepareNormalContinueFromTitle (or PrepareChallengeContinueFromTitle / challenge choice) then OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "From=Continue?")
- Trigger: Continue selected with existing save
- Condition: Button_Continue enabled iff DoesSaveDataExist; challenge save opens WB_ChoiseSimple challenge choice
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - WB_Title ExecuteUbergraph K[144] @3968 PrepareNormalContinueFromTitle (K[143] @3938 GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem)); K[70] @2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, "From=Continue?")
  - K[157] @4306 PrepareChallengeContinueFromTitle (K[156] @4276 GetGameInstanceSubsystem); K[170] @4695 OpenChoiceDialog(WB_ChoiseSimple_C, ChallengeChoice); K[168] @4572 GetChallengeContinueLabel; K[169] @4622 challenge choice array = GetChallengeContinueLabel + SYS_05BTN_TTL_000; K[277] @7583 SetIsEnabled(Button_Continue, DoesSaveDataExist)
- Kismet citations (asset | function | offset | expression):
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @3968 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:PrepareNormalContinueFromTitle') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameInstanceSubsystem_ReturnValue_7] ResolvedOwner:Function'/Game/Bacchus/Art/UI/Title/WB_Title.WB_`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @4306 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:PrepareChallengeContinueFromTitle') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameInstanceSubsystem_ReturnValue_9] ResolvedOwner:Function'/Game/Bacchus/Art/UI/Title/WB_Title.`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @2120 | Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame")), EX_True(), EX_StringConst(Value="From=Continue?")] StackNode=Class'/Script/Engine.GameplayStatics:OpenLevelBySoftObjectPtr'`
- Native refs: Title Kismet
- Vectors:
  - `V-G03` state=WB_Title inputs={"Continue": true, "save_exists": true} → expected=LV_Sandbox_MainGame (PrepareNormalContinueFromTitle / PrepareChallengeContinueFromTitle -> OpenLevel(..., "From=Continue?"))

### G04 — Title (WB_Title) → LV_Sandbox_MainGame

- Mechanism: BCS_PlayerProgressSubsystem:StartChallengeFromTitle -> GetChallengeStartMapOptions -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options)
- Trigger: Challenge start from title
- Condition: Challenge mode button / RequestId ChallengeNewGame or ChallengeChoice
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - WB_Title ExecuteUbergraph K[119] @3375 StartChallengeFromTitle; K[138] @3768 GetChallengeStartMapOptions; K[139] @3818 OpenLevelBySoftObjectPtr; K[295] @7992 StartChallengeNewGame; K[326] @8529 StartChallengeContinue
- Kismet citations (asset | function | offset | expression):
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @3375 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:StartChallengeFromTitle') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameInstanceSubsystem_ReturnValue_5] ResolvedOwner:Function'/Game/Bacchus/Art/UI/Title/WB_Title.WB_Title_C`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @3768 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:GetChallengeStartMapOptions') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameInstanceSubsystem_ReturnValue_10] ResolvedOwner:Function'/Game/Bacchus/Art/UI/Title/WB_Title.WB_Ti`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @7992 | Parameters=[] VirtualFunctionName=StartChallengeNewGame`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @8529 | Parameters=[] VirtualFunctionName=StartChallengeContinue`
- Native refs: Title Kismet
- Vectors:
  - `V-G04` state=WB_Title inputs={"ChallengeStart": true} → expected=LV_Sandbox_MainGame (StartChallengeFromTitle -> GetChallengeStartMapOptions -> OpenLevelBySoftObjectPtr)

### G05 — Title (WB_Title) → Quit

- Mechanism: OpenConfirmDialog(WB_Setting_Confirm_C, Exit) -> KismetSystemLibrary:QuitGame
- Trigger: Exit confirmed
- Condition: Exit confirm request id Exit; CS_Title_Exit RunScriptAsync also runs on exit button
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - WB_Title ExecuteUbergraph K[43] @1503 RunScriptAsync(CS_Title_Exit); K[249] @6696 OpenConfirmDialog(WB_Setting_Confirm_C, ExitConfirmMessage, request Exit); K[301] @8088 EqualEqual_NameName(RequestId, Exit); K[303] @8144 vcall Start Quit; K[79] @2306 QuitGame
- Kismet citations (asset | function | offset | expression):
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @1503 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Title/CS_Title_Exit.CS_Title_Exit'), EX_NoObject(), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable_1] ResolvedOwner:Function'/Game/Bacchus/Art/UI/Title/WB_Title.WB_Title_C:ExecuteUbergraph_WB_Ti`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @2428 | Parameters=[EX_ObjectConst(Value=WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Setting/WB_Setting_Confirm.WB_Setting_Confirm_C'), EX_InstanceVariable(Variable={New:{Path:[NewGameConfirmMessage] ResolvedOwner:WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Title/WB_Title.WB_Title_C'}}), EX_NameConst(Value=NewGame), EX_Int`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @2306 | Parameters=[EX_Self(), EX_NoObject(), EX_ByteConst(Value=0), EX_False()] StackNode=Class'/Script/Engine.KismetSystemLibrary:QuitGame'`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @6696 | Parameters=[EX_ObjectConst(Value=WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Setting/WB_Setting_Confirm.WB_Setting_Confirm_C'), EX_InstanceVariable(Variable={New:{Path:[ExitConfirmMessage] ResolvedOwner:WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Title/WB_Title.WB_Title_C'}}), EX_NameConst(Value=Exit), EX_IntConst(`
- Native refs: WB_GameMenu mode-2 quit path 0x144e5e7e0 -> 0x142978a40 console "quit"; Title Kismet QuitGame
- Vectors:
  - `V-G05` state=WB_Title inputs={"Exit": true, "confirmed": true} → expected=Quit (OpenConfirmDialog(Exit) -> QuitGame)

### G06 — LV_Sandbox_MainGame (LevelScriptActor) → CS_EVENT_000_00 (NewGame intro)

- Mechanism: ParseOption("From") -> NotEqual_StriStri(From, "NewGame") K[9] -> JumpIfNot @225 target 369 -> K[16] CS_ScriptArgs -> K[17] RunScriptAsync(CS_EVENT_000_00); binds OnStarted/OnCompleted/OnAborted/OnFailed delegates and calls Activate (K[28]); OnCompleted (entry @1019) clears bStartNewGame
- Trigger: Map option From == NewGame
- Condition: Launch string "From=NewGame?" supplied by WB_Title K[61] @1935; switch falls into the NewGame branch when From == "NewGame" (NotEqual false -> JumpIfNot @225 jumps to @369), skipping the Continue check and the else StartGamePhase block
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - LV_Sandbox_MainGame.umap ExecuteUbergraph K[8] @122 ParseOption("From"); K[9] @187 NotEqual_StriStri(From, "NewGame"); K[10] @225 JumpIfNot -> 369; K[17] @467 RunScriptAsync(CS_EVENT_000_00); K[18]-K[28] IsValid, bind OnStarted/OnCompleted/OnAborted/OnFailed delegates, Activate; K[29] @839 PopExecutionFlow
  - OnCompleted_D8373AFC457010D7C93FC699316D542B entry @1019 -> K[37] @1019 copy param; K[38] @1038 GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem); K[39] @1068 bStartNewGame=false; K[40] @1101 PopExecutionFlow; OnStarted entry @1102, OnAborted @999, OnFailed @979 copy param only
  - WB_Title K[61] @1935 passes "From=NewGame?"
- Kismet citations (asset | function | offset | expression):
  - `LV_Sandbox_MainGame.umap | ExecuteUbergraph_LV_Sandbox_MainGame | @122 | Assignment=EX_CallMath(Parameters=[EX_Context(ContextExpression=EX_InstanceVariable(Variable={New:{Path:[OptionsString] ResolvedOwner:Class'/Script/Engine.GameModeBase'}}) ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameMode_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox`
  - `LV_Sandbox_MainGame.umap | ExecuteUbergraph_LV_Sandbox_MainGame | @187 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_ParseOption_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame_C:ExecuteUbergraph_LV_Sandbox_MainGame'}}), EX_StringConst(Value="NewGame")] StackNode=Class'/Script/Engine.KismetStringLibr`
  - `LV_Sandbox_MainGame.umap | ExecuteUbergraph_LV_Sandbox_MainGame | @467 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_00.CS_EVENT_000_00'), EX_Self(), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable] ResolvedOwner:Function'/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sa`
- Native refs: Map LevelScript Kismet
- Vectors:
  - `V-G06` state=LV_Sandbox_MainGame inputs={"From": "NewGame"} → expected=CS_EVENT_000_00 (ParseOption("From") == "NewGame" -> RunScriptAsync(CS_EVENT_000_00))

### G07 — LV_Sandbox_MainGame (LevelScriptActor) → CS_Search_Continue (continue script)

- Mechanism: ParseOption("From") -> NotEqual_StriStri(From, "Continue") K[11] -> JumpIfNot @278 target 840 -> K[30] CS_ScriptArgs -> K[31] RunScript(CS_Search_Continue)
- Trigger: Map option From == Continue
- Condition: Launch string "From=Continue?" supplied by WB_Title K[70] @2120; switch falls into the Continue branch when From == "Continue" (NotEqual false -> JumpIfNot @278 jumps to @840)
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - LV_Sandbox_MainGame.umap ExecuteUbergraph K[11] @239 NotEqual_StriStri(From, "Continue"); K[12] @278 JumpIfNot -> 840; K[30] @840 CS_ScriptArgs; K[31] @938 RunScript(CS_Search_Continue); K[32] @978 PopExecutionFlow
  - WB_Title K[70] @2120 passes "From=Continue?"
- Kismet citations (asset | function | offset | expression):
  - `LV_Sandbox_MainGame.umap | ExecuteUbergraph_LV_Sandbox_MainGame | @239 | Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_ParseOption_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame_C:ExecuteUbergraph_LV_Sandbox_MainGame'}}), EX_StringConst(Value="Continue")] StackNode=Class'/Script/Engine.KismetStringLib`
  - `LV_Sandbox_MainGame.umap | ExecuteUbergraph_LV_Sandbox_MainGame | @938 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Search/CS_Search_Continue.CS_Search_Continue'), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable_1] ResolvedOwner:Function'/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGa`
  - `LV_Sandbox_MainGame.umap | ExecuteUbergraph_LV_Sandbox_MainGame | @467 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_00.CS_EVENT_000_00'), EX_Self(), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable] ResolvedOwner:Function'/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sa`
- Native refs: Map LevelScript Kismet
- Vectors:
  - `V-G07` state=LV_Sandbox_MainGame inputs={"From": "Continue"} → expected=CS_Search_Continue (ParseOption("From") == "Continue" -> RunScript(CS_Search_Continue))

### G08 — LV_Sandbox_MainGame (LevelScriptActor) → BCS_MainGameSubsystem:StartGamePhase

- Mechanism: Fall-through path (From != NewGame and From != Continue): K[13] LetObj GetWorldSubsystem(BCS_MainGameSubsystem); K[14] LetBool Context(vcall StartGamePhase, return value stored in CallFunc_StartGamePhase_ReturnValue); K[15] PopExecutionFlow
- Trigger: Map option From is neither NewGame nor Continue (or absent)
- Condition: From differs from both "NewGame" and "Continue" (or is absent): neither JumpIfNot target (369 for NewGame, 840 for Continue) is taken. Separately, the ReceiveBeginPlay entry path (entry @1396 -> K[52] Jump 1223) pushes flow 1346, calls StartCameraFade, creates WB_SharedDialogue_C + AddToPlayerScreen(0), pops to 1346 and calls DelayUntilNextTick; the periodic check is K[4] IsAnyScriptRunning / K[5] JumpIfNot -> 101. OnCompleted of CS_EVENT_000_00 clears bStartNewGame (K[39] @1068).
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - LV_Sandbox_MainGame.umap ExecuteUbergraph K[10] @225 JumpIfNot(..., 369); K[12] @278 JumpIfNot(..., 840); K[13] @292 LetObj GetWorldSubsystem(BCS_MainGameSubsystem); K[14] @322 LetBool Context(vcall StartGamePhase); K[15] @368 PopExecutionFlow
  - BeginPlay path: ReceiveBeginPlay entry @1396 -> K[52] Jump 1223; K[46] @1223 PushExecutionFlow 1346; K[47] GetPlayerCameraManager; K[48] @1254 StartCameraFade(1,1,0.016667,LinearColor(0,0,0,0),false,true); K[49] Jump 1122; K[43] @1122 Create(WB_SharedDialogue_C); K[44] @1175 AddToPlayerScreen(0); K[45] @1222 Pop -> 1346; K[50] @1346 DelayUntilNextTick (SkipOffset 15); K[51] @1395 Pop -> 1401; K[2] @15 DelayUntilNextTick (SkipOffset 65); K[4] @65 IsAnyScriptRunning; K[5] @86 JumpIfNot -> 101; strings parsed: "From", "NewGame", "Continue"
  - bStartNewGame=false is K[39] @1068 inside CS_EVENT_000_00's OnCompleted handler (entry @1019), not the fall-through branch (K[14] @322 is the StartGamePhase vcall)
- Kismet citations (asset | function | offset | expression):
  - `LV_Sandbox_MainGame.umap | ExecuteUbergraph_LV_Sandbox_MainGame | @322 | Assignment=EX_Context(ContextExpression=EX_VirtualFunction(Parameters=[] VirtualFunctionName=StartGamePhase) ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetWorldSubsystem_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame_C:ExecuteUbergraph_LV_Sandb`
  - `LV_Sandbox_MainGame.umap | ExecuteUbergraph_LV_Sandbox_MainGame | @292 | Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=Class'/Script/Bacchus.BCS_MainGameSubsystem')] StackNode=Class'/Script/Engine.SubsystemBlueprintLibrary:GetWorldSubsystem') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetWorldSubsystem_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Maps/Sandbox/Ma`
- Native refs: 0x144dd6b90 base StartGamePhase; 0x144df8240 MainGame override StartGamePhase
- Vectors:
  - `V-G08` state=LV_Sandbox_MainGame inputs={"From": "(anything else / absent)"} → expected=BCS_MainGameSubsystem:StartGamePhase (fall-through -> GetWorldSubsystem(BCS_MainGameSubsystem) -> StartGamePhase)

### G09 — BCS_MainGameSubsystem:StartGamePhase → GA_MainGameState_Start

- Mechanism: Native BCS_MainGameSubsystem::StartGamePhase -> director ASC grants/activates GA_MainGameState_Start_C (native C++ body not present in cooked assets)
- Trigger: Main game phase starts after map load / intro script
- Condition: Inferred because no Blueprint in the probed set references GA_MainGameState_Start_C except its own package; all other states are referenced from other states or native subsystem
- Legacy confidence (pinned): `hypothesized`
- **p40 status**: confirmed — Native 0x144dd6b90 sets +0x58 and broadcasts OnStartGamePhase via 0x142302eb0 (+0x38); BP_Drinker_Player ReceiveBeginPlay @40 binds OnStartGamePhase and handler @1209 calls K2_GiveAbilityAndActivateOnce(GA_MainGameState_Start_C, Level=Conv_BoolToInt(FinishedOpening)); vector V-G09.
- Legacy evidence:
  - BP_PlayerController_MainGame ExecuteUbergraph K[3] @45 and K[104] @2409 vcall StartGamePhase; K[101] @2344 SearchModeSubsystem:Start(true,false) before K[104]; LV_Sandbox_MainGame K[13] @292 StartGamePhase
  - No external BlueprintGeneratedClass reference to GA_MainGameState_Start found in cross-package scan
- Kismet citations (asset | function | offset | expression):
  - `BP_Drinker_Player.uasset | ExecuteUbergraph_BP_Drinker_Player | @40 | Delegate=EX_LocalVariable(Variable={New:{Path:[K2Node_CreateDelegate_OutputDelegate] ResolvedOwner:Function'/Game/Bacchus/Gameplay/Character/Player/BP_Drinker_Player.BP_Drinker_Player_C:ExecuteUbergraph_BP_Drinker_Player'}}) FunctionName=OnStartGamePhase_Event ObjectTerm=EX_Self()`
  - `BP_Drinker_Player.uasset | ExecuteUbergraph_BP_Drinker_Player | @1209 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[EX_LocalVariable(Variable={New:{Path:[K2Node_ClassDynamicCast_AsBCS_Main_Game_State_Ability] ResolvedOwner:Function'/Game/Bacchus/Gameplay/Character/Player/BP_Drinker_Player.BP_Drinker_Player_C:ExecuteUbergraph_BP_Drinker_Player'}}), EX_LocalVariable(Variable={`
- Native refs: 0x144dd6b90 base StartGamePhase broadcasts OnStartGamePhase; BP_Drinker_Player handler grants GA_MainGameState_Start_C
- Vectors:
  - `V-G09` state=BCS_MainGameSubsystem::StartGamePhase inputs={"bIsGamePhase": false, "guard_5d0": false, "obj110_is_4_or_null": true} → expected=GA_MainGameState_Start (0x144dd6b90 sets +0x58=1, broadcasts OnStartGamePhase -> BP_Drinker_Player grants Start (Level=FinishedOpening?1:0))

### G10 — WB_GameOver → LV_Sandbox_MainGame (Retry)

- Mechanism: On Retry (WB_Choise right, bound to On Retry K[106]) -> widget animation K[126] -> Finished_831C0AB5 (entry @4276) -> WB_Choise Fade Out K[138] + Delay 0.6 K[139] (SkipOffset 1222) -> ResetProgressForNewGame K[40], AsyncSaveData K[42], GetRetryOpenLevelOptions K[46], OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, options) K[47]
- Trigger: Retry / New Game pressed on GameOver screen
- Condition: bChallengeChoiceOnly / bStartNewGame handling; WB_Choise UseMoney property; retry button label ResolveRetryButtonText(SYS_05BTN_TTL_000)
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - WB_GameOver ExecuteUbergraph: K[96] @2771 Create(WB_Choise_C); K[97] @2824 SYS_05BTN_END_000; K[99] @2936 SYS_05BTN_TTL_000; K[100] @3017 ResolveRetryButtonText; K[101] @3054 SetTextPropertyByName Text_Right; K[102] @3095 SetBoolPropertyByName UseMoney; K[104] @3147 bind On Title + K[105] AddMulticastDelegate OnPressedLeftFast; K[106] @3211 bind On Retry + K[107] AddMulticastDelegate OnPressedRightFast; K[108] @3275 AddToPlayerScreen(0)
  - On Retry entry @3956 -> K[126] @3956 widget animation; Finished_831C0AB5426E5F91AFD42098EAB7C41C entry @4276 -> K[138] @4276 Fade Out + K[139] @4312 Delay 0.6 (SkipOffset 1222) -> K[40] @1252 ResetProgressForNewGame; K[42] @1324 AsyncSaveData; K[44] @1396 Not_PreBool(bChallengeChoiceOnly); K[45] @1425 set bStartNewGame; K[46] @1466 GetRetryOpenLevelOptions; K[47] @1494 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, options); K[48] @1593 PopExecutionFlow
- Kismet citations (asset | function | offset | expression):
  - `WB_GameOver.uasset | ExecuteUbergraph_WB_GameOver | @1466 | Assignment=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_GrowthScreenWidget:GetRetryOpenLevelOptions') Property={New:{Path:[CallFunc_GetRetryOpenLevelOptions_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Art/UI/GameOver/WB_GameOver.WB_GameOver_C:ExecuteUbergraph_WB_GameOver'}} Variable=EX_LocalVariable(V`
  - `WB_GameOver.uasset | ExecuteUbergraph_WB_GameOver | @1252 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:ResetProgressForNewGame') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameInstanceSubsystem_ReturnValue_3] ResolvedOwner:Function'/Game/Bacchus/Art/UI/GameOver/WB_GameOver.WB_G`
  - `WB_GameOver.uasset | ExecuteUbergraph_WB_GameOver | @1494 | Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame")), EX_True(), EX_LocalVariable(Variable={New:{Path:[CallFunc_GetRetryOpenLevelOptions_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Art/UI/GameOver/WB_GameOver.WB_GameOver_C:Execu`
  - `WB_GameOver.uasset | ExecuteUbergraph_WB_GameOver | @1594 | Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Boot.Boot")), EX_True(), EX_StringConst(Value="From=Menu?")] StackNode=Class'/Script/Engine.GameplayStatics:OpenLevelBySoftObjectPtr'`
- Native refs: WB_GameOver Kismet (Retry -> OpenLevelBySoftObjectPtr)
- Vectors:
  - `V-G10` state=WB_GameOver inputs={"Retry": true} → expected=LV_Sandbox_MainGame (Retry) (ResetProgressForNewGame + GetRetryOpenLevelOptions -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame))

### G11 — WB_GameOver → Boot.umap (Title)

- Mechanism: On Title (WB_Choise left, bound to On Title K[104]) -> widget animation K[132] -> Finished_3688DF84 (entry @1710) -> WB_Choise Fade Out K[57] + Delay 0.6 K[58] (SkipOffset 1594) -> OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Boot.Boot", true, "From=Menu?") K[49]
- Trigger: Title pressed on GameOver screen
- Condition: On Title delegate
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - WB_GameOver ExecuteUbergraph K[104] @3147 bind On Title -> OnPressedLeftFast; K[106] @3211 bind On Retry -> OnPressedRightFast; On Title entry @4116 -> K[132] @4116 widget animation; Finished_3688DF84445D0B92C70D4382005C1FFA entry @1710 -> K[57] @1710 Fade Out + K[58] @1746 Delay 0.6 (SkipOffset 1594) -> K[49] @1594 OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Boot.Boot", "From=Menu?"); K[50] @1649 PopExecutionFlow
- Kismet citations (asset | function | offset | expression):
  - `WB_GameOver.uasset | ExecuteUbergraph_WB_GameOver | @1594 | Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Boot.Boot")), EX_True(), EX_StringConst(Value="From=Menu?")] StackNode=Class'/Script/Engine.GameplayStatics:OpenLevelBySoftObjectPtr'`
  - `WB_GameOver.uasset | ExecuteUbergraph_WB_GameOver | @3147 | Delegate=EX_LocalVariable(Variable={New:{Path:[K2Node_CreateDelegate_OutputDelegate_3] ResolvedOwner:Function'/Game/Bacchus/Art/UI/GameOver/WB_GameOver.WB_GameOver_C:ExecuteUbergraph_WB_GameOver'}}) FunctionName=On Title ObjectTerm=EX_Self()`
- Native refs: WB_GameOver Kismet (Title -> OpenLevelBySoftObjectPtr Boot "From=Menu?")
- Vectors:
  - `V-G11` state=WB_GameOver inputs={"Title": true} → expected=Boot.umap (Title) (OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Boot.Boot", true, "From=Menu?"))

### G12 — WB_Title button → WB_DifficultySelect / WB_Confirm

- Mechanism: DoesSaveDataExist ? OpenConfirmDialog(WB_Setting_Confirm_C, request NewGame) : OpenDifficultySelect(WB_DifficultySelect_C)
- Trigger: New Game pressed
- Condition: Existing save requires overwrite confirmation; OnDifficultySelected event carries difficulty -> StartNewGameWithDifficulty
- Legacy confidence (pinned): `confirmed`
- **p40 status**: confirmed — Existing b05/b16 evidence retained; p40 adds native/infrastructure citation and deterministic vector.
- Legacy evidence:
  - WB_Title ExecuteUbergraph K[84]-K[88]; K[297]-K[299]; OnDifficultySelected handler K[310]/K[311]
- Kismet citations (asset | function | offset | expression):
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @2428 | Parameters=[EX_ObjectConst(Value=WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Setting/WB_Setting_Confirm.WB_Setting_Confirm_C'), EX_InstanceVariable(Variable={New:{Path:[NewGameConfirmMessage] ResolvedOwner:WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Title/WB_Title.WB_Title_C'}}), EX_NameConst(Value=NewGame), EX_Int`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @2475 | Parameters=[EX_ObjectConst(Value=WidgetBlueprintGeneratedClass'/Game/Bacchus/Art/UI/Title/WB_DifficultySelect.WB_DifficultySelect_C'), EX_IntConst(Value=120)] StackNode=Class'/Script/Bacchus.BCS_MenuRootWidget:OpenDifficultySelect'`
  - `WB_Title.uasset | ExecuteUbergraph_WB_Title | @2372 | Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:DoesSaveDataExist') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameInstanceSubsystem_ReturnValue_2] ResolvedOwner:Function'/Game/Bacchus/Art/UI/Title/WB_Title.WB_Title_C:Execu`
- Native refs: WB_Title Kismet
- Vectors:
  - `V-G12` state=WB_Title inputs={"NewGame": true} → expected=WB_DifficultySelect / WB_Confirm (DoesSaveDataExist ? OpenConfirmDialog : OpenDifficultySelect)

### G13 — Boot.umap → LV_Sandbox_MainGame

- Mechanism: LoadAsset(LV_Sandbox_MainGame) + OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "")
- Trigger: Possible developer/test shortcut key (InpActEvt_AnyKey/F/One/Two)
- Condition: Condition not decoded; key functions adjacent in Boot ubergraph; likely debug/quick-start, not used by normal Title flow
- Legacy confidence (pinned): `hypothesized`
- **p40 status**: confirmed — Decoded Boot.umap: LoadAsset+OpenLevel are normal startup; One/Two/F handlers gated by DevelopmentBuild().
- Legacy evidence:
  - Boot.umap ExecuteUbergraph K[12] LoadAsset(LV_Sandbox_MainGame) and K[17] OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, ""); input-key functions InpActEvt_AnyKey/F/One/Two present in Boot package
- Kismet citations (asset | function | offset | expression):
  - `Boot.umap | ExecuteUbergraph_Boot | @216 | Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame")), EX_LocalVariable(Variable={New:{Path:[K2Node_CreateDelegate_OutputDelegate_2] ResolvedOwner:Function'/Game/Bacchus/Maps/Boot.Boot_C:ExecuteUbergraph_Boot'}}), EX_StructConst(Proper`
  - `Boot.umap | ExecuteUbergraph_Boot | @379 | Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame")), EX_True(), EX_StringConst(Value="")] StackNode=Class'/Script/Engine.GameplayStatics:OpenLevelBySoftObjectPtr'`
  - `Boot.umap | ExecuteUbergraph_Boot | @1624 | Assignment=EX_CallMath(Parameters=[] StackNode=Class'/Script/LowEntryExtendedStandardLibrary.LowEntryExtendedStandardLibrary:DevelopmentBuild') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc_DevelopmentBuild_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Maps/Boot.Boot_C:ExecuteUbergraph_Boot'}})`
  - `Boot.umap | ExecuteUbergraph_Boot | @1285 | Parameters=[EX_Self(), EX_StringConst(Value="r.SetRes 1920x1080f"), EX_NoObject()] StackNode=Class'/Script/Engine.KismetSystemLibrary:ExecuteConsoleCommand'`
  - `Boot.umap | ExecuteUbergraph_Boot | @1659 | Assignment=EX_CallMath(Parameters=[] StackNode=Class'/Script/LowEntryExtendedStandardLibrary.LowEntryExtendedStandardLibrary:DevelopmentBuild') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc_DevelopmentBuild_ReturnValue_1] ResolvedOwner:Function'/Game/Bacchus/Maps/Boot.Boot_C:ExecuteUbergraph_Boot'}})  [DevelopmentBuild (gate for Two key)]`
  - `Boot.umap | ExecuteUbergraph_Boot | @1694 | Assignment=EX_CallMath(Parameters=[] StackNode=Class'/Script/LowEntryExtendedStandardLibrary.LowEntryExtendedStandardLibrary:DevelopmentBuild') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc_DevelopmentBuild_ReturnValue_2] ResolvedOwner:Function'/Game/Bacchus/Maps/Boot.Boot_C:ExecuteUbergraph_Boot'}})  [DevelopmentBuild (gate for F key)]`
  - `Boot.umap | ExecuteUbergraph_Boot | @1644 | BooleanExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_DevelopmentBuild_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Maps/Boot.Boot_C:ExecuteUbergraph_Boot'}})  [PopExecutionFlowIfNot (One key gate)]`
- Native refs: 0x144e5e7e0 mode-1 "From=Menu?" level-travel pattern (same helper family); Boot.umap dev-key gate
- Vectors:
  - `V-G13` state=Boot.umap inputs={"normal_startup": true, "DevBuild_One": "gated", "DevBuild_Two": "forces OpenLevel path", "DevBuild_F": "sets r.SetRes 1920x1080f"} → expected=LV_Sandbox_MainGame (normal startup LoadAsset @216 + OpenLevelBySoftObjectPtr @379; dev keys One/Two/F gated by DevelopmentBuild)

## Deterministic vectors (all)

| Vector | State | Inputs | Expected next | Rule |
|---|---|---|---|---|
| V-T01 | Start | `{"ability_started": true, "run_script_completed": true}` | PlayDrinkToBoard | unconditional K[64] TransitionToNextState (CDO NextStateAbilityClass=PlayDrinkToBoard_C) |
| V-T02 | PlayDrinkToBoard | `{"drink_placement_or_selection_accepted": true}` | ShuffleDrinksOnBoard | K[203] TransitionToNextState |
| V-T03 | ShuffleDrinksOnBoard | `{"shuffle_complete": true}` | SelectTrickCard | K[27] GiveAbilityAndActivateOnceOnDirector(SelectTrickCard_C) |
| V-T04 | SelectTrickCard | `{"trick_card_phase_done": true}` | SelectGlassPlayer | K[155] TransitionToNextState |
| V-T05 | SelectGlassPlayer | `{"Skip.Player": true}` | SelectGlassBartender | K2 @5059 -> K[43..45] grant SelectGlassBartender_C + EndAbility (K[132]@1528) at tag OnHasTag @1528 |
| V-T05b | SelectGlassPlayer | `{"Skip.Player": false, "glass_selected": true, "Twice.Player": false}` | SelectGlassBartender | OnDoesNotHaveTag wait/select flow finishes -> @1528 -> K[43..45] |
| V-T06 | SelectGlassPlayer | `{"Skip.Player": false, "glass_selected": true, "Twice.Player": true}` | SelectGlassPlayer | second HasGameplayTag(Twice.Player) OnHasTag @1753 -> K[47..49] grant SelectGlassPlayer_C Level=1 -> EndAbility |
| V-T07 | SelectGlassBartender | `{"Twice.Fam": false, "Skip.Player": true}` | SelectedGlassBoth | K[19..27] HasGameplayTag(Skip.Player) OnHasTag @1975 -> K[56..58] grant SelectedGlassBoth_C + K[1] EndAbility |
| V-T07b | SelectGlassBartender | `{"Twice.Fam": false, "Skip.Player": false, "IsSelectedByPlayerAndBartender": true}` | SelectedGlassBoth | K[47..55] switch true -> SelectedGlassBoth_C |
| V-T08 | SelectGlassBartender | `{"Twice.Fam": false, "Skip.Player": false, "IsSelectedByPlayerAndBartender": false}` | SelectGlassPlayer | K[47..55] switch false -> SelectGlassPlayer_C |
| V-TWICEFAM | SelectGlassBartender | `{"Twice.Fam": true}` | SelectGlassBartender (re-entry) | K[10..18] OnHasTag(Twice.Fam) @711 -> SendGameplayEvent(Glass.Selected.Fam) -> WaitDelay 0.5 -> @1056 re-grant GA_Fam_SelectGlass_C |
| V-T09 | SelectedGlassBoth | `{"Cheer_activated_and_ended": true, "Turn.End_received": true, "glass_return_timeline_finished": true}` | DrawCard | Cheer first K[103]@2961; WaitAbilityEnd(Cheer) @2335 -> WaitGameplayEvent(Turn.End) @219; After Cheer loops Curves -> ToEnd @3031 -> K[26]@536 SendGameplayEventToAll(Turn.End) -> K[27]@729 TransitionToNextState |
| V-T10 | SelectedGlassBoth | `{"entry": true}` | Cheer | K2_ActivateAbility 3208 -> WaitDelay 0.2 -> OnFinish_1A2F @3213 -> K[103]@2961 GiveAbilityAndActivateOnceWithEventData(Cheer_C) unconditional |
| V-T11 | DrawCard | `{"draw_or_discard_finished": true}` | SuggestChangeRules | K[140]@4074 TransitionToNextState |
| V-T12 | SuggestChangeRules | `{"fast_path": true}` | PlayDrinkToBoard | K[9] ResetFamRuleGauge -> K[10]@266 TransitionToNextState |
| V-T13 | SuggestChangeRules | `{"proposal_flow_completed": true}` | PlayDrinkToBoard | K[113]@2961 TransitionToNextState after cut-in/suggest/idle |
| V-T14 | ChoiseSkillItem | `{"selection_done_or_skip": true}` | SuggestChangeRules | K[94]/K[124]/K[129] TransitionToNextState |
| V-T15 | ReduceAlcohol | `{"state_entered": true}` | PlayDrinkToBoard | K[1]@10 TransitionToNextState; K[15] AddCurrentTurn; K[17] CoolOff.Finish |
| V-T16 | CustomDeck | `{"state_entered": true}` | 1stCheers | K[2] SetupDrinkDeck -> K[3]@72 TransitionToNextState |
| V-T17 | 1stCheers | `{"first_cheers_selection_done": true}` | SelectGlassBartender | K[84]@2400 GiveAbilityAndActivateOnceWithEventData(SelectGlassBartender_C) -> K[85]@2590 EndAbility |
| V-T18 | CoinFlip | `{"coinflip_result": "RandResult>=4 or FixResult.Front"}` | SelectGlassPlayer | K[11]@188 switch true -> SelectGlassPlayer_C; K[75]@2336 direct SelectGlassPlayer_C |
| V-T19 | CoinFlip | `{"coinflip_result": "RandResult<4"}` | SelectGlassBartender | K[11]@188 switch false -> SelectGlassBartender_C |
| V-T20 | Cheer | `{"IsBustedPlayer": true, "IsBustedBartender": false}` | BustPlayer | Busted K[12]@201 K2Node_Select -> BustPlayer_C |
| V-T21 | Cheer | `{"IsBustedPlayer": false, "IsBustedBartender": true}` | BustBartender | Busted K[12]@201 K2Node_Select -> BustBartender_C |
| V-T22 | Cheer | `{"IsBustedPlayer": true, "IsBustedBartender": true}` | BustBoth | Busted K[12]@201 K2Node_Select -> BustBoth_C |
| V-T23 | BustPlayer | `{"LP": 0}` | GameOver | EqualEqual_IntInt(GetLP,0) true -> RunScriptAsync(CS_EVENT_020_00) -> GameOver_C; Bust entry also LP==0 -> K[36]@633 GameOver_C |
| V-T24 | BustPlayer | `{"LP": 5, "entry": "Bust", "CoinFlip_result_false": true}` | SearchMode (subsystem sub-loop) | LP!=0 -> Jump 3837 -> GetWorldSubsystem(BCS_SearchModeSubsystem) -> Start(false,false) @3867 -> EndAbility |
| V-T25 | BustPlayer | `{"LP": 5, "CoinFlip_result_true": true}` | ChoiseSkillItem | OnFinish_37D1 true -> Shuffle(false) + glass Restart loop -> Turn.End @2857 -> ChoiseSkillItem_C @3070 -> EndAbility |
| V-T26 | BustBartender | `{"bartender_busted": true}` | ChoiseSkillItem | K[28]@875 Turn.End -> K[30]@1088 ChoiseSkillItem_C -> K[31]@1278 EndAbility |
| V-T27 | BustBoth | `{"both_busted": true}` | Terminal (CS_Battle_Draw) -> RestartMainGame -> StartGamePhase -> Start | K[4]@127 RunScriptAsync(CS_Battle_Draw); CS_Battle_Draw export 18 RestartMainGame_1 -> native RestartMainGame 0x144df5ed0 -> End/StartGamePhase |
| V-T28 | Ending_01 | `{"ending_screen_choreography_done": true}` | WB_GameOver (UI) | WB_Ending_Kari -> Create WB_GameOver_C + RunScript(CS_Battle_GameOver) + PlayerProgressSubsystem:AchieveEnding |
| V-T29 | (none - Blueprint Ending states unreachable) | `{"AchieveEnding(EndingID in 1..11)": true}` | (no transition to GA_MainGameState_Ending*) | BLOCKER: all ending flows are event-script + native ShowEnding/AchieveEnding; no Blueprint reference to Ending states in 3672 packages |
| V-G01 | Boot.umap | `{"BeginPlay": true, "language_select_done": true, "logo_finished_or_skipped": true}` | Title (WB_Title) | Create WB_Boot + ShowFirstLanguageSelectIfNeeded -> Play LogoMovie -> Show Title |
| V-G02 | WB_Title | `{"NewGame": true, "difficulty_selected": true}` | LV_Sandbox_MainGame | OpenDifficultySelect -> StartNewGameWithDifficulty -> OpenLevelBySoftObjectPtr(..., "From=NewGame?") |
| V-G03 | WB_Title | `{"Continue": true, "save_exists": true}` | LV_Sandbox_MainGame | PrepareNormalContinueFromTitle / PrepareChallengeContinueFromTitle -> OpenLevel(..., "From=Continue?") |
| V-G04 | WB_Title | `{"ChallengeStart": true}` | LV_Sandbox_MainGame | StartChallengeFromTitle -> GetChallengeStartMapOptions -> OpenLevelBySoftObjectPtr |
| V-G05 | WB_Title | `{"Exit": true, "confirmed": true}` | Quit | OpenConfirmDialog(Exit) -> QuitGame |
| V-G06 | LV_Sandbox_MainGame | `{"From": "NewGame"}` | CS_EVENT_000_00 | ParseOption("From") == "NewGame" -> RunScriptAsync(CS_EVENT_000_00) |
| V-G07 | LV_Sandbox_MainGame | `{"From": "Continue"}` | CS_Search_Continue | ParseOption("From") == "Continue" -> RunScript(CS_Search_Continue) |
| V-G08 | LV_Sandbox_MainGame | `{"From": "(anything else / absent)"}` | BCS_MainGameSubsystem:StartGamePhase | fall-through -> GetWorldSubsystem(BCS_MainGameSubsystem) -> StartGamePhase |
| V-G09 | BCS_MainGameSubsystem::StartGamePhase | `{"bIsGamePhase": false, "guard_5d0": false, "obj110_is_4_or_null": true}` | GA_MainGameState_Start | 0x144dd6b90 sets +0x58=1, broadcasts OnStartGamePhase -> BP_Drinker_Player grants Start (Level=FinishedOpening?1:0) |
| V-G10 | WB_GameOver | `{"Retry": true}` | LV_Sandbox_MainGame (Retry) | ResetProgressForNewGame + GetRetryOpenLevelOptions -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame) |
| V-G11 | WB_GameOver | `{"Title": true}` | Boot.umap (Title) | OpenLevelBySoftObjectPtr("/Game/Bacchus/Maps/Boot.Boot", true, "From=Menu?") |
| V-G12 | WB_Title | `{"NewGame": true}` | WB_DifficultySelect / WB_Confirm | DoesSaveDataExist ? OpenConfirmDialog : OpenDifficultySelect |
| V-G13 | Boot.umap | `{"normal_startup": true, "DevBuild_One": "gated", "DevBuild_Two": "forces OpenLevel path", "DevBuild_F": "sets r.SetRes 1920x1080f"}` | LV_Sandbox_MainGame | normal startup LoadAsset @216 + OpenLevelBySoftObjectPtr @379; dev keys One/Two/F gated by DevelopmentBuild |

## Questions Q1–Q8

### Q1 — resolved

**Question:** How does native BCS_MainGameSubsystem::StartGamePhase grant/activate GA_MainGameState_Start on the director ASC, and what exact conditions start the first turn?

**Answer:** Native StartGamePhase does NOT directly grant GA_MainGameState_Start. Base 0x144dd6b90 early-outs if [this+0x58]!=0, sets +0x58=1, calls EndGamePhase (vtable+0x2f8) on peer subsystems, then broadcasts OnStartGamePhase (delegate at +0x38, 0x142302eb0) and returns true. MainGame override 0x144df8240 performs extensive state reset/init, then calls base 0x144dd6b90 at 0x144df8b07. BP_Drinker_Player binds OnStartGamePhase in ReceiveBeginPlay and its handler grants/activates GA_MainGameState_Start_C on the BCS_MainGameSubsystem ASC via K2_GiveAbilityAndActivateOnce with Level=Conv_BoolToInt(FinishedOpening) (0 first run, 1 after FinishedOpening=true) and InputID=-1. Entry conditions: StartGamePhase called from LV_Sandbox_MainGame fall-through (From not NewGame/Continue), BP_PlayerController_MainGame @45/@2409, or StartMainGame 0x144df81f0 (normal tail-call override; EventScene path tail-calls base 0x144dd6b90).

**Evidence:**
- 0x144dd6b90 disassembly (base): +0x58 guard/set, peer EndGamePhase loop, multicast 0x142302eb0 at +0x38
- 0x144dd6b60 EndGamePhase: +0x58 clear + +0x48 broadcast
- 0x144df8240 disassembly: guards [0x58],[0x5d0],0x141504aa0(this+0x5c8)[0x110]==4; base call at 0x144df8b07
- BP_Drinker_Player probe: ReceiveBeginPlay binds OnStartGamePhase; handler @1209 K2_GiveAbilityAndActivateOnce(GA_MainGameState_Start_C, Level=FinishedOpening)
- Kismet cites: BP_Drinker_Player.uasset \| ExecuteUbergraph_BP_Drinker_Player \| @40 \| Delegate=EX_LocalVariable(Variable={New:{Path:[K2Node_CreateDelegate_OutputDelegate] ResolvedOwner:Function'/Game/Bacchus/Gameplay/Character/Player/BP_Drinker_Player.BP_Drinker_Player_C:ExecuteUbergraph_BP_Drinker_Player'}}) FunctionName=OnStartGamePhase_Event ObjectTerm=EX_Self() ; BP_Drinker_Player.uasset \| ExecuteUbergraph_BP_Drinker_Player \| @1209 \| Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[EX_LocalVariable(Variable={New:{Path:[K2Node_ClassDynamicCast_AsBCS_Main_Game_State_Ability] ResolvedOwner:Function'/Game/Bacchus/Gameplay/Character/Player/BP_Drinker_Player.BP_Drinker_Player_C:ExecuteUbergraph_BP_Drinker_Player'}}), EX_LocalVariable(Variable={

**Native refs:** `0x144dd6b90`, `0x144dd6b60`, `0x144df8240`, `vtable 0x7905520 +0x2f0/+0x2f8`, `vtable 0x790b678 +0x2f0`

**Residual unknown:** Generic ASC K2_GiveAbilityAndActivateOnce and 0x1424009c0/0x14487b540 helper symbol names not resolved; not required for the transition.

### Q2 — resolved

**Question:** What triggers activation of Ending / Ending_01 / Ending_02 (Ending ID selection), and what behavior does Ending_02 inherit (package is CDO-only)?

**Answer:** Blueprint ending states GA_MainGameState_Ending / Ending_01 (EndingID=1, 敗北) / Ending_02 (EndingID=2, 通常勝利) have zero external references across 3672 packages; shipping exe contains no "GA_MainGameState_" strings. The shipped ending flow is event-script driven: CS_Battle_GameOver (ID1), CS_EVENT_100_00 (ID2), CS_EVENT_END02_00 (3), END03 (4), END05 (5), END06 (6), END07_01 (7), END08 (8), END09 (9), END10 (10), CHALLENGE_100 (11) call BCS_ChobiCommand_AchieveEnding(EndingID) + ShowEnding(Image/Heading/Voice/Name/FadeSeconds) + HideEnding. Caveat: CS_EVENT_END02_00 defines AchieveEnding(EndingID=3) at export 0 but exports 0/34/61 are not in its decoded execution-order chain (33 commands); all other ending scripts have AchieveEnding in execution order (see event_script_digest.not_in_execution_order_native_exports). Native 0x144e051a0 AchieveEnding(app, EndingID) persists/dedup-appends EndingID to progress array [progress+0x168] and broadcasts ending delegates (+0xb0 bool, +0xd0 int) and calls 0x14211c740(this+0xe0, EndingID). ShowEnding 0x144d86610 / HideEnding 0x144d7f010 are the native UI helpers invoked by the script commands. Therefore T29 (transition to Blueprint Ending states) is an explicit blocker/unreachable in the observed shipped flow.

**Evidence:**
- 0x144e051a0 disassembly (guard edx==0; subsystem 0x144e09c70; [0x3d8] resolve; dedup append at [0x3d8]+0x168; broadcasts +0xb0/+0xd0; 0x14211c740(+0xe0, EndingID))
- 0x144d86610 ShowEnding, 0x144d7f010 HideEnding disassemblies
- event_scripts_decoded.json ending script table (EVENT_DIGEST entries)
- b16 state_probe --scan-refs over 3672 packages (evidence_sources b16_scan_refs_states / b16_scan_refs_entry_states): 0 external Blueprint refs to Ending/_01/_02

**Native refs:** `0x144e051a0`, `0x144d86610`, `0x144d7f010`

**Residual unknown:** BLOCKER T29: trigger for the legacy Blueprint GA_MainGameState_Ending* assets remains unobserved; evidence indicates they are superseded by script+ShowEnding flow. Widget construction inside helper 0x144484390 not fully symbolized.

### Q3 — partially resolved (SelectedGlassBoth + BustBoth resume resolved; external entry callers open)

**Question:** What is the exact branch/order between SelectedGlassBoth -> Cheer (K[103]) and SelectedGlassBoth -> DrawCard (K[27]), and which state enters CoinFlip, CustomDeck, 1stCheers, ReduceAlcohol; what resumes the loop after BustBoth (CS_Battle_Draw)?

**Answer:** SelectedGlassBoth: K2_ActivateAbility 3208 -> 0.2s -> K[103]@2961 GiveAbilityAndActivateOnceWithEventData(Cheer_C) UNCONDITIONALLY -> 0.1s; OnFinish_C85D@2335 WaitAbilityEnd(Cheer) -> @219 WaitGameplayEvent(Turn.End); OnEnded_F91@3218 -> After Cheer@2315 loops displaced glasses with CurveFloat_GlassMoveToCenter -> ToEnd@3031 -> OpenToPlayer(false) -> K[26]@536 SendGameplayEventToAll(Turn.End) -> K[27]@729 TransitionToNextState(DrawCard). So Cheer always precedes DrawCard; DrawCard only after Cheer ends + glass return + Turn.End. BustBoth: K[4]@127 RunScriptAsync(CS_Battle_Draw) -> K[1]@10 EndAbility; CS_Battle_Draw execution order includes BCS_ChobiCommand_RestartMainGame_1 (export 18). Command 0x144d735c0 resolves subsystem and calls RestartMainGame 0x144df5ed0: if [this+0x58]!=0 and [0x458]==0 -> set [0x459]=1 -> EndGamePhase (vtable+0x2f8) -> reset two actor slots [0xb0]/[0xb8] ([inner+0x120]=0; 0x144dab010(inner,0,0)) -> clear [0x458] -> StartGamePhase (vtable+0x2f0 -> 0x144df8240) -> restore [0x459]=0. That restarts the main-game loop at GA_MainGameState_Start. External callers activating CoinFlip / CustomDeck / 1stCheers / ReduceAlcohol: explicit blocker after static scans and full-probe checks; NextStateAbilityClass CDO links existing in those assets prove expected predecessors where present, but no call site was observed.

**Evidence:**
- SelectedGlassBoth Kismet: K2_ActivateAbility 3208, OnFinish_1A2F @3213, K[103]@2961, OnFinish_C85D@2335, @219, OnEnded_F91@3218, After Cheer@2315, ToEnd@3031, K[26]@536, K[27]@729
- BustBoth Kismet K[4]@127 + K[1]@10
- CS_Battle_Draw export 18 BCS_ChobiCommand_RestartMainGame_1 (execution order position 19)
- 0x144df5ed0 RestartMainGame disassembly + 0x144d735c0 command wrapper
- Kismet cites: GA_MainGameState_SelectedGlassBoth.uasset \| ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth \| @2961 \| Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectedGlassBoth.GA_MainGameState_SelectedGlassBoth_C:ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth'}}), EX_O ; GA_MainGameState_SelectedGlassBoth.uasset \| ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth \| @219 \| Assignment=EX_CallMath(Parameters=[EX_Self(), EX_StructConst(Properties=[EX_NameConst(Value=Bacchus.Event.Turn.End)] Struct=Class'/Script/GameplayTags.GameplayTag' StructSize=12), EX_NoObject(), EX_True(), EX_True()] StackNode=Class'/Script/GameplayAbilities.AbilityTask_WaitGameplayEvent:WaitGameplayEvent') Variable=EX_LocalVari ; GA_MainGameState_SelectedGlassBoth.uasset \| ExecuteUbergraph_GA_MainGameState_SelectedGlassBoth \| @729 \| Parameters=[] StackNode=Class'/Script/Bacchus.BCS_MainGameStateAbility:TransitionToNextState'

**Native refs:** `0x144df5ed0`, `0x144d735c0`, `0x144df81f0`, `0x144e03940`

**Residual unknown:** BLOCKER Q3 (non-SelectedGlassBoth entries): no static caller found for CoinFlip/CustomDeck/1stCheers/ReduceAlcohol ability activation. Next probe: scan all 3672 packages for these class references through cooked import tables and/or instrument runtime activation in a live WARP capture.

### Q4 — resolved

**Question:** What value is compared with GetLP in BustPlayer (assumed 0) and how do the Bust-entry branch (GameOver vs SearchModeSubsystem:Start), K2_ActivateAbility (CS_EVENT_020_00), and the Turn.End -> ChoiseSkillItem block relate in time?

**Answer:** Both LP tests are explicitly EqualEqual_IntInt(GetLP, 0): K[45]@943 in BustPlayer K2_ActivateAbility and K[141]@3784 in the Bust entry. LP==0 path (K2): RunScriptAsync(CS_EVENT_020_00) @1089 -> OnCompleted/OnAborted -> GiveAbilityAndActivateOnce(GameOver_C) @100 + EndAbility. LP!=0 path (K2): RunScriptAsync(CS_Battle_Lose, Ints{RemainLife:LP}) @1615 -> OnStarted shows WB_CoinFlip_C and binds OnPressed -> Result builds WB_CoinFlipResult_C with CoinFlip Result=RandomBool and waits 2s; OnFinish_37D1 false -> Bust (LP check -> GameOver if 0 else SearchMode Start(false,false) -> EndAbility); OnFinish_37D1 true -> Shuffle(false) + restart all glasses -> SendGameplayEventToAll(Turn.End) @2857 -> GiveAbilityAndActivateOnce(ChoiseSkillItem_C) @3070 -> EndAbility. Native BCS_SearchModeSubsystem::Start 0x144e200f0 decoded entry guards: returns if [this+0x1f1]!=0 or arg2(r8b)!=0; sets [this+0x1f0]=0; resolves 0x144e1a2a0; mirrors arg2 into [sys+0x41c] and [this+0xc8]; registers "OnUpdateAlcohol" delegate etc.

**Evidence:**
- BustPlayer K[45]@943, K[141]@3784 EqualEqual_IntInt(GetLP,0); @1089 RunScriptAsync(CS_EVENT_020_00); @100 GameOver_C; @3837 GetWorldSubsystem; @3867 Start(false,false); @3901 Jump 1988 -> EndAbility
- OnFinish_37D1 @4114 -> @3921 CoinFlip Result; @3965 Shuffle(false); @2504 glass Restart loop; @2857 Turn.End; @3070 ChoiseSkillItem_C; @3260 EndAbility
- 0x144e200f0 SearchMode::Start disassembly
- Kismet cites: GA_MainGameState_BustPlayer.uasset \| ExecuteUbergraph_GA_MainGameState_BustPlayer \| @893 \| Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_PlayerProgressSubsystem:GetLP') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetGameInstanceSubsystem_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer. ; GA_MainGameState_BustPlayer.uasset \| ExecuteUbergraph_GA_MainGameState_BustPlayer \| @1089 \| Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=CBS_ScriptAsset'/Game/Bacchus/EventScript/Event/EVENT_020/CS_EVENT_020_00.CS_EVENT_020_00'), EX_Self(), EX_NoObject(), EX_LocalVariable(Variable={New:{Path:[Temp_struct_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPl ; GA_MainGameState_BustPlayer.uasset \| ExecuteUbergraph_GA_MainGameState_BustPlayer \| @3837 \| Assignment=EX_CallMath(Parameters=[EX_Self(), EX_ObjectConst(Value=Class'/Script/Bacchus.BCS_SearchModeSubsystem')] StackNode=Class'/Script/Engine.SubsystemBlueprintLibrary:GetWorldSubsystem') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetWorldSubsystem_ReturnValue_2] ResolvedOwner:Function'/Game/Bacchus/Gameplay/Ma ; GA_MainGameState_BustPlayer.uasset \| ExecuteUbergraph_GA_MainGameState_BustPlayer \| @3867 \| ContextExpression=EX_FinalFunction(Parameters=[EX_False(), EX_False()] StackNode=Class'/Script/Bacchus.BCS_SearchModeSubsystem:Start') ObjectExpression=EX_LocalVariable(Variable={New:{Path:[CallFunc_GetWorldSubsystem_ReturnValue_2] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustPlayer.GA_MainGa

**Native refs:** `0x144e200f0`, `0x144e03940`

**Residual unknown:** Standalone "Start CoinFlip" function entry (3275/2251) has no external caller found; native command wrapper for BCS_ChobiCommand_StartSearchMode not disassembled (next probe).

### Q5 — resolved

**Question:** Which class does SelectGlassBartender activate at K[53] and CoinFlip at K[11] via Temp_class_Variable, and under what conditions?

**Answer:** SelectGlassBartender K[53] @1722: K[47..55] sets Temp_class_Variable = SelectedGlassBoth_C; calls subsystem GlassPlacementHandler:IsSelectedByPlayerAndBartender() into Temp_bool_Variable; sets Temp_class_Variable_1 = SelectGlassPlayer_C; K[53] EX_SwitchValue @1722 selects false -> SelectGlassPlayer_C, true -> SelectedGlassBoth_C; grants the chosen class via GiveAbilityAndActivateOnceWithEventData and EndAbility. Whole SelectGlassBartender predicate: Twice.Fam present -> sends Glass.Selected.Fam and re-grants GA_Fam_SelectGlass_C (loop); else if Skip.Player present -> unconditional SelectedGlassBoth_C (K[56..58], EndAbility); else switch IsSelectedByPlayerAndBartender: true -> SelectedGlassBoth_C, false -> SelectGlassPlayer_C. CoinFlip K[11] @188: RandResult >= 4 (GreaterEqual @135/@169; RandResult 1..6, or forced 6 when FixResult.Front) -> true SelectGlassPlayer_C, false SelectGlassBartender_C. Both dynamic targets are now resolved.

**Evidence:**
- SelectGlassBartender K[36..55]: @1076 GA_Fam_SelectGlass_C; @711 Glass.Selected.Fam; @1722 SwitchValue; K[57]@1995 SelectedGlassBoth_C
- CoinFlip @77 Temp_class_Variable=SelectGlassBartender_C; @96 Temp_class_Variable_1=SelectGlassPlayer_C; @135/@169 GreaterEqual(RandResult,4); @188 SwitchValue; @422 EndAbility
- Kismet cites: GA_MainGameState_SelectGlassBartender.uasset \| ExecuteUbergraph_GA_MainGameState_SelectGlassBartender \| @1722 \| Assignment=EX_CallMath(Parameters=[EX_LocalVariable(Variable={New:{Path:[CallFunc_GetAbilitySystemComponentFromActorInfo_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassBartender.GA_MainGameState_SelectGlassBartender_C:ExecuteUbergraph_GA_MainGameState_SelectGlassBartender'}} ; GA_MainGameState_SelectGlassBartender.uasset \| ExecuteUbergraph_GA_MainGameState_SelectGlassBartender \| @1684 \| Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassPlayer.GA_MainGameState_SelectGlassPlayer_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable_1] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassBar ; GA_MainGameState_SelectGlassBartender.uasset \| ExecuteUbergraph_GA_MainGameState_SelectGlassBartender \| @1571 \| Assignment=EX_ObjectConst(Value=BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectedGlassBoth.GA_MainGameState_SelectedGlassBoth_C') Variable=EX_LocalVariable(Variable={New:{Path:[Temp_class_Variable] ResolvedOwner:Function'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_SelectGlassBarte ; GA_MainGameState_SelectGlassBartender.uasset \| ExecuteUbergraph_GA_MainGameState_SelectGlassBartender \| @1620 \| Assignment=EX_Context(ContextExpression=EX_FinalFunction(Parameters=[] StackNode=Class'/Script/Bacchus.BCS_GlassPlacementHandler:IsSelectedByPlayerAndBartender') ObjectExpression=EX_Context(ContextExpression=EX_InstanceVariable(Variable={New:{Path:[GlassPlacementHandler] ResolvedOwner:Class'/Script/Bacchus.BCS_MainGameSubsystem'

**Native refs:** `0x144e03940 (shared base)`

**Residual unknown:** None.

### Q6 — resolved

**Question:** What is the full WB_GameMenu quit-to-title flow and where is localization key SYS_05BTN_END_000 defined?

**Answer:** Localization: SYS_05BTN_END_000 is defined in analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json (ja タイトル, en "Title Screen"); it is used by WB_GameOver K[97] and is distinct from WB_GameMenu TitleButton text SYS_05BTN_MNU_012 (タイトル / Title Screen). WB_GameMenu is a native-parented widget (native class BCS_GameMenuWidget, ctor 0x144e5e450, vtable 0x147903f68; layout 76 widgets: TrickListButton/SettingButton/TitleButton/QuitButton/BackButton). Native binding (+0x340 handler 0x144e60760) binds +0x610 TrickListButton -> 0x144e60d70 OpenTrickList, +0x618 SettingButton -> 0x144e60ce0, +0x620 TitleButton -> 0x144e617d0, +0x628 QuitButton -> 0x144e617b0, +0x630 BackButton -> 0x144e5fc80. TitleButton calls OpenConfirmDialog(this, mode=1, &this[0x698] ConfirmTitleMessage); QuitButton calls OpenConfirmDialog(this, mode=2, &this[0x6a8] ConfirmQuitMessage). OpenConfirmDialog 0x144e60b70 returns if [0x6ca] out-anim or [0x6c9] in-progress; creates ConfirmDialogClass [0x650] widget, sets [0x6c8]=mode, sets message (0x144e7b100), binds dialog result delegate -> 0x144e60190, adds to screen Z=120. On confirm, 0x144e60190 allocates a deferred callback (weak this + mode) and schedules 0x144e5e7e0. Deferred execute: mode==2 (Quit): optional quit-prep via [0x658]/[0x660] (create transition widget Z=3, 0x144e3bee0/0x144dbdc30/0x144dbc940 "Q"), common close vcall [vtable+0x5c8](this,1,0), then 0x142978a40(player,0,0) builds "quit"/"quit background"/"quit force" console command and execs it. mode==1 (Title): resolves level name from 0x144cec630(0)->[0x118] FString, appends "From=Menu?" option when present, calls 0x142892ed0(player,&opts,1,options) level-travel helper (same "From=Menu?" convention used by WB_GameOver Title). BackButton 0x144e5fc80 plays exit animation [0x568] and calls close vtable+0x5c8 when finished (0x144e60320). QuitScript CDO property = CS_Menu_Exit (presentation script: BGM volume, SE me007, FadeOut, random SYS_EXIT_000/010/020 dialogue, Wait 1.25); its direct call site in native ExecuteUbergraph was not found, so the observed property is documented as data with unknown trigger.

**Evidence:**
- 0x144e5e450 ctor; 0x144e60760 bindings; 0x144e60d70/0x144e60ce0/0x144e617d0/0x144e617b0/0x144e5fc80 handlers; 0x144e60b70 OpenConfirmDialog; 0x144e60190 callback; 0x144e5e7e0 deferred executor; 0x144e60320; 0x144e604a0; 0x144e606a0
- strings 0x147938b48 "From=Menu?", 0x142978a40 -> "quit variants", 0x14793ce00 etc.
- WB_GameMenu.json layout + widget texts SYS_05BTN_MNU_010..014; DA_LocalizeTextData_UI.json SYS_05BTN_END_000 + SYS_05BTN_MNU_012
- CS_Menu_Exit decoded command list (EVENT_DIGEST Menu/CS_Menu_Exit)

**Native refs:** `0x144e5e450`, `0x144e60760`, `0x144e60b70`, `0x144e60190`, `0x144e5e7e0`, `0x142892ed0`, `0x142978a40`

**Residual unknown:** Exact symbols of engine helpers 0x144cec630 (level-name provider), 0x142892ed0 (travel helper), 0x142978a40 (console exec) and the direct native call site for QuitScript CS_Menu_Exit are not recovered; behaviors inferred from observed callee strings/arguments and documented.

### Q7 — resolved

**Question:** Under what condition does Boot.umap call LoadAsset(LV_Sandbox_MainGame) + OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, "") (InpActEvt_AnyKey/F/One/Two)?

**Answer:** Boot.umap normal startup always executes LoadAsset("/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame") @216 and OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "") @379 (guarded only by the one-shot Temp_bool_IsClosed flag @353/@472). The InpActEvt_* functions are developer shortcuts: InpActEvt_One @1624 requires DevelopmentBuild() (PopExecutionFlowIfNot -> Jump 877); InpActEvt_Two @1659 requires DevelopmentBuild() and pushes continuation 353 so the OpenLevel path runs; InpActEvt_F @1694 requires DevelopmentBuild() and calls ExecuteConsoleCommand("r.SetRes 1920x1080f") @1285; InpActEvt_AnyKey @1784 jumps to 954. Default__Boot_C IsDevel=true. So the load+open-level calls are not conditional on the keys; the keys are dev-gated helpers (One: boot-flow gate, Two: force level open, F: set 1920x1080f resolution).

**Evidence:**
- Boot.umap InpActEvt_AnyKey @1784->954; One @1624->877 (DevelopmentBuild gate); Two @1659->1319 (DevelopmentBuild gate; pushes 353); F @1694->1285 (DevelopmentBuild gate; r.SetRes 1920x1080f)
- Boot.umap K[12]@216 LoadAsset(LV_Sandbox_MainGame); K[17]@379 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame,true,""); Temp_bool_IsClosed guard @353/@368/@472
- Default__Boot_C IsDevel=true
- Kismet cites: Boot.umap \| ExecuteUbergraph_Boot \| @216 \| Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame")), EX_LocalVariable(Variable={New:{Path:[K2Node_CreateDelegate_OutputDelegate_2] ResolvedOwner:Function'/Game/Bacchus/Maps/Boot.Boot_C:ExecuteUbergraph_Boot'}}), EX_StructConst(Proper ; Boot.umap \| ExecuteUbergraph_Boot \| @379 \| Parameters=[EX_Self(), EX_SoftObjectConst(Value=EX_StringConst(Value="/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame")), EX_True(), EX_StringConst(Value="")] StackNode=Class'/Script/Engine.GameplayStatics:OpenLevelBySoftObjectPtr' ; Boot.umap \| ExecuteUbergraph_Boot \| @1624 \| Assignment=EX_CallMath(Parameters=[] StackNode=Class'/Script/LowEntryExtendedStandardLibrary.LowEntryExtendedStandardLibrary:DevelopmentBuild') Variable=EX_LocalVariable(Variable={New:{Path:[CallFunc_DevelopmentBuild_ReturnValue] ResolvedOwner:Function'/Game/Bacchus/Maps/Boot.Boot_C:ExecuteUbergraph_Boot'}}) ; Boot.umap \| ExecuteUbergraph_Boot \| @1285 \| Parameters=[EX_Self(), EX_StringConst(Value="r.SetRes 1920x1080f"), EX_NoObject()] StackNode=Class'/Script/Engine.KismetSystemLibrary:ExecuteConsoleCommand'

**Native refs:** `Boot.umap cooked Kismet (no native body)`

**Residual unknown:** None.

### Q8 — resolved (native handlers + script command digest)

**Question:** What are the in-script effects of the CS_* event scripts (CS_Battle_*, CS_EVENT_*, CS_Search_Continue, CS_Title_*) on state properties/UI?

**Answer:** All target scripts were decoded into ordered command sequences (EVENT_DIGEST: %d scripts, %d commands total) and cross-referenced with native handlers: (1) StartMainGame (CS_EVENT_000_01) -> CmdStartMainGame 0x144d74a90 -> StartMainGame 0x144df81f0: EventScene=true path registers OnCoinChangedForTrickCondition (0x144df2400) + setup (0x144df8000) + base StartGamePhase 0x144dd6b90; default path tail-calls MainGame override StartGamePhase 0x144df8240 -> base broadcast -> BP_Drinker_Player grants Start. (2) StartSearchMode commands (CS_Battle_Win three variants, CS_Battle_Lose Win=False, EVENT_000_00 EventScene=True) -> BCS_SearchModeSubsystem::Start 0x144e200f0 entry guards/init decoded. (3) RestartMainGame (CS_Battle_Draw export 18) -> CmdRestartMainGame 0x144d735c0 -> RestartMainGame 0x144df5ed0 (EndGamePhase -> reset slots -> StartGamePhase). (4) AchieveEnding/ShowEnding/HideEnding (CS_Battle_GameOver ID1, CS_EVENT_100_00 ID2, END02..END10 IDs 3..10, CHALLENGE_100 ID11; note CS_EVENT_END02_00 exports 0/34/61 carry ID3 but are outside its decoded execution-order chain) -> 0x144e051a0 persists ending ID 1..11 (dedup array), 0x144d86610 displays ending presentation, 0x144d7f010 hides it. (5) Battle presentation scripts (Start/Draw/Lose/Win/GameOver/Pose/Cheers/Judge/Glass) and Title/Menu/Search scripts are presentation-only command lists (BGM/SE/Fade/Dialogue/Wait/FamAnim/UI) plus the native flow calls listed; CS_Title_* mirror CS_Menu_Exit structure; CS_Search_Continue plays continue dialogue; CS_Battle_Pose is run by WB_GameMenu ExecuteUbergraph K[2].

**Evidence:**
- event_scripts_decoded.json sha256 4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c (126 assets, 6547 exports); EVENT_DIGEST in this dossier
- 0x144df81f0 StartMainGame, 0x144d74a90 CmdStartMainGame, 0x144df2400, 0x144df8000
- 0x144df5ed0 RestartMainGame, 0x144d735c0 CmdRestartMainGame
- 0x144e200f0 SearchMode::Start
- 0x144e051a0 AchieveEnding, 0x144d86610 ShowEnding, 0x144d7f010 HideEnding

**Native refs:** `0x144df81f0`, `0x144df5ed0`, `0x144d735c0`, `0x144d74a90`, `0x144e200f0`, `0x144e051a0`, `0x144d86610`, `0x144d7f010`

**Residual unknown:** Native command wrappers for BCS_ChobiCommand_ShowEnding/HideEnding/AchieveEnding and BCS_ChobiCommand_StartSearchMode were not disassembled (only the underlying subsystem/native handlers); UI internals of ShowEnding helper 0x144484390 partially unresolved. Script presentation internals (sound asset paths etc.) are summarized from decoded properties.

## Event script command digest (Q8)

Complete per-script command lists are stored in `analysis/rev/bar_state_machine_functions.json#event_script_digest`.

| Script | Commands | Key commands |
|---|---|---|
| Battle/CS_Battle_Start | 9 |  |
| Battle/CS_Battle_Draw | 27 | CBS_Command_Switch_1(Cases=[{"package_index": 29, "name": "CBS_Command_Case_0"}, {"package_); BP_ChobiCommand_AddCoinBattleWin_C_1; CBS_Command_Random_1(Candidates=[{"package_index": 59, "name": "CBS_Command_Weight_0"}, {"p); BCS_ChobiCommand_RestartMainGame_1 |
| Battle/CS_Battle_Lose | 14 | CBS_Command_Switch_1(Cases=[{"package_index": 29, "name": "CBS_Command_Case_0"}, {"package_); BCS_ChobiCommand_StartSearchMode_1(Win=False) |
| Battle/CS_Battle_Win | 62 | CBS_Command_Switch_3(Cases=[{"package_index": 137, "name": "CBS_Command_Case_0"}, {"package); CBS_Command_RunScript_0(Script={Path=/Game/Bacchus/EventScript/Event/EVENT_GoddessFragment/CS_); CBS_Command_Switch_5(Cases=[{"package_index": 141, "name": "CBS_Command_Case_0"}, {"package); BP_ChobiCommand_AddCoinBattleWin_C_1; CBS_Command_Switch_6(Cases=[{"package_index": 143, "name": "CBS_Command_Case_0"}, {"package) ... |
| Battle/CS_Battle_GameOver | 7 | BCS_ChobiCommand_AchieveEnding_0(EndingID=1); BCS_ChobiCommand_ShowEnding_0(Image={Path=/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_000.T_ENDIN); BCS_ChobiCommand_HideEnding_0(FadeSeconds=0.3; KeepBackSeconds=0.2) |
| Battle/CS_Battle_Pose | 3 | CBS_Command_Random_1(Candidates=[{"package_index": 11, "name": "CBS_Command_Weight_0"}, {"p) |
| Battle/CS_Battle_Cheers | 1 | CBS_Command_Switch_1(Cases=[{"package_index": 23, "name": "CBS_Command_Case_0"}, {"package_) |
| Battle/CS_Battle_Judge_Start | 1 |  |
| Battle/CS_Battle_Glass_Wait_Select | 6 |  |
| Battle/CS_Battle_Glass_Selected | 3 |  |
| Event/EVENT_000/CS_EVENT_000_00 | 42 | BCS_ChobiCommand_StartSearchMode_3(EventScene=True); BCS_ChobiCommand_WarpPlayer_3(Point=OP_EnterBar); BCS_ChobiCommand_ChangeComicImage_9(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_000/T_EVENT_000_020.); CBS_Command_RunScript_18(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOut.CS_Comi); BCS_ChobiCommand_ChangeComicImage_10(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_000/T_EVENT_000_040.) ... |
| Event/EVENT_000/CS_EVENT_000_01 | 97 | BCS_ChobiCommand_StartMainGame_0(EventScene=True); CBS_Command_RunScript_0(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_Enter.CS_Comic_E); BCS_ChobiCommand_ChangeComicImage_0(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_000/T_EVENT_000_080.); CBS_Command_RunScript_1(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic); CBS_Command_RunScript_2(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOutToMovie.) ... |
| Event/EVENT_020/CS_EVENT_020_00 | 40 | CBS_Command_RunScript_0(Script={Path=/Game/Bacchus/EventScript/Event/EVENT_020/CS_EVENT_020_Vo); CBS_Command_RunScript_9(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOut.CS_Comi); BCS_ChobiCommand_ChangeComicImage_0(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_020/T_EVENT_020_010.); CBS_Command_RunScript_10(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic); CBS_Command_RunScript_11(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOut.CS_Comi) ... |
| Event/EVENT_100/CS_EVENT_100_00 | 24 | BCS_ChobiCommand_ChangeComicImage_0(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_090/T_EVENT_040_050.); CBS_Command_RunScript_0(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic); CBS_Command_RunScript_1(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_Exit.CS_Comic_Ex); BCS_ChobiCommand_AchieveEnding_0(EndingID=2); BCS_ChobiCommand_ShowEnding_0(Image={Path=/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_010.T_ENDIN) ... |
| Event/EVENT_END02/CS_EVENT_END02_00 | 23 | CBS_Command_RunScript_6(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_Enter.CS_Comic_E); BCS_ChobiCommand_ChangeComicImage_3(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_END02/T_EVENT_010_05); CBS_Command_RunScript_7(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic); CBS_Command_RunScript_8(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOut.CS_Comi); BCS_ChobiCommand_ChangeComicImage_4(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_END02/T_EVENT_030_00) ... |
| Event/EVENT_END03/CS_EVENT_END03_00 | 50 | CBS_Command_RunScript_0(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOut.CS_Comi); BCS_ChobiCommand_ChangeComicImage_0(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_END02/T_EVENT_030_02); CBS_Command_RunScript_1(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic); CBS_Command_RunScript_2(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic); CBS_Command_RunScript_3(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_MovieToMovie.CS_) ... |
| Event/EVENT_END05/CS_EVENT_END05_00 | 23 | BCS_ChobiCommand_AchieveEnding_1(EndingID=5); BCS_ChobiCommand_ShowEnding_1(Image={Path=/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_040.T_ENDIN); BCS_ChobiCommand_HideEnding_1(FadeSeconds=0.3; KeepBackSeconds=0.7) |
| Event/EVENT_END06/CS_EVENT_END06_00 | 37 | CBS_Command_RunScript_0(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_Enter.CS_Comic_E); CBS_Command_RunScript_3(Script={Path=/Game/Bacchus/EventScript/Event/EVENT_020/CS_EVENT_020_Vo); CBS_Command_RunScript_4(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_Exit.CS_Comic_Ex); BCS_ChobiCommand_AchieveEnding_0(EndingID=6); BCS_ChobiCommand_ShowEnding_0(Image={Path=/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_050.T_ENDIN) ... |
| Event/EVENT_END07/CS_EVENT_END07_01 | 57 | CBS_Command_RunScript_1(Script={Path=/Game/Bacchus/EventScript/Event/EVENT_020/CS_EVENT_020_Vo); CBS_Command_RunScript_2(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOutToMovie.); BCS_ChobiCommand_ChangeComicImage_0(Image={Path=/Game/Bacchus/Art/UI/Comic/MT_Comic_Movie.MT_Comic_Movie};); CBS_Command_RunScript_3(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic); BCS_ChobiCommand_AchieveEnding_1(EndingID=7) ... |
| Event/EVENT_END08/CS_EVENT_END08_00 | 55 | BCS_ChobiCommand_ChangeComicImage_2(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_020/T_EVENT_020_010.); CBS_Command_RunScript_4(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic); CBS_Command_RunScript_5(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOut.CS_Comi); BCS_ChobiCommand_ChangeComicImage_3(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_020/T_EVENT_020_020.); CBS_Command_RunScript_6(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic) ... |
| Event/EVENT_END09/CS_EVENT_END09_00 | 59 | BCS_ChobiCommand_ChangeComicImage_10(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_END09/T_EVENT_050_03); CBS_Command_RunScript_14(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOut.CS_Comi); BCS_ChobiCommand_ChangeComicImage_11(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_END09/T_EVENT_050_04); CBS_Command_RunScript_15(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic); CBS_Command_RunScript_16(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOut.CS_Comi) ... |
| Event/EVENT_END10/CS_EVENT_END10_00 | 71 | BCS_ChobiCommand_ChangeComicImage_0(Image={Path=/Engine/EngineResources/Black.Black}; FullMode=True); BCS_ChobiCommand_ChangeComicImage_1(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_END10/T_EVENT_060_02); CBS_Command_RunScript_0(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageIn.CS_Comic); CBS_Command_RunScript_1(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_ImageOut.CS_Comi); BCS_ChobiCommand_ChangeComicImage_2(Image={Path=/Game/Bacchus/EventScript/Event/EVENT_END10/T_EVENT_060_01) ... |
| Event/EVENT_CHALLENGE_100/CS_EVENT_CHALLENGE_100_00 | 45 | BCS_ChobiCommand_AchieveEnding_2(EndingID=11); BCS_ChobiCommand_ShowEnding_2(Image={Path=/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_100.T_ENDIN); BCS_ChobiCommand_HideEnding_2(FadeSeconds=0.3; KeepBackSeconds=1); BCS_ChobiCommand_ChangeComicImage_2(Image={Path=/Engine/EngineResources/Black.Black}; FullMode=True); CBS_Command_RunScript_2(Script={Path=/Game/Bacchus/EventScript/Comic/CS_Comic_Exit.CS_Comic_Ex) |
| Menu/CS_Menu_Exit | 5 | CBS_Command_Random_0(Candidates=[{"package_index": 14, "name": "CBS_Command_Weight_0"}, {"p) |
| Search/CS_Search_Continue | 1 |  |
| Title/CS_Title_NewGame | 1 |  |
| Title/CS_Title_Continue | 3 | CBS_Command_Random_0(Candidates=[{"package_index": 9, "name": "CBS_Command_Weight_0"}, {"pa) |
| Title/CS_Title_Exit | 5 | CBS_Command_Random_1(Candidates=[{"package_index": 11, "name": "CBS_Command_Weight_0"}, {"p) |
| Title/CS_Title_Settings | 3 | CBS_Command_Random_1(Candidates=[{"package_index": 9, "name": "CBS_Command_Weight_0"}, {"pa) |

## Blockers

### B-Q3-EXTERNAL-CALLERS (from Q3)

No static caller found that activates GA_MainGameState_CoinFlip / CustomDeck / 1stCheers / ReduceAlcohol abilities; existing CDO NextStateAbilityClass links and given assets are confirmed but predecessor call sites are not present in the 41-asset fresh probe or 3672-package reference scans.

- Evidence: scan_refs_states.json, scan_refs_b16.json; fresh probe 41 packages: classes exist, no GiveAbility call targeting these 4 outside their own packages
- Next probe: Scan all 3672 packages imports/import tables for the 4 class paths (beyond string/NameMap scans), then instrument live WARP capture for GiveAbility/TransitionToNextState while walking the loop; or disassemble 0x144d38f20 resolver to see whether NextStateAbilityClass links come from CDO or runtime table.

### B-T29-BLUEPRINT-ENDING-TRIGGER (from T29/Q2)

GA_MainGameState_Ending / Ending_01 / Ending_02 have zero external references across 3672 packages and no GA_MainGameState_ string in exe; shipped endings are event-script + native AchieveEnding/ShowEnding. Trigger for Blueprint ending states remains unobserved.

- Evidence: 0x144e051a0 AchieveEnding; 0x144d86610 ShowEnding; 0x144d7f010 HideEnding; EVENT_DIGEST ending scripts IDs 1..11
- Next probe: Runtime set breakpoint/log on 0x144e051a0 and on BP Ending abilities during normal gameover/clear; if never hit, formally classify Blueprint Ending states as dead assets in shipped build.

### B-UFS-STARTSEARCHMODE-COMMAND (from Q4/Q8)

Native UFunction wrapper for BCS_ChobiCommand_StartSearchMode was not disassembled; underlying BCS_SearchModeSubsystem::Start 0x144e200f0 and all Blueprint Start() call-site argument pairs were decoded.

- Evidence: event_scripts_decoded.json CS_Battle_Lose/Win, EVENT_000_00 StartSearchMode commands; 0x144e200f0 disassembly
- Next probe: Locate BCS_ChobiCommand_StartSearchMode UFunction registration/exec thunk in exe (native classes table) and disassemble its exec to confirm Win/EventScene -> Start(arg1,arg2) mapping.

### B-HELPER-SYMBOLS (from Q6/Q8)

Engine helper symbols 0x144cec630, 0x142892ed0, 0x142978a40, 0x144df2400/0x144df8000 internals and ShowEnding widget helper 0x144484390 lack symbol names; behavior documented from observed calls/strings.

- Evidence: 0x144e5e7e0 disassembly; 0x144d86610 disassembly
- Next probe: Match RIP-relative strings/imports or cross-reference from UE source headers to name helpers; optional.

## Verification

```powershell
python tools/rev/verify_bar_state_machine_dossier.py --exe "<shipping exe>" --probe <p40_state_probe.json>
python tools/rev/extract_bar_kismet_cites.py --probe <p40_state_probe.json>
python tools/rev/disasm_bar_native_anchors.py --exe "<shipping exe>" --insns 0
python tools/rev/render_bar_dossier_md.py
```

`verify_bar_state_machine_dossier.py` checks dossier coverage (42 transitions, 8 questions),
state_machine.json pinned invariants, event-script digest command counts, exe/anchor hashes,
and optional probe citations; the probe JSON itself is re-generated from originals with
`tools/gameplay/state_probe` and is not committed.
