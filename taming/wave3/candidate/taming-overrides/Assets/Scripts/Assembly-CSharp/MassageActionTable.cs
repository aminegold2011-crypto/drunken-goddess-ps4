using System;
using System.Collections.Generic;
using System.Globalization;
using System.Runtime.CompilerServices;
using UnityEngine;

// tam13 helper override (agent-11). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   MassageActionTable::EnsureLoaded (RVA 0x6b0e0), LoadSelfActions (0x6b430),
//   ParseFloat (0x6b694), GetActions (0x6b704), Find (0x6b8b8), GetMaxLevel (0x6baac),
//   GetPoses (0x6bb38), GetParts (0x6bc84), GetAllParts (0x6bdfc) and
//   <>c__DisplayClass8_0::<Find>b__0 (0x1c88cc).
// HYPOTHESIS: the lifted IL lost the MassageActionInfo field-store tokens in EnsureLoaded
// (IL_024d stfld masquerades as String::_stringLength, IL_025a/IL_025f/IL_0292/IL_0297 pop
// the values) and in LoadSelfActions (IL_00e8..IL_01d5). Field assignment below follows
// the five stored values per row and the MassageActionInfo declaration order: pose, part,
// key (CSV col 2), level (CSV col 3), number (per pose|part running count); self actions:
// pose "*", part "self", key col 0, level 0, number count+1, ejaculation/m/unlockM col 1..3.
// The lifted IL lowers List<T>/Dictionary enumeration to unresolved GetEnumerator calls
// (Cpp2IL decompiler-issue placeholder); restored to idiomatic foreach with the same
// predicates.
public static class MassageActionTable
{
	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass8_0
	{
		public string key;

		internal bool _003CFind_003Eb__0(MassageActionInfo a)
		{
			return a.key == key;
		}
	}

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
		all = new List<MassageActionInfo>();
		maxCountByPart = new Dictionary<string, int>();
		TextAsset textAsset = Resources.Load<TextAsset>(CsvResourcePath);
		if (textAsset == null)
		{
			Debug.LogError("[MassageActionTable] CSV not found: Resources/MassageActions.csv");
			return;
		}
		Dictionary<string, int> counts = new Dictionary<string, int>();
		List<List<string>> rows = LanguageManager.ParseCsv(textAsset.text);
		int maxCount = 0;
		int currentCount = 0;
		int level = 0;
		for (int i = 1; i < rows.Count; i++)
		{
			List<string> row = rows[i];
			if (row.Count < 4)
			{
				continue;
			}
			if (!int.TryParse(row[3].Trim(), out level))
			{
				continue;
			}
			string pose = row[0].Trim();
			string part = row[1].Trim();
			string countKey = pose + "|" + part;
			counts.TryGetValue(countKey, out currentCount);
			int number = currentCount + 1;
			counts[countKey] = number;
			maxCountByPart.TryGetValue(part, out maxCount);
			if (number > maxCount)
			{
				maxCountByPart[part] = number;
			}
			MassageActionInfo info = new MassageActionInfo();
			info.pose = pose;
			info.part = part;
			info.key = row[2].Trim();
			info.level = level;
			info.number = number;
			all.Add(info);
			currentCount = number;
		}
		LoadSelfActions();
	}

	private static void LoadSelfActions()
	{
		selfActions = new List<MassageActionInfo>();
		TextAsset textAsset = Resources.Load<TextAsset>("SelfActions");
		if (textAsset == null)
		{
			Debug.LogError("[MassageActionTable] CSV not found: Resources/SelfActions.csv");
			return;
		}
		List<List<string>> rows = LanguageManager.ParseCsv(textAsset.text);
		for (int i = 1; i < rows.Count; i++)
		{
			List<string> row = rows[i];
			if (row.Count < 4)
			{
				continue;
			}
			if (string.IsNullOrWhiteSpace(row[0]))
			{
				continue;
			}
			MassageActionInfo info = new MassageActionInfo();
			info.pose = "*";
			info.part = MassageActionInfo.SelfPart;
			info.key = row[0].Trim();
			info.level = 0;
			info.number = selfActions.Count + 1;
			info.ejaculation = ParseFloat(row[1]);
			info.m = ParseFloat(row[2]);
			info.unlockM = ParseFloat(row[3]);
			selfActions.Add(info);
		}
	}

	private static float ParseFloat(string value)
	{
		float result;
		if (float.TryParse(value.Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out result))
		{
			return result;
		}
		return 0f;
	}

	public static List<MassageActionInfo> GetActions(string pose, string part)
	{
		EnsureLoaded();
		if (part != MassageActionInfo.SelfPart)
		{
			List<MassageActionInfo> list = new List<MassageActionInfo>();
			foreach (MassageActionInfo info in all)
			{
				if (info.pose == pose && info.part == part)
				{
					list.Add(info);
				}
			}
			return list;
		}
		return new List<MassageActionInfo>(selfActions);
	}

	public static MassageActionInfo Find(string pose, string key)
	{
		_003C_003Ec__DisplayClass8_0 display = new _003C_003Ec__DisplayClass8_0();
		display.key = key;
		EnsureLoaded();
		foreach (MassageActionInfo info in all)
		{
			if (info.pose == pose && info.key == display.key)
			{
				return info;
			}
		}
		return selfActions.Find(display._003CFind_003Eb__0);
	}

	public static int GetMaxLevel(string part)
	{
		EnsureLoaded();
		int value;
		if (!maxCountByPart.TryGetValue(part, out value))
		{
			return 1;
		}
		return value;
	}

	public static List<string> GetPoses()
	{
		EnsureLoaded();
		List<string> list = new List<string>();
		foreach (MassageActionInfo info in all)
		{
			if (!list.Contains(info.pose))
			{
				list.Add(info.pose);
			}
		}
		return list;
	}

	public static List<string> GetParts(string pose)
	{
		EnsureLoaded();
		List<string> list = new List<string>();
		foreach (MassageActionInfo info in all)
		{
			if (info.pose == pose && !list.Contains(info.part))
			{
				list.Add(info.part);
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
