using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public static class LockerTexts
	{
		private const string CsvResourcePath = "Localization/LockerTexts";

		private const int EnglishColumn = 1;

		private static Dictionary<string, string[]> _table;

		public static int Language
		{
			get
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6CE8]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				return PlayerPrefs.GetInt("Language", 0);
			}
		}

		private static void EnsureLoaded()
		{
			if (_table != null)
			{
				return;
			}
			Dictionary<string, string[]> table = new Dictionary<string, string[]>();
			_table = table;
			TextAsset textAsset = Resources.Load<TextAsset>("Localization/LockerTexts");
			if (textAsset != null)
			{
				string text = textAsset.text;
				List<List<string>> list = LanguageManager.ParseCsv(text);
				int num = 1;
				for (int num2 = 1; num2 < list._size; num2 = num)
				{
					List<string> list2 = list[num];
					if (list2._size >= 6)
					{
						string text2 = list2[0];
						string text3 = text2.Trim();
						if (text3.Length != 0)
						{
							string text4 = list2[1];
							string text5 = list2[2];
							string text6 = list2[3];
							string text7 = list2[4];
							string text8 = list2[5];
							string[] value = new string[5] { text4, text5, text6, text7, text8 };
							((Dictionary<object, object>)(object)_table)[(object)text3] = value;
						}
					}
					num++;
				}
			}
			else
			{
				Debug.LogError("[LockerMiniGame] Missing text table: Resources/Localization/LockerTexts.csv");
			}
		}

		public static string Get(string key)
		{
			//IL_0115: Expected Obj, but got I
			//IL_00e3: Expected Obj, but got I
			if (!string.IsNullOrEmpty(key))
			{
				EnsureLoaded();
				if (_table != null)
				{
					if (!((Dictionary<object, object>)(object)_table).TryGetValue((object)key, out object value))
					{
						return key;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6CE8]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					int num = PlayerPrefs.GetInt("Language", 0);
					bool flag = num < 0;
					string text = null;
					if (!flag)
					{
						if (value == null)
						{
							goto IL_015c;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ stack_8_v3 (System.Object)+18]");
						bool flag2 = (nint)num >= (nint)0;
						text = null;
						if (!flag2)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ stack_8_v3 (System.Object)+20+v152 @ rax_v11 (System.Int32)*8]");
							text = (string)0;
						}
					}
					if (string.IsNullOrEmpty(text))
					{
						if (value == null)
						{
							goto IL_015c;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ stack_8_v3 (System.Object)+28]");
						text = (string)0;
					}
					if (text != null)
					{
						return text.Replace("\\n", "\n");
					}
				}
				goto IL_015c;
			}
			return "";
			IL_015c:
			return (string)(object)new NullReferenceException();
		}

		public static string Format(string key, params object[] args)
		{
			string format = Get(key);
			return string.Format(format, args);
		}

		public static void ApplyFont(Text text)
		{
			if (text != null)
			{
				Font currentFont = LanguageManager.GetCurrentFont();
				if (currentFont != null)
				{
					text.font = currentFont;
				}
			}
		}
	}
}
