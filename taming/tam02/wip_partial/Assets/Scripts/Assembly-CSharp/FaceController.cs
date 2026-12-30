using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Spine;
using Spine.Unity;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Animation = Spine.Animation;
using AnimationState = Spine.AnimationState;

public class FaceController : MonoBehaviour
{
	[Header("Face Spine")]
	[SerializeField]
	private SkeletonGraphic faceSkeleton;

	[Header("Arousal Blush")]
	[Tooltip("Arousal where the Blush overlay starts to show")]
	[SerializeField]
	private float blushStartArousal = 20f;

	[Tooltip("Arousal where the Blush overlay is fully shown")]
	[SerializeField]
	private float blushFullArousal = 80f;

	[Tooltip("How fast the blush follows the target (alpha per second)")]
	[SerializeField]
	private float blushFadeSpeed = 1.5f;

	[Header("Pussy Cut Toggle (poses 1 / 3)")]
	[Tooltip("Toggle button Pos X / Y inside the Face object (anchor and pivot are centered)")]
	[SerializeField]
	private Vector2 toggleOffset = (Vector2)3244294144L;

	[SerializeField]
	private Vector2 toggleSize;

	[SerializeField]
	private int toggleFontSize;

	[SerializeField]
	private float toggleHoverScale;

	[SerializeField]
	private Color toggleColor;

	[SerializeField]
	private Color toggleTextColor;

	private bool pussyToggle;

	private bool displayingPussy;

	private GameObject toggleObject;

	private CanvasGroup toggleGroup;

	private Text toggleLabel;

	private int currentPose;

	private bool currentIsSub2_2;

	private string currentIdleName;

	private TrackEntry blushEntry;

	private const int Pose3Track = 7;

	public SkeletonGraphic Skeleton => faceSkeleton;

	public bool PussyShown
	{
		get
		{
			if (currentPose == 2 && !currentIsSub2_2)
			{
				return true;
			}
			if (pussyToggle && (currentPose == 1 || currentPose == 3))
			{
				bool needsFace = NeedsFace;
				return (byte)((needsFace ? 1u : 0u) ^ 1u) != 0;
			}
			return false;
		}
	}

	private bool TogglePussyShown
	{
		get
		{
			if (pussyToggle && (currentPose == 1 || currentPose == 3))
			{
				bool needsFace = NeedsFace;
				return (byte)((needsFace ? 1u : 0u) ^ 1u) != 0;
			}
			return false;
		}
	}

	private bool IsTogglePose
	{
		get
		{
			//IL_0038: Expected Obj, but got I4
			if (currentPose == 1)
			{
				return true;
			}
			object obj = currentPose - 3;
			return obj == null;
		}
	}

	private static bool NeedsFace
	{
		get
		{
			//IL_0179: Expected I4, but got Obj
			if (!(RageReaction.Instance != null))
			{
				goto IL_0086;
			}
			RageReaction rageReaction = RageReaction.Instance;
			if ((object)RageReaction.Instance != null)
			{
				if (!rageReaction.IsPlaying)
				{
					RageReaction rageReaction2 = RageReaction.Instance;
					if ((object)RageReaction.Instance == null)
					{
						goto IL_016b;
					}
					if (!rageReaction2.IsUILocked)
					{
						goto IL_0086;
					}
				}
				goto IL_0157;
			}
			goto IL_016b;
			IL_016b:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0086:
			if (SMMassage.Instance != null)
			{
				SMMassage sMMassage = SMMassage.Instance;
				if ((object)SMMassage.Instance == null)
				{
					goto IL_016b;
				}
				if (sMMassage.IsActive)
				{
					goto IL_0157;
				}
			}
			if (MassageStateManager.Instance != null)
			{
				MassageStateManager massageStateManager = MassageStateManager.Instance;
				if ((object)MassageStateManager.Instance == null || massageStateManager.State == null)
				{
					goto IL_016b;
				}
				if (massageStateManager.State.IsSessionOver)
				{
					goto IL_0157;
				}
			}
			return MassageTutorial.IsGuiding;
			IL_0157:
			return true;
		}
	}

	private bool isPantyOn
	{
		get
		{
			//IL_004c: Expected I4, but got Obj
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager.State;
				if (massageStateManager.State != null)
				{
					return massageState.arinPantyOn;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	private bool isBraOn
	{
		get
		{
			//IL_004c: Expected I4, but got Obj
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager.State;
				if (massageStateManager.State != null)
				{
					return massageState.arinBraOn;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public bool BlushSuppressed { get; set; }

	private bool IsIdleShown
	{
		get
		{
			//IL_0166: Expected I4, but got Obj
			if (faceSkeleton != null)
			{
				if ((object)faceSkeleton != null)
				{
					AnimationState animationState = faceSkeleton.AnimationState;
					if (animationState != null)
					{
						TrackEntry current = animationState.GetCurrent(0);
						if (current == null)
						{
							goto IL_014c;
						}
						Animation animation = current.animation;
						if (current.animation != null)
						{
							string pussyCutAnimation = PussyCutAnimation;
							bool flag = animation.name == pussyCutAnimation;
							if (flag)
							{
								goto IL_014c;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
							if ((nint)0 == (flag ? 1 : 0))
							{
								_ = 1;
							}
							string value = "pose1/" + "idle/";
							if (animation.name != null)
							{
								return animation.name.StartsWith(value);
							}
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			return false;
			IL_014c:
			return true;
		}
	}

	private string PussyCutAnimation
	{
		get
		{
			if (faceSkeleton != null)
			{
				if ((object)faceSkeleton != null)
				{
					Skeleton skeleton = faceSkeleton.Skeleton;
					if (skeleton == null)
					{
						goto IL_0123;
					}
					if ((object)faceSkeleton != null)
					{
						Skeleton skeleton2 = faceSkeleton.Skeleton;
						if (skeleton2 != null && skeleton2.Data != null)
						{
							Animation animation = skeleton2.data.FindAnimation("pussy");
							if (animation == null)
							{
								return "pose2";
							}
							goto IL_0123;
						}
					}
				}
				return (string)(object)new NullReferenceException();
			}
			goto IL_0123;
			IL_0123:
			return "pussy";
		}
	}

	public string PainLoopPath
	{
		get
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A716D]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text = FindNewFace(faceSkeleton, "pain_line");
			if (text == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
				if (0 == (nint)text)
				{
					_ = 1;
				}
				return "pose1/" + "Pain_Loop";
			}
			return text;
		}
	}

	public bool AnnoyedOverlayOn { get; private set; }

	private void Start()
	{
		currentIsSub2_2 = false;
		string text = ResolveIdleName();
		currentIdleName = text;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7173]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		string animName;
		if (pussyToggle && (currentPose == 1 || currentPose == 3) && !NeedsFace)
		{
			animName = PussyCutAnimation;
		}
		else
		{
			string text2 = "idle/" + currentIdleName;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			animName = "pose1/" + text2;
		}
		PlayFace(faceSkeleton, animName, loop: true);
		ApplyPoseSlots(1);
		BuildToggle();
		GameObject gameObject = base.gameObject;
		PussyCutNarration pussyCutNarration = gameObject.AddComponent<PussyCutNarration>();
		pussyCutNarration.Init(this);
		GameObject gameObject2 = base.gameObject;
		FacePartTransitions facePartTransitions = gameObject2.AddComponent<FacePartTransitions>();
		facePartTransitions.Init(faceSkeleton);
		if (faceSkeleton != null)
		{
			AnimationState animationState = faceSkeleton.AnimationState;
			AnimationState.TrackEntryDelegate value = CutWithoutMix;
			animationState.Start += value;
		}
		Action value2 = RefreshToggleLabel;
		LanguageManager.OnLanguageChanged += value2;
	}

	private void OnDestroy()
	{
		Action value = RefreshToggleLabel;
		LanguageManager.OnLanguageChanged -= value;
	}

	private void UpdateBlush()
	{
		//IL_01c5: Expected Obj, but got I4
		//IL_0294: Expected F4, but got I4
		//IL_01a2: Expected Obj, but got I
		//IL_01b7: Expected Obj, but got I
		//IL_02d7: Unknown result type (might be due to invalid IL or missing references)
		//IL_02dc: Expected Obj, but got Unknown
		//IL_02e4: Invalid comparison between F4 and Obj
		if (!(faceSkeleton != null))
		{
			return;
		}
		AnimationState animationState = faceSkeleton.AnimationState;
		if (animationState == null)
		{
			return;
		}
		if (blushEntry != null)
		{
			AnimationState animationState2 = faceSkeleton.AnimationState;
			TrackEntry current = animationState2.GetCurrent(1);
			if (current == blushEntry)
			{
				goto IL_015b;
			}
		}
		Skeleton skeleton = faceSkeleton.Skeleton;
		Animation animation = skeleton.data.FindAnimation("Blush");
		if (animation != null)
		{
			AnimationState animationState3 = faceSkeleton.AnimationState;
			TrackEntry trackEntry = animationState3.SetAnimation(1, "Blush", loop: true);
			blushEntry = trackEntry;
			TrackEntry trackEntry2 = blushEntry;
			trackEntry2.alpha = 0f;
			goto IL_015b;
		}
		return;
		IL_015b:
		object obj2;
		if (MassageStateManager.Instance != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804E8E70");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v188 @ rax_v18+20]");
			object obj = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v189 @ rax_v19+20]");
			obj2 = 0;
		}
		else
		{
			obj2 = 0;
		}
		float num3;
		if (!BlushSuppressed && !PussyShown)
		{
			bool flag = blushStartArousal == blushFullArousal;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 0000000180560070h\"");
			if (!flag)
			{
				float num = (float)obj2 - blushStartArousal;
				float num2 = blushFullArousal - blushStartArousal;
				num3 = num / num2;
				if (!(0f > num3))
				{
					if (num3 > 1f)
					{
						num3 = 1f;
					}
					goto IL_0381;
				}
			}
		}
		num3 = 0f;
		goto IL_0381;
		IL_0381:
		TrackEntry trackEntry3 = blushEntry;
		float deltaTime = Time.deltaTime;
		float num4 = deltaTime * blushFadeSpeed;
		float num5 = num3 - trackEntry3.alpha;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
		object obj3 = num5 & 0;
		float alpha;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num4) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3))
		{
			float num6 = num3 - trackEntry3.alpha;
			bool flag2 = !(num6 < 0f);
			float num7 = 1f;
			if (!flag2)
			{
				num7 = -1f;
			}
			float num8 = num7 * num4;
			alpha = num8 + trackEntry3.alpha;
		}
		else
		{
			alpha = num3;
		}
		trackEntry3.alpha = alpha;
	}

	private void Update()
	{
		//IL_02ad: Expected F4, but got I4
		//IL_05e8: Unknown result type (might be due to invalid IL or missing references)
		//IL_05ed: Expected Obj, but got Unknown
		//IL_05f5: Invalid comparison between F4 and Obj
		//IL_00e7: Expected Obj, but got I4
		//IL_04b5: Expected I4, but got Obj
		//IL_013a: Expected Obj, but got I4
		//IL_01ac: Expected Obj, but got I4
		UpdateBlush();
		SyncPose3Overlay();
		if (!(toggleGroup != null))
		{
			goto IL_03a1;
		}
		if ((currentPose != 1 && currentPose != 3) || NeedsFace || !(faceSkeleton != null))
		{
			goto IL_022e;
		}
		AnimationState animationState = faceSkeleton.AnimationState;
		TrackEntry current = animationState.GetCurrent(0);
		bool flag = current == null;
		object obj = 0;
		string text = null;
		if (!flag)
		{
			Animation animation = current.animation;
			string pussyCutAnimation = PussyCutAnimation;
			bool flag2 = animation.name == pussyCutAnimation;
			obj = 0;
			text = pussyCutAnimation;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
				if ((nint)0 == (flag2 ? 1 : 0))
				{
					_ = 1;
				}
				string text2 = "pose1/" + "idle/";
				bool flag3 = animation.name.StartsWith(text2);
				bool flag4 = !flag3;
				obj = 0;
				text = text2;
				if (flag4)
				{
					goto IL_022e;
				}
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502650");
		UnityEngine.Object obj2 = default;
		bool flag5;
		if (!(obj2 != null))
		{
			flag5 = true;
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502650");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v353 @ rax_v46+20]");
			bool flag6 = (nint)0 == 0;
			flag5 = flag6;
		}
		goto IL_0597;
		IL_03a1:
		bool flag7;
		if (pussyToggle && (currentPose == 1 || currentPose == 3))
		{
			bool needsFace = NeedsFace;
			flag7 = (byte)((needsFace ? 1u : 0u) ^ 1u) != 0;
		}
		else
		{
			flag7 = false;
		}
		if (flag7 == displayingPussy || !(faceSkeleton != null))
		{
			return;
		}
		displayingPussy = flag7;
		string pussyCutAnimation2 = PussyCutAnimation;
		AnimationState animationState2 = faceSkeleton.AnimationState;
		TrackEntry current2 = animationState2.GetCurrent(0);
		bool flag8;
		if (current2 == null)
		{
			flag8 = (byte)(int)current2 != 0;
		}
		else
		{
			Animation animation2 = current2.animation;
			flag8 = animation2.name == pussyCutAnimation2;
		}
		if (!flag7)
		{
			if (flag8)
			{
				PlayForPose(currentPose, currentIsSub2_2);
			}
			ApplyPoseSlots(currentPose);
		}
		else if (!flag8)
		{
			PlayFace(faceSkeleton, pussyCutAnimation2, loop: true);
		}
		RefreshToggleLabel();
		return;
		IL_0597:
		if (flag5 && !toggleObject.activeSelf)
		{
			toggleObject.SetActive(value: true);
		}
		float alpha = toggleGroup.alpha;
		float num = ((!flag5) ? 0f : 1f);
		float deltaTime = Time.deltaTime;
		float num2 = deltaTime / 0.15f;
		float num3 = num - alpha;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
		object obj3 = num3 & 0;
		float alpha2;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3))
		{
			float num4 = num - alpha;
			bool flag9 = !(num4 < 0f);
			float num5 = 1f;
			if (!flag9)
			{
				num5 = -1f;
			}
			float num6 = num5 * num2;
			alpha2 = num6 + alpha;
		}
		else
		{
			alpha2 = num;
		}
		toggleGroup.alpha = alpha2;
		toggleGroup.blocksRaycasts = flag5;
		toggleGroup.interactable = flag5;
		if (!flag5)
		{
			float alpha3 = toggleGroup.alpha;
			if (!(0f < alpha3) && toggleObject.activeSelf)
			{
				toggleObject.SetActive(value: false);
			}
		}
		goto IL_03a1;
		IL_022e:
		flag5 = false;
		goto IL_0597;
	}

	private void SyncPose3Overlay()
	{
		//IL_0158: Expected I4, but got Obj
		//IL_02b7: Expected F4, but got I4
		if (!(faceSkeleton != null))
		{
			return;
		}
		AnimationState animationState = faceSkeleton.AnimationState;
		if (animationState == null)
		{
			return;
		}
		bool flag2;
		if (currentPose == 3 && (!pussyToggle || NeedsFace))
		{
			Skeleton skeleton = faceSkeleton.Skeleton;
			Animation animation = skeleton.data.FindAnimation("pose3");
			bool flag = animation == null;
			flag2 = !flag;
		}
		else
		{
			flag2 = false;
		}
		AnimationState animationState2 = faceSkeleton.AnimationState;
		TrackEntry current = animationState2.GetCurrent(7);
		bool flag3;
		if (current == null)
		{
			flag3 = (byte)(int)current != 0;
		}
		else
		{
			Animation animation2 = current.animation;
			if (animation2.name == "pose3")
			{
				flag3 = true;
			}
			else if (current.next == null)
			{
				flag3 = false;
			}
			else
			{
				TrackEntry next = current.next;
				Animation animation3 = next.animation;
				flag3 = animation3.name == "pose3";
			}
		}
		if (flag2 != flag3)
		{
			float mixDuration;
			if (pussyToggle && (currentPose == 1 || currentPose == 3) && !NeedsFace)
			{
				mixDuration = 0f;
			}
			else
			{
				AnimationState animationState3 = faceSkeleton.AnimationState;
				AnimationStateData data = animationState3.data;
				mixDuration = data.defaultMix;
			}
			if (!flag2)
			{
				AnimationState animationState4 = faceSkeleton.AnimationState;
				TrackEntry trackEntry = animationState4.SetEmptyAnimation(7, mixDuration);
				return;
			}
			AnimationState animationState5 = faceSkeleton.AnimationState;
			TrackEntry trackEntry2 = animationState5.SetEmptyAnimation(7, 0f);
			AnimationState animationState6 = faceSkeleton.AnimationState;
			float delay = default;
			TrackEntry trackEntry3 = animationState6.AddAnimation(7, "pose3", loop: true, delay);
			trackEntry3.mixDuration = mixDuration;
		}
	}

	private void CutWithoutMix(TrackEntry entry)
	{
		TrackEntry mixingFrom = entry.mixingFrom;
		if (entry.mixingFrom == null)
		{
			return;
		}
		string pussyCutAnimation = PussyCutAnimation;
		Animation animation = mixingFrom.animation;
		if (animation.name != pussyCutAnimation)
		{
			Animation animation2 = entry.animation;
			if (!(animation2.name == pussyCutAnimation))
			{
				return;
			}
		}
		entry.mixDuration = 0f;
	}

	private void OnToggleClicked()
	{
		bool flag = !pussyToggle;
		pussyToggle = flag;
		RefreshToggleLabel();
	}

	private unsafe void BuildToggle()
	{
		//IL_00c5: Expected VT, but got Obj
		//IL_0188: Expected VT, but got Obj
		//IL_0123: Expected I, but got Obj
		//IL_0133: Expected Obj, but got I
		//IL_021b: Expected VT, but got Obj
		//IL_01b6: Expected I, but got Obj
		//IL_01c6: Expected Obj, but got I
		//IL_0249: Expected I, but got Obj
		//IL_0259: Expected Obj, but got I
		//IL_02e0: Expected Obj, but got I4
		//IL_032f: Expected Obj, but got I4
		//IL_0ca4: Expected Obj, but got I4
		//IL_0cb2: Expected I, but got Obj
		//IL_0407: Expected F4, but got I
		//IL_0436: Expected Obj, but got I4
		//IL_043e: Expected Obj, but got VT
		//IL_04ab: Expected Obj, but got I4
		//IL_04b1: Expected Obj, but got I
		//IL_04d4: Expected I, but got Obj
		//IL_04ee: Expected Obj, but got I
		//IL_04fb: Expected VT, but got Ref
		//IL_051e: Expected Obj, but got I4
		//IL_0526: Expected Obj, but got Ref
		//IL_056e: Expected Obj, but got I4
		//IL_0574: Expected Obj, but got I
		//IL_05c8: Expected Obj, but got I4
		//IL_05d3: Expected Obj, but got I
		//IL_061e: Expected Obj, but got I4
		//IL_0684: Expected Obj, but got I4
		//IL_06d3: Expected F4, but got I4
		//IL_06dc: Expected Obj, but got I4
		//IL_0728: Expected F4, but got I4
		//IL_0731: Expected Obj, but got I4
		//IL_0737: Expected Obj, but got I
		//IL_0792: Expected VT, but got Obj
		//IL_07ae: Expected F4, but got I4
		//IL_07b7: Expected Obj, but got I4
		//IL_0879: Expected VT, but got Obj
		//IL_0802: Expected I, but got Obj
		//IL_0812: Expected Obj, but got I
		//IL_0834: Expected F4, but got I4
		//IL_083d: Expected Obj, but got I4
		//IL_093f: Expected F4, but got I4
		//IL_0948: Expected Obj, but got I4
		//IL_08a7: Expected I, but got Obj
		//IL_08b7: Expected Obj, but got I
		//IL_08d9: Expected F4, but got I4
		//IL_08e2: Expected Obj, but got I4
		//IL_0994: Expected F4, but got I4
		//IL_099d: Expected Obj, but got I4
		//IL_0d28: Expected F4, but got I4
		//IL_0d31: Expected Obj, but got I4
		//IL_0d3f: Expected I, but got Obj
		//IL_0d87: Expected I, but got Obj
		//IL_0da7: Expected F4, but got I
		//IL_0a48: Expected Obj, but got I4
		//IL_0aaa: Expected Obj, but got I4
		//IL_0ab4: Expected Obj, but got I4
		//IL_0acf: Expected I, but got Obj
		//IL_0ae9: Expected Obj, but got I
		//IL_0af8: Expected VT, but got Ref
		//IL_0b12: Expected Obj, but got I4
		//IL_0b1a: Expected Obj, but got Ref
		//IL_0b66: Expected Obj, but got I4
		//IL_0b6f: Expected Obj, but got I4
		//IL_0b8a: Expected I, but got Obj
		//IL_0b9a: Expected Obj, but got I
		//IL_0bca: Expected Obj, but got I4
		RectTransform rectTransform2;
		Type[] array;
		UnityEngine.Object obj;
		Graphic graphic;
		if (faceSkeleton != null)
		{
			graphic = faceSkeleton;
			bool flag = (object)faceSkeleton == null;
			obj = null;
			array = null;
			if (flag)
			{
				goto IL_0bfd;
			}
			RectTransform rectTransform = faceSkeleton.rectTransform;
			rectTransform2 = rectTransform;
		}
		else
		{
			rectTransform2 = null;
		}
		if (!(rectTransform2 != null))
		{
			return;
		}
		Type[] array2 = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag2 = array2 == null;
		obj = null;
		array = null;
		graphic = (Graphic)(object)typeof(RectTransform);
		if (!flag2)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v765 @ rdx_v81 (Il2CppClass<System.Type[]>)+40]");
				obj = (UnityEngine.Object)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj2 = default;
				bool flag3 = obj2 == null;
				array = null;
				graphic = (Graphic)(object)typeFromHandle;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array2[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v945 @ rdx_v79 (Il2CppClass<System.Type[]>)+40]");
				object obj3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj4 = default;
				bool flag4 = obj4 == null;
				array = null;
				Type type2 = typeFromHandle2;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array2[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Button));
			if ((object)typeFromHandle3 != null)
			{
				nint num3 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1019 @ rdx_v77 (Il2CppClass<System.Type[]>)+40]");
				object obj5 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj6 = default;
				bool flag5 = obj6 == null;
				array = null;
				Type type4 = typeFromHandle3;
				if (flag5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type5 = default;
					throw type5;
				}
			}
			array2[2] = typeFromHandle3;
			GameObject gameObject = (toggleObject = new GameObject("PussyCutToggle", array2));
			bool flag6 = (object)toggleObject == null;
			object obj7 = 0;
			obj = gameObject;
			array = array2;
			graphic = (Graphic)(object)toggleObject;
			if (!flag6)
			{
				Transform transform = toggleObject.transform;
				bool flag7 = (object)transform == null;
				obj7 = 0;
				obj = (UnityEngine.Object)(object)typeof(RectTransform);
				array = array2;
				graphic = (Graphic)(object)toggleObject;
				if (!flag7)
				{
					bool flag8 = (object)transform.GetType() != typeof(RectTransform);
					Transform transform2 = null;
					if (!flag8)
					{
						transform2 = transform;
					}
					bool flag9 = (object)transform2 == null;
					obj7 = 0;
					nint num4 = (nint)typeof(RectTransform);
					array = array2;
					if (flag9)
					{
						goto IL_0dd3;
					}
					transform2.SetParent(rectTransform2, worldPositionStays: false);
					transform2.SetAsLastSibling();
					Vector2 vector = default;
					((RectTransform)transform2).pivot = vector;
					((RectTransform)transform2).anchorMax = vector;
					((RectTransform)transform2).anchorMin = vector;
					((RectTransform)transform2).anchoredPosition = vector;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (FaceController)+40]");
					float num5 = 0f;
					((RectTransform)transform2).sizeDelta = vector;
					bool flag10 = (object)toggleObject == null;
					Vector2 vector2 = vector;
					obj7 = 0;
					obj = (UnityEngine.Object)vector;
					array = null;
					graphic = (Graphic)(object)toggleObject;
					if (!flag10)
					{
						Image component = toggleObject.GetComponent<Image>();
						RoundedSprite.Apply(component, 20f);
						bool flag11 = (object)component == null;
						vector2 = vector;
						num5 = 20f;
						obj7 = 0;
						obj = (UnityEngine.Object)0;
						array = null;
						graphic = component;
						if (!flag11)
						{
							nint num6 = (nint)component;
							vector2 = (Vector2)toggleColor;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1146 @ r8_v20 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
							array = (Type[])0;
							Vector2 vector3 = default;
							component.color = (Color)(&vector3);
							bool flag12 = (object)toggleObject == null;
							num5 = 20f;
							obj7 = 0;
							obj = (UnityEngine.Object)(&vector3);
							graphic = (Graphic)(object)toggleObject;
							if (!flag12)
							{
								Button component2 = toggleObject.GetComponent<Button>();
								bool flag13 = (object)component2 == null;
								num5 = 20f;
								obj7 = 0;
								obj = (UnityEngine.Object)0;
								graphic = (Graphic)(object)toggleObject;
								if (!flag13)
								{
									UnityAction unityAction = OnToggleClicked;
									bool flag14 = component2.onClick == null;
									num5 = 20f;
									obj7 = 0;
									obj = this;
									array = (Type[])0;
									graphic = (Graphic)(object)unityAction;
									if (!flag14)
									{
										component2.onClick.AddListener(unityAction);
										bool flag15 = (object)toggleObject == null;
										num5 = 20f;
										obj7 = 0;
										obj = (UnityEngine.Object)(object)unityAction;
										array = null;
										graphic = (Graphic)(object)toggleObject;
										if (!flag15)
										{
											CanvasGroup canvasGroup = (toggleGroup = toggleObject.AddComponent<CanvasGroup>());
											bool flag16 = (object)toggleGroup == null;
											num5 = 20f;
											obj7 = 0;
											obj = canvasGroup;
											array = null;
											graphic = (Graphic)(object)toggleGroup;
											if (!flag16)
											{
												toggleGroup.alpha = 0f;
												bool flag17 = (object)toggleObject == null;
												num5 = 0f;
												obj7 = 0;
												obj = canvasGroup;
												array = null;
												graphic = (Graphic)(object)toggleObject;
												if (!flag17)
												{
													ButtonHoverScale buttonHoverScale = toggleObject.AddComponent<ButtonHoverScale>();
													bool flag18 = (object)buttonHoverScale == null;
													num5 = 0f;
													obj7 = 0;
													obj = (UnityEngine.Object)0;
													array = null;
													graphic = (Graphic)(object)toggleObject;
													if (!flag18)
													{
														buttonHoverScale.selectable = component2;
														buttonHoverScale.hoverScale = toggleHoverScale;
														Type[] array3 = new Type[2];
														Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
														bool flag19 = array3 == null;
														num5 = 0f;
														obj7 = 0;
														obj = null;
														array = null;
														graphic = (Graphic)(object)typeof(RectTransform);
														if (!flag19)
														{
															if ((object)typeFromHandle4 != null)
															{
																nint num7 = (nint)array3;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1171 @ rdx_v75 (Il2CppClass<System.Type[]>)+40]");
																object obj8 = 0;
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																object obj9 = default;
																bool flag20 = obj9 == null;
																num5 = 0f;
																obj7 = 0;
																array = null;
																Type type6 = typeFromHandle4;
																if (flag20)
																{
																	Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																	Type type7 = default;
																	throw type7;
																}
															}
															array3[0] = typeFromHandle4;
															Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
															if ((object)typeFromHandle5 != null)
															{
																nint num8 = (nint)array3;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1199 @ rdx_v73 (Il2CppClass<System.Type[]>)+40]");
																object obj10 = 0;
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																object obj11 = default;
																bool flag21 = obj11 == null;
																num5 = 0f;
																obj7 = 0;
																array = null;
																Type type8 = typeFromHandle5;
																if (flag21)
																{
																	Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																	object obj12 = default;
																	throw obj12;
																}
															}
															array3[1] = typeFromHandle5;
															GameObject gameObject2 = new GameObject("Label", array3);
															bool flag22 = (object)gameObject2 == null;
															num5 = 0f;
															obj7 = 0;
															obj = (UnityEngine.Object)(object)"Label";
															array = array3;
															graphic = (Graphic)(object)gameObject2;
															if (!flag22)
															{
																Transform transform3 = gameObject2.transform;
																bool flag23 = (object)transform3 == null;
																num5 = 0f;
																obj7 = 0;
																obj = (UnityEngine.Object)(object)typeof(RectTransform);
																array = array3;
																graphic = (Graphic)(object)gameObject2;
																if (!flag23)
																{
																	bool flag24 = (object)transform3.GetType() != typeof(RectTransform);
																	Transform transform4 = null;
																	if (!flag24)
																	{
																		transform4 = transform3;
																	}
																	bool flag25 = (object)transform4 == null;
																	num5 = 0f;
																	obj7 = 0;
																	num4 = (nint)typeof(RectTransform);
																	array = array3;
																	if (flag25)
																	{
																		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																		goto IL_0dd3;
																	}
																	transform4.SetParent(transform2, worldPositionStays: false);
																	((RectTransform)transform4).anchorMin = vector;
																	((RectTransform)transform4).anchorMax = vector;
																	nint num9 = (nint)typeof(Vector2);
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1301 @ rax_v82 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																	nint num10 = 0;
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1302 @ rdx_v62 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																	num5 = 0f;
																	((RectTransform)transform4).offsetMax = vector;
																	((RectTransform)transform4).offsetMin = vector;
																	Text text = (toggleLabel = gameObject2.GetComponent<Text>());
																	bool flag26 = (object)toggleLabel == null;
																	vector2 = vector;
																	obj7 = 0;
																	obj = text;
																	array = null;
																	graphic = toggleLabel;
																	if (!flag26)
																	{
																		toggleLabel.fontSize = toggleFontSize;
																		graphic = toggleLabel;
																		bool flag27 = (object)toggleLabel == null;
																		vector2 = vector;
																		obj7 = 0;
																		obj = (UnityEngine.Object)toggleFontSize;
																		array = null;
																		if (!flag27)
																		{
																			nint num11 = (nint)graphic;
																			vector2 = (Vector2)toggleTextColor;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1313 @ r8_v32 (Il2CppClass<UnityEngine.UI.Graphic>)+2B0]");
																			array = (Type[])0;
																			toggleLabel.color = (Color)(&vector3);
																			bool flag28 = (object)toggleLabel == null;
																			obj7 = 0;
																			obj = (UnityEngine.Object)(&vector3);
																			graphic = toggleLabel;
																			if (!flag28)
																			{
																				toggleLabel.alignment = TextAnchor.MiddleCenter;
																				graphic = toggleLabel;
																				bool flag29 = (object)toggleLabel == null;
																				obj7 = 0;
																				obj = (UnityEngine.Object)4;
																				array = null;
																				if (!flag29)
																				{
																					nint num12 = (nint)graphic;
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1315 @ r8_v35 (Il2CppClass<UnityEngine.UI.Graphic>)+2D0]");
																					array = (Type[])0;
																					toggleLabel.raycastTarget = false;
																					RefreshToggleLabel();
																					bool flag30 = (object)toggleObject == null;
																					obj7 = 0;
																					obj = null;
																					graphic = (Graphic)(object)toggleObject;
																					if (!flag30)
																					{
																						toggleObject.SetActive(value: false);
																						return;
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
		goto IL_0bfd;
		IL_0dd3:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		throw new IndexOutOfRangeException();
		IL_0bfd:
		throw new NullReferenceException();
	}

	private void RefreshToggleLabel()
	{
		if (toggleLabel != null)
		{
			Font currentFont = LanguageManager.GetCurrentFont();
			bool flag = currentFont == null;
			Font font = currentFont;
			if (flag)
			{
				Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
				font = builtinResource;
			}
			toggleLabel.font = font;
			bool flag2 = !pussyToggle;
			string key = "facecut_show_pussy";
			if (!flag2)
			{
				key = "facecut_show_face";
			}
			string text = LanguageManager.GetText(key);
			toggleLabel.text = text;
		}
	}

	private void OnEnable()
	{
		if (faceSkeleton != null)
		{
			UpdateBonesDelegate value = HandleUpdateLocal;
			faceSkeleton.UpdateLocal += value;
		}
	}

	private void OnDisable()
	{
		if (faceSkeleton != null)
		{
			UpdateBonesDelegate value = HandleUpdateLocal;
			faceSkeleton.UpdateLocal -= value;
		}
	}

	private void HandleUpdateLocal(ISkeletonAnimation animated)
	{
		ApplyBottom();
	}

	public void RefreshComfortIdle()
	{
		string text = ResolveIdleName();
		if (text != currentIdleName)
		{
			PlayForPose(currentPose, currentIsSub2_2);
		}
	}

	private string ResolveIdleName()
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if ((object)MassageStateManager.Instance != null)
		{
			DataManager instance = DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					return MassageState.GetIdleAnimationName(massageStateManager.State, nowPlayer.affection);
				}
			}
		}
		return (string)(object)new NullReferenceException();
	}

	public static string GetFacePath(int pose, string name)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		return "pose1/" + name;
	}

	public static void PlayFace(SkeletonGraphic skeleton, string animName, bool loop)
	{
		if (skeleton != null)
		{
			string text = ResolveName(skeleton, animName);
			Skeleton skeleton2 = skeleton.Skeleton;
			Animation animation = skeleton2.data.FindAnimation(text);
			if (animation != null)
			{
				AnimationState animationState = skeleton.AnimationState;
				TrackEntry trackEntry = animationState.SetAnimation(0, text, loop);
				return;
			}
			string text2 = skeleton.name;
			string message = "[FaceController] Face animation not found: " + text + " (" + text2 + ")";
			Debug.LogWarning(message);
		}
	}

	public static string ResolveName(SkeletonGraphic skeleton, string animName)
	{
		//IL_0177: Expected Obj, but got I4
		//IL_0180: Expected Obj, but got I4
		//IL_0191: Expected Obj, but got I4
		//IL_0248: Unknown result type (might be due to invalid IL or missing references)
		//IL_024d: Expected I4, but got Unknown
		//IL_01bc: Unknown result type (might be due to invalid IL or missing references)
		//IL_01c1: Expected Obj, but got Unknown
		//IL_01ca: Unknown result type (might be due to invalid IL or missing references)
		//IL_01cf: Expected Obj, but got Unknown
		//IL_01e0: Expected Obj, but got I4
		if (!(skeleton != null))
		{
			goto IL_0289;
		}
		string text2;
		if ((object)skeleton != null)
		{
			Skeleton skeleton2 = skeleton.Skeleton;
			if (skeleton2 == null || string.IsNullOrEmpty(animName))
			{
				goto IL_0289;
			}
			Skeleton skeleton3 = skeleton.Skeleton;
			if (skeleton3 != null && skeleton3.Data != null)
			{
				Animation animation = skeleton3.data.FindAnimation(animName);
				if (animation != null)
				{
					goto IL_0289;
				}
				if (animName != null)
				{
					int num = animName.LastIndexOf('/');
					int startIndex = num + 1;
					string text = animName.Substring(startIndex);
					text2 = animName + "/" + text;
					object obj = 1;
					object obj2 = 0;
					string text3 = text;
					object obj3 = 0;
					object arg = default;
					while (true)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						string animationName = $"{text2}_{arg}";
						Animation animation2 = skeleton3.data.FindAnimation(animationName);
						if (animation2 == null)
						{
							break;
						}
						obj3++;
						object obj4 = obj3 + 1;
						obj = obj4;
						obj2 = 0;
						text3 = null;
					}
					if ((nint)obj3 <= 0)
					{
						Animation animation3 = skeleton3.data.FindAnimation(text2);
						if (animation3 == null)
						{
							goto IL_0289;
						}
					}
					else
					{
						int maxExclusive = obj3 + 1;
						int num2 = UnityEngine.Random.Range(1, maxExclusive);
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg2 = default;
						text2 = $"{text2}_{arg2}";
					}
					goto IL_02e4;
				}
			}
		}
		return (string)(object)new NullReferenceException();
		IL_02e4:
		return text2;
		IL_0289:
		text2 = animName;
		goto IL_02e4;
	}

	public static void PlayFaceThenLoop(SkeletonGraphic skeleton, string onceName, string loopName)
	{
		if (skeleton != null)
		{
			string text = ResolveName(skeleton, onceName);
			string animationName = ResolveName(skeleton, loopName);
			Skeleton skeleton2 = skeleton.Skeleton;
			Animation animation = skeleton2.data.FindAnimation(text);
			if (animation == null)
			{
				PlayFace(skeleton, text, loop: false);
				Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 215 Invalid \"Jump target not found in method: 0x18055EBC0\"");
				throw new NullReferenceException();
			}
			AnimationState animationState = skeleton.AnimationState;
			TrackEntry trackEntry = animationState.SetAnimation(0, text, loop: false);
			Skeleton skeleton3 = skeleton.Skeleton;
			Animation animation2 = skeleton3.data.FindAnimation(animationName);
			if (animation2 != null)
			{
				AnimationState animationState2 = skeleton.AnimationState;
				float delay = default;
				TrackEntry trackEntry2 = animationState2.AddAnimation(0, animationName, loop: true, delay);
			}
		}
	}

	public void PlayOnceThenIdle(string faceName)
	{
		if (!pussyToggle || (currentPose != 1 && currentPose != 3) || NeedsFace)
		{
			string text = ResolveIdleName();
			currentIdleName = text;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string onceName = "pose1/" + faceName;
			string loopName = ResolveAnimation(currentPose, currentIsSub2_2);
			PlayFaceThenLoop(faceSkeleton, onceName, loopName);
		}
	}

	public void PlayReaction(int category)
	{
		if (!pussyToggle || (currentPose != 1 && currentPose != 3) || NeedsFace)
		{
			string reactionAnimationName = MassageLevelEffects.GetReactionAnimationName(category);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string animName = "pose1/" + reactionAnimationName;
			PlayFace(faceSkeleton, animName, loop: false);
		}
	}

	public unsafe static string FindNewFace(SkeletonGraphic skeleton, string name)
	{
		//IL_0109: Expected VT, but got Ref
		//IL_0152: Expected Obj, but got I
		//IL_01b8: Expected Obj, but got I
		//IL_01ee: Expected Obj, but got I
		if (!(skeleton != null))
		{
			goto IL_0201;
		}
		if ((object)skeleton != null)
		{
			Skeleton skeleton2 = skeleton.Skeleton;
			if (skeleton2 == null)
			{
				goto IL_0201;
			}
			Skeleton skeleton3 = skeleton.Skeleton;
			if (skeleton3 != null)
			{
				SkeletonData data = skeleton3.data;
				if (skeleton3.data != null && data.animations != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180ED5740");
					ExposedList<object>.Enumerator enumerator = default;
					object obj = default;
					while (enumerator.MoveNext())
					{
						bool flag = obj == null;
						ExposedList<object>.Enumerator enumerator2 = (ExposedList<object>.Enumerator)(&enumerator);
						if (!flag)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v295 @ stack_-30+10]");
							if ((nint)0 != 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v295 @ stack_-30+10]");
								if (((string)0).StartsWith("New/"))
								{
									if (obj == null)
									{
										throw new NullReferenceException();
									}
									string value = "/" + name;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v295 @ stack_-30+10]");
									if (((string)0).EndsWith(value))
									{
										((ExposedList<Animation>.Enumerator*)(&enumerator))->Dispose();
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v295 @ stack_-30+10]");
										return (string)0;
									}
								}
								continue;
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					((ExposedList<Animation>.Enumerator*)(&enumerator))->Dispose();
					goto IL_0201;
				}
			}
		}
		return (string)(object)new NullReferenceException();
		IL_0201:
		return null;
	}

	public string GetCurrentFacePath(string name)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		return "pose1/" + name;
	}

	public void HoldPain()
	{
		if (!pussyToggle || (currentPose != 1 && currentPose != 3) || NeedsFace)
		{
			string painLoopPath = PainLoopPath;
			HoldFace(faceSkeleton, painLoopPath);
		}
	}

	public static void HoldFace(SkeletonGraphic skeleton, string loopName)
	{
		if (!(skeleton != null))
		{
			return;
		}
		AnimationState animationState = skeleton.AnimationState;
		TrackEntry current = animationState.GetCurrent(0);
		if (current != null)
		{
			Animation animation = current.animation;
			if (!(animation.name != loopName))
			{
				return;
			}
			if (current.next != null)
			{
				TrackEntry next = current.next;
				Animation animation2 = next.animation;
				if (!(animation2.name != loopName))
				{
					return;
				}
			}
		}
		PlayFace(skeleton, loopName, loop: true);
	}

	public void PlayIdleHold(string idleName)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7170]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (!pussyToggle || (currentPose != 1 && currentPose != 3) || NeedsFace)
		{
			currentIdleName = idleName;
			string text = "idle/" + idleName;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string animName = "pose1/" + text;
			PlayFace(faceSkeleton, animName, loop: true);
		}
	}

	public void PlayAnnoyedOverlay()
	{
		if (faceSkeleton != null)
		{
			Skeleton skeleton = faceSkeleton.Skeleton;
			Animation animation = skeleton.data.FindAnimation("Annoyed/pose1_in");
			if (animation != null)
			{
				AnimationState animationState = faceSkeleton.AnimationState;
				TrackEntry trackEntry = animationState.SetAnimation(2, "Annoyed/pose1_in", loop: false);
				AnnoyedOverlayOn = true;
			}
		}
	}

	public void EndAnnoyedOverlay(bool instant = false)
	{
		if (!AnnoyedOverlayOn)
		{
			return;
		}
		AnnoyedOverlayOn = false;
		if (!(faceSkeleton != null))
		{
			return;
		}
		if (!instant)
		{
			Skeleton skeleton = faceSkeleton.Skeleton;
			Animation animation = skeleton.data.FindAnimation("Annoyed/pose1_out");
			if (animation != null)
			{
				AnimationState animationState = faceSkeleton.AnimationState;
				TrackEntry trackEntry = animationState.SetAnimation(2, "Annoyed/pose1_out", loop: false);
				AnimationState animationState2 = faceSkeleton.AnimationState;
				TrackEntry trackEntry2 = animationState2.AddEmptyAnimation(2, 0f, 0f);
				return;
			}
		}
		AnimationState animationState3 = faceSkeleton.AnimationState;
		TrackEntry trackEntry3 = animationState3.SetEmptyAnimation(2, 0f);
	}

	public void ReturnToIdle()
	{
		PlayForPose(currentPose, currentIsSub2_2);
	}

	private string ResolveAnimation(int pose, bool isSub2_2)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7173]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if ((pose == 2 && !isSub2_2) || (pussyToggle && (currentPose == 1 || currentPose == 3) && !NeedsFace))
		{
			return PussyCutAnimation;
		}
		string text = "idle/" + currentIdleName;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		return "pose1/" + text;
	}

	public void PlayForPose(int pose, bool isSub2_2)
	{
		if (pose != 1)
		{
			EndAnnoyedOverlay(instant: true);
		}
		currentIsSub2_2 = isSub2_2;
		string text = ResolveIdleName();
		currentIdleName = text;
		string animName = ResolveAnimation(pose, isSub2_2);
		PlayFace(faceSkeleton, animName, loop: true);
	}

	public void ApplyPoseSlots(int pose)
	{
		currentPose = pose;
		if (!(faceSkeleton != null))
		{
			return;
		}
		Skeleton skeleton = faceSkeleton.Skeleton;
		switch (pose)
		{
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg = default;
		string attachmentName = $"BG{arg}";
		skeleton.SetAttachment("BG", attachmentName);
		SyncPose3Overlay();
		if (pose != 2)
		{
			Skeleton skeleton2 = faceSkeleton.Skeleton;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7177]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string attachmentName2;
			if (pose == 1)
			{
				attachmentName2 = "bodyF";
			}
			else
			{
				bool flag = pose != 3;
				attachmentName2 = null;
				if (!flag)
				{
					attachmentName2 = "bodyB";
				}
			}
			skeleton2.SetAttachment("body", attachmentName2);
			Skeleton skeleton3 = faceSkeleton.Skeleton;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7178]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			bool flag2 = pose == 3;
			string attachmentName3 = "pillow";
			if (!flag2)
			{
				attachmentName3 = null;
			}
			skeleton3.SetAttachment("pillow", attachmentName3);
			ApplyTop();
		}
		ApplyBottom();
	}

	public void SetPantyOn(bool on)
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		massageState.arinPantyOn = on;
		ApplyBottom();
	}

	public void SetBraOn(bool on)
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		massageState.arinBraOn = on;
		if (currentPose != 2)
		{
			ApplyTop();
		}
	}

	private void ApplyBottom()
	{
		if (!(faceSkeleton != null))
		{
			return;
		}
		if (currentPose == 2 || (pussyToggle && (currentPose == 1 || currentPose == 3) && !NeedsFace))
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			string slot;
			string attachment;
			if (massageState.arinPantyOn)
			{
				slot = "P_panty";
				attachment = "P_panty";
			}
			else
			{
				slot = "P_panty";
				attachment = null;
			}
			SetIfSlotExists(slot, attachment);
			MassageStateManager massageStateManager2 = MassageStateManager.Instance;
			MassageState massageState2 = massageStateManager2.State;
			bool arinPantyOn = massageState2.arinPantyOn;
			string attachment2 = "P_panty";
			if (!arinPantyOn)
			{
				attachment2 = null;
			}
			SetIfSlotExists("P_panty_", attachment2);
			MassageStateManager massageStateManager3 = MassageStateManager.Instance;
			MassageState massageState3 = massageStateManager3.State;
			bool arinPantyOn2 = massageState3.arinPantyOn;
			string attachment3 = "bottom1";
			if (!arinPantyOn2)
			{
				attachment3 = null;
			}
			SetIfSlotExists("P_bottom", attachment3);
			MassageStateManager massageStateManager4 = MassageStateManager.Instance;
			MassageState massageState4 = massageStateManager4.State;
			bool arinPantyOn3 = massageState4.arinPantyOn;
			string attachment4 = "bottom1_";
			if (!arinPantyOn3)
			{
				attachment4 = null;
			}
			SetIfSlotExists("P_bottom_", attachment4);
		}
		if (currentPose == 2)
		{
			return;
		}
		MassageStateManager massageStateManager5 = MassageStateManager.Instance;
		MassageState massageState5 = massageStateManager5.State;
		string attachment5;
		if (massageState5.arinPantyOn)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7179]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			bool flag = currentPose == 3;
			attachment5 = "B_bottom1";
			if (!flag)
			{
				attachment5 = null;
			}
		}
		else
		{
			attachment5 = null;
		}
		SetIfSlotExists("bottom", attachment5);
	}

	private void SetIfSlotExists(string slot, string attachment)
	{
		Skeleton skeleton = faceSkeleton.Skeleton;
		Slot slot2 = skeleton.FindSlot(slot);
		if (slot2 != null)
		{
			Skeleton skeleton2 = faceSkeleton.Skeleton;
			skeleton2.SetAttachment(slot, attachment);
		}
	}

	private void ApplyTop()
	{
		if (!(faceSkeleton != null))
		{
			return;
		}
		Skeleton skeleton = faceSkeleton.Skeleton;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		string attachmentName;
		if (massageState.arinBraOn)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A717A]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (currentPose == 1)
			{
				attachmentName = "F_top1";
			}
			else
			{
				bool flag = currentPose != 3;
				attachmentName = null;
				if (!flag)
				{
					attachmentName = "B_top1";
				}
			}
		}
		else
		{
			attachmentName = null;
		}
		skeleton.SetAttachment("top", attachmentName);
	}

	private string ResolveBodyAttachment(int pose)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7177]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (pose == 1)
		{
			return "bodyF";
		}
		bool flag = pose != 3;
		string result = null;
		if (!flag)
		{
			result = "bodyB";
		}
		return result;
	}

	private string ResolvePillowAttachment(int pose)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7178]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		bool flag = pose == 3;
		string result = "pillow";
		if (!flag)
		{
			result = null;
		}
		return result;
	}

	private string ResolveBottomAttachment(int pose)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7179]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		bool flag = pose == 3;
		string result = "B_bottom1";
		if (!flag)
		{
			result = null;
		}
		return result;
	}

	private string ResolveTopAttachment(int pose)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A717A]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (pose == 1)
		{
			return "F_top1";
		}
		bool flag = pose != 3;
		string result = null;
		if (!flag)
		{
			result = "B_top1";
		}
		return result;
	}

	public FaceController()
	{
		//IL_0030: Expected VT, but got I8
		//IL_0045: Expected VT, but got I4
		_ = 3244294144L;
		toggleSize = (Vector2)1121714176;
		_ = 1109917696;
		toggleFontSize = 22;
		toggleHoverScale = 1.05f;
		Color color = default;
		toggleColor = color;
		currentPose = 1;
		toggleTextColor = color;
	}
}
