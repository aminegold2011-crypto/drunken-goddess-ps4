using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Data;
using Reception.UI;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers
{
	public class GuestRoutineController : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass20_0
		{
			public GuestRoutineController _003C_003E4__this;

			public int slot;

			internal void _003CShowMyDickChoiceDelayedCoroutine_003Eb__0(int selected)
			{
				GuestRoutineController guestRoutineController = _003C_003E4__this;
				guestRoutineController.isMyDickChoiceShowing = false;
				if (selected == 0 && (object)CommandExecutor.Instance != null)
				{
					CommandExecutor.Instance.ExecuteMyDickFellatioAccept(slot);
				}
			}
		}

		[CompilerGenerated]
		private sealed class _003CDanaResponseSequenceCoroutine_003Ed__25 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GuestRoutineController _003C_003E4__this;

			public GameState state;

			private PlayerController _003Cplayer_003E5__2;

			private float _003CposeCOffset_003E5__3;

			object IEnumerator<object>.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			object IEnumerator.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			[DebuggerHidden]
			public _003CDanaResponseSequenceCoroutine_003Ed__25(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_031e: Expected I4, but got I8
				//IL_048b: Expected I4, but got Obj
				//IL_00fd: Expected Obj, but got I
				//IL_0158: Expected Obj, but got I
				bool flag2;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
					_003Cplayer_003E5__2 = playerController;
					if (!(_003Cplayer_003E5__2 == null) || GameStateManager.Instance != null)
					{
						UnityEngine.Object obj = _003Cplayer_003E5__2;
						if ((object)_003C_003E4__this == null)
						{
							goto IL_047d;
						}
						if (_003Cplayer_003E5__2 != null)
						{
							if ((object)_003Cplayer_003E5__2 == null)
							{
								goto IL_047d;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rbx_v7 (UnityEngine.Object)+28]");
							if ((string)0 == "Player_stand")
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rbx_v7 (UnityEngine.Object)+30]");
								if ((nint)0 == 4)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rbx_v7 (UnityEngine.Object)+38]");
									bool flag = SingleSlot.NameMatches((string)0, "Arm1");
									flag2 = flag;
									goto IL_04b7;
								}
							}
							flag2 = false;
						}
						else
						{
							flag2 = true;
						}
						goto IL_04b7;
					}
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					goto IL_04c7;
				}
				goto IL_0477;
				IL_0477:
				return false;
				IL_047d:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_04c7:
				if (state != null)
				{
					state.ChangePose(DanaPose.C);
					if ((object)CommandExecutor.Instance != null)
					{
						CommandExecutor.Instance.ApplyDanaPoseChangeVisuals(DanaPose.C);
					}
					DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					GameState gameState = state;
					if (state != null)
					{
						if (!gameState.isCoveringBoobs && !gameState.isCoveringAss && !gameState.isCoveringManko)
						{
							gameState.isWorkFocused = true;
							DanaArmSelector.ApplyArm(dana, state);
						}
						if (_003Cplayer_003E5__2 != null)
						{
							if ((object)_003Cplayer_003E5__2 == null)
							{
								goto IL_047d;
							}
							_003Cplayer_003E5__2.SetStandB4OffsetPixels(_003CposeCOffset_003E5__3);
						}
						goto IL_0477;
					}
				}
				goto IL_047d;
				IL_04b7:
				_003CposeCOffset_003E5__3 = 700f;
				if (_003Cplayer_003E5__2 != null)
				{
					if (flag2)
					{
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetStandB4OffsetPixels(_003CposeCOffset_003E5__3);
							goto IL_04c7;
						}
					}
					else if ((object)_003Cplayer_003E5__2 != null)
					{
						_003Cplayer_003E5__2.SetPose("Player_stand");
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetBodyIndex(4);
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetArm("Arm1");
								if ((object)_003Cplayer_003E5__2 != null)
								{
									_003Cplayer_003E5__2.SetStandB4OffsetPixels(_003CposeCOffset_003E5__3);
									WaitForSeconds waitForSeconds = new WaitForSeconds(1f);
									_003C_003E2__current = waitForSeconds;
									_003C_003E1__state = 1;
									return true;
								}
							}
						}
					}
					goto IL_047d;
				}
				goto IL_04c7;
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				NotSupportedException ex = new NotSupportedException();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				throw ex;
			}
		}

		[CompilerGenerated]
		private sealed class _003CShowMyDickChoiceDelayedCoroutine_003Ed__20 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GuestRoutineController _003C_003E4__this;

			public int slot;

			private _003C_003Ec__DisplayClass20_0 _003C_003E8__1;

			object IEnumerator<object>.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			object IEnumerator.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			[DebuggerHidden]
			public _003CShowMyDickChoiceDelayedCoroutine_003Ed__20(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_010f: Expected I4, but got I8
				//IL_0476: Expected I4, but got Obj
				GuestRoutineController guestRoutineController = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass20_0 obj = new _003C_003Ec__DisplayClass20_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass20_0 obj2 = _003C_003E8__1;
					obj2._003C_003E4__this = _003C_003E4__this;
					_003C_003Ec__DisplayClass20_0 obj3 = _003C_003E8__1;
					obj3.slot = slot;
					UnityEngine.Object.FindFirstObjectByType<CommandBox>()?.LockInput(3f);
					WaitForSeconds waitForSeconds = new WaitForSeconds(3f);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_03f4;
				}
				_003C_003E1__state = -1;
				GameStateManager gameStateManager = GameStateManager.Instance;
				bool flag = (object)GameStateManager.Instance == null;
				GameState gameState = (GameState)(object)GameStateManager.Instance;
				GuestGameState guestGameState;
				if (!flag)
				{
					gameState = gameStateManager.State;
					if (gameStateManager.State != null)
					{
						_003C_003Ec__DisplayClass20_0 obj4 = _003C_003E8__1;
						GuestGameState guest = gameStateManager.State.GetGuest(obj4.slot);
						guestGameState = guest;
						goto IL_0476;
					}
				}
				guestGameState = null;
				goto IL_0476;
				IL_03f4:
				return false;
				IL_0476:
				UnityEngine.Object obj5 = ChoiceUI.Instance;
				if (gameState != null && guestGameState != null)
				{
					bool flag2 = ChoiceUI.Instance == null;
					if (!flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v83 @ rbp_v6 (UnityEngine.Object)+58]");
						if ((nint)0 == (flag2 ? 1 : 0) && guestGameState.actionState == GuestActionState.MyDick && guestGameState.actionTurnsRemaining >= 2)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433420");
							UnityEngine.Object obj6 = default;
							if (obj6 != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433420");
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v110 @ rax_v27+20]");
								if ((nint)0 != 0)
								{
									goto IL_03f4;
								}
							}
							if (!gameState.isInBlowjob && !gameState.isBlowjobInProgress && !gameState.isOrgasming && !gameState.isAfterOrgasm)
							{
								guestRoutineController.isMyDickChoiceShowing = true;
								string[] array = new string[2];
								if (array.Length > 0)
								{
									array[0] = "choice.mydick.accept";
									if (array.Length > 1)
									{
										array[1] = "choice.mydick.decline";
										Action<int> onSelectedCallback = (int selected) =>
										{
											GuestRoutineController guestRoutineController2 = _003C_003E8__1._003C_003E4__this;
											guestRoutineController2.isMyDickChoiceShowing = false;
											if (selected == 0 && (object)CommandExecutor.Instance != null)
											{
												CommandExecutor.Instance.ExecuteMyDickFellatioAccept(_003C_003E8__1.slot);
											}
										};
										ChoiceUI.Instance.ShowChoice("choice.mydick.title", array, onSelectedCallback);
										goto IL_03f4;
									}
								}
								IndexOutOfRangeException ex = new IndexOutOfRangeException();
								return (byte)(int)ex != 0;
							}
						}
					}
				}
				goto IL_03f4;
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				NotSupportedException ex = new NotSupportedException();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				throw ex;
			}
		}

		public GuestController guestController;

		private bool isMyDickChoiceShowing;

		public static GuestRoutineController Instance { get; private set; }

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				GameObject obj = gameObject;
				UnityEngine.Object.Destroy(obj);
				return;
			}
			Instance = this;
			if (this.guestController == null)
			{
				GuestController guestController = UnityEngine.Object.FindFirstObjectByType<GuestController>();
				this.guestController = guestController;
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
			if ((object)GameStateManager.Instance == null || gameStateManager.State == null || !(guestController != null))
			{
				return;
			}
			int num = 1;
			do
			{
				GuestGameState guest = gameStateManager.State.GetGuest(num);
				if (guest != null && guest.isOccupied)
				{
					TickGuest(num, guest, gameStateManager.State);
				}
				num++;
			}
			while (num <= 4);
		}

		private void TickGuest(int slot, GuestGameState guest, GameState state)
		{
			//IL_0035: Expected Obj, but got I4
			//IL_004c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0051: Expected Obj, but got Unknown
			//IL_0068: Unknown result type (might be due to invalid IL or missing references)
			//IL_006d: Expected Obj, but got Unknown
			bool flag = guest.route1Status == GuestRoute1Status.NotYet;
			if (!flag)
			{
				object obj = guest.route1Status - 1;
				if (flag)
				{
					TickApproaching(slot, guest, state);
					return;
				}
				object obj2 = obj - 1;
				if (flag)
				{
					TickAtCounter(slot, guest, state);
					return;
				}
				object obj3 = obj2 - 1;
				if (flag)
				{
					if (++guest.route1StepCounter >= 1)
					{
						guestController.CompleteGuestRoute1(slot);
					}
					return;
				}
				if ((nint)obj3 != 1)
				{
					return;
				}
			}
			else if (!guest.route1Used && !guest.isExposed && !(guest.route1TriggerTime < state.timeLeftSeconds))
			{
				guestController.StartGuestRoute1(slot);
				guest.route1StepCounter = 0;
				return;
			}
			TickGuestFace(slot, guest, state);
		}

		private void TickGuestFace(int slot, GuestGameState guest, GameState state)
		{
			//IL_06c0: Expected Obj, but got I4
			//IL_0217: Expected Obj, but got I4
			//IL_022e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0233: Expected Obj, but got Unknown
			//IL_031c: Expected F4, but got I4
			//IL_0364: Expected Obj, but got I4
			if (guest.turnsUntilFaceCheck > 0)
			{
				int turnsUntilFaceCheck = guest.turnsUntilFaceCheck - 1;
				guest.turnsUntilFaceCheck = turnsUntilFaceCheck;
			}
			if (guest.suspicion < 100f)
			{
				GuestController guestController;
				GuestFace1State newState;
				if (guest.suspicion < 85f)
				{
					if (guest.suspicion < 60f)
					{
						if (guest.suspicion < 35f || guest.face1State != GuestFace1State.Idle)
						{
							goto IL_01e2;
						}
						guestController = this.guestController;
						newState = GuestFace1State.Glance;
					}
					else
					{
						if (guest.face1State != GuestFace1State.Idle && guest.face1State != GuestFace1State.Glance)
						{
							goto IL_01e2;
						}
						guestController = this.guestController;
						newState = GuestFace1State.Curious;
					}
				}
				else
				{
					if (guest.face1State != GuestFace1State.Idle && guest.face1State != GuestFace1State.Glance && guest.face1State != GuestFace1State.Curious)
					{
						goto IL_01e2;
					}
					guestController = this.guestController;
					newState = GuestFace1State.Suspecting;
				}
				guestController.SetGuestFace1State(slot, newState);
				goto IL_01e2;
			}
			this.guestController.SetGuestBareta(slot);
			if (guest.gender != GuestGender.M)
			{
				return;
			}
			bool flag = !guest.myDickVisitDone;
			goto IL_06b5;
			IL_01e2:
			bool flag2 = guest.face1State == GuestFace1State.Idle;
			float num;
			if (!flag2)
			{
				object obj = guest.face1State - 1;
				float amount;
				if (!flag2)
				{
					object obj2 = obj - 1;
					if (!flag2)
					{
						if ((nint)obj2 != 1)
						{
							return;
						}
						if (guest.suspicion < 90f)
						{
							if (!state.isLewdActThisTurn)
							{
								this.guestController.SetGuestFace1State(slot, GuestFace1State.Curious);
								num = guest.suspicion - 5f;
								if (0f > num)
								{
									goto IL_0313;
								}
								if (num > 100f)
								{
									guest.suspicion = 100f;
									return;
								}
								goto IL_06a3;
							}
						}
						else
						{
							if (~(state.isLewdActThisTurn ? 1u : 0u) != 0)
							{
								return;
							}
							this.guestController.SetGuestBareta(slot);
						}
						object obj3 = guest.gender - 2;
						flag = obj3 == null;
						goto IL_06b5;
					}
					if (!state.isLewdActThisTurn)
					{
						this.guestController.SetGuestFace1State(slot, GuestFace1State.Glance);
						num = guest.suspicion - 5f;
						if (0f > num)
						{
							goto IL_0313;
						}
						if (num > 100f)
						{
							guest.suspicion = 100f;
							return;
						}
						goto IL_06a3;
					}
					this.guestController.SetGuestFace1State(slot, GuestFace1State.Suspecting);
					amount = 25f;
				}
				else
				{
					if (!state.isLewdActThisTurn)
					{
						this.guestController.SetGuestFace1State(slot, GuestFace1State.Idle);
						num = guest.suspicion - 5f;
						if (0f > num)
						{
							goto IL_0313;
						}
						if (num > 100f)
						{
							guest.suspicion = 100f;
							return;
						}
						goto IL_06a3;
					}
					this.guestController.SetGuestFace1State(slot, GuestFace1State.Curious);
					amount = 15f;
				}
				state.RaiseSuspicion(guest, amount);
			}
			else if (guest.turnsUntilFaceCheck <= 0)
			{
				float value = UnityEngine.Random.value;
				float num2;
				if (20f > guest.suspicion)
				{
					num2 = 0.1f;
				}
				else if (40f > guest.suspicion)
				{
					num2 = 0.2f;
				}
				else if (60f > guest.suspicion)
				{
					num2 = 0.25f;
				}
				else
				{
					num2 = ((80f > guest.suspicion) ? 0.33f : 0.5f);
				}
				if (num2 > value)
				{
					this.guestController.SetGuestFace1State(slot, GuestFace1State.Glance);
					guest.turnsUntilFaceCheck = 3;
				}
			}
			return;
			IL_0313:
			num = 0f;
			goto IL_06a3;
			IL_06b5:
			object obj4 = !flag;
			if (obj4 == null)
			{
				this.guestController.StartGuestRoute2(slot);
				guest.route1StepCounter = 0;
			}
			return;
			IL_06a3:
			guest.suspicion = num;
		}

		private static float GetGlanceProbability(float suspicion)
		{
			if (!(20f > suspicion))
			{
				if (!(40f > suspicion))
				{
					if (!(60f > suspicion))
					{
						if (!(80f > suspicion))
						{
							return 0.5f;
						}
						return 0.33f;
					}
					return 0.25f;
				}
				return 0.2f;
			}
			return 0.1f;
		}

		private void TickApproaching(int slot, GuestGameState guest, GameState state)
		{
			GuestSlotState slot2 = this.guestController.GetSlot(slot);
			if (slot2 == null)
			{
				return;
			}
			int route1StepCounter = guest.route1StepCounter + 1;
			guest.route1StepCounter = route1StepCounter;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			string text = $"1-{arg}";
			if (slot2.step2Variant != text)
			{
				if (!(slot2.step2Variant == "2") || guest.route1StepCounter < 1)
				{
					return;
				}
				GuestController guestController = this.guestController;
				if (guestController.step3SlotIndex != 0)
				{
					return;
				}
				int counterQueueHead = guestController.GetCounterQueueHead();
				if (counterQueueHead == slot)
				{
					bool flag;
					if (OutfitHelper.IsTopExposed(state.currentOutfit))
					{
						flag = true;
					}
					else
					{
						bool flag2 = OutfitHelper.IsBotFullyExposed(state.currentOutfit);
						flag = flag2;
					}
					int step3TurnsRemaining;
					if (guest.gender == GuestGender.M)
					{
						step3TurnsRemaining = 3;
					}
					else
					{
						bool flag3 = !flag;
						bool flag4 = !flag3;
						step3TurnsRemaining = (flag4 ? 1 : 0) + 2;
					}
					guest.step3TurnsRemaining = step3TurnsRemaining;
					guest.meltdownStep3Turns = 0;
					bool flag5 = guest.gender != GuestGender.F;
					string step3Variant = "M";
					if (!flag5)
					{
						step3Variant = "F";
					}
					this.guestController.EnterGuestStep3(slot, step3Variant);
					guest.route1StepCounter = 0;
					TryStartDanaResponseSequence(state);
					bool flag6 = TickAtCounterStep3Check(slot, guest, state);
					if (!state.IsMasturbating && !state.isInSex && !state.isAfterOrgasm && !state.vibeMeltdown && !guest.isRoute2Active)
					{
						DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						IEnumerator routine = this.guestController.PlayStep3ArrivalAnimation(dana, slot);
						Coroutine coroutine = StartCoroutine(routine);
					}
				}
			}
			else if (guest.route1StepCounter >= 1)
			{
				this.guestController.AdvanceGuestToCounter(slot);
				guest.route1StepCounter = 0;
			}
		}

		private void TickAtCounter(int slot, GuestGameState guest, GameState state)
		{
			//IL_03de: Expected F4, but got I4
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
						string format = LangManager.T("guest.route1.giveup");
						string guestName = GuestController.GetGuestName(slot);
						string text = string.Format(format, guestName);
						SystemLog.Log(text);
						goto IL_029b;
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
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				int num;
				if (state.isDisturbed)
				{
					num = 1;
				}
				else
				{
					bool flag = danaController != null;
					bool flag2 = !flag;
					num = 0;
					if (!flag2)
					{
						num = (danaController.IsTemporaryExpressionActive ? 1 : 0);
					}
				}
				if (state.isWorkFocused && num == 0)
				{
					IEnumerator routine = guestController.PlayStep3TurnWiggle(danaController, slot);
					Coroutine coroutine = StartCoroutine(routine);
				}
				return;
			}
			if (~(guest.isRoute2Active ? 1u : 0u) == 0)
			{
				float num2 = guest.suspicion / 3f;
				if (!(0f > num2))
				{
					if (num2 > 100f)
					{
						guest.suspicion = 100f;
						goto IL_029b;
					}
				}
				else
				{
					num2 = 0f;
				}
				guest.suspicion = num2;
			}
			goto IL_029b;
			IL_029b:
			guestController.StartGuestReturning(slot);
			guest.route1StepCounter = 0;
		}

		private bool TickAtCounterStep3Check(int slot, GuestGameState guest, GameState state)
		{
			//IL_0250: Expected I4, but got Obj
			if (state != null)
			{
				if (state.currentOutfit == OutfitState.Top1Bot2 || state.currentOutfit == OutfitState.Top1Bot1)
				{
					bool isMasturbating = state.IsMasturbating;
					if (!isMasturbating && state.boobsCaressAcceptedThisTurn == isMasturbating)
					{
						if (guest != null)
						{
							if (guest.suspicion < 100f)
							{
								if (state.isLewdActThisTurn != isMasturbating)
								{
									state.RaiseSuspicion(guest, 10f);
									if (!(guest.suspicion < 100f))
									{
										goto IL_0168;
									}
								}
								return false;
							}
							goto IL_0168;
						}
						goto IL_0242;
					}
				}
				if (guest != null)
				{
					goto IL_0168;
				}
			}
			goto IL_0242;
			IL_0242:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0168:
			if (!guest.isRoute2Active)
			{
				guest.SetRoute1Outcome(Route1Outcome.Fail);
			}
			if ((object)guestController != null)
			{
				guestController.SetGuestBareta(slot);
				guest.isRoute2Active = true;
				if (guest.gender == GuestGender.F)
				{
					if ((object)guestController == null)
					{
						goto IL_0242;
					}
					guestController.StartGuestReturning(slot);
					guest.route1StepCounter = 0;
				}
				return true;
			}
			goto IL_0242;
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
			//IL_0760: Expected I4, but got Obj
			//IL_01ee: Expected F4, but got I4
			//IL_03a2: Expected F4, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B2A]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GuestActionState actionState;
			int route1StepCounter;
			if (guest != null)
			{
				if (!guest.pendingReturnAfterMyDick)
				{
					if (guest.actionState != GuestActionState.MyDick)
					{
						if (guest.actionState == GuestActionState.None)
						{
							if (!guest.isExposed)
							{
								if (state == null)
								{
									goto IL_0752;
								}
								if (state.currentDanaPose == DanaPose.C && state.isParadeRest)
								{
									if (++guest.paradeRestTurns >= 2)
									{
										ObedienceTier tier = state.GetTier();
										bool flag = OutfitHelper.IsTopExposed(state.currentOutfit);
										float num = tier switch
										{
											ObedienceTier.Tier5 => 0.15f, 
											ObedienceTier.Tier6 => 0.25f, 
											_ => 0f, 
										};
										if (flag && num > 0f)
										{
											float value = UnityEngine.Random.value;
											if (num > value)
											{
												guest.actionState = GuestActionState.SuckBoob;
												guest.actionTurnsRemaining = 3;
												if ((object)guestController == null)
												{
													goto IL_0752;
												}
												guestController.SetStep3Variant(slot, "M_SuckBoob");
												actionState = GuestActionState.SuckBoob;
												goto IL_07d3;
											}
										}
										float num2;
										switch (tier)
										{
										case ObedienceTier.Tier3:
											num2 = 0.1f;
											break;
										case ObedienceTier.Tier4:
											num2 = 0.2f;
											break;
										default:
										{
											bool flag2 = tier == ObedienceTier.Tier5;
											num2 = 0.25f;
											if (!flag2)
											{
												num2 = ((tier != ObedienceTier.Tier6) ? 0f : 0.3f);
											}
											break;
										}
										}
										if (num2 > 0f)
										{
											float value = UnityEngine.Random.value;
											if (num2 > value)
											{
												guest.actionState = GuestActionState.GrabBoob;
												guest.actionTurnsRemaining = 2;
												if ((object)guestController == null)
												{
													goto IL_0752;
												}
												guestController.SetStep3Variant(slot, "M_GrabBoob");
												actionState = GuestActionState.GrabBoob;
												goto IL_07d3;
											}
										}
										else if (!(num > 0f))
										{
											goto IL_077d;
										}
										string format = LangManager.T("guest.action.hesitate");
										string guestName = GuestController.GetGuestName(slot);
										string text = string.Format(format, guestName);
										SystemLog.Log(text);
										return false;
									}
								}
								else
								{
									guest.paradeRestTurns = 0;
								}
								goto IL_077d;
							}
						}
						else
						{
							ApplyGuestActionEffects(guest, state);
							if (--guest.actionTurnsRemaining > 0)
							{
								goto IL_07a4;
							}
						}
						StartMyDick(slot, guest);
					}
					else
					{
						if (state == null)
						{
							goto IL_0752;
						}
						if (!state.isInBlowjob && !state.isBlowjobInProgress)
						{
							int num3 = --guest.actionTurnsRemaining;
							if (num3 <= 0)
							{
								CloseMyDickChoiceIfShowing();
								guest.actionState = GuestActionState.None;
								if ((object)guestController != null)
								{
									guestController.SetGuestBareta(slot);
									if ((object)guestController != null)
									{
										guestController.StartGuestReturning(slot);
										route1StepCounter = 0;
										goto IL_06e3;
									}
								}
								goto IL_0752;
							}
							if (num3 != 1)
							{
								TryShowMyDickChoice(slot);
							}
							else
							{
								CloseMyDickChoiceIfShowing();
								if ((object)guestController == null)
								{
									goto IL_0752;
								}
								guestController.SetStep3Variant(slot, "M");
								string format2 = LangManager.T("guest.action.mydick_giveup");
								string guestName2 = GuestController.GetGuestName(slot);
								string text2 = string.Format(format2, guestName2);
								SystemLog.Log(text2);
							}
						}
						else
						{
							guest.actionTurnsRemaining = 3;
						}
					}
					goto IL_07a4;
				}
				guest.pendingReturnAfterMyDick = false;
				if ((object)guestController != null)
				{
					guestController.StartGuestReturning(slot);
					route1StepCounter = 0;
					goto IL_06e3;
				}
			}
			goto IL_0752;
			IL_0752:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_07d3:
			ApplyGuestActionVisuals(actionState);
			guest.paradeRestTurns = 0;
			ApplyGuestActionEffects(guest, state);
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E210");
			DanaVoiceManager danaVoiceManager = default;
			danaVoiceManager?.PlayRandomCustomerTouch();
			int actionTurnsRemaining = guest.actionTurnsRemaining - 1;
			guest.actionTurnsRemaining = actionTurnsRemaining;
			goto IL_07a4;
			IL_077d:
			return false;
			IL_07a4:
			return true;
			IL_06e3:
			guest.route1StepCounter = route1StepCounter;
			goto IL_07a4;
		}

		private void CloseMyDickChoiceIfShowing()
		{
			if (!isMyDickChoiceShowing)
			{
				return;
			}
			isMyDickChoiceShowing = false;
			UnityEngine.Object obj = ChoiceUI.Instance;
			if (ChoiceUI.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v59 @ rbx_v4 (UnityEngine.Object)+58]");
				if ((nint)0 != 0)
				{
					ChoiceUI.Instance.Hide();
				}
			}
		}

		private void StartMyDick(int slot, GuestGameState guest)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B2C]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			guest.actionState = GuestActionState.MyDick;
			guest.myDickVisitDone = true;
			guest.actionTurnsRemaining = 3;
			guestController.SetStep3Variant(slot, "M_MyDick");
			ApplyGuestActionVisuals(GuestActionState.MyDick);
			string format = LangManager.T("guest.action.mydick_start");
			string guestName = GuestController.GetGuestName(slot);
			string text = string.Format(format, guestName);
			SystemLog.Log(text);
			TryShowMyDickChoice(slot);
		}

		private void TryShowMyDickChoice(int slot)
		{
			_003CShowMyDickChoiceDelayedCoroutine_003Ed__20 obj = new _003CShowMyDickChoiceDelayedCoroutine_003Ed__20(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.slot = slot;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CShowMyDickChoiceDelayedCoroutine_003Ed__20))]
		private IEnumerator ShowMyDickChoiceDelayedCoroutine(int slot)
		{
			_003CShowMyDickChoiceDelayedCoroutine_003Ed__20 obj = new _003CShowMyDickChoiceDelayedCoroutine_003Ed__20(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.slot = slot;
			return obj;
		}

		private void ApplyGuestActionVisuals(GuestActionState actionState)
		{
			//IL_008e: Expected Obj, but got I4
			//IL_0118: Expected Obj, but got I4
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (danaController != null)
			{
				DanaPoseState danaPoseState = danaController.State;
				if (danaController.State != null && danaPoseState.attachments != null)
				{
					object obj = actionState - 1;
					bool active = obj == null;
					danaPoseState.attachments.Set("Guest_hand_grabBoob", active);
				}
				DanaPoseState danaPoseState2 = danaController.State;
				if (danaController.State != null && danaPoseState2.attachments != null)
				{
					object obj2 = actionState - 2;
					bool active2 = obj2 == null;
					danaPoseState2.attachments.Set("Guest_head_suckBoob", active2);
				}
				danaController.ApplyResolvedExpression();
			}
		}

		private void ApplyGuestActionEffects(GuestGameState guest, GameState state)
		{
			//IL_0025: Expected F4, but got I4
			//IL_02ae: Expected Obj, but got I4
			//IL_02d4: Unknown result type (might be due to invalid IL or missing references)
			//IL_02d9: Expected Obj, but got Unknown
			//IL_04a2: Expected I4, but got I8
			//IL_0083: Expected Obj, but got I4
			//IL_06a7: Expected F4, but got I4
			//IL_04dd: Expected I4, but got I8
			//IL_02f0: Unknown result type (might be due to invalid IL or missing references)
			//IL_02f5: Expected Obj, but got Unknown
			//IL_05f2: Expected Obj, but got I4
			//IL_060f: Expected Obj, but got I4
			//IL_0699: Expected F4, but got I4
			//IL_042c: Expected I4, but got I8
			//IL_0435: Expected F4, but got I4
			//IL_00ad: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b2: Expected Obj, but got Unknown
			//IL_0470: Expected I4, but got I8
			//IL_0327: Expected F4, but got I4
			//IL_066f: Expected F4, but got I4
			//IL_0257: Expected I4, but got I8
			//IL_0260: Expected F4, but got I4
			//IL_068b: Expected F4, but got I4
			//IL_03c3: Expected F4, but got I4
			//IL_029b: Expected I4, but got I8
			//IL_00cd: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d2: Expected Obj, but got Unknown
			//IL_0659: Expected F4, but got I4
			//IL_01e5: Expected I4, but got I8
			//IL_01ee: Expected F4, but got I4
			//IL_067d: Expected F4, but got I4
			//IL_0108: Expected F4, but got I4
			//IL_064b: Expected F4, but got I4
			//IL_017c: Expected F4, but got I4
			//IL_063d: Expected F4, but got I4
			ObedienceTier tier = state.GetTier();
			ArousalLevel arousalLevel = ExpressionResolver.GetArousalLevel(state.arousal);
			int delta;
			float baseAmount;
			if (guest.actionState != GuestActionState.SuckBoob)
			{
				if (guest.actionState != GuestActionState.GrabBoob)
				{
					return;
				}
				object obj = tier - 3;
				bool flag = tier == ObedienceTier.Tier3;
				if (!flag)
				{
					object obj2 = obj - guest.actionState;
					if (!flag)
					{
						object obj3 = obj2 - guest.actionState;
						if (!flag)
						{
							bool flag2 = (nint)obj3 != (nint)guest.actionState;
							delta = 0;
							baseAmount = 0f;
							if (!flag2)
							{
								bool flag3 = arousalLevel == ArousalLevel.Low;
								delta = 10;
								if (!flag3)
								{
									delta = 5;
								}
								baseAmount = 4f;
							}
						}
						else if (arousalLevel == ArousalLevel.Low)
						{
							delta = 5;
							baseAmount = 6f;
						}
						else
						{
							bool flag4 = arousalLevel != ArousalLevel.Mid;
							delta = 10;
							if (!flag4)
							{
								delta = 7;
							}
							baseAmount = 6f;
						}
					}
					else if (arousalLevel == ArousalLevel.Low)
					{
						delta = -5;
						baseAmount = 8f;
					}
					else
					{
						bool flag5 = arousalLevel != ArousalLevel.Mid;
						delta = 5;
						if (!flag5)
						{
							delta = 3;
						}
						baseAmount = 8f;
					}
				}
				else if (arousalLevel == ArousalLevel.Low)
				{
					delta = -10;
					baseAmount = 10f;
				}
				else
				{
					bool flag6 = arousalLevel != ArousalLevel.Mid;
					int num = 5;
					if (!flag6)
					{
						num = -5;
					}
					delta = num;
					baseAmount = 10f;
				}
			}
			else
			{
				object obj4 = tier - 3;
				bool flag7 = tier == ObedienceTier.Tier3;
				if (!flag7)
				{
					object obj5 = obj4 - 1;
					if (!flag7)
					{
						object obj6 = obj5 - 1;
						if (!flag7)
						{
							bool flag8 = (nint)obj6 != 1;
							delta = 0;
							baseAmount = 0f;
							if (!flag8)
							{
								bool flag9 = arousalLevel == ArousalLevel.Low;
								delta = 10;
								if (!flag9)
								{
									bool flag10 = (nint)arousalLevel != (nint)obj6;
									delta = 10;
									if (!flag10)
									{
										delta = 15;
									}
								}
								baseAmount = 6f;
							}
						}
						else if (arousalLevel == ArousalLevel.Low)
						{
							delta = 4;
							baseAmount = 9f;
						}
						else
						{
							bool flag11 = arousalLevel != ArousalLevel.Mid;
							delta = 8;
							if (!flag11)
							{
								delta = 12;
							}
							baseAmount = 9f;
						}
					}
					else if (arousalLevel == ArousalLevel.Low)
					{
						delta = -10;
						baseAmount = 12f;
					}
					else
					{
						bool flag12 = arousalLevel != ArousalLevel.Mid;
						delta = 5;
						if (!flag12)
						{
							delta = -7;
						}
						baseAmount = 12f;
					}
				}
				else
				{
					if (arousalLevel == ArousalLevel.Low)
					{
						delta = -15;
					}
					else
					{
						bool flag13 = arousalLevel != ArousalLevel.Mid;
						int num2 = 5;
						if (!flag13)
						{
							num2 = -10;
						}
						delta = num2;
					}
					baseAmount = 15f;
				}
			}
			state.ChangeArousal(delta);
			state.AddOrgasm(baseAmount);
			object obj7 = guest.actionState - 2;
			bool flag14 = obj7 == null;
			object obj8 = (flag14 ? 1 : 0) + 2;
			string key;
			if (guest.actionState == GuestActionState.SuckBoob)
			{
				bool flag15 = guest.actionTurnsRemaining < (nint)obj8;
				key = "guest.action.suck_continue";
				if (!flag15)
				{
					key = "guest.action.suck_start";
				}
			}
			else
			{
				bool flag16 = guest.actionTurnsRemaining < (nint)obj8;
				key = "guest.action.grab_continue";
				if (!flag16)
				{
					key = "guest.action.grab_start";
				}
			}
			string format = LangManager.T(key);
			string guestName = GuestController.GetGuestName(guest.slotIndex);
			string text = string.Format(format, guestName);
			SystemLog.Log(text);
			bool flag17 = guest.actionState != GuestActionState.SuckBoob;
			string key2 = "guest.action.grab_dana";
			if (!flag17)
			{
				key2 = "guest.action.suck_dana";
			}
			string format2 = LangManager.T(key2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			object arg2 = default;
			string text2 = string.Format(format2, arg, arg2);
			SystemLog.Log(text2);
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
			if (state.currentDanaPose != DanaPose.C && state.currentDanaPose != DanaPose.C1)
			{
				bool isMasturbating = state.IsMasturbating;
				if (!isMasturbating && state.isInSex == isMasturbating && state.isAfterOrgasm == isMasturbating && state.isInBlowjob == isMasturbating && state.isBlowjobInProgress == isMasturbating && state.isAssShaking == isMasturbating && state.isOrgasming == isMasturbating && state.vibeMeltdown == isMasturbating && state.fingerInserted == isMasturbating)
				{
					_003CDanaResponseSequenceCoroutine_003Ed__25 obj = new _003CDanaResponseSequenceCoroutine_003Ed__25(0);
					obj._003C_003E1__state = 0;
					obj._003C_003E4__this = this;
					obj.state = state;
					Coroutine coroutine = StartCoroutine(obj);
				}
			}
		}

		[IteratorStateMachine(typeof(_003CDanaResponseSequenceCoroutine_003Ed__25))]
		private IEnumerator DanaResponseSequenceCoroutine(GameState state)
		{
			_003CDanaResponseSequenceCoroutine_003Ed__25 obj = new _003CDanaResponseSequenceCoroutine_003Ed__25(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.state = state;
			return obj;
		}

		private bool IsPlayerIdle(PlayerController player)
		{
			//IL_00c9: Expected I4, but got Obj
			if (player != null)
			{
				if ((object)player != null)
				{
					if (player.CurrentPoseName == "Player_stand" && player.CurrentBodyIndex == 4)
					{
						return SingleSlot.NameMatches(player.CurrentArmName, "Arm1");
					}
					return false;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			return true;
		}
	}
}
