using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using Reception.Controllers;
using Reception.Utils;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class ChoiceUI : MonoBehaviour
	{
		[Header("Setup")]
		public RectTransform panel;

		public Text titleText;

		public RectTransform buttonContainer;

		public GameObject buttonTemplate;

		private List<ChoiceButton> activeButtons;

		private int selectedIndex;

		private Action<int> onSelected;

		private bool isActive;

		public static ChoiceUI Instance { get; private set; }

		public bool IsActive => isActive;

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				GameObject obj = base.gameObject;
				UnityEngine.Object.Destroy(obj);
				return;
			}
			Instance = this;
			if (buttonTemplate != null)
			{
				buttonTemplate.SetActive(value: false);
			}
			if (panel != null)
			{
				GameObject gameObject = panel.gameObject;
				gameObject.SetActive(value: false);
			}
		}

		private void Update()
		{
			//IL_0154: Expected I4, but got I8
			if (!isActive)
			{
				return;
			}
			if (!Input.GetKeyDown(KeyCode.LeftArrow))
			{
				if (!Input.GetKeyDown(KeyCode.RightArrow))
				{
					if ((!Input.GetKeyDown(KeyCode.Return) && !Input.GetKeyDown(KeyCode.KeypadEnter) && !Input.GetKeyDown(KeyCode.Z)) || selectedIndex < 0)
					{
						return;
					}
					List<ChoiceButton> list = activeButtons;
					if (selectedIndex < list._size)
					{
						ChoiceButton choiceButton = activeButtons[selectedIndex];
						if (choiceButton.isEnabled)
						{
							OnButtonClicked(selectedIndex);
						}
					}
				}
				else
				{
					Move(1);
				}
			}
			else
			{
				Move(-1);
			}
		}

		public void ShowChoice(string titleKey, string[] labelKeys, Action<int> onSelectedCallback)
		{
			//IL_00ed: Expected I, but got Obj
			//IL_00fd: Expected Obj, but got I
			if (!(panel != null) || !(buttonTemplate != null))
			{
				return;
			}
			if (titleKey == "choice.strain.title" && (object)ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.PlayReactionStrainPanel();
			}
			ClearButtons();
			Action<int> action = default;
			onSelected = action;
			if (titleText != null)
			{
				Text text = titleText;
				string text2 = LangManager.T(titleKey);
				nint num = (nint)text;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v486 @ r8_v17 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
				action = (Action<int>)0;
				text.text = text2;
			}
			int num2 = 0;
			for (int num3 = 0; num3 < labelKeys.Length; num3 = num2)
			{
				GameObject gameObject = UnityEngine.Object.Instantiate(buttonTemplate, buttonContainer);
				gameObject.SetActive(value: true);
				ChoiceButton component = gameObject.GetComponent<ChoiceButton>();
				if (component != null)
				{
					component.labelKey = labelKeys[num2];
					component.RefreshLabel();
					component.TrySubscribe();
					int captured = num2;
					Action onClick = () =>
					{
						OnButtonClicked(captured);
					};
					component.OnClick = onClick;
					activeButtons.Add(component);
					action = null;
				}
				num2++;
			}
			selectedIndex = 0;
			ApplySelection();
			GameObject gameObject2 = panel.gameObject;
			gameObject2.SetActive(value: true);
			isActive = true;
		}

		public void Hide()
		{
			isActive = false;
			if (panel != null)
			{
				GameObject gameObject = panel.gameObject;
				gameObject.SetActive(value: false);
			}
			ClearButtons();
			onSelected = null;
		}

		private unsafe void ClearButtons()
		{
			//IL_00ec: Expected I4, but got Obj
			//IL_00ec: Expected Obj, but got I
			bool flag = activeButtons == null;
			ChoiceUI choiceUI = this;
			if (!flag)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				UnityEngine.Object obj = default;
				while (enumerator.MoveNext())
				{
					if (obj != null)
					{
						if ((object)obj == null)
						{
							throw new NullReferenceException();
						}
						GameObject obj2 = ((Component)obj).gameObject;
						UnityEngine.Object.Destroy(obj2);
					}
				}
				((List<ChoiceButton>.Enumerator*)(&enumerator))->Dispose();
				choiceUI = (ChoiceUI)(object)activeButtons;
				if (activeButtons != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v77 @ rcx_v3 (Reception.UI.ChoiceUI)+1C]");
					_ = (nint)0 + (nint)1;
					((MonoBehaviour)choiceUI).m_CancellationTokenSource = null;
					if ((nint)((MonoBehaviour)choiceUI).m_CancellationTokenSource > 0)
					{
						Array.Clear((Array)(nint)((UnityEngine.Object)choiceUI).m_CachedPtr, 0, (int)((MonoBehaviour)choiceUI).m_CancellationTokenSource);
					}
					return;
				}
			}
			throw new NullReferenceException();
		}

		private void Move(int delta)
		{
			//IL_0051: Expected Obj, but got I4
			//IL_0123: Expected Obj, but got I4
			//IL_012b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0130: Expected Obj, but got Unknown
			//IL_013d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0142: Expected I4, but got Unknown
			//IL_00a5: Unknown result type (might be due to invalid IL or missing references)
			//IL_00aa: Expected Obj, but got Unknown
			List<ChoiceButton> list = activeButtons;
			if (list._size == 0)
			{
				return;
			}
			int num = selectedIndex;
			bool flag = list._size <= 0;
			object obj = 0;
			if (!flag)
			{
				bool flag2;
				do
				{
					object obj2 = num + list._size;
					object obj3 = obj2 + delta;
					int num2 = obj3 % list._size;
					ChoiceButton choiceButton = activeButtons[num2];
					if (!choiceButton.isEnabled)
					{
						obj++;
						flag2 = (nint)obj < list._size;
						num = num2;
						continue;
					}
					selectedIndex = num2;
					break;
				}
				while (flag2);
			}
			ApplySelection();
			if ((object)SfxManager.Instance != null)
			{
				SfxManager.Instance.PlayCursor();
			}
		}

		private void Confirm()
		{
			if (selectedIndex < 0)
			{
				return;
			}
			List<ChoiceButton> list = activeButtons;
			if (selectedIndex < list._size)
			{
				ChoiceButton choiceButton = activeButtons[selectedIndex];
				if (choiceButton.isEnabled)
				{
					OnButtonClicked(selectedIndex);
				}
			}
		}

		private void OnButtonClicked(int index)
		{
			if (index < 0)
			{
				return;
			}
			List<ChoiceButton> list = activeButtons;
			if (index >= list._size)
			{
				return;
			}
			ChoiceButton choiceButton = list[index];
			if (choiceButton.isEnabled)
			{
				if (selectedIndex != index)
				{
					selectedIndex = index;
					ApplySelection();
				}
				if ((object)SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayConfirm();
				}
				Action<int> action = onSelected;
				isActive = false;
				if (panel != null)
				{
					GameObject gameObject = panel.gameObject;
					gameObject.SetActive(value: false);
				}
				ClearButtons();
				onSelected = null;
				if (onSelected != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v111 @ rsi_v5 (System.Action`1<System.Int32>)+18] (should have been resolved before IL gen)");
				}
			}
		}

		private unsafe void ApplySelection()
		{
			//IL_0043: Expected Obj, but got I4
			//IL_016e: Expected VT, but got Ref
			List<ChoiceButton> list = activeButtons;
			int num = 0;
			Color color = default;
			for (int num2 = 0; num2 < list._size; num2 = num)
			{
				ChoiceButton choiceButton = activeButtons[num];
				object obj = num - selectedIndex;
				bool flag = obj == null;
				if (choiceButton.isSelected != flag)
				{
					choiceButton.isSelected = flag;
					if (choiceButton.colorTween != null)
					{
						choiceButton.colorTween.Kill();
					}
					if (choiceButton.background != null)
					{
						if (num == selectedIndex)
						{
						}
						TweenerCore<Color, Color, ColorOptions> colorTween = choiceButton.background.DOColor((Color)(&color), 0.1f);
						choiceButton.colorTween = colorTween;
					}
				}
				list = activeButtons;
				num++;
			}
		}

		public unsafe void ShowChoiceItems(string titleKey, ChoiceItem[] items, Action<int> onSelectedCallback)
		{
			//IL_00ae: Expected I, but got Obj
			//IL_00be: Expected Obj, but got I
			//IL_0239: Expected Obj, but got I4
			//IL_017f: Expected Obj, but got Ref
			//IL_0191: Expected Obj, but got I4
			if (!(panel != null) || !(buttonTemplate != null))
			{
				return;
			}
			ClearButtons();
			Action<int> action = default;
			onSelected = action;
			if (titleText != null)
			{
				Text text = titleText;
				string text2 = LangManager.T(titleKey);
				nint num = (nint)text;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v539 @ r8_v21 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
				action = (Action<int>)0;
				text.text = text2;
			}
			int num2 = 0;
			int num3 = 0;
			while (num2 < items.Length)
			{
				GameObject gameObject = UnityEngine.Object.Instantiate(buttonTemplate, buttonContainer);
				gameObject.SetActive(value: true);
				ChoiceButton component = gameObject.GetComponent<ChoiceButton>();
				if (component != null)
				{
					component.SetLabelText((string)System.Runtime.CompilerServices.Unsafe.AsPointer(ref items[num3]));
					object obj = num3 + num3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [items @ r8 (Reception.UI.ChoiceItem[])+28+v760 @ rdx_v30*8]");
					component.SetEnabled(enabled: false);
					int captured = num3;
					Action onClick = () =>
					{
						OnButtonClicked(captured);
					};
					component.OnClick = onClick;
					activeButtons.Add(component);
					action = null;
				}
				num3++;
				num2 = num3;
			}
			selectedIndex = 0;
			for (int num4 = 0; num4 < items.Length; num4++)
			{
				object obj2 = num4 + num4;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [items @ r8 (Reception.UI.ChoiceItem[])+28+v546 @ rax_v35*8]");
				if ((nint)0 != 0)
				{
					selectedIndex = num4;
					break;
				}
			}
			ApplySelection();
			GameObject gameObject2 = panel.gameObject;
			gameObject2.SetActive(value: true);
			isActive = true;
			if (panel != null)
			{
				float num5 = (float)items.Length * 300f;
				float num6 = num5 + 80f;
				if (!(300f > num6))
				{
				}
				Vector2 sizeDelta = panel.sizeDelta;
				Vector2 sizeDelta2 = default;
				panel.sizeDelta = sizeDelta2;
				LayoutRebuilder.ForceRebuildLayoutImmediate(panel);
			}
		}

		private void AdjustPanelSize(int buttonCount)
		{
			if (panel != null)
			{
				Vector2 sizeDelta = panel.sizeDelta;
				float num = (float)buttonCount * 300f;
				float num2 = num + 80f;
				if (300f < num2)
				{
				}
				Vector2 sizeDelta2 = default;
				panel.sizeDelta = sizeDelta2;
				LayoutRebuilder.ForceRebuildLayoutImmediate(panel);
			}
		}

		public ChoiceUI()
		{
			List<ChoiceButton> list = new List<ChoiceButton>();
			activeButtons = list;
		}
	}
}
