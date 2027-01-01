# tam11 helper agent-52 — IL audit notes (VersionLabel + PoseChangeTalk)

Recovered DLL: `C:\taming\dll\Assembly-CSharp.dll` (3,724,800 B, sha256
`2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`).
IL dump: `ilspycmd 11.3.0.10298 -il -t <type>` stored at `C:\taming\il52\VersionLabel.il.txt`
and `C:\taming\il52\PoseChangeTalk.il.txt` (C# reference at `*.cs.ref`).
Owner files audited: `origin/agent-18/tam11` @ `5478b0fc`,
`VersionLabel.cs` sha256 `e4aeef7de80d23cdb2dbf12b8c3f5e73da0b4a875208cf2f560c73463f069989`,
`PoseChangeTalk.cs` sha256 `8c739cea804373c325ac69814e4edb5462c7881db72e24c5f202d74364eaa75f`.

## PoseChangeTalk

### TowelOffer defect (functional bug in owner override)

Field `PoseChangeTalk::playing` occurrences in recovered IL (grep):
- `IL_018a` (`TryPlay`, RVA 0x88dbc): `ldfld bool PoseChangeTalk::playing` (guard, returns false).
- `IL_04f8` (`<TalkRoutine>d__8.MoveNext`, RVA 0x1d1a20): `stfld bool PoseChangeTalk::playing`
  with `(nextPose - 2) == 0` (seen at IL_04d1-IL_04f8).
- `IL_05d4` (`<TalkRoutine>d__8.MoveNext`, state-0 init): `stfld bool PoseChangeTalk::playing` = 1.
No other method in the type writes `playing`. The nested `<TowelOffer>d__9` class holds
`<>4__this` (public field) and therefore is the only lost site that can clear it.

`<TalkRoutine>d__8.MoveNext` finish block:
- `nextPose == 2` path (`IL_0767`): `ClearLine(playerText,false)`, `ClearLine(arinText,false)`,
  `ReleaseDialogueFace()`, `Object.FindFirstObjectByType<UIManager>()`,
  `if (ui != null) ui.SetNextButtonLocked(false)` → `IL_04b2`.
- `nextPose != 2` path: `RageReaction::Finish(true)` (IL_0494 in ref) → `IL_04b2`.
- `IL_04b2`: `playing = (nextPose - 2) == 0`; invoke `proceed`;
  if `nextPose == 2`: yield `new <TowelOffer>d__9(0){<>4__this, rage}`, state=4, return true;
  else goto `IL_07bc`.
- state 4 resume: `IL_054f` → `IL_07bc`: `if (ArinRequest.<Instance>k__BackingField != null)
  IssueAfterPoseChange();` then return false. Nothing else runs after TowelOffer.

`<TowelOffer>d__9.MoveNext` (RVA 0x1d23a4, code size 0x65): only
`while(true){ int num = <>1__state; if (<>1__state > 9) break; Cpp2ILHelpers.NoteDecompilerIssue(
"Unmanaged memory load: [v50 @ rdx_v1+5A9668+...*4]"); Cpp2ILHelpers.NoteDecompilerIssue(
"Indirect jump: v52 @ rcx_v3 ..."); } return false;` — jump table lost; no case body survives.
Iterator fields: `<>4__this`, `rage`, `<body>5__2` BodyPoseController, `<ui>5__3` UIManager,
`<player>5__4` PlayerData.

Impact evidence in `combined` tree:
- `RageReaction.Finish(bool)` clears `IsPlaying` and (when unlockUI) calls
  `SetUILocked(false)`. `SetUILocked(true)` (called by `BeginTalk()` / IL_0610) sets
  `IsUILocked=true`, hides targets (`bodyPoseController.HideCurrentTargets()`), hides
  `ActionListPanel.Instance`, locks next button.
- `BodyPoseController.cs` ~L866-870: `ShowCurrentTargets()` checks
  `if (rageReaction.IsUILocked) return;` before showing targets.
- `RageReaction.IsPlaying` gates `ArinIdleTalk` (L121), `ArinRequest` (multiple),
  `ActionOrderManager` property (~L1344).
- `UIManager.OnNextButtonClicked` (~L1319-1345): `if (currentPose < 3) { ... int nextPose =
  currentPose + 1; ... if (poseChangeTalk.TryPlay(nextPose, proceed)) return; ... AnimateNow(); }`
  → nextPose ∈ {1,2,3}; nextPose==2 occurs on the 1→2 pose transition.
- Owner override `TowelOffer` logs a warning and `yield break;` only → `playing` stays
  true, `RageReaction.IsPlaying` and `IsUILocked` stay true. Later `TryPlay` calls always
  return false; targets remain hidden until some unrelated path calls `rage.Finish`.

Proposed minimal cleanup (see `PROPOSED_TowelOffer_cleanup.diff`):
`if (rage != null) { rage.Finish(true); } playing = false; yield break;`
Compiled: totals unchanged 13762/131/257/235; PoseChangeTalk 0 err/0 mk; no regressions.

### Other PoseChangeTalk mappings checked

- `Pick` RVA 0x89514: `IL_0105 count=0`; loop `IL_0113` builds key with lost boxed operand,
  calls `LanguageManager.GetText`, builds candidate with another lost boxed operand;
  `IL_003f String.op_Inequality`; `IL_005c brtrue IL_0099` when equal (break);
  `IL_0066 count++`. `IL_0099`: if count == 0 return null. `IL_00bb`: `num = count + 1`;
  `IL_00ce Random.Range(1, num)`; return `String.Format("{0}_{1}", prefix, box(lost pick))`.
  Owner's ``while (GetText($"{prefix}_{count+1}") != $"{prefix}_{count+1}") count++;`` and
  `Random.Range(1, count + 1)` match. `LanguageManager.GetText` returns `key` on a miss
  (source: `LanguageManager.cs` `return key;` when `TryGetValue` fails), so a 0-based
  probe would always break at count=0 → Pick always null; 1-based is forced in practice.
- `TalkRoutine` obeyed branch RVA 0x1d1a20: raw IL `IL_024f` loads `<obeyedPoseOrder>5__4`,
  `IL_0255 not`, `IL_025e brtrue IL_0276`; else `IL_0268 ldstr "request_pose_obey"`.
  `IL_0276` hadOrder check: `IL_0295 ldstr "request_pose_change"`. `IL_02a3`..`IL_0316`
  dozing check → `ldstr "pose_change_reply_dozing"` or `br IL_0767`. Matches owner.
- `smChoice != 0`: `IL_01ea` calls `ReplyPrefix(state, hadOrder, obeyedPoseOrder)`,
  `Pick`, `Say(rage, true, key)`, yield state 3 (`IL_01e5-IL_024e`). Matches.
- `LineFormat.Format(text, ...)`: raw IL `IL_0389` pushes `ldc.i4.0 conv.i` (null) as second
  arg after `NoteDecompilerIssue("Unmanaged memory load: [v134 @ rax_v85+188]")` and the
  lost call `@180502690`. Owner's `ArinRequest.Instance.CancelledOrderParts` is HYPOTHESIS.
- `Say`/`<Say>d__14.MoveNext`, `IsUncomfortable`, `ReplyPrefix`, `RoutePrefix`, `Awake`,
  `OnDestroy`, `Instance`: match recovered IL; null/exception-artifact branches converted
  to clean null-safe code and documented.
- `TryPlay` RVA 0x88dbc: after `RageReaction.Instance` null check, IL has
  `Unmanaged memory load: [v64 @ rdi_v1 (UnityEngine.Object)+20]` and conditional branch
  back to return false; owner maps to `RageReaction.Instance.IsPlaying` (HYPOTHESIS).
  `SleepCutController` second access `@180502850` + `.IsOpen` → false; matches.

## VersionLabel

- `Boot` attribute custom blob: `01 00 00 00 00 00 00 00` → RuntimeInitializeLoadType 0
  (`AfterSceneLoad`). Owner matches.
- `Boot` RVA 0x1452d0: `SceneManager.sceneLoaded -= OnSceneLoaded`, `+= OnSceneLoaded`,
  `SceneManager.GetActiveScene()`, `IsValid()/isLoaded` check, `name == "StartMenu"` →
  `AddStartMenu`, else `name == "Lobby"` → `AddDesktop`. Owner matches.
- `OnSceneLoaded` RVA 0x145418: same scene checks and dispatch. Matches.
- `AddStartMenu` RVA 0x145508: `Find(scene, "LicenseButton", null)`; `license != null &&
  license.parent != null`; `Create(parent, 24, colorLocal18, (TextAnchor)8 [LowerRight])`;
  `transform` cast to `RectTransform`; `pivot = local16`, `sizeDelta = local16`,
  `anchoredPosition = local16`; `AddComponent<Shadow>()`; `effectColor = colorLocal18`
  (same local as Create arg); `effectDistance = local16`; ret. Else
  `Debug.LogWarning("[VersionLabel] StartMenu: LicenseButton not found.")`.
  Owner maps colorLocal18→StartInk (text) and StartShadow (effectColor), local16→Vector2.zero.
  Note raw IL uses one Color local for both text and shadow; both mappings are HYPOTHESIS.
- `AddDesktop` RVA 0x1456b4: `Find(scene, "Desktop", "PC")`; null →
  `Debug.LogWarning("[VersionLabel] Lobby: PC/Desktop not found.")`; `Create(desktop, 30,
  colorLocal, (TextAnchor)4 [MiddleCenter])`; single Vector2 local for pivot/sizeDelta/
  anchoredPosition. Owner maps TaskbarInk / Vector2.zero (HYPOTHESIS).
- `Find` RVA 0x1457e8: `Resources.FindObjectsOfTypeAll<Transform>()`; loop; null skip;
  `gameObject.scene` → lost call `@181BBCFA0`; raw IL `IL_0087`: if lost result truthy →
  skip candidate; name equality; parentName != null → parent != null && parent.name ==
  parentName; return transform; else null. Owner's `objectScene != scene` HYPOTHESIS matches
  skip semantics.
- `Create` RVA 0x145a10: parent null → NRE artifact (owner returns null, documented);
  `parent.Find("VersionLabel")` → `Destroy(existing.gameObject)`; `new GameObject("VersionLabel",
  typeof(RectTransform), typeof(Text))`; SetParent(parent,false); anchorMax=anchorMin=single
  Vector2 local; GetComponent<Text>; fontSize; lost `Il2CppClass<Text>+2A8`; color;
  alignment; horizontalOverflow=1 (Overflow); verticalOverflow=1 (Overflow); lost
  `Il2CppClass<Text>+2D0`; raycastTarget=false; AddComponent<VersionLabel>; `_text=component`;
  `Refresh()`; return. Owner matches; two lost native loads documented UNRECOVERED.
- `OnEnable` RVA 0x145fbc: `Refresh()`. Matches.
- `Refresh` RVA 0x145fd0: `_text != null`; `DataManager.instance != null ?
  GetCurrentFont() : null`; null → `Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")`;
  `_text.font = font`; lost `@1829A6D04` no-op branch; `Application.version`;
  `string.IsNullOrEmpty("Demo")` (literal) → suffix `" Demo"` always; `"ver " + version +
  suffix`. Owner matches, including literal `"Demo"`.
- `.cctor` RVA 0x146180 (0x31 B): `StartInk` from lost `[181F44C90]`, `StartShadow` from lost
  `[181F45310]`, `TaskbarInk` from uninitialized Color local 0. Owner colors
  (0.3059,0.1647,0.0667,1), (0,0,0,0.5), (1,0.9333,0.8824,1) are agent-36 HYPOTHESIS values,
  not runtime-verified. Agent-10 WIP used different guessed values (XwitterPage Ink
  0.95,0.96,0.97,1). Unresolved without native/runtime capture.
