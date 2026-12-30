using System;
using System.Collections.Generic;
using System.Text;

public static class DialogueMarkup
{
	public struct Item
	{
		public bool pause;

		public char letter;

		public int style;

		public bool Slow
		{
			get
			{
				return (style & 0x10) != 0;
			}
		}
	}

	public class Line
	{
		public readonly List<Item> items;

		public int VisibleCount;

		private int _baseSize;

		public Line(int baseSize)
		{
			items = new List<Item>();
			_baseSize = baseSize;
		}

		public string Build(int letters)
		{
			StringBuilder sb = new StringBuilder();
			int currentStyle = 0;
			int count = 0;
			foreach (Item item in items)
			{
				if (item.pause)
				{
					continue;
				}
				if (count >= letters)
				{
					break;
				}
				int style = item.style & ~0x10;
				if (style != currentStyle)
				{
					Close(sb, currentStyle);
					Open(sb, style);
					currentStyle = style;
				}
				sb.Append(item.letter);
				count++;
			}
			Close(sb, currentStyle);
			return sb.ToString();
		}

		private void Open(StringBuilder sb, int s)
		{
			if ((s & 8) != 0)
			{
				sb.Append("<b>");
			}
			if ((s & 1) != 0)
			{
				sb.Append("<color=").Append(Pink).Append('>');
			}
			if ((s & 6) != 0)
			{
				sb.Append("<size=").Append(SizeFor(s)).Append('>');
			}
		}

		private static void Close(StringBuilder sb, int s)
		{
			if ((s & 6) != 0)
			{
				sb.Append("</size>");
			}
			if ((s & 1) != 0)
			{
				sb.Append("</color>");
			}
			if ((s & 8) != 0)
			{
				sb.Append("</b>");
			}
		}

		private int SizeFor(int s)
		{
			float scale = 1f;
			if ((s & 2) != 0)
			{
				scale = 1.3f;
			}
			if ((s & 4) != 0)
			{
				scale *= 0.8f;
			}
			float size = (float)_baseSize * scale;
			int rounded = (int)Math.Round(size);
			return Math.Max(1, rounded);
		}
	}

	public static string Pink = "#FF6FA8";

	public const float BigScale = 1.3f;

	public const float SmallScale = 0.8f;

	public const float SlowFactor = 2.5f;

	private const int PinkBit = 1;

	private const int BigBit = 2;

	private const int SmallBit = 4;

	private const int BoldBit = 8;

	private const int SlowBit = 16;

	private static readonly string[] Names = new string[5] { "p", "big", "small", "b", "slow" };

	private static readonly int[] Bits = new int[5] { 1, 2, 4, 8, 16 };

	public static Line Parse(string raw, int baseSize)
	{
		Line line = new Line(baseSize);
		if (!string.IsNullOrEmpty(raw))
		{
			int style = 0;
			int i = 0;
			while (i < raw.Length)
			{
				char c = raw[i];
				if (c == '[')
				{
					if (TryMarker(raw, i, out int bit, out bool closing, out int length))
					{
						if (closing)
						{
							style &= ~bit;
						}
						else
						{
							style |= bit;
						}
						i += length;
						continue;
					}
				}
				else if (c == '#')
				{
					line.items.Add(new Item { pause = true });
					i++;
					continue;
				}
				line.items.Add(new Item { letter = c, style = style });
				line.VisibleCount++;
				i++;
			}
		}
		return line;
	}

	public static string Full(string raw, int baseSize)
	{
		return Parse(raw, baseSize).Build(int.MaxValue);
	}

	private static bool TryMarker(string s, int at, out int bit, out bool closing, out int length)
	{
		bit = 0;
		closing = false;
		length = 0;
		int end = s.IndexOf(']', at);
		if (end >= 0)
		{
			int start = at + 1;
			int count = end - at - 1;
			string text = s.Substring(start, count).Trim().ToLowerInvariant();
			if (text.StartsWith("/"))
			{
				closing = true;
				text = text.Substring(1);
			}
			for (int i = 0; i < Names.Length; i++)
			{
				if (text == Names[i] && i < Bits.Length)
				{
					bit = Bits[i];
					length = end - at + 1;
					return true;
				}
			}
		}
		return false;
	}
}
