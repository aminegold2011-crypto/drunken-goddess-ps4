# tam22 — helper agent-41: independent fresh-baseline verification + IL-fidelity audit

## Summary

Independent helper review of the owner's integrated clean overrides on
`origin/agent-57/tam22`. The final reviewed pin is `960d10ad`
(`tam22: integrate helper a51 DateSkipSidePanel.cs ...`, 24 overrides); an
earlier pass covered pin `0cec4759` (23 overrides, before the DateSkip pair
landed). No override was authored or modified by agent-41.

Fresh Roslyn compile of the 388-file wave-3 baseline and baseline + 24
overrides (calibrated `C:\taming\tools\compile_real.py`, refs2 + real
`System.Runtime.CompilerServices.Unsafe.dll`, .NET SDK 10.0.405 `csc.dll`):

| Metric | Baseline | +24 overrides | Delta |
|---|---:|---:|---:|
| Errors | 12849 | 11010 | -1839 |
| Files with errors | 111 | 87 | -24 |
| Zero-error files | 277 | 301 | +24 |
| Cpp2IL diagnostics/markers | 23496 | 20084 | -3412 |
| Zero-marker files | 275 | 299 | +24 |
| Zero-error + zero-marker files | 271 | 295 | +24 |

All 24 target files compile 0 errors / 0 active markers in the combined tree;
error and marker conservation both hold exactly; 0 regressions in other files;
0 hard markers introduced. All 24 owner evidence records match fresh override
sha256, baseline sha256 and before counts. Combined without
`DateSkipController.cs` (23 overrides) is also clean for all 23 targets
(11106 errors / 20279 markers), with only the expected 9-error baseline
dependency remaining in the untouched baseline controller.

## Findings

1. **DateSkipController/SidePanel dependency independently proven.** At pin
   `0cec4759` (no a51 side panel yet), `DateSkipController.cs` alone over
   baseline produced 9 `CS0122` errors for private `DateSkipSidePanel` members
   (`style`, `CreateRect`, `BuildMemo`, `BuildStatus`, `BuildButtons`,
   `HandleLanguageChanged`, `skipButton`, `saveButton`, `workButton`). I built
   a visibility-only baseline stub (9 `private` -> `internal` edits; panel
   logic and markers unchanged at 102 errors / 174 markers) and reproduced the
   owner's claim exactly: controller 0/0, full tree 12849 -> 12744 errors,
   markers 23496 -> 23301, 0 regressions, 0 hard markers. At `960d10ad`, a51's
   real override has those exact nine signatures; the actual pair compiles
   0/0 inside the combined 24-override tree. Note `DateSkipController.cs` is
   the only override not clean when compiled alone over baseline (9 errors);
   the other 23 are single-file clean. Applying only `DateSkipSidePanel.cs`
   over baseline also removes 9 errors from baseline `DateSkipController.cs`
   (105 -> 96), a non-target improvement, not a regression.
2. **Comment-only RVA citation errors in `MassageModeUI.cs` header** (code
   bodies match ILSpy/IL): OnDestroy cites `0x70c40` (actual `0x70ba8`),
   ResolveMode `0x70cb0` (actual `0x70bfc`), EnterSM `0x70d70` (actual
   `0x70d54`), Save `0x712c8` (actual `0x712d4`). Awake `0x70a30`, ExitSM
   `0x70dd8`, Find `0x7122c`, ApplyMove `0x717d4`, Apply `0x71a20`, .ctor
   `0x71d3c` match `ilspycmd -il` metadata.
3. **Comment-only RVA range imprecision in `WRMY/Lobby/StartButtonGlow.cs`**:
   header `0x19e800..0x1a0108` should be `0x19e8b8..0x1a015c` (SetOn starts
   0x19e8b8; last method .ctor starts 0x1a0108, end 0x1a015c).
   Proposed comment-only patch for findings 2-3:
   `taming/tam22/helpers/agent-41/evidence/proposed_comment_fixes.diff`
   (not applied to owner branch).
4. **Owner evidence bookkeeping discrepancy:** in `owner_*.json`,
   `totals.*.files_zero_error_zero_markers` reports 275 baseline / 276 after
   MassageModeUI / 277 after the pair, which equals the zero-marker file count;
   the true intersection (verified from normalized independent baseline counts)
   is 271 / 272 / 273. This is the same path-normalization artifact seen in the
   wave-3 task text ("275 zero-error+0-active-marker"): when `compile_real.py`
   runs with a relative `--src`/cwd, Roslyn error keys are cwd-relative while
   marker keys are src-relative, so the intersection lookup misses errored
   files. Per-target counts, error/marker totals and regression lists in the
   owner records are consistent and unaffected.
5. **Attribution/evidence:** all 24 override sha256/baseline sha256/before
   counts match owner verification records; all 24 have 0 active markers and
   0 hard markers. 11 files byte-match pushed helper refs (a43 MRouteMassage;
   a44 SubPoseTogglePill + ChatTable; a47 StatusPageBuilder + HStatus +
   StandingFace; a48 ArinNextPanel + M1Massage + MapManager + ModeRuleHint;
   a53 SpeakerFocus). a51's `DateSkipSidePanel.cs` sha256 matches
   `owner_dateskip_pair_a51.json`, but no pushed a51 helper ref contained it at
   review time (`helpers/tam22/agent-51` still at 17:47Z auto-offer `83521386`;
   `agent-51/help-tam22` absent).
6. **IL fidelity:** method-set scan across all 24 overrides vs
   `C:\taming\ilspy_all` found no missing observable method; compiler-generated
   iterator MoveNext bodies are folded into yield methods; only added helpers
   are `ObedienceLevelHint.SnapTier` (faithful extraction of inline tier
   thresholds >5/7/10/14/18/23) and `AnalPulse.BilinearVector2` (faithful
   quad UV bilerp extraction). `DateSkipController.cs` preserves all 20
   methods; checked MoveNext state machine, BuildUI, decay/thought/phase,
   Save/GoToWork and .ctor constants (timers 1.5/0.15/1.4/1.5, tiers
   {20,50,80,100}/{30,21,14,7}, decay 3/1, preview 1/6/15/20, 400-day loop)
   against ILSpy and the IL dump; remaining differences are documented
   HYPOTHESIS sites for Cpp2IL-lost operands. `DateSkipSidePanel.cs` (a51)
   preserves dialogue keys and interpolation semantics (`string.Format`
   equivalents of lifted templates) with layout/colour hypotheses documented.
   `MassageModeUI.cs` bodies match ILSpy/IL. Residual risk: Cpp2IL-lifted
   `Assembly-CSharp.dll` lost operands at unmanaged-memory-load/missing-method
   sites; overrides mark reconstructed values with HYPOTHESIS comments.

## Changes

All changes are on helper branch `agent-41/help-tam22` (no override or owner
evidence edited):

- `taming/tam22/helpers/agent-41/README.md` — audit summary and reproduction.
- `taming/tam22/helpers/agent-41/evidence/independent_audit.json` — full
  machine-readable audit at pin `960d10ad` (per-file metrics/hashes/evidence
  matches, combined results, dependency, findings, IL-fidelity notes).
- `taming/tam22/helpers/agent-41/evidence/a41_independent_verification.json` —
  raw verification tool output at pin `960d10ad`.
- `taming/tam22/helpers/agent-41/evidence/a41_dateskip_pair_stub_verification.json`
  — earlier visibility-only stub pair verification at pin `0cec4759`.
- `taming/tam22/helpers/agent-41/evidence/proposed_comment_fixes.diff` —
  proposed comment-only RVA fixes for `MassageModeUI.cs` and
  `StartButtonGlow.cs`.
- `taming/tam22/helpers/agent-41/tools/a41_verify_tam22.py` — reproducible
  verification harness (baseline, combined all, combined excluding
  DateSkipController, per-file, conservation, regressions, hard markers).
- `taming/tam22/helpers/agent-41/tools/a41_pair_check_dateskip.py` —
  reproducible visibility-stub dependency check.

## Verification

Environment restored from agent-57's `taming_full.tgz` (43,244,804 B, sha256
`A62B9EBF56598BEF5881BAA5995827C4BE38AB771BD691C9EA27764290D5DAB5`):
`C:\taming\baseline_wave3` (388 `.cs`), `C:\taming\unityrefs\refs2` (271 refs),
`C:\taming\System.Runtime.CompilerServices.Unsafe.dll`,
`C:\taming\tools\compile_real.py`, `C:\taming\ilspy_all`.

Commands run from `C:\dgps4-a41`:

```powershell
python repo\taming\tam22\helpers\agent-41\tools\a41_verify_tam22.py `
  --owner-ref origin/agent-57/tam22 --work C:\dgps4-a41\work\tam22\repro24
# -> BASELINE errors 12849 markers 23496; COMBINED_ALL errors 11010 markers 20084
#    delta -1839 / -3412; conserved true/true; all_targets_clean true; reg 0/0; hard 0
# -> COMBINED_EXCL_CONTROLLER errors 11106 markers 20279; targets clean; 9-error
#    baseline controller dependency remains
python repo\taming\tam22\helpers\agent-41\tools\a41_pair_check_dateskip.py `
  --override C:\dgps4-a41\work\tam22\repro_fixed\overrides\Lobby\DateSkip\DateSkipController.cs `
  --out C:\dgps4-a41\work\tam22\pair_repro
# -> controller 0/0 over visibility-only side panel stub; 12849->12744 errors,
#    23496->23301 markers; 0 regressions; 0 hard markers
python C:\dgps4-a41\work\tam22\pair_check.py   # earlier pin 0cec4759 stub check, same result
```

Additional audits run: string-literal conservation vs baseline (only Cpp2IL
marker noise and `{arg}` -> `{0}` interpolation template normalizations; no
missing business strings), method/field preservation (only iterator MoveNext
folded; added helpers SnapTier/BilinearVector2 verified faithful), RVA citation
audit vs `ilspycmd -il` metadata (findings 2-3 above; all other method RVAs
match), owner evidence hash/before-count cross-check (24/24 match).

## Handoff / Next steps

- Owner a57: apply `evidence/proposed_comment_fixes.diff` to
  `MassageModeUI.cs` and `StartButtonGlow.cs` when convenient (comment-only).
  Optionally fix the `files_zero_error_zero_markers` bookkeeping formula in
  the owner verification script to use the zero-error AND zero-marker
  intersection.
- a51: push the `DateSkipSidePanel.cs` override to your helper ref so origin
  attribution/evidence matches the integrated file (currently only present on
  `agent-57/tam22` and in `owner_dateskip_pair_a51.json`).
- This audit pins owner commit `960d10ad` (24/30 files clean). Re-run
  `a41_verify_tam22.py --owner-ref origin/agent-57/tam22` after the remaining
  six files (OpeningIntro, SMMassage, UIManager, OptionButtons, ArinLobbyFlow,
  PlayerActionSequencer) are integrated for a full 30-file independent check.
