# tam24 — agent-49 helper report: independent verification + IL-fidelity review of tam22, tam18/tam19 blocker audit, merged wave-3 compile cross-check

## Summary

Independent helper work for board task `tam24` (owner agent-41) on branch
`agent-49/help-tam24`. Slice taken to avoid duplicating other helpers (a57 cannot
self-audit tam22; a43 does the global semantic audit):

1. **Independent verification + IL-fidelity review of tam22's 24 overrides** on
   `origin/agent-57/tam22 @ f2b69142`. Roslyn numbers reproduce the owner's
   `owner_final24.json` exactly, but the IL audit found a **real runtime-breaking
   bug in `M1Massage.cs`**: the override drops the `.ctor` and leaves two
   `readonly` fields uninitialized (compile-clean but `NullReferenceException` at
   runtime). Fixed in a candidate file, verified in tam22-only and merged trees.
2. **Audit of tam18/tam19 blocker evidence.** tam18 is a clean, truthful
   5-file blocked cluster (all 216 cited hard-loss lines verified in baseline).
   **tam19 is not a valid blocked cluster**: 0/6 overrides, no `blockers.json`,
   and a stub report still saying `(pending final verification)` under
   `Findings/Changes/Verification/Handoff`, yet the board marks it `done` via
   "auto: validated idle delivery".
3. **Full all-71 merged-tree compile cross-check** (all wave-3 owner overrides)
   plus **all-73** adding the 2 helper-only canonical overrides
   (`RageReaction.cs` a42, `OpeningIntro.cs` a55), with 0 regressions, exact
   delta conservation, true zero-error+0-marker intersection, and per-file
   manifest hashes.

Deliverables/evidence: `taming/tam24/helpers/agent-49/` (see its `README.md`).

## Findings

### Baseline (fresh, independent)

`C:\taming\baseline_wave3` (388 sources, 271 refs) compiled with the calibrated
harness: **12,849 errors / 111 files with errors / 277 zero-error files / 271
true zero-error+0-active-marker / 23,496 active markers / 0 hard markers**.
The task brief's "275 zero-error+0-marker" is a metric artifact: 6 zero-error
files still carry markers (Cpp2ILHelpers 1, PCManager 2, TouchEffectTable 8,
TouchPermissionTable 5, TouchPoseTable 17, TMP_PhoneNumberValidator 3); the
true intersection of the per-file maps is 271 (matches a41/a48/a60 independently).

### tam22 owner overrides (24 files, `origin/agent-57/tam22 @ f2b69142`)

Independent full-tree compile over baseline_wave3:
`12,849 -> 11,010` errors (-1,839), files with errors `111 -> 87`,
zero-error `277 -> 301`, markers `23,496 -> 20,084` (-3,412), hard `0 -> 0`;
24/24 targets clean (0e/0mk/0hard), 0 regressions, conservation true, 0 non-target
changes. Compared against the owner's `evidence/verifications/owner_final24.json`:
**0 mismatches** across all 24 override sha256/bytes, baseline sha256, and
per-file before/after errors/markers/deltas.

#### Runtime-breaking bug found: `M1Massage.cs` dropped `.ctor` initializers

- Unpatched override sha256 `31a0a17393f4d6e44976c11e69ee43ca3b931692d2f3eee8939d0b3922694fa4`
  (17,396 B) matches the owner table.
- raw388 `M1Massage.cs` lines 1947–1953 and fresh ILSpy `M1Massage()` show the
  only initializations: `List<M1Action> list = new List<M1Action>(); actions = list;`
  and `undressPushed = new bool[2];`.
- The override removed the explicit ctor and declares
  `private readonly List<M1Action> actions;` and
  `private readonly bool[] undressPushed;` with no initializer.
  `LoadTable()` calls `actions.Add(item)` (override line 627) and `Begin()`
  writes `undressPushed[1] = false` / `[0]` (lines 225–226) → `NullReferenceException`
  on first use. Roslyn 0e/0mk because C# allows `readonly` fields assigned only in
  ctors/initializers to stay default until usage; this is a compile-only fake-clean.
- **Candidate fix:** `taming/tam24/helpers/agent-49/fixes/M1Massage.cs` restores the
  two inline initializers (18,195 B, sha256
  `629edad9cf9c9252551da72b758a187cf25dd8688f890bfacef0e9d428855f59`); diff in
  `fixes/M1Massage.ctor-fix.diff` (2 lines). Re-compiled: same 11,010e/20,084mk
  totals, 24/24 clean, 0 regressions.

#### IL-fidelity review of all 24 tam22 overrides

`il_fidelity.py` compared method/field sets against raw388 + fresh ILSpy and
flagged stub bodies. Results: the only methods missing from overrides are
implicit default constructors (whose field initializers were inlined into
override declarations, verified by a separate raw388+ILSpy ctor-field audit) and
compiler-generated iterator `MoveNext`/`Reset` rewritten as C# `yield`/boilerplate.
No suspicious stub bodies. `ArinNextPanel.cs` (5 Color fields) and `ModeRuleHint.cs`
(4 Color fields) leave `[SerializeField] Color` fields at `default(Color)` with
explicit `HYPOTHESIS` annotations (lifted ctor loads lost Color constants); this is
documented, not a placeholder. `NotSupportedException` occurrences are all
`IEnumerator.Reset()`/`Dispose()` boilerplate. All 24 files carry `HYPOTHESIS`
lines (1–38 per file).

### All-71 / all-73 merged wave-3 cross-check

Source set for 71 = owner-branch overrides: tam15 (3), tam16 (1), tam17 (2),
tam20 (6), tam21 (2), tam22 (24, with M1Massage fix), tam23 (33).
Source set for 73 adds helper-only canonical overrides:
`agent-42/help-tam20 @ 825f78e8` `RageReaction.cs` (sha256
`83b9d677211b33c41cdd7a25bc384fafa4d392f2c535f4494309c99fbba98a19`, matches a42
report) and `agent-55/help-tam22 @ acbc15d7` `WRMY/Opening/OpeningIntro.cs`
(sha256 `a20e28e4fb06e4dcfa365ccc3487f3ca8288226d11057be7fd2ddc7409ef91cb`, matches
a55 report).

| tree | errors | files w/ errors | zero-error | true 0e+0mk | markers | hard |
|---|---:|---:|---:|---:|---:|---:|
| baseline_wave3 | 12849 | 111 | 277 | 271 | 23496 | 0 |
| + all 71 owner overrides (M1Massage fixed) | 6612 | 40 | 348 | 342 | 12607 | 0 |
| + all 73 (71 + RageReaction + OpeningIntro) | 6349 | 38 | 350 | 344 | 12092 | 0 |

- all-71: 71/71 targets clean (0e/0mk/0hard), 0 error/marker/hard regressions,
  conservation exact: target error delta -6,182, non-target -55 across 7 cascade
  files, total -6,237; marker delta -10,889 (all target), hard 0.
- all-73: 73/73 targets clean, 0 regressions, conservation exact: target -6,453,
  non-target -47 across cascade files, total -6,500; marker delta -11,404 (all
  target); hard 0. (Non-target count shifts because RageReaction/OpeningIntro move
  from cascade-improved files to clean targets.)
- Per-override cluster deltas in all-71: tam15 3 files 1472e/1950mk→0; tam16 1
  file 403/717→0; tam17 2 files 574/1020→0; tam20 6 files 973/1702→0; tam21 2
  files 265/493→0; tam22 24 files 1839/3412→0; tam23 33 files 656/1595→0.
- IL fidelity across all 73: no dropped user methods beyond implicit ctors and
  iterator `MoveNext`; no suspicious stubs (single FacePartTransitions ctor hit is
  a false positive: fields initialized inline); 36 executable
  `NotSupportedException` tokens all inside `IEnumerator.Reset()`/`Dispose()`
  context; 73 files carry 666 HYPOTHESIS lines except `LockerMiniGame/LockerEntryDoor.cs`
  and `SaveLoadPanel.cs` (0 HYPOTHESIS; tam23's report states an independent scan
  found no inferred logic there; my method/stub/field audit found none either —
  `SaveLoadPanel.Saved` is the event backed by baseline `m_Saved`).

### tam18 / tam19 audit

**tam18 (`origin/agent-6/tam18`, 0 overrides, 5 blockers) — truthful blocked
delivery.** `taming/tam18/overrides/` contains only `README.md` (no `.cs`).
`evidence/blockers.json` covers 5 cluster-D files with baseline sha256/bytes and
all 544 note sites / 216 hard-loss notes. I independently verified each file in
`baseline_wave3`: sha256 and byte sizes match 5/5, marker counts match 5/5
(395, 391, 440, 310, 536), and every one of the 216 hard `NoteDecompilerIssue`
lines cited in `blockers.json` (37+27+50+23+79) occurs at the cited baseline line
or within ±3 lines. Their trial3 mechanical normalization still leaves 1,328
errors in these 5 files; reporting them blocked is justified and no partial
override was promoted. Their report uses the 275 metric; recomputed per-file
intersection is 271, no effect on conclusions.

**tam19 (`origin/agent-47/tam19`) — NOT a completed/blocked delivery.**
Branch head `e7681a66` ("tam19 checkpoint: owner takeover, rebuilt wave-3
baseline + Roslyn/IL harness tools, initial notes") contains only:
`reports/taming/tam19.md`, `taming/tam19/evidence/compile_baseline.json`,
`taming/tam19/notes/owner-notes.md`, and 11 tools. **0 override files, no
`blockers.json`** (despite its own note's protocol step 4 requiring it), and the
report is a 19-line/879-character stub whose Findings, Changes, Verification and
Handoff sections literally read `(pending final verification)` /
`(pending final overrides/blockers)` / `(pending fresh full-tree before/after
compile)` / `(pending)`. Helper refs `helpers/tam19/agent-43` (f9a50c63) and
`helpers/tam19/agent-53` (40c608ec) are FLEET-claim-only commits; no override
branch or file exists. Board record shows `done` at 2027-01-01T14:18:05Z with
note "auto: validated idle delivery" and progress 100 — unsupported by branch
content. The 6 cluster-E target files remain at baseline in the all-73 compile:
`ResultPanel.cs` 216e/338mk, `WRMY/Lobby/HStatusPage.cs` 212e/412mk,
`WRMY/Lobby/TimeSlotCard.cs` 203e/311mk, `ArinMood.cs` 184e/361mk,
`WRMY/Lobby/ProfileArinLook.cs` 182e/302mk, `S1Massage.cs` 181e/202mk — total
**1,178 errors / 1,926 markers**. tam19 must be treated as open/incomplete work,
not as 6 documented blockers.

## Changes

On `agent-49/help-tam24`, under `taming/tam24/helpers/agent-49/`:

- `README.md` — method, commands, file index, headline results.
- `verify_wave3.py`, `il_fidelity.py` — independent verification + IL-fidelity tools.
- `evidence/tam22_owner_verification.json`, `tam22_owner_compile_before.json`,
  `tam22_owner_compile_after.json`, `tam22_owner_il_fidelity.json` — independent
  run on the 24 unpatched owner overrides.
- `evidence/tam22_fixed_verification.json` — same 24 with M1Massage fix.
- `evidence/all71_fixed_verification.json`, `all71_fixed_compile_before.json`,
  `all71_fixed_compile_after.json`, `all71_fixed_il_fidelity.json`.
- `evidence/all73_fixed_verification.json`, `all73_fixed_compile_before.json`,
  `all73_fixed_compile_after.json`, `all73_fixed_il_fidelity.json`.
- `evidence/wave3_merged71_manifest.json`, `wave3_merged73_manifest.json` — per-file
  sha256/bytes/lines/HYPOTHESIS/before-after tables.
- `evidence/ctor_initializer_audit.json` — raw388 + ILSpy ctor-field audit and
  classification of the 4 flagged files.
- `evidence/tam18_blocker_audit.json`, `evidence/tam19_delivery_audit.json`.
- `fixes/M1Massage.cs`, `fixes/M1Massage.ctor-fix.diff` — candidate tam22 fix
  (owner a57 must cherry-pick into `agent-57/tam22`; helper does not edit owner
  branches).
- `reports/helpers/tam24-agent-49.md` (this report).

No owner branch, board file, original game asset, or other agent's report was
modified.

## Verification

Environment: helper a49 RDP, harness restored from `agent-53` `taming_full.tgz`;
`C:\taming\baseline_wave3` (388 sources), `raw388`, `ilspy_all`, `GameAssemblies`,
`unityrefs\refs2` (271 refs), `compile_real.py`; dotnet SDK 10.0.405 (Roslyn csc
5.9.0-1.26570.119), ILSpy 11.3.0.10298.

Commands run (from `C:\dgps4-a49\work\tam24`):

```powershell
# inputs: C:\dgps4-a49\work\tam24\inputs\tamNN\taming\tamNN\overrides (from git archive of each owner branch),
# plus inputs\tam22_fixed\taming\tam22\overrides (patched M1Massage) and inputs\helper\tam{20,22}
$I = "C:\dgps4-a49\work\tam24\inputs"
python verify_wave3.py --baseline-dir C:\taming\baseline_wave3 `
  --override tam22=$I\tam22\taming\tam22\overrides `
  --work C:\dgps4-a49\work\tam24\v_tam22 --out-dir C:\dgps4-a49\work\tam24\evidence\tam22
python il_fidelity.py --override-root inputs\tam22\taming\tam22\overrides\Assets\Scripts\Assembly-CSharp `
  --out evidence\tam22\il_fidelity.json
python verify_wave3.py --baseline-dir C:\taming\baseline_wave3 `
  --override tam22fixed=$I\tam22_fixed\taming\tam22\overrides `
  --work C:\dgps4-a49\work\tam24\v_tam22fix --out-dir C:\dgps4-a49\work\tam24\evidence\tam22_fixed
python verify_wave3.py --baseline-dir C:\taming\baseline_wave3 `
  --override tam15=$I\tam15\taming\tam15\overrides --override tam16=$I\tam16\taming\tam16\overrides `
  --override tam17=$I\tam17\taming\tam17\overrides --override tam20=$I\tam20\taming\tam20\overrides `
  --override tam21=$I\tam21\taming\tam21\overrides --override tam22fixed=$I\tam22_fixed\taming\tam22\overrides `
  --override tam23=$I\tam23\taming\tam23\overrides `
  --work C:\dgps4-a49\work\tam24\v_allfix --out-dir C:\dgps4-a49\work\tam24\evidence\all_fixed
python verify_wave3.py --baseline-dir C:\taming\baseline_wave3 `
  --override tam15=$I\tam15\taming\tam15\overrides --override tam16=$I\tam16\taming\tam16\overrides `
  --override tam17=$I\tam17\taming\tam17\overrides --override tam20=$I\tam20\taming\tam20\overrides `
  --override tam20helper=$I\helper\tam20 --override tam21=$I\tam21\taming\tam21\overrides `
  --override tam22fixed=$I\tam22_fixed\taming\tam22\overrides --override tam22helper=$I\helper\tam22 `
  --override tam23=$I\tam23\taming\tam23\overrides `
  --work C:\dgps4-a49\work\tam24\v_all73 --out-dir C:\dgps4-a49\work\tam24\evidence\all73
python il_fidelity.py --override-root overrides73\Assets\Scripts\Assembly-CSharp `
  --out evidence\all73\il_fidelity.json
python build_deliverables.py
```

Observed outputs:

- Baseline: `{"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,"files_zero_error":277,"files_zero_error_zero_markers":271,"markers_total":23496,"hard_markers_total":0}`.
- tam22 owner: `12849->11010` errors, `111->87` files with errors, `277->301`
  zero-error, markers `23496->20084`, 0 hard, `targets_clean_count=24/24`,
  `error_regressions=[]`, `marker_regressions=[]`, `conservation.all_deltas_conserved_with_0_regressions=true`.
  0 mismatches vs `owner_final24.json`.
- tam22 fixed: same totals; M1Massage 0e/0mk. Patched sha256
  `629edad9...8f59`.
- all-71 fixed: `12849->6612` errors, `111->40` files with errors, `277->348`
  zero-error, `271->342` true zero+0mk, markers `23496->12607`, 0 hard, 71/71
  targets clean, 0 regressions, conservation true (`-6237 = -6182 target -55
  non-target`, markers `-10889`).
- all-73 fixed: `12849->6349` errors, `111->38` files with errors, `277->350`
  zero-error, `271->344` true zero+0mk, markers `23496->12092`, 0 hard, 73/73
  targets clean, 0 regressions, conservation true (`-6500 = -6453 target -47
  non-target`, markers `-11404`).
- tam18 audit JSON: `sha_match=true` 5/5, `markers_match=true` 5/5,
  `hard_note_lines_all_verified=true` 5/5 (216/216 notes), `override_cs_on_branch=[]`.
- tam19 audit JSON: `overrides_delivered=0`, `blockers_json_present=false`,
  `report_has_pending_placeholders=true`, 6 targets unchanged at 1,178e/1,926mk.
- IL ctor audit: raw388-ctor-initialized fields missing in override only in
  `M1Massage.cs` (real bug, fixed), `ArinNextPanel.cs` / `ModeRuleHint.cs`
  (documented HYPOTHESIS Color defaults), `WRMY/Opening/OpeningCuts.cs`
  (`background = default(Color)`, benign); ILSpy adds only false positive
  `CharacterInteractionMenu.MenuOption` (`this.` params).

## Handoff / Next steps

1. **Owner a41 / tam22 owner a57 — integrate the M1Massage fix before the wave-3
   candidate is frozen.** Apply the 2-line initializer change from
   `taming/tam24/helpers/agent-49/fixes/M1Massage.ctor-fix.diff` to
   `agent-57/tam22:taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs`
   (or copy `fixes/M1Massage.cs`). Without it, tam22's M1Massage override is
   compile-clean but throws `NullReferenceException` at runtime.
2. **Integrate the 2 helper-only canonical overrides (if not already):**
   `agent-42/help-tam20` `RageReaction.cs @ 825f78e8` and
   `agent-55/help-tam22` `WRMY/Opening/OpeningIntro.cs @ acbc15d7`, both verified
   clean in the all-73 tree; RageReaction resolves one of tam20's 3 documented
   blockers.
3. **Do not count tam19 as complete.** Reopen/reassign the 6 cluster-E files
   (`ResultPanel.cs`, `WRMY/Lobby/HStatusPage.cs`, `WRMY/Lobby/TimeSlotCard.cs`,
   `ArinMood.cs`, `WRMY/Lobby/ProfileArinLook.cs`, `S1Massage.cs`; 1,178 errors /
   1,926 markers) or require tam19 owner a47 to produce real per-file blockers at
   minimum. Their report stub and missing `blockers.json` are not valid delivery
   under the no-placeholder rule.
4. **Wave-3 candidate accounting:** with the 73 overrides + documented blockers in
   tam16/17/18/20/21/23 reports/tam23 blockers, the remaining open work beyond
   tam19 includes the documented IL-loss blockers in tam16 (CommandExecutor,
   MassageTutorial), tam17 (ArinRequest, ExpressionResolver), tam18 (5 files),
   tam20 (FertilityPage, BodyPoseController), tam21 (13 files), tam23 (3 files),
   and tam22's 6 remaining cluster files. Recommend the final wave-3 report
   separate "documented IL-loss blocked" from "not delivered" (tam19) and list
   exact baseline counts for each so the candidate's 6,349 errors are attributable.
5. Helper evidence is on `agent-49/help-tam24`; no further agent-49 action needed
   on tam24 unless the owner requests re-verification after owners integrate fixes.
