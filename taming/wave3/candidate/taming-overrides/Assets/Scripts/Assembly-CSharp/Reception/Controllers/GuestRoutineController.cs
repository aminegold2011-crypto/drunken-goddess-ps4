using System;
using System.Collections;
using System.Collections.Generic;
using Reception.Data;
using Reception.UI;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers;

// tam23 helper agent-46. Reconstructed from the recovered original
// Assembly-CSharp.dll (sha256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9),
// Cpp2IL-lifted IL read from ilspycmd 11.3.0.10298.
// Method RVAs: get_Instance 0x10e3fc, set_Instance 0x10e414, Awake 0x10e430,
// OnDestroy 0x10e518, Tick 0x10e56c, TickGuest 0x10e6a0, TickGuestFace 0x10e85c,
// GetGlanceProbability 0x10ef6c, TickApproaching 0x10f00c, TickAtCounter 0x10f3f0,
// TickAtCounterStep3Check 0x10f854, OnStep3Detected 0x10fac4, TickGuestAction 0x10fb70,
// CloseMyDickChoiceIfShowing 0x11038c, StartMyDick 0x110434, TryShowMyDickChoice 0x110518,
// ShowMyDickChoiceDelayedCoroutine 0x110574, ApplyGuestActionVisuals 0x1105c4,
// ApplyGuestActionEffects 0x110734, TickReturning 0x110e5c,
// TryStartDanaResponseSequence 0x110eb8, DanaResponseSequenceCoroutine 0x111098,
// IsPlayerIdle 0x1110e8.
//
// The original compiler-generated nested state-machine and display classes
// (Enumerator d__20, Enumerator d__25, DisplayClass20_0) are replaced by the
// equivalent ordinary C# iterators and a lambda callback.
//
// Reconstructed sites where the lifted IL is incomplete:
// - HYPOTHESIS: the step-2 variant key is built with string.Format over the 1-{0}
//   IL string and the slot; Cpp2IL dropped the boxed value argument.
// - HYPOTHESIS: the delayed-choice guard on ChoiceUI.Instance offset +58 is
//   ChoiceUI.isActive, and the lost target @180433420 is
//   PlayerActionSequencer.Instance with the IsBusy member at offset +20.
// - HYPOTHESIS: the lost target @18041E210 is DanaVoiceManager.Instance.
// - HYPOTHESIS: the two boxed arguments dropped from the grab_dana and suck_dana
//   string.Format call are the delta and baseAmount values computed above it.
// - HYPOTHESIS: lifted newobj NullReferenceException return paths are restored
//   as ordinary null guards (face tick, step-3 check, action tick, pose routine).
// - HYPOTHESIS: TickGuest dispatch guards were collapsed by Cpp2IL; the switch
//   arms are matched to the route1 status enum order.
// - HYPOTHESIS: the tier switch guards in ApplyGuestActionEffects were collapsed
//   by Cpp2IL; the eight delta/base tables are recovered from the arm constants.
// - The DanaResponseSequenceCoroutine entry guard is kept verbatim as the raw
//   player-null and manager-null conjunction; its asymmetry is in the IL.
// - The gender tail asymmetry in TickGuestFace is kept verbatim: the >=100 path
//   also requires myDickVisitDone false, the Suspecting path does not.
public class GuestRoutineController : MonoBehaviour
{
	private static GuestRoutineController Instance__BackingField;

	public GuestController guestController;

	private bool isMyDickChoiceShowing;

	public static GuestRoutineController Instance
	{
		get
		{
			return Instance__BackingField;
		}
		private set
		{
			Instance__BackingField = value;
		}
	}

	private void Awake()
	{
		if (Instance != null && Instance != this)
		{
			Destroy(gameObject);
			return;
		}
		Instance = this;
		if (guestController == null)
		{
			guestController = FindFirstObjectByType<GuestController>();
		}
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	public void Tick()
	{
		GameStateManager gameStateManager = GameStateManager.Instance;
		if (gameStateManager == null || gameStateManager.State == null || guestController == null)
		{
			return;
		}
		for (int slot = 1; slot <= 4; slot++)
		{
			GuestGameState guest = gameStateManager.State.GetGuest(slot);
			if (guest != null && guest.isOccupied)
			{
				TickGuest(slot, guest, gameStateManager.State);
			}
		}
	}

	private void TickGuest(int slot, GuestGameState guest, GameState state)
	{
		// HYPOTHESIS: Cpp2IL collapsed the route1Status switch branch guards.
		// The arm bodies (TickApproaching, TickAtCounter, Returning increment and
		// CompleteGuestRoute1, plain return, face tick fallback) fix the mapping.
		switch (guest.route1Status)
		{
		case GuestRoute1Status.NotYet:
			if (!guest.route1Used && !guest.isExposed && !(guest.route1TriggerTime < state.timeLeftSeconds))
			{
				guestController.StartGuestRoute1(slot);
				guest.route1StepCounter = 0;
				return;
			}
			TickGuestFace(slot, guest, state);
			return;
		case GuestRoute1Status.Approaching:
			TickApproaching(slot, guest, state);
			return;
		case GuestRoute1Status.AtCounter:
			TickAtCounter(slot, guest, state);
			return;
		case GuestRoute1Status.Returning:
			if (++guest.route1StepCounter >= 1)
			{
				guestController.CompleteGuestRoute1(slot);
			}
			return;
		case GuestRoute1Status.Done:
			return;
		default:
			TickGuestFace(slot, guest, state);
			return;
		}
	}

	private void TickGuestFace(int slot, GuestGameState guest, GameState state)
	{
		if (guest.turnsUntilFaceCheck > 0)
		{
			guest.turnsUntilFaceCheck--;
		}
		if (guest.suspicion < 100f)
		{
			if (guest.suspicion >= 85f)
			{
				if (guest.face1State == GuestFace1State.Idle || guest.face1State == GuestFace1State.Glance || guest.face1State == GuestFace1State.Curious)
				{
					guestController.SetGuestFace1State(slot, GuestFace1State.Suspecting);
				}
			}
			else if (guest.suspicion >= 60f)
			{
				if (guest.face1State == GuestFace1State.Idle || guest.face1State == GuestFace1State.Glance)
				{
					guestController.SetGuestFace1State(slot, GuestFace1State.Curious);
				}
			}
			else if (guest.suspicion >= 35f && guest.face1State == GuestFace1State.Idle)
			{
				guestController.SetGuestFace1State(slot, GuestFace1State.Glance);
			}
		}
		else
		{
			guestController.SetGuestBareta(slot);
			if (guest.gender == GuestGender.M && !guest.myDickVisitDone)
			{
				guestController.StartGuestRoute2(slot);
				guest.route1StepCounter = 0;
			}
			return;
		}
		switch (guest.face1State)
		{
		case GuestFace1State.Idle:
			if (guest.turnsUntilFaceCheck <= 0)
			{
				float glanceProbability = GetGlanceProbability(guest.suspicion);
				if (glanceProbability > UnityEngine.Random.value)
				{
					guestController.SetGuestFace1State(slot, GuestFace1State.Glance);
					guest.turnsUntilFaceCheck = 3;
				}
			}
			break;
		case GuestFace1State.Glance:
			if (!state.isLewdActThisTurn)
			{
				guestController.SetGuestFace1State(slot, GuestFace1State.Idle);
				guest.suspicion = Mathf.Clamp(guest.suspicion - 5f, 0f, 100f);
			}
			else
			{
				guestController.SetGuestFace1State(slot, GuestFace1State.Curious);
				state.RaiseSuspicion(guest, 15f);
			}
			break;
		case GuestFace1State.Curious:
			if (!state.isLewdActThisTurn)
			{
				guestController.SetGuestFace1State(slot, GuestFace1State.Glance);
				guest.suspicion = Mathf.Clamp(guest.suspicion - 5f, 0f, 100f);
			}
			else
			{
				guestController.SetGuestFace1State(slot, GuestFace1State.Suspecting);
				state.RaiseSuspicion(guest, 25f);
			}
			break;
		case GuestFace1State.Suspecting:
			if (guest.suspicion >= 90f)
			{
				if (!state.isLewdActThisTurn)
				{
					break;
				}
				guestController.SetGuestBareta(slot);
			}
			else
			{
				if (!state.isLewdActThisTurn)
				{
					guestController.SetGuestFace1State(slot, GuestFace1State.Curious);
					guest.suspicion = Mathf.Clamp(guest.suspicion - 5f, 0f, 100f);
					break;
				}
			}
			if (guest.gender == GuestGender.M)
			{
				guestController.StartGuestRoute2(slot);
				guest.route1StepCounter = 0;
			}
			break;
		}
	}

	private static float GetGlanceProbability(float suspicion)
	{
		if (suspicion < 20f)
		{
			return 0.1f;
		}
		if (suspicion < 40f)
		{
			return 0.2f;
		}
		if (suspicion < 60f)
		{
			return 0.25f;
		}
		if (suspicion < 80f)
		{
			return 0.33f;
		}
		return 0.5f;
	}

	private void TickApproaching(int slot, GuestGameState guest, GameState state)
	{
		GuestSlotState slotState = guestController.GetSlot(slot);
		if (slotState == null)
		{
			return;
		}
		guest.route1StepCounter++;
		// HYPOTHESIS: the lifted IL lost the boxed value argument of the
		// il2cpp_value_box call that feeds the 1-{0} step-2 variant key; the slot
		// is the only integer in scope for this per-slot variant check.
		string step2Key = string.Format("1-{0}", slot);
		if (slotState.step2Variant != step2Key)
		{
			if (slotState.step2Variant != "2" || guest.route1StepCounter < 1)
			{
				return;
			}
			if (guestController.GetStep3SlotIndex() != 0)
			{
				return;
			}
			if (guestController.GetCounterQueueHead() != slot)
			{
				return;
			}
			bool exposed = OutfitHelper.IsTopExposed(state.currentOutfit) || OutfitHelper.IsBotFullyExposed(state.currentOutfit);
			guest.step3TurnsRemaining = ((guest.gender == GuestGender.M) ? 3 : (2 + (exposed ? 1 : 0)));
			guest.meltdownStep3Turns = 0;
			guestController.EnterGuestStep3(slot, (guest.gender == GuestGender.F) ? "F" : "M");
			guest.route1StepCounter = 0;
			TryStartDanaResponseSequence(state);
			TickAtCounterStep3Check(slot, guest, state);
			if (!state.IsMasturbating && !state.isInSex && !state.isAfterOrgasm && !state.vibeMeltdown && !guest.isRoute2Active)
			{
				DanaController dana = FindFirstObjectByType<DanaController>();
				StartCoroutine(guestController.PlayStep3ArrivalAnimation(dana, slot));
			}
		}
		else if (guest.route1StepCounter >= 1)
		{
			guestController.AdvanceGuestToCounter(slot);
			guest.route1StepCounter = 0;
		}
	}

	private void TickAtCounter(int slot, GuestGameState guest, GameState state)
	{
		if (state.currentDanaPose != DanaPose.C && state.currentDanaPose != DanaPose.C1 && !guest.pendingReturnAfterMyDick)
		{
			TryStartDanaResponseSequence(state);
		}
		if ((!guest.isExposed && TickAtCounterStep3Check(slot, guest, state)) || (guest.gender == GuestGender.M && TickGuestAction(slot, guest, state)) || guest.isExposed)
		{
			return;
		}
		if (!guest.isRoute2Active)
		{
			if (state.isAfterOrgasm || state.vibeMeltdown)
			{
				if (++guest.meltdownStep3Turns >= 4)
				{
					guest.SetRoute1Outcome(Route1Outcome.Fail);
					SystemLog.Log(string.Format(LangManager.T("guest.route1.giveup"), GuestController.GetGuestName(slot)));
					guestController.StartGuestReturning(slot);
					guest.route1StepCounter = 0;
					return;
				}
				return;
			}
			guest.meltdownStep3Turns = 0;
		}
		if (--guest.step3TurnsRemaining > 0)
		{
			if (guest.isRoute2Active)
			{
				return;
			}
			DanaController dana = FindFirstObjectByType<DanaController>();
			int busy = 0;
			if (state.isDisturbed)
			{
				busy = 1;
			}
			else if (dana != null && dana.IsTemporaryExpressionActive)
			{
				busy = 1;
			}
			if (state.isWorkFocused && busy == 0)
			{
				StartCoroutine(guestController.PlayStep3TurnWiggle(dana, slot));
			}
			return;
		}
		if (guest.isRoute2Active)
		{
			guest.suspicion = Mathf.Clamp(guest.suspicion / 3f, 0f, 100f);
		}
		guestController.StartGuestReturning(slot);
		guest.route1StepCounter = 0;
	}

	private bool TickAtCounterStep3Check(int slot, GuestGameState guest, GameState state)
	{
		if (state == null)
		{
			// HYPOTHESIS: lifted IL emits newobj NullReferenceException and returns
			// its reference for this null-state path; restored as false.
			return false;
		}
		if (state.currentOutfit == OutfitState.Top1Bot2 || state.currentOutfit == OutfitState.Top1Bot1)
		{
			bool isMasturbating = state.IsMasturbating;
			if (!isMasturbating && !state.boobsCaressAcceptedThisTurn)
			{
				if (guest == null)
				{
					// HYPOTHESIS: lifted null-state path; restored as false.
					return false;
				}
				if (guest.suspicion < 100f)
				{
					if (state.isLewdActThisTurn)
					{
						state.RaiseSuspicion(guest, 10f);
						if (guest.suspicion < 100f)
						{
							return false;
						}
					}
					else
					{
						return false;
					}
				}
			}
		}
		if (guest == null)
		{
			// HYPOTHESIS: lifted null-state path; restored as false.
			return false;
		}
		if (!guest.isRoute2Active)
		{
			guest.SetRoute1Outcome(Route1Outcome.Fail);
		}
		if (guestController == null)
		{
			// HYPOTHESIS: lifted null-state path; restored as false.
			return false;
		}
		guestController.SetGuestBareta(slot);
		guest.isRoute2Active = true;
		if (guest.gender == GuestGender.F)
		{
			guestController.StartGuestReturning(slot);
			guest.route1StepCounter = 0;
		}
		return true;
	}

	private void OnStep3Detected(int slot, GuestGameState guest)
	{
		if (!guest.isRoute2Active)
		{
			guest.SetRoute1Outcome(Route1Outcome.Fail);
		}
		guestController.SetGuestBareta(slot);
		guest.isRoute2Active = true;
		if (guest.gender == GuestGender.F)
		{
			guestController.StartGuestReturning(slot);
			guest.route1StepCounter = 0;
		}
	}

	private bool TickGuestAction(int slot, GuestGameState guest, GameState state)
	{
		if (guest == null)
		{
			// HYPOTHESIS: lifted null-state path; restored as false.
			return false;
		}
		if (guest.pendingReturnAfterMyDick)
		{
			guest.pendingReturnAfterMyDick = false;
			if (guestController == null)
			{
				// HYPOTHESIS: lifted null-state path; restored as false.
				return false;
			}
			guestController.StartGuestReturning(slot);
			guest.route1StepCounter = 0;
			return true;
		}
		if (guest.actionState == GuestActionState.MyDick)
		{
			if (state == null)
			{
				// HYPOTHESIS: lifted null-state path; restored as false.
				return false;
			}
			if (state.isInBlowjob || state.isBlowjobInProgress)
			{
				guest.actionTurnsRemaining = 3;
				return true;
			}
			int remainingAfterTick = --guest.actionTurnsRemaining;
			if (remainingAfterTick <= 0)
			{
				CloseMyDickChoiceIfShowing();
				guest.actionState = GuestActionState.None;
				if (guestController == null)
				{
					// HYPOTHESIS: lifted null-state path; restored as false.
					return false;
				}
				guestController.SetGuestBareta(slot);
				guestController.StartGuestReturning(slot);
				guest.route1StepCounter = 0;
				return true;
			}
			if (remainingAfterTick != 1)
			{
				TryShowMyDickChoice(slot);
			}
			else
			{
				CloseMyDickChoiceIfShowing();
				if (guestController == null)
				{
					// HYPOTHESIS: lifted null-state path; restored as false.
					return false;
				}
				guestController.SetStep3Variant(slot, "M");
				SystemLog.Log(string.Format(LangManager.T("guest.action.mydick_giveup"), GuestController.GetGuestName(slot)));
			}
			return true;
		}
		if (guest.actionState == GuestActionState.None)
		{
			if (guest.isExposed)
			{
				return false;
			}
			if (state == null)
			{
				// HYPOTHESIS: lifted null-state path; restored as false.
				return false;
			}
			if (state.currentDanaPose != DanaPose.C || !state.isParadeRest)
			{
				guest.paradeRestTurns = 0;
				return false;
			}
			if (++guest.paradeRestTurns < 2)
			{
				return false;
			}
			ObedienceTier tier = state.GetTier();
			bool topExposed = OutfitHelper.IsTopExposed(state.currentOutfit);
			float suckProbability = ((tier == ObedienceTier.Tier5) ? 0.15f : ((tier == ObedienceTier.Tier6) ? 0.25f : 0f));
			if (topExposed && suckProbability > 0f && suckProbability > UnityEngine.Random.value)
			{
				guest.actionState = GuestActionState.SuckBoob;
				guest.actionTurnsRemaining = 3;
				if (guestController == null)
				{
					// HYPOTHESIS: lifted null-state path; restored as false.
					return false;
				}
				guestController.SetStep3Variant(slot, "M_SuckBoob");
			}
			else
			{
				float grabProbability;
				switch (tier)
				{
				case ObedienceTier.Tier3:
					grabProbability = 0.1f;
					break;
				case ObedienceTier.Tier4:
					grabProbability = 0.2f;
					break;
				case ObedienceTier.Tier5:
					grabProbability = 0.25f;
					break;
				case ObedienceTier.Tier6:
					grabProbability = 0.3f;
					break;
				default:
					grabProbability = 0f;
					break;
				}
				if (grabProbability > 0f)
				{
					if (!(grabProbability > UnityEngine.Random.value))
					{
						SystemLog.Log(string.Format(LangManager.T("guest.action.hesitate"), GuestController.GetGuestName(slot)));
						return false;
					}
					guest.actionState = GuestActionState.GrabBoob;
					guest.actionTurnsRemaining = 2;
					if (guestController == null)
					{
						// HYPOTHESIS: lifted null-state path; restored as false.
						return false;
					}
					guestController.SetStep3Variant(slot, "M_GrabBoob");
				}
				else if (!(suckProbability > 0f))
				{
					return false;
				}
				else
				{
					SystemLog.Log(string.Format(LangManager.T("guest.action.hesitate"), GuestController.GetGuestName(slot)));
					return false;
				}
			}
			ApplyGuestActionVisuals(guest.actionState);
			guest.paradeRestTurns = 0;
			ApplyGuestActionEffects(guest, state);
			// HYPOTHESIS: the lost call target @18041E210 is
			// DanaVoiceManager.Instance; the null conditional call is kept.
			if (DanaVoiceManager.Instance != null)
			{
				DanaVoiceManager.Instance.PlayRandomCustomerTouch();
			}
			guest.actionTurnsRemaining--;
			return true;
		}
		ApplyGuestActionEffects(guest, state);
		if (--guest.actionTurnsRemaining <= 0)
		{
			StartMyDick(slot, guest);
		}
		return true;
	}

	private void CloseMyDickChoiceIfShowing()
	{
		if (!isMyDickChoiceShowing)
		{
			return;
		}
		isMyDickChoiceShowing = false;
		if (ChoiceUI.Instance != null)
		{
			// HYPOTHESIS: the lifted offset +58 load on ChoiceUI.Instance is its
			// isActive field.
			if (ChoiceUI.Instance.isActive)
			{
				ChoiceUI.Instance.Hide();
			}
		}
	}

	private void StartMyDick(int slot, GuestGameState guest)
	{
		guest.actionState = GuestActionState.MyDick;
		guest.myDickVisitDone = true;
		guest.actionTurnsRemaining = 3;
		guestController.SetStep3Variant(slot, "M_MyDick");
		ApplyGuestActionVisuals(GuestActionState.MyDick);
		SystemLog.Log(string.Format(LangManager.T("guest.action.mydick_start"), GuestController.GetGuestName(slot)));
		TryShowMyDickChoice(slot);
	}

	private void TryShowMyDickChoice(int slot)
	{
		StartCoroutine(ShowMyDickChoiceDelayedCoroutine(slot));
	}

	private IEnumerator ShowMyDickChoiceDelayedCoroutine(int slot)
	{
		CommandBox commandBox = FindFirstObjectByType<CommandBox>();
		if (commandBox != null)
		{
			commandBox.LockInput(3f);
		}
		yield return new WaitForSeconds(3f);
		GameStateManager gameStateManager = GameStateManager.Instance;
		GuestGameState guest = null;
		if (gameStateManager != null && gameStateManager.State != null)
		{
			guest = gameStateManager.State.GetGuest(slot);
		}
		if (guest == null || ChoiceUI.Instance == null)
		{
			yield break;
		}
		// HYPOTHESIS: the lifted offset +58 check is !ChoiceUI.Instance.isActive,
		// and the lost call target @180433420 is PlayerActionSequencer.Instance
		// with the IsBusy member at offset +20.
		if (!ChoiceUI.Instance.isActive && guest.actionState == GuestActionState.MyDick && guest.actionTurnsRemaining >= 2)
		{
			if (PlayerActionSequencer.Instance != null && PlayerActionSequencer.Instance.IsBusy)
			{
				yield break;
			}
			GameState state = gameStateManager.State;
			if (!state.isInBlowjob && !state.isBlowjobInProgress && !state.isOrgasming && !state.isAfterOrgasm)
			{
				isMyDickChoiceShowing = true;
				ChoiceUI.Instance.ShowChoice("choice.mydick.title", new string[2] { "choice.mydick.accept", "choice.mydick.decline" }, delegate(int selected)
				{
					isMyDickChoiceShowing = false;
					if (selected == 0 && CommandExecutor.Instance != null)
					{
						CommandExecutor.Instance.ExecuteMyDickFellatioAccept(slot);
					}
				});
			}
		}
	}

	private void ApplyGuestActionVisuals(GuestActionState actionState)
	{
		DanaController dana = FindFirstObjectByType<DanaController>();
		if (dana == null)
		{
			return;
		}
		if (dana.State != null && dana.State.attachments != null)
		{
			dana.State.attachments.Set("Guest_hand_grabBoob", actionState == GuestActionState.GrabBoob);
		}
		if (dana.State != null && dana.State.attachments != null)
		{
			dana.State.attachments.Set("Guest_head_suckBoob", actionState == GuestActionState.SuckBoob);
		}
		dana.ApplyResolvedExpression();
	}

	private void ApplyGuestActionEffects(GuestGameState guest, GameState state)
	{
		ObedienceTier tier = state.GetTier();
		ArousalLevel arousalLevel = ExpressionResolver.GetArousalLevel(state.arousal);
		int delta;
		float baseAmount;
		if (guest.actionState == GuestActionState.SuckBoob)
		{
			// HYPOTHESIS: the lifted tier switch guards were collapsed; the arm
			// constants give T3 -15/-10/5 base 15, T4 -10/-7/5 base 12,
			// T5 4/12/8 base 9, T6 10/15/10 base 6 for Low/Mid/High arousal.
			if (tier == ObedienceTier.Tier3)
			{
				delta = ((arousalLevel == ArousalLevel.Low) ? -15 : ((arousalLevel == ArousalLevel.Mid) ? -10 : 5));
				baseAmount = 15f;
			}
			else if (tier == ObedienceTier.Tier4)
			{
				delta = ((arousalLevel == ArousalLevel.Low) ? -10 : ((arousalLevel == ArousalLevel.Mid) ? -7 : 5));
				baseAmount = 12f;
			}
			else if (tier == ObedienceTier.Tier5)
			{
				delta = ((arousalLevel == ArousalLevel.Low) ? 4 : ((arousalLevel == ArousalLevel.Mid) ? 12 : 8));
				baseAmount = 9f;
			}
			else if (tier == ObedienceTier.Tier6)
			{
				delta = ((arousalLevel == ArousalLevel.Low) ? 10 : ((arousalLevel == ArousalLevel.Mid) ? 15 : 10));
				baseAmount = 6f;
			}
			else
			{
				delta = 0;
				baseAmount = 0f;
			}
		}
		else if (guest.actionState == GuestActionState.GrabBoob)
		{
			// HYPOTHESIS: the lifted tier switch guards were collapsed; the arm
			// constants give T3 -10/-5/5 base 10, T4 -5/3/5 base 8,
			// T5 5/7/10 base 6, T6 10/5/5 base 4 for Low/Mid/High arousal.
			if (tier == ObedienceTier.Tier3)
			{
				delta = ((arousalLevel == ArousalLevel.Low) ? -10 : ((arousalLevel == ArousalLevel.Mid) ? -5 : 5));
				baseAmount = 10f;
			}
			else if (tier == ObedienceTier.Tier4)
			{
				delta = ((arousalLevel == ArousalLevel.Low) ? -5 : ((arousalLevel == ArousalLevel.Mid) ? 3 : 5));
				baseAmount = 8f;
			}
			else if (tier == ObedienceTier.Tier5)
			{
				delta = ((arousalLevel == ArousalLevel.Low) ? 5 : ((arousalLevel == ArousalLevel.Mid) ? 7 : 10));
				baseAmount = 6f;
			}
			else if (tier == ObedienceTier.Tier6)
			{
				delta = ((arousalLevel == ArousalLevel.Low) ? 10 : ((arousalLevel == ArousalLevel.Mid) ? 5 : 5));
				baseAmount = 4f;
			}
			else
			{
				delta = 0;
				baseAmount = 0f;
			}
		}
		else
		{
			return;
		}
		state.ChangeArousal(delta);
		state.AddOrgasm(baseAmount);
		int threshold = ((guest.actionState == GuestActionState.SuckBoob) ? 1 : 0) + 2;
		string key;
		if (guest.actionState == GuestActionState.SuckBoob)
		{
			key = ((guest.actionTurnsRemaining < threshold) ? "guest.action.suck_continue" : "guest.action.suck_start");
		}
		else
		{
			key = ((guest.actionTurnsRemaining < threshold) ? "guest.action.grab_continue" : "guest.action.grab_start");
		}
		SystemLog.Log(string.Format(LangManager.T(key), GuestController.GetGuestName(guest.slotIndex)));
		string key2 = ((guest.actionState == GuestActionState.SuckBoob) ? "guest.action.suck_dana" : "guest.action.grab_dana");
		// HYPOTHESIS: the two dropped il2cpp_value_box arguments are the delta
		// and baseAmount values computed above.
		SystemLog.Log(string.Format(LangManager.T(key2), delta, baseAmount));
	}

	private void TickReturning(int slot, GuestGameState guest, GameState state)
	{
		if (++guest.route1StepCounter >= 1)
		{
			guestController.CompleteGuestRoute1(slot);
		}
	}

	private void TryStartDanaResponseSequence(GameState state)
	{
		if (state.currentDanaPose == DanaPose.C || state.currentDanaPose == DanaPose.C1)
		{
			return;
		}
		if (state.IsMasturbating || state.isInSex || state.isAfterOrgasm || state.isInBlowjob || state.isBlowjobInProgress || state.isAssShaking || state.isOrgasming || state.vibeMeltdown || state.fingerInserted)
		{
			return;
		}
		StartCoroutine(DanaResponseSequenceCoroutine(state));
	}

	private IEnumerator DanaResponseSequenceCoroutine(GameState state)
	{
		PlayerController player = FindFirstObjectByType<PlayerController>();
		if (player == null && GameStateManager.Instance == null)
		{
			yield break;
		}
		float poseCOffset = 700f;
		if (player != null)
		{
			if (IsPlayerIdle(player))
			{
				player.SetStandB4OffsetPixels(poseCOffset);
			}
			else
			{
				player.SetPose("Player_stand");
				player.SetBodyIndex(4);
				player.SetArm("Arm1");
				player.SetStandB4OffsetPixels(poseCOffset);
				yield return new WaitForSeconds(1f);
			}
		}
		if (state != null)
		{
			state.ChangePose(DanaPose.C);
			if (CommandExecutor.Instance != null)
			{
				CommandExecutor.Instance.ApplyDanaPoseChangeVisuals(DanaPose.C);
			}
			DanaController dana = FindFirstObjectByType<DanaController>();
			if (!state.isCoveringBoobs && !state.isCoveringAss && !state.isCoveringManko)
			{
				state.isWorkFocused = true;
				DanaArmSelector.ApplyArm(dana, state);
			}
			if (player != null)
			{
				player.SetStandB4OffsetPixels(poseCOffset);
			}
		}
	}

	private bool IsPlayerIdle(PlayerController player)
	{
		if (player != null)
		{
			if (player.CurrentPoseName == "Player_stand" && player.CurrentBodyIndex == 4)
			{
				return SingleSlot.NameMatches(player.CurrentArmName, "Arm1");
			}
			return false;
		}
		return true;
	}
}
