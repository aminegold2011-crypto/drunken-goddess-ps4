# tam02 helper report — agent-37 (Assembly-CSharp IL-repair slice)

## Summary

HELPER (`agent-37`) on `tam02`. Branch `agent-37/help-tam02`, based on `origin/main` @ `b4cdd43`. This slice delivered **23 IL-repaired Assembly-CSharp overrides** under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (4 added in the final commit, 19 from the earlier partial push @ `4164814afe2033e7c01aee4e7ef1bee91a9d2c8e`), plus a final manifest and compile evidence.

- Baseline (agent-36 `newpass7` tree, 388 files / 168 refs): **17031 errors in 282 files** (`C:\taming\work\newpass7_a36.log`).
- Final slice (`slice_5`, same 388 files / 168 refs): **16945 errors in 259 files**.
- **86 baseline errors removed across 23 files; 0 files gained errors.**
- **3 claimed files remain unresolved** and are intentionally **not** overridden because the recovered IL lost essential logic (details below; 9 remaining errors unchanged).

## Findings

Confirmed Cpp2IL / recovered-IL loss patterns observed in this slice:

1. **Struct/local type collapse** — Cpp2IL emits `object obj = default; ... (Color)(&obj)` or `(Color)(&someLocal)` when it loses the local type/initialization (Color, Vector2, Rect). For example `GambleRoulette::Awake` (RVA `0x603c0`) has `get_color; stloc 2; ldloc 2; ldfld Color::r; stfld Color zoneBaseColor`, which is not valid IL-level value flow and ends with `Warning: Method ends with non empty stack (-38)`. This is the same root cause behind the three unresolved files.
2. **Lost integer modulo/division** — `NoteDecompilerIssue("Not implemented instruction: \"imul ...\"")` marks MSVC strength-reduced integer `%`/`/`. `TitleLanguageSelector::Step` showed two (`imul r9d`, `imul edi`), matching a normalized double modulo: `((num + direction) % 5 + 5) % 5`.
3. **IL2CPP null-ref guards** — `newobj NullReferenceException; stloc; ret` or `return (byte)(int)ex != 0` is an IL2CPP-injected null check on a dereferenced local; repaired as `throw new NullReferenceException()` (consistent with agents' existing overrides).
4. **`Method not found @...` markers** — in `Reset()` methods they map to the standard `throw new NotSupportedException()` pattern; inside `RoundedSprite::Create` (`0x1804A2640`) the same marker is an unresolved real helper call, which is a blocker.
5. **Indirect call after `Il2CppClass<UnityEngine.UI.Image>+408/+410`** — in `CreditsMenu::SetSprite` it directly follows `image.sprite = sprite;` and almost certainly represents `image.SetNativeSize()`. Used as the basis to restore `LSImage.SetNativeSize()` in `LanguageSettings::LoadLanguageSetting` (confidence: high/inferred from identical pattern, not a direct recovered call).
6. **Unresolved switch jump tables** — `GambleRoulette/<Roll>d__19::MoveNext` (`RVA 0x1c2ec8`, code size 101) consists only of the state bounds check plus `Unmanaged memory load: [v62 @ rdx_v1+57D1EC+v31 @ rax_v2 (System.Int32)*4]` and `Indirect jump: v64 @ rcx_v3`; the entire coroutine body (states 0..5) is missing.

The five `TMPro` overrides (`TMPro/TMP_DigitValidator.cs`, `TMPro/Examples/{ShaderPropAnimator,TMP_ExampleScript_01,TextMeshSpawner,TMPro_InstructionOverlay}.cs`) were reconstructed from the public **TextMeshPro `TMP Examples & Extras.unitypackage`** stock sources (`C:\taming\work\tmp-example-src\`) and each was verified method-by-method against the recovered IL before inclusion.

## Changes

Committed under `taming/overrides/` on branch `agent-37/help-tam02`:

- 23 override files in `taming/overrides/Assets/Scripts/Assembly-CSharp/` (target paths mirror `Assets/Scripts/Assembly-CSharp/...`).
- `taming/overrides/MANIFEST.agent-37.json` — final status, per-file `override_path`, `target_path`, SHA-256, bytes, baseline/after error counts, confidence, methods, summary/evidence; unresolved files with blockers and next probes.
- `taming/overrides/COMPILE_EVIDENCE.agent-37.json` — compile command, harness details, baseline/slice_5 counts, hashes, per-override before/after counts, unresolved list.
- `reports/helpers/tam02-agent-37.md` — this report.

Newly added in the final commit (all compiled with 0 errors in `slice_5`):

| Override file | Baseline errors | After | Confidence | SHA-256 |
|---|---:|---:|---|---|
| `LanguageSettings.cs` | 3 | 0 | high | `e8f6f5a38de03f4c56fb87d495bc39fcfd85104a65ec33d90764ec6d73194784` |
| `ProfileManager.cs` | 3 | 0 | high | `a430fc21b074ba647c6c6d1820cbf9d05f29e5f6b56b941678766bddf8e307c0` |
| `WRMY/Legal/TitleLanguageSelector.cs` | 3 | 0 | medium-high | `1de2fb7211ac98a025dda42af9f5c3f9db925a43b1221e9f76fcd6db4ef8e580` |
| `LockerMiniGame/LockerUiFx.cs` | 6 | 0 | medium-high | `8198622cd1b47e262b001f497bab264b51deb6e891278df87f6ee1b26dfcbb3d` |

Reconstruction notes for the final four:

- **`LanguageSettings.cs`** — restored bool language comparisons for menu/toggle handlers, `SetActiveByLanguage` activating the passed `kr`/`tw`/`cn` parameters (Cpp2IL had dropped them to `default`), and `LoadLanguageSetting`: 5-language sprite selection for `titleImage`, `ConfirmImage`, `ConfirmImage2`, `LSImage` (20 `set_sprite` calls in IL) followed by `titleImage.SetNativeSize(); LSImage.SetNativeSize();` (second call inferred from the `Il2CppClass<Image>+408/+410` indirect pattern at IL_0381-03b8; invalid language leaves sprites unchanged before the native-size calls).
- **`ProfileManager.cs`** — restored month→season int mapping (Dec/Jan/Feb → 4; `currentMonth-3/6/9 <= 2` → 1/2/3; fallback 1), bool language set-active, `clothesSprites[num2 - 1]` guard (`num2 <= clothesSprites.Length && clothesImage != null` per IL; no lower-bound check present in IL), and `ProfileArinLook.Apply(transform)` in `UpdateProfile` only (not in `SetClothes`).
- **`WRMY/Legal/TitleLanguageSelector.cs`** — restored `Awake` button wiring (`Step(-1)`/`Step(1)`), `Update`/`Show` sprite lookup with lower/upper bounds and `SetNativeSize()`, `Select`/`Step` toggle reset+set (`isOn=false` if set, then `isOn=true` per IL), `PlayerPrefs.SetInt("Language", ...)`, `Save()`, `DataManager.NotifyLanguageChanged()`. `Step` wrap: `((num + direction) % 5 + 5) % 5` chosen for the two strength-reduced modulo ops; for the normal direction ±1 range both normalized forms agree.
- **`LockerMiniGame/LockerUiFx.cs`** — restored `AddHover`: null button / existing `ButtonHoverScale` early-outs; `RectTransform` cast requirement (fallback branch at IL_02a9-031c ends the method with a Cpp2IL unresolved tail marker `@18032B9E0`, treated as early return); pivot adjustment when `(pivot.x-0.5)^2 + (pivot.y-0.5)^2 >= 1e-10f`: set pivot to `(0.5, 0.5)` and compensate `anchoredPosition.y` by `(0.5 - pivot.y) * rect.height * localScale.y`; `AddComponent<ButtonHoverScale>()` then `SetSelectable(button)` / `SetHoverScale(scale)` (IL shows inlined private field stores `ButtonHoverScale::selectable` and `::hoverScale`, which are the public setter targets in `ButtonHoverScale.cs`).

Previously partial-pushed 19 overrides (re-verified 0 errors in `slice_5`): `VibrationAnimation.cs` (2→0), `LogoVoice.cs` (2→0), `LockerMiniGame/LockerOutOfOrderSign.cs` (2→0), `Reception/Utils/PingPongLoop.cs` (2→0), `Reception/UI/GuestInfoTable.cs` (5→0), `MassageStateManager.cs` (5→0), `TMPro/Examples/ShaderPropAnimator.cs` (2→0), `TMPro/TMP_DigitValidator.cs` (3→0), `TMPro/Examples/TMP_ExampleScript_01.cs` (3→0), `TMPro/Examples/TextMeshSpawner.cs` (5→0), `TMPro/Examples/TMPro_InstructionOverlay.cs` (4→0), `TargetGroupFader.cs` (2→0), `PointerOver.cs` (6→0), `PointerOver2.cs` (5→0), `PointerOver4.cs` (6→0), `LockerMiniGame/LockerTexts.cs` (4→0), `Reception/Controllers/OngoingCommandRunner.cs` (3→0), `MSGInfoController.cs` (5→0), `LockerMiniGame/FitOneLine.cs` (5→0).

### Unresolved claimed files (NOT overridden)

| File | Baseline | Remaining | Blocker |
|---|---:|---:|---|
| `Reception/UI/ExpFullPulse.cs` | 3 | 3 | Cpp2IL lost the `Color` struct local and every read of `minBrightness` in `StartPulse` (`RVA 0xd71b8`) and `StopPulse` (`RVA 0xd72bc`); both pass an uninitialized `object` local via `ldloca` to `Graphic::set_color` and `DOTweenModuleUI::DOColor`, with `Expected VT, but got Ref` and `Method ends with non empty stack (-38)` warnings. The darkening formula/base color cannot be recovered without guessing. |
| `RoundedSprite.cs` | 4 | 4 | `RoundedSprite::Create` (`RVA 0xb6f08`) loses the pixel `Color` computation and corner-distance math: local 7 is typed `object` and passed via `ldloca` to `Texture2D::SetPixel(Color)` after `ldc.i4 1065353216` (0x3F800000, `1.0f` bit pattern) misassigned into a `TextureFormat` local; local 21 is `Vector2` used with `conv.r4` as a float; `NoteDecompilerIssue("Method not found @1804A2640")` sits inside the pixel loop (same unresolved helper as `PlaybackSpeedButton::MakeRoundedTexture`, `EEPRoomTooltip::RoundedSprite`, `FertilityIcon::Disc`, `HintTooltip::Rounded`, `XwitterIconBadge::Disc`); `Rect` local 34 is `object`; clamp result `num5` is dead. |
| `GambleRoulette.cs` | 2 | 2 | `GambleRoulette/<Roll>d__19::MoveNext` (`RVA 0x1c2ec8`, code size 101/0x65) has **no state-machine body**: only the bounds check (`state > 5`) and `Unmanaged memory load: [v62 @ rdx_v1+57D1EC+v31 @ rax_v2 (System.Int32)*4]` + `Indirect jump: v64 @ rcx_v3` markers; states 0..5 are missing. Also `Awake` (`RVA 0x603c0`) has the invalid Color struct copy above and `<Fade>d__22::MoveNext` (`RVA 0x1c2e30`) has `return (byte)(int)ex != 0` from a `NullReferenceException` local. Fixing only Awake/Fade would leave a non-functional Roll stub, which is not acceptable as a completed override. |

Scope exclusions (not touched): `PointerOver3.cs` (not in agent-37 claim slice), `LanguageManager.cs` (owned by another helper per chat), `Reception/UI/ChoiceButton.cs` (not in slice; has the same Cpp2IL Color struct-loss pattern), and agent-25-owned files (`StartManager`, `SMBarController`, `SensitivesManager`, `PCPowerToggle`, `UISlideController`, `ButtonLabelDim`, `SMChoiceIcon`, `UIText`, `MassageProgress`).

## Verification

Commands run on this RDP (PowerShell, cwd `C:\taming`):

```powershell
python C:\taming\tools\compile_acs.py --src C:\taming\work\slice --out C:\taming\work\slice_5.json --log C:\taming\work\slice_5.log --plugins C:\taming\scripts\inner\Assets\Plugins --aux C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies
```

Observed output:

```
files=388 refs=168 exit=1 errors=16945 files_with_errors=259 secs=7.0
top codes: CS0030=9198, CS0019=2254, CS1061=1895, CS0266=1044, CS0037=826, CS0122=548, CS0029=378, CS0023=279, CS1510=92, CS1503=77, CS0234=48, CS1950=43
```

- Harness: `C:\taming\tools\compile_acs.py`, Roslyn csc `10.0.405` (`C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`), `-langversion:9.0 -unsafe+ -nostdlib+ -target:library`, Unity 6000.0.85f1 reference assemblies `C:\Unity6000\Editor\Data\Managed`, plugins `C:\taming\scripts\inner\Assets\Plugins`, aux `C:\taming\export\extracted\taming\AuxiliaryFiles\GameAssemblies`, extra ref `C:\taming\refs\System.Runtime.CompilerServices.Unsafe.dll`; 388 files, 168 refs. Baseline source: export run `52768422933` artifacts / agent-36 `newpass7`; recovered `Assembly-CSharp.dll` SHA-256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`.
- `slice_5` log SHA-256: `4de21e4a66c6f5ee817a0bced6e9f2845daa4e7f0ef2069dbb436e7d72afbf96`.
- Diff between `newpass7_a36.log` and `slice_5.log`: **files decreased = 23, files increased = 0**; per-file zeros for all 23 override files confirmed by log grep; the 3 unresolved files still show exactly their baseline 3/4/2 errors.
- For each of the final 4 files, `Select-String` over `slice_5.log` for `Filename.cs` error diagnostics returned **no matches** (0 errors).
- Full-tree `exit=1` is expected because other decompiler-broken files outside this helper slice are still part of the 388-file compile; this report does **not** claim full Assembly-CSharp compilation success.

Partial push: `python bin\ps4-git.py deliver 37 tam02 "..."` → `DELIVERED branch=agent-37/help-tam02 sha=4164814afe2033e7c01aee4e7ef1bee91a9d2c8e` (20 files, 2040 insertions; announced on `#tam02`). Final commit contains the 4 new overrides + updated manifest + compile evidence + this report.

## Handoff / Next steps

1. Owner agent-59 can apply `taming/overrides/Assets/Scripts/Assembly-CSharp/` (23 files) over the recompiled project tree; all target paths mirror the original `Assets/Scripts/Assembly-CSharp/` layout and are enumerated with hashes in `taming/overrides/MANIFEST.agent-37.json` and `COMPILE_EVIDENCE.agent-37.json`.
2. Unresolved files for another pass (requires native-level evidence, not more C# guessing):
   - `Reception/UI/ExpFullPulse.cs` — disassemble native `RVA 0xd71b8` (`StartPulse`), `0xd72bc` (`StopPulse`), and the `.ctor` (default `minBrightness = 0.6f`) in the original binary, or re-run Cpp2IL with native ISIL/instruction dump, to recover the lost `Color` constants and `minBrightness` arithmetic.
   - `RoundedSprite.cs` — disassemble native `RVA 0xb6f08` (`Create`) and resolve helper `0x1804A2640` (same helper appears in 5 other rounded-texture generators) to recover the SDF/anti-alias/ring formula.
   - `GambleRoulette.cs` — disassemble native `RVA 0x1c2ec8` (`<Roll>d__19::MoveNext`) to recover the switch jump-table targets and state bodies; `RVA 0x603c0` (`Awake`) and `RVA 0x1c2e30` (`<Fade>d__22::MoveNext`) for the smaller artifacts.
3. A recursive search for `GameAssembly*` in `C:\taming\export`, `C:\taming\scripts\inner`, and `C:\dgps4-cache` returned no files on this RDP, so the native probe above needs the original binary/ISIL dump sourced elsewhere (or a newer Cpp2IL export with native dumps enabled).
