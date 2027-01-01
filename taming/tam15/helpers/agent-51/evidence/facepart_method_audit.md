# FacePartTransitions.cs — independent IL audit (tam15 helper agent-51)

## Verdict

- **Compile/markers: PASS (clean full-file override).** On the canonical wave-3 baseline (388 sources, 271 refs, 12,849 errors / 111 files with errors / 23,496 markers / 275 zero-error+0-marker), the delivered `FacePartTransitions.cs` compiles to **0 errors / 0 active markers** (423→0 errors, 446→0 markers). Full-tree totals: 12,426 errors / 110 files with errors / 278 zero-error / 276 zero-error+0-marker; per-file conservation is exact on `FacePartTransitions.cs` only, with **0 regressions** in the other 387 files.

- **IL fidelity: PARTIAL / HYPOTHESIS-LABELLED.** All 41 IL methods of the class are accounted for (35 class methods incl. property getter and constructor, 4 nested/display-class constructors, 2 lambdas); no invented helper methods. 168 decompiler note sites remain in the recovered IL (139 unmanaged memory loads, 19 unresolved calls, 8 non-empty-stack warnings, 2 not-implemented markers). Where the IL is lost/mangled the reconstruction is labelled `HYPOTHESIS` in the source (15 labels) and itemised below; 10 `IL-confirmed` labels record the places where the IL was checked directly.

## Compile evidence

- Compiler: dotnet SDK 10.0.405 Roslyn csc.dll (sha256 74086c14eeabdd5d9ab7e071c39b2a83ce05e8d232a1aab95009ab56f50412cf)
- References: 271 DLLs; real `System.Runtime.CompilerServices.Unsafe.dll` sha256 `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`
- Baseline: errors 12849, files_with_errors 111, zero_error 277, zero+0mk 275, markers 23496, target 423 errors / 446 markers
- After: errors 12426, files_with_errors 110, zero_error 278, zero+0mk 276, markers 23050, target 0 errors / 0 markers
- Delta: errors -423, markers -446, target errors -423, target markers -446
- Override: `taming/tam15/helpers/agent-51/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs`, 28396 B, 1051 lines, sha256 `24050e04f5e875a18c0b74347dab07f2ebd9519e77afa5b8262b66666cb26dee`
- Marker scan: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0; `HYPOTHESIS:` labels 15; `IL-confirmed` labels 10
- Raw388 baseline: 3457 lines, 109412 B, sha256 `1b28ef042e2a2bb99b96e833eadd453244dfabc51db685313fb56d5b814f0683`, 423 errors / 446 markers
- Prior a29 tam08 override: 22125 B, sha256 `5a4ceb0a9c4400b1822591cd38f96effc961272a9de634efebd931c4058abab0` — audited and amended in this delivery.

## Confirmed a29 deviations fixed against typed IL

Typed IL uses explicit `newobj NullReferenceException; throw` (or `newobj; stloc; ret`) blocks for unguarded dereference fault paths; a29 had added graceful null guards at these sites. All were removed to match the IL:

1. `get_OverName`: IL tests only `over == null`; non-null path reads `over.Animation.Name` unguarded (the `Animation == null` guard in a29 removed).
2. `Inherits`: IL dereferences `animation` and `animation.Name` unguarded (two fault paths); `animation == null || animation.Name == null → false` removed.
3. `Handles`: IL dereferences `animation.Timelines` unguarded after the `Deforms` fast path; the `animation != null && animation.Timelines != null` guard removed.
4. `Deforms`: same unguarded `animation.Timelines` dereference; the null guard removed.
5. `FirstAttachmentName`: same unguarded `animation.Timelines` dereference (enumerator helper unresolved at start of loop); the null guard removed.
6. `OnUpdateLocal`: both `cur.Animation.Name` and `cur2.Animation.Name` checks test only `cur`/`cur2` for null; the extra `.Animation != null` guards removed.
7. `FirstKey`: IL branches `animation == null` and `animation.Timelines == null` to the fault path; the `animation != null && animation.Timelines != null` guard removed (loop unconditional, default result `-1f`).

## Per-method audit (41 IL methods)

| Method | Source lines | IL instr | Note sites | HYPOTHESIS / IL-confirmed | Audit result |
|---|---:|---:|---:|---:|---|
| `Part::.ctor` | implicit (compiler-generated) | 12 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `EyeDetail::.ctor` | implicit (compiler-generated) | 3 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `<>c__DisplayClass27_0::.ctor` | implicit (compiler-generated) | 3 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `<IsCut>b__0` | implicit (compiler-generated) | 57 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `<>c__DisplayClass31_0::.ctor` | implicit (compiler-generated) | 3 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `<PlayTransition>b__0` | implicit (compiler-generated) | 37 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `Init` | 99-174 | 895 | 14 | 1 / 0 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `AddSlot` | 176-184 | 171 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `OnDestroy` | 186-199 | 76 | 1 | 0 / 0 | IL audited; structure and null paths match; notes are isolated mangled loads/warnings |
| `OnStart` | 201-237 | 210 | 1 | 0 / 0 | IL audited; structure and null paths match; notes are isolated mangled loads/warnings |
| `get_OverName` | 83-96 | 34 | 1 | 1 / 0 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `PlayOver` | 239-247 | 38 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `EndOver` | 249-261 | 46 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `StopOver` | 263-267 | 15 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `Inherits` | 269-276 | 63 | 1 | 1 / 0 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `StartTransitions` | 278-350 | 427 | 3 | 0 / 0 | IL audited; structure and null paths match; notes are isolated mangled loads/warnings |
| `IsTransitioning` | 352-356 | 79 | 4 | 0 / 0 | IL audited; structure and null paths match; notes are isolated mangled loads/warnings |
| `KeyedAtStart` | 358-362 | 46 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `EyeDetailsChange` | 364-385 | 246 | 9 | 2 / 0 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `PlayBlink` | 387-394 | 80 | 1 | 0 / 0 | IL audited; structure and null paths match; notes are isolated mangled loads/warnings |
| `IsCut` | 396-399 | 43 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `ShapeOf` | 401-435 | 262 | 15 | 1 / 1 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `SetDeform` | 437-445 | 22 | 1 | 1 / 0 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `OnEvent` | 447-457 | 45 | 1 | 1 / 0 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `PlayTransition` | 459-509 | 317 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `ArmFade` | 511-517 | 49 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `StartFade` | 519-550 | 123 | 3 | 1 / 0 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `StopFade` | 552-567 | 67 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `RestoreFade` | 569-579 | 48 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `MoveLast` | 581-590 | 46 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `OnBeforeApply` | 592-626 | 534 | 22 | 1 / 0 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `ClearTrack` | 628-635 | 59 | 1 | 0 / 0 | IL audited; structure and null paths match; notes are isolated mangled loads/warnings |
| `OnUpdateLocal` | 637-886 | 2616 | 42 | 2 / 3 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `Overlay` | 888-896 | 35 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `HasKeyed` | 898-906 | 40 | 0 | 0 / 0 | IL matches source; no decompiler notes |
| `KeyedByOtherTrack` | 908-936 | 154 | 4 | 0 / 0 | IL audited; structure and null paths match; notes are isolated mangled loads/warnings |
| `FirstKey` | 938-966 | 231 | 11 | 1 / 2 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `Handles` | 968-992 | 160 | 9 | 0 / 1 | IL audited; matches recovered IL (notes are isolated mangled loads) |
| `Deforms` | 994-1021 | 235 | 15 | 1 / 1 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `FirstAttachmentName` | 1023-1046 | 144 | 9 | 1 / 2 | IL audited; lost operands reconstructed and labelled HYPOTHESIS |
| `FacePartTransitions::.ctor` | implicit (compiler-generated) | 34 | 0 | 0 / 0 | IL matches source; no decompiler notes |

## HYPOTHESIS / IL-loss ledger

Full per-method note messages (with IL line numbers) are in `blockers.json` / `per_method_audit.json`. Summary of inferred sites labelled in source:

- `get_OverName` (line 91): IL only tests `over`; `over.Animation.Name` is unguarded. The Name load is mangled (+0x10) but the property shape is IL-confirmed.
- `Init` (line 136): eye-detail collection — `eyeSlotData`, the null skip on `slotData2.BoneData`, and the exact bone filter are reconstructed from lost unmanaged stack loads; the `"Eye"` lookup, slot iteration, eye-index skip, `EyeDetail` creation and `shown` assignment are IL-confirmed.
- `Inherits` (line 271): no graceful null branch exists in IL; `StartsWith("New/")` / `EndsWith("/WakeUp_Angry")` are confirmed string literals.
- `EyeDetailsChange` (lines 366, 369): `detail.slotIndex` is a lost stack load (reconstructed zero operand passed to `FirstKey`/`FirstAttachmentName`); `detail.shown != null ? detail.shown.Name : null` is reconstructed from a null test plus lost +0x10 name load. The unguarded `detail` dereference, [0, 0.15) key test, fallback to `slot.Data.AttachmentName`, and inequality early-return are IL-confirmed.
- `ShapeOf` (line 421): vertex path — `Vertices` null guard and `Array.Copy` inferred; allocation `WorldVerticesLength * 2` comes from an unimplemented multiply. The `slot.Deform.Count > 0` branch is IL-confirmed (line 413).
- `SetDeform` (line 439): `Resize(len)` + `Array.Copy` confirmed, but length/source/destination operands are lost loads; reconstructed from `deform.Length` and `ExposedList.Items`.
- `OnEvent` (line 449): one unimplemented indirect branch at the `entry.TimeScale` compare; resolved to skip when `TimeScale == 0`.
- `StartFade` (line 543): `Clear`/`Resize`/`Array.Copy` confirmed; size/buffer operands lost; reconstructed from `pendingShape.Length` and ghost `Deform.Items`.
- `OnBeforeApply` (line 616): `realDeform` null test, `shapeOf` equality, `Resize`, `Array.Copy` confirmed; size/buffer operands lost; reconstructed from `realDeform.Length` and slot `Deform.Items`.
- `OnUpdateLocal` (line 742): eye/IsTransitioning inline site has an unresolved memory-load marker; eye null guard and `IsTransitioning(eye)` reconstructed from the helper body and surrounding IL. (line 820): `realDeform` store confirmed, but array-size/copy operands are destroyed by an unresolved helper call; `new float[shape.Length]` + copy inferred.
- `FirstKey` (line 949): loop body from lost loads; `AttachmentTimeline` type test, `SlotIndex` compare, array length/bounds checks and default `-1f` are IL-confirmed; element mapped to `Frames[0]` from Spine layout.
- `Deforms` (line 1007): final field compare from lost loads (+0x30 timeline vs +0x20 attachment) mapped to `DeformTimeline.Attachment == VertexAttachment.TimelineAttachment` (the only comparison of that shape in Spine's layout).
- `FirstAttachmentName` (line 1029): returned element is inferred — the IL loses the `AttachmentNames[0]` load and returns `Animation.timelineIds` at the same site; `AttachmentNames[0]` reconstructed by symmetry with `FirstKey` and `Handles`. The null result when no matching timeline/frame exists is IL-confirmed.

## IL note inventory

- Methods: 41; IL instructions: 7805; note sites: 168 (139 unmanaged memory loads, 19 unresolved calls, 8 non-empty-stack warnings, 2 not-implemented markers).
- Unresolved call addresses: `@18101C140` x10, `@180ED5740` x5, `@1812489B0` x2, `@18032B9C0` x1, `@18032B9E0` x1.
- 13 methods have zero decompiler notes and match their IL directly.

## Relation to other FacePartTransitions candidates

- The prior tam08 helper agent-29 override was used as the starting point; the seven confirmed IL deviations above were fixed and 15 `HYPOTHESIS` / 10 `IL-confirmed` comments were added. Compile totals are unchanged (0 errors / 0 markers) because only guards/comments changed.
- The tam13 helper agent-9 override (`origin/agent-9/help-tam13` @ `3c081717`) was inspected via its `HYPOTHESES.md`; it adds a private `GetSlot(int)` helper (not present in the 41-method IL) and keeps graceful null fallbacks that the typed IL contradicts (e.g. `OverName` empty-name fallback, `FirstKey` null returning -1). It was therefore not adopted.
- No Unity PlayMode/device run was performed; verification is host Roslyn compilation + full-tree conservation + typed IL audit, as required by the tam15 acceptance.

