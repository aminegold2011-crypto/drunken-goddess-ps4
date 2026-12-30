using Cpp2ILInjected;
using UnityEngine;

namespace WRMY
{
	public static class GameVersion
	{
		public const string Edition = "Demo";

		public static bool IsDemo => true;

		public static string Number => Application.version;

		public static string Label
		{
			get
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6D04]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				string version = Application.version;
				bool flag = string.IsNullOrEmpty("Demo");
				string text = "";
				if (!flag)
				{
					text = " Demo";
				}
				return "ver " + version + text;
			}
		}
	}
}
