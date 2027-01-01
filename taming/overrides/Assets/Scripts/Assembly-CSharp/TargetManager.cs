using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Events;
using UnityEngine.UI;

[ExecuteAlways]
[RequireComponent(typeof(Button))]
public class TargetManager : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	public enum LabelSide
	{
		Right,
		Left
	}

	private class StatusDot
	{
		public RectTransform rect;

		public Image image;

		public Color color;

		public bool on;

		public Text word;

		public Coroutine pop;
	}

	[Tooltip("e.g. shoulder, back, waist, butt. Matches the part column in MassageActions.csv and part_{key} in the text CSV")]
	[SerializeField]
	public string partKey;

	[Header("Part Label")]
	[SerializeField]
	private bool showLabel = true;

	[Tooltip("Which way the leader line goes from the target")]
	[SerializeField]
	private LabelSide labelSide;

	[Tooltip("How high the elbow of the leader line is above the target center")]
	[SerializeField]
	private float labelRise = 66f;

	[Tooltip("Horizontal distance from the target center to the elbow")]
	[SerializeField]
	private float labelReach = 64f;

	[Tooltip("Extra horizontal line before the name (pushes the name further out: right for Right, left for Left)")]
	[SerializeField]
	private float nameOffset;

	[SerializeField]
	private int labelFontSize = 30;

	[SerializeField]
	private float lineThickness = 3f;

	[Header("Part State Dot")]
	[Tooltip("Dot next to the name while the part is stiff (PartCondition)")]
	[SerializeField]
	private Color stiffColor;

	[Tooltip("Dot next to the name while the part hurts (PartCondition)")]
	[SerializeField]
	private Color painColor;

	[Header("Spin")]
	[Tooltip("Degrees per second the target circle spins (0 = no spin). The label does not spin")]
	[SerializeField]
	private float spinSpeed = 25f;

	[Header("Hover")]
	[Tooltip("Alpha of the target and its label when not hovered (1 when hovered)")]
	[SerializeField]
	private float idleAlpha = 0.6f;

	[SerializeField]
	private Color labelColor = Color.white;

	private CanvasGroup group;

	private RectTransform ring;

	private Image ringImage;

	private Color ringBaseColor;

	private readonly List<Image> lineImages = new List<Image>();

	private Color tintColor = Color.white;

	private float tintWeight;

	private Color tintTargetColor = Color.white;

	private float tintTargetWeight;

	private Coroutine fadeRoutine;

	private StatusDot stiffDot;

	private StatusDot painDot;

	private int shownPainSeconds = -1;

	private bool hovering;

	private CanvasGroup labelGroup;

	private readonly List<CanvasGroup> followGroups = new List<CanvasGroup>();

	private const string LabelName = "PartLabel";

	public RectTransform LabelRect
	{
		get
		{
			if (labelGroup == null)
			{
				return null;
			}
			return labelGroup.transform as RectTransform;
		}
	}

	public string PartKey => partKey;

	private void Awake()
	{
		if (!Application.isPlaying)
		{
			return;
		}
		RemovePreviewLabels();
		Button button = GetComponent<Button>();
		if (button != null)
		{
			button.onClick.AddListener(HandleClick);
		}
		group = GetComponent<CanvasGroup>();
		if (group == null)
		{
			group = base.gameObject.AddComponent<CanvasGroup>();
		}
		group.alpha = idleAlpha;
		BuildRing();
		if (showLabel)
		{
			GameObject label = BuildLabel();
			MoveOutOfMask(label);
		}
		PartCondition.OnChanged += HandleConditionChanged;
		LanguageManager.OnLanguageChanged += HandleLanguageChanged;
	}

	private void OnDestroy()
	{
		PartCondition.OnChanged -= HandleConditionChanged;
		LanguageManager.OnLanguageChanged -= HandleLanguageChanged;
		if (labelGroup != null)
		{
			UnityEngine.Object.Destroy(labelGroup.gameObject);
		}
	}

	private void MoveOutOfMask(GameObject label)
	{
		if (label == null)
		{
			return;
		}
		labelGroup = label.GetComponent<CanvasGroup>();
		RectMask2D mask = GetComponentInParent<RectMask2D>(true);
		if (mask == null)
		{
			return;
		}
		Transform maskTransform = mask.transform;
		if (maskTransform == null || maskTransform.parent == null)
		{
			return;
		}
		Transform contentRoot;
		Canvas canvas = GetComponentInParent<Canvas>(true);
		if (canvas != null && canvas.rootCanvas != null)
		{
			contentRoot = Letterbox16x9.ContentRoot(canvas.rootCanvas.transform);
		}
		else
		{
			contentRoot = maskTransform.root;
		}
		if (contentRoot == null)
		{
			return;
		}
		RectTransform layer = FindLayer(contentRoot) as RectTransform;
		if (layer == null)
		{
			Transform child = maskTransform;
			while (child.parent != null && child.parent != contentRoot)
			{
				child = child.parent;
			}
			Transform dialogue = contentRoot.Find("Dialogue");
			int index = ((dialogue != null) ? dialogue.GetSiblingIndex() : (child.GetSiblingIndex() + 1));
			GameObject layerGo = new GameObject("PartLabels", typeof(RectTransform));
			layer = layerGo.GetComponent<RectTransform>();
			layer.SetParent(contentRoot, false);
			layer.anchorMin = Vector2.zero;
			layer.anchorMax = Vector2.zero;
			layer.offsetMin = Vector2.zero;
			layer.offsetMax = Vector2.zero;
			layer.SetSiblingIndex(index);
		}
		for (Transform t = base.transform; t != null; t = t.parent)
		{
			if (layer.IsChildOf(t))
			{
				break;
			}
			CanvasGroup canvasGroup = t.GetComponent<CanvasGroup>();
			if (canvasGroup != null)
			{
				followGroups.Add(canvasGroup);
				if (canvasGroup.ignoreParentGroups)
				{
					break;
				}
			}
		}
		Transform labelTransform = label.transform;
		if (labelTransform == null)
		{
			return;
		}
		labelTransform.SetParent(layer, true);
		label.SetActive(isActiveAndEnabled);
	}

	private static Transform FindLayer(Transform root)
	{
		RectTransform[] rects = root.GetComponentsInChildren<RectTransform>(true);
		for (int i = 0; i < rects.Length; i++)
		{
			if (rects[i].name == "PartLabels")
			{
				return rects[i];
			}
		}
		return null;
	}

	private void LateUpdate()
	{
		if (!Application.isPlaying || labelGroup == null)
		{
			return;
		}
		if (followGroups == null || followGroups.Count == 0)
		{
			return;
		}
		Transform labelTransform = labelGroup.transform;
		labelTransform.position = base.transform.position;
		Vector3 lossy = base.transform.lossyScale;
		Transform parent = labelTransform.parent;
		if (parent == null)
		{
			return;
		}
		Vector3 parentLossy = parent.lossyScale;
		labelTransform.localScale = new Vector3(lossy.x / parentLossy.x, lossy.y / parentLossy.y, lossy.z / parentLossy.z);
		float alpha = 1f;
		foreach (CanvasGroup canvasGroup in followGroups)
		{
			if (canvasGroup != null)
			{
				alpha *= canvasGroup.alpha;
			}
		}
		labelGroup.alpha = alpha;
	}

	private void HandleLanguageChanged()
	{
		RefreshStatus(false);
	}

	private void Update()
	{
		if (!Application.isPlaying)
		{
			return;
		}
		if (ring != null && spinSpeed != 0f)
		{
			ring.Rotate(0f, 0f, spinSpeed * Time.deltaTime);
		}
		UpdateTint();
		if (stiffDot == null)
		{
			return;
		}
		if (stiffDot.on && stiffDot.pop == null)
		{
			float scale = 1f + 0.2f * Mathf.Sin(Time.time * 2.4f);
			stiffDot.rect.localScale = Vector3.one * scale;
		}
		if (painDot != null && painDot.on && painDot.pop == null)
		{
			float wave = Mathf.Max(0f, Mathf.Sin(Time.time * 7f));
			float scale = 1f + 0.15f * Mathf.Sqrt(wave);
			painDot.rect.localScale = Vector3.one * scale;
			if (hovering)
			{
				UpdateWord();
			}
		}
	}

	private void HandleConditionChanged(string part)
	{
		if (part == partKey)
		{
			RefreshStatus(true);
		}
	}

	private void RefreshStatus(bool animate)
	{
		if (stiffDot == null)
		{
			return;
		}
		bool stiff = PartCondition.Instance != null && PartCondition.Instance.IsStiff(partKey);
		SetDot(stiffDot, stiff, animate);
		bool pain = PartCondition.Instance != null && PartCondition.Instance.IsInPain(partKey);
		SetDot(painDot, pain, animate);
		Font font = LanguageManager.GetCurrentFont();
		if (font != null)
		{
			stiffDot.word.font = font;
			painDot.word.font = font;
		}
		shownPainSeconds = -1;
		UpdateWord();
		if (stiffDot.on || painDot.on)
		{
			tintTargetWeight = 1f;
			tintTargetColor = painDot.on ? painColor : stiffColor;
		}
		else
		{
			tintTargetWeight = 0f;
		}
		if (!animate)
		{
			tintWeight = tintTargetWeight;
			tintColor = tintTargetColor;
			ApplyTint();
		}
	}

	private void UpdateTint()
	{
		if (tintWeight == tintTargetWeight)
		{
			Color delta = tintColor - tintTargetColor;
			if (delta.r * delta.r + delta.g * delta.g + delta.b * delta.b + delta.a * delta.a < 1E-10f)
			{
				return;
			}
		}
		float step = Time.deltaTime / 0.3f;
		tintWeight = Mathf.MoveTowards(tintWeight, tintTargetWeight, step);
		tintColor.r = Mathf.MoveTowards(tintColor.r, tintTargetColor.r, step);
		tintColor.g = Mathf.MoveTowards(tintColor.g, tintTargetColor.g, step);
		tintColor.b = Mathf.MoveTowards(tintColor.b, tintTargetColor.b, step);
		tintColor.a = Mathf.MoveTowards(tintColor.a, tintTargetColor.a, step);
		ApplyTint();
	}

	private void ApplyTint()
	{
		float weight = Mathf.Clamp01(tintWeight);
		if (ringImage != null)
		{
			ringImage.color = Color.Lerp(ringBaseColor, tintColor, weight);
		}
		for (int i = 0; i < lineImages.Count; i++)
		{
			Image image = lineImages[i];
			if (image != null)
			{
				image.color = Mix(labelColor, weight);
			}
		}
	}

	private Color Mix(Color baseColor, float amount)
	{
		amount = Mathf.Clamp01(amount);
		Color result = Color.Lerp(baseColor, tintColor, amount);
		result.a = baseColor.a;
		return result;
	}

	private void SetDot(StatusDot dot, bool on, bool animate)
	{
		bool wasOn = dot.on;
		dot.on = on;
		if (!on)
		{
			if (animate && wasOn && isActiveAndEnabled)
			{
				dot.word.gameObject.SetActive(false);
				dot.pop = StartCoroutine(PopRoutine(dot));
				return;
			}
			if (dot.pop != null)
			{
				return;
			}
			dot.rect.gameObject.SetActive(false);
			dot.word.gameObject.SetActive(false);
			return;
		}
		if (dot.pop != null)
		{
			StopCoroutine(dot.pop);
		}
		dot.pop = null;
		dot.rect.localScale = Vector3.one;
		dot.image.color = dot.color;
		dot.rect.gameObject.SetActive(true);
	}

	private void StopPop(StatusDot dot)
	{
		if (dot.pop != null)
		{
			StopCoroutine(dot.pop);
		}
		dot.pop = null;
		dot.rect.localScale = Vector3.one;
		dot.image.color = dot.color;
	}

	private void UpdateWord()
	{
		if (stiffDot == null)
		{
			return;
		}
		if (stiffDot.word != null)
		{
			stiffDot.word.text = LanguageManager.GetText("part_state_stiff");
		}
		if (painDot == null)
		{
			return;
		}
		if (painDot.on && painDot.word != null && PartCondition.Instance != null)
		{
			float painRemaining = PartCondition.Instance.GetPainRemaining(partKey);
			int seconds = Mathf.CeilToInt(painRemaining);
			if (seconds != shownPainSeconds)
			{
				shownPainSeconds = seconds;
				int size = Mathf.RoundToInt(painDot.word.fontSize * 0.75f);
				painDot.word.text = string.Format("{0} <size={1}>[{2}:{3:00}]</size>", LanguageManager.GetText("part_state_pain"), size, seconds / 60, seconds % 60);
			}
		}
		ShowWords();
	}

	private void ShowWords()
	{
		if (stiffDot != null && stiffDot.word != null)
		{
			stiffDot.word.gameObject.SetActive(hovering && stiffDot.on);
		}
		if (painDot != null && painDot.word != null)
		{
			painDot.word.gameObject.SetActive(hovering && painDot.on);
		}
	}

	private IEnumerator PopRoutine(StatusDot dot)
	{
		float t = 0f;
		while (t < 0.45f)
		{
			float k = Mathf.Clamp01(t / 0.45f);
			dot.rect.localScale = Vector3.one * (1f - k);
			Color color = dot.color;
			color.a *= 1f - k;
			dot.image.color = color;
			yield return null;
			t += Time.deltaTime;
		}
		dot.pop = null;
		dot.rect.localScale = Vector3.one;
		dot.image.color = dot.color;
		dot.rect.gameObject.SetActive(false);
	}

	private void BuildRing()
	{
		Image source = GetComponent<Image>();
		if (source == null)
		{
			return;
		}
		GameObject ringGo = new GameObject("Ring", typeof(RectTransform), typeof(Image));
		ring = ringGo.GetComponent<RectTransform>();
		ring.SetParent(base.transform, false);
		ring.anchorMin = Vector2.zero;
		ring.anchorMax = Vector2.one;
		ring.offsetMin = Vector2.zero;
		ring.offsetMax = Vector2.zero;
		ringImage = ringGo.GetComponent<Image>();
		ringBaseColor = source.color;
		if (ringImage != null)
		{
			ringImage.sprite = source.sprite;
			ringImage.type = source.type;
			ringImage.preserveAspect = source.preserveAspect;
			ringImage.color = source.color;
			ringImage.raycastTarget = false;
			source.color = Color.clear;
			Button button = GetComponent<Button>();
			if (button != null)
			{
				button.targetGraphic = ringImage;
			}
		}
	}

	private void HandleClick()
	{
		ActionListPanel.Instance.ShowPart(partKey);
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		SetHover(true);
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		SetHover(false);
	}

	private void SetHover(bool hover)
	{
		hovering = hover;
		Fade(hover ? 1f : idleAlpha);
		if (stiffDot != null)
		{
			UpdateWord();
		}
	}

	private void OnDisable()
	{
		if (labelGroup != null && followGroups.Count > 0)
		{
			labelGroup.gameObject.SetActive(false);
		}
		if (group != null)
		{
			group.alpha = idleAlpha;
		}
		fadeRoutine = null;
		hovering = false;
		StatusDot[] dots = new StatusDot[2] { stiffDot, painDot };
		for (int i = 0; i < dots.Length; i++)
		{
			StatusDot dot = dots[i];
			if (dot == null)
			{
				continue;
			}
			dot.rect.localScale = Vector3.one;
			dot.image.color = dot.color;
			dot.rect.gameObject.SetActive(false);
			dot.word.gameObject.SetActive(false);
		}
	}

	private void OnEnable()
	{
		if (Application.isPlaying)
		{
			OnEnablePlaying();
			return;
		}
		GameObject label = BuildLabel();
		MoveOutOfMask(label);
	}

	private void OnEnablePlaying()
	{
		if (labelGroup != null && followGroups.Count > 0)
		{
			labelGroup.gameObject.SetActive(true);
			LateUpdate();
		}
		RefreshStatus(false);
	}

	private void RemovePreviewLabels()
	{
		Transform parent = base.transform;
		for (int i = parent.childCount - 1; i >= 0; i--)
		{
			GameObject gameObject = parent.GetChild(i).gameObject;
			if (gameObject.name != LabelName)
			{
				continue;
			}
			if ((gameObject.hideFlags & HideFlags.DontSave) == HideFlags.None)
			{
				continue;
			}
			if (Application.isPlaying)
			{
				UnityEngine.Object.Destroy(gameObject);
			}
			else
			{
				UnityEngine.Object.DestroyImmediate(gameObject);
			}
		}
	}

	private void Fade(float target)
	{
		if (isActiveAndEnabled)
		{
			if (fadeRoutine != null)
			{
				StopCoroutine(fadeRoutine);
			}
			fadeRoutine = StartCoroutine(FadeRoutine(target));
		}
	}

	private IEnumerator FadeRoutine(float target)
	{
		float start = group.alpha;
		float t = 0f;
		while (t < 0.12f)
		{
			group.alpha = Mathf.Lerp(start, target, Mathf.Clamp01(t / 0.12f));
			yield return null;
			t += Time.deltaTime;
		}
		group.alpha = target;
		fadeRoutine = null;
	}

	private GameObject BuildLabel()
	{
		float dir = (labelSide == LabelSide.Right) ? 1f : -1f;
		GameObject label = new GameObject(LabelName, typeof(RectTransform), typeof(CanvasGroup));
		RectTransform labelRect = label.GetComponent<RectTransform>();
		labelRect.SetParent(base.transform, false);
		labelRect.anchorMin = Vector2.zero;
		labelRect.anchorMax = Vector2.zero;
		labelRect.sizeDelta = Vector2.zero;
		labelRect.anchoredPosition = Vector2.zero;
		CanvasGroup canvasGroup = label.GetComponent<CanvasGroup>();
		canvasGroup.blocksRaycasts = false;
		canvasGroup.interactable = false;

		Vector2 elbow = new Vector2(dir * labelReach, labelRise);
		RectTransform slant = CreateLine(labelRect, "Slant");
		slant.pivot = new Vector2(0f, 0.5f);
		slant.anchoredPosition = Vector2.zero;
		float slantLength = Mathf.Sqrt(elbow.x * elbow.x + elbow.y * elbow.y);
		slant.sizeDelta = new Vector2(slantLength, lineThickness);
		slant.localRotation = Quaternion.Euler(0f, 0f, Mathf.Atan2(elbow.y, elbow.x) * Mathf.Rad2Deg);

		GameObject plateGo = new GameObject("NamePlate", typeof(RectTransform), typeof(HorizontalLayoutGroup), typeof(ContentSizeFitter));
		RectTransform plateRect = plateGo.GetComponent<RectTransform>();
		plateRect.SetParent(labelRect, false);
		plateRect.anchorMin = Vector2.zero;
		plateRect.anchorMax = Vector2.zero;
		plateRect.pivot = new Vector2((dir > 0f) ? 0f : 1f, 0.5f);
		plateRect.anchoredPosition = elbow;
		HorizontalLayoutGroup layout = plateGo.GetComponent<HorizontalLayoutGroup>();
		int padding = Mathf.RoundToInt(Mathf.Max(0f, nameOffset)) + 14;
		layout.padding = (dir > 0f) ? new RectOffset(padding, 14, 0, 0) : new RectOffset(14, padding, 0, 0);
		layout.spacing = 8f;
		layout.childAlignment = TextAnchor.MiddleCenter;
		layout.childControlWidth = true;
		layout.childControlHeight = true;
		layout.childForceExpandWidth = false;
		layout.childForceExpandHeight = false;
		ContentSizeFitter fitter = plateGo.GetComponent<ContentSizeFitter>();
		fitter.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
		fitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

		RectTransform line = CreateLine(plateRect, "Line");
		LayoutElement lineLayout = line.gameObject.AddComponent<LayoutElement>();
		lineLayout.ignoreLayout = true;
		float pivotX = (dir > 0f) ? 0f : 1f;
		line.anchorMin = new Vector2(pivotX, 0.5f);
		line.anchorMax = new Vector2(pivotX, 0.5f);
		line.pivot = new Vector2(pivotX, 0.5f);
		line.anchoredPosition = Vector2.zero;
		line.sizeDelta = new Vector2(Mathf.RoundToInt(Mathf.Max(0f, nameOffset)) + 14, lineThickness);

		GameObject nameGo = new GameObject("Name", typeof(RectTransform), typeof(Text));
		RectTransform nameRect = nameGo.GetComponent<RectTransform>();
		nameRect.SetParent(plateRect, false);
		Text nameText = nameGo.GetComponent<Text>();
		nameText.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
		nameText.fontSize = labelFontSize;
		nameText.color = labelColor;
		nameText.alignment = TextAnchor.LowerCenter;
		nameText.horizontalOverflow = HorizontalWrapMode.Overflow;
		nameText.raycastTarget = false;
		AddShadow(nameGo);

		if (!Application.isPlaying)
		{
			label.hideFlags |= HideFlags.DontSave;
			nameText.text = LanguageManager.GetText("part_" + partKey);
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				nameText.font = currentFont;
			}
		}
		else
		{
			LocalizedText localized = nameGo.AddComponent<LocalizedText>();
			localized.SetKey("part_" + partKey);
			BuildStatus(plateRect, dir);
		}
		return label;
	}

	private void BuildStatus(RectTransform plate, float dir)
	{
		stiffDot = CreateDot(plate, "Stiff", stiffColor);
		painDot = CreateDot(plate, "Pain", painColor);
		if (dir < 0f)
		{
			painDot.word.transform.SetAsFirstSibling();
			painDot.rect.SetAsFirstSibling();
			stiffDot.word.transform.SetAsFirstSibling();
			stiffDot.rect.SetAsFirstSibling();
		}
	}

	private StatusDot CreateDot(RectTransform plate, string name, Color color)
	{
		GameObject dotGo = new GameObject(name, typeof(RectTransform), typeof(Image), typeof(LayoutElement));
		dotGo.transform.SetParent(plate, false);
		float size = (float)labelFontSize * 0.5f;
		LayoutElement layout = dotGo.GetComponent<LayoutElement>();
		layout.minWidth = size;
		layout.preferredWidth = size;
		layout.minHeight = size;
		layout.preferredHeight = size;
		StatusDot dot = new StatusDot();
		dot.rect = dotGo.GetComponent<RectTransform>();
		dot.image = dotGo.GetComponent<Image>();
		dot.color = color;
		RoundedSprite.Apply(dot.image, size * 0.5f);
		dot.image.color = color;
		AddShadow(dotGo);

		GameObject wordGo = new GameObject(name + "Word", typeof(RectTransform), typeof(Text));
		wordGo.transform.SetParent(plate, false);
		Text word = wordGo.GetComponent<Text>();
		dot.word = word;
		word.fontSize = Mathf.RoundToInt((float)labelFontSize * 0.8f);
		word.supportRichText = true;
		word.color = color;
		word.alignment = TextAnchor.MiddleCenter;
		word.horizontalOverflow = HorizontalWrapMode.Overflow;
		word.raycastTarget = false;
		word.font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
		AddShadow(wordGo);

		dotGo.SetActive(false);
		wordGo.SetActive(false);
		return dot;
	}

	private RectTransform CreateLine(RectTransform parent, string name)
	{
		GameObject go = new GameObject(name, typeof(RectTransform), typeof(Image));
		RectTransform rect = go.GetComponent<RectTransform>();
		rect.SetParent(parent, false);
		rect.anchorMin = Vector2.zero;
		rect.anchorMax = Vector2.zero;
		Image image = go.GetComponent<Image>();
		image.color = labelColor;
		image.raycastTarget = false;
		if (Application.isPlaying)
		{
			lineImages.Add(image);
		}
		return rect;
	}

	private static void AddShadow(GameObject go)
	{
		Shadow shadow = go.AddComponent<Shadow>();
		shadow.effectColor = new Color(0f, 0f, 0f, 0.5f);
		shadow.effectDistance = new Vector2(1f, -1f);
	}
}
