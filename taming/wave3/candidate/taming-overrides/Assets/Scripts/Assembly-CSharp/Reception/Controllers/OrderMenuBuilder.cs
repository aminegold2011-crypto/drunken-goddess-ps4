using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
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
				_003C_003E9 = new _003C_003Ec();
			}

			internal bool _003CBuild_003Eb__0_0(MenuEntry e)
			{
				return e.id != "order.pussy_masturbation" && e.id != "order.parade_rest" && e.id != "order.uncover_boobs" && e.id != "order.uncover_ass" && e.id != "order.uncover_manko";
			}
		}

		public static List<MenuEntry> Build(GameState state)
		{
			List<MenuEntry> list = new List<MenuEntry>();
			if (state == null)
			{
				return list;
			}
			ObedienceTier tier = state.GetTier();
			if (state.isAfterOrgasm || state.vibeMeltdown)
			{
				AddById(list, "order.snap_out");
				return list;
			}
			if (state.isParadeRest)
			{
				AddById(list, "order.parade_rest_stop");
				if (state.isDisturbed)
				{
					AddById(list, "order.maintain_pose");
				}
				return list;
			}
			if (state.isDisturbed && state.currentDanaPose != DanaPose.C && state.currentDanaPose != DanaPose.C1)
			{
				AddById(list, "order.snap_out");
				return list;
			}
			if (state.isInSex)
			{
				if (state.isInBlowjob)
				{
					AddById(list, "order.fellatio_continue");
					AddById(list, "order.fellatio_stop");
				}
				return list;
			}
			if (!state.IsMasturbating && !state.isAssShaking)
			{
				if (state.isDisturbed && (state.currentDanaPose == DanaPose.C || state.currentDanaPose == DanaPose.C1))
				{
					AddById(list, "order.maintain_pose");
					return list;
				}
				if ((state.currentDanaPose <= DanaPose.A1 || state.currentDanaPose == DanaPose.B) && !state.isWorkFocused && !state.isCoveringBoobs && !state.isCoveringAss)
				{
					AddById(list, "order.work_focus");
				}
				AddMasturbationStartEntries(list, state.currentDanaPose, state);
				AddAssShakeEntry(list, state.currentDanaPose, state);
				if (state.currentDanaPose == DanaPose.C && !state.isCoveringBoobs && !state.isCoveringManko && !state.isCoveringAss)
				{
					AddById(list, "order.parade_rest");
				}
				AddPoseTransitions(list, state.currentDanaPose, (int)tier, state);
				AddUncoverCommands(list, state.currentDanaPose, state);
				if (state.currentDanaPose == DanaPose.C && state.HasGuestAtCounter())
				{
					if (_003C_003Ec._003C_003E9__0_0 == null)
					{
						_003C_003Ec._003C_003E9__0_0 = _003C_003Ec._003C_003E9._003CBuild_003Eb__0_0;
					}
					list.RemoveAll(_003C_003Ec._003C_003E9__0_0);
				}
				return list;
			}
			if (state.IsMasturbating)
			{
				AddMasturbationContinueEntries(list, state.currentDanaPose, state);
			}
			if (state.isInBlowjob)
			{
				AddById(list, "order.fellatio_continue");
				AddById(list, "order.fellatio_stop");
			}
			AddUncoverCommands(list, state.currentDanaPose, state);
			list.Add(new MenuEntry("ongoing.stop", "ongoing.stop", 0));
			return list;
		}

		private static void AddAssShakeEntry(List<MenuEntry> entries, DanaPose pose, GameState state)
		{
			if ((pose == DanaPose.B || pose == DanaPose.B1) && !state.dildoAttached && !state.vibeAttached && !state.spermOnAss && !state.spermOnAssOnDress && !state.weltsLevel1 && !state.weltsLevel2 && !state.isCoveringAss)
			{
				AddById(entries, "order.ass_shake");
			}
		}

		private static void AddMasturbationStartEntries(List<MenuEntry> entries, DanaPose pose, GameState state)
		{
			switch (pose)
			{
			case DanaPose.A:
				if (!state.isCoveringBoobs)
				{
					AddById(entries, "order.boob_masturbation");
				}
				break;
			case DanaPose.A1:
				if (!state.isCoveringBoobs)
				{
					AddById(entries, "order.boob_masturbation");
				}
				if (!state.isCoveringAss)
				{
					AddById(entries, "order.pussy_masturbation");
				}
				break;
			case DanaPose.C:
				if (OutfitHelper.IsTopExposed(state.currentOutfit) && !state.isCoveringBoobs)
				{
					AddById(entries, "order.nipple_masturbation");
				}
				if (!state.isCoveringManko)
				{
					AddById(entries, "order.pussy_masturbation");
				}
				break;
			}
		}

		private static void AddMasturbationContinueEntries(List<MenuEntry> entries, DanaPose pose, GameState state)
		{
			if (state.currentMasturbation == MasturbationType.BoobPussy)
			{
				AddById(entries, "ongoing.stop_boob");
				AddById(entries, "ongoing.stop_pussy");
				return;
			}
			if (state.currentMasturbation == MasturbationType.NipplePussy)
			{
				AddById(entries, "ongoing.stop_nipple");
				AddById(entries, "ongoing.stop_pussy");
				return;
			}
			string commandId;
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
			AddById(entries, commandId);
		}

		// Reconstruction of the recovered switch method for which Cpp2IL emitted an
		// unresolved indirect jump (native table at image offset 0x47FBE4, indexed by
		// "from"). The per-case bodies were dropped from the recovered IL; the switch
		// arms below are reconstructed from the registered order.X_to_Y command ids
		// and their pose names. Ordering within A follows the literal "order.A_to_C"
		// that survives in the recovered method header. The state-dependent entries
		// (order.B_to_B1_voluntary, order.B1_to_B_voluntary, order.B_decline_blowjob)
		// are NOT recoverable and are intentionally omitted (see report/NOTES).
		private static void AddPoseTransitions(List<MenuEntry> entries, DanaPose from, int tier, GameState state)
		{
			if (from > DanaPose.C1)
			{
				return;
			}
			switch (from)
			{
			case DanaPose.A:
				AddIfAllowed(entries, "order.A_to_C", DanaPose.C, tier);
				AddIfAllowed(entries, "order.A_to_B", DanaPose.B, tier);
				AddIfAllowed(entries, "order.A_to_A1", DanaPose.A1, tier);
				break;
			case DanaPose.A1:
				AddIfAllowed(entries, "order.A1_to_A", DanaPose.A, tier);
				break;
			case DanaPose.B:
				AddIfAllowed(entries, "order.B_to_C", DanaPose.C, tier);
				AddIfAllowed(entries, "order.B_to_A", DanaPose.A, tier);
				AddIfAllowed(entries, "order.B_to_B1", DanaPose.B1, tier);
				AddIfAllowed(entries, "order.B_to_B2", DanaPose.B2, tier);
				break;
			case DanaPose.B1:
				AddIfAllowed(entries, "order.B1_to_B", DanaPose.B, tier);
				break;
			case DanaPose.B2:
				AddIfAllowed(entries, "order.B2_to_B", DanaPose.B, tier);
				break;
			case DanaPose.C:
				AddIfAllowed(entries, "order.C_to_A", DanaPose.A, tier);
				AddIfAllowed(entries, "order.C_to_B", DanaPose.B, tier);
				AddIfAllowed(entries, "order.C_to_C1", DanaPose.C1, tier);
				break;
			case DanaPose.C1:
				AddIfAllowed(entries, "order.C1_to_C", DanaPose.C, tier);
				break;
			}
		}

		// Reconstruction of the recovered switch method with the lost jump table at
		// image offset 0x47F69C (indexed by tier-1, 6 tiers). Hypothesis: inlined
		// copy of IsPoseAllowed followed by AddById when the target pose is allowed.
		private static void AddIfAllowed(List<MenuEntry> entries, string commandId, DanaPose targetPose, int tier)
		{
			if (IsPoseAllowed(targetPose, tier))
			{
				AddById(entries, commandId);
			}
		}

		private static void AddById(List<MenuEntry> entries, string commandId)
		{
			CommandDefinition commandDefinition = CommandRegistry.Get(commandId);
			if (commandDefinition != null)
			{
				entries.Add(new MenuEntry(commandId, commandDefinition.labelKey, commandDefinition.costSeconds));
			}
		}

		// Reconstruction of the recovered switch method with the lost jump table at
		// image offset 0x4803A8 (indexed by tier-1, 6 tiers; default return false is
		// the only return path surviving in the recovered IL). Hypothesis: poses are
		// unlocked cumulatively in DanaPose enum order, one new pose per tier after
		// Tier1 (A + A1). Exact per-tier arms are a documented blocker.
		private static bool IsPoseAllowed(DanaPose pose, int tier)
		{
			switch (tier)
			{
			case 1:
				return pose <= DanaPose.A1;
			case 2:
				return pose <= DanaPose.B;
			case 3:
				return pose <= DanaPose.B1;
			case 4:
				return pose <= DanaPose.B2;
			case 5:
				return pose <= DanaPose.C;
			case 6:
				return pose <= DanaPose.C1;
			default:
				return false;
			}
		}

		private static void AddUncoverCommands(List<MenuEntry> entries, DanaPose pose, GameState state)
		{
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
