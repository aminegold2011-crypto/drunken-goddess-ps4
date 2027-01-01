# FacePartTransitions.cs — HYPOTHESIS ledger (tam13 helper agent-9)

Source of truth: raw Cpp2IL-decompiled `FacePartTransitions.cs` (3,458 lines, 109,458 B,
sha256 `734157b97e0e0e1b0f6a162e7536b08650523022c345c762445980ac8b152018`) from the
recovered `Assembly-CSharp` sources (raw388), cross-checked against the recovered IL
(`taming/il/classes/FacePartTransitions.il.txt`, DLL sha256
`2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`) and Spine
`spine-csharp` / `spine-unity` public API dumps.

The recovered DLL was compiled from the damaged raw C# (Cpp2IL output), so the IL
reproduces the same damage (`NoteDecompilerIssue`, `//IL_xx`, mis-typed locals,
dropped field operands). Every reconstruction below retains the raw control-flow
skeleton, all 15 non-marker string literals (of 105 unique raw literals; the other 90
are decompiler marker strings), 0 new literals, all nested types/fields and all 34
class-level methods
(plus the nested `_003CIsCut_003Eb__0` lambda), with one added private helper
`GetSlot(int)` that factors the repeated safe `face.Skeleton.Slots[slotIndex]` lookup.
Inferred logic/constants are labelled with `HYPOTHESIS` comments in the source and
itemised here.

## HYPOTHESIS items (line numbers in override at delivery)

| Line | Member | Inference | Basis / confidence |
|---:|---|---|---|
| 105 | `OverName` | Returns `over.Animation.Name` when `over`/`Animation` exist and the name is non-empty, else `null`. | Raw casts `over` to `string`, reads `String._stringLength`, branches on `!= 0`. IL `get_OverName` loads `over`, null-checks, then loads the string length and returns 0/placeholder. High confidence for shape, medium for exact empty-name fallback. |
| 170 | `Init` | Eye-detail slots are all other slot-data entries whose `BoneData` equals the eye slot's `BoneData`. | Raw lines 274–333: iterate `data.slots`, skip `slotData.index == eye.slotIndex`, skip when `boneData != eyeSlotData.boneData`, create `EyeDetail`. High confidence. |
| 193 | `Init` | `EyeDetail.shown` seeds from `slot.attachment` (raw line 365). `real` is seeded identically. | Raw line 365 sets `shown`; the following damaged line 366 (`eyeDetail + 24`) is ambiguous, so `real` is seeded to the same attachment; `real` is only read after `forced` is set, so the seed is operationally harmless. Low risk. |
| 281 | `OnStart` | `cut` and `MixDuration` rules: when both previous and next animations have `IsCut == false`, `cut = previous.Name.StartsWith("2-1/") && next.Name.StartsWith("2-1/")`, and `entry.MixDuration = 2f/15f` unless `cut` or `previous.Name.StartsWith("New/")`; otherwise `cut = true`. | Raw lines 589–635 show nested `StartsWith("2-1/")`, `StartsWith("New/")`, `mixDuration = 2f/15f`; string literals and constants preserved verbatim. Medium-high confidence. |
| 392 | `StartTransitions` | When `FirstAttachmentName` is null and the animation is not `Inherits`, the transition target is `slot.Data.AttachmentName` only if `FirstKey < 0` (slot not keyed by the animation). | Raw lines 806–835 test `FirstKey`; the branch that assigns `slot.data.attachmentName` executes when `!(0 <= FirstKey)` (`FirstKey < 0`). Medium confidence; polarity corrected from initial draft after raw re-read. |
| 638 | `StartFade` | When a fade is already running (`fadeTime >= 0`), the old `ghost` slot becomes the new `tail` and the old `tail` becomes the new `ghost` (swap via temp), carrying `tailAlpha = (1-t)*ghostAlpha`, `ghostAlpha = min(t,1)`, `tailTime = 0`. | Raw lines 1395–1406 literally read `part.ghost = part.tail; ... part.tail = part.ghost;` (Cpp2IL lost the temp local). Swap is the only self-consistent interpretation of rotating two fade slots. Medium confidence. |
| 723 | `MoveLast` | Condition is `drawOrder.IndexOf(slot) < skeleton.Data.Slots.Count`; when true `Remove(slot)` then `Add(slot)`. | Raw lines 1469–1477 compare `num < data.slots.Count` and call `Remove`/`Add` unconditionally inside the branch (`IndexOf == -1` makes Remove a no-op and Add appends). High confidence. |
| 752 | `OnBeforeApply` | When `EyeDetail.forced` is set, restore `slot.Attachment = detail.real` and clear `forced`. | Raw lines 1549–1551 assign a placeholder `(Attachment)0` then clear a flag; `real` is the only captured animation attachment, and restoring it before the next apply is the only consistent use found in the raw eye-detail loop. Medium confidence. |
| 778 | `OnBeforeApply` | `part.baseAlpha >= 0` restores `slot.A = part.baseAlpha` and resets `baseAlpha = -1`. | Raw lines 1613–1615 assign slot alpha and `-1f` (float bit pattern `3212836864`). High confidence. |
| 891 | `OnUpdateLocal` | When any held attachment was restored (`attachmentChanged`), each part's own track entry is re-applied via `entry.Animation.Apply(skeleton, time, time, false, null, 1f, MixBlend.Setup, MixDirection.In)`. | Raw line 2232 calls `Animation.Apply(skeleton, animationTime, animationTime, loop, events, alpha, blend, MixDirection.In)` with default-initialised locals (`loop=false`, `events=null`, `alpha` placeholder, `blend` placeholder). `Setup`/`1f` are inferred defaults. Medium confidence. |
| 925 | `OnUpdateLocal` (eye details) | Active animation "owns" a detail slot when `FirstKey` is in `[0, 0.15f)` (`KeyedAtStart`) or `AnimationTime == FirstKey`. When not owned and the animation changed the attachment, save it to `real`, set `forced`, and force `slot.Attachment = shown`; when owned, update `shown` to the slot's attachment. | Raw lines 2350–2455 compute the `KeyedAtStart` pattern (`!(0.15 < key) && !((0.15-key)==0)`) plus `AnimationTime - key == 0`; the Cpp2IL `obj2 == null` comparison is unreadable. The IL_11af tail (`detail.shown = attachment` after the branch) disambiguates the field roles (`shown` kept, `real` captured, `forced` set). Medium confidence. |
| 946 | `OnUpdateLocal` (eye details) | Same block: mismatch branch assigns `real`, `forced`, and forces `shown`. | Raw lines 2428–2435 compare `slot.attachment != detail.shown` (TrackEntry.previous offset `+0x18` = EyeDetail.shown), store `slot.attachment` into `+0x20` (`real`), set `+0x28` (`forced`), write `shown` back to the slot. High confidence after offset matching TrackEntry/EyeDetail layouts. |
| 1001 | `OnUpdateLocal` (shape) | `part.realDeform` is captured as a copy of the slot's current shape (`(float[])baseShape.Clone()`) before the first offset subtraction. | Raw lines 2576–2602 store a `float[]` into `part.realDeform` guarded by null check; raw `ShapeOf` returns a fresh array, so cloning preserves the unmodified deform while `baseShape` is blended in place. Medium-high confidence. |

## Additional inferred details without inline labels

- **`ShapeOf` empty-deform branch**: raw lines 1164–1246 contain a branch returning
  `null` for non-`VertexAttachment`/null attachment and copying `slot.Deform` into a
  new `float[]` when `Count > 0`; the `Count == 0` sub-branch is heavily damaged
  (`new float[0]` + zero-length copy appears in raw). The override returns a zero-length
  `float[]` for `Count == 0`, matching the explicit `new float[0]` literal in raw.
- **`OnUpdateLocal` active-entry/inherits prelude**: raw lines 1865–1901 select
  `over` (if non-null) else `GetCurrent(0)` and compute
  `Inherits(animation)` via inlined `StartsWith("New/")` / `EndsWith("/WakeUp_Angry")`;
  the override calls `Inherits(activeEntry.Animation)` with a null guard for the
  damaged NRE path.
- **`OnUpdateLocal` per-part loop**: raw lines 1924–2182 inline the
  `KeyedByOtherTrack` scan (tracks `1..Count-1`, skipping tracks `3..parts.Count+2`
  and track `2` while `over != null`), then check the part's own track entry, then
  the `inherits` fallback against the active entry, restoring `part.held` and calling
  `StartFade` when `fadePending && slot.Attachment != part.held`. The override keeps
  the identical order and conditions; it calls the class's own
  `KeyedByOtherTrack(animationState, part.slotIndex)` instead of the inlined copy.
- **`OnUpdateLocal` fade/tail loop**: raw lines 2620–2803 read `part.fadeTime`
  (`+0x58`), `part.tailTime` (`+0x5C`), `part.ghostAlpha` (`+0x38`),
  `part.tailAlpha` (`+0x3C`), `part.ghost` (`+0x28`), `part.tail` (`+0x30`); the
  override's formulas `(1 - time/0.15) * alpha`, `fadeTime/tailTime = -1f`,
  `Attachment = null`, and inlined `Overlay` draw-order move match those raw
  operations. The tail branch condition in raw (`if ((nint)0 < (nint)0) continue;`)
  has lost its field operand; the override treats it as `tailTime < 0` (skip), which
  is the only way the following `tailTime += Time.deltaTime` block is reachable.
- **`PlayTransition` null-current path**: raw lines 1282–1296 still attempt the base
  `FindAnimation(text)` (and warning log when `warnIfMissing`) when the current slot
  attachment is null, then never play because `Handles(..., null)` is false. The
  override reproduces this flow instead of early-returning.
- **Defensive null guards**: the override adds null guards where raw would throw
  `NullReferenceException` due to damaged non-null paths (`face`/`Skeleton`/
  `AnimationState`/`Data`, `parts`, `firstKeyCache`, `ghost`/`tail`, `Animation`
  null). These guards do not alter valid-state behaviour.
- **`FirstKey` cache**: `Dictionary<(Animation, int), float>` and the tuple key are
  preserved from raw; the override stores `-1f` on a cache miss instead of the raw
  damaged throw when `animation`/`Timelines` is null.

## Not runtime-verified

No Unity PlayMode / device run was executed on this Windows RDP. Verification is
host-side Roslyn compilation (0 errors, 0 markers) plus full-tree conservation and
0 regressions, as required by the tam13 acceptance.
