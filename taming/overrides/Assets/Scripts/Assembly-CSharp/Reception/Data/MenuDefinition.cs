using System.Collections.Generic;

namespace Reception.Data
{
	public class MenuDefinition
	{
		public string menuId;

		public List<MenuEntry> entries;

		public MenuDefinition(string menuId)
		{
			entries = new List<MenuEntry>();
			this.menuId = menuId;
		}
	}
}
