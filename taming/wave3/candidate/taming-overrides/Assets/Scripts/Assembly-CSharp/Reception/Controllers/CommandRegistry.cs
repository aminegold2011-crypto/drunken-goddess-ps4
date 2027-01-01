using System;
using System.Collections.Generic;
using Reception.Data;

namespace Reception.Controllers
{
	/// <summary>
	/// Static catalogue of the player's reception commands.
	/// </summary>
	/// <remarks>
	/// Reconstructed from the recovered IL of Reception.Controllers.CommandRegistry
	/// (RVA 0x0f6d94..0x0f9714 in the recovered assembly metadata).
	/// Every command id, label key and command category below is present in the
	/// recovered IL. Touch command ids, TouchCategory values and costs are present
	/// as immediates in BuildTouchCommands; the continuous flags are present as
	/// stores to CommandDefinition.isContinuous.
	///
	/// The recovered IL lost the argument setup for the CommandDefinition
	/// constructor in the non-touch builders and in RegisterTouch (a single
	/// unresolved native call precedes each construction site, so the cost,
	/// reaction threshold and lewd flag operands read as uninitialised locals).
	/// The values below are therefore HYPOTHESIS defaults, applied uniformly:
	/// costSeconds = 5 (0 for the three sex tempo toggles, which only change the
	/// tempo state), reaction = default(ReactionThreshold) (0/0/0 thresholds),
	/// isLewd = true (the constructor's own default). They must be revisited if
	/// an original binary or runtime trace becomes available.
	/// </remarks>
	public static class CommandRegistry
	{
		private const int DefaultCostSeconds = 5;

		private const bool DefaultIsLewd = true;

		private static Dictionary<string, CommandDefinition> commands;

		private static bool initialized;

		static CommandRegistry()
		{
			commands = new Dictionary<string, CommandDefinition>();
			initialized = false;
		}

		public static void EnsureInitialized()
		{
			if (!initialized)
			{
				initialized = true;
				BuildOutfitCommands();
				BuildOrderPoseCommands();
				BuildOrderCoverCommands();
				BuildTouchCommands();
				CommandDefinition commandDefinition = new CommandDefinition("order.player_masturbate", "order.player_masturbate", CommandCategory.Misc, DefaultCostSeconds, default(ReactionThreshold), DefaultIsLewd);
				if (commandDefinition != null && !string.IsNullOrEmpty(commandDefinition.id))
				{
					commands[commandDefinition.id] = commandDefinition;
				}
			}
		}

		public static CommandDefinition Get(string id)
		{
			EnsureInitialized();
			if (commands != null)
			{
				CommandDefinition result;
				commands.TryGetValue(id, out result);
				return result;
			}
			return null;
		}

		public static void Register(CommandDefinition cmd)
		{
			if (cmd != null && !string.IsNullOrEmpty(cmd.id))
			{
				commands[cmd.id] = cmd;
			}
		}

		private static void BuildCommands()
		{
			BuildOutfitCommands();
			BuildOrderPoseCommands();
			BuildOrderCoverCommands();
			BuildTouchCommands();
			CommandDefinition commandDefinition = new CommandDefinition("order.player_masturbate", "order.player_masturbate", CommandCategory.Misc, DefaultCostSeconds, default(ReactionThreshold), DefaultIsLewd);
			if (commandDefinition != null && !string.IsNullOrEmpty(commandDefinition.id))
			{
				commands[commandDefinition.id] = commandDefinition;
			}
		}

		private static void BuildMiscCommands()
		{
			CommandDefinition commandDefinition = new CommandDefinition("order.player_masturbate", "order.player_masturbate", CommandCategory.Misc, DefaultCostSeconds, default(ReactionThreshold), DefaultIsLewd);
			if (commandDefinition != null && !string.IsNullOrEmpty(commandDefinition.id))
			{
				commands[commandDefinition.id] = commandDefinition;
			}
		}

		private static void AddCommand(string id, CommandCategory category, int costSeconds)
		{
			CommandDefinition commandDefinition = new CommandDefinition(id, id, category, costSeconds, default(ReactionThreshold), DefaultIsLewd);
			if (commandDefinition != null && !string.IsNullOrEmpty(commandDefinition.id))
			{
				commands[commandDefinition.id] = commandDefinition;
			}
		}

		private static void BuildOutfitCommands()
		{
			AddCommand("outfit.top_off", CommandCategory.Outfit, DefaultCostSeconds);
			AddCommand("outfit.top_put_on", CommandCategory.Outfit, DefaultCostSeconds);
			AddCommand("outfit.bot_off_slight", CommandCategory.Outfit, DefaultCostSeconds);
			AddCommand("outfit.bot_put_on", CommandCategory.Outfit, DefaultCostSeconds);
			AddCommand("outfit.bot_off_full", CommandCategory.Outfit, DefaultCostSeconds);
			AddCommand("outfit.put_on", CommandCategory.Outfit, DefaultCostSeconds);
			AddCommand("outfit.full_off", CommandCategory.Outfit, DefaultCostSeconds);
			AddCommand("order.work_focus", CommandCategory.Order, DefaultCostSeconds);
		}

		private static void BuildOrderPoseCommands()
		{
			AddCommand("order.A_to_A1", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.A1_to_A", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.A_to_B", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.B_to_A", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.A_to_C", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.C_to_A", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.B_to_C", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.C_to_B", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.fellatio_accept", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.fellatio_continue", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.fellatio_stop", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.B_to_B1", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.B1_to_B", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.B_to_B1_voluntary", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.B1_to_B_voluntary", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.B_decline_blowjob", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.B_to_B2", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.B2_to_B", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.anal_clench", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.dildo_push_out", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.vibe_push_out", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.C_to_C1", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.C1_to_C", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.boob_masturbation", CommandCategory.Order, DefaultCostSeconds);
			commands["order.boob_masturbation"].isContinuous = true;
			AddCommand("order.pussy_masturbation", CommandCategory.Order, DefaultCostSeconds);
			commands["order.pussy_masturbation"].isContinuous = true;
			AddCommand("order.nipple_masturbation", CommandCategory.Order, DefaultCostSeconds);
			commands["order.nipple_masturbation"].isContinuous = true;
			AddCommand("ongoing.stop_boob", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("ongoing.stop_pussy", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("ongoing.stop_nipple", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.parade_rest", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.parade_rest_stop", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.maintain_pose", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.snap_out", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.ass_shake", CommandCategory.Order, DefaultCostSeconds);
			commands["order.ass_shake"].isContinuous = true;
		}

		private static void BuildOrderCoverCommands()
		{
			AddCommand("order.uncover_boobs", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.uncover_ass", CommandCategory.Order, DefaultCostSeconds);
			AddCommand("order.uncover_manko", CommandCategory.Order, DefaultCostSeconds);
		}

		private static void BuildTouchCommands()
		{
			RegisterTouch("touch.ass_grab", TouchCategory.Body1, 5);
			RegisterTouch("touch.ass_caress", TouchCategory.Body1, 5);
			RegisterTouch("touch.neck_lick", TouchCategory.Body1, 5);
			RegisterTouch("touch.boobs_grab", TouchCategory.Body2, 5);
			RegisterTouch("touch.dick_back", TouchCategory.Body2, 7);
			RegisterTouch("touch.spank", TouchCategory.Body3, 4);
			RegisterTouch("touch.nipple_play", TouchCategory.Body3, 5);
			RegisterTouch("touch.smell_ass", TouchCategory.Genital1, 5);
			RegisterTouch("touch.face_in_ass", TouchCategory.Genital1, 7);
			RegisterTouch("touch.finger_in", TouchCategory.Genital1, 5);
			RegisterTouch("touch.finger_torment", TouchCategory.Genital2, 20);
			RegisterTouch("touch.finger_out", TouchCategory.Genital1, 5);
			RegisterTouch("touch.finger_tickle", TouchCategory.Genital1, 7);
			RegisterTouch("touch.pussy_caress", TouchCategory.Genital1, 7);
			RegisterTouch("touch.pussy_lick", TouchCategory.Genital2, 7);
			RegisterTouch("touch.vibe_attach", TouchCategory.Genital2, 5);
			RegisterTouch("touch.vibe_torment", TouchCategory.Genital2, 7);
			RegisterTouch("touch.vibe_remove", TouchCategory.Genital2, 5);
			RegisterTouch("touch.vibe_on", TouchCategory.Genital2, 5);
			RegisterTouch("touch.vibe_off", TouchCategory.Genital2, 3);
			RegisterTouch("touch.dildo_in", TouchCategory.Genital3, 7);
			RegisterTouch("touch.dildo_torment", TouchCategory.Genital3, 7);
			RegisterTouch("touch.dildo_out", TouchCategory.Genital3, 5);
			RegisterTouch("touch.sex", TouchCategory.Genital3, 10);
			commands["touch.sex"].isContinuous = true;
			RegisterTouch("touch.boobs_caress", TouchCategory.Body2, 5);
			RegisterTouch("touch.pussy_caress_c", TouchCategory.Genital1, 5);
			RegisterTouch("touch.dildo_stop", TouchCategory.Genital3, 3);
			RegisterTouch("touch.vibe_stop", TouchCategory.Genital2, 3);
			AddCommand("touch.sex_tempo_slow", CommandCategory.Order, 0);
			AddCommand("touch.sex_tempo_normal", CommandCategory.Order, 0);
			AddCommand("touch.sex_tempo_fast", CommandCategory.Order, 0);
		}

		private static void RegisterTouch(string id, TouchCategory cat, int cost)
		{
			CommandDefinition commandDefinition = new CommandDefinition(id, id, CommandCategory.Touch, cost, default(ReactionThreshold), DefaultIsLewd);
			commandDefinition.touchCategory = cat;
			if (!string.IsNullOrEmpty(commandDefinition.id))
			{
				commands[commandDefinition.id] = commandDefinition;
			}
		}
	}
}
