using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace Lobby.DateSkip;

/// <summary>
/// Side column of the DateSkip screen: thought memo, status card (affection + visit countdown)
/// and the action buttons (skip / save / work).
/// Reconstructed from the lifted IL of the shipping Assembly-CSharp.dll. Where the lifted IL
/// lost an operand (colours, layout vectors, some literals) the value is reconstructed and
/// marked with a HYPOTHESIS comment.
/// </summary>
public class DateSkipSidePanel : MonoBehaviour
{
	public struct Style
	{
		public Font font;

		public Color cardColor;

		public Color lineColor;

		public Color bandColor;

		public Color bandTextColor;

		public Color textColor;

		public Color lossColor;

		public Color highlightColor;

		public Color buttonColor;

		public float calendarRightEdge;

		public float verticalOffset;
	}

	private const float ColumnWidth = 540f;

	private const float ColumnGap = 70f;

	private const float ButtonHeight = 92f;

	// HYPOTHESIS (lifted IL lost the layout vectors): card / row / spacing metrics used below.
	private const float MemoHeight = 300f;

	private const float StatusHeight = 148f;

	private const float RowHeight = 64f;

	private const float ButtonSpacing = 16f;

	private const float CardInset = 28f;

	// HYPOTHESIS (lifted IL lost the static colour operand): shared card shadow colour,
	// matches CalendarGridUI.CardShadowColor from the same screen.
	private static readonly Color CardShadowColor = new Color(0f, 0f, 0f, 0.35f);

	// HYPOTHESIS (lifted IL lost the shadow offset vector).
	private static readonly Vector2 CardShadowDistance = new Vector2(4f, -4f);

	// HYPOTHESIS (lifted IL lost the three ColorBlock operands passed to AddButton).
	private static readonly Color DefaultNormalColor = Color.white;

	private static readonly Color DefaultHighlightedColor = new Color(0.96f, 0.96f, 0.96f, 1f);

	private static readonly Color DefaultPressedColor = new Color(0.78f, 0.78f, 0.78f, 1f);

	// Internal (rather than private) so DateSkipController can build the panel with the same
	// members it assigned in the shipped build (style, CreateRect, BuildMemo, BuildStatus,
	// BuildButtons, HandleLanguageChanged, skipButton, saveButton, workButton).
	internal Style style;

	private Text thoughtText;

	private Text affectionValue;

	private Text countdownValue;

	internal Button skipButton;

	internal Button saveButton;

	internal Button workButton;

	private Text saveLabel;

	private Coroutine thoughtRoutine;

	private Coroutine saveLabelRoutine;

	private bool showingSaved;

	private int daysLeft;

	private string thoughtKey;

	private readonly List<KeyValuePair<Text, Func<string>>> localized = new List<KeyValuePair<Text, Func<string>>>();

	public Action OnSkip;

	public Action OnSave;

	public Action OnWork;

	public void Init(RectTransform parent, Style panelStyle)
	{
		style = panelStyle;
		// HYPOTHESIS (column position vector lost): place the side column ColumnGap to the right of
		// the calendar's right edge (style.calendarRightEdge) and offset it by style.verticalOffset.
		float columnX = panelStyle.calendarRightEdge + ColumnGap + ColumnWidth * 0.5f;
		RectTransform column = CreateRect(parent, "SideColumn", new Vector2(columnX, panelStyle.verticalOffset), new Vector2(ColumnWidth, 0f));
		BuildMemo(column, 230f);
		BuildStatus(column, -40f);
		BuildButtons(column, -150f);
		SetArrived(arrived: false);
		if (Application.isPlaying)
		{
			LanguageManager.OnLanguageChanged += HandleLanguageChanged;
		}
	}

	private void OnDestroy()
	{
		LanguageManager.OnLanguageChanged -= HandleLanguageChanged;
	}

	private void Localize(Text text, Func<string> get)
	{
		localized.Add(new KeyValuePair<Text, Func<string>>(text, get));
		text.text = get();
	}

	internal void HandleLanguageChanged()
	{
		Font currentFont = LanguageManager.GetCurrentFont();
		if (currentFont != null)
		{
			Text[] texts = GetComponentsInChildren<Text>(true);
			for (int i = 0; i < texts.Length; i++)
			{
				texts[i].font = currentFont;
			}
		}
		foreach (KeyValuePair<Text, Func<string>> pair in localized)
		{
			pair.Key.text = pair.Value();
		}
	}

	internal void BuildMemo(RectTransform column, float y)
	{
		// HYPOTHESIS (lifted IL lost the card size/position vectors): centre a MemoHeight card at
		// y inside the column and place its children by edge-relative offsets.
		RectTransform memo = CreateRect(column, "Memo", new Vector2(0f, y), new Vector2(ColumnWidth, MemoHeight));
		// Confirmed from the lifted IL: z rotation 1.5 degrees (0.02617994 rad).
		memo.localRotation = Quaternion.Euler(0f, 0f, 1.5f);
		AddRounded(memo, style.cardColor, 14f);
		Shadow shadow = memo.gameObject.AddComponent<Shadow>();
		shadow.effectColor = CardShadowColor;
		shadow.effectDistance = CardShadowDistance;

		// HYPOTHESIS (tape rect position/size lost; rotation -5 degrees = -0.08726646 rad is confirmed by IL).
		RectTransform tape = CreateRect(memo, "Tape", new Vector2(0f, MemoHeight * 0.5f - 16f), new Vector2(160f, 32f));
		tape.localRotation = Quaternion.Euler(0f, 0f, -5f);
		AddRounded(tape, style.bandColor, 4f);

		// HYPOTHESIS (title colour / alignment lost): heading colour is style.bandTextColor.
		Text title = CreateText(memo, "Title", 26, style.bandTextColor, TextAnchor.MiddleCenter);
		title.fontStyle = FontStyle.Bold;
		Localize(title, () => LanguageManager.GetText("dateskip_thought_title"));
		// HYPOTHESIS (title anchors/offsets lost): top-stretched strip below the tape.
		Place(title.rectTransform, new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(24f, -96f), new Vector2(-24f, -48f));

		RectTransform titleLine = CreateRect(memo, "TitleLine", Vector2.zero, Vector2.zero);
		// HYPOTHESIS (title line anchors/offsets lost): thin divider under the title.
		Place(titleLine, new Vector2(0f, 1f), new Vector2(1f, 1f), new Vector2(40f, -110f), new Vector2(-40f, -108f));
		Image titleLineImage = titleLine.gameObject.AddComponent<Image>();
		titleLineImage.color = style.lineColor;
		titleLineImage.raycastTarget = false;

		// HYPOTHESIS (thought colour / alignment lost): body text uses style.textColor, upper-left aligned.
		thoughtText = CreateText(memo, "Thought", 34, style.textColor, TextAnchor.UpperLeft);
		// HYPOTHESIS (thought anchors/offsets lost): fill the card below the title divider.
		Place(thoughtText.rectTransform, Vector2.zero, Vector2.one, new Vector2(CardInset, 24f), new Vector2(-CardInset, -116f));
		thoughtText.horizontalOverflow = HorizontalWrapMode.Wrap;
		thoughtText.lineSpacing = 1.25f;
		localized.Add(new KeyValuePair<Text, Func<string>>(thoughtText, () => (thoughtKey != null) ? LanguageManager.GetText(thoughtKey) : ""));
	}

	internal void BuildStatus(RectTransform column, float y)
	{
		// HYPOTHESIS (status card size/position vector lost): centre a StatusHeight card at y.
		RectTransform status = CreateRect(column, "Status", new Vector2(0f, y), new Vector2(ColumnWidth, StatusHeight));
		AddRounded(status, style.cardColor, 14f);

		affectionValue = AddStatusRow(status, 37f, "dateskip_affection");
		affectionValue.supportRichText = true;

		// HYPOTHESIS (divider size lost): 2px horizontal line between the two status rows.
		RectTransform divider = CreateRect(status, "Divider", Vector2.zero, new Vector2(ColumnWidth - 56f, 2f));
		Image dividerImage = divider.gameObject.AddComponent<Image>();
		dividerImage.color = style.lineColor;
		dividerImage.raycastTarget = false;

		countdownValue = AddStatusRow(status, -37f, "dateskip_visit_label");
		localized.Add(new KeyValuePair<Text, Func<string>>(countdownValue, CountdownText));
	}

	private Text AddStatusRow(RectTransform card, float y, string labelKey)
	{
		// HYPOTHESIS (row position/size lost): full inner width, RowHeight tall, centred at y.
		RectTransform row = CreateRect(card, "Row", new Vector2(0f, y), new Vector2(ColumnWidth - 2f * CardInset, RowHeight));

		// HYPOTHESIS (label colour / alignment lost): caption on the left half of the row.
		Text label = CreateText(row, "Label", 28, style.textColor, TextAnchor.MiddleLeft);
		Place(label.rectTransform, new Vector2(0f, 0f), new Vector2(0.5f, 1f), new Vector2(16f, 0f), new Vector2(-8f, 0f));
		Localize(label, () => LanguageManager.GetText(labelKey));

		// HYPOTHESIS (value colour / alignment lost): bold value right-aligned in the right half.
		Text value = CreateText(row, "Value", 32, style.textColor, TextAnchor.MiddleRight);
		Place(value.rectTransform, new Vector2(0.5f, 0f), new Vector2(1f, 1f), new Vector2(8f, 0f), new Vector2(-16f, 0f));
		value.fontStyle = FontStyle.Bold;
		return value;
	}

	internal void BuildButtons(RectTransform column, float topY)
	{
		// HYPOTHESIS (button rect position/size/label literals lost): stack ColumnWidth x ButtonHeight
		// buttons downward from topY separated by ButtonSpacing. Label keys "dateskip_skip" and
		// "dateskip_work" and the 34pt caption size are inferred from the sibling captions.
		float firstY = topY - ButtonHeight * 0.5f;
		Vector2 size = new Vector2(ColumnWidth, ButtonHeight);
		skipButton = CreateGhostButton(column, "Btn_Skip", new Vector2(0f, firstY), size, "dateskip_skip", 34, out _);
		saveButton = CreateGhostButton(column, "Btn_Save", new Vector2(0f, firstY - (ButtonHeight + ButtonSpacing)), size, "dateskip_save", 34, out saveLabel);
		Localize(saveLabel, () => LanguageManager.GetText(showingSaved ? "dateskip_saved" : "dateskip_save"));
		workButton = CreatePrimaryButton(column, "Btn_Work", new Vector2(0f, firstY - 2f * (ButtonHeight + ButtonSpacing)), size, "dateskip_work");
		skipButton.onClick.AddListener(() => OnSkip?.Invoke());
		saveButton.onClick.AddListener(() => OnSave?.Invoke());
		workButton.onClick.AddListener(() => OnWork?.Invoke());
	}

	public void SetArrived(bool arrived)
	{
		skipButton.gameObject.SetActive(!arrived);
		workButton.gameObject.SetActive(arrived);
		saveButton.gameObject.SetActive(arrived);
	}

	public void SetInteractable(bool interactable)
	{
		skipButton.interactable = interactable;
		saveButton.interactable = interactable;
		workButton.interactable = interactable;
	}

	public void SetCountdown(int days)
	{
		daysLeft = days;
		string text;
		if (daysLeft > 0)
		{
			text = string.Format(LanguageManager.GetText("dateskip_countdown"), daysLeft);
		}
		else
		{
			text = LanguageManager.GetText("dateskip_arrived");
		}
		countdownValue.text = text;
	}

	private string CountdownText()
	{
		if (daysLeft > 0)
		{
			return string.Format(LanguageManager.GetText("dateskip_countdown"), daysLeft);
		}
		return LanguageManager.GetText("dateskip_arrived");
	}

	public void SetAffection(float affection, int totalLoss)
	{
		string suffix;
		if (totalLoss > 0)
		{
			string rgb = ColorUtility.ToHtmlStringRGB(style.lossColor);
			suffix = string.Format("  <color=#{0}>(-{1})</color>", rgb, totalLoss);
		}
		else
		{
			suffix = "";
		}
		affectionValue.text = string.Format("{0:0}{1}", affection, suffix);
	}

	public void PopLoss(int amount)
	{
		StartCoroutine(LossPopRoutine(amount));
	}

	private IEnumerator LossPopRoutine(int amount)
	{
		// HYPOTHESIS (pop text colour / alignment lost): loss colour, centred over the status row.
		RectTransform parent = affectionValue.transform.parent as RectTransform;
		Text pop = CreateText(parent, "LossPop", 34, style.lossColor, TextAnchor.MiddleCenter);
		pop.fontStyle = FontStyle.Bold;
		pop.text = string.Format("-{0}", amount);
		// HYPOTHESIS (pop size lost): wide enough for a signed integer.
		pop.rectTransform.sizeDelta = new Vector2(160f, RowHeight);
		// HYPOTHESIS (start offset formula lost; lifted IL keeps 0.5f, 10f and 30f): start above the row.
		Vector2 start = new Vector2(0f, parent.sizeDelta.y * 0.5f + 10f - 30f);
		Vector2 origin = affectionValue.rectTransform.anchoredPosition;
		for (float t = 0f; t < 0.9f; t += Time.deltaTime)
		{
			float k = t / 0.9f;
			float k2 = k * k;
			pop.rectTransform.anchoredPosition = origin + start * (1f - k2);
			// HYPOTHESIS (alpha curve lost; lifted IL keeps 1 - k^2): fade out while rising.
			SetAlpha(pop, 1f - k2);
			if (k < 0.25f)
			{
				// HYPOTHESIS (nudge formula lost; lifted IL keeps 0.25f and 70f): push the row down briefly.
				affectionValue.rectTransform.anchoredPosition = origin + new Vector2(0f, -t * 70f);
			}
			yield return null;
		}
		affectionValue.rectTransform.anchoredPosition = origin;
		Destroy(pop.gameObject);
	}

	public void SetThought(string key, bool instant = false)
	{
		if (thoughtRoutine != null)
		{
			StopCoroutine(thoughtRoutine);
		}
		thoughtKey = key;
		string line = LanguageManager.GetText(key);
		if (!instant)
		{
			thoughtRoutine = StartCoroutine(ThoughtRoutine(line));
		}
		else
		{
			thoughtText.text = line;
			// HYPOTHESIS (alpha value lost): reveal the new thought fully.
			SetAlpha(thoughtText, 1f);
		}
	}

	private IEnumerator ThoughtRoutine(string line)
	{
		float start = thoughtText.color.a;
		for (float t = 0f; t < 0.2f; t += Time.deltaTime)
		{
			// HYPOTHESIS (alpha curve lost; lifted IL keeps the 0.2s window and Clamp01): fade out.
			SetAlpha(thoughtText, start * (1f - Mathf.Clamp01(t / 0.2f)));
			yield return null;
		}
		thoughtText.text = line;
		for (float t = 0f; t < 0.35f; t += Time.deltaTime)
		{
			// HYPOTHESIS (alpha curve lost; lifted IL keeps the 0.35s window and Clamp01): fade back in.
			SetAlpha(thoughtText, start * Mathf.Clamp01(t / 0.35f));
			yield return null;
		}
		SetAlpha(thoughtText, start);
		thoughtRoutine = null;
	}

	public void FlashSaved()
	{
		if (saveLabelRoutine != null)
		{
			StopCoroutine(saveLabelRoutine);
		}
		saveLabelRoutine = StartCoroutine(SavedRoutine());
	}

	private IEnumerator SavedRoutine()
	{
		showingSaved = true;
		saveLabel.text = LanguageManager.GetText("dateskip_saved");
		yield return new WaitForSeconds(1.5f);
		showingSaved = false;
		saveLabel.text = LanguageManager.GetText("dateskip_save");
		saveLabelRoutine = null;
	}

	private Button CreatePrimaryButton(RectTransform parent, string name, Vector2 position, Vector2 size, string labelKey)
	{
		RectTransform rect = CreateRect(parent, name, position, size);
		Image background = rect.gameObject.AddComponent<Image>();
		RoundedSprite.Apply(background, 16f);
		// HYPOTHESIS (fill colour lost): highlighted accent colour from the panel style.
		background.color = style.highlightColor;
		// IL sets raycastTarget false then true: the button surface must receive clicks.
		background.raycastTarget = true;
		Shadow shadow = rect.gameObject.AddComponent<Shadow>();
		// HYPOTHESIS (shadow colour / distance lost): shared card shadow.
		shadow.effectColor = CardShadowColor;
		shadow.effectDistance = CardShadowDistance;
		RectTransform inset = CreateRect(rect, "Inset", Vector2.zero, Vector2.zero);
		Place(inset, Vector2.zero, Vector2.one, Vector2.zero, Vector2.zero);
		Image insetImage = inset.gameObject.AddComponent<Image>();
		RoundedSprite.Apply(insetImage, 11f, true);
		// HYPOTHESIS (ring colour lost): button colour from the panel style.
		insetImage.color = style.buttonColor;
		insetImage.raycastTarget = false;
		// HYPOTHESIS (ColorBlock colours lost; lifted IL keeps the three colour parameters).
		Button button = AddButton(rect, background, style.buttonColor, style.highlightColor, DefaultPressedColor);
		// HYPOTHESIS (caption colour / alignment lost): panel text colour, centred.
		Text label = CreateText(rect, "Label", 34, style.textColor, TextAnchor.MiddleCenter);
		Place(label.rectTransform, Vector2.zero, Vector2.one, Vector2.zero, Vector2.zero);
		label.fontStyle = FontStyle.Bold;
		Localize(label, () => LanguageManager.GetText(labelKey));
		return button;
	}

	private Button CreateGhostButton(RectTransform parent, string name, Vector2 position, Vector2 size, string label, int fontSize, out Text text)
	{
		RectTransform rect = CreateRect(parent, name, position, size);
		Image background = rect.gameObject.AddComponent<Image>();
		RoundedSprite.Apply(background, 14f);
		// HYPOTHESIS (background colour lost): translucent card colour fill.
		background.color = style.cardColor;
		// IL sets raycastTarget false then true: the button surface must receive clicks.
		background.raycastTarget = true;
		RectTransform ring = CreateRect(rect, "Ring", Vector2.zero, Vector2.zero);
		Place(ring, Vector2.zero, Vector2.one, Vector2.zero, Vector2.zero);
		Image ringImage = ring.gameObject.AddComponent<Image>();
		RoundedSprite.Apply(ringImage, 14f, true);
		// HYPOTHESIS (ring colour lost): line colour from the panel style.
		ringImage.color = style.lineColor;
		ringImage.raycastTarget = false;
		// HYPOTHESIS (ColorBlock colours lost; lifted IL keeps the colour parameters).
		Button button = AddButton(rect, background, style.cardColor, style.lineColor, DefaultPressedColor);
		// HYPOTHESIS (caption colour / alignment lost): panel text colour, centred.
		Text labelText = CreateText(rect, "Label", fontSize, style.textColor, TextAnchor.MiddleCenter);
		Place(labelText.rectTransform, Vector2.zero, Vector2.one, Vector2.zero, Vector2.zero);
		labelText.fontStyle = FontStyle.Bold;
		// HYPOTHESIS (lost call tail): bind the caption to the localized key and hand the Text back
		// to the caller through the out parameter (BuildButtons needs saveLabel).
		Localize(labelText, () => LanguageManager.GetText(label));
		text = labelText;
		return button;
	}

	private static Button AddButton(RectTransform rect, Image target, Color normal, Color highlighted, Color pressed)
	{
		Button button = rect.gameObject.AddComponent<Button>();
		button.targetGraphic = target;
		// HYPOTHESIS (lifted IL lost the ColorBlock operand): start from the default block and
		// override the three colours supplied by the callers.
		ColorBlock colors = button.colors;
		colors.normalColor = normal;
		colors.highlightedColor = highlighted;
		colors.pressedColor = pressed;
		colors.selectedColor = highlighted;
		colors.disabledColor = new Color(normal.r, normal.g, normal.b, 0.5f);
		colors.colorMultiplier = 1f;
		colors.fadeDuration = 0.1f;
		button.colors = colors;
		return button;
	}

	private static Image AddRounded(RectTransform rect, Color color, float radius, bool ring = false)
	{
		Image image = rect.gameObject.AddComponent<Image>();
		RoundedSprite.Apply(image, radius, ring);
		image.color = color;
		image.raycastTarget = false;
		return image;
	}

	internal static RectTransform CreateRect(Transform parent, string name, Vector2 position, Vector2 size)
	{
		GameObject go = new GameObject(name, new[] { typeof(RectTransform) });
		RectTransform rect = go.GetComponent<RectTransform>();
		rect.SetParent(parent, false);
		rect.anchorMin = Vector2.zero;
		rect.anchorMax = Vector2.zero;
		rect.pivot = Vector2.zero;
		rect.anchoredPosition = position;
		rect.sizeDelta = size;
		return rect;
	}

	private Text CreateText(Transform parent, string name, int fontSize, Color color, TextAnchor alignment)
	{
		GameObject go = new GameObject(name, new[] { typeof(RectTransform) });
		go.transform.SetParent(parent, false);
		Text text = go.AddComponent<Text>();
		text.font = (style.font != null) ? style.font : Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
		text.fontSize = fontSize;
		text.color = color;
		text.alignment = alignment;
		text.raycastTarget = false;
		return text;
	}

	private static void Place(RectTransform rect, Vector2 anchorMin, Vector2 anchorMax, Vector2 offsetMin, Vector2 offsetMax)
	{
		rect.anchorMin = anchorMin;
		rect.anchorMax = anchorMax;
		rect.offsetMin = offsetMin;
		rect.offsetMax = offsetMax;
	}

	private static void SetAlpha(Text text, float alpha)
	{
		Color color = text.color;
		color.a = alpha;
		text.color = color;
	}
}
