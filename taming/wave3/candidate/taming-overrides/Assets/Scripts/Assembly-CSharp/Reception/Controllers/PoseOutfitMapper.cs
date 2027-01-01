using Reception.Data;

namespace Reception.Controllers
{
	// Reconstructed from recovered Assembly-CSharp.dll IL
	// (PoseOutfitMapper::BotIsLimited RVA 0x11a208, MapToPoseValid RVA 0x11a25c).
	public static class PoseOutfitMapper
	{
		public static bool BotIsLimited(DanaPose pose)
		{
			return pose == DanaPose.C1 || pose == DanaPose.B2;
		}

		public static OutfitState MapToPoseValid(DanaPose pose, OutfitState current)
		{
			if (pose == DanaPose.C1 || pose == DanaPose.B2)
			{
				if (current == OutfitState.Top1Bot2)
				{
					return OutfitState.Top1Bot1;
				}
				if (current == OutfitState.Top0Bot2)
				{
					return OutfitState.Top0Bot1;
				}
			}
			return current;
		}
	}
}
