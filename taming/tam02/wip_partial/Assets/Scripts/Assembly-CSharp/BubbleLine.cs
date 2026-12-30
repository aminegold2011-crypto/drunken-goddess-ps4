using System;
using System.Collections.Generic;
using System.Text;
using Cpp2ILInjected;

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

	private readonly List<int> pauses;

	private readonly List<int> cues;

	private readonly List<int> faces;

	private static readonly Dictionary<string, Style> Tags = new Dictionary<string, Style>
	{
		{
			(object)"p",
			(System.Int32Enum)1
		},
		{
			(object)"big",
			(System.Int32Enum)2
		},
		{
			(object)"small",
			(System.Int32Enum)4
		},
		{
			(object)"b",
			(System.Int32Enum)8
		},
		{
			(object)"slow",
			(System.Int32Enum)16
		}
	};

	public int Length
	{
		get
		{
			//IL_0020: Expected I4, but got Obj
			List<char> list = chars;
			if (chars != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v27 @ rax_v2 (System.Collections.Generic.List`1<System.Char>)+18]");
				return 0;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}
	}

	public IReadOnlyList<int> Cues => cues;

	public IReadOnlyList<int> Faces => faces;

	public int CueIndex
	{
		get
		{
			//IL_005e: Expected I4, but got Obj
			//IL_0050: Expected I4, but got I8
			List<int> list = cues;
			if (cues != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v29 @ rax_v2 (System.Collections.Generic.List`1<System.Int32>)+18]");
				if ((nint)0 > (nint)0)
				{
					return cues[0];
				}
				return -1;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}
	}

	public int PauseCount
	{
		get
		{
			//IL_0020: Expected I4, but got Obj
			List<int> list = pauses;
			if (pauses != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v27 @ rax_v2 (System.Collections.Generic.List`1<System.Int32>)+18]");
				return 0;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}
	}

	public IReadOnlyList<int> Pauses => pauses;

	public int SlowCount
	{
		get
		{
			//IL_00c1: Expected I4, but got Obj
			//IL_002b: Expected Obj, but got I4
			//IL_0071: Expected Obj, but got I4
			//IL_0079: Unknown result type (might be due to invalid IL or missing references)
			//IL_007e: Expected Obj, but got Unknown
			List<Style> list = styles;
			bool flag = styles == null;
			int num = 0;
			int num2 = 0;
			int num3 = 0;
			if (!flag)
			{
				while (true)
				{
					int num4 = num3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v97 @ rax_v3 (System.Collections.Generic.List`1<BubbleLine+Style>)+18]");
					if ((nint)num4 >= (nint)0)
					{
						return num;
					}
					if (styles == null)
					{
						break;
					}
					Style style = styles[num2];
					object obj = style & Style.Slow;
					bool flag2 = obj == null;
					bool flag3 = (nint)obj < 0;
					int num5 = num + 1;
					bool flag4 = !flag3;
					object obj2 = !flag2;
					object obj3 = flag4 & obj2;
					if (obj3 == null)
					{
						num5 = num;
					}
					num2++;
					list = styles;
					if (styles == null)
					{
						break;
					}
					num = num5;
					num3 = num2;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}
	}

	public string Plain
	{
		get
		{
			if (chars != null)
			{
				char[] val = chars.ToArray();
				return ((string)null).CreateString(val);
			}
			return (string)(object)new NullReferenceException();
		}
	}

	public bool IsSlow(int index)
	{
		//IL_0053: Expected I4, but got Obj
		//IL_0026: Expected Obj, but got I4
		if (styles != null)
		{
			Style style = styles[index];
			object obj = style & Style.Slow;
			bool flag = obj == null;
			return !flag;
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	public BubbleLine(string source)
	{
		//IL_0155: Expected I, but got Obj
		//IL_03c3: Expected Obj, but got I4
		//IL_017e: Expected Obj, but got I4
		//IL_0187: Unknown result type (might be due to invalid IL or missing references)
		//IL_018c: Expected I4, but got Unknown
		//IL_0388: Expected I, but got Obj
		//IL_02c1: Expected Obj, but got I4
		//IL_02c9: Unknown result type (might be due to invalid IL or missing references)
		//IL_02ce: Expected I4, but got Unknown
		List<char> list = new List<char>();
		chars = list;
		List<Style> list2 = new List<Style>();
		styles = list2;
		List<int> list3 = new List<int>();
		pauses = list3;
		List<int> list4 = new List<int>();
		cues = list4;
		List<int> list5 = new List<int>();
		faces = list5;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		if (string.IsNullOrEmpty(source))
		{
			return;
		}
		Style style = Style.None;
		Style value = Style.None;
		int i = 0;
		Style style2 = Style.None;
		while ((int)style2 < source.Length)
		{
			char c = source[i];
			if (c == '[')
			{
				int startIndex = i + 1;
				int num = source.IndexOf(']', startIndex);
				bool flag = num <= i;
				nint num2 = unchecked((nint)null);
				if (!flag)
				{
					int startIndex2 = i + 1;
					object obj = num - i;
					int length = obj - 1;
					string text = source.Substring(startIndex2, length);
					string text2 = text.Trim();
					string text3 = text2.ToLowerInvariant();
					string text4;
					if (!(text3 != "cue") || !(text3 != "face"))
					{
						List<int> list6 = ((!(text3 == "cue")) ? faces : cues);
						List<char> list7 = chars;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v329 @ rdx_v47 (System.Collections.Generic.List`1<System.Char>)+18]");
						list6.Add(0);
						i = num + 1;
						text4 = text3;
						num2 = unchecked((nint)null);
						style2 = (Style)i;
						continue;
					}
					bool flag2 = text3.StartsWith("/");
					bool flag3 = !flag2;
					text4 = text3;
					if (!flag3)
					{
						string text5 = text3.Substring(1);
						text4 = text5;
					}
					bool flag4 = Tags.TryGetValue(text4, out value);
					bool flag5 = !flag4;
					num2 = 0;
					if (!flag5)
					{
						if (flag2)
						{
							i = num + 1;
							object obj2 = ~value;
							style = (Style)(style & obj2);
							num2 = 0;
							style2 = (Style)i;
						}
						else
						{
							style |= value;
							i = num + 1;
							num2 = 0;
							style2 = (Style)i;
						}
						continue;
					}
				}
			}
			else if (c == '\\')
			{
				object obj3 = i + 1;
				if ((nint)obj3 < source.Length)
				{
					int index = i + 1;
					char c2 = source[index];
					if (c2 == 'n')
					{
						while (true)
						{
							List<char> list8 = chars;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v344 @ rax_v37 (System.Collections.Generic.List`1<System.Char>)+18]");
							if ((nint)0 <= (nint)0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v344 @ rax_v37 (System.Collections.Generic.List`1<System.Char>)+18]");
							int index2 = (int)(-1);
							char c3 = list8[index2];
							if (c3 != ' ')
							{
								break;
							}
							List<char> list9 = chars;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v331 @ rdx_v34 (System.Collections.Generic.List`1<System.Char>)+18]");
							int index3 = (int)(-1);
							chars.RemoveAt(index3);
							List<Style> list10 = styles;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v332 @ rdx_v37 (System.Collections.Generic.List`1<BubbleLine+Style>)+18]");
							int index4 = (int)(-1);
							styles.RemoveAt(index4);
						}
						chars.Add('\n');
						styles.Add(style);
						for (i += 2; i < source.Length; i++)
						{
							char c4 = source[i];
							if (c4 != ' ')
							{
								break;
							}
						}
						goto IL_06aa;
					}
				}
			}
			else if (c == '#')
			{
				if (i != 0)
				{
					int index5 = i - 1;
					char c5 = source[index5];
					if (c5 == '=')
					{
						goto IL_0637;
					}
				}
				List<char> list11 = chars;
				List<int> list12 = pauses;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v335 @ rdx_v22 (System.Collections.Generic.List`1<System.Char>)+18]");
				list12.Add(0);
				i++;
				style2 = (Style)i;
				continue;
			}
			goto IL_0637;
			IL_0637:
			chars.Add(c);
			styles.Add(style);
			i++;
			goto IL_06aa;
			IL_06aa:
			style2 = (Style)i;
		}
	}

	public string Build(int count, int baseFontSize)
	{
		string color = default;
		return Build(0, count, baseFontSize, color);
	}

	public string Build(int from, int to, int baseFontSize, string color)
	{
		//IL_0723: Expected Obj, but got I4
		//IL_0690: Expected I, but got Obj
		//IL_06a0: Expected Obj, but got I
		//IL_06b0: Expected Obj, but got I
		//IL_0265: Expected Obj, but got I4
		//IL_0273: Expected Obj, but got I4
		//IL_0770: Expected Obj, but got I4
		//IL_079b: Expected Obj, but got I4
		List<char> list = chars;
		int num3;
		StringBuilder stringBuilder;
		string text = default;
		if (chars != null)
		{
			int num = default;
			if (num >= 0)
			{
				int num2 = num;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v40 @ rax_v2 (System.Collections.Generic.List`1<System.Char>)+18]");
				bool flag = (nint)num2 <= (nint)0;
				num3 = num;
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v40 @ rax_v2 (System.Collections.Generic.List`1<System.Char>)+18]");
					num3 = 0;
				}
			}
			else
			{
				num3 = 0;
			}
			stringBuilder = new StringBuilder();
			if (text == null)
			{
				goto IL_010e;
			}
			if (stringBuilder != null)
			{
				StringBuilder stringBuilder2 = stringBuilder.Append("<color=");
				if (stringBuilder2 != null)
				{
					StringBuilder stringBuilder3 = stringBuilder2.Append(text);
					if (stringBuilder3 != null)
					{
						StringBuilder stringBuilder4 = stringBuilder3.Append('>');
						num = 0;
						goto IL_010e;
					}
				}
			}
		}
		goto IL_06ba;
		IL_06ba:
		return (string)(object)new NullReferenceException();
		IL_010e:
		bool flag2 = from < 0;
		string text2;
		if (!flag2)
		{
			bool flag3 = from > num3;
			text2 = text;
			if (flag3)
			{
				goto IL_062e;
			}
			flag2 = from < 0;
		}
		object obj = !flag2;
		int num4 = from;
		if (obj == null)
		{
			num4 = 0;
		}
		bool flag4 = num4 >= num3;
		text2 = text;
		if (flag4)
		{
			goto IL_062e;
		}
		bool flag5 = false;
		string text3 = text;
		object obj6 = default;
		int value = default;
		while (styles != null)
		{
			Style style = styles[num4];
			bool flag6 = num4 >= num3;
			int num5 = num4;
			int num6 = num4;
			List<Style> list2 = styles;
			int num7 = num4;
			if (!flag6)
			{
				while (true)
				{
					list2 = styles;
					if (styles == null)
					{
						break;
					}
					Style style2 = styles[num7];
					bool flag7 = style2 != style;
					num5 = num7;
					num6 = num7;
					if (!flag7)
					{
						num5 = num7 + 1;
						bool flag8 = num5 < num3;
						num6 = num7;
						num7 = num5;
						if (flag8)
						{
							continue;
						}
					}
					goto IL_0257;
				}
				break;
			}
			goto IL_0257;
			IL_0257:
			object obj2 = style & Style.Bold;
			object obj3 = style & Style.Pink;
			if (obj3 != null)
			{
				bool flag9 = text3 == null;
				flag5 = flag9;
			}
			object obj4 = style & Style.Big;
			float num8 = ((obj4 == null) ? 1f : 1.3f);
			object obj5 = style & Style.Small;
			float num9 = ((obj5 == null) ? 1f : 0.8f);
			float num10 = num9 * num8;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433350");
			bool flag10 = obj2 == null;
			int num = 0;
			if (!flag10)
			{
				if (stringBuilder == null)
				{
					break;
				}
				StringBuilder stringBuilder5 = stringBuilder.Append("<b>");
				num = 0;
			}
			if (flag5)
			{
				if (stringBuilder == null)
				{
					break;
				}
				StringBuilder stringBuilder6 = stringBuilder.Append("<color=#FF6FA8>");
				num = 0;
			}
			bool flag11 = obj6 != null;
			float num11 = num10;
			object obj7 = obj2;
			if (!flag11)
			{
				if (stringBuilder == null)
				{
					break;
				}
				StringBuilder stringBuilder7 = stringBuilder.Append("<size=");
				num11 = (float)baseFontSize * num10;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
				if (stringBuilder7 == null)
				{
					break;
				}
				StringBuilder stringBuilder8 = stringBuilder7.Append(value);
				if (stringBuilder8 == null)
				{
					break;
				}
				StringBuilder stringBuilder9 = stringBuilder8.Append('>');
				obj7 = obj2;
				num = 0;
			}
			if (num4 < num5)
			{
				while (chars != null)
				{
					char value2 = chars[num4];
					if (stringBuilder == null)
					{
						break;
					}
					StringBuilder stringBuilder10 = stringBuilder.Append(value2);
					num4++;
					bool flag12 = num4 < num5;
					num = 0;
					if (flag12)
					{
						continue;
					}
					goto IL_04db;
				}
				break;
			}
			goto IL_04db;
			IL_04db:
			if (obj6 == null)
			{
				if (stringBuilder == null)
				{
					break;
				}
				StringBuilder stringBuilder11 = stringBuilder.Append("</size>");
				num = 0;
			}
			if (flag5)
			{
				if (stringBuilder == null)
				{
					break;
				}
				StringBuilder stringBuilder12 = stringBuilder.Append("</color>");
				num = 0;
			}
			if (obj7 != null)
			{
				if (stringBuilder == null)
				{
					break;
				}
				StringBuilder stringBuilder13 = stringBuilder.Append("</b>");
				num = 0;
			}
			bool flag13 = num5 < num3;
			float num12 = 1f;
			text2 = text;
			flag5 = false;
			num4 = num5;
			text3 = text;
			if (flag13)
			{
				continue;
			}
			goto IL_062e;
		}
		goto IL_06ba;
		IL_062e:
		if (stringBuilder != null)
		{
			if (text2 != null)
			{
				StringBuilder stringBuilder14 = stringBuilder.Append("</color>");
				int num = 0;
			}
			nint num13 = (nint)stringBuilder;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v605 @ rdx_v30 (Il2CppClass<System.Text.StringBuilder>)+168]");
			object obj8 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v605 @ rdx_v30 (Il2CppClass<System.Text.StringBuilder>)+170]");
			object obj9 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v440 @ rax_v37 (should have been resolved before IL gen)");
		}
		goto IL_06ba;
	}
}
