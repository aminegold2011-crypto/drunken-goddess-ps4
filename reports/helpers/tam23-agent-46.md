# tam23 helper agent-46 — Reception/Controllers/GuestRoutineController.cs clean override

## Summary

Helper a46 on `tam23` (wave-3 Taming Unity Assembly-CSharp Roslyn recompile, cluster I
remaining low-error tail). Delivered one full-file override for
`Reception/Controllers/GuestRoutineController.cs` — baseline 19 errors / 87 active
markers → **0 errors / 0 active markers** — on branch `agent-46/help-tam23`.

Note on recovery: this RDP was replaced mid-task; the fresh session recovered the
prior decoded semantics from `.agent/session-log` and resumed on the same branch.
Earlier-season notes about BubbleLine/TipToast/Benchmark01_UGUI are superseded by
owner a56's `pool_v6` (those files are already clean there), so a46 delivers only
`GuestRoutineController.cs`.

Baseline re-verified independently on the canonical wave-3 baseline (`raw388` + 4
fixtures + tam02/tam09/tam10/tam11/tam12/tam13 overrides = 388 sources, 271 refs,
Unity 6000.0.85f1 `unityrefs/refs2`, Roslyn csc 10.0.405):
`rc=1, errors=12849, files_with_errors=111, files_zero_error=277,
files_zero_error_zero_markers=275, markers_total=23496, hard_markers_total=0`.
`GuestRoutineController.cs` baseline sha256
`86a0c91d99bb77823a5a0222468787e55c436dfbd6d674bdb1ed1fd161966718` = 19 errors / 87 markers.

## Findings

Source of truth: recovered original `Assembly-CSharp.dll` sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`, Cpp2IL-lifted IL
(`guestroutinecontroller.il`, 5516 lines, 38 methods), lifted decompile from
ilspycmd 11.3.0.10298, cross-checked against `C:\taming\baseline_wave3` and owner
`pool_v6` clean-file conventions (`TouchRefuseCoverRules.cs`, `FadeInOut.cs`).

Baseline error classes fixed (19): CS0019 `object - int` arithmetic in `TickGuest`,
`TickGuestFace`, `ApplyGuestActionEffects`; CS0030 casts in the nested state machine
`MoveNext` methods and `IsPlayerIdle`; CS0122 private accesses (`step3SlotIndex` →
public `GetStep3SlotIndex()`, nested `_003C..._1__state` fields removed with the
state machines).

Raw-IL oddities preserved verbatim (not "cleaned up"):
- `DanaResponseSequenceCoroutine` entry guard `player == null && GameStateManager.Instance == null` is asymmetric in the IL; kept as-is.
- `TickGuestFace` gender-tail asymmetry: `suspicion >= 100` path requires `gender == M && !myDickVisitDone`; the `Suspecting` ≥90 + lewd path requires only `gender == M`.
- `TickAtCounterStep3Check` tail returns `true` for outfits other than `Top1Bot2`/`Top1Bot1`, when `IsMasturbating`, `boobsCaressAcceptedThisTurn`, or `suspicion >= 100`; only the inner safe/no-lewd branch returns `false`.

Recovered tables (`ApplyGuestActionEffects`, from raw IL arm constants):
- GrabBoob base: T3 10, T4 8, T5 6, T6 4; delta Low/Mid/High: T3 -10/-5/5, T4 -5/3/5, T5 5/7/10, T6 10/5/5.
- SuckBoob base: T3 15, T4 12, T5 9, T6 6; delta Low/Mid/High: T3 -15/-10/5, T4 -10/-7/5, T5 4/12/8, T6 10/15/10.
- Tier1/Tier2/other arms fall through with delta=0, base=0f and still call `ChangeArousal(0)`/`AddOrgasm(0)` and log; action states other than Grab/Suck return immediately.

**HYPOTHESIS / IL-loss ledger (27 tagged sites in the override):**
1. `TickApproaching`: `1-{0}` string built with `string.Format`, lost `il2cpp_value_box` argument assumed to be `slot` (int) — the only integer in scope for the per-slot step-2 variant key.
2. `ShowMyDickChoiceDelayedCoroutine`: lost target `@180433420` + offset `+20` restored as `PlayerActionSequencer.Instance.IsBusy` guard; offset `+58` on `ChoiceUI.Instance` restored as `isActive`.
3. `TickGuestAction`: lost target `@18041E210` restored as `DanaVoiceManager.Instance.PlayRandomCustomerTouch()` under a null check.
4. `ApplyGuestActionEffects`: two dropped `il2cpp_value_box` arguments to `string.Format(LangManager.T(key2), ...)` restored as `(delta, baseAmount)`.
5. Collapsed Cpp2IL switch guards in `TickGuest` (status enum order) and `ApplyGuestActionEffects` (tier arms) reconstructed from arm bodies/constants.
6. `newobj NullReferenceException` lifted paths in `TickAtCounterStep3Check`, `TickGuestAction`, `IsPlayerIdle`, `DanaResponseSequenceCoroutine` restored as ordinary null guards returning the natural default.
7. Compiler-generated nested types (`_003CDanaResponseSequenceCoroutine_003Ed__25`, `_003CShowMyDickChoiceDelayedCoroutine_003Ed__20`, `_003C__DisplayClass20_0`) replaced by ordinary `yield return` iterators and a lambda callback — public API and all private method signatures preserved. This is why audit lists those members as missing (intentional, same precedent as pool_v6).

## Changes

Added:
- `taming/tam23/helpers/agent-46/Assets/Scripts/Assembly-CSharp/Reception/Controllers/GuestRoutineController.cs` — full-file clean override (25092 bytes, 867 lines, sha256 `779de78739d0b42ea43090a87120154f16cbc72e9a3eb2ae5570bf1ab88dcbca`), namespace `Reception.Controllers`, 0 active markers, 0 hard markers, 27 HYPOTHESIS tags, no TODO/FIXME/HACK/placeholder/stub words.
- `taming/tam23/helpers/agent-46/evidence/verify_slice.json` — slice verify result.
- `taming/tam23/helpers/agent-46/evidence/audit_override.json` — member/fidelity audit against lifted ilspy reference + raw IL.
- `taming/tam23/helpers/agent-46/evidence/fidelity_scan.json` — string/artifact scan.
- `reports/helpers/tam23-agent-46.md` — this report.

No other repo files touched.

## Verification

All commands run from `C:\dgps4-a46` on the final file:

1. Slice verify (`verify_slice.py --label tam23-agent-46 --override-root C:\dgps4-a46\repo\taming\tam23\helpers\agent-46 --files Reception/Controllers/GuestRoutineController.cs`):
   - before: errors 12849 / files_with_errors 111 / zero_error 277 / zero_error_zero_markers 275 / markers 23496 / hard 0
   - after: errors 12830 / files_with_errors 110 / zero_error 278 / zero_error_zero_markers 276 / markers 23409 / hard 0
   - target delta: errors -19, markers -87; `clean_0e_0mk: true`; `all_targets_clean: true`; `zero_regressions: true`; `regressions: []`; `non_target_changes: []`; `non_target_marker_changes: []`; `hard_regressions: []`; `conservation` PASS.
2. Forbidden/suspicious token scan inside override: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0, TODO/FIXME/HACK/placeholder/stub/fake 0, `default;` 0, `= default` 0, `(nint)0 == 0` 0, `new NullReferenceException` 0, `6442450944` 0.
3. `audit_override.py` (cache `C:\dgps4-a46\work\tam23\il_cache`): types ref=4 cand=1 missing=3 (the three compiler-generated nested types), methods ref=41 cand=43 missing=4 (the generated state-machine methods), fields ref=16 cand=3 missing=8 (all generated backing fields); suspicious: NotImplementedException/NotSupportedException/throw new Exception/return default/return null 0, HYPOTHESIS 27, IL_comment 0, NoteDecompilerIssue 0, Method not found @ 0; raw IL cache 5516 lines, 38 methods.
4. `fidelity_scan.py`: `strings_in_cand_not_in_IL: []`; `strings_in_cand_not_in_ilspy_ref: ["1-{0}"]` (present in raw IL, only the Cpp2IL placeholder `1-{arg}` in the lifted ref — expected); artifact counts cand: lost_switch_const 0, uninit_guard 0, throw_nre_artifact 0, default_literal 0, uninitialized_default 0; notes_cand 0.

## Handoff / Next steps

- Override is ready for owner a56 to merge into the cluster-I pool: path `taming/tam23/helpers/agent-46/Assets/Scripts/Assembly-CSharp/Reception/Controllers/GuestRoutineController.cs`.
- Stateful QA (in-Unity runtime test) is not available on this headless RDP; orchestration logic was verified by Roslyn compile + raw-IL semantics only. The 7 HYPOTHESIS items above are the only non-literal reconstructions; if an in-game trace contradicts `PlayerActionSequencer.IsBusy`, `DanaVoiceManager.Instance`, or the `1-{0}` slot key, revisit those tagged sites first.
- Cluster-I remaining files after this override: baseline 110 files with errors overall; owner pool_v6 + this override leave only the other assigned tail files for a48/a54.

---

# Round 3 — deep raw-IL audit of 6 post-pool_v5 files + 3 refined overrides

Date: 2026-01-01. Branch `agent-46/help-tam23`. Round-2 delivery is the commit
above (`9df20812`); this round adds an independent raw-IL audit
(`ilspycmd -il -t <Type>`) of the six pool_v8 files that a53's round-2 audit did
not deep-audit, plus three refined full-file overrides under
`taming/tam23/helpers/agent-46/round3/`.

## Round 3 Summary

Audited files: `BraPeekSlider.cs`, `LockerMiniGame/ArinStandingLook.cs`,
`LockerMiniGame/LockerLobbyReturn.cs`,
`Reception/Controllers/TouchRefuseCoverRules.cs`, `WRMY/Legal/LicenseMenu.cs`,
`WRMY/Lobby/MapClickGuard.cs`.

Verdicts:

| File | Verdict | Baseline e/mk | After e/mk | HYP | Action |
|---|---|---|---|---|---|
| `LockerMiniGame/LockerLobbyReturn.cs` | FIXED (4 saved-local/register-tracking defects) | 10 / 37 | 0 / 0 | 8 | new override delivered |
| `LockerMiniGame/ArinStandingLook.cs` | PASS + annotation/fidelity fixes | 12 / 32 | 0 / 0 | 7 | refined override delivered |
| `BraPeekSlider.cs` | PASS + annotation fixes | 16 / 57 | 0 / 0 | 13 | refined override delivered |
| `Reception/Controllers/TouchRefuseCoverRules.cs` | PASS (no defect) | 2 / 48 | 0 / 0 | 7 | pool_v8 retained |
| `WRMY/Legal/LicenseMenu.cs` | PASS (no defect) | 19 / 33 | 0 / 0 | 5 | pool_v8 retained |
| `WRMY/Lobby/MapClickGuard.cs` | PASS (no defect) | 13 / 35 | 0 / 0 | 7 | pool_v8 retained |

Full per-file evidence, raw-IL RVAs/offsets and HYPOTHESIS ledgers are in
`taming/tam23/helpers/agent-46/round3/evidence/round3_audit.md`.

## Round 3 Findings

1. **LockerLobbyReturn.cs — confirmed defects (Cpp2IL register-tracking artifacts).**
   - `Start` (RVA 0x1388fc): IL_0005 writes `LockerFlow.Pending = None` and the
     lifted code then re-reads the static at IL_003c/005a, IL_04e1, IL_0318,
     IL_039e and IL_040f. Taken literally every outcome branch is dead: no
     `lockerResult`/`lockerClearStage` write, no cleared cutscene, no
     `RoomDoneMonologue`, no `SkillOfferTalk`. Original captured the pre-clear
     value in a register; restored via saved `LockerReturn pending =
     LockerFlow.Pending;` (tagged HYPOTHESIS with raw IL offsets).
   - `Start` player-snap block (IL_0255-IL_0295): IL zeroes `fadeDuration`, calls
     `ShowPlayer(playerKey)`, then re-loads the already-zeroed field to
     "restore" it. Fixed with saved `float fadeDuration`.
   - `SnapMap` (RVA 0x139150): `moveDuration` zeroed then re-read from the field
     after `MoveTo(mapName)`; fixed with saved `float moveDuration`.
   - `SnapPlayer` (RVA 0x139378): same `fadeDuration` zero/re-read pattern; fixed
     with saved `float fadeDuration`.
   - Declared IL-loss blockers kept visible: `SkillOfferTalk` d__13.MoveNext
     jump-table loss (fail-closed `return false`), `Start` lost call
     `@1803EDCE0` (HYP `RefreshPlacement()`), `Start` lost construction
     `@1803F2F90` (HYP `PlayClearedSequence()`, matched against genuine
     `LockerCutscene.cs:1371`), `RowSprite` lost `@1812BF240` (HYP preserved
     reflection contract). `RoomDoneMonologue.MoveNext`, `Talk.MoveNext` and
     `RowSprite` were verified against raw IL.

2. **ArinStandingLook.cs — PASS, annotation/fidelity override.**
   - Raw IL confirms `SeasonOutfit` month ranges (3-5→1, 6-8→2, 9-11→3, else 4;
     null DataManager/nowPlayer→2), `ApplyDaily` order, `ApplyGown` 8 toggles,
     `SetHat`/`SetMask` `Show(field, on)`, `Show`, ctor defaults
     (`outfits = new Sprite[4]`, `sunglassesOutfit = 2`, defaults 1/1/1).
   - Fixed: `Child` had an extra `if (transform != null)` guard not in the raw IL
     (raw IL dereferences `base.transform.Find(name)` and has a synthetic
     `newobj NRE; ret` exit for null transform) — guard removed, return-null
     child path and lost `stind.ref` restore documented with raw IL offsets.
   - Annotated: `ResetFace` passes two never-assigned bool locals (loc4/loc5) as
     `false, false` — now tagged HYPOTHESIS. Refined HYP comments for `ApplyGown`
     lost tail (`Invalid instruction: 828 ... Jump target not found in method:
     0x1804A5D80`, synthetic NRE throw) and `SetSunglasses` full body loss (RVA
     0x2667, 11 bytes, only decompiler-issue note + ret; `Show(sunglasses, on)`
     inferred by symmetry with SetHat/SetMask).

3. **BraPeekSlider.cs — PASS, annotation-only override.**
   - Raw IL 2777 non-blank lines / 23 methods. `Update` really calls
     `Refresh(true)` (ILSpy's `?.Refresh()` is misleading);
     `UpdateWarningVisual` reads `SleepCutController::stirDangerShown` directly
     (equivalent to `Instance.IsStirDanger`); `OnPointerUp` sign masks fold to
     `currentStep > 0`; `OnEnable`/`Apply` RoundToInt mapping, `Awake`,
     `OnDisable`, ctor defaults verified.
   - Added missing HYPOTHESIS tags: `Activity` `slider.value + 1f` (raw IL adds
     unassigned loc 3 after storing `get_value()` in loc 4), `OnPointerUp`
     `float from = slider.value` (early-return test and penalty multiply read
     unassigned loc 1 aliasing the value in loc 3), `ApplyStep` three
     `String::Format` templates (`panty{0}`, `{0}_{1}`, `{0}_wet_{1}`) whose
     `il2cpp_value_box` arguments were lost (recovered as `step` / `wetLevel`).

4. **TouchRefuseCoverRules.cs — PASS (no change).** Raw IL 1171 lines, 4 methods:
   `GetRefuseCoverArm` branch-by-branch, `GetBaseCoverForCategory` (lost jump
   table → `AssCover` HYP, `cat > 5` → null), `TryCombineCover` A/A1 and C arms,
   masturbation `BoobPlayCover`/`MankoPlayCover`/`NipplePlay_AssCover` arms and
   post-combine top/C branches all match pool_v8 override; null-state synthetic
   NRE → `return null` is the only declared HYP.

5. **LicenseMenu.cs — PASS (no change).** All 10 methods checked against raw IL
   and ILSpy: `get_Language`, `Awake` (`m_OnClick.AddListener` = `onClick`),
   `Update`, `Refresh` (605-line body: PlayerPrefs → `_lang`,
   `LockerTexts.Get(labelKey)`, buttonLabel, SetSprite x2, buttonScales
   guards/selection, Vector3 scale math HYP, `openButton.transform` RectTransform
   type test with unresolved `@18032B9E0` early-return path HYP, sizeDelta *
   scale HYP, titleText, ApplyFont x3, panel activeSelf → FillBody), `Open`,
   `Close`, `SetSprite`, `FillBody`, `ApplyFont` (`_lang == 4` simplified font
   path, `_styles` memo, fontStyle restore), ctor (5-element arrays,
   `buttonScales` InitializeArray `F603F94B...` = 5×1f confirmed by ILSpy,
   `labelKey = "legal.button"`, `_lang = -1`).

6. **MapClickGuard.cs — PASS (no change).** Raw IL 731 lines, 6 methods; object
   initializer throw paths and `Get()` null/instance paths match; 7 HYP declared.

## Round 3 Changes

Added under `taming/tam23/helpers/agent-46/round3/`:
- `Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerLobbyReturn.cs` — 18669 B,
  621 lines, sha256 `68815e1bdf3a544f790a436059afbbaeccede20a9ffce4d1b896616f85397fb9`,
  8 HYPOTHESIS tags, replaces pool_v8 `e4cdf3ea...` (saved-local fixes).
- `Assets/Scripts/Assembly-CSharp/LockerMiniGame/ArinStandingLook.cs` — 7444 B,
  262 lines, sha256 `8a0e78f39242c913012d6121e4a3ba58ae274e5602f10ba1a1de0794b05ebec1`,
  7 HYPOTHESIS tags, replaces pool_v8 `24ce689d...`.
- `Assets/Scripts/Assembly-CSharp/BraPeekSlider.cs` — 15522 B, 571 lines, sha256
  `11c08c65ac88f194aca766f0992afe6d1b7cde3f5ba2906f06942a1685966b76`, 13
  HYPOTHESIS tags, replaces pool_v8 `e0817644...`.
- `evidence/round3_audit.md` — per-file audit report, raw-IL RVAs/offsets,
  verdicts, HYPOTHESIS ledger, hashes.
- `evidence/r3_overrides3.json` — isolated compile verify of the 3 overrides.
- `evidence/r3_combined_final.json` — combined 36-file round-3 pool verify.
- `reports/helpers/tam23-agent-46.md` — this Round 3 section.

Pool_v8 overrides for `TouchRefuseCoverRules.cs` (`2b532d1d...`),
`LicenseMenu.cs` (`f3282c3e...`) and `MapClickGuard.cs` (`445e28d3...`) were
audited and left unchanged. No other repo files touched.

## Round 3 Verification

1. `work/tam23_r3/tools/verify_slice.py --label r3_overrides3 --override-root
   work/tam23_r3/r3_overrides` (baseline `C:\taming\baseline_wave3`, 388 sources,
   Roslyn csc 10.0.405):
   - before: 12849 errors / 111 files_with_errors / 277 zero_error / 271
     zero_error_zero_markers / 23496 markers / 0 hard
   - after: 12811 errors / 108 / 280 / 278 / 23370 / 0 hard
   - target delta -38 errors / -126 markers; conserved true; all_targets_clean
     true; zero_regressions true; regressions `[]`; non_target_changes `[]`;
     non_target_marker_changes `[]`; hard_regressions `[]`.
   - per file: BraPeekSlider 16/57→0/0 (13 HYP), ArinStandingLook 12/32→0/0
     (7 HYP), LockerLobbyReturn 10/37→0/0 (8 HYP).
2. `verify_slice.py --label r3_combined_final --override-root
   work/tam23_r3/combined_r3` (36-file round-3 reference pool = pool_v8 @
   `42177b84` + round-2 `GuestRoutineController.cs` + the 3 round-3 overrides):
   - before 12849 / 111 / 277 / 271 / 23496 / 0 hard → after 12125 / 75 / 313 /
     307 / 21750 / 0 hard; target delta -669 errors / -1746 markers; non-target
     -55 errors across the 7 expected consumers (`ArinRequest -2`,
     `FaceController -2`, `LockerMiniGame/ArinLobbyFlow -10`,
     `MassageTutorial -18`, `PartCondition -12`, `RageReaction -9`,
     `SleepCutController -2`); total -724 conserved; all_targets_clean true;
     zero_regressions true; no marker/hard regressions.
3. Marker scan on the 3 delivered overrides: `//IL_` 0, `NoteDecompilerIssue` 0,
   `Method not found @` 0, hard markers 0; all 3 `clean_0e_0mk: true` in both
   verify JSONs.

## Round 3 Handoff / Next steps

- Owner a56/a50: merge the 3 overrides from
  `taming/tam23/helpers/agent-46/round3/Assets/Scripts/Assembly-CSharp/...` over
  the corresponding pool_v8 files (LockerLobbyReturn, ArinStandingLook,
  BraPeekSlider). `TouchRefuseCoverRules.cs`, `LicenseMenu.cs` and
  `MapClickGuard.cs` need no change.
- Remaining HYPOTHESIS/IL-loss items are listed per file in
  `round3/evidence/round3_audit.md`; the only fail-closed behavior is
  `LockerLobbyReturn.SkillOfferTalk` d__13.MoveNext (`return false`), because its
  six-state jump table is unrecoverable from the available Assembly-CSharp IL.
- Stateful in-Unity QA was not run on this headless RDP; verification is Roslyn
  compile + raw-IL branch matching.
