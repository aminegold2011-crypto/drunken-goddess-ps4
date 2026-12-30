using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class SecretCodeWindow : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CFade_003Ed__34 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public SecretCodeWindow _003C_003E4__this;

			public float target;

			public Action done;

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
			public _003CFade_003Ed__34(int _003C_003E1__state)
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
				//IL_00e3: Expected I4, but got I8
				//IL_0290: Expected I4, but got Obj
				//IL_01ad: Expected F4, but got I4
				SecretCodeWindow secretCodeWindow = _003C_003E4__this;
				float num;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null && (object)secretCodeWindow._group != null)
					{
						float alpha = secretCodeWindow._group.alpha;
						_003Cfrom_003E5__2 = alpha;
						_003Ct_003E5__3 = 0f;
						num = _003Ct_003E5__3;
						goto IL_0126;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0290;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					num = (_003Ct_003E5__3 = unscaledDeltaTime + _003Ct_003E5__3);
					if ((object)_003C_003E4__this != null)
					{
						goto IL_0126;
					}
				}
				goto IL_0282;
				IL_0290:
				return false;
				IL_0282:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0126:
				if (0.15f > num)
				{
					float num2 = _003Ct_003E5__3 / 0.15f;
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
					if ((object)secretCodeWindow._group != null)
					{
						float num3 = target - _003Cfrom_003E5__2;
						float num4 = num3 * num2;
						float alpha2 = num4 + _003Cfrom_003E5__2;
						secretCodeWindow._group.alpha = alpha2;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)secretCodeWindow._group != null)
				{
					secretCodeWindow._group.alpha = target;
					Action action = done;
					if (done != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v142.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
					goto IL_0290;
				}
				goto IL_0282;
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
		private sealed class _003CShakeThenClose_003Ed__32 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public SecretCodeWindow _003C_003E4__this;

			private Vector2 _003Cstart_003E5__2;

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
			public _003CShakeThenClose_003Ed__32(int _003C_003E1__state)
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
				//IL_00eb: Expected I4, but got I8
				//IL_0269: Expected I4, but got Obj
				SecretCodeWindow secretCodeWindow = _003C_003E4__this;
				RectTransform panel;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						panel = secretCodeWindow._panel;
						if ((object)secretCodeWindow._panel != null)
						{
							Vector2 anchoredPosition = secretCodeWindow._panel.anchoredPosition;
							_003Cstart_003E5__2 = anchoredPosition;
							_003Ct_003E5__3 = 0f;
							goto IL_0269;
						}
					}
					goto IL_025b;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_024d;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				float num = unscaledDeltaTime + _003Ct_003E5__3;
				_003Ct_003E5__3 = num;
				panel = null;
				goto IL_0269;
				IL_024d:
				return false;
				IL_025b:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0269:
				Vector2 anchoredPosition2 = default;
				if (0.45f > _003Ct_003E5__3)
				{
					float num2 = _003Ct_003E5__3 / 0.45f;
					if ((object)_003C_003E4__this != null)
					{
						float num3 = num2 * 5f;
						float num4 = num3 * (float)Math.PI;
						float num5 = num4 + num4;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						if ((object)secretCodeWindow._panel != null)
						{
							secretCodeWindow._panel.anchoredPosition = anchoredPosition2;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				else if ((object)_003C_003E4__this != null && (object)secretCodeWindow._panel != null)
				{
					secretCodeWindow._panel.anchoredPosition = anchoredPosition2;
					secretCodeWindow._busy = false;
					_003C_003E4__this.Close();
					goto IL_024d;
				}
				goto IL_025b;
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
		private sealed class _003CShowMessageThenClose_003Ed__31 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public SecretCodeWindow _003C_003E4__this;

			public string message;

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
			public _003CShowMessageThenClose_003Ed__31(int _003C_003E1__state)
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
				//IL_01c4: Expected I4, but got I8
				//IL_0294: Expected I4, but got Obj
				SecretCodeWindow secretCodeWindow = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null && (object)secretCodeWindow._field != null)
					{
						GameObject gameObject = secretCodeWindow._field.gameObject;
						if ((object)gameObject != null)
						{
							gameObject.SetActive(value: false);
							if ((object)secretCodeWindow._buttons != null)
							{
								secretCodeWindow._buttons.SetActive(value: false);
								if ((object)secretCodeWindow._message != null)
								{
									secretCodeWindow._message.text = message;
									if ((object)secretCodeWindow._message != null)
									{
										GameObject gameObject2 = secretCodeWindow._message.gameObject;
										if ((object)gameObject2 != null)
										{
											gameObject2.SetActive(value: true);
											_003Ct_003E5__2 = 0f;
											goto IL_0294;
										}
									}
								}
							}
						}
					}
					goto IL_0286;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0280;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				float num = unscaledDeltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
				goto IL_0294;
				IL_0294:
				if (1.8f > _003Ct_003E5__2 && (!(_003Ct_003E5__2 > 0.3f) || !Input.GetMouseButtonDown(0)))
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if ((object)_003C_003E4__this != null)
				{
					secretCodeWindow._busy = false;
					_003C_003E4__this.Close();
					goto IL_0280;
				}
				goto IL_0286;
				IL_0280:
				return false;
				IL_0286:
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

		private const float PanelWidth = 680f;

		private const float PanelHeight = 330f;

		private const float FadeTime = 0.15f;

		private const float ShakeTime = 0.45f;

		private const float ShakeAmount = 22f;

		private const float ShakeCycles = 5f;

		private const float MessageTime = 1.8f;

		private const int CharacterLimit = 20;

		private static readonly Color PanelColor;

		private static readonly Color FrameColor;

		private static readonly Color TextColor;

		private static readonly Color FieldColor;

		private static readonly Color OkColor;

		private static readonly Color CloseColor;

		private Func<string, string> _check;

		private Action _onClosed;

		private CanvasGroup _group;

		private RectTransform _panel;

		private InputField _field;

		private Text _message;

		private GameObject _buttons;

		private bool _busy;

		private IMECompositionMode _imeBefore;

		public unsafe static SecretCodeWindow Show(Transform layer, Font font, Func<string, string> check, Action onClosed)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_004a: Expected VT, but got Obj
			//IL_007d: Expected I, but got Obj
			//IL_008d: Expected Obj, but got I
			//IL_00be: Expected VT, but got Obj
			//IL_010f: Expected VT, but got Obj
			//IL_013d: Expected I, but got Obj
			//IL_014d: Expected Obj, but got I
			//IL_0205: Expected VT, but got Obj
			//IL_0252: Expected VT, but got Obj
			//IL_0659: Expected I, but got Obj
			//IL_02e2: Expected VT, but got Obj
			//IL_0674: Expected VT, but got F4
			//IL_0681: Expected VT, but got F4
			//IL_068e: Expected VT, but got F4
			//IL_0354: Expected VT, but got Obj
			//IL_0474: Expected VT, but got Obj
			//IL_0395: Expected VT, but got Obj
			//IL_0437: Expected VT, but got F4
			//IL_049c: Expected VT, but got Ref
			//IL_04b6: Expected VT, but got F4
			//IL_06d1: Expected Obj, but got I
			//IL_06d9: Expected VT, but got Obj
			//IL_057e: Expected VT, but got Obj
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			Func<string, string> func = check;
			Action action = onClosed;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (flag)
			{
				goto IL_05ba;
			}
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v276 @ rdx_v45 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				func = check;
				action = onClosed;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			GameObject gameObject;
			Transform transform2;
			UnityEngine.Object obj5;
			if (array.Length > 0)
			{
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
				if ((object)typeFromHandle2 != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v502 @ rdx_v43 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					func = check;
					action = onClosed;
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
					gameObject = new GameObject("SecretCodeWindow", array);
					bool flag4 = (object)gameObject == null;
					func = (Func<string, string>)(object)array;
					action = null;
					text = "SecretCodeWindow";
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						func = (Func<string, string>)(object)array;
						action = null;
						text = (string)(object)typeof(RectTransform);
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							bool flag6 = (object)transform.GetType() != typeof(RectTransform);
							transform2 = null;
							if (!flag6)
							{
								transform2 = transform;
							}
							bool flag7 = (object)transform2 == null;
							func = (Func<string, string>)(object)array;
							action = null;
							nint num3 = (nint)typeof(RectTransform);
							if (flag7)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								goto IL_05ff;
							}
							transform2.SetParent(layer, worldPositionStays: false);
							transform2.SetAsLastSibling();
							bool flag8 = (object)layer == null;
							func = null;
							action = null;
							text = null;
							runtimeTypeHandle = (RuntimeTypeHandle)transform2;
							if (!flag8)
							{
								Canvas componentInParent = layer.GetComponentInParent<Canvas>();
								bool flag9 = componentInParent != null;
								bool flag10 = !flag9;
								obj5 = null;
								if (flag10)
								{
									goto IL_0667;
								}
								bool flag11 = (object)componentInParent == null;
								func = null;
								action = null;
								text = null;
								runtimeTypeHandle = (RuntimeTypeHandle)componentInParent;
								if (!flag11)
								{
									Canvas rootCanvas = componentInParent.rootCanvas;
									bool flag12 = (object)rootCanvas == null;
									func = null;
									action = null;
									text = null;
									runtimeTypeHandle = (RuntimeTypeHandle)componentInParent;
									if (!flag12)
									{
										Transform transform3 = rootCanvas.transform;
										bool flag13 = (object)transform3 == null;
										obj5 = null;
										if (!flag13)
										{
											bool flag14 = (object)transform3.GetType() != typeof(RectTransform);
											obj5 = null;
											if (!flag14)
											{
												obj5 = transform3;
											}
										}
										goto IL_0667;
									}
								}
							}
						}
					}
					goto IL_05ba;
				}
			}
			goto IL_05ff;
			IL_0667:
			float num4 = default;
			((RectTransform)transform2).pivot = (Vector2)num4;
			((RectTransform)transform2).anchorMax = (Vector2)num4;
			((RectTransform)transform2).anchorMin = (Vector2)num4;
			Vector2 sizeDelta;
			if (!(obj5 != null))
			{
				sizeDelta = (Vector2)num4;
				float num5 = 1080f;
			}
			else
			{
				bool flag15 = (object)obj5 == null;
				float num5 = 0.5f;
				func = null;
				action = null;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)obj5;
				if (flag15)
				{
					goto IL_05ba;
				}
				Vector3 position = ((Transform)obj5).position;
				object obj6 = default;
				transform2.position = (Vector3)(&obj6);
				Rect rect = ((RectTransform)obj5).rect;
				sizeDelta = (Vector2)num4;
				num5 = num4;
			}
			((RectTransform)transform2).sizeDelta = sizeDelta;
			bool flag16 = font == null;
			bool flag17 = !flag16;
			Font font2 = font;
			if (!flag17)
			{
				Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
				font2 = builtinResource;
			}
			SecretCodeWindow secretCodeWindow = gameObject.AddComponent<SecretCodeWindow>();
			bool flag18 = (object)secretCodeWindow == null;
			func = null;
			action = null;
			text = (string)0;
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag18)
			{
				secretCodeWindow._check = check;
				secretCodeWindow._onClosed = onClosed;
				CanvasGroup canvasGroup = (secretCodeWindow._group = gameObject.GetComponent<CanvasGroup>());
				bool flag19 = (object)secretCodeWindow._group == null;
				func = null;
				action = null;
				text = (string)(object)canvasGroup;
				runtimeTypeHandle = (RuntimeTypeHandle)secretCodeWindow._group;
				if (!flag19)
				{
					secretCodeWindow._group.alpha = 0f;
					secretCodeWindow.Build((RectTransform)transform2, font2);
					return secretCodeWindow;
				}
			}
			goto IL_05ba;
			IL_05ff:
			return (SecretCodeWindow)(object)new IndexOutOfRangeException();
			IL_05ba:
			throw new NullReferenceException();
		}

		private unsafe void Build(RectTransform root, Font font)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_001d: Expected F4, but got I
			//IL_002b: Expected VT, but got Ref
			//IL_00ab: Expected VT, but got Ref
			//IL_00b4: Expected F4, but got VT
			//IL_0155: Expected VT, but got F4
			//IL_017f: Expected VT, but got Ref
			//IL_0192: Expected F4, but got VT
			//IL_023b: Expected VT, but got F4
			//IL_028e: Expected VT, but got Ref
			//IL_02a1: Expected F4, but got VT
			//IL_035b: Expected VT, but got F4
			//IL_03a1: Expected VT, but got I4
			//IL_03cc: Expected VT, but got F4
			//IL_0412: Expected VT, but got I4
			//IL_044b: Expected I, but got Obj
			//IL_0464: Expected F4, but got VT
			//IL_0474: Expected F4, but got I
			//IL_0484: Expected F4, but got I
			//IL_04af: Expected VT, but got I4
			//IL_04b7: Expected Obj, but got I
			//IL_04d9: Expected VT, but got Ref
			//IL_0513: Expected VT, but got F4
			//IL_0f4a: Expected I, but got Obj
			//IL_1021: Expected F4, but got I
			//IL_107a: Expected VT, but got Obj
			//IL_0581: Expected VT, but got Obj
			//IL_05ac: Expected VT, but got F4
			//IL_05ed: Expected VT, but got I4
			//IL_0618: Expected VT, but got F4
			//IL_067a: Expected VT, but got I4
			//IL_06e8: Expected VT, but got I4
			//IL_074b: Expected VT, but got I4
			//IL_07ae: Expected VT, but got I4
			//IL_0801: Expected Obj, but got I4
			//IL_0813: Expected VT, but got I4
			//IL_0851: Expected I, but got Obj
			//IL_087c: Expected Obj, but got I
			//IL_088e: Expected VT, but got I4
			//IL_08b7: Expected F4, but got VT
			//IL_08c5: Expected VT, but got Ref
			//IL_08fc: Expected Obj, but got VT
			//IL_090e: Expected VT, but got I4
			//IL_0959: Expected Obj, but got I4
			//IL_096b: Expected VT, but got I4
			//IL_09d3: Expected VT, but got I
			//IL_0a32: Expected VT, but got I4
			//IL_0a8d: Expected VT, but got I
			//IL_0abe: Expected F4, but got VT
			//IL_0b43: Expected VT, but got Obj
			//IL_0ba8: Expected VT, but got Obj
			//IL_0bf5: Expected VT, but got Obj
			//IL_0c38: Expected VT, but got I4
			//IL_0d2d: Expected I, but got Obj
			//IL_0d3f: Expected VT, but got I4
			//IL_0c7e: Expected I, but got Obj
			//IL_0c8e: Expected Obj, but got I
			//IL_0cd0: Expected Obj, but got I
			//IL_0ce2: Expected VT, but got I4
			//IL_0dc5: Expected VT, but got Obj
			//IL_0e2f: Expected VT, but got Obj
			//IL_0fae: Expected I, but got Obj
			//IL_0fbb: Expected VT, but got Obj
			//IL_0fde: Expected VT, but got F4
			//IL_0ed4: Expected Obj, but got VT
			//IL_0ed4: Expected VT, but got I4
			//IL_0f25: Expected Obj, but got VT
			//IL_0f25: Expected VT, but got I4
			object obj2 = default;
			object obj = (object)(&obj2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45030]");
			float num = 0f;
			Color color = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45030]");
			_ = 0;
			Image image = NewImage("Dim", root, color);
			bool flag = (object)image == null;
			Transform transform = root;
			string text = null;
			string text2 = "Dim";
			if (!flag)
			{
				RectTransform rectTransform = image.rectTransform;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804D2EA0");
				color = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
				num = (float)FrameColor;
				_ = FrameColor;
				Image image2 = NewImage("Frame", root, color);
				bool flag2 = (object)image2 == null;
				transform = root;
				text = null;
				text2 = "Frame";
				if (!flag2)
				{
					RectTransform rectTransform2 = image2.rectTransform;
					bool flag3 = (object)rectTransform2 == null;
					float num2 = 338f;
					transform = null;
					text = null;
					text2 = (string)(object)image2;
					if (!flag3)
					{
						float num3 = default;
						rectTransform2.sizeDelta = (Vector2)num3;
						RectTransform rectTransform3 = image2.rectTransform;
						_panel = rectTransform3;
						color = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
						transform = _panel;
						num = (float)PanelColor;
						_ = PanelColor;
						Image image3 = NewImage("Panel", _panel, color);
						bool flag4 = (object)image3 == null;
						num2 = 338f;
						text = null;
						text2 = "Panel";
						if (!flag4)
						{
							RectTransform rectTransform4 = image3.rectTransform;
							bool flag5 = (object)rectTransform4 == null;
							num2 = 330f;
							transform = null;
							text = null;
							text2 = (string)(object)image3;
							if (!flag5)
							{
								rectTransform4.sizeDelta = (Vector2)num3;
								string value = UIText.Get("ui.secret.title");
								_ = TextColor;
								int num4 = default;
								Color color2 = default;
								Vector2 vector = default;
								Vector2 position = default;
								Text text3 = NewText("Title", _panel, font, value, num4, color2, vector, position);
								color = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
								transform = _panel;
								num = (float)FieldColor;
								_ = FieldColor;
								Image image4 = NewImage("Input", _panel, color);
								bool flag6 = (object)image4 == null;
								float num5 = 60f;
								num2 = num3;
								text = null;
								text2 = "Input";
								if (!flag6)
								{
									RectTransform rectTransform5 = image4.rectTransform;
									bool flag7 = (object)rectTransform5 == null;
									num5 = 60f;
									num2 = 76f;
									transform = null;
									text = null;
									text2 = (string)(object)image4;
									if (!flag7)
									{
										rectTransform5.sizeDelta = (Vector2)num3;
										RectTransform rectTransform6 = image4.rectTransform;
										bool flag8 = (object)rectTransform6 == null;
										num5 = 60f;
										num2 = 10f;
										transform = null;
										text = null;
										color = (Color)0;
										num = num3;
										text2 = (string)(object)image4;
										if (!flag8)
										{
											rectTransform6.anchoredPosition = (Vector2)num3;
											GameObject gameObject = image4.gameObject;
											bool flag9 = (object)gameObject == null;
											num5 = 60f;
											num2 = 10f;
											transform = null;
											text = null;
											color = (Color)0;
											num = num3;
											text2 = (string)(object)image4;
											if (!flag9)
											{
												Outline outline = gameObject.AddComponent<Outline>();
												nint num6 = (nint)typeof(SecretCodeWindow);
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v194 @ rdx_v27 (Il2CppClass<WRMY.Lobby.SecretCodeWindow>)+B8]");
												nint num7 = 0;
												num = (float)FrameColor;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ rcx_v34 (Il2CppStaticFields<WRMY.Lobby.SecretCodeWindow>)+14]");
												num2 = 0f;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ rcx_v34 (Il2CppStaticFields<WRMY.Lobby.SecretCodeWindow>)+18]");
												num5 = 0f;
												bool flag10 = (object)outline == null;
												transform = (Transform)(object)typeof(SecretCodeWindow);
												text = null;
												color = (Color)0;
												text2 = (string)num7;
												if (!flag10)
												{
													_ = FrameColor;
													Color effectColor = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ rcx_v34 (Il2CppStaticFields<WRMY.Lobby.SecretCodeWindow>)+14]");
													_ = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ rcx_v34 (Il2CppStaticFields<WRMY.Lobby.SecretCodeWindow>)+18]");
													_ = 0;
													_ = 1058642330;
													outline.effectColor = effectColor;
													outline.effectDistance = (Vector2)num3;
													RectTransform rectTransform7 = image4.rectTransform;
													nint num8 = (nint)typeof(Vector2);
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1016 @ rdx_v33 (Il2CppClass<UnityEngine.Vector2>)+B8]");
													nint num9 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1020 @ rax_v41 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
													num2 = 0f;
													_ = TextColor;
													Text text4 = NewText("Text", rectTransform7, font, "", num4, color2, vector, position);
													bool flag11 = (object)text4 == null;
													transform = rectTransform7;
													text = "";
													color = (Color)font;
													num = num3;
													text2 = "Text";
													if (!flag11)
													{
														RectTransform rectTransform8 = text4.rectTransform;
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804D2EA0");
														RectTransform rectTransform9 = text4.rectTransform;
														bool flag12 = (object)rectTransform9 == null;
														num2 = 4f;
														transform = null;
														text = "";
														color = (Color)font;
														num = num3;
														text2 = (string)(object)text4;
														if (!flag12)
														{
															rectTransform9.offsetMin = (Vector2)num3;
															RectTransform rectTransform10 = text4.rectTransform;
															bool flag13 = (object)rectTransform10 == null;
															num2 = -4f;
															transform = null;
															text = "";
															color = (Color)0;
															num = num3;
															text2 = (string)(object)text4;
															if (!flag13)
															{
																rectTransform10.offsetMax = (Vector2)num3;
																text4.supportRichText = false;
																text4.horizontalOverflow = HorizontalWrapMode.Overflow;
																GameObject gameObject2 = image4.gameObject;
																bool flag14 = (object)gameObject2 == null;
																num2 = -4f;
																transform = null;
																text = "";
																color = (Color)0;
																num = num3;
																text2 = (string)(object)image4;
																if (!flag14)
																{
																	InputField inputField = (_field = gameObject2.AddComponent<InputField>());
																	bool flag15 = (object)_field == null;
																	num2 = -4f;
																	transform = (Transform)(object)inputField;
																	text = "";
																	color = (Color)0;
																	num = num3;
																	text2 = (string)(object)_field;
																	if (!flag15)
																	{
																		_field.textComponent = text4;
																		bool flag16 = (object)_field == null;
																		num2 = -4f;
																		transform = (Transform)(object)text4;
																		text = "";
																		color = (Color)0;
																		num = num3;
																		text2 = (string)(object)_field;
																		if (!flag16)
																		{
																			_field.targetGraphic = image4;
																			bool flag17 = (object)_field == null;
																			num2 = -4f;
																			transform = (Transform)(object)image4;
																			text = "";
																			color = (Color)0;
																			num = num3;
																			text2 = (string)(object)_field;
																			if (!flag17)
																			{
																				_field.characterLimit = 20;
																				bool flag18 = (object)_field == null;
																				num2 = -4f;
																				transform = (Transform)20;
																				text = "";
																				color = (Color)0;
																				num = num3;
																				text2 = (string)(object)_field;
																				if (!flag18)
																				{
																					_field.lineType = InputField.LineType.SingleLine;
																					nint num10 = (nint)typeof(SecretCodeWindow);
																					bool flag19 = (object)_field == null;
																					num2 = -4f;
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v274 @ rax_v59 (Il2CppClass<WRMY.Lobby.SecretCodeWindow>)+B8]");
																					transform = (Transform)0;
																					text = "";
																					color = (Color)0;
																					num = num3;
																					text2 = (string)(object)_field;
																					if (!flag19)
																					{
																						num = (float)TextColor;
																						Color color3 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 7));
																						_ = TextColor;
																						_field.caretColor = color3;
																						bool flag20 = (object)_field == null;
																						num2 = -4f;
																						transform = (Transform)color3;
																						text = "";
																						color = (Color)0;
																						text2 = (string)(object)_field;
																						if (!flag20)
																						{
																							_field.caretWidth = 3;
																							bool flag21 = (object)_field == null;
																							num2 = -4f;
																							transform = (Transform)3;
																							text = "";
																							color = (Color)0;
																							text2 = (string)(object)_field;
																							if (!flag21)
																							{
																								_field.customCaretColor = true;
																								InputField.OnValidateInput onValidateInput = ValidateChar;
																								bool flag22 = (object)_field == null;
																								num2 = -4f;
																								transform = null;
																								text = null;
																								color = (Color)0;
																								text2 = (string)(object)onValidateInput;
																								if (!flag22)
																								{
																									_field.onValidateInput = onValidateInput;
																									InputField field = _field;
																									bool flag23 = (object)_field == null;
																									num2 = -4f;
																									transform = (Transform)(object)onValidateInput;
																									text = null;
																									color = (Color)0;
																									text2 = (string)(object)_field;
																									if (!flag23)
																									{
																										UnityAction<string> unityAction = (string _) =>
																										{
																											if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter))
																											{
																												Submit();
																											}
																										};
																										bool flag24 = field.m_OnDidEndEdit == null;
																										num2 = -4f;
																										transform = (Transform)(object)this;
																										text = null;
																										color = (Color)0;
																										text2 = (string)(object)unityAction;
																										if (!flag24)
																										{
																											field.m_OnDidEndEdit.AddListener(unityAction);
																											num = (float)TextColor;
																											_ = TextColor;
																											Text text5 = (_message = NewText("Message", _panel, font, "", num4, color2, vector, position));
																											bool flag25 = (object)_message == null;
																											float num11 = 120f;
																											num5 = num3;
																											num2 = num3;
																											transform = (Transform)(object)text5;
																											text = "";
																											color = (Color)font;
																											text2 = (string)(object)_message;
																											if (!flag25)
																											{
																												GameObject gameObject3 = _message.gameObject;
																												bool flag26 = (object)gameObject3 == null;
																												num11 = 120f;
																												num5 = num3;
																												num2 = num3;
																												transform = null;
																												text = "";
																												color = (Color)font;
																												text2 = (string)(object)_message;
																												if (!flag26)
																												{
																													gameObject3.SetActive(value: false);
																													Type[] array = new Type[1];
																													Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																													bool flag27 = array == null;
																													num11 = 120f;
																													num5 = num3;
																													num2 = num3;
																													transform = null;
																													text = "";
																													color = (Color)0;
																													text2 = (string)(object)typeof(RectTransform);
																													if (!flag27)
																													{
																														bool flag28 = (object)typeFromHandle == null;
																														Transform transform2 = null;
																														if (!flag28)
																														{
																															nint num12 = (nint)array;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1107 @ rdx_v80 (Il2CppClass<System.Type[]>)+40]");
																															transform2 = (Transform)0;
																															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																															object obj3 = default;
																															bool flag29 = obj3 == null;
																															num11 = 120f;
																															num5 = num3;
																															num2 = num3;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1107 @ rdx_v80 (Il2CppClass<System.Type[]>)+40]");
																															transform = (Transform)0;
																															text = "";
																															color = (Color)0;
																															text2 = (string)(object)typeFromHandle;
																															if (flag29)
																															{
																																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																																object obj4 = default;
																																throw obj4;
																															}
																														}
																														bool flag30 = array.Length <= 0;
																														num11 = 120f;
																														num5 = num3;
																														num2 = num3;
																														nint num13 = (nint)transform2;
																														text = "";
																														color = (Color)0;
																														if (flag30)
																														{
																															IndexOutOfRangeException ex = new IndexOutOfRangeException();
																															goto IL_1099;
																														}
																														array[0] = typeFromHandle;
																														GameObject gameObject4 = (_buttons = new GameObject("Buttons", array));
																														bool flag31 = (object)_buttons == null;
																														num11 = 120f;
																														num5 = num3;
																														num2 = num3;
																														transform = (Transform)(object)gameObject4;
																														text = null;
																														color = (Color)array;
																														text2 = (string)(object)_buttons;
																														if (!flag31)
																														{
																															Transform transform3 = _buttons.transform;
																															bool flag32 = (object)transform3 == null;
																															num11 = 120f;
																															num5 = num3;
																															num2 = num3;
																															transform = (Transform)(object)typeof(RectTransform);
																															text = null;
																															color = (Color)array;
																															text2 = (string)(object)_buttons;
																															if (!flag32)
																															{
																																bool flag33 = (object)transform3.GetType() != typeof(RectTransform);
																																Transform transform4 = null;
																																if (!flag33)
																																{
																																	transform4 = transform3;
																																}
																																bool flag34 = (object)transform4 == null;
																																num11 = 120f;
																																num5 = num3;
																																num2 = num3;
																																num13 = (nint)typeof(RectTransform);
																																text = null;
																																color = (Color)array;
																																IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform3;
																																if (!flag34)
																																{
																																	transform4.SetParent(_panel, worldPositionStays: false);
																																	((RectTransform)transform4).sizeDelta = (Vector2)num3;
																																	string label = UIText.Get("ui.secret.ok");
																																	UnityAction unityAction2 = Submit;
																																	unityAction2._002Ector(this, (nint)__ldftn(SecretCodeWindow.Submit));
																																	_ = OkColor;
																																	NewButton("OK", transform4, font, label, (Color)num4, (Vector2)color2, (UnityAction)vector);
																																	string label2 = UIText.Get("ui.secret.close");
																																	UnityAction unityAction3 = Close;
																																	_ = CloseColor;
																																	NewButton("Close", transform4, font, label2, (Color)num4, (Vector2)color2, (UnityAction)vector);
																																	return;
																																}
																																goto IL_1099;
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
							}
						}
					}
				}
			}
			throw new NullReferenceException();
			IL_1099:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}

		private void Start()
		{
			IMECompositionMode imeCompositionMode = Input.imeCompositionMode;
			_imeBefore = imeCompositionMode;
			Input.imeCompositionMode = IMECompositionMode.Off;
			IEnumerator routine = Fade(1f, null);
			Coroutine coroutine = StartCoroutine(routine);
			_field.Select();
			_field.ActivateInputField();
		}

		private void Update()
		{
			if (!_busy && Input.GetKeyDown(KeyCode.Escape))
			{
				Close();
			}
		}

		private void OnDestroy()
		{
			Input.imeCompositionMode = _imeBefore;
		}

		private static char ValidateChar(string text, int index, char c)
		{
			//IL_0020: Expected Obj, but got I4
			char c2 = char.ToUpperInvariant(c);
			object obj = c2 - 65;
			bool flag = (nint)obj <= 25;
			char result = c2;
			if (!flag)
			{
				bool flag2 = c2 != ' ';
				result = '\0';
				if (!flag2)
				{
					result = c2;
				}
			}
			return result;
		}

		private void Submit()
		{
			if (_busy)
			{
				return;
			}
			bool flag = _check == null;
			_busy = true;
			string text3;
			if (!flag)
			{
				InputField field = _field;
				Func<string, string> check = _check;
				bool flag2 = field.m_Text == null;
				string text = "";
				if (!flag2)
				{
					text = field.m_Text;
				}
				string[] value = text.Split(new char[1] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
				string text2 = string.Join(" ", value);
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v100.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				string text4 = default;
				text3 = text4;
			}
			else
			{
				text3 = null;
			}
			_field.DeactivateInputField();
			_field.interactable = false;
			_003CShowMessageThenClose_003Ed__31 routine;
			if (text3 != null)
			{
				_003CShowMessageThenClose_003Ed__31 obj = new _003CShowMessageThenClose_003Ed__31(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.message = text3;
				routine = obj;
			}
			else
			{
				_003CShakeThenClose_003Ed__32 obj2 = new _003CShakeThenClose_003Ed__32(0);
				obj2._003C_003E1__state = 0;
				obj2._003C_003E4__this = this;
				routine = (_003CShowMessageThenClose_003Ed__31)(object)obj2;
			}
			Coroutine coroutine = StartCoroutine(routine);
		}

		private static string Normalize(string s)
		{
			bool flag = s == null;
			string text = "";
			if (!flag)
			{
				text = s;
			}
			char[] array = new char[1];
			if (array.Length > 0)
			{
				array[0] = ' ';
				string[] value = text.Split(array, StringSplitOptions.RemoveEmptyEntries);
				return string.Join(" ", value);
			}
			return (string)(object)new IndexOutOfRangeException();
		}

		[IteratorStateMachine(typeof(_003CShowMessageThenClose_003Ed__31))]
		private IEnumerator ShowMessageThenClose(string message)
		{
			_003CShowMessageThenClose_003Ed__31 obj = new _003CShowMessageThenClose_003Ed__31(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.message = message;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CShakeThenClose_003Ed__32))]
		private IEnumerator ShakeThenClose()
		{
			_003CShakeThenClose_003Ed__32 obj = new _003CShakeThenClose_003Ed__32(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		public void Close()
		{
			if (_busy)
			{
				return;
			}
			_busy = true;
			_group.interactable = false;
			Action done = () =>
			{
				GameObject obj = gameObject;
				UnityEngine.Object.Destroy(obj);
				Action onClosed = _onClosed;
				if (_onClosed != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v49.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
			};
			IEnumerator routine = Fade(0f, done);
			Coroutine coroutine = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CFade_003Ed__34))]
		private IEnumerator Fade(float target, Action done)
		{
			_003CFade_003Ed__34 obj = new _003CFade_003Ed__34(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.target = target;
			obj.done = done;
			return obj;
		}

		private unsafe static Image NewImage(string name, Transform parent, Color color)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_006d: Expected I, but got Obj
			//IL_007d: Expected Obj, but got I
			//IL_009e: Expected VT, but got Obj
			//IL_00ef: Expected VT, but got Obj
			//IL_011d: Expected I, but got Obj
			//IL_012d: Expected Obj, but got I
			//IL_01be: Expected VT, but got Obj
			//IL_01c3: Expected I, but got Obj
			//IL_01d3: Expected VT, but got Obj
			//IL_0205: Expected VT, but got Obj
			//IL_020a: Expected I, but got Obj
			//IL_0220: Expected VT, but got Obj
			//IL_0391: Expected VT, but got Obj
			//IL_0396: Expected I, but got Obj
			//IL_03a4: Expected I, but got Obj
			//IL_02d2: Expected VT, but got I4
			//IL_02d7: Expected I, but got Obj
			//IL_02dd: Expected Obj, but got I
			//IL_02e5: Expected VT, but got Obj
			//IL_0300: Expected VT, but got Ref
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (flag)
			{
				goto IL_0305;
			}
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v179 @ rdx_v26 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v372 @ rdx_v24 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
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
					Color color2 = (Color)array;
					nint num3 = unchecked((nint)null);
					text = name;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						color2 = (Color)array;
						num3 = unchecked((nint)null);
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
							color2 = (Color)array;
							num3 = unchecked((nint)null);
							nint num4 = (nint)typeof(RectTransform);
							if (flag7)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								goto IL_034a;
							}
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							Image component = gameObject.GetComponent<Image>();
							bool flag8 = (object)component == null;
							color2 = (Color)0;
							num3 = unchecked((nint)null);
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag8)
							{
								object obj5 = default;
								component.color = (Color)(&obj5);
								return component;
							}
						}
					}
					goto IL_0305;
				}
			}
			goto IL_034a;
			IL_0305:
			throw new NullReferenceException();
			IL_034a:
			return (Image)(object)new IndexOutOfRangeException();
		}

		private unsafe static Text NewText(string name, Transform parent, Font font, string value, int size, Color color, Vector2 boxSize, Vector2 position)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_004a: Expected VT, but got Obj
			//IL_007d: Expected I, but got Obj
			//IL_008d: Expected Obj, but got I
			//IL_00be: Expected VT, but got Obj
			//IL_010f: Expected VT, but got Obj
			//IL_013d: Expected I, but got Obj
			//IL_014d: Expected Obj, but got I
			//IL_0203: Expected VT, but got Obj
			//IL_0250: Expected VT, but got Obj
			//IL_0437: Expected I, but got Obj
			//IL_0328: Expected Obj, but got I
			//IL_0330: Expected VT, but got Obj
			//IL_0377: Expected VT, but got Ref
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			Font font2 = font;
			string text = value;
			string text2 = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (flag)
			{
				goto IL_0398;
			}
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v182 @ rdx_v33 (Il2CppClass<System.Type[]>)+40]");
				text2 = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				font2 = font;
				text = value;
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v377 @ rdx_v31 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					font2 = font;
					text = value;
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
					font2 = (Font)(object)array;
					text = null;
					text2 = name;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						font2 = (Font)(object)array;
						text = null;
						text2 = (string)(object)typeof(RectTransform);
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
							font2 = (Font)(object)array;
							text = null;
							nint num3 = (nint)typeof(RectTransform);
							if (flag7)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								goto IL_03dd;
							}
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							Vector2 sizeDelta = default;
							((RectTransform)transform2).sizeDelta = sizeDelta;
							Vector2 anchoredPosition = default;
							((RectTransform)transform2).anchoredPosition = anchoredPosition;
							Text component = gameObject.GetComponent<Text>();
							bool flag8 = (object)component == null;
							font2 = null;
							text = null;
							text2 = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag8)
							{
								component.font = font;
								component.text = value;
								int fontSize = default;
								component.fontSize = fontSize;
								object obj5 = default;
								component.color = (Color)(&obj5);
								component.alignment = TextAnchor.MiddleCenter;
								component.raycastTarget = false;
								return component;
							}
						}
					}
					goto IL_0398;
				}
			}
			goto IL_03dd;
			IL_0398:
			throw new NullReferenceException();
			IL_03dd:
			return (Text)(object)new IndexOutOfRangeException();
		}

		private unsafe static void NewButton(string name, Transform parent, Font font, string label, Color color, Vector2 position, UnityAction onClick)
		{
			//IL_0016: Expected VT, but got Ref
			//IL_0093: Expected VT, but got Ref
			object obj = default;
			Image image = NewImage(name, parent, (Color)(&obj));
			RectTransform rectTransform = image.rectTransform;
			Vector2 sizeDelta = default;
			rectTransform.sizeDelta = sizeDelta;
			RectTransform rectTransform2 = image.rectTransform;
			Vector2 anchoredPosition = default;
			rectTransform2.anchoredPosition = anchoredPosition;
			GameObject gameObject = image.gameObject;
			Button button = gameObject.AddComponent<Button>();
			object obj2 = default;
			button.colors = (ColorBlock)(&obj2);
			UnityAction call = default;
			button.onClick.AddListener(call);
			RectTransform rectTransform3 = image.rectTransform;
			int size = default;
			Color color2 = default;
			Vector2 boxSize = default;
			Vector2 position2 = default;
			Text text = NewText("Text", rectTransform3, font, label, size, color2, boxSize, position2);
		}

		private static void Stretch(RectTransform rt)
		{
			Vector2 vector = default;
			rt.anchorMin = vector;
			rt.anchorMax = vector;
			rt.offsetMax = vector;
			rt.offsetMin = vector;
		}

		static SecretCodeWindow()
		{
			//IL_0016: Expected VT, but got I
			//IL_0039: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45460]");
			PanelColor = (Color)0;
			Color color = default;
			FrameColor = color;
			TextColor = color;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F459F0]");
			FieldColor = (Color)0;
			OkColor = color;
			CloseColor = color;
		}
	}
}
