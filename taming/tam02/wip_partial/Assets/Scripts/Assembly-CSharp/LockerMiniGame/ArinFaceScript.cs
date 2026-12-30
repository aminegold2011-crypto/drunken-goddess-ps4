using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using System.Text;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public static class ArinFaceScript
	{
		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass2_0
		{
			public List<string> faces;

			public ArinStandingLook look;

			internal void _003CEvents_003Eb__0(int line)
			{
				if (line < 0)
				{
					return;
				}
				List<string> list = faces;
				if (line < list._size)
				{
					string value = list[line];
					if (!string.IsNullOrEmpty(value))
					{
						string spec = faces[line];
						Apply(look, spec);
					}
				}
			}
		}

		public const string Column = "Face";

		public const int ClosedEye = 7;

		public static Action<int> Events(string dialogueFile, ArinStandingLook look)
		{
			_003C_003Ec__DisplayClass2_0 CS_0024_003C_003E8__locals8 = new _003C_003Ec__DisplayClass2_0();
			if (CS_0024_003C_003E8__locals8 != null)
			{
				CS_0024_003C_003E8__locals8.look = look;
				if (CS_0024_003C_003E8__locals8.look != null)
				{
					List<string> faces = Load(dialogueFile);
					CS_0024_003C_003E8__locals8.faces = faces;
					if (CS_0024_003C_003E8__locals8.faces != null)
					{
						return (int line) =>
						{
							if (line >= 0)
							{
								List<string> list = CS_0024_003C_003E8__locals8.faces;
								if (line < list._size)
								{
									string value = list[line];
									if (!string.IsNullOrEmpty(value))
									{
										string spec = CS_0024_003C_003E8__locals8.faces[line];
										Apply(CS_0024_003C_003E8__locals8.look, spec);
									}
								}
							}
						};
					}
				}
				return null;
			}
			return (Action<int>)(object)new NullReferenceException();
		}

		public unsafe static void Apply(ArinStandingLook look, string spec)
		{
			//IL_03b2: Expected Obj, but got I4
			//IL_03f9: Unknown result type (might be due to invalid IL or missing references)
			//IL_03fe: Expected Ref, but got Unknown
			//IL_0452: Unknown result type (might be due to invalid IL or missing references)
			//IL_0457: Expected Ref, but got Unknown
			//IL_02e2: Unknown result type (might be due to invalid IL or missing references)
			//IL_02e7: Expected Obj, but got Unknown
			//IL_03c0: Unknown result type (might be due to invalid IL or missing references)
			//IL_03c5: Expected Obj, but got Unknown
			//IL_02c6: Unknown result type (might be due to invalid IL or missing references)
			//IL_02cb: Expected Obj, but got Unknown
			//IL_02aa: Unknown result type (might be due to invalid IL or missing references)
			//IL_02af: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C35]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string[] array = spec.Split('/');
			if (array.Length < 3)
			{
				return;
			}
			string s = array[0].Trim();
			bool flag = int.TryParse(s, out var result);
			bool flag2 = !flag;
			int eyebrowIndex = 0;
			if (!flag2)
			{
				eyebrowIndex = result;
			}
			string text = array[1].Trim();
			string text2 = text.ToLowerInvariant();
			int eyeIndex;
			if (text2 == "close")
			{
				eyeIndex = 7;
			}
			else
			{
				string s2 = array[1].Trim();
				bool flag3 = int.TryParse(s2, out result);
				bool flag4 = !flag3;
				int num = 0;
				if (!flag4)
				{
					num = result;
				}
				eyeIndex = num;
			}
			string s3 = array[2].Trim();
			bool flag5 = int.TryParse(s3, out result);
			bool flag6 = !flag5;
			int mouthIndex = 0;
			if (!flag6)
			{
				mouthIndex = result;
			}
			bool flag7 = false;
			bool flag8 = false;
			object obj = 3;
			while ((nint)obj < array.Length)
			{
				string text3 = array[obj].Trim();
				string text4 = text3.ToLowerInvariant();
				if (text4 != "blush")
				{
					if (!(text4 != "contempt"))
					{
						obj++;
						continue;
					}
					if (!(text4 != "contempt2"))
					{
						obj++;
						flag7 = true;
						continue;
					}
					if (text4 == "question")
					{
						obj++;
						flag8 = true;
						continue;
					}
				}
				obj++;
			}
			if (look.expressions != null)
			{
				bool isBlushing = default;
				bool isContempt = default;
				look.expressions.SetExpression(eyebrowIndex, eyeIndex, mouthIndex, isBlushing, isContempt);
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C5E]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Image img = look.Child(ref *(Image*)(look + 104), "Contempt2");
			ArinStandingLook.Show(img, flag7);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C5F]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Image img2 = look.Child(ref *(Image*)(look + 112), "Question");
			ArinStandingLook.Show(img2, flag8);
		}

		private static int Num(string s)
		{
			//IL_007d: Expected I4, but got Obj
			if (s != null)
			{
				string s2 = s.Trim();
				bool flag = int.TryParse(s2, out var result);
				bool flag2 = !flag;
				int result2 = 0;
				if (!flag2)
				{
					result2 = result;
				}
				return result2;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}

		private static List<string> Load(string file)
		{
			//IL_00ee: Expected I4, but got I8
			//IL_01b9: Expected Obj, but got I4
			//IL_02db: Unknown result type (might be due to invalid IL or missing references)
			//IL_02e0: Expected Obj, but got Unknown
			string path = "Dialogue/" + file;
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			if (!(textAsset != null))
			{
				goto IL_02ea;
			}
			List<string> list2;
			if ((object)textAsset != null)
			{
				string text = textAsset.text;
				if (text != null)
				{
					string[] array = text.Split('\n');
					if (array != null)
					{
						if (array.Length != 0)
						{
							List<string> list = ParseLine(array[0]);
							bool flag = list == null;
							int num = -1;
							int num2 = 0;
							int num3 = 0;
							if (flag)
							{
								goto IL_0318;
							}
							while (num3 < list._size)
							{
								string text2 = list[num2];
								if (text2 != null)
								{
									string text3 = text2.Trim();
									bool flag2 = text3 != "Face";
									int num4 = num2;
									if (flag2)
									{
										num4 = num;
									}
									num2++;
									num = num4;
									num3 = num2;
									continue;
								}
								goto IL_0318;
							}
							if (num >= 0)
							{
								list2 = new List<string>();
								for (object obj = 1; (nint)obj < array.Length; obj++)
								{
									if (array[obj] != null)
									{
										string value = array[obj].Trim();
										if (string.IsNullOrEmpty(value))
										{
											continue;
										}
										List<string> list3 = ParseLine(array[obj]);
										if (list3 != null)
										{
											string item;
											if (num < list3._size)
											{
												string text4 = list3[num];
												if (text4 == null)
												{
													goto IL_0318;
												}
												item = text4.Trim();
											}
											else
											{
												item = "";
											}
											if (list2 != null)
											{
												list2.Add(item);
												continue;
											}
										}
									}
									goto IL_0318;
								}
								goto IL_0388;
							}
						}
						goto IL_02ea;
					}
				}
			}
			goto IL_0318;
			IL_0388:
			return list2;
			IL_02ea:
			list2 = null;
			goto IL_0388;
			IL_0318:
			return (List<string>)(object)new NullReferenceException();
		}

		private static List<string> ParseLine(string line)
		{
			//IL_0025: Expected Obj, but got I4
			//IL_017e: Expected Obj, but got I4
			//IL_0260: Expected Obj, but got I4
			//IL_0220: Expected Obj, but got I4
			//IL_022e: Expected Obj, but got I4
			//IL_0237: Unknown result type (might be due to invalid IL or missing references)
			//IL_023c: Expected I4, but got Unknown
			//IL_0245: Unknown result type (might be due to invalid IL or missing references)
			//IL_024a: Expected I4, but got Unknown
			List<string> list = new List<string>();
			StringBuilder stringBuilder = new StringBuilder();
			int num = 1;
			object obj = 0;
			int num2 = 0;
			int num3 = 0;
			while (num3 < line.Length)
			{
				char c = line[num2];
				if (obj == null)
				{
					if (c == '"')
					{
						num2++;
						num++;
						obj = 1;
						num3 = num2;
						continue;
					}
					if (c == ',')
					{
						string item = stringBuilder.ToString();
						list.Add(item);
						stringBuilder.Length = 0;
						num2++;
						num++;
						num3 = num2;
						continue;
					}
					if (c != '\r')
					{
						goto IL_00c4;
					}
				}
				else
				{
					if (c != '"')
					{
						goto IL_00c4;
					}
					if (num < line.Length)
					{
						char c2 = line[num];
						if (c2 == '"')
						{
							StringBuilder stringBuilder2 = stringBuilder.Append('"');
							object obj2 = num2 + 1;
							object obj3 = num + 1;
							num2 = obj2 + 1;
							num = obj3 + 1;
							num3 = num2;
							continue;
						}
					}
					obj = 0;
				}
				num2++;
				num++;
				num3 = num2;
				continue;
				IL_00c4:
				StringBuilder stringBuilder3 = stringBuilder.Append(c);
				num2++;
				num++;
				num3 = num2;
			}
			string text = stringBuilder.ToString();
			int version = list._version + 1;
			list._version = version;
			string[] items = list._items;
			if (list._size >= items.Length)
			{
				((List<object>)(object)list).AddWithResize((object)text);
			}
			else
			{
				int size = list._size + 1;
				list._size = size;
				if (list._size >= items.Length)
				{
					return (List<string>)(object)new IndexOutOfRangeException();
				}
				int num4 = default;
				items[num4] = text;
			}
			return list;
		}
	}
}
