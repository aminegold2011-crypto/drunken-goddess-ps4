using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Reception.Data;
using Reception.UI;
using UnityEngine;

// tam23 helper override (agent-55) - full-file reconstruction of Reception/Controllers/GameStateManager.cs
// from the recovered Assembly-CSharp.dll (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9)
// and the Cpp2IL-lifted IL dump (GameStateManager.il, SHA-256 0B6D5430C3968AE637629140C1C8E37E17BA647C92B9C5E879ACE99771F1F2F9).
// RVA map: Awake 0x1070c4 | Start 0x107170 | OnDestroy 0x1071fc | OnTurnEnded 0x107190 (0x1010 bytes)
//   ApplyGuestRoutineTick 0x10806c | ApplyRefusalDDecay 0x108468 | ApplyOutfitStateSuspicion 0x108cbc
//   ApplySuspicionNaturalDecay 0x108ff4 | ApplyAfterOrgasmRecovery 0x1091d8 | ApplyFartAftermath 0x1093e0
//   ApplyWeltsTurnUpdate 0x10977c | ApplyWorkFocusTurnEffect 0x108e4c | GetWorkProgressPerTurn 0x1092dc
//   ApplyWorkFocusArmRefresh 0x109330 | GetBlushLevel 0x1093b8 | ApplyOutfitTurnEffects 0x109460
//   InitializeMiniGame 0x10957c | <InitializeMiniGame>b__27_0 0x204038
// IL-loss points repaired here (each also tagged inline as HYPOTHESIS):
//   - _003CInitializeMiniGame_003Eb__27_0: the lifted IL loads an untyped local address and calls
//     Enum.ToString() (boxed operand lost). The lambda formats one enum per guest; restored as
//     g.gender.ToString() (gender is the first enum member and identifies a guest slot).
//   - OnTurnEnded / ApplyGuestRoutineTick / ApplyRefusalDDecay / ApplyOutfitStateSuspicion /
//     ApplySuspicionNaturalDecay / ApplyFartAftermath: Cpp2IL lifted the float/long loop indices into
//     object/float locals ("Expected F4, but got I4", "Expected I4, but got I8", "Expected Obj, but got I4").
//     Restored as ordinary int loop counters and float arithmetic; control flow matches the lifted IL.
//   - OnTurnEnded TurnEffect log and ApplyOutfitTurnEffects: three il2cpp_value_box operands of the
//     interpolated log were dropped ("Unknown call target operand: il2cpp_value_box"), leaving default
//     object args and a literal "{1}->{2}" arrow. Restored as gain/before/after with the arousal value
//     captured before ChangeArousal (HYPOTHESIS for the before value and the arrow separator; the
//     format string in IL is "[TurnEffect] Outfit exposure arousal +{0} ({1}→{2})").
//   - OnTurnEnded / ApplyWeltsTurnUpdate: the lifted IL captures State into a local before UpdateWelts
//     and compares it to State afterwards (same instance, condition always false). Restored as
//     capturing weltsLevel1/weltsLevel2 before UpdateWelts and comparing to the new values.
//   - OnTurnEnded ApplyFartAftermath inline: the lifted IL marks the boolean return as float 1f/0f
//     ("Expected F4, but got I4" at IL_08f3/IL_0a86); restored as bool returned by ApplyFartAftermath().
//   - OnTurnEnded guest routine inline: restored from the lifted blocks at IL_0bca..IL_0d25 to the same
//     logic as ApplyGuestRoutineTick (immediate Tick when idle, accumulate seconds and tick per 20s
//     while a command/sex/blowjob/masturbation/ass-shake is active).
//   - ApplyWorkFocusTurnEffect: the lifted IL compares workProgress on the same State instance after
//     the store (always equal). Restored as capturing previousProgress before the update and logging
//     only when it increased; log args inferred as delta/before/after (HYPOTHESIS; format string
//     "[WorkFocus] +{0} ({1}→{2})" preserved). The bogus bool comparison "(workRateHalved ? 1 : 0) <
//     (false ? 1 : 0)" (clt on a bool local, always false) is dropped; the clamp to 100 remains.
//     The lifted rate constants 5 (<=12.5 min) / 4 (>12.5 min) / 2 (halved) match GetWorkProgressPerTurn.
//   - InitializeMiniGame: State.obedienceLevel = initialObedienceLevel (parameter load lost, assigned
//     from uninitialized local 44); short-session list loop restored as while (occupied.Count > 2)
//     with Random.Range(0, occupied.Count) (list.Count load lost in the condition and upper bound,
//     literals 2 and 0 preserved); log args restored as State.totalTimeSeconds (Time F0) and
//     State.obedienceLevel (ObdLv) from the dropped il2cpp_value_box operands (HYPOTHESIS).
//   - The compiler-generated closure cache _003C_003Ec (<>9 / <>9__27_0) is retained to preserve
//     member parity with the recovered assembly; its lambda body is the clean expression above.
//   - Cpp2IL null-check / NullReferenceException artifact paths and the non-empty-stack warnings at
//     method ends are omitted.
namespace Reception.Controllers
{
	public class GameStateManager : MonoBehaviour
	{
		[Serializable]
		[CompilerGenerated]
		private sealed class _003C_003Ec
		{
			public static readonly _003C_003Ec _003C_003E9;

			public static Converter<GuestGameState, string> _003C_003E9__27_0;

			static _003C_003Ec()
			{
				_003C_003E9 = new _003C_003Ec();
			}

			internal string _003CInitializeMiniGame_003Eb__27_0(GuestGameState g)
			{
				// HYPOTHESIS: lifted IL boxes a lost enum operand (ldloca object; call Enum::ToString).
				// Restored as the guest's gender enum.
				return g.isOccupied ? g.gender.ToString() : "-";
			}
		}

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

		private void OnTurnEnded(float secondsConsumed)
		{
			if (State != null && State.isAfterOrgasm)
			{
				State.afterOrgasmSeconds += secondsConsumed;
				if (!(State.afterOrgasmSeconds < 60f))
				{
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					CommandExecutor commandExecutor = UnityEngine.Object.FindFirstObjectByType<CommandExecutor>();
					if (danaController != null && commandExecutor != null)
					{
						commandExecutor.RecoverFromAfterOrgasm(State, danaController, "orgasm.recover");
					}
				}
			}
			if (CommandExecutor.Instance != null)
			{
				CommandExecutor.Instance.ApplyVibeTurnEffect(secondsConsumed);
			}
			if (State != null)
			{
				GuestGameState[] guests = State.guests;
				for (int i = 0; i < guests.Length; i++)
				{
					GuestGameState guest = guests[i];
					if (guests[i] != null && guest.isOccupied)
					{
						float suspicion = SuspicionCalc.CalculateOutfitStateSuspicion(State.currentOutfit, State.currentDanaPose);
						if (suspicion > 0f)
						{
							State.RaiseSuspicion(guests[i], suspicion);
						}
					}
				}
			}
			if (State != null && !State.suspicionRaisedThisTurn)
			{
				float decay = secondsConsumed * 0.1f;
				if (decay > 0f)
				{
					GuestGameState[] guests = State.guests;
					for (int i = 0; i < guests.Length; i++)
					{
						GuestGameState guest = guests[i];
						if (guests[i] != null && guest.isOccupied && !guest.isRoute2Active && !guest.isExposed)
						{
							float suspicion = guest.suspicion - decay;
							if (suspicion > 100f)
							{
								suspicion = 100f;
							}
							else if (suspicion < 0f)
							{
								suspicion = 0f;
							}
							guest.suspicion = suspicion;
						}
					}
				}
			}
			if (State != null)
			{
				if (State.refusalDActive)
				{
					if (!State.refusedThisTurn)
					{
						State.refusalDIdleSeconds += secondsConsumed;
						if (!(State.refusalDIdleSeconds < 70f))
						{
							State.refusalDActive = false;
							State.refusalDIdleSeconds = 0f;
							DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
							if (danaController != null)
							{
								danaController.ApplyResolvedExpression();
							}
						}
					}
					else
					{
						State.refusalDIdleSeconds = 0f;
					}
				}
				State.refusedThisTurn = false;
			}
			if (State != null)
			{
				ObedienceTier tier = State.GetTier();
				OutfitTurnEffects.TurnEffect turnEffect = OutfitTurnEffects.Get(State.currentOutfit, (int)tier);
				if (turnEffect != null && turnEffect.arousalPerTurn != 0)
				{
					// HYPOTHESIS: boxed log operands were dropped by Cpp2IL; restored as gain and
					// arousal before/after the ChangeArousal call.
					int arousalBefore = State.arousal;
					State.ChangeArousal(turnEffect.arousalPerTurn);
					Debug.Log($"[TurnEffect] Outfit exposure arousal +{turnEffect.arousalPerTurn} ({arousalBefore}→{State.arousal})");
				}
			}
			ApplyWorkFocusTurnEffect();
			if (State != null && State.isWorkFocused)
			{
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				if (danaController != null)
				{
					DanaArmSelector.ApplyArm(danaController, State);
				}
			}
			if (State != null)
			{
				// HYPOTHESIS: lifted IL compares the State instance with itself after UpdateWelts;
				// restored as capturing the old welts levels before the update.
				bool oldWelts1 = State.weltsLevel1;
				bool oldWelts2 = State.weltsLevel2;
				WeltsCalculator.UpdateWelts(State);
				if (oldWelts1 != State.weltsLevel1 || oldWelts2 != State.weltsLevel2)
				{
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					if (danaController != null && danaController.State != null && danaController.State.attachments != null)
					{
						danaController.State.attachments.Set("Welts1", State.weltsLevel1);
						danaController.State.attachments.Set("Welts2", State.weltsLevel2);
					}
				}
			}
			// The lifted IL inlines the body of ApplyFartAftermath() here (IL_08cc..IL_0a86);
			// restored to the identical private helper call.
			bool fartAftermathApplied = ApplyFartAftermath();
			if (State != null)
			{
				// De-mangled from IL_0a95..IL_0af8: (0.5 - value != 0) & !(0.5 < value) == value < 0.5.
				float roll = UnityEngine.Random.value;
				State.guestServiceMasturbationExprToggle = roll < 0.5f;
			}
			UnityEngine.Object.FindFirstObjectByType<DanaController>()?.ApplyResolvedExpression();
			if (State != null)
			{
				if (State.fartFaceTurnsLeft > 0 && !fartAftermathApplied)
				{
					State.fartFaceTurnsLeft--;
				}
				if (!State.IsOngoingCommand && !State.isInSex && !State.isInBlowjob && !State.IsMasturbating && !State.isAssShaking)
				{
					GuestRoutineController.Instance?.Tick();
				}
				else
				{
					State.guestTurnAccumulatedSeconds += secondsConsumed;
					if (!(State.guestTurnAccumulatedSeconds < 20f))
					{
						State.guestTurnAccumulatedSeconds -= 20f;
						GuestRoutineController.Instance?.Tick();
					}
				}
			}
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
			GuestRoutineController.Instance?.Tick();
		}

		private void ApplyRefusalDDecay(float secondsConsumed)
		{
			if (State == null)
			{
				return;
			}
			if (State.refusalDActive)
			{
				if (!State.refusedThisTurn)
				{
					State.refusalDIdleSeconds += secondsConsumed;
					if (!(State.refusalDIdleSeconds < 70f))
					{
						State.refusalDActive = false;
						State.refusalDIdleSeconds = 0f;
						DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						if (danaController != null)
						{
							danaController.ApplyResolvedExpression();
						}
					}
				}
				else
				{
					State.refusalDIdleSeconds = 0f;
				}
			}
			State.refusedThisTurn = false;
		}

		private void ApplyOutfitStateSuspicion()
		{
			if (State == null)
			{
				return;
			}
			GuestGameState[] guests = State.guests;
			for (int i = 0; i < guests.Length; i++)
			{
				GuestGameState guest = guests[i];
				if (guests[i] != null && guest.isOccupied)
				{
					float suspicion = SuspicionCalc.CalculateOutfitStateSuspicion(State.currentOutfit, State.currentDanaPose);
					if (suspicion > 0f)
					{
						State.RaiseSuspicion(guests[i], suspicion);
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
			if (State.suspicionRaisedThisTurn)
			{
				return;
			}
			float decay = secondsConsumed * 0.1f;
			if (!(decay > 0f))
			{
				return;
			}
			GuestGameState[] guests = State.guests;
			for (int i = 0; i < guests.Length; i++)
			{
				GuestGameState guest = guests[i];
				if (guests[i] != null && guest.isOccupied && !guest.isRoute2Active && !guest.isExposed)
				{
					float suspicion = guest.suspicion - decay;
					if (suspicion > 100f)
					{
						suspicion = 100f;
					}
					else if (suspicion < 0f)
					{
						suspicion = 0f;
					}
					guest.suspicion = suspicion;
				}
			}
		}

		private void ApplyAfterOrgasmRecovery(float secondsConsumed)
		{
			if (State == null || !State.isAfterOrgasm)
			{
				return;
			}
			State.afterOrgasmSeconds += secondsConsumed;
			if (!(State.afterOrgasmSeconds < 60f))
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
			if (State == null || !State.fartAftermathPending)
			{
				return false;
			}
			State.fartAftermathPending = false;
			SystemLog.Log(LangManager.T("anal_clench.fart_aftermath"));
			GuestGameState[] guests = State.guests;
			for (int i = 0; i < guests.Length; i++)
			{
				GuestGameState guest = guests[i];
				if (guest.isOccupied)
				{
					int increase = UnityEngine.Random.Range(3, 16);
					float suspicion = (float)increase + guest.suspicion;
					if (suspicion > 100f)
					{
						suspicion = 100f;
					}
					else if (suspicion < 0f)
					{
						suspicion = 0f;
					}
					guest.suspicion = suspicion;
				}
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
			// HYPOTHESIS: lifted IL compares State with itself after UpdateWelts; restored as
			// capturing the old welts levels before the update.
			bool oldWelts1 = State.weltsLevel1;
			bool oldWelts2 = State.weltsLevel2;
			WeltsCalculator.UpdateWelts(State);
			if (oldWelts1 == State.weltsLevel1 && oldWelts2 == State.weltsLevel2)
			{
				return;
			}
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (danaController != null && danaController.State != null && danaController.State.attachments != null)
			{
				danaController.State.attachments.Set("Welts1", State.weltsLevel1);
				danaController.State.attachments.Set("Welts2", State.weltsLevel2);
			}
		}

		private void ApplyWorkFocusTurnEffect()
		{
			if (State == null)
			{
				return;
			}
			if (!State.isWorkFocused)
			{
				State.workRateHalved = false;
				return;
			}
			if (State.isCoveringBoobs || State.isCoveringAss || State.isCoveringManko)
			{
				State.workRateHalved = false;
				Debug.Log("[WorkFocus] Covering - progress 0 (resumes when uncovered)");
				return;
			}
			if (State.isDisturbed || State.isOrgasming || State.isAfterOrgasm || State.vibeMeltdown)
			{
				State.workRateHalved = false;
				return;
			}
			if (State.suppressWorkProgressThisTurn)
			{
				State.suppressWorkProgressThisTurn = false;
				return;
			}
			float minutes = State.totalTimeSeconds / 60f;
			int workGain = 5;
			if (12.5f < minutes)
			{
				workGain = 4;
			}
			bool sneaky = State.sneakyFapNoticedThisTurn || (State.isLewdActThisTurn && !State.sneakyFapThisTurn);
			bool deviceAttached = State.vibeAttached || State.dildoAttached;
			State.workRateHalved = sneaky || deviceAttached;
			if (State.workRateHalved)
			{
				workGain = 2;
			}
			int previousProgress = State.workProgress;
			int workProgress = previousProgress + workGain;
			if (workProgress > 100)
			{
				workProgress = 100;
			}
			State.workProgress = workProgress;
			// HYPOTHESIS: lifted IL compares workProgress with itself after the store; restored as a
			// previous-vs-new comparison. The boxed log operands were dropped; restored as
			// delta/before/after (format string "[WorkFocus] +{0} ({1}→{2})" preserved).
			if (previousProgress < State.workProgress)
			{
				Debug.Log($"[WorkFocus] +{State.workProgress - previousProgress} ({previousProgress}→{State.workProgress})");
			}
		}

		private int GetWorkProgressPerTurn(float totalSeconds)
		{
			float minutes = totalSeconds / 60f;
			return (12.5f < minutes) ? 4 : 5;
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
			if (orgasm > 30f)
			{
				if (orgasm > 55f)
				{
					return (orgasm > 85f) ? 3 : 2;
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
				// HYPOTHESIS: boxed log operands were dropped by Cpp2IL; restored as gain and
				// arousal before/after the ChangeArousal call.
				int arousalBefore = State.arousal;
				State.ChangeArousal(turnEffect.arousalPerTurn);
				Debug.Log($"[TurnEffect] Outfit exposure arousal +{turnEffect.arousalPerTurn} ({arousalBefore}→{State.arousal})");
			}
		}

		public void InitializeMiniGame(float totalMinutes, GuestSpawnInfo[] guestInfos, int initialObedienceLevel)
		{
			State = new GameState();
			State.totalTimeSeconds = totalMinutes * 60f;
			State.timeLeftSeconds = State.totalTimeSeconds;
			// HYPOTHESIS: parameter load was lost in the lifted IL (assigned from uninitialized local 44).
			State.obedienceLevel = initialObedienceLevel;
			State.obedienceExp = 0;
			State.levelUpThisSession = false;
			State.orgasm = 0f;
			State.orgasmCount = 0;
			State.arousal = 0;
			for (int i = 0; i < 4; i++)
			{
				if (i < guestInfos.Length)
				{
					GuestSpawnInfo guestSpawnInfo = guestInfos[i];
					if (guestInfos[i] != null && guestSpawnInfo.gender != GuestGender.None)
					{
						State.guests[i].gender = guestSpawnInfo.gender;
						State.guests[i].isOccupied = true;
						State.guests[i].route1TriggerTime = UnityEngine.Random.Range(0.25f, 0.75f) * State.totalTimeSeconds;
						State.guests[i].turnsUntilFaceCheck = 0;
						continue;
					}
				}
				State.guests[i].isOccupied = false;
			}
			if (!(7.5f < totalMinutes))
			{
				List<int> occupiedIndices = new List<int>();
				for (int i = 0; i < 4; i++)
				{
					if (State.guests[i].isOccupied)
					{
						occupiedIndices.Add(i);
					}
				}
				// HYPOTHESIS: lifted IL lost the List<int>.Count loads in the loop condition and the
				// Random.Range upper bound (both show as 0); the preserved literals are 2 and 0.
				while (occupiedIndices.Count > 2)
				{
					int index = UnityEngine.Random.Range(0, occupiedIndices.Count);
					State.guests[occupiedIndices[index]].route1TriggerTime = -1f;
					occupiedIndices.RemoveAt(index);
				}
			}
			string[] array = new string[5];
			// HYPOTHESIS: dropped il2cpp_value_box operand restored as State.totalTimeSeconds.
			array[0] = $"[GameState] Initialized. Time: {State.totalTimeSeconds:F0}s, ";
			array[1] = "Guest: ";
			Converter<GuestGameState, string> converter = _003C_003Ec._003C_003E9__27_0;
			if (converter == null)
			{
				converter = (_003C_003Ec._003C_003E9__27_0 = new Converter<GuestGameState, string>(_003C_003Ec._003C_003E9._003CInitializeMiniGame_003Eb__27_0));
			}
			string[] value = Array.ConvertAll(State.guests, converter);
			array[2] = string.Join(",", value);
			array[3] = ", ";
			// HYPOTHESIS: dropped il2cpp_value_box operand restored as State.obedienceLevel.
			array[4] = $"ObdLv: {State.obedienceLevel}";
			Debug.Log(string.Concat(array));
		}
	}
}
