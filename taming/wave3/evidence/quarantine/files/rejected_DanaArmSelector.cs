using System;
using Cpp2ILInjected;
using Reception.Data;
using UnityEngine;

namespace Reception.Controllers
{
	public static class DanaArmSelector
	{
		public static void ApplyArm(DanaController dana, GameState state)
		{
			if (!(dana != null) || state == null)
			{
				return;
			}
			string text = ChooseArmName(state);
			if (!string.IsNullOrEmpty(text))
			{
				DanaPoseState danaPoseState = dana.State;
				if (dana.State != null && danaPoseState.armSlot != null)
				{
					danaPoseState.armSlot.Set(text);
				}
				else
				{
					Debug.LogWarning("[DanaController] No Arms slot for current pose.(single image)");
				}
			}
		}

		public static string ChooseArmName(GameState state)
		{
			if (state != null)
			{
				DanaPose currentDanaPose = state.currentDanaPose;
				(int, int) tuple = OutfitHelper.ToIndices(state.currentOutfit);
				if (!state.isAfterOrgasm)
				{
					if (state.currentDanaPose > DanaPose.C1)
					{
						goto IL_012c;
					}
					object obj = 6442450944L;
					object obj2 = 0 + 6442450944L;
				}
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				if (state.currentDanaPose <= DanaPose.C1)
				{
					object obj3 = 6442450944L;
					object obj4 = 0 + 6442450944L;
				}
				goto IL_012c;
			}
			return (string)(object)new NullReferenceException();
			IL_012c:
			return null;
		}

		private static string GetIdleArmForPose(DanaPose pose, int top, int bot)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
				object obj = "Arm";
			}
			if (pose <= DanaPose.C1)
			{
				object obj2 = 6442450944L;
				object obj3 = 0 + 6442450944L;
			}
			return null;
		}

		private static string ChooseArmForA(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				if (state.currentMasturbation != MasturbationType.Boob)
				{
					object obj = state.isCoveringBoobs & state.isCoveringAss;
					bool flag = obj == null;
					object obj2 = !flag;
					if (obj2 == null)
					{
						if (!state.isCoveringBoobs)
						{
							if (!state.isCoveringAss)
							{
								if (state.isWorkFocused == state.isCoveringBoobs)
								{
									return "Work1";
								}
								if (top != 0)
								{
									float value = UnityEngine.Random.value;
									bool flag2 = !(0.5f > value);
									string result = "Work2";
									if (!flag2)
									{
										result = "Work1";
									}
									return result;
								}
								return "Work2_Gano";
							}
							return "AssCover";
						}
						return "BoobCover";
					}
					return "BoobCover_AssCover";
				}
				return ChooseBoobPlayArmA(top, bot, state);
			}
			return (string)(object)new NullReferenceException();
		}

		private static string ChooseBoobPlayArmA(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				if (!state.isCoveringAss)
				{
					if (top != -1)
					{
						bool flag = top == 0;
						string result = "BoobPlay_Gano";
						if (!flag)
						{
							result = "BoobPlay_dressO";
						}
						return result;
					}
					return "BoobPlay_dressX";
				}
				bool flag2 = top == 0;
				string result2 = "BoobPlay_AssCover_Gano";
				if (!flag2)
				{
					result2 = "BoobPlay_AssCover";
				}
				return result2;
			}
			return (string)(object)new NullReferenceException();
		}

		private static string ChooseArmForA1(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			bool flag = state == null;
			if (!flag)
			{
				int num = (int)state.currentMasturbation - 1;
				if (!flag)
				{
					int num2 = num - 1;
					if (!flag)
					{
						int num3 = num2 - 1;
						if (!flag && num3 == 1)
						{
							if ((nint)0 == 0)
							{
								_ = 1;
							}
							switch (top)
							{
							default:
							{
								bool flag3 = bot != 2;
								string result2 = "BoobPlay_MankoPlay_ueO_sitaX";
								if (!flag3)
								{
									result2 = "BoobPlay_MankoPlay_ueO_sitaO";
								}
								return result2;
							}
							case 0:
							{
								bool flag2 = bot != 2;
								string result = "BoobPlay_MankoPlay_Gano_sitaX";
								if (!flag2)
								{
									result = "BoobPlay_MankoPlay_Gano_sitaO";
								}
								return result;
							}
							case -1:
								return "BoobPlay_MankoPlay_ueX_sitaX";
							}
						}
						object obj4 = state.isCoveringBoobs & state.isCoveringAss;
						bool flag4 = obj4 == null;
						object obj5 = !flag4;
						if (obj5 == null)
						{
							if (!state.isCoveringBoobs)
							{
								if (!state.isCoveringAss)
								{
									if (state.isWorkFocused == state.isCoveringBoobs)
									{
										return "Work1";
									}
									if (top != 0)
									{
										float value = UnityEngine.Random.value;
										bool flag5 = !(0.5f > value);
										string result3 = "Work2";
										if (!flag5)
										{
											result3 = "Work1";
										}
										return result3;
									}
									return "Work2_Gano";
								}
								return "AssCover";
							}
							return "BoobCover";
						}
						return "BoobCover_AssCover";
					}
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					if (!state.isCoveringBoobs)
					{
						if (top != 0)
						{
							object obj6 = top - 1;
							bool flag6 = obj6 == null;
							object obj7 = bot - 2;
							bool flag7 = obj7 == null;
							object obj8 = flag7 & flag6;
							bool flag8 = obj8 == null;
							object obj9 = !flag8;
							string result4 = "MankoPlay_dressO";
							if (obj9 == null)
							{
								result4 = "MankoPlay_ueOX_sitaX";
							}
							return result4;
						}
						bool flag9 = bot != 2;
						string result5 = "MankoPlay_Gano_sitaX";
						if (!flag9)
						{
							result5 = "MankoPlay_Gano_sitaO";
						}
						return result5;
					}
					if (top != -1 && top == 0)
					{
						bool flag10 = bot != 2;
						string result6 = "MankoPlay_BoobCover_Gano_sitaX";
						if (!flag10)
						{
							result6 = "MankoPlay_BoobCover_Gano_sitaO";
						}
						return result6;
					}
					return "MankoPlay_BoobCover_ueX_sitaX";
				}
				return ChooseBoobPlayArmA(top, bot, state);
			}
			return (string)(object)new NullReferenceException();
		}

		private static string ChooseMankoPlayArmA1(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				if (!state.isCoveringBoobs)
				{
					if (top != 0)
					{
						object obj = top - 1;
						bool flag = obj == null;
						object obj2 = bot - 2;
						bool flag2 = obj2 == null;
						object obj3 = flag2 & flag;
						bool flag3 = obj3 == null;
						object obj4 = !flag3;
						string result = "MankoPlay_dressO";
						if (obj4 == null)
						{
							result = "MankoPlay_ueOX_sitaX";
						}
						return result;
					}
					bool flag4 = bot != 2;
					string result2 = "MankoPlay_Gano_sitaX";
					if (!flag4)
					{
						result2 = "MankoPlay_Gano_sitaO";
					}
					return result2;
				}
				if (top != -1 && top == 0)
				{
					bool flag5 = bot != 2;
					string result3 = "MankoPlay_BoobCover_Gano_sitaX";
					if (!flag5)
					{
						result3 = "MankoPlay_BoobCover_Gano_sitaO";
					}
					return result3;
				}
				return "MankoPlay_BoobCover_ueX_sitaX";
			}
			return (string)(object)new NullReferenceException();
		}

		private static string ChooseBoobMankoPlayArmA1(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			switch (top)
			{
			default:
			{
				bool flag2 = bot != 2;
				string result2 = "BoobPlay_MankoPlay_ueO_sitaX";
				if (!flag2)
				{
					result2 = "BoobPlay_MankoPlay_ueO_sitaO";
				}
				return result2;
			}
			case 0:
			{
				bool flag = bot != 2;
				string result = "BoobPlay_MankoPlay_Gano_sitaX";
				if (!flag)
				{
					result = "BoobPlay_MankoPlay_Gano_sitaO";
				}
				return result;
			}
			case -1:
				return "BoobPlay_MankoPlay_ueX_sitaX";
			}
		}

		private static string ChooseArmForB(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				object obj = state.isCoveringBoobs & state.isCoveringAss;
				bool flag = obj == null;
				object obj2 = !flag;
				if (obj2 == null)
				{
					if (!state.isCoveringBoobs)
					{
						if (!state.isCoveringAss)
						{
							if (state.isWorkFocused == state.isCoveringBoobs)
							{
								return "Work1";
							}
							float value = UnityEngine.Random.value;
							bool flag2 = !(0.5f > value);
							string result = "Work2";
							if (!flag2)
							{
								result = "Work1";
							}
							return result;
						}
						return "AssCover";
					}
					return "BoobCover";
				}
				return "BoobCover_AssCover";
			}
			return (string)(object)new NullReferenceException();
		}

		private static string ChooseArmForB1(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				bool isInBlowjob = state.isInBlowjob;
				string result = "Blowjob";
				if (!isInBlowjob)
				{
					result = "Basic";
				}
				return result;
			}
			return (string)(object)new NullReferenceException();
		}

		private static string ChooseArmForB2(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			return "Arm";
		}

		private static string ChooseArmForC(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			bool flag = state == null;
			if (!flag)
			{
				int num = (int)state.currentMasturbation - 2;
				if (!flag)
				{
					int num2 = num - 1;
					if (!flag)
					{
						int num3 = num2 - 1;
						if (!flag && num3 == 1)
						{
							if ((nint)0 == 0)
							{
								_ = 1;
							}
							if (top != -1)
							{
								bool flag2 = bot != 2;
								string result = "NipplePlay_MankoPlay_Gano_sitaX";
								if (!flag2)
								{
									result = "NipplePlay_MankoPlay_Gano_sitaO";
								}
								return result;
							}
							return "NipplePlay_MankoPlay_dressX";
						}
						bool flag3;
						if (top == 0)
						{
							flag3 = true;
						}
						else
						{
							object obj4 = top - -1;
							bool flag4 = obj4 == null;
							flag3 = flag4;
						}
						object obj5 = state.isCoveringBoobs & state.isCoveringManko;
						bool flag5 = obj5 == null;
						object obj6 = !flag5;
						if (obj6 == null)
						{
							if (!state.isCoveringBoobs)
							{
								if (!state.isCoveringManko)
								{
									bool flag6 = state.isParadeRest != state.isCoveringBoobs;
									string result2 = "Parade_rest";
									if (!flag6)
									{
										result2 = "Basic";
									}
									return result2;
								}
								bool flag7 = top != 0;
								string result3 = "MankoCover";
								if (!flag7)
								{
									result3 = "MankoCover_Gano";
								}
								return result3;
							}
							bool flag8 = !flag3;
							string result4 = "BoobCover_ueO";
							if (!flag8)
							{
								result4 = "BoobCover";
							}
							return result4;
						}
						bool flag9 = !flag3;
						string result5 = "BoobCover_MankoCover_ueO";
						if (!flag9)
						{
							result5 = "BoobCover_MankoCover";
						}
						return result5;
					}
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					if (!state.isCoveringAss)
					{
						if (!state.isCoveringManko)
						{
							return "NipplePlay";
						}
						bool flag10 = top == 0;
						string result6 = "NipplePlay_MankoCover_Gano";
						if (!flag10)
						{
							result6 = "NipplePlay_MankoCover";
						}
						return result6;
					}
					return "NipplePlay_AssCover";
				}
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				if (!state.isCoveringBoobs)
				{
					switch (top)
					{
					case 0:
					{
						bool flag12 = bot != 2;
						string result8 = "MankoPlay_Gano_sitaX";
						if (!flag12)
						{
							result8 = "MankoPlay_Gano_sitaO";
						}
						return result8;
					}
					default:
						return "MankoPlay_ueO_sitaX";
					case 1:
					{
						bool flag11 = bot != 2;
						string result7 = "MankoPlay_ueO_sitaX";
						if (!flag11)
						{
							result7 = "MankoPlay_ueO_sitaO";
						}
						return result7;
					}
					}
				}
				if (top != -1 && top == 0)
				{
					bool flag13 = bot != 2;
					string result9 = "MankoPlay_BoobCover_Gano_sitaX";
					if (!flag13)
					{
						result9 = "MankoPlay_BoobCover_Gano_sitaO";
					}
					return result9;
				}
				return "MankoPlay_BoobCover_ueX_sitaX";
			}
			return (string)(object)new NullReferenceException();
		}

		private static string ChooseNipplePlayArmC(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				if (!state.isCoveringAss)
				{
					if (!state.isCoveringManko)
					{
						return "NipplePlay";
					}
					bool flag = top == 0;
					string result = "NipplePlay_MankoCover_Gano";
					if (!flag)
					{
						result = "NipplePlay_MankoCover";
					}
					return result;
				}
				return "NipplePlay_AssCover";
			}
			return (string)(object)new NullReferenceException();
		}

		private static string ChooseMankoPlayArmC(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				if (!state.isCoveringBoobs)
				{
					switch (top)
					{
					case 0:
					{
						bool flag = bot != 2;
						string result = "MankoPlay_Gano_sitaX";
						if (!flag)
						{
							result = "MankoPlay_Gano_sitaO";
						}
						return result;
					}
					case 1:
						if (bot == 2)
						{
							return "MankoPlay_ueO_sitaO";
						}
						break;
					}
					return "MankoPlay_ueO_sitaX";
				}
				if (top != -1 && top == 0)
				{
					bool flag2 = bot != 2;
					string result2 = "MankoPlay_BoobCover_Gano_sitaX";
					if (!flag2)
					{
						result2 = "MankoPlay_BoobCover_Gano_sitaO";
					}
					return result2;
				}
				return "MankoPlay_BoobCover_ueX_sitaX";
			}
			return (string)(object)new NullReferenceException();
		}

		private static string ChooseNippleMankoPlayArmC(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (top != -1)
			{
				bool flag = bot != 2;
				string result = "NipplePlay_MankoPlay_Gano_sitaX";
				if (!flag)
				{
					result = "NipplePlay_MankoPlay_Gano_sitaO";
				}
				return result;
			}
			return "NipplePlay_MankoPlay_dressX";
		}

		private static string ChooseArmForC1(int top, int bot, GameState state)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				if (!state.isCoveringBoobs)
				{
					bool flag = top == 0;
					string result = "Work_Gano";
					if (!flag)
					{
						result = "Work";
					}
					return result;
				}
				return "BoobCover";
			}
			return (string)(object)new NullReferenceException();
		}
	}
}
