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

		private bool isEnabled;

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

		public unsafe void SetEnabled(bool enabled)
		{
			//IL_0074: Expected VT, but got Ref
			//IL_00eb: Expected VT, but got Ref
			isEnabled = enabled;
			Color color2 = default;
			if (background != null)
			{
				Color color = ((!enabled) ? disabledBgColor : normalBgColor);
				background.color = (Color)(&color2);
				background.raycastTarget = enabled;
				color2 = color;
			}
			if (labelText != null)
			{
				if (enabled)
				{
				}
				labelText.color = (Color)(&color2);
			}
		}

		public unsafe void SetSelected(bool selected)
		{
			//IL_00c2: Expected VT, but got Ref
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
				if (selected)
				{
				}
				object obj = default;
				TweenerCore<Color, Color, ColorOptions> tweenerCore = background.DOColor((Color)(&obj), 0.1f);
				colorTween = tweenerCore;
			}
		}

		public void TriggerClick()
		{
			Action onClick = OnClick;
			if (OnClick != null)
			{
				IntPtr invoke_impl = ((Delegate)onClick).invoke_impl;
				IntPtr method = ((Delegate)onClick).method;
				IntPtr method_code = ((Delegate)onClick).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v12 @ rax_v1 (System.IntPtr) (should have been resolved before IL gen)");
			}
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
				Action value = RefreshLabel;
				LangManager.Instance.OnLanguageChanged -= value;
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
				Action value = RefreshLabel;
				LangManager.Instance.OnLanguageChanged -= value;
				Action value2 = RefreshLabel;
				LangManager.Instance.OnLanguageChanged += value2;
			}
		}

		public ChoiceButton()
		{
			//IL_0012: Expected VT, but got I
			//IL_002f: Expected VT, but got I
			//IL_0041: Expected VT, but got I
			//IL_0053: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DE0]");
			normalBgColor = (Color)0;
			isEnabled = true;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44E10]");
			selectedBgColor = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DD0]");
			disabledBgColor = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44E80]");
			disabledTextColor = (Color)0;
		}
	}
}
