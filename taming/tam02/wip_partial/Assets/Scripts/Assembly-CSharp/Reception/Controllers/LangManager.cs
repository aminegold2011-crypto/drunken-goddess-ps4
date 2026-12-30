using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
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
				//IL_0084: Unknown result type (might be due to invalid IL or missing references)
				//IL_0089: Expected Obj, but got Unknown
				object obj = this + 56;
				Delegate obj2 = this.m_OnLanguageChanged;
				Delegate obj5 = default;
				while (true)
				{
					Delegate obj3 = Delegate.Combine(obj2, value);
					bool flag = (object)obj3 == null;
					Delegate obj4 = null;
					if (!flag)
					{
						bool flag2 = (object)obj3.GetType() != typeof(Action);
						obj4 = null;
						if (!flag2)
						{
							obj4 = obj3;
						}
						if ((object)obj4 == null)
						{
							break;
						}
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
					bool flag3 = (object)obj5 != obj2;
					obj2 = obj5;
					if (!flag3)
					{
						return;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			}
			[CompilerGenerated]
			remove
			{
				//IL_0084: Unknown result type (might be due to invalid IL or missing references)
				//IL_0089: Expected Obj, but got Unknown
				object obj = this + 56;
				Delegate obj2 = this.m_OnLanguageChanged;
				Delegate obj5 = default;
				while (true)
				{
					Delegate obj3 = Delegate.Remove(obj2, value);
					bool flag = (object)obj3 == null;
					Delegate obj4 = null;
					if (!flag)
					{
						bool flag2 = (object)obj3.GetType() != typeof(Action);
						obj4 = null;
						if (!flag2)
						{
							obj4 = obj3;
						}
						if ((object)obj4 == null)
						{
							break;
						}
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
					bool flag3 = (object)obj5 != obj2;
					obj2 = obj5;
					if (!flag3)
					{
						return;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			}
		}

		private void Awake()
		{
			//IL_00a7: Expected Obj, but got I4
			//IL_00be: Expected I4, but got Obj
			//IL_010f: Expected Obj, but got I4
			if (Instance != null && Instance != this)
			{
				GameObject obj = gameObject;
				UnityEngine.Object.Destroy(obj);
				return;
			}
			Instance = this;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B3E]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			LanguageData languageData = FindData(CurrentLanguage = (LangCode)PlayerPrefs.GetInt("Language", (int)defaultLanguage));
			CurrentData = languageData;
			bool flag = CurrentData == null;
			bool flag2 = !flag;
			object obj2 = 0;
			if (!flag2)
			{
				object obj3 = default;
				object arg = (LangCode)obj3;
				string message = $"[LangManager] '{arg}' No langauage data. Trying default setting.";
				Debug.LogWarning(message);
				LanguageData languageData2 = FindData(defaultLanguage);
				CurrentData = languageData2;
				obj2 = 0;
			}
			if ((object)CurrentData != null)
			{
				CurrentData.RebuildCache();
			}
			Action action = this.m_OnLanguageChanged;
			if (this.m_OnLanguageChanged != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v354.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		public void LoadLanguageFromPrefs()
		{
			//IL_0057: Expected Obj, but got I4
			//IL_006e: Expected I4, but got Obj
			//IL_00bf: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B3E]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			LanguageData languageData = FindData(CurrentLanguage = (LangCode)PlayerPrefs.GetInt("Language", (int)defaultLanguage));
			CurrentData = languageData;
			bool flag = CurrentData == null;
			bool flag2 = !flag;
			object obj = 0;
			if (!flag2)
			{
				object obj2 = default;
				object arg = (LangCode)obj2;
				string message = $"[LangManager] '{arg}' No langauage data. Trying default setting.";
				Debug.LogWarning(message);
				LanguageData languageData2 = FindData(defaultLanguage);
				CurrentData = languageData2;
				obj = 0;
			}
			if ((object)CurrentData != null)
			{
				CurrentData.RebuildCache();
			}
			Action action = this.m_OnLanguageChanged;
			if (this.m_OnLanguageChanged != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v150.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		public void SetLanguage(LangCode lang)
		{
			//IL_0029: Expected Obj, but got I4
			//IL_0040: Expected I4, but got Obj
			//IL_0091: Expected Obj, but got I4
			CurrentLanguage = lang;
			LanguageData languageData = FindData(lang);
			CurrentData = languageData;
			bool flag = CurrentData == null;
			bool flag2 = !flag;
			object obj = 0;
			if (!flag2)
			{
				object obj2 = default;
				object arg = (LangCode)obj2;
				string message = $"[LangManager] '{arg}' No langauage data. Trying default setting.";
				Debug.LogWarning(message);
				LanguageData languageData2 = FindData(defaultLanguage);
				CurrentData = languageData2;
				obj = 0;
			}
			if ((object)CurrentData != null)
			{
				CurrentData.RebuildCache();
			}
			Action action = this.m_OnLanguageChanged;
			if (this.m_OnLanguageChanged != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v131.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		private unsafe LanguageData FindData(LangCode lang)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			UnityEngine.Object obj = default;
			while (true)
			{
				if (enumerator.MoveNext())
				{
					if (obj != null)
					{
						if ((object)obj == null)
						{
							break;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v57 @ stack_-30 (UnityEngine.Object)+18]");
						if ((nint)0 == (nint)lang)
						{
							((List<LanguageData>.Enumerator*)(&enumerator))->Dispose();
							return (LanguageData)obj;
						}
					}
					continue;
				}
				((List<LanguageData>.Enumerator*)(&enumerator))->Dispose();
				return null;
			}
			throw new NullReferenceException();
		}

		public string Get(string key)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B41]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text;
			if ((object)CurrentData != null)
			{
				text = CurrentData.Get(key);
				if (text != null)
				{
					goto IL_0082;
				}
			}
			text = "[" + key + "]";
			goto IL_0082;
			IL_0082:
			return text;
		}

		public static string T(string key)
		{
			bool flag = Instance != null;
			string text = key;
			string text3;
			if (flag)
			{
				bool flag2 = key == null;
				text = key;
				if (!flag2)
				{
					string text2 = key.Trim();
					text = text2;
				}
				LangManager langManager = Instance;
				if ((object)Instance == null)
				{
					return (string)(object)new NullReferenceException();
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B41]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				if ((object)langManager.CurrentData != null)
				{
					text3 = langManager.CurrentData.Get(text);
					if (text3 != null)
					{
						goto IL_00ee;
					}
				}
			}
			text3 = "[" + text + "]";
			goto IL_00ee;
			IL_00ee:
			return text3;
		}

		public LangManager()
		{
			List<LanguageData> list = new List<LanguageData>();
			languages = list;
			defaultLanguage = LangCode.English;
		}
	}
}
