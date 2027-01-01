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
	private TextAnchor alignment = TextAnchor.MiddleRight;

	[SerializeField]
	private float textPadding = 20f;

	private Text text;

	public int points;

	private void Awake()
	{
		GameObject gameObject = base.gameObject;
		Image image = gameObject.GetComponent<Image>();
		if (image == null)
		{
			image = base.gameObject.AddComponent<Image>();
		}
		RoundedSprite.Apply(image, cornerRadius, false);
		image.color = backgroundColor;
		image.raycastTarget = false;
		GameObject gameObject2 = new GameObject("Points", typeof(RectTransform), typeof(Text));
		Transform transform = gameObject2.transform;
		RectTransform rectTransform = transform as RectTransform;
		if ((object)rectTransform == null)
		{
			throw new NullReferenceException();
		}
		rectTransform.SetParent(base.transform, false);
		rectTransform.anchorMin = Vector2.zero;
		rectTransform.anchorMax = Vector2.zero;
		rectTransform.offsetMin = Vector2.zero;
		rectTransform.offsetMax = Vector2.zero;
		text = gameObject2.GetComponent<Text>();
		if (text == null)
		{
			throw new NullReferenceException();
		}
		text.fontSize = fontSize;
		text.color = textColor;
		text.alignment = alignment;
		text.horizontalOverflow = HorizontalWrapMode.Overflow;
		text.verticalOverflow = VerticalWrapMode.Overflow;
		text.raycastTarget = false;
		LanguageManager.OnLanguageChanged += Refresh;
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
			text.text = string.Format("{0} pt", points);
		}
	}
}
