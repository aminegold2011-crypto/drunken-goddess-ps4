using System;
using System.Collections.Generic;

public class MassageState
{
	public bool arinPantyOn = true;

	public bool arinBraOn;

	public float totalTime = 60f;

	public float time = 60f;

	public float relaxation;

	public float arousal;

	public float ejaculation;

	public float orgasm;

	public float limit;

	public float mGauge;

	public float sGauge;

	public int suspicion;

	public readonly List<int> recentLevels;

	public int pussyWetLevel;

	public const int MaxRage = 3;

	public int rageCount;

	public int actionsDone;

	public int actionsRejected;

	public float otherMinutes;

	public int stiffTotal;

	public int stiffRelieved;

	public int requestsGiven;

	public int requestsObeyed;

	public int refusals;

	public bool smDeclined;

	public string lastRageContext;

	public bool lateForMassage;

	public const float LateStartMinutes = 5f;

	public bool lastActionRejected;

	public bool sulkingAfterIgnoredOrder;

	public bool hurtInCombo;

	public static string DebugIdleOverride;

	private static readonly float[] AffectionLevelStarts = new float[5] { 0f, 20f, 40f, 70f, 100f };

	private readonly Dictionary<string, int> unlockedLevels;

	private readonly Dictionary<string, int> startLevels;

	private readonly HashSet<string> newActions;

	public bool IsRageOver => rageCount >= 3;

	public bool IsSessionOver
	{
		get
		{
			float num = time * 60f;
			if (0.5f > num)
			{
				return true;
			}
			return rageCount >= 3;
		}
	}

	public bool IsTimeUp
	{
		get
		{
			float num = time * 60f;
			bool flag = 0.5f < num;
			float num2 = 0.5f - num;
			bool flag2 = num2 == 0f;
			bool flag3 = !flag;
			bool flag4 = !flag2;
			return flag4 & flag3;
		}
	}

	public IReadOnlyDictionary<string, int> SessionStartLevels => startLevels;

	public static bool IsDozingOrAsleep(float relaxation)
	{
		bool flag = relaxation < 90f;
		return !flag;
	}

	public static string GetIdleAnimationName(MassageState state, float affection)
	{
		string text;
		if (DebugIdleOverride == null)
		{
			if (state == null)
			{
				throw new NullReferenceException();
			}
			if (!(state.relaxation < 100f))
			{
				return "Asleep";
			}
			if (!(state.relaxation < 90f))
			{
				return "Dozing";
			}
			if (state.lastActionRejected || state.sulkingAfterIgnoredOrder || state.hurtInCombo)
			{
				return "Uncomfortable";
			}
			ArinMood.Mood mood = ArinMood.Get(state);
			text = ArinMood.FaceName(mood);
			if (text == null)
			{
				if (state.rageCount >= 1 && 30f > state.relaxation)
				{
					return "Tense";
				}
				if (!(state.arousal < 60f) && !(state.relaxation < 30f))
				{
					return "Excited";
				}
				if (state.relaxation < 70f)
				{
					bool flag = 70f < affection;
					string result = "Default2";
					if (!flag)
					{
						result = "Default1";
					}
					return result;
				}
				return "Languid";
			}
		}
		else
		{
			text = DebugIdleOverride;
		}
		return text;
	}

	public static int GetAffectionLevel(float affection)
	{
		int num = AffectionLevelStarts.Length;
		while (num > 1)
		{
			if (affection >= AffectionLevelStarts[num - 1])
			{
				return num;
			}
			num--;
		}
		return 1;
	}

	public static float AffectionLevelStart(int level)
	{
		float[] affectionLevelStarts = AffectionLevelStarts;
		int num;
		if (level < 1)
		{
			num = 1;
		}
		else if (level > affectionLevelStarts.Length)
		{
			num = affectionLevelStarts.Length;
		}
		else
		{
			num = level;
		}
		return affectionLevelStarts[num - 1];
	}

	public int GetUnlockedLevel(string part)
	{
		if (unlockedLevels == null)
		{
			throw new NullReferenceException();
		}
		int value;
		if (unlockedLevels.TryGetValue(part, out value))
		{
			return value;
		}
		int num = MassageProgress.GetLevel(part);
		if (unlockedLevels == null)
		{
			throw new NullReferenceException();
		}
		unlockedLevels[part] = num;
		if (startLevels == null)
		{
			throw new NullReferenceException();
		}
		startLevels[part] = num;
		return num;
	}

	public List<KeyValuePair<string, int>> ApplyLevelUps()
	{
		List<KeyValuePair<string, int>> list = new List<KeyValuePair<string, int>>();
		if (unlockedLevels == null)
		{
			throw new NullReferenceException();
		}
		List<string> list2 = new List<string>(unlockedLevels.Keys);
		foreach (string text in list2)
		{
			int num = MassageProgress.GetLevel(text);
			if (unlockedLevels == null)
			{
				throw new NullReferenceException();
			}
			int num2 = unlockedLevels[text];
			if (num <= num2)
			{
				continue;
			}
			for (int num3 = num2 + 1; num3 <= num; num3++)
			{
				string item = $"{text}|{num3}";
				if (newActions == null)
				{
					throw new NullReferenceException();
				}
				newActions.Add(item);
			}
			if (unlockedLevels == null)
			{
				throw new NullReferenceException();
			}
			unlockedLevels[text] = num;
			list.Add(new KeyValuePair<string, int>(text, num));
		}
		return list;
	}

	public bool IsNewAction(string part, int number)
	{
		string item = $"{part}|{number}";
		if (newActions == null)
		{
			throw new NullReferenceException();
		}
		return newActions.Contains(item);
	}

	public void MarkActionSeen(string part, int number)
	{
		string item = $"{part}|{number}";
		newActions.Remove(item);
	}

	public MassageState()
	{
		recentLevels = new List<int>();
		unlockedLevels = new Dictionary<string, int>();
		startLevels = new Dictionary<string, int>();
		newActions = new HashSet<string>();
	}
}
