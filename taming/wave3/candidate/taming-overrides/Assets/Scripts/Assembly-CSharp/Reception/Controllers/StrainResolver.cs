using System;
using Reception.Data;
using Reception.Utils;
using UnityEngine;

// tam13 helper override (agent-11). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   StrainResolver::TryStrain (RVA 0x11bd38), GetSuccessProbability (0x11c1f4).
// GetSuccessProbability computes distance = threshold.strainTier - currentTier and
// maps it to 0.5f / 0.25f / 0.1f / 0.05f; the lifted IL keeps the subtraction, the
// subtract-1 intermediate and all four float constants, but lost both predicate
// registers (it reads the same uninitialized flag twice) and renders the last test as
// (distance - 1) == 1. HYPOTHESIS: restored as the monotonic intended tiers:
// distance < 0 -> 0.5f, distance == 0 -> 0.25f, distance == 1 -> 0.1f, else 0.05f.
// TryStrain loads the 64-bit refuseTier/strainTier pair and shifts right by 32 to get
// strainTier (so distance = strainTier - currentTier), inlines the same probability
// tiers, rolls Random.value, succeeds when chance > roll (the lifted flag is
// (chance >= roll) && (chance != roll)), logs
// "[Strain] distance={0}, chance={1:F2}, roll={2:F2}, success={3}" via string.Format
// + Debug.Log, calls ReceptionSfxManager.Instance.MarkStrainSuccess() when successful
// and the instance exists, and returns the success flag. HYPOTHESIS: the four boxed
// log arguments that the lifter dropped are restored as distance, chance, roll and
// success in the format's own order.
namespace Reception.Controllers
{
	public static class StrainResolver
	{
		public static bool TryStrain(ReactionThreshold threshold, int currentTier)
		{
			int num = threshold.strainTier - currentTier;
			float num2 = GetSuccessProbability(threshold, currentTier);
			float value = UnityEngine.Random.value;
			bool flag = num2 > value;
			string text = string.Format("[Strain] distance={0}, chance={1:F2}, roll={2:F2}, success={3}", num, num2, value, flag);
			Debug.Log(text);
			if (flag && ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.MarkStrainSuccess();
			}
			return flag;
		}

		public static float GetSuccessProbability(ReactionThreshold threshold, int currentTier)
		{
			int num = threshold.strainTier - currentTier;
			if (num < 0)
			{
				return 0.5f;
			}
			if (num == 0)
			{
				return 0.25f;
			}
			if (num == 1)
			{
				return 0.1f;
			}
			return 0.05f;
		}
	}
}
