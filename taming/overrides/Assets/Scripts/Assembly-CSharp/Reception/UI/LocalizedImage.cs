using System;
using Reception.Controllers;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	[RequireComponent(typeof(Image))]
	public class LocalizedImage : MonoBehaviour
	{
		[Tooltip("Fixed order: 0=Japanese, 1=English, 2=Korean, 3=Chinese (Traditional), 4=Chinese (Simplified)")]
		public Sprite[] spritesByLanguage = new Sprite[5];

		private Image image;

		private void Awake()
		{
			image = GetComponent<Image>();
		}

		private void OnEnable()
		{
			Refresh();
			TrySubscribe();
		}

		private void OnDisable()
		{
			if (LangManager.Instance != null)
			{
				LangManager.Instance.OnLanguageChanged -= Refresh;
			}
		}

		private void Start()
		{
			Refresh();
			TrySubscribe();
		}

		private void TrySubscribe()
		{
			if (LangManager.Instance != null)
			{
				LangManager.Instance.OnLanguageChanged -= Refresh;
				LangManager.Instance.OnLanguageChanged += Refresh;
			}
		}

		public void Refresh()
		{
			if (image == null)
			{
				return;
			}
			if (LangManager.Instance == null)
			{
				return;
			}
			if (spritesByLanguage == null)
			{
				return;
			}
			// IL RVA 0xd8f98: reads LangManager field at +0x2C (<CurrentLanguage>k__BackingField),
			// bounds-checks it against spritesByLanguage.Length, then assigns the non-null sprite.
			int index = (int)LangManager.Instance.CurrentLanguage;
			if (index < 0)
			{
				return;
			}
			Sprite[] array = spritesByLanguage;
			if (index >= array.Length)
			{
				return;
			}
			Sprite sprite = array[index];
			if (sprite != null)
			{
				image.sprite = sprite;
			}
		}
	}
}
