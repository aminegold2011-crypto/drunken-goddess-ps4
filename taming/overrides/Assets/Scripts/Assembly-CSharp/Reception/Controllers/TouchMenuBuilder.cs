using System.Collections.Generic;
using Reception.Data;

namespace Reception.Controllers;

public static class TouchMenuBuilder
{
	// HYPOTHESIS (tam11 reconstruction; unrecoverable IL): the recovered IL for Build() is truncated after the prologue
	// (code size 0x97, four invalid jump targets 0x1804882CF / 0x1804885D5 /
	// 0x18048853B / 0x1804882C5, tail returns the 6442450944 sentinel). The
	// surviving prologue allocates the MenuEntry list and evaluates
	// OutfitHelper.IsBotSlightlyExposed(state.currentOutfit) followed by
	// OutfitHelper.IsBotFullyExposed when the first check is false. The menu
	// composition below is reconstructed from the surviving private helpers
	// (IsTopExposed, AddDildoMenu, AddVibeMenu, AddById), the registered
	// touch.* commands in CommandRegistry.BuildTouchCommands and the GameState
	// fields hasDildo / hasVibe -- it is a reconstruction, not recovered IL.
	public static List<MenuEntry> Build(GameState state)
	{
		List<MenuEntry> entries = new List<MenuEntry>();
		bool botSlightlyExposed = OutfitHelper.IsBotSlightlyExposed(state.currentOutfit);
		bool botExposed = botSlightlyExposed || OutfitHelper.IsBotFullyExposed(state.currentOutfit);
		bool topExposed = IsTopExposed(state);
		AddById(entries, "touch.neck_lick");
		if (topExposed)
		{
			AddById(entries, "touch.boobs_grab");
			AddById(entries, "touch.boobs_caress");
			AddById(entries, "touch.nipple_play");
		}
		if (botExposed)
		{
			AddById(entries, "touch.ass_grab");
			AddById(entries, "touch.ass_caress");
			AddById(entries, "touch.dick_back");
			AddById(entries, "touch.smell_ass");
			AddById(entries, "touch.face_in_ass");
			AddById(entries, "touch.finger_in");
			AddById(entries, "touch.finger_out");
			AddById(entries, "touch.finger_tickle");
			AddById(entries, "touch.finger_torment");
			AddById(entries, "touch.pussy_caress");
			AddById(entries, "touch.pussy_caress_c");
			AddById(entries, "touch.pussy_lick");
			AddById(entries, "touch.spank");
			AddById(entries, "touch.sex");
		}
		if (state.hasDildo)
		{
			AddDildoMenu(entries, state, botExposed);
		}
		if (state.hasVibe)
		{
			AddVibeMenu(entries, state, botExposed);
		}
		return entries;
	}

	private static void AddDildoMenu(List<MenuEntry> entries, GameState state, bool botExposed)
	{
		string commandId;
		if (!state.dildoAttached)
		{
			if (!botExposed)
			{
				return;
			}
			commandId = "touch.dildo_in";
		}
		else
		{
			AddById(entries, "touch.dildo_torment");
			commandId = "touch.dildo_out";
		}
		AddById(entries, commandId);
	}

	private static void AddVibeMenu(List<MenuEntry> entries, GameState state, bool botExposed)
	{
		string commandId;
		if (!state.vibeAttached)
		{
			if (!botExposed)
			{
				return;
			}
			AddById(entries, "touch.vibe_attach");
			commandId = "touch.vibe_torment";
		}
		else
		{
			AddById(entries, state.vibeOn ? "touch.vibe_off" : "touch.vibe_on");
			if (!botExposed)
			{
				return;
			}
			commandId = "touch.vibe_remove";
		}
		AddById(entries, commandId);
	}

	private static void AddById(List<MenuEntry> entries, string commandId)
	{
		CommandDefinition commandDefinition = CommandRegistry.Get(commandId);
		if (commandDefinition != null)
		{
			entries.Add(new MenuEntry(commandId, commandDefinition.labelKey, commandDefinition.costSeconds));
		}
	}

	private static bool IsTopExposed(GameState state)
	{
		return OutfitHelper.IsTopExposed(state.currentOutfit);
	}
}
