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
	private Vector2 fixedPosition = new Vector2(355f, -137f);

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
			msgInfoRoot.SetActive(false);
		}
	}

	public void Show(string actionKey, Direction direction)
	{
		if (!(msgInfoRoot != null))
		{
			return;
		}
		msgInfoRoot.SetActive(true);
		if (msgInfoTransform != null)
		{
			msgInfoTransform.anchoredPosition = fixedPosition;
		}
		SkeletonGraphic skeletonGraphic = GetInfoFor(actionKey);
		SetActiveInfo(skeletonGraphic);
		if (skeletonGraphic != null)
		{
			Skeleton skeleton = skeletonGraphic.Skeleton;
			skeleton.SetToSetupPose();
			AnimationState animationState = skeletonGraphic.AnimationState;
			string animationName = "info/" + actionKey;
			animationState.SetAnimation(0, animationName, true);
			skeletonGraphic.Update(0f);
			skeletonGraphic.UpdateMesh();
		}
		if (infoText != null)
		{
			infoText.SetKey("action_" + actionKey, "");
		}
	}

	public void Hide()
	{
		if (msgInfoRoot != null)
		{
			msgInfoRoot.SetActive(false);
		}
	}

	private SkeletonGraphic GetInfoFor(string actionKey)
	{
		if (bodyPoseController != null)
		{
			switch (bodyPoseController.CurrentPoseKind)
			{
			case BodyPoseController.PoseKind.Pose2_1:
				if (actionKey.StartsWith("head_"))
				{
					return info2_1Head;
				}
				return info2_1;
			case BodyPoseController.PoseKind.Pose2_2:
				return info2_2;
			case BodyPoseController.PoseKind.Pose3:
				return info3;
			}
		}
		return info1;
	}

	private void SetActiveInfo(SkeletonGraphic target)
	{
		if (info1 != null)
		{
			info1.gameObject.SetActive(info1 == target);
		}
		if (info2_1 != null)
		{
			info2_1.gameObject.SetActive(info2_1 == target);
		}
		if (info2_1Head != null)
		{
			info2_1Head.gameObject.SetActive(info2_1Head == target);
		}
		if (info2_2 != null)
		{
			info2_2.gameObject.SetActive(info2_2 == target);
		}
		if (info3 != null)
		{
			info3.gameObject.SetActive(info3 == target);
		}
	}
}
