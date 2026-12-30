using Cpp2ILInjected;

namespace Reception.Data
{
	public static class TouchEffectTable
	{
		public static TouchEffect Get(int tier, TouchCategory cat)
		{
			//IL_0036: Expected Obj, but got I8
			//IL_001f: Expected Obj, but got I8
			while (true)
			{
				object obj = 6442450944L;
				if (cat > TouchCategory.Genital3)
				{
					break;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rdx_v1+4524A4+cat @ rdx (Reception.Data.TouchCategory)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v50 @ rcx_v3 (should have been resolved before IL gen)");
			}
			return null;
		}

		private static int OrgasmSuccess(TouchCategory cat)
		{
			//IL_002a: Expected Obj, but got I8
			//IL_0044: Expected Obj, but got I8
			if (cat <= TouchCategory.Genital3)
			{
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v15 @ rdx_v1+452524+cat @ rcx (Reception.Data.TouchCategory)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v17 @ rcx_v2 (should have been resolved before IL gen)");
			}
			return 0;
		}
	}
}
