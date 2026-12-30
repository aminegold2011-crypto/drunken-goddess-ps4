using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Spine;
using Spine.Unity;
using UnityEngine;
using WRMY.Lobby;
using Debug = UnityEngine.Debug;
using Animation = Spine.Animation;
using AnimationState = Spine.AnimationState;

public class M1Massage : MonoBehaviour
{
	private struct M1Action
	{
		public string key;

		public float limit;

		public float orgasm;

		public float minOrgasm;

		public float maxOrgasm;

		public int exp;
	}

	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static Func<bool> _003C_003E9__43_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal bool _003CClimaxRoutine_003Eb__43_0()
		{
			return true;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass38_0
	{
		public M1Action action;

		public M1Massage _003C_003E4__this;

		internal void _003CRefresh_003Eb__0()
		{
			M1Massage m1Massage = _003C_003E4__this;
			if (m1Massage.active && !m1Massage.playing)
			{
				MonoBehaviour runner = m1Massage.Runner;
				_003CPlayRoutine_003Ed__40 routine = new _003CPlayRoutine_003Ed__40(0)
				{
					_003C_003E1__state = 0,
					_003C_003E4__this = m1Massage,
					action = action
				};
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<>c__DisplayClass38_0)+20]");
				_ = 0;
				Coroutine routine2 = runner.StartCoroutine(routine);
				m1Massage.routine = routine2;
			}
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass52_0
	{
		public int pose;

		internal bool _003CFindTolerance_003Eb__0(ArinTolerance t)
		{
			//IL_0053: Expected I4, but got Obj
			//IL_0031: Expected Obj, but got I4
			if (t != null)
			{
				object obj = t.pose - pose;
				return obj == null;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	[CompilerGenerated]
	private sealed class _003CClimaxRoutine_003Ed__43 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public M1Massage _003C_003E4__this;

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
		public _003CClimaxRoutine_003Ed__43(int _003C_003E1__state)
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
			//IL_0084: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_0070: Expected I4, but got I8
			//IL_01aa: Expected I4, but got Obj
			//IL_005b: Expected I4, but got I8
			bool flag = _003C_003E1__state == 0;
			bool result;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					bool flag2 = (nint)obj != 1;
					result = false;
					if (!flag2)
					{
						_003C_003E1__state = -1;
						return false;
					}
					goto IL_01c9;
				}
				_003C_003E1__state = -1;
			}
			else
			{
				_003C_003E1__state = -1;
				Debug.Log("[M1] End: Arin climaxed (M2 not made yet)");
				TipToast instance = TipToast.Instance;
				if ((object)instance != null)
				{
					string text = LanguageManager.GetText("m1_climax_wip");
					Func<bool> ready = _003C_003Ec._003C_003E9__43_0;
					if (_003C_003Ec._003C_003E9__43_0 == null)
					{
						ready = (_003C_003Ec._003C_003E9__43_0 = () => true);
					}
					instance.ShowTextWhen(text, ready);
				}
				if (SMMassage.Instance != null)
				{
					if ((object)SMMassage.Instance != null)
					{
						IEnumerator enumerator = SMMassage.Instance.SayOnCut("m1_climax_arin_1");
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 1;
						return true;
					}
					goto IL_019c;
				}
			}
			if ((object)_003C_003E4__this == null)
			{
				goto IL_019c;
			}
			IEnumerator enumerator2 = _003C_003E4__this.End();
			_003C_003E2__current = enumerator2;
			_003C_003E1__state = 2;
			result = true;
			goto IL_01c9;
			IL_01c9:
			return result;
			IL_019c:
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
	private sealed class _003CEnd_003Ed__44 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public M1Massage _003C_003E4__this;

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
		public _003CEnd_003Ed__44(int _003C_003E1__state)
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
			//IL_0074: Expected I4, but got I8
			//IL_00f7: Expected I4, but got Obj
			M1Massage m1Massage = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				WaitForSeconds waitForSeconds = new WaitForSeconds(0.4f);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				m1Massage.routine = null;
				Action exit = m1Massage.exit;
				m1Massage.playing = false;
				if (m1Massage.exit != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v77.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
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
	private sealed class _003CLimitRoutine_003Ed__42 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public M1Massage _003C_003E4__this;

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
		public _003CLimitRoutine_003Ed__42(int _003C_003E1__state)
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
			//IL_0084: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_0070: Expected I4, but got I8
			//IL_0179: Expected I4, but got Obj
			//IL_005b: Expected I4, but got I8
			bool flag = _003C_003E1__state == 0;
			bool result;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					bool flag2 = (nint)obj != 1;
					result = false;
					if (!flag2)
					{
						_003C_003E1__state = -1;
						return false;
					}
					goto IL_0161;
				}
				_003C_003E1__state = -1;
			}
			else
			{
				_003C_003E1__state = -1;
				Debug.Log("[M1] End: limit reached");
				if (!(SMMassage.Instance == null))
				{
					int num = UnityEngine.Random.Range(1, 3);
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					string key = $"m1_limit_{arg}";
					IEnumerator enumerator = SMMassage.Instance.SayOnCut(key);
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 1;
					return true;
				}
			}
			if ((object)_003C_003E4__this != null)
			{
				IEnumerator enumerator2 = _003C_003E4__this.End();
				_003C_003E2__current = enumerator2;
				_003C_003E1__state = 2;
				result = true;
				goto IL_0161;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0161:
			return result;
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
	private sealed class _003CPlayRoutine_003Ed__40 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public M1Massage _003C_003E4__this;

		public M1Action action;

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
		public _003CPlayRoutine_003Ed__40(int _003C_003E1__state)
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
			//IL_0249: Expected I4, but got I8
			//IL_028c: Expected Obj, but got VT
			//IL_0080: Expected I4, but got I8
			//IL_002f: Expected Obj, but got I
			//IL_02a2: Expected Obj, but got VT
			//IL_006c: Expected I4, but got I8
			//IL_0dad: Expected I, but got Obj
			//IL_0e6e: Expected Obj, but got I4
			//IL_0eb5: Expected F4, but got I4
			//IL_124a: Expected I, but got Obj
			//IL_03c8: Expected F4, but got I4
			//IL_0326: Expected I, but got Obj
			//IL_0330: Expected I, but got Obj
			//IL_1261: Expected I, but got Obj
			//IL_0154: Expected I, but got Obj
			//IL_015e: Expected I, but got Obj
			//IL_0379: Expected I, but got Obj
			//IL_03dd: Expected Obj, but got I
			//IL_017d: Invalid comparison between I and F4
			//IL_039e: Expected I, but got Obj
			//IL_03ba: Expected I, but got Obj
			//IL_0488: Expected F4, but got I4
			//IL_0f84: Expected F4, but got I4
			//IL_12ab: Expected I, but got Obj
			//IL_04e7: Expected I, but got Obj
			//IL_0503: Expected I, but got Obj
			//IL_1002: Expected Obj, but got I
			//IL_1037: Expected Obj, but got I
			//IL_103f: Expected I, but got Obj
			//IL_052a: Expected Obj, but got I
			//IL_12c7: Expected I, but got Obj
			//IL_0605: Expected F4, but got I
			//IL_061a: Invalid comparison between I and F4
			//IL_0650: Expected F4, but got I
			//IL_0673: Expected I, but got Obj
			//IL_067d: Expected I, but got Obj
			//IL_1093: Expected I4, but got Obj
			//IL_069f: Expected I, but got Obj
			//IL_06a9: Expected I, but got Obj
			//IL_07df: Expected Obj, but got I
			//IL_07ea: Invalid comparison between VT and I4
			//IL_06de: Invalid comparison between I and F4
			//IL_085b: Expected Obj, but got VT
			//IL_078e: Expected I, but got Obj
			//IL_0806: Expected I, but got Obj
			//IL_0816: Expected Obj, but got I
			//IL_08f0: Expected F4, but got I
			//IL_088f: Expected I, but got Obj
			//IL_089f: Expected Obj, but got I
			//IL_0924: Expected I, but got Obj
			//IL_0934: Expected Obj, but got I
			//IL_09a9: Expected I, but got Obj
			//IL_09b9: Expected Obj, but got I
			//IL_0a70: Expected I, but got Obj
			//IL_0a80: Expected Obj, but got I
			//IL_0b36: Expected I, but got Obj
			//IL_0b46: Expected Obj, but got I
			//IL_0bc0: Expected I, but got Obj
			//IL_0bd0: Expected Obj, but got I
			//IL_0c86: Expected I, but got Obj
			//IL_0c96: Expected Obj, but got I
			nint num = _003C_003E1__state;
			M1Massage m1Massage = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			float num9;
			MassageStateManager massageStateManager2;
			if (!flag)
			{
				num--;
				if (!flag)
				{
					object obj = num - 1;
					if (flag || (nint)obj == 1)
					{
						_003C_003E1__state = -1;
					}
					return false;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					M1Massage m1Massage2 = _003C_003E4__this;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+40]");
					m1Massage2.AddToleranceExp(0);
					nint num2 = (nint)typeof(MassageStateManager);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v598 @ rax_v136 (Il2CppClass<MassageStateManager>)+B8]");
					num = 0;
					MassageStateManager massageStateManager = MassageStateManager.Instance;
					bool flag2 = (object)MassageStateManager.Instance == null;
					massageStateManager2 = null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+40]");
					nint num3 = 0;
					if (!flag2)
					{
						MassageState massageState = massageStateManager.State;
						bool flag3 = massageStateManager.State == null;
						massageStateManager2 = null;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+40]");
						num3 = 0;
						if (!flag3)
						{
							float limit = massageState.limit;
							if (!(massageState.limit < 100f))
							{
								_003C_003E2__current = new _003CLimitRoutine_003Ed__42(0)
								{
									_003C_003E1__state = 0,
									_003C_003E4__this = _003C_003E4__this
								};
								_003C_003E1__state = 2;
								return true;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
							object obj2 = default;
							bool flag4 = obj2 == null;
							massageStateManager2 = null;
							num3 = unchecked((nint)null);
							num = (nint)_003C_003E4__this;
							if (!flag4)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v136 @ rax_v146+28]");
								if (0f < 100f)
								{
									int turn = m1Massage.turn + 1;
									m1Massage.turn = turn;
									m1Massage.playing = false;
									m1Massage.routine = null;
									_003C_003E4__this.Refresh();
									return false;
								}
								_003C_003E2__current = new _003CClimaxRoutine_003Ed__43(0)
								{
									_003C_003E1__state = 0,
									_003C_003E4__this = _003C_003E4__this
								};
								_003C_003E1__state = 3;
								return true;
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
					m1Massage.playing = true;
					_003C_003E4__this.Refresh();
					PlayCutAnimation((string)action);
					HStatus.OnActionContact((string)action);
					int num4 = FindTolerance(m1Massage.pose)?.level ?? 1;
					object obj3 = num4 - 1;
					float limit = (float)obj3 * m1Massage.minOrgasmCutPerTolerance;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+38]");
					float num5 = 0f - limit;
					bool flag5 = !(0f < num5);
					float num6 = 0f;
					if (!flag5)
					{
						num6 = num5;
					}
					bool flag6 = !(num6 > 0f);
					nint num3 = unchecked((nint)null);
					if (!flag6)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
						object obj4 = default;
						bool flag7 = obj4 == null;
						massageStateManager2 = null;
						num3 = unchecked((nint)null);
						num = (nint)_003C_003E4__this;
						if (flag7)
						{
							goto IL_0d52;
						}
						float num7 = num6;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rax_v130+28]");
						float num8 = num7 - 0f;
						num9 = num8 / num6;
						bool flag8 = 0f > num9;
						num3 = unchecked((nint)null);
						if (!flag8)
						{
							bool flag9 = !(num9 > 1f);
							num3 = unchecked((nint)null);
							if (!flag9)
							{
								num9 = 1f;
								num3 = unchecked((nint)null);
							}
							goto IL_1258;
						}
					}
					num9 = 0f;
					goto IL_1258;
				}
			}
			goto IL_0d52;
			IL_1258:
			num = (nint)DataManager.instance;
			bool flag10 = (object)DataManager.instance == null;
			massageStateManager2 = null;
			if (!flag10)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v158 @ rcx_v35 (Il2CppStaticFields<MassageStateManager>)+28]");
				object obj5 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v158 @ rcx_v35 (Il2CppStaticFields<MassageStateManager>)+28]");
				bool flag11 = (nint)0 == 0;
				massageStateManager2 = null;
				if (!flag11)
				{
					bool flag12 = !(1f < m1Massage.mHalfLimit);
					float num10 = 1f;
					if (!flag12)
					{
						num10 = m1Massage.mHalfLimit;
					}
					float limit;
					if (1f > m1Massage.mHalfLimit)
					{
						limit = 0f;
					}
					else
					{
						limit = ((num9 > 1f) ? 1f : num9);
					}
					float num11 = m1Massage.notReadyLimitMultiplier - 1f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v139 @ rax_v47+6C]");
					float num12 = 0f / num10;
					float num13 = num11 * limit;
					float num14 = num12 + 1f;
					float num15 = num13 + 1f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+30]");
					float num16 = 0f / num14;
					float num17 = num16 * num15;
					bool flag13 = 0f > num9;
					float num18 = 0f;
					if (!flag13)
					{
						num18 = ((num9 > 1f) ? 1f : num9);
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EDB]");
					num = 0;
					float num19 = m1Massage.notReadyOrgasmMultiplier - 1f;
					float num20 = num19 * num18;
					float num21 = num20 + 1f;
					float num22 = num21;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+34]");
					float num23 = num22 * 0f;
					massageStateManager2 = MassageStateManager.Instance;
					bool flag14 = (object)MassageStateManager.Instance == null;
					nint num3 = (nint)typeof(MassageStateManager);
					if (!flag14)
					{
						bool flag15 = massageStateManager2.State == null;
						num3 = (nint)typeof(MassageStateManager);
						if (!flag15)
						{
							num3 = (nint)typeof(MassageStateManager);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v30 (Il2CppMethodInfo)+B8]");
							object obj6 = 0;
							massageStateManager2 = (MassageStateManager)obj6;
							if (obj6 != null)
							{
								MassageState massageState2 = massageStateManager2.State;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v30 (Il2CppMethodInfo)+B8]");
								object obj7 = 0;
								num = (nint)obj7;
								if (obj7 != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v158 @ rcx_v35 (Il2CppStaticFields<MassageStateManager>)+20]");
									object obj8 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v158 @ rcx_v35 (Il2CppStaticFields<MassageStateManager>)+20]");
									if ((nint)0 != 0 && massageStateManager2.State != null)
									{
										float num24 = num17;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rax_v55+2C]");
										num10 = num24 + 0f;
										bool flag16 = !(100f > num10);
										limit = 100f;
										if (!flag16)
										{
											limit = num10;
										}
										massageState2.limit = limit;
										nint num25 = (nint)typeof(MassageStateManager);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1455 @ rax_v57 (Il2CppClass<MassageStateManager>)+B8]");
										nint num26 = 0;
										MassageStateManager massageStateManager3 = MassageStateManager.Instance;
										bool flag17 = (object)MassageStateManager.Instance == null;
										num = num26;
										if (!flag17)
										{
											MassageState massageState3 = massageStateManager3.State;
											bool flag18 = massageStateManager3.State == null;
											num = num26;
											if (!flag18)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+3C]");
												limit = 0f;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+3C]");
												if (!(0f > massageState3.orgasm))
												{
													goto IL_1306;
												}
												MassageState state = _003C_003E4__this.State;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+3C]");
												float orgasm = 0f;
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
												object obj9 = default;
												bool flag19 = obj9 == null;
												num3 = unchecked((nint)null);
												num = (nint)_003C_003E4__this;
												if (!flag19)
												{
													bool flag20 = state == null;
													num3 = unchecked((nint)null);
													num = (nint)_003C_003E4__this;
													if (!flag20)
													{
														float num27 = num23;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v145 @ rax_v122+28]");
														float num28 = num27 + 0f;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+3C]");
														if (0f > num28)
														{
															orgasm = num28;
														}
														state.orgasm = orgasm;
														goto IL_1306;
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
			goto IL_0d52;
			IL_1306:
			if ((object)MassageGaugeUI.Instance != null)
			{
				float num15 = m1Massage.actionSeconds * 0.8f;
				MassageGaugeUI.Instance.RefreshAll(immediate: false, num15);
			}
			object[] array = new object[5];
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			if (array != null)
			{
				IntPtr intPtr = default;
				if (intPtr != (IntPtr)0)
				{
					nint num29 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1785 @ rdx_v82 (Il2CppClass<System.Object[]>)+40]");
					nint num3 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj10 = default;
					bool flag21 = obj10 == null;
					num = intPtr;
					if (flag21)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						M1Action m1Action = default;
						throw m1Action;
					}
				}
				array[0] = (nint)intPtr;
				if (action != (M1Action)(object)0)
				{
					nint num30 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1810 @ rdx_v80 (Il2CppClass<System.Object[]>)+40]");
					object obj11 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj12 = default;
					bool flag22 = obj12 == null;
					M1Action m1Action2 = action;
					if (flag22)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj13 = default;
						throw obj13;
					}
				}
				array[1] = action;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object obj14 = default;
				if (obj14 != null)
				{
					nint num31 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1839 @ rdx_v78 (Il2CppClass<System.Object[]>)+40]");
					object obj15 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj16 = default;
					bool flag23 = obj16 == null;
					object obj17 = obj14;
					if (flag23)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj18 = default;
						throw obj18;
					}
				}
				array[2] = obj14;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<PlayRoutine>d__40)+3C]");
				float limit = 0f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object obj19 = default;
				if (obj19 != null)
				{
					nint num32 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1867 @ rdx_v76 (Il2CppClass<System.Object[]>)+40]");
					object obj20 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj21 = default;
					bool flag24 = obj21 == null;
					object obj22 = obj19;
					if (flag24)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj23 = default;
						throw obj23;
					}
				}
				array[3] = obj19;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object obj24 = default;
				if (obj24 != null)
				{
					nint num33 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1895 @ rdx_v74 (Il2CppClass<System.Object[]>)+40]");
					object obj25 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj26 = default;
					bool flag25 = obj26 == null;
					object obj27 = obj24;
					if (flag25)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj28 = default;
						throw obj28;
					}
				}
				array[4] = obj24;
				string text = string.Format("[M1] Turn {0}: {1} (min {2:0.#} / max {3:0.#}, not ready {4:0.##}) ", array);
				object[] array2 = new object[4];
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				if (array2 != null)
				{
					object obj29 = default;
					if (obj29 != null)
					{
						nint num34 = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1926 @ rdx_v72 (Il2CppClass<System.Object[]>)+40]");
						object obj30 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj31 = default;
						bool flag26 = obj31 == null;
						massageStateManager2 = null;
						object obj32 = obj29;
						if (flag26)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							object obj33 = default;
							throw obj33;
						}
					}
					array2[0] = obj29;
					MassageStateManager massageStateManager4 = MassageStateManager.Instance;
					if ((object)MassageStateManager.Instance != null)
					{
						MassageState massageState4 = massageStateManager4.State;
						if (massageStateManager4.State != null)
						{
							limit = massageState4.limit;
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object obj34 = default;
							if (obj34 != null)
							{
								nint num35 = (nint)array2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1969 @ rdx_v70 (Il2CppClass<System.Object[]>)+40]");
								object obj35 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj36 = default;
								bool flag27 = obj36 == null;
								massageStateManager2 = null;
								object obj37 = obj34;
								if (flag27)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj38 = default;
									throw obj38;
								}
							}
							array2[1] = obj34;
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object obj39 = default;
							if (obj39 != null)
							{
								nint num36 = (nint)array2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1997 @ rdx_v68 (Il2CppClass<System.Object[]>)+40]");
								object obj40 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj41 = default;
								bool flag28 = obj41 == null;
								massageStateManager2 = null;
								object obj42 = obj39;
								if (flag28)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj43 = default;
									throw obj43;
								}
							}
							array2[2] = obj39;
							MassageStateManager massageStateManager5 = MassageStateManager.Instance;
							if ((object)MassageStateManager.Instance != null)
							{
								MassageState massageState5 = massageStateManager5.State;
								if (massageStateManager5.State != null)
								{
									limit = massageState5.orgasm;
									Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
									object obj44 = default;
									if (obj44 != null)
									{
										nint num37 = (nint)array2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2040 @ rdx_v66 (Il2CppClass<System.Object[]>)+40]");
										object obj45 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										object obj46 = default;
										bool flag29 = obj46 == null;
										massageStateManager2 = null;
										object obj47 = obj44;
										if (flag29)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											object obj48 = default;
											throw obj48;
										}
									}
									array2[3] = obj44;
									string text2 = string.Format("limit +{0:0.#} -> {1:0.#}, orgasm {2:0.#} -> {3:0.#}", array2);
									string message = text + text2;
									Debug.Log(message);
									WaitForSeconds waitForSeconds = new WaitForSeconds(m1Massage.actionSeconds);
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
			IL_0d52:
			throw new NullReferenceException();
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
	private sealed class _003CUndress_003Ed__45 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public M1Massage _003C_003E4__this;

		public bool top;

		public float neededM;

		public Action<bool> done;

		private bool _003Csuccess_003E5__2;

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
		public _003CUndress_003Ed__45(int _003C_003E1__state)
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
			//IL_024d: Expected I4, but got I8
			//IL_02e1: Expected I4, but got Obj
			M1Massage m1Massage = _003C_003E4__this;
			string key;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				m1Massage.playing = true;
				m1Massage.Refresh();
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				bool flag = !top;
				_003Csuccess_003E5__2 = false;
				if (!(neededM > nowPlayer.m))
				{
					if (!(50f < nowPlayer.m))
					{
						MassageStateManager massageStateManager = MassageStateManager.Instance;
						MassageState massageState = massageStateManager.State;
						if (!(50f < massageState.orgasm))
						{
							bool[] undressPushed = m1Massage.undressPushed;
							if ((flag ? 1 : 0) < undressPushed.Length)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v407 @ ZF_v15 (System.Boolean)+20+v114 @ rcx_v28 (System.Boolean[])]");
								if ((nint)0 != 0)
								{
									goto IL_0171;
								}
								if ((flag ? 1 : 0) < undressPushed.Length)
								{
									_ = 1;
									key = "m1_undress_refuse_1";
									goto IL_01b5;
								}
							}
							IndexOutOfRangeException ex = new IndexOutOfRangeException();
							return (byte)(int)ex != 0;
						}
					}
					goto IL_0171;
				}
				key = "m1_undress_never_1";
				goto IL_01b5;
			}
			if (_003C_003E1__state != 1)
			{
				goto IL_027d;
			}
			_003C_003E1__state = -1;
			goto IL_02f6;
			IL_0171:
			bool flag2 = !top;
			key = "m1_undress_panty_1";
			if (!flag2)
			{
				key = "m1_undress_bra_1";
			}
			_003Csuccess_003E5__2 = true;
			goto IL_01b5;
			IL_027d:
			return false;
			IL_02f6:
			Action<bool> action = done;
			if (done != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v280 @ rcx_v4 (System.Action`1<System.Boolean>)+18] (should have been resolved before IL gen)");
			}
			m1Massage.playing = false;
			m1Massage.Refresh();
			goto IL_027d;
			IL_01b5:
			if (SMMassage.Instance != null)
			{
				IEnumerator enumerator = SMMassage.Instance.SayOnCut(key);
				_003C_003E2__current = enumerator;
				_003C_003E1__state = 1;
				return true;
			}
			goto IL_02f6;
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

	[Header("Demo")]
	[Tooltip("Play M1 in the demo build too. Off = the SM list stays locked in the demo")]
	[SerializeField]
	private bool playableInDemo;

	[Header("Limit")]
	[Tooltip("Limit gain is divided by (1 + M / this). M 50 -> half")]
	[SerializeField]
	private float mHalfLimit = 50f;

	[Header("Not Ready (orgasm below the action's minimum)")]
	[Tooltip("Limit gain multiplier when orgasm is 0 (fully not ready). Scales down to x1 at the minimum")]
	[SerializeField]
	private float notReadyLimitMultiplier = 2f;

	[Tooltip("Orgasm gain multiplier when orgasm is 0 (fully not ready). Scales up to x1 at the minimum")]
	[Range(0f, 1f)]
	[SerializeField]
	private float notReadyOrgasmMultiplier = 0.2f;

	[Header("Tolerance")]
	[Tooltip("Exp needed from level 1 to 2. Each next level needs this much more")]
	[SerializeField]
	private int toleranceExpStep = 20;

	[Tooltip("Action minimum orgasm lowered per tolerance level above 1")]
	[SerializeField]
	private float minOrgasmCutPerTolerance = 5f;

	[Header("Playback")]
	[SerializeField]
	private float actionSeconds = 1.6f;

	private readonly List<M1Action> actions;

	private bool active;

	private bool playing;

	private int turn;

	private int pose;

	private float savedLimit;

	private readonly bool[] undressPushed;

	private string exitKey;

	private Color titleColor;

	private Action exit;

	private Coroutine routine;

	public static M1Massage Instance { get; private set; }

	public static bool CanUndress
	{
		get
		{
			//IL_0086: Expected I4, but got Obj
			if (Instance != null)
			{
				M1Massage m1Massage = Instance;
				if ((object)Instance != null)
				{
					if (!m1Massage.active)
					{
						goto IL_0072;
					}
					M1Massage m1Massage2 = Instance;
					if ((object)Instance != null)
					{
						return !m1Massage2.playing;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			goto IL_0072;
			IL_0072:
			return false;
		}
	}

	public static bool IsActive
	{
		get
		{
			//IL_0044: Expected I4, but got Obj
			bool flag = Instance != null;
			if (!flag)
			{
				return flag;
			}
			M1Massage m1Massage = Instance;
			if ((object)Instance != null)
			{
				return m1Massage.active;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public bool Playable
	{
		get
		{
			bool isDemo = DataManager.IsDemo;
			bool flag = !isDemo;
			bool result = true;
			if (!flag)
			{
				result = playableInDemo;
			}
			return result;
		}
	}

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

	private MonoBehaviour Runner
	{
		get
		{
			if (!(SMMassage.Instance != null))
			{
				return this;
			}
			return SMMassage.Instance;
		}
	}

	private unsafe void Awake()
	{
		Instance = this;
		LoadTable();
		Action action = OnLanguageChanged;
		action._002Ector(this, (nint)__ldftn(M1Massage.OnLanguageChanged));
		LanguageManager.OnLanguageChanged += action;
	}

	private void OnDestroy()
	{
		Action value = OnLanguageChanged;
		LanguageManager.OnLanguageChanged -= value;
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void OnLanguageChanged()
	{
		if (active)
		{
			Refresh();
		}
	}

	public void Begin(int poseNumber, string exitEntryKey, Color listTitleColor, Action onExit)
	{
		//IL_0164: Expected VT, but got F4
		//IL_00c2: Expected VT, but got I4
		pose = poseNumber;
		exitKey = exitEntryKey;
		Action action = default;
		exit = action;
		Color color = default;
		titleColor = (Color)color.r;
		bool[] array = undressPushed;
		active = true;
		turn = 1;
		array[1] = false;
		array[0] = false;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		savedLimit = massageState.limit;
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2.State;
		massageState2.limit = 0f;
		MassageStateManager massageStateManager3 = MassageStateManager.Instance;
		MassageState massageState3 = massageStateManager3.State;
		massageState3.orgasm = 0f;
		if ((object)MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll(immediate: true);
			color = (Color)0;
		}
		RefreshTolerance();
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		ArinTolerance arinTolerance = FindTolerance(pose);
		if (arinTolerance == null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			int num = MaxToleranceLevel();
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		}
		object arg = default;
		object arg2 = default;
		object arg3 = default;
		string message = $"[M1] Start: pose {arg}, tolerance Lv{arg2} (max Lv{arg3})";
		Debug.Log(message);
		Refresh();
	}

	public void Stop()
	{
		if (active)
		{
			if (routine != null)
			{
				MonoBehaviour runner = Runner;
				runner.StopCoroutine(routine);
			}
			routine = null;
			active = false;
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			massageState.limit = savedLimit;
		}
	}

	private unsafe void Refresh()
	{
		//IL_023b: Expected VT, but got Ref
		//IL_0249: Expected VT, but got Ref
		//IL_0269: Expected VT, but got Ref
		//IL_00ed: Invalid comparison between F4 and I
		//IL_01ff: Expected Obj, but got Ref
		//IL_021a: Expected VT, but got Ref
		//IL_02e2: Expected Obj, but got I4
		//IL_0180: Expected F4, but got I4
		if (!(ActionListPanel.Instance != null))
		{
			return;
		}
		List<ActionListPanel.CustomEntry> list = new List<ActionListPanel.CustomEntry>();
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18102C920");
		List<M1Action>.Enumerator enumerator = default;
		M1Action action = default;
		object obj3 = default;
		List<M1Action>.Enumerator enumerator2 = default;
		object obj4 = default;
		Color color2 = default;
		Color? color3 = default;
		Action onReset = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				_003C_003Ec__DisplayClass38_0 CS_0024_003C_003E8__locals5 = new _003C_003Ec__DisplayClass38_0();
				if (CS_0024_003C_003E8__locals5 != null)
				{
					CS_0024_003C_003E8__locals5._003C_003E4__this = this;
					CS_0024_003C_003E8__locals5.action = action;
					MassageStateManager massageStateManager = MassageStateManager.Instance;
					if ((object)MassageStateManager.Instance != null)
					{
						MassageState massageState = massageStateManager.State;
						if (massageStateManager.State != null)
						{
							float orgasm = massageState.orgasm;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v617 @ rax_v36 (M1Massage+<>c__DisplayClass38_0)+24]");
							if (orgasm < 0f)
							{
								MassageState state = State;
								if (state == null)
								{
									throw new NullReferenceException();
								}
								int num = FindTolerance(pose)?.level ?? 1;
								object obj = num - 1;
								float num2 = (float)obj * minOrgasmCutPerTolerance;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v617 @ rax_v36 (M1Massage+<>c__DisplayClass38_0)+20]");
								float num3 = 0f - num2;
								if (0f > num3)
								{
									num3 = 0f;
								}
								if (num3 > state.orgasm)
								{
									string text = LanguageManager.GetText("m1_tag_early");
									string text2 = " <color=#E06A6A><size=18>" + text + "</size></color>";
								}
							}
							else
							{
								string text3 = LanguageManager.GetText("m1_tag_maxed");
								string text4 = " <color=#9A9A9A><size=18>" + text3 + "</size></color>";
							}
							Action action2 = () =>
							{
								M1Massage m1Massage = CS_0024_003C_003E8__locals5._003C_003E4__this;
								if (m1Massage.active && !m1Massage.playing)
								{
									MonoBehaviour runner = m1Massage.Runner;
									_003CPlayRoutine_003Ed__40 obj5 = new _003CPlayRoutine_003Ed__40(0)
									{
										_003C_003E1__state = 0,
										_003C_003E4__this = m1Massage,
										action = CS_0024_003C_003E8__locals5.action
									};
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (M1Massage+<>c__DisplayClass38_0)+20]");
									_ = 0;
									Coroutine coroutine = runner.StartCoroutine(obj5);
									m1Massage.routine = coroutine;
								}
							};
							bool flag = list == null;
							_003C_003Ec__DisplayClass38_0 obj2 = (_003C_003Ec__DisplayClass38_0)(&obj3);
							if (flag)
							{
								break;
							}
							list.Add((ActionListPanel.CustomEntry)(&enumerator2));
							continue;
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			enumerator.Dispose();
			list.Add((ActionListPanel.CustomEntry)(&obj4));
			Color? color = (Color)(&color2);
			ActionListPanel.Instance.ShowCustomEntries("sm_m_list_title", list, (Color?)(object)(&color3), onReset);
			return;
		}
		throw new NullReferenceException();
	}

	private void Play(M1Action action)
	{
		//IL_0062: Expected VT, but got Obj
		if (active && !playing)
		{
			MonoBehaviour runner = Runner;
			_003CPlayRoutine_003Ed__40 obj = new _003CPlayRoutine_003Ed__40(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.action = (M1Action)action.key;
			_ = action.minOrgasm;
			Coroutine coroutine = runner.StartCoroutine(obj);
			routine = coroutine;
		}
	}

	[IteratorStateMachine(typeof(_003CPlayRoutine_003Ed__40))]
	private IEnumerator PlayRoutine(M1Action action)
	{
		//IL_0017: Expected VT, but got Obj
		_003CPlayRoutine_003Ed__40 obj = new _003CPlayRoutine_003Ed__40(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.action = (M1Action)action.key;
		_ = action.minOrgasm;
		return obj;
	}

	private static void PlayCutAnimation(string key)
	{
		UnityEngine.Object obj;
		if (SMMassage.Instance != null)
		{
			SkeletonGraphic cutSkeleton = SMMassage.Instance.CutSkeleton;
			obj = cutSkeleton;
		}
		else
		{
			obj = null;
		}
		if (!(obj != null))
		{
			return;
		}
		Skeleton skeleton = ((SkeletonGraphic)obj).Skeleton;
		if (skeleton == null)
		{
			return;
		}
		Skeleton skeleton2 = ((SkeletonGraphic)obj).Skeleton;
		Animation animation = skeleton2.data.FindAnimation(key);
		if (animation != null)
		{
			AnimationState animationState = ((SkeletonGraphic)obj).AnimationState;
			TrackEntry trackEntry = animationState.SetAnimation(0, key, loop: false);
			Skeleton skeleton3 = ((SkeletonGraphic)obj).Skeleton;
			Animation animation2 = skeleton3.data.FindAnimation("idle");
			if (animation2 != null)
			{
				AnimationState animationState2 = ((SkeletonGraphic)obj).AnimationState;
				float delay = default;
				TrackEntry trackEntry2 = animationState2.AddAnimation(0, "idle", loop: true, delay);
			}
		}
	}

	[IteratorStateMachine(typeof(_003CLimitRoutine_003Ed__42))]
	private IEnumerator LimitRoutine()
	{
		_003CLimitRoutine_003Ed__42 obj = new _003CLimitRoutine_003Ed__42(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CClimaxRoutine_003Ed__43))]
	private IEnumerator ClimaxRoutine()
	{
		_003CClimaxRoutine_003Ed__43 obj = new _003CClimaxRoutine_003Ed__43(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CEnd_003Ed__44))]
	private IEnumerator End()
	{
		_003CEnd_003Ed__44 obj = new _003CEnd_003Ed__44(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CUndress_003Ed__45))]
	public IEnumerator Undress(bool top, float neededM, Action<bool> done)
	{
		_003CUndress_003Ed__45 obj = new _003CUndress_003Ed__45(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.neededM = neededM;
		obj.top = top;
		obj.done = done;
		return obj;
	}

	private float MinOrgasm(M1Action action)
	{
		//IL_0067: Expected Obj, but got I4
		//IL_00a8: Expected F4, but got I4
		int num = FindTolerance(pose)?.level ?? 1;
		object obj = num - 1;
		float num2 = (float)obj * minOrgasmCutPerTolerance;
		float num3 = action.minOrgasm - num2;
		bool flag = !(0f < num3);
		float result = 0f;
		if (!flag)
		{
			result = num3;
		}
		return result;
	}

	private static int MaxToleranceLevel()
	{
		//IL_00e4: Expected I4, but got Obj
		//IL_00b4: Expected I4, but got F8
		DataManager instance = DataManager.instance;
		if ((object)DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				float num = nowPlayer.m - 20f;
				float num2 = num / 10f;
				double num3 = Math.Floor(num2);
				double num4 = num3 + 1.0;
				if (!(num4 < 1.0))
				{
					bool flag = !(num4 > 7.0);
					int result = (int)num4;
					if (!flag)
					{
						result = 7;
					}
					return result;
				}
				return 1;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
	}

	public static int GetToleranceLevel(int pose)
	{
		return FindTolerance(pose)?.level ?? 1;
	}

	private int ExpToNext(int level)
	{
		return level * toleranceExpStep;
	}

	private void AddToleranceExp(int amount)
	{
		//IL_0154: Expected Obj, but got I4
		//IL_0189: Expected Obj, but got I4
		//IL_01b6: Unknown result type (might be due to invalid IL or missing references)
		//IL_01bb: Expected I4, but got Unknown
		//IL_0290: Expected I, but got VT
		//IL_0295: Expected I, but got Obj
		if (amount <= 0)
		{
			return;
		}
		ArinTolerance arinTolerance = FindTolerance(pose);
		bool flag = arinTolerance != null;
		IntPtr intPtr = default;
		nint num = intPtr;
		ArinTolerance arinTolerance2 = arinTolerance;
		if (!flag)
		{
			ArinTolerance arinTolerance3 = new ArinTolerance();
			arinTolerance3.pose = pose;
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			List<object> arinTolerance4 = (List<object>)(object)nowPlayer.arinTolerance;
			int version = arinTolerance4._version + 1;
			arinTolerance4._version = version;
			object[] items = arinTolerance4._items;
			num = arinTolerance4._size;
			if (arinTolerance4._size >= items.Length)
			{
				arinTolerance4.AddWithResize((object)arinTolerance3);
				num = 0;
				nint num2 = 0;
				arinTolerance2 = arinTolerance3;
			}
			else
			{
				int size = arinTolerance4._size + 1;
				arinTolerance4._size = size;
				items[num] = arinTolerance3;
				nint num2 = 0;
				arinTolerance2 = arinTolerance3;
			}
		}
		int num3 = MaxToleranceLevel();
		int exp = arinTolerance2.exp + amount;
		arinTolerance2.exp = exp;
		object arg = default;
		object arg2 = default;
		object arg3 = default;
		Vector2 vector = default;
		while (arinTolerance2.level < num3)
		{
			object obj = toleranceExpStep * arinTolerance2.level;
			if (arinTolerance2.exp < (nint)obj)
			{
				break;
			}
			object obj2 = toleranceExpStep * arinTolerance2.level;
			int level = arinTolerance2.level + 1;
			arinTolerance2.level = level;
			int exp2 = arinTolerance2.exp - obj2;
			arinTolerance2.exp = exp2;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string message = $"[M1] Tolerance up: pose {arg} -> Lv{arg2}";
			Debug.Log(message);
			string text = LanguageManager.GetText("tolerance_up");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string message2 = string.Format(text, arg3);
			int language = PlayerPrefs.GetInt("Language", 0);
			Font font = LanguageManager.GetFont(language);
			LobbyToast lobbyToast = LobbyToast.Show(message2, font, vector);
			int level2 = arinTolerance2.level;
			int level3 = arinTolerance2.level;
			int num4 = pose;
			num = (nint)vector;
			nint num2 = unchecked((nint)null);
		}
		if (arinTolerance2.level >= num3)
		{
			int num5 = toleranceExpStep * arinTolerance2.level;
			int exp3 = arinTolerance2.exp;
			if (arinTolerance2.exp >= num5)
			{
				exp3 = num5;
			}
			arinTolerance2.exp = exp3;
		}
		RefreshTolerance();
	}

	private void RefreshTolerance()
	{
		//IL_0071: Expected Obj, but got I4
		//IL_0079: Unknown result type (might be due to invalid IL or missing references)
		//IL_007e: Expected I4, but got Unknown
		//IL_00db: Expected F4, but got I4
		//IL_00b6: Expected F4, but got I4
		ArinTolerance arinTolerance = FindTolerance(pose);
		int num;
		int num2;
		if (arinTolerance != null)
		{
			num = arinTolerance.level;
			num2 = arinTolerance.exp;
		}
		else
		{
			num2 = 0;
			num = 1;
		}
		if ((object)MassageGaugeUI.Instance == null)
		{
			return;
		}
		object obj = num * toleranceExpStep;
		int num3 = num2 / obj;
		float expRatio;
		if (0 <= num3)
		{
			bool flag = !((float)num3 > 1f);
			expRatio = num3;
			if (!flag)
			{
				expRatio = 1f;
			}
		}
		else
		{
			expRatio = 0f;
		}
		MassageGaugeUI.Instance.SetTolerance(num, expRatio);
	}

	private static ArinTolerance FindTolerance(int pose)
	{
		_003C_003Ec__DisplayClass52_0 CS_0024_003C_003E8__locals3 = new _003C_003Ec__DisplayClass52_0();
		if (CS_0024_003C_003E8__locals3 != null)
		{
			CS_0024_003C_003E8__locals3.pose = pose;
			DataManager instance = DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					Predicate<ArinTolerance> match = (Predicate<object>)((ArinTolerance t) =>
					{
						//IL_0053: Expected I4, but got Obj
						//IL_0031: Expected Obj, but got I4
						if (t == null)
						{
							NullReferenceException ex = new NullReferenceException();
							return (byte)(int)ex != 0;
						}
						object obj = t.pose - CS_0024_003C_003E8__locals3.pose;
						return obj == null;
					});
					if (nowPlayer.arinTolerance != null)
					{
						return nowPlayer.arinTolerance.Find(match);
					}
				}
			}
		}
		return (ArinTolerance)(object)new NullReferenceException();
	}

	private unsafe void LoadTable()
	{
		//IL_0008: Expected Obj, but got Ref
		//IL_02de: Expected F4, but got I
		//IL_0339: Expected VT, but got Ref
		object obj2 = default;
		object obj = (object)(&obj2);
		_ = 0;
		_ = 0;
		_ = 0;
		_ = 0;
		_ = 0;
		_ = 0;
		_ = 0;
		TextAsset textAsset = Resources.Load<TextAsset>("M1Table");
		if (textAsset != null)
		{
			CultureInfo invariantCulture = CultureInfo.InvariantCulture;
			string text = textAsset.text;
			List<List<string>> list = LanguageManager.ParseCsv(text);
			int num = 1;
			for (int num2 = 1; num2 < list._size; num2 = num)
			{
				List<string> list2 = list[num];
				if (list2._size >= 6)
				{
					string text2 = list2[0];
					string text3 = text2.Trim();
					if (text3.Length != 0)
					{
						string text4 = list2[1];
						string s = text4.Trim();
						bool flag = float.TryParse(s, NumberStyles.Float, invariantCulture, out System.Runtime.CompilerServices.Unsafe.As<object, float>(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 119)));
						string text5 = list2[2];
						string s2 = text5.Trim();
						bool flag2 = float.TryParse(s2, NumberStyles.Float, invariantCulture, out System.Runtime.CompilerServices.Unsafe.As<object, float>(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 127)));
						string text6 = list2[3];
						string s3 = text6.Trim();
						bool flag3 = float.TryParse(s3, NumberStyles.Float, invariantCulture, out System.Runtime.CompilerServices.Unsafe.As<object, float>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73)));
						string text7 = list2[4];
						string s4 = text7.Trim();
						bool flag4 = float.TryParse(s4, NumberStyles.Float, invariantCulture, out System.Runtime.CompilerServices.Unsafe.As<object, float>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 69)));
						string text8 = list2[5];
						string s5 = text8.Trim();
						bool flag5 = int.TryParse(s5, out System.Runtime.CompilerServices.Unsafe.As<object, int>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 65)));
						_ = 0;
						_ = 0;
						string text9 = list2[0];
						string text10 = text9.Trim();
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+7F]");
						_ = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-45]");
						float num3 = 0f;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+77]");
						_ = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-49]");
						_ = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-45]");
						if ((nint)0 <= (nint)0)
						{
							num3 = 100f;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-41]");
						_ = 0;
						M1Action item = (M1Action)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 25));
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-39]");
						_ = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-29]");
						_ = 0;
						actions.Add(item);
					}
				}
				num++;
			}
		}
		else
		{
			Debug.LogError("[M1] Resources/M1Table.csv not found");
		}
	}

	public M1Massage()
	{
		List<M1Action> list = new List<M1Action>();
		actions = list;
		undressPushed = new bool[2];
	}
}
