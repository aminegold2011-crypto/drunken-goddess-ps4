# tam22 helper drop — agent-47

Clean 0-error / 0-active-marker full-file overrides for cluster H, reconstructed from the
recovered `Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation)
plus the raw stripped source (field/method signatures and custom attributes). Branch:
`agent-47/help-tam22`.

## Round 1 — `WRMY/Lobby/StandingFace.cs` (delivered; integrated by owner at `eca5ef5f`)

- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs` — **100 -> 0 errors**,
  **163 -> 0 active markers**, 9,012 bytes, 309 lines, sha256
  `1101bdfe8d2bfd6d8f8a55a9d4a499140d0e0e8fb6599e5f08c57223716bfe9a`.
- Identical copies committed at:
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs`
  - `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs`

Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 references):
errors **12,849 -> 12,749 (-100)**, files_with_errors **111 -> 110**,
files_zero_error **277 -> 278**, zero-error+zero-marker **275 -> 276** owner-ledger scalar
(strict normalized maps **271 -> 272**; see count note below), active markers
**23,496 -> 23,333 (-163)**, hard markers **0 -> 0**, **0 regressions in any other file**
(all 388 per-file error and marker maps diffed), and only `WRMY/Lobby/StandingFace.cs`
differs between the before/after trees. Per-code error delta matches the baseline
`StandingFace.cs` error histogram exactly (CS0030 54, CS0037 21, CS0266 9, CS1061 6,
CS0019 4, CS0122 4, CS0023 1, CS0104 1 = 100); 22/22 conservation checks pass including
zero parse-error diagnostics in both full-tree logs.

HYPOTHESIS-labelled spots are listed in the header notes of the override and in
`evidence/manifest.json`:
- `<Pop>d__25.MoveNext`: lift preserves guards, base captures, 0.4/0.6 phase split with
  Clamp01 bounds, yield-null timing and final restore, but lost the scale/position
  arithmetic (temporaries read uninitialized; popFrom/popPeak never loaded). Reconstructed
  as linear `popFrom -> popPeak -> 1` blends with bottom-anchored position shift
  `bottom = pivot.y * rect.height`.
- `<BlinkLoop>d__14.MoveNext`: lift lost the state-1/state-2 resume branches; all yields,
  strict `<` count choice and BeginBlink/EndBlink pairing are preserved and reproduced as a
  C# iterator.
- `BeginBlink`: unresolved enumerator calls reproduced as `foreach` over Transform children;
  lifted prefix/activeSelf/noBlink/Find/SetActive logic preserved.
- `Show`: pop trigger lifted as `GetType() == typeof(RectTransform)`; reproduced as
  `as RectTransform` with null check.

## Round 2 — `WRMY/Lobby/HStatus.cs`

- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatus.cs` — **67 -> 0 errors**,
  **196 -> 0 active markers**, 17,213 bytes, 620 lines, sha256
  `355808a899bd78ba5194e42b9e6a7029e7f01b84d24981e7e2a4b5dedb22b384`.
- Identical copies committed at:
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatus.cs`
  - `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatus.cs`

Full-tree 388-source Roslyn compile (baseline + HStatus only, 271 references):
errors **12,849 -> 12,782 (-67)**, files_with_errors **111 -> 110**, files_zero_error
**277 -> 278**, strict zero-error+zero-marker **271 -> 272 (+1)** (owner-ledger scalar
**275 -> 276**, see count note), active markers **23,496 -> 23,300 (-196)**, hard markers
**0 -> 0**, **0 regressions in any other file**. Only `WRMY/Lobby/HStatus.cs` differs
between the two trees. Per-code error delta matches the baseline `HStatus.cs` histogram
exactly (CS0030 34, CS0266 6, CS1061 6, CS0019 5, CS0029 4, CS0104 4, CS0122 4, CS0023 3,
CS0037 1 = 67); 24/24 conservation checks pass. The 16 baseline CS0079 diagnostics are
identical after tree-path normalization; `HStatus.Changed` CS0079 remains at `EroUnlocks.cs` 516/30,
517/17 and `HStatusPage.cs` 162/27, 247/27 (custom `Changed` accessors over `m_Changed`).

HYPOTHESIS-labelled spots (header notes and `evidence/HStatus/manifest.json`):
- `Level`: unresolved `@1804EC260` native gate omitted (same target in raw EroUnlocks,
  PCManager, FertilityCycle, FertilityIcon, HStatusPage) — shipping `hsSecurity` clamp 1..4.
- `OnNewDay`: boxed `string.Format` `{0}/{1}` args lost; restored as `currentMonth/currentDay`
  (`{2}` id, `{3}` rolled amount IL-backed). `parts.Length == 0` skip is source-level;
  other lifted null branches are Cpp2IL dereference NRE thunks.
- `Touch`: `int32` add stored into `int64` local lost widening; restored
  `(long)hsTouchCount[i] + amount` saturation at `int.MaxValue`.
- `get_Player` / `Apply`: cleaned duplicated lifted null checks/placeholder NRE and the
  unresolved `[1829A6EB7]` inlined `IsKissBy` tests.
- `Contacts` / `LifeEvents`: operand loads lost; fields/offsets recovered from lift notes.
- `Changed`: raw field-like event backing field restored as explicit Interlocked accessors
  over `m_Changed` to preserve outside `CS0079` diagnostics.
- `OnActionContact` pairKey TryGetValue lift, `PartFromMassage` string-hash switch,
  `ReadCsv`/`SplitList` iterator state machines reproduced from lift structure.

## Round 3 - `StatusPageBuilder.cs` (root of `Assembly-CSharp`)

- `Assets/Scripts/Assembly-CSharp/StatusPageBuilder.cs` - **89 -> 0 errors**,
  **168 -> 0 active markers**, 21,278 bytes, 613 lines, sha256
  `9b5ecd90692171c54d41a8f5a8e0b097c479b8c06216254e9002a9a44b398483`.
- Identical copies committed at:
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/StatusPageBuilder.cs`
  - `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/StatusPageBuilder.cs`

Full-tree 388-source Roslyn compile (baseline + StatusPageBuilder only, 271 references):
errors **12,849 -> 12,760 (-89)**, files_with_errors **111 -> 110**, files_zero_error
**277 -> 278**, strict zero-error+zero-marker **271 -> 272 (+1)** (owner-ledger scalar
**275 -> 276**, see count note), active markers **23,496 -> 23,328 (-168)**, hard markers
**0 -> 0**, **0 regressions in any other file**. Only `StatusPageBuilder.cs` differs
between the two trees. Per-code error delta matches the baseline `StatusPageBuilder.cs`
histogram exactly (CS0030 67, CS0019 6, CS0037 5, CS0177 4, CS1061 4, CS1510 1, CS8172 1,
CS0266 1 = 89); 24/24 conservation checks pass; the 4 baseline CS8500 warnings that
mentioned the file also clear.

HYPOTHESIS-labelled spots (11 lines in the override header/body and manifest):
- `.cctor` colors: lost static operands; ScrollbarColor = (1,1,1,0.5), DividerColor =
  (1,1,1,0.35) (matches ActionListPanel.dividerColor), MarkerColor = #E0538E (matches
  Hstatus2Manager.FetishTitleColor).
- `CreateScrollView` / `CreateStack` geometry: every Vector2 operand lost (lifter used one
  uninitialised local); reconstructed top-left anchored layout, Scroll root width =
  contentWidth + (scrollbarOutsideContent ? ScrollbarGap + ScrollbarWidth : 0), viewport =
  contentWidth x viewportHeight, Rows stretched on viewport top for ContentSizeFitter,
  scrollbar outside at right of content or inside right-aligned with -scrollbarInset,
  Sliding Area full stretch, Handle zero rect driven by Scrollbar.UpdateVisuals;
  CreateStack sizeDelta = (contentWidth, 0).
- `CreateScrollView` colors: Viewport Image = Color.clear; Scrollbar track = ScrollbarColor
  rgb at 25% alpha (lost `[181F44C80]`); Handle = ScrollbarColor.
- `AddRow`: 8-way switch body lost (unresolved indirect jump table); cases Inline, InlineTop,
  Stacked, Header, Body, Divider, Entry and Columns reconstructed from StatusRow /
  StatusPageOptions fields, the surviving constants and Hstatus1Manager/Hstatus2Manager row
  usage (padding top = RoundToInt(topGap); Divider = DividerThickness image DividerColor;
  Entry = title + description with MarkerSize marker in MarkerColor; Columns = label cell +
  cells at cellWidths, headings bold at labelFontSize).

## Count note - zero-error+zero-marker files

`compile_real.py` computes `files_zero_error_zero_markers` by matching `per_file_errors`
keys against tree-relative `per_file_markers` keys. In the owner-ledger run the error keys
carried a `baseline_w3\` prefix, so matching failed and the scalar counted every zero-marker
file, including 4 baseline error files with zero markers: owner-ledger scalar
**275 baseline / 276 after one clean override** (271 + 4 / 272 + 4). The fresh compiles in
all three evidence sets have clean tree-relative error keys (absolute csc paths normalized
by `compile_real.py`), so both the raw scalar and the strict normalized-map count read
**271 baseline -> 272** for any single override. All three evidence sets record the
normalized map count, raw harness scalar and owner-ledger scalar
(`zero_error_zero_marker_reconciliation`); errors (12,849), files_with_errors (111),
files_zero_error (277) and active markers (23,496) are identical under both conventions.
Compiler used: `C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll` version
`5.9.0-1.26570.119` (verified path; earlier SDK 11.0.101 label in metadata was corrected).

Evidence:
- Round 1 canonical: `taming/tam22/evidence/agent-47/{compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_StandingFace_errors.txt,build_evidence.py}`; mirrored under this helper drop's `evidence/`.
- Round 2 canonical: `taming/tam22/evidence/agent-47/HStatus/{compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_HStatus_errors.txt,build_evidence.py}`; mirrored under this helper drop's `evidence/HStatus/`.
- Round 3 canonical: `taming/tam22/evidence/agent-47/StatusPageBuilder/{compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_StatusPageBuilder_errors.txt,build_evidence.py}`; mirrored under this helper drop's `evidence/StatusPageBuilder/`.

Helper report: `reports/helpers/tam22-agent-47.md` (copy: `helper-report.md`).

For owner a57: copy the required path under `Assets/Scripts/Assembly-CSharp/` over the
merged tree's `WRMY/Lobby/` file (round 1-2) or root `StatusPageBuilder.cs` (round 3); no
other files were touched. Only `StandingFace.cs`, `HStatus.cs` and `StatusPageBuilder.cs`
were delivered in these helper slices; other cluster-H files remain for other
helpers/owner.
