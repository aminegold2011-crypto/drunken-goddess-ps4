using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public static class LockerUiFx
	{
		public static void AddHover(Button button, float scale = 1.08f)
		{
			if (button == null)
			{
				return;
			}
			ButtonHoverScale component = button.GetComponent<ButtonHoverScale>();
			if (component != null)
			{
				return;
			}
			RectTransform rectTransform = button.transform as RectTransform;
			if (rectTransform == null)
			{
				return;
			}
			Vector2 pivot = rectTransform.pivot;
			float num = pivot.x - 0.5f;
			float num2 = pivot.y - 0.5f;
			float num3 = num * num + num2 * num2;
			if (num3 >= 1E-10f)
			{
				float num4 = (0.5f - rectTransform.pivot.y) * rectTransform.rect.height;
				float num5 = rectTransform.localScale.y * num4;
				rectTransform.pivot = new Vector2(0.5f, 0.5f);
				Vector2 anchoredPosition = rectTransform.anchoredPosition;
				anchoredPosition.y += num5;
				rectTransform.anchoredPosition = anchoredPosition;
			}
			GameObject gameObject = button.gameObject;
			if (!(gameObject != null))
			{
				return;
			}
			ButtonHoverScale buttonHoverScale = gameObject.AddComponent<ButtonHoverScale>();
			if (!(buttonHoverScale != null))
			{
				return;
			}
			buttonHoverScale.SetSelectable(button);
			buttonHoverScale.SetHoverScale(scale);
		}
	}
}
