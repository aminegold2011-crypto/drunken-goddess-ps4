using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;
using WRMY.Lobby;

public static class MassageLevelEffects
{
	public struct LevelEffect
	{
		public float relaxation;

		public float arousal;

		public float refusal;
	}

	private static Dictionary<int, LevelEffect> effects;

	private static void EnsureLoaded()
	{
		if (effects != null)
		{
			return;
		}
		effects = new Dictionary<int, LevelEffect>();
		TextAsset textAsset = Resources.Load<TextAsset>("MassageLevelEffects");
		if (textAsset != null)
		{
			string text = textAsset.text;
			List<List<string>> list = LanguageManager.ParseCsv(text);
			int result = 0;
			int num2 = 1;
			for (int num3 = 1; num3 < list.Count; num3 = num2)
			{
				List<string> list2 = list[num2];
				if (list2.Count >= 4)
				{
					string text2 = list2[0];
					string s = text2.Trim();
					if (int.TryParse(s, out result))
					{
						string text3 = list2[1];
						float relaxation = ParseFloat(text3);
						string text4 = list2[2];
						float arousal = ParseFloat(text4);
						string text5 = list2[3];
						float refusal = ParseFloat(text5);
						effects[result] = new LevelEffect
						{
							relaxation = relaxation,
							arousal = arousal,
							refusal = refusal
						};
					}
				}
				num2++;
			}
		}
		else
		{
			Debug.LogError("[MassageLevelEffects] CSV not found: Resources/MassageLevelEffects.csv");
		}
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

	public static LevelEffect Get(int level)
	{
		EnsureLoaded();
		if (effects == null)
		{
			throw new NullReferenceException();
		}
		if (effects.TryGetValue(level, out var value))
		{
			return value;
		}
		return new LevelEffect
		{
			relaxation = 0f,
			arousal = 0f,
			refusal = 0f
		};
	}

	public static int GetReactionCategory(int level, bool isRejected, float affection, float arousal)
	{
		if (isRejected)
		{
			return 5;
		}
		if (level <= 2)
		{
			return 1;
		}
		int affectionLevel = MassageState.GetAffectionLevel(affection);
		int num = affectionLevel + affectionLevel;
		int num2 = num + 2;
		if (arousal < 60f)
		{
			num2 = num;
		}
		int num3 = ((num2 >= 10) ? 10 : num2);
		int num4 = num3 - 4;
		if (level > num4)
		{
			if (level > num3)
			{
				int num5 = num3 + 1;
				int num6 = level - num5;
				return ((num6 != 0) ? 1 : 0) + 2;
			}
			return 4;
		}
		return 1;
	}

	public static string GetReactionAnimationName(int category)
	{
		switch (category)
		{
		case 2:
			return "Unsure";
		case 3:
			return "Flinch";
		case 4:
			return "Aroused";
		case 5:
			return "Reject";
		default:
			return "Normal";
		}
	}

	public static void Apply(MassageState state, int level, string part, bool startsPain)
	{
		LevelEffect levelEffect = Get(level);
		bool flag = state.relaxation < 100f;
		bool flag2 = !flag;
		float relaxation = levelEffect.relaxation;
		float arousal = levelEffect.arousal;
		if (PartCondition.Instance != null)
		{
			PartCondition.Instance.ModifyEffect(part, ref relaxation, ref arousal);
		}
		if (startsPain)
		{
			float num = PartCondition.Instance.PainStartRelaxation(levelEffect.relaxation);
		}
		bool arousalCounts = !flag2;
		ArinMood.ModifyEffect(state, ref relaxation, ref arousal, arousalCounts);
		if (!MRouteMassage.IsOn)
		{
			float num2 = relaxation + state.relaxation;
			if (0f > num2)
			{
				num2 = 0f;
			}
			else if (num2 > 200f)
			{
				num2 = 200f;
			}
			state.relaxation = num2;
		}
		if (flag2)
		{
			return;
		}
		float delta = arousal;
		if (arousal > 0f)
		{
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			float num3 = nowPlayer.s;
			if (nowPlayer.s < nowPlayer.m)
			{
				num3 = nowPlayer.m;
			}
			float num4 = num3 / 100f;
			float num5 = num4 + 1f;
			delta = arousal * num5;
		}
		float num6 = FertilityCycle.ScaleArousal(delta);
		float num7 = num6 + state.arousal;
		if (0f > num7)
		{
			num7 = 0f;
		}
		else if (num7 > 100f)
		{
			num7 = 100f;
		}
		state.arousal = num7;
	}
}
