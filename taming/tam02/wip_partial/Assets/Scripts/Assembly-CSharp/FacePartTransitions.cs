using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using System.Threading;
using Cpp2ILInjected;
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
			//IL_00c0: Expected I4, but got Obj
			if (p != null && (object)_003C_003E4__this != null)
			{
				float num = _003C_003E4__this.FirstKey(animation, p.slotIndex);
				bool flag = 0f < num;
				float num2 = 0f - num;
				bool flag2 = num2 == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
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
			//IL_0065: Expected Obj, but got I
			string text = (string)(object)over;
			if (over != null)
			{
				int stringLength = text.Length;
				if (text.Length != 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v12 @ rax_v2 (System.Int32)+10]");
					return (string)0;
				}
				return (string)(object)new NullReferenceException();
			}
			return (string)(object)over;
		}
	}

	public unsafe void Init(SkeletonGraphic skeleton)
	{
		//IL_01b4: Unknown result type (might be due to invalid IL or missing references)
		//IL_01b9: Expected Obj, but got Unknown
		//IL_01c2: Expected Obj, but got I4
		//IL_01cb: Expected Obj, but got I4
		//IL_042e: Unknown result type (might be due to invalid IL or missing references)
		//IL_0433: Expected Ref, but got Unknown
		//IL_03cb: Unknown result type (might be due to invalid IL or missing references)
		//IL_03d0: Expected Obj, but got Unknown
		//IL_02db: Expected Obj, but got I4
		//IL_09d1: Expected Obj, but got I
		//IL_08fd: Expected Obj, but got Ref
		//IL_05e1: Expected Obj, but got Ref
		//IL_05ff: Expected Obj, but got I
		//IL_0661: Expected Obj, but got I
		//IL_06d4: Expected Obj, but got I
		//IL_0810: Expected Obj, but got I
		//IL_08ad: Unknown result type (might be due to invalid IL or missing references)
		//IL_08b2: Expected Obj, but got Unknown
		face = skeleton;
		if (!(face != null))
		{
			return;
		}
		SkeletonGraphic skeletonGraphic = face;
		if ((object)face != null)
		{
			Skeleton skeleton2 = face.Skeleton;
			if (skeleton2 == null)
			{
				return;
			}
			skeletonGraphic = face;
			if ((object)face != null)
			{
				AnimationState animationState = face.AnimationState;
				if (animationState == null)
				{
					return;
				}
				skeletonGraphic = face;
				if ((object)face != null)
				{
					Skeleton skeleton3 = face.Skeleton;
					if (skeleton3 != null)
					{
						SkeletonData data = skeleton3.Data;
						string[] array = new string[3];
						bool flag = array == null;
						skeletonGraphic = (SkeletonGraphic)(object)typeof(string[]);
						if (!flag)
						{
							array[0] = "Eye";
							array[1] = "Eyebrow";
							array[2] = "Mouth";
							skeletonGraphic = (SkeletonGraphic)(array + 48);
							object obj = 0;
							object obj2 = 0;
							ExposedList<object>.Enumerator enumerator = default;
							object obj3 = default;
							List<object>.Enumerator enumerator2 = default;
							while (true)
							{
								if ((nint)obj2 < array.Length)
								{
									if (array[obj] == null)
									{
										break;
									}
									string slotName = array[obj].ToLowerInvariant();
									bool flag2 = skeleton3.Data == null;
									skeletonGraphic = (SkeletonGraphic)(object)array[obj];
									if (flag2)
									{
										break;
									}
									SlotData slotData = skeleton3.Data.FindSlot(slotName);
									bool flag3 = slotData == null;
									skeletonGraphic = (SkeletonGraphic)(object)skeleton3.Data;
									if (!flag3)
									{
										Part part = new Part();
										part.fadeTime = -1f;
										part.tailTime = -1f;
										part.baseAlpha = -1f;
										part.eventName = array[obj];
										skeletonGraphic = (SkeletonGraphic)slotData.index;
										part.slotIndex = slotData.index;
										List<Part> list = parts;
										if (parts == null)
										{
											break;
										}
										int track = list._size + 3;
										part.track = track;
										bool flag4 = parts == null;
										skeletonGraphic = (SkeletonGraphic)(object)parts;
										if (flag4)
										{
											break;
										}
										parts.Add(part);
										bool flag5 = byEvent == null;
										skeletonGraphic = (SkeletonGraphic)(object)byEvent;
										if (flag5)
										{
											break;
										}
										((Dictionary<object, object>)(object)byEvent)[(object)array[obj]] = part;
										skeletonGraphic = (SkeletonGraphic)(object)byEvent;
									}
									obj++;
									obj2 = obj;
									continue;
								}
								List<Part> list2 = parts;
								if (parts == null)
								{
									break;
								}
								if (list2._size == 0)
								{
									return;
								}
								ref object value = ref *(object*)(this + 48);
								bool flag6 = byEvent == null;
								skeletonGraphic = (SkeletonGraphic)(object)byEvent;
								if (flag6)
								{
									break;
								}
								bool flag7 = ((Dictionary<object, object>)(object)byEvent).TryGetValue((object)"Eye", out value);
								bool flag8 = !flag7;
								skeletonGraphic = (SkeletonGraphic)(object)byEvent;
								if (!flag8)
								{
									bool flag9 = skeleton3.Data == null;
									skeletonGraphic = (SkeletonGraphic)(object)byEvent;
									if (flag9)
									{
										break;
									}
									ExposedList<SlotData> slots = data.slots;
									bool flag10 = data.slots == null;
									skeletonGraphic = (SkeletonGraphic)(object)byEvent;
									if (flag10)
									{
										break;
									}
									SlotData[] items = slots.Items;
									skeletonGraphic = (SkeletonGraphic)(object)eye;
									if (eye == null)
									{
										break;
									}
									CancellationTokenSource cancellationTokenSource = ((MonoBehaviour)skeletonGraphic).m_CancellationTokenSource;
									if (slots.Items == null)
									{
										break;
									}
									SlotData slotData2 = items[(object)cancellationTokenSource];
									if (items[(object)cancellationTokenSource] == null || data.slots == null)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180ED5740");
									while (enumerator.MoveNext())
									{
										bool flag11 = obj3 == null;
										skeletonGraphic = (SkeletonGraphic)(&enumerator);
										if (!flag11)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1637 @ stack_-68+10]");
											skeletonGraphic = (SkeletonGraphic)0;
											Part part2 = eye;
											if (eye != null)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1637 @ stack_-68+10]");
												if ((nint)0 == part2.slotIndex)
												{
													continue;
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1637 @ stack_-68+20]");
												object obj4 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1637 @ stack_-68+20]");
												if ((nint)0 == 0)
												{
													continue;
												}
												do
												{
													if (obj4 != slotData2.boneData)
													{
														if (obj4 != null)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v667 @ rax_v94+20]");
															obj4 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v667 @ rax_v94+20]");
															continue;
														}
														throw new NullReferenceException();
													}
													EyeDetail eyeDetail = new EyeDetail();
													bool flag12 = obj3 == null;
													skeletonGraphic = (SkeletonGraphic)(object)eyeDetail;
													if (!flag12)
													{
														bool flag13 = eyeDetail == null;
														skeletonGraphic = (SkeletonGraphic)(object)eyeDetail;
														if (!flag13)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1637 @ stack_-68+10]");
															eyeDetail.slotIndex = 0;
															skeletonGraphic = face;
															if ((object)face != null)
															{
																Skeleton skeleton4 = face.Skeleton;
																if (skeleton4 != null)
																{
																	ExposedList<Slot> slots2 = skeleton4.slots;
																	if (skeleton4.slots != null)
																	{
																		Slot[] items2 = slots2.Items;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1637 @ stack_-68+10]");
																		skeletonGraphic = (SkeletonGraphic)0;
																		if (slots2.Items != null)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1637 @ stack_-68+10]");
																			if ((nint)0 < (nint)items2.Length)
																			{
																				Slot slot = items2[(object)skeletonGraphic];
																				if (items2[(object)skeletonGraphic] != null)
																				{
																					eyeDetail.shown = slot.attachment;
																					skeletonGraphic = (SkeletonGraphic)(eyeDetail + 24);
																					if (eyeDetails != null)
																					{
																						bool flag14 = ((Dictionary<string, Part>)(object)eyeDetails).TryGetValue((string)(object)eyeDetail, out *(Part*)null);
																						break;
																					}
																					throw new NullReferenceException();
																				}
																				throw new NullReferenceException();
																			}
																			throw new IndexOutOfRangeException();
																		}
																		throw new NullReferenceException();
																	}
																	throw new NullReferenceException();
																}
																throw new NullReferenceException();
															}
															throw new NullReferenceException();
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												}
												while ((nint)0 != 0);
												continue;
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									((ExposedList<SlotData>.Enumerator*)(&enumerator))->Dispose();
									skeletonGraphic = (SkeletonGraphic)(&enumerator);
								}
								if (parts == null)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
								while (enumerator2.MoveNext())
								{
									skeletonGraphic = face;
									if ((object)face != null)
									{
										Skeleton skeleton5 = face.Skeleton;
										if (skeleton5 != null)
										{
											ExposedList<Slot> slots3 = skeleton5.slots;
											if (skeleton5.slots != null)
											{
												Slot[] items3 = slots3.Items;
												if (obj3 != null)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1637 @ stack_-68+18]");
													skeletonGraphic = (SkeletonGraphic)0;
													if (slots3.Items != null)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1637 @ stack_-68+18]");
														if ((nint)0 < (nint)items3.Length)
														{
															Slot slot2 = AddSlot(items3[(object)skeletonGraphic], "_fadeOut");
															Slot slot3 = AddSlot(items3[(object)skeletonGraphic], "_fadeTail");
															continue;
														}
														throw new IndexOutOfRangeException();
													}
													throw new NullReferenceException();
												}
												throw new NullReferenceException();
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								((List<Part>.Enumerator*)(&enumerator2))->Dispose();
								skeletonGraphic = face;
								if ((object)face == null)
								{
									break;
								}
								AnimationState animationState2 = face.AnimationState;
								AnimationState.TrackEntryEventDelegate value2 = OnEvent;
								if (animationState2 == null)
								{
									break;
								}
								animationState2.Event += value2;
								if ((object)face == null)
								{
									break;
								}
								AnimationState animationState3 = face.AnimationState;
								AnimationState.TrackEntryDelegate value3 = OnStart;
								if (animationState3 == null)
								{
									break;
								}
								animationState3.Start += value3;
								UpdateBonesDelegate value4 = OnBeforeApply;
								if ((object)face == null)
								{
									break;
								}
								face.BeforeApply += value4;
								UpdateBonesDelegate value5 = OnUpdateLocal;
								if ((object)face == null)
								{
									break;
								}
								face.UpdateLocal += value5;
								return;
							}
						}
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	private Slot AddSlot(Slot slot, string suffix)
	{
		if ((object)face != null)
		{
			Skeleton skeleton = face.Skeleton;
			if (skeleton != null)
			{
				ExposedList<Slot> slots = skeleton.slots;
				if (skeleton.slots != null && slot != null)
				{
					SlotData data = slot.data;
					if (slot.data != null)
					{
						string text = data.name + suffix;
						SlotData data2 = slot.data;
						if (slot.data != null)
						{
							SlotData slotData = new SlotData(slots.Count, text, data2.boneData);
							SlotData data3 = slot.data;
							if (slot.data != null && slotData != null)
							{
								slotData.blendMode = data3.blendMode;
								Slot slot2 = new Slot(slotData, slot.bone);
								if ((object)face != null)
								{
									Skeleton skeleton2 = face.Skeleton;
									if (skeleton2 != null && skeleton2.slots != null)
									{
										((ExposedList<object>)(object)skeleton2.slots).Add((object)slot2);
										if ((object)face != null)
										{
											Skeleton skeleton3 = face.Skeleton;
											if (skeleton3 != null && skeleton3.drawOrder != null)
											{
												((ExposedList<object>)(object)skeleton3.drawOrder).Add((object)slot2);
												return slot2;
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
		return (Slot)(object)new NullReferenceException();
	}

	private void OnDestroy()
	{
		if (face != null)
		{
			AnimationState animationState = face.AnimationState;
			if (animationState != null)
			{
				AnimationState animationState2 = face.AnimationState;
				AnimationState.TrackEntryEventDelegate value = OnEvent;
				animationState2.Event -= value;
				AnimationState animationState3 = face.AnimationState;
				AnimationState.TrackEntryDelegate value2 = OnStart;
				animationState3.Start -= value2;
			}
			UpdateBonesDelegate value3 = OnBeforeApply;
			face.BeforeApply -= value3;
			UpdateBonesDelegate value4 = OnUpdateLocal;
			face.UpdateLocal -= value4;
		}
	}

	private void OnStart(TrackEntry entry)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7181]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (entry.trackIndex != 0)
		{
			return;
		}
		TrackEntry trackEntry = entry.mixingFrom;
		if (entry.mixingFrom != null)
		{
			trackEntry = (TrackEntry)(object)trackEntry.Animation;
		}
		bool flag = over == null;
		Animation animation = (Animation)(object)trackEntry;
		if (!flag)
		{
			Animation animation2 = entry.Animation;
			if (animation2.name.StartsWith("2-1/") && !animation2.name.EndsWith("_Asleep"))
			{
				return;
			}
			TrackEntry trackEntry2 = over;
			animation = trackEntry2.Animation;
			over = null;
			AnimationState animationState = face.AnimationState;
			TrackEntry trackEntry3 = animationState.SetEmptyAnimation(2, 0f);
		}
		bool cut;
		if (animation != null && !IsCut(animation) && !IsCut(entry.Animation))
		{
			bool flag2;
			if (!animation.name.StartsWith("2-1/"))
			{
				flag2 = false;
			}
			else
			{
				Animation animation3 = entry.Animation;
				bool flag3 = animation3.name.StartsWith("2-1/");
				flag2 = flag3;
				cut = flag3;
				if (flag3)
				{
					goto IL_0349;
				}
			}
			bool flag4 = trackEntry == null;
			cut = flag2;
			if (!flag4)
			{
				bool flag5 = ((string)(object)trackEntry.Animation).StartsWith("New/");
				cut = flag2;
				if (!flag5)
				{
					if (((string)(object)trackEntry.Animation).StartsWith("2-1/"))
					{
						Animation animation4 = entry.Animation;
						bool flag6 = animation4.name.StartsWith("2-1/");
						cut = flag2;
						if (flag6)
						{
							goto IL_0349;
						}
					}
					entry.mixDuration = 2f / 15f;
					cut = flag2;
				}
			}
		}
		else
		{
			cut = true;
		}
		goto IL_0349;
		IL_0349:
		StartTransitions(entry.Animation, cut);
	}

	public void PlayOver(string animName, bool loop)
	{
		Skeleton skeleton = face.Skeleton;
		Animation animation = skeleton.Data.FindAnimation(animName);
		if (animation != null)
		{
			AnimationState animationState = face.AnimationState;
			TrackEntry trackEntry = animationState.SetAnimation(2, animation, loop);
			over = trackEntry;
			StartTransitions(animation, cut: false);
		}
	}

	public void EndOver()
	{
		if (over != null)
		{
			over = null;
			AnimationState animationState = face.AnimationState;
			TrackEntry trackEntry = animationState.SetEmptyAnimation(2, 0f);
			AnimationState animationState2 = face.AnimationState;
			TrackEntry current = animationState2.GetCurrent(0);
			if (current != null)
			{
				StartTransitions(current.Animation, cut: false);
			}
		}
	}

	private void StopOver()
	{
		over = null;
		AnimationState animationState = face.AnimationState;
		TrackEntry trackEntry = animationState.SetEmptyAnimation(2, 0f);
	}

	private static bool Inherits(Animation animation)
	{
		//IL_00d7: Expected I4, but got Obj
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7182]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (animation != null && animation.name != null)
		{
			if (animation.name.StartsWith("New/"))
			{
				return true;
			}
			if (animation.name != null)
			{
				return animation.name.EndsWith("/WakeUp_Angry");
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private unsafe void StartTransitions(Animation animation, bool cut)
	{
		//IL_00a1: Expected VT, but got Ref
		//IL_00d2: Expected VT, but got Obj
		//IL_016d: Expected VT, but got Obj
		//IL_01a3: Expected VT, but got Obj
		//IL_01dc: Expected VT, but got Obj
		//IL_0204: Expected VT, but got I4
		//IL_0623: Expected F4, but got VT
		//IL_03f3: Expected VT, but got Obj
		//IL_0432: Expected VT, but got F4
		//IL_0338: Expected I, but got Obj
		//IL_0340: Expected VT, but got F4
		//IL_045a: Expected I, but got Obj
		//IL_0462: Expected VT, but got F4
		//IL_0375: Expected VT, but got Obj
		//IL_03a9: Expected I, but got Obj
		//IL_03b3: Expected I, but got Obj
		//IL_03bb: Expected VT, but got F4
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7182]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		bool flag;
		if (animation.name.StartsWith("New/"))
		{
			flag = true;
		}
		else
		{
			bool flag2 = animation.name.EndsWith("/WakeUp_Angry");
			flag = flag2;
		}
		holdEyeDetails = false;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator2 = default;
		List<object>.Enumerator enumerator = enumerator2;
		List<object>.Enumerator enumerator3 = default;
		Part part = default;
		nint num3 = default;
		while (true)
		{
			string text2;
			float num;
			FacePartTransitions facePartTransitions;
			nint num2;
			List<object>.Enumerator enumerator4;
			if (enumerator3.MoveNext())
			{
				bool flag3 = part == null;
				enumerator4 = (List<object>.Enumerator)(&enumerator3);
				if (!flag3)
				{
					ClearTrack(part.track);
					bool flag4 = part == null;
					enumerator4 = (List<object>.Enumerator)this;
					if (!flag4)
					{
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
						bool flag5 = (object)face == null;
						enumerator4 = (List<object>.Enumerator)face;
						if (!flag5)
						{
							Skeleton skeleton = face.Skeleton;
							bool flag6 = skeleton == null;
							enumerator4 = (List<object>.Enumerator)face;
							if (!flag6)
							{
								ExposedList<Slot> slots = skeleton.slots;
								bool flag7 = skeleton.slots == null;
								enumerator4 = (List<object>.Enumerator)face;
								if (!flag7)
								{
									Slot[] items = slots.Items;
									enumerator4 = (List<object>.Enumerator)part.slotIndex;
									if (slots.Items != null)
									{
										Slot slot = items[enumerator4];
										if (items[enumerator4] != null)
										{
											if (slot.attachment == part.held)
											{
												part.shapeOf = part.held;
												float[] shape = ShapeOf(items[enumerator4]);
												part.shape = shape;
												part.shapeIsOffset = false;
												part.shapeTime = 0f;
											}
											string text = FirstAttachmentName(animation, part.slotIndex);
											bool flag8 = text != null;
											text2 = text;
											num = (float)enumerator;
											facePartTransitions = (FacePartTransitions)(object)animation;
											if (flag8)
											{
												goto IL_03ca;
											}
											bool flag9 = (flag ? 1 : 0) != (nint)text;
											num2 = num3;
											if (!flag9)
											{
												num = FirstKey(animation, part.slotIndex);
												bool flag10 = !(0f > num);
												num2 = unchecked((nint)null);
												enumerator = (List<object>.Enumerator)num;
												if (!flag10)
												{
													SlotData data = slot.data;
													bool flag11 = slot.data == null;
													enumerator4 = (List<object>.Enumerator)this;
													if (flag11)
													{
														break;
													}
													text2 = data.attachmentName;
													bool flag12 = data.attachmentName == null;
													num3 = unchecked((nint)null);
													facePartTransitions = this;
													num2 = unchecked((nint)null);
													enumerator = (List<object>.Enumerator)num;
													if (!flag12)
													{
														goto IL_03ca;
													}
												}
											}
											goto IL_0468;
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<Part>.Enumerator*)(&enumerator3))->Dispose();
			return;
			IL_03ca:
			Attachment held = part.held;
			bool flag13 = part.held == null;
			enumerator4 = (List<object>.Enumerator)facePartTransitions;
			if (!flag13)
			{
				bool flag14 = text2 != held.Name;
				bool flag15 = !flag14;
				num2 = num3;
				enumerator = (List<object>.Enumerator)num;
				if (flag15)
				{
					goto IL_0468;
				}
				PlayTransition(part, text2, warnIfMissing: false);
				num2 = unchecked((nint)null);
				enumerator = (List<object>.Enumerator)num;
				goto IL_04c5;
			}
			throw new NullReferenceException();
			IL_0468:
			bool flag16 = part != eye;
			num3 = num2;
			if (flag16)
			{
				continue;
			}
			if (EyeDetailsChange(animation))
			{
				PlayBlink();
			}
			goto IL_04c5;
			IL_04c5:
			bool flag17 = part != eye;
			num3 = num2;
			if (!flag17)
			{
				bool flag18 = IsTransitioning(part);
				holdEyeDetails = flag18;
				num3 = num2;
			}
		}
		throw new NullReferenceException();
	}

	private bool IsTransitioning(Part part)
	{
		//IL_0107: Expected I4, but got Obj
		//IL_0092: Expected I4, but got Obj
		//IL_00b5: Expected Obj, but got I
		//IL_00f0: Expected Obj, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7184]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if ((object)face != null)
		{
			AnimationState animationState = face.AnimationState;
			if (part != null && animationState != null)
			{
				bool flag = (byte)(int)animationState.GetCurrent(part.track) != 0;
				if (!flag)
				{
					return flag;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal2 @ rax_v5 (System.Boolean)+10]");
				object obj = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal2 @ rax_v5 (System.Boolean)+10]");
				if ((nint)0 != 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rcx_v5+10]");
					return (string)0 != "<empty>";
				}
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private bool KeyedAtStart(Animation animation, int slotIndex)
	{
		float num = FirstKey(animation, slotIndex);
		if (num < 0f)
		{
			return false;
		}
		bool flag = 0.15f < num;
		float num2 = 0.15f - num;
		bool flag2 = num2 == 0f;
		bool flag3 = !flag;
		bool flag4 = !flag2;
		return flag4 & flag3;
	}

	private unsafe bool EyeDetailsChange(Animation animation)
	{
		//IL_002c: Expected VT, but got Ref
		//IL_031b: Expected Obj, but got I
		//IL_0189: Expected Obj, but got I
		//IL_025c: Expected Obj, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		object obj = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				bool flag = obj == null;
				List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ stack_-50+10]");
					float num = FirstKey(animation, 0);
					string text2;
					if (!(num < 0f) && 0.15f > num)
					{
						if (obj == null)
						{
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ stack_-50+10]");
						string text = FirstAttachmentName(animation, 0);
						text2 = text;
					}
					else
					{
						if ((object)face == null)
						{
							throw new NullReferenceException();
						}
						Skeleton skeleton = face.Skeleton;
						if (skeleton == null)
						{
							throw new NullReferenceException();
						}
						ExposedList<Slot> slots = skeleton.slots;
						if (skeleton.slots == null)
						{
							throw new NullReferenceException();
						}
						Slot[] items = slots.Items;
						if (obj == null)
						{
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ stack_-50+10]");
						FacePartTransitions facePartTransitions = (FacePartTransitions)0;
						if (slots.Items == null)
						{
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ stack_-50+10]");
						if ((nint)0 >= (nint)items.Length)
						{
							break;
						}
						Slot slot = items[(object)facePartTransitions];
						if (items[(object)facePartTransitions] == null)
						{
							throw new NullReferenceException();
						}
						SlotData data = slot.data;
						if (slot.data == null)
						{
							throw new NullReferenceException();
						}
						text2 = data.attachmentName;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ stack_-50+18]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ stack_-50+18]");
					string text3;
					if ((nint)0 != 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v626 @ rax_v31+10]");
						text3 = (string)0;
					}
					else
					{
						text3 = null;
					}
					if (text2 != text3)
					{
						((List<EyeDetail>.Enumerator*)(&enumerator))->Dispose();
						return true;
					}
					continue;
				}
				throw new NullReferenceException();
			}
			((List<EyeDetail>.Enumerator*)(&enumerator))->Dispose();
			return false;
		}
		throw new IndexOutOfRangeException();
	}

	private void PlayBlink()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7186]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		Skeleton skeleton = face.Skeleton;
		Part part = eye;
		Attachment held = part.held;
		string animationName = "ToEye/ToEye" + held.Name;
		Animation animation = skeleton.Data.FindAnimation(animationName);
		if (animation != null)
		{
			Part part2 = eye;
			if (Deforms(animation, part2.slotIndex, part2.held))
			{
				Part part3 = eye;
				Attachment held2 = part3.held;
				PlayTransition(part3, held2.Name, warnIfMissing: false);
			}
		}
	}

	private bool IsCut(Animation animation)
	{
		//IL_007f: Expected I4, but got Obj
		_003C_003Ec__DisplayClass27_0 CS_0024_003C_003E8__locals6 = new _003C_003Ec__DisplayClass27_0();
		if (CS_0024_003C_003E8__locals6 != null)
		{
			CS_0024_003C_003E8__locals6._003C_003E4__this = this;
			CS_0024_003C_003E8__locals6.animation = animation;
			Predicate<Part> match = (Predicate<object>)((Part p) =>
			{
				//IL_00c0: Expected I4, but got Obj
				if (p == null || (object)CS_0024_003C_003E8__locals6._003C_003E4__this == null)
				{
					NullReferenceException ex2 = new NullReferenceException();
					return (byte)(int)ex2 != 0;
				}
				float num = CS_0024_003C_003E8__locals6._003C_003E4__this.FirstKey(CS_0024_003C_003E8__locals6.animation, p.slotIndex);
				bool flag = 0f < num;
				float num2 = 0f - num;
				bool flag2 = num2 == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			});
			if (parts != null)
			{
				return parts.TrueForAll(match);
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private static float[] ShapeOf(Slot slot)
	{
		//IL_0042: Expected I, but got Obj
		//IL_004a: Expected I, but got Obj
		//IL_005a: Expected Obj, but got I
		//IL_00da: Expected Obj, but got I4
		//IL_0096: Expected Obj, but got I
		//IL_00cc: Expected Obj, but got I4
		//IL_0120: Expected I, but got Obj
		//IL_02c7: Expected I, but got Obj
		//IL_0319: Expected I, but got Obj
		//IL_0249: Expected I, but got Obj
		//IL_01a0: Expected I, but got Obj
		//IL_0344: Expected I, but got Obj
		//IL_036d: Expected Obj, but got I
		//IL_0209: Expected I, but got Obj
		if (slot == null)
		{
			goto IL_0374;
		}
		Attachment attachment = slot.attachment;
		if (slot.attachment == null)
		{
			goto IL_0372;
		}
		nint num = (nint)typeof(VertexAttachment);
		nint num2 = (nint)attachment;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v58 @ r8_v4 (Il2CppClass<Spine.VertexAttachment>)+130]");
		object obj = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v228 @ r9_v1 (Il2CppClass<Spine.Attachment>)+130]");
		nint num3 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v58 @ r8_v4 (Il2CppClass<Spine.VertexAttachment>)+130]");
		object obj3;
		if (num3 >= 0)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v228 @ r9_v1 (Il2CppClass<Spine.Attachment>)+C8]");
			object obj2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v187 @ rax_v25+FFFFFFF8+v143 @ rax_v8*8]");
			if (0 == (nint)typeof(VertexAttachment))
			{
				obj3 = 1;
				goto IL_03a5;
			}
		}
		obj3 = 0;
		goto IL_03a5;
		IL_03a5:
		bool flag = obj3 == null;
		Attachment attachment2 = null;
		if (!flag)
		{
			attachment2 = slot.attachment;
		}
		if (attachment2 == null)
		{
			goto IL_0372;
		}
		ExposedList<float> deform = slot.deform;
		bool flag2 = slot.deform == null;
		nint num4 = (nint)typeof(VertexAttachment);
		if (!flag2)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v65 @ rcx_v7 (Spine.ExposedList`1<System.Single>)+18]");
			if ((nint)0 <= (nint)0)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ rax_v11 (Spine.Attachment)+28]");
				if ((nint)0 == 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ rax_v11 (Spine.Attachment)+30]");
					bool flag3 = (nint)0 == 0;
					num4 = (nint)typeof(VertexAttachment);
					if (!flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1812489B0");
						Slot slot2 = default;
						bool flag4 = slot2 == null;
						float[] result = null;
						if (!flag4)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							float[] array = default;
							bool flag5 = array == null;
							result = array;
							num4 = (nint)typeof(VertexAttachment);
							Slot slot3 = slot2;
							if (flag5)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								float[] result2 = default;
								return result2;
							}
						}
						return result;
					}
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ rax_v11 (Spine.Attachment)+30]");
					bool flag6 = (nint)0 == 0;
					num4 = (nint)typeof(VertexAttachment);
					if (!flag6)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul dword ptr [rcx+18h]\"");
						object obj4 = (object)slot.attachment >> 31;
						object obj5 = (object)slot.attachment + obj4;
						object obj6 = obj5 + obj5;
						return new float[obj6];
					}
				}
			}
			else
			{
				bool flag7 = slot.deform == null;
				num4 = (nint)typeof(VertexAttachment);
				if (!flag7)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v65 @ rcx_v7 (Spine.ExposedList`1<System.Single>)+18]");
					float[] array2 = new float[0];
					ExposedList<float> deform2 = slot.deform;
					bool flag8 = slot.deform == null;
					num4 = (nint)typeof(VertexAttachment);
					if (!flag8)
					{
						bool flag9 = array2 == null;
						num4 = (nint)typeof(VertexAttachment);
						if (!flag9)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v67 @ rcx_v9 (Spine.ExposedList`1<System.Single>)+10]");
							Array.Copy((Array)0, array2, array2.Length);
							return array2;
						}
					}
				}
			}
		}
		goto IL_0374;
		IL_0372:
		return null;
		IL_0374:
		throw new NullReferenceException();
	}

	private static void SetDeform(Slot slot, float[] deform)
	{
		//IL_004a: Expected Obj, but got I
		ExposedList<float> exposedList = slot.deform.Resize(deform.Length);
		ExposedList<float> deform2 = slot.deform;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v51 @ rdx_v3 (Spine.ExposedList`1<System.Single>)+10]");
		Array.Copy(deform, (Array)0, deform.Length);
	}

	private void OnEvent(TrackEntry entry, Spine.Event e)
	{
		EventData data = e.data;
		if (((Dictionary<object, object>)(object)byEvent).TryGetValue((object)data.name, out object value) && !string.IsNullOrEmpty(e.stringValue))
		{
			bool flag = entry.timeScale == 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 0000000180568653h\"");
			if (!flag)
			{
				PlayTransition((Part)value, e.stringValue, warnIfMissing: true);
			}
		}
	}

	private void PlayTransition(Part part, string target, bool warnIfMissing)
	{
		Part part2 = part;
		part2.fadePending = false;
		Part part3 = part;
		Part part4 = part;
		string text = "To" + part3.eventName + "/To" + part4.eventName + target;
		Part part5 = part;
		Attachment attachment = part5.held;
		Attachment attachment2;
		if (part5.held == null)
		{
			Skeleton skeleton = face.Skeleton;
			ExposedList<Slot> slots = skeleton.slots;
			Part part6 = part;
			Slot[] items = slots.Items;
			int slotIndex = part6.slotIndex;
			Slot slot = items[slotIndex];
			attachment = slot.attachment;
			bool flag = slot.attachment == null;
			attachment2 = slot.attachment;
			if (flag)
			{
				goto IL_0279;
			}
		}
		Skeleton skeleton2 = face.Skeleton;
		string animationName = text + "_from" + attachment.Name;
		Animation animation = skeleton2.Data.FindAnimation(animationName);
		bool flag2 = animation == null;
		attachment2 = attachment;
		if (flag2)
		{
			goto IL_0279;
		}
		string text2 = text + "_from" + attachment.Name;
		string animationName2 = text2;
		goto IL_0368;
		IL_0368:
		AnimationState animationState = face.AnimationState;
		Part part7 = part;
		TrackEntry trackEntry = animationState.SetAnimation(part7.track, animationName2, loop: false);
		trackEntry.mixDuration = 0f;
		AnimationState.TrackEntryDelegate value = (TrackEntry done) =>
		{
			FacePartTransitions facePartTransitions = this;
			AnimationState animationState2 = facePartTransitions.face.AnimationState;
			Part part10 = part;
			TrackEntry current = animationState2.GetCurrent(part10.track);
			if (current == done)
			{
				Part part11 = part;
				ClearTrack(part11.track);
			}
		};
		trackEntry.Complete += value;
		return;
		IL_0279:
		Skeleton skeleton3 = face.Skeleton;
		Animation animation2 = skeleton3.Data.FindAnimation(text);
		bool flag3 = animation2 != null;
		bool flag4 = false;
		if (!flag3)
		{
			flag4 = warnIfMissing;
		}
		if (flag4)
		{
			string message = "[FacePartTransitions] Transition animation not found: " + text;
			Debug.LogWarning(message);
		}
		if (animation2 != null)
		{
			Part part8 = part;
			bool flag5 = Handles(animation2, part8.slotIndex, attachment2);
			bool flag6 = !flag5;
			animationName2 = text;
			if (!flag6)
			{
				goto IL_0368;
			}
		}
		if (attachment2 != null && attachment2.Name != target)
		{
			Part part9 = part;
			Skeleton skeleton4 = face.Skeleton;
			ExposedList<Slot> slots2 = skeleton4.slots;
			Slot[] items2 = slots2.Items;
			int slotIndex2 = part9.slotIndex;
			Slot slot2 = items2[slotIndex2];
			part9.pendingFrom = attachment2;
			bool flag7 = slot2.attachment != attachment2;
			float[] pendingShape = null;
			if (!flag7)
			{
				float[] array = ShapeOf(slot2);
				pendingShape = array;
			}
			part9.pendingShape = pendingShape;
			part9.fadePending = true;
		}
	}

	private void ArmFade(Part part, Attachment from)
	{
		Skeleton skeleton = face.Skeleton;
		ExposedList<Slot> slots = skeleton.slots;
		Slot[] items = slots.Items;
		int slotIndex = part.slotIndex;
		Slot slot = items[slotIndex];
		part.pendingFrom = from;
		float[] pendingShape = ((slot.attachment != from) ? null : ShapeOf(slot));
		part.pendingShape = pendingShape;
		part.fadePending = true;
	}

	private void StartFade(Part part)
	{
		//IL_0162: Expected Obj, but got I
		bool flag = part.fadeTime < 0f;
		float ghostAlpha = 1f;
		if (!flag)
		{
			float num = part.fadeTime / 0.15f;
			part.tailTime = 0f;
			part.ghost = part.tail;
			if (num > 1f)
			{
				num = 1f;
			}
			float num2 = 1f - num;
			float tailAlpha = num2 * part.ghostAlpha;
			part.tailAlpha = tailAlpha;
			part.tail = part.ghost;
			ghostAlpha = num;
		}
		part.ghostAlpha = ghostAlpha;
		part.fadePending = false;
		part.fadeTime = 0f;
		part.ghost.Attachment = part.pendingFrom;
		Slot ghost = part.ghost;
		ghost.deform.Clear();
		if (part.pendingShape != null)
		{
			Slot ghost2 = part.ghost;
			Array pendingShape = part.pendingShape;
			ExposedList<float> deform = ghost2.deform;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v91 @ rdi_v5 (System.Array)+18]");
			ExposedList<float> exposedList = deform.Resize(0);
			ExposedList<float> deform2 = ghost2.deform;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v69 @ rdx_v7 (Spine.ExposedList`1<System.Single>)+10]");
			nint num3 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v91 @ rdi_v5 (System.Array)+18]");
			Array.Copy(pendingShape, (Array)num3, 0);
		}
	}

	private void StopFade(Part part)
	{
		Skeleton skeleton = face.Skeleton;
		if (!(part.baseAlpha < 0f))
		{
			ExposedList<Slot> slots = skeleton.slots;
			Slot[] items = slots.Items;
			int slotIndex = part.slotIndex;
			Slot slot = items[slotIndex];
			slot.a = part.baseAlpha;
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
		Skeleton skeleton = face.Skeleton;
		if (!(part.baseAlpha < 0f))
		{
			ExposedList<Slot> slots = skeleton.slots;
			Slot[] items = slots.Items;
			int slotIndex = part.slotIndex;
			Slot slot = items[slotIndex];
			slot.a = part.baseAlpha;
			part.baseAlpha = -1f;
		}
		MoveLast(part.ghost);
		MoveLast(part.tail);
	}

	private void MoveLast(Slot slot)
	{
		Skeleton skeleton = face.Skeleton;
		int num = ((ExposedList<object>)(object)skeleton.drawOrder).IndexOf((object)slot);
		Skeleton skeleton2 = face.Skeleton;
		SkeletonData data = skeleton2.Data;
		ExposedList<SlotData> slots = data.slots;
		if (num < slots.Count)
		{
			bool flag = ((ExposedList<object>)(object)skeleton.drawOrder).Remove((object)slot);
			((ExposedList<object>)(object)skeleton.drawOrder).Add((object)slot);
		}
	}

	private unsafe void OnBeforeApply(ISkeletonAnimation animated)
	{
		//IL_0042: Expected VT, but got Ref
		//IL_01cd: Expected VT, but got Ref
		//IL_071f: Expected Obj, but got I
		//IL_0731: Expected Obj, but got I
		//IL_0297: Expected VT, but got Obj
		//IL_02d0: Expected VT, but got Obj
		//IL_0133: Expected Obj, but got I
		//IL_02fb: Expected VT, but got I
		//IL_0430: Expected Obj, but got I
		//IL_01aa: Expected Obj, but got I
		//IL_0357: Expected VT, but got Obj
		//IL_0477: Expected VT, but got Obj
		//IL_04b8: Expected VT, but got Obj
		//IL_0503: Expected Obj, but got I
		//IL_07ac: Expected VT, but got Obj
		//IL_0529: Expected VT, but got Obj
		//IL_0583: Expected VT, but got Obj
		//IL_05ba: Expected Obj, but got I
		//IL_05ba: Expected Obj, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		object obj = default;
		List<object>.Enumerator enumerator3 = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				bool flag = obj == null;
				List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+28]");
					if ((nint)0 != 0)
					{
						SkeletonGraphic skeletonGraphic = face;
						if ((object)face == null)
						{
							throw new NullReferenceException();
						}
						Skeleton skeleton = face.Skeleton;
						if (skeleton == null)
						{
							throw new NullReferenceException();
						}
						ExposedList<Slot> slots = skeleton.slots;
						if (skeleton.slots == null)
						{
							throw new NullReferenceException();
						}
						Slot[] items = slots.Items;
						if (obj == null)
						{
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+10]");
						skeletonGraphic = (SkeletonGraphic)0;
						if (slots.Items == null)
						{
							throw new NullReferenceException();
						}
						bool flag2 = items[(object)skeletonGraphic] == null;
						skeletonGraphic = (SkeletonGraphic)(object)items[(object)skeletonGraphic];
						if (flag2)
						{
							break;
						}
						Slot slot = items[(object)skeletonGraphic];
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+20]");
						slot.Attachment = (Attachment)0;
						_ = 0;
					}
					else
					{
						bool flag3 = obj == null;
						enumerator2 = (List<object>.Enumerator)(&enumerator);
						if (flag3)
						{
							throw new NullReferenceException();
						}
						_ = 0;
					}
					continue;
				}
				throw new NullReferenceException();
			}
			((List<EyeDetail>.Enumerator*)(&enumerator))->Dispose();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			while (true)
			{
				if (enumerator3.MoveNext())
				{
					SkeletonGraphic skeletonGraphic2 = face;
					if ((object)face != null)
					{
						Skeleton skeleton2 = face.Skeleton;
						if (obj != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+60]");
							if ((nint)0 >= (nint)0)
							{
								bool flag4 = skeleton2 == null;
								List<object>.Enumerator enumerator2 = (List<object>.Enumerator)face;
								if (flag4)
								{
									throw new NullReferenceException();
								}
								ExposedList<Slot> slots2 = skeleton2.slots;
								bool flag5 = skeleton2.slots == null;
								enumerator2 = (List<object>.Enumerator)face;
								if (flag5)
								{
									throw new NullReferenceException();
								}
								Slot[] items2 = slots2.Items;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+18]");
								enumerator2 = (List<object>.Enumerator)0;
								if (slots2.Items == null)
								{
									throw new NullReferenceException();
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+18]");
								if ((nint)0 >= (nint)items2.Length)
								{
									break;
								}
								enumerator2 = (List<object>.Enumerator)items2[enumerator2];
								if (items2[enumerator2] == null)
								{
									throw new NullReferenceException();
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+60]");
								_ = 0;
								_ = 3212836864L;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+28]");
							MoveLast((Slot)0);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+30]");
							MoveLast((Slot)0);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+80]");
							if ((nint)0 == 0)
							{
								continue;
							}
							if ((object)face != null)
							{
								Skeleton skeleton3 = face.Skeleton;
								if (skeleton3 != null)
								{
									ExposedList<Slot> slots3 = skeleton3.slots;
									if (skeleton3.slots != null)
									{
										Slot[] items3 = slots3.Items;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+18]");
										object obj2 = 0;
										if (slots3.Items != null)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+18]");
											bool flag6 = (nint)0 >= (nint)items3.Length;
											List<object>.Enumerator enumerator2 = (List<object>.Enumerator)face;
											if (!flag6)
											{
												Slot slot2 = items3[obj2];
												bool flag7 = items3[obj2] == null;
												enumerator2 = (List<object>.Enumerator)face;
												if (!flag7)
												{
													Attachment attachment = slot2.attachment;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+68]");
													if (attachment == null)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+80]");
														Array array = (Array)0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+80]");
														bool flag8 = (nint)0 == 0;
														enumerator2 = (List<object>.Enumerator)slot2.deform;
														if (flag8)
														{
															throw new NullReferenceException();
														}
														bool flag9 = slot2.deform == null;
														enumerator2 = (List<object>.Enumerator)slot2.deform;
														if (flag9)
														{
															throw new NullReferenceException();
														}
														ExposedList<float> deform = slot2.deform;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v539 @ r14_v20 (System.Array)+18]");
														ExposedList<float> exposedList = deform.Resize(0);
														ExposedList<float> deform2 = slot2.deform;
														bool flag10 = slot2.deform == null;
														enumerator2 = (List<object>.Enumerator)slot2.deform;
														if (flag10)
														{
															throw new NullReferenceException();
														}
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ stack_-68+80]");
														nint num = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v826 @ rdx_v33 (Spine.ExposedList`1<System.Single>)+10]");
														nint num2 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v539 @ r14_v20 (System.Array)+18]");
														Array.Copy((Array)num, (Array)num2, 0);
													}
													_ = 0;
													continue;
												}
												throw new NullReferenceException();
											}
											throw new IndexOutOfRangeException();
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				((List<Part>.Enumerator*)(&enumerator3))->Dispose();
				return;
			}
			throw new IndexOutOfRangeException();
		}
		throw new NullReferenceException();
	}

	private void ClearTrack(int track)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A718F]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		AnimationState animationState = face.AnimationState;
		TrackEntry current = animationState.GetCurrent(track);
		if (current != null)
		{
			Animation animation = current.Animation;
			if (animation.name != "<empty>")
			{
				AnimationState animationState2 = face.AnimationState;
				TrackEntry trackEntry = animationState2.SetEmptyAnimation(track, 0f);
			}
		}
	}

	private unsafe void OnUpdateLocal(ISkeletonAnimation animated)
	{
		//IL_0153: Expected Obj, but got I4
		//IL_018a: Expected VT, but got Ref
		//IL_01c1: Expected VT, but got Ref
		//IL_0cdd: Expected F4, but got VT
		//IL_0ce5: Expected Obj, but got I4
		//IL_01f3: Expected VT, but got Ref
		//IL_0960: Expected Obj, but got Ref
		//IL_0d0f: Expected VT, but got Ref
		//IL_020e: Expected VT, but got I4
		//IL_0d4e: Expected VT, but got Ref
		//IL_1a2d: Expected F4, but got Obj
		//IL_1218: Expected VT, but got Ref
		//IL_09bd: Expected I, but got Obj
		//IL_0d88: Expected VT, but got Ref
		//IL_09f1: Expected I, but got Obj
		//IL_0270: Expected Obj, but got I4
		//IL_028f: Expected I4, but got Obj
		//IL_1a4a: Expected VT, but got Ref
		//IL_0da3: Expected I4, but got Obj
		//IL_0dc7: Expected VT, but got Ref
		//IL_125f: Expected VT, but got Ref
		//IL_0a1b: Expected I, but got Obj
		//IL_1a81: Expected VT, but got Ref
		//IL_0dfd: Expected VT, but got Ref
		//IL_0a5c: Expected I, but got Obj
		//IL_050a: Expected I4, but got Obj
		//IL_1296: Expected VT, but got Ref
		//IL_0c41: Expected I, but got Obj
		//IL_1ab3: Expected VT, but got Ref
		//IL_0e33: Expected VT, but got Ref
		//IL_0a9e: Expected I, but got Obj
		//IL_12be: Expected VT, but got I4
		//IL_0c8d: Expected I, but got Obj
		//IL_0c9a: Expected I, but got Obj
		//IL_1ad1: Expected Obj, but got I
		//IL_1aed: Expected VT, but got Ref
		//IL_0e68: Expected VT, but got Ref
		//IL_057b: Expected I, but got Obj
		//IL_2396: Unknown result type (might be due to invalid IL or missing references)
		//IL_239b: Expected Obj, but got Unknown
		//IL_0329: Expected Obj, but got I4
		//IL_1b1e: Expected VT, but got Ref
		//IL_0e91: Expected I4, but got Obj
		//IL_0eba: Expected I, but got Obj
		//IL_0ecf: Expected I, but got Obj
		//IL_0894: Expected Obj, but got I4
		//IL_1ff7: Expected I4, but got Obj
		//IL_071a: Expected I, but got Obj
		//IL_03fd: Expected Obj, but got I
		//IL_11c4: Expected Obj, but got I4
		//IL_0f2f: Expected Obj, but got I4
		//IL_0f43: Expected I, but got Obj
		//IL_0f58: Expected I, but got Obj
		//IL_1db3: Expected VT, but got Ref
		//IL_1445: Expected F4, but got I4
		//IL_144a: Expected I, but got Obj
		//IL_145a: Expected VT, but got Obj
		//IL_075c: Expected I, but got Obj
		//IL_0668: Expected I, but got Obj
		//IL_0438: Expected I4, but got VT
		//IL_0459: Expected I, but got Obj
		//IL_0461: Expected I, but got VT
		//IL_1b9f: Expected VT, but got I4
		//IL_137f: Expected I, but got Obj
		//IL_0f7a: Expected I, but got Obj
		//IL_0f97: Expected I, but got Obj
		//IL_08db: Expected I, but got Obj
		//IL_0611: Expected I, but got Obj
		//IL_1110: Expected Obj, but got I4
		//IL_07df: Expected Obj, but got I4
		//IL_0481: Expected Obj, but got I
		//IL_2555: Expected VT, but got Obj
		//IL_13a1: Expected I, but got Obj
		//IL_1142: Expected I, but got Obj
		//IL_0fc0: Expected I4, but got Obj
		//IL_23c0: Expected I, but got Obj
		//IL_23d0: Expected I, but got VT
		//IL_1055: Expected I, but got Obj
		//IL_1072: Expected I, but got Obj
		//IL_04b5: Unknown result type (might be due to invalid IL or missing references)
		//IL_04ba: Expected Obj, but got Unknown
		//IL_04c7: Expected I, but got Obj
		//IL_04cf: Expected I, but got VT
		//IL_04e1: Expected Obj, but got I4
		//IL_1bfd: Expected VT, but got I4
		//IL_13d9: Expected I, but got Obj
		//IL_1002: Expected I, but got Obj
		//IL_1017: Expected I, but got Obj
		//IL_1e6b: Expected VT, but got I4
		//IL_1d96: Expected Obj, but got I
		//IL_0840: Expected Obj, but got I4
		//IL_084d: Expected I, but got Obj
		//IL_1fae: Expected Obj, but got I
		//IL_1c60: Expected Obj, but got I
		//IL_1c78: Expected VT, but got I4
		//IL_140b: Expected I, but got Obj
		//IL_1ca7: Expected F4, but got I
		//IL_1ebf: Expected F4, but got I
		//IL_1543: Expected VT, but got Obj
		//IL_1cf5: Expected Obj, but got I
		//IL_1f0d: Expected Obj, but got I
		//IL_1d49: Expected Obj, but got I
		//IL_1f61: Expected Obj, but got I
		//IL_15d5: Expected Obj, but got I
		//IL_15d5: Expected I4, but got Obj
		//IL_15f2: Expected I, but got Obj
		//IL_15fa: Expected VT, but got Obj
		//IL_2211: Expected Obj, but got I
		//IL_2211: Expected Obj, but got VT
		//IL_15b9: Expected I, but got Obj
		//IL_162c: Expected Obj, but got I
		//IL_162c: Expected I4, but got Obj
		//IL_1649: Expected I, but got Obj
		//IL_165f: Expected I, but got Obj
		//IL_21f3: Expected Obj, but got I
		//IL_21fb: Expected VT, but got Obj
		//IL_2582: Expected I, but got Obj
		//IL_169a: Expected I, but got Obj
		//IL_25e5: Expected Obj, but got I
		//IL_1826: Expected Obj, but got I
		//IL_16be: Expected Obj, but got I
		//IL_21cc: Expected I, but got Obj
		//IL_19a3: Expected Obj, but got I
		//IL_185b: Expected Obj, but got I
		//IL_16fd: Expected Obj, but got I
		//IL_19d2: Expected Obj, but got I
		//IL_19d7: Expected I, but got Obj
		//IL_19ec: Expected Obj, but got I
		//IL_18a2: Expected Obj, but got I
		//IL_172e: Expected Obj, but got I
		//IL_18db: Expected Obj, but got I
		//IL_175f: Expected Obj, but got I
		AnimationState animationState = face.AnimationState;
		Skeleton skeleton = face.Skeleton;
		TrackEntry current = over;
		TrackEntry trackEntry;
		bool flag2;
		if (over != null)
		{
			trackEntry = current;
		}
		else
		{
			current = animationState.GetCurrent(0);
			bool flag = current != null;
			trackEntry = current;
			if (!flag)
			{
				flag2 = false;
				trackEntry = current;
				goto IL_0140;
			}
		}
		Animation animation = current.Animation;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7182]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (animation.name.StartsWith("New/"))
		{
			flag2 = true;
		}
		else
		{
			bool flag3 = animation.name.EndsWith("/WakeUp_Angry");
			flag2 = flag3;
		}
		goto IL_0140;
		IL_0140:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		object obj = 0;
		bool flag4 = flag2;
		nint num = 0;
		Skeleton skeleton2 = skeleton;
		FacePartTransitions facePartTransitions = this;
		List<object>.Enumerator enumerator = default;
		Part part = default;
		FacePartTransitions facePartTransitions2 = default;
		bool loop = default;
		ExposedList<Spine.Event> events = default;
		float alpha = default;
		MixBlend blend = default;
		List<object>.Enumerator enumerator3 = default;
		List<object>.Enumerator enumerator4 = default;
		FacePartTransitions facePartTransitions5 = default;
		float[] array3 = default;
		object obj3 = default;
		float num4 = default;
		nint num2 = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				bool flag5 = skeleton2 == null;
				List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
				if (flag5)
				{
					break;
				}
				ExposedList<Slot> slots = skeleton2.slots;
				bool flag6 = skeleton2.slots == null;
				enumerator2 = (List<object>.Enumerator)(&enumerator);
				if (!flag6)
				{
					Slot[] items = slots.Items;
					bool flag7 = part == null;
					enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (!flag7)
					{
						enumerator2 = (List<object>.Enumerator)part.slotIndex;
						if (slots.Items != null)
						{
							Slot slot = items[enumerator2];
							if (animationState != null)
							{
								ExposedList<TrackEntry> tracks = animationState.tracks;
								bool flag8 = animationState.tracks == null;
								TrackEntry trackEntry2 = (TrackEntry)1;
								AnimationState animationState2 = animationState;
								IntPtr intPtr = num2;
								flag4 = (byte)(int)animationState.tracks != 0;
								IntPtr intPtr2 = num;
								if (!flag8)
								{
									while (true)
									{
										AnimationState animationState3;
										if ((nint)trackEntry2 < tracks.Count)
										{
											if ((nint)trackEntry2 >= 3)
											{
												List<Part> list = facePartTransitions.parts;
												if (facePartTransitions.parts == null)
												{
													throw new NullReferenceException();
												}
												animationState2 = (AnimationState)(list._size + 3);
												bool flag9 = System.Runtime.CompilerServices.Unsafe.As<TrackEntry, UIntPtr>(ref trackEntry2) < System.Runtime.CompilerServices.Unsafe.As<AnimationState, UIntPtr>(ref animationState2);
												animationState3 = animationState2;
												if (flag9)
												{
													goto IL_238d;
												}
											}
											if ((nint)trackEntry2 == 2)
											{
												bool flag10 = facePartTransitions.over != null;
												animationState3 = animationState2;
												if (flag10)
												{
													goto IL_238d;
												}
											}
											animationState3 = (AnimationState)(object)tracks.Items;
											if (tracks.Items != null)
											{
												TrackEntry trackEntry3 = trackEntry2;
												ExposedList<TrackEntry> tracks2 = animationState3.tracks;
												if (System.Runtime.CompilerServices.Unsafe.As<TrackEntry, UIntPtr>(ref trackEntry3) < System.Runtime.CompilerServices.Unsafe.As<ExposedList<TrackEntry>, UIntPtr>(ref tracks2))
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1526 @ rax_v281 (Spine.AnimationState)+20+v2983 @ rdi_v64 (Spine.TrackEntry)*8]");
													TrackEntry trackEntry4 = (TrackEntry)0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1526 @ rax_v281 (Spine.AnimationState)+20+v2983 @ rdi_v64 (Spine.TrackEntry)*8]");
													if ((nint)0 != 0)
													{
														float num3 = facePartTransitions2.FirstKey(trackEntry4.Animation, (int)enumerator2);
														bool flag11 = num3 < 0f;
														num4 = num3;
														num2 = unchecked((nint)null);
														num = (nint)enumerator2;
														if (!flag11)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1526 @ rax_v281 (Spine.AnimationState)+20+v2983 @ rdi_v64 (Spine.TrackEntry)*8]");
															float animationTime = ((TrackEntry)0).AnimationTime;
															bool flag12 = animationTime < num3;
															bool flag13 = !flag12;
															if (!flag13)
															{
																trackEntry2 = (TrackEntry)(trackEntry2 + 1);
																num4 = num3;
																num2 = unchecked((nint)null);
																num = (nint)enumerator2;
																facePartTransitions = facePartTransitions2;
																animationState2 = (AnimationState)flag13;
																continue;
															}
															num4 = num3;
															num2 = unchecked((nint)null);
															flag4 = flag2;
															num = (nint)enumerator2;
															facePartTransitions = facePartTransitions2;
															break;
														}
													}
													facePartTransitions = facePartTransitions2;
													goto IL_238d;
												}
												throw new IndexOutOfRangeException();
											}
											throw new NullReferenceException();
										}
										bool flag14 = part == null;
										flag4 = (byte)(int)tracks != 0;
										bool flag19;
										if (!flag14)
										{
											TrackEntry current2 = animationState.GetCurrent(part.track);
											bool flag15 = current2 == null;
											int num5 = 0;
											if (!flag15)
											{
												Animation animation2 = current2.Animation;
												bool flag16 = current2.Animation == null;
												num = unchecked((nint)null);
												if (flag16)
												{
													throw new NullReferenceException();
												}
												bool flag17 = animation2.name != "<empty>";
												bool flag18 = !flag17;
												num5 = 0;
												if (!flag18)
												{
													float num6 = facePartTransitions.FirstKey(current2.Animation, part.slotIndex);
													if (num6 < 0f)
													{
														num4 = num6;
														num2 = unchecked((nint)null);
														trackEntry2 = current2;
														num = part.slotIndex;
														flag19 = false;
													}
													else
													{
														float animationTime2 = current2.AnimationTime;
														bool flag20 = animationTime2 < num6;
														flag19 = !flag20;
														num4 = num6;
														num2 = unchecked((nint)null);
														trackEntry2 = current2;
														num = part.slotIndex;
													}
													goto IL_23dd;
												}
											}
											bool flag21 = !flag2;
											trackEntry2 = current2;
											flag4 = flag2;
											num = num5;
											if (flag21)
											{
												goto IL_0852;
											}
											if (trackEntry != null)
											{
												num5 = part.slotIndex;
												float num7 = facePartTransitions.FirstKey(trackEntry.Animation, part.slotIndex);
												bool flag22 = num7 < 0f;
												num4 = num7;
												num2 = unchecked((nint)null);
												if (!flag22)
												{
													float animationTime3 = trackEntry.AnimationTime;
													bool flag23 = animationTime3 < num7;
													flag19 = !flag23;
													num4 = num7;
													num2 = unchecked((nint)null);
													trackEntry2 = trackEntry;
													num = part.slotIndex;
													goto IL_23dd;
												}
											}
											trackEntry2 = trackEntry;
											num = num5;
											flag19 = false;
											goto IL_23dd;
										}
										intPtr = num2;
										intPtr2 = num;
										throw new NullReferenceException();
										IL_238d:
										trackEntry2 = (TrackEntry)(trackEntry2 + 1);
										animationState2 = animationState3;
										continue;
										IL_23dd:
										flag4 = flag2;
										if (!flag19)
										{
											bool flag24 = part.held == null;
											flag4 = flag2;
											if (!flag24)
											{
												bool flag25 = items[enumerator2] == null;
												tracks = (ExposedList<TrackEntry>)flag2;
												if (!flag25)
												{
													bool flag26 = slot.attachment == part.held;
													flag4 = flag2;
													if (!flag26)
													{
														items[enumerator2].Attachment = part.held;
														obj = 1;
														flag4 = flag2;
														num = unchecked((nint)null);
													}
													break;
												}
												throw new NullReferenceException();
											}
										}
										goto IL_0852;
										IL_0852:
										if (part.fadePending)
										{
											bool flag27 = items[enumerator2] == null;
											tracks = (ExposedList<TrackEntry>)flag4;
											if (flag27)
											{
												flag4 = (byte)(int)tracks != 0;
												IntPtr intPtr3 = num;
												throw new NullReferenceException();
											}
											if (slot.attachment != part.held)
											{
												facePartTransitions.StartFade(part);
												num = unchecked((nint)null);
											}
										}
										else
										{
											bool flag28 = items[enumerator2] == null;
											IntPtr intPtr3 = num;
											if (flag28)
											{
												num = intPtr3;
												throw new NullReferenceException();
											}
										}
										part.held = slot.attachment;
										break;
									}
									Part part2 = part;
									skeleton2 = skeleton;
									continue;
								}
								num2 = intPtr;
								num = intPtr2;
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<Part>.Enumerator*)(&enumerator))->Dispose();
			float num8;
			Skeleton skeleton3;
			if (obj != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				num = 0;
				while (enumerator.MoveNext())
				{
					bool flag29 = part == null;
					Animation animation3 = (Animation)(&enumerator);
					if (!flag29)
					{
						bool flag30 = animationState == null;
						animation3 = (Animation)(object)animationState;
						if (!flag30)
						{
							TrackEntry current3 = animationState.GetCurrent(part.track);
							bool flag31 = current3 == null;
							num = unchecked((nint)null);
							if (flag31)
							{
								continue;
							}
							animation3 = current3.Animation;
							bool flag32 = current3.Animation == null;
							num = unchecked((nint)null);
							if (!flag32)
							{
								bool flag33 = animation3.name != "<empty>";
								num = unchecked((nint)null);
								if (flag33)
								{
									float animationTime4 = current3.AnimationTime;
									animation3 = current3.Animation;
									bool flag34 = current3.Animation == null;
									num = unchecked((nint)null);
									if (flag34)
									{
										throw new NullReferenceException();
									}
									current3.Animation.Apply(skeleton, animationTime4, animationTime4, loop, events, alpha, blend, MixDirection.In);
									num = unchecked((nint)null);
								}
								continue;
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				((List<Part>.Enumerator*)(&enumerator))->Dispose();
				num8 = 1f;
				skeleton3 = skeleton;
			}
			else
			{
				num8 = 1f;
				skeleton3 = skeleton;
			}
			float num9;
			nint num10;
			if (facePartTransitions2.holdEyeDetails)
			{
				Part part3 = facePartTransitions2.eye;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7184]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				AnimationState animationState4 = facePartTransitions2.face.AnimationState;
				TrackEntry current4 = animationState4.GetCurrent(part3.track);
				bool flag35 = current4 == null;
				num9 = num4;
				num10 = num2;
				if (!flag35)
				{
					Animation animation4 = current4.Animation;
					bool flag36 = animation4.name != "<empty>";
					bool flag37 = !flag36;
					num9 = num4;
					num10 = num2;
					if (!flag37)
					{
						Part part4 = facePartTransitions2.eye;
						TrackEntry current5 = animationState.GetCurrent(part4.track);
						Part part5 = facePartTransitions2.eye;
						if (current5 != null)
						{
							float num11 = facePartTransitions2.FirstKey(current5.Animation, part5.slotIndex);
							bool flag38 = num11 < 0f;
							num4 = num11;
							num2 = unchecked((nint)null);
							if (!flag38)
							{
								float animationTime5 = current5.AnimationTime;
								bool flag39 = animationTime5 < num11;
								bool flag40 = !flag39;
								bool flag41 = !flag40;
								num9 = num11;
								num10 = unchecked((nint)null);
								num4 = num11;
								num2 = unchecked((nint)null);
								if (!flag41)
								{
									goto IL_0ca8;
								}
							}
						}
						goto IL_0ccb;
					}
				}
				goto IL_0ca8;
			}
			goto IL_0ccb;
			IL_0ccb:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			float num12 = (float)enumerator3;
			TrackEntry trackEntry5 = (TrackEntry)flag4;
			num = 0;
			while (true)
			{
				Attachment attachment;
				nint num16;
				FacePartTransitions facePartTransitions3;
				if (enumerator4.MoveNext())
				{
					bool flag42 = skeleton3 == null;
					facePartTransitions3 = facePartTransitions2;
					List<object>.Enumerator enumerator5 = (List<object>.Enumerator)(&enumerator4);
					if (!flag42)
					{
						ExposedList<Slot> slots2 = skeleton3.slots;
						bool flag43 = skeleton3.slots == null;
						facePartTransitions3 = facePartTransitions2;
						enumerator5 = (List<object>.Enumerator)(&enumerator4);
						if (!flag43)
						{
							Slot[] items2 = slots2.Items;
							bool flag44 = part == null;
							facePartTransitions3 = facePartTransitions2;
							enumerator5 = (List<object>.Enumerator)(&enumerator4);
							if (!flag44)
							{
								int num13 = (int)((TrackEntry)(object)part).Animation;
								bool flag45 = slots2.Items == null;
								facePartTransitions3 = facePartTransitions2;
								enumerator5 = (List<object>.Enumerator)(&enumerator4);
								if (!flag45)
								{
									bool flag46 = (nint)((TrackEntry)(object)part).Animation >= items2.Length;
									facePartTransitions3 = facePartTransitions2;
									enumerator5 = (List<object>.Enumerator)(&enumerator4);
									if (flag46)
									{
										break;
									}
									Slot slot2 = items2[num13];
									bool flag47 = trackEntry5 == null;
									enumerator5 = (List<object>.Enumerator)(&enumerator4);
									if (!flag47)
									{
										bool flag48 = trackEntry == null;
										facePartTransitions3 = facePartTransitions2;
										trackEntry5 = trackEntry;
										enumerator5 = (List<object>.Enumerator)(&enumerator4);
										if (flag48)
										{
											throw new NullReferenceException();
										}
										num12 = facePartTransitions2.FirstKey(trackEntry.Animation, (int)((TrackEntry)(object)part).Animation);
										flag47 = num12 == 0f;
										bool flag49 = num12 < 0f;
										num2 = unchecked((nint)null);
										trackEntry5 = trackEntry;
										num = (nint)((TrackEntry)(object)part).Animation;
										if (!flag49)
										{
											bool flag50 = 0.15f < num12;
											float num14 = 0.15f - num12;
											bool flag51 = num14 == 0f;
											bool flag52 = !flag50;
											bool flag53 = !flag51;
											object obj2 = flag53 & flag52;
											flag47 = obj2 == null;
											num2 = unchecked((nint)null);
											trackEntry5 = trackEntry;
											num = (nint)((TrackEntry)(object)part).Animation;
											if (!flag47)
											{
												bool flag54 = part == null;
												num2 = unchecked((nint)null);
												facePartTransitions3 = facePartTransitions2;
												trackEntry5 = trackEntry;
												num = (nint)((TrackEntry)(object)part).Animation;
												if (flag54)
												{
													throw new NullReferenceException();
												}
												num12 = facePartTransitions2.FirstKey(trackEntry.Animation, (int)((TrackEntry)(object)part).Animation);
												flag47 = num12 == 0f;
												if (num12 < 0f)
												{
													num4 = num12;
													num2 = unchecked((nint)null);
													trackEntry5 = trackEntry;
													num = (nint)((TrackEntry)(object)part).Animation;
												}
												else
												{
													float animationTime6 = trackEntry.AnimationTime;
													float num15 = animationTime6 - num12;
													flag47 = num15 == 0f;
													num4 = num12;
													num2 = unchecked((nint)null);
													num12 = animationTime6;
													trackEntry5 = trackEntry;
													num = (nint)((TrackEntry)(object)part).Animation;
												}
											}
										}
									}
									if (!flag47)
									{
										bool flag55 = items2[num13] == null;
										facePartTransitions3 = facePartTransitions2;
										if (flag55)
										{
											throw new NullReferenceException();
										}
										bool flag56 = part == null;
										facePartTransitions3 = facePartTransitions2;
										if (flag56)
										{
											throw new NullReferenceException();
										}
										if ((object)slot2.attachment != ((TrackEntry)(object)part).previous)
										{
											((TrackEntry)(object)part).next = (TrackEntry)(object)slot2.attachment;
											((TrackEntry)(object)part).mixingFrom = (TrackEntry)1;
											items2[num13].Attachment = (Attachment)(object)((TrackEntry)(object)part).previous;
											attachment = slot2.attachment;
											num16 = unchecked((nint)null);
											goto IL_11af;
										}
									}
									else
									{
										bool flag57 = items2[num13] == null;
										facePartTransitions3 = facePartTransitions2;
										if (flag57)
										{
											throw new NullReferenceException();
										}
									}
									attachment = slot2.attachment;
									bool flag58 = part == null;
									num16 = num;
									facePartTransitions3 = facePartTransitions2;
									if (!flag58)
									{
										goto IL_11af;
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				((List<EyeDetail>.Enumerator*)(&enumerator4))->Dispose();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				float[] array = null;
				facePartTransitions3 = facePartTransitions2;
				num = 0;
				while (true)
				{
					Slot slot3;
					float[] array2;
					nint num20;
					nint num21;
					if (enumerator.MoveNext())
					{
						bool flag59 = part == null;
						List<object>.Enumerator enumerator6 = (List<object>.Enumerator)(&enumerator);
						if (!flag59)
						{
							if (part.shape == null)
							{
								continue;
							}
							bool flag60 = skeleton == null;
							enumerator6 = (List<object>.Enumerator)(&enumerator);
							if (!flag60)
							{
								ExposedList<Slot> slots3 = skeleton.slots;
								bool flag61 = skeleton.slots == null;
								enumerator6 = (List<object>.Enumerator)(&enumerator);
								if (!flag61)
								{
									Slot[] items3 = slots3.Items;
									enumerator6 = (List<object>.Enumerator)part.slotIndex;
									if (slots3.Items != null)
									{
										if (part.slotIndex >= items3.Length)
										{
											break;
										}
										slot3 = items3[enumerator6];
										if (!part.fadePending)
										{
											float deltaTime = Time.deltaTime;
											float shapeTime = part.shapeTime + deltaTime;
											part.shapeTime = shapeTime;
										}
										float num18;
										FacePartTransitions facePartTransitions4;
										if (facePartTransitions3.IsTransitioning(part))
										{
											bool flag62 = part == null;
											num = unchecked((nint)null);
											if (flag62)
											{
												throw new NullReferenceException();
											}
											bool flag63 = animationState == null;
											num = unchecked((nint)null);
											if (flag63)
											{
												throw new NullReferenceException();
											}
											TrackEntry current6 = animationState.GetCurrent(part.track);
											bool flag64 = current6 == null;
											num = unchecked((nint)null);
											if (flag64)
											{
												throw new NullReferenceException();
											}
											float num17 = facePartTransitions3.FirstKey(current6.Animation, part.slotIndex);
											num2 = unchecked((nint)null);
											num18 = num17;
											num = part.slotIndex;
											facePartTransitions4 = facePartTransitions3;
										}
										else
										{
											bool flag65 = part == null;
											num18 = 0f;
											num = unchecked((nint)null);
											facePartTransitions4 = facePartTransitions3;
											enumerator6 = (List<object>.Enumerator)facePartTransitions3;
											if (flag65)
											{
												throw new NullReferenceException();
											}
										}
										if (!(num18 > 0f))
										{
											num18 = 2f / 15f;
										}
										float num19 = part.shapeTime / num18;
										num4 = num8 - num19;
										bool flag66 = items3[enumerator6] == null;
										enumerator6 = (List<object>.Enumerator)facePartTransitions4;
										if (!flag66)
										{
											if (slot3.attachment == part.shapeOf && num4 > 0f)
											{
												array2 = ShapeOf(items3[(object)facePartTransitions4]);
												if (array2 != null)
												{
													float[] shape = part.shape;
													bool flag67 = part.shape == null;
													enumerator6 = (List<object>.Enumerator)items3[enumerator6];
													if (!flag67)
													{
														if (array2.Length != shape.Length)
														{
															goto IL_19fb;
														}
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1812489B0");
														if ((object)facePartTransitions5 == null)
														{
															part.realDeform = array;
															num20 = (nint)typeof(float[]);
															goto IL_166d;
														}
														((ExposedList<Slot>)(object)facePartTransitions5).Insert((int)typeof(float[]), (Slot)num);
														bool flag68 = array3 == null;
														num21 = (nint)typeof(float[]);
														enumerator6 = (List<object>.Enumerator)facePartTransitions5;
														if (!flag68)
														{
															part.realDeform = array3;
															((ExposedList<Slot>)(object)facePartTransitions5).Insert((int)typeof(float[]), (Slot)num);
															bool flag69 = obj3 == null;
															num20 = (nint)typeof(float[]);
															facePartTransitions3 = facePartTransitions5;
															num21 = (nint)typeof(float[]);
															if (!flag69)
															{
																goto IL_166d;
															}
															((ExposedList<Slot>)(object)facePartTransitions3).Insert((int)num21, (Slot)num);
															enumerator6 = (List<object>.Enumerator)facePartTransitions3;
														}
														((ExposedList<Slot>)enumerator6).Insert((int)num21, (Slot)num);
													}
													throw new NullReferenceException();
												}
											}
											goto IL_19fb;
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					((List<Part>.Enumerator*)(&enumerator))->Dispose();
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					float num22 = (float)part;
					while (true)
					{
						if (enumerator.MoveNext())
						{
							bool flag70 = skeleton == null;
							List<object>.Enumerator enumerator6 = (List<object>.Enumerator)(&enumerator);
							if (!flag70)
							{
								ExposedList<Slot> slots4 = skeleton.slots;
								bool flag71 = skeleton.slots == null;
								enumerator6 = (List<object>.Enumerator)(&enumerator);
								if (!flag71)
								{
									Slot[] items4 = slots4.Items;
									bool flag72 = part == null;
									enumerator6 = (List<object>.Enumerator)(&enumerator);
									if (!flag72)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+18]");
										object obj4 = 0;
										bool flag73 = slots4.Items == null;
										enumerator6 = (List<object>.Enumerator)(&enumerator);
										if (!flag73)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+18]");
											bool flag74 = (nint)0 >= (nint)items4.Length;
											enumerator6 = (List<object>.Enumerator)(&enumerator);
											if (flag74)
											{
												break;
											}
											object obj5 = items4[obj4];
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+58]");
											if ((nint)0 >= (nint)0)
											{
												float deltaTime2 = Time.deltaTime;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+58]");
												num4 = 0f + deltaTime2;
												bool flag75 = part == null;
												enumerator6 = (List<object>.Enumerator)0;
												if (flag75)
												{
													throw new NullReferenceException();
												}
												num22 = num4 / 0.15f;
												if (num22 < num8)
												{
													bool flag76 = items4[obj4] == null;
													enumerator6 = (List<object>.Enumerator)0;
													if (flag76)
													{
														throw new NullReferenceException();
													}
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3902 @ rsi_v64 (System.Object)+2C]");
													_ = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3902 @ rsi_v64 (System.Object)+2C]");
													float num23 = 0f * num22;
													float num24 = num8 - num22;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+38]");
													nint num25 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+60]");
													object obj6 = num25 * 0;
													num4 = num24 * (float)obj6;
													enumerator6 = (List<object>.Enumerator)0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+28]");
													if ((nint)0 == 0)
													{
														throw new NullReferenceException();
													}
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3902 @ rsi_v64 (System.Object)+20]");
													_ = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3902 @ rsi_v64 (System.Object)+24]");
													_ = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3902 @ rsi_v64 (System.Object)+28]");
													num22 = 0f;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3902 @ rsi_v64 (System.Object)+28]");
													_ = 0;
													if (skeleton.drawOrder == null)
													{
														throw new NullReferenceException();
													}
													ExposedList<Slot> drawOrder = skeleton.drawOrder;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+28]");
													bool flag77 = ((ExposedList<object>)(object)drawOrder).Remove((object)0);
													int num26 = ((ExposedList<object>)(object)skeleton.drawOrder).IndexOf((object)items4[obj4]);
													int index = num26 + 1;
													ExposedList<Slot> drawOrder2 = skeleton.drawOrder;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+28]");
													((ExposedList<object>)(object)drawOrder2).Insert(index, (object)0);
													num2 = 0;
												}
												else
												{
													_ = 3212836864L;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+28]");
													if ((nint)0 == 0)
													{
														throw new NullReferenceException();
													}
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+28]");
													((Slot)0).Attachment = null;
												}
											}
											else
											{
												bool flag78 = part == null;
												enumerator6 = (List<object>.Enumerator)(&enumerator);
												if (flag78)
												{
													throw new NullReferenceException();
												}
											}
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+5C]");
											if ((nint)0 < (nint)0)
											{
												continue;
											}
											float deltaTime3 = Time.deltaTime;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+5C]");
											float num27 = 0f + deltaTime3;
											num4 = num27 / 0.15f;
											float num28 = num8 - num4;
											float num29 = num28;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+3C]");
											float num30 = num29 * 0f;
											if (0f < num30)
											{
												enumerator6 = (List<object>.Enumerator)0;
												if (items4[obj4] == null)
												{
													throw new NullReferenceException();
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+30]");
												if ((nint)0 == 0)
												{
													throw new NullReferenceException();
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3902 @ rsi_v64 (System.Object)+20]");
												_ = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3902 @ rsi_v64 (System.Object)+24]");
												_ = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3902 @ rsi_v64 (System.Object)+28]");
												num22 = 0f;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3902 @ rsi_v64 (System.Object)+28]");
												_ = 0;
												if (skeleton.drawOrder == null)
												{
													throw new NullReferenceException();
												}
												ExposedList<Slot> drawOrder3 = skeleton.drawOrder;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+30]");
												bool flag79 = ((ExposedList<object>)(object)drawOrder3).Remove((object)0);
												int num31 = ((ExposedList<object>)(object)skeleton.drawOrder).IndexOf((object)items4[obj4]);
												int index2 = num31 + 1;
												ExposedList<Slot> drawOrder4 = skeleton.drawOrder;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+30]");
												((ExposedList<object>)(object)drawOrder4).Insert(index2, (object)0);
												num2 = 0;
											}
											else
											{
												_ = 3212836864L;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+30]");
												if ((nint)0 == 0)
												{
													throw new NullReferenceException();
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v675 @ stack_-F0 (FacePartTransitions+Part)+30]");
												((Slot)0).Attachment = null;
											}
											continue;
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						((List<Part>.Enumerator*)(&enumerator))->Dispose();
						return;
					}
					throw new IndexOutOfRangeException();
					IL_166d:
					if (!part.shapeIsOffset)
					{
						nint num32 = (nint)array;
						while (num32 < array2.Length)
						{
							bool flag80 = part == null;
							facePartTransitions3 = facePartTransitions5;
							trackEntry5 = (TrackEntry)num20;
							if (!flag80)
							{
								float[] shape2 = part.shape;
								bool flag81 = part.shape == null;
								facePartTransitions3 = facePartTransitions5;
								trackEntry5 = (TrackEntry)num20;
								if (!flag81)
								{
									bool flag82 = num32 >= shape2.Length;
									facePartTransitions3 = facePartTransitions5;
									trackEntry5 = (TrackEntry)num20;
									if (!flag82)
									{
										bool flag83 = num32 >= array2.Length;
										facePartTransitions3 = facePartTransitions5;
										trackEntry5 = (TrackEntry)num20;
										num = num32;
										if (!flag83)
										{
											float num33 = shape2[num32] - array2[num32];
											shape2[num32] = num33;
											nint num34 = num32 + 1;
											num = num32;
											num32 = num34;
											continue;
										}
										throw new IndexOutOfRangeException();
									}
									throw new IndexOutOfRangeException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						part.shapeIsOffset = true;
						array = null;
					}
					bool flag84 = array2 == null;
					nint num35 = num;
					nint num36 = (nint)array;
					facePartTransitions3 = facePartTransitions5;
					num21 = num20;
					if (!flag84)
					{
						while (num36 < array2.Length)
						{
							bool flag85 = num36 >= array2.Length;
							facePartTransitions3 = facePartTransitions5;
							trackEntry5 = (TrackEntry)num20;
							num = num35;
							if (!flag85)
							{
								bool flag86 = part == null;
								facePartTransitions3 = facePartTransitions5;
								trackEntry5 = (TrackEntry)num20;
								num = num35;
								if (!flag86)
								{
									float[] shape3 = part.shape;
									bool flag87 = part.shape == null;
									facePartTransitions3 = facePartTransitions5;
									trackEntry5 = (TrackEntry)num20;
									num = num35;
									if (!flag87)
									{
										bool flag88 = num36 >= shape3.Length;
										facePartTransitions3 = facePartTransitions5;
										trackEntry5 = (TrackEntry)num20;
										num = num36;
										if (!flag88)
										{
											float num37 = num4 * shape3[num36];
											float num38 = num37 + array2[num36];
											array2[num36] = num38;
											nint num39 = num36 + 1;
											num35 = num36;
											num36 = num39;
											continue;
										}
										throw new IndexOutOfRangeException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new IndexOutOfRangeException();
						}
						bool flag89 = slot3.deform == null;
						facePartTransitions3 = facePartTransitions5;
						trackEntry5 = (TrackEntry)num20;
						num = num35;
						if (!flag89)
						{
							ExposedList<float> exposedList = slot3.deform.Resize(array2.Length);
							ExposedList<float> deform = slot3.deform;
							bool flag90 = slot3.deform == null;
							facePartTransitions3 = facePartTransitions5;
							trackEntry5 = (TrackEntry)num20;
							num = 0;
							if (!flag90)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4428 @ rdx_v103 (Spine.ExposedList`1<System.Single>)+10]");
								Array.Copy(array2, (Array)0, array2.Length);
								num2 = unchecked((nint)null);
								array = null;
								facePartTransitions3 = facePartTransitions2;
								trackEntry5 = (TrackEntry)num20;
								num = array2.Length;
								continue;
							}
							throw new NullReferenceException();
						}
						num21 = (nint)trackEntry5;
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
					IL_19fb:
					part.shape = array;
				}
				throw new IndexOutOfRangeException();
				IL_11af:
				((TrackEntry)(object)part).previous = (TrackEntry)(object)attachment;
				trackEntry5 = (TrackEntry)flag2;
				num = num16;
			}
			throw new IndexOutOfRangeException();
			IL_0ca8:
			facePartTransitions2.holdEyeDetails = false;
			num4 = num9;
			num2 = num10;
			goto IL_0ccb;
		}
		throw new NullReferenceException();
	}

	private static void Overlay(ExposedList<Slot> order, Slot slot, Slot over, float alpha)
	{
		over.r = slot.r;
		over.g = slot.g;
		over.a = alpha;
		over.b = slot.b;
		bool flag = ((ExposedList<object>)(object)order).Remove((object)over);
		int num = ((ExposedList<object>)(object)order).IndexOf((object)slot);
		int index = num + 1;
		((ExposedList<object>)(object)order).Insert(index, (object)over);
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
			float animationTime = entry.AnimationTime;
			bool flag = animationTime < num;
			return !flag;
		}
		return false;
	}

	private bool KeyedByOtherTrack(AnimationState state, int slotIndex)
	{
		//IL_0020: Expected Obj, but got I4
		//IL_0029: Expected Obj, but got I4
		//IL_0072: Expected Obj, but got I4
		//IL_020d: Expected I4, but got Obj
		//IL_01d1: Unknown result type (might be due to invalid IL or missing references)
		//IL_01d6: Expected Obj, but got Unknown
		//IL_0116: Expected Obj, but got I
		//IL_0187: Expected Obj, but got I
		//IL_01ba: Expected Obj, but got I
		AnimationState animationState = default;
		ExposedList<TrackEntry> tracks = animationState.tracks;
		object obj = 1;
		object obj2 = 1;
		FacePartTransitions facePartTransitions = this;
		while (true)
		{
			if ((nint)obj2 < tracks.Count)
			{
				if ((nint)obj >= 3)
				{
					List<Part> list = parts;
					object obj3 = list._size + 3;
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3))
					{
						goto IL_01c8;
					}
				}
				if ((nint)obj != 2 || over == null)
				{
					facePartTransitions = (FacePartTransitions)(object)tracks.Items;
					object obj4 = obj;
					CancellationTokenSource cancellationTokenSource = ((MonoBehaviour)facePartTransitions).m_CancellationTokenSource;
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4) >= System.Runtime.CompilerServices.Unsafe.As<CancellationTokenSource, UIntPtr>(ref cancellationTokenSource))
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v130 @ rcx_v6 (FacePartTransitions)+20+v79 @ rbx_v4*8]");
					TrackEntry trackEntry = (TrackEntry)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v130 @ rcx_v6 (FacePartTransitions)+20+v79 @ rbx_v4*8]");
					if ((nint)0 != 0)
					{
						float num = FirstKey(trackEntry.Animation, slotIndex);
						bool flag = num < 0f;
						facePartTransitions = this;
						if (!flag)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rcx_v1 (FacePartTransitions)+20+v79 @ rbx_v4*8]");
							float animationTime = ((TrackEntry)0).AnimationTime;
							bool flag2 = !(animationTime < num);
							num = animationTime;
							animationState = null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v130 @ rcx_v6 (FacePartTransitions)+20+v79 @ rbx_v4*8]");
							facePartTransitions = (FacePartTransitions)0;
							if (flag2)
							{
								return true;
							}
						}
					}
				}
				goto IL_01c8;
			}
			return false;
			IL_01c8:
			obj++;
			obj2 = obj;
		}
		IndexOutOfRangeException ex = new IndexOutOfRangeException();
		return (byte)(int)ex != 0;
	}

	private unsafe float FirstKey(Animation animation, int slotIndex)
	{
		//IL_002e: Expected VT, but got Ref
		//IL_0057: Expected F4, but got VT
		//IL_0081: Expected F4, but got VT
		//IL_031f: Expected F4, but got I4
		//IL_024f: Expected VT, but got Ref
		//IL_00d1: Expected I, but got Obj
		//IL_00e1: Expected Obj, but got I
		//IL_0161: Expected Obj, but got I4
		//IL_02ce: Expected Obj, but got I4
		//IL_011d: Expected Obj, but got I
		//IL_0153: Expected Obj, but got I4
		//IL_01aa: Expected VT, but got I
		//IL_01c9: Expected F4, but got VT
		//IL_01f9: Expected F4, but got VT
		//IL_0217: Expected F4, but got I
		(Animation, int) tuple = (animation, slotIndex);
		ExposedList<object>.Enumerator enumerator = default;
		if (!((Dictionary<(object, int), float>)(object)firstKeyCache).TryGetValue(((object, int))(&enumerator), out float value))
		{
			bool flag = animation == null;
			float num = (float)tuple;
			if (!flag)
			{
				bool flag2 = animation.timelines == null;
				num = (float)tuple;
				if (!flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180ED5740");
					ExposedList<object>.Enumerator enumerator2 = default;
					object obj = default;
					float num4;
					while (true)
					{
						object obj5;
						if (enumerator2.MoveNext())
						{
							if (obj == null)
							{
								continue;
							}
							object obj2 = obj;
							nint num2 = (nint)typeof(AttachmentTimeline);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ r8_v12 (Il2CppClass<Spine.AttachmentTimeline>)+130]");
							object obj3 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v110 @ r9_v12+130]");
							nint num3 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ r8_v12 (Il2CppClass<Spine.AttachmentTimeline>)+130]");
							if (num3 >= 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v110 @ r9_v12+C8]");
								object obj4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v442 @ rax_v30+FFFFFFF8+v428 @ rax_v23*8]");
								if (0 == (nint)typeof(AttachmentTimeline))
								{
									obj5 = 1;
									goto IL_02b6;
								}
							}
							obj5 = 0;
							goto IL_02b6;
						}
						((ExposedList<Timeline>.Enumerator*)(&enumerator2))->Dispose();
						num4 = -1f;
						break;
						IL_02b6:
						bool flag3 = obj5 == null;
						object obj6 = 0;
						if (!flag3)
						{
							obj6 = obj;
						}
						if (obj6 == null)
						{
							continue;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v141 @ rax_v26+20]");
						if ((nint)0 == slotIndex)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v141 @ rax_v26+18]");
							(Animation, int) tuple2 = ((Animation, int))0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v141 @ rax_v26+18]");
							bool flag4 = (nint)0 == 0;
							num = (float)enumerator;
							if (!flag4)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v116 @ rcx_v4 (System.ValueTuple`2<Spine.Animation, System.Int32>)+18]");
								bool flag5 = (nint)0 <= (nint)0;
								num = (float)enumerator;
								if (!flag5)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v116 @ rcx_v4 (System.ValueTuple`2<Spine.Animation, System.Int32>)+20]");
									num4 = 0f;
									((ExposedList<Timeline>.Enumerator*)(&enumerator2))->Dispose();
									break;
								}
								throw new IndexOutOfRangeException();
							}
							throw new NullReferenceException();
						}
					}
					(Animation, int) tuple3 = (animation, slotIndex);
					bool flag6 = firstKeyCache == null;
					num = 0f;
					if (!flag6)
					{
						(Animation, int) tuple4 = default;
						((Dictionary<(object, int), float>)(object)firstKeyCache)[((object, int))(&tuple4)] = num4;
						return num4;
					}
					throw new NullReferenceException();
				}
			}
			throw new NullReferenceException();
		}
		return value;
	}

	private unsafe static bool Handles(Animation animation, int slotIndex, Attachment attachment)
	{
		//IL_0200: Expected I4, but got Obj
		//IL_00a9: Expected I, but got Obj
		//IL_00b9: Expected Obj, but got I
		//IL_0139: Expected Obj, but got I4
		//IL_023e: Expected Obj, but got I4
		//IL_00f5: Expected Obj, but got I
		//IL_012b: Expected Obj, but got I4
		//IL_018c: Expected Obj, but got I
		ExposedList<object>.Enumerator enumerator = default;
		if (attachment != null)
		{
			if (Deforms(animation, slotIndex, attachment))
			{
				goto IL_01c9;
			}
			if (animation == null || animation.timelines == null)
			{
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180ED5740");
			object obj = default;
			while (enumerator.MoveNext())
			{
				if (obj == null)
				{
					continue;
				}
				object obj2 = obj;
				nint num = (nint)typeof(AttachmentTimeline);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v232 @ r8_v6 (Il2CppClass<Spine.AttachmentTimeline>)+130]");
				object obj3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v195 @ r9_v5+130]");
				nint num2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v232 @ r8_v6 (Il2CppClass<Spine.AttachmentTimeline>)+130]");
				object obj5;
				if (num2 >= 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v195 @ r9_v5+C8]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v297 @ rax_v18+FFFFFFF8+v283 @ rax_v12*8]");
					if (0 == (nint)typeof(AttachmentTimeline))
					{
						obj5 = 1;
						goto IL_0226;
					}
				}
				obj5 = 0;
				goto IL_0226;
				IL_0226:
				bool flag = obj5 == null;
				object obj6 = 0;
				if (!flag)
				{
					obj6 = obj;
				}
				if (obj6 == null)
				{
					continue;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v239 @ rcx_v11+20]");
				if ((nint)0 != slotIndex)
				{
					continue;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v239 @ rcx_v11+28]");
				int num3 = Array.IndexOf((object[])0, attachment.Name);
				if (num3 < 0)
				{
					continue;
				}
				goto IL_01ad;
			}
			((ExposedList<Timeline>.Enumerator*)(&enumerator))->Dispose();
		}
		return false;
		IL_01c9:
		return true;
		IL_01ad:
		((ExposedList<Timeline>.Enumerator*)(&enumerator))->Dispose();
		goto IL_01c9;
	}

	private unsafe static bool Deforms(Animation animation, int slotIndex, Attachment attachment)
	{
		//IL_000d: Expected I, but got Obj
		//IL_001b: Expected I, but got Obj
		//IL_002b: Expected Obj, but got I
		//IL_00ab: Expected Obj, but got I4
		//IL_0067: Expected Obj, but got I
		//IL_009d: Expected Obj, but got I4
		//IL_02e6: Expected I4, but got Obj
		//IL_013e: Expected I, but got Obj
		//IL_014e: Expected Obj, but got I
		//IL_01ce: Expected Obj, but got I4
		//IL_0324: Expected Obj, but got I4
		//IL_018a: Expected Obj, but got I
		//IL_01c0: Expected Obj, but got I4
		if (attachment == null)
		{
			goto IL_0278;
		}
		nint num = (nint)attachment;
		nint num2 = (nint)typeof(VertexAttachment);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rdx_v3 (Il2CppClass<Spine.VertexAttachment>)+130]");
		object obj = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v49 @ r8_v3 (Il2CppClass<Spine.Attachment>)+130]");
		nint num3 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rdx_v3 (Il2CppClass<Spine.VertexAttachment>)+130]");
		object obj3;
		if (num3 >= 0)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v49 @ r8_v3 (Il2CppClass<Spine.Attachment>)+C8]");
			object obj2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v133 @ rax_v26+FFFFFFF8+v51 @ rax_v5*8]");
			if (0 == (nint)typeof(VertexAttachment))
			{
				obj3 = 1;
				goto IL_02b6;
			}
		}
		obj3 = 0;
		goto IL_02b6;
		IL_0278:
		return false;
		IL_02b6:
		bool flag = obj3 == null;
		Attachment attachment2 = null;
		if (!flag)
		{
			attachment2 = attachment;
		}
		if (attachment2 != null)
		{
			if (animation == null || animation.timelines == null)
			{
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180ED5740");
			ExposedList<object>.Enumerator enumerator = default;
			object obj4 = default;
			while (enumerator.MoveNext())
			{
				if (obj4 == null)
				{
					continue;
				}
				object obj5 = obj4;
				nint num4 = (nint)typeof(DeformTimeline);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v171 @ r8_v7 (Il2CppClass<Spine.DeformTimeline>)+130]");
				object obj6 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v160 @ r9_v5+130]");
				nint num5 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v171 @ r8_v7 (Il2CppClass<Spine.DeformTimeline>)+130]");
				object obj8;
				if (num5 >= 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v160 @ r9_v5+C8]");
					object obj7 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v383 @ rax_v23+FFFFFFF8+v369 @ rax_v13*8]");
					if (0 == (nint)typeof(DeformTimeline))
					{
						obj8 = 1;
						goto IL_030c;
					}
				}
				obj8 = 0;
				goto IL_030c;
				IL_030c:
				bool flag2 = obj8 == null;
				object obj9 = 0;
				if (!flag2)
				{
					obj9 = obj4;
				}
				if (obj9 == null)
				{
					continue;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v323 @ rax_v16+28]");
				if ((nint)0 == slotIndex)
				{
					if (attachment2 == null)
					{
						throw new NullReferenceException();
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v323 @ rax_v16+30]");
					nint num6 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v83 @ rdi_v5 (Spine.Attachment)+20]");
					if (num6 == 0)
					{
						((ExposedList<Timeline>.Enumerator*)(&enumerator))->Dispose();
						return true;
					}
				}
			}
			((ExposedList<Timeline>.Enumerator*)(&enumerator))->Dispose();
		}
		goto IL_0278;
	}

	private unsafe static string FirstAttachmentName(Animation animation, int slotIndex)
	{
		//IL_0047: Expected I, but got Obj
		//IL_0057: Expected Obj, but got I
		//IL_00d7: Expected Obj, but got I4
		//IL_01d0: Expected Obj, but got I4
		//IL_0093: Expected Obj, but got I
		//IL_00c9: Expected Obj, but got I4
		//IL_0120: Expected Obj, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180ED5740");
		ExposedList<object>.Enumerator enumerator = default;
		object obj = default;
		while (true)
		{
			object obj5;
			if (enumerator.MoveNext())
			{
				if (obj == null)
				{
					continue;
				}
				object obj2 = obj;
				nint num = (nint)typeof(AttachmentTimeline);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v92 @ r8_v5 (Il2CppClass<Spine.AttachmentTimeline>)+130]");
				object obj3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v74 @ r9_v4+130]");
				nint num2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v92 @ r8_v5 (Il2CppClass<Spine.AttachmentTimeline>)+130]");
				if (num2 >= 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v74 @ r9_v4+C8]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rax_v21+FFFFFFF8+v258 @ rax_v13*8]");
					if (0 == (nint)typeof(AttachmentTimeline))
					{
						obj5 = 1;
						goto IL_01b8;
					}
				}
				obj5 = 0;
				goto IL_01b8;
			}
			((ExposedList<Timeline>.Enumerator*)(&enumerator))->Dispose();
			return null;
			IL_01b8:
			bool flag = obj5 == null;
			object obj6 = 0;
			if (!flag)
			{
				obj6 = obj;
			}
			if (obj6 == null)
			{
				continue;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v96 @ rax_v16+20]");
			if ((nint)0 != slotIndex)
			{
				continue;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v96 @ rax_v16+28]");
			Animation animation2 = (Animation)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v96 @ rax_v16+28]");
			if ((nint)0 != 0)
			{
				if ((nint)animation2.timelines <= 0)
				{
					break;
				}
				((ExposedList<Timeline>.Enumerator*)(&enumerator))->Dispose();
				return (string)(object)animation2.timelineIds;
			}
			throw new NullReferenceException();
		}
		throw new IndexOutOfRangeException();
	}

	public FacePartTransitions()
	{
		List<EyeDetail> list = new List<EyeDetail>();
		eyeDetails = list;
		parts = new List<Part>();
		byEvent = new Dictionary<string, Part>();
		firstKeyCache = new Dictionary<(Animation, int), float>();
	}
}
