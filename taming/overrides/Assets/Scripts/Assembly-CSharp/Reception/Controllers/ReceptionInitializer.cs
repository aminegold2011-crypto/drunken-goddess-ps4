using System;
using LockerMiniGame;
using Reception.Data;
using UnityEngine;

namespace Reception.Controllers
{
	public class ReceptionInitializer : MonoBehaviour
	{
		public DanaController dana;

		public PlayerController player;

		public GuestController guest;

		[Tooltip("Automatically enable blinking on start")]
		public bool enableAutoBlink = true;

		public const float ArinLateAfterMinutes = 10f;

		public const int ArinLateOption = 2;

		public static float MinutesFor(int option)
		{
			return option switch
			{
				2 => 15f, 
				0 => 5f, 
				_ => 10f, 
			};
		}

		public static float JitterSeconds(int option)
		{
			return option switch
			{
				2 => 45f, 
				0 => 15f, 
				_ => 30f, 
			};
		}

		public static float RollMinutes(int option)
		{
			float num;
			float num2;
			switch (option)
			{
			default:
				num = 10f;
				num2 = 30f;
				break;
			case 2:
				num = 15f;
				num2 = 45f;
				break;
			case 0:
				num = 5f;
				num2 = 15f;
				break;
			}
			float num3 = UnityEngine.Random.Range(0f, num2);
			float num4 = num3 / 60f;
			return num4 + num;
		}

		public static int UnlockPlays(int option)
		{
			if (option != 1)
			{
				return (option == 2) ? 10 : 0;
			}
			return 5;
		}

		public static int OptionForSeconds(float totalSeconds)
		{
			float num = totalSeconds / 60f;
			if (7.5f < num)
			{
				return (12.5f < num) ? 2 : 1;
			}
			return 0;
		}

		public static int MasturbateSeconds(float totalSeconds)
		{
			float num = totalSeconds / 60f;
			if (7.5f < num)
			{
				if (12.5f < num)
				{
					return 18;
				}
				return 15;
			}
			return 12;
		}

		public static int WaitSeconds(float totalSeconds)
		{
			float num = totalSeconds / 60f;
			if (7.5f < num)
			{
				if (12.5f < num)
				{
					return 30;
				}
				return 25;
			}
			return 20;
		}

		private void Start()
		{
			LoadAndInitMiniGame();
			InitDana();
			InitPlayer();
		}

		private void LoadAndInitMiniGame()
		{
			if (GameStateManager.Instance == null)
			{
				Debug.LogError("[ReceptionInitializer] GameStateManager not found");
				return;
			}
			float totalMinutes;
			GuestSpawnInfo[] guestInfos;
			int initialObedienceLevel;
			if (DataManager.instance != null)
			{
				PlayerData nowPlayer = DataManager.instance.nowPlayer;
				totalMinutes = RollMinutes(nowPlayer.receptionTimeOption);
				guestInfos = BuildGuestsFromLobby(nowPlayer);
				initialObedienceLevel = nowPlayer.receptionObedienceLevel;
			}
			else
			{
				ReceptionDebugInitializer receptionDebugInitializer = UnityEngine.Object.FindFirstObjectByType<ReceptionDebugInitializer>();
				if (receptionDebugInitializer != null)
				{
					totalMinutes = RollMinutes((int)receptionDebugInitializer.testTimeOption);
					initialObedienceLevel = receptionDebugInitializer.testInitialObedienceLevel;
					guestInfos = receptionDebugInitializer.BuildDebugGuestInfos();
				}
				else
				{
					guestInfos = new GuestSpawnInfo[4];
					for (int i = 0; i < 4; i++)
					{
						guestInfos[i] = new GuestSpawnInfo
						{
							gender = GuestGender.None
						};
					}
					initialObedienceLevel = 1;
					totalMinutes = 15f;
				}
			}
			GuestController guestController = UnityEngine.Object.FindFirstObjectByType<GuestController>();
			if (guestController != null)
			{
				for (int j = 0; j < guestInfos.Length; j++)
				{
					GuestSpawnInfo guestSpawnInfo = guestInfos[j];
					if (guestSpawnInfo.gender != GuestGender.None)
					{
						int num = j + 1;
						guestController.SpawnGuest(num, guestSpawnInfo.gender);
						int num2 = j + 1;
						guestController.SetStep1Face(num2, "1");
					}
				}
			}
			GameStateManager.Instance.InitializeMiniGame(totalMinutes, guestInfos, initialObedienceLevel);
		}

		private GuestSpawnInfo[] BuildGuestsFromLobby(PlayerData p)
		{
			if (p == null)
			{
				throw new NullReferenceException();
			}
			bool aloneDay = LockerFlow.IsAloneDay(p.currentDay);
			bool isCalledToday = ArinLobbyFlow.IsCalledToday;
			GuestSpawnInfo[] array = new GuestSpawnInfo[4];
			for (int i = 0; i < 4; i++)
			{
				bool occupied = p.lobbyCustomerSlots != null && i < p.lobbyCustomerSlots.Length && p.lobbyCustomerSlots[i];
				GuestGender gender;
				if (i != p.lobbyArinSlot)
				{
					if (occupied)
					{
						if (!aloneDay)
						{
							float value = UnityEngine.Random.value;
							bool flag = !(0.5f < value) && !(0.5f - value == 0f);
							gender = (flag ? GuestGender.M : GuestGender.F);
						}
						else
						{
							gender = GuestGender.M;
						}
					}
					else
					{
						gender = GuestGender.None;
					}
				}
				else
				{
					gender = (isCalledToday ? GuestGender.None : GuestGender.F);
				}
				array[i] = new GuestSpawnInfo
				{
					gender = gender
				};
			}
			return array;
		}

		private void InitDana()
		{
			if (dana != null)
			{
				dana.SetPoseClean("Dana_A");
				dana.SetOutfit("1-2");
				dana.SetArm("Work1");
				if (enableAutoBlink)
				{
					dana.EnableAutoBlinking("Close", 3f, 5f, 0.12f, new string[1] { "4" });
				}
			}
		}

		private void InitPlayer()
		{
			if (player != null)
			{
				player.SetPose("Player_stand");
				player.SetBodyIndex(4);
				player.SetArm("Arm1");
				player.SetStandB4OffsetPixels(300f);
			}
		}
	}
}
