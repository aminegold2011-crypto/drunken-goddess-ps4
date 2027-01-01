using UnityEngine;

namespace WRMY
{
	// Reconstructed from recovered Assembly-CSharp.dll IL (WRMY.GameVersion).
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
				string editionSuffix = string.IsNullOrEmpty(Edition) ? "" : " " + Edition;
				return "ver " + version + editionSuffix;
			}
		}
	}
}
