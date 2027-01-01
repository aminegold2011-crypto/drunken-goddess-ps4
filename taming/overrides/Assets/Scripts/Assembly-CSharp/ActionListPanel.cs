using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class ActionListPanel : MonoBehaviour
{
	public struct CustomEntry
	{
		public string key;

		public bool interactable;

		public Action onClick;

		public Action onPress;

		public Action onRelease;

		public bool spaceBefore;

		public string suffix;
	}

	[Header("References")]
	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private GameObject content;

	[SerializeField]
	private Transform entryContainer;

	[SerializeField]
	private ActionEntryButton entryPrefab;

	[Header("Header Style")]
	[SerializeField]
	private int headerFontSize = 30;

	[SerializeField]
	private int levelFontSize = 18;

	[SerializeField]
	private float headerWidth = 370f;

	[SerializeField]
	private float headerSpacing = 14f;

	// HYPOTHESIS: constructor color values were lost to static-address loads in the
	// recovered IL; these defaults mirror the serialized values in MassageRoom.unity.
	[SerializeField]
	private Color partNameColor = new Color(0.9529412f, 0.9137255f, 0.85490197f, 1f);

	[SerializeField]
	private Color levelColor = new Color(0.90588236f, 0.7176471f, 0.4745098f, 1f);

	[SerializeField]
	private Vector2 gaugeSize = new Vector2(140f, 16f);

	[SerializeField]
	private Color gaugeBackColor = new Color(0.05f, 0.05f, 0.05f, 0.9f);

	[SerializeField]
	private Color gaugeFillColor = new Color(0.85f, 0.85f, 0.85f, 1f);

	[SerializeField]
	private float headerBottomSpacing = 10f;

	[Header("Header Tools (SM list)")]
	[SerializeField]
	private Color dividerColor = new Color(1f, 1f, 1f, 0.35f);

	[SerializeField]
	private float dividerThickness = 2f;

	[SerializeField]
	private Vector2 resetButtonSize = new Vector2(86f, 34f);

	[SerializeField]
	private int resetFontSize = 18;

	[SerializeField]
	private Color resetButtonColor = new Color(1f, 1f, 1f, 0.12f);

	[SerializeField]
	private Color resetTextColor = new Color(1f, 1f, 1f, 1f);

	[Header("Footer Button (SM list)")]
	[SerializeField]
	private Vector2 footerButtonSize = new Vector2(140f, 46f);

	[Tooltip("Distance from the bottom-right corner of the list box")]
	[SerializeField]
	private Vector2 footerMargin = new Vector2(16f, 16f);

	[SerializeField]
	private int footerFontSize = 24;

	[SerializeField]
	private Color footerButtonColor = new Color(0.94509804f, 0.32156864f, 0.38431373f, 1f);

	[SerializeField]
	private Color footerTextColor = new Color(1f, 1f, 1f, 1f);

	private LocalizedText partName;

	private Text levelLabel;

	private GameObject expGauge;

	private Image expFill;

	public string currentPart;

	private readonly List<GameObject> entrySpacers = new List<GameObject>();

	private GameObject divider;

	private Button resetButton;

	private Action onReset;

	private Button footerButton;

	private LocalizedText footerLabel;

	private Action onFooter;

	public static ActionListPanel Instance { get; private set; }

	public bool IsOpen => content != null && content.activeInHierarchy;

	public RectTransform ContentRect => content != null ? content.transform as RectTransform : null;

	public string CurrentPart => currentPart;

	private void Awake()
	{
		Instance = this;
		BuildHeader();
		Hide();
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	public void ShowPart(string partKey)
	{
		if (currentPart == partKey)
		{
			Hide();
			return;
		}
		content.SetActive(value: true);
		ClearEntries();
		string pose = bodyPoseController.CurrentPosePath;
		List<MassageActionInfo> actions = MassageActionTable.GetActions(pose, partKey);
		if (actions.Count == 0)
		{
			Debug.LogWarning("[ActionListPanel] No actions for part '" + partKey + "' in pose " + pose + ". Check the target's Part Key or MassageActions.csv.");
		}
		bool isSelf = partKey == MassageActionInfo.SelfPart;
		int unlockedLevel = isSelf ? 0 : MassageStateManager.Instance.State.GetUnlockedLevel(partKey);
		foreach (MassageActionInfo info in actions)
		{
			bool canUnlock = isSelf
				? DataManager.instance.nowPlayer.m >= info.unlockM
				: info.number <= unlockedLevel;
			bool unlocked = canUnlock && !info.DemoLocked;
			bool isNew = !isSelf && unlocked && MassageStateManager.Instance.State.IsNewAction(partKey, info.number);
			ActionEntryButton entry = Instantiate(entryPrefab, entryContainer);
			// HYPOTHESIS: the new-part/new-number/demo-locked locals feeding Setup were
			// clobbered in the recovered IL; gating on isNew keeps the original ordering.
			string newPart = isNew ? partKey : null;
			int newNumber = isNew ? info.number : 0;
			bool demoLocked = isNew && info.DemoLocked;
			entry.Setup(info.key, unlocked, info.level, newPart, newNumber, demoLocked);
		}
		partName.SetKey("part_" + partKey);
		partName.GetComponent<Text>().color = partNameColor;
		SetLevelVisible(!isSelf);
		SetHeaderTools(null);
		if (footerButton != null)
		{
			onFooter = null;
			footerButton.gameObject.SetActive(value: false);
		}
		if (!isSelf)
		{
			RefreshLevel(partKey);
		}
		currentPart = partKey;
	}

	public void ShowCustomEntries(string titleKey, List<CustomEntry> items, Color? titleColor = null, Action onReset = null)
	{
		content.SetActive(value: true);
		ClearEntries();
		if (items != null)
		{
			foreach (CustomEntry entry in items)
			{
				if (entry.spaceBefore)
				{
					AddEntrySpacer();
				}
				ActionEntryButton button = Instantiate(entryPrefab, entryContainer);
				button.SetupCustom(entry.key, entry.onClick, entry.interactable, entry.suffix, entry.onPress, entry.onRelease);
			}
		}
		if (partName != null)
		{
			partName.SetKey(titleKey);
			// HYPOTHESIS: fall back to the regular part color when no title color is supplied.
			Color color = titleColor ?? partNameColor;
			partName.GetComponent<Text>().color = color;
		}
		if (levelLabel != null)
		{
			levelLabel.gameObject.SetActive(value: false);
		}
		if (expGauge != null)
		{
			expGauge.SetActive(value: false);
		}
		SetHeaderTools(onReset);
		if (footerButton != null)
		{
			onFooter = null;
			footerButton.gameObject.SetActive(value: false);
		}
		currentPart = null;
	}

	public void SetFooterButton(string key, Action onClick, bool interactable = true)
	{
		if (key != null && footerButton == null)
		{
			BuildFooterButton();
		}
		if (footerButton != null)
		{
			onFooter = onClick;
			footerButton.gameObject.SetActive(key != null);
			if (key != null)
			{
				footerLabel.SetKey(key);
				footerButton.interactable = interactable;
			}
		}
	}

	public void SetFooterInteractable(bool interactable)
	{
		if (footerButton != null)
		{
			footerButton.interactable = interactable;
		}
	}

	private void BuildFooterButton()
	{
		if (content == null)
		{
			return;
		}
		GameObject go = new GameObject("FooterButton", typeof(RectTransform), typeof(Image), typeof(Button), typeof(LayoutElement));
		go.GetComponent<LayoutElement>().ignoreLayout = true;
		RectTransform rect = (RectTransform)go.transform;
		rect.SetParent(content.transform, false);
		// HYPOTHESIS: anchors/pivot/offsets were lost in the recovered IL; pinned to
		// the bottom-right corner at footerMargin as described by the field tooltip.
		rect.anchorMin = new Vector2(1f, 0f);
		rect.anchorMax = new Vector2(1f, 0f);
		rect.pivot = new Vector2(1f, 0f);
		rect.anchoredPosition = new Vector2(-footerMargin.x, footerMargin.y);
		rect.sizeDelta = footerButtonSize;
		Image image = go.GetComponent<Image>();
		RoundedSprite.Apply(image, footerButtonSize.y * 0.5f);
		image.color = footerButtonColor;
		footerButton = go.GetComponent<Button>();
		// HYPOTHESIS: the static pointer loaded before the assignment maps to ColorBlock.defaultColorBlock.
		footerButton.colors = ColorBlock.defaultColorBlock;
		footerButton.onClick.AddListener(() => onFooter?.Invoke());
		ButtonHoverScale hoverScale = go.AddComponent<ButtonHoverScale>();
		hoverScale.SetSelectable(footerButton);
		ButtonLabelDim.AddTo(footerButton);
		Text label = CreateLabel("Label", rect, footerFontSize, footerTextColor);
		label.alignment = TextAnchor.MiddleCenter;
		label.fontStyle = FontStyle.Bold;
		RectTransform labelRect = label.rectTransform;
		labelRect.anchorMin = Vector2.zero;
		labelRect.anchorMax = Vector2.one;
		labelRect.offsetMax = Vector2.zero;
		labelRect.offsetMin = Vector2.zero;
		footerLabel = label.gameObject.AddComponent<LocalizedText>();
	}

	public void SetResetInteractable(bool interactable)
	{
		if (resetButton != null)
		{
			resetButton.interactable = interactable;
		}
	}

	private void SetHeaderTools(Action reset)
	{
		onReset = reset;
		bool active = reset != null;
		if (divider != null)
		{
			divider.SetActive(active);
		}
		if (resetButton != null)
		{
			resetButton.gameObject.SetActive(active);
			resetButton.interactable = false;
		}
	}

	private void SetTitleColor(Color color)
	{
		partName.GetComponent<Text>().color = color;
	}

	private void SetLevelVisible(bool visible)
	{
		levelLabel.gameObject.SetActive(visible);
		expGauge.SetActive(visible);
	}

	public void Hide()
	{
		ClearEntries();
		currentPart = null;
		if (content != null)
		{
			content.SetActive(value: false);
		}
	}

	private void RefreshLevel(string partKey)
	{
		int level = MassageProgress.GetLevel(partKey);
		string format = MassageProgress.IsMaxLevel(partKey) ? "Lv.{0} MAX" : "Lv.{0}";
		levelLabel.text = string.Format(format, level);
		Font font = LanguageManager.GetCurrentFont();
		if (font != null)
		{
			levelLabel.font = font;
		}
		int expToNext = MassageProgress.GetExpToNext(partKey);
		// HYPOTHESIS: IL shows an int-typed div with a float result slot; the
		// intended gauge fraction is float division of current exp by the threshold.
		float fill = expToNext > 0 ? (float)MassageProgress.GetExp(partKey) / (float)expToNext : 1f;
		// HYPOTHESIS: Vector2 constant lost; standard fill gauge stretches along X only.
		expFill.rectTransform.anchorMax = new Vector2(fill, 1f);
		expFill.enabled = fill > 0f;
	}

	private void ClearEntries()
	{
		ActionEntryButton[] existing = entryContainer.GetComponentsInChildren<ActionEntryButton>(true);
		for (int i = 0; i < existing.Length; i++)
		{
			GameObject go = existing[i].gameObject;
			go.SetActive(false);
			Destroy(go);
		}
		foreach (GameObject spacer in entrySpacers)
		{
			if (spacer != null)
			{
				spacer.SetActive(false);
				Destroy(spacer);
			}
		}
		entrySpacers.Clear();
	}

	private void AddEntrySpacer()
	{
		RectTransform prefabRect = entryPrefab.transform as RectTransform;
		Rect rect = prefabRect.rect;
		GameObject go = new GameObject("EntrySpacer", typeof(RectTransform), typeof(LayoutElement));
		go.transform.SetParent(entryContainer, false);
		RectTransform rectTransform = go.GetComponent<RectTransform>();
		// HYPOTHESIS: only the 0f constants survived in the recovered IL; the spacer
		// matches the prefab's row height with zero width.
		Vector2 size = new Vector2(0f, rect.height);
		rectTransform.sizeDelta = size;
		LayoutElement layoutElement = go.GetComponent<LayoutElement>();
		layoutElement.preferredHeight = size.y;
		layoutElement.minHeight = size.y;
		layoutElement.flexibleHeight = 0f;
		entrySpacers.Add(go);
	}

	private void BuildHeader()
	{
		GameObject header = new GameObject("PartHeader", typeof(RectTransform), typeof(HorizontalLayoutGroup), typeof(LayoutElement));
		header.transform.SetParent(entryContainer, false);
		header.transform.SetAsFirstSibling();
		HorizontalLayoutGroup layout = header.GetComponent<HorizontalLayoutGroup>();
		layout.childAlignment = TextAnchor.MiddleLeft;
		layout.spacing = headerSpacing;
		layout.childControlWidth = true;
		layout.childControlHeight = true;
		layout.childForceExpandWidth = false;
		layout.childForceExpandHeight = false;
		float headerHeight = (float)headerFontSize * 1.6f;
		// HYPOTHESIS: sizeDelta Vector2 was lost in the recovered IL; the layout
		// element below pins the same width/height values.
		RectTransform headerRect = header.GetComponent<RectTransform>();
		headerRect.sizeDelta = new Vector2(headerWidth, headerHeight);
		LayoutElement headerLayout = header.GetComponent<LayoutElement>();
		headerLayout.preferredWidth = headerWidth;
		headerLayout.preferredHeight = headerHeight;
		Text nameText = CreateLabel("PartName", header.transform, headerFontSize, partNameColor);
		partName = nameText.gameObject.AddComponent<LocalizedText>();
		levelLabel = CreateLabel("Level", header.transform, levelFontSize, levelColor);
		GameObject gauge = new GameObject("ExpGauge", typeof(RectTransform), typeof(Image), typeof(LayoutElement));
		gauge.transform.SetParent(header.transform, false);
		expGauge = gauge;
		Image gaugeImage = gauge.GetComponent<Image>();
		gaugeImage.color = gaugeBackColor;
		gaugeImage.raycastTarget = false;
		LayoutElement gaugeLayout = gauge.GetComponent<LayoutElement>();
		gaugeLayout.preferredWidth = gaugeSize.x;
		gaugeLayout.preferredHeight = gaugeSize.y;
		GameObject fillArea = new GameObject("FillArea", typeof(RectTransform));
		fillArea.transform.SetParent(gauge.transform, false);
		// HYPOTHESIS: FillArea stretch anchors/offsets lost in the recovered IL.
		RectTransform fillAreaRect = fillArea.GetComponent<RectTransform>();
		fillAreaRect.anchorMin = Vector2.zero;
		fillAreaRect.anchorMax = Vector2.one;
		fillAreaRect.offsetMin = Vector2.zero;
		fillAreaRect.offsetMax = Vector2.zero;
		GameObject fill = new GameObject("Fill", typeof(RectTransform), typeof(Image));
		fill.transform.SetParent(fillArea.transform, false);
		expFill = fill.GetComponent<Image>();
		expFill.color = gaugeFillColor;
		expFill.raycastTarget = false;
		// HYPOTHESIS: Fill stretch anchors/offsets lost in the recovered IL; RefreshLevel
		// only rewrites anchorMax.x to drive the fill amount.
		RectTransform fillRect = expFill.rectTransform;
		fillRect.anchorMin = Vector2.zero;
		fillRect.anchorMax = Vector2.one;
		fillRect.offsetMin = Vector2.zero;
		fillRect.offsetMax = Vector2.zero;
		BuildHeaderTools(header.transform, headerHeight);
		GameObject spacer = new GameObject("HeaderSpacer", typeof(RectTransform), typeof(LayoutElement));
		spacer.transform.SetParent(entryContainer, false);
		spacer.transform.SetSiblingIndex(1);
		// HYPOTHESIS: spacer sizeDelta lost in the recovered IL.
		RectTransform spacerRect = spacer.GetComponent<RectTransform>();
		spacerRect.sizeDelta = new Vector2(0f, headerBottomSpacing);
		LayoutElement spacerLayout = spacer.GetComponent<LayoutElement>();
		spacerLayout.preferredHeight = headerBottomSpacing;
		spacerLayout.minHeight = headerBottomSpacing;
		// HYPOTHESIS: flexibleHeight value constant lost; zero so the spacer keeps its height.
		spacerLayout.flexibleHeight = 0f;
	}

	private void BuildHeaderTools(Transform row, float headerHeight)
	{
		divider = new GameObject("Divider", typeof(RectTransform), typeof(Image), typeof(LayoutElement));
		LayoutElement dividerLayout = divider.GetComponent<LayoutElement>();
		dividerLayout.ignoreLayout = true;
		RectTransform dividerRect = (RectTransform)divider.transform;
		dividerRect.SetParent(row, false);
		// HYPOTHESIS: divider anchors/pivot/sizeDelta lost in the recovered IL; only the
		// vertical offset formula (-headerBottomSpacing * 0.5 + thickness * 0.5) survived.
		dividerRect.anchorMin = new Vector2(0.5f, 0f);
		dividerRect.anchorMax = new Vector2(0.5f, 0f);
		dividerRect.pivot = new Vector2(0.5f, 0.5f);
		dividerRect.sizeDelta = new Vector2(headerWidth, dividerThickness);
		dividerRect.anchoredPosition = new Vector2(0f, (-headerBottomSpacing * 0.5f) + dividerThickness * 0.5f);
		Image dividerImage = divider.GetComponent<Image>();
		dividerImage.color = dividerColor;
		dividerImage.raycastTarget = false;
		GameObject reset = new GameObject("ResetButton", typeof(RectTransform), typeof(Image), typeof(Button), typeof(LayoutElement));
		LayoutElement resetLayout = reset.GetComponent<LayoutElement>();
		resetLayout.ignoreLayout = true;
		RectTransform resetRect = (RectTransform)reset.transform;
		resetRect.SetParent(row, false);
		// HYPOTHESIS: reset button anchors/pivot/anchoredPosition lost in the recovered IL;
		// placed at the top-right of the header row.
		resetRect.anchorMin = new Vector2(1f, 1f);
		resetRect.anchorMax = new Vector2(1f, 1f);
		resetRect.pivot = new Vector2(1f, 1f);
		resetRect.sizeDelta = resetButtonSize;
		resetRect.anchoredPosition = new Vector2(0f, 0f);
		Image resetImage = reset.GetComponent<Image>();
		RoundedSprite.Apply(resetImage, resetButtonSize.y * 0.5f);
		resetImage.color = resetButtonColor;
		resetButton = reset.GetComponent<Button>();
		// HYPOTHESIS: the static pointer loaded before the assignment maps to ColorBlock.defaultColorBlock.
		resetButton.colors = ColorBlock.defaultColorBlock;
		resetButton.onClick.AddListener(() => onReset?.Invoke());
		ButtonHoverScale hoverScale = reset.AddComponent<ButtonHoverScale>();
		hoverScale.SetSelectable(resetButton);
		ButtonLabelDim.AddTo(resetButton);
		Text label = CreateLabel("Label", resetRect, resetFontSize, resetTextColor);
		label.alignment = TextAnchor.MiddleCenter;
		RectTransform labelRect = label.rectTransform;
		labelRect.anchorMin = Vector2.zero;
		labelRect.anchorMax = Vector2.one;
		labelRect.offsetMax = Vector2.zero;
		labelRect.offsetMin = Vector2.zero;
		LocalizedText localized = label.gameObject.AddComponent<LocalizedText>();
		localized.SetKey("sm_reset");
		SetHeaderTools(null);
	}

	private Text CreateLabel(string objectName, Transform parent, int fontSize, Color color)
	{
		GameObject go = new GameObject(objectName, typeof(RectTransform), typeof(Text));
		go.transform.SetParent(parent, false);
		Text text = go.GetComponent<Text>();
		text.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
		text.fontSize = fontSize;
		text.color = color;
		text.alignment = TextAnchor.MiddleLeft;
		text.horizontalOverflow = HorizontalWrapMode.Overflow;
		text.raycastTarget = false;
		return text;
	}
}
