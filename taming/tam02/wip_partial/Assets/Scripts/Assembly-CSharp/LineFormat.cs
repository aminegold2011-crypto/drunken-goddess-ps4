using System;
using System.Text;
using Cpp2ILInjected;

public static class LineFormat
{
	private static readonly (string withFinal, string withoutFinal)[] Pairs;

	public static string Format(string template, string value)
	{
		//IL_04f7: Expected I, but got Obj
		//IL_0152: Expected I, but got Obj
		//IL_0185: Expected I, but got Obj
		//IL_01ca: Expected Obj, but got I4
		//IL_01e7: Expected VT, but got I
		//IL_01f9: Expected Obj, but got VT
		//IL_01fe: Expected Obj, but got I4
		//IL_0241: Expected Obj, but got I
		//IL_02c3: Expected Obj, but got I4
		//IL_0289: Expected Obj, but got I
		//IL_040c: Expected Obj, but got I
		//IL_0465: Expected Obj, but got I4
		//IL_064c: Expected I, but got Obj
		//IL_049d: Expected Obj, but got I
		//IL_03df: Expected I, but got Obj
		if (!string.IsNullOrEmpty(template))
		{
			bool flag = value != null;
			string text = value;
			if (!flag)
			{
				text = "";
			}
			StringBuilder stringBuilder = new StringBuilder();
			bool flag2 = template == null;
			int num = 0;
			int num2 = 0;
			StringBuilder stringBuilder2 = stringBuilder;
			int num3 = 0;
			string value2 = text;
			if (!flag2)
			{
				int length = default;
				string text3 = default;
				while (true)
				{
					if (num3 < template.Length)
					{
						int num4 = template.IndexOf("{0}", num, StringComparison.Ordinal);
						if (stringBuilder2 == null)
						{
							break;
						}
						int count;
						if (num4 >= 0)
						{
							count = num4 - num;
							StringBuilder stringBuilder3 = stringBuilder2.Append(template, num, count);
							StringBuilder stringBuilder4 = stringBuilder2.Append(value2);
							object obj = "{0}";
							if ("{0}" == null)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v311 @ rax_v15+10]");
							num = (int)((nint)0 + (nint)num4);
							int num5 = FinalConsonant(value2);
							bool flag3 = num5 < 0;
							nint num6 = unchecked((nint)null);
							if (!flag3)
							{
								(string, string)[] pairs = Pairs;
								bool flag4 = Pairs == null;
								num6 = unchecked((nint)null);
								int num7 = num2;
								if (flag4)
								{
									break;
								}
								while (true)
								{
									if (num7 >= pairs.Length)
									{
										goto IL_058e;
									}
									object obj2 = num7 + 2;
									object obj3 = obj2 + obj2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ r13_v4 (System.ValueTuple`2<System.String, System.String>[])+v549 @ rax_v25*8]");
									(string, string) tuple = ((string, string))0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ r13_v4 (System.ValueTuple`2<System.String, System.String>[])+v549 @ rax_v25*8]");
									if ((nint)0 == 0)
									{
										break;
									}
									object obj4 = num + ((string)tuple).Length;
									string text2;
									if ((nint)obj4 <= template.Length)
									{
										int indexA = num;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ r13_v4 (System.ValueTuple`2<System.String, System.String>[])+v549 @ rax_v25*8]");
										int num8 = string.CompareOrdinal(template, indexA, (string)0, 0, length);
										bool flag5 = num8 != 0;
										count = 0;
										if (!flag5)
										{
											count = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ r13_v4 (System.ValueTuple`2<System.String, System.String>[])+v549 @ rax_v25*8]");
											text2 = (string)0;
											goto IL_05c8;
										}
									}
									if (text3 == null)
									{
										break;
									}
									object obj5 = num + text3.Length;
									if ((nint)obj5 > template.Length)
									{
										goto IL_05ee;
									}
									int num9 = string.CompareOrdinal(template, num, text3, 0, length);
									bool flag6 = num9 != 0;
									count = 0;
									if (flag6)
									{
										goto IL_05ee;
									}
									count = 0;
									text2 = text3;
									goto IL_05c8;
									IL_0601:
									string value3 = text3;
									bool flag7;
									if (!flag7)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ r13_v4 (System.ValueTuple`2<System.String, System.String>[])+v549 @ rax_v25*8]");
										value3 = (string)0;
									}
									StringBuilder stringBuilder5 = stringBuilder.Append(value3);
									num += text2.Length;
									num6 = unchecked((nint)null);
									num2 = 0;
									goto IL_058e;
									IL_05ee:
									num7++;
									continue;
									IL_058e:
									stringBuilder2 = stringBuilder;
									value2 = text;
									goto IL_0581;
									IL_05c8:
									bool flag8 = text2 == null;
									stringBuilder2 = (StringBuilder)(object)text2;
									if (flag8)
									{
										goto IL_05ee;
									}
									int num10 = text2.Length + num;
									if (num10 < template.Length)
									{
										char c = template[num10];
										if (c >= '가')
										{
											char c2 = template[num10];
											if (c2 <= '힣')
											{
												num6 = unchecked((nint)null);
												num2 = 0;
												stringBuilder2 = (StringBuilder)(object)text2;
												goto IL_05ee;
											}
										}
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ r13_v4 (System.ValueTuple`2<System.String, System.String>[])+v549 @ rax_v25*8]");
									bool flag9;
									if ((string)0 == "으로")
									{
										if (num5 == 0)
										{
											flag7 = true;
											goto IL_0601;
										}
										object obj6 = num5 - 8;
										flag9 = obj6 == null;
									}
									else
									{
										flag9 = num5 == 0;
									}
									flag7 = flag9;
									goto IL_0601;
								}
								break;
							}
							goto IL_0581;
						}
						count = template.Length - num;
						StringBuilder stringBuilder6 = stringBuilder2.Append(template, num, count);
					}
					else if (stringBuilder2 == null)
					{
						break;
					}
					nint num11 = (nint)stringBuilder2;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: [v417 @ rdx_v6 (Il2CppClass<System.Text.StringBuilder>)+168] (should have been resolved before IL gen)");
					goto IL_0501;
					IL_0581:
					num3 = num;
				}
			}
			return (string)(object)new NullReferenceException();
		}
		goto IL_0501;
		IL_0501:
		return template;
	}

	private static bool Starts(string text, int index, string part)
	{
		//IL_00b6: Expected I4, but got Obj
		//IL_004c: Expected Obj, but got I4
		if (part != null && text != null)
		{
			object obj = index + part.Length;
			if ((nint)obj > text.Length)
			{
				return false;
			}
			int length = default;
			int num = string.CompareOrdinal(text, index, part, 0, length);
			return num == 0;
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private static bool IsHangul(string text, int index)
	{
		//IL_00d2: Expected I4, but got Obj
		//IL_009d: Expected Obj, but got I4
		if (text != null)
		{
			if (index < text.Length)
			{
				char c = text[index];
				if (c >= '가')
				{
					char c2 = text[index];
					bool flag = c2 < '힣';
					object obj = c2 - 55203;
					bool flag2 = obj == null;
					return flag | flag2;
				}
			}
			return false;
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private static int FinalConsonant(string value)
	{
		//IL_0143: Expected I4, but got Obj
		//IL_0135: Expected I4, but got I8
		//IL_009b: Expected Obj, but got I4
		//IL_00ca: Expected Obj, but got I8
		//IL_00dd: Unknown result type (might be due to invalid IL or missing references)
		//IL_00e2: Expected Obj, but got Unknown
		//IL_0114: Unknown result type (might be due to invalid IL or missing references)
		//IL_0119: Expected Obj, but got Unknown
		//IL_0126: Expected I4, but got Obj
		if (value != null)
		{
			string text = value.TrimEnd();
			if (text != null)
			{
				if (text.Length != 0)
				{
					int index = text.Length - 1;
					char c = text[index];
					object obj = 21504 + c;
					if ((nint)obj <= 11171)
					{
						object obj2 = (int)c + 4294923264L;
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r8d\"");
						object obj3 = 11171 + obj2;
						object obj4 = obj3 >> 4;
						object obj5 = obj4 >> 31;
						object obj6 = obj4 + obj5;
						object obj7 = obj6 * 28;
						return obj2 - obj7;
					}
				}
				return -1;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
	}

	static LineFormat()
	{
		(string, string)[] pairs = new (string, string)[6];
		(string, string) tuple = ("으로", "로");
		_ = 0;
		(string, string) tuple2 = ("이랑", "랑");
		_ = 0;
		(string, string) tuple3 = ("을", "를");
		_ = 0;
		(string, string) tuple4 = ("이", "가");
		_ = 0;
		(string, string) tuple5 = ("은", "는");
		_ = 0;
		(string, string) tuple6 = ("과", "와");
		_ = 0;
		Pairs = pairs;
	}
}
