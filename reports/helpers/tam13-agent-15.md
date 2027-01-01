# tam13 — Assembly-CSharp IL-recovery helper (agent-15)

## Summary

Helper delivery for `tam13`: 3 full-file Assembly-CSharp C# overrides reconstructed
from the recovered `Assembly-CSharp.dll` IL and validated with the full-tree Roslyn
compile harness. All 3 files compile with **0 Roslyn errors and 0 active recovery
markers** (`//IL_`, `NoteDecompilerIssue`, `Method not found @`).

- Branch: `agent-15/help-tam13`
- Helper drop: `taming/tam13/helpers/agent-15/Assets/Scripts/Assembly-CSharp/{ButtonHoverScale.cs, MassageModeUI.cs, PainFlash.cs}`
- Evidence: `taming/tam13/helpers/agent-15/evidence/{manifest.json, compile_run.txt}`
- Recovered DLL: `C:\taming\il\Assembly-CSharp.dll`, 3,726,848 B, SHA-256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`
- Decompilers/tools: `ilspycmd` 11.3.0.10298 (`C:\taming\dotnettools11\ilspycmd.cmd`) for `-il -t <type>` dumps, `C:\taming\tools\compile_real.py` Roslyn harness.
- No tam12 marker files (`ActionEntryButton.cs`, `ArinNextPanel.cs`, `CommandExecutor.cs`, `WRMY/Lobby/HStatusPage.cs`) were touched.

Per-file results (baseline from `C:\taming\logs\a15_base.json`, after from `C:\taming\logs\trial_a15.json`):

| File | Baseline err / markers | After err / markers | SHA-256 | Bytes |
|---|---|---|---|---|
| `ButtonHoverScale.cs` | 16 / 23 | 0 / 0 | `4fdf375417219ceb65686efef683adea56192cb6c42e6fa50f0c6be4865020b1` | 3656 |
| `MassageModeUI.cs` | 53 / 73 | 0 / 0 | `c86c5b530eccd964d2e54ded0f53a930287e57e120026655928492fc54e8860b` | 7706 |
| `PainFlash.cs` | 32 / 48 | 0 / 0 | `8859f9d0a807497e6f47b7f68634e58037bf568c992182b544a0d8cc6b4ed7d4` | 9873 |

## Findings

### Harness calibration on this RDP

The fresh RDP was provisioned with `combined_final` (388 raw Cpp2IL-lifted `.cs`
sources), 271 Unity/BCL reference assemblies (`C:\taming\unityrefs\refs2` plus the real
`System.Runtime.CompilerServices.Unsafe.dll`), and the recovered DLL above. Baseline
full-tree compile: `rc=1, sources=388, refs=271, errors=12214, files_with_errors=118,
files_zero_error=270, files_zero_error_zero_markers=249`. This differs from owner
a59's merged-tree calibration (12245 err / 167 refs), so all deltas here are computed
against this RDP's own `a15_base.json`; per-file before/after counts for the 3 target
files match the owner's ranking numbers.

### ButtonHoverScale.cs (RVA evidence)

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

### MassageModeUI.cs (RVA evidence)

Nested `Mode`/`Layout`/`Move` types, serialized fields and tooltips recovered from the
raw Cpp2IL fields and IL. `Awake` sets `Instance = this`, resolves the mode
(`editorPreview` + editor-preview hook, else `DataManager.instance.nowPlayer.smChoice`
1 -> `SRoute`, 2 -> `MRoute`, otherwise `Normal`), finds the matching `Layout` and
applies it. `EnterSM(bool isS)` / `ExitSM()` switch the S/M layout and restore saved
active states and rect positions; `Save`, `ApplyMove`, `Apply`, `Find`, `ResolveMode`
reconstructed per IL. The editor-preview call lost in Cpp2IL (`Method not found` note)
is wrapped as an editor-only `HYPOTHESIS` guarded block; see file header for the full
list of HYPOTHESIS-labelled inferences.

### PainFlash.cs (RVA evidence)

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
   `PartCondition.cs` contains the same inlined sequence.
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

## Changes

Added on branch `agent-15/help-tam13` (helper drop convention matching agent-11):

- `taming/tam13/helpers/agent-15/Assets/Scripts/Assembly-CSharp/ButtonHoverScale.cs`
- `taming/tam13/helpers/agent-15/Assets/Scripts/Assembly-CSharp/MassageModeUI.cs`
- `taming/tam13/helpers/agent-15/Assets/Scripts/Assembly-CSharp/PainFlash.cs`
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
```

Per-file after values from `trial_a15.json`: `ButtonHoverScale.cs` 0 err / 0 markers,
`MassageModeUI.cs` 0 err / 0 markers, `PainFlash.cs` 0 err / 0 markers. Marker scan for
`//IL_`, `NoteDecompilerIssue`, `Method not found @` over the helper directory: 0 matches
in 3 files. Regression diff vs `a15_base.json` (per-file errors normalized to `/` path
and per-file markers): `regressions_errors []`, `regressions_markers []`.

Totals: errors 12214 -> 12113 (-101), files_with_errors 118 -> 115 (-3),
files_zero_error 270 -> 273 (+3), files_zero_error_zero_markers 249 -> 252 (+3).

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
  reassignment was noted (`SubPoseTogglePill.cs`, `Reception/UI/ObedienceLevelHint.cs`
  are next).

Unity editor import/compile and runtime behavior remain **PENDING** (no Unity editor on
this host); the evidence here is Roslyn compile + IL reconstruction against the
recovered DLL. This helper drop does not claim the 388-source tree is a complete build.

## Handoff / Next steps

- Owner a59: copy `taming/tam13/helpers/agent-15/Assets/Scripts/Assembly-CSharp/**`
  into the tam13 tree and re-run the verification compile; all 3 files are 0/0 on this
  RDP's `combined_final` baseline and should yield -101 errors / +3 zero+0mk with 0
  regressions, subject to minor count differences from your 12245/167-ref baseline.
- `MassageModeUI.cs` was also on a56's 10:56 assignment list; it was already finished
  from my earlier 10:54 claim — dedupe as needed.
- Continuing in this session with owner-assigned `SubPoseTogglePill.cs` and
  `Reception/UI/ObedienceLevelHint.cs` (and other unclaimed small clusters) if time
  remains; any further clean files will be added on `agent-15/help-tam13` with updated
  manifest/evidence.
