using System;
using System.Runtime.CompilerServices;
using System.Text.RegularExpressions;
using Cpp2ILInjected;

public static class ArinHonorific
{
	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass3_0
	{
		public string name;

		public bool batchim;

		internal string _003CApply_003Eb__0(Match m)
		{
			//IL_011a: Expected Obj, but got I4
			//IL_00e2: Expected Obj, but got I4
			if (m != null)
			{
				GroupCollection groups = m.Groups;
				if (groups != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18149E770");
					Group obj = default;
					if (obj != null)
					{
						if (!obj.Success)
						{
							return name;
						}
						if (batchim)
						{
							GroupCollection groups2 = m.Groups;
							if (groups2 == null)
							{
								goto IL_0149;
							}
							object obj2 = 1;
						}
						else
						{
							GroupCollection groups2 = m.Groups;
							if (groups2 == null)
							{
								goto IL_0149;
							}
							object obj2 = 2;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18149E770");
						Capture capture = default;
						if (capture != null)
						{
							string value = capture.Value;
							return name + value;
						}
					}
				}
			}
			goto IL_0149;
			IL_0149:
			return (string)(object)new NullReferenceException();
		}
	}

	public const int CasualFromLevel = 3;

	private static readonly Regex Token;

	private static readonly string[] PlainNames;

	public static string Apply(string text, int language)
	{
		//IL_012b: Expected Obj, but got I4
		//IL_015a: Expected Obj, but got I8
		//IL_016d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0172: Expected Obj, but got Unknown
		//IL_01a4: Unknown result type (might be due to invalid IL or missing references)
		//IL_01a9: Expected Obj, but got Unknown
		_003C_003Ec__DisplayClass3_0 CS_0024_003C_003E8__locals10 = new _003C_003Ec__DisplayClass3_0();
		if (string.IsNullOrEmpty(text))
		{
			goto IL_01fe;
		}
		bool batchim;
		if (text != null)
		{
			int num = text.IndexOf("[arin", StringComparison.Ordinal);
			if (num < 0)
			{
				goto IL_01fe;
			}
			string name = Name(language);
			if (CS_0024_003C_003E8__locals10 != null)
			{
				CS_0024_003C_003E8__locals10.name = name;
				string text2 = CS_0024_003C_003E8__locals10.name;
				if (!string.IsNullOrEmpty(CS_0024_003C_003E8__locals10.name))
				{
					if (CS_0024_003C_003E8__locals10.name == null)
					{
						goto IL_020b;
					}
					int index = text2.Length - 1;
					char c = CS_0024_003C_003E8__locals10.name[index];
					object obj = 21504 + c;
					if ((nint)obj <= 11171)
					{
						object obj2 = (int)c + 4294923264L;
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
						object obj3 = 11171 + obj2;
						object obj4 = obj3 >> 4;
						object obj5 = obj4 >> 31;
						object obj6 = obj4 + obj5;
						object obj7 = obj6 * 28;
						object obj8 = obj2 - obj7;
						bool flag = obj8 == null;
						batchim = !flag;
						goto IL_0235;
					}
				}
				batchim = false;
				goto IL_0235;
			}
		}
		goto IL_020b;
		IL_020b:
		return (string)(object)new NullReferenceException();
		IL_0235:
		CS_0024_003C_003E8__locals10.batchim = batchim;
		MatchEvaluator evaluator = (Match m) =>
		{
			//IL_011a: Expected Obj, but got I4
			//IL_00e2: Expected Obj, but got I4
			if (m != null)
			{
				GroupCollection groups = m.Groups;
				if (groups != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18149E770");
					Group obj9 = default;
					if (obj9 != null)
					{
						if (!obj9.Success)
						{
							return CS_0024_003C_003E8__locals10.name;
						}
						if (CS_0024_003C_003E8__locals10.batchim)
						{
							GroupCollection groups2 = m.Groups;
							if (groups2 == null)
							{
								goto IL_0149;
							}
							object obj10 = 1;
						}
						else
						{
							GroupCollection groups2 = m.Groups;
							if (groups2 == null)
							{
								goto IL_0149;
							}
							object obj10 = 2;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18149E770");
						Capture capture = default;
						if (capture != null)
						{
							string value = capture.Value;
							return CS_0024_003C_003E8__locals10.name + value;
						}
					}
				}
			}
			goto IL_0149;
			IL_0149:
			return (string)(object)new NullReferenceException();
		};
		if (Token != null)
		{
			return Token.Replace(text, evaluator);
		}
		goto IL_020b;
		IL_01fe:
		return text;
	}

	public static string Name(int language)
	{
		int num;
		if (DataManager.instance != null)
		{
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				int affectionLevel = MassageState.GetAffectionLevel(nowPlayer.affection);
				num = affectionLevel;
				goto IL_01a5;
			}
		}
		num = 1;
		goto IL_01a5;
		IL_01a5:
		string[] plainNames;
		int num2;
		switch (language)
		{
		case 0:
		{
			bool flag2 = num < 3;
			string result = "アリン様";
			if (!flag2)
			{
				result = "アリンさん";
			}
			return result;
		}
		case 2:
		{
			bool flag3 = num < 3;
			string result2 = "아린 님";
			if (!flag3)
			{
				result2 = "아린 씨";
			}
			return result2;
		}
		default:
			{
				plainNames = PlainNames;
				if (language >= 0)
				{
					string[] plainNames2 = PlainNames;
					bool flag = language < plainNames2.Length;
					num2 = language;
					if (flag)
					{
						goto IL_015e;
					}
				}
				num2 = 1;
				goto IL_015e;
			}
			IL_015e:
			if (num2 < plainNames.Length)
			{
				return plainNames[num2];
			}
			return (string)(object)new IndexOutOfRangeException();
		}
	}

	private static bool HasFinalConsonant(string s)
	{
		//IL_0128: Expected I4, but got Obj
		//IL_006a: Expected Obj, but got I4
		//IL_0099: Expected Obj, but got I8
		//IL_00ac: Unknown result type (might be due to invalid IL or missing references)
		//IL_00b1: Expected Obj, but got Unknown
		//IL_00e3: Unknown result type (might be due to invalid IL or missing references)
		//IL_00e8: Expected Obj, but got Unknown
		if (!string.IsNullOrEmpty(s))
		{
			if (s == null)
			{
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			int index = s.Length - 1;
			char c = s[index];
			object obj = 21504 + c;
			if ((nint)obj <= 11171)
			{
				object obj2 = (int)c + 4294923264L;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
				object obj3 = 11171 + obj2;
				object obj4 = obj3 >> 4;
				object obj5 = obj4 >> 31;
				object obj6 = obj4 + obj5;
				object obj7 = obj6 * 28;
				object obj8 = obj2 - obj7;
				bool flag = obj8 == null;
				return !flag;
			}
		}
		return false;
	}

	private static int Level()
	{
		//IL_0091: Expected I4, but got Obj
		if (DataManager.instance != null)
		{
			DataManager instance = DataManager.instance;
			if ((object)DataManager.instance == null)
			{
				NullReferenceException ex = new NullReferenceException();
				return (int)ex;
			}
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				return MassageState.GetAffectionLevel(nowPlayer.affection);
			}
		}
		return 1;
	}

	static ArinHonorific()
	{
		Regex token = new Regex("\\[arin(?::([^/\\]]*)/([^\\]]*))?\\]");
		Token = token;
		PlainNames = new string[5] { "アリン", "Arin", "아린", "雅琳", "雅琳" };
	}
}
