using System.Collections.Generic;
using Cpp2ILInjected;

namespace Reception.Data
{
	public class MenuDefinition
	{
		public string menuId;

		public List<MenuEntry> entries;

		public MenuDefinition(string menuId)
		{
			List<MenuEntry> list = new List<MenuEntry>();
			entries = list;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			this.menuId = menuId;
		}
	}
}
