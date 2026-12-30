using Reception.Data;

namespace Reception.Controllers
{
	public static class PoseOutfitMapper
	{
		public static bool BotIsLimited(DanaPose pose)
		{
			//IL_0034: Expected Obj, but got I4
			if (pose == DanaPose.C1)
			{
				return true;
			}
			object obj = pose - 4;
			return obj == null;
		}

		public static OutfitState MapToPoseValid(DanaPose pose, OutfitState current)
		{
			OutfitState result;
			if (pose == DanaPose.C1 || pose == DanaPose.B2)
			{
				if (current == OutfitState.Top1Bot2)
				{
					return OutfitState.Top1Bot1;
				}
				bool flag = current == OutfitState.Top0Bot2;
				result = OutfitState.Top0Bot1;
				if (flag)
				{
					goto IL_0096;
				}
			}
			result = current;
			goto IL_0096;
			IL_0096:
			return result;
		}
	}
}
