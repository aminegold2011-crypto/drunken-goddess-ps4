# tam10 / agent-27 — CommandRegistry.cs + WomenRoomGate.cs reconstruction notes

Scope: only these two files were reconstructed (own copy `C:\taming\sub_a27` of
`C:\taming\work`; no other tree file was modified):

- `Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandRegistry.cs`
- `Assets/Scripts/Assembly-CSharp/LockerMiniGame/WomenRoomGate.cs`

Ground truth used:

- `C:\taming\il\CommandRegistry.il.txt` (3443 lines): ILSpy IL disassembly of the
  recovered `Assembly-CSharp.dll` (RVA 0x0f6d94..0x0f9714 for this type).
- `C:\taming\il\WomenRoomGate.il.txt` (4425 lines): ILSpy IL disassembly of the
  recovered `Assembly-CSharp.dll` (RVAs listed per method below).
- `C:\taming\decomp\*.ilspy.cs`, the C# tree under `C:\taming\work` (sibling and
  clean files) for cross-file member names/signatures only.

Result: **CommandRegistry.cs 46 errors / 186 markers -> 0 / 0** and
**WomenRoomGate.cs 42 errors / 77 markers -> 0 / 0**, with no regressions in the
other 386 files (see `before.json`, `after.json`, `compile_excerpt.txt`,
`MANIFEST.json`). Baseline tree in `C:\taming\work` (388 sources) already contained
owner agent-9's clean `OrderMenuBuilder.cs` (0/0), which is why this baseline is
13872 errors / 134 files / 254 zero-error / 231 zero-error-zero-marker (27345
markers) instead of the 13875 / 135 / 253 / 230 figures in the helper guide
(agent-9's 04:31Z baseline `c_work.json` had OrderMenuBuilder at 3 errors /
29 markers). After compile: 13784 errors / 132 files / 256 zero-error / 233
zero-error-zero-marker (27082 markers). Delta: errors -88, markers -263.

Compiler: `python C:\taming\tools\compile_real.py --src <tree> --log <log> --json <json>`
(Roslyn via dotnet, 388 sources, 167 refs). `rc=1` is expected because 132 other
untouched files still carry baseline errors; both delivered files have 0 errors
and 0 log lines.

---

## 1. Reception/Controllers/CommandRegistry.cs

### 1.1 Recovered structure (IL-backed)

Method table of `Reception.Controllers.CommandRegistry` in
`CommandRegistry.il.txt` (`.method` header / end line, RVA):

| Member | IL lines | RVA | Signature (recovered) |
|---|---|---|---|
| `EnsureInitialized` | 10-112 | 0xf6d94 | `public static void EnsureInitialized()` |
| `Get` | 114-159 | 0xf6eb0 | `public static CommandDefinition Get(string id)` |
| `Register` | 161-208 | 0xf6f14 | `public static void Register(CommandDefinition cmd)` |
| `BuildCommands` | 210-290 | 0xf6f80 | `private static void BuildCommands()` |
| `BuildMiscCommands` | 292-360 | 0xf7060 | `private static void BuildMiscCommands()` |
| `BuildOutfitCommands` | 362-907 | 0xf7118 | `private static void BuildOutfitCommands()` |
| `BuildOrderPoseCommands` | 909-2755 | 0xf779c | `private static void BuildOrderPoseCommands()` |
| `BuildOrderCoverCommands` | 2757-2974 | 0xf8ec8 | `private static void BuildOrderCoverCommands()` |
| `BuildTouchCommands` | 2976-3340 | 0xf914c | `private static void BuildTouchCommands()` |
| `RegisterTouch` | 3342-3415 | 0xf9658 | `private static void RegisterTouch(string id, TouchCategory cat, int cost)` |
| `.cctor` | 3417-3443 | 0xf9714 | `static CommandRegistry()` |

Fields (from `.field` lines before the method table): `private static
Dictionary<string, CommandDefinition> commands` and `private static bool
initialized`. The class itself is `abstract sealed` (C# `static class`).
Command categories come from the tree's `Reception/Data/CommandCategory.cs`
(`Outfit=0, Order=1, Touch=2, Misc=3`) and `Reception/Data/TouchCategory.cs`
(`Body1=0, Body2=1, Body3=2, Genital1=3, Genital2=4, Genital3=5`); the immediate
category values on each construction site in the IL match those enums.

### 1.2 Method-by-method mapping

- **`.cctor` (IL 3417-3443)**: `commands = new Dictionary<string, CommandDefinition>()`
  and `initialized = false` (IL_0006 newobj, IL_0011 stsfld commands; IL_0016
  ldc.i4.0, IL_001b stsfld initialized).
- **`EnsureInitialized` (IL 10-112)**: `if (!initialized) { initialized = true;
  BuildOutfitCommands(); BuildOrderPoseCommands(); BuildOrderCoverCommands();
  BuildTouchCommands(); <inline order.player_masturbate construction + register> }`
  (IL_0078 `ldsfld initialized; brtrue`; the `initialized = true` store precedes
  the builder calls at IL_008d-009c region; builder `call` instructions at
  IL_000a/000f/0019/001e; `order.player_masturbate` / `Misc` at IL_0097/009c/00b2).
- **`Get` (IL 114-159)**: calls `EnsureInitialized()`, returns `null` if
  `commands == null`, else `commands.TryGetValue(id, out var result)` and returns
  `result` (IL_0005 call EnsureInitialized; IL_000c ldsfld commands; IL_0011
  brfalse null return; IL_0032 `TryGetValue` overload token).
- **`Register` (IL 161-208)**: `if (cmd != null && !string.IsNullOrEmpty(cmd.id))
  commands[cmd.id] = cmd;` (IL_0005 ldsfld commands; IL_000a brfalse; IL_0017
  `IsNullOrEmpty`; IL_0045 `Dictionary::set_Item`).
- **Builder bodies**: the recovered IL has every `new CommandDefinition(...)` +
  `if (!string.IsNullOrEmpty(id)) commands[id] = cmd` sequence fully inlined at
  each site (Cpp2IL inlined the registration, which is why the 11-method table
  above has no per-command helper). The reconstruction factors the identical
  inlined sequence into `private static void AddCommand(string id,
  CommandCategory category, int costSeconds)`; each builder still performs the
  same construction and store as the IL sequence, in the same order.
  - **`BuildOutfitCommands` (IL 362-907)** — 8 commands, all category `Outfit`
    except `order.work_focus` (`Order`): `outfit.top_put_on` (IL_007c),
    `outfit.bot_off_slight` (IL_012a), `outfit.bot_put_on` (IL_01d8),
    `outfit.bot_off_full` (IL_0286), `outfit.put_on` (IL_0334),
    `outfit.full_off` (IL_03e2), `order.work_focus` (IL_0490, category immediate 1),
    `outfit.top_off` (IL_053f). The C# lists `top_off` first; the inserted set of
    8 ids/categories is identical and insertion order is not observable through
    `Get`/`Register` (the class exposes no enumeration).
  - **`BuildOrderPoseCommands` (IL 909-2755)** — 34 commands, category `Order`:
    IL order is `A1_to_A` (IL_0062), `A_to_B`, `B_to_A`, `A_to_C`, `C_to_A`,
    `B_to_C`, `C_to_B`, `fellatio_accept`, `fellatio_continue`, `fellatio_stop`,
    `B_to_B1`, `B1_to_B`, `B_to_B1_voluntary`, `B1_to_B_voluntary`,
    `B_decline_blowjob`, `B_to_B2`, `B2_to_B`, `anal_clench` (IL_09f7),
    `dildo_push_out`, `vibe_push_out`, `C_to_C1`, `C1_to_C`,
    `boob_masturbation` (IL_0cdb), `pussy_masturbation` (IL_0d62),
    `nipple_masturbation` (IL_0de9), `ongoing.stop_boob` (IL_0e70),
    `ongoing.stop_pussy`, `ongoing.stop_nipple`, `order.parade_rest`,
    `order.parade_rest_stop`, `order.maintain_pose`, `order.snap_out`,
    `order.ass_shake` (IL_127c), `A_to_A1` (IL_1304, last due to Cpp2IL block
    reordering). The C# lists `A_to_A1` first; the set of 34 ids is identical.
    `isContinuous = true` stores are at IL_0d13 (`order.boob_masturbation`),
    IL_0d9a (`order.pussy_masturbation`), IL_0e21 (`order.nipple_masturbation`),
    IL_12b4 (`order.ass_shake`) — all four are reconstructed.
  - **`BuildOrderCoverCommands` (IL 2757-2974)** — 3 commands, category `Order`:
    `order.uncover_ass` (IL_0074), `order.uncover_manko` (IL_0122),
    `order.uncover_boobs` (IL_01d1). All three present (C# order boobs/ass/manko).
  - **`BuildTouchCommands` (IL 2976-3340)** — 28 `RegisterTouch(id, cat, cost)`
    calls in IL order (IL_0005..IL_028f), all immediates read directly from the
    `ldc.i4` operands: `touch.ass_grab` Body1/5, `touch.ass_caress` Body1/5,
    `touch.neck_lick` Body1/5, `touch.boobs_grab` Body2/5, `touch.dick_back`
    Body2/7, `touch.spank` Body3/4, `touch.nipple_play` Body3/5,
    `touch.smell_ass` Genital1/5, `touch.face_in_ass` Genital1/7,
    `touch.finger_in` Genital1/5, `touch.finger_torment` Genital2/20,
    `touch.finger_out` Genital1/5, `touch.finger_tickle` Genital1/7,
    `touch.pussy_caress` Genital1/7, `touch.pussy_lick` Genital2/7,
    `touch.vibe_attach` Genital2/5, `touch.vibe_torment` Genital2/7,
    `touch.vibe_remove` Genital2/5, `touch.vibe_on` Genital2/5,
    `touch.vibe_off` Genital2/3, `touch.dildo_in` Genital3/7,
    `touch.dildo_torment` Genital3/7, `touch.dildo_out` Genital3/5,
    `touch.sex` Genital3/10 (then `commands["touch.sex"].isContinuous = true` at
    IL_0226-0239), `touch.boobs_caress` Body2/5, `touch.pussy_caress_c`
    Genital1/5, `touch.dildo_stop` Genital3/3, `touch.vibe_stop` Genital2/3.
    Then three inline `CommandDefinition` constructions with category `Order`
    (immediate 1 at IL_02c7/036b/0419): `touch.sex_tempo_slow`,
    `touch.sex_tempo_normal`, `touch.sex_tempo_fast`, followed by the same
    null/empty guard + dictionary store (e.g. IL_0306-033d).
  - **`BuildMiscCommands` (IL 292-360)** — `order.player_masturbate`, category
    `Misc` (immediate 3 at IL_005b/0060/0076 region + null/empty + store).
  - **`BuildCommands` (IL 210-290)** — the same 4 builder calls plus the
    `order.player_masturbate` construction/register as `EnsureInitialized` but
    without the `initialized` flag. Kept because it exists in the IL; it is
    `private static` with no call sites in the recovered tree.
- **`RegisterTouch` (IL 3342-3415)**: ctor call at IL_005b-0074 with
  `id`, `id`, category immediate 2 (`Touch`), and the lost operands `ldloc 2`
  (int cost), `ldloc 4` (ReactionThreshold), `ldloc 5` (bool) — the method has
  `cost` as its third argument, so the reconstruction passes `cost`;
  `Nullable<TouchCategory>` is constructed from `cat` into local 8 (IL_0005-000d)
  and stored into `CommandDefinition.touchCategory` (the value load before the
  `stfld` at IL_0017-0020 was replaced by a `ldc.i4 0` placeholder; the
  reconstruction assigns `commandDefinition.touchCategory = cat`), followed by the
  same `IsNullOrEmpty` + dictionary store guard (IL_0083-0099, IL_0034-0046).
  Reconstructed as `new CommandDefinition(id, id, CommandCategory.Touch, cost,
  ...); commandDefinition.touchCategory = cat; if
  (!string.IsNullOrEmpty(commandDefinition.id)) commands[...] = ...;`.

### 1.3 Cpp2IL damage handled

- All 52 `new CommandDefinition` construction sites in the type are preceded by
  a decompiler note for the same unresolved native call at `0x18044ED40`
  (52 `NoteDecompilerIssue` call pairs and 52 `newobj CommandDefinition::.ctor`
  tokens in the IL). At 48 sites (1 each in `EnsureInitialized`, `BuildCommands`,
  `BuildMiscCommands`; 8 in `BuildOutfitCommands`; 34 in
  `BuildOrderPoseCommands`; 3 in `BuildOrderCoverCommands`) the last three ctor
  operands are read from uninitialized locals (`ldloc 2` int cost, `ldloc 4`
  ReactionThreshold, `ldloc 5` bool): e.g. `order.boob_masturbation` at il.txt
  lines 1997-2005 (`NoteDecompilerIssue` for 0x18044ED40, then `ldloc 2`,
  `ldloc 4`, `ldloc 5`). The three tempo commands in `BuildTouchCommands`
  (IL_02bd-02d8 etc.) have the same loss with different local slots (`ldloc 3`,
  `ldloc 5`, `ldloc 6`), and `RegisterTouch` reads `ldloc 2/4/5` for cost/reaction/
  isLewd even though `cost` is its argument. Those locals are never assigned
  anywhere in the visible method IL (Cpp2IL lost the argument evaluation of the
  unresolved call). The 28 `RegisterTouch(id, cat, cost)` call sites keep their
  immediates (`cat`, `cost`) intact and are reconstructed with those values.
- All decompiler note calls/string literals and the pointer/stack-slot junk
  expressions (`(T)(object)0`, pointer conversions, `Unsafe`/`nint` stack slots,
  the base `cs0030`/`cs1503` diagnostics) were removed and replaced by the
  reconstructed high-level statements shown above. No note string, marker or
  junk expression remains in the delivered file.
- Two `ldloc 19; pop` / unmanaged-load artifacts in the raw IL (`BuildTouchCommands`
  IL_02f0-0300 and the ctor argument setup) are the same missing-argument loss.

### 1.4 HYPOTHESIS items (not recoverable from this IL)

- **`DefaultCostSeconds = 5`**: the non-touch `costSeconds` operands are lost
  (`ldloc 2`). 5 is chosen because 5 is the modal value of the 28 surviving touch
  costs (`touch.ass_grab` ... `touch.vibe_stop`), but this is a HYPOTHESIS for
  every non-touch command except the three tempo commands (whose cost is set to
  0 in the reconstruction because they only toggle the sex tempo).
- **`reaction = default(ReactionThreshold)`** (0/0/0 thresholds): operand `ldloc 4`
  is lost; default struct value is used.
- **`isLewd = true`**: operand `ldloc 5` is lost; `true` matches the
  `bool isLewd = true` default recorded on the recovered `CommandDefinition`
  constructor signature in the tree (`Reception/Data/CommandDefinition.cs` line 35).
- **`touch.sex` `isContinuous = true`**: after the `RegisterTouch("touch.sex",
  Genital3, 10)` call, the IL loads `commands["touch.sex"]` into local 1
  (IL_0221-0230) and then executes `ldc.i4 1; pop` (IL_0239-023e) — the `stfld
  isContinuous` was lost. HYPOTHESIS: `commands["touch.sex"].isContinuous = true;`
  (the only purpose of fetching the definition right after registering it, and the
  same flag the four other continuous commands set). The other four continuous
  flags are direct `stfld`s on the freshly constructed local (IL_0d13, IL_0d9a,
  IL_0e21, IL_12b4) and are IL-backed.

### 1.5 Known cross-file caveat (not owned by agent-27)

`Reception/Data/CommandDefinition.cs` in the tree is still Cpp2IL-damaged (0
compiler errors, 2 active markers): its constructor ignores its `costSeconds`,
`reaction` and `isLewd` parameters (stores uninitialised locals) and contains a
`NoteDecompilerIssue` call. Until its owner reconstructs it, the cost/reaction/
isLewd values produced by `CommandRegistry` will not be stored on constructed
`CommandDefinition` instances at runtime. `CommandRegistry` itself is complete
and compiles/link-resolves against the current tree.

---

## 2. LockerMiniGame/WomenRoomGate.cs

### 2.1 Recovered structure (IL-backed)

- `.class public auto ansi beforefieldinit LockerMiniGame.WomenRoomGate extends
  UnityEngine.MonoBehaviour` (il.txt lines 2-4) with
  `[RequireComponent(typeof(Button))]` (custom attribute lines 5-12) and no other
  class attribute.
- Nested types (IL lines): `<>c__DisplayClass18_0` (14-81, fields `closed`,
  `<>4__this`; methods `<BargeIn>b__0` 41-56 RVA 0x21354c = `closed = true`,
  `<BargeIn>b__1` 58-79 RVA 0x213564 = `<>4__this._busy = false`),
  `<>c__DisplayClass22_0` (83-180, fields `spot` Image, `ownSprite` Sprite,
  `<>4__this`; method `<Blocked>b__0` 111-178 RVA 0x2135a4 = if spot != null &&
  ownSprite != null -> `spot.sprite = ownSprite`, then `_busy = false`),
  `<BargeIn>d__18` (182-1809), `<Blocked>d__22` (1812-2601),
  `<WaitForMove>d__20` (2604-2995). Each state-machine class has
  `[CompilerGenerated]`, implements `IEnumerator<object>, IEnumerator, IDisposable`,
  fields in IL order: `<>1__state`, `<>2__current`, public `<>4__this`, plus
  `<BargeIn>d__18`: public `p` (PlayerData), private `<>8__1` (DisplayClass18_0),
  private `<guests>5__2` (Transform), private `<hidden>5__3`
  (`List<GameObject>`); `<Blocked>d__22`: private `<>8__1` (DisplayClass22_0),
  public `dialogue` (string); `<WaitForMove>d__20`: private `<limit>5__2` (float).
  Field names/types/order in the reconstruction match lines 192-198, 1822-1826,
  2614-2617.
  Note: the recovered metadata marks `<>1__state` private, but the outer class
  factory code in `OnClicked`/`BargeIn`/`WaitForMove`/`Blocked` stores to it
  directly (e.g. IL_02bf, IL_001f, IL_0022, IL_0027); C# forbids the outer class
  from writing a private nested field (CS0122 verified when tried), so the
  reconstruction keeps `<>1__state` public (Roslyn's normal emission).
- Main fields (il.txt lines 2998-3058) and defaults (ctor IL 4359-4425, RVA
  0x13a684): `mapManager` (MapManager), `playerManager`, `dialogueManager`,
  `mapName = "WL"` (IL_0096), `playerKey = "WL12_1"` (IL_00a1), `doorSpotKey =
  "H3"` (IL_00ac), `dialogueBlocked = "Map/women_room_blocked"` (IL_0006),
  `facingDoorSprite` (Sprite), `dialogueBarge = "Map/women_room_barge"` (IL_0011),
  `dialogueBargeAfter = "Map/women_room_barge_after"` (IL_0021),
  `dialogueBargeAgain = "Map/women_room_barge_again"` (IL_002c),
  `eventGuestsPath = "345/WL_EventGuests"` (IL_003c), `eventHiddenPaths = new
  string[2] {"345/WIP_women_restroom", "345/WIP_women_shower"}` (IL_004b-0084),
  private `_busy` (bool). Header/Tooltip attribute strings decoded from the IL
  attribute blobs (lines 3003-3057).

### 2.2 Method-by-method mapping

- **`get_CanEnter` (IL 3061-3167, RVA 0x139980)**: `if (DataManager.instance ==
  null) return false; return DataManager.instance.nowPlayer._shopState == 2;`
  (static property; IL checks `DataManager.instance` against null, then
  `PlayerData::_shopState` vs immediate 2).
- **`Awake` (IL 3169-3202, RVA 0x139a90)**: `GetComponent<Button>().onClick.AddListener(OnClicked)`
  (IL_0005 `GetComponent<Button>`, `get_onClick`, `AddListener` with `ldftn
  OnClicked`).
- **`OnClicked` (IL 3204-3503, RVA 0x139adc)**:
  - if `_busy` return (IL_0260/0265 branch);
  - if `DataManager.instance != null` and `nowPlayer._shopState == 2`:
    `if (mapManager != null) mapManager.MoveTo(mapName); if (playerManager != null)
    playerManager.ShowPlayer(SpotKey()); return;` (IL_00a8 MoveTo, IL_00f9
    ShowPlayer, IL_0309 return);
  - else compute `dialogue`: if instance != null && nowPlayer != null && no
    `_busy`... specifically: if `nowPlayer.womenRoomBargedDay < 0 &&
    mapManager != null && dialogueManager != null` -> create
    `<BargeIn>d__18(0)`, set `<>1__state = 0`, `<>4__this = this`, `p =
    DataManager.instance.nowPlayer` (IL_01f2/0209), receiver `mapManager`
    (IL_020a) -> `mapManager.StartCoroutine(obj)` (IL_02d3-02db) and return;
  - else `dialogue = (womenRoomBargedDay == daysSinceArinArrived) ?
    dialogueBargeAgain : dialogueBlocked;` (IL_0218-0256 comparing
    `PlayerData::womenRoomBargedDay` and `::daysSinceArinArrived` at
    IL_021c/0225) then `StartCoroutine(Blocked(dialogue))` (IL_02e9-0304, receiver
    `this` stored at loc20 = ldarg.0, same `MonoBehaviour::StartCoroutine` call at
    IL_02db). The C# label is named `ShowBlocked` (renamed from the raw IL offset
    label; same control flow).
- **`BargeIn` factory (IL 3505-3545, RVA 0x139e04)**: `new <BargeIn>d__18(0);
  state = 0; <>4__this = this; p = p; return`. `[IteratorStateMachine]` attribute
  present in IL.
- **`FindStandingCG` (IL 3547-3699, RVA 0x139e54)**: `foreach (Transform t in
  Object.FindObjectsByType<Transform>(FindObjectsInactive.Include,
  FindObjectsSortMode.None))` (IL call at 3577 with immediates 1/0; `"StandingCG"`
  at IL_006a, `"Dialogue"` at IL_0104 on `t.parent`) returns first match `t` where
  `t.name == "StandingCG" && t.parent != null && t.parent.name == "Dialogue"`,
  else null.
- **`WaitForMove` factory (IL 3701-3736, RVA 0x139ffc)**: `new
  <WaitForMove>d__20(0); state = 0; <>4__this = this; return`.
- **`SpotKey` (IL 3738-3893, RVA 0x13a040)**: `if (DataManager.instance != null) {
  var p = DataManager.instance.nowPlayer; if (p != null && p.shopLevel >= 3 &&
  playerKey != null && playerKey.StartsWith("WL12_")) return "WL345_" +
  playerKey.Substring("WL12_".Length); } return playerKey;` — IL: `shopLevel`
  compared with 3 (`clt` negated, IL_006a-0079), `StartsWith("WL12_")` IL_00a8,
  `"WL345_"` IL_0130, `String::Concat` IL_0139. HYPOTHESIS: the substring start
  argument at IL_0115-0127 is a lost `get_Length` call (see 2.4).
- **`Blocked` factory (IL 3895-3935, RVA 0x13a1e0)**: `new <Blocked>d__22(0);
  state = 0; <>4__this = this; dialogue = dialogue; return`.
- **`TurnAway` (IL 3937-3998, RVA 0x13a230)**: `if (spot != null && ownSprite !=
  null) spot.sprite = ownSprite;` (IL_0031-0036 null checks, IL_0060 set_sprite).
  (Same action as `<Blocked>b__0` minus the `_busy` reset.)
- **`DoorSpotImage` (IL 4000-4137, RVA 0x13a2b8)**: returns null if
  `string.IsNullOrEmpty(doorSpotKey)`; else `base.transform.parent?.Find("Player_"
  + doorSpotKey)?.GetComponent<Image>()` — IL_008e `"Player_"`, `String::Concat`,
  `Transform::Find`, `GetComponent<Image>`.
- **`FacingDoorSprite` (IL 4139-4357, RVA 0x13a424)**: if `facingDoorSprite ==
  null`, scans `base.transform.parent.GetComponentsInChildren<Image>(true)` for
  the first `sprite != null && sprite.name == "back2"` (IL_01aa), caches and
  returns it; otherwise returns the field.
- **`.ctor` (IL 4359-4425, RVA 0x13a684)**: assigns all field defaults above and
  calls `MonoBehaviour::.ctor`; Cpp2IL split/scrambled the blocks (`br IL_0095` /
  loop head), reconstructed as normal field initializers (verified all 11 stores:
  mapName/playerKey/doorSpotKey at IL_0096/00a1/00ac, dialogueBlocked/
  dialogueBarge/dialogueBargeAfter/dialogueBargeAgain at IL_0006/0011/0021/002c,
  eventGuestsPath/eventHiddenPaths at IL_003c/0080, base call at IL_008f).
- **`<BargeIn>d__18::MoveNext` (IL 241-1712, RVA 0x213668)** — state 0:
  `<>8__1 = new DisplayClass18_0()` (IL_0903, store IL_0917), HYPOTHESIS
  `<>8__1.<>4__this = <>4__this` (see 2.4), `_busy = true` (IL_0982), HYPOTHESIS
  `p.womenRoomBargedDay = p.daysSinceArinArrived` (IL_09b0), guests lookup
  `mapManager.WLCanvasGroup.transform.Find(mapManager.eventGuestsPath)` ->
  `guests.gameObject.SetActive(true)`, allocate `hidden = new List<GameObject>()`,
  for each `eventHiddenPaths[i]` find under `WLCanvasGroup.transform`, if active
  -> `SetActive(false)` + add to `hidden` (IL_0c3c-10bf, `eventHiddenPaths` access
  and `activeSelf`/`SetActive` calls), `ArinLobbyFlow.Instance?.RefreshPlacement()`
  (IL_0e5f-0e96), `mapManager.MoveTo(mapName)` (IL_0ecf), `if (playerManager !=
  null) playerManager.ShowPlayer(SpotKey())` (IL_0ed9-0f43, `SpotKey` call
  IL_0f0b), `<>2__current = WaitForMove(); <>1__state = 1; return true`
  (IL_0f4d-0f76).
  - state 1 (IL_0297-02ec... then IL_0610-...): `MapClickGuard.Hold(0.3f)`
    (IL_02ab, instant 0.3), `<>8__1.closed = false` (IL_02e2),
    `dialogueTrigger = FindAnyObjectByType<DialogueTrigger>()` (IL_02ec), inlined
    `FindStandingCG()` scan (IL_02fa-0493 `"StandingCG"`/`"Dialogue"`), warning
    `Debug.LogWarning("[Women's Room Event] No " + (dialogueTrigger != null ?
    "Canvas/Dialogue/StandingCG" : "DialogueTrigger") + ": the shake effects are
    skipped.")` (strings at lines 1660/794/787/1662), `Action<int> action = null;
    if (both non-null) action = OpeningStageScript.Events(dialogueBarge,
    dialogueTrigger, standingCG, null, null)` (IL_05ee call; two `ldnull` for
    ArinStandingLook/GameObject), `Debug.Log("[Women's Room Event] Barge-in: " +
    (action != null ? "screen / box shake on" : "NO stage events (" +
    dialogueBarge + "_stage.csv not loaded)"))` (lines 869/873/881/884/887),
    `dialogueManager.OnDialogueEnd = <>8__1.<BargeIn>b__0` (IL_06ef ldftn,
    `OnDialogueEnd` store at IL_0704 region), `dialogueManager.ShowDialogue(
    dialogueBarge)` (IL_076c).
  - state 2: `while (!<>8__1.closed) { <>2__current = null; <>1__state = 2; return
    true; }` (IL_07a8 `ldfld closed`, loop region 0x07a8..0x0830, `"hall"` at
    IL_082d, store at IL_0832).
  - then `mapManager.MoveTo("hall")` (IL_0832), `if (playerManager != null &&
    !string.IsNullOrEmpty(doorSpotKey)) playerManager.ShowPlayer(doorSpotKey)`
    (IL_08bc), `<>2__current = WaitForMove(); <>1__state = 3; return true`
    (IL_08d0 region; WaitForMove at line 1583 area IL_0f53 is the state-0 copy).
  - state 3 (IL_027e..0292 then IL_0005..0270 region): `MapClickGuard.Hold(0.3f)`
    (IL_0073), `if (guests != null) guests.gameObject.SetActive(false)` (IL_0191
    SetActive(false)), HYPOTHESIS `foreach (GameObject item in hidden)
    item.SetActive(true)` (IL_0137 `Method not found @18101C140` + loop guard
    IL_0fb5-01a9, SetActive(true) at IL_0195), null-guard/`dialogueManager` load
    at IL_01b3-01e4, `OnDialogueEnd = <>8__1.<BargeIn>b__1` (IL_01e9-022d
    `stfld DialogueManager::OnDialogueEnd`), `ShowDialogue(dialogueBargeAfter)`
    (IL_0254-0266, field load at IL_0261), `return false` (IL_0270-0279).
  - iterator `Dispose()` is empty (`ret`, RVA 0x2984), `Reset()` throws
    `NotSupportedException` (IL 1734-1778, note `@18032C750` marks the lost
    exception-message ctor argument; IL_0013-002c `newobj NotSupportedException;
    throw`), both `Current` getters return `<>2__current`, and the recovered ctor
    IL (lines 201-224) calls `Dispose()` before assigning `<>1__state` — preserved
    verbatim (`((IDisposable)this).Dispose()`; Dispose is empty so this is a
    no-op; Cpp2IL artifact of the standard Roslyn iterator ctor).
- **`<Blocked>d__22::MoveNext` (IL 1869-2504, RVA 0x21481c)**:
  - state 0: `<>8__1 = new DisplayClass22_0()` (IL_0014, store IL_0028),
    `<>8__1.<>4__this = <>4__this` (IL_0060), `<>8__1.spot = DoorSpotImage()`
    (IL_01e6), `<>8__1.ownSprite = spot != null ? spot.sprite : null`
    (IL_01f6-0205), `sprite = FacingDoorSprite()`, `if (spot != null && sprite !=
    null) spot.sprite = sprite` (IL_0365-036e), `if (playerManager != null &&
    !string.IsNullOrEmpty(doorSpotKey)) playerManager.ShowPlayer(doorSpotKey)`
    (IL_0378-040c), `if (playerManager != null) { current =
    playerManager.WaitUntilArrived(); state = 1; return true; }` (IL_0416-04a7).
  - state 1 (IL_04ac-...): `state = -1`; then `if (dialogueManager != null) {
    OnDialogueEnd = <>8__1.<Blocked>b__0; ShowDialogue(dialogue); } else
    TurnAway(spot, ownSprite); return false` — IL_0501-0540 null check,
    IL_054a-0561 Action construction for `<Blocked>b__0`, IL_0577-0582 null check
    and lost assignment (see 2.4), `ShowDialogue` at IL_05cc (line 2409),
    `TurnAway` call in the else branch (IL_0630 region), final `return false`.
  - same iterator plumbing: empty `Dispose` (RVA 0x2986), `Reset` throws
    `NotSupportedException` (IL 2526-2570), Current getters return
    `<>2__current` (IL 2506-2524, 2572-2590).
- **`<WaitForMove>d__20::MoveNext` (IL 2660-2897, RVA 0x214fc0)**:
  - state 0: `state = -1; current = null; state = 1; return true;`
  - state 1: `state = -1; limit = Time.time + mapManager.moveDuration + 1f;`
    (IL_006x-00bx `Time.get_time`, `MapManager::get_moveDuration` region + `1f`)
  - loop: `while (mapManager.blockingImage != null &&
    mapManager.blockingImage.activeSelf && Time.time < limit) { current = null;
    state = 2; return true; } return false;` (IL_00f0.. region, `blockingImage`
    getters, `activeSelf`, `Time.get_time` compare).
  - empty `Dispose` (RVA 0x2988), `Reset` throws `NotSupportedException`
    (IL 2919-2963), Current getters return `<>2__current` (IL 2899-2917,
    2965-2983).
- Explicit interface `IEnumerator.MoveNext()` forwarding to the private
  `MoveNext()` is the same Roslyn/ILSpy shim needed because the IL declares
  `private final virtual bool MoveNext()` with `.override
  System.Collections.IEnumerator::MoveNext`; `IEnumerable`/`IEnumerator<bool>`
  not involved (the iterators are non-generic `IEnumerator`, returning `object`).

### 2.3 Cpp2IL damage handled

All baseline errors were Cpp2IL expression loss (object-typed locals compared to
int, `++` on object, invalid casts, pointer junk, decompiler note calls). The
reconstruction replaces them with the typed statements above; the delivered files
contain 0 occurrences of `//IL_`, `NoteDecompilerIssue`, `Method not found @`,
`Cpp2IL` or `NotImplementedException` (verified by the scan in
`compile_excerpt.txt`). Trailing "Warning: Method ends with non empty stack"
notes (IL lines 1710, 2502, 3501, 3996, 1774, 2566, 2959) are Cpp2IL artifacts and
were dropped.

### 2.4 Lost IL — HYPOTHESIS items and evidence-backed blockers

1. **`<BargeIn>d__18::MoveNext` state 0, DisplayClass `<>4__this` store lost**
   (IL_0903-0956, lines 1080-1120). The IL allocates `DisplayClass18_0` and stores
   it into `<>8__1` (IL_0917), then computes `<>8__1` twice with no store of
   `<>4__this`; however `<BargeIn>b__1` (lines 58-79) dereferences
   `<>8__1.<>4__this` to clear `_busy`. HYPOTHESIS: `<>8__1.<>4__this =
   <>4__this;` right after the allocation. (No other way for the closure to reach
   the gate; `<BargeIn>b__0` only touches `closed`.)
2. **`<BargeIn>d__18::MoveNext` state 0, `womenRoomBargedDay` assignment lost**
   (IL_09b0, line 1134: `Unmanaged memory load: [v366 @ rcx_v7
   (UnityEngine.Component)+24]`; also `ldloc 19; pop` at IL_06dc line 1132-ish
   region). HYPOTHESIS: `p.womenRoomBargedDay = p.daysSinceArinArrived;`.
   Evidence: `PlayerData` field layout in the recovered metadata
   (`playerName` 0x10, `currentYear` 0x18, `currentMonth` 0x1c, `currentDay` 0x20,
   `daysSinceArinArrived` 0x24) and the only other uses of `womenRoomBargedDay`
   in this class (`OnClicked` IL_0168 `clt 0` and IL_021c vs `daysSinceArinArrived`)
   and its `-1` initial value elsewhere in the tree; the `+24` offset load is
   `daysSinceArinArrived` and the store destination was dropped.
3. **`<BargeIn>d__18::MoveNext` state 3, hidden-list restore** (IL_0137 line 494:
   `Method not found @18101C140`, followed by enumerator setup; loop at
   IL_0fb5-01a9 and IL_0feb-1004 with `List<GameObject>.Enumerator` layout,
   `GetEnumerator`/`MoveNext`/`Dispose` tokens; `SetActive(true)` at IL_0195).
   HYPOTHESIS: `foreach (GameObject item in hidden) item.SetActive(true);`
   (the call at 0x18101C140 is the missing `List<GameObject>.GetEnumerator`).
4. **`<Blocked>d__22::MoveNext` unmanaged field loads** (IL_037d, 03ac, 03f4,
   041b, 044a, 046f, 0501, 0525, 056b, 0595, 05ba, 0669 — lines 2218-2458; also
   IL_0131 line 2035): `[v32 @ rdi_v1 (UnityEngine.Component)+28/+30/+48]`.
   Resolved from context and the class's declared fields (il.txt lines 2999-3058):
   `+28` = `playerManager` (compared against null with
   `UnityEngine.Object::op_Inequality`, then `WaitUntilArrived()` and
   `ShowPlayer(doorSpotKey)`), `+30` = `dialogueManager` (null compare,
   `OnDialogueEnd` store, `ShowDialogue`), `+48` = `doorSpotKey` string
   (`IsNullOrEmpty` and `ShowPlayer` argument). HYPOTHESIS on the exact offsets,
   but the field identities are forced by the signatures of the calls at each
   site.
5. **`<Blocked>d__22::MoveNext` state 1, OnDialogueEnd store lost** (IL_054a-0595,
   lines 2367-2403: `ldc.i4 0; pop`, Action from `<>c__DisplayClass22_0::<Blocked>b__0`
   constructed into loc45, then `ldloc 45; pop` replaced by a note string at
   IL_0595). HYPOTHESIS: `dialogueManager.OnDialogueEnd = <>8__1.<Blocked>b__0;`
   before `dialogueManager.ShowDialogue(dialogue)`. Evidence: `<Blocked>b__0`
   (lines 111-178) restores the door spot sprite and clears `_busy`, and is the
   only reason DisplayClass22_0 exists.
6. **`SpotKey` substring start argument lost** (IL_0115-0127, lines 3852-3858:
   `playerKey`; note `Unmanaged memory load: [v224 @ rax_v17+10]`; `ldc.i4.0;
   conv.i; call String::Substring(int32)`). The preceding IL evaluates the literal
   `"WL12_"` into loc13 and performs its null check (lines 3831-3838), which is
   the C# `"WL12_".Length` operand; the `get_Length` call was dropped and replaced
   by the `ldc.i4 0` placeholder. HYPOTHESIS: `playerKey.Substring("WL12_".Length)`
   (= 5, consistent with the `StartsWith("WL12_")` guard and the `"WL345_"` prefix);
   using the placeholder 0 would produce `WL345_WL12_1` and is not plausible given
   the guard.
7. **`FindStandingCG` inlined in `<BargeIn>d__18::MoveNext`** (IL_02fa-0493):
   Cpp2IL inlined the static scan; the reconstruction calls the class's own
   `FindStandingCG()` (IL 3547-3699, RVA 0x139e54), which contains the identical
   scan. Not a lost-IL item, only a de-inlining.
8. **IL2CPP/Cpp2IL null-check throw blocks**: many `ceq 0; brtrue <block that does
   newobj NullReferenceException; throw>` sequences (e.g. IL_01b3-01cb, IL_02b0,
   IL_0421, IL_0f7b) are IL2CPP's inlined null checks, not original `if`
   statements. Reconstructed as direct member accesses (no explicit null check).
9. **`Debug.Log`/`Debug.LogWarning` strings**: exact literals verified at il.txt
   lines 869/873/881/884/887 and 1660/794/787/1662 (see 2.2). The `Debug` alias is
   `UnityEngine.Debug` (`UnityEngine.CoreModule`).
10. **Not reconstructable / external**: no original Windows `GameAssembly.dll` was
    available on this RDP; lost constructor argument setup for `CommandRegistry`
    (`0x18044ED40`) and lost native targets (`0x18101C140`, `0x18032C750`) are
    documented above as HYPOTHESIS (marked with `// HYPOTHESIS (...)` comments at
    the exact statements in the delivered sources). They are not stubs or
    placeholders: each is the minimal behaviour consistent with the surviving IL
    and the cross-referenced call signatures.

### 2.5 Verification commands

- Baseline: `python C:\taming\tools\compile_real.py --src C:\taming\work --log
  C:\taming\work_base_a27.log --json C:\taming\work_base_a27.json`
  -> errors=13872, files_with_errors=134, files_zero_error=254,
  files_zero_error_zero_markers=231; CommandRegistry 46/186, WomenRoomGate 42/77.
- After: `python C:\taming\tools\compile_real.py --src C:\taming\sub_a27 --log
  C:\taming\sub_a27_wrg.log --json C:\taming\sub_a27_wrg.json`
  -> errors=13784, files_with_errors=132, files_zero_error=256,
  files_zero_error_zero_markers=233; CommandRegistry 0/0, WomenRoomGate 0/0;
  no other per-file error or marker count changed.
- Marker scan on the delivered files: `//IL_`=0, `NoteDecompilerIssue`=0,
  `Method not found @`=0, `Cpp2IL`=0, `NotImplementedException`=0 for both.
- Full raw compile JSONs are committed as `evidence/before.json` and
  `evidence/after.json`; the readable summary is `evidence/compile_excerpt.txt`.
