using System;
using Cpp2ILInjected;
using Reception.Data;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers
{
	public static class StrainResolver
	{
		public static bool TryStrain(ReactionThreshold threshold, int currentTier)
		{
			int distance = threshold.strainTier - currentTier;
			float chance;
			if (distance <= 0)
			{
				chance = 0.5f;
			}
			else
			{
				int num = distance - 1;
				if (num <= 0)
				{
					chance = 0.25f;
				}
				else if (num == 1)
				{
					chance = 0.1f;
				}
				else
				{
					chance = 0.05f;
				}
			}
			float roll = UnityEngine.Random.value;
			bool success = chance > roll;
			string message = string.Format("[Strain] distance={0}, chance={1:F2}, roll={2:F2}, success={3}", distance, chance, roll, success);
			Debug.Log(message);
			if (success && ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.MarkStrainSuccess();
			}
			return success;
		}

		public static float GetSuccessProbability(ReactionThreshold threshold, int currentTier)
		{
			int num = threshold.strainTier - currentTier;
			if (num <= 0)
			{
				return 0.5f;
			}
			int num2 = num - 1;
			if (num2 <= 0)
			{
				return 0.25f;
			}
			if (num2 == 1)
			{
				return 0.1f;
			}
			return 0.05f;
		}
	}
}
