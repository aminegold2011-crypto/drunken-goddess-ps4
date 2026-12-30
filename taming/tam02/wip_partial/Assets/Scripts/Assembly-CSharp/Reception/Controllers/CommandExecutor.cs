using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using Reception.Data;
using Reception.UI;
using Reception.Utils;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace Reception.Controllers
{
	public class CommandExecutor : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass104_0
		{
			public CommandExecutor _003C_003E4__this;

			public GameState state;

			public List<string> options;

			internal void _003CCumshotStartCoroutine_003Eb__0(int selected)
			{
				string bodyPart = options[selected];
				IEnumerator routine = _003C_003E4__this.AfterCumshotCoroutine(state, bodyPart);
				Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass105_0
		{
			public CommandExecutor _003C_003E4__this;

			public GameState state;

			internal void _003CAfterCumshotCoroutine_003Eb__0(int selected)
			{
				_003C_003E4__this.OnCumshotContinueChoice(selected, state);
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass112_0
		{
			public bool sequenceDone;

			internal void _003CRefusedMasturbationCoroutine_003Eb__0()
			{
				sequenceDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass115_0
		{
			public bool seqDone;

			internal void _003CStrainFailedMasturbationCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass117_0
		{
			public CommandExecutor _003C_003E4__this;

			public string commandId;

			internal void _003CEnterMasturbationCoroutine_003Eb__0()
			{
				_003C_003E4__this.OnMasturbationTick(commandId);
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass128_0
		{
			public bool sequenceDone;

			internal void _003CRefusedAssShakeCoroutine_003Eb__0()
			{
				sequenceDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass130_0
		{
			public bool seqDone;

			internal void _003CStrainFailedAssShakeCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass139_0
		{
			public bool seqDoneV;

			internal void _003CSnapOutFlowCoroutine_003Eb__0()
			{
				seqDoneV = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass139_1
		{
			public bool seqDone2;

			internal void _003CSnapOutFlowCoroutine_003Eb__1()
			{
				seqDone2 = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass139_2
		{
			public bool seqDone;

			internal void _003CSnapOutFlowCoroutine_003Eb__2()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass142_0
		{
			public GameState state;

			public DanaController dana;

			public bool seqDone;

			internal void _003CParadeRestFlowCoroutine_003Eb__0()
			{
				GameState gameState = state;
				gameState.isParadeRest = true;
				GameState gameState2 = state;
				gameState2.isWorkFocused = false;
				DanaArmSelector.ApplyArm(dana, state);
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass144_0
		{
			public GameState state;

			public DanaController dana;

			public bool seqDone;

			internal void _003CParadeRestStopFlowCoroutine_003Eb__0()
			{
				GameState gameState = state;
				gameState.isParadeRest = false;
				if (state.HasGuestAtCounter())
				{
					GameState gameState2 = state;
					if (!gameState2.isCoveringBoobs && !gameState2.isCoveringAss && !gameState2.isCoveringManko)
					{
						gameState2.isWorkFocused = true;
					}
				}
				DanaArmSelector.ApplyArm(dana, state);
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass146_0
		{
			public GameState state;

			public DanaController dana;

			public bool seqDone;

			internal void _003CMaintainPoseFlowCoroutine_003Eb__0()
			{
				GameState gameState = state;
				gameState.isDisturbed = false;
				dana.ApplyResolvedExpression();
				DanaArmSelector.ApplyArm(dana, state);
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass149_0
		{
			public GameState state;

			public CommandExecutor _003C_003E4__this;

			public DanaController dana;

			public bool seqDone;

			internal unsafe void _003CFellatioAcceptCoroutine_003Eb__0()
			{
				//IL_00f2: Expected I4, but got VT
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A47]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				GameState gameState = state;
				gameState.isInBlowjob = true;
				state.ChangePose(DanaPose.B1);
				_003C_003E4__this.ApplyDanaPose(dana, DanaPose.B1);
				GameState gameState2 = state;
				_003C_003E4__this.ApplyOutfitToDana(gameState2.currentOutfit);
				ObedienceTier tier = state.GetTier();
				GameState gameState3 = state;
				object obj = default;
				(bool, bool, bool) tuple = OutfitCoverRules.DetermineCovering((OutfitState)(int)(&obj), (int)gameState3.currentOutfit, (DanaPose)tier);
				GameState gameState4 = state;
				gameState4.isCoveringBoobs = (byte)(int)tuple != 0;
				GameState gameState5 = state;
				bool isCoveringAss = default;
				gameState5.isCoveringAss = isCoveringAss;
				GameState gameState6 = state;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v212 @ rax_v9 (System.ValueTuple`3<System.Boolean, System.Boolean, System.Boolean>)+2]");
				gameState6.isCoveringManko = false;
				dana.SetArm("Blowjob");
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass151_0
		{
			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			public GameState state;

			internal void _003CShowMyDickStrainChoiceNextFrame_003Eb__0(int selected)
			{
				_003C_003E4__this.OnMyDickStrainChoice(selected, cmd, state);
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass163_0
		{
			public GameState state;

			public CommandExecutor _003C_003E4__this;

			public DanaController dana;

			public bool seqDone;

			internal void _003CFellatioStopCoroutine_003Eb__0()
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A48]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				GameState gameState = state;
				gameState.isInBlowjob = false;
				GameState gameState2 = state;
				gameState2.blowjobCountThisSession = 0;
				state.ChangePose(DanaPose.B);
				_003C_003E4__this.ApplyDanaPoseChangeVisuals(DanaPose.B);
				dana.SetArm("Basic");
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass172_0
		{
			public bool seqDone;

			internal void _003CPlayerMasturbateCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass172_1
		{
			public bool exitDone;

			internal void _003CPlayerMasturbateCoroutine_003Eb__1()
			{
				exitDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass174_0
		{
			public string chosenPart;

			public List<string> options;

			public bool choiceMade;

			public bool cumshotDone;

			public bool exitDone;

			internal void _003CPlayerMasturbateCumshotCoroutine_003Eb__2(int selected)
			{
				string text = options[selected];
				chosenPart = text;
				choiceMade = true;
			}

			internal void _003CPlayerMasturbateCumshotCoroutine_003Eb__0()
			{
				cumshotDone = true;
			}

			internal void _003CPlayerMasturbateCumshotCoroutine_003Eb__1()
			{
				exitDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass34_0
		{
			public bool seqDone;

			internal void _003CStrainFailedCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass37_0
		{
			public bool seqDone;

			internal void _003CPushOutCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass43_0
		{
			public bool seqDone;

			internal void _003CRefusedAnalClenchAfterFartCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass44_0
		{
			public bool seqDone;

			internal void _003CAnalClenchCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass48_0
		{
			public bool seqDone;

			internal void _003CRefusedOrderCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass63_0
		{
			public GameState state;

			public DanaController dana;

			public bool seqDone;

			internal void _003CWorkFocusFlowCoroutine_003Eb__0()
			{
				GameState gameState = state;
				gameState.isWorkFocused = true;
				DanaArmSelector.ApplyArm(dana, state);
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass64_0
		{
			public GameState state;

			public DanaPose targetPose;

			public CommandExecutor _003C_003E4__this;

			public DanaController dana;

			public bool seqDone;

			internal unsafe void _003CPoseChangeFlowCoroutine_003Eb__0()
			{
				//IL_0086: Expected I4, but got VT
				state.ChangePose(targetPose);
				_003C_003E4__this.ApplyDanaPose(dana, targetPose);
				ObedienceTier tier = state.GetTier();
				GameState gameState = state;
				object obj = default;
				(bool, bool, bool) tuple = OutfitCoverRules.DetermineCovering((OutfitState)(int)(&obj), (int)gameState.currentOutfit, (DanaPose)tier);
				GameState gameState2 = state;
				gameState2.isCoveringBoobs = (byte)(int)tuple != 0;
				GameState gameState3 = state;
				bool isCoveringAss = default;
				gameState3.isCoveringAss = isCoveringAss;
				GameState gameState4 = state;
				bool flag = state == null;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v187 @ rax_v6 (System.ValueTuple`3<System.Boolean, System.Boolean, System.Boolean>)+2]");
				gameState4.isCoveringManko = false;
				if (!flag)
				{
					GameState gameState5 = state;
					gameState5.isWorkFocused = false;
				}
				GameState gameState6 = state;
				_003C_003E4__this.ApplyOutfitToDana(gameState6.currentOutfit);
				DanaArmSelector.ApplyArm(dana, state);
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass65_0
		{
			public bool isBoobs;

			public GameState state;

			public bool isManko;

			public DanaController dana;

			public bool seqDone;

			internal void _003CUncoverFlowCoroutine_003Eb__0()
			{
				GameState gameState = state;
				if (!isBoobs)
				{
					if (!isManko)
					{
						gameState.isCoveringAss = false;
					}
					else
					{
						gameState.isCoveringManko = false;
					}
				}
				else
				{
					gameState.isCoveringBoobs = false;
				}
				DanaArmSelector.ApplyArm(dana, state);
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass66_0
		{
			public bool seqDone;

			internal void _003CDeclineBlowjobFlowCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass75_0
		{
			public bool seqDone;

			internal void _003CAllowedTouchCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass81_0
		{
			public bool seqDone;

			internal void _003CSpankCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass93_0
		{
			public bool seqDone;

			internal void _003CVibeOffCoroutine_003Eb__0()
			{
				seqDone = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003CAfterCumshotCoroutine_003Ed__105 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

			public GameState state;

			public string bodyPart;

			private _003C_003Ec__DisplayClass105_0 _003C_003E8__1;

			private DanaController _003Cdana_003E5__2;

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
			public _003CAfterCumshotCoroutine_003Ed__105(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_01d4: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_01c0: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_006e: Expected I4, but got I8
				//IL_05dd: Expected I4, but got Obj
				//IL_0335: Expected VT, but got I4
				//IL_033e: Expected Obj, but got I4
				//IL_03a2: Expected VT, but got I4
				//IL_03ab: Expected Obj, but got I4
				//IL_03d3: Expected VT, but got Ref
				//IL_03db: Expected VT, but got Ref
				//IL_03e4: Expected Obj, but got I4
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						object obj2 = obj - 1;
						if (!flag)
						{
							if ((nint)obj2 == 1)
							{
								_003C_003E1__state = -1;
								if (!(ChoiceUI.Instance != null))
								{
									_003C_003Ec__DisplayClass105_0 obj3 = _003C_003E8__1;
									_003C_003E4__this.OnCumshotContinueChoice(1, obj3.state);
									return false;
								}
								string format = LangManager.T("cumshot.continue_with_remaining");
								string text = string.Format(format, "∞");
								string text2 = LangManager.T("cumshot.stop_sex");
								ChoiceItem[] array = new ChoiceItem[2];
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433BF0");
								if (array != null)
								{
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433BF0");
									_ = 0;
									Action<int> onSelectedCallback = (int selected) =>
									{
										_003C_003E8__1._003C_003E4__this.OnCumshotContinueChoice(selected, _003C_003E8__1.state);
									};
									if ((object)ChoiceUI.Instance != null)
									{
										ChoiceUI.Instance.ShowChoiceItems("cumshot.continue.title", array, onSelectedCallback);
										goto IL_01a3;
									}
								}
								NullReferenceException ex = new NullReferenceException();
								return (byte)(int)ex != 0;
							}
							goto IL_01a3;
						}
					}
					_003C_003E1__state = -1;
					goto IL_05dd;
				}
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass105_0 obj4 = new _003C_003Ec__DisplayClass105_0();
				_003C_003E8__1 = obj4;
				_003C_003Ec__DisplayClass105_0 obj5 = _003C_003E8__1;
				obj5._003C_003E4__this = _003C_003E4__this;
				_003C_003Ec__DisplayClass105_0 obj6 = _003C_003E8__1;
				obj6.state = state;
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				_003Cdana_003E5__2 = danaController;
				PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
				if (!(_003Cdana_003E5__2 != null) || !(playerController != null))
				{
					goto IL_01a3;
				}
				_003C_003Ec__DisplayClass105_0 obj7 = _003C_003E8__1;
				GameState gameState = obj7.state;
				gameState.lastCumshotBodyPart = bodyPart;
				if (bodyPart != "manko")
				{
					Transform transform = playerController.transform;
					Transform transform2 = transform.Find("Player_sex");
					bool flag2 = transform2 != null;
					bool flag3 = !flag2;
					Vector3 vector = (Vector3)0;
					object obj8 = 0;
					if (!flag3)
					{
						_003C_003Ec__DisplayClass105_0 obj9 = _003C_003E8__1;
						GameState gameState2 = obj9.state;
						float sexPoseXOffset = PlayerActionSequencer.GetSexPoseXOffset(gameState2.currentDanaPose);
						bool flag4 = sexPoseXOffset == 0f;
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 0000000180454C5Dh\"");
						vector = (Vector3)0;
						obj8 = 0;
						if (!flag4)
						{
							Vector3 localPosition = transform2.localPosition;
							object obj10 = default;
							transform2.localPosition = (Vector3)(&obj10);
							vector = (Vector3)(&obj10);
							obj8 = 0;
						}
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433420");
					UnityEngine.Object obj11 = default;
					if (obj11 == null)
					{
						goto IL_05dd;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433420");
					_003C_003Ec__DisplayClass105_0 obj12 = _003C_003E8__1;
					GameState gameState3 = obj12.state;
					PlayerActionSequencer playerActionSequencer = default;
					IEnumerator routine = playerActionSequencer.SexCumshotFapCoroutine(gameState3.currentDanaPose);
					Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
					_003C_003E2__current = coroutine;
					_003C_003E1__state = 2;
				}
				else
				{
					playerController.SetBodyIndex(0);
					WaitForSeconds waitForSeconds = new WaitForSeconds(1.5f);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
				}
				goto IL_05fb;
				IL_05dd:
				if ((object)ReceptionSfxManager.Instance != null)
				{
					ReceptionSfxManager.Instance.PlayCumshot();
				}
				_003C_003Ec__DisplayClass105_0 obj13 = _003C_003E8__1;
				_003C_003E4__this.ApplySpermAttachment(obj13.state, _003Cdana_003E5__2, bodyPart);
				_003C_003Ec__DisplayClass105_0 obj14 = _003C_003E8__1;
				GameState gameState4 = obj14.state;
				gameState4.cumshotGauge = 0;
				string key = "cumshot.applied." + bodyPart;
				string text3 = LangManager.T(key);
				SystemLog.Log(text3);
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(4f);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 3;
				goto IL_05fb;
				IL_01a3:
				return false;
				IL_05fb:
				return true;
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
		private sealed class _003CAllowedTouchCoroutine_003Ed__75 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public string commandId;

			public CommandExecutor _003C_003E4__this;

			public GameState state;

			private _003C_003Ec__DisplayClass75_0 _003C_003E8__1;

			public int tier;

			public TouchCategory cat;

			public CommandDefinition cmd;

			private bool _003CisRemove_003E5__2;

			private bool _003CworkDisturbedFired_003E5__3;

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
			public _003CAllowedTouchCoroutine_003Ed__75(int _003C_003E1__state)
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
				//IL_00f0: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_00dc: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_062b: Expected I4, but got Obj
				//IL_0094: Expected I4, but got I8
				//IL_0077: Expected I4, but got I8
				//IL_027c: Expected Obj, but got I4
				//IL_0686: Expected I4, but got Obj
				//IL_0537: Expected F4, but got I4
				bool flag = _003C_003E1__state == 0;
				bool result;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						object obj2 = obj - 1;
						if (!flag)
						{
							bool flag2 = (nint)obj2 != 1;
							result = false;
							if (!flag2)
							{
								_003C_003E1__state = -1;
								result = false;
							}
							goto IL_064a;
						}
						_003C_003E1__state = -1;
						UnityEngine.Object.FindFirstObjectByType<DanaController>()?.ClearTemporaryExpression();
						goto IL_0575;
					}
					_003C_003E1__state = -1;
					goto IL_039a;
				}
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass75_0 obj3 = new _003C_003Ec__DisplayClass75_0();
				_003C_003E8__1 = obj3;
				if (_003CisRemove_003E5__2 = commandId == "touch.dildo_out" || commandId == "touch.vibe_remove")
				{
					if ((object)_003C_003E4__this != null)
					{
						_003C_003E4__this.UpdateAttachedState(commandId, state);
						goto IL_01b2;
					}
				}
				else if ((object)_003C_003E4__this != null)
				{
					goto IL_01b2;
				}
				goto IL_061d;
				IL_01b2:
				_003C_003E4__this.TriggerTouchExpression(commandId, state);
				GameState gameState = state;
				if (state != null)
				{
					object obj4;
					if (!gameState.isWorkFocused)
					{
						obj4 = null;
					}
					else
					{
						float value = UnityEngine.Random.value;
						bool flag3 = 0.25f < value;
						float num = 0.25f - value;
						bool flag4 = num == 0f;
						bool flag5 = !flag3;
						bool flag6 = !flag4;
						obj4 = flag6 & flag5;
					}
					_003CworkDisturbedFired_003E5__3 = (byte)(int)obj4 != 0;
					if (obj4 != null)
					{
						GameState gameState2 = state;
						if (state == null)
						{
							goto IL_061d;
						}
						gameState2.suppressWorkProgressThisTurn = true;
						IEnumerator routine = _003C_003E4__this.WorkDisturbedDelayedTrigger();
						Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
					}
					_003C_003Ec__DisplayClass75_0 obj5 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj5.seqDone = false;
						GameState gameState3 = state;
						if (state != null)
						{
							Action onApplyEffect = () =>
							{
								_003C_003E8__1.seqDone = true;
							};
							if ((object)PlayerActionSequencer.Instance != null)
							{
								PlayerActionSequencer.Instance.PlayTouchSequence(commandId, gameState3.currentDanaPose, onApplyEffect);
								goto IL_039a;
							}
						}
					}
				}
				goto IL_061d;
				IL_061d:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_039a:
				_003C_003Ec__DisplayClass75_0 obj6 = _003C_003E8__1;
				if (_003C_003E8__1 == null)
				{
					goto IL_061d;
				}
				if (!obj6.seqDone)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
				}
				else
				{
					TouchPermission touchPermission = TouchPermissionTable.Get(tier, cat);
					if (touchPermission != TouchPermission.Refused)
					{
						string text = DanaCat(state);
						bool flag7 = touchPermission == TouchPermission.Allowed;
						string text2 = "ok";
						if (!flag7)
						{
							text2 = "cond";
						}
						string baseKey = "dana.touch.accept." + text + "." + text2;
						DanaSay(baseKey, 1);
					}
					if ((object)_003C_003E4__this == null)
					{
						goto IL_061d;
					}
					int num2 = default;
					bool allowed = default;
					_003C_003E4__this.ApplyTouchEffects(cmd, state, cat, num2, allowed);
					if (!_003CisRemove_003E5__2)
					{
						_003C_003E4__this.UpdateAttachedState(commandId, state);
					}
					if ((object)TurnManager.Instance != null)
					{
						CommandDefinition commandDefinition = cmd;
						if (cmd == null)
						{
							goto IL_061d;
						}
						TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
					}
					_003C_003E4__this.LogTouch(cmd, allowed: true);
					if (!_003CworkDisturbedFired_003E5__3)
					{
						goto IL_0575;
					}
					string text3 = LangManager.T("work_disturbed.log");
					SystemLog.Log(text3);
					WaitForSeconds waitForSeconds = new WaitForSeconds(0.5f);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 2;
				}
				goto IL_06ef;
				IL_06ef:
				result = true;
				goto IL_064a;
				IL_064a:
				return result;
				IL_0575:
				if ((object)_003C_003E4__this == null)
				{
					goto IL_061d;
				}
				IEnumerator enumerator = _003C_003E4__this.CheckTouchHead3Coroutine(commandId, state);
				_003C_003E2__current = enumerator;
				_003C_003E1__state = 3;
				goto IL_06ef;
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
		private sealed class _003CAnalBigToggleCoroutine_003Ed__45 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DanaController dana;

			public CommandExecutor _003C_003E4__this;

			private SpriteRenderer _003Csr_003E5__2;

			private int _003Ci_003E5__3;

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
			public _003CAnalBigToggleCoroutine_003Ed__45(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_00f6: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0080: Expected I4, but got I8
				//IL_006c: Expected I4, but got I8
				//IL_0317: Expected I4, but got Obj
				//IL_02fe: Expected VT, but got Ref
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						TweenerCore<Color, Color, ColorOptions> t = _003Csr_003E5__2.DOFade(1f, 0.2f);
						TweenerCore<Color, Color, ColorOptions> t2 = t.SetEase(Ease.InOutSine);
						YieldInstruction yieldInstruction = t2.WaitForCompletion();
						_003C_003E2__current = yieldInstruction;
						_003C_003E1__state = 2;
						return true;
					}
					if ((nint)obj == 1)
					{
						int num = _003Ci_003E5__3 + 1;
						_003Ci_003E5__3 = num;
						_003C_003E1__state = -1;
						goto IL_0336;
					}
				}
				else
				{
					DanaController danaController = dana;
					_003C_003E1__state = -1;
					if ((object)dana != null)
					{
						DanaPoseState danaPoseState = danaController.State;
						if (danaController.State != null && danaPoseState.attachments != null)
						{
							danaPoseState.attachments.Set("Anal_big", active: true);
							if ((object)_003C_003E4__this == null)
							{
								goto IL_0309;
							}
							Transform transform = _003C_003E4__this.FindAttachmentTransform(dana, "Anal_big");
							if (transform != null)
							{
								if ((object)transform == null)
								{
									goto IL_0309;
								}
								SpriteRenderer component = transform.GetComponent<SpriteRenderer>();
								_003Csr_003E5__2 = component;
								if (_003Csr_003E5__2 != null)
								{
									_003Ci_003E5__3 = 0;
									goto IL_0336;
								}
							}
						}
					}
				}
				goto IL_0303;
				IL_0303:
				return false;
				IL_0336:
				if (_003Ci_003E5__3 < 3)
				{
					TweenerCore<Color, Color, ColorOptions> t3 = _003Csr_003E5__2.DOFade(0f, 0.5f);
					TweenerCore<Color, Color, ColorOptions> t4 = t3.SetEase(Ease.InOutSine);
					YieldInstruction yieldInstruction2 = t4.WaitForCompletion();
					_003C_003E2__current = yieldInstruction2;
					_003C_003E1__state = 1;
					return true;
				}
				if ((object)_003Csr_003E5__2 != null)
				{
					Color color = _003Csr_003E5__2.color;
					if ((object)_003Csr_003E5__2 != null)
					{
						float num2 = default;
						_003Csr_003E5__2.color = (Color)(&num2);
						goto IL_0303;
					}
				}
				goto IL_0309;
				IL_0309:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CAnalClenchCoroutine_003Ed__44 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			private _003C_003Ec__DisplayClass44_0 _003C_003E8__1;

			public CommandDefinition cmd;

			public CommandExecutor _003C_003E4__this;

			public bool isStrained;

			private DanaController _003Cdana_003E5__2;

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
			public _003CAnalClenchCoroutine_003Ed__44(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0253: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_023f: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_00ae: Expected I4, but got I8
				//IL_02e4: Expected VT, but got Ref
				//IL_0566: Expected VT, but got I4
				//IL_056f: Expected VT, but got I4
				//IL_058b: Expected I4, but got Obj
				//IL_0078: Expected I4, but got I8
				//IL_0363: Expected VT, but got I4
				//IL_036c: Expected VT, but got I4
				//IL_04a6: Expected VT, but got Ref
				//IL_0182: Expected F4, but got I4
				bool flag = _003C_003E1__state == 0;
				string mouth = default;
				string blush = default;
				string despise = default;
				ExpressionTokens expressionTokens2 = default;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						object obj2 = obj - 1;
						if (!flag)
						{
							if ((nint)obj2 != 1)
							{
								goto IL_01cc;
							}
							GameState gameState = state;
							_003C_003E1__state = -1;
							gameState.analClenchCount = 0;
						}
						else
						{
							GameState gameState2 = state;
							_003C_003E1__state = -1;
							int analClenchCount = gameState2.analClenchCount + 1;
							gameState2.analClenchCount = analClenchCount;
							_003C_003E4__this.ApplyOrderEffects(cmd, state, isStrained);
							GameState gameState3 = state;
							if (gameState3.analClenchCount >= 3)
							{
								GameState gameState4 = state;
								gameState4.fartFaceTurnsLeft = 2;
								GameState gameState5 = state;
								gameState5.fartHasOccurred = true;
							}
							if ((object)TurnManager.Instance != null)
							{
								CommandDefinition commandDefinition = cmd;
								TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
							}
							if (gameState3.analClenchCount >= 3)
							{
								IEnumerator routine = _003C_003E4__this.FartSequenceCoroutine(_003Cdana_003E5__2, state);
								Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
								_003C_003E2__current = coroutine;
								_003C_003E1__state = 3;
								return true;
							}
							_003Cdana_003E5__2.ClearTemporaryExpression();
						}
						_003C_003E4__this.CheckAndTriggerOrgasm();
						goto IL_01cc;
					}
					_003C_003E1__state = -1;
				}
				else
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass44_0 obj3 = new _003C_003Ec__DisplayClass44_0();
					_003C_003E8__1 = obj3;
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					_003Cdana_003E5__2 = danaController;
					if (!(_003Cdana_003E5__2 != null))
					{
						goto IL_01cc;
					}
					ExpressionTokens expressionTokens = new ExpressionTokens("Head1", "3", "6-1", mouth, blush, despise);
					_003Cdana_003E5__2.SetTemporaryExpression((ExpressionTokens)(&expressionTokens2), 60f);
					_003C_003Ec__DisplayClass44_0 obj4 = _003C_003E8__1;
					obj4.seqDone = false;
					bool flag2 = (object)PlayerActionSequencer.Instance == null;
					expressionTokens2 = (ExpressionTokens)0;
					expressionTokens = (ExpressionTokens)0;
					if (!flag2)
					{
						GameState gameState6 = state;
						GameState gameState7 = state;
						Action onApplyEffect = () =>
						{
							_003C_003E8__1.seqDone = true;
						};
						PlayerActionSequencer.Instance.PlayOrderSequence(gameState6.currentDanaPose, gameState7.currentDanaPose, onApplyEffect);
						expressionTokens2 = (ExpressionTokens)0;
						expressionTokens = (ExpressionTokens)0;
					}
				}
				_003C_003Ec__DisplayClass44_0 obj5 = _003C_003E8__1;
				if (!obj5.seqDone)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				string text = DanaCat(state);
				string baseKey = "dana.order.perform." + text;
				DanaSay(baseKey, 1);
				CommandDefinition commandDefinition2 = cmd;
				if (cmd != null)
				{
					string key = "cmd.log." + commandDefinition2.id;
					string text2 = LangManager.T(key);
					SystemLog.Log(text2, 1);
					ExpressionTokens expressionTokens = new ExpressionTokens("Head1", "3", "6-2", mouth, blush, despise);
					if ((object)_003Cdana_003E5__2 != null)
					{
						_003Cdana_003E5__2.SetTemporaryExpression((ExpressionTokens)(&expressionTokens2), 60f);
						if ((object)_003C_003E4__this != null)
						{
							IEnumerator routine2 = _003C_003E4__this.AnalBigToggleCoroutine(_003Cdana_003E5__2);
							Coroutine coroutine2 = _003C_003E4__this.StartCoroutine(routine2);
							_003C_003E2__current = coroutine2;
							_003C_003E1__state = 2;
							return true;
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01cc:
				return false;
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
		private sealed class _003CCheckTouchHead3Coroutine_003Ed__78 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public string commandId;

			public CommandExecutor _003C_003E4__this;

			private DanaController _003Cdana_003E5__2;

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
			public _003CCheckTouchHead3Coroutine_003Ed__78(int _003C_003E1__state)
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
				//IL_001e: Expected I4, but got I8
				//IL_03fc: Expected I4, but got I8
				//IL_01f7: Expected Obj, but got I4
				//IL_0222: Expected Obj, but got I4
				//IL_0258: Expected Obj, but got I4
				//IL_010c: Expected Obj, but got I4
				//IL_0137: Expected Obj, but got I4
				//IL_0162: Expected Obj, but got I4
				//IL_018d: Expected Obj, but got I4
				//IL_01b8: Expected Obj, but got I4
				//IL_04b6: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					GameState gameState = state;
					_003C_003E1__state = -1;
					if (!gameState.isOrgasming && !gameState.isAfterOrgasm)
					{
						DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						_003Cdana_003E5__2 = danaController;
						if (_003Cdana_003E5__2 != null)
						{
							float num;
							if (gameState.currentDanaPose != DanaPose.C)
							{
								if (gameState.currentDanaPose != DanaPose.C1)
								{
									goto IL_01c6;
								}
								bool flag = commandId != "touch.finger_tickle";
								object obj = 0;
								if (flag)
								{
									bool flag2 = commandId != "touch.pussy_lick";
									obj = 0;
									if (flag2)
									{
										bool flag3 = commandId != "touch.dildo_torment";
										obj = 0;
										if (flag3)
										{
											bool flag4 = commandId != "touch.dildo_out";
											obj = 0;
											if (flag4)
											{
												bool flag5 = commandId == "touch.vibe_remove";
												obj = 0;
												if (!flag5)
												{
													goto IL_01c6;
												}
											}
											goto IL_0274;
										}
									}
								}
								num = 0.3f;
							}
							else
							{
								bool flag6 = commandId != "touch.pussy_caress_c";
								object obj = 0;
								if (flag6)
								{
									bool flag7 = commandId != "touch.boobs_caress";
									obj = 0;
									if (flag7)
									{
										bool flag8 = commandId == "touch.nipple_play";
										bool flag9 = !flag8;
										obj = 0;
										if (flag9)
										{
											goto IL_01c6;
										}
									}
								}
								num = 0.2f;
							}
							float value = UnityEngine.Random.value;
							if (num > value)
							{
								goto IL_0274;
							}
						}
					}
				}
				else if (_003C_003E1__state == 1)
				{
					GameState gameState2 = state;
					_003C_003E1__state = -1;
					gameState2.isDisturbed = true;
					_003Cdana_003E5__2.ApplyResolvedExpression();
					_003C_003E4__this.CheckAndTriggerOrgasm();
					return false;
				}
				goto IL_01c6;
				IL_0274:
				ObedienceTier tier = state.GetTier();
				float baseAmount = ((tier > ObedienceTier.Tier2) ? 5f : 15f);
				GameState gameState3 = state;
				if (state != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180405B20");
					if (state != null)
					{
						state.AddOrgasm(baseAmount);
						GameState gameState4 = state;
						if (state != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180405B20");
							string text = LangManager.T("touch.critical");
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object arg = default;
							object arg2 = default;
							string text2 = $" (+{arg}, {arg2}/100)";
							string text3 = text + text2;
							SystemLog.Log(text3);
							WaitForSeconds waitForSeconds = new WaitForSeconds(1.5f);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01c6:
				return false;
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
		private sealed class _003CCumshotSequenceCoroutine_003Ed__161 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public GuestGameState guest;

			public DanaController dana;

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
			public _003CCumshotSequenceCoroutine_003Ed__161(int _003C_003E1__state)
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
				//IL_0476: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_03fe: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_0386: Expected I4, but got I8
				//IL_0048: Unknown result type (might be due to invalid IL or missing references)
				//IL_004d: Expected Obj, but got Unknown
				//IL_030e: Expected I4, but got I8
				//IL_0097: Expected I4, but got I8
				//IL_0501: Expected I4, but got Obj
				//IL_019a: Expected Obj, but got I4
				bool flag = _003C_003E1__state == 0;
				bool flag3;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						object obj2 = obj - 1;
						if (!flag)
						{
							object obj3 = obj2 - 1;
							if (!flag)
							{
								if ((nint)obj3 != 1)
								{
									return false;
								}
								GameState gameState = state;
								_003C_003E1__state = -1;
								if (state != null)
								{
									gameState.isInBlowjob = false;
									GameState gameState2 = state;
									if (state != null)
									{
										gameState2.blowjobCountThisSession = 0;
										if (guest != null)
										{
											GuestGameState guestGameState = guest;
											guestGameState.blowjobCount = 0;
										}
										if ((object)dana != null)
										{
											dana.SetArm("Basic");
											GuestController guestController = UnityEngine.Object.FindFirstObjectByType<GuestController>();
											bool flag2 = guest == null;
											flag3 = false;
											if (!flag2)
											{
												GuestGameState guestGameState2 = guest;
												object obj4 = guestGameState2.actionState - 3;
												bool flag4 = obj4 == null;
												bool flag5 = guestGameState2.actionState != GuestActionState.MyDick;
												flag3 = flag4;
												if (!flag5)
												{
													guestGameState2.actionState = GuestActionState.None;
													bool flag6 = (object)guestController == null;
													flag3 = flag4;
													if (!flag6)
													{
														GuestGameState guestGameState3 = guest;
														if (guest != null)
														{
															guestController.SetStep3Variant(guestGameState3.slotIndex, "M");
															GuestGameState guestGameState4 = guest;
															if (guest != null)
															{
																guestController.SetGuestBareta(guestGameState4.slotIndex);
																flag3 = flag4;
																goto IL_053f;
															}
														}
														goto IL_04f3;
													}
												}
											}
											goto IL_053f;
										}
									}
								}
								goto IL_04f3;
							}
							_003C_003E1__state = -1;
							string text = LangManager.T("fellatio.cumshot.finish");
							SystemLog.Log(text);
							if ((object)DanaVoiceManager.Instance != null)
							{
								DanaVoiceManager.Instance.PlayVoice("fellatio.cumshot.finish");
							}
							WaitForSeconds waitForSeconds = new WaitForSeconds(4f);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 4;
							return true;
						}
						_003C_003E1__state = -1;
						string text2 = LangManager.T("fellatio.cumshot.swallowed");
						SystemLog.Log(text2);
						if ((object)DanaVoiceManager.Instance != null)
						{
							DanaVoiceManager.Instance.PlayVoice("fellatio.cumshot.swallowed");
						}
						WaitForSeconds waitForSeconds2 = new WaitForSeconds(3f);
						_003C_003E2__current = waitForSeconds2;
						_003C_003E1__state = 3;
						return true;
					}
					_003C_003E1__state = -1;
					string text3 = LangManager.T("fellatio.cumshot.gulp");
					SystemLog.Log(text3);
					if ((object)DanaVoiceManager.Instance != null)
					{
						DanaVoiceManager.Instance.PlayVoice("fellatio.cumshot.gulp");
					}
					WaitForSeconds waitForSeconds3 = new WaitForSeconds(3f);
					_003C_003E2__current = waitForSeconds3;
					_003C_003E1__state = 2;
					return true;
				}
				_003C_003E1__state = -1;
				if ((object)ReceptionSfxManager.Instance != null)
				{
					ReceptionSfxManager.Instance.PlayCumshot();
				}
				string text4 = LangManager.T("fellatio.cumshot.shot");
				SystemLog.Log(text4);
				if ((object)DanaVoiceManager.Instance != null)
				{
					DanaVoiceManager.Instance.PlayVoice("fellatio.cumshot.shot");
				}
				WaitForSeconds waitForSeconds4 = new WaitForSeconds(3f);
				_003C_003E2__current = waitForSeconds4;
				_003C_003E1__state = 1;
				return true;
				IL_053f:
				if ((object)TurnManager.Instance != null)
				{
					TurnManager.Instance.EndTurn(7f);
				}
				if (flag3 && guest != null)
				{
					GuestGameState guestGameState5 = guest;
					guestGameState5.pendingReturnAfterMyDick = true;
				}
				return false;
				IL_04f3:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CCumshotStartCoroutine_003Ed__104 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

			public GameState state;

			private _003C_003Ec__DisplayClass104_0 _003C_003E8__1;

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
			public _003CCumshotStartCoroutine_003Ed__104(int _003C_003E1__state)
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
				//IL_0366: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0079: Expected I4, but got I8
				//IL_0052: Expected I4, but got I8
				//IL_04c4: Expected I4, but got Obj
				//IL_024d: Expected Obj, but got I
				//IL_02af: Expected Obj, but got I4
				//IL_02e8: Expected Obj, but got I4
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj == 1)
						{
							_003C_003E1__state = -1;
							return false;
						}
					}
					else
					{
						_003C_003Ec__DisplayClass104_0 obj2 = _003C_003E8__1;
						_003C_003E1__state = -1;
						List<string> cumshotOptions = _003C_003E4__this.GetCumshotOptions(obj2.state);
						obj2.options = cumshotOptions;
						_003C_003Ec__DisplayClass104_0 obj3 = _003C_003E8__1;
						List<string> list = obj3.options;
						if (list._size != 0)
						{
							bool flag2 = ChoiceUI.Instance != null;
							_003C_003Ec__DisplayClass104_0 obj4 = _003C_003E8__1;
							if (!flag2)
							{
								string bodyPart = obj4.options[0];
								IEnumerator routine = _003C_003E4__this.AfterCumshotCoroutine(obj4.state, bodyPart);
								Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
								_003C_003E2__current = coroutine;
								_003C_003E1__state = 2;
								goto IL_04fe;
							}
							List<string> list2 = obj4.options;
							ChoiceItem[] array = new ChoiceItem[list2._size];
							_003C_003Ec__DisplayClass104_0 obj5 = _003C_003E8__1;
							int num = 0;
							int num2 = 0;
							while (true)
							{
								List<string> list3 = obj5.options;
								object obj6 = _003C_003E8__1;
								if (num2 < list3._size)
								{
									if (_003C_003E8__1 == null)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v170 @ rsi_v11 (System.Object)+20]");
									if ((nint)0 == 0)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v170 @ rsi_v11 (System.Object)+20]");
									string text = ((List<string>)0)[num];
									string key = "cumshot.choice." + text;
									string text2 = LangManager.T(key);
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433BF0");
									if (array == null)
									{
										break;
									}
									object obj7 = num + 2;
									object obj8 = obj7 + obj7;
									_ = 0;
									obj5 = _003C_003E8__1;
									num++;
									object obj9 = 0;
									num2 = num;
									continue;
								}
								Action<int> onSelectedCallback = (int selected) =>
								{
									string bodyPart2 = _003C_003E8__1.options[selected];
									IEnumerator routine2 = _003C_003E8__1._003C_003E4__this.AfterCumshotCoroutine(_003C_003E8__1.state, bodyPart2);
									Coroutine coroutine2 = _003C_003E8__1._003C_003E4__this.StartCoroutine(routine2);
								};
								ChoiceUI.Instance.ShowChoiceItems("cumshot.choice.title", array, onSelectedCallback);
								return false;
							}
							NullReferenceException ex = new NullReferenceException();
							return (byte)(int)ex != 0;
						}
						Debug.LogWarning("[Cumshot] No options.");
					}
					return false;
				}
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass104_0 obj10 = new _003C_003Ec__DisplayClass104_0();
				_003C_003E8__1 = obj10;
				_003C_003Ec__DisplayClass104_0 obj11 = _003C_003E8__1;
				obj11._003C_003E4__this = _003C_003E4__this;
				_003C_003Ec__DisplayClass104_0 obj12 = _003C_003E8__1;
				obj12.state = state;
				PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
				if (OngoingCommandRunner.Instance != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
					object obj13 = default;
					if (obj13 != null)
					{
						OngoingCommandRunner.Instance.Stop();
					}
				}
				if (playerController != null)
				{
					playerController.StopBodyAlternation();
				}
				string text3 = LangManager.T("cumshot.imminent");
				SystemLog.Log(text3);
				WaitForSeconds waitForSeconds = new WaitForSeconds(0.5f);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				goto IL_04fe;
				IL_04fe:
				return true;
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
		private sealed class _003CDeclineBlowjobFlowCoroutine_003Ed__66 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			private _003C_003Ec__DisplayClass66_0 _003C_003E8__1;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			public bool isStrained;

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
			public _003CDeclineBlowjobFlowCoroutine_003Ed__66(int _003C_003E1__state)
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
				//IL_00f8: Expected I4, but got I8
				//IL_01f6: Expected I4, but got Obj
				//IL_01bf: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass66_0 obj = new _003C_003Ec__DisplayClass66_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass66_0 obj2 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj2.seqDone = false;
						GameState gameState = state;
						if (state != null)
						{
							Action onApplyEffect = () =>
							{
								_003C_003E8__1.seqDone = true;
							};
							if ((object)PlayerActionSequencer.Instance != null)
							{
								PlayerActionSequencer.Instance.PlayOrderSequence(gameState.currentDanaPose, gameState.currentDanaPose, onApplyEffect);
								goto IL_0241;
							}
						}
					}
					goto IL_01e8;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_01da;
				}
				_003C_003E1__state = -1;
				goto IL_0241;
				IL_0241:
				_003C_003Ec__DisplayClass66_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj3.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if ((object)_003C_003E4__this != null)
					{
						_003C_003E4__this.ApplyOrderEffects(cmd, state, isStrained);
						if ((object)TurnManager.Instance != null)
						{
							CommandDefinition commandDefinition = cmd;
							if (cmd == null)
							{
								goto IL_01e8;
							}
							TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
						}
						_003C_003E4__this.LogCommand(cmd);
						goto IL_01da;
					}
				}
				goto IL_01e8;
				IL_01e8:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01da:
				return false;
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
		private sealed class _003CDoOneFellatioCoroutine_003Ed__157 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public DanaController dana;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			private GuestGameState _003Cguest_003E5__2;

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
			public _003CDoOneFellatioCoroutine_003Ed__157(int _003C_003E1__state)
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
				//IL_017a: Expected I4, but got I8
				//IL_0043: Expected Obj, but got I4
				//IL_00d6: Expected I4, but got I8
				//IL_0080: Expected I4, but got I8
				//IL_0610: Expected I4, but got Obj
				//IL_03c2: Expected Obj, but got I4
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A53]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj != 1)
						{
							goto IL_00a8;
						}
						_003C_003E1__state = -1;
					}
					else
					{
						bool flag2 = _003Cguest_003E5__2 == null;
						_003C_003E1__state = -1;
						if (!flag2)
						{
							GuestGameState guestGameState = _003Cguest_003E5__2;
							if (guestGameState.blowjobCount >= 3)
							{
								IEnumerator routine = _003C_003E4__this.CumshotSequenceCoroutine(dana, state, guestGameState);
								Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
								_003C_003E2__current = coroutine;
								_003C_003E1__state = 2;
								goto IL_0680;
							}
						}
					}
					GameState gameState = state;
					gameState.isBlowjobInProgress = false;
					_003C_003E4__this.CheckAndTriggerOrgasm();
					goto IL_00a8;
				}
				GameState gameState2 = state;
				_003C_003E1__state = -1;
				gameState2.isBlowjobInProgress = true;
				if ((object)ReceptionSfxManager.Instance != null)
				{
					ReceptionSfxManager.Instance.PlayFellatioRound();
				}
				GameState gameState3 = state;
				gameState3.isInBlowjob = true;
				dana.SetArm("Blowjob");
				dana.SetHead("Head3");
				GuestGameState guestGameState2 = _003C_003E4__this.FindBlowjobTargetGuest(state);
				_003Cguest_003E5__2 = guestGameState2;
				GameState gameState4 = state;
				int blowjobCountThisSession = gameState4.blowjobCountThisSession + 1;
				gameState4.blowjobCountThisSession = blowjobCountThisSession;
				GameState gameState5 = state;
				int num = gameState5.blowjobCountThisSession;
				float period;
				if (gameState5.blowjobCountThisSession == 1)
				{
					period = 1f;
				}
				else
				{
					period = ((gameState5.blowjobCountThisSession == 2) ? 0.6f : 0.3f);
				}
				if (_003Cguest_003E5__2 != null)
				{
					GuestGameState guestGameState3 = _003Cguest_003E5__2;
					int blowjobCount = guestGameState3.blowjobCount + 1;
					guestGameState3.blowjobCount = blowjobCount;
					if (_003Cguest_003E5__2 != null)
					{
						GuestGameState guestGameState4 = _003Cguest_003E5__2;
						num = guestGameState4.blowjobCount;
					}
				}
				string text = DanaCat(state);
				string baseKey = "dana.order.perform." + text;
				DanaSay(baseKey, 1);
				CommandDefinition commandDefinition = cmd;
				if (cmd != null)
				{
					string key = "cmd.log." + commandDefinition.id;
					string arg = LangManager.T(key);
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg2 = default;
					string text2 = $"{arg} ({arg2}/3)";
					SystemLog.Log(text2, 1);
					object obj2 = num - 1;
					if ((nint)obj2 <= 2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg3 = default;
						string key2 = $"fellatio.round.{arg3}";
						string text3 = LangManager.T(key2);
						SystemLog.Log(text3);
					}
					GameState gameState6 = state;
					if (!gameState6.isAssShaking && !gameState6.isInSex && (object)TurnManager.Instance != null)
					{
						TurnManager.Instance.EndTurn(15f);
					}
					state.ChangeArousal(3);
					state.AddExp(10);
					bool flag3 = (nint)_003Cguest_003E5__2 < 0;
					if (_003Cguest_003E5__2 != null)
					{
						GuestGameState guestGameState5 = _003Cguest_003E5__2;
						int num2 = guestGameState5.guestCumshotGauge + 35;
						if (!flag3)
						{
							if (num2 > 100)
							{
								num2 = 100;
							}
						}
						else
						{
							num2 = 0;
						}
						guestGameState5.guestCumshotGauge = num2;
					}
					IEnumerator routine2 = _003C_003E4__this.HeadAlternationCoroutine(dana, period, 5f);
					Coroutine coroutine2 = _003C_003E4__this.StartCoroutine(routine2);
					_003C_003E2__current = coroutine2;
					_003C_003E1__state = 1;
					goto IL_0680;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0680:
				return true;
				IL_00a8:
				return false;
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
		private sealed class _003CDoOneFellatioCoroutineWithLog_003Ed__156 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

			public GameState state;

			public CommandDefinition cmd;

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
			public _003CDoOneFellatioCoroutineWithLog_003Ed__156(int _003C_003E1__state)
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
				//IL_00e5: Expected I4, but got I8
				//IL_00f8: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					if (danaController != null)
					{
						if ((object)_003C_003E4__this != null)
						{
							IEnumerator routine = _003C_003E4__this.DoOneFellatioCoroutine(state, danaController, cmd);
							Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
							_003C_003E2__current = coroutine;
							_003C_003E1__state = 1;
							return true;
						}
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
				}
				return false;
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
		private sealed class _003CEnterAssShakeCoroutine_003Ed__132 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandDefinition cmd;

			public CommandExecutor _003C_003E4__this;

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
			public _003CEnterAssShakeCoroutine_003Ed__132(int _003C_003E1__state)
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
				//IL_02ed: Expected I4, but got I8
				//IL_0300: Expected I4, but got Obj
				//IL_0145: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					GameStateManager gameStateManager = GameStateManager.Instance;
					bool flag = (object)GameStateManager.Instance == null;
					GameState gameState = (GameState)(object)GameStateManager.Instance;
					if (!flag)
					{
						gameState = gameStateManager.State;
					}
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					if (gameState != null && danaController != null)
					{
						string text = DanaCat(gameState);
						string baseKey = "dana.order.perform." + text;
						DanaSay(baseKey, 1);
						CommandDefinition commandDefinition = cmd;
						if (cmd != null)
						{
							string key = "cmd.log." + commandDefinition.id;
							string text2 = LangManager.T(key);
							SystemLog.Log(text2, 1);
							if ((object)TurnManager.Instance != null)
							{
								CommandDefinition commandDefinition2 = cmd;
								if (cmd == null)
								{
									goto IL_02f2;
								}
								TurnManager.Instance.EndTurn(commandDefinition2.costSeconds);
							}
							gameState.isAssShaking = true;
							if ((object)_003C_003E4__this != null)
							{
								string sitaToken = _003C_003E4__this.GetSitaToken(gameState.currentOutfit);
								if ((object)danaController != null)
								{
									DanaPoseState danaPoseState = danaController.State;
									if (danaController.State != null && danaPoseState.spermOnDress != null)
									{
										string name = "ShakeAss1_" + sitaToken;
										danaPoseState.spermOnDress.Set(name, active: true);
									}
									if ((object)OngoingCommandRunner.Instance != null)
									{
										Action onTick = () =>
										{
											_003C_003E4__this.OnAssShakeTick();
										};
										OngoingCommandRunner.Instance.StartOngoing("order.ass_shake", onTick);
									}
									UnityEngine.Object.FindFirstObjectByType<CommandBox>()?.RefreshMainMenuIfShown();
									_003C_003E2__current = null;
									_003C_003E1__state = 1;
									return true;
								}
							}
						}
						goto IL_02f2;
					}
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
				}
				return false;
				IL_02f2:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CEnterMasturbationCoroutine_003Ed__117 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

			public string commandId;

			public CommandDefinition cmd;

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
			public _003CEnterMasturbationCoroutine_003Ed__117(int _003C_003E1__state)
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
				//IL_039c: Expected I4, but got I8
				//IL_03af: Expected I4, but got Obj
				//IL_0265: Expected I4, but got Obj
				//IL_0256: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass117_0 CS_0024_003C_003E8__locals9 = new _003C_003Ec__DisplayClass117_0();
					if (CS_0024_003C_003E8__locals9 != null)
					{
						CS_0024_003C_003E8__locals9._003C_003E4__this = _003C_003E4__this;
						CS_0024_003C_003E8__locals9.commandId = commandId;
						GameStateManager gameStateManager = GameStateManager.Instance;
						bool flag = (object)GameStateManager.Instance == null;
						GameState gameState = (GameState)(object)GameStateManager.Instance;
						if (!flag)
						{
							gameState = gameStateManager.State;
						}
						DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						if (gameState == null || !(danaController != null))
						{
							goto IL_0401;
						}
						string text = DanaCat(gameState);
						string baseKey = "dana.order.perform." + text;
						DanaSay(baseKey, 1);
						string key = "cmd.log." + CS_0024_003C_003E8__locals9.commandId;
						string text2 = LangManager.T(key);
						if (text2 != null)
						{
							bool flag2 = text2.StartsWith("[");
							bool flag3 = !flag2;
							string text3 = text2;
							if (!flag3)
							{
								CommandDefinition commandDefinition = cmd;
								if (cmd == null)
								{
									goto IL_03a1;
								}
								string text4 = LangManager.T(commandDefinition.labelKey);
								text3 = text4;
							}
							SystemLog.Log(text3, 1);
							if ((object)_003C_003E4__this != null)
							{
								MasturbationType masturbationType = _003C_003E4__this.GetMasturbationType(CS_0024_003C_003E8__locals9.commandId, gameState);
								gameState.currentMasturbation = masturbationType;
								_003C_003E4__this.ClearCoverForMasturbation(CS_0024_003C_003E8__locals9.commandId, gameState);
								gameState.isWorkFocused = false;
								DanaArmSelector.ApplyArm(danaController, gameState);
								if ((object)TurnManager.Instance != null)
								{
									CommandDefinition commandDefinition2 = cmd;
									if (cmd == null)
									{
										goto IL_03a1;
									}
									TurnManager.Instance.EndTurn(commandDefinition2.costSeconds);
								}
								object obj = default;
								object arg = (MasturbationType)obj;
								bool flag4 = danaController != null;
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								if ((object)danaController == null || danaController.State != null)
								{
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								object arg2 = default;
								object arg3 = default;
								string message = $"[Masturbation] type={arg}, dana={arg2}, armSlot={arg3}";
								Debug.Log(message);
								if ((object)OngoingCommandRunner.Instance != null)
								{
									Action onTick = () =>
									{
										CS_0024_003C_003E8__locals9._003C_003E4__this.OnMasturbationTick(CS_0024_003C_003E8__locals9.commandId);
									};
									OngoingCommandRunner.Instance.StartOngoing(CS_0024_003C_003E8__locals9.commandId, onTick);
								}
								UnityEngine.Object.FindFirstObjectByType<CommandBox>()?.RefreshMainMenuIfShown();
								_003C_003E2__current = null;
								_003C_003E1__state = 1;
								return true;
							}
						}
					}
					goto IL_03a1;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
				}
				goto IL_0401;
				IL_03a1:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0401:
				return false;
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
		private sealed class _003CEnterSexCoroutine_003Ed__101 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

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
			public _003CEnterSexCoroutine_003Ed__101(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_03f0: Expected I4, but got I8
				//IL_04b7: Expected I4, but got Obj
				//IL_0302: Expected F4, but got I4
				//IL_034b: Expected VT, but got Ref
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (PlayerActionSequencer.Instance != null)
					{
						if (state != null)
						{
							if (state.IsMasturbating)
							{
								GameState gameState = state;
								if (state == null)
								{
									goto IL_04a9;
								}
								gameState.currentMasturbation = MasturbationType.None;
								if (OngoingCommandRunner.Instance != null)
								{
									if ((object)OngoingCommandRunner.Instance == null)
									{
										goto IL_04a9;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
									object obj = default;
									if (obj != null)
									{
										OngoingCommandRunner.Instance.Stop();
									}
								}
							}
							GameState gameState2 = state;
							if (state != null)
							{
								if (gameState2.isAssShaking)
								{
									gameState2.isAssShaking = false;
									if (OngoingCommandRunner.Instance != null)
									{
										if ((object)OngoingCommandRunner.Instance == null)
										{
											goto IL_04a9;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
										object obj2 = default;
										if (obj2 != null)
										{
											OngoingCommandRunner.Instance.Stop();
										}
									}
								}
								GameState gameState3 = state;
								if (state != null)
								{
									gameState3.isInSex = true;
									GameState gameState4 = state;
									if (state != null)
									{
										gameState4.currentSexTempo = SexTempo.Slow;
										DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
										if (state != null)
										{
											ObedienceCategory category = state.GetCategory();
											SubmissionLevel sub = ExpressionResolver.ConvertCategory(category);
											GameState gameState5 = state;
											if (state != null)
											{
												ArousalLevel arousalLevel = ExpressionResolver.GetArousalLevel(gameState5.arousal);
												if ((object)danaController != null)
												{
													ExpressionTokens tokens_Inserted = ExpressionResolver.GetTokens_Inserted(sub, arousalLevel);
													object obj3 = default;
													danaController.SetTemporaryExpression((ExpressionTokens)(&obj3), 3f);
												}
												if ((object)_003C_003E4__this != null)
												{
													IEnumerator routine = _003C_003E4__this.EnterSexVisualCoroutine(state);
													Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
													_003C_003E2__current = coroutine;
													_003C_003E1__state = 1;
													return true;
												}
											}
										}
									}
								}
							}
						}
						goto IL_04a9;
					}
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if ((object)TurnManager.Instance != null)
					{
						TurnManager.Instance.EndTurn(7f);
					}
					string text = LangManager.T("cmd.log.touch.sex");
					SystemLog.Log(text, 1);
					if ((object)OngoingCommandRunner.Instance != null)
					{
						Action onTick = () =>
						{
							_003C_003E4__this.OnSexTick();
						};
						OngoingCommandRunner.Instance.StartOngoing("touch.sex", onTick);
					}
					UnityEngine.Object.FindFirstObjectByType<CommandBox>()?.RefreshMainMenuIfShown();
				}
				return false;
				IL_04a9:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CEnterSexVisualCoroutine_003Ed__102 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			private PlayerActionSequencer _003Cseq_003E5__2;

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
			public _003CEnterSexVisualCoroutine_003Ed__102(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_0251: Expected I4, but got I8
				//IL_02c9: Expected I4, but got Obj
				//IL_01d1: Expected VT, but got Ref
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
					if (playerController != null)
					{
						_003Cseq_003E5__2 = PlayerActionSequencer.Instance;
						if (_003Cseq_003E5__2 != null)
						{
							if ((object)_003Cseq_003E5__2 == null)
							{
								goto IL_02bb;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180482B60");
						}
						if ((object)playerController != null)
						{
							playerController.SetPose("Player_sex");
							Transform transform = playerController.transform;
							if ((object)transform != null)
							{
								Transform transform2 = transform.Find("Player_sex");
								if (transform2 != null)
								{
									GameState gameState = state;
									if (state == null)
									{
										goto IL_02bb;
									}
									float sexPoseXOffset = PlayerActionSequencer.GetSexPoseXOffset(gameState.currentDanaPose);
									bool flag = sexPoseXOffset == 0f;
									Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 000000018045831Eh\"");
									if (!flag)
									{
										if ((object)transform2 == null)
										{
											goto IL_02bb;
										}
										Vector3 localPosition = transform2.localPosition;
										object obj = default;
										transform2.localPosition = (Vector3)(&obj);
									}
								}
								playerController.StartBodyAlternation();
								WaitForSeconds waitForSeconds = new WaitForSeconds(0.5f);
								_003C_003E2__current = waitForSeconds;
								_003C_003E1__state = 1;
								return true;
							}
						}
						goto IL_02bb;
					}
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if (_003Cseq_003E5__2 != null)
					{
						if ((object)_003Cseq_003E5__2 == null)
						{
							goto IL_02bb;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180482B60");
					}
				}
				return false;
				IL_02bb:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CFartSequenceCoroutine_003Ed__46 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DanaController dana;

			public CommandExecutor _003C_003E4__this;

			public GameState state;

			private Transform _003Cfart_003E5__2;

			private SpriteRenderer _003Csr_003E5__3;

			private Vector3 _003CorigPos_003E5__4;

			private Vector3 _003CorigScale_003E5__5;

			private Color _003Cc_003E5__6;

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
			public _003CFartSequenceCoroutine_003Ed__46(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_001e: Expected I4, but got I8
				//IL_03de: Expected I4, but got I8
				//IL_0422: Expected VT, but got Ref
				//IL_0437: Expected VT, but got Ref
				//IL_0451: Expected VT, but got Ref
				//IL_04bd: Expected Obj, but got I4
				//IL_04c9: Expected Obj, but got I4
				//IL_0156: Expected VT, but got F4
				//IL_05d9: Expected I4, but got Obj
				//IL_0183: Expected VT, but got F4
				//IL_01b0: Expected VT, but got F4
				//IL_01ca: Expected VT, but got Ref
				//IL_0562: Unknown result type (might be due to invalid IL or missing references)
				//IL_0567: Expected Obj, but got Unknown
				//IL_0552: Expected F4, but got I4
				//IL_020d: Expected F4, but got I4
				//IL_0265: Expected VT, but got Ref
				//IL_0342: Expected VT, but got Ref
				Vector3 vector = default;
				if (_003C_003E1__state == 0)
				{
					DanaController danaController = dana;
					_003C_003E1__state = -1;
					if ((object)dana != null)
					{
						DanaPoseState danaPoseState = danaController.State;
						if (danaController.State != null && danaPoseState.attachments != null)
						{
							danaPoseState.attachments.Set("Fart", active: true);
							Transform transform = _003C_003E4__this.FindAttachmentTransform(dana, "Fart");
							_003Cfart_003E5__2 = transform;
							if (_003Cfart_003E5__2 != null)
							{
								SpriteRenderer component = _003Cfart_003E5__2.GetComponent<SpriteRenderer>();
								_003Csr_003E5__3 = component;
								if (_003Csr_003E5__3 != null)
								{
									Vector3 localPosition = _003Cfart_003E5__2.localPosition;
									_003CorigPos_003E5__4 = (Vector3)localPosition.x;
									_ = localPosition.z;
									Vector3 localScale = _003Cfart_003E5__2.localScale;
									_003CorigScale_003E5__5 = (Vector3)localScale.x;
									_ = localScale.z;
									_003Cc_003E5__6 = (Color)_003Csr_003E5__3.color.r;
									_ = 0;
									_003Csr_003E5__3.color = (Color)(&vector);
									ObedienceCategory category = state.GetCategory();
									SubmissionLevel sub = ExpressionResolver.ConvertCategory(category);
									GameState gameState = state;
									ArousalLevel arousalLevel = ExpressionResolver.GetArousalLevel(gameState.arousal);
									GameState gameState2 = state;
									OrgasmStage orgasmStage = ExpressionResolver.GetOrgasmStage(gameState2.orgasm);
									OrgasmStage orgasm = default;
									ExpressionTokens tokens_B = ExpressionResolver.GetTokens_B2(B2Context.Fart, sub, arousalLevel, orgasm);
									object obj = default;
									dana.SetTemporaryExpression((ExpressionTokens)(&obj), 2f);
									DG.Tweening.Sequence sequence = DOTween.Sequence();
									TweenerCore<Color, Color, ColorOptions> t = _003Csr_003E5__3.DOFade(1f, 1f);
									DG.Tweening.Sequence sequence2 = sequence.Append(t);
									TweenerCore<Color, Color, ColorOptions> t2 = _003Csr_003E5__3.DOFade(0f, 1f);
									DG.Tweening.Sequence sequence3 = sequence.Append(t2);
									float endValue = (float)_003CorigPos_003E5__4 + 0.5f;
									TweenerCore<Vector3, Vector3, VectorOptions> t3 = _003Cfart_003E5__2.DOLocalMoveX(endValue, 2f);
									TweenerCore<Vector3, Vector3, VectorOptions> t4 = t3.SetEase(Ease.Linear);
									DG.Tweening.Sequence sequence4 = sequence.Join(t4);
									TweenerCore<Vector3, Vector3, VectorOptions> t5 = _003Cfart_003E5__2.DOScale((Vector3)(&vector), 2f);
									TweenerCore<Vector3, Vector3, VectorOptions> t6 = t5.SetEase(Ease.Linear);
									DG.Tweening.Sequence sequence5 = sequence.Join(t6);
									YieldInstruction yieldInstruction = sequence.WaitForCompletion();
									_003C_003E2__current = yieldInstruction;
									_003C_003E1__state = 1;
									return true;
								}
							}
						}
					}
				}
				else if (_003C_003E1__state == 1)
				{
					DanaController danaController2 = dana;
					_003C_003E1__state = -1;
					DanaPoseState danaPoseState2 = danaController2.State;
					danaPoseState2.attachments.Set("Fart", active: false);
					_003Cfart_003E5__2.localPosition = (Vector3)(&vector);
					_003Cfart_003E5__2.localScale = (Vector3)(&vector);
					_ = 1065353216;
					_003Csr_003E5__3.color = (Color)(&vector);
					string text = LangManager.T("anal_clench.fart");
					SystemLog.Log(text);
					state.AddExp(30);
					state.MarkLewdAct();
					GameState gameState3 = state;
					GuestGameState[] guests = gameState3.guests;
					object obj2 = 0;
					object obj3 = 0;
					while ((nint)obj3 < guests.Length)
					{
						if ((nint)obj2 < guests.Length)
						{
							GuestGameState guestGameState = guests[obj2];
							if (guestGameState.isOccupied)
							{
								int num = UnityEngine.Random.Range(3, 21);
								state.RaiseSuspicion(guestGameState, num);
							}
							obj2++;
							obj3 = obj2;
							continue;
						}
						IndexOutOfRangeException ex = new IndexOutOfRangeException();
						return (byte)(int)ex != 0;
					}
					GameState gameState4 = state;
					gameState4.fartAftermathPending = true;
				}
				return false;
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
		private sealed class _003CFellatioAcceptCoroutine_003Ed__149 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

			private _003C_003Ec__DisplayClass149_0 _003C_003E8__1;

			public CommandDefinition cmd;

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
			public _003CFellatioAcceptCoroutine_003Ed__149(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_007a: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_07c6: Expected I4, but got Obj
				//IL_0066: Expected I4, but got I8
				//IL_0052: Expected I4, but got I8
				//IL_0712: Expected F4, but got I4
				//IL_0202: Expected Obj, but got I4
				//IL_02ac: Expected Obj, but got I4
				//IL_02fe: Expected Obj, but got I4
				//IL_0323: Expected Obj, but got I4
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj == 1)
						{
							_003C_003E1__state = -1;
						}
						goto IL_07e5;
					}
					_003C_003E1__state = -1;
					goto IL_07f3;
				}
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass149_0 obj2 = new _003C_003Ec__DisplayClass149_0();
				_003C_003E8__1 = obj2;
				_003C_003Ec__DisplayClass149_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					obj3.state = state;
					_003C_003Ec__DisplayClass149_0 obj4 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj4._003C_003E4__this = _003C_003E4__this;
						_003C_003Ec__DisplayClass149_0 obj5 = _003C_003E8__1;
						DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						if (_003C_003E8__1 != null)
						{
							obj5.dana = dana;
							_003C_003Ec__DisplayClass149_0 obj6 = _003C_003E8__1;
							if (_003C_003E8__1 != null)
							{
								if (!(obj6.dana != null))
								{
									goto IL_07e5;
								}
								_003C_003Ec__DisplayClass149_0 obj7 = _003C_003E8__1;
								if (_003C_003E8__1 != null && obj7.state != null)
								{
									bool isMasturbating = obj7.state.IsMasturbating;
									bool flag2 = !isMasturbating;
									object obj8 = 0;
									UnityEngine.Object obj9 = null;
									if (flag2)
									{
										goto IL_032d;
									}
									_003C_003Ec__DisplayClass149_0 obj10 = _003C_003E8__1;
									if (_003C_003E8__1 != null)
									{
										GameState gameState = obj10.state;
										if (obj10.state != null)
										{
											gameState.currentMasturbation = MasturbationType.None;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804333E0");
											UnityEngine.Object obj11 = default;
											bool flag3 = obj11 != null;
											bool flag4 = !flag3;
											obj8 = 0;
											obj9 = null;
											if (!flag4)
											{
												if ((object)obj11 == null)
												{
													goto IL_07b8;
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
												object obj12 = default;
												bool flag5 = obj12 == null;
												obj8 = 0;
												obj9 = null;
												if (!flag5)
												{
													((OngoingCommandRunner)obj11).Stop();
													obj8 = 0;
													obj9 = null;
												}
											}
											goto IL_032d;
										}
									}
								}
							}
						}
					}
				}
				goto IL_07b8;
				IL_07b8:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_07e5:
				return false;
				IL_07f3:
				_003C_003Ec__DisplayClass149_0 obj13 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj13.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
					}
					else
					{
						if ((object)TurnManager.Instance != null)
						{
							CommandDefinition commandDefinition = cmd;
							if (cmd == null)
							{
								goto IL_07b8;
							}
							TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
						}
						_003C_003Ec__DisplayClass149_0 obj14 = _003C_003E8__1;
						if (_003C_003E8__1 == null || (object)_003C_003E4__this == null)
						{
							goto IL_07b8;
						}
						IEnumerator routine = _003C_003E4__this.DoOneFellatioCoroutine(obj14.state, obj14.dana, cmd);
						Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
						_003C_003E2__current = coroutine;
						_003C_003E1__state = 2;
					}
					return true;
				}
				goto IL_07b8;
				IL_032d:
				_003C_003Ec__DisplayClass149_0 obj15 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					GameState gameState2 = obj15.state;
					if (obj15.state != null)
					{
						if (gameState2.isAssShaking)
						{
							gameState2.isAssShaking = false;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804333E0");
							UnityEngine.Object obj16 = default;
							if (obj16 != null)
							{
								if ((object)obj16 == null)
								{
									goto IL_07b8;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
								object obj17 = default;
								if (obj17 != null)
								{
									((OngoingCommandRunner)obj16).Stop();
								}
							}
						}
						_003C_003Ec__DisplayClass149_0 obj18 = _003C_003E8__1;
						if (_003C_003E8__1 != null)
						{
							GameState gameState3 = obj18.state;
							if (obj18.state != null)
							{
								gameState3.isWorkFocused = false;
								_003C_003Ec__DisplayClass149_0 obj19 = _003C_003E8__1;
								if (_003C_003E8__1 != null)
								{
									GameState gameState4 = obj19.state;
									if (obj19.state != null)
									{
										gameState4.isParadeRest = false;
										_003C_003Ec__DisplayClass149_0 obj20 = _003C_003E8__1;
										if (_003C_003E8__1 != null)
										{
											GameState gameState5 = obj20.state;
											if (obj20.state != null)
											{
												if (gameState5.isInSex)
												{
													_003C_003Ec__DisplayClass149_0 obj21 = _003C_003E8__1;
													if ((object)_003C_003E4__this == null)
													{
														goto IL_07b8;
													}
													_003C_003E4__this.ForceEndSexForFellatio(obj21.state);
												}
												_003C_003Ec__DisplayClass149_0 obj22 = _003C_003E8__1;
												if (_003C_003E8__1 != null)
												{
													obj22.seqDone = false;
													if ((object)PlayerActionSequencer.Instance == null)
													{
														goto IL_07f3;
													}
													_003C_003Ec__DisplayClass149_0 obj23 = _003C_003E8__1;
													if (_003C_003E8__1 != null)
													{
														GameState gameState6 = obj23.state;
														if (obj23.state != null)
														{
															Action onApplyEffect = () =>
															{
																//IL_00f2: Expected I4, but got VT
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A47]");
																if ((nint)0 == 0)
																{
																	_ = 1;
																}
																GameState gameState7 = _003C_003E8__1.state;
																gameState7.isInBlowjob = true;
																_003C_003E8__1.state.ChangePose(DanaPose.B1);
																_003C_003E8__1._003C_003E4__this.ApplyDanaPose(_003C_003E8__1.dana, DanaPose.B1);
																GameState gameState8 = _003C_003E8__1.state;
																_003C_003E8__1._003C_003E4__this.ApplyOutfitToDana(gameState8.currentOutfit);
																ObedienceTier tier = _003C_003E8__1.state.GetTier();
																GameState gameState9 = _003C_003E8__1.state;
																object obj24 = default;
																(bool, bool, bool) tuple = OutfitCoverRules.DetermineCovering((OutfitState)(int)(&obj24), (int)gameState9.currentOutfit, (DanaPose)tier);
																GameState gameState10 = _003C_003E8__1.state;
																gameState10.isCoveringBoobs = (byte)(int)tuple != 0;
																GameState gameState11 = _003C_003E8__1.state;
																bool isCoveringAss = default;
																gameState11.isCoveringAss = isCoveringAss;
																GameState gameState12 = _003C_003E8__1.state;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v212 @ rax_v9 (System.ValueTuple`3<System.Boolean, System.Boolean, System.Boolean>)+2]");
																gameState12.isCoveringManko = false;
																_003C_003E8__1.dana.SetArm("Blowjob");
																_003C_003E8__1.seqDone = true;
															};
															PlayerActionSequencer.Instance.PlayOrderSequence(gameState6.currentDanaPose, DanaPose.B1, onApplyEffect);
															goto IL_07f3;
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
				goto IL_07b8;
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
		private sealed class _003CFellatioStopCoroutine_003Ed__163 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

			private _003C_003Ec__DisplayClass163_0 _003C_003E8__1;

			public CommandDefinition cmd;

			private GuestGameState _003Cguest_003E5__2;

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
			public _003CFellatioStopCoroutine_003Ed__163(int _003C_003E1__state)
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
				//IL_0638: Expected I4, but got I8
				//IL_0690: Expected I4, but got Obj
				//IL_052f: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass163_0 obj = new _003C_003Ec__DisplayClass163_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass163_0 obj2 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj2.state = state;
						_003C_003Ec__DisplayClass163_0 obj3 = _003C_003E8__1;
						if (_003C_003E8__1 != null)
						{
							obj3._003C_003E4__this = _003C_003E4__this;
							_003C_003Ec__DisplayClass163_0 obj4 = _003C_003E8__1;
							DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
							if (_003C_003E8__1 != null)
							{
								obj4.dana = dana;
								_003C_003Ec__DisplayClass163_0 obj5 = _003C_003E8__1;
								if (_003C_003E8__1 != null)
								{
									if (!(obj5.dana != null))
									{
										goto IL_05f9;
									}
									_003C_003Ec__DisplayClass163_0 obj6 = _003C_003E8__1;
									if (_003C_003E8__1 != null && (object)_003C_003E4__this != null)
									{
										GuestGameState guestGameState = _003C_003E4__this.FindBlowjobTargetGuest(obj6.state);
										_003Cguest_003E5__2 = guestGameState;
										_003C_003Ec__DisplayClass163_0 obj7 = _003C_003E8__1;
										if (_003C_003E8__1 != null)
										{
											GameState gameState = obj7.state;
											if (obj7.state != null)
											{
												_003C_003Ec__DisplayClass163_0 obj8 = _003C_003E8__1;
												if (!gameState.isInSex)
												{
													obj8.seqDone = false;
													if ((object)PlayerActionSequencer.Instance == null)
													{
														goto IL_06d0;
													}
													_003C_003Ec__DisplayClass163_0 obj9 = _003C_003E8__1;
													if (_003C_003E8__1 != null)
													{
														GameState gameState2 = obj9.state;
														if (obj9.state != null)
														{
															Action onApplyEffect = () =>
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A48]");
																if ((nint)0 == 0)
																{
																	_ = 1;
																}
																GameState gameState5 = _003C_003E8__1.state;
																gameState5.isInBlowjob = false;
																GameState gameState6 = _003C_003E8__1.state;
																gameState6.blowjobCountThisSession = 0;
																_003C_003E8__1.state.ChangePose(DanaPose.B);
																_003C_003E8__1._003C_003E4__this.ApplyDanaPoseChangeVisuals(DanaPose.B);
																_003C_003E8__1.dana.SetArm("Basic");
																_003C_003E8__1.seqDone = true;
															};
															PlayerActionSequencer.Instance.PlayOrderSequence(gameState2.currentDanaPose, DanaPose.B, onApplyEffect);
															goto IL_06d0;
														}
													}
												}
												else
												{
													GameState gameState3 = obj8.state;
													if (obj8.state != null)
													{
														gameState3.isInBlowjob = false;
														_003C_003Ec__DisplayClass163_0 obj10 = _003C_003E8__1;
														if (_003C_003E8__1 != null)
														{
															GameState gameState4 = obj10.state;
															if (obj10.state != null)
															{
																gameState4.blowjobCountThisSession = 0;
																_003C_003Ec__DisplayClass163_0 obj11 = _003C_003E8__1;
																if (_003C_003E8__1 != null)
																{
																	DanaArmSelector.ApplyArm(obj11.dana, obj11.state);
																	goto IL_03b5;
																}
															}
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
					goto IL_0682;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_05f9;
				}
				_003C_003E1__state = -1;
				goto IL_06d0;
				IL_06d0:
				_003C_003Ec__DisplayClass163_0 obj12 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (obj12.seqDone)
					{
						goto IL_03b5;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				goto IL_0682;
				IL_0703:
				if ((object)TurnManager.Instance != null)
				{
					CommandDefinition commandDefinition = cmd;
					if (cmd == null)
					{
						goto IL_0682;
					}
					TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
				}
				_003C_003Ec__DisplayClass163_0 obj13 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					string text = DanaCat(obj13.state);
					string baseKey = "dana.order.perform." + text;
					DanaSay(baseKey, 1);
					CommandDefinition commandDefinition2 = cmd;
					if (cmd != null)
					{
						string key = "cmd.log." + commandDefinition2.id;
						string text2 = LangManager.T(key);
						SystemLog.Log(text2, 1);
						goto IL_05f9;
					}
				}
				goto IL_0682;
				IL_05f9:
				return false;
				IL_0682:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_03b5:
				GuestController guestController = UnityEngine.Object.FindFirstObjectByType<GuestController>();
				if (_003Cguest_003E5__2 != null)
				{
					GuestGameState guestGameState2 = _003Cguest_003E5__2;
					if (guestGameState2.actionState == GuestActionState.MyDick)
					{
						guestGameState2.actionState = GuestActionState.None;
						if ((object)guestController == null)
						{
							goto IL_04b7;
						}
						GuestGameState guestGameState3 = _003Cguest_003E5__2;
						if (_003Cguest_003E5__2 != null)
						{
							guestController.SetStep3Variant(guestGameState3.slotIndex, "M");
							GuestGameState guestGameState4 = _003Cguest_003E5__2;
							if (_003Cguest_003E5__2 != null)
							{
								guestController.SetGuestBareta(guestGameState4.slotIndex);
								goto IL_04b7;
							}
						}
						goto IL_0682;
					}
				}
				goto IL_0703;
				IL_04b7:
				GuestGameState guestGameState5 = _003Cguest_003E5__2;
				if (_003Cguest_003E5__2 == null)
				{
					goto IL_0682;
				}
				guestGameState5.pendingReturnAfterMyDick = true;
				goto IL_0703;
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
		private sealed class _003CHeadAlternationCoroutine_003Ed__159 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DanaController dana;

			public float period;

			public float duration;

			private Transform _003Chead3_003E5__2;

			private Vector3 _003CorigPos_003E5__3;

			private float _003CyDown_003E5__4;

			private float _003Celapsed_003E5__5;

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
			public _003CHeadAlternationCoroutine_003Ed__159(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_017c: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_00a5: Expected I4, but got I8
				//IL_04a0: Expected I4, but got Obj
				//IL_0113: Expected F4, but got I
				//IL_047f: Expected VT, but got Ref
				//IL_0064: Expected I4, but got I8
				//IL_0399: Expected VT, but got F4
				//IL_0325: Expected Obj, but got I4
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						float num = period * 0.5f;
						_003C_003E1__state = -1;
						if ((_003Celapsed_003E5__5 = num + _003Celapsed_003E5__5) < duration)
						{
							float num2 = period * 0.5f;
							Transform target = _003Chead3_003E5__2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Reception.Controllers.CommandExecutor+<HeadAlternationCoroutine>d__159)+3C]");
							TweenerCore<Vector3, Vector3, VectorOptions> t = target.DOLocalMoveY(0f, num2);
							TweenerCore<Vector3, Vector3, VectorOptions> t2 = t.SetEase(Ease.InOutSine);
							YieldInstruction yieldInstruction = t2.WaitForCompletion();
							_003C_003E2__current = yieldInstruction;
							_003C_003E1__state = 2;
							return true;
						}
						goto IL_0451;
					}
					if ((nint)obj == 1)
					{
						float num3 = period * 0.5f;
						_003C_003E1__state = -1;
						float num4 = num3 + _003Celapsed_003E5__5;
						_003Celapsed_003E5__5 = num4;
						goto IL_04bf;
					}
				}
				else
				{
					DanaController danaController = dana;
					_003C_003E1__state = -1;
					if ((object)dana != null)
					{
						DanaPoseState danaPoseState = danaController.State;
						if (danaController.State != null && danaPoseState.headSlot != null)
						{
							_003Chead3_003E5__2 = null;
							DanaController danaController2 = dana;
							if ((object)dana != null)
							{
								DanaPoseState danaPoseState2 = danaController2.State;
								if (danaController2.State != null)
								{
									SingleSlot headSlot = danaPoseState2.headSlot;
									if (danaPoseState2.headSlot != null)
									{
										bool flag2 = (object)headSlot.parent == null;
										Transform transform = null;
										int num5 = 0;
										if (!flag2)
										{
											while (true)
											{
												int childCount = headSlot.parent.childCount;
												if ((nint)transform >= childCount)
												{
													break;
												}
												Transform child = headSlot.parent.GetChild(num5);
												if ((object)child != null)
												{
													string name = child.name;
													if (!SingleSlot.NameMatches(name, "Head3"))
													{
														num5++;
														transform = (Transform)num5;
														continue;
													}
													_003Chead3_003E5__2 = child;
													break;
												}
												goto IL_0492;
											}
											if (!(_003Chead3_003E5__2 != null))
											{
												goto IL_0484;
											}
											if ((object)_003Chead3_003E5__2 != null)
											{
												Vector3 localPosition = _003Chead3_003E5__2.localPosition;
												_003CorigPos_003E5__3 = (Vector3)localPosition.x;
												_ = localPosition.z;
												_003CyDown_003E5__4 = -0.1f;
												_003Celapsed_003E5__5 = 0f;
												goto IL_04bf;
											}
										}
									}
								}
							}
							goto IL_0492;
						}
					}
				}
				goto IL_0484;
				IL_0451:
				if ((object)_003Chead3_003E5__2 != null)
				{
					object obj2 = default;
					_003Chead3_003E5__2.localPosition = (Vector3)(&obj2);
					goto IL_0484;
				}
				goto IL_0492;
				IL_0492:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0484:
				return false;
				IL_04bf:
				if (duration > _003Celapsed_003E5__5)
				{
					float num6 = _003CyDown_003E5__4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Reception.Controllers.CommandExecutor+<HeadAlternationCoroutine>d__159)+3C]");
					float endValue = num6 + 0f;
					float num7 = period * 0.5f;
					TweenerCore<Vector3, Vector3, VectorOptions> t3 = _003Chead3_003E5__2.DOLocalMoveY(endValue, num7);
					TweenerCore<Vector3, Vector3, VectorOptions> t4 = t3.SetEase(Ease.InOutSine);
					YieldInstruction yieldInstruction2 = t4.WaitForCompletion();
					_003C_003E2__current = yieldInstruction2;
					_003C_003E1__state = 1;
					return true;
				}
				goto IL_0451;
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
		private sealed class _003CMaintainPoseFlowCoroutine_003Ed__146 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			private _003C_003Ec__DisplayClass146_0 _003C_003E8__1;

			public CommandDefinition cmd;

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
			public _003CMaintainPoseFlowCoroutine_003Ed__146(int _003C_003E1__state)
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
				//IL_01d3: Expected I4, but got I8
				//IL_0344: Expected I4, but got Obj
				//IL_025e: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass146_0 obj = new _003C_003Ec__DisplayClass146_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass146_0 obj2 = _003C_003E8__1;
					GameStateManager gameStateManager = GameStateManager.Instance;
					if ((object)GameStateManager.Instance != null)
					{
						gameStateManager = (GameStateManager)(object)gameStateManager.State;
					}
					if (_003C_003E8__1 != null)
					{
						obj2.state = (GameState)(object)gameStateManager;
						_003C_003Ec__DisplayClass146_0 obj3 = _003C_003E8__1;
						DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						if (_003C_003E8__1 != null)
						{
							obj3.dana = dana;
							_003C_003Ec__DisplayClass146_0 obj4 = _003C_003E8__1;
							if (_003C_003E8__1 != null)
							{
								if (obj4.state == null)
								{
									goto IL_0328;
								}
								obj4.seqDone = false;
								if ((object)PlayerActionSequencer.Instance == null)
								{
									goto IL_03ab;
								}
								_003C_003Ec__DisplayClass146_0 obj5 = _003C_003E8__1;
								if (_003C_003E8__1 != null)
								{
									GameState gameState = obj5.state;
									if (obj5.state != null)
									{
										GameState gameState2 = obj5.state;
										Action onApplyEffect = () =>
										{
											GameState gameState3 = _003C_003E8__1.state;
											gameState3.isDisturbed = false;
											_003C_003E8__1.dana.ApplyResolvedExpression();
											DanaArmSelector.ApplyArm(_003C_003E8__1.dana, _003C_003E8__1.state);
											_003C_003E8__1.seqDone = true;
										};
										PlayerActionSequencer.Instance.PlayOrderSequence(gameState.currentDanaPose, gameState2.currentDanaPose, onApplyEffect);
										goto IL_03ab;
									}
								}
							}
						}
					}
					goto IL_0336;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0328;
				}
				_003C_003E1__state = -1;
				goto IL_03ab;
				IL_0336:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0328:
				return false;
				IL_03ab:
				_003C_003Ec__DisplayClass146_0 obj6 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj6.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if ((object)TurnManager.Instance != null)
					{
						CommandDefinition commandDefinition = cmd;
						if (cmd == null)
						{
							goto IL_0336;
						}
						TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
					}
					_003C_003Ec__DisplayClass146_0 obj7 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						string text = DanaCat(obj7.state);
						string baseKey = "dana.order.perform." + text;
						DanaSay(baseKey, 1);
						CommandDefinition commandDefinition2 = cmd;
						if (cmd != null)
						{
							string key = "cmd.log." + commandDefinition2.id;
							string text2 = LangManager.T(key);
							SystemLog.Log(text2, 1);
							goto IL_0328;
						}
					}
				}
				goto IL_0336;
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
		private sealed class _003CMyDickFellatioFlowCoroutine_003Ed__153 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			public GameState state;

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
			public _003CMyDickFellatioFlowCoroutine_003Ed__153(int _003C_003E1__state)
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
				//IL_0031: Expected I4, but got I8
				//IL_00cf: Expected I4, but got I8
				//IL_00e2: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						IEnumerator routine = _003C_003E4__this.FellatioAcceptCoroutine(cmd, state);
						Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
						_003C_003E2__current = coroutine;
						_003C_003E1__state = 1;
						return true;
					}
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
				}
				return false;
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
		private sealed class _003COrgasmCoroutine_003Ed__137 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			private GameState _003Cstate_003E5__2;

			private DanaController _003Cdana_003E5__3;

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
			public _003COrgasmCoroutine_003Ed__137(int _003C_003E1__state)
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
				//IL_070d: Expected I4, but got I8
				//IL_0141: Expected Obj, but got I4
				//IL_014a: Expected Obj, but got I4
				//IL_0238: Unknown result type (might be due to invalid IL or missing references)
				//IL_023d: Expected Obj, but got Unknown
				//IL_08bb: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					GameStateManager gameStateManager = GameStateManager.Instance;
					if ((object)GameStateManager.Instance != null)
					{
						gameStateManager = (GameStateManager)(object)gameStateManager.State;
					}
					_003Cstate_003E5__2 = (GameState)(object)gameStateManager;
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					_003Cdana_003E5__3 = danaController;
					if (_003Cstate_003E5__2 != null && _003Cdana_003E5__3 != null)
					{
						GameState gameState = _003Cstate_003E5__2;
						gameState.isOrgasming = true;
						GameState gameState2 = _003Cstate_003E5__2;
						gameState2.vibeMeltdown = false;
						if ((object)ReceptionSfxManager.Instance != null)
						{
							ReceptionSfxManager.Instance.PlayDanaOrgasm();
						}
						bool flag = _003Cstate_003E5__2.TryLevelUpOnOrgasm();
						GameState gameState3 = _003Cstate_003E5__2;
						int orgasmCount = gameState3.orgasmCount + 1;
						gameState3.orgasmCount = orgasmCount;
						GameState gameState4 = _003Cstate_003E5__2;
						GuestGameState[] guests = gameState4.guests;
						object obj = 0;
						object obj2 = 0;
						while ((nint)obj2 < guests.Length)
						{
							GuestGameState guestGameState = guests[obj];
							if (guestGameState.isOccupied)
							{
								float amount;
								if (guestGameState.route1Status == GuestRoute1Status.AtCounter)
								{
									amount = 15f;
								}
								else
								{
									amount = ((guestGameState.route1Status == GuestRoute1Status.Approaching || guestGameState.route1Status == GuestRoute1Status.Returning) ? 12f : 10f);
								}
								_003Cstate_003E5__2.RaiseSuspicion(guestGameState, amount);
							}
							obj++;
							obj2 = obj;
						}
						GameState gameState5 = _003Cstate_003E5__2;
						gameState5.isWorkFocused = false;
						if (_003Cstate_003E5__2.IsMasturbating)
						{
							GameState gameState6 = _003Cstate_003E5__2;
							gameState6.currentMasturbation = MasturbationType.None;
							if (OngoingCommandRunner.Instance != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
								object obj3 = default;
								if (obj3 != null)
								{
									OngoingCommandRunner.Instance.Stop();
								}
							}
						}
						GameState gameState7 = _003Cstate_003E5__2;
						if (gameState7.isAssShaking)
						{
							gameState7.isAssShaking = false;
							if (OngoingCommandRunner.Instance != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
								object obj4 = default;
								if (obj4 != null)
								{
									OngoingCommandRunner.Instance.Stop();
								}
							}
						}
						GameState gameState8 = _003Cstate_003E5__2;
						if (gameState8.fingerInserted)
						{
							gameState8.fingerInserted = false;
							PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
							if (playerController != null)
							{
								playerController.SetPose("Player_stand");
								playerController.SetBodyIndex(4);
								playerController.SetArm("Arm1");
								GameState gameState9 = _003Cstate_003E5__2;
								float standOffsetForPose = PlayerActionSequencer.GetStandOffsetForPose(gameState9.currentDanaPose);
								playerController.SetStandB4OffsetPixels(standOffsetForPose);
							}
						}
						GameState gameState10 = _003Cstate_003E5__2;
						bool flag2 = (gameState10.isInSex ? 1 : 0) < (false ? 1 : 0);
						if (gameState10.isInSex)
						{
							int num = gameState10.cumshotGauge + 15;
							if (!flag2)
							{
								if (num > 100)
								{
									num = 100;
								}
							}
							else
							{
								num = 0;
							}
							gameState10.cumshotGauge = num;
							string text = LangManager.T("sex.dana_orgasm");
							SystemLog.Log(text, 3);
							string arg = LangManager.T("cumshot.sex");
							if (_003Cstate_003E5__2 == null)
							{
								NullReferenceException ex = new NullReferenceException();
								return (byte)(int)ex != 0;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object arg2 = default;
							string text2 = $"{arg} ({arg2}/100)";
							SystemLog.Log(text2);
						}
						GameState gameState11 = _003Cstate_003E5__2;
						if (gameState11.isParadeRest)
						{
							gameState11.isParadeRest = false;
						}
						GameState gameState12 = _003Cstate_003E5__2;
						gameState12.isCoveringBoobs = false;
						GameState gameState13 = _003Cstate_003E5__2;
						gameState13.isCoveringAss = false;
						GameState gameState14 = _003Cstate_003E5__2;
						gameState14.isCoveringManko = false;
						string text3 = DanaCat(_003Cstate_003E5__2);
						string baseKey = "dana.orgasm." + text3;
						DanaSay(baseKey, 3);
						string text4 = LangManager.T("orgasm.reached");
						SystemLog.Log(text4, 3);
						if (flag)
						{
							string text5 = LangManager.T("orgasm.level_up");
							SystemLog.Log(text5, 4);
						}
						WaitForSeconds waitForSeconds = new WaitForSeconds(2f);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					_003Cstate_003E5__2.ResetOrgasmAfterClimax();
					_003Cdana_003E5__3.SetHead("Head3");
					_003Cdana_003E5__3.SetBlush("2");
					GameState gameState15 = _003Cstate_003E5__2;
					gameState15.isDisturbed = true;
					GameState gameState16 = _003Cstate_003E5__2;
					gameState16.isAfterOrgasm = true;
					GameState gameState17 = _003Cstate_003E5__2;
					gameState17.isOrgasming = false;
					GameState gameState18 = _003Cstate_003E5__2;
					gameState18.afterOrgasmSeconds = 0f;
					DanaArmSelector.ApplyArm(_003Cdana_003E5__3, _003Cstate_003E5__2);
				}
				return false;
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
		private sealed class _003CParadeRestFlowCoroutine_003Ed__142 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			private _003C_003Ec__DisplayClass142_0 _003C_003E8__1;

			public CommandDefinition cmd;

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
			public _003CParadeRestFlowCoroutine_003Ed__142(int _003C_003E1__state)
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
				//IL_01d3: Expected I4, but got I8
				//IL_0344: Expected I4, but got Obj
				//IL_025e: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass142_0 obj = new _003C_003Ec__DisplayClass142_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass142_0 obj2 = _003C_003E8__1;
					GameStateManager gameStateManager = GameStateManager.Instance;
					if ((object)GameStateManager.Instance != null)
					{
						gameStateManager = (GameStateManager)(object)gameStateManager.State;
					}
					if (_003C_003E8__1 != null)
					{
						obj2.state = (GameState)(object)gameStateManager;
						_003C_003Ec__DisplayClass142_0 obj3 = _003C_003E8__1;
						DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						if (_003C_003E8__1 != null)
						{
							obj3.dana = dana;
							_003C_003Ec__DisplayClass142_0 obj4 = _003C_003E8__1;
							if (_003C_003E8__1 != null)
							{
								if (obj4.state == null)
								{
									goto IL_0328;
								}
								obj4.seqDone = false;
								if ((object)PlayerActionSequencer.Instance == null)
								{
									goto IL_03ab;
								}
								_003C_003Ec__DisplayClass142_0 obj5 = _003C_003E8__1;
								if (_003C_003E8__1 != null)
								{
									GameState gameState = obj5.state;
									if (obj5.state != null)
									{
										GameState gameState2 = obj5.state;
										Action onApplyEffect = () =>
										{
											GameState gameState3 = _003C_003E8__1.state;
											gameState3.isParadeRest = true;
											GameState gameState4 = _003C_003E8__1.state;
											gameState4.isWorkFocused = false;
											DanaArmSelector.ApplyArm(_003C_003E8__1.dana, _003C_003E8__1.state);
											_003C_003E8__1.seqDone = true;
										};
										PlayerActionSequencer.Instance.PlayOrderSequence(gameState.currentDanaPose, gameState2.currentDanaPose, onApplyEffect);
										goto IL_03ab;
									}
								}
							}
						}
					}
					goto IL_0336;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0328;
				}
				_003C_003E1__state = -1;
				goto IL_03ab;
				IL_0336:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0328:
				return false;
				IL_03ab:
				_003C_003Ec__DisplayClass142_0 obj6 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj6.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if ((object)TurnManager.Instance != null)
					{
						CommandDefinition commandDefinition = cmd;
						if (cmd == null)
						{
							goto IL_0336;
						}
						TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
					}
					_003C_003Ec__DisplayClass142_0 obj7 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						string text = DanaCat(obj7.state);
						string baseKey = "dana.order.perform." + text;
						DanaSay(baseKey, 1);
						CommandDefinition commandDefinition2 = cmd;
						if (cmd != null)
						{
							string key = "cmd.log." + commandDefinition2.id;
							string text2 = LangManager.T(key);
							SystemLog.Log(text2, 1);
							goto IL_0328;
						}
					}
				}
				goto IL_0336;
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
		private sealed class _003CParadeRestStopFlowCoroutine_003Ed__144 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			private _003C_003Ec__DisplayClass144_0 _003C_003E8__1;

			public CommandDefinition cmd;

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
			public _003CParadeRestStopFlowCoroutine_003Ed__144(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_0299: Expected I4, but got I8
				//IL_040a: Expected I4, but got Obj
				//IL_0324: Expected F4, but got I4
				//IL_0182: Expected VT, but got Ref
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass144_0 obj = new _003C_003Ec__DisplayClass144_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass144_0 obj2 = _003C_003E8__1;
					GameStateManager gameStateManager = GameStateManager.Instance;
					if ((object)GameStateManager.Instance != null)
					{
						gameStateManager = (GameStateManager)(object)gameStateManager.State;
					}
					if (_003C_003E8__1 != null)
					{
						obj2.state = (GameState)(object)gameStateManager;
						_003C_003Ec__DisplayClass144_0 obj3 = _003C_003E8__1;
						DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						if (_003C_003E8__1 != null)
						{
							obj3.dana = dana;
							_003C_003Ec__DisplayClass144_0 obj4 = _003C_003E8__1;
							if (_003C_003E8__1 != null)
							{
								if (obj4.state == null)
								{
									goto IL_03ee;
								}
								ObedienceCategory category = obj4.state.GetCategory();
								SubmissionLevel sub = ExpressionResolver.ConvertCategory(category);
								_003C_003Ec__DisplayClass144_0 obj5 = _003C_003E8__1;
								if (_003C_003E8__1 != null)
								{
									if ((object)obj5.dana != null)
									{
										ExpressionTokens tokens_ShamefulOrderStop = ExpressionResolver.GetTokens_ShamefulOrderStop(sub);
										object obj6 = default;
										obj5.dana.SetTemporaryExpression((ExpressionTokens)(&obj6), 3f);
									}
									_003C_003Ec__DisplayClass144_0 obj7 = _003C_003E8__1;
									if (_003C_003E8__1 != null)
									{
										obj7.seqDone = false;
										if ((object)PlayerActionSequencer.Instance == null)
										{
											goto IL_0471;
										}
										_003C_003Ec__DisplayClass144_0 obj8 = _003C_003E8__1;
										if (_003C_003E8__1 != null)
										{
											GameState gameState = obj8.state;
											if (obj8.state != null)
											{
												GameState gameState2 = obj8.state;
												Action onApplyEffect = () =>
												{
													GameState gameState3 = _003C_003E8__1.state;
													gameState3.isParadeRest = false;
													if (_003C_003E8__1.state.HasGuestAtCounter())
													{
														GameState gameState4 = _003C_003E8__1.state;
														if (!gameState4.isCoveringBoobs && !gameState4.isCoveringAss && !gameState4.isCoveringManko)
														{
															gameState4.isWorkFocused = true;
														}
													}
													DanaArmSelector.ApplyArm(_003C_003E8__1.dana, _003C_003E8__1.state);
													_003C_003E8__1.seqDone = true;
												};
												PlayerActionSequencer.Instance.PlayOrderSequence(gameState.currentDanaPose, gameState2.currentDanaPose, onApplyEffect);
												goto IL_0471;
											}
										}
									}
								}
							}
						}
					}
					goto IL_03fc;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_03ee;
				}
				_003C_003E1__state = -1;
				goto IL_0471;
				IL_0471:
				_003C_003Ec__DisplayClass144_0 obj9 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj9.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if ((object)TurnManager.Instance != null)
					{
						CommandDefinition commandDefinition = cmd;
						if (cmd == null)
						{
							goto IL_03fc;
						}
						TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
					}
					_003C_003Ec__DisplayClass144_0 obj10 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						string text = DanaCat(obj10.state);
						string baseKey = "dana.order.perform." + text;
						DanaSay(baseKey, 1);
						CommandDefinition commandDefinition2 = cmd;
						if (cmd != null)
						{
							string key = "cmd.log." + commandDefinition2.id;
							string text2 = LangManager.T(key);
							SystemLog.Log(text2, 1);
							goto IL_03ee;
						}
					}
				}
				goto IL_03fc;
				IL_03ee:
				return false;
				IL_03fc:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CPlayerMasturbateCoroutine_003Ed__172 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandDefinition cmd;

			public CommandExecutor _003C_003E4__this;

			public GameState state;

			private _003C_003Ec__DisplayClass172_0 _003C_003E8__1;

			private _003C_003Ec__DisplayClass172_1 _003C_003E8__2;

			private PlayerActionSequencer _003Cseq_003E5__2;

			private bool _003CmasturbatingBehindFired_003E5__3;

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
			public _003CPlayerMasturbateCoroutine_003Ed__172(int _003C_003E1__state)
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
				//IL_00aa: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0096: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_0866: Expected I4, but got Obj
				//IL_0082: Expected I4, but got I8
				//IL_006e: Expected I4, but got I8
				//IL_0545: Expected Obj, but got I4
				//IL_0643: Expected F4, but got I4
				//IL_064c: Expected Obj, but got I4
				//IL_047b: Expected Obj, but got I4
				bool flag = _003C_003E1__state == 0;
				string text2;
				bool flag2;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_0480;
					}
					object obj2 = obj - 1;
					if (!flag)
					{
						if ((nint)obj2 == 1)
						{
							_003C_003E1__state = -1;
							goto IL_076f;
						}
					}
					else
					{
						_003C_003E1__state = -1;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass172_0 obj3 = new _003C_003Ec__DisplayClass172_0();
					_003C_003E8__1 = obj3;
					_003Cseq_003E5__2 = PlayerActionSequencer.Instance;
					if (_003Cseq_003E5__2 != null)
					{
						CommandDefinition commandDefinition = cmd;
						if (cmd != null)
						{
							string key = "cmd.log." + commandDefinition.id;
							string text = LangManager.T(key);
							SystemLog.Log(text, 1);
							if ((object)_003C_003E4__this != null)
							{
								_003C_003E4__this.ApplyPlayerMasturbateEffects(state);
								GameState gameState = state;
								if (state != null)
								{
									if (!gameState.isWorkFocused)
									{
										DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
										if ((object)danaController != null)
										{
											DanaPoseState danaPoseState = danaController.State;
											if (danaController.State != null)
											{
												SingleSlot armSlot = danaPoseState.armSlot;
												if (danaPoseState.armSlot != null)
												{
													text2 = armSlot.CurrentName;
													goto IL_08a3;
												}
											}
										}
										text2 = null;
										goto IL_08a3;
									}
									flag2 = true;
									goto IL_08c9;
								}
							}
						}
						goto IL_0858;
					}
				}
				goto IL_0885;
				IL_076f:
				_003C_003Ec__DisplayClass172_1 obj4 = _003C_003E8__2;
				if (_003C_003E8__2 == null)
				{
					goto IL_0858;
				}
				if (!obj4.exitDone)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 3;
					return true;
				}
				_003C_003E8__2 = null;
				goto IL_0885;
				IL_08c9:
				GameState gameState2 = state;
				if (state != null)
				{
					gameState2.sneakyFapThisTurn = true;
					bool flag3;
					if (!flag2)
					{
						flag3 = false;
					}
					else
					{
						float value = UnityEngine.Random.value;
						bool flag4 = 0.4f < value;
						float num = 0.4f - value;
						bool flag5 = num == 0f;
						bool flag6 = !flag4;
						bool flag7 = !flag5;
						flag3 = flag7 & flag6;
					}
					_003CmasturbatingBehindFired_003E5__3 = flag3;
					if (!flag3)
					{
						goto IL_03f2;
					}
					GameState gameState3 = state;
					if (state != null)
					{
						gameState3.sneakyFapNoticedThisTurn = true;
						GameState gameState4 = state;
						if (state != null)
						{
							gameState4.workRateHalved = true;
							GameState gameState5 = state;
							if (state != null)
							{
								gameState5.skipIdleCounterThisTurn = true;
								IEnumerator routine = _003C_003E4__this.PlayerMasturbatingBehindDelayedTrigger();
								Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
								goto IL_03f2;
							}
						}
					}
				}
				goto IL_0858;
				IL_0885:
				return false;
				IL_08a3:
				flag2 = !string.IsNullOrEmpty(text2) && SingleSlot.NameMatches(text2, "Work1");
				goto IL_08c9;
				IL_0480:
				_003C_003Ec__DisplayClass172_0 obj5 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj5.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if (_003CmasturbatingBehindFired_003E5__3)
					{
						if (state == null)
						{
							goto IL_0858;
						}
						state.ChangeArousal(2);
						object obj6 = 0;
					}
					if (state != null)
					{
						if (!state.IsOngoingCommand)
						{
							GameState gameState6 = state;
							if (state == null)
							{
								goto IL_0858;
							}
							if (!gameState6.isAssShaking)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E330");
								TurnManager turnManager = default;
								if ((object)turnManager != null)
								{
									GameState gameState7 = state;
									if (state == null)
									{
										goto IL_0858;
									}
									int num2 = ReceptionInitializer.MasturbateSeconds(gameState7.totalTimeSeconds);
									turnManager.EndTurn(num2);
									object obj6 = 0;
								}
							}
						}
						GameState gameState8 = state;
						if (state != null)
						{
							if (gameState8.cumshotGauge < 100)
							{
								_003C_003Ec__DisplayClass172_1 obj7 = new _003C_003Ec__DisplayClass172_1();
								_003C_003E8__2 = obj7;
								_003C_003Ec__DisplayClass172_1 obj8 = _003C_003E8__2;
								if (_003C_003E8__2 != null)
								{
									obj8.exitDone = false;
									GameState gameState9 = state;
									if (state != null)
									{
										Action onDone = () =>
										{
											_003C_003E8__2.exitDone = true;
										};
										if ((object)_003Cseq_003E5__2 != null)
										{
											_003Cseq_003E5__2.PlayPlayerMasturbateExitSequence(gameState9.currentDanaPose, onDone);
											goto IL_076f;
										}
									}
								}
							}
							else if ((object)_003C_003E4__this != null)
							{
								IEnumerator routine2 = _003C_003E4__this.PlayerMasturbateCumshotCoroutine(state);
								Coroutine coroutine2 = _003C_003E4__this.StartCoroutine(routine2);
								_003C_003E2__current = coroutine2;
								_003C_003E1__state = 2;
								return true;
							}
						}
					}
				}
				goto IL_0858;
				IL_0858:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_03f2:
				_003C_003Ec__DisplayClass172_0 obj9 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					obj9.seqDone = false;
					Action onSequenceDone = () =>
					{
						_003C_003E8__1.seqDone = true;
					};
					if ((object)_003Cseq_003E5__2 != null)
					{
						_003Cseq_003E5__2.PlayPlayerMasturbateSequence(onSequenceDone);
						object obj6 = 0;
						goto IL_0480;
					}
				}
				goto IL_0858;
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
		private sealed class _003CPlayerMasturbateCumshotCoroutine_003Ed__174 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

			public GameState state;

			private _003C_003Ec__DisplayClass174_0 _003C_003E8__1;

			private PlayerActionSequencer _003Cseq_003E5__2;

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
			public _003CPlayerMasturbateCumshotCoroutine_003Ed__174(int _003C_003E1__state)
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
				//IL_00aa: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0096: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_0082: Expected I4, but got I8
				//IL_006e: Expected I4, but got I8
				//IL_0299: Expected Obj, but got I
				//IL_057a: Expected I4, but got Obj
				//IL_030b: Expected Obj, but got I4
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_0344;
					}
					object obj2 = obj - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_03d5;
					}
					if ((nint)obj2 == 1)
					{
						_003C_003E1__state = -1;
						goto IL_04ac;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass174_0 obj3 = new _003C_003Ec__DisplayClass174_0();
					_003C_003E8__1 = obj3;
					_003Cseq_003E5__2 = PlayerActionSequencer.Instance;
					if (_003Cseq_003E5__2 != null)
					{
						_003C_003Ec__DisplayClass174_0 obj4 = _003C_003E8__1;
						List<string> cumshotOptions = _003C_003E4__this.GetCumshotOptions(state);
						obj4.options = cumshotOptions;
						_003C_003Ec__DisplayClass174_0 obj5 = _003C_003E8__1;
						List<string> list = obj5.options;
						if (list._size != 0)
						{
							_003C_003Ec__DisplayClass174_0 obj6 = _003C_003E8__1;
							obj6.choiceMade = false;
							_003C_003Ec__DisplayClass174_0 obj7 = _003C_003E8__1;
							obj7.chosenPart = null;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
							UnityEngine.Object obj8 = default;
							bool flag2 = obj8 != null;
							_003C_003Ec__DisplayClass174_0 obj9 = _003C_003E8__1;
							if (!flag2)
							{
								string chosenPart = obj9.options[0];
								obj9.chosenPart = chosenPart;
								_003C_003Ec__DisplayClass174_0 obj10 = _003C_003E8__1;
								obj10.choiceMade = true;
							}
							else
							{
								List<string> list2 = obj9.options;
								string[] array = new string[list2._size];
								_003C_003Ec__DisplayClass174_0 obj11 = _003C_003E8__1;
								int num = 0;
								object obj12 = null;
								object CS_0024_003C_003E8__locals3;
								while (true)
								{
									List<string> list3 = obj11.options;
									CS_0024_003C_003E8__locals3 = _003C_003E8__1;
									if ((nint)obj12 >= list3._size)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v85 @ rsi_v12 (System.Object)+18]");
									string text = ((List<string>)0)[num];
									string text2 = "cumshot.choice." + text;
									if (num < array.Length)
									{
										array[num] = text2;
										obj11 = _003C_003E8__1;
										num++;
										obj12 = num;
										continue;
									}
									IndexOutOfRangeException ex = new IndexOutOfRangeException();
									return (byte)(int)ex != 0;
								}
								Action<int> onSelectedCallback = (int selected) =>
								{
									string chosenPart2 = ((_003C_003Ec__DisplayClass174_0)CS_0024_003C_003E8__locals3).options[selected];
									((_003C_003Ec__DisplayClass174_0)CS_0024_003C_003E8__locals3).chosenPart = chosenPart2;
									((_003C_003Ec__DisplayClass174_0)CS_0024_003C_003E8__locals3).choiceMade = true;
								};
								((ChoiceUI)obj8).ShowChoice("cumshot.choice.title", array, onSelectedCallback);
							}
							goto IL_0344;
						}
						Debug.LogWarning("[PlayerMasturbate] No cumshot options.");
						_003C_003E4__this.ApplyCumshot(state, "back");
					}
				}
				goto IL_052f;
				IL_052f:
				return false;
				IL_03d5:
				_003C_003Ec__DisplayClass174_0 obj13 = _003C_003E8__1;
				if (!obj13.cumshotDone)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					return true;
				}
				_003C_003E4__this.ApplyCumshot(state, obj13.chosenPart, playSfx: false);
				_003C_003Ec__DisplayClass174_0 obj14 = _003C_003E8__1;
				obj14.exitDone = false;
				GameState gameState = state;
				Action onDone = () =>
				{
					_003C_003E8__1.exitDone = true;
				};
				_003Cseq_003E5__2.PlayPlayerMasturbateExitSequence(gameState.currentDanaPose, onDone);
				goto IL_04ac;
				IL_0344:
				_003C_003Ec__DisplayClass174_0 obj15 = _003C_003E8__1;
				if (!obj15.choiceMade)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				obj15.cumshotDone = false;
				Action onDone2 = () =>
				{
					_003C_003E8__1.cumshotDone = true;
				};
				_003Cseq_003E5__2.PlayPlayerMasturbateCumshotSequence(onDone2);
				goto IL_03d5;
				IL_04ac:
				_003C_003Ec__DisplayClass174_0 obj16 = _003C_003E8__1;
				if (!obj16.exitDone)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 3;
					return true;
				}
				goto IL_052f;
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
		private sealed class _003CPlayerMasturbatingBehindDelayedTrigger_003Ed__77 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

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
			public _003CPlayerMasturbatingBehindDelayedTrigger_003Ed__77(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0186: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0088: Expected I4, but got I8
				//IL_0052: Expected I4, but got I8
				//IL_01c3: Expected I4, but got Obj
				//IL_0143: Expected VT, but got Ref
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj == 1)
						{
							_003C_003E1__state = -1;
							string text = LangManager.T("masturbating_behind.log");
							SystemLog.Log(text);
						}
					}
					else
					{
						_003C_003E1__state = -1;
						DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						if (danaController != null)
						{
							GameStateManager gameStateManager = GameStateManager.Instance;
							if ((object)GameStateManager.Instance != null && gameStateManager.State != null)
							{
								ObedienceCategory category = gameStateManager.State.GetCategory();
								SubmissionLevel sub = ExpressionResolver.ConvertCategory(category);
								ExpressionTokens tokens_PlayerMasturbatingBehind = ExpressionResolver.GetTokens_PlayerMasturbatingBehind(sub);
								if ((object)danaController != null)
								{
									object obj2 = default;
									danaController.SetTemporaryExpression((ExpressionTokens)(&obj2), 2.5f);
									WaitForSeconds waitForSeconds = new WaitForSeconds(2.5f);
									_003C_003E2__current = waitForSeconds;
									_003C_003E1__state = 2;
									return true;
								}
								NullReferenceException ex = new NullReferenceException();
								return (byte)(int)ex != 0;
							}
						}
					}
					return false;
				}
				_003C_003E1__state = -1;
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(1f);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 1;
				return true;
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
		private sealed class _003CPoseChangeFlowCoroutine_003Ed__64 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public DanaPose targetPose;

			public CommandExecutor _003C_003E4__this;

			private _003C_003Ec__DisplayClass64_0 _003C_003E8__1;

			public CommandDefinition cmd;

			public bool isStrained;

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
			public _003CPoseChangeFlowCoroutine_003Ed__64(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_022d: Expected I4, but got I8
				//IL_034d: Expected I4, but got Obj
				//IL_0316: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass64_0 obj = new _003C_003Ec__DisplayClass64_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass64_0 obj2 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj2.state = state;
						_003C_003Ec__DisplayClass64_0 obj3 = _003C_003E8__1;
						if (_003C_003E8__1 != null)
						{
							obj3.targetPose = targetPose;
							_003C_003Ec__DisplayClass64_0 obj4 = _003C_003E8__1;
							if (_003C_003E8__1 != null)
							{
								obj4._003C_003E4__this = _003C_003E4__this;
								_003C_003Ec__DisplayClass64_0 obj5 = _003C_003E8__1;
								DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
								if (_003C_003E8__1 != null)
								{
									obj5.dana = dana;
									_003C_003Ec__DisplayClass64_0 obj6 = _003C_003E8__1;
									if (_003C_003E8__1 != null)
									{
										obj6.seqDone = false;
										_003C_003Ec__DisplayClass64_0 obj7 = _003C_003E8__1;
										if (_003C_003E8__1 != null)
										{
											GameState gameState = obj7.state;
											if (obj7.state != null)
											{
												Action onApplyEffect = () =>
												{
													//IL_0086: Expected I4, but got VT
													_003C_003E8__1.state.ChangePose(_003C_003E8__1.targetPose);
													_003C_003E8__1._003C_003E4__this.ApplyDanaPose(_003C_003E8__1.dana, _003C_003E8__1.targetPose);
													ObedienceTier tier = _003C_003E8__1.state.GetTier();
													GameState gameState2 = _003C_003E8__1.state;
													object obj9 = default;
													(bool, bool, bool) tuple = OutfitCoverRules.DetermineCovering((OutfitState)(int)(&obj9), (int)gameState2.currentOutfit, (DanaPose)tier);
													GameState gameState3 = _003C_003E8__1.state;
													gameState3.isCoveringBoobs = (byte)(int)tuple != 0;
													GameState gameState4 = _003C_003E8__1.state;
													bool isCoveringAss = default;
													gameState4.isCoveringAss = isCoveringAss;
													GameState gameState5 = _003C_003E8__1.state;
													bool flag = _003C_003E8__1.state == null;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v187 @ rax_v6 (System.ValueTuple`3<System.Boolean, System.Boolean, System.Boolean>)+2]");
													gameState5.isCoveringManko = false;
													if (!flag)
													{
														GameState gameState6 = _003C_003E8__1.state;
														gameState6.isWorkFocused = false;
													}
													GameState gameState7 = _003C_003E8__1.state;
													_003C_003E8__1._003C_003E4__this.ApplyOutfitToDana(gameState7.currentOutfit);
													DanaArmSelector.ApplyArm(_003C_003E8__1.dana, _003C_003E8__1.state);
													_003C_003E8__1.seqDone = true;
												};
												if ((object)PlayerActionSequencer.Instance != null)
												{
													PlayerActionSequencer.Instance.PlayOrderSequence(gameState.currentDanaPose, obj7.targetPose, onApplyEffect);
													goto IL_037e;
												}
											}
										}
									}
								}
							}
						}
					}
					goto IL_033f;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0331;
				}
				_003C_003E1__state = -1;
				goto IL_037e;
				IL_033f:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0331:
				return false;
				IL_037e:
				_003C_003Ec__DisplayClass64_0 obj8 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj8.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if (_003C_003E8__1 != null && (object)_003C_003E4__this != null)
					{
						_003C_003E4__this.ApplyOrderEffects(cmd, obj8.state, isStrained);
						if ((object)TurnManager.Instance != null)
						{
							CommandDefinition commandDefinition = cmd;
							if (cmd == null)
							{
								goto IL_033f;
							}
							TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
						}
						_003C_003E4__this.LogCommand(cmd);
						goto IL_0331;
					}
				}
				goto IL_033f;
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
		private sealed class _003CPushOutCoroutine_003Ed__37 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public string commandId;

			public GameState state;

			private _003C_003Ec__DisplayClass37_0 _003C_003E8__1;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			public bool isStrained;

			private DanaController _003Cdana_003E5__2;

			private bool _003CisDildo_003E5__3;

			private string _003CbaseName_003E5__4;

			private SubmissionLevel _003CsubPO_003E5__5;

			private ArousalLevel _003CarousalPO_003E5__6;

			private OrgasmStage _003CorgasmPO_003E5__7;

			private bool _003CpushSuccess_003E5__8;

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
			public _003CPushOutCoroutine_003Ed__37(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_031b: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0307: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_072e: Expected I4, but got Obj
				//IL_0082: Expected I4, but got I8
				//IL_006e: Expected I4, but got I8
				//IL_041f: Expected F4, but got I4
				//IL_016c: Expected F4, but got I4
				//IL_04c8: Expected VT, but got Ref
				//IL_029d: Expected VT, but got Ref
				bool flag = _003C_003E1__state == 0;
				OrgasmStage orgasm = default;
				object obj3 = default;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_0577;
					}
					object obj2 = obj - 1;
					if (!flag)
					{
						if ((nint)obj2 != 1)
						{
							goto IL_01a0;
						}
						_003C_003E1__state = -1;
						goto IL_074d;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						_003C_003E4__this.ApplyOrderEffects(cmd, state, isStrained);
						if (!_003CpushSuccess_003E5__8)
						{
							_003C_003E4__this.SetToyStage(_003Cdana_003E5__2, _003CbaseName_003E5__4, 0);
							if ((object)_003Cdana_003E5__2 != null)
							{
								_003Cdana_003E5__2.ClearTemporaryExpression();
								goto IL_074d;
							}
						}
						else
						{
							GameState gameState = state;
							if (!_003CisDildo_003E5__3)
							{
								if (state == null)
								{
									goto IL_0720;
								}
								gameState.vibeAttached = false;
							}
							else
							{
								if (state == null)
								{
									goto IL_0720;
								}
								gameState.dildoAttached = false;
							}
							bool flag2 = !_003CisDildo_003E5__3;
							string key = "cmd.log.order.vibe_push_out";
							if (!flag2)
							{
								key = "cmd.log.order.dildo_push_out";
							}
							string text = LangManager.T(key);
							SystemLog.Log(text, 1);
							ExpressionTokens tokens_B = ExpressionResolver.GetTokens_B2(B2Context.DildoPushedOut, _003CsubPO_003E5__5, _003CarousalPO_003E5__6, orgasm);
							if ((object)_003Cdana_003E5__2 != null)
							{
								_003Cdana_003E5__2.SetTemporaryExpression((ExpressionTokens)(&obj3), 3f);
								IEnumerator routine = _003C_003E4__this.PushOutEjectCoroutine(_003Cdana_003E5__2, _003CbaseName_003E5__4);
								Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
								_003C_003E2__current = coroutine;
								_003C_003E1__state = 3;
								return true;
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass37_0 obj4 = new _003C_003Ec__DisplayClass37_0();
					_003C_003E8__1 = obj4;
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					_003Cdana_003E5__2 = danaController;
					if (!(_003Cdana_003E5__2 != null))
					{
						goto IL_01a0;
					}
					bool flag3 = !(_003CisDildo_003E5__3 = commandId == "order.dildo_push_out");
					string text2 = "Vibe";
					if (!flag3)
					{
						text2 = "Dildo";
					}
					_003CbaseName_003E5__4 = text2;
					if (state != null)
					{
						ObedienceCategory category = state.GetCategory();
						SubmissionLevel submissionLevel = ExpressionResolver.ConvertCategory(category);
						_003CsubPO_003E5__5 = submissionLevel;
						GameState gameState2 = state;
						if (state != null)
						{
							ArousalLevel arousalLevel = ExpressionResolver.GetArousalLevel(gameState2.arousal);
							_003CarousalPO_003E5__6 = arousalLevel;
							GameState gameState3 = state;
							if (state != null)
							{
								OrgasmStage orgasmStage = ExpressionResolver.GetOrgasmStage(gameState3.orgasm);
								_003CorgasmPO_003E5__7 = orgasmStage;
								ExpressionTokens tokens_B2 = ExpressionResolver.GetTokens_B2(B2Context.AnalSqueeze_Performed, _003CsubPO_003E5__5, _003CarousalPO_003E5__6, orgasm);
								if ((object)_003Cdana_003E5__2 != null)
								{
									_003Cdana_003E5__2.SetTemporaryExpression((ExpressionTokens)(&obj3), 60f);
									_003C_003Ec__DisplayClass37_0 obj5 = _003C_003E8__1;
									if (_003C_003E8__1 != null)
									{
										obj5.seqDone = false;
										if ((object)PlayerActionSequencer.Instance != null)
										{
											GameState gameState4 = state;
											if (state == null)
											{
												goto IL_0720;
											}
											GameState gameState5 = state;
											Action onApplyEffect = () =>
											{
												_003C_003E8__1.seqDone = true;
											};
											PlayerActionSequencer.Instance.PlayOrderSequence(gameState4.currentDanaPose, gameState5.currentDanaPose, onApplyEffect);
										}
										goto IL_0577;
									}
								}
							}
						}
					}
				}
				goto IL_0720;
				IL_0720:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01a0:
				return false;
				IL_074d:
				if ((object)TurnManager.Instance != null)
				{
					CommandDefinition commandDefinition = cmd;
					if (cmd == null)
					{
						goto IL_0720;
					}
					TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
				}
				if ((object)_003C_003E4__this != null)
				{
					_003C_003E4__this.CheckAndTriggerOrgasm();
					goto IL_01a0;
				}
				goto IL_0720;
				IL_0577:
				_003C_003Ec__DisplayClass37_0 obj6 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj6.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					string text3 = DanaCat(state);
					string baseKey = "dana.order.perform." + text3;
					DanaSay(baseKey, 1);
					bool flag4 = !_003CisDildo_003E5__3;
					string key2 = "cmd.log.order.vibe_push";
					if (!flag4)
					{
						key2 = "cmd.log.order.dildo_push";
					}
					string text4 = LangManager.T(key2);
					SystemLog.Log(text4, 1);
					float value = UnityEngine.Random.value;
					bool flag5 = 0.25f < value;
					float num = 0.25f - value;
					bool flag6 = num == 0f;
					bool flag7 = !flag5;
					bool flag8 = !flag6;
					bool flag9 = flag8 & flag7;
					_003CpushSuccess_003E5__8 = flag9;
					if ((object)_003C_003E4__this != null)
					{
						IEnumerator routine2 = _003C_003E4__this.PushOutStruggleCoroutine(_003Cdana_003E5__2, _003CbaseName_003E5__4);
						Coroutine coroutine2 = _003C_003E4__this.StartCoroutine(routine2);
						_003C_003E2__current = coroutine2;
						_003C_003E1__state = 2;
						return true;
					}
				}
				goto IL_0720;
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
		private sealed class _003CPushOutEjectCoroutine_003Ed__40 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DanaController dana;

			public CommandExecutor _003C_003E4__this;

			public string baseName;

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
			public _003CPushOutEjectCoroutine_003Ed__40(int _003C_003E1__state)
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
				//IL_0133: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_00ab: Expected I4, but got I8
				//IL_0220: Expected I4, but got Obj
				//IL_0052: Expected I4, but got I8
				//IL_0091: Expected I4, but got I8
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this != null)
						{
							_003C_003E4__this.SetToyStage(dana, baseName, 2);
							WaitForSeconds waitForSeconds = new WaitForSeconds(1.6f);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 2;
							return true;
						}
						goto IL_0212;
					}
					if ((nint)obj == 1)
					{
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this == null)
						{
							goto IL_0212;
						}
						_003C_003E4__this.SetToyStage(dana, baseName, -1);
					}
				}
				else
				{
					DanaController danaController = dana;
					_003C_003E1__state = -1;
					if ((object)dana != null)
					{
						DanaPoseState danaPoseState = danaController.State;
						if (danaController.State != null && danaPoseState.attachments != null)
						{
							if ((object)_003C_003E4__this != null)
							{
								_003C_003E4__this.SetToyStage(dana, baseName, 1);
								WaitForSeconds waitForSeconds2 = new WaitForSeconds(1.4f);
								_003C_003E2__current = waitForSeconds2;
								_003C_003E1__state = 1;
								return true;
							}
							goto IL_0212;
						}
					}
				}
				return false;
				IL_0212:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CPushOutStruggleCoroutine_003Ed__39 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DanaController dana;

			public CommandExecutor _003C_003E4__this;

			public string baseName;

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
			public _003CPushOutStruggleCoroutine_003Ed__39(int _003C_003E1__state)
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
				//IL_0012: Expected Obj, but got I8
				//IL_002c: Expected Obj, but got I8
				while (true)
				{
					int num = _003C_003E1__state;
					if (_003C_003E1__state > 6)
					{
						break;
					}
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ rdx_v1+45C800+v27 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v46 @ rcx_v3 (should have been resolved before IL gen)");
				}
				return false;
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
		private sealed class _003CRageQuitCoroutine_003Ed__56 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public DanaController dana;

			public CommandExecutor _003C_003E4__this;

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
			public _003CRageQuitCoroutine_003Ed__56(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_001e: Expected I4, but got I8
				//IL_0200: Expected I4, but got I8
				//IL_0228: Expected I4, but got Obj
				//IL_013a: Expected Obj, but got Ref
				//IL_0147: Invalid comparison between VT and I4
				//IL_019b: Expected VT, but got Ref
				if (_003C_003E1__state == 0)
				{
					GameState gameState = state;
					_003C_003E1__state = -1;
					if (state != null)
					{
						int rageThreshold = GameState.GetRageThreshold(gameState.obedienceLevel);
						if (rageThreshold > 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object arg = default;
							string baseKey = $"dana.rage_quit.{arg}";
							DanaSay(baseKey, 4);
						}
						string text = LangManager.T("refusal.rage_quit");
						SystemLog.Log(text, 4);
						if ((object)PlayerActionSequencer.Instance != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180482B60");
						}
						if (dana != null)
						{
							if ((object)_003C_003E4__this == null)
							{
								goto IL_021a;
							}
							object obj = default;
							ExpressionTokens? rageQuitTokens = ((CommandExecutor)(&obj)).GetRageQuitTokens((DanaController)(object)_003C_003E4__this, (GameState)(object)dana);
							if ((ExpressionTokens)rageQuitTokens != (ExpressionTokens)(object)0)
							{
								ExpressionTokens? expressionTokens = default;
								ExpressionTokens value = expressionTokens.Value;
								if ((object)dana == null)
								{
									goto IL_021a;
								}
								dana.SetTemporaryExpression((ExpressionTokens)(&obj), 999f);
							}
						}
						WaitForSeconds waitForSeconds = new WaitForSeconds(5f);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
					goto IL_021a;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if ((object)TurnManager.Instance != null)
					{
						TurnManager.Instance.RageQuitEnd();
					}
				}
				return false;
				IL_021a:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CRefusedAnalClenchAfterFartCoroutine_003Ed__43 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			private _003C_003Ec__DisplayClass43_0 _003C_003E8__1;

			public CommandExecutor _003C_003E4__this;

			private int _003CarBefore0_003E5__2;

			private int _003CexpBefore0_003E5__3;

			private float _003CorgBefore0_003E5__4;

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
			public _003CRefusedAnalClenchAfterFartCoroutine_003Ed__43(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_01b2: Expected I4, but got I8
				//IL_0210: Expected I4, but got I8
				//IL_0280: Unknown result type (might be due to invalid IL or missing references)
				//IL_0285: Expected Obj, but got Unknown
				//IL_03e2: Expected I4, but got Obj
				//IL_02e3: Expected F4, but got Obj
				//IL_0102: Expected VT, but got Ref
				//IL_010b: Expected Obj, but got I4
				//IL_03a3: Expected I4, but got Obj
				//IL_017c: Expected Obj, but got I4
				string text = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass43_0 obj = new _003C_003Ec__DisplayClass43_0();
					_003C_003E8__1 = obj;
					GameState gameState = state;
					_003CarBefore0_003E5__2 = gameState.arousal;
					GameState gameState2 = state;
					_003CexpBefore0_003E5__3 = gameState2.obedienceExp;
					GameState gameState3 = state;
					_003CorgBefore0_003E5__4 = gameState3.orgasm;
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					if (danaController != null)
					{
						GameState gameState4 = state;
						if (gameState4.fartFaceTurnsLeft <= 0)
						{
							string blush = default;
							string despise = default;
							ExpressionTokens expressionTokens = new ExpressionTokens("Head1", "3", "5-1", text, blush, despise);
							if ((object)danaController == null)
							{
								NullReferenceException ex = new NullReferenceException();
								return (byte)(int)ex != 0;
							}
						}
						object obj2 = default;
						danaController.SetTemporaryExpression((ExpressionTokens)(&obj2), 3f);
						object obj3 = 0;
					}
					_003C_003Ec__DisplayClass43_0 obj4 = _003C_003E8__1;
					obj4.seqDone = false;
					if ((object)PlayerActionSequencer.Instance != null)
					{
						GameState gameState5 = state;
						Action onApplyEffect = () =>
						{
							_003C_003E8__1.seqDone = true;
						};
						PlayerActionSequencer.Instance.PlayOrderRefusedSequence(gameState5.currentDanaPose, onApplyEffect);
						object obj3 = 0;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0324;
					}
					_003C_003E1__state = -1;
				}
				_003C_003Ec__DisplayClass43_0 obj5 = _003C_003E8__1;
				if (!obj5.seqDone)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				state.ChangeArousal(-4);
				ObedienceTier tier = state.GetTier();
				float num = (float)tier * 1.2f;
				float num2 = 30f - num;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
				GameState gameState6 = state;
				bool flag = (nint)state < 0;
				object obj7 = default;
				object obj6 = gameState6.obedienceExp - obj7;
				GameState gameState7 = state;
				object obj8 = null;
				if (!flag)
				{
					obj8 = obj6;
				}
				gameState7.obedienceExp = (int)obj8;
				string text2 = DanaCat(state);
				string baseKey = "dana.order.refuse." + text2;
				DanaSay(baseKey, 2);
				string text3 = LangManager.T("anal_clench.refuse_after_fart");
				string text4 = _003C_003E4__this.BuildRefuseDeltaSuffix(state, _003CarBefore0_003E5__2, _003CexpBefore0_003E5__3, (float)text);
				string text5 = text3 + text4;
				SystemLog.Log(text5);
				if ((object)TurnManager.Instance != null)
				{
					TurnManager.Instance.EndTurn(2.5f);
				}
				goto IL_0324;
				IL_0324:
				return false;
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
		private sealed class _003CRefusedAssShakeCoroutine_003Ed__128 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			private _003C_003Ec__DisplayClass128_0 _003C_003E8__1;

			private GameState _003Cstate_003E5__2;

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
			public _003CRefusedAssShakeCoroutine_003Ed__128(int _003C_003E1__state)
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
				//IL_019e: Expected I4, but got I8
				//IL_0355: Expected I4, but got Obj
				//IL_021b: Expected I4, but got I8
				//IL_02ba: Unknown result type (might be due to invalid IL or missing references)
				//IL_02bf: Expected Obj, but got Unknown
				//IL_0420: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass128_0 obj = new _003C_003Ec__DisplayClass128_0();
					_003C_003E8__1 = obj;
					GameStateManager gameStateManager = GameStateManager.Instance;
					GameState gameState = (((object)GameStateManager.Instance == null) ? null : gameStateManager.State);
					_003Cstate_003E5__2 = gameState;
					if (_003Cstate_003E5__2 == null)
					{
						goto IL_0339;
					}
					GameState gameState2 = _003Cstate_003E5__2;
					if (gameState2.currentDanaPose == DanaPose.B)
					{
						if ((object)_003C_003E4__this == null)
						{
							goto IL_0347;
						}
						bool forceShameful = default;
						_003C_003E4__this.TriggerOrderExpression(cmd, gameState2, Reaction.Refused, forceShameful);
						Reaction reaction = Reaction.Refused;
					}
					_003C_003Ec__DisplayClass128_0 obj2 = _003C_003E8__1;
					if (_003C_003E8__1 == null)
					{
						goto IL_0347;
					}
					obj2.sequenceDone = false;
					if ((object)PlayerActionSequencer.Instance != null)
					{
						GameState gameState3 = _003Cstate_003E5__2;
						if (_003Cstate_003E5__2 == null)
						{
							goto IL_0347;
						}
						Action onApplyEffect = () =>
						{
							_003C_003E8__1.sequenceDone = true;
						};
						PlayerActionSequencer.Instance.PlayOrderRefusedSequence(gameState3.currentDanaPose, onApplyEffect);
						Reaction reaction = Reaction.Performed;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0339;
					}
					_003C_003E1__state = -1;
				}
				_003C_003Ec__DisplayClass128_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj3.sequenceDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if (_003Cstate_003E5__2 != null)
					{
						_003Cstate_003E5__2.ChangeArousal(-4);
						GameState gameState4 = _003Cstate_003E5__2;
						if (_003Cstate_003E5__2 != null)
						{
							float num = (float)gameState4.obedienceLevel * 1.2f;
							float num2 = 30f - num;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
							GameState gameState5 = _003Cstate_003E5__2;
							bool flag = (nint)_003Cstate_003E5__2 < 0;
							if (_003Cstate_003E5__2 != null)
							{
								object obj5 = default;
								object obj4 = gameState5.obedienceExp - obj5;
								GameState gameState6 = _003Cstate_003E5__2;
								object obj6 = null;
								if (!flag)
								{
									obj6 = obj4;
								}
								gameState6.obedienceExp = (int)obj6;
								CommandDefinition commandDefinition = cmd;
								if (cmd != null)
								{
									string key = "reaction.refuse." + commandDefinition.id;
									string text = LangManager.T(key);
									SystemLog.Log(text);
									if ((object)TurnManager.Instance != null)
									{
										TurnManager.Instance.EndTurn(2.5f);
									}
									goto IL_0339;
								}
							}
						}
					}
				}
				goto IL_0347;
				IL_0339:
				return false;
				IL_0347:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CRefusedMasturbationCoroutine_003Ed__112 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			private _003C_003Ec__DisplayClass112_0 _003C_003E8__1;

			private GameState _003Cstate_003E5__2;

			private int _003CarBefore0_003E5__3;

			private int _003CexpBefore0_003E5__4;

			private float _003CorgBefore0_003E5__5;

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
			public _003CRefusedMasturbationCoroutine_003Ed__112(int _003C_003E1__state)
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
				//IL_01d6: Expected I4, but got I8
				//IL_0460: Expected I4, but got Obj
				//IL_0253: Expected I4, but got I8
				//IL_02f2: Unknown result type (might be due to invalid IL or missing references)
				//IL_02f7: Expected I4, but got Unknown
				//IL_0403: Expected F4, but got I4
				bool flag = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass112_0 obj = new _003C_003Ec__DisplayClass112_0();
					_003C_003E8__1 = obj;
					GameStateManager gameStateManager = GameStateManager.Instance;
					if ((object)GameStateManager.Instance != null)
					{
						gameStateManager = (GameStateManager)(object)gameStateManager.State;
					}
					_003Cstate_003E5__2 = (GameState)(object)gameStateManager;
					if (_003Cstate_003E5__2 != null)
					{
						GameState gameState = _003Cstate_003E5__2;
						_003CarBefore0_003E5__3 = gameState.arousal;
						if (gameState != null)
						{
							_003CexpBefore0_003E5__4 = gameState.obedienceExp;
							GameState gameState2 = _003Cstate_003E5__2;
							if (_003Cstate_003E5__2 != null)
							{
								_003CorgBefore0_003E5__5 = gameState2.orgasm;
								if ((object)_003C_003E4__this != null)
								{
									_003C_003E4__this.TriggerOrderExpression(cmd, _003Cstate_003E5__2, Reaction.Refused, flag);
									_003C_003Ec__DisplayClass112_0 obj2 = _003C_003E8__1;
									if (_003C_003E8__1 != null)
									{
										obj2.sequenceDone = false;
										bool flag2 = (object)PlayerActionSequencer.Instance == null;
										Reaction reaction = Reaction.Refused;
										if (!flag2)
										{
											GameState gameState3 = _003Cstate_003E5__2;
											if (_003Cstate_003E5__2 == null)
											{
												goto IL_0452;
											}
											Action onApplyEffect = () =>
											{
												_003C_003E8__1.sequenceDone = true;
											};
											PlayerActionSequencer.Instance.PlayOrderRefusedSequence(gameState3.currentDanaPose, onApplyEffect);
											reaction = Reaction.Performed;
										}
										goto IL_04d0;
									}
								}
							}
						}
						goto IL_0452;
					}
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					goto IL_04d0;
				}
				goto IL_0444;
				IL_0452:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0444:
				return false;
				IL_04d0:
				_003C_003Ec__DisplayClass112_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj3.sequenceDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if (_003Cstate_003E5__2 != null)
					{
						_003Cstate_003E5__2.ChangeArousal(-4);
						GameState gameState4 = _003Cstate_003E5__2;
						if (_003Cstate_003E5__2 != null)
						{
							float num = (float)gameState4.obedienceLevel * 1.2f;
							float num2 = 30f - num;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
							GameState gameState5 = _003Cstate_003E5__2;
							bool flag3 = (nint)_003Cstate_003E5__2 < 0;
							if (_003Cstate_003E5__2 != null)
							{
								object obj4 = default;
								int num3 = gameState5.obedienceExp - obj4;
								GameState gameState6 = _003Cstate_003E5__2;
								int obedienceExp = 0;
								if (!flag3)
								{
									obedienceExp = num3;
								}
								gameState6.obedienceExp = obedienceExp;
								string text = DanaCat(_003Cstate_003E5__2);
								string baseKey = "dana.order.refuse." + text;
								DanaSay(baseKey, 2);
								CommandDefinition commandDefinition = cmd;
								if (cmd != null)
								{
									string key = "reaction.refuse." + commandDefinition.id;
									string text2 = LangManager.T(key);
									if (text2 != null)
									{
										bool flag4 = text2.StartsWith("[");
										bool flag5 = !flag4;
										string text3 = text2;
										if (!flag5)
										{
											string text4 = LangManager.T("reaction.refuse.default");
											text3 = text4;
										}
										if ((object)_003C_003E4__this != null)
										{
											string text5 = _003C_003E4__this.BuildRefuseDeltaSuffix(_003Cstate_003E5__2, _003CarBefore0_003E5__3, _003CexpBefore0_003E5__4, flag ? 1 : 0);
											string text6 = text3 + text5;
											SystemLog.Log(text6);
											if ((object)TurnManager.Instance != null)
											{
												TurnManager.Instance.EndTurn(2.5f);
											}
											goto IL_0444;
										}
									}
								}
							}
						}
					}
				}
				goto IL_0452;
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
		private sealed class _003CRefusedOrderCoroutine_003Ed__48 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			private _003C_003Ec__DisplayClass48_0 _003C_003E8__1;

			public string commandId;

			private int _003CarBefore0_003E5__2;

			private int _003CexpBefore0_003E5__3;

			private float _003CorgBefore0_003E5__4;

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
			public _003CRefusedOrderCoroutine_003Ed__48(int _003C_003E1__state)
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
				//IL_01f0: Expected I4, but got I8
				//IL_044e: Expected I4, but got Obj
				//IL_026d: Expected I4, but got I8
				//IL_030c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0311: Expected I4, but got Unknown
				//IL_03f1: Expected F4, but got I4
				bool flag = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass48_0 obj = new _003C_003Ec__DisplayClass48_0();
					_003C_003E8__1 = obj;
					GameState gameState = state;
					if (state != null)
					{
						_003CarBefore0_003E5__2 = gameState.arousal;
						GameState gameState2 = state;
						if (state != null)
						{
							_003CexpBefore0_003E5__3 = gameState2.obedienceExp;
							GameState gameState3 = state;
							if (state != null)
							{
								_003CorgBefore0_003E5__4 = gameState3.orgasm;
								if ((object)_003C_003E4__this != null)
								{
									_003C_003E4__this.TriggerOrderExpression(cmd, state, Reaction.Refused, flag);
									bool flag2 = _003C_003E4__this.HandleRefusalStack(state);
									_003C_003Ec__DisplayClass48_0 obj2 = _003C_003E8__1;
									if (_003C_003E8__1 != null)
									{
										obj2.seqDone = false;
										GameState gameState4 = state;
										if (state != null)
										{
											Action onApplyEffect = () =>
											{
												_003C_003E8__1.seqDone = true;
											};
											if ((object)PlayerActionSequencer.Instance != null)
											{
												PlayerActionSequencer.Instance.PlayOrderRefusedSequence(gameState4.currentDanaPose, onApplyEffect);
												goto IL_0499;
											}
										}
									}
								}
							}
						}
					}
					goto IL_0440;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0432;
				}
				_003C_003E1__state = -1;
				goto IL_0499;
				IL_0499:
				_003C_003Ec__DisplayClass48_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj3.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if (state != null)
					{
						state.ChangeArousal(-4);
						GameState gameState5 = state;
						if (state != null)
						{
							float num = (float)gameState5.obedienceLevel * 1.2f;
							float num2 = 30f - num;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
							GameState gameState6 = state;
							bool flag3 = (nint)state < 0;
							if (state != null)
							{
								object obj4 = default;
								int num3 = gameState6.obedienceExp - obj4;
								GameState gameState7 = state;
								int obedienceExp = 0;
								if (!flag3)
								{
									obedienceExp = num3;
								}
								gameState7.obedienceExp = obedienceExp;
								string text = DanaCat(state);
								string baseKey = "dana.order.refuse." + text;
								DanaSay(baseKey, 2);
								string key = "reaction.refuse." + commandId;
								string text2 = LangManager.T(key);
								if (text2 != null)
								{
									bool flag4 = text2.StartsWith("[");
									bool flag5 = !flag4;
									string text3 = text2;
									if (!flag5)
									{
										string text4 = LangManager.T("reaction.refuse.default");
										text3 = text4;
									}
									if ((object)_003C_003E4__this != null)
									{
										string text5 = _003C_003E4__this.BuildRefuseDeltaSuffix(state, _003CarBefore0_003E5__2, _003CexpBefore0_003E5__3, flag ? 1 : 0);
										string text6 = text3 + text5;
										SystemLog.Log(text6);
										if ((object)TurnManager.Instance != null)
										{
											TurnManager.Instance.EndTurn(2.5f);
										}
										goto IL_0432;
									}
								}
							}
						}
					}
				}
				goto IL_0440;
				IL_0440:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0432:
				return false;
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
		private sealed class _003CRefusedOutfitCoroutine_003Ed__17 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

			public OutfitState targetState;

			public string commandId;

			private int _003CarBefore0_003E5__2;

			private int _003CexpBefore0_003E5__3;

			private float _003CorgBefore0_003E5__4;

			private OutfitState _003CprevState_003E5__5;

			private int _003Ctier_003E5__6;

			private DanaController _003Cdana_003E5__7;

			private PlayerController _003Cplayer_003E5__8;

			private string _003CfirstArm_003E5__9;

			private string _003CsecondArm_003E5__10;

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
			public _003CRefusedOutfitCoroutine_003Ed__17(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0008: Expected Obj, but got Ref
				//IL_001a: Expected Obj, but got I8
				//IL_0034: Expected Obj, but got I8
				object obj2 = default;
				object obj = (object)(&obj2);
				while (true)
				{
					_ = 0;
					int num = _003C_003E1__state;
					_ = 0;
					_ = 0;
					_ = 0;
					if (_003C_003E1__state > 7)
					{
						break;
					}
					object obj3 = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ rdx_v1+45E9C8+v46 @ rax_v3 (System.Int32)*4]");
					object obj4 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v68 @ rcx_v3 (should have been resolved before IL gen)");
				}
				return false;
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
		private sealed class _003CRefusedTouchCoroutine_003Ed__80 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public string commandId;

			public TouchCategory cat;

			public CommandExecutor _003C_003E4__this;

			public int tier;

			public CommandDefinition cmd;

			private int _003CarBefore0_003E5__2;

			private int _003CexpBefore0_003E5__3;

			private float _003CorgBefore0_003E5__4;

			private DanaController _003Cdana_003E5__5;

			private PlayerController _003Cplayer_003E5__6;

			private string _003CcoverArm_003E5__7;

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
			public _003CRefusedTouchCoroutine_003Ed__80(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_064e: Expected I4, but got I8
				//IL_091f: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_01cf: Expected I4, but got I8
				//IL_0065: Expected I4, but got I8
				//IL_0162: Expected F4, but got I4
				//IL_0319: Invalid comparison between VT and I4
				//IL_036d: Expected VT, but got Ref
				bool flag = _003C_003E1__state == 0;
				bool result;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						bool flag2 = (nint)obj != 1;
						result = false;
						if (flag2)
						{
							goto IL_093e;
						}
						GameState gameState = state;
						_003C_003E1__state = -1;
						if (state != null)
						{
							if (gameState.isParadeRest)
							{
								gameState.isParadeRest = false;
							}
							if (_003CcoverArm_003E5__7 != null && _003Cdana_003E5__5 != null)
							{
								DanaArmSelector.ApplyArm(_003Cdana_003E5__5, state);
							}
							if ((object)_003C_003E4__this != null)
							{
								int num = default;
								bool allowed = default;
								_003C_003E4__this.ApplyTouchEffects(cmd, state, cat, num, allowed);
								string deltaSuffix = _003C_003E4__this.BuildRefuseDeltaSuffix(state, _003CarBefore0_003E5__2, _003CexpBefore0_003E5__3, num);
								if ((object)TurnManager.Instance != null)
								{
									TurnManager.Instance.EndTurn(5f);
								}
								_003C_003E4__this.LogTouch(cmd, allowed: false, deltaSuffix);
								if ((object)PlayerActionSequencer.Instance != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180482B60");
								}
								result = false;
								goto IL_093e;
							}
						}
					}
					else
					{
						_003C_003E1__state = -1;
						if ((object)ReceptionSfxManager.Instance != null)
						{
							ReceptionSfxManager.Instance.PlayReactionRefuse();
						}
						string refuseCoverArm = TouchRefuseCoverRules.GetRefuseCoverArm(state, commandId, cat);
						_003CcoverArm_003E5__7 = refuseCoverArm;
						if (_003CcoverArm_003E5__7 != null && _003Cdana_003E5__5 != null)
						{
							if ((object)_003Cdana_003E5__5 == null)
							{
								goto IL_0911;
							}
							_003Cdana_003E5__5.SetArm(_003CcoverArm_003E5__7);
						}
						if (_003Cdana_003E5__5 != null)
						{
							GameState gameState2 = state;
							if (state == null)
							{
								goto IL_0911;
							}
							ObedienceTier obedienceTier = state.GetTier();
							object obj2 = default;
							ExpressionTokens? tokens_Refusal = ExpressionResolver.GetTokens_Refusal((DanaPose)(int)(&obj2), (ObedienceTier)gameState2.currentDanaPose);
							if ((ExpressionTokens)tokens_Refusal != (ExpressionTokens)(object)0)
							{
								ExpressionTokens? expressionTokens = default;
								ExpressionTokens value = expressionTokens.Value;
								if ((object)_003Cdana_003E5__5 == null)
								{
									goto IL_0911;
								}
								_003Cdana_003E5__5.SetTemporaryExpression((ExpressionTokens)(&obj2), 2.5f);
							}
						}
						if ((object)_003C_003E4__this != null)
						{
							bool flag3 = _003C_003E4__this.HandleRefusalStack(state);
							TouchPermission touchPermission = TouchPermissionTable.Get(tier, cat);
							string text = DanaCat(state);
							bool flag4 = touchPermission == TouchPermission.Refused;
							string text2 = "no";
							if (!flag4)
							{
								text2 = "cond";
							}
							string baseKey = "dana.touch.refuse." + text + "." + text2;
							DanaSay(baseKey, 2);
							if (!(_003Cplayer_003E5__6 != null))
							{
								goto IL_0607;
							}
							GameState gameState3 = state;
							if (state != null)
							{
								if (!gameState3.fingerInserted)
								{
									if ((object)_003Cplayer_003E5__6 != null)
									{
										_003Cplayer_003E5__6.SetPose("Player_stand");
										if ((object)_003Cplayer_003E5__6 != null)
										{
											_003Cplayer_003E5__6.SetBodyIndex(4);
											if ((object)_003Cplayer_003E5__6 != null)
											{
												_003Cplayer_003E5__6.SetArm("Arm1");
												GameState gameState4 = state;
												if (state != null)
												{
													float standOffsetForPose = PlayerActionSequencer.GetStandOffsetForPose(gameState4.currentDanaPose);
													if ((object)_003Cplayer_003E5__6 != null)
													{
														_003Cplayer_003E5__6.SetStandB4OffsetPixels(standOffsetForPose);
														goto IL_0607;
													}
												}
											}
										}
									}
								}
								else if ((object)_003Cplayer_003E5__6 != null)
								{
									_003Cplayer_003E5__6.SetPose("Player_squat");
									if ((object)_003Cplayer_003E5__6 != null)
									{
										_003Cplayer_003E5__6.SetBodyIndex(4);
										if ((object)_003Cplayer_003E5__6 != null)
										{
											_003Cplayer_003E5__6.SetArm("Arm12");
											goto IL_0607;
										}
									}
								}
							}
						}
					}
				}
				else
				{
					GameState gameState5 = state;
					_003C_003E1__state = -1;
					if (state != null)
					{
						gameState5.isWorkFocused = false;
						GameState gameState6 = state;
						if (state != null)
						{
							_003CarBefore0_003E5__2 = gameState6.arousal;
							GameState gameState7 = state;
							if (state != null)
							{
								_003CexpBefore0_003E5__3 = gameState7.obedienceExp;
								GameState gameState8 = state;
								if (state != null)
								{
									_003CorgBefore0_003E5__4 = gameState8.orgasm;
									if ((object)PlayerActionSequencer.Instance != null)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180482B60");
									}
									DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
									_003Cdana_003E5__5 = danaController;
									PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
									_003Cplayer_003E5__6 = playerController;
									GameState gameState9 = state;
									if (state != null)
									{
										TouchPoseInfo touchPoseInfo = TouchPoseTable.Get(commandId, gameState9.currentDanaPose, state);
										if (_003Cplayer_003E5__6 != null && touchPoseInfo != null)
										{
											if ((object)_003Cplayer_003E5__6 == null)
											{
												goto IL_0911;
											}
											_003Cplayer_003E5__6.SetPose(touchPoseInfo.playerPose);
											if (touchPoseInfo.bodyIndex >= 0)
											{
												if ((object)_003Cplayer_003E5__6 == null)
												{
													goto IL_0911;
												}
												_003Cplayer_003E5__6.SetBodyIndex(touchPoseInfo.bodyIndex);
											}
											if (!string.IsNullOrEmpty(touchPoseInfo.armName))
											{
												if ((object)_003Cplayer_003E5__6 == null)
												{
													goto IL_0911;
												}
												_003Cplayer_003E5__6.SetArm(touchPoseInfo.armName);
											}
										}
										WaitForSeconds waitForSeconds = new WaitForSeconds(0.5f);
										_003C_003E2__current = waitForSeconds;
										_003C_003E1__state = 1;
										goto IL_0a08;
									}
								}
							}
						}
					}
				}
				goto IL_0911;
				IL_093e:
				return result;
				IL_0a08:
				result = true;
				goto IL_093e;
				IL_0911:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0607:
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(2f);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 2;
				goto IL_0a08;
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
		private sealed class _003CResumeSexCoroutine_003Ed__107 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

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
			public _003CResumeSexCoroutine_003Ed__107(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_0313: Expected I4, but got I8
				//IL_0326: Expected I4, but got Obj
				//IL_01e2: Expected VT, but got Ref
				PlayerController playerController;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
					if (playerController != null)
					{
						GameState gameState = state;
						if (state != null)
						{
							if (!(gameState.lastCumshotBodyPart != "manko"))
							{
								goto IL_01e7;
							}
							if ((object)PlayerActionSequencer.Instance != null)
							{
								PlayerActionSequencer.Instance.EndSexCumshotFap();
							}
							if ((object)playerController != null)
							{
								playerController.SetPose("Player_sex");
								Transform transform = playerController.transform;
								if ((object)transform != null)
								{
									Transform transform2 = transform.Find("Player_sex");
									if (transform2 != null)
									{
										GameState gameState2 = state;
										if (state == null)
										{
											goto IL_0318;
										}
										float sexPoseXOffset = PlayerActionSequencer.GetSexPoseXOffset(gameState2.currentDanaPose);
										bool flag = sexPoseXOffset == 0f;
										Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 000000018045F40Dh\"");
										if (!flag)
										{
											if ((object)transform2 == null)
											{
												goto IL_0318;
											}
											Vector3 localPosition = transform2.localPosition;
											object obj = default;
											transform2.localPosition = (Vector3)(&obj);
										}
									}
									goto IL_01e7;
								}
							}
						}
						goto IL_0318;
					}
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
				}
				return false;
				IL_0318:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01e7:
				GameState gameState3 = state;
				if (state != null && (object)_003C_003E4__this != null)
				{
					float tempoPeriod = _003C_003E4__this.GetTempoPeriod(gameState3.currentSexTempo);
					if ((object)playerController != null)
					{
						playerController.StartBodyAlternation(tempoPeriod);
						if ((object)OngoingCommandRunner.Instance != null)
						{
							Action onTick = () =>
							{
								_003C_003E4__this.OnSexTick();
							};
							OngoingCommandRunner.Instance.StartOngoing("touch.sex", onTick);
						}
						string text = LangManager.T("cumshot.resumed");
						SystemLog.Log(text);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				goto IL_0318;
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
		private sealed class _003CShowMyDickStrainChoiceNextFrame_003Ed__151 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			public GameState state;

			private _003C_003Ec__DisplayClass151_0 _003C_003E8__1;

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
			public _003CShowMyDickStrainChoiceNextFrame_003Ed__151(int _003C_003E1__state)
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
				//IL_00dd: Expected I4, but got I8
				//IL_0236: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass151_0 obj = new _003C_003Ec__DisplayClass151_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass151_0 obj2 = _003C_003E8__1;
					obj2._003C_003E4__this = _003C_003E4__this;
					_003C_003Ec__DisplayClass151_0 obj3 = _003C_003E8__1;
					obj3.cmd = cmd;
					_003C_003Ec__DisplayClass151_0 obj4 = _003C_003E8__1;
					obj4.state = state;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if (ChoiceUI.Instance != null)
					{
						string[] array = new string[2];
						if (array.Length > 0)
						{
							array[0] = "choice.strain.push";
							if (array.Length > 1)
							{
								array[1] = "choice.strain.give_up";
								Action<int> onSelectedCallback = (int selected) =>
								{
									_003C_003E8__1._003C_003E4__this.OnMyDickStrainChoice(selected, _003C_003E8__1.cmd, _003C_003E8__1.state);
								};
								ChoiceUI.Instance.ShowChoice("choice.strain.title", array, onSelectedCallback);
								goto IL_01b8;
							}
						}
						IndexOutOfRangeException ex = new IndexOutOfRangeException();
						return (byte)(int)ex != 0;
					}
					_003C_003Ec__DisplayClass151_0 obj5 = _003C_003E8__1;
					_003C_003E4__this.OnMyDickStrainChoice(0, obj5.cmd, obj5.state);
				}
				goto IL_01b8;
				IL_01b8:
				return false;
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
		private sealed class _003CSnapOutFlowCoroutine_003Ed__139 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			private _003C_003Ec__DisplayClass139_0 _003C_003E8__1;

			public CommandExecutor _003C_003E4__this;

			private _003C_003Ec__DisplayClass139_1 _003C_003E8__2;

			private _003C_003Ec__DisplayClass139_2 _003C_003E8__3;

			public CommandDefinition cmd;

			private GameState _003Cstate_003E5__2;

			private DanaController _003Cdana_003E5__3;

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
			public _003CSnapOutFlowCoroutine_003Ed__139(int _003C_003E1__state)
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
				//IL_00aa: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0096: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_0934: Expected I4, but got Obj
				//IL_0082: Expected I4, but got I8
				//IL_006e: Expected I4, but got I8
				//IL_05ed: Expected Obj, but got I4
				//IL_06b4: Expected F4, but got I4
				CommandExecutor commandExecutor = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_0800;
					}
					object obj2 = obj - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_02e7;
					}
					if ((nint)obj2 == 1)
					{
						_003C_003E1__state = -1;
						goto IL_0518;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					GameStateManager gameStateManager = GameStateManager.Instance;
					GameState gameState = (((object)GameStateManager.Instance == null) ? null : gameStateManager.State);
					_003Cstate_003E5__2 = gameState;
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					_003Cdana_003E5__3 = danaController;
					if (_003Cstate_003E5__2 != null && _003Cdana_003E5__3 != null)
					{
						GameState gameState2 = _003Cstate_003E5__2;
						if (_003Cstate_003E5__2 != null)
						{
							if (!gameState2.vibeMeltdown)
							{
								if (!gameState2.isAfterOrgasm && gameState2.isDisturbed)
								{
									if (_003Cstate_003E5__2 != null)
									{
										if (gameState2.isInSex)
										{
											goto IL_0361;
										}
										_003C_003Ec__DisplayClass139_1 obj3 = new _003C_003Ec__DisplayClass139_1();
										_003C_003E8__2 = obj3;
										_003C_003Ec__DisplayClass139_1 obj4 = _003C_003E8__2;
										if (_003C_003E8__2 != null)
										{
											obj4.seqDone2 = false;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433420");
											PlayerActionSequencer playerActionSequencer = default;
											if ((object)playerActionSequencer != null)
											{
												GameState gameState3 = _003Cstate_003E5__2;
												if (_003Cstate_003E5__2 == null)
												{
													goto IL_0926;
												}
												GameState gameState4 = _003Cstate_003E5__2;
												Action onApplyEffect = () =>
												{
													_003C_003E8__2.seqDone2 = true;
												};
												playerActionSequencer.PlayOrderSequence(gameState3.currentDanaPose, gameState4.currentDanaPose, onApplyEffect);
											}
											goto IL_02e7;
										}
									}
								}
								else
								{
									if (gameState2.isInSex)
									{
										goto IL_0592;
									}
									_003C_003Ec__DisplayClass139_2 obj5 = new _003C_003Ec__DisplayClass139_2();
									_003C_003E8__3 = obj5;
									_003C_003Ec__DisplayClass139_2 obj6 = _003C_003E8__3;
									if (_003C_003E8__3 != null)
									{
										obj6.seqDone = false;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433420");
										PlayerActionSequencer playerActionSequencer2 = default;
										if ((object)playerActionSequencer2 != null)
										{
											GameState gameState5 = _003Cstate_003E5__2;
											if (_003Cstate_003E5__2 == null)
											{
												goto IL_0926;
											}
											GameState gameState6 = _003Cstate_003E5__2;
											Action onApplyEffect2 = () =>
											{
												_003C_003E8__3.seqDone = true;
											};
											playerActionSequencer2.PlayOrderSequence(gameState5.currentDanaPose, gameState6.currentDanaPose, onApplyEffect2);
										}
										goto IL_0518;
									}
								}
							}
							else
							{
								if (gameState2.isInSex)
								{
									goto IL_09d4;
								}
								_003C_003Ec__DisplayClass139_0 obj7 = new _003C_003Ec__DisplayClass139_0();
								_003C_003E8__1 = obj7;
								_003C_003Ec__DisplayClass139_0 obj8 = _003C_003E8__1;
								if (_003C_003E8__1 != null)
								{
									obj8.seqDoneV = false;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433420");
									PlayerActionSequencer playerActionSequencer3 = default;
									if ((object)playerActionSequencer3 != null)
									{
										GameState gameState7 = _003Cstate_003E5__2;
										if (_003Cstate_003E5__2 == null)
										{
											goto IL_0926;
										}
										GameState gameState8 = _003Cstate_003E5__2;
										Action onApplyEffect3 = () =>
										{
											_003C_003E8__1.seqDoneV = true;
										};
										playerActionSequencer3.PlayOrderSequence(gameState7.currentDanaPose, gameState8.currentDanaPose, onApplyEffect3);
									}
									goto IL_0800;
								}
							}
						}
						goto IL_0926;
					}
				}
				goto IL_03fc;
				IL_0592:
				float value = UnityEngine.Random.value;
				bool flag2 = 0.5f < value;
				float num = 0.5f - value;
				bool flag3 = num == 0f;
				bool flag4 = !flag2;
				bool flag5 = !flag3;
				object obj9 = flag5 & flag4;
				if (obj9 == null)
				{
					string text = LangManager.T("cmd.log.order.snap_out.fail");
					SystemLog.Log(text, 1);
				}
				else
				{
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0926;
					}
					_003C_003E4__this.RecoverFromAfterOrgasm(_003Cstate_003E5__2, _003Cdana_003E5__3, "cmd.log.order.snap_out");
				}
				if ((object)TurnManager.Instance != null)
				{
					CommandDefinition commandDefinition = cmd;
					if (cmd == null)
					{
						goto IL_0926;
					}
					TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
				}
				UnityEngine.Object.FindFirstObjectByType<CommandBox>()?.RefreshMainMenuIfShown();
				goto IL_03fc;
				IL_0361:
				GameState gameState9 = _003Cstate_003E5__2;
				if (_003Cstate_003E5__2 != null)
				{
					gameState9.isDisturbed = false;
					if ((object)_003Cdana_003E5__3 != null)
					{
						_003Cdana_003E5__3.ApplyResolvedExpression();
						if ((object)TurnManager.Instance != null)
						{
							TurnManager.Instance.EndTurn(5f);
						}
						goto IL_03db;
					}
				}
				goto IL_0926;
				IL_03fc:
				return false;
				IL_0518:
				_003C_003Ec__DisplayClass139_2 obj10 = _003C_003E8__3;
				if (_003C_003E8__3 != null)
				{
					if (!obj10.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 3;
						return true;
					}
					_003C_003E8__3 = null;
					goto IL_0592;
				}
				goto IL_0926;
				IL_0926:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0800:
				_003C_003Ec__DisplayClass139_0 obj11 = _003C_003E8__1;
				if (_003C_003E8__1 == null)
				{
					goto IL_0926;
				}
				if (!obj11.seqDoneV)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_003C_003E8__1 = null;
				goto IL_09d4;
				IL_02e7:
				_003C_003Ec__DisplayClass139_1 obj12 = _003C_003E8__2;
				if (_003C_003E8__2 != null)
				{
					if (!obj12.seqDone2)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 2;
						return true;
					}
					_003C_003E8__2 = null;
					goto IL_0361;
				}
				goto IL_0926;
				IL_09d4:
				if ((object)TurnManager.Instance != null)
				{
					TurnManager.Instance.EndTurn(5f);
				}
				GameState gameState10 = _003Cstate_003E5__2;
				if (_003Cstate_003E5__2 != null)
				{
					gameState10.vibeMeltdown = false;
					if ((object)_003C_003E4__this != null)
					{
						commandExecutor.vibeMeltdownGrace = true;
						if ((object)_003Cdana_003E5__3 != null)
						{
							_003Cdana_003E5__3.ApplyResolvedExpression();
							goto IL_03db;
						}
					}
				}
				goto IL_0926;
				IL_03db:
				string text2 = LangManager.T("disturb.recover");
				SystemLog.Log(text2, 1);
				goto IL_03fc;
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
		private sealed class _003CSpankCoroutine_003Ed__81 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

			public string commandId;

			private _003C_003Ec__DisplayClass81_0 _003C_003E8__1;

			public bool allowed;

			public int tier;

			public TouchCategory cat;

			public CommandDefinition cmd;

			private int _003CarBefore0_003E5__2;

			private int _003CexpBefore0_003E5__3;

			private float _003CorgBefore0_003E5__4;

			private DanaController _003Cdana_003E5__5;

			private string _003CcoverArm_003E5__6;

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
			public _003CSpankCoroutine_003Ed__81(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0225: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0866: Expected I4, but got Obj
				//IL_0211: Expected I4, but got I8
				//IL_0065: Expected I4, but got I8
				//IL_0162: Expected F4, but got I4
				//IL_0815: Expected F4, but got I4
				//IL_065b: Invalid comparison between VT and I4
				//IL_06af: Expected VT, but got Ref
				bool flag = _003C_003E1__state == 0;
				bool result;
				int num = default;
				bool flag3 = default;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_044d;
					}
					bool flag2 = (nint)obj != 1;
					result = false;
					if (flag2)
					{
						goto IL_0885;
					}
					GameState gameState = state;
					_003C_003E1__state = -1;
					if (state != null)
					{
						if (gameState.isParadeRest)
						{
							gameState.isParadeRest = false;
						}
						if (_003CcoverArm_003E5__6 != null && _003Cdana_003E5__5 != null)
						{
							DanaArmSelector.ApplyArm(_003Cdana_003E5__5, state);
						}
						if ((object)_003C_003E4__this != null)
						{
							_003C_003E4__this.ApplyTouchEffects(cmd, state, cat, num, flag3);
							string text = _003C_003E4__this.BuildRefuseDeltaSuffix(state, _003CarBefore0_003E5__2, _003CexpBefore0_003E5__3, num);
							if ((object)TurnManager.Instance != null)
							{
								TurnManager.Instance.EndTurn(5f);
							}
							string text2 = LangManager.T("reaction.angry.touch.spank");
							if (text2 != null)
							{
								bool flag4 = text2.StartsWith("[");
								bool flag5 = !flag4;
								string text3 = text2;
								if (!flag5)
								{
									string text4 = LangManager.T("reaction.refuse.default");
									text3 = text4;
								}
								string text5 = text3 + text;
								SystemLog.Log(text5);
								_003CcoverArm_003E5__6 = null;
								goto IL_09b8;
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass81_0 obj2 = new _003C_003Ec__DisplayClass81_0();
					_003C_003E8__1 = obj2;
					GameState gameState2 = state;
					if (state != null)
					{
						_003CarBefore0_003E5__2 = gameState2.arousal;
						GameState gameState3 = state;
						if (state != null)
						{
							_003CexpBefore0_003E5__3 = gameState3.obedienceExp;
							GameState gameState4 = state;
							if (state != null)
							{
								_003CorgBefore0_003E5__4 = gameState4.orgasm;
								GameState gameState5 = state;
								if (state != null)
								{
									if (gameState5.isWorkFocused)
									{
										gameState5.suppressWorkProgressThisTurn = true;
									}
									DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
									_003Cdana_003E5__5 = danaController;
									if ((object)_003C_003E4__this != null)
									{
										_003C_003E4__this.TriggerTouchExpression(commandId, state);
										_003C_003Ec__DisplayClass81_0 obj3 = _003C_003E8__1;
										if (_003C_003E8__1 != null)
										{
											obj3.seqDone = false;
											GameState gameState6 = state;
											if (state != null)
											{
												Action onApplyEffect = () =>
												{
													_003C_003E8__1.seqDone = true;
												};
												if ((object)PlayerActionSequencer.Instance != null)
												{
													PlayerActionSequencer.Instance.PlayTouchSequence(commandId, gameState6.currentDanaPose, onApplyEffect);
													goto IL_044d;
												}
											}
										}
									}
								}
							}
						}
					}
				}
				goto IL_0858;
				IL_044d:
				_003C_003Ec__DisplayClass81_0 obj4 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj4.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						goto IL_095e;
					}
					if (allowed)
					{
						TouchPermission touchPermission = TouchPermissionTable.Get(tier, cat);
						if (touchPermission != TouchPermission.Refused)
						{
							string text6 = DanaCat(state);
							bool flag6 = touchPermission == TouchPermission.Allowed;
							string text7 = "ok";
							if (!flag6)
							{
								text7 = "cond";
							}
							string baseKey = "dana.touch.accept." + text6 + "." + text7;
							DanaSay(baseKey, 1);
						}
						if ((object)_003C_003E4__this != null)
						{
							_003C_003E4__this.ApplyTouchEffects(cmd, state, cat, num, flag3);
							if ((object)TurnManager.Instance != null)
							{
								CommandDefinition commandDefinition = cmd;
								if (cmd == null)
								{
									goto IL_0858;
								}
								TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
							}
							_003C_003E4__this.LogTouch(cmd, allowed: true);
							goto IL_09b8;
						}
					}
					else
					{
						if ((object)ReceptionSfxManager.Instance != null)
						{
							ReceptionSfxManager.Instance.PlayReactionRefuse();
						}
						TouchPermission touchPermission2 = TouchPermissionTable.Get(tier, cat);
						string text8 = DanaCat(state);
						bool flag7 = touchPermission2 == TouchPermission.Refused;
						string text9 = "no";
						if (!flag7)
						{
							text9 = "cond";
						}
						string baseKey2 = "dana.touch.refuse." + text8 + "." + text9;
						DanaSay(baseKey2, 2);
						string refuseCoverArm = TouchRefuseCoverRules.GetRefuseCoverArm(state, commandId, cat);
						_003CcoverArm_003E5__6 = refuseCoverArm;
						if (_003CcoverArm_003E5__6 != null && _003Cdana_003E5__5 != null)
						{
							if ((object)_003Cdana_003E5__5 == null)
							{
								goto IL_0858;
							}
							_003Cdana_003E5__5.SetArm(_003CcoverArm_003E5__6);
						}
						if (_003Cdana_003E5__5 != null)
						{
							GameState gameState7 = state;
							if (state == null)
							{
								goto IL_0858;
							}
							ObedienceTier obedienceTier = state.GetTier();
							object obj5 = default;
							ExpressionTokens? tokens_Refusal = ExpressionResolver.GetTokens_Refusal((DanaPose)(int)(&obj5), (ObedienceTier)gameState7.currentDanaPose);
							if ((ExpressionTokens)tokens_Refusal != (ExpressionTokens)(object)0)
							{
								ExpressionTokens? expressionTokens = default;
								ExpressionTokens value = expressionTokens.Value;
								if ((object)_003Cdana_003E5__5 == null)
								{
									goto IL_0858;
								}
								_003Cdana_003E5__5.SetTemporaryExpression((ExpressionTokens)(&obj5), 2.5f);
							}
						}
						if ((object)_003C_003E4__this != null)
						{
							bool flag8 = _003C_003E4__this.HandleRefusalStack(state);
							WaitForSeconds waitForSeconds = new WaitForSeconds(2f);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 2;
							goto IL_095e;
						}
					}
				}
				goto IL_0858;
				IL_09b8:
				if ((object)PlayerActionSequencer.Instance != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180482B60");
				}
				result = false;
				goto IL_0885;
				IL_0885:
				return result;
				IL_0858:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_095e:
				result = true;
				goto IL_0885;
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
		private sealed class _003CStopOngoingFlowCoroutine_003Ed__98 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

			private GameState _003Cstate_003E5__2;

			private DanaController _003Cdana_003E5__3;

			private PlayerController _003Cplayer_003E5__4;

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
			public _003CStopOngoingFlowCoroutine_003Ed__98(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_040d: Expected I4, but got I8
				//IL_0026: Expected Obj, but got I4
				//IL_02ce: Expected I4, but got I8
				//IL_0b26: Expected I4, but got Obj
				//IL_003d: Unknown result type (might be due to invalid IL or missing references)
				//IL_0042: Expected Obj, but got Unknown
				//IL_009c: Expected I4, but got I8
				//IL_007f: Expected I4, but got I8
				//IL_0374: Expected F4, but got I4
				//IL_03c2: Expected VT, but got Ref
				//IL_0996: Expected VT, but got Ref
				//IL_06f1: Expected VT, but got Ref
				//IL_01bf: Expected VT, but got Ref
				//IL_0803: Expected VT, but got Ref
				//IL_086a: Expected VT, but got Obj
				//IL_0885: Expected VT, but got Obj
				//IL_08c6: Expected Obj, but got I
				CommandExecutor commandExecutor = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				string text = default;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						object obj2 = obj - 1;
						if (!flag)
						{
							if ((nint)obj2 == 1)
							{
								_003C_003E1__state = -1;
								return false;
							}
							goto IL_0abb;
						}
						_003C_003E1__state = -1;
						if ((object)_003Cplayer_003E5__4 != null)
						{
							Transform transform = _003Cplayer_003E5__4.transform;
							if ((object)transform != null)
							{
								Transform transform2 = transform.Find("Player_sex");
								if (transform2 != null)
								{
									GameState gameState = _003Cstate_003E5__2;
									if (_003Cstate_003E5__2 == null)
									{
										goto IL_0b18;
									}
									float sexPoseXOffset = PlayerActionSequencer.GetSexPoseXOffset(gameState.currentDanaPose);
									bool flag2 = sexPoseXOffset == 0f;
									Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 0000000180460A2Dh\"");
									if (!flag2)
									{
										if ((object)transform2 == null)
										{
											goto IL_0b18;
										}
										Vector3 localPosition = transform2.localPosition;
										object obj3 = default;
										transform2.localPosition = (Vector3)(&obj3);
									}
								}
								if ((object)_003Cplayer_003E5__4 != null)
								{
									_003Cplayer_003E5__4.SetPose("Player_stand");
									if ((object)_003Cplayer_003E5__4 != null)
									{
										_003Cplayer_003E5__4.SetBodyIndex(4);
										if ((object)_003Cplayer_003E5__4 != null)
										{
											_003Cplayer_003E5__4.SetArm("Arm1");
											GameState gameState2 = _003Cstate_003E5__2;
											if (_003Cstate_003E5__2 != null)
											{
												float standOffsetForPose = PlayerActionSequencer.GetStandOffsetForPose(gameState2.currentDanaPose);
												if ((object)_003Cplayer_003E5__4 != null)
												{
													_003Cplayer_003E5__4.SetStandB4OffsetPixels(standOffsetForPose);
													goto IL_0577;
												}
											}
										}
									}
								}
							}
						}
					}
					else
					{
						_003C_003E1__state = -1;
						if ((object)_003Cplayer_003E5__4 != null)
						{
							_003Cplayer_003E5__4.SetSexBody(1);
							if (_003Cstate_003E5__2 != null)
							{
								ObedienceCategory category = _003Cstate_003E5__2.GetCategory();
								SubmissionLevel sub = ExpressionResolver.ConvertCategory(category);
								GameState gameState3 = _003Cstate_003E5__2;
								if (_003Cstate_003E5__2 != null)
								{
									ArousalLevel arousalLevel = ExpressionResolver.GetArousalLevel(gameState3.arousal);
									if ((object)_003Cdana_003E5__3 != null)
									{
										ExpressionTokens tokens_Removed = ExpressionResolver.GetTokens_Removed(sub, arousalLevel);
										_003Cdana_003E5__3.SetTemporaryExpression((ExpressionTokens)(&text), 2f);
									}
									WaitForSeconds waitForSeconds = new WaitForSeconds(1f);
									_003C_003E2__current = waitForSeconds;
									_003C_003E1__state = 2;
									return true;
								}
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					GameStateManager gameStateManager = GameStateManager.Instance;
					if ((object)GameStateManager.Instance != null)
					{
						gameStateManager = (GameStateManager)(object)gameStateManager.State;
					}
					_003Cstate_003E5__2 = (GameState)(object)gameStateManager;
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					_003Cdana_003E5__3 = danaController;
					if (_003Cstate_003E5__2 == null)
					{
						goto IL_0abb;
					}
					bool isMasturbating = _003Cstate_003E5__2.IsMasturbating;
					GameState gameState4 = _003Cstate_003E5__2;
					if (!isMasturbating)
					{
						if (_003Cstate_003E5__2 != null)
						{
							if (gameState4.isAssShaking == isMasturbating)
							{
								if (gameState4.isInSex == isMasturbating)
								{
									string text2 = LangManager.T("ongoing.stopped");
									SystemLog.Log(text2, 1);
									goto IL_0a5c;
								}
								if (_003Cstate_003E5__2 != null)
								{
									gameState4.isInSex = false;
									PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
									_003Cplayer_003E5__4 = playerController;
									if (_003Cplayer_003E5__4 == null)
									{
										goto IL_0577;
									}
									if ((object)_003Cplayer_003E5__4 != null)
									{
										_003Cplayer_003E5__4.StopBodyAlternation();
										if ((object)_003Cplayer_003E5__4 != null)
										{
											_003Cplayer_003E5__4.SetSexBody(0);
											WaitForSeconds waitForSeconds2 = new WaitForSeconds(1f);
											_003C_003E2__current = waitForSeconds2;
											_003C_003E1__state = 1;
											return true;
										}
									}
								}
							}
							else
							{
								ExpressionTokens tokens_ShamefulOrderStop = default;
								if (gameState4.currentDanaPose == DanaPose.B)
								{
									ObedienceCategory category2 = _003Cstate_003E5__2.GetCategory();
									SubmissionLevel sub2 = ExpressionResolver.ConvertCategory(category2);
									if ((object)_003Cdana_003E5__3 != null)
									{
										tokens_ShamefulOrderStop = ExpressionResolver.GetTokens_ShamefulOrderStop(sub2);
										_003Cdana_003E5__3.SetTemporaryExpression((ExpressionTokens)(&text), 3f);
									}
								}
								GameState gameState5 = _003Cstate_003E5__2;
								if (_003Cstate_003E5__2 != null)
								{
									gameState5.isAssShaking = false;
									DanaController danaController2 = _003Cdana_003E5__3;
									if ((object)_003Cdana_003E5__3 != null)
									{
										DanaPoseState danaPoseState = danaController2.State;
										if (danaController2.State != null && danaPoseState.spermOnDress != null)
										{
											List<string> activeNames = danaPoseState.spermOnDress.GetActiveNames();
											if (activeNames == null)
											{
												goto IL_0b18;
											}
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
											List<object>.Enumerator enumerator = default;
											while (enumerator.MoveNext())
											{
												bool flag3 = tokens_ShamefulOrderStop.eye == null;
												List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
												if (!flag3)
												{
													if (tokens_ShamefulOrderStop.eye.StartsWith("ShakeAss"))
													{
														DanaController danaController3 = _003Cdana_003E5__3;
														bool flag4 = (object)_003Cdana_003E5__3 == null;
														enumerator2 = (List<object>.Enumerator)tokens_ShamefulOrderStop.eye;
														if (flag4)
														{
															throw new NullReferenceException();
														}
														enumerator2 = (List<object>.Enumerator)danaController3.State;
														if (danaController3.State == null)
														{
															throw new NullReferenceException();
														}
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v258 @ rcx_v42 (System.Collections.Generic.List`1<System.Object>+Enumerator<System.Object>)+38]");
														((MultiToggle)0).Set(tokens_ShamefulOrderStop.eye, active: false);
													}
													continue;
												}
												throw new NullReferenceException();
											}
											((List<string>.Enumerator*)(&enumerator))->Dispose();
										}
									}
									string text3 = LangManager.T("ongoing.stopped.ass_shake");
									SystemLog.Log(text3, 1);
									if ((object)_003C_003E4__this != null)
									{
										commandExecutor.lastAssShakeLogGameTime = -999f;
										goto IL_0a5c;
									}
								}
							}
						}
					}
					else if (_003Cstate_003E5__2 != null)
					{
						if (gameState4.masturbationWasStrained)
						{
							ObedienceCategory category3 = _003Cstate_003E5__2.GetCategory();
							SubmissionLevel sub3 = ExpressionResolver.ConvertCategory(category3);
							if ((object)_003Cdana_003E5__3 != null)
							{
								ExpressionTokens tokens_ShamefulOrderStop2 = ExpressionResolver.GetTokens_ShamefulOrderStop(sub3);
								_003Cdana_003E5__3.SetTemporaryExpression((ExpressionTokens)(&text), 3f);
							}
						}
						GameState gameState6 = _003Cstate_003E5__2;
						if (_003Cstate_003E5__2 != null)
						{
							gameState6.masturbationWasStrained = false;
							GameState gameState7 = _003Cstate_003E5__2;
							if (_003Cstate_003E5__2 != null)
							{
								gameState7.currentMasturbation = MasturbationType.None;
								string text4 = LangManager.T("ongoing.stopped.masturbation");
								SystemLog.Log(text4, 1);
								if ((object)_003C_003E4__this != null)
								{
									commandExecutor.lastMasturbationLogGameTime = -999f;
									goto IL_0a5c;
								}
							}
						}
					}
				}
				goto IL_0b18;
				IL_0a5c:
				if (_003Cdana_003E5__3 != null)
				{
					DanaArmSelector.ApplyArm(_003Cdana_003E5__3, _003Cstate_003E5__2);
				}
				_003C_003E2__current = null;
				_003C_003E1__state = 3;
				return true;
				IL_0abb:
				return false;
				IL_0b18:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0577:
				string text5 = LangManager.T("ongoing.stopped.sex");
				SystemLog.Log(text5, 1);
				if ((object)_003C_003E4__this != null)
				{
					commandExecutor.lastSexLogGameTime = -999f;
					_003Cplayer_003E5__4 = null;
					goto IL_0a5c;
				}
				goto IL_0b18;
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
		private sealed class _003CStopSexAfterCumshotCoroutine_003Ed__108 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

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
			public _003CStopSexAfterCumshotCoroutine_003Ed__108(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_001e: Expected I4, but got I8
				//IL_0379: Expected I4, but got I8
				//IL_038c: Expected I4, but got Obj
				//IL_0228: Expected VT, but got Ref
				CommandExecutor commandExecutor = _003C_003E4__this;
				PlayerController playerController;
				if (_003C_003E1__state == 0)
				{
					GameState gameState = state;
					_003C_003E1__state = -1;
					if (state != null)
					{
						gameState.isInSex = false;
						playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
						if (!(playerController != null))
						{
							goto IL_02a9;
						}
						GameState gameState2 = state;
						if (state != null)
						{
							if (!(gameState2.lastCumshotBodyPart == "manko"))
							{
								if ((object)PlayerActionSequencer.Instance != null)
								{
									PlayerActionSequencer.Instance.EndSexCumshotFap();
								}
								if ((object)playerController != null)
								{
									goto IL_022d;
								}
							}
							else if ((object)playerController != null)
							{
								Transform transform = playerController.transform;
								if ((object)transform != null)
								{
									Transform transform2 = transform.Find("Player_sex");
									if (transform2 != null)
									{
										GameState gameState3 = state;
										if (state == null)
										{
											goto IL_037e;
										}
										float sexPoseXOffset = PlayerActionSequencer.GetSexPoseXOffset(gameState3.currentDanaPose);
										bool flag = sexPoseXOffset == 0f;
										Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001804613A6h\"");
										if (!flag)
										{
											if ((object)transform2 == null)
											{
												goto IL_037e;
											}
											Vector3 localPosition = transform2.localPosition;
											object obj = default;
											transform2.localPosition = (Vector3)(&obj);
										}
									}
									goto IL_022d;
								}
							}
						}
					}
					goto IL_037e;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
				}
				return false;
				IL_022d:
				playerController.SetPose("Player_stand");
				playerController.SetBodyIndex(4);
				playerController.SetArm("Arm1");
				GameState gameState4 = state;
				if (state != null)
				{
					float standOffsetForPose = PlayerActionSequencer.GetStandOffsetForPose(gameState4.currentDanaPose);
					playerController.SetStandB4OffsetPixels(standOffsetForPose);
					goto IL_02a9;
				}
				goto IL_037e;
				IL_037e:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_02a9:
				string text = LangManager.T("ongoing.stopped.sex");
				SystemLog.Log(text, 1);
				if ((object)_003C_003E4__this != null)
				{
					commandExecutor.lastSexLogGameTime = -999f;
					UnityEngine.Object.FindFirstObjectByType<CommandBox>()?.RefreshMainMenuIfShown();
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				goto IL_037e;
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
		private sealed class _003CStrainFailedAssShakeCoroutine_003Ed__130 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			private _003C_003Ec__DisplayClass130_0 _003C_003E8__1;

			private int _003CarBefore0_003E5__2;

			private int _003CexpBefore0_003E5__3;

			private float _003CorgBefore0_003E5__4;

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
			public _003CStrainFailedAssShakeCoroutine_003Ed__130(int _003C_003E1__state)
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
				//IL_0229: Expected I4, but got I8
				//IL_0406: Expected I4, but got Obj
				//IL_02a6: Expected I4, but got I8
				//IL_03a9: Expected F4, but got I4
				bool flag = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass130_0 obj = new _003C_003Ec__DisplayClass130_0();
					_003C_003E8__1 = obj;
					GameState gameState = state;
					if (state != null)
					{
						_003CarBefore0_003E5__2 = gameState.arousal;
						GameState gameState2 = state;
						if (state != null)
						{
							_003CexpBefore0_003E5__3 = gameState2.obedienceExp;
							GameState gameState3 = state;
							if (state != null)
							{
								_003CorgBefore0_003E5__4 = gameState3.orgasm;
								GameState gameState4 = state;
								if (state != null)
								{
									if (gameState4.currentDanaPose == DanaPose.B)
									{
										if ((object)_003C_003E4__this == null)
										{
											goto IL_03f8;
										}
										_003C_003E4__this.TriggerOrderExpression(cmd, state, Reaction.Refused, flag);
									}
									_003C_003Ec__DisplayClass130_0 obj2 = _003C_003E8__1;
									if (_003C_003E8__1 != null)
									{
										obj2.seqDone = false;
										GameState gameState5 = state;
										if (state != null)
										{
											Action onApplyEffect = () =>
											{
												_003C_003E8__1.seqDone = true;
											};
											if ((object)PlayerActionSequencer.Instance != null)
											{
												PlayerActionSequencer.Instance.PlayOrderRefusedSequence(gameState5.currentDanaPose, onApplyEffect);
												goto IL_0451;
											}
										}
									}
								}
							}
						}
					}
					goto IL_03f8;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_03ea;
				}
				_003C_003E1__state = -1;
				goto IL_0451;
				IL_0451:
				_003C_003Ec__DisplayClass130_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj3.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if (state != null)
					{
						state.ChangeArousal(-6);
						GameState gameState6 = state;
						bool flag2 = (nint)state < 0;
						if (state != null)
						{
							int num = gameState6.obedienceExp + -10;
							int obedienceExp = 0;
							if (!flag2)
							{
								obedienceExp = num;
							}
							gameState6.obedienceExp = obedienceExp;
							string text = DanaCat(state);
							string baseKey = "dana.order.refuse." + text;
							DanaSay(baseKey, 2);
							CommandDefinition commandDefinition = cmd;
							if (cmd != null)
							{
								string key = "reaction.refuse." + commandDefinition.id;
								string text2 = LangManager.T(key);
								if ((object)_003C_003E4__this != null)
								{
									string text3 = _003C_003E4__this.BuildRefuseDeltaSuffix(state, _003CarBefore0_003E5__2, _003CexpBefore0_003E5__3, flag ? 1 : 0);
									string text4 = text2 + text3;
									SystemLog.Log(text4);
									if ((object)TurnManager.Instance != null)
									{
										TurnManager.Instance.EndTurn(2.5f);
									}
									goto IL_03ea;
								}
							}
						}
					}
				}
				goto IL_03f8;
				IL_03ea:
				return false;
				IL_03f8:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CStrainFailedCoroutine_003Ed__34 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			private _003C_003Ec__DisplayClass34_0 _003C_003E8__1;

			public string commandId;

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
			public _003CStrainFailedCoroutine_003Ed__34(int _003C_003E1__state)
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
				//IL_0171: Expected I4, but got I8
				//IL_02d9: Expected I4, but got Obj
				//IL_01ee: Expected I4, but got I8
				//IL_023b: Expected Obj, but got I4
				//IL_0355: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass34_0 obj = new _003C_003Ec__DisplayClass34_0();
					_003C_003E8__1 = obj;
					if (state != null && (object)_003C_003E4__this != null)
					{
						bool forceShameful = default;
						_003C_003E4__this.TriggerOrderExpression(cmd, state, Reaction.Refused, forceShameful);
						bool flag = _003C_003E4__this.HandleRefusalStack(state);
						_003C_003Ec__DisplayClass34_0 obj2 = _003C_003E8__1;
						if (_003C_003E8__1 != null)
						{
							obj2.seqDone = false;
							GameState gameState = state;
							if (state != null)
							{
								Action onApplyEffect = () =>
								{
									_003C_003E8__1.seqDone = true;
								};
								if ((object)PlayerActionSequencer.Instance != null)
								{
									PlayerActionSequencer.Instance.PlayOrderRefusedSequence(gameState.currentDanaPose, onApplyEffect);
									goto IL_031a;
								}
							}
						}
					}
					goto IL_02cb;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_02bd;
				}
				_003C_003E1__state = -1;
				goto IL_031a;
				IL_031a:
				_003C_003Ec__DisplayClass34_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj3.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if (state != null)
					{
						state.ChangeArousal(-6);
						GameState gameState2 = state;
						bool flag2 = (nint)state < 0;
						if (state != null)
						{
							object obj4 = gameState2.obedienceExp + -10;
							object obj5 = null;
							if (!flag2)
							{
								obj5 = obj4;
							}
							gameState2.obedienceExp = (int)obj5;
							string key = "reaction.refuse." + commandId;
							string text = LangManager.T(key);
							if (text != null)
							{
								bool flag3 = text.StartsWith("[");
								bool flag4 = !flag3;
								string text2 = text;
								if (!flag4)
								{
									string text3 = LangManager.T("reaction.refuse.default");
									text2 = text3;
								}
								SystemLog.Log(text2);
								if ((object)TurnManager.Instance != null)
								{
									TurnManager.Instance.EndTurn(2.5f);
								}
								goto IL_02bd;
							}
						}
					}
				}
				goto IL_02cb;
				IL_02bd:
				return false;
				IL_02cb:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CStrainFailedMasturbationCoroutine_003Ed__115 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			private _003C_003Ec__DisplayClass115_0 _003C_003E8__1;

			public string commandId;

			private int _003CarBefore0_003E5__2;

			private int _003CexpBefore0_003E5__3;

			private float _003CorgBefore0_003E5__4;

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
			public _003CStrainFailedMasturbationCoroutine_003Ed__115(int _003C_003E1__state)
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
				//IL_01d6: Expected I4, but got I8
				//IL_03d3: Expected I4, but got Obj
				//IL_0253: Expected I4, but got I8
				//IL_0376: Expected F4, but got I4
				bool flag = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass115_0 obj = new _003C_003Ec__DisplayClass115_0();
					_003C_003E8__1 = obj;
					GameState gameState = state;
					if (state != null)
					{
						_003CarBefore0_003E5__2 = gameState.arousal;
						GameState gameState2 = state;
						if (state != null)
						{
							_003CexpBefore0_003E5__3 = gameState2.obedienceExp;
							GameState gameState3 = state;
							if (state != null)
							{
								_003CorgBefore0_003E5__4 = gameState3.orgasm;
								if ((object)_003C_003E4__this != null)
								{
									_003C_003E4__this.TriggerOrderExpression(cmd, state, Reaction.Refused, flag);
									_003C_003Ec__DisplayClass115_0 obj2 = _003C_003E8__1;
									if (_003C_003E8__1 != null)
									{
										obj2.seqDone = false;
										GameState gameState4 = state;
										if (state != null)
										{
											Action onApplyEffect = () =>
											{
												_003C_003E8__1.seqDone = true;
											};
											if ((object)PlayerActionSequencer.Instance != null)
											{
												PlayerActionSequencer.Instance.PlayOrderRefusedSequence(gameState4.currentDanaPose, onApplyEffect);
												goto IL_041e;
											}
										}
									}
								}
							}
						}
					}
					goto IL_03c5;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_03b7;
				}
				_003C_003E1__state = -1;
				goto IL_041e;
				IL_041e:
				_003C_003Ec__DisplayClass115_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj3.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if (state != null)
					{
						state.ChangeArousal(-6);
						GameState gameState5 = state;
						bool flag2 = (nint)state < 0;
						if (state != null)
						{
							int num = gameState5.obedienceExp + -10;
							int obedienceExp = 0;
							if (!flag2)
							{
								obedienceExp = num;
							}
							gameState5.obedienceExp = obedienceExp;
							string text = DanaCat(state);
							string baseKey = "dana.order.refuse." + text;
							DanaSay(baseKey, 2);
							string key = "reaction.refuse." + commandId;
							string text2 = LangManager.T(key);
							if (text2 != null)
							{
								bool flag3 = text2.StartsWith("[");
								bool flag4 = !flag3;
								string text3 = text2;
								if (!flag4)
								{
									string text4 = LangManager.T("reaction.refuse.default");
									text3 = text4;
								}
								if ((object)_003C_003E4__this != null)
								{
									string text5 = _003C_003E4__this.BuildRefuseDeltaSuffix(state, _003CarBefore0_003E5__2, _003CexpBefore0_003E5__3, flag ? 1 : 0);
									string text6 = text3 + text5;
									SystemLog.Log(text6);
									if ((object)TurnManager.Instance != null)
									{
										TurnManager.Instance.EndTurn(2.5f);
									}
									goto IL_03b7;
								}
							}
						}
					}
				}
				goto IL_03c5;
				IL_03b7:
				return false;
				IL_03c5:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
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
		private sealed class _003CSubscribeToTurnEndedNextFrame_003Ed__9 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandExecutor _003C_003E4__this;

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
			public _003CSubscribeToTurnEndedNextFrame_003Ed__9(int _003C_003E1__state)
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
				//IL_005d: Expected I4, but got I8
				//IL_00b6: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if (TurnManager.Instance != null)
					{
						Action<float> value = _003C_003E4__this.OnTurnEndedHandler;
						if ((object)TurnManager.Instance == null)
						{
							NullReferenceException ex = new NullReferenceException();
							return (byte)(int)ex != 0;
						}
						TurnManager.Instance.OnTurnEnded += value;
					}
				}
				return false;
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
		private sealed class _003CUncoverFlowCoroutine_003Ed__65 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public bool isBoobs;

			public GameState state;

			public bool isManko;

			private _003C_003Ec__DisplayClass65_0 _003C_003E8__1;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			public bool isStrained;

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
			public _003CUncoverFlowCoroutine_003Ed__65(int _003C_003E1__state)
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
				//IL_022d: Expected I4, but got I8
				//IL_034d: Expected I4, but got Obj
				//IL_0316: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass65_0 obj = new _003C_003Ec__DisplayClass65_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass65_0 obj2 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj2.isBoobs = isBoobs;
						_003C_003Ec__DisplayClass65_0 obj3 = _003C_003E8__1;
						if (_003C_003E8__1 != null)
						{
							obj3.state = state;
							_003C_003Ec__DisplayClass65_0 obj4 = _003C_003E8__1;
							if (_003C_003E8__1 != null)
							{
								obj4.isManko = isManko;
								_003C_003Ec__DisplayClass65_0 obj5 = _003C_003E8__1;
								DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
								if (_003C_003E8__1 != null)
								{
									obj5.dana = dana;
									_003C_003Ec__DisplayClass65_0 obj6 = _003C_003E8__1;
									if (_003C_003E8__1 != null)
									{
										obj6.seqDone = false;
										_003C_003Ec__DisplayClass65_0 obj7 = _003C_003E8__1;
										if (_003C_003E8__1 != null)
										{
											GameState gameState = obj7.state;
											if (obj7.state != null)
											{
												Action onApplyEffect = () =>
												{
													GameState gameState2 = _003C_003E8__1.state;
													if (!_003C_003E8__1.isBoobs)
													{
														if (!_003C_003E8__1.isManko)
														{
															gameState2.isCoveringAss = false;
														}
														else
														{
															gameState2.isCoveringManko = false;
														}
													}
													else
													{
														gameState2.isCoveringBoobs = false;
													}
													DanaArmSelector.ApplyArm(_003C_003E8__1.dana, _003C_003E8__1.state);
													_003C_003E8__1.seqDone = true;
												};
												if ((object)PlayerActionSequencer.Instance != null)
												{
													PlayerActionSequencer.Instance.PlayOrderSequence(gameState.currentDanaPose, gameState.currentDanaPose, onApplyEffect);
													goto IL_037e;
												}
											}
										}
									}
								}
							}
						}
					}
					goto IL_033f;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0331;
				}
				_003C_003E1__state = -1;
				goto IL_037e;
				IL_033f:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0331:
				return false;
				IL_037e:
				_003C_003Ec__DisplayClass65_0 obj8 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj8.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if (_003C_003E8__1 != null && (object)_003C_003E4__this != null)
					{
						_003C_003E4__this.ApplyOrderEffects(cmd, obj8.state, isStrained);
						if ((object)TurnManager.Instance != null)
						{
							CommandDefinition commandDefinition = cmd;
							if (cmd == null)
							{
								goto IL_033f;
							}
							TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
						}
						_003C_003E4__this.LogCommand(cmd);
						goto IL_0331;
					}
				}
				goto IL_033f;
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
		private sealed class _003CVibeOffCoroutine_003Ed__93 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			private _003C_003Ec__DisplayClass93_0 _003C_003E8__1;

			public CommandExecutor _003C_003E4__this;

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
			public _003CVibeOffCoroutine_003Ed__93(int _003C_003E1__state)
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
				//IL_00ff: Expected I4, but got I8
				//IL_01b3: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass93_0 obj = new _003C_003Ec__DisplayClass93_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass93_0 obj2 = _003C_003E8__1;
					if (_003C_003E8__1 == null)
					{
						goto IL_01a5;
					}
					obj2.seqDone = false;
					if ((object)PlayerActionSequencer.Instance != null)
					{
						GameState gameState = state;
						if (state == null)
						{
							goto IL_01a5;
						}
						Action onApplyEffect = () =>
						{
							_003C_003E8__1.seqDone = true;
						};
						PlayerActionSequencer.Instance.PlayTouchSequence("touch.vibe_off", gameState.currentDanaPose, onApplyEffect);
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0197;
					}
					_003C_003E1__state = -1;
				}
				_003C_003Ec__DisplayClass93_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj3.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if ((object)_003C_003E4__this != null)
					{
						_003C_003E4__this.StopVibeOn(state, logOff: true);
						if ((object)TurnManager.Instance != null)
						{
							TurnManager.Instance.EndTurn(3f);
						}
						goto IL_0197;
					}
				}
				goto IL_01a5;
				IL_01a5:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0197:
				return false;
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
		private sealed class _003CWorkDisturbedDelayedTrigger_003Ed__76 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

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
			public _003CWorkDisturbedDelayedTrigger_003Ed__76(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_0074: Expected I4, but got I8
				//IL_027e: Expected I4, but got Obj
				//IL_00f4: Expected VT, but got Ref
				//IL_01fb: Expected VT, but got Obj
				//IL_0226: Expected VT, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					WaitForSeconds waitForSeconds = new WaitForSeconds(1f);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					if (danaController != null)
					{
						if ((object)danaController == null)
						{
							NullReferenceException ex = new NullReferenceException();
							return (byte)(int)ex != 0;
						}
						Transform transform = danaController.transform;
						object obj = default;
						float randomness = default;
						bool snapping = default;
						bool fadeOut = default;
						ShakeRandomnessMode randomnessMode = default;
						Tweener tweener = transform.DOShakePosition(0.2f, (Vector3)(&obj), 2, randomness, snapping, fadeOut, randomnessMode);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AD4]");
						if ((nint)0 == 0)
						{
							_ = 1;
						}
						ExpressionTokens expressionTokens = ExpressionTokens.HeadOnly("Head3");
						GameStateManager gameStateManager = GameStateManager.Instance;
						if ((object)GameStateManager.Instance != null)
						{
							GameState gameState = gameStateManager.State;
							if (gameStateManager.State != null && (gameState.isAfterOrgasm || gameState.vibeMeltdown))
							{
								goto IL_02a0;
							}
						}
						if (danaController.temporaryExpressionCoroutine != null)
						{
							danaController.StopCoroutine(danaController.temporaryExpressionCoroutine);
						}
						danaController.currentTemporaryTokens = (ExpressionTokens)expressionTokens.head;
						_ = expressionTokens.eye;
						_ = expressionTokens.blush;
						DanaController._003CTemporaryExpressionCoroutine_003Ed__44 obj2 = new DanaController._003CTemporaryExpressionCoroutine_003Ed__44(0)
						{
							_003C_003E1__state = 0,
							_003C_003E4__this = danaController,
							tokens = (ExpressionTokens)expressionTokens.head
						};
						_ = expressionTokens.eye;
						_ = expressionTokens.blush;
						obj2.duration = 60f;
						Coroutine temporaryExpressionCoroutine = danaController.StartCoroutine(obj2);
						danaController.temporaryExpressionCoroutine = temporaryExpressionCoroutine;
					}
				}
				goto IL_02a0;
				IL_02a0:
				return false;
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
		private sealed class _003CWorkFocusFlowCoroutine_003Ed__63 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameState state;

			private _003C_003Ec__DisplayClass63_0 _003C_003E8__1;

			public CommandExecutor _003C_003E4__this;

			public CommandDefinition cmd;

			public bool isStrained;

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
			public _003CWorkFocusFlowCoroutine_003Ed__63(int _003C_003E1__state)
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
				//IL_01bd: Expected I4, but got I8
				//IL_02dd: Expected I4, but got Obj
				//IL_02a6: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass63_0 obj = new _003C_003Ec__DisplayClass63_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass63_0 obj2 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj2.state = state;
						_003C_003Ec__DisplayClass63_0 obj3 = _003C_003E8__1;
						DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						if (_003C_003E8__1 != null)
						{
							obj3.dana = dana;
							_003C_003Ec__DisplayClass63_0 obj4 = _003C_003E8__1;
							if (_003C_003E8__1 != null)
							{
								obj4.seqDone = false;
								_003C_003Ec__DisplayClass63_0 obj5 = _003C_003E8__1;
								if (_003C_003E8__1 != null)
								{
									GameState gameState = obj5.state;
									if (obj5.state != null)
									{
										Action onApplyEffect = () =>
										{
											GameState gameState2 = _003C_003E8__1.state;
											gameState2.isWorkFocused = true;
											DanaArmSelector.ApplyArm(_003C_003E8__1.dana, _003C_003E8__1.state);
											_003C_003E8__1.seqDone = true;
										};
										if ((object)PlayerActionSequencer.Instance != null)
										{
											PlayerActionSequencer.Instance.PlayOrderSequence(gameState.currentDanaPose, gameState.currentDanaPose, onApplyEffect);
											goto IL_030e;
										}
									}
								}
							}
						}
					}
					goto IL_02cf;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_02c1;
				}
				_003C_003E1__state = -1;
				goto IL_030e;
				IL_02cf:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_02c1:
				return false;
				IL_030e:
				_003C_003Ec__DisplayClass63_0 obj6 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj6.seqDone)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					if (_003C_003E8__1 != null && (object)_003C_003E4__this != null)
					{
						_003C_003E4__this.ApplyOrderEffects(cmd, obj6.state, isStrained);
						if ((object)TurnManager.Instance != null)
						{
							CommandDefinition commandDefinition = cmd;
							if (cmd == null)
							{
								goto IL_02cf;
							}
							TurnManager.Instance.EndTurn(commandDefinition.costSeconds);
						}
						_003C_003E4__this.LogCommand(cmd);
						goto IL_02c1;
					}
				}
				goto IL_02cf;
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

		private const float AutoWorkFocusThresholdSeconds = 50f;

		private float idleSecondsCounter;

		private float vibeArousalCarry;

		private float vibeExpCarry;

		private bool vibeMeltdownGrace;

		private float lastVibeSayGameTime = -999f;

		private float lastSexLogGameTime = -999f;

		private bool sexSaidThisCycle;

		private float lastMasturbationLogGameTime = -999f;

		private bool mastSaidThisCycle;

		private float lastAssShakeLogGameTime = -999f;

		public static CommandExecutor Instance { get; private set; }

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

		private void OnEnable()
		{
			_003CSubscribeToTurnEndedNextFrame_003Ed__9 obj = new _003CSubscribeToTurnEndedNextFrame_003Ed__9(0);
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		private void OnDisable()
		{
			if (TurnManager.Instance != null)
			{
				Action<float> value = OnTurnEndedHandler;
				TurnManager.Instance.OnTurnEnded -= value;
			}
		}

		[IteratorStateMachine(typeof(_003CSubscribeToTurnEndedNextFrame_003Ed__9))]
		private IEnumerator SubscribeToTurnEndedNextFrame()
		{
			_003CSubscribeToTurnEndedNextFrame_003Ed__9 obj = new _003CSubscribeToTurnEndedNextFrame_003Ed__9(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void MarkCommandExecuted()
		{
			idleSecondsCounter = 0f;
		}

		private void OnTurnEndedHandler(float secondsConsumed)
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			if (!gameState.skipIdleCounterThisTurn)
			{
				if ((gameState.currentDanaPose == DanaPose.A || gameState.currentDanaPose == DanaPose.A1 || gameState.currentDanaPose == DanaPose.B) && !gameState.isWorkFocused && !gameState.isInSex && !gameState.isInBlowjob && gameState.currentMasturbation <= MasturbationType.None && !gameState.isAssShaking && !gameState.isAfterOrgasm && !gameState.isOrgasming)
				{
					if (!((idleSecondsCounter = secondsConsumed + idleSecondsCounter) < 50f))
					{
						idleSecondsCounter = 0f;
						DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
						gameState.isWorkFocused = true;
						DanaArmSelector.ApplyArm(dana, gameStateManager.State);
						string text = LangManager.T("cmd.log.order.work_focus");
						if ((object)SystemLog.Instance != null)
						{
							SystemLog.Instance.Add(text, 1);
						}
					}
				}
				else
				{
					idleSecondsCounter = 0f;
				}
			}
			else
			{
				gameState.skipIdleCounterThisTurn = false;
			}
		}

		private void TriggerAutoWorkFocus(GameState state)
		{
			DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			state.isWorkFocused = true;
			DanaArmSelector.ApplyArm(dana, state);
			string text = LangManager.T("cmd.log.order.work_focus");
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text, 1);
			}
		}

		public Reaction ExecuteOutfit(string commandId, OutfitState targetState)
		{
			//IL_04d7: Invalid comparison between I4 and VT
			//IL_07f2: Expected Obj, but got I4
			//IL_080c: Expected Obj, but got I4
			//IL_0880: Expected I4, but got Obj
			//IL_0827: Expected Obj, but got I4
			//IL_034c: Expected Obj, but got I4
			//IL_03da: Expected Obj, but got I4
			OutfitState outfitState = default;
			OutfitState targetState2 = outfitState;
			CommandDefinition commandDefinition = CommandRegistry.Get(commandId);
			CommandDefinition cmd = commandDefinition;
			GameState state;
			bool flag4;
			bool flag10;
			if (cmd == null)
			{
				string message = "[CommandExecutor] Undefined outfit command: " + commandId;
				Debug.LogWarning(message);
			}
			else
			{
				GameStateManager gameStateManager = GameStateManager.Instance;
				GameState gameState = (((object)GameStateManager.Instance == null) ? null : gameStateManager.State);
				state = gameState;
				if (state != null)
				{
					GameState gameState2 = state;
					if (gameState2.isWorkFocused)
					{
						bool flag = SuspicionCalc.IsLewdCommand(commandId, gameState2);
						bool flag2 = !flag;
						outfitState = OutfitState.Top1Bot2;
						if (!flag2)
						{
							GameState gameState3 = state;
							gameState3.workRateHalved = true;
							outfitState = OutfitState.Top1Bot2;
						}
					}
					GameState gameState4 = state;
					if (gameState4.currentMasturbation <= MasturbationType.None)
					{
						goto IL_044f;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69AD]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					if (commandId != "outfit.top_off" && commandId != "outfit.top_put_on" && commandId != "outfit.put_on")
					{
						bool flag3 = commandId == "outfit.full_off";
						flag4 = flag3;
					}
					else
					{
						flag4 = true;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69AE]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					bool flag5 = commandId != "outfit.bot_off_slight";
					outfitState = OutfitState.Top1Bot2;
					if (flag5)
					{
						bool flag6 = commandId != "outfit.bot_off_full";
						outfitState = OutfitState.Top1Bot2;
						if (flag6)
						{
							bool flag7 = commandId != "outfit.bot_put_on";
							outfitState = OutfitState.Top1Bot2;
							if (flag7)
							{
								bool flag8 = commandId != "outfit.put_on";
								outfitState = OutfitState.Top1Bot2;
								if (flag8)
								{
									bool flag9 = commandId == "outfit.full_off";
									outfitState = OutfitState.Top1Bot2;
									flag10 = flag9;
									goto IL_07d3;
								}
							}
						}
					}
					flag10 = true;
					goto IL_07d3;
				}
			}
			goto IL_06bb;
			IL_07d3:
			GameState gameState5 = state;
			bool flag12;
			if (gameState5.currentMasturbation != MasturbationType.Boob && gameState5.currentMasturbation != MasturbationType.Nipple && gameState5.currentMasturbation != MasturbationType.BoobPussy)
			{
				object obj = gameState5.currentMasturbation - 5;
				bool flag11 = obj == null;
				flag12 = flag11;
			}
			else
			{
				flag12 = true;
			}
			object obj2 = flag4 & flag12;
			bool flag13 = obj2 == null;
			object obj3 = !flag13;
			string key;
			if (obj3 == null)
			{
				GameState gameState6 = state;
				bool flag15;
				if (gameState6.currentMasturbation != MasturbationType.Pussy && gameState6.currentMasturbation != MasturbationType.BoobPussy)
				{
					object obj4 = gameState6.currentMasturbation - 5;
					bool flag14 = obj4 == null;
					flag15 = flag14;
				}
				else
				{
					flag15 = true;
				}
				object obj5 = flag10 & flag15;
				if (obj5 != null)
				{
					GameState gameState7 = state;
					if (gameState7.currentMasturbation != MasturbationType.NipplePussy)
					{
						key = "masturbation.refuse.outfit_bot";
						goto IL_0844;
					}
				}
				goto IL_044f;
			}
			key = "masturbation.refuse.outfit_top";
			goto IL_0844;
			IL_0844:
			string text = LangManager.T(key);
			SystemLog.Log(text);
			return Reaction.Performed;
			IL_044f:
			GameState gameState8 = state;
			if (!gameState8.isAssShaking)
			{
				if (!gameState8.isInSex)
				{
					CommandDefinition commandDefinition2 = cmd;
					ObedienceTier tier = gameState8.GetTier();
					GameState state2 = default;
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)tier) > System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref commandDefinition2.reaction))
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rdi_v10 (Reception.Data.CommandDefinition)+30]");
						if ((nint)tier < (nint)0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rdi_v10 (Reception.Data.CommandDefinition)+2C]");
							if ((nint)tier <= (nint)0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
								UnityEngine.Object obj6 = default;
								if (!(obj6 != null))
								{
									StartOutfitChangeFlow(commandId, targetState2, cmd, state2);
									return Reaction.Strained;
								}
								string[] array = new string[2];
								if (array.Length > 0)
								{
									array[0] = "choice.strain.push";
									if (array.Length > 1)
									{
										array[1] = "choice.strain.give_up";
										Action<int> onSelectedCallback = (int selected) =>
										{
											CommandDefinition cmd2 = default;
											GameState state3 = default;
											OnStrainOutfitChoice(selected, commandId, targetState2, cmd2, state3);
										};
										((ChoiceUI)obj6).ShowChoice("choice.strain.title", array, onSelectedCallback);
										return Reaction.Strained;
									}
								}
								IndexOutOfRangeException ex = new IndexOutOfRangeException();
								return (Reaction)ex;
							}
						}
						StartOutfitChangeFlow(commandId, targetState2, commandDefinition2, state2);
						return Reaction.Performed;
					}
					IEnumerator routine = RefusedOutfitCoroutine(commandId, targetState2, commandDefinition2, state2);
					Coroutine coroutine = StartCoroutine(routine);
					goto IL_06bb;
				}
				key = "sex.refuse.outfit";
			}
			else
			{
				key = "ass_shake.refuse.outfit";
			}
			goto IL_0844;
			IL_06bb:
			return Reaction.Refused;
		}

		private static bool IsTopChangeCommand(string id)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69AD]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (id != "outfit.top_off" && id != "outfit.top_put_on" && id != "outfit.put_on")
			{
				return id == "outfit.full_off";
			}
			return true;
		}

		private static bool IsBotChangeCommand(string id)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69AE]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (id != "outfit.bot_off_slight" && id != "outfit.bot_off_full" && id != "outfit.bot_put_on" && id != "outfit.put_on")
			{
				return id == "outfit.full_off";
			}
			return true;
		}

		private unsafe void OnStrainOutfitChoice(int selected, string commandId, OutfitState targetState, CommandDefinition cmd, GameState state)
		{
			//IL_01ce: Expected VT, but got Ref
			//IL_0144: Expected Obj, but got I
			//IL_0176: Expected Obj, but got I4
			//IL_017f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0184: Expected I4, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69AF]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (selected != 0)
			{
				string text = LangManager.T("reaction.give_up");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
				if ((object)TurnManager.Instance != null)
				{
					TurnManager.Instance.EndTurn(2.5f);
				}
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ stack_30+28]");
			int currentTier;
			if ((nint)0 > (nint)5)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ stack_30+28]");
				if ((nint)0 > (nint)10)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ stack_30+28]");
					if ((nint)0 > (nint)15)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ stack_30+28]");
						if ((nint)0 > (nint)20)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ stack_30+28]");
							bool flag = (nint)0 < (nint)25;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ stack_30+28]");
							object obj = -25;
							bool flag2 = obj == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj2 = flag4 & flag3;
							currentTier = obj2 + 5;
						}
						else
						{
							currentTier = 4;
						}
					}
					else
					{
						currentTier = 3;
					}
				}
				else
				{
					currentTier = 2;
				}
			}
			else
			{
				currentTier = 1;
			}
			object obj3 = default;
			CommandDefinition cmd2 = default;
			GameState state2 = default;
			if (!StrainResolver.TryStrain((ReactionThreshold)(&obj3), currentTier))
			{
				IEnumerator routine = RefusedOutfitCoroutine(commandId, targetState, cmd2, state2);
				Coroutine coroutine = StartCoroutine(routine);
			}
			else
			{
				StartOutfitChangeFlow(commandId, targetState, cmd2, state2);
			}
		}

		[IteratorStateMachine(typeof(_003CRefusedOutfitCoroutine_003Ed__17))]
		private IEnumerator RefusedOutfitCoroutine(string commandId, OutfitState targetState, CommandDefinition cmd, GameState state)
		{
			_003CRefusedOutfitCoroutine_003Ed__17 obj = new _003CRefusedOutfitCoroutine_003Ed__17(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.commandId = commandId;
				GameState state2 = default;
				obj.state = state2;
				obj.targetState = targetState;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void StartOutfitChangeFlow(string commandId, OutfitState targetState, CommandDefinition cmd, GameState state)
		{
			//IL_00e8: Expected Obj, but got I4
			//IL_0120: Expected Obj, but got VT
			//IL_0180: Expected Obj, but got VT
			//IL_01ba: Expected Obj, but got VT
			//IL_023a: Expected Obj, but got VT
			GameState gameState = default;
			GameState state2 = gameState;
			GameState gameState2 = state2;
			bool flag;
			if (gameState2.currentOutfit == OutfitState.Off)
			{
				if (targetState != OutfitState.Top0Bot0)
				{
					goto IL_00c7;
				}
				flag = true;
			}
			else
			{
				if (gameState2.currentOutfit != OutfitState.Top0Bot0)
				{
					goto IL_00c7;
				}
				object obj = targetState - 6;
				bool flag2 = obj == null;
				flag = flag2;
			}
			goto IL_03f0;
			IL_00c7:
			flag = false;
			goto IL_03f0;
			IL_03f0:
			(int, int) tuple = OutfitHelper.ToIndices(gameState2.currentOutfit);
			(int, int) tuple2 = OutfitHelper.ToIndices(targetState);
			bool flag3;
			object obj4 = default;
			if (tuple == tuple2)
			{
				flag3 = false;
			}
			else
			{
				object obj2 = tuple2 >> 32;
				object obj3 = obj4 - obj2;
				bool flag4 = obj3 == null;
				flag3 = flag4;
			}
			GameState gameState3 = state2;
			(int, int) tuple3 = OutfitHelper.ToIndices(gameState3.currentOutfit);
			(int, int) tuple4 = OutfitHelper.ToIndices(targetState);
			object obj5 = tuple4 >> 32;
			bool flag5;
			if (obj4 == obj5)
			{
				flag5 = false;
			}
			else
			{
				object obj6 = tuple3 - tuple4;
				bool flag6 = obj6 == null;
				flag5 = flag6;
			}
			GameState gameState4 = state2;
			(int, int) tuple5 = OutfitHelper.ToIndices(gameState4.currentOutfit);
			(int, int) tuple6 = OutfitHelper.ToIndices(targetState);
			bool isUndressing;
			if (tuple6 < tuple5)
			{
				isUndressing = true;
			}
			else
			{
				object obj7 = tuple6 >> 32;
				object obj8 = obj7 - obj4;
				object obj9 = obj7 ^ obj4;
				object obj10 = obj7 ^ obj8;
				object obj11 = obj9 & obj10;
				bool flag7 = (nint)obj11 < 0;
				bool flag8 = (nint)obj8 < 0;
				isUndressing = flag8 != flag7;
			}
			GameState gameState5 = default;
			TriggerOutfitExpression(targetState, flag3, flag5, gameState5);
			Action action = () =>
			{
				ApplyOutfitChangeOnly(state2, targetState, cmd);
			};
			Action onOutfitChange = action;
			Action action2 = () =>
			{
				ApplyCoveringAndFinish(state2, targetState, cmd);
			};
			Action onFinish = action2;
			if (!flag)
			{
				if (!flag3)
				{
					if (!flag5)
					{
						Action action3 = onOutfitChange;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v117.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
						Action action4 = onFinish;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v118.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
					else
					{
						GameState gameState6 = state2;
						PlayerActionSequencer.Instance.PlayBottomChangeSequence(gameState6.currentDanaPose, isUndressing, onOutfitChange, (Action)(object)gameState5);
					}
					return;
				}
				GameState gameState7 = state2;
				Action onComplete = () =>
				{
					Action action5 = onOutfitChange;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v4.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					Action action6 = onFinish;
					IntPtr invoke_impl = ((Delegate)action6).invoke_impl;
					IntPtr method = ((Delegate)action6).method;
					IntPtr method_code = ((Delegate)action6).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v52 @ rax_v5 (System.IntPtr) (should have been resolved before IL gen)");
					/*Error: End of method reached without returning.*/;
				};
				PlayerActionSequencer.Instance.PlayTopChangeSequence(gameState7.currentDanaPose, isUndressing, onComplete);
			}
			else
			{
				Action onComplete2 = () =>
				{
					Action action5 = onOutfitChange;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v4.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					Action action6 = onFinish;
					IntPtr invoke_impl = ((Delegate)action6).invoke_impl;
					IntPtr method = ((Delegate)action6).method;
					IntPtr method_code = ((Delegate)action6).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v52 @ rax_v5 (System.IntPtr) (should have been resolved before IL gen)");
					/*Error: End of method reached without returning.*/;
				};
				PlayerActionSequencer.Instance.PlayInstantOutfitChange(onComplete2);
			}
		}

		private void ApplyOutfitChangeOnly(GameState state, OutfitState targetState, CommandDefinition cmd)
		{
			//IL_002a: Expected I4, but got Obj
			//IL_003c: Expected I4, but got Obj
			state.currentOutfit = targetState;
			ApplyOutfitToDana(targetState, fade: true);
			object obj = default;
			object arg = (OutfitState)obj;
			object obj2 = default;
			object arg2 = (OutfitState)obj2;
			string message = $"[CommandExecutor] outfit {arg} → {arg2} (cover deferred)";
			Debug.Log(message);
		}

		public unsafe void ApplyAutoRedressTurn()
		{
			//IL_0a18: Invalid comparison between VT and I4
			//IL_0183: Unknown result type (might be due to invalid IL or missing references)
			//IL_0188: Expected Obj, but got Unknown
			//IL_0a4f: Expected Obj, but got VT
			//IL_01e1: Expected Obj, but got VT
			//IL_01ea: Unknown result type (might be due to invalid IL or missing references)
			//IL_01ef: Expected Obj, but got Unknown
			//IL_00ef: Expected Obj, but got I4
			//IL_0121: Expected Obj, but got I4
			//IL_012a: Unknown result type (might be due to invalid IL or missing references)
			//IL_012f: Expected I4, but got Unknown
			//IL_057b: Expected I4, but got I8
			//IL_0480: Expected I4, but got I8
			//IL_04e6: Expected I4, but got I8
			//IL_05b2: Expected Obj, but got I4
			//IL_05d1: Unknown result type (might be due to invalid IL or missing references)
			//IL_05d6: Expected I4, but got Unknown
			//IL_0569: Expected I4, but got I8
			//IL_072e: Expected Obj, but got I4
			//IL_0752: Unknown result type (might be due to invalid IL or missing references)
			//IL_0757: Expected I4, but got Unknown
			//IL_0666: Expected Obj, but got I4
			//IL_0685: Unknown result type (might be due to invalid IL or missing references)
			//IL_068a: Expected I4, but got Unknown
			//IL_0b99: Expected I4, but got VT
			//IL_07a8: Expected Obj, but got I4
			//IL_07bf: Unknown result type (might be due to invalid IL or missing references)
			//IL_07c4: Expected Obj, but got Unknown
			//IL_0921: Invalid comparison between VT and I4
			//IL_07db: Unknown result type (might be due to invalid IL or missing references)
			//IL_07e0: Expected Obj, but got Unknown
			//IL_0bea: Expected Obj, but got VT
			//IL_0947: Unknown result type (might be due to invalid IL or missing references)
			//IL_094c: Expected Obj, but got Unknown
			//IL_07f7: Unknown result type (might be due to invalid IL or missing references)
			//IL_07fc: Expected Obj, but got Unknown
			//IL_09a9: Expected Obj, but got VT
			//IL_09b2: Unknown result type (might be due to invalid IL or missing references)
			//IL_09b7: Expected Obj, but got Unknown
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			DanaPose danaPose;
			if (gameState.obedienceLevel > 5)
			{
				if (gameState.obedienceLevel > 10)
				{
					if (gameState.obedienceLevel > 15)
					{
						if (gameState.obedienceLevel > 20)
						{
							bool flag = gameState.obedienceLevel < 25;
							object obj = gameState.obedienceLevel - 25;
							bool flag2 = obj == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj2 = flag4 & flag3;
							danaPose = (DanaPose)(obj2 + 5);
						}
						else
						{
							danaPose = DanaPose.B2;
						}
					}
					else
					{
						danaPose = DanaPose.B1;
					}
				}
				else
				{
					danaPose = DanaPose.B;
				}
			}
			else
			{
				danaPose = DanaPose.A1;
			}
			(int, int) tuple = OutfitHelper.ToIndices(gameState.currentOutfit);
			bool flag5;
			if (tuple == ((int, int))(object)0)
			{
				flag5 = true;
			}
			else
			{
				object obj3 = tuple - -1;
				bool flag6 = obj3 == null;
				flag5 = flag6;
			}
			(int, int) tuple2 = OutfitHelper.ToIndices(gameState.currentOutfit);
			object obj4 = tuple2 >> 32;
			bool flag8;
			if (obj4 != null && (nint)obj4 != -1)
			{
				(int, int) tuple3 = OutfitHelper.ToIndices(gameState.currentOutfit);
				object obj5 = tuple3 >> 32;
				object obj6 = obj5 - 1;
				bool flag7 = obj6 == null;
				flag8 = flag7;
			}
			else
			{
				flag8 = true;
			}
			if ((flag5 ? 1 : 0) == gameState.autoRedressPrevTopLevel)
			{
				if (flag5)
				{
					int autoRedressTopTurns = gameState.autoRedressTopTurns + 1;
					gameState.autoRedressTopTurns = autoRedressTopTurns;
				}
			}
			else
			{
				gameState.autoRedressTopTurns = 0;
			}
			if ((flag8 ? 1 : 0) == gameState.autoRedressPrevBotLevel)
			{
				if (flag8)
				{
					int autoRedressBotTurns = gameState.autoRedressBotTurns + 1;
					gameState.autoRedressBotTurns = autoRedressBotTurns;
				}
			}
			else
			{
				gameState.autoRedressBotTurns = 0;
			}
			gameState.autoRedressPrevTopLevel = (flag5 ? 1 : 0);
			gameState.autoRedressPrevBotLevel = (flag8 ? 1 : 0);
			if (!string.IsNullOrEmpty(gameState.ongoingCommandId) || gameState.isInSex || gameState.isAssShaking || gameState.currentMasturbation > MasturbationType.None || gameState.isInBlowjob || gameState.isBlowjobInProgress || gameState.isOrgasming || gameState.isAfterOrgasm || gameState.vibeMeltdown || gameState.isDisturbed || gameState.fingerInserted)
			{
				return;
			}
			int num;
			if (danaPose > DanaPose.B1)
			{
				bool flag9 = danaPose <= DanaPose.C;
				num = 3;
				if (!flag9)
				{
					num = -1;
				}
			}
			else
			{
				num = 2;
			}
			int num2;
			if ((flag8 ? 1 : 0) == 2)
			{
				if (danaPose <= DanaPose.B1)
				{
					goto IL_04eb;
				}
				bool flag10 = danaPose == DanaPose.B2;
				num2 = 3;
				if (!flag10)
				{
					num2 = -1;
				}
			}
			else if (flag8)
			{
				if (danaPose == DanaPose.A1)
				{
					goto IL_04eb;
				}
				bool flag11 = danaPose == DanaPose.B;
				num2 = 3;
				if (!flag11)
				{
					num2 = -1;
				}
			}
			else
			{
				num2 = -1;
			}
			goto IL_0b03;
			IL_0876:
			int num3 = 1;
			goto IL_0b6a;
			IL_0b6a:
			gameState.currentOutfit = (OutfitState)num3;
			object obj7 = default;
			(bool, bool, bool) tuple4 = OutfitCoverRules.DetermineCovering((OutfitState)(int)(&obj7), num3, danaPose);
			gameState.isCoveringBoobs = (byte)(int)tuple4 != 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v950 @ rax_v13 (System.ValueTuple`3<System.Boolean, System.Boolean, System.Boolean>)+2]");
			gameState.isCoveringManko = false;
			bool isCoveringAss = default;
			gameState.isCoveringAss = isCoveringAss;
			ApplyOutfitToDana((OutfitState)num3, fade: true);
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			DanaArmSelector.ApplyArm(danaController, gameStateManager.State);
			danaController?.ApplyResolvedExpression();
			string text = LangManager.T("outfit.auto_redress");
			SystemLog.Log(text);
			(int, int) tuple5 = OutfitHelper.ToIndices((OutfitState)num3);
			bool flag12 = tuple5 == ((int, int))(object)0;
			bool flag13 = true;
			if (!flag12)
			{
				object obj8 = tuple5 - -1;
				bool flag14 = obj8 == null;
				flag13 = flag14;
			}
			(int, int) tuple6 = OutfitHelper.ToIndices((OutfitState)num3);
			object obj9 = tuple6 >> 32;
			bool flag15 = obj9 == null;
			int num4 = 2;
			if (!flag15)
			{
				bool flag16 = (nint)obj9 == -1;
				num4 = 2;
				if (!flag16)
				{
					(int, int) tuple7 = OutfitHelper.ToIndices((OutfitState)num3);
					object obj10 = tuple7 >> 32;
					object obj11 = obj10 - 1;
					bool flag17 = obj11 == null;
					num4 = (flag17 ? 1 : 0);
				}
			}
			bool flag18;
			if ((flag13 ? 1 : 0) != gameState.autoRedressPrevTopLevel)
			{
				gameState.autoRedressTopTurns = (flag18 ? 1 : 0);
			}
			if (num4 != gameState.autoRedressPrevBotLevel)
			{
				gameState.autoRedressBotTurns = (flag18 ? 1 : 0);
			}
			gameState.autoRedressPrevTopLevel = (flag13 ? 1 : 0);
			gameState.autoRedressPrevBotLevel = num4;
			return;
			IL_0b03:
			bool flag21;
			if (flag5 && num > 0)
			{
				object obj12 = gameState.autoRedressTopTurns - num;
				int num5 = gameState.autoRedressTopTurns ^ num;
				int num6 = gameState.autoRedressTopTurns ^ obj12;
				int num7 = num5 & num6;
				bool flag19 = num7 < 0;
				bool flag20 = (nint)obj12 < 0;
				flag21 = flag20 == flag19;
				flag18 = false;
			}
			else
			{
				flag21 = false;
				flag18 = false;
			}
			bool flag24;
			if (flag8 && num2 > 0)
			{
				object obj13 = gameState.autoRedressBotTurns - num2;
				int num8 = gameState.autoRedressBotTurns ^ num2;
				int num9 = gameState.autoRedressBotTurns ^ obj13;
				int num10 = num8 & num9;
				bool flag22 = num10 < 0;
				bool flag23 = (nint)obj13 < 0;
				flag24 = flag23 == flag22;
			}
			else
			{
				flag24 = flag18;
			}
			bool flag25;
			if (!flag21)
			{
				if (!flag24)
				{
					return;
				}
				flag25 = true;
			}
			else if (!flag24)
			{
				flag25 = flag18;
			}
			else
			{
				object obj14 = gameState.autoRedressBotTurns - gameState.autoRedressTopTurns;
				int num11 = gameState.autoRedressBotTurns ^ gameState.autoRedressTopTurns;
				int num12 = gameState.autoRedressBotTurns ^ obj14;
				int num13 = num11 & num12;
				bool flag26 = num13 < 0;
				bool flag27 = (nint)obj14 < 0;
				flag25 = flag27 == flag26;
			}
			bool flag28 = gameState.currentOutfit == OutfitState.Off;
			if (!flag28)
			{
				object obj15 = gameState.currentOutfit - 1;
				if (!flag28)
				{
					object obj16 = obj15 - 1;
					if (flag28)
					{
						goto IL_0876;
					}
					object obj17 = obj16 - 1;
					if (!flag28)
					{
						object obj18 = obj17 - 1;
						if (!flag28)
						{
							if ((nint)obj18 != 1)
							{
								return;
							}
							num3 = 4;
							if (!flag25)
							{
								num3 = 2;
							}
						}
						else
						{
							if (!flag25)
							{
								goto IL_0876;
							}
							num3 = 3;
						}
						goto IL_0b6a;
					}
				}
				num3 = (flag18 ? 1 : 0);
			}
			else
			{
				num3 = 5;
			}
			goto IL_0b6a;
			IL_04eb:
			num2 = 2;
			goto IL_0b03;
		}

		private static int GetRedressThresholdTop(int tier)
		{
			//IL_0056: Expected I4, but got I8
			if (tier > 3)
			{
				bool flag = tier <= 5;
				int result = 3;
				if (!flag)
				{
					result = -1;
				}
				return result;
			}
			return 2;
		}

		private static int GetRedressThresholdBotSlight(int tier)
		{
			//IL_0050: Expected I4, but got I8
			if (tier != 1)
			{
				bool flag = tier == 2;
				int result = 3;
				if (!flag)
				{
					result = -1;
				}
				return result;
			}
			return 2;
		}

		private static int GetRedressThresholdBotFull(int tier)
		{
			//IL_0053: Expected I4, but got I8
			if (tier > 3)
			{
				bool flag = tier == 4;
				int result = 3;
				if (!flag)
				{
					result = -1;
				}
				return result;
			}
			return 2;
		}

		private static OutfitState GetAutoRedressNextState(OutfitState cur, bool dressBot)
		{
			//IL_002b: Expected Obj, but got I4
			//IL_0051: Unknown result type (might be due to invalid IL or missing references)
			//IL_0056: Expected Obj, but got Unknown
			//IL_006d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0072: Expected Obj, but got Unknown
			//IL_0089: Unknown result type (might be due to invalid IL or missing references)
			//IL_008e: Expected Obj, but got Unknown
			if (cur != OutfitState.Off)
			{
				object obj = cur - 1;
				bool flag = cur == OutfitState.Top1Bot1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						object obj3 = obj2 - 1;
						if (flag)
						{
							goto IL_0113;
						}
						object obj4 = obj3 - 1;
						if (!flag)
						{
							if ((nint)obj4 != 1)
							{
								return cur;
							}
							bool flag2 = !dressBot;
							OutfitState result = OutfitState.Top1Bot0;
							if (!flag2)
							{
								result = OutfitState.Top0Bot1;
							}
							return result;
						}
						if (dressBot)
						{
							return OutfitState.Top0Bot2;
						}
					}
					return OutfitState.Top1Bot1;
				}
				goto IL_0113;
			}
			return OutfitState.Top0Bot0;
			IL_0113:
			return OutfitState.Top1Bot2;
		}

		private unsafe void ApplyCoveringAndFinish(GameState state, OutfitState targetState, CommandDefinition cmd)
		{
			//IL_0018: Expected Obj, but got I4
			//IL_039b: Expected I4, but got VT
			//IL_005f: Expected Obj, but got I4
			//IL_00a6: Expected Obj, but got I4
			//IL_00ed: Expected Obj, but got I4
			//IL_0148: Expected Obj, but got I4
			//IL_017a: Expected Obj, but got I4
			//IL_0183: Unknown result type (might be due to invalid IL or missing references)
			//IL_0188: Expected I4, but got Unknown
			//IL_0271: Expected F4, but got I4
			object obj = state.obedienceLevel - 5;
			bool flag = obj == null;
			DanaPose pose;
			if (state.obedienceLevel > 5)
			{
				object obj2 = state.obedienceLevel - 10;
				flag = obj2 == null;
				if (state.obedienceLevel > 10)
				{
					object obj3 = state.obedienceLevel - 15;
					flag = obj3 == null;
					if (state.obedienceLevel > 15)
					{
						object obj4 = state.obedienceLevel - 20;
						flag = obj4 == null;
						if (state.obedienceLevel > 20)
						{
							bool flag2 = state.obedienceLevel < 25;
							object obj5 = state.obedienceLevel - 25;
							flag = obj5 == null;
							bool flag3 = !flag2;
							bool flag4 = !flag;
							object obj6 = flag4 & flag3;
							pose = (DanaPose)(obj6 + 5);
						}
						else
						{
							pose = DanaPose.B2;
						}
					}
					else
					{
						pose = DanaPose.B1;
					}
				}
				else
				{
					pose = DanaPose.B;
				}
			}
			else
			{
				pose = DanaPose.A1;
			}
			DanaPose currentDanaPose = state.currentDanaPose;
			object obj7 = default;
			(bool, bool, bool) tuple = OutfitCoverRules.DetermineCovering((OutfitState)(int)(&obj7), (int)targetState, pose);
			state.isCoveringBoobs = (byte)(int)tuple != 0;
			bool isCoveringAss = default;
			state.isCoveringAss = isCoveringAss;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v203 @ rax_v4 (System.ValueTuple`3<System.Boolean, System.Boolean, System.Boolean>)+2]");
			state.isCoveringManko = false;
			if (!flag)
			{
				state.isWorkFocused = false;
			}
			DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			DanaArmSelector.ApplyArm(dana, state);
			state.ChangeArousal(cmd.arousalDelta);
			state.AddExp(cmd.expDelta);
			if (SuspicionCalc.IsLewdCommand(cmd.id, state))
			{
				state.isLewdActThisTurn = true;
			}
			if ((object)TurnManager.Instance != null)
			{
				TurnManager.Instance.EndTurn(cmd.costSeconds);
			}
			string key = "cmd.log." + cmd.id;
			string text = LangManager.T(key);
			bool flag5 = text.StartsWith("[");
			bool flag6 = !flag5;
			string text2 = text;
			if (!flag6)
			{
				string text3 = LangManager.T(cmd.labelKey);
				text2 = text3;
			}
			bool flag7 = (object)SystemLog.Instance == null;
			int num = 0;
			if (!flag7)
			{
				SystemLog.Instance.Add(text2, 1);
				currentDanaPose = DanaPose.A;
				num = 1;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			object arg2 = default;
			object arg3 = default;
			string message = $"[CommandExecutor] cover applied B={arg} A={arg2} M={arg3}";
			Debug.Log(message);
		}

		private void ApplyOutfitToDana(OutfitState target, bool fade = false)
		{
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (!(danaController != null))
			{
				return;
			}
			if (!fade)
			{
				if (target != OutfitState.Off)
				{
					string outfit = OutfitStateToSlotName(target);
					danaController.SetOutfit(outfit);
				}
				else
				{
					DanaPoseState danaPoseState = danaController.State;
					if (danaController.State != null && danaPoseState.outfitSlot != null)
					{
						danaPoseState.outfitSlot.Clear();
					}
				}
			}
			else
			{
				string outfitFaded = ((target != OutfitState.Off) ? OutfitStateToSlotName(target) : null);
				danaController.SetOutfitFaded(outfitFaded);
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			DanaPoseState danaPoseState2 = danaController.State;
			if (danaController.State != null && danaPoseState2.spermOnDress != null)
			{
				MultiToggle spermOnDress;
				bool active;
				if (target != OutfitState.Off)
				{
					danaPoseState2.spermOnDress.Set("Sperm_back", gameState.spermOnBackOnDress);
					DanaPoseState danaPoseState3 = danaController.State;
					spermOnDress = danaPoseState3.spermOnDress;
					active = gameState.spermOnAssOnDress;
				}
				else
				{
					danaPoseState2.spermOnDress.Set("Sperm_back", active: false);
					DanaPoseState danaPoseState4 = danaController.State;
					spermOnDress = danaPoseState4.spermOnDress;
					active = false;
				}
				spermOnDress.Set("Sperm_ass", active);
			}
		}

		private string OutfitStateToSlotName(OutfitState s)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69B6]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 44 Invalid \"Jump target not found in method: 0x180445273\"");
			return "0-0";
		}

		private bool IsTopChange(OutfitState from, OutfitState to)
		{
			//IL_0052: Expected Obj, but got VT
			(int, int) tuple = OutfitHelper.ToIndices(from);
			(int, int) tuple2 = OutfitHelper.ToIndices(to);
			if (tuple == tuple2)
			{
				return false;
			}
			object obj = tuple2 >> 32;
			object obj3 = default;
			object obj2 = obj3 - obj;
			return obj2 == null;
		}

		private bool IsBottomChange(OutfitState from, OutfitState to)
		{
			//IL_002d: Expected Obj, but got VT
			//IL_005f: Expected Obj, but got VT
			(int, int) tuple = OutfitHelper.ToIndices(from);
			(int, int) tuple2 = OutfitHelper.ToIndices(to);
			object obj = tuple2 >> 32;
			object obj2 = default;
			if (obj2 == obj)
			{
				return false;
			}
			object obj3 = tuple - tuple2;
			return obj3 == null;
		}

		private bool IsUndressing(OutfitState from, OutfitState to)
		{
			//IL_0052: Expected Obj, but got VT
			(int, int) tuple = OutfitHelper.ToIndices(from);
			(int, int) tuple2 = OutfitHelper.ToIndices(to);
			if (tuple2 < tuple)
			{
				return true;
			}
			object obj = tuple2 >> 32;
			object obj3 = default;
			object obj2 = obj - obj3;
			object obj4 = obj ^ obj3;
			object obj5 = obj ^ obj2;
			object obj6 = obj4 & obj5;
			bool flag = (nint)obj6 < 0;
			bool flag2 = (nint)obj2 < 0;
			return flag2 != flag;
		}

		public Reaction ExecuteOrder(string commandId)
		{
			//IL_0dd7: Expected Obj, but got I
			//IL_0e13: Expected Obj, but got I
			//IL_02a9: Expected Obj, but got I
			//IL_0cc5: Expected Obj, but got I4
			//IL_0e5f: Expected Obj, but got I
			//IL_1182: Expected Obj, but got I
			//IL_157f: Invalid comparison between Obj and VT
			//IL_02e2: Expected Obj, but got I4
			//IL_0cb7: Expected Obj, but got I4
			//IL_03c5: Invalid comparison between I4 and VT
			//IL_031b: Expected Obj, but got I4
			//IL_0ca9: Expected Obj, but got I4
			//IL_0358: Expected Obj, but got I4
			//IL_0c9b: Expected Obj, but got I4
			//IL_0c4d: Expected Obj, but got I4
			//IL_0c7f: Expected Obj, but got I4
			//IL_0c88: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c8d: Expected Obj, but got Unknown
			//IL_047b: Expected I, but got Obj
			//IL_038f: Expected Obj, but got I4
			//IL_04ef: Expected I, but got Obj
			//IL_04ff: Expected Obj, but got I
			//IL_0574: Expected I, but got Obj
			//IL_0584: Expected Obj, but got I
			//IL_14f3: Expected I4, but got Obj
			//IL_05f9: Expected I, but got Obj
			//IL_0609: Expected Obj, but got I
			//IL_067e: Expected I, but got Obj
			//IL_068e: Expected Obj, but got I
			//IL_075d: Expected I4, but got Obj
			//IL_0703: Expected I, but got Obj
			//IL_0713: Expected Obj, but got I
			//IL_078b: Expected I, but got Obj
			//IL_079b: Expected Obj, but got I
			string commandId2;
			GameState state;
			CommandDefinition cmd;
			CommandDefinition cmd2;
			GameState state2;
			Reaction reaction;
			_003CDoOneFellatioCoroutineWithLog_003Ed__156 obj6;
			CommandDefinition state3;
			if (commandId != "order.boob_masturbation" && commandId != "order.pussy_masturbation" && commandId != "order.nipple_masturbation")
			{
				if (commandId != "order.fellatio_accept")
				{
					if (commandId != "order.fellatio_continue")
					{
						if (commandId != "order.fellatio_stop")
						{
							if (!(commandId != "order.parade_rest"))
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E250");
								object obj = default;
								if (obj != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1247 @ rax_v103+20]");
									if ((nint)0 != 0)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E250");
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v166 @ rax_v107+20]");
										if (((GameState)0).HasGuestAtCounter())
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E250");
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v167 @ rax_v109+20]");
											object obj2 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v168 @ rax_v110+60]");
											if ((nint)0 == 5)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E250");
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v169 @ rax_v111+20]");
												GameState gameState = (GameState)0;
												if (gameState.obedienceLevel <= 20)
												{
													CommandDefinition commandDefinition = CommandRegistry.Get(commandId);
													commandId2 = commandId;
													state = gameState;
													cmd = commandDefinition;
													goto IL_15c3;
												}
											}
										}
									}
								}
								ExecuteOrder_ParadeRest();
								return Reaction.Performed;
							}
							if (commandId != "order.parade_rest_stop")
							{
								if (commandId != "order.maintain_pose")
								{
									if (commandId != "order.snap_out")
									{
										if (commandId != "order.ass_shake")
										{
											if (commandId != "order.anal_clench")
											{
												if (commandId != "order.dildo_push_out" && commandId != "order.vibe_push_out")
												{
													CommandDefinition commandDefinition2 = CommandRegistry.Get(commandId);
													cmd2 = commandDefinition2;
													if (cmd2 != null)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E250");
														object obj3 = default;
														GameState gameState2;
														if (obj3 != null)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2084 @ rax_v177+20]");
															gameState2 = (GameState)0;
														}
														else
														{
															gameState2 = null;
														}
														state2 = gameState2;
														if (state2 == null)
														{
															goto IL_1342;
														}
														GameState gameState3 = state2;
														bool flag = !gameState3.isWorkFocused;
														object obj4 = 0;
														if (!flag)
														{
															bool flag2 = commandId != "order.player_masturbate";
															bool flag3 = !flag2;
															obj4 = 0;
															if (!flag3)
															{
																bool flag4 = SuspicionCalc.IsLewdCommand(commandId, state2);
																bool flag5 = !flag4;
																obj4 = 0;
																if (!flag5)
																{
																	GameState gameState4 = state2;
																	gameState4.workRateHalved = true;
																	obj4 = 0;
																}
															}
														}
														ObedienceTier tier = state2.GetTier();
														CommandDefinition commandDefinition3 = cmd2;
														if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)tier) > System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref commandDefinition3.reaction))
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2214 @ rcx_v158 (Reception.Data.CommandDefinition)+30]");
															if ((nint)tier < (nint)0)
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2214 @ rcx_v158 (Reception.Data.CommandDefinition)+2C]");
																if ((nint)tier <= (nint)0)
																{
																	reaction = Reaction.Strained;
																	goto IL_13ee;
																}
															}
															reaction = Reaction.Performed;
														}
														else
														{
															reaction = Reaction.Refused;
														}
														goto IL_13ee;
													}
													string message = "[CommandExecutor] undefined command: " + commandId;
													Debug.LogWarning(message);
													return Reaction.Refused;
												}
												ExecuteOrder_PushOut(commandId);
												return Reaction.Performed;
											}
											ExecuteOrder_AnalClench();
											return Reaction.Performed;
										}
										ExecuteOrder_AssShake();
										return Reaction.Performed;
									}
									CommandDefinition commandDefinition4 = CommandRegistry.Get("order.snap_out");
									if (commandDefinition4 != null)
									{
										GameStateManager gameStateManager = GameStateManager.Instance;
										if ((object)GameStateManager.Instance != null && gameStateManager.State != null)
										{
											_003CSnapOutFlowCoroutine_003Ed__139 obj5 = new _003CSnapOutFlowCoroutine_003Ed__139(0);
											((_003CDoOneFellatioCoroutineWithLog_003Ed__156)(object)obj5).state = (GameState)(object)this;
											obj6 = (_003CDoOneFellatioCoroutineWithLog_003Ed__156)(object)obj5;
											goto IL_1533;
										}
									}
								}
								else
								{
									CommandDefinition commandDefinition5 = CommandRegistry.Get("order.maintain_pose");
									if (commandDefinition5 != null)
									{
										GameStateManager gameStateManager2 = GameStateManager.Instance;
										if ((object)GameStateManager.Instance != null)
										{
											GameState gameState5 = gameStateManager2.State;
											if (gameStateManager2.State != null)
											{
												object obj9;
												if (gameState5.obedienceLevel > 5)
												{
													if (gameState5.obedienceLevel > 10)
													{
														if (gameState5.obedienceLevel > 15)
														{
															if (gameState5.obedienceLevel > 20)
															{
																bool flag6 = gameState5.obedienceLevel < 25;
																object obj7 = gameState5.obedienceLevel - 25;
																bool flag7 = obj7 == null;
																bool flag8 = !flag6;
																bool flag9 = !flag7;
																object obj8 = flag9 & flag8;
																obj9 = obj8 + 5;
															}
															else
															{
																obj9 = 4;
															}
														}
														else
														{
															obj9 = 3;
														}
													}
													else
													{
														obj9 = 2;
													}
												}
												else
												{
													obj9 = 1;
												}
												if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj9) <= System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref commandDefinition5.reaction))
												{
													IEnumerator routine = RefusedOrderCoroutine("order.maintain_pose", commandDefinition5, gameStateManager2.State);
													Coroutine coroutine = StartCoroutine(routine);
													return Reaction.Performed;
												}
												_003CMaintainPoseFlowCoroutine_003Ed__146 obj10 = new _003CMaintainPoseFlowCoroutine_003Ed__146(0);
												obj6 = (_003CDoOneFellatioCoroutineWithLog_003Ed__156)(object)obj10;
												state3 = commandDefinition5;
												goto IL_104b;
											}
										}
									}
								}
							}
							else
							{
								CommandDefinition commandDefinition6 = CommandRegistry.Get("order.parade_rest_stop");
								if (commandDefinition6 != null)
								{
									_003CParadeRestStopFlowCoroutine_003Ed__144 obj11 = new _003CParadeRestStopFlowCoroutine_003Ed__144(0);
									obj6 = (_003CDoOneFellatioCoroutineWithLog_003Ed__156)(object)obj11;
									state3 = commandDefinition6;
									goto IL_104b;
								}
							}
						}
						else
						{
							CommandDefinition commandDefinition7 = CommandRegistry.Get("order.fellatio_stop");
							if (commandDefinition7 != null)
							{
								GameStateManager gameStateManager3 = GameStateManager.Instance;
								if ((object)GameStateManager.Instance != null)
								{
									GameState gameState6 = gameStateManager3.State;
									if (gameStateManager3.State != null && gameState6.isInBlowjob)
									{
										_003CFellatioStopCoroutine_003Ed__163 obj12 = new _003CFellatioStopCoroutine_003Ed__163(0);
										obj12._003C_003E4__this = this;
										obj12.cmd = commandDefinition7;
										obj12.state = gameStateManager3.State;
										obj6 = (_003CDoOneFellatioCoroutineWithLog_003Ed__156)(object)obj12;
										goto IL_1533;
									}
								}
							}
						}
					}
					else
					{
						CommandDefinition commandDefinition8 = CommandRegistry.Get("order.fellatio_continue");
						if (commandDefinition8 != null)
						{
							GameStateManager gameStateManager4 = GameStateManager.Instance;
							if ((object)GameStateManager.Instance != null)
							{
								state3 = (CommandDefinition)(object)gameStateManager4.State;
								if (gameStateManager4.State != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1776 @ rdi_v14 (Reception.Data.CommandDefinition)+55]");
									if ((nint)0 != 0)
									{
										_003CDoOneFellatioCoroutineWithLog_003Ed__156 obj13 = new _003CDoOneFellatioCoroutineWithLog_003Ed__156(0);
										obj13._003C_003E4__this = this;
										obj13.cmd = commandDefinition8;
										obj6 = obj13;
										goto IL_104b;
									}
								}
							}
						}
					}
					goto IL_105d;
				}
				ExecuteOrder_FellatioAccept();
				return Reaction.Performed;
			}
			Action<int> onSelectedCallback;
			UnityEngine.Object obj15;
			string[] labelKeys;
			if (commandId == "order.pussy_masturbation")
			{
				GameStateManager gameStateManager5 = GameStateManager.Instance;
				if ((object)GameStateManager.Instance != null && gameStateManager5.State != null)
				{
					GameStateManager gameStateManager6 = GameStateManager.Instance;
					if (gameStateManager6.State.HasGuestAtCounter())
					{
						GameStateManager gameStateManager7 = GameStateManager.Instance;
						GameState gameState7 = gameStateManager7.State;
						if (gameState7.currentDanaPose == DanaPose.C)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E250");
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v36+20]");
							GameState gs = (GameState)0;
							CommandDefinition commandDefinition9 = CommandRegistry.Get(commandId);
							CommandDefinition cd = commandDefinition9;
							GameState gameState8 = gs;
							if (gameState8.obedienceLevel <= 25)
							{
								state = gs;
								cmd = cd;
								commandId2 = commandId;
								goto IL_15c3;
							}
							if (gameState8.obedienceLevel <= 29)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
								UnityEngine.Object obj14 = default;
								if (obj14 != null)
								{
									string[] array = new string[2];
									if (array.Length > 0)
									{
										array[0] = "choice.strain.push";
										if (array.Length > 1)
										{
											array[1] = "choice.strain.give_up";
											Action<int> action = (int selected) =>
											{
												OnGuestPussyMasturbationHesitation(selected, cd, gs);
											};
											onSelectedCallback = action;
											obj15 = obj14;
											labelKeys = array;
											goto IL_16af;
										}
									}
									goto IL_14e5;
								}
							}
						}
					}
				}
			}
			ExecuteOrder_Masturbation(commandId);
			return Reaction.Performed;
			IL_16af:
			((ChoiceUI)obj15).ShowChoice("choice.strain.title", labelKeys, onSelectedCallback);
			goto IL_09ea;
			IL_09ea:
			return Reaction.Strained;
			IL_1342:
			return Reaction.Refused;
			IL_14e5:
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (Reaction)ex;
			IL_1533:
			Coroutine coroutine2 = StartCoroutine(obj6);
			goto IL_105d;
			IL_104b:
			obj6.state = (GameState)(object)state3;
			goto IL_1533;
			IL_105d:
			return Reaction.Performed;
			IL_13ee:
			object[] array2 = new object[7];
			if (commandId != null)
			{
				nint num = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj16 = default;
				if (obj16 == null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj17 = default;
					throw obj17;
				}
			}
			array2[0] = commandId;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj18 = default;
			if (obj18 != null)
			{
				nint num2 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2624 @ rdx_v148 (Il2CppClass<System.Object[]>)+40]");
				object obj19 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj20 = default;
				bool flag10 = obj20 == null;
				object obj21 = obj18;
				if (flag10)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj22 = default;
					throw obj22;
				}
			}
			array2[1] = obj18;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj23 = default;
			if (obj23 != null)
			{
				nint num3 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2689 @ rdx_v146 (Il2CppClass<System.Object[]>)+40]");
				object obj24 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj25 = default;
				bool flag11 = obj25 == null;
				object obj26 = obj23;
				if (flag11)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj27 = default;
					throw obj27;
				}
			}
			array2[2] = obj23;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj28 = default;
			if (obj28 != null)
			{
				nint num4 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2784 @ rdx_v144 (Il2CppClass<System.Object[]>)+40]");
				object obj29 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj30 = default;
				bool flag12 = obj30 == null;
				object obj31 = obj28;
				if (flag12)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj32 = default;
					throw obj32;
				}
			}
			array2[3] = obj28;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj33 = default;
			if (obj33 != null)
			{
				nint num5 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2851 @ rdx_v142 (Il2CppClass<System.Object[]>)+40]");
				object obj34 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj35 = default;
				bool flag13 = obj35 == null;
				object obj36 = obj33;
				if (flag13)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj37 = default;
					throw obj37;
				}
			}
			array2[4] = obj33;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj38 = default;
			if (obj38 != null)
			{
				nint num6 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2895 @ rdx_v140 (Il2CppClass<System.Object[]>)+40]");
				object obj39 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj40 = default;
				bool flag14 = obj40 == null;
				object obj41 = obj38;
				if (flag14)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj42 = default;
					throw obj42;
				}
			}
			array2[5] = obj38;
			object obj44 = default;
			object obj43 = (Reaction)obj44;
			if (obj43 != null)
			{
				nint num7 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2923 @ rdx_v138 (Il2CppClass<System.Object[]>)+40]");
				object obj45 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj46 = default;
				bool flag15 = obj46 == null;
				object obj47 = obj43;
				if (flag15)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj48 = default;
					throw obj48;
				}
			}
			array2[6] = obj43;
			string message2 = string.Format("[ExecuteOrder] {0} level={1} tier={2} threshold=({3},{4},{5}) reaction={6}", array2);
			Debug.Log(message2);
			if (reaction != Reaction.Refused)
			{
				bool isStrained = default;
				if (reaction != Reaction.Strained)
				{
					StartOrderFlow(commandId, cmd2, state2, isStrained);
					return Reaction.Performed;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
				UnityEngine.Object obj49 = default;
				bool flag16 = obj49 != null;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				string message3 = $"[ExecuteOrder] Strained - ChoiceUI.Instance={arg}";
				Debug.Log(message3);
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
				UnityEngine.Object obj50 = default;
				if (!(obj50 != null))
				{
					Debug.Log("[ExecuteOrder] No ChoiceUI, default flow");
					StartOrderFlow(commandId, cmd2, state2, isStrained);
					goto IL_09ea;
				}
				Debug.Log("[ExecuteOrder] ShowChoice called");
				string[] array3 = new string[2];
				if (array3.Length > 0)
				{
					array3[0] = "choice.strain.push";
					if (array3.Length > 1)
					{
						array3[1] = "choice.strain.give_up";
						Action<int> action2 = (int selected) =>
						{
							GameState state4 = default;
							OnStrainChoice(selected, commandId, cmd2, state4);
						};
						onSelectedCallback = action2;
						obj15 = obj50;
						labelKeys = array3;
						goto IL_16af;
					}
				}
				goto IL_14e5;
			}
			IEnumerator routine2 = RefusedOrderCoroutine(commandId, cmd2, state2);
			Coroutine coroutine3 = StartCoroutine(routine2);
			return Reaction.Refused;
			IL_15c3:
			IEnumerator routine3 = RefusedOrderCoroutine(commandId2, cmd, state);
			Coroutine coroutine4 = StartCoroutine(routine3);
			goto IL_1342;
		}

		private void OnGuestPussyMasturbationHesitation(int selected, CommandDefinition cmd, GameState state)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69B8]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (selected == 0)
			{
				float value = UnityEngine.Random.value;
				if (!(0.5f > value))
				{
					IEnumerator routine = RefusedOrderCoroutine("order.pussy_masturbation", cmd, state);
					Coroutine coroutine = StartCoroutine(routine);
				}
				else
				{
					ExecuteOrder_Masturbation("order.pussy_masturbation");
				}
			}
		}

		private unsafe void OnStrainChoice(int selected, string commandId, CommandDefinition cmd, GameState state)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_011e: Expected Obj, but got I
			//IL_0269: Expected VT, but got Ref
			//IL_008b: Expected VT, but got Ref
			//IL_01de: Expected Obj, but got I4
			//IL_0210: Expected Obj, but got I4
			//IL_0219: Unknown result type (might be due to invalid IL or missing references)
			//IL_021e: Expected I4, but got Unknown
			object obj2 = default;
			object obj = (object)(&obj2);
			if (selected != 0)
			{
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				if ((object)danaController != null)
				{
					_ = 0;
					_ = 0;
					_ = 0;
					_ = 0;
					_ = 0;
					ExpressionTokens tokens = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-29]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-19]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-9]");
					_ = 0;
					danaController.SetTemporaryExpression(tokens, 2.5f);
				}
				string text = LangManager.T("reaction.give_up");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
				if ((object)TurnManager.Instance != null)
				{
					TurnManager.Instance.EndTurn(2.5f);
				}
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1+77]");
			GameState gameState = (GameState)0;
			int currentTier;
			if (gameState.obedienceLevel > 5)
			{
				if (gameState.obedienceLevel > 10)
				{
					if (gameState.obedienceLevel > 15)
					{
						if (gameState.obedienceLevel > 20)
						{
							bool flag = gameState.obedienceLevel < 25;
							object obj3 = gameState.obedienceLevel - 25;
							bool flag2 = obj3 == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj4 = flag4 & flag3;
							currentTier = obj4 + 5;
						}
						else
						{
							currentTier = 4;
						}
					}
					else
					{
						currentTier = 3;
					}
				}
				else
				{
					currentTier = 2;
				}
			}
			else
			{
				currentTier = 1;
			}
			ReactionThreshold threshold = (ReactionThreshold)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
			_ = cmd.reaction;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [cmd @ r9 (Reception.Data.CommandDefinition)+30]");
			_ = 0;
			if (!StrainResolver.TryStrain(threshold, currentTier))
			{
				IEnumerator routine = StrainFailedCoroutine(commandId, cmd, gameState);
				Coroutine coroutine = StartCoroutine(routine);
			}
			else
			{
				bool isStrained = default;
				StartOrderFlow(commandId, cmd, gameState, isStrained);
			}
		}

		[IteratorStateMachine(typeof(_003CStrainFailedCoroutine_003Ed__34))]
		private IEnumerator StrainFailedCoroutine(string commandId, CommandDefinition cmd, GameState state)
		{
			_003CStrainFailedCoroutine_003Ed__34 obj = new _003CStrainFailedCoroutine_003Ed__34(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.commandId = commandId;
				obj.cmd = cmd;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public void ExecuteOrder_PushOut(string commandId)
		{
			//IL_01cd: Expected Obj, but got I4
			//IL_01df: Invalid comparison between Obj and VT
			//IL_01bf: Expected Obj, but got I4
			//IL_01b1: Expected Obj, but got I4
			//IL_01a3: Expected Obj, but got I4
			//IL_0155: Expected Obj, but got I4
			//IL_0187: Expected Obj, but got I4
			//IL_0190: Unknown result type (might be due to invalid IL or missing references)
			//IL_0195: Expected Obj, but got Unknown
			CommandDefinition commandDefinition = CommandRegistry.Get(commandId);
			CommandDefinition cmd = commandDefinition;
			if (cmd == null)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			GameState gameState = (((object)GameStateManager.Instance == null) ? null : gameStateManager.State);
			GameState state = gameState;
			if (state == null)
			{
				return;
			}
			GameState gameState2 = state;
			object obj3;
			if (gameState2.obedienceLevel > 5)
			{
				if (gameState2.obedienceLevel > 10)
				{
					if (gameState2.obedienceLevel > 15)
					{
						if (gameState2.obedienceLevel > 20)
						{
							bool flag = gameState2.obedienceLevel < 25;
							object obj = gameState2.obedienceLevel - 25;
							bool flag2 = obj == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj2 = flag4 & flag3;
							obj3 = obj2 + 5;
						}
						else
						{
							obj3 = 4;
						}
					}
					else
					{
						obj3 = 3;
					}
				}
				else
				{
					obj3 = 2;
				}
			}
			else
			{
				obj3 = 1;
			}
			CommandDefinition commandDefinition2 = cmd;
			CommandDefinition cmd2;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) > System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref commandDefinition2.reaction))
			{
				object obj4 = obj3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ rcx_v16 (Reception.Data.CommandDefinition)+30]");
				if ((nint)obj4 < 0)
				{
					object obj5 = obj3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ rcx_v16 (Reception.Data.CommandDefinition)+2C]");
					if ((nint)obj5 <= 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
						UnityEngine.Object obj6 = default;
						if (!(obj6 != null))
						{
							cmd2 = cmd;
							goto IL_03a8;
						}
						Action<int> onSelectedCallback = (int selected) =>
						{
							GameState state2 = default;
							OnPushOutStrainChoice(selected, commandId, cmd, state2);
						};
						((ChoiceUI)obj6).ShowChoice("choice.strain.title", new string[2] { "choice.strain.push", "choice.strain.give_up" }, onSelectedCallback);
						return;
					}
				}
				cmd2 = commandDefinition2;
				goto IL_03a8;
			}
			IEnumerator routine = RefusedOrderCoroutine(commandId, commandDefinition2, state);
			goto IL_027e;
			IL_03a8:
			bool isStrained = default;
			routine = PushOutCoroutine(commandId, cmd2, state, isStrained);
			goto IL_027e;
			IL_027e:
			Coroutine coroutine = StartCoroutine(routine);
		}

		private unsafe void OnPushOutStrainChoice(int selected, string commandId, CommandDefinition cmd, GameState state)
		{
			//IL_01bc: Expected VT, but got Ref
			//IL_0132: Expected Obj, but got I4
			//IL_0164: Expected Obj, but got I4
			//IL_016d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0172: Expected I4, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69BC]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (selected != 0)
			{
				string text = LangManager.T("reaction.give_up");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
				if ((object)TurnManager.Instance != null)
				{
					TurnManager.Instance.EndTurn(2.5f);
				}
				return;
			}
			GameState gameState = default;
			int currentTier;
			if (gameState.obedienceLevel > 5)
			{
				if (gameState.obedienceLevel > 10)
				{
					if (gameState.obedienceLevel > 15)
					{
						if (gameState.obedienceLevel > 20)
						{
							bool flag = gameState.obedienceLevel < 25;
							object obj = gameState.obedienceLevel - 25;
							bool flag2 = obj == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj2 = flag4 & flag3;
							currentTier = obj2 + 5;
						}
						else
						{
							currentTier = 4;
						}
					}
					else
					{
						currentTier = 3;
					}
				}
				else
				{
					currentTier = 2;
				}
			}
			else
			{
				currentTier = 1;
			}
			object obj3 = default;
			bool isStrained = default;
			IEnumerator routine = (StrainResolver.TryStrain((ReactionThreshold)(&obj3), currentTier) ? PushOutCoroutine(commandId, cmd, gameState, isStrained) : StrainFailedCoroutine(commandId, cmd, gameState));
			Coroutine coroutine = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CPushOutCoroutine_003Ed__37))]
		private IEnumerator PushOutCoroutine(string commandId, CommandDefinition cmd, GameState state, bool isStrained)
		{
			_003CPushOutCoroutine_003Ed__37 obj = new _003CPushOutCoroutine_003Ed__37(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.commandId = commandId;
				obj.cmd = cmd;
				obj.state = state;
				bool isStrained2 = default;
				obj.isStrained = isStrained2;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void SetToyStage(DanaController dana, string baseName, int stage)
		{
			//IL_009e: Expected Obj, but got I4
			//IL_00d1: Expected Obj, but got I4
			if ((object)dana == null)
			{
				return;
			}
			DanaPoseState danaPoseState = dana.State;
			if (dana.State != null && danaPoseState.attachments != null)
			{
				int num = default;
				object obj2;
				do
				{
					DanaPoseState danaPoseState2 = dana.State;
					string text = num.ToString();
					string text2 = baseName + text;
					object obj = num - stage;
					bool active = obj == null;
					danaPoseState2.attachments.Set(text2, active);
					obj2 = num + 1;
				}
				while ((nint)obj2 <= 2);
			}
		}

		[IteratorStateMachine(typeof(_003CPushOutStruggleCoroutine_003Ed__39))]
		private IEnumerator PushOutStruggleCoroutine(DanaController dana, string baseName)
		{
			_003CPushOutStruggleCoroutine_003Ed__39 obj = new _003CPushOutStruggleCoroutine_003Ed__39(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.dana = dana;
				obj.baseName = baseName;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CPushOutEjectCoroutine_003Ed__40))]
		private IEnumerator PushOutEjectCoroutine(DanaController dana, string baseName)
		{
			_003CPushOutEjectCoroutine_003Ed__40 obj = new _003CPushOutEjectCoroutine_003Ed__40(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.dana = dana;
				obj.baseName = baseName;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public void ExecuteOrder_AnalClench()
		{
			//IL_00e2: Expected Obj, but got I
			//IL_00a5: Expected VT, but got I4
			//IL_00ae: Expected Obj, but got I4
			//IL_021a: Expected Obj, but got I4
			//IL_041c: Invalid comparison between Obj and VT
			//IL_020c: Expected Obj, but got I4
			//IL_01fe: Expected Obj, but got I4
			//IL_01f0: Expected Obj, but got I4
			//IL_01a2: Expected Obj, but got I4
			//IL_01d4: Expected Obj, but got I4
			//IL_01dd: Unknown result type (might be due to invalid IL or missing references)
			//IL_01e2: Expected Obj, but got Unknown
			CommandDefinition commandDefinition = CommandRegistry.Get("order.anal_clench");
			CommandDefinition cmd = commandDefinition;
			if (cmd == null)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				gameStateManager = (GameStateManager)(object)gameStateManager.State;
			}
			GameState state = (GameState)(object)gameStateManager;
			if (state == null)
			{
				return;
			}
			GameState gameState = state;
			ReactionThreshold reactionThreshold;
			if (gameState.fartHasOccurred)
			{
				reactionThreshold = (ReactionThreshold)5;
				object obj = 6;
			}
			else
			{
				CommandDefinition commandDefinition2 = cmd;
				reactionThreshold = commandDefinition2.reaction;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v86 @ rax_v49 (Reception.Data.CommandDefinition)+30]");
				object obj = 0;
			}
			ReactionThreshold reaction = reactionThreshold;
			GameState gameState2 = state;
			object obj4;
			if (gameState2.obedienceLevel > 5)
			{
				if (gameState2.obedienceLevel > 10)
				{
					if (gameState2.obedienceLevel > 15)
					{
						if (gameState2.obedienceLevel > 20)
						{
							bool flag = gameState2.obedienceLevel < 25;
							object obj2 = gameState2.obedienceLevel - 25;
							bool flag2 = obj2 == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj3 = flag4 & flag3;
							obj4 = obj3 + 5;
						}
						else
						{
							obj4 = 4;
						}
					}
					else
					{
						obj4 = 3;
					}
				}
				else
				{
					obj4 = 2;
				}
			}
			else
			{
				obj4 = 1;
			}
			IEnumerator enumerator;
			IEnumerator routine;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4) > System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref reaction))
			{
				object obj5 = obj4;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rax_v2 (Reception.Controllers.CommandExecutor+<>c__DisplayClass41_0)+30]");
				if ((nint)obj5 < 0)
				{
					object obj6 = obj4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rax_v2 (Reception.Controllers.CommandExecutor+<>c__DisplayClass41_0)+2C]");
					if ((nint)obj6 <= 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
						UnityEngine.Object obj7 = default;
						if (obj7 != null)
						{
							Action<int> onSelectedCallback = (int selected) =>
							{
								ReactionThreshold reaction2 = default;
								OnAnalClenchStrainChoice(selected, cmd, state, reaction2);
							};
							((ChoiceUI)obj7).ShowChoice("choice.strain.title", new string[2] { "choice.strain.push", "choice.strain.give_up" }, onSelectedCallback);
							return;
						}
					}
				}
				enumerator = AnalClenchCoroutine(cmd, state, isStrained: false);
			}
			else
			{
				if (gameState2.fartHasOccurred)
				{
					_003CRefusedAnalClenchAfterFartCoroutine_003Ed__43 obj8 = new _003CRefusedAnalClenchAfterFartCoroutine_003Ed__43(0);
					obj8._003C_003E4__this = this;
					obj8.state = gameState2;
					routine = obj8;
					goto IL_0447;
				}
				enumerator = RefusedOrderCoroutine("order.anal_clench", cmd, gameState2);
			}
			routine = enumerator;
			goto IL_0447;
			IL_0447:
			Coroutine coroutine = StartCoroutine(routine);
		}

		private unsafe void OnAnalClenchStrainChoice(int selected, CommandDefinition cmd, GameState state, ReactionThreshold reaction)
		{
			//IL_0261: Expected VT, but got Ref
			//IL_0132: Expected Obj, but got I4
			//IL_0164: Expected Obj, but got I4
			//IL_016d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0172: Expected I4, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69C1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (selected != 0)
			{
				string text = LangManager.T("reaction.give_up");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
				if ((object)TurnManager.Instance != null)
				{
					TurnManager.Instance.EndTurn(2.5f);
				}
				return;
			}
			int currentTier;
			if (state.obedienceLevel > 5)
			{
				if (state.obedienceLevel > 10)
				{
					if (state.obedienceLevel > 15)
					{
						if (state.obedienceLevel > 20)
						{
							bool flag = state.obedienceLevel < 25;
							object obj = state.obedienceLevel - 25;
							bool flag2 = obj == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj2 = flag4 & flag3;
							currentTier = obj2 + 5;
						}
						else
						{
							currentTier = 4;
						}
					}
					else
					{
						currentTier = 3;
					}
				}
				else
				{
					currentTier = 2;
				}
			}
			else
			{
				currentTier = 1;
			}
			object obj3 = default;
			IEnumerator routine = (StrainResolver.TryStrain((ReactionThreshold)(&obj3), currentTier) ? AnalClenchCoroutine(cmd, state, isStrained: true) : StrainFailedCoroutine("order.anal_clench", cmd, state));
			Coroutine coroutine = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CRefusedAnalClenchAfterFartCoroutine_003Ed__43))]
		private IEnumerator RefusedAnalClenchAfterFartCoroutine(CommandDefinition cmd, GameState state)
		{
			_003CRefusedAnalClenchAfterFartCoroutine_003Ed__43 obj = new _003CRefusedAnalClenchAfterFartCoroutine_003Ed__43(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CAnalClenchCoroutine_003Ed__44))]
		private IEnumerator AnalClenchCoroutine(CommandDefinition cmd, GameState state, bool isStrained)
		{
			_003CAnalClenchCoroutine_003Ed__44 obj = new _003CAnalClenchCoroutine_003Ed__44(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				obj.isStrained = isStrained;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CAnalBigToggleCoroutine_003Ed__45))]
		private IEnumerator AnalBigToggleCoroutine(DanaController dana)
		{
			_003CAnalBigToggleCoroutine_003Ed__45 obj = new _003CAnalBigToggleCoroutine_003Ed__45(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.dana = dana;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CFartSequenceCoroutine_003Ed__46))]
		private IEnumerator FartSequenceCoroutine(DanaController dana, GameState state)
		{
			_003CFartSequenceCoroutine_003Ed__46 obj = new _003CFartSequenceCoroutine_003Ed__46(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.dana = dana;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private Transform FindAttachmentTransform(DanaController dana, string name)
		{
			UnityEngine.Object obj;
			if ((object)dana != null)
			{
				DanaPoseState danaPoseState = dana.State;
				if (dana.State != null)
				{
					MultiToggle attachments = danaPoseState.attachments;
					if (danaPoseState.attachments != null)
					{
						obj = attachments.parent;
						goto IL_007f;
					}
				}
			}
			obj = null;
			goto IL_007f;
			IL_01d8:
			return (Transform)(object)new NullReferenceException();
			IL_01ce:
			Transform transform = null;
			goto IL_0239;
			IL_007f:
			if (!(obj != null))
			{
				goto IL_01ce;
			}
			if ((object)dana != null)
			{
				DanaPoseState danaPoseState2 = dana.State;
				if (dana.State != null)
				{
					MultiToggle attachments2 = danaPoseState2.attachments;
					if (danaPoseState2.attachments != null)
					{
						bool flag = (object)attachments2.parent == null;
						int num = 0;
						int num2 = 0;
						if (!flag)
						{
							while (true)
							{
								int childCount = attachments2.parent.childCount;
								if (num2 >= childCount)
								{
									break;
								}
								transform = attachments2.parent.GetChild(num);
								if ((object)transform == null)
								{
									goto IL_01d8;
								}
								string actual = transform.name;
								if (!SingleSlot.NameMatches(actual, name))
								{
									num++;
									num2 = num;
									continue;
								}
								goto IL_0239;
							}
							goto IL_01ce;
						}
					}
				}
			}
			goto IL_01d8;
			IL_0239:
			return transform;
		}

		[IteratorStateMachine(typeof(_003CRefusedOrderCoroutine_003Ed__48))]
		private IEnumerator RefusedOrderCoroutine(string commandId, CommandDefinition cmd, GameState state)
		{
			_003CRefusedOrderCoroutine_003Ed__48 obj = new _003CRefusedOrderCoroutine_003Ed__48(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.commandId = commandId;
				obj.cmd = cmd;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private unsafe bool HandleRefusalStack(GameState state)
		{
			//IL_0443: Expected I4, but got Obj
			//IL_0033: Expected Obj, but got I4
			//IL_054a: Expected Obj, but got I4
			//IL_007f: Expected I4, but got F8
			//IL_0107: Expected F8, but got I4
			//IL_0263: Expected Obj, but got I4
			//IL_024c: Expected Obj, but got I4
			//IL_02a7: Unknown result type (might be due to invalid IL or missing references)
			//IL_02ac: Expected Obj, but got Unknown
			//IL_0235: Expected Obj, but got I4
			//IL_0227: Expected Obj, but got I4
			//IL_01f9: Expected Obj, but got I4
			//IL_0210: Expected Obj, but got I4
			//IL_01cb: Expected Obj, but got I4
			//IL_03d3: Expected VT, but got Ref
			object obj3;
			int num11;
			if (state != null)
			{
				int num = ++state.refusalStack;
				object obj = num - 1;
				state.refusedThisTurn = true;
				float num2 = (float)obj * 3.75f;
				float num3 = num2 + 5f;
				float num4 = num3 + 0.5f;
				double num5 = Math.Floor(num4);
				object obj2 = num - 1;
				float num6 = (float)obj2 * 0.75f;
				float num7 = num6 + 3f;
				float num8 = num7 + 0.5f;
				int delta = (int)(0.0 - num5);
				state.ChangeArousal(delta);
				double num9 = Math.Floor(num8);
				double num10 = (double)state.orgasm - num9;
				if (!(0.0 > num10))
				{
					if (num10 > 100.0)
					{
						num10 = 100.0;
					}
				}
				else
				{
					num10 = 0.0;
				}
				state.orgasm = (float)num10;
				if (state.obedienceLevel > 5)
				{
					if (state.obedienceLevel > 7)
					{
						if (state.obedienceLevel > 10)
						{
							if (state.obedienceLevel <= 14)
							{
								obj3 = 5;
								goto IL_04a1;
							}
							if (state.obedienceLevel > 18)
							{
								if (state.obedienceLevel > 23)
								{
									goto IL_03d8;
								}
								obj3 = 7;
								num11 = 4;
							}
							else
							{
								bool flag = state.obedienceLevel <= 15;
								obj3 = 6;
								if (flag)
								{
									goto IL_04a1;
								}
								obj3 = 6;
								num11 = 4;
							}
						}
						else
						{
							obj3 = 4;
							num11 = 2;
						}
					}
					else
					{
						obj3 = 3;
						num11 = 2;
					}
				}
				else
				{
					obj3 = 2;
					num11 = 1;
				}
				goto IL_0271;
			}
			goto IL_0435;
			IL_0271:
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (state.refusalStack < (nint)obj3)
			{
				object obj4 = obj3 - 1;
				if (state.refusalStack == (nint)obj4)
				{
					string text = LangManager.T("refusal.warning");
					if ((object)SystemLog.Instance != null)
					{
						SystemLog.Instance.Add(text, 4);
					}
					if (num11 == 1)
					{
						string text2 = LangManager.T("refusal.warning.lv1_extra");
						if ((object)SystemLog.Instance != null)
						{
							SystemLog.Instance.Add(text2, 4);
						}
					}
					state.warningIssued = true;
					state.refusalDIdleSeconds = 0f;
					state.refusalDActive = true;
					if (danaController != null)
					{
						bool isRage = default;
						ExpressionTokens refusalWarningTokens = GetRefusalWarningTokens(state, num11, isRage);
						if ((object)danaController == null)
						{
							goto IL_0435;
						}
						object obj5 = default;
						danaController.SetTemporaryExpression((ExpressionTokens)(&obj5), 3f);
					}
				}
				goto IL_03d8;
			}
			_003CRageQuitCoroutine_003Ed__56 obj6 = new _003CRageQuitCoroutine_003Ed__56(0);
			if (obj6 != null)
			{
				obj6._003C_003E4__this = this;
				obj6.state = state;
				obj6.dana = danaController;
				Coroutine coroutine = StartCoroutine(obj6);
				return true;
			}
			goto IL_0435;
			IL_03d8:
			return false;
			IL_04a1:
			num11 = 3;
			goto IL_0271;
			IL_0435:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		private string BuildRefuseDeltaSuffix(GameState state, int arBefore, int expBefore, float orgBefore)
		{
			//IL_002b: Expected Obj, but got I4
			//IL_0047: Expected Obj, but got I4
			string text = LangManager.T("stat.arousal");
			string text2 = LangManager.T("stat.orgasm");
			string text3 = LangManager.T("stat.exp");
			object obj = default;
			float num = state.orgasm - (float)obj;
			object obj2 = state.arousal - arBefore;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			int num2 = default;
			object obj3 = state.obedienceExp - num2;
			List<string> list = new List<string>();
			if (obj2 != null && !text.StartsWith("["))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				string item = $"{text} {arg}";
				list.Add(item);
				num2 = 0;
				object obj4 = obj2;
			}
			object obj5 = default;
			if (obj5 != null && !text2.StartsWith("["))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg2 = default;
				string item2 = $"{text2} {arg2}";
				list.Add(item2);
				num2 = 0;
				object obj4 = obj5;
			}
			if (obj3 != null && !text3.StartsWith("["))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg3 = default;
				string item3 = $"{text3} {arg3}";
				if (list == null)
				{
					return (string)(object)new NullReferenceException();
				}
				list.Add(item3);
			}
			if (list._size == 0)
			{
				return "";
			}
			string text4 = string.Join(", ", list);
			return " (" + text4 + ")";
		}

		private static void DanaSay(string baseKey, int priority)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69CA]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text = LangManager.T(baseKey);
			if (!text.StartsWith("["))
			{
				string text2;
				if (UnityEngine.Random.Range(0, 3) == 0)
				{
					text2 = baseKey;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					string text3 = $"{baseKey}.alt{arg}";
					text2 = text3;
				}
				string text4 = LangManager.T(text2);
				if (text4.StartsWith("["))
				{
					text2 = baseKey;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6989]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				string text5 = LangManager.T(text2);
				bool flag = text2.StartsWith("dana.");
				bool flag2 = !flag;
				string text6 = text5;
				if (!flag2)
				{
					string text7 = "<color=#FFA8B0>" + text5 + "</color>";
					text6 = text7;
				}
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text6, priority);
				}
				if ((object)DanaVoiceManager.Instance != null)
				{
					DanaVoiceManager.Instance.PlayVoice(text2);
				}
			}
		}

		private static string DanaCat(GameState state)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69CB]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				if (state.obedienceLevel > 5 && state.obedienceLevel > 10)
				{
					if (state.obedienceLevel > 15 && state.obedienceLevel > 20)
					{
						return "high";
					}
					return "mid";
				}
				return "low";
			}
			return (string)(object)new NullReferenceException();
		}

		private static string DanaArOrg(GameState state)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69CC]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				string text;
				if (state.arousal < 33)
				{
					text = "low";
				}
				else
				{
					bool flag = state.arousal >= 75;
					text = "high";
					if (!flag)
					{
						text = "mid";
					}
				}
				bool flag2 = !(30f < state.orgasm);
				string text2 = "low";
				if (!flag2)
				{
					bool flag3 = 55f < state.orgasm;
					text2 = "high";
					if (!flag3)
					{
						text2 = "mid";
					}
				}
				return text + "_" + text2;
			}
			return (string)(object)new NullReferenceException();
		}

		private static string GetMastDanaKey(MasturbationType type)
		{
			//IL_00c6: Expected Obj, but got I4
			//IL_003c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0041: Expected Obj, but got Unknown
			//IL_0058: Unknown result type (might be due to invalid IL or missing references)
			//IL_005d: Expected Obj, but got Unknown
			//IL_0074: Unknown result type (might be due to invalid IL or missing references)
			//IL_0079: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69CD]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj = type - 1;
			bool flag = type == MasturbationType.Boob;
			if (!flag)
			{
				object obj2 = obj - 1;
				if (flag)
				{
					return "mast_pussy";
				}
				object obj3 = obj2 - 1;
				if (!flag)
				{
					object obj4 = obj3 - 1;
					if (!flag && (nint)obj4 != 1)
					{
						return null;
					}
					return "mast_boob_pussy";
				}
			}
			return "mast_boob";
		}

		private unsafe void IssueWarning(GameState state, DanaController dana, int tier)
		{
			//IL_00eb: Expected VT, but got Ref
			string text = LangManager.T("refusal.warning");
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text, 4);
			}
			if (tier == 1)
			{
				string text2 = LangManager.T("refusal.warning.lv1_extra");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text2, 4);
				}
			}
			state.warningIssued = true;
			state.refusalDIdleSeconds = 0f;
			state.refusalDActive = true;
			if (dana != null)
			{
				bool isRage = default;
				ExpressionTokens refusalWarningTokens = GetRefusalWarningTokens(state, tier, isRage);
				object obj = default;
				dana.SetTemporaryExpression((ExpressionTokens)(&obj), 3f);
			}
		}

		[IteratorStateMachine(typeof(_003CRageQuitCoroutine_003Ed__56))]
		private IEnumerator RageQuitCoroutine(GameState state, DanaController dana, int tier)
		{
			_003CRageQuitCoroutine_003Ed__56 obj = new _003CRageQuitCoroutine_003Ed__56(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.state = state;
				obj.dana = dana;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private unsafe ExpressionTokens? GetRageQuitTokens(DanaController dana, GameState state)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_01d1: Expected VT, but got Obj
			//IL_01a3: Expected Obj, but got I4
			//IL_01fe: Expected VT, but got Ref
			//IL_020c: Expected VT, but got Ref
			//IL_0253: Expected native int or pointer, but got VT
			//IL_0268: Expected Obj, but got I
			//IL_028c: Expected F4, but got I
			//IL_029e: Expected F4, but got I
			//IL_013d: Expected Obj, but got I4
			//IL_01f0: Expected VT, but got Obj
			//IL_0098: Expected Obj, but got I4
			//IL_00c6: Expected F4, but got I
			object obj2 = default;
			object obj = (object)(&obj2);
			IntPtr intPtr = default;
			if (intPtr == (IntPtr)0)
			{
				goto IL_01c3;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ r9 (Il2CppMethodInfo)+60]");
			CommandExecutor commandExecutor;
			if ((nint)0 != 4)
			{
				if (state == null)
				{
					goto IL_01c3;
				}
				if (!((DanaController)(object)state).HasHead("Head2"))
				{
					if (!((DanaController)(object)state).HasHead("Head1"))
					{
						commandExecutor = (CommandExecutor)0;
						((UnityEngine.Object)this).m_CachedPtr = (IntPtr)0;
						_ = 0;
						idleSecondsCounter = 0f;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-1]");
						lastVibeSayGameTime = 0f;
						goto IL_01ee;
					}
					_ = 0;
					_ = 0;
					_ = 0;
					_ = 0;
					_ = 0;
				}
				else
				{
					_ = 0;
					_ = 0;
					_ = 0;
					object obj3 = "5";
					object obj4 = "D";
					object obj5 = 0;
					object obj6 = "Head2";
					object obj7 = "2";
					object obj8 = "2-4";
				}
			}
			else
			{
				_ = 0;
				_ = 0;
				_ = 0;
				object obj3 = "8";
				object obj4 = "D";
				object obj5 = 0;
				object obj6 = "Head1";
				object obj7 = "4";
				object obj8 = "1-1";
			}
			ExpressionTokens value = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 15));
			ExpressionTokens? expressionTokens = (ExpressionTokens?)(object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 49));
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-51]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-61]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-41]");
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens, new ExpressionTokens?(value));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-31]");
			commandExecutor = (CommandExecutor)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-21]");
			((UnityEngine.Object)this).m_CachedPtr = (IntPtr)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-11]");
			idleSecondsCounter = 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-1]");
			lastVibeSayGameTime = 0f;
			goto IL_01ee;
			IL_01ee:
			return (ExpressionTokens?)(object)this;
			IL_01c3:
			NullReferenceException ex = new NullReferenceException();
			return (ExpressionTokens?)(object)ex;
		}

		private unsafe ExpressionTokens GetRefusalWarningTokens(GameState state, int tier, bool isRage)
		{
			//IL_0659: Expected VT, but got Obj
			//IL_05d4: Expected native int or pointer, but got VT
			//IL_05de: Expected native int or pointer, but got VT
			//IL_05e8: Expected native int or pointer, but got VT
			//IL_06a8: Expected native int or pointer, but got VT
			//IL_0064: Expected Obj, but got I4
			//IL_0094: Expected Obj, but got I4
			//IL_0276: Expected native int or pointer, but got VT
			//IL_0280: Expected native int or pointer, but got VT
			//IL_028a: Expected native int or pointer, but got VT
			//IL_0549: Expected native int or pointer, but got VT
			//IL_0553: Expected native int or pointer, but got VT
			//IL_055d: Expected native int or pointer, but got VT
			//IL_00da: Unknown result type (might be due to invalid IL or missing references)
			//IL_00df: Expected Obj, but got Unknown
			//IL_030c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0311: Expected Obj, but got Unknown
			//IL_01fc: Expected native int or pointer, but got VT
			//IL_0206: Expected native int or pointer, but got VT
			//IL_0210: Expected native int or pointer, but got VT
			//IL_04be: Expected native int or pointer, but got VT
			//IL_04c8: Expected native int or pointer, but got VT
			//IL_04d2: Expected native int or pointer, but got VT
			//IL_00f6: Unknown result type (might be due to invalid IL or missing references)
			//IL_00fb: Expected Obj, but got Unknown
			//IL_0328: Unknown result type (might be due to invalid IL or missing references)
			//IL_032d: Expected Obj, but got Unknown
			//IL_0195: Expected native int or pointer, but got VT
			//IL_019f: Expected native int or pointer, but got VT
			//IL_01a9: Expected native int or pointer, but got VT
			//IL_042e: Expected native int or pointer, but got VT
			//IL_0438: Expected native int or pointer, but got VT
			//IL_0442: Expected native int or pointer, but got VT
			//IL_035d: Expected native int or pointer, but got VT
			//IL_0367: Expected native int or pointer, but got VT
			//IL_0371: Expected native int or pointer, but got VT
			//IL_03b2: Expected native int or pointer, but got VT
			//IL_03bc: Expected native int or pointer, but got VT
			//IL_03c6: Expected native int or pointer, but got VT
			//IL_012e: Expected native int or pointer, but got VT
			//IL_0138: Expected native int or pointer, but got VT
			//IL_0142: Expected native int or pointer, but got VT
			if (state == null)
			{
				goto IL_064b;
			}
			object obj4 = default;
			ExpressionTokens expressionTokens = default;
			string eye;
			string head;
			string eyebrow;
			ExpressionTokens expressionTokens2;
			if (state.currentDanaPose != DanaPose.B2)
			{
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				object obj;
				if (!(danaController != null))
				{
					obj = tier - 1;
				}
				else
				{
					if ((object)danaController == null)
					{
						goto IL_064b;
					}
					obj = tier - 1;
					if (danaController.HasHead("Head2"))
					{
						bool flag = tier == 1;
						if (!flag)
						{
							object obj2 = obj - 1;
							if (!flag)
							{
								object obj3 = obj2 - 1;
								if (!flag)
								{
									if ((nint)obj3 != 1)
									{
										goto IL_0358;
									}
									bool flag2 = obj4 == null;
									System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
									System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
									System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
									if (!flag2)
									{
										eye = "1-5";
										head = "Head2";
										eyebrow = "3";
										expressionTokens2 = expressionTokens;
									}
									else
									{
										eye = "2-4";
										head = "Head2";
										eyebrow = "3";
										expressionTokens2 = expressionTokens;
									}
								}
								else
								{
									System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
									System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
									System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
									bool flag3 = obj4 != null;
									eye = "1-4";
									head = "Head2";
									eyebrow = "2";
									if (flag3)
									{
										goto IL_058b;
									}
									eye = "1-4";
									head = "Head2";
									eyebrow = "2";
									expressionTokens2 = expressionTokens;
								}
							}
							else
							{
								bool flag4 = obj4 == null;
								System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
								System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
								System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
								if (!flag4)
								{
									eye = "2-5";
									head = "Head2";
									eyebrow = "2";
									expressionTokens2 = expressionTokens;
								}
								else
								{
									eye = "2-4";
									head = "Head2";
									eyebrow = "2";
									expressionTokens2 = expressionTokens;
								}
							}
						}
						else
						{
							bool flag5 = obj4 == null;
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
							eye = "2-5";
							head = "Head2";
							eyebrow = "2";
							if (!flag5)
							{
								goto IL_058b;
							}
							eye = "2-5";
							head = "Head2";
							eyebrow = "2";
							expressionTokens2 = expressionTokens;
						}
						goto IL_068c;
					}
				}
				bool flag6 = obj == null;
				if (!flag6)
				{
					object obj5 = obj - 1;
					if (!flag6)
					{
						object obj6 = obj5 - 1;
						if (!flag6)
						{
							if ((nint)obj6 != 1)
							{
								goto IL_0358;
							}
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
							bool flag7 = obj4 != null;
							head = "Head1";
							eyebrow = "2";
							if (flag7)
							{
								goto IL_0244;
							}
							head = "Head1";
							eyebrow = "2";
						}
						else
						{
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
							System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
							bool flag8 = obj4 != null;
							head = "Head1";
							eyebrow = "2";
							if (flag8)
							{
								goto IL_0244;
							}
							head = "Head1";
							eyebrow = "2";
						}
						eye = "3-2";
						expressionTokens2 = expressionTokens;
						goto IL_068c;
					}
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
					bool flag9 = obj4 == null;
					head = "Head1";
					eyebrow = "2";
					if (!flag9)
					{
						goto IL_0244;
					}
					head = "Head1";
					eyebrow = "2";
				}
				else
				{
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
					System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
					bool flag10 = obj4 == null;
					head = "Head1";
					eyebrow = "2";
					if (!flag10)
					{
						eye = "2-1";
						head = "Head1";
						eyebrow = "2";
						expressionTokens2 = expressionTokens;
						goto IL_068c;
					}
				}
				eye = "5-2";
				expressionTokens2 = expressionTokens;
			}
			else
			{
				bool flag11 = obj4 == null;
				System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
				System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
				System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
				if (!flag11)
				{
					eye = "2-1";
					head = "Head1";
					eyebrow = "3";
					expressionTokens2 = expressionTokens;
				}
				else
				{
					eye = "5-1";
					head = "Head1";
					eyebrow = "4";
					expressionTokens2 = expressionTokens;
				}
			}
			goto IL_068c;
			IL_0358:
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->head, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->eye, null);
			System.Runtime.CompilerServices.Unsafe.Write(&((ExpressionTokens*)(nint)expressionTokens)->blush, null);
			eye = "2-1";
			head = "Head1";
			eyebrow = "2";
			expressionTokens2 = expressionTokens;
			goto IL_068c;
			IL_058b:
			expressionTokens2 = expressionTokens;
			goto IL_068c;
			IL_068c:
			string mouth = default;
			string blush = default;
			string despise = default;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)expressionTokens2, new ExpressionTokens(head, eyebrow, eye, mouth, blush, despise));
			return expressionTokens;
			IL_0244:
			eye = "2-1";
			expressionTokens2 = expressionTokens;
			goto IL_068c;
			IL_064b:
			NullReferenceException ex = new NullReferenceException();
			return (ExpressionTokens)ex;
		}

		private unsafe void TriggerOutfitExpression(OutfitState targetState, bool topChanged, bool botChanged, GameState state)
		{
			//IL_006f: Expected I4, but got VT
			//IL_0078: Invalid comparison between VT and I4
			//IL_00a6: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ab: Expected Obj, but got Unknown
			//IL_03ee: Expected F4, but got I
			//IL_0408: Expected F4, but got I
			//IL_0497: Invalid comparison between VT and I4
			//IL_04c2: Expected VT, but got Ref
			//IL_01c0: Expected F4, but got I
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (!(danaController != null))
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+60]");
			bool flag4 = default;
			ObedienceCategory cat;
			if ((nint)0 != 4)
			{
				(int, int) tuple = OutfitHelper.ToIndices(targetState);
				int num = tuple >> 32;
				bool flag;
				if (tuple == ((int, int))(object)0)
				{
					flag = true;
				}
				else
				{
					object obj = tuple - -1;
					bool flag2 = obj == null;
					flag = flag2;
				}
				bool flag3 = num == -1;
				int num2 = 0;
				if (!flag3)
				{
					num2 = num;
				}
				bool topOff = flag;
				int botStage = num2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+60]");
				ExpressionCategory? outfitExpressionCategory = ExpressionResolver.GetOutfitExpressionCategory(topOff, botStage, DanaPose.A, topChanged, flag4);
				if (outfitExpressionCategory == (object)0)
				{
					return;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+28]");
				if ((nint)0 > (nint)5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+28]");
					if ((nint)0 > (nint)10)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+28]");
						bool flag5 = (nint)0 <= (nint)15;
						cat = ObedienceCategory.Mid;
						if (!flag5)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+28]");
							bool flag6 = (nint)0 <= (nint)20;
							cat = ObedienceCategory.Mid;
							if (!flag6)
							{
								cat = ObedienceCategory.High;
							}
						}
						goto IL_01a2;
					}
				}
				cat = ObedienceCategory.Low;
				goto IL_01a2;
			}
			if (!topChanged && !botChanged)
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+28]");
			ObedienceCategory cat2;
			if ((nint)0 > (nint)5)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+28]");
				if ((nint)0 > (nint)10)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+28]");
					if ((nint)0 > (nint)15)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+28]");
						if ((nint)0 > (nint)20)
						{
							cat2 = ObedienceCategory.High;
							goto IL_03d0;
						}
					}
					cat2 = ObedienceCategory.Mid;
					goto IL_03d0;
				}
			}
			cat2 = ObedienceCategory.Low;
			goto IL_03d0;
			IL_01a2:
			SubmissionLevel sub = ExpressionResolver.ConvertCategory(cat);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+50]");
			ArousalLevel arousalLevel = ExpressionResolver.GetArousalLevel(0f);
			ExpressionCategory? expressionCategory = default;
			ExpressionCategory value = expressionCategory.Value;
			ExpressionTokens expressionTokens = ((value == ExpressionCategory.UndressedVisible) ? ExpressionResolver.GetTokens_UndressedVisible(sub, arousalLevel) : ExpressionResolver.GetTokens_UndressedHidden(sub, arousalLevel));
			string head = expressionTokens.head;
			if (!string.IsNullOrEmpty(expressionTokens.head) && !danaController.HasHead(expressionTokens.head) && danaController.HasHead("Head1"))
			{
				head = ExpressionResolver.GetTokens_OrderReceived(sub, arousalLevel, isWorkFocused: false).head;
			}
			string text = head;
			goto IL_04b0;
			IL_03d0:
			SubmissionLevel sub2 = ExpressionResolver.ConvertCategory(cat2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+50]");
			ArousalLevel arousalLevel2 = ExpressionResolver.GetArousalLevel(0f);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ stack_28+34]");
			OrgasmStage orgasmStage = ExpressionResolver.GetOrgasmStage(0f);
			text = ExpressionResolver.GetTokens_B2(B2Context.OutfitChange, sub2, arousalLevel2, flag4 ? OrgasmStage.Mid : OrgasmStage.Low).head;
			goto IL_04b0;
			IL_04b0:
			danaController.SetTemporaryExpression((ExpressionTokens)(&text), 3f);
		}

		private unsafe void TriggerOrderExpression(CommandDefinition cmd, GameState state, Reaction reaction, bool forceShameful = false)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0476: Expected F4, but got I4
			//IL_031d: Expected F4, but got I4
			//IL_0274: Expected Obj, but got I4
			//IL_0589: Expected Obj, but got I4
			//IL_01c6: Expected Obj, but got I4
			//IL_01f8: Expected Obj, but got I4
			//IL_0201: Unknown result type (might be due to invalid IL or missing references)
			//IL_0206: Expected I4, but got Unknown
			//IL_0621: Expected VT, but got Ref
			//IL_0543: Expected Obj, but got I
			//IL_0553: Expected Obj, but got I
			//IL_0563: Expected Obj, but got I
			object obj2 = default;
			object obj = (object)(&obj2);
			_ = 0;
			_ = 0;
			_ = 0;
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (!(danaController != null))
			{
				return;
			}
			ObedienceCategory cat = ((state.obedienceLevel > 5 && state.obedienceLevel > 10) ? ((state.obedienceLevel <= 15 || state.obedienceLevel <= 20) ? ObedienceCategory.Mid : ObedienceCategory.High) : ObedienceCategory.Low);
			SubmissionLevel sub = ExpressionResolver.ConvertCategory(cat);
			int num;
			if (state.obedienceLevel > 5)
			{
				bool flag = state.obedienceLevel <= 10;
				num = 2;
				if (!flag)
				{
					if (state.obedienceLevel > 15)
					{
						if (state.obedienceLevel > 20)
						{
							bool flag2 = state.obedienceLevel < 25;
							object obj3 = state.obedienceLevel - 25;
							bool flag3 = obj3 == null;
							bool flag4 = !flag2;
							bool flag5 = !flag3;
							object obj4 = flag5 & flag4;
							num = obj4 + 5;
						}
						else
						{
							num = 4;
						}
					}
					else
					{
						num = 3;
					}
				}
			}
			else
			{
				num = 1;
			}
			bool flag7;
			if (state.currentDanaPose != DanaPose.B2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1+77]");
				bool flag6 = (nint)0 != 0;
				flag7 = true;
				if (!flag6)
				{
					object obj5 = reaction - 1;
					bool flag8 = (nint)obj5 <= 1;
					flag7 = true;
					if (!flag8)
					{
						if (reaction == Reaction.Performed)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [cmd @ rdx (Reception.Data.CommandDefinition)+30]");
							if ((nint)0 >= (nint)5)
							{
								bool flag9 = num < 5;
								flag7 = !flag9;
								goto IL_030f;
							}
						}
						flag7 = false;
					}
				}
				goto IL_030f;
			}
			ArousalLevel arousalLevel = ExpressionResolver.GetArousalLevel(state.arousal);
			OrgasmStage orgasmStage = ExpressionResolver.GetOrgasmStage(state.orgasm);
			B2Context ctx;
			string text3;
			string text2;
			string text;
			if (cmd.id != "order.anal_clench")
			{
				if (cmd.id != "order.dildo_push_out" && !(cmd.id == "order.vibe_push_out"))
				{
					_ = 0;
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-49]");
					text = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-59]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-69]");
					text3 = (string)0;
					goto IL_0613;
				}
				ctx = B2Context.AnalSqueeze_Performed;
			}
			else
			{
				object obj6 = reaction - 2;
				bool flag10 = obj6 == null;
				bool flag11 = !flag10;
				ctx = (B2Context)((flag11 ? 1 : 0) + 5);
			}
			OrgasmStage orgasm = default;
			ExpressionTokens tokens_B = ExpressionResolver.GetTokens_B2(ctx, sub, arousalLevel, orgasm);
			text3 = tokens_B.head;
			_ = tokens_B.head;
			text2 = tokens_B.eye;
			_ = tokens_B.eye;
			text = tokens_B.blush;
			_ = tokens_B.blush;
			goto IL_0613;
			IL_0613:
			ExpressionTokens tokens = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
			danaController.SetTemporaryExpression(tokens, 3f);
			return;
			IL_030f:
			ArousalLevel arousalLevel2 = ExpressionResolver.GetArousalLevel(state.arousal);
			ExpressionTokens expressionTokens = (flag7 ? ExpressionResolver.GetTokens_ShamefulOrder(sub, reaction, num) : ExpressionResolver.GetTokens_OrderReceived(sub, arousalLevel2, state.isWorkFocused));
			string blush = expressionTokens.blush;
			string eye = expressionTokens.eye;
			string head = expressionTokens.head;
			if (!string.IsNullOrEmpty(expressionTokens.head) && !danaController.HasHead(expressionTokens.head) && danaController.HasHead("Head1"))
			{
				ExpressionTokens tokens_OrderReceived = ExpressionResolver.GetTokens_OrderReceived(sub, arousalLevel2, isWorkFocused: false);
				head = tokens_OrderReceived.head;
				eye = tokens_OrderReceived.eye;
				blush = tokens_OrderReceived.blush;
			}
			goto IL_0613;
		}

		private unsafe void TriggerTouchExpression(string commandId, GameState state)
		{
			//IL_0108: Expected F4, but got I4
			//IL_01e6: Invalid comparison between VT and I4
			//IL_014e: Invalid comparison between VT and I4
			//IL_017d: Expected Obj, but got I4
			//IL_01a7: Expected Obj, but got I8
			//IL_01c1: Expected Obj, but got I8
			//IL_0264: Expected VT, but got Ref
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (!(danaController != null))
			{
				return;
			}
			ObedienceCategory cat = ((state.obedienceLevel > 5 && state.obedienceLevel > 10) ? ((state.obedienceLevel <= 15 || state.obedienceLevel <= 20) ? ObedienceCategory.Mid : ObedienceCategory.High) : ObedienceCategory.Low);
			SubmissionLevel sub = ExpressionResolver.ConvertCategory(cat);
			ArousalLevel arousalLevel = ExpressionResolver.GetArousalLevel(state.arousal);
			if (state.currentDanaPose != DanaPose.B2)
			{
				ExpressionCategory? touchExpressionCategory = ExpressionResolver.GetTouchExpressionCategory(commandId);
				if (touchExpressionCategory == (object)0)
				{
					return;
				}
				ExpressionCategory? expressionCategory = default;
				ExpressionCategory value = expressionCategory.Value;
				object obj = value + -10;
				if ((nint)obj > 6)
				{
					return;
				}
				object obj2 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v260 @ rdx_v14+449240+v461 @ rax_v24*4]");
				object obj3 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v265 @ rcx_v19 (should have been resolved before IL gen)");
			}
			B2Context? b2ContextForTouch = ExpressionResolver.GetB2ContextForTouch(commandId);
			if (b2ContextForTouch != (object)0)
			{
				OrgasmStage orgasmStage = ExpressionResolver.GetOrgasmStage(state.orgasm);
				B2Context? b2Context = default;
				B2Context value2 = b2Context.Value;
				OrgasmStage orgasm = default;
				ExpressionTokens tokens_B = ExpressionResolver.GetTokens_B2(value2, sub, arousalLevel, orgasm);
				string text = default;
				danaController.SetTemporaryExpression((ExpressionTokens)(&text), 4.5f);
			}
		}

		private void StartOrderFlow(string commandId, CommandDefinition cmd, GameState state, bool isStrained)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69D5]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Reaction reaction = default;
			bool forceShameful = default;
			TriggerOrderExpression(cmd, state, reaction, forceShameful);
			bool isBoobs = commandId == "order.uncover_boobs";
			bool flag = commandId == "order.uncover_ass";
			bool isManko = commandId == "order.uncover_manko";
			bool flag2 = commandId != "order.B_decline_blowjob";
			bool flag3 = commandId != "order.work_focus";
			_003CWorkFocusFlowCoroutine_003Ed__63 obj2;
			IEnumerator routine;
			if ((object)this == null)
			{
				if (flag2)
				{
					if (flag3)
					{
						if (commandId != "order.parade_rest")
						{
							DanaPose targetPose = ParseTargetPoseFromCommandId(commandId);
							_003CPoseChangeFlowCoroutine_003Ed__64 obj = new _003CPoseChangeFlowCoroutine_003Ed__64(0);
							obj._003C_003E4__this = this;
							obj.cmd = cmd;
							obj.state = state;
							obj.targetPose = targetPose;
							obj.isStrained = (byte)reaction != 0;
							obj2 = (_003CWorkFocusFlowCoroutine_003Ed__63)(object)obj;
							goto IL_0244;
						}
						IEnumerator enumerator = ParadeRestFlowCoroutine(cmd);
						routine = enumerator;
						goto IL_0251;
					}
					_003CWorkFocusFlowCoroutine_003Ed__63 obj3 = new _003CWorkFocusFlowCoroutine_003Ed__63(0);
					obj2 = obj3;
				}
				else
				{
					_003CDeclineBlowjobFlowCoroutine_003Ed__66 obj4 = new _003CDeclineBlowjobFlowCoroutine_003Ed__66(0);
					obj2 = (_003CWorkFocusFlowCoroutine_003Ed__63)(object)obj4;
				}
				obj2._003C_003E4__this = this;
				obj2.cmd = cmd;
				obj2.state = state;
				obj2.isStrained = (byte)reaction != 0;
			}
			else
			{
				_003CUncoverFlowCoroutine_003Ed__65 obj5 = new _003CUncoverFlowCoroutine_003Ed__65(0);
				obj5._003C_003E4__this = this;
				obj5.cmd = cmd;
				obj5.state = state;
				obj5.isManko = isManko;
				obj5.isBoobs = isBoobs;
				obj5.isStrained = (byte)reaction != 0;
				obj2 = (_003CWorkFocusFlowCoroutine_003Ed__63)(object)obj5;
			}
			goto IL_0244;
			IL_0244:
			routine = obj2;
			goto IL_0251;
			IL_0251:
			Coroutine coroutine = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CWorkFocusFlowCoroutine_003Ed__63))]
		private IEnumerator WorkFocusFlowCoroutine(string commandId, CommandDefinition cmd, GameState state, bool isStrained)
		{
			_003CWorkFocusFlowCoroutine_003Ed__63 obj = new _003CWorkFocusFlowCoroutine_003Ed__63(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				bool isStrained2 = default;
				obj.isStrained = isStrained2;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CPoseChangeFlowCoroutine_003Ed__64))]
		private IEnumerator PoseChangeFlowCoroutine(string commandId, CommandDefinition cmd, GameState state, DanaPose targetPose, bool isStrained)
		{
			_003CPoseChangeFlowCoroutine_003Ed__64 obj = new _003CPoseChangeFlowCoroutine_003Ed__64(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				DanaPose targetPose2 = default;
				obj.targetPose = targetPose2;
				bool isStrained2 = default;
				obj.isStrained = isStrained2;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CUncoverFlowCoroutine_003Ed__65))]
		private IEnumerator UncoverFlowCoroutine(string commandId, CommandDefinition cmd, GameState state, bool isBoobs, bool isManko, bool isStrained)
		{
			_003CUncoverFlowCoroutine_003Ed__65 obj = new _003CUncoverFlowCoroutine_003Ed__65(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				bool isBoobs2 = default;
				obj.isBoobs = isBoobs2;
				bool isManko2 = default;
				obj.isManko = isManko2;
				bool isStrained2 = default;
				obj.isStrained = isStrained2;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CDeclineBlowjobFlowCoroutine_003Ed__66))]
		private IEnumerator DeclineBlowjobFlowCoroutine(string commandId, CommandDefinition cmd, GameState state, bool isStrained)
		{
			_003CDeclineBlowjobFlowCoroutine_003Ed__66 obj = new _003CDeclineBlowjobFlowCoroutine_003Ed__66(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				bool isStrained2 = default;
				obj.isStrained = isStrained2;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void ApplyOrderEffects(CommandDefinition cmd, GameState state, bool isStrained)
		{
			//IL_0156: Expected Obj, but got I4
			//IL_015f: Expected Obj, but got I4
			//IL_02a3: Unknown result type (might be due to invalid IL or missing references)
			//IL_02a8: Expected Obj, but got Unknown
			//IL_025b: Expected F4, but got I4
			int delta;
			if (!isStrained)
			{
				bool flag = (nint)cmd < 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [cmd @ rdx (Reception.Data.CommandDefinition)+30]");
				int num = (int)(-1);
				delta = 0;
				if (!flag)
				{
					delta = num;
				}
			}
			else
			{
				delta = 10;
			}
			state.ChangeArousal(delta);
			int amount;
			if (!isStrained)
			{
				bool flag2 = state.obedienceLevel <= 5;
				amount = 10;
				if (!flag2)
				{
					bool flag3 = state.obedienceLevel <= 10;
					amount = 7;
					if (!flag3)
					{
						amount = 3;
					}
				}
			}
			else
			{
				amount = 20;
			}
			state.AddExp(amount);
			if (SuspicionCalc.IsLewdCommand(cmd.id, state))
			{
				GuestGameState[] guests = state.guests;
				state.isLewdActThisTurn = true;
				object obj = 0;
				object obj2 = 0;
				while ((nint)obj < guests.Length)
				{
					GuestGameState guestGameState = guests[obj2];
					if (guests[obj2] != null && guestGameState.isOccupied)
					{
						float num2 = SuspicionCalc.CalculateOrderSuspicion(cmd.id);
						if (guestGameState.isOccupied)
						{
							num2 += guestGameState.suspicion;
							if (!(0f > num2))
							{
								if (num2 > 100f)
								{
									num2 = 100f;
								}
							}
							else
							{
								num2 = 0f;
							}
							guestGameState.suspicion = num2;
							state.suspicionRaisedThisTurn = true;
						}
					}
					obj2++;
					obj = obj2;
				}
			}
			state.lastCommandId = cmd.id;
			idleSecondsCounter = 0f;
		}

		private void LogCommand(CommandDefinition cmd)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69DA]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				GameState gameState = gameStateManager.State;
				if (gameStateManager.State != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69CB]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					string text;
					if (gameState.obedienceLevel <= 5 || gameState.obedienceLevel <= 10)
					{
						text = "low";
					}
					else
					{
						text = ((gameState.obedienceLevel <= 15 || gameState.obedienceLevel <= 20) ? "mid" : "high");
					}
					string baseKey = "dana.order.perform." + text;
					DanaSay(baseKey, 1);
				}
			}
			string key = "cmd.log." + cmd.id;
			string text2 = LangManager.T(key);
			bool flag = text2.StartsWith("[");
			bool flag2 = !flag;
			string text3 = text2;
			if (!flag2)
			{
				string text4 = LangManager.T(cmd.labelKey);
				text3 = text4;
			}
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text3, 1);
			}
		}

		private DanaPose ParseTargetPoseFromCommandId(string commandId)
		{
			//IL_03a5: Expected I4, but got Obj
			//IL_037a: Expected Obj, but got I4
			//IL_038d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0392: Expected I4, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69DB]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (commandId != null)
			{
				int num = commandId.LastIndexOf("_to_");
				if (num >= 0)
				{
					int startIndex = num + 4;
					string text = commandId.Substring(startIndex);
					if (text == null)
					{
						goto IL_0397;
					}
					bool flag = text.EndsWith("_voluntary");
					bool flag2 = !flag;
					string text2 = text;
					if (!flag2)
					{
						object obj = "_voluntary";
						if ("_voluntary" == null)
						{
							goto IL_0397;
						}
						int stringLength = text.Length;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v53 @ rax_v25+10]");
						int length = (int)((nint)stringLength - (nint)0);
						string text3 = text.Substring(0, length);
						text2 = text3;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
					object obj2 = default;
					if ((long)obj2 > 2279222777L)
					{
						if ((long)obj2 > 3289118412L)
						{
							if ((long)obj2 == 3322673650L)
							{
								if (text2 == "C")
								{
									return DanaPose.C;
								}
							}
							else if ((long)obj2 == 3339451269L && text2 == "B")
							{
								return DanaPose.B;
							}
						}
						else if ((long)obj2 == 2614480967L)
						{
							if (text2 == "A1")
							{
								return DanaPose.A1;
							}
						}
						else if ((long)obj2 == 3289118412L)
						{
							bool flag3 = text2 == "A";
						}
					}
					else if ((nint)obj2 == 199048284)
					{
						if (text2 == "B1")
						{
							return DanaPose.B1;
						}
					}
					else if ((nint)obj2 == 249381141)
					{
						if (text2 == "B2")
						{
							return DanaPose.B2;
						}
					}
					else if ((long)obj2 == 2279222777L)
					{
						bool flag4 = text2 == "C1";
						object obj3 = 0 - (flag4 ? 1 : 0);
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sbb eax,eax\"");
						return (DanaPose)(obj3 & 6);
					}
				}
				return DanaPose.A;
			}
			goto IL_0397;
			IL_0397:
			NullReferenceException ex = new NullReferenceException();
			return (DanaPose)ex;
		}

		private void ApplyDanaPose(DanaController dana, DanaPose targetPose)
		{
			bool flag = dana == null;
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 50 Invalid \"Jump target not found in method: 0x180439DBE\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69DE]");
			if ((nint)0 == (flag ? 1 : 0))
			{
				_ = 1;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 91 Invalid \"Jump target not found in method: 0x180439DA7\"");
		}

		public unsafe void ApplyDanaPoseChangeVisuals(DanaPose targetPose)
		{
			//IL_0111: Expected Obj, but got I4
			//IL_0365: Expected I4, but got VT
			//IL_0158: Expected Obj, but got I4
			//IL_00b5: Expected I4, but got Obj
			//IL_019f: Expected Obj, but got I4
			//IL_00c7: Expected Obj, but got I8
			//IL_00e1: Expected Obj, but got I8
			//IL_01e6: Expected Obj, but got I4
			//IL_0241: Expected Obj, but got I4
			//IL_0273: Expected Obj, but got I4
			//IL_027c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0281: Expected I4, but got Unknown
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			GameStateManager gameStateManager = GameStateManager.Instance;
			bool flag = (object)GameStateManager.Instance == null;
			GameState gameState = (GameState)(object)GameStateManager.Instance;
			if (!flag)
			{
				gameState = gameStateManager.State;
			}
			if (!(danaController != null) || gameState == null)
			{
				return;
			}
			bool flag2 = danaController == null;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69DE]");
				if ((nint)0 == (flag2 ? 1 : 0))
				{
					_ = 1;
					flag2 = (byte)(int)"Dana_B-2" != 0;
				}
				if (targetPose <= DanaPose.C1)
				{
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v179 @ rdx_v10+439C80+targetPose @ rdx (Reception.Data.DanaPose)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v189 @ rcx_v22 (should have been resolved before IL gen)");
				}
				danaController.SetPoseKeepAttachments("Dana_A");
			}
			object obj3 = gameState.obedienceLevel - 5;
			bool flag3 = obj3 == null;
			DanaPose pose;
			if (gameState.obedienceLevel > 5)
			{
				object obj4 = gameState.obedienceLevel - 10;
				flag3 = obj4 == null;
				if (gameState.obedienceLevel > 10)
				{
					object obj5 = gameState.obedienceLevel - 15;
					flag3 = obj5 == null;
					if (gameState.obedienceLevel > 15)
					{
						object obj6 = gameState.obedienceLevel - 20;
						flag3 = obj6 == null;
						if (gameState.obedienceLevel > 20)
						{
							bool flag4 = gameState.obedienceLevel < 25;
							object obj7 = gameState.obedienceLevel - 25;
							flag3 = obj7 == null;
							bool flag5 = !flag4;
							bool flag6 = !flag3;
							object obj8 = flag6 & flag5;
							pose = (DanaPose)(obj8 + 5);
						}
						else
						{
							pose = DanaPose.B2;
						}
					}
					else
					{
						pose = DanaPose.B1;
					}
				}
				else
				{
					pose = DanaPose.B;
				}
			}
			else
			{
				pose = DanaPose.A1;
			}
			object obj9 = default;
			(bool, bool, bool) tuple = OutfitCoverRules.DetermineCovering((OutfitState)(int)(&obj9), (int)gameState.currentOutfit, pose);
			GameState gameState2 = gameState;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rax_v12 (System.ValueTuple`3<System.Boolean, System.Boolean, System.Boolean>)+2]");
			gameState2.isCoveringManko = false;
			gameState.isCoveringBoobs = (byte)(int)tuple != 0;
			bool isCoveringAss = default;
			gameState.isCoveringAss = isCoveringAss;
			if (!flag3)
			{
				gameState.isWorkFocused = false;
			}
			ApplyOutfitToDana(gameState.currentOutfit);
			DanaArmSelector.ApplyArm(danaController, gameState);
		}

		private string DanaPoseToName(DanaPose pose)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69DE]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 44 Invalid \"Jump target not found in method: 0x18043C0B3\"");
			return "Dana_B-2";
		}

		public unsafe void ExecuteTouch(string commandId)
		{
			//IL_0082: Invalid comparison between VT and I4
			//IL_00cd: Expected Obj, but got I
			//IL_0233: Expected Obj, but got VT
			//IL_0959: Unknown result type (might be due to invalid IL or missing references)
			//IL_095e: Expected VT, but got Unknown
			//IL_0967: Expected Ref, but got VT
			//IL_097c: Expected Obj, but got I
			//IL_0b3a: Expected Obj, but got I
			//IL_0270: Expected Obj, but got VT
			//IL_0b69: Expected Obj, but got I
			//IL_06f6: Expected Obj, but got I
			//IL_043a: Unknown result type (might be due to invalid IL or missing references)
			//IL_043f: Expected VT, but got Unknown
			//IL_0448: Expected Ref, but got VT
			//IL_045a: Expected Obj, but got I4
			//IL_0a68: Expected Obj, but got I
			//IL_0a75: Unknown result type (might be due to invalid IL or missing references)
			//IL_0a7a: Expected VT, but got Unknown
			//IL_0a83: Expected Ref, but got VT
			//IL_0a95: Expected Obj, but got I4
			//IL_074a: Expected Obj, but got I
			//IL_0791: Expected Obj, but got I8
			//IL_07ab: Expected Obj, but got I8
			//IL_081d: Expected Obj, but got I
			//IL_08ca: Expected Obj, but got I
			string key2;
			IEnumerator routine;
			_003CVibeOffCoroutine_003Ed__93 obj12;
			if (commandId != "touch.sex_tempo_slow")
			{
				if (commandId != "touch.sex_tempo_normal")
				{
					if (commandId != "touch.sex_tempo_fast")
					{
						CommandDefinition commandDefinition = CommandRegistry.Get(commandId);
						if (commandDefinition == null || commandDefinition.touchCategory == (object)0)
						{
							return;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E250");
						object obj = default;
						if (obj == null)
						{
							return;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v11+20]");
						GameState gameState = (GameState)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v11+20]");
						if ((nint)0 == 0)
						{
							return;
						}
						string key;
						if (commandId == "touch.boobs_grab" && gameState.isCoveringBoobs)
						{
							key = "touch.blocked.boobcover";
						}
						else
						{
							if (!(commandId == "touch.sex") || !gameState.vibeAttached)
							{
								if (commandId != "touch.vibe_off")
								{
									if (commandId != "touch.finger_out")
									{
										if (commandId == "touch.pussy_caress_c")
										{
											(int, int) tuple = OutfitHelper.ToIndices(gameState.currentOutfit);
											object obj2 = tuple >> 32;
											if ((nint)obj2 != 1)
											{
												(int, int) tuple2 = OutfitHelper.ToIndices(gameState.currentOutfit);
												object obj3 = tuple2 >> 32;
												if (obj3 != null && (nint)obj3 != -1)
												{
													key2 = "touch.refuse.outfit_bot";
													goto IL_0a07;
												}
											}
										}
										if (gameState.currentMasturbation > MasturbationType.None)
										{
											if ((gameState.currentMasturbation == MasturbationType.Boob || gameState.currentMasturbation == MasturbationType.Nipple || gameState.currentMasturbation == MasturbationType.BoobPussy || gameState.currentMasturbation == MasturbationType.NipplePussy) && (!(commandId != "touch.boobs_grab") || !(commandId != "touch.boobs_caress") || !(commandId != "touch.nipple_play")))
											{
												key2 = "masturbation.refuse.touch_boob";
												goto IL_0a07;
											}
											if (gameState.currentMasturbation == MasturbationType.Pussy || gameState.currentMasturbation == MasturbationType.BoobPussy || gameState.currentMasturbation == MasturbationType.NipplePussy)
											{
												TouchCategory? touchCategory = (TouchCategory?)(object)(commandDefinition + 84);
												TouchCategory value = ((TouchCategory?*)touchCategory)->Value;
												object obj4 = value - 3;
												if ((nint)obj4 <= 1 || value == TouchCategory.Genital3)
												{
													key2 = "masturbation.refuse.touch_pussy";
													goto IL_0a07;
												}
											}
										}
										if (gameState.isAssShaking && commandId != "touch.spank")
										{
											key2 = "ass_shake.refuse.touch";
										}
										else
										{
											if (gameState.fingerInserted && commandId != "touch.finger_torment" && !(commandId == "touch.finger_out"))
											{
												return;
											}
											if (!gameState.isInSex || !(commandId != "touch.sex"))
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69E8]");
												if ((nint)0 == 0)
												{
													_ = 1;
												}
												string key3;
												if (commandId.StartsWith("touch.dildo_") && !gameState.hasDildo)
												{
													key3 = "item.no_dildo";
												}
												else
												{
													if (!commandId.StartsWith("touch.vibe_") || gameState.hasVibe)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v11+20]");
														if (!CheckAttachmentConflict(commandId, (GameState)0))
														{
															return;
														}
														if (gameState.isWorkFocused)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v11+20]");
															bool flag = SuspicionCalc.IsLewdCommand(commandId, (GameState)0);
															bool flag2 = !flag;
															GameState gameState2 = null;
															if (!flag2)
															{
																gameState.workRateHalved = true;
																gameState2 = null;
															}
														}
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v11+20]");
														ObedienceTier tier = ((GameState)0).GetTier();
														TouchCategory? touchCategory2 = (TouchCategory?)(object)(commandDefinition + 84);
														TouchCategory value2 = ((TouchCategory?*)touchCategory2)->Value;
														object obj5 = tier - 1;
														if ((nint)obj5 <= 5)
														{
															object obj6 = 6442450944L;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v160 @ rax_v81+440948+v1388 @ rcx_v54*4]");
															object obj7 = 0 + 6442450944L;
															Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v148 @ rdx_v66 (should have been resolved before IL gen)");
															_003CRefusedTouchCoroutine_003Ed__80 obj9;
															if (commandId != "touch.spank")
															{
																_003CRefusedTouchCoroutine_003Ed__80 obj8 = new _003CRefusedTouchCoroutine_003Ed__80(0);
																obj8._003C_003E4__this = this;
																obj8.commandId = commandId;
																obj8.cmd = commandDefinition;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v11+20]");
																obj8.state = (GameState)0;
																obj8.cat = value2;
																obj8.tier = (int)tier;
																obj9 = obj8;
															}
															else
															{
																_003CSpankCoroutine_003Ed__81 obj10 = new _003CSpankCoroutine_003Ed__81(0);
																obj10._003C_003E4__this = this;
																obj10.commandId = commandId;
																obj10.cmd = commandDefinition;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v11+20]");
																obj10.state = (GameState)0;
																obj10.cat = value2;
																obj10.tier = (int)tier;
																obj10.allowed = false;
																obj9 = (_003CRefusedTouchCoroutine_003Ed__80)(object)obj10;
															}
															routine = obj9;
															goto IL_0add;
														}
														bool flag3 = commandId == "touch.sex";
														_003CEnterSexCoroutine_003Ed__101 obj11 = new _003CEnterSexCoroutine_003Ed__101(0);
														((_003CVibeOffCoroutine_003Ed__93)(object)obj11)._003C_003E8__1 = (_003C_003Ec__DisplayClass93_0)(object)this;
														obj12 = (_003CVibeOffCoroutine_003Ed__93)(object)obj11;
														goto IL_0b25;
													}
													key3 = "item.no_vibe";
												}
												string text = LangManager.T(key3);
												if ((object)SystemLog.Instance != null)
												{
													SystemLog.Instance.Add(text);
												}
												return;
											}
											key2 = "sex.refuse.touch";
										}
										goto IL_0a07;
									}
									if (gameState.fingerInserted)
									{
										gameState.fingerInserted = false;
										TouchCategory? touchCategory3 = (TouchCategory?)(object)(commandDefinition + 84);
										TouchCategory value3 = ((TouchCategory?*)touchCategory3)->Value;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v11+20]");
										ObedienceTier tier2 = ((GameState)0).GetTier();
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v11+20]");
										TouchCategory cat = default;
										int tier3 = default;
										IEnumerator enumerator = AllowedTouchCoroutine(commandId, commandDefinition, (GameState)0, cat, tier3);
										routine = enumerator;
										goto IL_0add;
									}
									return;
								}
								_003CVibeOffCoroutine_003Ed__93 obj13 = new _003CVibeOffCoroutine_003Ed__93(0);
								obj13._003C_003E4__this = this;
								obj12 = obj13;
								goto IL_0b25;
							}
							key = "touch.blocked.vibe_sex";
						}
						string text2 = LangManager.T(key);
						SystemLog.Log(text2);
					}
					else
					{
						ChangeSexTempo(SexTempo.Fast);
					}
				}
				else
				{
					ChangeSexTempo(SexTempo.Normal);
				}
			}
			else
			{
				ChangeSexTempo(SexTempo.Slow);
			}
			return;
			IL_0add:
			Coroutine coroutine = StartCoroutine(routine);
			return;
			IL_0b25:
			_003CVibeOffCoroutine_003Ed__93 obj14 = obj12;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v11+20]");
			obj14.state = (GameState)0;
			routine = obj12;
			goto IL_0add;
			IL_0a07:
			string text3 = LangManager.T(key2);
			SystemLog.Log(text3);
		}

		private bool CheckAttachmentConflict(string commandId, GameState state)
		{
			//IL_01d5: Expected I4, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69E0]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string key;
			if (commandId == "touch.dildo_in")
			{
				if (state == null)
				{
					goto IL_01c7;
				}
				if (state.vibeAttached)
				{
					key = "conflict.remove_vibe_first";
					goto IL_0200;
				}
			}
			if (commandId == "touch.vibe_attach")
			{
				if (state == null)
				{
					goto IL_01c7;
				}
				if (state.dildoAttached)
				{
					key = "conflict.remove_dildo_first";
					goto IL_0200;
				}
			}
			if (!(commandId == "touch.sex"))
			{
				goto IL_01c1;
			}
			if (state != null)
			{
				string key2;
				if (!state.dildoAttached)
				{
					if (!state.vibeAttached)
					{
						goto IL_01c1;
					}
					key2 = "conflict.sex_remove_vibe";
				}
				else
				{
					key2 = "conflict.sex_remove_dildo";
				}
				string text = LangManager.T(key2);
				SystemLog.Log(text);
				return false;
			}
			goto IL_01c7;
			IL_0200:
			string text2 = LangManager.T(key);
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text2);
			}
			return false;
			IL_01c7:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_01c1:
			return true;
		}

		[IteratorStateMachine(typeof(_003CAllowedTouchCoroutine_003Ed__75))]
		private IEnumerator AllowedTouchCoroutine(string commandId, CommandDefinition cmd, GameState state, TouchCategory cat, int tier)
		{
			_003CAllowedTouchCoroutine_003Ed__75 obj = new _003CAllowedTouchCoroutine_003Ed__75(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.commandId = commandId;
				obj.cmd = cmd;
				obj.state = state;
				TouchCategory cat2 = default;
				obj.cat = cat2;
				int tier2 = default;
				obj.tier = tier2;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CWorkDisturbedDelayedTrigger_003Ed__76))]
		private IEnumerator WorkDisturbedDelayedTrigger()
		{
			//yield-return decompiler failed: Assigned non-constant to iterator.state field
			return new _003CWorkDisturbedDelayedTrigger_003Ed__76(0);
		}

		[IteratorStateMachine(typeof(_003CPlayerMasturbatingBehindDelayedTrigger_003Ed__77))]
		private IEnumerator PlayerMasturbatingBehindDelayedTrigger()
		{
			//yield-return decompiler failed: Assigned non-constant to iterator.state field
			return new _003CPlayerMasturbatingBehindDelayedTrigger_003Ed__77(0);
		}

		[IteratorStateMachine(typeof(_003CCheckTouchHead3Coroutine_003Ed__78))]
		private IEnumerator CheckTouchHead3Coroutine(string commandId, GameState state)
		{
			_003CCheckTouchHead3Coroutine_003Ed__78 obj = new _003CCheckTouchHead3Coroutine_003Ed__78(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.commandId = commandId;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private int GetBlushLevelFromOrgasm(float orgasm)
		{
			//IL_0076: Expected Obj, but got I4
			//IL_007f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0084: Expected I4, but got Unknown
			if (!(30f > orgasm))
			{
				if (!(60f > orgasm))
				{
					bool flag = 99f < orgasm;
					float num = 99f - orgasm;
					bool flag2 = num == 0f;
					object obj = flag | flag2;
					return obj + 2;
				}
				return 1;
			}
			return 0;
		}

		[IteratorStateMachine(typeof(_003CRefusedTouchCoroutine_003Ed__80))]
		private IEnumerator RefusedTouchCoroutine(string commandId, CommandDefinition cmd, GameState state, TouchCategory cat, int tier)
		{
			_003CRefusedTouchCoroutine_003Ed__80 obj = new _003CRefusedTouchCoroutine_003Ed__80(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.commandId = commandId;
				obj.cmd = cmd;
				obj.state = state;
				TouchCategory cat2 = default;
				obj.cat = cat2;
				int tier2 = default;
				obj.tier = tier2;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CSpankCoroutine_003Ed__81))]
		private IEnumerator SpankCoroutine(string commandId, CommandDefinition cmd, GameState state, TouchCategory cat, int tier, bool allowed)
		{
			_003CSpankCoroutine_003Ed__81 obj = new _003CSpankCoroutine_003Ed__81(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.commandId = commandId;
				obj.cmd = cmd;
				obj.state = state;
				TouchCategory cat2 = default;
				obj.cat = cat2;
				int tier2 = default;
				obj.tier = tier2;
				bool allowed2 = default;
				obj.allowed = allowed2;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void LogTouch(CommandDefinition cmd, bool allowed, string deltaSuffix = null)
		{
			//IL_0173: Expected Obj, but got I4
			//IL_00eb: Unknown result type (might be due to invalid IL or missing references)
			//IL_00f0: Expected I4, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69E7]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text = "cmd.log.";
			if (!allowed)
			{
				text = "reaction.refuse.";
			}
			string key = text + cmd.id;
			string text2 = LangManager.T(key);
			bool flag = text2.StartsWith("[");
			bool flag2 = !flag;
			string text3 = text2;
			if (!flag2)
			{
				string key2 = ((!allowed) ? "reaction.refuse.default" : cmd.labelKey);
				string text4 = LangManager.T(key2);
				text3 = text4;
			}
			if (!string.IsNullOrEmpty(deltaSuffix))
			{
				string text5 = text3 + deltaSuffix;
				text3 = text5;
			}
			object obj = (allowed ? 1 : 0) ^ 1;
			if ((object)SystemLog.Instance != null)
			{
				int priority = obj + 1;
				SystemLog.Instance.Add(text3, priority);
			}
		}

		private bool CheckItemAvailable(string commandId, GameState state)
		{
			//IL_015b: Expected I4, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69E8]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string key;
			if (commandId != null)
			{
				if (commandId.StartsWith("touch.dildo_"))
				{
					if (state == null)
					{
						goto IL_014d;
					}
					if (!state.hasDildo)
					{
						key = "item.no_dildo";
						goto IL_0178;
					}
				}
				if (commandId.StartsWith("touch.vibe_"))
				{
					if (state == null)
					{
						goto IL_014d;
					}
					if (!state.hasVibe)
					{
						key = "item.no_vibe";
						goto IL_0178;
					}
				}
				return true;
			}
			goto IL_014d;
			IL_0178:
			string text = LangManager.T(key);
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text);
			}
			return false;
			IL_014d:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		private void ApplyTouchEffects(CommandDefinition cmd, GameState state, TouchCategory cat, int tier, bool allowed)
		{
			//IL_02cc: Expected F4, but got I4
			//IL_0984: Unknown result type (might be due to invalid IL or missing references)
			//IL_0989: Expected Obj, but got Unknown
			//IL_0363: Expected Obj, but got I4
			//IL_036c: Expected Obj, but got I4
			//IL_03b9: Expected Obj, but got I4
			//IL_03c2: Expected Obj, but got I4
			//IL_0899: Unknown result type (might be due to invalid IL or missing references)
			//IL_089e: Expected I4, but got Unknown
			//IL_068c: Expected Obj, but got I4
			//IL_0695: Expected Obj, but got I4
			//IL_0616: Expected F4, but got I4
			//IL_0a03: Unknown result type (might be due to invalid IL or missing references)
			//IL_0a08: Expected Obj, but got Unknown
			//IL_07f6: Expected F4, but got I4
			int tier2 = default;
			TouchEffect touchEffect = TouchEffectTable.Get(tier2, cat);
			if (touchEffect == null)
			{
				return;
			}
			bool flag = cmd.id == "touch.spank";
			bool flag2 = !flag;
			TouchCategory touchCategory = cat;
			if (!flag2)
			{
				WeltsCalculator.OnSpank(state);
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				if (danaController != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69EA]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					if ((object)danaController != null)
					{
						DanaPoseState danaPoseState = danaController.State;
						if (danaController.State != null && danaPoseState.attachments != null)
						{
							danaPoseState.attachments.Set("Welts1", state.weltsLevel1);
							DanaPoseState danaPoseState2 = danaController.State;
							danaPoseState2.attachments.Set("Welts2", state.weltsLevel2);
							touchCategory = TouchCategory.Body1;
							goto IL_0169;
						}
					}
				}
				touchCategory = cat;
				goto IL_0169;
			}
			goto IL_01dd;
			IL_0514:
			float num = 1f;
			goto IL_0935;
			IL_01dd:
			if (IsPussyInteraction(cmd.id))
			{
				CheckPussyArousalLog(state);
			}
			object obj = default;
			int delta = ((obj == null) ? touchEffect.arousalRefuse : touchEffect.arousalSuccess);
			state.ChangeArousal(delta);
			if (obj != null)
			{
				state.AddExp(touchEffect.obedienceSuccess);
				if (touchEffect.orgasmSuccess > 0)
				{
					state.AddOrgasm(touchEffect.orgasmSuccess);
				}
			}
			else
			{
				state.AddExp(touchEffect.obedienceRefuse);
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69F1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (obj != null)
			{
				bool flag3 = cmd.id == "touch.dick_back";
				bool flag4 = (flag3 ? 1 : 0) < (false ? 1 : 0);
				object obj3;
				if (flag3)
				{
					object obj2 = 0;
					obj3 = 12;
				}
				else
				{
					bool flag5 = cmd.id == "touch.sex";
					flag4 = (flag5 ? 1 : 0) < (false ? 1 : 0);
					if (!flag5)
					{
						goto IL_0514;
					}
					object obj2 = 0;
					obj3 = 15;
				}
				int num2 = state.cumshotGauge + obj3;
				if (!flag4)
				{
					if (num2 > 100)
					{
						num2 = 100;
					}
				}
				else
				{
					num2 = 0;
				}
				state.cumshotGauge = num2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				object arg2 = default;
				object arg3 = default;
				string message = $"[Cumshot] +{arg} ({arg2}→{arg3})";
				Debug.Log(message);
				bool flag6 = cmd.id == "touch.sex";
				bool flag7 = !flag6;
				string key = "cumshot.gauge_up";
				if (!flag7)
				{
					key = "cumshot.sex";
				}
				string arg4 = LangManager.T(key);
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg5 = default;
				string text = $"{arg4} ({arg5}/100)";
				bool flag8 = (object)SystemLog.Instance == null;
				touchCategory = TouchCategory.Body1;
				if (!flag8)
				{
					SystemLog.Instance.Add(text);
					touchCategory = TouchCategory.Body1;
				}
				if (state.cumshotGauge < 100 && state.cumshotGauge >= 100)
				{
					string text2 = LangManager.T("cumshot.full");
					SystemLog.Log(text2);
					TriggerCumshotChoice(state);
				}
				goto IL_0514;
			}
			num = 0.5f;
			goto IL_0935;
			IL_0935:
			bool flag9;
			if (cmd.id == "touch.vibe_on")
			{
				flag9 = true;
			}
			else
			{
				bool flag10 = cmd.id == "touch.vibe_off";
				flag9 = flag10;
			}
			bool flag11 = cmd.id == "touch.ass_caress";
			object obj4 = obj & flag11;
			if (obj4 != null && state.HasGuestAtCounter())
			{
				state.AddExp(8);
				state.ChangeArousal(10);
				float num3 = state.orgasm + 5f;
				if (!(0f > num3))
				{
					if (num3 > 100f)
					{
						num3 = 100f;
					}
				}
				else
				{
					num3 = 0f;
				}
				state.orgasm = num3;
			}
			if (!flag9 && !flag11)
			{
				state.isLewdActThisTurn = true;
			}
			if (obj != null && cmd.id == "touch.boobs_caress")
			{
				state.boobsCaressAcceptedThisTurn = true;
			}
			GuestGameState[] guests = state.guests;
			object obj5 = 0;
			for (object obj6 = 0; (nint)obj6 < guests.Length; obj5++, obj6 = obj5)
			{
				GuestGameState guestGameState = guests[obj5];
				if (!guestGameState.isOccupied || flag9)
				{
					continue;
				}
				float num3;
				if (!flag11)
				{
					float num4 = SuspicionCalc.CalculateTouchSuspicion(cat, guestGameState, state);
					num3 = num4 * num;
					bool flag12 = guestGameState.isOccupied == flag11;
					touchCategory = TouchCategory.Body1;
					if (flag12)
					{
						continue;
					}
					num3 += guestGameState.suspicion;
					touchCategory = TouchCategory.Body1;
				}
				else
				{
					if (guestGameState.route1Status != GuestRoute1Status.AtCounter || !guestGameState.isOccupied)
					{
						continue;
					}
					num3 = guestGameState.suspicion + 2f;
				}
				if (!(0f > num3))
				{
					if (num3 > 100f)
					{
						num3 = 100f;
					}
				}
				else
				{
					num3 = 0f;
				}
				guestGameState.suspicion = num3;
				state.suspicionRaisedThisTurn = true;
			}
			state.lastCommandId = cmd.id;
			idleSecondsCounter = 0f;
			CheckAndTriggerOrgasm();
			return;
			IL_0169:
			if (state.isAssShaking && (state.weltsLevel1 || state.weltsLevel2))
			{
				StopOngoingCommand();
			}
			goto IL_01dd;
		}

		private void ApplyWeltsVisuals(GameState state, DanaController dana)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69EA]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if ((object)dana != null)
			{
				DanaPoseState danaPoseState = dana.State;
				if (dana.State != null && danaPoseState.attachments != null)
				{
					danaPoseState.attachments.Set("Welts1", state.weltsLevel1);
					DanaPoseState danaPoseState2 = dana.State;
					danaPoseState2.attachments.Set("Welts2", state.weltsLevel2);
				}
			}
		}

		public void ApplyVibeTurnEffect(float secondsConsumed)
		{
			//IL_0463: Expected I, but got Obj
			//IL_0101: Expected F4, but got I4
			//IL_03f8: Expected F4, but got I4
			//IL_0400: Expected Obj, but got I
			nint num = (nint)typeof(GameStateManager);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v51 @ rax_v3 (Il2CppClass<Reception.Controllers.GameStateManager>)+B8]");
			nint num2 = 0;
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null || !gameState.vibeOn || !gameState.vibeAttached)
			{
				return;
			}
			float num3 = secondsConsumed / 10f;
			float num4 = num3 * 4f;
			float num5 = num4 + gameState.orgasm;
			if (!(0f > num5))
			{
				if (num5 > 100f)
				{
					num5 = 100f;
				}
			}
			else
			{
				num5 = 0f;
			}
			gameState.orgasm = num5;
			float num6 = num3 + vibeArousalCarry;
			vibeArousalCarry = num6;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180405B20");
			int num7 = default;
			bool flag = num7 <= 0;
			float num8 = 0f;
			GameState gameState2 = (GameState)num2;
			if (!flag)
			{
				num8 = vibeArousalCarry - (float)num7;
				vibeArousalCarry = num8;
				gameStateManager.State.ChangeArousal(num7);
				gameState2 = gameStateManager.State;
			}
			float num9 = num3 * 3f;
			float num10 = num9 + vibeExpCarry;
			vibeExpCarry = num10;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180405B20");
			int num11 = default;
			if (num11 > 0)
			{
				float num12 = vibeExpCarry - (float)num11;
				vibeExpCarry = num12;
				gameStateManager.State.AddExp(num11);
			}
			if (gameState.isOrgasming || gameState.isAfterOrgasm)
			{
				return;
			}
			if (!gameState.vibeMeltdown)
			{
				if (!vibeMeltdownGrace)
				{
					float value = UnityEngine.Random.value;
					if (0.3f > value)
					{
						gameState.vibeMeltdown = true;
						gameState.isWorkFocused = false;
						UnityEngine.Object.FindFirstObjectByType<DanaController>()?.ApplyResolvedExpression();
						string text = LangManager.T("vibe.meltdown");
						SystemLog.Log(text, 3);
						return;
					}
				}
				else
				{
					vibeMeltdownGrace = false;
				}
				float num13 = gameState.totalTimeSeconds - gameState.timeLeftSeconds;
				float num14 = num13 - lastVibeSayGameTime;
				if (!(num14 < 25f))
				{
					lastVibeSayGameTime = num13;
					string text2 = DanaArOrg(gameStateManager.State);
					string baseKey = "dana.ongoing.vibe." + text2;
					DanaSay(baseKey, 2);
				}
				string text3 = LangManager.T("vibe.on.loop");
				SystemLog.Log(text3);
			}
			if (!(gameState.orgasm < 100f))
			{
				CheckAndTriggerOrgasm();
			}
		}

		private void StartVibeOn(GameState state)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69EC]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (!state.vibeOn)
			{
				state.vibeOn = true;
				string text = LangManager.T("vibe.on");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text, 1);
				}
			}
		}

		public void StopVibeOn(GameState state, bool logOff)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69ED]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (!state.vibeOn)
			{
				return;
			}
			state.vibeOn = false;
			if (logOff)
			{
				string text = LangManager.T("vibe.off");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text, 1);
				}
			}
		}

		[IteratorStateMachine(typeof(_003CVibeOffCoroutine_003Ed__93))]
		private IEnumerator VibeOffCoroutine(GameState state)
		{
			_003CVibeOffCoroutine_003Ed__93 obj = new _003CVibeOffCoroutine_003Ed__93(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void UpdateAttachedState(string commandId, GameState state)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69EF]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text;
			bool active;
			switch (commandId)
			{
			default:
				return;
			case "touch.dildo_in":
			{
				state.dildoAttached = true;
				bool flag2 = state.currentDanaPose != DanaPose.B2;
				text = "Dildo";
				if (!flag2)
				{
					text = "Dildo0";
				}
				goto IL_007d;
			}
			case "touch.dildo_out":
			{
				state.dildoAttached = false;
				bool flag3 = state.currentDanaPose != DanaPose.B2;
				text = "Dildo";
				if (!flag3)
				{
					text = "Dildo0";
				}
				goto IL_02d0;
			}
			case "touch.vibe_attach":
			{
				state.vibeAttached = true;
				bool flag4 = state.currentDanaPose != DanaPose.B2;
				text = "Vibe";
				if (!flag4)
				{
					text = "Vibe0";
				}
				goto IL_007d;
			}
			case "touch.vibe_on":
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69EC]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				if (!state.vibeOn)
				{
					state.vibeOn = true;
					string text2 = LangManager.T("vibe.on");
					if ((object)SystemLog.Instance != null)
					{
						SystemLog.Instance.Add(text2, 1);
					}
				}
				return;
			case "touch.vibe_remove":
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69ED]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					if (state.vibeOn)
					{
						state.vibeOn = false;
					}
					state.vibeAttached = false;
					bool flag = state.currentDanaPose != DanaPose.B2;
					text = "Vibe";
					if (!flag)
					{
						text = "Vibe0";
					}
					goto IL_02d0;
				}
				IL_02d0:
				active = false;
				break;
				IL_007d:
				active = true;
				break;
			}
			SetDanaAttachmentVisual(text, active);
		}

		private void SetDanaAttachmentVisual(string name, bool active)
		{
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (danaController != null)
			{
				danaController.ToggleAttachment(name, active);
			}
		}

		private int GetCumshotDelta(string commandId, bool allowed)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69F1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (allowed)
			{
				if (commandId == "touch.dick_back")
				{
					return 12;
				}
				if (commandId == "touch.sex")
				{
					return 15;
				}
			}
			return 0;
		}

		public void StopOngoingCommand()
		{
			if (OngoingCommandRunner.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
				object obj = default;
				if (obj != null)
				{
					OngoingCommandRunner.Instance.Stop();
					_003CStopOngoingFlowCoroutine_003Ed__98 obj2 = new _003CStopOngoingFlowCoroutine_003Ed__98(0);
					obj2._003C_003E4__this = this;
					Coroutine coroutine = StartCoroutine(obj2);
				}
			}
		}

		[IteratorStateMachine(typeof(_003CStopOngoingFlowCoroutine_003Ed__98))]
		private IEnumerator StopOngoingFlowCoroutine(string commandId)
		{
			_003CStopOngoingFlowCoroutine_003Ed__98 obj = new _003CStopOngoingFlowCoroutine_003Ed__98(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CEnterSexCoroutine_003Ed__101))]
		private IEnumerator EnterSexCoroutine(CommandDefinition cmd, GameState state)
		{
			_003CEnterSexCoroutine_003Ed__101 obj = new _003CEnterSexCoroutine_003Ed__101(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CEnterSexVisualCoroutine_003Ed__102))]
		private IEnumerator EnterSexVisualCoroutine(GameState state)
		{
			_003CEnterSexVisualCoroutine_003Ed__102 obj = new _003CEnterSexVisualCoroutine_003Ed__102(0);
			if (obj != null)
			{
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void OnSexTick()
		{
			//IL_0097: Expected Obj, but got I4
			//IL_070d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0712: Expected Obj, but got Unknown
			//IL_07c5: Expected I4, but got Obj
			//IL_0106: Expected Obj, but got I4
			//IL_01c5: Expected Obj, but got I4
			//IL_0732: Unknown result type (might be due to invalid IL or missing references)
			//IL_0737: Expected Obj, but got Unknown
			//IL_0744: Unknown result type (might be due to invalid IL or missing references)
			//IL_0749: Expected I4, but got Unknown
			//IL_0756: Unknown result type (might be due to invalid IL or missing references)
			//IL_075b: Expected I4, but got Unknown
			//IL_011d: Expected Obj, but got I4
			//IL_0802: Expected Obj, but got I4
			//IL_0228: Expected Obj, but got I4
			//IL_0151: Expected Obj, but got I4
			//IL_0826: Unknown result type (might be due to invalid IL or missing references)
			//IL_082b: Expected Obj, but got Unknown
			//IL_084f: Expected Obj, but got I4
			//IL_036a: Expected F4, but got I4
			//IL_0985: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69F6]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			bool flag = gameState.currentSexTempo == SexTempo.Slow;
			if (flag)
			{
				goto IL_00e1;
			}
			object obj = gameState.currentSexTempo - 1;
			float num;
			if (!flag)
			{
				if ((nint)obj != 1)
				{
					goto IL_00e1;
				}
				num = 2.5f;
			}
			else
			{
				num = 2f;
			}
			goto IL_0669;
			IL_0669:
			CheckPussyArousalLog(gameStateManager.State);
			gameStateManager.State.ChangeArousal(5);
			bool flag2 = (gameState.levelUpThisSession ? 1 : 0) < (false ? 1 : 0);
			if (!gameState.levelUpThisSession)
			{
				bool isDemo = DataManager.IsDemo;
				object obj2 = 20;
				if (!isDemo)
				{
					obj2 = 30;
				}
				object obj3 = gameState.obedienceLevel - obj2;
				int num2 = gameState.obedienceLevel ^ obj2;
				int num3 = gameState.obedienceLevel ^ obj3;
				int num4 = num2 & num3;
				bool flag3 = num4 < 0;
				flag2 = gameState.obedienceLevel < (nint)obj2;
				if (flag2 != flag3)
				{
					int num5 = gameState.obedienceExp + 5;
					if (!flag2)
					{
						object obj4 = num5 - 100;
						flag2 = (nint)obj4 < 0;
						if (num5 > 100)
						{
							num5 = 100;
						}
					}
					else
					{
						num5 = 0;
					}
					gameState.obedienceExp = num5;
				}
			}
			float baseAmount = num * 6f;
			gameStateManager.State.AddOrgasm(baseAmount);
			float num6 = num * 9f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			object obj5 = default;
			string text = (string)(gameState.cumshotGauge + obj5);
			if (!flag2)
			{
				if ((nint)text > 100)
				{
					text = (string)100;
				}
			}
			else
			{
				text = null;
			}
			gameState.cumshotGauge = (int)text;
			if ((nint)obj5 > 0)
			{
				string arg = LangManager.T("cumshot.sex");
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg2 = default;
				string text2 = $"{arg} ({arg2}/100)";
				bool flag4 = (object)SystemLog.Instance == null;
				object obj6 = 0;
				int cumshotGauge = gameState.cumshotGauge;
				if (!flag4)
				{
					SystemLog.Instance.Add(text2);
					obj6 = 0;
					cumshotGauge = gameState.cumshotGauge;
				}
			}
			GuestGameState[] guests = gameState.guests;
			string text3 = null;
			string text4 = null;
			int baseAmount2 = default;
			while ((nint)text4 < guests.Length)
			{
				GuestGameState guestGameState = guests[(object)text3];
				if (guestGameState.isOccupied)
				{
					int num7 = UnityEngine.Random.Range(5, 11);
					float num8 = (float)num7 * num;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
					num6 = SuspicionCalc.CalculateMasturbationSuspicion(baseAmount2, guestGameState, gameStateManager.State);
					if (guestGameState.isOccupied)
					{
						num6 += guestGameState.suspicion;
						if (!(0f > num6))
						{
							if (num6 > 100f)
							{
								num6 = 100f;
							}
						}
						else
						{
							num6 = 0f;
						}
						guestGameState.suspicion = num6;
						gameState.suspicionRaisedThisTurn = true;
					}
					gameState.isLewdActThisTurn = true;
					object obj6 = 0;
				}
				text3++;
				text4 = text3;
			}
			if ((object)TurnManager.Instance != null)
			{
				TurnManager.Instance.EndTurn(10f);
				baseAmount = 10f;
			}
			float num9 = gameState.totalTimeSeconds - gameState.timeLeftSeconds;
			if (!sexSaidThisCycle)
			{
				float num10 = num9 - lastSexLogGameTime;
				if (!(num10 < 20f))
				{
					sexSaidThisCycle = true;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69CC]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					string text5;
					if (gameState.arousal < 33)
					{
						text5 = "low";
					}
					else
					{
						bool flag5 = gameState.arousal >= 75;
						text5 = "high";
						if (!flag5)
						{
							text5 = "mid";
						}
					}
					bool flag6 = !(30f < gameState.orgasm);
					string text6 = "low";
					if (!flag6)
					{
						bool flag7 = 55f < gameState.orgasm;
						text6 = "high";
						if (!flag7)
						{
							text6 = "mid";
						}
					}
					string text7 = text5 + "_" + text6;
					string baseKey = "dana.ongoing.sex." + text7;
					DanaSay(baseKey, 2);
					object obj6 = 0;
				}
			}
			float num11 = num9 - lastSexLogGameTime;
			if (!(num11 < 25f))
			{
				lastSexLogGameTime = num9;
				sexSaidThisCycle = false;
				string key;
				if (UnityEngine.Random.Range(0, 3) == 0)
				{
					key = "ongoing.tick.sex";
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg3 = default;
					key = $"ongoing.tick.sex.alt{arg3}";
				}
				string text8 = LangManager.T(key);
				bool flag8 = text8.StartsWith("[");
				bool flag9 = !flag8;
				string text9 = text8;
				if (!flag9)
				{
					string text10 = LangManager.T("ongoing.tick.sex");
					text9 = text10;
				}
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text9);
				}
			}
			if (gameState.cumshotGauge < 100 && gameState.cumshotGauge >= 100)
			{
				_003CCumshotStartCoroutine_003Ed__104 obj7 = new _003CCumshotStartCoroutine_003Ed__104(0);
				obj7._003C_003E4__this = this;
				obj7.state = gameStateManager.State;
				Coroutine coroutine = StartCoroutine(obj7);
			}
			CheckAndTriggerOrgasm();
			return;
			IL_00e1:
			num = 1f;
			goto IL_0669;
		}

		[IteratorStateMachine(typeof(_003CCumshotStartCoroutine_003Ed__104))]
		private IEnumerator CumshotStartCoroutine(GameState state)
		{
			_003CCumshotStartCoroutine_003Ed__104 obj = new _003CCumshotStartCoroutine_003Ed__104(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CAfterCumshotCoroutine_003Ed__105))]
		private IEnumerator AfterCumshotCoroutine(GameState state, string bodyPart)
		{
			_003CAfterCumshotCoroutine_003Ed__105 obj = new _003CAfterCumshotCoroutine_003Ed__105(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.state = state;
				obj.bodyPart = bodyPart;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void OnCumshotContinueChoice(int selected, GameState state)
		{
			_003CStopSexAfterCumshotCoroutine_003Ed__108 obj2;
			if (selected != 0)
			{
				_003CStopSexAfterCumshotCoroutine_003Ed__108 obj = new _003CStopSexAfterCumshotCoroutine_003Ed__108(0);
				obj2 = obj;
			}
			else
			{
				_003CResumeSexCoroutine_003Ed__107 obj3 = new _003CResumeSexCoroutine_003Ed__107(0);
				obj2 = (_003CStopSexAfterCumshotCoroutine_003Ed__108)(object)obj3;
			}
			obj2._003C_003E4__this = this;
			obj2.state = state;
			Coroutine coroutine = StartCoroutine(obj2);
		}

		[IteratorStateMachine(typeof(_003CResumeSexCoroutine_003Ed__107))]
		private IEnumerator ResumeSexCoroutine(GameState state)
		{
			_003CResumeSexCoroutine_003Ed__107 obj = new _003CResumeSexCoroutine_003Ed__107(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CStopSexAfterCumshotCoroutine_003Ed__108))]
		private IEnumerator StopSexAfterCumshotCoroutine(GameState state)
		{
			_003CStopSexAfterCumshotCoroutine_003Ed__108 obj = new _003CStopSexAfterCumshotCoroutine_003Ed__108(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private float GetTempoMultiplier(SexTempo tempo)
		{
			//IL_002b: Expected Obj, but got I4
			bool flag = tempo == SexTempo.Slow;
			if (!flag)
			{
				object obj = tempo - 1;
				if (flag)
				{
					return 2f;
				}
				if ((nint)obj == 1)
				{
					return 2.5f;
				}
			}
			return 1f;
		}

		private MasturbationType ResolveStopMasturbation(MasturbationType current, string stoppedId)
		{
			//IL_00df: Expected Obj, but got I4
			//IL_00f2: Unknown result type (might be due to invalid IL or missing references)
			//IL_00f7: Expected I4, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69FB]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (current == MasturbationType.BoobPussy)
			{
				if (!(stoppedId != "order.boob_masturbation"))
				{
					goto IL_00fc;
				}
				if (stoppedId == "order.pussy_masturbation")
				{
					return MasturbationType.Boob;
				}
			}
			else if (current == MasturbationType.NipplePussy)
			{
				if (!(stoppedId != "order.nipple_masturbation"))
				{
					goto IL_00fc;
				}
				bool flag = stoppedId == "order.pussy_masturbation";
				object obj = 0 - (flag ? 1 : 0);
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sbb eax,eax\"");
				return (MasturbationType)(obj & 3);
			}
			return MasturbationType.None;
			IL_00fc:
			return MasturbationType.Pussy;
		}

		public void ExecuteOrder_Masturbation(string commandId)
		{
			//IL_0196: Expected Obj, but got I4
			//IL_0277: Invalid comparison between Obj and VT
			//IL_0188: Expected Obj, but got I4
			//IL_017a: Expected Obj, but got I4
			//IL_016c: Expected Obj, but got I4
			//IL_011e: Expected Obj, but got I4
			//IL_0150: Expected Obj, but got I4
			//IL_0159: Unknown result type (might be due to invalid IL or missing references)
			//IL_015e: Expected Obj, but got Unknown
			CommandDefinition commandDefinition = CommandRegistry.Get(commandId);
			if (commandDefinition == null)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			object obj3;
			if (gameState.obedienceLevel > 5)
			{
				if (gameState.obedienceLevel > 10)
				{
					if (gameState.obedienceLevel > 15)
					{
						if (gameState.obedienceLevel > 20)
						{
							bool flag = gameState.obedienceLevel < 25;
							object obj = gameState.obedienceLevel - 25;
							bool flag2 = obj == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj2 = flag4 & flag3;
							obj3 = obj2 + 5;
						}
						else
						{
							obj3 = 4;
						}
					}
					else
					{
						obj3 = 3;
					}
				}
				else
				{
					obj3 = 2;
				}
			}
			else
			{
				obj3 = 1;
			}
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) > System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref commandDefinition.reaction))
			{
				object obj4 = obj3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v48 @ rax_v3 (Reception.Data.CommandDefinition)+30]");
				if ((nint)obj4 < 0)
				{
					object obj5 = obj3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v48 @ rax_v3 (Reception.Data.CommandDefinition)+2C]");
					if ((nint)obj5 <= 0)
					{
						ShowMasturbationStrainChoice(commandDefinition, commandId);
						return;
					}
				}
				StartMasturbationFlow(commandId, commandDefinition, isStrained: false);
			}
			else
			{
				_003CRefusedMasturbationCoroutine_003Ed__112 obj6 = new _003CRefusedMasturbationCoroutine_003Ed__112(0);
				obj6._003C_003E4__this = this;
				obj6.cmd = commandDefinition;
				Coroutine coroutine = StartCoroutine(obj6);
			}
		}

		[IteratorStateMachine(typeof(_003CRefusedMasturbationCoroutine_003Ed__112))]
		private IEnumerator RefusedMasturbationCoroutine(CommandDefinition cmd)
		{
			_003CRefusedMasturbationCoroutine_003Ed__112 obj = new _003CRefusedMasturbationCoroutine_003Ed__112(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void ShowMasturbationStrainChoice(CommandDefinition cmd, string commandId)
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				gameStateManager = (GameStateManager)(object)gameStateManager.State;
			}
			GameState state = (GameState)(object)gameStateManager;
			if (state == null)
			{
				return;
			}
			if (!(ChoiceUI.Instance != null))
			{
				StartMasturbationFlow(commandId, cmd, isStrained: true);
				return;
			}
			Action<int> onSelectedCallback = (int selected) =>
			{
				GameState state2 = default;
				OnStrainMasturbationChoice(selected, commandId, cmd, state2);
			};
			string[] labelKeys = new string[2] { "choice.strain.push", "choice.strain.give_up" };
			ChoiceUI.Instance.ShowChoice("choice.strain.title", labelKeys, onSelectedCallback);
		}

		private unsafe void OnStrainMasturbationChoice(int selected, string commandId, CommandDefinition cmd, GameState state)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_011e: Expected Obj, but got I
			//IL_0269: Expected VT, but got Ref
			//IL_008b: Expected VT, but got Ref
			//IL_01de: Expected Obj, but got I4
			//IL_0210: Expected Obj, but got I4
			//IL_0219: Unknown result type (might be due to invalid IL or missing references)
			//IL_021e: Expected I4, but got Unknown
			object obj2 = default;
			object obj = (object)(&obj2);
			if (selected != 0)
			{
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				if ((object)danaController != null)
				{
					_ = 0;
					_ = 0;
					_ = 0;
					_ = 0;
					_ = 0;
					ExpressionTokens tokens = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-29]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-19]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-9]");
					_ = 0;
					danaController.SetTemporaryExpression(tokens, 2.5f);
				}
				string text = LangManager.T("reaction.give_up");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
				if ((object)TurnManager.Instance != null)
				{
					TurnManager.Instance.EndTurn(2.5f);
				}
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1+77]");
			GameState gameState = (GameState)0;
			int currentTier;
			if (gameState.obedienceLevel > 5)
			{
				if (gameState.obedienceLevel > 10)
				{
					if (gameState.obedienceLevel > 15)
					{
						if (gameState.obedienceLevel > 20)
						{
							bool flag = gameState.obedienceLevel < 25;
							object obj3 = gameState.obedienceLevel - 25;
							bool flag2 = obj3 == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj4 = flag4 & flag3;
							currentTier = obj4 + 5;
						}
						else
						{
							currentTier = 4;
						}
					}
					else
					{
						currentTier = 3;
					}
				}
				else
				{
					currentTier = 2;
				}
			}
			else
			{
				currentTier = 1;
			}
			ReactionThreshold threshold = (ReactionThreshold)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
			_ = cmd.reaction;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [cmd @ r9 (Reception.Data.CommandDefinition)+30]");
			_ = 0;
			if (!StrainResolver.TryStrain(threshold, currentTier))
			{
				_003CStrainFailedMasturbationCoroutine_003Ed__115 obj5 = new _003CStrainFailedMasturbationCoroutine_003Ed__115(0);
				obj5._003C_003E4__this = this;
				obj5.commandId = commandId;
				obj5.cmd = cmd;
				obj5.state = gameState;
				Coroutine coroutine = StartCoroutine(obj5);
			}
			else
			{
				StartMasturbationFlow(commandId, cmd, isStrained: true);
			}
		}

		[IteratorStateMachine(typeof(_003CStrainFailedMasturbationCoroutine_003Ed__115))]
		private IEnumerator StrainFailedMasturbationCoroutine(string commandId, CommandDefinition cmd, GameState state)
		{
			_003CStrainFailedMasturbationCoroutine_003Ed__115 obj = new _003CStrainFailedMasturbationCoroutine_003Ed__115(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.commandId = commandId;
				obj.cmd = cmd;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void StartMasturbationFlow(string commandId, CommandDefinition cmd, bool isStrained)
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			gameState.masturbationWasStrained = isStrained;
			bool forceShameful = default;
			TriggerOrderExpression(cmd, gameStateManager.State, isStrained ? Reaction.Strained : Reaction.Performed, forceShameful);
			if ((object)PlayerActionSequencer.Instance != null)
			{
				Action onApplyEffect = () =>
				{
					IEnumerator routine = EnterMasturbationCoroutine(commandId, cmd);
					Coroutine coroutine = StartCoroutine(routine);
				};
				PlayerActionSequencer.Instance.PlayOrderSequence(gameState.currentDanaPose, gameState.currentDanaPose, onApplyEffect);
			}
		}

		[IteratorStateMachine(typeof(_003CEnterMasturbationCoroutine_003Ed__117))]
		private IEnumerator EnterMasturbationCoroutine(string commandId, CommandDefinition cmd)
		{
			_003CEnterMasturbationCoroutine_003Ed__117 obj = new _003CEnterMasturbationCoroutine_003Ed__117(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.commandId = commandId;
				obj.cmd = cmd;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private MasturbationType GetMasturbationType(string commandId, GameState state)
		{
			//IL_017f: Expected I4, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A03]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null)
			{
				switch (commandId)
				{
				case "order.boob_masturbation":
					if (state.currentMasturbation != MasturbationType.Pussy)
					{
						return MasturbationType.Boob;
					}
					goto IL_0101;
				case "order.pussy_masturbation":
					if (state.currentMasturbation != MasturbationType.Boob)
					{
						if (state.currentMasturbation != MasturbationType.Nipple)
						{
							return MasturbationType.Pussy;
						}
						return MasturbationType.NipplePussy;
					}
					goto IL_0101;
				case "order.nipple_masturbation":
				{
					bool flag = state.currentMasturbation == MasturbationType.Pussy;
					MasturbationType result = MasturbationType.NipplePussy;
					if (!flag)
					{
						result = MasturbationType.Nipple;
					}
					return result;
				}
				default:
					{
						return MasturbationType.None;
					}
					IL_0101:
					return MasturbationType.BoobPussy;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (MasturbationType)ex;
		}

		private void ClearCoverForMasturbation(string commandId, GameState state)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A04]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (!(commandId != "order.boob_masturbation") || commandId == "order.nipple_masturbation")
			{
				state.isCoveringBoobs = false;
			}
			if (commandId == "order.pussy_masturbation")
			{
				if (state.currentDanaPose != DanaPose.C)
				{
					state.isCoveringAss = false;
				}
				else
				{
					state.isCoveringManko = false;
				}
			}
		}

		public void StopMasturbationPart(string stopCommandId)
		{
			//IL_03d3: Expected Obj, but got I4
			//IL_02b8: Unknown result type (might be due to invalid IL or missing references)
			//IL_02bd: Expected Obj, but got Unknown
			GameStateManager gameStateManager = GameStateManager.Instance;
			GameState gameState = (((object)GameStateManager.Instance == null) ? null : gameStateManager.State);
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (gameState == null)
			{
				return;
			}
			string text;
			MasturbationType masturbationType;
			switch (stopCommandId)
			{
			case "ongoing.stop_boob":
				if (gameState.currentMasturbation != MasturbationType.BoobPussy)
				{
					goto default;
				}
				text = "ongoing.stopped.boob";
				goto IL_03a0;
			case "ongoing.stop_pussy":
				if (gameState.currentMasturbation != MasturbationType.BoobPussy)
				{
					if (gameState.currentMasturbation == MasturbationType.NipplePussy)
					{
						masturbationType = MasturbationType.Nipple;
						text = "ongoing.stopped.pussy";
						break;
					}
					goto default;
				}
				masturbationType = MasturbationType.Boob;
				text = "ongoing.stopped.pussy";
				break;
			case "ongoing.stop_nipple":
				if (gameState.currentMasturbation != MasturbationType.NipplePussy)
				{
					goto default;
				}
				text = "ongoing.stopped.nipple";
				goto IL_03a0;
			default:
				{
					StopOngoingCommand();
					return;
				}
				IL_03a0:
				masturbationType = MasturbationType.Pussy;
				break;
			}
			gameState.currentMasturbation = masturbationType;
			if (danaController != null)
			{
				DanaArmSelector.ApplyArm(danaController, gameState);
			}
			if (text != null)
			{
				string text2 = LangManager.T(text);
				SystemLog.Log(text2, 1);
			}
			if (!(OngoingCommandRunner.Instance != null))
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
			object obj = default;
			if (obj == null)
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A06]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj2 = masturbationType - 1;
			bool flag = masturbationType == MasturbationType.Boob;
			string text3;
			if (!flag)
			{
				object obj3 = obj2 - 1;
				if (!flag)
				{
					bool flag2 = (nint)obj3 != 1;
					text3 = null;
					if (!flag2)
					{
						text3 = "order.nipple_masturbation";
					}
				}
				else
				{
					text3 = "order.pussy_masturbation";
				}
			}
			else
			{
				text3 = "order.boob_masturbation";
			}
			string newId = text3;
			if (newId != null)
			{
				OngoingCommandRunner.Instance.Stop();
				Action onTick = () =>
				{
					OnMasturbationTick(newId);
				};
				OngoingCommandRunner.Instance.StartOngoing(newId, onTick);
			}
		}

		private string GetMasturbationCommandId(MasturbationType type)
		{
			//IL_008e: Expected Obj, but got I4
			//IL_003c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0041: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A06]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj = type - 1;
			bool flag = type == MasturbationType.Boob;
			if (!flag)
			{
				object obj2 = obj - 1;
				if (!flag)
				{
					if ((nint)obj2 != 1)
					{
						return null;
					}
					return "order.nipple_masturbation";
				}
				return "order.pussy_masturbation";
			}
			return "order.boob_masturbation";
		}

		private void OnMasturbationTick(string commandId)
		{
			//IL_0083: Expected Obj, but got I4
			//IL_00a0: Expected Obj, but got I4
			//IL_00a9: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ae: Expected Obj, but got Unknown
			//IL_04a4: Expected Obj, but got I4
			//IL_04ad: Unknown result type (might be due to invalid IL or missing references)
			//IL_04b2: Expected I4, but got Unknown
			//IL_0062: Expected Obj, but got I4
			//IL_02d6: Expected Obj, but got I4
			//IL_0151: Expected Obj, but got I4
			//IL_0183: Expected Obj, but got I4
			//IL_018c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0191: Expected I4, but got Unknown
			//IL_0428: Expected F4, but got I4
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			object obj;
			bool flag;
			if (gameState.currentMasturbation == MasturbationType.BoobPussy)
			{
				obj = 5;
				flag = true;
			}
			else
			{
				object obj2 = gameState.currentMasturbation - 5;
				bool flag2 = obj2 == null;
				object obj3 = (flag2 ? 1 : 0) * 2;
				obj = obj3 + 3;
				flag = flag2;
			}
			int delta = (flag ? 1 : 0) + 2;
			object obj4 = (flag ? 1 : 0) * 2;
			int amount = obj4 + 3;
			int baseAmount = (flag ? 1 : 0) + 2;
			bool flag3 = gameState.obedienceLevel <= 5;
			int tier = 1;
			if (!flag3)
			{
				if (gameState.obedienceLevel > 10)
				{
					if (gameState.obedienceLevel > 15)
					{
						if (gameState.obedienceLevel > 20)
						{
							bool flag4 = gameState.obedienceLevel < 25;
							object obj5 = gameState.obedienceLevel - 25;
							bool flag5 = obj5 == null;
							bool flag6 = !flag4;
							bool flag7 = !flag5;
							object obj6 = flag7 & flag6;
							tier = obj6 + 5;
						}
						else
						{
							tier = 4;
						}
					}
					else
					{
						tier = 3;
					}
				}
				else
				{
					tier = 2;
				}
			}
			float num = OutfitTurnEffects.Get(gameState.currentOutfit, tier)?.orgasmMultiplier ?? 1f;
			if (gameState.currentMasturbation == MasturbationType.Pussy || gameState.currentMasturbation == MasturbationType.BoobPussy || gameState.currentMasturbation == MasturbationType.NipplePussy)
			{
				CheckPussyArousalLog(gameStateManager.State);
			}
			float baseAmount2 = (float)obj * num;
			gameStateManager.State.AddOrgasm(baseAmount2);
			gameStateManager.State.ChangeArousal(delta);
			gameStateManager.State.AddExp(amount);
			bool flag8 = gameState.currentDanaPose == DanaPose.A1;
			gameState.isLewdActThisTurn = true;
			bool flag9;
			if (!flag8)
			{
				flag9 = false;
			}
			else
			{
				object obj7 = gameState.currentMasturbation - 2;
				bool flag10 = obj7 == null;
				flag9 = flag10;
			}
			GuestGameState[] guests = gameState.guests;
			bool flag11 = false;
			bool flag12 = false;
			while ((flag12 ? 1 : 0) < guests.Length)
			{
				GuestGameState guestGameState = guests[flag11 ? 1u : 0u];
				if (guestGameState.isOccupied)
				{
					float num2;
					if (flag9)
					{
						num2 = UnityEngine.Random.Range(1f, 3f);
						baseAmount2 = 3f;
					}
					else
					{
						num2 = SuspicionCalc.CalculateMasturbationSuspicion(baseAmount, guestGameState, gameStateManager.State);
					}
					if (guestGameState.isOccupied)
					{
						num2 += guestGameState.suspicion;
						if (!(0f > num2))
						{
							if (num2 > 100f)
							{
								num2 = 100f;
							}
						}
						else
						{
							num2 = 0f;
						}
						guestGameState.suspicion = num2;
						gameState.suspicionRaisedThisTurn = true;
					}
				}
				flag11 = (byte)((flag11 ? 1u : 0u) + 1u) != 0;
				flag12 = flag11;
			}
			if ((object)TurnManager.Instance != null)
			{
				TurnManager.Instance.EndTurn(10f);
			}
			TickProgressLog(gameStateManager.State);
			CheckAndTriggerOrgasm();
		}

		private void TickProgressLog(GameState state)
		{
			//IL_042f: Expected Obj, but got I4
			//IL_03dd: Expected Obj, but got I4
			//IL_0237: Unknown result type (might be due to invalid IL or missing references)
			//IL_023c: Expected Obj, but got Unknown
			//IL_00e3: Unknown result type (might be due to invalid IL or missing references)
			//IL_00e8: Expected Obj, but got Unknown
			//IL_0253: Unknown result type (might be due to invalid IL or missing references)
			//IL_0258: Expected Obj, but got Unknown
			//IL_00ff: Unknown result type (might be due to invalid IL or missing references)
			//IL_0104: Expected Obj, but got Unknown
			//IL_026f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0274: Expected Obj, but got Unknown
			//IL_011b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0120: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A07]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			float num = state.totalTimeSeconds - state.timeLeftSeconds;
			string text;
			if (!mastSaidThisCycle)
			{
				float num2 = num - lastMasturbationLogGameTime;
				if (!(num2 < 20f))
				{
					mastSaidThisCycle = true;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A69CD]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					object obj = state.currentMasturbation - 1;
					bool flag = state.currentMasturbation == MasturbationType.Boob;
					if (flag)
					{
						goto IL_016a;
					}
					object obj2 = obj - 1;
					if (!flag)
					{
						object obj3 = obj2 - 1;
						if (flag)
						{
							goto IL_016a;
						}
						object obj4 = obj3 - 1;
						if (!flag && (nint)obj4 != 1)
						{
							goto IL_01b8;
						}
						text = "mast_boob_pussy";
					}
					else
					{
						text = "mast_pussy";
					}
					goto IL_03ff;
				}
			}
			goto IL_01b8;
			IL_03ff:
			if (text != null)
			{
				string text2 = DanaArOrg(state);
				string baseKey = "dana.ongoing." + text + "." + text2;
				DanaSay(baseKey, 2);
			}
			goto IL_01b8;
			IL_016a:
			text = "mast_boob";
			goto IL_03ff;
			IL_01b8:
			float num3 = num - lastMasturbationLogGameTime;
			if (25f > num3)
			{
				return;
			}
			lastMasturbationLogGameTime = num;
			mastSaidThisCycle = false;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A08]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj5 = state.currentMasturbation - 1;
			bool flag2 = state.currentMasturbation == MasturbationType.Boob;
			string text3;
			if (!flag2)
			{
				object obj6 = obj5 - 1;
				if (!flag2)
				{
					object obj7 = obj6 - 1;
					if (!flag2)
					{
						object obj8 = obj7 - 1;
						if (!flag2)
						{
							bool flag3 = (nint)obj8 != 1;
							text3 = null;
							if (!flag3)
							{
								text3 = "ongoing.tick.nipple_pussy";
							}
						}
						else
						{
							text3 = "ongoing.tick.boob_pussy";
						}
					}
					else
					{
						text3 = "ongoing.tick.nipple";
					}
				}
				else
				{
					text3 = "ongoing.tick.pussy";
				}
			}
			else
			{
				text3 = "ongoing.tick.boob";
			}
			if (!string.IsNullOrEmpty(text3))
			{
				string key;
				if (UnityEngine.Random.Range(0, 3) == 0)
				{
					key = text3;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					key = $"{text3}.alt{arg}";
				}
				string text4 = LangManager.T(key);
				bool flag4 = text4.StartsWith("[");
				bool flag5 = !flag4;
				string text5 = text4;
				if (!flag5)
				{
					string text6 = LangManager.T(text3);
					text5 = text6;
				}
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text5);
				}
			}
		}

		private string GetTickLogKeyBase(MasturbationType type)
		{
			//IL_00d2: Expected Obj, but got I4
			//IL_003c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0041: Expected Obj, but got Unknown
			//IL_0058: Unknown result type (might be due to invalid IL or missing references)
			//IL_005d: Expected Obj, but got Unknown
			//IL_0074: Unknown result type (might be due to invalid IL or missing references)
			//IL_0079: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A08]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj = type - 1;
			bool flag = type == MasturbationType.Boob;
			if (!flag)
			{
				object obj2 = obj - 1;
				if (!flag)
				{
					object obj3 = obj2 - 1;
					if (!flag)
					{
						object obj4 = obj3 - 1;
						if (!flag)
						{
							if ((nint)obj4 != 1)
							{
								return null;
							}
							return "ongoing.tick.nipple_pussy";
						}
						return "ongoing.tick.boob_pussy";
					}
					return "ongoing.tick.nipple";
				}
				return "ongoing.tick.pussy";
			}
			return "ongoing.tick.boob";
		}

		public void ExecuteOrder_AssShake()
		{
			//IL_00bf: Expected VT, but got I4
			//IL_00c8: Expected Obj, but got I4
			//IL_00a8: Expected VT, but got I4
			//IL_00b1: Expected Obj, but got I4
			//IL_01fb: Expected Obj, but got I4
			//IL_03a2: Invalid comparison between Obj and VT
			//IL_01ed: Expected Obj, but got I4
			//IL_01df: Expected Obj, but got I4
			//IL_015c: Expected Obj, but got I4
			//IL_0191: Expected Obj, but got I4
			//IL_01c3: Expected Obj, but got I4
			//IL_01cc: Unknown result type (might be due to invalid IL or missing references)
			//IL_01d1: Expected Obj, but got Unknown
			CommandDefinition commandDefinition = CommandRegistry.Get("order.ass_shake");
			CommandDefinition cmd = commandDefinition;
			if (cmd == null)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				gameStateManager = (GameStateManager)(object)gameStateManager.State;
			}
			GameState state = (GameState)(object)gameStateManager;
			if (state == null)
			{
				return;
			}
			GameState gameState = state;
			ReactionThreshold reactionThreshold;
			if (gameState.currentDanaPose == DanaPose.B1)
			{
				reactionThreshold = (ReactionThreshold)0;
				object obj = 6;
			}
			else
			{
				reactionThreshold = (ReactionThreshold)3;
				object obj = 4;
			}
			ReactionThreshold reaction = reactionThreshold;
			GameState gameState2 = state;
			object obj2;
			if (gameState2.obedienceLevel > 5)
			{
				if (gameState2.obedienceLevel > 10)
				{
					if (gameState2.obedienceLevel > 15)
					{
						bool flag = gameState2.obedienceLevel <= 20;
						obj2 = 4;
						if (!flag)
						{
							bool flag2 = gameState2.obedienceLevel < 25;
							object obj3 = gameState2.obedienceLevel - 25;
							bool flag3 = obj3 == null;
							bool flag4 = !flag2;
							bool flag5 = !flag3;
							object obj4 = flag5 & flag4;
							obj2 = obj4 + 5;
						}
					}
					else
					{
						obj2 = 3;
					}
				}
				else
				{
					obj2 = 2;
				}
			}
			else
			{
				obj2 = 1;
			}
			bool isStrained;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2) > System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref reaction))
			{
				object obj5 = obj2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rax_v2 (Reception.Controllers.CommandExecutor+<>c__DisplayClass127_0)+30]");
				if ((nint)obj5 < 0)
				{
					object obj6 = obj2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rax_v2 (Reception.Controllers.CommandExecutor+<>c__DisplayClass127_0)+2C]");
					if ((nint)obj6 <= 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
						UnityEngine.Object obj7 = default;
						if (!(obj7 != null))
						{
							isStrained = true;
							goto IL_03b9;
						}
						Action<int> onSelectedCallback = (int selected) =>
						{
							ReactionThreshold reaction2 = default;
							OnStrainAssShakeChoice(selected, cmd, state, reaction2);
						};
						((ChoiceUI)obj7).ShowChoice("choice.strain.title", new string[2] { "choice.strain.push", "choice.strain.give_up" }, onSelectedCallback);
						return;
					}
				}
				isStrained = false;
				goto IL_03b9;
			}
			_003CRefusedAssShakeCoroutine_003Ed__128 obj8 = new _003CRefusedAssShakeCoroutine_003Ed__128(0);
			obj8._003C_003E4__this = this;
			obj8.cmd = cmd;
			Coroutine coroutine = StartCoroutine(obj8);
			return;
			IL_03b9:
			StartAssShakeFlow(cmd, isStrained);
		}

		[IteratorStateMachine(typeof(_003CRefusedAssShakeCoroutine_003Ed__128))]
		private IEnumerator RefusedAssShakeCoroutine(CommandDefinition cmd)
		{
			_003CRefusedAssShakeCoroutine_003Ed__128 obj = new _003CRefusedAssShakeCoroutine_003Ed__128(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private unsafe void OnStrainAssShakeChoice(int selected, CommandDefinition cmd, GameState state, ReactionThreshold reaction)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_032e: Expected Obj, but got I
			//IL_033c: Expected VT, but got Ref
			//IL_020b: Expected Obj, but got I4
			//IL_023d: Expected Obj, but got I4
			//IL_0246: Unknown result type (might be due to invalid IL or missing references)
			//IL_024b: Expected I4, but got Unknown
			//IL_00cd: Expected VT, but got Ref
			object obj2 = default;
			object obj = (object)(&obj2);
			if (selected != 0)
			{
				if (state.currentDanaPose == DanaPose.B)
				{
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					if ((object)danaController != null)
					{
						_ = 0;
						_ = 0;
						_ = 0;
						_ = 0;
						_ = 0;
						ExpressionTokens tokens = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-29]");
						_ = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-19]");
						_ = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-9]");
						_ = 0;
						danaController.SetTemporaryExpression(tokens, 2.5f);
					}
				}
				string text = LangManager.T("reaction.give_up");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
				if ((object)TurnManager.Instance != null)
				{
					TurnManager.Instance.EndTurn(2.5f);
				}
				return;
			}
			int currentTier;
			if (state.obedienceLevel > 5)
			{
				if (state.obedienceLevel > 10)
				{
					if (state.obedienceLevel > 15)
					{
						if (state.obedienceLevel > 20)
						{
							bool flag = state.obedienceLevel < 25;
							object obj3 = state.obedienceLevel - 25;
							bool flag2 = obj3 == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj4 = flag4 & flag3;
							currentTier = obj4 + 5;
						}
						else
						{
							currentTier = 4;
						}
					}
					else
					{
						currentTier = 3;
					}
				}
				else
				{
					currentTier = 2;
				}
			}
			else
			{
				currentTier = 1;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1+77]");
			object obj5 = 0;
			ReactionThreshold threshold = (ReactionThreshold)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v329 @ rax_v4+8]");
			_ = 0;
			if (!StrainResolver.TryStrain(threshold, currentTier))
			{
				_003CStrainFailedAssShakeCoroutine_003Ed__130 obj6 = new _003CStrainFailedAssShakeCoroutine_003Ed__130(0);
				obj6._003C_003E4__this = this;
				obj6.cmd = cmd;
				obj6.state = state;
				Coroutine coroutine = StartCoroutine(obj6);
			}
			else
			{
				StartAssShakeFlow(cmd, isStrained: true);
			}
		}

		[IteratorStateMachine(typeof(_003CStrainFailedAssShakeCoroutine_003Ed__130))]
		private IEnumerator StrainFailedAssShakeCoroutine(CommandDefinition cmd, GameState state)
		{
			_003CStrainFailedAssShakeCoroutine_003Ed__130 obj = new _003CStrainFailedAssShakeCoroutine_003Ed__130(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void StartAssShakeFlow(CommandDefinition cmd, bool isStrained)
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			if (gameState.currentDanaPose == DanaPose.B)
			{
				bool forceShameful = default;
				TriggerOrderExpression(cmd, gameStateManager.State, isStrained ? Reaction.Strained : Reaction.Performed, forceShameful);
			}
			if ((object)PlayerActionSequencer.Instance != null)
			{
				Action onApplyEffect = () =>
				{
					IEnumerator routine = EnterAssShakeCoroutine(cmd);
					Coroutine coroutine = StartCoroutine(routine);
				};
				PlayerActionSequencer.Instance.PlayOrderSequence(gameState.currentDanaPose, gameState.currentDanaPose, onApplyEffect);
			}
		}

		[IteratorStateMachine(typeof(_003CEnterAssShakeCoroutine_003Ed__132))]
		private IEnumerator EnterAssShakeCoroutine(CommandDefinition cmd)
		{
			_003CEnterAssShakeCoroutine_003Ed__132 obj = new _003CEnterAssShakeCoroutine_003Ed__132(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private string GetSitaToken(OutfitState outfit)
		{
			//IL_0088: Expected Obj, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A0F]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			(int, int) tuple = OutfitHelper.ToIndices(outfit);
			object obj = tuple >> 32;
			if ((nint)obj != 2)
			{
				bool flag = (nint)obj == 1;
				string result = "sita1";
				if (!flag)
				{
					result = "sita0";
				}
				return result;
			}
			return "sita2";
		}

		private void OnAssShakeTick()
		{
			//IL_015b: Expected Obj, but got I4
			//IL_0164: Expected Obj, but got I4
			//IL_03af: Unknown result type (might be due to invalid IL or missing references)
			//IL_03b4: Expected Obj, but got Unknown
			//IL_01d4: Expected Obj, but got I4
			//IL_024c: Expected F4, but got I4
			//IL_03e5: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A10]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			GameState gameState2;
			if (gameState.obedienceLevel > 5 && gameState.obedienceLevel > 10 && gameState.obedienceLevel > 15)
			{
				gameStateManager.State.ChangeArousal(2);
				gameState2 = gameStateManager.State;
			}
			else
			{
				gameStateManager.State.ChangeArousal(2);
				gameStateManager.State.AddExp(3);
				gameState2 = gameStateManager.State;
			}
			GuestGameState[] guests = gameState2.guests;
			gameState2.isLewdActThisTurn = true;
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj2 < guests.Length)
			{
				GuestGameState guestGameState = guests[obj];
				if (guestGameState.isOccupied)
				{
					float num = SuspicionCalc.CalculateMasturbationSuspicion(1, guestGameState, gameState2);
					bool flag = !guestGameState.isOccupied;
					object obj3 = 0;
					if (!flag)
					{
						num += guestGameState.suspicion;
						if (!(0f > num))
						{
							if (num > 100f)
							{
								num = 100f;
							}
						}
						else
						{
							num = 0f;
						}
						guestGameState.suspicion = num;
						gameState2.suspicionRaisedThisTurn = true;
						obj3 = 0;
					}
				}
				obj++;
				obj2 = obj;
			}
			if ((object)TurnManager.Instance != null)
			{
				TurnManager.Instance.EndTurn(10f);
			}
			float num2 = gameState2.totalTimeSeconds - gameState2.timeLeftSeconds;
			float num3 = num2 - lastAssShakeLogGameTime;
			if (!(num3 < 25f))
			{
				lastAssShakeLogGameTime = num2;
				string key;
				if (UnityEngine.Random.Range(0, 3) == 0)
				{
					key = "ongoing.tick.ass_shake";
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					key = $"ongoing.tick.ass_shake.alt{arg}";
				}
				string text = LangManager.T(key);
				bool flag2 = text.StartsWith("[");
				bool flag3 = !flag2;
				string text2 = text;
				if (!flag3)
				{
					string text3 = LangManager.T("ongoing.tick.ass_shake");
					text2 = text3;
				}
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text2);
				}
			}
			CheckAndTriggerOrgasm();
		}

		public void CheckAndTriggerOrgasm()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				GameState gameState = gameStateManager.State;
				if (gameStateManager.State != null && !(100f > gameState.orgasm) && !gameState.isOrgasming && !gameState.isAfterOrgasm)
				{
					_003COrgasmCoroutine_003Ed__137 routine = new _003COrgasmCoroutine_003Ed__137(0);
					Coroutine coroutine = StartCoroutine(routine);
				}
			}
		}

		[IteratorStateMachine(typeof(_003COrgasmCoroutine_003Ed__137))]
		private IEnumerator OrgasmCoroutine()
		{
			//yield-return decompiler failed: Assigned non-constant to iterator.state field
			return new _003COrgasmCoroutine_003Ed__137(0);
		}

		public void ExecuteOrder_SnapOut()
		{
			CommandDefinition commandDefinition = CommandRegistry.Get("order.snap_out");
			if (commandDefinition != null)
			{
				GameStateManager gameStateManager = GameStateManager.Instance;
				if ((object)GameStateManager.Instance != null && gameStateManager.State != null)
				{
					_003CSnapOutFlowCoroutine_003Ed__139 obj = new _003CSnapOutFlowCoroutine_003Ed__139(0);
					obj._003C_003E4__this = this;
					obj.cmd = commandDefinition;
					Coroutine coroutine = StartCoroutine(obj);
				}
			}
		}

		[IteratorStateMachine(typeof(_003CSnapOutFlowCoroutine_003Ed__139))]
		private IEnumerator SnapOutFlowCoroutine(CommandDefinition cmd)
		{
			_003CSnapOutFlowCoroutine_003Ed__139 obj = new _003CSnapOutFlowCoroutine_003Ed__139(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public void RecoverFromAfterOrgasm(GameState state, DanaController dana, string logKey)
		{
			//IL_017d: Expected Obj, but got I4
			//IL_0186: Unknown result type (might be due to invalid IL or missing references)
			//IL_018b: Expected I4, but got Unknown
			state.isAfterOrgasm = false;
			state.isDisturbed = false;
			state.afterOrgasmSeconds = 0f;
			state.vibeMeltdown = false;
			vibeMeltdownGrace = true;
			if (state.currentDanaPose == DanaPose.C && state.HasGuestAtCounter() && !state.isCoveringBoobs && !state.isCoveringAss && !state.isCoveringManko)
			{
				state.isWorkFocused = true;
			}
			dana.ApplyResolvedExpression();
			DanaArmSelector.ApplyArm(dana, state);
			if (!string.IsNullOrEmpty(logKey))
			{
				string text = LangManager.T(logKey);
				bool flag = logKey == "orgasm.recover";
				object obj = (flag ? 1 : 0) * 2;
				int priority = obj + 1;
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text, priority);
				}
			}
			UnityEngine.Object.FindFirstObjectByType<CommandBox>()?.RefreshMainMenuIfShown();
		}

		public void ExecuteOrder_ParadeRest()
		{
			//IL_01b7: Expected Obj, but got I4
			//IL_01c9: Invalid comparison between Obj and VT
			//IL_01a9: Expected Obj, but got I4
			//IL_019b: Expected Obj, but got I4
			//IL_018d: Expected Obj, but got I4
			//IL_013f: Expected Obj, but got I4
			//IL_0171: Expected Obj, but got I4
			//IL_017a: Unknown result type (might be due to invalid IL or missing references)
			//IL_017f: Expected Obj, but got Unknown
			CommandDefinition commandDefinition = CommandRegistry.Get("order.parade_rest");
			CommandDefinition cmd = commandDefinition;
			if (cmd == null)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			GameState gameState = (((object)GameStateManager.Instance == null) ? null : gameStateManager.State);
			GameState state = gameState;
			if (state == null)
			{
				return;
			}
			GameState gameState2 = state;
			object obj3;
			if (gameState2.obedienceLevel > 5)
			{
				if (gameState2.obedienceLevel > 10)
				{
					if (gameState2.obedienceLevel > 15)
					{
						if (gameState2.obedienceLevel > 20)
						{
							bool flag = gameState2.obedienceLevel < 25;
							object obj = gameState2.obedienceLevel - 25;
							bool flag2 = obj == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj2 = flag4 & flag3;
							obj3 = obj2 + 5;
						}
						else
						{
							obj3 = 4;
						}
					}
					else
					{
						obj3 = 3;
					}
				}
				else
				{
					obj3 = 2;
				}
			}
			else
			{
				obj3 = 1;
			}
			CommandDefinition commandDefinition2 = cmd;
			CommandDefinition cmd2;
			Reaction reaction;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) > System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref commandDefinition2.reaction))
			{
				object obj4 = obj3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v83 @ rcx_v15 (Reception.Data.CommandDefinition)+30]");
				if ((nint)obj4 < 0)
				{
					object obj5 = obj3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v83 @ rcx_v15 (Reception.Data.CommandDefinition)+2C]");
					if ((nint)obj5 <= 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
						UnityEngine.Object obj6 = default;
						if (!(obj6 != null))
						{
							cmd2 = cmd;
							reaction = Reaction.Strained;
							goto IL_03a0;
						}
						Action<int> onSelectedCallback = (int selected) =>
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A45]");
							if ((nint)0 == 0)
							{
								_ = 1;
							}
							GameState state2 = default;
							OnStrainChoice(selected, "order.parade_rest", cmd, state2);
						};
						((ChoiceUI)obj6).ShowChoice("choice.strain.title", new string[2] { "choice.strain.push", "choice.strain.give_up" }, onSelectedCallback);
						return;
					}
				}
				reaction = Reaction.Performed;
				cmd2 = commandDefinition2;
				goto IL_03a0;
			}
			IEnumerator routine = RefusedOrderCoroutine("order.parade_rest", commandDefinition2, state);
			goto IL_0271;
			IL_03a0:
			bool forceShameful = default;
			TriggerOrderExpression(cmd2, state, reaction, forceShameful);
			routine = ParadeRestFlowCoroutine(cmd);
			goto IL_0271;
			IL_0271:
			Coroutine coroutine = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CParadeRestFlowCoroutine_003Ed__142))]
		private IEnumerator ParadeRestFlowCoroutine(CommandDefinition cmd)
		{
			_003CParadeRestFlowCoroutine_003Ed__142 obj = new _003CParadeRestFlowCoroutine_003Ed__142(0);
			if (obj != null)
			{
				obj.cmd = cmd;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public void ExecuteOrder_ParadeRestStop()
		{
			CommandDefinition commandDefinition = CommandRegistry.Get("order.parade_rest_stop");
			if (commandDefinition != null)
			{
				_003CParadeRestStopFlowCoroutine_003Ed__144 obj = new _003CParadeRestStopFlowCoroutine_003Ed__144(0);
				obj.cmd = commandDefinition;
				Coroutine coroutine = StartCoroutine(obj);
			}
		}

		[IteratorStateMachine(typeof(_003CParadeRestStopFlowCoroutine_003Ed__144))]
		private IEnumerator ParadeRestStopFlowCoroutine(CommandDefinition cmd)
		{
			_003CParadeRestStopFlowCoroutine_003Ed__144 obj = new _003CParadeRestStopFlowCoroutine_003Ed__144(0);
			if (obj != null)
			{
				obj.cmd = cmd;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public void ExecuteOrder_MaintainPose()
		{
			//IL_0197: Expected Obj, but got I4
			//IL_022b: Invalid comparison between Obj and VT
			//IL_0189: Expected Obj, but got I4
			//IL_017b: Expected Obj, but got I4
			//IL_016d: Expected Obj, but got I4
			//IL_011f: Expected Obj, but got I4
			//IL_0151: Expected Obj, but got I4
			//IL_015a: Unknown result type (might be due to invalid IL or missing references)
			//IL_015f: Expected Obj, but got Unknown
			CommandDefinition commandDefinition = CommandRegistry.Get("order.maintain_pose");
			if (commandDefinition == null)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			object obj3;
			if (gameState.obedienceLevel > 5)
			{
				if (gameState.obedienceLevel > 10)
				{
					if (gameState.obedienceLevel > 15)
					{
						if (gameState.obedienceLevel > 20)
						{
							bool flag = gameState.obedienceLevel < 25;
							object obj = gameState.obedienceLevel - 25;
							bool flag2 = obj == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj2 = flag4 & flag3;
							obj3 = obj2 + 5;
						}
						else
						{
							obj3 = 4;
						}
					}
					else
					{
						obj3 = 3;
					}
				}
				else
				{
					obj3 = 2;
				}
			}
			else
			{
				obj3 = 1;
			}
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) > System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref commandDefinition.reaction))
			{
				_003CMaintainPoseFlowCoroutine_003Ed__146 obj4 = new _003CMaintainPoseFlowCoroutine_003Ed__146(0);
				obj4.cmd = commandDefinition;
				Coroutine coroutine = StartCoroutine(obj4);
			}
			else
			{
				IEnumerator routine = RefusedOrderCoroutine("order.maintain_pose", commandDefinition, gameStateManager.State);
				Coroutine coroutine2 = StartCoroutine(routine);
			}
		}

		[IteratorStateMachine(typeof(_003CMaintainPoseFlowCoroutine_003Ed__146))]
		private IEnumerator MaintainPoseFlowCoroutine(CommandDefinition cmd)
		{
			_003CMaintainPoseFlowCoroutine_003Ed__146 obj = new _003CMaintainPoseFlowCoroutine_003Ed__146(0);
			if (obj != null)
			{
				obj.cmd = cmd;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public void ExecuteOrder_FellatioAccept()
		{
			//IL_01ad: Expected Obj, but got I4
			//IL_01bf: Invalid comparison between Obj and VT
			//IL_019f: Expected Obj, but got I4
			//IL_0191: Expected Obj, but got I4
			//IL_0183: Expected Obj, but got I4
			//IL_0135: Expected Obj, but got I4
			//IL_0167: Expected Obj, but got I4
			//IL_0170: Unknown result type (might be due to invalid IL or missing references)
			//IL_0175: Expected Obj, but got Unknown
			CommandDefinition commandDefinition = CommandRegistry.Get("order.fellatio_accept");
			CommandDefinition cmd = commandDefinition;
			if (cmd == null)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				gameStateManager = (GameStateManager)(object)gameStateManager.State;
			}
			GameState state = (GameState)(object)gameStateManager;
			if (state == null)
			{
				return;
			}
			GameState gameState = state;
			object obj3;
			if (gameState.obedienceLevel > 5)
			{
				if (gameState.obedienceLevel > 10)
				{
					if (gameState.obedienceLevel > 15)
					{
						if (gameState.obedienceLevel > 20)
						{
							bool flag = gameState.obedienceLevel < 25;
							object obj = gameState.obedienceLevel - 25;
							bool flag2 = obj == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj2 = flag4 & flag3;
							obj3 = obj2 + 5;
						}
						else
						{
							obj3 = 4;
						}
					}
					else
					{
						obj3 = 3;
					}
				}
				else
				{
					obj3 = 2;
				}
			}
			else
			{
				obj3 = 1;
			}
			CommandDefinition commandDefinition2 = cmd;
			IEnumerator routine;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) > System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref commandDefinition2.reaction))
			{
				object obj4 = obj3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v87 @ rcx_v15 (Reception.Data.CommandDefinition)+30]");
				if ((nint)obj4 < 0)
				{
					object obj5 = obj3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v87 @ rcx_v15 (Reception.Data.CommandDefinition)+2C]");
					if ((nint)obj5 <= 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
						UnityEngine.Object obj6 = default;
						if (obj6 != null)
						{
							Action<int> onSelectedCallback = (int selected) =>
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A46]");
								if ((nint)0 == 0)
								{
									_ = 1;
								}
								GameState state2 = default;
								OnStrainChoice(selected, "order.fellatio_accept", cmd, state2);
							};
							((ChoiceUI)obj6).ShowChoice("choice.strain.title", new string[2] { "choice.strain.push", "choice.strain.give_up" }, onSelectedCallback);
							return;
						}
					}
				}
				_003CFellatioAcceptCoroutine_003Ed__149 obj7 = new _003CFellatioAcceptCoroutine_003Ed__149(0);
				obj7._003C_003E4__this = this;
				obj7.cmd = cmd;
				obj7.state = state;
				routine = obj7;
			}
			else
			{
				IEnumerator enumerator = RefusedOrderCoroutine("order.fellatio_accept", commandDefinition2, state);
				routine = enumerator;
			}
			Coroutine coroutine = StartCoroutine(routine);
		}

		private unsafe void ForceEndSexForFellatio(GameState state)
		{
			//IL_015d: Expected VT, but got Ref
			state.isInSex = false;
			if (OngoingCommandRunner.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180427E70");
				object obj = default;
				if (obj != null)
				{
					OngoingCommandRunner.Instance.Stop();
				}
			}
			PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
			if (playerController != null)
			{
				playerController.StopBodyAlternation();
				Transform transform = playerController.transform;
				Transform transform2 = transform.Find("Player_sex");
				if (transform2 != null)
				{
					float sexPoseXOffset = PlayerActionSequencer.GetSexPoseXOffset(state.currentDanaPose);
					bool flag = sexPoseXOffset == 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 0000000180440F2Eh\"");
					if (!flag)
					{
						Vector3 localPosition = transform2.localPosition;
						object obj2 = default;
						transform2.localPosition = (Vector3)(&obj2);
					}
				}
				playerController.SetPose("Player_stand");
				playerController.SetBodyIndex(4);
				playerController.SetArm("Arm1");
				float standOffsetForPose = PlayerActionSequencer.GetStandOffsetForPose(state.currentDanaPose);
				playerController.SetStandB4OffsetPixels(standOffsetForPose);
			}
			string text = LangManager.T("ongoing.stopped.sex");
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text, 1);
			}
			lastSexLogGameTime = -999f;
		}

		[IteratorStateMachine(typeof(_003CFellatioAcceptCoroutine_003Ed__149))]
		private IEnumerator FellatioAcceptCoroutine(CommandDefinition cmd, GameState state)
		{
			_003CFellatioAcceptCoroutine_003Ed__149 obj = new _003CFellatioAcceptCoroutine_003Ed__149(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public void ExecuteMyDickFellatioAccept(int slot)
		{
			//IL_0055: Expected Obj, but got I4
			//IL_0092: Expected Obj, but got I4
			//IL_01a1: Invalid comparison between I4 and VT
			CommandDefinition commandDefinition = CommandRegistry.Get("order.fellatio_accept");
			GameStateManager gameStateManager = GameStateManager.Instance;
			bool flag = (object)GameStateManager.Instance == null;
			GameState gameState = (GameState)(object)GameStateManager.Instance;
			if (!flag)
			{
				gameState = gameStateManager.State;
			}
			if (commandDefinition == null || gameState == null)
			{
				return;
			}
			object obj = slot - 1;
			if ((nint)obj > 3)
			{
				return;
			}
			GuestGameState[] guests = gameState.guests;
			object obj2 = slot - 1;
			GuestGameState guestGameState = guests[obj2];
			if (guests[obj2] == null || guestGameState.actionState != GuestActionState.MyDick || gameState.isInBlowjob || gameState.isBlowjobInProgress || gameState.isOrgasming || gameState.isAfterOrgasm)
			{
				return;
			}
			ObedienceTier tier = gameState.GetTier();
			IEnumerator routine;
			IEnumerator enumerator;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)tier) > System.Runtime.CompilerServices.Unsafe.As<ReactionThreshold, UIntPtr>(ref commandDefinition.reaction))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v52 @ rax_v3 (Reception.Data.CommandDefinition)+30]");
				if ((nint)tier < (nint)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v52 @ rax_v3 (Reception.Data.CommandDefinition)+2C]");
					if ((nint)tier <= (nint)0)
					{
						_003CShowMyDickStrainChoiceNextFrame_003Ed__151 obj3 = new _003CShowMyDickStrainChoiceNextFrame_003Ed__151(0);
						obj3._003C_003E4__this = this;
						obj3.cmd = commandDefinition;
						obj3.state = gameState;
						routine = obj3;
						goto IL_02c8;
					}
				}
				enumerator = MyDickFellatioFlowCoroutine(commandDefinition, gameState);
			}
			else
			{
				enumerator = RefusedOrderCoroutine("order.fellatio_accept", commandDefinition, gameState);
			}
			routine = enumerator;
			goto IL_02c8;
			IL_02c8:
			Coroutine coroutine = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CShowMyDickStrainChoiceNextFrame_003Ed__151))]
		private IEnumerator ShowMyDickStrainChoiceNextFrame(CommandDefinition cmd, GameState state)
		{
			_003CShowMyDickStrainChoiceNextFrame_003Ed__151 obj = new _003CShowMyDickStrainChoiceNextFrame_003Ed__151(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private unsafe void OnMyDickStrainChoice(int selected, CommandDefinition cmd, GameState state)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0228: Expected VT, but got Ref
			//IL_008b: Expected VT, but got Ref
			//IL_019d: Expected Obj, but got I4
			//IL_01cf: Expected Obj, but got I4
			//IL_01d8: Unknown result type (might be due to invalid IL or missing references)
			//IL_01dd: Expected I4, but got Unknown
			object obj2 = default;
			object obj = (object)(&obj2);
			if (selected != 0)
			{
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				if ((object)danaController != null)
				{
					_ = 0;
					_ = 0;
					_ = 0;
					_ = 0;
					_ = 0;
					ExpressionTokens tokens = (ExpressionTokens)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 15));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-21]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-11]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-1]");
					_ = 0;
					danaController.SetTemporaryExpression(tokens, 2.5f);
				}
				if ((object)TurnManager.Instance != null)
				{
					TurnManager.Instance.EndTurn(2.5f);
				}
				return;
			}
			int currentTier;
			if (state.obedienceLevel > 5)
			{
				if (state.obedienceLevel > 10)
				{
					if (state.obedienceLevel > 15)
					{
						if (state.obedienceLevel > 20)
						{
							bool flag = state.obedienceLevel < 25;
							object obj3 = state.obedienceLevel - 25;
							bool flag2 = obj3 == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj4 = flag4 & flag3;
							currentTier = obj4 + 5;
						}
						else
						{
							currentTier = 4;
						}
					}
					else
					{
						currentTier = 3;
					}
				}
				else
				{
					currentTier = 2;
				}
			}
			else
			{
				currentTier = 1;
			}
			ReactionThreshold threshold = (ReactionThreshold)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 49));
			_ = cmd.reaction;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [cmd @ r8 (Reception.Data.CommandDefinition)+30]");
			_ = 0;
			IEnumerator routine = (StrainResolver.TryStrain(threshold, currentTier) ? MyDickFellatioFlowCoroutine(cmd, state) : StrainFailedCoroutine("order.fellatio_accept", cmd, state));
			Coroutine coroutine = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CMyDickFellatioFlowCoroutine_003Ed__153))]
		private IEnumerator MyDickFellatioFlowCoroutine(CommandDefinition cmd, GameState state)
		{
			_003CMyDickFellatioFlowCoroutine_003Ed__153 obj = new _003CMyDickFellatioFlowCoroutine_003Ed__153(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public void TryRunFellatioCompanionRound(string commandId)
		{
			//IL_0359: Expected Obj, but got I4
			//IL_0362: Expected Obj, but got I4
			//IL_01bf: Expected Obj, but got I4
			//IL_0201: Expected Obj, but got I4
			//IL_03ab: Unknown result type (might be due to invalid IL or missing references)
			//IL_03b0: Expected Obj, but got Unknown
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null || !gameState.isInBlowjob || gameState.isBlowjobInProgress || gameState.isOrgasming || gameState.isAfterOrgasm || !(commandId != "order.fellatio_stop") || !(commandId != "order.fellatio_continue"))
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
			UnityEngine.Object obj = default;
			if (obj != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rax_v49+58]");
				if ((nint)0 != 0)
				{
					return;
				}
			}
			GuestController guestController = UnityEngine.Object.FindFirstObjectByType<GuestController>();
			GuestGameState guestGameState;
			if (guestController != null)
			{
				object obj2 = guestController.step3SlotIndex - 1;
				if ((nint)obj2 <= 3)
				{
					GuestGameState[] guests = gameState.guests;
					object obj3 = guestController.step3SlotIndex - 1;
					guestGameState = guests[obj3];
					if (guests[obj3] != null)
					{
						goto IL_023d;
					}
					return;
				}
			}
			GuestGameState[] guests2 = gameState.guests;
			object obj4 = 0;
			object obj5 = 0;
			while (true)
			{
				if ((nint)obj4 < guests2.Length)
				{
					guestGameState = guests2[obj5];
					if (guestGameState.isOccupied)
					{
						break;
					}
					obj5++;
					obj4 = obj5;
					continue;
				}
				return;
			}
			goto IL_023d;
			IL_023d:
			if (guestGameState.blowjobCount > 0 && guestGameState.blowjobCount < 3)
			{
				DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				CommandDefinition commandDefinition = CommandRegistry.Get("order.fellatio_continue");
				if (danaController != null && commandDefinition != null)
				{
					_003CDoOneFellatioCoroutine_003Ed__157 obj6 = new _003CDoOneFellatioCoroutine_003Ed__157(0);
					obj6._003C_003E4__this = this;
					obj6.state = gameStateManager.State;
					obj6.dana = danaController;
					obj6.cmd = commandDefinition;
					Coroutine coroutine = StartCoroutine(obj6);
				}
			}
		}

		public void ExecuteOrder_FellatioContinue()
		{
			CommandDefinition commandDefinition = CommandRegistry.Get("order.fellatio_continue");
			if (commandDefinition == null)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				GameState gameState = gameStateManager.State;
				if (gameStateManager.State != null && gameState.isInBlowjob)
				{
					_003CDoOneFellatioCoroutineWithLog_003Ed__156 obj = new _003CDoOneFellatioCoroutineWithLog_003Ed__156(0);
					obj._003C_003E4__this = this;
					obj.cmd = commandDefinition;
					obj.state = gameStateManager.State;
					Coroutine coroutine = StartCoroutine(obj);
				}
			}
		}

		[IteratorStateMachine(typeof(_003CDoOneFellatioCoroutineWithLog_003Ed__156))]
		private IEnumerator DoOneFellatioCoroutineWithLog(CommandDefinition cmd, GameState state)
		{
			_003CDoOneFellatioCoroutineWithLog_003Ed__156 obj = new _003CDoOneFellatioCoroutineWithLog_003Ed__156(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CDoOneFellatioCoroutine_003Ed__157))]
		private IEnumerator DoOneFellatioCoroutine(GameState state, DanaController dana, CommandDefinition cmd)
		{
			_003CDoOneFellatioCoroutine_003Ed__157 obj = new _003CDoOneFellatioCoroutine_003Ed__157(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.state = state;
				obj.dana = dana;
				obj.cmd = cmd;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private GuestGameState FindBlowjobTargetGuest(GameState state)
		{
			//IL_00e1: Expected Obj, but got I4
			//IL_00ea: Expected Obj, but got I4
			//IL_004d: Expected Obj, but got I4
			//IL_008f: Expected Obj, but got I4
			//IL_0154: Unknown result type (might be due to invalid IL or missing references)
			//IL_0159: Expected Obj, but got Unknown
			GuestController guestController = UnityEngine.Object.FindFirstObjectByType<GuestController>();
			GuestGameState guestGameState;
			if (guestController != null)
			{
				object obj = guestController.step3SlotIndex - 1;
				if ((nint)obj <= 3)
				{
					GuestGameState[] guests = state.guests;
					object obj2 = guestController.step3SlotIndex - 1;
					if ((nint)obj2 >= guests.Length)
					{
						goto IL_016d;
					}
					guestGameState = guests[obj2];
					goto IL_017b;
				}
			}
			GuestGameState[] guests2 = state.guests;
			object obj3 = 0;
			object obj4 = 0;
			while (true)
			{
				if ((nint)obj3 < guests2.Length)
				{
					if ((nint)obj4 >= guests2.Length)
					{
						break;
					}
					guestGameState = guests2[obj4];
					if (!guestGameState.isOccupied)
					{
						obj4++;
						obj3 = obj4;
						continue;
					}
					goto IL_017b;
				}
				return null;
			}
			goto IL_016d;
			IL_017b:
			return guestGameState;
			IL_016d:
			return (GuestGameState)(object)new IndexOutOfRangeException();
		}

		[IteratorStateMachine(typeof(_003CHeadAlternationCoroutine_003Ed__159))]
		private IEnumerator HeadAlternationCoroutine(DanaController dana, float period, float duration)
		{
			_003CHeadAlternationCoroutine_003Ed__159 obj = new _003CHeadAlternationCoroutine_003Ed__159(0);
			if (obj != null)
			{
				obj.dana = dana;
				obj.period = period;
				obj.duration = duration;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private unsafe void ResetHeadPosition(DanaController dana)
		{
			//IL_015b: Expected VT, but got Ref
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A28]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if ((object)dana == null)
			{
				return;
			}
			DanaPoseState danaPoseState = dana.State;
			if (dana.State == null || danaPoseState.headSlot == null)
			{
				return;
			}
			SingleSlot headSlot = danaPoseState.headSlot;
			int num = 0;
			int num2 = 0;
			object obj = default;
			while (true)
			{
				int childCount = headSlot.parent.childCount;
				if (num < childCount)
				{
					Transform child = headSlot.parent.GetChild(num2);
					string actual = child.name;
					if (!SingleSlot.NameMatches(actual, "Head3"))
					{
						num2++;
						num = num2;
						continue;
					}
					Vector3 localPosition = child.localPosition;
					child.localPosition = (Vector3)(&obj);
					break;
				}
				break;
			}
		}

		[IteratorStateMachine(typeof(_003CCumshotSequenceCoroutine_003Ed__161))]
		private IEnumerator CumshotSequenceCoroutine(DanaController dana, GameState state, GuestGameState guest)
		{
			_003CCumshotSequenceCoroutine_003Ed__161 obj = new _003CCumshotSequenceCoroutine_003Ed__161(0);
			if (obj != null)
			{
				obj.dana = dana;
				obj.state = state;
				obj.guest = guest;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public void ExecuteOrder_FellatioStop()
		{
			CommandDefinition commandDefinition = CommandRegistry.Get("order.fellatio_stop");
			if (commandDefinition == null)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				GameState gameState = gameStateManager.State;
				if (gameStateManager.State != null && gameState.isInBlowjob)
				{
					_003CFellatioStopCoroutine_003Ed__163 obj = new _003CFellatioStopCoroutine_003Ed__163(0);
					obj._003C_003E4__this = this;
					obj.cmd = commandDefinition;
					obj.state = gameStateManager.State;
					Coroutine coroutine = StartCoroutine(obj);
				}
			}
		}

		[IteratorStateMachine(typeof(_003CFellatioStopCoroutine_003Ed__163))]
		private IEnumerator FellatioStopCoroutine(CommandDefinition cmd, GameState state)
		{
			_003CFellatioStopCoroutine_003Ed__163 obj = new _003CFellatioStopCoroutine_003Ed__163(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private unsafe void ChangeSexTempo(SexTempo tempo)
		{
			//IL_0132: Expected Obj, but got Ref
			//IL_00d1: Expected Obj, but got I4
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null || !gameState.isInSex)
			{
				return;
			}
			gameState.currentSexTempo = tempo;
			PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
			if (!(playerController != null))
			{
				goto IL_0129;
			}
			playerController.StopBodyAlternation();
			bool flag = tempo == SexTempo.Slow;
			if (flag)
			{
				goto IL_011b;
			}
			object obj = tempo - 1;
			float interval;
			if (!flag)
			{
				if ((nint)obj != 1)
				{
					goto IL_011b;
				}
				interval = 0.15f;
			}
			else
			{
				interval = 0.3f;
			}
			goto IL_01c8;
			IL_0129:
			object obj2 = default;
			string text = ((Enum)(&obj2)).ToString();
			string text2 = text.ToLower();
			string key = "sex.tempo.changed." + text2;
			string text3 = LangManager.T(key);
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text3, 1);
			}
			UnityEngine.Object.FindFirstObjectByType<CommandBox>()?.RefreshMainMenuIfShown();
			return;
			IL_011b:
			interval = 0.5f;
			goto IL_01c8;
			IL_01c8:
			playerController.StartBodyAlternation(interval);
			goto IL_0129;
		}

		private float GetTempoPeriod(SexTempo tempo)
		{
			//IL_002b: Expected Obj, but got I4
			bool flag = tempo == SexTempo.Slow;
			if (!flag)
			{
				object obj = tempo - 1;
				if (flag)
				{
					return 0.3f;
				}
				if ((nint)obj == 1)
				{
					return 0.15f;
				}
			}
			return 0.5f;
		}

		public void TriggerCumshotChoice(GameState state)
		{
			//IL_00cb: Expected Obj, but got I4
			//IL_0094: Expected Obj, but got I8
			//IL_00ae: Expected Obj, but got I8
			GameState gameState = state;
			List<string> list = new List<string>();
			DanaPose currentDanaPose = gameState.currentDanaPose;
			if (!gameState.isInSex)
			{
				if (gameState.currentDanaPose > DanaPose.C1)
				{
					goto IL_0158;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v289 @ rdx_v29+44859C+v92 @ rcx_v11 (Reception.Data.DanaPose)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v294 @ rcx_v43 (should have been resolved before IL gen)");
			}
			object obj3 = gameState.currentDanaPose - 2;
			string item;
			if ((nint)obj3 <= 1)
			{
				list.Add("manko");
				item = "ass";
			}
			else
			{
				if (gameState.currentDanaPose != DanaPose.C)
				{
					goto IL_0158;
				}
				list.Add("manko");
				list.Add("ass");
				item = "back";
			}
			list.Add(item);
			goto IL_0158;
			IL_0158:
			List<string> options = list;
			List<string> list2 = options;
			bool playSfx;
			string bodyPart;
			GameState state2;
			if (list2._size != 0)
			{
				bool flag = ChoiceUI.Instance != null;
				List<string> list3 = options;
				if (flag)
				{
					string[] array = new string[list3._size];
					int num = 0;
					int num2 = 0;
					while (true)
					{
						List<string> list4 = options;
						if (num >= list4._size)
						{
							break;
						}
						string text = list4[num2];
						string text2 = "cumshot.choice." + text;
						array[num2] = text2;
						num2++;
						num = num2;
					}
					Action<int> onSelectedCallback = (int selected) =>
					{
						string bodyPart2 = options[selected];
						ApplyCumshot(state, bodyPart2);
					};
					ChoiceUI.Instance.ShowChoice("cumshot.choice.title", array, onSelectedCallback);
					return;
				}
				string text3 = list3[0];
				playSfx = true;
				bodyPart = text3;
				state2 = state;
			}
			else
			{
				Debug.LogWarning("[Cumshot] No options.");
				state2 = state;
				playSfx = true;
				bodyPart = "back";
			}
			ApplyCumshot(state2, bodyPart, playSfx);
		}

		private List<string> GetCumshotOptions(GameState state)
		{
			//IL_00d6: Expected Obj, but got I4
			//IL_0066: Expected Obj, but got I8
			//IL_0080: Expected Obj, but got I8
			List<string> list = new List<string>();
			string item;
			if (state != null)
			{
				DanaPose currentDanaPose = state.currentDanaPose;
				if (!state.isInSex)
				{
					if (state.currentDanaPose <= DanaPose.C1)
					{
						object obj = 6442450944L;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v129 @ rdx_v9+441324+v62 @ rcx_v5 (Reception.Data.DanaPose)*4]");
						object obj2 = 0 + 6442450944L;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v131 @ rcx_v13 (should have been resolved before IL gen)");
						goto IL_008a;
					}
				}
				else
				{
					object obj3 = state.currentDanaPose - 2;
					if ((nint)obj3 <= 1)
					{
						goto IL_008a;
					}
					if (state.currentDanaPose == DanaPose.C)
					{
						if (list == null)
						{
							goto IL_016c;
						}
						list.Add("manko");
						list.Add("ass");
						item = "back";
						goto IL_01a2;
					}
				}
				goto IL_0167;
			}
			goto IL_016c;
			IL_01a2:
			list.Add(item);
			goto IL_0167;
			IL_008a:
			if (list == null)
			{
				goto IL_016c;
			}
			list.Add("manko");
			item = "ass";
			goto IL_01a2;
			IL_016c:
			return (List<string>)(object)new NullReferenceException();
			IL_0167:
			return list;
		}

		public unsafe void ApplyCumshot(GameState state, string bodyPart, bool playSfx = true)
		{
			//IL_0364: Expected F4, but got I4
			//IL_037f: Expected VT, but got Ref
			//IL_02da: Expected Obj, but got I4
			//IL_030c: Expected Obj, but got I4
			//IL_0315: Unknown result type (might be due to invalid IL or missing references)
			//IL_031a: Expected I4, but got Unknown
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (!(danaController != null))
			{
				return;
			}
			if (playSfx && (object)ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.PlayCumshot();
			}
			ApplySpermAttachment(state, danaController, bodyPart);
			if (bodyPart == "ass" && state.isAssShaking)
			{
				StopOngoingCommand();
			}
			state.cumshotGauge = 0;
			string key = "cumshot.applied." + bodyPart;
			string text = LangManager.T(key);
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text);
			}
			int cat;
			if (state.currentDanaPose != DanaPose.B2)
			{
				if (state.obedienceLevel > 5 && state.obedienceLevel > 10)
				{
					if (state.obedienceLevel > 15)
					{
						bool flag = state.obedienceLevel > 20;
						cat = 2;
						if (flag)
						{
							goto IL_01f2;
						}
					}
					cat = 1;
				}
				else
				{
					cat = 0;
				}
				goto IL_01f2;
			}
			int stage;
			if (state.obedienceLevel > 5)
			{
				bool flag2 = state.obedienceLevel <= 10;
				stage = 2;
				if (!flag2)
				{
					if (state.obedienceLevel > 15)
					{
						if (state.obedienceLevel > 20)
						{
							bool flag3 = state.obedienceLevel < 25;
							object obj = state.obedienceLevel - 25;
							bool flag4 = obj == null;
							bool flag5 = !flag3;
							bool flag6 = !flag4;
							object obj2 = flag6 & flag5;
							stage = obj2 + 5;
						}
						else
						{
							stage = 4;
						}
					}
					else
					{
						stage = 3;
					}
				}
			}
			else
			{
				stage = 1;
			}
			ExpressionTokens tokens_SpermSplashed_B = ExpressionResolver.GetTokens_SpermSplashed_B2(stage, state.arousal, state.orgasm);
			goto IL_036d;
			IL_036d:
			object obj3 = default;
			danaController.SetTemporaryExpression((ExpressionTokens)(&obj3), 3f);
			return;
			IL_01f2:
			SubmissionLevel sub = ExpressionResolver.ConvertCategory((ObedienceCategory)cat);
			ExpressionTokens tokens_SpermSplashed = ExpressionResolver.GetTokens_SpermSplashed(sub);
			goto IL_036d;
		}

		private void ApplySpermAttachment(GameState state, DanaController dana, string bodyPart)
		{
			//IL_0053: Expected Obj, but got VT
			//IL_005c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0061: Expected Obj, but got Unknown
			//IL_008c: Expected Obj, but got I4
			//IL_00c5: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ca: Expected Obj, but got Unknown
			//IL_00e2: Invalid comparison between VT and I4
			//IL_00f5: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A30]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			(int, int) tuple = OutfitHelper.ToIndices(state.currentOutfit);
			object obj = tuple >> 32;
			object obj2 = obj - -1;
			bool flag = obj2 == null;
			bool flag2 = obj == null;
			object obj3 = flag | flag2;
			switch (bodyPart)
			{
			case "back":
			{
				object obj4 = tuple - -1;
				bool flag3 = obj4 == null;
				bool flag4 = tuple == ((int, int))(object)0;
				object obj5 = flag3 | flag4;
				DanaPoseState danaPoseState3 = dana.State;
				if (obj5 == null)
				{
					if (dana.State != null && danaPoseState3.spermOnDress != null)
					{
						danaPoseState3.spermOnDress.Set("Sperm_back", active: true);
					}
					state.spermOnBackOnDress = true;
				}
				else
				{
					if (dana.State != null && danaPoseState3.attachments != null)
					{
						danaPoseState3.attachments.Set("Sperm_back", active: true);
					}
					state.spermOnBack = true;
				}
				break;
			}
			case "ass":
			{
				DanaPoseState danaPoseState2 = dana.State;
				if (obj3 == null)
				{
					if (dana.State != null && danaPoseState2.spermOnDress != null)
					{
						danaPoseState2.spermOnDress.Set("Sperm_ass", active: true);
					}
					state.spermOnAssOnDress = true;
				}
				else
				{
					if (dana.State != null && danaPoseState2.attachments != null)
					{
						danaPoseState2.attachments.Set("Sperm_ass", active: true);
					}
					state.spermOnAss = true;
				}
				break;
			}
			case "manko":
			{
				DanaPoseState danaPoseState = dana.State;
				if (dana.State != null && danaPoseState.attachments != null)
				{
					danaPoseState.attachments.Set("Sperm_manko", active: true);
				}
				state.spermInManko = true;
				break;
			}
			}
		}

		public void ExecuteMisc(string commandId)
		{
			if (!(commandId == "order.player_masturbate"))
			{
				string message = "[CommandExecutor] Undefined misc command: " + commandId;
				Debug.LogWarning(message);
				return;
			}
			CommandDefinition commandDefinition = CommandRegistry.Get("order.player_masturbate");
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				gameStateManager = (GameStateManager)(object)gameStateManager.State;
			}
			if (commandDefinition != null && (object)gameStateManager != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v162 @ rbx_v3 (Reception.Controllers.GameStateManager)+56]");
				if ((nint)0 == 0)
				{
					_003CPlayerMasturbateCoroutine_003Ed__172 obj = new _003CPlayerMasturbateCoroutine_003Ed__172(0);
					obj._003C_003E4__this = this;
					obj.cmd = commandDefinition;
					obj.state = (GameState)(object)gameStateManager;
					Coroutine coroutine = StartCoroutine(obj);
				}
				else
				{
					string text = LangManager.T("player_masturbate.unavailable");
					SystemLog.Log(text);
				}
			}
		}

		private void ExecutePlayerMasturbate()
		{
			CommandDefinition commandDefinition = CommandRegistry.Get("order.player_masturbate");
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				gameStateManager = (GameStateManager)(object)gameStateManager.State;
			}
			if (commandDefinition != null && (object)gameStateManager != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ rbx_v2 (Reception.Controllers.GameStateManager)+56]");
				if ((nint)0 == 0)
				{
					_003CPlayerMasturbateCoroutine_003Ed__172 obj = new _003CPlayerMasturbateCoroutine_003Ed__172(0);
					obj._003C_003E4__this = this;
					obj.cmd = commandDefinition;
					obj.state = (GameState)(object)gameStateManager;
					Coroutine coroutine = StartCoroutine(obj);
				}
				else
				{
					string text = LangManager.T("player_masturbate.unavailable");
					SystemLog.Log(text);
				}
			}
		}

		[IteratorStateMachine(typeof(_003CPlayerMasturbateCoroutine_003Ed__172))]
		private IEnumerator PlayerMasturbateCoroutine(CommandDefinition cmd, GameState state)
		{
			_003CPlayerMasturbateCoroutine_003Ed__172 obj = new _003CPlayerMasturbateCoroutine_003Ed__172(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.cmd = cmd;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void ApplyPlayerMasturbateEffects(GameState state)
		{
			//IL_019f: Expected F4, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A34]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			bool flag = (nint)state < 0;
			int num = state.cumshotGauge + 10;
			if (!flag)
			{
				if (num > 100)
				{
					num = 100;
				}
			}
			else
			{
				num = 0;
			}
			GuestGameState[] guests = state.guests;
			state.cumshotGauge = num;
			int num2 = 0;
			for (int num3 = 0; num3 < guests.Length; num3 = num2)
			{
				GuestGameState guestGameState = guests[num2];
				if (guestGameState.isOccupied)
				{
					int num4 = UnityEngine.Random.Range(1, 6);
					float guestDistanceMultiplier = SuspicionCalc.GetGuestDistanceMultiplier(guestGameState);
					bool flag2 = !guestGameState.isOccupied;
					float num5 = guestDistanceMultiplier * (float)num4;
					if (!flag2)
					{
						num5 += guestGameState.suspicion;
						if (!(0f > num5))
						{
							if (num5 > 100f)
							{
								num5 = 100f;
							}
						}
						else
						{
							num5 = 0f;
						}
						guestGameState.suspicion = num5;
						state.suspicionRaisedThisTurn = true;
					}
					state.isLewdActThisTurn = true;
				}
				num2++;
			}
			string arg = LangManager.T("cumshot.gauge_log");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			string text = $"{arg} {arg2}/100";
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text);
			}
		}

		[IteratorStateMachine(typeof(_003CPlayerMasturbateCumshotCoroutine_003Ed__174))]
		private IEnumerator PlayerMasturbateCumshotCoroutine(GameState state)
		{
			_003CPlayerMasturbateCumshotCoroutine_003Ed__174 obj = new _003CPlayerMasturbateCumshotCoroutine_003Ed__174(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.state = state;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private bool IsPussyInteraction(string commandId)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A36]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
			object obj = default;
			string text;
			string text2;
			if ((nint)obj > 919547676)
			{
				if ((long)obj > 2388831614L)
				{
					if ((long)obj == 3082622116L)
					{
						text = "touch.pussy_caress";
					}
					else if ((long)obj == 3184893988L)
					{
						text = "touch.dildo_torment";
					}
					else
					{
						if ((long)obj != 3850182086L)
						{
							goto IL_00ed;
						}
						text = "touch.pussy_lick";
					}
				}
				else
				{
					if ((nint)obj != 1737273655)
					{
						if ((long)obj != 2388831614L)
						{
							goto IL_00ed;
						}
						text2 = "touch.sex";
						goto IL_029d;
					}
					text = "order.pussy_masturbation";
				}
			}
			else
			{
				if ((nint)obj <= 430957990)
				{
					if ((nint)obj == 92499174)
					{
						text2 = "touch.pussy_caress_c";
						goto IL_029d;
					}
					if ((nint)obj == 430957990)
					{
						bool flag = commandId == "touch.vibe_attach";
						bool flag2 = !flag;
						return !flag2;
					}
					goto IL_00ed;
				}
				if ((nint)obj == 850195808)
				{
					text = "touch.vibe_torment";
				}
				else
				{
					if ((nint)obj != 919547676)
					{
						goto IL_00ed;
					}
					text = "touch.dildo_in";
				}
			}
			if (!(commandId == text))
			{
				goto IL_00ed;
			}
			goto IL_01fd;
			IL_01fd:
			return true;
			IL_029d:
			if (!(commandId == text2))
			{
				goto IL_00ed;
			}
			goto IL_01fd;
			IL_00ed:
			return false;
		}

		private void CheckPussyArousalLog(GameState state)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A37]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num;
			if (state.arousal < 30)
			{
				num = 0;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sbb eax,eax\"");
				Cpp2ILHelpers.NoteDecompilerIssue("Invalid numeric operand: \"pussy.soaked\"");
				num = 0 + 2;
			}
			if (num == state.lastPussyArousalBand)
			{
				return;
			}
			state.lastPussyArousalBand = num;
			string key;
			if (num == 0)
			{
				key = "pussy.dry";
			}
			else
			{
				bool flag = num != 1;
				key = "pussy.soaked";
				if (!flag)
				{
					key = "pussy.wet";
				}
			}
			string text = LangManager.T(key);
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text, 3);
			}
		}
	}
}
