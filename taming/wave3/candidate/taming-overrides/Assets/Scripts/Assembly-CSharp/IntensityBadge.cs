using UnityEngine;
using UnityEngine.UI;

public static class IntensityBadge
{
	private static readonly Color Mild = new Color(0.55f, 0.80f, 0.95f, 1f);

	private static readonly Color Edge = new Color(1f, 0.72f, 0.30f, 1f);

	private static readonly Color Hot = new Color(1f, 0.32f, 0.38f, 1f);

	public static Color ColorFor(int level)
	{
		if (level <= 3)
		{
			return Mild;
		}
		if (level >= 7)
		{
			return Hot;
		}
		float t = Mathf.Clamp01((float)(level - 4) / 3f);
		return Color.Lerp(Edge, Hot, t);
	}

	public static RectTransform Create(Transform parent, float size, Font font)
	{
		GameObject badgeObject = new GameObject("IntensityBadge", typeof(RectTransform), typeof(Image));
		RectTransform badgeRect = (RectTransform)badgeObject.transform;
		badgeRect.SetParent(parent, worldPositionStays: false);
		badgeRect.sizeDelta = new Vector2(size, size);
		Image background = badgeObject.GetComponent<Image>();
		RoundedSprite.Apply(background, size * 0.5f);
		background.raycastTarget = false;

		GameObject numberObject = new GameObject("Number", typeof(RectTransform), typeof(Text), typeof(Outline));
		RectTransform numberRect = (RectTransform)numberObject.transform;
		numberRect.SetParent(badgeRect, worldPositionStays: false);
		numberRect.anchorMin = Vector2.zero;
		numberRect.anchorMax = Vector2.one;
		numberRect.offsetMin = Vector2.zero;
		numberRect.offsetMax = Vector2.zero;

		Text numberText = numberObject.GetComponent<Text>();
		Font resolvedFont = font;
		if (resolvedFont == null)
		{
			resolvedFont = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
		}
		numberText.font = resolvedFont;
		numberText.fontSize = Mathf.RoundToInt(size * 0.66f);
		numberText.fontStyle = FontStyle.Bold;
		numberText.alignment = TextAnchor.MiddleCenter;
		numberText.horizontalOverflow = HorizontalWrapMode.Overflow;
		numberText.verticalOverflow = VerticalWrapMode.Overflow;
		numberText.color = Color.white;
		numberText.raycastTarget = false;

		Outline outline = numberObject.GetComponent<Outline>();
		outline.effectColor = new Color(0f, 0f, 0f, 0.85f);
		outline.effectDistance = new Vector2(1f, -1f);

		badgeObject.SetActive(value: false);
		return badgeRect;
	}

	public static void Set(RectTransform badge, int level)
	{
		if (!(badge != null))
		{
			return;
		}
		badge.gameObject.SetActive(level > 0);
		if (level <= 0)
		{
			return;
		}
		Image background = badge.GetComponent<Image>();
		if (background != null)
		{
			background.color = ColorFor(level);
		}
		Text numberText = badge.GetComponentInChildren<Text>(includeInactive: true);
		if (numberText != null)
		{
			numberText.text = level.ToString();
		}
	}
}
