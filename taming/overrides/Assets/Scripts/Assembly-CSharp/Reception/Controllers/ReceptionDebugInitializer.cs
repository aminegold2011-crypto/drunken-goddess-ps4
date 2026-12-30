using Reception.Data;
using UnityEngine;

namespace Reception.Controllers
{
	public class ReceptionDebugInitializer : MonoBehaviour
	{
		public TimeOption testTimeOption = TimeOption.Medium;

		public int testInitialObedienceLevel = 1;

		[Tooltip("Has dildo (turning off blocks dildo commands with a not-owned log)")]
		public bool testHasDildo = true;

		[Tooltip("Has vibrator (turning off blocks vibrator commands with a not-owned log)")]
		public bool testHasVibe;

		[Tooltip("Spawn a random guest")]
		public bool randomGuests = true;

		[Tooltip("Forced guest gender when not random (None = unset)")]
		public GuestGender[] forcedGuests = new GuestGender[4]
		{
			GuestGender.M,
			GuestGender.F,
			GuestGender.M,
			GuestGender.None
		};

		public GuestSpawnInfo[] BuildDebugGuestInfos()
		{
			GuestSpawnInfo[] array = new GuestSpawnInfo[4];
			for (int i = 0; i < 4; i++)
			{
				GuestGender gender;
				if (randomGuests)
				{
					int num = Random.Range(0, 4);
					if (num == 2)
					{
						gender = GuestGender.F;
					}
					else if (num == 3)
					{
						gender = GuestGender.M;
					}
					else
					{
						gender = GuestGender.None;
					}
				}
				else
				{
					gender = ((forcedGuests != null && i < forcedGuests.Length) ? forcedGuests[i] : GuestGender.None);
				}
				array[i] = new GuestSpawnInfo
				{
					gender = gender
				};
			}
			if (randomGuests)
			{
				bool hasGuest = false;
				for (int j = 0; j < array.Length; j++)
				{
					if (array[j].gender != GuestGender.None)
					{
						hasGuest = true;
						break;
					}
				}
				if (!hasGuest)
				{
					int index = Random.Range(0, 4);
					GuestSpawnInfo guestSpawnInfo = array[index];
					float value = Random.value;
					bool flag = 0.5f < value || 0.5f - value == 0f;
					guestSpawnInfo.gender = (flag ? GuestGender.M : GuestGender.F);
				}
			}
			return array;
		}
	}
}
