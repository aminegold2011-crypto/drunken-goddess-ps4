using System.Collections.Generic;
using UnityEngine;

public static class UIText
{
	private const string CsvResourcePath = "Localization/UITexts";

	private const int English = 1;

	private const int Korean = 2;

	private static Dictionary<string, string[]> table;

	public static int Language => PlayerPrefs.GetInt("Language", 1);

	private static void EnsureLoaded()
	{
		if (table != null)
		{
			return;
		}
		table = new Dictionary<string, string[]>();
		TextAsset textAsset = Resources.Load<TextAsset>("Localization/UITexts");
		if (textAsset != null)
		{
			List<List<string>> list = LanguageManager.ParseCsv(textAsset.text);
			for (int i = 1; i < list.Count; i++)
			{
				List<string> list2 = list[i];
				if (list2.Count >= 6)
				{
					string text = list2[0].Trim();
					if (text.Length != 0)
					{
						string[] value = new string[5]
						{
							list2[1],
							list2[2],
							list2[3],
							list2[4],
							list2[5]
						};
						table[text] = value;
					}
				}
			}
		}
		else
		{
			Debug.LogError("[UIText] Missing text table: Resources/Localization/UITexts.csv");
		}
	}

	private static string Resolve(string key, int language)
	{
		if (!table.TryGetValue(key, out string[] value))
		{
			return key;
		}
		int num = ((language >= 0 && language < value.Length) ? language : English);
		string text = value[num];
		if (string.IsNullOrEmpty(text))
		{
			text = value[English];
		}
		if (string.IsNullOrEmpty(text))
		{
			text = value[Korean];
		}
		return text.Replace("\\n", "\n");
	}

	public static string Get(string key)
	{
		int language = PlayerPrefs.GetInt("Language", 1);
		if (string.IsNullOrEmpty(key))
		{
			return "";
		}
		EnsureLoaded();
		return Resolve(key, language);
	}

	public static string Get(string key, int language)
	{
		if (string.IsNullOrEmpty(key))
		{
			return "";
		}
		EnsureLoaded();
		return Resolve(key, language);
	}

	public static bool Has(string key)
	{
		if (!string.IsNullOrEmpty(key))
		{
			EnsureLoaded();
			return table.ContainsKey(key);
		}
		return false;
	}

	public static string Format(string key, params object[] args)
	{
		int language = PlayerPrefs.GetInt("Language", 1);
		string format;
		if (string.IsNullOrEmpty(key))
		{
			format = "";
		}
		else
		{
			EnsureLoaded();
			format = Resolve(key, language);
		}
		return string.Format(format, args);
	}

	public static void Reload()
	{
		table = null;
	}
}
