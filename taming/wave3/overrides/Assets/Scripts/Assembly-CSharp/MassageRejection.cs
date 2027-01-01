// tam23 audit annotation (HYPOTHESIS): a53 independent uninit-read-local scan of lifted
// MassageRejection.il found 6 methods / 18 locals read without stores: GetAwakeIndex (5),
// GetAwakeActions (5), IsJump (3), PrevLevel (1), Refusal (3), GetRejectionIndex (2).
// Cpp2IL also dropped the calls at @180003CD0; the candidate restores them as
// MassageLevelEffects.Get(action.level) and PartCondition.ModifyEffect(action.part, ...).
// Those dropped-call restorations and the uninit-local operands are HYPOTHESIS (IL loss);
// FlowMultiplier constants (1, 0.5, 1.25, 1.75, 2.5) and RejectionLevel=7 match the IL.
using System.Collections.Generic;

public static class MassageRejection
{
	private const int RejectionLevel = 7;

	// HYPOTHESIS (tam23 annotation): 5 lifted locals uninitialised (object/PartCondition/float); dropped @180003CD0 calls restored as MassageLevelEffects.Get + PartCondition.ModifyEffect; relaxation clamp 0..200 from IL.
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

	// HYPOTHESIS (tam23 annotation): 5 lifted locals uninitialised (object/PartCondition/float); dropped @180003CD0 calls restored as MassageLevelEffects.Get + PartCondition.ModifyEffect.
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

	// HYPOTHESIS (tam23 annotation): 3 lifted locals (object) read uninitialised; restored as MassageLevelEffects.Get(actions[i].level).refusal and PreviousLevel/jump computation.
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

	// HYPOTHESIS (tam23 annotation): 1 lifted local (object) read uninitialised; restored as the i <= 0 ? 1 : actions[i-1].level default.
	private static int PrevLevel(IReadOnlyList<MassageActionInfo> actions, int i)
	{
		if (i <= 0)
		{
			return 1;
		}
		return actions[i - 1].level;
	}

	// HYPOTHESIS (tam23 annotation): 3 lifted locals (object) read uninitialised; restored as MassageLevelEffects.Get(actions[i].level) and FlowMultiplier(jump) * refusal.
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

	// HYPOTHESIS (tam23 annotation): 2 lifted locals (object) read uninitialised; restored as the max-Refusal index scan and highest-level fallback.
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
