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
				GuestSpawnInfo guestSpawnInfo = new GuestSpawnInfo();
				if (!randomGuests)
				{
					guestSpawnInfo.gender = ((i < forcedGuests.Length) ? forcedGuests[i] : GuestGender.None);
				}
				else
				{
					int num = Random.Range(0, 4);
					GuestGender gender;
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
					guestSpawnInfo.gender = gender;
				}
				array[i] = guestSpawnInfo;
			}
			if (randomGuests)
			{
				for (int j = 0; j < array.Length; j++)
				{
					if (array[j].gender != GuestGender.None)
					{
						return array;
					}
				}
				int num2 = Random.Range(0, 4);
				if (num2 < array.Length)
				{
					array[num2].gender = ((Random.value >= 0.5f) ? GuestGender.M : GuestGender.F);
				}
			}
			return array;
		}
	}
}
