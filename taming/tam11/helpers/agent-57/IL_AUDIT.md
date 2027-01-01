# tam11 — agent-57 independent IL audit (owner tip `5478b0fc`)

## Scope and method

- Recovered artifact: `Assembly-CSharp.dll`, 3,724,800 bytes, SHA-256
  `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`
  (re-hashed on agent-57 with `Get-FileHash` and Python `hashlib`; matches
  `taming/tam11/MANIFEST.json`).
- IL produced with `ilspycmd` 11.3.0.10298 (`-il -t <Type>`) into
  `C:\taming\a57\il\*.il.txt` for all ten tam11 types (HintTooltip type is
  `WRMY.Lobby.HintTooltip`) plus helper scripts for method-RVA extraction,
  string scanning and literal comparison.
- No native `GameAssembly.dll` or runtime capture was available on agent-57.
  Statements marked "verified" below are from the managed DLL IL/metadata or
  the recovered string table (#US, UTF-16 scan of the DLL). Unrecovered
  operands are checked to be labelled `HYPOTHESIS`/`UNRECOVERED` in the
  override source and in `MANIFEST.json`.
- Independent compile results are in `COMPILE_EVIDENCE.json`; owner files at
  `5478b0fc` were extracted with `git archive` and compiled on agent-57's own
  harness (baseline 13,968 errors reproduced exactly).

## Per-file results

### 1. GambleRoulette.cs (5258 B, `918f6f65…`)

- Verified from IL: `.ctor` 0x607d0 defaults 0.25 / 2.8 / 4 / 1.1 and zero
  success/fail colour defaults; `Awake` 0x603c0; `Roll` factory 0x60430;
  `PickStop` 0x60480; `SetNeedle` 0x60670; `Fade` factory 0x606ec; `SetText`
  0x60748; `Fade.MoveNext` 0x1c2bb0; success colour default zero.
- `PickStop` 0x60480 computes `min(0.02, (zoneMax - zoneMin) * 0.25)` on the
  success branch. The a42 `Max`→`Min` fix is applied correctly; the override
  uses `Mathf.Min(0.02f, (zoneMax - zoneMin) * 0.25f)`.
- `Roll.MoveNext` 0x1c2ec8 is a 101-byte stub with `state > 5` guard and lost
  indirect jump; the whole `Roll` body is explicitly labelled `HYPOTHESIS`.
- `SetNeedle` lost Vector2 local is labelled `HYPOTHESIS` (anchors
  `(x, 0.5f)` + zero `anchoredPosition`).
- **Unsupported literals:** `undress_gamble_title`, `undress_gamble_chance`,
  `undress_gamble_success`, `undress_gamble_fail` do **not** occur in the
  recovered DLL #US heap (UTF-16 scan finds no `gamble`/`undress_gamble`) and
  do not occur in `repo/data/localization/localization.json` (6 entries, 0
  `undress_gamble`). They exist only in the helper/owner override. They sit
  inside the `Roll` `HYPOTHESIS` block, but the file header phrase "the
  localized text keys" and the owner report's "localized text keys" imply they
  were recovered; they are unverified key-name guesses and should be described
  as such (runtime would display raw keys if the keys do not exist in the
  original tables).

### 2. LockerMiniGame/LockerHotspot.cs (1465 B, `cbbec6b1…`)

- Verified from IL: `OnPointerEnter` 0x138580, `OnPointerExit` 0x138680,
  `OnPointerClick` 0x138740 (409 B). Click IL checks left button
  (`button` backing field == 0), `owner != null`, then `kind` branches into
  `owner.OnHotspotHover(kind, true/false)` / `owner.OnHotspotClick(kind)`,
  with `StopAllCoroutines` + entry routine inlined in the baseline IL and a
  lost constructor operand note `@1803F2F90`.
- Owner delegates to `LockerCutscene.OnHotspotHover(kind, enter)` /
  `OnHotspotClick(kind)` and keeps the button and owner-null checks; enum
  `LockerHotspotKind { Outside=0, Locker1=1, Vent=2 }` matches metadata.
- Baseline was already 0 errors / 0 markers (compiled with an inlined
  reconstruction); the override removes private `_state` coupling.

### 3. LockerMiniGame/LockerCutscene.cs (23101 B, `928e6f47…`)

- Verified: `.ctor` 0x138040 constants `minigameScene="LockerMiniGame"`,
  `dressingRoomScene=""`, `popInTime=0.5`, `popInOffset=120`, `openTime=0.25`,
  `cut1To2Time=0.4`, `enterFadeTime=0.5`, `nutInterval=0.5`, `gotInHold=2`,
  `doorCloseFade=1`, `endHold=1.5`, `nutSfx` len 0, `nuts` len 4,
  `outOfOrderByLanguage` len 5.
- `EaseOut` 0x137f74: 0 if `t<0`, 1 if `t>1`, else `1-(1-t)^2`; owner's
  `Mathf.Clamp01` form is equivalent.
- `OnHotspotHover` 0x1374b8 matches owner (Locker1→`locker1Hover` State 2,
  Vent→`ventHover` State 3, non-enter path false).
- `OnHotspotClick` 0x1375a4: Outside→`Close()`; Vent && State 3→
  `StopAllCoroutines` + `EnterMinigameRoutine`; state is checked as field
  value 3 in the Vent branch. The Locker1 branch is flattened/unreachable in
  the recovered IL (state check lost). Owner reconstructs
  `State == Cut1` → `StopAllCoroutines` + `Cut1To2Routine`; this specific
  branch is **not labelled HYPOTHESIS** at the method (minor honesty gap;
  rest of the method matches IL).
- Nested iterator bodies: `ClearedRoutine` 0x210c0c 106 B stub
  (`HYPOTHESIS` labelled); `Cut1To2Routine` 0x211010 3059 B;
  `EnterMinigameRoutine` 0x211ca8 525 B; `FadeTo` 0x211f5c 708 B;
  `CloseRoutine` 0x210d1c 590 B; `OpenRoutine` 0x2122c4 1254 B loses the
  Vector2 static load at IL_0431–0455 and call `@1803B2060`, labelled
  `HYPOTHESIS`.

### 4. Reception/Controllers/TouchMenuBuilder.cs (3427 B, `db6f30c6…`)

- Verified: `Build` 0x11d460 is 151 B truncated IL with four invalid jump
  targets (`0x1804882CF`, `0x1804885D5`, `0x18048853B`, `0x1804882C5`), zero
  real string operands and a non-empty stack warning; the override marks the
  reconstruction `HYPOTHESIS`.
- `AddDildoMenu` 0x11d504 (176 B) contains `touch.dildo_in`,
  `touch.dildo_torment`, `touch.dildo_out` plus lost `[1829A6B9D]`;
  `AddVibeMenu` 0x11d5c0 (271 B) contains `touch.vibe_attach/torment/on/off/remove`;
  `AddById` 0x11d6dc (118 B); `IsTopExposed` 0x11d760 (66 B).
- The override's 18 `touch.*` keys include 8 from IL and 10 reconstructed
  names; all are covered by the class/method-level `HYPOTHESIS` label.

### 5–6. HeartGauge.cs / StatusHeartsUI.cs (3327 B `95580289…` / 6871 B `e2ec6b83…`)

- Verified: HeartGauge fields `frameImage`, `fillImage`, `valueText`,
  `FillTweenDuration = 5f`, `targetFill`, `targetValue`, `shownFill`,
  `shownValue`, `format`, `numberTweened`, `fillTween`; `get_ShownValue`
  0xd8558 (7 B `ldfld shownValue`).
- `StatusHeartsUI.Update` 0xdbafc reads `HeartGauge::shownValue` with `ldfld`
  at IL_0300 and IL_0426 (private cross-object IL access → CS0122 in C#). The
  override keeps `private float shownValue` + public `ShownValue` in
  HeartGauge and uses `ShownValue` in StatusHeartsUI.
- **Pair merge requirement:** HeartGauge alone against baseline
  StatusHeartsUI regresses 2× CS0122; both files must be merged together
  (owner report and MANIFEST state this; consistent with IL).
- HeartGauge `SetValue` 0xd856c has unresolved `@180433350` (inferred
  `Mathf.Approximately`, labelled) and an indirect `format(shownValue)` call;
  `OutQuad` confirmed as the 7th DOTween `Ease` member after `Unset=0`.
  StatusHeartsUI `@1803EDE40` inferred `Mathf.RoundToInt` (labelled).

### 7. WRMY/Lobby/HintTooltip.cs (6704 B, `88eb6145…`)

- Verified: `.cctor` 0x17b92c 74 B stores `CursorOffset` from
  `ldc.i4 1102053376`; `Bg` and `Ink` both come from an uninitialized Color
  local (lost constants).
- Override `Ink = (0.95, 0.96, 0.97, 1)` matches sibling
  `XwitterPage.Ink` in the tam02-reconstructed tree (corroboration only);
  `Bg = (0.10, 0.08, 0.07, 0.92)` is an explicitly labelled uncorroborated
  placeholder hypothesis.
- `Follow` is truncated; `Rounded` `@1804A2640` inferred `Sqrt` (labelled).
- The earlier comment reference to `reports/taming/tam11.md` (missing at
  `3eaa0be9`) now resolves: the owner report exists at `5478b0fc`.

### 8. WRMY/Lobby/LobbyEasterEggs.cs (17892 B, `0a0edadf…`)

- Verified: `SetUpPot` 0x15bcfc (681 B) has **no** `CreateOutline` call and
  no `PotOutline` string; #US contains `LampOutline` and
  `LobbyProps/pot_sparkle` only. IL reuses a single uninitialized `loc 15`
  for `_potPivot.anchoredPosition` / `sizeDelta` and uses uninitialized
  `loc 19` as the `CreateHit` outline argument. The a42 fix (drop invented
  outline, pass `null`) is applied correctly and labelled `HYPOTHESIS`.
- `Init` 0x15b849..: `LampHit`, `BG_Lobby`, `FlowerPot`,
  `CreateHit("LampHit", …, OnLampClick, …)`, `CreateOutline("LampOutline", …)`
  confirmed at IL_02da–0325. `"LobbyProps/lamp_outline"` is absent from DLL
  #US and is labelled in-file as "a reconstruction estimate only". The
  override comment about an exported `Resources/lobbyprops` containing
  `lamp_ptover.png`/`pot_ptover.png` could not be re-verified on agent-57
  (no original Resources export in `C:\dgps4-cache\original` here); the file
  itself calls it "candidate only, not proof".
- `.cctor` 0x15d580: `PotBase` immediates `0x44958000`=1196 and `0x44b54000`=1450
  confirmed. `FlickerSteps` values `{0.07, 0.06, 0.12, 0.05, 0.22, 0.08, 0.06}`
  confirmed via ilspy C# decompilation of the `InitializeArray`
  `<PrivateImplementationDetails>::AEDCACA1F62BCF80BBF` initializer (direct
  byte slicing at PE offset 0x23b0 is not the array bytes; the value list is
  what matters and matches).
- Field literals confirmed: `LayerWidth 3840`, `LayerHeight 2160`,
  `BreakOnClick 3`, `WobbleAngle 6`, `WobbleTime 0.6`, `WobbleCycles 2.5`,
  `LampScoldOnClick 3`, `LampComboGap 3`, dialogue keys `Lobby/pot_broken`,
  `Lobby/pot_leave_it`, `Lobby/lamp_arin`, `Lobby/lamp_dana`,
  `Lobby/lamp_self`, `Lobby/lamp_stop` (all present in DLL #US).
- `.cctor` notes `Unmanaged memory load: [181F45560/45590/45490]` confirm
  `LampBox`/`PotBox`/`SparkleBox` native statics are unrecovered; override
  labels them `UNRECOVERED`. `ToLocal` is a stub.

### 9. WRMY/VersionLabel.cs (8080 B, `e4aeef7d…`) — new at `5478b0fc`

- Verified method map: `Boot` 0x1452d0 (313 B), `OnSceneLoaded` 0x145418
  (227 B), `AddStartMenu` 0x145508 (416 B), `AddDesktop` 0x1456b4 (294 B),
  `Find` 0x1457e8 (539 B), `Create` 0x145a10 (1439 B), `OnEnable` 0x145fbc
  (7 B), `Refresh` 0x145fd0 (399 B), `.ctor` 0x14616c (7 B), `.cctor`
  0x146180 (49 B).
- `.cctor` 0x146180: `StartInk` and `StartShadow` are stored from
  `ldc.i4.0 conv.i` after notes `Unmanaged memory load: [181F44C90]` and
  `[181F45310]`; `TaskbarInk` is stored from uninitialized `loc 0` Color
  (IL_0027). All three color constants are lost. The owner static constructor
  uses agent-36's chat hypotheses `(0.3059, 0.1647, 0.0667, 1)`,
  `(0, 0, 0, 0.5)`, `(1, 0.9333, 0.8824, 1)` and labels them explicitly
  `UNRECOVERED HYPOTHESIS` / NOT runtime-verified. Correct handling.
- `Boot`: `sceneLoaded` remove + add of `OnSceneLoaded` (UnityAction
  construction), `SceneManager.GetActiveScene()`, `IsValid()`/`isLoaded`
  guards, `"StartMenu"`→`AddStartMenu`, `"Lobby"`→`AddDesktop`. Verified.
- `OnSceneLoaded`: same dispatch. Verified.
- `OnEnable`: calls `Refresh()`. Verified.
- `AddStartMenu`: `Find(scene, "LicenseButton", null)`; non-null transform and
  non-null parent; `Create(parent, 24, <uninitialised local 18 Color>,
  ldc.i4.8 TextAnchor.LowerRight)`; `label.transform` type-checked cast to
  `RectTransform`; `pivot`/`sizeDelta`/`anchoredPosition` all read the same
  uninitialized `loc 16 Vector2`; `AddComponent<Shadow>()`;
  `effectColor` from uninitialized `loc 18 Color`; `effectDistance` from
  `loc 16`; else warning `[VersionLabel] StartMenu: LicenseButton not found.`
  Owner maps the colors to `StartInk`/`StartShadow` and layout to
  `Vector2.zero`, both labelled `HYPOTHESIS`. Verified.
- `AddDesktop`: `Find(scene, "Desktop", "PC")`; `Create(desktop, 30,
  <uninitialised Color>, ldc.i4.4 TextAnchor.MiddleCenter)`; same shared
  uninitialized `loc Vector2` for `pivot`/`sizeDelta`/`anchoredPosition`;
  else warning `[VersionLabel] Lobby: PC/Desktop not found.` Owner maps to
  `TaskbarInk`/`Vector2.zero` labelled `HYPOTHESIS`. Verified.
- `Find`: `Resources.FindObjectsOfTypeAll<Transform>()`; loop skips null;
  reads `transform.gameObject.scene`; lost call `@181BBCFA0` takes the object
  scene and the requested scene and yields the continue boolean; compares
  `transform.name` to `name`; if `parentName != null` checks
  `transform.parent != null` and `parent.name == parentName`; returns first
  match; else null. (IL also contains an `IndexOutOfRangeException` artifact
  from flattened indexing.) Owner's `objectScene != scene` filter is labelled
  `HYPOTHESIS` and fits the operand shape. Verified.
- `Create`: `parent.Find("VersionLabel")`; if existing, `Destroy(existing.gameObject)`;
  `new GameObject("VersionLabel", typeof(RectTransform), typeof(Text))`;
  `transform` cast to `RectTransform`; `SetParent(parent, false)`;
  `anchorMax` and `anchorMin` both receive the same uninitialized `Vector2`
  (IL_035d/036f); `GetComponent<Text>()`; `set_fontSize`;
  `Unmanaged memory load: [v604 @ r8_v13 (Il2CppClass<UnityEngine.UI.Text>)+2A8]`;
  `set_color`; `set_alignment`; `horizontalOverflow = 1` (Overflow);
  `verticalOverflow = 1` (Overflow);
  `Unmanaged memory load: [v618 @ r8_v18 (Il2CppClass<UnityEngine.UI.Text>)+2D0]`;
  `raycastTarget = false`; `AddComponent<VersionLabel>()`; `_text = text`;
  `Refresh()`. Owner omits both native-class loads as `UNRECOVERED` (no
  recovered consumer), maps anchors to `Vector2.zero` as `HYPOTHESIS`, and
  adds a clean `parent == null` early return where IL has an NRE artifact;
  all noted in-file. Verified.
- `Refresh`: `_text != null`; `DataManager.instance != null` →
  `DataManager.instance.GetCurrentFont()` else null; if font == null →
  `Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")`; `_text.font = font`;
  note `Unmanaged memory load: [1829A6D04]` followed by a constant branch
  whose two arms both jump to `Application.get_version()` (no observable
  effect, owner marks `UNRECOVERED` omitted); `version =
  Application.get_version()`; `ldstr "Demo"` → `String.IsNullOrEmpty` (literal
  is non-empty, statically false) → `suffix = ""` initially, then `" Demo"`
  on the false path → `String.Concat("ver ", version, suffix)` →
  `_text.text = …`. Owner reproduces this exactly and labels the literal
  behavior with a comment. Verified.
- Verdict: all flow and literals verified; only the three lost colors, the
  lost layout/anchor vectors, the scene-filter call and the two +2A8/+2D0
  native loads are hypotheses/unrecovered, and every one is labelled.

### 10. PoseChangeTalk.cs (10680 B, `8c739cea…`) — new at `5478b0fc`

- Verified method map: `get_Instance` 0x88d1c, `Awake` 0x88d50, `OnDestroy`
  0x88d68, `TryPlay` 0x88dbc (437 B), `TalkRoutine` factory 0x88f80 (98 B),
  `TowelOffer` factory 0x88ff0 (67 B), `IsUncomfortable` 0x89040 (133 B),
  `ReplyPrefix` 0x890d4 (717 B), `RoutePrefix` 0x893b0 (342 B), `Pick`
  0x89514 (312 B), `Say` factory 0x89658 (83 B), `.ctor` 0x896b8,
  `<Say>d__14.MoveNext` 0x1d17a8 (466 B), `<TalkRoutine>d__8.MoveNext`
  0x1d1a20 (2270 B), `<TowelOffer>d__9.MoveNext` 0x1d23a4 (101 B).
- `TryPlay`: checks `playing != 0` → false; `RageReaction.Instance == null` →
  false; then note `Unmanaged memory load: [v64 @ rdi_v1
  (UnityEngine.Object)+20]` whose lifted comparison gates the false return;
  `SleepCutController.Instance != null && get_IsOpen()` → false; constructs
  `<TalkRoutine>d__8` (rage, nextPose, proceed, `<>4__this`) and
  `StartCoroutine`, returns true. Owner maps the lost `+20` load to
  `RageReaction.Instance.IsPlaying` and labels it `HYPOTHESIS` (analogy, not
  proof); second `SleepCutController` access resolved as `Instance` getter
  from surrounding null check and `get_IsOpen`. Verified.
- `<TalkRoutine>d__8.MoveNext` (0x1d1a20):
  - state-0 block (IL_059d–0620): `playing = true`; `RageReaction.IsPlaying =
    true` (`<IsPlaying>k__BackingField`) + `rage.SetUILocked(true)`. Owner
    calls `rage.BeginTalk()`; baseline `RageReaction.cs` `BeginTalk()` body is
    exactly `IsPlaying = true; SetUILocked(true);` (RVA 0x8b0c0), so this is
    equivalent and avoids private-setter CS0272. Verified.
  - `<state>5__2 = MassageStateManager.Instance.State`;
    `<hadOrder>5__3 = ArinRequest.Instance != null && CancelForNext()`;
    `<obeyedPoseOrder>5__4 = ArinRequest.Instance != null && PoseOrderObeyed`.
    Verified.
  - `"pose_change_ask_{0}"` formatted with a lost boxed value
    (`Unknown call target operand: "il2cpp_value_box"` at IL_087e); owner maps
    to `nextPose` and labels `HYPOTHESIS`. `Say(rage, false, askKey)`;
    `yield return`. Verified.
  - `DataManager.instance.nowPlayer.smChoice != 0` → `Say(rage, true,
    Pick(ReplyPrefix(state, hadOrder, obeyedPoseOrder)))`; else prefix chain:
    `obeyedPoseOrder`→`"request_pose_obey"`, `hadOrder`→
    `"request_pose_change"`, `IsDozingOrAsleep`→`"pose_change_reply_dozing"`,
    else null; then `Pick(prefix)`; if non-null → `LanguageManager.GetText`,
    if `hadOrder` → `LineFormat.Format(text, <lost @180502690 instance> +
    lost +188 string load)` (owner maps the getter to `ArinRequest.Instance`
    and the string to `ArinRequest.CancelledOrderParts`, labelled
    `HYPOTHESIS`), `ClearLine(playerText,false)`, `ClearLine(arinText,false)`,
    `ShowLineText(arinText,line)`, `yield return rage.WaitLine()`. Verified.
  - Finish block: `nextPose == 2` → `ClearLine` player + arin,
    `ReleaseDialogueFace()`, `FindFirstObjectByType<UIManager>()`, non-null →
    `SetNextButtonLocked(false)`; else `rage.Finish(true)`. Then
    `playing = (nextPose == 2)` (IL subtracts 2 and compares to 0); `proceed`
    null-check/indirect invoke (owner uses `proceed?.Invoke()` and comments
    the NRE artifact); if `nextPose == 2` → `yield return TowelOffer(rage)`;
    `ArinRequest.Instance != null` → `IssueAfterPoseChange()`. Verified.
- `ReplyPrefix` 0x890d4: all string literals verified in IL:
  `pose_change_reply_rage`, `pose_change_reply_m`, `pose_change_reply`,
  `pose_change_reply_s`, `pose_change_reply_dozing`, `request_pose_change`,
  `"_s"`, `"_m"`, `request_pose_obey`; branch order matches owner (obeyed →
  `smChoice` 1/2 → `Pick("request_pose_obey"+suffix)` → fallback
  `request_pose_obey`; else `hadOrder`→`request_pose_change`;
  rejected&&!dozing→`pose_change_reply_rage`; dozing→`pose_change_reply_dozing`;
  smChoice 1→`_s`, 2→`_m`, else `pose_change_reply`). Owner adds null-safety
  for IL NRE artifacts. Verified.
- `RoutePrefix` 0x893b0: literals `"_s"`, `"_m"`; same smChoice suffix +
  `Pick(candidate)` fallback logic. Verified.
- `Pick` 0x89514: counter starts 0; loop formats `"{0}_{1}"` with prefix and
  a lost boxed index (`il2cpp_value_box`), compares `LanguageManager.GetText`
  result to the formatted key via `String.op_Inequality`, increments counter
  while unequal; count == 0 → null; `Random.Range(1, count + 1)`; returns
  `"{0}_{1}"` with lost boxed pick. Owner's probe `prefix_{count+1}` (1-based
  probe) is labelled `HYPOTHESIS`; the recovered return side is 1-based and
  VoiceReferenceReel keys `request_pose_obey_1`, `request_pose_change_1`,
  `pose_change_reply_dozing_1` are present in DLL #US (verified UTF-16).
- `Say` factory + `<Say>d__14.MoveNext` 0x1d17a8: `string.IsNullOrEmpty(key)` →
  return false; rage null check (artifact); `ClearLine(playerText,false)`,
  `ClearLine(arinText,false)`; if `arin == false` →
  `ShowPlayerLine(key)` else `ShowArinLine(key)`; `yield return
  rage.WaitLine()`. Owner matches (adds `rage != null` guard). Verified.
- `<TowelOffer>d__9.MoveNext` 0x1d23a4: 101 B dispatch shell; reads
  `<>1__state`, guards `state > 9` (branch to return false); the jump table
  load `Unmanaged memory load: [v50 @ rdx_v1+5A9668+v31 @ rax_v2 (System.Int32)*4]`
  and `Indirect jump: v52 @ rcx_v3` are unresolved. Nested fields verified:
  `rage`, `<>4__this`, `<body>5__2 BodyPoseController`, `<ui>5__3 UIManager`,
  `<player>5__4 PlayerData`. Strings verified in DLL #US:
  `towel_offer_reply_first_1`, `towel_offer_reply_1`, `towel_skip_reply_1`,
  `towel_skip_arin_1`. The owner override does not invent the flow: it logs
  `[PoseChangeTalk] TowelOffer body is unrecovered (IL lost its jump table);
  skipping towel offer.` and `yield break`, labelled `UNRECOVERED`. This is a
  disclosed functional gap (towel offer is skipped), not a fake pass.
- HYPOTHESIS items present in-file: `pose_change_ask_{nextPose}`,
  `Pick` probe index, `TryPlay` `IsPlaying` guard, `LineFormat` second arg
  `CancelledOrderParts`, plus clean null-safe forms where IL has NRE
  artifacts. Verified.

## Additional findings (advisory to owner/integrator)

1. **GambleRoulette localization keys are unsupported guesses** (see §1).
   They are inside the labelled `Roll` hypothesis block, but the file header
   and owner report wording ("localized text keys") should be qualified as
   unverified/estimated key names.
2. **LockerCutscene `OnHotspotClick` Locker1 branch** is reconstructed without
   an explicit `HYPOTHESIS` label (the Vent and Outside branches are IL-backed;
   the Locker1/State==Cut1 path is flattened out of the recovered IL).
3. **HeartGauge + StatusHeartsUI must be merged as a pair**; HeartGauge alone
   regresses baseline StatusHeartsUI 2× CS0122 (owner/a42/a55; IL `ldfld` on
   private `shownValue` in StatusHeartsUI.Update confirms cross-class field
   read).
4. **HintTooltip Bg `(0.10, 0.08, 0.07, 0.92)`** is an uncorroborated placeholder
   (labelled); Ink is corroborated only by sibling `XwitterPage.Ink`; Follow is
   truncated; `@1804A2640` inferred `Sqrt`. The `reports/taming/tam11.md`
   reference is valid at `5478b0fc` (it was missing at `3eaa0be9`).
5. **LobbyEasterEggs**: a42 fixes are correct; SetUpPot outline `null` matches
   IL; `lamp_outline` path is a labelled estimate; LampBox/PotBox/SparkleBox
   native statics and `ToLocal` are `UNRECOVERED`.
6. **TouchMenuBuilder.Build** is truncated IL (0x97 B, 4 invalid jump targets,
   non-empty stack) and labelled `HYPOTHESIS`.
7. **Owner report accuracy (minor):** the owner report says at 05:55Z there
   were "no override files on agent-10's RDP". In fact agent-10's WIP files
   existed at `C:\taming\overrides_10\Assets\Scripts\Assembly-CSharp\`
   (`PoseChangeTalk.cs` 7662 B, `WRMY\VersionLabel.cs` 6524 B, written
   05:51:02Z); agent-57 retrieved them via SSH/scp at ~05:56Z. The origin
   branch `agent-10/help-tam11` was indeed not pushed (still absent at
   06:02Z). The owner's independent reconstruction at `5478b0fc` was already
   compiled and pushed, and is what was verified here.
8. **Agent-10 WIP cross-check (not integrated):** owner-8 overrides + a10 WIP
   `VersionLabel.cs` (`9a939c3f…`, 6524 B) + `PoseChangeTalk.cs` (`5353d397…`,
   7662 B) compiled on agent-57's harness to 13,762 err / 131 err-files / 257
   zero-error / 235 clean, with both files 0 errors / 0 markers and 0
   regressions. The a10 WIP differs materially from owner files: its
   VersionLabel colors are `(0.95,0.96,0.97,1)` inks / `(0,0,0,0.5)` shadow
   rather than agent-36's dark-brown/cream hypotheses, and its PoseChangeTalk
   invents a hypothesized `TowelOffer` flow instead of the honest
   `UNRECOVERED` stub, and omits the `TryPlay` `IsPlaying` hypothesis guard.
   Owner's integrated files are the more faithful/transparent choice.
