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
				string version = Application.version;
				string text = "";
				if (!string.IsNullOrEmpty("Demo"))
				{
					text = " Demo";
				}
				return "ver " + version + text;
			}
		}
	}
}
