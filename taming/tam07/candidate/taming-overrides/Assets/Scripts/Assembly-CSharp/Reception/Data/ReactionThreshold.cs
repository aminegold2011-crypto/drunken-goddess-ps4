using System;

namespace Reception.Data
{
	[Serializable]
	public struct ReactionThreshold
	{
		public int refuseTier;

		public int strainTier;

		public int okTier;

		public ReactionThreshold(int refuse, int strain, int ok)
		{
			refuseTier = refuse;
			strainTier = strain;
			okTier = ok;
		}

		public Reaction Resolve(int tier)
		{
			if (tier > refuseTier)
			{
				if (tier >= okTier)
				{
					return Reaction.Performed;
				}
				return (tier <= strainTier) ? Reaction.Strained : Reaction.Performed;
			}
			return Reaction.Refused;
		}
	}
}
