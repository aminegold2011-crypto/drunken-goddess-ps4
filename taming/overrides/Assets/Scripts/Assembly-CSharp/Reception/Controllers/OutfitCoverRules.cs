using System;
using Reception.Data;

namespace Reception.Controllers
{
	public static class OutfitCoverRules
	{
		public static (bool, bool, bool) DetermineCovering(OutfitState outfit, int tier, DanaPose pose)
		{
			bool flag = OutfitHelper.IsTopExposed(outfit);
			bool flag2 = OutfitHelper.IsBotSlightlyExposed(outfit);
			bool flag3 = OutfitHelper.IsBotFullyExposed(outfit);
			bool coveringBoobs = false;
			if (flag)
			{
				coveringBoobs = ShouldCoverTop(tier);
			}
			bool coveringBottom = false;
			if (flag2 && ShouldCoverBotSlight(tier))
			{
				coveringBottom = true;
			}
			else if (flag3 && ShouldCoverBotFull(tier))
			{
				coveringBottom = true;
			}
			bool coveringAss = coveringBottom;
			bool coveringManko = false;
			if (pose == DanaPose.C)
			{
				coveringAss = false;
				coveringManko = coveringBottom;
			}
			return (coveringBoobs, coveringAss, coveringManko);
		}

		private static bool ShouldCoverTop(int tier)
		{
			return tier <= 5;
		}

		private static bool ShouldCoverBotSlight(int tier)
		{
			return tier <= 2;
		}

		private static bool ShouldCoverBotFull(int tier)
		{
			return tier <= 4;
		}
	}
}
