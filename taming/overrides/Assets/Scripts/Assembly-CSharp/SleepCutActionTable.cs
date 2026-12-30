using System;
using System.Collections.Generic;
using System.Globalization;
using Cpp2ILInjected;
using UnityEngine;

public static class SleepCutActionTable
{
	public static Dictionary<string, List<SleepCutAction>> actionsByCut;

	public static List<SleepCutAction> GetActions(string cutId)
	{
		EnsureLoaded();
		if (actionsByCut != null)
		{
			if (((Dictionary<object, object>)(object)actionsByCut).TryGetValue((object)cutId, out object value))
			{
				return (List<SleepCutAction>)value;
			}
			return new List<SleepCutAction>();
		}
		return (List<SleepCutAction>)(object)new NullReferenceException();
	}

	public static void EnsureLoaded()
	{
		if (actionsByCut != null)
		{
			return;
		}
		Dictionary<string, List<SleepCutAction>> dictionary = new Dictionary<string, List<SleepCutAction>>();
		actionsByCut = dictionary;
		TextAsset textAsset = Resources.Load<TextAsset>("SleepCutActions");
		if (textAsset != null)
		{
			string text = textAsset.text;
			List<List<string>> list = LanguageManager.ParseCsv(text);
			object value = null;
			int num = 1;
			for (int num2 = 1; num2 < list.Count; num2 = num)
			{
				List<string> list2 = list[num];
				if (list2.Count >= 7)
				{
					string value2 = list2[0];
					if (!string.IsNullOrWhiteSpace(value2))
					{
						string text2 = list2[0];
						string key = text2.Trim();
						if (!((Dictionary<object, object>)(object)actionsByCut).TryGetValue((object)key, out value))
						{
							List<SleepCutAction> list3 = new List<SleepCutAction>();
							((Dictionary<object, object>)(object)actionsByCut)[(object)key] = list3;
							value = list3;
						}
						SleepCutAction sleepCutAction = new SleepCutAction();
						string text3 = list2[1];
						string key2 = text3.Trim();
						sleepCutAction.key = key2;
						string text4 = list2[2];
						string animation = text4.Trim();
						sleepCutAction.animation = animation;
						string text5 = list2[3];
						SleepCutActionMode mode = ParseMode(text5);
						sleepCutAction.mode = mode;
						string text6 = list2[4];
						string after = text6.Trim();
						sleepCutAction.after = after;
						string text7 = list2[5];
						float relaxation = ParseFloat(text7);
						sleepCutAction.relaxation = relaxation;
						string text8 = list2[6];
						float arousal = ParseFloat(text8);
						sleepCutAction.arousal = arousal;
						((List<SleepCutAction>)value).Add(sleepCutAction);
					}
				}
				num++;
			}
		}
		else
		{
			Debug.LogError("[SleepCutActionTable] CSV not found: Resources/SleepCutActions.csv");
		}
	}

	private static SleepCutActionMode ParseMode(string text)
	{
		// Reconstructed from Assembly-CSharp.dll IL (ParseMode @ RVA 0x9f024):
		// null text/trimmed-text paths throw NullReferenceException (original Cpp2IL
		// emitted `new NullReferenceException(); ret`); "hold"->1, "braoff"->2,
		// "braon"->3 (neg & 3), anything else->0 (Loop).
		if (text == null)
		{
			throw new NullReferenceException();
		}
		string text2 = text.Trim();
		if (text2 == null)
		{
			throw new NullReferenceException();
		}
		string text3 = text2.ToLowerInvariant();
		if (text3 == "hold")
		{
			return SleepCutActionMode.Hold;
		}
		if (text3 == "braoff")
		{
			return SleepCutActionMode.BraOff;
		}
		if (text3 == "braon")
		{
			return SleepCutActionMode.BraOn;
		}
		return SleepCutActionMode.Loop;
	}

	private static float ParseFloat(string text)
	{
		string s = text.Trim();
		CultureInfo invariantCulture = CultureInfo.InvariantCulture;
		if (float.TryParse(s, NumberStyles.Float, invariantCulture, out var result))
		{
			return result;
		}
		return 0f;
	}
}
