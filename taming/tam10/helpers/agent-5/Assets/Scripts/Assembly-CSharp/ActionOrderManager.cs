using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;
using Debug = UnityEngine.Debug;

public class ActionOrderManager : MonoBehaviour
{
	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static Func<bool> _003C_003E9__77_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal bool _003CAnnounceUnlocks_003Eb__77_0()
		{
			if (ArinRequest.Instance == null)
			{
				return true;
			}
			return !ArinRequest.Instance.IsShowingResult;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass69_0
	{
		public ActionOrderManager _003C_003E4__this;

		public List<string> keys;

		public int rejectIndex;

		public int caughtIndex;

		public int leftoverActionCount;

		public string rageContext;

		internal void _003CConfirmRoutine_003Eb__0(int index, float duration)
		{
			string actionKey = keys[index];
			bool isRejectedAction = default;
			_003C_003E4__this.OnActionStarted(index, actionKey, duration, isRejectedAction);
		}

		internal void _003CConfirmRoutine_003Eb__1(int index, float duration)
		{
			string actionKey = keys[index];
			if (index == rejectIndex)
			{
			}
			bool isRejectedAction = default;
			_003C_003E4__this.OnActionStarted(index, actionKey, duration, isRejectedAction);
		}

		internal void _003CConfirmRoutine_003Eb__2()
		{
			IEnumerator routine = _003C_003E4__this.AfterSequenceRoutine(leftoverActionCount, rageContext, caughtIndex);
			Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass77_0
	{
		public KeyValuePair<string, int> pair;

		internal bool _003CAnnounceUnlocks_003Eb__1(MassageActionInfo a)
		{
			if (a == null)
			{
				return false;
			}
			// IL_001f loads pair.Value (this+0x18) and compares with a.number (sub; ceq 0)
			return a.number == pair.Value;
		}
	}

	[CompilerGenerated]
	private sealed class _003CAfterSequenceRoutine_003Ed__70 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public int caughtIndex;

		public ActionOrderManager _003C_003E4__this;

		public string rageContext;

		public int leftoverActionCount;

		private bool _003CwasRejected_003E5__2;

		private float _003CwaitDuration_003E5__3;

		private float _003CstartTime_003E5__4;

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
		public _003CAfterSequenceRoutine_003Ed__70(int _003C_003E1__state)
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
			//IL_017f: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_016b: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_070f: Expected I4, but got Obj
			//IL_0157: Expected I4, but got I8
			//IL_0048: Unknown result type (might be due to invalid IL or missing references)
			//IL_004d: Expected Obj, but got Unknown
			//IL_0102: Expected I4, but got I8
			//IL_029d: Expected VT, but got Ref
			//IL_029d: Expected I4, but got I8
			//IL_02b7: Expected Obj, but got I4
			//IL_02bf: Expected VT, but got Ref
			//IL_009b: Expected I4, but got I8
			//IL_043d: Expected VT, but got I4
			//IL_03c9: Expected Obj, but got I4
			//IL_00e0: Expected VT, but got Ref
			//IL_00e0: Expected I4, but got I8
			//IL_0484: Expected VT, but got I4
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			object obj4 = default;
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
							if ((nint)obj3 == 1)
							{
								bool flag2 = !_003CwasRejected_003E5__2;
								_003C_003E1__state = -1;
								if (!flag2)
								{
									if ((object)_003C_003E4__this == null)
									{
										goto IL_0701;
									}
									_003C_003E4__this.SetHighlight(-1, (Color?)(object)(&obj4));
								}
							}
							goto IL_00e5;
						}
						_003C_003E1__state = -1;
						goto IL_076e;
					}
					_003C_003E1__state = -1;
					goto IL_078d;
				}
				_003C_003E1__state = -1;
				goto IL_063f;
			}
			_003C_003E1__state = -1;
			if (caughtIndex < 0)
			{
				bool flag3 = rageContext == null;
				bool flag4 = !flag3;
				_003CwasRejected_003E5__2 = flag4;
				if (rageContext == null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502690");
					ArinRequest arinRequest = default;
					if ((object)arinRequest != null && arinRequest.WillJudge())
					{
						arinRequest.Judge();
					}
				}
				if (!_003CwasRejected_003E5__2)
				{
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0701;
					}
					_003C_003E4__this.SetHighlight(-1, (Color?)(object)(&obj4));
					bool flag5 = !_003CwasRejected_003E5__2;
					object obj5 = 0;
					Color? color = (Color?)(object)(&obj4);
					if (flag5)
					{
						goto IL_076e;
					}
				}
				if ((object)_003C_003E4__this != null)
				{
					float num = (float)leftoverActionCount * actionOrderManager.rejectWaitSecondsPerAction;
					_003CwaitDuration_003E5__3 = num;
					if (actionOrderManager.timeGaugeUI != null && leftoverActionCount > 0)
					{
						if ((object)actionOrderManager.timeGaugeUI == null)
						{
							goto IL_0701;
						}
						float num2 = actionOrderManager.actionCostSeconds / 60f;
						float minutes = num2 * (float)leftoverActionCount;
						actionOrderManager.timeGaugeUI.Drain(minutes, _003CwaitDuration_003E5__3);
						object obj5 = 0;
					}
					float time = Time.time;
					_003CstartTime_003E5__4 = time;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
					UnityEngine.Object obj6 = default;
					if (obj6 == null)
					{
						bool flag6 = actionOrderManager.gaugeUI != null;
						bool flag7 = !flag6;
						Color? color = (Color?)(object)0;
						if (!flag7)
						{
							if ((object)actionOrderManager.gaugeUI == null)
							{
								goto IL_0701;
							}
							actionOrderManager.gaugeUI.IncrementRage();
							color = (Color?)(object)0;
						}
						goto IL_078d;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
					RageReaction rageReaction = default;
					if ((object)rageReaction != null)
					{
						IEnumerator routine = rageReaction.Play(rageContext);
						Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
						_003C_003E2__current = coroutine;
						_003C_003E1__state = 2;
						return true;
					}
				}
			}
			else
			{
				if (!(SelfActions.Instance == null))
				{
					goto IL_00e5;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502810");
				UnityEngine.Object obj7 = default;
				if (!(obj7 != null))
				{
					goto IL_063f;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502810");
				SelfActions selfActions = default;
				if ((object)selfActions != null)
				{
					IEnumerator routine2 = selfActions.CaughtRoutine();
					if ((object)_003C_003E4__this != null)
					{
						Coroutine coroutine2 = _003C_003E4__this.StartCoroutine(routine2);
						_003C_003E2__current = coroutine2;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			goto IL_0701;
			IL_063f:
			if ((object)_003C_003E4__this != null)
			{
				goto IL_065e;
			}
			goto IL_0701;
			IL_078d:
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null && massageStateManager.State != null)
			{
				if (!massageStateManager.State.IsRageOver)
				{
					float time2 = Time.time;
					float num3 = time2 - _003CstartTime_003E5__4;
					float num4 = _003CwaitDuration_003E5__3 - num3;
					if (num4 > 0f)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(num4);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 3;
						return true;
					}
					goto IL_076e;
				}
				if ((object)_003C_003E4__this != null)
				{
					goto IL_065e;
				}
			}
			goto IL_0701;
			IL_0701:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_065e:
			_003C_003E4__this.EndSession(0f);
			goto IL_00e5;
			IL_076e:
			if ((object)_003C_003E4__this != null)
			{
				_003CShowAfterDelay_003Ed__75 routine3 = new _003CShowAfterDelay_003Ed__75(0)
				{
					_003C_003E1__state = 0,
					_003C_003E4__this = _003C_003E4__this
				};
				Coroutine coroutine3 = _003C_003E4__this.StartCoroutine(routine3);
				_003C_003E2__current = coroutine3;
				_003C_003E1__state = 4;
				return true;
			}
			goto IL_0701;
			IL_00e5:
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
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private sealed class _003CConfirmRoutine_003Ed__69 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ActionOrderManager _003C_003E4__this;

		public List<string> keys;

		public int rejectIndex;

		public int caughtIndex;

		public int leftoverActionCount;

		public string rageContext;

		private _003C_003Ec__DisplayClass69_0 _003C_003E8__1;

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
		public _003CConfirmRoutine_003Ed__69(int _003C_003E1__state)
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
			//IL_0143: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_04fb: Expected I4, but got Obj
			//IL_012f: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_011b: Expected I4, but got I8
			//IL_0048: Unknown result type (might be due to invalid IL or missing references)
			//IL_004d: Expected Obj, but got Unknown
			//IL_00b0: Expected I4, but got I8
			//IL_00e9: Expected I4, but got I8
			//IL_0093: Expected I4, but got I8
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			bool result;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (flag)
				{
					_003C_003E1__state = -1;
					goto IL_02f3;
				}
				object obj2 = obj - 1;
				if (flag)
				{
					_003C_003E1__state = -1;
					goto IL_052e;
				}
				object obj3 = obj2 - 1;
				if (!flag)
				{
					bool flag2 = (nint)obj3 != 1;
					result = false;
					if (!flag2)
					{
						_003C_003E1__state = -1;
						result = false;
					}
					goto IL_0524;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					IEnumerator enumerator = _003C_003E4__this.AfterSequenceRoutine(0, null, -1);
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 4;
					goto IL_0575;
				}
			}
			else
			{
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass69_0 obj4 = new _003C_003Ec__DisplayClass69_0();
				_003C_003E8__1 = obj4;
				_003C_003Ec__DisplayClass69_0 obj5 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					obj5._003C_003E4__this = _003C_003E4__this;
					_003C_003Ec__DisplayClass69_0 obj6 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj6.keys = keys;
						_003C_003Ec__DisplayClass69_0 obj7 = _003C_003E8__1;
						if (_003C_003E8__1 != null)
						{
							obj7.rejectIndex = rejectIndex;
							_003C_003Ec__DisplayClass69_0 obj8 = _003C_003E8__1;
							if (_003C_003E8__1 != null)
							{
								obj8.caughtIndex = caughtIndex;
								_003C_003Ec__DisplayClass69_0 obj9 = _003C_003E8__1;
								if (_003C_003E8__1 != null)
								{
									obj9.leftoverActionCount = leftoverActionCount;
									_003C_003Ec__DisplayClass69_0 obj10 = _003C_003E8__1;
									if (_003C_003E8__1 != null)
									{
										obj10.rageContext = rageContext;
										if ((object)_003C_003E4__this != null)
										{
											if (!(actionOrderManager.confirmDelay > 0f))
											{
												goto IL_02f3;
											}
											WaitForSeconds waitForSeconds = new WaitForSeconds(actionOrderManager.confirmDelay);
											_003C_003E2__current = waitForSeconds;
											_003C_003E1__state = 1;
											goto IL_0575;
										}
									}
								}
							}
						}
					}
				}
			}
			goto IL_04ed;
			IL_04ed:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0575:
			result = true;
			goto IL_0524;
			IL_0524:
			return result;
			IL_052e:
			if ((object)PartCondition.Instance != null)
			{
				PartCondition.Instance.BeginCombo();
			}
			if (!MRouteMassage.IsOn)
			{
				if ((object)_003C_003E4__this != null)
				{
					_003C_003Ec__DisplayClass69_0 obj11 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						Action<int, float> onActionStarted = (int index, float duration) =>
						{
							string actionKey = _003C_003E8__1.keys[index];
							if (index == _003C_003E8__1.rejectIndex)
							{
							}
							bool isRejectedAction = default;
							_003C_003E8__1._003C_003E4__this.OnActionStarted(index, actionKey, duration, isRejectedAction);
						};
						Action onFinished = () =>
						{
							IEnumerator routine = _003C_003E8__1._003C_003E4__this.AfterSequenceRoutine(_003C_003E8__1.leftoverActionCount, _003C_003E8__1.rageContext, _003C_003E8__1.caughtIndex);
							Coroutine coroutine = _003C_003E8__1._003C_003E4__this.StartCoroutine(routine);
						};
						if ((object)actionOrderManager.bodyPoseController != null)
						{
							bool allowFastForward = default;
							actionOrderManager.bodyPoseController.PlayActionSequence(obj11.keys, onActionStarted, onFinished, allowFastForward);
							result = false;
							goto IL_0524;
						}
					}
				}
			}
			else
			{
				_003C_003Ec__DisplayClass69_0 obj12 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					Action<int, float> onActionStarted2 = (int index, float duration) =>
					{
						string actionKey = _003C_003E8__1.keys[index];
						bool isRejectedAction = default;
						_003C_003E8__1._003C_003E4__this.OnActionStarted(index, actionKey, duration, isRejectedAction);
					};
					if ((object)MRouteMassage.Instance != null)
					{
						IEnumerator enumerator2 = MRouteMassage.Instance.PlaySequence(obj12.keys, onActionStarted2);
						_003C_003E2__current = enumerator2;
						_003C_003E1__state = 3;
						goto IL_0575;
					}
				}
			}
			goto IL_04ed;
			IL_02f3:
			if (ArinRequest.Instance == null)
			{
				goto IL_052e;
			}
			if ((object)ArinRequest.Instance != null)
			{
				ArinRequest._003CNagBeforeCombo_003Ed__103 obj13 = new ArinRequest._003CNagBeforeCombo_003Ed__103(0);
				if (obj13 != null)
				{
					obj13._003C_003E4__this = ArinRequest.Instance;
					_003C_003E2__current = obj13;
					_003C_003E1__state = 2;
					goto IL_0575;
				}
			}
			goto IL_04ed;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private sealed class _003CEndSessionRoutine_003Ed__81 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public float delay;

		public ActionOrderManager _003C_003E4__this;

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
		public _003CEndSessionRoutine_003Ed__81(int _003C_003E1__state)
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
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (delay > 0f)
				{
					_003C_003E2__current = new WaitForSeconds(delay);
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			else
			{
				return false;
			}
			if (MassageEnding.Instance != null)
			{
				MassageEnding.Instance.Play();
			}
			else if (actionOrderManager.uiManager != null)
			{
				actionOrderManager.uiManager.FinishSession();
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
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private sealed class _003CEnterSMNowRoutine_003Ed__79 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ActionOrderManager _003C_003E4__this;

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
		public _003CEnterSMNowRoutine_003Ed__79(int _003C_003E1__state)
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
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (SMMassage.Instance != null)
				{
					IEnumerator routine = SMMassage.Instance.EnterRoutine();
					if (_003C_003E4__this != null)
					{
						_003C_003E2__current = _003C_003E4__this.StartCoroutine(routine);
						_003C_003E1__state = 1;
						return true;
					}
				}
				return false;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				SMMassage sMMassage = SMMassage.Instance;
				if (sMMassage != null && !sMMassage.IsActive && _003C_003E4__this != null)
				{
					_003C_003E4__this.RestoreControls();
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
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private sealed class _003CFadeBackgroundRoutine_003Ed__74 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ActionOrderManager _003C_003E4__this;

		public int index;

		public float targetAlpha;

		private Image _003Cimage_003E5__2;

		private float _003Cstart_003E5__3;

		private float _003Ctimer_003E5__4;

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
		public _003CFadeBackgroundRoutine_003Ed__74(int _003C_003E1__state)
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
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Cimage_003E5__2 = actionOrderManager.orderBackgrounds[index];
				_003Cstart_003E5__3 = _003Cimage_003E5__2.color.a;
				_003Ctimer_003E5__4 = 0f;
			}
			else if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			else
			{
				return false;
			}
			while (actionOrderManager.highlightFadeDuration > _003Ctimer_003E5__4)
			{
				_003Ctimer_003E5__4 += Time.deltaTime;
				// HYPOTHESIS: Cpp2IL elided the Color handed to Graphic.set_color;
				// inferred alpha Lerp(start, targetAlpha, Clamp01(timer / duration)).
				Color color = _003Cimage_003E5__2.color;
				float num = Mathf.Clamp01(_003Ctimer_003E5__4 / actionOrderManager.highlightFadeDuration);
				color.a = Mathf.Lerp(_003Cstart_003E5__3, targetAlpha, num);
				_003Cimage_003E5__2.color = color;
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			// HYPOTHESIS: elided Color assignment to final targetAlpha.
			Color color2 = _003Cimage_003E5__2.color;
			color2.a = targetAlpha;
			_003Cimage_003E5__2.color = color2;
			actionOrderManager.backgroundFadeRoutines[index] = null;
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
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private sealed class _003CShowAfterDelay_003Ed__75 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ActionOrderManager _003C_003E4__this;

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
		public _003CShowAfterDelay_003Ed__75(int _003C_003E1__state)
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
			//IL_00a2: Expected I4, but got I8
			//IL_02d2: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_008e: Expected I4, but got I8
			//IL_0052: Expected I4, but got I8
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj == 1)
					{
						_003C_003E1__state = -1;
						SMMassage sMMassage = SMMassage.Instance;
						if ((object)SMMassage.Instance == null)
						{
							goto IL_02c4;
						}
						if (!sMMassage.IsActive)
						{
							goto IL_01e4;
						}
					}
					return false;
				}
				_003C_003E1__state = -1;
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null)
				{
					goto IL_02c4;
				}
				if (actionOrderManager.confirmDelay > 0f)
				{
					WaitForSeconds waitForSeconds = new WaitForSeconds(actionOrderManager.confirmDelay);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
			}
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null && massageStateManager.State != null)
			{
				bool isSessionOver = massageStateManager.State.IsSessionOver;
				if ((object)_003C_003E4__this != null)
				{
					if (isSessionOver)
					{
						_003C_003E4__this.EndSession(0f);
						return false;
					}
					_003C_003E4__this.ClearOrderTexts();
					if (SMMassage.Instance == null)
					{
						Debug.LogWarning("[SMMassage] No SMMassage component in the scene");
					}
					if (!(SMMassage.Instance != null))
					{
						goto IL_0203;
					}
					if ((object)SMMassage.Instance != null)
					{
						if (!SMMassage.Instance.ShouldEnter())
						{
							goto IL_01e4;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
						SMMassage sMMassage2 = default;
						if ((object)sMMassage2 != null)
						{
							IEnumerator routine = sMMassage2.EnterRoutine();
							Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
							_003C_003E2__current = coroutine;
							_003C_003E1__state = 2;
							return true;
						}
					}
				}
			}
			goto IL_02c4;
			IL_02c4:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0203:
			_003C_003E4__this.RestoreControls();
			return false;
			IL_01e4:
			if ((object)_003C_003E4__this != null)
			{
				goto IL_0203;
			}
			goto IL_02c4;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
		}
	}

	private const int MaxOrder = 6;

	[Header("Order1 ~ Order6 In Order")]
	[SerializeField]
	private LocalizedText[] orderTexts;

	[SerializeField]
	private Image[] orderBackgrounds;

	[Header("Buttons")]
	[SerializeField]
	private Button reloadButton;

	[SerializeField]
	private Button confirmButton;

	[Header("script")]
	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private UIManager uiManager;

	[SerializeField]
	private TimeGaugeUI timeGaugeUI;

	[SerializeField]
	private MassageGaugeUI gaugeUI;

	[Header("Confirm")]
	[SerializeField]
	private float confirmDelay;

	[Header("Time Cost")]
	[SerializeField]
	public float actionCostSeconds;

	[Header("Rejection")]
	[SerializeField]
	private Text rejectChanceText;

	[SerializeField]
	private float rejectWaitSecondsPerAction;

	[SerializeField]
	private Color rejectHighlightColor;

	[Header("Rejection Chance Color")]
	[SerializeField]
	private Color rejectChanceSafeColor;

	[SerializeField]
	private Color rejectChanceWarningColor;

	[SerializeField]
	private float rejectChanceWarningThreshold;

	[SerializeField]
	private float rejectChanceDangerThreshold;

	[Header("Order BG Fade")]
	[SerializeField]
	private Color defaultHighlightColor;

	[SerializeField]
	private float highlightFadeDuration;

	[Header("Slot Intensity Number")]
	[SerializeField]
	private int slotLevelFontSize;

	[Tooltip("From the slot's top-right corner")]
	[SerializeField]
	private Vector2 slotLevelOffset;

	private readonly List<string> selectedKeys;

	private Color[] orderTextColors;

	private Text[] slotLevels;

	private readonly Coroutine[] backgroundFadeRoutines;

	private bool isEnding;

	private float comboStartTime;

	private int highlightedIndex;

	[CompilerGenerated]
	private static Action m_SelectionChanged;

	public static ActionOrderManager Instance { get; private set; }

	public bool IsConfirming { get; private set; }

	private float ActionCostMinutes => actionCostSeconds / 60f;

	public float ActionCostSeconds => actionCostSeconds;

	public int SelectedCount => selectedKeys.Count;

	public bool IsRejectChanceShown
	{
		get
		{
			if (rejectChanceText != null)
			{
				return rejectChanceText.gameObject.activeInHierarchy;
			}
			return false;
		}
	}

	public bool IsFull => selectedKeys.Count >= 6;

	public RectTransform ConfirmRect
	{
		get
		{
			if (confirmButton != null)
			{
				return confirmButton.transform as RectTransform;
			}
			return null;
		}
	}

	private static bool IsRageTalking
	{
		get
		{
			if (RageReaction.Instance != null)
			{
				return RageReaction.Instance.IsPlaying;
			}
			return false;
		}
	}

	public static event Action SelectionChanged
	{
		[CompilerGenerated]
		add
		{
			Action action = m_SelectionChanged;
			Action action2;
			do
			{
				action2 = action;
				Action value2 = (Action)Delegate.Combine(action2, value);
				action = System.Threading.Interlocked.CompareExchange(ref m_SelectionChanged, value2, action2);
			}
			while ((object)action != (object)action2);
		}
		[CompilerGenerated]
		remove
		{
			Action action = m_SelectionChanged;
			Action action2;
			do
			{
				action2 = action;
				Action value2 = (Action)Delegate.Remove(action2, value);
				action = System.Threading.Interlocked.CompareExchange(ref m_SelectionChanged, value2, action2);
			}
			while ((object)action != (object)action2);
		}
	}

	public List<RectTransform> GetSlotRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		foreach (LocalizedText orderText in orderTexts)
		{
			if (orderText != null)
			{
				Transform parent = orderText.transform.parent;
				if (parent != null)
				{
					list.Add(parent as RectTransform);
				}
			}
		}
		if (rejectChanceText != null)
		{
			list.Add(rejectChanceText.rectTransform);
		}
		if (reloadButton != null)
		{
			list.Add(reloadButton.transform as RectTransform);
		}
		return list;
	}

	public LocalizedText GetOrderText(int index)
	{
		if (index < 0 || orderTexts == null || index >= orderTexts.Length)
		{
			return null;
		}
		return orderTexts[index];
	}

	public Image GetOrderBackground(int index)
	{
		if (index < 0 || orderBackgrounds == null || index >= orderBackgrounds.Length)
		{
			return null;
		}
		return orderBackgrounds[index];
	}

	public void SetBusy(bool busy)
	{
		IsConfirming = busy;
		if (SleepCutController.Instance != null)
		{
			SleepCutController.Instance.Refresh(restoreTargets: false);
		}
	}

	public void SetComboButtonsVisible(bool visible)
	{
		if (reloadButton != null)
		{
			reloadButton.gameObject.SetActive(visible);
		}
		if (confirmButton != null)
		{
			confirmButton.gameObject.SetActive(visible);
		}
	}

	public List<string> GetSelectedParts()
	{
		List<string> list = new List<string>();
		foreach (MassageActionInfo info in GetInfos(selectedKeys))
		{
			list.Add(info.part);
		}
		return list;
	}

	private void Awake()
	{
		Instance = this;
		orderTextColors = new Color[orderTexts.Length];
		slotLevels = new Text[orderTexts.Length];
		for (int i = 0; i < orderTexts.Length; i++)
		{
			LocalizedText orderText = orderTexts[i];
			if (orderText != null)
			{
				Text component = orderText.GetComponent<Text>();
				if (component != null)
				{
					orderTextColors[i] = component.color;
				}
				Transform parent = orderText.transform.parent;
				if (parent != null && parent.GetComponent<OrderSlotDrag>() == null)
				{
					parent.gameObject.AddComponent<OrderSlotDrag>().index = i;
				}
				if (parent != null && component != null)
				{
					slotLevels[i] = CreateSlotLevel(parent, component.font);
				}
			}
		}
		if (rejectChanceText != null && rejectChanceText.TryGetComponent<LocalizedText>(out LocalizedText localizedText))
		{
			UnityEngine.Object.Destroy(localizedText);
		}
		UpdateButtonStates();
		RefreshRejectChance();
		LanguageManager.OnLanguageChanged += RefreshRejectChance;
		if (UnityEngine.Object.FindFirstObjectByType<ArinRequest>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<ArinRequest>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<ArinIdleTalk>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<ArinIdleTalk>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<PoseChangeTalk>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<PoseChangeTalk>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<MassageTutorial>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<MassageTutorial>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<SRouteMassage>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<SRouteMassage>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<MRouteMassage>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<MRouteMassage>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<S1Massage>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<S1Massage>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<M1Massage>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<M1Massage>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<SelfActions>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<SelfActions>();
		}
		if (UnityEngine.Object.FindFirstObjectByType<ArinMood>(FindObjectsInactive.Include) == null)
		{
			gameObject.AddComponent<ArinMood>();
		}
	}

	private void OnDestroy()
	{
		Action value = RefreshRejectChance;
		LanguageManager.OnLanguageChanged -= value;
		if (Instance == this)
		{
			Instance = null;
		}
	}

	public void SelectAction(string actionKey)
	{
		if (SRouteMassage.IsOn)
		{
			SRouteMassage.Instance.OnPick(actionKey);
			return;
		}
		List<string> list = selectedKeys;
		if (list.Count >= 6 || IsRageTalking)
		{
			return;
		}
		if (timeGaugeUI != null)
		{
			float minutes = actionCostSeconds / 60f;
			timeGaugeUI.Reserve(minutes);
		}
		selectedKeys.Add(actionKey);
		List<string> list2 = selectedKeys;
		LocalizedText[] array = orderTexts;
		int index = list2.Count - 1;
		if (array[index] != null)
		{
			LocalizedText[] array2 = orderTexts;
			int index2 = list2.Count - 1;
			string newKey = "action_" + actionKey;
			array2[index2].SetKey(newKey);
		}
		RefreshJumpColors();
		UpdateButtonStates();
		RefreshRejectChance();
		List<string> list3 = selectedKeys;
		if (list3.Count >= 6)
		{
			if (bodyPoseController != null)
			{
				bodyPoseController.HideCurrentTargets();
			}
			if (ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
		}
	}

	public void Reload()
	{
		if (!MassageTutorial.IsGuiding)
		{
			ResetSelectionState();
			ClearOrderTexts();
			SetHighlight(-1, null);
			if (bodyPoseController != null)
			{
				bodyPoseController.ShowCurrentTargets(0f);
			}
		}
	}

	public void Confirm()
	{
		if (IsRageTalking)
		{
			return;
		}
		List<string> playableKeys = GetPlayableKeys();
		if (playableKeys.Count == 0)
		{
			ResetSelectionState();
			ClearOrderTexts();
			SetHighlight(-1, null);
			return;
		}
		List<MassageActionInfo> infos = GetInfos(playableKeys);
		List<string> list = new List<string>(playableKeys);
		List<int> list2 = MassageIndices(infos);
		List<MassageActionInfo> actions = list2.ConvertAll((int i) => infos[i]);
		MassageStateManager stateManager = MassageStateManager.Instance;
		List<MassageActionInfo> awakeActions = MassageRejection.GetAwakeActions(actions, stateManager.State, out var awakeIndex);
		int rejectIndex = -1;
		int leftoverActionCount = 0;
		string rageContext = null;
		List<string> keys = list;
		if (awakeActions.Count > 0 && !MassageTutorial.SuppressRejection && !MRouteMassage.IsOn)
		{
			float percent = MassageRejection.GetPercent(awakeActions, MassageStateManager.Instance.State);
			float roll = UnityEngine.Random.Range(0f, 100f);
			if (percent > roll)
			{
				int rejectionIndex = MassageRejection.GetRejectionIndex(awakeActions);
				int index = rejectionIndex + awakeIndex;
				int infoIndex = list2[index];
				int count = infoIndex + 1;
				List<string> range = playableKeys.GetRange(0, count);
				leftoverActionCount = playableKeys.Count - range.Count;
				MassageActionInfo massageActionInfo = infos[infoIndex];
				string massageContext = RageReaction.GetMassageContext(massageActionInfo.part);
				RageReaction.RejectedPart = infos[infoIndex].part;
				string arg = range[range.Count - 1];
				string message = string.Format("[ActionOrder] Rejected at {0} (chance was {1:0.0}%), {2} skipped", arg, percent, leftoverActionCount);
				Debug.Log(message);
				rejectIndex = infoIndex;
				rageContext = massageContext;
				keys = range;
			}
		}
		int caughtIndex = -1;
		string rageContext2 = rageContext;
		if (SelfActions.Instance != null)
		{
			int num = SelfActions.Instance.PlanCombo(infos);
			if (num >= 0 && (rejectIndex < 0 || num < rejectIndex))
			{
				int count2 = num + 1;
				List<string> range2 = playableKeys.GetRange(0, count2);
				leftoverActionCount = playableKeys.Count - range2.Count;
				string arg2 = playableKeys[num];
				string message2 = string.Format("[ActionOrder] Caught at {0}, {1} skipped", arg2, leftoverActionCount);
				Debug.Log(message2);
				caughtIndex = num;
				rejectIndex = -1;
				keys = range2;
				rageContext2 = null;
			}
		}
		string text = string.Join(" -> ", keys);
		string message3 = "[ActionOrder] Confirmed: " + text;
		Debug.Log(message3);
		if ((object)SelfActions.Instance != null)
		{
			SelfActions.Instance.SetComboKeys(keys);
		}
		if (bodyPoseController != null)
		{
			if (timeGaugeUI != null)
			{
				float minutesEach = actionCostSeconds / 60f;
				float total = minutesEach * (float)playableKeys.Count;
				timeGaugeUI.Commit(total);
			}
			bodyPoseController.HideCurrentTargets();
			if (ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
			if (uiManager != null)
			{
				uiManager.SetNextButtonLocked(true);
			}
			IsConfirming = true;
			if ((object)SleepCutController.Instance != null)
			{
				SleepCutController.Instance.Refresh();
			}
			MassageState state = MassageStateManager.Instance.State;
			comboStartTime = state.time;
			if ((object)ArinRequest.Instance != null)
			{
				ArinRequest.Instance.BeginCombo();
			}
			StartCoroutine(ConfirmRoutine(keys, leftoverActionCount, rejectIndex, rageContext2, caughtIndex));
		}
		ResetSelectionState();
	}

	private List<string> GetPlayableKeys()
	{
		int count;
		if (timeGaugeUI != null)
		{
			float minutesEach = actionCostSeconds / 60f;
			count = timeGaugeUI.CountAffordable(minutesEach, selectedKeys.Count);
		}
		else
		{
			count = selectedKeys.Count;
		}
		return selectedKeys.GetRange(0, count);
	}

	private List<MassageActionInfo> GetInfos(List<string> keys)
	{
		List<MassageActionInfo> list = new List<MassageActionInfo>();
		if (bodyPoseController != null)
		{
			string currentPosePath = bodyPoseController.CurrentPosePath;
			foreach (string key in keys)
			{
				MassageActionInfo massageActionInfo = MassageActionTable.Find(currentPosePath, key);
				if (massageActionInfo != null)
				{
					list.Add(massageActionInfo);
				}
			}
		}
		return list;
	}

	private static List<int> MassageIndices(List<MassageActionInfo> infos)
	{
		List<int> list = new List<int>();
		for (int i = 0; i < infos.Count; i++)
		{
			MassageActionInfo massageActionInfo = infos[i];
			if (massageActionInfo == null)
			{
				break;
			}
			if (!massageActionInfo.IsSelf)
			{
				list.Add(i);
			}
		}
		return list;
	}

	private void RefreshRejectChance()
	{
		List<string> list = selectedKeys;
		bool flag = list.Count == 0;
		bool flag2;
		List<MassageActionInfo> allInfos;
		if (list.Count <= 0)
		{
			allInfos = null;
			flag2 = false;
		}
		else
		{
			flag2 = !MRouteMassage.IsOn;
			allInfos = null;
			if (!flag)
			{
				List<string> playableKeys = GetPlayableKeys();
				List<MassageActionInfo> infos = GetInfos(playableKeys);
				allInfos = infos;
			}
		}
		if ((object)SelfActions.Instance != null)
		{
			SelfActions.Instance.RefreshDetectChance(allInfos);
		}
		if (rejectChanceText == null)
		{
			return;
		}
		GameObject gameObject = rejectChanceText.gameObject;
		gameObject.SetActive(flag2);
		if (!flag2)
		{
			return;
		}
		List<int> list2 = MassageIndices(allInfos);
		List<MassageActionInfo> actions = list2.ConvertAll((int i) => allInfos[i]);
		MassageStateManager stateManager = MassageStateManager.Instance;
		List<MassageActionInfo> awakeActions = MassageRejection.GetAwakeActions(actions, stateManager.State, out var awakeIndex);
		float percent;
		if (awakeActions.Count == 0)
		{
			percent = 0f;
		}
		else
		{
			MassageStateManager stateManager2 = MassageStateManager.Instance;
			percent = MassageRejection.GetPercent(awakeActions, stateManager2.State);
		}
		string text = LanguageManager.GetText("reject_chance_label");
		// HYPOTHESIS: recovered IL lost the call @1803EDE40 feeding the boxed {1} argument; Mathf.RoundToInt(percent) is the best-fit integer conversion for the "{0} : {1}%" label.
		string text2 = string.Format("{0} : {1}%", text, Mathf.RoundToInt(percent));
		rejectChanceText.text = text2;
		// HYPOTHESIS: recovered IL keeps the three branch conditions but lost the Color assignments feeding set_color; safe/warning fields and Color.red mapped by field names and threshold order.
		Color color;
		if (percent < rejectChanceDangerThreshold)
		{
			if (percent < rejectChanceWarningThreshold)
			{
				color = rejectChanceSafeColor;
			}
			else
			{
				color = rejectChanceWarningColor;
			}
		}
		else
		{
			color = Color.red;
		}
		rejectChanceText.color = color;
		Font currentFont = LanguageManager.GetCurrentFont();
		if (currentFont != null)
		{
			rejectChanceText.font = currentFont;
		}
	}

	[IteratorStateMachine(typeof(_003CConfirmRoutine_003Ed__69))]
	private IEnumerator ConfirmRoutine(List<string> keys, int leftoverActionCount, int rejectIndex, string rageContext, int caughtIndex)
	{
		_003CConfirmRoutine_003Ed__69 obj = new _003CConfirmRoutine_003Ed__69(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.keys = keys;
		string rageContext2 = default;
		obj.rageContext = rageContext2;
		obj.leftoverActionCount = leftoverActionCount;
		obj.rejectIndex = rejectIndex;
		int caughtIndex2 = default;
		obj.caughtIndex = caughtIndex2;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CAfterSequenceRoutine_003Ed__70))]
	private IEnumerator AfterSequenceRoutine(int leftoverActionCount, string rageContext, int caughtIndex = -1)
	{
		_003CAfterSequenceRoutine_003Ed__70 obj = new _003CAfterSequenceRoutine_003Ed__70(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.leftoverActionCount = leftoverActionCount;
		obj.rageContext = rageContext;
		obj.caughtIndex = caughtIndex;
		return obj;
	}

	private void OnActionStarted(int index, string actionKey, float duration, bool isRejectedAction)
	{
		float scale = PlaybackSpeedButton.Scale;
		float duration2 = duration / scale;
		Color? color = null;
		if (isRejectedAction)
		{
			color = rejectHighlightColor;
		}
		SetHighlight(index, color);
		int actionNumber = index + 1;
		float costMinutes = actionCostSeconds / 60f;
		float num2 = costMinutes * (float)actionNumber;
		float num3 = comboStartTime - num2;
		if (0f > num3)
		{
			// The recovered branch body is empty: the condition jumps to the
			// merge point on both outcomes and no observable call survives.
		}
		if (timeGaugeUI != null)
		{
			timeGaugeUI.Drain(actionCostSeconds / 60f, duration2);
		}
		string currentPosePath = bodyPoseController.CurrentPosePath;
		MassageActionInfo massageActionInfo = MassageActionTable.Find(currentPosePath, actionKey);
		if (massageActionInfo == null)
		{
			return;
		}
		if (!massageActionInfo.IsSelf)
		{
			string actionKeyForCondition = actionKey;
			if (!isRejectedAction)
			{
				MassageProgress.AddExp(massageActionInfo.part, massageActionInfo.number);
				HStatus.OnMassageTouch(massageActionInfo.pose, massageActionInfo.key, massageActionInfo.part);
			}
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			massageState.actionsDone++;
			if (isRejectedAction)
			{
				massageState.actionsRejected++;
			}
			bool flag4 = MassageState.IsDozingOrAsleep(massageState.relaxation);
			bool flag5;
			string idleName;
			if (flag4)
			{
				idleName = MassageState.GetIdleAnimationName(massageState, 0f);
				flag5 = flag4;
			}
			else
			{
				flag5 = false;
				idleName = null;
			}
			bool startsPain = false;
			if (!isRejectedAction && PartCondition.Instance != null)
			{
				startsPain = PartCondition.Instance.WillStartPain(massageActionInfo.pose, actionKeyForCondition, massageActionInfo.part);
			}
			MassageLevelEffects.Apply(massageState, massageActionInfo.level, massageActionInfo.part, startsPain);
			if (PartCondition.Instance != null)
			{
				float timeAtActionEnd = massageState.time - actionCostSeconds / 60f;
				PartCondition.Instance.OnActionStarted(massageActionInfo.pose, actionKeyForCondition, massageActionInfo.part, isRejectedAction, timeAtActionEnd);
			}
			if (!isRejectedAction && ArinMood.Instance != null)
			{
				MassageState state = MassageStateManager.Instance.State;
				state.recentLevels.Add(massageActionInfo.level);
				while (state.recentLevels.Count > ArinMood.Instance.window)
				{
					MassageStateManager.Instance.State.recentLevels.RemoveAt(0);
				}
				ArinMood.Instance.Refresh();
			}
			ArinRequest arinRequest = ArinRequest.Instance;
			if (arinRequest != null)
			{
				if (arinRequest.inCombo && isRejectedAction)
				{
					arinRequest.comboRejected = true;
				}
				if (arinRequest.inCombo && !isRejectedAction)
				{
					string part = massageActionInfo.part;
					ArinRequest.Entry entry = arinRequest.entries.Find((ArinRequest.Entry e) => e.part == part);
					if (entry != null)
					{
						entry.played++;
					}
				}
			}
			if (gaugeUI != null)
			{
				gaugeUI.RefreshAll(immediate: false, duration2);
			}
			bodyPoseController.ApplyArousalBody();
			massageState.lastActionRejected = isRejectedAction;
			massageState.sulkingAfterIgnoredOrder = false;
			if (!flag5)
			{
				bodyPoseController.RefreshComfortIdle();
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				int reactionCategory = MassageLevelEffects.GetReactionCategory(massageActionInfo.level, isRejectedAction, nowPlayer.affection, massageState.arousal);
				bool pain = PartCondition.Instance != null && (PartCondition.Instance.PainStartedThisAction || PartCondition.Instance.PainContinuedThisAction);
				bodyPoseController.PlayFaceReaction(actionKey, reactionCategory, pain);
			}
			else
			{
				bodyPoseController.PlayFaceSleepyHold(actionKey, idleName);
			}
		}
		else
		{
			MassageStateManager massageStateManager5 = MassageStateManager.Instance;
			MassageState massageState5 = massageStateManager5.State;
			massageState5.actionsDone++;
			if (isRejectedAction)
			{
				massageState5.actionsRejected++;
			}
			if (SelfActions.Instance != null)
			{
				float num5 = SelfActions.Instance.OnActionStarted(massageActionInfo, index, duration2);
				duration2 = num5;
			}
			if (gaugeUI != null)
			{
				gaugeUI.RefreshAll(immediate: false, duration2);
			}
		}
	}

	private void SetHighlight(int index, Color? color = null)
	{
		FadeBackground(highlightedIndex, 0f);
		highlightedIndex = index;
		FadeBackground(index, 1f, color);
	}

	private void FadeBackground(int index, float targetAlpha, Color? color = null)
	{
		if (index < 0)
		{
			return;
		}
		Image[] array = orderBackgrounds;
		if (index < array.Length && array[index] != null)
		{
			Coroutine[] array2 = backgroundFadeRoutines;
			if (array2[index] != null)
			{
				StopCoroutine(array2[index]);
			}
			if (color.HasValue)
			{
				// Recovered IL keeps the highlight RGB and the existing image alpha;
				// the exact Color constructor operands were lost by Cpp2IL, so the
				// residual (value.r/g/b, current alpha) form is a reconstruction.
				Color value = color.Value;
				Color color2 = orderBackgrounds[index].color;
				orderBackgrounds[index].color = new Color(value.r, value.g, value.b, color2.a);
			}
			backgroundFadeRoutines[index] = StartCoroutine(FadeBackgroundRoutine(index, targetAlpha));
		}
	}

	[IteratorStateMachine(typeof(_003CFadeBackgroundRoutine_003Ed__74))]
	private IEnumerator FadeBackgroundRoutine(int index, float targetAlpha)
	{
		_003CFadeBackgroundRoutine_003Ed__74 obj = new _003CFadeBackgroundRoutine_003Ed__74(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.targetAlpha = targetAlpha;
		obj.index = index;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CShowAfterDelay_003Ed__75))]
	private IEnumerator ShowAfterDelay()
	{
		_003CShowAfterDelay_003Ed__75 obj = new _003CShowAfterDelay_003Ed__75(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	public void RestoreControls()
	{
		AnnounceUnlocks();
		bodyPoseController.ShowCurrentTargets();
		if (uiManager != null)
		{
			uiManager.SetNextButtonLocked(locked: false);
		}
		IsConfirming = false;
		if ((object)SleepCutController.Instance != null)
		{
			SleepCutController.Instance.Refresh();
		}
		if ((object)ArinRequest.Instance != null)
		{
			ArinRequest.Instance.OnControlsRestored();
		}
	}

	public void AnnounceUnlocks()
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if (massageStateManager == null || massageStateManager.State == null)
		{
			return;
		}
		List<KeyValuePair<string, int>> list = massageStateManager.State.ApplyLevelUps();
		if (list == null || list.Count == 0)
		{
			return;
		}
		List<string> list2 = new List<string>();
		List<string> list3 = new List<string>();
		if (bodyPoseController == null)
		{
			return;
		}
		string currentPosePath = bodyPoseController.CurrentPosePath;
		foreach (KeyValuePair<string, int> pair in list)
		{
			string text = LanguageManager.GetText("part_" + pair.Key);
			string item = $"{text} Lv{pair.Value}";
			List<MassageActionInfo> actions = MassageActionTable.GetActions(currentPosePath, pair.Key);
			MassageActionInfo massageActionInfo = actions.Find((MassageActionInfo a) => a != null && a.number == pair.Value);
			if (massageActionInfo != null && massageActionInfo.DemoLocked)
			{
				list3.Add(item);
			}
			else
			{
				list2.Add(item);
			}
		}
		if (MassageTutorial.IsGuiding)
		{
			return;
		}
		string text2 = LanguageManager.GetText("list_separator");
		List<string> list4 = new List<string>();
		if (list2.Count > 0)
		{
			string text3 = LanguageManager.GetText("unlock_toast");
			string arg = string.Join(text2, list2);
			list4.Add(string.Format(text3, arg));
		}
		if (list3.Count > 0)
		{
			string text4 = LanguageManager.GetText("unlock_toast_demo");
			string arg2 = string.Join(text2, list3);
			list4.Add(string.Format(text4, arg2));
		}
		TipToast instance = TipToast.Instance;
		if (instance != null)
		{
			instance.ShowTextWhen(string.Join("\n", list4), () => ArinRequest.Instance == null || !ArinRequest.Instance.IsShowingResult);
		}
	}

	public void TryEnterSMNow()
	{
		if (IsConfirming || isEnding || IsRageTalking || SMMassage.Instance == null)
		{
			return;
		}
		// IL_0060/006f: unresolved getter @1805027D0 resolves to SMMassage.Instance (same receiver type as ShouldEnter).
		if (SMMassage.Instance.ShouldEnter())
		{
			IsConfirming = true;
			ClearSelection();
			if (bodyPoseController != null)
			{
				bodyPoseController.HideCurrentTargets();
			}
			// IL_00ee/0124: unresolved getter @180502610 resolves to ActionListPanel.Instance (same backing field as EndSession IL_0082).
			if (ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
			if (uiManager != null)
			{
				uiManager.SetNextButtonLocked(locked: true);
			}
			// IL_01a8/01cf: unresolved getter @180502850 resolves to SleepCutController.Instance; Refresh arg is true (IL_01d3 ldc.i4 1).
			if (SleepCutController.Instance != null)
			{
				SleepCutController.Instance.Refresh(true);
			}
			_003CEnterSMNowRoutine_003Ed__79 obj = new _003CEnterSMNowRoutine_003Ed__79(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			StartCoroutine(obj);
		}
	}

	[IteratorStateMachine(typeof(_003CEnterSMNowRoutine_003Ed__79))]
	private IEnumerator EnterSMNowRoutine()
	{
		_003CEnterSMNowRoutine_003Ed__79 obj = new _003CEnterSMNowRoutine_003Ed__79(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	public void EndSession(float delay)
	{
		if (!isEnding)
		{
			isEnding = true;
			IsConfirming = true;
			ResetSelectionState();
			ClearOrderTexts();
			SetHighlight(-1, null);
			if (bodyPoseController != null)
			{
				bodyPoseController.HideCurrentTargets();
			}
			if (ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
			if (uiManager != null)
			{
				uiManager.SetNextButtonLocked(locked: true);
			}
			if (SleepCutController.Instance != null)
			{
				SleepCutController.Instance.Refresh(true);
			}
			_003CEndSessionRoutine_003Ed__81 obj2 = new _003CEndSessionRoutine_003Ed__81(0);
			obj2._003C_003E1__state = 0;
			obj2._003C_003E4__this = this;
			obj2.delay = delay;
			Coroutine coroutine = StartCoroutine(obj2);
		}
	}

	[IteratorStateMachine(typeof(_003CEndSessionRoutine_003Ed__81))]
	private IEnumerator EndSessionRoutine(float delay)
	{
		_003CEndSessionRoutine_003Ed__81 obj = new _003CEndSessionRoutine_003Ed__81(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.delay = delay;
		return obj;
	}

	public void ClearSelection()
	{
		ResetSelectionState();
		ClearOrderTexts();
		SetHighlight(-1, null);
	}

	private void ResetSelectionState()
	{
		selectedKeys.Clear();
		if (timeGaugeUI != null)
		{
			timeGaugeUI.ClearPreview();
		}
		UpdateButtonStates();
		RefreshRejectChance();
	}

	private void ClearOrderTexts()
	{
		for (int i = 0; i < orderTexts.Length; i++)
		{
			if (orderTexts[i] != null)
			{
				orderTexts[i].SetKey("", "");
			}
		}
		RefreshJumpColors();
	}

	private void RefreshJumpColors()
	{
		if (orderTextColors == null || SRouteMassage.IsOn)
		{
			return;
		}
		// IL_001c-004c: GetInfos(selectedKeys) is stored in display-class field infos and passed to MassageIndices.
		List<MassageActionInfo> infos = GetInfos(selectedKeys);
		List<int> list = MassageIndices(infos);
		// IL_0055-007b: ConvertAll((int i) => infos[i]); b__0 (IL_0005-001c) returns infos.get_Item(i).
		List<MassageActionInfo> actions = list.ConvertAll((int i) => infos[i]);
		for (int i = 0; i < orderTexts.Length; i++)
		{
			// IL_00a9-0124: (orderTexts[i] != null ? orderTexts[i].GetComponent<Text>() : null); skip if null (IL_0129-0140).
			Text text = ((orderTexts[i] != null) ? orderTexts[i].GetComponent<Text>() : null);
			if (text == null)
			{
				continue;
			}
			// IL_0145-0152: list.IndexOf(i).
			int num = list.IndexOf(i);
			Color color;
			if (!MRouteMassage.IsOn && num >= 0 && MassageRejection.IsJump(actions, num))
			{
				color = rejectHighlightColor;
			}
			else
			{
				// HYPOTHESIS (index only): IL_01c8-0202 loads orderTextColors and elides the element address/load
				// ("Unmanaged memory load: [v297 @ ... Color[] ...]"). Index i is inferred from the identical
				// damaged access pattern in the orderTextColors initializer (IL_02c9-032c, orderTextColors[i] = color).
				color = orderTextColors[i];
			}
			text.color = color;
			// IL_0219-0262: if (slotLevels != null) slotLevels[i] else null, then skip if null.
			Text text2 = ((slotLevels != null) ? slotLevels[i] : null);
			if (text2 == null)
			{
				continue;
			}
			bool flag = !MRouteMassage.IsOn && i < infos.Count && infos[i] != null && !infos[i].IsSelf;
			text2.gameObject.SetActive(flag);
			if (flag)
			{
				// IL_03aa-03c1: infos[i] + 40 (0x28) is MassageActionInfo.level; IL_040c also reads field level for ColorFor.
				text2.text = infos[i].level.ToString();
				text2.color = IntensityBadge.ColorFor(infos[i].level);
			}
		}
	}

	private Text CreateSlotLevel(Transform slot, Font font)
	{
		GameObject gameObject = new GameObject("IntensityNumber", typeof(RectTransform), typeof(Text), typeof(Outline));
		RectTransform rectTransform = gameObject.transform as RectTransform;
		if (rectTransform != null)
		{
			rectTransform.SetParent(slot, worldPositionStays: false);
			// IL_033c-0349: SetParent(slot, false).
			// BLOCKER (literal values only): IL_0352/0364/0371/0383/03a2 pass local 52 (Vector2, declared loc [52])
			// to set_pivot/anchorMax/anchorMin/anchoredPosition/sizeDelta, but local 52 is never stored in the
			// recovered IL; the size float is computed at IL_038c-039a (slotLevelFontSize * 1.4f, local 21) and
			// then unused. The values below are HYPOTHESES (upper-right corner badge layout), not IL-derived.
			rectTransform.pivot = new Vector2(1f, 1f);
			rectTransform.anchorMax = new Vector2(1f, 1f);
			rectTransform.anchorMin = new Vector2(1f, 1f);
			rectTransform.anchoredPosition = Vector2.zero;
			float num = (float)slotLevelFontSize * 1.4f;
			rectTransform.sizeDelta = new Vector2(num, num);
		}
		Text component = gameObject.GetComponent<Text>();
		if (component != null)
		{
			component.font = font;
			component.fontSize = slotLevelFontSize;
			component.fontStyle = FontStyle.Bold;
			component.alignment = TextAnchor.UpperRight;
			component.horizontalOverflow = HorizontalWrapMode.Overflow;
			component.verticalOverflow = VerticalWrapMode.Overflow;
			component.raycastTarget = false;
			Outline component2 = gameObject.GetComponent<Outline>();
			if (component2 != null)
			{
				// BLOCKER (literal values only): IL_04cc passes ldloca 56 (local 56 is typed object and never
				// stored) to Shadow.set_effectColor(Color); IL_04d9 reuses the unstored Vector2 local 52 for
				// Shadow.set_effectDistance(Vector2). The values below are HYPOTHESES, not IL-derived.
				component2.effectColor = new Color(0f, 0f, 0f, 0.85f);
				component2.effectDistance = new Vector2(1f, -1f);
				gameObject.SetActive(value: false);
				return component;
			}
		}
		return null;
	}

	public bool CanReorder(int index)
	{
		if (SRouteMassage.IsOn || IsConfirming || IsRageTalking || MassageTutorial.IsGuiding)
		{
			return false;
		}
		if (index < 0 || index >= selectedKeys.Count)
		{
			return false;
		}
		return selectedKeys.Count >= 2;
	}

	public int SlotIndexAt(Vector2 screenPosition, Camera eventCamera)
	{
		for (int i = 0; i < orderTexts.Length; i++)
		{
			if (orderTexts[i] != null)
			{
				RectTransform rect = orderTexts[i].transform.parent as RectTransform;
				if (rect != null && RectTransformUtility.RectangleContainsScreenPoint(rect, screenPosition, eventCamera))
				{
					int num = selectedKeys.Count - 1;
					if (i >= num)
					{
						return num;
					}
					return i;
				}
			}
		}
		return -1;
	}

	public Text GetOrderLabel(int index)
	{
		// IL_00f0-0103: if (index < 0) return null.
		if (index < 0)
		{
			return null;
		}
		// IL_0005-007a: bounds check (index >= orderTexts.Length -> return null) and
		// orderTexts[index] != null via UnityEngine.Object::op_Inequality -> return null.
		// IL_0084-00c9 repeats the orderTexts load for return orderTexts[index].GetComponent<Text>()
		// (Cpp2IL's null guard at IL_0094/00ad is the implicit NRE check C# emits no explicit source for).
		if (index >= orderTexts.Length || orderTexts[index] == null)
		{
			return null;
		}
		return orderTexts[index].GetComponent<Text>();
	}

	public void ShowDropTarget(int index)
	{
		SetHighlight(index, null);
	}

	public void MoveSelected(int from, int to)
	{
		if (from == to || from < 0 || to < 0)
		{
			return;
		}
		if (from >= selectedKeys.Count || to >= selectedKeys.Count)
		{
			return;
		}
		string item = selectedKeys[from];
		selectedKeys.RemoveAt(from);
		selectedKeys.Insert(to, item);
		for (int i = 0; i < selectedKeys.Count; i++)
		{
			if (orderTexts[i] != null)
			{
				orderTexts[i].SetKey("action_" + selectedKeys[i], "");
			}
		}
		RefreshJumpColors();
		UpdateButtonStates();
		RefreshRejectChance();
	}

	private void UpdateButtonStates()
	{
		if (reloadButton != null)
		{
			reloadButton.interactable = selectedKeys.Count > 0 && !MassageTutorial.IsGuiding;
		}
		if (confirmButton != null)
		{
			confirmButton.interactable = selectedKeys.Count >= 6;
		}
		if (ActionOrderManager.m_SelectionChanged != null)
		{
			ActionOrderManager.m_SelectionChanged();
		}
	}

	public ActionOrderManager()
	{
		orderTexts = new LocalizedText[6];
		orderBackgrounds = new Image[6];
		confirmDelay = 0.3f;
		actionCostSeconds = 40f;
		rejectWaitSecondsPerAction = 1.5f;
		// IL_0030-0091: the Color fields are assigned local 3 (default Color); thresholds/font sizes exact.
		rejectHighlightColor = default(Color);
		rejectChanceSafeColor = default(Color);
		rejectChanceWarningThreshold = 40f;
		rejectChanceDangerThreshold = 70f;
		rejectChanceWarningColor = default(Color);
		highlightFadeDuration = 0.25f;
		slotLevelFontSize = 20;
		// IL_007d-0087: ldc.i8 3240099840 = LE bytes 00 00 20 c1 00 00 00 00 = floats (-10f, 0f).
		slotLevelOffset = new Vector2(-10f, 0f);
		defaultHighlightColor = default(Color);
		// IL_0096-009f: ldc.i8 3229614080 (-4.0f) followed by pop; a dead literal with no field store.
		selectedKeys = new List<string>();
		backgroundFadeRoutines = new Coroutine[6];
		highlightedIndex = -1;
	}
}
