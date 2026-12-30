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
			//IL_005f: Expected I4, but got Obj
			if (ArinRequest.Instance == null)
			{
				return true;
			}
			ArinRequest arinRequest = ArinRequest.Instance;
			if ((object)ArinRequest.Instance != null)
			{
				return !arinRequest.IsShowingResult;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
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
			//IL_0041: Expected I4, but got Obj
			//IL_001f: Expected Obj, but got I
			if (a != null)
			{
				int number = a.number;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ActionOrderManager+<>c__DisplayClass77_0)+18]");
				object obj = (nint)number - (nint)0;
				return obj == null;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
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
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			NotSupportedException ex = new NotSupportedException();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			throw ex;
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
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			NotSupportedException ex = new NotSupportedException();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			throw ex;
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
			//IL_0014: Expected I4, but got I8
			//IL_0098: Expected I4, but got I8
			//IL_0168: Expected I4, but got Obj
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (delay > 0f)
				{
					WaitForSeconds waitForSeconds = new WaitForSeconds(delay);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_013f;
				}
				_003C_003E1__state = -1;
			}
			if (MassageEnding.Instance == null)
			{
				if ((object)_003C_003E4__this != null)
				{
					if (actionOrderManager.uiManager != null)
					{
						if ((object)actionOrderManager.uiManager == null)
						{
							goto IL_015a;
						}
						actionOrderManager.uiManager.FinishSession();
					}
					goto IL_013f;
				}
			}
			else if ((object)MassageEnding.Instance != null)
			{
				MassageEnding.Instance.Play();
				return false;
			}
			goto IL_015a;
			IL_013f:
			return false;
			IL_015a:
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
			//IL_0031: Expected I4, but got I8
			//IL_00c7: Expected I4, but got I8
			//IL_0134: Expected I4, but got Obj
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)SMMassage.Instance != null)
				{
					IEnumerator routine = SMMassage.Instance.EnterRoutine();
					if ((object)_003C_003E4__this != null)
					{
						Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
						_003C_003E2__current = coroutine;
						_003C_003E1__state = 1;
						return true;
					}
				}
				goto IL_0126;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				SMMassage sMMassage = SMMassage.Instance;
				if ((object)SMMassage.Instance == null)
				{
					goto IL_0126;
				}
				if (!sMMassage.IsActive)
				{
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0126;
					}
					_003C_003E4__this.RestoreControls();
				}
			}
			return false;
			IL_0126:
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

		private unsafe bool MoveNext()
		{
			//IL_003b: Expected I4, but got I8
			//IL_00f6: Expected I4, but got I8
			//IL_0258: Expected I4, but got Obj
			//IL_01fc: Expected VT, but got Ref
			//IL_01c1: Expected VT, but got Ref
			ActionOrderManager actionOrderManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				Image[] orderBackgrounds = actionOrderManager.orderBackgrounds;
				int num = index;
				if (index >= orderBackgrounds.Length)
				{
					goto IL_024a;
				}
				_003Cimage_003E5__2 = orderBackgrounds[num];
				_003Cstart_003E5__3 = _003Cimage_003E5__2.color.a;
				_003Ctimer_003E5__4 = 0f;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0244;
				}
				_003C_003E1__state = -1;
			}
			object obj = default;
			if (actionOrderManager.highlightFadeDuration > _003Ctimer_003E5__4)
			{
				float deltaTime = Time.deltaTime;
				float num2 = deltaTime + _003Ctimer_003E5__4;
				_003Ctimer_003E5__4 = num2;
				Color color = _003Cimage_003E5__2.color;
				float num3 = _003Ctimer_003E5__4 / actionOrderManager.highlightFadeDuration;
				if (0f > num3 || num3 > 1f)
				{
				}
				_003Cimage_003E5__2.color = (Color)(&obj);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			Color color2 = _003Cimage_003E5__2.color;
			_003Cimage_003E5__2.color = (Color)(&obj);
			Coroutine[] backgroundFadeRoutines = actionOrderManager.backgroundFadeRoutines;
			if (index < backgroundFadeRoutines.Length)
			{
				int num4 = default;
				backgroundFadeRoutines[num4] = null;
				goto IL_0244;
			}
			goto IL_024a;
			IL_0244:
			return false;
			IL_024a:
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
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
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			NotSupportedException ex = new NotSupportedException();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			throw ex;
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
	private float actionCostSeconds;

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

	public int SelectedCount
	{
		get
		{
			//IL_001d: Expected I4, but got Obj
			List<string> list = selectedKeys;
			if (selectedKeys != null)
			{
				return list._size;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}
	}

	public bool IsRejectChanceShown
	{
		get
		{
			//IL_0093: Expected I4, but got Obj
			bool flag = rejectChanceText != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)rejectChanceText != null)
			{
				GameObject gameObject = rejectChanceText.gameObject;
				if ((object)gameObject != null)
				{
					return gameObject.activeInHierarchy;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public bool IsFull
	{
		get
		{
			//IL_0089: Expected I4, but got Obj
			//IL_0018: Expected Obj, but got I4
			//IL_0038: Unknown result type (might be due to invalid IL or missing references)
			//IL_003d: Expected I4, but got Unknown
			List<string> list = selectedKeys;
			if (selectedKeys != null)
			{
				object obj = list._size - 6;
				int num = list._size ^ 6;
				int num2 = list._size ^ obj;
				int num3 = num & num2;
				bool flag = num3 < 0;
				bool flag2 = (nint)obj < 0;
				return flag2 == flag;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public RectTransform ConfirmRect
	{
		get
		{
			RectTransform rectTransform;
			if (confirmButton != null)
			{
				if ((object)confirmButton != null)
				{
					Transform transform = confirmButton.transform;
					if ((object)transform == null)
					{
						goto IL_00ba;
					}
					bool flag = (object)transform.GetType() != typeof(RectTransform);
					rectTransform = null;
					if (!flag)
					{
						rectTransform = (RectTransform)transform;
					}
					if ((object)rectTransform != null)
					{
						goto IL_0104;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				}
				return (RectTransform)(object)new NullReferenceException();
			}
			goto IL_00ba;
			IL_00ba:
			rectTransform = null;
			goto IL_0104;
			IL_0104:
			return rectTransform;
		}
	}

	private static bool IsRageTalking
	{
		get
		{
			//IL_0044: Expected I4, but got Obj
			bool flag = RageReaction.Instance != null;
			if (!flag)
			{
				return flag;
			}
			RageReaction rageReaction = RageReaction.Instance;
			if ((object)RageReaction.Instance != null)
			{
				return rageReaction.IsPlaying;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public static event Action SelectionChanged
	{
		[CompilerGenerated]
		add
		{
			//IL_004f: Expected I, but got Obj
			//IL_0065: Expected Obj, but got I
			Delegate obj = ActionOrderManager.m_SelectionChanged;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Combine(obj, value);
				bool flag = (object)obj2 == null;
				Delegate obj3 = null;
				if (!flag)
				{
					bool flag2 = (object)obj2.GetType() != typeof(Action);
					obj3 = null;
					if (!flag2)
					{
						obj3 = obj2;
					}
					if ((object)obj3 == null)
					{
						break;
					}
				}
				nint num = (nint)typeof(ActionOrderManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v119 @ rax_v5 (Il2CppClass<ActionOrderManager>)+B8]");
				object obj4 = (nint)0 + (nint)8;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj5 != obj;
				obj = obj5;
				if (!flag3)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
		[CompilerGenerated]
		remove
		{
			//IL_004f: Expected I, but got Obj
			//IL_0065: Expected Obj, but got I
			Delegate obj = ActionOrderManager.m_SelectionChanged;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Remove(obj, value);
				bool flag = (object)obj2 == null;
				Delegate obj3 = null;
				if (!flag)
				{
					bool flag2 = (object)obj2.GetType() != typeof(Action);
					obj3 = null;
					if (!flag2)
					{
						obj3 = obj2;
					}
					if ((object)obj3 == null)
					{
						break;
					}
				}
				nint num = (nint)typeof(ActionOrderManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v119 @ rax_v5 (Il2CppClass<ActionOrderManager>)+B8]");
				object obj4 = (nint)0 + (nint)8;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj5 != obj;
				obj = obj5;
				if (!flag3)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
	}

	public List<RectTransform> GetSlotRects()
	{
		//IL_0028: Expected Obj, but got I
		//IL_029a: Expected I, but got Obj
		//IL_0062: Expected I, but got Obj
		//IL_0067: Expected I, but got Obj
		//IL_0422: Expected I, but got Obj
		//IL_02d5: Expected I, but got Obj
		//IL_0244: Unknown result type (might be due to invalid IL or missing references)
		//IL_0249: Expected Obj, but got Unknown
		//IL_0092: Expected I, but got Obj
		//IL_045d: Expected I, but got Obj
		//IL_0327: Expected Obj, but got I4
		//IL_0340: Expected I, but got Obj
		//IL_00db: Expected I, but got Obj
		//IL_050d: Expected Obj, but got I4
		//IL_03c6: Expected I, but got Obj
		//IL_012a: Expected I, but got Obj
		//IL_012f: Expected I, but got Obj
		//IL_0167: Expected I, but got Obj
		//IL_01a7: Expected I, but got Obj
		//IL_0236: Expected I, but got Obj
		//IL_0650: Expected I, but got Obj
		List<RectTransform> list = new List<RectTransform>();
		LocalizedText[] array = orderTexts;
		bool flag = orderTexts == null;
		List<RectTransform> list2 = list;
		nint num2 = default;
		nint num = num2;
		Transform transform = null;
		nint num3 = 0;
		Transform transform2 = null;
		List<RectTransform> item;
		NullReferenceException ex;
		if (!flag)
		{
			for (; (nint)transform2 < array.Length; transform = (Transform)(transform + 1), transform2 = transform)
			{
				bool flag2 = (nint)transform >= array.Length;
				num2 = num;
				item = (List<RectTransform>)num3;
				if (!flag2)
				{
					bool flag3 = array[(object)transform] != null;
					bool flag4 = !flag3;
					num = unchecked((nint)null);
					num3 = unchecked((nint)null);
					if (flag4)
					{
						continue;
					}
					bool flag5 = (object)array[(object)transform] == null;
					num2 = unchecked((nint)null);
					list2 = (List<RectTransform>)(object)array[(object)transform];
					if (!flag5)
					{
						Transform transform3 = array[(object)transform].transform;
						bool flag6 = (object)transform3 == null;
						num2 = unchecked((nint)null);
						list2 = (List<RectTransform>)(object)array[(object)transform];
						if (!flag6)
						{
							Transform parent = transform3.parent;
							bool flag7 = parent != null;
							bool flag8 = !flag7;
							num = unchecked((nint)null);
							num3 = unchecked((nint)null);
							if (flag8)
							{
								continue;
							}
							Transform transform4 = array[(object)transform].transform;
							bool flag9 = (object)transform4 == null;
							num2 = unchecked((nint)null);
							list2 = (List<RectTransform>)(object)array[(object)transform];
							if (!flag9)
							{
								Transform parent2 = transform4.parent;
								bool flag10 = list == null;
								num2 = unchecked((nint)null);
								list2 = (List<RectTransform>)(object)transform4;
								if (!flag10)
								{
									bool flag11 = (object)parent2 == null;
									RectTransform rectTransform = null;
									if (!flag11)
									{
										bool flag12 = (object)parent2.GetType() != typeof(RectTransform);
										rectTransform = null;
										if (!flag12)
										{
											rectTransform = (RectTransform)parent2;
										}
										bool flag13 = (object)rectTransform == null;
										num2 = unchecked((nint)null);
										ex = (NullReferenceException)(object)parent2;
										list2 = (List<RectTransform>)(object)typeof(RectTransform);
										if (flag13)
										{
											goto IL_06d6;
										}
									}
									list.Add(rectTransform);
									num = 0;
									num3 = (nint)rectTransform;
									continue;
								}
							}
						}
					}
					goto IL_05cb;
				}
				goto IL_062d;
			}
			if (!(rejectChanceText != null))
			{
				goto IL_03e3;
			}
			bool flag14 = (object)rejectChanceText == null;
			num2 = unchecked((nint)null);
			list2 = (List<RectTransform>)(object)rejectChanceText;
			if (!flag14)
			{
				RectTransform rectTransform2 = rejectChanceText.rectTransform;
				bool flag15 = list == null;
				num2 = unchecked((nint)null);
				list2 = (List<RectTransform>)(object)rejectChanceText;
				if (!flag15)
				{
					int version = list._version + 1;
					list._version = version;
					list2 = (List<RectTransform>)(object)list._items;
					item = (List<RectTransform>)list._size;
					bool flag16 = list._items == null;
					num2 = unchecked((nint)null);
					if (!flag16)
					{
						if (list._size >= list2._size)
						{
							((List<object>)(object)list).AddWithResize((object)rectTransform2);
						}
						else
						{
							int size = list._size + 1;
							list._size = size;
							bool flag17 = list._size >= list2._size;
							num2 = unchecked((nint)null);
							if (flag17)
							{
								goto IL_062d;
							}
						}
						goto IL_03e3;
					}
				}
			}
		}
		goto IL_05cb;
		IL_06d6:
		((List<RectTransform>)(object)ex).Add((RectTransform)(object)list2);
		item = list2;
		goto IL_062d;
		IL_06f1:
		IndexOutOfRangeException ex2;
		((List<RectTransform>)(object)ex2).Add((RectTransform)(object)item);
		List<RectTransform> result = default;
		return result;
		IL_03e3:
		if (!(reloadButton != null))
		{
			goto IL_056d;
		}
		bool flag18 = (object)reloadButton == null;
		num2 = unchecked((nint)null);
		list2 = (List<RectTransform>)(object)reloadButton;
		if (!flag18)
		{
			Transform transform5 = reloadButton.transform;
			bool flag19 = list == null;
			num2 = unchecked((nint)null);
			list2 = (List<RectTransform>)(object)reloadButton;
			if (!flag19)
			{
				bool flag20 = (object)transform5 == null;
				object item2 = null;
				if (!flag20)
				{
					bool flag21 = (object)transform5.GetType() != typeof(RectTransform);
					Transform transform6 = null;
					if (!flag21)
					{
						transform6 = transform5;
					}
					bool flag22 = (object)transform6 == null;
					item2 = transform6;
					num2 = 0;
					item = (List<RectTransform>)(object)typeof(RectTransform);
					ex2 = (IndexOutOfRangeException)(object)transform5;
					if (flag22)
					{
						goto IL_06f1;
					}
				}
				int version2 = list._version + 1;
				list._version = version2;
				list2 = (List<RectTransform>)(object)list._items;
				item = (List<RectTransform>)list._size;
				bool flag23 = list._items == null;
				num2 = 0;
				if (!flag23)
				{
					if (list._size >= list2._size)
					{
						((List<object>)(object)list).AddWithResize(item2);
					}
					else
					{
						int size2 = list._size + 1;
						list._size = size2;
						bool flag24 = list._size >= list2._size;
						num2 = 0;
						if (flag24)
						{
							goto IL_062d;
						}
					}
					goto IL_056d;
				}
			}
		}
		goto IL_05cb;
		IL_056d:
		return list;
		IL_062d:
		ex2 = new IndexOutOfRangeException();
		goto IL_06f1;
		IL_05cb:
		ex = new NullReferenceException();
		goto IL_06d6;
	}

	public LocalizedText GetOrderText(int index)
	{
		if (index >= 0)
		{
			LocalizedText[] array = orderTexts;
			if (orderTexts == null)
			{
				return (LocalizedText)(object)new NullReferenceException();
			}
			if (index < array.Length)
			{
				return array[index];
			}
		}
		return null;
	}

	public Image GetOrderBackground(int index)
	{
		if (index >= 0)
		{
			Image[] array = orderBackgrounds;
			if (orderBackgrounds == null)
			{
				return (Image)(object)new NullReferenceException();
			}
			if (index < array.Length)
			{
				return array[index];
			}
		}
		return null;
	}

	public void SetBusy(bool busy)
	{
		IsConfirming = busy;
		if ((object)SleepCutController.Instance != null)
		{
			SleepCutController.Instance.Refresh(restoreTargets: false);
		}
	}

	public void SetComboButtonsVisible(bool visible)
	{
		if (reloadButton != null)
		{
			GameObject gameObject = reloadButton.gameObject;
			gameObject.SetActive(visible);
		}
		if (confirmButton != null)
		{
			GameObject gameObject2 = confirmButton.gameObject;
			gameObject2.SetActive(visible);
		}
	}

	public unsafe List<string> GetSelectedParts()
	{
		//IL_0031: Expected VT, but got Ref
		//IL_0056: Expected VT, but got Ref
		//IL_0091: Expected VT, but got Obj
		//IL_00fe: Expected Obj, but got I
		List<string> list = new List<string>();
		List<MassageActionInfo> infos = GetInfos(selectedKeys);
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		nint num = 0;
		List<object>.Enumerator enumerator = default;
		object obj = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				bool flag = obj == null;
				List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
				if (!flag)
				{
					bool flag2 = list == null;
					enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (!flag2)
					{
						int version = list._version + 1;
						list._version = version;
						enumerator2 = (List<object>.Enumerator)list._items;
						num = list._size;
						if (list._items != null)
						{
							int size = list._size;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v93 @ rcx_v5 (System.Collections.Generic.List`1<System.Object>+Enumerator<System.Object>)+18]");
							if ((nint)size >= (nint)0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ stack_-30+18]");
								((List<object>)(object)list).AddWithResize((object)0);
								num = 0;
								continue;
							}
							int size2 = list._size + 1;
							list._size = size2;
							int size3 = list._size;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v93 @ rcx_v5 (System.Collections.Generic.List`1<System.Object>+Enumerator<System.Object>)+18]");
							if ((nint)size3 >= (nint)0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ stack_-30+18]");
							_ = 0;
							continue;
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<MassageActionInfo>.Enumerator*)(&enumerator))->Dispose();
			return list;
		}
		throw new IndexOutOfRangeException();
	}

	private unsafe void Awake()
	{
		//IL_0ec5: Expected I, but got Obj
		//IL_0020: Unknown result type (might be due to invalid IL or missing references)
		//IL_0025: Expected I, but got Unknown
		//IL_00a1: Expected I, but got Obj
		//IL_00c6: Expected I, but got Obj
		//IL_00d3: Expected I, but got Obj
		//IL_010c: Expected I, but got Obj
		//IL_07d3: Expected I, but got Obj
		//IL_0162: Expected Obj, but got I
		//IL_0188: Expected I, but got Obj
		//IL_08b6: Expected Obj, but got I4
		//IL_08cd: Expected I, but got Obj
		//IL_0221: Expected Obj, but got I
		//IL_0e68: Expected I, but got Obj
		//IL_094e: Expected Obj, but got I4
		//IL_0965: Expected I, but got Obj
		//IL_0296: Expected I, but got Obj
		//IL_02ac: Expected I, but got Obj
		//IL_02bc: Expected Obj, but got I
		//IL_09e6: Expected Obj, but got I4
		//IL_09fd: Expected I, but got Obj
		//IL_039d: Expected Obj, but got I
		//IL_0323: Expected Obj, but got I
		//IL_0a7e: Expected Obj, but got I4
		//IL_0a95: Expected I, but got Obj
		//IL_044d: Expected I, but got Obj
		//IL_0b16: Expected Obj, but got I4
		//IL_0b2d: Expected I, but got Obj
		//IL_0bae: Expected Obj, but got I4
		//IL_0bc5: Expected I, but got Obj
		//IL_05e1: Expected I, but got Obj
		//IL_04d2: Expected I, but got Obj
		//IL_0c46: Expected Obj, but got I4
		//IL_0c5d: Expected I, but got Obj
		//IL_0517: Expected Obj, but got I
		//IL_051f: Expected I, but got Obj
		//IL_062d: Expected Obj, but got I4
		//IL_064a: Expected I, but got Obj
		//IL_0cde: Expected Obj, but got I4
		//IL_0cf5: Expected I, but got Obj
		//IL_06ef: Expected Obj, but got I4
		//IL_067d: Expected I, but got Obj
		//IL_068d: Expected Obj, but got I
		//IL_06af: Expected Obj, but got I4
		//IL_06c7: Expected I, but got Obj
		//IL_0d76: Expected Obj, but got I4
		//IL_0d8d: Expected I, but got Obj
		//IL_0e0e: Expected Obj, but got I4
		//IL_0e25: Expected I, but got Obj
		Instance = this;
		nint num = (nint)typeof(ActionOrderManager);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v59 @ rcx_v4 (Il2CppClass<ActionOrderManager>)+B8]");
		nint num2 = 0;
		UnityEngine.Object obj = (UnityEngine.Object)(object)orderTexts;
		if (orderTexts != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v532 @ rdx_v3 (UnityEngine.Object)+18]");
			Color[] array = new Color[0];
			num2 = (nint)(this + 224);
			orderTextColors = array;
			obj = (UnityEngine.Object)(object)orderTexts;
			if (orderTexts != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v532 @ rdx_v3 (UnityEngine.Object)+18]");
				Text[] array2 = (slotLevels = new Text[0]);
				LocalizedText[] array3 = orderTexts;
				bool flag = orderTexts == null;
				nint num3 = unchecked((nint)null);
				object obj3 = default;
				object obj2 = obj3;
				float num5 = default;
				float num4 = num5;
				Font font2 = default;
				Font font = font2;
				UnityEngine.Object obj4 = (UnityEngine.Object)(object)array2;
				nint num6 = unchecked((nint)null);
				obj = (UnityEngine.Object)(object)array2;
				num2 = unchecked((nint)null);
				if (!flag)
				{
					object obj5 = default;
					object obj8 = default;
					object obj9 = default;
					while (true)
					{
						if (num6 < array3.Length)
						{
							num2 = (nint)orderTexts;
							bool flag2 = orderTexts == null;
							obj3 = obj2;
							num5 = num4;
							font2 = font;
							obj = obj4;
							if (flag2)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v536 @ rcx_v6 (Il2CppStaticFields<ActionOrderManager>)+20+v82 @ rbx_v5 (Il2CppStaticFields<ActionOrderManager>)*8]");
							bool flag3 = (UnityEngine.Object)0 != null;
							font2 = null;
							obj = null;
							if (flag3)
							{
								num2 = (nint)orderTexts;
								bool flag4 = orderTexts == null;
								obj3 = obj2;
								num5 = num4;
								font2 = null;
								obj = null;
								if (flag4)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v536 @ rcx_v6 (Il2CppStaticFields<ActionOrderManager>)+20+v82 @ rbx_v5 (Il2CppStaticFields<ActionOrderManager>)*8]");
								bool flag5 = (nint)0 == 0;
								obj3 = obj2;
								num5 = num4;
								font2 = null;
								obj = null;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v536 @ rcx_v6 (Il2CppStaticFields<ActionOrderManager>)+20+v82 @ rbx_v5 (Il2CppStaticFields<ActionOrderManager>)*8]");
								num2 = 0;
								if (flag5)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v536 @ rcx_v6 (Il2CppStaticFields<ActionOrderManager>)+20+v82 @ rbx_v5 (Il2CppStaticFields<ActionOrderManager>)*8]");
								Text component = ((Component)0).GetComponent<Text>();
								bool flag6 = component != null;
								bool flag7 = !flag6;
								font2 = null;
								obj = null;
								if (!flag7)
								{
									Color[] array4 = orderTextColors;
									bool flag8 = (object)component == null;
									obj3 = obj2;
									num5 = num4;
									font2 = null;
									obj = null;
									num2 = (nint)component;
									if (flag8)
									{
										break;
									}
									nint num7 = (nint)component;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v979 @ r8_v29 (Il2CppClass<UnityEngine.UI.Text>)+2A0]");
									font2 = (Font)0;
									Color color = component.color;
									bool flag9 = orderTextColors == null;
									obj3 = obj2;
									num5 = num4;
									obj = component;
									num2 = (nint)(&obj5);
									if (flag9)
									{
										break;
									}
									num4 = color.r;
									object obj6 = num3 + 2;
									object obj7 = obj6 + obj6;
									_ = color.r;
									obj = component;
								}
								num2 = (nint)orderTexts;
								bool flag10 = orderTexts == null;
								obj3 = obj2;
								num5 = num4;
								if (flag10)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v536 @ rcx_v6 (Il2CppStaticFields<ActionOrderManager>)+20+v82 @ rbx_v5 (Il2CppStaticFields<ActionOrderManager>)*8]");
								bool flag11 = (nint)0 == 0;
								obj3 = obj2;
								num5 = num4;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v536 @ rcx_v6 (Il2CppStaticFields<ActionOrderManager>)+20+v82 @ rbx_v5 (Il2CppStaticFields<ActionOrderManager>)*8]");
								num2 = 0;
								if (flag11)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v536 @ rcx_v6 (Il2CppStaticFields<ActionOrderManager>)+20+v82 @ rbx_v5 (Il2CppStaticFields<ActionOrderManager>)*8]");
								Transform transform = ((Component)0).transform;
								bool flag12 = (object)transform == null;
								obj3 = obj2;
								num5 = num4;
								obj = null;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v536 @ rcx_v6 (Il2CppStaticFields<ActionOrderManager>)+20+v82 @ rbx_v5 (Il2CppStaticFields<ActionOrderManager>)*8]");
								num2 = 0;
								if (flag12)
								{
									break;
								}
								Transform parent = transform.parent;
								if (parent != null)
								{
									bool flag13 = (object)parent == null;
									obj3 = obj2;
									num5 = num4;
									font2 = null;
									obj = null;
									num2 = (nint)parent;
									if (flag13)
									{
										break;
									}
									OrderSlotDrag component2 = parent.GetComponent<OrderSlotDrag>();
									if (component2 == null)
									{
										GameObject gameObject = parent.gameObject;
										bool flag14 = (object)gameObject == null;
										obj3 = obj2;
										num5 = num4;
										font2 = null;
										obj = null;
										num2 = (nint)parent;
										if (flag14)
										{
											break;
										}
										OrderSlotDrag orderSlotDrag = gameObject.AddComponent<OrderSlotDrag>();
										bool flag15 = (object)orderSlotDrag == null;
										obj3 = obj2;
										num5 = num4;
										font2 = null;
										obj = (UnityEngine.Object)0;
										num2 = (nint)gameObject;
										if (flag15)
										{
											break;
										}
										orderSlotDrag.index = (int)num3;
									}
								}
								bool flag16 = parent != null;
								bool flag17 = !flag16;
								font2 = null;
								obj = null;
								if (!flag17)
								{
									bool flag18 = component != null;
									bool flag19 = !flag18;
									font2 = null;
									obj = null;
									if (!flag19)
									{
										Text[] array5 = slotLevels;
										bool flag20 = (object)component == null;
										obj3 = obj2;
										num5 = num4;
										font2 = null;
										obj = null;
										num2 = (nint)component;
										if (flag20)
										{
											break;
										}
										Font font3 = component.font;
										Text text = CreateSlotLevel(parent, font3);
										bool flag21 = slotLevels == null;
										obj3 = 0;
										num5 = num4;
										font2 = font3;
										obj = parent;
										num2 = (nint)this;
										if (flag21)
										{
											break;
										}
										if ((object)text != null)
										{
											nint num8 = (nint)array5;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1318 @ rdx_v86 (Il2CppClass<UnityEngine.UI.Text[]>)+40]");
											obj = (UnityEngine.Object)0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											bool flag22 = obj8 == null;
											obj3 = 0;
											num5 = num4;
											font2 = font3;
											num2 = (nint)text;
											if (flag22)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												throw obj9;
											}
										}
										array5[num3] = text;
										obj2 = 0;
										font2 = font3;
										obj = text;
									}
								}
							}
							array3 = orderTexts;
							num3++;
							bool flag23 = orderTexts == null;
							obj3 = obj2;
							num5 = num4;
							num2 = num3;
							if (flag23)
							{
								break;
							}
							font = font2;
							obj4 = obj;
							num6 = num3;
							continue;
						}
						if (rejectChanceText != null)
						{
							bool flag24 = (object)rejectChanceText == null;
							obj3 = obj2;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)rejectChanceText;
							if (flag24)
							{
								break;
							}
							if (rejectChanceText.TryGetComponent<LocalizedText>(out var component3))
							{
								UnityEngine.Object.Destroy(component3);
							}
						}
						UpdateButtonStates();
						RefreshRejectChance();
						Action value = RefreshRejectChance;
						LanguageManager.OnLanguageChanged += value;
						ArinRequest arinRequest = UnityEngine.Object.FindFirstObjectByType<ArinRequest>(FindObjectsInactive.Include);
						if (arinRequest == null)
						{
							GameObject gameObject2 = base.gameObject;
							bool flag25 = (object)gameObject2 == null;
							obj3 = 0;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)this;
							if (flag25)
							{
								break;
							}
							ArinRequest arinRequest2 = gameObject2.AddComponent<ArinRequest>();
						}
						ArinIdleTalk arinIdleTalk = UnityEngine.Object.FindFirstObjectByType<ArinIdleTalk>(FindObjectsInactive.Include);
						if (arinIdleTalk == null)
						{
							GameObject gameObject3 = base.gameObject;
							bool flag26 = (object)gameObject3 == null;
							obj3 = 0;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)this;
							if (flag26)
							{
								break;
							}
							ArinIdleTalk arinIdleTalk2 = gameObject3.AddComponent<ArinIdleTalk>();
						}
						PoseChangeTalk poseChangeTalk = UnityEngine.Object.FindFirstObjectByType<PoseChangeTalk>(FindObjectsInactive.Include);
						if (poseChangeTalk == null)
						{
							GameObject gameObject4 = base.gameObject;
							bool flag27 = (object)gameObject4 == null;
							obj3 = 0;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)this;
							if (flag27)
							{
								break;
							}
							PoseChangeTalk poseChangeTalk2 = gameObject4.AddComponent<PoseChangeTalk>();
						}
						MassageTutorial massageTutorial = UnityEngine.Object.FindFirstObjectByType<MassageTutorial>(FindObjectsInactive.Include);
						if (massageTutorial == null)
						{
							GameObject gameObject5 = base.gameObject;
							bool flag28 = (object)gameObject5 == null;
							obj3 = 0;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)this;
							if (flag28)
							{
								break;
							}
							MassageTutorial massageTutorial2 = gameObject5.AddComponent<MassageTutorial>();
						}
						SRouteMassage sRouteMassage = UnityEngine.Object.FindFirstObjectByType<SRouteMassage>(FindObjectsInactive.Include);
						if (sRouteMassage == null)
						{
							GameObject gameObject6 = base.gameObject;
							bool flag29 = (object)gameObject6 == null;
							obj3 = 0;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)this;
							if (flag29)
							{
								break;
							}
							SRouteMassage sRouteMassage2 = gameObject6.AddComponent<SRouteMassage>();
						}
						MRouteMassage mRouteMassage = UnityEngine.Object.FindFirstObjectByType<MRouteMassage>(FindObjectsInactive.Include);
						if (mRouteMassage == null)
						{
							GameObject gameObject7 = base.gameObject;
							bool flag30 = (object)gameObject7 == null;
							obj3 = 0;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)this;
							if (flag30)
							{
								break;
							}
							MRouteMassage mRouteMassage2 = gameObject7.AddComponent<MRouteMassage>();
						}
						S1Massage s1Massage = UnityEngine.Object.FindFirstObjectByType<S1Massage>(FindObjectsInactive.Include);
						if (s1Massage == null)
						{
							GameObject gameObject8 = base.gameObject;
							bool flag31 = (object)gameObject8 == null;
							obj3 = 0;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)this;
							if (flag31)
							{
								break;
							}
							S1Massage s1Massage2 = gameObject8.AddComponent<S1Massage>();
						}
						M1Massage m1Massage = UnityEngine.Object.FindFirstObjectByType<M1Massage>(FindObjectsInactive.Include);
						if (m1Massage == null)
						{
							GameObject gameObject9 = base.gameObject;
							bool flag32 = (object)gameObject9 == null;
							obj3 = 0;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)this;
							if (flag32)
							{
								break;
							}
							M1Massage m1Massage2 = gameObject9.AddComponent<M1Massage>();
						}
						SelfActions selfActions = UnityEngine.Object.FindFirstObjectByType<SelfActions>(FindObjectsInactive.Include);
						if (selfActions == null)
						{
							GameObject gameObject10 = base.gameObject;
							bool flag33 = (object)gameObject10 == null;
							obj3 = 0;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)this;
							if (flag33)
							{
								break;
							}
							SelfActions selfActions2 = gameObject10.AddComponent<SelfActions>();
						}
						ArinMood arinMood = UnityEngine.Object.FindFirstObjectByType<ArinMood>(FindObjectsInactive.Include);
						if (arinMood == null)
						{
							GameObject gameObject11 = base.gameObject;
							bool flag34 = (object)gameObject11 == null;
							obj3 = 0;
							num5 = num4;
							font2 = null;
							obj = null;
							num2 = (nint)this;
							if (flag34)
							{
								break;
							}
							ArinMood arinMood2 = gameObject11.AddComponent<ArinMood>();
						}
						return;
					}
				}
			}
		}
		throw new NullReferenceException();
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
		//IL_00e4: Expected Obj, but got I4
		//IL_0140: Expected Obj, but got I4
		if (!SRouteMassage.IsOn)
		{
			List<string> list = selectedKeys;
			if (list._size >= 6 || IsRageTalking)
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
			object obj = list2._size - 1;
			if (array[obj] != null)
			{
				LocalizedText[] array2 = orderTexts;
				object obj2 = list2._size - 1;
				string newKey = "action_" + actionKey;
				array2[obj2].SetKey(newKey);
			}
			RefreshJumpColors();
			UpdateButtonStates();
			RefreshRejectChance();
			List<string> list3 = selectedKeys;
			if (list3._size >= 6)
			{
				bool flag = bodyPoseController != null;
				bool flag2 = !flag;
				UnityEngine.Object obj3 = null;
				if (!flag2)
				{
					bodyPoseController.HideCurrentTargets();
					obj3 = null;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502610");
				UnityEngine.Object obj4 = default;
				if (obj4 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502610");
					ActionListPanel actionListPanel = default;
					actionListPanel.Hide();
				}
			}
		}
		else
		{
			SRouteMassage.Instance.OnPick(actionKey);
		}
	}

	public unsafe void Reload()
	{
		//IL_0029: Expected VT, but got Ref
		//IL_0029: Expected I4, but got I8
		if (!MassageTutorial.IsGuiding)
		{
			ResetSelectionState();
			ClearOrderTexts();
			object obj = default;
			SetHighlight(-1, (Color?)(object)(&obj));
			if (bodyPoseController != null)
			{
				bodyPoseController.ShowCurrentTargets();
			}
		}
	}

	public unsafe void Confirm()
	{
		//IL_0767: Expected VT, but got Ref
		//IL_0767: Expected I4, but got I8
		//IL_0105: Expected I4, but got I8
		//IL_0144: Expected I4, but got I8
		//IL_0510: Expected I4, but got I8
		//IL_0183: Expected I4, but got I8
		//IL_01cb: Expected Obj, but got I
		//IL_0237: Expected Obj, but got I4
		//IL_0261: Expected I4, but got I8
		//IL_04f1: Expected I4, but got I8
		//IL_05b9: Expected F4, but got I4
		if (IsRageTalking)
		{
			return;
		}
		List<string> playableKeys = GetPlayableKeys();
		int num;
		int leftoverActionCount;
		List<string> list3;
		int caughtIndex;
		string rageContext;
		if (playableKeys._size != 0)
		{
			List<MassageActionInfo> infos = GetInfos(playableKeys);
			List<MassageActionInfo> infos2 = infos;
			List<string> list = (List<string>)(object)new List<object>(playableKeys);
			List<int> list2 = MassageIndices(infos2);
			Converter<int, MassageActionInfo> converter = (int i) => (MassageActionInfo)((infos2 != null) ? ((object)infos2[i]) : ((object)new NullReferenceException()));
			List<MassageActionInfo> actions = list2.ConvertAll(converter);
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			List<MassageActionInfo> awakeActions = MassageRejection.GetAwakeActions(actions, massageStateManager.State, out var awakeIndex);
			bool flag = awakeActions._size <= 0;
			object obj = null;
			num = -1;
			leftoverActionCount = 0;
			string text = null;
			list3 = list;
			if (!flag)
			{
				bool suppressRejection = MassageTutorial.SuppressRejection;
				obj = null;
				num = -1;
				leftoverActionCount = 0;
				text = null;
				list3 = list;
				if (!suppressRejection)
				{
					bool isOn = MRouteMassage.IsOn;
					obj = null;
					num = -1;
					leftoverActionCount = 0;
					text = null;
					list3 = list;
					if (!isOn)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804E8E70");
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v344 @ rax_v110+20]");
						float percent = MassageRejection.GetPercent(awakeActions, (MassageState)0);
						float num2 = UnityEngine.Random.Range(0f, 100f);
						bool flag2 = percent < num2;
						float num3 = percent - num2;
						bool flag3 = num3 == 0f;
						bool flag4 = !flag2;
						bool flag5 = !flag3;
						object obj2 = flag5 & flag4;
						bool flag6 = obj2 == null;
						float num4 = 100f;
						obj = null;
						num = -1;
						leftoverActionCount = 0;
						text = null;
						list3 = list;
						if (!flag6)
						{
							int rejectionIndex = MassageRejection.GetRejectionIndex(awakeActions);
							int index = rejectionIndex + awakeIndex;
							int num5 = list2[index];
							int count = num5 + 1;
							List<string> range = playableKeys.GetRange(0, count);
							leftoverActionCount = playableKeys._size - range._size;
							MassageActionInfo massageActionInfo = infos2[num5];
							string massageContext = RageReaction.GetMassageContext(massageActionInfo.part);
							MassageActionInfo massageActionInfo2 = infos2[num5];
							RageReaction.RejectedPart = massageActionInfo2.part;
							int index2 = range._size - 1;
							string arg = range[index2];
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object arg2 = default;
							object obj3 = default;
							string message = $"[ActionOrder] Rejected at {arg} (chance was {arg2:0.0}%), {obj3} skipped";
							Debug.Log(message);
							num4 = 100f;
							obj = obj3;
							num = num5;
							text = massageContext;
							list3 = range;
						}
					}
				}
			}
			if (SelfActions.Instance != null)
			{
				int num6 = SelfActions.Instance.PlanCombo(infos2);
				if (num6 >= 0 && (num < 0 || num6 < num))
				{
					int count2 = num6 + 1;
					List<string> range2 = playableKeys.GetRange(0, count2);
					leftoverActionCount = playableKeys._size - range2._size;
					string arg3 = playableKeys[num6];
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg4 = default;
					string message2 = $"[ActionOrder] Caught at {arg3}, {arg4} skipped";
					Debug.Log(message2);
					caughtIndex = num6;
					obj = null;
					num = -1;
					list3 = range2;
					rageContext = null;
					goto IL_07d9;
				}
			}
			caughtIndex = -1;
			rageContext = text;
			goto IL_07d9;
		}
		ResetSelectionState();
		ClearOrderTexts();
		object obj4 = default;
		SetHighlight(-1, (Color?)(object)(&obj4));
		return;
		IL_07d9:
		string text2 = string.Join(" -> ", list3);
		string message3 = "[ActionOrder] Confirmed: " + text2;
		Debug.Log(message3);
		if ((object)SelfActions.Instance != null)
		{
			SelfActions.Instance.SetComboKeys(list3);
		}
		if (bodyPoseController != null)
		{
			if (timeGaugeUI != null)
			{
				float num7 = actionCostSeconds / 60f;
				float num2 = playableKeys._size;
				float num4 = num7 * (float)playableKeys._size;
				timeGaugeUI.Commit(num4);
			}
			bodyPoseController.HideCurrentTargets();
			if (ActionListPanel.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502610");
				ActionListPanel actionListPanel = default;
				actionListPanel.Hide();
			}
			if (uiManager != null)
			{
				uiManager.SetNextButtonLocked(locked: true);
			}
			IsConfirming = true;
			if ((object)SleepCutController.Instance != null)
			{
				SleepCutController.Instance.Refresh();
			}
			MassageStateManager massageStateManager2 = MassageStateManager.Instance;
			MassageState massageState = massageStateManager2.State;
			comboStartTime = massageState.time;
			if ((object)ArinRequest.Instance != null)
			{
				ArinRequest.Instance.BeginCombo();
			}
			_003CConfirmRoutine_003Ed__69 obj5 = new _003CConfirmRoutine_003Ed__69(0);
			obj5._003C_003E1__state = 0;
			obj5._003C_003E4__this = this;
			obj5.keys = list3;
			obj5.leftoverActionCount = leftoverActionCount;
			obj5.rejectIndex = num;
			obj5.rageContext = rageContext;
			obj5.caughtIndex = caughtIndex;
			Coroutine coroutine = StartCoroutine(obj5);
		}
		ResetSelectionState();
	}

	private List<string> GetPlayableKeys()
	{
		bool flag = timeGaugeUI != null;
		List<string> list = selectedKeys;
		int count;
		if (flag)
		{
			if (selectedKeys != null && (object)timeGaugeUI != null)
			{
				float minutesEach = actionCostSeconds / 60f;
				count = timeGaugeUI.CountAffordable(minutesEach, list._size);
				list = selectedKeys;
				if (selectedKeys != null)
				{
					goto IL_0116;
				}
			}
		}
		else if (selectedKeys != null)
		{
			count = list._size;
			goto IL_0116;
		}
		return (List<string>)(object)new NullReferenceException();
		IL_0116:
		return list.GetRange(0, count);
	}

	private unsafe List<MassageActionInfo> GetInfos(List<string> keys)
	{
		List<MassageActionInfo> list = new List<MassageActionInfo>();
		if (bodyPoseController != null)
		{
			string currentPosePath = bodyPoseController.CurrentPosePath;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			string key = default;
			while (enumerator.MoveNext())
			{
				MassageActionInfo massageActionInfo = MassageActionTable.Find(currentPosePath, key);
				if (massageActionInfo != null)
				{
					if (list == null)
					{
						throw new NullReferenceException();
					}
					list.Add(massageActionInfo);
				}
			}
			((List<string>.Enumerator*)(&enumerator))->Dispose();
		}
		return list;
	}

	private static List<int> MassageIndices(List<MassageActionInfo> infos)
	{
		List<int> list = new List<int>();
		bool flag = infos == null;
		int num = 0;
		int num2 = 0;
		if (!flag)
		{
			while (true)
			{
				if (num2 < infos._size)
				{
					MassageActionInfo massageActionInfo = infos[num];
					if (massageActionInfo == null)
					{
						break;
					}
					if (!massageActionInfo.IsSelf)
					{
						if (list == null)
						{
							break;
						}
						list.Add(num);
					}
					num++;
					num2 = num;
					continue;
				}
				return list;
			}
		}
		return (List<int>)(object)new NullReferenceException();
	}

	private unsafe void RefreshRejectChance()
	{
		//IL_00b7: Expected Obj, but got I4
		//IL_00a5: Expected I4, but got Obj
		//IL_01c4: Expected F4, but got I4
		//IL_01cc: Expected Obj, but got Ref
		//IL_01fd: Expected Obj, but got I4
		//IL_02a8: Expected VT, but got Ref
		List<string> list = selectedKeys;
		bool flag = list._size == 0;
		int num;
		bool flag2;
		if (list._size <= 0)
		{
			num = 0;
			flag2 = false;
		}
		else
		{
			bool isOn = MRouteMassage.IsOn;
			flag2 = (byte)((isOn ? 1u : 0u) ^ 1u) != 0;
			num = 0;
			if (!flag)
			{
				List<string> playableKeys = GetPlayableKeys();
				List<MassageActionInfo> infos = GetInfos(playableKeys);
				num = (int)infos;
			}
		}
		List<MassageActionInfo> allInfos = (List<MassageActionInfo>)num;
		if ((object)SelfActions.Instance != null)
		{
			SelfActions.Instance.RefreshDetectChance(allInfos);
		}
		if (!(rejectChanceText != null))
		{
			return;
		}
		GameObject gameObject = rejectChanceText.gameObject;
		gameObject.SetActive(flag2);
		if (flag2)
		{
			List<int> list2 = MassageIndices(allInfos);
			Converter<int, MassageActionInfo> converter = (int i) => (MassageActionInfo)((allInfos != null) ? ((object)allInfos[i]) : ((object)new NullReferenceException()));
			List<MassageActionInfo> actions = list2.ConvertAll(converter);
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			List<MassageActionInfo> awakeActions = MassageRejection.GetAwakeActions(actions, massageStateManager.State, out var awakeIndex);
			float num2;
			if (awakeActions._size == 0)
			{
				num2 = 0f;
				object obj = (object)(&awakeIndex);
			}
			else
			{
				MassageStateManager massageStateManager2 = MassageStateManager.Instance;
				float percent = MassageRejection.GetPercent(awakeActions, massageStateManager2.State);
				num2 = percent;
				object obj = 0;
			}
			string text = LanguageManager.GetText("reject_chance_label");
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			string text2 = $"{text} : {arg}%";
			rejectChanceText.text = text2;
			if (!(num2 < rejectChanceDangerThreshold) || !(num2 < rejectChanceWarningThreshold))
			{
			}
			object obj2 = default;
			rejectChanceText.color = (Color)(&obj2);
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				rejectChanceText.font = currentFont;
			}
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

	private unsafe void OnActionStarted(int index, string actionKey, float duration, bool isRejectedAction)
	{
		//IL_0057: Expected VT, but got Ref
		//IL_0065: Expected Obj, but got I4
		//IL_00d7: Expected Obj, but got I4
		//IL_0044: Expected VT, but got Ref
		//IL_0113: Expected Obj, but got I4
		//IL_01d5: Expected Obj, but got I4
		//IL_02a5: Expected F4, but got I4
		//IL_050e: Expected Obj, but got I4
		//IL_03cb: Expected Obj, but got I
		//IL_03db: Expected Obj, but got I
		//IL_0439: Expected Obj, but got I
		//IL_06cf: Expected Obj, but got I4
		//IL_06ed: Expected Obj, but got I
		float scale = PlaybackSpeedButton.Scale;
		float duration2 = duration / scale;
		bool flag = default;
		Color? color = default;
		string idleName = default;
		if (flag)
		{
			color = (Color)(&idleName);
		}
		SetHighlight(index, (Color?)(object)(&color));
		object obj = index + 1;
		float num = actionCostSeconds / 60f;
		float num2 = num * (float)obj;
		float num3 = comboStartTime - num2;
		if (0f > num3)
		{
		}
		bool flag2 = timeGaugeUI != null;
		bool flag3 = !flag2;
		object obj2 = 0;
		if (!flag3)
		{
			num2 = actionCostSeconds / 60f;
			timeGaugeUI.Drain(num2, duration2);
			obj2 = 0;
		}
		string currentPosePath = bodyPoseController.CurrentPosePath;
		MassageActionInfo massageActionInfo = MassageActionTable.Find(currentPosePath, actionKey);
		if (massageActionInfo == null)
		{
			return;
		}
		if (!massageActionInfo.IsSelf)
		{
			string text = actionKey;
			if (!flag)
			{
				MassageProgress.AddExp(massageActionInfo.part, massageActionInfo.number);
				HStatus.OnMassageTouch(massageActionInfo.pose, massageActionInfo.key, massageActionInfo.part);
				obj2 = 0;
				text = actionKey;
			}
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			int actionsDone = massageState.actionsDone + 1;
			massageState.actionsDone = actionsDone;
			if (flag)
			{
				int actionsRejected = massageState.actionsRejected + 1;
				massageState.actionsRejected = actionsRejected;
			}
			bool flag4 = MassageState.IsDozingOrAsleep(massageState.relaxation);
			bool flag5;
			if (flag4)
			{
				string idleAnimationName = MassageState.GetIdleAnimationName(massageState, 0f);
				flag5 = flag4;
				num2 = 0f;
				idleName = idleAnimationName;
			}
			else
			{
				flag5 = false;
				idleName = null;
			}
			bool startsPain;
			if (!flag && PartCondition.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502750");
				PartCondition partCondition = default;
				startsPain = partCondition.WillStartPain(massageActionInfo.pose, text, massageActionInfo.part);
			}
			else
			{
				startsPain = false;
			}
			string part = massageActionInfo.part;
			MassageLevelEffects.Apply(massageState, massageActionInfo.level, massageActionInfo.part, startsPain);
			if ((object)PartCondition.Instance != null)
			{
				bool rejected = default;
				float timeAtActionEnd = default;
				PartCondition.Instance.OnActionStarted(massageActionInfo.pose, text, massageActionInfo.part, rejected, timeAtActionEnd);
				part = text;
			}
			if (!flag)
			{
				ArinMood arinMood = ArinMood.Instance;
				if ((object)ArinMood.Instance != null)
				{
					MassageStateManager massageStateManager2 = MassageStateManager.Instance;
					MassageState massageState2 = massageStateManager2.State;
					List<int> recentLevels = massageState2.recentLevels;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v263 @ rcx_v83 (System.Collections.Generic.List`1<System.Int32>)+1C]");
					_ = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v263 @ rcx_v83 (System.Collections.Generic.List`1<System.Int32>)+10]");
					object obj3 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v263 @ rcx_v83 (System.Collections.Generic.List`1<System.Int32>)+18]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v263 @ rcx_v83 (System.Collections.Generic.List`1<System.Int32>)+18]");
					nint num4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v190 @ r9_v19+18]");
					if (num4 >= 0)
					{
						recentLevels.AddWithResize(massageActionInfo.level);
					}
					else
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v263 @ rcx_v83 (System.Collections.Generic.List`1<System.Int32>)+18]");
						object obj5 = (nint)0 + (nint)1;
						_ = massageActionInfo.level;
					}
					while (true)
					{
						MassageStateManager massageStateManager3 = MassageStateManager.Instance;
						MassageState massageState3 = massageStateManager3.State;
						part = (string)(object)massageState3.recentLevels;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v224 @ r8_v17 (System.String)+18]");
						if ((nint)0 <= (nint)arinMood.window)
						{
							break;
						}
						MassageStateManager massageStateManager4 = MassageStateManager.Instance;
						MassageState massageState4 = massageStateManager4.State;
						massageState4.recentLevels.RemoveAt(0);
					}
					ArinMood.Instance.Refresh();
				}
			}
			ArinRequest arinRequest = ArinRequest.Instance;
			bool flag6 = (object)ArinRequest.Instance == null;
			string text2 = null;
			if (!flag6)
			{
				ArinRequest._003C_003Ec__DisplayClass102_0 CS_0024_003C_003E8__locals2 = new ArinRequest._003C_003Ec__DisplayClass102_0();
				CS_0024_003C_003E8__locals2.part = massageActionInfo.part;
				object obj6 = arinRequest.inCombo & flag;
				if (obj6 != null)
				{
					arinRequest.comboRejected = true;
				}
				bool inCombo = arinRequest.inCombo;
				bool flag7 = flag;
				if (!inCombo)
				{
					flag7 = true;
				}
				if (!flag7)
				{
					Predicate<ArinRequest.Entry> match = (Predicate<object>)((ArinRequest.Entry e) =>
					{
						//IL_0048: Expected I4, but got Obj
						if (e == null)
						{
							NullReferenceException ex = new NullReferenceException();
							return (byte)(int)ex != 0;
						}
						return e.part == CS_0024_003C_003E8__locals2.part;
					});
					ArinRequest.Entry entry = arinRequest.entries.Find(match);
					if (entry != null)
					{
						int played = entry.played + 1;
						entry.played = played;
					}
				}
				text2 = null;
			}
			if (gaugeUI != null)
			{
				gaugeUI.RefreshAll(immediate: false, duration2);
			}
			bodyPoseController.ApplyArousalBody();
			massageState.lastActionRejected = flag;
			massageState.sulkingAfterIgnoredOrder = false;
			if (!flag5)
			{
				bodyPoseController.RefreshComfortIdle();
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				int reactionCategory = MassageLevelEffects.GetReactionCategory(massageActionInfo.level, flag, nowPlayer.affection, massageState.arousal);
				UnityEngine.Object obj7 = PartCondition.Instance;
				string text3;
				if (!(PartCondition.Instance != null))
				{
					text3 = text2;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v166 @ rbx_v14 (UnityEngine.Object)+88]");
					bool flag8 = (nint)0 != 0;
					text3 = (string)1;
					if (!flag8)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v166 @ rbx_v14 (UnityEngine.Object)+89]");
						text3 = (string)0;
					}
				}
				bool flag9 = text3 == null;
				bool pain = !flag9;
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
			int actionsDone2 = massageState5.actionsDone + 1;
			massageState5.actionsDone = actionsDone2;
			if (flag)
			{
				int actionsRejected2 = massageState5.actionsRejected + 1;
				massageState5.actionsRejected = actionsRejected2;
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

	private unsafe void SetHighlight(int index, Color? color = null)
	{
		//IL_001f: Expected VT, but got Ref
		//IL_0032: Invalid comparison between VT and I4
		//IL_0053: Expected VT, but got Ref
		//IL_0066: Expected VT, but got Ref
		Color? color2 = default;
		FadeBackground(highlightedIndex, 0f, (Color?)(object)(&color2));
		highlightedIndex = index;
		if ((Color)color != (Color)(object)0)
		{
		}
		object obj = default;
		color2 = (Color)(&obj);
		object obj2 = default;
		FadeBackground(index, 1f, (Color?)(object)(&obj2));
	}

	private unsafe void FadeBackground(int index, float targetAlpha, Color? color = null)
	{
		//IL_00b7: Invalid comparison between VT and I4
		//IL_00d4: Expected Ref, but got VT
		//IL_0131: Expected VT, but got Ref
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
			if ((Color)color != (Color)(object)0)
			{
				Color value = ((Color?*)color)->Value;
				Image[] array3 = orderBackgrounds;
				Color color2 = array3[index].color;
				Image[] array4 = orderBackgrounds;
				Image image = array4[index];
				object obj = default;
				image.color = (Color)(&obj);
			}
			Coroutine[] array5 = backgroundFadeRoutines;
			_003CFadeBackgroundRoutine_003Ed__74 obj2 = new _003CFadeBackgroundRoutine_003Ed__74(0);
			obj2._003C_003E1__state = 0;
			obj2._003C_003E4__this = this;
			obj2.targetAlpha = targetAlpha;
			obj2.index = index;
			Coroutine coroutine = StartCoroutine(obj2);
			array5[index] = coroutine;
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
		//IL_0732: Expected I, but got Obj
		//IL_0026: Expected I, but got Obj
		//IL_0062: Expected I, but got Obj
		//IL_00ce: Expected I, but got Obj
		//IL_0154: Expected Obj, but got VT
		//IL_0303: Expected I, but got Obj
		//IL_0330: Expected I, but got Obj
		//IL_01a7: Expected Obj, but got VT
		//IL_038f: Expected I, but got Obj
		//IL_03ca: Expected I, but got Obj
		//IL_0524: Expected I, but got Obj
		//IL_02ae: Expected Obj, but got I4
		//IL_055f: Expected I, but got Obj
		//IL_046c: Expected Obj, but got I4
		//IL_0487: Unknown result type (might be due to invalid IL or missing references)
		//IL_048c: Expected I, but got Unknown
		//IL_042a: Expected I, but got Obj
		//IL_026d: Expected Obj, but got I4
		nint num = (nint)typeof(MassageStateManager);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v58 @ rax_v3 (Il2CppClass<MassageStateManager>)+B8]");
		nint num2 = 0;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		List<string> list3;
		string text2;
		List<string> list4;
		if ((object)MassageStateManager.Instance != null)
		{
			bool flag = massageStateManager.State == null;
			num2 = (nint)massageStateManager.State;
			if (!flag)
			{
				List<KeyValuePair<string, int>> list = massageStateManager.State.ApplyLevelUps();
				bool flag2 = list == null;
				num2 = (nint)massageStateManager.State;
				if (!flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v148 @ rax_v18 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<System.String, System.Int32>>)+18]");
					if ((nint)0 == 0)
					{
						return;
					}
					List<string> list2 = new List<string>();
					list3 = new List<string>();
					bool flag3 = (object)bodyPoseController == null;
					num2 = (nint)bodyPoseController;
					if (!flag3)
					{
						string currentPosePath = bodyPoseController.CurrentPosePath;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
						string pose = currentPosePath;
						List<KeyValuePair<string, int>>.Enumerator enumerator = default;
						KeyValuePair<string, int> pair = default;
						object arg = default;
						while (enumerator.MoveNext())
						{
							_003C_003Ec__DisplayClass77_0 CS_0024_003C_003E8__locals4 = new _003C_003Ec__DisplayClass77_0();
							if (CS_0024_003C_003E8__locals4 != null)
							{
								CS_0024_003C_003E8__locals4.pair = pair;
								string key = "part_" + (string)CS_0024_003C_003E8__locals4.pair;
								string text = LanguageManager.GetText(key);
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								string item = $"{text} Lv{arg}";
								List<MassageActionInfo> actions = MassageActionTable.GetActions(pose, (string)CS_0024_003C_003E8__locals4.pair);
								Predicate<MassageActionInfo> match = (Predicate<object>)((MassageActionInfo a) =>
								{
									//IL_0041: Expected I4, but got Obj
									//IL_001f: Expected Obj, but got I
									if (a == null)
									{
										NullReferenceException ex = new NullReferenceException();
										return (byte)(int)ex != 0;
									}
									int number = a.number;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ActionOrderManager+<>c__DisplayClass77_0)+18]");
									object obj4 = (nint)number - (nint)0;
									return obj4 == null;
								});
								if (actions != null)
								{
									MassageActionInfo massageActionInfo = actions.Find(match);
									if (massageActionInfo != null && massageActionInfo.DemoLocked)
									{
										if (list3 == null)
										{
											throw new NullReferenceException();
										}
										list3.Add(item);
										object obj = 0;
										pose = currentPosePath;
									}
									else
									{
										if (list2 == null)
										{
											throw new NullReferenceException();
										}
										list2.Add(item);
										object obj = 0;
										pose = currentPosePath;
									}
									continue;
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						enumerator.Dispose();
						if (MassageTutorial.IsGuiding)
						{
							return;
						}
						text2 = LanguageManager.GetText("list_separator");
						list4 = new List<string>();
						bool flag4 = list2 == null;
						num2 = (nint)list4;
						if (!flag4)
						{
							bool flag5 = list2._size <= 0;
							num2 = (nint)list4;
							if (flag5)
							{
								goto IL_0491;
							}
							string text3 = LanguageManager.GetText("unlock_toast");
							string arg2 = string.Join(text2, list2);
							string item2 = string.Format(text3, arg2);
							bool flag6 = list4 == null;
							num2 = (nint)text3;
							if (!flag6)
							{
								int version = list4._version + 1;
								list4._version = version;
								num2 = (nint)list4._items;
								if (list4._items != null)
								{
									int size = list4._size;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v156 @ rcx_v9 (Il2CppStaticFields<MassageStateManager>)+18]");
									if ((nint)size >= (nint)0)
									{
										((List<object>)(object)list4).AddWithResize((object)item2);
										num2 = (nint)list4;
									}
									else
									{
										int size2 = list4._size + 1;
										list4._size = size2;
										object obj2 = list4._size * 8;
										object obj3 = (object)list4._items + obj2;
										num2 = (nint)(obj3 + 32);
									}
									goto IL_0491;
								}
							}
						}
					}
				}
			}
		}
		goto IL_0644;
		IL_0644:
		throw new NullReferenceException();
		IL_05eb:
		TipToast instance = TipToast.Instance;
		if ((object)instance == null)
		{
			return;
		}
		string message = string.Join("\n", list4);
		Func<bool> ready = _003C_003Ec._003C_003E9__77_0;
		if (_003C_003Ec._003C_003E9__77_0 == null)
		{
			ready = (_003C_003Ec._003C_003E9__77_0 = () =>
			{
				//IL_005f: Expected I4, but got Obj
				if (ArinRequest.Instance == null)
				{
					return true;
				}
				ArinRequest arinRequest = ArinRequest.Instance;
				if ((object)ArinRequest.Instance == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				return !arinRequest.IsShowingResult;
			});
		}
		instance.ShowTextWhen(message, ready);
		return;
		IL_0491:
		if (list3 != null)
		{
			if (list3._size <= 0)
			{
				goto IL_05eb;
			}
			string text4 = LanguageManager.GetText("unlock_toast_demo");
			string arg3 = string.Join(text2, list3);
			string item3 = string.Format(text4, arg3);
			bool flag7 = list4 == null;
			num2 = (nint)text4;
			if (!flag7)
			{
				int version2 = list4._version + 1;
				list4._version = version2;
				num2 = (nint)list4._items;
				if (list4._items != null)
				{
					int size3 = list4._size;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v156 @ rcx_v9 (Il2CppStaticFields<MassageStateManager>)+18]");
					if ((nint)size3 >= (nint)0)
					{
						((List<object>)(object)list4).AddWithResize((object)item3);
					}
					else
					{
						int size4 = list4._size + 1;
						list4._size = size4;
					}
					goto IL_05eb;
				}
			}
		}
		goto IL_0644;
	}

	public void TryEnterSMNow()
	{
		//IL_0173: Expected Obj, but got I4
		//IL_01a3: Expected Obj, but got I4
		//IL_01e6: Expected Obj, but got I4
		if (IsConfirming || isEnding || IsRageTalking || !(SMMassage.Instance != null))
		{
			return;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
		SMMassage sMMassage = default;
		if (sMMassage.ShouldEnter())
		{
			IsConfirming = true;
			ClearSelection();
			bool flag = bodyPoseController != null;
			bool flag2 = !flag;
			UnityEngine.Object obj = null;
			if (!flag2)
			{
				bodyPoseController.HideCurrentTargets();
				obj = null;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502610");
			UnityEngine.Object obj2 = default;
			if (obj2 != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502610");
				ActionListPanel actionListPanel = default;
				actionListPanel.Hide();
			}
			bool flag3 = uiManager != null;
			bool flag4 = !flag3;
			bool flag5 = false;
			object obj3 = 0;
			if (!flag4)
			{
				uiManager.SetNextButtonLocked(locked: true);
				flag5 = true;
				obj3 = 0;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
			SleepCutController sleepCutController = default;
			if ((object)sleepCutController != null)
			{
				sleepCutController.Refresh();
				obj3 = 0;
			}
			_003CEnterSMNowRoutine_003Ed__79 obj4 = new _003CEnterSMNowRoutine_003Ed__79(0);
			obj4._003C_003E1__state = 0;
			obj4._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj4);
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

	public unsafe void EndSession(float delay)
	{
		//IL_003f: Expected VT, but got Ref
		//IL_003f: Expected I4, but got I8
		if (!isEnding)
		{
			isEnding = true;
			IsConfirming = true;
			ResetSelectionState();
			ClearOrderTexts();
			object obj = default;
			SetHighlight(-1, (Color?)(object)(&obj));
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
			if ((object)SleepCutController.Instance != null)
			{
				SleepCutController.Instance.Refresh();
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

	public unsafe void ClearSelection()
	{
		//IL_0024: Expected VT, but got Ref
		//IL_0024: Expected I4, but got I8
		ResetSelectionState();
		ClearOrderTexts();
		object obj = default;
		SetHighlight(-1, (Color?)(object)(&obj));
	}

	private void ResetSelectionState()
	{
		List<string> list = selectedKeys;
		int version = list._version + 1;
		list._version = version;
		list._size = 0;
		if (list._size > 0)
		{
			Array.Clear(list._items, 0, list._size);
		}
		if (timeGaugeUI != null)
		{
			timeGaugeUI.ClearPreview();
		}
		UpdateButtonStates();
		RefreshRejectChance();
	}

	private void ClearOrderTexts()
	{
		//IL_0091: Expected Obj, but got I4
		//IL_009a: Expected Obj, but got I4
		//IL_0065: Unknown result type (might be due to invalid IL or missing references)
		//IL_006a: Expected Obj, but got Unknown
		LocalizedText[] array = orderTexts;
		object obj = 0;
		object obj2 = 0;
		while ((nint)obj2 < array.Length)
		{
			if (array[obj] != null)
			{
				array[obj].SetKey("");
			}
			obj++;
			obj2 = obj;
		}
		RefreshJumpColors();
	}

	private unsafe void RefreshJumpColors()
	{
		//IL_009b: Expected Obj, but got I4
		//IL_01e5: Expected Obj, but got I4
		//IL_0202: Expected F4, but got I
		//IL_020f: Expected I, but got Obj
		//IL_01c3: Expected F4, but got VT
		//IL_03b3: Unknown result type (might be due to invalid IL or missing references)
		//IL_03b8: Expected I4, but got Unknown
		//IL_03cd: Expected I, but got Obj
		//IL_03dd: Expected Obj, but got I
		//IL_0426: Expected I, but got Obj
		if (orderTextColors == null || SRouteMassage.IsOn)
		{
			return;
		}
		List<MassageActionInfo> infos = GetInfos(selectedKeys);
		List<MassageActionInfo> infos2 = infos;
		List<int> list = MassageIndices(infos2);
		Converter<int, MassageActionInfo> converter = (int i) => (MassageActionInfo)((infos2 != null) ? ((object)infos2[i]) : ((object)new NullReferenceException()));
		List<MassageActionInfo> actions = list.ConvertAll(converter);
		LocalizedText[] array = orderTexts;
		int num = 0;
		object obj = 0;
		for (int num2 = 0; num2 < array.Length; array = orderTexts, num++, num2 = num)
		{
			LocalizedText[] array2 = orderTexts;
			UnityEngine.Object obj2;
			if (array2[num] != null)
			{
				LocalizedText[] array3 = orderTexts;
				Text component = array3[num].GetComponent<Text>();
				obj2 = component;
			}
			else
			{
				obj2 = null;
			}
			if (!(obj2 != null))
			{
				continue;
			}
			int num3 = list.IndexOf(num);
			float num4;
			if (!MRouteMassage.IsOn && num3 >= 0 && MassageRejection.IsJump(actions, num3))
			{
				num4 = (float)rejectHighlightColor;
			}
			else
			{
				Color[] array4 = orderTextColors;
				object obj3 = num + 2;
				object obj4 = obj3 + obj3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v297 @ rcx_v46 (UnityEngine.Color[])+v744 @ rax_v55*8]");
				num4 = 0f;
			}
			nint num5 = (nint)obj2;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v757 @ r8_v13 (Il2CppClass<UnityEngine.Object>)+2A8] (should have been resolved before IL gen)");
			UnityEngine.Object obj5;
			if (slotLevels != null)
			{
				Text[] array5 = slotLevels;
				obj5 = array5[num];
			}
			else
			{
				obj5 = null;
			}
			bool flag = obj5 != null;
			float num6 = num4;
			if (!flag)
			{
				continue;
			}
			bool flag2;
			if (!MRouteMassage.IsOn)
			{
				List<MassageActionInfo> list2 = infos2;
				if (num < list2._size)
				{
					MassageActionInfo massageActionInfo = list2[num];
					if (massageActionInfo != null)
					{
						MassageActionInfo massageActionInfo2 = infos2[num];
						bool isSelf = massageActionInfo2.IsSelf;
						flag2 = (byte)((isSelf ? 1u : 0u) ^ 1u) != 0;
						goto IL_034f;
					}
				}
			}
			flag2 = false;
			goto IL_034f;
			IL_034f:
			GameObject gameObject = ((Component)obj5).gameObject;
			gameObject.SetActive(flag2);
			bool flag3 = !flag2;
			num6 = num4;
			if (!flag3)
			{
				MassageActionInfo massageActionInfo3 = infos2[num];
				int num7 = massageActionInfo3 + 40;
				string text = ((int*)num7)->ToString();
				nint num8 = (nint)obj5;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v864 @ r8_v19 (Il2CppClass<UnityEngine.Object>)+5E8]");
				obj = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v864 @ r8_v19 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
				MassageActionInfo massageActionInfo4 = infos2[num];
				Color color = IntensityBadge.ColorFor(massageActionInfo4.level);
				nint num9 = (nint)obj5;
				num4 = color.r;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v874 @ r8_v23 (Il2CppClass<UnityEngine.Object>)+2A8] (should have been resolved before IL gen)");
				num6 = color.r;
			}
		}
	}

	private unsafe Text CreateSlotLevel(Transform slot, Font font)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_0042: Expected VT, but got Obj
		//IL_0075: Expected I, but got Obj
		//IL_0085: Expected Obj, but got I
		//IL_00ae: Expected VT, but got Obj
		//IL_00ff: Expected VT, but got Obj
		//IL_012d: Expected I, but got Obj
		//IL_013d: Expected Obj, but got I
		//IL_01b7: Expected VT, but got Obj
		//IL_01e5: Expected I, but got Obj
		//IL_01f5: Expected Obj, but got I
		//IL_0294: Expected I, but got Obj
		//IL_02a5: Expected VT, but got Obj
		//IL_02dc: Expected I, but got Obj
		//IL_02f2: Expected VT, but got Obj
		//IL_05b1: Expected I, but got Obj
		//IL_05bf: Expected I, but got Obj
		//IL_03de: Expected I, but got Obj
		//IL_03e4: Expected Obj, but got I
		//IL_03ec: Expected VT, but got Obj
		//IL_0465: Expected I, but got Obj
		//IL_0475: Expected Obj, but got I
		//IL_04ac: Expected I, but got Obj
		//IL_04b2: Expected Obj, but got I
		//IL_04ba: Expected VT, but got Obj
		//IL_04d5: Expected VT, but got Ref
		Type[] array = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Font font2 = font;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (flag)
		{
			goto IL_04fa;
		}
		if ((object)typeFromHandle != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v200 @ rdx_v45 (Il2CppClass<System.Type[]>)+40]");
			text = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj = default;
			bool flag2 = obj == null;
			font2 = font;
			runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
			if (flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				Type type = default;
				throw type;
			}
		}
		if (array.Length > 0)
		{
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v426 @ rdx_v43 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				font2 = font;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			if (array.Length > 1)
			{
				array[1] = typeFromHandle2;
				Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Outline));
				if ((object)typeFromHandle3 != null)
				{
					nint num3 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v541 @ rdx_v41 (Il2CppClass<System.Type[]>)+40]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj5 = default;
					bool flag4 = obj5 == null;
					font2 = font;
					Type type4 = typeFromHandle3;
					if (flag4)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj6 = default;
						throw obj6;
					}
				}
				if (array.Length > 2)
				{
					array[2] = typeFromHandle3;
					GameObject gameObject = new GameObject("IntensityNumber", array);
					bool flag5 = (object)gameObject == null;
					font2 = (Font)(object)array;
					nint num4 = unchecked((nint)null);
					text = "IntensityNumber";
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						Transform transform = gameObject.transform;
						bool flag6 = (object)transform == null;
						font2 = (Font)(object)array;
						num4 = unchecked((nint)null);
						text = (string)(object)typeof(RectTransform);
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag6)
						{
							bool flag7 = (object)transform.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag7)
							{
								transform2 = transform;
							}
							bool flag8 = (object)transform2 == null;
							font2 = (Font)(object)array;
							num4 = unchecked((nint)null);
							nint num5 = (nint)typeof(RectTransform);
							if (flag8)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								goto IL_053f;
							}
							transform2.SetParent(slot, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).anchoredPosition = vector;
							float num6 = (float)slotLevelFontSize * 1.4f;
							((RectTransform)transform2).sizeDelta = vector;
							Text component = gameObject.GetComponent<Text>();
							bool flag9 = (object)component == null;
							Vector2 vector2 = vector;
							font2 = null;
							num4 = unchecked((nint)null);
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag9)
							{
								component.font = font;
								component.fontSize = slotLevelFontSize;
								component.fontStyle = FontStyle.Bold;
								component.alignment = TextAnchor.UpperRight;
								component.horizontalOverflow = HorizontalWrapMode.Overflow;
								component.verticalOverflow = VerticalWrapMode.Overflow;
								nint num7 = (nint)component;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v649 @ r8_v20 (Il2CppClass<UnityEngine.UI.Text>)+2D0]");
								font2 = (Font)0;
								component.raycastTarget = false;
								Outline component2 = gameObject.GetComponent<Outline>();
								bool flag10 = (object)component2 == null;
								vector2 = vector;
								num4 = unchecked((nint)null);
								text = (string)0;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (!flag10)
								{
									object obj7 = default;
									component2.effectColor = (Color)(&obj7);
									component2.effectDistance = vector;
									gameObject.SetActive(value: false);
									return component;
								}
							}
						}
					}
					goto IL_04fa;
				}
			}
		}
		goto IL_053f;
		IL_053f:
		return (Text)(object)new IndexOutOfRangeException();
		IL_04fa:
		throw new NullReferenceException();
	}

	public bool CanReorder(int index)
	{
		//IL_016f: Expected I4, but got Obj
		//IL_00d1: Expected Obj, but got I4
		//IL_00f1: Unknown result type (might be due to invalid IL or missing references)
		//IL_00f6: Expected I4, but got Unknown
		bool isOn = SRouteMassage.IsOn;
		if (!isOn && IsConfirming == isOn && !IsRageTalking && !MassageTutorial.IsGuiding && index >= 0)
		{
			List<string> list = selectedKeys;
			if (selectedKeys == null)
			{
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			if (index < list._size)
			{
				object obj = list._size - 1;
				int num = list._size ^ 1;
				int num2 = list._size ^ obj;
				int num3 = num & num2;
				bool flag = num3 < 0;
				bool flag2 = (nint)obj < 0;
				bool flag3 = obj == null;
				bool flag4 = flag2 == flag;
				bool flag5 = !flag3;
				return flag5 & flag4;
			}
		}
		return false;
	}

	public int SlotIndexAt(Vector2 screenPosition, Camera eventCamera)
	{
		//IL_021d: Expected I4, but got I8
		//IL_0251: Expected I4, but got Obj
		LocalizedText[] array = orderTexts;
		int num = 0;
		int num2 = 0;
		while (true)
		{
			if (num2 < array.Length)
			{
				LocalizedText[] array2 = orderTexts;
				if (num < array2.Length)
				{
					UnityEngine.Object obj;
					if (array2[num] != null)
					{
						LocalizedText[] array3 = orderTexts;
						if (num >= array3.Length)
						{
							goto IL_0243;
						}
						Transform transform = array3[num].transform;
						Transform parent = transform.parent;
						bool flag = (object)parent == null;
						obj = null;
						if (!flag)
						{
							bool flag2 = (object)parent.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag2)
							{
								transform2 = parent;
							}
							obj = transform2;
						}
					}
					else
					{
						obj = null;
					}
					if (!(obj != null) || !RectTransformUtility.RectangleContainsScreenPoint((RectTransform)obj, screenPosition, eventCamera))
					{
						array = orderTexts;
						num++;
						num2 = num;
						continue;
					}
					List<string> list = selectedKeys;
					int num3 = list._size - 1;
					if (num >= num3)
					{
						num = num3;
					}
					break;
				}
				goto IL_0243;
			}
			return -1;
			IL_0243:
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (int)ex;
		}
		return num;
	}

	public Text GetOrderLabel(int index)
	{
		if (index >= 0)
		{
			LocalizedText[] array = orderTexts;
			if (orderTexts != null)
			{
				if (index >= array.Length || !(array[index] != null))
				{
					goto IL_00ee;
				}
				LocalizedText[] array2 = orderTexts;
				if (orderTexts != null && (object)array2[index] != null)
				{
					return array2[index].GetComponent<Text>();
				}
			}
			return (Text)(object)new NullReferenceException();
		}
		goto IL_00ee;
		IL_00ee:
		return null;
	}

	public unsafe void ShowDropTarget(int index)
	{
		//IL_000e: Expected VT, but got Ref
		object obj = default;
		SetHighlight(index, (Color?)(object)(&obj));
	}

	public void MoveSelected(int from, int to)
	{
		if (from == to || from < 0 || to < 0)
		{
			return;
		}
		List<string> list = selectedKeys;
		if (from >= list._size || to >= list._size)
		{
			return;
		}
		string item = list[from];
		selectedKeys.RemoveAt(from);
		((List<object>)(object)selectedKeys).Insert(to, (object)item);
		List<string> list2 = selectedKeys;
		int num = 0;
		int num2 = 0;
		while (num < list2._size)
		{
			LocalizedText[] array = orderTexts;
			if (array[num2] != null)
			{
				LocalizedText[] array2 = orderTexts;
				string text = selectedKeys[num2];
				string newKey = "action_" + text;
				array2[num2].SetKey(newKey);
			}
			list2 = selectedKeys;
			num2++;
			num = num2;
		}
		RefreshJumpColors();
		UpdateButtonStates();
		RefreshRejectChance();
	}

	private void UpdateButtonStates()
	{
		//IL_00c6: Expected Obj, but got I4
		//IL_00f6: Expected Obj, but got I4
		//IL_0116: Unknown result type (might be due to invalid IL or missing references)
		//IL_011b: Expected I4, but got Unknown
		//IL_016c: Expected Obj, but got I4
		if (reloadButton != null)
		{
			List<string> list = selectedKeys;
			bool interactable;
			if (list._size <= 0)
			{
				interactable = false;
			}
			else
			{
				bool isGuiding = MassageTutorial.IsGuiding;
				interactable = (byte)((isGuiding ? 1u : 0u) ^ 1u) != 0;
			}
			reloadButton.interactable = interactable;
		}
		bool flag = confirmButton != null;
		bool flag2 = !flag;
		object obj = 0;
		if (!flag2)
		{
			List<string> list2 = selectedKeys;
			object obj2 = list2._size - 6;
			int num = list2._size ^ 6;
			int num2 = list2._size ^ obj2;
			int num3 = num & num2;
			bool flag3 = num3 < 0;
			bool flag4 = (nint)obj2 < 0;
			bool interactable2 = flag4 == flag3;
			confirmButton.interactable = interactable2;
			obj = 0;
		}
		Action selectionChanged = ActionOrderManager.m_SelectionChanged;
		if (ActionOrderManager.m_SelectionChanged != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v252.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
		}
	}

	public ActionOrderManager()
	{
		//IL_008c: Expected VT, but got I8
		//IL_00ea: Expected I4, but got I8
		LocalizedText[] array = new LocalizedText[6];
		orderTexts = array;
		Image[] array2 = new Image[6];
		orderBackgrounds = array2;
		confirmDelay = 0.3f;
		actionCostSeconds = 40f;
		rejectWaitSecondsPerAction = 1.5f;
		Color color = default;
		rejectHighlightColor = color;
		rejectChanceSafeColor = color;
		rejectChanceWarningThreshold = 40f;
		rejectChanceDangerThreshold = 70f;
		rejectChanceWarningColor = color;
		highlightFadeDuration = 0.25f;
		slotLevelFontSize = 20;
		slotLevelOffset = (Vector2)3240099840L;
		defaultHighlightColor = color;
		_ = 3229614080L;
		selectedKeys = new List<string>();
		backgroundFadeRoutines = new Coroutine[6];
		highlightedIndex = -1;
	}
}
