using System.Collections.Generic;

public static class MassageRejection
{
	private const int RejectionLevel = 7;

	public static int GetAwakeIndex(IReadOnlyList<MassageActionInfo> actions, MassageState state)
	{
		float current = state.relaxation;
		int i = 0;
		while (i < actions.Count)
		{
			if (current < 100f)
			{
				break;
			}
			MassageActionInfo massageActionInfo = actions[i];
			MassageLevelEffects.LevelEffect levelEffect = MassageLevelEffects.Get(massageActionInfo.level);
			float relaxation = levelEffect.relaxation;
			float arousal = levelEffect.arousal;
			PartCondition partCondition = PartCondition.Instance;
			if (partCondition != null)
			{
				partCondition.ModifyEffect(massageActionInfo.part, ref relaxation, ref arousal);
			}
			float num = relaxation + current;
			if (0f > num)
			{
				current = 0f;
			}
			else if (num > 200f)
			{
				current = 200f;
			}
			else
			{
				current = num;
			}
			i++;
		}
		return i;
	}

	public static List<MassageActionInfo> GetAwakeActions(IReadOnlyList<MassageActionInfo> actions, MassageState state, out int awakeIndex)
	{
		float current = state.relaxation;
		int i = 0;
		while (i < actions.Count)
		{
			if (current < 100f)
			{
				break;
			}
			MassageActionInfo massageActionInfo = actions[i];
			MassageLevelEffects.LevelEffect levelEffect = MassageLevelEffects.Get(massageActionInfo.level);
			float relaxation = levelEffect.relaxation;
			float arousal = levelEffect.arousal;
			PartCondition partCondition = PartCondition.Instance;
			if (partCondition != null)
			{
				partCondition.ModifyEffect(massageActionInfo.part, ref relaxation, ref arousal);
			}
			float num = relaxation + current;
			if (0f > num)
			{
				current = 0f;
			}
			else if (num > 200f)
			{
				current = 200f;
			}
			else
			{
				current = num;
			}
			i++;
		}
		awakeIndex = i;
		List<MassageActionInfo> list = new List<MassageActionInfo>();
		for (int j = awakeIndex; j < actions.Count; j++)
		{
			list.Add(actions[j]);
		}
		return list;
	}

	public static float FlowMultiplier(int jump)
	{
		if (jump <= 0)
		{
			return 1f;
		}
		if (jump == 1)
		{
			return 0.5f;
		}
		if (jump == 2)
		{
			return 1.25f;
		}
		if (jump <= 4)
		{
			return 1.75f;
		}
		return 2.5f;
	}

	public static bool IsJump(IReadOnlyList<MassageActionInfo> actions, int i)
	{
		MassageActionInfo massageActionInfo = actions[i];
		if (MassageLevelEffects.Get(massageActionInfo.level).refusal <= 0f)
		{
			return false;
		}
		int jump = massageActionInfo.level - PrevLevel(actions, i);
		return FlowMultiplier(jump) > 1f;
	}

	private static int PrevLevel(IReadOnlyList<MassageActionInfo> actions, int i)
	{
		if (i <= 0)
		{
			return 1;
		}
		return actions[i - 1].level;
	}

	private static float Refusal(IReadOnlyList<MassageActionInfo> actions, int i)
	{
		MassageLevelEffects.LevelEffect levelEffect = MassageLevelEffects.Get(actions[i].level);
		if (levelEffect.refusal <= 0f)
		{
			return levelEffect.refusal;
		}
		int jump = actions[i].level - PrevLevel(actions, i);
		return FlowMultiplier(jump) * levelEffect.refusal;
	}

	public static float GetPercent(IReadOnlyList<MassageActionInfo> actions, MassageState state)
	{
		float num = 0f;
		for (int i = 0; i < actions.Count; i++)
		{
			num += Refusal(actions, i);
		}
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		float num2 = nowPlayer.affection / 100f;
		float num3 = 1f - num2;
		float num4 = state.arousal * 0.2f;
		float num5 = num3 * num - num4;
		if (0f < num5)
		{
			return num5;
		}
		return 0f;
	}

	public static int GetRejectionIndex(IReadOnlyList<MassageActionInfo> actions)
	{
		int i = 0;
		while (i < actions.Count)
		{
			if (actions[i].level >= 7)
			{
				return i;
			}
			i++;
		}
		float num = 0f;
		int num2 = -1;
		for (int j = 0; j < actions.Count; j++)
		{
			float num3 = Refusal(actions, j);
			if (num3 > num)
			{
				num = num3;
				num2 = j;
			}
		}
		if (num2 >= 0)
		{
			return num2;
		}
		int num4 = 0;
		for (int k = 1; k < actions.Count; k++)
		{
			if (actions[k].level > actions[num4].level)
			{
				num4 = k;
			}
		}
		return num4;
	}
}
