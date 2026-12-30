using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class TimeSlotCard : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CDrawLine_003Ed__20 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public TimeSlotCard _003C_003E4__this;

			private Coroutine _003Cdraw_003E5__2;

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
			public _003CDrawLine_003Ed__20(int _003C_003E1__state)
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
				//IL_012f: Expected I4, but got I8
				//IL_01d0: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_00c0: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_0098: Expected I4, but got I8
				//IL_0077: Expected I4, but got I8
				TimeSlotCard timeSlotCard = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						object obj2 = obj - 1;
						bool result;
						if (!flag)
						{
							bool flag2 = (nint)obj2 != 1;
							result = false;
							if (!flag2)
							{
								_003C_003E1__state = -1;
								return false;
							}
						}
						else
						{
							_003C_003E2__current = _003Cdraw_003E5__2;
							_003C_003E1__state = -1;
							_003C_003E1__state = 3;
							result = true;
						}
						return result;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						IEnumerator enumerator = Fade(timeSlotCard._texts, 1f, 0.8f);
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 2;
						return true;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						IEnumerator routine = _003C_003E4__this.ScaleLine(0f, 1f, 1.2f);
						Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
						_003Cdraw_003E5__2 = coroutine;
						WaitForSecondsRealtime waitForSecondsRealtime = new WaitForSecondsRealtime(0.8f);
						_003C_003E2__current = waitForSecondsRealtime;
						_003C_003E1__state = 1;
						return true;
					}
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
		private sealed class _003CFade_003Ed__24 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CanvasGroup group;

			public float to;

			public float seconds;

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
			public _003CFade_003Ed__24(int _003C_003E1__state)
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
				//IL_00aa: Expected I4, but got I8
				//IL_01e8: Expected I4, but got Obj
				//IL_013b: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)group == null)
					{
						goto IL_01da;
					}
					float alpha = group.alpha;
					_003Cfrom_003E5__2 = alpha;
					_003Ct_003E5__3 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01d4;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__3;
					_003Ct_003E5__3 = num;
				}
				if (seconds > _003Ct_003E5__3)
				{
					float num2 = _003Ct_003E5__3 / seconds;
					if (!(0f > num2))
					{
						if (num2 > 1f)
						{
							num2 = 1f;
						}
					}
					else
					{
						num2 = 0f;
					}
					if ((object)group != null)
					{
						float num3 = to - _003Cfrom_003E5__2;
						float num4 = num3 * num2;
						float alpha2 = num4 + _003Cfrom_003E5__2;
						group.alpha = alpha2;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)group != null)
				{
					group.alpha = to;
					goto IL_01d4;
				}
				goto IL_01da;
				IL_01d4:
				return false;
				IL_01da:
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
		private sealed class _003CRoll_003Ed__21 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public TimeSlotCard _003C_003E4__this;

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
			public _003CRoll_003Ed__21(int _003C_003E1__state)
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
				//IL_0262: Expected I4, but got I8
				//IL_02cf: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_0225: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_00a6: Expected I4, but got I8
				//IL_006e: Expected I4, but got I8
				//IL_011d: Expected F4, but got I4
				TimeSlotCard timeSlotCard = _003C_003E4__this;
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
								goto IL_0208;
							}
							_003C_003E1__state = -1;
							float unscaledDeltaTime = Time.unscaledDeltaTime;
							float num = unscaledDeltaTime + _003Ct_003E5__2;
							_003Ct_003E5__2 = num;
						}
						else
						{
							_003C_003E1__state = -1;
							_003Ct_003E5__2 = 0f;
						}
						if (0.9f > _003Ct_003E5__2)
						{
							float num2 = _003Ct_003E5__2 / 0.9f;
							if (!(0f > num2))
							{
								if (num2 > 1f)
								{
									num2 = 1f;
								}
							}
							else
							{
								num2 = 0f;
							}
							float num3 = num2 * -2f;
							float num4 = num2 * 3f;
							float num5 = num3 * num2;
							float num6 = num4 * num2;
							float num7 = num5 * num2;
							float num8 = num7 + num6;
							float num9 = 1f - num8;
							float num10 = num9 * 0f;
							float num11 = num10 + num8;
							if ((object)_003C_003E4__this != null)
							{
								float y = num11 * 110f;
								float alpha = 1f - num11;
								SetWord(timeSlotCard._oldWord, y, alpha);
								float num12 = 1f - num11;
								float y2 = num12 * -110f;
								SetWord(timeSlotCard._word, y2, num11);
								_003C_003E2__current = null;
								_003C_003E1__state = 3;
								goto IL_03c9;
							}
						}
						else if ((object)_003C_003E4__this != null)
						{
							SetWord(timeSlotCard._oldWord, 110f, 0f);
							SetWord(timeSlotCard._word, 0f, 1f);
							goto IL_0208;
						}
						goto IL_02c1;
					}
					_003C_003E1__state = -1;
					WaitForSecondsRealtime waitForSecondsRealtime = new WaitForSecondsRealtime(0.4f);
					_003C_003E2__current = waitForSecondsRealtime;
					_003C_003E1__state = 2;
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_02c1;
					}
					IEnumerator enumerator = Fade(timeSlotCard._texts, 1f, 0.8f);
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 1;
				}
				goto IL_03c9;
				IL_0208:
				return false;
				IL_03c9:
				return true;
				IL_02c1:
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
		private sealed class _003CRun_003Ed__19 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public TimeSlotCard _003C_003E4__this;

			private AsyncOperation _003Cload_003E5__2;

			private float _003Chold_003E5__3;

			private Coroutine _003Cshrink_003E5__4;

			private float _003Ct_003E5__5;

			private FadeInOut _003Cfade_003E5__6;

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
			public _003CRun_003Ed__19(int _003C_003E1__state)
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
					if (_003C_003E1__state > 12)
					{
						break;
					}
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v54 @ rdx_v1+54CF0C+v31 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v56 @ rcx_v3 (should have been resolved before IL gen)");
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
		private sealed class _003CScaleLine_003Ed__23 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public TimeSlotCard _003C_003E4__this;

			public float from;

			public float to;

			public float seconds;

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
			public _003CScaleLine_003Ed__23(int _003C_003E1__state)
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
				//IL_0047: Expected F4, but got I4
				//IL_007d: Expected I4, but got I8
				//IL_01d7: Expected I4, but got Obj
				//IL_01be: Expected VT, but got Ref
				//IL_0131: Expected F4, but got I4
				//IL_016d: Expected VT, but got Ref
				TimeSlotCard timeSlotCard = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = _003C_003E1__state;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01c3;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__2;
					_003Ct_003E5__2 = num;
				}
				if ((object)_003C_003E4__this != null)
				{
					object obj = default;
					if (seconds > _003Ct_003E5__2)
					{
						float num2 = _003Ct_003E5__2 / seconds;
						if (!(0f > num2))
						{
							if (num2 > 1f)
							{
								num2 = 1f;
							}
						}
						else
						{
							num2 = 0f;
						}
						float num3 = num2 * -2f;
						float num4 = num2 * 3f;
						float num5 = num3 * num2;
						float num6 = num4 * num2;
						float num7 = num5 * num2;
						float num8 = num7 + num6;
						float num9 = 1f - num8;
						float num10 = num9 * 0f;
						float num11 = num10 + num8;
						if (0f > num11 || num11 > 1f)
						{
						}
						if ((object)timeSlotCard._line != null)
						{
							timeSlotCard._line.localScale = (Vector3)(&obj);
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
					else if ((object)timeSlotCard._line != null)
					{
						timeSlotCard._line.localScale = (Vector3)(&obj);
						goto IL_01c3;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01c3:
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

		private static readonly Color Gold;

		private static readonly Color Cream;

		private CanvasGroup _root;

		private CanvasGroup _texts;

		private RectTransform _line;

		private Text _word;

		private Text _oldWord;

		private int _slot;

		private bool _loadLobby;

		public static bool IsShowing { get; private set; }

		public static void Show()
		{
			GameObject gameObject = new GameObject("TimeSlotCard");
			TimeSlotCard timeSlotCard = gameObject.AddComponent<TimeSlotCard>();
		}

		public static void GoToLobby()
		{
			if (!IsShowing)
			{
				GameObject gameObject = new GameObject("TimeSlotCard");
				UnityEngine.Object.DontDestroyOnLoad(gameObject);
				TimeSlotCard timeSlotCard = gameObject.AddComponent<TimeSlotCard>();
				timeSlotCard._loadLobby = true;
				timeSlotCard._root.alpha = 0f;
			}
		}

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
		private static void Register()
		{
			IsShowing = false;
		}

		private void Awake()
		{
			IsShowing = true;
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 70 Invalid \"Jump target not found in method: 0x180549790\"");
		}

		private void OnDestroy()
		{
			IsShowing = false;
		}

		private void Start()
		{
			_003CRun_003Ed__19 obj = new _003CRun_003Ed__19(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CRun_003Ed__19))]
		private IEnumerator Run()
		{
			_003CRun_003Ed__19 obj = new _003CRun_003Ed__19(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CDrawLine_003Ed__20))]
		private IEnumerator DrawLine()
		{
			_003CDrawLine_003Ed__20 obj = new _003CDrawLine_003Ed__20(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CRoll_003Ed__21))]
		private IEnumerator Roll()
		{
			_003CRoll_003Ed__21 obj = new _003CRoll_003Ed__21(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private unsafe static void SetWord(Text word, float y, float alpha)
		{
			//IL_0039: Expected VT, but got Ref
			RectTransform rectTransform = word.rectTransform;
			Vector2 anchoredPosition = default;
			rectTransform.anchoredPosition = anchoredPosition;
			Color color = word.color;
			object obj = default;
			word.color = (Color)(&obj);
		}

		[IteratorStateMachine(typeof(_003CScaleLine_003Ed__23))]
		private IEnumerator ScaleLine(float from, float to, float seconds)
		{
			_003CScaleLine_003Ed__23 obj = new _003CScaleLine_003Ed__23(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.from = from;
			obj.to = to;
			obj.seconds = seconds;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CFade_003Ed__24))]
		private static IEnumerator Fade(CanvasGroup group, float to, float seconds)
		{
			_003CFade_003Ed__24 obj = new _003CFade_003Ed__24(0);
			obj._003C_003E1__state = 0;
			obj.group = group;
			obj.to = to;
			obj.seconds = seconds;
			return obj;
		}

		private unsafe void Build()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0083: Expected VT, but got I4
			//IL_00bc: Expected VT, but got I4
			//IL_00ee: Expected VT, but got F4
			//IL_0134: Expected VT, but got I4
			//IL_018d: Expected VT, but got I4
			//IL_01e8: Expected VT, but got I4
			//IL_1859: Expected Obj, but got I
			//IL_186f: Expected Obj, but got I
			//IL_1885: Expected Obj, but got I
			//IL_024c: Expected VT, but got F4
			//IL_024c: Expected VT, but got F4
			//IL_0270: Expected VT, but got F4
			//IL_0288: Expected VT, but got F4
			//IL_02a8: Expected I, but got Obj
			//IL_02b8: Expected VT, but got I
			//IL_02c8: Expected VT, but got I
			//IL_02f8: Expected VT, but got Obj
			//IL_0355: Expected I, but got Obj
			//IL_0379: Expected I, but got Obj
			//IL_0439: Expected VT, but got Obj
			//IL_0456: Expected I, but got Obj
			//IL_047a: Expected I, but got Obj
			//IL_0564: Expected VT, but got I4
			//IL_057c: Expected VT, but got Obj
			//IL_05c1: Expected VT, but got I4
			//IL_05d9: Expected VT, but got Obj
			//IL_1412: Expected VT, but got I4
			//IL_142a: Expected VT, but got Obj
			//IL_1438: Expected I, but got Obj
			//IL_18e7: Expected VT, but got F4
			//IL_18f4: Expected VT, but got F4
			//IL_1461: Expected I, but got Obj
			//IL_1481: Expected F4, but got I
			//IL_148e: Expected VT, but got F4
			//IL_149b: Expected VT, but got F4
			//IL_0676: Expected VT, but got I4
			//IL_0687: Expected VT, but got I4
			//IL_07ae: Expected Obj, but got I4
			//IL_151a: Expected I4, but got Obj
			//IL_14dd: Expected VT, but got I4
			//IL_14ee: Expected F4, but got I4
			//IL_14f7: Expected VT, but got I4
			//IL_06f2: Expected Obj, but got I
			//IL_0816: Expected Obj, but got Ref
			//IL_0734: Expected Obj, but got I
			//IL_0744: Expected Obj, but got I
			//IL_0881: Expected VT, but got I4
			//IL_0892: Expected F4, but got I4
			//IL_089a: Expected VT, but got Obj
			//IL_08d7: Expected VT, but got I4
			//IL_08e8: Expected F4, but got I4
			//IL_08f0: Expected VT, but got Obj
			//IL_08f9: Expected I, but got Obj
			//IL_079a: Expected Obj, but got I4
			//IL_0940: Expected VT, but got I4
			//IL_0951: Expected F4, but got I4
			//IL_0959: Expected VT, but got Obj
			//IL_0962: Expected I, but got Obj
			//IL_09a9: Expected VT, but got I4
			//IL_09ba: Expected F4, but got I4
			//IL_09c2: Expected VT, but got Obj
			//IL_09cb: Expected I, but got Obj
			//IL_09e2: Unknown result type (might be due to invalid IL or missing references)
			//IL_09e7: Expected Obj, but got Unknown
			//IL_0a08: Expected I, but got Obj
			//IL_159f: Expected VT, but got I4
			//IL_15b0: Expected F4, but got I4
			//IL_15b8: Expected VT, but got Obj
			//IL_0a44: Expected VT, but got I4
			//IL_0a55: Expected F4, but got I4
			//IL_0a5d: Expected VT, but got Obj
			//IL_0aa2: Expected VT, but got I4
			//IL_0ab3: Expected F4, but got I4
			//IL_0abb: Expected VT, but got Obj
			//IL_0ac0: Expected I, but got Obj
			//IL_0af0: Unknown result type (might be due to invalid IL or missing references)
			//IL_0af5: Expected Obj, but got Unknown
			//IL_0afe: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b03: Expected Obj, but got Unknown
			//IL_0b19: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b1e: Expected Obj, but got Unknown
			//IL_0b35: Expected I, but got Obj
			//IL_15f2: Expected I4, but got VT
			//IL_15f2: Expected VT, but got F4
			//IL_15f2: Expected VT, but got F4
			//IL_1616: Expected VT, but got F4
			//IL_162e: Expected VT, but got F4
			//IL_1919: Expected VT, but got F4
			//IL_1919: Expected VT, but got F4
			//IL_193d: Expected VT, but got F4
			//IL_1955: Expected VT, but got F4
			//IL_0bd9: Expected VT, but got F4
			//IL_0bf2: Expected VT, but got F4
			//IL_0c1a: Expected VT, but got F4
			//IL_166d: Expected VT, but got F4
			//IL_167f: Expected VT, but got I4
			//IL_0c45: Expected F4, but got I4
			//IL_0c66: Expected VT, but got Ref
			//IL_0ca7: Expected VT, but got Obj
			//IL_0ccb: Expected VT, but got F4
			//IL_0ce5: Expected VT, but got I4
			//IL_0d16: Expected I, but got Obj
			//IL_0dd5: Expected VT, but got F4
			//IL_0def: Expected VT, but got I4
			//IL_0d3a: Expected I, but got Obj
			//IL_0d7f: Expected VT, but got F4
			//IL_0d99: Expected VT, but got I4
			//IL_0e1e: Expected VT, but got Obj
			//IL_0e3b: Expected I, but got Obj
			//IL_0efa: Expected VT, but got F4
			//IL_0f14: Expected VT, but got I4
			//IL_0e5f: Expected I, but got Obj
			//IL_0ea4: Expected VT, but got F4
			//IL_0ebe: Expected VT, but got I4
			//IL_0f6d: Expected VT, but got I4
			//IL_0f86: Expected VT, but got Obj
			//IL_0fcb: Expected VT, but got I4
			//IL_0fe4: Expected VT, but got Obj
			//IL_16ff: Expected VT, but got I4
			//IL_1718: Expected VT, but got Obj
			//IL_1726: Expected I, but got Obj
			//IL_105b: Expected VT, but got F4
			//IL_1068: Expected VT, but got F4
			//IL_1742: Expected I, but got Obj
			//IL_1762: Expected F4, but got I
			//IL_176f: Expected VT, but got F4
			//IL_177c: Expected VT, but got F4
			//IL_109f: Expected VT, but got I4
			//IL_10b0: Expected VT, but got I4
			//IL_10dc: Expected VT, but got I
			//IL_10e5: Expected F4, but got VT
			//IL_1111: Expected I4, but got VT
			//IL_1111: Expected VT, but got F4
			//IL_1111: Expected VT, but got F4
			//IL_115e: Expected VT, but got F4
			//IL_116f: Expected VT, but got F4
			//IL_1177: Expected I, but got Obj
			//IL_11b1: Expected VT, but got F4
			//IL_11c2: Expected VT, but got F4
			//IL_11d9: Expected I, but got Obj
			//IL_1798: Expected F4, but got VT
			//IL_17c4: Expected I4, but got VT
			//IL_17c4: Expected VT, but got F4
			//IL_17c4: Expected VT, but got F4
			//IL_1810: Expected VT, but got F4
			//IL_1821: Expected VT, but got F4
			//IL_1229: Expected VT, but got F4
			//IL_123a: Expected VT, but got F4
			//IL_1251: Expected I, but got Obj
			//IL_1262: Expected VT, but got I
			//IL_128e: Expected VT, but got F4
			//IL_12d4: Expected VT, but got F4
			//IL_1303: Expected VT, but got F4
			//IL_1320: Expected VT, but got Ref
			object obj2 = default;
			object obj = (object)(&obj2);
			_ = 0;
			_ = 0;
			GameObject gameObject = base.gameObject;
			bool flag = (object)gameObject == null;
			Component component = this;
			float num = default;
			Color color = default;
			Transform transform2;
			Transform transform3;
			NullReferenceException ex;
			nint num12;
			float num2;
			Vector2 vector;
			float num7;
			Vector2 vector2;
			float num3;
			if (!flag)
			{
				Canvas canvas = gameObject.AddComponent<Canvas>();
				bool flag2 = (object)canvas == null;
				component = (Component)(object)gameObject;
				if (!flag2)
				{
					canvas.renderMode = RenderMode.ScreenSpaceOverlay;
					canvas.sortingOrder = 2000;
					GameObject gameObject2 = base.gameObject;
					bool flag3 = (object)gameObject2 == null;
					vector = (Vector2)0;
					component = this;
					if (!flag3)
					{
						CanvasScaler canvasScaler = gameObject2.AddComponent<CanvasScaler>();
						bool flag4 = (object)canvasScaler == null;
						vector = (Vector2)0;
						component = (Component)(object)gameObject2;
						if (!flag4)
						{
							canvasScaler.m_UiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
							canvasScaler.referenceResolution = (Vector2)num;
							canvasScaler.m_ScreenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
							GameObject gameObject3 = base.gameObject;
							bool flag5 = (object)gameObject3 == null;
							num2 = num;
							num3 = 1080f;
							vector = (Vector2)0;
							component = this;
							if (!flag5)
							{
								GraphicRaycaster graphicRaycaster = gameObject3.AddComponent<GraphicRaycaster>();
								GameObject gameObject4 = base.gameObject;
								bool flag6 = (object)gameObject4 == null;
								num2 = num;
								num3 = 1080f;
								vector = (Vector2)0;
								component = this;
								if (!flag6)
								{
									CanvasGroup root = gameObject4.AddComponent<CanvasGroup>();
									_root = root;
									bool flag7 = (object)_root == null;
									num2 = num;
									num3 = 1080f;
									vector = (Vector2)0;
									component = _root;
									if (!flag7)
									{
										_root.blocksRaycasts = true;
										Transform parent = base.transform;
										_ = 4278848270L;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+77]");
										object obj3 = (nint)0 >> 8;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+77]");
										object obj4 = (nint)0 >> 16;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+77]");
										object obj5 = (nint)0 >> 24;
										float num4 = (float)obj4 / 255f;
										float num5 = (float)obj5 / 255f;
										float num6 = (float)obj3 / 255f;
										_ = 14f / 255f;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-39]");
										_ = 0;
										Image image = NewImage("Background", parent, (Vector2)num, (Vector2)num, color);
										bool flag8 = (object)image == null;
										num7 = 255f;
										vector2 = (Vector2)num;
										num2 = num;
										num3 = num;
										vector = (Vector2)num;
										component = (Component)(object)"Background";
										if (!flag8)
										{
											nint num8 = (nint)image;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1230 @ r8_v13 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
											vector2 = (Vector2)0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1230 @ r8_v13 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
											vector = (Vector2)0;
											image.raycastTarget = true;
											Type[] array = new Type[2];
											Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
											bool flag9 = array == null;
											num7 = 255f;
											num2 = num;
											num3 = num;
											component = (Component)(object)typeof(RectTransform);
											if (!flag9)
											{
												bool flag10 = (object)typeFromHandle == null;
												nint num9 = unchecked((nint)null);
												Type typeFromHandle2 = typeof(RectTransform);
												if (!flag10)
												{
													nint num10 = (nint)array;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1267 @ rdx_v114 (Il2CppClass<System.Type[]>)+40]");
													num9 = 0;
													Canvas canvas2 = ((GameObject)(object)typeFromHandle).AddComponent<Canvas>();
													bool flag11 = (object)canvas2 == null;
													typeFromHandle2 = typeFromHandle;
													num7 = 255f;
													num2 = num;
													num3 = num;
													Type type = typeFromHandle;
													if (flag11)
													{
														Canvas canvas3 = ((GameObject)(object)type).AddComponent<Canvas>();
														throw canvas3;
													}
												}
												bool flag12 = array.Length <= 0;
												num7 = 255f;
												num2 = num;
												num3 = num;
												if (!flag12)
												{
													array[0] = typeFromHandle;
													Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
													bool flag13 = (object)typeFromHandle3 == null;
													num9 = unchecked((nint)null);
													typeFromHandle2 = typeof(CanvasGroup);
													if (!flag13)
													{
														nint num11 = (nint)array;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1488 @ rdx_v112 (Il2CppClass<System.Type[]>)+40]");
														num9 = 0;
														Canvas canvas4 = ((GameObject)(object)typeFromHandle3).AddComponent<Canvas>();
														bool flag14 = (object)canvas4 == null;
														typeFromHandle2 = typeFromHandle3;
														num7 = 255f;
														num2 = num;
														num3 = num;
														Canvas canvas5 = (Canvas)(object)typeFromHandle3;
														if (flag14)
														{
															Canvas canvas6 = ((GameObject)(object)canvas5).AddComponent<Canvas>();
															throw canvas6;
														}
													}
													bool flag15 = array.Length <= 1;
													num7 = 255f;
													num2 = num;
													num3 = num;
													if (!flag15)
													{
														array[1] = typeFromHandle3;
														GameObject gameObject5 = new GameObject("Texts", array);
														bool flag16 = (object)gameObject5 == null;
														num7 = 255f;
														vector2 = (Vector2)0;
														num2 = num;
														num3 = num;
														vector = (Vector2)array;
														component = (Component)(object)gameObject5;
														if (!flag16)
														{
															Transform transform = gameObject5.transform;
															bool flag17 = (object)transform == null;
															num7 = 255f;
															vector2 = (Vector2)0;
															num2 = num;
															num3 = num;
															vector = (Vector2)array;
															if (!flag17)
															{
																bool flag18 = (object)transform.GetType() != typeof(RectTransform);
																transform2 = null;
																if (!flag18)
																{
																	transform2 = transform;
																}
																bool flag19 = (object)transform2 == null;
																num7 = 255f;
																vector2 = (Vector2)0;
																num2 = num;
																num3 = num;
																vector = (Vector2)array;
																num12 = (nint)typeof(RectTransform);
																ex = (NullReferenceException)(object)transform;
																if (flag19)
																{
																	goto IL_18cf;
																}
																Transform parent2 = base.transform;
																transform2.SetParent(parent2, worldPositionStays: false);
																((RectTransform)transform2).anchorMin = (Vector2)num;
																((RectTransform)transform2).anchorMax = (Vector2)num;
																nint num13 = (nint)typeof(Vector2);
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1661 @ rax_v72 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																nint num14 = 0;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1662 @ rcx_v65 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																num3 = 0f;
																((RectTransform)transform2).offsetMax = (Vector2)num;
																((RectTransform)transform2).offsetMin = (Vector2)num;
																CanvasGroup component2 = gameObject5.GetComponent<CanvasGroup>();
																_texts = component2;
																bool flag20 = (object)_texts == null;
																num7 = 255f;
																vector2 = (Vector2)0;
																num2 = num;
																vector = (Vector2)0;
																component = _texts;
																if (!flag20)
																{
																	_texts.alpha = 0f;
																	object obj7;
																	if (DataManager.instance != null)
																	{
																		component = DataManager.instance;
																		bool flag21 = (object)DataManager.instance == null;
																		num7 = 255f;
																		vector2 = (Vector2)0;
																		num2 = num;
																		num3 = 0f;
																		vector = (Vector2)0;
																		if (flag21)
																		{
																			goto IL_1359;
																		}
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ rcx_v9 (UnityEngine.Component)+28]");
																		object obj6 = 0;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ rcx_v9 (UnityEngine.Component)+28]");
																		if ((nint)0 != 0)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1731 @ rcx_v152+1C]");
																			_ = 0;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1731 @ rcx_v152+20]");
																			obj7 = 0;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1731 @ rcx_v152+54]");
																			transform3 = (Transform)0;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1731 @ rcx_v152+54]");
																			if ((nint)0 < (nint)0)
																			{
																				goto IL_1506;
																			}
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1731 @ rcx_v152+54]");
																			if ((nint)0 > (nint)2)
																			{
																				transform3 = (Transform)2;
																			}
																			goto IL_1510;
																		}
																	}
																	_ = 1;
																	obj7 = 1;
																	goto IL_1506;
																}
															}
															else
															{
																Transform transform4 = base.transform;
																component = this;
															}
														}
														goto IL_1359;
													}
												}
												goto IL_1344;
											}
										}
									}
								}
							}
						}
					}
				}
			}
			goto IL_1359;
			IL_18cf:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			return;
			IL_1506:
			transform3 = null;
			goto IL_1510;
			IL_1359:
			throw new NullReferenceException();
			IL_1510:
			_slot = (int)transform3;
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont == null)
			{
				Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
			}
			string format = UIText.Get("ui.date.month_day");
			int num15 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 127));
			string text = ((int*)num15)->ToString();
			string key = "ui.month." + text;
			string arg = UIText.Get(key);
			object obj8 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 119));
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object obj9 = default;
			string text2 = string.Format(format, arg, obj9);
			string[] array2 = new string[3];
			string[] array3 = new string[3];
			bool flag22 = array3 == null;
			num7 = 255f;
			vector2 = (Vector2)0;
			num2 = num;
			num3 = 0f;
			vector = (Vector2)obj9;
			num12 = 3;
			if (!flag22)
			{
				bool flag23 = array3.Length <= 0;
				num7 = 255f;
				vector2 = (Vector2)0;
				num2 = num;
				num3 = 0f;
				vector = (Vector2)obj9;
				num12 = unchecked((nint)"lobby.phase.open");
				if (!flag23)
				{
					array3[0] = "lobby.phase.open";
					bool flag24 = array3.Length <= 1;
					num7 = 255f;
					vector2 = (Vector2)0;
					num2 = num;
					num3 = 0f;
					vector = (Vector2)obj9;
					num12 = unchecked((nint)"lobby.phase.closing");
					if (!flag24)
					{
						array3[1] = "lobby.phase.closing";
						bool flag25 = array3.Length <= 2;
						num7 = 255f;
						vector2 = (Vector2)0;
						num2 = num;
						num3 = 0f;
						vector = (Vector2)obj9;
						num12 = unchecked((nint)"lobby.phase.after");
						if (!flag25)
						{
							Type typeFromHandle2 = (Type)(array3 + 48);
							array3[2] = "lobby.phase.after";
							Type type2 = null;
							nint num9 = unchecked((nint)"lobby.phase.after");
							while (true)
							{
								bool flag26 = (nint)type2 >= array3.Length;
								num7 = 255f;
								vector2 = (Vector2)0;
								num2 = num;
								num3 = 0f;
								vector = (Vector2)obj9;
								if (flag26)
								{
									break;
								}
								string text3 = LockerTexts.Get(array3[(object)type2]);
								bool flag27 = array2 == null;
								num7 = 255f;
								vector2 = (Vector2)0;
								num2 = num;
								num3 = 0f;
								vector = (Vector2)obj9;
								component = (Component)(object)array3[(object)type2];
								if (flag27)
								{
									goto IL_1359;
								}
								bool flag28 = (nint)type2 >= array2.Length;
								num7 = 255f;
								vector2 = (Vector2)0;
								num2 = num;
								num3 = 0f;
								vector = (Vector2)obj9;
								num9 = unchecked((nint)null);
								typeFromHandle2 = type2;
								if (flag28)
								{
									break;
								}
								array2[(object)type2] = text3;
								object obj10 = type2 + 4;
								object obj11 = obj10 * 8;
								typeFromHandle2 = (Type)(object)((object)array2 + obj11);
								type2 = (Type)(type2 + 1);
								bool flag29 = (nint)type2 < 3;
								num9 = (nint)text3;
								if (flag29)
								{
									continue;
								}
								goto IL_15c6;
							}
							goto IL_1344;
						}
					}
				}
				goto IL_156e;
			}
			ex = new NullReferenceException();
			goto IL_18cf;
			IL_156e:
			throw new IndexOutOfRangeException();
			IL_1344:
			throw new IndexOutOfRangeException();
			IL_15c6:
			_ = Gold;
			Color color2 = default;
			TextAnchor alignment = default;
			Font font = default;
			Text text4 = NewText("Date", transform2, (Vector2)num, (Vector2)num, (int)color, color2, alignment, font);
			bool flag30 = (object)text4 == null;
			num7 = 255f;
			vector2 = (Vector2)num;
			num2 = num;
			num3 = num;
			vector = (Vector2)num;
			component = (Component)(object)"Date";
			if (!flag30)
			{
				text4.text = text2;
				Transform parent3;
				if (_slot == 0)
				{
					Transform transform5 = base.transform;
					parent3 = transform5;
				}
				else
				{
					parent3 = transform2;
				}
				_ = Gold;
				Image image2 = NewImage("Line", parent3, (Vector2)num, (Vector2)num, color);
				bool flag31 = (object)image2 == null;
				num7 = 255f;
				vector2 = (Vector2)num;
				num2 = num;
				num3 = num;
				vector = (Vector2)num;
				component = (Component)(object)"Line";
				if (!flag31)
				{
					RectTransform rectTransform = image2.rectTransform;
					_line = rectTransform;
					bool flag32 = (object)_line == null;
					num7 = 255f;
					vector2 = (Vector2)num;
					num2 = num;
					num3 = 3f;
					vector = (Vector2)num;
					component = _line;
					if (!flag32)
					{
						_line.sizeDelta = (Vector2)num;
						if (_slot == 0)
						{
							num2 = 0f;
						}
						else
						{
							num2 = 1f;
						}
						bool flag33 = (object)_line == null;
						num7 = 255f;
						vector2 = (Vector2)num;
						num3 = 3f;
						vector = (Vector2)0;
						component = _line;
						if (!flag33)
						{
							Vector3 localScale = (Vector3)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
							_ = 1f;
							_line.localScale = localScale;
							Type[] array4 = new Type[2];
							Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
							bool flag34 = array4 == null;
							num7 = 255f;
							vector2 = (Vector2)num;
							num2 = num;
							num3 = 3f;
							vector = (Vector2)0;
							component = (Component)(object)typeof(RectTransform);
							if (!flag34)
							{
								bool flag35 = (object)typeFromHandle4 == null;
								nint num9 = unchecked((nint)null);
								Type typeFromHandle2 = typeof(RectTransform);
								if (!flag35)
								{
									nint num16 = (nint)array4;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2050 @ rdx_v108 (Il2CppClass<System.Type[]>)+40]");
									num9 = 0;
									Canvas canvas7 = ((GameObject)(object)typeFromHandle4).AddComponent<Canvas>();
									bool flag36 = (object)canvas7 == null;
									typeFromHandle2 = typeFromHandle4;
									num7 = 255f;
									vector2 = (Vector2)num;
									num2 = num;
									num3 = 3f;
									vector = (Vector2)0;
									component = (Component)(object)typeFromHandle4;
									if (flag36)
									{
										Canvas canvas8 = ((GameObject)(object)component).AddComponent<Canvas>();
										throw canvas8;
									}
								}
								bool flag37 = array4.Length <= 0;
								num7 = 255f;
								vector2 = (Vector2)num;
								num2 = num;
								num3 = 3f;
								vector = (Vector2)0;
								if (!flag37)
								{
									array4[0] = typeFromHandle4;
									Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectMask2D));
									bool flag38 = (object)typeFromHandle5 == null;
									num9 = unchecked((nint)null);
									typeFromHandle2 = typeof(RectMask2D);
									if (!flag38)
									{
										nint num17 = (nint)array4;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2078 @ rdx_v106 (Il2CppClass<System.Type[]>)+40]");
										num9 = 0;
										Canvas canvas9 = ((GameObject)(object)typeFromHandle5).AddComponent<Canvas>();
										bool flag39 = (object)canvas9 == null;
										typeFromHandle2 = typeFromHandle5;
										num7 = 255f;
										vector2 = (Vector2)num;
										num2 = num;
										num3 = 3f;
										vector = (Vector2)0;
										Canvas canvas10 = (Canvas)(object)typeFromHandle5;
										if (flag39)
										{
											Canvas canvas11 = ((GameObject)(object)canvas10).AddComponent<Canvas>();
											throw canvas11;
										}
									}
									bool flag40 = array4.Length <= 1;
									num7 = 255f;
									vector2 = (Vector2)num;
									num2 = num;
									num3 = 3f;
									vector = (Vector2)0;
									if (!flag40)
									{
										array4[1] = typeFromHandle5;
										GameObject gameObject6 = new GameObject("WordWindow", array4);
										bool flag41 = (object)gameObject6 == null;
										num7 = 255f;
										vector2 = (Vector2)0;
										num2 = num;
										num3 = 3f;
										vector = (Vector2)array4;
										component = (Component)(object)gameObject6;
										if (!flag41)
										{
											Transform transform6 = gameObject6.transform;
											bool flag42 = (object)transform6 == null;
											num7 = 255f;
											vector2 = (Vector2)0;
											num2 = num;
											num3 = 3f;
											vector = (Vector2)array4;
											component = (Component)(object)gameObject6;
											if (!flag42)
											{
												bool flag43 = (object)transform6.GetType() != typeof(RectTransform);
												Transform transform7 = null;
												if (!flag43)
												{
													transform7 = transform6;
												}
												bool flag44 = (object)transform7 == null;
												num7 = 255f;
												vector2 = (Vector2)0;
												num2 = num;
												num3 = 3f;
												vector = (Vector2)array4;
												num12 = (nint)typeof(RectTransform);
												if (flag44)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
													goto IL_156e;
												}
												transform7.SetParent(transform2, worldPositionStays: false);
												((RectTransform)transform7).anchorMin = (Vector2)num;
												((RectTransform)transform7).anchorMax = (Vector2)num;
												nint num18 = (nint)typeof(Vector2);
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2161 @ rax_v136 (Il2CppClass<UnityEngine.Vector2>)+B8]");
												nint num19 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2162 @ rcx_v122 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
												num3 = 0f;
												((RectTransform)transform7).offsetMax = (Vector2)num;
												((RectTransform)transform7).offsetMin = (Vector2)num;
												RectMask2D component3 = gameObject6.GetComponent<RectMask2D>();
												_ = 0;
												_ = 10;
												bool flag45 = (object)component3 == null;
												num7 = 255f;
												vector2 = (Vector2)0;
												num2 = num;
												vector = (Vector2)0;
												component = (Component)(object)gameObject6;
												if (!flag45)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-39]");
													component3.softness = (Vector2Int)0;
													num2 = (float)Cream;
													_ = Cream;
													Text text5 = (_word = NewText("TimeSlot", transform7, (Vector2)num, (Vector2)num, (int)color, color2, alignment, font));
													int slot = _slot;
													component = _word;
													bool flag46 = _slot >= array2.Length;
													num7 = 44f / 75f;
													vector2 = (Vector2)num;
													num3 = 0.96000004f;
													vector = (Vector2)num;
													num9 = (nint)text5;
													typeFromHandle2 = (Type)(object)_word;
													if (flag46)
													{
														goto IL_1344;
													}
													bool flag47 = (object)_word == null;
													num7 = 44f / 75f;
													vector2 = (Vector2)num;
													num3 = 0.96000004f;
													vector = (Vector2)num;
													if (!flag47)
													{
														nint num20 = (nint)component;
														Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2187 @ r8_v44 (Il2CppClass<UnityEngine.Component>)+5E8] (should have been resolved before IL gen)");
														if (_slot == 0)
														{
															return;
														}
														num2 = (float)Cream;
														_ = Cream;
														Text oldWord = NewText("PrevTimeSlot", transform7, (Vector2)num, (Vector2)num, (int)color, color2, alignment, font);
														_oldWord = oldWord;
														component = _oldWord;
														num9 = _slot - 1;
														bool flag48 = num9 >= array2.Length;
														num7 = 44f / 75f;
														vector2 = (Vector2)num;
														num3 = 0.96000004f;
														vector = (Vector2)num;
														typeFromHandle2 = (Type)(object)_oldWord;
														if (flag48)
														{
															goto IL_1344;
														}
														bool flag49 = (object)_oldWord == null;
														num7 = 44f / 75f;
														vector2 = (Vector2)num;
														num3 = 0.96000004f;
														vector = (Vector2)num;
														if (!flag49)
														{
															nint num21 = (nint)component;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2240 @ r8_v48 (Il2CppClass<UnityEngine.Component>)+5F0]");
															vector = (Vector2)0;
															Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2240 @ r8_v48 (Il2CppClass<UnityEngine.Component>)+5E8] (should have been resolved before IL gen)");
															bool flag50 = (object)_word == null;
															num7 = 44f / 75f;
															vector2 = (Vector2)num;
															num3 = 0.96000004f;
															if (!flag50)
															{
																RectTransform rectTransform2 = _word.rectTransform;
																bool flag51 = (object)rectTransform2 == null;
																num7 = 44f / 75f;
																vector2 = (Vector2)num;
																num3 = 0.96000004f;
																component = _word;
																if (!flag51)
																{
																	rectTransform2.anchoredPosition = (Vector2)num;
																	Color color3 = _word.color;
																	Color color4 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
																	_ = 0;
																	_word.color = color4;
																	return;
																}
															}
														}
													}
												}
											}
										}
										goto IL_1359;
									}
								}
								goto IL_1344;
							}
						}
					}
				}
			}
			goto IL_1359;
		}

		private unsafe static Text NewText(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, int size, Color color, TextAnchor alignment, Font font)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_004a: Expected VT, but got Obj
			//IL_007d: Expected I, but got Obj
			//IL_008d: Expected Obj, but got I
			//IL_00be: Expected VT, but got Obj
			//IL_010f: Expected VT, but got Obj
			//IL_013d: Expected I, but got Obj
			//IL_014d: Expected Obj, but got I
			//IL_01ee: Expected VT, but got Obj
			//IL_01f7: Expected VT, but got I4
			//IL_0207: Expected VT, but got Obj
			//IL_0239: Expected VT, but got Obj
			//IL_0242: Expected VT, but got I4
			//IL_0258: Expected VT, but got Obj
			//IL_0413: Expected VT, but got Obj
			//IL_041c: Expected VT, but got I4
			//IL_042a: Expected I, but got Obj
			//IL_0446: Expected I, but got Obj
			//IL_02f5: Expected VT, but got I4
			//IL_02fe: Expected VT, but got I4
			//IL_0304: Expected Obj, but got I
			//IL_030c: Expected VT, but got Obj
			//IL_0346: Expected VT, but got Ref
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			Vector2 vector = anchorMin;
			Vector2 vector2 = anchorMax;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (flag)
			{
				goto IL_0387;
			}
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v180 @ rdx_v34 (Il2CppClass<System.Type[]>)+40]");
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
			if (array.Length > 0)
			{
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
				if ((object)typeFromHandle2 != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v369 @ rdx_v32 (Il2CppClass<System.Type[]>)+40]");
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
				if (array.Length > 1)
				{
					array[1] = typeFromHandle2;
					GameObject gameObject = new GameObject(name, array);
					bool flag4 = (object)gameObject == null;
					vector = (Vector2)array;
					vector2 = (Vector2)0;
					text = name;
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
								goto IL_03cc;
							}
							transform2.SetParent(parent, worldPositionStays: false);
							((RectTransform)transform2).anchorMin = anchorMin;
							((RectTransform)transform2).anchorMax = anchorMax;
							nint num4 = (nint)typeof(Vector2);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v493 @ rax_v30 (Il2CppClass<UnityEngine.Vector2>)+B8]");
							nint num5 = 0;
							Vector2 vector3 = default;
							((RectTransform)transform2).offsetMax = vector3;
							((RectTransform)transform2).offsetMin = vector3;
							Text component = gameObject.GetComponent<Text>();
							bool flag8 = (object)component == null;
							vector = (Vector2)0;
							vector2 = (Vector2)0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag8)
							{
								Font font2 = default;
								component.font = font2;
								int fontSize = default;
								component.fontSize = fontSize;
								object obj5 = default;
								component.color = (Color)(&obj5);
								TextAnchor alignment2 = default;
								component.alignment = alignment2;
								component.horizontalOverflow = HorizontalWrapMode.Wrap;
								component.verticalOverflow = VerticalWrapMode.Overflow;
								component.raycastTarget = false;
								return component;
							}
						}
					}
					goto IL_0387;
				}
			}
			goto IL_03cc;
			IL_0387:
			throw new NullReferenceException();
			IL_03cc:
			return (Text)(object)new IndexOutOfRangeException();
		}

		private unsafe static Image NewImage(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, Color color)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_004a: Expected VT, but got Obj
			//IL_007d: Expected I, but got Obj
			//IL_008d: Expected Obj, but got I
			//IL_00be: Expected VT, but got Obj
			//IL_010f: Expected VT, but got Obj
			//IL_013d: Expected I, but got Obj
			//IL_014d: Expected Obj, but got I
			//IL_01ee: Expected VT, but got Obj
			//IL_01f7: Expected VT, but got I4
			//IL_0207: Expected VT, but got Obj
			//IL_0239: Expected VT, but got Obj
			//IL_0242: Expected VT, but got I4
			//IL_0258: Expected VT, but got Obj
			//IL_03c6: Expected VT, but got Obj
			//IL_03cf: Expected VT, but got I4
			//IL_03dd: Expected I, but got Obj
			//IL_03f9: Expected I, but got Obj
			//IL_02f5: Expected VT, but got I4
			//IL_02fe: Expected VT, but got I4
			//IL_0304: Expected Obj, but got I
			//IL_030c: Expected VT, but got Obj
			//IL_0327: Expected VT, but got Ref
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			Vector2 vector = anchorMin;
			Vector2 vector2 = anchorMax;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (flag)
			{
				goto IL_033a;
			}
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v180 @ rdx_v29 (Il2CppClass<System.Type[]>)+40]");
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
			if (array.Length > 0)
			{
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
				if ((object)typeFromHandle2 != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v370 @ rdx_v27 (Il2CppClass<System.Type[]>)+40]");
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
				if (array.Length > 1)
				{
					array[1] = typeFromHandle2;
					GameObject gameObject = new GameObject(name, array);
					bool flag4 = (object)gameObject == null;
					vector = (Vector2)array;
					vector2 = (Vector2)0;
					text = name;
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
								goto IL_037f;
							}
							transform2.SetParent(parent, worldPositionStays: false);
							((RectTransform)transform2).anchorMin = anchorMin;
							((RectTransform)transform2).anchorMax = anchorMax;
							nint num4 = (nint)typeof(Vector2);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v494 @ rax_v30 (Il2CppClass<UnityEngine.Vector2>)+B8]");
							nint num5 = 0;
							Vector2 vector3 = default;
							((RectTransform)transform2).offsetMax = vector3;
							((RectTransform)transform2).offsetMin = vector3;
							Image component = gameObject.GetComponent<Image>();
							bool flag8 = (object)component == null;
							vector = (Vector2)0;
							vector2 = (Vector2)0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag8)
							{
								object obj5 = default;
								component.color = (Color)(&obj5);
								component.raycastTarget = false;
								return component;
							}
						}
					}
					goto IL_033a;
				}
			}
			goto IL_037f;
			IL_033a:
			throw new NullReferenceException();
			IL_037f:
			return (Image)(object)new IndexOutOfRangeException();
		}

		private static void Stretch(RectTransform rect, Vector2 anchorMin, Vector2 anchorMax)
		{
			rect.anchorMin = anchorMin;
			rect.anchorMax = anchorMax;
			Vector2 vector = default;
			rect.offsetMax = vector;
			rect.offsetMin = vector;
		}

		static TimeSlotCard()
		{
			Color color = default;
			Gold = color;
			Cream = color;
		}
	}
}
