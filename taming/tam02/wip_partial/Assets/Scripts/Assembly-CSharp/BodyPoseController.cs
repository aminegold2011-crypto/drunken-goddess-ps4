using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using Spine;
using Spine.Unity;
using UnityEngine;
using Animation = Spine.Animation;
using AnimationState = Spine.AnimationState;

public class BodyPoseController : MonoBehaviour
{
	public enum PoseKind
	{
		Pose1 = 0,
		Pose2_1 = 1,
		Pose2_2 = 2,
		Pose3 = 3
	}

	[Header("Body Spine Object")]
	[SerializeField]
	private SkeletonGraphic pose1Skeleton;

	[SerializeField]
	private SkeletonGraphic pose2_1Skeleton;

	[SerializeField]
	private SkeletonGraphic pose2_2Skeleton;

	[SerializeField]
	private SkeletonGraphic pose3Skeleton;

	[Header("script")]
	[SerializeField]
	private FaceController faceController;

	[Header("Action Animation")]
	[SerializeField]
	private float actionDuration = 4f;

	[SerializeField]
	private SkeletonGraphic pose2_1HeadFace;

	[Header("Arousal Body (nipple / pussy wet)")]
	[SerializeField]
	private float nippleUpThreshold = 60f;

	[Header("Pussy Wet - Early (S/M not chosen, smChoice == 0)")]
	[SerializeField]
	private float pussyWetEarlyLevel1Threshold = 80f;

	[Header("Pussy Wet - Mid and later (S/M chosen, smChoice != 0)")]
	[SerializeField]
	private float pussyWetMidLevel1Threshold = 60f;

	[SerializeField]
	private float pussyWetMidLevel2Threshold = 90f;

	[Header("Sub Pose Toggle")]
	[Tooltip("2-1 <-> 2-2 arrow buttons (To2-2 under 2-1, To2-1 under 2-2). Hidden while an action/talk is playing")]
	[SerializeField]
	private GameObject[] subPoseToggles;

	[Tooltip("Pixels to move the [Lower body] button (in 2-1) from its scene spot. Updates live in Play mode")]
	[SerializeField]
	private Vector2 toLowerPillOffset;

	[Tooltip("Pixels to move the [Upper body] button (in 2-2) from its scene spot. Updates live in Play mode")]
	[SerializeField]
	private Vector2 toUpperPillOffset;

	[Header("Target Groups")]
	[SerializeField]
	private TargetGroupFader pose1TargetGroup;

	[SerializeField]
	private TargetGroupFader pose2_1TargetGroup;

	[SerializeField]
	private TargetGroupFader pose2_2TargetGroup;

	[SerializeField]
	private TargetGroupFader pose3TargetGroup;

	[Header("Player Hand")]
	[SerializeField]
	private SkeletonGraphic handSkeleton;

	private bool handShown;

	[Header("Face Towel")]
	[Tooltip("Towel/Off playback speed when Arin knocks the towel off in anger")]
	[SerializeField]
	private float towelKnockOffSpeed = 4f;

	private const int TowelTrack = 6;

	private SkeletonGraphic towelFace;

	private UIManager uiManager;

	private bool isSubPose2_2;

	private bool headFaceBusy;

	private bool headActionNow;

	private string headFaceIdleName;

	private FacePartTransitions headFaceParts;

	private bool isBodyAnnoyed;

	private SkeletonGraphic bodyAnnoyedSkeleton;

	private TrackEntry bodyAnnoyedEntry;

	private Dictionary<string, string> dialogueFaces;

	private string dialogueFace;

	private string dialogueFaceBefore;

	private SkeletonGraphic dialogueSkeleton;

	private readonly List<float> faceStops;

	private TrackEntry stagedEntry;

	private Animation stagedAnimation;

	private int faceStage;

	public bool IsNippleUp
	{
		get
		{
			//IL_0067: Expected I4, but got Obj
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager.State;
				if (massageStateManager.State != null)
				{
					bool flag = massageState.arousal < nippleUpThreshold;
					return !flag;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public bool TowelOn { get; private set; }

	public bool IsAnnoyed { get; private set; }

	public SkeletonGraphic CurrentSkeleton { get; private set; }

	public SkeletonGraphic Pose2_1HeadFace => pose2_1HeadFace;

	public PoseKind CurrentPoseKind { get; private set; }

	public string CurrentPosePath => GetPosePath(CurrentPoseKind);

	private string HeadPainLoop
	{
		get
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A711B]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text = FaceController.FindNewFace(pose2_1HeadFace, "pain_line");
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

	public static bool CanFastForward { get; private set; }

	public bool SequencePaused { get; private set; }

	private SkeletonGraphic DialogueFaceSkeleton
	{
		get
		{
			if (CurrentPoseKind == PoseKind.Pose2_1)
			{
				return pose2_1HeadFace;
			}
			if (this.faceController != null)
			{
				FaceController faceController = this.faceController;
				if ((object)this.faceController != null)
				{
					if ((faceController.currentPose == 2 && !faceController.currentIsSub2_2) || (faceController.pussyToggle && (faceController.currentPose == 1 || faceController.currentPose == 3) && !FaceController.NeedsFace))
					{
						goto IL_0168;
					}
					FaceController faceController2 = this.faceController;
					if ((object)this.faceController != null)
					{
						return faceController2.faceSkeleton;
					}
				}
				return (SkeletonGraphic)(object)new NullReferenceException();
			}
			goto IL_0168;
			IL_0168:
			return null;
		}
	}

	private bool ShowingDialogueFace
	{
		get
		{
			//IL_0148: Expected I4, but got Obj
			if (dialogueFace != null && dialogueSkeleton != null)
			{
				SkeletonGraphic dialogueFaceSkeleton = DialogueFaceSkeleton;
				if (dialogueSkeleton == dialogueFaceSkeleton)
				{
					if ((object)dialogueSkeleton != null)
					{
						AnimationState animationState = dialogueSkeleton.AnimationState;
						if (animationState != null)
						{
							TrackEntry current = animationState.GetCurrent(0);
							if (current == null)
							{
								goto IL_0134;
							}
							Animation animation = current.Animation;
							if (current.Animation != null)
							{
								return animation.name == dialogueFace;
							}
						}
					}
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
			}
			goto IL_0134;
			IL_0134:
			return false;
		}
	}

	public int PussyWetLevel
	{
		get
		{
			//IL_0130: Expected I4, but got Obj
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager.State;
				if (massageStateManager.State != null)
				{
					bool flag = (byte)massageState.pussyWetLevel != 0;
					DataManager instance = DataManager.instance;
					if ((object)DataManager.instance != null)
					{
						PlayerData nowPlayer = instance.nowPlayer;
						if (instance.nowPlayer != null)
						{
							bool flag3;
							if (nowPlayer.smChoice <= 0)
							{
								bool flag2 = massageState.arousal < pussyWetEarlyLevel1Threshold;
								flag3 = !flag2;
							}
							else if (massageState.arousal < pussyWetMidLevel2Threshold)
							{
								bool flag4 = massageState.arousal < pussyWetMidLevel1Threshold;
								flag3 = !flag4;
							}
							else
							{
								flag3 = true;
							}
							if ((flag ? 1 : 0) <= (flag3 ? 1 : 0))
							{
								flag = flag3;
							}
							massageState.pussyWetLevel = (flag ? 1 : 0);
							return flag ? 1 : 0;
						}
					}
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}
	}

	private void Start()
	{
		//IL_00a0: Expected Obj, but got I4
		//IL_04d6: Expected Obj, but got I4
		//IL_0510: Expected Obj, but got I4
		//IL_045f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0464: Expected Obj, but got Unknown
		//IL_010e: Expected Obj, but got I4
		//IL_0269: Expected Obj, but got I4
		//IL_0417: Expected Obj, but got I4
		//IL_02ac: Expected Obj, but got I4
		//IL_05b6: Expected Obj, but got I4
		//IL_0372: Expected Obj, but got I4
		//IL_0451: Expected Obj, but got I4
		//IL_02e6: Expected Obj, but got I4
		isSubPose2_2 = false;
		ApplyBody(pose1Skeleton);
		ShowCurrentTargets(1f);
		PlaybackSpeedButton playbackSpeedButton = UnityEngine.Object.FindFirstObjectByType<PlaybackSpeedButton>(FindObjectsInactive.Include);
		UnityEngine.Object obj2;
		object obj3;
		if (playbackSpeedButton == null)
		{
			UnityEngine.Object obj = pose1Skeleton;
			Component component;
			if (pose1Skeleton != null)
			{
				component = pose1Skeleton;
				bool flag = (object)pose1Skeleton == null;
				obj2 = null;
				obj3 = 0;
				if (flag)
				{
					goto IL_0532;
				}
			}
			else
			{
				component = this;
			}
			Transform parent = component.transform;
			while (parent != null)
			{
				bool flag2 = (object)parent == null;
				obj = parent;
				obj2 = null;
				obj3 = 0;
				if (!flag2)
				{
					string text = parent.name;
					if (text != "Body")
					{
						parent = parent.parent;
						continue;
					}
					break;
				}
				goto IL_0532;
			}
			if (!(parent != null))
			{
				Debug.LogWarning("[BodyPoseController] 'Body' panel not found - playback speed button not created");
				obj = parent;
			}
			else
			{
				bool flag3 = (object)parent == null;
				RectTransform rectTransform = null;
				if (!flag3)
				{
					bool flag4 = (object)parent.GetType() != typeof(RectTransform);
					rectTransform = null;
					if (!flag4)
					{
						rectTransform = (RectTransform)parent;
					}
					bool flag5 = (object)rectTransform == null;
					obj = parent;
					obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
					obj3 = 0;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						throw new IndexOutOfRangeException();
					}
				}
				PlaybackSpeedButton playbackSpeedButton2 = PlaybackSpeedButton.Create(rectTransform);
				object obj4 = 0;
				obj = parent;
			}
		}
		if (subPoseToggles != null)
		{
			GameObject[] array = subPoseToggles;
			UnityEngine.Object obj = null;
			for (UnityEngine.Object obj5 = null; (nint)obj5 < array.Length; obj = (UnityEngine.Object)(obj + 1), obj5 = obj)
			{
				if (!(array[(object)obj] != null))
				{
					continue;
				}
				if (!(pose2_1Skeleton != null))
				{
					goto IL_031c;
				}
				bool flag6 = (object)array[(object)obj] == null;
				obj2 = null;
				obj3 = 0;
				string labelKey;
				if (!flag6)
				{
					Transform transform = array[(object)obj].transform;
					bool flag7 = (object)pose2_1Skeleton == null;
					obj2 = null;
					obj3 = 0;
					if (!flag7)
					{
						Transform parent2 = pose2_1Skeleton.transform;
						bool flag8 = (object)transform == null;
						obj2 = null;
						obj3 = 0;
						if (!flag8)
						{
							bool flag9 = transform.IsChildOf(parent2);
							labelKey = "subpose_to_lower";
							if (!flag9)
							{
								goto IL_031c;
							}
							goto IL_032a;
						}
					}
				}
				goto IL_0532;
				IL_031c:
				labelKey = "subpose_to_upper";
				goto IL_032a;
				IL_032a:
				Transform hand;
				if (handSkeleton != null)
				{
					bool flag10 = (object)handSkeleton == null;
					obj2 = null;
					obj3 = 0;
					if (flag10)
					{
						goto IL_0532;
					}
					Transform transform2 = handSkeleton.transform;
					hand = transform2;
				}
				else
				{
					hand = null;
				}
				SubPoseTogglePill.Attach(array[(object)obj], labelKey, hand);
				object obj4 = 0;
			}
		}
		UIManager uIManager = UnityEngine.Object.FindFirstObjectByType<UIManager>();
		uiManager = uIManager;
		if (!(handSkeleton != null))
		{
			return;
		}
		bool flag11 = (object)handSkeleton == null;
		obj2 = null;
		obj3 = 0;
		if (!flag11)
		{
			GameObject gameObject = handSkeleton.gameObject;
			bool flag12 = (object)gameObject == null;
			obj2 = null;
			obj3 = 0;
			if (!flag12)
			{
				gameObject.SetActive(value: false);
				return;
			}
		}
		goto IL_0532;
		IL_0532:
		throw new NullReferenceException();
	}

	public void RefreshComfortIdle()
	{
		if (IsAnnoyed || ShowingDialogueFace)
		{
			return;
		}
		if (this.faceController != null)
		{
			FaceController faceController = this.faceController;
			string text = this.faceController.ResolveIdleName();
			if (text != faceController.currentIdleName)
			{
				this.faceController.PlayForPose(faceController.currentPose, faceController.currentIsSub2_2);
			}
		}
		bool flag = pose2_1HeadFace == null;
		if (!flag && CurrentPoseKind == PoseKind.Pose2_1 && headFaceBusy == flag)
		{
			string text2 = ResolveHeadFaceIdleName();
			if (text2 != headFaceIdleName)
			{
				headFaceIdleName = text2;
				string text3 = "idle/" + text2;
				string animName = HeadFacePath(text3);
				FaceController.PlayFace(pose2_1HeadFace, animName, loop: true);
			}
		}
	}

	private static string HeadFacePath(string name)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		return "pose1/" + name;
	}

	private string ResolveHeadFaceIdleName()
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

	public void SetPose(int pose)
	{
		isSubPose2_2 = false;
		SkeletonGraphic target = pose1Skeleton;
		switch (pose)
		{
		case 2:
			ApplyBody(pose2_1Skeleton);
			return;
		case 3:
			target = pose3Skeleton;
			break;
		}
		ApplyBody(target);
	}

	private void OnDestroy()
	{
		CanFastForward = false;
	}

	private void ApplyPlaybackSpeed(float scale)
	{
		if (CurrentSkeleton != null)
		{
			SkeletonGraphic skeletonGraphic = CurrentSkeleton;
			skeletonGraphic.timeScale = scale;
		}
		if (this.faceController != null)
		{
			FaceController faceController = this.faceController;
			if (faceController.faceSkeleton != null)
			{
				FaceController faceController2 = this.faceController;
				SkeletonGraphic faceSkeleton = faceController2.faceSkeleton;
				faceSkeleton.timeScale = scale;
			}
		}
		if (pose2_1HeadFace != null)
		{
			SkeletonGraphic skeletonGraphic2 = pose2_1HeadFace;
			skeletonGraphic2.timeScale = scale;
		}
	}

	public void SetSequencePaused(bool paused)
	{
		//IL_005a: Expected F4, but got I4
		SequencePaused = paused;
		TimeGaugeUI.Paused = paused;
		if (CurrentSkeleton != null)
		{
			SkeletonGraphic skeletonGraphic = CurrentSkeleton;
			float timeScale;
			if (paused)
			{
				timeScale = 0f;
			}
			else
			{
				timeScale = ((!CanFastForward) ? 1f : PlaybackSpeedButton.Scale);
			}
			skeletonGraphic.timeScale = timeScale;
		}
	}

	private void Update()
	{
		//IL_0181: Expected F4, but got I4
		//IL_0198: Expected F4, but got I4
		//IL_0372: Expected F4, but got I4
		//IL_037b: Expected F4, but got I4
		//IL_0151: Expected F4, but got I4
		//IL_02b2: Expected Obj, but got I4
		//IL_03a9: Expected VT, but got F4
		//IL_0298: Expected Obj, but got I4
		//IL_02cd: Expected I4, but got Obj
		SyncTowel();
		if (CanFastForward)
		{
			float scale = PlaybackSpeedButton.Scale;
			ApplyPlaybackSpeed(scale);
		}
		if (SequencePaused && CurrentSkeleton != null)
		{
			SkeletonGraphic skeletonGraphic = CurrentSkeleton;
			skeletonGraphic.timeScale = 0f;
		}
		UpdateHand();
		if (this.faceController != null)
		{
			FaceController faceController = this.faceController;
			faceController.BlushSuppressed = IsAnnoyed;
		}
		if (subPoseToggles == null)
		{
			return;
		}
		UnityEngine.Object obj = ActionOrderManager.Instance;
		float num;
		if (ActionOrderManager.Instance != null)
		{
			ActionOrderManager actionOrderManager = ActionOrderManager.Instance;
			if (actionOrderManager.IsConfirming && !SRouteMassage.IsPicking)
			{
				num = 1f;
				goto IL_035f;
			}
		}
		obj = RageReaction.Instance;
		if (!(RageReaction.Instance != null))
		{
			num = 0f;
		}
		else
		{
			RageReaction rageReaction = RageReaction.Instance;
			num = (rageReaction.IsPlaying ? 1 : 0);
		}
		goto IL_035f;
		IL_035f:
		GameObject[] array = subPoseToggles;
		float num2 = 0f;
		float num4 = default;
		for (float num3 = 0f; num3 < (float)array.Length; num3 = num2)
		{
			if (array[num2] != null)
			{
				SubPoseTogglePill component = array[num2].GetComponent<SubPoseTogglePill>();
				if (component != null)
				{
					if (component.ToLower)
					{
					}
					component.SetOffset((Vector2)num4);
				}
				if (num != 0f)
				{
					obj = null;
				}
				else if (component == null)
				{
					obj = (UnityEngine.Object)1;
				}
				else
				{
					bool ownerVisible = component.OwnerVisible;
					obj = (UnityEngine.Object)ownerVisible;
				}
				bool activeSelf = array[num2].activeSelf;
				if ((activeSelf ? 1 : 0) != (nint)obj)
				{
					array[num2].SetActive((byte)(int)obj != 0);
				}
			}
			num2++;
		}
	}

	private void UpdateHand()
	{
		if (!(handSkeleton != null))
		{
			return;
		}
		if (CurrentSkeleton != null && !IsAnnoyed)
		{
			if (ActionOrderManager.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502650");
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v238 @ rax_v62+20]");
				if ((nint)0 != 0)
				{
					goto IL_02be;
				}
			}
			if (!(RageReaction.Instance != null))
			{
				goto IL_0161;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v239 @ rax_v58+20]");
			if ((nint)0 == 0)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v240 @ rax_v59+D9]");
				if ((nint)0 == 0)
				{
					goto IL_0161;
				}
			}
		}
		goto IL_02be;
		IL_0161:
		if (uiManager != null)
		{
			UIManager uIManager = uiManager;
			if (uIManager.IsChangingPose)
			{
				goto IL_02be;
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
		UnityEngine.Object obj = default;
		bool flag = obj != null;
		UnityEngine.Object obj2 = null;
		if (flag)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
			SleepCutController sleepCutController = default;
			bool isOpen = sleepCutController.IsOpen;
			obj2 = null;
			if (isOpen)
			{
				goto IL_02be;
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
		UnityEngine.Object obj3 = default;
		if (obj3 != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v243 @ rax_v51+B0]");
			if ((nint)0 != 0)
			{
				goto IL_02be;
			}
		}
		if (SRouteMassage.IsOn || MRouteMassage.IsOn)
		{
			goto IL_02be;
		}
		bool isActive = M1Massage.IsActive;
		bool flag2 = (byte)((isActive ? 1u : 0u) ^ 1u) != 0;
		goto IL_041c;
		IL_041c:
		if (flag2 == handShown)
		{
			return;
		}
		handShown = flag2;
		if (!flag2)
		{
			GameObject gameObject = handSkeleton.gameObject;
			if (!gameObject.activeSelf)
			{
				return;
			}
			AnimationState animationState = handSkeleton.AnimationState;
			TrackEntry trackEntry = animationState.SetAnimation(0, "out", loop: false);
			AnimationState.TrackEntryDelegate value = (TrackEntry _) =>
			{
				if (!handShown)
				{
					GameObject gameObject3 = handSkeleton.gameObject;
					gameObject3.SetActive(value: false);
				}
			};
			trackEntry.Complete += value;
		}
		else
		{
			GameObject gameObject2 = handSkeleton.gameObject;
			gameObject2.SetActive(value: true);
			AnimationState animationState2 = handSkeleton.AnimationState;
			TrackEntry trackEntry2 = animationState2.SetAnimation(0, "in", loop: false);
			AnimationState animationState3 = handSkeleton.AnimationState;
			float delay = default;
			TrackEntry trackEntry3 = animationState3.AddAnimation(0, "loop", loop: true, delay);
		}
		return;
		IL_02be:
		flag2 = false;
		goto IL_041c;
	}

	public void ToggleSubPose()
	{
		bool flag = !isSubPose2_2;
		isSubPose2_2 = flag;
		SkeletonGraphic target = (isSubPose2_2 ? pose2_1Skeleton : pose2_2Skeleton);
		ApplyBody(target);
		if (this.faceController != null)
		{
			FaceController faceController = this.faceController;
			this.faceController.EndAnnoyedOverlay(instant: true);
			faceController.currentIsSub2_2 = isSubPose2_2;
			string currentIdleName = this.faceController.ResolveIdleName();
			faceController.currentIdleName = currentIdleName;
			string animName = this.faceController.ResolveAnimation(2, isSubPose2_2);
			FaceController.PlayFace(faceController.faceSkeleton, animName, loop: true);
		}
		if (ActionOrderManager.Instance != null && !SRouteMassage.IsOn)
		{
			ActionOrderManager.Instance.ClearSelection();
		}
		if (ActionListPanel.Instance != null)
		{
			ActionListPanel.Instance.Hide();
		}
		ShowCurrentTargets();
	}

	public void ShowCurrentTargets(float delay = 0f)
	{
		//IL_0097: Expected Obj, but got I4
		//IL_00ae: Unknown result type (might be due to invalid IL or missing references)
		//IL_00b3: Expected Obj, but got Unknown
		if (SRouteMassage.BlocksTargets || ArinRequest.HoldsTargets)
		{
			return;
		}
		bool flag = RageReaction.Instance != null;
		bool flag2 = !flag;
		if (!flag2)
		{
			RageReaction rageReaction = RageReaction.Instance;
			flag2 = !rageReaction.IsUILocked;
			if (rageReaction.IsUILocked)
			{
				return;
			}
		}
		object obj = CurrentPoseKind - 1;
		TargetGroupFader targetGroupFader;
		if (!flag2)
		{
			object obj2 = obj - 1;
			if (flag2)
			{
				targetGroupFader = pose2_2TargetGroup;
			}
			else
			{
				targetGroupFader = (((nint)obj2 == 1) ? pose3TargetGroup : pose1TargetGroup);
			}
		}
		else
		{
			targetGroupFader = pose2_1TargetGroup;
		}
		targetGroupFader?.Show(delay);
		if ((object)SelfActions.Instance != null)
		{
			SelfActions.Instance.ShowTarget(delay);
		}
	}

	public void HideCurrentTargets()
	{
		//IL_0010: Expected Obj, but got I4
		//IL_0027: Unknown result type (might be due to invalid IL or missing references)
		//IL_002c: Expected Obj, but got Unknown
		object obj = CurrentPoseKind - 1;
		object obj2 = default;
		TargetGroupFader targetGroupFader;
		if (obj2 == null)
		{
			object obj3 = obj - 1;
			if (obj2 != null)
			{
				targetGroupFader = pose2_2TargetGroup;
			}
			else
			{
				targetGroupFader = (((nint)obj3 == 1) ? pose3TargetGroup : pose1TargetGroup);
			}
		}
		else
		{
			targetGroupFader = pose2_1TargetGroup;
		}
		targetGroupFader?.Hide();
		if ((object)SelfActions.Instance != null)
		{
			SelfActions.Instance.HideTarget();
		}
	}

	private TargetGroupFader GetCurrentTargetGroup()
	{
		//IL_0010: Expected Obj, but got I4
		//IL_0027: Unknown result type (might be due to invalid IL or missing references)
		//IL_002c: Expected Obj, but got Unknown
		object obj = CurrentPoseKind - 1;
		object obj2 = default;
		if (obj2 == null)
		{
			object obj3 = obj - 1;
			if (obj2 == null)
			{
				if ((nint)obj3 != 1)
				{
					return pose1TargetGroup;
				}
				return pose3TargetGroup;
			}
			return pose2_2TargetGroup;
		}
		return pose2_1TargetGroup;
	}

	private void ApplyBody(SkeletonGraphic target)
	{
		//IL_04ff: Expected Obj, but got I4
		//IL_02b1: Unknown result type (might be due to invalid IL or missing references)
		//IL_02b6: Expected Obj, but got Unknown
		//IL_0232: Expected I, but got Obj
		//IL_0274: Unknown result type (might be due to invalid IL or missing references)
		//IL_0279: Expected I4, but got Unknown
		if (pose1Skeleton != null)
		{
			GameObject gameObject = pose1Skeleton.gameObject;
			bool active = pose1Skeleton == target;
			gameObject.SetActive(active);
		}
		if (pose2_1Skeleton != null)
		{
			GameObject gameObject2 = pose2_1Skeleton.gameObject;
			bool active2 = pose2_1Skeleton == target;
			gameObject2.SetActive(active2);
		}
		if (pose2_2Skeleton != null)
		{
			GameObject gameObject3 = pose2_2Skeleton.gameObject;
			bool active3 = pose2_2Skeleton == target;
			gameObject3.SetActive(active3);
		}
		if (pose3Skeleton != null)
		{
			GameObject gameObject4 = pose3Skeleton.gameObject;
			bool active4 = pose3Skeleton == target;
			gameObject4.SetActive(active4);
		}
		CurrentSkeleton = target;
		bool flag = target == pose2_1Skeleton;
		bool flag2 = !flag;
		if (!flag)
		{
			bool flag3 = target == pose2_2Skeleton;
			flag2 = !flag3;
			if (!flag3)
			{
				nint num = (nint)typeof(UnityEngine.Object);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v645 @ rcx_v58 (Il2CppClass<UnityEngine.Object>)+E4]");
				flag2 = (nint)0 == 0;
				bool flag4 = target == pose3Skeleton;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sbb ecx,ecx\"");
				PoseKind poseKind = (PoseKind)(target & 3);
				CurrentPoseKind = poseKind;
			}
			else
			{
				CurrentPoseKind = PoseKind.Pose2_2;
			}
		}
		else
		{
			CurrentPoseKind = PoseKind.Pose2_1;
		}
		object obj = CurrentPoseKind - 1;
		TargetGroupFader targetGroupFader;
		if (!flag2)
		{
			object obj2 = obj - 1;
			if (flag2)
			{
				targetGroupFader = pose2_2TargetGroup;
			}
			else
			{
				targetGroupFader = (((nint)obj2 == 1) ? pose3TargetGroup : pose1TargetGroup);
			}
		}
		else
		{
			targetGroupFader = pose2_1TargetGroup;
		}
		targetGroupFader?.ResetHidden();
		ApplyUnderwear();
		ApplyArousalBody();
		if (target != null)
		{
			AnimationState animationState = target.AnimationState;
			TrackEntry trackEntry = animationState.SetAnimation(0, "idle", loop: true);
		}
		if (CurrentPoseKind == PoseKind.Pose2_1 && pose2_1HeadFace != null)
		{
			if (headFaceParts == null)
			{
				GameObject gameObject5 = pose2_1HeadFace.gameObject;
				FacePartTransitions facePartTransitions = gameObject5.AddComponent<FacePartTransitions>();
				headFaceParts = facePartTransitions;
				headFaceParts.Init(pose2_1HeadFace);
			}
			headFaceBusy = false;
			string text = ResolveHeadFaceIdleName();
			headFaceIdleName = text;
			string text2 = "idle/" + headFaceIdleName;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string animName = "pose1/" + text2;
			FaceController.PlayFace(pose2_1HeadFace, animName, loop: true);
		}
		if ((object)SleepCutController.Instance != null)
		{
			SleepCutController.Instance.Refresh(restoreTargets: false);
		}
		SyncTowel();
	}

	private void SyncTowel()
	{
		if (CurrentPoseKind != PoseKind.Pose2_1 && CurrentPoseKind != PoseKind.Pose2_2)
		{
			TowelOn = false;
		}
		UnityEngine.Object obj;
		if (CurrentPoseKind == PoseKind.Pose2_1)
		{
			obj = pose2_1HeadFace;
		}
		else if (CurrentPoseKind == PoseKind.Pose2_2 && this.faceController != null && !this.faceController.PussyShown)
		{
			FaceController faceController = this.faceController;
			obj = faceController.faceSkeleton;
		}
		else
		{
			obj = null;
		}
		if (obj != towelFace)
		{
			if (towelFace != null)
			{
				PlayTowel(towelFace, on: false, instant: true);
			}
			towelFace = (SkeletonGraphic)obj;
			if (obj != null && TowelOn)
			{
				PlayTowel((SkeletonGraphic)obj, on: true, instant: true);
			}
		}
	}

	public void SetTowel(bool on)
	{
		if (on != TowelOn)
		{
			TowelOn = on;
			if (towelFace != null)
			{
				PlayTowel(towelFace, on, instant: false);
			}
		}
	}

	public void KnockOffTowel()
	{
		if (!TowelOn)
		{
			return;
		}
		TowelOn = false;
		if (!(towelFace != null))
		{
			return;
		}
		Skeleton skeleton = towelFace.Skeleton;
		if (skeleton != null)
		{
			Skeleton skeleton2 = towelFace.Skeleton;
			Animation animation = skeleton2.Data.FindAnimation("Towel/Off");
			if (animation != null)
			{
				AnimationState animationState = towelFace.AnimationState;
				TrackEntry trackEntry = animationState.SetAnimation(6, "Towel/Off", loop: false);
				trackEntry.mixDuration = 0f;
				trackEntry.timeScale = towelKnockOffSpeed;
			}
		}
	}

	private static void PlayTowel(SkeletonGraphic face, bool on, bool instant)
	{
		bool flag = !on;
		string animationName = "Towel/Off";
		if (!flag)
		{
			animationName = "Towel/On";
		}
		if (!(face != null))
		{
			return;
		}
		Skeleton skeleton = face.Skeleton;
		if (skeleton == null)
		{
			return;
		}
		Skeleton skeleton2 = face.Skeleton;
		Animation animation = skeleton2.Data.FindAnimation(animationName);
		if (animation != null)
		{
			AnimationState animationState = face.AnimationState;
			TrackEntry trackEntry = animationState.SetAnimation(6, animationName, loop: false);
			if (instant)
			{
				trackEntry.trackTime = trackEntry.animationEnd;
				trackEntry.mixDuration = 0f;
			}
		}
	}

	public void PlayActionSequence(List<string> actionKeys, Action<int, float> onActionStarted = null, Action onFinished = null, bool allowFastForward = false)
	{
		//IL_0133: Expected Obj, but got I4
		//IL_0917: Expected Obj, but got I4
		//IL_0a0e: Expected I4, but got Obj
		//IL_0261: Expected Obj, but got I
		//IL_045e: Expected Obj, but got I
		//IL_0473: Expected F4, but got I
		//IL_0485: Invalid comparison between I and F4
		//IL_0829: Expected Obj, but got I
		Action action = default;
		Action onFinished2 = action;
		TrackEntry lastEntry;
		if (CurrentSkeleton != null && actionKeys != null && actionKeys._size != 0)
		{
			string posePath = GetPosePath(CurrentPoseKind);
			AnimationState animationState = CurrentSkeleton.AnimationState;
			Skeleton skeleton = CurrentSkeleton.Skeleton;
			lastEntry = null;
			bool flag = default;
			CanFastForward = flag;
			int num = 0;
			int num2 = 0;
			List<string> list = actionKeys;
			object arg = default;
			float delay = default;
			while (num2 < list._size)
			{
				string text = list[num];
				string text2;
				bool flag2;
				if (num <= 0)
				{
					text2 = (string)num;
					flag2 = false;
				}
				else
				{
					int index = num - 1;
					string text3 = list[index];
					bool flag3 = text3 == text;
					text2 = text;
					flag2 = flag3;
				}
				object obj = list._size - 1;
				bool flag4;
				if (num >= (nint)obj)
				{
					flag4 = false;
				}
				else
				{
					int index2 = num + 1;
					string text4 = list[index2];
					flag4 = text4 == text;
					text2 = text;
				}
				string text5;
				if (flag2)
				{
					bool flag5 = !flag4;
					text5 = "_end";
					if (!flag5)
					{
						text5 = "_mid";
					}
				}
				else
				{
					bool flag6 = !flag4;
					text5 = "";
					if (!flag6)
					{
						text5 = "_start";
					}
				}
				string text6 = ((List<string>)null)[(int)text2];
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v167 @ rax_v38 (System.String)+20]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v168 @ rax_v39+11]");
				bool flag7 = (nint)0 == 0;
				string text7 = text;
				if (!flag7)
				{
					string animationName = posePath + "/" + text + "_bra";
					Animation animation = skeleton.Data.FindAnimation(animationName);
					bool flag8 = animation == null;
					text7 = text;
					if (!flag8)
					{
						string text8 = text + "_bra";
						text7 = text8;
					}
				}
				string text9 = posePath + "/" + text7 + text5;
				bool flag9 = text5 != "";
				bool flag10 = !flag9;
				string text10 = text5;
				string text11 = null;
				string text12 = "";
				string text13 = text9;
				if (!flag10)
				{
					Animation animation2 = skeleton.Data.FindAnimation(text9);
					bool flag11 = animation2 != null;
					text10 = text5;
					text11 = null;
					text12 = text9;
					text13 = text9;
					if (!flag11)
					{
						string message = "[BodyPoseController] Animation not found: " + text9 + " -> using base (" + posePath + "/" + text7 + ")";
						Debug.LogWarning(message);
						string text14 = posePath + "/" + text7;
						text10 = null;
						text11 = text7;
						text12 = "/";
						text13 = text14;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804E8E70");
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v172 @ rax_v44+20]");
				object obj3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v195 @ rcx_v37+20]");
				float num3 = 0f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v195 @ rcx_v37+20]");
				if (!(0f < nippleUpThreshold))
				{
					string animationName2 = text13 + "_";
					Animation animation3 = skeleton.Data.FindAnimation(animationName2);
					if (animation3 != null)
					{
						string text15 = text13 + "_";
						text13 = text15;
					}
				}
				Animation animation4 = skeleton.Data.FindAnimation(text13);
				if (animation4 == null)
				{
					num3 = actionDuration;
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					string message2 = $"[BodyPoseController] Animation not found: {text13} -> using idle (treated as {arg}s)";
					Debug.LogWarning(message2);
					float num4 = actionDuration;
					text13 = "idle";
				}
				TrackEntry trackEntry = ((num != 0) ? animationState.AddAnimation(0, text13, loop: false, delay) : animationState.SetAnimation(0, text13, loop: false));
				lastEntry = trackEntry;
				float duration;
				if (animation4 == null)
				{
					duration = actionDuration;
					TrackEntry trackEntry2 = lastEntry;
					trackEntry2.animationEnd = actionDuration;
				}
				else
				{
					TrackEntry trackEntry3 = lastEntry;
					Animation animation5 = trackEntry3.Animation;
					duration = animation5.duration;
				}
				bool flag12 = text.StartsWith("head_");
				bool isHeadAction = flag12;
				string capturedAnimName = text13;
				if (num != 0)
				{
					float capturedDuration = duration;
					int index3 = num;
					AnimationState.TrackEntryDelegate onStart = null;
					AnimationState.TrackEntryDelegate trackEntryDelegate = (TrackEntry entry) =>
					{
						//IL_007f: Expected Obj, but got I
						//IL_008f: Expected Obj, but got I
						//IL_009f: Expected Obj, but got I
						entry.Start -= onStart;
						PlayHeadFaceIfNeeded();
						Action<int, float> action4 = onActionStarted;
						if (onActionStarted != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ rcx_v6 (System.Action`2<System.Int32, System.Single>)+18]");
							object obj4 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ rcx_v6 (System.Action`2<System.Int32, System.Single>)+28]");
							object obj5 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ rcx_v6 (System.Action`2<System.Int32, System.Single>)+40]");
							object obj6 = 0;
							float num5 = capturedDuration;
							int num6 = index3;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v110 @ rax_v6 (should have been resolved before IL gen)");
						}
					};
					onStart = trackEntryDelegate;
					lastEntry.Start += onStart;
					num++;
					action = null;
					num2 = num;
					list = actionKeys;
				}
				else
				{
					PlayHeadFaceIfNeeded();
					Action<int, float> action2 = onActionStarted;
					bool flag13 = onActionStarted == null;
					action = null;
					if (!flag13)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1332 @ rcx_v48 (System.Action`2<System.Int32, System.Single>)+28]");
						action = (Action)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1332 @ rcx_v48 (System.Action`2<System.Int32, System.Single>)+18] (should have been resolved before IL gen)");
					}
					num++;
					num2 = num;
					list = actionKeys;
				}
				void PlayHeadFaceIfNeeded()
				{
					BodyPoseController bodyPoseController = this;
					bodyPoseController.headActionNow = isHeadAction;
					if (isHeadAction)
					{
						BodyPoseController bodyPoseController2 = this;
						if (bodyPoseController2.pose2_1HeadFace != null)
						{
							BodyPoseController bodyPoseController3 = this;
							bodyPoseController3.headFaceBusy = true;
							string animName = capturedAnimName;
							MassageStateManager massageStateManager = MassageStateManager.Instance;
							MassageState massageState = massageStateManager.State;
							if (MassageState.IsDozingOrAsleep(massageState.relaxation))
							{
								string text16 = capturedAnimName + "_Asleep";
								animName = text16;
							}
							BodyPoseController bodyPoseController4 = this;
							FaceController.PlayFace(bodyPoseController4.pose2_1HeadFace, animName, loop: false);
						}
					}
				}
			}
			TrackEntry trackEntry4 = animationState.AddAnimation(0, "idle", loop: true, delay);
			AnimationState.TrackEntryDelegate value = OnLastActionComplete;
			lastEntry.Complete += value;
		}
		else
		{
			Action action3 = onFinished2;
			if (onFinished2 != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v802.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}
		void OnLastActionComplete(TrackEntry entry)
		{
			//IL_005d: Expected Obj, but got I4
			//IL_00a3: Expected Obj, but got I4
			//IL_021c: Expected Obj, but got I4
			//IL_0285: Expected Obj, but got I4
			//IL_01a2: Expected Obj, but got I4
			AnimationState.TrackEntryDelegate value2 = OnLastActionComplete;
			lastEntry.Complete -= value2;
			BodyPoseController bodyPoseController = this;
			bodyPoseController.headActionNow = false;
			CanFastForward = false;
			ApplyPlaybackSpeed(1f);
			bool willReactAfterCombo = ArinRequest.WillReactAfterCombo;
			object obj4 = 0;
			bool flag14 = false;
			if (!willReactAfterCombo)
			{
				BodyPoseController bodyPoseController2 = this;
				bool flag15 = bodyPoseController2.IsAnnoyed;
				obj4 = 0;
				flag14 = false;
				if (!flag15)
				{
					if (bodyPoseController2.CurrentPoseKind != PoseKind.Pose2_1 || !(bodyPoseController2.pose2_1HeadFace != null))
					{
						BodyPoseController bodyPoseController3 = this;
						bool flag16 = bodyPoseController3.faceController != null;
						bool flag17 = !flag16;
						obj4 = 0;
						flag14 = false;
						if (!flag17)
						{
							BodyPoseController bodyPoseController4 = this;
							FaceController faceController = bodyPoseController4.faceController;
							flag14 = faceController.currentIsSub2_2;
							faceController.PlayForPose(faceController.currentPose, faceController.currentIsSub2_2);
							obj4 = 0;
						}
						goto IL_02b0;
					}
					BodyPoseController bodyPoseController5 = this;
					string text16 = ResolveHeadFaceIdleName();
					bodyPoseController5.headFaceIdleName = text16;
					BodyPoseController bodyPoseController6 = this;
					BodyPoseController bodyPoseController7 = this;
					string text17 = "idle/" + bodyPoseController7.headFaceIdleName;
					string animName = HeadFacePath(text17);
					FaceController.PlayFace(bodyPoseController6.pose2_1HeadFace, animName, loop: true);
					obj4 = 0;
					flag14 = true;
				}
			}
			BodyPoseController bodyPoseController8 = this;
			bodyPoseController8.headFaceBusy = false;
			goto IL_02b0;
			IL_02b0:
			Action action4 = onFinished2;
			if (onFinished2 != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v340.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}
	}

	public void PlayFaceReaction(string actionKey, int category, bool pain = false)
	{
		bool flag2;
		SkeletonGraphic skeletonGraphic;
		string text3;
		if (!actionKey.StartsWith("head_"))
		{
			bool flag = !pain;
			flag2 = pain;
			if (!flag)
			{
				if (ShowingDialogueFace)
				{
					if (category != 4)
					{
						string text = ((CurrentPoseKind != PoseKind.Pose2_1) ? this.faceController.PainLoopPath : HeadPainLoop);
						dialogueFaceBefore = text;
					}
					return;
				}
				bool flag3 = category != 4;
				flag2 = pain;
				if (!flag3)
				{
					if (CurrentPoseKind == PoseKind.Pose2_1)
					{
						skeletonGraphic = pose2_1HeadFace;
					}
					else if (this.faceController != null)
					{
						FaceController faceController = this.faceController;
						skeletonGraphic = faceController.faceSkeleton;
					}
					else
					{
						skeletonGraphic = null;
					}
					string text2;
					if (CurrentPoseKind == PoseKind.Pose2_1)
					{
						text2 = HeadFacePath("Aroused_Pain");
					}
					else
					{
						bool flag4 = this.faceController != null;
						bool flag5 = !flag4;
						text3 = null;
						if (flag5)
						{
							goto IL_017c;
						}
						text2 = this.faceController.GetCurrentFacePath("Aroused_Pain");
					}
					text3 = text2;
					goto IL_017c;
				}
			}
			goto IL_05cf;
		}
		if (!(headFaceParts != null))
		{
			return;
		}
		if (pain)
		{
			string overName = headFaceParts.OverName;
			if (overName == null)
			{
				string headPainLoop = HeadPainLoop;
				headFaceParts.PlayOver(headPainLoop, loop: true);
			}
		}
		else
		{
			headFaceParts.EndOver();
		}
		return;
		IL_0662:
		SkeletonGraphic skeleton;
		string animName;
		bool loop;
		FaceController.PlayFace(skeleton, animName, loop);
		return;
		IL_05cf:
		if (CurrentPoseKind != PoseKind.Pose2_1)
		{
			FaceController faceController2 = this.faceController;
			if (!flag2)
			{
				if ((object)this.faceController == null || (faceController2.pussyToggle != flag2 && (faceController2.currentPose == 1 || faceController2.currentPose == 3) && !FaceController.NeedsFace))
				{
					return;
				}
				string reactionAnimationName = MassageLevelEffects.GetReactionAnimationName(category);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				string text4 = "pose1/" + reactionAnimationName;
				loop = false;
				animName = text4;
				skeleton = faceController2.faceSkeleton;
				goto IL_0662;
			}
			if ((object)this.faceController != null && (!faceController2.pussyToggle || (faceController2.currentPose != 1 && faceController2.currentPose != 3) || FaceController.NeedsFace))
			{
				string painLoopPath = this.faceController.PainLoopPath;
				FaceController.HoldFace(faceController2.faceSkeleton, painLoopPath);
			}
			return;
		}
		if (!(pose2_1HeadFace != null))
		{
			return;
		}
		skeletonGraphic = pose2_1HeadFace;
		headFaceBusy = true;
		if (!flag2)
		{
			string reactionAnimationName2 = MassageLevelEffects.GetReactionAnimationName(category);
			string text5 = HeadFacePath(reactionAnimationName2);
			loop = false;
			animName = text5;
			goto IL_0678;
		}
		string headPainLoop2 = HeadPainLoop;
		FaceController.HoldFace(pose2_1HeadFace, headPainLoop2);
		return;
		IL_0678:
		skeleton = skeletonGraphic;
		goto IL_0662;
		IL_017c:
		if (skeletonGraphic != null && text3 != null)
		{
			Skeleton skeleton2 = skeletonGraphic.Skeleton;
			Animation animation = skeleton2.Data.FindAnimation(text3);
			if (animation != null)
			{
				if (CurrentPoseKind == PoseKind.Pose2_1)
				{
					headFaceBusy = true;
				}
				loop = false;
				animName = text3;
				goto IL_0678;
			}
		}
		flag2 = false;
		goto IL_05cf;
	}

	public float HoldFace(string faceName, bool once = false, bool frozen = false)
	{
		//IL_03da: Expected F4, but got I4
		UnityEngine.Object faceSkeleton;
		string text;
		string text2;
		if (CurrentPoseKind != PoseKind.Pose2_1)
		{
			if (this.faceController != null)
			{
				FaceController faceController = this.faceController;
				if ((faceController.currentPose != 2 || faceController.currentIsSub2_2) && (!faceController.pussyToggle || (faceController.currentPose != 1 && faceController.currentPose != 3) || FaceController.NeedsFace))
				{
					FaceController faceController2 = this.faceController;
					faceSkeleton = faceController2.faceSkeleton;
					bool flag = faceName.StartsWith("New/");
					text = faceName;
					if (!flag)
					{
						text2 = this.faceController.GetCurrentFacePath(faceName);
						goto IL_0201;
					}
					goto IL_020e;
				}
			}
		}
		else if (pose2_1HeadFace != null)
		{
			headFaceBusy = true;
			bool flag2 = faceName.StartsWith("New/");
			faceSkeleton = pose2_1HeadFace;
			text = faceName;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
				if ((nint)0 == (flag2 ? 1 : 0))
				{
					_ = 1;
				}
				text2 = "pose1/" + faceName;
				faceSkeleton = pose2_1HeadFace;
				goto IL_0201;
			}
			goto IL_020e;
		}
		goto IL_03d1;
		IL_020e:
		TrackEntry trackEntry;
		if (faceSkeleton != null)
		{
			AnimationState animationState = ((SkeletonGraphic)faceSkeleton).AnimationState;
			trackEntry = animationState.GetCurrent(0);
		}
		else
		{
			trackEntry = null;
		}
		if (!once && trackEntry != null && trackEntry.loop != once)
		{
			Animation animation = trackEntry.Animation;
			if (!(animation.name != text))
			{
				goto IL_03d1;
			}
		}
		bool loop = (byte)((once ? 1u : 0u) ^ 1u) != 0;
		FaceController.PlayFace((SkeletonGraphic)faceSkeleton, text, loop);
		if (faceSkeleton != null)
		{
			AnimationState animationState2 = ((SkeletonGraphic)faceSkeleton).AnimationState;
			TrackEntry current = animationState2.GetCurrent(0);
			if (current != null)
			{
				Animation animation2 = current.Animation;
				if (animation2.name == text)
				{
					if (frozen)
					{
						current.timeScale = 0f;
					}
					Animation animation3 = current.Animation;
					return animation3.duration;
				}
			}
		}
		goto IL_03d1;
		IL_03d1:
		return 0f;
		IL_0201:
		text = text2;
		goto IL_020e;
	}

	public string FindNewFace(string name)
	{
		if (this.faceController != null)
		{
			FaceController faceController = this.faceController;
			if ((object)this.faceController != null)
			{
				return FaceController.FindNewFace(faceController.faceSkeleton, name);
			}
			return (string)(object)new NullReferenceException();
		}
		return null;
	}

	private unsafe string FindDialogueFace(string key)
	{
		//IL_01b9: Expected VT, but got Ref
		//IL_01e8: Expected VT, but got I4
		//IL_0209: Expected Obj, but got I4
		//IL_0278: Expected Obj, but got I4
		//IL_029c: Expected Obj, but got I4
		//IL_02bd: Expected Obj, but got I4
		string text = default;
		if (!string.IsNullOrEmpty(key))
		{
			if (dialogueFaces != null)
			{
				goto IL_067c;
			}
			if (this.faceController != null)
			{
				FaceController faceController = this.faceController;
				if ((object)this.faceController != null)
				{
					if (!(faceController.faceSkeleton != null))
					{
						goto IL_05fa;
					}
					FaceController faceController2 = this.faceController;
					if ((object)this.faceController != null && (object)faceController2.faceSkeleton != null)
					{
						Skeleton skeleton = faceController2.faceSkeleton.Skeleton;
						if (skeleton == null)
						{
							goto IL_05fa;
						}
						Dictionary<string, string> dictionary = new Dictionary<string, string>();
						dialogueFaces = dictionary;
						SkeletonData data = skeleton.Data;
						if (skeleton.Data != null && data.animations != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180ED5740");
							ExposedList<object>.Enumerator enumerator = default;
							while (enumerator.MoveNext())
							{
								bool flag = text == null;
								ExposedList<object>.Enumerator enumerator2 = (ExposedList<object>.Enumerator)(&enumerator);
								if (!flag)
								{
									bool flag2 = text.Length == 0;
									enumerator2 = (ExposedList<object>.Enumerator)text.Length;
									if (!flag2)
									{
										if (((string)text.Length).StartsWith("New/"))
										{
											if (text == null)
											{
												throw new NullReferenceException();
											}
											if (text.Length == 0)
											{
												throw new NullReferenceException();
											}
											int num = ((string)text.Length).LastIndexOf('/');
											int startIndex = num + 1;
											string key2 = ((string)text.Length).Substring(startIndex);
											((Dictionary<object, object>)(object)dialogueFaces)[(object)key2] = text.Length;
										}
										continue;
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							((ExposedList<Animation>.Enumerator*)(&enumerator))->Dispose();
							goto IL_067c;
						}
					}
				}
				goto IL_069b;
			}
		}
		goto IL_05fa;
		IL_067c:
		object value;
		if (dialogueFaces != null)
		{
			if (((Dictionary<object, object>)(object)dialogueFaces).TryGetValue((object)key, out value))
			{
				goto IL_05ed;
			}
			if (key != null)
			{
				int num2 = key.LastIndexOf('_');
				if (num2 > 0)
				{
					int startIndex2 = num2 + 1;
					string s = key.Substring(startIndex2);
					if (int.TryParse(s, out var result))
					{
						string text2 = key.Substring(0, num2);
						int startIndex3 = num2 + 1;
						string text3 = key.Substring(startIndex3);
						if (dialogueFaces != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
							Dictionary<object, object>.Enumerator enumerator3 = default;
							while (enumerator3.MoveNext())
							{
								string value2 = text2 + "_";
								if (text != null)
								{
									if (!text.StartsWith(value2))
									{
										continue;
									}
									if (text2 != null)
									{
										if (text != null)
										{
											int startIndex4 = text2.Length + 1;
											string text4 = text.Substring(startIndex4);
											if (text4 != null)
											{
												if (text4.Length > 1)
												{
													if (text3 == null)
													{
														throw new NullReferenceException();
													}
													if (text3.Length == 1 && int.TryParse(text4, out result) && text4.Contains(text3))
													{
														((Dictionary<string, string>.Enumerator*)(&enumerator3))->Dispose();
														Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
														return text;
													}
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
							((Dictionary<string, string>.Enumerator*)(&enumerator3))->Dispose();
							if (dialogueFaces != null)
							{
								if (((Dictionary<object, object>)(object)dialogueFaces).TryGetValue((object)text2, out value))
								{
									goto IL_05ed;
								}
								goto IL_05fa;
							}
						}
						goto IL_069b;
					}
				}
				goto IL_05fa;
			}
		}
		goto IL_069b;
		IL_05ed:
		return (string)value;
		IL_05fa:
		return null;
		IL_069b:
		return (string)(object)new NullReferenceException();
	}

	public void PlayDialogueFace(string key)
	{
		if (CurrentPoseKind == PoseKind.Pose1 && IsAnnoyed)
		{
			return;
		}
		SkeletonGraphic dialogueFaceSkeleton = DialogueFaceSkeleton;
		string text = FindDialogueFace(key);
		if (text == null || !(dialogueFaceSkeleton != null))
		{
			return;
		}
		Skeleton skeleton = dialogueFaceSkeleton.Skeleton;
		Animation animation = skeleton.Data.FindAnimation(text);
		if (animation == null)
		{
			return;
		}
		AnimationState animationState = dialogueFaceSkeleton.AnimationState;
		TrackEntry current = animationState.GetCurrent(0);
		if (headActionNow)
		{
			if (current == null)
			{
				goto IL_0287;
			}
			Animation animation2 = current.Animation;
			if (animation2.name.StartsWith("2-1/"))
			{
				if (key.StartsWith("pain_line_"))
				{
					Animation animation3 = current.Animation;
					if (!animation3.name.EndsWith("_Asleep") && (object)headFaceParts != null)
					{
						headFaceParts.PlayOver(text, loop: false);
					}
				}
				return;
			}
		}
		if (current != null)
		{
			Animation animation4 = current.Animation;
			if (animation4.name == text && !current.IsComplete)
			{
				return;
			}
		}
		goto IL_0287;
		IL_0287:
		if (dialogueFace != null && dialogueSkeleton == dialogueFaceSkeleton)
		{
			if (current == null)
			{
				goto IL_03ce;
			}
			Animation animation5 = current.Animation;
			if (!(animation5.name != dialogueFace))
			{
				goto IL_03d8;
			}
		}
		string text2;
		if (current != null)
		{
			bool loop = current.loop;
			TrackEntry trackEntry = current;
			if (!loop)
			{
				trackEntry = current.next;
			}
			if (trackEntry != null && trackEntry.loop)
			{
				Animation animation6 = trackEntry.Animation;
				text2 = animation6.name;
				goto IL_0472;
			}
		}
		goto IL_03ce;
		IL_0472:
		dialogueFaceBefore = text2;
		goto IL_03d8;
		IL_03ce:
		text2 = null;
		goto IL_0472;
		IL_03d8:
		dialogueFace = text;
		dialogueSkeleton = dialogueFaceSkeleton;
		if (dialogueFaceSkeleton == pose2_1HeadFace)
		{
			headFaceBusy = true;
		}
		FaceController.PlayFace(dialogueFaceSkeleton, text, loop: false);
	}

	public unsafe void BeginFaceStages(string key, int count)
	{
		//IL_020b: Expected native int or pointer, but got F4
		//IL_0222: Expected I, but got Obj
		//IL_0232: Expected VT, but got I
		//IL_0258: Expected VT, but got Ref
		//IL_02da: Expected Obj, but got I4
		//IL_02e2: Expected Obj, but got VT
		//IL_0583: Expected F4, but got I4
		//IL_0276: Expected Obj, but got I
		//IL_02a5: Expected VT, but got I
		//IL_02bc: Expected Obj, but got I4
		//IL_02cc: Expected Obj, but got I
		//IL_0304: Expected Obj, but got I
		//IL_032c: Expected Obj, but got I4
		//IL_0398: Expected Obj, but got I
		//IL_0401: Expected Obj, but got I4
		//IL_0414: Expected Obj, but got I4
		//IL_0430: Expected Obj, but got I4
		//IL_04c7: Unknown result type (might be due to invalid IL or missing references)
		//IL_04cc: Expected Obj, but got Unknown
		//IL_048d: Expected Obj, but got I4
		//IL_04af: Expected F4, but got Obj
		stagedEntry = null;
		SkeletonGraphic dialogueFaceSkeleton = DialogueFaceSkeleton;
		TrackEntry trackEntry;
		UnityEngine.Object obj;
		if (dialogueFaceSkeleton != null)
		{
			bool flag = (object)dialogueFaceSkeleton == null;
			obj = dialogueFaceSkeleton;
			if (!flag)
			{
				AnimationState animationState = dialogueFaceSkeleton.AnimationState;
				bool flag2 = animationState == null;
				obj = dialogueFaceSkeleton;
				if (!flag2)
				{
					TrackEntry current = animationState.GetCurrent(0);
					trackEntry = current;
					obj = (UnityEngine.Object)(object)animationState;
					goto IL_0528;
				}
			}
			goto IL_04e0;
		}
		trackEntry = null;
		obj = dialogueFaceSkeleton;
		goto IL_0528;
		IL_04e0:
		throw new NullReferenceException();
		IL_0528:
		if (count == 0 || trackEntry == null)
		{
			return;
		}
		Animation animation = trackEntry.Animation;
		if (trackEntry.Animation != null)
		{
			string text = FindDialogueFace(key);
			if (!(animation.name == text))
			{
				return;
			}
			obj = (UnityEngine.Object)(object)faceStops;
			if (faceStops != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v249 @ rcx_v7 (UnityEngine.Object)+1C]");
				_ = (nint)0 + (nint)1;
				_ = 0;
				Animation animation2 = trackEntry.Animation;
				if (trackEntry.Animation != null && animation2.timelines != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180ED5740");
					TrackEntry trackEntry2 = trackEntry;
					ExposedList<object>.Enumerator enumerator = default;
					float num = default;
					while (true)
					{
						object obj3;
						string text2;
						if (enumerator.MoveNext())
						{
							if (num == 0f)
							{
								continue;
							}
							float value = ((float*)(nint)num)->m_value;
							nint num2 = (nint)typeof(EventTimeline);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v546 @ r8_v10 (Il2CppClass<Spine.EventTimeline>)+130]");
							ExposedList<object>.Enumerator enumerator2 = (ExposedList<object>.Enumerator)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v222 @ r9_v5 (System.Single)+130]");
							nint num3 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v546 @ r8_v10 (Il2CppClass<Spine.EventTimeline>)+130]");
							bool flag3 = num3 < 0;
							ExposedList<object>.Enumerator enumerator3 = (ExposedList<object>.Enumerator)(&enumerator);
							if (!flag3)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v222 @ r9_v5 (System.Single)+C8]");
								object obj2 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v628 @ rax_v31+FFFFFFF8+v611 @ rax_v22 (Spine.ExposedList`1<System.Object>+Enumerator<System.Object>)*8]");
								bool flag4 = 0 != (nint)typeof(EventTimeline);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v546 @ r8_v10 (Il2CppClass<Spine.EventTimeline>)+130]");
								enumerator3 = (ExposedList<object>.Enumerator)0;
								if (!flag4)
								{
									obj3 = 1;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v546 @ r8_v10 (Il2CppClass<Spine.EventTimeline>)+130]");
									text2 = (string)0;
									goto IL_056b;
								}
							}
							obj3 = 0;
							text2 = (string)enumerator3;
							goto IL_056b;
						}
						((ExposedList<Timeline>.Enumerator*)(&enumerator))->Dispose();
						stagedEntry = trackEntry;
						stagedAnimation = trackEntry.Animation;
						faceStage = 0;
						HoldBeforeNextStage();
						return;
						IL_056b:
						bool flag5 = obj3 == null;
						float num4 = 0f;
						if (!flag5)
						{
							num4 = num;
						}
						if (num4 == 0f)
						{
							continue;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v570 @ r14_v7 (System.Single)+20]");
						object obj4 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v570 @ r14_v7 (System.Single)+20]");
						bool flag6 = (nint)0 == 0;
						obj = (UnityEngine.Object)(object)text2;
						object obj5 = 0;
						if (flag6)
						{
							break;
						}
						while (true)
						{
							object obj6 = obj5;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v220 @ r14_v8+18]");
							if ((nint)obj6 >= 0)
							{
								break;
							}
							object obj7 = obj5;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v220 @ r14_v8+18]");
							if ((nint)obj7 < 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v220 @ r14_v8+20+v274 @ rdi_v8*8]");
								trackEntry2 = (TrackEntry)0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v220 @ r14_v8+20+v274 @ rdi_v8*8]");
								bool flag7 = (nint)0 == 0;
								text2 = (string)(object)obj;
								if (!flag7)
								{
									text2 = (string)(object)trackEntry2.Animation;
									if (trackEntry2.Animation != null)
									{
										text2 = (string)text2.Length;
										bool flag8 = (string)text2.Length == "Next";
										bool flag9 = !flag8;
										obj = (UnityEngine.Object)text2.Length;
										if (!flag9)
										{
											List<float> list = faceStops;
											if (faceStops == null)
											{
												throw new NullReferenceException();
											}
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v374 @ rax_v27 (System.Collections.Generic.List`1<System.Single>)+18]");
											bool flag10 = (nint)0 >= (nint)count;
											obj = (UnityEngine.Object)text2.Length;
											if (!flag10)
											{
												faceStops.Add((float)trackEntry2.previous);
												obj = (UnityEngine.Object)(object)faceStops;
											}
										}
										obj5++;
										continue;
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new IndexOutOfRangeException();
						}
					}
					throw new NullReferenceException();
				}
			}
		}
		goto IL_04e0;
	}

	public void NextFaceStage()
	{
		if (stagedEntry == null)
		{
			return;
		}
		List<float> list = faceStops;
		int num = faceStage;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ rax_v3 (System.Collections.Generic.List`1<System.Single>)+18]");
		if ((nint)num >= (nint)0)
		{
			return;
		}
		SkeletonGraphic dialogueFaceSkeleton = DialogueFaceSkeleton;
		if (dialogueFaceSkeleton != null)
		{
			AnimationState animationState = dialogueFaceSkeleton.AnimationState;
			TrackEntry current = animationState.GetCurrent(0);
			if (current == stagedEntry)
			{
				TrackEntry trackEntry = stagedEntry;
				if (trackEntry.Animation == stagedAnimation)
				{
					int num2 = faceStage + 1;
					faceStage = num2;
					float num3 = faceStops[faceStage];
					float animationTime = stagedEntry.AnimationTime;
					if (num3 > animationTime)
					{
						TrackEntry trackEntry2 = stagedEntry;
						trackEntry2.trackTime = num3;
					}
					HoldBeforeNextStage();
					return;
				}
			}
		}
		stagedEntry = null;
	}

	private void HoldBeforeNextStage()
	{
		List<float> list = faceStops;
		TrackEntry trackEntry = stagedEntry;
		int num = faceStage;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v31 @ rax_v2 (System.Collections.Generic.List`1<System.Single>)+18]");
		float num3;
		if ((nint)num < (nint)0)
		{
			float num2 = faceStops[faceStage];
			num3 = num2 - 0.001f;
			float animationTime = stagedEntry.AnimationTime;
			if (num3 < animationTime)
			{
				num3 = animationTime;
			}
		}
		else
		{
			Animation animation = stagedAnimation;
			num3 = animation.duration;
		}
		trackEntry.animationEnd = num3;
	}

	public void EndDialogueFace()
	{
		if (headFaceParts != null)
		{
			string overName = headFaceParts.OverName;
			if (overName != null)
			{
				string overName2 = headFaceParts.OverName;
				string headPainLoop = HeadPainLoop;
				if (overName2 != headPainLoop)
				{
					string headPainLoop2 = HeadPainLoop;
					headFaceParts.PlayOver(headPainLoop2, loop: true);
				}
			}
		}
		if (dialogueFace == null)
		{
			return;
		}
		bool showingDialogueFace = ShowingDialogueFace;
		dialogueFace = null;
		dialogueSkeleton = null;
		if (showingDialogueFace && !IsAnnoyed)
		{
			if (dialogueFaceBefore != null && !dialogueFaceBefore.Contains("/idle/"))
			{
				FaceController.PlayFace(dialogueSkeleton, dialogueFaceBefore, loop: true);
			}
			else
			{
				ReleaseFace();
			}
		}
	}

	public void ReleaseFace()
	{
		if (CurrentPoseKind != PoseKind.Pose2_1)
		{
			FaceController faceController = this.faceController;
			if ((object)this.faceController != null)
			{
				this.faceController.PlayForPose(faceController.currentPose, faceController.currentIsSub2_2);
			}
			return;
		}
		bool flag = pose2_1HeadFace == null;
		if (!flag)
		{
			headFaceBusy = flag;
			string text = ResolveHeadFaceIdleName();
			headFaceIdleName = text;
			string text2 = "idle/" + headFaceIdleName;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string animName = "pose1/" + text2;
			FaceController.PlayFace(pose2_1HeadFace, animName, loop: true);
		}
	}

	public void PlayFaceOnceThenIdle(string faceName)
	{
		if (CurrentPoseKind != PoseKind.Pose2_1)
		{
			FaceController faceController = this.faceController;
			if ((object)this.faceController != null && (!faceController.pussyToggle || (faceController.currentPose != 1 && faceController.currentPose != 3) || FaceController.NeedsFace))
			{
				string currentIdleName = this.faceController.ResolveIdleName();
				faceController.currentIdleName = currentIdleName;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				string onceName = "pose1/" + faceName;
				string loopName = this.faceController.ResolveAnimation(faceController.currentPose, faceController.currentIsSub2_2);
				FaceController.PlayFaceThenLoop(faceController.faceSkeleton, onceName, loopName);
			}
			return;
		}
		bool flag = pose2_1HeadFace == null;
		if (!flag)
		{
			headFaceBusy = flag;
			string text = ResolveHeadFaceIdleName();
			headFaceIdleName = text;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string onceName2 = "pose1/" + faceName;
			string text2 = "idle/" + headFaceIdleName;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string loopName2 = "pose1/" + text2;
			FaceController.PlayFaceThenLoop(pose2_1HeadFace, onceName2, loopName2);
		}
	}

	public void PlayAnnoyed(string pose1BodyAnimation, bool coverBody = true)
	{
		//IL_0233: Expected Obj, but got I4
		if (IsAnnoyed)
		{
			return;
		}
		if (TowelOn)
		{
			TowelOn = false;
			if (towelFace != null)
			{
				Skeleton skeleton = towelFace.Skeleton;
				if (skeleton != null)
				{
					Skeleton skeleton2 = towelFace.Skeleton;
					Animation animation = skeleton2.Data.FindAnimation("Towel/Off");
					if (animation != null)
					{
						AnimationState animationState = towelFace.AnimationState;
						TrackEntry trackEntry = animationState.SetAnimation(6, "Towel/Off", loop: false);
						trackEntry.mixDuration = 0f;
						trackEntry.timeScale = towelKnockOffSpeed;
					}
				}
			}
		}
		IsAnnoyed = true;
		if (CurrentPoseKind != PoseKind.Pose1)
		{
			if (CurrentPoseKind == PoseKind.Pose2_1)
			{
				headFaceBusy = true;
			}
		}
		else
		{
			FaceController faceController = this.faceController;
			if ((object)this.faceController != null && faceController.faceSkeleton != null)
			{
				Skeleton skeleton3 = faceController.faceSkeleton.Skeleton;
				Animation animation2 = skeleton3.Data.FindAnimation("Annoyed/pose1_in");
				if (animation2 != null)
				{
					AnimationState animationState2 = faceController.faceSkeleton.AnimationState;
					TrackEntry trackEntry2 = animationState2.SetAnimation(2, "Annoyed/pose1_in", loop: false);
					faceController.AnnoyedOverlayOn = true;
				}
			}
		}
		bool flag;
		if (CurrentPoseKind == PoseKind.Pose2_2)
		{
			flag = true;
		}
		else
		{
			object obj = CurrentPoseKind - 3;
			bool flag2 = obj == null;
			flag = flag2;
		}
		if (!(CurrentSkeleton != null) || (!coverBody && CurrentPoseKind != PoseKind.Pose1))
		{
			return;
		}
		bodyAnnoyedEntry = null;
		Skeleton skeleton4 = CurrentSkeleton.Skeleton;
		Animation animation3 = skeleton4.Data.FindAnimation(pose1BodyAnimation);
		if (animation3 == null)
		{
			if (!flag)
			{
				string message = "[BodyPoseController] Body animation not found: " + pose1BodyAnimation;
				Debug.LogWarning(message);
				bodyAnnoyedSkeleton = CurrentSkeleton;
				return;
			}
		}
		else
		{
			AnimationState animationState3 = CurrentSkeleton.AnimationState;
			TrackEntry trackEntry3 = animationState3.SetAnimation(0, pose1BodyAnimation, loop: false);
			AnimationState.TrackEntryDelegate value = OnBodyAnnoyedReplaced;
			trackEntry3.Interrupt += value;
			AnimationState.TrackEntryDelegate value2 = OnBodyAnnoyedReplaced;
			trackEntry3.End += value2;
			bodyAnnoyedEntry = trackEntry3;
			isBodyAnnoyed = true;
			if (!flag)
			{
				goto IL_049c;
			}
		}
		isBodyAnnoyed = true;
		goto IL_049c;
		IL_049c:
		bodyAnnoyedSkeleton = CurrentSkeleton;
		if (flag)
		{
			ApplyUnderwear();
		}
	}

	private void OnBodyAnnoyedReplaced(TrackEntry entry)
	{
		if (entry == bodyAnnoyedEntry)
		{
			ClearBodyAnnoyed();
		}
	}

	private void ClearBodyAnnoyed()
	{
		TrackEntry trackEntry;
		if (isBodyAnnoyed && bodyAnnoyedSkeleton != null)
		{
			bool flag = bodyAnnoyedSkeleton == CurrentSkeleton;
			isBodyAnnoyed = false;
			bodyAnnoyedEntry = null;
			bool flag2 = !flag;
			trackEntry = null;
			if (!flag2)
			{
				ApplyUnderwear();
				trackEntry = null;
			}
		}
		else
		{
			isBodyAnnoyed = false;
			bodyAnnoyedEntry = null;
			trackEntry = null;
		}
		bodyAnnoyedSkeleton = (SkeletonGraphic)(object)trackEntry;
	}

	public void StopAnnoyed()
	{
		if (!IsAnnoyed)
		{
			return;
		}
		bool flag = CurrentPoseKind == PoseKind.Pose2_1;
		IsAnnoyed = false;
		if (!flag)
		{
			if ((object)this.faceController != null)
			{
				this.faceController.EndAnnoyedOverlay();
			}
			FaceController faceController = this.faceController;
			if ((object)this.faceController != null)
			{
				this.faceController.PlayForPose(faceController.currentPose, faceController.currentIsSub2_2);
			}
		}
		else if (pose2_1HeadFace != null)
		{
			headFaceBusy = false;
			string text = ResolveHeadFaceIdleName();
			headFaceIdleName = text;
			string text2 = "idle/" + headFaceIdleName;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string animName = "pose1/" + text2;
			FaceController.PlayFace(pose2_1HeadFace, animName, loop: true);
		}
		if (isBodyAnnoyed)
		{
			ClearBodyAnnoyed();
			if (bodyAnnoyedEntry != null && CurrentSkeleton != null)
			{
				AnimationState animationState = CurrentSkeleton.AnimationState;
				TrackEntry trackEntry = animationState.SetAnimation(0, "idle", loop: true);
			}
		}
	}

	public void PlayFaceSleepyHold(string actionKey, string idleName)
	{
		bool flag = actionKey.StartsWith("head_");
		if (flag)
		{
			return;
		}
		SkeletonGraphic faceSkeleton;
		if (CurrentPoseKind != PoseKind.Pose2_1)
		{
			FaceController faceController = this.faceController;
			if ((object)this.faceController == null)
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7170]");
			if ((nint)0 == (flag ? 1 : 0))
			{
				_ = 1;
			}
			if (faceController.pussyToggle && (faceController.currentPose == 1 || faceController.currentPose == 3) && !FaceController.NeedsFace)
			{
				return;
			}
			faceController.currentIdleName = idleName;
			faceSkeleton = faceController.faceSkeleton;
		}
		else
		{
			if (!(pose2_1HeadFace != null))
			{
				return;
			}
			headFaceBusy = true;
			headFaceIdleName = idleName;
			faceSkeleton = pose2_1HeadFace;
		}
		string text = "idle/" + idleName;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7169]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		string animName = "pose1/" + text;
		FaceController.PlayFace(faceSkeleton, animName, loop: true);
	}

	private static string GetPosePath(PoseKind pose)
	{
		//IL_0092: Expected Obj, but got I4
		//IL_003c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0041: Expected Obj, but got Unknown
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A713C]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		object obj = pose - 1;
		bool flag = pose == PoseKind.Pose2_1;
		if (!flag)
		{
			object obj2 = obj - 1;
			if (!flag)
			{
				if ((nint)obj2 != 1)
				{
					return "1";
				}
				return "3";
			}
			return "2-2";
		}
		return "2-1";
	}

	public void ApplyUnderwear()
	{
		//IL_1425: Expected Obj, but got I4
		//IL_2281: Expected Obj, but got I4
		//IL_15a0: Expected Obj, but got I4
		//IL_1728: Expected Obj, but got I4
		//IL_22f4: Expected Obj, but got I4
		if (!(CurrentSkeleton != null))
		{
			return;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2.State;
		Skeleton skeleton = CurrentSkeleton.Skeleton;
		Slot slot = skeleton.FindSlot("bra");
		if (slot != null)
		{
			Skeleton skeleton2 = CurrentSkeleton.Skeleton;
			string attachmentName = "bra";
			if (!massageState.arinBraOn)
			{
				attachmentName = null;
			}
			skeleton2.SetAttachment("bra", attachmentName);
		}
		Skeleton skeleton3 = CurrentSkeleton.Skeleton;
		Slot slot2 = skeleton3.FindSlot("bra_");
		if (slot2 != null)
		{
			Skeleton skeleton4 = CurrentSkeleton.Skeleton;
			string attachmentName2 = "bra_";
			if (!massageState.arinBraOn)
			{
				attachmentName2 = null;
			}
			skeleton4.SetAttachment("bra_", attachmentName2);
		}
		Skeleton skeleton5 = CurrentSkeleton.Skeleton;
		Slot slot3 = skeleton5.FindSlot("panty");
		if (slot3 != null)
		{
			Skeleton skeleton6 = CurrentSkeleton.Skeleton;
			string attachmentName3 = "panty";
			if (!massageState2.arinPantyOn)
			{
				attachmentName3 = null;
			}
			skeleton6.SetAttachment("panty", attachmentName3);
		}
		Skeleton skeleton7 = CurrentSkeleton.Skeleton;
		Slot slot4 = skeleton7.FindSlot("panty_");
		if (slot4 != null)
		{
			Skeleton skeleton8 = CurrentSkeleton.Skeleton;
			string attachmentName4 = "panty_";
			if (!massageState2.arinPantyOn)
			{
				attachmentName4 = null;
			}
			skeleton8.SetAttachment("panty_", attachmentName4);
		}
		Skeleton skeleton9 = CurrentSkeleton.Skeleton;
		Slot slot5 = skeleton9.FindSlot("1_butt_2_shadow_Right_panty");
		if (slot5 != null)
		{
			Skeleton skeleton10 = CurrentSkeleton.Skeleton;
			string attachmentName5 = "1_butt_2_shadow_Right_panty";
			if (!massageState2.arinPantyOn)
			{
				attachmentName5 = null;
			}
			skeleton10.SetAttachment("1_butt_2_shadow_Right_panty", attachmentName5);
		}
		Skeleton skeleton11 = CurrentSkeleton.Skeleton;
		Slot slot6 = skeleton11.FindSlot("1_butt_2_shadow_panty");
		if (slot6 != null)
		{
			Skeleton skeleton12 = CurrentSkeleton.Skeleton;
			string attachmentName6 = "1_butt_2_shadow_panty";
			if (!massageState2.arinPantyOn)
			{
				attachmentName6 = null;
			}
			skeleton12.SetAttachment("1_butt_2_shadow_panty", attachmentName6);
		}
		Skeleton skeleton13 = CurrentSkeleton.Skeleton;
		Slot slot7 = skeleton13.FindSlot("1_butt_3_Left_panty");
		if (slot7 != null)
		{
			Skeleton skeleton14 = CurrentSkeleton.Skeleton;
			string attachmentName7 = "1_butt_3_Left_panty";
			if (!massageState2.arinPantyOn)
			{
				attachmentName7 = null;
			}
			skeleton14.SetAttachment("1_butt_3_Left_panty", attachmentName7);
		}
		Skeleton skeleton15 = CurrentSkeleton.Skeleton;
		Slot slot8 = skeleton15.FindSlot("1_butt_1_panty");
		if (slot8 != null)
		{
			Skeleton skeleton16 = CurrentSkeleton.Skeleton;
			string attachmentName8 = "1_butt_1_panty";
			if (!massageState2.arinPantyOn)
			{
				attachmentName8 = null;
			}
			skeleton16.SetAttachment("1_butt_1_panty", attachmentName8);
		}
		Skeleton skeleton17 = CurrentSkeleton.Skeleton;
		Slot slot9 = skeleton17.FindSlot("1_butt_3_panty");
		if (slot9 != null)
		{
			Skeleton skeleton18 = CurrentSkeleton.Skeleton;
			string attachmentName9 = "1_butt_3_panty";
			if (!massageState2.arinPantyOn)
			{
				attachmentName9 = null;
			}
			skeleton18.SetAttachment("1_butt_3_panty", attachmentName9);
		}
		Skeleton skeleton19 = CurrentSkeleton.Skeleton;
		Slot slot10 = skeleton19.FindSlot("1_butt_4_shadow_panty2");
		if (slot10 != null)
		{
			Skeleton skeleton20 = CurrentSkeleton.Skeleton;
			string attachmentName10 = "1_butt_4_shadow_panty2";
			if (!massageState2.arinPantyOn)
			{
				attachmentName10 = null;
			}
			skeleton20.SetAttachment("1_butt_4_shadow_panty2", attachmentName10);
		}
		Skeleton skeleton21 = CurrentSkeleton.Skeleton;
		Slot slot11 = skeleton21.FindSlot("1_butt_4_shadow_panty");
		if (slot11 != null)
		{
			Skeleton skeleton22 = CurrentSkeleton.Skeleton;
			string attachmentName11 = "1_butt_4_shadow_panty";
			if (!massageState2.arinPantyOn)
			{
				attachmentName11 = null;
			}
			skeleton22.SetAttachment("1_butt_4_shadow_panty", attachmentName11);
		}
		Skeleton skeleton23 = CurrentSkeleton.Skeleton;
		Slot slot12 = skeleton23.FindSlot("1_back1_shadow_L_");
		if (slot12 != null)
		{
			Skeleton skeleton24 = CurrentSkeleton.Skeleton;
			string attachmentName12 = "1_back1_shadow_L_";
			if (!massageState.arinBraOn)
			{
				attachmentName12 = null;
			}
			skeleton24.SetAttachment("1_back1_shadow_L_", attachmentName12);
		}
		Skeleton skeleton25 = CurrentSkeleton.Skeleton;
		Slot slot13 = skeleton25.FindSlot("1_back1_shadow_R_");
		if (slot13 != null)
		{
			Skeleton skeleton26 = CurrentSkeleton.Skeleton;
			string attachmentName13 = "1_back1_shadow_R_";
			if (!massageState.arinBraOn)
			{
				attachmentName13 = null;
			}
			skeleton26.SetAttachment("1_back1_shadow_R_", attachmentName13);
		}
		string attachmentName14 = "arm1_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName14 = null;
		}
		Skeleton skeleton27 = CurrentSkeleton.Skeleton;
		Slot slot14 = skeleton27.FindSlot("arm1_shadow_bra");
		if (slot14 != null)
		{
			Skeleton skeleton28 = CurrentSkeleton.Skeleton;
			skeleton28.SetAttachment("arm1_shadow_bra", attachmentName14);
		}
		string attachmentName15 = "arm1_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName15 = null;
		}
		Skeleton skeleton29 = CurrentSkeleton.Skeleton;
		Slot slot15 = skeleton29.FindSlot("arm1_shadow_bra2");
		if (slot15 != null)
		{
			Skeleton skeleton30 = CurrentSkeleton.Skeleton;
			skeleton30.SetAttachment("arm1_shadow_bra2", attachmentName15);
		}
		string attachmentName16 = "arm1_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName16 = null;
		}
		Skeleton skeleton31 = CurrentSkeleton.Skeleton;
		Slot slot16 = skeleton31.FindSlot("belly_1_bra3");
		if (slot16 != null)
		{
			Skeleton skeleton32 = CurrentSkeleton.Skeleton;
			skeleton32.SetAttachment("belly_1_bra3", attachmentName16);
		}
		string attachmentName17 = "arm1_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName17 = null;
		}
		Skeleton skeleton33 = CurrentSkeleton.Skeleton;
		Slot slot17 = skeleton33.FindSlot("belly_1_bra4");
		if (slot17 != null)
		{
			Skeleton skeleton34 = CurrentSkeleton.Skeleton;
			skeleton34.SetAttachment("belly_1_bra4", attachmentName17);
		}
		string attachmentName18 = "2-1_thumb_up";
		if (!massageState.arinBraOn)
		{
			attachmentName18 = null;
		}
		Skeleton skeleton35 = CurrentSkeleton.Skeleton;
		Slot slot18 = skeleton35.FindSlot("2-1_thumb_up_bra");
		if (slot18 != null)
		{
			Skeleton skeleton36 = CurrentSkeleton.Skeleton;
			skeleton36.SetAttachment("2-1_thumb_up_bra", attachmentName18);
		}
		string attachmentName19 = "2-1_thumb_up";
		if (!massageState.arinBraOn)
		{
			attachmentName19 = null;
		}
		Skeleton skeleton37 = CurrentSkeleton.Skeleton;
		Slot slot19 = skeleton37.FindSlot("2-1_thumb_up_bra2");
		if (slot19 != null)
		{
			Skeleton skeleton38 = CurrentSkeleton.Skeleton;
			skeleton38.SetAttachment("2-1_thumb_up_bra2", attachmentName19);
		}
		string attachmentName20 = "2-1_thumb_push";
		if (!massageState.arinBraOn)
		{
			attachmentName20 = null;
		}
		Skeleton skeleton39 = CurrentSkeleton.Skeleton;
		Slot slot20 = skeleton39.FindSlot("2-1_thumb_push_bra");
		if (slot20 != null)
		{
			Skeleton skeleton40 = CurrentSkeleton.Skeleton;
			skeleton40.SetAttachment("2-1_thumb_push_bra", attachmentName20);
		}
		string attachmentName21 = "2-1_thumb_push";
		if (!massageState.arinBraOn)
		{
			attachmentName21 = null;
		}
		Skeleton skeleton41 = CurrentSkeleton.Skeleton;
		Slot slot21 = skeleton41.FindSlot("2-1_thumb_push_bra2");
		if (slot21 != null)
		{
			Skeleton skeleton42 = CurrentSkeleton.Skeleton;
			skeleton42.SetAttachment("2-1_thumb_push_bra2", attachmentName21);
		}
		string attachmentName22 = "2-1_thumb_down";
		if (!massageState.arinBraOn)
		{
			attachmentName22 = null;
		}
		Skeleton skeleton43 = CurrentSkeleton.Skeleton;
		Slot slot22 = skeleton43.FindSlot("2-1_thumb_down_bra");
		if (slot22 != null)
		{
			Skeleton skeleton44 = CurrentSkeleton.Skeleton;
			skeleton44.SetAttachment("2-1_thumb_down_bra", attachmentName22);
		}
		string attachmentName23 = "2-1_thumb_down";
		if (!massageState.arinBraOn)
		{
			attachmentName23 = null;
		}
		Skeleton skeleton45 = CurrentSkeleton.Skeleton;
		Slot slot23 = skeleton45.FindSlot("2-1_thumb_down_bra2");
		if (slot23 != null)
		{
			Skeleton skeleton46 = CurrentSkeleton.Skeleton;
			skeleton46.SetAttachment("2-1_thumb_down_bra2", attachmentName23);
		}
		string attachmentName24 = "2-1_chest_4_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName24 = null;
		}
		Skeleton skeleton47 = CurrentSkeleton.Skeleton;
		Slot slot24 = skeleton47.FindSlot("2-1_chest_4_shadow_bra");
		if (slot24 != null)
		{
			Skeleton skeleton48 = CurrentSkeleton.Skeleton;
			skeleton48.SetAttachment("2-1_chest_4_shadow_bra", attachmentName24);
		}
		string attachmentName25 = "2-1_chest_4_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName25 = null;
		}
		Skeleton skeleton49 = CurrentSkeleton.Skeleton;
		Slot slot25 = skeleton49.FindSlot("2-1_chest_4_shadow_bra2");
		if (slot25 != null)
		{
			Skeleton skeleton50 = CurrentSkeleton.Skeleton;
			skeleton50.SetAttachment("2-1_chest_4_shadow_bra2", attachmentName25);
		}
		string attachmentName26 = "2-1_chest_5_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName26 = null;
		}
		Skeleton skeleton51 = CurrentSkeleton.Skeleton;
		Slot slot26 = skeleton51.FindSlot("2-1_chest_5_shadow_bra2");
		if (slot26 != null)
		{
			Skeleton skeleton52 = CurrentSkeleton.Skeleton;
			skeleton52.SetAttachment("2-1_chest_5_shadow_bra2", attachmentName26);
		}
		string attachmentName27 = "2-1_chest_5_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName27 = null;
		}
		Skeleton skeleton53 = CurrentSkeleton.Skeleton;
		Slot slot27 = skeleton53.FindSlot("2-1_chest_5_shadow_bra3");
		if (slot27 != null)
		{
			Skeleton skeleton54 = CurrentSkeleton.Skeleton;
			skeleton54.SetAttachment("2-1_chest_5_shadow_bra3", attachmentName27);
		}
		string attachmentName28 = "1_back1_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName28 = null;
		}
		Skeleton skeleton55 = CurrentSkeleton.Skeleton;
		Slot slot28 = skeleton55.FindSlot("1_back1_shadow_");
		if (slot28 != null)
		{
			Skeleton skeleton56 = CurrentSkeleton.Skeleton;
			skeleton56.SetAttachment("1_back1_shadow_", attachmentName28);
		}
		string attachmentName29 = "1_back1_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName29 = null;
		}
		Skeleton skeleton57 = CurrentSkeleton.Skeleton;
		Slot slot29 = skeleton57.FindSlot("1_back1_shadow_2");
		if (slot29 != null)
		{
			Skeleton skeleton58 = CurrentSkeleton.Skeleton;
			skeleton58.SetAttachment("1_back1_shadow_2", attachmentName29);
		}
		string attachmentName30 = "1_back1_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName30 = null;
		}
		Skeleton skeleton59 = CurrentSkeleton.Skeleton;
		Slot slot30 = skeleton59.FindSlot("1_back1_shadow_3");
		if (slot30 != null)
		{
			Skeleton skeleton60 = CurrentSkeleton.Skeleton;
			skeleton60.SetAttachment("1_back1_shadow_3", attachmentName30);
		}
		string attachmentName31 = "1_back1_shadow";
		if (!massageState.arinBraOn)
		{
			attachmentName31 = null;
		}
		Skeleton skeleton61 = CurrentSkeleton.Skeleton;
		Slot slot31 = skeleton61.FindSlot("1_back1_shadow_4");
		if (slot31 != null)
		{
			Skeleton skeleton62 = CurrentSkeleton.Skeleton;
			skeleton62.SetAttachment("1_back1_shadow_4", attachmentName31);
		}
		string slotName;
		string attachmentName32;
		if (~(massageState2.arinPantyOn ? 1u : 0u) == 0)
		{
			slotName = "2-2_pelvis_1_shadow_panty";
			attachmentName32 = "2-2_pelvis_1_shadow_panty";
		}
		else
		{
			slotName = "2-2_pelvis_1_shadow_panty";
			attachmentName32 = null;
		}
		Skeleton skeleton63 = CurrentSkeleton.Skeleton;
		Slot slot32 = skeleton63.FindSlot(slotName);
		if (slot32 != null)
		{
			Skeleton skeleton64 = CurrentSkeleton.Skeleton;
			skeleton64.SetAttachment(slotName, attachmentName32);
		}
		string attachmentName33 = "2-2_pelvis_1_shadow_panty";
		if (!massageState2.arinPantyOn)
		{
			attachmentName33 = null;
		}
		Skeleton skeleton65 = CurrentSkeleton.Skeleton;
		Slot slot33 = skeleton65.FindSlot("2-2_pelvis_1_shadow_panty2");
		if (slot33 != null)
		{
			Skeleton skeleton66 = CurrentSkeleton.Skeleton;
			skeleton66.SetAttachment("2-2_pelvis_1_shadow_panty2", attachmentName33);
		}
		string attachmentName34 = "2-2_pelvis_2_shadow";
		if (!massageState2.arinPantyOn)
		{
			attachmentName34 = null;
		}
		Skeleton skeleton67 = CurrentSkeleton.Skeleton;
		Slot slot34 = skeleton67.FindSlot("2-2_pelvis_2_shadow_panty");
		if (slot34 != null)
		{
			Skeleton skeleton68 = CurrentSkeleton.Skeleton;
			skeleton68.SetAttachment("2-2_pelvis_2_shadow_panty", attachmentName34);
		}
		string slotName2;
		string attachmentName35;
		if (~(massageState2.arinPantyOn ? 1u : 0u) == 0)
		{
			slotName2 = "2-2_pelvis_3_shadow_panty";
			attachmentName35 = "2-2_pelvis_3_shadow_panty";
		}
		else
		{
			slotName2 = "2-2_pelvis_3_shadow_panty";
			attachmentName35 = null;
		}
		Skeleton skeleton69 = CurrentSkeleton.Skeleton;
		Slot slot35 = skeleton69.FindSlot(slotName2);
		if (slot35 != null)
		{
			Skeleton skeleton70 = CurrentSkeleton.Skeleton;
			skeleton70.SetAttachment(slotName2, attachmentName35);
		}
		bool flag;
		bool flag2;
		if (!isBodyAnnoyed)
		{
			flag = false;
			flag2 = false;
		}
		else
		{
			bool flag3 = bodyAnnoyedSkeleton == CurrentSkeleton;
			if (!flag3)
			{
				flag = flag3;
				flag2 = false;
			}
			else
			{
				object obj = CurrentPoseKind - 2;
				bool flag4 = obj == null;
				flag = flag3;
				flag2 = flag4;
			}
		}
		object obj2 = flag2 & massageState.arinBraOn;
		Skeleton skeleton71 = CurrentSkeleton.Skeleton;
		Slot slot36 = skeleton71.FindSlot("2-2_Arm_Bra");
		if (slot36 != null)
		{
			Skeleton skeleton72 = CurrentSkeleton.Skeleton;
			bool flag5 = obj2 != null;
			string attachmentName36 = "2-2_Arm_Bra";
			if (!flag5)
			{
				attachmentName36 = null;
			}
			skeleton72.SetAttachment("2-2_Arm_Bra", attachmentName36);
		}
		bool flag6 = !flag2;
		bool flag7 = false;
		if (!flag6)
		{
			bool flag8 = !massageState.arinBraOn;
			flag7 = flag8;
		}
		Skeleton skeleton73 = CurrentSkeleton.Skeleton;
		Slot slot37 = skeleton73.FindSlot("2-2_Arm_Nobra");
		if (slot37 != null)
		{
			Skeleton skeleton74 = CurrentSkeleton.Skeleton;
			string attachmentName37 = "2-2_Arm_Nobra";
			if (!flag7)
			{
				attachmentName37 = null;
			}
			skeleton74.SetAttachment("2-2_Arm_Nobra", attachmentName37);
		}
		object obj3 = flag2 & massageState2.arinPantyOn;
		Skeleton skeleton75 = CurrentSkeleton.Skeleton;
		Slot slot38 = skeleton75.FindSlot("2-2_Leg_Panty");
		if (slot38 != null)
		{
			Skeleton skeleton76 = CurrentSkeleton.Skeleton;
			bool flag9 = obj3 != null;
			string attachmentName38 = "2-2_Leg_Panty";
			if (!flag9)
			{
				attachmentName38 = null;
			}
			skeleton76.SetAttachment("2-2_Leg_Panty", attachmentName38);
		}
		bool flag10 = !flag2;
		bool flag11 = false;
		if (!flag10)
		{
			bool flag12 = !massageState2.arinPantyOn;
			flag11 = flag12;
		}
		Skeleton skeleton77 = CurrentSkeleton.Skeleton;
		Slot slot39 = skeleton77.FindSlot("2-2_Leg_NoPanty");
		if (slot39 != null)
		{
			Skeleton skeleton78 = CurrentSkeleton.Skeleton;
			string attachmentName39 = "2-2_Leg_NoPanty";
			if (!flag11)
			{
				attachmentName39 = null;
			}
			skeleton78.SetAttachment("2-2_Leg_NoPanty", attachmentName39);
		}
		bool flag13;
		if (!flag)
		{
			flag13 = false;
		}
		else
		{
			object obj4 = CurrentPoseKind - 3;
			bool flag14 = obj4 == null;
			flag13 = flag14;
		}
		object obj5 = flag13 & massageState2.arinPantyOn;
		Skeleton skeleton79 = CurrentSkeleton.Skeleton;
		Slot slot40 = skeleton79.FindSlot("3_Arm_Panty");
		if (slot40 != null)
		{
			Skeleton skeleton80 = CurrentSkeleton.Skeleton;
			bool flag15 = obj5 != null;
			string attachmentName40 = "3_Arm_Panty";
			if (!flag15)
			{
				attachmentName40 = null;
			}
			skeleton80.SetAttachment("3_Arm_Panty", attachmentName40);
		}
		bool flag16 = !flag13;
		bool flag17 = false;
		if (!flag16)
		{
			bool flag18 = !massageState2.arinPantyOn;
			flag17 = flag18;
		}
		Skeleton skeleton81 = CurrentSkeleton.Skeleton;
		Slot slot41 = skeleton81.FindSlot("3_Arm_Nopanty");
		if (slot41 != null)
		{
			Skeleton skeleton82 = CurrentSkeleton.Skeleton;
			string attachmentName41 = "3_Arm_Nopanty";
			if (!flag17)
			{
				attachmentName41 = null;
			}
			skeleton82.SetAttachment("3_Arm_Nopanty", attachmentName41);
		}
		string slotName3;
		string attachmentName42;
		if (~(massageState.arinBraOn ? 1u : 0u) == 0)
		{
			slotName3 = "3_back_1_shadowIn_bra";
			attachmentName42 = "3_back_1_shadowIn_bra";
		}
		else
		{
			slotName3 = "3_back_1_shadowIn_bra";
			attachmentName42 = null;
		}
		Skeleton skeleton83 = CurrentSkeleton.Skeleton;
		Slot slot42 = skeleton83.FindSlot(slotName3);
		if (slot42 != null)
		{
			Skeleton skeleton84 = CurrentSkeleton.Skeleton;
			skeleton84.SetAttachment(slotName3, attachmentName42);
		}
		string attachmentName43 = "3_back_1_shadowIn_bra";
		if (!massageState.arinBraOn)
		{
			attachmentName43 = null;
		}
		Skeleton skeleton85 = CurrentSkeleton.Skeleton;
		Slot slot43 = skeleton85.FindSlot("3_back_1_shadowIn_bra2");
		if (slot43 != null)
		{
			Skeleton skeleton86 = CurrentSkeleton.Skeleton;
			skeleton86.SetAttachment("3_back_1_shadowIn_bra2", attachmentName43);
		}
		string attachmentName44 = "3_back_1_shadowPush";
		if (!massageState.arinBraOn)
		{
			attachmentName44 = null;
		}
		Skeleton skeleton87 = CurrentSkeleton.Skeleton;
		Slot slot44 = skeleton87.FindSlot("3_back_1_shadowPush_bra");
		if (slot44 != null)
		{
			Skeleton skeleton88 = CurrentSkeleton.Skeleton;
			skeleton88.SetAttachment("3_back_1_shadowPush_bra", attachmentName44);
		}
		string attachmentName45 = "3_back_1_shadowPush";
		if (!massageState.arinBraOn)
		{
			attachmentName45 = null;
		}
		Skeleton skeleton89 = CurrentSkeleton.Skeleton;
		Slot slot45 = skeleton89.FindSlot("3_back_1_shadowPush_bra2");
		if (slot45 != null)
		{
			Skeleton skeleton90 = CurrentSkeleton.Skeleton;
			skeleton90.SetAttachment("3_back_1_shadowPush_bra2", attachmentName45);
		}
		string slotName4;
		string attachmentName46;
		if (~(massageState2.arinPantyOn ? 1u : 0u) == 0)
		{
			slotName4 = "3_waist_1_shadow_panty";
			attachmentName46 = "3_waist_1_shadow_panty";
		}
		else
		{
			slotName4 = "3_waist_1_shadow_panty";
			attachmentName46 = null;
		}
		Skeleton skeleton91 = CurrentSkeleton.Skeleton;
		Slot slot46 = skeleton91.FindSlot(slotName4);
		if (slot46 != null)
		{
			Skeleton skeleton92 = CurrentSkeleton.Skeleton;
			skeleton92.SetAttachment(slotName4, attachmentName46);
		}
		string attachmentName47 = "3_waist_1_shadow_panty";
		if (!massageState2.arinPantyOn)
		{
			attachmentName47 = null;
		}
		Skeleton skeleton93 = CurrentSkeleton.Skeleton;
		Slot slot47 = skeleton93.FindSlot("3_waist_1_shadow_panty2");
		if (slot47 != null)
		{
			Skeleton skeleton94 = CurrentSkeleton.Skeleton;
			skeleton94.SetAttachment("3_waist_1_shadow_panty2", attachmentName47);
		}
		string slotName5;
		string attachmentName48;
		if (~(massageState2.arinPantyOn ? 1u : 0u) == 0)
		{
			slotName5 = "3_butt_2_shadow_panty";
			attachmentName48 = "3_butt_2_shadow_panty";
		}
		else
		{
			slotName5 = "3_butt_2_shadow_panty";
			attachmentName48 = null;
		}
		Skeleton skeleton95 = CurrentSkeleton.Skeleton;
		Slot slot48 = skeleton95.FindSlot(slotName5);
		if (slot48 != null)
		{
			Skeleton skeleton96 = CurrentSkeleton.Skeleton;
			skeleton96.SetAttachment(slotName5, attachmentName48);
		}
		string attachmentName49 = "3_butt_2_shadow_panty";
		if (!massageState2.arinPantyOn)
		{
			attachmentName49 = null;
		}
		Skeleton skeleton97 = CurrentSkeleton.Skeleton;
		Slot slot49 = skeleton97.FindSlot("3_butt_2_shadow_panty2");
		if (slot49 != null)
		{
			Skeleton skeleton98 = CurrentSkeleton.Skeleton;
			skeleton98.SetAttachment("3_butt_2_shadow_panty2", attachmentName49);
		}
		string attachmentName50 = "3_butt_3_shadow";
		if (!massageState2.arinPantyOn)
		{
			attachmentName50 = null;
		}
		Skeleton skeleton99 = CurrentSkeleton.Skeleton;
		Slot slot50 = skeleton99.FindSlot("3_butt_3_shadow_panty");
		if (slot50 != null)
		{
			Skeleton skeleton100 = CurrentSkeleton.Skeleton;
			skeleton100.SetAttachment("3_butt_3_shadow_panty", attachmentName50);
		}
		string attachmentName51 = "3_butt_3_shadow";
		if (!massageState2.arinPantyOn)
		{
			attachmentName51 = null;
		}
		Skeleton skeleton101 = CurrentSkeleton.Skeleton;
		Slot slot51 = skeleton101.FindSlot("3_butt_3_shadow_panty2");
		if (slot51 != null)
		{
			Skeleton skeleton102 = CurrentSkeleton.Skeleton;
			skeleton102.SetAttachment("3_butt_3_shadow_panty2", attachmentName51);
		}
		string attachmentName52 = "3_butt_3_shadow";
		if (!massageState2.arinPantyOn)
		{
			attachmentName52 = null;
		}
		Skeleton skeleton103 = CurrentSkeleton.Skeleton;
		Slot slot52 = skeleton103.FindSlot("3_butt_3_shadow_panty3");
		if (slot52 != null)
		{
			Skeleton skeleton104 = CurrentSkeleton.Skeleton;
			skeleton104.SetAttachment("3_butt_3_shadow_panty3", attachmentName52);
		}
		string attachmentName53 = "3_butt_3_shadow";
		if (!massageState2.arinPantyOn)
		{
			attachmentName53 = null;
		}
		Skeleton skeleton105 = CurrentSkeleton.Skeleton;
		Slot slot53 = skeleton105.FindSlot("3_butt_3_shadow_panty4");
		if (slot53 != null)
		{
			Skeleton skeleton106 = CurrentSkeleton.Skeleton;
			skeleton106.SetAttachment("3_butt_3_shadow_panty4", attachmentName53);
		}
		string slotName6;
		string attachmentName54;
		if (~(massageState2.arinPantyOn ? 1u : 0u) == 0)
		{
			slotName6 = "3_leg_5_shadow_panty";
			attachmentName54 = "3_leg_5_shadow_panty";
		}
		else
		{
			slotName6 = "3_leg_5_shadow_panty";
			attachmentName54 = null;
		}
		Skeleton skeleton107 = CurrentSkeleton.Skeleton;
		Slot slot54 = skeleton107.FindSlot(slotName6);
		if (slot54 != null)
		{
			Skeleton skeleton108 = CurrentSkeleton.Skeleton;
			skeleton108.SetAttachment(slotName6, attachmentName54);
		}
		bool flag19 = (byte)(~(massageState2.arinPantyOn ? 1u : 0u)) != 0;
		string attachmentName55 = null;
		if (!flag19)
		{
			attachmentName55 = "3_leg_5_shadow_panty";
		}
		Skeleton skeleton109 = CurrentSkeleton.Skeleton;
		Slot slot55 = skeleton109.FindSlot("3_leg_5_shadow_panty2");
		if (slot55 != null)
		{
			Skeleton skeleton110 = CurrentSkeleton.Skeleton;
			skeleton110.SetAttachment("3_leg_5_shadow_panty2", attachmentName55);
		}
	}

	private int WetLevelForArousal(float arousal)
	{
		//IL_00cb: Expected I4, but got Obj
		DataManager instance = DataManager.instance;
		if ((object)DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				if (nowPlayer.smChoice <= 0)
				{
					bool flag = arousal < pussyWetEarlyLevel1Threshold;
					return (!flag) ? 1 : 0;
				}
				if (arousal < pussyWetMidLevel2Threshold)
				{
					bool flag2 = arousal < pussyWetMidLevel1Threshold;
					return (!flag2) ? 1 : 0;
				}
				return 2;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
	}

	public void ApplyArousalBody()
	{
		//IL_0171: Expected Obj, but got I4
		//IL_022d: Expected Obj, but got I4
		//IL_02ee: Expected Obj, but got I4
		//IL_03d2: Expected Obj, but got I4
		if (CurrentSkeleton != null)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			MassageStateManager massageStateManager2 = MassageStateManager.Instance;
			MassageState massageState2 = massageStateManager2.State;
			MassageStateManager massageStateManager3 = MassageStateManager.Instance;
			MassageState massageState3 = massageStateManager3.State;
			bool flag;
			if (!massageState2.arinBraOn)
			{
				flag = false;
			}
			else
			{
				bool flag2 = massageState.arousal < nippleUpThreshold;
				flag = !flag2;
			}
			int num;
			if (massageState3.arinPantyOn)
			{
				int pussyWetLevel = PussyWetLevel;
				num = pussyWetLevel;
			}
			else
			{
				num = 0;
			}
			string slotName;
			string attachmentName;
			if (flag)
			{
				slotName = "nippleL";
				attachmentName = "nippleL_up";
			}
			else
			{
				slotName = "nippleL";
				attachmentName = "nippleL";
			}
			Skeleton skeleton = CurrentSkeleton.Skeleton;
			Slot slot = skeleton.FindSlot(slotName);
			if (slot != null)
			{
				Skeleton skeleton2 = CurrentSkeleton.Skeleton;
				skeleton2.SetAttachment(slotName, attachmentName);
				object obj = 0;
			}
			string slotName2;
			string attachmentName2;
			if (flag)
			{
				slotName2 = "nippleR";
				attachmentName2 = "nippleR_up";
			}
			else
			{
				slotName2 = "nippleR";
				attachmentName2 = "nippleR";
			}
			Skeleton skeleton3 = CurrentSkeleton.Skeleton;
			Slot slot2 = skeleton3.FindSlot(slotName2);
			if (slot2 != null)
			{
				Skeleton skeleton4 = CurrentSkeleton.Skeleton;
				skeleton4.SetAttachment(slotName2, attachmentName2);
				object obj = 0;
			}
			string slotName3;
			string text;
			if (flag)
			{
				slotName3 = "nipple";
				text = "nipple_up";
			}
			else
			{
				slotName3 = "nipple";
				text = "nipple";
			}
			Skeleton skeleton5 = CurrentSkeleton.Skeleton;
			Slot slot3 = skeleton5.FindSlot(slotName3);
			bool flag3 = slot3 == null;
			string text2 = null;
			if (!flag3)
			{
				Skeleton skeleton6 = CurrentSkeleton.Skeleton;
				skeleton6.SetAttachment(slotName3, text);
				object obj = 0;
				text2 = text;
			}
			string text3;
			if (num == 0)
			{
				text3 = null;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				string text4 = $"pussyWet_{arg}";
				int num2 = num;
				text3 = text4;
			}
			Skeleton skeleton7 = CurrentSkeleton.Skeleton;
			Slot slot4 = skeleton7.FindSlot("pussyWet");
			bool flag4 = slot4 == null;
			string text5 = null;
			if (!flag4)
			{
				Skeleton skeleton8 = CurrentSkeleton.Skeleton;
				skeleton8.SetAttachment("pussyWet", text3);
				object obj = 0;
				text5 = text3;
			}
			bool flag5 = num == 0;
			string attachmentName3 = null;
			if (!flag5)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg2 = default;
				string text6 = $"panty_wet_{arg2}";
				attachmentName3 = text6;
			}
			Skeleton skeleton9 = CurrentSkeleton.Skeleton;
			Slot slot5 = skeleton9.FindSlot("panty_wet");
			if (slot5 != null)
			{
				Skeleton skeleton10 = CurrentSkeleton.Skeleton;
				skeleton10.SetAttachment("panty_wet", attachmentName3);
			}
		}
	}

	private static void SetAttachmentIfSlotExists(SkeletonGraphic skeletonGraphic, string slotName, bool on)
	{
		Skeleton skeleton = skeletonGraphic.Skeleton;
		Slot slot = skeleton.FindSlot(slotName);
		if (slot != null)
		{
			Skeleton skeleton2 = skeletonGraphic.Skeleton;
			string attachmentName = slotName;
			if (!on)
			{
				attachmentName = null;
			}
			skeleton2.SetAttachment(slotName, attachmentName);
		}
	}

	private static void SetAttachmentIfSlotExists(SkeletonGraphic skeletonGraphic, string slotName, string attachmentName)
	{
		Skeleton skeleton = skeletonGraphic.Skeleton;
		Slot slot = skeleton.FindSlot(slotName);
		if (slot != null)
		{
			Skeleton skeleton2 = skeletonGraphic.Skeleton;
			skeleton2.SetAttachment(slotName, attachmentName);
		}
	}

	public BodyPoseController()
	{
		List<float> list = new List<float>();
		faceStops = list;
	}
}
