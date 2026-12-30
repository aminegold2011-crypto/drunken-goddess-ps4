using System;
using System.Collections.Generic;
using System.Globalization;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

public static class MassageActionTable
{
	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass8_0
	{
		public string key;

		internal bool _003CFind_003Eb__0(MassageActionInfo a)
		{
			//IL_0048: Expected I4, but got Obj
			if (a != null)
			{
				return a.key == key;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	private const string CsvResourcePath = "MassageActions";

	private static List<MassageActionInfo> all;

	private static List<MassageActionInfo> selfActions;

	private static Dictionary<string, int> maxCountByPart;

	private static void EnsureLoaded()
	{
		//IL_025a: Expected I4, but got Obj
		if (all != null)
		{
			return;
		}
		List<MassageActionInfo> list = new List<MassageActionInfo>();
		all = list;
		Dictionary<string, int> dictionary = new Dictionary<string, int>();
		maxCountByPart = dictionary;
		TextAsset textAsset = Resources.Load<TextAsset>("MassageActions");
		if (textAsset != null)
		{
			Dictionary<string, int> dictionary2 = new Dictionary<string, int>();
			string text = textAsset.text;
			List<List<string>> list2 = LanguageManager.ParseCsv(text);
			int value = 0;
			int value2 = 0;
			int result = 0;
			int num = 1;
			for (int num2 = 1; num2 < list2._size; num2 = num)
			{
				List<string> list3 = list2[num];
				if (list3._size >= 4)
				{
					string text2 = list3[3];
					string s = text2.Trim();
					if (int.TryParse(s, out result))
					{
						string text3 = list3[0];
						string text4 = text3.Trim();
						string text5 = list3[1];
						string text6 = text5.Trim();
						string key = text4 + "|" + text6;
						bool flag = dictionary2.TryGetValue(key, out value2);
						int num3 = (((Dictionary<object, int>)(object)dictionary2)[(object)key] = value2 + 1);
						bool flag2 = maxCountByPart.TryGetValue(text6, out value);
						if (num3 > value)
						{
							((Dictionary<object, int>)(object)maxCountByPart)[(object)text6] = num3;
						}
						MassageActionInfo massageActionInfo = new MassageActionInfo();
						((string)(object)massageActionInfo).Length = (int)text4;
						string text7 = list3[2];
						string text8 = text7.Trim();
						all.Add(massageActionInfo);
						value2 = num3;
					}
				}
				num++;
			}
			LoadSelfActions();
		}
		else
		{
			Debug.LogError("[MassageActionTable] CSV not found: Resources/MassageActions.csv");
		}
	}

	private static void LoadSelfActions()
	{
		//IL_00f6: Expected I4, but got Obj
		//IL_0156: Expected Obj, but got I4
		List<MassageActionInfo> list = new List<MassageActionInfo>();
		selfActions = list;
		TextAsset textAsset = Resources.Load<TextAsset>("SelfActions");
		if (textAsset != null)
		{
			string text = textAsset.text;
			List<List<string>> list2 = LanguageManager.ParseCsv(text);
			int num = 1;
			for (int num2 = 1; num2 < list2._size; num2 = num)
			{
				List<string> list3 = list2[num];
				if (list3._size >= 4)
				{
					string value = list3[0];
					if (!string.IsNullOrWhiteSpace(value))
					{
						MassageActionInfo massageActionInfo = new MassageActionInfo();
						((string)(object)massageActionInfo).Length = (int)"*";
						string text2 = list3[0];
						string text3 = text2.Trim();
						_ = 0;
						List<MassageActionInfo> list4 = selfActions;
						object obj = list4._size + 1;
						string value2 = list3[1];
						float num3 = ParseFloat(value2);
						string value3 = list3[2];
						float num4 = ParseFloat(value3);
						string value4 = list3[3];
						float num5 = ParseFloat(value4);
						selfActions.Add(massageActionInfo);
					}
				}
				num++;
			}
		}
		else
		{
			Debug.LogError("[MassageActionTable] CSV not found: Resources/SelfActions.csv");
		}
	}

	private static float ParseFloat(string value)
	{
		//IL_0063: Expected F4, but got I4
		string s = value.Trim();
		CultureInfo invariantCulture = CultureInfo.InvariantCulture;
		if (float.TryParse(s, NumberStyles.Float, invariantCulture, out var result))
		{
			return result;
		}
		return 0f;
	}

	public unsafe static List<MassageActionInfo> GetActions(string pose, string part)
	{
		//IL_0059: Expected VT, but got Ref
		EnsureLoaded();
		List<MassageActionInfo> list;
		if (part != "self")
		{
			list = new List<MassageActionInfo>();
			if (all == null)
			{
				return (List<MassageActionInfo>)(object)new NullReferenceException();
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			MassageActionInfo massageActionInfo = default;
			while (enumerator.MoveNext())
			{
				bool flag = massageActionInfo == null;
				List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
				if (!flag)
				{
					if (massageActionInfo.pose == pose)
					{
						if (massageActionInfo == null)
						{
							throw new NullReferenceException();
						}
						if (massageActionInfo.part == part)
						{
							list.Add(massageActionInfo);
						}
					}
					continue;
				}
				throw new NullReferenceException();
			}
			((List<MassageActionInfo>.Enumerator*)(&enumerator))->Dispose();
		}
		else
		{
			list = (List<MassageActionInfo>)(object)new List<object>(selfActions);
		}
		return list;
	}

	public unsafe static MassageActionInfo Find(string pose, string key)
	{
		//IL_0063: Expected VT, but got Ref
		_003C_003Ec__DisplayClass8_0 CS_0024_003C_003E8__locals4 = new _003C_003Ec__DisplayClass8_0();
		if (CS_0024_003C_003E8__locals4 != null)
		{
			CS_0024_003C_003E8__locals4.key = key;
			EnsureLoaded();
			if (all != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				MassageActionInfo massageActionInfo = default;
				while (enumerator.MoveNext())
				{
					bool flag = massageActionInfo == null;
					List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (!flag)
					{
						if (massageActionInfo.pose == pose)
						{
							if (massageActionInfo == null)
							{
								throw new NullReferenceException();
							}
							if (massageActionInfo.key == CS_0024_003C_003E8__locals4.key)
							{
								((List<MassageActionInfo>.Enumerator*)(&enumerator))->Dispose();
								return massageActionInfo;
							}
						}
						continue;
					}
					throw new NullReferenceException();
				}
				((List<MassageActionInfo>.Enumerator*)(&enumerator))->Dispose();
				Predicate<MassageActionInfo> match = (Predicate<object>)((MassageActionInfo a) =>
				{
					//IL_0048: Expected I4, but got Obj
					if (a == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					return a.key == CS_0024_003C_003E8__locals4.key;
				});
				if (selfActions != null)
				{
					return selfActions.Find(match);
				}
			}
		}
		throw new NullReferenceException();
	}

	public static int GetMaxLevel(string part)
	{
		//IL_0058: Expected I4, but got Obj
		EnsureLoaded();
		if (maxCountByPart != null)
		{
			bool flag = maxCountByPart.TryGetValue(part, out var value);
			bool flag2 = !flag;
			int result = 1;
			if (!flag2)
			{
				result = value;
			}
			return result;
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
	}

	public unsafe static List<string> GetPoses()
	{
		//IL_0033: Expected VT, but got Ref
		//IL_0058: Expected VT, but got Ref
		//IL_007b: Expected Obj, but got I
		//IL_00c0: Expected Obj, but got I
		EnsureLoaded();
		List<string> list = new List<string>();
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		object obj = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				bool flag = obj == null;
				List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
				if (!flag)
				{
					bool flag2 = list == null;
					enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (!flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ stack_-30+10]");
						if (!((List<object>)(object)list).Contains((object)0))
						{
							if (obj == null)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ stack_-30+10]");
							list.Add((string)0);
						}
						continue;
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<MassageActionInfo>.Enumerator*)(&enumerator))->Dispose();
			return list;
		}
		throw new NullReferenceException();
	}

	public unsafe static List<string> GetParts(string pose)
	{
		//IL_0033: Expected VT, but got Ref
		//IL_0056: Expected Obj, but got I
		//IL_00c3: Expected Obj, but got I
		//IL_00eb: Expected Obj, but got I
		EnsureLoaded();
		List<string> list = new List<string>();
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		object obj = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				bool flag = obj == null;
				List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v73 @ stack_-30+10]");
					if ((string)0 == pose)
					{
						if (obj == null)
						{
							throw new NullReferenceException();
						}
						if (list == null)
						{
							break;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v73 @ stack_-30+18]");
						if (!((List<object>)(object)list).Contains((object)0))
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v73 @ stack_-30+18]");
							list.Add((string)0);
						}
					}
					continue;
				}
				throw new NullReferenceException();
			}
			((List<MassageActionInfo>.Enumerator*)(&enumerator))->Dispose();
			return list;
		}
		throw new NullReferenceException();
	}

	public static IEnumerable<string> GetAllParts()
	{
		EnsureLoaded();
		if (maxCountByPart != null)
		{
			return maxCountByPart.Keys;
		}
		return (IEnumerable<string>)new NullReferenceException();
	}
}
