using System.Collections.Generic;

public static class MassageProgress
{
	private static readonly int[] ActionExp = new int[10] { 10, 14, 20, 27, 38, 54, 75, 105, 148, 207 };

	private static readonly int[] LevelUpExp = new int[9] { 50, 80, 130, 210, 340, 540, 870, 1400, 2260 };

	public static int GetLevel(string part)
	{
		return Find(part)?.level ?? 1;
	}

	public static int GetExp(string part)
	{
		MassagePartProgress massagePartProgress = Find(part);
		return (massagePartProgress != null) ? massagePartProgress.exp : 0;
	}

	public static bool IsMaxLevel(string part)
	{
		int num = Find(part)?.level ?? 1;
		int maxLevel = MassageActionTable.GetMaxLevel(part);
		return num >= maxLevel;
	}

	public static int GetExpToNext(string part)
	{
		int num = Find(part)?.level ?? 1;
		int maxLevel = MassageActionTable.GetMaxLevel(part);
		if (num >= maxLevel)
		{
			return 0;
		}
		return LevelUpExp[num - 1];
	}

	public static void AddExp(string part, int actionNumber)
	{
		MassagePartProgress massagePartProgress = GetOrCreate(part);
		int maxLevel = MassageActionTable.GetMaxLevel(part);
		int[] actionExp = ActionExp;
		int num;
		if (actionNumber < 1)
		{
			num = 1;
		}
		else if (actionNumber > actionExp.Length)
		{
			num = actionExp.Length;
		}
		else
		{
			num = actionNumber;
		}
		massagePartProgress.exp += actionExp[num - 1];
		while (massagePartProgress.level < maxLevel)
		{
			if (massagePartProgress.exp < LevelUpExp[massagePartProgress.level - 1])
			{
				break;
			}
			massagePartProgress.exp -= LevelUpExp[massagePartProgress.level - 1];
			massagePartProgress.level++;
		}
		if (massagePartProgress.level >= maxLevel)
		{
			massagePartProgress.exp = 0;
		}
	}

	public static void SetLevel(string part, int level)
	{
		MassagePartProgress massagePartProgress = GetOrCreate(part);
		int maxLevel = MassageActionTable.GetMaxLevel(part);
		int level2;
		if (level < 1)
		{
			level2 = 1;
		}
		else if (level > maxLevel)
		{
			level2 = maxLevel;
		}
		else
		{
			level2 = level;
		}
		massagePartProgress.level = level2;
		massagePartProgress.exp = 0;
	}

	private static MassagePartProgress Find(string part)
	{
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		foreach (MassagePartProgress item in nowPlayer.massageParts)
		{
			if (item.part == part)
			{
				return item;
			}
		}
		return null;
	}

	private static MassagePartProgress GetOrCreate(string part)
	{
		MassagePartProgress massagePartProgress = Find(part);
		if (massagePartProgress == null)
		{
			massagePartProgress = new MassagePartProgress();
			massagePartProgress.part = part;
			DataManager.instance.nowPlayer.massageParts.Add(massagePartProgress);
		}
		return massagePartProgress;
	}
}
