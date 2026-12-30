using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

public class PoseChangeTalk : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CSay_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public string key;

		public RageReaction rage;

		public bool arin;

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
		public _003CSay_003Ed__14(int _003C_003E1__state)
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
			//IL_01b9: Expected I4, but got I8
			//IL_01cc: Expected I4, but got Obj
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (!string.IsNullOrEmpty(key))
				{
					RageReaction rageReaction = rage;
					if ((object)rage != null)
					{
						rage.ClearLine(rageReaction.playerText, false);
						rage.ClearLine(rageReaction.arinText, false);
						if (!arin)
						{
							if ((object)rage != null)
							{
								rage.ShowPlayerLine(key);
								goto IL_013a;
							}
						}
						else if ((object)rage != null)
						{
							rage.ShowArinLine(key);
							goto IL_013a;
						}
					}
					goto IL_01be;
				}
			}
			else if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			return false;
			IL_013a:
			if ((object)rage != null)
			{
				IEnumerator enumerator = rage.WaitLine();
				_003C_003E2__current = enumerator;
				_003C_003E1__state = 1;
				return true;
			}
			goto IL_01be;
			IL_01be:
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
	private sealed class _003CTalkRoutine_003Ed__8 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public PoseChangeTalk _003C_003E4__this;

		public RageReaction rage;

		public int nextPose;

		public Action proceed;

		private MassageState _003Cstate_003E5__2;

		private bool _003ChadOrder_003E5__3;

		private bool _003CobeyedPoseOrder_003E5__4;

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
		public _003CTalkRoutine_003Ed__8(int _003C_003E1__state)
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
			//IL_05ac: Expected I4, but got I8
			//IL_06ed: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_0194: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_009e: Expected I4, but got I8
			//IL_0048: Unknown result type (might be due to invalid IL or missing references)
			//IL_004d: Expected Obj, but got Unknown
			//IL_008a: Expected I4, but got I8
			//IL_04e1: Expected Obj, but got I4
			//IL_0152: Expected Obj, but got I4
			//IL_0180: Expected Obj, but got I4
			//IL_039e: Expected Obj, but got I
			PoseChangeTalk poseChangeTalk = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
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
								goto IL_0563;
							}
							_003C_003E1__state = -1;
							goto IL_07bc;
						}
					}
					_003C_003E1__state = -1;
					goto IL_0767;
				}
				_003C_003E1__state = -1;
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer != null)
					{
						if (nowPlayer.smChoice != 0)
						{
							string prefix = ReplyPrefix(_003Cstate_003E5__2, _003ChadOrder_003E5__3, _003CobeyedPoseOrder_003E5__4);
							string key = Pick(prefix);
							IEnumerator enumerator = Say(rage, arin: true, key);
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 3;
							return true;
						}
						string prefix2;
						if (~(_003CobeyedPoseOrder_003E5__4 ? 1u : 0u) == 0)
						{
							prefix2 = "request_pose_obey";
						}
						else if (_003ChadOrder_003E5__3)
						{
							prefix2 = "request_pose_change";
						}
						else
						{
							MassageState massageState = _003Cstate_003E5__2;
							if (_003Cstate_003E5__2 == null)
							{
								goto IL_06df;
							}
							bool flag2 = MassageState.IsDozingOrAsleep(massageState.relaxation);
							bool flag3 = !flag2;
							float relaxation = massageState.relaxation;
							if (flag3)
							{
								goto IL_0767;
							}
							relaxation = massageState.relaxation;
							prefix2 = "pose_change_reply_dozing";
						}
						string text = Pick(prefix2);
						if (text == null)
						{
							goto IL_0767;
						}
						string text2 = LanguageManager.GetText(text);
						bool flag4 = !_003ChadOrder_003E5__3;
						string line = text2;
						if (!flag4)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502690");
							object obj4 = default;
							if (obj4 == null)
							{
								goto IL_06df;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v134 @ rax_v85+188]");
							string text3 = LineFormat.Format(text2, (string)0);
							line = text3;
						}
						RageReaction rageReaction = rage;
						if ((object)rage != null)
						{
							rage.ClearLine(rageReaction.playerText, false);
							rage.ClearLine(rageReaction.arinText, false);
							RageReaction rageReaction2 = rage;
							if ((object)rage != null)
							{
								rage.ShowLineText(rageReaction2.arinText, line);
								if ((object)rage != null)
								{
									IEnumerator enumerator2 = rage.WaitLine();
									_003C_003E2__current = enumerator2;
									_003C_003E1__state = 2;
									return true;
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
					poseChangeTalk.playing = true;
					RageReaction rageReaction3 = rage;
					if ((object)rage != null)
					{
						rageReaction3.IsPlaying = true;
						rage.SetUILocked(locked: true);
						MassageStateManager massageStateManager = MassageStateManager.Instance;
						if ((object)MassageStateManager.Instance != null)
						{
							_003Cstate_003E5__2 = massageStateManager.State;
							bool flag5 = ArinRequest.Instance != null;
							if (flag5)
							{
								if ((object)ArinRequest.Instance == null)
								{
									goto IL_06df;
								}
								flag5 = ArinRequest.Instance.CancelForNext();
							}
							_003ChadOrder_003E5__3 = flag5;
							bool flag6;
							if (!(ArinRequest.Instance != null))
							{
								flag6 = false;
							}
							else
							{
								ArinRequest arinRequest = ArinRequest.Instance;
								if ((object)ArinRequest.Instance == null)
								{
									goto IL_06df;
								}
								flag6 = arinRequest.PoseOrderObeyed;
							}
							bool flag7 = !flag6;
							bool flag8 = !flag7;
							_003CobeyedPoseOrder_003E5__4 = flag8;
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object arg = default;
							string key2 = $"pose_change_ask_{arg}";
							IEnumerator enumerator3 = Say(rage, arin: false, key2);
							_003C_003E2__current = enumerator3;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
			}
			goto IL_06df;
			IL_07bc:
			if ((object)ArinRequest.Instance != null)
			{
				ArinRequest.Instance.IssueAfterPoseChange();
			}
			goto IL_0563;
			IL_04b2:
			if ((object)_003C_003E4__this != null)
			{
				object obj5 = nextPose - 2;
				bool playing = obj5 == null;
				poseChangeTalk.playing = playing;
				Action action = proceed;
				if (proceed != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v153.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					if (nextPose != 2)
					{
						goto IL_07bc;
					}
					_003C_003E2__current = new _003CTowelOffer_003Ed__9(0)
					{
						_003C_003E4__this = _003C_003E4__this,
						_003C_003E1__state = 0,
						rage = rage
					};
					_003C_003E1__state = 4;
					return true;
				}
			}
			goto IL_06df;
			IL_0563:
			return false;
			IL_06df:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0767:
			RageReaction rageReaction4 = rage;
			if (nextPose == 2)
			{
				if ((object)rage != null)
				{
					rage.ClearLine(rageReaction4.playerText, false);
					rage.ClearLine(rageReaction4.arinText, false);
					if ((object)rage != null)
					{
						rage.ReleaseDialogueFace();
						UIManager uIManager = UnityEngine.Object.FindFirstObjectByType<UIManager>();
						bool flag9 = (object)uIManager == null;
						bool flag10 = false;
						object obj6 = 0;
						if (!flag9)
						{
							uIManager.SetNextButtonLocked(locked: false);
							flag10 = false;
							obj6 = 0;
						}
						goto IL_04b2;
					}
				}
			}
			else if ((object)rage != null)
			{
				rage.Finish(true);
				bool flag10 = false;
				goto IL_04b2;
			}
			goto IL_06df;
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
	private sealed class _003CTowelOffer_003Ed__9 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RageReaction rage;

		public PoseChangeTalk _003C_003E4__this;

		private BodyPoseController _003Cbody_003E5__2;

		private UIManager _003Cui_003E5__3;

		private PlayerData _003Cplayer_003E5__4;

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
		public _003CTowelOffer_003Ed__9(int _003C_003E1__state)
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
				if (_003C_003E1__state > 9)
				{
					break;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rdx_v1+5A9668+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v52 @ rcx_v3 (should have been resolved before IL gen)");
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

	private bool playing;

	public static PoseChangeTalk Instance { get; private set; }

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

	public bool TryPlay(int nextPose, Action proceed)
	{
		//IL_0145: Expected I4, but got Obj
		UnityEngine.Object obj = RageReaction.Instance;
		if (!playing)
		{
			bool flag = RageReaction.Instance == null;
			if (!flag)
			{
				if ((object)RageReaction.Instance == null)
				{
					goto IL_0137;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v64 @ rdi_v1 (UnityEngine.Object)+20]");
				if ((nint)0 == (flag ? 1 : 0))
				{
					if (SleepCutController.Instance != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
						SleepCutController sleepCutController = default;
						if ((object)sleepCutController == null)
						{
							goto IL_0137;
						}
						if (sleepCutController.IsOpen)
						{
							goto IL_0129;
						}
					}
					_003CTalkRoutine_003Ed__8 obj2 = new _003CTalkRoutine_003Ed__8(0);
					obj2._003C_003E1__state = 0;
					obj2._003C_003E4__this = this;
					obj2.rage = RageReaction.Instance;
					obj2.nextPose = nextPose;
					obj2.proceed = proceed;
					Coroutine coroutine = StartCoroutine(obj2);
					return true;
				}
			}
		}
		goto IL_0129;
		IL_0129:
		return false;
		IL_0137:
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	[IteratorStateMachine(typeof(_003CTalkRoutine_003Ed__8))]
	private IEnumerator TalkRoutine(RageReaction rage, int nextPose, Action proceed)
	{
		_003CTalkRoutine_003Ed__8 obj = new _003CTalkRoutine_003Ed__8(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.rage = rage;
		obj.nextPose = nextPose;
		obj.proceed = proceed;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CTowelOffer_003Ed__9))]
	private IEnumerator TowelOffer(RageReaction rage)
	{
		_003CTowelOffer_003Ed__9 obj = new _003CTowelOffer_003Ed__9(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.rage = rage;
		return obj;
	}

	private static bool IsUncomfortable(MassageState state)
	{
		//IL_0068: Expected I4, but got Obj
		if (state != null)
		{
			if (!state.lastActionRejected)
			{
				return false;
			}
			bool flag = MassageState.IsDozingOrAsleep(state.relaxation);
			return (byte)((flag ? 1u : 0u) ^ 1u) != 0;
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private static string ReplyPrefix(MassageState state, bool hadOrder, bool obeyedPoseOrder)
	{
		string result2;
		if (!obeyedPoseOrder)
		{
			if (hadOrder)
			{
				return "request_pose_change";
			}
			if (state != null)
			{
				if (state.lastActionRejected && !MassageState.IsDozingOrAsleep(state.relaxation))
				{
					return "pose_change_reply_rage";
				}
				if (MassageState.IsDozingOrAsleep(state.relaxation))
				{
					return "pose_change_reply_dozing";
				}
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer != null)
					{
						if (nowPlayer.smChoice != 1)
						{
							bool flag = nowPlayer.smChoice == 2;
							string result = "pose_change_reply_m";
							if (!flag)
							{
								result = "pose_change_reply";
							}
							return result;
						}
						return "pose_change_reply_s";
					}
				}
			}
		}
		else
		{
			DataManager instance2 = DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				PlayerData nowPlayer2 = instance2.nowPlayer;
				if (instance2.nowPlayer != null)
				{
					string text;
					if (nowPlayer2.smChoice == 1)
					{
						text = "_s";
					}
					else
					{
						if (nowPlayer2.smChoice != 2)
						{
							goto IL_01fa;
						}
						text = "_m";
					}
					string text2 = "request_pose_obey" + text;
					if (text2 != null)
					{
						string text3 = Pick(text2);
						bool flag2 = text3 != null;
						result2 = text2;
						if (flag2)
						{
							goto IL_02a1;
						}
					}
					goto IL_01fa;
				}
			}
		}
		return (string)(object)new NullReferenceException();
		IL_01fa:
		result2 = "request_pose_obey";
		goto IL_02a1;
		IL_02a1:
		return result2;
	}

	private static string RoutePrefix(string prefix)
	{
		DataManager instance = DataManager.instance;
		string result;
		if ((object)DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				string text;
				if (nowPlayer.smChoice == 1)
				{
					text = "_s";
				}
				else
				{
					bool flag = nowPlayer.smChoice != 2;
					result = prefix;
					if (flag)
					{
						goto IL_012a;
					}
					text = "_m";
				}
				string text2 = prefix + text;
				bool flag2 = text2 == null;
				result = prefix;
				if (!flag2)
				{
					string text3 = Pick(text2);
					bool flag3 = text3 == null;
					result = prefix;
					if (!flag3)
					{
						result = text2;
					}
				}
				goto IL_012a;
			}
		}
		return (string)(object)new NullReferenceException();
		IL_012a:
		return result;
	}

	private static string Pick(string prefix)
	{
		//IL_010e: Expected Obj, but got I4
		//IL_00c4: Unknown result type (might be due to invalid IL or missing references)
		//IL_00c9: Expected I4, but got Unknown
		//IL_006f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0074: Expected Obj, but got Unknown
		//IL_0083: Expected Obj, but got I4
		//IL_008c: Expected Obj, but got I4
		object obj = 0;
		object arg = default;
		object arg2 = default;
		while (true)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string key = $"{prefix}_{arg}";
			string text = LanguageManager.GetText(key);
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string text2 = $"{prefix}_{arg2}";
			if (!(text != text2))
			{
				break;
			}
			obj++;
			object obj2 = 1 + 1;
			object obj3 = 1;
			object obj4 = obj2;
		}
		if (obj == null)
		{
			return null;
		}
		int maxExclusive = obj + 1;
		int num = UnityEngine.Random.Range(1, maxExclusive);
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg3 = default;
		return $"{prefix}_{arg3}";
	}

	[IteratorStateMachine(typeof(_003CSay_003Ed__14))]
	private static IEnumerator Say(RageReaction rage, bool arin, string key)
	{
		_003CSay_003Ed__14 obj = new _003CSay_003Ed__14(0);
		obj._003C_003E1__state = 0;
		obj.rage = rage;
		obj.arin = arin;
		obj.key = key;
		return obj;
	}
}
