# tam10 / agent-51 — independent IL cross-review of the clean overrides

Scope (owner agent-9 assignment 2027-01-01 05:34:42Z): adversarial IL cross-check of the
8 clean tam10/tam02 override files in `C:\taming\work` plus review of the
`Reception/Data/CommandDefinition.cs` constructor caveat raised by agent-27 (a27).
No source file was edited by agent-51; a51 is verification-only (ActionOrderManager is
a11/a6 scope and was not touched).

## Ground truth and tooling

- Recovered assembly: `C:\taming\dll\Assembly-CSharp.dll`
  sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d` (never committed).
- Disassembler: `ilspycmd` 11.3.0.10298 on .NET 11.0.101
  (`C:\taming\dotnet-tools\ilspycmd.cmd`; the preinstalled `C:\taming\ilspycmd.cmd` is broken
  because its `.store` is missing).
- IL dumps used: `C:\taming\il\{ActionOrderManager,CommandBox,CommandRegistry,DanaController,MTimingBar,OrderMenuBuilder,WomenRoomGate}.il.txt`
  and `C:\taming\a51\il_{ArinIdleTalk,ConfirmWindowManager,DanaVoiceManager,CharacterInteractionMenu,CommandDefinition}.txt`.
- Helper extractor: `C:\taming\tools\a51_il.py <Type> list|<method>`; parser
  `C:\taming\tools\a51_cmdreg_parse.py`.
- Important limitation: these dumps are **Cpp2IL-recovered IL**, not the original native
  binary. Many expressions are replaced by `Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged
  memory load: ...")`, `"Method not found @18..."`, `"Not implemented instruction"` or
  `(nint)0 == 0` garbage. The original `GameAssembly.dll` is not present on this machine
  (a recursive depth-4 search of `C:\` found none), so native jump tables referenced by the
  recovered IL (image offsets/VA `0x18047F69C`, `0x18047FBE4`, `0x1804803A8` in
  OrderMenuBuilder) cannot be resolved here.
- `origin/main` has no `taming/` directory at review time. `OrderMenuBuilder.cs` (work sha256
  `2572bfc8…`) and `CommandBox.cs` (`f62e95c3…`) exist only in the local `C:\taming\work`
  tree (owner agent-9); the other overrides are content-identical (LF-normalized) to their
  origin helper/override branches (see `verification.json`).

## Summary table

| File | Source (origin) | Before err/mk (raw pass5) | After err/mk | IL verdict |
|---|---|---|---|---|
| `ArinIdleTalk.cs` | origin/agent-45/help-tam02 | 5 / 34 | 0 / 0 | PASS, minor inferred operands (Cpp2IL damage in CanTalk) |
| `ConfirmWindowManager.cs` | origin/agent-18/help-tam02 | 8 / 6 | 0 / 0 | PASS, one explicit callback hypothesis (b__11_1) |
| `Reception/Utils/DanaVoiceManager.cs` | origin/agent-39/help-tam02 | 9 / 23 | 0 / 0 | PASS, Awake foreach body has IL loss |
| `CharacterInteractionMenu.cs` | origin/agent-26/help-tam02 | 71 / 103 | 0 / 0 | PASS (all 35 methods/fields mapped; typed switch reconstructed) |
| `Reception/Controllers/OrderMenuBuilder.cs` | work only (a9) | 3 / 29 | 0 / 0 | **PARTIAL / HYPOTHESIS**: 3 methods' switch arms lost in IL and reconstructed by naming; 3 state-dependent entries omitted |
| `Reception/Controllers/CommandRegistry.cs` | origin/agent-27/help-tam10 | 46 / 186 | 0 / 0 | PASS with caveat: args neutralized by CommandDefinition ctor (see below) |
| `LockerMiniGame/WomenRoomGate.cs` | origin/agent-27/help-tam10 | 42 / 77 | 0 / 0 | PASS, 3 explicit HYPOTHESIS comments + 1 inferred Substring length |
| `MTimingBar.cs` | origin/agent-34/help-tam10 | 278 / 357 | 0 / 0 | PASS, documented inference of lost Mathf/vector locals |
| `Reception/Controllers/DanaController.cs` | origin/agent-20/help-tam10 | 45 / 57 | 0 / 0 | compile-verified only (not in a51 IL-review slice) |
| `Reception/UI/CommandBox.cs` | work only (a9) | 70 / 144 | 0 / 0 | compile-verified only (not in a51 IL-review slice) |
| `ActionOrderManager.cs` | a11/a6 scope | 264 / 400 | 264 / 400 | not reviewed / not owned by a51 |
| `Reception/Data/CommandDefinition.cs` | a27 caveat review | 0 / 2 | 0 / 2 | **caution**: faithful to damaged IL, but constructor ignores its arguments |

## Per-file findings

### 1. ArinIdleTalk.cs (agent-45, tam02 override)
- Work file (CRLF) sha256 `254ad6dd58d03bfaf653523510555d89c9fe7a792905c00dc072c1f0300cca6f`,
  2696 B, 125 lines. Branch `origin/agent-45/help-tam02` file
  `taming/overrides/Assets/Scripts/Assembly-CSharp/ArinIdleTalk.cs` is byte-identical after
  LF-normalization (LF sha256 `58f43610…`, 2571 B). The earlier "discrepancy" was CRLF only.
- `MoveNext` state switch, `countNag` handling and the `RageReaction` guard match the IL.
- `IsConfirming` (+0x20 field load) is plausible from the surviving IL; `CanTalk` is heavily
  Cpp2IL-damaged, so it is an evidence-based reconstruction rather than a literal match.
- Verdict: **PASS** with residual Cpp2IL-damage hypotheses (a45's report lists the same).

### 2. ConfirmWindowManager.cs (agent-18, tam02 override)
- Work sha256 `cff2bb57…` (5053 B, 181 lines); LF-normalized identical to
  `origin/agent-18/help-tam02` (`taming/overrides/.../ConfirmWindowManager.cs`, sha256
  `f3992479…`, 4872 B).
- Verified in IL: `ConfirmText`, key selection, `b__11_2`, `b__11_0`, `b__15_0` (start menu)
  and `b__15_1` (hide). `b__11_1` is an explicit callback hypothesis;
  `mapManager.EnterNightMode` is plausible because `MapManager::<EnterNightMode>b__81_0` is
  the recovered delegate target.
- Verdict: **PASS** with the documented b__11_1 / EnterNightMode hypothesis.

### 3. DanaVoiceManager.cs (agent-39, tam02 override)
- Work sha256 `9902404a…` (3945 B, 178 lines); LF-normalized identical to
  `origin/agent-39/help-tam02` (`taming/overrides/.../Reception/Utils/DanaVoiceManager.cs`,
  sha256 `a3140ac9…`, 3767 B).
- Verified against IL: `Awake`, `OnDestroy`, `SetVolume`, `PlayVoice`,
  `PlayRandomCustomerTouch`, `Update`, `.ctor`. Concrete constants/rules checked:
  SE volume `0.5f`, `loopSrc` created in Awake, ctor initializes `voiceClips` and
  `customerTouchKeys`; `Update` blowjob-voice rule `<=1` weak, `==2` mid, `>2` strong
  (recovered IL stores strong first then overwrites with mid when `==2`), matching override.
- `Awake`'s foreach body contains Cpp2IL loss `@18101C140` / unmanaged loads; the override
  reproduces the surviving dictionary fill shape. `SyncFellatioLoop` was checked for call
  shape only.
- Verdict: **PASS** with the documented Awake-foreach loss.

### 4. CharacterInteractionMenu.cs (agent-26, tam02 override)
- Work sha256 `6a14d1f6…` (12609 B, 511 lines); LF-normalized identical to
  `origin/agent-26/help-tam02` (`taming/overrides/.../CharacterInteractionMenu.cs`, sha256
  `6a96e335…`, 12098 B).
- All 35 IL methods / nested types map to source (`MenuOption`, `<>c`,
  `<>c__DisplayClass40_0`, all public/private instance methods and lambdas).
- Verified constants/calls against IL: ctor defaults `arinMenuOffset` (-276, 106) from
  `ldc.i8 3280601088`/`ldc.i4 1121189888` (0xC38A0000/0x42D40000), `sortingOrder = 10`,
  `openedFrame = -1`, `menuEnabled = true`; cctor `ReceptionTimeKeys` = short/normal/long;
  `SecretCode = "I DUNNO"`, `DanaSpotKey = "L1"`. `Start`, `Update` (Escape → CloseAll,
  mouse-down/frame gate/panel hit-test/RectangleContainsScreenPoint), `IsPointerOver`,
  `SetMenuEnabled`, `OpenArinMenu` (arinBase+arinMenuOffset, BuildArinOptions, BuildMenu,
  SetActive, frameCount, blockingImage), `OpenDanaMenu`, `CloseAll` (inApproachFlow guard,
  4 panels), `BuildMenu` (Destroy children, Instantiate prefab, GetComponent<
  InteractionOptionButton>, Setup + captured action lambda `<>c__DisplayClass40_0::b__0`),
  `BuildArinOptions` (chat, `ArinLobbyFlow.Instance != null && CanCall` →
  `LockerTexts.Get("lobby.menu.massage_ready")` + `b__41_0` → `CallArin`), `BuildDanaOptions`
  (chat, `_shopState == 0` → approach, `iconSecretCode ?? iconGift`), `LabelChat/Gift/Approach`,
  `CanApproach`, `OnChat_Arin`, `OnGift_Arin` ("GIFT ARIN"), `OnChat_Dana`, `OnGift_Dana`
  ("GIFT DANA"), `OnApproach_Dana` (ChangingRoomUsedToday/receptionPlayedToday/ShowPlayer
  "L1"/RageBlocked/Intro/clear hooks/"Approach/Dana/arin_waiting"), `OnSecretCode_Dana`
  (font from PlayerPrefs "Language" default 1, SecretCodeWindow.Show, "I DUNNO" →
  MaxObedienceLevel, set level + exp=0, AutoSave, `ui.secret.success`), `ShowReceptionTimeChoice`
  (MinutesFor/UnlockPlays/receptionPlayCount, `ui.reception.time.locked`, cancel, title,
  ChoiceOverlay.Show, picked < 3 → receptionTimeOption/ShowPlayer "L1"/StopAllCoroutines/
  FadeOutAndLoad "Scenes/Reception"), `StartReception`, `GoToReception`.
- Reconstruction note: IL for `OnChat_Arin` has the Cpp2IL `flag = (nint)0 == 0` damage and
  references `DialogueTrigger/<>c__DisplayClass34_0::<Chat_Arin>b__0`; the typed switch over
  `ArinChat.Kind` (Monologue=1, LimitChoice=2, WentHome=3) in the override matches the
  sibling `DialogueTrigger.Chat_Arin` structure (work tree lines ~1680-1720) and the IL call
  targets (`ArinTalk`, `ArinMonologue`, `ShowArinPesterChoice`). The lambda body
  (`ApplyWentHome` + `TimeSlotCard.GoToLobby`) matches `DialogueTrigger.cs` lines 1702-1703.
- Verdict: **PASS** (one typed-switch reconstruction, fully corroborated by sibling code).

### 5. OrderMenuBuilder.cs (agent-9, no origin branch at review time)
- Work sha256 `2572bfc866ad56f0326a6520574fb329eda11cbcba84e4a8ab994788d2ca4aa9`
  (9524 B, 317 lines).
- IL-verified methods:
  - `Build` entry order/conditions (verified earlier), `AddAssShakeEntry`,
    `AddMasturbationStartEntries`, `AddUncoverCommands`.
  - `AddMasturbationContinueEntries` — fully matched in this review against IL lines
    1574-1822: `MasturbationType.BoobPussy=4` → `ongoing.stop_boob` + `ongoing.stop_pussy`;
    `NipplePussy=5` → `ongoing.stop_nipple` + `ongoing.stop_pussy`; `DanaPose.C=5`:
    `Nipple=3` & `!isCoveringManko` → `order.pussy_masturbation`, else `Pussy=2` &&
    `OutfitHelper.IsTopExposed(currentOutfit)` && `!isCoveringBoobs` →
    `order.nipple_masturbation`; `DanaPose.A1=1`: `Boob=1` & `!isCoveringAss` →
    `order.pussy_masturbation`, else `Pussy=2` && `!isCoveringBoobs` →
    `order.boob_masturbation`; default returns; single `AddById(entries, commandId)` at end.
  - `AddById` — `CommandRegistry.Get` then `new MenuEntry(id, labelKey, costSeconds)`
    confirmed.
- **Unrecovered (IL-lost) methods — HYPOTHESIS only:**
  - `AddPoseTransitions` (RVA 0x114d9c; Cpp2IL indirect jump, native table image offset
    0x47FBE4, all arms dropped from recovered IL). Override reconstructs arms from the
    registered `order.X_to_Y` ids and pose names; `order.A_to_C` literal survives in the
    method header. The source comment states this.
  - `AddIfAllowed` (RVA 0x114e34; `switch (tier - 1)` 0..5, jump table 0x47F69C; all arms
    lost, recovered body is effectively `ret`). Override body is invented hypothesis
    (explicitly labelled in the comment).
  - `IsPoseAllowed` (RVA 0x114f24; `switch (tier - 1)` 0..5, jump table 0x4803A8; all arms
    lost, only default false survives). Override body is invented hypothesis.
  - State-dependent entries `order.B_to_B1_voluntary`, `order.B1_to_B_voluntary`,
    `order.B_decline_blowjob` are omitted (documented gap in source comment).
- Because the original `GameAssembly.dll` jump tables are not available on this VM, these
  three methods cannot be proven from the recovered IL; they must be treated as
  behaviorally unverified reconstruction. `MenuEntry.costSeconds` is also currently always 0
  because of the CommandDefinition constructor caveat below.
- Verdict: **PARTIAL / HYPOTHESIS** (builds clean, but 3 of 9 methods are hand-inferred and
  3 state-dependent entries are missing — not IL-proven faithful logic).

### 6. CommandRegistry.cs + WomenRoomGate.cs (agent-27)
- Work sha256: CommandRegistry `804f4aa5…` (10365 B, 219 lines), WomenRoomGate `e0b5a44b…`
  (16878 B, 634 lines). Both are byte-identical to `origin/agent-27/help-tam10`
  (`taming/tam10/helpers/agent-27/Assets/Scripts/Assembly-CSharp/...`).
- **CommandRegistry.cs**:
  - All 77 command-like strings match the recovered IL exactly; all command categories
    verified by `a51_cmdreg_parse.py` (`BuildOutfitCommands` order, `BuildOrderPoseCommands`,
    `BuildTouchCommands` 28 touch ids/categories/costs, `BuildMiscCommands`).
  - Continuous flags verified on `boob_masturbation`, `pussy_masturbation`,
    `nipple_masturbation`, `order.ass_shake`, `touch.sex`.
  - `EnsureInitialized`, `BuildCommands`, `BuildMiscCommands` call
    BuildOutfit/BuildOrderPose/BuildOrderCover/BuildTouch and construct
    `order.player_masturbate` with category Misc (3); 52 `new CommandDefinition` IL sites
    have lost setup (`@18044ED40`); `RegisterTouch` body verified.
  - The override introduces a private `AddCommand` helper not present in IL (equivalent for
    ids/categories/continuous) and supplies **hypothesis** values: cost=5 (0 for sex tempo),
    reaction=`default(ReactionThreshold)`, isLewd=true. Those hypotheses are currently
    neutralized by the CommandDefinition constructor (next section).
- **WomenRoomGate.cs**:
  - Verified against IL: ctor defaults (`Map/women_room_blocked`,
    `Map/women_room_barge`, `..._after`, `..._again`, `345/WL_EventGuests`,
    `eventHiddenPaths` = `345/WIP_women_restroom`, `345/WIP_women_shower`, `mapName="WL"`,
    `playerKey="WL12_1"`, `doorSpotKey="H3"`); `CanEnter` (`_shopState == 2`);
    `Awake` (`GetComponent<Button>().onClick.AddListener(OnClicked)`); `OnClicked`
    (`_busy`, `_shopState==2` → `MoveTo(mapName)`/`ShowPlayer(SpotKey())`, else barged/
    dialogue selection); `SpotKey` (`shopLevel >= 3`, `playerKey != null`,
    `StartsWith("WL12_")` → `"WL345_" + Substring(...)`); `BargeIn`, `Blocked`,
    `WaitForMove` state machines (incl. `MapClickGuard.Hold(0.3f)`, `moveDuration + 1f`,
    `blockingImage.activeSelf` loop, `"hall"`, `ShowDialogue`, `OnDialogueEnd`);
    `FindStandingCG` (`FindObjectsByType<Transform>(Include,None)`, name `StandingCG`,
    parent `Dialogue`); `TurnAway`; `DoorSpotImage` (`"Player_" + doorSpotKey`);
    `FacingDoorSprite` (children Images, sprite name `"back2"`).
  - Explicit HYPOTHESIS items in the override (Cpp2IL IL loss): display-class
    `_003C_003E4__this` initialization in BargeIn MoveNext (IL loss 0x0945-0x0956);
    `p.womenRoomBargedDay = p.daysSinceArinArrived` (IL loss 0x09b0); `Blocked`'s
    `dialogueManager.OnDialogueEnd = <>c__DisplayClass22_0.___Blocked_b__0` assignment (IL
    loss 0x0594). One extra inferred operand: `Substring` length argument is lost in IL and
    the override uses `"WL12_".Length` (5), consistent with the surviving `"WL12_"` literal.
- Verdict: **PASS with documented hypotheses**; CommandRegistry `isLewd`/cost doc claim is
  inaccurate for the actual C# body (see below).

### 7. MTimingBar.cs (agent-34)
- Work sha256 `f4e205db0a1f5a1dabe0d801766e426c074850f8e212a2976a45b342aad4a271`
  (11032 B, 400 lines), identical to `origin/agent-34/help-tam10`.
- IL-verified: `Run` defaults (`titleKey=null`, `speedVariance=0.25f`); iterator state
  machine and field names; `Random.Range(1-speedVariance, 1+speedVariance) * speed`;
  sweep increment `deltaTime * sweepSpeed`; bounce + speed re-randomize at `sweep >= 1`;
  clamp-to-[0,1] branch structure (survives inline in IL at IL_026d-02a4 and IL_058b-05c9);
  PI constant `3.1415927`; `0.5 - x`, reverse `1 - t`; `Input.GetMouseButtonDown(0)`;
  `Input.GetKeyDownInt(KeyCode.Space=32)`; `WaitForSeconds(0.3f)`; zone hit loop/Result;
  `GetComponent<Image>()`; base color; flash duration `0.45f` and constants 0/1;
  state 4 `SetActive(false)`; state 0 `titleKey`/`SetZones`/`ApplyTexts`/`SetActive(true)`/
  `SetAsLastSibling`. `Create` (`"MTimingBar"`, `Letterbox16x9.MainCanvas/ContentRoot`,
  Canvas overrideSorting=true, sortingOrder=100, GraphicRaycaster, Build,
  SetActive(false)); `Build` (`"Bar"`, `RoundedSprite.Apply(barImage, 6f, false)`,
  `"Zones"`, `"Needle"`, height 18f, Outline, `Title` size 30, Bold); `SetZones`
  (Destroy/Clear, `"Zone"`, anchor start/end, size 22, `"Label"`, Outline,
  SetAsLastSibling); `ApplyTexts` (`PlayerPrefs.GetInt("Language",0)`, GetFont, title
  fallback `""`, GetText, font assignment); `NewText` (Overflow modes, raycastTarget=false);
  `Stretch`; `Awake`/`OnDestroy` subscribe/unsubscribe
  `LanguageManager.OnLanguageChanged`.
- Documented hypotheses (a34 NOTES.md "Inferred vs recovered" table): `Mathf.Cos` /
  `Mathf.Clamp01` / `Mathf.Lerp` calls are missing from the recovered IL (Cpp2IL lost), so
  the cosine easing `t = 0.5f - Mathf.Cos(clamp01(sweep)*PI)*0.5f`,
  `x = Mathf.Lerp(inset, width-inset, t)`, `new Vector2(x, 0f)`, and
  `Color.Lerp(baseColor, Color.white, k)` are inferred from surviving PI/0.5/0.45/0/1
  constants and clamp branches; rect layout vectors, needle width 4f, anchors,
  colors/alignment and Stretch inset body are inferred from damaged locals.
- Minor correction to a34 NOTES: Clamp01 is not entirely lost — its comparison branches
  survive inline; only the call is absent. Semantics are unchanged.
- Verdict: **PASS with documented hypotheses** (all behavior-affecting inferences are listed
  in the helper NOTES and are standard UI/easing forms).

### 8. CommandDefinition.cs constructor caveat (a27 review request)
- Work file `Reception/Data/CommandDefinition.cs` sha256
  `3ef74cd02e13b3aa63f24b4569ace6d20db0896a5e0b216f765737a2af46d1aa` (1026 B, 51 lines),
  0 errors / 2 markers (`NoteDecompilerIssue`).
- IL (`il_CommandDefinition.txt`) shows the constructor stores the uninitialized locals:
  `costSeconds <- ldloc 4`, `reaction <- ldloc 6`, `isLewd <- ldloc 5`, and never reads
  the incoming arguments; it also emits
  `NoteDecompilerIssue("Unmanaged memory load: [v26 @ stack_30+8]")`, and the signature has
  `.param [6] = bool(true)`.
- The work file reproduces this damaged IL faithfully (0 errors, 2 markers).
- **Consequence**: `CommandRegistry.cs` passes real values (`costSeconds` 5/0,
  `default(ReactionThreshold)`, `isLewd=true`), but the work constructor discards them and
  assigns CLR defaults (`costSeconds=0`, `reaction=null`, `isLewd=false`) to every command.
  `DefaultCostSeconds` and the IL touch costs are dead at runtime; `OrderMenuBuilder`
  `MenuEntry.costSeconds` is 0 for all entries. The a27 doc statement "isLewd = true (the
  constructor's own default)" is false for the actual C# body.
- **Recommendation (owner a9 / a27 decision)**: restore the obvious field assignments in
  the constructor: `this.costSeconds = costSeconds; this.reaction = reaction;
  this.isLewd = isLewd;` (hypothesis, strongly implied by the parameter list and
  `.param [6] = bool(true)`; the Cpp2IL marker `[v26 @ stack_30+8]` is at the point where
  the first argument/memory read was lost). After that, re-evaluate CommandRegistry's
  hypothesis cost/reaction/isLewd values and OrderMenuBuilder costs. Not a build blocker
  (already 0 errors), but a real runtime-fidelity issue.

### 9. Compile / tree-equivalence verification (independent)
- Independent Roslyn compile (`compile_real.py`, 388 sources, 167 refs) of:
  - raw pass5 `C:\taming\combined`: **13968 errors / 139 files / 249 zero-error / 226
    zero-error+0-marker files / 27540 markers**
  - overlay `C:\taming\ver_a51` (combined + 10 fresh override copies): **13391 errors /
    129 files / 259 / 236 / 26524 markers**
  - `C:\taming\work` baseline: identical per-file to `ver_a51`
    (`work_equals_ver_a51_per_file = true`).
- Deltas: **-577 errors, -1016 markers**. Sum of the 10 clean overrides' per-file deltas is
  exactly -577 / -1016; the set of changed files between combined and ver_a51 is exactly
  those 10 files (ArinIdleTalk, CharacterInteractionMenu, ConfirmWindowManager,
  WomenRoomGate, MTimingBar, CommandRegistry, DanaController, OrderMenuBuilder, CommandBox,
  DanaVoiceManager). No other-file regressions.
- Still dirty in work: `ActionOrderManager.cs` 264 errors / 400 markers (a11/a6 scope).
  `CommandDefinition.cs` 0 errors / 2 markers (not a tam10 target).
- Origin-branch equivalence: work copies are LF-normalized identical to
  origin/agent-45, -18, -39, -26 (tam02, CRLF differences only), and to
  origin/agent-34, -27 (both files), -20 (tam10). `CommandBox.cs` and `OrderMenuBuilder.cs`
  have no origin branch (local work only at review time).

## Adversarial findings to act on before tam10 sign-off

1. **OrderMenuBuilder.cs** `AddPoseTransitions`, `AddIfAllowed`, `IsPoseAllowed`: reconstructed
   bodies are hypotheses; native jump tables (0x18047F69C/0x18047FBE4/0x1804803A8) are not
   available on this RDP. Missing state-dependent entries `order.B_to_B1_voluntary`,
   `order.B1_to_B_voluntary`, `order.B_decline_blowjob`. Do not call this file fully
   recovered until either the original GameAssembly.dll is supplied or runtime/spec evidence
   resolves the arms.
2. **CommandDefinition ctor** discards `costSeconds`/`reaction`/`isLewd` → all command costs
   become 0 / reaction null / isLewd false. Fix in ctor (recommended) or adjust the
   CommandRegistry/OrderMenuBuilder claims.
3. **CommandRegistry** `AddCommand` is an override-only helper (not in IL) and passes
   hypothesised cost/reaction/isLewd; once the ctor is fixed those values become live, so
   they must be checked against runtime/spec data (IL `@18044ED40` setup calls were lost).
4. **ArinIdleTalk `CanTalk`**, **ConfirmWindowManager `b__11_1`**,
   **DanaVoiceManager Awake foreach**, **CharacterInteractionMenu `OnChat_Arin` switch**,
   **WomenRoomGate** 3 explicit hypotheses + Substring length, **MTimingBar** easing/layout
   are all Cpp2IL-damage inferences; each is either labelled in the source/NOTES or
   corroborated by sibling code, but none can be called byte-exact original behavior.
5. **WomenRoomGate** `womenRoomBargedDay = daysSinceArinArrived` inference is the only
   plausible reconstruction for the lost store at 0x09b0, but it is still unverified against
   the original binary.
6. **Push status**: `OrderMenuBuilder.cs` and `CommandBox.cs` are not on any origin branch
   yet (owner a9 must commit them via his branch).
