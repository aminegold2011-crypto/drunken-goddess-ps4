# tam08 helper agent-29 — FacePartTransitions.cs reconstruction notes

Target: `Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs` (owner agent-16, tam08 slot B).
Override: `taming/tam08/helpers/agent-29/Assets/Scripts/Assembly-CSharp/FacePartTransitions.cs`
(22,125 B, 982 lines, sha256 `5a4ceb0a9c4400b1822591cd38f96effc961272a9de634efebd931c4058abab0`).

## Method and sources

The baseline file (`C:\taming\combined\FacePartTransitions.cs`) was a Cpp2IL-lifted, mangled
soup (109,458 B, 423 Roslyn errors, 446 active markers: 267 `//IL_` comments, 160
`NoteDecompilerIssue` calls, 19 `Method not found @` strings). Patching it line-by-line would
have preserved the decompiler's control-flow corruption, so I rewrote the class cleanly from
the typed IL and cross-checked every method against the ILSpy decompile and the real Spine
sources:

- Typed IL ground truth: `C:\taming\refs_il\FacePartTransitions.il.txt` (10997 lines,
  sha256 `d324408261e1653915e8af0a76cb7484cc7ae6098c357ec65fcf122e82bb932c`). Line numbers
  below are declaration lines in this file.
- ILSpy scaffold: `C:\taming\refs_cs\FacePartTransitions.ilspy.cs` (sha256
  `9d6d4bd998ef493ea973baf0f9f3abbc7710d3a42af11cd7a512cf79a3d6bb92`).
- Spine API: `C:\taming\refs2_src\spine-csharp\Spine\*.cs` and
  `C:\taming\refs2_src\spine-unity\Spine.Unity\SkeletonGraphic.cs`
  (PascalCase `Animation.Timelines`, `TrackEntry.AnimationTime`, `Slot.Attachment`,
  `Skeleton.Data.FindSlot`, etc.; `using Animation = Spine.Animation` and
  `using AnimationState = Spine.AnimationState` avoid `UnityEngine.Animation` clashes;
  `Spine.Event` avoids `UnityEngine.Event`).
- Original assembly provenance: `Assembly-CSharp.dll` (3,724,800 B, sha256
  `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`) via the owner's
  harness (`C:\taming\tools\compile_real.py`, csc 4.14.0 from .NET SDK 9.0.321).

Public API preserved: `FacePartTransitions : MonoBehaviour`, `public string OverName { get; }`,
`public void Init(SkeletonGraphic skeleton)`, `public void PlayOver(string animName, bool loop)`,
`public void EndOver()`. Unity callbacks `OnDestroy` / `OnStart(TrackEntry)` remain private with
the original names/signatures. Nested private classes `Part` and `EyeDetail` keep every field
shown in the IL (including fields only written by dead helpers).

## Method map (IL declaration line -> reconstructed behavior)

| IL line | Method | Notes / evidence |
|---:|---|---|
| 311 | `Init(SkeletonGraphic)` | Reads slots `Eye`, `Eyebrow`, `Mouth` via `data.FindSlot(name.ToLowerInvariant())`, `slotIndex = slotData.Index`, `track = parts.Count + FirstTrack` (`FirstTrack = 3`), fills `parts` + `byEvent`. Eye details: every other `SlotData` with the same non-null `BoneData` as the eye slot; `shown` = initial `face.Skeleton.Slots.Items[idx].Attachment`. Adds `_fadeOut` and `_fadeTail` slots per part (via `AddSlot`), then hooks `AnimationState.Event/Start` and `face.BeforeApply/UpdateLocal`. Null guards for `face`, `Skeleton`, `AnimationState`, `parts.Count == 0`. |
| 1507 | `AddSlot(Slot, string)` | New `SlotData(Slots.Count, name + suffix, boneData)` with copied `BlendMode`; new `Slot` added to `Skeleton.Slots` and `Skeleton.DrawOrder`. |
| 1754 | `OnDestroy()` | Unsubscribes `Event`, `Start`, `BeforeApply`, `UpdateLocal` when `face` / `AnimationState` non-null. |
| 1870 | `OnStart(TrackEntry)` | Ignores `TrackIndex != 0`. `animation = entry.MixingFrom?.Animation`. If `over != null`: a `2-1/` animation that does not end in `_Asleep` returns early (over stays); otherwise `animation = over.Animation`, `over = null`, `SetEmptyAnimation(2, 0f)`. `cut = animation == null || IsCut(animation) || IsCut(entry.Animation)`, also `cut` when both names start with `2-1/`. Mix duration is set to `2f / 15f` (IL literal `0.13333334f`) when `entry.MixingFrom != null` and the mixing-from animation is not `New/` (and not a `2-1/` pair). Ends with `StartTransitions(entry.Animation, cut)`. |
| 2167 | `get_OverName()` | Returns `null` when `over == null` or `over.Animation == null`, else `over.Animation.Name`. |
| 2225 | `PlayOver(string, bool)` | `FindAnimation`; if found `over = AnimationState.SetAnimation(2, animation, loop)` and `StartTransitions(animation, false)` (does not touch `holdEyeDetails` itself). |
| 2292 | `EndOver()` | Only when `over != null`: clears `over`, `SetEmptyAnimation(2, 0f)`, then replays `StartTransitions(current0.Animation, false)` if track 0 has a current entry. |
| 2366 | `StopOver()` | Clears `over` and empty-animates track 2. Dead helper in IL; kept. |
| 2398 | `Inherits(Animation)` | `Name.StartsWith("New/") || Name.EndsWith("/WakeUp_Angry")`; null-safe. |
| 2498 | `StartTransitions(Animation, bool cut)` | `inherit = Inherits(animation)`, `holdEyeDetails = false`. Per part: `ClearTrack(part.track)`, `fadePending = false`, if `cut` `StopFade(part)`, `shape = null`; skips if `cut || held == null` (IL_0122/IL_0148 branches to loop continue). If slot currently shows `held`: `shapeOf = held`, `shape = ShapeOf(slot)`, `shapeIsOffset = false`, `shapeTime = 0`. Target = `FirstAttachmentName(animation, slotIndex)`. If null and (`inherit || FirstKey(animation, slotIndex) >= 0`): eye post-step (EyeDetailsChange -> PlayBlink; `holdEyeDetails = IsTransitioning(part)`) and continue. If target still null: fallback `slot.Data.AttachmentName`; if that is null likewise eye post-step and continue. If `held.Name != target`: `PlayTransition(part, target, false)` and for eye only `holdEyeDetails = IsTransitioning(part)` (no EyeDetailsChange/PlayBlink on this path). Else eye post-step. |
| 3076 | `IsTransitioning(Part)` | `GetCurrent(part.track) != null && entry.Animation.Name != "<empty>"`. |
| 3197 | `KeyedAtStart(Animation, int)` | `FirstKey(...) >= 0 && < 0.15f`. Dead helper, kept. |
| 3272 | `EyeDetailsChange(Animation)` | Per eye detail: `key = FirstKey(animation, detail.slotIndex)`; target = `key >= 0 && key < 0.15f ? FirstAttachmentName(...) : slotData.AttachmentName`; true if `target != detail.shown?.Name`. |
| 3632 | `PlayBlink()` | `FindAnimation("ToEye/ToEye" + eye.held.Name)`; if found and `Deforms(anim, eye.slotIndex, eye.held)`, `PlayTransition(eye, eye.held.Name, false)`. `eye.held.Name` is read without a null guard in the IL; preserved (callers only reach it via eye post-step when held is non-null). |
| 3752 | `IsCut(Animation)` | `parts.TrueForAll(p => FirstKey(animation, p.slotIndex) < 0f)`. |
| 3826 | `ShapeOf(Slot)` | If attachment is `VertexAttachment`: copy `slot.Deform` if `Deform.Count > 0`; else copy `WorldVerticesLength * 2` floats from `Vertices` (I checked the `mul 2` in the IL; this scales by 2 rather than `2 * WorldVerticesLength` x/y semantics and is preserved verbatim). |
| 4185 | `SetDeform(Slot, float[])` | `slot.Deform.Resize(len)` + `Array.Copy`. |
| 4228 | `OnEvent(TrackEntry, Spine.Event)` | If `byEvent.TryGetValue(e.Data.Name, out part)` and `!string.IsNullOrEmpty(e.String)` and `entry.TimeScale != 0f`: `PlayTransition(part, e.String, true)`. |
| 4306 | `PlayTransition(Part, string target, bool warnIfMissing)` | `fadePending = false`. `text = "To" + eventName + "/To" + eventName + target`. `from = held ?? slot.Attachment`. First try `text + "_from" + from.Name` (if `FindAnimation` non-null, no `Handles` check). Else base `text`: warn only if missing and `warnIfMissing`; play only if `Handles(anim, slotIndex, from)`. On play: `SetAnimation(track, name, false)`, `MixDuration = 0f`, `Complete` handler clears the track if `GetCurrent(part.track) == done`. Fallback (no animation): if `from != null && from.Name != target`, set `pendingFrom = from`, `pendingShape = (slot.Attachment == from ? ShapeOf(slot) : null)`, `fadePending = true`. |
| 4747 | `ArmFade(Part, Attachment)` | Sets `pendingFrom`, `pendingShape`, `fadePending = true`. Dead helper in IL; kept. |
| 4830 | `StartFade(Part)` | Preserves the IL quirk: when `fadeTime >= 0`, `k = min(1, fadeTime / 0.15f)`, `tailTime = 0`, then `ghost = tail` followed by `tail = ghost` (both end up pointing at the old `tail` slot), `tailAlpha = (1 - k) * ghostAlpha`, `alpha = k`. Then `ghostAlpha = alpha`, `fadePending = false`, `fadeTime = 0`, `ghost.Attachment = pendingFrom`, clears `ghost.Deform`, copies `pendingShape` into `ghost.Deform` when present. |
| 4995 | `StopFade(Part)` | Restores `slot.A = baseAlpha` if `baseAlpha >= 0` (resets to -1), `MoveLast(ghost)`, `MoveLast(tail)`, nulls both attachments, clears `fadePending`, sets `fadeTime = tailTime = -1f`. |
| 5095 | `RestoreFade(Part)` | Same baseAlpha restore + `MoveLast` on both helper slots only. Dead helper in IL; kept. |
| 5173 | `MoveLast(Slot)` | `num = DrawOrder.IndexOf(slot)`; only when `num < Data.Slots.Count` removes and re-appends slot (IL compares against original slot count, not draw-order count; preserved). |
| 5251 | `OnBeforeApply(ISkeletonAnimation)` | Reverts forced eye details (`if (detail.forced) slot.Attachment = detail.real`). Per part: restore `baseAlpha` if >= 0, `MoveLast(ghost)`, `MoveLast(tail)`, and if `realDeform != null` and `slot.Attachment == shapeOf` copy `realDeform` back into `slot.Deform`. |
| 5985 | `ClearTrack(int)` | If current entry non-null and `entry.Animation.Name != "<empty>"`: `SetEmptyAnimation(track, 0f)`. |
| 6080 | `OnUpdateLocal(ISkeletonAnimation)` | Main per-frame logic; see below. |
| 9460 | `Overlay(ExposedList<Slot>, Slot, Slot over, float alpha)` | `over.R = slot.R; over.G = slot.G; over.A = alpha; over.B = slot.B;` then remove overlay slot from draw order and insert at `IndexOf(slot) + 1`. |
| 9522 | `HasKeyed(TrackEntry, int)` | Null-safe `FirstKey >= 0 && AnimationTime >= key`. Dead helper, kept. |
| 9592 | `KeyedByOtherTrack(AnimationState, int)` | Same loop inlined in `OnUpdateLocal`: tracks `1..Count-1`, skips part tracks `[3, parts.Count+3)`, skips track 2 when `over != null`, null-safe, `FirstKey >= 0 && AnimationTime >= key`. Dead helper, kept (the inline copy is what the IL OnUpdateLocal executes). |
| 9812 | `FirstKey(Animation, int)` | Cached on `(Animation, int)` in `firstKeyCache` (including negative results). Scans timelines as `AttachmentTimeline` with matching `SlotIndex`, returns `Frames[0]`, else `-1f`. |
| 10142 | `Handles(Animation, int, Attachment)` | `attachment != null && (Deforms(...) || any AttachmentTimeline for slot whose AttachmentNames contains attachment.Name)`. |
| 10380 | `Deforms(Animation, int, Attachment)` | `attachment` must be `VertexAttachment`; true if any `DeformTimeline` has matching `SlotIndex` and `timeline.Attachment == vertexAttachment.TimelineAttachment`. |
| 10718 | `FirstAttachmentName(Animation, int)` | First `AttachmentTimeline` matching `SlotIndex`, returns `AttachmentNames[0]` if length > 0, else null. |
| 10932 | `.ctor()` | Empty public constructor. |

## OnUpdateLocal (IL line 6080) specifics

- `baseEntry = over ?? state.GetCurrent(0)` (IL checks `over` first); `inherit = baseEntry != null && Inherits(baseEntry.Animation)`; `changed = false`.
- Per part: `keyedByOther` loop over `state.Tracks[1..]` skipping part tracks `i >= 3 && i < parts.Count + 3` and track 2 while `over != null`; sets `keyedByOther` if `other != null && FirstKey(other.Animation, slotIndex) >= 0 && other.AnimationTime >= key`. If true, `continue` (skip part entirely).
- Keyed decision: if track `part.track` has a current entry with `Animation != null` and name != `<empty>`: `keyed = key >= 0 && cur.AnimationTime >= key` (`FirstKey(cur.Animation, slotIndex)`). Else if `inherit`: use `baseEntry` (null-guarded) the same way. Else `keyed = true`.
- IL_23dd / IL_0795: the held/fade path is `if (keyed || part.held == null)`. In that branch: if `fadePending` and `slot.Attachment != part.held`, call `StartFade(part)`; then `part.held = slot.Attachment`. Else (not keyed and held non-null): if `slot.Attachment != part.held`, set `slot.Attachment = part.held` and `changed = true`.
- If `changed`: for every part with a live track entry (`Animation != null && Name != "<empty>"`), call `anim.Apply(skeleton, t, t, false, null, 1f, MixBlend.Setup, MixDirection.In)` with `t = entry.AnimationTime` (IL at ~IL_0a9x/apply call; constants match: loop=false, events=null, alpha=1f, Setup, In).
- `holdEyeDetails`: cleared when `eye == null || !IsTransitioning(eye)`; otherwise if current eye entry exists and `eyeKey = FirstKey(eyeEntry.Animation, eye.slotIndex)` with `eyeKey >= 0 && eyeEntry.AnimationTime >= eyeKey`, clears the flag. (If current eye entry is null, flag stays true, as in IL.)
- Eye details swap loop: `swap = false`; if `baseEntry != null`, first `FirstKey(baseEntry.Animation, detail.slotIndex)`, if in `[0, 0.15f)` then query `FirstKey` again (`key2`); if `key2 >= 0` then `swap = baseEntry.AnimationTime - key2 != 0f` (duplicate lookup and float inequality preserved from IL). If `swap` and `slot.Attachment != detail.shown`: `detail.real = slot.Attachment`, `detail.forced = true`, `slot.Attachment = detail.shown`. Then `detail.shown = slot.Attachment` unconditionally. `detail.forced` is never cleared and `detail.real` only set here.
- Shape blend loop: skip if `shape == null`; `shapeTime += Time.deltaTime` only while `!fadePending`; `dur = (IsTransitioning(part) ? FirstKey(currentEntry.Animation, slotIndex) : 0f)`, if `!(dur > 0f)` use `2f / 15f`; `w = 1 - shapeTime / dur`. When `slot.Attachment == shapeOf && w > 0`: capture `shape = ShapeOf(slot)`; if length matches `part.shape.Length`: first time copy shape into `realDeform`; first time convert `part.shape` in place to offset (`part.shape[j] -= shape[j]`, set `shapeIsOffset`); then `shape[k] += w * part.shape[k]` and `SetDeform(slot, shape)`. Otherwise (mismatch or slot moved/expired) set `part.shape = null`.
- Fade/tail overlay loop: if `fadeTime >= 0`: increment, `k = fadeTime / 0.15f`; if `k < 1` overlay ghost with alpha `(1 - k) * ghostAlpha` else `fadeTime = -1`, `ghost.Attachment = null`. If `tailTime >= 0`: increment, `k = tailTime / 0.15f`, alpha `(1 - k) * tailAlpha`; if alpha `> 0` overlay tail else `tailTime = -1`, `tail.Attachment = null`.

## Original quirks/defects preserved (documented, not "fixed")

1. `StartFade` collapses `ghost` and `tail` onto the old `tail` slot (`ghost = tail; tail = ghost` in IL) instead of rotating ghost->tail; the tail fade then draws the old tail and the ghost slot is orphaned. Kept exactly.
2. `baseAlpha` defaults to `-1f` and is never assigned a non-negative value anywhere in the class, so all `baseAlpha >= 0` restores are dead in practice. Kept.
3. `EyeDetail.forced` is only ever set `true` (never reset), and the EyeDetail swap uses the duplicated `FirstKey` lookup and `AnimationTime - key2 != 0f` test. Kept.
4. `MoveLast` uses `DrawOrder.IndexOf(slot) < skeleton.Data.Slots.Count` (original slot count), so helper slots already moved to the tail are not re-moved. Kept.
5. `Overlay` copies RGB from the source slot but writes the overlay's own `A = alpha` (not `slot.A * alpha`), and places the overlay after the source slot. Kept.
6. Unused private helpers present in the original IL: `StopOver`, `KeyedAtStart`, `ArmFade`, `RestoreFade`, `HasKeyed`, `KeyedByOtherTrack`; kept with real bodies instead of deleting them (no stubs).
7. `PlayBlink` dereferences `eye.held.Name` without a null guard (matches IL); `FirstAttachmentName`, `FirstKey`, `Handles`, `Deforms`, `ShapeOf`, `Inherits`, `OverName` keep the IL's exact behavior/guards. `OverName` is null-safe for `over` and `over.Animation`.

## Decompiler damage removed

- All 267 `//IL_` comment lines, 160 `Cpp2ILHelpers.NoteDecompilerIssue(...)` calls and 19 `Method not found @...` strings removed; no `Cpp2ILInjected` references remain.
- Repaired all 423 baseline errors: CS0030 (169), CS1061 (168), CS0037 (34), CS0266 (25), CS0029 (13), CS0019 (10), CS0023 (2), CS1661 (1), CS1678 (1). Typical classes fixed:
  - `List<object>.Enumerator` / `Enumerator*` → real typed `List<Part>.Enumerator`, `List<EyeDetail>.Enumerator`, `foreach`.
  - `(Part)null` / `(int)(object)slotIndex` / `nint` casts → real typed locals, `TrackEntry`, `Slot`, `Attachment`, `ExposedList<Slot>`.
  - Cpp2IL's inserted `new NullReferenceException()` / `IndexOutOfRangeException` guards and `unchecked((nint)null)` artifacts → actual conditions from the IL branches.
  - `slot.Data.BoneData != null` pointer/ref comparisons → object reference comparisons.
  - Lost struct copies (`Color`, `Slot` fields) → direct field assignments (`over.R = slot.R; ...`).
  - `TrackEntry.Complete +=` / `AnimationState.Event +=` / `Start +=` / `BeforeApply` / `UpdateLocal` delegate wiring reconstructed with the real Spine/Spine.Unity signatures.
- No placeholders, no `NotImplementedException`, no dummy bodies; every method body is derived from its typed IL.

## Verification

- Baseline compile (`C:\taming\combined`) reproduced: **13,968 errors / 139 files with errors / 249 zero-error / 226 zero-error-zero-marker**; FacePartTransitions = **423 errors / 446 markers** (`evidence/before_compile.json`, `evidence/before_FacePartTransitions_errors.log.txt`).
- After compile (`C:\taming\work_29b` with only FacePartTransitions.cs replaced): **13,545 errors / 138 files with errors / 250 zero-error / 227 zero-error-zero-marker**; FacePartTransitions = **0 errors / 0 markers** (`evidence/after_compile.json`, `evidence/after_FacePartTransitions_errors.log.txt`).
- Delta: exactly -423 errors and -446 markers, all in the target file; `C:\taming\cmp_29.py` normalized per-file error and marker maps confirm no other file changed (0 regressions). Full hashes/stats are in `MANIFEST.json`.
