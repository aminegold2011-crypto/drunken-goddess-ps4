using System;
using System.Text;

// tam13 helper override (agent-11). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   LineFormat::Format (RVA 0x61dbc), Starts (0x62424), IsHangul (0x624e8),
//   FinalConsonant (0x625c8), .cctor (0x62718).
// The lifted IL preserves the control flow:
//   Format skips empty templates, substitutes every "{0}" with value (null -> ""), and after
//   each substitution tries to replace a Korean particle following the placeholder with the
//   correct form for the final consonant (Pairs: 으로/로, 이랑/랑, 을/를, 이/가, 은/는, 과/와).
//   A candidate particle followed immediately by another Hangul syllable is left untouched.
//   FinalConsonant returns (char - '가') % 28 (0 = no final consonant, 8 = ㄹ) or -1 when the
//   trimmed value is empty or does not end in a Hangul syllable.
// HYPOTHESIS: the lifted IL lost the imul operand in FinalConsonant and unloaded tuple/string
// operands in Format (replaced with "Unmanaged memory load" notes); the modulo-28 rule and the
// 으로/로 exception (fc == 0 || fc == 8) are restored from the remaining arithmetic and the
// pair table. The trailing StringBuilder.ToString() call in Format was lifted as an unresolved
// indirect jump; restored as sb.ToString().
public static class LineFormat
{
	private static readonly (string withFinal, string withoutFinal)[] Pairs = new (string, string)[6]
	{
		("으로", "로"),
		("이랑", "랑"),
		("을", "를"),
		("이", "가"),
		("은", "는"),
		("과", "와")
	};

	public static string Format(string template, string value)
	{
		if (string.IsNullOrEmpty(template))
		{
			return template;
		}
		string text = ((value != null) ? value : "");
		StringBuilder stringBuilder = new StringBuilder();
		int num = 0;
		while (num < template.Length)
		{
			int num2 = template.IndexOf("{0}", num, StringComparison.Ordinal);
			if (num2 < 0)
			{
				stringBuilder.Append(template, num, template.Length - num);
				return stringBuilder.ToString();
			}
			stringBuilder.Append(template, num, num2 - num);
			stringBuilder.Append(text);
			num = num2 + "{0}".Length;
			int num3 = FinalConsonant(text);
			if (num3 < 0)
			{
				continue;
			}
			for (int i = 0; i < Pairs.Length; i++)
			{
				(string withFinal, string withoutFinal) tuple = Pairs[i];
				string text2 = null;
				if (Starts(template, num, tuple.withFinal))
				{
					text2 = tuple.withFinal;
				}
				else if (Starts(template, num, tuple.withoutFinal))
				{
					text2 = tuple.withoutFinal;
				}
				if (text2 == null)
				{
					continue;
				}
				if (IsHangul(template, num + text2.Length))
				{
					continue;
				}
				bool flag = ((tuple.withFinal == "으로") ? (num3 == 0 || num3 == 8) : (num3 == 0));
				stringBuilder.Append(flag ? tuple.withoutFinal : tuple.withFinal);
				num += text2.Length;
				break;
			}
		}
		return stringBuilder.ToString();
	}

	private static bool Starts(string text, int index, string part)
	{
		if (index + part.Length > text.Length)
		{
			return false;
		}
		return string.CompareOrdinal(text, index, part, 0, part.Length) == 0;
	}

	private static bool IsHangul(string text, int index)
	{
		if (index >= text.Length)
		{
			return false;
		}
		char c = text[index];
		return c >= '가' && c <= '힣';
	}

	private static int FinalConsonant(string value)
	{
		string text = value.TrimEnd();
		if (text.Length == 0)
		{
			return -1;
		}
		char c = text[text.Length - 1];
		if (c < '가' || c > '힣')
		{
			return -1;
		}
		return (c - '가') % 28;
	}
}
