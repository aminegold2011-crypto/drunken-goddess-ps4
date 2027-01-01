using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Reception.Data;
using UnityEngine;

namespace Reception.Controllers
{
	public class LangManager : MonoBehaviour
	{
		[Tooltip("Register LanguageData assets for all language")]
		public List<LanguageData> languages;

		[Tooltip("Default language if language code is not saved in PlayerPrefs")]
		public LangCode defaultLanguage;

		[CompilerGenerated]
		private Action m_OnLanguageChanged;

		public static LangManager Instance { get; private set; }

		public LangCode CurrentLanguage { get; private set; }

		public LanguageData CurrentData { get; private set; }

		public event Action OnLanguageChanged
		{
			[CompilerGenerated]
			add
			{
				m_OnLanguageChanged = (Action)Delegate.Combine(m_OnLanguageChanged, value);
			}
			[CompilerGenerated]
			remove
			{
				m_OnLanguageChanged = (Action)Delegate.Remove(m_OnLanguageChanged, value);
			}
		}

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				UnityEngine.Object.Destroy(gameObject);
				return;
			}
			Instance = this;
			int num = PlayerPrefs.GetInt("Language", (int)defaultLanguage);
			CurrentLanguage = (LangCode)num;
			CurrentData = FindData((LangCode)num);
			if (CurrentData == null)
			{
				Debug.LogWarning(string.Format("[LangManager] '{0}' No langauage data. Trying default setting.", CurrentLanguage));
				CurrentData = FindData(defaultLanguage);
			}
			if (CurrentData != null)
			{
				CurrentData.RebuildCache();
			}
			if (m_OnLanguageChanged != null)
			{
				m_OnLanguageChanged();
			}
		}

		public void LoadLanguageFromPrefs()
		{
			int num = PlayerPrefs.GetInt("Language", (int)defaultLanguage);
			CurrentLanguage = (LangCode)num;
			CurrentData = FindData((LangCode)num);
			if (CurrentData == null)
			{
				Debug.LogWarning(string.Format("[LangManager] '{0}' No langauage data. Trying default setting.", CurrentLanguage));
				CurrentData = FindData(defaultLanguage);
			}
			if (CurrentData != null)
			{
				CurrentData.RebuildCache();
			}
			if (m_OnLanguageChanged != null)
			{
				m_OnLanguageChanged();
			}
		}

		public void SetLanguage(LangCode lang)
		{
			CurrentLanguage = lang;
			CurrentData = FindData(lang);
			if (CurrentData == null)
			{
				Debug.LogWarning(string.Format("[LangManager] '{0}' No langauage data. Trying default setting.", CurrentLanguage));
				CurrentData = FindData(defaultLanguage);
			}
			if (CurrentData != null)
			{
				CurrentData.RebuildCache();
			}
			if (m_OnLanguageChanged != null)
			{
				m_OnLanguageChanged();
			}
		}

		private LanguageData FindData(LangCode lang)
		{
			foreach (LanguageData language in languages)
			{
				if (language != null && language.language == lang)
				{
					return language;
				}
			}
			return null;
		}

		public string Get(string key)
		{
			if (CurrentData != null)
			{
				string text = CurrentData.Get(key);
				if (text != null)
				{
					return text;
				}
			}
			return "[" + key + "]";
		}

		public static string T(string key)
		{
			string text = key;
			if (Instance != null)
			{
				if (key != null)
				{
					text = key.Trim();
				}
				LangManager instance = Instance;
				if (instance.CurrentData != null)
				{
					string text2 = instance.CurrentData.Get(text);
					if (text2 != null)
					{
						return text2;
					}
				}
			}
			return "[" + text + "]";
		}

		public LangManager()
		{
			languages = new List<LanguageData>();
			defaultLanguage = LangCode.English;
		}
	}
}
