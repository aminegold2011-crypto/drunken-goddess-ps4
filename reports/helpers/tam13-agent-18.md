# tam13 — Helper report: agent-18 (DemoShowcase.cs clean full-file override)

Agent: **18** (helper) · Branch: `agent-18/help-tam13` · Task: `tam13` (owner agent-59)
Base: `origin/main` `71435aa6` (branch is 2 later CI/emulator commits behind main at delivery) · Date: 2027-01-01

## Summary

Delivered a clean, full-file override for `DemoShowcase.cs` reconstructed from the recovered
`Assembly-CSharp.dll` IL and the tam08 WIP skeleton. The three methods with damaged pseudo-IL
were rebuilt: `Build()` (RVA 0x16084, 12,922 B), `PlayRoutine.MoveNext` (118 B stub) and
`ShowChapter.MoveNext` (106 B stub).

| File | Bytes | Lines | SHA-256 | Errors before → after | Markers before → after |
|---|---:|---:|---|---:|---:|
| `DemoShowcase.cs` | 53,265 | 1,915 | `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262` | 575 → 0 | 679 → 0 |

Full-tree 388-source compile against 167 references: **12,245 → 11,670 errors (-575)**,
files with errors **118 → 117**, zero-error files **270 → 271**, zero-error + 0-marker files
**249 → 250**, **0 regressions** in any other file. Tree byte diff vs `merged`: only
`DemoShowcase.cs`.

The override is committed in two identical copies:
- `taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` (canonical override path)
- `taming/tam13/helpers/agent-18/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` (helper drop)

Evidence: `taming/tam13/helpers/agent-18/evidence/{manifest.json,compile_run.txt,il_evidence.txt,baseline_merged.json,after_demoshowcase.json}`
and `taming/tam13/helpers/agent-18/README.md`.

Honest scope note: this slice is the whole `DemoShowcase.cs` file. The IL-proven structure,
component graph, field bindings, colors, static data and surviving constants are recovered;
the layout numbers lost to pseudo-IL stack-slot damage and the lost bodies of the two
iterator `MoveNext` methods are explicitly labelled `HYPOTHESIS` in the source (8 comment
labels) and listed below. No Unity/device runtime or visual verification was possible in this
host harness.

## Findings

### Recovered IL source and DLL variant

- Local DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9` (host-only, not committed).
  This is the same 3,726,848 B variant used by helper a27 and cited by a11/a18. The tam13 brief
  / owner README cite a 3,724,800 B variant (`2B28D301...`).
- RVA check against the brief: `Build` at RVA **0x16084**, code size **12,922 B (0x327a)** in the
  local IL (dump lines 6493-10498) matches the brief exactly. `PlayRoutine.MoveNext` at RVA
  **0x1b5a30**, 118 B (0x76), and `ShowChapter.MoveNext` at RVA **0x1b5eb4**, 106 B (0x6a), are
  **+0x1d0** relative to the brief's RVAs (consistent with the different DLL variant), and the
  code sizes 118 B / 106 B match the brief. All RVAs here are relative to the local variant.
- Tools: `ilspycmd` 11.3.0.10298. Full IL dump `C:\taming\Assembly-CSharp.full.il.txt`
  (27,212,913 B, sha256 `1ad39138...`); filtered class IL `C:\taming\DemoShowcase.fromfull.il.txt`
  (385,550 B, sha256 `77eb0560...`); Build event trace `C:\taming\Build.events.txt` (53,072 B);
  WIP reference `C:\taming\DemoShowcase.tam08.cs` (89,056 B, sha256 `351ac731...`).

### Recovered logic (IL-confirmed)

- **Class surface**: nested types `Slide`, `Shot`, `Link`, `ButtonFx`, iterator state machines
  (`<PlayRoutine>d__53`, `<ShowChapter>d__55`, etc.), fields, attributes and `IsPlaying`
  preserved from the merged source/IL. Public API surface diff vs merged is only that
  `Slide.GetImages()` is no longer declared `unsafe` (same signature/return type); all callers
  in the 388-file tree compile unchanged (0 regressions).
- **`Build()` (RVA 0x16084, 12,922 B, 3,321 IL lines)**: the pseudo-IL body survives and proves
  the object graph, GameObject names in IL order — `DemoShowcase`, `Card`, `Content`, `Sub`,
  `Links`, `Chapter`, `Label`, `ChapterLine`, `Title`, `Slide`, `CaptureArea`, `View`, `Zoom`,
  `Accent`, `Caption`, `Dots`, `ClickHint`, `Frame`, `Capture`, `CaptureNext` — component types
  and creation order (`DemoShowcase`: RectTransform+Image+CanvasGroup; `Card`/`Chapter`/`Slide`:
  RectTransform+CanvasGroup; `Content`/`CaptureArea`/`Zoom`: RectTransform; `View`:
  RectTransform+RectMask2D+Image), parent/child links (e.g. `ChapterLine` under root rect,
  `chapterLabel`/`chapterName` under `Chapter`, `Frame` under `CaptureArea`, `View` under
  `Frame`, `Zoom` under `View`, `Capture`/`CaptureNext` under `Zoom`, `Accent`/`Title`/`Caption`/
  `Dots` under `Slide`, `ClickHint` under root), helper call counts (NewText ×7, NewImage ×5,
  NewRow ×2, Stretch ×8, SetParent ×8, `RoundedSprite.Apply(..., 8f)` ×1, `newobj GameObject` ×8,
  `SetActive` ×3, `blocksRaycasts`/`interactable` ×3 each), and field stores (`rootGroup`,
  `cardGroup`, `cardTitle`, `cardSub`, `linkRow`, `cardContent`, `chapterGroup`, `chapterLabel`,
  `chapterLine`, `chapterName`, `slideGroup`, `zoomRoot`, `slideImage`, `slideImageNext`,
  `slideAccent`, `slideTitle`, `slideCaption`, `dotRow`, `clickHint`).
- **`Build()` recovered canvas and constants**: `FindObjectsByType<Canvas>(FindObjectsSortMode.None)`
  loop with `isRootCanvas`, same-scene check (`candidateObject.scene != base.gameObject.scene`
  → skip) and `GetComponent<CanvasScaler>() != null` parent search; `overrideSorting = true`,
  `sortingOrder = 500`; when no parent canvas: `ScreenSpaceOverlay` + `CanvasScaler`
  (`ScaleWithScreenSize`, `referenceResolution` 1080×1080, `Expand`) + `GraphicRaycaster`;
  `AspectRatioFitter` `FitInParent` (3), `aspectRatio = 1.7777778f`; `RoundedSprite.Apply(..., 8f)`;
  `View` image color equals `backgroundColor` and `offsetMax = (-4,-4)`; `chapterLine.sizeDelta`
  uses `(0.585f, 3f)`; slide title `FontStyle.Bold`; surviving float constants 0.245, 0.165,
  0.33, 0.42.
- **`Build()` call-site gap and fix**: scanning the full recovered class IL, `Build` has no
  surviving call site (only method definition and `} // end of method DemoShowcase::Build`);
  `Awake` (12 B) only sets `Instance = this`, `Start` (409 B) conditionally starts `PlayRoutine`
  when `showOnLoadAfterChoice && DataManager.IsDemo && nowPlayer != null && smChoice != 0 &&
  !IsPlaying`, and `Play` (129 B) starts `PlayRoutine` when `!IsPlaying`. Since the only lost
  bodies are `PlayRoutine.MoveNext` and `ShowChapter.MoveNext`, the reconstructed
  `PlayRoutine` state 0 calls `demoShowcase.Build()` when `rootGroup == null` (labelled
  HYPOTHESIS); without it state 0 dereferences `slideGroup` and would throw
  `NullReferenceException` at runtime.
- **`PlayRoutine.MoveNext` stub (RVA 0x1b5a30, 118 B)**: surviving body is only the unmanaged
  load / unresolved indirect-jump stub strings and a state-range check `ldc.i4 11; cgt`
  (`state > 11` → default `return false`), proving states 0..11 exist (11 yield sites). Nested
  class fields `pages = List<(List<Slide> route, Color accent)>`, `<>7__wrap2` enumerator,
  `shots = List<Sprite>`, `isS`, `showChapter`; `Dispose()`/`<>m__Finally1()` confirm a
  `foreach` over `pages` with try/finally disposing the enumerator (states -3, -7..-5).
- **`ShowChapter.MoveNext` stub (RVA 0x1b5eb4, 106 B)**: surviving state-range check
  `ldc.i4 8; cgt` proves states 0..8 exist (8 yield sites); nested class fields `line`
  (RectTransform), `draw`/`shrink` (Coroutine); `Dispose()` is a bare `ret`. Members used in
  the reconstruction are the recovered ones: `chapterLine`, `chapterLabel`, `chapterName`,
  `chapterGroup`, `chapterColor`, `textColor`, `chapterHoldSeconds`, `chapterFadeSeconds`,
  `SetFont`, `ScaleLine`, `Fade`, `HoldOrClick`.
- **Helper coroutines and UI methods preserved from merged IL-derived code**:
  `HoldOrClick`, `ScaleLine`, `Fade`, `ShowShots`, `ClickedOutside`, `WaitClick`, `ShowCard`
  (ending adds 32 px link buttons and 52 px content offsetY), `ShowSlide` (texts from
  `slide.titleKey`/`captionKey`, 16:9 capture reset), `GoToTitle`, `SetDots` (36×36 `●` dots,
  font size 22), `Breathing`, `NewTextButton`, `NewText`, `NewImage`, `NewRow`, `SetFont`,
  `Stretch`, `WithAlpha`. Static slide keys recovered from `DemoShowcase::.ctor` IL:
  `ui.demo.s_normal.title/.caption`, `ui.demo.m_normal.title/.caption`,
  `ui.demo.s1.title/.caption`, `ui.demo.m1.title/.caption`.

### IL damage and HYPOTHESIS items (not claimed as recovered)

Pseudo-IL erased the stack arguments of the `NewText`/`NewImage`/`NewRow`/`Stretch` calls in
`Build()` (uninitialized dummy slots) and both iterator `MoveNext` bodies are lost stubs. Every
inferred spot carries an explicit `HYPOTHESIS` comment in the source (8 occurrences) and is
listed in `evidence/manifest.json`:

1. **`Build()` layout arguments**: all `anchorMin`/`anchorMax`, font sizes, alignments, card /
   slide / chapter / dot / clickHint rects, accent-bar geometry, and spacing values (link row
   33f, dot row 12f) are inferred values chosen to fit the recovered consumers (`ShowCard`
   offsetY 52, `SetDots` 36×36 @ size 22, `ShowCard` link buttons size 32, 16:9 captures,
   1080×1080 reference canvas). Not byte-exact; pending device screenshot comparison.
2. **`Build()` capture image colors**: constructor color arguments for `Capture`/`CaptureNext`
   were lost; `Color.white` inferred (matches `ShowSlide` resetting `slideImage.color`).
3. **`Build()` chapter line geometry**: assignments to `chapterLine` pivot/sizeDelta are proven
   and sizeDelta `(0.585, 3)` is recovered, but anchor/pivot values (0.08,0.515)-(0.92,0.515),
   pivot (0.5,0.5) are inferred.
4. **`Build()` slide layout**: Title 40 Bold / Caption 26 / Accent bar rect are inferred except
   the recovered `FontStyle.Bold` and the proven pivot/sizeDelta assignment on `Accent`.
5. **`PlayRoutine.MoveNext` body entirely lost**: 11-state flow, page order
   (`isS` ? `sSlides, mSlides` : `mSlides, sSlides`), `showChapter` branch, fade/click sequence,
   0.8 s click lock, end/outro card order are inferred.
6. **`PlayRoutine` lazy `Build()` call**: see Findings; required because `Build()` has no
   surviving caller, but the original call site is unknown.
7. **`ShowChapter.MoveNext` body entirely lost**: 9-state flow, 0.5 s line draw, 0.35 s line
   shrink, chapter number 1, text keys `ui.chapter.label` (format string) + `ui.chapter.1`,
   colors and activation toggles are inferred.
8. **`ShowChapter` / `PlayRoutine` timing constants**: `WaitClick` lockSeconds 0.8f and
   ScaleLine durations 0.5f / 0.35f are inferred from the yields.

UI text keys used by the lost bodies (`ui.demo.end.title`, `ui.demo.end.sub`,
`ui.demo.outro.title`, `ui.demo.outro.sub`, `ui.demo.click`, `ui.demo.click_title`,
`ui.chapter.label`, `ui.chapter.1`) were observed in a previous session from the Taming
`UITexts` export on agent-38. At handoff time agent-38 is reachable over SSH but
`C:\taming\a18_assets\UITexts.txt` no longer exists there, so these keys could not be
re-verified locally and are reported as prior-session evidence only. `ui.chapter.*` and
`ui.demo.click*` could not be confirmed from the recovered IL (the strings were used only in
the lost bodies / helpers). If a key is wrong, the `UIText.Get` fallback/display text for the
ending card and chapter label is the visible symptom; the keys are trivial to swap in the two
reconstructed MoveNext methods.

Compilation proves type/API correctness, not pixel-exact Unity layout or runtime behavior.

## Changes

- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` — clean full-file
  override, 53,265 B, 1,915 lines, 0 errors / 0 markers.
- Added `taming/tam13/helpers/agent-18/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` —
  byte-identical helper copy (same SHA-256).
- Added `taming/tam13/helpers/agent-18/README.md`, `evidence/manifest.json`,
  `evidence/compile_run.txt`, `evidence/il_evidence.txt`,
  `evidence/baseline_merged.json` (full per-file baseline maps, 388 files),
  `evidence/after_demoshowcase.json` (full per-file after maps).
- Added this report `reports/helpers/tam13-agent-18.md`.
- No other source files were modified. None of tam12's four marker files
  (`ActionEntryButton.cs`, `ArinNextPanel.cs`, `Reception/Controllers/CommandExecutor.cs`,
  `WRMY/Lobby/HStatusPage.cs`) were touched. No original game bins/media/DLLs were committed.

## Verification

Harness calibrated baseline on `C:\taming\merged` (388 sources, 167 refs) reproduced the
owner's numbers exactly: `rc=1, errors=12245, files_with_errors=118, files_zero_error=270,
files_zero_error_zero_markers=249`; `DemoShowcase.cs` = 575 errors / 679 markers.

Candidate tree `C:\taming\work_a18` = copy of `C:\taming\merged` with only `DemoShowcase.cs`
replaced by the spliced candidate (all other 387 files byte-identical; tree byte diff
`['DemoShowcase.cs']`).

Commands run:

```powershell
python C:\taming\tools\a18_splice.py
python C:\taming\tools\compile_real.py --src C:\taming\work_a18 --log C:\taming\logs\a18_after.log --json C:\taming\logs\a18_after.json --out-dll C:\taming\logs\a18_after.dll
python C:\dgps4-a18\work\compare_a18.py
```

Exact harness output after:

```text
{"rc": 1, "sources": 388, "refs": 167, "errors": 11670, "files_with_errors": 117, "files_zero_error": 271, "files_zero_error_zero_markers": 250}
top codes: [('CS0030', 6563), ('CS0019', 1275), ('CS1061', 1226), ('CS0266', 786), ('CS0037', 675), ('CS0029', 302), ('CS1503', 273), ('CS0023', 215), ('CS1510', 71), ('CS1950', 43), ('CS1678', 28), ('CS0165', 27)]
```

Per-file conservation output:

```text
DemoShowcase base err/mk: 575 679
DemoShowcase after err/mk: 0 0
changed errors: [('DemoShowcase.cs', 575, 0)]
changed markers: [('DemoShowcase.cs', 679, 0)]
regressions: []
totals base: 12245 118 270 249 24381
totals after: 11670 117 271 250 23702
delta errors: -575 delta markers: -679
tree diffs: ['DemoShowcase.cs']
```

| Scenario | rc | Sources | Refs | Errors | Files w/ errors | Zero-error | Zero-error + 0 marker | `DemoShowcase.cs` err/mk |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| baseline `merged` | 1 | 388 | 167 | 12,245 | 118 | 270 | 249 | 575 / 679 |
| candidate `work_a18` | 1 | 388 | 167 | 11,670 | 117 | 271 | 250 | **0 / 0** |
| delta | — | — | — | **-575** | **-1** | **+1** | **+1** | **-575 / -679** |

- Per-file conservation diff (`per_file_errors` and `per_file_markers`, all 388 files):
  error regressions `[]`, marker regressions `[]`; only decrease is `DemoShowcase.cs`
  (575→0 errors, 679→0 markers).
- `C:\taming\logs\a18_after.log` (1,816,090 B): **0 diagnostic lines** mentioning
  `DemoShowcase.cs` (absent from `per_file_errors` in `a18_after.json`).
- Independent marker scan of both committed override copies (`//IL_`, `NoteDecompilerIssue`,
  `Method not found @`): **0** occurrences; 0 `unsafe`, 0 `Cpp2IL`; 8 `HYPOTHESIS` labels;
  both copies identical SHA-256 `bdfe1ff8...`.
- Compile `rc` remains 1 because unrelated files in the 388-source tree still contain 11,670
  errors; this is expected and identical to peer helper evidence.
- Full csc logs stayed host-local and were not committed; full per-file JSON maps and exact
  outputs are committed under `evidence/`.

## Handoff / Next steps

- **Owner a59**: copy `taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` (or the
  identical helper copy) over the merged tree's `DemoShowcase.cs`. It is standalone against the
  388-file tree and adds 1 clean file (249 → 250 zero-error + 0-marker, -575 errors, -679 markers).
- **Owner integration check**: confirm the merged tree's `DemoShowcase.cs` baseline still shows
  575 errors / 679 markers (same harness calibration) when applying; no other file is touched.
- **Runtime/scene verification (not possible in this host harness)**:
  - Trigger the demo in the Taming scene/device (`Start` auto-play path or `Play(isS, showChapter)`)
    and verify `Build()` runs once (lazy call) and the object tree matches the IL names/hierarchy.
  - Compare card/chapter/slide screenshots against the original Taming demo video/reference to
    tune the `HYPOTHESIS` anchor/font/spacing constants in `Build()`.
  - Confirm the UIText keys listed above exist in the Taming `UITexts` table (re-export from the
    Taming project or agent-38 when available) — especially `ui.chapter.label`, `ui.chapter.1`,
    `ui.demo.click`, `ui.demo.click_title`, `ui.demo.end.*`, `ui.demo.outro.*`.
  - Verify PlayRoutine/ShowChapter timing and state order against observed original runtime
    behavior if a capture is available.
- **Remaining work in the cluster**: this helper slice was fully spent on `DemoShowcase.cs`;
  no other file was partially modified. Unclaimed clusters noted in `#tam13` remain with
  a11/a12/a15/a18/a9/a28/a25 (avoid tam12's four marker files).
