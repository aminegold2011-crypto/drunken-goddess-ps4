using System;
using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using Reception.Controllers;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class CommandButton : MonoBehaviour
	{
		[Header("Visual Components")]
		public Image background;

		public Text labelText;

		public Text costText;

		public GameObject arrowIndicator;

		[Header("Selection Style")]
		public Color normalBgColor;

		public Color selectedBgColor;

		[Tooltip("Button content wrapper - only this moves right when selected. No movement if unassigned")]
		public RectTransform contentRoot;

		public float selectedShiftX;

		public float shiftDuration;

		public Action OnClick;

		private RectTransform rt;

		private Vector2 baseAnchoredPos;

		public bool isSelected;

		private Tween shiftTween;

		private Tween colorTween;

		public bool hasAppliedOnce;

		public string LabelKey { get; private set; }

		public int CostSeconds { get; private set; }

		public bool IsContinuous { get; private set; }

		private void Awake()
		{
			RectTransform component = GetComponent<RectTransform>();
			rt = component;
		}

		private void OnEnable()
		{
			RefreshLabels();
			TrySubscribeLanguageEvent();
		}

		private void OnDisable()
		{
			if (LangManager.Instance != null)
			{
				Action value = RefreshLabels;
				LangManager.Instance.OnLanguageChanged -= value;
			}
		}

		private void Start()
		{
			RefreshLabels();
			TrySubscribeLanguageEvent();
		}

		private void TrySubscribeLanguageEvent()
		{
			if (LangManager.Instance != null)
			{
				Action value = RefreshLabels;
				LangManager.Instance.OnLanguageChanged -= value;
				Action value2 = RefreshLabels;
				LangManager.Instance.OnLanguageChanged += value2;
			}
		}

		public void SetData(string labelKey, int costSeconds, bool isContinuous = false)
		{
			LabelKey = labelKey;
			CostSeconds = costSeconds;
			IsContinuous = isContinuous;
			RefreshLabels();
		}

		public void RefreshLabels()
		{
			if (labelText != null && !string.IsNullOrEmpty(LabelKey))
			{
				labelText.text = LangManager.T(LabelKey);
			}
			if (costText == null)
			{
				return;
			}
			if (!IsContinuous)
			{
				if (CostSeconds <= 0)
				{
					costText.text = string.Empty;
				}
				else
				{
					costText.text = string.Format("{0}{1}", CostSeconds, LangManager.T("ui.seconds_suffix"));
				}
			}
			else
			{
				costText.text = LangManager.T("ui.cost.continuous");
			}
			if (CostSeconds <= 0 && !IsContinuous)
			{
				return;
			}
			string fontName = ((costText.font != null) ? costText.font.name : "none");
			RectTransform costRt = (RectTransform)costText.transform;
			Vector2 rectValue = costRt.rect.size;
			Debug.Log(string.Format("[CostDiag] {0}: text='{1}' active={2}/{3} enabled={4} font={5} alpha={6:F2} rect={7}", LabelKey, costText.text, costText.gameObject.activeInHierarchy, costText.gameObject.activeSelf, costText.enabled, fontName, costText.color.a, rectValue));
		}

		public void SetSelected(bool selected)
		{
			bool instant = !hasAppliedOnce;
			hasAppliedOnce = true;
			if (isSelected != selected || !hasAppliedOnce)
			{
				isSelected = selected;
				ApplyVisual(selected, instant);
			}
		}

		public void ApplyVisual(bool selected, bool instant)
		{
			if (arrowIndicator != null)
			{
				arrowIndicator.SetActive(selected);
			}
			if (contentRoot != null)
			{
				if (shiftTween != null)
				{
					shiftTween.Kill();
				}
				float endValue = (selected ? selectedShiftX : 0f);
				if (!instant)
				{
					DOGetter<float> getter = () => contentRoot.anchoredPosition.x;
					DOSetter<float> setter = delegate(float x)
					{
						Vector2 anchoredPosition = contentRoot.anchoredPosition;
						contentRoot.anchoredPosition = new Vector2(x, anchoredPosition.y);
					};
					TweenerCore<float, float, FloatOptions> t = DOTween.To(getter, setter, endValue, shiftDuration);
					TweenerCore<float, float, FloatOptions> tweenerCore = t.SetEase(Ease.OutQuad);
					shiftTween = tweenerCore;
				}
				else
				{
					Vector2 anchoredPosition = contentRoot.anchoredPosition;
					contentRoot.anchoredPosition = new Vector2(endValue, anchoredPosition.y);
				}
			}
			if (colorTween != null)
			{
				colorTween.Kill();
			}
			if (background != null)
			{
				Color target = (selected ? selectedBgColor : normalBgColor);
				if (!instant)
				{
					// Recovered IL binds the Image.DOColor extension (firstpass module,
					// not present in the reference set); DOTween.To is the same core
					// colour tweener the extension wraps.
					TweenerCore<Color, Color, ColorOptions> tweenerCore2 = DOTween.To(() => background.color, delegate(Color c)
					{
						background.color = c;
					}, target, shiftDuration);
					colorTween = tweenerCore2;
				}
				else
				{
					background.color = target;
				}
			}
		}

		public void TriggerClick()
		{
			Action onClick = OnClick;
			if (OnClick != null)
			{
				onClick();
			}
		}

		private void OnDestroy()
		{
			if (shiftTween != null)
			{
				shiftTween.Kill();
			}
			if (colorTween != null)
			{
				colorTween.Kill();
			}
		}

		public CommandButton()
		{
			// IL ctor initialises normalBgColor / selectedBgColor from lost
			// constant structs (unmanaged memory load 181F44DE0 / 181F44E00).
			// Both fields are public Unity-serialized fields, so the prefab
			// supplies the real values; only the scalar defaults survived in IL.
			selectedShiftX = 8f;
			shiftDuration = 0.1f;
		}
	}
}
