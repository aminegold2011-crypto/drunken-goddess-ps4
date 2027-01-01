# tam13 — Assembly-CSharp IL-recovery helper (agent-15)

## Summary

Helper delivery for `tam13`: **17 full-file Assembly-CSharp C# overrides** that all
compile with **0 Roslyn errors and 0 active recovery markers** (`//IL_`,
`NoteDecompilerIssue`, `Method not found @`) on this RDP's calibrated full tree:

- **3 new IL reconstructions by agent-15 this session**: `ButtonHoverScale.cs`,
  `MassageModeUI.cs`, `PainFlash.cs`.
- **14 carried-forward clean overrides, re-verified unchanged here** (13 from tam02
  helper branches + `ChangingRoomManager.cs` from tam08 helper agent-21): clean 0/0
  overrides that already existed on helper branches (never merged to main, still
  failing in this tree's baseline). Provenance commits are listed below and in
  `evidence/manifest.json`; this session did not redo their IL reconstruction.

Deliverables:

- Branch: `agent-15/help-tam13` (commit `09f8537e` for the 3 fresh files, `b7b4c906`
  adding 13 re-verified tam02 files, plus the follow-up commit adding
  ChangingRoomManager and updated evidence)
- Helper drop: `taming/tam13/helpers/agent-15/Assets/Scripts/Assembly-CSharp/**`
- Evidence: `taming/tam13/helpers/agent-15/evidence/{manifest.json, compile_run.txt}`
- Recovered DLL: `C:\taming\GameAssemblies\Assembly-CSharp.dll` (same bytes as
  `C:\taming\il\Assembly-CSharp.dll`), 3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`
- Decompilers/tools: `ilspycmd` 11.3.0.10298 (`C:\taming\dotnettools11\ilspycmd.cmd`)
  for `-il -t <type>` dumps, `C:\taming\tools\compile_real.py` Roslyn harness.
- No tam12 marker files (`ActionEntryButton.cs`, `ArinNextPanel.cs`,
  `CommandExecutor.cs`, `WRMY/Lobby/HStatusPage.cs`) were touched.

Per-file results (baseline `C:\taming\logs\a15_base.json`, after
`C:\taming\logs\trial_a15d.json`):

| File | Baseline err / markers | After err / markers | SHA-256 | Bytes | Provenance |
|---|---|---|---|---|---|
| `ButtonHoverScale.cs` | 16 / 23 | 0 / 0 | `4fdf375417219ceb65686efef683adea56192cb6c42e6fa50f0c6be4865020b1` | 3656 | new (agent-15) |
| `MassageModeUI.cs` | 53 / 73 | 0 / 0 | `c86c5b530eccd964d2e54ded0f53a930287e57e120026655928492fc54e8860b` | 7706 | new (agent-15) |
| `PainFlash.cs` | 32 / 48 | 0 / 0 | `8859f9d0a807497e6f47b7f68634e58037bf568c992182b544a0d8cc6b4ed7d4` | 9873 | new (agent-15) |
| `BubbleLine.cs` | 17 / 49 | 0 / 0 | `220bcf4bd1798756da30bc9bbfd20f2eb56643ac75eee9a5ba4f096c84e5e120` | 4513 | agent-16 `b705d218` |
| `CustomerManager.cs` | 29 / 69 | 0 / 0 | `d0d1670ebc6da96ea11111a4199893a969ba1771eccd765168cd70532fe96781` | 4817 | agent-3 `582f0b00` |
| `FaceZoom.cs` | 20 / 46 | 0 / 0 | `d8e8e409baf1f73df711aa7ca39c548c1a466ea5bf773e7ceea536f68e7ec62d` | 6175 | agent-16 `b705d218` |
| `Hstatus1Manager.cs` | 4 / 29 | 0 / 0 | `541d089133f2d7e735cb96ec3b5df996ba8bb726abeb97dacaefe90dfe622d0e` | 10563 | agent-6 `8cff26b7` |
| `LockerMiniGame/LockerEntryDoor.cs` | 7 / 32 | 0 / 0 | `63541369465dc224033a2023bca190e4f9ea8b00d305770f162bf829caa5aa33` | 5573 | agent-55 `280febba` |
| `MassageGaugeUI.cs` | 23 / 102 | 0 / 0 | `1634654db84cabe1c32a494c51f3f9ea6f0f966fbaecc6f68ff2f30c1f341522` | 14946 | agent-46 `fabe80a0` |
| `MassageRejection.cs` | 22 / 85 | 0 / 0 | `c0cf00ecac533239a58a76955e17e82cdd8c760903bca6db3603c38114e6bf1e` | 4140 | agent-16 `b705d218` |
| `Reception/Controllers/DanaAssShakeVisual.cs` | 10 / 25 | 0 / 0 | `4b8a35c0e93bbe7d6060555afeb5e5b76fea0960308107550f861ed96e660585` | 4134 | agent-39 `d44b4d19` |
| `Reception/Data/GameState.cs` | 17 / 55 | 0 / 0 | `f14e16f5ea8676092b918549cdea0e2edec43924e16dabceb95ccca6544f3796` | 10604 | agent-46 `fabe80a0` |
| `Reception/Utils/GuestDebugUI.cs` | 5 / 20 | 0 / 0 | `a5d03f8f0a0da78ca442ae6ebdefae15a1cd662b50ac54bf52632e48689328bc` | 5428 | agent-39 `d44b4d19` |
| `SaveLoadPanel.cs` | 17 / 36 | 0 / 0 | `b35cfa89cf2eca3dd709dc70beb30897c13c67850adb607bc5174b8107d2ddb2` | 5011 | agent-16 `b705d218` |
| `TMPro/Examples/Benchmark01_UGUI.cs` | 18 / 79 | 0 / 0 | `0fbf51c0622d447621277f92e525b5b19becf2c5578e5f0c798384a21ff04be5` | 4440 | agent-46 `3edc9244` |
| `TMPro/Examples/TMP_TextSelector_A.cs` | 23 / 84 | 0 / 0 | `99ae949798d95f827a9ca33b3eeed774cfb2f2203599ddab8245065a61114cb1` | 4067 | agent-46 `3edc9244` |
| `LockerMiniGame/ChangingRoomManager.cs` | 422 / 825 | 0 / 0 | `187cd2604d618e09da4d84be67ef1ef8c3a54c405d7ff293fafe0fb9e893c507` | 43776 | agent-21 tam08 `bda32083` |

## Findings

### Harness calibration and tree state

The fresh RDP was provisioned with `combined_final` (388 raw Cpp2IL-lifted `.cs`
sources), 271 Unity/BCL reference assemblies (`C:\taming\unityrefs\refs2` plus the real
`System.Runtime.CompilerServices.Unsafe.dll`), and the recovered DLL above. Baseline
full-tree compile: `rc=1, sources=388, refs=271, errors=12214, files_with_errors=118,
files_zero_error=270, files_zero_error_zero_markers=249`. This differs from owner
a59's merged-tree calibration (12245 err / 167 refs), so all deltas here are computed
against this RDP's own `a15_base.json`; per-file before/after counts match the owner's
ranking numbers.

`git log --all` shows 30 clean overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/`
on tam02 helper branches, but origin/main has no `taming/` tree and `combined_final`
still contains the raw failing versions of most of them. I therefore tested the
unclaimed tam02 clean overrides unchanged against this tree: all 13 listed above
compile 0/0 with 0 regressions, recovering -212 more errors and +13 zero+0mk. Files
already claimed/delivered by active tam13 helpers or owner a59 (e.g. `ActionListPanel`,
`OrderSlotDrag`, `ChatStageBox`, `TimerGauge`, `ArinFaceScript`, `ArinChat`, `LineFormat`,
`MassageActionTable`, `MapHitArea`, `MapClickGuard`, `StrainResolver`, `SoundManager`,
`Benchmark04`, `TMP_UiFrameRateCounter`) were excluded from the carry-forward set; the
two current overlapping assignments to avoid clobbering are noted in Handoff.

Widening the same historical scan to all helper/candidate paths found 0-marker
overrides for three top failing files from tam08 helpers. `FacePartTransitions.cs`
(agent-29 `deef0da7`) and `LockerMiniGame/ChangingRoomManager.cs` (agent-21 `bda32083`)
both compiled 0/0 with 0 regressions in my trial tree (trial_a15c: errors 11901 -> 10957;
the third, `MeasureDetailPage.cs` agent-7 `d477f92f`, still has 295 errors against this
tree's cross-file API and was not included). `FacePartTransitions.cs` was left out of my
drop because agent-9 owned and delivered that slice fresh during this session (also
0/0); I messaged a9 with the historical pointer. `ChangingRoomManager.cs` was unclaimed
(a11 had explicitly skipped it) and is included in my drop: 422/825 -> 0/0 (-422 errors,
+1 zero+0mk).

### ButtonHoverScale.cs (new; RVA evidence)

IL RVAs from the recovered DLL: `SetSelectable` 0xb5b9c, `SetHoverScale` 0xb5bb4,
`Awake` 0xb5bcc, `Update` 0xb5c38, `OnDisable` 0xb5e60, `OnPointerEnter` 0xb5ee0,
`OnPointerExit` 0xb5ef8, `ScaleTo` 0xb5f10, `IsInteractable` 0xb5f70, `.ctor` 0xb5ff8,
`<ScaleTo>d__14::MoveNext` 0x1e147c. `Awake` caches `GetComponent<RectTransform>()` and
stores `localScale` in `originalScale`/`currentTarget`; `Update` targets
`originalScale * hoverScale` while hovering an interactable control (`selectable == null`
or `selectable.interactable`) and `originalScale` otherwise, restarting `ScaleTo` when
the target changes past the epsilon. `OnDisable` snaps `localScale` back to
`originalScale`; `OnPointerEnter/Exit` only toggle `isHovering`. Unrecovered serialized
default values are labelled `HYPOTHESIS` in the file header.

### MassageModeUI.cs (new; RVA evidence)

Nested `Mode`/`Layout`/`Move` types, serialized fields and tooltips recovered from the
raw Cpp2IL fields and IL. `Awake` sets `Instance = this`, resolves the mode
(`editorPreview` + editor-preview hook, else `DataManager.instance.nowPlayer.smChoice`
1 -> `SRoute`, 2 -> `MRoute`, otherwise `Normal`), finds the matching `Layout` and
applies it. `EnterSM(bool isS)` / `ExitSM()` switch the S/M layout and restore saved
active states and rect positions; `Save`, `ApplyMove`, `Apply`, `Find`, `ResolveMode`
reconstructed per IL. The editor-preview call lost in Cpp2IL (unresolved-method note)
is wrapped as an editor-only `HYPOTHESIS` guarded block; the file header lists all
HYPOTHESIS-labelled inferences.

### PainFlash.cs (new; RVA evidence)

IL RVAs: `Flash` 0x828b4, `Play` 0x82a74, `Run` 0x82b88, `SetAlpha` 0x82bcc,
`Create` 0x82be8, `EdgeSprite` 0x83424, `Edge` 0x836e8, `OnDestroy` 0x837bc, `.ctor`
0x83808, `<Run>d__12::MoveNext` 0x1d0e18. Recovered logic:

- `Play`: if `isActiveAndEnabled`, `num = thickness > 1f ? thickness : 1f`,
  `_image.pixelsPerUnitMultiplier = 64f / num`, `StopCoroutine(_run)` when non-null,
  `_run = StartCoroutine(Run())`.
- `Run` state machine: `t=0`; while `t < inTime` { `t += Time.unscaledDeltaTime`;
  `SetAlpha(t / inTime * peakAlpha)`; yield null; }; `t=0`; while `t < outTime` {
  `t += Time.unscaledDeltaTime`; `u = 1f - t / outTime`; `SetAlpha(u * u * peakAlpha)`;
  yield null; }; `SetAlpha(0f)`; `_run = null`.
- `Create`: scans `FindObjectsByType<RectTransform>(FindObjectsInactive.Include,
  FindObjectsSortMode.None)` for a `MaskArea` whose parent is `Body` and whose scene is
  valid; logs warning `"[PainFlash] Canvas/Body/MaskArea not found"` when absent; else
  creates sibling `"PainFlash"` with `RectTransform`+`Image`, copies layer, parent,
  anchorMin/anchorMax/pivot/anchoredPosition/sizeDelta, sibling index +1,
  `raycastTarget=false`, `sprite=EdgeSprite()`, `type=Sliced`, `fillCenter=true`,
  `AddComponent<PainFlash>()`, `_image=image`, `SetAlpha(0f)`.
- `EdgeSprite`: cached `130x130` `RGBA32` `Texture2D` named `"PainFlashEdge"` (Clamp,
  Bilinear), 16900 pixels; `alpha = 255 * (1 - (1 - Edge(x)) * (1 - Edge(y)))`;
  `Sprite.Create(texture, rect, pivot, 100f, 0u, FullRect, border)`.
- `Edge(int distance)`: `t = Clamp01(1 - (distance + 0.5f) * (1f/64f)); return t*t*t`
  (IL confirms `0.015625f` = 1/64 and the cube).
- `OnDestroy`: `if (s_instance == this) s_instance = null`.

`HYPOTHESIS` labels in `PainFlash.cs` (lost in Cpp2IL IL recovery):

1. `tint` default: IL `.ctor` shows only a zero store plus
   `Unmanaged memory load: [181F45AC0]`; set to `Color.white` because a zero/transparent
   tint would make the flash invisible.
2. `SetAlpha`: IL only shows `ldfld _image` + `call Graphic::set_color` with lost struct
   init; reconstructed as `new Color(tint.r, tint.g, tint.b, a)`.
3. `Flash()` delegates to `Play()`: recovered IL has Play's body inlined into Flash with
   `s_instance` loads lost (`Behaviour+40` = Image, `Behaviour+48` = Coroutine);
   raw `PartCondition.cs` contains the same inlined sequence.
4. `EdgeSprite`: lost `Color32` ctor (`RVA 0x1803EDE40`) reconstructed as white RGB with
   computed alpha; lost struct defaults reconstructed as `Rect(0,0,130,130)`,
   pivot `(0.5,0.5)`, border `Vector4(64,64,64,64)` (matches `EdgePx` and the
   `64f/thickness` multiplier; `130 = 64 + 2 + 64`); `FullRect` is
   `default(SpriteMeshType)` already present in IL.

Cross-file coupling discovered: raw `PartCondition.cs` directly references the nested
compiler-generated class `PainFlash._003CRun_003Ed__12` (constructor + fields
`_003C_003E1__state`, `_003C_003E4__this`). The override keeps that nested class with
clean IL-semantics `MoveNext` instead of using a C# `yield` iterator, so
`PartCondition.cs` remains at its baseline 94 errors (no regression).

### Carried-forward tam02/tam08 overrides (re-verified)

Extracted with `git show <commit>:<path>` from commits `b705d218` (agent-16),
`582f0b00` (agent-3), `8cff26b7` (agent-6), `280febba` (agent-55), `fabe80a0`
(agent-46), `d44b4d19` (agent-39), `3edc9244` (agent-46), plus tam08 helper agent-21
`bda32083` for `LockerMiniGame/ChangingRoomManager.cs`
(`taming/tam08/helpers/agent-21/Assets/Scripts/Assembly-CSharp/LockerMiniGame/ChangingRoomManager.cs`).
Full-tree compile confirms 0 errors / 0 markers for all 14 and 0 regressions; no content
was edited. Original IL RVA evidence and HYPOTHESIS labels are in the source commits'
manifests/reports and inline comments (e.g. `MassageGaugeUI` scene-recovered defaults,
`LockerEntryDoor` 13->0 IL reconstruction, `ChangingRoomManager` 422->0 reconstruction).
These are re-validated historical clean overrides, not new tam13 derivations.

## Changes

Added on branch `agent-15/help-tam13` (helper drop convention matching agent-11):

- `taming/tam13/helpers/agent-15/Assets/Scripts/Assembly-CSharp/` — 17 `.cs` overrides
  (3 new + 14 re-verified historical overrides with relative subpaths preserved)
- `taming/tam13/helpers/agent-15/README.md`
- `taming/tam13/helpers/agent-15/evidence/manifest.json`
- `taming/tam13/helpers/agent-15/evidence/compile_run.txt`
- `reports/helpers/tam13-agent-15.md`

No other repo files modified. No game binaries/media/secrets committed.

## Verification

Commands run (from `C:\dgps4-a15`):

```powershell
python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\combined_final --log C:\taming\logs\a15_base.log --json C:\taming\logs\a15_base.json
# {"rc": 1, "sources": 388, "refs": 271, "errors": 12214, "files_with_errors": 118, "files_zero_error": 270, "files_zero_error_zero_markers": 249}

python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\trial_a15 --log C:\taming\logs\trial_a15.log --json C:\taming\logs\trial_a15.json
# {"rc": 1, "sources": 388, "refs": 271, "errors": 12113, "files_with_errors": 115, "files_zero_error": 273, "files_zero_error_zero_markers": 252}

python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\trial_a15b --log C:\taming\logs\trial_a15b.log --json C:\taming\logs\trial_a15b.json
# {"rc": 1, "sources": 388, "refs": 271, "errors": 11901, "files_with_errors": 102, "files_zero_error": 286, "files_zero_error_zero_markers": 265}

python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\trial_a15c --log C:\taming\logs\trial_a15c.log --json C:\taming\logs\trial_a15c.json
# {"rc": 1, "sources": 388, "refs": 271, "errors": 10957, "files_with_errors": 100, "files_zero_error": 288, "files_zero_error_zero_markers": 267}
# (trial_a15b + FacePartTransitions + ChangingRoomManager + MeasureDetailPage; MeasureDetailPage still 295 errors and was reverted)

python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\trial_a15d --log C:\taming\logs\trial_a15d.log --json C:\taming\logs\trial_a15d.json
# {"rc": 1, "sources": 388, "refs": 271, "errors": 11479, "files_with_errors": 101, "files_zero_error": 287, "files_zero_error_zero_markers": 266}
```

Per-file after values from `trial_a15d.json`: all 17 files 0 err / 0 markers. Marker
scan for `//IL_`, `NoteDecompilerIssue`, `Method not found @` over the helper directory:
0 matches in 17 files. Regression diff vs `a15_base.json` (per-file errors normalized to
`/` path and per-file markers): `regressions_errors []`, `regressions_markers []`.

Totals across all 17: errors 12214 -> 11479 (-735), files_with_errors 118 -> 101 (-17),
files_zero_error 270 -> 287 (+17), files_zero_error_zero_markers 249 -> 266 (+17).
Fresh 3 only: errors 12214 -> 12113 (-101), zero+0mk 249 -> 252 (+3).
First 16 only (trial_a15b): errors 12214 -> 11901 (-313), zero+0mk 249 -> 265 (+16).
ChangingRoomManager alone on top of the 16: errors 11901 -> 11479 (-422), zero+0mk 265 -> 266.

Failures observed and fixed during this slice (recorded honestly):

- First `PainFlash.cs` rewrite used a C# `yield` iterator and removed the nested
  `<Run>d__12` class: full-tree compile gave 12115 errors and zero+markers stayed 251
  because `PartCondition.cs` went 94 -> 96 errors. Restored the nested class ->
  12113 errors, `PartCondition.cs` back to 94.
- A header comment quoted the literal marker string `Method not found @...`; the
  harness marker scan counted it, so the comment was reworded to keep markers 0.
- `LanguageManager.cs` was inspected and skipped: Cpp2IL lost 12 non-ASCII string
  literals (`"??"` placeholders) not recoverable from the recovered DLL.
- `MeasureDetailPage.cs` (earlier assigned slice) was deferred after ILSpy 9.1 crashed
  and the remaining content had wide lost-literal/layout damage; owner a59's 10:56 chat
  reassignment was noted (`SubPoseTogglePill.cs`, `Reception/UI/ObedienceLevelHint.cs`).
  Both were decompiled with ILSpy 11 (`work/tam13_15/ilspy_11/`): `SubPoseTogglePill`
  `Build()`/`Chevron` have many lost Vector2/Color constants and `ObedienceLevelHint`
  has lost Color/Vector layout constants; no clean candidate was delivered for them
  in this pass (honest partial slice).
- Historical clean override for `WRMY/Lobby/MeasureDetailPage.cs` (tam08 helper agent-7
  `d477f92f`) was tried in `trial_a15c`: still 295 errors against this tree's cross-file
  APIs (first errors: line 562 `Cannot convert type 'object*' to 'object'`, line 574
  `Cannot convert type 'int' to 'UnityEngine.Font'`). Reverted, not included in drop.
- Historical clean override for `FacePartTransitions.cs` (tam08 helper agent-29
  `deef0da7`) compiled 0/0 with 0 regressions in `trial_a15c`, but agent-9 delivered a
  fresh override for the same file during this session (chat 11:07Z); left out of my drop
  to avoid clobbering that slice, and a9 was messaged with the historical pointer.

Unity editor import/compile and runtime behavior remain **PENDING** (no Unity editor on
this host); the evidence here is Roslyn compile + IL reconstruction against the
recovered DLL. This helper drop does not claim the 388-source tree is a complete build.

## Handoff / Next steps

- Owner a59: copy `taming/tam13/helpers/agent-15/Assets/Scripts/Assembly-CSharp/**`
  into the tam13 tree and re-run the verification compile; all 17 files are 0/0 on this
  RDP's `combined_final` baseline and should yield -735 errors / +17 zero+0mk with 0
  regressions, subject to minor global-count differences from your 12245/167-ref
  baseline. If any of the 14 carried-forward files is duplicated by another helper or
  your own integration, prefer the newer commit and dedupe; the 3 fresh files
  (`ButtonHoverScale`, `MassageModeUI`, `PainFlash`) are only in this drop.
- Owner a59's 11:08Z done message notes tam13 was marked done before this refresh
  landed. My `ButtonHoverScale.cs` exposes `SetSelectable` (the API ActionListPanel's
  adaptation used), and `LockerMiniGame/ChangingRoomManager.cs` was unclaimed (a11
  skipped it per their manifest). Recommend reopening tam13 or taking the changed files
  as a follow-up integration pass; `FacePartTransitions.cs` from agent-9 is also still
  not in the 26-file done list per a9's chat note.
- `MassageModeUI.cs` was also on a56's 10:56 assignment list; it was already finished
  from my earlier 10:54 claim — dedupe as needed.
- Future helpers can mine `git log --all` for `Assembly-CSharp` paths (not only
  `taming/overrides`) for historical clean overrides not yet in combined_final and
  re-verify them the same way; claimed/delivered files were excluded here.
