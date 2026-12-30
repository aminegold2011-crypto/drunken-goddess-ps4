using System;
using Cpp2ILInjected;
using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using Reception.Controllers;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class ChoiceButton : MonoBehaviour
	{
		public Image background;

		public Text labelText;

		public Color normalBgColor;

		public Color selectedBgColor;

		public Color disabledBgColor;

		public Color disabledTextColor;

		private bool isEnabled = true;

		public Action OnClick;

		private string labelKey;

		private bool isSelected;

		private Tween colorTween;

		public bool IsEnabled()
		{
			return isEnabled;
		}

		public void SetLabel(string key)
		{
			labelKey = key;
			RefreshLabel();
			TrySubscribe();
		}

		public void SetLabelText(string text)
		{
			labelKey = null;
			if (labelText != null)
			{
				labelText.text = text;
			}
			TrySubscribe();
		}

		public void SetEnabled(bool enabled)
		{
			isEnabled = enabled;
			if (background != null)
			{
				Color color = ((!enabled) ? disabledBgColor : normalBgColor);
				background.color = color;
				background.raycastTarget = enabled;
			}
			if (labelText != null)
			{
				labelText.color = ((!enabled) ? disabledTextColor : Color.white);
			}
		}

		public void SetSelected(bool selected)
		{
			if (isSelected == selected)
			{
				return;
			}
			isSelected = selected;
			if (colorTween != null)
			{
				colorTween.Kill();
			}
			if (background != null)
			{
				Color color = ((!selected) ? normalBgColor : selectedBgColor);
				colorTween = background.DOColor(color, 0.1f);
			}
		}

		public void TriggerClick()
		{
			OnClick?.Invoke();
		}

		private void RefreshLabel()
		{
			if (labelText != null && !string.IsNullOrEmpty(labelKey))
			{
				string text = LangManager.T(labelKey);
				labelText.text = text;
			}
		}

		private void OnEnable()
		{
			RefreshLabel();
			TrySubscribe();
		}

		private void OnDisable()
		{
			if (LangManager.Instance != null)
			{
				LangManager.Instance.OnLanguageChanged -= RefreshLabel;
			}
		}

		private void OnDestroy()
		{
			if (colorTween != null)
			{
				colorTween.Kill();
			}
		}

		private void TrySubscribe()
		{
			if (LangManager.Instance != null)
			{
				LangManager.Instance.OnLanguageChanged -= RefreshLabel;
				LangManager.Instance.OnLanguageChanged += RefreshLabel;
			}
		}
	}
}
