using System;
using System.Globalization;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public static class FertilityCycle
	{
		public enum Egg
		{
			None = 0,
			Egg1 = 1,
			Egg2 = 2,
			Egg3 = 3,
			Egg4Fail = 4,
			Egg4Success = 5,
			EggReveal = 6,
			Egg5 = 7
		}

		private static readonly string[] Phases = new string[4] { "menstrual", "follicular", "ovulation", "luteal" };

		private static readonly float[,] SizeStart;

		private static readonly float[,] SizeEnd;

		private static readonly float[] WeightStart;

		private static readonly float[] WeightEnd;

		private static readonly int[] PheromoneMin;

		private static readonly int[] PheromoneMax;

		private static readonly string[] CupKeys;

		private static readonly float[] ArousalGain;

		private static readonly float[] ArousalLoss;

		private static readonly float[] AffectionGain;

		private static readonly float[] AffectionLoss;

		[CompilerGenerated]
		private static Action m_Changed;

		private static readonly string[] ProfileLangObjects;

		private static PlayerData Player
		{
			get
			{
				if (!(DataManager.instance != null))
				{
					return null;
				}
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					return instance.nowPlayer;
				}
				return (PlayerData)(object)new NullReferenceException();
			}
		}

		private static bool Active
		{
			get
			{
				//IL_000e: Expected I4, but got Obj
				//IL_0064: Expected I4, but got Obj
				bool flag = (byte)(int)Player != 0;
				if (!flag)
				{
					return flag;
				}
				PlayerData player = Player;
				if (player != null)
				{
					return player.fertilityUnlocked;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
		}

		public static event Action Changed
		{
			[CompilerGenerated]
			add
			{
				//IL_004f: Expected I, but got Obj
				//IL_0098: Expected Obj, but got I
				Delegate obj = FertilityCycle.m_Changed;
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
					nint num = (nint)typeof(FertilityCycle);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v6 (Il2CppClass<WRMY.Lobby.FertilityCycle>)+B8]");
					object obj4 = (nint)0 + (nint)96;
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
				Delegate obj = FertilityCycle.m_Changed;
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
					nint num = (nint)typeof(FertilityCycle);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v6 (Il2CppClass<WRMY.Lobby.FertilityCycle>)+B8]");
					object obj4 = (nint)0 + (nint)96;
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

		public static int Week(int day)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0020: Unknown result type (might be due to invalid IL or missing references)
			//IL_0025: Expected Obj, but got Unknown
			//IL_004a: Unknown result type (might be due to invalid IL or missing references)
			//IL_004f: Expected Obj, but got Unknown
			//IL_005c: Expected I4, but got Obj
			object obj = day - 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
			IntPtr intPtr = default;
			object obj2 = (nint)intPtr + obj;
			object obj3 = obj2 >> 2;
			object obj4 = obj3 >> 31;
			object obj5 = obj4 + 1;
			int num = (int)(obj5 + obj3);
			if (num >= 1)
			{
				if (num > 4)
				{
					return 4;
				}
			}
			else
			{
				num = 1;
			}
			return num;
		}

		public static int Week(PlayerData p)
		{
			//IL_001d: Expected Obj, but got I4
			//IL_002f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0034: Expected Obj, but got Unknown
			//IL_0059: Unknown result type (might be due to invalid IL or missing references)
			//IL_005e: Expected Obj, but got Unknown
			//IL_006b: Expected I4, but got Obj
			int num;
			if (p != null)
			{
				object obj = p.currentDay - 1;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
				IntPtr intPtr = default;
				object obj2 = (nint)intPtr + obj;
				object obj3 = obj2 >> 2;
				object obj4 = obj3 >> 31;
				object obj5 = obj4 + 1;
				num = (int)(obj5 + obj3);
				if (num >= 1)
				{
					if (num > 4)
					{
						return 4;
					}
					goto IL_00d9;
				}
			}
			num = 1;
			goto IL_00d9;
			IL_00d9:
			return num;
		}

		private static float WeekProgress(int month, int day)
		{
			//IL_0013: Expected Obj, but got I4
			//IL_0025: Unknown result type (might be due to invalid IL or missing references)
			//IL_002a: Expected Obj, but got Unknown
			//IL_004f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0054: Expected Obj, but got Unknown
			//IL_0115: Expected Obj, but got I4
			//IL_01a4: Expected F4, but got I4
			//IL_00b5: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ba: Expected I4, but got Unknown
			//IL_00c8: Expected Obj, but got I4
			//IL_012b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0130: Expected Obj, but got Unknown
			//IL_0138: Unknown result type (might be due to invalid IL or missing references)
			//IL_013d: Expected Obj, but got Unknown
			//IL_00a7: Expected Obj, but got I4
			//IL_0199: Expected F4, but got I4
			object obj = day - 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
			object obj2 = day + obj;
			object obj3 = obj2 >> 2;
			object obj4 = obj3 >> 31;
			object obj5 = obj4 + 1;
			object obj6 = obj5 + obj3;
			int num;
			object obj8;
			if ((nint)obj6 >= 1)
			{
				object obj7;
				if ((nint)obj6 > 4)
				{
					obj7 = 22;
				}
				else
				{
					num = obj6 * 7;
					obj7 = num - 6;
					bool flag = (nint)obj6 < 4;
					obj8 = obj7;
					if (flag)
					{
						goto IL_01a9;
					}
				}
				num = GameCalendar.GetDaysInMonth(month);
				obj8 = obj7;
			}
			else
			{
				obj8 = 1;
				num = 7;
			}
			goto IL_01a9;
			IL_01a9:
			if (num > (nint)obj8)
			{
				object obj9 = day - obj8;
				object obj10 = num - obj8;
				float num2 = (float)obj9 / (float)obj10;
				if (!(0f > num2))
				{
					if (num2 > 1f)
					{
						return 1f;
					}
				}
				else
				{
					num2 = 0f;
				}
				return num2;
			}
			return 0f;
		}

		public static string PhaseKey(int week)
		{
			//IL_0013: Expected Obj, but got I4
			string[] phases = Phases;
			object obj = week - 1;
			if ((nint)obj < phases.Length)
			{
				return "fertility.phase." + phases[obj];
			}
			return (string)(object)new IndexOutOfRangeException();
		}

		public static string RiskKey(int week)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6E73]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (week == 3)
			{
				return "fertility.risk.danger";
			}
			bool flag = week != 2;
			string result = "fertility.risk.safe";
			if (!flag)
			{
				result = "fertility.risk.low";
			}
			return result;
		}

		public unsafe static void Sizes(PlayerData p, out float bust, out float waist, out float hip)
		{
			//IL_0077: Expected F4, but got I4
			//IL_0080: Expected Obj, but got I4
			//IL_0356: Expected Obj, but got I4
			//IL_036d: Expected Obj, but got Ref
			//IL_0392: Unknown result type (might be due to invalid IL or missing references)
			//IL_0397: Expected Obj, but got Unknown
			//IL_0095: Expected Obj, but got I
			//IL_009e: Unknown result type (might be due to invalid IL or missing references)
			//IL_00a3: Expected Obj, but got Unknown
			//IL_0041: Expected Obj, but got I4
			//IL_00b8: Unknown result type (might be due to invalid IL or missing references)
			//IL_00bd: Expected Obj, but got Unknown
			//IL_00db: Expected Obj, but got I
			//IL_00e4: Unknown result type (might be due to invalid IL or missing references)
			//IL_00e9: Expected Obj, but got Unknown
			//IL_00fe: Unknown result type (might be due to invalid IL or missing references)
			//IL_0103: Expected Obj, but got Unknown
			//IL_0033: Expected Obj, but got I4
			//IL_0162: Expected F4, but got I4
			//IL_03e8: Expected Obj, but got I
			//IL_0177: Expected Obj, but got I
			//IL_0180: Unknown result type (might be due to invalid IL or missing references)
			//IL_0185: Expected Obj, but got Unknown
			//IL_019a: Unknown result type (might be due to invalid IL or missing references)
			//IL_019f: Expected Obj, but got Unknown
			//IL_01bd: Expected Obj, but got I
			//IL_01c6: Unknown result type (might be due to invalid IL or missing references)
			//IL_01cb: Expected Obj, but got Unknown
			//IL_01e0: Unknown result type (might be due to invalid IL or missing references)
			//IL_01e5: Expected Obj, but got Unknown
			//IL_0244: Expected F4, but got I4
			//IL_046f: Expected Obj, but got I
			//IL_0259: Expected Obj, but got I
			//IL_0262: Unknown result type (might be due to invalid IL or missing references)
			//IL_0267: Expected Obj, but got Unknown
			//IL_027c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0281: Expected Obj, but got Unknown
			//IL_029f: Expected Obj, but got I
			//IL_02a8: Unknown result type (might be due to invalid IL or missing references)
			//IL_02ad: Expected Obj, but got Unknown
			//IL_02c2: Unknown result type (might be due to invalid IL or missing references)
			//IL_02c7: Expected Obj, but got Unknown
			//IL_031c: Expected F4, but got I4
			//IL_04f6: Expected Obj, but got I
			float num;
			object obj;
			if (p == null)
			{
				num = 0f;
				obj = 1;
			}
			else
			{
				object obj2 = p.currentDay - 1;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
				object obj3 = default;
				object obj4 = obj3 >> 2;
				object obj5 = obj4 >> 31;
				object obj6 = obj5 + 1;
				obj = obj6 + obj4;
				if ((nint)obj >= 1)
				{
					if ((nint)obj > 4)
					{
						obj = 4;
					}
				}
				else
				{
					obj = 1;
				}
				float num2 = WeekProgress(p.currentMonth, p.currentDay);
				num = num2;
			}
			float[,] sizeStart = SizeStart;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v209 @ rcx_v6 (System.Single[2])+10]");
			object obj7 = 0;
			object obj8 = obj - 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v233 @ rax_v11+10]");
			object obj9 = 0 * obj8;
			float[,] sizeEnd = SizeEnd;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v280 @ rcx_v9 (System.Single[2])+10]");
			object obj10 = 0;
			object obj11 = obj - 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v374 @ rax_v13+10]");
			object obj12 = 0 * obj11;
			float num3;
			if (0f > num)
			{
				num3 = 0f;
			}
			else
			{
				num3 = ((num > 1f) ? 1f : num);
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v280 @ rcx_v9 (System.Single[2])+20+v551 @ rdx_v7*4]");
			nint num4 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v209 @ rcx_v6 (System.Single[2])+20+v263 @ rdx_v5*4]");
			object obj13 = num4 - 0;
			float num5 = (float)obj13 * num3;
			float num6 = num5;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v209 @ rcx_v6 (System.Single[2])+20+v263 @ rdx_v5*4]");
			float num7 = num6 + 0f;
			float num8 = num7 + num7;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003030");
			float value = num8 * 0.5f;
			bust.m_value = value;
			float[,] sizeStart2 = SizeStart;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v264 @ rdx_v8 (System.Single[2])+10]");
			object obj14 = 0;
			object obj15 = obj - 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v375 @ rax_v16+10]");
			object obj16 = 0 * obj15;
			float[,] sizeEnd2 = SizeEnd;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v265 @ rdx_v9 (System.Single[2])+10]");
			object obj17 = 0;
			object obj18 = obj - 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v376 @ rax_v18+10]");
			object obj19 = 0 * obj18;
			float num9;
			if (0f > num)
			{
				num9 = 0f;
			}
			else
			{
				num9 = ((num > 1f) ? 1f : num);
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v265 @ rdx_v9 (System.Single[2])+24+v282 @ rcx_v13*4]");
			nint num10 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v264 @ rdx_v8 (System.Single[2])+24+v281 @ rcx_v11*4]");
			object obj20 = num10 - 0;
			float num11 = (float)obj20 * num9;
			float num12 = num11;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v264 @ rdx_v8 (System.Single[2])+24+v281 @ rcx_v11*4]");
			float num13 = num12 + 0f;
			float num14 = num13 + num13;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003030");
			float value2 = num14 * 0.5f;
			waist.m_value = value2;
			float[,] sizeStart3 = SizeStart;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v266 @ rdx_v10 (System.Single[2])+10]");
			object obj21 = 0;
			object obj22 = obj - 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v377 @ rax_v21+10]");
			object obj23 = 0 * obj22;
			float[,] sizeEnd3 = SizeEnd;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v267 @ rdx_v11 (System.Single[2])+10]");
			object obj24 = 0;
			object obj25 = obj - 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v378 @ rax_v23+10]");
			object obj26 = 0 * obj25;
			if (!(0f > num))
			{
				if (num > 1f)
				{
					num = 1f;
				}
			}
			else
			{
				num = 0f;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v267 @ rdx_v11 (System.Single[2])+28+v522 @ rcx_v17*4]");
			nint num15 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v266 @ rdx_v10 (System.Single[2])+28+v283 @ rcx_v15*4]");
			object obj27 = num15 - 0;
			float num16 = (float)obj27 * num;
			float num17 = num16;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v266 @ rdx_v10 (System.Single[2])+28+v283 @ rcx_v15*4]");
			float num18 = num17 + 0f;
			float num19 = num18 + num18;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003030");
			float value3 = num19 * 0.5f;
			hip.m_value = value3;
		}

		public static float Weight(PlayerData p)
		{
			//IL_0141: Expected I, but got Obj
			//IL_0085: Expected F4, but got I4
			//IL_008e: Expected Obj, but got I4
			//IL_0176: Expected Obj, but got I4
			//IL_0188: Unknown result type (might be due to invalid IL or missing references)
			//IL_018d: Expected Obj, but got Unknown
			//IL_01b2: Unknown result type (might be due to invalid IL or missing references)
			//IL_01b7: Expected Obj, but got Unknown
			//IL_009c: Unknown result type (might be due to invalid IL or missing references)
			//IL_00a1: Expected Obj, but got Unknown
			//IL_0041: Expected Obj, but got I4
			//IL_00bd: Unknown result type (might be due to invalid IL or missing references)
			//IL_00c2: Expected Obj, but got Unknown
			//IL_0077: Expected I, but got Obj
			//IL_0033: Expected Obj, but got I4
			//IL_012e: Expected F4, but got I4
			nint num = (nint)typeof(FertilityCycle);
			float num2;
			object obj;
			if (p == null)
			{
				num2 = 0f;
				obj = 1;
			}
			else
			{
				object obj2 = p.currentDay - 1;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
				IntPtr intPtr = default;
				object obj3 = (nint)intPtr + obj2;
				object obj4 = obj3 >> 2;
				object obj5 = obj4 >> 31;
				object obj6 = obj5 + 1;
				obj = obj6 + obj4;
				if ((nint)obj >= 1)
				{
					if ((nint)obj > 4)
					{
						obj = 4;
					}
				}
				else
				{
					obj = 1;
				}
				float num3 = WeekProgress(p.currentMonth, p.currentDay);
				num2 = num3;
				num = (nint)typeof(FertilityCycle);
			}
			float[] weightStart = WeightStart;
			object obj7 = obj - 1;
			float[] weightEnd = WeightEnd;
			object obj8 = obj - 1;
			if (!(0f > num2))
			{
				bool flag = !(num2 > 1f);
				float num4 = 1f;
				if (!flag)
				{
					num4 = 1f;
					num2 = 1f;
				}
			}
			else
			{
				num2 = 0f;
			}
			float num5 = weightEnd[obj8] - weightStart[obj7];
			float num6 = num5 * num2;
			float num7 = num6 + weightStart[obj7];
			float num8 = num7 * 10f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003030");
			return num8 / 10f;
		}

		public static string CupKey(PlayerData p)
		{
			//IL_00bf: Expected Obj, but got I4
			//IL_00cd: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d2: Expected Obj, but got Unknown
			//IL_001d: Expected Obj, but got I4
			//IL_002f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0034: Expected Obj, but got Unknown
			//IL_0059: Unknown result type (might be due to invalid IL or missing references)
			//IL_005e: Expected Obj, but got Unknown
			//IL_00b1: Expected Obj, but got I4
			string[] cupKeys = CupKeys;
			object obj6;
			if (p != null)
			{
				object obj = p.currentDay - 1;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
				IntPtr intPtr = default;
				object obj2 = (nint)intPtr + obj;
				object obj3 = obj2 >> 2;
				object obj4 = obj3 >> 31;
				object obj5 = obj4 + 1;
				obj6 = obj5 + obj3;
				if ((nint)obj6 >= 1)
				{
					if ((nint)obj6 > 4)
					{
						obj6 = 4;
					}
					goto IL_00c4;
				}
			}
			obj6 = 1;
			goto IL_00c4;
			IL_00c4:
			object obj7 = obj6 - 1;
			if ((nint)obj7 < cupKeys.Length)
			{
				return cupKeys[obj7];
			}
			return (string)(object)new IndexOutOfRangeException();
		}

		public static int Pheromone(PlayerData p)
		{
			//IL_0117: Expected Obj, but got I4
			//IL_0120: Expected Obj, but got I4
			//IL_026d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0272: Expected Obj, but got Unknown
			//IL_027b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0280: Expected I4, but got Unknown
			//IL_0022: Expected Obj, but got I4
			//IL_0034: Unknown result type (might be due to invalid IL or missing references)
			//IL_0039: Expected Obj, but got Unknown
			//IL_005e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0063: Expected Obj, but got Unknown
			//IL_012e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0133: Expected Obj, but got Unknown
			//IL_0109: Expected Obj, but got I4
			//IL_02a2: Expected I4, but got Obj
			//IL_0220: Expected Obj, but got I4
			//IL_022d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0232: Expected Obj, but got Unknown
			//IL_023b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0240: Expected Obj, but got Unknown
			//IL_024d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0252: Expected Obj, but got Unknown
			//IL_017c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0181: Expected Obj, but got Unknown
			//IL_00c0: Expected Obj, but got I4
			//IL_00cd: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d2: Expected Obj, but got Unknown
			//IL_00db: Unknown result type (might be due to invalid IL or missing references)
			//IL_00e0: Expected Obj, but got Unknown
			//IL_00ed: Unknown result type (might be due to invalid IL or missing references)
			//IL_00f2: Expected Obj, but got Unknown
			//IL_00fb: Expected Obj, but got I4
			//IL_01aa: Expected I, but got Obj
			//IL_01c1: Expected Obj, but got I4
			//IL_01d1: Expected Obj, but got I
			//IL_01e1: Expected Obj, but got I
			IntPtr intPtr = default;
			int seed = default;
			while (true)
			{
				object obj6;
				object obj10;
				if (p != null)
				{
					object obj = p.currentDay - 1;
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
					object obj2 = (nint)intPtr + obj;
					object obj3 = obj2 >> 2;
					object obj4 = obj3 >> 31;
					object obj5 = obj4 + 1;
					obj6 = obj5 + obj3;
					if ((nint)obj6 >= 1)
					{
						if ((nint)obj6 > 4)
						{
							object obj7 = p.currentYear * 100;
							object obj8 = obj7 + p.currentMonth;
							object obj9 = obj8 * 100;
							obj10 = obj9 + p.currentDay;
							obj6 = 4;
							goto IL_0257;
						}
					}
					else
					{
						obj6 = 1;
					}
					object obj11 = p.currentYear * 100;
					object obj12 = obj11 + p.currentMonth;
					object obj13 = obj12 * 100;
					obj10 = obj13 + p.currentDay;
				}
				else
				{
					obj10 = 0;
					obj6 = 1;
				}
				goto IL_0257;
				IL_0257:
				System.Random random = new System.Random(seed);
				object obj14 = obj10 * 7919;
				seed = obj14 + 17;
				int[] pheromoneMin = PheromoneMin;
				object obj15 = obj6 - 1;
				if ((nint)obj15 >= pheromoneMin.Length)
				{
					break;
				}
				int num = pheromoneMin[obj15];
				int[] pheromoneMax = PheromoneMax;
				object obj16 = obj6 - 1;
				if ((nint)obj16 >= pheromoneMax.Length)
				{
					break;
				}
				nint num2 = (nint)random;
				object obj17 = pheromoneMax[obj16] + 1;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v300 @ r9_v1 (Il2CppClass<System.Random>)+198]");
				object obj18 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v300 @ r9_v1 (Il2CppClass<System.Random>)+1A0]");
				object obj19 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v284 @ rax_v18 (should have been resolved before IL gen)");
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (int)ex;
		}

		private static float Half(float v)
		{
			float num = v + v;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003030");
			return num * 0.5f;
		}

		public static string Num(float v)
		{
			CultureInfo invariantCulture = CultureInfo.InvariantCulture;
			float num = default;
			return num.ToString("0.#", invariantCulture);
		}

		public static string SizesText(PlayerData p)
		{
			Sizes(p, out var bust, out var _, out var _);
			string[] array = new string[6];
			if (array.Length > 0)
			{
				array[0] = "B";
				CultureInfo invariantCulture = CultureInfo.InvariantCulture;
				string text = bust.ToString("0.#", invariantCulture);
				if (array.Length > 1)
				{
					array[1] = text;
					if (array.Length > 2)
					{
						array[2] = " W";
						CultureInfo invariantCulture2 = CultureInfo.InvariantCulture;
						string text2 = bust.ToString("0.#", invariantCulture2);
						if (array.Length > 3)
						{
							array[3] = text2;
							if (array.Length > 4)
							{
								array[4] = " H";
								CultureInfo invariantCulture3 = CultureInfo.InvariantCulture;
								string text3 = bust.ToString("0.#", invariantCulture3);
								if (array.Length > 5)
								{
									array[5] = text3;
									return string.Concat(array);
								}
							}
						}
					}
				}
			}
			return (string)(object)new IndexOutOfRangeException();
		}

		public static string WeightText(PlayerData p)
		{
			float num = Weight(p);
			CultureInfo invariantCulture = CultureInfo.InvariantCulture;
			float num2 = default;
			return num2.ToString("0.0", invariantCulture);
		}

		public static float ScaleArousal(float delta)
		{
			//IL_009e: Expected Obj, but got I4
			//IL_0138: Expected Obj, but got I4
			//IL_014a: Unknown result type (might be due to invalid IL or missing references)
			//IL_014f: Expected Obj, but got Unknown
			//IL_0174: Unknown result type (might be due to invalid IL or missing references)
			//IL_0179: Expected Obj, but got Unknown
			//IL_00e6: Unknown result type (might be due to invalid IL or missing references)
			//IL_00eb: Expected Obj, but got Unknown
			//IL_00b1: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b6: Expected Obj, but got Unknown
			//IL_0090: Expected Obj, but got I4
			object obj6;
			if (Active)
			{
				bool flag = delta == 0f;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001804EC46Fh\"");
				if (!flag)
				{
					PlayerData player = Player;
					if (player != null)
					{
						object obj = player.currentDay - 1;
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
						IntPtr intPtr = default;
						object obj2 = (nint)intPtr + obj;
						object obj3 = obj2 >> 2;
						object obj4 = obj3 >> 31;
						object obj5 = obj4 + 1;
						obj6 = obj5 + obj3;
						if ((nint)obj6 >= 1)
						{
							if ((nint)obj6 > 4)
							{
								obj6 = 4;
							}
							goto IL_01a3;
						}
					}
					obj6 = 1;
					goto IL_01a3;
				}
			}
			return delta;
			IL_01a3:
			float[] array;
			object obj7;
			if (delta > 0f)
			{
				array = ArousalGain;
				obj7 = obj6 - 1;
			}
			else
			{
				obj7 = obj6 - 1;
				array = ArousalLoss;
			}
			return array[obj7] * delta;
		}

		public static float ScaleAffection(float delta)
		{
			//IL_009e: Expected Obj, but got I4
			//IL_0138: Expected Obj, but got I4
			//IL_014a: Unknown result type (might be due to invalid IL or missing references)
			//IL_014f: Expected Obj, but got Unknown
			//IL_0174: Unknown result type (might be due to invalid IL or missing references)
			//IL_0179: Expected Obj, but got Unknown
			//IL_00e6: Unknown result type (might be due to invalid IL or missing references)
			//IL_00eb: Expected Obj, but got Unknown
			//IL_00b1: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b6: Expected Obj, but got Unknown
			//IL_0090: Expected Obj, but got I4
			object obj6;
			if (Active)
			{
				bool flag = delta == 0f;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001804EC2CFh\"");
				if (!flag)
				{
					PlayerData player = Player;
					if (player != null)
					{
						object obj = player.currentDay - 1;
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
						IntPtr intPtr = default;
						object obj2 = (nint)intPtr + obj;
						object obj3 = obj2 >> 2;
						object obj4 = obj3 >> 31;
						object obj5 = obj4 + 1;
						obj6 = obj5 + obj3;
						if ((nint)obj6 >= 1)
						{
							if ((nint)obj6 > 4)
							{
								obj6 = 4;
							}
							goto IL_01a3;
						}
					}
					obj6 = 1;
					goto IL_01a3;
				}
			}
			return delta;
			IL_01a3:
			float[] array;
			object obj7;
			if (delta > 0f)
			{
				array = AffectionGain;
				obj7 = obj6 - 1;
			}
			else
			{
				obj7 = obj6 - 1;
				array = AffectionLoss;
			}
			return array[obj7] * delta;
		}

		public static bool Unlocked(PlayerData p)
		{
			if (p == null)
			{
				return false;
			}
			if (p.fertilityUnlocked)
			{
				return true;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804EC260");
			bool result = default;
			return result;
		}

		public static bool HasNews(PlayerData p)
		{
			if (p != null && p.fertilityUnlocked)
			{
				return !p.fertilityPageSeen;
			}
			return false;
		}

		public static void OnMassageFinished(PlayerData p, string rank)
		{
			if (p != null)
			{
				if (rank != "rage")
				{
					int massageSessionCount = p.massageSessionCount + 1;
					p.massageSessionCount = massageSessionCount;
				}
				EroUnlocks.CheckLobbyUnlocks(p);
			}
		}

		public static void Unlock(PlayerData p)
		{
			if (p != null)
			{
				p.fertilityUnlocked = true;
				p.fertilityPageSeen = false;
				Action changed = FertilityCycle.m_Changed;
				if (FertilityCycle.m_Changed != null)
				{
					IntPtr invoke_impl = ((Delegate)changed).invoke_impl;
					IntPtr method = ((Delegate)changed).method;
					IntPtr method_code = ((Delegate)changed).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v83 @ rax_v6 (System.IntPtr) (should have been resolved before IL gen)");
				}
			}
		}

		public static void NotifyChanged()
		{
			Action changed = FertilityCycle.m_Changed;
			if (FertilityCycle.m_Changed != null)
			{
				IntPtr invoke_impl = ((Delegate)changed).invoke_impl;
				IntPtr method = ((Delegate)changed).method;
				IntPtr method_code = ((Delegate)changed).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v53 @ rax_v5 (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		public static void MarkSeen(PlayerData p)
		{
			if (p != null && !p.fertilityPageSeen)
			{
				p.fertilityPageSeen = true;
				Action changed = FertilityCycle.m_Changed;
				if (FertilityCycle.m_Changed != null)
				{
					IntPtr invoke_impl = ((Delegate)changed).invoke_impl;
					IntPtr method = ((Delegate)changed).method;
					IntPtr method_code = ((Delegate)changed).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v89 @ rax_v6 (System.IntPtr) (should have been resolved before IL gen)");
				}
			}
		}

		private static int Today(PlayerData p)
		{
			//IL_0035: Expected I4, but got Obj
			if (p != null)
			{
				return p.daysSinceArinArrived;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}

		public static int SemenToday(PlayerData p)
		{
			if (p != null && p.semenDay == p.daysSinceArinArrived)
			{
				return p.semenCount;
			}
			return 0;
		}

		public static void AddSemen(PlayerData p)
		{
			//IL_004c: Expected Obj, but got I4
			//IL_005e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0063: Expected Obj, but got Unknown
			//IL_0088: Unknown result type (might be due to invalid IL or missing references)
			//IL_008d: Expected Obj, but got Unknown
			//IL_00a3: Unknown result type (might be due to invalid IL or missing references)
			//IL_00a8: Expected Obj, but got Unknown
			if (p != null)
			{
				if (p.semenDay != p.daysSinceArinArrived)
				{
					p.semenDay = p.daysSinceArinArrived;
					p.semenCount = 0;
				}
				int semenCount = p.semenCount + 1;
				p.semenCount = semenCount;
				object obj = p.currentDay - 1;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
				IntPtr intPtr = default;
				object obj2 = (nint)intPtr + obj;
				object obj3 = obj2 >> 2;
				object obj4 = obj3 >> 31;
				object obj5 = obj4 + 1;
				object obj6 = obj5 + obj3;
				object obj7 = obj6 - 1;
				if ((nint)obj7 <= 3 && (nint)obj6 == 3 && p.fertilityNightDay != p.daysSinceArinArrived)
				{
					p.fertilityNightDay = p.daysSinceArinArrived;
					p.fertilityNightChecked = false;
				}
				Action changed = FertilityCycle.m_Changed;
				if (FertilityCycle.m_Changed != null)
				{
					IntPtr invoke_impl = ((Delegate)changed).invoke_impl;
					IntPtr method = ((Delegate)changed).method;
					IntPtr method_code = ((Delegate)changed).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v104 @ rax_v13 (System.IntPtr) (should have been resolved before IL gen)");
				}
			}
		}

		public static bool NightCheckDue(PlayerData p)
		{
			if (p != null && p._shopState == 2 && p.fertilityNightDay == p.daysSinceArinArrived)
			{
				return !p.fertilityNightChecked;
			}
			return false;
		}

		public static void MarkNightChecked(PlayerData p, bool success)
		{
			if (p != null)
			{
				p.fertilityNightChecked = true;
				p.fertilityNightSuccess = success;
				Action changed = FertilityCycle.m_Changed;
				if (FertilityCycle.m_Changed != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v59.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
			}
		}

		public static bool RollFertilization(PlayerData p)
		{
			return false;
		}

		public static Egg EggFor(PlayerData p)
		{
			//IL_0021: Expected Obj, but got I4
			//IL_004c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0051: Expected Obj, but got Unknown
			//IL_00c4: Expected Obj, but got I4
			//IL_00d6: Unknown result type (might be due to invalid IL or missing references)
			//IL_00db: Expected Obj, but got Unknown
			//IL_0100: Unknown result type (might be due to invalid IL or missing references)
			//IL_0105: Expected Obj, but got Unknown
			//IL_0112: Expected I4, but got Obj
			//IL_0120: Expected Obj, but got I4
			//IL_02e9: Expected Obj, but got I4
			//IL_02f2: Unknown result type (might be due to invalid IL or missing references)
			//IL_02f7: Expected I4, but got Unknown
			if (p != null)
			{
				object obj = p.daysSinceArinArrived - p.fertilityNightDay;
				if (p.fertilityNightDay >= 0)
				{
					object obj2 = obj - 1;
					if ((nint)obj2 <= 6)
					{
						bool flag = !p.fertilityNightChecked;
						Egg result = Egg.Egg5;
						if (!flag)
						{
							result = Egg.None;
						}
						return result;
					}
				}
				object obj3 = p.currentDay - 1;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
				IntPtr intPtr = default;
				object obj4 = (nint)intPtr + obj3;
				object obj5 = obj4 >> 2;
				object obj6 = obj5 >> 31;
				object obj7 = obj6 + 1;
				Egg egg = (Egg)(obj7 + obj5);
				object obj8 = egg - 1;
				if ((nint)obj8 <= 3 && egg == Egg.Egg3)
				{
					if (p.fertilityNightDay == p.daysSinceArinArrived && p._shopState == 2)
					{
						if (!p.fertilityNightChecked)
						{
							return egg;
						}
						bool flag2 = !p.fertilityNightSuccess;
						Egg result2 = Egg.Egg4Fail;
						if (!flag2)
						{
							result2 = Egg.EggReveal;
						}
						return result2;
					}
					if (p._shopState >= 1 && p.semenDay == p.daysSinceArinArrived)
					{
						int num = p.semenCount ^ p.semenCount;
						int num2 = p.semenCount & num;
						bool flag3 = num2 < 0;
						bool flag4 = p.semenCount < 0;
						bool flag5 = p.semenCount == 0;
						bool flag6 = flag4 == flag3;
						bool flag7 = !flag5;
						object obj9 = flag7 & flag6;
						return (Egg)(obj9 + 1);
					}
					return Egg.Egg1;
				}
			}
			return Egg.None;
		}

		public static void ApplyToProfile(Transform profile)
		{
			PlayerData player = Player;
			if (!(profile != null) || player == null)
			{
				return;
			}
			int num = 0;
			while (true)
			{
				string[] profileLangObjects = ProfileLangObjects;
				if (num >= profileLangObjects.Length)
				{
					break;
				}
				string[] profileLangObjects2 = ProfileLangObjects;
				Transform transform = profile.Find(profileLangObjects2[num]);
				if (transform != null)
				{
					string value = SizesText(player);
					SetText(transform, "BWH_", value);
					string key = CupKey(player);
					string value2 = UIText.Get(key, num);
					SetText(transform, "Size_", value2);
					string text = WeightText(player);
					string value3 = text + "kg";
					SetText(transform, "Weight_", value3);
				}
				num++;
			}
		}

		private static void SetText(Transform root, string name, string value)
		{
			Transform transform = root.Find(name);
			Text text;
			if (transform != null)
			{
				Text component = transform.GetComponent<Text>();
				text = component;
			}
			else
			{
				text = null;
			}
			if (text != null)
			{
				text.text = value;
			}
		}

		static FertilityCycle()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B990");
			Array array = default;
			RuntimeHelpers.InitializeArray(array, __ldtoken(_003CPrivateImplementationDetails_003E.F29B775B918AAB4AC9669A84C1A6FAAEB1ACFBC6B56BC886BBB0A7D8A9777A7D));
			SizeStart = (float[,])array;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B990");
			Array array2 = default;
			RuntimeHelpers.InitializeArray(array2, __ldtoken(_003CPrivateImplementationDetails_003E._644A15AB153F64956AFC55CB87A8AB22E765F62F7D30045EFA2E581D5E5E6B05));
			SizeEnd = (float[,])array2;
			WeightStart = new float[4] { 41.8f, 41f, 40.6f, 41.4f };
			WeightEnd = new float[4] { 41f, 40.3f, 41.4f, 42.2f };
			PheromoneMin = new int[4] { 30, 50, 85, 40 };
			PheromoneMax = new int[4] { 40, 80, 100, 50 };
			CupKeys = new string[4] { "fertility.cup.b", "fertility.cup.full_a", "fertility.cup.b", "fertility.cup.full_b" };
			ArousalGain = new float[4] { 0.5f, 1f, 1.5f, 1f };
			ArousalLoss = new float[4] { 1.5f, 1f, 0.5f, 1f };
			AffectionGain = new float[4] { 1f, 1.5f, 1f, 0.5f };
			AffectionLoss = new float[4] { 1f, 0.5f, 1f, 2f };
			ProfileLangObjects = new string[5] { "Text_JP", "Text_EN", "Text_KR", "Text_TW", "Text_CN" };
		}
	}
}
