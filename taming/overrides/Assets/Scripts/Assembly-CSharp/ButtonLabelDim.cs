using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(Button))]
public class ButtonLabelDim : MonoBehaviour
{
	[Tooltip("Text alpha multiplier while the button is locked")]
	[Range(0f, 1f)]
	[SerializeField]
	private float disabledAlpha = 0.4f;

	private Button button;

	private readonly List<(Text text, float alpha)> labels = new List<(Text text, float alpha)>();

	private bool? shownInteractable;

	private void Awake()
	{
		button = GetComponent<Button>();
	}

	private void LateUpdate()
	{
		bool flag = button.IsInteractable();
		if (shownInteractable == flag)
		{
			return;
		}
		shownInteractable = flag;
		Text[] componentsInChildren = GetComponentsInChildren<Text>(includeInactive: true);
		for (int i = 0; i < componentsInChildren.Length; i++)
		{
			Text text = componentsInChildren[i];
			if (!labels.Exists(((Text text, float alpha) l) => l.text == text))
			{
				labels.Add((text, text.color.a));
			}
		}
		foreach ((Text text2, float alpha2) in labels)
		{
			if (text2 == null)
			{
				continue;
			}
			Color color = text2.color;
			color.a = flag ? alpha2 : alpha2 * disabledAlpha;
			text2.color = color;
		}
	}

	public static void AddTo(Button button)
	{
		if (button != null && button.GetComponent<ButtonLabelDim>() == null)
		{
			button.gameObject.AddComponent<ButtonLabelDim>();
		}
	}
}
