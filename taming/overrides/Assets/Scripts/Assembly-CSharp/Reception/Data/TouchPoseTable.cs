using Cpp2ILInjected;

namespace Reception.Data
{
	public static class TouchPoseTable
	{
		public static TouchPoseInfo Get(string touchId, DanaPose dana, GameState state = null)
		{
			//IL_005e: Expected Obj, but got I4
			//IL_00d0: Expected Obj, but got I4
			//IL_14c0: Expected I4, but got I8
			//IL_04c1: Expected I4, but got I8
			//IL_03a0: Expected I4, but got I8
			string armAlt = default;
			bool vibration = default;
			bool alternation = default;
			float duration = default;
			if (dana == DanaPose.A || dana == DanaPose.A1)
			{
				TouchPoseInfo touchPoseInfo;
				string armName;
				switch (touchId)
				{
				case "touch.boobs_grab":
				{
					touchPoseInfo = null;
					object obj = 0;
					armName = "Arm1";
					goto IL_1496;
				}
				case "touch.neck_lick":
				{
					touchPoseInfo = null;
					object obj = 0;
					armName = "Arm2";
					goto IL_1496;
				}
				case "touch.dick_back":
					return new TouchPoseInfo("Player_stand", 4, "Arm2-1", armAlt, vibration, alternation, duration);
				case "touch.ass_grab":
					{
						return new TouchPoseInfo("Player_squat", 5, "Arm9", armAlt, vibration, alternation, duration);
					}
					IL_1496:
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
					touchPoseInfo.playerPose = "Player_lean_2";
					touchPoseInfo.bodyIndex = -1;
					touchPoseInfo.armName = armName;
					touchPoseInfo.armNameAlt = null;
					touchPoseInfo.useVibration = false;
					touchPoseInfo.duration = 4f;
					return touchPoseInfo;
				}
			}
			TouchPoseInfo result;
			string text;
			string text3;
			string text4;
			string text2 = default;
			int bodyIdx = default;
			int num = default;
			string arm = default;
			if (dana == DanaPose.B)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
				object obj2 = default;
				if ((nint)obj2 > 919547676)
				{
					if ((long)obj2 > 2388831614L)
					{
						if ((long)obj2 > 2837555683L)
						{
							if ((long)obj2 == 3184893988L)
							{
								if (touchId == "touch.dildo_torment")
								{
									result = new TouchPoseInfo("Player_squat", bodyIdx, arm, armAlt, vibration, alternation, duration);
									arm = "Arm15";
									bodyIdx = 4;
									goto IL_1649;
								}
							}
							else if ((long)obj2 == 4116132144L)
							{
								text = "touch.finger_out";
								goto IL_14de;
							}
						}
						else if ((long)obj2 == 2707271627L)
						{
							if (touchId == "touch.spank")
							{
								result = new TouchPoseInfo("Player_sex", -1, "", armAlt, vibration, alternation, duration);
								text2 = "Arm3";
								num = 3;
								goto IL_1649;
							}
						}
						else if ((long)obj2 == 2837555683L)
						{
							text = "touch.finger_in";
							goto IL_14de;
						}
					}
					else
					{
						if ((nint)obj2 == 1820644445)
						{
							text = "touch.finger_torment";
							goto IL_14de;
						}
						if ((nint)obj2 == 1857776070)
						{
							text3 = "touch.vibe_on";
							goto IL_1508;
						}
						if ((long)obj2 == 2388831614L)
						{
							goto IL_046e;
						}
					}
				}
				else if ((nint)obj2 > 430957990)
				{
					if ((nint)obj2 > 638648131)
					{
						if ((nint)obj2 == 850195808)
						{
							if (touchId == "touch.vibe_torment")
							{
								string pose = default;
								string arm2 = default;
								result = new TouchPoseInfo(pose, 1, arm2, armAlt, vibration, alternation, duration);
								arm = "Arm22";
								bodyIdx = 4;
								goto IL_1649;
							}
						}
						else if ((nint)obj2 == 919547676)
						{
							text4 = "touch.dildo_in";
							goto IL_1547;
						}
					}
					else
					{
						if ((nint)obj2 == 555424296)
						{
							goto IL_0c89;
						}
						if ((nint)obj2 == 638648131 && touchId == "touch.smell_ass")
						{
							result = null;
							arm = "Arm10";
							goto IL_16c9;
						}
					}
				}
				else
				{
					string text5;
					if ((nint)obj2 == 235665911)
					{
						text5 = "touch.vibe_remove";
					}
					else
					{
						if ((nint)obj2 == 409124841)
						{
							text4 = "touch.dildo_out";
							goto IL_1547;
						}
						if ((nint)obj2 != 430957990)
						{
							goto IL_146f;
						}
						text5 = "touch.vibe_attach";
					}
					if (touchId == text5)
					{
						result = null;
						arm = "Arm19";
						goto IL_1532;
					}
				}
				goto IL_146f;
			}
			string text6;
			string text8;
			string text9;
			string text10;
			if (dana == DanaPose.B1)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
				object obj3 = default;
				if ((nint)obj3 > 850195808)
				{
					if ((nint)obj3 <= 1857776070)
					{
						if ((nint)obj3 == 919547676)
						{
							text6 = "touch.dildo_in";
							goto IL_15a1;
						}
						if ((nint)obj3 != 1857776070)
						{
							goto IL_146f;
						}
						text3 = "touch.vibe_on";
						goto IL_1508;
					}
					if ((long)obj3 == 2388831614L)
					{
						goto IL_046e;
					}
					if ((long)obj3 == 2707271627L)
					{
						if (!(touchId == "touch.spank"))
						{
							goto IL_146f;
						}
						result = null;
						text2 = "Arm4";
						num = 2;
					}
					else
					{
						if ((long)obj3 != 3184893988L || !(touchId == "touch.dildo_torment"))
						{
							goto IL_146f;
						}
						result = null;
						arm = "Arm16";
						bodyIdx = 3;
					}
				}
				else
				{
					string text7;
					if ((nint)obj3 > 409124841)
					{
						if ((nint)obj3 != 430957990)
						{
							if ((nint)obj3 == 555424296)
							{
								goto IL_0c89;
							}
							if ((nint)obj3 != 850195808 || !(touchId == "touch.vibe_torment"))
							{
								goto IL_146f;
							}
							result = null;
							arm = "Arm23";
							bodyIdx = 3;
							goto IL_1649;
						}
						text7 = "touch.vibe_attach";
					}
					else
					{
						if ((nint)obj3 != 235665911)
						{
							if ((nint)obj3 != 409124841)
							{
								goto IL_146f;
							}
							text6 = "touch.dildo_out";
							goto IL_15a1;
						}
						text7 = "touch.vibe_remove";
					}
					if (!(touchId == text7))
					{
						goto IL_146f;
					}
					result = null;
					arm = "Arm20";
					bodyIdx = 3;
				}
			}
			else
			{
				if (dana != DanaPose.B2)
				{
					if (dana == DanaPose.C)
					{
						bool flag = state?.isParadeRest ?? false;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
						object obj4 = default;
						if ((nint)obj4 <= 772390245)
						{
							if ((nint)obj4 > 235665911)
							{
								if ((nint)obj4 == 409124841)
								{
									if (!(touchId == "touch.dildo_out"))
									{
										goto IL_146f;
									}
									result = null;
									arm = "Arm29";
									bodyIdx = 4;
								}
								else
								{
									if ((nint)obj4 == 555424296)
									{
										text8 = "touch.vibe_off";
										goto IL_1691;
									}
									if ((nint)obj4 != 772390245 || !(touchId == "touch.face_in_ass"))
									{
										goto IL_146f;
									}
									result = null;
									arm = "Arm27";
									bodyIdx = 0;
								}
							}
							else if ((nint)obj4 == 92499174)
							{
								if (!(touchId == "touch.pussy_caress_c"))
								{
									goto IL_146f;
								}
								result = null;
								text2 = "Arm7";
								num = 0;
							}
							else
							{
								if ((nint)obj4 != 235665911 || !(touchId == "touch.vibe_remove"))
								{
									goto IL_146f;
								}
								result = null;
								arm = "Arm28";
								bodyIdx = 4;
							}
							goto IL_1649;
						}
						if ((long)obj4 > 2388831614L)
						{
							if ((long)obj4 == 3176877415L)
							{
								if (touchId == "touch.nipple_play")
								{
									string pose = "Player_stand";
									string arm2 = "Arm6-2";
									if (!flag)
									{
										pose = "Player_stand";
										arm2 = "Arm6-1";
									}
									goto IL_1678;
								}
							}
							else if ((long)obj4 == 3556328093L)
							{
								if (touchId == "touch.boobs_caress")
								{
									string pose = "Player_stand";
									string arm2 = "Arm5-2";
									if (!flag)
									{
										pose = "Player_stand";
										arm2 = "Arm5-1";
									}
									goto IL_1678;
								}
							}
							else if ((long)obj4 == 4146789223L && touchId == "touch.ass_caress")
							{
								result = null;
								text2 = "Arm1-3";
								goto IL_1683;
							}
						}
						else
						{
							if ((nint)obj4 == 1857776070)
							{
								text8 = "touch.vibe_on";
								goto IL_1691;
							}
							if ((long)obj4 == 2388831614L && touchId == "touch.sex")
							{
								result = null;
								goto IL_1649;
							}
						}
					}
					else if (dana == DanaPose.C1)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
						object obj5 = default;
						if ((nint)obj5 > 919547676)
						{
							if ((long)obj5 > 3184893988L)
							{
								if ((long)obj5 == 3850182086L)
								{
									if (touchId == "touch.pussy_lick")
									{
										result = null;
										goto IL_1649;
									}
								}
								else if ((long)obj5 == 3866710902L && touchId == "touch.finger_tickle")
								{
									result = null;
									arm = "Arm30";
									goto IL_16c9;
								}
							}
							else
							{
								if ((nint)obj5 == 1857776070)
								{
									text3 = "touch.vibe_on";
									goto IL_1508;
								}
								if ((long)obj5 == 3184893988L && touchId == "touch.dildo_torment")
								{
									result = null;
									arm = "Arm32";
									goto IL_16c9;
								}
							}
						}
						else if ((nint)obj5 > 409124841)
						{
							if ((nint)obj5 == 555424296)
							{
								goto IL_0c89;
							}
							if ((nint)obj5 == 919547676)
							{
								text9 = "touch.dildo_in";
								goto IL_16d7;
							}
						}
						else if ((nint)obj5 == 235665911)
						{
							if (touchId == "touch.vibe_remove")
							{
								result = null;
								arm = "Arm33";
								goto IL_16c9;
							}
						}
						else if ((nint)obj5 == 409124841)
						{
							text9 = "touch.dildo_out";
							goto IL_16d7;
						}
					}
					goto IL_146f;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
				object obj6 = default;
				if ((nint)obj6 > 555424296)
				{
					if ((nint)obj6 <= 919547676)
					{
						if ((nint)obj6 == 850195808)
						{
							if (touchId == "touch.vibe_torment")
							{
								result = null;
								arm = "Arm24";
								bodyIdx = 4;
								goto IL_1649;
							}
						}
						else if ((nint)obj6 == 919547676)
						{
							text10 = "touch.dildo_in";
							goto IL_15f5;
						}
						goto IL_146f;
					}
					if ((nint)obj6 == 1857776070)
					{
						text3 = "touch.vibe_on";
						goto IL_1508;
					}
					if ((long)obj6 == 3184893988L)
					{
						if (!(touchId == "touch.dildo_torment"))
						{
							goto IL_146f;
						}
						result = null;
						arm = "Arm18";
						bodyIdx = 4;
					}
					else
					{
						if ((long)obj6 != 3850182086L || !(touchId == "touch.pussy_lick"))
						{
							goto IL_146f;
						}
						result = null;
						arm = "Arm25";
						bodyIdx = 1;
					}
				}
				else
				{
					string text11;
					if ((nint)obj6 > 409124841)
					{
						if ((nint)obj6 != 430957990)
						{
							if ((nint)obj6 == 555424296)
							{
								goto IL_0c89;
							}
							goto IL_146f;
						}
						text11 = "touch.vibe_attach";
					}
					else
					{
						if ((nint)obj6 != 235665911)
						{
							if ((nint)obj6 != 409124841)
							{
								goto IL_146f;
							}
							text10 = "touch.dildo_out";
							goto IL_15f5;
						}
						text11 = "touch.vibe_remove";
					}
					if (!(touchId == text11))
					{
						goto IL_146f;
					}
					result = null;
					arm = "Arm21";
					bodyIdx = 4;
				}
			}
			goto IL_1649;
			IL_15a1:
			if (!(touchId == text6))
			{
				goto IL_146f;
			}
			result = null;
			arm = "Arm14";
			bodyIdx = 3;
			goto IL_1649;
			IL_1678:
			result = null;
			goto IL_1649;
			IL_16bb:
			text2 = "Arm1-2";
			goto IL_1683;
			IL_146f:
			result = null;
			goto IL_1649;
			IL_1691:
			if (!(touchId == text8))
			{
				goto IL_146f;
			}
			result = null;
			goto IL_16bb;
			IL_1508:
			if (!(touchId == text3))
			{
				goto IL_146f;
			}
			result = null;
			goto IL_16bb;
			IL_1649:
			return result;
			IL_1547:
			if (!(touchId == text4))
			{
				goto IL_146f;
			}
			result = null;
			arm = "Arm13";
			goto IL_1532;
			IL_14de:
			if (!(touchId == text))
			{
				goto IL_146f;
			}
			result = new TouchPoseInfo("Player_stand", num, text2, armAlt, vibration, alternation, duration);
			arm = "Arm11";
			bodyIdx = 4;
			goto IL_1649;
			IL_046e:
			if (!(touchId == "touch.sex"))
			{
				goto IL_146f;
			}
			result = new TouchPoseInfo("Player_bobbal_C-1", -1, "", armAlt, vibration, alternation, duration);
			goto IL_1649;
			IL_0c89:
			text3 = "touch.vibe_off";
			goto IL_1508;
			IL_15f5:
			if (!(touchId == text10))
			{
				goto IL_146f;
			}
			result = null;
			arm = "Arm17";
			goto IL_1532;
			IL_1532:
			bodyIdx = 4;
			goto IL_1649;
			IL_16c9:
			bodyIdx = 2;
			goto IL_1649;
			IL_1683:
			num = 4;
			goto IL_1649;
			IL_16d7:
			if (!(touchId == text9))
			{
				goto IL_146f;
			}
			result = null;
			arm = "Arm31";
			goto IL_16c9;
		}
	}
}
