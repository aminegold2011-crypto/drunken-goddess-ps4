# tam22 helper agent-41 — independent fresh-baseline verification + IL-fidelity audit

Scope: independent review of the owner's integrated clean overrides on
`origin/agent-57/tam22` at commit `960d10ad` (24 overrides). No override file is
authored or modified by agent-41; this helper contribution is verification
evidence, review findings, and a proposed comment-only patch for the owner.

## Result at owner pin 960d10ad (24 overrides)

Fresh baseline (`C:\taming\baseline_wave3`, 388 `.cs`, refs2 + real
`System.Runtime.CompilerServices.Unsafe.dll`, Roslyn `csc.dll` from .NET SDK
10.0.405), compiled independently with `C:\taming\tools\compile_real.py`:

| Metric | Baseline | Baseline + 24 overrides | Delta |
|---|---:|---:|---:|
| Errors | 12849 | 11010 | -1839 |
| Files with errors | 111 | 87 | -24 |
| Zero-error files | 277 | 301 | +24 |
| Cpp2IL diagnostics/markers | 23496 | 20084 | -3412 |
| Zero-marker files | 275 | 299 | +24 |
| Zero-error + zero-marker files | 271 | 295 | +24 |

- All 24 targets compile 0 errors / 0 active markers / 0 hard markers in the combined tree.
- Error and marker conservation both hold exactly against the sum of target baseline counts.
- 0 regressions in any other file; 0 hard markers introduced.

## DateSkipController / DateSkipSidePanel pair (a57 + a51)

- At the earlier pin `0cec4759` (23 overrides, no a51 side panel yet),
  `DateSkipController.cs` alone over baseline had 9 `CS0122` errors because it
  uses nine private `DateSkipSidePanel` members. A visibility-only baseline stub
  (9 `private` -> `internal` edits, side-panel logic and markers untouched)
  reproduced the owner's 12849 -> 12744 claim with controller 0/0 and 0
  regressions (`evidence/a41_dateskip_pair_stub_verification.json`).
- At the current pin `960d10ad`, a51's real `DateSkipSidePanel.cs` override
  (sha256 `7c117818...`) has landed and the actual pair compiles clean in the
  combined 24-override tree above. The nine member signatures match a51's
  announced contract exactly.
- `evidence/a41_independent_verification.json` contains the full 24-file
  result: combined all (`combined_all`) and combined without the controller
  (`combined_excluding_DateSkipController`).
- Single-file note: `DateSkipController.cs` remains the only override that does
  not compile alone over baseline (9 CS0122), because baseline's side panel
  still has private members; all other 23 overrides compile clean individually.
  Conversely, applying only `DateSkipSidePanel.cs` over baseline also removes 9
  errors from baseline `DateSkipController.cs` (105 -> 96) — a non-target
  improvement, not a regression.

## Findings (actionable)

1. Comment-only RVA citation errors in `MassageModeUI.cs` header:
   OnDestroy cites `0x70c40` (actual `0x70ba8`), ResolveMode `0x70cb0`
   (actual `0x70bfc`), EnterSM `0x70d70` (actual `0x70d54`), Save `0x712c8`
   (actual `0x712d4`). Awake, ExitSM, Find, ApplyMove, Apply and .ctor match
   `ilspycmd -il` metadata. Method bodies match ILSpy/IL. Proposed fix in
   `evidence/proposed_comment_fixes.diff`.
2. Comment-only RVA range imprecision in `WRMY/Lobby/StartButtonGlow.cs`
   header: `0x19e800..0x1a0108` should be `0x19e8b8..0x1a015c` (SetOn starts
   0x19e8b8; last method .ctor starts 0x1a0108, code size 84). Proposed fix in
   `evidence/proposed_comment_fixes.diff`.
3. Owner evidence bookkeeping metric: `files_zero_error_zero_markers` in
   owner_*.json reports 275 baseline / 276 after MassageModeUI / 277 after the
   pair, which equals the zero-marker file count; the true intersection is
   271 / 272 / 273. Per-target counts, error/marker totals and regression lists
   are consistent and unaffected.
4. Helper attribution: 11 of 24 override files byte-match pushed helper refs
   (a43 MRouteMassage; a44 SubPoseTogglePill + ChatTable; a47 StatusPageBuilder
   + HStatus + StandingFace; a48 ArinNextPanel + M1Massage + MapManager +
   ModeRuleHint; a53 SpeakerFocus). a51's `DateSkipSidePanel.cs` matches
   `owner_dateskip_pair_a51.json` sha256, but no pushed a51 helper ref contains
   it at review time (`helpers/tam22/agent-51` is still the 17:47Z auto-offer
   `83521386`; `agent-51/help-tam22` is absent).
5. Evidence-hash audit: all 24 override files match fresh sha256 in owner
   verification records; baseline sha256 and before error/marker counts match
   for all 24. All 24 overrides contain 0 active Cpp2IL markers and 0 hard
   markers.

## IL-fidelity spot checks

- Method-set scan across all 24 overrides vs `C:\taming\ilspy_all` decompilation: no
  missing observable method. Compiler-generated iterator `MoveNext` bodies are
  folded into `yield` methods; only added helpers are
  `ObedienceLevelHint.SnapTier` (tier thresholds >5/7/10/14/18/23 extracted from
  inline ILSpy logic) and `AnalPulse.BilinearVector2` (quad UV bilerp
  extracted from mesh loop), both faithful.
- `DateSkipController.cs`: all 20 methods preserved; MoveNext state machine,
  BuildUI, decay/thought/phase methods, Save/GoToWork and .ctor defaults match
  ILSpy and the IL dump. Constants checked: 1.5/0.15/1.4/1.5 timers, tier
  arrays {20,50,80,100}/{30,21,14,7}, decay 3/1, preview 1/6/15/20, 400-day
  loop. Remaining differences are documented HYPOTHESIS sites for Cpp2IL-lost
  operands and removal of lifted null-check throw artifacts (same NRE behavior
  on dereference). GetPhase/WeekChanged two lost `imul r8d` notes remain an
  explicit documented hypothesis.
- `DateSkipSidePanel.cs` (a51): 27 methods vs 31 ILSpy (4 compiler-generated
  folded); layout/colour hypotheses documented; dialogue keys and
  interpolation semantics (`string.Format` equivalents of lifted templates)
  preserved; clean compile verified above.
- `MassageModeUI.cs`: method bodies match ILSpy/IL; only the header RVAs above
  are stale.
- Residual risk: Cpp2IL-lifted `Assembly-CSharp.dll` lost operands at
  unmanaged-memory-load/missing-method sites; these are marked HYPOTHESIS in
  the overrides. No override adds placeholder/stub bodies beyond IL-supported
  iterator Reset() NotSupportedException.

## Files

- `evidence/independent_audit.json` — complete machine-readable audit at pin `960d10ad` (per-file, combined, dependency, findings).
- `evidence/a41_independent_verification.json` — raw output of `a41_verify_tam22.py` at pin `960d10ad`.
- `evidence/a41_dateskip_pair_stub_verification.json` — earlier visibility-only stub pair check at pin `0cec4759`.
- `evidence/proposed_comment_fixes.diff` — comment-only patch for `MassageModeUI.cs` and `StartButtonGlow.cs` (not applied to owner branch).
- `tools/a41_verify_tam22.py` — reproducible full-tree verification harness (baseline + combined all + excluding-controller + per-file, conservation, regressions, hard markers).
- `tools/a41_pair_check_dateskip.py` — reproducible DateSkipController + visibility-only baseline side-panel stub check.

## Reproduce

```powershell
# from C:\dgps4-a41 with C:\taming harness restored
python repo\taming\tam22\helpers\agent-41\tools\a41_verify_tam22.py `
  --owner-ref origin/agent-57/tam22 --work C:\dgps4-a41\work\tam22\repro24
# after the run extracts overrides into repro24\overrides:
python repo\taming\tam22\helpers\agent-41\tools\a41_pair_check_dateskip.py `
  --override C:\dgps4-a41\work\tam22\repro24\overrides\Lobby\DateSkip\DateSkipController.cs `
  --out C:\dgps4-a41\work\tam22\pair_repro
```
