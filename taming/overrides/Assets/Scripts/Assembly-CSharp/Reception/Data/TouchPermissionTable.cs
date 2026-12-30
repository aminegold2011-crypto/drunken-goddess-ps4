using Cpp2ILInjected;

namespace Reception.Data
{
	public static class TouchPermissionTable
	{
		public static TouchPermission Get(int tier, TouchCategory cat)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0038: Expected Obj, but got I8
			//IL_0052: Expected Obj, but got I8
			object obj = tier - 1;
			if ((nint)obj <= 5)
			{
				object obj2 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v16 @ r8_v1+45260C+v0 @ rcx_v1*4]");
				object obj3 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v18 @ rcx_v3 (should have been resolved before IL gen)");
			}
			return TouchPermission.Refused;
		}
	}
}
