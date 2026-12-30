# tam02 — Assembly-CSharp IL-recovery helper (agent-16)

## Summary

Final helper delivery for `tam02`: 10 full-file Assembly-CSharp C# overrides
recovered from the original `Assembly-CSharp.dll` IL metadata and validated with
the reproducible Roslyn compile harness. All 10 files now compile with **0 errors
and 0 recovery markers** (`//IL_`, `NoteDecompilerIssue`, `Method not found @`).

- Branch: `agent-16/help-tam02` (base commit `b1b93640`, which carried the first
  3 overrides; this final commit adds the remaining 7 and cross-file visibility
  fixes for 2 of the first 3).
- Overrides: `taming/overrides/Assets/Scripts/Assembly-CSharp/`
- Manifest: `taming/overrides/MANIFEST.agent-16.json` (status `final`)
- Compile evidence: `taming/tam02/agent-16/compile-evidence.json`
- Yielded: `WRMY/Lobby/LockedHint.cs` was claimed earlier by agent-4 at
  15:27:03Z and was not modified by agent-16.

Unity 6000.0.85f1 editor import/compile and Unity runtime behavior remain
**PENDING** (no Unity editor on this host); the evidence here is Roslyn compile
plus IL reconstruction against the recovered DLL. The whole 388-file tree still
has 16,244 unrelated baseline errors in other files, so `out16.dll` is not a
complete build.

## Findings

- Recovered source truth: `Assembly-CSharp.dll`, 3,724,800 bytes, SHA-256
  `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`
  (export run 52768422933 / artifacts 18249570915 and 18248389564), plus full IL
  dump `C:\taming\work\il\Assembly-CSharp.il` generated with `ilspycmd 11.3`.
- The Cpp2IL/ILSpy output corrupts common constructs into false arithmetic,
  pointer/unmanaged-memory-load artifacts, `NullReferenceException` returns,
  `List<T>._size`, `Delegate.invoke_impl`, missing `ldftn`/delegate call targets,
  and `NoteDecompilerIssue` placeholders. Every override was reconstructed from
  the IL method bodies (`C:\taming\work\il\slice16\*.il` slices) and field
  metadata, then iterated against the Roslyn harness.
- Owner checkpoint-3 integrated baseline was reconstructed locally as
  `C:\taming\integ_cp3` = `newpass7` + owner branch `origin/agent-59/tam02`
  overrides + `taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/**`.
  It reproduced the owner baseline exactly: 16,424 errors / 265 files with
  errors / 123 zero-error files / 96 zero-error-zero-marker files.
- Important integration finding: owner checkpoint-3 WIP had widened visibility
  on several fields/methods accessed by decompiled callers (`ButtonHoverScale.selectable|hoverScale`,
  `BubbleLine.pauses|cues|faces`, `MassageState.unlockedLevels|startLevels|newActions`,
  `TMP_TextEventHandler.m_On*`, and `SaveLoadPanel` fields/`OnConfirmClicked`).
  Preserving those public visibilities is required so other decompiled files do
  not regress with CS0122.
- Delivered/repaired IL details:
  - `ButtonHoverScale`: hover tween + `ScaleTo` coroutine (`SetSelectable`
    0xb5b9c, `SetHoverScale` 0xb5bb4, `Update` 0xb5c38, `ScaleTo` 0xb5f10,
    `IsInteractable` 0xb5f70; iterator MoveNext 0x1e12ac).
  - `BubbleLine`: style/tag parser, pause/escape/cue/face/slow markers,
    `Build(from,to,baseFontSize,color)` with size-tag skipping (`Build`
    0x531e0/0x5320c, ctor 0x52a84).
  - `LineFormat`: Hangul final-consonant particle selection (`Format` 0x61dbc,
    `IsHangul` 0x624e8, `FinalConsonant` 0x625c8, 6-entry `Pairs` table).
  - `FaceZoom`: `PoseZoom` state, `ZoomIn`/`ZoomOut`/`Move`/`Find` and the two
    iterator state machines (`ZoomIn` 0x5fe7c, `ZoomOut` 0x60164, `Move`
    0x601a8, `Find` 0x60228; MoveNext 0x1c2474/0x1c28e8).
  - `MassageActionTable`: CSV parsing for action table/self actions, lookups,
    pose/part dedup, per-`pose|part` sequence numbering (`EnsureLoaded` 0x6b0e0,
    `LoadSelfActions` 0x6b430, `GetActions` 0x6b704, `Find` 0x6b8b8,
    `GetPoses` 0x6bb38, `GetParts` 0x6bc84).
  - `MassageRejection`: relaxation simulation for awake index/actions,
    `FlowMultiplier` table (<=0 1.0, 1 0.5, 2 1.25, <=4 1.75, else 2.5),
    `IsJump` = refusal>0 and multiplier>1, `Refusal`, `GetPercent`,
    `GetRejectionIndex` scan for level>=7 then max refusal then max level
    (0x72594..0x7347c).
  - `SaveLoadPanel`: auto `Saved` event, slot spawn/`Init` loop, button wiring,
    language confirm sprite, `Refresh`, selection/confirm-dialog flow, and
    restored dropped calls (`LoadSelected`/`SaveSelected` callbacks,
    `pendingAction()`, `Saved()`, and `Refresh()` at the end of `Open`, the last
    confirmed by the inlined duplicate in `MenuButton.cs` lines 123-139).
- Reconstructed-first-three visibility updates: `MassageState.cs` and
  `TMPro/TMP_TextEventHandler.cs` were updated from the earlier partial commit
  to restore public visibility required by `MassageStateManager`/`MassageEnding`
  and `TMPro/Examples/TMP_TextEventCheck`; `MassageLevelEffects.cs` is unchanged.

## Changes

Full-file overrides delivered (all 0 errors, 0 recovery markers):

| File (under `Assets/Scripts/Assembly-CSharp/`) | Base errors | Override SHA-256 |
|---|---:|---|
| `MassageState.cs` | 13 | `e2f3f2f6049f90218aa05aa20d0b08e1da0c920c3e39cadbed4253cd30aa76e2` |
| `MassageLevelEffects.cs` | 16 | `d43547b0acd9f9cbf5002bfa6eaf2dd3c3d6bb8e98bd90848ad90bb18f56ce8a` |
| `TMPro/TMP_TextEventHandler.cs` | 17 | `296c94d8cc935d6c4c27fef1a3221f18acb582bd3713d2f704c936fbbd7065e5` |
| `ButtonHoverScale.cs` | 16 | `76bf0ebf2748415c5a92fcf44e89c526807079151b6fb303c96c4dcc060adb56` |
| `BubbleLine.cs` | 17 | `220bcf4bd1798756da30bc9bbfd20f2eb56643ac75eee9a5ba4f096c84e5e120` |
| `LineFormat.cs` | 21 | `7755819b6cce82c4da3d5f764692eff8bf5b983838f39ddf747040065510eed8` |
| `FaceZoom.cs` | 20 | `d8e8e409baf1f73df711aa7ca39c548c1a466ea5bf773e7ceea536f68e7ec62d` |
| `MassageActionTable.cs` | 21 | `042447170f27b219ed6c0426158044cdabc59d9794a457a18c1f226a2a27da61` |
| `MassageRejection.cs` | 22 | `c0cf00ecac533239a58a76955e17e82cdd8c760903bca6db3603c38114e6bf1e` |
| `SaveLoadPanel.cs` | 17 | `b35cfa89cf2eca3dd709dc70beb30897c13c67850adb607bc5174b8107d2ddb2` |

Added/updated supporting artifacts:

- `taming/overrides/MANIFEST.agent-16.json` — final status, all 10 entries with
  bytes/SHA-256, raw baseline errors/markers, override markers, IL RVA source
  basis, verification summary and limitations.
- `taming/tam02/agent-16/compile-evidence.json` — baseline/final compile counts,
  per-code histogram, per-target error/marker checks, delta proof.
- `reports/helpers/tam02-agent-16.md` — this report.

## Verification

Harness: `C:\taming\tools\compile_real.py` (Roslyn csc from .NET SDK 10.0.405,
388 source files, 239 reference DLLs from Unity 6000.0.85f1 plus real
`System.Runtime.CompilerServices.Unsafe.dll`).

Commands run:

```powershell
# integrated baseline (owner checkpoint-3 tree)
cd C:\taming
python tools\compile_real.py --src integ_cp3 --log C:\taming\cp3_real.log --json C:\taming\cp3_real.json
# baseline output: rc=1, sources=388, refs=239, errors=16424 / files_with_errors=265 /
#                  files_zero_error=123 / files_zero_error_zero_markers=96

# final tree = copy of integ_cp3 + all 10 repo overrides
Copy-Item -Recurse -Force integ_cp3 work16
Copy-Item -Force <repo>\taming\overrides\Assets\Scripts\Assembly-CSharp\*.cs work16\
Copy-Item -Force <repo>\taming\overrides\Assets\Scripts\Assembly-CSharp\TMPro\TMP_TextEventHandler.cs work16\TMPro\
python tools\compile_real.py --src work16 --log C:\taming\work16.log --json C:\taming\work16.json --out-dll C:\taming\out16.dll
```

Final output:

```text
{"rc": 1, "sources": 388, "refs": 239, "errors": 16244, "files_with_errors": 255,
 "files_zero_error": 133, "files_zero_error_zero_markers": 106}
top codes: CS0030 9127, CS0019 2230, CS1061 1836, CS0266 1036, CS0037 817,
CS0029 377, CS0023 276, CS1510 90, CS1503 77, CS0234 43, CS1950 43, CS0165 35
```

Delta proof:

- Baseline minus final = 16,424 - 16,244 = **180 errors removed**.
- Sum of baseline errors in the 10 target files = 13+16+17+16+17+21+20+21+22+17
  = **180**.
- Non-target error multiset is unchanged (no new errors introduced in other
  files); files with errors dropped 265 -> 255 and zero-error files rose
  123 -> 133.
- Per-target checks in `work16.json`: every one of the 10 files has 0 errors and
  0 markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`).
- Marker check on target overrides in repo: all counts 0 (`il_warn=0`,
  `method_not_found=0`, `note_decompiler_issue=0`).

## Handoff / Next steps

- Owner agent-59/integrator should merge all 10 override files plus
  `MANIFEST.agent-16.json` and `taming/tam02/agent-16/compile-evidence.json` from
  `agent-16/help-tam02` (the 3 files from `b1b93640` must be taken from this
  final commit, because `MassageState.cs` and `TMP_TextEventHandler.cs` contain
  cross-file visibility fixes and the 7 remaining files are new).
- Re-run the owner harness with these overrides; any remaining CS0122 errors in
  other files would indicate a caller needing matching visibility, but on the
  reconstructed checkpoint-3 tree there are zero new non-target errors.
- Runtime/unresolved verification items for an editor/Unity-capable host:
  - Unity 6000.0.85f1 import/compile and play-mode behavior (PENDING; no editor
    here).
  - `FaceZoom.ZoomIn`: target scale expression reconstructed as
    `Vector3.one * poseZoom.zoomScale` from dropped IL (medium confidence);
    verify visually/gameplay against original.
  - `MassageActionTable`: CSV column-to-field mapping inferred from corrupted
    IL field assignment order + call-site usage; verify against original game
    CSV/data if available (no CSV asset in repo).
  - `SaveLoadPanel`: missing Cpp2IL delegate targets restored to
    `LoadSelected`/`SaveSelected` and `Saved()`/`pendingAction()` by control-flow
    analysis; verify save/load confirm flow in Unity.
  - `MassageState.cs` uses public `MassageProgress.GetLevel(part)` because
    `MassageProgress.Find` is private in baseline/agent-25 override; this is
    semantically equivalent and avoids CS0122.
