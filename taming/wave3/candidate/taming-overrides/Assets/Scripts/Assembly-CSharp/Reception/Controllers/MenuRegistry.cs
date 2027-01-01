using System.Collections.Generic;
using Reception.Data;

namespace Reception.Controllers
{
	public static class MenuRegistry
	{
		public const string MAIN = "main";

		public const string OUTFIT = "outfit";

		public const string ORDER = "order";

		public const string TOUCH = "touch";

		public const string ONGOING = "ongoing";

		public static MenuDefinition GetMainMenu()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if (gameStateManager == null)
			{
				return new MenuDefinition("main");
			}
			GameState gameState = gameStateManager.State;
			MenuDefinition menuDefinition = new MenuDefinition("main");
			if (gameState != null)
			{
				if (gameState.fingerInserted && !gameState.isAfterOrgasm && !gameState.vibeMeltdown)
				{
					menuDefinition.entries.Add(new MenuEntry("main.touch", "cmd.touch", 0));
					menuDefinition.entries.Add(new MenuEntry("main.quit", "cmd.quit", 0));
					return menuDefinition;
				}
			}
			bool isAfterOrgasm = gameState != null && gameState.isAfterOrgasm;
			bool isInSex = gameState != null && gameState.isInSex;
			bool isOngoingCommand = gameState != null && gameState.IsOngoingCommand;
			if (!isAfterOrgasm)
			{
				menuDefinition.entries.Add(new MenuEntry("main.outfit", "cmd.outfit", 0));
			}
			menuDefinition.entries.Add(new MenuEntry("main.order", "cmd.order", 0));
			if (isAfterOrgasm)
			{
				menuDefinition.entries.Add(new MenuEntry("main.touch", "cmd.touch", 0));
			}
			if (!isInSex && !isAfterOrgasm)
			{
				CommandDefinition commandDefinition = CommandRegistry.Get("order.player_masturbate");
				int costSeconds;
				if (gameState != null)
				{
					float minutes = gameState.totalTimeSeconds / 60f;
					if (7.5f < minutes)
					{
						costSeconds = ((12.5f < minutes) ? 18 : 15);
					}
					else
					{
						costSeconds = 12;
					}
				}
				else if (commandDefinition != null)
				{
					costSeconds = commandDefinition.costSeconds;
				}
				else
				{
					costSeconds = 18;
				}
				menuDefinition.entries.Add(new MenuEntry("main.masturbate", "cmd.masturbate", costSeconds));
			}
			if (!isOngoingCommand)
			{
				int waitCostSeconds;
				if (gameState != null)
				{
					float minutes = gameState.totalTimeSeconds / 60f;
					if (7.5f < minutes)
					{
						waitCostSeconds = ((12.5f < minutes) ? 30 : 25);
					}
					else
					{
						waitCostSeconds = 20;
					}
				}
				else
				{
					waitCostSeconds = 30;
				}
				menuDefinition.entries.Add(new MenuEntry("main.wait", "cmd.wait", waitCostSeconds));
			}
			menuDefinition.entries.Add(new MenuEntry("main.quit", "cmd.quit", 0));
			return menuDefinition;
		}

		public static MenuDefinition GetOutfitMenu()
		{
			MenuDefinition menuDefinition = new MenuDefinition("outfit");
			menuDefinition.entries.Add(new MenuEntry("outfit.placeholder1", "cmd.placeholder", 15));
			menuDefinition.entries.Add(new MenuEntry("outfit.placeholder2", "cmd.placeholder", 15));
			menuDefinition.entries.Add(new MenuEntry("outfit.cancel", "cmd.cancel", 0));
			return menuDefinition;
		}

		public static MenuDefinition GetOrderMenu()
		{
			MenuDefinition menuDefinition = new MenuDefinition("order");
			menuDefinition.entries.Add(new MenuEntry("order.placeholder1", "cmd.placeholder", 30));
			menuDefinition.entries.Add(new MenuEntry("order.cancel", "cmd.cancel", 0));
			return menuDefinition;
		}

		public static MenuDefinition GetTouchMenu()
		{
			MenuDefinition menuDefinition = new MenuDefinition("touch");
			menuDefinition.entries.Add(new MenuEntry("touch.placeholder1", "cmd.placeholder", 30));
			menuDefinition.entries.Add(new MenuEntry("touch.cancel", "cmd.cancel", 0));
			return menuDefinition;
		}

		public static MenuDefinition GetOngoingMenu()
		{
			MenuDefinition menuDefinition = new MenuDefinition("ongoing");
			menuDefinition.entries.Add(new MenuEntry("ongoing.stop", "ongoing.stop", 0));
			return menuDefinition;
		}
	}
}
