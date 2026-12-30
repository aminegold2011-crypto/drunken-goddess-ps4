using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;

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

	public readonly Dictionary<string, int> unlockedLevels;

	public readonly Dictionary<string, int> startLevels;

	public readonly HashSet<string> newActions;

	public bool IsRageOver
	{
		get
		{
			//IL_0010: Expected Obj, but got I4
			//IL_002a: Unknown result type (might be due to invalid IL or missing references)
			//IL_002f: Expected I4, but got Unknown
			object obj = rageCount - 3;
			int num = rageCount ^ 3;
			int num2 = rageCount ^ obj;
			int num3 = num & num2;
			bool flag = num3 < 0;
			bool flag2 = (nint)obj < 0;
			bool flag3 = obj == null;
			bool flag4 = flag2 == flag;
			bool flag5 = !flag3;
			return flag5 & flag4;
		}
	}

	public bool IsSessionOver
	{
		get
		{
			//IL_0048: Expected Obj, but got I4
			//IL_0062: Unknown result type (might be due to invalid IL or missing references)
			//IL_0067: Expected I4, but got Unknown
			float num = time * 60f;
			if (0.5f > num)
			{
				return true;
			}
			object obj = rageCount - 3;
			int num2 = rageCount ^ 3;
			int num3 = rageCount ^ obj;
			int num4 = num2 & num3;
			bool flag = num4 < 0;
			bool flag2 = (nint)obj < 0;
			bool flag3 = obj == null;
			bool flag4 = flag2 == flag;
			bool flag5 = !flag3;
			return flag5 & flag4;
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
				return (string)(object)new NullReferenceException();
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
		//IL_003f: Expected Obj, but got I4
		//IL_00e0: Expected I4, but got Obj
		float[] affectionLevelStarts = AffectionLevelStarts;
		int num = affectionLevelStarts.Length;
		if (affectionLevelStarts.Length > 1)
		{
			do
			{
				float[] affectionLevelStarts2 = AffectionLevelStarts;
				object obj = num - 1;
				if ((nint)obj < affectionLevelStarts2.Length)
				{
					if (affection < affectionLevelStarts2[obj])
					{
						num--;
						continue;
					}
					return num;
				}
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (int)ex;
			}
			while (num > 1);
		}
		return 1;
	}

	public static float AffectionLevelStart(int level)
	{
		//IL_0089: Expected Obj, but got I4
		float[] affectionLevelStarts = AffectionLevelStarts;
		int num;
		if (level >= 1)
		{
			bool flag = level <= affectionLevelStarts.Length;
			num = level;
			if (!flag)
			{
				num = affectionLevelStarts.Length;
			}
		}
		else
		{
			num = 1;
		}
		object obj = num - 1;
		return affectionLevelStarts[obj];
	}

	public int GetUnlockedLevel(string part)
	{
		//IL_00db: Expected I4, but got Obj
		int num = default;
		if (unlockedLevels != null)
		{
			if (unlockedLevels.TryGetValue(part, out var _))
			{
				goto IL_00c8;
			}
			num = MassageProgress.Find(part)?.level ?? 1;
			if (unlockedLevels != null)
			{
				((Dictionary<object, int>)(object)unlockedLevels)[(object)part] = num;
				if (startLevels != null)
				{
					((Dictionary<object, int>)(object)startLevels)[(object)part] = num;
					goto IL_00c8;
				}
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
		IL_00c8:
		return num;
	}

	public unsafe List<KeyValuePair<string, int>> ApplyLevelUps()
	{
		//IL_00f1: Expected Obj, but got I4
		//IL_01e1: Expected VT, but got Ref
		//IL_015d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0162: Expected Obj, but got Unknown
		//IL_0167: Expected I, but got Obj
		//IL_01fe: Expected Obj, but got Ref
		//IL_01f9: Expected native int or pointer, but got Obj
		List<KeyValuePair<string, int>> list = new List<KeyValuePair<string, int>>();
		if (unlockedLevels != null)
		{
			Dictionary<string, int>.KeyCollection keys = unlockedLevels.Keys;
			List<string> list2 = (List<string>)(object)new List<object>(keys);
			if (list2 != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator2 = default;
				List<object>.Enumerator enumerator = enumerator2;
				List<object>.Enumerator enumerator3 = default;
				string text = default;
				object arg = default;
				while (true)
				{
					if (!enumerator3.MoveNext())
					{
						((List<string>.Enumerator*)(&enumerator3))->Dispose();
						return list;
					}
					int num = MassageProgress.Find(text)?.level ?? 1;
					if (unlockedLevels != null)
					{
						int num2 = unlockedLevels[text];
						if (num <= num2)
						{
							continue;
						}
						object obj = num2 + 1;
						nint num3 = 0;
						while ((nint)obj <= num)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							string item = $"{text}|{arg}";
							if (newActions != null)
							{
								bool flag = newActions.Add(item);
								object obj2 = obj + 1;
								nint num4 = unchecked((nint)null);
								object obj3 = obj;
								num3 = 0;
								obj = obj2;
								continue;
							}
							throw new NullReferenceException();
						}
						if (unlockedLevels != null)
						{
							((Dictionary<object, int>)(object)unlockedLevels)[(object)text] = num;
							KeyValuePair<string, int> keyValuePair = new KeyValuePair<string, int>(text, num);
							bool flag2 = list == null;
							KeyValuePair<string, int> keyValuePair2 = (KeyValuePair<string, int>)(&keyValuePair);
							if (flag2)
							{
								break;
							}
							System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)list, new KeyValuePair<string, int>((string)(&enumerator2), 0));
							nint num4 = 0;
							enumerator = (List<object>.Enumerator)keyValuePair;
							continue;
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
		}
		throw new NullReferenceException();
	}

	public bool IsNewAction(string part, int number)
	{
		//IL_002b: Expected I4, but got Obj
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg = default;
		string item = $"{part}|{arg}";
		if (newActions != null)
		{
			return ((HashSet<object>)(object)newActions).Contains((object)item);
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	public void MarkActionSeen(string part, int number)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg = default;
		string item = $"{part}|{arg}";
		bool flag = ((HashSet<object>)(object)newActions).Remove((object)item);
	}

	public MassageState()
	{
		List<int> list = new List<int>();
		recentLevels = list;
		Dictionary<string, int> dictionary = new Dictionary<string, int>();
		unlockedLevels = dictionary;
		Dictionary<string, int> dictionary2 = new Dictionary<string, int>();
		startLevels = dictionary2;
		HashSet<string> hashSet = (HashSet<string>)(object)new HashSet<object>();
		newActions = hashSet;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
	}
}
