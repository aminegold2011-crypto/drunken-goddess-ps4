using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public class LockerCutscene : MonoBehaviour
	{
		private enum State
		{
			Hidden = 0,
			Busy = 1,
			Cut1 = 2,
			Cut2 = 3
		}

		[CompilerGenerated]
		private sealed class _003CClearedRoutine_003Ed__45 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

			private string _003Cnext_003E5__2;

			private int _003Ci_003E5__3;

			private float _003Ct_003E5__4;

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
			public _003CClearedRoutine_003Ed__45(int _003C_003E1__state)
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v59 @ rdx_v1+4B2DD8+v31 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v62 @ rcx_v3 (should have been resolved before IL gen)");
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
		private sealed class _003CCloseRoutine_003Ed__39 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

			private float _003Ct_003E5__2;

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
			public _003CCloseRoutine_003Ed__39(int _003C_003E1__state)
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
				//IL_00b7: Expected I4, but got I8
				//IL_0215: Expected I4, but got Obj
				//IL_0081: Expected F4, but got I4
				LockerCutscene lockerCutscene = _003C_003E4__this;
				float num;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0207;
					}
					lockerCutscene._state = State.Busy;
					_003C_003E4__this.SetBlocked(blocked: true);
					num = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01f9;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0207;
					}
					float num2 = deltaTime / lockerCutscene.openTime;
					num = num2 + _003Ct_003E5__2;
				}
				_003Ct_003E5__2 = num;
				if (1f > num)
				{
					if ((object)lockerCutscene.root != null)
					{
						float alpha = 1f - num;
						lockerCutscene.root.alpha = alpha;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)lockerCutscene.root != null)
				{
					lockerCutscene.root.alpha = 0f;
					lockerCutscene._state = State.Hidden;
					GameObject gameObject = _003C_003E4__this.gameObject;
					if ((object)gameObject != null)
					{
						gameObject.SetActive(value: false);
						goto IL_01f9;
					}
				}
				goto IL_0207;
				IL_0207:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01f9:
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
		private sealed class _003CCut1To2Routine_003Ed__42 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

			private RectTransform _003Ct1_003E5__2;

			private RectTransform _003Ct2_003E5__3;

			private float _003Ct_003E5__4;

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
			public _003CCut1To2Routine_003Ed__42(int _003C_003E1__state)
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
				//IL_03a8: Expected I4, but got I8
				//IL_009f: Expected Obj, but got I4
				//IL_045c: Expected F4, but got I4
				//IL_087e: Expected Obj, but got I4
				//IL_019a: Expected Obj, but got I4
				//IL_08a4: Expected Obj, but got I4
				//IL_06b9: Expected F4, but got VT
				//IL_06c8: Expected VT, but got Ref
				//IL_09d4: Expected I, but got Obj
				//IL_0652: Expected F4, but got I4
				//IL_065b: Expected Obj, but got I4
				//IL_04c9: Expected F4, but got I4
				//IL_08e6: Expected Obj, but got I4
				//IL_06f3: Expected Obj, but got I4
				//IL_0a0b: Expected F4, but got VT
				//IL_0a64: Expected Obj, but got I4
				//IL_0a6c: Expected Obj, but got I
				//IL_0295: Expected Obj, but got I4
				//IL_068d: Expected F4, but got I4
				//IL_0696: Expected Obj, but got I4
				//IL_072b: Expected Obj, but got I4
				//IL_04dd: Expected VT, but got Ref
				//IL_0502: Expected Obj, but got I4
				//IL_090c: Expected Obj, but got I4
				//IL_02e0: Expected F4, but got I4
				//IL_02e9: Expected Obj, but got I4
				//IL_07f5: Expected VT, but got Ref
				//IL_032e: Expected F4, but got I4
				//IL_0337: Expected Obj, but got I4
				//IL_0791: Expected Obj, but got I4
				//IL_0a88: Expected I, but got Obj
				//IL_056b: Expected F4, but got I4
				//IL_0369: Expected F4, but got I4
				//IL_0372: Expected Obj, but got I4
				//IL_07cc: Expected Obj, but got I4
				//IL_0abf: Expected F4, but got VT
				//IL_0b2f: Expected Obj, but got I4
				//IL_0b37: Expected Obj, but got I
				//IL_057f: Expected VT, but got Ref
				LockerCutscene lockerCutscene = _003C_003E4__this;
				_003CCut1To2Routine_003Ed__42 obj;
				Transform transform4;
				Transform transform5 = default;
				Transform typeFromHandle;
				NullReferenceException ex;
				_003CCut1To2Routine_003Ed__42 typeFromHandle2;
				float num;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					bool flag = (object)_003C_003E4__this == null;
					obj = this;
					if (!flag)
					{
						lockerCutscene._state = State.Busy;
						_003C_003E4__this.SetBlocked(blocked: true);
						SetVisible(lockerCutscene.locker1Hover, on: false);
						_003C_003E4__this.Play(lockerCutscene.doorOpenSfx);
						bool flag2 = (object)lockerCutscene.cut1 == null;
						object obj2 = 0;
						obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut1;
						if (!flag2)
						{
							Transform transform = lockerCutscene.cut1.transform;
							if ((object)transform == null)
							{
								_003Ct1_003E5__2 = (RectTransform)transform;
							}
							else
							{
								bool flag3 = (object)transform.GetType() != typeof(RectTransform);
								Transform transform2 = null;
								if (!flag3)
								{
									transform2 = transform;
								}
								bool flag4 = (object)transform2 == null;
								typeFromHandle = (Transform)(object)typeof(RectTransform);
								obj2 = 0;
								if (flag4)
								{
									goto IL_0b92;
								}
								_003Ct1_003E5__2 = (RectTransform)transform2;
								bool flag5 = (object)transform.GetType() != typeof(RectTransform);
								Transform transform3 = null;
								if (!flag5)
								{
									transform3 = transform;
								}
								bool flag6 = (object)transform3 == null;
								obj2 = 0;
								transform4 = (Transform)(object)typeof(RectTransform);
								if (flag6)
								{
									goto IL_0ba1;
								}
							}
							bool flag7 = (object)lockerCutscene.cut2 == null;
							obj2 = 0;
							obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut2;
							if (!flag7)
							{
								transform5 = lockerCutscene.cut2.transform;
								if ((object)transform5 == null)
								{
									_003Ct2_003E5__3 = (RectTransform)transform5;
								}
								else
								{
									bool flag8 = (object)transform5.GetType() != typeof(RectTransform);
									Transform transform6 = null;
									if (!flag8)
									{
										transform6 = transform5;
									}
									bool flag9 = (object)transform6 == null;
									typeFromHandle2 = (_003CCut1To2Routine_003Ed__42)(object)typeof(RectTransform);
									obj2 = 0;
									if (flag9)
									{
										goto IL_0bb9;
									}
									_003Ct2_003E5__3 = (RectTransform)transform6;
									bool flag10 = (object)transform5.GetType() != typeof(RectTransform);
									Transform transform7 = null;
									if (!flag10)
									{
										transform7 = transform5;
									}
									bool flag11 = (object)transform7 == null;
									obj2 = 0;
									ex = (NullReferenceException)(object)transform5;
									obj = (_003CCut1To2Routine_003Ed__42)(object)typeof(RectTransform);
									if (flag11)
									{
										goto IL_0bd1;
									}
								}
								bool flag12 = (object)lockerCutscene.cut2 == null;
								obj2 = 0;
								obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut2;
								if (!flag12)
								{
									lockerCutscene.cut2.alpha = 0f;
									bool flag13 = (object)lockerCutscene.cut2 == null;
									num = 0f;
									obj2 = 0;
									obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut2;
									if (!flag13)
									{
										GameObject gameObject = lockerCutscene.cut2.gameObject;
										bool flag14 = (object)gameObject == null;
										num = 0f;
										obj2 = 0;
										obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut2;
										if (!flag14)
										{
											gameObject.SetActive(value: true);
											num = 0f;
											obj2 = 0;
											goto IL_0930;
										}
									}
								}
							}
						}
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_095a;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					bool flag15 = (object)_003C_003E4__this == null;
					num = deltaTime;
					obj = null;
					if (!flag15)
					{
						float num2 = deltaTime / lockerCutscene.cut1To2Time;
						num = num2 + _003Ct_003E5__4;
						goto IL_0930;
					}
				}
				goto IL_081d;
				IL_095a:
				return false;
				IL_0bb9:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				transform4 = transform5;
				goto IL_0ba1;
				IL_0ba1:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				typeFromHandle = transform4;
				goto IL_0b92;
				IL_07d9:
				GameObject gameObject2;
				obj = (_003CCut1To2Routine_003Ed__42)(object)gameObject2;
				if ((object)_003Ct2_003E5__3 == null)
				{
					goto IL_081d;
				}
				float num3 = default;
				_003Ct2_003E5__3.localScale = (Vector3)(&num3);
				_003C_003E4__this.SetBlocked(blocked: false);
				lockerCutscene._state = State.Cut2;
				goto IL_095a;
				IL_0b92:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				bool result = default;
				return result;
				IL_081d:
				ex = new NullReferenceException();
				goto IL_0bd1;
				IL_06a3:
				GameObject gameObject3;
				obj = (_003CCut1To2Routine_003Ed__42)(object)gameObject3;
				if ((object)_003Ct1_003E5__2 != null)
				{
					float deltaTime = (float)Vector3.one;
					_003Ct1_003E5__2.localScale = (Vector3)(&num3);
					bool flag16 = lockerCutscene.cut2;
					bool flag17 = !flag16;
					object obj2 = 0;
					gameObject2 = (GameObject)(object)lockerCutscene.cut2;
					if (flag17)
					{
						goto IL_07d9;
					}
					bool flag18 = (object)lockerCutscene.cut2 == null;
					obj2 = 0;
					obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut2;
					if (!flag18)
					{
						lockerCutscene.cut2.alpha = 1f;
						GameObject gameObject4 = lockerCutscene.cut2.gameObject;
						bool flag19 = (object)gameObject4 == null;
						num = 1f;
						obj2 = 0;
						obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut2;
						if (!flag19)
						{
							gameObject4.SetActive(value: true);
							num = 1f;
							obj2 = 0;
							gameObject2 = gameObject4;
							goto IL_07d9;
						}
					}
				}
				goto IL_081d;
				IL_0bd1:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				typeFromHandle2 = obj;
				goto IL_0bb9;
				IL_0930:
				_003Ct_003E5__4 = num;
				if (1f > num)
				{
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
					float num4 = 1f - num;
					float deltaTime = num4 * num4;
					float num5 = 1f - deltaTime;
					bool flag20 = (object)lockerCutscene.cut1 == null;
					obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut1;
					if (!flag20)
					{
						float alpha = 1f - num5;
						lockerCutscene.cut1.alpha = alpha;
						nint num6 = (nint)typeof(Vector3);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v184 @ rax_v48 (Il2CppClass<UnityEngine.Vector3>)+B8]");
						nint num7 = 0;
						float num8;
						if (0f > num5)
						{
							num8 = 0f;
						}
						else
						{
							num8 = ((num5 > 1f) ? 1f : num5);
						}
						deltaTime = (float)Vector3.one;
						float num9 = num8 * 0.120000005f;
						num = num9 + 1f;
						float num10 = (float)Vector3.one * num;
						float num12 = default;
						float num11 = num12 * num;
						bool flag21 = (object)_003Ct1_003E5__2 == null;
						object obj2 = 0;
						obj = (_003CCut1To2Routine_003Ed__42)num7;
						if (!flag21)
						{
							_003Ct1_003E5__2.localScale = (Vector3)(&num3);
							bool flag22 = (object)lockerCutscene.cut2 == null;
							num10 = num12;
							obj2 = 0;
							obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut2;
							if (!flag22)
							{
								lockerCutscene.cut2.alpha = num5;
								nint num13 = (nint)typeof(Vector3);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v185 @ rax_v52 (Il2CppClass<UnityEngine.Vector3>)+B8]");
								nint num14 = 0;
								if (!(0f > num5))
								{
									if (num5 > 1f)
									{
										num5 = 1f;
									}
								}
								else
								{
									num5 = 0f;
								}
								deltaTime = (float)Vector3.one;
								float num15 = num5 * -0.059999943f;
								float num16 = num15 + 1.06f;
								num11 = (float)Vector3.one * num16;
								num = num12 * num16;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v201 @ rcx_v42 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
								num10 = 0f * num16;
								bool flag23 = (object)_003Ct2_003E5__3 == null;
								obj2 = 0;
								obj = (_003CCut1To2Routine_003Ed__42)num14;
								if (!flag23)
								{
									_003Ct2_003E5__3.localScale = (Vector3)(&num3);
									_003C_003E2__current = null;
									_003C_003E1__state = 1;
									return true;
								}
							}
						}
					}
				}
				else
				{
					bool flag24 = lockerCutscene.cut1;
					bool flag25 = !flag24;
					gameObject3 = (GameObject)(object)lockerCutscene.cut1;
					if (flag25)
					{
						goto IL_06a3;
					}
					bool flag26 = (object)lockerCutscene.cut1 == null;
					obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut1;
					if (!flag26)
					{
						lockerCutscene.cut1.alpha = 0f;
						GameObject gameObject5 = lockerCutscene.cut1.gameObject;
						bool flag27 = (object)gameObject5 == null;
						num = 0f;
						object obj2 = 0;
						obj = (_003CCut1To2Routine_003Ed__42)(object)lockerCutscene.cut1;
						if (!flag27)
						{
							gameObject5.SetActive(value: false);
							num = 0f;
							obj2 = 0;
							gameObject3 = gameObject5;
							goto IL_06a3;
						}
					}
				}
				goto IL_081d;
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
		private sealed class _003CEnterMinigameRoutine_003Ed__43 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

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
			public _003CEnterMinigameRoutine_003Ed__43(int _003C_003E1__state)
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
				//IL_0132: Expected I4, but got I8
				//IL_017d: Expected I4, but got Obj
				LockerCutscene lockerCutscene = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						lockerCutscene._state = State.Busy;
						_003C_003E4__this.SetBlocked(blocked: true);
						SetVisible(lockerCutscene.ventHover, on: false);
						if (!(DataManager.instance != null))
						{
							goto IL_01ae;
						}
						DataManager instance = DataManager.instance;
						if ((object)DataManager.instance != null)
						{
							PlayerData nowPlayer = instance.nowPlayer;
							if (instance.nowPlayer != null)
							{
								int lockerPlayCount = nowPlayer.lockerPlayCount + 1;
								nowPlayer.lockerPlayCount = lockerPlayCount;
								nowPlayer.lockerPlayedDay = nowPlayer.daysSinceArinArrived;
								goto IL_01ae;
							}
						}
					}
					goto IL_016f;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_016f;
					}
					SceneManager.LoadScene(lockerCutscene.minigameScene);
				}
				return false;
				IL_016f:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01ae:
				IEnumerator enumerator = _003C_003E4__this.FadeTo(1f, lockerCutscene.enterFadeTime);
				_003C_003E2__current = enumerator;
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
		private sealed class _003CFadeTo_003Ed__48 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

			public float target;

			public float time;

			private float _003Cstart_003E5__2;

			private float _003Ct_003E5__3;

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
			public _003CFadeTo_003Ed__48(int _003C_003E1__state)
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
				//IL_022a: Expected I4, but got Obj
				//IL_017d: Expected F4, but got I4
				//IL_00af: Expected F4, but got I4
				LockerCutscene lockerCutscene = _003C_003E4__this;
				float num;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						if (!lockerCutscene.fade)
						{
							goto IL_0216;
						}
						if ((object)lockerCutscene.fade != null)
						{
							_003Cstart_003E5__2 = lockerCutscene.fade.color.a;
							num = 0f;
							goto IL_0256;
						}
					}
					goto IL_021c;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0216;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				bool flag = !(0.01f < time);
				float num2 = 0.01f;
				if (!flag)
				{
					num2 = time;
				}
				float num3 = deltaTime / num2;
				num = num3 + _003Ct_003E5__3;
				goto IL_0256;
				IL_0216:
				return false;
				IL_0256:
				_003Ct_003E5__3 = num;
				if (1f > num)
				{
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
					if ((object)_003C_003E4__this != null)
					{
						float num4 = target - _003Cstart_003E5__2;
						float num5 = num4 * num;
						float fade = num5 + _003Cstart_003E5__2;
						_003C_003E4__this.SetFade(fade);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)_003C_003E4__this != null)
				{
					_003C_003E4__this.SetFade(target);
					goto IL_0216;
				}
				goto IL_021c;
				IL_021c:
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
		private sealed class _003COpenRoutine_003Ed__36 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

			private Vector2 _003Chome_003E5__2;

			private float _003Ct_003E5__3;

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
			public _003COpenRoutine_003Ed__36(int _003C_003E1__state)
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
				//IL_005e: Expected I4, but got I8
				//IL_0338: Expected I4, but got I8
				//IL_04a8: Expected I, but got Obj
				//IL_043f: Expected I, but got Obj
				//IL_0470: Expected F4, but got I4
				//IL_0427: Expected I4, but got Obj
				LockerCutscene lockerCutscene = _003C_003E4__this;
				UnityEngine.Object obj;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					lockerCutscene._state = State.Busy;
					lockerCutscene.ResetVisuals();
					if ((bool)lockerCutscene.outOfOrder)
					{
						int num = PlayerPrefs.GetInt("Language", 0);
						if (lockerCutscene.outOfOrderByLanguage != null && num >= 0)
						{
							Sprite[] outOfOrderByLanguage = lockerCutscene.outOfOrderByLanguage;
							if (num < outOfOrderByLanguage.Length)
							{
								if (num < outOfOrderByLanguage.Length)
								{
									obj = outOfOrderByLanguage[num];
									goto IL_016b;
								}
								goto IL_0419;
							}
						}
						obj = null;
						goto IL_016b;
					}
					goto IL_0274;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0475;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				bool flag = !(0.01f < lockerCutscene.popInTime);
				float num2 = 0.01f;
				if (!flag)
				{
					num2 = lockerCutscene.popInTime;
				}
				float num3 = deltaTime / num2;
				float num4 = num3 + _003Ct_003E5__3;
				nint num5 = unchecked((nint)null);
				goto IL_04b2;
				IL_016b:
				if (obj == null && lockerCutscene.outOfOrderByLanguage != null)
				{
					Sprite[] outOfOrderByLanguage2 = lockerCutscene.outOfOrderByLanguage;
					if (outOfOrderByLanguage2.Length > 1)
					{
						if (outOfOrderByLanguage2.Length <= 1)
						{
							goto IL_0419;
						}
						obj = outOfOrderByLanguage2[1];
					}
				}
				lockerCutscene.outOfOrder.sprite = (Sprite)obj;
				GameObject gameObject = lockerCutscene.outOfOrder.gameObject;
				bool active = obj != null;
				gameObject.SetActive(active);
				goto IL_0274;
				IL_0274:
				if ((bool)lockerCutscene.cut1)
				{
					lockerCutscene.cut1.alpha = 1f;
					GameObject gameObject2 = lockerCutscene.cut1.gameObject;
					gameObject2.SetActive(value: true);
				}
				lockerCutscene.SetBlocked(blocked: true);
				lockerCutscene.root.alpha = 1f;
				nint num6 = (nint)typeof(Vector2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v492 @ rax_v29 (Il2CppClass<UnityEngine.Vector2>)+B8]");
				num5 = 0;
				_003Chome_003E5__2 = Vector2.zero;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v96 @ rcx_v1 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
				_ = 0;
				num4 = 0f;
				goto IL_04b2;
				IL_0475:
				return false;
				IL_04b2:
				_003Ct_003E5__3 = num4;
				Vector2 anchoredPosition = default;
				if (1f > num4)
				{
					float num7 = 1f - num4;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B2060");
					lockerCutscene.panel.anchoredPosition = anchoredPosition;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				lockerCutscene.panel.anchoredPosition = anchoredPosition;
				lockerCutscene.SetBlocked(blocked: false);
				lockerCutscene._state = State.Cut1;
				goto IL_0475;
				IL_0419:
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

		[Header("Scenes")]
		public string minigameScene = "LockerMiniGame";

		[Tooltip("Changing-room minigame scene loaded at the end of cut 3. Empty = ChangingRoomMiniGame")]
		public string dressingRoomScene = "";

		private const string DefaultDressingRoomScene = "ChangingRoomMiniGame";

		[Header("Timing (seconds)")]
		[Tooltip("Cut 1 pops in from below over this time")]
		public float popInTime = 0.5f;

		[Tooltip("How far below its place cut 1 starts (canvas units)")]
		public float popInOffset = 120f;

		[Tooltip("Fade-out time when the cut-scene is closed")]
		public float openTime = 0.25f;

		public float cut1To2Time = 0.4f;

		public float enterFadeTime = 0.5f;

		public float nutInterval = 0.5f;

		public float gotInHold = 2f;

		public float doorCloseFade = 1f;

		public float endHold = 1.5f;

		[Header("Sound (volume follows PlayerPrefs SE)")]
		public AudioClip doorOpenSfx;

		[Tooltip("One clip per nut, or a single clip reused for all four")]
		public AudioClip[] nutSfx;

		public AudioClip doorCloseSfx;

		[Header("References (filled by the hook-up tool)")]
		public CanvasGroup root;

		public RectTransform panel;

		public CanvasGroup cut1;

		public CanvasGroup cut2;

		public CanvasGroup cut3;

		public Image locker1Hover;

		public Image ventHover;

		public Image[] nuts;

		public Image doorClosed;

		public Image outOfOrder;

		[Tooltip("Out-of-order sign per language: 0 JP, 1 EN, 2 KR, 3 TW, 4 CN")]
		public Sprite[] outOfOrderByLanguage;

		public GameObject inputBlocker;

		public Image fade;

		private State _state;

		private AudioSource _audio;

		public bool IsOpen
		{
			get
			{
				bool flag = _state < State.Hidden;
				bool flag2 = _state == State.Hidden;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
		}

		private void Awake()
		{
			GameObject gameObject = base.gameObject;
			AudioSource audio = gameObject.AddComponent<AudioSource>();
			_audio = audio;
			_audio.playOnAwake = false;
			_audio.spatialBlend = 0f;
			float volume = PlayerPrefs.GetFloat("SE", 0.5f);
			_audio.volume = volume;
		}

		private void Update()
		{
			if ((_state == State.Cut1 || _state == State.Cut2) && PointerInput.RightPressedThisFrame)
			{
				Close();
			}
		}

		public void Open()
		{
			if (_state == State.Hidden)
			{
				GameObject gameObject = base.gameObject;
				gameObject.SetActive(value: true);
				StopAllCoroutines();
				_003COpenRoutine_003Ed__36 obj = new _003COpenRoutine_003Ed__36(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				Coroutine coroutine = StartCoroutine(obj);
			}
		}

		[IteratorStateMachine(typeof(_003COpenRoutine_003Ed__36))]
		private IEnumerator OpenRoutine()
		{
			_003COpenRoutine_003Ed__36 obj = new _003COpenRoutine_003Ed__36(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private void ApplyOutOfOrderSign()
		{
			if (!outOfOrder)
			{
				return;
			}
			int num = PlayerPrefs.GetInt("Language", 0);
			UnityEngine.Object obj;
			if (outOfOrderByLanguage != null && num >= 0)
			{
				Sprite[] array = outOfOrderByLanguage;
				if (num < array.Length)
				{
					obj = array[num];
					goto IL_00c7;
				}
			}
			obj = null;
			goto IL_00c7;
			IL_00c7:
			if (obj == null && outOfOrderByLanguage != null)
			{
				Sprite[] array2 = outOfOrderByLanguage;
				if (array2.Length > 1)
				{
					obj = array2[1];
				}
			}
			outOfOrder.sprite = (Sprite)obj;
			GameObject gameObject = outOfOrder.gameObject;
			bool active = obj != null;
			gameObject.SetActive(active);
		}

		public void Close()
		{
			if (_state == State.Cut1 || _state == State.Cut2)
			{
				StopAllCoroutines();
				_003CCloseRoutine_003Ed__39 obj = new _003CCloseRoutine_003Ed__39(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				Coroutine coroutine = StartCoroutine(obj);
			}
		}

		[IteratorStateMachine(typeof(_003CCloseRoutine_003Ed__39))]
		private IEnumerator CloseRoutine()
		{
			_003CCloseRoutine_003Ed__39 obj = new _003CCloseRoutine_003Ed__39(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		public void OnHotspotHover(LockerHotspotKind kind, bool enter)
		{
			//IL_004f: Expected Obj, but got I4
			//IL_00bd: Expected Obj, but got I4
			switch (kind)
			{
			case LockerHotspotKind.Locker1:
			{
				if (!enter)
				{
					SetVisible(locker1Hover, on: false);
					break;
				}
				object obj2 = _state - 2;
				bool flag2 = obj2 == null;
				SetVisible(locker1Hover, flag2);
				break;
			}
			case LockerHotspotKind.Vent:
			{
				if (!enter)
				{
					SetVisible(ventHover, on: false);
					break;
				}
				object obj = _state - 3;
				bool flag = obj == null;
				SetVisible(ventHover, flag);
				break;
			}
			}
		}

		public void OnHotspotClick(LockerHotspotKind kind)
		{
			//IL_002b: Expected Obj, but got I4
			//IL_00ef: Expected I, but got Obj
			//IL_00dc: Expected I, but got Obj
			bool flag = kind == LockerHotspotKind.Outside;
			if (!flag)
			{
				object obj = kind - 1;
				if (!flag)
				{
					if ((nint)obj != 1 || _state != State.Cut2)
					{
						return;
					}
					StopAllCoroutines();
					nint num = (nint)typeof(_003CEnterMinigameRoutine_003Ed__43);
				}
				else
				{
					if (_state != State.Cut1)
					{
						return;
					}
					StopAllCoroutines();
					nint num = (nint)typeof(_003CCut1To2Routine_003Ed__42);
				}
				IEnumerator routine = null;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
				_ = 0;
				Coroutine coroutine = StartCoroutine(routine);
			}
			else
			{
				Close();
			}
		}

		[IteratorStateMachine(typeof(_003CCut1To2Routine_003Ed__42))]
		private IEnumerator Cut1To2Routine()
		{
			_003CCut1To2Routine_003Ed__42 obj = new _003CCut1To2Routine_003Ed__42(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CEnterMinigameRoutine_003Ed__43))]
		private IEnumerator EnterMinigameRoutine()
		{
			_003CEnterMinigameRoutine_003Ed__43 obj = new _003CEnterMinigameRoutine_003Ed__43(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		public void PlayClearedSequence()
		{
			GameObject gameObject = base.gameObject;
			gameObject.SetActive(value: true);
			StopAllCoroutines();
			_003CClearedRoutine_003Ed__45 obj = new _003CClearedRoutine_003Ed__45(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CClearedRoutine_003Ed__45))]
		private IEnumerator ClearedRoutine()
		{
			_003CClearedRoutine_003Ed__45 obj = new _003CClearedRoutine_003Ed__45(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private unsafe void ResetVisuals()
		{
			//IL_0068: Expected F4, but got I4
			//IL_00d5: Expected F4, but got I4
			//IL_0142: Expected F4, but got I4
			//IL_019e: Expected VT, but got Ref
			//IL_0240: Expected Obj, but got I4
			//IL_024a: Expected Obj, but got I4
			//IL_0203: Expected VT, but got Ref
			//IL_0332: Expected VT, but got Ref
			//IL_03dd: Unknown result type (might be due to invalid IL or missing references)
			//IL_03e2: Expected Obj, but got Unknown
			//IL_02bd: Expected I, but got Obj
			//IL_02cf: Expected I, but got Obj
			if ((bool)cut1)
			{
				cut1.alpha = 0f;
				GameObject gameObject = cut1.gameObject;
				gameObject.SetActive(value: false);
				float num = 0f;
			}
			if ((bool)cut2)
			{
				cut2.alpha = 0f;
				GameObject gameObject2 = cut2.gameObject;
				gameObject2.SetActive(value: false);
				float num = 0f;
			}
			if ((bool)cut3)
			{
				cut3.alpha = 0f;
				GameObject gameObject3 = cut3.gameObject;
				gameObject3.SetActive(value: false);
				float num = 0f;
			}
			Vector3 oneVector2 = default;
			if ((bool)cut1)
			{
				Transform transform = cut1.transform;
				Vector3 oneVector = Vector3.one;
				transform.localScale = (Vector3)(&oneVector2);
				oneVector2 = Vector3.one;
			}
			if ((bool)cut2)
			{
				Transform transform2 = cut2.transform;
				Vector3 oneVector = Vector3.one;
				transform2.localScale = (Vector3)(&oneVector2);
			}
			SetVisible(locker1Hover, on: false);
			SetVisible(ventHover, on: false);
			Image[] array = nuts;
			object obj = 0;
			object obj2 = 0;
			Vector3 vector = default;
			Vector2 vector2 = default;
			while ((nint)obj2 < array.Length)
			{
				UnityEngine.Object obj3 = array[obj];
				if ((bool)array[obj])
				{
					nint num2 = (nint)obj3;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v969 @ r8_v22 (Il2CppClass<UnityEngine.Object>)+298] (should have been resolved before IL gen)");
					nint num3 = (nint)obj3;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v975 @ r8_v24 (Il2CppClass<UnityEngine.Object>)+2A8] (should have been resolved before IL gen)");
					vector = vector2;
				}
				obj++;
				obj2 = obj;
			}
			if ((bool)doorClosed)
			{
				Color color = doorClosed.color;
				doorClosed.color = (Color)(&vector);
				GameObject gameObject4 = doorClosed.gameObject;
				gameObject4.SetActive(value: false);
			}
			SetFade(0f);
			if ((bool)panel)
			{
				panel.anchoredPosition = vector2;
			}
			root.alpha = 0f;
		}

		private void SetBlocked(bool blocked)
		{
			if ((bool)inputBlocker)
			{
				inputBlocker.SetActive(blocked);
			}
		}

		[IteratorStateMachine(typeof(_003CFadeTo_003Ed__48))]
		private IEnumerator FadeTo(float target, float time)
		{
			_003CFadeTo_003Ed__48 obj = new _003CFadeTo_003Ed__48(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.target = target;
			obj.time = time;
			return obj;
		}

		private unsafe void SetFade(float a)
		{
			//IL_004b: Expected VT, but got Ref
			if ((bool)fade)
			{
				Color color = fade.color;
				object obj = default;
				fade.color = (Color)(&obj);
				bool flag = a < 0.01f;
				float num = a - 0.01f;
				bool flag2 = num == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				bool raycastTarget = flag4 & flag3;
				fade.raycastTarget = raycastTarget;
			}
		}

		private void Play(AudioClip clip)
		{
			if ((bool)clip && (bool)_audio)
			{
				_audio.PlayOneShot(clip);
			}
		}

		private static void ShowGroup(CanvasGroup g, bool on)
		{
			//IL_005b: Expected F4, but got I4
			if ((bool)g)
			{
				float alpha = ((!on) ? 0f : 1f);
				g.alpha = alpha;
				GameObject gameObject = g.gameObject;
				gameObject.SetActive(on);
			}
		}

		private unsafe static void SetVisible(Image img, bool on)
		{
			//IL_0063: Expected VT, but got Ref
			if ((bool)img)
			{
				if (on)
				{
				}
				Color color = img.color;
				object obj = default;
				img.color = (Color)(&obj);
			}
		}

		private unsafe static void SetAlpha(Graphic g, float a)
		{
			//IL_001a: Expected VT, but got Ref
			Color color = g.color;
			object obj = default;
			g.color = (Color)(&obj);
		}

		private static float EaseOut(float t)
		{
			//IL_0084: Expected F4, but got I4
			float num;
			if (!(0f > t))
			{
				bool flag = !(t > 1f);
				num = t;
				if (!flag)
				{
					float num2 = 1f - 1f;
					float num3 = num2 * num2;
					return 1f - num3;
				}
			}
			else
			{
				num = 0f;
			}
			float num4 = 1f - num;
			float num5 = num4 * num4;
			return 1f - num5;
		}

		public LockerCutscene()
		{
			AudioClip[] array = new AudioClip[0];
			nutSfx = array;
			nuts = new Image[4];
			outOfOrderByLanguage = new Sprite[5];
		}
	}
}
