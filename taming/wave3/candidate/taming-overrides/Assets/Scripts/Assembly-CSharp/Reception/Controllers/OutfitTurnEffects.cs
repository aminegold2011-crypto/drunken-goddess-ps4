using Reception.Data;

namespace Reception.Controllers
{
	public static class OutfitTurnEffects
	{
		public class TurnEffect
		{
			public int arousalPerTurn;

			public float orgasmMultiplier;

			public float suspicionMultiplier;

			public int exposureArousal;

			public int exposureObedience;

			public TurnEffect(int arousal, float orgasmMult, float suspicionMult, int exposureA = 0, int exposureO = 0)
			{
				exposureArousal = exposureA;
				orgasmMultiplier = orgasmMult;
				suspicionMultiplier = suspicionMult;
				arousalPerTurn = arousal;
				exposureObedience = exposureO;
			}
		}

		// UNRESOLVED: the original per-outfit switch jump table was lost by
		// Cpp2IL ("Unmanaged memory load [v43 @ rdx_v1+481130+outfit*4]" +
		// "Indirect jump v45"), so the case values cannot be recovered from
		// the IL-recovered DLL alone. The range guard is preserved; returning
		// null reproduces the only return path present in the recovered IL
		// (callers treat null as "no outfit turn effect").
		public static TurnEffect Get(OutfitState outfit, int tier)
		{
			if (outfit > OutfitState.Off)
			{
				return null;
			}
			return null;
		}

		public static float GetPoseSuspicionMultiplier(OutfitState outfit, DanaPose pose)
		{
			bool isBPose = pose == DanaPose.B || pose == DanaPose.B1 || pose == DanaPose.B2;
			bool isCPose = pose == DanaPose.C || pose == DanaPose.C1;
			if (isBPose)
			{
				return 2f;
			}
			switch (outfit)
			{
			case OutfitState.Top1Bot0:
				if (isCPose)
				{
					return 3f;
				}
				return 1f;
			case OutfitState.Top0Bot2:
				if (isCPose)
				{
					return 3f;
				}
				return 1f;
			case OutfitState.Top0Bot1:
				if (isCPose)
				{
					return 4f;
				}
				return 1f;
			case OutfitState.Top0Bot0:
				if (isCPose)
				{
					return 5f;
				}
				return 1f;
			case OutfitState.Off:
				if (isCPose)
				{
					return 10f;
				}
				return 1f;
			default:
				return 1f;
			}
		}
	}
}
