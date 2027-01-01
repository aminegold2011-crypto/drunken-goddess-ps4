using System.Collections.Generic;

namespace Reception.Data
{
	public class MenuDefinition
	{
		public string menuId;

		public List<MenuEntry> entries;

		// Reconstructed from recovered Assembly-CSharp.dll IL (MenuDefinition::.ctor RVA 0xe05ec).
		// The Cpp2IL decompiler note (unresolved call @1803F2F90) sat where the base Object..ctor
		// call is elided in IL; no other code was lost.
		public MenuDefinition(string menuId)
		{
			entries = new List<MenuEntry>();
			this.menuId = menuId;
		}
	}
}
