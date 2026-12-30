using System;
using Spine;
using Spine.Unity;
using UnityEngine;
using AnimationState = Spine.AnimationState;

public class MSGInfoController : MonoBehaviour
{
	public enum Direction
	{
		Above = 0,
		Left = 1,
		Right = 2
	}

	[Header("MSGInfo Object")]
	[SerializeField]
	private GameObject msgInfoRoot;

	[SerializeField]
	private RectTransform msgInfoTransform;

	[SerializeField]
	private Vector2 fixedPosition = (Vector2)1135706112;

	[Header("Pose Info Spine")]
	[SerializeField]
	private SkeletonGraphic info1;

	[SerializeField]
	private SkeletonGraphic info2_1;

	[SerializeField]
	private SkeletonGraphic info2_1Head;

	[SerializeField]
	private SkeletonGraphic info2_2;

	[SerializeField]
	private SkeletonGraphic info3;

	[SerializeField]
	private LocalizedText infoText;

	[SerializeField]
	private BodyPoseController bodyPoseController;

	public static MSGInfoController Instance { get; private set; }

	private void Awake()
	{
		Instance = this;
		if (msgInfoRoot != null)
		{
			msgInfoRoot.SetActive(value: false);
		}
	}

	public void Show(string actionKey, Direction direction)
	{
		//IL_00cb: Expected Obj, but got I4
		//IL_00e2: Unknown result type (might be due to invalid IL or missing references)
		//IL_00e7: Expected Obj, but got Unknown
		if (!(msgInfoRoot != null))
		{
			return;
		}
		msgInfoRoot.SetActive(value: true);
		if (msgInfoTransform != null)
		{
			Vector2 anchoredPosition = default;
			msgInfoTransform.anchoredPosition = anchoredPosition;
		}
		if (!(this.bodyPoseController != null))
		{
			goto IL_017c;
		}
		BodyPoseController bodyPoseController = this.bodyPoseController;
		bool flag = (object)this.bodyPoseController == null;
		object obj = bodyPoseController.CurrentPoseKind - 1;
		SkeletonGraphic skeletonGraphic;
		if (flag)
		{
			skeletonGraphic = ((!actionKey.StartsWith("head_")) ? info2_1 : info2_1Head);
		}
		else
		{
			object obj2 = obj - 1;
			if (!flag)
			{
				if ((nint)obj2 != 1)
				{
					goto IL_017c;
				}
				skeletonGraphic = info3;
			}
			else
			{
				skeletonGraphic = info2_2;
			}
		}
		goto IL_02b5;
		IL_02b5:
		SetActiveInfo(skeletonGraphic);
		if (skeletonGraphic != null)
		{
			Skeleton skeleton = skeletonGraphic.Skeleton;
			skeleton.SetToSetupPose();
			AnimationState animationState = skeletonGraphic.AnimationState;
			string animationName = "info/" + actionKey;
			TrackEntry trackEntry = animationState.SetAnimation(0, animationName, loop: true);
			skeletonGraphic.Update(0f);
			skeletonGraphic.UpdateMesh();
		}
		if (infoText != null)
		{
			LocalizedText localizedText = infoText;
			string textKey = "action_" + actionKey;
			localizedText.textKey = textKey;
			localizedText.suffix = "";
			localizedText.UpdateText();
		}
		return;
		IL_017c:
		skeletonGraphic = info1;
		goto IL_02b5;
	}

	public void Hide()
	{
		if (msgInfoRoot != null)
		{
			msgInfoRoot.SetActive(value: false);
		}
	}

	private SkeletonGraphic GetInfoFor(string actionKey)
	{
		//IL_005f: Expected Obj, but got I4
		//IL_0076: Unknown result type (might be due to invalid IL or missing references)
		//IL_007b: Expected Obj, but got Unknown
		if (!(this.bodyPoseController != null))
		{
			goto IL_010d;
		}
		BodyPoseController bodyPoseController = this.bodyPoseController;
		bool flag = (object)this.bodyPoseController == null;
		if (!flag)
		{
			object obj = bodyPoseController.CurrentPoseKind - 1;
			if (!flag)
			{
				object obj2 = obj - 1;
				if (!flag)
				{
					if ((nint)obj2 == 1)
					{
						return info3;
					}
					goto IL_010d;
				}
				return info2_2;
			}
			if (actionKey != null)
			{
				if (actionKey.StartsWith("head_"))
				{
					return info2_1Head;
				}
				return info2_1;
			}
		}
		return (SkeletonGraphic)(object)new NullReferenceException();
		IL_010d:
		return info1;
	}

	private void SetActiveInfo(SkeletonGraphic target)
	{
		if (info1 != null)
		{
			GameObject gameObject = info1.gameObject;
			bool active = info1 == target;
			gameObject.SetActive(active);
		}
		if (info2_1 != null)
		{
			GameObject gameObject2 = info2_1.gameObject;
			bool active2 = info2_1 == target;
			gameObject2.SetActive(active2);
		}
		if (info2_1Head != null)
		{
			GameObject gameObject3 = info2_1Head.gameObject;
			bool active3 = info2_1Head == target;
			gameObject3.SetActive(active3);
		}
		if (info2_2 != null)
		{
			GameObject gameObject4 = info2_2.gameObject;
			bool active4 = info2_2 == target;
			gameObject4.SetActive(active4);
		}
		if (info3 != null)
		{
			GameObject gameObject5 = info3.gameObject;
			bool active5 = info3 == target;
			gameObject5.SetActive(active5);
		}
	}

	public MSGInfoController()
	{
		//IL_000b: Expected VT, but got I4
		_ = 3272146944L;
	}
}
