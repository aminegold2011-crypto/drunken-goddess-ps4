# tam13 — helper agent-9: FacePartTransitions.cs clean reconstruction + ranking cross-check

## Summary

Reconstructed `Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` from the raw
Cpp2IL-decompiled source and delivered a clean override on branch
`agent-9/help-tam13`:

| Metric | Raw baseline | Override |
|---|---:|---:|
| Roslyn errors (full 388-source tree) | 423 (9 codes) | **0** |
| Active markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`) | 446 (267 / 160 / 19) | **0** |
| Bytes / lines | 109,458 / 3,458 | 29,683 / 1,282 |
| sha256 | `734157b9…b152018` | `ed6c926b…a30074cb` |

Full-tree compile (388 sources, 271 references) with the override copied into
`C:\taming\merged`: **12,214 → 11,791 errors (−423)**, total markers
**24,381 → 23,935 (−446)**, `files_with_errors` 118 → 117, `files_zero_error`
270 → 271, `files_zero_error_zero_markers` 249 → 250. **0 regressions** in any
other file and exact conservation: the only changed file is the target
(`FacePartTransitions.cs`). All 15 non-marker string literals from raw are
preserved verbatim; 0 new literals; all 33 raw class-level methods + ctor + nested
`_003CIsCut_003Eb__0` lambda are present (one added private helper `GetSlot(int)`).

Deliverables:
- `taming/overrides/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs`
- `taming/tam13/helpers/agent-9/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` (identical copy)
- `taming/tam13/helpers/agent-9/MANIFEST.json`
- `taming/tam13/helpers/agent-9/HYPOTHESES.md`
- `taming/tam13/helpers/agent-9/evidence/{compile_before_merged.json,compile_after_merged_after.json,verify.json}`
- `taming/tam13/helpers/agent-9/tools/{verify_reconstruction.py,compare_summary.py}`

## Findings

### Harness and baseline calibration
- Tree `C:\taming\merged` = `raw388` + tam02 overrides/wip_partial + tam09 (2) + tam10 (12) + tam11 (10).
- Compiler: `dotnet C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll` via a local copy of the owner's `compile_real.py` logic.
- References: `C:\taming\unityrefs\refs2` (271 refs including Spine and TextMeshPro) + `C:\taming\System.Runtime.CompilerServices.Unsafe.dll`.
- Baseline on agent-9 (271 refs): **12,214 errors / 118 files with errors / 270 zero-error / 249 zero-error+0-marker / 24,381 markers**.
  Owner a59 calibrated 12,245 errors on 167 refs; the 31-error gap is in 9 non-target files (different reference set) and does not touch acceptance: target baseline is the same **423 errors / 446 markers**, and the before→after delta is exact.
- Target baseline error codes: CS0030 169, CS1061 168, CS0037 34, CS0266 25, CS0029 13, CS0019 10, CS0023 2, CS1661 1, CS1678 1.
- Command before:
  `python compile_real.py --src C:\taming\merged --log C:\taming\logs\merged.log --json C:\taming\logs\merged.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll --csc "C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll"`
- Command after (copy override into `C:\taming\merged\FacePartTransitions.cs` first):
  same with `--log C:\taming\logs\merged_after.log --json C:\taming\logs\merged_after.json`.
- Compile result line after: `{"rc": 1, "sources": 388, "refs": 271, "errors": 11791, "files_with_errors": 117, "files_zero_error": 271, "files_zero_error_zero_markers": 250}` (rc 1 is expected: 117 other files still have errors).

### Raw reconstruction evidence
- Raw source: `C:\taming\work\raw_FacePartTransitions.cs` (109,458 B, 3,458 lines, sha256 `734157b97e0e0e1b0f6a162e7536b08650523022c345c762445980ac8b152018`), identical to `raw388` tam13 baseline.
- Recovered `Assembly-CSharp.dll` sha256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D` (3,724,800 B) was compiled from the damaged raw C#; both ILSpy 11.3 output (`C:\taming\ilspy11_FacePartTransitions.cs`) and the IL dump (`C:\taming\il\classes\FacePartTransitions.il.txt`) reproduce the same Cpp2IL damage, so they served as cross-checks, not a clean source.
- Raw damage classes repaired:
  - Lift IL2CPP lowercase fields to public Spine properties (`slots`, `drawOrder`, `data`, `slots`, `bones`, `timelines`, `animation`, `name`, `attachment` → `Slots`, `DrawOrder`, `Data`, `Slots`, `Bones`, `Timelines`, `Animation`, `Name`, `Attachment`, etc.).
  - Decode mis-typed `TrackEntry` field reads cast onto `EyeDetail`/`Part`: `previous/next/mixingFrom/Animation` on `EyeDetail` = `shown/real/slotIndex/forced`; on `Part` = `pendingFrom/pendingShape/fadePending`.
  - Inline the Cpp2IL expression-tree damage (`obj == null` placeholders, `(Attachment)0`, `(TrackEntry)1`, `(nfloat)0`).
  - Restore `unchecked`/`unsafe` byte-pointer code to ordinary managed code; no `unsafe`, no `Cpp2ILHelpers`.
- Method map: raw 34 class-level method declarations (including ctor; nested lambda `_003CIsCut_003Eb__0` and local functions preserved); override 35 = 34 + `GetSlot(int)` helper. Nested types `Part`, `EyeDetail`, `_003C003Ec__DisplayClass27_0` and constants `FirstTrack = 3`, `OverTrack = 2` preserved.
- Non-marker string literals (15/15 preserved): `[FacePartTransitions] Transition animation not found: `, `To`/`ToEye`, `New/`, `/WakeUp_Angry`, `_fadeOut`, `_fadeTail`, `Eye`/`Eyebrow`/`Mouth`, `"<empty>"`, `/To`/`_from`, `2-1/`, `_Asleep`, `2f/15f`, `0.15f`. The other 90 unique raw strings are decompiler marker text only.

### Inferred logic (HYPOTHESIS-labelled)

13 inline `HYPOTHESIS` markers in the override (line numbers) and a full ledger in
`taming/tam13/helpers/agent-9/HYPOTHESES.md`:

| Line | Member | Inference |
|---:|---|---|
| 105 | `OverName` | `over.Animation.Name`, null for missing/empty |
| 170 | `Init` | eye-detail slots = other slots sharing the eye slot's `BoneData` |
| 193 | `Init` | `EyeDetail.shown`/`real` seeded from slot attachment |
| 281 | `OnStart` | `cut` rule + `MixDuration = 2f/15f` for `2-1/` pairs |
| 392 | `StartTransitions` | fallback to `slot.Data.AttachmentName` when `FirstKey < 0` |
| 638 | `StartFade` | ghost/tail swap on already-running fade |
| 723 | `MoveLast` | `IndexOf(slot) < Data.Slots.Count` condition |
| 752 | `OnBeforeApply` | restore `EyeDetail.real`, clear `forced` |
| 778 | `OnBeforeApply` | restore `part.baseAlpha` and reset to `-1` |
| 891 | `OnUpdateLocal` | re-apply held part's own track entry (`MixBlend.Setup`, `alpha 1f`) |
| 925 | `OnUpdateLocal` | eye-detail `owned` test (key in `[0, 0.15f)` or at exact first key) |
| 946 | `OnUpdateLocal` | mismatch branch sets `real`/`forced`, forces `shown` |
| 1001 | `OnUpdateLocal` | `realDeform` cloned from slot deform before blending |

Additional unlabelled-inline inferences are itemised in `HYPOTHESES.md`: `ShapeOf`
empty-deform `new float[0]` branch; active-entry/inherits prelude; inlined
`KeyedByOtherTrack` scan replaced by the class's own method with the same order;
fade/tail formulas (`(1 - time/0.15) * alpha`, `-1f`, `Attachment = null`,
`Overlay` draw-order move) and the damaged tail-branch condition read as
`tailTime < 0`; `PlayTransition` still looks up/warns on base animation when the
slot attachment is null; defensive null guards; `FirstKey` cache returns `-1f` on
missing animation.

**Raw-fidelity note:** the raw `OnUpdateLocal` is ~1,218 damaged lines and the
override is ~251 lines; the control-flow order and constants were mapped from the
raw/IL (see next section) but a line-for-line decompiler equivalence is not
possible with the damaged artifact. `OnUpdateLocal` re-application and the
`EyeDetail` field roles are the least certain areas (medium confidence). Everything
here is compile-verified only — **not** Unity PlayMode or device runtime-verified.

### Ranking / method-count cross-check (owner request)
- Verified the owner's ranking numbers against the 271-ref compile: target
  `FacePartTransitions.cs` 423 errors / 446 markers matches `taming/tam13/evidence/ranking.json`
  order (DemoShowcase 575 > FacePartTransitions 423 > ChangingRoomManager 422 >
  CommandExecutor 408 …). Method count check: raw `FacePartTransitions` has 34
  class-level method declarations (33 methods + `.ctor`) — high but below the
  100+ method files; method count alone does not explain error rank; error rank is
  dominated by decompiler damage density in `OnUpdateLocal`, `StartFade`,
  `OnBeforeApply` and the IL2CPP field mis-typing.
- Reusable scripts: `taming/tam13/helpers/agent-9/tools/verify_reconstruction.py`
  (per-file before/after errors, markers, conservation, string-literal and method
  checks, emits `verify.json`) and `compare_summary.py` (full-tree file-level diff).

## Changes

Branch `agent-9/help-tam13` (based on `origin/main` `403e4dd3`):
- Added `taming/overrides/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs`
  (final override, 29,683 B, 1,282 lines, sha256
  `ed6c926b3ebf9187bc040155902ebe96a978b046f30338701ed2c2a6a30074cb`).
- Added `taming/tam13/helpers/agent-9/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs`
  (byte-identical copy for owner integration).
- Added `taming/tam13/helpers/agent-9/MANIFEST.json`,
  `HYPOTHESES.md`, `evidence/compile_before_merged.json`,
  `evidence/compile_after_merged_after.json`, `evidence/verify.json`, and
  `tools/{verify_reconstruction.py,compare_summary.py}`.
- Added `reports/helpers/tam13-agent-9.md` (this report).
- No other file touched; no tam12 files (`ActionEntryButton`, `ArinNextPanel`,
  `CommandExecutor`, `HStatusPage`) edited. No original binaries or raw game data
  committed.

## Verification

- `python taming/tam13/helpers/agent-9/tools/verify_reconstruction.py --before-json C:\taming\logs\merged.json --after-json C:\taming\logs\merged_after.json --before-log C:\taming\logs\merged.log --after-log C:\taming\logs\merged_after.log --raw C:\taming\work\raw_FacePartTransitions.cs --override C:\taming\work\FacePartTransitions.cs --out-dir taming/tam13/helpers/agent-9/evidence`
  → exit 0:
  - target 423 errors / 446 markers → 0 / 0;
  - full-tree 12,214 → 11,791 errors, 24,381 → 23,935 markers, 118 → 117 error files, 270 → 271 zero-error files, 249 → 250 zero-error+0-marker files;
  - `regressions: 0`; `improvements: [FacePartTransitions.cs 423→0, 446→0]`;
  - conservation errors `true`, conservation markers `true`.
- Raw marker breakdown: `//IL_` 267, `NoteDecompilerIssue` 160, `Method not found @` 19 = 446.
  Override marker breakdown: 0 / 0 / 0.
- Raw vs override SHA check: repo copy, helper copy and manifest all match
  `ed6c926b…a30074cb`; raw matches `734157b9…b152018`.
- String-literal check (`C:\taming\work\count_strings.py`): raw 105 unique
  literals (15 non-marker), missing in override: none, new literals: none.
- Repeated full-tree compile after final edits:
  `{"rc": 1, "sources": 388, "refs": 271, "errors": 11791, "files_with_errors": 117, "files_zero_error": 271, "files_zero_error_zero_markers": 250}` — stable across runs.

## Handoff / Next steps

- Owner a59 can copy `taming/tam13/helpers/agent-9/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs`
  (or cherry-pick `taming/overrides/.../FacePartTransitions.cs`) directly into the
  tam13 merged tree; expect −423 errors / −446 markers, 0 regressions.
- Later runtime/PlayMode check (not possible on this Windows RDP without Unity
  editor): exercise face transitions (`OnStart` cut/`MixDuration`,
  `StartFade` ghost/tail swap, `OnUpdateLocal` eye-detail `shown/real/forced`,
  `ShapeOf`/`realDeform` restore) and adjust the medium-confidence HYPOTHESIS
  items if device traces disagree.
- Optional follow-up on the 117 remaining error files: reuse
  `tools/verify_reconstruction.py` per-file; unchanged ranking from owner's JSON.
- No blockers; helper deliverable is complete and pushed on `agent-9/help-tam13`.
