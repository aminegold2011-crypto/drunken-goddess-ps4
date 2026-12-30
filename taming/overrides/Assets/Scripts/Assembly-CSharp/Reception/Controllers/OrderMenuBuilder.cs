using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Data;

namespace Reception.Controllers
{
	public static class OrderMenuBuilder
	{
		[Serializable]
		[CompilerGenerated]
		private sealed class _003C_003Ec
		{
			public static readonly _003C_003Ec _003C_003E9;

			public static Predicate<MenuEntry> _003C_003E9__0_0;

			static _003C_003Ec()
			{
				_003C_003Ec obj = new _003C_003Ec();
				_003C_003E9 = obj;
			}

			internal bool _003CBuild_003Eb__0_0(MenuEntry e)
			{
				//IL_0123: Expected I4, but got Obj
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B57]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				if (e != null)
				{
					if (e.id != "order.pussy_masturbation" && e.id != "order.parade_rest" && e.id != "order.uncover_boobs" && e.id != "order.uncover_ass")
					{
						return e.id != "order.uncover_manko";
					}
					return false;
				}
				throw new NullReferenceException();
			}
		}

		public static List<MenuEntry> Build(GameState state)
		{
			//IL_0b3b: Expected Obj, but got I4
			List<MenuEntry> list = new List<MenuEntry>();
			ObedienceTier tier;
			if (state != null)
			{
				tier = state.GetTier();
				if (!state.isAfterOrgasm && !state.vibeMeltdown)
				{
					if (state.isDisturbed)
					{
						if (state.isParadeRest)
						{
							goto IL_0a6e;
						}
						if (state.currentDanaPose == DanaPose.C)
						{
							goto IL_010f;
						}
						if (state.currentDanaPose != DanaPose.C1)
						{
							goto IL_0aac;
						}
					}
					if (!state.isParadeRest)
					{
						goto IL_010f;
					}
					goto IL_0a6e;
				}
				goto IL_0aac;
			}
			goto IL_0aba;
			IL_0aba:
			return list;
			IL_0bfc:
			string commandId;
			AddById(list, commandId);
			goto IL_0aba;
			IL_0452:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B50]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj = state.currentDanaPose - 2;
			if ((nint)obj <= 1 && !state.dildoAttached && !state.vibeAttached && !state.spermOnAss && !state.spermOnAssOnDress && !state.weltsLevel1 && !state.weltsLevel2 && !state.isCoveringAss)
			{
				AddById(list, "order.ass_shake");
			}
			if (state.currentDanaPose == DanaPose.C && !state.isCoveringBoobs && !state.isCoveringManko && !state.isCoveringAss)
			{
				AddById(list, "order.parade_rest");
			}
			AddPoseTransitions(list, state.currentDanaPose, (int)tier, state);
			AddUncoverCommands(list, state.currentDanaPose, state);
			if (state.currentDanaPose == DanaPose.C && state.HasGuestAtCounter())
			{
				Predicate<MenuEntry> match = _003C_003Ec._003C_003E9__0_0;
				if (_003C_003Ec._003C_003E9__0_0 == null)
				{
					match = (_003C_003Ec._003C_003E9__0_0 = (MenuEntry e) =>
					{
						//IL_0123: Expected I4, but got Obj
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B57]");
						if ((nint)0 == 0)
						{
							_ = 1;
						}
						if (e == null)
						{
							throw new NullReferenceException();
						}
						return e.id != "order.pussy_masturbation" && e.id != "order.parade_rest" && e.id != "order.uncover_boobs" && e.id != "order.uncover_ass" && e.id != "order.uncover_manko";
					});
				}
				int num = list.RemoveAll(match);
			}
			goto IL_0aba;
			IL_098a:
			if (state.isInBlowjob)
			{
				AddById(list, "order.fellatio_continue");
				AddById(list, "order.fellatio_stop");
			}
			AddUncoverCommands(list, state.currentDanaPose, state);
			MenuEntry item = new MenuEntry("ongoing.stop", "ongoing.stop", 0);
			if (list != null)
			{
				list.Add(item);
				goto IL_0aba;
			}
			goto IL_0abf;
			IL_0b16:
			string commandId2;
			AddById(list, commandId2);
			goto IL_0452;
			IL_0bcf:
			string commandId3;
			AddById(list, commandId3);
			goto IL_098a;
			IL_0aac:
			commandId = "order.snap_out";
			goto IL_0bfc;
			IL_0a9e:
			commandId = "order.maintain_pose";
			goto IL_0bfc;
			IL_0a6e:
			AddById(list, "order.parade_rest_stop");
			if (state.isDisturbed)
			{
				goto IL_0a9e;
			}
			goto IL_0aba;
			IL_010f:
			if (!state.isInSex)
			{
				bool isMasturbating = state.IsMasturbating;
				if (!isMasturbating && state.isAssShaking == isMasturbating)
				{
					if (state.isDisturbed == isMasturbating || (state.currentDanaPose != DanaPose.C && state.currentDanaPose != DanaPose.C1))
					{
						if ((state.currentDanaPose <= DanaPose.A1 || state.currentDanaPose == DanaPose.B) && !state.isWorkFocused && !state.isCoveringBoobs && !state.isCoveringAss)
						{
							AddById(list, "order.work_focus");
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B51]");
						if ((nint)0 == 0)
						{
							_ = 1;
						}
						if (state.currentDanaPose != DanaPose.A)
						{
							if (state.currentDanaPose != DanaPose.A1)
							{
								if (state.currentDanaPose == DanaPose.C)
								{
									if (OutfitHelper.IsTopExposed(state.currentOutfit) && !state.isCoveringBoobs)
									{
										AddById(list, "order.nipple_masturbation");
									}
									if (!state.isCoveringManko)
									{
										commandId2 = "order.pussy_masturbation";
										goto IL_0b16;
									}
								}
							}
							else
							{
								if (!state.isCoveringBoobs)
								{
									AddById(list, "order.boob_masturbation");
								}
								if (!state.isCoveringAss)
								{
									commandId2 = "order.pussy_masturbation";
									goto IL_0b16;
								}
							}
						}
						else if (!state.isCoveringBoobs)
						{
							commandId2 = "order.boob_masturbation";
							goto IL_0b16;
						}
						goto IL_0452;
					}
					goto IL_0a9e;
				}
				if (!state.IsMasturbating)
				{
					goto IL_098a;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B52]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				string commandId4;
				if (state.currentMasturbation != MasturbationType.BoobPussy)
				{
					if (state.currentMasturbation != MasturbationType.NipplePussy)
					{
						if (state.currentDanaPose == DanaPose.A)
						{
							goto IL_098a;
						}
						if (state.currentDanaPose != DanaPose.A1)
						{
							if (state.currentDanaPose != DanaPose.C)
							{
								goto IL_098a;
							}
							if (state.currentMasturbation == MasturbationType.Nipple)
							{
								if (state.isCoveringManko)
								{
									goto IL_098a;
								}
								commandId3 = "order.pussy_masturbation";
							}
							else
							{
								if (state.currentMasturbation != MasturbationType.Pussy || !OutfitHelper.IsTopExposed(state.currentOutfit) || state.isCoveringBoobs)
								{
									goto IL_098a;
								}
								commandId3 = "order.nipple_masturbation";
							}
						}
						else if (state.currentMasturbation == MasturbationType.Boob)
						{
							if (state.isCoveringAss)
							{
								goto IL_098a;
							}
							commandId3 = "order.pussy_masturbation";
						}
						else
						{
							if (state.currentMasturbation != MasturbationType.Pussy || state.isCoveringBoobs)
							{
								goto IL_098a;
							}
							commandId3 = "order.boob_masturbation";
						}
						goto IL_0bcf;
					}
					commandId4 = "ongoing.stop_nipple";
				}
				else
				{
					commandId4 = "ongoing.stop_boob";
				}
				AddById(list, commandId4);
				commandId3 = "ongoing.stop_pussy";
				goto IL_0bcf;
			}
			if (!state.isInBlowjob)
			{
				goto IL_0aba;
			}
			AddById(list, "order.fellatio_continue");
			commandId = "order.fellatio_stop";
			goto IL_0bfc;
			IL_0abf:
			return (List<MenuEntry>)(object)new NullReferenceException();
		}

		private static void AddAssShakeEntry(List<MenuEntry> entries, DanaPose pose, GameState state)
		{
			//IL_0158: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B50]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj = pose - 2;
			if ((nint)obj <= 1 && !state.dildoAttached && !state.vibeAttached && !state.spermOnAss && !state.spermOnAssOnDress && !state.weltsLevel1 && !state.weltsLevel2 && !state.isCoveringAss)
			{
				AddById(entries, "order.ass_shake");
			}
		}

		private static void AddMasturbationStartEntries(List<MenuEntry> entries, DanaPose pose, GameState state)
		{
			//IL_01a9: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B51]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string commandId;
			if (pose != DanaPose.A)
			{
				bool flag;
				switch (pose)
				{
				case DanaPose.C:
					if (OutfitHelper.IsTopExposed(state.currentOutfit) && !state.isCoveringBoobs)
					{
						AddById(entries, "order.nipple_masturbation");
					}
					flag = !state.isCoveringManko;
					break;
				default:
					return;
				case DanaPose.A1:
					if (!state.isCoveringBoobs)
					{
						AddById(entries, "order.boob_masturbation");
					}
					flag = !state.isCoveringAss;
					break;
				}
				object obj = !flag;
				if (obj != null)
				{
					return;
				}
				commandId = "order.pussy_masturbation";
			}
			else
			{
				if (state.isCoveringBoobs)
				{
					return;
				}
				commandId = "order.boob_masturbation";
			}
			AddById(entries, commandId);
		}

		private static void AddMasturbationContinueEntries(List<MenuEntry> entries, DanaPose pose, GameState state)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B52]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string commandId;
			string commandId2;
			if (state.currentMasturbation != MasturbationType.BoobPussy)
			{
				if (state.currentMasturbation != MasturbationType.NipplePussy)
				{
					switch (pose)
					{
					case DanaPose.C:
						if (state.currentMasturbation == MasturbationType.Nipple)
						{
							if (state.isCoveringManko)
							{
								return;
							}
							commandId = "order.pussy_masturbation";
						}
						else
						{
							if (state.currentMasturbation != MasturbationType.Pussy || !OutfitHelper.IsTopExposed(state.currentOutfit) || state.isCoveringBoobs)
							{
								return;
							}
							commandId = "order.nipple_masturbation";
						}
						break;
					case DanaPose.A1:
						if (state.currentMasturbation == MasturbationType.Boob)
						{
							if (state.isCoveringAss)
							{
								return;
							}
							commandId = "order.pussy_masturbation";
						}
						else
						{
							if (state.currentMasturbation != MasturbationType.Pussy || state.isCoveringBoobs)
							{
								return;
							}
							commandId = "order.boob_masturbation";
						}
						break;
					default:
						return;
					}
					goto IL_0279;
				}
				commandId2 = "ongoing.stop_nipple";
			}
			else
			{
				commandId2 = "ongoing.stop_boob";
			}
			AddById(entries, commandId2);
			commandId = "ongoing.stop_pussy";
			goto IL_0279;
			IL_0279:
			AddById(entries, commandId);
		}

		private static void AddPoseTransitions(List<MenuEntry> entries, DanaPose from, int tier, GameState state)
		{
			//IL_0049: Expected Obj, but got I8
			//IL_0063: Expected Obj, but got I8
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B53]");
			if ((nint)0 == 0)
			{
				_ = 1;
				object obj = "order.A_to_C";
			}
			if (from <= DanaPose.C1)
			{
				object obj2 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v53 @ rdx_v1+47FBE4+from @ rdx (Reception.Data.DanaPose)*4]");
				object obj3 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v55 @ rcx_v3 (should have been resolved before IL gen)");
			}
		}

		private static void AddIfAllowed(List<MenuEntry> entries, string commandId, DanaPose targetPose, int tier)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0038: Expected Obj, but got I8
			//IL_0052: Expected Obj, but got I8
			object obj = tier - 1;
			if ((nint)obj <= 5)
			{
				object obj2 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v16 @ r10_v1+47F69C+v0 @ r9_v1*4]");
				object obj3 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v18 @ r9_v3 (should have been resolved before IL gen)");
			}
		}

		private static void AddById(List<MenuEntry> entries, string commandId)
		{
			CommandDefinition commandDefinition = CommandRegistry.Get(commandId);
			if (commandDefinition != null)
			{
				MenuEntry item = new MenuEntry(commandId, commandDefinition.labelKey, commandDefinition.costSeconds);
				entries.Add(item);
			}
		}

		private static bool IsPoseAllowed(DanaPose pose, int tier)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0038: Expected Obj, but got I8
			//IL_0052: Expected Obj, but got I8
			object obj = tier - 1;
			if ((nint)obj <= 5)
			{
				object obj2 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v16 @ r8_v1+4803A8+v0 @ rdx_v1*4]");
				object obj3 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v18 @ rdx_v3 (should have been resolved before IL gen)");
			}
			return false;
		}

		private static void AddUncoverCommands(List<MenuEntry> entries, DanaPose pose, GameState state)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B55]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state.isCoveringBoobs && (pose <= DanaPose.B || pose == DanaPose.C))
			{
				AddById(entries, "order.uncover_boobs");
			}
			if (state.isCoveringAss && (pose <= DanaPose.A1 || pose == DanaPose.B))
			{
				AddById(entries, "order.uncover_ass");
			}
			if (state.isCoveringManko && pose == DanaPose.C)
			{
				AddById(entries, "order.uncover_manko");
			}
		}
	}
}
