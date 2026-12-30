using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Data;
using Reception.UI;
using Reception.Utils;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace Reception.Controllers
{
	public class GuestController : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CFadeRoutine_003Ed__50 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public SpriteRenderer[] renderers;

			public GuestController _003C_003E4__this;

			public float to;

			public GameObject go;

			public bool destroyAtEnd;

			public bool deactivateAtEnd;

			private float _003Cfrom_003E5__2;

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
			public _003CFadeRoutine_003Ed__50(int _003C_003E1__state)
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
				//IL_014d: Expected I4, but got I8
				//IL_033b: Expected I4, but got Obj
				//IL_01db: Expected F4, but got I4
				GuestController guestController = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					SpriteRenderer[] array = renderers;
					_003C_003E1__state = -1;
					if (array.Length != 0)
					{
						if (array.Length > 0)
						{
							if (!(array[0] != null))
							{
								goto IL_0101;
							}
							SpriteRenderer[] array2 = renderers;
							if (array2.Length > 0)
							{
								_003Cfrom_003E5__2 = array2[0].color.a;
								_003Ct_003E5__3 = 0f;
								goto IL_033b;
							}
						}
						IndexOutOfRangeException ex = new IndexOutOfRangeException();
						return (byte)(int)ex != 0;
					}
					goto IL_0101;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_02e5;
				}
				_003C_003E1__state = -1;
				goto IL_033b;
				IL_033b:
				if (0.25f > _003Ct_003E5__3)
				{
					float deltaTime = Time.deltaTime;
					float num = (_003Ct_003E5__3 = deltaTime + _003Ct_003E5__3) * 4f;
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
					float num2 = to - _003Cfrom_003E5__2;
					float num3 = num2 * num;
					float a = num3 + _003Cfrom_003E5__2;
					_003C_003E4__this.SetFadeAlpha(renderers, a);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_003C_003E4__this.SetFadeAlpha(renderers, to);
				bool flag = ((Dictionary<object, object>)(object)guestController.fadeRoutines).Remove((object)go);
				if (!destroyAtEnd)
				{
					if (deactivateAtEnd)
					{
						go.SetActive(value: false);
						_003C_003E4__this.SetFadeAlpha(renderers, 1f);
					}
					goto IL_02e5;
				}
				UnityEngine.Object.Destroy(go);
				return false;
				IL_02e5:
				return false;
				IL_0101:
				_003Cfrom_003E5__2 = 1f;
				_003Ct_003E5__3 = 0f;
				goto IL_033b;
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
		private sealed class _003CPlayStep3ArrivalAnimation_003Ed__23 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GuestController _003C_003E4__this;

			public int slotIndex;

			public DanaController dana;

			private Transform _003CdanaPoseTf_003E5__2;

			private float _003CunitDelta_003E5__3;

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
			public _003CPlayStep3ArrivalAnimation_003Ed__23(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
				//IL_002f: Expected Obj, but got I4
				if (_003C_003E1__state != -3)
				{
					object obj = _003C_003E1__state - 1;
					if ((nint)obj > 3)
					{
						return;
					}
				}
				_ = 4294967295L;
				PlayerActionSequencer playerActionSequencer = PlayerActionSequencer.Instance;
				if ((object)PlayerActionSequencer.Instance != null)
				{
					playerActionSequencer.IsBusy = false;
				}
			}

			private bool MoveNext()
			{
				//IL_041c: Expected Obj, but got I
				//IL_001b: Expected Obj, but got I
				//IL_0032: Unknown result type (might be due to invalid IL or missing references)
				//IL_0037: Expected Obj, but got Unknown
				//IL_022c: Expected Obj, but got I
				//IL_0199: Expected Obj, but got I
				//IL_004e: Unknown result type (might be due to invalid IL or missing references)
				//IL_0053: Expected Obj, but got Unknown
				//IL_024e: Expected Obj, but got I
				//IL_00ea: Expected Obj, but got I
				//IL_0283: Expected Obj, but got I
				//IL_014b: Expected I4, but got F4
				//IL_014b: Expected I4, but got F4
				//IL_014b: Expected F4, but got I
				//IL_014b: Expected Obj, but got I
				//IL_014b: Expected Obj, but got I
				//IL_0368: Expected I4, but got F4
				//IL_0368: Expected I4, but got F4
				//IL_0368: Expected Obj, but got I
				//IL_02de: Expected Obj, but got I
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
				GuestController guestController = (GuestController)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+10]");
				bool flag = (nint)0 == 0;
				float up = default;
				float down = default;
				float cycleRest = default;
				float setRest = default;
				int num7 = default;
				int num6;
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+10]");
					object obj = -1;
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
								_ = 4294967293L;
								_ = 0;
								_ = 4294967295L;
								PlayerActionSequencer playerActionSequencer = PlayerActionSequencer.Instance;
								if ((object)PlayerActionSequencer.Instance != null)
								{
									playerActionSequencer.IsBusy = false;
								}
								return false;
							}
							_ = 4294967293L;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
							nint num = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+28]");
							if (!((GuestController)num).ShouldStopAnimation(0))
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
								nint num2 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+38]");
								nint num3 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+40]");
								nint num4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+28]");
								IEnumerator enumerator = ((GuestController)num2).WiggleTarget((Transform)num3, num4, 0, up, down, cycleRest, setRest, 0, isDanaTarget: false);
								_ = 4;
								return true;
							}
						}
						else
						{
							_ = 4294967293L;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
							nint num5 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+28]");
							if (!((GuestController)num5).ShouldStopAnimation(0))
							{
								WaitForSeconds waitForSeconds = new WaitForSeconds(1f);
								_ = 3;
								return true;
							}
						}
					}
					else
					{
						_ = 4294967293L;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
						bool flag2 = (nint)0 == 0;
						num6 = num7;
						if (flag2)
						{
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
						nint num8 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+28]");
						if (!((GuestController)num8).ShouldStopAnimation(0))
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+30]");
							object obj4 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+30]");
							Transform transform;
							if ((nint)0 != 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v235 @ rax_v29+50]");
								object obj5 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v235 @ rax_v29+50]");
								if ((nint)0 != 0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v417 @ rcx_v28+18]");
									if ((nint)0 != 0)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v417 @ rcx_v28+18]");
										transform = ((GameObject)0).transform;
										goto IL_046d;
									}
								}
							}
							transform = null;
							goto IL_046d;
						}
					}
					_ = 4294967295L;
					PlayerActionSequencer playerActionSequencer2 = PlayerActionSequencer.Instance;
					if ((object)PlayerActionSequencer.Instance != null)
					{
						playerActionSequencer2.IsBusy = false;
					}
					return false;
				}
				_ = 4294967295L;
				PlayerActionSequencer playerActionSequencer3 = PlayerActionSequencer.Instance;
				if ((object)PlayerActionSequencer.Instance != null)
				{
					playerActionSequencer3.IsBusy = true;
				}
				_ = 4294967293L;
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(1.5f);
				_ = 1;
				return true;
				IL_046d:
				bool flag3 = num7 == 0;
				num6 = num7;
				if (!flag3)
				{
					int num9 = UnityEngine.Random.Range(3, 6);
					float unitDelta = (float)num9 / 100f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
					nint num10 = 0;
					Transform step3Root = guestController.step3Root;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+28]");
					IEnumerator enumerator2 = ((GuestController)num10).WiggleTarget(step3Root, unitDelta, 0, up, down, cycleRest, setRest, 0, isDanaTarget: false);
					_ = 2;
					return true;
				}
				throw new NullReferenceException();
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			private void _003C_003Em__Finally1()
			{
				//IL_000f: Expected I4, but got I8
				_003C_003E1__state = -1;
				PlayerActionSequencer playerActionSequencer = PlayerActionSequencer.Instance;
				if ((object)PlayerActionSequencer.Instance != null)
				{
					playerActionSequencer.IsBusy = false;
				}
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
		private sealed class _003CPlayStep3TurnWiggle_003Ed__24 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GuestController _003C_003E4__this;

			public int slotIndex;

			public DanaController dana;

			private Transform _003CdanaPoseTf_003E5__2;

			private float _003CunitDelta_003E5__3;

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
			public _003CPlayStep3TurnWiggle_003Ed__24(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
				//IL_002f: Expected Obj, but got I4
				if (_003C_003E1__state != -3)
				{
					object obj = _003C_003E1__state - 1;
					if ((nint)obj > 3)
					{
						return;
					}
				}
				_ = 4294967295L;
				PlayerActionSequencer playerActionSequencer = PlayerActionSequencer.Instance;
				if ((object)PlayerActionSequencer.Instance != null)
				{
					playerActionSequencer.IsBusy = false;
				}
			}

			private bool MoveNext()
			{
				//IL_041c: Expected Obj, but got I
				//IL_001b: Expected Obj, but got I
				//IL_0032: Unknown result type (might be due to invalid IL or missing references)
				//IL_0037: Expected Obj, but got Unknown
				//IL_022c: Expected Obj, but got I
				//IL_0199: Expected Obj, but got I
				//IL_004e: Unknown result type (might be due to invalid IL or missing references)
				//IL_0053: Expected Obj, but got Unknown
				//IL_024e: Expected Obj, but got I
				//IL_00ea: Expected Obj, but got I
				//IL_0283: Expected Obj, but got I
				//IL_014b: Expected I4, but got F4
				//IL_014b: Expected I4, but got F4
				//IL_014b: Expected F4, but got I
				//IL_014b: Expected Obj, but got I
				//IL_014b: Expected Obj, but got I
				//IL_0368: Expected I4, but got F4
				//IL_0368: Expected I4, but got F4
				//IL_0368: Expected Obj, but got I
				//IL_02de: Expected Obj, but got I
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
				GuestController guestController = (GuestController)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+10]");
				bool flag = (nint)0 == 0;
				float up = default;
				float down = default;
				float cycleRest = default;
				float setRest = default;
				int num7 = default;
				int num6;
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+10]");
					object obj = -1;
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
								_ = 4294967293L;
								_ = 0;
								_ = 4294967295L;
								PlayerActionSequencer playerActionSequencer = PlayerActionSequencer.Instance;
								if ((object)PlayerActionSequencer.Instance != null)
								{
									playerActionSequencer.IsBusy = false;
								}
								return false;
							}
							_ = 4294967293L;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
							nint num = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+28]");
							if (!((GuestController)num).ShouldStopAnimation(0))
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
								nint num2 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+38]");
								nint num3 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+40]");
								nint num4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+28]");
								IEnumerator enumerator = ((GuestController)num2).WiggleTarget((Transform)num3, num4, 0, up, down, cycleRest, setRest, 0, isDanaTarget: false);
								_ = 4;
								return true;
							}
						}
						else
						{
							_ = 4294967293L;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
							nint num5 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+28]");
							if (!((GuestController)num5).ShouldStopAnimation(0))
							{
								WaitForSeconds waitForSeconds = new WaitForSeconds(1f);
								_ = 3;
								return true;
							}
						}
					}
					else
					{
						_ = 4294967293L;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
						bool flag2 = (nint)0 == 0;
						num6 = num7;
						if (flag2)
						{
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
						nint num8 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+28]");
						if (!((GuestController)num8).ShouldStopAnimation(0))
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+30]");
							object obj4 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+30]");
							Transform transform;
							if ((nint)0 != 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v235 @ rax_v29+50]");
								object obj5 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v235 @ rax_v29+50]");
								if ((nint)0 != 0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v417 @ rcx_v28+18]");
									if ((nint)0 != 0)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v417 @ rcx_v28+18]");
										transform = ((GameObject)0).transform;
										goto IL_046d;
									}
								}
							}
							transform = null;
							goto IL_046d;
						}
					}
					_ = 4294967295L;
					PlayerActionSequencer playerActionSequencer2 = PlayerActionSequencer.Instance;
					if ((object)PlayerActionSequencer.Instance != null)
					{
						playerActionSequencer2.IsBusy = false;
					}
					return false;
				}
				_ = 4294967295L;
				PlayerActionSequencer playerActionSequencer3 = PlayerActionSequencer.Instance;
				if ((object)PlayerActionSequencer.Instance != null)
				{
					playerActionSequencer3.IsBusy = true;
				}
				_ = 4294967293L;
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(1.5f);
				_ = 1;
				return true;
				IL_046d:
				bool flag3 = num7 == 0;
				num6 = num7;
				if (!flag3)
				{
					int num9 = UnityEngine.Random.Range(3, 6);
					float unitDelta = (float)num9 / 100f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+20]");
					nint num10 = 0;
					Transform step3Root = guestController.step3Root;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ stack_8_v2 (System.Int32)+28]");
					IEnumerator enumerator2 = ((GuestController)num10).WiggleTarget(step3Root, unitDelta, 0, up, down, cycleRest, setRest, 0, isDanaTarget: false);
					_ = 2;
					return true;
				}
				throw new NullReferenceException();
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			private void _003C_003Em__Finally1()
			{
				//IL_000f: Expected I4, but got I8
				_003C_003E1__state = -1;
				PlayerActionSequencer playerActionSequencer = PlayerActionSequencer.Instance;
				if ((object)PlayerActionSequencer.Instance != null)
				{
					playerActionSequencer.IsBusy = false;
				}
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
		private sealed class _003CWiggleTarget_003Ed__25 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Transform target;

			public bool isDanaTarget;

			public GuestController _003C_003E4__this;

			public int slotIndex;

			public float unitDelta;

			public float up;

			public float down;

			public float cycleRest;

			public float setRest;

			public int setCount;

			private Vector3 _003CbasePos_003E5__2;

			private GameState _003Cstate_003E5__3;

			private int _003Cset_003E5__4;

			private int _003Ccyc_003E5__5;

			private float _003Ct_003E5__6;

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
			public _003CWiggleTarget_003Ed__25(int _003C_003E1__state)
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
				//IL_010e: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_00fa: Expected I4, but got I8
				//IL_0576: Expected I4, but got Obj
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_016e: Expected VT, but got F4
				//IL_00e6: Expected I4, but got I8
				//IL_0712: Expected I, but got Obj
				//IL_0048: Unknown result type (might be due to invalid IL or missing references)
				//IL_004d: Expected Obj, but got Unknown
				//IL_067e: Expected I, but got Obj
				//IL_00d2: Expected I4, but got I8
				//IL_030c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0311: Expected VT, but got Unknown
				//IL_02b4: Unknown result type (might be due to invalid IL or missing references)
				//IL_02b9: Expected VT, but got Unknown
				//IL_03de: Unknown result type (might be due to invalid IL or missing references)
				//IL_03e3: Expected VT, but got Unknown
				//IL_077f: Expected I, but got Obj
				//IL_00a4: Expected I4, but got I8
				//IL_0373: Unknown result type (might be due to invalid IL or missing references)
				//IL_0378: Expected VT, but got Unknown
				//IL_04a3: Unknown result type (might be due to invalid IL or missing references)
				//IL_04a8: Expected VT, but got Unknown
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_05fd;
					}
					object obj2 = obj - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_05da;
					}
					object obj3 = obj2 - 1;
					if (flag)
					{
						int num = _003Ccyc_003E5__5 + 1;
						_003Ccyc_003E5__5 = num;
						_003C_003E1__state = -1;
						goto IL_05b8;
					}
					if ((nint)obj3 != 1)
					{
						goto IL_055a;
					}
					int num2 = _003Cset_003E5__4 + 1;
					_003Cset_003E5__4 = num2;
					_003C_003E1__state = -1;
				}
				else
				{
					_003C_003E1__state = -1;
					if (!(target != null))
					{
						goto IL_055a;
					}
					if ((object)target == null)
					{
						goto IL_0568;
					}
					Vector3 localPosition = target.localPosition;
					_003CbasePos_003E5__2 = (Vector3)localPosition.x;
					_ = localPosition.z;
					GameStateManager gameStateManager = GameStateManager.Instance;
					object obj4 = (((object)GameStateManager.Instance == null) ? null : gameStateManager.State);
					_003Cstate_003E5__3 = (GameState)obj4;
					if (isDanaTarget && _003Cstate_003E5__3 != null)
					{
						GameState gameState = _003Cstate_003E5__3;
						gameState.isDanaWiggling = true;
						UnityEngine.Object.FindFirstObjectByType<DanaController>()?.ApplyResolvedExpression();
					}
					_003Cset_003E5__4 = 0;
				}
				if (_003Cset_003E5__4 >= setCount)
				{
					goto IL_047b;
				}
				_003Ccyc_003E5__5 = 0;
				goto IL_05b8;
				IL_047b:
				object obj5 = default;
				if ((object)target != null)
				{
					Vector3 localPosition2 = (Vector3)(obj5 - 48);
					_ = _003CbasePos_003E5__2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Reception.Controllers.GuestController+<WiggleTarget>d__25)+5C]");
					_ = 0;
					target.localPosition = localPosition2;
					if (isDanaTarget && _003Cstate_003E5__3 != null)
					{
						GameState gameState2 = _003Cstate_003E5__3;
						gameState2.isDanaWiggling = false;
						UnityEngine.Object.FindFirstObjectByType<DanaController>()?.ApplyResolvedExpression();
					}
					goto IL_055a;
				}
				goto IL_0568;
				IL_0568:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_05fd:
				if (up > _003Ct_003E5__6)
				{
					float deltaTime = Time.deltaTime;
					float num3 = deltaTime + _003Ct_003E5__6;
					_003Ct_003E5__6 = num3;
					_ = _003CbasePos_003E5__2;
					nint num4 = (nint)typeof(Vector3);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v429 @ rax_v9 (Il2CppClass<UnityEngine.Vector3>)+B8]");
					nint num5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v432 @ rcx_v11 (Il2CppStaticFields<UnityEngine.Vector3>)+20]");
					float num6 = 0f * unitDelta;
					float num7 = _003Ct_003E5__6 / up;
					float num8 = num7 * num6;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Reception.Controllers.GuestController+<WiggleTarget>d__25)+5C]");
					float num9 = 0f + num8;
					if ((object)target != null)
					{
						Vector3 localPosition3 = (Vector3)(obj5 - 48);
						target.localPosition = localPosition3;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else
				{
					_ = _003CbasePos_003E5__2;
					nint num10 = (nint)typeof(Vector3);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v382 @ rax_v5 (Il2CppClass<UnityEngine.Vector3>)+B8]");
					nint num11 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v383 @ rcx_v6 (Il2CppStaticFields<UnityEngine.Vector3>)+20]");
					float num12 = 0f * unitDelta;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Reception.Controllers.GuestController+<WiggleTarget>d__25)+5C]");
					float num13 = 0f + num12;
					if ((object)target != null)
					{
						Vector3 localPosition4 = (Vector3)(obj5 - 48);
						target.localPosition = localPosition4;
						_003Ct_003E5__6 = 0f;
						goto IL_05da;
					}
				}
				goto IL_0568;
				IL_05b8:
				if (_003Ccyc_003E5__5 < 3)
				{
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0568;
					}
					if (_003C_003E4__this.ShouldStopAnimation(slotIndex))
					{
						goto IL_047b;
					}
					_003Ct_003E5__6 = 0f;
					goto IL_05fd;
				}
				WaitForSeconds waitForSeconds = new WaitForSeconds(setRest);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 4;
				return true;
				IL_05da:
				if (down > _003Ct_003E5__6)
				{
					float deltaTime2 = Time.deltaTime;
					float num14 = deltaTime2 + _003Ct_003E5__6;
					_003Ct_003E5__6 = num14;
					_ = _003CbasePos_003E5__2;
					nint num15 = (nint)typeof(Vector3);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v430 @ rax_v22 (Il2CppClass<UnityEngine.Vector3>)+B8]");
					nint num16 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v433 @ rcx_v22 (Il2CppStaticFields<UnityEngine.Vector3>)+20]");
					float num17 = 0f * unitDelta;
					float num18 = _003Ct_003E5__6 / down;
					float num19 = 1f - num18;
					float num20 = num17 * num19;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Reception.Controllers.GuestController+<WiggleTarget>d__25)+5C]");
					float num21 = 0f + num20;
					if ((object)target != null)
					{
						Vector3 localPosition5 = (Vector3)(obj5 - 48);
						target.localPosition = localPosition5;
						_003C_003E2__current = null;
						_003C_003E1__state = 2;
						return true;
					}
				}
				else if ((object)target != null)
				{
					Vector3 localPosition6 = (Vector3)(obj5 - 48);
					_ = _003CbasePos_003E5__2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Reception.Controllers.GuestController+<WiggleTarget>d__25)+5C]");
					_ = 0;
					target.localPosition = localPosition6;
					WaitForSeconds waitForSeconds2 = new WaitForSeconds(cycleRest);
					_003C_003E2__current = waitForSeconds2;
					_003C_003E1__state = 3;
					return true;
				}
				goto IL_0568;
				IL_055a:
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

		public float counterStackOffsetX = 2f;

		private List<int> counterStep2Queue;

		private Dictionary<int, GameObject> step2Instances;

		private const int COUNTER_SORTING_BASE = 100;

		private const float StepFadeDuration = 0.25f;

		private readonly Dictionary<GameObject, Coroutine> fadeRoutines;

		private GuestSlotState[] slots;

		private Transform step1Root;

		private Transform step2Root;

		private Transform step3Root;

		private int step3SlotIndex;

		private Dictionary<GuestGender, Vector3> step2OriginalPositions;

		private bool step2OriginalsCached;

		public int GetStep3SlotIndex()
		{
			return step3SlotIndex;
		}

		public int GetCounterQueueHead()
		{
			//IL_005a: Expected I4, but got Obj
			List<int> list = counterStep2Queue;
			if (counterStep2Queue != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v29 @ rax_v2 (System.Collections.Generic.List`1<System.Int32>)+18]");
				if ((nint)0 > (nint)0)
				{
					return counterStep2Queue[0];
				}
				return 0;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}

		public static string GetGuestName(int slotIndex)
		{
			//IL_00b4: Expected Obj, but got I4
			//IL_003c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0041: Expected Obj, but got Unknown
			//IL_0058: Unknown result type (might be due to invalid IL or missing references)
			//IL_005d: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AF7]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj = slotIndex - 1;
			bool flag = slotIndex == 1;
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
							return "?";
						}
						return "D";
					}
					return "C";
				}
				return "B";
			}
			return "A";
		}

		private void Awake()
		{
			//IL_001c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0021: Expected I4, but got Unknown
			//IL_003b: Expected I, but got Obj
			//IL_007c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0081: Expected Obj, but got Unknown
			//IL_0234: Expected Obj, but got I4
			string text = null;
			object obj = default;
			Transform transform;
			object obj2 = default;
			while (true)
			{
				GuestSlotState[] array = slots;
				GuestSlotState guestSlotState = new GuestSlotState();
				guestSlotState.gender = GuestGender.None;
				int slotIndex = (int)(text + 1);
				guestSlotState.slotIndex = slotIndex;
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				if (obj != null)
				{
					array[(object)text] = guestSlotState;
					text++;
					if ((nint)text >= 4)
					{
						Transform parent = base.transform;
						transform = GameObjectUtils.FindDirectChildStartsWith(parent, "Guest_step1")?.transform;
						break;
					}
					continue;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				throw obj2;
			}
			step1Root = transform;
			Transform parent2 = base.transform;
			Transform transform2 = GameObjectUtils.FindDirectChildStartsWith(parent2, "Guest_step2")?.transform;
			step2Root = transform2;
			Transform parent3 = base.transform;
			Transform transform3 = GameObjectUtils.FindDirectChildStartsWith(parent3, "Guest_step3")?.transform;
			step3Root = transform3;
			CacheStep2Originals();
			if (step1Root != null)
			{
				GameObjectUtils.DeactivateAllChildren(step1Root);
			}
			if (step2Root != null)
			{
				Transform transform4 = step2Root;
				string text2 = null;
				int num2 = 0;
				while (true)
				{
					int childCount = transform4.childCount;
					if ((nint)text2 < childCount)
					{
						Transform child = step2Root.GetChild(num2);
						GameObjectUtils.DeactivateAllChildren(child);
						transform4 = step2Root;
						num2++;
						text2 = (string)num2;
						continue;
					}
					break;
				}
			}
			if (step3Root != null)
			{
				GameObjectUtils.DeactivateAllChildren(step3Root);
			}
			string[] array2 = new string[6] { "[GuestController] Initialized. step1=", null, null, null, null, null };
			string text3 = (((object)step1Root == null) ? null : step1Root.name);
			array2[1] = text3;
			array2[2] = ", step2=";
			string text4 = (((object)step2Root == null) ? null : step2Root.name);
			array2[3] = text4;
			array2[4] = ", step3=";
			bool flag = (object)step3Root == null;
			string text5 = null;
			if (!flag)
			{
				string text6 = step3Root.name;
				text5 = text6;
			}
			array2[5] = text5;
			string message = string.Concat(array2);
			Debug.Log(message);
		}

		private unsafe void CacheStep2Originals()
		{
			//IL_0055: Expected Obj, but got I4
			//IL_0156: Unknown result type (might be due to invalid IL or missing references)
			//IL_015b: Expected Obj, but got Unknown
			//IL_0147: Expected VT, but got Ref
			if (step2OriginalsCached || !(step2Root != null))
			{
				return;
			}
			GuestGender[] array = new GuestGender[2];
			_ = 1;
			_ = 2;
			object obj = 0;
			float num = default;
			while ((nint)obj < array.Length)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v209 @ rax_v6 (Reception.Data.GuestGender[])+20+v221 @ rbx_v8*4]");
				bool flag = (nint)0 != 1;
				string prefix = "M";
				if (!flag)
				{
					prefix = "F";
				}
				GameObject gameObject = GameObjectUtils.FindDirectChildStartsWith(step2Root, prefix);
				if (gameObject != null)
				{
					Transform parent = gameObject.transform;
					GameObject gameObject2 = GameObjectUtils.FindDirectChildStartsWith(parent, "2");
					if (gameObject2 != null)
					{
						Transform transform = gameObject2.transform;
						Vector3 localPosition = transform.localPosition;
						((Dictionary<System.Int32Enum, Vector3>)(object)step2OriginalPositions)[(System.Int32Enum)(int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref array[obj])] = (Vector3)(&num);
					}
				}
				obj++;
			}
			step2OriginalsCached = true;
		}

		private void DeactivateAll()
		{
			if (step1Root != null)
			{
				GameObjectUtils.DeactivateAllChildren(step1Root);
			}
			if (step2Root != null)
			{
				Transform transform = step2Root;
				int num = 0;
				int num2 = 0;
				while (true)
				{
					int childCount = transform.childCount;
					if (num < childCount)
					{
						Transform child = step2Root.GetChild(num2);
						GameObjectUtils.DeactivateAllChildren(child);
						transform = step2Root;
						num2++;
						num = num2;
						continue;
					}
					break;
				}
			}
			if (step3Root != null)
			{
				GameObjectUtils.DeactivateAllChildren(step3Root);
			}
		}

		public void SetGuestFace1State(int slotIndex, GuestFace1State newState)
		{
			//IL_00e2: Expected Obj, but got I4
			//IL_00f9: Unknown result type (might be due to invalid IL or missing references)
			//IL_00fe: Expected Obj, but got Unknown
			//IL_0115: Unknown result type (might be due to invalid IL or missing references)
			//IL_011a: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AFB]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null || gameStateManager.State == null)
			{
				return;
			}
			GuestGameState guest = gameStateManager.State.GetGuest(slotIndex);
			if (guest == null || !guest.isOccupied)
			{
				return;
			}
			guest.face1State = newState;
			bool flag = newState == GuestFace1State.Idle;
			if (flag)
			{
				goto IL_0180;
			}
			object obj = newState - 1;
			string faceName;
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
							goto IL_0180;
						}
						faceName = "Bareta";
					}
					else
					{
						faceName = "1-3";
					}
				}
				else
				{
					faceName = "1-2";
				}
			}
			else
			{
				faceName = "1-1";
			}
			goto IL_0194;
			IL_0194:
			SetStep1Face(slotIndex, faceName);
			return;
			IL_0180:
			faceName = "1";
			goto IL_0194;
		}

		public void StartGuestRoute1(int slotIndex)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AFC]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null && gameStateManager.State != null)
			{
				GuestGameState guest = gameStateManager.State.GetGuest(slotIndex);
				if (guest != null && guest.isOccupied)
				{
					guest.route1Status = GuestRoute1Status.Approaching;
					guest.route1Used = true;
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					string variant = $"1-{arg}";
					SetStep2(slotIndex, variant);
					string format = LangManager.T("guest.route1.start_approaching");
					string guestName = GetGuestName(slotIndex);
					string text = string.Format(format, guestName);
					SystemLog.Log(text);
				}
			}
		}

		public void AdvanceGuestToCounter(int slotIndex)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AFD]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null || gameStateManager.State == null)
			{
				return;
			}
			GuestGameState guest = gameStateManager.State.GetGuest(slotIndex);
			if (guest != null && guest.isOccupied)
			{
				SetStep2(slotIndex, "2");
				bool flag = !guest.isRoute2Active;
				string key = "guest.route1.reach_counter";
				if (!flag)
				{
					key = "guest.route2.reach_counter";
				}
				string format = LangManager.T(key);
				string guestName = GetGuestName(slotIndex);
				string text = string.Format(format, guestName);
				SystemLog.Log(text);
			}
		}

		public void EnterGuestStep3(int slotIndex, string step3Variant)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AFE]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null || gameStateManager.State == null)
			{
				return;
			}
			GuestGameState guest = gameStateManager.State.GetGuest(slotIndex);
			if (guest != null && guest.isOccupied && TryEnterStep3(slotIndex, step3Variant))
			{
				bool flag = !guest.isRoute2Active;
				guest.route1Status = GuestRoute1Status.AtCounter;
				string key = "guest.route1.enter_step3";
				if (!flag)
				{
					key = "guest.route2.enter_step3";
				}
				string format = LangManager.T(key);
				string guestName = GetGuestName(slotIndex);
				string text = string.Format(format, guestName);
				SystemLog.Log(text);
			}
		}

		[IteratorStateMachine(typeof(_003CPlayStep3ArrivalAnimation_003Ed__23))]
		public IEnumerator PlayStep3ArrivalAnimation(DanaController dana, int slotIndex)
		{
			_003CPlayStep3ArrivalAnimation_003Ed__23 obj = new _003CPlayStep3ArrivalAnimation_003Ed__23(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.dana = dana;
				obj.slotIndex = slotIndex;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CPlayStep3TurnWiggle_003Ed__24))]
		public IEnumerator PlayStep3TurnWiggle(DanaController dana, int slotIndex)
		{
			_003CPlayStep3TurnWiggle_003Ed__24 obj = new _003CPlayStep3TurnWiggle_003Ed__24(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.dana = dana;
				obj.slotIndex = slotIndex;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CWiggleTarget_003Ed__25))]
		private IEnumerator WiggleTarget(Transform target, float unitDelta, int slotIndex, float up, float down, float cycleRest, float setRest, int setCount, bool isDanaTarget)
		{
			//IL_003b: Expected F4, but got I4
			//IL_0048: Expected F4, but got I
			_003CWiggleTarget_003Ed__25 obj = new _003CWiggleTarget_003Ed__25(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.target = target;
				int setCount2 = default;
				obj.setCount = setCount2;
				obj.up = (isDanaTarget ? 1 : 0);
				IntPtr intPtr = default;
				obj.down = (nint)intPtr;
				bool isDanaTarget2 = default;
				obj.isDanaTarget = isDanaTarget2;
				obj.unitDelta = unitDelta;
				obj.slotIndex = slotIndex;
				float cycleRest2 = default;
				obj.cycleRest = cycleRest2;
				float setRest2 = default;
				obj.setRest = setRest2;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private bool ShouldStopAnimation(int slotIndex)
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				GameState gameState = gameStateManager.State;
				if (gameStateManager.State != null)
				{
					bool isMasturbating = gameStateManager.State.IsMasturbating;
					if (!isMasturbating && gameState.isInSex == isMasturbating && gameState.isAfterOrgasm == isMasturbating && gameState.vibeMeltdown == isMasturbating && step3SlotIndex == slotIndex && gameState.currentDanaPose == DanaPose.C)
					{
						return isMasturbating;
					}
				}
			}
			return true;
		}

		public void StartGuestReturning(int slotIndex)
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null || gameStateManager.State == null)
			{
				return;
			}
			GuestGameState guest = gameStateManager.State.GetGuest(slotIndex);
			if (guest == null || !guest.isOccupied)
			{
				return;
			}
			guest.route1Status = GuestRoute1Status.Returning;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			string variant = $"1-{arg}";
			SetStep2(slotIndex, variant);
			GameStateManager gameStateManager2 = GameStateManager.Instance;
			bool flag = (object)GameStateManager.Instance == null;
			GameState gameState = (GameState)(object)GameStateManager.Instance;
			if (!flag)
			{
				gameState = gameStateManager2.State;
			}
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (gameState != null)
			{
				bool flag2 = gameState.HasGuestAtCounter();
				if (!flag2)
				{
					gameState.isWorkFocused = flag2;
					if (gameState.currentDanaPose == DanaPose.C)
					{
						DanaArmSelector.ApplyArm(danaController, gameState);
					}
				}
			}
			danaController?.ApplyResolvedExpression();
			bool flag3 = !guest.isRoute2Active;
			string key = "guest.route1.start_returning";
			if (!flag3)
			{
				key = "guest.route2.start_returning";
			}
			string format = LangManager.T(key);
			string guestName = GetGuestName(slotIndex);
			string text = string.Format(format, guestName);
			SystemLog.Log(text);
		}

		public void CompleteGuestRoute1(int slotIndex)
		{
			//IL_0392: Expected Obj, but got I4
			//IL_01af: Expected Obj, but got I4
			//IL_0252: Expected Obj, but got I4
			//IL_0269: Unknown result type (might be due to invalid IL or missing references)
			//IL_026e: Expected I4, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B03]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null || gameStateManager.State == null)
			{
				return;
			}
			GuestGameState guest = gameStateManager.State.GetGuest(slotIndex);
			if (guest == null || !guest.isOccupied)
			{
				return;
			}
			if (!guest.isRoute2Active)
			{
				bool flag = !guest.isExposed;
				bool flag2 = !flag;
				Route1Outcome route1Outcome = (Route1Outcome)((flag2 ? 1 : 0) + 1);
				guest.SetRoute1Outcome(route1Outcome);
			}
			guest.route1Status = GuestRoute1Status.NotYet;
			guest.isRoute2Active = false;
			if (!guest.isExposed)
			{
				guest.face1State = GuestFace1State.Idle;
			}
			if ((object)ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.PlayGuestMove();
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B06]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj = slotIndex - 1;
			if ((nint)obj <= 3)
			{
				GuestSlotState[] array = slots;
				object obj2 = slotIndex - 1;
				GuestSlotState guestSlotState = array[obj2];
				if (array[obj2] != null)
				{
					HideSlotVisuals(array[obj2]);
					bool flag3 = step3SlotIndex == slotIndex;
					if (step3SlotIndex == slotIndex)
					{
						step3SlotIndex = 0;
					}
					guestSlotState.gender = guest.gender;
					guestSlotState.step = GuestStep.Step1;
					guestSlotState.step1Face = "1";
					guestSlotState.step2Variant = null;
					guestSlotState.step3Variant = null;
					object obj3 = guestSlotState.step - 1;
					if (!flag3)
					{
						bool flag4 = (byte)(obj3 - 1) != 0;
						if (!flag3)
						{
							if (flag4)
							{
								ShowStep3Visual(array[obj2], flag4);
							}
						}
						else
						{
							ShowStep2Visual(array[obj2], fadeIn: true);
						}
					}
					else
					{
						ShowStep1Visual(array[obj2], fadeIn: true);
					}
					RestackCounterStep2();
				}
			}
			if (guest.isExposed)
			{
				SetStep1Face(slotIndex, "Bareta");
			}
			bool flag5 = (byte)(~(guest.isRoute2Active ? 1u : 0u)) != 0;
			string key = "guest.route1.complete";
			if (!flag5)
			{
				key = "guest.route2.complete";
			}
			string format = LangManager.T(key);
			string guestName = GetGuestName(slotIndex);
			string text = string.Format(format, guestName);
			SystemLog.Log(text);
		}

		public void StartGuestRoute2(int slotIndex)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B04]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null && gameStateManager.State != null)
			{
				GuestGameState guest = gameStateManager.State.GetGuest(slotIndex);
				if (guest != null && guest.isOccupied)
				{
					guest.isRoute2Active = true;
					guest.route1Status = GuestRoute1Status.Approaching;
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					string variant = $"1-{arg}";
					SetStep2(slotIndex, variant);
					string format = LangManager.T("guest.route2.start_approaching");
					string guestName = GetGuestName(slotIndex);
					string text = string.Format(format, guestName);
					SystemLog.Log(text);
				}
			}
		}

		public void SetGuestBareta(int slotIndex)
		{
			//IL_0288: Expected Obj, but got I4
			//IL_0291: Expected Obj, but got I4
			//IL_031c: Expected Obj, but got I4
			//IL_0346: Expected Obj, but got I8
			//IL_0360: Expected Obj, but got I8
			//IL_02ee: Expected Obj, but got I4
			//IL_02f7: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B05]");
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
			GuestGameState guest = gameStateManager.State.GetGuest(slotIndex);
			if (guest == null || !guest.isOccupied || guest.face1State == GuestFace1State.Bareta)
			{
				return;
			}
			if (!guest.route1Used)
			{
				guest.SetRoute1Outcome(Route1Outcome.Fail);
			}
			guest.suspicion = 100f;
			guest.isExposed = true;
			if ((object)ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.PlayDetectSting();
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AFB]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager2 = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null && gameStateManager2.State != null)
			{
				GuestGameState guest2 = gameStateManager2.State.GetGuest(slotIndex);
				if (guest2 != null && guest2.isOccupied)
				{
					guest2.face1State = GuestFace1State.Bareta;
					SetStep1Face(slotIndex, "Bareta");
				}
			}
			string format = LangManager.T("guest.bareta");
			string guestName = GetGuestName(slotIndex);
			string text = string.Format(format, guestName);
			string text2 = "<color=#e05050>" + text + "</color>";
			SystemLog.Log(text2, 4);
			bool flag = guest.gender != GuestGender.F;
			object obj = 0;
			object obj2 = 0;
			if (!flag)
			{
				gameState.reputationDecreased = true;
				string text3 = LangManager.T("guest.bareta.penalty_f");
				string text4 = "<color=#e05050>" + text3 + "</color>";
				SystemLog.Log(text4, 4);
				obj = 0;
				obj2 = 0;
			}
			ObedienceTier tier = gameStateManager.State.GetTier();
			object obj3 = tier - 1;
			if ((nint)obj3 <= 5)
			{
				object obj4 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v178 @ rcx_v24+47789C+v99 @ rcx_v21*4]");
				object obj5 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v174 @ r8_v10 (should have been resolved before IL gen)");
			}
			if (tier >= ObedienceTier.Tier3)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433310");
				CommandExecutor commandExecutor = default;
				commandExecutor?.CheckAndTriggerOrgasm();
			}
		}

		public GuestSlotState GetSlot(int slotIndex)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0062: Expected Obj, but got I4
			object obj = slotIndex - 1;
			if ((nint)obj <= 3)
			{
				GuestSlotState[] array = slots;
				if (slots != null)
				{
					object obj2 = slotIndex - 1;
					return array[obj2];
				}
				return (GuestSlotState)(object)new NullReferenceException();
			}
			return null;
		}

		public void SpawnGuest(int slotIndex, GuestGender gender)
		{
			//IL_01ac: Expected Obj, but got I4
			//IL_0050: Expected Obj, but got I4
			//IL_00f3: Expected Obj, but got I4
			//IL_010a: Unknown result type (might be due to invalid IL or missing references)
			//IL_010f: Expected I4, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B06]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj = slotIndex - 1;
			if ((nint)obj > 3)
			{
				return;
			}
			GuestSlotState[] array = slots;
			object obj2 = slotIndex - 1;
			GuestSlotState guestSlotState = array[obj2];
			if (array[obj2] == null)
			{
				return;
			}
			HideSlotVisuals(array[obj2]);
			bool flag = step3SlotIndex == slotIndex;
			if (step3SlotIndex == slotIndex)
			{
				step3SlotIndex = 0;
			}
			guestSlotState.gender = gender;
			guestSlotState.step = GuestStep.Step1;
			guestSlotState.step1Face = "1";
			guestSlotState.step2Variant = null;
			guestSlotState.step3Variant = null;
			object obj3 = guestSlotState.step - 1;
			if (!flag)
			{
				bool flag2 = (byte)(obj3 - 1) != 0;
				if (!flag)
				{
					if (flag2)
					{
						ShowStep3Visual(array[obj2], flag2);
					}
				}
				else
				{
					ShowStep2Visual(array[obj2], fadeIn: true);
				}
			}
			else
			{
				ShowStep1Visual(array[obj2], fadeIn: true);
			}
			RestackCounterStep2();
		}

		public void RemoveSlot(int slotIndex)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0048: Expected Obj, but got I4
			object obj = slotIndex - 1;
			if ((nint)obj > 3)
			{
				return;
			}
			GuestSlotState[] array = slots;
			object obj2 = slotIndex - 1;
			GuestSlotState guestSlotState = array[obj2];
			if (array[obj2] != null)
			{
				HideSlotVisuals(array[obj2]);
				if (step3SlotIndex == slotIndex)
				{
					step3SlotIndex = 0;
				}
				guestSlotState.gender = GuestGender.None;
				guestSlotState.step1Face = null;
				guestSlotState.step2Variant = null;
				guestSlotState.step3Variant = null;
				RestackCounterStep2();
			}
		}

		public void SetStep1Face(int slotIndex, string faceName)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0048: Expected Obj, but got I4
			//IL_00dd: Expected Obj, but got I4
			//IL_00f4: Unknown result type (might be due to invalid IL or missing references)
			//IL_00f9: Expected Obj, but got Unknown
			object obj = slotIndex - 1;
			if ((nint)obj > 3)
			{
				return;
			}
			GuestSlotState[] array = slots;
			object obj2 = slotIndex - 1;
			GuestSlotState guestSlotState = array[obj2];
			if (array[obj2] == null)
			{
				return;
			}
			bool flag = guestSlotState.step == GuestStep.Step1;
			if (guestSlotState.step != GuestStep.Step1)
			{
				return;
			}
			guestSlotState.step1Face = faceName;
			object obj3 = guestSlotState.step - 1;
			if (!flag)
			{
				object obj4 = obj3 - 1;
				if (!flag)
				{
					if ((nint)obj4 == 1)
					{
						ShowStep3Visual(array[obj2]);
					}
				}
				else
				{
					ShowStep2Visual(array[obj2]);
				}
			}
			else
			{
				ShowStep1Visual(array[obj2]);
			}
		}

		public void SetStep2(int slotIndex, string variant)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0048: Expected Obj, but got I4
			//IL_0205: Expected Obj, but got I4
			//IL_0124: Unknown result type (might be due to invalid IL or missing references)
			//IL_0129: Expected I4, but got Unknown
			object obj = slotIndex - 1;
			if ((nint)obj > 3)
			{
				return;
			}
			GuestSlotState[] array = slots;
			object obj2 = slotIndex - 1;
			GuestSlotState guestSlotState = array[obj2];
			if (array[obj2] == null || !array[obj2].IsOccupied)
			{
				return;
			}
			if ((object)ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.PlayGuestMove();
			}
			HideSlotVisuals(array[obj2]);
			bool flag = step3SlotIndex == slotIndex;
			if (step3SlotIndex == slotIndex)
			{
				step3SlotIndex = 0;
			}
			guestSlotState.step = GuestStep.Step2;
			guestSlotState.step2Variant = variant;
			object obj3 = guestSlotState.step - 1;
			if (!flag)
			{
				bool flag2 = (byte)(obj3 - 1) != 0;
				if (!flag)
				{
					if (flag2)
					{
						ShowStep3Visual(array[obj2], flag2);
					}
				}
				else
				{
					ShowStep2Visual(array[obj2], fadeIn: true);
				}
			}
			else
			{
				ShowStep1Visual(array[obj2], fadeIn: true);
			}
			RestackCounterStep2();
		}

		public bool TryEnterStep3(int slotIndex, string variant)
		{
			//IL_02c3: Expected Obj, but got I4
			//IL_0022: Expected Obj, but got I4
			//IL_02ee: Expected I4, but got Obj
			//IL_01d9: Expected Obj, but got I4
			//IL_01f0: Unknown result type (might be due to invalid IL or missing references)
			//IL_01f5: Expected I4, but got Unknown
			object obj = slotIndex - 1;
			if ((nint)obj <= 3)
			{
				GuestSlotState[] array = slots;
				object obj2 = slotIndex - 1;
				if ((nint)obj2 >= array.Length)
				{
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
				}
				GuestSlotState guestSlotState = array[obj2];
				if (array[obj2] != null && array[obj2].IsOccupied)
				{
					if (step3SlotIndex == 0 || step3SlotIndex == slotIndex)
					{
						if ((object)ReceptionSfxManager.Instance != null)
						{
							ReceptionSfxManager.Instance.PlayGuestMove();
						}
						bool flag = variant == "M_MyDick";
						bool flag2 = !flag;
						if (!flag2)
						{
							flag2 = (object)ReceptionSfxManager.Instance == null;
							if (!flag2)
							{
								ReceptionSfxManager.Instance.PlayMyDick();
							}
						}
						HideSlotVisuals(array[obj2]);
						guestSlotState.step = GuestStep.Step3;
						guestSlotState.step3Variant = variant;
						step3SlotIndex = slotIndex;
						object obj3 = guestSlotState.step - 1;
						if (!flag2)
						{
							bool flag3 = (byte)(obj3 - 1) != 0;
							if (flag2)
							{
								ShowStep2Visual(array[obj2], fadeIn: true);
								RestackCounterStep2();
								return true;
							}
							if (flag3)
							{
								ShowStep3Visual(array[obj2], flag3);
								RestackCounterStep2();
								return true;
							}
						}
						else
						{
							ShowStep1Visual(array[obj2], fadeIn: true);
						}
						RestackCounterStep2();
						return true;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					object arg2 = default;
					string message = $"[Guest] step3 already has slot {arg}. Slot {arg2} entry refused.";
					Debug.LogWarning(message);
				}
			}
			return false;
		}

		public void SetStep3Variant(int slotIndex, string variant)
		{
			//IL_01fe: Expected Obj, but got I4
			//IL_0050: Expected Obj, but got I4
			//IL_0160: Expected Obj, but got I4
			//IL_0177: Unknown result type (might be due to invalid IL or missing references)
			//IL_017c: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B08]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			object obj = slotIndex - 1;
			if ((nint)obj > 3)
			{
				return;
			}
			GuestSlotState[] array = slots;
			object obj2 = slotIndex - 1;
			GuestSlotState guestSlotState = array[obj2];
			if (array[obj2] == null || guestSlotState.step != GuestStep.Step3)
			{
				return;
			}
			bool flag = variant == "M_MyDick";
			bool flag2 = !flag;
			if (!flag2)
			{
				bool flag3 = guestSlotState.step3Variant != variant;
				flag2 = !flag3;
				if (!flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E2F0");
					ReceptionSfxManager receptionSfxManager = default;
					flag2 = (object)receptionSfxManager == null;
					if (!flag2)
					{
						receptionSfxManager.PlayMyDick();
					}
				}
			}
			guestSlotState.step3Variant = variant;
			object obj3 = guestSlotState.step - 1;
			if (!flag2)
			{
				object obj4 = obj3 - 1;
				if (!flag2)
				{
					if ((nint)obj4 == 1)
					{
						ShowStep3Visual(array[obj2]);
					}
				}
				else
				{
					ShowStep2Visual(array[obj2]);
				}
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 185 Invalid \"Jump target not found in method: 0x180477DE0\"");
			throw new NullReferenceException();
		}

		private void HideSlotVisuals(GuestSlotState slot)
		{
			//IL_0027: Expected Obj, but got I4
			//IL_003e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0043: Expected Obj, but got Unknown
			bool flag = slot == null;
			object obj = slot.step - 1;
			if (!flag)
			{
				object obj2 = obj - 1;
				if (!flag)
				{
					if ((nint)obj2 != 1 || !(step3Root != null))
					{
						return;
					}
					Transform transform = step3Root;
					int num = 0;
					int num2 = 0;
					while (true)
					{
						int childCount = transform.childCount;
						if (num2 < childCount)
						{
							Transform child = step3Root.GetChild(num);
							GameObject go = child.gameObject;
							BeginFadeOutThenDeactivate(go);
							transform = step3Root;
							num++;
							num2 = num;
							continue;
						}
						break;
					}
				}
				else
				{
					HideStep2Visual(slot);
				}
			}
			else if (step1Root != null && slot.gender != GuestGender.None)
			{
				bool flag2 = slot.gender != GuestGender.F;
				object arg = "M";
				if (!flag2)
				{
					arg = "F";
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg2 = default;
				string prefix = $"{arg2}_{arg}";
				GameObject gameObject = GameObjectUtils.FindDirectChildStartsWith(step1Root, prefix);
				if (gameObject != null)
				{
					BeginFadeOutThenDeactivate(gameObject);
				}
			}
		}

		private void ApplySlotVisuals(GuestSlotState slot, bool fadeIn = false)
		{
			//IL_0027: Expected Obj, but got I4
			//IL_003e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0043: Expected Obj, but got Unknown
			bool flag = slot == null;
			object obj = slot.step - 1;
			if (!flag)
			{
				object obj2 = obj - 1;
				if (!flag)
				{
					if ((nint)obj2 == 1)
					{
						ShowStep3Visual(slot, fadeIn);
					}
				}
				else
				{
					ShowStep2Visual(slot, fadeIn);
				}
			}
			else
			{
				ShowStep1Visual(slot, fadeIn);
			}
		}

		private void ShowStep1Visual(GuestSlotState slot, bool fadeIn = false)
		{
			if (!(step1Root != null))
			{
				return;
			}
			bool flag = slot.gender != GuestGender.F;
			object arg = "M";
			if (!flag)
			{
				arg = "F";
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			string text = $"{arg2}_{arg}";
			GameObject gameObject = GameObjectUtils.FindDirectChildStartsWith(step1Root, text);
			if (gameObject != null)
			{
				gameObject.SetActive(value: true);
				Transform parent = gameObject.transform;
				GameObject gameObject2 = GameObjectUtils.FindDirectChildStartsWith(parent, "Face");
				if (gameObject2 != null && !string.IsNullOrEmpty(slot.step1Face))
				{
					Transform parent2 = gameObject2.transform;
					SingleSlot singleSlot = new SingleSlot(parent2);
					singleSlot.Set(slot.step1Face);
				}
				if (fadeIn)
				{
					BeginFadeIn(gameObject);
				}
			}
			else
			{
				string message = "[Guest] '" + text + "' not found in step1";
				Debug.LogWarning(message);
			}
		}

		private void HideStep1Visual(GuestSlotState slot)
		{
			if (step1Root != null && slot.gender != GuestGender.None)
			{
				bool flag = slot.gender != GuestGender.F;
				object arg = "M";
				if (!flag)
				{
					arg = "F";
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg2 = default;
				string prefix = $"{arg2}_{arg}";
				GameObject gameObject = GameObjectUtils.FindDirectChildStartsWith(step1Root, prefix);
				if (gameObject != null)
				{
					BeginFadeOutThenDeactivate(gameObject);
				}
			}
		}

		private void ShowStep2Visual(GuestSlotState slot, bool fadeIn = false)
		{
			//IL_0250: Expected Obj, but got I
			if (!(step2Root != null))
			{
				return;
			}
			bool flag = slot.gender != GuestGender.F;
			string text = "M";
			if (!flag)
			{
				text = "F";
			}
			GameObject gameObject = GameObjectUtils.FindDirectChildStartsWith(step2Root, text);
			GameObject go;
			string message;
			if (gameObject != null)
			{
				if (!(slot.step2Variant == "2"))
				{
					Transform parent = gameObject.transform;
					GameObject gameObject2 = GameObjectUtils.FindDirectChildStartsWith(parent, slot.step2Variant);
					if (gameObject2 != null)
					{
						gameObject2.SetActive(value: true);
						go = gameObject2;
						goto IL_025d;
					}
					message = "[Guest] '" + slot.step2Variant + "' not found in step2/" + text;
				}
				else
				{
					Transform parent2 = gameObject.transform;
					GameObject gameObject3 = GameObjectUtils.FindDirectChildStartsWith(parent2, "2");
					if (gameObject3 != null)
					{
						gameObject3.SetActive(value: false);
						Transform parent3 = gameObject.transform;
						GameObject gameObject4 = UnityEngine.Object.Instantiate(gameObject3, parent3);
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg = default;
						string text2 = $"2_inst_slot{arg}";
						gameObject4.name = text2;
						gameObject4.SetActive(value: true);
						((Dictionary<int, object>)(object)step2Instances)[slot.slotIndex] = gameObject4;
						bool flag2 = counterStep2Queue.Contains(slot.slotIndex);
						go = gameObject4;
						if (!flag2)
						{
							((Dictionary<int, GameObject>)(object)counterStep2Queue)[slot.slotIndex] = (GameObject)0;
							go = gameObject4;
						}
						goto IL_025d;
					}
					message = "[Guest] original '2' not found in step2/" + text;
				}
			}
			else
			{
				message = "[Guest] gender '" + text + "' not found in step2";
			}
			Debug.LogWarning(message);
			return;
			IL_025d:
			if (fadeIn)
			{
				BeginFadeIn(go);
			}
		}

		private void HideStep2Visual(GuestSlotState slot)
		{
			if (!(step2Root != null) || string.IsNullOrEmpty(slot.step2Variant))
			{
				return;
			}
			if (!(slot.step2Variant == "2"))
			{
				bool flag = slot.gender != GuestGender.F;
				string prefix = "M";
				if (!flag)
				{
					prefix = "F";
				}
				GameObject gameObject = GameObjectUtils.FindDirectChildStartsWith(step2Root, prefix);
				if (gameObject != null)
				{
					Transform parent = gameObject.transform;
					GameObject gameObject2 = GameObjectUtils.FindDirectChildStartsWith(parent, slot.step2Variant);
					if (gameObject2 != null)
					{
						BeginFadeOutThenDeactivate(gameObject2);
					}
				}
				return;
			}
			if (((Dictionary<int, object>)(object)step2Instances).TryGetValue(slot.slotIndex, out object value))
			{
				if ((UnityEngine.Object)value != null)
				{
					CancelFade((GameObject)value);
					SpriteRenderer[] componentsInChildren = ((GameObject)value).GetComponentsInChildren<SpriteRenderer>(true);
					bool deactivateAtEnd = default;
					bool destroyAtEnd = default;
					IEnumerator routine = FadeRoutine((GameObject)value, componentsInChildren, 0f, deactivateAtEnd, destroyAtEnd);
					Coroutine value2 = StartCoroutine(routine);
					((Dictionary<object, object>)(object)fadeRoutines)[value] = value2;
				}
				bool flag2 = ((Dictionary<int, object>)(object)step2Instances).Remove(slot.slotIndex);
			}
			bool flag3 = counterStep2Queue.Remove(slot.slotIndex);
		}

		private void ShowStep3Visual(GuestSlotState slot, bool fadeIn = false)
		{
			if (!(step3Root != null) || string.IsNullOrEmpty(slot.step3Variant))
			{
				return;
			}
			Transform transform = step3Root;
			int num = 0;
			int num2 = 0;
			while (true)
			{
				int childCount = transform.childCount;
				if (num >= childCount)
				{
					break;
				}
				Transform child = step3Root.GetChild(num2);
				GameObject gameObject = child.gameObject;
				gameObject.SetActive(value: false);
				transform = step3Root;
				num2++;
				num = num2;
			}
			GameObject gameObject2 = GameObjectUtils.FindDirectChildStartsWith(step3Root, slot.step3Variant);
			if (gameObject2 != null)
			{
				gameObject2.SetActive(value: true);
				SpriteRenderer[] componentsInChildren = gameObject2.GetComponentsInChildren<SpriteRenderer>(includeInactive: true);
				int num3 = 0;
				for (int num4 = 0; num4 < componentsInChildren.Length; num4 = num3)
				{
					componentsInChildren[num3].sortingOrder = 1100;
					num3++;
				}
				if (fadeIn)
				{
					BeginFadeIn(gameObject2);
				}
			}
			else
			{
				string message = "[Guest] '" + slot.step3Variant + "' not found in step3";
				Debug.LogWarning(message);
			}
		}

		private void HideStep3Visual(GuestSlotState slot)
		{
			if (!(step3Root != null))
			{
				return;
			}
			Transform transform = step3Root;
			int num = 0;
			int num2 = 0;
			while (true)
			{
				int childCount = transform.childCount;
				if (num < childCount)
				{
					Transform child = step3Root.GetChild(num2);
					GameObject go = child.gameObject;
					BeginFadeOutThenDeactivate(go);
					transform = step3Root;
					num2++;
					num = num2;
					continue;
				}
				break;
			}
		}

		private unsafe void BeginFadeIn(GameObject go)
		{
			//IL_0118: Expected Obj, but got I4
			//IL_0121: Expected Obj, but got I4
			//IL_009e: Expected VT, but got Ref
			//IL_00ad: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b2: Expected Obj, but got Unknown
			if (!(go != null))
			{
				return;
			}
			CancelFade(go);
			SpriteRenderer[] componentsInChildren = go.GetComponentsInChildren<SpriteRenderer>(includeInactive: true);
			object obj = 0;
			object obj2 = 0;
			object obj3 = default;
			while ((nint)obj2 < componentsInChildren.Length)
			{
				if (componentsInChildren[obj] != null)
				{
					Color color = componentsInChildren[obj].color;
					componentsInChildren[obj].color = (Color)(&obj3);
				}
				obj++;
				obj2 = obj;
			}
			bool deactivateAtEnd = default;
			bool destroyAtEnd = default;
			IEnumerator routine = FadeRoutine(go, componentsInChildren, 1f, deactivateAtEnd, destroyAtEnd);
			Coroutine value = StartCoroutine(routine);
			((Dictionary<object, object>)(object)fadeRoutines)[(object)go] = value;
		}

		private void BeginFadeOutThenDeactivate(GameObject go)
		{
			if (go != null && go.activeSelf)
			{
				CancelFade(go);
				SpriteRenderer[] componentsInChildren = go.GetComponentsInChildren<SpriteRenderer>(includeInactive: true);
				bool deactivateAtEnd = default;
				bool destroyAtEnd = default;
				IEnumerator routine = FadeRoutine(go, componentsInChildren, 0f, deactivateAtEnd, destroyAtEnd);
				Coroutine value = StartCoroutine(routine);
				((Dictionary<object, object>)(object)fadeRoutines)[(object)go] = value;
			}
		}

		private void BeginFadeOutThenDestroy(GameObject go)
		{
			if (go != null)
			{
				CancelFade(go);
				SpriteRenderer[] componentsInChildren = go.GetComponentsInChildren<SpriteRenderer>(includeInactive: true);
				bool deactivateAtEnd = default;
				bool destroyAtEnd = default;
				IEnumerator routine = FadeRoutine(go, componentsInChildren, 0f, deactivateAtEnd, destroyAtEnd);
				Coroutine value = StartCoroutine(routine);
				((Dictionary<object, object>)(object)fadeRoutines)[(object)go] = value;
			}
		}

		private void CancelFade(GameObject go)
		{
			if (((Dictionary<object, object>)(object)fadeRoutines).TryGetValue((object)go, out object value))
			{
				if (value != null)
				{
					StopCoroutine((Coroutine)value);
				}
				bool flag = ((Dictionary<object, object>)(object)fadeRoutines).Remove((object)go);
			}
		}

		[IteratorStateMachine(typeof(_003CFadeRoutine_003Ed__50))]
		private IEnumerator FadeRoutine(GameObject go, SpriteRenderer[] renderers, float to, bool deactivateAtEnd, bool destroyAtEnd)
		{
			_003CFadeRoutine_003Ed__50 obj = new _003CFadeRoutine_003Ed__50(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.go = go;
				obj.renderers = renderers;
				bool deactivateAtEnd2 = default;
				obj.deactivateAtEnd = deactivateAtEnd2;
				bool destroyAtEnd2 = default;
				obj.destroyAtEnd = destroyAtEnd2;
				obj.to = to;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private unsafe void SetFadeAlpha(SpriteRenderer[] renderers, float a)
		{
			//IL_00a6: Expected Obj, but got I4
			//IL_00af: Expected Obj, but got I4
			//IL_007c: Expected VT, but got Ref
			//IL_008a: Unknown result type (might be due to invalid IL or missing references)
			//IL_008f: Expected Obj, but got Unknown
			object obj = 0;
			object obj2 = 0;
			float num = default;
			while ((nint)obj2 < renderers.Length)
			{
				if (renderers[obj] != null)
				{
					Color color = renderers[obj].color;
					renderers[obj].color = (Color)(&num);
				}
				obj++;
				obj2 = obj;
			}
		}

		private unsafe void RestackCounterStep2()
		{
			//IL_0017: Expected VT, but got I4
			//IL_00f8: Expected VT, but got Ref
			//IL_011c: Expected Obj, but got I
			//IL_013c: Expected Obj, but got I4
			//IL_0173: Unknown result type (might be due to invalid IL or missing references)
			//IL_0178: Expected I4, but got Unknown
			//IL_0197: Unknown result type (might be due to invalid IL or missing references)
			//IL_019c: Expected Obj, but got Unknown
			List<int> list = counterStep2Queue;
			int num = 0;
			Vector3 value = (Vector3)0;
			int num2 = 0;
			object obj = default;
			object obj4 = default;
			while (true)
			{
				int num3 = num2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v168 @ rax_v8 (System.Collections.Generic.List`1<System.Int32>)+18]");
				if ((nint)num3 >= (nint)0)
				{
					break;
				}
				int num4 = counterStep2Queue[num];
				if (((Dictionary<int, object>)(object)step2Instances).TryGetValue(num4, out object value2))
				{
					GuestSlotState slot = GetSlot(num4);
					if (slot != null)
					{
						if (((Dictionary<System.Int32Enum, Vector3>)(object)step2OriginalPositions).TryGetValue((System.Int32Enum)slot.gender, out value))
						{
						}
						Transform transform = ((GameObject)value2).transform;
						transform.localPosition = (Vector3)(&obj);
						List<int> list2 = counterStep2Queue;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v64 @ rsi_v6 (System.Collections.Generic.List`1<System.Int32>)+18]");
						object obj2 = -num;
						SpriteRenderer[] componentsInChildren = ((GameObject)value2).GetComponentsInChildren<SpriteRenderer>(true);
						object obj3 = 0;
						while (true)
						{
							bool flag = (nint)obj3 >= componentsInChildren.Length;
							obj = obj4;
							if (flag)
							{
								break;
							}
							int sortingOrder = obj2 + 100;
							componentsInChildren[obj3].sortingOrder = sortingOrder;
							obj3++;
						}
					}
				}
				list = counterStep2Queue;
				num++;
				num2 = num;
			}
		}

		public List<string> GetStep1FaceNames(GuestGender gender, int slotIndex)
		{
			List<string> list = new List<string>();
			if (step1Root != null)
			{
				bool flag = gender != GuestGender.F;
				object arg = "M";
				if (!flag)
				{
					arg = "F";
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg2 = default;
				string prefix = $"{arg2}_{arg}";
				GameObject gameObject = GameObjectUtils.FindDirectChildStartsWith(step1Root, prefix);
				if (gameObject != null)
				{
					if ((object)gameObject != null)
					{
						Transform parent = gameObject.transform;
						GameObject gameObject2 = GameObjectUtils.FindDirectChildStartsWith(parent, "Face");
						if (!(gameObject2 != null))
						{
							goto IL_02a5;
						}
						bool flag2 = (object)gameObject2 == null;
						int num = 0;
						int num2 = 0;
						if (!flag2)
						{
							int num3 = default;
							while (true)
							{
								Transform transform = gameObject2.transform;
								if ((object)transform == null)
								{
									break;
								}
								int childCount = transform.childCount;
								if (num2 < childCount)
								{
									Transform transform2 = gameObject2.transform;
									if ((object)transform2 == null)
									{
										break;
									}
									Transform child = transform2.GetChild(num);
									if ((object)child == null)
									{
										break;
									}
									string text = child.name;
									if (list == null)
									{
										break;
									}
									int version = list._version + 1;
									list._version = version;
									string[] items = list._items;
									if (list._items == null)
									{
										break;
									}
									if (list._size >= items.Length)
									{
										((List<object>)(object)list).AddWithResize((object)text);
										num++;
										num2 = num;
									}
									else
									{
										int size = list._size + 1;
										list._size = size;
										items[num3] = text;
										num++;
										num2 = num;
									}
									continue;
								}
								goto IL_02a5;
							}
						}
					}
					return (List<string>)(object)new NullReferenceException();
				}
			}
			goto IL_02a5;
			IL_02a5:
			return list;
		}

		public List<string> GetStep3VariantNames()
		{
			List<string> list = new List<string>();
			if (step3Root != null)
			{
				Transform transform = step3Root;
				int num = 0;
				int num2 = 0;
				int num3 = default;
				while (true)
				{
					int childCount = transform.childCount;
					if (num >= childCount)
					{
						break;
					}
					Transform child = step3Root.GetChild(num2);
					string text = child.name;
					int version = list._version + 1;
					list._version = version;
					string[] items = list._items;
					if (list._size >= items.Length)
					{
						((List<object>)(object)list).AddWithResize((object)text);
					}
					else
					{
						int size = list._size + 1;
						list._size = size;
						if (list._size >= items.Length)
						{
							return (List<string>)(object)new IndexOutOfRangeException();
						}
						items[num3] = text;
					}
					transform = step3Root;
					num2++;
					num = num2;
				}
			}
			return list;
		}

		public GuestController()
		{
			List<int> list = new List<int>();
			counterStep2Queue = list;
			step2Instances = new Dictionary<int, GameObject>();
			fadeRoutines = new Dictionary<GameObject, Coroutine>();
			slots = new GuestSlotState[4];
			step2OriginalPositions = new Dictionary<GuestGender, Vector3>();
		}
	}
}
