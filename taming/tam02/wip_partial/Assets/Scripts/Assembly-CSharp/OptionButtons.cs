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
using WRMY.Lobby;

public class OptionButtons : MonoBehaviour
{
	private enum Stage
	{
		Early = 0,
		Mid = 1,
		Late = 2
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass53_0
	{
		public OptionButtons _003C_003E4__this;

		public bool top;

		internal void _003CUndressRoutine_003Eb__0()
		{
			_003C_003E4__this.SetClothes(top, on: false);
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass54_0
	{
		public bool success;

		internal void _003CM1UndressRoutine_003Eb__0(bool result)
		{
			success = result;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass60_0
	{
		public OptionButtons _003C_003E4__this;

		public bool top;

		internal void _003CWearRoutine_003Eb__0()
		{
			_003C_003E4__this.SetClothes(top, on: true);
		}
	}

	[CompilerGenerated]
	private sealed class _003CEarlyRoutine_003Ed__55 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public OptionButtons _003C_003E4__this;

		public RageReaction rage;

		public string item;

		public bool top;

		private MassageState _003Cstate_003E5__2;

		private string _003CstopKey_003E5__3;

		private int _003Cchance_003E5__4;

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
		public _003CEarlyRoutine_003Ed__55(int _003C_003E1__state)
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
				if (_003C_003E1__state > 16)
				{
					break;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rdx_v1+5A56E4+v31 @ rax_v2 (System.Int32)*4]");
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

	[CompilerGenerated]
	private sealed class _003CLateRoutine_003Ed__59 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public OptionButtons _003C_003E4__this;

		public RageReaction rage;

		public string item;

		private string _003Croute_003E5__2;

		private bool _003Chigh_003E5__3;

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
		public _003CLateRoutine_003Ed__59(int _003C_003E1__state)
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
			//IL_012e: Expected I4, but got I8
			//IL_0078: Expected I4, but got I8
			//IL_0052: Expected I4, but got I8
			//IL_0398: Expected I4, but got Obj
			OptionButtons optionButtons = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				bool flag2 = (byte)(_003C_003E1__state - 1) != 0;
				if (!flag)
				{
					if (flag2)
					{
						_003C_003E1__state = -1;
						optionButtons.lastSuccess = flag2;
					}
					return false;
				}
				_003C_003E1__state = -1;
				if ((object)optionButtons.bodyPoseController != null)
				{
					bool flag3 = !_003Chigh_003E5__3;
					string faceName = "Normal";
					if (!flag3)
					{
						faceName = "Aroused";
					}
					optionButtons.bodyPoseController.PlayFaceOnceThenIdle(faceName);
				}
				bool flag4 = _003Chigh_003E5__3;
				string text = "high";
				if (!flag4)
				{
					text = "low";
				}
				string key = "undress_late_" + text + "_" + _003Croute_003E5__2;
				IEnumerator enumerator = Say(rage, arin: true, key);
				_003C_003E2__current = enumerator;
				_003C_003E1__state = 2;
				return true;
			}
			_003C_003E1__state = -1;
			string routeKey = RouteKey;
			_003Croute_003E5__2 = routeKey;
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			bool flag5 = massageState.arousal < optionButtons.lateHighArousal;
			bool flag6 = !flag5;
			_003Chigh_003E5__3 = flag6;
			string[] array = new string[5];
			if (array.Length > 0)
			{
				array[0] = "undress_";
				if (array.Length > 1)
				{
					array[1] = _003Croute_003E5__2;
					if (array.Length > 2)
					{
						array[2] = "_";
						if (array.Length > 3)
						{
							array[3] = item;
							if (array.Length > 4)
							{
								array[4] = "_ask";
								string key2 = string.Concat(array);
								IEnumerator enumerator2 = Say(rage, arin: false, key2);
								_003C_003E2__current = enumerator2;
								_003C_003E1__state = 1;
								return true;
							}
						}
					}
				}
			}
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
	private sealed class _003CM1UndressRoutine_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public OptionButtons _003C_003E4__this;

		public bool top;

		private _003C_003Ec__DisplayClass54_0 _003C_003E8__1;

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
		public _003CM1UndressRoutine_003Ed__54(int _003C_003E1__state)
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
			//IL_0139: Expected I4, but got I8
			//IL_0292: Expected I4, but got Obj
			OptionButtons optionButtons = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass54_0 obj = new _003C_003Ec__DisplayClass54_0();
				_003C_003E8__1 = obj;
				if ((object)_003C_003E4__this != null)
				{
					optionButtons.isTalking = true;
					_003C_003Ec__DisplayClass54_0 obj2 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj2.success = false;
						float neededM = ((~(top ? 1u : 0u) != 0) ? optionButtons.sRoutePantyS : optionButtons.sRouteBraS);
						Action<bool> done = (bool result) =>
						{
							_003C_003E8__1.success = result;
						};
						if ((object)M1Massage.Instance != null)
						{
							IEnumerator enumerator = M1Massage.Instance.Undress(top, neededM, done);
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0310;
				}
				_003C_003Ec__DisplayClass54_0 obj3 = _003C_003E8__1;
				_003C_003E1__state = -1;
				if (_003C_003E8__1 != null)
				{
					if (obj3.success)
					{
						if (!top)
						{
							goto IL_0209;
						}
						DataManager instance = DataManager.instance;
						if ((object)DataManager.instance != null)
						{
							PlayerData nowPlayer = instance.nowPlayer;
							if (instance.nowPlayer != null)
							{
								nowPlayer.braShownBefore = true;
								if (top)
								{
									EroUnlocks.NipplesSeen();
								}
								goto IL_0209;
							}
						}
					}
					else if ((object)_003C_003E4__this != null)
					{
						goto IL_0271;
					}
				}
			}
			goto IL_0284;
			IL_0209:
			if ((object)_003C_003E4__this != null)
			{
				_003C_003E4__this.SetClothes(top, on: false);
				if ((object)SMMassage.Instance != null)
				{
					SMMassage.Instance.RefreshCutBody();
				}
				goto IL_0271;
			}
			goto IL_0284;
			IL_0271:
			optionButtons.isTalking = false;
			goto IL_0310;
			IL_0310:
			return false;
			IL_0284:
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
	private sealed class _003CMidRoutine_003Ed__57 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public OptionButtons _003C_003E4__this;

		public RageReaction rage;

		public string item;

		private MassageState _003Cstate_003E5__2;

		private string _003Croute_003E5__3;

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
		public _003CMidRoutine_003Ed__57(int _003C_003E1__state)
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
			int num = _003C_003E1__state;
			if (_003C_003E1__state <= 8)
			{
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rdx_v1+5A6754+v31 @ rax_v2 (System.Int32)*4]");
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

	[CompilerGenerated]
	private sealed class _003CSRouteRoutine_003Ed__58 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public bool top;

		public OptionButtons _003C_003E4__this;

		public RageReaction rage;

		public string item;

		private float _003Cneed_003E5__2;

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
		public _003CSRouteRoutine_003Ed__58(int _003C_003E1__state)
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
			//IL_0445: Expected I4, but got I8
			//IL_04c6: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_00c4: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_0083: Expected I4, but got I8
			//IL_006e: Expected I4, but got I8
			OptionButtons optionButtons = _003C_003E4__this;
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
							return false;
						}
					}
					else
					{
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this == null)
						{
							goto IL_04b8;
						}
						optionButtons.lastSuccess = true;
					}
					return false;
				}
				_003C_003E1__state = -1;
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer != null)
					{
						if (!(nowPlayer.s < _003Cneed_003E5__2))
						{
							if ((object)_003C_003E4__this != null)
							{
								if ((object)optionButtons.bodyPoseController != null)
								{
									optionButtons.bodyPoseController.PlayFaceOnceThenIdle("Unsure");
								}
								RageReaction rageReaction = rage;
								if ((object)rage != null)
								{
									rage.ClearLine(rageReaction.playerText, false);
									rage.ClearLine(rageReaction.arinText, false);
									RageReaction rageReaction2 = rage;
									string prefix = "sr_undress_ok_" + item;
									string line = ArinRequest.RandomLine(prefix);
									if ((object)rage != null)
									{
										rage.ShowLineText(rageReaction2.arinText, line);
										if ((object)rage != null)
										{
											IEnumerator enumerator = rage.WaitLine();
											_003C_003E2__current = enumerator;
											_003C_003E1__state = 2;
											return true;
										}
									}
								}
							}
						}
						else
						{
							MassageStateManager massageStateManager = MassageStateManager.Instance;
							if ((object)MassageStateManager.Instance != null)
							{
								MassageState massageState = massageStateManager.State;
								if (massageStateManager.State != null)
								{
									int refusals = massageState.refusals + 1;
									massageState.refusals = refusals;
									if ((object)_003C_003E4__this != null)
									{
										if ((object)optionButtons.bodyPoseController != null)
										{
											optionButtons.bodyPoseController.PlayFaceOnceThenIdle("Reject");
										}
										RageReaction rageReaction3 = rage;
										if ((object)rage != null)
										{
											rage.ClearLine(rageReaction3.playerText, false);
											rage.ClearLine(rageReaction3.arinText, false);
											RageReaction rageReaction4 = rage;
											string line2 = ArinRequest.RandomLine("sr_undress_refuse");
											if ((object)rage != null)
											{
												rage.ShowLineText(rageReaction4.arinText, line2);
												if ((object)rage != null)
												{
													IEnumerator enumerator2 = rage.WaitLine();
													_003C_003E2__current = enumerator2;
													_003C_003E1__state = 3;
													return true;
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
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					float num = ((!top) ? optionButtons.sRoutePantyS : optionButtons.sRouteBraS);
					_003Cneed_003E5__2 = num;
					string key = "undress_s_" + item + "_ask";
					IEnumerator enumerator3 = Say(rage, arin: false, key);
					_003C_003E2__current = enumerator3;
					_003C_003E1__state = 1;
					return true;
				}
			}
			goto IL_04b8;
			IL_04b8:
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
	private sealed class _003CSay_003Ed__64 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RageReaction rage;

		public bool arin;

		public string key;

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
		public _003CSay_003Ed__64(int _003C_003E1__state)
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
			//IL_003b: Expected I4, but got I8
			//IL_019c: Expected I4, but got I8
			//IL_01af: Expected I4, but got Obj
			if (_003C_003E1__state == 0)
			{
				RageReaction rageReaction = rage;
				_003C_003E1__state = -1;
				if ((object)rage != null)
				{
					rage.ClearLine(rageReaction.playerText, false);
					rage.ClearLine(rageReaction.arinText, false);
					if (!arin)
					{
						if ((object)rage != null)
						{
							rage.ShowPlayerLine(key);
							goto IL_011d;
						}
					}
					else if ((object)rage != null)
					{
						rage.ShowArinLine(key);
						goto IL_011d;
					}
				}
				goto IL_01a1;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			return false;
			IL_01a1:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_011d:
			if ((object)rage != null)
			{
				IEnumerator enumerator = rage.WaitLine();
				_003C_003E2__current = enumerator;
				_003C_003E1__state = 1;
				return true;
			}
			goto IL_01a1;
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
	private sealed class _003CSayParts_003Ed__56 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public int from;

		public string key;

		public RageReaction rage;

		public bool arin;

		private int _003Cn_003E5__2;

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
		public _003CSayParts_003Ed__56(int _003C_003E1__state)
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
			//IL_0147: Expected I4, but got I8
			if (_003C_003E1__state == 0)
			{
				_003Cn_003E5__2 = from;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_00f5;
				}
				int num = _003Cn_003E5__2 + 1;
				_003Cn_003E5__2 = num;
			}
			bool flag = _003Cn_003E5__2 == 1;
			object obj = key;
			_003C_003E1__state = -1;
			if (!flag)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				string text = $"{key}_{arg}";
				obj = text;
			}
			string text2 = LanguageManager.GetText((string)obj);
			if (!(text2 != (string)obj))
			{
				goto IL_00f5;
			}
			IEnumerator enumerator = Say(rage, arin, (string)obj);
			_003C_003E2__current = enumerator;
			_003C_003E1__state = 1;
			return true;
			IL_00f5:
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
	private sealed class _003CSlideSwap_003Ed__68 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public OptionButtons _003C_003E4__this;

		public Action swap;

		private RectTransform _003Cface_003E5__2;

		private RectTransform _003Cbody_003E5__3;

		private Vector2 _003CfaceHome_003E5__4;

		private Vector2 _003CbodyHome_003E5__5;

		private float _003CoutTotal_003E5__6;

		private float _003CinTotal_003E5__7;

		private float _003Ct_003E5__8;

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
		public _003CSlideSwap_003Ed__68(int _003C_003E1__state)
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
			//IL_00f2: Expected I4, but got I8
			//IL_05f5: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_00ba: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_00a6: Expected I4, but got I8
			//IL_006e: Expected I4, but got I8
			//IL_034b: Expected F4, but got I4
			//IL_0387: Expected F4, but got I4
			//IL_0512: Expected F4, but got I4
			//IL_054e: Expected F4, but got I4
			OptionButtons optionButtons = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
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
							goto IL_05a7;
						}
						_003C_003E1__state = -1;
						float deltaTime = Time.deltaTime;
						float num = deltaTime + _003Ct_003E5__8;
						_003Ct_003E5__8 = num;
						goto IL_061e;
					}
					_003C_003E1__state = -1;
					goto IL_0436;
				}
				_003C_003E1__state = -1;
				float deltaTime2 = Time.deltaTime;
				float num2 = deltaTime2 + _003Ct_003E5__8;
				_003Ct_003E5__8 = num2;
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null)
				{
					goto IL_05e7;
				}
				RectTransform rectTransform;
				if (optionButtons.uiManager != null)
				{
					UIManager uiManager = optionButtons.uiManager;
					if ((object)optionButtons.uiManager == null)
					{
						goto IL_05e7;
					}
					rectTransform = uiManager.faceTransform;
				}
				else
				{
					rectTransform = null;
				}
				_003Cface_003E5__2 = rectTransform;
				_003Cbody_003E5__3 = optionButtons.bodyCut;
				Vector2 vector;
				if (_003Cface_003E5__2 != null)
				{
					if ((object)_003Cface_003E5__2 == null)
					{
						goto IL_05e7;
					}
					vector = _003Cface_003E5__2.anchoredPosition;
				}
				else
				{
					float screenHeight = default;
					vector = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight);
				}
				_003CfaceHome_003E5__4 = vector;
				Vector2 vector2;
				if (_003Cbody_003E5__3 != null)
				{
					if ((object)_003Cbody_003E5__3 == null)
					{
						goto IL_05e7;
					}
					vector2 = _003Cbody_003E5__3.anchoredPosition;
				}
				else
				{
					float screenHeight2 = default;
					vector2 = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight2);
				}
				_003CbodyHome_003E5__5 = vector2;
				float num3 = optionButtons.slideStagger + optionButtons.slideOutDuration;
				_003Ct_003E5__8 = 0f;
				_003CoutTotal_003E5__6 = num3;
			}
			Vector2 vector3 = default;
			if (_003CoutTotal_003E5__6 > _003Ct_003E5__8)
			{
				if ((object)_003C_003E4__this != null)
				{
					float num4 = _003Ct_003E5__8 / optionButtons.slideOutDuration;
					if (!(0f > num4))
					{
						if (num4 > 1f)
						{
							num4 = 1f;
						}
					}
					else
					{
						num4 = 0f;
					}
					float amount = num4 * num4;
					Place(_003Cface_003E5__2, vector3, vector3, amount);
					float num5 = _003Ct_003E5__8 - optionButtons.slideStagger;
					float num6 = num5 / optionButtons.slideOutDuration;
					if (!(0f > num6))
					{
						if (num6 > 1f)
						{
							num6 = 1f;
						}
					}
					else
					{
						num6 = 0f;
					}
					float amount2 = num6 * num6;
					Place(_003Cbody_003E5__3, vector3, vector3, amount2);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					goto IL_0876;
				}
			}
			else if ((object)_003C_003E4__this != null)
			{
				Place(_003Cface_003E5__2, vector3, vector3, 1f);
				Place(_003Cbody_003E5__3, vector3, vector3, 1f);
				Action action = swap;
				if (swap != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v182.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					if (!(optionButtons.slideHoldDuration > 0f))
					{
						goto IL_0436;
					}
					WaitForSeconds waitForSeconds = new WaitForSeconds(optionButtons.slideHoldDuration);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 2;
					goto IL_0876;
				}
			}
			goto IL_05e7;
			IL_05e7:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_05a7:
			return false;
			IL_0876:
			return true;
			IL_061e:
			if (_003CinTotal_003E5__7 > _003Ct_003E5__8)
			{
				if ((object)_003C_003E4__this != null)
				{
					float num7 = _003Ct_003E5__8 / optionButtons.slideInDuration;
					if (!(0f > num7))
					{
						if (num7 > 1f)
						{
							num7 = 1f;
						}
					}
					else
					{
						num7 = 0f;
					}
					float num8 = 1f - num7;
					float num9 = 1f - num7;
					float num10 = num9 * num9;
					float num11 = num10 * num8;
					float num12 = 1f - num11;
					float amount3 = 1f - num12;
					Place(_003Cbody_003E5__3, vector3, vector3, amount3);
					float num13 = _003Ct_003E5__8 - optionButtons.slideStagger;
					float num14 = num13 / optionButtons.slideInDuration;
					if (!(0f > num14))
					{
						if (num14 > 1f)
						{
							num14 = 1f;
						}
					}
					else
					{
						num14 = 0f;
					}
					float num15 = 1f - num14;
					float num16 = 1f - num14;
					float num17 = num16 * num16;
					float num18 = num17 * num15;
					float num19 = 1f - num18;
					float amount4 = 1f - num19;
					Place(_003Cface_003E5__2, vector3, vector3, amount4);
					_003C_003E2__current = null;
					_003C_003E1__state = 3;
					goto IL_0876;
				}
			}
			else if ((object)_003C_003E4__this != null)
			{
				Place(_003Cface_003E5__2, vector3, vector3, 0f);
				Place(_003Cbody_003E5__3, vector3, vector3, 0f);
				goto IL_05a7;
			}
			goto IL_05e7;
			IL_0436:
			if ((object)_003C_003E4__this == null)
			{
				goto IL_05e7;
			}
			float num20 = optionButtons.slideStagger + optionButtons.slideInDuration;
			_003Ct_003E5__8 = 0f;
			_003CinTotal_003E5__7 = num20;
			goto IL_061e;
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
	private sealed class _003CStartleOnCue_003Ed__50 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RageReaction rage;

		public FaceZoom zoom;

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
		public _003CStartleOnCue_003Ed__50(int _003C_003E1__state)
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
			//IL_01b0: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_0090: Expected I4, but got I8
			//IL_01d6: Expected I4, but got Obj
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_0071: Expected I4, but got I8
			bool flag = _003C_003E1__state == 0;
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
							goto IL_005c;
						}
						_003C_003E1__state = -1;
						return false;
					}
				}
				RageReaction rageReaction = rage;
				_003C_003E1__state = -1;
				if ((object)rage != null)
				{
					if (!rageReaction.CueReached)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 2;
						return true;
					}
					UnityEngine.Object.FindFirstObjectByType<BodyPoseController>()?.KnockOffTowel();
					if (!(zoom != null))
					{
						goto IL_005c;
					}
					if ((object)zoom != null)
					{
						IEnumerator enumerator = zoom.ZoomOut();
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 3;
						return true;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			_003C_003E1__state = -1;
			_003C_003E2__current = null;
			_003C_003E1__state = 1;
			return true;
			IL_005c:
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
	private sealed class _003CUndressRoutine_003Ed__53 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public OptionButtons _003C_003E4__this;

		public bool top;

		private _003C_003Ec__DisplayClass53_0 _003C_003E8__1;

		private RageReaction _003Crage_003E5__2;

		private bool _003CsRoute_003E5__3;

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
		public _003CUndressRoutine_003Ed__53(int _003C_003E1__state)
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
				if (_003C_003E1__state > 5)
				{
					break;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v56 @ rdx_v1+5A9F60+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v58 @ rcx_v3 (should have been resolved before IL gen)");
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
	private sealed class _003CWakeRoutine_003Ed__49 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public OptionButtons _003C_003E4__this;

		private RageReaction _003Crage_003E5__2;

		private int _003Cchoice_003E5__3;

		private FaceZoom _003Czoom_003E5__4;

		private int _003Cn_003E5__5;

		private string _003CarinKey_003E5__6;

		private bool _003ChasArin_003E5__7;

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
		public _003CWakeRoutine_003Ed__49(int _003C_003E1__state)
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v56 @ rdx_v1+5AA710+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v58 @ rcx_v3 (should have been resolved before IL gen)");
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
	private sealed class _003CWearRoutine_003Ed__60 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public OptionButtons _003C_003E4__this;

		public bool top;

		private _003C_003Ec__DisplayClass60_0 _003C_003E8__1;

		private RageReaction _003Crage_003E5__2;

		private string _003Citem_003E5__3;

		private int _003Cn_003E5__4;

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
		public _003CWearRoutine_003Ed__60(int _003C_003E1__state)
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
			//IL_0507: Expected I4, but got Obj
			//IL_00dc: Expected I4, but got I8
			//IL_0052: Expected I4, but got I8
			OptionButtons optionButtons = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (flag)
				{
					int num = _003Cn_003E5__4 + 1;
					_003Cn_003E5__4 = num;
					_003C_003E1__state = -1;
					goto IL_053e;
				}
				if ((nint)obj != 1)
				{
					goto IL_0530;
				}
				_003C_003E1__state = -1;
				if ((object)_003Crage_003E5__2 != null)
				{
					_003Crage_003E5__2.Finish(true);
					if ((object)_003C_003E4__this != null)
					{
						optionButtons.isTalking = false;
						goto IL_0530;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass60_0 obj2 = new _003C_003Ec__DisplayClass60_0();
				_003C_003E8__1 = obj2;
				_003C_003Ec__DisplayClass60_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					obj3._003C_003E4__this = _003C_003E4__this;
					_003C_003Ec__DisplayClass60_0 obj4 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj4.top = top;
						_003Crage_003E5__2 = RageReaction.Instance;
						if ((object)_003C_003E4__this != null)
						{
							optionButtons.isTalking = true;
							RageReaction rageReaction = _003Crage_003E5__2;
							if ((object)_003Crage_003E5__2 != null)
							{
								rageReaction.IsPlaying = true;
								_003Crage_003E5__2.SetUILocked(locked: true);
								_003C_003Ec__DisplayClass60_0 obj5 = _003C_003E8__1;
								if (_003C_003E8__1 != null)
								{
									bool flag2 = !obj5.top;
									string key = "undress_item_panty";
									if (!flag2)
									{
										key = "undress_item_bra";
									}
									string text = LanguageManager.GetText(key);
									_003Citem_003E5__3 = text;
									_003Cn_003E5__4 = 1;
									goto IL_053e;
								}
							}
						}
					}
				}
			}
			goto IL_04f9;
			IL_053e:
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			string text2 = $"undress_wear_{arg}_player";
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			string text3 = $"undress_wear_{arg2}_arin";
			string text4 = LanguageManager.GetText(text3);
			bool flag3 = text4 != text3;
			bool flag4 = !flag3;
			string text5 = text2;
			if (!flag4)
			{
				text5 = text3;
			}
			string text6 = LanguageManager.GetText(text5);
			bool flag5 = text6 == text5;
			RageReaction rageReaction2 = _003Crage_003E5__2;
			if (flag5)
			{
				if ((object)_003Crage_003E5__2 != null)
				{
					_003Crage_003E5__2.ClearLine(rageReaction2.playerText, false);
					_003Crage_003E5__2.ClearLine(rageReaction2.arinText, false);
					Action swap = () =>
					{
						_003C_003E8__1._003C_003E4__this.SetClothes(_003C_003E8__1.top, on: true);
					};
					if ((object)_003C_003E4__this != null)
					{
						IEnumerator enumerator = _003C_003E4__this.SlideSwap(swap);
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 2;
						goto IL_05cf;
					}
				}
			}
			else if ((object)_003Crage_003E5__2 != null)
			{
				_003Crage_003E5__2.ClearLine(rageReaction2.playerText, false);
				_003Crage_003E5__2.ClearLine(rageReaction2.arinText, false);
				string text7 = LanguageManager.GetText(text5);
				string line = LineFormat.Format(text7, _003Citem_003E5__3);
				RageReaction rageReaction3 = _003Crage_003E5__2;
				Text text8;
				if (!flag3)
				{
					if ((object)_003Crage_003E5__2 == null)
					{
						goto IL_04f9;
					}
					text8 = rageReaction3.playerText;
				}
				else
				{
					if ((object)_003Crage_003E5__2 == null)
					{
						goto IL_04f9;
					}
					text8 = rageReaction3.arinText;
				}
				_003Crage_003E5__2.ShowLineText(text8, line);
				if ((object)_003Crage_003E5__2 != null)
				{
					IEnumerator enumerator2 = _003Crage_003E5__2.WaitLine();
					_003C_003E2__current = enumerator2;
					_003C_003E1__state = 1;
					goto IL_05cf;
				}
			}
			goto IL_04f9;
			IL_05cf:
			return true;
			IL_04f9:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0530:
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

	[Header("Buttons")]
	[SerializeField]
	private Button topButton;

	[SerializeField]
	private Button bottomButton;

	[Tooltip("Shown instead of the two buttons while Arin is asleep. Copied from the top button (centered between the two) if empty")]
	[SerializeField]
	private Button wakeButton;

	[Header("Wake Up")]
	[Tooltip("Relaxation after the player wakes Arin up with the wake button. 90-99 = dozing, so she is still groggy (dozing choice comes next)")]
	[SerializeField]
	private float wakeDozeRelaxation = 95f;

	[Tooltip("Seconds the relaxation gauge takes to drop when she wakes up")]
	[SerializeField]
	private float wakeGaugeDuration;

	[Tooltip("Seconds for the clothes buttons and the wake button to fade out / in when they swap")]
	[SerializeField]
	private float buttonFadeDuration;

	[Header("References")]
	[SerializeField]
	private FaceController faceController;

	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private UIManager uiManager;

	[SerializeField]
	private TimeGaugeUI timeGaugeUI;

	[SerializeField]
	private GambleRoulette gamble;

	[SerializeField]
	private TipToast tipToast;

	[Header("Request")]
	[Tooltip("Seconds of session time used by each undress request")]
	[SerializeField]
	private float requestCostSeconds;

	[Header("Early (before S/M route)")]
	[Tooltip("Beg success chance (%) at arousal 100. Scales linearly with arousal")]
	[SerializeField]
	private float earlyMaxChance;

	[Header("Mid")]
	[Tooltip("Below this arousal she gets angry (rage +1)")]
	[SerializeField]
	private float midRageBelow;

	[Tooltip("From this arousal she agrees. In between she refuses without rage")]
	[SerializeField]
	private float midAcceptFrom;

	[Header("Late")]
	[Tooltip("Chosen route value (S or M) from which the late stage starts")]
	[SerializeField]
	private float lateRouteValue;

	[Tooltip("From this arousal the late-stage lines change to the eager version")]
	[SerializeField]
	private float lateHighArousal;

	[Header("S Route (normal massage)")]
	[Tooltip("S value (%) needed for Arin to take off the bra in the S route")]
	[SerializeField]
	private float sRouteBraS;

	[Tooltip("S value (%) needed for Arin to take off the panties in the S route")]
	[SerializeField]
	private float sRoutePantyS;

	[Header("On Undress")]
	[SerializeField]
	private float relaxationLoss;

	[Tooltip("Relaxation lost when she refuses without getting angry (getting angry costs more, see MassageGaugeUI)")]
	[SerializeField]
	private float refusalRelaxationLoss;

	[SerializeField]
	private float arousalGain;

	[Header("Cut Slide")]
	[Tooltip("Body cut root that slides out (Canvas > Body). Face uses the UIManager face")]
	[SerializeField]
	private RectTransform bodyCut;

	[SerializeField]
	private Vector2 faceOutOffset;

	[SerializeField]
	private Vector2 bodyOutOffset;

	[SerializeField]
	private float slideOutDuration;

	[SerializeField]
	private float slideInDuration;

	[Tooltip("Delay between the face and body cut (they move slightly off-beat)")]
	[SerializeField]
	private float slideStagger;

	[SerializeField]
	private float slideHoldDuration;

	private bool isTalking;

	private bool lastSuccess;

	private bool askedThisSession;

	private Text topLabel;

	private Text bottomLabel;

	private Text wakeLabel;

	public bool TopOn
	{
		get
		{
			//IL_004c: Expected I4, but got Obj
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager.State;
				if (massageStateManager.State != null)
				{
					return massageState.arinBraOn;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public bool BottomOn
	{
		get
		{
			//IL_004c: Expected I4, but got Obj
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager.State;
				if (massageStateManager.State != null)
				{
					return massageState.arinPantyOn;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	private static string RouteKey
	{
		get
		{
			DataManager instance = DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					bool flag = nowPlayer.smChoice != 1;
					string result = "m";
					if (!flag)
					{
						result = "s";
					}
					return result;
				}
			}
			return (string)(object)new NullReferenceException();
		}
	}

	public List<RectTransform> GetVisibleButtonRects()
	{
		//IL_001d: Expected Obj, but got I4
		//IL_002b: Expected I, but got Obj
		//IL_0070: Expected Obj, but got I
		//IL_0093: Expected I, but got Obj
		//IL_010e: Expected Obj, but got I
		//IL_01ac: Expected Obj, but got I
		//IL_021c: Expected Obj, but got I4
		//IL_0225: Expected Obj, but got I4
		//IL_0408: Unknown result type (might be due to invalid IL or missing references)
		//IL_040d: Expected Obj, but got Unknown
		//IL_02a1: Expected Obj, but got I4
		//IL_02b7: Expected I, but got Obj
		//IL_02f3: Expected Obj, but got I4
		//IL_0309: Expected I, but got Obj
		//IL_036b: Expected Obj, but got I4
		//IL_0381: Expected I, but got Obj
		//IL_04df: Expected Obj, but got I4
		//IL_04ed: Expected I, but got Obj
		List<RectTransform> list = new List<RectTransform>();
		Button[] array = new Button[3];
		bool flag = array == null;
		UnityEngine.Object obj = (UnityEngine.Object)3;
		nint num = (nint)typeof(Button[]);
		if (!flag)
		{
			if ((object)topButton != null)
			{
				object obj2 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v134 @ rdx_v33+40]");
				obj = (UnityEngine.Object)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag2 = obj3 == null;
				num = (nint)topButton;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Button button = default;
					throw button;
				}
			}
			if (array.Length > 0)
			{
				array[0] = topButton;
				if ((object)bottomButton != null)
				{
					object obj4 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v288 @ rdx_v31+40]");
					object obj5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj6 = default;
					bool flag3 = obj6 == null;
					Button button2 = bottomButton;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Button button3 = default;
						throw button3;
					}
				}
				if (array.Length > 1)
				{
					array[1] = bottomButton;
					if ((object)wakeButton != null)
					{
						object obj7 = array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v383 @ rdx_v29+40]");
						object obj8 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj9 = default;
						bool flag4 = obj9 == null;
						Button button4 = wakeButton;
						if (flag4)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							IntPtr intPtr = default;
							throw intPtr;
						}
					}
					if (array.Length > 2)
					{
						array[2] = wakeButton;
						object obj10 = 0;
						object obj11 = 0;
						while (true)
						{
							if ((nint)obj11 < array.Length)
							{
								if ((nint)obj10 >= array.Length)
								{
									break;
								}
								if (!(array[obj10] != null))
								{
									goto IL_03ff;
								}
								bool flag5 = (object)array[obj10] == null;
								object obj12 = 0;
								obj = null;
								num = (nint)array[obj10];
								if (!flag5)
								{
									GameObject gameObject = array[obj10].gameObject;
									bool flag6 = (object)gameObject == null;
									obj12 = 0;
									obj = null;
									num = (nint)array[obj10];
									if (!flag6)
									{
										if (!gameObject.activeInHierarchy)
										{
											goto IL_03ff;
										}
										Transform transform = array[obj10].transform;
										bool flag7 = list == null;
										obj12 = 0;
										obj = null;
										num = (nint)array[obj10];
										if (!flag7)
										{
											bool flag8 = (object)transform == null;
											RectTransform rectTransform = null;
											if (!flag8)
											{
												bool flag9 = (object)transform.GetType() != typeof(RectTransform);
												rectTransform = null;
												if (!flag9)
												{
													rectTransform = (RectTransform)transform;
												}
												bool flag10 = (object)rectTransform == null;
												obj12 = 0;
												nint num2 = (nint)typeof(RectTransform);
												if (flag10)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
													break;
												}
											}
											list.Add(rectTransform);
											goto IL_03ff;
										}
									}
								}
								goto IL_041f;
							}
							return list;
							IL_03ff:
							obj10++;
							obj11 = obj10;
						}
					}
				}
			}
			return (List<RectTransform>)(object)new IndexOutOfRangeException();
		}
		goto IL_041f;
		IL_041f:
		throw new NullReferenceException();
	}

	private void Awake()
	{
		if (topButton != null)
		{
			Button button = topButton;
			UnityAction call = () =>
			{
				OnClothesButton(top: true);
			};
			button.onClick.AddListener(call);
		}
		if (bottomButton != null)
		{
			Button button2 = bottomButton;
			UnityAction call2 = () =>
			{
				OnClothesButton(top: false);
			};
			button2.onClick.AddListener(call2);
		}
		if (wakeButton == null && topButton != null)
		{
			Button button3 = CreateWakeButton();
			wakeButton = button3;
		}
		if (wakeButton != null)
		{
			Button button4 = wakeButton;
			UnityAction call3 = OnWakeButton;
			button4.onClick.AddListener(call3);
		}
		Text text = ((!(topButton != null)) ? null : topButton.GetComponentInChildren<Text>(includeInactive: true));
		topLabel = text;
		Text text2 = ((!(bottomButton != null)) ? null : bottomButton.GetComponentInChildren<Text>(includeInactive: true));
		bottomLabel = text2;
		bool flag = wakeButton != null;
		bool flag2 = !flag;
		Text text3 = null;
		if (!flag2)
		{
			Text componentInChildren = wakeButton.GetComponentInChildren<Text>(includeInactive: true);
			text3 = componentInChildren;
		}
		wakeLabel = text3;
	}

	private Button CreateWakeButton()
	{
		//IL_0492: Expected Obj, but got I
		bool flag = (object)topButton == null;
		IntPtr intPtr = default;
		Transform transform = (Transform)(nint)intPtr;
		Button button;
		Transform transform5;
		Transform transform7;
		if (!flag)
		{
			Transform transform2 = topButton.transform;
			bool flag2 = (object)transform2 == null;
			transform = null;
			if (!flag2)
			{
				Transform parent = transform2.parent;
				button = UnityEngine.Object.Instantiate(topButton, parent);
				bool flag3 = (object)button == null;
				transform = parent;
				if (!flag3)
				{
					button.name = "Btn_Wake";
					Button.ButtonClickedEvent onClick = new Button.ButtonClickedEvent();
					button.onClick = onClick;
					if (!(bottomButton != null))
					{
						goto IL_042b;
					}
					bool flag4 = (object)bottomButton == null;
					transform = null;
					if (!flag4)
					{
						Transform transform3 = bottomButton.transform;
						bool flag5 = (object)transform3 == null;
						transform = null;
						if (!flag5)
						{
							Transform parent2 = transform3.parent;
							bool flag6 = (object)topButton == null;
							transform = null;
							if (!flag6)
							{
								Transform transform4 = topButton.transform;
								bool flag7 = (object)transform4 == null;
								transform = null;
								if (!flag7)
								{
									Transform parent3 = transform4.parent;
									if (!(parent2 == parent3))
									{
										goto IL_042b;
									}
									bool flag8 = (object)topButton == null;
									transform = parent3;
									if (!flag8)
									{
										transform5 = topButton.transform;
										bool flag9 = (object)transform5 == null;
										RectTransform rectTransform = null;
										if (!flag9)
										{
											bool flag10 = (object)transform5.GetType() != typeof(RectTransform);
											Transform transform6 = null;
											if (!flag10)
											{
												transform6 = transform5;
											}
											bool flag11 = (object)transform6 == null;
											rectTransform = (RectTransform)transform6;
											transform = (Transform)(object)typeof(RectTransform);
											if (flag11)
											{
												goto IL_0557;
											}
										}
										bool flag12 = (object)bottomButton == null;
										transform = (Transform)(object)typeof(RectTransform);
										if (!flag12)
										{
											transform7 = bottomButton.transform;
											bool flag13 = (object)transform7 == null;
											RectTransform rectTransform2 = null;
											if (!flag13)
											{
												bool flag14 = (object)transform7.GetType() != typeof(RectTransform);
												Transform transform8 = null;
												if (!flag14)
												{
													transform8 = transform7;
												}
												bool flag15 = (object)transform8 == null;
												rectTransform2 = (RectTransform)transform8;
												transform = (Transform)(object)typeof(RectTransform);
												if (flag15)
												{
													goto IL_056d;
												}
											}
											Transform transform9 = button.transform;
											bool flag16 = (object)rectTransform == null;
											Transform transform10 = transform9;
											transform = null;
											if (!flag16)
											{
												Vector2 anchoredPosition = rectTransform.anchoredPosition;
												bool flag17 = (object)rectTransform2 == null;
												transform10 = transform9;
												transform = null;
												if (!flag17)
												{
													Vector2 anchoredPosition2 = rectTransform2.anchoredPosition;
													bool flag18 = (object)transform9 == null;
													transform10 = transform9;
													transform = (Transform)(object)typeof(RectTransform);
													if (!flag18)
													{
														bool flag19 = (object)transform9.GetType() != typeof(RectTransform);
														Transform transform11 = null;
														if (!flag19)
														{
															transform11 = transform9;
														}
														bool flag20 = (object)transform11 == null;
														transform10 = transform9;
														transform = (Transform)(object)typeof(RectTransform);
														if (!flag20)
														{
															bool flag21 = (object)transform9.GetType() != typeof(RectTransform);
															Transform transform12 = null;
															if (!flag21)
															{
																transform12 = transform9;
															}
															Vector2 anchoredPosition3 = default;
															((RectTransform)transform12).anchoredPosition = anchoredPosition3;
															transform10 = transform9;
															goto IL_042b;
														}
														transform7 = (Transform)(object)UnityEngine.Object.Instantiate((Button)(object)transform10, transform);
														goto IL_056d;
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
		goto IL_046d;
		IL_046d:
		throw new NullReferenceException();
		IL_0557:
		return UnityEngine.Object.Instantiate((Button)(object)transform5, transform);
		IL_042b:
		GameObject gameObject = button.gameObject;
		bool flag22 = (object)gameObject == null;
		transform = null;
		if (!flag22)
		{
			gameObject.SetActive(value: false);
			return button;
		}
		goto IL_046d;
		IL_056d:
		transform5 = (Transform)(object)UnityEngine.Object.Instantiate((Button)(object)transform7, transform);
		goto IL_0557;
	}

	private void Update()
	{
		//IL_01b4: Expected Obj, but got I4
		//IL_0224: Expected Obj, but got I4
		//IL_01f0: Expected Obj, but got I4
		//IL_028f: Expected Obj, but got I4
		//IL_025b: Expected Obj, but got I4
		//IL_03f7: Expected Obj, but got I4
		//IL_0404: Expected I4, but got Obj
		//IL_043f: Expected Obj, but got I4
		//IL_044c: Expected I4, but got Obj
		//IL_0477: Unknown result type (might be due to invalid IL or missing references)
		//IL_047c: Expected I4, but got Unknown
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		bool flag = massageState.relaxation < 100f;
		bool flag2 = !flag;
		if (isTalking)
		{
			goto IL_0115;
		}
		if (ActionOrderManager.Instance != null)
		{
			ActionOrderManager actionOrderManager = ActionOrderManager.Instance;
			if (actionOrderManager.IsConfirming && !M1Massage.CanUndress)
			{
				goto IL_0115;
			}
		}
		bool flag3;
		if (!(RageReaction.Instance != null))
		{
			flag3 = false;
		}
		else
		{
			RageReaction rageReaction = RageReaction.Instance;
			flag3 = rageReaction.IsPlaying;
		}
		goto IL_03a5;
		IL_0115:
		flag3 = true;
		goto IL_03a5;
		IL_0229:
		object obj;
		if (wakeButton == null)
		{
			obj = 1;
		}
		else
		{
			GameObject gameObject = wakeButton.gameObject;
			bool activeSelf = gameObject.activeSelf;
			obj = (activeSelf ? 1 : 0) ^ 1;
		}
		bool interactable;
		if (flag3)
		{
			interactable = false;
		}
		else
		{
			bool flag4 = massageState.relaxation < 100f;
			interactable = flag4;
		}
		bool flag5;
		object obj2 = (flag5 ? 1 : 0) ^ 1;
		bool visible = (byte)(obj2 & obj) != 0;
		FadeButton(topButton, visible, interactable);
		bool interactable2;
		if (flag3)
		{
			interactable2 = false;
		}
		else
		{
			bool flag6 = massageState.relaxation < 100f;
			interactable2 = flag6;
		}
		object obj3 = (flag5 ? 1 : 0) ^ 1;
		bool visible2 = (byte)(obj3 & obj) != 0;
		FadeButton(bottomButton, visible2, interactable2);
		bool interactable3 = !flag3;
		object obj4;
		bool visible3 = (byte)((flag5 & obj4) ? 1 : 0) != 0;
		FadeButton(wakeButton, visible3, interactable3);
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2.State;
		bool flag7 = !massageState2.arinBraOn;
		string key = "clothes_top_wear";
		if (!flag7)
		{
			key = "clothes_top_remove";
		}
		SetLabel(topLabel, key);
		MassageStateManager massageStateManager3 = MassageStateManager.Instance;
		MassageState massageState3 = massageStateManager3.State;
		bool flag8 = !massageState3.arinPantyOn;
		string key2 = "clothes_bottom_wear";
		if (!flag8)
		{
			key2 = "clothes_bottom_remove";
		}
		SetLabel(bottomLabel, key2);
		SetLabel(wakeLabel, "clothes_wake");
		return;
		IL_03a5:
		if (!flag2)
		{
			flag5 = false;
		}
		else
		{
			bool flag9 = wakeButton != null;
			flag5 = flag9;
		}
		if (topButton != null)
		{
			GameObject gameObject2 = topButton.gameObject;
			if (gameObject2.activeSelf)
			{
				obj4 = 0;
				goto IL_0229;
			}
		}
		if (bottomButton == null)
		{
			obj4 = 1;
		}
		else
		{
			GameObject gameObject3 = bottomButton.gameObject;
			bool activeSelf2 = gameObject3.activeSelf;
			obj4 = (activeSelf2 ? 1 : 0) ^ 1;
		}
		goto IL_0229;
	}

	private static bool IsHidden(Button button)
	{
		//IL_00a7: Expected I4, but got Obj
		if (button == null)
		{
			return true;
		}
		if ((object)button != null)
		{
			GameObject gameObject = button.gameObject;
			if ((object)gameObject != null)
			{
				bool activeSelf = gameObject.activeSelf;
				return (byte)((activeSelf ? 1u : 0u) ^ 1u) != 0;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private void FadeButton(Button button, bool visible, bool interactable)
	{
		//IL_0163: Expected F4, but got I4
		//IL_0293: Unknown result type (might be due to invalid IL or missing references)
		//IL_0298: Expected Obj, but got Unknown
		//IL_02a0: Invalid comparison between F4 and Obj
		//IL_02d1: Expected Obj, but got I4
		//IL_02eb: Expected Obj, but got I4
		if (!(button != null))
		{
			return;
		}
		CanvasGroup component = button.GetComponent<CanvasGroup>();
		bool flag = component == null;
		bool flag2 = !flag;
		CanvasGroup canvasGroup = component;
		if (!flag2)
		{
			GameObject gameObject = button.gameObject;
			CanvasGroup canvasGroup2 = gameObject.AddComponent<CanvasGroup>();
			canvasGroup = canvasGroup2;
		}
		if (visible)
		{
			GameObject gameObject2 = button.gameObject;
			if (!gameObject2.activeSelf)
			{
				canvasGroup.alpha = 0f;
				GameObject gameObject3 = button.gameObject;
				gameObject3.SetActive(value: true);
			}
		}
		GameObject gameObject4 = button.gameObject;
		if (!gameObject4.activeSelf)
		{
			return;
		}
		float alpha = canvasGroup.alpha;
		float num = ((!visible) ? 0f : 1f);
		float deltaTime = Time.deltaTime;
		float num2 = deltaTime / buttonFadeDuration;
		float num3 = num - alpha;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
		object obj = num3 & 0;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
		{
			float num4 = num - alpha;
			float num5 = ((num4 < 0f) ? (-1f) : 1f);
			float num6 = num5 * num2;
			num = num6 + alpha;
		}
		canvasGroup.alpha = num;
		object obj2 = interactable & visible;
		bool flag3 = obj2 == null;
		object obj3 = !flag3;
		bool interactable2;
		if (obj3 == null)
		{
			interactable2 = false;
		}
		else
		{
			float alpha2 = canvasGroup.alpha;
			bool flag4 = alpha2 < 1f;
			interactable2 = !flag4;
		}
		button.interactable = interactable2;
		if (!visible)
		{
			float alpha3 = canvasGroup.alpha;
			if (!(0f < alpha3))
			{
				GameObject gameObject5 = button.gameObject;
				gameObject5.SetActive(value: false);
			}
		}
	}

	private static void SetLabel(Text label, string key)
	{
		if (!(label != null))
		{
			return;
		}
		string text = LanguageManager.GetText(key);
		string text2 = label.text;
		if (text2 != text)
		{
			label.text = text;
		}
		Font currentFont = LanguageManager.GetCurrentFont();
		if (currentFont != null)
		{
			Font font = label.font;
			if (font != currentFont)
			{
				label.font = currentFont;
			}
		}
	}

	private void OnWakeButton()
	{
		if (!isTalking && RageReaction.Instance != null)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			if (!(100f > massageState.relaxation))
			{
				_003CWakeRoutine_003Ed__49 obj = new _003CWakeRoutine_003Ed__49(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				Coroutine coroutine = StartCoroutine(obj);
			}
		}
	}

	[IteratorStateMachine(typeof(_003CWakeRoutine_003Ed__49))]
	private IEnumerator WakeRoutine()
	{
		_003CWakeRoutine_003Ed__49 obj = new _003CWakeRoutine_003Ed__49(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CStartleOnCue_003Ed__50))]
	private static IEnumerator StartleOnCue(RageReaction rage, FaceZoom zoom)
	{
		_003CStartleOnCue_003Ed__50 obj = new _003CStartleOnCue_003Ed__50(0);
		obj._003C_003E1__state = 0;
		obj.rage = rage;
		obj.zoom = zoom;
		return obj;
	}

	private void WakeUp()
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		float relaxation = massageState.relaxation;
		if (massageState.relaxation > wakeDozeRelaxation)
		{
			relaxation = wakeDozeRelaxation;
		}
		massageState.relaxation = relaxation;
		if ((object)MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll(immediate: false, wakeGaugeDuration);
		}
		if ((object)SleepCutController.Instance != null)
		{
			SleepCutController.Instance.Refresh(restoreTargets: false);
		}
		if ((object)bodyPoseController != null)
		{
			bodyPoseController.RefreshComfortIdle();
		}
	}

	private void OnClothesButton(bool top)
	{
		//IL_01db: Expected I, but got Obj
		//IL_01c8: Expected I, but got Obj
		bool isActive = M1Massage.IsActive;
		if (isTalking)
		{
			return;
		}
		_003CM1UndressRoutine_003Ed__54 routine;
		if (!isActive)
		{
			if (!(RageReaction.Instance != null))
			{
				return;
			}
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			if (!(massageState.relaxation < 100f))
			{
				return;
			}
			if ((!top) ? BottomOn : TopOn)
			{
				nint num = (nint)typeof(_003CUndressRoutine_003Ed__53);
			}
			else
			{
				nint num = (nint)typeof(_003CWearRoutine_003Ed__60);
			}
			_003CM1UndressRoutine_003Ed__54 obj = null;
			((IDisposable)obj).Dispose();
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.top = top;
			routine = obj;
		}
		else
		{
			if (!M1Massage.CanUndress || !((!top) ? BottomOn : TopOn))
			{
				return;
			}
			_003CM1UndressRoutine_003Ed__54 obj2 = new _003CM1UndressRoutine_003Ed__54(0);
			obj2._003C_003E1__state = 0;
			obj2._003C_003E4__this = this;
			obj2.top = top;
			routine = obj2;
		}
		Coroutine coroutine = StartCoroutine(routine);
	}

	[IteratorStateMachine(typeof(_003CUndressRoutine_003Ed__53))]
	private IEnumerator UndressRoutine(bool top)
	{
		_003CUndressRoutine_003Ed__53 obj = new _003CUndressRoutine_003Ed__53(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.top = top;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CM1UndressRoutine_003Ed__54))]
	private IEnumerator M1UndressRoutine(bool top)
	{
		_003CM1UndressRoutine_003Ed__54 obj = new _003CM1UndressRoutine_003Ed__54(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.top = top;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CEarlyRoutine_003Ed__55))]
	private IEnumerator EarlyRoutine(RageReaction rage, bool top, string item)
	{
		_003CEarlyRoutine_003Ed__55 obj = new _003CEarlyRoutine_003Ed__55(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.rage = rage;
		obj.top = top;
		obj.item = item;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CSayParts_003Ed__56))]
	private static IEnumerator SayParts(RageReaction rage, bool arin, string key, int from = 1)
	{
		_003CSayParts_003Ed__56 obj = new _003CSayParts_003Ed__56(0);
		obj._003C_003E1__state = 0;
		obj.rage = rage;
		obj.arin = arin;
		obj.key = key;
		obj.from = from;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CMidRoutine_003Ed__57))]
	private IEnumerator MidRoutine(RageReaction rage, string item)
	{
		_003CMidRoutine_003Ed__57 obj = new _003CMidRoutine_003Ed__57(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.rage = rage;
		obj.item = item;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CSRouteRoutine_003Ed__58))]
	private IEnumerator SRouteRoutine(RageReaction rage, bool top, string item)
	{
		_003CSRouteRoutine_003Ed__58 obj = new _003CSRouteRoutine_003Ed__58(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.rage = rage;
		obj.top = top;
		obj.item = item;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CLateRoutine_003Ed__59))]
	private IEnumerator LateRoutine(RageReaction rage, string item)
	{
		_003CLateRoutine_003Ed__59 obj = new _003CLateRoutine_003Ed__59(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.rage = rage;
		obj.item = item;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CWearRoutine_003Ed__60))]
	private IEnumerator WearRoutine(bool top)
	{
		_003CWearRoutine_003Ed__60 obj = new _003CWearRoutine_003Ed__60(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.top = top;
		return obj;
	}

	private Stage GetStage()
	{
		//IL_00b3: Expected I4, but got Obj
		DataManager instance = DataManager.instance;
		if ((object)DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				if (nowPlayer.smChoice == 0)
				{
					return Stage.Early;
				}
				float num = ((nowPlayer.smChoice != 1) ? nowPlayer.m : nowPlayer.s);
				bool flag = num < lateRouteValue;
				bool flag2 = !flag;
				return (Stage)((flag2 ? 1 : 0) + 1);
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (Stage)ex;
	}

	[IteratorStateMachine(typeof(_003CSay_003Ed__64))]
	private static IEnumerator Say(RageReaction rage, bool arin, string key)
	{
		_003CSay_003Ed__64 obj = new _003CSay_003Ed__64(0);
		obj._003C_003E1__state = 0;
		obj.rage = rage;
		obj.arin = arin;
		obj.key = key;
		return obj;
	}

	private void ShowTip(string key = "undress_tip_early")
	{
		TipToast tipToast;
		if (this.tipToast != null)
		{
			tipToast = this.tipToast;
		}
		else
		{
			TipToast instance = TipToast.Instance;
			tipToast = instance;
		}
		if (tipToast != null)
		{
			tipToast.Show(key);
		}
	}

	private void SetClothes(bool top, bool on)
	{
		if (!top)
		{
			if (faceController == null)
			{
				MassageStateManager massageStateManager = MassageStateManager.Instance;
				MassageState massageState = massageStateManager.State;
				massageState.arinPantyOn = on;
			}
			else
			{
				faceController.SetPantyOn(on);
			}
		}
		else if (faceController == null)
		{
			MassageStateManager massageStateManager2 = MassageStateManager.Instance;
			MassageState massageState2 = massageStateManager2.State;
			massageState2.arinBraOn = on;
		}
		else
		{
			faceController.SetBraOn(on);
		}
		if (bodyPoseController != null)
		{
			bodyPoseController.ApplyUnderwear();
			bodyPoseController.ApplyArousalBody();
		}
	}

	private void ApplyUndressStats()
	{
		//IL_0082: Expected F4, but got I4
		//IL_00ff: Expected F4, but got I4
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		float num = massageState.relaxation - relaxationLoss;
		if (!(0f > num))
		{
			if (num > 200f)
			{
				num = 200f;
			}
		}
		else
		{
			num = 0f;
		}
		massageState.relaxation = num;
		float num2 = FertilityCycle.ScaleArousal(arousalGain);
		float num3 = num2 + massageState.arousal;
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
		massageState.arousal = num3;
		if ((object)MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll();
		}
		if (bodyPoseController != null)
		{
			bodyPoseController.ApplyArousalBody();
			bodyPoseController.RefreshComfortIdle();
		}
	}

	[IteratorStateMachine(typeof(_003CSlideSwap_003Ed__68))]
	private IEnumerator SlideSwap(Action swap)
	{
		_003CSlideSwap_003Ed__68 obj = new _003CSlideSwap_003Ed__68(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.swap = swap;
		return obj;
	}

	private static void Place(RectTransform rect, Vector2 home, Vector2 offset, float amount)
	{
		if (rect != null)
		{
			Vector2 anchoredPosition = default;
			rect.anchoredPosition = anchoredPosition;
		}
	}

	private static float Progress(float t, float delay, float duration)
	{
		//IL_006b: Expected F4, but got I4
		float num = t - delay;
		float num2 = num / duration;
		if (!(0f > num2))
		{
			if (num2 > 1f)
			{
				return 1f;
			}
		}
		else
		{
			num2 = 0f;
		}
		return num2;
	}

	private static float EaseIn(float p)
	{
		return p * p;
	}

	private static float EaseOut(float p)
	{
		float num = 1f - p;
		float num2 = 1f - p;
		float num3 = num * num;
		float num4 = num3 * num2;
		return 1f - num4;
	}

	public OptionButtons()
	{
		//IL_00af: Expected VT, but got I8
		_ = 0;
		wakeGaugeDuration = 1f;
		buttonFadeDuration = 0.25f;
		requestCostSeconds = 20f;
		earlyMaxChance = 50f;
		midRageBelow = 40f;
		midAcceptFrom = 70f;
		lateRouteValue = 100f;
		lateHighArousal = 50f;
		sRouteBraS = 40f;
		sRoutePantyS = 60f;
		relaxationLoss = 10f;
		refusalRelaxationLoss = 5f;
		arousalGain = 15f;
		faceOutOffset = (Vector2)3291414528L;
		_ = 3298983936L;
		slideOutDuration = 0.35f;
		slideInDuration = 0.5f;
		slideStagger = 0.12f;
		slideHoldDuration = 0.25f;
	}
}
