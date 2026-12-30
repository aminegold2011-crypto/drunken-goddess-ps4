using System;
using System.Text;

public static class LineFormat
{
	private static readonly (string withFinal, string withoutFinal)[] Pairs;

	public static string Format(string template, string value)
	{
		if (string.IsNullOrEmpty(template))
		{
			return template;
		}
		if (value == null)
		{
			value = "";
		}
		StringBuilder stringBuilder = new StringBuilder();
		int num = 0;
		while (num < template.Length)
		{
			int num2 = template.IndexOf("{0}", num, StringComparison.Ordinal);
			if (num2 < 0)
			{
				stringBuilder.Append(template, num, template.Length - num);
				break;
			}
			stringBuilder.Append(template, num, num2 - num);
			stringBuilder.Append(value);
			num = num2 + "{0}".Length;
			int num3 = FinalConsonant(value);
			if (num3 < 0)
			{
				continue;
			}
			for (int i = 0; i < Pairs.Length; i++)
			{
				(string withFinal, string withoutFinal) = Pairs[i];
				string text = null;
				if (Starts(template, num, withFinal))
				{
					text = withFinal;
				}
				else if (Starts(template, num, withoutFinal))
				{
					text = withoutFinal;
				}
				if (text == null)
				{
					continue;
				}
				int num4 = num + text.Length;
				if (num4 < template.Length && IsHangul(template, num4))
				{
					continue;
				}
				bool useWithout;
				if (withFinal == "으로")
				{
					if (num3 == 0)
					{
						useWithout = true;
					}
					else
					{
						useWithout = num3 - 8 == 0;
					}
				}
				else
				{
					useWithout = num3 == 0;
				}
				stringBuilder.Append(useWithout ? withoutFinal : withFinal);
				num += text.Length;
				break;
			}
		}
		return stringBuilder.ToString();
	}

	private static bool Starts(string text, int index, string part)
	{
		if (part == null || text == null)
		{
			throw new NullReferenceException();
		}
		if (index + part.Length > text.Length)
		{
			return false;
		}
		return string.CompareOrdinal(text, index, part, 0, part.Length) == 0;
	}

	private static bool IsHangul(string text, int index)
	{
		if (text == null)
		{
			throw new NullReferenceException();
		}
		if (index >= text.Length)
		{
			return false;
		}
		char c = text[index];
		return c >= '가' && c <= '힣';
	}

	private static int FinalConsonant(string value)
	{
		if (value == null)
		{
			throw new NullReferenceException();
		}
		string text = value.TrimEnd();
		if (text == null)
		{
			throw new NullReferenceException();
		}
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

	static LineFormat()
	{
		Pairs = new (string, string)[6]
		{
			("으로", "로"),
			("이랑", "랑"),
			("을", "를"),
			("이", "가"),
			("은", "는"),
			("과", "와")
		};
	}
}
