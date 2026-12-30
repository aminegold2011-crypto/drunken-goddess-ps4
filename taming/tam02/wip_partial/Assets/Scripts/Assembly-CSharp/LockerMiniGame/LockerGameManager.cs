using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace LockerMiniGame
{
	public class LockerGameManager : MonoBehaviour
	{
		private enum State
		{
			Choosing = 0,
			Transition = 1,
			Ready = 2,
			Carrying = 3,
			Failing = 4,
			Unscrewing = 5,
			Finished = 6
		}

		[CompilerGenerated]
		private sealed class _003CBackToCoverRoutine_003Ed__89 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerGameManager _003C_003E4__this;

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
			public _003CBackToCoverRoutine_003Ed__89(int _003C_003E1__state)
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
				//IL_0127: Expected I4, but got I8
				//IL_031a: Expected Obj, but got I4
				//IL_0323: Expected Obj, but got I4
				//IL_0336: Expected I4, but got Obj
				//IL_01df: Unknown result type (might be due to invalid IL or missing references)
				//IL_01e4: Expected Obj, but got Unknown
				LockerGameManager lockerGameManager = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					lockerGameManager._state = State.Transition;
					if ((bool)lockerGameManager.backToCoverButton)
					{
						GameObject gameObject = lockerGameManager.backToCoverButton.gameObject;
						gameObject.SetActive(value: false);
					}
					bool flag = lockerGameManager.hintText;
					_003C_003E2__current = new _003CFadeCover_003Ed__122(0)
					{
						_003C_003E1__state = 0,
						_003C_003E4__this = lockerGameManager,
						to = 1f,
						time = 0.25f
					};
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					MazePath[] paths = lockerGameManager.paths;
					object obj = 0;
					object obj2 = 0;
					while ((nint)obj2 < paths.Length)
					{
						if ((nint)obj < paths.Length)
						{
							if ((bool)paths[obj])
							{
								GameObject gameObject2 = paths[obj].gameObject;
								gameObject2.SetActive(value: false);
							}
							obj++;
							obj2 = obj;
							continue;
						}
						IndexOutOfRangeException ex = new IndexOutOfRangeException();
						return (byte)(int)ex != 0;
					}
					lockerGameManager._active = null;
					lockerGameManager._state = State.Choosing;
					if ((bool)lockerGameManager.backToCoverButton)
					{
						GameObject gameObject3 = lockerGameManager.backToCoverButton.gameObject;
						gameObject3.SetActive(value: false);
					}
					if ((bool)lockerGameManager.hintText)
					{
						string text = LockerTexts.Get("locker.hint.choose");
						lockerGameManager.hintText.text = text;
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
		private sealed class _003CExitRoutine_003Ed__100 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerGameManager _003C_003E4__this;

			public string scene;

			public LockerReturn returnMode;

			private float _003CbgmStart_003E5__2;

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
			public _003CExitRoutine_003Ed__100(int _003C_003E1__state)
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
				//IL_01ff: Expected I4, but got I8
				//IL_045c: Expected I4, but got Obj
				//IL_00a1: Expected Obj, but got I4
				//IL_01c0: Expected F4, but got I4
				//IL_01c9: Expected F4, but got I4
				//IL_04f4: Expected I4, but got Obj
				//IL_010d: Expected I, but got Obj
				//IL_011d: Expected Obj, but got I
				//IL_03db: Expected I, but got Obj
				//IL_03eb: Expected F4, but got I
				//IL_03fb: Expected Obj, but got I
				//IL_040d: Expected VT, but got Ref
				//IL_01a7: Expected F4, but got I4
				//IL_02c8: Expected VT, but got Ref
				LockerGameManager lockerGameManager = _003C_003E4__this;
				float num2;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_044e;
					}
					if ((bool)lockerGameManager.resultRoot)
					{
						if ((object)lockerGameManager.resultRoot == null)
						{
							goto IL_044e;
						}
						lockerGameManager.resultRoot.SetActive(value: false);
						object obj = 0;
					}
					if ((bool)lockerGameManager.flash)
					{
						Image flash = lockerGameManager.flash;
						if ((object)lockerGameManager.flash == null)
						{
							goto IL_044e;
						}
						nint num = (nint)flash;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v551 @ r8_v16 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
						object obj = 0;
						lockerGameManager.flash.raycastTarget = true;
					}
					if ((bool)lockerGameManager._bgmSrc)
					{
						if ((object)lockerGameManager._bgmSrc == null)
						{
							goto IL_044e;
						}
						float volume = lockerGameManager._bgmSrc.volume;
						_003CbgmStart_003E5__2 = volume;
						num2 = 0f;
					}
					else
					{
						_003CbgmStart_003E5__2 = 0f;
						num2 = 0f;
						float volume = 0f;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0440;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_044e;
					}
					bool flag = 0.01f > lockerGameManager.exitFadeTime;
					float volume = 0.01f;
					if (!flag)
					{
						volume = lockerGameManager.exitFadeTime;
					}
					float num3 = deltaTime / volume;
					num2 = num3 + _003Ct_003E5__3;
				}
				_003Ct_003E5__3 = num2;
				object obj2 = default;
				if (1f > num2)
				{
					if ((bool)lockerGameManager.flash)
					{
						if ((object)lockerGameManager.flash == null)
						{
							goto IL_044e;
						}
						lockerGameManager.flash.color = (Color)(&obj2);
					}
					if ((bool)lockerGameManager._bgmSrc)
					{
						if ((object)lockerGameManager._bgmSrc == null)
						{
							goto IL_044e;
						}
						float num4 = 1f - _003Ct_003E5__3;
						float volume2 = num4 * _003CbgmStart_003E5__2;
						lockerGameManager._bgmSrc.volume = volume2;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if ((bool)lockerGameManager.flash)
				{
					Image flash2 = lockerGameManager.flash;
					if ((object)lockerGameManager.flash == null)
					{
						goto IL_044e;
					}
					nint num5 = (nint)flash2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44AA0]");
					float volume = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v659 @ r8_v5 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
					object obj = 0;
					lockerGameManager.flash.color = (Color)(&obj2);
				}
				object obj3 = default;
				object arg = (LockerResult)obj3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg2 = default;
				string message = $"[LockerMiniGame] Result {arg}, stage {arg2}. Loading {scene}.";
				Debug.Log(message);
				LockerFlow.Pending = returnMode;
				SceneManager.LoadScene(scene);
				goto IL_0440;
				IL_044e:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0440:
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
		private sealed class _003CFadeCover_003Ed__122 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerGameManager _003C_003E4__this;

			public float to;

			public float from;

			public float time;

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
			public _003CFadeCover_003Ed__122(int _003C_003E1__state)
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
				//IL_0138: Expected I4, but got I8
				//IL_02c3: Expected I4, but got Obj
				//IL_020d: Expected F4, but got I4
				LockerGameManager lockerGameManager = _003C_003E4__this;
				float num2;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						if (!lockerGameManager.cover)
						{
							goto IL_02af;
						}
						if ((object)lockerGameManager.cover != null)
						{
							bool flag = to < 0.5f;
							float num = to - 0.5f;
							bool flag2 = num == 0f;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							bool blocksRaycasts = flag4 & flag3;
							lockerGameManager.cover.blocksRaycasts = blocksRaycasts;
							_003Ct_003E5__2 = 0f;
							num2 = _003Ct_003E5__2;
							goto IL_018c;
						}
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_02af;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					float num3 = deltaTime / time;
					num2 = (_003Ct_003E5__2 = num3 + _003Ct_003E5__2);
					if ((object)_003C_003E4__this != null)
					{
						goto IL_018c;
					}
				}
				goto IL_02b5;
				IL_018c:
				if (1f > num2)
				{
					float num4 = _003Ct_003E5__2;
					if (!(0f > _003Ct_003E5__2))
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
					if ((object)lockerGameManager.cover != null)
					{
						float num5 = to - from;
						float num6 = num5 * num4;
						float alpha = num6 + from;
						lockerGameManager.cover.alpha = alpha;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)lockerGameManager.cover != null)
				{
					lockerGameManager.cover.alpha = to;
					goto IL_02af;
				}
				goto IL_02b5;
				IL_02b5:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_02af:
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
		private sealed class _003CFailRoutine_003Ed__91 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerGameManager _003C_003E4__this;

			private ScrewView _003Cs_003E5__2;

			private Vector2 _003Ca_003E5__3;

			private Vector2 _003Cb_003E5__4;

			private float _003Ct_003E5__5;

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
			public _003CFailRoutine_003Ed__91(int _003C_003E1__state)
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
				//IL_043d: Expected I4, but got I8
				//IL_0688: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_009a: Expected I4, but got I8
				//IL_0052: Expected I4, but got I8
				//IL_0110: Expected VT, but got F4
				//IL_02a7: Expected VT, but got Ref
				//IL_01fc: Expected F4, but got I4
				//IL_05a7: Expected VT, but got Ref
				//IL_0304: Expected VT, but got Ref
				//IL_05ec: Expected VT, but got I
				//IL_0233: Expected VT, but got Ref
				LockerGameManager lockerGameManager = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				float x = default;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj != 1)
						{
							goto IL_06b1;
						}
						_003C_003E1__state = -1;
						float deltaTime = Time.deltaTime;
						float num = deltaTime * 4f;
						float num2 = num + _003Ct_003E5__5;
						_003Ct_003E5__5 = num2;
						goto IL_06bf;
					}
					_003C_003E1__state = -1;
					if ((object)_003Cs_003E5__2 != null)
					{
						Transform transform = _003Cs_003E5__2.transform;
						if ((object)transform != null)
						{
							Vector3 localPosition = transform.localPosition;
							ScrewView screwView = _003Cs_003E5__2;
							_003Ca_003E5__3 = (Vector2)localPosition.x;
							if ((object)_003Cs_003E5__2 != null)
							{
								_003Cb_003E5__4 = screwView.HomeLocalPosition;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v83 (LockerMiniGame.ScrewView)+44]");
								_ = 0;
								_003Ct_003E5__5 = 0f;
								x = localPosition.x;
								goto IL_06bf;
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						lockerGameManager._state = State.Failing;
						if (!lockerGameManager.backToCoverButton)
						{
							goto IL_04f5;
						}
						if ((object)lockerGameManager.backToCoverButton != null)
						{
							GameObject gameObject = lockerGameManager.backToCoverButton.gameObject;
							if ((object)gameObject != null)
							{
								gameObject.SetActive(value: false);
								goto IL_04f5;
							}
						}
					}
				}
				goto IL_067a;
				IL_03bc:
				if ((bool)lockerGameManager.hintText)
				{
					string text = LockerTexts.Get("locker.hint.ready");
					if ((object)lockerGameManager.hintText == null)
					{
						goto IL_067a;
					}
					lockerGameManager.hintText.text = text;
				}
				goto IL_06b1;
				IL_06b1:
				return false;
				IL_0863:
				return true;
				IL_067a:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_06bf:
				if (1f > _003Ct_003E5__5)
				{
					if ((object)_003Cs_003E5__2 != null)
					{
						Transform transform2 = _003Cs_003E5__2.transform;
						float num3 = _003Ct_003E5__5;
						if (!(0f > _003Ct_003E5__5))
						{
							if (num3 > 1f)
							{
								num3 = 1f;
							}
						}
						else
						{
							num3 = 0f;
						}
						float num4 = 1f - num3;
						float num5 = num4 * num4;
						float num6 = 1f - num5;
						if (0f > num6 || num6 > 1f)
						{
						}
						if ((object)transform2 != null)
						{
							transform2.localPosition = (Vector3)(&x);
							_003C_003E2__current = null;
							_003C_003E1__state = 2;
							goto IL_0863;
						}
					}
				}
				else if ((object)_003Cs_003E5__2 != null)
				{
					Transform transform3 = _003Cs_003E5__2.transform;
					if ((object)transform3 != null)
					{
						transform3.localPosition = (Vector3)(&x);
						ScrewView screwView2 = _003Cs_003E5__2;
						if ((object)_003Cs_003E5__2 != null && (object)screwView2.image != null)
						{
							screwView2.image.color = (Color)(&x);
							if ((object)_003C_003E4__this != null)
							{
								lockerGameManager._state = State.Ready;
								if (!lockerGameManager.backToCoverButton)
								{
									goto IL_03bc;
								}
								if ((object)lockerGameManager.backToCoverButton != null)
								{
									GameObject gameObject2 = lockerGameManager.backToCoverButton.gameObject;
									if ((object)gameObject2 != null)
									{
										gameObject2.SetActive(value: true);
										goto IL_03bc;
									}
								}
							}
						}
					}
				}
				goto IL_067a;
				IL_04f5:
				if ((bool)lockerGameManager.hintText)
				{
					string text2 = LockerTexts.Get("locker.hint.fail");
					if ((object)lockerGameManager.hintText == null)
					{
						goto IL_067a;
					}
					lockerGameManager.hintText.text = text2;
				}
				float elapsed = lockerGameManager._elapsed + lockerGameManager.failTimePenalty;
				int failCount = lockerGameManager._failCount + 1;
				lockerGameManager._failCount = failCount;
				lockerGameManager._elapsed = elapsed;
				Cursor.visible = true;
				_003C_003E4__this.Play(lockerGameManager.sfxFail);
				_003Cs_003E5__2 = lockerGameManager._active;
				ScrewView screwView3 = _003Cs_003E5__2;
				if ((object)_003Cs_003E5__2 != null && (object)screwView3.image != null)
				{
					screwView3.image.color = (Color)(&x);
					_003CFlashRoutine_003Ed__123 obj2 = new _003CFlashRoutine_003Ed__123(0);
					if (obj2 != null)
					{
						obj2._003C_003E4__this = _003C_003E4__this;
						obj2.peak = 0.35f;
						obj2.time = 0.35f;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45130]");
						obj2.c = (Color)0;
						Coroutine coroutine = _003C_003E4__this.StartCoroutine(obj2);
						_003CShakeRoutine_003Ed__124 obj3 = new _003CShakeRoutine_003Ed__124(0);
						if (obj3 != null)
						{
							obj3._003C_003E4__this = _003C_003E4__this;
							obj3.time = 0.3f;
							obj3.power = 10f;
							Coroutine coroutine2 = _003C_003E4__this.StartCoroutine(obj3);
							WaitForSeconds waitForSeconds = new WaitForSeconds(0.45f);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 1;
							goto IL_0863;
						}
					}
				}
				goto IL_067a;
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
		private sealed class _003CFlashRoutine_003Ed__123 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerGameManager _003C_003E4__this;

			public Color c;

			public float peak;

			public float time;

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
			public _003CFlashRoutine_003Ed__123(int _003C_003E1__state)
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
				//IL_00a4: Expected I4, but got I8
				//IL_01dd: Expected I4, but got Obj
				//IL_01ca: Expected VT, but got Ref
				//IL_0159: Expected VT, but got Ref
				LockerGameManager lockerGameManager = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_01cf;
					}
					if (!lockerGameManager.flash)
					{
						goto IL_0209;
					}
					_003Ct_003E5__2 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0209;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					float num = deltaTime / time;
					float num2 = num + _003Ct_003E5__2;
					_003Ct_003E5__2 = num2;
				}
				object obj = default;
				if (1f > _003Ct_003E5__2)
				{
					float num3 = 1f - _003Ct_003E5__2;
					float num4 = num3 * peak;
					if ((object)_003C_003E4__this != null && (object)lockerGameManager.flash != null)
					{
						lockerGameManager.flash.color = (Color)(&obj);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else
				{
					_ = 0;
					if ((object)_003C_003E4__this != null && (object)lockerGameManager.flash != null)
					{
						lockerGameManager.flash.color = (Color)(&obj);
						goto IL_0209;
					}
				}
				goto IL_01cf;
				IL_0209:
				return false;
				IL_01cf:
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
		private sealed class _003COpenCoverRoutine_003Ed__93 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerGameManager _003C_003E4__this;

			private RectTransform _003Crt_003E5__2;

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
			public _003COpenCoverRoutine_003Ed__93(int _003C_003E1__state)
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
				//IL_053a: Expected Obj, but got I4
				//IL_04a4: Expected I4, but got I8
				//IL_000e: Unknown result type (might be due to invalid IL or missing references)
				//IL_0013: Expected Obj, but got Unknown
				//IL_0423: Expected I4, but got I8
				//IL_002a: Unknown result type (might be due to invalid IL or missing references)
				//IL_002f: Expected Obj, but got Unknown
				//IL_00f3: Expected I4, but got I8
				//IL_0046: Unknown result type (might be due to invalid IL or missing references)
				//IL_004b: Expected Obj, but got Unknown
				//IL_00a6: Expected I4, but got I8
				//IL_0091: Expected I4, but got I8
				//IL_020a: Unknown result type (might be due to invalid IL or missing references)
				//IL_020f: Expected Obj, but got Unknown
				//IL_02e7: Expected VT, but got F4
				//IL_02f0: Expected VT, but got Ref
				//IL_0313: Expected F4, but got I4
				//IL_032b: Expected Obj, but got Ref
				//IL_0348: Expected VT, but got Ref
				Component component = (Component)_003C_003E1__state;
				LockerGameManager lockerGameManager = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				bool result;
				Component typeFromHandle;
				NullReferenceException ex;
				if (!flag)
				{
					component = (Component)(component - 1);
					if (!flag)
					{
						component = (Component)(component - 1);
						if (!flag)
						{
							object obj = component - 1;
							if (!flag)
							{
								bool flag2 = (nint)obj != 1;
								result = false;
								if (!flag2)
								{
									_003C_003E1__state = -1;
									return false;
								}
								goto IL_0563;
							}
							_003C_003E1__state = -1;
							float deltaTime = Time.deltaTime;
							float num = deltaTime / 0.9f;
							float num2 = num + _003Ct_003E5__3;
							_003Ct_003E5__3 = num2;
							component = null;
							goto IL_0568;
						}
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this != null)
						{
							component = lockerGameManager.cover;
							if ((object)lockerGameManager.cover != null)
							{
								Transform transform = lockerGameManager.cover.transform;
								if ((object)transform == null)
								{
									_003Crt_003E5__2 = (RectTransform)transform;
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
									typeFromHandle = (Component)(object)typeof(RectTransform);
									if (flag4)
									{
										goto IL_05e8;
									}
									_003Crt_003E5__2 = (RectTransform)transform2;
									bool flag5 = (object)transform.GetType() != typeof(RectTransform);
									Transform transform3 = null;
									if (!flag5)
									{
										transform3 = transform;
									}
									bool flag6 = (object)transform3 == null;
									ex = (NullReferenceException)(object)transform;
									component = (Component)(object)typeof(RectTransform);
									if (flag6)
									{
										goto IL_05f7;
									}
								}
								component = (Component)(this + 40);
								_003Ct_003E5__3 = 0f;
								goto IL_0568;
							}
						}
					}
					else
					{
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this != null)
						{
							_003C_003E4__this.HideAllPaths();
							_003C_003E4__this.Play(lockerGameManager.sfxCleared);
							WaitForSeconds waitForSeconds = new WaitForSeconds(0.25f);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 2;
							return true;
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						_003C_003E4__this.SetState(State.Transition);
						_003C_003E4__this.StopTick();
						IEnumerator enumerator = _003C_003E4__this.FadeCover(0f, 1f, 0.3f);
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 1;
						return true;
					}
				}
				goto IL_0521;
				IL_05f7:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				typeFromHandle = component;
				goto IL_05e8;
				IL_0521:
				ex = new NullReferenceException();
				goto IL_05f7;
				IL_0568:
				if (1f > _003Ct_003E5__3)
				{
					float num3 = _003Ct_003E5__3 * _003Ct_003E5__3;
					bool flag7 = (object)_003C_003E4__this == null;
					float num4 = 1f;
					component = _003Crt_003E5__2;
					if (!flag7)
					{
						float num5 = num3 * 60f;
						num4 = num3 * -1300f;
						float num6 = (float)lockerGameManager._coverHome + num5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (LockerMiniGame.LockerGameManager)+1E4]");
						float num7 = 0f + num4;
						bool flag8 = (object)_003Crt_003E5__2 == null;
						component = _003Crt_003E5__2;
						if (!flag8)
						{
							float num8 = default;
							_003Crt_003E5__2.anchoredPosition = (Vector2)num8;
							float num9 = default;
							Quaternion quaternion = Quaternion.Euler((Vector3)(&num9));
							bool flag9 = (object)_003Crt_003E5__2 == null;
							num5 = 0f;
							num6 = num8;
							num4 = num8;
							object obj2 = default;
							component = (Component)(&obj2);
							if (!flag9)
							{
								_003Crt_003E5__2.localRotation = (Quaternion)(&num9);
								_003C_003E2__current = null;
								_003C_003E1__state = 3;
								result = true;
								goto IL_0563;
							}
						}
					}
				}
				else
				{
					bool flag10 = (object)_003C_003E4__this == null;
					float num4 = 1f;
					if (!flag10)
					{
						bool flag11 = (object)lockerGameManager.cover == null;
						num4 = 1f;
						component = lockerGameManager.cover;
						if (!flag11)
						{
							lockerGameManager.cover.alpha = 0f;
							WaitForSeconds waitForSeconds2 = new WaitForSeconds(0.2f);
							_003C_003E2__current = waitForSeconds2;
							_003C_003E1__state = 4;
							return true;
						}
					}
				}
				goto IL_0521;
				IL_05e8:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				bool result2 = default;
				return result2;
				IL_0563:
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
		private sealed class _003CPunchRoutine_003Ed__125 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Transform tr;

			public float peak;

			public float time;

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
			public _003CPunchRoutine_003Ed__125(int _003C_003E1__state)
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
				//IL_0020: Expected F4, but got I4
				//IL_0056: Expected I4, but got I8
				//IL_013b: Expected I4, but got Obj
				//IL_0121: Expected VT, but got Ref
				//IL_00c5: Invalid comparison between Obj and F4
				//IL_00f0: Expected VT, but got Ref
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = _003C_003E1__state;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					float num = deltaTime / time;
					float num2 = num + _003Ct_003E5__2;
					_003Ct_003E5__2 = num2;
				}
				Vector3 vector = default;
				if (1f > _003Ct_003E5__2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804910F0");
					object obj = default;
					if (0 > (nint)obj || System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)1f))
					{
					}
					if ((object)tr != null)
					{
						tr.localScale = (Vector3)(&vector);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)tr != null)
				{
					tr.localScale = (Vector3)(&vector);
					return false;
				}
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
		private sealed class _003CSelectScrew_003Ed__86 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerGameManager _003C_003E4__this;

			public ScrewView s;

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
			public _003CSelectScrew_003Ed__86(int _003C_003E1__state)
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
				//IL_01f0: Expected I4, but got I8
				//IL_0067: Expected Obj, but got I4
				//IL_0071: Expected Obj, but got I4
				//IL_0252: Expected I4, but got Obj
				//IL_0167: Unknown result type (might be due to invalid IL or missing references)
				//IL_016c: Expected Obj, but got Unknown
				//IL_013c: Expected Obj, but got I
				LockerGameManager lockerGameManager = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003E4__this.SetState(State.Transition);
					lockerGameManager._active = s;
					_003C_003E4__this.Play(lockerGameManager.sfxSelect);
					MazePath[] paths = lockerGameManager.paths;
					object obj = 0;
					object obj2 = 0;
					while (true)
					{
						if ((nint)obj2 < paths.Length)
						{
							if ((nint)obj >= paths.Length)
							{
								break;
							}
							UnityEngine.Object obj3 = paths[obj];
							if ((bool)paths[obj])
							{
								GameObject gameObject = paths[obj].gameObject;
								ScrewView screwView = s;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v73 @ rdi_v6 (UnityEngine.Object)+20]");
								object obj4 = -screwView.index;
								bool active = obj4 == null;
								gameObject.SetActive(active);
							}
							obj++;
							obj2 = obj;
							continue;
						}
						IEnumerator enumerator = _003C_003E4__this.FadeCover(1f, 0f, 0.3f);
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 1;
						return true;
					}
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					_003C_003E4__this.SetState(State.Ready);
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
		private sealed class _003CShakeRoutine_003Ed__124 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerGameManager _003C_003E4__this;

			public float power;

			public float time;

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
			public _003CShakeRoutine_003Ed__124(int _003C_003E1__state)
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
				//IL_00ae: Expected I4, but got I8
				//IL_01d9: Expected I4, but got Obj
				LockerGameManager lockerGameManager = _003C_003E4__this;
				float num;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						if ((bool)lockerGameManager.board)
						{
							_003Ct_003E5__2 = 0f;
							num = _003Ct_003E5__2;
							goto IL_0102;
						}
						goto IL_01bd;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01bd;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					float num2 = deltaTime / time;
					num = (_003Ct_003E5__2 = num2 + _003Ct_003E5__2);
					if ((object)_003C_003E4__this != null)
					{
						goto IL_0102;
					}
				}
				goto IL_01cb;
				IL_01bd:
				return false;
				IL_01cb:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0102:
				Vector2 anchoredPosition = default;
				if (1f > num)
				{
					Vector2 insideUnitCircle = UnityEngine.Random.insideUnitCircle;
					if ((object)lockerGameManager.board != null)
					{
						lockerGameManager.board.anchoredPosition = anchoredPosition;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)lockerGameManager.board != null)
				{
					lockerGameManager.board.anchoredPosition = anchoredPosition;
					goto IL_01bd;
				}
				goto IL_01cb;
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
		private sealed class _003CUnscrewRoutine_003Ed__92 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerGameManager _003C_003E4__this;

			public Vector2 goal;

			private bool _003Clast_003E5__2;

			private ScrewView _003Cs_003E5__3;

			private Transform _003Ctr_003E5__4;

			private Vector2 _003Ca_003E5__5;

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
			public _003CUnscrewRoutine_003Ed__92(int _003C_003E1__state)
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v59 @ rdx_v1+4CCB54+v31 @ rax_v2 (System.Int32)*4]");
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

		public static LockerResult LastResult = LockerResult.None;

		public static int LastClearStage = -1;

		public static float LastElapsed;

		[Header("Timing (seconds): end time of each gauge cell, last value = time over")]
		public float[] stageEndTimes = new float[6] { 40f, 60f, 70f, 80f, 90f, 100f };

		[Tooltip("Text key prefix for the status panel. Cell i shows key prefix + (i + 1)")]
		public string stageKeyPrefix = "locker.stage";

		[Tooltip("From this cell on (first cell = 0) the screen edges pulse red")]
		public int dangerFromStage = 4;

		[Header("Collision")]
		[Tooltip("Collision circle radius in source pixels. Half the path width is about 24, so 24+ is impassable")]
		[Range(2f, 23.5f)]
		public float collisionRadius = 8f;

		[Tooltip("The screw is removed when its centre gets this close to the goal centre (source pixels)")]
		public float goalRadius = 22f;

		[Tooltip("Seconds added to the clock each time the screw leaves the path (0 = none)")]
		public float failTimePenalty;

		[Tooltip("Show the collision circle while playing (for tuning)")]
		public bool showHitbox;

		public bool hideCursorWhileCarrying = true;

		[Header("Scene flow")]
		[Tooltip("Scene to go back to when the minigame ends. The lobby then continues from the locker (LockerLobbyReturn):\ncleared = cut-scene 3 then the dressing room, failed = standing in front of the locker")]
		public string returnScene = "Scenes/Lobby";

		public float exitFadeTime = 0.5f;

		[Header("Skill level")]
		[Tooltip("Maze pictures per skill level (element 0 = LV.1), each Path1-4. Filled by Tools > WRMY > Locker MiniGame - Set Up Skill Levels")]
		public SkillPathSet[] skillPaths = new SkillPathSet[0];

		public Text skillLevelText;

		public Text skillConditionLabel;

		public Text skillConditionText;

		[Tooltip("Skill level used when the scene runs without the main game")]
		[Range(1f, 5f)]
		public int testSkillLevel = 1;

		[Header("Optional hooks")]
		public UnityEvent onCleared = new UnityEvent();

		public UnityEvent onFailed = new UnityEvent();

		[Header("Sound (volumes follow PlayerPrefs BGM / SE like the other minigames)")]
		public AudioClip bgm;

		[Range(0f, 1f)]
		public float bgmVolumeScale = 1f;

		public AudioClip sfxSelect;

		public AudioClip sfxGrab;

		public AudioClip sfxFail;

		public AudioClip sfxUnscrew;

		public AudioClip sfxCleared;

		public AudioClip sfxTimeOver;

		public AudioClip sfxButton;

		[Tooltip("Looping clock tick that fades in from Tick From Stage")]
		public AudioClip tickLoop;

		[Tooltip("Gauge cell where the tick starts (first cell = 0, so 4 = fifth cell)")]
		public int tickFromStage = 4;

		public float tickFadeInTime = 3f;

		[Range(0f, 1f)]
		public float tickVolumeScale = 1f;

		[Header("References (filled by the scene builder)")]
		public RectTransform board;

		public CanvasGroup cover;

		public MazePath[] paths = new MazePath[4];

		public ScrewView[] screws = new ScrewView[4];

		public RectTransform hitbox;

		public TimerGauge gauge;

		public Text timeText;

		public Text stageText;

		public Text screwCountText;

		public Text hintText;

		public Button quitButton;

		public Button backToCoverButton;

		public GameObject resultRoot;

		public Text resultTitle;

		public Text resultBody;

		public Text resultPrimaryLabel;

		public Text resultSecondaryLabel;

		public Button resultPrimary;

		public Button resultSecondary;

		public Image flash;

		public Image dangerVignette;

		private State _state;

		private float _elapsed;

		private bool _paused;

		private bool _leaving;

		private int _stage = -1;

		private int _clearStage;

		private int _removedCount;

		private int _failCount;

		private ScrewView _active;

		private ScrewView _hovered;

		private Vector2 _grabOffset;

		private Camera _uiCamera;

		private Vector2 _boardHome;

		private Vector2 _coverHome;

		private AudioSource _sfxSrc;

		private AudioSource _bgmSrc;

		private AudioSource _tickSrc;

		private float _seVolume;

		private float _bgmVolume;

		private static readonly Color GlowColor;

		private static readonly Color FailTint;

		private float TotalTime
		{
			get
			{
				//IL_0058: Expected Obj, but got I4
				if (stageEndTimes != null)
				{
					float[] array = stageEndTimes;
					if (array.Length != 0)
					{
						object obj = array.Length - 1;
						return array[obj];
					}
				}
				return 100f;
			}
		}

		private bool ClockRunning
		{
			get
			{
				//IL_004e: Expected Obj, but got I4
				if (_state != State.Ready && _state != State.Carrying)
				{
					object obj = _state - 4;
					return obj == null;
				}
				return true;
			}
		}

		private static PlayerData Player
		{
			get
			{
				if (!(DataManager.instance != null))
				{
					return null;
				}
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					return instance.nowPlayer;
				}
				return (PlayerData)(object)new NullReferenceException();
			}
		}

		private int SkillLevel
		{
			get
			{
				PlayerData player = Player;
				if (player != null)
				{
					PlayerData player2 = Player;
					return LockerSkill.Level(player2);
				}
				int num = testSkillLevel;
				if (testSkillLevel >= 1)
				{
					if (num > 5)
					{
						return 5;
					}
				}
				else
				{
					num = 1;
				}
				return num;
			}
		}

		private void Awake()
		{
			//IL_07c0: Expected I4, but got I8
			//IL_00b2: Expected I, but got Obj
			//IL_011a: Expected I, but got Obj
			//IL_01b1: Expected I, but got Obj
			//IL_0235: Expected I, but got Obj
			//IL_03fa: Expected I, but got Obj
			//IL_0347: Expected I, but got Obj
			//IL_026b: Expected I, but got Obj
			//IL_0436: Expected I, but got Obj
			//IL_038d: Expected Obj, but got I4
			//IL_072b: Expected I, but got Obj
			//IL_047c: Expected Obj, but got I4
			//IL_03c1: Expected Obj, but got I4
			//IL_04b9: Expected Obj, but got I4
			//IL_04be: Expected I, but got Obj
			//IL_0697: Unknown result type (might be due to invalid IL or missing references)
			//IL_069c: Expected Obj, but got Unknown
			LastResult = LockerResult.None;
			LastClearStage = -1;
			Canvas canvas;
			UnityEngine.Object obj;
			if ((bool)board)
			{
				bool flag = (object)board == null;
				obj = null;
				if (flag)
				{
					goto IL_06e0;
				}
				Canvas componentInParent = board.GetComponentInParent<Canvas>();
				canvas = componentInParent;
			}
			else
			{
				canvas = null;
			}
			nint num;
			if (canvas != null)
			{
				bool flag2 = (object)canvas == null;
				num = unchecked((nint)null);
				obj = null;
				if (flag2)
				{
					goto IL_06e0;
				}
				Canvas rootCanvas = canvas.rootCanvas;
				canvas = rootCanvas;
			}
			Camera uiCamera;
			if (canvas != null)
			{
				bool flag3 = (object)canvas == null;
				num = unchecked((nint)null);
				obj = null;
				if (flag3)
				{
					goto IL_06e0;
				}
				if (canvas.renderMode != RenderMode.ScreenSpaceOverlay)
				{
					uiCamera = canvas.worldCamera;
					goto IL_06fe;
				}
			}
			uiCamera = null;
			goto IL_06fe;
			IL_06e0:
			NullReferenceException ex = new NullReferenceException();
			goto IL_07c5;
			IL_07c5:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			throw new IndexOutOfRangeException();
			IL_02ff:
			if (!quitButton)
			{
				goto IL_03c6;
			}
			Button button = quitButton;
			bool flag4 = (object)quitButton == null;
			num = unchecked((nint)null);
			obj = null;
			if (!flag4)
			{
				UnityAction call = AskQuit;
				bool flag5 = button.onClick == null;
				object obj2 = 0;
				num = 0;
				obj = this;
				if (!flag5)
				{
					button.onClick.AddListener(call);
					obj2 = 0;
					goto IL_03c6;
				}
			}
			goto IL_06e0;
			IL_03c6:
			LockerUiFx.AddHover(quitButton);
			bool flag6 = backToCoverButton;
			bool flag7 = !flag6;
			num = unchecked((nint)null);
			obj = null;
			if (flag7)
			{
				goto IL_04cb;
			}
			Button button2 = backToCoverButton;
			bool flag8 = (object)backToCoverButton == null;
			float num2 = 1.08f;
			num = unchecked((nint)null);
			obj = null;
			if (!flag8)
			{
				UnityAction unityAction = BackToCover;
				bool flag9 = button2.onClick == null;
				object obj2 = 0;
				num2 = 1.08f;
				num = 0;
				obj = this;
				if (!flag9)
				{
					button2.onClick.AddListener(unityAction);
					obj2 = 0;
					num = unchecked((nint)null);
					obj = (UnityEngine.Object)(object)unityAction;
					goto IL_04cb;
				}
			}
			goto IL_06e0;
			IL_06fe:
			_uiCamera = uiCamera;
			float num3 = default;
			if ((bool)board)
			{
				bool flag10 = (object)board == null;
				num = unchecked((nint)null);
				obj = null;
				if (flag10)
				{
					goto IL_06e0;
				}
				Vector2 vector = (_boardHome = board.anchoredPosition);
				num2 = num3;
				Vector2 vector2 = vector;
			}
			if ((bool)cover)
			{
				bool flag11 = (object)cover == null;
				num = unchecked((nint)null);
				obj = null;
				if (!flag11)
				{
					Transform transform = cover.transform;
					bool flag12 = (object)transform == null;
					num = unchecked((nint)null);
					obj = (UnityEngine.Object)(object)typeof(RectTransform);
					if (!flag12)
					{
						bool flag13 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag13)
						{
							transform2 = transform;
						}
						bool flag14 = (object)transform2 == null;
						num = unchecked((nint)null);
						obj = (UnityEngine.Object)(object)typeof(RectTransform);
						ex = (NullReferenceException)(object)transform;
						if (!flag14)
						{
							bool flag15 = (object)transform.GetType() != typeof(RectTransform);
							RectTransform rectTransform = null;
							if (!flag15)
							{
								rectTransform = (RectTransform)transform;
							}
							Vector2 vector3 = (_coverHome = rectTransform.anchoredPosition);
							num2 = num3;
							Vector2 vector2 = vector3;
							goto IL_02ff;
						}
						goto IL_07c5;
					}
				}
				goto IL_06e0;
			}
			goto IL_02ff;
			IL_04cb:
			ScrewView[] array = screws;
			bool flag16 = screws == null;
			num2 = 1.08f;
			Canvas canvas2 = null;
			UnityEngine.Object obj3 = obj;
			Canvas canvas3 = null;
			if (!flag16)
			{
				while (true)
				{
					if ((nint)canvas3 < array.Length)
					{
						ScrewView[] array2 = screws;
						bool flag17 = screws == null;
						num2 = 1.08f;
						obj = obj3;
						if (flag17)
						{
							break;
						}
						bool flag18 = array2[(object)canvas2];
						bool flag19 = !flag18;
						obj = null;
						if (!flag19)
						{
							ScrewView[] array3 = screws;
							bool flag20 = screws == null;
							num2 = 1.08f;
							obj = null;
							if (flag20)
							{
								break;
							}
							obj = array3[(object)canvas2];
							bool flag21 = (object)array3[(object)canvas2] == null;
							num2 = 1.08f;
							if (flag21)
							{
								break;
							}
							ScrewView[] array4 = screws;
							bool flag22 = screws == null;
							num2 = 1.08f;
							if (flag22)
							{
								break;
							}
							ScrewView screwView = array4[(object)canvas2];
							bool flag23 = (object)array4[(object)canvas2] == null;
							num2 = 1.08f;
							if (flag23)
							{
								break;
							}
							screwView.game = this;
							obj = this;
						}
						array = screws;
						canvas2 = (Canvas)(canvas2 + 1);
						bool flag24 = screws == null;
						num2 = 1.08f;
						if (flag24)
						{
							break;
						}
						obj3 = obj;
						canvas3 = canvas2;
						continue;
					}
					SetupAudio();
					return;
				}
			}
			goto IL_06e0;
		}

		private unsafe void Start()
		{
			//IL_002f: Expected Obj, but got I4
			//IL_0038: Expected Obj, but got I4
			//IL_0199: Unknown result type (might be due to invalid IL or missing references)
			//IL_019e: Expected Obj, but got Unknown
			//IL_0230: Expected Obj, but got I4
			//IL_02b2: Expected I, but got Obj
			//IL_02c2: Expected Obj, but got I
			//IL_02f0: Expected F4, but got I4
			//IL_02f8: Expected Obj, but got Ref
			//IL_030e: Expected I, but got Obj
			//IL_031e: Expected Obj, but got I
			//IL_0331: Expected F4, but got I4
			//IL_018b: Expected Obj, but got I4
			//IL_03be: Expected I, but got Obj
			//IL_03db: Expected Obj, but got I
			//IL_03ea: Expected VT, but got Ref
			//IL_067e: Expected Obj, but got I4
			//IL_054a: Expected Obj, but got I4
			//IL_04af: Expected Obj, but got I4
			//IL_0589: Expected Obj, but got I4
			//IL_06d1: Expected Obj, but got I
			//IL_0755: Expected Obj, but got I
			//IL_064b: Expected Obj, but got I4
			//IL_07d9: Expected Obj, but got I
			//IL_085d: Expected Obj, but got I
			//IL_08e1: Expected Obj, but got I
			//IL_0965: Expected Obj, but got I
			//IL_09e9: Expected Obj, but got I
			//IL_0a6d: Expected Obj, but got I
			//IL_0af1: Expected Obj, but got I
			//IL_0c4f: Expected Obj, but got I4
			//IL_0c58: Expected Obj, but got I4
			//IL_0b75: Expected Obj, but got I
			//IL_0bf9: Expected Obj, but got I
			//IL_0c78: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c7d: Expected Obj, but got Unknown
			//IL_0e85: Expected Obj, but got I4
			//IL_0e50: Expected I, but got Obj
			//IL_0d4e: Expected Obj, but got I4
			//IL_0ead: Expected Obj, but got I4
			//IL_0da2: Expected Obj, but got I4
			//IL_0ef1: Expected Obj, but got I4
			//IL_0dce: Expected Obj, but got I4
			//IL_0f25: Expected Obj, but got I4
			Cursor.lockState = CursorLockMode.None;
			Cursor.visible = true;
			Time.timeScale = 1f;
			ApplySkillPaths();
			MazePath[] array = paths;
			bool flag = paths == null;
			object obj = 0;
			object obj2 = 0;
			object obj4 = default;
			object obj3 = obj4;
			float num = 1f;
			AudioClip audioClip = null;
			LockerGameManager lockerGameManager = this;
			if (!flag)
			{
				object obj5 = default;
				float num5 = default;
				object obj7 = default;
				Text text = default;
				object obj10 = default;
				Text text3 = default;
				object obj13 = default;
				Text text5 = default;
				object obj16 = default;
				Text text7 = default;
				object obj19 = default;
				Text text9 = default;
				object obj22 = default;
				Text text11 = default;
				object obj25 = default;
				Text text13 = default;
				object obj28 = default;
				Text text15 = default;
				object obj31 = default;
				Text text17 = default;
				object obj34 = default;
				Text text19 = default;
				object obj37 = default;
				object obj38 = default;
				object arg = default;
				object arg2 = default;
				while (true)
				{
					if ((nint)obj2 < array.Length)
					{
						if ((bool)array[obj])
						{
							bool flag2 = (object)array[obj] == null;
							obj3 = obj4;
							num = 1f;
							audioClip = null;
							lockerGameManager = (LockerGameManager)(object)array[obj];
							if (flag2)
							{
								break;
							}
							array[obj].Build();
							GameObject gameObject = array[obj].gameObject;
							bool flag3 = (object)gameObject == null;
							obj3 = obj4;
							num = 1f;
							audioClip = null;
							lockerGameManager = (LockerGameManager)(object)array[obj];
							if (flag3)
							{
								break;
							}
							gameObject.SetActive(value: false);
							obj4 = 0;
						}
						obj++;
						obj2 = obj;
						continue;
					}
					if ((bool)resultRoot)
					{
						bool flag4 = (object)resultRoot == null;
						obj3 = obj4;
						num = 1f;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)resultRoot;
						if (flag4)
						{
							break;
						}
						resultRoot.SetActive(value: false);
						obj4 = 0;
					}
					bool flag5 = flash;
					bool flag6 = !flag5;
					num = 1f;
					if (!flag6)
					{
						lockerGameManager = (LockerGameManager)(object)flash;
						bool flag7 = (object)flash == null;
						obj3 = obj4;
						num = 1f;
						audioClip = null;
						if (flag7)
						{
							break;
						}
						nint num2 = (nint)lockerGameManager;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v958 @ r8_v43 (Il2CppClass<LockerMiniGame.LockerGameManager>)+2B0]");
						obj3 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v958 @ r8_v43 (Il2CppClass<LockerMiniGame.LockerGameManager>)+2A8] (should have been resolved before IL gen)");
						lockerGameManager = (LockerGameManager)(object)flash;
						bool flag8 = (object)flash == null;
						num = 0f;
						audioClip = (AudioClip)(&obj5);
						if (flag8)
						{
							break;
						}
						nint num3 = (nint)lockerGameManager;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1008 @ r8_v45 (Il2CppClass<LockerMiniGame.LockerGameManager>)+2D0]");
						obj4 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1008 @ r8_v45 (Il2CppClass<LockerMiniGame.LockerGameManager>)+2C8] (should have been resolved before IL gen)");
						num = 0f;
					}
					if ((bool)dangerVignette)
					{
						Image image = dangerVignette;
						bool flag9 = (object)dangerVignette == null;
						obj3 = obj4;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)typeof(LockerGameManager);
						if (flag9)
						{
							break;
						}
						Color color = dangerVignette.color;
						nint num4 = (nint)image;
						float r = color.r;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1128 @ r8_v41 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
						obj4 = 0;
						dangerVignette.color = (Color)(&obj5);
						num = num5;
					}
					if ((bool)hitbox)
					{
						bool flag10 = (object)hitbox == null;
						obj3 = obj4;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)hitbox;
						if (flag10)
						{
							break;
						}
						GameObject gameObject2 = hitbox.gameObject;
						bool flag11 = (object)gameObject2 == null;
						obj3 = obj4;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)hitbox;
						if (flag11)
						{
							break;
						}
						gameObject2.SetActive(value: false);
						obj4 = 0;
					}
					if ((bool)cover)
					{
						bool flag12 = (object)cover == null;
						obj3 = obj4;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)cover;
						if (flag12)
						{
							break;
						}
						cover.alpha = 1f;
						bool flag13 = (object)cover == null;
						float r = 1f;
						obj3 = 0;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)cover;
						if (flag13)
						{
							break;
						}
						cover.blocksRaycasts = true;
						r = 1f;
						obj4 = 0;
					}
					if ((bool)backToCoverButton)
					{
						bool flag14 = (object)backToCoverButton == null;
						obj3 = obj4;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)backToCoverButton;
						if (flag14)
						{
							break;
						}
						GameObject gameObject3 = backToCoverButton.gameObject;
						bool flag15 = (object)gameObject3 == null;
						obj3 = obj4;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)backToCoverButton;
						if (flag15)
						{
							break;
						}
						gameObject3.SetActive(value: false);
						obj4 = 0;
					}
					Text[] array2 = new Text[11];
					bool flag16 = array2 == null;
					obj3 = obj4;
					audioClip = (AudioClip)11;
					lockerGameManager = (LockerGameManager)(object)typeof(Text[]);
					if (flag16)
					{
						break;
					}
					if ((object)timeText != null)
					{
						object obj6 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1427 @ rdx_v110+40]");
						audioClip = (AudioClip)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag17 = obj7 == null;
						obj3 = obj4;
						lockerGameManager = (LockerGameManager)(object)timeText;
						if (flag17)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw text;
						}
					}
					array2[0] = timeText;
					if ((object)stageText != null)
					{
						object obj8 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1499 @ rdx_v108+40]");
						object obj9 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag18 = obj10 == null;
						obj3 = obj4;
						Text text2 = stageText;
						if (flag18)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw text3;
						}
					}
					array2[1] = stageText;
					if ((object)screwCountText != null)
					{
						object obj11 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1572 @ rdx_v106+40]");
						object obj12 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag19 = obj13 == null;
						obj3 = obj4;
						Text text4 = screwCountText;
						if (flag19)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw text5;
						}
					}
					array2[2] = screwCountText;
					if ((object)hintText != null)
					{
						object obj14 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1645 @ rdx_v104+40]");
						object obj15 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag20 = obj16 == null;
						obj3 = obj4;
						Text text6 = hintText;
						if (flag20)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw text7;
						}
					}
					array2[3] = hintText;
					if ((object)resultTitle != null)
					{
						object obj17 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1718 @ rdx_v102+40]");
						object obj18 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag21 = obj19 == null;
						obj3 = obj4;
						Text text8 = resultTitle;
						if (flag21)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw text9;
						}
					}
					array2[4] = resultTitle;
					if ((object)resultBody != null)
					{
						object obj20 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1765 @ rdx_v100+40]");
						object obj21 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag22 = obj22 == null;
						obj3 = obj4;
						Text text10 = resultBody;
						if (flag22)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw text11;
						}
					}
					array2[5] = resultBody;
					if ((object)resultPrimaryLabel != null)
					{
						object obj23 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1791 @ rdx_v98+40]");
						object obj24 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag23 = obj25 == null;
						obj3 = obj4;
						Text text12 = resultPrimaryLabel;
						if (flag23)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw text13;
						}
					}
					array2[6] = resultPrimaryLabel;
					if ((object)resultSecondaryLabel != null)
					{
						object obj26 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1817 @ rdx_v96+40]");
						object obj27 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag24 = obj28 == null;
						obj3 = obj4;
						Text text14 = resultSecondaryLabel;
						if (flag24)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw text15;
						}
					}
					array2[7] = resultSecondaryLabel;
					if ((object)skillLevelText != null)
					{
						object obj29 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1843 @ rdx_v94+40]");
						object obj30 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag25 = obj31 == null;
						obj3 = obj4;
						Text text16 = skillLevelText;
						if (flag25)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw text17;
						}
					}
					array2[8] = skillLevelText;
					if ((object)skillConditionLabel != null)
					{
						object obj32 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1869 @ rdx_v92+40]");
						object obj33 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag26 = obj34 == null;
						obj3 = obj4;
						Text text18 = skillConditionLabel;
						if (flag26)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw text19;
						}
					}
					array2[9] = skillConditionLabel;
					if ((object)skillConditionText != null)
					{
						object obj35 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1895 @ rdx_v90+40]");
						object obj36 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag27 = obj37 == null;
						obj3 = obj4;
						Text text20 = skillConditionText;
						if (flag27)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw obj38;
						}
					}
					array2[10] = skillConditionText;
					object obj39 = 0;
					object obj40 = 0;
					while ((nint)obj40 < array2.Length)
					{
						LockerTexts.ApplyFont(array2[obj39]);
						obj39++;
						obj40 = obj39;
					}
					UpdateSkillUI();
					if ((bool)bgm && (bool)_bgmSrc)
					{
						lockerGameManager = (LockerGameManager)(object)_bgmSrc;
						bool flag28 = (object)_bgmSrc == null;
						obj3 = obj4;
						audioClip = null;
						if (flag28)
						{
							break;
						}
						audioClip = bgm;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
						bool flag29 = (object)_bgmSrc == null;
						obj3 = 0;
						lockerGameManager = (LockerGameManager)(object)_bgmSrc;
						if (flag29)
						{
							break;
						}
						float r = _bgmVolume * bgmVolumeScale;
						_bgmSrc.volume = r;
						bool flag30 = (object)_bgmSrc == null;
						obj3 = 0;
						lockerGameManager = (LockerGameManager)(object)_bgmSrc;
						if (flag30)
						{
							break;
						}
						_bgmSrc.Play();
						obj4 = 0;
					}
					if ((bool)screwCountText)
					{
						Text text21 = screwCountText;
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						int num6 = CountScrews();
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						string text22 = $"({arg}/{arg2})";
						nint num7 = (nint)text21;
						text21.text = text22;
					}
					UpdateTimeUI(force: true);
					_state = State.Choosing;
					bool flag31 = backToCoverButton;
					bool flag32 = !flag31;
					obj3 = 0;
					if (!flag32)
					{
						bool flag33 = (object)backToCoverButton == null;
						obj3 = 0;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)backToCoverButton;
						if (flag33)
						{
							break;
						}
						GameObject gameObject4 = backToCoverButton.gameObject;
						bool flag34 = (object)gameObject4 == null;
						obj3 = 0;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)backToCoverButton;
						if (flag34)
						{
							break;
						}
						gameObject4.SetActive(value: false);
						obj3 = 0;
					}
					if ((bool)hintText)
					{
						string text23 = LockerTexts.Get("locker.hint.choose");
						bool flag35 = (object)hintText == null;
						audioClip = null;
						lockerGameManager = (LockerGameManager)(object)"locker.hint.choose";
						if (flag35)
						{
							break;
						}
						hintText.text = text23;
					}
					return;
				}
			}
			throw new NullReferenceException();
		}

		private void OnDisable()
		{
			Cursor.visible = true;
		}

		private unsafe void Update()
		{
			//IL_0103: Expected Obj, but got I4
			//IL_027f: Expected Obj, but got I4
			//IL_0210: Expected VT, but got Ref
			//IL_01d7: Expected Obj, but got I4
			//IL_031f: Expected Obj, but got I4
			if (_state == State.Finished || _paused)
			{
				return;
			}
			if (_state == State.Ready || _state == State.Carrying || _state == State.Failing)
			{
				float deltaTime = Time.deltaTime;
				float elapsed = deltaTime + _elapsed;
				_elapsed = elapsed;
			}
			UpdateTimeUI(force: false);
			float num;
			if (stageEndTimes != null)
			{
				float[] array = stageEndTimes;
				if (array.Length != 0)
				{
					object obj = array.Length - 1;
					num = array[obj];
					goto IL_02c6;
				}
			}
			num = 100f;
			goto IL_02c6;
			IL_02c6:
			if (_elapsed < num)
			{
				if (_state == State.Carrying)
				{
					UpdateCarry();
				}
				UpdateScrewVisuals();
				UpdateHitbox();
				if ((bool)dangerVignette)
				{
					if (_stage >= dangerFromStage)
					{
						float[] array2 = stageEndTimes;
						object obj2 = array2.Length - dangerFromStage;
						if ((nint)obj2 >= 1)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm0,ecx\"");
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm6,eax\"");
							object obj3 = 0 / 0;
							float time = Time.time;
							float num2 = (float)obj3 * 3f;
							float num3 = num2 + 4f;
							float num4 = time * num3;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						}
					}
					Color color = dangerVignette.color;
					object obj4 = default;
					dangerVignette.color = (Color)(&obj4);
				}
				UpdateTick();
				return;
			}
			bool flag = stageEndTimes == null;
			float elapsed2 = 100f;
			if (!flag)
			{
				float[] array3 = stageEndTimes;
				bool flag2 = array3.Length == 0;
				elapsed2 = 100f;
				if (!flag2)
				{
					object obj5 = array3.Length - 1;
					elapsed2 = array3[obj5];
				}
			}
			_elapsed = elapsed2;
			UpdateTimeUI(force: false);
			Play(sfxTimeOver);
			Finish(LockerResult.TimeOver);
		}

		public void OnScrewHover(ScrewView s, bool enter)
		{
			if (!enter)
			{
				if (_hovered == s)
				{
					_hovered = null;
				}
			}
			else
			{
				_hovered = s;
			}
		}

		public void OnScrewPressed(ScrewView s, Vector2 screenPos)
		{
			if (_paused || s.Removed)
			{
				return;
			}
			if (_state != State.Choosing)
			{
				if (_state == State.Ready && s == _active)
				{
					Grab(screenPos);
				}
			}
			else
			{
				_003CSelectScrew_003Ed__86 obj = new _003CSelectScrew_003Ed__86(0);
				obj._003C_003E4__this = this;
				obj.s = s;
				Coroutine coroutine = StartCoroutine(obj);
			}
		}

		[IteratorStateMachine(typeof(_003CSelectScrew_003Ed__86))]
		private IEnumerator SelectScrew(ScrewView s)
		{
			_003CSelectScrew_003Ed__86 obj = new _003CSelectScrew_003Ed__86(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.s = s;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void Grab(Vector2 screenPos)
		{
			//IL_009f: Expected VT, but got F4
			if (RectTransformUtility.ScreenPointToLocalPointInRectangle(board, screenPos, _uiCamera, out var localPoint))
			{
				Transform transform = _active.transform;
				Vector3 localPosition = transform.localPosition;
				float num = localPosition.x - (float)localPoint;
				object obj = default;
				float num2 = localPosition.y - (float)obj;
				bool flag = !hideCursorWhileCarrying;
				_grabOffset = (Vector2)num;
				if (!flag)
				{
					Cursor.visible = false;
				}
				Play(sfxGrab);
				_state = State.Carrying;
				if ((bool)backToCoverButton)
				{
					GameObject gameObject = backToCoverButton.gameObject;
					gameObject.SetActive(value: false);
				}
				if ((bool)hintText)
				{
					string text = LockerTexts.Get("locker.hint.carry");
					hintText.text = text;
				}
			}
		}

		public void BackToCover()
		{
			if (_state == State.Ready && !_paused)
			{
				Play(sfxButton);
				_003CBackToCoverRoutine_003Ed__89 obj = new _003CBackToCoverRoutine_003Ed__89(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				Coroutine coroutine = StartCoroutine(obj);
			}
		}

		[IteratorStateMachine(typeof(_003CBackToCoverRoutine_003Ed__89))]
		private IEnumerator BackToCoverRoutine()
		{
			_003CBackToCoverRoutine_003Ed__89 obj = new _003CBackToCoverRoutine_003Ed__89(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private unsafe void UpdateCarry()
		{
			//IL_0283: Expected F8, but got I4
			//IL_028b: Expected F4, but got VT
			//IL_011f: Expected F8, but got I4
			//IL_02aa: Invalid comparison between F4 and Obj
			//IL_0248: Expected VT, but got Ref
			//IL_0205: Expected VT, but got Ref
			//IL_01df: Expected VT, but got Ref
			MazePath mazePath = ActivePath();
			if (!(mazePath != null))
			{
				return;
			}
			Vector2 position = PointerInput.Position;
			if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(board, position, _uiCamera, out var _))
			{
				return;
			}
			Transform transform = _active.transform;
			Vector3 localPosition = transform.localPosition;
			float localUnitsPerPixel = mazePath.LocalUnitsPerPixel;
			Vector2 goal = mazePath.GoalLocal(board);
			float num = localUnitsPerPixel * goalRadius;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804A2640");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtss2sd xmm0,xmm7\"");
			double num2 = Math.Ceiling(0.0);
			bool flag = !(num2 < 1.0);
			double num3 = num2;
			if (!flag)
			{
				num3 = 1.0;
			}
			double num4 = 1.0;
			Vector2 vector = default;
			float num5 = (float)vector;
			object obj2 = default;
			object obj = obj2;
			float num7 = default;
			IEnumerator routine;
			while (true)
			{
				double num6 = num4 / num3;
				if (0.0 > num6 || num6 > 1.0)
				{
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804A2640");
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
				{
					if (mazePath.IsSafe(board, vector, collisionRadius))
					{
						num4++;
						bool flag2 = !(num4 > num3);
						num5 = num;
						obj = obj2;
						if (!flag2)
						{
							Transform transform2 = _active.transform;
							transform2.localPosition = (Vector3)(&num7);
							return;
						}
						continue;
					}
					Transform transform3 = _active.transform;
					transform3.localPosition = (Vector3)(&num7);
					routine = FailRoutine();
					break;
				}
				Transform transform4 = _active.transform;
				transform4.localPosition = (Vector3)(&num7);
				routine = UnscrewRoutine(goal);
				break;
			}
			Coroutine coroutine = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CFailRoutine_003Ed__91))]
		private IEnumerator FailRoutine()
		{
			_003CFailRoutine_003Ed__91 obj = new _003CFailRoutine_003Ed__91(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CUnscrewRoutine_003Ed__92))]
		private IEnumerator UnscrewRoutine(Vector2 goal)
		{
			_003CUnscrewRoutine_003Ed__92 obj = new _003CUnscrewRoutine_003Ed__92(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.goal = goal;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003COpenCoverRoutine_003Ed__93))]
		private IEnumerator OpenCoverRoutine()
		{
			_003COpenCoverRoutine_003Ed__93 obj = new _003COpenCoverRoutine_003Ed__93(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private void TimeOver()
		{
			//IL_0058: Expected Obj, but got I4
			float elapsed;
			if (stageEndTimes != null)
			{
				float[] array = stageEndTimes;
				if (array.Length != 0)
				{
					object obj = array.Length - 1;
					elapsed = array[obj];
					goto IL_0082;
				}
			}
			elapsed = 100f;
			goto IL_0082;
			IL_0082:
			_elapsed = elapsed;
			UpdateTimeUI(force: false);
			Play(sfxTimeOver);
			Finish(LockerResult.TimeOver);
		}

		private unsafe void Finish(LockerResult result)
		{
			//IL_0051: Expected Obj, but got I4
			//IL_0086: Expected Obj, but got I4
			//IL_00a7: Expected I, but got Obj
			//IL_0121: Expected Obj, but got I4
			//IL_01d6: Expected F4, but got I
			//IL_01f0: Expected Obj, but got I4
			//IL_015e: Expected Obj, but got I4
			//IL_0224: Expected I, but got Obj
			//IL_018f: Expected F4, but got I4
			//IL_0194: Expected I, but got Obj
			//IL_027f: Expected Obj, but got I4
			//IL_034f: Expected Obj, but got I4
			//IL_02b2: Expected I, but got Obj
			//IL_02de: Expected VT, but got Ref
			//IL_049a: Expected Obj, but got I4
			//IL_0536: Expected Obj, but got I4
			//IL_0c84: Expected Obj, but got I4
			//IL_03bb: Expected Obj, but got I4
			//IL_0cb8: Expected Obj, but got I4
			//IL_04d2: Expected VT, but got Ref
			//IL_04e0: Expected I, but got Obj
			//IL_03d9: Expected Obj, but got I
			//IL_03f9: Expected Obj, but got I4
			//IL_072d: Expected Ref, but got F4
			//IL_05fe: Expected I, but got Obj
			//IL_0606: Expected Obj, but got Ref
			//IL_056e: Expected VT, but got Ref
			//IL_040f: Expected I, but got Obj
			//IL_041f: Expected VT, but got I
			//IL_0449: Expected VT, but got I
			//IL_062b: Expected Obj, but got Ref
			//IL_077a: Expected I, but got Obj
			//IL_0641: Expected I, but got Obj
			//IL_0651: Expected Obj, but got I
			//IL_0ad2: Expected I, but got Obj
			//IL_0ae2: Expected Obj, but got I
			//IL_0b04: Expected Obj, but got I4
			//IL_0b0c: Expected I, but got Obj
			//IL_0d54: Expected Obj, but got I
			//IL_06c1: Expected Obj, but got I
			//IL_0856: Expected Obj, but got I4
			//IL_085e: Expected Obj, but got Ref
			//IL_0b68: Expected I, but got Obj
			//IL_0b78: Expected Obj, but got I
			//IL_0b9a: Expected Obj, but got I4
			//IL_0ba2: Expected I, but got Obj
			//IL_07b1: Expected Obj, but got I4
			//IL_07b9: Expected I, but got Obj
			//IL_07c2: Expected Obj, but got I4
			//IL_0883: Expected Obj, but got Ref
			//IL_0916: Expected Obj, but got I4
			//IL_07f5: Expected I, but got Obj
			//IL_0821: Expected VT, but got Ref
			//IL_0899: Expected I, but got Obj
			//IL_08a9: Expected Obj, but got I
			//IL_08d3: Expected Obj, but got I4
			//IL_08e3: Expected Obj, but got I
			//IL_08eb: Expected I, but got Obj
			//IL_0955: Expected Obj, but got I
			//IL_0976: Expected Obj, but got Ref
			//IL_0a09: Expected Obj, but got I4
			//IL_098c: Expected I, but got Obj
			//IL_099c: Expected Obj, but got I
			//IL_09c6: Expected Obj, but got I4
			//IL_09d6: Expected Obj, but got I
			StopAllCoroutines();
			_state = State.Finished;
			if ((bool)backToCoverButton)
			{
				Component component = backToCoverButton;
				bool flag = (object)backToCoverButton == null;
				object obj = 0;
				if (!flag)
				{
					GameObject gameObject = backToCoverButton.gameObject;
					bool flag2 = (object)gameObject == null;
					obj = 0;
					if (!flag2)
					{
						gameObject.SetActive(value: false);
						nint num = unchecked((nint)null);
						goto IL_00b1;
					}
				}
				goto IL_0c51;
			}
			goto IL_00b1;
			IL_019e:
			Vector2 vector = default;
			if ((bool)board)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (LockerMiniGame.LockerGameManager)+1DC]");
				float num2 = 0f;
				bool flag3 = (object)board == null;
				object obj = 0;
				Component component = board;
				if (flag3)
				{
					goto IL_0c51;
				}
				board.anchoredPosition = vector;
				Vector2 vector2 = vector;
				nint num = unchecked((nint)null);
			}
			Vector2 vector3 = default;
			if ((bool)flash)
			{
				Image image = flash;
				bool flag4 = (object)flash == null;
				object obj = 0;
				Component component = (Component)(object)typeof(LockerGameManager);
				if (flag4)
				{
					goto IL_0c51;
				}
				Color color = flash.color;
				nint num3 = (nint)image;
				float num2 = color.r;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v954 @ r8_v43 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
				nint num = 0;
				flash.color = (Color)(&vector3);
				Vector2 vector4 = vector;
				Vector2 vector5 = vector;
				vector3 = vector;
				Vector2 vector2 = vector;
			}
			if ((bool)_active)
			{
				ScrewView active = _active;
				bool flag5 = (object)_active == null;
				object obj = 0;
				Component component = _active;
				if (!flag5)
				{
					if (!active.image)
					{
						goto IL_044e;
					}
					component = _active;
					bool flag6 = (object)_active == null;
					obj = 0;
					if (!flag6)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v494 @ rcx_v11 (UnityEngine.Component)+30]");
						component = (Component)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v494 @ rcx_v11 (UnityEngine.Component)+30]");
						bool flag7 = (nint)0 == 0;
						obj = 0;
						if (!flag7)
						{
							nint num4 = (nint)component;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
							Vector2 vector2 = (Vector2)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1264 @ r8_v39 (Il2CppClass<UnityEngine.Component>)+2B0]");
							nint num = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1264 @ r8_v39 (Il2CppClass<UnityEngine.Component>)+2A8] (should have been resolved before IL gen)");
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
							vector3 = (Vector2)0;
							goto IL_044e;
						}
					}
				}
				goto IL_0c51;
			}
			goto IL_044e;
			IL_044e:
			if ((bool)stageText)
			{
				Component component = stageText;
				bool flag8 = (object)stageText == null;
				object obj = 0;
				if (!flag8)
				{
					Transform transform = stageText.transform;
					bool flag9 = (object)transform == null;
					obj = 0;
					component = (Component)(object)typeof(Vector3);
					if (!flag9)
					{
						Vector2 vector2 = Vector3.one;
						transform.localScale = (Vector3)(&vector3);
						vector3 = Vector3.one;
						nint num = unchecked((nint)null);
						goto IL_04ea;
					}
				}
				goto IL_0c51;
			}
			goto IL_04ea;
			IL_0578:
			PlayerData player = Player;
			int num5 = LockerSkill.Record(player, result);
			UpdateSkillUI();
			string text3;
			CultureInfo cultureInfo = default;
			if (num5 > 0)
			{
				object[] array = new object[1];
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
				nint num6 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				bool flag10 = array == null;
				nint num = unchecked((nint)null);
				object obj3 = default;
				object obj2 = (object)(&obj3);
				if (flag10)
				{
					throw new NullReferenceException();
				}
				IntPtr intPtr = default;
				bool flag11 = intPtr == (IntPtr)0;
				obj2 = (object)(&obj3);
				IFormatProvider formatProvider;
				if (!flag11)
				{
					nint num7 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1471 @ rdx_v81 (Il2CppClass<System.Object[]>)+40]");
					obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj4 = default;
					bool flag12 = obj4 == null;
					num6 = intPtr;
					formatProvider = cultureInfo;
					if (flag12)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						IntPtr intPtr2 = default;
						throw intPtr2;
					}
				}
				bool flag13 = array.Length <= 0;
				formatProvider = null;
				if (flag13)
				{
					throw new IndexOutOfRangeException();
				}
				array[0] = (nint)intPtr;
				string text = LockerTexts.Format("locker.skill.up", array);
				string text2 = "\n\n" + text;
				text3 = text2;
			}
			else
			{
				text3 = "";
			}
			cultureInfo = CultureInfo.InvariantCulture;
			float num8 = (float)this + 412f;
			string text4 = ((float*)num8)->ToString("0.0", cultureInfo);
			string body;
			string primary;
			string title;
			UnityAction unityAction;
			nint num13 = default;
			if (result != LockerResult.Cleared)
			{
				bool flag14 = dangerVignette;
				bool flag15 = !flag14;
				nint num = (nint)cultureInfo;
				object obj5;
				if (!flag15)
				{
					Image image2 = dangerVignette;
					bool flag16 = (object)dangerVignette == null;
					obj5 = 0;
					num = (nint)cultureInfo;
					object obj = 0;
					Component component = (Component)(object)typeof(LockerGameManager);
					if (flag16)
					{
						goto IL_0c51;
					}
					Color color2 = dangerVignette.color;
					nint num9 = (nint)image2;
					float num2 = color2.r;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1678 @ r8_v30 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
					num = 0;
					dangerVignette.color = (Color)(&vector3);
					Vector2 vector4 = vector;
					Vector2 vector5 = vector;
					Vector2 vector2 = vector;
				}
				string text5 = LockerTexts.Get("locker.timeover.title");
				object[] array2 = new object[2];
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
				Component component2 = (Component)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				bool flag17 = array2 == null;
				obj5 = 0;
				object obj7 = default;
				object obj6 = (object)(&obj7);
				if (!flag17)
				{
					Component component3 = default;
					bool flag18 = (object)component3 == null;
					obj6 = (object)(&obj7);
					if (!flag18)
					{
						nint num10 = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1733 @ rdx_v67 (Il2CppClass<System.Object[]>)+40]");
						obj6 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj8 = default;
						bool flag19 = obj8 == null;
						component2 = component3;
						obj5 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1733 @ rdx_v67 (Il2CppClass<System.Object[]>)+40]");
						object obj2 = 0;
						nint num6 = (nint)component3;
						if (flag19)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Component component4 = default;
							throw component4;
						}
					}
					bool flag20 = array2.Length <= 0;
					obj5 = 0;
					if (!flag20)
					{
						array2[0] = component3;
						int num11 = CountScrews();
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
						component2 = (Component)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						Component component5 = default;
						bool flag21 = (object)component5 == null;
						object obj9 = default;
						obj6 = (object)(&obj9);
						if (!flag21)
						{
							nint num12 = (nint)array2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1791 @ rdx_v65 (Il2CppClass<System.Object[]>)+40]");
							obj6 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj10 = default;
							bool flag22 = obj10 == null;
							component2 = component5;
							obj5 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1791 @ rdx_v65 (Il2CppClass<System.Object[]>)+40]");
							object obj = 0;
							Component component = component5;
							if (flag22)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								Component component6 = default;
								throw component6;
							}
						}
						bool flag23 = array2.Length <= 1;
						obj5 = 0;
						if (!flag23)
						{
							array2[1] = component5;
							string text6 = LockerTexts.Format("locker.timeover.body", array2);
							string text7 = text6 + text3;
							string text8 = LockerTexts.Get("locker.button.ok");
							unityAction = null;
							body = text7;
							primary = text8;
							num13 = 0;
							title = text5;
							goto IL_0dc7;
						}
					}
					throw new IndexOutOfRangeException();
				}
				throw new NullReferenceException();
			}
			string text9 = LockerTexts.Get("locker.clear.title");
			object[] array3 = new object[2];
			if (text4 != null)
			{
				nint num14 = (nint)array3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1658 @ rdx_v49 (Il2CppClass<System.Object[]>)+40]");
				object obj6 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj11 = default;
				bool flag24 = obj11 == null;
				object obj5 = 0;
				nint num = (nint)cultureInfo;
				Component component2 = (Component)(object)text4;
				if (flag24)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj12 = default;
					throw obj12;
				}
			}
			array3[0] = text4;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj13 = default;
			if (obj13 != null)
			{
				nint num15 = (nint)array3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1746 @ rdx_v47 (Il2CppClass<System.Object[]>)+40]");
				object obj14 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj15 = default;
				bool flag25 = obj15 == null;
				object obj5 = 0;
				nint num = (nint)cultureInfo;
				object obj16 = obj13;
				if (flag25)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj17 = default;
					throw obj17;
				}
			}
			array3[1] = obj13;
			string text10 = LockerTexts.Format("locker.clear.body", array3);
			string text11 = text10 + text3;
			string text12 = LockerTexts.Get("locker.button.continue");
			unityAction = new UnityAction(this, num13);
			body = text11;
			primary = text12;
			num13 = 0;
			title = text9;
			goto IL_0dc7;
			IL_00b1:
			bool flag26 = hintText;
			_paused = false;
			Cursor.visible = true;
			if ((bool)_tickSrc)
			{
				bool flag27 = (object)_tickSrc == null;
				object obj = 0;
				Component component = _tickSrc;
				if (!flag27)
				{
					_tickSrc.Stop();
					bool flag28 = (object)_tickSrc == null;
					obj = 0;
					component = _tickSrc;
					if (!flag28)
					{
						_tickSrc.volume = 0f;
						float num2 = 0f;
						nint num = unchecked((nint)null);
						goto IL_019e;
					}
				}
				goto IL_0c51;
			}
			goto IL_019e;
			IL_0dc7:
			UnityAction onPrimary = default;
			string secondary = default;
			UnityAction onSecondary = default;
			ShowPopup(title, body, primary, onPrimary, secondary, onSecondary);
			return;
			IL_0c51:
			throw new NullReferenceException();
			IL_04ea:
			if ((bool)screwCountText)
			{
				Component component = screwCountText;
				bool flag29 = (object)screwCountText == null;
				object obj = 0;
				if (!flag29)
				{
					Transform transform2 = screwCountText.transform;
					bool flag30 = (object)transform2 == null;
					obj = 0;
					component = (Component)(object)typeof(Vector3);
					if (!flag30)
					{
						Vector2 vector2 = Vector3.one;
						transform2.localScale = (Vector3)(&vector3);
						goto IL_0578;
					}
				}
				goto IL_0c51;
			}
			goto IL_0578;
		}

		public void AskQuit()
		{
			if (!_paused && !_leaving && (_state == State.Choosing || _state == State.Ready))
			{
				Play(sfxButton);
				_paused = true;
				string title = LockerTexts.Get("locker.quit.title");
				string body = LockerTexts.Get("locker.quit.body");
				string primary = LockerTexts.Get("locker.button.resume");
				UnityAction unityAction = ResumeFromQuit;
				string text = LockerTexts.Get("locker.button.quit");
				UnityAction unityAction2 = () =>
				{
					Leave(LockerResult.Quit);
				};
				UnityAction onPrimary = default;
				string secondary = default;
				UnityAction onSecondary = default;
				ShowPopup(title, body, primary, onPrimary, secondary, onSecondary);
			}
		}

		private void ResumeFromQuit()
		{
			Play(sfxButton);
			if ((bool)resultRoot)
			{
				resultRoot.SetActive(value: false);
			}
			_paused = false;
		}

		private void Leave(LockerResult result)
		{
			//IL_005a: Expected I4, but got I8
			//IL_010e: Expected Obj, but got I4
			if (!_leaving)
			{
				_leaving = true;
				Play(sfxButton);
				LastResult = result;
				int lastClearStage = (int)((result != LockerResult.Cleared) ? 4294967295L : _clearStage);
				LastClearStage = lastClearStage;
				LastElapsed = _elapsed;
				if (DataManager.instance != null)
				{
					DataManager instance = DataManager.instance;
					PlayerData nowPlayer = instance.nowPlayer;
					nowPlayer.lockerResult = (int)result;
					nowPlayer.lockerClearStage = LastClearStage;
					bool flag = LockerSkill.CheckOffer(nowPlayer, result);
				}
				((result == LockerResult.Cleared) ? onCleared : onFailed)?.Invoke();
				StopAllCoroutines();
				object obj = result - 1;
				bool flag2 = obj == null;
				LockerReturn returnMode = (LockerReturn)((flag2 ? 1 : 0) + 1);
				_003CExitRoutine_003Ed__100 obj2 = new _003CExitRoutine_003Ed__100(0);
				obj2._003C_003E1__state = 0;
				obj2._003C_003E4__this = this;
				obj2.scene = returnScene;
				obj2.returnMode = returnMode;
				Coroutine coroutine = StartCoroutine(obj2);
			}
		}

		private void SaveResult(LockerResult result)
		{
			//IL_0021: Expected I4, but got I8
			LastResult = result;
			int lastClearStage = (int)((result != LockerResult.Cleared) ? 4294967295L : _clearStage);
			LastClearStage = lastClearStage;
			LastElapsed = _elapsed;
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				nowPlayer.lockerResult = (int)result;
				nowPlayer.lockerClearStage = LastClearStage;
				bool flag = LockerSkill.CheckOffer(nowPlayer, result);
			}
		}

		[IteratorStateMachine(typeof(_003CExitRoutine_003Ed__100))]
		private IEnumerator ExitRoutine(string scene, LockerReturn returnMode)
		{
			_003CExitRoutine_003Ed__100 obj = new _003CExitRoutine_003Ed__100(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.scene = scene;
			obj.returnMode = returnMode;
			return obj;
		}

		private void ShowPopup(string title, string body, string primary, UnityAction onPrimary, string secondary, UnityAction onSecondary)
		{
			if ((bool)resultRoot)
			{
				resultRoot.SetActive(value: true);
				resultTitle.text = title;
				resultBody.text = body;
				resultPrimaryLabel.text = primary;
				Button button = resultPrimary;
				button.onClick.RemoveAllListeners();
				Button button2 = resultPrimary;
				UnityAction call = default;
				button2.onClick.AddListener(call);
				string text = default;
				bool flag = string.IsNullOrEmpty(text);
				bool flag2 = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
				GameObject gameObject = resultSecondary.gameObject;
				gameObject.SetActive(flag2);
				Button button3 = resultSecondary;
				button3.onClick.RemoveAllListeners();
				if (flag2)
				{
					resultSecondaryLabel.text = text;
					Button button4 = resultSecondary;
					UnityAction call2 = default;
					button4.onClick.AddListener(call2);
				}
			}
		}

		private void ApplySkillPaths()
		{
			//IL_0297: Expected Obj, but got I4
			//IL_005b: Expected Obj, but got I4
			//IL_00cc: Expected Obj, but got I4
			//IL_00d5: Expected Obj, but got I4
			//IL_025c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0261: Expected Obj, but got Unknown
			//IL_0150: Expected Obj, but got I
			int skillLevel = SkillLevel;
			bool flag = skillPaths == null;
			object obj = skillLevel - 1;
			if (flag || (nint)obj < 0)
			{
				return;
			}
			SkillPathSet[] array = skillPaths;
			if ((nint)obj >= array.Length)
			{
				return;
			}
			object obj2 = skillLevel - 1;
			SkillPathSet skillPathSet = array[obj2];
			if (array[obj2] == null || skillPathSet.paths == null)
			{
				return;
			}
			MazePath[] array2 = paths;
			object obj3 = 0;
			object obj4 = 0;
			while ((nint)obj4 < array2.Length)
			{
				UnityEngine.Object obj5 = array2[obj3];
				if ((bool)array2[obj3])
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v209 @ rsi_v7 (UnityEngine.Object)+20]");
					object obj6 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v209 @ rsi_v7 (UnityEngine.Object)+20]");
					if ((nint)0 >= (nint)0)
					{
						Sprite[] array3 = skillPathSet.paths;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v209 @ rsi_v7 (UnityEngine.Object)+20]");
						if ((nint)0 < (nint)array3.Length && (bool)array3[obj6])
						{
							Image component = array2[obj3].GetComponent<Image>();
							if ((bool)component)
							{
								Sprite[] array4 = skillPathSet.paths;
								component.sprite = array4[obj6];
							}
						}
					}
				}
				obj3++;
				obj4 = obj3;
			}
		}

		private unsafe void UpdateSkillUI()
		{
			//IL_0055: Expected Obj, but got I
			//IL_007b: Expected Obj, but got Ref
			//IL_00a0: Expected Obj, but got Ref
			//IL_0245: Expected I, but got Obj
			//IL_0255: Expected Obj, but got I
			//IL_0265: Expected Obj, but got I
			//IL_00b6: Expected I, but got Obj
			//IL_00c6: Expected Obj, but got I
			//IL_015a: Expected Obj, but got I4
			//IL_0331: Expected I, but got Obj
			//IL_0341: Expected Obj, but got I
			//IL_0181: Expected I, but got Obj
			//IL_0191: Expected Obj, but got I
			//IL_01a1: Expected Obj, but got I
			//IL_03e1: Expected I, but got Obj
			//IL_03f1: Expected Obj, but got I
			int skillLevel = SkillLevel;
			object obj3 = default;
			object obj2 = default;
			if ((bool)skillLevelText)
			{
				Text text = skillLevelText;
				object[] array = new object[1];
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
				string text2 = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				bool flag = array == null;
				int num = default;
				object[] array2 = (object[])(&num);
				if (!flag)
				{
					string text3 = default;
					bool flag2 = text3 == null;
					array2 = (object[])(&num);
					if (!flag2)
					{
						nint num2 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v285 @ rdx_v43 (Il2CppClass<System.Object[]>)+40]");
						array2 = (object[])0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj = default;
						bool flag3 = obj == null;
						text2 = text3;
						if (flag3)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							string text4 = default;
							throw text4;
						}
					}
					if (array.Length <= 0)
					{
						throw new IndexOutOfRangeException();
					}
					array[0] = text3;
					string text5 = LockerTexts.Format("locker.skill.level", array);
					bool flag4 = (object)skillLevelText == null;
					obj2 = 0;
					array2 = array;
					text2 = "locker.skill.level";
					if (!flag4)
					{
						nint num3 = (nint)text;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v593 @ r8_v18 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
						obj3 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v593 @ r8_v18 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
						obj2 = 0;
						skillLevelText.text = text5;
						num = skillLevel;
						goto IL_01bd;
					}
				}
				throw new NullReferenceException();
			}
			goto IL_01bd;
			IL_01bd:
			bool flag5 = skillConditionLabel;
			bool flag6 = !flag5;
			object obj4 = obj3;
			object obj5 = obj2;
			if (!flag6)
			{
				Text text6 = skillConditionLabel;
				string text7 = ((skillLevel < 5) ? LockerTexts.Get("locker.skill.cond_label") : "");
				nint num4 = (nint)text6;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v433 @ r8_v15 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
				obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v433 @ r8_v15 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
				obj5 = 0;
				text6.text = text7;
			}
			if (!skillConditionText)
			{
				return;
			}
			string text8;
			if (skillLevel >= 5)
			{
				text8 = LockerTexts.Get("locker.skill.max");
			}
			else
			{
				bool flag7 = LockerSkill.CountsPlays(skillLevel);
				bool flag8 = !flag7;
				string key = "locker.skill.cond_clear";
				if (!flag8)
				{
					key = "locker.skill.cond_play";
				}
				object[] array3 = new object[2];
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				string text9 = default;
				if (text9 != null)
				{
					nint num5 = (nint)array3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v686 @ rdx_v32 (Il2CppClass<System.Object[]>)+40]");
					object[] array2 = (object[])0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj6 = default;
					bool flag9 = obj6 == null;
					obj3 = obj4;
					obj2 = obj5;
					string text2 = text9;
					if (flag9)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj7 = default;
						throw obj7;
					}
				}
				array3[0] = text9;
				PlayerData player = Player;
				int num6 = LockerSkill.Count(player);
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object obj8 = default;
				if (obj8 != null)
				{
					nint num7 = (nint)array3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v733 @ rdx_v30 (Il2CppClass<System.Object[]>)+40]");
					object obj9 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj10 = default;
					bool flag10 = obj10 == null;
					obj3 = obj4;
					obj2 = obj5;
					object obj11 = obj8;
					if (flag10)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj12 = default;
						throw obj12;
					}
				}
				array3[1] = obj8;
				text8 = LockerTexts.Format(key, array3);
			}
			skillConditionText.text = text8;
		}

		private void SetState(State s)
		{
			//IL_004f: Expected Obj, but got I4
			//IL_0070: Expected I, but got Obj
			//IL_00cc: Expected Obj, but got I8
			//IL_00e6: Expected Obj, but got I8
			while (true)
			{
				_state = s;
				if ((bool)backToCoverButton)
				{
					GameObject gameObject = backToCoverButton.gameObject;
					object obj = s - 2;
					bool active = obj == null;
					gameObject.SetActive(active);
					nint num = unchecked((nint)null);
				}
				if ((bool)hintText && s <= State.Unscrewing)
				{
					object obj2 = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v166 @ rdx_v4+4AC410+s @ rdx (LockerMiniGame.LockerGameManager+State)*4]");
					object obj3 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v169 @ rcx_v8 (should have been resolved before IL gen)");
					continue;
				}
				break;
			}
		}

		private unsafe void UpdateTimeUI(bool force)
		{
			//IL_005a: Expected Ref, but got F4
			//IL_0114: Expected Obj, but got I4
			//IL_01d8: Expected Obj, but got I4
			if ((bool)timeText)
			{
				CultureInfo invariantCulture = CultureInfo.InvariantCulture;
				float num = (float)this + 412f;
				string text = ((float*)num)->ToString("0.0", invariantCulture);
				string text2 = text + " s";
				timeText.text = text2;
			}
			if ((bool)gauge)
			{
				gauge.SetTime(_elapsed, stageEndTimes);
			}
			bool flag = stageEndTimes == null;
			int num2 = 0;
			if (!flag)
			{
				float[] array = stageEndTimes;
				object obj = array.Length - 1;
				num2 = 0;
				int num3 = 0;
				while (num3 < (nint)obj && !(_elapsed < array[num2]))
				{
					num2++;
					num3 = num2;
				}
			}
			bool flag2 = num2 == _stage;
			bool flag3 = force;
			if (!flag2)
			{
				flag3 = true;
			}
			if (flag3)
			{
				bool flag4 = _stage < 0;
				bool flag5 = false;
				if (!flag4)
				{
					object obj2 = num2 - _stage;
					bool flag6 = obj2 == null;
					flag5 = !flag6;
				}
				_stage = num2;
				if ((bool)stageText)
				{
					int num4 = default;
					string text3 = num4.ToString();
					string key = stageKeyPrefix + text3;
					string text4 = LockerTexts.Get(key);
					stageText.text = text4;
				}
				if (flag5 && (bool)stageText)
				{
					Transform tr = stageText.transform;
					_003CPunchRoutine_003Ed__125 obj3 = new _003CPunchRoutine_003Ed__125(0);
					obj3.tr = tr;
					obj3.peak = 1.25f;
					obj3.time = 0.35f;
					Coroutine coroutine = StartCoroutine(obj3);
				}
			}
		}

		private void UpdateCountText(bool punch)
		{
			if ((bool)screwCountText)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				int num = CountScrews();
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				object arg2 = default;
				string text = $"({arg}/{arg2})";
				screwCountText.text = text;
				if (punch)
				{
					Transform tr = screwCountText.transform;
					IEnumerator routine = PunchRoutine(tr, 1.3f, 0.3f);
					Coroutine coroutine = StartCoroutine(routine);
				}
			}
		}

		private unsafe void UpdateScrewVisuals()
		{
			//IL_0128: Expected Obj, but got I4
			//IL_0131: Expected Obj, but got I4
			//IL_061b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0620: Expected Obj, but got Unknown
			//IL_010b: Expected Obj, but got I4
			//IL_01d2: Expected Obj, but got I4
			//IL_01e4: Expected F4, but got I4
			//IL_0429: Expected Obj, but got I
			//IL_01fb: Unknown result type (might be due to invalid IL or missing references)
			//IL_0200: Expected Obj, but got Unknown
			//IL_02e1: Expected F4, but got I4
			//IL_0232: Expected F4, but got I4
			//IL_06e0: Expected I, but got Obj
			//IL_068b: Expected Obj, but got I
			//IL_0534: Expected Obj, but got I4
			//IL_04cb: Expected F4, but got I4
			//IL_027e: Expected F4, but got I4
			//IL_05ea: Expected F4, but got I4
			//IL_06a0: Expected Obj, but got I
			//IL_05fc: Expected VT, but got Ref
			//IL_0605: Expected Obj, but got I4
			float time = Time.time;
			MazePath mazePath = ActivePath();
			bool flag = mazePath;
			bool flag2 = !flag;
			float num = time;
			if (!flag2)
			{
				bool flag3 = mazePath.goal;
				bool flag4 = !flag3;
				num = time;
				if (!flag4)
				{
					Graphic component = mazePath.goal.GetComponent<Graphic>();
					bool flag5 = component;
					bool flag6 = !flag5;
					num = time;
					if (!flag6)
					{
						num = time * 4f;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						float num2 = num * 0.25f;
						float num3 = num2 + 0.35f;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18049CD00");
						float num4 = num3;
						object obj = 0;
					}
				}
			}
			ScrewView[] array = screws;
			object obj2 = 0;
			float num10 = default;
			float num13 = default;
			float num14 = default;
			object obj11 = default;
			float num20 = default;
			for (object obj3 = 0; (nint)obj3 < array.Length; obj2++, obj3 = obj2)
			{
				UnityEngine.Object obj4 = array[obj2];
				if (!array[obj2])
				{
					continue;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v289 @ rbx_v6 (UnityEngine.Object)+48]");
				if ((nint)0 != 0)
				{
					continue;
				}
				bool flag7 = _state == State.Choosing;
				float num3;
				float num5;
				float num4;
				if (!flag7)
				{
					object obj5 = _state - 1;
					num5 = 1f;
					num3 = 0f;
					if (!flag7)
					{
						object obj6 = obj5 - 1;
						if (!flag7)
						{
							bool flag8 = (nint)obj6 != 1;
							num5 = 1f;
							num3 = 0f;
							if (!flag8)
							{
								bool flag9 = array[obj2] == _active;
								bool flag10 = !flag9;
								num5 = 1f;
								num3 = 0f;
								if (!flag10)
								{
									num5 = 1f;
									num3 = 0.3f;
								}
							}
						}
						else
						{
							bool flag11 = array[obj2] == _active;
							bool flag12 = !flag11;
							num5 = 1f;
							num3 = 0f;
							if (!flag12)
							{
								num = time * 6f;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
								float num6 = num * 0.4f;
								num3 = num6 + 0.55f;
								if (!(array[obj2] == _hovered))
								{
									goto IL_064b;
								}
								num5 = 1.08f;
							}
						}
					}
				}
				else
				{
					if (!(array[obj2] == _hovered))
					{
						num4 = time * 3f;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v289 @ rbx_v6 (UnityEngine.Object)+20]");
						num = 0f + num4;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						float num7 = num * 0.2f;
						num3 = num7 + 0.25f;
						goto IL_064b;
					}
					num5 = 1.12f;
					num3 = 0.95f;
				}
				goto IL_0418;
				IL_0418:
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v289 @ rbx_v6 (UnityEngine.Object)+38]");
				float num12;
				if ((bool)(UnityEngine.Object)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v289 @ rbx_v6 (UnityEngine.Object)+38]");
					object obj7 = 0;
					object obj8 = obj7;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v912 @ r8_v13+298] (should have been resolved before IL gen)");
					float deltaTime = Time.deltaTime;
					float num8 = deltaTime * 14f;
					if (!(0f > num8))
					{
						if (num8 > 1f)
						{
							num8 = 1f;
						}
					}
					else
					{
						num8 = 0f;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v289 @ rbx_v6 (UnityEngine.Object)+38]");
					object obj9 = 0;
					float num9 = num3 - num10;
					float num11 = num9 * num8;
					num3 = num11 + num10;
					object obj10 = obj9;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v986 @ r8_v15+2A8] (should have been resolved before IL gen)");
					num12 = num10;
					num4 = num13;
					num = num14;
				}
				object obj;
				if (_state == State.Unscrewing)
				{
					bool flag13 = array[obj2] != _active;
					bool flag14 = !flag13;
					obj = 0;
					if (flag14)
					{
						continue;
					}
				}
				Transform transform = array[obj2].transform;
				nint num15 = (nint)typeof(Vector3);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v951 @ rdx_v14 (Il2CppClass<UnityEngine.Vector3>)+B8]");
				nint num16 = 0;
				Transform transform2 = array[obj2].transform;
				num3 = transform2.localScale.x;
				float deltaTime2 = Time.deltaTime;
				float num17 = deltaTime2 * 14f;
				if (!(0f > num17))
				{
					if (num17 > 1f)
					{
						num17 = 1f;
					}
				}
				else
				{
					num17 = 0f;
				}
				float num18 = num5 - num3;
				float num19 = num18 * num17;
				num5 = num19 + num3;
				num4 = (float)obj11 * num5;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v267 @ r8_v9 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
				num12 = 0f * num5;
				transform.localScale = (Vector3)(&num20);
				obj = 0;
				num = num10;
				continue;
				IL_064b:
				num5 = 1f;
				goto IL_0418;
			}
		}

		private unsafe void UpdateHitbox()
		{
			//IL_0240: Expected VT, but got Ref
			//IL_00fc: Expected Obj, but got I4
			if (!hitbox)
			{
				return;
			}
			bool flag2;
			if (showHitbox && _active != null)
			{
				ScrewView active = _active;
				if (!active.Removed)
				{
					if (_state != State.Ready && _state != State.Carrying)
					{
						object obj = _state - 4;
						bool flag = obj == null;
						flag2 = flag;
					}
					else
					{
						flag2 = true;
					}
					goto IL_0134;
				}
			}
			flag2 = false;
			goto IL_0134;
			IL_0134:
			GameObject gameObject = hitbox.gameObject;
			bool activeSelf = gameObject.activeSelf;
			if (activeSelf != flag2)
			{
				GameObject gameObject2 = hitbox.gameObject;
				gameObject2.SetActive(flag2);
			}
			if (flag2)
			{
				MazePath mazePath = ActivePath();
				if ((bool)mazePath)
				{
					float localUnitsPerPixel = mazePath.LocalUnitsPerPixel;
				}
				Vector2 sizeDelta = default;
				hitbox.sizeDelta = sizeDelta;
				Transform transform = _active.transform;
				Vector3 localPosition = transform.localPosition;
				object obj2 = default;
				hitbox.localPosition = (Vector3)(&obj2);
			}
		}

		private unsafe void UpdateDanger()
		{
			//IL_00a6: Expected VT, but got Ref
			//IL_006d: Expected Obj, but got I4
			//IL_00d9: Expected Obj, but got I4
			if (!dangerVignette)
			{
				return;
			}
			if (_stage >= dangerFromStage)
			{
				float[] array = stageEndTimes;
				object obj = array.Length - dangerFromStage;
				if ((nint)obj >= 1)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm0,ecx\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm6,eax\"");
					object obj2 = 0 / 0;
					float time = Time.time;
					float num = (float)obj2 * 3f;
					float num2 = num + 4f;
					float num3 = time * num2;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
				}
			}
			Color color = dangerVignette.color;
			object obj3 = default;
			dangerVignette.color = (Color)(&obj3);
		}

		private void SetupAudio()
		{
			//IL_00d9: Expected Obj, but got I4
			//IL_011a: Unknown result type (might be due to invalid IL or missing references)
			//IL_011f: Expected Obj, but got Unknown
			float seVolume = PlayerPrefs.GetFloat("SE", 0.5f);
			_seVolume = seVolume;
			float bgmVolume = PlayerPrefs.GetFloat("BGM", 0.5f);
			_bgmVolume = bgmVolume;
			GameObject gameObject = base.gameObject;
			AudioSource sfxSrc = gameObject.AddComponent<AudioSource>();
			_sfxSrc = sfxSrc;
			GameObject gameObject2 = base.gameObject;
			AudioSource bgmSrc = gameObject2.AddComponent<AudioSource>();
			_bgmSrc = bgmSrc;
			GameObject gameObject3 = base.gameObject;
			AudioSource tickSrc = gameObject3.AddComponent<AudioSource>();
			_tickSrc = tickSrc;
			AudioSource[] array = new AudioSource[3] { _sfxSrc, _bgmSrc, _tickSrc };
			object obj = 0;
			while ((nint)obj < array.Length)
			{
				array[obj].playOnAwake = false;
				array[obj].spatialBlend = 0f;
				obj++;
			}
			_sfxSrc.volume = _seVolume;
			_bgmSrc.loop = true;
			_tickSrc.loop = true;
			_tickSrc.volume = 0f;
		}

		private void UpdateTick()
		{
			//IL_00a3: Expected F4, but got I4
			//IL_018d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0192: Expected Obj, but got Unknown
			//IL_019a: Invalid comparison between F4 and Obj
			if ((bool)tickLoop && (bool)_tickSrc)
			{
				float num = _seVolume * tickVolumeScale;
				float num2 = ((_stage < tickFromStage) ? 0f : num);
				if (num2 > 0f && !_tickSrc.isPlaying)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
					_tickSrc.volume = 0f;
					_tickSrc.Play();
				}
				bool flag = !(0.01f < tickFadeInTime);
				float num3 = 0.01f;
				if (!flag)
				{
					num3 = tickFadeInTime;
				}
				float volume = _tickSrc.volume;
				float deltaTime = Time.deltaTime;
				float num4 = num / num3;
				float num5 = num2 - volume;
				float num6 = deltaTime * num4;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
				object obj = num5 & 0;
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num6) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
				{
					float num7 = num2 - volume;
					float num8 = ((num7 < 0f) ? (-1f) : 1f);
					float num9 = num8 * num6;
					num2 = num9 + volume;
				}
				_tickSrc.volume = num2;
			}
		}

		private void StopTick()
		{
			if ((bool)_tickSrc)
			{
				_tickSrc.Stop();
				_tickSrc.volume = 0f;
			}
		}

		private void Play(AudioClip clip)
		{
			if ((bool)clip && (bool)_sfxSrc)
			{
				_sfxSrc.PlayOneShot(clip);
			}
		}

		private MazePath ActivePath()
		{
			//IL_0047: Expected Obj, but got I4
			//IL_0050: Expected Obj, but got I4
			//IL_0145: Unknown result type (might be due to invalid IL or missing references)
			//IL_014a: Expected Obj, but got Unknown
			if (_active != null)
			{
				MazePath[] array = paths;
				bool flag = paths == null;
				object obj = 0;
				object obj2 = 0;
				if (flag)
				{
					goto IL_017c;
				}
				for (; (nint)obj2 < array.Length; obj++, obj2 = obj)
				{
					UnityEngine.Object obj3 = array[obj];
					if (!array[obj])
					{
						continue;
					}
					if ((object)array[obj] != null)
					{
						ScrewView active = _active;
						if ((object)_active != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v110 @ rdi_v6 (UnityEngine.Object)+20]");
							if ((nint)0 != active.index)
							{
								continue;
							}
							return array[obj];
						}
					}
					goto IL_017c;
				}
			}
			return null;
			IL_017c:
			return (MazePath)(object)new NullReferenceException();
		}

		private int CountScrews()
		{
			//IL_00ba: Expected I4, but got Obj
			ScrewView[] array = screws;
			int num = 0;
			int num2 = 0;
			int num3 = 0;
			while (true)
			{
				if (num2 < array.Length)
				{
					if (num3 >= array.Length)
					{
						break;
					}
					num3++;
					bool flag = array[num3];
					int num4 = num + 1;
					if (!flag)
					{
						num4 = num;
					}
					num = num4;
					num2 = num3;
					continue;
				}
				return num;
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (int)ex;
		}

		private void HideAllPaths()
		{
			//IL_0097: Expected Obj, but got I4
			//IL_00a0: Expected Obj, but got I4
			//IL_0071: Unknown result type (might be due to invalid IL or missing references)
			//IL_0076: Expected Obj, but got Unknown
			MazePath[] array = paths;
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj2 < array.Length)
			{
				if ((bool)array[obj])
				{
					GameObject gameObject = array[obj].gameObject;
					gameObject.SetActive(value: false);
				}
				obj++;
				obj2 = obj;
			}
		}

		private bool ScreenToBoard(Vector2 screen, out Vector2 local)
		{
			return RectTransformUtility.ScreenPointToLocalPointInRectangle(board, screen, _uiCamera, out local);
		}

		[IteratorStateMachine(typeof(_003CFadeCover_003Ed__122))]
		private IEnumerator FadeCover(float from, float to, float time)
		{
			_003CFadeCover_003Ed__122 obj = new _003CFadeCover_003Ed__122(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.from = from;
			obj.to = to;
			obj.time = time;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CFlashRoutine_003Ed__123))]
		private IEnumerator FlashRoutine(Color c, float peak, float time)
		{
			//IL_003b: Expected VT, but got F4
			_003CFlashRoutine_003Ed__123 obj = new _003CFlashRoutine_003Ed__123(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.peak = peak;
				obj.time = time;
				obj.c = (Color)c.r;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CShakeRoutine_003Ed__124))]
		private IEnumerator ShakeRoutine(float time, float power)
		{
			_003CShakeRoutine_003Ed__124 obj = new _003CShakeRoutine_003Ed__124(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				obj.time = time;
				obj.power = power;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CPunchRoutine_003Ed__125))]
		private IEnumerator PunchRoutine(Transform tr, float peak, float time)
		{
			_003CPunchRoutine_003Ed__125 obj = new _003CPunchRoutine_003Ed__125(0);
			if (obj != null)
			{
				obj.tr = tr;
				obj.peak = peak;
				obj.time = time;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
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

		private unsafe static void SetAlpha(Graphic g, float a)
		{
			//IL_001a: Expected VT, but got Ref
			Color color = g.color;
			object obj = default;
			g.color = (Color)(&obj);
		}

		static LockerGameManager()
		{
			//IL_001d: Expected I4, but got I8
			//IL_002e: Expected VT, but got I
			//IL_003f: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45150]");
			GlowColor = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45140]");
			FailTint = (Color)0;
		}
	}
}
