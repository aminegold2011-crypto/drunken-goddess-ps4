using System;
using System.Collections.Generic;
using Cpp2ILInjected;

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
		//IL_0012: Expected I4, but got Obj
		int num = (int)Find(part);
		if (num != 0)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal2 @ rax_v3 (System.Int32)+1C]");
			return 0;
		}
		return num;
	}

	public static bool IsMaxLevel(string part)
	{
		//IL_0078: Expected Obj, but got I4
		//IL_008d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0092: Expected I4, but got Unknown
		int num = Find(part)?.level ?? 1;
		int maxLevel = MassageActionTable.GetMaxLevel(part);
		object obj = num - maxLevel;
		int num2 = num ^ maxLevel;
		int num3 = num ^ obj;
		int num4 = num2 & num3;
		bool flag = num4 < 0;
		bool flag2 = (nint)obj < 0;
		return flag2 == flag;
	}

	public static int GetExpToNext(string part)
	{
		//IL_006d: Expected Obj, but got I4
		//IL_00eb: Expected I4, but got Obj
		int num = Find(part)?.level ?? 1;
		int maxLevel = MassageActionTable.GetMaxLevel(part);
		if (num >= maxLevel)
		{
			return 0;
		}
		int[] levelUpExp = LevelUpExp;
		object obj = num - 1;
		if ((nint)obj < levelUpExp.Length)
		{
			return levelUpExp[obj];
		}
		IndexOutOfRangeException ex = new IndexOutOfRangeException();
		return (int)ex;
	}

	public static void AddExp(string part, int actionNumber)
	{
		//IL_01ba: Expected Obj, but got I4
		//IL_00da: Expected Obj, but got I4
		//IL_0121: Expected Obj, but got I4
		MassagePartProgress orCreate = GetOrCreate(part);
		int maxLevel = MassageActionTable.GetMaxLevel(part);
		int[] actionExp = ActionExp;
		int num;
		if (actionNumber >= 1)
		{
			bool flag = actionNumber <= actionExp.Length;
			num = actionNumber;
			if (!flag)
			{
				num = actionExp.Length;
			}
		}
		else
		{
			num = 1;
		}
		object obj = num - 1;
		int exp = orCreate.exp + actionExp[obj];
		orCreate.exp = exp;
		while (true)
		{
			if (orCreate.level < maxLevel)
			{
				int[] levelUpExp = LevelUpExp;
				object obj2 = orCreate.level - 1;
				if (orCreate.exp >= levelUpExp[obj2])
				{
					int[] levelUpExp2 = LevelUpExp;
					object obj3 = orCreate.level - 1;
					int exp2 = orCreate.exp - levelUpExp2[obj3];
					orCreate.exp = exp2;
					int level = orCreate.level + 1;
					orCreate.level = level;
					continue;
				}
				if (orCreate.level < maxLevel)
				{
					break;
				}
			}
			orCreate.exp = 0;
			break;
		}
	}

	public static void SetLevel(string part, int level)
	{
		MassagePartProgress orCreate = GetOrCreate(part);
		int maxLevel = MassageActionTable.GetMaxLevel(part);
		int level2;
		if (level >= 1)
		{
			bool flag = level <= maxLevel;
			level2 = level;
			if (!flag)
			{
				level2 = maxLevel;
			}
		}
		else
		{
			level2 = 1;
		}
		orCreate.level = level2;
		orCreate.exp = 0;
	}

	public unsafe static MassagePartProgress Find(string part)
	{
		//IL_003e: Expected VT, but got Ref
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		MassagePartProgress massagePartProgress = default;
		string text = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				bool flag = massagePartProgress == null;
				List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
				if (flag)
				{
					break;
				}
				if (massagePartProgress.part == text)
				{
					((List<MassagePartProgress>.Enumerator*)(&enumerator))->Dispose();
					return massagePartProgress;
				}
				continue;
			}
			((List<MassagePartProgress>.Enumerator*)(&enumerator))->Dispose();
			return null;
		}
		throw new NullReferenceException();
	}

	private static MassagePartProgress GetOrCreate(string part)
	{
		MassagePartProgress massagePartProgress = Find(part);
		if (massagePartProgress == null)
		{
			massagePartProgress = new MassagePartProgress();
			massagePartProgress.part = part;
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			List<object> massageParts = (List<object>)(object)nowPlayer.massageParts;
			int version = massageParts._version + 1;
			massageParts._version = version;
			object[] items = massageParts._items;
			if (massageParts._size >= items.Length)
			{
				massageParts.AddWithResize((object)massagePartProgress);
				return massagePartProgress;
			}
			int size = massageParts._size + 1;
			massageParts._size = size;
			if (massageParts._size >= items.Length)
			{
				return (MassagePartProgress)(object)new IndexOutOfRangeException();
			}
			int num = default;
			items[num] = massagePartProgress;
		}
		return massagePartProgress;
	}
}
