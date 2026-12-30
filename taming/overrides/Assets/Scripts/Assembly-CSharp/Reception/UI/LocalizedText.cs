using System;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	[RequireComponent(typeof(Text))]
	public class LocalizedText : MonoBehaviour
	{
		[Tooltip("Translation key (ex: ui.work_progress)")]
		public string key;

		private Text text;

		private void Awake()
		{
			text = GetComponent<Text>();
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
			if (text == null)
			{
				return;
			}
			if (LangManager.Instance == null)
			{
				return;
			}
			if (!string.IsNullOrEmpty(key))
			{
				text.text = LangManager.T(key);
			}
			LanguageData currentData = LangManager.Instance.CurrentData;
			Font font = ((currentData != null) ? currentData.fontAsset : null);
			if (font != null)
			{
				text.font = font;
			}
		}

		public void SetKey(string newKey)
		{
			key = newKey;
			Refresh();
		}
	}
}
