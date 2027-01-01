# tam22 — Helper report: agent-55 (`WRMY/Opening/OpeningIntro.cs` clean full-file override)

Agent: **55** (helper) · Branch: `agent-55/help-tam22` · Task: `tam22` (owner agent-57)
Base: `origin/main` `613896ee` · Date: 2027-01-01

## Summary

Delivered a clean, full-file override for `WRMY/Opening/OpeningIntro.cs`
(assigned by owner a57 at 18:34Z), reconstructed from the recovered
`Assembly-CSharp.dll` lifted IL, the ILSpy decompilation, and the raw stripped
source signatures/attributes:

| File | Bytes | Lines | SHA-256 | Errors before → after | Active markers before → after |
|---|---:|---:|---|---:|---:|
| `WRMY/Opening/OpeningIntro.cs` | 31,863 | 1,197 | `a20e28e4fb06e4dcfa365ccc3487f3ca8288226d11057be7fd2ddc7409ef91cb` | 112 → 0 | 237 → 0 |

Fresh full-tree 388-source Roslyn compile on the wave-3 merged baseline (271
references) went **12,849 → 12,737 errors (-112)**, files_with_errors **111 → 110**,
files_zero_error **277 → 278**, active markers **23,496 → 23,259 (-237)**, hard
markers **0 → 0**, with **0 regressions in any other file** and **24/24
conservation checks passing** (including a repeated after-tree compile that
produced byte-identical JSON tallies and the same 12,737 error lines). Per-code
error delta matches the baseline `OpeningIntro.cs` error histogram exactly.

The override is committed in identical canonical and helper-drop copies:
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs` (canonical)
- `taming/tam22/helpers/agent-55/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs` (helper drop)

Evidence:
- Canonical `taming/tam22/evidence/agent-55/OpeningIntro/`
- Mirrored under `taming/tam22/helpers/agent-55/evidence/OpeningIntro/`
- Files: `compile_before.json`, `compile_after.json`, `verification.json`,
  `manifest.json`, `compile_run.txt`, `baseline_OpeningIntro_errors.txt`
  (all 112 baseline compiler diagnostics), `il_methods_rva.json` (83 method
  RVAs parsed from the IL dump), `build_evidence.py` (reproducible builder).
- Helper notes: `taming/tam22/helpers/agent-55/README.md`.

## Findings

### Recovered IL source

- DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9` (host-only,
  not committed).
- Tools: `ilspycmd` 11.3.0.10298 (`C:\taming\ilspycmd`) →
  `ilspycmd -il -t WRMY.Opening.OpeningIntro C:\taming\GameAssemblies\Assembly-CSharp.dll`
  → `C:\dgps4-a55\work\tam22\il\OpeningIntro.il` (9,755 lines); ILSpy C# decompile
  `C:\taming\ilspy_all\WRMY.Opening\OpeningIntro.cs` (79,776 B); raw stripped
  baseline source `baseline_wave3/WRMY/Opening/OpeningIntro.cs` (77,724 B,
  SHA-256 prefix `7ec1c056b3b4ff4e`, 2,879 lines, 112 errors / 237 markers /
  8 compiler-generated nested iterator state machines).
- Method RVAs (83 methods incl. nested types/iterators) are recorded in
  `il_methods_rva.json`. Main method RVAs: `get_CharInterval` 0x149428,
  `TypeSound` 0x1494d8, `Play` 0x1498ec, `Run` 0x1499a4, `RevealScreen` 0x1499f4,
  `WaitForAdvance` 0x149a38, `ClearScreen` 0x149a7c, `PlayLogo` 0x149acc,
  `PlayVoiceLine` 0x149b10, `OnDialogueLine` 0x149b54, `PlayClearVoice` 0x149c64,
  `LoadLine` 0x149d14, `BuildScreen` 0x14a088, `ShowRow` 0x14ad40,
  `Relayout` 0x14af94, `PlaceMark` 0x14b18c, `Update` 0x14b370,
  `LineHeight` 0x14b610, `LoadScreens` 0x14b6f0, `Cell` 0x14bce8,
  `Pressed` 0x14bd84, `Clean` 0x14be00, `Wait` 0x14be88, `Fade` 0x14bec8,
  `SetAlpha` 0x14bf34, `PickFont` 0x14bf5c, `NewText` 0x14c0dc,
  `NewRect` 0x14c1f8, `NewImage` 0x14c490, `Stretch` 0x14c558, `.ctor` 0x14c5b0,
  `.cctor` 0x14c86c.

### Recovered logic (IL-confirmed)

- **Type surface**: `public class OpeningIntro : MonoBehaviour`; private nested
  `Segment{Text text; string full}`, `Row{RectTransform rect; CanvasGroup group;
  readonly List<Segment> segments; bool typed; float height; float targetY; bool
  placed}`, `ScreenDef{int id; bool fadeOut; readonly List<List<string>> rows}`;
  `CsvPath="Localization/OpeningIntro"`, `ArtDir="OpeningIntro/"`;
  `LangCodes={"JP","EN","KR","TC","SC"}`, `LogoCodes={"JP","EN","KR","TW","CN"}`.
- **Serialized fields/defaults** (all attributes, tooltips, headers and ranges
  reproduced from the raw metadata): `fontSize=40`, `rowGap=32`, `segmentGap=44`,
  `maxRowWidth=1700`, `charInterval=0.08`,
  `charIntervalByLanguage={0.08,0.035,0.08,0.08,0.08}`, `pauseTime=0.5`,
  `lineBreakPause=0.35`, `multiLineSpacing=1.4`, `typeVolume=0.6`,
  `typePitchJitter=0.06`, `typeMinGap=0.06`, `segmentFade=0.45`,
  `segmentDelay=0.6`, `rowDelay=0.1`, `clearFade=0.4`, `fadeGap=0.17`,
  `cutGap=0.07`, `startDelay=0.6`, `layoutSpeed=18`, `markSize=(85,53)`,
  `markY=-155`, `markMinGap=70`, `markDelay=0.1`, `markBlinkPeriod=0.4`,
  `logoDelay=0.2`, `logoFadeIn=1`, `logoHold=1.5`, `logoFadeOut=0.8`,
  `afterLogo=1`, `dreamyVoice=true`, `replayClearOnLine=-1`,
  `voiceFontSize=44`, `voiceDelay=0.4`, `voiceFallbackSeconds=3`,
  `voiceHold=0.4`, `voiceAfter=0.8`, `dreamVolume=0.45`, `dreamWaver=1`,
  `dreamWaverPeriod=1.4`, `dreamEndSeconds=1.6`, `dreamEndWaver=0.3`,
  `dreamCutoff=900`, `dreamReverb=true`, `dreamTextAlpha=0.75`,
  `dreamTextFadeIn=1`, `dreamTextFadeOut=1.2`, `dreamTextDrift=14`;
  private `_onDone`, `_voice`, `_font`, `_lang`, `_ui`, `_root`, `_mark`,
  `_rows`, `_typeSource`, `_lastTypeClip=-1`, `_typeLoaded=false`,
  `_lastTypeTime=-1`, `_lineHeight=-1`.
- **`CharInterval`**: per-language `charIntervalByLanguage[_lang]` when > 0,
  else `charInterval`.
- **`TypeSound`**: lazy `Resources.LoadAll<AudioClip>("OpeningTyping")` when
  `typeClips` empty; `typeMinGap-0.001` throttle on `Time.time - _lastTypeTime`;
  lazy `AudioSource` (`playOnAwake=false`, `spatialBlend=0`); random clip avoiding
  immediate repeat; pitch `1 + Random.Range(-typePitchJitter, typePitchJitter)`;
  volume `PlayerPrefs.GetFloat("SE",0.5) * typeVolume * typeClipVolumes[i]`
  (default 1); `PlayOneShot`.
- **`Play`**: store `_voice`; `NewRect("OpeningIntro", canvas)`,
  `SetAsLastSibling()`, `Stretch(_ui)`, store `_onDone`, `StartCoroutine(Run(canvas))`.
- **`Run`**: `PickFont(canvas)`, `_lang = PlayerPrefs.GetInt("Language",0)`,
  `_root = NewRect("Root", _ui)` + `Stretch`, `Wait(startDelay)`,
  `LoadScreens()`, per screen: `BuildScreen`, `RevealScreen`, `WaitForAdvance`,
  then `ClearScreen(clearFade)` + non-last `Wait(fadeGap)` for `fadeOut` screens,
  or `ClearScreen(0)` + non-last `Wait(cutGap)` for cuts; optional
  `Wait(logoDelay)`, `PlayLogo`, optional `Wait(afterLogo)`, `PlayVoiceLine`,
  `_onDone?.Invoke()`, `Destroy(_ui.gameObject)`.
- **`RevealScreen`**: lazily creates `_mark = NewImage("Mark", _root, markColor)`
  sized `markSize`, hides it; per row `ShowRow(r)`: typed rows reveal
  `Clean(seg.full)` char-by-char with `Wait(CharInterval)` (`lineBreakPause` on
  `'\n'`, `TypeSound()` per char, `Wait(pauseTime)` at end); multi-segment rows
  fade each segment alpha 0→1 over `segmentFade` via `SetAlpha`;
  `Wait(segmentDelay)` between segments; `Wait(rowDelay)` per row; `PlaceMark()`.
- **`WaitForAdvance`**: accumulates `t += Time.deltaTime`; shows `_mark` after
  `markDelay`; pulses `markColor.a * (0.5 + 0.5*sin(2π*(t-markDelay)/markBlinkPeriod))`
  (`Mathf.Sin` @1803B2F30); yields null until `Pressed()` (mouse0 / Space /
  Return / KeypadEnter).
- **`ClearScreen(fade)`**: linear row CanvasGroup alpha 1→0 over `fade` seconds
  when `fade > 0`; destroys row GameObjects and clears `_rows`.
- **`PlayLogo`**: `NewRect("Logo", _ui)`+`Stretch`; CanvasGroup alpha 0;
  `NewImage("White", panel, Color.white)`+`Stretch`; loads `Logo_` sprite by
  `LogoCodes[_lang]`, then `LangCodes[_lang]`, then `KR`; `NewImage("Image",
  panel, Color.white)` + `SetNativeSize`; `Fade 0→1` (`logoFadeIn`),
  `WaitForSeconds(logoHold)`, `Fade 1→0` (`logoFadeOut`), destroy panel.
- **`PlayVoiceLine`**: key `"voice_dream"`/`"voice"`, `LoadLine`; early break when
  neither text nor `arinVoice`; `Wait(voiceDelay)`; `NewRect("VoiceLine", _ui)` +
  `Stretch`; CanvasGroup alpha 0; `NewText` with `voiceFontSize`, Wrap,
  `sizeDelta=(maxRowWidth, 0)`, `Clean(text)`; dreamy vs clear alpha/fade/drift
  values; length `(arinVoice ? arinVoice.length : voiceFallbackSeconds) +
  voiceHold`, total `length + fadeOut`; when `arinVoice && _voice`: optional
  `AudioLowPassFilter(dreamCutoff)` + optional `AudioReverbFilter(Hallway)`,
  `Stop()`, `clip = arinVoice`, volume `baseVolume * (dreamy ? dreamVolume : 1)`,
  `Play()`; loop ramps group alpha, drifts `anchoredPosition.y = progress*drift`,
  and for dreamy modulates volume with
  `(1 - (sin(2π t/dreamWaverPeriod)*0.5+0.5) * Lerp(dreamWaver, dreamEndWaver,
  Clamp01((t-(arinVoice.length-dreamEndSeconds))/0.3))) * dreamVolume * baseVolume`;
  after loop stops if `clip == arinVoice`, restores `baseVolume`, destroys
  filters/rect, `Wait(voiceAfter)`.
- **`OnDialogueLine` / `PlayClearVoice`**: one-shot clear voice replay through a
  new `AudioSource` at `_voice.volume` when `arinVoice && _voice`
  (`OnDialogueLine` also requires dreamy, `replayClearOnLine >= 0` and matching
  `lineNumber`).
- **`LoadLine` / `LoadScreens`**: `Resources.Load<TextAsset>("Localization/OpeningIntro")`
  + `LanguageManager.ParseCsv`; case-sensitive header column lookups
  (`LangCodes[_lang]`, `EN`, `KR`, `Out`); language→EN→KR cell fallback;
  `"\\n"`→newline; `LoadScreens` groups rows into screens by `id = int(row[1])`,
  marks `fadeOut` for `Out == "fade"` (ordinal ignore case), and groups rows by
  the prefix before `_` (same prefix continues the current row).
- **`BuildScreen`**: multi-cell rows create Overflow texts, measure
  `preferredWidth`, lay out centered at `-rowWidth*0.5` with `sizeDelta=(width+4,
  lineHeight)`/`anchoredPosition=(cursor,0)`, advance by `segmentGap+width`,
  uniform-scale to `maxRowWidth/rowWidth` when too wide; single-cell rows use
  Wrap, `lineSpacing=multiLineSpacing` for multi-line, measure at
  `(maxRowWidth,0)`, set `row.height=max(preferredHeight,LineHeight())`, final
  `sizeDelta=(maxRowWidth,row.height)`, start hidden.
- **Layout/Update**: `ShowRow`/`Relayout` center rows using
  `total=sum(height+gap)` and `targetY=y-height/2`; `PlaceMark` uses
  `max(minBottom-markMinGap, markY)` at x=0; `Update` eases
  `k=Clamp01(1-Exp(-layoutSpeed*deltaTime))` and `Lerp(y,targetY,k)`;
  `LineHeight` caches `max(preferredHeight, fontSize*1.2)` from a temporary
  `"Ag"` text and destroys it.
- **Helpers**: `Cell`, `Pressed`, `Clean` (strips `#`), `Wait`, `Fade`,
  `SetAlpha`, `PickFont` (`LanguageManager.GetCurrentFont()` → child Text font →
  fallback `LegacyRuntime.ttf`), `NewText`, `NewRect`, `NewImage`, `Stretch`.

### HYPOTHESIS / IL-loss sites (23 inline HYPOTHESIS lines in the override)

All 8 compiler-generated nested iterator state machines (`<Run>d__76`,
`<RevealScreen>d__77`, `<WaitForAdvance>d__78`, `<ClearScreen>d__79`,
`<PlayLogo>d__80`, `<PlayVoiceLine>d__81`, `<Wait>d__96`, `<Fade>d__97`) were
rewritten as normal C# iterator methods (compiler regenerates the state
machines; nested types are only referenced internally) and the fake
`NullReferenceException`/`IndexOutOfRangeException` thunks were removed in favour
of ordinary guards. Specific inferred sites, all labelled `HYPOTHESIS` inline:

1. **`<Run>d__76.MoveNext`** — lifted body is an "Indirect jump" stub (101 B,
   state dispatch 0..11); body reconstructed from preserved state-machine fields
   `<screens>5__2/<i>5__3/<screen>5__4/<last>5__5` and sibling helpers.
2. **`<RevealScreen>d__77.MoveNext`** — lifted body is a stub ("Jump target not
   found in method: 0x1804C9992"); reconstructed from fields
   `<r>5__2/<row>5__3/<seg>5__4/<shown>5__5/<i>5__6/<t>5__7`. `_mark` is never
   assigned in any intact IL method (only read), so its lazy creation is placed
   here.
3. **Lost call `@1804BEF00`** (4 sites: `Play` after `SetAsLastSibling`,
   `PlayLogo` panel and white overlay, `PlayVoiceLine` rect) → `Stretch(rt)`.
4. **`PlayLogo` NewImage colors** (raw default `Color`) → `Color.white`.
5. **`WaitForAdvance`** — lost `Mathf.Sin` @1803B2F30 and lost Color local →
   sine pulse on `markColor.a`.
6. **`PlayVoiceLine`** — `sizeDelta=(maxRowWidth,0)`, drift
   `(0, progress*dreamTextDrift)`, lost call `@181B31120` → `_voice.clip =
   arinVoice`.
7. **`TypeSound`** — sign-bit xor operand `[181F44D70]` → `-typePitchJitter`.
8. **`Update`** — lost `Mathf.Exp` @1803B3430 and `Vector2.Lerp` → exponential
   ease to `targetY`.
9. **`BuildScreen`** — lost `Vector2` operands (sizeDelta/anchoredPosition),
   sign of centered cursor, uniform-scale fit, omitted marker `@18049CD00`.
10. **`ShowRow`** — lift overwrites accumulator with `0f+height+gap`; restored
    accumulation to match `Relayout(partial)`.
11. **`PlaceMark`** — x operand lost as 0; y from preserved `max`/ternary.
12. **`LineHeight`** — `preferredHeight` stored but unread in lift → `Max(...)`.
13. **`LoadLine` / `LoadScreens`** — out-of-range `_lang` guarded instead of
    fake exception thunks.
14. **`textColor` / `markColor` initializers** — lost unmanaged loads
    (`[181F44CC0]`, `[181F45390]`) → default `Color` (serialized scene values
    override at runtime anyway).
15. **`PickFont` fallback** — lost resource name → `LegacyRuntime.ttf`.

## Changes

- Added `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs`
  (31,863 B, 1,197 lines, SHA-256 `a20e28e4...ef91cb`).
- Added identical helper copy under
  `taming/tam22/helpers/agent-55/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs`.
- Added evidence under `taming/tam22/evidence/agent-55/OpeningIntro/` (mirrored
  under `taming/tam22/helpers/agent-55/evidence/OpeningIntro/`):
  `compile_before.json`, `compile_after.json`, `verification.json`,
  `manifest.json`, `compile_run.txt`, `baseline_OpeningIntro_errors.txt`,
  `il_methods_rva.json`, `build_evidence.py`.
- Added helper notes `taming/tam22/helpers/agent-55/README.md` and this report
  `reports/helpers/tam22-agent-55.md`.
- No other source files, board files, or other agents' work were modified.

## Verification

Harness: `C:\taming\tools\compile_real.py` calling
`C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll` against
`C:\taming\unityrefs\refs2` (270 Unity 6000.0.85f1 DLLs) + real
`C:\taming\System.Runtime.CompilerServices.Unsafe.dll` (271 references),
target library, latest langversion, deterministic, optimize-, with tam13 warning
suppressions.

Trees:
- Baseline `C:\taming\baseline_wave3`: wave-3 merged 388-source baseline
  (`raw388` + parse fixtures + tam02/09/10/11/12/13 overrides).
- After `C:\taming\tree_a55`: copy of `baseline_wave3` with only
  `WRMY/Opening/OpeningIntro.cs` replaced by the override. Full recursive
  SHA-256 comparison confirms all other 387 `.cs` files are byte-identical and
  the differing-file set is exactly `["WRMY/Opening/OpeningIntro.cs"]`.

Commands (run from `C:\taming`):
```powershell
python C:\taming\tools\compile_real.py --src baseline_wave3 --log C:\dgps4-a55\work\tam22\ev\base.log --json C:\dgps4-a55\work\tam22\ev\base.json
python C:\taming\tools\compile_real.py --src tree_a55 --log C:\dgps4-a55\work\tam22\ev\after.log --json C:\dgps4-a55\work\tam22\ev\after.json
python C:\taming\tools\compile_real.py --src tree_a55 --log C:\dgps4-a55\work\tam22\ev\after_rerun.log --json C:\dgps4-a55\work\tam22\ev\after_rerun.json
```
Then `build_evidence.py` was run against those JSON/logs, both trees, the
override and `il_method_map.json` to produce the committed evidence.

Results:

| Metric | Before | After | Delta |
|---|---:|---:|---:|
| Roslyn errors (388 sources) | 12,849 | 12,737 | -112 |
| files_with_errors | 111 | 110 | -1 |
| files_zero_error | 277 | 278 | +1 |
| zero-error+0-marker (strict normalized) | 271 | 272 | +1 |
| active markers (3 kinds) | 23,496 | 23,259 | -237 |
| hard markers | 0 | 0 | 0 |
| target errors | 112 | 0 | -112 |
| target active markers | 237 | 0 | -237 |
| target hard markers | 0 | 0 | 0 |

- Baseline `OpeningIntro.cs` error codes fixed (matches per-code delta exactly):
  `CS0019=6, CS0023=1, CS0030=70, CS0104=1, CS0117=7, CS0122=9, CS0165=1,
  CS0191=1, CS0266=4, CS1061=11, CS1510=1` (112 total; all 112 raw diagnostics
  are in `baseline_OpeningIntro_errors.txt`).
- Zero regressions in per-file errors or markers across all 388 files; no other
  file's zero-status changed; per-code delta is exactly the negative of the
  baseline target histogram.
- Parse-error diagnostics (CS1002/CS1003/CS1010/CS1012/CS1022/CS1026/CS1031/
  CS1513/CS1519/CS1520/CS1525/CS8025): 0 before, 0 after.
- Determinism: after vs after-rerun JSON is exactly equal, normalized error maps
  equal, marker maps/per-code/summary equal, error-line multiset equal (12,737
  lines each, csc only emits them in a different order).
- Marker scan of override: 0 active markers (`//IL_`, `NoteDecompilerIssue`,
  `Method not found @`), 0 hard markers (`/*Error`, `Error near IL_`, `Stack
  underflow`, `void x =`), 23 `HYPOTHESIS` lines; 0 target log diagnostics.
- Conservation checks: **24/24 ok** (`verification.json` →
  `conservation.all_ok = true`).
- Zero-error+0-marker count reconciliation: strict normalized maps give
  **271 → 272**; the fresh raw `compile_real.py` scalar reads 275 → 276 because
  csc keys for errors carry the `baseline_wave3\`/`tree_a55\` prefix when run with
  relative `--src`, so 4 baseline error files with zero markers are miscounted;
  the owner ledger baseline is also 275 → 276. Same reconciliation noted by
  agents a47/a48; the +1 clean file is `OpeningIntro.cs`.

## Handoff / Next steps

- Owner a57 can independently re-run `verify_override.py --name
  agent55_openingintro --override
  WRMY/Opening/OpeningIntro.cs=<repo>/taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs`;
  expected target 112 → 0 errors and 237 → 0 markers, tree totals 12,849 →
  12,737 errors, 0 regressions.
- Scope limit (honest): this helper verified Roslyn compilation, marker
  cleanliness, per-file conservation and exact IL correspondence for the intact
  methods. No Unity Editor play-mode/scene run was performed here, so the
  HYPOTHESIS items above (notably the two lost `MoveNext` bodies `<Run>d__76` and
  `<RevealScreen>d__77`, vector operands in `BuildScreen`/`PlayVoiceLine`, the
  `ShowRow` accumulator, `LineHeight` and the `Color` defaults) should be
  validated visually/behaviourally when the assembled Taming project is run in
  Unity. `OpeningIntro.cs` otherwise compiles cleanly with real recovered
  logic/assets references only (no placeholders, no Cpp2IL markers, no fake
  exception returns).
- No follow-up changes are needed in other files; the override is full-file and
  self-contained.
