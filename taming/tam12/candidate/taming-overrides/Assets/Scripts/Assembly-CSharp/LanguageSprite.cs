using System;
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(Image))]
public class LanguageSprite : MonoBehaviour
{
	[Tooltip("0=Japanese, 1=English, 2=Korean, 3=Chinese (Traditional), 4=Chinese (Simplified)")]
	[SerializeField]
	private Sprite[] spritesByLanguage = new Sprite[5];

	private void OnEnable()
	{
		Action value = Refresh;
		DataManager.OnLanguageChanged += value;
		int num = PlayerPrefs.GetInt("Language", 1);
		if (num >= 0)
		{
			Sprite[] array = spritesByLanguage;
			if (num < array.Length && array[num] != null)
			{
				Image component = GetComponent<Image>();
				Sprite[] array2 = spritesByLanguage;
				component.sprite = array2[num];
			}
		}
	}

	private void OnDisable()
	{
		Action value = Refresh;
		DataManager.OnLanguageChanged -= value;
	}

	private void Refresh()
	{
		int num = PlayerPrefs.GetInt("Language", 1);
		if (num >= 0)
		{
			Sprite[] array = spritesByLanguage;
			if (num < array.Length && array[num] != null)
			{
				Image component = GetComponent<Image>();
				Sprite[] array2 = spritesByLanguage;
				component.sprite = array2[num];
			}
		}
	}
}
