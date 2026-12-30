using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Data;
using UnityEngine;

namespace Reception.Controllers
{
	public class TurnManager : MonoBehaviour
	{
		[SerializeField]
		private FadeInOut fadeInOut;

		[CompilerGenerated]
		private Action<float> m_OnTurnEnded;

		[CompilerGenerated]
		private Action<EndReason> m_OnGameEnded;

		public static TurnManager Instance { get; private set; }

		public int TurnNumber { get; private set; }

		public bool IsEnded { get; private set; }

		public event Action<float> OnTurnEnded
		{
			[CompilerGenerated]
			add
			{
				m_OnTurnEnded += value;
			}
			[CompilerGenerated]
			remove
			{
				m_OnTurnEnded -= value;
			}
		}

		public event Action<EndReason> OnGameEnded
		{
			[CompilerGenerated]
			add
			{
				m_OnGameEnded += value;
			}
			[CompilerGenerated]
			remove
			{
				m_OnGameEnded -= value;
			}
		}

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				GameObject obj = gameObject;
				UnityEngine.Object.Destroy(obj);
			}
			else
			{
				Instance = this;
			}
		}

		public void EndTurn(float secondsToConsume)
		{
			if (IsEnded)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				GameState gameState = gameStateManager.State;
				if (gameStateManager.State != null)
				{
					float timeLeftSeconds = gameState.timeLeftSeconds - secondsToConsume;
					gameState.timeLeftSeconds = timeLeftSeconds;
					int num = TurnNumber + 1;
					TurnNumber = num;
					// Reconstructed from the surrounding IL: remaining time is clamped to >= 0, rounded up
					// to whole seconds and formatted as mm:ss for the turn log.
					bool flag = !(0f < gameState.timeLeftSeconds);
					double a = flag ? 0.0 : gameState.timeLeftSeconds;
					int totalSeconds = (int)Math.Ceiling(a);
					int minutes = totalSeconds / 60;
					int secondsPart = totalSeconds % 60;
					string message = $"[Turn {TurnNumber}] -{secondsToConsume:F0}s passed, 残り時間: {minutes}:{secondsPart:D2}";
					Debug.Log(message);
					Action<float> action = this.m_OnTurnEnded;
					if (action != null)
					{
						action(secondsToConsume);
					}
					if (!(0f < gameState.timeLeftSeconds))
					{
						gameState.timeLeftSeconds = 0f;
						EndGame(EndReason.TimeUp);
					}
					return;
				}
			}
			Debug.LogError("[TurnManager] GameState not found");
		}

		public void QuitGame()
		{
			if (!IsEnded)
			{
				EndGame(EndReason.Quit);
			}
		}

		public void RageQuitEnd()
		{
			if (!IsEnded)
			{
				EndGame(EndReason.RageQuit);
			}
		}

		private void EndGame(EndReason reason)
		{
			if (IsEnded)
			{
				return;
			}
			IsEnded = true;
			GameStateManager gameStateManager = GameStateManager.Instance;
			bool flag = GameStateManager.Instance != null && gameStateManager.State != null;
			EndReason endReason = default;
			object arg = endReason;
			string message = $"[TurnManager] Game over. Reason: {arg}";
			Debug.Log(message);
			if (flag)
			{
				object arg2 = default;
				string message2 = $"  Work Progress: {arg2}%";
				Debug.Log(message2);
				object arg3 = default;
				object arg4 = default;
				string message3 = $"  ObdLv: {arg3} (exp {arg4})";
				Debug.Log(message3);
				object arg5 = default;
				string message4 = $"  Climax Cnt: {arg5}";
				Debug.Log(message4);
				object arg6 = default;
				object arg7 = default;
				string message5 = $"  reputation down: {arg6}, female ratio down: {arg7}";
				Debug.Log(message5);
				object obj = 0;
				bool flag2 = false;
				object obj2 = 0;
				bool flag3 = false;
				object obj4 = default;
				while (true)
				{
					bool flag4 = flag3;
					if ((nint)(flag4 ? 1 : 0) >= (nint)0)
					{
						break;
					}
					object obj3 = 0;
					if ((nint)0 != 0)
					{
						if ((nint)0 != 0)
						{
							string guestName = GuestController.GetGuestName(0);
							object arg8 = (Route1Outcome)obj4;
							string message6 = $"  Guest {guestName} route1: {arg8}";
							Debug.Log(message6);
							obj4 = 0;
							obj2 = 0;
						}
					}
					flag2 = (byte)((flag2 ? 1u : 0u) + 1u) != 0;
					flag3 = flag2;
				}
			}
			Action<EndReason> action = this.m_OnGameEnded;
			if (this.m_OnGameEnded != null)
			{
			}
			if (DataManager.instance != null && flag)
			{
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					nowPlayer.receptionObedienceLevel = 0;
					nowPlayer.receptionObedienceExp = 0;
					nowPlayer.receptionOrgasmCountToday = 0;
					nowPlayer.receptionReputationDecreased = false;
					nowPlayer.receptionFemaleRatioDecreased = false;
					object obj5 = 0;
					UnityEngine.Object obj6 = null;
					bool flag5 = false;
					bool flag6 = false;
					bool flag7 = false;
					while (true)
					{
						bool flag8 = flag6;
						if ((nint)(flag8 ? 1 : 0) >= (nint)0)
						{
							break;
						}
						obj6 = null;
						if ((nint)0 != 0)
						{
							if ((nint)0 != 0)
							{
								if ((nint)0 == 2)
								{
									flag5 = (byte)((flag5 ? 1u : 0u) + 1u) != 0;
								}
							}
						}
						flag7 = (byte)((flag7 ? 1u : 0u) + 1u) != 0;
						flag6 = flag7;
					}
					// The vectorised sign-bit expression emitted by Cpp2IL reduces to `flag5`
					// (true iff at least one guest ended with route1 outcome 2).
					nowPlayer.receptionRoute1Failed = flag5;
					bool flag14 = reason == EndReason.RageQuit;
					bool flag15 = true;
					if (!flag14)
					{
						flag15 = false;
					}
					int num = (flag15 ? 1 : 0) + (flag5 ? 1 : 0);
					if (num > 0)
					{
						nowPlayer.receptionRageDaysLeft = num;
					}
					nowPlayer.receptionWorkProgress = 0;
					float num4;
					if ((nint)0 > (nint)0)
					{
						nint num2 = 0;
						object obj9 = num2 - 0;
						float num3 = (float)obj9;
						num4 = num3 / 0f;
					}
					else
					{
						num4 = 1f;
					}
					bool flag16;
					if (reason != EndReason.Quit)
					{
						flag16 = true;
					}
					else
					{
						// HYPOTHESIS: the IL here lost the work-progress operand (emitted as 0);
						// the sign-bit idiom reduces to `Math.Floor(num4 * 100) != 0` for the zeroed operand.
						double num5 = num4 * 100f;
						double num6 = Math.Floor(num5);
						flag16 = num6 != 0.0;
					}
					bool flag19 = (nint)0 >= (nint)100;
					bool receptionWorkPenaltyPending = false;
					if (!flag19)
					{
						receptionWorkPenaltyPending = flag16;
					}
					nowPlayer.receptionWorkPenaltyPending = receptionWorkPenaltyPending;
					nowPlayer.receptionPlayedToday = true;
					nint num8 = 0;
					object obj13 = num8 - 0;
					float num9 = (float)obj13 / 60f;
					bool flag20 = nowPlayer.shopState != 0;
					bool arinMassageLate = false;
					if (!flag20)
					{
						bool flag21 = nowPlayer.receptionTimeOption != 2;
						arinMassageLate = false;
						if (!flag21)
						{
							bool flag22 = num9 < 10f;
							float num10 = num9 - 10f;
							bool flag23 = num10 == 0f;
							bool flag24 = !flag22;
							bool flag25 = !flag23;
							arinMassageLate = flag25 & flag24;
						}
					}
					nowPlayer.arinMassageLate = arinMassageLate;
					int receptionPlayCount = nowPlayer.receptionPlayCount + 1;
					nowPlayer.receptionPlayCount = receptionPlayCount;
					DataManager.instance.AutoSave();
				}
			}
			fadeInOut.FadeOutAndLoadScene("Scenes/Lobby");
		}

		public static string FormatTime(float seconds)
		{
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			bool flag = !(0f < seconds);
			float num = 0f;
			if (!flag)
			{
				num = seconds;
			}
			double num2 = Math.Ceiling(num);
			object arg = default;
			object arg2 = default;
			return $"{arg}:{arg2:D2}";
		}
	}
}
