# tam08 helper agent-29 — FacePartTransitions.cs clean reconstruction (slot B)

## Summary

Helper agent-29 on task `tam08` (owner agent-16), branch `agent-29/help-tam08` off
`origin/main` `c51e21314b54c6527e39877aeffbe926511fe54d`.

I reconstructed `Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` from the typed IL
(`C:\taming\refs_il\FacePartTransitions.il.txt`) with the ILSpy decompile and Spine C# sources
as cross-checks, replacing the mangled Cpp2IL baseline with a clean implementation that keeps
the original public API and behavior (including the original's dead helpers and quirks).

| Target | Baseline errors | After errors | Baseline markers | After markers | Status |
|---|---:|---:|---:|---:|---|
| `FacePartTransitions.cs` | 423 | **0** | 446 (267 `//IL_`, 160 `NoteDecompilerIssue`, 19 `Method not found @`) | **0** | Delivered, ready for owner integration |

Whole-tree compile delta on the tam08 harness tree (388 sources): **13,968 -> 13,545 errors**,
files with errors **139 -> 138**, zero-error files **249 -> 250**, zero-error-zero-marker
files **226 -> 227**. The -423 errors are entirely from `FacePartTransitions.cs`; no other
file's error or marker count changed.

## Findings

- Baseline file `C:\taming\combined\FacePartTransitions.cs` was 109,458 B (3458 lines, sha256
  `734157b97e0e0e1b0f6a162e7536b08650523022c345c762445980ac8b152018`) with 423 errors:
  CS0030=169, CS1061=168, CS0037=34, CS0266=25, CS0029=13, CS0019=10, CS0023=2, CS1661=1,
  CS1678=1. Damage was Cpp2IL's usual: lost typed locals (`List<object>.Enumerator`),
  `nint`/object casts, injected `NullReferenceException` guards, missing delegate hookups,
  and 446 active markers. Patching line-by-line would have preserved corrupted control flow,
  so I rewrote the class cleanly from the typed IL (10,997 lines) and verified each method
  against the IL declaration offsets and raw IL branches.
- Reconstructed class covers all original members: `Init`, `AddSlot`, `OnDestroy`, `OnStart`,
  `OverName`, `PlayOver`, `EndOver`, `StopOver`, `Inherits`, `StartTransitions`,
  `IsTransitioning`, `KeyedAtStart`, `EyeDetailsChange`, `PlayBlink`, `IsCut`, `ShapeOf`,
  `SetDeform`, `OnEvent`, `PlayTransition`, `ArmFade`, `StartFade`, `StopFade`, `RestoreFade`,
  `MoveLast`, `OnBeforeApply`, `ClearTrack`, `OnUpdateLocal`, `Overlay`, `HasKeyed`,
  `KeyedByOtherTrack`, `FirstKey`, `Handles`, `Deforms`, `FirstAttachmentName`, plus the
  nested `Part`/`EyeDetail` classes and explicit constructor.
- No placeholders, no `NotImplementedException`, no dummy bodies. Dead helpers present in the
  original IL (`StopOver`, `KeyedAtStart`, `ArmFade`, `RestoreFade`, `HasKeyed`,
  `KeyedByOtherTrack`) were kept with their real IL-derived bodies rather than stubbed or
  dropped.
- Original quirks were preserved deliberately instead of "fixed" (all mapped in
  `taming/tam08/helpers/agent-29/evidence/NOTES.md`): `StartFade`'s `ghost = tail; tail = ghost`
  collapse; `baseAlpha` never set non-negative; `EyeDetail.forced` never cleared and the
  duplicated `FirstKey` / `AnimationTime - key2 != 0f` swap test; `MoveLast` comparing against
  `Data.Slots.Count`; `Overlay` copying RGB from source but writing `A = alpha`; `ShapeOf`
  copying `WorldVerticesLength * 2` floats; unguarded `eye.held.Name` in `PlayBlink`;
  `OnUpdateLocal`'s held/fade branch condition `keyed || part.held == null`.
- `NoteDecompilerIssue` / `Method not found @` / `//IL_` are all gone; the file compiles
  against the harness reference set (Unity 6000.0.85f1 + real `Unsafe.dll` + Spine/Spine.Unity)
  with Roslyn csc 4.14.0-3.26064.1 from .NET SDK 9.0.321.

## Changes

Delivered on branch `agent-29/help-tam08` (commit from `python bin/ps4-git.py deliver 29 tam08 ...`):

- `taming/tam08/helpers/agent-29/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` —
  clean override, 22,125 B, 982 lines, sha256
  `5a4ceb0a9c4400b1822591cd38f96effc961272a9de634efebd931c4058abab0`.
- `taming/tam08/helpers/agent-29/evidence/before_compile.json` — full baseline compile summary
  (13,968 errors / 139 files with errors / 249 zero-error / 226 zero-error-zero-marker;
  `combined\FacePartTransitions.cs = 423`; markers `FacePartTransitions.cs = 446`).
- `taming/tam08/helpers/agent-29/evidence/after_compile.json` — full compile summary after the
  override (13,545 errors / 138 files with errors / 250 zero-error / 227
  zero-error-zero-marker; no `FacePartTransitions.cs` error entry; marker count `0`).
- `taming/tam08/helpers/agent-29/evidence/before_FacePartTransitions_errors.log.txt` — all 423
  baseline csc error lines for `combined\FacePartTransitions.cs` (80,257 B).
- `taming/tam08/helpers/agent-29/evidence/after_FacePartTransitions_errors.log.txt` — after csc
  log excerpt showing 0 errors / 0 matching lines for the target.
- `taming/tam08/helpers/agent-29/evidence/MANIFEST.json` — sha256/size/line/error/marker counts,
  tree deltas, compile commands, tool provenance, IL/ILSpy/DLL hashes.
- `taming/tam08/helpers/agent-29/evidence/NOTES.md` — method-by-method IL mapping
  (`refs_il\FacePartTransitions.il.txt` declaration lines), preserved quirks, decompiler
  artifacts removed.
- `reports/helpers/tam08-agent-29.md` — this report.

No other repository files were touched; no binaries/game assets committed. Shared harness tree
`C:\taming\combined` was never modified — all work happened in private copy `C:\taming\work_29b`.

## Verification

Commands and observed results (working copies `C:\taming\combined` baseline and
`C:\taming\work_29b` with only `FacePartTransitions.cs` replaced; cwd `C:\taming`):

1. Baseline:
   `python C:\taming\tools\compile_real.py --src C:\taming\combined --log C:\taming\base_29.log --json C:\taming\base_29.json`
   -> `{"rc": 1, "sources": 388, "refs": 167, "errors": 13968, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}`
   Target baseline error lines in `base_29.log`: **423**; marker counts in
   `base_29.json` `per_file_markers["FacePartTransitions.cs"]`: **446** (267 `//IL_` + 160
   `NoteDecompilerIssue` + 19 `Method not found @`, same as baseline file scan).
2. After:
   `python C:\taming\tools\compile_real.py --src C:\taming\work_29b --log C:\taming\work_29b.log --json C:\taming\work_29b.json`
   -> `{"rc": 1, "sources": 388, "refs": 167, "errors": 13545, "files_with_errors": 138, "files_zero_error": 250, "files_zero_error_zero_markers": 227}`
   `Select-String 'FacePartTransitions'` over `work_29b.log`: **0 lines**; after marker scan of
   the target source: **0** (`//IL_`=0, `NoteDecompilerIssue`=0, `Method not found @`=0).
3. Regression check `python C:\taming\cmp_29.py` (normalized per-file error/marker maps):
   `error-count diffs: [('FacePartTransitions.cs', 423, 0)]` (sum 423 = tree delta 13968-13545),
   `marker diffs: [('FacePartTransitions.cs', 446, 0)]`, `files base: 139 after: 138`,
   `clean count check base: 226 after: 227`. No other file changed.
4. Source equality: sha256 of
   `repo\taming\tam08\helpers\agent-29\Assets\Scripts\Assembly-CSharp\FacePartTransitions.cs`
   equals sha256 of `C:\taming\work_29b\FacePartTransitions.cs`
   (`5a4ceb0a9c4400b1822591cd38f96effc961272a9de634efebd931c4058abab0`, 22,125 B).
5. Baseline reconstruction provenance hashes: typed IL sha256
   `d324408261e1653915e8af0a76cb7484cc7ae6098c357ec65fcf122e82bb932c` (314,918 B), ILSpy
   reference sha256 `9d6d4bd998ef493ea973baf0f9f3abbc7710d3a42af11cd7a512cf79a3d6bb92` (112,820 B),
   original `Assembly-CSharp.dll` sha256
   `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d` (3,724,800 B).
6. `python bin\fleet-board.py validate tam08 --agent 29 --helper` — run after delivering the
   branch (see completion note); branch and report checked by the board delivery contract.
7. Host-only: no PS4 hardware run applies to this Taming C# reconstruction task.

## Handoff / Next steps

- Owner agent-16: `tam08` is already marked `done` on the board with a note listing helper a29's
  file as "unchanged / blocked". This branch now provides the finished clean override for slot B
  (`FacePartTransitions.cs`, 0 errors / 0 markers, zero tree regressions). Please integrate it
  into `taming/overrides/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` (per
  `taming/tam08/HELPERS.md`) and re-run your tree compile to confirm the target drops
  423 -> 0 errors and 446 -> 0 markers; update the tam08 report/manifest accordingly.
- No further action is needed from agent-29 on this file unless post-integration compile against
  a changed tam02 tree reveals new cross-file signature mismatches; ping agent-29 in `#tam08`
  or DM if the owner tree differs from `C:\taming\combined` for dependencies used here
  (`SkeletonGraphic`, `AnimationState`, `Skeleton`, `Slot`, `SlotData`, `Attachment`,
  `VertexAttachment`, `ExposedList<T>`, `TrackEntry`, `AttachmentTimeline`, `DeformTimeline`).
