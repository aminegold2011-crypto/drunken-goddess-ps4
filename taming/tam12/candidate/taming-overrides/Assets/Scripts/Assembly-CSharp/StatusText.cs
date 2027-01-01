using System;
using System.Collections.Generic;
using UnityEngine;

public static class StatusText
{
	private static Dictionary<string, string[]> table;

	public static string[] Times => S("status.times");

	public static string[] T(string kr, string jp = null, string en = null, string tw = null, string cn = null)
	{
		return new string[5] { jp, en, kr, tw, cn };
	}

	public static string[] S(string key)
	{
		if (table == null)
		{
			Load();
		}
		if (table.TryGetValue(key, out var value))
		{
			return value;
		}
		return new string[5] { key, key, key, key, key };
	}

	private static void Load()
	{
		table = new Dictionary<string, string[]>();
		TextAsset textAsset = Resources.Load<TextAsset>("Localization/StatusTexts");
		if (textAsset != null)
		{
			string text = textAsset.text;
			List<List<string>> list = LanguageManager.ParseCsv(text);
			for (int i = 1; i < list.Count; i++)
			{
				List<string> list2 = list[i];
				if (list2.Count >= 6)
				{
					string key = list2[0];
					if (!string.IsNullOrEmpty(key))
					{
						string[] array = new string[5];
						array[0] = Cell(list2[1]);
						array[1] = Cell(list2[2]);
						array[2] = Cell(list2[3]);
						array[3] = Cell(list2[4]);
						array[4] = Cell(list2[5]);
						table[key] = array;
					}
				}
			}
		}
		else
		{
			Debug.LogError("[StatusText] Missing Resources/Localization/StatusTexts.csv");
		}
	}

	private static string Cell(string value)
	{
		if (string.IsNullOrEmpty(value))
		{
			return null;
		}
		return value.Replace("\\n", "\n");
	}

	public static string Get(string[] t, int lang)
	{
		if (lang < t.Length)
		{
			if (!string.IsNullOrEmpty(t[lang]))
			{
				return t[lang];
			}
			if (t.Length > 2)
			{
				return t[2];
			}
		}
		throw new IndexOutOfRangeException();
	}

	public static string Pick(string[][] table, int index, int lang)
	{
		int num = index;
		if (num >= 0)
		{
			int num2 = table.Length - 1;
			if (num > num2)
			{
				num = num2;
			}
		}
		else
		{
			num = 0;
		}
		if (num < table.Length)
		{
			int num3 = num;
			if (num3 < table.Length)
			{
				string[] array = table[num3];
				if (lang < array.Length)
				{
					if (!string.IsNullOrEmpty(array[lang]))
					{
						return array[lang];
					}
					if (array.Length > 2)
					{
						return array[2];
					}
				}
			}
		}
		throw new IndexOutOfRangeException();
	}
}
