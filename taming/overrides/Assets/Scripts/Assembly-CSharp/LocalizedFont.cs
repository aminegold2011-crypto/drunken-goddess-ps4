using System;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(Text))]
public class LocalizedFont : MonoBehaviour
{
	[SerializeField]
	private FontStyle[] styles;

	private unsafe void OnEnable()
	{
		Action value = ApplyFont;
		DataManager.OnLanguageChanged += value;
		if (!(DataManager.instance != null))
		{
			return;
		}
		int num = PlayerPrefs.GetInt("Language", 1);
		Text component = GetComponent<Text>();
		Font currentFont = DataManager.instance.GetCurrentFont();
		if (currentFont != null)
		{
			component.font = currentFont;
		}
		if (styles != null)
		{
			FontStyle[] array = styles;
			if (num < array.Length)
			{
				component.fontStyle = (FontStyle)(int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref array[num]);
			}
		}
	}

	private void OnDisable()
	{
		Action value = ApplyFont;
		DataManager.OnLanguageChanged -= value;
	}

	private unsafe void ApplyFont()
	{
		if (!(DataManager.instance != null))
		{
			return;
		}
		int num = PlayerPrefs.GetInt("Language", 1);
		Text component = GetComponent<Text>();
		Font currentFont = DataManager.instance.GetCurrentFont();
		if (currentFont != null)
		{
			component.font = currentFont;
		}
		if (styles != null)
		{
			FontStyle[] array = styles;
			if (num < array.Length)
			{
				component.fontStyle = (FontStyle)(int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref array[num]);
			}
		}
	}
}
