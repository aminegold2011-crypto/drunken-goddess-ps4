using System;
using System.Collections.Generic;
using UnityEngine;
using Reception.Data;
using Reception.UI;

namespace Reception.Controllers
{
	// tam23 owner override (agent-56). Reconstructed from the recovered Assembly-CSharp
	// (Cpp2IL-lifted IL, ilspycmd -il -t Reception.Controllers.GameStateManager) and the
	// fresh ILSpy 11 decompile. Clean 0-error / 0-active-marker reconstruction; every site
	// where the lifted IL lost an operand or a boxed value is marked HYPOTHESIS below.
	public class GameStateManager : MonoBehaviour
	{
		private const int DisturbedWorkProgress = 2;

		private const float ShortSessionMinutes = 7.5f;

		private const int ShortSessionMaxVisitors = 2;

		public static GameStateManager Instance { get; private set; }

		public GameState State { get; private set; }

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				UnityEngine.Object.Destroy(gameObject);
			}
			else
			{
				Instance = this;
				State = new GameState();
			}
		}

		private void Start()
		{
			if (TurnManager.Instance != null)
			{
				TurnManager.Instance.OnTurnEnded += OnTurnEnded;
			}
		}

		private void OnDestroy()
		{
			if (TurnManager.Instance != null)
			{
				TurnManager.Instance.OnTurnEnded -= OnTurnEnded;
			}
		}

		// The lifted OnTurnEnded body contains inlined copies of the private helpers below
		// (IL2CPP native inlining). The call order was recovered from the lifted control flow:
		// after-orgasm recovery, vibe effect, outfit suspicion, natural decay, refusal D decay,
		// outfit turn effects, work focus, arm refresh, welts update, fart aftermath, random
		// guest expression toggle, resolved expression refresh, fart-face countdown, guest
		// routine tick, auto redress, then the per-turn flag resets.
		private void OnTurnEnded(float secondsConsumed)
		{
			// HYPOTHESIS: the lifted IL reads the secondsConsumed argument through an
			// uninitialized local slot (local 16); the method signature makes it the only
			// time value, matching every inlined helper copy.
			float seconds = secondsConsumed;
			ApplyAfterOrgasmRecovery(seconds);
			if (CommandExecutor.Instance != null)
			{
				CommandExecutor.Instance.ApplyVibeTurnEffect(seconds);
			}
			ApplyOutfitStateSuspicion();
			ApplySuspicionNaturalDecay(seconds);
			ApplyRefusalDDecay(seconds);
			ApplyOutfitTurnEffects();
			ApplyWorkFocusTurnEffect();
			ApplyWorkFocusArmRefresh();
			ApplyWeltsTurnUpdate();
			bool fartHappened = ApplyFartAftermath();
			if (State != null)
			{
				State.guestServiceMasturbationExprToggle = UnityEngine.Random.value < 0.5f;
			}
			DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (dana != null)
			{
				dana.ApplyResolvedExpression();
			}
			if (State != null && State.fartFaceTurnsLeft > 0 && !fartHappened)
			{
				State.fartFaceTurnsLeft--;
			}
			ApplyGuestRoutineTick(seconds);
			if (CommandExecutor.Instance != null)
			{
				CommandExecutor.Instance.ApplyAutoRedressTurn();
			}
			if (State != null)
			{
				State.suspicionRaisedThisTurn = false;
				State.isLewdActThisTurn = false;
				State.boobsCaressAcceptedThisTurn = false;
				State.sneakyFapThisTurn = false;
				State.sneakyFapNoticedThisTurn = false;
			}
		}

		private void ApplyGuestRoutineTick(float secondsConsumed)
		{
			if (State == null)
			{
				return;
			}
			if (State.IsOngoingCommand || State.isInSex || State.isInBlowjob || State.IsMasturbating || State.isAssShaking)
			{
				State.guestTurnAccumulatedSeconds += secondsConsumed;
				if (State.guestTurnAccumulatedSeconds < 20f)
				{
					return;
				}
				State.guestTurnAccumulatedSeconds -= 20f;
			}
			if (GuestRoutineController.Instance != null)
			{
				GuestRoutineController.Instance.Tick();
			}
		}

		private void ApplyRefusalDDecay(float secondsConsumed)
		{
			if (State == null)
			{
				return;
			}
			GameState gameState = State;
			if (gameState.refusalDActive)
			{
				if (!gameState.refusedThisTurn)
				{
					gameState.refusalDIdleSeconds += secondsConsumed;
					if (!(gameState.refusalDIdleSeconds < 70f))
					{
						gameState.refusalDActive = false;
						gameState.refusalDIdleSeconds = 0f;
						DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						if (danaController != null)
						{
							danaController.ApplyResolvedExpression();
						}
					}
				}
				else
				{
					gameState.refusalDIdleSeconds = 0f;
				}
			}
			gameState.refusedThisTurn = false;
		}

		private void ApplyOutfitStateSuspicion()
		{
			if (State == null)
			{
				return;
			}
			GameState gameState = State;
			GuestGameState[] guests = gameState.guests;
			for (int i = 0; i < guests.Length; i++)
			{
				GuestGameState guest = guests[i];
				if (guest != null && guest.isOccupied)
				{
					float suspicion = SuspicionCalc.CalculateOutfitStateSuspicion(gameState.currentOutfit, gameState.currentDanaPose);
					if (suspicion > 0f)
					{
						State.RaiseSuspicion(guest, suspicion);
					}
				}
			}
		}

		private void ApplySuspicionNaturalDecay(float secondsConsumed)
		{
			if (State == null)
			{
				return;
			}
			GameState gameState = State;
			if (gameState.suspicionRaisedThisTurn)
			{
				return;
			}
			float decay = secondsConsumed * 0.1f;
			if (!(decay > 0f))
			{
				return;
			}
			GuestGameState[] guests = gameState.guests;
			for (int i = 0; i < guests.Length; i++)
			{
				GuestGameState guest = guests[i];
				if (guest != null && guest.isOccupied && !guest.isRoute2Active && !guest.isExposed)
				{
					float next = guest.suspicion - decay;
					if (0f > next)
					{
						next = 0f;
					}
					else if (next > 100f)
					{
						next = 100f;
					}
					guest.suspicion = next;
				}
			}
		}

		private void ApplyAfterOrgasmRecovery(float secondsConsumed)
		{
			if (State == null)
			{
				return;
			}
			GameState gameState = State;
			if (!gameState.isAfterOrgasm)
			{
				return;
			}
			gameState.afterOrgasmSeconds += secondsConsumed;
			if (!(gameState.afterOrgasmSeconds < 60f))
			{
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				CommandExecutor commandExecutor = UnityEngine.Object.FindFirstObjectByType<CommandExecutor>();
				if (danaController != null && commandExecutor != null)
				{
					commandExecutor.RecoverFromAfterOrgasm(State, danaController, "orgasm.recover");
				}
			}
		}

		private bool ApplyFartAftermath()
		{
			if (State == null)
			{
				return false;
			}
			GameState gameState = State;
			if (!gameState.fartAftermathPending)
			{
				return false;
			}
			gameState.fartAftermathPending = false;
			string text = LangManager.T("anal_clench.fart_aftermath");
			SystemLog.Log(text);
			if (State == null)
			{
				return false;
			}
			GameState gameState2 = State;
			if (gameState2.guests == null)
			{
				return false;
			}
			GuestGameState[] guests = gameState2.guests;
			for (int i = 0; i < guests.Length; i++)
			{
				GuestGameState guest = guests[i];
				if (guest == null)
				{
					// HYPOTHESIS: the lifted IL branches to a NullReferenceException artifact
					// when a guest slot is null; recovered as an early false return.
					return false;
				}
				if (guest.isOccupied)
				{
					int add = UnityEngine.Random.Range(3, 16);
					float next = (float)add + guest.suspicion;
					if (0f > next)
					{
						next = 0f;
					}
					else if (next > 100f)
					{
						next = 100f;
					}
					guest.suspicion = next;
				}
			}
			if (State == null)
			{
				return false;
			}
			State.ChangeArousal(-40);
			return true;
		}

		private void ApplyWeltsTurnUpdate()
		{
			if (State == null)
			{
				return;
			}
			// HYPOTHESIS: the lifted IL loads the same State reference both before and after
			// UpdateWelts and compares its own mutated fields. The comparison is therefore
			// always equal and returns early; kept literal to the recovered IL.
			GameState gameState = State;
			WeltsCalculator.UpdateWelts(State);
			GameState gameState2 = State;
			if (gameState.weltsLevel1 == gameState2.weltsLevel1 && gameState.weltsLevel2 == gameState2.weltsLevel2)
			{
				return;
			}
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (danaController != null)
			{
				DanaPoseState danaPoseState = danaController.State;
				if (danaController.State != null && danaPoseState.attachments != null)
				{
					danaPoseState.attachments.Set("Welts1", State.weltsLevel1);
					DanaPoseState danaPoseState2 = danaController.State;
					danaPoseState2.attachments.Set("Welts2", State.weltsLevel2);
				}
			}
		}

		private void ApplyWorkFocusTurnEffect()
		{
			if (State == null)
			{
				return;
			}
			GameState gameState = State;
			if (!gameState.isWorkFocused)
			{
				gameState.workRateHalved = false;
				return;
			}
			if (gameState.isCoveringBoobs || gameState.isCoveringAss || gameState.isCoveringManko)
			{
				gameState.workRateHalved = false;
				Debug.Log("[WorkFocus] Covering - progress 0 (resumes when uncovered)");
				return;
			}
			if (gameState.isDisturbed || gameState.isOrgasming || gameState.isAfterOrgasm || gameState.vibeMeltdown)
			{
				gameState.workRateHalved = false;
				return;
			}
			if (gameState.suppressWorkProgressThisTurn)
			{
				gameState.suppressWorkProgressThisTurn = false;
				return;
			}
			float minutes = gameState.totalTimeSeconds / 60f;
			// Matches GetWorkProgressPerTurn: 5 per turn for sessions up to 12.5 minutes,
			// 4 per turn for longer sessions.
			int gain = (!(12.5f < minutes)) ? 5 : 4;
			bool workRateHalved = gameState.sneakyFapNoticedThisTurn
				|| (gameState.isLewdActThisTurn && !gameState.sneakyFapThisTurn)
				|| gameState.vibeAttached
				|| gameState.dildoAttached;
			gameState.workRateHalved = workRateHalved;
			if (gameState.workRateHalved)
			{
				gain = 2;
			}
			GameState gameState2 = State;
			int before = gameState2.workProgress;
			int next = before + gain;
			// HYPOTHESIS: the lifted IL contains a corrupted bool comparison before clamping
			// (bool < 0, always false) and a 0 fallback; recovered as the usual clamp to [0,100].
			if (next > 100)
			{
				next = 100;
			}
			else if (next < 0)
			{
				next = 0;
			}
			gameState2.workProgress = next;
			// HYPOTHESIS: after storing, the lifted IL compares the same State reference
			// (workProgress < workProgress, always false) and three boxed format operands are
			// missing. Recovered as logging the change as gain (before→after).
			if (next != before)
			{
				Debug.Log(string.Format("[WorkFocus] +{0} ({1}→{2})", gain, before, next));
			}
		}

		private int GetWorkProgressPerTurn(float totalSeconds)
		{
			float minutes = totalSeconds / 60f;
			bool longerThanShort = 12.5f < minutes;
			return (longerThanShort ? 0 : 1) + 4;
		}

		private void ApplyWorkFocusArmRefresh()
		{
			if (State == null)
			{
				return;
			}
			if (State.isWorkFocused)
			{
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				if (danaController != null)
				{
					DanaArmSelector.ApplyArm(danaController, State);
				}
			}
		}

		private int GetBlushLevel(float orgasm)
		{
			if (30f < orgasm)
			{
				if (55f < orgasm)
				{
					return (85f < orgasm) ? 3 : 2;
				}
				return 1;
			}
			return 0;
		}

		private void ApplyOutfitTurnEffects()
		{
			if (State == null)
			{
				return;
			}
			ObedienceTier tier = State.GetTier();
			OutfitTurnEffects.TurnEffect turnEffect = OutfitTurnEffects.Get(State.currentOutfit, (int)tier);
			if (turnEffect != null && turnEffect.arousalPerTurn != 0)
			{
				int before = State.arousal;
				State.ChangeArousal(turnEffect.arousalPerTurn);
				// HYPOTHESIS: three boxed format operands were dropped by the lifted IL;
				// recovered as arousalPerTurn (before→after).
				Debug.Log(string.Format("[TurnEffect] Outfit exposure arousal +{0} ({1}→{2})", turnEffect.arousalPerTurn, before, State.arousal));
			}
		}

		public void InitializeMiniGame(float totalMinutes, GuestSpawnInfo[] guestInfos, int initialObedienceLevel)
		{
			State = new GameState();
			State.totalTimeSeconds = totalMinutes * 60f;
			State.timeLeftSeconds = State.totalTimeSeconds;
			// HYPOTHESIS: the lifted IL stores a local that is never assigned before writing
			// obedienceLevel; the only obedience source is the initialObedienceLevel argument.
			State.obedienceLevel = initialObedienceLevel;
			State.obedienceExp = 0;
			State.levelUpThisSession = false;
			State.orgasm = 0f;
			State.orgasmCount = 0;
			State.arousal = 0;
			for (int i = 0; i < 4; i++)
			{
				if (i < guestInfos.Length && guestInfos[i] != null && guestInfos[i].gender != GuestGender.None)
				{
					GuestSpawnInfo spawnInfo = guestInfos[i];
					State.guests[i].gender = spawnInfo.gender;
					State.guests[i].isOccupied = true;
					State.guests[i].route1TriggerTime = UnityEngine.Random.Range(0.25f, 0.75f) * State.totalTimeSeconds;
					State.guests[i].turnsUntilFaceCheck = 0;
				}
				else
				{
					State.guests[i].isOccupied = false;
				}
			}
			if (!(7.5f < totalMinutes))
			{
				List<int> list = new List<int>();
				for (int j = 0; j < 4; j++)
				{
					if (State.guests[j].isOccupied)
					{
						list.Add(j);
					}
				}
				// Short sessions allow at most ShortSessionMaxVisitors (2) routed visitors;
				// extra occupied guests get route1TriggerTime = -1.
				while (list.Count > ShortSessionMaxVisitors)
				{
					// HYPOTHESIS: both Random.Range bounds and the list count load were lost in
					// the lifted IL; recovered as Range(0, list.Count).
					int index = UnityEngine.Random.Range(0, list.Count);
					int guestIndex = list[index];
					State.guests[guestIndex].route1TriggerTime = -1f;
					list.RemoveAt(index);
				}
			}
			string[] parts = new string[5];
			// HYPOTHESIS: the boxed time operand was lost; recovered as totalTimeSeconds.
			parts[0] = string.Format("[GameState] Initialized. Time: {0:F0}s, ", State.totalTimeSeconds);
			parts[1] = "Guest: ";
			// HYPOTHESIS: the gender select was lost inside the lifted converter (uninitialized
			// boxed enum) and its null branch is a NullReferenceException artifact; recovered
			// as g.gender.ToString()/- for both null and unoccupied.
			parts[2] = string.Join(",", Array.ConvertAll(State.guests, (GuestGameState g) => (g != null && g.isOccupied) ? g.gender.ToString() : "-"));
			parts[3] = ", ";
			// HYPOTHESIS: the boxed obedience operand was lost; recovered as State.obedienceLevel.
			parts[4] = string.Format("ObdLv: {0}", State.obedienceLevel);
			Debug.Log(string.Concat(parts));
		}
	}
}
