using Reception.Data;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers
{
	public static class StrainResolver
	{
		public static bool TryStrain(ReactionThreshold threshold, int currentTier)
		{
			int num = threshold.strainTier - currentTier;
			float num2;
			if (num <= 0)
			{
				num2 = 0.5f;
			}
			else if (num == 1)
			{
				num2 = 0.25f;
			}
			else if (num == 2)
			{
				num2 = 0.1f;
			}
			else
			{
				num2 = 0.05f;
			}
			float value = Random.value;
			bool flag = value < num2;
			Debug.Log(string.Format("[Strain] distance={0}, chance={1:F2}, roll={2:F2}, success={3}", num, num2, value, flag));
			if (flag && ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.MarkStrainSuccess();
			}
			return flag;
		}

		public static float GetSuccessProbability(ReactionThreshold threshold, int currentTier)
		{
			int num = threshold.strainTier - currentTier;
			if (num <= 0)
			{
				return 0.5f;
			}
			if (num == 1)
			{
				return 0.25f;
			}
			if (num == 2)
			{
				return 0.1f;
			}
			return 0.05f;
		}
	}
}
