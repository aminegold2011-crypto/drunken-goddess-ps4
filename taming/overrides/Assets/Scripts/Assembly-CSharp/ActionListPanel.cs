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

	[SerializeField]
	private Color partNameColor = new Color(1f, 0.92f, 0.78f, 1f);

	[SerializeField]
	private Color levelColor = new Color(0.75f, 0.75f, 0.75f, 1f);

	[SerializeField]
	private Vector2 gaugeSize = new Vector2(140f, 16f);

	[SerializeField]
	private Color gaugeBackColor = new Color(0.15f, 0.15f, 0.15f, 0.8f);

	[SerializeField]
	private Color gaugeFillColor = new Color(1f, 0.55f, 0.65f, 1f);

	[SerializeField]
	private float headerBottomSpacing = 10f;

	[Header("Header Tools (SM list)")]
	[SerializeField]
	private Color dividerColor = new Color(1f, 1f, 1f, 0.2f);

	[SerializeField]
	private float dividerThickness = 2f;

	[SerializeField]
	private Vector2 resetButtonSize = new Vector2(86f, 34f);

	[SerializeField]
	private int resetFontSize = 18;

	[SerializeField]
	private Color resetButtonColor = new Color(0.35f, 0.25f, 0.25f, 1f);

	[SerializeField]
	private Color resetTextColor = Color.white;

	[Header("Footer Button (SM list)")]
	[SerializeField]
	private Vector2 footerButtonSize = new Vector2(140f, 46f);

	[Tooltip("Distance from the bottom-right corner of the list box")]
	[SerializeField]
	private Vector2 footerMargin = new Vector2(16f, 16f);

	[SerializeField]
	private int footerFontSize = 24;

	[SerializeField]
	private Color footerButtonColor = new Color(0.9f, 0.45f, 0.55f, 1f);

	[SerializeField]
	private Color footerTextColor = Color.white;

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

	public RectTransform ContentRect
	{
		get
		{
			if (content != null)
			{
				return content.transform as RectTransform;
			}
			return null;
		}
	}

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
		if (currentPart != partKey)
		{
			content.SetActive(true);
			ClearEntries();
			string currentPosePath = bodyPoseController.CurrentPosePath;
			List<MassageActionInfo> actions = MassageActionTable.GetActions(currentPosePath, partKey);
			if (actions.Count == 0)
			{
				Debug.LogWarning("[ActionListPanel] No actions for part '" + partKey + "' in pose " + currentPosePath + ". Check the target's Part Key or MassageActions.csv.");
			}
			bool isSelf = partKey == "self";
			int unlockedLevel = isSelf ? 0 : MassageStateManager.Instance.State.GetUnlockedLevel(partKey);
			foreach (MassageActionInfo info in actions)
			{
				bool unlockedByM = isSelf ? DataManager.instance.nowPlayer.m >= info.unlockM : info.number <= unlockedLevel;
				bool interactable = unlockedByM && !info.DemoLocked;
				bool isNew = !isSelf && interactable && MassageStateManager.Instance.State.IsNewAction(partKey, info.number);
				ActionEntryButton button = Instantiate(entryPrefab, entryContainer);
				if (isNew)
				{
					button.Setup(info.key, interactable, info.level, partKey, info.number, info.DemoLocked);
				}
				else
				{
					button.Setup(info.key, interactable, info.level);
				}
			}
			partName.SetKey("part_" + partKey, "");
			partName.GetComponent<Text>().color = partNameColor;
			levelLabel.gameObject.SetActive(!isSelf);
			expGauge.SetActive(!isSelf);
			SetHeaderTools(null);
			if (footerButton != null)
			{
				onFooter = null;
				footerButton.gameObject.SetActive(false);
			}
			if (!isSelf)
			{
				RefreshLevel(partKey);
			}
			currentPart = partKey;
		}
		else
		{
			Hide();
		}
	}

	public void ShowCustomEntries(string titleKey, List<CustomEntry> items, Color? titleColor = null, Action onReset = null)
	{
		content.SetActive(true);
		ClearEntries();
		foreach (CustomEntry item in items)
		{
			if (item.spaceBefore)
			{
				AddEntrySpacer();
			}
			ActionEntryButton button = Instantiate(entryPrefab, entryContainer);
			button.SetupCustom(item.key, item.onClick, item.interactable, item.suffix, item.onPress, item.onRelease);
		}
		partName.SetKey(titleKey, "");
		partName.GetComponent<Text>().color = titleColor ?? partNameColor;
		levelLabel.gameObject.SetActive(false);
		expGauge.SetActive(false);
		SetHeaderTools(onReset);
		if (footerButton != null)
		{
			onFooter = null;
			footerButton.gameObject.SetActive(false);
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
				footerLabel.SetKey(key, "");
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
		GameObject footerObj = new GameObject("FooterButton", typeof(RectTransform), typeof(Image), typeof(Button), typeof(LayoutElement));
		footerObj.GetComponent<LayoutElement>().ignoreLayout = true;
		RectTransform footerRect = footerObj.transform as RectTransform;
		footerRect.SetParent(content.transform, false);
		footerRect.anchorMin = new Vector2(1f, 0f);
		footerRect.anchorMax = new Vector2(1f, 0f);
		footerRect.pivot = new Vector2(1f, 0f);
		footerRect.sizeDelta = footerButtonSize;
		footerRect.anchoredPosition = new Vector2(-footerMargin.x, footerMargin.y);
		Image footerImage = footerObj.GetComponent<Image>();
		RoundedSprite.Apply(footerImage, footerButtonSize.y * 0.5f);
		footerImage.color = footerButtonColor;
		footerButton = footerObj.GetComponent<Button>();
		footerButton.colors = ColorBlock.defaultColorBlock;
		footerButton.onClick.AddListener(delegate
		{
			onFooter?.Invoke();
		});
		ButtonHoverScale hoverScale = footerObj.AddComponent<ButtonHoverScale>();
		hoverScale.selectable = footerButton;
		ButtonLabelDim.AddTo(footerButton);
		Text label = CreateLabel("Label", footerRect, footerFontSize, footerTextColor);
		label.alignment = TextAnchor.MiddleCenter;
		label.fontStyle = FontStyle.Bold;
		RectTransform labelRect = label.rectTransform;
		labelRect.anchorMin = Vector2.zero;
		labelRect.anchorMax = Vector2.one;
		labelRect.offsetMin = Vector2.zero;
		labelRect.offsetMax = Vector2.zero;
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
			content.SetActive(false);
		}
	}

	private void RefreshLevel(string partKey)
	{
		int level = MassageProgress.GetLevel(partKey);
		string format = MassageProgress.IsMaxLevel(partKey) ? "Lv.{0} MAX" : "Lv.{0}";
		levelLabel.text = string.Format(format, level);
		Font currentFont = LanguageManager.GetCurrentFont();
		if (currentFont != null)
		{
			levelLabel.font = currentFont;
		}
		int expToNext = MassageProgress.GetExpToNext(partKey);
		float ratio;
		if (expToNext > 0)
		{
			int exp = MassageProgress.GetExp(partKey);
			ratio = exp / expToNext;
		}
		else
		{
			ratio = 1f;
		}
		expFill.rectTransform.anchorMax = new Vector2(ratio, 1f);
		expFill.enabled = ratio > 0f;
	}

	private void ClearEntries()
	{
		ActionEntryButton[] entries = entryContainer.GetComponentsInChildren<ActionEntryButton>(true);
		foreach (ActionEntryButton entry in entries)
		{
			entry.gameObject.SetActive(false);
			Destroy(entry.gameObject);
		}
		foreach (GameObject spacer in entrySpacers)
		{
			spacer.SetActive(false);
			Destroy(spacer);
		}
		entrySpacers.Clear();
	}

	private void AddEntrySpacer()
	{
		RectTransform prefabRect = entryPrefab.transform as RectTransform;
		float height = prefabRect.rect.height * 0.5f;
		GameObject spacer = new GameObject("EntrySpacer", typeof(RectTransform), typeof(LayoutElement));
		spacer.transform.SetParent(entryContainer, false);
		spacer.GetComponent<RectTransform>().sizeDelta = new Vector2(0f, height);
		LayoutElement spacerLayout = spacer.GetComponent<LayoutElement>();
		spacerLayout.preferredHeight = height;
		spacerLayout.minHeight = height;
		spacerLayout.flexibleHeight = 0f;
		entrySpacers.Add(spacer);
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
		float headerHeight = headerFontSize * 1.6f;
		RectTransform headerRect = header.GetComponent<RectTransform>();
		headerRect.sizeDelta = new Vector2(headerWidth, headerHeight);
		LayoutElement headerLayout = header.GetComponent<LayoutElement>();
		headerLayout.preferredWidth = headerWidth;
		headerLayout.preferredHeight = headerHeight;
		Text partText = CreateLabel("PartName", header.transform, headerFontSize, partNameColor);
		partName = partText.gameObject.AddComponent<LocalizedText>();
		levelLabel = CreateLabel("Level", header.transform, levelFontSize, levelColor);
		GameObject gaugeObj = new GameObject("ExpGauge", typeof(RectTransform), typeof(Image), typeof(LayoutElement));
		gaugeObj.transform.SetParent(header.transform, false);
		expGauge = gaugeObj;
		Image gaugeImage = gaugeObj.GetComponent<Image>();
		gaugeImage.color = gaugeBackColor;
		gaugeImage.raycastTarget = false;
		LayoutElement gaugeLayout = gaugeObj.GetComponent<LayoutElement>();
		gaugeLayout.preferredWidth = gaugeSize.x;
		gaugeLayout.preferredHeight = gaugeSize.y;
		GameObject fillArea = new GameObject("FillArea", typeof(RectTransform));
		fillArea.transform.SetParent(gaugeObj.transform, false);
		RectTransform fillAreaRect = fillArea.GetComponent<RectTransform>();
		fillAreaRect.anchorMin = Vector2.zero;
		fillAreaRect.anchorMax = Vector2.one;
		fillAreaRect.offsetMin = Vector2.zero;
		fillAreaRect.offsetMax = Vector2.zero;
		GameObject fillObj = new GameObject("Fill", typeof(RectTransform), typeof(Image));
		fillObj.transform.SetParent(fillArea.transform, false);
		expFill = fillObj.GetComponent<Image>();
		expFill.color = gaugeFillColor;
		expFill.raycastTarget = false;
		RectTransform fillRect = expFill.rectTransform;
		fillRect.anchorMin = Vector2.zero;
		fillRect.anchorMax = Vector2.one;
		fillRect.offsetMin = Vector2.zero;
		fillRect.offsetMax = Vector2.zero;
		BuildHeaderTools(header.transform, headerHeight);
		GameObject headerSpacer = new GameObject("HeaderSpacer", typeof(RectTransform), typeof(LayoutElement));
		headerSpacer.transform.SetParent(entryContainer, false);
		headerSpacer.transform.SetSiblingIndex(1);
		headerSpacer.GetComponent<RectTransform>().sizeDelta = Vector2.zero;
		LayoutElement spacerLayout = headerSpacer.GetComponent<LayoutElement>();
		spacerLayout.preferredHeight = headerBottomSpacing;
		spacerLayout.minHeight = headerBottomSpacing;
		spacerLayout.flexibleHeight = 0f;
	}

	private void BuildHeaderTools(Transform row, float headerHeight)
	{
		divider = new GameObject("Divider", typeof(RectTransform), typeof(Image), typeof(LayoutElement));
		divider.GetComponent<LayoutElement>().ignoreLayout = true;
		RectTransform dividerRect = divider.transform as RectTransform;
		dividerRect.SetParent(row, false);
		dividerRect.anchorMin = new Vector2(1f, 0.5f);
		dividerRect.anchorMax = new Vector2(1f, 0.5f);
		dividerRect.pivot = new Vector2(0.5f, 0.5f);
		dividerRect.sizeDelta = new Vector2(dividerThickness, headerHeight);
		float dividerOffset = headerBottomSpacing * 0.5f + dividerThickness * 0.5f;
		dividerRect.anchoredPosition = new Vector2(-(resetButtonSize.x + dividerOffset), 0f);
		Image dividerImage = divider.GetComponent<Image>();
		dividerImage.color = dividerColor;
		dividerImage.raycastTarget = false;
		GameObject resetObj = new GameObject("ResetButton", typeof(RectTransform), typeof(Image), typeof(Button), typeof(LayoutElement));
		resetObj.GetComponent<LayoutElement>().ignoreLayout = true;
		RectTransform resetRect = resetObj.transform as RectTransform;
		resetRect.SetParent(row, false);
		resetRect.anchorMin = new Vector2(1f, 0.5f);
		resetRect.anchorMax = new Vector2(1f, 0.5f);
		resetRect.pivot = new Vector2(1f, 0.5f);
		resetRect.sizeDelta = resetButtonSize;
		resetRect.anchoredPosition = Vector2.zero;
		Image resetImage = resetObj.GetComponent<Image>();
		RoundedSprite.Apply(resetImage, resetButtonSize.y * 0.5f);
		resetImage.color = resetButtonColor;
		resetButton = resetObj.GetComponent<Button>();
		resetButton.colors = ColorBlock.defaultColorBlock;
		resetButton.onClick.AddListener(delegate
		{
			onReset?.Invoke();
		});
		ButtonHoverScale hoverScale = resetObj.AddComponent<ButtonHoverScale>();
		hoverScale.selectable = resetButton;
		ButtonLabelDim.AddTo(resetButton);
		Text label = CreateLabel("Label", resetRect, resetFontSize, resetTextColor);
		label.alignment = TextAnchor.MiddleCenter;
		RectTransform labelRect = label.rectTransform;
		labelRect.anchorMin = Vector2.zero;
		labelRect.anchorMax = Vector2.one;
		labelRect.offsetMin = Vector2.zero;
		labelRect.offsetMax = Vector2.zero;
		LocalizedText localized = label.gameObject.AddComponent<LocalizedText>();
		localized.SetKey("sm_reset");
		SetHeaderTools(null);
	}

	private Text CreateLabel(string objectName, Transform parent, int fontSize, Color color)
	{
		GameObject labelObj = new GameObject(objectName, typeof(RectTransform), typeof(Text));
		labelObj.transform.SetParent(parent, false);
		Text component = labelObj.GetComponent<Text>();
		component.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
		component.fontSize = fontSize;
		component.color = color;
		component.alignment = TextAnchor.MiddleLeft;
		component.horizontalOverflow = HorizontalWrapMode.Overflow;
		component.raycastTarget = false;
		return component;
	}
}
