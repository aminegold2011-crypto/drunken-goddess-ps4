using Spine;
using Spine.Unity;
using UnityEngine;

[RequireComponent(typeof(SkeletonGraphic))]
public class SpineClipRaycastFilter : MonoBehaviour, ICanvasRaycastFilter
{
	[SerializeField]
	private string clipSlotName;

	private SkeletonGraphic skeletonGraphic;

	private float[] worldVertices;

	private void Awake()
	{
		SkeletonGraphic component = GetComponent<SkeletonGraphic>();
		skeletonGraphic = component;
	}

	public bool IsRaycastLocationValid(Vector2 screenPoint, Camera eventCamera)
	{
		Skeleton skeleton = skeletonGraphic.Skeleton;
		if (skeleton == null)
		{
			return true;
		}
		Slot slot = skeleton.FindSlot(clipSlotName);
		if (slot == null)
		{
			return true;
		}
		Attachment attachment = slot.Attachment;
		if (!(attachment is ClippingAttachment clipping))
		{
			return true;
		}
		RectTransform rectTransform = skeletonGraphic.rectTransform;
		if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(rectTransform, screenPoint, eventCamera, out var localPoint))
		{
			return false;
		}
		Vector2 meshOffset = skeletonGraphic.MeshOffset;
		float meshScale = skeletonGraphic.MeshScale;
		Vector2 p = new Vector2((localPoint.x - meshOffset.x) / meshScale, (localPoint.y - meshOffset.y) / meshScale);
		int worldVerticesLength = clipping.WorldVerticesLength;
		if (worldVertices == null || worldVertices.Length < worldVerticesLength)
		{
			worldVertices = new float[worldVerticesLength];
		}
		clipping.ComputeWorldVertices(slot, worldVertices);
		return ContainsPoint(worldVertices, worldVerticesLength, p);
	}

	private static bool ContainsPoint(float[] vertices, int length, Vector2 p)
	{
		if (length <= 0)
		{
			return false;
		}
		bool inside = false;
		int prev = length - 2;
		for (int i = 0; i < length; i += 2)
		{
			float yPrev = vertices[prev + 1];
			float yCur = vertices[i + 1];
			bool abovePrev = yPrev > p.y;
			bool aboveCur = yCur > p.y;
			if (abovePrev != aboveCur)
			{
				float xPrev = vertices[prev];
				float xCur = vertices[i];
				float xIntersect = (xPrev - xCur) * (p.y - yCur) / (yPrev - yCur) + xCur;
				if (xIntersect > p.x)
				{
					inside = !inside;
				}
			}
			prev = i;
		}
		return inside;
	}

	public SpineClipRaycastFilter()
	{
		clipSlotName = "Cut_Cliping";
	}
}
