# tam23 helper agent-46 — Round 3 deep IL audit (6 post-pool_v5 files)

Date: 2026-01-01. Branch: `agent-46/help-tam23`. Scope: independent raw-IL audit
(`ilspycmd -il -t <Type>`, raw IL dumps under `work/tam23_r3/il`, plus ILSpy 11
decompile `C:\taming\ilspy_all`) of the six pool_v8 files not deep-audited by a53:

`BraPeekSlider.cs`, `LockerMiniGame/ArinStandingLook.cs`,
`LockerMiniGame/LockerLobbyReturn.cs`,
`Reception/Controllers/TouchRefuseCoverRules.cs`, `WRMY/Legal/LicenseMenu.cs`,
`WRMY/Lobby/MapClickGuard.cs`.

## Verdicts and per-file counts

Raw-IL line counts are non-blank lines of the `ilspycmd -il -t` dump. Before/after
numbers are from the calibrated wave-3 baseline compile (388 sources, Roslyn csc
10.0.405, 12849 errors / 111 files with errors / 277 zero-error / 271
zero-error+zero-marker / 23496 markers / 0 hard markers) against the slice /
combined runs below (`r3_overrides3.json`, `r3_combined_final.json`).

| File | Verdict | Raw IL | Baseline e/mk | After e/mk | HYP | Delivered |
|---|---|---|---|---|---|---|
| `BraPeekSlider.cs` | PASS + annotation fixes | 2777 lines, 23 methods | 16 / 57 | 0 / 0 | 13 | override |
| `LockerMiniGame/ArinStandingLook.cs` | PASS + annotation/Child fidelity fixes | 1724 lines, 15 methods | 12 / 32 | 0 / 0 | 7 | override |
| `LockerMiniGame/LockerLobbyReturn.cs` | FIXED (4 saved-local defects) | 1997 lines, 31 methods | 10 / 37 | 0 / 0 | 8 | override |
| `Reception/Controllers/TouchRefuseCoverRules.cs` | PASS (no defect) | 1171 lines, 4 methods | 2 / 48 | 0 / 0 | 7 | pool_v8 retained |
| `WRMY/Legal/LicenseMenu.cs` | PASS (no defect) | 1603 lines, 10 methods | 19 / 33 | 0 / 0 | 5 | pool_v8 retained |
| `WRMY/Lobby/MapClickGuard.cs` | PASS (no defect) | 731 lines, 6 methods | 13 / 35 | 0 / 0 | 7 | pool_v8 retained |

Hashes (sha256):

- `BraPeekSlider.cs` — baseline `87dcc98da7ea1fd6e03b4d4d7a07dae7e34ad3cf16607539ac238a8fc54875fd`; pool_v8 `e0817644ecf76b62ae5dbe21560a217fb23159df9167fcfb553e509bfe342a41`; delivered override `11c08c65ac88f194aca766f0992afe6d1b7cde3f5ba2906f06942a1685966b76` (15522 B, 571 lines).
- `LockerMiniGame/ArinStandingLook.cs` — baseline `f3744be230bee88c659efc31d40174d584ab8801113fbf5669c73ee6f415345b`; pool_v8 `24ce689ddfad866da3a5a2ef273c9187a5284f1e9654ef14606d4abb79fceb80`; delivered override `8a0e78f39242c913012d6121e4a3ba58ae274e5602f10ba1a1de0794b05ebec1` (7444 B, 262 lines).
- `LockerMiniGame/LockerLobbyReturn.cs` — baseline `ade2a0df1c54fa460e1501452d19a070cab68c7c179f551dc9a1f6d0a3871f98`; pool_v8 `e4cdf3ea5a329525e2189f82305bfbf250a59ea515d822e0f8a889b57bd5b712`; delivered override `68815e1bdf3a544f790a436059afbbaeccede20a9ffce4d1b896616f85397fb9` (18669 B, 621 lines).
- `Reception/Controllers/TouchRefuseCoverRules.cs` — baseline `c4a4f5d5ad48626bd72cab94c83e4d4ed252b398abc7b129fed8dabf1a5a2bee`; pool_v8 (audited, unchanged) `2b532d1d5d3c54bef1fc14007b19fd5d03b0654232d00a6cd7f802e8f0d55d8e`.
- `WRMY/Legal/LicenseMenu.cs` — baseline `3d3cc2bc2b643865935398a1cb4eb7de9856b3b0767e5a1d68c07a4ebb7d5e2c`; pool_v8 (audited, unchanged) `f3282c3e6846a50ac103ea8aae501127dbd5a15777cb1e871ca16701928e8bd9`.
- `WRMY/Lobby/MapClickGuard.cs` — baseline `c0667f7ec70a91f8313d5cb8e24e94658cfe94875a4dd2d1183a7daa6381f3ab`; pool_v8 (audited, unchanged) `445e28d3e3c4db2f8f66ad7431285fb364e33df0b0388ff3aef8e7e6b46ef2fc`.

## 1. LockerLobbyReturn.cs — FIXED (saved-local / register-tracking defects)

Raw IL methods inspected: `Start` RVA 0x1388fc (1481 B), `RowSprite` RVA 0x138f88
(376 B), `SnapMap` RVA 0x139150 (539 B), `SnapPlayer` RVA 0x139378 (209 B),
`RoomDoneMonologue` d__16.MoveNext RVA 0x2130a0 (308 B), `Talk` d__14.MoveNext
RVA 0x213384 (766 B), `SkillOfferTalk` d__13.MoveNext RVA 0x213278 (101 B).

Defects confirmed against raw IL and fixed (each tagged `HYPOTHESIS (Cpp2IL
saved-local loss)`):

1. `Start` IL_0005 executes `stsfld LockerFlow.Pending = None`, then the lifted IL
   re-reads the same static at IL_003c/005a, IL_04e1, IL_0318, IL_039e and IL_040f.
   Taken literally all six branches are dead (no locker result saved, no cleared
   cutscene, no monologue, no skill offer). Cpp2IL re-materialised the pre-clear
   register as fresh `ldsfld`s; the pre-clear value is captured as
   `LockerReturn pending = LockerFlow.Pending;` and used in the five checks.
2. `Start` player snap (IL_0255-IL_0295): IL zeroes `fadeDuration`, calls
   `ShowPlayer(playerKey)`, then restores via `ldloc 20; ldfld fadeDuration` on the
   already-zeroed field (restores 0). The original saved the duration before
   zeroing; restored with a saved `float fadeDuration`.
3. `SnapMap` (RVA 0x139150): IL_0018 zeroes `moveDuration`, calls `MoveTo(mapName)`,
   then IL_0043 re-loads the zeroed field (`ldloc 0; ldfld moveDuration`). Fixed
   with saved `float moveDuration`.
4. `SnapPlayer` (RVA 0x139378 IL_000e-003e): same `fadeDuration` zero/restore
   pattern, fixed with saved `float fadeDuration`.

Everything else verified equivalent/exact against raw IL: `Start` DataManager writes
(`lockerResult = (int)LockerGameManager.LastResult`, `lockerClearStage =
LastClearStage`; Failed also writes `lockerRoomDoneDay = daysSinceArinArrived`,
calls lost `@1803EDCE0` then `RefreshPlacement()`); mapManager/playerManager
`FindAnyObjectByType` lookups; SoundManager SE.Stop; Cleared/Done/Failed branches
(`PlayClearedSequence` for Cleared, `StartCoroutine(RoomDoneMonologue())`,
`OfferPending=false` + `StartCoroutine(SkillOfferTalk())`); `RowSprite` reflection
contract (FindAnyObjectByType<CharacterInteractionMenu>(Include), doubled
`Type.GetTypeFromHandle`, `GetField("choiceRowSprite", BindingFlags 52)`,
lost `@1812BF240` null-check path, field==null NRE path, `GetValue` and Sprite
type test); `RoomDoneMonologue.MoveNext` and `Talk.MoveNext` (state machines, NRE
paths, `OnDialogueLineStart`/`OnDialogueEnd` delegates, `ShowDialogue`).

IL-loss blockers kept declared, not hidden:
- `SkillOfferTalk` d__13.MoveNext: only `state > 5 -> false` plus synthetic
  `Indirect jump: v62` over unmanaged jump table `@4B71F0`; six state bodies are
  unrecoverable from available Assembly-CSharp IL. Override fails closed
  (`return false`) with `HYPOTHESIS / IL-LOSS BLOCKER` comment.
- `Start` lost call `@1803EDCE0` (guarded HYP call to `RefreshPlacement()`),
  lost construction `@1803F2F90` (HYP mapped to `PlayClearedSequence()`, which is
  genuine original code in `C:\taming\ilspy_all\LockerMiniGame\LockerCutscene.cs:1371`
  / raw388:1355 and whose IL inline copy carries the same SetActive /
  StopAllCoroutines / StartCoroutine(ClearedRoutine) sequence), `RowSprite` lost
  `@1812BF240` (HYP preserved observable reflection contract).

## 2. ArinStandingLook.cs — PASS, annotation + Child fidelity override delivered

RVAs: get/set_IsGown 0x133efc/0x133f10, SeasonOutfit 0x133f28 (600 B), ApplyDaily
0x13418c, ApplyGown 0x13471c, SetHat 0x134bfc (16 B), SetMask 0x134c18 (16 B),
SetSunglasses 0x2667 (11 B), ResetFace 0x134c34, SetFace 0x134e68 (294 B),
Contempt2 0x134f9c, Question 0x135000, Child 0x135064 (235 B), Show 0x13515c
(155 B), .ctor 0x135204.

Verified: SeasonOutfit month ranges (3-5 -> 1, 6-8 -> 2, 9-11 -> 3, else 4; null
DataManager/nowPlayer -> 2, remaining NRE paths unreachable after null guard);
ApplyDaily exact order (IsGown=false; body on, bodyTied off, gown off, clothes on,
hair on; outfits[outfit-1] sprite if in range and non-null; hat/mask off;
`Show(sunglasses, outfit == sunglassesOutfit)`; ResetFace); ApplyGown exact 8 layer
toggles after IsGown=true; SetHat/SetMask direct `Show(field, on)`; Show exact;
ctor defaults `outfits = new Sprite[4]`, `sunglassesOutfit = 2`,
`defaultEyebrow/Eye/Mouth = 1`; Contempt2/Question pass `this+104`/`this+112` refs
to Child.

Delivered improvements:
- ResetFace: added missing HYPOTHESIS tag — raw IL IL_0046/004a loads bool locals
  loc4/loc5 that are never assigned; passed as `false, false` (ILSpy lifts as
  `default`).
- Child: removed the extra `if (transform != null)` guard so `base.transform.Find`
  is dereferenced directly like the raw IL, which branches to its synthetic
  `newobj NRE; ret` exit (IL_00ce) when transform is null; child==null returns
  `field` (null) as in IL_006a-0087; lost `stind.ref` (IL_00ae-00c3 stores into a
  local `Image&` local, ILSpy shows a dead `ref Image reference`) restored as
  `field = child.GetComponent<Image>()` and tagged HYPOTHESIS.
- Refined HYPOTHESIS comments for ApplyGown lost tail (`Invalid instruction: 828
  ... Jump target not found in method: 0x1804A5D80`, IL_048b-04a4 synthetic
  `newobj NRE; throw`) and SetSunglasses full body loss (RVA 0x2667, 11 bytes,
  only decompiler-issue note + ret; `Show(sunglasses, on)` is HYP from symmetry
  with SetHat/SetMask).

Remaining declared HYPOTHESIS: ApplyGown -> ResetFace; SetSunglasses body;
ResetFace bool args; SetFace unassigned bool args -> blush/contempt, contempt2
parameter -> Contempt2 overlay, lost final Show(questionImage, question); Child
caching stind.ref.

## 3. BraPeekSlider.cs — PASS, annotation-only override delivered

Raw IL 2777 non-blank lines, 23 methods (including nested `<SnapBack>d__43`).
Semantics already verified PASS in the raw-IL pass: OnEnable/Apply `RoundToInt`
step mapping, Update `Refresh(true)` (raw `ldloc 53; ldc.i4 1; call Refresh(bool)`
— ILSpy's `?.Refresh()` is misleading), UpdateWarningVisual reads
`SleepCutController::stirDangerShown` directly while the override's
`SleepCutController.Instance.IsStirDanger` is identical (`IsStirDanger =>
stirDangerShown`, SleepCutController.cs:706), OnPointerUp sign masks fold to
`currentStep > 0`, Awake/OnDisable/ctor defaults.

Annotation fixes delivered (no semantic change):
- `Activity`: `slider.value + 1f` — raw IL RVA 0x51810 stores `Slider::get_value`
  into loc 4 (IL_0047-004c) then adds unassigned loc 3 (IL_0050); `+1f` inferred
  from the 0..1 slider -> 1..2 range, now tagged HYPOTHESIS.
- `OnPointerUp`: `from = slider.value` — raw IL RVA 0x5194c stores get_value into
  loc 3 (IL_0020) but early-return test (IL_002a) and penalty multiply (IL_0067)
  read unassigned loc 1; alias to the same slider value documented HYPOTHESIS.
- `ApplyStep`: three `String::Format` calls lost `il2cpp_value_box` operands
  (notes at IL_00ab/0210/0280); templates `panty{0}`, `{0}_wet_{1}`, `{0}_{1}`
  with boxed ints `step` and `wetLevel` recovered from templates/locals, tagged
  HYPOTHESIS.

## 4. TouchRefuseCoverRules.cs — PASS (deep raw IL audit, no change)

Raw IL 1171 non-blank lines, 4 methods. `GetRefuseCoverArm` (2195 B) checked
branch-by-branch (inlined helpers); `GetBaseCoverForCategory` lost jump table maps
to `"AssCover"` fallthrough (HYP) and `cat > 5` -> null; `TryCombineCover` A/A1
and C arms (AssCover + coveringBoobs -> `BoobCover_AssCover`) verified; the
masturbation arm comparisons (`ToIndices` low = I4 top comparisons / `>>32`
bottom): A1 `mb == DanaPose(1=Boob)` or `mb == BoobPussy(4)` -> `BoobPlayCover`,
`mb-2 == 0` (Pussy) -> `MankoPlayCover` else null; C `mb == Nipple(3)` ->
`"NipplePlay_AssCover"`, `mb == Pussy` or `mb == pose(5)` -> `MankoPlayCover`
else null; `BoobPlayCover`: top == 0 -> `"BoobPlay_AssCover_Gano"` else
`"BoobPlay_AssCover"`; `MankoPlayCover`: top != 0 ->
`"MankoPlay_BoobCover_ueX_sitaX"`, else bottom == 2 -> `"..._Gano_sitaO"`, else
`"..._Gano_sitaX"`; post-combine top-exposed/C branches verified. Only open item:
null-state `newobj NRE; ret` -> `return null` (declared HYP). No defect, pool_v8
override retained.

## 5. LicenseMenu.cs — PASS (deep raw IL audit, no change)

Raw IL 1603 non-blank lines, 10 methods with RVAs/code sizes: get_Language
0x1ab2d8 (75 B), Awake 0x1ab330 (401 B), Update 0x1ab4d0 (319 B), Refresh 0x1ab61c
(2150 B), Open 0x1abe90 (161 B), Close 0x1abf40 (83 B), SetSprite 0x1abfa0
(352 B), FillBody 0x1ac10c (507 B), ApplyFont 0x1ac314 (428 B), .ctor 0x1ac4cc
(198 B). Every method compared against raw IL and ILSpy decompile
(`C:\taming\ilspy_all\WRMY.Legal\LicenseMenu.cs`):

- get_Language: `PlayerPrefs.GetInt("Language", 0)`.
- Awake: openButton/closeButton/outsideButton `m_OnClick.AddListener(Open/Close/Close)`
  (override uses `onClick`, the same event object), panel.SetActive(false).
- Update: `GetInt("Language", 0) != _lang -> Refresh()`; then panel != null &&
  panel.activeSelf && `PointerInput.RightPressedThisFrame` -> SetActive(false).
- Refresh: full order verified (PlayerPrefs -> `_lang`; `LockerTexts.Get(labelKey)`;
  buttonLabel.text; SetSprite(buttonNormal, buttonSprites),
  SetSprite(buttonHighlight, buttonHoverSprites); buttonScales null/`_lang<0`/
  bounds/`>0f` guard else 1f; buttonNormal and buttonHighlight
  `rectTransform.localScale = Vector3.one * scale` (HYP lifted struct math);
  `buttonNormal != null && openButton != null` ->
  `openButton.transform as RectTransform` with unresolved `@18032B9E0` on the
  null path (HYP skip), `sizeDelta = buttonNormal.rectTransform.sizeDelta * scale`
  (HYP lifted Vector2 math); titleText.text; ApplyFont x3; panel != null &&
  panel.activeSelf -> FillBody).
- Open / Close: exact sequence (Refresh, FillBody, SetActive(true),
  scroll != null -> `Canvas.ForceUpdateCanvases()`,
  `verticalNormalizedPosition = 1f`; Close SetActive(false)).
- SetSprite: image/sprites guards, `_lang` bounds, null -> sprites[1] fallback when
  Length > 1, set sprite + SetNativeSize.
- FillBody: bodyText guard, eula null/_lang<0/bounds, fallback eula[1] when
  Length>1, `textAsset.text.TrimStart('\ufeff').Replace("\r", "")` else `""`.
- ApplyFont: null guard, `_styles` memo of original fontStyle, `_lang == 4 &&
  simplifiedChineseFont != null` -> set font + `FontStyle.Normal` + return;
  else `DataManager.instance != null ? GetCurrentFont() : null`; null ->
  `LockerTexts.ApplyFont(text)`, else `text.font = font`; restore fontStyle.
- .ctor: arrays of 5, `buttonScales = {1,1,1,1,1}` (InitializeArray token
  `F603F94B...`, confirmed by ILSpy line 537), labelKey `"legal.button"`,
  `_lang = -1`, `_styles = new Dictionary<Text, FontStyle>()`.

No defect; 5 HYP declared; pool_v8 override retained.

## 6. MapClickGuard.cs — PASS (deep raw IL audit, no change)

Raw IL 731 non-blank lines, 6 methods. Object-initializer throw paths and
`Get()` null/instance paths match raw IL; 7 HYP declared. No defect; pool_v8
override retained.

## Verification (independent slice + combined pool)

Tool: `work/tam23_r3/tools/verify_slice.py` (builds fresh tree from
`C:\taming\baseline_wave3`, copies overrides, Roslyn compile, compares against
`work/tam23/compile_after.json`, computes per-file before/after errors+markers,
conservation, regressions, sha256).

1. `r3_overrides3` (3 delivered overrides over baseline; `evidence/r3_overrides3.json`):
   before `12849e / 111 files_with_errors / 277 zero_error / 271
   zero_error_zero_markers / 23496 markers / 0 hard` ->
   after `12811e / 108 / 280 / 278 / 23370 / 0 hard`; target delta -38 errors /
   -126 markers; conserved true; all_targets_clean true; zero_regressions true;
   regressions `[]`; non_target_changes `[]`; non_target_marker_changes `[]`;
   hard_regressions `[]`.
2. `r3_combined_final` (36-file round-3 reference pool = pool_v8 @42177b84 +
   round-2 `GuestRoutineController.cs` + these 3 round-3 overrides;
   `evidence/r3_combined_final.json`):
   before `12849e / 111 / 277 / 271 / 23496 / 0 hard` ->
   after `12125e / 75 / 313 / 307 / 21750 / 0 hard`; target delta -669 errors /
   -1746 markers; non-target delta -55 errors across 7 expected cross-file
   consumers (`ArinRequest -2`, `FaceController -2`,
   `LockerMiniGame/ArinLobbyFlow -10`, `MassageTutorial -18`, `PartCondition -12`,
   `RageReaction -9`, `SleepCutController -2`); conserved true;
   all_targets_clean true; zero_regressions true; regressions `[]`;
   non_target_marker_changes `[]`; hard_regressions `[]`.
