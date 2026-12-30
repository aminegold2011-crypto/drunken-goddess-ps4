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

public class S1Massage : MonoBehaviour
{
	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static Converter<string, string> _003C_003E9__37_0;

		public static Converter<string, string> _003C_003E9__48_0;

		public static Converter<string, string> _003C_003E9__51_0;

		public static Func<bool> _003C_003E9__54_0;

		public static Func<bool> _003C_003E9__56_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal string _003CNewRound_003Eb__37_0(string k)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A73C0]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			return "action_" + k;
		}

		internal string _003CRefresh_003Eb__48_0(string k)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A73C1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			return "action_" + k;
		}

		internal string _003CPlayRound_003Eb__51_0(string k)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A73C2]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			return "action_" + k;
		}

		internal bool _003CCheckUndress_003Eb__54_0()
		{
			return true;
		}

		internal bool _003CClimaxRoutine_003Eb__56_0()
		{
			return true;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass48_0
	{
		public string key;

		public S1Massage _003C_003E4__this;

		internal void _003CRefresh_003Eb__1()
		{
			//IL_0082: Expected Obj, but got I4
			S1Massage s1Massage = _003C_003E4__this;
			if (s1Massage.playing)
			{
				return;
			}
			List<string> picks = s1Massage.picks;
			if (picks._size < 3)
			{
				int num = s1Massage.Cost(key);
				int num2 = s1Massage.Reserved();
				object obj = s1Massage.points - num2;
				if (num <= (nint)obj)
				{
					s1Massage.picks.Add(key);
					s1Massage.Refresh();
				}
			}
		}
	}

	[CompilerGenerated]
	private sealed class _003CClimaxRoutine_003Ed__56 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public S1Massage _003C_003E4__this;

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
		public _003CClimaxRoutine_003Ed__56(int _003C_003E1__state)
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
				Debug.Log("[S1] End: Arin climaxed (S2 not made yet)");
				TipToast instance = TipToast.Instance;
				if ((object)instance != null)
				{
					string text = LanguageManager.GetText("s1_climax_wip");
					Func<bool> ready = _003C_003Ec._003C_003E9__56_0;
					if (_003C_003Ec._003C_003E9__56_0 == null)
					{
						ready = (_003C_003Ec._003C_003E9__56_0 = () => true);
					}
					instance.ShowTextWhen(text, ready);
				}
				if (SMMassage.Instance != null)
				{
					if ((object)SMMassage.Instance != null)
					{
						IEnumerator enumerator = SMMassage.Instance.SayOnCut("s1_climax_arin_1");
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
	private sealed class _003CCumRoutine_003Ed__55 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public S1Massage _003C_003E4__this;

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
		public _003CCumRoutine_003Ed__55(int _003C_003E1__state)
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
			//IL_015d: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_00a0: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_008c: Expected I4, but got I8
			//IL_0077: Expected I4, but got I8
			//IL_024e: Expected I4, but got Obj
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
							return false;
						}
						goto IL_0202;
					}
					_003C_003E1__state = -1;
				}
				else
				{
					_003C_003E1__state = -1;
					if (SMMassage.Instance != null)
					{
						int num = UnityEngine.Random.Range(1, 3);
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg = default;
						string key = $"s1_cum_arin_{arg}";
						if ((object)SMMassage.Instance != null)
						{
							IEnumerator enumerator = SMMassage.Instance.SayOnCut(key);
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 2;
							return true;
						}
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
				}
				IEnumerator enumerator2 = _003C_003E4__this.End();
				_003C_003E2__current = enumerator2;
				_003C_003E1__state = 3;
				result = true;
				goto IL_0202;
			}
			_003C_003E1__state = -1;
			Debug.Log("[S1] End: player came");
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			massageState.ejaculation = 0f;
			if ((object)MassageGaugeUI.Instance != null)
			{
				MassageGaugeUI.Instance.RefreshAll(immediate: false, 1.2f);
			}
			WaitForSeconds waitForSeconds = new WaitForSeconds(0.8f);
			_003C_003E2__current = waitForSeconds;
			_003C_003E1__state = 1;
			return true;
			IL_0202:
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
	private sealed class _003CEnd_003Ed__57 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public S1Massage _003C_003E4__this;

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
		public _003CEnd_003Ed__57(int _003C_003E1__state)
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
			S1Massage s1Massage = _003C_003E4__this;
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
				s1Massage.routine = null;
				Action exit = s1Massage.exit;
				s1Massage.playing = false;
				if (s1Massage.exit != null)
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
	private sealed class _003CPlayRound_003Ed__51 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public S1Massage _003C_003E4__this;

		private List<string> _003Cround_003E5__2;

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
		public _003CPlayRound_003Ed__51(int _003C_003E1__state)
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
			//IL_01df: Expected I4, but got I8
			//IL_0080: Expected I4, but got I8
			//IL_0258: Unknown result type (might be due to invalid IL or missing references)
			//IL_025d: Expected I, but got Unknown
			//IL_002f: Expected Obj, but got I
			//IL_0295: Expected I, but got Obj
			//IL_02a3: Expected I, but got Obj
			//IL_006c: Expected I4, but got I8
			//IL_10a6: Expected I, but got Obj
			//IL_10d4: Expected I, but got Obj
			//IL_049e: Expected I, but got Obj
			//IL_00d5: Expected I, but got Obj
			//IL_02e6: Expected I, but got Obj
			//IL_0321: Expected I, but got Obj
			//IL_034b: Expected I, but got Obj
			//IL_0355: Expected I, but got Obj
			//IL_0543: Expected Obj, but got I
			//IL_0126: Expected I, but got Obj
			//IL_0130: Expected I, but got Obj
			//IL_11ce: Expected I, but got Obj
			//IL_11dc: Expected I, but got Obj
			//IL_03f8: Expected I, but got Obj
			//IL_0402: Expected I, but got Obj
			//IL_014f: Invalid comparison between I and F4
			//IL_0612: Expected I, but got Obj
			//IL_03ac: Expected I, but got Obj
			//IL_0669: Expected I, but got Obj
			//IL_0437: Expected Obj, but got I4
			//IL_043f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0444: Expected I, but got Unknown
			//IL_046d: Expected I, but got Obj
			//IL_0639: Expected I, but got Obj
			//IL_1216: Expected I, but got Obj
			//IL_1242: Expected I, but got Obj
			//IL_048c: Expected I, but got Obj
			//IL_06bc: Expected I, but got Obj
			//IL_06c9: Expected I, but got Obj
			//IL_0720: Expected I, but got Obj
			//IL_0771: Expected I, but got Obj
			//IL_07da: Expected I, but got Obj
			//IL_07e2: Expected I, but got Obj
			//IL_07ef: Expected I, but got Obj
			//IL_0840: Expected I, but got Obj
			//IL_128d: Expected I4, but got Obj
			//IL_1550: Invalid comparison between VT and I4
			//IL_157d: Expected I, but got Obj
			//IL_12d9: Expected I, but got Obj
			//IL_132b: Expected I, but got Obj
			//IL_129b: Expected I, but got Obj
			//IL_0a2c: Expected I, but got Obj
			//IL_15ca: Expected I, but got Obj
			//IL_0990: Unknown result type (might be due to invalid IL or missing references)
			//IL_0995: Expected VT, but got Unknown
			//IL_0aba: Expected F4, but got I4
			//IL_1395: Expected I, but got Obj
			//IL_13b3: Expected I, but got Obj
			//IL_0a03: Unknown result type (might be due to invalid IL or missing references)
			//IL_0a08: Expected VT, but got Unknown
			//IL_0af5: Expected I, but got Obj
			//IL_13d1: Expected Obj, but got I
			//IL_13d9: Expected I, but got Obj
			//IL_0b0a: Expected Obj, but got I
			//IL_0b9b: Expected F4, but got I4
			//IL_0bd7: Expected I, but got Obj
			//IL_0c31: Expected I, but got Obj
			//IL_0c77: Expected I, but got Obj
			//IL_1432: Expected Obj, but got I
			//IL_1432: Expected Obj, but got I
			//IL_0cd6: Expected I, but got Obj
			//IL_1467: Expected Obj, but got I4
			//IL_0d70: Expected I, but got Obj
			//IL_1490: Expected Obj, but got I4
			//IL_0e1c: Expected I, but got Obj
			//IL_14c7: Expected Obj, but got I4
			//IL_0eb6: Expected I, but got Obj
			//IL_14f0: Expected Obj, but got I4
			//IL_0f62: Expected I, but got Obj
			//IL_1527: Expected Obj, but got I4
			nint num = _003C_003E1__state;
			S1Massage s1Massage = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			int num5;
			IList<string> list;
			nint num3;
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
					_003C_003E4__this.CheckUndress();
					nint num2 = (nint)typeof(MassageStateManager);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v739 @ rax_v166 (Il2CppClass<MassageStateManager>)+B8]");
					num = 0;
					MassageStateManager massageStateManager = MassageStateManager.Instance;
					bool flag2 = (object)MassageStateManager.Instance == null;
					num3 = unchecked((nint)null);
					if (!flag2)
					{
						MassageState massageState = massageStateManager.State;
						bool flag3 = massageStateManager.State == null;
						num3 = unchecked((nint)null);
						if (!flag3)
						{
							if (massageState.ejaculation < 100f)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
								object obj2 = default;
								bool flag4 = obj2 == null;
								num3 = unchecked((nint)null);
								num = (nint)_003C_003E4__this;
								if (flag4)
								{
									goto IL_104b;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v194 @ rax_v175+28]");
								if (0f < 100f)
								{
									int num4 = _003Ci_003E5__3 + 1;
									_003Ci_003E5__3 = num4;
									nint num6 = default;
									num5 = (int)num6;
									list = null;
									goto IL_10e2;
								}
								_003C_003E2__current = new _003CClimaxRoutine_003Ed__56(0)
								{
									_003C_003E4__this = _003C_003E4__this,
									_003C_003E1__state = 0
								};
								_003C_003E1__state = 3;
							}
							else
							{
								_003C_003E2__current = new _003CCumRoutine_003Ed__55(0)
								{
									_003C_003E4__this = _003C_003E4__this,
									_003C_003E1__state = 0
								};
								_003C_003E1__state = 2;
							}
							goto IL_1166;
						}
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					s1Massage.playing = true;
					int num7 = _003C_003E4__this.Reserved();
					int points = s1Massage.points - num7;
					s1Massage.points = points;
					List<string> list2 = (List<string>)(object)new List<object>(s1Massage.picks);
					num = (nint)(this + 40);
					_003Cround_003E5__2 = list2;
					List<string> list3 = _003Cround_003E5__2;
					bool flag5 = _003Cround_003E5__2 == null;
					nint num6 = 0;
					num3 = (nint)list2;
					nint num8 = 0;
					nint num9 = (nint)list2;
					if (!flag5)
					{
						while (list3._size < 3)
						{
							List<object> list4 = (List<object>)(object)_003Cround_003E5__2;
							bool flag6 = _003Cround_003E5__2 == null;
							num6 = num8;
							num3 = num9;
							num = (nint)_003Cround_003E5__2;
							if (!flag6)
							{
								int version = list4._version + 1;
								list4._version = version;
								num6 = (nint)list4._items;
								int size = list4._size;
								bool flag7 = list4._items == null;
								num3 = unchecked((nint)"sm1_wait");
								num = (nint)_003Cround_003E5__2;
								if (!flag7)
								{
									int size2 = list4._size;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1438 @ r8_v2 (Il2CppMethodInfo)+18]");
									if ((nint)size2 >= (nint)0)
									{
										((List<object>)(object)_003Cround_003E5__2).AddWithResize((object)"sm1_wait");
										num6 = 0;
										num = (nint)_003Cround_003E5__2;
									}
									else
									{
										int size3 = list4._size + 1;
										list4._size = size3;
										int size4 = list4._size;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1438 @ r8_v2 (Il2CppMethodInfo)+18]");
										bool flag8 = (nint)size4 >= (nint)0;
										num3 = unchecked((nint)"sm1_wait");
										num = (nint)_003Cround_003E5__2;
										if (flag8)
										{
											throw new IndexOutOfRangeException();
										}
										num6 += 32;
										object obj3 = list4._size * 8;
										num = num6 + obj3;
									}
									list3 = _003Cround_003E5__2;
									bool flag9 = _003Cround_003E5__2 == null;
									num3 = unchecked((nint)"sm1_wait");
									if (!flag9)
									{
										num8 = num6;
										num9 = unchecked((nint)"sm1_wait");
										continue;
									}
								}
							}
							goto IL_104b;
						}
						num = (nint)s1Massage.picks;
						bool flag10 = s1Massage.picks == null;
						num6 = num8;
						num3 = num9;
						if (!flag10)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v845 @ rcx_v15 (Il2CppStaticFields<MassageStateManager>)+18]");
							num5 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v845 @ rcx_v15 (Il2CppStaticFields<MassageStateManager>)+1C]");
							_ = (nint)0 + (nint)1;
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v845 @ rcx_v15 (Il2CppStaticFields<MassageStateManager>)+18]");
							if ((nint)0 > (nint)0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v845 @ rcx_v15 (Il2CppStaticFields<MassageStateManager>)+10]");
								nint num10 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v845 @ rcx_v15 (Il2CppStaticFields<MassageStateManager>)+18]");
								Array.Clear((Array)num10, 0, 0);
							}
							_003C_003E4__this.Refresh();
							bool flag11 = (object)s1Massage.nextPanel == null;
							list = null;
							if (!flag11)
							{
								Converter<object, object> converter = (Converter<object, object>)_003C_003Ec._003C_003E9__51_0;
								bool flag12 = _003C_003Ec._003C_003E9__51_0 != null;
								num6 = num5;
								num3 = unchecked((nint)null);
								num = (nint)typeof(_003C_003Ec);
								if (!flag12)
								{
									Converter<string, string> converter2 = (_003C_003Ec._003C_003E9__51_0 = (string k) =>
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A73C2]");
										if ((nint)0 == 0)
										{
											_ = 1;
										}
										return "action_" + k;
									});
									nint num11 = (nint)typeof(_003C_003Ec);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1364 @ rax_v153 (Il2CppClass<S1Massage+<>c>)+B8]");
									num = (nint)0 + (nint)24;
									converter = (Converter<object, object>)converter2;
									num6 = 0;
									num3 = (nint)converter2;
								}
								if (_003Cround_003E5__2 == null)
								{
									goto IL_104b;
								}
								List<object> list5 = ((List<object>)(object)_003Cround_003E5__2).ConvertAll(converter);
								s1Massage.nextPanel.SetPicks((IList<string>)list5);
								num5 = 0;
								list = (IList<string>)list5;
							}
							_003Ci_003E5__3 = 0;
							goto IL_10e2;
						}
					}
				}
			}
			goto IL_104b;
			IL_1537:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EDB]");
			num3 = 0;
			Vector2 vector;
			bool flag13 = vector <= (object)0;
			Vector2 vector2 = vector;
			if (flag13)
			{
				goto IL_156f;
			}
			nint num12 = (nint)typeof(MassageStateManager);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1944 @ rax_v112 (Il2CppClass<MassageStateManager>)+B8]");
			nint num13 = 0;
			MassageStateManager massageStateManager2 = MassageStateManager.Instance;
			bool flag14 = (object)MassageStateManager.Instance == null;
			num = num13;
			if (!flag14)
			{
				MassageState massageState2 = massageStateManager2.State;
				bool flag15 = massageStateManager2.State == null;
				num = num13;
				if (!flag15)
				{
					bool arinBraOn = massageState2.arinBraOn;
					vector2 = vector;
					if (!arinBraOn)
					{
						vector2 = vector * s1Massage.braOffEjaculationMultiplier;
					}
					nint num14 = (nint)typeof(MassageStateManager);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2003 @ rax_v116 (Il2CppClass<MassageStateManager>)+B8]");
					nint num15 = 0;
					MassageStateManager massageStateManager3 = MassageStateManager.Instance;
					bool flag16 = (object)MassageStateManager.Instance == null;
					num = num15;
					if (!flag16)
					{
						MassageState massageState3 = massageStateManager3.State;
						bool flag17 = massageStateManager3.State == null;
						num = num15;
						if (!flag17)
						{
							if (!massageState3.arinPantyOn)
							{
								vector2 *= s1Massage.pantyOffEjaculationMultiplier;
							}
							goto IL_156f;
						}
					}
				}
			}
			goto IL_104b;
			IL_1166:
			return true;
			IL_156f:
			nint num16 = (nint)typeof(MassageStateManager);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1950 @ rax_v52 (Il2CppClass<MassageStateManager>)+B8]");
			nint num17 = 0;
			MassageStateManager massageStateManager4 = MassageStateManager.Instance;
			bool flag18 = (object)MassageStateManager.Instance == null;
			num = num17;
			if (!flag18)
			{
				MassageState massageState4 = massageStateManager4.State;
				nint num18 = (nint)typeof(MassageStateManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1986 @ rax_v55 (Il2CppClass<MassageStateManager>)+B8]");
				nint num19 = 0;
				MassageStateManager massageStateManager5 = MassageStateManager.Instance;
				bool flag19 = (object)MassageStateManager.Instance == null;
				num = num19;
				if (!flag19)
				{
					num = (nint)massageStateManager5.State;
					if (massageStateManager5.State != null)
					{
						float num20 = (float)vector2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v845 @ rcx_v15 (Il2CppStaticFields<MassageStateManager>)+24]");
						float num21 = num20 + 0f;
						if (!(0f > num21))
						{
							if (num21 > 100f)
							{
								num21 = 100f;
							}
						}
						else
						{
							num21 = 0f;
						}
						if (massageStateManager4.State != null)
						{
							massageState4.ejaculation = num21;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EDB]");
							num = 0;
							nint num6 = (nint)MassageStateManager.Instance;
							bool flag20 = (object)MassageStateManager.Instance == null;
							num3 = (nint)typeof(MassageStateManager);
							if (!flag20)
							{
								nint num22 = 0;
								num3 = (nint)typeof(MassageStateManager);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v188 @ rdx_v78 (Il2CppMethodInfo)+B8]");
								object obj4 = 0;
								num = (nint)obj4;
								if (obj4 != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v845 @ rcx_v15 (Il2CppStaticFields<MassageStateManager>)+20]");
									object obj5 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v845 @ rcx_v15 (Il2CppStaticFields<MassageStateManager>)+20]");
									if ((nint)0 != 0)
									{
										object obj6 = default;
										float num23 = (float)obj6;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v61+28]");
										float num24 = num23 + 0f;
										if (!(0f > num24))
										{
											if (num24 > 100f)
											{
												num24 = 100f;
											}
										}
										else
										{
											num24 = 0f;
										}
										if ((object)MassageGaugeUI.Instance != null)
										{
											float duration = s1Massage.pairSeconds * 0.8f;
											MassageGaugeUI.Instance.RefreshAll(immediate: false, duration);
											nint num25 = unchecked((nint)null);
										}
										object[] array = new object[6];
										string text = s1Massage.arinNext[_003Ci_003E5__3];
										if (text != null)
										{
											nint num26 = (nint)array;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2160 @ rdx_v72 (Il2CppClass<System.Object[]>)+40]");
											string text2 = ((List<string>)(object)text)[0];
											bool flag21 = text2 == null;
											num6 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2160 @ rdx_v72 (Il2CppClass<System.Object[]>)+40]");
											num3 = 0;
											num = (nint)text;
											if (flag21)
											{
												((List<string>)num)._002Ector((IEnumerable<string>)num3);
												List<string> list6 = default;
												throw list6;
											}
										}
										array[0] = text;
										string text3 = _003Cround_003E5__2[_003Ci_003E5__3];
										if (text3 != null)
										{
											nint num27 = (nint)array;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2186 @ rdx_v70 (Il2CppClass<System.Object[]>)+40]");
											int num28 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2186 @ rdx_v70 (Il2CppClass<System.Object[]>)+40]");
											string text4 = ((List<string>)(object)text3)[0];
											bool flag22 = text4 == null;
											num6 = 0;
											List<string> list7 = (List<string>)(object)text3;
											if (flag22)
											{
												list7._002Ector((IEnumerable<string>)num28);
												List<string> list8 = default;
												throw list8;
											}
										}
										array[1] = text3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
										List<string> list9 = default;
										if (list9 != null)
										{
											nint num29 = (nint)array;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2214 @ rdx_v68 (Il2CppClass<System.Object[]>)+40]");
											int num30 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2214 @ rdx_v68 (Il2CppClass<System.Object[]>)+40]");
											string text5 = list9[0];
											bool flag23 = text5 == null;
											num6 = 0;
											List<string> list10 = list9;
											if (flag23)
											{
												list10._002Ector((IEnumerable<string>)num30);
												List<string> list11 = default;
												throw list11;
											}
										}
										array[2] = list9;
										MassageStateManager massageStateManager6 = MassageStateManager.Instance;
										MassageState massageState5 = massageStateManager6.State;
										Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
										List<string> list12 = default;
										if (list12 != null)
										{
											nint num31 = (nint)array;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2257 @ rdx_v66 (Il2CppClass<System.Object[]>)+40]");
											int num32 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2257 @ rdx_v66 (Il2CppClass<System.Object[]>)+40]");
											string text6 = list12[0];
											bool flag24 = text6 == null;
											num6 = 0;
											List<string> list13 = list12;
											if (flag24)
											{
												list13._002Ector((IEnumerable<string>)num32);
												List<string> list14 = default;
												throw list14;
											}
										}
										array[3] = list12;
										Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
										List<string> list15 = default;
										if (list15 != null)
										{
											nint num33 = (nint)array;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2285 @ rdx_v64 (Il2CppClass<System.Object[]>)+40]");
											int num34 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2285 @ rdx_v64 (Il2CppClass<System.Object[]>)+40]");
											string text7 = list15[0];
											bool flag25 = text7 == null;
											num6 = 0;
											List<string> list16 = list15;
											if (flag25)
											{
												list16._002Ector((IEnumerable<string>)num34);
												List<string> list17 = default;
												throw list17;
											}
										}
										array[4] = list15;
										MassageStateManager massageStateManager7 = MassageStateManager.Instance;
										MassageState massageState6 = massageStateManager7.State;
										Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
										List<string> list18 = default;
										if (list18 != null)
										{
											nint num35 = (nint)array;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2328 @ rdx_v62 (Il2CppClass<System.Object[]>)+40]");
											int num36 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2328 @ rdx_v62 (Il2CppClass<System.Object[]>)+40]");
											string text8 = list18[0];
											bool flag26 = text8 == null;
											num6 = 0;
											List<string> list19 = list18;
											if (flag26)
											{
												list19._002Ector((IEnumerable<string>)num36);
												List<string> list20 = default;
												throw list20;
											}
										}
										array[5] = list18;
										string message = string.Format("[S1] {0} x {1}: ejaculation {2:+0.#;-0.#;0} -> {3:0.#}, orgasm {4:+0.#;-0.#;0} -> {5:0.#}", array);
										Debug.Log(message);
										WaitForSeconds waitForSeconds = new WaitForSeconds(s1Massage.pairSeconds);
										_003C_003E2__current = waitForSeconds;
										_003C_003E1__state = 1;
										goto IL_1166;
									}
								}
							}
						}
					}
				}
			}
			goto IL_104b;
			IL_127f:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_10e2:
			if (_003Ci_003E5__3 < 3)
			{
				bool flag27 = (object)s1Massage.nextPanel == null;
				nint num6 = num5;
				num3 = (nint)list;
				if (!flag27)
				{
					s1Massage.nextPanel.SetActiveRow(_003Ci_003E5__3);
					num6 = unchecked((nint)null);
					num3 = _003Ci_003E5__3;
				}
				bool flag28 = s1Massage.arinNext == null;
				num = (nint)s1Massage.arinNext;
				if (!flag28)
				{
					string arinKey = s1Massage.arinNext[_003Ci_003E5__3];
					PlayCutAnimation(arinKey);
					bool flag29 = s1Massage.arinNext == null;
					num6 = 0;
					num3 = unchecked((nint)null);
					num = (nint)s1Massage.arinNext;
					if (!flag29)
					{
						string key = s1Massage.arinNext[_003Ci_003E5__3];
						bool flag30 = s1Massage.arinNext == null;
						num6 = 0;
						num3 = _003Ci_003E5__3;
						num = (nint)s1Massage.arinNext;
						if (!flag30)
						{
							string text9 = s1Massage.arinNext[_003Ci_003E5__3];
							bool flag31 = _003Cround_003E5__2 == null;
							num6 = 0;
							num3 = _003Ci_003E5__3;
							num = (nint)_003Cround_003E5__2;
							if (!flag31)
							{
								string text10 = _003Cround_003E5__2[_003Ci_003E5__3];
								string text11 = text9 + "|" + text10;
								HStatus.OnActionContact(key, text11);
								bool flag32 = s1Massage.arinNext == null;
								num6 = unchecked((nint)null);
								num3 = (nint)text11;
								num = (nint)s1Massage.arinNext;
								if (!flag32)
								{
									string text12 = s1Massage.arinNext[_003Ci_003E5__3];
									bool flag33 = _003Cround_003E5__2 == null;
									num6 = 0;
									num3 = _003Ci_003E5__3;
									num = (nint)_003Cround_003E5__2;
									if (!flag33)
									{
										string text13 = _003Cround_003E5__2[_003Ci_003E5__3];
										string key2 = text12 + "|" + text13;
										if (s1Massage.pairs == null)
										{
											goto IL_127f;
										}
										bool flag34 = ((Dictionary<object, Vector2>)(object)s1Massage.pairs).TryGetValue((object)key2, out Vector2 value);
										nint num25 = 0;
										num6 = (nint)(&value);
										if (!flag34)
										{
											string key3 = text12 + "|sm1_wait";
											if (s1Massage.pairs == null)
											{
												goto IL_127f;
											}
											bool flag35 = ((Dictionary<object, Vector2>)(object)s1Massage.pairs).TryGetValue((object)key3, out value);
											num25 = 0;
											num6 = (nint)(&value);
											if (!flag35)
											{
												nint num37 = (nint)typeof(Vector2);
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1854 @ rax_v125 (Il2CppClass<UnityEngine.Vector2>)+B8]");
												nint num38 = 0;
												num25 = 0;
												num6 = (nint)(&value);
												Vector2 vector3 = default;
												vector = vector3;
												goto IL_1537;
											}
										}
										vector = value;
										goto IL_1537;
									}
								}
							}
						}
					}
				}
				goto IL_104b;
			}
			s1Massage.playing = false;
			_003C_003E4__this.NewRound();
			return false;
			IL_104b:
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

	private const int RoundSize = 3;

	private const string None = "sm1_wait";

	[Header("Demo")]
	[Tooltip("Play S1 in the demo build too. Off = the SM list stays locked in the demo")]
	[SerializeField]
	private bool playableInDemo;

	[Header("Points")]
	[SerializeField]
	private int basePoints = 6;

	[Tooltip("Points per 1% of S")]
	[SerializeField]
	private float pointsPerS = 0.2f;

	[Header("Playback")]
	[Tooltip("Seconds per (Arin action, player action) pair")]
	[SerializeField]
	private float pairSeconds = 1.6f;

	[Header("Undress")]
	[SerializeField]
	private float braOffEjaculationMultiplier = 1.2f;

	[SerializeField]
	private float pantyOffEjaculationMultiplier = 1.3f;

	[Header("Arin Actions")]
	[Tooltip("Relative chance of the rest action (others are 1)")]
	[SerializeField]
	private float restWeight = 0.5f;

	private readonly List<string> arinActions;

	private readonly List<string> playerActions;

	private readonly Dictionary<string, int> costs;

	private readonly Dictionary<string, Vector2> pairs;

	private readonly List<string> arinNext;

	private readonly List<string> picks;

	private int points;

	private bool playing;

	private string exitKey;

	private Color titleColor;

	private Action exit;

	private Coroutine routine;

	private ArinNextPanel nextPanel;

	private SMPointsBox pointsBox;

	public static S1Massage Instance { get; private set; }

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

	private int Left
	{
		get
		{
			int num = Reserved();
			return points - num;
		}
	}

	private bool CanConfirm
	{
		get
		{
			//IL_00b8: Expected I4, but got Obj
			//IL_0047: Expected Obj, but got I4
			//IL_0067: Unknown result type (might be due to invalid IL or missing references)
			//IL_006c: Expected I4, but got Unknown
			if (playing)
			{
				return false;
			}
			List<string> list = picks;
			if (picks != null)
			{
				object obj = list._size - 3;
				int num = list._size ^ 3;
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

	private void Awake()
	{
		Instance = this;
		LoadTable();
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	public void Begin(string exitEntryKey, Color listTitleColor, Action onExit)
	{
		//IL_016b: Expected VT, but got F4
		//IL_010d: Expected I4, but got F8
		exitKey = exitEntryKey;
		Action action = default;
		exit = action;
		titleColor = (Color)listTitleColor.r;
		ArinNextPanel arinNextPanel = UnityEngine.Object.FindFirstObjectByType<ArinNextPanel>(FindObjectsInactive.Include);
		nextPanel = arinNextPanel;
		SMPointsBox sMPointsBox = UnityEngine.Object.FindFirstObjectByType<SMPointsBox>(FindObjectsInactive.Include);
		pointsBox = sMPointsBox;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		massageState.ejaculation = 0f;
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2.State;
		massageState2.orgasm = 0f;
		if ((object)MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll(immediate: true);
		}
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		double d = (double)nowPlayer.s * (double)pointsPerS;
		double num = Math.Floor(d);
		playing = false;
		double num2 = num + (double)basePoints;
		points = (int)num2;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg = default;
		string message = $"[S1] Start with {arg} pt";
		Debug.Log(message);
		NewRound();
	}

	public void Stop()
	{
		if (routine != null)
		{
			MonoBehaviour runner = Runner;
			runner.StopCoroutine(routine);
		}
		routine = null;
		List<string> list = picks;
		playing = false;
		int version = list._version + 1;
		list._version = version;
		list._size = 0;
		if (list._size > 0)
		{
			Array.Clear(list._items, 0, list._size);
		}
	}

	private void NewRound()
	{
		List<string> list = arinNext;
		int version = list._version + 1;
		list._version = version;
		list._size = 0;
		if (list._size > 0)
		{
			Array.Clear(list._items, 0, list._size);
		}
		int num = 0;
		int num2 = default;
		do
		{
			List<object> list2 = (List<object>)(object)arinNext;
			string text = RandomArinAction();
			int version2 = list2._version + 1;
			list2._version = version2;
			object[] items = list2._items;
			if (list2._size >= items.Length)
			{
				list2.AddWithResize((object)text);
			}
			else
			{
				int size = list2._size + 1;
				list2._size = size;
				items[num2] = text;
			}
			num++;
		}
		while (num < 3);
		List<string> list3 = picks;
		int version3 = list3._version + 1;
		list3._version = version3;
		list3._size = 0;
		if (list3._size > 0)
		{
			Array.Clear(list3._items, 0, list3._size);
		}
		if ((object)nextPanel != null)
		{
			Converter<object, object> converter = (Converter<object, object>)_003C_003Ec._003C_003E9__37_0;
			if (_003C_003Ec._003C_003E9__37_0 == null)
			{
				converter = (Converter<object, object>)(_003C_003Ec._003C_003E9__37_0 = (string k) =>
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A73C0]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					return "action_" + k;
				});
			}
			List<object> actions = ((List<object>)(object)arinNext).ConvertAll(converter);
			nextPanel.SetActions((IList<string>)actions);
		}
		if ((object)nextPanel != null)
		{
			nextPanel.SetActiveRow(0);
		}
		Refresh();
	}

	private unsafe string RandomArinAction()
	{
		//IL_005b: Expected F4, but got I4
		//IL_0082: Expected Obj, but got Ref
		//IL_0324: Expected Obj, but got Ref
		//IL_013c: Expected Obj, but got Ref
		List<string> list = arinActions;
		if (arinActions != null)
		{
			if (list._size == 0)
			{
				return "sm1_wait";
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			float num = 0f;
			List<object>.Enumerator enumerator = default;
			string text = default;
			S1Massage s1Massage;
			while (enumerator.MoveNext())
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A73AE]");
				bool flag = (nint)0 != 0;
				s1Massage = (S1Massage)(&enumerator);
				if (!flag)
				{
					_ = 1;
					s1Massage = (S1Massage)(object)"_rest";
				}
				if (text == null)
				{
					throw new NullReferenceException();
				}
				num = ((!text.EndsWith("_rest")) ? (num + 1f) : (num + restWeight));
			}
			((List<string>.Enumerator*)(&enumerator))->Dispose();
			float value = UnityEngine.Random.value;
			float num2 = value * num;
			bool flag2 = arinActions == null;
			s1Massage = null;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				while (enumerator.MoveNext())
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A73AE]");
					bool flag3 = (nint)0 != 0;
					s1Massage = (S1Massage)(&enumerator);
					if (!flag3)
					{
						_ = 1;
						s1Massage = (S1Massage)(object)"_rest";
					}
					if (text == null)
					{
						throw new NullReferenceException();
					}
					float num3 = ((!text.EndsWith("_rest")) ? 1f : restWeight);
					num2 -= num3;
					if (!(0f < num2))
					{
						((List<string>.Enumerator*)(&enumerator))->Dispose();
						return text;
					}
				}
				((List<string>.Enumerator*)(&enumerator))->Dispose();
				List<string> list2 = arinActions;
				bool flag4 = arinActions == null;
				s1Massage = (S1Massage)(&enumerator);
				if (!flag4)
				{
					int index = list2._size - 1;
					return arinActions[index];
				}
			}
		}
		throw new NullReferenceException();
	}

	private float Weight(string key)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A73AE]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (key.EndsWith("_rest"))
		{
			return restWeight;
		}
		return 1f;
	}

	private unsafe int Reserved()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		int num = 0;
		List<object>.Enumerator enumerator = default;
		string key = default;
		while (true)
		{
			if (!enumerator.MoveNext())
			{
				((List<string>.Enumerator*)(&enumerator))->Dispose();
				return num;
			}
			if (costs == null)
			{
				break;
			}
			bool flag = costs.TryGetValue(key, out var value);
			bool flag2 = !flag;
			int num2 = 0;
			if (!flag2)
			{
				num2 = value;
			}
			num += num2;
		}
		throw new NullReferenceException();
	}

	private int Cost(string key)
	{
		//IL_0059: Expected I4, but got Obj
		if (costs != null)
		{
			bool flag = costs.TryGetValue(key, out var value);
			bool flag2 = !flag;
			int result = 0;
			if (!flag2)
			{
				result = value;
			}
			return result;
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
	}

	private void Pick(string key)
	{
		//IL_0065: Expected Obj, but got I4
		if (playing)
		{
			return;
		}
		List<string> list = picks;
		if (list._size < 3)
		{
			int num = Cost(key);
			int num2 = Reserved();
			object obj = points - num2;
			if (num <= (nint)obj)
			{
				picks.Add(key);
				Refresh();
			}
		}
	}

	private void ResetPicks()
	{
		if (!playing)
		{
			List<string> list = picks;
			int version = list._version + 1;
			list._version = version;
			list._size = 0;
			if (list._size > 0)
			{
				Array.Clear(list._items, 0, list._size);
			}
			Refresh();
		}
	}

	private unsafe void Refresh()
	{
		//IL_0068: Expected I, but got Obj
		//IL_051f: Expected I, but got Obj
		//IL_029c: Expected VT, but got Ref
		//IL_02aa: Expected VT, but got Ref
		//IL_02e0: Expected VT, but got Ref
		//IL_0410: Expected Obj, but got I4
		//IL_0430: Unknown result type (might be due to invalid IL or missing references)
		//IL_0435: Expected I4, but got Unknown
		//IL_0272: Expected VT, but got Ref
		SMPointsBox sMPointsBox = pointsBox;
		if ((object)pointsBox != null)
		{
			int num = Reserved();
			int num2 = points - num;
			sMPointsBox.points = num2;
			pointsBox.Refresh();
		}
		if ((object)nextPanel != null)
		{
			nint num3 = (nint)typeof(_003C_003Ec);
			Converter<object, object> converter = (Converter<object, object>)_003C_003Ec._003C_003E9__48_0;
			if (_003C_003Ec._003C_003E9__48_0 == null)
			{
				Converter<string, string> converter2 = (_003C_003Ec._003C_003E9__48_0 = (string k) =>
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A73C1]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					return "action_" + k;
				});
				nint num4 = (nint)typeof(_003C_003Ec);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v559 @ rax_v82 (Il2CppClass<S1Massage+<>c>)+B8]");
				num3 = (nint)0 + (nint)16;
				converter = (Converter<object, object>)converter2;
			}
			if (picks == null)
			{
				goto IL_0474;
			}
			List<object> list = ((List<object>)(object)picks).ConvertAll(converter);
			nextPanel.SetPicks((IList<string>)list);
		}
		if (!(ActionListPanel.Instance != null))
		{
			return;
		}
		List<ActionListPanel.CustomEntry> list2 = new List<ActionListPanel.CustomEntry>();
		if (playerActions != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			string text2 = default;
			string text = text2;
			List<object>.Enumerator enumerator = default;
			object obj = default;
			object arg2 = default;
			string text4 = default;
			object obj2 = default;
			while (enumerator.MoveNext())
			{
				_003C_003Ec__DisplayClass48_0 CS_0024_003C_003E8__locals8 = new _003C_003Ec__DisplayClass48_0();
				if (CS_0024_003C_003E8__locals8 != null)
				{
					CS_0024_003C_003E8__locals8._003C_003E4__this = this;
					CS_0024_003C_003E8__locals8.key = text2;
					if (costs != null)
					{
						nint num3;
						if (costs.TryGetValue(CS_0024_003C_003E8__locals8.key, out var _) || !playing)
						{
							List<string> list3 = picks;
							bool flag = picks == null;
							num3 = (nint)(&obj);
							if (flag)
							{
								throw new NullReferenceException();
							}
							if (list3._size < 3)
							{
								int num5 = Reserved();
							}
						}
						Action action = () =>
						{
							//IL_0082: Expected Obj, but got I4
							S1Massage s1Massage = CS_0024_003C_003E8__locals8._003C_003E4__this;
							if (!s1Massage.playing)
							{
								List<string> list6 = s1Massage.picks;
								if (list6._size < 3)
								{
									int num11 = s1Massage.Cost(CS_0024_003C_003E8__locals8.key);
									int num12 = s1Massage.Reserved();
									object obj4 = s1Massage.points - num12;
									if (num11 <= (nint)obj4)
									{
										s1Massage.picks.Add(CS_0024_003C_003E8__locals8.key);
										s1Massage.Refresh();
									}
								}
							}
						};
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						string arg = PickNumbers(CS_0024_003C_003E8__locals8.key);
						string text3 = $" <color=#B8B0A8><size=18>{arg2}pt</size></color>{arg}";
						bool flag2 = list2 == null;
						num3 = (nint)(&text4);
						if (!flag2)
						{
							list2.Add((ActionListPanel.CustomEntry)(&obj2));
							text = text4;
							continue;
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<string>.Enumerator*)(&enumerator))->Dispose();
			list2.Add((ActionListPanel.CustomEntry)(&obj2));
			Color color2 = default;
			Color? color = (Color)(&color2);
			Action action2 = ResetPicks;
			Color? color3 = default;
			Action onReset = default;
			ActionListPanel.Instance.ShowCustomEntries("sm_s_list_title", list2, (Color?)(object)(&color3), onReset);
			bool resetInteractable;
			if (playing)
			{
				resetInteractable = false;
			}
			else
			{
				List<string> list4 = picks;
				if (picks == null)
				{
					goto IL_0474;
				}
				int num6 = list4._size ^ list4._size;
				int num7 = list4._size & num6;
				bool flag3 = num7 < 0;
				bool flag4 = list4._size < 0;
				bool flag5 = list4._size == 0;
				bool flag6 = flag4 == flag3;
				bool flag7 = !flag5;
				resetInteractable = flag7 & flag6;
			}
			ActionListPanel.Instance.SetResetInteractable(resetInteractable);
			Action onClick = Confirm;
			bool interactable;
			if (playing)
			{
				interactable = false;
			}
			else
			{
				List<string> list5 = picks;
				if (picks == null)
				{
					goto IL_0474;
				}
				object obj3 = list5._size - 3;
				int num8 = list5._size ^ 3;
				int num9 = list5._size ^ obj3;
				int num10 = num8 & num9;
				bool flag8 = num10 < 0;
				bool flag9 = (nint)obj3 < 0;
				interactable = flag9 == flag8;
			}
			ActionListPanel.Instance.SetFooterButton("action_s1_confirm", onClick, interactable);
			return;
		}
		goto IL_0474;
		IL_0474:
		throw new NullReferenceException();
	}

	private string PickNumbers(string key)
	{
		//IL_0074: Expected Obj, but got I4
		List<string> list = picks;
		bool flag = picks == null;
		int num = 0;
		string text = "";
		int num2 = 0;
		if (!flag)
		{
			object arg = default;
			while (true)
			{
				if (num2 < list._size)
				{
					if (picks == null)
					{
						break;
					}
					string text2 = picks[num];
					if (text2 == key)
					{
						object obj = num + 1;
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						string text3 = $" {arg}";
						string text4 = text + text3;
						text = text4;
						object obj2 = obj;
					}
					list = picks;
					num++;
					if (picks == null)
					{
						break;
					}
					num2 = num;
					continue;
				}
				if (text == null)
				{
					break;
				}
				if (text.Length > 0)
				{
					string text5 = text.Trim();
					return " <color=#F15262><b>" + text5 + "</b></color>";
				}
				return "";
			}
		}
		return (string)(object)new NullReferenceException();
	}

	private void Confirm()
	{
		if (!playing)
		{
			List<string> list = picks;
			if (list._size >= 3)
			{
				MonoBehaviour runner = Runner;
				_003CPlayRound_003Ed__51 obj = new _003CPlayRound_003Ed__51(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				Coroutine coroutine = runner.StartCoroutine(obj);
				routine = coroutine;
			}
		}
	}

	[IteratorStateMachine(typeof(_003CPlayRound_003Ed__51))]
	private IEnumerator PlayRound()
	{
		_003CPlayRound_003Ed__51 obj = new _003CPlayRound_003Ed__51(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private Vector2 PairDelta(string arin, string player)
	{
		//IL_00a0: Expected VT, but got Obj
		string key = arin + "|" + player;
		if (pairs != null)
		{
			if (!((Dictionary<object, Vector2>)(object)pairs).TryGetValue((object)key, out Vector2 value))
			{
				string key2 = arin + "|sm1_wait";
				if (pairs == null)
				{
					goto IL_0092;
				}
				Vector2 result = default;
				if (!((Dictionary<object, Vector2>)(object)pairs).TryGetValue((object)key2, out value))
				{
					return result;
				}
			}
			return value;
		}
		goto IL_0092;
		IL_0092:
		NullReferenceException ex = new NullReferenceException();
		return (Vector2)ex;
	}

	private static void PlayCutAnimation(string arinKey)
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
		Animation animation = skeleton2.data.FindAnimation(arinKey);
		if (animation != null)
		{
			AnimationState animationState = ((SkeletonGraphic)obj).AnimationState;
			TrackEntry trackEntry = animationState.SetAnimation(0, arinKey, loop: false);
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

	private void CheckUndress()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		bool flag;
		if (!massageState.arinBraOn)
		{
			flag = false;
		}
		else
		{
			bool flag2;
			if (nowPlayer.s < 60f)
			{
				if (nowPlayer.s < 40f)
				{
					flag = false;
					goto IL_048c;
				}
				MassageStateManager massageStateManager2 = MassageStateManager.Instance;
				MassageState massageState2 = massageStateManager2.State;
				flag2 = massageState2.orgasm < 50f;
			}
			else
			{
				MassageStateManager massageStateManager3 = MassageStateManager.Instance;
				MassageState massageState3 = massageStateManager3.State;
				flag2 = massageState3.orgasm < 30f;
			}
			flag = !flag2;
		}
		goto IL_048c;
		IL_048c:
		MassageStateManager massageStateManager4 = MassageStateManager.Instance;
		MassageState massageState4 = massageStateManager4.State;
		bool flag4;
		if (massageState4.arinPantyOn && !(nowPlayer.s < 60f))
		{
			MassageStateManager massageStateManager5 = MassageStateManager.Instance;
			MassageState massageState5 = massageStateManager5.State;
			bool flag3 = massageState5.orgasm < 60f;
			flag4 = !flag3;
		}
		else
		{
			flag4 = false;
		}
		if (!flag)
		{
			if (!flag4)
			{
				return;
			}
		}
		else
		{
			MassageStateManager massageStateManager6 = MassageStateManager.Instance;
			MassageState massageState6 = massageStateManager6.State;
			massageState6.arinBraOn = false;
			if (!flag4)
			{
				goto IL_04a8;
			}
		}
		MassageStateManager massageStateManager7 = MassageStateManager.Instance;
		MassageState massageState7 = massageStateManager7.State;
		massageState7.arinPantyOn = false;
		goto IL_04a8;
		IL_04a8:
		if ((object)SMMassage.Instance != null)
		{
			SkeletonGraphic cutSkeleton = SMMassage.Instance.CutSkeleton;
			SMMassage.Instance.ApplyBody(cutSkeleton);
			Func<bool> func = null;
		}
		UnityEngine.Object.FindFirstObjectByType<BodyPoseController>()?.ApplyUnderwear();
		TipToast instance2 = TipToast.Instance;
		if ((object)instance2 != null)
		{
			bool flag5 = !flag4;
			string key = "s1_undress_bra";
			if (!flag5)
			{
				key = "s1_undress_panty";
			}
			string text = LanguageManager.GetText(key);
			Func<bool> func2 = _003C_003Ec._003C_003E9__54_0;
			if (_003C_003Ec._003C_003E9__54_0 == null)
			{
				func2 = (_003C_003Ec._003C_003E9__54_0 = () => true);
			}
			instance2.ShowTextWhen(text, func2);
			Func<bool> func = func2;
		}
		object arg = "panties";
		if (!flag4)
		{
			arg = "bra";
		}
		MassageStateManager massageStateManager8 = MassageStateManager.Instance;
		MassageState massageState8 = massageStateManager8.State;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg2 = default;
		object arg3 = default;
		string message = $"[S1] Arin took off {arg} (orgasm {arg2:0}, S {arg3})";
		Debug.Log(message);
	}

	[IteratorStateMachine(typeof(_003CCumRoutine_003Ed__55))]
	private IEnumerator CumRoutine()
	{
		_003CCumRoutine_003Ed__55 obj = new _003CCumRoutine_003Ed__55(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CClimaxRoutine_003Ed__56))]
	private IEnumerator ClimaxRoutine()
	{
		_003CClimaxRoutine_003Ed__56 obj = new _003CClimaxRoutine_003Ed__56(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CEnd_003Ed__57))]
	private IEnumerator End()
	{
		_003CEnd_003Ed__57 obj = new _003CEnd_003Ed__57(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private void LoadTable()
	{
		//IL_011e: Expected F4, but got I4
		//IL_0127: Expected F4, but got I4
		TextAsset textAsset = Resources.Load<TextAsset>("S1Table");
		if (textAsset != null)
		{
			string text = textAsset.text;
			List<List<string>> list = LanguageManager.ParseCsv(text);
			if (list._size < 3)
			{
				return;
			}
			List<string> list2 = list[0];
			int num = 1;
			for (int num2 = 1; num2 < list2._size; num2 = num)
			{
				string text2 = list2[num];
				string text3 = text2.Trim();
				if (text3.Length > 0)
				{
					playerActions.Add(text3);
				}
				num++;
			}
			int result = 0;
			float result2 = 0f;
			float result3 = 0f;
			List<List<string>> list3 = list;
			Vector2 value = default;
			for (int i = 1; i < list3._size; i++)
			{
				List<string> list4 = list3[i];
				if (list4._size == 0)
				{
					continue;
				}
				string text4 = list4[0];
				string text5 = text4.Trim();
				if (text5.Length == 0)
				{
					continue;
				}
				int num3 = 1;
				while (num3 < list4._size && num3 < list2._size)
				{
					string text6 = list2[num3];
					string text7 = text6.Trim();
					string text8 = list4[num3];
					string text9 = text8.Trim();
					if (text5 != "cost")
					{
						string[] array = text9.Split('/');
						if (array.Length == 2)
						{
							CultureInfo invariantCulture = CultureInfo.InvariantCulture;
							if (float.TryParse(array[0], NumberStyles.Float, invariantCulture, out result3))
							{
								CultureInfo invariantCulture2 = CultureInfo.InvariantCulture;
								if (float.TryParse(array[1], NumberStyles.Float, invariantCulture2, out result2))
								{
									string key = text5 + "|" + text7;
									((Dictionary<object, Vector2>)(object)pairs)[(object)key] = value;
									num3++;
									continue;
								}
							}
						}
					}
					else if (int.TryParse(text9, out result))
					{
						((Dictionary<object, int>)(object)costs)[(object)text7] = result;
					}
					num3++;
				}
				if (text5 != "cost")
				{
					arinActions.Add(text5);
				}
				list3 = list;
			}
		}
		else
		{
			Debug.LogError("[S1] Resources/S1Table.csv not found");
		}
	}

	public S1Massage()
	{
		List<string> list = new List<string>();
		arinActions = list;
		playerActions = new List<string>();
		costs = new Dictionary<string, int>();
		pairs = new Dictionary<string, Vector2>();
		arinNext = new List<string>();
		picks = new List<string>();
	}
}
