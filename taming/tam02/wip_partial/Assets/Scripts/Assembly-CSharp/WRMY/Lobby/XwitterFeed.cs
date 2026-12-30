using System;
using System.Collections.Generic;
using System.Globalization;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace WRMY.Lobby
{
	public static class XwitterFeed
	{
		public enum Mood
		{
			None = 0,
			Good = 1,
			Bad = 2
		}

		private class Row
		{
			public string id;

			public string kind;

			public string image;

			public int minLevel;

			public string[] text;
		}

		public struct Reactions
		{
			public int replies;

			public int reposts;

			public int likes;

			public int views;
		}

		[Serializable]
		[CompilerGenerated]
		private sealed class _003C_003Ec
		{
			public static readonly _003C_003Ec _003C_003E9;

			public static Predicate<XwitterPost> _003C_003E9__34_0;

			public static Predicate<XwitterPost> _003C_003E9__34_1;

			static _003C_003Ec()
			{
				_003C_003Ec obj = new _003C_003Ec();
				_003C_003E9 = obj;
			}

			internal bool _003CEnsureHistory_003Eb__34_0(XwitterPost x)
			{
				//IL_009b: Expected I4, but got Obj
				//IL_0084: Expected Obj, but got I
				if (x != null && _byId != null)
				{
					bool flag = ((Dictionary<object, object>)(object)_byId).TryGetValue((object)x.id, out object value);
					if (!flag)
					{
						return flag;
					}
					if (value != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v74 @ stack_10_v3 (System.Object)+18]");
						return (string)0 == "first";
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}

			internal bool _003CEnsureHistory_003Eb__34_1(XwitterPost x)
			{
				//IL_005d: Expected I4, but got Obj
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A705C]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				if (x != null)
				{
					return x.id == "birthday_adult";
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass46_0
		{
			public HashSet<string> used;

			public string last;

			internal bool _003CPick_003Eb__0(Row r)
			{
				//IL_005d: Expected I4, but got Obj
				if (r != null && used != null)
				{
					bool flag = ((HashSet<object>)(object)used).Contains((object)r.id);
					return (byte)((flag ? 1u : 0u) ^ 1u) != 0;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}

			internal bool _003CPick_003Eb__1(Row r)
			{
				//IL_0048: Expected I4, but got Obj
				if (r != null)
				{
					return r.id != last;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
		}

		public const string DisplayName = "アリン / ARIN @LU:MIÉL";

		public const string Handle = "@Arin_LumielS2";

		public const float MoodMultiplier = 1.2f;

		public const int GoodDayPercent = 20;

		public const int BadDayPercent = 20;

		public const int FillerGapDays = 10;

		public const int FollowingCount = 128;

		public const int StartFollowers = 305284;

		public const int FollowersPerMonth = 9783;

		private const int StartYear = 1;

		private const int StartMonth = 6;

		private const int StartDay = 12;

		private static readonly int[] DaysInMonth = new int[12]
		{
			31, 28, 31, 30, 31, 30, 31, 31, 30, 31,
			30, 31
		};

		public const int FirstPostMonth = 5;

		public const int FirstPostDay = 8;

		public const string AdultBirthdayId = "birthday_adult";

		public const int BirthdayMonth = 6;

		public const int BirthdayDay = 9;

		[CompilerGenerated]
		private static Action m_Changed;

		private static List<Row> _rows;

		private static Dictionary<string, Row> _byId;

		public const float TodayFactor = 0.3f;

		private static readonly Dictionary<string, Vector2> LikeShare;

		public static int FollowerCount
		{
			get
			{
				//IL_00a3: Expected I4, but got Obj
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
						return FollowersOn(nowPlayer.currentYear, nowPlayer.currentMonth, nowPlayer.currentDay);
					}
				}
				return 305284;
			}
		}

		public static event Action Changed
		{
			[CompilerGenerated]
			add
			{
				//IL_004f: Expected I, but got Obj
				//IL_0098: Expected Obj, but got I
				Delegate obj = XwitterFeed.m_Changed;
				Delegate obj5 = default;
				while (true)
				{
					Delegate obj2 = Delegate.Combine(obj, value);
					bool flag = (object)obj2 == null;
					Delegate obj3 = null;
					if (!flag)
					{
						bool flag2 = (object)obj2.GetType() != typeof(Action);
						obj3 = null;
						if (!flag2)
						{
							obj3 = obj2;
						}
						if ((object)obj3 == null)
						{
							break;
						}
					}
					nint num = (nint)typeof(XwitterFeed);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v6 (Il2CppClass<WRMY.Lobby.XwitterFeed>)+B8]");
					object obj4 = (nint)0 + (nint)8;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
					bool flag3 = (object)obj5 != obj;
					obj = obj5;
					if (!flag3)
					{
						return;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			}
			[CompilerGenerated]
			remove
			{
				//IL_004f: Expected I, but got Obj
				//IL_0098: Expected Obj, but got I
				Delegate obj = XwitterFeed.m_Changed;
				Delegate obj5 = default;
				while (true)
				{
					Delegate obj2 = Delegate.Remove(obj, value);
					bool flag = (object)obj2 == null;
					Delegate obj3 = null;
					if (!flag)
					{
						bool flag2 = (object)obj2.GetType() != typeof(Action);
						obj3 = null;
						if (!flag2)
						{
							obj3 = obj2;
						}
						if ((object)obj3 == null)
						{
							break;
						}
					}
					nint num = (nint)typeof(XwitterFeed);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v6 (Il2CppClass<WRMY.Lobby.XwitterFeed>)+B8]");
					object obj4 = (nint)0 + (nint)8;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
					bool flag3 = (object)obj5 != obj;
					obj = obj5;
					if (!flag3)
					{
						return;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			}
		}

		public static int FollowersOn(int year, int month, int day)
		{
			//IL_0453: Expected Obj, but got I4
			//IL_045b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0460: Expected Obj, but got Unknown
			//IL_0469: Unknown result type (might be due to invalid IL or missing references)
			//IL_046e: Expected Obj, but got Unknown
			//IL_0477: Unknown result type (might be due to invalid IL or missing references)
			//IL_047c: Expected Obj, but got Unknown
			//IL_0484: Unknown result type (might be due to invalid IL or missing references)
			//IL_0489: Expected Obj, but got Unknown
			//IL_0535: Unknown result type (might be due to invalid IL or missing references)
			//IL_053a: Expected Obj, but got Unknown
			//IL_000e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0013: Expected Obj, but got Unknown
			//IL_0058: Expected Obj, but got I4
			//IL_0061: Unknown result type (might be due to invalid IL or missing references)
			//IL_0066: Expected Obj, but got Unknown
			//IL_007f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0084: Expected Obj, but got Unknown
			//IL_009a: Unknown result type (might be due to invalid IL or missing references)
			//IL_009f: Expected Obj, but got Unknown
			//IL_00e8: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ed: Expected Obj, but got Unknown
			//IL_011e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0123: Expected I4, but got Unknown
			//IL_015f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0164: Expected Obj, but got Unknown
			//IL_0187: Unknown result type (might be due to invalid IL or missing references)
			//IL_018c: Expected Obj, but got Unknown
			//IL_01d0: Expected I4, but got F8
			//IL_01dd: Unknown result type (might be due to invalid IL or missing references)
			//IL_01e2: Expected I4, but got Unknown
			//IL_01eb: Unknown result type (might be due to invalid IL or missing references)
			//IL_01f0: Expected I4, but got Unknown
			//IL_022d: Expected Obj, but got I4
			//IL_023a: Expected Obj, but got I4
			//IL_025a: Expected Obj, but got I4
			//IL_0275: Expected Obj, but got I4
			//IL_0290: Expected F4, but got I4
			//IL_052c: Expected I4, but got Obj
			int num = default;
			object obj = num * 2;
			object obj2 = num + obj;
			object obj3 = obj2 * 4;
			object obj4 = obj3 - 18;
			int num2 = default;
			object obj5 = obj4 + num2;
			int num3 = default;
			if (num3 < 12)
			{
				obj5--;
			}
			object obj6 = obj5 + 5;
			float num4 = (float)obj6 / 12f;
			double num5 = Math.Floor(num4);
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul esi\"");
			int num6 = num2 >> 1;
			int num7 = num6 >> 31;
			object obj7 = num6 + num7;
			object obj8 = 1 - obj7;
			double num8 = num5 + 1.0;
			object obj9 = obj8 * 2;
			object obj10 = obj8 + obj9;
			object obj11 = obj10 * 4;
			object obj12 = obj6 + obj11;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul esi\"");
			object obj13 = obj7 >> 1;
			object obj14 = obj13 >> 31;
			object obj15 = obj13 + obj14;
			object obj16 = obj15 * 2;
			object obj17 = obj15 + obj16;
			object obj18 = obj17 << 2;
			object obj19 = obj12 - obj18;
			int num9 = obj19 + 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul esi\"");
			object obj20 = obj15 >> 1;
			object obj21 = obj20 >> 31;
			object obj22 = obj20 + obj21;
			object obj23 = obj22 * 2;
			object obj24 = obj22 + obj23;
			object obj25 = obj24 << 2;
			object obj26 = num9 - obj25;
			bool flag = num9 == 12;
			double num10 = num8;
			if (!flag)
			{
				num10 = num5;
			}
			int num11 = DayNumber((int)num8, num9, 12);
			int month2 = obj26 + 1;
			int year2 = (int)(num10 + 1);
			int num12 = DayNumber(year2, month2, 12);
			int num13 = DayNumber(num, num2, num3);
			object obj27 = num13 - num11;
			string text = (string)(num12 - num11);
			bool flag2 = (nint)text < 1;
			object obj28 = obj27;
			object obj29 = 1;
			if (!flag2)
			{
				obj29 = num12 - num11;
				obj28 = obj27 / (object)text;
			}
			float num14;
			if (obj27 == null)
			{
				num14 = 0f;
				goto IL_04d3;
			}
			float num15 = 9783f / (float)obj29;
			string[] array = new string[5];
			int num16 = default;
			string text2 = num16.ToString();
			if (array.Length > 0)
			{
				array[0] = text2;
				if (array.Length > 1)
				{
					array[1] = "-";
					int num17 = default;
					string text3 = num17.ToString();
					if (array.Length > 2)
					{
						array[2] = text3;
						if (array.Length > 3)
						{
							array[3] = "-";
							int num18 = default;
							string text4 = num18.ToString();
							if (array.Length > 4)
							{
								array[4] = text4;
								string salt = string.Concat(array);
								float num19 = Roll("followers", salt);
								float num20 = num15 * 0.4f;
								num14 = num19 * num20;
								text = "followers";
								goto IL_04d3;
							}
						}
					}
				}
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (int)ex;
			IL_04d3:
			object obj30 = obj5 + obj28;
			float num21 = (float)obj30 * 9783f;
			float num22 = num21 + 305284f;
			float num23 = num22 + num14;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			int result = default;
			return result;
		}

		private static int DayNumber(int year, int month, int day)
		{
			//IL_00aa: Expected Obj, but got I4
			//IL_00b3: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b8: Expected Obj, but got Unknown
			//IL_00c2: Expected Obj, but got I4
			//IL_0092: Unknown result type (might be due to invalid IL or missing references)
			//IL_0097: Expected I4, but got Unknown
			//IL_0138: Expected I4, but got Obj
			//IL_0057: Unknown result type (might be due to invalid IL or missing references)
			//IL_005c: Expected Obj, but got Unknown
			//IL_0072: Unknown result type (might be due to invalid IL or missing references)
			//IL_0077: Expected Obj, but got Unknown
			//IL_0080: Unknown result type (might be due to invalid IL or missing references)
			//IL_0085: Expected Obj, but got Unknown
			object obj = year * 365;
			object obj2 = obj - 365;
			object obj3 = 1;
			while (true)
			{
				int num;
				if (month >= 1)
				{
					bool flag = month <= 13;
					num = month;
					if (!flag)
					{
						num = 13;
					}
				}
				else
				{
					num = 1;
				}
				if ((nint)obj3 >= num)
				{
					return obj2 + day;
				}
				int[] daysInMonth = DaysInMonth;
				if (DaysInMonth == null)
				{
					break;
				}
				object obj4 = obj3 - 1;
				obj2 += daysInMonth[obj4];
				obj3++;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}

		private static void Load()
		{
			if (_rows != null)
			{
				return;
			}
			List<Row> rows = new List<Row>();
			_rows = rows;
			Dictionary<string, Row> byId = new Dictionary<string, Row>();
			_byId = byId;
			TextAsset textAsset = Resources.Load<TextAsset>("Xwitter/Tweets");
			if (textAsset != null)
			{
				string text = textAsset.text;
				List<List<string>> list = LanguageManager.ParseCsv(text);
				int result = 0;
				int num = 1;
				for (int num2 = 1; num2 < list._size; num2 = num)
				{
					List<string> list2 = list[num];
					if (list2._size >= 9)
					{
						string value = list2[0];
						if (!string.IsNullOrWhiteSpace(value))
						{
							string s = list2[2];
							bool flag = int.TryParse(s, out result);
							Row row = new Row();
							string text2 = list2[0];
							string id = text2.Trim();
							row.id = id;
							string text3 = list2[1];
							string kind = text3.Trim();
							row.kind = kind;
							row.minLevel = result;
							string text4 = list2[3];
							string image = text4.Trim();
							row.image = image;
							string text5 = list2[4];
							string text6 = list2[5];
							string text7 = list2[6];
							string text8 = list2[7];
							string text9 = list2[8];
							row.text = new string[5] { text5, text6, text7, text8, text9 };
							_rows.Add(row);
							((Dictionary<object, object>)(object)_byId)[(object)row.id] = row;
						}
					}
					num++;
				}
			}
			else
			{
				Debug.LogError("[Xwitter] Missing Resources/Xwitter/Tweets.csv");
			}
		}

		public static string Text(string id)
		{
			//IL_00b8: Expected Obj, but got I
			//IL_00f5: Expected Obj, but got I
			//IL_0201: Expected Obj, but got I
			//IL_0122: Expected Obj, but got I
			//IL_023a: Expected Obj, but got I
			//IL_0160: Expected Obj, but got I
			//IL_0179: Expected Obj, but got I
			//IL_01f1: Expected Obj, but got I
			//IL_01bc: Expected Obj, but got I
			Load();
			if (((Dictionary<object, object>)(object)_byId).TryGetValue((object)id, out object _))
			{
				int language = UIText.Language;
				int num;
				if (language >= 0)
				{
					bool flag = language <= 4;
					num = language;
					if (!flag)
					{
						num = 4;
					}
				}
				else
				{
					num = 0;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ stack_8_v4 (System.Object)+30]");
				object obj = 0;
				int num2 = num;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v77 @ rcx_v10+18]");
				if ((nint)num2 < (nint)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v77 @ rcx_v10+20+v89 @ rbx_v6 (System.Int32)*8]");
					if (string.IsNullOrEmpty((string)0))
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ stack_8_v4 (System.Object)+30]");
						object obj2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ rcx_v14+18]");
						if ((nint)0 > (nint)1)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ rcx_v14+28]");
							bool flag2 = string.IsNullOrEmpty((string)0);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ stack_8_v4 (System.Object)+30]");
							object obj3 = 0;
							if (!flag2)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ rax_v18+18]");
								if ((nint)0 > (nint)1)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ rax_v18+28]");
									return (string)0;
								}
							}
							else
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ rax_v18+18]");
								if ((nint)0 > (nint)0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ rax_v18+20]");
									return (string)0;
								}
							}
						}
					}
					else
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ stack_8_v4 (System.Object)+30]");
						object obj4 = 0;
						int num3 = num;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v81 @ rcx_v13+18]");
						if ((nint)num3 < (nint)0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v81 @ rcx_v13+20+v89 @ rbx_v6 (System.Int32)*8]");
							return (string)0;
						}
					}
				}
				return (string)(object)new IndexOutOfRangeException();
			}
			return "";
		}

		public static Sprite Image(string id)
		{
			//IL_0085: Expected Obj, but got I
			//IL_00ca: Expected Obj, but got I
			Load();
			if (_byId != null)
			{
				if (!((Dictionary<object, object>)(object)_byId).TryGetValue((object)id, out object value))
				{
					goto IL_00e5;
				}
				if (value != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v64 @ stack_8_v3 (System.Object)+20]");
					if (string.IsNullOrEmpty((string)0))
					{
						goto IL_00e5;
					}
					if (value != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v64 @ stack_8_v3 (System.Object)+20]");
						string path = "Xwitter/Images/" + (string)0;
						return Resources.Load<Sprite>(path);
					}
				}
			}
			return (Sprite)(object)new NullReferenceException();
			IL_00e5:
			return null;
		}

		public static bool HasUnread(PlayerData p)
		{
			//IL_0118: Expected I4, but got Obj
			//IL_007c: Expected Obj, but got I4
			//IL_00a0: Unknown result type (might be due to invalid IL or missing references)
			//IL_00a5: Expected I4, but got Unknown
			if (p == null)
			{
				return false;
			}
			List<XwitterPost> xwitterPosts = p.xwitterPosts;
			if (p.xwitterPosts != null)
			{
				if (xwitterPosts._size == 0)
				{
					return true;
				}
				object obj = xwitterPosts._size - p.xwitterSeenCount;
				int num = xwitterPosts._size ^ p.xwitterSeenCount;
				int num2 = xwitterPosts._size ^ obj;
				int num3 = num & num2;
				bool flag = num3 < 0;
				bool flag2 = (nint)obj < 0;
				bool flag3 = obj == null;
				bool flag4 = flag2 == flag;
				bool flag5 = !flag3;
				return flag5 & flag4;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		public static void MarkRead(PlayerData p)
		{
			if (p != null)
			{
				EnsureHistory(p);
				List<XwitterPost> xwitterPosts = p.xwitterPosts;
				bool flag = p.xwitterMood == 0;
				p.xwitterSeenCount = xwitterPosts._size;
				if (!flag && p.xwitterMoodVisitDay == p.daysSinceArinArrived)
				{
					p.xwitterMoodSeen = true;
				}
				Action changed = XwitterFeed.m_Changed;
				if (XwitterFeed.m_Changed != null)
				{
					IntPtr invoke_impl = ((Delegate)changed).invoke_impl;
					IntPtr method = ((Delegate)changed).method;
					IntPtr method_code = ((Delegate)changed).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v86 @ rax_v12 (System.IntPtr) (should have been resolved before IL gen)");
				}
			}
		}

		private static void EnsureHistory(PlayerData p)
		{
			Load();
			Predicate<XwitterPost> match = _003C_003Ec._003C_003E9__34_0;
			if (_003C_003Ec._003C_003E9__34_0 == null)
			{
				match = (_003C_003Ec._003C_003E9__34_0 = (Predicate<object>)((XwitterPost x) =>
				{
					//IL_009b: Expected I4, but got Obj
					//IL_0084: Expected Obj, but got I
					if (x != null && _byId != null)
					{
						bool flag2 = ((Dictionary<object, object>)(object)_byId).TryGetValue((object)x.id, out object value);
						if (!flag2)
						{
							return flag2;
						}
						if (value != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v74 @ stack_10_v3 (System.Object)+18]");
							return (string)0 == "first";
						}
					}
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}));
			}
			int num = p.xwitterPosts.FindIndex(match);
			bool flag = num >= 0;
			int num2 = num;
			if (!flag)
			{
				Row row = Pick(p, "first");
				if (row == null)
				{
					return;
				}
				int num3 = p.currentYear;
				if (p.currentMonth < 5 || (p.currentMonth == 5 && p.currentDay < 8))
				{
					num3--;
				}
				XwitterPost xwitterPost = new XwitterPost();
				xwitterPost.id = row.id;
				xwitterPost.year = num3;
				xwitterPost.month = 5;
				xwitterPost.day = 8;
				((List<object>)(object)p.xwitterPosts).Insert(0, (object)xwitterPost);
				num2 = 0;
			}
			XwitterPost xwitterPost2 = p.xwitterPosts[num2];
			xwitterPost2.month = 5;
			xwitterPost2.day = 8;
			if (!_byId.ContainsKey("birthday_adult"))
			{
				return;
			}
			Predicate<XwitterPost> match2 = _003C_003Ec._003C_003E9__34_1;
			if (_003C_003Ec._003C_003E9__34_1 == null)
			{
				match2 = (_003C_003Ec._003C_003E9__34_1 = (Predicate<object>)((XwitterPost x) =>
				{
					//IL_005d: Expected I4, but got Obj
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A705C]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					if (x == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					return x.id == "birthday_adult";
				}));
			}
			if (p.xwitterPosts.Exists(match2))
			{
				return;
			}
			int num4 = num2 + 1;
			while (true)
			{
				List<XwitterPost> xwitterPosts = p.xwitterPosts;
				if (num4 >= xwitterPosts._size)
				{
					break;
				}
				XwitterPost xwitterPost3 = xwitterPosts[num4];
				if (xwitterPost3.year != xwitterPost2.year)
				{
					break;
				}
				XwitterPost xwitterPost4 = p.xwitterPosts[num4];
				if (xwitterPost4.month >= 6)
				{
					XwitterPost xwitterPost5 = p.xwitterPosts[num4];
					if (xwitterPost5.month != 6)
					{
						break;
					}
					XwitterPost xwitterPost6 = p.xwitterPosts[num4];
					if (xwitterPost6.day >= 9)
					{
						break;
					}
				}
				num4++;
			}
			XwitterPost xwitterPost7 = new XwitterPost();
			xwitterPost7.id = "birthday_adult";
			xwitterPost7.year = xwitterPost2.year;
			xwitterPost7.month = 6;
			xwitterPost7.day = 9;
			((List<object>)(object)p.xwitterPosts).Insert(num4, (object)xwitterPost7);
		}

		public unsafe static Reactions GetReactions(XwitterPost post, PlayerData p)
		{
			//IL_0588: Expected native int or pointer, but got VT
			//IL_0070: Expected Obj, but got I
			//IL_05c2: Expected VT, but got Obj
			//IL_0179: Unknown result type (might be due to invalid IL or missing references)
			//IL_017e: Expected I4, but got Unknown
			//IL_0202: Unknown result type (might be due to invalid IL or missing references)
			//IL_0207: Expected I4, but got Unknown
			//IL_06e8: Expected native int or pointer, but got VT
			//IL_0704: Expected native int or pointer, but got VT
			//IL_0720: Expected native int or pointer, but got VT
			//IL_0559: Expected native int or pointer, but got VT
			//IL_0575: Expected native int or pointer, but got VT
			//IL_028b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0290: Expected I4, but got Unknown
			Reactions reactions = default;
			((Reactions*)(nint)reactions)->replies = 0;
			Load();
			object obj;
			if (post != null && ((Dictionary<object, object>)(object)_byId).TryGetValue((object)post.id, out object _))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v103 @ stack_10_v6 (System.Object)+18]");
				obj = 0;
			}
			else
			{
				obj = "normal";
			}
			if (!((Dictionary<object, Vector2>)(object)LikeShare).TryGetValue(obj, out Vector2 _))
			{
				Vector2 vector = ((Dictionary<object, Vector2>)(object)LikeShare)[(object)"normal"];
			}
			string text5;
			if (post != null)
			{
				int num = FollowersOn(post.year, post.month, post.day);
				string[] array = new string[7];
				if (array.Length > 0)
				{
					array[0] = post.id;
					if (array.Length > 1)
					{
						array[1] = "@";
						int num2 = post + 24;
						string text = ((int*)num2)->ToString();
						if (array.Length > 2)
						{
							array[2] = text;
							if (array.Length > 3)
							{
								array[3] = "-";
								int num3 = post + 28;
								string text2 = ((int*)num3)->ToString();
								if (array.Length > 4)
								{
									array[4] = text2;
									if (array.Length > 5)
									{
										array[5] = "-";
										int num4 = post + 32;
										string text3 = ((int*)num4)->ToString();
										if (array.Length > 6)
										{
											array[6] = text3;
											string text4 = string.Concat(array);
											text5 = text4;
											goto IL_05c2;
										}
									}
								}
							}
						}
					}
				}
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (Reactions)ex;
			}
			text5 = "";
			goto IL_05c2;
			IL_05c2:
			bool flag2;
			if ((string)obj != "good" && !((string)obj).StartsWith("birthday") && (string)obj != "halloween" && (string)obj != "christmas")
			{
				bool flag = (string)obj == "newyear";
				flag2 = flag;
			}
			else
			{
				flag2 = true;
			}
			if ((string)obj == "bad" || flag2)
			{
			}
			if (!((string)obj != "bad") || !((string)obj != "first") || !((string)obj).StartsWith("birthday"))
			{
			}
			float num5 = Roll(text5, "likes");
			if (0f > num5 || num5 > 1f)
			{
			}
			float num6 = Roll(text5, "reposts");
			if (0f > num6 || num6 > 1f)
			{
			}
			float num7 = Roll(text5, "replies");
			if (0f > num7 || num7 > 1f)
			{
			}
			float num8 = Roll(text5, "views");
			if (0f > num8 || num8 > 1f)
			{
			}
			bool likes = default;
			if (p == null || post == null || post.year != p.currentYear || post.month != p.currentMonth || post.day != p.currentDay)
			{
				((Reactions*)(nint)reactions)->replies = 0;
				bool replies = ((Dictionary<string, Vector2>)(object)text5).TryGetValue((string)null, out *(Vector2*)null);
				((Reactions*)(nint)reactions)->replies = (replies ? 1 : 0);
				bool reposts = ((Dictionary<string, Vector2>)(object)text5).TryGetValue((string)null, out *(Vector2*)null);
				((Reactions*)(nint)reactions)->reposts = (reposts ? 1 : 0);
				likes = ((Dictionary<string, Vector2>)(object)text5).TryGetValue((string)null, out *(Vector2*)null);
			}
			((Reactions*)(nint)reactions)->likes = (likes ? 1 : 0);
			bool views = ((Dictionary<string, Vector2>)(object)text5).TryGetValue((string)null, out *(Vector2*)null);
			((Reactions*)(nint)reactions)->views = (views ? 1 : 0);
			return reactions;
		}

		private static float Roll(string seed, string salt)
		{
			//IL_00e1: Expected Obj, but got I8
			//IL_0070: Unknown result type (might be due to invalid IL or missing references)
			//IL_0075: Expected I4, but got Unknown
			//IL_0083: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A704B]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text = seed + "#" + salt;
			object obj = 2166136261L;
			int num = 0;
			int num2 = 0;
			while (num < text.Length)
			{
				char c = text[num2];
				int num3 = c ^ obj;
				obj = num3 * 16777619;
				num2++;
				num = num2;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm0,rax\"");
			return 0f * 5.9604645E-08f;
		}

		public static string CountText(int n)
		{
			int num = default;
			if (num >= 10000)
			{
				float num2 = (float)num / 1000f;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
				CultureInfo invariantCulture = CultureInfo.InvariantCulture;
				float num3 = default;
				string arg = num3.ToString("0.#", invariantCulture);
				float num4 = (float)num / 100f;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
				CultureInfo invariantCulture2 = CultureInfo.InvariantCulture;
				string arg2 = num3.ToString("0.#", invariantCulture2);
				string format = UIText.Get("ui.xwitter.count_big");
				return string.Format(format, arg, arg2);
			}
			CultureInfo invariantCulture3 = CultureInfo.InvariantCulture;
			int num5 = default;
			return num5.ToString("#,0", invariantCulture3);
		}

		public static void OnNewDay(PlayerData p)
		{
			//IL_01f6: Expected Obj, but got I4
			//IL_01a8: Expected Obj, but got I4
			//IL_02c5: Expected Obj, but got I4
			//IL_030f: Expected Obj, but got I4
			//IL_0560: Expected Obj, but got I4
			//IL_0431: Expected I4, but got I8
			if (p == null)
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7051]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text;
			if (p.currentMonth == 10)
			{
				if (p.currentDay != 31)
				{
					goto IL_01ad;
				}
				text = "halloween";
			}
			else if (p.currentMonth == 12)
			{
				if (p.currentDay != 24)
				{
					goto IL_01ad;
				}
				text = "christmas";
			}
			else if (p.currentMonth == 1)
			{
				if (p.currentDay != p.currentMonth)
				{
					goto IL_01ad;
				}
				text = "newyear";
			}
			else
			{
				if (p.currentMonth != 6 || p.currentDay != 9)
				{
					goto IL_01ad;
				}
				text = "birthday";
			}
			object obj;
			if (text != null)
			{
				Row row = Pick(p, text);
				Post(p, row);
				obj = 0;
			}
			goto IL_01ad;
			IL_01ad:
			bool flag = p.currentMonth != p.nextArinVisitMonth;
			bool flag2 = false;
			if (!flag)
			{
				object obj2 = p.currentDay - p.nextArinVisitDay;
				bool flag3 = obj2 == null;
				flag2 = flag3;
			}
			int num = p.currentMonth;
			int num2 = p.currentDay + 1;
			int daysInMonth = GameCalendar.GetDaysInMonth(p.currentMonth);
			if (num2 > daysInMonth)
			{
				int num3 = p.currentMonth + 1;
				bool flag4 = p.currentMonth == 12;
				num2 = 1;
				num = 1;
				if (!flag4)
				{
					num2 = 1;
					num = num3;
				}
			}
			bool flag5;
			if (num != p.nextArinVisitMonth)
			{
				flag5 = false;
			}
			else
			{
				object obj3 = num2 - p.nextArinVisitDay;
				bool flag6 = obj3 == null;
				flag5 = flag6;
			}
			if (flag5)
			{
				int visitDay = p.daysSinceArinArrived + 1;
				PostMood(p, visitDay);
				obj = 0;
			}
			string kind;
			if (!flag2)
			{
				if (flag5 || p.daysSinceArinArrived != p.xwitterFillerDay)
				{
					goto IL_03c1;
				}
				kind = "filler";
			}
			else
			{
				if (p.xwitterMoodVisitDay != p.daysSinceArinArrived)
				{
					PostMood(p, p.daysSinceArinArrived);
				}
				kind = "visit";
			}
			Row row2 = Pick(p, kind);
			Post(p, row2);
			obj = 0;
			goto IL_03c1;
			IL_03c1:
			if (p.xwitterMoodVisitDay >= 0 && p.xwitterMoodVisitDay < p.daysSinceArinArrived)
			{
				p.xwitterMood = 0;
				p.xwitterMoodVisitDay = -1;
				p.xwitterMoodSeen = false;
			}
			Action changed = XwitterFeed.m_Changed;
			if (XwitterFeed.m_Changed != null)
			{
				IntPtr invoke_impl = ((Delegate)changed).invoke_impl;
				IntPtr method = ((Delegate)changed).method;
				IntPtr method_code = ((Delegate)changed).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v136 @ rax_v26 (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		public static void OnVisitScheduled(PlayerData p, int daysLater)
		{
			//IL_007d: Expected I4, but got I8
			if (p != null)
			{
				if (daysLater > 10)
				{
					int num = daysLater >> 1;
					int xwitterFillerDay = num + p.daysSinceArinArrived;
					p.xwitterFillerDay = xwitterFillerDay;
				}
				else
				{
					p.xwitterFillerDay = -1;
				}
			}
		}

		private static void PostMood(PlayerData p, int visitDay)
		{
			int num = UnityEngine.Random.Range(0, 100);
			string kind;
			int xwitterMood;
			if (num < 20)
			{
				kind = "good";
				xwitterMood = 1;
			}
			else if (num < 40)
			{
				kind = "bad";
				xwitterMood = 2;
			}
			else
			{
				kind = "normal";
				xwitterMood = 0;
			}
			Row row = Pick(p, kind);
			Post(p, row);
			p.xwitterMood = xwitterMood;
			p.xwitterMoodVisitDay = visitDay;
			p.xwitterMoodSeen = false;
		}

		private static void ClearMood(PlayerData p)
		{
			//IL_0020: Expected I4, but got I8
			p.xwitterMood = 0;
			p.xwitterMoodVisitDay = -1;
			p.xwitterMoodSeen = false;
		}

		private static void Post(PlayerData p, Row row)
		{
			if (row != null)
			{
				List<object> xwitterPosts = (List<object>)(object)p.xwitterPosts;
				XwitterPost xwitterPost = new XwitterPost();
				xwitterPost.id = row.id;
				xwitterPost.year = p.currentYear;
				xwitterPost.month = p.currentMonth;
				xwitterPost.day = p.currentDay;
				int version = xwitterPosts._version + 1;
				xwitterPosts._version = version;
				object[] items = xwitterPosts._items;
				if (xwitterPosts._size >= items.Length)
				{
					xwitterPosts.AddWithResize((object)xwitterPost);
					return;
				}
				int size = xwitterPosts._size + 1;
				xwitterPosts._size = size;
				int num = default;
				items[num] = xwitterPost;
			}
		}

		private unsafe static Row Pick(PlayerData p, string kind)
		{
			//IL_00a8: Expected Obj, but got Ref
			//IL_02e5: Expected Obj, but got I
			_003C_003Ec__DisplayClass46_0 CS_0024_003C_003E8__locals9 = new _003C_003Ec__DisplayClass46_0();
			Load();
			if (p != null)
			{
				int affectionLevel = MassageState.GetAffectionLevel(p.affection);
				List<Row> list = new List<Row>();
				if (_rows != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					List<object>.Enumerator enumerator = default;
					Row row = default;
					while (enumerator.MoveNext())
					{
						bool flag = row == null;
						string text = (string)(&enumerator);
						if (!flag)
						{
							if (!(row.kind == kind))
							{
								continue;
							}
							if (row != null)
							{
								if (row.minLevel <= affectionLevel)
								{
									if (list == null)
									{
										throw new NullReferenceException();
									}
									list.Add(row);
								}
								continue;
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					((List<Row>.Enumerator*)(&enumerator))->Dispose();
					if (list != null)
					{
						if (list._size == 0)
						{
							return null;
						}
						HashSet<string> used = (HashSet<string>)(object)new HashSet<object>();
						if (CS_0024_003C_003E8__locals9 != null)
						{
							CS_0024_003C_003E8__locals9.used = used;
							CS_0024_003C_003E8__locals9.last = null;
							if (p.xwitterPosts != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
								List<object>.Enumerator enumerator2 = default;
								while (enumerator2.MoveNext())
								{
									if (row != null)
									{
										if (CS_0024_003C_003E8__locals9.used != null)
										{
											bool flag2 = CS_0024_003C_003E8__locals9.used.Add(row.id);
											if (row != null)
											{
												if (_byId != null)
												{
													if (((Dictionary<object, object>)(object)_byId).TryGetValue((object)row.id, out object value))
													{
														if (value == null)
														{
															throw new NullReferenceException();
														}
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v411 @ stack_-A0_v13 (System.Object)+18]");
														if ((string)0 == kind)
														{
															CS_0024_003C_003E8__locals9.last = row.id;
														}
													}
													continue;
												}
												throw new NullReferenceException();
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								((List<XwitterPost>.Enumerator*)(&enumerator2))->Dispose();
								Predicate<Row> match = (Predicate<object>)((Row r) =>
								{
									//IL_005d: Expected I4, but got Obj
									if (r == null || CS_0024_003C_003E8__locals9.used == null)
									{
										NullReferenceException ex = new NullReferenceException();
										return (byte)(int)ex != 0;
									}
									bool flag4 = ((HashSet<object>)(object)CS_0024_003C_003E8__locals9.used).Contains((object)r.id);
									return (byte)((flag4 ? 1u : 0u) ^ 1u) != 0;
								});
								List<object> list2 = ((List<object>)(object)list).FindAll((Predicate<object>)match);
								if (list2 != null)
								{
									int index;
									List<object> list5;
									if (list2._size <= 0)
									{
										Predicate<Row> match2 = (Predicate<object>)((Row r) =>
										{
											//IL_0048: Expected I4, but got Obj
											if (r == null)
											{
												NullReferenceException ex = new NullReferenceException();
												return (byte)(int)ex != 0;
											}
											return r.id != CS_0024_003C_003E8__locals9.last;
										});
										List<object> list3 = ((List<object>)(object)list).FindAll((Predicate<object>)match2);
										if (list3 == null)
										{
											goto IL_0423;
										}
										bool flag3 = list3._size <= 0;
										List<object> list4 = (List<object>)(object)list;
										if (!flag3)
										{
											list4 = list3;
										}
										int num = UnityEngine.Random.Range(0, list4._size);
										index = num;
										list5 = list4;
									}
									else
									{
										int num2 = UnityEngine.Random.Range(0, list2._size);
										index = num2;
										list5 = list2;
									}
									return ((List<Row>)(object)list5)[index];
								}
							}
						}
					}
				}
			}
			goto IL_0423;
			IL_0423:
			throw new NullReferenceException();
		}

		private static string SpecialKind(int month, int day)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7051]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			switch (month)
			{
			case 10:
				if (day == 31)
				{
					return "halloween";
				}
				break;
			case 12:
				if (day == 24)
				{
					return "christmas";
				}
				break;
			case 1:
				if (day == month)
				{
					return "newyear";
				}
				break;
			case 6:
				if (day == 9)
				{
					return "birthday";
				}
				break;
			}
			return null;
		}

		private static void NextDay(int month, int day, out int nextMonth, out int nextDay)
		{
			nextMonth.m_value = month;
			int num = (nextDay.m_value = day + 1);
			int daysInMonth = GameCalendar.GetDaysInMonth(month);
			if (num > daysInMonth)
			{
				nextDay.m_value = 1;
				bool flag = month == 12;
				int num2 = month + 1;
				int value = 1;
				if (!flag)
				{
					value = num2;
				}
				nextMonth.m_value = value;
			}
		}

		public static Mood TakeMassageMood(PlayerData p)
		{
			//IL_0090: Expected I4, but got I8
			if (p != null)
			{
				Mood result = ((p.xwitterMoodSeen && p.xwitterMoodVisitDay == p.daysSinceArinArrived) ? ((Mood)p.xwitterMood) : Mood.None);
				p.xwitterMood = 0;
				p.xwitterMoodVisitDay = -1;
				p.xwitterMoodSeen = false;
				return result;
			}
			return Mood.None;
		}

		static XwitterFeed()
		{
			Vector2 value = default;
			LikeShare = new Dictionary<string, Vector2>
			{
				{
					(object)"first",
					value
				},
				{
					(object)"good",
					value
				},
				{
					(object)"bad",
					value
				},
				{
					(object)"normal",
					value
				},
				{
					(object)"visit",
					value
				},
				{
					(object)"filler",
					value
				},
				{
					(object)"halloween",
					value
				},
				{
					(object)"christmas",
					value
				},
				{
					(object)"newyear",
					value
				},
				{
					(object)"birthday",
					value
				},
				{
					(object)"birthday_adult",
					value
				}
			};
		}
	}
}
