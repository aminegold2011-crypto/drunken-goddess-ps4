using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

// Reconstructed from the recovered Assembly-CSharp.dll
// (sha256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9,
// Cpp2IL-lifted IL plus ILSpy 11.3.0.10298 decompilation):
//   Start 0x7c550, Update 0x7c604, OnDisable 0x7c8f0,
//   OnPointerEnter 0x7c95c, OnPointerExit 0x7cc24, RuleKey 0x7cc98,
//   SetIconAlpha 0x7cd28, Build 0x7cd90, Fill 0x7dc38,
//   NewText 0x7e528, .ctor 0x7e924.
//
// HYPOTHESIS: the Cpp2IL lift drops several struct/field loads silently;
// the affected expressions below are reconstructed from the surrounding
// constants, field names and the sibling TooltipPanel implementation:
//   - .ctor defaults panelPivot=(0,1) and panelOffset=(30,-30) from the
//     lifted float constants 1.0f, 30.0f and -30.0f; the color fields were
//     stored as default(Color) in the lifted constructor.
//   - Update fade step uses Mathf.Abs(delta) (the lift left an unmanaged
//     memory marker plus a zero mask in place of the absolute value).
//   - SetIconAlpha copies the existing color, sets color.a = alpha, writes it
//     back (the lifted IL reads icon.color and calls set_color on a dead local).
//   - OnPointerEnter flips pivot.x for the normal rule, and applies
//     anchoredPosition = panelOffset only for the non-normal rules.
//   - Build sets sizeDelta = new Vector2(panelWidth, 0f) (panelWidth is a
//     serialized field never otherwise loaded in the lifted IL) and uses
//     bottom padding 18 in RectOffset(26, 26, 18, bottom).
//   - Fill uses bulletColor for both the bullet dot and the divider image;
//     the first line (line index 0) is the bold title followed by the divider
//     and every later line is a bullet row (empty lines are skipped first, so
//     an empty line 0 means there is no title).
//   - OnPointerExit ends after hiding the panel; the lifted IL has an
//     unresolved jump target artifact immediately after the SetActive call.
public class ModeRuleHint : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[Header("Panel")]
	[SerializeField]
	private float panelWidth = 600f;

	[Tooltip("Panel pivot. (0,1) = panel's top-left sits at the offset point")]
	[SerializeField]
	private Vector2 panelPivot = new Vector2(0f, 1f); // HYPOTHESIS: lifted .ctor keeps only the 1.0f constant (0x3F800000)

	[Tooltip("Panel position from the icon center")]
	[SerializeField]
	private Vector2 panelOffset = new Vector2(30f, -30f); // HYPOTHESIS: lifted .ctor keeps 30.0f and -30.0f constants

	[SerializeField]
	private int titleFontSize = 26;

	[SerializeField]
	private int fontSize = 21;

	[SerializeField]
	private Color panelColor;

	[SerializeField]
	private Color borderColor;

	[SerializeField]
	private Color textColor;

	[SerializeField]
	private Color bulletColor;

	[Header("Icon")]
	[Range(0f, 1f)]
	[SerializeField]
	private float normalAlpha = 0.6f;

	[Range(0f, 1f)]
	[SerializeField]
	private float hoverAlpha = 1f;

	[Tooltip("Normal massage only: seconds to fade the icon out/in while the rejection chance is shown (they overlap)")]
	[SerializeField]
	private float hideFadeSeconds = 0.25f;

	private GameObject panel;

	private RectTransform content;

	private Graphic icon;

	private CanvasGroup group;

	private void Start()
	{
		icon = GetComponent<Graphic>();
		SetIconAlpha(normalAlpha);
		group = GetComponent<CanvasGroup>();
		if (group == null)
		{
			group = gameObject.AddComponent<CanvasGroup>();
		}
	}

	private void Update()
	{
		if (group == null)
		{
			return;
		}
		string ruleKey = RuleKey();
		bool hiding = ruleKey == "hint_rule_normal" && ActionOrderManager.Instance != null && ActionOrderManager.Instance.IsRejectChanceShown;
		float target = hiding ? 0f : 1f;
		float alpha = group.alpha;
		float fadeSeconds = (0.01f < hideFadeSeconds) ? hideFadeSeconds : 0.01f;
		float step = Time.unscaledDeltaTime / fadeSeconds;
		float delta = target - alpha;
		float nextAlpha;
		if (step < Mathf.Abs(delta)) // HYPOTHESIS: Mathf.Abs(delta) replaces the dropped unmanaged load and zero mask
		{
			float sign = (delta < 0f) ? -1f : 1f;
			nextAlpha = alpha + sign * step;
		}
		else
		{
			nextAlpha = target;
		}
		group.alpha = nextAlpha;
		group.blocksRaycasts = !hiding;
		if (hiding && panel != null && panel.activeSelf)
		{
			panel.SetActive(false);
			SetIconAlpha(normalAlpha);
		}
	}

	private void OnDisable()
	{
		if (panel != null)
		{
			panel.SetActive(false);
		}
		SetIconAlpha(normalAlpha);
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		string ruleKey = RuleKey();
		if (ruleKey == null)
		{
			return;
		}
		if (panel == null)
		{
			Build();
		}
		bool isNormal = ruleKey == "hint_rule_normal";
		RectTransform panelRect = (RectTransform)panel.transform;
		Vector2 pivot = panelPivot;
		if (isNormal)
		{
			pivot.x = 1f - panelPivot.x;
		}
		panelRect.pivot = pivot;
		if (!isNormal)
		{
			panelRect.anchoredPosition = panelOffset; // HYPOTHESIS: field load dropped in lifted IL
		}
		string text = LanguageManager.GetText(ruleKey);
		Fill(text);
		panel.SetActive(true);
		SetIconAlpha(hoverAlpha);
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		if (panel != null)
		{
			panel.SetActive(false);
		}
	}

	private static string RuleKey()
	{
		if (SRouteMassage.IsOn)
		{
			return "hint_rule_sroute";
		}
		if (MRouteMassage.IsOn)
		{
			return "hint_rule_mroute";
		}
		return "hint_rule_normal";
	}

	private void SetIconAlpha(float alpha)
	{
		if (icon != null)
		{
			Color color = icon.color;
			color.a = alpha; // HYPOTHESIS: alpha store dropped in lifted IL
			icon.color = color;
		}
	}

	private void Build()
	{
		panel = new GameObject("RuleHintPanel", new Type[] { typeof(RectTransform), typeof(Image) });
		RectTransform panelRect = (RectTransform)panel.transform;
		panelRect.SetParent(transform, false);
		panelRect.anchorMax = Vector2.zero;
		panelRect.anchorMin = Vector2.zero;
		panelRect.pivot = Vector2.zero;
		panelRect.anchoredPosition = Vector2.zero;
		panelRect.sizeDelta = new Vector2(panelWidth, 0f); // HYPOTHESIS: panelWidth load dropped in lifted IL
		Image image = panel.GetComponent<Image>();
		RoundedSprite.Apply(image, 14f, false);
		image.color = borderColor;
		image.raycastTarget = false;
		Canvas canvas = panel.AddComponent<Canvas>();
		canvas.overrideSorting = true;
		canvas.sortingOrder = 90;
		GameObject inner = new GameObject("Inner", new Type[] { typeof(RectTransform), typeof(Image), typeof(LayoutElement) });
		RectTransform innerRect = (RectTransform)inner.transform;
		innerRect.SetParent(panelRect, false);
		innerRect.anchorMin = Vector2.zero;
		innerRect.anchorMax = Vector2.zero;
		innerRect.offsetMin = Vector2.zero;
		innerRect.offsetMax = Vector2.zero;
		LayoutElement innerLayout = inner.GetComponent<LayoutElement>();
		innerLayout.ignoreLayout = true;
		Image innerImage = inner.GetComponent<Image>();
		RoundedSprite.Apply(innerImage, 11f, false);
		innerImage.color = panelColor;
		innerImage.raycastTarget = false;
		VerticalLayoutGroup layout = panel.AddComponent<VerticalLayoutGroup>();
		layout.padding = new RectOffset(26, 26, 18, 18); // HYPOTHESIS: bottom padding constant dropped in lifted IL
		layout.spacing = 8f;
		layout.childControlHeight = true;
		layout.childControlWidth = true;
		layout.childForceExpandWidth = true;
		layout.childForceExpandHeight = false;
		ContentSizeFitter fitter = panel.AddComponent<ContentSizeFitter>();
		fitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
		content = panelRect;
		panel.SetActive(false);
	}

	private void Fill(string text)
	{
		for (int i = content.childCount - 1; i >= 0; i--)
		{
			Transform child = content.GetChild(i);
			if (child.name != "Inner")
			{
				child.gameObject.SetActive(false);
				UnityEngine.Object.Destroy(child.gameObject);
			}
		}
		Font font = LanguageManager.GetCurrentFont();
		string[] lines = text.Replace("\\n", "\n").Split('\n', StringSplitOptions.None);
		for (int j = 0; j < lines.Length; j++)
		{
			string trimmed = lines[j].Trim();
			string line = trimmed.TrimStart('・', '·', '•', '-').Trim();
			if (line.Length == 0)
			{
				continue;
			}
			if (j != 0)
			{
				GameObject row = new GameObject("Row", new Type[] { typeof(RectTransform), typeof(HorizontalLayoutGroup) });
				row.transform.SetParent(content, false);
				HorizontalLayoutGroup rowLayout = row.GetComponent<HorizontalLayoutGroup>();
				rowLayout.spacing = 8f;
				rowLayout.childControlHeight = true;
				rowLayout.childControlWidth = true;
				rowLayout.childForceExpandHeight = false;
				rowLayout.childForceExpandWidth = false;
				rowLayout.childAlignment = TextAnchor.UpperLeft;
				LayoutElement bullet = TooltipPanel.NewBullet(row.transform, fontSize, bulletColor); // HYPOTHESIS: bulletColor load dropped in lifted IL
				Text body = NewText("Body", row.transform, line, fontSize, textColor, font);
				body.gameObject.AddComponent<LayoutElement>().flexibleWidth = 1f;
				TooltipPanel.FitBulletToFirstLine(bullet, body);
			}
			else
			{
				Text title = NewText("Title", content, line, titleFontSize, textColor, font);
				title.fontStyle = FontStyle.Bold;
				GameObject divider = new GameObject("Divider", new Type[] { typeof(RectTransform), typeof(Image), typeof(LayoutElement) });
				divider.transform.SetParent(content, false);
				divider.GetComponent<LayoutElement>().preferredHeight = 2f;
				Image dividerImage = divider.GetComponent<Image>();
				dividerImage.color = bulletColor; // HYPOTHESIS: bulletColor load dropped in lifted IL
				dividerImage.raycastTarget = false;
			}
		}
	}

	private static Text NewText(string name, Transform parent, string value, int size, Color color, Font font)
	{
		GameObject obj = new GameObject(name, new Type[] { typeof(RectTransform), typeof(Text) });
		obj.transform.SetParent(parent, false);
		Text text = obj.GetComponent<Text>();
		text.text = value;
		text.fontSize = size;
		text.color = color;
		text.alignment = TextAnchor.UpperLeft;
		text.lineSpacing = 1.1f;
		text.supportRichText = true;
		text.horizontalOverflow = HorizontalWrapMode.Wrap;
		text.verticalOverflow = VerticalWrapMode.Overflow;
		text.raycastTarget = false;
		if (font != null)
		{
			text.font = font;
		}
		return text;
	}
}
