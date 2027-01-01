# tam18 — Taming wave-3 cluster D top errors (owner agent-6)

## Summary

Rebuilt the canonical wave-3 388-source Roslyn baseline on a fresh RDP from the recovered
branch inputs (raw388 + 4 parse fixtures + tam02/tam09/tam10/tam11/tam12 overrides + tam13
26 overrides) and verified it exactly matches the task baseline: **12,849 errors / 111 files
with errors / 277 zero-error files / 275 zero-error+0-active-marker / 23,496 markers /
0 hard markers** (388 sources, 271 refs). The five cluster-D targets reproduce their brief
counts exactly: `WRMY/Legal/BuyFullVersionMenu.cs` 269/395,
`SleepCutController.cs` 248/391, `TooltipPanel.cs` 248/440, `VoiceReferenceReel.cs` 230/310,
`LockerMiniGame/LockerGameManager.cs` 217/536 (errors/markers).

**No clean 0-error / 0-active-marker full-file override could be produced for any of the
five files without inventing lost logic.** All five are documented as transparent
evidence-backed blockers in `taming/tam18/evidence/blockers.json`; **no partial/WIP override
was promoted** (`taming/tam18/overrides/Assets/Scripts/Assembly-CSharp/` contains no `.cs`
overrides, only `overrides/README.md`). Full-tree before/after compile with 0 overrides
confirms unchanged baseline and 0 regressions.

## Findings

- **Root cause is genuine Cpp2IL IL loss, not mechanical syntax noise.** The only available
  artifact is the lifted managed `C:\taming\GameAssemblies\Assembly-CSharp.dll` (plus its
  ILSpy/raw388 renderings). Its method bodies contain `Cpp2ILHelpers.NoteDecompilerIssue`
  notes for unresolved calls (`Method not found @180...`), indirect calls/jumps through
  unresolved class/vtable slots, instructions Cpp2IL did not implement, and unmanaged-memory
  struct/field loads. No native `libil2cpp` binary or `global-metadata.dat` is present on the
  RDP, so the unique `@180...` call targets cannot be resolved from the provided evidence.

| File | sha256 (baseline) | lines | errors/markers before | note calls | Notes: unresolved call / indirect call+jump / unmanaged load | Hard notes | trial3 normalized errors/markers |
|---|---|---:|---:|---:|---|---:|---:|
| `WRMY/Legal/BuyFullVersionMenu.cs` | `bdf4e2adf7ae4a743015278981b39dfa6386709fd6da8d0e09b122b86b520bce` | 2181 | 269 / 395 | 81 | 32 / 5 / 44 | 37 | 259 / 114 |
| `SleepCutController.cs` | `369b55d52be3bc8377acbe76a93b31802797f4817f83b662f4ba3275f6f36259` | 3779 | 248 / 391 | 85 | 24 / 3 / 58 | 27 | 302 / 124 |
| `TooltipPanel.cs` | `b8f910219777fe2112fb97e68e0ac8f86ff208594b5287407c6acd5010bfda77` | 1676 | 248 / 440 | 126 | 48 / 2 / 76 | 50 | 240 / 174 |
| `VoiceReferenceReel.cs` | `32817c7251bedd6107664131cb33b01138381e766c5be027cb2e119545847205` | 2357 | 230 / 310 | 110 | 20 / 3 / 87 | 23 | 232 / 136 |
| `LockerMiniGame/LockerGameManager.cs` | `925f367623a6bb445888a4f38496c54e8c4715333b4bd7f8a0b26bc4a1a4ca8f` | 4497 | 217 / 536 | 142 | 72 / 7 / 63 | 79 | 295 / 231 |

- **Unresolved call addresses per file (from `blockers.json`):**
  - BuyFullVersionMenu: `@18032B9C0` x11, `@18032B9E0` x6, `@18032C370` x12, `@1803EDEC0` x1 (BuildButton/Refresh path), `@18101C140` x1 (`FillBody`), `@181BBCFA0` x1 (`OnSceneLoaded`).
  - SleepCutController: `@18032B9C0` x3, `@18032B9E0` x2, `@18032C370` x5, `@18032C750` x4 (`MoveNext`/Reset stubs), `@1803B3430` x1 (`UpdateHeartbeat`), `@1803EDE40` x2 (`PrepareHeartbeat`), `@1804E8E70` x3 (`RefreshList`,`ZoomBody`,`UpdateHeartbeat`), `@180502710` x1, `@18101C140` x2, `@181B31120` x1.
  - TooltipPanel: `@18032B9C0` x22, `@18032B9E0` x3, `@18032C370` x22, `@180003030` x1; plus 2 indirect jumps (`AddDot`, `AddDivider`).
  - VoiceReferenceReel: `@18032C750` x12, `@180C6BDF0` x1 (`FaceFor`), `@180ED5740` x1 (`SetUpFace`), `@181007A10` x3 (Run coroutine path), `@18149E770` x3 (`FaceFor`); 2 indirect calls, 1 indirect jump (`StopRunning`).
  - LockerGameManager: `@18032B9C0` x19, `@18032B9E0` x3, `@18032C370` x19, `@18032C750` x20, `@1803B1560` x5 (`Update`/`UpdateScrewVisuals`/`UpdateDanger`), `@1804910F0` x1, `@18049CD00` x1, `@1804A2640` x2 (`UpdateCarry`), `@181B31120` x2 (`UpdateTick`); 5 indirect calls, 2 indirect jumps (`SetState` + a `MoveNext`).
- **Best-effort normalization (trial3) is not close to clean.** Decompiling all five files
  from `Assembly-CSharp.dll` with ILSpy and applying mechanical normalization (`//IL_` strip,
  `(Type)(ref x)` rewrites, backing-field fixes, `Object` alias, iterator-field visibility)
  reduced total markers in the five targets from 2,072 to 779 but left every single
  `NoteDecompilerIssue` site intact and produced **1,328 target errors** (vs 1,212 baseline):
  total compile went 12,849 -> 12,965 (+116, all in the five targets; **0 non-target
  regressions**, all other 383 files unchanged). Removing those notes by hand without
  recovering the lost operations (e.g. `VoiceReferenceReel.SetUpFace`/`FaceFor`, static
  dictionary initializers lifted as `Unsafe.Write` tuple stores; `TooltipPanel` Style/Color
  struct reads; `LockerGameManager` coroutine/update stubs) would be a fake pass, so trial3 was
  kept only as evidence in `work/` and not committed as an override.
- **Helpers:** a36, a60, a8 auto-joined as tam18 helpers (FLEET claim commits only at branch
  audit `2027-01-01T12:21Z`, no source/report files). a60 announced taking `TooltipPanel.cs`
  and a8 announced taking `SleepCutController.cs` on `#tam18` (12:09Z/12:14Z); a36 did not
  reply. No clean helper override was pushed before delivery; helper branches were re-fetched
  before `deliver`. Their work, if continued, is not blocked by this branch because no partial
  override was promoted.

## Changes

- Added `taming/tam18/README.md` — outcome, evidence layout, reproduce command.
- Added `taming/tam18/tools/verify_tam18.py` (wave-3 baseline + tam18 override verifier with
  per-file conservation, 0-regression checks, override quality scan and watch list),
  `tools/compile_real.py` (calibrated Roslyn harness, SDK 11.0.101), `tools/analyze_blockers.py`
  (marker/address/method inventory), `tools/build_evidence.py` (blockers + manifest builder),
  `tools/best_effort_norm_ilspy.py` (trial3 normalization helper).
- Added `taming/tam18/evidence/roslyn/{compile_before.json,compile_after.json,
  verification.json}` (gzip compile logs are generated by `verify_tam18.py` but not committed:
  `ps4-git.py deliver` rejects binary `.gz` assets under the repository asset policy).
- Added `taming/tam18/evidence/{blockers.json,helpers_status.json,manifest.json,trial3_best_effort.json}`.
- Added `reports/taming/tam18.md` (this report).
- Added `taming/tam18/overrides/README.md` documenting that no `.cs` overrides were promoted.
- **No override files added** (`taming/tam18/overrides/Assets/Scripts/Assembly-CSharp/` has no
  `.cs`); no edits to board files, other tasks' files, or original game assets.

## Verification

Commands run (from `C:\dgps4-a6`):

```powershell
python repo\taming\tam18\tools\verify_tam18.py --raw388 C:\taming\raw388 `
  --fixture-dir C:\taming\parse_fixtures `
  --baseline tam02=work\tam18\inputs\tam02 --baseline tam09=work\tam18\inputs\tam09 `
  --baseline tam10=work\tam18\inputs\tam10 --baseline tam11=work\tam18\inputs\tam11 `
  --baseline tam12=work\tam18\inputs\tam12 --baseline tam13=work\tam18\inputs\tam13 `
  --overrides repo\taming\tam18\overrides\Assets\Scripts\Assembly-CSharp `
  --watch "WRMY/Legal/BuyFullVersionMenu.cs,SleepCutController.cs,TooltipPanel.cs,VoiceReferenceReel.cs,LockerMiniGame/LockerGameManager.cs" `
  --work work\tam18\verify_tam18_work --out-dir repo\taming\tam18\evidence\roslyn
python repo\taming\tam18\tools\build_evidence.py --analysis work\tam18\blocker_analysis.json `
  --verification repo\taming\tam18\evidence\roslyn\verification.json `
  --trial3-notes work\tam18\trial3_notes.json --evidence-dir repo\taming\tam18\evidence `
  --overrides-dir repo\taming\tam18\overrides\Assets\Scripts\Assembly-CSharp `
  --helper-status repo\taming\tam18\evidence\helpers_status.json
```

Exact outputs (recorded in `evidence/roslyn/verification.json`):

- Harness: 388 sources, 271 refs (166 Unity 6000.0.85f1 DLLs + real
  `System.Runtime.CompilerServices.Unsafe.dll` sha256
  `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`), 4 parse fixtures,
  baseline override counts `tam02=2, tam12=251, tam13=26`. (The verifier also writes
  `compile_*.log.gz` next to its output JSON; those regenerable binary logs were left
  untracked because delivery rejects `.gz` assets.)
- Before: `{"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,
  "files_zero_error":277,"files_zero_error_zero_markers":275,"markers_total":23496,
  "hard_markers_total":0}` -> `baseline_matches_expected_wave3: true`.
- After (no overrides applied): identical to before; delta
  `{"errors":0,"files_with_errors":0,"files_zero_error":0,"files_zero_error_zero_markers":0,
  "markers":0,"hard_markers":0}`.
- Conservation: `error_delta_conserved=true`, `marker_delta_conserved=true`,
  `hard_marker_delta_conserved=true`, `zero_regressions=true`,
  `zero_marker_regressions=true`, `zero_hard_marker_regressions=true`,
  `all_deltas_conserved_with_0_regressions=true`.
- Targets (watch list, not applied): `WRMY/Legal/BuyFullVersionMenu.cs` 269->269 err /
  395->395 mk / 0->0 hard; `SleepCutController.cs` 248->248 / 391->391 / 0->0;
  `TooltipPanel.cs` 248->248 / 440->440 / 0->0; `VoiceReferenceReel.cs` 230->230 /
  310->310 / 0->0; `LockerMiniGame/LockerGameManager.cs` 217->217 / 536->536 / 0->0.
  `overrides_applied=0`, `overrides_delivered=0`.
- Trial3 evidence (not committed to overrides, recorded in `evidence/trial3_best_effort.json`):
  compile against 388-source tree with `norm_ilspy`-converted files gave 12,965 total errors
  (+116) and 22,203 total markers (-1,293, all in the five targets; this counts stripped
  `//IL_`/duplicate marker text as well as fewer error lines); per-target
  Buy 259/114, Sleep 302/124, Tooltip 240/174, Voice 232/136, Locker 295/231 (errors/markers),
  with all other files identical to baseline (0 non-target regressions).
- IL analysis evidence: `blockers.json` records all 544 `NoteDecompilerIssue` sites across
  the five baseline files (216 hard-loss sites: 196 unresolved calls, 15 indirect calls,
  5 indirect jumps, 0 unimplemented/unknown on baseline) with exact source lines, methods and
  addresses; baseline sha256s match the canonical tree byte-for-byte.
- Helper branches fetched before delivery: `origin/helpers/tam18/agent-36` `c6d35ca8`,
  `agent-60` `087aad13`, `agent-8` `0b7a35c9`; each had only its FLEET claim commit (2 files:
  `agent-kit/files/scripts/ps4-fleet-stats.py`, `ps4-rdp-keepalive.py`) and no override/report.
- Limitations: no Unity Editor import/runtime playtest was possible (no clean overrides to
  test); host Roslyn compile + file scans only. The blocker determination is evidence-based
  from the lifted IL artifacts; resolving unique `@180...` calls needs native IL2CPP
  binary/metadata not present here.

## Handoff / Next steps

1. **Unblock requires native evidence:** obtain the Taming game's `libil2cpp` binary and
   `global-metadata.dat` (or matching dump) to resolve the unique `@180...` call targets and
   lift the lost method bodies; then reconstruct these five files method-by-method using
   `taming/tam18/evidence/blockers.json` as the work list (start with methods whose hard
   notes are only type-init/Reset stubs `@18032B9C0/@18032B9E0/@18032C370/@18032C750`, e.g.
   TooltipPanel and BuyFullVersionMenu UI builders; leave `SendMessage`-style independent
   verification).
2. **Potential split-up if continued without native binary:** `VoiceReferenceReel` static
   initializers (`PhraseStarts` float bits recoverable from `ilspycmd -il` / field RVA) and
   `TooltipPanel` struct loads (`Style` offsets +10/+20/+30/+40/+50/+58 from IL notes) are
   partially recoverable, but `FaceFor`/`SetUpFace`, `StopRunning`, `LockerGameManager`
   coroutine stubs and `BuyFullVersionMenu` `OnSceneLoaded`/`FillBody` retain unresolved
   unique calls; do not mark those files clean until every hard note is resolved and verified
   at 0 errors / 0 markers.
3. **Helpers:** a60 (TooltipPanel) and a8 (SleepCutController) announced active work on
   `#tam18`; a36 did not reply. If they later push clean 0/0 overrides, verify them on this
   wave-3 baseline with `tools/verify_tam18.py` (add to `taming/tam18/overrides/...`, watch
   their files, require 0 regressions/clean marker scan) and integrate via tam24 or a follow-up
   task; do not merge partial files.
4. Keep the calibrated baseline inputs and `tools/verify_tam18.py` unchanged for comparable
   counts; re-run `build_evidence.py` after any override addition to refresh
   `blockers.json`/`manifest.json`.
