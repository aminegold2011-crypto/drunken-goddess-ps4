using System;
using Cpp2ILInjected;

namespace WRMY.Lobby
{
	public static class MeasureBody
	{
		public static readonly float[] BreastLeftFirst = new float[4] { 37f, 13f, 4f, 7f };

		public static readonly float[] BreastRightFirst = new float[4] { 35f, 12f, 4f, 7f };

		private static readonly float[] BreastMaxGain = new float[4] { 2.5f, 1.7f, 2f, 3f };

		public const float AnalFirst = 24f;

		public const float AnalAfterFirst = 27f;

		public const float AnalMax = 42f;

		public const float EntranceFirst = 9f;

		public const float EntranceAfterFirst = 15f;

		public const float EntranceMax = 24f;

		public const float InnerFirst = 18f;

		public const float InnerAfterFirst = 24f;

		public const float InnerMax = 31f;

		public const float DepthNormalFirst = 7f;

		public const float DepthArousedFirst = 10.5f;

		public const float DepthNormalAfterFirst = 8.7f;

		public const float DepthArousedAfterFirst = 11.3f;

		public const float DepthNormalStep = 0.05f;

		public const float DepthArousedStep = 0.15f;

		public const float DepthNormalMax = 9.2f;

		public const float DepthArousedMax = 12f;

		public const float DepthNormalRelaxed = 8.2f;

		public const float DepthArousedRelaxed = 10.9f;

		public const int ShrinkStartDays = 14;

		public const int ShrinkEndDays = 30;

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

		public static float Cap(float value, float max)
		{
			float num = default;
			if (num > max)
			{
			}
			return max;
		}

		private static int Steps(float amount, float per)
		{
			bool flag = !(0f < amount);
			float num = 0f;
			if (!flag)
			{
				num = amount;
			}
			float num2 = num / per;
			float num3 = num2 + 0.0001f;
			double num4 = Math.Floor(num3);
			return (int)num4;
		}

		public static float BreastGain(int row, float boobs, float nipples, int nippleMasturbations)
		{
			bool flag = row == 0;
			float num2;
			if (!flag)
			{
				object obj = row - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						int num = Steps(nippleMasturbations, 10f);
						num2 = (float)num * 0.15f;
					}
					else
					{
						bool flag2 = !(nipples > 0f);
						float amount = nipples;
						if (!flag2)
						{
							amount = 0f;
						}
						int num3 = Steps(amount, 5f);
						num2 = (float)num3 * 0.1f;
					}
				}
				else
				{
					bool flag3 = !(nipples > 0f);
					float amount2 = nipples;
					if (!flag3)
					{
						amount2 = 0f;
					}
					int num4 = Steps(amount2, 10f);
					num2 = (float)num4 * 0.17f;
				}
			}
			else
			{
				bool flag4 = !(boobs > 0f);
				float amount3 = boobs;
				if (!flag4)
				{
					amount3 = 0f;
				}
				int num5 = Steps(amount3, 10f);
				num2 = (float)num5 * 0.25f;
			}
			float[] breastMaxGain = BreastMaxGain;
			int num6;
			if (row >= 0)
			{
				bool flag5 = row <= 3;
				num6 = row;
				if (!flag5)
				{
					num6 = 3;
				}
			}
			else
			{
				num6 = 0;
			}
			if (num2 > breastMaxGain[num6])
			{
				num2 = breastMaxGain[num6];
			}
			return num2;
		}

		public static float AnalDiameter(PlayerData p)
		{
			if (p == null)
			{
				return 24f;
			}
			float num = ((p.analExperience <= 0) ? 24f : 27f);
			object obj = p.analMasturbationCount + p.analExperience;
			bool flag = 0 >= (nint)obj;
			object obj2 = 0;
			if (!flag)
			{
				obj2 = obj;
			}
			float num2 = (float)obj2 / 10f;
			float num3 = num2 + 0.0001f;
			double num4 = Math.Floor(num3);
			double num5 = num4 + (double)num;
			bool flag2 = !(num5 > 0.0);
			float result = (float)num5;
			if (!flag2)
			{
				result = 0f;
			}
			return result;
		}

		public static float VaginaEntrance(PlayerData p)
		{
			return VaginaDiameter(p, 9f, 15f, 24f);
		}

		public static float VaginaInner(PlayerData p)
		{
			return VaginaDiameter(p, 18f, 24f, 31f);
		}

		private static float VaginaDiameter(PlayerData p, float first, float afterFirst, float max)
		{
			float result;
			if (p != null)
			{
				bool flag = p.sexCount > 0;
				float num = afterFirst;
				if (!flag)
				{
					num = first;
				}
				object obj = p.insertMasturbationCount + p.sexCount;
				bool flag2 = 0 >= (nint)obj;
				object obj2 = 0;
				if (!flag2)
				{
					obj2 = obj;
				}
				float num2 = (float)obj2 / 10f;
				float num3 = num2 + 0.0001f;
				double num4 = Math.Floor(num3);
				double num5 = num4 + (double)num;
				bool flag3 = !(num5 > (double)max);
				result = (float)num5;
				if (!flag3)
				{
					result = max;
				}
			}
			else
			{
				result = first;
			}
			return result;
		}

		public static string SizeLabel(float mm, bool entrance)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string result;
			if (!entrance)
			{
				if (23f > mm)
				{
					goto IL_00b3;
				}
				if (26f > mm)
				{
					goto IL_00d9;
				}
				if (29f > mm)
				{
					return "L";
				}
			}
			else
			{
				if (14f > mm)
				{
					goto IL_00b3;
				}
				if (18f > mm)
				{
					goto IL_00d9;
				}
				bool flag = 22f > mm;
				result = "L";
				if (flag)
				{
					goto IL_0121;
				}
			}
			result = "XL";
			goto IL_0121;
			IL_00b3:
			return "S";
			IL_0121:
			return result;
			IL_00d9:
			return "M";
		}

		public static float DepthNormal(PlayerData p)
		{
			if (p != null && p.sexCount > 0)
			{
				float num = p.vaginaDepthNormal;
				if (!(0f < p.vaginaDepthNormal))
				{
					num = 8.7f;
				}
				float num2 = num;
				if (num2 > 0f)
				{
					num = 0f;
				}
				float num3 = num;
				bool flag = !(num3 > 0f);
				float num4 = num;
				if (!flag)
				{
					num4 = 0f;
				}
				float num5 = num;
				int num0 = ((!(num5 < 0f)) ? (p.daysSinceArinArrived - p.lastSexDay) : 0);
				int num1 = num0 + -14;
				float num6 = (float)num1 * 0.0625f;
				if (!(0f > num6))
				{
					if (num6 > 1f)
					{
						num6 = 1f;
					}
				}
				else
				{
					num6 = 0f;
				}
				if (!(0f > num6))
				{
					if (num6 > 1f)
					{
						num6 = 1f;
					}
				}
				else
				{
					num6 = 0f;
				}
				float num7 = num4 - num;
				float num8 = num7 * num6;
				return num8 + num;
			}
			return 7f;
		}

		public static float DepthAroused(PlayerData p)
		{
			if (p != null && p.sexCount > 0)
			{
				float num = p.vaginaDepthAroused;
				if (!(0f < p.vaginaDepthAroused))
				{
					num = 11.3f;
				}
				float num2 = num;
				if (num2 > 0f)
				{
					num = 0f;
				}
				float num3 = num;
				bool flag = !(num3 > 0f);
				float num4 = num;
				if (!flag)
				{
					num4 = 0f;
				}
				float num5 = num;
				int num0 = ((!(num5 < 0f)) ? (p.daysSinceArinArrived - p.lastSexDay) : 0);
				int num1 = num0 + -14;
				float num6 = (float)num1 * 0.0625f;
				if (!(0f > num6))
				{
					if (num6 > 1f)
					{
						num6 = 1f;
					}
				}
				else
				{
					num6 = 0f;
				}
				if (!(0f > num6))
				{
					if (num6 > 1f)
					{
						num6 = 1f;
					}
				}
				else
				{
					num6 = 0f;
				}
				float num7 = num4 - num;
				float num8 = num7 * num6;
				return num8 + num;
			}
			return 10.5f;
		}

		private static float Depth(PlayerData p, bool aroused)
		{
			if (p == null || p.sexCount <= 0)
			{
				if (aroused)
				{
					return 10.5f;
				}
				return 7f;
			}
			float num = ((!aroused) ? p.vaginaDepthNormal : p.vaginaDepthAroused);
			if (!(0f < num))
			{
				num = ((!aroused) ? 8.7f : 11.3f);
			}
			float num2 = ((!aroused) ? 9.2f : 12f);
			if (num > num2)
			{
				num = num2;
			}
			float num3 = ((!aroused) ? 8.2f : 10.9f);
			bool flag = !(num > num3);
			float num4 = num;
			if (!flag)
			{
				num4 = num3;
			}
			int num0 = ((!(num < num3)) ? (p.daysSinceArinArrived - p.lastSexDay) : 0);
			int num1 = num0 + -14;
			float num5 = (float)num1 * 0.0625f;
			if (!(0f > num5))
			{
				if (num5 > 1f)
				{
					num5 = 1f;
				}
			}
			else
			{
				num5 = 0f;
			}
			if (!(0f > num5))
			{
				if (num5 > 1f)
				{
					num5 = 1f;
				}
			}
			else
			{
				num5 = 0f;
			}
			float num6 = num4 - num;
			float num7 = num6 * num5;
			return num7 + num;
		}

		public static void AddSex()
		{
			PlayerData player = Player;
			if (player == null)
			{
				return;
			}
			float num5;
			if (player.sexCount > 0)
			{
				float num = DepthNormal(player);
				float num2 = num + 0.05f;
				float num3 = num2;
				if (num3 > 0f)
				{
					num2 = 0f;
				}
				player.vaginaDepthNormal = num2;
				float num4 = DepthAroused(player);
				num5 = num4 + 0.15f;
				float num6 = num5;
				if (num6 > 0f)
				{
					num5 = 0f;
				}
			}
			else
			{
				player.vaginaDepthNormal = 8.7f;
				num5 = 11.3f;
			}
			player.vaginaDepthAroused = num5;
			int sexCount = player.sexCount + 1;
			player.sexCount = sexCount;
			player.lastSexDay = player.daysSinceArinArrived;
		}

		public static void AddAnalSex()
		{
			PlayerData player = Player;
			if (player != null)
			{
				int analExperience = player.analExperience + 1;
				player.analExperience = analExperience;
			}
		}

		public static void AddNippleMasturbation()
		{
			PlayerData player = Player;
			if (player != null)
			{
				int nippleMasturbationCount = player.nippleMasturbationCount + 1;
				player.nippleMasturbationCount = nippleMasturbationCount;
			}
		}

		public static void AddAnalMasturbation()
		{
			PlayerData player = Player;
			if (player != null)
			{
				int analMasturbationCount = player.analMasturbationCount + 1;
				player.analMasturbationCount = analMasturbationCount;
			}
		}

		public static void AddInsertMasturbation()
		{
			PlayerData player = Player;
			if (player != null)
			{
				int insertMasturbationCount = player.insertMasturbationCount + 1;
				player.insertMasturbationCount = insertMasturbationCount;
			}
		}

		public static bool AllMaxed(PlayerData p)
		{
			if (p != null)
			{
				int num = 0;
				while (true)
				{
					float num2 = BreastGain(num, p.boobsS, p.boobsS, p.nippleMasturbationCount);
					float[] breastMaxGain = BreastMaxGain;
					if (BreastMaxGain != null)
					{
						float num3 = breastMaxGain[num] - 0.001f;
						if (num3 > num2)
						{
							break;
						}
						num++;
						if (num >= 4)
						{
							float num4 = AnalDiameter(p);
							if (num4 < 41.999f)
							{
								break;
							}
							float num5 = VaginaEntrance(p);
							if (num5 < 23.999f)
							{
								break;
							}
							float num6 = VaginaInner(p);
							if (num6 < 30.999f)
							{
								break;
							}
							float num7 = DepthNormal(p);
							if (num7 < 9.198999f)
							{
								break;
							}
							float num8 = DepthAroused(p);
							bool flag = num8 < 11.999f;
							return !flag;
						}
						continue;
					}
					throw new NullReferenceException();
				}
			}
			return false;
		}
	}
}
