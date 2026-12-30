using System;
using Reception.Data;
using UnityEngine;

namespace Reception.Controllers
{
	public class TurnManager : MonoBehaviour
	{
		[SerializeField]
		private FadeInOut fadeInOut;

		public static TurnManager Instance { get; private set; }

		public int TurnNumber { get; private set; }

		public bool IsEnded { get; private set; }

		public event Action<float> OnTurnEnded;

		public event Action<EndReason> OnGameEnded;

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				UnityEngine.Object.Destroy(gameObject);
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
			if (gameStateManager == null || gameStateManager.State == null)
			{
				Debug.LogError("[TurnManager] GameState not found");
				return;
			}
			GameState state = gameStateManager.State;
			state.timeLeftSeconds -= secondsToConsume;
			TurnNumber++;
			string arg = FormatTime(state.timeLeftSeconds);
			Debug.Log($"[Turn {TurnNumber}] -{secondsToConsume:F0}s passed, 残り時間: {arg}");
			OnTurnEnded?.Invoke(secondsToConsume);
			if (!(0f < state.timeLeftSeconds))
			{
				state.timeLeftSeconds = 0f;
				EndGame(EndReason.TimeUp);
			}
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
			GameState state = ((gameStateManager != null) ? gameStateManager.State : null);
			Debug.Log($"[TurnManager] Game over. Reason: {reason}");
			if (state != null)
			{
				Debug.Log($"  Work Progress: {state.workProgress}%");
				Debug.Log($"  ObdLv: {state.obedienceLevel} (exp {state.obedienceExp})");
				Debug.Log($"  Climax Cnt: {state.orgasmCount}");
				Debug.Log($"  reputation down: {state.reputationDecreased}, female ratio down: {state.femaleRatioDecreased}");
				for (int i = 0; i < state.guests.Length; i++)
				{
					GuestGameState guestGameState = state.guests[i];
					if (guestGameState != null && guestGameState.isOccupied)
					{
						string guestName = GuestController.GetGuestName(guestGameState.slotIndex);
						Debug.Log($"  Guest {guestName} route1: {guestGameState.route1Outcome}");
					}
				}
			}
			OnGameEnded?.Invoke(reason);
			if (DataManager.instance != null && state != null)
			{
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					nowPlayer.receptionObedienceLevel = state.obedienceLevel;
					nowPlayer.receptionObedienceExp = state.obedienceExp;
					nowPlayer.receptionOrgasmCountToday = state.orgasmCount;
					nowPlayer.receptionReputationDecreased = state.reputationDecreased;
					nowPlayer.receptionFemaleRatioDecreased = state.femaleRatioDecreased;
					int num = 0;
					GuestGameState[] guests = state.guests;
					for (int j = 0; j < guests.Length; j++)
					{
						GuestGameState guestGameState2 = guests[j];
						if (guestGameState2 != null && guestGameState2.isOccupied && guestGameState2.route1Outcome == Route1Outcome.Fail)
						{
							num++;
						}
					}
					nowPlayer.receptionRoute1Failed = num > 0;
					int num2 = ((reason == EndReason.RageQuit) ? 2 : 0) + num;
					if (num2 > 0)
					{
						nowPlayer.receptionRageDaysLeft = num2;
					}
					nowPlayer.receptionWorkProgress = state.workProgress;
					float num3 = ((state.totalTimeSeconds > 0f) ? ((state.totalTimeSeconds - state.timeLeftSeconds) / state.totalTimeSeconds) : 1f);
					bool flag;
					if (reason == EndReason.Quit)
					{
						double num4 = Math.Floor(num3 * 100f);
						flag = (double)state.workProgress < num4;
					}
					else
					{
						flag = true;
					}
					nowPlayer.receptionWorkPenaltyPending = state.workProgress < 100 && flag;
					nowPlayer.receptionPlayedToday = true;
					float num5 = state.totalTimeSeconds - state.timeLeftSeconds;
					float num6 = num5 / 60f;
					nowPlayer.arinMassageLate = nowPlayer._shopState == 0 && nowPlayer.receptionTimeOption == 2 && num6 > 10f;
					nowPlayer.receptionPlayCount++;
					DataManager.instance.AutoSave();
				}
			}
			fadeInOut.FadeOutAndLoadScene("Scenes/Lobby");
		}

		public static string FormatTime(float seconds)
		{
			float num = Math.Max(0f, seconds);
			TimeSpan timeSpan = TimeSpan.FromSeconds(Math.Ceiling(num));
			return $"{timeSpan.Minutes}:{timeSpan.Seconds:D2}";
		}
	}
}
