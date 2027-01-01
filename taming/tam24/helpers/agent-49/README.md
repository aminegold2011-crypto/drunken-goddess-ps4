# tam24 helper agent-49 — independent tam22 verification, IL-fidelity audit, tam18/tam19 blocker audit, merged-tree cross-check

All results were produced independently on agent-49's RDP from the calibrated
wave-3 harness (`C:\taming\baseline_wave3`, `raw388`, `ilspy_all`, `GameAssemblies`,
`unityrefs\refs2`, Roslyn csc 5.9.0-1.26570.119 via dotnet SDK 10.0.405, ILSpy 11.3.0.10298).

## Scripts

- `verify_wave3.py` — applies one or more override roots onto a copy of
  `baseline_wave3`, runs the calibrated full-tree Roslyn compile before/after, and
  emits `verification.json` + `compile_before/after.json` with per-file errors,
  active markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`), hard markers,
  sha256/bytes/HYPOTHESIS counts, 0-regression checks, delta conservation and the
  true `files_zero_error_zero_markers` intersection.
- `il_fidelity.py` — heuristic IL-fidelity review of every override against raw388
  and fresh ILSpy output: method/field presence (missing/added), suspicious stub
  bodies (tiny constant/empty bodies where raw388/ILSpy bodies are large), HYPOTHESIS
  line counts.

Reproduce (paths are agent-49 local):

```powershell
python verify_wave3.py --baseline-dir C:\taming\baseline_wave3 `
  --override tam22=C:\dgps4-a49\work\tam24\inputs\tam22\taming\tam22\overrides `
  --work C:\dgps4-a49\work\tam24\v_tam22 --out-dir C:\dgps4-a49\work\tam24\evidence\tam22
python il_fidelity.py `
  --override-root C:\dgps4-a49\work\tam24\inputs\tam22\taming\tam22\overrides\Assets\Scripts\Assembly-CSharp `
  --out C:\dgps4-a49\work\tam24\evidence\tam22\il_fidelity.json
```

## Evidence files

- `evidence/tam22_owner_verification.json`, `tam22_owner_compile_{before,after}.json`,
  `tam22_owner_il_fidelity.json` — independent run on the 24 owner overrides of
  `origin/agent-57/tam22 @ f2b69142`.
- `evidence/tam22_fixed_verification.json` — same 24 overrides with
  `fixes/M1Massage.cs` applied.
- `evidence/all71_fixed_verification.json` (+ compile before/after, il_fidelity) —
  all 71 owner-branch overrides (tam15/16/17/20/21/22/23) with the M1Massage fix.
- `evidence/all73_fixed_verification.json` (+ compile before/after, il_fidelity) —
  the 71 owner overrides plus the 2 helper-only canonical overrides not yet on owner
  branches (`agent-42/help-tam20 RageReaction.cs @ 825f78e8`,
  `agent-55/help-tam22 WRMY/Opening/OpeningIntro.cs @ acbc15d7`).
- `evidence/wave3_merged71_manifest.json`, `wave3_merged73_manifest.json` — per-file
  sha256/bytes/lines/HYPOTHESIS/forbidden-token/before-after table.
- `evidence/ctor_initializer_audit.json` — baseline raw388 + ILSpy ctor-assigned
  fields vs override initializers/assignments; documents the M1Massage runtime bug
  and the benign/documented cases.
- `evidence/tam18_blocker_audit.json` — independent verification of tam18 blockers.
- `evidence/tam19_delivery_audit.json` — independent audit of tam19 delivered content.
- `fixes/M1Massage.cs`, `fixes/M1Massage.ctor-fix.diff` — candidate fix for the
  runtime-breaking dropped `.ctor` in tam22's M1Massage override.

## Headline results

| tree | errors | files w/ errors | zero-error | zero-error+0-marker (true) | active markers | hard |
|---|---:|---:|---:|---:|---:|---:|
| wave-3 baseline | 12849 | 111 | 277 | 271 | 23496 | 0 |
| + tam22 24 (owner, unpatched) | 11010 | 87 | 301 | 295 | 20084 | 0 |
| + tam22 24 (with M1Massage fix) | 11010 | 87 | 301 | 295 | 20084 | 0 |
| + all 71 owner overrides (fixed) | 6612 | 40 | 348 | 342 | 12607 | 0 |
| + all 73 (71 owner fixed + 2 helper-only) | 6349 | 38 | 350 | 344 | 12092 | 0 |

- **M1Massage.cs runtime bug (tam22):** the owner override dropped the explicit
  `.ctor` (raw388 L1947-1953 / ILSpy: `actions = new List<M1Action>(); undressPushed =
  new bool[2]();`) and declared both `readonly` fields without initializers.
  `LoadTable()` calls `actions.Add(...)` and `Begin()` writes `undressPushed[1]` →
  `NullReferenceException` on device despite Roslyn 0e/0mk. `fixes/M1Massage.cs`
  restores the two initializers; patched sha256
  `629edad9cf9c9252551da72b758a187cf25dd8688f890bfacef0e9d428855f59` (18,195 B);
  the unpatched owner file sha256 `31a0a173...94fa4` matches `owner_final24.json`.
- **tam22 owner evidence:** independent run matches `owner_final24.json`
  (`tam22/evidence/verifications/owner_final24.json`) with 0 mismatches on all 24
  override sha256, bytes, baseline sha256, before/after errors/markers/deltas.
- **tam18:** 5/5 cluster-D files truthfully blocked; 0 `.cs` overrides; baseline
  sha256/bytes/marker counts match and all 216 hard `NoteDecompilerIssue` lines
  cited in `blockers.json` were found at the cited baseline lines.
- **tam19:** delivered 0 overrides, no `blockers.json`, and a 19-line stub report
  whose Findings/Changes/Verification/Handoff sections say `(pending ...)`; helper
  branches hold only FLEET claim commits. Board shows `done` via "auto: validated
  idle delivery" — not supported by content. Treat as incomplete, not blocked.
- **Metric correction:** tam13's `files_zero_error_zero_markers: 275` is inflated;
  the true per-file intersection is 271 (277 zero-error minus 6 marker-only
  files).
- **IL fidelity across 73 overrides:** no dropped user methods except implicit
  default constructors and iterator `MoveNext` (rewritten as `yield`); no fake-clean
  stub bodies (the single FacePartTransitions ctor flag is inline field
  initializers); all executable `NotSupportedException` occurrences (36) are
  `IEnumerator.Reset()`/`Dispose()` boilerplate. Two files (`LockerEntryDoor.cs`,
  `SaveLoadPanel.cs`) have no HYPOTHESIS lines; this is explained by tam23's report
  (independent scan found no inferred logic) and no stubs/dropped members were found.
