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
			Group group = m.Groups[1];
			if (!group.Success)
			{
				return name;
			}
			int num = (batchim ? 1 : 2);
			Capture capture = m.Groups[num];
			return name + capture.Value;
		}
	}

	public const int CasualFromLevel = 3;

	private static readonly Regex Token;

	private static readonly string[] PlainNames;

	public static string Apply(string text, int language)
	{
		_003C_003Ec__DisplayClass3_0 CS_0024_003C_003E8__locals10 = new _003C_003Ec__DisplayClass3_0();
		if (string.IsNullOrEmpty(text))
		{
			return text;
		}
		if (text.IndexOf("[arin", StringComparison.Ordinal) < 0)
		{
			return text;
		}
		string name = Name(language);
		CS_0024_003C_003E8__locals10.name = name;
		bool batchim = false;
		if (!string.IsNullOrEmpty(CS_0024_003C_003E8__locals10.name))
		{
			char c = CS_0024_003C_003E8__locals10.name[CS_0024_003C_003E8__locals10.name.Length - 1];
			if ((uint)(21504 + c) <= 11171u)
			{
				int num = (int)c + -44032;
				batchim = num % 28 != 0;
			}
		}
		CS_0024_003C_003E8__locals10.batchim = batchim;
		MatchEvaluator evaluator = new MatchEvaluator(CS_0024_003C_003E8__locals10._003CApply_003Eb__0);
		return Token.Replace(text, evaluator);
	}

	public static string Name(int language)
	{
		int num = 1;
		if (DataManager.instance != null)
		{
			PlayerData nowPlayer = DataManager.instance.nowPlayer;
			if (nowPlayer != null)
			{
				num = MassageState.GetAffectionLevel(nowPlayer.affection);
			}
		}
		if (language == 0)
		{
			if (num >= 3)
			{
				return "アリンさん";
			}
			return "アリン様";
		}
		if (language == 2)
		{
			if (num >= 3)
			{
				return "아린 씨";
			}
			return "아린 님";
		}
		int num2 = ((language >= 0 && language < PlainNames.Length) ? language : 1);
		if (num2 < PlainNames.Length)
		{
			return PlainNames[num2];
		}
		throw new IndexOutOfRangeException();
	}

	private static bool HasFinalConsonant(string s)
	{
		if (string.IsNullOrEmpty(s))
		{
			return false;
		}
		char c = s[s.Length - 1];
		if ((uint)(21504 + c) > 11171u)
		{
			return false;
		}
		int num = (int)c + -44032;
		return num % 28 != 0;
	}

	private static int Level()
	{
		if (DataManager.instance != null)
		{
			PlayerData nowPlayer = DataManager.instance.nowPlayer;
			if (nowPlayer != null)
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
