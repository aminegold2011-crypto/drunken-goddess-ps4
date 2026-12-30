using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Rendering;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

public class SRouteMassage : MonoBehaviour
{
	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static Converter<MassageActionInfo, string> _003C_003E9__67_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal string _003CBuildCombo_003Eb__67_0(MassageActionInfo a)
		{
			if (a != null)
			{
				return a.key;
			}
			return (string)(object)new NullReferenceException();
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass56_0
	{
		public SRouteMassage _003C_003E4__this;

		public float arousalAtStart;
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass56_1
	{
		public int filled;

		public _003C_003Ec__DisplayClass56_0 CS_0024_003C_003E8__locals1;

		internal void _003CTurnRoutine_003Eb__0(float duration)
		{
			//IL_0030: Unknown result type (might be due to invalid IL or missing references)
			//IL_0035: Expected Obj, but got Unknown
			_003C_003Ec__DisplayClass56_0 obj = CS_0024_003C_003E8__locals1;
			SRouteMassage sRouteMassage = obj._003C_003E4__this;
			object obj2 = filled * sRouteMassage.arousalPerClear;
			float num = (float)obj2 / 6f;
			float value = num + obj.arousalAtStart;
			sRouteMassage.SetArousal(value, duration);
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass63_0
	{
		public SRouteMassage _003C_003E4__this;

		public Action<float> onStarted;

		public MassageActionInfo info;

		public string key;

		public bool done;

		internal void _003CPlayAction_003Eb__0(int index, float duration)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			int actionsDone = massageState.actionsDone + 1;
			massageState.actionsDone = actionsDone;
			Action<float> action = onStarted;
			if (onStarted != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v248 @ rcx_v7 (System.Action`1<System.Single>)+18] (should have been resolved before IL gen)");
			}
			if (info != null)
			{
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				SRouteMassage sRouteMassage = _003C_003E4__this;
				MassageActionInfo massageActionInfo = info;
				MassageStateManager massageStateManager2 = MassageStateManager.Instance;
				MassageState massageState2 = massageStateManager2.State;
				int reactionCategory = MassageLevelEffects.GetReactionCategory(massageActionInfo.level, isRejected: false, nowPlayer.affection, massageState2.arousal);
				sRouteMassage.body.PlayFaceReaction(key, reactionCategory);
			}
		}

		internal void _003CPlayAction_003Eb__1()
		{
			done = true;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass67_0
	{
		public MassageActionInfo action;

		internal bool _003CBuildCombo_003Eb__1(MassageActionInfo a)
		{
			//IL_0074: Expected I4, but got Obj
			if (a != null)
			{
				MassageActionInfo massageActionInfo = action;
				if (action != null)
				{
					return a.key == massageActionInfo.key;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	[CompilerGenerated]
	private sealed class _003CAfterSMRoutine_003Ed__61 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SRouteMassage _003C_003E4__this;

		private RageReaction _003Crage_003E5__2;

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
		public _003CAfterSMRoutine_003Ed__61(int _003C_003E1__state)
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
			//IL_0042: Expected I4, but got I8
			//IL_016e: Expected I4, but got I8
			//IL_0262: Expected I4, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7401]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			SRouteMassage sRouteMassage = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((sRouteMassage.movedPoseInSM ? 1 : 0) != _003C_003E1__state)
				{
					_003Crage_003E5__2 = RageReaction.Instance;
					if ((object)_003Crage_003E5__2 != null)
					{
						_003Crage_003E5__2.BeginTalk();
					}
					if ((object)sRouteMassage.uiManager != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg = default;
						string prefix = $"sr_after_s1_{arg}";
						string line = ArinRequest.RandomLine(prefix);
						IEnumerator enumerator = Say(_003Crage_003E5__2, line);
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 1;
						return true;
					}
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				if ((object)sRouteMassage.order != null)
				{
					sRouteMassage.order.EndSession(0f);
					return false;
				}
			}
			else if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				if ((object)_003Crage_003E5__2 != null)
				{
					_003Crage_003E5__2.EndTalk();
				}
				sRouteMassage.turnsDone = 0;
				if ((object)sRouteMassage.order != null)
				{
					sRouteMassage.order.SetBusy(busy: false);
				}
				sRouteMassage.ShowStartButton(betweenTurns: true);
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
	private sealed class _003CNextPoseRoutine_003Ed__62 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SRouteMassage _003C_003E4__this;

		private RageReaction _003Crage_003E5__2;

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
		public _003CNextPoseRoutine_003Ed__62(int _003C_003E1__state)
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
			//IL_0273: Expected I4, but got I8
			//IL_04f5: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_0085: Expected I4, but got I8
			//IL_0052: Expected I4, but got I8
			SRouteMassage sRouteMassage = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_025e;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						goto IL_0198;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003Crage_003E5__2 != null)
					{
						_003Crage_003E5__2.EndTalk();
					}
					if ((object)_003C_003E4__this != null)
					{
						MassageStateManager massageStateManager = MassageStateManager.Instance;
						if ((object)MassageStateManager.Instance != null)
						{
							MassageState massageState = massageStateManager.State;
							if (massageStateManager.State != null)
							{
								massageState.arousal = 0f;
								if ((object)MassageGaugeUI.Instance != null)
								{
									MassageGaugeUI.Instance.RefreshAll();
								}
								if ((object)sRouteMassage.body != null)
								{
									sRouteMassage.body.ApplyArousalBody();
									if ((object)sRouteMassage.uiManager != null)
									{
										sRouteMassage.uiManager.ChangePoseByArin();
										goto IL_0198;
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
				if ((object)_003C_003E4__this != null)
				{
					if ((object)sRouteMassage.order != null)
					{
						sRouteMassage.order.SetBusy(busy: true);
					}
					if (sRouteMassage.startButton != null)
					{
						if ((object)sRouteMassage.startButton == null)
						{
							goto IL_04e7;
						}
						sRouteMassage.startButton.interactable = false;
					}
					if (sRouteMassage.uiManager != null)
					{
						UIManager uiManager = sRouteMassage.uiManager;
						if ((object)sRouteMassage.uiManager == null)
						{
							goto IL_04e7;
						}
						if (uiManager.currentPose < 3)
						{
							MassageStateManager massageStateManager2 = MassageStateManager.Instance;
							if ((object)MassageStateManager.Instance == null || massageStateManager2.State == null)
							{
								goto IL_04e7;
							}
							if (!massageStateManager2.State.IsSessionOver)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
								RageReaction rageReaction = default;
								_003Crage_003E5__2 = rageReaction;
								if ((object)_003Crage_003E5__2 != null)
								{
									_003Crage_003E5__2.BeginTalk();
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								object arg = default;
								string prefix = $"sr_pose_next_{arg}";
								string line = ArinRequest.RandomLine(prefix);
								IEnumerator enumerator = Say(_003Crage_003E5__2, line);
								_003C_003E2__current = enumerator;
								_003C_003E1__state = 1;
								return true;
							}
						}
					}
					if ((object)sRouteMassage.order != null)
					{
						sRouteMassage.order.EndSession(0f);
						return false;
					}
					goto IL_025e;
				}
			}
			goto IL_04e7;
			IL_025e:
			return false;
			IL_04e7:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0198:
			UIManager uiManager2 = sRouteMassage.uiManager;
			if ((object)sRouteMassage.uiManager != null)
			{
				if (uiManager2.IsChangingPose)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					return true;
				}
				sRouteMassage.turnsDone = 0;
				if ((object)sRouteMassage.order != null)
				{
					sRouteMassage.order.SetBusy(busy: false);
				}
				_003C_003E4__this.ShowStartButton(betweenTurns: true);
				goto IL_025e;
			}
			goto IL_04e7;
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
	private sealed class _003CPlayAction_003Ed__63 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SRouteMassage _003C_003E4__this;

		public Action<float> onStarted;

		public MassageActionInfo info;

		public string key;

		private _003C_003Ec__DisplayClass63_0 _003C_003E8__1;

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
		public _003CPlayAction_003Ed__63(int _003C_003E1__state)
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
			//IL_0276: Expected I4, but got I8
			//IL_02dc: Expected I4, but got Obj
			SRouteMassage sRouteMassage = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass63_0 obj = new _003C_003Ec__DisplayClass63_0();
				_003C_003E8__1 = obj;
				_003C_003Ec__DisplayClass63_0 obj2 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					obj2._003C_003E4__this = _003C_003E4__this;
					_003C_003Ec__DisplayClass63_0 obj3 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj3.onStarted = onStarted;
						_003C_003Ec__DisplayClass63_0 obj4 = _003C_003E8__1;
						if (_003C_003E8__1 != null)
						{
							obj4.info = info;
							_003C_003Ec__DisplayClass63_0 obj5 = _003C_003E8__1;
							if (_003C_003E8__1 != null)
							{
								obj5.key = key;
								_003C_003Ec__DisplayClass63_0 obj6 = _003C_003E8__1;
								if (_003C_003E8__1 != null)
								{
									obj6.done = false;
									if ((object)_003C_003E4__this != null)
									{
										List<string> list = new List<string>();
										_003C_003Ec__DisplayClass63_0 obj7 = _003C_003E8__1;
										if (_003C_003E8__1 != null && list != null)
										{
											list.Add(obj7.key);
											Action<int, float> onActionStarted = (int index, float duration) =>
											{
												MassageStateManager massageStateManager = MassageStateManager.Instance;
												MassageState massageState = massageStateManager.State;
												int actionsDone = massageState.actionsDone + 1;
												massageState.actionsDone = actionsDone;
												Action<float> action = _003C_003E8__1.onStarted;
												if (_003C_003E8__1.onStarted != null)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v248 @ rcx_v7 (System.Action`1<System.Single>)+18] (should have been resolved before IL gen)");
												}
												if (_003C_003E8__1.info != null)
												{
													DataManager instance = DataManager.instance;
													PlayerData nowPlayer = instance.nowPlayer;
													SRouteMassage sRouteMassage2 = _003C_003E8__1._003C_003E4__this;
													MassageActionInfo massageActionInfo = _003C_003E8__1.info;
													MassageStateManager massageStateManager2 = MassageStateManager.Instance;
													MassageState massageState2 = massageStateManager2.State;
													int reactionCategory = MassageLevelEffects.GetReactionCategory(massageActionInfo.level, isRejected: false, nowPlayer.affection, massageState2.arousal);
													sRouteMassage2.body.PlayFaceReaction(_003C_003E8__1.key, reactionCategory);
												}
											};
											Action onFinished = () =>
											{
												_003C_003E8__1.done = true;
											};
											if ((object)sRouteMassage.body != null)
											{
												bool allowFastForward = default;
												sRouteMassage.body.PlayActionSequence(list, onActionStarted, onFinished, allowFastForward);
												goto IL_0308;
											}
										}
									}
								}
							}
						}
					}
				}
				goto IL_02ce;
			}
			if (_003C_003E1__state != 1)
			{
				goto IL_02c0;
			}
			_003C_003E1__state = -1;
			goto IL_0308;
			IL_0308:
			_003C_003Ec__DisplayClass63_0 obj8 = _003C_003E8__1;
			if (_003C_003E8__1 != null)
			{
				if (!obj8.done)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				goto IL_02c0;
			}
			goto IL_02ce;
			IL_02c0:
			return false;
			IL_02ce:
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
	private sealed class _003CSay_003Ed__66 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RageReaction rage;

		public string line;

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
		public _003CSay_003Ed__66(int _003C_003E1__state)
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
			//IL_0103: Expected I4, but got I8
			//IL_0116: Expected I4, but got Obj
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (rage != null && !string.IsNullOrEmpty(line))
				{
					if ((object)rage != null)
					{
						rage.ShowArinText(line);
						if ((object)rage != null)
						{
							IEnumerator enumerator = rage.WaitLine();
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 1;
							return true;
						}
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
	private sealed class _003CSayOrder_003Ed__65 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SRouteMassage _003C_003E4__this;

		public RageReaction rage;

		public string template;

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
		public _003CSayOrder_003Ed__65(int _003C_003E1__state)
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
			//IL_04bd: Expected Obj, but got I4
			//IL_0173: Expected I4, but got I8
			//IL_000e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0013: Expected Obj, but got Unknown
			//IL_0064: Expected I4, but got I8
			//IL_0050: Expected I4, but got I8
			//IL_0266: Expected Obj, but got Ref
			//IL_028a: Expected Obj, but got I
			RageReaction rageReaction = (RageReaction)_003C_003E1__state;
			SRouteMassage sRouteMassage = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				rageReaction = (RageReaction)(rageReaction - 1);
				if (!flag)
				{
					if ((nint)rageReaction != 1)
					{
						goto IL_0124;
					}
					_003C_003E1__state = -1;
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_047d;
					}
					if (sRouteMassage.orderHoldSeconds > 0f)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(sRouteMassage.orderHoldSeconds);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 2;
						goto IL_0563;
					}
				}
				if ((object)rage != null)
				{
					rage.EndTalk();
					if ((object)_003C_003E4__this != null && (object)sRouteMassage.body != null)
					{
						sRouteMassage.body.HideCurrentTargets();
						goto IL_0124;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					bool flag2 = (object)sRouteMassage.body == null;
					rageReaction = (RageReaction)(object)sRouteMassage.body;
					if (!flag2)
					{
						sRouteMassage.body.HideCurrentTargets();
						if ((object)ActionListPanel.Instance != null)
						{
							ActionListPanel.Instance.Hide();
						}
						if (!(rage != null))
						{
							goto IL_0124;
						}
						List<string> list = new List<string>();
						bool flag3 = sRouteMassage.combo == null;
						rageReaction = (RageReaction)(object)list;
						if (!flag3)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
							List<object>.Enumerator enumerator = default;
							object obj = default;
							while (enumerator.MoveNext())
							{
								bool flag4 = obj == null;
								rageReaction = (RageReaction)(&enumerator);
								if (!flag4)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v634 @ stack_-50+20]");
									string text = "action_" + (string)0;
									string text2 = LanguageManager.GetText(text);
									bool flag5 = list == null;
									rageReaction = (RageReaction)(object)text;
									if (!flag5)
									{
										int version = list._version + 1;
										list._version = version;
										rageReaction = (RageReaction)(object)list._items;
										if (list._items != null)
										{
											if (list._size >= (nint)((MonoBehaviour)rageReaction).m_CancellationTokenSource)
											{
												((List<object>)(object)list).AddWithResize((object)text2);
												continue;
											}
											int size = list._size + 1;
											list._size = size;
											if (list._size < (nint)((MonoBehaviour)rageReaction).m_CancellationTokenSource)
											{
												continue;
											}
											throw new IndexOutOfRangeException();
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							((List<MassageActionInfo>.Enumerator*)(&enumerator))->Dispose();
							rageReaction = rage;
							if ((object)rage != null)
							{
								rage.BeginTalk();
								string text3 = LanguageManager.GetText("list_separator");
								string arg = string.Join(text3, list);
								string line = string.Format(template, arg);
								bool flag6 = (object)rage == null;
								rageReaction = (RageReaction)(object)template;
								if (!flag6)
								{
									rage.ShowArinText(line);
									if ((object)rage != null)
									{
										IEnumerator enumerator2 = rage.WaitLine();
										_003C_003E2__current = enumerator2;
										_003C_003E1__state = 1;
										goto IL_0563;
									}
								}
							}
						}
					}
				}
			}
			goto IL_047d;
			IL_047d:
			throw new NullReferenceException();
			IL_0124:
			return false;
			IL_0563:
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
	private sealed class _003CScoreFillRoutine_003Ed__57 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public float gameSeconds;

		public SRouteMassage _003C_003E4__this;

		public float points;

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
		public _003CScoreFillRoutine_003Ed__57(int _003C_003E1__state)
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
			//IL_02bd: Expected I4, but got I8
			//IL_02d0: Expected I4, but got Obj
			//IL_00ae: Expected F4, but got I
			//IL_00ae: Expected Obj, but got I
			//IL_03f9: Expected F4, but got I
			//IL_022b: Expected F4, but got I
			object obj = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					if (gameSeconds > 0f)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (System.Object)+A8]");
						if ((nint)0 != 0)
						{
							float minutes = gameSeconds / 60f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (System.Object)+A8]");
							nint num = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (System.Object)+44]");
							((TimeGaugeUI)num).Drain(minutes, 0f);
						}
					}
					MassageStateManager massageStateManager = MassageStateManager.Instance;
					if ((object)MassageStateManager.Instance != null)
					{
						MassageState massageState = massageStateManager.State;
						if (massageStateManager.State != null)
						{
							MassageStateManager massageStateManager2 = MassageStateManager.Instance;
							if ((object)MassageStateManager.Instance != null)
							{
								MassageState massageState2 = massageStateManager2.State;
								if (massageStateManager2.State != null)
								{
									float sGauge = massageState2.sGauge + points;
									massageState2.sGauge = sGauge;
									float duration = default;
									Action onLevelUp = default;
									while (true)
									{
										MassageStateManager massageStateManager3 = MassageStateManager.Instance;
										if ((object)MassageStateManager.Instance == null)
										{
											break;
										}
										MassageState massageState3 = massageStateManager3.State;
										if (massageStateManager3.State == null)
										{
											break;
										}
										if (!(massageState3.sGauge < 100f))
										{
											MassageStateManager massageStateManager4 = MassageStateManager.Instance;
											if ((object)MassageStateManager.Instance == null)
											{
												break;
											}
											MassageState massageState4 = massageStateManager4.State;
											if (massageStateManager4.State == null)
											{
												break;
											}
											float sGauge2 = massageState4.sGauge - 100f;
											massageState4.sGauge = sGauge2;
											DataManager instance = DataManager.instance;
											if ((object)DataManager.instance == null || instance.nowPlayer == null)
											{
												break;
											}
											PlayerData nowPlayer = instance.nowPlayer;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (System.Object)+40]");
											nowPlayer.AddS(0f);
											continue;
										}
										if ((object)MassageGaugeUI.Instance != null)
										{
											Action action = () =>
											{
												if ((object)_003C_003E4__this.uiManager != null)
												{
													_003C_003E4__this.uiManager.UpdateSM();
												}
											};
											MassageGaugeUI.Instance.AnimateLevelGauge(isM: false, massageState.sGauge, points, duration, onLevelUp);
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (System.Object)+44]");
										WaitForSeconds waitForSeconds = new WaitForSeconds(0f);
										_003C_003E2__current = waitForSeconds;
										_003C_003E1__state = 1;
										return true;
									}
								}
							}
						}
					}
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
	private sealed class _003CTurnRoutine_003Ed__56 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public SRouteMassage _003C_003E4__this;

		private _003C_003Ec__DisplayClass56_0 _003C_003E8__1;

		private _003C_003Ec__DisplayClass56_1 _003C_003E8__2;

		private RageReaction _003Crage_003E5__2;

		private float _003CgameSecondsLeft_003E5__3;

		private float _003CtimeLeft_003E5__4;

		private float _003CgamePerReal_003E5__5;

		private bool _003CaskedAgain_003E5__6;

		private int _003Cslot_003E5__7;

		private MassageActionInfo _003Cwant_003E5__8;

		private MassageActionInfo _003Cgot_003E5__9;

		private bool _003Ccorrect_003E5__10;

		private float _003Cratio_003E5__11;

		private float _003Cpoints_003E5__12;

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
		public _003CTurnRoutine_003Ed__56(int _003C_003E1__state)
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
				if (_003C_003E1__state > 13)
				{
					break;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ rdx_v1+5C17BC+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v67 @ rcx_v3 (should have been resolved before IL gen)");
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

	private const int SlotCount = 6;

	[Header("Turn")]
	[Tooltip("Seconds the player has to pick the 6 actions. Only runs while waiting for a pick (not during animations or lines)")]
	[SerializeField]
	private float turnSeconds = 30f;

	[Tooltip("Session minutes used by one turn")]
	[SerializeField]
	private float turnMinutes = 5f;

	[SerializeField]
	private int turnsPerPose = 4;

	[Tooltip("Arousal gained per cleared turn")]
	[SerializeField]
	private float arousalPerClear = 25f;

	[Tooltip("Extra seconds Arin's order stays on screen after it finishes typing")]
	[SerializeField]
	private float orderHoldSeconds = 2f;

	[Header("Score (S gauge)")]
	[Tooltip("S gauge points for any clear")]
	[SerializeField]
	private float basePointsPerClear = 10f;

	[Tooltip("Extra S gauge points for a clear with the full time left. Scales with the time left")]
	[SerializeField]
	private float timeBonusPoints = 25f;

	[Tooltip("S value (%) gained each time the S gauge fills up (the gauge then starts again from the overflow)")]
	[SerializeField]
	private float sPerFullGauge = 1f;

	[Tooltip("Seconds the time left takes to drain into the S gauge on a clear")]
	[SerializeField]
	private float scoreFillSeconds = 1.2f;

	[Tooltip("Points multiplier when the player asked Arin to repeat the order this turn")]
	[Range(0f, 1f)]
	[SerializeField]
	private float askAgainMultiplier = 0.5f;

	[Tooltip("Time left (0~1) from which Arin gives the big praise")]
	[Range(0f, 1f)]
	[SerializeField]
	private float greatClearRatio = 0.5f;

	[Header("Order Pick")]
	[Tooltip("How strongly the order leans to the action level that matches the arousal (higher = stricter)")]
	[SerializeField]
	private float levelFocus = 2f;

	[Header("Start Button")]
	[Tooltip("Turn start button (shown only in the S route). Locked during a turn")]
	[SerializeField]
	private Button startButton;

	[Header("Slots")]
	[SerializeField]
	private Color currentFrameColor;

	[SerializeField]
	private float frameThickness = 3f;

	[SerializeField]
	private Color correctColor;

	[SerializeField]
	private Color wrongColor;

	[Range(0f, 1f)]
	[SerializeField]
	private float slotColorAlpha;

	private BodyPoseController body;

	private UIManager uiManager;

	private TimeGaugeUI timeGauge;

	private ActionOrderManager order;

	private bool? isOn;

	private int turnsDone;

	private readonly List<MassageActionInfo> combo;

	private readonly RectTransform[] frames;

	private int currentSlot;

	private bool waitingPick;

	private string picked;

	private LocalizedText startLocalized;

	private bool movedPoseInSM;

	public static SRouteMassage Instance { get; private set; }

	public static bool IsOn
	{
		get
		{
			//IL_004d: Expected I4, but got Obj
			bool flag = Instance != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)Instance != null)
			{
				return Instance.ResolveOn();
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public static bool BlocksTargets
	{
		get
		{
			//IL_0048: Expected I4, but got Obj
			bool flag = IsOn;
			if (!flag)
			{
				return flag;
			}
			SRouteMassage sRouteMassage = Instance;
			if ((object)Instance != null)
			{
				return !sRouteMassage.waitingPick;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public static bool IsPicking
	{
		get
		{
			//IL_0039: Expected I4, but got Obj
			bool flag = IsOn;
			if (!flag)
			{
				return flag;
			}
			SRouteMassage sRouteMassage = Instance;
			if ((object)Instance != null)
			{
				return sRouteMassage.waitingPick;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public bool InTurn { get; private set; }

	private MassageState State
	{
		get
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				return massageStateManager.State;
			}
			return (MassageState)(object)new NullReferenceException();
		}
	}

	private void Awake()
	{
		Instance = this;
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private unsafe bool ResolveOn()
	{
		//IL_0139: Invalid comparison between VT and I4
		//IL_01b9: Unknown result type (might be due to invalid IL or missing references)
		//IL_01be: Expected VT, but got Unknown
		//IL_01c7: Expected Ref, but got VT
		//IL_012e: Expected I4, but got Obj
		//IL_0066: Expected Obj, but got I
		//IL_0187: Expected VT, but got I4
		//IL_0103: Expected Obj, but got I4
		bool flag;
		bool flag2;
		bool value;
		if (isOn == (object)0)
		{
			UnityEngine.Object obj = MassageModeUI.Instance;
			if (MassageModeUI.Instance != null)
			{
				if ((object)MassageModeUI.Instance != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v103 @ rbx_v3 (UnityEngine.Object)+5C]");
					object obj2 = -1;
					flag = obj2 == null;
					flag2 = false;
					goto IL_015e;
				}
			}
			else
			{
				if (!(DataManager.instance != null))
				{
					value = false;
					flag2 = false;
					goto IL_0170;
				}
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer != null)
					{
						object obj3 = nowPlayer.smChoice - 1;
						flag = obj3 == null;
						flag2 = false;
						goto IL_015e;
					}
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
		goto IL_01b3;
		IL_0170:
		bool? flag3 = value;
		isOn = (bool?)(object)flag2;
		goto IL_01b3;
		IL_01b3:
		bool? flag4 = (bool?)(object)(this + 184);
		return ((bool?*)flag4)->Value;
		IL_015e:
		value = flag;
		goto IL_0170;
	}

	private void Start()
	{
		if (ResolveOn())
		{
			BodyPoseController bodyPoseController = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
			body = bodyPoseController;
			UIManager uIManager = UnityEngine.Object.FindFirstObjectByType<UIManager>();
			uiManager = uIManager;
			TimeGaugeUI timeGaugeUI = UnityEngine.Object.FindFirstObjectByType<TimeGaugeUI>();
			timeGauge = timeGaugeUI;
			order = ActionOrderManager.Instance;
			if (order != null)
			{
				order.SetComboButtonsVisible(visible: false);
			}
			if ((object)body != null)
			{
				body.HideCurrentTargets();
			}
			SetupStartButton();
			ClearSlots();
			ShowStartButton(betweenTurns: true);
		}
		else if (startButton != null)
		{
			GameObject gameObject = startButton.gameObject;
			gameObject.SetActive(value: false);
		}
	}

	private void SetupStartButton()
	{
		if (startButton != null)
		{
			Button button = startButton;
			UnityAction call = OnStartClicked;
			button.onClick.AddListener(call);
			ButtonLabelDim.AddTo(startButton);
			LocalizedText componentInChildren = startButton.GetComponentInChildren<LocalizedText>(includeInactive: true);
			startLocalized = componentInChildren;
			if (startLocalized == null)
			{
				Text componentInChildren2 = startButton.GetComponentInChildren<Text>(includeInactive: true);
				if (componentInChildren2 != null)
				{
					GameObject gameObject = componentInChildren2.gameObject;
					LocalizedText localizedText = gameObject.AddComponent<LocalizedText>();
					startLocalized = localizedText;
				}
			}
		}
		else
		{
			Debug.LogWarning("[SRoute] No start button assigned (SRouteMassage > Start Button)");
		}
	}

	private void ShowStartButton(bool betweenTurns)
	{
		if (startButton != null)
		{
			GameObject gameObject = startButton.gameObject;
			gameObject.SetActive(value: true);
			startButton.interactable = betweenTurns;
			if (startLocalized != null)
			{
				startLocalized.SetKey("sr_start");
			}
		}
	}

	private void OnStartClicked()
	{
		if (CanStart())
		{
			_003CTurnRoutine_003Ed__56 obj = new _003CTurnRoutine_003Ed__56(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	private bool CanStart()
	{
		//IL_0269: Expected I4, but got Obj
		if (!InTurn)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance == null || massageStateManager.State == null)
			{
				goto IL_025b;
			}
			if (!massageStateManager.State.IsSessionOver && turnsDone < turnsPerPose)
			{
				if (!(RageReaction.Instance != null))
				{
					goto IL_013a;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
				object obj = default;
				if (obj == null)
				{
					goto IL_025b;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v67 @ rax_v30+20]");
				if ((nint)0 == 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
					object obj2 = default;
					if (obj2 == null)
					{
						goto IL_025b;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v68 @ rax_v31+D9]");
					if ((nint)0 == 0)
					{
						goto IL_013a;
					}
				}
			}
		}
		goto IL_0255;
		IL_013a:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
		UnityEngine.Object obj3 = default;
		if (obj3 != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
			object obj4 = default;
			if (obj4 == null)
			{
				goto IL_025b;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v69 @ rax_v28+B0]");
			if ((nint)0 != 0)
			{
				goto IL_0255;
			}
		}
		if (uiManager != null)
		{
			UIManager uIManager = uiManager;
			if ((object)uiManager == null)
			{
				goto IL_025b;
			}
			if (uIManager.IsChangingPose)
			{
				goto IL_0255;
			}
		}
		return body != null;
		IL_0255:
		return false;
		IL_025b:
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	public void OnPick(string actionKey)
	{
		if (waitingPick)
		{
			waitingPick = false;
			picked = actionKey;
			if ((object)ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
			body.HideCurrentTargets();
		}
	}

	[IteratorStateMachine(typeof(_003CTurnRoutine_003Ed__56))]
	private IEnumerator TurnRoutine()
	{
		_003CTurnRoutine_003Ed__56 obj = new _003CTurnRoutine_003Ed__56(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CScoreFillRoutine_003Ed__57))]
	private IEnumerator ScoreFillRoutine(float gameSeconds, float points)
	{
		_003CScoreFillRoutine_003Ed__57 obj = new _003CScoreFillRoutine_003Ed__57(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.gameSeconds = gameSeconds;
		obj.points = points;
		return obj;
	}

	public void OnSMExitDark()
	{
		bool flag;
		if (uiManager != null)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if (!massageStateManager.State.IsSessionOver)
			{
				flag = uiManager.ChangePoseInstant();
				goto IL_00c6;
			}
		}
		flag = false;
		goto IL_00c6;
		IL_00c6:
		movedPoseInSM = flag;
		string text;
		if (flag)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			text = $"moved to pose {arg}";
		}
		else
		{
			text = "last pose, session ends";
		}
		string message = "[SRoute] After S1: " + text;
		Debug.Log(message);
	}

	public void OnSMExited()
	{
		_003CAfterSMRoutine_003Ed__61 obj = new _003CAfterSMRoutine_003Ed__61(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		Coroutine coroutine = StartCoroutine(obj);
	}

	[IteratorStateMachine(typeof(_003CAfterSMRoutine_003Ed__61))]
	private IEnumerator AfterSMRoutine()
	{
		_003CAfterSMRoutine_003Ed__61 obj = new _003CAfterSMRoutine_003Ed__61(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CNextPoseRoutine_003Ed__62))]
	private IEnumerator NextPoseRoutine()
	{
		_003CNextPoseRoutine_003Ed__62 obj = new _003CNextPoseRoutine_003Ed__62(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CPlayAction_003Ed__63))]
	private IEnumerator PlayAction(string key, MassageActionInfo info, Action<float> onStarted)
	{
		_003CPlayAction_003Ed__63 obj = new _003CPlayAction_003Ed__63(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.key = key;
		obj.info = info;
		obj.onStarted = onStarted;
		return obj;
	}

	private void SetArousal(float value, float duration)
	{
		//IL_006f: Expected F4, but got I4
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		float arousal;
		if (!(0f > value))
		{
			bool flag = !(value > 100f);
			arousal = value;
			if (!flag)
			{
				arousal = 100f;
			}
		}
		else
		{
			arousal = 0f;
		}
		massageState.arousal = arousal;
		if ((object)MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll(immediate: false, duration);
		}
		body.ApplyArousalBody();
	}

	[IteratorStateMachine(typeof(_003CSayOrder_003Ed__65))]
	private IEnumerator SayOrder(RageReaction rage, string template)
	{
		_003CSayOrder_003Ed__65 obj = new _003CSayOrder_003Ed__65(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.rage = rage;
		obj.template = template;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CSay_003Ed__66))]
	private static IEnumerator Say(RageReaction rage, string line)
	{
		_003CSay_003Ed__66 obj = new _003CSay_003Ed__66(0);
		obj._003C_003E1__state = 0;
		obj.rage = rage;
		obj.line = line;
		return obj;
	}

	private unsafe void BuildCombo()
	{
		//IL_007e: Expected I4, but got Obj
		//IL_007e: Expected Obj, but got I
		//IL_0087: Expected Obj, but got I4
		//IL_01ee: Expected VT, but got I4
		//IL_01f7: Expected Obj, but got I4
		//IL_0270: Expected Obj, but got I
		//IL_0293: Expected Obj, but got I
		//IL_0510: Expected I, but got I8
		//IL_0ad0: Unknown result type (might be due to invalid IL or missing references)
		//IL_0ad5: Expected Obj, but got Unknown
		//IL_0add: Expected Obj, but got Ref
		//IL_0d6c: Expected I, but got Obj
		//IL_0d9d: Expected Obj, but got I
		//IL_02fe: Expected Obj, but got I
		//IL_05e0: Expected Obj, but got I
		//IL_0b75: Expected F4, but got I4
		//IL_064e: Expected I, but got F4
		//IL_0776: Expected Obj, but got I4
		//IL_0376: Unknown result type (might be due to invalid IL or missing references)
		//IL_037b: Expected Obj, but got Unknown
		//IL_0bd5: Expected Obj, but got I4
		//IL_07ed: Unknown result type (might be due to invalid IL or missing references)
		//IL_07f2: Expected I4, but got Unknown
		//IL_06ef: Unknown result type (might be due to invalid IL or missing references)
		//IL_06f4: Expected Obj, but got Unknown
		//IL_0760: Expected I, but got F4
		//IL_093a: Unknown result type (might be due to invalid IL or missing references)
		//IL_093f: Expected Obj, but got Unknown
		//IL_082f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0834: Expected I4, but got Unknown
		//IL_0443: Expected Obj, but got I4
		//IL_0475: Expected Obj, but got I4
		//IL_0d36: Expected I, but got Obj
		//IL_0d4c: Expected Obj, but got I
		//IL_0c8f: Expected Obj, but got I4
		//IL_0915: Unknown result type (might be due to invalid IL or missing references)
		//IL_091a: Expected I4, but got Unknown
		BodyPoseController bodyPoseController = (BodyPoseController)(object)combo;
		if (combo != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v216 @ rcx_v10 (BodyPoseController)+1C]");
			_ = (nint)0 + (nint)1;
			((MonoBehaviour)bodyPoseController).m_CancellationTokenSource = null;
			if ((nint)((MonoBehaviour)bodyPoseController).m_CancellationTokenSource > 0)
			{
				Array.Clear((Array)(nint)((UnityEngine.Object)bodyPoseController).m_CachedPtr, 0, (int)((MonoBehaviour)bodyPoseController).m_CancellationTokenSource);
				object obj = 0;
			}
			bodyPoseController = body;
			if ((object)body != null)
			{
				string currentPosePath = body.CurrentPosePath;
				object obj2;
				if (currentPosePath != "2-1" && !(currentPosePath == "2-2"))
				{
					string[] array = new string[1];
					bool flag = array == null;
					bodyPoseController = (BodyPoseController)(object)typeof(string[]);
					if (flag)
					{
						goto IL_09ea;
					}
					array[0] = currentPosePath;
					obj2 = array;
				}
				else
				{
					string[] array2 = new string[2];
					bool flag2 = array2 == null;
					bodyPoseController = (BodyPoseController)(object)typeof(string[]);
					if (flag2)
					{
						goto IL_09ea;
					}
					array2[0] = "2-1";
					array2[1] = "2-2";
					obj2 = array2;
				}
				List<MassageActionInfo> list = new List<MassageActionInfo>();
				bool flag3 = obj2 == null;
				List<object>.Enumerator enumerator = (List<object>.Enumerator)0;
				object obj3 = 0;
				BodyPoseController bodyPoseController2 = (BodyPoseController)(object)list;
				SRouteMassage sRouteMassage = this;
				bodyPoseController = (BodyPoseController)(object)list;
				if (!flag3)
				{
					List<object>.Enumerator enumerator2 = default;
					MassageState massageState = default;
					Predicate<object> predicate = default;
					List<object>.Enumerator enumerator3 = default;
					SRouteMassage sRouteMassage2 = default;
					object arg2 = default;
					while (true)
					{
						object obj4 = obj3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v178 @ r13_v9+18]");
						if ((nint)obj4 < 0)
						{
							object obj5 = obj3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v178 @ r13_v9+18]");
							bool flag4 = (nint)obj5 >= 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v178 @ r13_v9+20+v161 @ r12_v10*8]");
							List<string> parts = MassageActionTable.GetParts((string)0);
							bool flag5 = parts == null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v178 @ r13_v9+20+v161 @ r12_v10*8]");
							bodyPoseController = (BodyPoseController)0;
							if (flag5)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
							while (enumerator2.MoveNext())
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
								if (massageState != null)
								{
									int unlockedLevel = massageState.GetUnlockedLevel((string)(object)predicate);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v178 @ r13_v9+20+v161 @ r12_v10*8]");
									List<MassageActionInfo> actions = MassageActionTable.GetActions((string)0, (string)(object)predicate);
									if (actions != null)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
										while (enumerator.MoveNext())
										{
											_003C_003Ec__DisplayClass67_0 CS_0024_003C_003E8__locals9 = new _003C_003Ec__DisplayClass67_0();
											if (CS_0024_003C_003E8__locals9 != null)
											{
												CS_0024_003C_003E8__locals9.action = (MassageActionInfo)(object)predicate;
												Predicate<object> predicate2 = (Predicate<object>)(CS_0024_003C_003E8__locals9 + 16);
												MassageActionInfo massageActionInfo = CS_0024_003C_003E8__locals9.action;
												if (CS_0024_003C_003E8__locals9.action != null)
												{
													if (massageActionInfo.number > unlockedLevel)
													{
														continue;
													}
													bool demoLocked = CS_0024_003C_003E8__locals9.action.DemoLocked;
													flag4 = demoLocked;
													if (demoLocked)
													{
														continue;
													}
													Predicate<MassageActionInfo> match = (Predicate<object>)((MassageActionInfo a) =>
													{
														//IL_0074: Expected I4, but got Obj
														if (a != null)
														{
															MassageActionInfo massageActionInfo7 = CS_0024_003C_003E8__locals9.action;
															if (CS_0024_003C_003E8__locals9.action != null)
															{
																return a.key == massageActionInfo7.key;
															}
														}
														NullReferenceException ex = new NullReferenceException();
														return (byte)(int)ex != 0;
													});
													if (list != null)
													{
														bool flag6 = list.Exists(match);
														object obj = 0;
														flag4 = flag6;
														if (!flag6)
														{
															list.Add(CS_0024_003C_003E8__locals9.action);
															obj = 0;
															flag4 = flag6;
														}
														continue;
													}
													throw new NullReferenceException();
												}
												throw new NullReferenceException();
											}
											throw new NullReferenceException();
										}
										((List<MassageActionInfo>.Enumerator*)(&enumerator))->Dispose();
										enumerator = enumerator3;
										sRouteMassage = sRouteMassage2;
										continue;
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							((List<string>.Enumerator*)(&enumerator2))->Dispose();
							obj3++;
							bodyPoseController2 = (BodyPoseController)(&enumerator2);
							continue;
						}
						bool flag7 = list == null;
						bodyPoseController = bodyPoseController2;
						if (flag7)
						{
							break;
						}
						if (list._size == 0)
						{
							return;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
						nint num = unchecked((nint)2147483648L);
						nint num2 = 2147483647;
						while (enumerator.MoveNext())
						{
							if (predicate != null)
							{
								if (num2 >= (nint)((Delegate)predicate).method)
								{
									num2 = ((Delegate)predicate).method;
								}
								if (num <= (nint)((Delegate)predicate).method)
								{
									num = ((Delegate)predicate).method;
								}
								continue;
							}
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
						nint num3 = (nint)typeof(MassageStateManager);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1359 @ rax_v37 (Il2CppClass<MassageStateManager>)+B8]");
						nint num4 = 0;
						MassageStateManager massageStateManager = MassageStateManager.Instance;
						bool flag8 = (object)MassageStateManager.Instance == null;
						bodyPoseController = (BodyPoseController)num4;
						if (flag8)
						{
							break;
						}
						bodyPoseController = (BodyPoseController)(object)massageStateManager.State;
						if (massageStateManager.State == null)
						{
							break;
						}
						float num5 = (float)bodyPoseController.pose1Skeleton / 100f;
						object obj6 = num - num2;
						float num7;
						float num9;
						nint num8;
						if (!(0f > num5))
						{
							if (num5 > 1f)
							{
								float num6 = (float)num2 + (float)obj6;
								num7 = num6;
								num8 = (nint)num6;
								goto IL_0b5a;
							}
							num9 = (float)obj6 * num5;
						}
						else
						{
							num5 = 0f * (float)obj6;
							num9 = num5;
						}
						num7 = num9 + (float)num2;
						num8 = num2;
						goto IL_0b5a;
						IL_0b5a:
						float[] array3 = new float[list._size];
						float num10 = 0f;
						int num11 = 0;
						int num12 = 0;
						while (true)
						{
							if (num12 < list._size)
							{
								MassageActionInfo massageActionInfo2 = list[num11];
								bool flag9 = massageActionInfo2 == null;
								bodyPoseController = (BodyPoseController)(object)list;
								if (flag9)
								{
									break;
								}
								bool flag10 = array3 == null;
								bodyPoseController = (BodyPoseController)(object)list;
								if (flag10)
								{
									break;
								}
								float num13 = (float)massageActionInfo2.level - num7;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
								object obj7 = num13 & 0;
								float num14 = (float)obj7 + 1f;
								MassageActionInfo massageActionInfo3 = list[num11];
								float num15 = (array3[num11] = 1f / num14);
								num10 += num15;
								num11++;
								num8 = (nint)num15;
								num12 = num11;
								continue;
							}
							object obj8 = 0;
							while (true)
							{
								float value = UnityEngine.Random.value;
								float num16 = value * num10;
								bodyPoseController = (BodyPoseController)list._size;
								int num17 = 0;
								MassageActionInfo item;
								while (true)
								{
									if (num17 < (nint)bodyPoseController)
									{
										if (array3 == null)
										{
											break;
										}
										num16 -= array3[num17];
										if (0f < num16)
										{
											num17++;
											continue;
										}
									}
									else
									{
										num17 = bodyPoseController - 1;
									}
									MassageActionInfo massageActionInfo4 = list[num17];
									bool flag11 = (nint)obj8 <= 0;
									item = massageActionInfo4;
									if (!flag11)
									{
										bool flag12 = sRouteMassage.combo == null;
										bodyPoseController = (BodyPoseController)(object)sRouteMassage.combo;
										if (flag12)
										{
											break;
										}
										int index = obj8 - 1;
										MassageActionInfo massageActionInfo5 = sRouteMassage.combo[index];
										bool flag13 = massageActionInfo4 != massageActionInfo5;
										item = massageActionInfo4;
										if (!flag13)
										{
											bool flag14 = list._size <= 1;
											item = massageActionInfo4;
											if (!flag14)
											{
												float value2 = UnityEngine.Random.value;
												num16 = value2 * num10;
												bodyPoseController = (BodyPoseController)list._size;
												int num18 = 0;
												while (true)
												{
													if (num18 < (nint)bodyPoseController)
													{
														if (array3 == null)
														{
															break;
														}
														num16 -= array3[num18];
														if (0f < num16)
														{
															num18++;
															continue;
														}
													}
													else
													{
														num18 = bodyPoseController - 1;
													}
													MassageActionInfo massageActionInfo6 = list[num18];
													item = massageActionInfo6;
													goto IL_0c3b;
												}
												break;
											}
										}
									}
									goto IL_0c3b;
									IL_0c3b:
									bool flag15 = sRouteMassage.combo == null;
									bodyPoseController = (BodyPoseController)(object)sRouteMassage.combo;
									if (flag15)
									{
										break;
									}
									goto IL_091f;
								}
								break;
								IL_091f:
								sRouteMassage.combo.Add(item);
								obj8++;
								if ((nint)obj8 < 6)
								{
									continue;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								Converter<object, object> converter = (Converter<object, object>)_003C_003Ec._003C_003E9__67_0;
								if (_003C_003Ec._003C_003E9__67_0 == null)
								{
									Converter<MassageActionInfo, string> converter2 = (_003C_003Ec._003C_003E9__67_0 = (MassageActionInfo a) => (string)((a != null) ? ((object)a.key) : ((object)new NullReferenceException())));
									nint num19 = (nint)typeof(_003C_003Ec);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1847 @ rax_v64 (Il2CppClass<SRouteMassage+<>c>)+B8]");
									bodyPoseController = (BodyPoseController)((nint)0 + (nint)8);
									converter = (Converter<object, object>)converter2;
								}
								if (sRouteMassage.combo == null)
								{
									break;
								}
								List<object> values = ((List<object>)(object)sRouteMassage.combo).ConvertAll(converter);
								string arg = string.Join(", ", (IEnumerable<string>)values);
								string message = $"[SRoute] Order (target level {arg2:0.0}): {arg}";
								Debug.Log(message);
								return;
							}
							break;
						}
						break;
					}
				}
			}
		}
		goto IL_09ea;
		IL_09ea:
		throw new NullReferenceException();
	}

	private static MassageActionInfo PickWeighted(List<MassageActionInfo> pool, float[] weights, float total)
	{
		float value = UnityEngine.Random.value;
		float num = value * total;
		int num2 = 0;
		int num3 = 0;
		while (true)
		{
			if (num3 < pool._size)
			{
				if (num2 < weights.Length)
				{
					num -= weights[num2];
					if (!(0f < num))
					{
						break;
					}
					num2++;
					num3 = num2;
					continue;
				}
				return (MassageActionInfo)(object)new IndexOutOfRangeException();
			}
			num2 = pool._size - 1;
			break;
		}
		return pool[num2];
	}

	private void SetSlotText(int index, string text, string key = "")
	{
		LocalizedText localizedText;
		if (order != null)
		{
			LocalizedText orderText = order.GetOrderText(index);
			localizedText = orderText;
		}
		else
		{
			localizedText = null;
		}
		if (localizedText != null)
		{
			bool flag = text == null;
			string newSuffix = "";
			if (!flag)
			{
				newSuffix = text;
			}
			localizedText.SetKey(key, newSuffix);
		}
	}

	private unsafe void SetSlotColor(int index, Color color)
	{
		//IL_008c: Expected VT, but got Ref
		Image image;
		if (order != null)
		{
			Image orderBackground = order.GetOrderBackground(index);
			image = orderBackground;
		}
		else
		{
			image = null;
		}
		if (image != null)
		{
			object obj = default;
			image.color = (Color)(&obj);
		}
	}

	private unsafe void ClearSlots()
	{
		//IL_00b5: Expected VT, but got Ref
		//IL_00ca: Expected I4, but got I8
		int num = 0;
		object obj = default;
		do
		{
			SetSlotText(num, "");
			Image image;
			if (order != null)
			{
				Image orderBackground = order.GetOrderBackground(num);
				image = orderBackground;
			}
			else
			{
				image = null;
			}
			if (image != null)
			{
				Color color = image.color;
				Color color2 = image.color;
				Color color3 = image.color;
				image.color = (Color)(&obj);
			}
			num++;
		}
		while (num < 6);
		SetCurrentSlot(-1);
	}

	private void SetCurrentSlot(int index)
	{
		//IL_008b: Expected Obj, but got I4
		currentSlot = index;
		int num = 0;
		do
		{
			RectTransform rectTransform;
			if (num == index)
			{
				RectTransform frame = GetFrame(num);
				rectTransform = frame;
			}
			else
			{
				RectTransform[] array = frames;
				rectTransform = array[num];
			}
			if (rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				object obj = num - index;
				bool active = obj == null;
				gameObject.SetActive(active);
			}
			num++;
		}
		while (num < 6);
	}

	private unsafe void Update()
	{
		//IL_00b2: Expected Obj, but got I4
		//IL_00bb: Expected Obj, but got I4
		//IL_00d6: Expected VT, but got Ref
		//IL_00df: Unknown result type (might be due to invalid IL or missing references)
		//IL_00e4: Expected Obj, but got Unknown
		if (currentSlot < 0)
		{
			return;
		}
		RectTransform[] array = frames;
		int num = currentSlot;
		if (array[num] != null)
		{
			float time = Time.time;
			float num2 = time * 5f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
			RectTransform[] array2 = frames;
			int num3 = currentSlot;
			Image[] componentsInChildren = array2[num3].GetComponentsInChildren<Image>();
			object obj = 0;
			object obj2 = 0;
			object obj3 = default;
			while ((nint)obj2 < componentsInChildren.Length)
			{
				componentsInChildren[obj].color = (Color)(&obj3);
				obj++;
				obj2 = obj;
			}
		}
	}

	private RectTransform GetFrame(int index)
	{
		//IL_06a2: Expected Obj, but got I4
		//IL_06aa: Expected Obj, but got I
		//IL_0040: Expected Obj, but got I
		//IL_066e: Expected Obj, but got I
		//IL_01b4: Expected VT, but got Obj
		//IL_0212: Expected I, but got Obj
		//IL_0222: Expected Obj, but got I
		//IL_02ba: Expected VT, but got I4
		//IL_0371: Expected VT, but got I4
		//IL_03b9: Expected VT, but got I4
		//IL_0705: Expected VT, but got I4
		//IL_0713: Expected I, but got Obj
		//IL_0494: Expected VT, but got I4
		//IL_049a: Expected Obj, but got I
		//IL_04ec: Expected VT, but got F4
		//IL_04ec: Expected VT, but got F4
		//IL_0519: Expected VT, but got F4
		//IL_0519: Expected VT, but got F4
		//IL_0546: Expected VT, but got F4
		//IL_0546: Expected VT, but got F4
		//IL_0573: Expected VT, but got F4
		//IL_0573: Expected VT, but got F4
		//IL_059b: Expected VT, but got F4
		//IL_05ab: Expected Obj, but got F4
		ActionOrderManager actionOrderManager = (ActionOrderManager)(object)frames;
		bool flag = frames == null;
		UnityEngine.Object obj = (UnityEngine.Object)index;
		IntPtr intPtr = default;
		Type[] array = (Type[])(nint)intPtr;
		if (!flag)
		{
			if (index >= (nint)((MonoBehaviour)actionOrderManager).m_CancellationTokenSource)
			{
				goto IL_06b8;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v443 @ rcx_v5 (ActionOrderManager)+20+index @ rdx (System.Int32)*8]");
			if ((UnityEngine.Object)0 == null)
			{
				LocalizedText localizedText;
				if (order != null)
				{
					actionOrderManager = order;
					bool flag2 = (object)order == null;
					obj = null;
					array = null;
					if (flag2)
					{
						goto IL_0673;
					}
					LocalizedText orderText = order.GetOrderText(index);
					localizedText = orderText;
				}
				else
				{
					localizedText = null;
				}
				if (!(localizedText != null))
				{
					goto IL_05fd;
				}
				bool flag3 = (object)localizedText == null;
				obj = null;
				array = null;
				actionOrderManager = (ActionOrderManager)(object)localizedText;
				if (!flag3)
				{
					Transform transform = localizedText.transform;
					bool flag4 = (object)transform == null;
					obj = null;
					array = null;
					actionOrderManager = (ActionOrderManager)(object)localizedText;
					if (!flag4)
					{
						Transform parent = transform.parent;
						if (!(parent != null))
						{
							goto IL_05fd;
						}
						Type[] array2 = new Type[1];
						Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
						bool flag5 = array2 == null;
						obj = null;
						array = null;
						actionOrderManager = (ActionOrderManager)(object)typeof(RectTransform);
						if (!flag5)
						{
							if ((object)typeFromHandle != null)
							{
								nint num = (nint)array2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v732 @ rdx_v36 (Il2CppClass<System.Type[]>)+40]");
								obj = (UnityEngine.Object)0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj2 = default;
								bool flag6 = obj2 == null;
								array = null;
								actionOrderManager = (ActionOrderManager)(object)typeFromHandle;
								if (flag6)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj3 = default;
									throw obj3;
								}
							}
							if (array2.Length <= 0)
							{
								goto IL_06b8;
							}
							array2[0] = typeFromHandle;
							GameObject gameObject = new GameObject("SRouteFrame", array2);
							bool flag7 = (object)gameObject == null;
							Vector2 vector = (Vector2)0;
							obj = (UnityEngine.Object)(object)"SRouteFrame";
							array = array2;
							actionOrderManager = (ActionOrderManager)(object)gameObject;
							if (!flag7)
							{
								Transform transform2 = gameObject.transform;
								bool flag8 = (object)transform2 == null;
								Transform transform3 = null;
								if (!flag8)
								{
									bool flag9 = (object)transform2.GetType() != typeof(RectTransform);
									transform3 = null;
									if (!flag9)
									{
										transform3 = transform2;
									}
									bool flag10 = (object)transform3 == null;
									vector = (Vector2)0;
									nint num2 = (nint)typeof(RectTransform);
									array = array2;
									if (flag10)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
										goto IL_06b8;
									}
								}
								Transform transform4 = localizedText.transform;
								bool flag11 = (object)transform4 == null;
								vector = (Vector2)0;
								obj = null;
								array = array2;
								actionOrderManager = (ActionOrderManager)(object)localizedText;
								if (!flag11)
								{
									Transform parent2 = transform4.parent;
									bool flag12 = (object)transform3 == null;
									vector = (Vector2)0;
									obj = null;
									array = array2;
									actionOrderManager = (ActionOrderManager)(object)transform4;
									if (!flag12)
									{
										transform3.SetParent(parent2, worldPositionStays: false);
										float screenHeight = default;
										Vector2 mouseClickPosition = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight);
										((RectTransform)transform3).anchorMin = mouseClickPosition;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDEC0");
										Vector2 anchorMax = default;
										((RectTransform)transform3).anchorMax = anchorMax;
										Vector2 mouseClickPosition2 = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight);
										((RectTransform)transform3).offsetMin = mouseClickPosition2;
										Vector2 mouseClickPosition3 = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight);
										((RectTransform)transform3).offsetMax = mouseClickPosition3;
										LayoutElement layoutElement = gameObject.AddComponent<LayoutElement>();
										bool flag13 = (object)layoutElement == null;
										vector = (Vector2)0;
										obj = (UnityEngine.Object)0;
										array = null;
										actionOrderManager = (ActionOrderManager)(object)gameObject;
										if (!flag13)
										{
											layoutElement.ignoreLayout = true;
											Vector2 mouseClickPosition4 = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight);
											float num3 = default;
											Vector2 offsetMin = default;
											Vector2 offsetMax = default;
											AddEdge((RectTransform)transform3, (Vector2)num3, (Vector2)num3, offsetMin, offsetMax);
											Vector2 mouseClickPosition5 = ((MousePositionDebug)null).GetMouseClickPosition(num3);
											AddEdge((RectTransform)transform3, (Vector2)num3, (Vector2)num3, offsetMin, offsetMax);
											Vector2 mouseClickPosition6 = ((MousePositionDebug)null).GetMouseClickPosition(num3);
											AddEdge((RectTransform)transform3, (Vector2)num3, (Vector2)num3, offsetMin, offsetMax);
											Vector2 mouseClickPosition7 = ((MousePositionDebug)null).GetMouseClickPosition(num3);
											AddEdge((RectTransform)transform3, (Vector2)num3, (Vector2)num3, offsetMin, offsetMax);
											RectTransform[] array3 = frames;
											bool flag14 = frames == null;
											vector = (Vector2)num3;
											obj = transform3;
											array = (Type[])num3;
											actionOrderManager = (ActionOrderManager)(object)this;
											if (!flag14)
											{
												if (index < array3.Length)
												{
													array3[index] = (RectTransform)transform3;
													return (RectTransform)transform3;
												}
												goto IL_06b8;
											}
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
				actionOrderManager = (ActionOrderManager)(object)frames;
				bool flag15 = frames == null;
				obj = null;
				array = null;
				if (!flag15)
				{
					if (index < (nint)((MonoBehaviour)actionOrderManager).m_CancellationTokenSource)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v443 @ rcx_v5 (ActionOrderManager)+20+index @ rdx (System.Int32)*8]");
						return (RectTransform)0;
					}
					goto IL_06b8;
				}
			}
		}
		goto IL_0673;
		IL_05fd:
		return null;
		IL_06b8:
		return (RectTransform)(object)new IndexOutOfRangeException();
		IL_0673:
		throw new NullReferenceException();
	}

	private unsafe void AddEdge(RectTransform parent, Vector2 anchorMin, Vector2 anchorMax, Vector2 offsetMin, Vector2 offsetMax)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_00ed: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_01ab: Expected VT, but got Obj
		//IL_01b4: Expected VT, but got I4
		//IL_01c5: Expected VT, but got Obj
		//IL_011b: Expected I, but got Obj
		//IL_012b: Expected Obj, but got I
		//IL_01f7: Expected VT, but got Obj
		//IL_0200: Expected VT, but got I4
		//IL_0216: Expected VT, but got Obj
		//IL_03e5: Expected VT, but got Obj
		//IL_03ee: Expected VT, but got I4
		//IL_03fc: Expected I, but got Obj
		//IL_02da: Expected VT, but got I4
		//IL_02e3: Expected VT, but got I4
		//IL_02e9: Expected Obj, but got I
		//IL_02f1: Expected VT, but got Obj
		//IL_0307: Expected I, but got Obj
		//IL_0321: Expected Obj, but got I
		//IL_032e: Expected VT, but got Ref
		//IL_0336: Expected I, but got Obj
		//IL_0346: Expected Obj, but got I
		//IL_0356: Expected Obj, but got I
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Vector2 vector = anchorMin;
		Vector2 vector2 = anchorMax;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v164 @ rdx_v28 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				vector = anchorMin;
				vector2 = anchorMax;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v331 @ rdx_v26 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				vector = anchorMin;
				vector2 = anchorMax;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj4 = default;
					throw obj4;
				}
			}
			array[1] = typeFromHandle2;
			GameObject gameObject = new GameObject("Edge", array);
			bool flag4 = (object)gameObject == null;
			vector = (Vector2)array;
			vector2 = (Vector2)0;
			text = "Edge";
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag4)
			{
				Transform transform = gameObject.transform;
				bool flag5 = (object)transform == null;
				vector = (Vector2)array;
				vector2 = (Vector2)0;
				text = (string)(object)typeof(RectTransform);
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag5)
				{
					bool flag6 = (object)transform.GetType() != typeof(RectTransform);
					Transform transform2 = null;
					if (!flag6)
					{
						transform2 = transform;
					}
					bool flag7 = (object)transform2 == null;
					vector = (Vector2)array;
					vector2 = (Vector2)0;
					nint num3 = (nint)typeof(RectTransform);
					if (flag7)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						throw new IndexOutOfRangeException();
					}
					transform2.SetParent(parent, worldPositionStays: false);
					((RectTransform)transform2).anchorMin = anchorMin;
					((RectTransform)transform2).anchorMax = anchorMax;
					Vector2 offsetMin2 = default;
					((RectTransform)transform2).offsetMin = offsetMin2;
					Vector2 offsetMax2 = default;
					((RectTransform)transform2).offsetMax = offsetMax2;
					Image component = gameObject.GetComponent<Image>();
					bool flag8 = (object)component == null;
					vector = (Vector2)0;
					vector2 = (Vector2)0;
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag8)
					{
						nint num4 = (nint)component;
						Color color = currentFrameColor;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v425 @ r8_v12 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
						object obj5 = 0;
						object obj6 = default;
						component.color = (Color)(&obj6);
						nint num5 = (nint)component;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v430 @ r8_v14 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
						object obj7 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v430 @ r8_v14 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
						object obj8 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v309 @ rax_v32 (should have been resolved before IL gen)");
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	public SRouteMassage()
	{
		//IL_0031: Expected I4, but got I8
		Color color = default;
		currentFrameColor = color;
		correctColor = color;
		slotColorAlpha = 0.6f;
		wrongColor = color;
		List<MassageActionInfo> list = new List<MassageActionInfo>();
		combo = list;
		frames = new RectTransform[6];
		currentSlot = -1;
	}
}
