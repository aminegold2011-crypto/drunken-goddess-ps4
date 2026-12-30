using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace WRMY.Lobby
{
	public class StandingFace : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CBlinkLoop_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public StandingFace _003C_003E4__this;

			private int _003Ccount_003E5__2;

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
			public _003CBlinkLoop_003Ed__14(int _003C_003E1__state)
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
				//IL_025e: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_02bf: Expected I4, but got Obj
				//IL_00dd: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_015f: Expected Obj, but got I4
				//IL_0168: Unknown result type (might be due to invalid IL or missing references)
				//IL_016d: Expected I4, but got Unknown
				//IL_00c9: Expected I4, but got I8
				//IL_0071: Expected I4, but got I8
				StandingFace standingFace = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						object obj2 = obj - 1;
						if (flag)
						{
							_003C_003E1__state = -1;
							goto IL_01a6;
						}
						if ((nint)obj2 != 1)
						{
							return false;
						}
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this == null)
						{
							goto IL_02b1;
						}
						_003C_003E4__this.EndBlink();
						int num = _003Ci_003E5__3 + 1;
						_003Ci_003E5__3 = num;
					}
					else
					{
						_003C_003E1__state = -1;
						float value = UnityEngine.Random.value;
						if ((object)_003C_003E4__this == null)
						{
							goto IL_02b1;
						}
						bool flag2 = standingFace.doubleBlinkChance < value;
						float num2 = standingFace.doubleBlinkChance - value;
						bool flag3 = num2 == 0f;
						bool flag4 = !flag2;
						bool flag5 = !flag3;
						object obj3 = flag5 & flag4;
						int num3 = obj3 + 1;
						_003Ccount_003E5__2 = num3;
						_003Ci_003E5__3 = 0;
					}
					if (_003Ci_003E5__3 < _003Ccount_003E5__2)
					{
						if (_003Ci_003E5__3 <= 0)
						{
							goto IL_01a6;
						}
						WaitForSeconds waitForSeconds = new WaitForSeconds(0.1f);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 2;
						return true;
					}
				}
				else
				{
					_003C_003E1__state = -1;
				}
				if ((object)_003C_003E4__this != null)
				{
					goto IL_0263;
				}
				goto IL_02b1;
				IL_02b1:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0263:
				float seconds = UnityEngine.Random.Range(standingFace.blinkIntervalMin, standingFace.blinkIntervalMax);
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(seconds);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 1;
				return true;
				IL_01a6:
				if ((object)_003C_003E4__this != null)
				{
					if (_003C_003E4__this.BeginBlink())
					{
						WaitForSeconds waitForSeconds3 = new WaitForSeconds(standingFace.blinkDuration);
						_003C_003E2__current = waitForSeconds3;
						_003C_003E1__state = 3;
						return true;
					}
					goto IL_0263;
				}
				goto IL_02b1;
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
		private sealed class _003CPop_003Ed__25 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform rt;

			public StandingFace _003C_003E4__this;

			private Vector3 _003CbaseScale_003E5__2;

			private Vector2 _003CbasePos_003E5__3;

			private float _003Cbottom_003E5__4;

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
			public _003CPop_003Ed__25(int _003C_003E1__state)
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
				//IL_01b6: Expected I4, but got I8
				//IL_03ef: Expected I4, but got Obj
				//IL_03a0: Expected VT, but got Ref
				//IL_00b9: Expected VT, but got F4
				//IL_031f: Expected VT, but got Ref
				StandingFace standingFace = _003C_003E4__this;
				Vector2 vector = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (!(rt != null))
					{
						goto IL_03d3;
					}
					if ((object)_003C_003E4__this != null)
					{
						if (!(0f < standingFace.popDuration))
						{
							goto IL_03d3;
						}
						if ((object)rt != null)
						{
							Vector3 localScale = rt.localScale;
							_003CbaseScale_003E5__2 = (Vector3)localScale.x;
							_ = localScale.z;
							if ((object)rt != null)
							{
								Vector2 anchoredPosition = rt.anchoredPosition;
								_003CbasePos_003E5__3 = anchoredPosition;
								if ((object)rt != null)
								{
									Rect rect = rt.rect;
									if ((object)rt != null)
									{
										Vector2 pivot = rt.pivot;
										object obj = default;
										float num = (float)obj * (float)vector;
										_003Ct_003E5__5 = 0f;
										_003Cbottom_003E5__4 = num;
										goto IL_01f9;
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
						goto IL_03d3;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num2 = unscaledDeltaTime + _003Ct_003E5__5;
					_003Ct_003E5__5 = num2;
					if ((object)_003C_003E4__this != null)
					{
						goto IL_01f9;
					}
				}
				goto IL_03e1;
				IL_01f9:
				Vector3 vector2 = default;
				if (standingFace.popDuration > _003Ct_003E5__5)
				{
					float num3 = _003Ct_003E5__5 / standingFace.popDuration;
					if (0.4f > num3)
					{
						float num4 = num3 / 0.4f;
						if (!(0f > num4) && !(num4 > 1f))
						{
						}
					}
					else
					{
						float num5 = num3 - 0.4f;
						float num6 = num5 / 0.6f;
						if (!(0f > num6) && !(num6 > 1f))
						{
						}
					}
					if ((object)rt != null)
					{
						rt.localScale = (Vector3)(&vector2);
						if ((object)rt != null)
						{
							rt.anchoredPosition = vector;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				else if ((object)rt != null)
				{
					rt.localScale = (Vector3)(&vector2);
					if ((object)rt != null)
					{
						rt.anchoredPosition = vector;
						goto IL_03d3;
					}
				}
				goto IL_03e1;
				IL_03e1:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_03d3:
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

		public string[] parts = new string[1] { "Face" };

		[Header("Auto blink")]
		public bool autoBlink = true;

		public string blinkPart = "Eye";

		[Tooltip("Value of the closed-eye child (Eye_0)")]
		public string closedValue = "0";

		[Tooltip("Eye values that never blink, comma separated (closed or special eyes)")]
		public string noBlink = "0";

		public float blinkIntervalMin = 3f;

		public float blinkIntervalMax = 5f;

		public float blinkDuration = 0.1f;

		[Range(0f, 1f)]
		public float doubleBlinkChance = 0.3f;

		private Coroutine _blink;

		private Transform _openEye;

		private Transform _closedEye;

		[Header("Pose pop")]
		[Tooltip("Part whose newly shown values pop out (empty = none)")]
		public string popPart = "Pose";

		[Tooltip("Value of the normal pose (no pop when going back to it)")]
		public string popSkipValue = "base";

		public float popDuration = 0.25f;

		[Tooltip("Size at the start of the pop and at its peak")]
		public float popFrom = 0.92f;

		public float popPeak = 1.05f;

		private void OnEnable()
		{
			if (autoBlink)
			{
				Transform transform = base.transform;
				string n = blinkPart + "_" + closedValue;
				Transform transform2 = transform.Find(n);
				if (transform2 != null)
				{
					_003CBlinkLoop_003Ed__14 obj = new _003CBlinkLoop_003Ed__14(0);
					obj._003C_003E1__state = 0;
					obj._003C_003E4__this = this;
					Coroutine blink = StartCoroutine(obj);
					_blink = blink;
				}
			}
		}

		private void OnDisable()
		{
			if (_blink != null)
			{
				StopCoroutine(_blink);
			}
			_blink = null;
			EndBlink();
		}

		[IteratorStateMachine(typeof(_003CBlinkLoop_003Ed__14))]
		private IEnumerator BlinkLoop()
		{
			_003CBlinkLoop_003Ed__14 obj = new _003CBlinkLoop_003Ed__14(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private unsafe bool BeginBlink()
		{
			//IL_070d: Expected I, but got Obj
			//IL_028e: Expected Obj, but got Ref
			//IL_02aa: Expected Obj, but got Ref
			//IL_02e6: Expected Obj, but got Ref
			//IL_0078: Expected I, but got Obj
			//IL_009f: Expected Obj, but got Ref
			//IL_00ad: Expected I, but got Obj
			//IL_00c3: Expected I4, but got Obj
			//IL_00d3: Expected Obj, but got I
			//IL_0101: Expected Obj, but got Ref
			//IL_010f: Expected I, but got Obj
			//IL_012d: Expected Obj, but got I
			//IL_015c: Expected Obj, but got Ref
			//IL_016a: Expected I, but got Obj
			//IL_01a4: Expected Obj, but got Ref
			//IL_01a9: Expected I, but got Obj
			//IL_03d7: Expected Obj, but got I4
			//IL_0424: Expected Obj, but got I4
			//IL_0432: Expected Obj, but got I4
			//IL_044c: Expected Obj, but got I4
			//IL_021e: Expected Obj, but got Ref
			//IL_0223: Expected I, but got Obj
			//IL_0583: Expected Obj, but got I4
			//IL_07ea: Expected I4, but got Obj
			//IL_0279: Expected Obj, but got Ref
			//IL_04bd: Expected Obj, but got I4
			//IL_0603: Expected Obj, but got I4
			//IL_064d: Expected Obj, but got I4
			//IL_0526: Unknown result type (might be due to invalid IL or missing references)
			//IL_052b: Expected Obj, but got Unknown
			//IL_0696: Expected Obj, but got I4
			string text = blinkPart + "_";
			Transform transform = base.transform;
			bool flag = (object)transform == null;
			StringSplitOptions stringSplitOptions = StringSplitOptions.None;
			UnityEngine.Object obj = null;
			string[] array = default;
			UnityEngine.Object obj4;
			nint num2;
			if (!flag)
			{
				IEnumerator enumerator = transform.GetEnumerator();
				StringSplitOptions stringSplitOptions2 = default;
				object obj2 = default;
				UnityEngine.Object obj3 = default;
				UnityEngine.Object obj8;
				object obj11 = default;
				while (true)
				{
					if (stringSplitOptions2 != StringSplitOptions.None)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
						object obj5;
						if (obj2 != null)
						{
							bool flag2 = stringSplitOptions2 == StringSplitOptions.None;
							Transform transform2 = null;
							if (!flag2)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
								nint num = (nint)typeof(Transform);
								bool flag3 = (object)obj3 == null;
								obj4 = obj3;
								stringSplitOptions = stringSplitOptions2;
								obj5 = (object)(&stringSplitOptions2);
								num2 = (nint)typeof(Transform);
								if (flag3)
								{
									throw new NullReferenceException();
								}
								stringSplitOptions = (StringSplitOptions)obj3;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v276 @ rdx_v38 (Il2CppClass<UnityEngine.Transform>)+130]");
								object obj6 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v516 @ r8_v7 (System.StringSplitOptions)+130]");
								nint num3 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v276 @ rdx_v38 (Il2CppClass<UnityEngine.Transform>)+130]");
								bool flag4 = num3 < 0;
								Transform transform3 = (Transform)obj3;
								obj5 = (object)(&stringSplitOptions2);
								num2 = (nint)typeof(Transform);
								if (!flag4)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v516 @ r8_v7 (System.StringSplitOptions)+C8]");
									object obj7 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v528 @ rax_v60+FFFFFFF8+v527 @ rax_v59*8]");
									bool flag5 = 0 != (nint)typeof(Transform);
									transform3 = (Transform)obj3;
									obj5 = (object)(&stringSplitOptions2);
									num2 = (nint)typeof(Transform);
									if (!flag5)
									{
										string text2 = obj3.name;
										bool flag6 = text2 == null;
										obj4 = obj3;
										obj5 = (object)(&stringSplitOptions2);
										num2 = unchecked((nint)null);
										if (!flag6)
										{
											bool flag7 = text2.StartsWith(text);
											bool flag8 = !flag7;
											array = (string[])(object)obj3;
											if (!flag8)
											{
												GameObject gameObject = ((Component)obj3).gameObject;
												bool flag9 = (object)gameObject == null;
												obj4 = obj3;
												stringSplitOptions = StringSplitOptions.None;
												obj5 = (object)(&stringSplitOptions2);
												num2 = unchecked((nint)null);
												if (flag9)
												{
													throw new NullReferenceException();
												}
												bool activeSelf = gameObject.activeSelf;
												bool flag10 = !activeSelf;
												array = (string[])(object)obj3;
												if (!flag10)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDC40");
													array = (string[])(object)obj3;
													obj5 = (object)(&stringSplitOptions2);
													obj8 = obj3;
													break;
												}
											}
											continue;
										}
										transform3 = (Transform)obj4;
										throw new NullReferenceException();
									}
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							}
							throw new NullReferenceException();
						}
						object obj9 = (object)(&stringSplitOptions2);
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
						object obj10 = (object)(&stringSplitOptions2);
						obj10 = obj11;
						if (obj11 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
						}
						obj5 = (object)(&stringSplitOptions2);
						obj8 = null;
						break;
					}
					throw new NullReferenceException();
				}
				if (!(obj8 != null))
				{
					goto IL_06ef;
				}
				bool flag11 = (object)obj8 == null;
				stringSplitOptions = StringSplitOptions.None;
				obj = null;
				if (!flag11)
				{
					string text3 = obj8.name;
					bool flag12 = text == null;
					stringSplitOptions = StringSplitOptions.None;
					obj = null;
					if (!flag12)
					{
						bool flag13 = text3 == null;
						stringSplitOptions = StringSplitOptions.None;
						obj = null;
						if (!flag13)
						{
							string text4 = text3.Substring(text.Length);
							bool flag14 = noBlink == null;
							stringSplitOptions = StringSplitOptions.None;
							obj = (UnityEngine.Object)text.Length;
							if (!flag14)
							{
								string[] array2 = noBlink.Split(',');
								bool flag15 = array2 == null;
								UnityEngine.Object obj12 = null;
								StringSplitOptions stringSplitOptions3 = StringSplitOptions.None;
								UnityEngine.Object obj13 = (UnityEngine.Object)44;
								UnityEngine.Object obj14 = null;
								object obj15 = 0;
								array = array2;
								stringSplitOptions = StringSplitOptions.None;
								obj = (UnityEngine.Object)44;
								if (!flag15)
								{
									while (true)
									{
										if ((nint)obj14 < array2.Length)
										{
											if ((nint)obj12 >= array2.Length)
											{
												IndexOutOfRangeException ex = new IndexOutOfRangeException();
												return (byte)(int)ex != 0;
											}
											bool flag16 = array2[(object)obj12] == null;
											obj15 = 0;
											array = array2;
											stringSplitOptions = stringSplitOptions3;
											obj = obj13;
											if (flag16)
											{
												break;
											}
											string text5 = array2[(object)obj12].Trim();
											if (text5 != text4)
											{
												obj12 = (UnityEngine.Object)(obj12 + 1);
												stringSplitOptions3 = StringSplitOptions.None;
												obj13 = (UnityEngine.Object)(object)text4;
												obj14 = obj12;
												continue;
											}
										}
										else
										{
											Transform transform4 = base.transform;
											string n = text + closedValue;
											bool flag17 = (object)transform4 == null;
											obj15 = 0;
											array = array2;
											stringSplitOptions = StringSplitOptions.None;
											obj = (UnityEngine.Object)(object)closedValue;
											if (flag17)
											{
												break;
											}
											Transform transform5 = transform4.Find(n);
											if (transform5 != null)
											{
												GameObject gameObject2 = ((Component)obj8).gameObject;
												bool flag18 = (object)gameObject2 == null;
												obj15 = 0;
												array = array2;
												stringSplitOptions = StringSplitOptions.None;
												obj = null;
												if (flag18)
												{
													break;
												}
												gameObject2.SetActive(value: false);
												bool flag19 = (object)transform5 == null;
												obj15 = 0;
												array = array2;
												stringSplitOptions = StringSplitOptions.None;
												obj = null;
												if (flag19)
												{
													break;
												}
												GameObject gameObject3 = transform5.gameObject;
												bool flag20 = (object)gameObject3 == null;
												obj15 = 0;
												array = array2;
												stringSplitOptions = StringSplitOptions.None;
												obj = null;
												if (flag20)
												{
													break;
												}
												gameObject3.SetActive(value: true);
												_openEye = (Transform)obj8;
												_closedEye = transform5;
												return true;
											}
										}
										goto IL_06ef;
									}
								}
							}
						}
					}
				}
			}
			obj4 = (UnityEngine.Object)(object)array;
			num2 = (nint)obj;
			throw new NullReferenceException();
			IL_06ef:
			return false;
		}

		private void EndBlink()
		{
			if (_openEye != null && _closedEye != null)
			{
				GameObject gameObject = _closedEye.gameObject;
				if (gameObject.activeSelf)
				{
					GameObject gameObject2 = _closedEye.gameObject;
					gameObject2.SetActive(value: false);
					GameObject gameObject3 = _openEye.gameObject;
					gameObject3.SetActive(value: true);
				}
			}
			_openEye = null;
			_closedEye = null;
		}

		public void SetFace(string spec)
		{
			//IL_0052: Expected Obj, but got I4
			//IL_005b: Expected Obj, but got I4
			//IL_00fd: Unknown result type (might be due to invalid IL or missing references)
			//IL_0102: Expected Obj, but got Unknown
			if (string.IsNullOrEmpty(spec))
			{
				return;
			}
			EndBlink();
			string[] array = spec.Split('/');
			string[] array2 = parts;
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj < array2.Length && (nint)obj2 < array.Length)
			{
				string text = array[obj2].Trim();
				if (text.Length != 0)
				{
					string[] array3 = parts;
					Show(array3[obj2], text);
				}
				array2 = parts;
				obj2++;
				obj = obj2;
			}
		}

		private unsafe void Show(string part, string value)
		{
			//IL_093f: Expected I, but got Obj
			//IL_08ca: Expected I, but got Obj
			//IL_0730: Expected Obj, but got I4
			//IL_073b: Expected I, but got Obj
			//IL_00ae: Expected I, but got Obj
			//IL_08a8: Unknown result type (might be due to invalid IL or missing references)
			//IL_08ad: Expected Obj, but got Unknown
			//IL_00dd: Expected I, but got Obj
			//IL_00e2: Expected I, but got Obj
			//IL_07cb: Expected I, but got Obj
			//IL_07d0: Expected I, but got Obj
			//IL_020d: Expected I, but got Obj
			//IL_0643: Expected Obj, but got I4
			//IL_0648: Expected I, but got Obj
			//IL_0120: Expected I, but got Obj
			//IL_080d: Expected I, but got Obj
			//IL_0812: Expected I, but got Obj
			//IL_0241: Expected I, but got Obj
			//IL_0164: Expected I, but got Obj
			//IL_0287: Expected I, but got Obj
			//IL_0879: Expected I, but got Obj
			//IL_087e: Expected I, but got Obj
			//IL_01d3: Expected I, but got Obj
			//IL_04e8: Expected Obj, but got Ref
			//IL_0504: Expected Obj, but got Ref
			//IL_0308: Expected I, but got Obj
			//IL_031f: Expected Obj, but got Ref
			//IL_0335: Expected I, but got Obj
			//IL_095a: Expected Obj, but got I
			//IL_0353: Expected I, but got Obj
			//IL_0363: Expected Obj, but got I
			//IL_0389: Expected Obj, but got Ref
			//IL_03bd: Expected Obj, but got I
			//IL_03e4: Expected Obj, but got Ref
			//IL_042c: Expected Obj, but got Ref
			//IL_04ab: Expected Obj, but got Ref
			//IL_04c0: Expected I, but got Obj
			string text = part + "_";
			bool flag = value == null;
			string text2 = "_";
			nint num = unchecked((nint)null);
			Transform transform4 = default;
			UnityEngine.Object obj5;
			nint num4;
			if (!flag)
			{
				if (!value.Equals("off", StringComparison.OrdinalIgnoreCase) && value != "-")
				{
					Transform transform = base.transform;
					string childName = text + value;
					Transform transform2 = FindDeep(transform, childName);
					bool flag2 = transform2 == null;
					bool flag3 = !flag2;
					Transform transform3 = transform2;
					transform4 = transform;
					nint num2 = unchecked((nint)null);
					if (!flag3)
					{
						bool flag4 = part == null;
						transform4 = transform;
						text2 = null;
						num = unchecked((nint)null);
						num2 = unchecked((nint)null);
						if (flag4)
						{
							goto IL_08ba;
						}
						bool flag5 = value.Length <= part.Length;
						transform3 = transform2;
						transform4 = transform;
						num2 = unchecked((nint)null);
						if (!flag5)
						{
							bool flag6 = value.StartsWith(part, StringComparison.OrdinalIgnoreCase);
							bool flag7 = !flag6;
							transform3 = transform2;
							transform4 = transform;
							num2 = unchecked((nint)null);
							if (!flag7)
							{
								Transform transform5 = base.transform;
								string text3 = value.Substring(part.Length);
								string childName2 = text + text3;
								Transform transform6 = FindDeep(transform5, childName2);
								transform3 = transform6;
								transform4 = transform5;
								num2 = unchecked((nint)null);
							}
						}
					}
					if (transform3 != null)
					{
						bool flag8 = (object)transform3 == null;
						text2 = null;
						num = unchecked((nint)null);
						if (!flag8)
						{
							GameObject gameObject = transform3.gameObject;
							bool flag9 = (object)gameObject == null;
							text2 = null;
							num = unchecked((nint)null);
							if (!flag9)
							{
								bool activeSelf = gameObject.activeSelf;
								Transform parent = transform3.parent;
								bool flag10 = (object)parent == null;
								text2 = null;
								num = unchecked((nint)null);
								if (!flag10)
								{
									IEnumerator enumerator = parent.GetEnumerator();
									IntPtr intPtr = default;
									object obj = default;
									UnityEngine.Object obj3 = default;
									object obj11 = default;
									while (true)
									{
										if (intPtr != (IntPtr)0)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
											if (obj != null)
											{
												bool flag11 = intPtr == (IntPtr)0;
												UnityEngine.Object obj2 = null;
												if (!flag11)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
													nint num3 = (nint)typeof(Transform);
													bool flag12 = (object)obj3 == null;
													object obj4 = (object)(&intPtr);
													obj5 = obj3;
													num4 = (nint)typeof(Transform);
													num = intPtr;
													UnityEngine.Object obj6;
													if (flag12)
													{
														obj6 = (UnityEngine.Object)num4;
														throw new NullReferenceException();
													}
													num = (nint)obj3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v273 @ rdx_v56 (Il2CppClass<UnityEngine.Transform>)+130]");
													object obj7 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v489 @ r8_v7 (Il2CppMethodInfo)+130]");
													nint num5 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v273 @ rdx_v56 (Il2CppClass<UnityEngine.Transform>)+130]");
													bool flag13 = num5 < 0;
													obj4 = (object)(&intPtr);
													obj5 = obj3;
													obj6 = (UnityEngine.Object)(object)typeof(Transform);
													if (!flag13)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v489 @ r8_v7 (Il2CppMethodInfo)+C8]");
														object obj8 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v493 @ rax_v84+FFFFFFF8+v492 @ rax_v83*8]");
														bool flag14 = 0 != (nint)typeof(Transform);
														obj4 = (object)(&intPtr);
														obj5 = obj3;
														obj6 = (UnityEngine.Object)(object)typeof(Transform);
														if (!flag14)
														{
															string text4 = obj3.name;
															bool flag15 = text4 == null;
															obj4 = (object)(&intPtr);
															obj5 = obj3;
															obj6 = null;
															if (!flag15)
															{
																if (text4.StartsWith(text))
																{
																	GameObject gameObject2 = ((Component)obj3).gameObject;
																	bool active = obj3 == transform3;
																	bool flag16 = (object)gameObject2 == null;
																	obj4 = (object)(&intPtr);
																	obj5 = obj3;
																	obj6 = transform3;
																	num = unchecked((nint)null);
																	if (flag16)
																	{
																		throw new NullReferenceException();
																	}
																	gameObject2.SetActive(active);
																}
																continue;
															}
															throw new NullReferenceException();
														}
													}
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
												}
												throw new NullReferenceException();
											}
											object obj9 = (object)(&intPtr);
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
											object obj10 = (object)(&intPtr);
											obj10 = obj11;
											if (obj11 != null)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
											}
											break;
										}
										throw new NullReferenceException();
									}
									if (!activeSelf && part == popPart && value != popSkipValue && isActiveAndEnabled)
									{
										bool flag17 = (object)transform3.GetType() != typeof(RectTransform);
										Transform rt = null;
										if (!flag17)
										{
											rt = transform3;
										}
										_003CPop_003Ed__25 obj12 = new _003CPop_003Ed__25(0);
										obj12._003C_003E1__state = 0;
										obj12._003C_003E4__this = this;
										obj12.rt = (RectTransform)rt;
										Coroutine coroutine = StartCoroutine(obj12);
									}
									return;
								}
							}
						}
					}
					else
					{
						string[] array = new string[6];
						bool flag18 = array == null;
						transform4 = (Transform)(object)array;
						text2 = (string)6;
						num = unchecked((nint)null);
						if (!flag18)
						{
							array[0] = "[StandingFace] ";
							string text5 = name;
							array[1] = text5;
							array[2] = " has no child \"";
							array[3] = text;
							array[4] = value;
							array[5] = "\"";
							string message = string.Concat(array);
							Debug.LogWarning(message);
							return;
						}
					}
				}
				else
				{
					Transform[] componentsInChildren = GetComponentsInChildren<Transform>(includeInactive: true);
					bool flag19 = componentsInChildren == null;
					text2 = (string)1;
					num = 0;
					nint num2 = unchecked((nint)null);
					Transform transform7 = null;
					Transform transform8 = null;
					if (!flag19)
					{
						while (true)
						{
							if ((nint)transform8 >= componentsInChildren.Length)
							{
								return;
							}
							transform4 = componentsInChildren[(object)transform7];
							Transform transform9 = base.transform;
							if (componentsInChildren[(object)transform7] != transform9)
							{
								bool flag20 = (object)componentsInChildren[(object)transform7] == null;
								text2 = (string)(object)transform9;
								num = unchecked((nint)null);
								num2 = unchecked((nint)null);
								if (flag20)
								{
									break;
								}
								string text6 = componentsInChildren[(object)transform7].name;
								bool flag21 = text6 == null;
								text2 = null;
								num = unchecked((nint)null);
								num2 = unchecked((nint)null);
								if (flag21)
								{
									break;
								}
								if (text6.StartsWith(text))
								{
									GameObject gameObject3 = componentsInChildren[(object)transform7].gameObject;
									bool flag22 = (object)gameObject3 == null;
									text2 = null;
									num = unchecked((nint)null);
									num2 = unchecked((nint)null);
									if (flag22)
									{
										break;
									}
									gameObject3.SetActive(value: false);
								}
							}
							transform7 = (Transform)(transform7 + 1);
							transform8 = transform7;
						}
					}
				}
			}
			goto IL_08ba;
			IL_08ba:
			obj5 = transform4;
			num4 = (nint)text2;
			throw new NullReferenceException();
		}

		private unsafe static Transform FindDeep(Transform root, string childName)
		{
			//IL_0221: Expected Obj, but got Ref
			//IL_023d: Expected Obj, but got Ref
			//IL_0078: Expected I, but got Obj
			//IL_0097: Expected Obj, but got Ref
			//IL_00a5: Expected I, but got Obj
			//IL_00c3: Expected I, but got Obj
			//IL_00d3: Expected Obj, but got I
			//IL_00f9: Expected Obj, but got Ref
			//IL_0107: Expected I, but got Obj
			//IL_012d: Expected Obj, but got I
			//IL_0154: Expected Obj, but got Ref
			//IL_0162: Expected I, but got Obj
			Transform transform = default;
			IEnumerator enumerator = transform.GetEnumerator();
			IntPtr intPtr = default;
			object obj = default;
			Transform transform2 = default;
			object obj7 = default;
			while (true)
			{
				if (intPtr != (IntPtr)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					if (obj != null)
					{
						bool flag = intPtr == (IntPtr)0;
						transform = null;
						if (!flag)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							nint num = (nint)typeof(Transform);
							bool flag2 = (object)transform2 == null;
							nint num2 = intPtr;
							object obj2 = (object)(&intPtr);
							nint num3 = (nint)typeof(Transform);
							Transform transform3 = transform2;
							if (flag2)
							{
								break;
							}
							num2 = (nint)transform2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v74 @ rdx_v12 (Il2CppClass<UnityEngine.Transform>)+130]");
							object obj3 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v146 @ r8_v1 (Il2CppMethodInfo)+130]");
							nint num4 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v74 @ rdx_v12 (Il2CppClass<UnityEngine.Transform>)+130]");
							bool flag3 = num4 < 0;
							obj2 = (object)(&intPtr);
							num3 = (nint)typeof(Transform);
							transform3 = transform2;
							if (!flag3)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v146 @ r8_v1 (Il2CppMethodInfo)+C8]");
								object obj4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v157 @ rax_v25+FFFFFFF8+v156 @ rax_v24*8]");
								bool flag4 = 0 != (nint)typeof(Transform);
								obj2 = (object)(&intPtr);
								num3 = (nint)typeof(Transform);
								transform3 = transform2;
								if (!flag4)
								{
									string text = transform2.name;
									if (text != childName)
									{
										Transform transform4 = FindDeep(transform2, childName);
										if (transform4 != null)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDC40");
											return transform4;
										}
										continue;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDC40");
									return transform2;
								}
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						}
						throw new NullReferenceException();
					}
					object obj5 = (object)(&intPtr);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
					object obj6 = (object)(&intPtr);
					obj6 = obj7;
					if (obj7 != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					}
					return null;
				}
				throw new NullReferenceException();
			}
			throw new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CPop_003Ed__25))]
		private IEnumerator Pop(RectTransform rt)
		{
			_003CPop_003Ed__25 obj = new _003CPop_003Ed__25(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.rt = rt;
			return obj;
		}
	}
}
