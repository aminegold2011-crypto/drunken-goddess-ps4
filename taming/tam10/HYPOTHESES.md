# tam10 — evidence ledger (verified / partial / hypotheses)

Every one of the 12 overridden files compiles with **0 Roslyn errors and 0 active
decompiler markers** in the fresh full-tree compile recorded in
`evidence/compile_after.json` / `evidence/verify.json`. This ledger separates what
is directly IL-backed from what is an inference forced by Cpp2IL damage in the
recovered `Assembly-CSharp.dll` IL dumps (`C:\taming\il\*.il.txt`, derived from
`C:\taming\dll\Assembly-CSharp.dll` sha256
`2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`, never
committed). No Unity PlayMode/PS4 runtime was executed on this Windows RDP;
behavioural hypotheses remain runtime-pending.

| File | Status | IL-backed core | Documented hypotheses / blockers |
|---|---|---|---|
| `ArinIdleTalk.cs` | clean (a51 PASS) | `MoveNext` state switch, `countNag`, `RageReaction` guard | Cpp2IL-damaged `CanTalk` reconstruction; `IsConfirming` (+0x20) field load inferred |
| `ConfirmWindowManager.cs` | clean (a51 PASS) | `ConfirmText`, key selection, `b__11_2`, `b__11_0`, `b__15_0`, `b__15_1` | `b__11_1` callback hypothesis; `mapManager.EnterNightMode` inferred from delegate target `MapManager::<EnterNightMode>b__81_0` |
| `Reception/Utils/DanaVoiceManager.cs` | clean (a51 PASS) | `OnDestroy`, `SetVolume`, `PlayVoice`, `PlayRandomCustomerTouch`, `Update`, `.ctor` (SE volume 0.5f, weak `<=1`/mid `==2`/strong `>2`) | `Awake` foreach body has IL loss (`@18101C140`, unmanaged loads): surviving dictionary-fill shape reproduced |
| `CharacterInteractionMenu.cs` | clean (a51 PASS) | 35 methods/nested types mapped; ctor defaults `arinMenuOffset (-276,106)` (`ldc.i8 3280601088`/`ldc.i4 1121189888`), `sortingOrder=10`, `openedFrame=-1`, `menuEnabled=true`, cctor keys, `"I DUNNO"`, `"L1"`, all menu builders/actions | `OnChat_Arin` typed switch over `ArinChat.Kind` (Monologue=1, LimitChoice=2, WentHome=3) reconstructed from sibling `DialogueTrigger.Chat_Arin` / IL call targets (flag `(nint)0 == 0` damaged) |
| `MTimingBar.cs` | clean (a51 PASS with hypotheses) | `Run` defaults (`speedVariance=0.25f`), iterator state machine, wrap/forward-flip, input gates (mouse 0 / Space=32), last-zone-wins hit test, 0.3 s miss wait, 0.45 s flash, `Create`/`Build`/`SetZones`/`ApplyTexts`/`NewText` | No `Mathf` call survives in IL: cosine easing `0.5 - cos(clamp01(sweep)*PI)*0.5`, `Lerp` needle x, `Color.Lerp` flash, rect layout vectors/anchors, outline colors, `NewText` color/alignment args, `Stretch` body (itemized in agent-34 NOTES.md) |
| `Reception/Controllers/CommandRegistry.cs` | clean (a51 PASS with caveat) | All 77 command ids/categories/touch costs/continuous flags recovered from IL; `EnsureInitialized`, `Build*`, `Get`, `Register`, `RegisterTouch`, cctor | 52 `new CommandDefinition` sites preceded by lost native call `@18044ED40`: HYPOTHESIS defaults cost=5 (tempo 0), reaction=`default`, isLewd=true; `touch.sex` continuous flag inferred; `AddCommand` private helper added for broken setup calls |
| `LockerMiniGame/WomenRoomGate.cs` | clean (a51 PASS with hypotheses) | All methods/states/fields/defaults (`Map/women_room_*` keys, `345/WL_EventGuests`, hidden paths, `WL`/`hall`, `WL12_1`, `H3`, `WL345_` + substring, `MapClickGuard.Hold(0.3f)`, `moveDuration + 1f`, 3 iterators + closures) | 3 explicit HYPOTHESIS comments: display-class `<>4__this` init (IL loss 0x0945-0x0956), `p.womenRoomBargedDay = p.daysSinceArinArrived` (IL loss 0x09b0), `OnDialogueEnd` closure assignment (IL loss 0x0594); `Substring` length `"WL12_".Length`; `Reset()` message ctor lost |
| `Reception/Controllers/DanaController.cs` | clean (compile-verified) | 45 methods incl. `<OutfitFadeRoutine>d__59`, `<TemporaryExpressionCoroutine>d__44`; constants `PoseBouncePx=8f`, `PoseBounceDuration=0.35f`, `OutfitFadeDuration=0.25f`; blush selection `"1"/"2"/"3"`; `SetPoseClean`/`SetPoseKeepAttachments` `Count>0` guard + temporary-expression branch | Documented inferences: Japanese log `{0}`=poseNames.Count / `{1}`=join; `autoBlinkDuration = blinkDuration`; eyebrow/mouth setter args; fade `deactivateAtEnd` bools; `Color.a = a`; `DOPunchPosition (0, PoseBouncePx, 0)`; public `temporaryExpressionCoroutine` / `currentTemporaryTokens` / nested class kept for `CommandExecutor.cs` compatibility |
| `Reception/Controllers/OrderMenuBuilder.cs` | **PARTIAL / HYPOTHESIS** (a51 verdict) | `Build` entry order/conditions, `AddAssShakeEntry`, `AddMasturbationStartEntries`, `AddUncoverCommands`, `AddMasturbationContinueEntries` (full IL match incl. `MasturbationType` 4/5 and `DanaPose` C/A1 branches), `AddById` | **Blockers:** `AddPoseTransitions` (RVA 0x114d9c, native jump table image offset 0x47FBE4), `AddIfAllowed` (RVA 0x114e34, table 0x47F69C), `IsPoseAllowed` (RVA 0x114f24, table 0x4803A8) — all switch arms dropped from recovered IL; bodies reconstructed as documented HYPOTHESIS from registered `order.X_to_Y` ids and pose names. **Omitted entries:** `order.B_to_B1_voluntary`, `order.B1_to_B_voluntary`, `order.B_decline_blowjob` (state-dependent, unrecovered). Original `GameAssembly.dll` jump tables needed to close. |
| `Reception/UI/CommandBox.cs` | clean (compile-verified) | 26 methods incl. `<ApplySelectionDeferred>d__22`, `Update` (orgasm/ChoiceUI/ongoing/sequencer gates, `ChoiceUI.isActive`), `CheckOngoingState`, `ShowMenu`, `GoBack`, `ClearButtons`, `RefreshMainMenuIfShown`, `HandleKeyboardInput`/`HandleMouseInput`, `MoveSelection`, `ConfirmSelection`, `ApplySelection`, `ScrollToButton`, `OnButtonClicked`, `BlockedByState`, `HandleEntryClick`, `HandleOutfitChange`, `BuildOutfitMenu`/`BuildOrderMenu`/`BuildTouchMenu`, `.ctor` | Reconstructed by owner agent-9 from `CommandBox.il.txt` (165,831 B); no markers/HYPOTHESIS comments in source; independent review by agent-53 was in progress at push time (no delivered evidence yet) — runtime-pending |
| `Reception/Data/CommandDefinition.cs` | clean (adopted from a27 round 2) | All 13 fields + ctor signature (`isLewd = true` default, `.param [6] = bool(true)`) | **HYPOTHESIS:** ctor body assigns `costSeconds`/`reaction`/`isLewd` from its parameters; damaged IL left the stores reading uninitialized locals and a `NoteDecompilerIssue("Unmanaged memory load")` marker. Adopted on agent-51 recommendation so CommandRegistry/OrderMenuBuilder operands are live instead of silently defaulting. |
| `ActionOrderManager.cs` | clean (a16 + a29 verified; a29 defects fixed) | 2,078 lines: all 78 fields, 10 nested types, 139 raw members, `OnActionStarted`/`SetHighlight`/`FadeBackground`/`RestoreControls`/`AnnounceUnlocks` (a16 slice), `TryEnterSMNow..ctor` (a5 slice), `Confirm`/`d__69`/`d__70`/`d__75` iterators, `RefreshRejectChance`, `RefreshJumpColors`, `CreateSlotLevel`, `DisplayClass69_0`/`DisplayClass77_0` callbacks | 14 `HYPOTHESIS` comments in source (verified by a29): `DisplayClass69_0.b__1` rejected flag `index == rejectIndex`; dropped native lookups `@180502690`→`ArinRequest.Instance/WillJudge/Judge`, `@180502790`→`RageReaction.Instance`, `@180502810`→`SelfActions` component lookup, `@1805027D0`→`SMMassage.Instance`; `d__74` fade `Color`; `RefreshRejectChance` `@1803EDE40` `Mathf.RoundToInt(percent)` + safe/warning/red color mapping; `RefreshJumpColors` `orderTextColors[i]` index; `CreateSlotLevel` 5 Vector2 literals + Outline effectColor/effectDistance from unstored locals (IL_0352/0364/0371/0383/03a2/04cc/04d9); ctor 4 `Color` defaults (IL Color temp local [3] uninitialized, per a29); `DisplayClass77_0.b__1` `a.number == pair.Value` + null-arg predicate fallback; benign `return false` where raw IL would NRE on null `<>4__this`. **Real defects fixed vs earlier candidate:** `ConfirmRoutine` now forwards `rageContext`/`caughtIndex` (IL_070a/IL_071c via `Confirm()`); `GetOrderLabel` `throw new NullReferenceException()` (IL_010d…IL_011a mis-rendered as `ret`). |

## Compile-level verification (this branch, fresh on agent-9's replacement RDP)

- Baseline `C:\taming\base` (= raw combined 388-file Cpp2IL tree): 13,968 errors,
  139 files with errors, 249 zero-error, 226 zero-error+0-marker; 27,540 markers.
- After `C:\taming\final` (= raw + 12 overrides): 13,127 errors, 128 files with
  errors, 260 zero-error, 238 zero-error+0-marker; 26,122 markers.
- Delta: **-841 errors, -1,418 markers, +11 zero-error files, +12
  zero-error+0-marker files**; conservation exact (sum of the 12 target before
  counts = 841 errors / 1,418 markers); **0 regressions** across the other 376
  files.

## External evidence not available on this RDP

- Original native `GameAssembly.dll` / `global-metadata.dat` are not present in
  the shipped artifact/cache; the jump tables for `OrderMenuBuilder` cannot be
  read here. This is the only hard blocker preventing `OrderMenuBuilder.cs`
  from being promoted from PARTIAL to verified.
- Unity editor/PlayMode or PS4 runtime execution for behavioural verification of
  the HYPOTHESIS items (fade colors, easing, outline fonts, rejection chance
  formatting, `SelfActions` fallback lookup).
