using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

public static class SleepCutActionTable
{
	private static Dictionary<string, List<SleepCutAction>> actionsByCut;

	public static List<SleepCutAction> GetActions(string cutId)
	{
		EnsureLoaded();
		if (actionsByCut != null)
		{
			if (actionsByCut.TryGetValue(cutId, out List<SleepCutAction> value))
			{
				return value;
			}
			return new List<SleepCutAction>();
		}
		return null;
	}

	private static void EnsureLoaded()
	{
		if (actionsByCut != null)
		{
			return;
		}
		actionsByCut = new Dictionary<string, List<SleepCutAction>>();
		TextAsset textAsset = Resources.Load<TextAsset>("SleepCutActions");
		if (textAsset != null)
		{
			string text = textAsset.text;
			List<List<string>> list = LanguageManager.ParseCsv(text);
			for (int i = 1; i < list.Count; i++)
			{
				List<string> list2 = list[i];
				if (list2.Count < 7 || string.IsNullOrWhiteSpace(list2[0]))
				{
					continue;
				}
				string key = list2[0].Trim();
				if (!actionsByCut.TryGetValue(key, out List<SleepCutAction> value))
				{
					value = new List<SleepCutAction>();
					actionsByCut[key] = value;
				}
				SleepCutAction sleepCutAction = new SleepCutAction();
				sleepCutAction.key = list2[1].Trim();
				sleepCutAction.animation = list2[2].Trim();
				sleepCutAction.mode = ParseMode(list2[3]);
				sleepCutAction.after = list2[4].Trim();
				sleepCutAction.relaxation = ParseFloat(list2[5]);
				sleepCutAction.arousal = ParseFloat(list2[6]);
				value.Add(sleepCutAction);
			}
		}
		else
		{
			Debug.LogError("[SleepCutActionTable] CSV not found: Resources/SleepCutActions.csv");
		}
	}

	private static SleepCutActionMode ParseMode(string text)
	{
		string text2 = text.Trim().ToLowerInvariant();
		if (text2 == "hold")
		{
			return SleepCutActionMode.Hold;
		}
		if (text2 == "braoff")
		{
			return SleepCutActionMode.BraOff;
		}
		return (text2 == "braon") ? SleepCutActionMode.BraOn : SleepCutActionMode.Loop;
	}

	private static float ParseFloat(string text)
	{
		string s = text.Trim();
		CultureInfo invariantCulture = CultureInfo.InvariantCulture;
		if (float.TryParse(s, NumberStyles.Float, invariantCulture, out float result))
		{
			return result;
		}
		return 0f;
	}
}
