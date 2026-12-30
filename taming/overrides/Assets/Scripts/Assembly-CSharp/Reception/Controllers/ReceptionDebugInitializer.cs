using System;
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
			for (int num = 0; num < array.Length; num++)
			{
				GuestSpawnInfo guestSpawnInfo = new GuestSpawnInfo();
				if (randomGuests)
				{
					int num2 = UnityEngine.Random.Range(0, 4);
					GuestGender gender;
					if (num2 == 2)
					{
						gender = GuestGender.F;
					}
					else if (num2 == 3)
					{
						gender = GuestGender.M;
					}
					else
					{
						gender = GuestGender.None;
					}
					guestSpawnInfo.gender = gender;
				}
				else if (forcedGuests != null && num < forcedGuests.Length)
				{
					guestSpawnInfo.gender = forcedGuests[num];
				}
				array[num] = guestSpawnInfo;
			}
			if (randomGuests)
			{
				for (int i = 0; i < array.Length; i++)
				{
					if (array[i].gender != GuestGender.None)
					{
						return array;
					}
				}
				int num3 = UnityEngine.Random.Range(0, 4);
				if (num3 >= 0 && num3 < array.Length && array[num3] != null)
				{
					array[num3].gender = ((UnityEngine.Random.value >= 0.5f) ? GuestGender.M : GuestGender.F);
				}
			}
			return array;
		}
	}
}
