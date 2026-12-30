using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	// Reconstructed from recovered Assembly-CSharp.dll IL (RVA 0x1415f8..0x141b75).
	// EnsureLoaded/Get: Cpp2IL emitted List<T>._size for Count and IL2CPP null checks
	// (table/value) as NullReferenceException paths; restored List.Count and the clean
	// TryGetValue + language-column selection (Language index 0..Length-1, fallback
	// column 0, "\\n" -> newline).
	public static class LockerTexts
	{
		private const string CsvResourcePath = "Localization/LockerTexts";

		private const int EnglishColumn = 1;

		private static Dictionary<string, string[]> _table;

		public static int Language
		{
			get
			{
				return PlayerPrefs.GetInt("Language", 0);
			}
		}

		private static void EnsureLoaded()
		{
			if (_table != null)
			{
				return;
			}
			_table = new Dictionary<string, string[]>();
			TextAsset textAsset = Resources.Load<TextAsset>("Localization/LockerTexts");
			if (textAsset != null)
			{
				string text = textAsset.text;
				List<List<string>> list = LanguageManager.ParseCsv(text);
				for (int i = 1; i < list.Count; i++)
				{
					List<string> list2 = list[i];
					if (list2.Count >= 6)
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
							_table[text3] = value;
						}
					}
				}
			}
			else
			{
				Debug.LogError("[LockerMiniGame] Missing text table: Resources/Localization/LockerTexts.csv");
			}
		}

		public static string Get(string key)
		{
			if (string.IsNullOrEmpty(key))
			{
				return "";
			}
			EnsureLoaded();
			if (!_table.TryGetValue(key, out string[] value))
			{
				return key;
			}
			int num = PlayerPrefs.GetInt("Language", 0);
			string text = null;
			if (num >= 0 && num < value.Length)
			{
				text = value[num];
			}
			if (string.IsNullOrEmpty(text))
			{
				text = value[0];
			}
			return text.Replace("\\n", "\n");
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
