using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace WRMY.Lobby
{
	public class LobbyCuts : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CBurstAnim_003Ed__33 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameObject go;

			public LobbyCuts _003C_003E4__this;

			private RectTransform _003Crt_003E5__2;

			private Image _003Cimg_003E5__3;

			private Vector2 _003Cstart_003E5__4;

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
			public _003CBurstAnim_003Ed__33(int _003C_003E1__state)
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
				//IL_001e: Expected I4, but got I8
				//IL_01dc: Expected I4, but got I8
				//IL_03f2: Expected Obj, but got I4
				//IL_0427: Expected Obj, but got I4
				//IL_0546: Expected I, but got Obj
				//IL_02ba: Expected F4, but got I4
				//IL_057d: Expected F4, but got VT
				//IL_05d6: Expected Obj, but got I4
				//IL_05de: Expected Obj, but got I
				//IL_01a6: Expected F4, but got VT
				//IL_02ce: Expected VT, but got Ref
				//IL_02f0: Expected Obj, but got I4
				//IL_02fa: Expected F4, but got VT
				//IL_0321: Expected VT, but got F4
				LobbyCuts lobbyCuts = _003C_003E4__this;
				GameObject gameObject;
				GameObject typeFromHandle;
				NullReferenceException ex;
				float num3;
				if (_003C_003E1__state == 0)
				{
					gameObject = go;
					_003C_003E1__state = -1;
					if ((object)go != null)
					{
						Transform transform = go.transform;
						if ((object)transform == null)
						{
							_003Crt_003E5__2 = (RectTransform)transform;
						}
						else
						{
							bool flag = (object)transform.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag)
							{
								transform2 = transform;
							}
							bool flag2 = (object)transform2 == null;
							typeFromHandle = (GameObject)(object)typeof(RectTransform);
							if (flag2)
							{
								goto IL_05f6;
							}
							_003Crt_003E5__2 = (RectTransform)transform2;
							bool flag3 = (object)transform.GetType() != typeof(RectTransform);
							Transform transform3 = null;
							if (!flag3)
							{
								transform3 = transform;
							}
							bool flag4 = (object)transform3 == null;
							ex = (NullReferenceException)(object)transform;
							gameObject = (GameObject)(object)typeof(RectTransform);
							if (flag4)
							{
								goto IL_0605;
							}
						}
						gameObject = go;
						if ((object)go != null)
						{
							Image component = go.GetComponent<Image>();
							_003Cimg_003E5__3 = component;
							bool flag5 = (object)_003Crt_003E5__2 == null;
							gameObject = (GameObject)(object)_003Crt_003E5__2;
							if (!flag5)
							{
								Vector2 vector = (_003Cstart_003E5__4 = _003Crt_003E5__2.anchoredPosition);
								_003Ct_003E5__5 = 0f;
								float num2 = default;
								float num = num2;
								num3 = (float)vector;
								goto IL_0516;
							}
						}
					}
					goto IL_047d;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_046f;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				num3 = unscaledDeltaTime + _003Ct_003E5__5;
				_003Ct_003E5__5 = num3;
				goto IL_0516;
				IL_046f:
				return false;
				IL_05f6:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				bool result = default;
				return result;
				IL_0605:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				typeFromHandle = gameObject;
				goto IL_05f6;
				IL_047d:
				ex = new NullReferenceException();
				goto IL_0605;
				IL_0516:
				if (0.55f > _003Ct_003E5__5 && go != null)
				{
					float num4 = _003Ct_003E5__5 / 0.55f;
					float num5 = 1f - num4;
					float num6 = num5 * num5;
					float num7 = 1f - num6;
					nint num8 = (nint)typeof(Vector3);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rax_v20 (Il2CppClass<UnityEngine.Vector3>)+B8]");
					nint num9 = 0;
					float num10;
					if (0f > num7)
					{
						num10 = 0f;
					}
					else
					{
						num10 = ((num7 > 1f) ? 1f : num7);
					}
					num3 = (float)Vector3.one;
					float num11 = num10 * 0.8000001f;
					float num = num11 + 0.4f;
					float num12 = (float)Vector3.one * num;
					float num14 = default;
					float num13 = num14 * num;
					bool flag6 = (object)_003Crt_003E5__2 == null;
					object obj = 0;
					gameObject = (GameObject)num9;
					if (!flag6)
					{
						float num15 = default;
						_003Crt_003E5__2.localScale = (Vector3)(&num15);
						bool flag7 = (object)_003Crt_003E5__2 == null;
						num12 = num14;
						obj = 0;
						num3 = (float)_003Cstart_003E5__4;
						gameObject = (GameObject)(object)_003Crt_003E5__2;
						if (!flag7)
						{
							_003Crt_003E5__2.anchoredPosition = (Vector2)num14;
							bool flag8 = 0.5f > num4;
							float num16 = 1f;
							if (!flag8)
							{
								float num17 = num4 - 0.5f;
								float num18 = num17 + num17;
								num16 = 1f - num18;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18049CD00");
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				else
				{
					if (!(go != null))
					{
						goto IL_046f;
					}
					bool flag9 = (object)_003C_003E4__this == null;
					object obj = 0;
					gameObject = go;
					if (!flag9)
					{
						bool flag10 = lobbyCuts._bursts == null;
						obj = 0;
						gameObject = (GameObject)(object)lobbyCuts._bursts;
						if (!flag10)
						{
							bool flag11 = ((List<object>)(object)lobbyCuts._bursts).Remove((object)go);
							UnityEngine.Object.Destroy(go);
							goto IL_046f;
						}
					}
				}
				goto IL_047d;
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
		private sealed class _003CFade_003Ed__23 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Image img;

			public bool on;

			public float seconds;

			public LobbyCuts _003C_003E4__this;

			private float _003Cfrom_003E5__2;

			private float _003Cto_003E5__3;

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
			public _003CFade_003Ed__23(int _003C_003E1__state)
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
				//IL_00d7: Expected I4, but got I8
				//IL_0312: Expected I4, but got Obj
				//IL_01f5: Expected VT, but got Ref
				//IL_0193: Expected VT, but got Ref
				//IL_02b2: Expected VT, but got Ref
				LobbyCuts lobbyCuts = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)img == null)
					{
						goto IL_0304;
					}
					Color color = img.color;
					bool flag = !on;
					_003Cfrom_003E5__2 = color.a;
					if (!flag)
					{
						_003Cto_003E5__3 = 1f;
						_003Ct_003E5__4 = 0f;
					}
					else
					{
						_003Cto_003E5__3 = 0f;
						_003Ct_003E5__4 = 0f;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_02f6;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__4;
					_003Ct_003E5__4 = num;
				}
				object obj = default;
				if (seconds > _003Ct_003E5__4)
				{
					float num2 = _003Ct_003E5__4 / seconds;
					if (0f > num2 || num2 > 1f)
					{
					}
					if ((object)img != null)
					{
						Color color2 = img.color;
						img.color = (Color)(&obj);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)img != null)
				{
					Color color3 = img.color;
					img.color = (Color)(&obj);
					if (on)
					{
						goto IL_036b;
					}
					if ((object)img != null)
					{
						GameObject gameObject = img.gameObject;
						if ((object)gameObject != null)
						{
							gameObject.SetActive(value: false);
							if ((object)img != null)
							{
								Color color4 = img.color;
								img.color = (Color)(&obj);
								goto IL_036b;
							}
						}
					}
				}
				goto IL_0304;
				IL_036b:
				if ((object)_003C_003E4__this != null && lobbyCuts._fades != null)
				{
					bool flag2 = ((Dictionary<object, object>)(object)lobbyCuts._fades).Remove((object)img);
					goto IL_02f6;
				}
				goto IL_0304;
				IL_02f6:
				return false;
				IL_0304:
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
		private sealed class _003CJolt_003Ed__34 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LobbyCuts _003C_003E4__this;

			private Vector2 _003CbasePos_003E5__2;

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
			public _003CJolt_003Ed__34(int _003C_003E1__state)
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
				//IL_008f: Expected I4, but got I8
				//IL_01a9: Expected I4, but got Obj
				//IL_01e3: Expected I, but got Obj
				LobbyCuts lobbyCuts = _003C_003E4__this;
				float num3;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						if (!(lobbyCuts._volcano != null))
						{
							goto IL_018d;
						}
						nint num = (nint)typeof(Vector2);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v305 @ rax_v17 (Il2CppClass<UnityEngine.Vector2>)+B8]");
						nint num2 = 0;
						_003CbasePos_003E5__2 = Vector2.zero;
						_003Ct_003E5__3 = 0f;
						num3 = _003Ct_003E5__3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v307 @ rcx_v14 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
						_ = 0;
						goto IL_00d2;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_018d;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					num3 = (_003Ct_003E5__3 = unscaledDeltaTime + _003Ct_003E5__3);
					if ((object)_003C_003E4__this != null)
					{
						goto IL_00d2;
					}
				}
				goto IL_019b;
				IL_019b:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_018d:
				return false;
				IL_00d2:
				Vector2 anchoredPosition = default;
				if (0.15f > num3)
				{
					Vector2 insideUnitCircle = UnityEngine.Random.insideUnitCircle;
					if ((object)lobbyCuts._volcano != null)
					{
						lobbyCuts._volcano.anchoredPosition = anchoredPosition;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)lobbyCuts._volcano != null)
				{
					lobbyCuts._volcano.anchoredPosition = anchoredPosition;
					goto IL_018d;
				}
				goto IL_019b;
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
		private sealed class _003CSequence_003Ed__17 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LobbyCuts _003C_003E4__this;

			private float _003Cwait_003E5__2;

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
			public _003CSequence_003Ed__17(int _003C_003E1__state)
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
				//IL_0344: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_008a: Expected I4, but got I8
				//IL_036a: Expected I4, but got Obj
				//IL_0052: Expected I4, but got I8
				LobbyCuts lobbyCuts = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj != 1)
						{
							goto IL_0318;
						}
						_003C_003E1__state = -1;
						float unscaledDeltaTime = Time.unscaledDeltaTime;
						float num = unscaledDeltaTime + _003Ct_003E5__3;
						_003Ct_003E5__3 = num;
						goto IL_0393;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						goto IL_00a9;
					}
					goto IL_035c;
				}
				_003C_003E1__state = -1;
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
				IL_02fe:
				lobbyCuts._sequence = null;
				_003C_003E4__this.FinishSequence();
				goto IL_0318;
				IL_035c:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0326:
				lobbyCuts._sequence = null;
				goto IL_0318;
				IL_01e7:
				object obj2;
				string s = ((string)obj2).Substring(1);
				float num2 = Num(s, 0f);
				_003Cwait_003E5__2 = num2;
				_003Ct_003E5__3 = 0f;
				goto IL_0393;
				IL_0318:
				return false;
				IL_0393:
				if (!(_003Cwait_003E5__2 > _003Ct_003E5__3))
				{
					if ((object)_003C_003E4__this != null && lobbyCuts._pending != null)
					{
						object obj3 = ((Queue<object>)(object)lobbyCuts._pending).Dequeue();
						goto IL_00a9;
					}
				}
				else
				{
					if (!Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.Space))
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 2;
						return true;
					}
					if ((object)_003C_003E4__this != null)
					{
						goto IL_02fe;
					}
				}
				goto IL_035c;
				IL_00a9:
				while (true)
				{
					Queue<object> pending = (Queue<object>)(object)lobbyCuts._pending;
					if (lobbyCuts._pending == null)
					{
						break;
					}
					if (pending._size > 0)
					{
						obj2 = ((Queue<object>)(object)lobbyCuts._pending).Peek();
						if (obj2 == null)
						{
							break;
						}
						if (((string)obj2).StartsWith("~"))
						{
							goto IL_01e7;
						}
						if (lobbyCuts._pending == null)
						{
							break;
						}
						object obj4 = ((Queue<object>)(object)lobbyCuts._pending).Dequeue();
						_003C_003E4__this.Apply((string)obj2, instant: false);
						if (!Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.Space))
						{
							continue;
						}
						goto IL_02fe;
					}
					goto IL_0326;
				}
				goto IL_035c;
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

		private const string Folder = "LobbyCuts/";

		private const float DefaultFade = 0.4f;

		private static readonly (string name, int left, int top, int right, int bottom)[] Layout;

		private readonly Dictionary<string, Image> _images = new Dictionary<string, Image>(StringComparer.OrdinalIgnoreCase);

		private readonly Dictionary<Image, Coroutine> _fades = new Dictionary<Image, Coroutine>();

		private RectTransform _volcano;

		private Image _penis;

		private Image _boom;

		private bool _erupting;

		private float _cycle;

		private Coroutine _sequence;

		private readonly Queue<string> _pending = new Queue<string>();

		private readonly Dictionary<Image, bool> _fadeTarget = new Dictionary<Image, bool>();

		private const float Period = 1.4f;

		private static readonly float[] KeyT;

		private static readonly Vector2[] KeyS;

		private static readonly float[] BurstAt;

		private readonly List<GameObject> _bursts = new List<GameObject>();

		public static LobbyCuts Get(RectTransform dialogueLayer)
		{
			//IL_0093: Expected VT, but got Obj
			//IL_00c8: Expected I, but got Obj
			//IL_00de: Expected I, but got Obj
			//IL_038d: Expected I, but got Obj
			LobbyCuts lobbyCuts;
			if (dialogueLayer != null)
			{
				if ((object)dialogueLayer != null)
				{
					Transform transform = dialogueLayer.Find("Cuts");
					if (transform == null)
					{
						Type[] array = new Type[1];
						Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
						if (array != null)
						{
							bool flag = (object)typeFromHandle == null;
							nint num = unchecked((nint)null);
							if (!flag)
							{
								nint num2 = (nint)array;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v371 @ rdx_v28 (Il2CppClass<System.Type[]>)+40]");
								num = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj = default;
								if (obj == null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj2 = default;
									throw obj2;
								}
							}
							if (array.Length <= 0)
							{
								IndexOutOfRangeException ex = new IndexOutOfRangeException();
								Type[] array2 = null;
								goto IL_03b0;
							}
							array[0] = typeFromHandle;
							GameObject gameObject = new GameObject("Cuts", array);
							if ((object)gameObject != null)
							{
								Transform transform2 = gameObject.transform;
								if ((object)transform2 != null)
								{
									bool flag2 = (object)transform2.GetType() != typeof(RectTransform);
									Transform transform3 = null;
									if (!flag2)
									{
										transform3 = transform2;
									}
									bool flag3 = (object)transform3 == null;
									num = (nint)typeof(RectTransform);
									Type[] array2 = array;
									IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform2;
									if (flag3)
									{
										goto IL_03b0;
									}
									transform3.SetParent(dialogueLayer, worldPositionStays: false);
									Vector2 vector = default;
									((RectTransform)transform3).pivot = vector;
									((RectTransform)transform3).anchorMax = vector;
									((RectTransform)transform3).anchorMin = vector;
									((RectTransform)transform3).sizeDelta = vector;
									Transform transform4 = dialogueLayer.Find("StandingCG");
									if (transform4 != null)
									{
										if ((object)transform4 == null)
										{
											goto IL_034e;
										}
										int siblingIndex = transform4.GetSiblingIndex();
										int siblingIndex2 = siblingIndex + 1;
										transform3.SetSiblingIndex(siblingIndex2);
									}
									lobbyCuts = gameObject.AddComponent<LobbyCuts>();
									if ((object)lobbyCuts != null)
									{
										lobbyCuts.Build();
										goto IL_03ab;
									}
								}
							}
						}
					}
					else if ((object)transform != null)
					{
						lobbyCuts = transform.GetComponent<LobbyCuts>();
						goto IL_03ab;
					}
				}
				goto IL_034e;
			}
			return null;
			IL_03b0:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_034e;
			IL_034e:
			return (LobbyCuts)(object)new NullReferenceException();
			IL_03ab:
			return lobbyCuts;
		}

		private unsafe void Build()
		{
			//IL_004c: Expected Obj, but got I4
			//IL_0055: Expected Obj, but got I4
			//IL_032a: Unknown result type (might be due to invalid IL or missing references)
			//IL_032f: Expected Ref, but got Unknown
			//IL_0063: Unknown result type (might be due to invalid IL or missing references)
			//IL_0068: Expected Obj, but got Unknown
			//IL_008b: Expected Obj, but got I
			//IL_0352: Unknown result type (might be due to invalid IL or missing references)
			//IL_0357: Expected Ref, but got Unknown
			//IL_00d8: Expected Obj, but got I
			//IL_0100: Expected Obj, but got I
			//IL_02e7: Expected Obj, but got I
			//IL_0128: Expected Obj, but got I
			//IL_0302: Unknown result type (might be due to invalid IL or missing references)
			//IL_0307: Expected Obj, but got Unknown
			//IL_0175: Expected Obj, but got I
			//IL_018f: Expected Obj, but got I
			//IL_01d5: Expected Obj, but got I
			//IL_02b6: Expected Obj, but got I
			//IL_02bf: Unknown result type (might be due to invalid IL or missing references)
			//IL_02c4: Expected Obj, but got Unknown
			Transform parent = base.transform;
			RectTransform volcano = NewRect("Volcano", parent);
			_volcano = volcano;
			Vector2 vector = default;
			_volcano.sizeDelta = vector;
			(string, int, int, int, int)[] layout = Layout;
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj2 < layout.Length)
			{
				object obj3 = obj * 2;
				object obj4 = obj + obj3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ r15_v3 (System.ValueTuple`5<System.String, System.Int32, System.Int32, System.Int32, System.Int32>[])+20+v479 @ rcx_v14*8]");
				string path = "LobbyCuts/" + (string)0;
				Sprite sprite = Resources.Load<Sprite>(path);
				Transform parent2;
				if (sprite != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ r15_v3 (System.ValueTuple`5<System.String, System.Int32, System.Int32, System.Int32, System.Int32>[])+20+v479 @ rcx_v14*8]");
					if ((string)0 != "PenisCut")
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ r15_v3 (System.ValueTuple`5<System.String, System.Int32, System.Int32, System.Int32, System.Int32>[])+20+v479 @ rcx_v14*8]");
						if ((string)0 != "Penis")
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ r15_v3 (System.ValueTuple`5<System.String, System.Int32, System.Int32, System.Int32, System.Int32>[])+20+v479 @ rcx_v14*8]");
							if ((string)0 != "Boom")
							{
								Transform transform = base.transform;
								parent2 = transform;
								goto IL_0160;
							}
						}
					}
					parent2 = _volcano;
					goto IL_0160;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ r15_v3 (System.ValueTuple`5<System.String, System.Int32, System.Int32, System.Int32, System.Int32>[])+20+v479 @ rcx_v14*8]");
				string message = "[LobbyCuts] Missing sprite LobbyCuts/" + (string)0;
				Debug.LogWarning(message);
				obj++;
				obj2 = obj;
				continue;
				IL_0160:
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ r15_v3 (System.ValueTuple`5<System.String, System.Int32, System.Int32, System.Int32, System.Int32>[])+20+v479 @ rcx_v14*8]");
				RectTransform rectTransform = NewRect((string)0, parent2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ r15_v3 (System.ValueTuple`5<System.String, System.Int32, System.Int32, System.Int32, System.Int32>[])+20+v479 @ rcx_v14*8]");
				bool flag;
				if ((string)0 == "Penis")
				{
					flag = true;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ r15_v3 (System.ValueTuple`5<System.String, System.Int32, System.Int32, System.Int32, System.Int32>[])+20+v479 @ rcx_v14*8]");
					bool flag2 = (string)0 == "Boom";
					flag = ((!flag2) ? flag2 : flag2);
				}
				rectTransform.pivot = vector;
				rectTransform.sizeDelta = vector;
				if (flag)
				{
				}
				rectTransform.anchoredPosition = vector;
				GameObject gameObject = rectTransform.gameObject;
				Image image = gameObject.AddComponent<Image>();
				image.sprite = sprite;
				image.raycastTarget = false;
				GameObject gameObject2 = rectTransform.gameObject;
				gameObject2.SetActive(value: false);
				Dictionary<string, Image> images = _images;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ r15_v3 (System.ValueTuple`5<System.String, System.Int32, System.Int32, System.Int32, System.Int32>[])+20+v479 @ rcx_v14*8]");
				((Dictionary<object, object>)(object)images)[(object)0] = image;
				obj++;
				obj2 = obj;
			}
			_volcano.SetAsLastSibling();
			bool flag3 = ((Dictionary<object, object>)(object)_images).TryGetValue((object)"Penis", out *(object*)(this + 56));
			bool flag4 = ((Dictionary<object, object>)(object)_images).TryGetValue((object)"Boom", out *(object*)(this + 64));
		}

		private static RectTransform NewRect(string name, Transform parent)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_0072: Expected I, but got Obj
			//IL_0082: Expected Obj, but got I
			//IL_00ab: Expected Obj, but got I
			//IL_00b3: Expected VT, but got Obj
			//IL_0123: Expected I, but got Obj
			//IL_012c: Expected Obj, but got I4
			//IL_013c: Expected VT, but got Obj
			//IL_016e: Expected I, but got Obj
			//IL_0177: Expected Obj, but got I4
			//IL_018d: Expected VT, but got Obj
			//IL_027e: Expected I, but got Obj
			//IL_0287: Expected Obj, but got I4
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				bool flag2 = (object)typeFromHandle == null;
				string text2 = null;
				if (!flag2)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v17 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v17 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length <= 0)
				{
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					goto IL_02ab;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				nint num2 = (nint)array;
				object obj3 = 0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					num2 = (nint)array;
					obj3 = 0;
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
						num2 = (nint)array;
						obj3 = 0;
						text2 = (string)(object)typeof(RectTransform);
						IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
						if (!flag7)
						{
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							return (RectTransform)transform2;
						}
						goto IL_02ab;
					}
				}
			}
			throw new NullReferenceException();
			IL_02ab:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			RectTransform result = default;
			return result;
		}

		public void Run(string spec)
		{
			//IL_0059: Expected Obj, but got I4
			//IL_0062: Expected Obj, but got I4
			//IL_0088: Unknown result type (might be due to invalid IL or missing references)
			//IL_008d: Expected Obj, but got Unknown
			FinishSequence();
			string[] array = spec.Split(new char[2] { ' ', ',' }, StringSplitOptions.RemoveEmptyEntries);
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj < array.Length)
			{
				((Queue<object>)(object)_pending).Enqueue((object)array[obj2]);
				obj2++;
				obj = obj2;
			}
			_003CSequence_003Ed__17 obj3 = new _003CSequence_003Ed__17(0);
			obj3._003C_003E1__state = 0;
			obj3._003C_003E4__this = this;
			Coroutine sequence = StartCoroutine(obj3);
			_sequence = sequence;
		}

		public void FinishSequence()
		{
			if (_sequence != null)
			{
				StopCoroutine(_sequence);
			}
			_sequence = null;
			Queue<string> pending = _pending;
			if (_pending != null)
			{
				List<KeyValuePair<Image, Coroutine>>.Enumerator enumerator = default;
				Coroutine coroutine = default;
				do
				{
					if (pending._size > 0)
					{
						if (_pending == null)
						{
							break;
						}
						object obj = ((Queue<object>)(object)_pending).Dequeue();
						if (obj == null)
						{
							break;
						}
						if (!((string)obj).StartsWith("~"))
						{
							Apply((string)obj, instant: true);
						}
						pending = _pending;
						continue;
					}
					List<KeyValuePair<Image, Coroutine>> list = (List<KeyValuePair<Image, Coroutine>>)(object)new List<KeyValuePair<object, object>>((IEnumerable<KeyValuePair<object, object>>)_fades);
					if (list == null)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
					while (enumerator.MoveNext())
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
						if (coroutine != null)
						{
							StopCoroutine(coroutine);
						}
						bool flag = _fadeTarget == null;
						if (!flag)
						{
							bool flag2 = ((Dictionary<object, bool>)(object)_fadeTarget).TryGetValue((object)coroutine, out bool _);
							bool active = !flag;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18049CD00");
							if (coroutine != null)
							{
								GameObject gameObject = ((Component)(object)coroutine).gameObject;
								if ((object)gameObject != null)
								{
									gameObject.SetActive(active);
									continue;
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					enumerator.Dispose();
					if (_fades == null)
					{
						break;
					}
					_fades.Clear();
					return;
				}
				while (_pending != null);
			}
			throw new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CSequence_003Ed__17))]
		private IEnumerator Sequence()
		{
			_003CSequence_003Ed__17 obj = new _003CSequence_003Ed__17(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private static bool Clicked()
		{
			if (Input.GetMouseButtonDown(0))
			{
				return true;
			}
			return Input.GetKeyDown(KeyCode.Space);
		}

		private void Apply(string token, bool instant)
		{
			//IL_00c9: Expected F4, but got I4
			bool flag = token.StartsWith("-");
			bool flag2 = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
			string text = token.TrimStart('+', '-');
			string[] array = text.Split(':');
			string text2 = array[0].Trim();
			float seconds;
			if (instant)
			{
				seconds = 0f;
			}
			else
			{
				string s = ((array.Length <= 1) ? "" : array[1]);
				float num = Num(s, 0.4f);
				seconds = num;
			}
			if (!text2.Equals("Volcano", StringComparison.OrdinalIgnoreCase))
			{
				if (_images.ContainsKey(text2))
				{
					Show(text2, flag2, seconds);
					return;
				}
				string message = "[LobbyCuts] Unknown picture \"" + text2 + "\"";
				Debug.LogWarning(message);
				return;
			}
			Show("PenisCut", flag2, seconds);
			Show("Penis", flag2, seconds);
			_erupting = flag2;
			_cycle = 0f;
			if (!flag2)
			{
				ClearBursts();
			}
		}

		public void HideAll()
		{
			if (_pending != null)
			{
				_pending.Clear();
				FinishSequence();
				if (_images != null)
				{
					Dictionary<string, Image>.ValueCollection values = _images.Values;
					if (values != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180B69100");
						Dictionary<string, Image>.ValueCollection.Enumerator enumerator = default;
						Component component = default;
						while (true)
						{
							if (enumerator.MoveNext())
							{
								if ((object)component != null)
								{
									GameObject gameObject = component.gameObject;
									if ((object)gameObject == null)
									{
										break;
									}
									gameObject.SetActive(value: false);
									continue;
								}
								throw new NullReferenceException();
							}
							enumerator.Dispose();
							_erupting = false;
							ClearBursts();
							return;
						}
						throw new NullReferenceException();
					}
				}
			}
			throw new NullReferenceException();
		}

		private void Show(string name, bool on, float seconds)
		{
			//IL_021c: Expected I, but got Obj
			//IL_022e: Expected I, but got Obj
			//IL_0137: Expected I, but got Obj
			//IL_0149: Expected I, but got Obj
			if (!((Dictionary<object, object>)(object)_images).TryGetValue((object)name, out object value))
			{
				return;
			}
			if (((Dictionary<object, object>)(object)_fades).TryGetValue(value, out object value2))
			{
				StopCoroutine((Coroutine)value2);
				bool flag = ((Dictionary<object, object>)(object)_fades).Remove(value);
			}
			((Dictionary<object, bool>)(object)_fadeTarget)[value] = on;
			if (0f < seconds && isActiveAndEnabled)
			{
				if (on)
				{
					GameObject gameObject = ((Component)value).gameObject;
					if (!gameObject.activeSelf)
					{
						nint num = (nint)value;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v619 @ r8_v15 (Il2CppClass<System.Object>)+298] (should have been resolved before IL gen)");
						nint num2 = (nint)value;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v626 @ r8_v17 (Il2CppClass<System.Object>)+2A8] (should have been resolved before IL gen)");
						GameObject gameObject2 = ((Component)value).gameObject;
						gameObject2.SetActive(value: true);
					}
				}
				else
				{
					GameObject gameObject3 = ((Component)value).gameObject;
					if (!gameObject3.activeSelf)
					{
						return;
					}
				}
				_003CFade_003Ed__23 obj = new _003CFade_003Ed__23(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.img = (Image)value;
				obj.seconds = seconds;
				obj.on = on;
				Coroutine value3 = StartCoroutine(obj);
				((Dictionary<object, object>)(object)_fades)[value] = value3;
			}
			else
			{
				nint num3 = (nint)value;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v514 @ r8_v7 (Il2CppClass<System.Object>)+298] (should have been resolved before IL gen)");
				nint num4 = (nint)value;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v521 @ r8_v9 (Il2CppClass<System.Object>)+2A8] (should have been resolved before IL gen)");
				GameObject gameObject4 = ((Component)value).gameObject;
				gameObject4.SetActive(on);
			}
		}

		[IteratorStateMachine(typeof(_003CFade_003Ed__23))]
		private IEnumerator Fade(Image img, bool on, float seconds)
		{
			_003CFade_003Ed__23 obj = new _003CFade_003Ed__23(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.img = img;
			obj.seconds = seconds;
			obj.on = on;
			return obj;
		}

		private unsafe static void SetAlpha(Image img, float a)
		{
			//IL_001a: Expected VT, but got Ref
			Color color = img.color;
			object obj = default;
			img.color = (Color)(&obj);
		}

		private static float Num(string s, float fallback)
		{
			CultureInfo invariantCulture = CultureInfo.InvariantCulture;
			if (float.TryParse(s, NumberStyles.Float, invariantCulture, out var result))
			{
				return result;
			}
			return fallback;
		}

		private unsafe void Update()
		{
			//IL_03eb: Expected Obj, but got I4
			//IL_00b2: Expected Obj, but got I4
			//IL_013d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0142: Expected Obj, but got Unknown
			//IL_00df: Unknown result type (might be due to invalid IL or missing references)
			//IL_00e4: Expected Obj, but got Unknown
			//IL_0288: Expected Obj, but got I4
			//IL_0463: Expected F4, but got I4
			//IL_018b: Expected Obj, but got I4
			//IL_02b1: Expected Obj, but got I4
			//IL_011c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0121: Expected Obj, but got Unknown
			//IL_01e3: Invalid comparison between Obj and F4
			//IL_02c8: Expected Obj, but got I4
			//IL_02df: Expected F4, but got I4
			//IL_042f: Expected Obj, but got I
			//IL_0305: Expected VT, but got Ref
			//IL_0319: Expected Obj, but got I4
			//IL_0323: Expected Obj, but got I4
			//IL_03b1: Unknown result type (might be due to invalid IL or missing references)
			//IL_03b6: Expected Obj, but got Unknown
			if (!_erupting || !(_penis != null))
			{
				return;
			}
			float num = _cycle;
			float unscaledDeltaTime = Time.unscaledDeltaTime;
			float num2 = (_cycle = unscaledDeltaTime + _cycle);
			if (!(num2 < 1.4f))
			{
				num += -1.4f;
				float cycle = num2 - 1.4f;
				_cycle = cycle;
			}
			object obj = 0;
			while (true)
			{
				float[] keyT = KeyT;
				object obj2 = keyT.Length - 2;
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) >= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2))
				{
					break;
				}
				float[] keyT2 = KeyT;
				object obj3 = obj + 1;
				if (_cycle > keyT2[obj3])
				{
					obj++;
					continue;
				}
				break;
			}
			float[] keyT3 = KeyT;
			float[] keyT4 = KeyT;
			object obj4 = obj + 1;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp near ptr 00000001804DA992h\"");
			object obj5;
			float num5;
			if (keyT3[obj] == keyT4[obj4])
			{
				obj5 = 0;
			}
			else
			{
				float num3 = _cycle - keyT3[obj];
				float num4 = keyT4[obj4] - keyT3[obj];
				num5 = num3 / num4;
				bool flag = 0f > num5;
				obj5 = 0;
				if (!flag)
				{
					bool flag2 = !(num5 > 1f);
					obj5 = 0;
					if (!flag2)
					{
						obj5 = 0;
						num5 = 1f;
					}
					goto IL_0468;
				}
			}
			num5 = 0f;
			goto IL_0468;
			IL_0468:
			Vector2[] keyS = KeyS;
			Vector2[] keyS2 = KeyS;
			float num6 = num5 + num5;
			float num7 = num5 * num5;
			float num8 = 3f - num6;
			float num9 = num8 * num7;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj5) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num9))
			{
				if (num9 > 1f)
				{
					num9 = 1f;
				}
			}
			else
			{
				num9 = 0f;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v565 @ rcx_v14 (UnityEngine.Vector2[])+2C+v307 @ rbx_v6*8]");
			nint num10 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v402 @ rdx_v10 (UnityEngine.Vector2[])+24+v307 @ rbx_v6*8]");
			object obj6 = num10 - 0;
			float num11 = (float)obj6 * num9;
			float num12 = num11;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v402 @ rdx_v10 (UnityEngine.Vector2[])+24+v307 @ rbx_v6*8]");
			float stretch = num12 + 0f;
			RectTransform rectTransform = _penis.rectTransform;
			object obj7 = default;
			rectTransform.localScale = (Vector3)(&obj7);
			float[] burstAt = BurstAt;
			object obj8 = 0;
			object obj9 = 0;
			while ((nint)obj9 < burstAt.Length)
			{
				if (burstAt[obj8] > num && !(_cycle < burstAt[obj8]))
				{
					Burst(stretch);
				}
				obj8++;
				obj9 = obj8;
			}
		}

		private unsafe void Burst(float stretch)
		{
			//IL_003e: Expected I, but got Obj
			//IL_0076: Expected I, but got Obj
			//IL_0123: Expected I, but got Obj
			//IL_01da: Expected I, but got Obj
			//IL_0218: Expected I, but got Obj
			//IL_0482: Expected I, but got Obj
			//IL_026c: Expected I, but got Obj
			//IL_0287: Expected VT, but got F4
			//IL_02a8: Expected VT, but got Ref
			//IL_02b9: Expected VT, but got Ref
			//IL_02e9: Expected Obj, but got Ref
			//IL_02ee: Expected I, but got Obj
			if (!(_boom != null))
			{
				return;
			}
			bool flag = (object)_penis == null;
			UnityEngine.Object obj = null;
			nint num = unchecked((nint)null);
			if (!flag)
			{
				RectTransform rectTransform = _penis.rectTransform;
				bool flag2 = (object)_boom == null;
				obj = null;
				num = unchecked((nint)null);
				if (!flag2)
				{
					GameObject original = _boom.gameObject;
					Transform volcano = _volcano;
					GameObject gameObject = UnityEngine.Object.Instantiate(original, _volcano);
					bool flag3 = (object)gameObject == null;
					obj = _volcano;
					num = 0;
					if (!flag3)
					{
						gameObject.SetActive(value: true);
						Transform transform = gameObject.transform;
						bool flag4 = (object)rectTransform == null;
						volcano = transform;
						obj = null;
						num = unchecked((nint)null);
						if (!flag4)
						{
							Vector2 anchoredPosition = rectTransform.anchoredPosition;
							Vector2 sizeDelta = rectTransform.sizeDelta;
							bool flag5 = (object)transform == null;
							RectTransform rectTransform2 = null;
							if (!flag5)
							{
								bool flag6 = (object)transform.GetType() != typeof(RectTransform);
								Transform transform2 = null;
								if (!flag6)
								{
									transform2 = transform;
								}
								bool flag7 = (object)transform2 == null;
								rectTransform2 = (RectTransform)transform2;
								volcano = transform;
								obj = (UnityEngine.Object)(object)typeof(RectTransform);
								num = unchecked((nint)null);
								if (flag7)
								{
									((List<GameObject>)(object)volcano).Add((GameObject)obj);
									return;
								}
							}
							bool flag8 = (object)_boom == null;
							volcano = transform;
							obj = (UnityEngine.Object)(object)typeof(RectTransform);
							num = unchecked((nint)null);
							if (!flag8)
							{
								RectTransform rectTransform3 = _boom.rectTransform;
								bool flag9 = (object)rectTransform3 == null;
								volcano = transform;
								obj = null;
								num = unchecked((nint)null);
								if (!flag9)
								{
									Vector2 anchoredPosition2 = rectTransform3.anchoredPosition;
									float num2 = UnityEngine.Random.Range(-10f, 10f);
									bool flag10 = (object)rectTransform2 == null;
									volcano = transform;
									obj = null;
									num = unchecked((nint)null);
									if (!flag10)
									{
										float num3 = default;
										rectTransform2.anchoredPosition = (Vector2)num3;
										float num4 = UnityEngine.Random.Range(-8f, 8f);
										float num5 = default;
										Quaternion quaternion = Quaternion.Euler((Vector3)(&num5));
										rectTransform2.localRotation = (Quaternion)(&num5);
										List<object> bursts = (List<object>)(object)_bursts;
										bool flag11 = _bursts == null;
										volcano = transform;
										obj = (UnityEngine.Object)(&num5);
										num = unchecked((nint)null);
										if (!flag11)
										{
											int version = bursts._version + 1;
											bursts._version = version;
											obj = (UnityEngine.Object)(object)bursts._items;
											num = bursts._size;
											bool flag12 = bursts._items == null;
											volcano = transform;
											if (!flag12)
											{
												int size = bursts._size;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v350 @ rdx_v3 (UnityEngine.Object)+18]");
												if ((nint)size >= (nint)0)
												{
													((List<object>)(object)_bursts).AddWithResize((object)gameObject);
													num = 0;
												}
												else
												{
													int size2 = bursts._size + 1;
													bursts._size = size2;
													int size3 = bursts._size;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v350 @ rdx_v3 (UnityEngine.Object)+18]");
													bool flag13 = (nint)size3 >= (nint)0;
													volcano = transform;
													if (flag13)
													{
														throw new IndexOutOfRangeException();
													}
												}
												_003CBurstAnim_003Ed__33 obj2 = new _003CBurstAnim_003Ed__33(0);
												obj2._003C_003E1__state = 0;
												obj2._003C_003E4__this = this;
												obj2.go = gameObject;
												Coroutine coroutine = StartCoroutine(obj2);
												_003CJolt_003Ed__34 obj3 = new _003CJolt_003Ed__34(0);
												obj3._003C_003E1__state = 0;
												obj3._003C_003E4__this = this;
												Coroutine coroutine2 = StartCoroutine(obj3);
												return;
											}
										}
									}
								}
							}
						}
					}
				}
			}
			throw new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CBurstAnim_003Ed__33))]
		private IEnumerator BurstAnim(GameObject go)
		{
			_003CBurstAnim_003Ed__33 obj = new _003CBurstAnim_003Ed__33(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.go = go;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CJolt_003Ed__34))]
		private IEnumerator Jolt()
		{
			_003CJolt_003Ed__34 obj = new _003CJolt_003Ed__34(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private unsafe void ClearBursts()
		{
			//IL_00c2: Expected I4, but got Obj
			//IL_00c2: Expected Obj, but got I
			//IL_0136: Expected VT, but got Ref
			bool flag = _bursts == null;
			Graphic graphic = (Graphic)(object)this;
			if (!flag)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				UnityEngine.Object obj = default;
				while (enumerator.MoveNext())
				{
					if (obj != null)
					{
						UnityEngine.Object.Destroy(obj);
					}
				}
				((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
				graphic = (Graphic)(object)_bursts;
				if (_bursts != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v2 (UnityEngine.UI.Graphic)+1C]");
					_ = (nint)0 + (nint)1;
					((MonoBehaviour)graphic).m_CancellationTokenSource = null;
					if ((nint)((MonoBehaviour)graphic).m_CancellationTokenSource > 0)
					{
						Array.Clear((Array)(nint)((UnityEngine.Object)graphic).m_CachedPtr, 0, (int)((MonoBehaviour)graphic).m_CancellationTokenSource);
					}
					if (!(_penis != null))
					{
						goto IL_0140;
					}
					if ((object)_penis != null)
					{
						RectTransform rectTransform = _penis.rectTransform;
						bool flag2 = (object)rectTransform == null;
						graphic = (Graphic)(object)typeof(Vector3);
						if (!flag2)
						{
							Vector3 vector = default;
							rectTransform.localScale = (Vector3)(&vector);
							goto IL_0140;
						}
					}
				}
			}
			goto IL_0183;
			IL_0140:
			if (!(_volcano != null))
			{
				return;
			}
			if ((object)_volcano != null)
			{
				Vector2 anchoredPosition = default;
				_volcano.anchoredPosition = anchoredPosition;
				return;
			}
			goto IL_0183;
			IL_0183:
			throw new NullReferenceException();
		}

		unsafe static LobbyCuts()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_006a: Expected Obj, but got Ref
			//IL_00ad: Expected Obj, but got Ref
			//IL_00f0: Expected Obj, but got Ref
			//IL_0133: Expected Obj, but got Ref
			//IL_0176: Expected Obj, but got Ref
			//IL_01ba: Expected Obj, but got I4
			//IL_01e9: Expected Obj, but got Ref
			//IL_030c: Expected F4, but got I4
			//IL_031f: Expected F4, but got I4
			object obj2 = default;
			object obj = (object)(&obj2);
			(string, int, int, int, int)[] layout = new (string, int, int, int, int)[10];
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BBF3C0");
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BBF3C0");
			_ = 0;
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BBF3C0");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-80]");
			_ = 0;
			object obj3 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 120));
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BBF3C0");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-78]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-68]");
			_ = 0;
			object obj4 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 96));
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BBF3C0");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-60]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-50]");
			_ = 0;
			object obj5 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 72));
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BBF3C0");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-48]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-38]");
			_ = 0;
			object obj6 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 48));
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BBF3C0");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-20]");
			_ = 0;
			object obj7 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 24));
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BBF3C0");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-18]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-8]");
			_ = 0;
			_ = 0;
			obj = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BBF3C0");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+10]");
			_ = 0;
			object obj8 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 24));
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BBF3C0");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+18]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+28]");
			_ = 0;
			Layout = layout;
			KeyT = new float[7] { 0f, 0.45f, 0.58f, 0.72f, 0.84f, 1.05f, 1.4f };
			Vector2[] keyS = new Vector2[7];
			_ = 1065353216;
			_ = 1065353216;
			_ = 1067366482;
			_ = 1063004406;
			_ = 1061997773;
			_ = 1068373115;
			_ = 1066192077;
			_ = 1064178811;
			_ = 1062668861;
			_ = 1067702026;
			_ = 1065688760;
			_ = 1064849900;
			_ = 1065353216;
			_ = 1065353216;
			KeyS = keyS;
			BurstAt = new float[2] { 1.0569646E+09f, 1.06132666E+09f };
		}
	}
}
