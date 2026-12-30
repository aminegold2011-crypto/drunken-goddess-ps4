using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using System.Text;
using Cpp2ILInjected;
using UnityEngine;

public static class LanguageManager
{
	private const string CsvResourcePath = "Localization/MassageTexts";

	private const string FontsResourcePath = "Localization/LocalizationFonts";

	private static Dictionary<string, string[]> textDatabase;

	private static LocalizationFonts fontsAsset;

	private static bool fontsLoaded;

	private static readonly List<(string key, string text)> recentTexts;

	[CompilerGenerated]
	private static Action m_OnLanguageChanged;

	public static event Action OnLanguageChanged
	{
		[CompilerGenerated]
		add
		{
			//IL_004f: Expected I, but got Obj
			//IL_0098: Expected Obj, but got I
			Delegate obj = LanguageManager.m_OnLanguageChanged;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Combine(obj, value);
				bool flag = (object)obj2 == null;
				Delegate obj3 = null;
				if (!flag)
				{
					bool flag2 = (object)obj2.GetType() != typeof(Action);
					obj3 = null;
					if (!flag2)
					{
						obj3 = obj2;
					}
					if ((object)obj3 == null)
					{
						break;
					}
				}
				nint num = (nint)typeof(LanguageManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v6 (Il2CppClass<LanguageManager>)+B8]");
				object obj4 = (nint)0 + (nint)32;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj5 != obj;
				obj = obj5;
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
			//IL_004f: Expected I, but got Obj
			//IL_0098: Expected Obj, but got I
			Delegate obj = LanguageManager.m_OnLanguageChanged;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Remove(obj, value);
				bool flag = (object)obj2 == null;
				Delegate obj3 = null;
				if (!flag)
				{
					bool flag2 = (object)obj2.GetType() != typeof(Action);
					obj3 = null;
					if (!flag2)
					{
						obj3 = obj2;
					}
					if ((object)obj3 == null)
					{
						break;
					}
				}
				nint num = (nint)typeof(LanguageManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v6 (Il2CppClass<LanguageManager>)+B8]");
				object obj4 = (nint)0 + (nint)32;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj5 != obj;
				obj = obj5;
				if (!flag3)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
	}

	private static void EnsureLoaded()
	{
		if (textDatabase != null)
		{
			return;
		}
		Dictionary<string, string[]> dictionary = new Dictionary<string, string[]>();
		textDatabase = dictionary;
		TextAsset textAsset = Resources.Load<TextAsset>("Localization/MassageTexts");
		if (textAsset != null)
		{
			string text = textAsset.text;
			List<List<string>> list = ParseCsv(text);
			int num = 1;
			for (int num2 = 1; num2 < list._size; num2 = num)
			{
				List<string> list2 = list[num];
				if (list2._size >= 6)
				{
					string text2 = list2[0];
					string text3 = text2.Trim();
					if (!string.IsNullOrEmpty(text3))
					{
						string text4 = list2[1];
						string text5 = list2[2];
						string text6 = list2[3];
						string text7 = list2[4];
						string text8 = list2[5];
						string[] value = new string[5] { text4, text5, text6, text7, text8 };
						((Dictionary<object, object>)(object)textDatabase)[(object)text3] = value;
					}
				}
				num++;
			}
		}
		else
		{
			Debug.LogError("[LanguageManager] CSV not found: Resources/Localization/MassageTexts.csv");
		}
	}

	public unsafe static string GetText(string key)
	{
		//IL_00ec: Expected Obj, but got I
		//IL_0145: Expected Obj, but got I
		//IL_0165: Expected Obj, but got I
		//IL_012a: Expected VT, but got Ref
		//IL_00a6: Expected Obj, but got I
		int num = PlayerPrefs.GetInt("Language", 0);
		string text2;
		if (!string.IsNullOrEmpty(key))
		{
			EnsureLoaded();
			if (((Dictionary<object, object>)(object)textDatabase).TryGetValue((object)key, out object _) && num >= 0)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v109 @ stack_8_v8 (System.Object)+18]");
				if ((nint)num < (nint)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v109 @ stack_8_v8 (System.Object)+20+v34 @ rax_v2 (System.Int32)*8]");
					string text = ArinHonorific.Apply((string)0, num);
					text2 = text;
					goto IL_0204;
				}
			}
		}
		text2 = key;
		goto IL_0204;
		IL_0204:
		if (text2 != key)
		{
			List<(string, string)> list = recentTexts;
			(string, string) tuple = (key, text2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v303 @ rsi_v6 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.String>>)+1C]");
			_ = (nint)0 + (nint)1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v303 @ rsi_v6 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.String>>)+10]");
			object obj = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v303 @ rsi_v6 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.String>>)+18]");
			nint num2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v415 @ rdx_v10+18]");
			if (num2 >= 0)
			{
				object obj2 = default;
				list.AddWithResize(((string, string))(&obj2));
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v303 @ rsi_v6 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.String>>)+18]");
				object obj3 = (nint)0 + (nint)1;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v303 @ rsi_v6 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.String>>)+18]");
				object obj4 = (nint)0 + (nint)2;
				object obj5 = obj4 + obj4;
				_ = 0;
			}
			List<(string, string)> list2 = recentTexts;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v306 @ rdx_v12 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.String>>)+18]");
			if ((nint)0 > (nint)32)
			{
				if (recentTexts == null)
				{
					return (string)(object)new NullReferenceException();
				}
				recentTexts.RemoveAt(0);
			}
		}
		return text2;
	}

	public static string FindRecentKey(string line)
	{
		//IL_0020: Expected Obj, but got I
		//IL_0083: Unknown result type (might be due to invalid IL or missing references)
		//IL_0088: Expected Obj, but got Unknown
		if (!string.IsNullOrEmpty(line))
		{
			List<(string, string)> list = recentTexts;
			bool flag = (nint)recentTexts < 0;
			if (recentTexts != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v118 @ rbx_v3 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.String>>)+18]");
				object obj = -1;
				if (flag)
				{
					goto IL_00af;
				}
				string text = default;
				while (recentTexts != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
					bool flag2 = MatchesTemplate(text, line);
					bool flag3 = (flag2 ? 1 : 0) < (false ? 1 : 0);
					if (!flag2)
					{
						obj--;
						if (!flag3)
						{
							continue;
						}
						goto IL_00af;
					}
					if (recentTexts == null)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
					return text;
				}
			}
			return (string)(object)new NullReferenceException();
		}
		goto IL_00af;
		IL_00af:
		return null;
	}

	private static bool MatchesTemplate(string template, string line)
	{
		//IL_032c: Expected I4, but got Obj
		//IL_01e0: Expected Obj, but got I4
		//IL_0249: Unknown result type (might be due to invalid IL or missing references)
		//IL_024e: Expected Obj, but got Unknown
		string value;
		string value2;
		if (template != line)
		{
			if (template != null)
			{
				int num = template.IndexOf("{0}", StringComparison.Ordinal);
				if (num < 0)
				{
					goto IL_02eb;
				}
				int num2 = template.LastIndexOf("{0}", StringComparison.Ordinal);
				int startIndex = num2 + 3;
				string text = template.Substring(startIndex);
				string[] array = new string[12];
				if (array != null)
				{
					array[0] = "으로";
					array[1] = "이랑";
					array[2] = "로";
					array[3] = "랑";
					array[4] = "을";
					array[5] = "를";
					array[6] = "이";
					array[7] = "가";
					array[8] = "은";
					array[9] = "는";
					array[10] = "과";
					array[11] = "와";
					object obj = 0;
					while (true)
					{
						bool flag = (nint)obj >= array.Length;
						value = text;
						if (!flag)
						{
							if (text == null)
							{
								break;
							}
							string text2 = array[obj];
							if (!text.StartsWith(array[obj], StringComparison.Ordinal))
							{
								obj++;
								continue;
							}
							if (array[obj] == null)
							{
								break;
							}
							string text3 = text.Substring(text2.Length);
							value = text3;
						}
						value2 = template.Substring(0, num);
						if (line == null)
						{
							break;
						}
						goto IL_029c;
					}
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
		return true;
		IL_02eb:
		return false;
		IL_029c:
		if (line.StartsWith(value2, StringComparison.Ordinal))
		{
			return line.EndsWith(value, StringComparison.Ordinal);
		}
		goto IL_02eb;
	}

	public static string GetText(string key, int language)
	{
		//IL_00d7: Expected Obj, but got I
		if (!string.IsNullOrEmpty(key))
		{
			EnsureLoaded();
			if (textDatabase == null)
			{
				goto IL_0100;
			}
			if (((Dictionary<object, object>)(object)textDatabase).TryGetValue((object)key, out object value) && language >= 0)
			{
				if (value == null)
				{
					goto IL_0100;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v64 @ stack_8_v4 (System.Object)+18]");
				if ((nint)language < (nint)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v64 @ stack_8_v4 (System.Object)+20+language @ rdx (System.Int32)*8]");
					return ArinHonorific.Apply((string)0, language);
				}
			}
		}
		return key;
		IL_0100:
		return (string)(object)new NullReferenceException();
	}

	public static Font GetCurrentFont()
	{
		//IL_0014: Expected Obj, but got I4
		int num = PlayerPrefs.GetInt("Language", 0);
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 44 Invalid \"Jump target not found in method: 0x18056D3E0\"");
		return (Font)num;
	}

	public static Font GetFont(int language)
	{
		if (!fontsLoaded)
		{
			LocalizationFonts localizationFonts = Resources.Load<LocalizationFonts>("Localization/LocalizationFonts");
			fontsAsset = localizationFonts;
			fontsLoaded = true;
		}
		if (!(fontsAsset != null))
		{
			goto IL_0110;
		}
		LocalizationFonts localizationFonts2 = fontsAsset;
		if ((object)fontsAsset != null)
		{
			if (localizationFonts2.fonts == null || language < 0)
			{
				goto IL_0110;
			}
			LocalizationFonts localizationFonts3 = fontsAsset;
			if ((object)fontsAsset != null)
			{
				Font[] fonts = localizationFonts3.fonts;
				if (localizationFonts3.fonts != null)
				{
					if (language >= fonts.Length)
					{
						goto IL_0110;
					}
					LocalizationFonts localizationFonts4 = fontsAsset;
					if ((object)fontsAsset != null)
					{
						Font[] fonts2 = localizationFonts4.fonts;
						if (localizationFonts4.fonts != null)
						{
							return fonts2[language];
						}
					}
				}
			}
		}
		return (Font)(object)new NullReferenceException();
		IL_0110:
		return null;
	}

	public static List<List<string>> ParseCsv(string text)
	{
		//IL_0739: Expected Obj, but got I4
		//IL_0482: Expected Obj, but got I4
		//IL_0374: Expected Obj, but got I4
		List<List<string>> list = new List<List<string>>();
		List<string> list2 = new List<string>();
		StringBuilder stringBuilder = new StringBuilder();
		if (text != null)
		{
			bool flag = text.Length <= 0;
			int num = 0;
			if (!flag)
			{
				char c = text[0];
				bool flag2 = c != '\ufeff';
				num = 0;
				if (!flag2)
				{
					num = 1;
				}
			}
			int num2 = num + 1;
			object obj = 0;
			List<string> list3 = list2;
			int num3 = default;
			int num4 = default;
			while (true)
			{
				char c2;
				if (num < text.Length)
				{
					c2 = text[num];
					if (obj == null)
					{
						if (c2 != '"')
						{
							if (c2 != ',')
							{
								if (c2 != '\r')
								{
									if (stringBuilder == null)
									{
										break;
									}
									if (c2 != '\n')
									{
										goto IL_0173;
									}
								}
								else
								{
									if (num2 < text.Length)
									{
										char c3 = text[num2];
										if (c3 == '\n')
										{
											num++;
											num2++;
										}
									}
									if (stringBuilder == null)
									{
										break;
									}
								}
								string item = stringBuilder.ToString();
								if (list3 == null)
								{
									break;
								}
								list3.Add(item);
								stringBuilder.Length = 0;
								if (list == null)
								{
									break;
								}
								list.Add(list3);
								List<string> list4 = new List<string>();
								num++;
								num2++;
								list3 = list4;
							}
							else
							{
								if (stringBuilder == null)
								{
									break;
								}
								string item2 = stringBuilder.ToString();
								if (list3 == null)
								{
									break;
								}
								list3.Add(item2);
								stringBuilder.Length = 0;
								num++;
								num2++;
							}
						}
						else
						{
							num++;
							num2++;
							obj = 1;
						}
						continue;
					}
					if (c2 != '"')
					{
						if (stringBuilder == null)
						{
							break;
						}
						goto IL_0173;
					}
					if (num2 < text.Length)
					{
						char c4 = text[num2];
						if (c4 == '"')
						{
							if (stringBuilder == null)
							{
								break;
							}
							StringBuilder stringBuilder2 = stringBuilder.Append('"');
							num += 2;
							num2 += 2;
							continue;
						}
					}
					num++;
					num2++;
					obj = 0;
					continue;
				}
				if (stringBuilder == null)
				{
					break;
				}
				int length = stringBuilder.Length;
				object obj2;
				if (length <= 0)
				{
					if (list3 == null)
					{
						break;
					}
					if (list3._size <= 0)
					{
						goto IL_06f7;
					}
					string text2 = stringBuilder.ToString();
					obj2 = text2;
				}
				else
				{
					string text3 = stringBuilder.ToString();
					bool flag3 = list3 == null;
					obj2 = text3;
					if (flag3)
					{
						break;
					}
				}
				int version = list3._version + 1;
				list3._version = version;
				string[] items = list3._items;
				if (list3._items == null)
				{
					break;
				}
				if (list3._size >= items.Length)
				{
					((List<object>)(object)list3).AddWithResize(obj2);
				}
				else
				{
					int size = list3._size + 1;
					list3._size = size;
					items[num3] = (string)obj2;
				}
				if (list == null)
				{
					break;
				}
				int version2 = list._version + 1;
				list._version = version2;
				List<string>[] items2 = list._items;
				if (list._items == null)
				{
					break;
				}
				if (list._size >= items2.Length)
				{
					((List<object>)(object)list).AddWithResize((object)list3);
				}
				else
				{
					int size2 = list._size + 1;
					list._size = size2;
					items2[num4] = list3;
				}
				goto IL_06f7;
				IL_06f7:
				return list;
				IL_0173:
				StringBuilder stringBuilder3 = stringBuilder.Append(c2);
				num++;
				num2++;
			}
		}
		return (List<List<string>>)(object)new NullReferenceException();
	}

	public static string GetLogMessage(string key, params object[] args)
	{
		string text = GetText(key);
		return string.Format(text, args);
	}

	public static void UpdateAllTexts()
	{
		//IL_001c: Expected Obj, but got I4
		//IL_0025: Expected Obj, but got I4
		//IL_0045: Unknown result type (might be due to invalid IL or missing references)
		//IL_004a: Expected Obj, but got Unknown
		LocalizedText[] array = UnityEngine.Object.FindObjectsByType<LocalizedText>(FindObjectsSortMode.None);
		object obj = 0;
		object obj2 = 0;
		while ((nint)obj2 < array.Length)
		{
			array[obj].UpdateText();
			obj++;
			obj2 = obj;
		}
		Action onLanguageChanged = LanguageManager.m_OnLanguageChanged;
		if (LanguageManager.m_OnLanguageChanged != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v164.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
		}
	}

	static LanguageManager()
	{
		List<(string, string)> list = new List<(string, string)>();
		recentTexts = list;
	}
}
