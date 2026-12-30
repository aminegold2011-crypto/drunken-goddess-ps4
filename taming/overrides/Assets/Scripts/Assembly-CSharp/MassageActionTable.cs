using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

public static class MassageActionTable
{
	private const string CsvResourcePath = "MassageActions";

	private static List<MassageActionInfo> all;

	private static List<MassageActionInfo> selfActions;

	private static Dictionary<string, int> maxCountByPart;

	private static void EnsureLoaded()
	{
		if (all != null)
		{
			return;
		}
		List<MassageActionInfo> list = new List<MassageActionInfo>();
		all = list;
		Dictionary<string, int> dictionary = new Dictionary<string, int>();
		maxCountByPart = dictionary;
		TextAsset textAsset = Resources.Load<TextAsset>("MassageActions");
		if (textAsset != null)
		{
			Dictionary<string, int> dictionary2 = new Dictionary<string, int>();
			string text = textAsset.text;
			List<List<string>> rows = LanguageManager.ParseCsv(text);
			int value = 0;
			int value2 = 0;
			int result = 0;
			for (int i = 1; i < rows.Count; i++)
			{
				List<string> row = rows[i];
				if (row.Count < 4)
				{
					continue;
				}
				string s = row[3].Trim();
				if (!int.TryParse(s, out result))
				{
					continue;
				}
				string text2 = row[0];
				string text3 = text2.Trim();
				string text4 = row[1];
				string text5 = text4.Trim();
				string key = text3 + "|" + text5;
				dictionary2.TryGetValue(key, out value2);
				int num = (dictionary2[key] = value2 + 1);
				maxCountByPart.TryGetValue(text5, out value);
				if (num > value)
				{
					maxCountByPart[text5] = num;
				}
				MassageActionInfo massageActionInfo = new MassageActionInfo();
				massageActionInfo.pose = text3;
				massageActionInfo.part = text5;
				massageActionInfo.key = row[2].Trim();
				massageActionInfo.level = result;
				massageActionInfo.number = num;
				all.Add(massageActionInfo);
				value2 = num;
			}
			LoadSelfActions();
		}
		else
		{
			Debug.LogError("[MassageActionTable] CSV not found: Resources/MassageActions.csv");
		}
	}

	private static void LoadSelfActions()
	{
		List<MassageActionInfo> list = new List<MassageActionInfo>();
		selfActions = list;
		TextAsset textAsset = Resources.Load<TextAsset>("SelfActions");
		if (textAsset != null)
		{
			string text = textAsset.text;
			List<List<string>> rows = LanguageManager.ParseCsv(text);
			for (int i = 1; i < rows.Count; i++)
			{
				List<string> row = rows[i];
				if (row.Count < 4)
				{
					continue;
				}
				string value = row[0];
				if (string.IsNullOrWhiteSpace(value))
				{
					continue;
				}
				MassageActionInfo massageActionInfo = new MassageActionInfo();
				massageActionInfo.pose = "*";
				massageActionInfo.part = "self";
				massageActionInfo.key = row[0].Trim();
				massageActionInfo.level = 0;
				massageActionInfo.number = selfActions.Count + 1;
				massageActionInfo.ejaculation = ParseFloat(row[1]);
				massageActionInfo.m = ParseFloat(row[2]);
				massageActionInfo.unlockM = ParseFloat(row[3]);
				selfActions.Add(massageActionInfo);
			}
		}
		else
		{
			Debug.LogError("[MassageActionTable] CSV not found: Resources/SelfActions.csv");
		}
	}

	private static float ParseFloat(string value)
	{
		string s = value.Trim();
		CultureInfo invariantCulture = CultureInfo.InvariantCulture;
		if (float.TryParse(s, NumberStyles.Float, invariantCulture, out var result))
		{
			return result;
		}
		return 0f;
	}

	public static List<MassageActionInfo> GetActions(string pose, string part)
	{
		EnsureLoaded();
		if (part == "self")
		{
			return new List<MassageActionInfo>(selfActions);
		}
		List<MassageActionInfo> list = new List<MassageActionInfo>();
		foreach (MassageActionInfo item in all)
		{
			if (item.pose == pose && item.part == part)
			{
				list.Add(item);
			}
		}
		return list;
	}

	public static MassageActionInfo Find(string pose, string key)
	{
		EnsureLoaded();
		foreach (MassageActionInfo item in all)
		{
			if (item.pose == pose && item.key == key)
			{
				return item;
			}
		}
		return selfActions.Find((MassageActionInfo a) => a.key == key);
	}

	public static int GetMaxLevel(string part)
	{
		EnsureLoaded();
		int result = 1;
		if (maxCountByPart.TryGetValue(part, out var value))
		{
			result = value;
		}
		return result;
	}

	public static List<string> GetPoses()
	{
		EnsureLoaded();
		List<string> list = new List<string>();
		foreach (MassageActionInfo item in all)
		{
			string pose = item.pose;
			if (!list.Contains(pose))
			{
				list.Add(pose);
			}
		}
		return list;
	}

	public static List<string> GetParts(string pose)
	{
		EnsureLoaded();
		List<string> list = new List<string>();
		foreach (MassageActionInfo item in all)
		{
			if (item.pose == pose)
			{
				string part = item.part;
				if (!list.Contains(part))
				{
					list.Add(part);
				}
			}
		}
		return list;
	}

	public static IEnumerable<string> GetAllParts()
	{
		EnsureLoaded();
		return maxCountByPart.Keys;
	}
}
