using System;
using System.Collections.Generic;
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
	// Reconstructed from recovered Assembly-CSharp.dll IL (sha256 2B28D301...)
	// legacy namespace Reception.UI.ChoiceUI; public API surface unchanged.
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
				UnityEngine.Object.Destroy(base.gameObject);
				return;
			}
			Instance = this;
			if (buttonTemplate != null)
			{
				buttonTemplate.SetActive(false);
			}
			if (panel != null)
			{
				panel.gameObject.SetActive(false);
			}
		}

		private void Update()
		{
			if (!isActive)
			{
				return;
			}
			if (Input.GetKeyDown(KeyCode.LeftArrow))
			{
				Move(-1);
			}
			else if (Input.GetKeyDown(KeyCode.RightArrow))
			{
				Move(1);
			}
			else if ((Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter) || Input.GetKeyDown(KeyCode.Z)) && selectedIndex >= 0)
			{
				List<ChoiceButton> list = activeButtons;
				if (selectedIndex < list.Count && activeButtons[selectedIndex].IsEnabled())
				{
					OnButtonClicked(selectedIndex);
				}
			}
		}

		public void ShowChoice(string titleKey, string[] labelKeys, Action<int> onSelectedCallback)
		{
			if (panel == null || buttonTemplate == null)
			{
				return;
			}
			if (titleKey == "choice.strain.title" && ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.PlayReactionStrainPanel();
			}
			ClearButtons();
			onSelected = onSelectedCallback;
			if (titleText != null)
			{
				titleText.text = LangManager.T(titleKey);
			}
			for (int i = 0; i < labelKeys.Length; i++)
			{
				GameObject gameObject = UnityEngine.Object.Instantiate(buttonTemplate, buttonContainer);
				gameObject.SetActive(true);
				ChoiceButton component = gameObject.GetComponent<ChoiceButton>();
				if (component != null)
				{
					// Inlined ChoiceButton.SetLabel(labelKeys[i]) in recovered IL.
					component.SetLabel(labelKeys[i]);
					int captured = i;
					Action onClick = delegate
					{
						OnButtonClicked(captured);
					};
					component.OnClick = onClick;
					activeButtons.Add(component);
				}
			}
			selectedIndex = 0;
			ApplySelection();
			panel.gameObject.SetActive(true);
			isActive = true;
		}

		public void Hide()
		{
			isActive = false;
			if (panel != null)
			{
				panel.gameObject.SetActive(false);
			}
			ClearButtons();
			onSelected = null;
		}

		private void ClearButtons()
		{
			// The unresolved native call at IL_0005 is activeButtons.GetEnumerator() (foreach);
			// the trailing broken m_CancellationTokenSource store is the inlined List<T>.Clear().
			foreach (ChoiceButton activeButton in activeButtons)
			{
				if (activeButton != null)
				{
					UnityEngine.Object.Destroy(activeButton.gameObject);
				}
			}
			activeButtons.Clear();
		}

		private void Move(int delta)
		{
			List<ChoiceButton> list = activeButtons;
			if (list.Count == 0)
			{
				return;
			}
			int num = selectedIndex;
			int num2 = 0;
			if (list.Count > 0)
			{
				bool flag;
				do
				{
					int index = (num + list.Count + delta) % list.Count;
					if (activeButtons[index].IsEnabled())
					{
						selectedIndex = index;
						break;
					}
					num2++;
					flag = num2 < list.Count;
					num = index;
				}
				while (flag);
			}
			ApplySelection();
			if (SfxManager.Instance != null)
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
			if (selectedIndex < list.Count && activeButtons[selectedIndex].IsEnabled())
			{
				OnButtonClicked(selectedIndex);
			}
		}

		private void OnButtonClicked(int index)
		{
			if (index < 0)
			{
				return;
			}
			List<ChoiceButton> list = activeButtons;
			if (index >= list.Count)
			{
				return;
			}
			ChoiceButton choiceButton = list[index];
			if (!choiceButton.IsEnabled())
			{
				return;
			}
			if (selectedIndex != index)
			{
				selectedIndex = index;
				ApplySelection();
			}
			if (SfxManager.Instance != null)
			{
				SfxManager.Instance.PlayConfirm();
			}
			Action<int> action = onSelected;
			isActive = false;
			if (panel != null)
			{
				panel.gameObject.SetActive(false);
			}
			ClearButtons();
			onSelected = null;
			// Recovered IL kept the captured callback in a local and checked the
			// field after nulling it; the delegate invocation belongs to that local.
			action?.Invoke(index);
		}

		private void ApplySelection()
		{
			// Recovered IL contains the body of ChoiceButton.SetSelected inlined per
			// button (isSelected check, Kill tween, DOColor(selected ? selectedBgColor
			// : normalBgColor, 0.1f)); the Color operands were lost by Cpp2IL.
			List<ChoiceButton> list = activeButtons;
			for (int i = 0; i < list.Count; i++)
			{
				ChoiceButton choiceButton = activeButtons[i];
				choiceButton.SetSelected(i == selectedIndex);
			}
		}

		public void ShowChoiceItems(string titleKey, ChoiceItem[] items, Action<int> onSelectedCallback)
		{
			if (panel == null || buttonTemplate == null)
			{
				return;
			}
			ClearButtons();
			onSelected = onSelectedCallback;
			if (titleText != null)
			{
				titleText.text = LangManager.T(titleKey);
			}
			for (int i = 0; i < items.Length; i++)
			{
				GameObject gameObject = UnityEngine.Object.Instantiate(buttonTemplate, buttonContainer);
				gameObject.SetActive(true);
				ChoiceButton component = gameObject.GetComponent<ChoiceButton>();
				if (component != null)
				{
					// Cpp2IL dropped the struct field loads inside items[i]; the
					// unmanaged-load notes sit exactly where label/enabled are read.
					component.SetLabelText(items[i].label);
					component.SetEnabled(items[i].enabled);
					int captured = i;
					Action onClick = delegate
					{
						OnButtonClicked(captured);
					};
					component.OnClick = onClick;
					activeButtons.Add(component);
				}
			}
			selectedIndex = 0;
			for (int j = 0; j < items.Length; j++)
			{
				if (items[j].enabled)
				{
					selectedIndex = j;
					break;
				}
			}
			ApplySelection();
			panel.gameObject.SetActive(true);
			isActive = true;
			AdjustPanelSize(items.Length);
		}

		private void AdjustPanelSize(int buttonCount)
		{
			if (panel != null)
			{
				// The Vector2.y operand was lost in IL (sizeDelta read, then
				// set_sizeDelta with an uninitialised local); minimum height 300,
				// otherwise count * 300 + 80.
				Vector2 sizeDelta = panel.sizeDelta;
				float num = (float)buttonCount * 300f;
				float num2 = num + 80f;
				if (300f > num2)
				{
					num2 = 300f;
				}
				panel.sizeDelta = new Vector2(sizeDelta.x, num2);
				LayoutRebuilder.ForceRebuildLayoutImmediate(panel);
			}
		}

		public ChoiceUI()
		{
			activeButtons = new List<ChoiceButton>();
		}
	}
}
