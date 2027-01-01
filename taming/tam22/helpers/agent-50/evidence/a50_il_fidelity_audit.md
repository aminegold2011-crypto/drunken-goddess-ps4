# tam22 — agent-50 independent IL-fidelity audit

Date: 2027-01-01 (UTC) · Owner ref: `origin/agent-57/tam22` @ `f2b6914208`
(24 overrides) · Extra override: `origin/agent-55/help-tam22` @ `acbc15d7`
(`WRMY/Opening/OpeningIntro.cs`, not yet integrated on the owner branch).

Evidence sources (host-only, never committed):
`Assembly-CSharp.dll` sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`;
`C:\taming\ilspy_all\` (ILSpy decompile); `C:\taming\all_il.cs` (ilspycmd
`-il` dump, 27,212,713 B, 18,166 `ldstr` operands, 6,891 unique);
`C:\taming\baseline_wave3\` (raw388 wave-3 baseline); dnfile 0.18.0 metadata
reader; dnfile/raw-DLL checks of UTF-16 user strings.

## 1. Compile verification (independent fresh-baseline)

| Tree | Errors | Files with errors | Active markers | Zero-error | Strict zero-error+0-marker |
|---|---:|---:|---:|---:|---:|
| baseline (`baseline_wave3`, 388 sources, 271 refs) | 12,849 | 111 | 23,496 | 277 | 271 |
| baseline + owner 24 (`f2b69142`) | 11,010 | 87 | 20,084 | 301 | 295 |
| baseline + owner 24 + a55 OpeningIntro (`acbc15d7`) | 10,898 | 86 | 19,847 | 302 | 296 |

Exact conservation in both runs: owner 24 delta -1,839 errors / -3,412 markers
(all on the 24 targets; non-target delta 0/0); with OpeningIntro delta -1,951
errors / -3,649 markers (all on 25 targets; non-target delta 0/0); 0
regressions; 0 hard markers; 24/24 and 1/1 override SHA-256 hashes match the
helper/owner evidence JSONs; per-file before/after counts match
`owner_final24.json` for all 24 targets. Full JSON:
`a50_verification.json`, `a50_openingintro_verification.json`.

Path-key note: `compile_real.py` stores cwd-relative error keys, so the
compile summary's `files_zero_error_zero_markers` value (275 baseline / 299
after 24; 278/302 in a55's report) is actually the zero-marker count; the true
intersection (normalised keys) is 271 -> 295 (24) / 296 (25).

## 2. Confirmed literals / logic previously flagged

- **LanguageManager.cs Korean suffixes** (`으로, 이랑, 로, 랑, 을, 를, 이, 가,
  은, 는, 과, 와`): present in ILSpy `LanguageManager.cs` lines 283-294
  (`array[0..11]`) and as UTF-16 strings in the DLL (raw byte occurrences:
  으로 1, 이랑 1, 을 2, 를 2, 은 3, 는 2, 과 3, 와 5). The `ilspycmd -il` dump
  contains no Hangul (rendering quirk), so its absence there is not evidence
  against the literals. Confirmed real.
- **DateSkipController.cs `_lv`**: ILSpy lines 1287 and 1305
  (`$"{text6}_lv{obj7}"`, `$"{text6}_lv{arg}"`); raw IL has exact
  `ldstr "_lv"` (1). Confirmed real.
- **M1Massage / MRouteMassage / PlayerController format strings**: exact raw
  IL `ldstr` matches for `[M1] Start: pose {0}, tolerance Lv{1} (max Lv{2})`,
  `[M1] Tolerance up: pose {0} -> Lv{1}`, `[MRoute] Suppress: {0} -> limit
  {1:0.#}, M gauge {2:0.#}`, `[PlayerController] Body index {0} out of range
  ({1} groups)`, `[PlayerController] Parsed {0} poses: {1}`, `m1_limit_{0}`,
  `mr_zone_{limit,m,weak,proper,harsh}`, `mr_suppress_{0}_{1}`,
  `mr_suppress_{0}_reply_{1}`, `mr_rebel_{0}`.
- **DateSkipSidePanel composite strings**: raw IL exact `ldstr` for
  `"  <color=#{0}>(-{1})</color>"` (1), `"-{0}"` (1), `"{0:0}{1}"` (1); ILSpy
  line 1163 shows the interpolated equivalent. Confirmed real.
- **ObedienceLevelHint `SnapTier`**: not an IL/ILSpy method; ILSpy inlines the
  tier threshold chain inside `BuildText` (ILSpy lines 318-438 for the current
  tier and 469-510 for the next-level loop; ILSpy only has Awake,
  OnPointerEnter/Exit, OnDisable, OnDestroy, BuildText, Key, Format,
  CurrentFont, Build, Place). Override lines 139-166 (`SnapTier`) implement the
  identical mapping (>23 -> -1, >18 -> 7, >14 -> 6, >10 -> 5, >7 -> 4, >5 -> 3,
  else 2), and the override next-level loop matches ILSpy's do/while. This is
  a behavior-preserving helper refactor, not a missing IL method.

## 3. Residual HYPOTHESIS sites (cannot be confirmed from lifted artifacts)

- **DateSkipSidePanel.cs `dateskip_skip`, `dateskip_work`** (override lines
  234-242): absent from ILSpy, raw IL `ldstr` (0 hits), baseline raw388, and
  raw DLL ASCII (0); the override explicitly labels them HYPOTHESIS inferred
  from sibling captions. `Btn_Skip` / `Btn_Work` object names are real
  (baseline raw388 lines 945/960). These two caption keys are the only
  unverifiable strings in the 24 overrides.
- **StatusPageBuilder.cs `AddRow` switch body / UI object names** (override
  lines 420-614): lifted `AddRow` lost its jump table (ILSpy lines 1037-1044:
  `Indirect jump ... continue`; only `NewUiObject("Row")` survives). The
  override reconstructs 8 row styles; `Label`, `Value`, `Body`, `Marker`,
  `Cell` object-name literals are not present in IL/ILSpy/baseline (raw IL
  `ldstr "Marker"` = 0; ILSpy only has `MarkerColor`, `MarkerSize`,
  `MarkerGap`, `MarkerTopOffset` constants). Override header HYPOTHESIS 4
  documents the reconstruction. Compiles clean, but the switch behavior and
  names remain inferred, not IL-proven.
- **OpeningIntro.cs (a55, not yet on owner branch)**: 69 string literals; 20
  are absent from raw IL `ldstr`, of which 16 are inspector
  `[Tooltip]`/`[Header]` strings present in ILSpy and `OpeningIntro/` is an
  ILSpy `const string ArtDir` (line 1406, folded at call sites). Remaining 3
  extras: `Root`, `Mark`, `Language`:
  - `Root` / `Mark`: inferred UI object names. ILSpy creates the root as
    `NewRect("OpeningIntro", canvas)` (lines 1691/1696); `_mark` creation is
    dropped in the lifted `RevealScreen` MoveNext (ILSpy only uses `_mark`;
    PlayLogo creates `"Image"`). Cosmetic hierarchy names, not behavior.
  - `_lang = PlayerPrefs.GetInt("Language", 0)` (override line 326): inferred
    inside the reconstructed `<Run>d__76::MoveNext` (lifted MoveNext is an
    indirect-jump stub; override header HYPOTHESIS at lines 317-324). The key
    `"Language"` is real in the assembly (68 `ldstr "Language"` sites across
    LanguageSetting/LanguageManager/DataManager/etc.) but has 0 occurrences in
    OpeningIntro's own IL. Documented by a55 as reconstructed Run behavior
    (report lists `_lang = PlayerPrefs.GetInt("Language",0)` under Run), but
    not IL-confirmed for this class.
  - Resource paths are confirmed equivalent: override `ArtDir + "Logo_" + code`
    / `"KR"` fallback vs ILSpy lines 514/526/532
    (`"OpeningIntro/Logo_" + ...`, `"OpeningIntro/Logo_KR"`).
  - Method coverage: override has 32 user methods; ILSpy adds only compiler-
    generated iterator state machine classes/MoveNext/`.ctor` (16 extra
    methods); no user method from ILSpy is missing in the override.

## 4. Method / literal / RVA coverage across the 24 owner overrides

- ILSpy -> override literal diff: 0 missing non-diagnostic ILSpy string
  literals across all 24 files.
- Override -> ILSpy extra literal diff: 22 per-file extra literals, all
  accounted for above (`dateskip_skip`, `dateskip_work`, composite format
  strings confirmed in raw IL, one DateSkipSidePanel color format confirmed in
  raw IL, `StatusPageBuilder` inferred object names) plus 3 in OpeningIntro.
- RVA citations in override header comments of the 24 overrides: 314 parsed;
  269 matched to methods of the override type (or nested types); 3 apparent
  mismatches all resolved to the nested `<MoveCoroutine>d__74` compiler-
  generated type in `MapManager.cs` whose dnfile RVAs are exactly `.ctor
  0x1b6ab0`, `MoveNext 0x1b6ad0`, `IEnumerator<object>.get_Current 0x1b7894`,
  `IEnumerator.Reset 0x1b78a8`, `IEnumerator.get_Current 0x1b78f8` -> 0 genuine
  RVA mismatches. Remaining unmatched tokens are numeric immediates / non-RVA
  notes (`0x181007A10`, vector immediates `0xC4228000` etc.). OpeningIntro
  override has no RVA citations.
