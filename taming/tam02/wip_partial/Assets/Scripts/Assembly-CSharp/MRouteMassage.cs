using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using Debug = UnityEngine.Debug;

public class MRouteMassage : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass47_0
	{
		public Action<int, float> onActionStarted;

		public MRouteMassage _003C_003E4__this;
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass47_1
	{
		public int index;

		public MassageActionInfo info;

		public int hit;

		public bool done;

		public _003C_003Ec__DisplayClass47_0 CS_0024_003C_003E8__locals1;

		internal void _003CPlaySequence_003Eb__0(int _, float duration)
		{
			_003C_003Ec__DisplayClass47_0 obj = CS_0024_003C_003E8__locals1;
			Action<int, float> action = obj.onActionStarted;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v19 @ rcx_v3 (System.Action`2<System.Int32, System.Single>)+18] (should have been resolved before IL gen)");
			if (info != null)
			{
				_003C_003Ec__DisplayClass47_0 obj2 = CS_0024_003C_003E8__locals1;
				obj2._003C_003E4__this.ApplyAction(info, hit, duration);
			}
		}

		internal void _003CPlaySequence_003Eb__1()
		{
			done = true;
		}
	}

	[CompilerGenerated]
	private sealed class _003CPlaySequence_003Ed__47 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public Action<int, float> onActionStarted;

		public MRouteMassage _003C_003E4__this;

		private _003C_003Ec__DisplayClass47_0 _003C_003E8__1;

		public List<string> keys;

		private _003C_003Ec__DisplayClass47_1 _003C_003E8__2;

		private int _003Ci_003E5__2;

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
		public _003CPlaySequence_003Ed__47(int _003C_003E1__state)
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
			//IL_0130: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_00dc: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_00c0: Expected I4, but got I8
			//IL_00c8: Expected F4, but got VT
			//IL_01b6: Expected VT, but got I4
			//IL_011c: Expected F4, but got VT
			//IL_01d6: Expected VT, but got Ref
			//IL_0205: Expected VT, but got Ref
			//IL_006e: Expected I4, but got I8
			//IL_07e9: Expected VT, but got Obj
			//IL_05dc: Expected Obj, but got I
			//IL_07e0: Expected I4, but got Obj
			//IL_05f2: Invalid comparison between I and F4
			//IL_0600: Expected VT, but got F4
			//IL_0638: Expected VT, but got F4
			//IL_0339: Expected I4, but got I8
			//IL_0364: Expected F4, but got VT
			//IL_0392: Expected F4, but got VT
			//IL_06c8: Expected F4, but got I4
			MRouteMassage mRouteMassage = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			float num;
			Vector2 vector = default;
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
							MassageStateManager massageStateManager = MassageStateManager.Instance;
							if (!massageStateManager.State.IsRageOver)
							{
								goto IL_0646;
							}
						}
						goto IL_00a3;
					}
					_003C_003E1__state = -1;
					num = (float)vector;
					goto IL_0510;
				}
				_003C_003E1__state = -1;
				MTimingBar bar = mRouteMassage.bar;
				_003C_003Ec__DisplayClass47_1 obj3 = _003C_003E8__2;
				obj3.hit = bar.Result;
				num = (float)vector;
				goto IL_03a0;
			}
			_003C_003E1__state = -1;
			_003C_003Ec__DisplayClass47_0 obj4 = new _003C_003Ec__DisplayClass47_0();
			_003C_003E8__1 = obj4;
			_003C_003Ec__DisplayClass47_0 obj5 = _003C_003E8__1;
			obj5.onActionStarted = onActionStarted;
			_003C_003Ec__DisplayClass47_0 obj6 = _003C_003E8__1;
			obj6._003C_003E4__this = _003C_003E4__this;
			bool flag2 = mRouteMassage.bar == null;
			bool flag3 = !flag2;
			Color color = (Color)0;
			if (!flag3)
			{
				Vector2 vector2 = default;
				Color barColor = default;
				MTimingBar bar2 = MTimingBar.Create(vector2, vector2, (Color)(&barColor));
				mRouteMassage.bar = bar2;
				barColor = mRouteMassage.barColor;
				vector = vector2;
				color = (Color)(&barColor);
			}
			_003Ci_003E5__2 = 0;
			goto IL_07fc;
			IL_07fc:
			List<string> list = keys;
			bool flag6 = default;
			if (_003Ci_003E5__2 < list._size)
			{
				_003C_003Ec__DisplayClass47_1 obj7 = new _003C_003Ec__DisplayClass47_1();
				_003C_003E8__2 = obj7;
				_003C_003Ec__DisplayClass47_1 obj8 = _003C_003E8__2;
				obj8.CS_0024_003C_003E8__locals1 = _003C_003E8__1;
				MassageStateManager massageStateManager2 = MassageStateManager.Instance;
				if (!massageStateManager2.State.IsSessionOver)
				{
					_003C_003Ec__DisplayClass47_1 obj9 = _003C_003E8__2;
					obj9.index = _003Ci_003E5__2;
					_003C_003Ec__DisplayClass47_1 obj10 = _003C_003E8__2;
					string currentPosePath = mRouteMassage.body.CurrentPosePath;
					string key = keys[_003Ci_003E5__2];
					MassageActionInfo info = MassageActionTable.Find(currentPosePath, key);
					obj10.info = info;
					_003C_003Ec__DisplayClass47_1 obj11 = _003C_003E8__2;
					obj11.hit = -1;
					_003C_003Ec__DisplayClass47_1 obj12 = _003C_003E8__2;
					bool flag4 = obj12.info == null;
					num = (float)vector;
					if (!flag4)
					{
						bool flag5 = mRouteMassage.bar == null;
						num = (float)vector;
						if (!flag5)
						{
							_003C_003Ec__DisplayClass47_1 obj13 = _003C_003E8__2;
							MassageActionInfo massageActionInfo = obj13.info;
							List<MTimingBar.Zone> zones = mRouteMassage.ActionZones(massageActionInfo.level);
							IEnumerator enumerator = mRouteMassage.bar.Run(zones, mRouteMassage.needleSpeed, null, flag6 ? 1 : 0);
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 1;
							goto IL_0810;
						}
					}
					goto IL_03a0;
				}
			}
			goto IL_00a3;
			IL_03a0:
			_003C_003Ec__DisplayClass47_1 obj14 = _003C_003E8__2;
			obj14.done = false;
			List<string> list2 = new List<string>();
			string text = keys[_003Ci_003E5__2];
			int version = list2._version + 1;
			list2._version = version;
			string[] items = list2._items;
			int size = list2._size;
			if (list2._size >= items.Length)
			{
				((List<object>)(object)list2).AddWithResize((object)text);
			}
			else
			{
				int size2 = list2._size + 1;
				list2._size = size2;
				if (list2._size >= items.Length)
				{
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
				}
				items[size] = text;
			}
			Action<int, float> action = (int _, float duration) =>
			{
				_003C_003Ec__DisplayClass47_0 obj18 = _003C_003E8__2.CS_0024_003C_003E8__locals1;
				Action<int, float> action2 = obj18.onActionStarted;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v19 @ rcx_v3 (System.Action`2<System.Int32, System.Single>)+18] (should have been resolved before IL gen)");
				if (_003C_003E8__2.info != null)
				{
					_003C_003Ec__DisplayClass47_0 obj19 = _003C_003E8__2.CS_0024_003C_003E8__locals1;
					obj19._003C_003E4__this.ApplyAction(_003C_003E8__2.info, _003C_003E8__2.hit, duration);
				}
			};
			Action onFinished = () =>
			{
				_003C_003E8__2.done = true;
			};
			mRouteMassage.body.PlayActionSequence(list2, action, onFinished, flag6);
			goto IL_0510;
			IL_00a3:
			return false;
			IL_0810:
			return true;
			IL_0646:
			_003C_003E8__2 = null;
			int num2 = _003Ci_003E5__2 + 1;
			_003Ci_003E5__2 = num2;
			goto IL_07fc;
			IL_0510:
			_003C_003Ec__DisplayClass47_1 obj15 = _003C_003E8__2;
			if (obj15.done)
			{
				if (obj15.hit == 1 && obj15.info != null)
				{
					MassageActionInfo massageActionInfo2 = obj15.info;
					num = (float)massageActionInfo2.level * mRouteMassage.mGaugePerLevel;
					mRouteMassage.AddMGauge(num, 0.8f);
				}
				color = (Color)MassageStateManager.Instance;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v188 @ r8_v2 (UnityEngine.Color)+20]");
				object obj16 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v246 @ rax_v43+2C]");
				bool flag7 = 0f < 100f;
				vector = (Vector2)num;
				if (!flag7)
				{
					MassageStateManager massageStateManager3 = MassageStateManager.Instance;
					bool isSessionOver = massageStateManager3.State.IsSessionOver;
					bool flag8 = !isSessionOver;
					vector = (Vector2)num;
					if (flag8)
					{
						_003C_003Ec__DisplayClass47_1 obj17 = _003C_003E8__2;
						object part;
						if (obj17.info != null)
						{
							MassageActionInfo massageActionInfo3 = obj17.info;
							part = massageActionInfo3.part;
						}
						else
						{
							part = null;
						}
						_003C_003E2__current = new _003CRebelRoutine_003Ed__51(0)
						{
							_003C_003E1__state = 0,
							_003C_003E4__this = mRouteMassage,
							part = (string)part
						};
						_003C_003E1__state = 3;
						goto IL_0810;
					}
				}
				goto IL_0646;
			}
			_003C_003E2__current = null;
			_003C_003E1__state = 2;
			goto IL_0810;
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
	private sealed class _003CRebelRoutine_003Ed__51 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public string part;

		public MRouteMassage _003C_003E4__this;

		private RageReaction _003Crage_003E5__2;

		private int _003Cresult_003E5__3;

		private string _003Ckind_003E5__4;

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
		public _003CRebelRoutine_003Ed__51(int _003C_003E1__state)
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
			//IL_08c6: Expected I4, but got I8
			//IL_001d: Expected Obj, but got I4
			//IL_0575: Expected I4, but got I8
			//IL_09ba: Expected I4, but got Obj
			//IL_0034: Unknown result type (might be due to invalid IL or missing references)
			//IL_0039: Expected Obj, but got Unknown
			//IL_091e: Expected Obj, but got Ref
			//IL_03e6: Expected I4, but got I8
			//IL_0050: Unknown result type (might be due to invalid IL or missing references)
			//IL_0055: Expected Obj, but got Unknown
			//IL_00de: Expected I4, but got I8
			//IL_0092: Expected I4, but got I8
			//IL_0671: Expected F4, but got I4
			//IL_04ef: Expected Obj, but got Ref
			//IL_0b38: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b3d: Expected Obj, but got Unknown
			//IL_01b9: Expected F4, but got I4
			//IL_070f: Expected F4, but got I4
			//IL_0b7a: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b7f: Expected Obj, but got Unknown
			//IL_0a90: Expected Obj, but got I4
			//IL_073f: Expected VT, but got Ref
			//IL_07ae: Expected VT, but got Ref
			//IL_0226: Expected Obj, but got I4
			//IL_081e: Expected VT, but got Ref
			//IL_0250: Expected Obj, but got Ref
			//IL_0289: Expected Obj, but got Ref
			//IL_0360: Expected Obj, but got Ref
			object obj2 = default;
			object obj = (object)(&obj2);
			MRouteMassage mRouteMassage = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj3 = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj4 = obj3 - 1;
					if (!flag)
					{
						object obj5 = obj4 - 1;
						if (!flag)
						{
							if ((nint)obj5 == 1)
							{
								_003C_003E1__state = -1;
								if ((object)_003Crage_003E5__2 == null)
								{
									goto IL_09ac;
								}
								_003Crage_003E5__2.ClearLines();
							}
							goto IL_00c1;
						}
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this != null)
						{
							MassageStateManager massageStateManager = MassageStateManager.Instance;
							if ((object)MassageStateManager.Instance != null)
							{
								MassageState massageState = massageStateManager.State;
								MassageStateManager massageStateManager2 = MassageStateManager.Instance;
								if ((object)MassageStateManager.Instance != null)
								{
									MassageState massageState2 = massageStateManager2.State;
									if (massageStateManager2.State != null)
									{
										float num = ((_003Cresult_003E5__3 != 1) ? mRouteMassage.failLimitDrop : mRouteMassage.successLimitDrop);
										if (massageStateManager.State != null)
										{
											float num2 = massageState2.limit - num;
											bool flag2 = !(0f < num2);
											float limit = 0f;
											if (!flag2)
											{
												limit = num2;
											}
											massageState.limit = limit;
											float amount = ((_003Cresult_003E5__3 != 1) ? mRouteMassage.failMGauge : mRouteMassage.successMGauge);
											_003C_003E4__this.AddMGauge(amount, 0.8f);
											bool flag3 = (object)MassageGaugeUI.Instance == null;
											object obj6 = 0;
											float num3 = 0.8f;
											if (!flag3)
											{
												num3 = mRouteMassage.limitDropSeconds;
												MassageGaugeUI.Instance.RefreshAll(immediate: false, mRouteMassage.limitDropSeconds);
												obj6 = 0;
											}
											MassageStateManager massageStateManager3 = MassageStateManager.Instance;
											MassageState massageState3 = massageStateManager3.State;
											object obj7 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 103));
											_ = massageState3.limit;
											Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
											MassageStateManager massageStateManager4 = MassageStateManager.Instance;
											MassageState massageState4 = massageStateManager4.State;
											object obj8 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 119));
											_ = massageState4.mGauge;
											Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
											object arg = default;
											object arg2 = default;
											string message = $"[MRoute] Suppress: {_003Ckind_003E5__4} -> limit {arg:0.#}, M gauge {arg2:0.#}";
											Debug.Log(message);
											mRouteMassage.body.StopAnnoyed();
											bool flag4 = _003Cresult_003E5__3 != 1;
											string faceName = "Reject";
											if (!flag4)
											{
												faceName = "Flinch";
											}
											mRouteMassage.body.PlayFaceOnceThenIdle(faceName);
											_003Crage_003E5__2.ClearLines();
											int num4 = UnityEngine.Random.Range(1, 3);
											object obj9 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 127));
											Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
											object arg3 = default;
											string key = $"mr_suppress_{_003Ckind_003E5__4}_reply_{arg3}";
											_003Crage_003E5__2.ShowArinLine(key);
											IEnumerator enumerator = _003Crage_003E5__2.WaitLine();
											_003C_003E2__current = enumerator;
											_003C_003E1__state = 4;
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
							MTimingBar bar = mRouteMassage.bar;
							if ((object)mRouteMassage.bar != null)
							{
								int num5 = (_003Cresult_003E5__3 = ((bar.Result >= 0) ? bar.Result : 0));
								string text;
								if (num5 == 1)
								{
									text = "proper";
								}
								else
								{
									bool flag5 = num5 != 2;
									text = "weak";
									if (!flag5)
									{
										text = "harsh";
									}
								}
								_003Ckind_003E5__4 = text;
								_003Crage_003E5__2.ClearLines();
								int num6 = UnityEngine.Random.Range(1, 3);
								object obj10 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 103));
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								object arg4 = default;
								string key2 = $"mr_suppress_{_003Ckind_003E5__4}_{arg4}";
								_003Crage_003E5__2.ShowPlayerLine(key2);
								IEnumerator enumerator2 = _003Crage_003E5__2.WaitLine();
								_003C_003E2__current = enumerator2;
								_003C_003E1__state = 3;
								return true;
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						MassageStateManager massageStateManager5 = MassageStateManager.Instance;
						if ((object)MassageStateManager.Instance != null && massageStateManager5.State != null)
						{
							if (massageStateManager5.State.IsRageOver)
							{
								goto IL_00c1;
							}
							MassageState state = _003C_003E4__this.State;
							if (state != null)
							{
								float num7 = state.arousal / 100f;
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
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (MRouteMassage)+98]");
								object obj11 = 0 - mRouteMassage.properWidth;
								float num8 = (float)obj11 * num7;
								float num9 = num8 + (float)mRouteMassage.properWidth;
								DataManager instance = DataManager.instance;
								if ((object)DataManager.instance != null)
								{
									PlayerData nowPlayer = instance.nowPlayer;
									if (instance.nowPlayer != null)
									{
										float num10 = nowPlayer.m / 100f;
										if (!(0f > num10))
										{
											if (num10 > 1f)
											{
												num10 = 1f;
											}
										}
										else
										{
											num10 = 0f;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (MRouteMassage)+A0]");
										object obj12 = 0 - mRouteMassage.harshShare;
										float num11 = 1f - num9;
										float num12 = (float)obj12 * num10;
										float num13 = num12 + (float)mRouteMassage.harshShare;
										float num14 = num13 * num11;
										float num15 = num11 - num14;
										List<MTimingBar.Zone> list = new List<MTimingBar.Zone>();
										_ = 0;
										_ = 0;
										_ = mRouteMassage.weakColor;
										if (list != null)
										{
											MTimingBar.Zone item = (MTimingBar.Zone)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73));
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-69]");
											_ = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-59]");
											_ = 0;
											list.Add(item);
											_ = 0;
											_ = 0;
											float num16 = num15 + num9;
											_ = mRouteMassage.properColor;
											MTimingBar.Zone item2 = (MTimingBar.Zone)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73));
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-69]");
											_ = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-59]");
											_ = 0;
											list.Add(item2);
											float num17 = num15 + num9;
											_ = 0;
											_ = 0;
											_ = 1065353216;
											_ = mRouteMassage.harshColor;
											MTimingBar.Zone item3 = (MTimingBar.Zone)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73));
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-69]");
											_ = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-59]");
											_ = 0;
											list.Add(item3);
											if ((object)mRouteMassage.bar != null)
											{
												float speedVariance = default;
												IEnumerator enumerator3 = mRouteMassage.bar.Run(list, mRouteMassage.suppressNeedleSpeed, "mr_suppress_title", speedVariance);
												_003C_003E2__current = enumerator3;
												_003C_003E1__state = 2;
												return true;
											}
										}
									}
								}
							}
						}
					}
				}
				goto IL_09ac;
			}
			_003C_003E1__state = -1;
			_003Crage_003E5__2 = RageReaction.Instance;
			if (!(_003Crage_003E5__2 != null))
			{
				goto IL_00c1;
			}
			string massageContext = RageReaction.GetMassageContext(part);
			int num18 = UnityEngine.Random.Range(1, 3);
			object obj13 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 103));
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg5 = default;
			string lineKey = $"mr_rebel_{arg5}";
			IEnumerator enumerator4 = _003Crage_003E5__2.PlayAngry(massageContext, lineKey);
			_003C_003E2__current = enumerator4;
			_003C_003E1__state = 1;
			return true;
			IL_09ac:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_00c1:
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

	[Header("Bar")]
	[SerializeField]
	private Vector2 barSize = (Vector2)1144258560;

	[Tooltip("Bar position from the screen center")]
	[SerializeField]
	private Vector2 barOffset;

	[Tooltip("Needle speed in bar widths per second")]
	[SerializeField]
	private float needleSpeed;

	[Tooltip("Each pass the needle speed changes randomly by up to this ratio (0.25 = +-25%)")]
	[Range(0f, 0.8f)]
	[SerializeField]
	private float needleSpeedVariance;

	[SerializeField]
	private Color barColor;

	[SerializeField]
	private Color limitZoneColor;

	[SerializeField]
	private Color mZoneColor;

	[Header("Zone Sizes (0~1 of the bar)")]
	[Tooltip("Limit zone width at action level 1 / level 10")]
	[SerializeField]
	private Vector2 limitZoneWidth;

	[Tooltip("M zone width at arousal 0 / arousal 100")]
	[SerializeField]
	private Vector2 mZoneWidth;

	[Header("Limit")]
	[Tooltip("Actions up to this level don't raise the limit")]
	[SerializeField]
	private int limitFreeLevel;

	[Tooltip("Limit gained per level above the free level")]
	[SerializeField]
	private float limitPerLevel;

	[Tooltip("Limit lowered when a non-raising action hits the limit zone")]
	[SerializeField]
	private float limitZoneRelief;

	[Tooltip("Limit gain multiplier when a raising action hits the limit zone")]
	[Range(0f, 1f)]
	[SerializeField]
	private float limitZoneMultiplier;

	[Header("M Gauge")]
	[Tooltip("M gauge gained per action level on an M zone hit")]
	[SerializeField]
	private float mGaugePerLevel;

	[Tooltip("M value (%) gained each time the M gauge fills up")]
	[SerializeField]
	private float mPerFullGauge;

	[Header("Suppress (limit 100)")]
	[SerializeField]
	private float suppressNeedleSpeed;

	[Tooltip("'Just right' width at arousal 0 / arousal 100")]
	[SerializeField]
	private Vector2 properWidth;

	[Tooltip("Share of the rest that is 'too harsh' at M 0 / M 100 (the remaining share is 'not scary')")]
	[SerializeField]
	private Vector2 harshShare;

	[SerializeField]
	private float successLimitDrop;

	[SerializeField]
	private float successMGauge;

	[SerializeField]
	private float failLimitDrop;

	[SerializeField]
	private float failMGauge;

	[Tooltip("Seconds the limit gauge takes to drop after the suppress bar")]
	[SerializeField]
	private float limitDropSeconds;

	[SerializeField]
	private Color weakColor;

	[SerializeField]
	private Color properColor;

	[SerializeField]
	private Color harshColor;

	private const int LimitZone = 0;

	private const int MZone = 1;

	private const int Weak = 0;

	private const int Proper = 1;

	private const int Harsh = 2;

	private bool? isOn;

	private MTimingBar bar;

	private BodyPoseController body;

	private UIManager uiManager;

	public static MRouteMassage Instance { get; private set; }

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
					object obj2 = -2;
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
						object obj3 = nowPlayer.smChoice - 2;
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
		bool? flag4 = (bool?)(object)(this + 232);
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
		}
	}

	[IteratorStateMachine(typeof(_003CPlaySequence_003Ed__47))]
	public IEnumerator PlaySequence(List<string> keys, Action<int, float> onActionStarted)
	{
		_003CPlaySequence_003Ed__47 obj = new _003CPlaySequence_003Ed__47(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.keys = keys;
		obj.onActionStarted = onActionStarted;
		return obj;
	}

	private List<MTimingBar.Zone> ActionZones(int level)
	{
		//IL_0013: Unknown result type (might be due to invalid IL or missing references)
		//IL_0018: Expected Obj, but got Unknown
		//IL_03f3: Expected Obj, but got I4
		//IL_006d: Expected F4, but got I4
		//IL_0433: Unknown result type (might be due to invalid IL or missing references)
		//IL_0438: Expected Obj, but got Unknown
		//IL_00ee: Expected F4, but got I4
		//IL_046f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0474: Expected Obj, but got Unknown
		//IL_014a: Expected Obj, but got I
		//IL_01e2: Expected Obj, but got I
		//IL_019e: Unknown result type (might be due to invalid IL or missing references)
		//IL_01a3: Expected VT, but got Unknown
		//IL_0246: Expected Obj, but got I
		//IL_02bc: Expected Obj, but got I
		//IL_034f: Expected Obj, but got I
		//IL_0310: Unknown result type (might be due to invalid IL or missing references)
		//IL_0315: Expected VT, but got Unknown
		//IL_03b3: Expected Obj, but got I
		object obj2 = default;
		object obj = obj2 - 95;
		object obj3 = level - 1;
		float num = (float)obj3 / 9f;
		if (!(0f > num))
		{
			if (num > 1f)
			{
				num = 1f;
			}
		}
		else
		{
			num = 0f;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MRouteMassage)+6C]");
		object obj4 = 0 - limitZoneWidth;
		float num2 = (float)obj4 * num;
		float num3 = num2 + (float)limitZoneWidth;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		float num4 = massageState.arousal / 100f;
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
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MRouteMassage)+74]");
		object obj5 = 0 - mZoneWidth;
		float maxInclusive = 0.45f - num3;
		float num5 = (float)obj5 * num4;
		float num6 = num5 + (float)mZoneWidth;
		float num7 = UnityEngine.Random.Range(0.05f, maxInclusive);
		float maxInclusive2 = 0.95f - num6;
		float num8 = UnityEngine.Random.Range(0.55f, maxInclusive2);
		List<MTimingBar.Zone> list = new List<MTimingBar.Zone>();
		float num9 = num7 + num3;
		_ = limitZoneColor;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+1C]");
		_ = (nint)0 + (nint)1;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+10]");
		object obj6 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-51]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-41]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+18]");
		nint num10 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v180 @ rcx_v10+18]");
		if (num10 >= 0)
		{
			MTimingBar.Zone item = (MTimingBar.Zone)(obj - 25);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-29]");
			_ = 0;
			list.AddWithResize(item);
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+18]");
			object obj7 = (nint)0 + (nint)1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-59]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-55]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+18]");
			nint num11 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v180 @ rcx_v10+18]");
			if (num11 >= 0)
			{
				goto IL_04e6;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+18]");
			object obj8 = (nint)0 + (nint)1;
			object obj9 = obj8 << 5;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-39]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-29]");
			_ = 0;
		}
		float num12 = num8 + num6;
		_ = mZoneColor;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+1C]");
		_ = (nint)0 + (nint)1;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+10]");
		object obj10 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-51]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-41]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+18]");
		nint num13 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v181 @ rcx_v13+18]");
		if (num13 >= 0)
		{
			MTimingBar.Zone item2 = (MTimingBar.Zone)(obj - 25);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-29]");
			_ = 0;
			list.AddWithResize(item2);
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+18]");
			object obj11 = (nint)0 + (nint)1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-59]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-55]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+18]");
			nint num14 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v181 @ rcx_v13+18]");
			if (num14 >= 0)
			{
				goto IL_04e6;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rax_v11 (System.Collections.Generic.List`1<MTimingBar+Zone>)+18]");
			object obj12 = (nint)0 + (nint)1;
			object obj13 = obj12 << 5;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-39]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-29]");
			_ = 0;
		}
		return list;
		IL_04e6:
		return (List<MTimingBar.Zone>)(object)new IndexOutOfRangeException();
	}

	private void ApplyAction(MassageActionInfo info, int hit, float duration)
	{
		//IL_0019: Expected Obj, but got I4
		//IL_0022: Expected Obj, but got I4
		//IL_04bb: Unknown result type (might be due to invalid IL or missing references)
		//IL_04c0: Expected Obj, but got Unknown
		//IL_0625: Expected I4, but got Obj
		//IL_009a: Expected Obj, but got I
		//IL_0080: Unknown result type (might be due to invalid IL or missing references)
		//IL_0085: Expected Obj, but got Unknown
		//IL_006c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0071: Expected Obj, but got Unknown
		//IL_0134: Expected F4, but got I4
		//IL_017b: Expected I, but got Obj
		//IL_01ed: Expected I, but got Obj
		//IL_01fd: Expected Obj, but got I
		//IL_02b8: Expected I, but got Obj
		//IL_02c8: Expected Obj, but got I
		//IL_034d: Expected I, but got Obj
		//IL_035d: Expected Obj, but got I
		//IL_0401: Expected I, but got Obj
		//IL_0411: Expected Obj, but got I
		MassageActionInfo massageActionInfo = default;
		bool flag = (nint)massageActionInfo < 0;
		object obj = massageActionInfo.level - limitFreeLevel;
		object obj2 = 0;
		if (!flag)
		{
			obj2 = obj;
		}
		object obj3 = obj2 * limitPerLevel;
		int num = default;
		if (num == 0)
		{
			if (0 >= (nint)obj3)
			{
				float num2 = limitZoneRelief;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
				obj3 = num2 ^ 0;
			}
			else
			{
				obj3 *= limitZoneMultiplier;
			}
		}
		int num3 = (int)MassageStateManager.Instance;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v638 @ r8_v1 (System.Int32)+20]");
		object obj4 = 0;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		float num4 = (float)obj3 + massageState.limit;
		float num5;
		if (!(0f > num4))
		{
			bool flag2 = !(num4 > 100f);
			num5 = 100f;
			if (!flag2)
			{
				num5 = 100f;
				num4 = 100f;
			}
		}
		else
		{
			float num6 = default;
			num5 = num6;
			num4 = 0f;
		}
		object[] array = new object[5];
		if (massageActionInfo.key != null)
		{
			nint num7 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj5 = default;
			if (obj5 == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj6 = default;
				throw obj6;
			}
		}
		array[0] = massageActionInfo.key;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj7 = default;
		float num9;
		if (obj7 != null)
		{
			nint num8 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v698 @ rdx_v41 (Il2CppClass<System.Object[]>)+40]");
			object obj8 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj9 = default;
			bool flag3 = obj9 == null;
			float num6 = num5;
			num9 = num4;
			object obj10 = obj7;
			if (flag3)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj11 = default;
				throw obj11;
			}
		}
		array[1] = obj7;
		object obj12;
		if (num == 0)
		{
			obj12 = "limit";
		}
		else
		{
			bool flag4 = num == 1;
			obj12 = "M";
			if (!flag4)
			{
				obj12 = "none";
			}
		}
		if (obj12 != null)
		{
			nint num10 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v851 @ rdx_v39 (Il2CppClass<System.Object[]>)+40]");
			object obj13 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj14 = default;
			bool flag5 = obj14 == null;
			float num6 = num5;
			num9 = num4;
			object obj15 = obj12;
			if (flag5)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj16 = default;
				throw obj16;
			}
		}
		array[2] = obj12;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj17 = default;
		if (obj17 != null)
		{
			nint num11 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v880 @ rdx_v37 (Il2CppClass<System.Object[]>)+40]");
			object obj18 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj19 = default;
			bool flag6 = obj19 == null;
			float num6 = num5;
			num9 = num4;
			object obj20 = obj17;
			if (flag6)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj21 = default;
				throw obj21;
			}
		}
		array[3] = obj17;
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2.State;
		num9 = massageState2.limit;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj22 = default;
		if (obj22 != null)
		{
			nint num12 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v923 @ rdx_v35 (Il2CppClass<System.Object[]>)+40]");
			object obj23 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj24 = default;
			bool flag7 = obj24 == null;
			float num6 = num5;
			object obj25 = obj22;
			if (flag7)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj26 = default;
				throw obj26;
			}
		}
		array[4] = obj22;
		string message = string.Format("[MRoute] {0} (Lv{1}) hit={2} limit {3:+0.#;-0.#;0} -> {4:0.#}", array);
		Debug.Log(message);
		if ((object)MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll(immediate: false, duration);
		}
	}

	private void AddMGauge(float amount, float duration)
	{
		//IL_006d: Expected F4, but got I4
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2.State;
		MassageStateManager massageStateManager3 = MassageStateManager.Instance;
		MassageState massageState3 = massageStateManager3.State;
		float num = amount + massageState3.mGauge;
		bool flag = 0f > num;
		float mGauge = 0f;
		if (!flag)
		{
			mGauge = num;
		}
		massageState2.mGauge = mGauge;
		while (true)
		{
			MassageStateManager massageStateManager4 = MassageStateManager.Instance;
			MassageState massageState4 = massageStateManager4.State;
			if (massageState4.mGauge < 100f)
			{
				break;
			}
			MassageStateManager massageStateManager5 = MassageStateManager.Instance;
			MassageState massageState5 = massageStateManager5.State;
			float mGauge2 = massageState5.mGauge - 100f;
			massageState5.mGauge = mGauge2;
			DataManager instance = DataManager.instance;
			instance.nowPlayer.AddM(mPerFullGauge);
		}
		if ((object)MassageGaugeUI.Instance == null)
		{
			return;
		}
		Action action = () =>
		{
			if ((object)uiManager != null)
			{
				uiManager.UpdateSM();
			}
		};
		float duration2 = default;
		Action onLevelUp = default;
		MassageGaugeUI.Instance.AnimateLevelGauge(isM: true, massageState.mGauge, amount, duration2, onLevelUp);
	}

	[IteratorStateMachine(typeof(_003CRebelRoutine_003Ed__51))]
	private IEnumerator RebelRoutine(string part)
	{
		_003CRebelRoutine_003Ed__51 obj = new _003CRebelRoutine_003Ed__51(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.part = part;
		return obj;
	}

	public MRouteMassage()
	{
		//IL_000b: Expected VT, but got I4
		//IL_0024: Expected I, but got Obj
		//IL_00a9: Expected VT, but got I4
		//IL_00ba: Expected VT, but got I4
		//IL_0118: Expected VT, but got I4
		//IL_0133: Expected VT, but got I4
		_ = 1111490560;
		nint num = (nint)typeof(Vector2);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v31 @ rax_v2 (Il2CppClass<UnityEngine.Vector2>)+B8]");
		nint num2 = 0;
		barOffset = Vector2.zero;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rcx_v2 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
		_ = 0;
		_ = 3860273694L;
		needleSpeed = 1.1f;
		needleSpeedVariance = 0.25f;
		_ = 4291850295L;
		Color color = default;
		barColor = color;
		_ = 4285157608L;
		limitZoneColor = color;
		_ = 4287269514L;
		limitZoneWidth = (Vector2)1050253722;
		_ = 1034147594;
		mZoneWidth = (Vector2)1034147594;
		_ = 1050253722;
		limitFreeLevel = 2;
		limitPerLevel = 4f;
		limitZoneRelief = 8f;
		limitZoneMultiplier = 0.25f;
		mGaugePerLevel = 2f;
		mPerFullGauge = 1f;
		suppressNeedleSpeed = 1.4f;
		properWidth = (Vector2)1041865114;
		_ = 1053609165;
		mZoneColor = color;
		harshShare = (Vector2)1050253722;
		_ = 1060320051;
		successLimitDrop = 60f;
		successMGauge = 30f;
		failLimitDrop = 25f;
		failMGauge = -15f;
		limitDropSeconds = 1.5f;
		_ = 4286235228L;
		weakColor = color;
		_ = 4284700389L;
		properColor = color;
		harshColor = color;
	}
}
