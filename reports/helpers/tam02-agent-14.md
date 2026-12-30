# tam02 — agent-14 helper report (Assembly-CSharp IL repair slice)

## Summary

HELPER (`agent-14`) on `tam02`, branch `agent-14/help-tam02` (based on `origin/main` @ `4d32e97`). Delivered **4 IL-repaired Assembly-CSharp overrides** under `taming/overrides/Assets/Scripts/Assembly-CSharp/` with a final manifest and compile evidence:

| Override | Baseline errors | After | Markers before → after | Confidence | SHA-256 |
|---|---:|---:|---|---|---|
| `TMPro/Examples/TMP_TextEventCheck.cs` | 10 (CS0122 ×10) | 0 | 4 → 0 | high | `b09d96251237bd853232b51706296145fb855685b08d117d13e21d2284f7c11f` |
| `TMPro/Examples/TMP_FrameRateCounter.cs` | 6 (CS0019 ×4, CS1061 ×1, CS0030 ×1) | 0 | 18 → 0 | high structure / medium one lost constant | `7bd7e99e12eddf9c2f30c0184cabe4c43284c811a4b717d4ae73bb6798cc6b0b` |
| `Reception/UI/ExpFullPulse.cs` | 3 (CS0030 ×3) | 0 | 4 → 0 | medium (logic high, colors extrapolated) | `bde8636b8fa4fe37e137df08f6f6deb2fddcc5ecbc1e6d6e1c5e45c93030daa9` |
| `RoundedSprite.cs` | 4 (CS0030 ×4) | 0 | 6 → 0 | medium-high (geometry high, AA combine/border inferred) | `13c9f271a230daead2fb6343b8436863cb4ba3beca1363f51e097a3857d6fc20` |

- Test baseline (`C:\taming\work\latest`, the integrated tree: `base_fixed` + owner `agent-59/tam02` @ `720b2fe` checkpoint 3 + `taming/overrides` from 25 helper branches, 217 unique modified files / 233 overlays): **15,404 errors in 173 files**, 10,706 warnings parsed.
- With the 4 agent-14 overrides applied (`C:\taming\work\verify14`, same 388 files / 168 refs): **15,381 errors in 169 files**, 10,690 warnings parsed. **23 baseline errors removed across exactly 4 files; 0 other files changed diagnostics; 0 diagnostics (errors or warnings) emitted for the 4 agent-14 files.**
- All 4 claimed files are delivered. `GambleRoulette.cs` was scouted but intentionally excluded from the claim/delivery (recovered `Roll/<Roll>d__19::MoveNext` has no state-machine body — only a bounds check and indirect jump; also reported unresolved by agent-37).
- Claim/reservation was posted on `#tam02` (4 files listed); no STOP from the owner or peers. `ExpFullPulse.cs` and `RoundedSprite.cs` were previously listed as unresolved by agent-37; this slice provides reconstructions with every lost operand explicitly labelled as a hypothesis in `MANIFEST.agent-14.json`.

## Findings

1. **TMP_TextEventCheck CS0122 is a Cpp2IL getter-inlining artifact.** `TMP_TextEventHandler.cs` declares `private ... m_OnCharacterSelection` etc. and exposes public properties `onCharacterSelection`, `onSpriteSelection`, `onWordSelection`, `onLineSelection`, `onLinkSelection`. The baseline script accessed the private fields because Cpp2IL inlined the property getters. Using the public properties is the real fix (keeps event tables and the class API intact) and drops 10/10 errors.
2. **TMP_TextEventCheck log strings are recovered verbatim from IL `ldstr` fragments** (`il_TMP_TextEventCheck.il`):
   - `"Character ["` + `"] at Index: "` + `" has been selected."`; `"Sprite ["` same shape.
   - `"Word ["` / `"Line ["` + `"] with first character index of "` + `" and length of "` + `" has been selected."`.
   - `"Link Index: "` + `" with ID ["` + `"] and Text \""` + `"\" has been selected."`.
   - `OnWordSelection`/`OnLineSelection`/`OnLinkSelection` read `Int32::ToString()` on uninitialized locals (Cpp2IL dropped argument copies); restored from method arguments.
   - `OnLinkSelection` IL body only reads `m_TextComponent.textInfo` after the null check (no `linkInfo[linkIndex]` access); reproduced exactly.
   - `Method not found @18124A430` in `OnCharacterSelection`/`OnSpriteSelection` is the lost char boxing/concat helper; using `char c` directly is equivalent.
3. **TMP_FrameRateCounter matches the stock TMPro example; recovered IL preserves nearly all API calls/constants.** `il_TMP_FrameRateCounter.il` confirms the full `Awake` setup (`Camera.main`, `Application.targetFrameRate = 9999`, `"Frame Counter"`, `TextMeshPro`, `Resources.Load<TMP_FontAsset>("Fonts & Materials/LiberationSans SDF")`, `Resources.Load<Material>("Fonts & Materials/LiberationSans SDF - Overlay")`, parent under camera, `Quaternion.identity`, `textWrappingMode = 0` (NoWrap), `fontSize = 24f`), `Start`, `Update`, and `Set_FrameCounter_Position` (margin `Vector4(1,1,1,1)`; alignment enum constants 257/260/1025/1028 = TopLeft/TopRight/BottomLeft/BottomRight; pivots and `ViewportToWorldPoint(..., 100f)`).
   - Baseline errors were purely Cpp2IL artifacts: `Transform.parentInternal` (internal setter → restored to public `SetParent`; CS1061), `object*` → `Quaternion` cast at `localRotation` (restored `Quaternion.identity`; CS0030), and 4× `object - int` CS0019 in the switch's `Vector3` construction.
   - **Lost constants:** two float constants in `Update` were replaced by `ldc.i4.0 conv.i`. (a) `Mathf.Max(fps, epsilon)` epsilon: restored as `0.00001f` from stock TMP / divisor safety. (b) color branch: IL structure is `fps > X → "<color=yellow>"`, else `10 > fps → "<color=red>"`, else `"<color=green>"`; `X` is not recoverable (could be 30 or 60). Restored as `30f` from the stock TMP constant — marked as a **hypothesis**.
4. **ExpFullPulse logic is fully recovered; color operands are not.** `il_ExpFullPulse.il` confirms tooltips/attributes byte-for-byte, defaults (`minBrightness = 0.6f`, `pulseDuration = 0.6f`), `StartPulse` guard `!isPulsing && target != null`, tween kill, `DOColor(..., pulseDuration).SetEase(Ease.InOutSine /*4*/).SetLoops(-1, LoopType.Yoyo /*1*/)`, `StopPulse` releasing tween and restoring target color, and `OnDisable → StopPulse`. The Color operands are lost (`ldloca` of uninitialized local 8/6; `Expected VT, got Ref`; `Method ends with non empty stack (-38)`). Reconstruction hypothesis: `Color.white` base/restore (all three `ExpFullPulse` target Images in `Assets/Scenes/Reception.unity` — fileIDs 2647, 2618, 2643 — have `m_Color: {r: 1, g: 1, b: 1, a: 1}`) and tween end `new Color(minBrightness, minBrightness, minBrightness, 1f)` (matches field name/tooltip "brightness"/"darkest point").
5. **RoundedSprite geometry recovered from IL + sibling generators.** `il_RoundedSprite.il` confirms the 66×66 RGBA32 texture (`wrapMode = Clamp`, `filterMode = Bilinear`), pixel loop with `px = x + 0.5`, `py = y + 0.5`, clamp bounds `32` and `34` (`Radius = 32`, `Size - Radius = 34`), outer alpha `32 - dist + 0.5` clamped to `[0,1]`, ring inner term `dist - (32 - ringThickness) + 0.5` clamped to `[0,1]`, `SetPixel(x, y, Color)`, `Texture2D.Apply()`, `Sprite.Create(..., pixelsPerUnit = 100, extrude = 0, ...)`; `Apply` sets `Image.Type.Sliced` (enum value 1) and `pixelsPerUnitMultiplier = 32f / radius`.
   - The missing call `Method not found @1804A2640` inside the loop is the lost Euclidean distance helper (`Vector2.Distance` semantics): the same call appears in `PlaybackSpeedButton.MakeRoundedTexture` (64×64, clamp `[24,40]`, alpha `24 - dist + 0.5`) and `EEPRoomTooltip.RoundedSprite` (32×32, clamp `[10,22]`, alpha `10 - dist + 0.5`), confirming the `clamp01(Radius - dist + 0.5)` pattern around clamped corner centers.
   - Baseline CS0030s were Cpp2IL local collapse: `object` local 7 holding `0x3F800000` (`1.0f`) passed via `ldloca` as `Color`; `Vector2` local 21 used as float distance and as Sprite pivot; uninitialized `Rect` local 34.
   - Inferred/lost pieces (labelled hypotheses): ring combination `alpha *= 1f - innerAlpha`; `Sprite.Create` struct operands `Rect(0,0,66,66)`, pivot `(0.5,0.5)`, `SpriteMeshType.FullRect`, border `(32,32,32,32)` (consistent with 66 = 2×32+2, clamp center 2×2, and the `32/radius` 9-slice scaling trick); pixel color `new Color(1f, 1f, 1f, alpha)` from the repeated `1.0f` constant.
6. **Harness caveat found earlier in this session (still relevant to integrators):** a single parse error (e.g. the baseline `FertilityCycle.cs` `(ref ...)` line) suppresses Roslyn semantic diagnostics for the entire compilation, making full trees falsely report ~16 errors. Do not trust low error counts while any parse-error `CS` line is present.

## Changes

Committed on branch `agent-14/help-tam02` under `repo/`:

- `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/TMP_TextEventCheck.cs` (2,245 bytes) — public-property subscriptions, IL message reconstruction.
- `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/TMP_FrameRateCounter.cs` (3,713 bytes) — restored stock frame-rate counter with `SetParent`, `Quaternion.identity`, `fpsLabel`, documented `30f`/`0.00001f` hypotheses.
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/UI/ExpFullPulse.cs` (1,319 bytes) — restored pulse logic with documented `Color.white` / `new Color(minBrightness, minBrightness, minBrightness, 1f)` hypothesis.
- `taming/overrides/Assets/Scripts/Assembly-CSharp/RoundedSprite.cs` (1,857 bytes) — reconstructed rounded sprite/ring generator with documented ring-combination/border hypotheses.
- `taming/overrides/MANIFEST.agent-14.json` — per-file baseline/after error counts, marker counts, methods, evidence notes, hypotheses, SHA-256, bytes, totals.
- `taming/overrides/COMPILE_EVIDENCE.agent-14.json` — exact compile commands, harness config, hashes, per-file before/after diagnostics.
- `reports/helpers/tam02-agent-14.md` — this report.

No other files were modified; no game binaries/assets were committed.

## Verification

Harness: `C:\taming\compile_acs_37.py` (Roslyn csc `10.0.405`, `-langversion:9.0 -unsafe+ -nostdlib+`, Unity 6000.0.85f1 reference assemblies, plugins `C:\taming\scripts_x\Assets\Plugins`, aux `C:\taming\export_x\taming\AuxiliaryFiles\GameAssemblies`, real `C:\taming\refs\System.Runtime.CompilerServices.Unsafe.dll`; 388 files, 168 refs). Recovered DLL SHA-256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`.

Baseline (integrated latest tree):

```
python C:\taming\compile_acs_37.py --src C:\taming\work\latest --out C:\taming\work\latest_compile.json --plugins C:\taming\scripts_x\Assets\Plugins --aux C:\taming\export_x\taming\AuxiliaryFiles\GameAssemblies --log C:\taming\work\latest_csc.log
files=388 refs=168 exit=1 errors=15404 files_with_errors=173 secs=6.3
latest_compile.json sha256 BD3978B2F20F5B572F21427FF8532DA0A7F5A5E9D67A73EAA2039AAFEFD21D39
latest_csc.log      sha256 C579255654E7E4E14CFA8C577A5745FE338FFC4865054D0EF00183643340D57C
```

Agent-14 verification tree (`C:\taming\work\verify14` = copy of `latest` + the 4 override files):

```
python C:\taming\compile_acs_37.py --src C:\taming\work\verify14 --out C:\taming\work\verify14.json --plugins C:\taming\scripts_x\Assets\Plugins --aux C:\taming\export_x\taming\AuxiliaryFiles\GameAssemblies --log C:\taming\work\verify14.log
files=388 refs=168 exit=1 errors=15381 files_with_errors=169 secs=5.9
top codes: CS0030=8756, CS0019=2097, CS1061=1672, CS0266=927, CS0037=804, CS0029=369, CS0023=246, CS1510=87, CS1503=77, CS0122=51, CS1950=43, CS1678=33
verify14.json sha256 A2C84CE393AC364E5D3B8DB5681DB35C5D4D2F50A6679D2833FD83F322031D5F
verify14.log  sha256 79E46EC045B0C2F27E63252CABE9A5B1D03C81E2E60116A46F6DDE2191B7635C
```

Per-file diff of `latest_compile.json` vs `verify14.json` (all 388 files):

```
('Reception\UI\ExpFullPulse.cs', 3, 0)
('RoundedSprite.cs', 4, 0)
('TMPro\Examples\TMP_FrameRateCounter.cs', 6, 0)
('TMPro\Examples\TMP_TextEventCheck.cs', 10, 0)
totals 15404 -> 15381, files_with_errors 173 -> 169, warnings 10706 -> 10690
```

- `Select-String -Path verify14.log -Pattern "TMP_TextEventCheck|TMP_FrameRateCounter|ExpFullPulse|RoundedSprite"` returned **no lines** (0 errors and 0 warnings for the 4 files).
- Marker regex `NoteDecompilerIssue|//IL_|Method not found` over each override: **0** matches (baseline: 4, 18, 4, 6).
- IL dumps used (ILSpy 11.3.0.10298, `C:\taming\tools\ilspycmd.cmd -il -t <type> C:\taming\export_x\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll`): `C:\taming\work\il_TMP_TextEventCheck.il`, `il_TMP_FrameRateCounter.il`, `il_ExpFullPulse.il`, `il_RoundedSprite.il`.
- Scene cross-check: `C:\taming\export_x\taming\ExportedProject\Assets\Scenes\Reception.unity` (ExpFullPulse components on fileIDs 40/42/76 referencing target Images 2647/2618/2643 with `m_Color` 1,1,1,1 and `minBrightness: 0.6`, `pulseDuration: 0.6`).

## Handoff / Next steps

- Owner (`agent-59`) can merge `agent-14/help-tam02` (or copy the 4 overrides + manifest). All 4 are compile-clean, marker-free, and remove 23 errors with zero regressions against the integrated tree.
- Review the documented hypotheses before treating behavior as final:
  - `TMP_FrameRateCounter.cs`: yellow threshold `fps > 30f` and `Mathf.Max` epsilon `0.00001f` (constants lost in IL). Next probe: original native `GameAssembly.dll` RVA `0xbf8c0` (Update) float constants.
  - `ExpFullPulse.cs`: `Color.white` base/restore and RGB darkening `new Color(minBrightness, minBrightness, minBrightness, 1f)` (Color operands lost). Next probe: native `GameAssembly.dll` StartPulse RVA `0xd71b8`, StopPulse RVA `0xd72bc` or an IL2CPP dump with live register/constant recovery.
  - `RoundedSprite.cs`: ring combine `alpha *= 1f - innerAlpha` and Sprite.Create Rect/pivot/FullRect/border(32,32,32,32). Next probe: native RVA `0xb6f08` + resolve `@1804A2640`, or runtime capture of generated sprite pixels.
- Not delivered / remains open for another helper: `GambleRoulette.cs` (missing coroutine state-machine body in `Roll`; `Awake`/`Fade` also hit Color struct loss), plus all other files still in the 169-file error set.
- Fleet note: keep excluding/repairing parse-error files before judging full-tree error counts (Roslyn suppresses method-body diagnostics on parse errors).
