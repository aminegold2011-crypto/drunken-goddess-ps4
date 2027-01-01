using System;
using System.Collections.Generic;
using Spine;
using Spine.Unity;
using UnityEngine;
using Animation = Spine.Animation;
using AnimationState = Spine.AnimationState;

public class FacePartTransitions : MonoBehaviour
{
	private class Part
	{
		public string eventName;

		public int slotIndex;

		public int track;

		public Attachment held;

		public Slot ghost;

		public Slot tail;

		public float ghostAlpha;

		public float tailAlpha;

		public bool fadePending;

		public Attachment pendingFrom;

		public float[] pendingShape;

		public float fadeTime = -1f;

		public float tailTime = -1f;

		public float baseAlpha = -1f;

		public Attachment shapeOf;

		public float[] shape;

		public bool shapeIsOffset;

		public float shapeTime;

		public float[] realDeform;
	}

	private class EyeDetail
	{
		public int slotIndex;

		public Attachment shown;

		public Attachment real;

		public bool forced;
	}

	private const int FirstTrack = 3;

	private const int OverTrack = 2;

	private SkeletonGraphic face;

	private TrackEntry over;

	private Part eye;

	private bool holdEyeDetails;

	private readonly List<EyeDetail> eyeDetails = new List<EyeDetail>();

	private readonly List<Part> parts = new List<Part>();

	private readonly Dictionary<string, Part> byEvent = new Dictionary<string, Part>();

	private readonly Dictionary<(Animation, int), float> firstKeyCache = new Dictionary<(Animation, int), float>();

	public string OverName
	{
		get
		{
			if (over == null)
			{
				return null;
			}
			// HYPOTHESIS: the recovered IL only tests over for null and then reads
			// over.Animation.Name through an unguarded dereference chain (its null path
			// faults instead of returning null); the earlier clean revision added an
			// extra Animation null guard, which is removed here to match the IL.
			return over.Animation.Name;
		}
	}

	public void Init(SkeletonGraphic skeleton)
	{
		face = skeleton;
		if (face == null)
		{
			return;
		}
		if (face.Skeleton == null)
		{
			return;
		}
		if (face.AnimationState == null)
		{
			return;
		}
		SkeletonData data = face.Skeleton.Data;
		string[] names = new string[3] { "Eye", "Eyebrow", "Mouth" };
		foreach (string name in names)
		{
			SlotData slotData = data.FindSlot(name.ToLowerInvariant());
			if (slotData == null)
			{
				continue;
			}
			Part part = new Part();
			part.eventName = name;
			part.slotIndex = slotData.Index;
			part.track = parts.Count + FirstTrack;
			parts.Add(part);
			byEvent[name] = part;
		}
		if (parts.Count == 0)
		{
			return;
		}
		if (byEvent.TryGetValue("Eye", out eye))
		{
			// HYPOTHESIS: IL loss in the eye-detail collection. The IL confirms the
			// "Eye" lookup, iteration over data.Slots, skipping the eye's own slot
			// index, a boneData equality test against a value held in an unmanaged
			// stack slot, creating an EyeDetail and storing its slotIndex and shown
			// attachment from skeleton.Slots.Items[index].Attachment. The eyeSlotData
			// lookup, the null skip on slotData2.BoneData and the exact bone filter
			// expression are reconstructed from those partial loads.
			SlotData eyeSlotData = data.Slots.Items[eye.slotIndex];
			foreach (SlotData slotData2 in data.Slots)
			{
				if (slotData2.Index == eye.slotIndex)
				{
					continue;
				}
				if (slotData2.BoneData == null)
				{
					continue;
				}
				if (slotData2.BoneData != eyeSlotData.BoneData)
				{
					continue;
				}
				EyeDetail detail = new EyeDetail();
				detail.slotIndex = slotData2.Index;
				detail.shown = face.Skeleton.Slots.Items[slotData2.Index].Attachment;
				eyeDetails.Add(detail);
			}
		}
		foreach (Part part2 in parts)
		{
			Slot slot = face.Skeleton.Slots.Items[part2.slotIndex];
			part2.ghost = AddSlot(slot, "_fadeOut");
			part2.tail = AddSlot(slot, "_fadeTail");
		}
		face.AnimationState.Event += OnEvent;
		face.AnimationState.Start += OnStart;
		face.BeforeApply += OnBeforeApply;
		face.UpdateLocal += OnUpdateLocal;
	}

	private Slot AddSlot(Slot slot, string suffix)
	{
		SlotData slotData = new SlotData(face.Skeleton.Slots.Count, slot.Data.Name + suffix, slot.Data.BoneData);
		slotData.BlendMode = slot.Data.BlendMode;
		Slot slot2 = new Slot(slotData, slot.Bone);
		face.Skeleton.Slots.Add(slot2);
		face.Skeleton.DrawOrder.Add(slot2);
		return slot2;
	}

	private void OnDestroy()
	{
		if (face != null)
		{
			AnimationState state = face.AnimationState;
			if (state != null)
			{
				state.Event -= OnEvent;
				state.Start -= OnStart;
			}
			face.BeforeApply -= OnBeforeApply;
			face.UpdateLocal -= OnUpdateLocal;
		}
	}

	private void OnStart(TrackEntry entry)
	{
		if (entry.TrackIndex != 0)
		{
			return;
		}
		Animation animation = entry.MixingFrom != null ? entry.MixingFrom.Animation : null;
		if (over != null)
		{
			if (entry.Animation.Name.StartsWith("2-1/") && !entry.Animation.Name.EndsWith("_Asleep"))
			{
				return;
			}
			animation = over.Animation;
			over = null;
			face.AnimationState.SetEmptyAnimation(2, 0f);
		}
		bool cut;
		if (animation == null || IsCut(animation) || IsCut(entry.Animation))
		{
			cut = true;
		}
		else
		{
			bool both21 = animation.Name.StartsWith("2-1/") && entry.Animation.Name.StartsWith("2-1/");
			cut = both21;
			if (!both21 && entry.MixingFrom != null)
			{
				Animation mix = entry.MixingFrom.Animation;
				if (!mix.Name.StartsWith("New/") && !(mix.Name.StartsWith("2-1/") && entry.Animation.Name.StartsWith("2-1/")))
				{
					entry.MixDuration = 2f / 15f;
				}
			}
		}
		StartTransitions(entry.Animation, cut);
	}

	public void PlayOver(string animName, bool loop)
	{
		Animation animation = face.Skeleton.Data.FindAnimation(animName);
		if (animation != null)
		{
			over = face.AnimationState.SetAnimation(2, animation, loop);
			StartTransitions(animation, false);
		}
	}

	public void EndOver()
	{
		if (over != null)
		{
			over = null;
			face.AnimationState.SetEmptyAnimation(2, 0f);
			TrackEntry current = face.AnimationState.GetCurrent(0);
			if (current != null)
			{
				StartTransitions(current.Animation, false);
			}
		}
	}

	private void StopOver()
	{
		over = null;
		face.AnimationState.SetEmptyAnimation(2, 0f);
	}

	private static bool Inherits(Animation animation)
	{
		// HYPOTHESIS: the recovered IL has no null-return branch here; both animation
		// and animation.Name are dereferenced unguarded (null input takes the fault
		// path, checked twice in the IL). The earlier revision's graceful false
		// return on null is removed to match the IL.
		return animation.Name.StartsWith("New/") || animation.Name.EndsWith("/WakeUp_Angry");
	}

	private void StartTransitions(Animation animation, bool cut)
	{
		bool inherit = Inherits(animation);
		holdEyeDetails = false;
		foreach (Part part in parts)
		{
			ClearTrack(part.track);
			part.fadePending = false;
			if (cut)
			{
				StopFade(part);
			}
			part.shape = null;
			if (cut || part.held == null)
			{
				continue;
			}
			Slot slot = face.Skeleton.Slots.Items[part.slotIndex];
			if (slot.Attachment == part.held)
			{
				part.shapeOf = part.held;
				part.shape = ShapeOf(slot);
				part.shapeIsOffset = false;
				part.shapeTime = 0f;
			}
			string target = FirstAttachmentName(animation, part.slotIndex);
			if (target == null)
			{
				if (inherit || FirstKey(animation, part.slotIndex) >= 0f)
				{
					if (part == eye)
					{
						if (EyeDetailsChange(animation))
						{
							PlayBlink();
						}
						holdEyeDetails = IsTransitioning(part);
					}
					continue;
				}
				target = slot.Data.AttachmentName;
				if (target == null)
				{
					if (part == eye)
					{
						if (EyeDetailsChange(animation))
						{
							PlayBlink();
						}
						holdEyeDetails = IsTransitioning(part);
					}
					continue;
				}
			}
			if (part.held.Name != target)
			{
				PlayTransition(part, target, false);
				if (part == eye)
				{
					holdEyeDetails = IsTransitioning(part);
				}
				continue;
			}
			if (part == eye)
			{
				if (EyeDetailsChange(animation))
				{
					PlayBlink();
				}
				holdEyeDetails = IsTransitioning(part);
			}
		}
	}

	private bool IsTransitioning(Part part)
	{
		TrackEntry entry = face.AnimationState.GetCurrent(part.track);
		return entry != null && entry.Animation.Name != "<empty>";
	}

	private bool KeyedAtStart(Animation animation, int slotIndex)
	{
		float t = FirstKey(animation, slotIndex);
		return t >= 0f && t < 0.15f;
	}

	private bool EyeDetailsChange(Animation animation)
	{
		// HYPOTHESIS: the slotIndex load is lost in the IL (the FirstKey and
		// FirstAttachmentName calls receive a reconstructed zero operand), so
		// detail.slotIndex is inferred from the EyeDetail field layout and the raw
		// decompile. HYPOTHESIS: the shown comparison is reconstructed from lost
		// loads (a detail.shown null test followed by a lost +0x10 name load) as
		// detail.shown != null ? detail.shown.Name : null. The IL confirms the
		// unguarded detail dereference, the [0, 0.15) key test, the fallback to
		// slot.Data.AttachmentName, and the inequality early-return.
		foreach (EyeDetail detail in eyeDetails)
		{
			float key = FirstKey(animation, detail.slotIndex);
			string target = (key >= 0f && key < 0.15f) ? FirstAttachmentName(animation, detail.slotIndex) : face.Skeleton.Slots.Items[detail.slotIndex].Data.AttachmentName;
			string shownName = detail.shown != null ? detail.shown.Name : null;
			if (target != shownName)
			{
				return true;
			}
		}
		return false;
	}

	private void PlayBlink()
	{
		Animation animation = face.Skeleton.Data.FindAnimation("ToEye/ToEye" + eye.held.Name);
		if (animation != null && Deforms(animation, eye.slotIndex, eye.held))
		{
			PlayTransition(eye, eye.held.Name, false);
		}
	}

	private bool IsCut(Animation animation)
	{
		return parts.TrueForAll(p => FirstKey(animation, p.slotIndex) < 0f);
	}

	private static float[] ShapeOf(Slot slot)
	{
		Attachment attachment = slot.Attachment;
		if (attachment == null)
		{
			return null;
		}
		VertexAttachment vertexAttachment = attachment as VertexAttachment;
		if (vertexAttachment == null)
		{
			return null;
		}
		// IL-confirmed path: slot.Deform.Count > 0 allocates a float[Count] and copies
		// slot.Deform.Items into it.
		if (slot.Deform.Count > 0)
		{
			float[] array = new float[slot.Deform.Count];
			Array.Copy(slot.Deform.Items, array, array.Length);
			return array;
		}
		// HYPOTHESIS: IL loss on the vertex path. The recovered IL loads vertex data
		// fields (VertexAttachment vertices / worldVerticesLength) but the helper call
		// and copy arguments are unresolved, leaving only a float[WorldVerticesLength * 2]
		// allocation and return visible. The null guard on Vertices and the Array.Copy
		// of Vertices into the allocated buffer are inferred from the deform branch and
		// Spine's VertexAttachment layout; the allocation size (WorldVerticesLength * 2)
		// comes from an unimplemented multiply in the IL.
		if (vertexAttachment.Vertices != null)
		{
			float[] array2 = new float[vertexAttachment.WorldVerticesLength * 2];
			Array.Copy(vertexAttachment.Vertices, array2, array2.Length);
			return array2;
		}
		return null;
	}

	private static void SetDeform(Slot slot, float[] deform)
	{
		// HYPOTHESIS: the IL confirms slot.Deform.Resize(len) followed by Array.Copy
		// from deform, but the length/source/destination operands come from lost
		// unmanaged memory loads; the arguments are reconstructed from deform.Length
		// and the ExposedList Items buffer.
		slot.Deform.Resize(deform.Length);
		Array.Copy(deform, 0, slot.Deform.Items, 0, deform.Length);
	}

	private void OnEvent(TrackEntry entry, Spine.Event e)
	{
		// HYPOTHESIS: the IL shows one unimplemented jump-table/indirect branch marker
		// where entry.TimeScale is compared to zero; the branch resolves to skipping
		// the transition call when TimeScale == 0, which is what this condition does.
		Part part;
		if (byEvent.TryGetValue(e.Data.Name, out part) && !string.IsNullOrEmpty(e.String) && entry.TimeScale != 0f)
		{
			PlayTransition(part, e.String, true);
		}
	}

	private void PlayTransition(Part part, string target, bool warnIfMissing)
	{
		part.fadePending = false;
		string text = "To" + part.eventName + "/To" + part.eventName + target;
		Attachment from = part.held;
		if (from == null)
		{
			from = face.Skeleton.Slots.Items[part.slotIndex].Attachment;
		}
		string playName = null;
		if (from != null)
		{
			string withFrom = text + "_from" + from.Name;
			if (face.Skeleton.Data.FindAnimation(withFrom) != null)
			{
				playName = withFrom;
			}
		}
		if (playName == null)
		{
			Animation anim = face.Skeleton.Data.FindAnimation(text);
			if (anim == null && warnIfMissing)
			{
				Debug.LogWarning("[FacePartTransitions] Transition animation not found: " + text);
			}
			if (anim != null && Handles(anim, part.slotIndex, from))
			{
				playName = text;
			}
		}
		if (playName != null)
		{
			TrackEntry e = face.AnimationState.SetAnimation(part.track, playName, false);
			e.MixDuration = 0f;
			e.Complete += done =>
			{
				if (face.AnimationState.GetCurrent(part.track) == done)
				{
					ClearTrack(part.track);
				}
			};
			return;
		}
		if (from != null && from.Name != target)
		{
			Slot slot = face.Skeleton.Slots.Items[part.slotIndex];
			part.pendingFrom = from;
			part.pendingShape = slot.Attachment == from ? ShapeOf(slot) : null;
			part.fadePending = true;
		}
	}

	private void ArmFade(Part part, Attachment from)
	{
		Slot slot = face.Skeleton.Slots.Items[part.slotIndex];
		part.pendingFrom = from;
		part.pendingShape = slot.Attachment == from ? ShapeOf(slot) : null;
		part.fadePending = true;
	}

	private void StartFade(Part part)
	{
		float alpha = 1f;
		if (part.fadeTime >= 0f)
		{
			float k = part.fadeTime / 0.15f;
			part.tailTime = 0f;
			part.ghost = part.tail;
			if (k > 1f)
			{
				k = 1f;
			}
			float tailAlpha = (1f - k) * part.ghostAlpha;
			part.tailAlpha = tailAlpha;
			part.tail = part.ghost;
			alpha = k;
		}
		part.ghostAlpha = alpha;
		part.fadePending = false;
		part.fadeTime = 0f;
		part.ghost.Attachment = part.pendingFrom;
		part.ghost.Deform.Clear(true);
		if (part.pendingShape != null)
		{
			// HYPOTHESIS: IL loss on the pendingShape copy. The IL confirms the Clear,
			// a Resize call and an Array.Copy call, but their size and buffer operands
			// come from lost unmanaged stack/memory loads; the arguments here are
			// reconstructed from pendingShape.Length and the ghost Deform Items buffer.
			part.ghost.Deform.Resize(part.pendingShape.Length);
			Array.Copy(part.pendingShape, 0, part.ghost.Deform.Items, 0, part.pendingShape.Length);
		}
	}

	private void StopFade(Part part)
	{
		if (part.baseAlpha >= 0f)
		{
			Slot slot = face.Skeleton.Slots.Items[part.slotIndex];
			slot.A = part.baseAlpha;
			part.baseAlpha = -1f;
		}
		MoveLast(part.ghost);
		MoveLast(part.tail);
		part.ghost.Attachment = null;
		part.tail.Attachment = null;
		part.fadePending = false;
		part.fadeTime = -1f;
		part.tailTime = -1f;
	}

	private void RestoreFade(Part part)
	{
		if (part.baseAlpha >= 0f)
		{
			Slot slot = face.Skeleton.Slots.Items[part.slotIndex];
			slot.A = part.baseAlpha;
			part.baseAlpha = -1f;
		}
		MoveLast(part.ghost);
		MoveLast(part.tail);
	}

	private void MoveLast(Slot slot)
	{
		Skeleton skeleton = face.Skeleton;
		int num = skeleton.DrawOrder.IndexOf(slot);
		if (num < skeleton.Data.Slots.Count)
		{
			skeleton.DrawOrder.Remove(slot);
			skeleton.DrawOrder.Add(slot);
		}
	}

	private void OnBeforeApply(ISkeletonAnimation animated)
	{
		foreach (EyeDetail detail in eyeDetails)
		{
			if (detail.forced)
			{
				face.Skeleton.Slots.Items[detail.slotIndex].Attachment = detail.real;
			}
		}
		foreach (Part part in parts)
		{
			if (part.baseAlpha >= 0f)
			{
				Slot slot = face.Skeleton.Slots.Items[part.slotIndex];
				slot.A = part.baseAlpha;
				part.baseAlpha = -1f;
			}
			MoveLast(part.ghost);
			MoveLast(part.tail);
			if (part.realDeform != null)
			{
				Slot slot2 = face.Skeleton.Slots.Items[part.slotIndex];
				if (slot2.Attachment == part.shapeOf)
				{
					// HYPOTHESIS: the recovered IL confirms the realDeform null test, the
					// attachment equality test against shapeOf, a Resize call and an
					// Array.Copy call, but the size and buffer arguments are lost to
					// unmanaged memory loads. The arguments are reconstructed from
					// realDeform.Length and the slot Deform Items buffer.
					slot2.Deform.Resize(part.realDeform.Length);
					Array.Copy(part.realDeform, 0, slot2.Deform.Items, 0, part.realDeform.Length);
				}
			}
		}
	}

	private void ClearTrack(int track)
	{
		TrackEntry entry = face.AnimationState.GetCurrent(track);
		if (entry != null && entry.Animation.Name != "<empty>")
		{
			face.AnimationState.SetEmptyAnimation(track, 0f);
		}
	}

	private void OnUpdateLocal(ISkeletonAnimation animated)
	{
		AnimationState state = face.AnimationState;
		Skeleton skeleton = face.Skeleton;
		TrackEntry baseEntry = over;
		if (baseEntry == null)
		{
			baseEntry = state.GetCurrent(0);
		}
		bool inherit = baseEntry != null && Inherits(baseEntry.Animation);
		bool changed = false;
		foreach (Part part in parts)
		{
			bool keyedByOther = false;
			for (int i = 1; i < state.Tracks.Count; i++)
			{
				if (i >= 3 && i < parts.Count + 3)
				{
					continue;
				}
				if (i == 2 && over != null)
				{
					continue;
				}
				TrackEntry other = state.Tracks.Items[i];
				if (other == null)
				{
					continue;
				}
				float otherKey = FirstKey(other.Animation, part.slotIndex);
				if (otherKey >= 0f && other.AnimationTime >= otherKey)
				{
					keyedByOther = true;
					break;
				}
			}
			if (keyedByOther)
			{
				continue;
			}
			bool keyed;
			TrackEntry cur = state.GetCurrent(part.track);
			// IL-confirmed: cur is tested for null with a normal branch, then
			// cur.Animation.Name is dereferenced unguarded (no Animation null guard).
			if (cur != null && cur.Animation.Name != "<empty>")
			{
				float key = FirstKey(cur.Animation, part.slotIndex);
				keyed = key >= 0f && cur.AnimationTime >= key;
			}
			else if (inherit)
			{
				if (baseEntry != null)
				{
					float key = FirstKey(baseEntry.Animation, part.slotIndex);
					keyed = key >= 0f && baseEntry.AnimationTime >= key;
				}
				else
				{
					keyed = false;
				}
			}
			else
			{
				keyed = true;
			}
			if (keyed || part.held == null)
			{
				if (part.fadePending)
				{
					Slot slot = skeleton.Slots.Items[part.slotIndex];
					if (slot.Attachment != part.held)
					{
						StartFade(part);
					}
				}
				Slot slot2 = skeleton.Slots.Items[part.slotIndex];
				part.held = slot2.Attachment;
			}
			else
			{
				Slot slot3 = skeleton.Slots.Items[part.slotIndex];
				if (slot3.Attachment != part.held)
				{
					slot3.Attachment = part.held;
					changed = true;
				}
			}
		}
		if (changed)
		{
			foreach (Part part2 in parts)
			{
				TrackEntry cur2 = state.GetCurrent(part2.track);
				// IL-confirmed: cur2 null is a normal branch; cur2.Animation.Name is
				// dereferenced unguarded (no Animation null guard).
				if (cur2 != null && cur2.Animation.Name != "<empty>")
				{
					Animation anim = cur2.Animation;
					float t = cur2.AnimationTime;
					anim.Apply(skeleton, t, t, false, null, 1f, MixBlend.Setup, MixDirection.In);
				}
			}
		}
		if (holdEyeDetails)
		{
			// HYPOTHESIS: IL loss on the eye/IsTransitioning test. The recovered IL
			// loads eye and face.AnimationState and has an unresolved memory-load
			// marker at the IsTransitioning inline site, so the eye null guard and the
			// IsTransitioning(eye) call are reconstructed from the helper body and the
			// surrounding IL structure; the rest of this block is IL-confirmed.
			if (eye == null || !IsTransitioning(eye))
			{
				holdEyeDetails = false;
			}
			else
			{
				TrackEntry eyeEntry = state.GetCurrent(eye.track);
				if (eyeEntry != null)
				{
					float eyeKey = FirstKey(eyeEntry.Animation, eye.slotIndex);
					if (eyeKey >= 0f && eyeEntry.AnimationTime >= eyeKey)
					{
						holdEyeDetails = false;
					}
				}
			}
		}
		foreach (EyeDetail detail in eyeDetails)
		{
			Slot slot = skeleton.Slots.Items[detail.slotIndex];
			bool swap = false;
			if (baseEntry != null)
			{
				float key = FirstKey(baseEntry.Animation, detail.slotIndex);
				if (key >= 0f && key < 0.15f)
				{
					float key2 = FirstKey(baseEntry.Animation, detail.slotIndex);
					if (key2 >= 0f)
					{
						swap = baseEntry.AnimationTime - key2 != 0f;
					}
				}
			}
			if (swap)
			{
				if (slot.Attachment != detail.shown)
				{
					detail.real = slot.Attachment;
					detail.forced = true;
					slot.Attachment = detail.shown;
				}
			}
			detail.shown = slot.Attachment;
		}
		foreach (Part part3 in parts)
		{
			if (part3.shape == null)
			{
				continue;
			}
			Slot slot = skeleton.Slots.Items[part3.slotIndex];
			if (!part3.fadePending)
			{
				part3.shapeTime += Time.deltaTime;
			}
			float dur = 0f;
			if (IsTransitioning(part3))
			{
				TrackEntry entry = state.GetCurrent(part3.track);
				dur = FirstKey(entry.Animation, part3.slotIndex);
			}
			if (!(dur > 0f))
			{
				dur = 2f / 15f;
			}
			float w = 1f - part3.shapeTime / dur;
			if (slot.Attachment == part3.shapeOf && w > 0f)
			{
				float[] shape = ShapeOf(slot);
				if (shape != null && shape.Length == part3.shape.Length)
				{
					if (part3.realDeform == null)
					{
						// HYPOTHESIS: IL loss at the realDeform save. The IL confirms the
						// realDeform field store and a new float[] allocation guarded by a
						// null test, but the array-size/copy operands are destroyed by an
						// unresolved helper call and bogus inlined member accesses; the
						// float[shape.Length] allocation and copy of shape are inferred.
						part3.realDeform = new float[shape.Length];
						Array.Copy(shape, part3.realDeform, shape.Length);
					}
					if (!part3.shapeIsOffset)
					{
						for (int j = 0; j < part3.shape.Length; j++)
						{
							part3.shape[j] -= shape[j];
						}
						part3.shapeIsOffset = true;
					}
					for (int k = 0; k < shape.Length; k++)
					{
						shape[k] += w * part3.shape[k];
					}
					SetDeform(slot, shape);
				}
				else
				{
					part3.shape = null;
				}
			}
			else
			{
				part3.shape = null;
			}
		}
		foreach (Part part4 in parts)
		{
			Slot slot = skeleton.Slots.Items[part4.slotIndex];
			if (part4.fadeTime >= 0f)
			{
				part4.fadeTime += Time.deltaTime;
				float k2 = part4.fadeTime / 0.15f;
				if (k2 < 1f)
				{
					float a = (1f - k2) * part4.ghostAlpha;
					Overlay(skeleton.DrawOrder, slot, part4.ghost, a);
				}
				else
				{
					part4.fadeTime = -1f;
					part4.ghost.Attachment = null;
				}
			}
			if (part4.tailTime >= 0f)
			{
				part4.tailTime += Time.deltaTime;
				float k3 = part4.tailTime / 0.15f;
				float a2 = (1f - k3) * part4.tailAlpha;
				if (a2 > 0f)
				{
					Overlay(skeleton.DrawOrder, slot, part4.tail, a2);
				}
				else
				{
					part4.tailTime = -1f;
					part4.tail.Attachment = null;
				}
			}
		}
	}

	private static void Overlay(ExposedList<Slot> order, Slot slot, Slot over, float alpha)
	{
		over.R = slot.R;
		over.G = slot.G;
		over.A = alpha;
		over.B = slot.B;
		order.Remove(over);
		order.Insert(order.IndexOf(slot) + 1, over);
	}

	private bool HasKeyed(TrackEntry entry, int slotIndex)
	{
		if (entry == null)
		{
			return false;
		}
		float key = FirstKey(entry.Animation, slotIndex);
		return key >= 0f && entry.AnimationTime >= key;
	}

	private bool KeyedByOtherTrack(AnimationState state, int slotIndex)
	{
		for (int i = 1; i < state.Tracks.Count; i++)
		{
			if (i >= 3 && i < parts.Count + 3)
			{
				continue;
			}
			if (i == 2 && over != null)
			{
				continue;
			}
			TrackEntry entry = state.Tracks.Items[i];
			if (entry == null)
			{
				continue;
			}
			float key = FirstKey(entry.Animation, slotIndex);
			if (key < 0f)
			{
				continue;
			}
			if (entry.AnimationTime >= key)
			{
				return true;
			}
		}
		return false;
	}

	private float FirstKey(Animation animation, int slotIndex)
	{
		(Animation, int) key = (animation, slotIndex);
		float value;
		if (firstKeyCache.TryGetValue(key, out value))
		{
			return value;
		}
		float result = -1f;
		// IL-confirmed: animation and animation.Timelines are dereferenced without a
		// graceful null branch (both null tests branch to the fault path); the earlier
		// revision's null guard is removed to match. HYPOTHESIS: the loop body is
		// reconstructed from lost unmanaged memory loads. The IL confirms the
		// AttachmentTimeline type test, the SlotIndex comparison, and an array element
		// load guarded by length and bounds checks; the element is mapped to Frames[0]
		// from the Spine AttachmentTimeline layout, and the default result of -1 is
		// IL-confirmed.
		foreach (Timeline timeline in animation.Timelines)
		{
			AttachmentTimeline attachmentTimeline = timeline as AttachmentTimeline;
			if (attachmentTimeline != null && attachmentTimeline.SlotIndex == slotIndex)
			{
				result = attachmentTimeline.Frames[0];
				break;
			}
		}
		firstKeyCache[key] = result;
		return result;
	}

	private static bool Handles(Animation animation, int slotIndex, Attachment attachment)
	{
		if (attachment == null)
		{
			return false;
		}
		if (Deforms(animation, slotIndex, attachment))
		{
			return true;
		}
		// IL-confirmed: animation and animation.Timelines are dereferenced without a
		// graceful null branch (the IL null path faults); the earlier revision's
		// animation/Timelines null guard is removed to match. The loop skips null
		// timeline entries and matches AttachmentTimeline.SlotIndex plus the
		// attachment name via Array.IndexOf(AttachmentNames, attachment.Name).
		foreach (Timeline timeline in animation.Timelines)
		{
			AttachmentTimeline attachmentTimeline = timeline as AttachmentTimeline;
			if (attachmentTimeline != null && attachmentTimeline.SlotIndex == slotIndex && Array.IndexOf(attachmentTimeline.AttachmentNames, attachment.Name) >= 0)
			{
				return true;
			}
		}
		return false;
	}

	private static bool Deforms(Animation animation, int slotIndex, Attachment attachment)
	{
		if (attachment == null)
		{
			return false;
		}
		VertexAttachment vertexAttachment = attachment as VertexAttachment;
		if (vertexAttachment == null)
		{
			return false;
		}
		// IL-confirmed: animation and animation.Timelines are dereferenced without a
		// graceful null branch (the IL null path faults); the earlier revision's
		// animation/Timelines null guard is removed to match. HYPOTHESIS: the field
		// comparison at the end of the loop is recovered from lost unmanaged memory
		// loads (offset +0x30 on the timeline versus offset +0x20 on the attachment);
		// it is mapped to DeformTimeline.Attachment == VertexAttachment.TimelineAttachment,
		// the only comparison of that shape in Spine's DeformTimeline layout.
		foreach (Timeline timeline in animation.Timelines)
		{
			DeformTimeline deformTimeline = timeline as DeformTimeline;
			if (deformTimeline != null && deformTimeline.SlotIndex == slotIndex && deformTimeline.Attachment == vertexAttachment.TimelineAttachment)
			{
				return true;
			}
		}
		return false;
	}

	private static string FirstAttachmentName(Animation animation, int slotIndex)
	{
		// IL-confirmed: AttachmentTimeline is matched by type and SlotIndex, and
		// AttachmentNames.Length is read through an unguarded dereference. No graceful
		// animation/Timelines null branch exists in the IL (the start of the enumerator
		// is an unresolved helper call), so the earlier revision's null guard is removed.
		// HYPOTHESIS: the returned element is inferred. The recovered IL loses the
		// field load for AttachmentNames[0] and instead returns Animation.timelineIds
		// at the same return site; AttachmentNames[0] is reconstructed by symmetry with
		// FirstKey (Frames[0]) and Handles (AttachmentNames via Array.IndexOf), and the
		// null result when no matching timeline/frame exists is IL-confirmed.
		foreach (Timeline timeline in animation.Timelines)
		{
			AttachmentTimeline attachmentTimeline = timeline as AttachmentTimeline;
			if (attachmentTimeline != null && attachmentTimeline.SlotIndex == slotIndex)
			{
				if (attachmentTimeline.AttachmentNames.Length > 0)
				{
					return attachmentTimeline.AttachmentNames[0];
				}
			}
		}
		return null;
	}

	public FacePartTransitions()
	{
	}
}
