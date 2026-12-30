using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	[RequireComponent(typeof(CanvasRenderer))]
	public class MapHitArea : Graphic, ICanvasRaycastFilter
	{
		public Vector2[] points;

		protected override void OnPopulateMesh(VertexHelper vh)
		{
			vh.Clear();
		}

		public bool IsRaycastLocationValid(Vector2 screenPoint, Camera eventCamera)
		{
			if (points == null || points.Length < 3)
			{
				return true;
			}
			if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(rectTransform, screenPoint, eventCamera, out var localPoint))
			{
				return false;
			}
			bool inside = false;
			int num = points.Length;
			for (int i = 0, j = num - 1; i < num; j = i++)
			{
				if ((points[j].y > localPoint.y) != (points[i].y > localPoint.y) &&
					localPoint.x < (points[j].x - points[i].x) * (localPoint.y - points[i].y) / (points[j].y - points[i].y) + points[i].x)
				{
					inside = !inside;
				}
			}
			return inside;
		}
	}
}
