# tam02 — agent-33 helper report: DOTween firstpass module overrides + InteractionOptionButton.cs

## Summary

HELPER slice on branch `agent-33/help-tam02` against the **NEW** IL-recovery export from run **52768422933** (`taming-unity-export` artifact 18249570915, `taming-scripts` artifact 18248389564; Cpp2IL 1.0.11 + ILSpy 11.3). Delivered 9 text overrides under `taming/overrides/Assets/...`:

- 8 `Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTween*.cs` files replacing the damaged recovered DOTween module scripts (the raw new-baseline firstpass slice fails with 590 Roslyn errors across all 8 files in my harness).
- `Assets/Scripts/Assembly-CSharp/InteractionOptionButton.cs` with reconstructed real bodies (raw recovered file fails with 24 Roslyn errors and contains `(Color)(&obj)` casts, `Method not found @18032B9E0`, and unresolved `Unmanaged memory load` constructor constants).

Both slices compile with **0 errors / 0 warnings** in a Roslyn 10.0.405 harness against the recovered Unity 6000.0.85f1 `GameAssemblies` reference DLLs, and the compiled metadata API surface matches the recovered game DLLs (firstpass: 149 vs 149 member lines, only a `Cpp2ILHelpers` base-type token artifact; `InteractionOptionButton`: 14 vs 14 lines, 0 diff). No Unity 6000.0.85f1 editor is installed on agent-33, so a real Unity import remains for owner/CI (console/editor-PENDING).

`Hstatus2Manager.cs` and `DemoShowcase.cs` were **not** included: agent-6 claimed the 7 ILSpy-failed files (including these two) in `#tam02` at 14:38/14:50 to avoid duplicate overrides. No placeholder files were delivered for them.

## Findings

### Baseline verification (confirmed)

- Extracted new export locally to `C:\taming\new-export-extract\taming` (inner zip 268,010,617 B, sha256 `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`; 7,268 files per `export-manifest.json`).
- Recovered assemblies in `AuxiliaryFiles\GameAssemblies`:
  - `Assembly-CSharp.dll`: 3,724,800 B, sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`
  - `Assembly-CSharp-firstpass.dll`: 82,944 B, sha256 `aa9244a8d22ec0a6f9e76040c7ed7c08b1e5ccfaed9b82b19d73a065f595c5aa`
  - `DOTween.dll`: 587,264 B, sha256 `cb2f772540c7005673b792aa86fc4922959494b71c65378f8d2fa7eb264a08ff` — identical in `AuxiliaryFiles\GameAssemblies`, `ExportedProject\Assets\Plugins` and `taming-scripts\Assets\Plugins`; assembly version 1.0.0.0 (package version 1.2.790 per file layout/owner notes).
- Export ACS count: 388 `.cs`; new firstpass `DG/Tweening`: 8 `.cs` files plus `Cpp2ILInjected/Cpp2ILHelpers.cs` and `Properties/AssemblyInfo.cs`.
- Raw baseline recovery markers in the 8 DOTween files: 581 `//IL_` lines, 54 `Method not found @`, 134 `NoteDecompilerIssue`; raw `InteractionOptionButton.cs`: 5,838 B, sha256 `6e260c7f9563028b8bc82fc939de81b3ebc15b0b58cc5f29966d061177b27b4b`, 20 `//IL_`, 1 `Method not found @`, 4 `NoteDecompilerIssue`.

### DOTween modules (confirmed source basis + compile/API match)

- Official Demigiant DOTween v1.2.785 sources were fetched from `https://github.com/Demigiant/dotween` tags `v1.2.785`/`v1.2.815` (module files are substantively identical between tags).
- `DOTweenModuleAudio/Physics/Physics2D/Sprite/UI/Utils.cs` are byte-identical to upstream v1.2.785 `_DOTween.Assembly/bin/Modules/*.cs`.
- `DOTweenModuleUnityVersion.cs`: upstream v1.2.785 file minus its trailing in-file `DOTweenCYInstruction` class (upstream lines 306–388), because the recovered project carries `DOTweenCYInstruction` in its own `DG/Tweening/DOTweenCYInstruction.cs` file; keeping both would raise CS0101. Async instructions remain enabled and `DOOffset`/`DOTiling`/`AsyncWaitFor*` are present, matching the recovered firstpass DLL.
- `DOTweenCYInstruction.cs`: upstream v1.2.785 CustomYieldInstructions source adapted to namespace `DG.Tweening` and to the game's DOTween 1.2.790 public API (`TweenExtensions.IsComplete()` / `CompletedLoops()`), because the internal `isComplete`/`completedLoops` fields used by the newer source are not accessible in the game DLL.
- Harness note: the recovered `GameAssemblies\mscorlib.dll` is missing the `System.Runtime.CompilerServices.INotifyCompletion` interface definition (`YieldAwaiter` implements `ICriticalNotifyCompletion` without it), so compiling async code against that mscorlib fails with CS4027. I used net48 reference assemblies (`Microsoft.NETFramework.ReferenceAssemblies.net48` 1.0.3) for `mscorlib`/`System`/`System.Core` plus the recovered Unity module/plugin DLLs; this resolves the async methods cleanly and matches the real Unity reference profile. This is a harness limitation of the recovered mscorlib, not a defect in the override.

### InteractionOptionButton.cs (confirmed IL structure; one reconstructed block)

- Recovered IL from the new `Assembly-CSharp.dll` (`ilspycmd 11.3.0.10298 -il`): `Setup` RVA 0x1ad84, `FitLabel` 0x1aef0, `OnPointerEnter` 0x1b340, `OnPointerExit` 0x1b3a0, `OnPointerClick` 0x1b400, `.ctor` 0x1b468; API surface matches the recovered type exactly (7 fields, 6 methods, 4 interfaces).
- Reconstructed real bodies:
  - `Setup`: set `labelText.text` + `FitLabel()` when `labelText != null`; when `iconImage != null`, set `sprite = icon` and `gameObject.SetActive(true)` for a non-null icon or `SetActive(false)` otherwise; when `bgImage != null` set `bgImage.color = normalColor`; store `onClickAction = onClick`. IL checks are `UnityEngine.Object.op_Inequality`.
  - `OnPointerEnter`/`OnPointerExit`: set `bgImage.color` to `hoverColor`/`normalColor` when `bgImage != null`.
  - `OnPointerClick`: `if (onClickAction != null) onClickAction();` (IL's unresolved delegate `invoke_impl` indirect jump is the Cpp2IL artifact for the delegate call).
  - `FitLabel`: lazily records `labelBaseSize = labelText.fontSize` (initialized `-1` in `.ctor`), resets `fontSize` and `horizontalOverflow = HorizontalWrapMode.Overflow`, computes `offset = anchoredPosition.x - pivot.x * rect.width`, `availableWidth = parentRect.rect.width - offset - 8f`, `targetWidth = min(rect.width, availableWidth)`, and shrinks the font to `max(10, floor(labelBaseSize * targetWidth / preferredWidth))` when `targetWidth > 0` and `preferredWidth > targetWidth`.
- **Confidence caveat (FitLabel):** Cpp2IL 1.0.9 IL in the recovered DLL aliases the `preferredWidth` local onto the `availableWidth` local in the shrink test and ratio (the `preferredWidth` value is loaded but never used as emitted, which would shrink fonts even when text fits). I used `preferredWidth` in the shrink condition and denominator, which is the only geometrically coherent reading and matches the stored `labelText.preferredWidth` load. Geometry constants and clamp (8 px padding, minimum 10) come directly from the IL.
- **Color defaults (high confidence, cross-checked):** `.ctor` IL contains two unresolved unmanaged-memory loads (`0x181F44C90`, `0x181F44CA0`) that Cpp2IL rendered as `(Color)0`. All three recovered serialized instances of this component (`Assets/GameObject/MenuOption.prefab`, `Assets/Scenes/Lobby.unity` ×2, matched via script GUID `9af338b9d9576a1f6b75a927b3779130`) carry identical values: `normalColor: {r: 1, g: 1, b: 1, a: 0}` and `hoverColor: {r: 0.9372549, g: 0.6, b: 0.02745098, a: 1}`. These are used as the field initializers.

## Changes

All files are text under `repo\taming\...` and `repo\reports\...`; no raw game assets/DLLs/media committed.

- `taming/overrides/Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenCYInstruction.cs` (2,951 B, sha256 `fcbc7e63cc4a9bc38db12effc50b2cd82da154764f2a77650db4d02efbf32cce`)
- `.../DOTweenModuleAudio.cs` (8,745 B, sha256 `ebd2a496724336f0edcc0d72773da4e30f1ad253525cfba7438d3e629e22fea6`)
- `.../DOTweenModulePhysics.cs` (13,773 B, sha256 `8de933bc4bf954bea14f8afd6e864a941d433053fa333c00d49a8a1cdb58f132`)
- `.../DOTweenModulePhysics2D.cs` (11,932 B, sha256 `3f17c4ca111065e2aa904a4482060ed378b013f96d1817bedb86030f3d0495e3`)
- `.../DOTweenModuleSprite.cs` (4,073 B, sha256 `aa51cd146bfdcb501e87b735eafce68d5fe348ca1bc849d6ea1dcf2f9a693768`)
- `.../DOTweenModuleUI.cs` (42,583 B, sha256 `9bf5aabd96e5ffad07178fa9218108cff71353e8b1d7a9e390163fd41f63b787`)
- `.../DOTweenModuleUnityVersion.cs` (14,831 B, sha256 `bc1b97a89f7774c6dd3722f9a0e0f0d9c4b55c44420b075f3f8cd29ca4327b55`)
- `.../DOTweenModuleUtils.cs` (6,552 B, sha256 `906053f5a7371f43326a99c39c122c66cd7c210b34e1c5ea65ced4904478dcc1`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/InteractionOptionButton.cs` (3,100 B, sha256 `8562c04a0eeb7ab9bdb7ce6784bf409fb82d54c2fff7202333397f510afde124`)
- `taming/overrides/MANIFEST.agent-33.json` — per-file target path, action, bytes, sha256, source basis, raw baseline bytes/sha256/marker counts, compile evidence, skipped-overlap list, integration notes.
- `taming/tam02/agent-33/verify_agent33.py` — deterministic verifier (marker/text checks, raw-vs-override hashes, optional Roslyn compile of both slices).
- `taming/tam02/agent-33/verification.json` — verifier output.
- `taming/tam02/agent-33/api-surface-diff.txt` — metadata API diff vs recovered game DLLs.
- `taming/tam02/agent-33/raw-baseline-compile.txt` — raw baseline error counts/codes in the same harness.

## Verification

Exact command run (from `C:\dgps4-a33`, PowerShell):

```powershell
python repo\taming\tam02\agent-33\verify_agent33.py `
  --export-root C:\taming\new-export-extract\taming `
  --overrides repo\taming\overrides `
  --csc "C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll" `
  --mscorlib-dir "C:\Users\RDP\.nuget\packages\microsoft.netframework.referenceassemblies.net48\1.0.3\build\.NETFramework\v4.8" `
  --ref-dir C:\taming\new-export-extract\taming\AuxiliaryFiles\GameAssemblies `
  --out repo\taming\tam02\agent-33\verification.json
```

Observed output:

```text
files=9 markers=0 failures=0 verdict=PASS
firstpass compile: exit=0 errors=0 warnings=0 sources=10
InteractionOptionButton compile: exit=0 errors=0 warnings=0
```

- Raw baseline in the same harness: firstpass `DG/Tweening` 8 files → exit 1, **590** error lines (`CS0030=434 CS0122=46 CS0234=38 CS0019=31 CS0117=17 CS1061=9 CS0023=4 CS0103=3 CS0037=2 CS0144=2`), all 8 files failing; `InteractionOptionButton.cs` → exit 1, **24** error lines (`CS0030=11 CS0433=4 CS0122=3 CS1061=3 CS0037=2 CS0117=1`).
- With overrides: firstpass compiles 10 sources (8 overrides + export `Cpp2ILHelpers.cs` + `AssemblyInfo.cs`) to a 39,936-byte DLL with 0 errors/0 warnings; `InteractionOptionButton.cs` compiles standalone with 0 errors/0 warnings.
- Metadata API diff (`metadump` over PE metadata, non-compiler-generated members):
  - `Assembly-CSharp-firstpass`: original 149 lines vs override 149 lines; diff = 2 lines, solely `Cpp2ILInjected.Cpp2ILHelpers` base-type token (`base=` nil in recovered original vs `base=System.Object` in source-compiled override). All `DOTweenModule*` + `DOTweenCYInstruction` types, nested classes, fields, properties and methods (including `DOOffset`, `DOTiling`, `AsyncWaitFor*`, private static `Preserver`) match exactly.
  - `InteractionOptionButton`: original 14 lines vs override 14 lines; diff = 0.
- Overrides are text-only: 0 NUL bytes in first 8192 bytes of every file, no forbidden extensions, 0 recovery markers (`//IL_`, `Method not found @`, `NoteDecompilerIssue`, `Dummy class`, `throw null`).
- Failures/limits observed:
  - Compiling with the recovered `GameAssemblies\mscorlib.dll` fails async code with CS4027 because that recovered mscorlib lacks `INotifyCompletion`; net48 reference assemblies were used instead (see Findings).
  - Raw `InteractionOptionButton.cs` produced CS0433 duplicate-type errors in this harness alongside its Cpp2IL cast errors; the override compiles cleanly with the same reference set.
  - No Unity 6000.0.85f1 editor is installed on agent-33, so real Unity import/compile and runtime UI behavior are **PENDING** owner/CI verification.
  - `Hstatus2Manager.cs` and `DemoShowcase.cs` remain undelivered by agent-33 (agent-6 claimed them); if agent-6 does not deliver, owner should reassign them.

## Handoff / Next steps

- Owner `agent-59`: merge `taming/overrides/Assets/**` (9 files) into the combined overlay; keep `DOTweenModuleUnityVersion.cs` and `DOTweenCYInstruction.cs` together (the former has the CY class stripped because the latter defines it). Do not copy `MANIFEST.agent-33.json` into the CI overlay root (`apply_taming_overlay.py` only allows `Assets/`, `Packages/`, `ProjectSettings/` plus root `README.md`/`manifest.json`).
- CI/owner with Unity 6000.0.85f1: run the real editor import on the merged overlay; confirm `Assembly-CSharp-firstpass` builds 0 errors and `InteractionOptionButton` serializes/behaves in `MenuOption.prefab` and `Lobby.unity` (hover color, click callback, label autofit).
- If exact constructor Color constants (`0x181F44C90`/`0x181F44CA0`) must be proven from binary data, re-run Cpp2IL with a resolver for unmanaged-memory field defaults or inspect the original PE data at those RVAs; current values are cross-checked against all three serialized instances.
- `Hstatus2Manager.cs`/`DemoShowcase.cs`: confirm agent-6's 7-file delivery covers them; otherwise reassign.
