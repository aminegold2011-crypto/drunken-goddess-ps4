# Live runtime introspection of the original UE 5.8 build (task p50)

Read-only, non-invasive introspection of the running original Windows shipping
build (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, UE 5.8) for parity
evidence. Everything here was observed against the live game on the fleet's
GPU-less Windows Server 2022 runner (D3D11 WARP); no clean-room values are used.

- Tool: [`tools/rev/introspect/ueintrospect.py`](../../../tools/rev/introspect/ueintrospect.py) + [`offsets.json`](../../../tools/rev/introspect/offsets.json)
- Sample snapshots: [`analysis/rev/snapshots/`](../../../analysis/rev/snapshots/)

## 1. Feasibility summary (confirmed)

| Question | Result | Evidence |
|---|---|---|
| Does the original exe run without a GPU? | Yes, under D3D11 WARP in interactive session 2 | `d3d10warp.dll` loaded (95 modules), process PID 4820 alive at `info`, window `UnrealWindow` 960x540 client, title `Drunken Goddess Reflux` |
| Can we read UObjects/FNames/UMG from outside the process? | Yes, with `OpenProcess(0x410)` + `ReadProcessMemory` only | 41,009-45,734 UObject slots enumerated per snapshot; 5,587-5,927 FNames resolved; 13-304 widget nodes per root (up to 391 across roots); 23-27 state objects |
| Is the executable packed or protected against memory reads? | No anti-cheat/packer observed in the loaded module list | `protection_audit.anti_cheat_hits == []`, `module_count == 95`; only `steam_api64.dll` + Windows/renderer/media DLLs |
| Are there debug symbols / logs? | No symbols; no `Saved/Logs` output on the shipping build | `log_file: null`; logging is absent, so state changes are captured by reflection polling (`watch`) rather than log tailing |
| Does it work cross-session (SSH/session 0 -> session 2 game)? | Yes | Tool ran from the agent shell as `runnervm4wwbs\rdp` against the game launched by Task Scheduler as `runneradmin` in session 2 |

No DLL injection, no code patching, no debugger attach, no API hooking and no
writes to the target process are performed. The tool only opens the process with
`PROCESS_VM_READ | PROCESS_QUERY_INFORMATION` (`0x0410`), enumerates modules and
reads memory.

## 2. How the tool recovers UE structures

All RVAs are relative to the PE image base and were derived from the shipping
exe then validated live; see [`offsets.json`](../../../tools/rev/introspect/offsets.json)
for the evidence string of each value.

| Structure | RVA / offset | Verified live evidence |
|---|---|---|
| `FUObjectArray.ObjObjects.Objects` pointer | RVA `0x891bb00` | Points to chunk-pointer array; chunk 0 has 41,009 slots at boot; each slot item `+8` is a `UObject*` whose `InternalIndex` (`+0x0c`) equals its slot index |
| `FUObjectArray.NumElements` | RVA `0x891bb08` | 41,009 (boot) -> 41,982 (difficulty) live growth as screens load |
| `FNamePool` block table | RVA `0x884db10` | 23 non-null blocks of 0x20000 bytes; 91,144 FName entries parsed sequentially; resolves `/Script/CoreUObject`, `Object`, `ByteProperty`, class and property names |
| `UObject` fields | `+0x08 flags`, `+0x0c index`, `+0x10 ClassPrivate`, `+0x18 Name (FName)`, `+0x20 OuterPrivate` | Standard UE layout, validated by matching `InternalIndex` and class names |
| `UStruct` property chain | `+0x50` (`FField*` linked list), `super` at `+0x40` | Walking the chain yields 47 properties on `UUserWidget`, 2 on `UWidgetTree`, 48 on `UTextBlock`, 39 on `UComboBoxString` |
| `FField` | type class FName at `field_class+0x08`; name `+0x20`; offset `+0x44`; size `+0x34`; target object `+0x70` | Property types read as `BoolProperty`, `IntProperty`, `FloatProperty`, `ObjectProperty`, `StructProperty`, ... with exact member offsets |
| `UUserWidget.WidgetTree` | `+0x2c0` | Root `WidgetTree` -> `RootWidget` at `+0x30` -> widget tree walk |
| `UWidget` state | visibility byte `+0xdd`, enabled `+0xd9`, render opacity f32 `+0xe0` | Visibility enum 0 Visible, 1 Collapsed, 2 Hidden, 3 HitTestInvisible, 4 SelfHitTestInvisible |
| `UCanvasPanelSlot` | layout data `+0x38`, autosize `+0x78`, z-order `+0x7c` | Captures anchors, offsets, alignment and z-order per widget (e.g. settings root `anchors=[0.5,0.5,0.5,0.5]`) |
| `FText` | 16 bytes; `qword[0] -> FTextData` (vtable `0x42593218`), `qword[+0x18] -> A`, `A+0x38 -> entry`, `entry+0x08` is `FString` | Resolves live localized strings (15 language buttons: English, 日本語, 简体中文, 繁體中文, 한국어, Русский, Français, Deutsch, Español (España), Español (Latinoamérica), Italiano, Português (Brasil), Polski, Türkçe, ไทย) |

UMG roots are discovered generically: every live `UUserWidget` instance whose
`Outer` is not another live `UUserWidget`'s `WidgetTree` is a root; nested
widgets are excluded. A root is "active" when its visibility is not `Collapsed`
and render opacity > 0.001.

Game state is collected by matching a fixed class allow-list (`BCS_*`
subsystems, `BCS_GameUserSettings`, `UINavGameViewportClient`, `World`,
`GameInstance`, `GameMode`, `GameState`, `PlayerController`, `HUD`, ...) and
reading their reflected properties (primitives, enums, object references,
FText/FString, small structs). Engine boilerplate properties are filtered out,
`--max-props` (default 40) bounds each object.

Screen inference (used only as a cross-check to the explicit `--screen` label)
maps active root widget classes to labels: `WB_LanguageSelect`/`WB_Boot` ->
`boot`, `WB_DifficultySelect` -> `difficulty`, `WB_Setting` -> `settings`,
`WB_SearchLevelRoundBanner`/`WB_SearchMode` -> `search`,
`WB_CoinFlipResult`/`WB_Reward`/`WB_GameOver` -> `result`,
`WB_CoinFlip`/`WB_MainGame` -> `bar`, `WB_Title` -> `title` (title remains
active underneath modals, so it has the lowest priority).

## 3. Anti-cheat and protection assessment (observed)

- Module list at snapshot time: 95 modules, no EAC, BattlEye, XIGNCODE,
  GameGuard, PunkBuster, VMProtect, Themida, Denuvo, nProtect or generic
  "anticheat" string (`anti_cheat_hits: []`).
- Only third-party runtime DLL is `steam_api64.dll` (Steamworks); no Steam
  overlay or game-guard driver module was loaded in this environment.
- No process mitigation blocked `OpenProcess(0x410)` + `ReadProcessMemory`; no
  crash, dialog or anti-tamper reaction occurred across ~45 minutes of repeated
  snapshots, `widgets` and `watch` polling on the same process.
- Scope: this is an observation of the loaded module list and read success at
  snapshot time, not a proof about unloaded components or server-side checks.
- The integrities/values read are client-side and read-only. The shipping build
  emits no log file (`Saved/Logs` is absent), so there is no log-tailing hook.

## 4. Reproducible commands

### 4.1 Prerequisites

```powershell
cd C:\dgps4-a27
python bin\ps4-fetch.py ensure          # original cache, SHA-256 verified
python bin\ps4-git.py ensure-clone
```

Game exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

### 4.2 Launch the original game under WARP

The game must run in the interactive console session (session 2); a process
started directly from an SSH/session-0 shell cannot create a visible window.
The p02 capture harness implements this with a one-shot Task Scheduler task
(`/it` as `runneradmin`). On `main`, extract it from p02's branch:

```powershell
New-Item -ItemType Directory -Force C:\dgps4-a27\work\p02 | Out-Null
git -C C:\dgps4-a27\repo archive origin/agent-6/p02 tools/rev/capture `
    analysis/rev/captures/golden_manifest.json analysis/rev/captures/trace.jsonl `
    | tar -x -C C:\dgps4-a27\work\p02
New-Item -ItemType Directory -Force C:\dgps4-a27\work\p50\out, C:\dgps4-a27\work\p50\ctl | Out-Null
powershell -NoProfile -ExecutionPolicy Bypass -File `
    C:\dgps4-a27\work\p02\tools\rev\capture\run_in_session.ps1 `
    -TaskName DG_P50_Introspect -Mode Interactive `
    -OutDir C:\dgps4-a27\work\p50\out -CtlDir C:\dgps4-a27\work\p50\ctl
```

Default game args (from p02, verified): `-windowed -ResX=960 -ResY=540 -d3d11
-AllowSoftwareRendering -nosplash`. The window appears in ~1.4 s, first usable
Language Select after ~80-95 s on WARP. `run_in_session.ps1` prints `ready`
JSON with PID/hwnd when the game window exists.

Drive UI inputs with p02's control client (client-area pixels, 960x540):

```powershell
python C:\dgps4-a27\work\p02\tools\rev\capture\dg_capture_ctl.py `
    --ctl C:\dgps4-a27\work\p50\ctl `
    '[{"op":"shot","tag":"check"},{"op":"click","x":479,"y":366,"button":"left","wait_ms":3500},{"op":"shot","tag":"after"}]'
```

Notes: use `"sec"` (not `"ms"`) for `sleep`; `click` target coordinates are
client-relative (the agent adds the client origin `[8,31]`). Screenshots land in
`<OutDir>\shots\`.

### 4.3 Introspection commands

Run from `C:\dgps4-a27\repo` (the tool auto-finds the shipping process; use
`--pid <pid>` if multiple exist):

```powershell
python tools\rev\introspect\ueintrospect.py info
python tools\rev\introspect\ueintrospect.py modules
python tools\rev\introspect\ueintrospect.py classes --filter WB_ --limit 80
python tools\rev\introspect\ueintrospect.py classes --prefix BCS_ --props --json
python tools\rev\introspect\ueintrospect.py reflection UUserWidget --json
python tools\rev\introspect\ueintrospect.py objects --class BCS_ --limit 50 --json
$env:PYTHONIOENCODING="utf-8"
python tools\rev\introspect\ueintrospect.py widgets --all
python tools\rev\introspect\ueintrospect.py state --max-props 40 --json

# full JSONL snapshot for the current screen
python tools\rev\introspect\ueintrospect.py snapshot --screen title --out analysis\rev\snapshots\title.jsonl
python tools\rev\introspect\ueintrospect.py snapshot --screen auto --out analysis\rev\snapshots\current.jsonl --note "captured from ..."

# change-only event stream (active roots + state deltas), append-safe per invocation
python tools\rev\introspect\ueintrospect.py watch --screen auto `
    --out analysis\rev\snapshots\events.jsonl --interval 1.0 --duration 120
```

`widgets`/`state` print non-ASCII FText; set `PYTHONIOENCODING=utf-8` on
Windows PowerShell 5.1 to avoid cp1252 `UnicodeEncodeError`.

Exit codes: 0 success, 2 target process not found / `OpenProcess` failed,
3 class not found in `reflection`.

### 4.4 Snapshot JSONL schema (`schema: 1`)

Each `snapshot` writes exactly 5 compact JSONL records
(`meta`, `reflection`, `classes`, `umg`, `state`), one per line, UTF-8, no BOM:

- `meta` — `schema`, `screen` (arg), `inferred_screen`, `timestamp_utc`, `exe`
  (`path`, `pid`, `base`, `size`), `objects_total`, `objects_parsed`,
  `fname_blocks`, `fnames_resolved`, `active_root_widgets` (name/class),
  `protection_audit` (`module_count`, `anti_cheat_hits`, `notable_modules`,
  `assessment`), `log_file` (`null`), `note`.
- `reflection` — one entry per selected UE class (`Object`, `Widget`,
  `UserWidget`, `WidgetTree`, `PanelWidget`, `ContentWidget`, `PanelSlot`,
  `CanvasPanelSlot`, `TextBlock`, `RichTextBlock`, `Button`, `Image`,
  `CheckBox`, `ComboBoxString`, `Slider`, `ProgressBar`, `EditableText`,
  `ScrollBox`, `VerticalBox`, `HorizontalBox`, ...) with reflected property
  name/type/offset/size/target.
- `classes` — `objects_total`, `objects_parsed`, `classes_total`,
  `top_instance_classes` (class + instance count) and `game_classes` (120
  game-specific classes with instance counts).
- `umg` — `screen`, `root_count`, `roots[]`: `name`, `class`, `ptr`, `outer`
  class, `active`, `vis`, `op`, and recursive `tree` with `n` (widget name),
  `c` (class), `ptr`, `vis`, `op`, `en`, `txt` (resolved FText/FString where
  present), `slot` (type, offsets, anchors, align, z, pad), `children`.
- `state` — `screen`, `objects[]`: `cat` (`World`, `GameUserSettings`,
  `GameInstance`, `PlayerController`, `custom`, ...), `class`, `name`, `ptr`,
  `path`, `props` (reflected property values, bounded by `--max-props`).

`watch` appends `event` records: `event` (`watch_start`/`screen_change`/
`state_change`), `seq`, `timestamp_utc`, `screen_arg`, `inferred_screen`,
`active_roots`, `roots_added`, `roots_removed`, `state_changes[]`,
`state_change_count`, `signature`.

## 5. Sample snapshots (committed)

All under `analysis/rev/snapshots/`, captured live from the original exe
(SHA-256 above) on 2026-12-30 UTC in one WARP session (PID 4820).

| File | Screen | Capture UTC | Active roots | Widget nodes | State objs | Bytes | SHA-256 |
|---|---|---|---|---:|---:|---:|---|
| `boot.jsonl` | boot | 02:50:10Z | `WB_LanguageSelect_C` | 100 | 23 | 100,933 | `4696f1d29f195639f5e5ab5b60e8e5edab02fb8a9af93da9f5e4115bbb33aeb8` |
| `boot_logo.jsonl` | boot (logo video) | 02:56:04Z | `WB_Boot_C` | 13 | 23 | 84,314 | `7f30423c541efd71a114f800047f4091a033b76aab470a97bbd12e388341b334` |
| `title.jsonl` | title | 03:01:20Z | `WB_Title_C` | 87 | 24 | 99,281 | `1b45c213ac6925d7e48b52e3c537e2f964dc77c3ea497245ddc199c43c8e8b79` |
| `settings.jsonl` | settings | 03:03:45Z | `WB_Setting_C`, `WB_Title_C` | 391 | 24 | 157,992 | `4611bb8b91483209d8f36f5729b0ef6ed0f739527609b026ba0d0e1c6acc158f` |
| `difficulty.jsonl` | difficulty | 03:11:16Z | `WB_DifficultySelect_C`, `WB_Title_C` | 201 | 24 | 121,696 | `2f528957c54b4b71f5d327cf9c138a334b0d5b2acb4f653379d119b9fc05f3b9` |
| `bar_walk.jsonl` | bar/search walk-in | 03:19:58Z | `WB_MainGame_C`, `WB_SearchMode_C`, `WB_SharedDialogue_C`, `WB_MainGame_Board_C`, `WB_MainGame_Board_Back_C`, `WB_InteractInputButton_C` | 174 | 27 | 120,348 | `fbf6aabdb2d3bd5b0aed6d6a5cd4ecd3150de89597ffcfa348ad838c9879ee4e` |
| `bar_round.jsonl` | bar (Round 1 TURN 1) | 03:29:28Z | `WB_Choise_C`, `WB_MainGame_C`, `WB_MainGame_Board_C`, `WB_MainGame_Board_Back_C`, `WB_MainGame_DrinkDeckBonus_C`, `WB_SearchMode_C`, `WB_SharedDialogue_C`, `WB_TutorialDialog_C` | 299 | 26 | 145,735 | `67ab2499d1afad220ddb9859e70a5ff483917437076cc1977e39a95f44738e7e` |
| `events_title_to_bar.jsonl` | watch events | 02:30:44Z-02:31:12Z | title, then title+difficulty | - | - | 658 | `03c26bb45c513c063b0a7a004137dcb16af7be2453831efb3f35ad4d2ba21cf5` |

Note: `events_title_to_bar.jsonl` is a 2-event watch stream from an earlier
session (`watch_start` at title, then `screen_change` when
`WB_DifficultySelect_C` appeared); its filename reflects the planned
title->bar drive and its `inferred_screen` field was produced before the
`WB_DifficultySelect` hint was added (fixed in this branch). `title.jsonl` and
`settings.jsonl` were re-captured fresh for the table above. The two bar
snapshots carry `screen=bar` plus `inferred_screen=search` because
`WB_SearchMode_C` stays active alongside `WB_MainGame_C` for the bar/tutorial
sequence; the explicit `screen` label is authoritative and inference is only a
heuristic cross-check.

### 5.1 Confirmed content of the snapshots

- **boot (Language Select)**: 100 widget nodes; 16 FText strings resolved from
  the 15 language buttons (English ... ไทย) plus labels; `WB_LanguageSelect_C`
  outer `GameInstance`. `boot_logo` after confirming language shows `WB_Boot_C`
  with 13 nodes and texts "A Request from Hell's Bar" and "Skip" — the boot logo
  video overlay.
- **title**: 87 nodes; texts include `New Game`, `Continue`, `Settings`,
  `Quit Game`, `99 Showdowns in Hell`, `NEW`, `Discord`, `X (Twitter)`,
  `Report a Bug`, `CREDITS`, `streaming guidelines`, `Ver.1.0.2`. Canvas slots
  carry real anchors/offsets.
- **settings**: 304 nodes in `WB_Setting_C` (391 total with title): tabs
  `General Settings`, `Sound Settings`, `Language Settings`; rows
  `Graphics Quality LOW`, `Display Settings BORDERLESS`, `Resolution 960×720`,
  `Frame Rate 30FPS`, `Special Effects On`, `Text Speed Normal`,
  `Camera Sensitivity 30`, `Invert Camera Off`, `Exploration FOV 80`,
  `Movement Speed 100%`, `Keyboard QWERTY`; `BCS_GameUserSettings` exposes 54
  reflected properties; `BCS_UserSettingsSubsystem` gains `SettingMenuScript`.
- **difficulty**: 114 nodes in `WB_DifficultySelect_C`: `LEVEL 1/20`, `Max
  Intoxication 15`, `Lives (number of candles) 0`, `Starting Hand Size 0`, `Max
  Hand Size 2`, `[Straight]`, `[Strong]`, `Confirm`, `Back`; title root remains
  active underneath.
- **bar/search walk-in** (`bar_walk.jsonl`): first-person bar exploration
  right after skipping the opening event scenes; 174 nodes across 6 active
  roots. `WB_InteractInputButton_C` shows tutorial text `Move`;
  `WB_SearchMode_C`/`WB_SharedDialogue_C` show `This way.`;
  `WB_MainGame_C` exposes `TURN`, `Choose`, `View Status`; `WB_MainGame_Board_C`
  has `FEMME`/`YOU` and `WB_MainGame_Board_Back_C` shows `Hellspirytus`.
  `BCS_AudioSubsystem.CurrentBGMSound` = `bgm070`;
  `BCS_MainGameSubsystem` reports `Player` = `BP_Drinker_Player_C` (`BP_PL0000_C_0`),
  `Bartender` = `BP_BT0000_C`, `DrinkPlacementHandler`, `GlassPlacementHandler`,
  `Board` = `BP_Board_C`, `CurrentTurn` 0; `BCS_SearchModeSubsystem` has 6 props
  (`MaxSearchCount` 3, `CurrentCanSearchCount` 1); 27 state objects including
  `LV_Sandbox_SearchMode_Fam` world context and `BP_GameMode_MainGame_C`.
- **bar Round 1 TURN 1** (`bar_round.jsonl`): actual bar round board behind the
  tutorial dialog; 299 nodes across 8 active roots. `WB_Choise_C` (90 nodes)
  contains `Change`/`Lock In`/`View Hand`; `WB_MainGame_DrinkDeckBonus_C` (26
  nodes) shows `Challenge Bonus`; `WB_TutorialDialog_C` (15 nodes) shows
  `Femme's Deception` / `Russian Roulette: Drink to Survive` / `OK`;
  `WB_MainGame_Board_C` has 25 nodes, `WB_MainGame_C` 79 nodes. State (26
  objects): `BCS_MainGameSubsystem` `bIsGamePhase=true`, `CurrentPhase=0`,
  `CurrentTurn=0`, `MainGameDirector`=`BP_MainGameDirector_C`,
  `MainGameRule`=`BCS_MainGameRuleDataAsset_2147481358`, `bWonCoinFlip=false`,
  `CoinGainedMultiplier`/`CoinUsedMultiplier`/`FamCoinGainedMultiplier` 1.0,
  `FamRuleGauge=0`, `FirstUsedTrickSkillItemID=-1`; `BCS_PlayerProgressSubsystem`
  `CurrentGameLevel=1`, `CurrentRound=1`, `ClearedRound=0`, `CurrentCoins=100`,
  `CurrentAlcoholMax=15`, `BaseHandLimit=2`, `CurrentPlayerLevel=1`,
  `CurrentRunAlcoholConsumed=0`, `CurrentSoulCapacity=3`, `CurrentSoulVariety=7`,
  `CurrentLP=0`/`CurrentMaxLP=0`, `SaveData`=`BCS_SaveGame`, `MainGameRule`=
  `DA_MainGameRule`, `PlayerLevelDataTable`=`DT_PlayerLevelStatus`;
  `BCS_DialogueSubsystem.CurrentDialogueText="Think you'll like it?"`;
  `BCS_AudioSubsystem.CurrentBGMSound="bgm020-1"`.
- **State across boot/title/settings/difficulty**: 23-24 objects including
  `BCS_PlayerProgressSubsystem` (22 props: `CurrentGameLevel`,
  `CurrentCoins`, `CurrentAlcoholMax`, `CurrentLP`, `BaseHandLimit`, ...),
  `BCS_SearchModeSubsystem` (5), `BCS_DialogueSubsystem` (4),
  `BCS_AudioSubsystem` (3), `BCS_SoulSubsystem` (3),
  `BCS_UserSettingsSubsystem` (5-6), and `World` contexts for the persistent
  Boot map and the `LV_Sandbox_MainGame*` sandbox maps.
- **Scale**: 41,009 UObjects at boot/title, 41,764 at settings, 41,982 at
  difficulty/bar walk-in, 45,734 at the bar round (parsed 40,770-44,484;
  unresolved slots are non-UObject/garbage entries skipped safely). 120 game
  classes and 644+ classes with instances. Snapshot cost ~35-40 s wall clock on
  WARP (600k+ `ReadProcessMemory` calls during full UMG/state collection);
  `info` alone takes ~4 s.

## 6. Limitations and honest gaps

- **No function-level event hooking**: the tool is memory-read-only. It does
  not hook input/UMG delegates or breakpoint `ProcessEvent`; state deltas are
  sampled (`watch`, default 2 s interval) and can miss transitions shorter than
  one poll. This is a deliberate anti-cheat/robustness tradeoff, not a claim
  that hooking is impossible.
- **No log/ETW source**: the shipping build writes no `Saved/Logs` and has no
  symbols; all semantics come from live UObject/UMG reflection.
- **Result/level snapshots**: the bar round and first-person bar/search walk-in
  were captured, but the post-round result/level screen (`WB_Reward`/
  `WB_CoinFlipResult`/`WB_GameOver`) was not reached in this run (it requires
  finishing the full round, ~15+ more minutes of scripted play). Screen
  inference already maps those classes to `result` so `snapshot --screen auto`
  labels it automatically once reached.
- **Screen inference is heuristic**: `WB_SearchMode_C` remains an active root
  during the bar round, so inference labels those snapshots `search` even
  though the explicit `screen` is `bar`; the `screen` field is authoritative.
- **FText edge cases**: dynamic/localized FTexts backed by unusual helper types
  can mis-resolve (e.g. one difficulty-screen label rendered as `륮ɛ` instead of
  a numeric/icon value, and a bonus-panel glyph as `᠆`). Static labels listed
  above resolve cleanly.
- **State coverage**: `state` captures only reflected properties on the
  allow-listed classes; components, actors and array/container internals are
  not expanded. Object pointers can be stale across context switches — call
  `snapshot` (which refreshes the object table) at each screen.
- **Offsets are build-specific**: RVAs above apply to this exact exe
  (SHA-256 `9c657b78...`). Re-derive if the build changes.

## 7. Coordination notes

- Built on p02's live capture harness (`tools/rev/capture/` on branch
  `agent-6/p02`): launch via Task Scheduler `/it`, control client, WARP timing.
  The p50 tool reuses those launch/input mechanics but not p02's capture agent
  internals; snapshots are independent evidence from the same live process.
- For p14 (golden parity): snapshots give exact widget hierarchy, localized
  FText, slot anchors/offsets and subsystem state per screen, usable as
  structural oracles alongside p02's screenshots/trace.
- For p49 (scenario automation): `snapshot --screen auto` + `watch` can be
  appended to any automated run; per-screen cost is ~35-40 s on WARP.
