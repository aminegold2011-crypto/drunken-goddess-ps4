using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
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

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass27_0
	{
		public FacePartTransitions _003C_003E4__this;

		public Animation animation;

		internal bool _003CIsCut_003Eb__0(Part p)
		{
			if (p == null || _003C_003E4__this == null)
			{
				return false;
			}
			return _003C_003E4__this.FirstKey(animation, p.slotIndex) < 0f;
		}
	}

	private const int FirstTrack = 3;

	private const int OverTrack = 2;

	private SkeletonGraphic face;

	private TrackEntry over;

	private Part eye;

	private bool holdEyeDetails;

	private readonly List<EyeDetail> eyeDetails;

	private readonly List<Part> parts;

	private readonly Dictionary<string, Part> byEvent;

	private readonly Dictionary<(Animation, int), float> firstKeyCache;

	public string OverName
	{
		get
		{
			// HYPOTHESIS: returns the name of the active over-track animation.
			if (over == null)
			{
				return null;
			}
			Animation animation = over.Animation;
			if (animation == null)
			{
				return null;
			}
			string name = animation.Name;
			return string.IsNullOrEmpty(name) ? null : name;
		}
	}

	public void Init(SkeletonGraphic skeleton)
	{
		face = skeleton;
		if (face == null)
		{
			return;
		}
		if (face.Skeleton == null || face.AnimationState == null)
		{
			return;
		}
		Skeleton skel = face.Skeleton;
		SkeletonData data = skel.Data;
		if (data == null)
		{
			return;
		}
		string[] eventNames = new string[3] { "Eye", "Eyebrow", "Mouth" };
		for (int i = 0; i < eventNames.Length; i++)
		{
			string eventName = eventNames[i];
			if (eventName == null)
			{
				continue;
			}
			SlotData slotData = data.FindSlot(eventName.ToLowerInvariant());
			if (slotData == null)
			{
				continue;
			}
			Part part = new Part();
			part.fadeTime = -1f;
			part.tailTime = -1f;
			part.baseAlpha = -1f;
			part.eventName = eventName;
			part.slotIndex = slotData.Index;
			part.track = parts.Count + FirstTrack;
			parts.Add(part);
			byEvent[eventName] = part;
		}
		if (parts.Count == 0)
		{
			return;
		}
		if (byEvent.TryGetValue("Eye", out Part eyePart))
		{
			eye = eyePart;
			if (eye.slotIndex >= 0 && eye.slotIndex < data.Slots.Count)
			{
				SlotData eyeSlotData = data.Slots.Items[eye.slotIndex];
				// HYPOTHESIS: eye detail slots are the other slots sharing the eye slot's bone.
				for (int j = 0; j < data.Slots.Count; j++)
				{
					SlotData slotData2 = data.Slots.Items[j];
					if (slotData2 == null)
					{
						continue;
					}
					if (slotData2.Index == eye.slotIndex)
					{
						continue;
					}
					if (eyeSlotData != null && slotData2.BoneData != eyeSlotData.BoneData)
					{
						continue;
					}
					EyeDetail eyeDetail = new EyeDetail();
					eyeDetail.slotIndex = slotData2.Index;
					if (skel.Slots != null && eyeDetail.slotIndex >= 0 && eyeDetail.slotIndex < skel.Slots.Count)
					{
						Slot slot = skel.Slots.Items[eyeDetail.slotIndex];
						if (slot != null)
						{
							// HYPOTHESIS: `shown` is seeded from the slot's current attachment
							// (raw line 365); `real` is seeded identically because the damaged
							// raw line that follows (`eyeDetail + 24`) is ambiguous.
							eyeDetail.shown = slot.Attachment;
							eyeDetail.real = slot.Attachment;
						}
					}
					eyeDetails.Add(eyeDetail);
				}
			}
		}
		if (skel.Slots != null)
		{
			for (int k = 0; k < parts.Count; k++)
			{
				Part part2 = parts[k];
				if (part2.slotIndex < 0 || part2.slotIndex >= skel.Slots.Count)
				{
					continue;
				}
				Slot slot2 = skel.Slots.Items[part2.slotIndex];
				if (slot2 == null)
				{
					continue;
				}
				part2.ghost = AddSlot(slot2, "_fadeOut");
				part2.tail = AddSlot(slot2, "_fadeTail");
			}
		}
		AnimationState state = face.AnimationState;
		state.Event += OnEvent;
		state.Start += OnStart;
		face.BeforeApply += OnBeforeApply;
		face.UpdateLocal += OnUpdateLocal;
	}

	private Slot AddSlot(Slot slot, string suffix)
	{
		if (face == null || face.Skeleton == null || face.Skeleton.Slots == null || slot == null || slot.Data == null)
		{
			return null;
		}
		Skeleton skel = face.Skeleton;
		SlotData data = slot.Data;
		SlotData slotData = new SlotData(skel.Slots.Count, data.Name + suffix, data.BoneData);
		slotData.BlendMode = data.BlendMode;
		Slot slot2 = new Slot(slotData, slot.Bone);
		skel.Slots.Add(slot2);
		skel.DrawOrder.Add(slot2);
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
		if (entry == null || entry.TrackIndex != 0)
		{
			return;
		}
		Animation next = entry.Animation;
		Animation previous = entry.MixingFrom != null ? entry.MixingFrom.Animation : null;
		if (over != null)
		{
			if (next != null && next.Name.StartsWith("2-1/") && !next.Name.EndsWith("_Asleep"))
			{
				return;
			}
			previous = over.Animation;
			over = null;
			if (face != null && face.AnimationState != null)
			{
				face.AnimationState.SetEmptyAnimation(OverTrack, 0f);
			}
		}
		// HYPOTHESIS: cut transitions skip blending and fade handling.
		bool cut;
		if (previous != null && next != null && !IsCut(previous) && !IsCut(next))
		{
			cut = previous.Name.StartsWith("2-1/") && next.Name.StartsWith("2-1/");
			if (!cut && !previous.Name.StartsWith("New/"))
			{
				entry.MixDuration = 2f / 15f;
			}
		}
		else
		{
			cut = true;
		}
		StartTransitions(next, cut);
	}

	public void PlayOver(string animName, bool loop)
	{
		if (face == null || face.Skeleton == null || face.AnimationState == null)
		{
			return;
		}
		Animation animation = face.Skeleton.Data.FindAnimation(animName);
		if (animation != null)
		{
			over = face.AnimationState.SetAnimation(OverTrack, animation, loop);
			StartTransitions(animation, cut: false);
		}
	}

	public void EndOver()
	{
		if (over != null)
		{
			over = null;
			if (face != null && face.AnimationState != null)
			{
				face.AnimationState.SetEmptyAnimation(OverTrack, 0f);
				TrackEntry current = face.AnimationState.GetCurrent(0);
				if (current != null)
				{
					StartTransitions(current.Animation, cut: false);
				}
			}
		}
	}

	private void StopOver()
	{
		over = null;
		if (face != null && face.AnimationState != null)
		{
			face.AnimationState.SetEmptyAnimation(OverTrack, 0f);
		}
	}

	private static bool Inherits(Animation animation)
	{
		if (animation == null || animation.Name == null)
		{
			return false;
		}
		if (animation.Name.StartsWith("New/"))
		{
			return true;
		}
		return animation.Name.EndsWith("/WakeUp_Angry");
	}

	private void StartTransitions(Animation animation, bool cut)
	{
		bool inherits = Inherits(animation);
		holdEyeDetails = false;
		if (parts == null)
		{
			return;
		}
		for (int i = 0; i < parts.Count; i++)
		{
			Part part = parts[i];
			if (part == null)
			{
				continue;
			}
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
			Slot slot = GetSlot(part.slotIndex);
			if (slot == null)
			{
				continue;
			}
			if (slot.Attachment == part.held)
			{
				part.shapeOf = part.held;
				part.shape = ShapeOf(slot);
				part.shapeIsOffset = false;
				part.shapeTime = 0f;
			}
			string target = FirstAttachmentName(animation, part.slotIndex);
			if (target == null && !inherits)
			{
				// HYPOTHESIS: when the animation has no attachment key for this slot
				// (FirstKey < 0), the transition target is the slot's setup attachment.
				float first = FirstKey(animation, part.slotIndex);
				if (first < 0f && slot.Data != null)
				{
					target = slot.Data.AttachmentName;
				}
			}
			bool transitioned = false;
			if (target != null && target != part.held.Name)
			{
				PlayTransition(part, target, warnIfMissing: false);
				transitioned = true;
			}
			if (!transitioned && part == eye && EyeDetailsChange(animation))
			{
				PlayBlink();
			}
			if (part == eye)
			{
				holdEyeDetails = IsTransitioning(part);
			}
		}
	}

	private bool IsTransitioning(Part part)
	{
		if (face == null || face.AnimationState == null || part == null)
		{
			return false;
		}
		TrackEntry current = face.AnimationState.GetCurrent(part.track);
		if (current == null)
		{
			return false;
		}
		Animation animation = current.Animation;
		return animation != null && animation.Name != "<empty>";
	}

	private bool KeyedAtStart(Animation animation, int slotIndex)
	{
		float first = FirstKey(animation, slotIndex);
		if (first < 0f)
		{
			return false;
		}
		bool flag = 0.15f < first;
		float flagValue = 0.15f - first;
		bool flag2 = flagValue == 0f;
		return !flag && !flag2;
	}

	private bool EyeDetailsChange(Animation animation)
	{
		if (eyeDetails == null)
		{
			return false;
		}
		for (int i = 0; i < eyeDetails.Count; i++)
		{
			EyeDetail detail = eyeDetails[i];
			if (detail == null)
			{
				continue;
			}
			string target;
			float first = FirstKey(animation, detail.slotIndex);
			if (first >= 0f && first < 0.15f)
			{
				target = FirstAttachmentName(animation, detail.slotIndex);
			}
			else
			{
				Slot slot = GetSlot(detail.slotIndex);
				target = slot != null && slot.Data != null ? slot.Data.AttachmentName : null;
			}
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
		if (face == null || face.Skeleton == null || eye == null)
		{
			return;
		}
		Skeleton skeleton = face.Skeleton;
		Attachment held = eye.held;
		if (held == null)
		{
			return;
		}
		string animationName = "ToEye/ToEye" + held.Name;
		Animation animation = skeleton.Data.FindAnimation(animationName);
		if (animation != null && Deforms(animation, eye.slotIndex, eye.held))
		{
			PlayTransition(eye, eye.held.Name, warnIfMissing: false);
		}
	}

	private bool IsCut(Animation animation)
	{
		_003C_003Ec__DisplayClass27_0 display = new _003C_003Ec__DisplayClass27_0();
		display._003C_003E4__this = this;
		display.animation = animation;
		return parts.TrueForAll(display._003CIsCut_003Eb__0);
	}

	private static float[] ShapeOf(Slot slot)
	{
		if (slot == null)
		{
			return null;
		}
		Attachment attachment = slot.Attachment;
		if (!(attachment is VertexAttachment))
		{
			return null;
		}
		ExposedList<float> deform = slot.Deform;
		if (deform == null)
		{
			return null;
		}
		float[] array = new float[deform.Count];
		if (deform.Count > 0 && deform.Items != null)
		{
			Array.Copy(deform.Items, array, array.Length);
		}
		return array;
	}

	private static void SetDeform(Slot slot, float[] deform)
	{
		if (slot == null || deform == null)
		{
			return;
		}
		slot.Deform.Resize(deform.Length);
		Array.Copy(deform, slot.Deform.Items, deform.Length);
	}

	private void OnEvent(TrackEntry entry, Spine.Event e)
	{
		if (e == null || e.Data == null || byEvent == null)
		{
			return;
		}
		if (!byEvent.TryGetValue(e.Data.Name, out Part part) || string.IsNullOrEmpty(e.String))
		{
			return;
		}
		bool paused = entry != null && entry.TimeScale == 0f;
		if (!paused)
		{
			PlayTransition(part, e.String, warnIfMissing: true);
		}
	}

	private void PlayTransition(Part part, string target, bool warnIfMissing)
	{
		if (part == null || face == null || face.Skeleton == null || face.AnimationState == null)
		{
			return;
		}
		part.fadePending = false;
		string baseName = "To" + part.eventName + "/To" + part.eventName + target;
		Attachment from = part.held;
		if (from == null)
		{
			Slot slot = GetSlot(part.slotIndex);
			from = slot != null ? slot.Attachment : null;
		}
		string animationName = null;
		if (from != null)
		{
			string fromAnimationName = baseName + "_from" + from.Name;
			if (face.Skeleton.Data.FindAnimation(fromAnimationName) != null)
			{
				animationName = fromAnimationName;
			}
		}
		if (animationName == null)
		{
			Animation animation = face.Skeleton.Data.FindAnimation(baseName);
			if (animation == null)
			{
				if (warnIfMissing)
				{
					Debug.LogWarning("[FacePartTransitions] Transition animation not found: " + baseName);
				}
			}
			else if (Handles(animation, part.slotIndex, from))
			{
				animationName = baseName;
			}
		}
		if (animationName == null)
		{
			if (from != null && from.Name != target)
			{
				Slot slot2 = GetSlot(part.slotIndex);
				part.pendingFrom = from;
				part.pendingShape = slot2 != null && slot2.Attachment == from ? ShapeOf(slot2) : null;
				part.fadePending = true;
			}
			return;
		}
		AnimationState state = face.AnimationState;
		TrackEntry trackEntry = state.SetAnimation(part.track, animationName, loop: false);
		trackEntry.MixDuration = 0f;
		trackEntry.Complete += delegate(TrackEntry done)
		{
			if (face != null && face.AnimationState != null && face.AnimationState.GetCurrent(part.track) == done)
			{
				ClearTrack(part.track);
			}
		};
	}

	private void ArmFade(Part part, Attachment from)
	{
		Slot slot = GetSlot(part.slotIndex);
		if (slot == null)
		{
			return;
		}
		part.pendingFrom = from;
		part.pendingShape = slot.Attachment != from ? null : ShapeOf(slot);
		part.fadePending = true;
	}

	private void StartFade(Part part)
	{
		bool alreadyFading = !(part.fadeTime < 0f);
		float ghostAlpha = 1f;
		if (alreadyFading)
		{
			float progress = part.fadeTime / 0.15f;
			part.tailTime = 0f;
			// HYPOTHESIS: rotate the in-progress ghost slot into the tail slot.
			Slot previousGhost = part.ghost;
			part.ghost = part.tail;
			part.tail = previousGhost;
			if (progress > 1f)
			{
				progress = 1f;
			}
			float remaining = 1f - progress;
			part.tailAlpha = remaining * part.ghostAlpha;
			ghostAlpha = progress;
		}
		part.ghostAlpha = ghostAlpha;
		part.fadePending = false;
		part.fadeTime = 0f;
		if (part.ghost == null)
		{
			return;
		}
		part.ghost.Attachment = part.pendingFrom;
		part.ghost.Deform.Clear();
		if (part.pendingShape != null)
		{
			SetDeform(part.ghost, part.pendingShape);
		}
	}

	private void StopFade(Part part)
	{
		if (part == null)
		{
			return;
		}
		if (!(part.baseAlpha < 0f))
		{
			Slot slot = GetSlot(part.slotIndex);
			if (slot != null)
			{
				slot.A = part.baseAlpha;
			}
			part.baseAlpha = -1f;
		}
		MoveLast(part.ghost);
		MoveLast(part.tail);
		if (part.ghost != null)
		{
			part.ghost.Attachment = null;
		}
		if (part.tail != null)
		{
			part.tail.Attachment = null;
		}
		part.fadePending = false;
		part.fadeTime = -1f;
		part.tailTime = -1f;
	}

	private void RestoreFade(Part part)
	{
		if (part == null)
		{
			return;
		}
		if (!(part.baseAlpha < 0f))
		{
			Slot slot = GetSlot(part.slotIndex);
			if (slot != null)
			{
				slot.A = part.baseAlpha;
			}
			part.baseAlpha = -1f;
		}
		MoveLast(part.ghost);
		MoveLast(part.tail);
	}

	private void MoveLast(Slot slot)
	{
		if (slot == null || face == null || face.Skeleton == null || face.Skeleton.Data == null)
		{
			return;
		}
		Skeleton skeleton = face.Skeleton;
		ExposedList<Slot> drawOrder = skeleton.DrawOrder;
		int index = drawOrder.IndexOf(slot);
		// HYPOTHESIS: matches the damaged `index < Data.Slots.Count` IL test
		// (Remove is a no-op when the slot is absent, Add then appends it).
		if (index < skeleton.Data.Slots.Count)
		{
			drawOrder.Remove(slot);
			drawOrder.Add(slot);
		}
	}

	private void OnBeforeApply(ISkeletonAnimation animated)
	{
		if (face == null || face.Skeleton == null)
		{
			return;
		}
		if (eyeDetails != null)
		{
			for (int i = 0; i < eyeDetails.Count; i++)
			{
				EyeDetail detail = eyeDetails[i];
				if (detail == null)
				{
					continue;
				}
				if (detail.forced)
				{
					Slot slot = GetSlot(detail.slotIndex);
					if (slot != null)
					{
						// HYPOTHESIS: restore the attachment the active animation set
						// (`real`) before that animation is applied again.
						slot.Attachment = detail.real;
					}
					detail.forced = false;
				}
			}
		}
		if (parts == null)
		{
			return;
		}
		for (int j = 0; j < parts.Count; j++)
		{
			Part part = parts[j];
			if (part == null)
			{
				continue;
			}
			Slot slot2 = GetSlot(part.slotIndex);
			if (slot2 == null)
			{
				continue;
			}
			if (!(part.baseAlpha < 0f))
			{
				// HYPOTHESIS: restore the real slot alpha before each animation apply.
				slot2.A = part.baseAlpha;
				part.baseAlpha = -1f;
			}
			MoveLast(part.ghost);
			MoveLast(part.tail);
			if (part.realDeform == null)
			{
				continue;
			}
			if (slot2.Attachment == part.shapeOf)
			{
				SetDeform(slot2, part.realDeform);
			}
			if (part.shape == null)
			{
				part.realDeform = null;
			}
		}
	}

	private void ClearTrack(int track)
	{
		if (face == null || face.AnimationState == null)
		{
			return;
		}
		AnimationState state = face.AnimationState;
		TrackEntry current = state.GetCurrent(track);
		if (current != null && current.Animation != null && current.Animation.Name != "<empty>")
		{
			state.SetEmptyAnimation(track, 0f);
		}
	}

	private void OnUpdateLocal(ISkeletonAnimation animated)
	{
		if (face == null || face.Skeleton == null || face.AnimationState == null)
		{
			return;
		}
		AnimationState animationState = face.AnimationState;
		Skeleton skeleton = face.Skeleton;
		TrackEntry activeEntry = over != null ? over : animationState.GetCurrent(0);
		bool inherits = activeEntry != null && activeEntry.Animation != null && Inherits(activeEntry.Animation);

		// 1. Restore held attachments for parts whose slots are not keyed by an active track.
		bool attachmentChanged = false;
		if (parts != null)
		{
			for (int i = 0; i < parts.Count; i++)
			{
				Part part = parts[i];
				if (part == null)
				{
					continue;
				}
				Slot slot = GetSlot(part.slotIndex);
				if (slot == null)
				{
					continue;
				}
				if (KeyedByOtherTrack(animationState, part.slotIndex))
				{
					continue;
				}
				bool ownKeyed = false;
				TrackEntry ownEntry = animationState.GetCurrent(part.track);
				if (ownEntry != null && ownEntry.Animation != null && ownEntry.Animation.Name != "<empty>")
				{
					float key = FirstKey(ownEntry.Animation, part.slotIndex);
					if (key >= 0f && ownEntry.AnimationTime >= key)
					{
						ownKeyed = true;
					}
				}
				else if (inherits && activeEntry != null)
				{
					float key2 = FirstKey(activeEntry.Animation, part.slotIndex);
					if (key2 >= 0f && activeEntry.AnimationTime >= key2)
					{
						ownKeyed = true;
					}
				}
				if (!ownKeyed && part.held != null && slot.Attachment != part.held)
				{
					slot.Attachment = part.held;
					attachmentChanged = true;
				}
				if (part.fadePending && slot.Attachment != part.held)
				{
					StartFade(part);
				}
				part.held = slot.Attachment;
			}
		}

		// 2. Replay own transition track when a held attachment was restored.
		if (attachmentChanged && parts != null)
		{
			for (int i = 0; i < parts.Count; i++)
			{
				Part part = parts[i];
				if (part == null)
				{
					continue;
				}
				TrackEntry entry = animationState.GetCurrent(part.track);
				if (entry == null || entry.Animation == null || entry.Animation.Name == "<empty>")
				{
					continue;
				}
				float time = entry.AnimationTime;
				// HYPOTHESIS: replay the transition animation at its current time after restoring the attachment.
				entry.Animation.Apply(skeleton, time, time, false, null, 1f, MixBlend.Setup, MixDirection.In);
			}
		}

		// 3. Release the eye-details hold once the eye transition key is reached.
		if (holdEyeDetails && eye != null)
		{
			TrackEntry eyeEntry = animationState.GetCurrent(eye.track);
			if (eyeEntry != null && eyeEntry.Animation != null && eyeEntry.Animation.Name != "<empty>")
			{
				float key = FirstKey(eyeEntry.Animation, eye.slotIndex);
				if (key >= 0f && eyeEntry.AnimationTime >= key)
				{
					holdEyeDetails = false;
				}
			}
		}

		// 4. Eye detail slots.
		if (eyeDetails != null)
		{
			for (int i = 0; i < eyeDetails.Count; i++)
			{
				EyeDetail detail = eyeDetails[i];
				if (detail == null)
				{
					continue;
				}
				Slot detailSlot = GetSlot(detail.slotIndex);
				if (detailSlot == null)
				{
					continue;
				}
				// HYPOTHESIS: `owned` mirrors the damaged raw flag47 computation. The
				// active face animation owns a detail slot when its first key is in
				// [0, 0.15s) (KeyedAtStart) or when it is exactly at that first key frame.
				bool owned = false;
				if (activeEntry != null && activeEntry.Animation != null)
				{
					float key = FirstKey(activeEntry.Animation, detail.slotIndex);
					if (key >= 0f)
					{
						owned = key < 0.15f;
						if (!owned)
						{
							owned = activeEntry.AnimationTime == key;
						}
					}
				}
				if (!owned)
				{
					Attachment attachment = detailSlot.Attachment;
					if (attachment != detail.shown)
					{
						// HYPOTHESIS: the animation changed this eye-detail slot while it
						// is not owned; remember its attachment in `real`, force the slot
						// back to `shown`, and restore `real` in OnBeforeApply.
						detail.real = attachment;
						detail.forced = true;
						detailSlot.Attachment = detail.shown;
					}
				}
				else
				{
					detail.shown = detailSlot.Attachment;
				}
			}
		}

		// 5. Shape (deform) transitions.
		if (parts != null)
		{
			for (int i = 0; i < parts.Count; i++)
			{
				Part part = parts[i];
				if (part == null || part.shape == null)
				{
					continue;
				}
				Slot slot = GetSlot(part.slotIndex);
				if (slot == null)
				{
					continue;
				}
				if (!part.fadePending)
				{
					part.shapeTime += Time.deltaTime;
				}
				float duration = 0f;
				if (IsTransitioning(part))
				{
					TrackEntry cur = animationState.GetCurrent(part.track);
					if (cur != null && cur.Animation != null)
					{
						duration = FirstKey(cur.Animation, part.slotIndex);
					}
				}
				if (!(duration > 0f))
				{
					duration = 2f / 15f;
				}
				float remaining = 1f - part.shapeTime / duration;
				if (slot.Attachment == part.shapeOf && remaining > 0f)
				{
					float[] baseShape = ShapeOf(slot);
					if (baseShape != null && part.shape != null && baseShape.Length == part.shape.Length)
					{
						if (part.realDeform == null)
						{
							// HYPOTHESIS: remember the unmodified deform so it can be restored.
							part.realDeform = (float[])baseShape.Clone();
						}
						if (!part.shapeIsOffset)
						{
							for (int j = 0; j < baseShape.Length; j++)
							{
								part.shape[j] -= baseShape[j];
							}
							part.shapeIsOffset = true;
						}
						for (int k = 0; k < baseShape.Length; k++)
						{
							baseShape[k] += remaining * part.shape[k];
						}
						SetDeform(slot, baseShape);
						continue;
					}
				}
				part.shape = null;
			}
		}

		// 6. Ghost / tail fades.
		if (parts != null)
		{
			for (int i = 0; i < parts.Count; i++)
			{
				Part part = parts[i];
				if (part == null)
				{
					continue;
				}
				Slot slot = GetSlot(part.slotIndex);
				if (slot == null || part.ghost == null || part.tail == null)
				{
					continue;
				}
				if (part.fadeTime >= 0f)
				{
					part.fadeTime += Time.deltaTime;
					float t = part.fadeTime / 0.15f;
					if (t < 1f)
					{
						float alpha = (1f - t) * part.ghostAlpha;
						Overlay(skeleton.DrawOrder, slot, part.ghost, alpha);
					}
					else
					{
						part.fadeTime = -1f;
						part.ghost.Attachment = null;
					}
				}
				if (part.tailTime >= 0f)
				{
					part.tailTime += Time.deltaTime;
					float t2 = part.tailTime / 0.15f;
					float tailAlpha = (1f - t2) * part.tailAlpha;
					if (tailAlpha > 0f)
					{
						Overlay(skeleton.DrawOrder, slot, part.tail, tailAlpha);
					}
					else
					{
						part.tailTime = -1f;
						part.tail.Attachment = null;
					}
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
		int index = order.IndexOf(slot) + 1;
		order.Insert(index, over);
	}

	private bool HasKeyed(TrackEntry entry, int slotIndex)
	{
		if (entry != null)
		{
			float num = FirstKey(entry.Animation, slotIndex);
			if (num < 0f)
			{
				return false;
			}
			return !(entry.AnimationTime < num);
		}
		return false;
	}

	private bool KeyedByOtherTrack(AnimationState state, int slotIndex)
	{
		if (state == null || state.Tracks == null)
		{
			return false;
		}
		ExposedList<TrackEntry> tracks = state.Tracks;
		int partTrackLimit = (parts != null ? parts.Count : 0) + FirstTrack;
		for (int track = 1; track < tracks.Count; track++)
		{
			if (track >= FirstTrack && track < partTrackLimit)
			{
				continue;
			}
			if (track == OverTrack && over != null)
			{
				continue;
			}
			TrackEntry entry = tracks.Items[track];
			if (entry == null)
			{
				continue;
			}
			float key = FirstKey(entry.Animation, slotIndex);
			if (key >= 0f && entry.AnimationTime >= key)
			{
				return true;
			}
		}
		return false;
	}

	private float FirstKey(Animation animation, int slotIndex)
	{
		(Animation, int) key = (animation, slotIndex);
		if (firstKeyCache != null && firstKeyCache.TryGetValue(key, out float value))
		{
			return value;
		}
		float result = -1f;
		if (animation != null && animation.Timelines != null)
		{
			ExposedList<Timeline> timelines = animation.Timelines;
			for (int i = 0; i < timelines.Count; i++)
			{
				Timeline timeline = timelines.Items[i];
				if (timeline == null)
				{
					continue;
				}
				AttachmentTimeline attachmentTimeline = timeline as AttachmentTimeline;
				if (attachmentTimeline != null && attachmentTimeline.SlotIndex == slotIndex)
				{
					float[] frames = attachmentTimeline.Frames;
					if (frames != null && frames.Length > 0)
					{
						result = frames[0];
						break;
					}
				}
			}
		}
		if (firstKeyCache != null)
		{
			firstKeyCache[key] = result;
		}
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
		if (animation == null || animation.Timelines == null)
		{
			return false;
		}
		ExposedList<Timeline> timelines = animation.Timelines;
		for (int i = 0; i < timelines.Count; i++)
		{
			Timeline timeline = timelines.Items[i];
			if (timeline == null)
			{
				continue;
			}
			AttachmentTimeline attachmentTimeline = timeline as AttachmentTimeline;
			if (attachmentTimeline != null && attachmentTimeline.SlotIndex == slotIndex)
			{
				string[] names = attachmentTimeline.AttachmentNames;
				if (names != null && Array.IndexOf(names, attachment.Name) >= 0)
				{
					return true;
				}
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
		if (animation == null || animation.Timelines == null)
		{
			return false;
		}
		ExposedList<Timeline> timelines = animation.Timelines;
		for (int i = 0; i < timelines.Count; i++)
		{
			Timeline timeline = timelines.Items[i];
			if (timeline == null)
			{
				continue;
			}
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
		if (animation == null || animation.Timelines == null)
		{
			return null;
		}
		ExposedList<Timeline> timelines = animation.Timelines;
		for (int i = 0; i < timelines.Count; i++)
		{
			Timeline timeline = timelines.Items[i];
			if (timeline == null)
			{
				continue;
			}
			AttachmentTimeline attachmentTimeline = timeline as AttachmentTimeline;
			if (attachmentTimeline != null && attachmentTimeline.SlotIndex == slotIndex)
			{
				string[] names = attachmentTimeline.AttachmentNames;
				if (names != null && names.Length > 0)
				{
					return names[0];
				}
			}
		}
		return null;
	}

	private Slot GetSlot(int slotIndex)
	{
		if (face == null || face.Skeleton == null || face.Skeleton.Slots == null)
		{
			return null;
		}
		ExposedList<Slot> slots = face.Skeleton.Slots;
		if (slotIndex < 0 || slotIndex >= slots.Count)
		{
			return null;
		}
		return slots.Items[slotIndex];
	}

	public FacePartTransitions()
	{
		eyeDetails = new List<EyeDetail>();
		parts = new List<Part>();
		byEvent = new Dictionary<string, Part>();
		firstKeyCache = new Dictionary<(Animation, int), float>();
	}
}
