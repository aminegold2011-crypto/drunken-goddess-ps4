using System;
using UnityEngine;
using UnityEngine.UI;

public class SMPointsBox : MonoBehaviour
{
	[SerializeField]
	private Color backgroundColor;

	[SerializeField]
	private float cornerRadius = 12f;

	[SerializeField]
	private int fontSize = 30;

	[SerializeField]
	private Color textColor;

	[Tooltip("Text alignment inside the box")]
	[SerializeField]
	private TextAnchor alignment;

	[SerializeField]
	private float textPadding;

	private Text text;

	public int points;

	private void Awake()
	{
		Image image = base.gameObject.GetComponent<Image>();
		if (image == null)
		{
			image = base.gameObject.AddComponent<Image>();
		}
		RoundedSprite.Apply(image, cornerRadius);
		image.color = backgroundColor;
		image.raycastTarget = false;

		GameObject gameObject = new GameObject("Points", typeof(RectTransform), typeof(Text));
		gameObject.transform.SetParent(base.transform, false);
		RectTransform rectTransform = (RectTransform)gameObject.transform;
		rectTransform.anchorMin = Vector2.zero;
		rectTransform.anchorMax = Vector2.one;
		rectTransform.offsetMin = new Vector2(textPadding, textPadding);
		rectTransform.offsetMax = new Vector2(0f - textPadding, 0f - textPadding);

		text = gameObject.GetComponent<Text>();
		text.fontSize = fontSize;
		text.color = textColor;
		text.alignment = alignment;
		text.horizontalOverflow = HorizontalWrapMode.Overflow;
		text.verticalOverflow = VerticalWrapMode.Overflow;
		text.raycastTarget = false;

		LanguageManager.OnLanguageChanged += Refresh;
		Refresh();
	}

	private void OnDestroy()
	{
		LanguageManager.OnLanguageChanged -= Refresh;
	}

	public void SetPoints(int value)
	{
		points = value;
		Refresh();
	}

	public void Refresh()
	{
		if (text != null)
		{
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				text.font = currentFont;
			}
			text.text = $"{points} pt";
		}
	}
}
