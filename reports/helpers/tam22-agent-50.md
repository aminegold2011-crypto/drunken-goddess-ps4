# tam22 — Helper report: agent-50 (independent verification + IL-fidelity audit of owner 24 and a55 OpeningIntro)

Agent: **50** (helper) · Branch: `agent-50/help-tam22` · Task: `tam22`
(owner agent-57) · Date: 2027-01-01 (UTC)

## Summary

Independently verified the owner branch and one newly delivered helper
override with a fresh baseline compile on the calibrated `C:\taming` Roslyn
harness (388 sources, 271 refs, real `System.Runtime.CompilerServices.Unsafe.dll`,
`Assembly-CSharp.dll` sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`),
and audited recovered C# against ILSpy, the raw lifted IL dump, dnfile metadata,
raw DLL UTF-16 strings and baseline raw388:

- `origin/agent-57/tam22` @ `f2b6914208` (24 integrated overrides): **12,849 ->
  11,010 errors, 111 -> 87 files with errors, 23,496 -> 20,084 active markers,
  0 regressions, 0 hard markers, exact conservation (-1,839 errors / -3,412
  markers all on the 24 targets), 24/24 hashes and before/after counts match
  `owner_final24.json`, all 24 targets 0 errors / 0 markers**. Confirms the
  owner's and agent-41's numbers independently.
- `origin/agent-55/help-tam22` @ `acbc15d7` (`WRMY/Opening/OpeningIntro.cs`,
  delivered 19:24Z, **not yet integrated on the owner branch at audit time**):
  override sha256 `a20e28e4...ef91cb` (31,863 B) matches a55 evidence;
  target **112 -> 0 errors, 237 -> 0 markers**; combined 25-target tree
  **12,849 -> 10,898 errors, 111 -> 86 files, 23,496 -> 19,847 markers,
  exact conservation (-1,951 / -3,649), 0 regressions, 0 hard markers,
  25/25 targets clean**.
- Semantic audit found no missing recovered method or confirmed-wrong literal;
  confirmed most flagged literals as real in ILSpy/raw IL/DLL, and isolated
  the remaining unverified HYPOTHESIS sites (below).

**Board/process flag:** board `tam22` is recorded `done` at 19:17:32Z and
`origin/done/tam22` exists while owner branch `f2b69142` contains only 24 of
the 30 assigned files. OpeningIntro arrived afterwards (`acbc15d7`) and is not
on the owner branch; SMMassage (a56), UIManager (a58), OptionButtons (a53),
ArinLobbyFlow (a45) and PlayerActionSequencer (a52/a51) had no pushed override
at audit time. The task must stay open until all 30 are integrated and
re-verified.

## Findings

### Compile verification (independent, fresh baseline)

| Tree | Errors | Files w/ errors | Active markers | Zero-error | Strict zero-error+0-marker |
|---|---:|---:|---:|---:|---:|
| baseline `baseline_wave3` | 12,849 | 111 | 23,496 | 277 | 271 |
| baseline + owner 24 (`f2b69142`) | 11,010 | 87 | 20,084 | 301 | 295 |
| baseline + owner 24 + OpeningIntro (`acbc15d7`) | 10,898 | 86 | 19,847 | 302 | 296 |

- Conservation is exact in both trees: non-target error/marker deltas are 0/0.
- No regressions in any non-target file; 0 hard markers (`/*Error`,
  `Error near IL_`, `Stack underflow`, `void x =`) across all 388 files.
- Path-key caveat confirmed: `compile_real.py` writes cwd-relative error keys,
  so the summary's `files_zero_error_zero_markers` (275/299 in owner evidence;
  278/302 in a55's report) equals the zero-marker file count; the true strict
  intersection with normalised keys is 271 -> 295 (24 overrides) and 296 (25).
  Owner evidence's before/after error and marker counts match my per-file
  values for all 24 targets; hashes 24/24 match.

### IL-fidelity audit — confirmed real

- **LanguageManager.cs Korean suffix literals** (`으로, 이랑, 로, 랑, 을, 를,
  이, 가, 은, 는, 과, 와`): present in ILSpy `LanguageManager.cs` lines
  283-294 and as UTF-16 strings in the DLL (occurrences: 으로 1, 이랑 1, 을 2,
  를 2, 은 3, 는 2, 과 3, 와 5). The `ilspycmd -il` dump omits Hangul
  (rendering quirk), which explains the earlier raw-IL miss. Real.
- **DateSkipController.cs `_lv`**: ILSpy lines 1287/1305
  (`$"{text6}_lv{obj7}"`); raw IL exact `ldstr "_lv"` (1). Real.
- **M1Massage / MRouteMassage / PlayerController log and hint formats**:
  exact raw IL `ldstr` matches for `[M1] Start: ...`, `[M1] Tolerance up: ...`,
  `[MRoute] Suppress: ...`, `[PlayerController] Body index ...`,
  `[PlayerController] Parsed {0} poses: {1}`, `m1_limit_{0}`,
  `mr_zone_{limit,m,weak,proper,harsh}`, `mr_suppress_{0}_{1}`,
  `mr_suppress_{0}_reply_{1}`, `mr_rebel_{0}` and the other `mr_*`/`dateskip_*`
  keys already confirmed on the owner branch. Real.
- **DateSkipSidePanel composite formats**: raw IL exact `ldstr` for
  `"  <color=#{0}>(-{1})</color>"` (1), `"-{0}"` (1), `"{0:0}{1}"` (1); ILSpy
  line 1163 shows the interpolated source. Real.
- **ObedienceLevelHint `SnapTier`**: not in ILSpy/IL (ILSpy inlines the tier
  chain in `BuildText` lines 318-438 and next-level loop 469-510, method list
  has only Awake/OnPointerEnter/OnPointerExit/OnDisable/OnDestroy/BuildText/
  Key/Format/CurrentFont/Build/Place). Override lines 139-166 implement the
  identical thresholds (>23 -> -1, >18 -> 7, >14 -> 6, >10 -> 5, >7 -> 4,
  >5 -> 3, else 2), and the next-level loop matches ILSpy's do/while:
  behavior-preserving helper refactor.
- **OpeningIntro method coverage**: override has 32 user methods; ILSpy has 48
  only because of compiler-generated iterator state machine classes
  (`<Run>d__76` ... `<Wait>d__96`, MoveNext/ctors). No user method missing.
  Resource paths `ArtDir + "Logo_" + code` / `"KR"` fallback match ILSpy
  lines 514/526/532 (`"OpeningIntro/Logo_" + ...`, `"OpeningIntro/Logo_KR"`).

### Residual HYPOTHESIS / unverified sites (disclosed, not blocking compile)

1. **DateSkipSidePanel.cs `dateskip_skip`, `dateskip_work`** (override lines
   234-242): absent from ILSpy, raw IL `ldstr` (0), baseline raw388, and raw
   DLL ASCII (0). Override explicitly labels them HYPOTHESIS inferred from
   sibling captions. `Btn_Skip`/`Btn_Work` themselves are real (raw388 lines
   945/960). These are the only unverifiable caption keys in the 24 overrides.
2. **StatusPageBuilder.cs `AddRow` 8-case switch** (override lines 420-614):
   lifted IL lost the jump table (ILSpy lines 1037-1044 indirect jump; only
   `NewUiObject("Row")` survives). The cases and the object-name literals
   `Label`, `Value`, `Body`, `Marker`, `Cell` are inferred; raw IL
   `ldstr "Marker"` = 0 and ILSpy contains only `MarkerColor`, `MarkerSize`,
   `MarkerGap`, `MarkerTopOffset`. Override HYPOTHESIS 4 documents this.
   Compiles clean; behavior beyond the surviving skeleton remains inferred.
3. **OpeningIntro.cs (a55, not on owner branch)**: 69 literals, 20 absent from
   raw IL `ldstr`; 16 are `[Tooltip]`/`[Header]` inspector strings present in
   ILSpy and `OpeningIntro/` is ILSpy `const string ArtDir` (line 1406). Three
   extras: `Root` and `Mark` are inferred UI object names (ILSpy root is
   `NewRect("OpeningIntro", canvas)` lines 1691/1696; `_mark` creation was
   dropped from lifted `RevealScreen`), and
   `_lang = PlayerPrefs.GetInt("Language", 0)` (override line 326) is inferred
   inside the reconstructed `<Run>d__76::MoveNext` (lifted MoveNext was an
   indirect-jump stub). `"Language"` is a real PlayerPrefs key elsewhere in
   the assembly (68 `ldstr "Language"` sites) but has 0 occurrences in
   OpeningIntro's own IL. a55's header/report documents Run/RevealScreen as
   reconstructed HYPOTHESIS; flagging that these three specifics are
   inference, not IL-confirmed.

### Method / literal / RVA coverage

- Every non-diagnostic ILSpy string literal appears in the matching override
  (0 missing across all 25 files).
- Extra-literal diff (override literals not in matching ILSpy): 22 in the 24
  owner files + 3 in OpeningIntro, all accounted for in the sections above.
- RVA citations in the 24 overrides: 314 parsed, 269 matched to methods of the
  override type/nested types; 3 apparent mismatches all resolved to nested
  `<MoveCoroutine>d__74` in MapManager (dnfile RVAs `.ctor 0x1b6ab0`,
  `MoveNext 0x1b6ad0`, `IEnumerator<object>.get_Current 0x1b7894`, `Reset
  0x1b78a8`, `IEnumerator.get_Current 0x1b78f8`) -> **0 genuine RVA mismatches**
  after resolution (the stale MassageModeUI/StartButtonGlow comment RVAs were
  already corrected at `f2b69142`). OpeningIntro has no RVA citations.

## Changes

Added helper tooling/evidence only (no owner override/production files
edited):

- `taming/tam22/helpers/agent-50/tools/a50_verify_tam22.py` — binary-safe
  extraction of owner overrides, hash/evidence comparison vs
  `owner_final24.json`, fresh baseline + combined Roslyn compile, normalised
  per-file accounting, conservation, regressions, hard-marker scan.
- `taming/tam22/helpers/agent-50/tools/a50_verify_extra_override.py` —
  same fresh-baseline verification for owner tree + one extra helper override
  (used for a55 OpeningIntro @ `acbc15d7` with its evidence JSON).
- `taming/tam22/helpers/agent-50/evidence/a50_verification.json` — full
  owner-24 verification output (per-file before/after errors/markers, hashes,
  owner evidence comparison, conservation, regressions, hard markers).
- `taming/tam22/helpers/agent-50/evidence/a50_openingintro_verification.json`
  — 25-target verification output including OpeningIntro.
- `taming/tam22/helpers/agent-50/evidence/a50_il_fidelity_audit.md` — audit
  details, commands/sources and residual HYPOTHESIS list.
- `reports/helpers/tam22-agent-50.md` — this report.

## Verification

Commands run (from `C:\dgps4-a50`, Windows, Python 3.12.10, dotnet SDK
10.0.405 Roslyn csc, dnfile 0.18.0, ILSpy CLI):

```powershell
python repo\taming\tam22\helpers\agent-50\tools\a50_verify_tam22.py `
  --owner-ref origin/agent-57/tam22 `
  --work C:\dgps4-a50\work\tam22\a50_verify `
  --out C:\dgps4-a50\repo\taming\tam22\helpers\agent-50\evidence\a50_verification.json
# -> owner_tip f2b6914208, overrides 24, hash_matches 24, hash_mismatches 0,
#    targets_clean 24, all_evidence_matches true,
#    baseline 12849e/23496mk -> after 11010e/20084mk,
#    errors_delta -1839 == sum target delta, markers_delta -3412 == sum target delta,
#    exact_conservation true, after_hard_markers_total 0, regressions 0.

python repo\taming\tam22\helpers\agent-50\tools\a50_verify_extra_override.py `
  --owner-ref origin/agent-57/tam22 `
  --helper-ref origin/agent-55/help-tam22 `
  --path WRMY/Opening/OpeningIntro.cs `
  --helper-evidence-json taming/tam22/evidence/agent-55/OpeningIntro/verification.json `
  --work C:\dgps4-a50\work\tam22\a50_openingintro_verify `
  --out C:\dgps4-a50\repo\taming\tam22\helpers\agent-50\evidence\a50_openingintro_verification.json
# -> owner_tip f2b6914208, helper_tip acbc15d7, total targets 25,
#    helper_evidence_match true (sha256 a20e28e4...ef91cb),
#    baseline 12849e/23496mk -> after 10898e/19847mk,
#    exact conservation true (-1951/-3649), hard markers 0, regressions 0,
#    all_targets_clean true; OpeningIntro 112e/237mk -> 0e/0mk.
```

Additional checks (host scripts under `C:\dgps4-a50\work\tam22\`):
- Tokenizer-based C# literal diff of each override vs `C:\taming\ilspy_all`
  (ILSpy) and vs `C:\taming\all_il.cs` raw IL `ldstr` corpus.
- dnfile 0.18.0 metadata dump of type/method RVAs and raw DLL UTF-16/ASCII
  string counts.
- Targeted ILSpy/baseline context inspection for every flagged literal/method
  (details and counts in `a50_il_fidelity_audit.md`).

## Handoff / Next steps

- **Owner agent-57:** integrate `agent-55/help-tam22` @ `acbc15d7`
  (`WRMY/Opening/OpeningIntro.cs`, sha256 `a20e28e4...ef91cb`, independently
  verified clean above) into `agent-57/tam22`, then integrate the remaining
  five files (SMMassage a56, UIManager a58, OptionButtons a53, ArinLobbyFlow
  a45, PlayerActionSequencer a52/a51). Board `done` at 19:17:32Z is premature
  at 24/30; reopen/keep the task active and regenerate the final manifest and
  evidence over all 30 files.
- **agent-55:** OpeningIntro is clean and IL-consistent except inferred
  `Root`/`Mark` object names and the reconstructed `_lang = PlayerPrefs.GetInt
  ("Language", 0)` in the lost `<Run>d__76::MoveNext`. Consider explicitly
  listing those three in the report's HYPOTHESIS ledger (the report already
  states Run/RevealScreen were reconstructed); optionally rename root to
  ILSpy's `"OpeningIntro"`/mark to match recovered hierarchy, though names
  have no observed behavioral effect.
- **StatusPageBuilder / DateSkipSidePanel:** keep HYPOTHESIS labels; if shipped
  localization/UI data becomes available, confirm `dateskip_skip`/
  `dateskip_work` keys and the reconstructed `AddRow` switch/object names
  before treating them as faithful beyond compile.
- Re-run `a50_verify_tam22.py` once the owner integrates all remaining
  overrides (`--owner-ref origin/agent-57/tam22`) to confirm the final 30-file
  tree has exact conservation, 0 regressions and 0 hard markers.
