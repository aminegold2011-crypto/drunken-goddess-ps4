// tam23 audit annotation (HYPOTHESIS): a53 independent uninit-read-local scan of the lifted
// BubbleLine.il found 2 methods / 4 locals read without stores: Build(int,int,int,string) local 1
// (string, 7 reads) and locals 18 (object, 2 reads) / 19 (int, 1 read); Build(int,int) local 4.
// The candidate restores these lost StringBuilder/format operands from the word/char/style lists;
// the restored expressions are HYPOTHESIS (Cpp2IL IL loss), not directly observed in IL.
using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

public class BubbleLine
{
	[Flags]
	private enum Style
	{
		None = 0,
		Pink = 1,
		Big = 2,
		Small = 4,
		Bold = 8,
		Slow = 0x10
	}

	public const float SlowFactor = 2.5f;

	private readonly List<char> chars;

	private readonly List<Style> styles;

	public readonly List<int> pauses;

	public readonly List<int> cues;

	public readonly List<int> faces;

	private static readonly Dictionary<string, Style> Tags = new Dictionary<string, Style>
	{
		{ "p", Style.Pink },
		{ "big", Style.Big },
		{ "small", Style.Small },
		{ "b", Style.Bold },
		{ "slow", Style.Slow }
	};

	public int Length => chars.Count;

	public IReadOnlyList<int> Cues => cues;

	public IReadOnlyList<int> Faces => faces;

	public int CueIndex
	{
		get
		{
			if (cues.Count > 0)
			{
				return cues[0];
			}
			return -1;
		}
	}

	public int PauseCount => pauses.Count;

	public IReadOnlyList<int> Pauses => pauses;

	public int SlowCount
	{
		get
		{
			int num = 0;
			for (int i = 0; i < styles.Count; i++)
			{
				if ((styles[i] & Style.Slow) != 0)
				{
					num++;
				}
			}
			return num;
		}
	}

	public string Plain => new string(chars.ToArray());

	public bool IsSlow(int index)
	{
		return (styles[index] & Style.Slow) != 0;
	}

	public BubbleLine(string source)
	{
		chars = new List<char>();
		styles = new List<Style>();
		pauses = new List<int>();
		cues = new List<int>();
		faces = new List<int>();
		if (string.IsNullOrEmpty(source))
		{
			return;
		}
		Style style = Style.None;
		Style value = Style.None;
		int i = 0;
		while (i < source.Length)
		{
			char c = source[i];
			if (c == '[')
			{
				int num = source.IndexOf(']', i + 1);
				if (num > i)
				{
					string text = source.Substring(i + 1, num - i - 1);
					string text2 = text.Trim().ToLowerInvariant();
					if (text2 == "cue" || text2 == "face")
					{
						if (text2 == "cue")
						{
							cues.Add(chars.Count);
						}
						else
						{
							faces.Add(chars.Count);
						}
						i = num + 1;
						continue;
					}
					bool flag = text2.StartsWith("/");
					string key = flag ? text2.Substring(1) : text2;
					if (Tags.TryGetValue(key, out value))
					{
						if (flag)
						{
							style &= ~value;
						}
						else
						{
							style |= value;
						}
						i = num + 1;
						continue;
					}
				}
			}
			else if (c == '\\')
			{
				if (i + 1 < source.Length && source[i + 1] == 'n')
				{
					while (chars.Count > 0 && chars[chars.Count - 1] == ' ')
					{
						chars.RemoveAt(chars.Count - 1);
						styles.RemoveAt(styles.Count - 1);
					}
					chars.Add('\n');
					styles.Add(style);
					i += 2;
					while (i < source.Length && source[i] == ' ')
					{
						i++;
					}
					continue;
				}
			}
			else if (c == '#')
			{
				if (i == 0 || source[i - 1] != '=')
				{
					pauses.Add(chars.Count);
					i++;
					continue;
				}
			}
			chars.Add(c);
			styles.Add(style);
			i++;
		}
	}

	// HYPOTHESIS (tam23 annotation): lifted IL local 4 is read uninitialised (lost StringBuilder/format arg); body restored from the inline Build overload.
	public string Build(int count, int baseFontSize)
	{
		return Build(0, count, baseFontSize, null);
	}

	// HYPOTHESIS (tam23 annotation): lifted IL reads locals 1/18/19 without stores (lost color/style/baseFontSize operands); restored from the fields and style flags.
	public string Build(int from, int to, int baseFontSize, string color)
	{
		int num = Mathf.Clamp(to, 0, chars.Count);
		StringBuilder stringBuilder = new StringBuilder();
		if (color != null)
		{
			stringBuilder.Append("<color=").Append(color).Append('>');
		}
		int num2 = Mathf.Clamp(from, 0, num);
		int i = num2;
		while (i < num)
		{
			Style style = styles[i];
			int num3 = i;
			while (num3 < num && styles[num3] == style)
			{
				num3++;
			}
			bool flag = (style & Style.Bold) != 0;
			bool flag2 = (style & Style.Pink) != 0;
			bool flag3 = flag2 && color == null;
			float num4 = ((style & Style.Big) != 0) ? 1.3f : 1f;
			float num5 = ((style & Style.Small) != 0) ? 0.8f : 1f;
			float num6 = num5 * num4;
			bool flag4 = Mathf.Approximately(num6, 1f);
			if (flag)
			{
				stringBuilder.Append("<b>");
			}
			if (flag3)
			{
				stringBuilder.Append("<color=#FF6FA8>");
			}
			if (!flag4)
			{
				int value = Mathf.RoundToInt((float)baseFontSize * num6);
				stringBuilder.Append("<size=").Append(value).Append('>');
			}
			for (int j = i; j < num3; j++)
			{
				stringBuilder.Append(chars[j]);
			}
			if (!flag4)
			{
				stringBuilder.Append("</size>");
			}
			if (flag3)
			{
				stringBuilder.Append("</color>");
			}
			if (flag)
			{
				stringBuilder.Append("</b>");
			}
			i = num3;
		}
		if (color != null)
		{
			stringBuilder.Append("</color>");
		}
		return stringBuilder.ToString();
	}
}
