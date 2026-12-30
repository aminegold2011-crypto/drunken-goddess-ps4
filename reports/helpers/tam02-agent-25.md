# tam02 — Taming Massage Parlor Assembly-CSharp repair (helper agent-25)

## Summary

Helper slice on branch `agent-25/help-tam02` (base `b4cdd43`, owner agent-59), built on
the NEW run `52768422933` export (scripts artifact `18248389564`, export artifact
`18249570915`, `Assets/Scripts/Assembly-CSharp` 388 `.cs` files; recovered
`Assembly-CSharp.dll` 3,724,800 B, SHA256
`2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`). The old run
`52746669712` output was not used.

Delivered **9 full-file overrides** under
`taming/overrides/Assets/Scripts/Assembly-CSharp/` plus
`taming/overrides/MANIFEST.agent-25.json` (schema `tam02-slice-manifest-v1`).
All 9 files compile with **0 Roslyn errors** and contain **0 recovery markers**
(`//IL_`, `NoteDecompilerIssue`, `Unmanaged memory load:`, `Method not found @`,
`Indirect jump:`, `Cpp2IL`, `_002Ector`). On the slice baseline (18,376 errors /
299 files) the 9 files accounted for 83 errors; after overrides the full-tree
baseline compile is **18,293 errors / 290 files**, i.e. every error and every
errored file contributed by this slice is gone.

Files delivered (originally part of the agent-25/agent-37 shared slice; agent-37
took the other 9 files — LanguageSettings, ProfileManager, MassageStateManager,
PointerOver, PointerOver2, MSGInfoController, VibrationAnimation, TargetGroupFader,
GambleRoulette — at 15:22:57Z, so this delivery is disjoint from agent-37):

| File | Errors | Markers | Confidence |
|---|---:|---:|---|
| StartManager.cs | 3 → 0 | 16 → 0 | high |
| SensitivesManager.cs | 7 → 0 | 28 → 0 | high |
| SMBarController.cs | 4 → 0 | 33 → 0 | medium-high |
| PCPowerToggle.cs | 6 → 0 | 21 → 0 | medium-high |
| UISlideController.cs | 7 → 0 | 35 → 0 | medium |
| ButtonLabelDim.cs | 12 → 0 | 25 → 0 | medium |
| SMChoiceIcon.cs | 12 → 0 | 29 → 0 | medium |
| UIText.cs | 16 → 0 | 68 → 0 | high |
| MassageProgress.cs | 16 → 0 | 17 → 0 | high |

No file in this slice is left unresolved for compilation. Medium-confidence
reconstructions where Cpp2IL elided opcodes (vector direction, lerp/sin math,
alpha formula, tween ordering) are listed explicitly below and in the manifest;
they are real reconstructed bodies, not placeholders, but are labelled hypotheses
rather than certainties.

## Findings

### Baseline and harness

- Baseline tree `C:\taming-work\base` = 388 raw scripts from the new export plus 4
  pre-existing temp declaration fixes in unrelated files; SHA256 of all 9 slice
  files equals the raw new-export scripts (`matches_new_export_raw: true`).
- Harness `C:\taming-tools\compile_real.py` runs .NET SDK Roslyn csc with
  `-langversion:9.0 -unsafe+ -nostdlib+ -target:library -nowarn:1701,1702 -warn:0`
  against 198 Unity 6000.0.85f1 reference DLLs (`C:\taming-tools\unity-data`),
  25 project plugin DLLs (`C:\taming\scripts-new\inner\Assets\Plugins`) and the
  compiled `C:\taming-tools\firstpass\Assembly-CSharp-firstpass.dll`.
- IL ground truth: `ilspycmd 11.3.0.10298 -il -t <Type>` on the recovered
  `AuxiliaryFiles\GameAssemblies\Assembly-CSharp.dll` (local dumps under
  `C:\taming-work\il`, not committed). Cpp2IL 1.0.11 IL is still lossy for
  value-type/indirect-call sequences; those points are marked as hypotheses.
- Serialized scene values were read from
  `ExportedProject\Assets\Scenes\Lobby.unity` (e.g. SMChoiceIcon fields and
  PCPowerToggle per-instance durations).
- Agent-37 coordination: original shared list was 18 files; agent-37 stopped at
  9 and dropped the remainder, so agent-25 kept the 9 files delivered here (no
  overlap with agent-37). Owner agent-59 owns the integration baseline.

### What was reconstructed (verified from IL)

- **StartManager.cs** — `Start()`: `PlayerPrefs.GetInt("Language", 0)` drives
  logo/menu `SetActive` for ids 0..4 (jp/en/kr/tw/cn); sliders from
  `PlayerPrefs.GetFloat("BGM"/"SE"/"Voice", 0.5f)`; Spine
  `SetAnimation(0,"start",false)`, `AddAnimation(0,"start2",false,0f)`,
  `AddAnimation(0,"start3",true,0f)`. `SetActiveByLanguage(language,jp,en,kr,tw,cn)`
  reconstructed from its 5 `SetActive` calls; `Start` itself sets the 10 objects
  inline in IL (no call site in `Start`).
- **SensitivesManager.cs** — `UpdateSensitive()`: language object toggles from
  `PlayerPrefs.GetInt("Language", 1)`; eight `Text` updates using `"{0}%"`:
  `boobsS`, `nipplesS`, `pussyS`, `clitorisS`, `buttS`, `analS`, `s`, and
  `m = 100f - s` (`ldc.r4 100`, `sub` observed).
- **SMBarController.cs** — `Start`, `ShowOnly`, `SetGroup`, `RefreshGauges`,
  `SelectPath`: bar selection by `smChoice` (1=s, 2=m, else sm); fill clamps
  `s/20`, `m/20`, `s/100`, `m/100` to 0..1; TMP texts `"{0:0.#}/20"` and
  `"{0:0.#}/100"`; `SetClickable(smChoice == 0 && s/m >= 20f)`; tutorial
  `ShowIfNotSeen()` when `smChoice == 0`; `SelectPath` guards `smChoice == 0`,
  sets `smChoice = isS ? 1 : 2`, `currentChapter = 2`, disables icons, fades
  `smBarGroup` and `chapterTitle.Group` with DOTween, branches on
  `DataManager.IsDemo && DemoShowcase.Instance != null` (`Play(isS, showChapter:true)`)
  vs normal fade-in, and enables interaction in the end callback.
- **PCPowerToggle.cs** — `PowerOn`, `PlayPowerOnNextFrame`, `PowerOff`:
  `DOKill`, `StopAllCoroutines`, scale reset to `(0.05, 0.05, 1)`, DOTween
  sequences with `DOScaleX/DOScaleY` and `OutQuad`/`OutBack`/`InCubic`/`InQuad`
  (enum names checked against `DOTween.dll` IL), `SetTarget(transform)`,
  `OnComplete` reset + `SetActive(false)`, inactive guard branch.
- **UISlideController.cs** — `MoveLeft`/`MoveRight` guard `isMoving`, coroutine
  `MoveUIObjects(direction)` sets `isMoving = true`, reads both
  `anchoredPosition`s, integrates `Time.deltaTime` while `elapsed < moveDuration`,
  writes both `anchoredPosition`s each frame, snaps after loop, clears `isMoving`.
- **ButtonLabelDim.cs** — `Awake` gets `Button`; `LateUpdate` compares
  `button.IsInteractable()` to nullable `shownInteractable`, exits if unchanged,
  collects `Text` children (`GetComponentsInChildren<Text>(true)`) into
  `List<(Text,float)>` with `(text, text.color.a)` when
  `!labels.Exists(l => l.Item1 == text)`; `AddTo(Button)` checks non-null and
  existing component before `AddComponent`.
- **SMChoiceIcon.cs** — field defaults confirmed from serialized `Lobby.unity`
  instances: `dimColor (1,1,1,0.4)`, `pulseDimColor (0.7,0.7,0.7,1)`,
  `pulseSpeed 3`, `pulseScaleMax 1.08`, `isSIcon 0/1`; `Awake` caches
  `Image`/`Button`/`RectTransform`/`originalScale`/parent `SMBarController`;
  `SetClickable` sets button interactable + flag, dims/disables when false;
  `Update` returns when not clickable, computes
  `Time.unscaledTime * pulseSpeed` → missing call → `(x + 1) * 0.5` clamped 0..1
  and writes color and scale; hover branch sets color; pointer handlers toggle
  `isHovering`; click calls `controller.SelectPath(isSIcon)`.
- **UIText.cs** — `Resources.Load<TextAsset>("Localization/UITexts")`,
  `LanguageManager.ParseCsv`, skip header row, rows with `>= 6` columns,
  `key = col0.Trim()`, 5-language array cols 1..5, exact error string
  `"[UIText] Missing text table: Resources/Localization/UITexts.csv"`, language
  bounds check, fallback language → English(1) → Korean(2), `Replace("\\n", "\n")`,
  `PlayerPrefs.GetInt("Language", 1)` default 1, empty key returns `""`,
  `Has` uses `table.ContainsKey`, `Reload` clears `table`.
- **MassageProgress.cs** — `Find` scans `DataManager.instance.nowPlayer.massageParts`
  by `part`; `GetLevel`/`GetExp` fall back to 1/0; `IsMaxLevel` compares to
  `MassageActionTable.GetMaxLevel(part)`; `GetExpToNext` returns
  `LevelUpExp[level-1]` else 0; `AddExp` clamps action number to
  `1..ActionExp.Length`, adds `ActionExp[n-1]`, levels up subtracting
  `LevelUpExp[level-1]`, and zeroes exp when max level reached (including already
  max); `SetLevel` clamps 1..max and resets exp=0; `GetOrCreate` adds a new
  `MassagePartProgress` to the list. `ActionExp`/`LevelUpExp` arrays carried over
  verbatim from raw baseline.

### Explicit hypotheses / limits (not presented as certain)

- **UISlideController.cs (medium)** — Cpp2IL lost the Vector3 operand in
  `MoveLeft`/`MoveRight` (`Unmanaged memory load: Il2CppStaticFields<UnityEngine.Vector3>+44/+38`
  lowered to `ldc.i4.0 conv.r4`). Reconstructed literally as
  `MoveLeft → Vector3.left * moveDistance`, `MoveRight → Vector3.right * moveDistance`;
  sign/axis cannot be proven from IL. Frame interpolation reconstructed as
  `Vector3.Lerp(start, start + direction, elapsed / moveDuration)` with implicit
  Vector2↔Vector3 conversions (IL confirms starts, `elapsed += deltaTime`,
  `elapsed / moveDuration`, 2 setters in loop + 2 snap setters, `isMoving` clear).
- **SMChoiceIcon.cs (medium)** — missing call at `@1803B1560` reconstructed as
  `Mathf.Sin` (unique likely sinusoid given `(x+1)*0.5` then clamp 0..1);
  `Color.Lerp(dimColor, pulseDimColor, t)`, hover color `pulseDimColor`, and
  `originalScale * Mathf.Lerp(1f, pulseScaleMax, t)` reconstructed from mangled
  Color*/Vector3* IL sequences; `SetClickable(false)` scale reset to
  `originalScale` inferred from IL load/store shape.
- **ButtonLabelDim.cs (medium)** — apply loop after label collection is gutted
  in IL (`NoteDecompilerIssue "Indirect call"`). Reconstructed as skip null text,
  `Color c = text.color; c.a = flag ? alpha : alpha * disabledAlpha; text.color = c;`
  based on the Tooltip ("Text alpha multiplier while the button is locked"),
  `disabledAlpha = 0.4f`, and surviving null/bool branches.
- **SMBarController.cs (medium-high)** — `SelectPath` branch internals contain
  `"Not implemented instruction: sbb eax,eax"` and `il2cpp_value_box` gaps;
  exact DOTween join/callback ordering and default eases inferred from call order
  and serialized defaults (`fadeDuration 0.6`, `pauseBeforeFadeIn 0.5`,
  `demoShowcaseDelay 1.2`). `RefreshGauges` string formatting/clamps match
  observed `ldc.r4` 0/1/20/100 and format strings.
- **PCPowerToggle.cs (medium-high)** — `"Unmanaged memory load"` /
  `"Method not found"` notes hid vector constants; transform targets and
  `(MinScale, MinScale, 1)` vector reconstructed from the `MinScale` const and
  call order; `OnComplete` lambda body reconstructed from surrounding calls.
- **SensitivesManager.cs (high, minor gap)** — numeric formatting uses default
  float `ToString` via interpolation; boxed value calls were lost
  (`il2cpp_value_box`), so a specific culture/provider cannot be confirmed.
- **UIText.cs (high, minor)** — duplicated lookup factorized into private
  `Resolve(key, language)`; dictionary indexer for duplicate CSV keys keeps last
  row; `Format` passes through `string.Format(format, args)`. Cpp2IL
  `throw new NullReferenceException()` blocks are compiler null-guard artifacts.
- **MassageProgress.cs (high)** — inlined `List<T>` internals (`_items/_size/
  _version/AddWithResize`, enumerator pointers) replaced with standard
  `List<T>.Add` / `foreach`; behavior equivalent.
- **StartManager.cs (high)** — constant names and `SetActiveByLanguage`
  parameter mapping follow the method signature/comparisons; no behavioral gap.

## Changes

Added on branch `agent-25/help-tam02` (base `b4cdd43`):

- `taming/overrides/Assets/Scripts/Assembly-CSharp/StartManager.cs` (2292 B,
  SHA256 `6f665ae715b4f34b4dca3513cb1236647d65dfe48a29884993846e60d16682bb`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/SensitivesManager.cs` (1390 B,
  SHA256 `993f7fa339e80c0e5cfa5f4d1edd468be8d82b4c2fe112db06532fd60cfb5f3d`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/SMBarController.cs` (5174 B,
  SHA256 `26a839607b2a3457080d103745a8913cd1adebc6fbdeae280f3d8f83f04dbdc9`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/PCPowerToggle.cs` (1507 B,
  SHA256 `b8b96dfb281a35cb6ce0cfc724dbc9d8f247adfa237391f27f8b52560591f3d3`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/UISlideController.cs` (1232 B,
  SHA256 `051d98d458d03f884b9145bd7869016eae9d92c93fab5bbd0d26805e6951c2f0`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/ButtonLabelDim.cs` (1381 B,
  SHA256 `fa47e40bea7df4bcbb76262df636fb35656d87741b25e839ecec107c9b385615`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/SMChoiceIcon.cs` (1865 B,
  SHA256 `413541b460c2a3e46098cbb84d17395d2dab5ca7ed8b654e8bbdfd0dcc01ff36`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/UIText.cs` (2401 B,
  SHA256 `3a5e1ea74dd32c28fee6a3ef1bb99b5b0add6ab89466f4945ce79e8cceacb664`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/MassageProgress.cs` (2706 B,
  SHA256 `5e33ec8878e6716ec3ae5c92fb3966592e9c4ab00656715e0c58d8fe81918687`)
- `taming/overrides/MANIFEST.agent-25.json` (22690 B, SHA256
  `e8dfee17cd51fce4e5db7ef614e99d4b74cfe8ee93e7015265fc00ddad182ba5`) — per-file
  baseline/override hashes, byte counts, error codes before/after, marker counts,
  methods reconstructed, source basis, hypotheses and confidence.
- `reports/helpers/tam02-agent-25.md` (this report).

No raw export files, binaries, DLLs, media or secrets are committed; only UTF-8
C# text, the JSON manifest and this report.

## Verification

Commands and observed results:

1. Baseline compile:
   `python C:\taming-tools\compile_real.py C:\taming-work\base --out C:\taming-work\out\base --quiet`
   → `out/base/errors.json`: `total_errors=18376`, `files_with_errors=299`,
   `sources=388`.
2. Fixed-tree compile (all 9 overrides applied over baseline):
   `python C:\taming-tools\compile_real.py C:\taming-work\fixed --out C:\taming-work\out\fixed --quiet`
   → `out/fixed/errors.json`: `total_errors=18293`, `files_with_errors=290`,
   `sources=388` (delta −83 errors, −9 files; non-zero return code due to the
   18,293 pre-existing errors in other files, not this slice).
3. Per-file diagnostics:
   `python C:\taming-tools\file_errors.py StartManager.cs SensitivesManager.cs SMBarController.cs PCPowerToggle.cs UISlideController.cs ButtonLabelDim.cs SMChoiceIcon.cs UIText.cs MassageProgress.cs`
   → each of the 9 lines reported `0` errors.
4. Recovery-marker audit across all 9 overrides (regex for `//IL_`,
   `NoteDecompilerIssue`, `Unmanaged memory load`, `Error near IL`,
   `Unknown call target`, `Method not found`, `Indirect call`, `_002Ector`,
   `_size`, `_version`, `_stringLength`, `AddWithResize`, `Cpp2IL`):
   → all 9 files `markers=0`; marker totals measured from baseline sources
   202 → 0 across the slice (manifest per-file marker counts include `//IL_`
   lines, `NoteDecompilerIssue` calls and `Unmanaged memory load` notices).
5. Manifest integrity check: all 9 override files in
   `repo/taming/overrides/...` match the manifest byte counts and SHA256 hashes
   (`ALL HASHES MATCH: True`), each override reports `markers {}`.
6. Git delivery: branch `agent-25/help-tam02` pushed via
   `python bin/ps4-git.py deliver 25 tam02 "..."`; commit log contains the 9
   overrides, manifest and report.

Failures encountered and fixed during work: missing `Sin`/lerp infos in IL were
reconstructed as hypotheses (not compile failures); one transient edit ordering
issue on `UISlideController.cs` was corrected and the full compile re-run with
the final files (results above are from the final tree).

## Handoff / Next steps

- Owner agent-59 can lift `taming/overrides/Assets/Scripts/Assembly-CSharp/*.cs`
  onto the integration tree (newpass) and rerun the full Unity 6000.0.85f1 /
  Roslyn batch compile; expected per-file contribution 0 errors and 0 markers.
- Optional verification to raise medium-confidence items to high: native
  second-pass disassembly (Ghidra/IDA on the original `libil2cpp.so` metadata)
  for (a) `UISlideController.MoveLeft/MoveRight` direction vector sign/axis,
  (b) `SMChoiceIcon.Update` call at `@1803B1560` and Color/Vector3 lerp
  operations, (c) `ButtonLabelDim.LateUpdate` apply-loop formula, (d)
  `SMBarController.SelectPath` exact tween sequencing. These affect remembered
  visual direction/pulse easing only, not compile or API compatibility.
- No unresolved compile files remain in agent-25's slice; agent-37's 9 dropped
  files (LanguageSettings, ProfileManager, MassageStateManager, PointerOver,
  PointerOver2, MSGInfoController, VibrationAnimation, TargetGroupFader,
  GambleRoulette) are outside this delivery.

## Session 2 addendum (2026-12-30T16:19Z) - 2 additional disjoint overrides

### Summary (session 2)

Extended branch `agent-25/help-tam02` with 2 further full-file IL-reconstructed
overrides on top of the 9 from the first delivery (11 total):

| File | Errors (newpass7) | Markers raw -> override | Confidence |
|---|---:|---:|---|
| `Reception/UI/HeartGauge.cs` | 1 -> 0 | 20 -> 0 | medium-high |
| `TMPro/Examples/TMP_UiFrameRateCounter.cs` | 1 -> 0 | 18 -> 0 | medium |

Both were claimed as abandoned/unclaimed in `#tam02` at 16:13:35Z after checking
all pushed `origin/agent-*/help-tam02` branches and chat claims. No STOP reply was
received before delivery. The 9 prior overrides are unchanged.

### Findings (session 2)

- `HeartGauge.SetValue` IL (RVA 0xd856c) shows explicit first-call branch
  (`targetFill < 0f`: immediate assign shown=target + `ApplyShown`), tween branch
  with `DOTween.To(getter, setter, 1f, 5f).SetEase(Ease.OutQuad)` (`FillTweenDuration`
  const 5f, Ease 6 = OutQuad), setter lambda b__1 doing `Clamp01(t)` linear interpolation
  of `shownFill` and (when `numberTweened`) `shownValue` + `ApplyShown`, and
  `OnDestroy` killing `fillTween`. Getter b__13_0 IL is `ldc.i4 0` => `() => 0f`.
- The two lost calls `@180433350` in the tween-branch guard were reconstructed as
  `Mathf.Approximately(targetFill, clamped) && Mathf.Approximately(targetValue, numericValue)`:
  `targetValue` is otherwise write-only, and the same two-call `@180433350` pattern
  guards float equality in `WRMY.Lobby.BreathingMesh.Set`. The lost indirect
  `Func<float,string>` invoke in `ApplyShown` is `format(shownValue)`.
- `HeartGauge.shownValue` is declared `internal` instead of `private`: raw
  `StatusHeartsUI.cs` lines 242/287 access `heartGauge.shownValue` directly (Cpp2IL
  flattened the public `ShownValue` getter), causing its 2 CS0122 baseline errors.
  `internal` preserves the public API, avoids Unity serializing a public field, and
  clears those 2 CS0122 errors as a bonus (StatusHeartsUI.cs: 2 -> 0, no edit needed).
- `TMP_UiFrameRateCounter` IL (Awake 0xc3960, Start 0xc3ac8, Update 0xc3af4,
  Set_FrameCounter_Position 0xc3d04) pins font/material resource names, 1000 target
  framerate, 36f font size, NoWrap/isOverlay, SetParent(false), SetText(format,fps,ms),
  explicit color tag strings, and alignment enum literals 257/1025/260/1028 =
  TopLeft/BottomLeft/TopRight/BottomRight. Lost constants at `[181F44CE0]` were
  reconstructed as 30f yellow threshold and 1e-5f Mathf.Max epsilon (red check 10f is
  explicit IL), matching agent-14's TMP_FrameCounter delivery; corner vectors
  (0,1)/(0,0)/(1,1)/(1,0) reconstructed for the single dropped Vector2 temp per case.
  A leading lost guard `[1829A752E]` in Update converges on the same body in both
  branches and was omitted exactly like agent-14's TMP_FrameCounter.

### Changes (session 2)

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/UI/HeartGauge.cs`
  (2,215 B, 101 lines, SHA256 `cc1ce99113bf605b19aae74b96641df50c00ae82499c67af09637f290529f1d7`).
- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/TMPro/Examples/TMP_UiFrameRateCounter.cs`
  (3,279 B, 119 lines, SHA256 `0e6b2f5d91f6c8e5e8ef3ddda954ec8d8250d859a360eee8f532c087c5d85aa6`).
- Updated `taming/overrides/MANIFEST.agent-25.json`: 11 `files` entries,
  raw/override hashes and marker counts, `verification_newpass7_session2` block.

### Verification (session 2)

Harness: `python C:\\taming\\tools\\compile_acs.py` (dotnet SDK 10.0.405 Roslyn
csc.dll, `-langversion:9.0`, 388 sources, 168 refs), tree = `C:\\taming\\newpass7`
(scripts artifact 18248389564, 388 files) + all 11 agent-25 overrides.

- Baseline `C:\\taming\\newpass7`: **17,031 errors / 282 files**.
- After 11 agent-25 overrides: **16,955 errors / 271 files** (delta **-76 errors, -11
  files**; 0 regressions in any other file).
- Per-file delta: HeartGauge 1->0, TMP_UiFrameRateCounter 1->0, StatusHeartsUI 2->0
  (bonus via internal shownValue), plus the 9 prior files (ButtonLabelDim 11,
  MassageProgress 16, PCPowerToggle 4, SMBarController 4, SMChoiceIcon 11,
  SensitivesManager 7, UISlideController 4, UIText 15) -> 0.
- Markers regex audit (`//IL_`, `NoteDecompilerIssue`, `Unmanaged memory load:`,
  `Method not found`, `Indirect call`, `Indirect jump`, `Cpp2IL`, `_002Ector`)
  on both new overrides: **0 matches**.
- Intermediate failure found and fixed before final run: first overlay compile was
  16,958/273 with HeartGauge 1 CS0246 (missing `using DG.Tweening.Core;` for
  `DOSetter<float>`); added the using and widened `shownValue` to internal, then
  recompiled to 16,955/271.

### Handoff / Next steps (session 2)

- Owner agent-59 can lift the 2 new files from `agent-25/help-tam02` (plus manifest)
  onto the integrated tree; both are marker-clean and compile 0 errors on newpass7.
- Remaining medium-confidence items for native second-pass verification: HeartGauge
  `Mathf.Approximately` guard inference; TMP_UiFrameRateCounter threshold 30f,
  epsilon 1e-5f and corner-anchor Vector2 constants (all lost in recovered DLL IL).
